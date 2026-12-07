# Lưu trữ theo UTC và hiển thị theo múi giờ người dùng

> **Chương:** Nền tảng thời gian  
> **Phạm vi:** InfluxDB cho metrics, cảm biến và sự kiện; áp dụng nguyên tắc thời gian cho line protocol, truy vấn InfluxQL/Flux/SQL, Telegraf, dashboard và cảnh báo.  
> **Nguyên tắc cốt lõi:** Một thời điểm xảy ra sự kiện là duy nhất trên trục thời gian. Lưu và trao đổi thời điểm đó dưới dạng UTC/Unix timestamp; chỉ chuyển sang múi giờ phù hợp khi người dùng xem, hoặc khi nghiệp vụ định nghĩa một khoảng theo **lịch địa phương**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thời điểm tuyệt đối (instant)**, **giờ trên đồng hồ (local wall time)**, **UTC offset** và **múi giờ IANA**.
2. Giải thích tại sao InfluxDB nên nhận timestamp có offset/UTC hoặc Unix epoch rõ đơn vị, thay vì chuỗi ngày giờ không có múi giờ.
3. Tính đúng khoảng truy vấn “ngày 01/01 tại TP.HCM” từ ngày địa phương sang khoảng UTC; không lẫn một ngày địa phương với 24 giờ bắt đầu lúc 00:00 UTC.
4. Xử lý thời điểm trùng hoặc không tồn tại khi đổi giờ mùa hè (DST), thống nhất dữ liệu cảm biến và thông tin hiển thị cho người dùng ở nhiều quốc gia.
5. Áp dụng chính xác vào InfluxDB 1.x (InfluxQL), 2.x (Flux) và InfluxDB 3 (SQL/InfluxQL), Telegraf, API và dashboard.
6. Phát hiện lỗi phổ biến: lệch bảy giờ, nhân/chia nhầm `s/ms/ns`, timestamp tương lai, chuyển múi giờ hai lần, nhóm dữ liệu theo sai ngày.

## 2. Bốn khái niệm dễ nhầm

Giả sử gateway ở TP.HCM ghi nhận nhiệt độ đúng lúc **07:00 ngày 01/01/2025 theo giờ địa phương**:

| Biểu diễn | Giá trị | Ý nghĩa |
|---|---|---|
| Local wall time | `2025-01-01 07:00:00` | Chưa xác định được instant nếu thiếu timezone/offset |
| Local time kèm offset | `2025-01-01T07:00:00+07:00` | Một instant xác định, địa phương nhanh hơn UTC bảy giờ |
| UTC theo RFC 3339 | `2025-01-01T00:00:00Z` | Cùng instant; `Z` nghĩa là UTC/offset `+00:00` |
| Unix timestamp (giây) | `1735689600` | Số giây kể từ mốc 1970-01-01T00:00:00Z |
| Unix timestamp (mili giây) | `1735689600000` | Cùng instant ở đơn vị milliseconds |
| Unix timestamp (nano giây) | `1735689600000000000` | Cùng instant ở đơn vị nanoseconds |

**Instant** là một điểm duy nhất trên trục thời gian. Local wall time là cách một đồng hồ tại nơi nào đó hiển thị instant. Từ local wall time đơn thuần có thể **không** suy ra instant chính xác.

**UTC offset** như `+07:00` nói một mốc lệch bao xa so với UTC **tại thời điểm đó**. **IANA time zone** như `Asia/Ho_Chi_Minh`, `Asia/Tokyo`, `Europe/Berlin` hoặc `America/New_York` là một bộ quy tắc lịch sử và tương lai (bao gồm DST ở những nơi áp dụng). Một offset cố định không thay thế được timezone IANA cho mọi ngày.

Ví dụ khác của TP.HCM:

~~~text
2025-01-01T00:00:00+07:00
  = 2024-12-31T17:00:00Z
  = 1735664400 giây kể từ Unix epoch
~~~

Hai chuỗi trên mô tả **cùng một sự kiện**, dù tên ngày khác nhau. Nếu lấy chuỗi local `00:00` rồi gắn thêm `Z` mà không chuyển đổi, ta đã làm sự kiện lệch **7 giờ**.

### 2.1. “Lưu UTC” thực sự nghĩa là gì?

Trong InfluxDB, timestamp trong point biểu diễn một **instant**, thường nhận theo Unix epoch với độ chính xác cấu hình tại API ghi. Bản thân một số Unix timestamp không chứa tên vùng như `Asia/Ho_Chi_Minh`. Cùng một point có thể được hiển thị ở bất kỳ múi giờ nào mà không đổi dữ liệu gốc.

“Lưu UTC” nghĩa là:

- Chuẩn hóa dữ liệu đầu vào thành **instant chính xác** trước khi ghi, với offset rõ ràng nếu nhận chuỗi ngày giờ.
- Khi sử dụng line protocol, chuyển timestamp sang **epoch theo đúng precision** của request.
- Khi API/app cần biểu diễn bằng văn bản, ưu tiên RFC 3339 kèm `Z` hoặc offset đầy đủ; không phát ra chuỗi thời gian “naive”.
- Lưu **IANA timezone gắn với người dùng/địa điểm/thiết bị** tại lớp metadata nếu nghiệp vụ cần tính ngày địa phương hoặc lịch hẹn. Đây là thuộc tính khác với instant của từng point.

Không cần và cũng không nên tạo một cơ sở dữ liệu riêng “múi giờ Việt Nam” và một cơ sở dữ liệu khác “múi giờ Mỹ” chỉ để phục vụ dashboard.

### 2.2. Ba loại thời gian trong pipeline

| Loại | Ví dụ | Sử dụng |
|---|---|---|
| **Event time** | Cảm biến đo lúc `2025-01-01T00:00:00Z` | Timestamp chính của point dùng cho phân tích chuỗi thời gian |
| **Ingest time** | Server nhận dữ liệu lúc `2025-01-01T00:00:04Z` | Đo trễ đường truyền, kiểm soát pipeline; có thể lưu metadata riêng |
| **Processing/alert time** | Rule chạy lúc `2025-01-01T00:00:10Z` | Đánh giá độ trễ cảnh báo, quan sát công việc xử lý |

Trong IoT, gateway có thể mất mạng 30 phút rồi gửi bù. Nếu server gắn thời gian nhận thay cho event time, đường nhiệt độ sẽ xuất hiện một “cụm” điểm sai thời điểm. Khi biết thời điểm đo đáng tin cậy, hãy **gửi timestamp đo thực tế**. Khi thiết bị không có đồng hồ chính xác, cần ghi rõ độ tin cậy/độ trễ của nguồn timestamp trước khi sử dụng cho báo cáo.

## 3. Hành trình một point: từ thiết bị đến biểu đồ

~~~mermaid
flowchart LR
    A["Cảm biến/gateway<br/>Event instant + local offset"] --> B["Chuẩn hóa<br/>UTC/epoch + precision"]
    B --> C["Telegraf / API ghi<br/>line protocol"]
    C --> D["InfluxDB<br/>timestamp tuyệt đối"]
    D --> E["Query<br/>lọc khoảng UTC"]
    E --> F["API / Dashboard<br/>đổi sang IANA timezone"]
    G["Metadata<br/>site/user timezone"] --> F
    G --> H["Tính ranh giới<br/>ngày địa phương"]
    H --> E
~~~

Pipeline có hai luồng khác nhau:

1. **Dữ liệu quan sát:** từ event time → UTC/epoch → lưu → truy vấn.
2. **Ngữ cảnh trình bày:** timezone của người dùng hoặc nhà máy → tính ranh giới ngày/nhãn biểu đồ.

Quy tắc quan trọng nhất là **không đổi múi giờ hai lần**. Server không “cộng 7 giờ vào Unix timestamp để người Việt xem cho đúng”; server giữ instant, còn giao diện chuyển cách biểu diễn.

## 4. UTC, RFC 3339 và độ chính xác timestamp trong InfluxDB

InfluxDB line protocol có cấu trúc:

~~~text
measurement,tag_key=tag_value field_key=field_value[,field_key=field_value] timestamp
~~~

Ví dụ đo lúc 07:00 ở TP.HCM (= 00:00 UTC):

~~~text
factory_sensor,site=hcm,device=s17 temperature=28.6,humidity=62.1,online=true 1735689600000000000
~~~

- `factory_sensor` là measurement (trên InfluxDB 3, được truy vấn như một table).
- `site` và `device` là **tags** để phân loại/lọc/nhóm.
- `temperature`, `humidity`, `online` là **fields** chứa giá trị đo.
- `1735689600000000000` là **epoch nanoseconds**, thuộc instant `2025-01-01T00:00:00Z`.

### 4.1. Precision là một phần của hợp đồng API

| Precision | Viết tắt | Timestamp cho instant ví dụ |
|---|---|---|
| Giây | `s` | `1735689600` |
| Mili giây | `ms` | `1735689600000` |
| Micro giây | `us` hoặc `µs` tùy API | `1735689600000000` |
| Nano giây | `ns` | `1735689600000000000` |

**Sai precision tạo dữ liệu sai ngày hoặc bị loại**. Ví dụ gửi `1735689600` (giây) tới endpoint đang hiểu giá trị là `ns` thì kết quả rơi về gần mốc năm 1970, không phải ngày 01/01/2025. Một số engine/API từ chối timestamp ngoài khoảng hỗ trợ; không mặc định server sẽ tự đoán đúng đơn vị.

Trong InfluxDB 1.x, endpoint `/write` dùng tham số `precision`; trong InfluxDB 2.x, endpoint `/api/v2/write` cũng có `precision`; InfluxDB 3 Core/Enterprise có các endpoint ghi line protocol tương ứng với sản phẩm và hỗ trợ xác định precision. Nếu không chỉ định, **phải tra mặc định của endpoint/client đang dùng**, không dựa vào số chữ số để đoán.

Ví dụ request theo **InfluxDB 2.x** (dùng đúng host, bucket, organization và token v2):

~~~http
POST /api/v2/write?org=plant-team&bucket=metrics_30d&precision=ns HTTP/1.1
Host: influxdb.example.internal:8086
Authorization: Token <ACCESS_TOKEN>
Content-Type: text/plain

factory_sensor,site=hcm,device=s17 temperature=28.6 1735689600000000000
~~~

Đây là **ví dụ giao thức v2**; không tự áp dụng `org/bucket` cho native API của InfluxDB 3 Core hoặc cho mọi dịch vụ Cloud v3. InfluxDB 3 có các compatibility write APIs, nhưng tên database/bucket và cách xác thực cần đối chiếu đúng phiên bản/sản phẩm.

### 4.2. Tránh timestamp số mất precision ở JavaScript

Timestamp `ns` như `1735689600000000000` **lớn hơn** `Number.MAX_SAFE_INTEGER` của JavaScript. Đừng đọc nó từ JSON như một số thực rồi mong giữ từng nanosecond:

~~~javascript
// Giữ nanoseconds dưới dạng chuỗi hoặc BigInt.
const nsText = "1735689600000000000";
const ns = BigInt(nsText);
const ms = Number(ns / 1_000_000n); // Date chỉ giữ đến milliseconds

const utcDate = new Date(ms);
console.log(utcDate.toISOString()); // 2025-01-01T00:00:00.000Z
~~~

Nếu cần trả về JSON, chuyển `BigInt` sang **chuỗi**, vì `JSON.stringify()` không serialize BigInt trực tiếp. Nếu ứng dụng chỉ cần biểu đồ tới mili giây, sử dụng epoch `ms`/RFC 3339 phù hợp; nếu cần độ chính xác dưới mili giây, phải lưu và trao đổi phần nano giây riêng hoặc ở kiểu dữ liệu hỗ trợ.

### 4.3. Khi nào được bỏ timestamp?

Nếu bỏ timestamp ở cuối line protocol, server thường lấy thời điểm **nhận/ghi** làm timestamp. Cách này chấp nhận được cho metric tức thời không có event time đáng tin cậy; nó không thích hợp khi thu thập bản ghi trễ, gửi bù từ gateway hoặc nhập lại lịch sử mà cần bảo toàn giờ đo.

## 5. Truy vấn “ngày địa phương” đúng cách

Giả sử người dùng yêu cầu: **“Xem toàn bộ dữ liệu của nhà máy HCM trong ngày 01/01/2025, giờ Việt Nam.”**

TP.HCM dùng `Asia/Ho_Chi_Minh` (UTC+07 trong ví dụ). Một ngày địa phương bắt đầu lúc 00:00 và kết thúc lúc 00:00 của ngày kế tiếp:

~~~text
Ngày 01/01/2025 tại Asia/Ho_Chi_Minh:
  start_local = 2025-01-01T00:00:00+07:00
  end_local   = 2025-01-02T00:00:00+07:00

Đổi sang UTC:
  start_utc   = 2024-12-31T17:00:00Z
  end_utc     = 2025-01-01T17:00:00Z

Lọc: start_utc <= time < end_utc
~~~

**Khoảng nửa mở** `[start, end)` giúp điểm đúng 00:00 của ngày tiếp theo chỉ thuộc ngày tiếp theo, không bị đếm hai lần khi báo cáo nhiều ngày liên tiếp. Đừng dùng `<= end` hoặc mẹo trừ “1 mili giây” vì dữ liệu có thể có precision nano giây.

### 5.1. InfluxDB 3 Core/Enterprise: SQL

~~~sql
-- InfluxDB 3: SQL, table factory_sensor.
-- Khoảng UTC tương đương ngày 01/01/2025 tại TP.HCM.
SELECT time, site, device, temperature
FROM factory_sensor
WHERE time >= '2024-12-31T17:00:00Z'
  AND time <  '2025-01-01T17:00:00Z'
  AND site = 'hcm'
ORDER BY time;
~~~

SQL ở đây lọc **instant theo UTC**. SQL không cần “chuyển cột time thành giờ Việt Nam” trước khi lọc. Lớp API/UI định dạng các timestamp trả về theo vùng của người đang xem. Các hàm chuyển timezone hoặc bucket theo lịch trên SQL engine có thể khác nhau giữa sản phẩm và phiên bản InfluxDB 3; nên dùng bộ ranh giới UTC đã tính rõ trước khi gửi câu truy vấn.

### 5.2. InfluxDB OSS 2.x: Flux

~~~flux
// Flux dành cho InfluxDB 2.x và các hệ thống cũ hỗ trợ Flux.
from(bucket: "metrics_30d")
  |> range(
    start: 2024-12-31T17:00:00Z,
    stop: 2025-01-01T17:00:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
~~~

Flux `range(start:, stop:)` lấy `start` và không lấy `stop`. **InfluxDB 3 không hỗ trợ truy vấn Flux chính thức**; nếu triển khai InfluxDB 3, dùng SQL hoặc InfluxQL thay thế, kể cả khi backend vẫn chấp nhận API ghi tương thích v2.

### 5.3. InfluxDB 1.x: InfluxQL

~~~sql
-- InfluxQL: InfluxDB 1.x / các endpoint InfluxQL tương thích.
SELECT "temperature"
FROM "factory_sensor"
WHERE time >= '2024-12-31T17:00:00Z'
  AND time <  '2025-01-01T17:00:00Z'
  AND "site" = 'hcm'
TZ('Asia/Ho_Chi_Minh')
~~~

Trong InfluxQL v1, `TZ('Asia/Ho_Chi_Minh')` điều chỉnh **biểu diễn timestamp trả về** sang timezone nêu tên. Nó **không** thay đổi các instant đã lưu. Không nhầm `TZ` với việc cộng offset vào timestamps. Khả năng xử lý timezone của `GROUP BY time()` và InfluxQL trên từng backend v3 cần kiểm tra tài liệu/kiểm thử riêng khi lập báo cáo ngày.

### 5.4. Tính ranh giới UTC bằng Python, tránh cộng/trừ 7 giờ thủ công

Ví dụ Python 3.9+ dùng thư viện chuẩn `zoneinfo` và IANA timezone:

~~~python
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

def utc_bounds(local_day: date, zone_name: str):
    tz = ZoneInfo(zone_name)
    start_local = datetime.combine(local_day, time.min, tzinfo=tz)
    end_local = datetime.combine(
        local_day + timedelta(days=1), time.min, tzinfo=tz
    )
    return (
        start_local.astimezone(timezone.utc),
        end_local.astimezone(timezone.utc),
    )

start_utc, end_utc = utc_bounds(
    date(2025, 1, 1), "Asia/Ho_Chi_Minh"
)
print(start_utc.isoformat())  # 2024-12-31T17:00:00+00:00
print(end_utc.isoformat())    # 2025-01-01T17:00:00+00:00

# Dùng 2 instant này làm tham số start (inclusive) và end (exclusive).
~~~

`zoneinfo` sử dụng dữ liệu múi giờ IANA; trên một số môi trường Windows/container phải cài gói `tzdata` nếu hệ thống không cung cấp cơ sở dữ liệu timezone. Không lấy timezone của máy chủ thay cho timezone của người dùng nếu báo cáo hướng đến nhiều quốc gia.

## 6. Chuyển UTC thành giờ hiển thị của người dùng

Khi API trả về một instant ở dạng `2025-01-01T00:00:00Z`, hai người có thể thấy cùng điểm:

| Người xem | IANA timezone | Giờ hiển thị |
|---|---|---|
| Kỹ sư tại Việt Nam | `Asia/Ho_Chi_Minh` | `01/01/2025 07:00:00` |
| Nhóm vận hành tại Tokyo | `Asia/Tokyo` | `01/01/2025 09:00:00` |
| Nhóm tại New York | `America/New_York` | `31/12/2024 19:00:00` (EST, UTC−05) |

Không có bản ghi nào khác nhau: cả ba đều thấy **cùng instant**.

### 6.1. JavaScript: định dạng khi render, không sửa epoch

~~~javascript
const eventTimeUtc = "2025-01-01T00:00:00Z";
const instant = new Date(eventTimeUtc);

function formatForZone(date, zone) {
  return new Intl.DateTimeFormat("vi-VN", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
    timeZoneName: "short",
  }).format(date);
}

console.log(formatForZone(instant, "Asia/Ho_Chi_Minh"));
console.log(formatForZone(instant, "America/New_York"));

// Instant vẫn là UTC:
console.log(instant.toISOString()); // 2025-01-01T00:00:00.000Z
~~~

`Intl.DateTimeFormat` sử dụng dữ liệu timezone của runtime. Nếu cần biểu đồ cho người dùng toàn cầu, cung cấp vùng theo cấu hình user/địa điểm, hoặc dùng lựa chọn `UTC / Theo trình duyệt / Múi giờ cố định` với nhãn rõ ràng.

**Tránh hai lỗi JavaScript:**

- `new Date("2025-01-01T07:00:00")` không có `Z` hoặc offset, thường được hiểu theo timezone **của runtime**; hai máy có thể hiểu thành hai instant khác nhau.
- Không làm `new Date(eventTime.getTime() + 7 * 3600_000)` rồi lại format với `Asia/Ho_Chi_Minh`; đó là **double shift** và hiển thị lệch thêm 7 giờ.

### 6.2. Python: hiển thị hoặc xuất CSV

~~~python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

utc_time = datetime.fromisoformat("2025-01-01T00:00:00+00:00")
local_time = utc_time.astimezone(ZoneInfo("Asia/Ho_Chi_Minh"))

print(local_time.isoformat())  # 2025-01-01T07:00:00+07:00
print(utc_time.isoformat())    # 2025-01-01T00:00:00+00:00
~~~

Khi xuất CSV, nên đặt tên cột rõ như `event_time_utc` hoặc dùng ISO 8601/RFC 3339 kèm offset, và nếu có báo cáo theo giờ địa phương thì thêm `timezone` vào metadata. CSV chỉ chứa `01/01/2025 07:00` rất dễ bị ứng dụng nhập lại diễn giải sai.

## 7. Vì sao DST làm một ngày dài 23 hoặc 25 giờ?

Việt Nam hiện không áp dụng giờ mùa hè, nhưng dữ liệu đến từ nhiều nước có thể có DST. `America/New_York` năm 2024 minh họa cả hai trường hợp:

| Sự kiện | Instant UTC | Giờ địa phương |
|---|---|---|
| Trước chuyển sang DST | `2024-03-10T06:30:00Z` | `2024-03-10 01:30 EST` |
| Sau chuyển sang DST | `2024-03-10T07:30:00Z` | `2024-03-10 03:30 EDT` |
| Trước chuyển về giờ chuẩn | `2024-11-03T05:30:00Z` | `2024-11-03 01:30 EDT` |
| Sau chuyển về giờ chuẩn | `2024-11-03T06:30:00Z` | `2024-11-03 01:30 EST` |

Ngày **10/03/2024** tại New York có **23 giờ**: giờ 02:00–02:59 không xuất hiện trên đồng hồ địa phương. Ngày **03/11/2024** có **25 giờ**: giờ 01:00–01:59 lặp lại hai lần. Hai điểm `01:30` của ngày 03/11 là **hai instant khác nhau**, cách nhau một giờ thực.

Vì vậy, các phép xử lý sau có thể sai:

- “Mỗi ngày địa phương luôn có 86.400 giây”.
- “Tìm báo cáo ngày bằng start UTC cộng 24 giờ”.
- “Group theo ngày bằng `date_bin(INTERVAL '1 day', time)` theo UTC thì tự động thành ngày địa phương”.
- “Bỏ offset và chỉ dùng chuỗi `2024-11-03 01:30` là đủ”.

### 7.1. Ranh giới ngày DST từ Python

~~~python
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

def day_length_hours(day, zone):
    tz = ZoneInfo(zone)
    begin = datetime.combine(day, time.min, tzinfo=tz)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz)
    # Lấy hiệu giữa *hai instant UTC*, không trừ trực tiếp hai datetime
    # có cùng tzinfo (vì phép trừ cùng tzinfo có thể tính theo wall time).
    delta = end.astimezone(timezone.utc) - begin.astimezone(timezone.utc)
    return delta.total_seconds() / 3600

print(day_length_hours(date(2024, 3, 10), "America/New_York"))  # 23.0
print(day_length_hours(date(2024, 11, 3), "America/New_York"))  # 25.0
print(day_length_hours(date(2025, 1, 1), "Asia/Ho_Chi_Minh"))   # 24.0
~~~

Khi đọc một giờ địa phương bị lặp (`01:30`), Python `zoneinfo` hỗ trợ thuộc tính `fold=0` hoặc `fold=1` để phân biệt lần thứ nhất và thứ hai:

~~~python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ny = ZoneInfo("America/New_York")
first = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=0)
second = datetime(2024, 11, 3, 1, 30, tzinfo=ny, fold=1)

print(first.astimezone(timezone.utc).isoformat())   # 2024-11-03T05:30:00+00:00
print(second.astimezone(timezone.utc).isoformat())  # 2024-11-03T06:30:00+00:00
~~~

**Trong API nghiệp vụ:** nếu người dùng nhập giờ địa phương không tồn tại hoặc bị lặp, phải có chính sách xác thực/chọn offset rõ ràng. Tránh âm thầm đoán một instant và ghi vào InfluxDB.

## 8. Nhóm dữ liệu theo giờ/ngày: “24 giờ gần đây” khác “hôm nay”

Hai câu hỏi dưới đây có nghĩa khác nhau:

| Yêu cầu | Khoảng đúng | Ví dụ |
|---|---|---|
| “24 giờ gần nhất” | Khoảng trượt `[now−24h, now)` theo instant | Có 24 giờ elapsed time |
| “Hôm nay ở TP.HCM” | Từ 00:00 ngày hiện tại theo `Asia/Ho_Chi_Minh` đến thời điểm hiện tại | Độ dài phụ thuộc giờ đang xem |
| “Ngày 10/03/2024 tại New York” | Từ nửa đêm địa phương đến nửa đêm hôm sau, chuyển sang UTC | Chỉ dài 23 giờ |
| “Ngày 03/11/2024 tại New York” | Hai nửa đêm địa phương bao lấy ngày đó | Dài 25 giờ |

Khi phân tích **daily metrics** hoặc sự kiện theo ngày của người dùng, ứng dụng phải **tính calendar windows ở timezone nghiệp vụ** rồi chuyển ranh giới sang UTC. Khi phân tích thời lượng (uptime, độ trễ), hãy tính hiệu của các **instants** trên trục UTC.

### 8.1. InfluxDB 2 Flux: nhóm theo lịch địa phương

Trong Flux, một số hàm windowing hỗ trợ thuộc tính `location` với timezone IANA. Ví dụ tổng hợp nhiệt độ theo ngày tại nhà máy HCM (dành cho môi trường **Flux v2**):

~~~flux
import "timezone"

from(bucket: "metrics_30d")
  |> range(start: -30d)
  |> filter(fn: (r) =>
    r._measurement == "factory_sensor" and
    r._field == "temperature" and
    r.site == "hcm"
  )
  |> aggregateWindow(
    every: 1d,
    fn: mean,
    createEmpty: false,
    location: timezone.location(name: "Asia/Ho_Chi_Minh")
  )
~~~

Lưu ý: ý nghĩa `_time` sau `aggregateWindow` phụ thuộc các tham số như `timeSrc` (thường mặc định lấy cuối cửa sổ), nên không nên mặc định đó là **đầu ngày**. Khi đưa nhãn “ngày 01/01”, lấy từ **ranh giới lịch địa phương** đã tính, kiểm tra cách đánh nhãn mà client trả về.

### 8.2. InfluxDB 3 SQL: đừng nhầm daily UTC bin với ngày địa phương

~~~sql
-- Cửa sổ cố định theo 1 ngày ở trục timestamp.
-- KHÔNG tự động tương đương ngày lịch America/New_York / Asia/Ho_Chi_Minh.
SELECT date_bin(INTERVAL '1 day', time) AS window_utc,
       AVG(temperature) AS avg_temp
FROM factory_sensor
WHERE time >= now() - INTERVAL '7 days'
GROUP BY 1
ORDER BY 1;
~~~

Hàm `date_bin` tạo các khoảng theo độ dài/điểm gốc trên trục thời gian; nếu yêu cầu là **theo ngày địa phương**, phải xác định timezone và quy tắc lịch trước. Cách an toàn, dễ kiểm toán cho một tập ngày nhỏ là ứng dụng tính cặp `[start_utc, end_utc)` cho **từng ngày địa phương**, rồi chạy aggregate riêng từng khoảng (hoặc dùng phương thức time zone/calendar window đúng theo SQL dialect và phiên bản đã được kiểm chứng).

**Vấn đề thêm:** Nếu cảm biến gửi điểm không đều, `AVG(temperature)` là **trung bình theo số mẫu**, không tự động là trung bình có trọng số thời gian. Timezone đúng không giải quyết được sai khác này; nếu SLA yêu cầu “nhiệt độ trung bình theo thời gian”, cần xử lý sampling/gap và time-weighting theo thiết kế.

## 9. Telegraf, cảm biến và dữ liệu đến trễ

Telegraf thu thập metrics từ input plugins và gửi qua output plugins vào InfluxDB. **Telegraf không phải nơi để “thêm 7 giờ” vào timestamp**. Nó cần nhận đúng thời điểm và chuyển tiếp theo precision phù hợp.

Ví dụ luồng thiết bị:

~~~text
Thiết bị (site=hcm):
  measured_at = 2025-01-01T07:00:00+07:00
  temperature = 28.6

Gateway:
  parse RFC3339 => 2025-01-01T00:00:00Z
  epoch_ns      => 1735689600000000000

Telegraf / API:
  factory_sensor,site=hcm,device=s17 temperature=28.6 1735689600000000000

InfluxDB:
  time => instant UTC đúng

Dashboard:
  user timezone Asia/Ho_Chi_Minh => "01/01/2025 07:00"
  user timezone America/New_York => "31/12/2024 19:00"
~~~

**Điểm kiểm tra khi cấu hình Telegraf:**

1. Input plugin có lấy timestamp từ payload không, hay mặc định gắn thời điểm thu thập?
2. Nếu parse từ JSON/CSV/MQTT, chuỗi thời gian có offset không? Parser có nhận định dạng chuẩn và timezone rõ ràng không?
3. Output plugin nào đang dùng? `outputs.influxdb` cho API v1, `outputs.influxdb_v2` cho API v2/compatibility và `outputs.influxdb_v3` cho native v3 được hỗ trợ; **đừng tự suy ra tên plugin từ đời engine của dịch vụ Cloud**.
4. Precision gửi đi có cùng đơn vị với cấu hình API không? Server, gateway và thiết bị có NTP/đồng bộ đồng hồ phù hợp không?
5. Thiết bị có buffer/retry khi mất kết nối không? Khi replay, timestamp gốc có được giữ nguyên không?
6. Dữ liệu gửi bù có thể cũ hơn retention hoặc vượt giới hạn dữ liệu nhận vào của sản phẩm/plan không?

Một cấu hình Telegraf đúng không thay thế việc kiểm thử bằng **một điểm có timestamp biết trước** và đọc lại từ InfluxDB. Những field như `last_seen_local` ở dạng chuỗi có thể phục vụ audit, nhưng không dùng thay cho timestamp chuẩn khi vẽ time series.

### 9.1. Cảnh báo từ đồng hồ thiết bị

Nếu NTP sai, thiết bị có thể gửi “điểm đến từ tương lai” hoặc quá khứ xa. Dashboard có thể trống dù ingestion thành công vì mặc định chỉ hiển thị `now() - 1h`. Hãy theo dõi:

- `ingest_time - event_time`: dấu hiệu trễ truyền/buffer, nhưng chỉ đáng tin khi đồng hồ đo đã đồng bộ.
- Tỷ lệ bản ghi bị loại vì timestamp ngoài giới hạn của backend.
- Điểm trong tương lai bất thường; cảnh báo khi lệch vượt ngưỡng vận hành.
- Tỷ lệ mất dữ liệu và lỗi chuyển precision/parse.

Với quá trình đo **duration** trên cùng máy, ưu tiên đồng hồ monotonic của runtime; wall clock có thể bị điều chỉnh bởi NTP. Chỉ chuyển kết quả duration thành metrics, còn thời điểm sự kiện vẫn lưu instant UTC.

## 10. Retention, dashboard và cảnh báo qua nhiều timezone

### 10.1. Retention tính theo tuổi timestamp, không theo nhãn ngày địa phương

Trong các dòng InfluxDB, retention policy/bucket retention/database retention đều nói về **thời hạn dữ liệu** theo cơ chế sản phẩm. Đừng diễn giải “giữ 30 ngày” thành “giữ đủ 30 ngày lịch tại mọi timezone”. Dữ liệu gần ranh giới local midnight có thể bị xóa theo tuổi timestamp trong khi một báo cáo ngày vẫn cần toàn bộ điểm; cần chọn retention có biên an toàn cho latency, backfill và thời gian báo cáo.

**Lưu ý phiên bản:** InfluxDB 1 dùng retention policy; InfluxDB 2 dùng bucket; InfluxDB 3 Core/Enterprise dùng database retention, với tính năng/giới hạn khác nhau giữa Core, Enterprise và các dịch vụ Cloud. Bài này tập trung **thời gian**, không đồng nhất API quản trị của các dòng.

### 10.2. Dashboard đa quốc gia

Một thiết kế dashboard tốt có lựa chọn **UTC / timezone của trình duyệt / timezone cố định theo site**. Khi xem nhiều nhà máy trong cùng dashboard, quyết định rõ muốn so sánh **cùng một instant** (UTC hữu ích) hay **cùng giờ vận hành địa phương** (cần chia theo site/timezone).

Nhãn biểu đồ phải rõ: `09:00 JST`, `07:00 ICT`, hoặc ít nhất ghi `Asia/Tokyo`/`Asia/Ho_Chi_Minh`. Trong DST, hai điểm có thể cùng hiện “01:30”; thêm offset/timezone abbreviation hoặc tooltip timestamp UTC để người dùng phân biệt.

Với Grafana, lựa chọn timezone của dashboard và trình duyệt ảnh hưởng nhãn trục thời gian. Truy vấn có khung UTC chính xác vẫn có thể hiển thị theo local timezone mà **không phải sửa timestamp trong InfluxDB**.

### 10.3. Cảnh báo và lịch làm việc

- Cảnh báo “CPU > 90% trong 5 phút”: tính **khoảng elapsed time** trên UTC/instant; timezone chỉ ảnh hưởng cách trình bày timestamp trong thông báo.
- Cảnh báo “không có dữ liệu trong 10 phút”: so `now` với timestamp cuối cùng, đồng thời xem liệu pipeline đang buffer hay không.
- Cảnh báo “vận hành ngoài giờ 08:00–17:00 mỗi ngày làm việc tại Berlin”: dùng **IANA `Europe/Berlin` và lịch địa phương**, tính cả DST và ngày nghỉ theo nghiệp vụ. Không hard-code “Berlin = UTC+1” suốt năm.
- Báo cáo theo ca 22:00–06:00: một ca có thể **đi qua hai ngày**, và vào đêm DST có thể dài hơn/ngắn hơn tám giờ. Xác định ca theo timezone, chuyển ranh giới sang UTC trước khi query.

Flux tasks/checks ở InfluxDB 2, Kapacitor/TICK ở v1 và Processing Engine/Grafana Alerting ở các cấu hình v3 có cơ chế scheduling khác nhau. Khi migrate phiên bản, cần kiểm tra lại cron/timezone, lịch giờ mùa hè và trạng thái alert, không chỉ port câu truy vấn.

## 11. Thiết kế API và schema để tránh lệch giờ

| Thành phần | Nên làm | Tránh |
|---|---|---|
| Dữ liệu ghi | Epoch với precision công bố, hoặc RFC 3339 có `Z`/offset rồi chuyển thành epoch | Chuỗi `YYYY-MM-DD HH:mm:ss` không rõ timezone |
| Tên field API | `event_time_utc` hoặc `event_time` được mô tả rõ chuẩn | `time_local` được sử dụng như timestamp duy nhất của record |
| Vị trí/múi giờ site | Lưu IANA timezone trong metadata của site/người dùng | Dùng `+07:00` làm định danh timezone cho mọi nơi/mọi ngày |
| Truy vấn | Chuyển khoảng local thành `[start_utc,end_utc)` trước khi lọc | Chọn ngày bằng `date(time)` trong UTC rồi giả định là ngày địa phương |
| Định dạng trên UI | `Intl.DateTimeFormat(..., {timeZone: ...})` | Cộng giờ thủ công và format lại thêm một lần |
| Ghi từ cảm biến | Giữ event time khi dữ liệu đến trễ, đồng bộ đồng hồ | Gắn timestamp server hiện tại cho dữ liệu lịch sử |
| Độ chính xác | Quy định và kiểm thử `s/ms/us/ns` end-to-end | Đoán unit từ độ dài của số |
| Trùng giờ DST | Phân biệt bằng offset/instant; chính sách nhập giờ rõ ràng | Chỉ lưu “01:30” và mất thông tin lần thứ nhất/hai |

**Điểm thiết kế tinh tế:** Đôi khi cần lưu cả **instant UTC** và **local wall time + zone** cho dữ liệu có ý nghĩa pháp lý/lịch hẹn (chẳng hạn chuyến tàu dự kiến “08:00 mỗi ngày theo giờ Berlin” hoặc log thiết bị cần đối chiếu đồng hồ tại hiện trường). Khi đó, local wall time là **ngữ cảnh nghiệp vụ** bổ sung; không dùng làm khóa thay cho event timestamp UTC của point.

## 12. Quy trình kiểm thử và khắc phục lỗi

Khi dashboard báo “lệch 7 giờ” hoặc “thiếu dữ liệu đầu ngày”, kiểm tra theo thứ tự:

1. **Đọc timestamp thô** của một point đã biết: có `Z`/offset hay là Unix epoch? Precision là gì? So với giờ đo thiết bị.
2. **Chuyển sang UTC bằng công cụ đáng tin** và xác nhận một instant duy nhất; đối chiếu `2025-01-01T07:00:00+07:00 = 2025-01-01T00:00:00Z`.
3. **Kiểm tra query range UTC**: ngày local cần start/end UTC phù hợp; tránh nhầm với 00:00 UTC, tránh `<= end`.
4. **Đọc raw query result** không qua chart; đối chiếu thời gian trả về với raw point, và kiểm tra server/CLI đang trả UTC hay local format.
5. **Kiểm tra timezone trình duyệt/dashboard**, xem có tầng API đã format local rồi UI lại tự chuyển một lần nữa không.
6. **Kiểm tra NTP, buffer, timestamp tương lai/quá khứ**, lịch DST và giới hạn retention nếu điểm không xuất hiện.
7. **Kiểm tra phép tổng hợp**: cửa sổ một ngày được tính theo UTC, timezone của user hay site? Điểm tại ranh giới có bị đếm trùng không?

### Bộ kiểm thử tối thiểu

| Test case | Đầu vào | Điều kiện PASS |
|---|---|---|
| Một instant, hai vùng | `2025-01-01T00:00:00Z` | HCM thấy 07:00; New York thấy 19:00 ngày trước đó |
| Đầu ngày HCM | `2025-01-01T00:00:00+07:00` | UTC chính xác là `2024-12-31T17:00:00Z` |
| Precision | `1735689600000000000` với `ns` | Đọc lại time = `2025-01-01T00:00:00Z` |
| Ranh giới ngày | Điểm đúng `2025-01-01T17:00:00Z` | Không nằm trong ngày 01/01/2025 tại HCM |
| Ngày DST spring-forward | `2024-03-10` ở New York | Cửa sổ ngày dài 23 giờ |
| Ngày DST fall-back | `2024-11-03` ở New York | Cửa sổ ngày dài 25 giờ; phân biệt hai điểm 01:30 |
| Replay sau mất mạng | Gateway gửi điểm cũ hợp lệ | Truy vấn đặt point tại **event time**, không dồn vào giờ replay |

## 13. Bài tập áp dụng và đáp án gợi ý

### Bài tập 1 — Kiểm tra nhận định của kỹ sư

“Số đo lúc 08:00 tại TP.HCM phải cộng 7 giờ vào Unix timestamp trước khi ghi InfluxDB để biểu đồ ở Việt Nam hiển thị đúng.”

**Đáp án:** Sai. Từ `08:00+07:00` cần **trừ offset để tìm UTC** khi parse về instant, sau đó ghi đúng epoch. Khi hiển thị, giao diện convert UTC sang `Asia/Ho_Chi_Minh`. Cộng thêm 7 giờ vào epoch sẽ thay đổi thời điểm sự kiện.

### Bài tập 2 — Chuyển ngày địa phương sang khoảng UTC

Chọn khoảng query InfluxDB cho ngày **02/01/2025** tại TP.HCM.

**Đáp án:**

~~~text
start_local = 2025-01-02T00:00:00+07:00
end_local   = 2025-01-03T00:00:00+07:00
start_utc   = 2025-01-01T17:00:00Z
end_utc     = 2025-01-02T17:00:00Z

WHERE time >= '2025-01-01T17:00:00Z'
  AND time < '2025-01-02T17:00:00Z'
~~~

### Bài tập 3 — Thời điểm trùng khi đổi giờ mùa hè

Nhà máy New York gửi log `2024-11-03 01:30:00`, không offset. Vì sao không thể biết chính xác instant?

**Đáp án:** Ngày đó kết thúc DST; `01:30` xuất hiện hai lần: `05:30Z` (EDT) và `06:30Z` (EST). Cần offset, timezone cùng `fold`/quy tắc chọn lần, hoặc timestamp UTC từ thiết bị để phân biệt.

### Bài tập 4 — Viết yêu cầu hệ thống

Dashboard điều hành hiển thị metrics từ ba site HCM, Berlin và New York, mỗi site theo “ngày làm việc tại địa phương”. Hãy mô tả cách truy vấn.

**Đáp án gợi ý:** site metadata lưu IANA timezone; bộ lọc chọn ngày theo lịch địa phương của từng site; tạo riêng cặp start/end UTC cho mỗi site, tính cả DST, lọc bằng `[start,end)`; nhóm/tổng hợp theo lịch site tương ứng; UI hiển thị nhãn timezone và so sánh có chủ đích giữa instant hoặc giờ hoạt động địa phương.

## 14. Ghi nhớ và tài liệu tham khảo

**Ba quy tắc cần giữ trong thiết kế:**

1. **Ghi đúng instant:** event timestamp là UTC/epoch với precision rõ ràng; timezone của máy chạy không quyết định time zone của sự kiện.
2. **Lọc đúng khoảng:** yêu cầu theo **lịch địa phương** phải chuyển hai ranh giới ngày sang UTC và dùng khoảng `[start,end)`, đặc biệt qua DST.
3. **Hiển thị đúng ngữ cảnh:** để UI chuyển instant sang IANA timezone của người xem hoặc site; nêu rõ tên timezone và tránh chuyển hai lần.

Tài liệu đối chiếu khi áp dụng vào phiên bản cụ thể:

- [InfluxDB line protocol (v2): timestamp và precision](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/)
- [InfluxDB 3 Core: line protocol](https://docs.influxdata.com/influxdb3/core/reference/syntax/line-protocol/)
- [InfluxDB 3 Core: SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/)
- [InfluxDB 1: truy vấn InfluxQL và `TZ()`](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
- [Flux: `aggregateWindow`, tham số `location`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/)
- [RFC 3339: định dạng ngày giờ có offset](https://www.rfc-editor.org/rfc/rfc3339)
- [IANA Time Zone Database](https://www.iana.org/time-zones)
- [Python: `zoneinfo`](https://docs.python.org/3/library/zoneinfo.html)
- [MDN: `Intl.DateTimeFormat` và timezone](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat)

Khi nâng cấp InfluxDB 1/2 lên thế hệ 3, phải kiểm thử lại API/SQL/Flux và chiến lược windowing; **quy tắc instant UTC và ranh giới ngày địa phương vẫn giữ nguyên**, dù công cụ thực thi câu truy vấn thay đổi.
