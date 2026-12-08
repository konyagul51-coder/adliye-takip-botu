import argparse
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup

# --- TEMEL AYARLAR ---
TZ = ZoneInfo("Europe/Istanbul")
MIN_DATE = date(2026, 12, 3)  # Yalnızca bu tarihten ESKİ ilanlar elenir; tarih yoksa geçer
TARAMA_ARALIGI_SN = 8
ISTEK_ZAMAN_ASIMI_SN = 3  # Yanıt vermeyen sitelerin tüm turu bekletmemesi için kısa timeout
MAKS_ISCI = 25  # GitHub runner'ını boğmadan hızlı tarama için dengeli işçi sayısı

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

SEEN_FILE = "seen.json"
SITE_DOSYALARI = ["sites_cache.json", "siteler.json", "siteler.txt"]

AYLAR = {
    "ocak": 1,
    "subat": 2,
    "şubat": 2,
    "mart": 3,
    "nisan": 4,
    "mayis": 5,
    "mayıs": 5,
    "haziran": 6,
    "temmuz": 7,
    "agustos": 8,
    "ağustos": 8,
    "eylul": 9,
    "eylül": 9,
    "ekim": 10,
    "kasim": 11,
    "kasım": 11,
    "aralik": 12,
    "aralık": 12,
}

KABUL_KELIMELERI = [
    "sonuç",
    "sonucu",
    "sonuçları",
    "sonuclari",
    "mülakat sonucu",
    "mulakat sonucu",
    "mülakat sonuçları",
    "sözlü sınav sonucu",
    "sozlu sinav sonucu",
    "sözlü sınav sonuçları",
    "sınav sonucu",
    "sinav sonucu",
    "sınav sonuçları",
    "nihai sonuç",
    "nihai sonucu",
    "başarı listesi",
    "basari listesi",
    "kesin sonuç",
    "açıklandı",
    "aciklandi",
    "kazanan",
    "asil ve yedek",
]

RED_KELIMELERI = [
    "başvuru ilanı",
    "basvuru ilani",
    "staj",
    "ihale",
    "atama",
    "nakil",
    "görevlendirme",
    "gorevlendirme",
    "vekalet",
    "kayıp",
    "kayip",
    "yemek listesi",
    "nöbet listesi",
    "nobet listesi",
    "basın açıklaması",
    "basin aciklamasi",
    "duyuru iptal",
]

ILLER_VE_ILCELER = [
    "adana", "seyhan", "yuregir", "cukurova", "ceyhan", "kozan", "imamoglu", "karaisali", "karatas", "pozanti", "saimbeyli", "tufanbeyli", "yumurtalik", "aladag", "feke",
    "adiyaman", "besni", "celikhan", "gerger", "golbasi", "kahta", "samsat", "sincik", "tut",
    "afyonkarahisar", "afyon", "bolvadin", "cay", "dinar", "emirdag", "ihsaniye", "sandikli", "sinanpasa", "sultandagi", "suhut", "basmakci", "bayat", "cobanlar", "evciler", "hocalar", "kiziloren",
    "agri", "dogubayazit", "eleskirt", "hamur", "patnos", "taslicay", "tutak", "diyadin",
    "amasya", "gumushacikoy", "hamamozu", "merzifon", "suluova", "tasova", "goynucek",
    "ankara", "cankaya", "yenimahalle", "kecioren", "mamak", "sincan", "etimesgut", "altindag", "polatli", "beypazari", "cubuk", "elmadag", "haymana", "kahramankazan", "kizilcahamam", "nallihan", "sereflikochisar", "akyurt", "ayas", "bala", "camlidere", "evren", "gudul", "kalecik",
    "antalya", "muratpasa", "kepez", "konyaalti", "aksu", "dosemealti", "alanya", "manavgat", "serik", "kumluca", "kas", "finike", "gazipasa", "kemer", "korkuteli", "elmali", "demre", "akseki", "gundogmus", "ibradi",
    "artvin", "ardanuç", "ardanuc", "arhavi", "borcka", "hopa", "murgul", "savsat", "yusufeli",
    "aydin", "efeler", "nazilli", "soke", "kusadasi", "didim", "incirliova", "germencik", "bozdogan", "cine", "kuyucak", "kosk", "sultanhisar", "yenipazar", "buharkent", "karacasu", "karpuzlu",
    "balikesir", "altieylul", "karesi", "bandirma", "edremit", "burhaniye", "gonen", "ayvalik", "bigadic", "dursunbey", "ivindi", "kepsut", "manyas", "savastepe", "sindirgi", "susurluk", "havran", "marmara", "balya", "gomec",
    "bilecik", "bozuyuk", "golpazari", "inhisar", "osmaneli", "pazaryeri", "sogut", "yenipazar",
    "bingol", "genc", "karliova", "kigi", "solhan", "adaklı", "adakli", "yayladere", "yedisu",
    "bitlis", "tatvan", "ahlat", "adilcevaz", "guroymak", "hizan", "mutki",
    "bolu", "gerede", "goynuk", "kibriscik", "mengen", "mudurnu", "seben", "dortdivan", "yenicaga",
    "burdur", "bucak", "golhisar", "yesilova", "cavdir", "tefenni", "aglasun", "altinyayla", "karamanli", "kemer", "celtikci",
    "bursa", "osmangazi", "nilufer", "yildirim", "inegol", "gemlik", "mustafakemalpasa", "mudanya", "karacabey", "gursu", "kestel", "orhangazi", "yenisehir", "iznik", "harmancik", "buyukorhan", "keles", "orhan",
    "canakkale", "biga", "can", "gelibolu", "ezine", "ayvacik", "bayramic", "lapseki", "eceabat", "bozcaada", "gokceada", "yenice",
    "cankiri", "cerkes", "eldivan", "ilgaz", "korgun", "kursunlu", "orta", "sabanozu", "yaprakli", "atkaracalar", "bayramoren", "kizilirmak",
    "corum", "sungurlu", "osmancik", "iskilip", "alaca", "bayat", "bogazkale", "dodurga", "kargi", "lacin", "mecitozu",
    "denizli", "pamukkale", "merkezefendi", "civril", "acipayam", "tavas", "honaz", "saraykoy", "buldan", "kale", "cal", "cameli", "cardak", "bekilli", "beyagac", "bozkurt", "guney", "babadag",
    "diyarbakir", "baglar", "kayapinar", "sur", "yenisehir", "ergani", "bismil", "silvan", "cermik", "cinar", "dicle", "egil", "hani", "hazro", "kulp", "lice", "kocakoy",
    "edirne", "kesan", "ipsala", "uzunkopru", "havsa", "meric", "enez", "lalapasa", "suloglu",
    "elazig", "kovancilar", "karakocan", "palu", "baskil", "maden", "sivrice", "arıcak", "aricak", "agin", "keban",
    "erzincan", "cayirli", "ilic", "kemah", "kemaliye", "otlukbeli", "refahiye", "tercan", "uzumlu",
    "erzurum", "yakutiye", "palandoken", "aziziye", "horasan", "oltuy", "oltu", "pasinler", "askale", "hınıs", "hinis", "karayazi", "narman", "senkaya", "tekman", "tortum", "cat", "ikizdere", "koprukoy", "pazaryolu", "uzundere",
    "eskisehir", "odunpazari", "tepebasi", "sivrihisar", "cifteler", "seyitgazi", "alpu", "beylikova", "gunyuzu", "han", "inonu", "mahmudiye", "mihaliccik", "mihalgaz", "saricakaya",
    "gaziantep", "sahinbey", "sehitkamil", "islahiye", "nizip", "nurdag", "nurdagi", "araban", "oguzeli", "karkamis", "yavuzeli",
    "giresun", "bulancak", "espıye", "espiye", "gorele", "tirebolu", "dereli", "alucra", "camoluk", "cankci", "dogankent", "eynesil", "guce", "kesap", "piraziz", "sebin", "sebbinkarahisar", "yaglidere",
    "gumushane", "kelkit", "siran", "kose", "kurtun", "torul",
    "hakkari", "yuksekova", "semdinli", "cukurca", "derecik",
    "hatay", "antakya", "defne", "iskenderun", "dortyol", "kirikhan", "reyhanli", "samandag", "arsuz", "belen", "erzin", "hassa", "kumlu", "payas", "altinozu", "yayladagi",
    "isparta", "yalvac", "egirdir", "sarkikaraagac", "keciborlu", "senirkent", "uluborlu", "gelendost", "gonen", "atabey", "aksu", "sutculer", "yenisarbademli",
    "mersin", "yenisehir", "mezitli", "toroslar", "akdeniz", "tarsus", "erdemli", "silifke", "anamur", "mut", "aydinlar", "bozyazi", "camliyayla", "gulnar",
    "istanbul", "fatih", "caglayan", "kartal", "bakirkoy", "anadolu", "kadikoy", "uskudar", "besiktas", "sisli", "beyoglu", "umraniye", "pendik", "maltepe", "atasehir", "sariyer", "beykoz", "eyupsultan", "gaziosmanpasa", "sultangazi", "esenler", "bagcilar", "bahcelievler", "kucukcekmece", "avcilar", "beylikduzu", "esenyurt", "buyukcekmece", "catalca", "silivri", "cekmekoy", "sancaktepe", "tuzla", "adalar", "sile",
    "izmir", "konak", "bayrakli", "bornova", "karsiyaka", "buca", "cigli", "gaziemir", "balcova", "narlidere", "guzelbahce", "menemen", "aliaga", "bergama", "dikili", "foca", "torbali", "kemalpasa", "odemis", "tire", "bayindir", "selcuk", "urla", "cesme", "seferihisar", "menderes", "kiraz", "beydag", "kinik", "karaburun",
    "kars", "sarikamis", "kagizman", "digor", "arpacay", "susuz", "akyaka", "selim",
    "kastamonu", "tosya", "taskopru", "inebolu", "cide", "arac", "abana", "aglı", "agli", "azdavay", "bozkurt", "catalkaya", "daday", "devrekani", "doganyurt", "hanonu", "ihsangazi", "kure", "pinarbasi", "seydiler", "senpazar",
    "kayseri", "melikgazi", "kocasinan", "talas", "hacilar", "incesu", "develli", "develi", "bunyan", "pinarbasi", "yahyali", "yesilhisar", "tomarza", "sariz", "akkisla", "felahiye", "ozvatan",
    "kirklareli", "luleburgaz", "babaeski", "vize", "pinarhisar", "demirkoy", "kofcaz", "pehlivankoy",
    "kirsehir", "kaman", "mucur", "cicekdagi", "akpinar", "akcakent", "boztepe",
    "kocaeli", "izmit", "gebze", "darica", "cayirova", "dilovasi", "golcuk", "korfez", "kartepe", "basiskele", "kandira", "karamursel",
    "konya", "selcuklu", "meram", "karatay", "eregli", "aksehir", "beysehir", "cihanbeyli", "cumra", "ilgin", "karapinar", "kulu", "seydisehir", "bozkir", "hadim", "kadinhani", "sarayonu", "yunak", "altinekin", "ahırlı", "ahirli", "akoren", "celtek", "celtik", "derbent", "derebucak", "emirgazi", "guneysinir", "halkapinar", "taskent", "tuzlukcu", "yalihuyuk",
    "kutahya", "simav", "gediz", "tavsancil", "tavsanli", "emet", "altintas", "aslanapa", "cavdarhisar", "domanic", "dumlupinar", "hisarcik", "pazarlar", "saphane",
    "malatya", "battalgazi", "yesilyurt", "dogansehir", "akcadag", "darende", "hekimhan", "arguvan", "puturge", "yazihan", "kuluncak", "doganyol", "kale",
    "manisa", "yunusemre", "sehzadeler", "akhisar", "turgutlu", "salihli", "soma", "alasehir", "kula", "kirkagac", "demircis", "demirci", "gordes", "sarigol", "selendi", "ahmetli", "golmarmara", "koprubasi",
    "mardin", "artuklu", "kiziltepe", "midyat", "nusaybin", "derik", "mazidagi", "marge", "omerli", "savur", "yesilli", "dargecit",
    "mugla", "mentese", "bodrum", "fethiye", "marmaris", "milas", "yatagan", "ortaca", "dalaman", "koycegiz", "ula", "datca", "kavaklıdere", "kavaklidere", "seydikemer",
    "mus", "bulanik", "malazgirt", "varto", "haskoy", "korkut",
    "nevsehir", "urgup", "avanos", "gulşehir", "gulsehir", "derinkuyu", "acigol", "kozakli", "hacıbektas", "hacibektas",
    "nigde", "bor", "altunhisar", "camardi", "ciftlik", "ulukisla",
    "ordu", "altinordu", "unye", "fatsa", "persembe", "kumru", "korgan", "aybasti", "golkoy", "gurgentape", "ikizce", "kabaduz", "kabatas", "mesudiye", "camas", "catalpinar", "caybasi", "ulubey",
    "rize", "cayeli", "ardesen", "pazar", "findikli", "guneysu", "ikizdere", "iyidere", "kalkandere", "derepazari", "hemsin", "camlihemsin",
    "sakarya", "adapazari", "serdivan", "erenler", "akyazi", "hendek", "karasu", "pamukova", "sapanca", "geyve", "kaynarca", "kocaali", "ferizli", "karapurcek", "sogutlu", "tarakli", "arifiye",
    "samsun", "ilkadim", "atakum", "canik", "tekkekoy", "bafra", "carsamba", "vezirkopru", "terme", "havza", "kavak", "ladik", "salipazari", "asarcik", "ayvacik", "19mayis", "ondokuzmayis", "yakakent",
    "siirt", "kurtalan", "pervari", "baykan", "sirvan", "eruh", "tillo",
    "sinop", "boyabat", "ayancik", "duragan", "erfelek", "gerze", "saraydüzü", "sarayduzu", "turkeli", "dikmen",
    "sivas", "sarkisla", "yildizeli", "suşehri", "susehri", "gemerek", "gurun", "kangal", "zara", "divrigi", "altinyayla", "akincilar", "dogansar", "golova", "hafik", "imranli", "koyulhisar", "ulas",
    "tekirdag", "suleymanpasa", "corlu", "cerkezkoy", "kapakli", "ergene", "malkara", "hayrabolu", "muratli", "saray", "sarkoy", "marmaraereglisi",
    "tokat", "erbaa", "turhal", "niksar", "zile", "reşadiye", "resadiye", "almus", "artova", "basciftlik", "pazar", "sulusaray", "yesilyurt",
    "trabzon", "ortahisar", "akcaabat", "arsin", "arslan", "arakli", "besikduzu", "carsibasi", "dernekpazari", "duzkoy", "hayrat", "koprubasi", "macka", "of", "surmene", "tonya", "vakfikebir", "yomra", "salpazari", "salpazar",
    "tunceli", "pertek", "mazgirt", "hozat", "cemisgezek", "cemişgezek", "ovacik", "nazimiye", "pulur", "pulumur",
    "sanliurfa", "haliliye", "eyyubiye", "karakopru", "siverek", "viransehir", "suruc", "akcakale", "birecik", "bozova", "ceylanpinar", "halfeti", "harran", "hilvan",
    "usak", "banaz", "esme", "sivasli", "ulubey", "karahalli",
    "van", "ipekyolu", "tusba", "edremit", "ercis", "ozalp", "caldiran", "baskale", "muradiye", "gurpinar", "gevas", "bahcesaray", "saray",
    "yozgat", "sorgun", "akdagmadeni", "yerkoy", "bogazliyan", "sarıkaya", "sarikaya", "ciflik", "cayıralan", "cayiralan", "cadir", "candir", "kadisehri", "mekke", "saraykent", "sefaatl", "sefaatli", "yenifakili",
    "zonguldak", "eregli", "kdzeregli", "caycuma", "devrek", "kozlu", "alapli", "gokcebey", "kilimli",
    "aksaray", "ortakoy", "eskil", "guzelyurt", "agacoren", "guzel", "sariyahsi", "sultanhani",
    "bayburt", "aydinlar", "demirözü", "demirozu",
    "karaman", "ermenek", "sariveliler", "ayranci", "basyayla", "kazimkarabekir",
    "kirikkale", "yahsihan", "keskin", "delice", "sulakyurt", "bahsili", "baliseyh", "celebi", "karakecili",
    "batman", "kozluk", "sason", "gercus", "besiri", "hasankeyf",
    "sirnak", "cizre", "silopi", "idil", "uludere", "beytussebap", "guclukonak",
    "bartin", "amasra", "ulus", "kurucasile",
    "ardahan", "gole", "cildir", "hanak", "damal", "posof",
    "igdir", "tuzluca", "aralik", "karakoyunlu",
    "yalova", "cinarcik", "altinova", "armutlu", "ciftlikkoy", "termal",
    "karabuk", "safranbolu", "yenice", "eskipazar", "eflani", "ovacik",
    "kilis", "musabeyli", "elbeyli", "polateli",
    "osmaniye", "kadirli", "duzici", "bahce", "toprakkale", "hasanbeyli", "sumbas",
    "duzce", "akcakoca", "kaynasli", "golyaka", "cumayeri", "cilimli", "gumusova", "yigilca",
]

BIM_ADRESLERI = [
    "https://bim.adalet.gov.tr",
    "https://ankarabim.adalet.gov.tr",
    "https://istanbulbim.adalet.gov.tr",
    "https://izmirbim.adalet.gov.tr",
    "https://adabim.adalet.gov.tr",
    "https://adanabim.adalet.gov.tr",
    "https://antalyabim.adalet.gov.tr",
    "https://bursabim.adalet.gov.tr",
    "https://diyarbakirbim.adalet.gov.tr",
    "https://erzurumbim.adalet.gov.tr",
    "https://gaziantepbim.adalet.gov.tr",
    "https://konyabim.adalet.gov.tr",
    "https://samsunbim.adalet.gov.tr",
    "https://trabzonbim.adalet.gov.tr",
    "https://kayseribim.adalet.gov.tr",
    "https://malatyabim.adalet.gov.tr",
    "https://eskisehirbim.adalet.gov.tr",
    "https://denizlibim.adalet.gov.tr",
    "https://sakaryabim.adalet.gov.tr",
    "https://mersinbim.adalet.gov.tr",
    "https://vanbim.adalet.gov.tr",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}


def norm_tr(text: str) -> str:
    return text.lower().replace("İ", "i").replace("I", "ı").strip()


def load_json(path: str, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path: str, data) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


def extract_dates(text: str) -> list[date]:
    found: list[date] = []
    varsayilan_yil = date.today().year

    for m in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", text):
        g, a, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            found.append(date(y, a, g))
        except ValueError:
            pass

    for m in re.finditer(r"\b(\d{1,2})[./](\d{1,2})\b", text):
        g, a = int(m.group(1)), int(m.group(2))
        try:
            found.append(date(varsayilan_yil, a, g))
        except ValueError:
            pass

    ay_deseni = "|".join(sorted(AYLAR.keys(), key=len, reverse=True))
    for m in re.finditer(
        rf"\b(\d{{1,2}})\s+({ay_deseni})(?:\s+(\d{{4}}))?\b",
        norm_tr(text),
    ):
        g = int(m.group(1))
        ay = AYLAR[m.group(2)]
        y = int(m.group(3)) if m.group(3) else varsayilan_yil
        try:
            found.append(date(y, ay, g))
        except ValueError:
            pass

    return found


def tarih_uygun_mu(baslik: str, url: str) -> bool:
    metin = f"{baslik} {url.replace('-', ' ')}"
    tarihler = extract_dates(metin)
    if not tarihler:
        return True
    return max(tarihler) >= MIN_DATE


def icerik_uygun_mu(baslik: str) -> bool:
    t = norm_tr(baslik)
    if not t or len(t) < 6:
        return False
    guclu_sonuc = any(
        k in t
        for k in (
            "sonuç",
            "sonucu",
            "sonuçları",
            "sonuclari",
            "başarı listesi",
            "basari listesi",
            "kazanan",
        )
    )
    if not guclu_sonuc and any(red in t for red in RED_KELIMELERI):
        return False

    return any(kabul in t for kabul in KABUL_KELIMELERI)


def adliye_adi_cikar(url: str) -> str:
    host = urlparse(url).hostname or ""
    parca = host.split(".")[0]
    if not parca or parca in ("www", "adalet"):
        return "Adliye"
    return parca.replace("-", " ").title()


def telegram_gonder(mesaj: str) -> bool:
    if not BOT_TOKEN or not CHAT_ID:
        print("HATA: TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID eksik.")
        return False

    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHAT_ID,
        "text": mesaj,
        "disable_web_page_preview": False,
    }
    try:
        resp = requests.post(api_url, json=payload, timeout=10)
        if resp.status_code == 200 and resp.json().get("ok"):
            return True
        print(f"Telegram API hatasi ({resp.status_code}): {resp.text}")
        return False
    except Exception as e:
        print(f"Telegram baglanti hatasi: {e}")
        return False


def depodaki_siteleri_oku() -> list[str]:
    siteler: list[str] = []
    for dosya in SITE_DOSYALARI:
        if not os.path.exists(dosya):
            continue
        try:
            with open(dosya, "r", encoding="utf-8") as f:
                icerik = f.read().strip()
            if not icerik:
                continue
            if dosya.endswith(".json"):
                veri = json.loads(icerik)
                if isinstance(veri, list):
                    for item in veri:
                        if isinstance(item, str) and item.strip():
                            siteler.append(item.strip())
                        elif isinstance(item, dict):
                            u = item.get("url") or item.get("site") or item.get("link")
                            if isinstance(u, str) and u.strip():
                                siteler.append(u.strip())
            else:
                for satir in icerik.splitlines():
                    s = satir.strip()
                    if s and not s.startswith("#"):
                        siteler.append(s)
        except Exception:
            pass
    return siteler


def siteleri_al() -> list[str]:
    adaylar: list[str] = []

    for s in depodaki_siteleri_oku():
        url = s if s.startswith(("http://", "https://")) else f"https://{s}"
        adaylar.append(url.rstrip("/"))

    for yer in ILLER_VE_ILCELER:
        temiz = re.sub(r"[^a-z0-9-]", "", norm_tr(yer).replace(" ", ""))
        if temiz:
            adaylar.append(f"https://{temiz}.adalet.gov.tr")

    for bim in BIM_ADRESLERI:
        adaylar.append(bim.rstrip("/"))

    benzersiz: list[str] = []
    gorulen = set()
    for u in adaylar:
        if u not in gorulen:
            gorulen.add(u)
            benzersiz.append(u)
    return benzersiz


def siteden_duyuru_cek(session: requests.Session, site_url: str) -> list[tuple[str, str]]:
    sonuclar: list[tuple[str, str]] = []
    try:
        resp = session.get(site_url, headers=HEADERS, timeout=ISTEK_ZAMAN_ASIMI_SN)
        if resp.status_code != 200:
            return sonuclar
        resp.encoding = resp.apparent_encoding or "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")

        gorulen_link = set()
        for a in soup.find_all("a", href=True):
            baslik = " ".join(a.get_text(" ", strip=True).split())
            href = a["href"].strip()
            if not baslik or href.startswith(("#", "javascript:", "mailto:")):
                continue
            tam_url = urljoin(site_url.rstrip("/") + "/", href)
            if tam_url in gorulen_link:
                continue
            gorulen_link.add(tam_url)
            sonuclar.append((baslik, tam_url))
    except Exception:
        pass
    return sonuclar


def tek_tur_calistir(session: requests.Session, siteler: list[str], seen: set[str]) -> None:
    bugun_str = datetime.now(TZ).strftime("%d.%m.%Y")
    gonderilen = 0

    duyuru_havuzu: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=MAKS_ISCI) as executor:
        gelecekler = {
            executor.submit(siteden_duyuru_cek, session, site): site for site in siteler
        }
        for future in as_completed(gelecekler, timeout=90):
            try:
                duyuru_havuzu.extend(future.result(timeout=2))
            except Exception:
                pass

    yeni_kayit_var = False
    for baslik, link in duyuru_havuzu:
        if not icerik_uygun_mu(baslik):
            continue
        if not tarih_uygun_mu(baslik, link):
            continue

        parmak_izi = hashlib.sha256(f"{baslik}|{link}".encode("utf-8")).hexdigest()
        if parmak_izi in seen:
            continue

        adliye = adliye_adi_cikar(link)
        mesaj = (
            "⚖️ ADALET DUYURU SİSTEMİ\n\n"
            f"🏛️ {adliye}\n"
            f"📅 {bugun_str}\n"
            f"📌 {baslik}\n\n"
            f"🔗 DUYURUYU GÖRÜNTÜLE\n{link}"
        )
        if telegram_gonder(mesaj):
            seen.add(parmak_izi)
            yeni_kayit_var = True
            gonderilen += 1

    if yeni_kayit_var:
        save_json(SEEN_FILE, sorted(seen))

    saat_str = datetime.now(TZ).strftime("%H:%M:%S")
    print(f"[{saat_str}] Taranan: {len(siteler)} | Yeni mesaj: {gonderilen}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Tek tarama turu yapip cik")
    args = parser.parse_args()

    siteler = siteleri_al()
    seen = set(load_json(SEEN_FILE, []))
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=MAKS_ISCI,
        pool_maxsize=MAKS_ISCI,
        max_retries=0,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    if args.once:
        tek_tur_calistir(session, siteler, seen)
        return

    print(
        f"Saniyelik takip baslatildi. Hedef aralik: {TARAMA_ARALIGI_SN} sn. Durdurmak icin Ctrl+C."
    )
    while True:
        baslangic = time.monotonic()
        try:
            tek_tur_calistir(session, siteler, seen)
        except Exception as e:
            print(f"Tur hatasi: {e}")

        gecen = time.monotonic() - baslangic
        bekle = max(1.0, TARAMA_ARALIGI_SN - gecen)
        time.sleep(bekle)


if __name__ == "__main__":
    main()
