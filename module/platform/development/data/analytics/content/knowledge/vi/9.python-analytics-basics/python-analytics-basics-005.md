# Chuẩn hóa ngày, múi giờ và trường số khi nhập dữ liệu bán hàng

> **Nguyên tắc:** Muốn phân tích doanh số theo ngày, phải biết **ngày đó được tính tại múi giờ nào**, số tiền dùng **dấu phân cách và đơn vị tiền nào**, và bản ghi có hợp lệ không. Đừng để Python tự đoán cách hiểu chuỗi ngày hoặc tự chuyển mọi chuỗi tiền thành `float`.

Trong chương **Python cho phân tích cơ bản** của module **DATA_ANALYTICS**, người học biến câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu: dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, sau đó đề xuất khuyến nghị có căn cứ. Một pipeline nhập dữ liệu đáng tin phải chuẩn hóa thời điểm và trường số trước khi tính KPI. Nếu giao dịch 00:30 tại Việt Nam bị ghi sang ngày hôm trước hoặc “1.250.000” bị diễn giải thành con số khác, các biểu đồ và kết luận có thể sai dù công thức tổng hợp đúng.

**Sau bài học, bạn có thể:** thiết kế hợp đồng nhập dữ liệu bán hàng; giữ nguyên giá trị thô và phân tích ngày theo từng nguồn; phân biệt `tz_localize` với `tz_convert`; xử lý giờ mùa hè mơ hồ; chuẩn hóa dấu nhóm nghìn, dấu thập phân, tiền hoàn trả; dùng `Decimal` và pandas; cách ly bản ghi lỗi và đối soát tổng trước khi ra quyết định.

## 1. Bắt đầu từ câu hỏi kinh doanh

Giả sử một nền tảng cho thuê nhận giao dịch từ ứng dụng tại Việt Nam, API ở UTC, đối tác Mỹ và đối tác châu Âu. Nhóm vận hành hỏi:

> “**Giá trị giao dịch ròng theo ngày tại Việt Nam** là bao nhiêu, tách theo loại tiền, trên những giao dịch có thời điểm và số tiền hợp lệ?”

Muốn trả lời đúng, phải xác định rõ:

| Thành phần | Quy tắc trong bài |
|---|---|
| Một dòng là gì? | Một giao dịch, định danh duy nhất bằng `transaction_id`. |
| Thời điểm nghiệp vụ | `sold_at`: thời điểm giao dịch được ghi nhận theo định nghĩa đã duyệt, không phải `ingested_at` (giờ nạp dữ liệu). |
| Ngày báo cáo | Ngày theo `Asia/Ho_Chi_Minh`; lấy từ thời điểm đã chuyển múi giờ. |
| Đồng tiền | VND hoặc EUR; không cộng hai đơn vị này khi chưa quy đổi. |
| Số tiền nguồn | Chuỗi tiền dương; cách biểu diễn thay đổi theo source. |
| Dấu của giao dịch | `sale` có dấu dương, `refund` có dấu âm. |
| Giá trị ròng minh họa | Tổng tiền `sale` trừ `refund` trong từng currency và ngày. |
| Dòng lỗi | Đưa vào danh sách ngoại lệ có lý do, không tự điền tiền bằng 0 hoặc tự sửa ngày. |

**Chú ý về thuật ngữ:** “Giá trị giao dịch ròng” ở đây là một chỉ số minh họa, **chưa phải doanh thu kế toán, lợi nhuận hay tiền thực nhận sau mọi loại phí**. Mỗi KPI thực tế cần có chính sách thời điểm ghi nhận, thuế, phí, hủy, hoàn tiền và đối soát riêng.

### Dữ liệu thô phải giữ được ý nghĩa

Nên duy trì ít nhất các trường: `transaction_id`, `source`, `raw_time`, `raw_amount`, `currency`, `kind`, và nếu có thì `ingested_at`, phiên bản API, trạng thái giao dịch. Phần chuẩn hóa bổ sung `sold_at_utc`, `sold_at_hcm`, `business_date`, `signed_amount`, `error_reason`.

Một trường có tên `amount` không tự chứng minh nó là VND, là số nguyên hay là tiền hoàn trả đã mang dấu âm. Những quy tắc này phải đến từ **hợp đồng dữ liệu của nguồn**.

## 2. Bộ dữ liệu giả định và các chuẩn biểu diễn

Bảng dưới đây là **dữ liệu tự tạo để học**, không phải số liệu doanh nghiệp thật.

| ID | source | raw_time | raw_amount | currency | kind |
|---|---|---|---|---|---|
| T001 | app_vn | `2026-12-01 23:50:00` | `1.250.000` | VND | sale |
| T002 | api_utc | `2026-12-01T17:30:00Z` | `850000` | VND | sale |
| T003 | partner_us | `12/02/2026 08:15` | `1,500,000` | VND | sale |
| T004 | app_vn | `2026-12-02 10:05:00` | `100.000` | VND | refund |
| T005 | app_vn | `2026-12-02 11:00:00` | `750.000` | VND | sale |
| T006 | partner_eu | `02/12/2026 14:45` | `1.234,50` | EUR | sale |
| T007 | app_vn | `2026-12-02 14:00:00` | `không rõ` | VND | sale |
| T008 | app_vn | `2026-13-02 10:00:00` | `250.000` | VND | sale |

Quy tắc chính xác cho từng source:

| source | Định dạng thời gian | Múi giờ nguồn | Định dạng số |
|---|---|---|---|
| `app_vn` | `%Y-%m-%d %H:%M:%S` | Asia/Ho_Chi_Minh | Chấm nhóm nghìn; số nguyên VND. |
| `api_utc` | ISO 8601 **có Z/UTC offset** | Offset có trong chuỗi | Chỉ chữ số; số nguyên VND. |
| `partner_us` | `%m/%d/%Y %H:%M` | America/Los_Angeles | Phẩy nhóm nghìn; số nguyên VND. |
| `partner_eu` | `%d/%m/%Y %H:%M` | Europe/Berlin | Chấm nhóm nghìn và phẩy thập phân; EUR có hai số lẻ. |

Đối tác `partner_us` có thể báo tiền VND dù ở múi giờ Mỹ: **nơi ghi timestamp và currency là hai khái niệm độc lập**. Dữ liệu minh họa có 8 dòng, trong đó T007 sai định dạng số và T008 sai tháng (tháng 13). Không giả định hai dòng đó có giá trị 0.

Cẩn thận: `12/02/2026` theo `MM/DD/YYYY` là **02/12/2026**, còn `02/12/2026` theo `DD/MM/YYYY` cũng là **02/12/2026**. Nếu đảo quy tắc, dữ liệu sẽ chuyển sang **tháng 2** hoặc **tháng 12** không đúng ngữ cảnh.

## 3. Nhập dữ liệu giữ nguyên chuỗi gốc

Với CSV, chỉ rõ kiểu chuỗi cho các cột dễ bị tự chuyển kiểu:

```python
import pandas as pd

raw = pd.read_csv(
    "sales.csv",
    dtype={
        "transaction_id": "string",
        "source": "string",
        "raw_time": "string",
        "raw_amount": "string",
        "currency": "string",
        "kind": "string",
    },
    encoding="utf-8-sig",
    keep_default_na=False,
)
```

Ví dụ trên mô tả cách đọc **nếu đã có một tệp CSV**; bài thực hành hoàn chỉnh ở mục 7 tự tạo dữ liệu trong bộ nhớ và không cần tệp ngoài.

**Vì sao không vội ép kiểu?**

- Mã giao dịch `00123` là một **định danh**; nếu đọc thành số nguyên, hai số 0 đầu có thể mất.
- Chuỗi `1.250.000` không phải số chuẩn của Python; `float("1.250.000")` không hợp lệ.
- Một chuỗi không có offset như `2026-12-01 23:50:00` chưa đủ thông tin để biết thời điểm tuyệt đối.
- `keep_default_na=False` bảo toàn thêm nhiều biểu diễn thô; sau đó vẫn phải kiểm tra chuỗi trống, `N/A`, `null` hoặc giá trị do từng nguồn định nghĩa là thiếu.

Với Excel, cần phân biệt ô đã có kiểu ngày với ô chứa chuỗi văn bản và số serial ngày. Số serial của Excel, timestamp Unix theo giây, timestamp Unix theo mili-giây là **những kiểu dữ liệu khác nhau**; phải xác định hệ gốc và đơn vị trước khi chuyển.

## 4. Chuẩn hóa ngày: format cố định trước, thời điểm sau

### 4.1. Ngày và tháng có thể đảo nhau

Ví dụ chuỗi `03/04/2026` có thể là **03/04** hoặc **04/03** tùy định dạng. Chỉ dùng `pd.to_datetime(..., dayfirst=True)` trên dữ liệu nhiều nguồn không giải quyết được mơ hồ. Hãy chốt format theo source:

```python
from datetime import datetime

us_local = datetime.strptime("12/02/2026 08:15", "%m/%d/%Y %H:%M")
eu_local = datetime.strptime("02/12/2026 14:45", "%d/%m/%Y %H:%M")

assert us_local.date().isoformat() == "2026-12-02"
assert eu_local.date().isoformat() == "2026-12-02"
```

`datetime.strptime` tạo `datetime` **chưa có timezone** (*naive*) khi format không chứa offset. Phân tích thành ngày/giờ đúng **chưa đồng nghĩa** xác định đúng thời điểm tuyệt đối.

### 4.2. Naive và aware datetime

| Kiểu | Ví dụ | Điều còn cần làm |
|---|---|---|
| **Naive** | `2026-12-01 23:50:00` | Xác định timezone nguồn từ hợp đồng dữ liệu, sau đó gắn timezone. |
| **Aware** | `2026-12-01T17:30:00Z` | Đã có UTC offset; có thể chuyển sang timezone báo cáo. |

Một lỗi phổ biến là:

```python
# Không dùng nếu chuỗi naive thực chất là giờ địa phương Việt Nam.
wrong = pd.to_datetime("2026-12-01 23:50:00", utc=True)
```

Tham số `utc=True` ở đây **xem thời gian naive là UTC**. Trong khi dữ liệu `app_vn` ghi 23:50 theo giờ Việt Nam, tương ứng **16:50 UTC**, tức khác **7 giờ**.

### 4.3. Localize và convert không giống nhau

```python
import pandas as pd

raw_local = pd.Timestamp("2026-12-01 23:50:00")  # naive
hcm_aware = raw_local.tz_localize("Asia/Ho_Chi_Minh")
utc_aware = hcm_aware.tz_convert("UTC")

assert utc_aware.isoformat() == "2026-12-01T16:50:00+00:00"
```

- `tz_localize`: gắn ý nghĩa timezone cho thời gian đang **naive**.
- `tz_convert`: thay cách hiển thị của **cùng một thời điểm tuyệt đối** sang timezone khác.

Đổi sang UTC **không làm thay đổi thời điểm**, chỉ thay đồng hồ dùng để biểu diễn nó. **Ngày kinh doanh** phải lấy sau khi chuyển thời điểm UTC về `Asia/Ho_Chi_Minh`.

### 4.4. Giờ mùa hè và thời điểm địa phương mơ hồ

Việt Nam không có thay đổi giờ mùa hè trong thời kỳ hiện đại, nhưng Los Angeles và Berlin có. Một số giờ địa phương **không tồn tại** trong ngày chuyển sang giờ mùa hè; một số giờ **xuất hiện hai lần** trong ngày chuyển về giờ mùa đông.

Ví dụ, `2026-11-01 01:30:00` tại Los Angeles là một giờ bị lặp: có thể mang offset UTC−07:00 **hoặc** UTC−08:00. Nếu chuỗi nguồn không cung cấp offset hoặc mã thứ tự sự kiện đáng tin, nên **cách ly và yêu cầu làm rõ**, không tự chọn một lần xuất hiện.

Ở dữ liệu minh họa, ngày 02/12/2026:
- Los Angeles dùng UTC−08:00: `08:15` → `16:15 UTC` → `23:15 Việt Nam`.
- Berlin dùng UTC+01:00: `14:45` → `13:45 UTC` → `20:45 Việt Nam`.

Đừng gắn offset cố định `-08:00` cho mọi giao dịch Los Angeles trong năm; mùa hè offset có thể khác. Ưu tiên tên múi giờ theo cơ sở dữ liệu IANA, như `America/Los_Angeles` và `Europe/Berlin`, và kiểm tra giờ địa phương mơ hồ.

## 5. Chuẩn hóa trường số: nhóm nghìn, thập phân, currency và dấu

| Chuỗi | Quy tắc đã xác nhận | Giá trị số |
|---|---|---:|
| `1.250.000` | Việt Nam: dấu chấm nhóm nghìn, không phần lẻ | 1.250.000 VND |
| `1,500,000` | Mỹ: dấu phẩy nhóm nghìn, không phần lẻ | 1.500.000 VND |
| `1.234,50` | Châu Âu: dấu chấm nhóm nghìn, dấu phẩy thập phân | 1.234,50 EUR |
| `1,234.50` | Mỹ: dấu phẩy nhóm nghìn, dấu chấm thập phân | 1234.50 nếu hợp đồng nguồn quy định |
| `1.234` | Chưa có ngữ cảnh locale | **Mơ hồ**, không tự đoán là 1234 hay 1.234 |
| `không rõ` | Không đúng một định dạng số đã duyệt | **Không hợp lệ** |

Đừng chạy `replace(".", "").replace(",", ".")` cho tất cả nguồn. Nó xử lý được số kiểu châu Âu nhưng có thể làm sai số dùng dấu chấm thập phân.

### Tại sao dùng Decimal?

`float` biểu diễn nhiều số thập phân không chính xác tuyệt đối ở dạng nhị phân. Với tiền, ưu tiên `Decimal` tạo từ **chuỗi đã được kiểm tra**, hoặc số nguyên theo **đơn vị tiền nhỏ nhất** với quy tắc rõ ràng.

```python
from decimal import Decimal

price = Decimal("1234.50")
refund = Decimal("34.50")
assert price - refund == Decimal("1200.00")
```

Không mặc định mọi currency đều có hai số lẻ: VND trong ví dụ dùng số nguyên đồng, EUR dùng hai số lẻ. Nếu phải đổi EUR sang VND, cần tỷ giá, thời điểm áp dụng, nguồn tỷ giá và quy tắc làm tròn; **không cộng hai currency trực tiếp**.

### Quy tắc tiền hoàn trả

Trong bộ dữ liệu này, `raw_amount` luôn là **mức dương**. Cột `kind` quy định dấu khi tính ròng: `sale = +amount`, `refund = -amount`. Nếu nguồn khác đã gửi khoản hoàn tiền **mang dấu âm**, không được áp dụng lần nữa thành số dương. Quy tắc dấu là một phần của **hợp đồng nguồn**, không phải sự lựa chọn tùy ý khi viết code.

## 6. Quy trình xử lý đề xuất

```mermaid
flowchart TD
    A["Nhận dữ liệu, giữ chuỗi gốc và source"] --> B["Tra quy tắc format, timezone, currency"]
    B --> C{"Parse ngày + số tiền thành công?"}
    C -->|Không| D["Ghi ngoại lệ có nguyên nhân; không điền 0"]
    C -->|Có| E["Chuyển thời điểm về UTC"]
    E --> F["Chuyển sang múi giờ báo cáo; lấy business_date"]
    F --> G["Tính signed_amount theo kind bằng Decimal"]
    G --> H["Kiểm tra khóa, độ phủ, tổng và currency"]
    H --> I["Tổng hợp riêng ngày và currency"]
    D --> J["Theo dõi tỷ lệ lỗi; xử lý lại sau khi sửa nguồn"]
```

Các lớp nên tách: **raw** (không mất dữ liệu nguồn), **clean/normalized** (đã kiểm tra kiểu), **quarantine** (dòng lỗi) và **analytics** (KPI đã chốt định nghĩa). Không nên ghi đè dữ liệu raw chỉ vì bước chuẩn hóa đã tạo được kết quả nhìn hợp lý.

## 7. Mã Python/pandas tự chứa

Đoạn mã sau sử dụng đúng **tám giao dịch** và bốn quy tắc source ở mục 2. Cần Python 3.9+ và pandas; `zoneinfo` dựa vào cơ sở dữ liệu IANA của môi trường, một số hệ điều hành cần cài thêm gói `tzdata`. Ví dụ không truy cập dịch vụ bên ngoài hoặc sửa tệp.

```python
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import pandas as pd

raw_rows = [
    ("T001", "app_vn",     "2026-12-01 23:50:00",  "1.250.000", "VND", "sale"),
    ("T002", "api_utc",    "2026-12-01T17:30:00Z", "850000",    "VND", "sale"),
    ("T003", "partner_us", "12/02/2026 08:15",     "1,500,000", "VND", "sale"),
    ("T004", "app_vn",     "2026-12-02 10:05:00",  "100.000",   "VND", "refund"),
    ("T005", "app_vn",     "2026-12-02 11:00:00",  "750.000",   "VND", "sale"),
    ("T006", "partner_eu", "02/12/2026 14:45",     "1.234,50",  "EUR", "sale"),
    ("T007", "app_vn",     "2026-12-02 14:00:00",  "không rõ",  "VND", "sale"),
    ("T008", "app_vn",     "2026-13-02 10:00:00",  "250.000",   "VND", "sale"),
]
raw_df = pd.DataFrame(
    raw_rows,
    columns=[
        "transaction_id", "source", "raw_time",
        "raw_amount", "currency", "kind",
    ],
)

RULES = {
    "app_vn": {
        "format": "%Y-%m-%d %H:%M:%S",
        "timezone": "Asia/Ho_Chi_Minh",
        "numeric": "dot_group",
        "currency": "VND",
    },
    "api_utc": {
        "format": "iso_aware",
        "timezone": None,
        "numeric": "integer",
        "currency": "VND",
    },
    "partner_us": {
        "format": "%m/%d/%Y %H:%M",
        "timezone": "America/Los_Angeles",
        "numeric": "comma_group",
        "currency": "VND",
    },
    "partner_eu": {
        "format": "%d/%m/%Y %H:%M",
        "timezone": "Europe/Berlin",
        "numeric": "european_decimal",
        "currency": "EUR",
    },
}


def localize_strict(naive, name):
    """Không đoán khi một giờ địa phương trùng hoặc không tồn tại vì DST."""
    tz = ZoneInfo(name)
    possibilities = []
    for fold in (0, 1):
        candidate = naive.replace(tzinfo=tz, fold=fold)
        roundtrip = candidate.astimezone(timezone.utc).astimezone(tz)
        if (
            roundtrip.replace(tzinfo=None) == naive
            and roundtrip.fold == fold
        ):
            possibilities.append(candidate)
    if len(possibilities) != 1:
        raise ValueError("Giờ địa phương mơ hồ hoặc không tồn tại")
    return possibilities[0]


def parse_time_utc(value, rule):
    if rule["format"] == "iso_aware":
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError("ISO 8601 phải có UTC offset")
        return parsed.astimezone(timezone.utc)

    naive = datetime.strptime(value, rule["format"])
    return localize_strict(naive, rule["timezone"]).astimezone(timezone.utc)


def parse_money(value, numeric_format):
    text = str(value).strip()
    if not text:
        raise ValueError("Thiếu số tiền")

    if numeric_format == "dot_group":
        if not re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+)", text):
            raise ValueError("Định dạng số kiểu VN không hợp lệ")
        normalized = text.replace(".", "")

    elif numeric_format == "comma_group":
        if not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d+)", text):
            raise ValueError("Định dạng số nhóm phẩy không hợp lệ")
        normalized = text.replace(",", "")

    elif numeric_format == "integer":
        if not re.fullmatch(r"\d+", text):
            raise ValueError("Định dạng số nguyên không hợp lệ")
        normalized = text

    elif numeric_format == "european_decimal":
        if not re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2}", text):
            raise ValueError("Số EUR phải có hai chữ số thập phân")
        normalized = text.replace(".", "").replace(",", ".")

    else:
        raise ValueError("Chưa có quy tắc định dạng số")

    result = Decimal(normalized)
    if result <= 0:
        raise ValueError("Tiền nguồn phải dương theo hợp đồng ví dụ")
    return result


valid = []
rejected = []

for row in raw_df.to_dict("records"):
    try:
        rule = RULES[row["source"]]
        if row["currency"] != rule["currency"]:
            raise ValueError("Currency không khớp hợp đồng nguồn")
        if row["kind"] not in ("sale", "refund"):
            raise ValueError("Loại giao dịch không hợp lệ")

        instant = parse_time_utc(row["raw_time"], rule)
        amount = parse_money(row["raw_amount"], rule["numeric"])

        valid.append({
            **row,  # Bảo toàn cả các giá trị raw để truy vết.
            "sold_at_utc": instant,
            "signed_amount": amount if row["kind"] == "sale" else -amount,
        })
    except (ValueError, KeyError, TypeError, InvalidOperation) as exc:
        rejected.append({
            **row,
            "error_reason": f"{type(exc).__name__}: {exc}",
        })

valid_df = pd.DataFrame(valid)
rejected_df = pd.DataFrame(rejected)

valid_df["sold_at_utc"] = pd.to_datetime(
    valid_df["sold_at_utc"], utc=True
)
valid_df["sold_at_hcm"] = valid_df["sold_at_utc"].dt.tz_convert(
    "Asia/Ho_Chi_Minh"
)
valid_df["business_date"] = valid_df["sold_at_hcm"].dt.date.astype(str)

# Decimal được giữ dạng object; nhóm riêng mỗi currency.
daily = (
    valid_df.groupby(["business_date", "currency"], as_index=False)
    .agg(
        transaction_count=("transaction_id", "nunique"),
        net_amount=("signed_amount", "sum"),
    )
    .sort_values(["business_date", "currency"])
)

assert len(raw_df) == 8
assert len(valid_df) == 6
assert len(rejected_df) == 2
assert valid_df["transaction_id"].is_unique
assert set(rejected_df["transaction_id"]) == {"T007", "T008"}

expected = {
    ("2026-12-01", "VND"): Decimal("1250000"),
    ("2026-12-02", "VND"): Decimal("3000000"),
    ("2026-12-02", "EUR"): Decimal("1234.50"),
}
actual = {
    (r.business_date, r.currency): r.net_amount
    for r in daily.itertuples(index=False)
}
assert actual == expected

print(valid_df[
    ["transaction_id", "sold_at_utc", "sold_at_hcm",
     "business_date", "currency", "signed_amount"]
].to_string(index=False))
print("\nTheo ngày và currency:\n", daily.to_string(index=False))
print("\nDòng lỗi:\n", rejected_df[
    ["transaction_id", "error_reason"]
].to_string(index=False))
```

**Vì sao mã dùng những lựa chọn này?**

1. `RULES` là **hợp đồng nguồn có thể kiểm tra**, không phải phỏng đoán từ dữ liệu. Nếu format nguồn đổi, phải cập nhật phiên bản quy tắc và kiểm tra lại dữ liệu lịch sử chịu ảnh hưởng.
2. `parse_time_utc` đưa tất cả instant hợp lệ về UTC, nhưng chỉ sau khi biết timezone nguồn. `localize_strict` không tự chọn offset trong các giờ DST mơ hồ.
3. `parse_money` kiểm tra **hình thức chuỗi theo locale** trước khi bỏ dấu nhóm nghìn hoặc đổi dấu thập phân. Giá trị âm bị từ chối vì hợp đồng mẫu quy định nguồn gửi số dương, sau đó mới xác định dấu bằng `kind`.
4. `rejected_df` giữ dòng lỗi cùng `transaction_id`, `source` và `error_reason`. Không thể báo cáo “số đúng” nếu chưa biết dữ liệu nào bị loại và mức ảnh hưởng có thể có.
5. `groupby(["business_date","currency"])` ngăn việc cộng một số EUR với một số VND; `signed_amount` dùng `Decimal` để giữ chính xác số thập phân.
6. Các `assert` dùng để đối chiếu **ví dụ**, không thay thế hệ thống kiểm tra tự động, giám sát chất lượng và cảnh báo trong sản xuất.

**Giới hạn quan trọng:** Mã mới kiểm tra tính duy nhất của `transaction_id` trên **tập valid**. Trong hệ thống thật phải phát hiện trùng khóa trên **tập raw**, phân biệt giao dịch và sự kiện retry, đồng thời đối soát trạng thái nghiệp vụ. Các quy tắc ở đây chỉ phù hợp cho đúng bốn loại source/currency giả định.

## 8. Kết quả dự kiến và đối chiếu bằng tay

### Thời điểm sau chuẩn hóa

| ID | UTC | Giờ Việt Nam | Ngày kinh doanh | Số tiền có dấu |
|---|---|---|---|---:|
| T001 | 01/12 16:50 | 01/12 23:50 | **01/12/2026** | +1.250.000 VND |
| T002 | 01/12 17:30 | 02/12 00:30 | **02/12/2026** | +850.000 VND |
| T003 | 02/12 16:15 | 02/12 23:15 | **02/12/2026** | +1.500.000 VND |
| T004 | 02/12 03:05 | 02/12 10:05 | **02/12/2026** | −100.000 VND |
| T005 | 02/12 04:00 | 02/12 11:00 | **02/12/2026** | +750.000 VND |
| T006 | 02/12 13:45 | 02/12 20:45 | **02/12/2026** | +1.234,50 EUR |
| T007 | Thời điểm hợp lệ | — | — | **Số tiền lỗi; cách ly** |
| T008 | **Tháng 13 không hợp lệ** | — | — | **Cách ly** |

Toàn bộ thời gian trong bảng này thuộc tháng 12/2026. Số giờ tại Los Angeles được tính theo offset mùa đông UTC−08:00 và Berlin theo UTC+01:00, sau đó chuyển về Việt Nam UTC+07:00.

Điểm kiểm tra chính: T002 có **ngày UTC 01/12** nhưng **ngày kinh doanh Việt Nam 02/12**. Nếu nhóm theo ngày UTC trước khi chuyển múi giờ, một phần doanh số sẽ bị ghi sai ngày.

### Tổng hợp theo ngày Việt Nam

| business_date | currency | Số giao dịch hợp lệ | net_amount |
|---|---|---:|---:|
| 2026-12-01 | VND | 1 | **1.250.000 VND** |
| 2026-12-02 | EUR | 1 | **1.234,50 EUR** |
| 2026-12-02 | VND | 4 | **3.000.000 VND** |

Tính tay nhóm VND ngày 02/12:

```text
T002  +850.000
T003 +1.500.000
T004  -100.000  (refund)
T005  +750.000
----------------
Tổng +3.000.000 VND
```

Đầu vào có **8 dòng**, **6 dòng hợp lệ**, **2 dòng cách ly**. Tỷ lệ bản ghi hợp lệ trong mẫu nhỏ là **6/8 = 75%**. Đây chỉ là **chỉ số chất lượng nhập**, không phải tỷ lệ chuyển đổi, độ chính xác doanh thu hay tỷ lệ thành công của kinh doanh.

**Không cộng EUR vào VND.** Muốn giá trị tổng trên một đồng tiền, cần tỷ giá hợp lệ theo ngày/giờ áp dụng và quy tắc làm tròn đã được phê duyệt; sau đó vẫn giữ giá trị tiền gốc để đối soát.

## 9. Các lỗi nhập dữ liệu thường gặp

| Cách xử lý sai | Rủi ro | Cách làm phù hợp |
|---|---|---|
| `pd.to_datetime(..., errors="coerce")` rồi xóa tất cả `NaT` | Giao dịch lỗi bị mất âm thầm. | Lưu bảng ngoại lệ và tỷ lệ lỗi theo source, ngày, phiên bản. |
| `pd.to_numeric(..., errors="coerce").fillna(0)` | Số tiền không biết bị biến thành 0. | Phân biệt thiếu dữ liệu với tiền thực sự bằng 0. |
| `utc=True` trên mọi chuỗi naive | Xem giờ địa phương là UTC, lệch giờ/ngày. | Gắn đúng timezone nguồn trước khi chuyển UTC. |
| Một `dayfirst` chung cho các source | Chuỗi ngày/tháng mơ hồ bị đảo. | Chỉ rõ format theo từng source. |
| Dùng `float` cho tổng tiền thập phân | Có thể tạo sai số biểu diễn nhị phân. | `Decimal` hoặc đơn vị nhỏ nhất với chính sách làm tròn. |
| Bỏ mọi dấu chấm/phẩy trong tiền | `1.234,50` có thể thành `123450`, sai 100 lần. | Parse theo dấu thập phân và dấu nhóm đã được quy định. |
| Gộp VND và EUR bằng `sum()` | Cộng các đơn vị không tương thích. | Nhóm theo currency hoặc quy đổi có kiểm soát. |
| Hoàn tiền bị cộng dương | Giá trị ròng bị thổi phồng. | Chốt quy tắc dấu theo source và giao dịch. |
| Gộp các dòng có cùng timestamp | Hai giao dịch thật có thể cùng giây. | Khử trùng lặp theo khóa sự kiện/giao dịch, không theo timestamp. |
| Lấy `ingested_at` làm thời điểm bán | Đơn đến muộn bị chuyển sang kỳ khác. | Phân biệt business time và ingestion time. |
| Dùng số ngày tháng mặc định của máy chạy | Mỗi môi trường cho một KPI khác. | Cố định timezone báo cáo trong hợp đồng dữ liệu. |

### Lỗi định dạng khác bất thường nghiệp vụ

Một đơn 100 triệu đồng có thể lớn nhưng hoàn toàn hợp lệ. Một chuỗi `1.250.000` có thể nhỏ hoặc lớn tùy cách đọc. Hãy xử lý **lỗi kiểu và hợp đồng nguồn** trước; phát hiện outlier kinh doanh sau bằng tiêu chí thống kê và nghiệp vụ rõ ràng. Không tùy ý xóa giá trị lớn chỉ vì muốn biểu đồ trơn tru hơn.

## 10. Ngày kinh doanh, khoảng lọc và dữ liệu đến muộn

### Đừng dùng 23:59:59 làm cận cuối

Khi lọc toàn bộ giao dịch của ngày 02/12 tại Việt Nam, dùng khoảng nửa mở:

```text
[2026-12-02 00:00:00 Asia/Ho_Chi_Minh,
 2026-12-03 00:00:00 Asia/Ho_Chi_Minh)
```

Hai mốc chuyển sang UTC thành:

```text
[2026-12-01 17:00:00Z, 2026-12-02 17:00:00Z)
```

Sau đó lọc cột `sold_at_utc` bằng điều kiện `>= start_utc` và `< end_utc`. Cách này không bỏ qua giao dịch phát sinh ở mili-giây cuối ngày, cũng không đếm ranh giới hai lần.

Đối với timezone có DST, **một ngày địa phương có thể dài 23 hoặc 25 giờ**. Khi dựng khoảng theo ngày, tạo **hai mốc đầu ngày địa phương** rồi chuyển sang UTC, không mặc định cộng 24 giờ vào mốc UTC.

### Event time và ingestion time

`sold_at` là thời điểm nghiệp vụ; `ingested_at` là lúc hệ thống phân tích nhận dữ liệu. Một giao dịch phát sinh cuối ngày 02/12 nhưng tới kho dữ liệu ngày 03/12 vẫn thuộc ngày bán theo quy tắc `sold_at`. Pipeline phải có quy định **watermark**, thời gian chốt số và xử lý bản ghi tới muộn; nếu không, số liệu của ngày đã báo cáo có thể thay đổi mà không có hoạt động kinh doanh mới.

### Timestamps có đơn vị khác nhau

Unix epoch theo giây và mili-giây không cùng đơn vị. Excel có hệ serial ngày riêng. Không suy diễn đơn vị từ độ dài chuỗi khi không có hợp đồng nguồn; một lỗi nhân 1.000 có thể biến timestamp thành ngày rất xa quá khứ/tương lai.

Nếu business yêu cầu biết giá trị **tại thời điểm báo cáo cũ**, phải lưu snapshot hoặc lịch sử sửa dữ liệu. Một bảng có giá trị hiện tại sau backfill chưa chắc tái hiện đúng những gì hệ thống biết vào lúc chốt báo cáo lần trước.

## 11. Bộ kiểm tra chất lượng nên tự động hóa

| Kiểm tra | Điều kiện và hướng xử lý |
|---|---|
| **Tính đầy đủ** | Đếm raw = valid + rejected; ghi lại bản ghi lỗi và nguyên nhân. |
| **Khóa duy nhất** | `transaction_id` hoặc khóa nghiệp vụ theo hợp đồng không được trùng bất hợp lệ; kiểm tra cả raw, không chỉ valid. |
| **Format timestamp** | Mỗi source có cấu hình và phiên bản; ngày tháng sai hoặc giờ DST mơ hồ được cách ly. |
| **Múi giờ** | Nguồn aware phải có offset; nguồn naive phải có timezone cấu hình đáng tin. |
| **Currency** | Mã tiền nằm trong danh sách hợp lệ; chỉ cộng sau khi nhóm theo currency hoặc đã quy đổi đúng. |
| **Trường số** | Kiểm tra chuỗi đúng locale; không tự đổi `NULL`/chuỗi không rõ thành 0. |
| **Dấu giao dịch** | `sale` và `refund` áp quy tắc nhất quán; phát hiện nguồn đã mang dấu âm để không đảo dấu hai lần. |
| **Kiểm tra tổng** | Tổng các nhóm ngày/currency đối chiếu với tổng signed_amount của cùng tập valid và currency. |
| **Theo dõi theo source** | Cảnh báo tỷ lệ bản ghi bị loại tăng sau khi đổi phiên bản API/CSV. |
| **Cửa sổ theo dõi** | Ngày đang chờ giao dịch đến muộn được gắn nhãn **sơ bộ**, tránh coi là đã chốt. |

Đối với bộ dữ liệu giả định: 8 dòng raw, 6 hợp lệ, 2 ngoại lệ (T007 lỗi tiền; T008 lỗi thời gian); ba nhóm tổng hợp theo ngày/currency. Không thể tính chắc giá trị giao dịch thực sự bị thiếu bởi T007 nếu chuỗi tiền của nó không xác định được; cần đối soát tại nguồn.

**Thông điệp ngắn cho người ra quyết định:**

> “Trong tám dòng đầu vào, sáu dòng được chuẩn hóa đầy đủ về thời gian và số tiền; hai dòng được cách ly để xác minh. Theo ngày Việt Nam, bốn giao dịch VND hợp lệ trong ngày 02/12 tạo tổng ròng 3.000.000 đồng. Có một giao dịch EUR 1.234,50 được báo riêng. Đây là tổng trên tập dữ liệu hợp lệ, **chưa phải xác nhận đã thu thập đầy đủ mọi giao dịch của kỳ**.”

## 12. Dữ liệu chuẩn hóa phục vụ phân tích như thế nào?

- **Khám phá dữ liệu:** so sánh lượng giao dịch, giá trị ròng và tỷ lệ lỗi theo ngày, source, currency, phân khúc. Phải kiểm tra sự khác biệt do múi giờ trước khi gọi một ngày là “suy giảm”.
- **Kiểm định giả thuyết:** dùng cùng định nghĩa sự kiện, mốc thời gian và đơn vị quan sát giữa các nhóm. Retry và bản ghi trùng có thể làm sai số quan sát và độ bất định.
- **Phân khúc:** tính tổng giao dịch hoặc giá trị theo khách hàng chỉ sau khi đối soát currency và định danh khách.
- **Dự báo:** tránh huấn luyện trên chuỗi ngày có nhiều dòng bị cách ly hay dữ liệu chưa chốt; các ngày thiếu có thể gây ra “đáy” giả.
- **Khuyến nghị có căn cứ:** luôn đi kèm quy mô dữ liệu, tình trạng ngoại lệ và tác động có thể có lên KPI. Chuẩn hóa tốt không thay thế thiết kế phân tích nhân quả hoặc quy tắc tài chính.

## 13. Bài tập tự kiểm tra

Hãy dùng bảng tám dòng và hợp đồng nguồn ở mục 2; tự giải trước khi đọc gợi ý.

**Bài 1 — Chuyển ngày:** T002 có `2026-12-01T17:30:00Z`. `business_date` tại Việt Nam là ngày nào? Tại sao không lấy ngày UTC ngay từ chuỗi?

**Bài 2 — Parse số:** Hãy chuẩn hóa `1.250.000` của app_vn, `1,500,000` của partner_us và `1.234,50` của partner_eu. Ba giá trị này có thể cộng trực tiếp không?

**Bài 3 — Tổng ròng:** Tính tổng tiền VND ngày 02/12 từ T002, T003, T004 và T005. Vì sao T004 là số âm khi `raw_amount` dương?

**Bài 4 — Dòng lỗi:** Với T007 và T008, vì sao không dùng `fillna(0)` hoặc tự đổi tháng 13? Một bản ghi ngoại lệ nên lưu tối thiểu thông tin gì?

**Bài 5 — DST:** Los Angeles gửi `2026-11-01 01:30:00` nhưng không có offset. Tại sao một chuỗi này có thể đại diện hai thời điểm UTC khác nhau? Cần thêm dữ liệu gì?

**Bài 6 — Khoảng ngày:** Hãy viết cận dưới và cận trên UTC để lọc toàn bộ giao dịch ngày 02/12/2026 tại Việt Nam theo khoảng nửa mở.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** 17:30 UTC + 7 giờ = **00:30 ngày 02/12/2026** tại Việt Nam. Nhóm theo ngày UTC sẽ chuyển sai sang **01/12**.
- **Bài 2:** **1.250.000 VND**, **1.500.000 VND**, **1.234,50 EUR**. Không cộng trực tiếp VND và EUR khi chưa có tỷ giá, thời điểm và quy tắc quy đổi.
- **Bài 3:** `850.000 + 1.500.000 − 100.000 + 750.000 = 3.000.000 VND`. `refund` mang dấu âm theo hợp đồng nguồn.
- **Bài 4:** **Cách ly và đối soát với nguồn**. Lưu ít nhất ID, source, giá trị thô, loại lỗi, thời điểm phát hiện và trạng thái xử lý; không biến lỗi thành tiền 0.
- **Bài 5:** Trong ngày chuyển về giờ mùa đông, giờ 01:30 xuất hiện hai lần với offset UTC−07:00 và UTC−08:00. Cần timestamp UTC/offset hoặc thứ tự nghiệp vụ đủ tin cậy.
- **Bài 6:** Theo giờ Việt Nam, khoảng `[02/12 00:00, 03/12 00:00)`; UTC tương ứng `[2026-12-01 17:00Z, 2026-12-02 17:00Z)`. Lọc `>= start_utc` và `< end_utc`.

</details>

## Ghi nhớ

- **Giữ dữ liệu thô**, gắn mọi phép chuyển đổi với định dạng và timezone được nguồn xác nhận.
- `tz_localize` gắn múi giờ cho thời gian naive, `tz_convert` đổi cách hiển thị một thời điểm aware; **ngày kinh doanh** phải được lấy sau khi đổi về múi giờ báo cáo.
- Phải phân biệt **dấu nhóm nghìn, dấu thập phân, currency và dấu của hoàn tiền**; xử lý tiền bằng `Decimal` hoặc đơn vị nhỏ nhất theo quy tắc.
- Dòng không hợp lệ cần được **cách ly, đếm, giải thích và có thể xử lý lại**, không bị tự sửa hoặc bỏ âm thầm.
- Trước khi dùng dữ liệu bán hàng cho KPI, kiểm tra **khóa giao dịch, độ phủ, múi giờ, currency, tổng đối soát và thời điểm chốt số**.

