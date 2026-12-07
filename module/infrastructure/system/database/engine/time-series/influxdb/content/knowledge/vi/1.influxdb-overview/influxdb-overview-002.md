# Quan hệ giữa nguồn dữ liệu, điểm dữ liệu, chuỗi thời gian và truy vấn

> **Chương:** Tổng quan InfluxDB  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; phân biệt tags, fields, timestamp, các thế hệ InfluxDB, Telegraf, retention, cảnh báo và tối ưu vận hành.

## 1. Từ quan sát thực tế đến câu hỏi cần trả lời

Hãy tưởng tượng một tòa nhà có cảm biến nhiệt độ, độ ẩm tại nhiều phòng. Mỗi phút, cảm biến gửi phép đo về hệ thống giám sát. Người vận hành hỏi: **“Trong 15 phút vừa qua, nhiệt độ trung bình theo từng phòng tại Hà Nội là bao nhiêu?”**. Để trả lời, hệ thống cần tổ chức đúng cả nguồn, thời gian, giá trị và ngữ cảnh:

1. **Nguồn dữ liệu (source):** cảm biến, ứng dụng, host, thiết bị mạng, service hoặc collector tạo ra quan sát.
2. **Điểm dữ liệu (point):** một quan sát có measurement/table, tags, ít nhất một field và timestamp.
3. **Chuỗi thời gian (time series):** nhiều phép đo thuộc cùng một ngữ cảnh, xếp theo thời gian; từng field có thể tạo nên một chuỗi giá trị cần phân tích.
4. **Truy vấn (query):** chọn thời gian, chọn nguồn, chọn field, rồi tính toán hoặc phát hiện sự kiện đáng chú ý.

```mermaid
flowchart LR
    A["Nguồn: cảm biến / host / ứng dụng"] --> B["Telegraf / SDK / HTTP"]
    B --> C["Point dạng line protocol"]
    C --> D["InfluxDB: database / bucket"]
    D --> E["Query: time + tags + fields"]
    E --> F["Biểu đồ và báo cáo"]
    E --> G["Kiểm tra ngưỡng và cảnh báo"]
```

**Nguồn không đồng nghĩa với measurement hoặc series.** Một máy chủ có thể phát sinh nhiều measurement như CPU, RAM và mạng; một measurement `environment` có thể chứa phép đo của hàng nghìn cảm biến. Schema của point chính là cách liên kết nguồn vật lý với truy vấn nghiệp vụ.

Sau bài học, bạn cần tự giải thích được: (1) đâu là một point; (2) hai point khi nào thuộc cùng series; (3) câu hỏi nghiệp vụ được chuyển thành bộ lọc và phép tổng hợp nào; (4) vì sao cùng một dữ liệu có cú pháp truy vấn khác nhau giữa InfluxDB 1.x, 2.x và 3.

## 2. Giải phẫu một point bằng line protocol

InfluxDB nhận dữ liệu theo **line protocol**, trong đó một dòng mô tả một point:

```text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,<field_key>=<field_value>...] [<timestamp>]
```

Ví dụ cố định để phân tích:

```text
environment,site=hn,room=A temperature_c=24.0,humidity_pct=60i 1735689600000000000
environment,site=hn,room=A temperature_c=26.0,humidity_pct=58i 1735689660000000000
environment,site=hn,room=B temperature_c=30.0,humidity_pct=55i 1735689600000000000
environment,site=hcm,room=A temperature_c=28.0,humidity_pct=63i 1735689600000000000
```

Hai timestamp đầu tương ứng **2025-01-01T00:00:00Z** và **2025-01-01T00:01:00Z** ở độ chính xác nanosecond. Mốc 2025 chỉ để có ví dụ tính toán được bằng tay; khi thực hành cần xét retention và khung thời gian đang lưu dữ liệu.

| Thành phần | Ví dụ dòng đầu | Ý nghĩa |
| --- | --- | --- |
| **Measurement** (1.x/2.x); **table** (3.x) | `environment` | Nhóm các quan sát cùng loại |
| **Tag set** | `site=hn,room=A` | Bối cảnh nhận diện và phân nhóm |
| **Field set** | `temperature_c=24.0,humidity_pct=60i` | Giá trị đo: nhiệt độ float và độ ẩm integer |
| **Timestamp** | `1735689600000000000` | Thời điểm quan sát UTC, biểu diễn dưới dạng epoch nanosecond |
| **Point** | Toàn bộ dòng | Một quan sát; có thể mang nhiều field |

### Tag, field và timestamp có vai trò khác nhau

- **Tags:** cặp khóa–giá trị chuỗi, ví dụ `site=hn`, `room=A`, `host=web-01`. Trong InfluxDB 1.x/2.x dùng TSM, tags được lập chỉ mục, phù hợp để lọc, nhóm; nhưng tag có quá nhiều giá trị riêng biệt làm tăng series cardinality.
- **Fields:** các số liệu hoặc giá trị cần phân tích, ví dụ nhiệt độ, độ ẩm, CPU usage, số request. Kiểu dữ liệu line protocol bao gồm float (`24.0`), integer (`60i`), boolean (`true`), string (`"ok"`). Trong 1.x/2.x TSM, field values không được lập chỉ mục như tags.
- **Timestamp:** mô tả *khi nào phép đo xảy ra*. Dữ liệu đến muộn phải giữ thời điểm quan sát thực, nếu có. Khi gửi timestamp dạng giây (`s`), mili giây (`ms`), micro giây (`us`), nano giây (`ns`), phải khai báo đúng precision tại lệnh/API ghi; không để giây bị hiểu nhầm thành nanosecond.

Ví dụ về kiểu dữ liệu và escape:

```text
environment,site=hn,room=A temperature_c=24.5 1735689600000000000
environment,site=hn,room=A samples=3i,healthy=true,status="ok" 1735689660000000000
environment,site=ho\ chi\ minh,room=Lab\ 1 temperature_c=27.1 1735689720000000000
```

Trong line protocol, `3i` là integer trong khi `3` không có hậu tố là float; string field phải có nháy kép, còn khoảng trắng trong tag value phải escape bằng `\ `. Có **ít nhất một field** trong mỗi point. Nếu bỏ timestamp, server gán thời điểm nhận ghi: tiện để thử luồng ingest, nhưng có thể sai nghĩa nghiệp vụ khi dữ liệu nguồn đến trễ.

**Field vắng mặt khác field có giá trị 0.** Nếu cảm biến chỉ gửi `temperature_c` ở một phút nào đó, không được ngầm hiểu `humidity_pct=0`. Thực tế này ảnh hưởng trực tiếp đến tính trung bình, phát hiện khoảng trống và cảnh báo mất dữ liệu.

## 3. Các point hình thành chuỗi thời gian ra sao?

Trong bốn dòng ví dụ có **ba tổ hợp measurement + tag set khác nhau**:

| Series key theo InfluxDB 2.x TSM | Timestamp có mặt | Chuỗi field `temperature_c` |
| --- | --- | --- |
| `environment,site=hn,room=A` | 00:00 và 00:01 UTC | `[24.0, 26.0]` |
| `environment,site=hn,room=B` | 00:00 UTC | `[30.0]` |
| `environment,site=hcm,room=A` | 00:00 UTC | `[28.0]` |

Hai dòng của phòng A Hà Nội có cùng series key nhưng khác timestamp; chúng xây nên chuỗi nhiệt độ `(00:00, 24.0) → (00:01, 26.0)`. Field độ ẩm trong cùng hai point tạo một dãy khác: `(00:00, 60) → (00:01, 58)`. Vì vậy cần phân biệt **số point**, **số tổ hợp tag**, và **số luồng giá trị theo field**:

- Bốn dòng line protocol là **bốn point**.
- Có **ba series key** theo định nghĩa InfluxDB 2.x TSM (measurement + tag set).
- Có **sáu dãy field** nếu theo dõi riêng `temperature_c` và `humidity_pct` cho từng bộ tags.

> **Lưu ý khác biệt tài liệu 1.x và 2.x:** InfluxDB 1.x diễn giải *series* theo measurement + tag set **+ field key** (sáu chuỗi field trong ví dụ); InfluxDB 2.x TSM mô tả *series key* theo measurement + tag set (ba khóa trong ví dụ). Khi báo cáo cardinality hoặc so sánh phiên bản, cần nói rõ định nghĩa đang dùng. InfluxDB 3 tổ chức table/cột khác TSM, nên cũng không suy diễn thuật toán lập chỉ mục của 1.x/2.x sang 3.x.

### Point trùng timestamp và retry

Một point được nhận diện bằng **measurement/table + tag set + timestamp**; giá trị field không làm point trở nên “mới” nếu khóa này giống nhau. Hai bản tin gửi lại sau lỗi mạng có thể trùng khóa:

- **InfluxDB 1.x/2.x TSM:** hợp nhất field sets của các point trùng khóa; nếu trùng tên field, giá trị từ lần ghi sau thay thế giá trị trước.
- **InfluxDB 3 Core:** có thể hợp nhất các field, nhưng **không đảm bảo lần ghi sau thắng** khi cùng khóa và cùng field. Kết quả khi ghi đè có thể không xác định; không thiết kế tính năng cập nhật trạng thái bằng cách ghi đè cùng timestamp trong 3 Core.

Nếu hai quan sát khác nhau cùng rơi vào một giây vì nguồn chỉ xuất timestamp độ chính xác giây, chúng có nguy cơ trùng khóa. Hãy chọn precision phù hợp với độ phân giải thực của thiết bị, kiểm soát retry/dedup và dùng mô hình **append-only** (timestamp mới cho thay đổi mới) khi lưu sự kiện trạng thái.

## 4. Thiết kế schema xuất phát từ câu hỏi truy vấn

Với bài toán “nhiệt độ trung bình mỗi phút của từng phòng ở Hà Nội trong 15 phút gần đây”, từng phần query ánh xạ thẳng sang mô hình point:

| Cần trả lời | Thành phần dữ liệu | Ví dụ |
| --- | --- | --- |
| Loại quan sát nào? | Measurement/table | `environment` |
| Ở site nào? | Điều kiện trên tag | `site = 'hn'` |
| Phân nhóm theo đâu? | Tag trong group | `room` |
| Tính giá trị nào? | Field cần đọc | `temperature_c` |
| Trong khoảng nào? | Time range | 15 phút gần đây |
| Biểu đồ có độ phân giải nào? | Cửa sổ tổng hợp | Mỗi 1 phút, lấy `mean/avg` |

Trên toàn khoảng **00:00–00:02 UTC**, trung bình nhiệt độ phòng A Hà Nội là **(24 + 26) / 2 = 25°C**; phòng B là **30°C**. Nếu tổng hợp thành cửa sổ **1 phút**, kết quả phòng A là hai điểm **24°C và 26°C**, chứ không phải một điểm 25°C. Việc **đổi độ rộng cửa sổ** thay đổi kết quả biểu đồ mà không làm thay đổi dữ liệu gốc.

Những cấu trúc nên tránh:

| Cách ghi thiếu phù hợp | Hệ quả | Mô hình phù hợp hơn |
| --- | --- | --- |
| Measurement `temperature_room_A_hn` | Khó truy vấn nhiều phòng hoặc site cùng lúc | Measurement `environment`, tags `room` và `site` |
| Tag `temperature=24.013245` | Hàng loạt giá trị tag mới; cardinality TSM tăng rất nhanh | Field float `temperature_c` |
| Tag `request_id` mới cho mọi request | Làm phình chỉ mục/series của TSM | Tùy nhu cầu, dùng field hoặc hệ thống sự kiện/log; đánh giá riêng với InfluxDB 3 |
| Field `host_01_usage`, `host_02_usage` | Schema tăng cột theo số host, khó group | Tag `host` và field `usage` |
| Timestamp là giờ server nhận, dù cảm biến đến muộn | Lệch cửa sổ phân tích | Dùng event timestamp và theo dõi lệch đồng hồ |

Trong InfluxDB 3, tags và fields là cột của table; tên tag và field không được trùng nhau. InfluxDB 3 có kiến trúc khác TSM, nhưng vẫn cần tránh bảng quá rộng, quá nhiều cột hoặc giá trị dimension không thực sự phục vụ truy vấn.

## 5. Cùng mô hình dữ liệu, cách query thay đổi theo thế hệ

| Thuộc tính | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Container lưu dữ liệu | `database` + retention policy | `organization` + `bucket` (có retention) | `database`, retention theo database |
| Tên nhóm point | Measurement | Measurement | Table |
| Ngôn ngữ query trong bài | **InfluxQL** | **Flux** (có khả năng tương thích InfluxQL khi cấu hình phù hợp) | **SQL** hoặc **InfluxQL**; **không hỗ trợ Flux** |
| Hình dạng field trong kết quả đặc trưng | Cột theo tên field | `_field` / `_value` | Cột field riêng trong table |
| Telegraf output | `outputs.influxdb` | `outputs.influxdb_v2` | `outputs.influxdb_v3` (Telegraf ≥ 1.38), hoặc API tương thích |

Để so sánh trực tiếp, ba query dưới đây đều hỏi **nhiệt độ trung bình theo phòng tại Hà Nội trong khoảng 00:00–00:02 UTC ngày 01/01/2025**. Giả định dữ liệu mẫu đã được nhập vào container tương ứng và chưa quá retention.

### 5.1. InfluxDB 1.x: InfluxQL

Giả sử đang chọn database `building` có chứa measurement `environment`:

```sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time < '2025-01-01T00:02:00Z'
  AND "site" = 'hn'
GROUP BY "room"
```

Nhóm `room=A` cho kết quả **25°C**, `room=B` là **30°C**. Muốn kết quả từng phút, thêm `GROUP BY time(1m), "room" fill(none)` thay cho nhóm theo phòng đơn thuần. Với InfluxQL, tên field xuất hiện trực tiếp trong hàm `MEAN()`, khác cách chọn field của Flux.

### 5.2. InfluxDB 2.x: Flux

Giả sử dữ liệu được ghi vào bucket `building`:

```flux
from(bucket: "building")
  |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:02:00Z)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r._field == "temperature_c")
  |> group(columns: ["room"])
  |> mean()
  |> yield(name: "avg_temperature_c")
```

Flux cần chọn field bằng `_field == "temperature_c"` và tính trên `_value`. `group(columns: ["room"])` gom dữ liệu qua các giá trị site đã lọc; riêng trong ví dụ chỉ có `site=hn`. Để làm biểu đồ từng phút, thay `group(...) |> mean()` bằng `aggregateWindow(every: 1m, fn: mean, createEmpty: false)`; giữ tag `room` trong group key mặc định nếu muốn tách từng phòng.

### 5.3. InfluxDB 3 Core: SQL

Giả sử database là `building` và line protocol đã tạo table `environment`:

```sql
SELECT room, AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time < TIMESTAMP '2025-01-01T00:02:00Z'
  AND site = 'hn'
GROUP BY room
ORDER BY room;
```

SQL của InfluxDB 3 dùng trực tiếp cột `temperature_c`. Để lấy **trung bình từng phút** theo phòng:

```sql
SELECT DATE_BIN(INTERVAL '1 minute', time) AS minute,
       room,
       AVG(temperature_c) AS avg_temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time < TIMESTAMP '2025-01-01T00:02:00Z'
  AND site = 'hn'
GROUP BY 1, room
ORDER BY minute, room;
```

`DATE_BIN` tạo mốc đầu mỗi cửa sổ, `GROUP BY 1` dùng biểu thức ở cột `SELECT` thứ nhất. Mốc 00:00 sẽ có A=24 và B=30; mốc 00:01 chỉ có A=26. Không được coi thiếu điểm B ở 00:01 là B=0.

**Lưu ý giới hạn InfluxDB 3 Core:** theo cấu hình truy vấn mặc định, phạm vi một query thường được giới hạn xấp xỉ **72 giờ** bởi số file Parquet có thể truy cập (giới hạn cụ thể còn tùy cấu hình và phân bố file). Đây **không phải** quy tắc xóa dữ liệu sau 72 giờ: retention của database là cơ chế khác. Có thể query một khoảng lịch sử ngắn nếu dữ liệu còn được giữ; các bài toán lịch sử dài cần xem xét giới hạn/phiên bản và chi phí tài nguyên trước khi tăng cấu hình.

## 6. Thu thập dữ liệu thật với Telegraf

Telegraf là agent thu thập và chuyển tiếp metric theo chuỗi **input → processor/aggregator (tùy chọn) → output**. Input kết nối với nguồn; output ghi tới InfluxDB; cấu trúc của metric đầu ra quyết định measurement, tag và field. Cùng một hệ thống có thể có input CPU, input Docker, input HTTP, MQTT, SNMP... và gửi về một hoặc nhiều output.

### 6.1. Thí nghiệm trên host: Telegraf → InfluxDB 2.x

Giả sử bạn đã chạy InfluxDB 2.x OSS tại `http://localhost:8086`, có organization `ops`, bucket `ops_metrics`, token ghi dữ liệu và Telegraf đã cài. Tệp cấu hình `telegraf.conf` tối thiểu:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  fieldpass = ["usage_idle", "usage_user", "usage_system"]

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "ops"
  bucket = "ops_metrics"
```

Plugin `inputs.cpu` tạo measurement `cpu`; khi `percpu=false` và `totalcpu=true`, tag `cpu=cpu-total` biểu thị CPU tổng; các fields như `usage_idle` là tỷ lệ phần trăm. Telegraf lấy token từ **biến môi trường** `INFLUX_TOKEN`, không nên ghi token thật vào file được commit.

Chạy `telegraf --config telegraf.conf --test` để xem input có tạo được số liệu; chế độ test chủ yếu kiểm tra đầu vào và **không chứng minh đã ghi vào DB**. Sau đó khởi chạy luồng ghi bằng `telegraf --config telegraf.conf` hoặc dịch vụ Telegraf trên host. Theo dõi log để xác nhận output không có lỗi kết nối, token hay batch write.

Query kiểm tra **dữ liệu mới nhất** trong InfluxDB 2.x:

```flux
from(bucket: "ops_metrics")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> filter(fn: (r) => r.cpu == "cpu-total")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Luồng này thể hiện mối liên hệ thực tế: **host** là nguồn; mỗi lần thu thập là **point**; các point `cpu=cpu-total` nối thành **series**; Flux lọc field `usage_idle` và tổng hợp theo phút thành dữ liệu cho biểu đồ.

### 6.2. Khi dùng InfluxDB 3 Core

Giữ nguyên cấu hình input CPU, thay **khối output** ở trên bằng khối dưới khi chạy InfluxDB 3 Core tại `http://localhost:8181`:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_metrics"
```

Plugin `outputs.influxdb_v3` dùng native write API của InfluxDB 3 Core và **cần Telegraf 1.38 trở lên**. Với Telegraf cũ, InfluxDB 3 Core còn hỗ trợ API ghi tương thích v2; khi đó cấu hình `outputs.influxdb_v2` với `organization = ""` và `bucket = "ops_metrics"` (bucket được ánh xạ tới database của InfluxDB 3 Core). Hãy chọn đúng cấu hình cho biến thể và phiên bản sản phẩm đang triển khai.

Query SQL để thấy cùng chuỗi CPU trong InfluxDB 3 Core:

```sql
SELECT DATE_BIN(INTERVAL '1 minute', time) AS minute,
       cpu,
       AVG(usage_idle) AS avg_usage_idle
FROM cpu
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, cpu
ORDER BY minute;
```

Ở InfluxDB 1.x, cấu hình output Telegraf tương ứng là `outputs.influxdb` với `database` và URL phù hợp; InfluxQL có thể truy vấn tương tự:

```sql
SELECT MEAN("usage_idle")
FROM "cpu"
WHERE time >= now() - 15m AND "cpu" = 'cpu-total'
GROUP BY time(1m), "cpu" fill(none)
```

**Lỗi query trống nên được lần ngược theo luồng:** (1) Telegraf input có số liệu không? (2) output có báo HTTP/token/timeout không? (3) bucket hoặc database đã đúng chưa? (4) điểm vừa ghi có timestamp thuộc khoảng query và chưa bị retention loại không? (5) tên measurement, tag, field có đúng với dữ liệu thực tế không? Cách này tách lỗi ingest khỏi lỗi truy vấn, tránh sửa query trong khi nguồn chưa gửi dữ liệu.

## 7. Cảm biến, metrics và sự kiện: cùng cấu trúc, khác cách đặt câu hỏi

| Loại nguồn | Một point nên biểu diễn | Ví dụ tag | Ví dụ field | Câu hỏi cần query |
| --- | --- | --- | --- | --- |
| Cảm biến môi trường | Một lần đọc của cảm biến | `site`, `room`, `device` | `temperature_c`, `humidity_pct` | Trung bình, đỉnh cao/thấp, mất tín hiệu |
| Host/service metrics | Một lần lấy mẫu tài nguyên | `host`, `service`, `env` | `cpu_usage_pct`, `memory_used_bytes` | Xu hướng, p95 nếu đúng loại metric, vượt ngưỡng |
| Sự kiện ứng dụng | Một chuyển trạng thái/sự kiện có thời điểm | `service`, `status` | `duration_ms`, `message` | Tốc độ lỗi, sự kiện gần nhất, thay đổi trạng thái |

Ví dụ event có thể biểu diễn thành:

```text
job_event,service=billing,status=failed duration_ms=201i,message="timeout" 1735689600000000000
job_event,service=billing,status=success duration_ms=115i,message="ok" 1735689660000000000
```

Ở đây `status` có tập giá trị ít thay đổi nên phù hợp làm tag nếu thường lọc theo trạng thái; `duration_ms` là field số để tính trung bình hoặc percentile. Với sự kiện có ID gần như duy nhất, không mặc định biến `event_id` thành tag trong InfluxDB 1.x/2.x TSM. Cần phân biệt timestamp **sự kiện xảy ra** với thời điểm collector **nhận được**; hai điểm này có thể lệch khi mạng không ổn định.

## 8. Lưu giữ, tổng hợp và cảnh báo dựa trên chuỗi

Một kiến trúc đo đạc vận hành thường không lưu chi tiết mãi mãi. Ví dụ, dữ liệu thô mỗi 10 giây có ích cho điều tra sự cố ngắn hạn; trung bình, cực đại, cực tiểu hoặc số mẫu theo 5 phút/1 giờ phù hợp cho báo cáo dài hạn. Trước khi tổng hợp phải giữ đúng đơn vị, ý nghĩa và chiều phân nhóm: **trung bình nhiệt độ theo phòng** khác **trung bình của tất cả phòng**.

| Thế hệ | Đơn vị quản lý lưu giữ | Lưu ý |
| --- | --- | --- |
| InfluxDB 1.x | Retention policy gắn database | Dữ liệu cũ hơn `DURATION` có thể bị loại theo chính sách |
| InfluxDB 2.x | Retention của bucket | Bucket đồng thời biểu thị nơi lưu và thời gian giữ |
| InfluxDB 3 Core | Retention của database | Mặc định không hết hạn nếu không cấu hình; điểm hết retention bị ẩn khỏi query trước khi dọn vật lý hoàn tất |

Đừng chuyển máy móc cú pháp retention giữa các thế hệ. Riêng **InfluxDB 3 Core**, `none` có nghĩa retention vô hạn; giá trị `0d` **không** có nghĩa giữ mãi như cách hiểu quen thuộc của 1.x/2.x, mà làm dữ liệu hết hạn ở thời điểm query. **Retention** cũng khác **giới hạn khoảng thời gian trong một query** được nêu tại mục 5.

### Query và alert liên hệ với nhau thế nào?

Quy tắc cảnh báo thường đánh giá kết quả query theo chu kỳ:

```text
Point mới -> Lưu theo timestamp -> Query/aggregate (ví dụ 5 phút)
                                  -> So ngưỡng và thời gian duy trì
                                  -> Gửi thông báo, lưu lịch sử
```

Ví dụ quy tắc **nghiệp vụ**, không phải cú pháp sản phẩm: “Nếu nhiệt độ trung bình 5 phút của một phòng vượt 30°C trong ba chu kỳ đánh giá liên tiếp thì cảnh báo”, và “nếu quá 3 phút không nhận được điểm mới từ cảm biến thì báo mất kết nối”. Hai điều kiện phải tách biệt vì **không có dữ liệu ≠ nhiệt độ 0°C**. Cũng nên có thời gian chờ hoặc hysteresis để ngưỡng dao động không phát hàng trăm thông báo.

**InfluxDB 2.x OSS** có pipeline cảnh báo `Checks → Notification Rules → Notification Endpoints`: check chạy truy vấn, ghi trạng thái, notification rule chuyển trạng thái thành thông báo. Với **1.x**, có thể dùng Kapacitor hoặc nền tảng giám sát ngoài. Với **InfluxDB 3**, cơ chế/tích hợp cảnh báo phụ thuộc sản phẩm và phiên bản cụ thể; có thể dùng hệ thống alert bên ngoài truy vấn InfluxDB. Đừng giả định mọi thế hệ có chung giao diện hoặc tính năng cảnh báo tích hợp.

## 9. Hiệu năng và các lỗi mô hình thường gặp

1. **Giới hạn thời gian ngay từ đầu.** Query tràn toàn bộ lịch sử thường tốn I/O; lọc 15 phút, 1 giờ hoặc khoảng báo cáo cụ thể trước khi tính toán.
2. **Chọn dimension có ý nghĩa để làm tag.** Trong 1.x/2.x TSM, tags được lập chỉ mục, hữu ích cho filter/group nhưng quá nhiều tổ hợp dẫn đến cardinality cao. Với InfluxDB 3, cân nhắc số cột, độ rộng table và hình dạng query thay vì áp nguyên mọi giả định TSM.
3. **Chỉ chọn field liên quan.** Nhiệt độ và độ ẩm có đơn vị khác nhau, không thể tính chung một phép mean chỉ vì chúng cùng một point.
4. **Downsample theo mục đích.** Để vẽ một tháng số liệu 10 giây/lần, dùng cửa sổ tổng hợp như Flux `aggregateWindow()`, InfluxQL `GROUP BY time()`, hoặc SQL InfluxDB 3 `DATE_BIN()`.
5. **Giữ kiểu và đơn vị ổn định.** Tên như `temperature_c` hoặc `bytes_used` giúp tránh trộn °C/°F hoặc byte/MB; không thay đổi field từ float sang string giữa các lần ghi.
6. **Giám sát độ tươi và đường ghi.** Theo dõi lỗi Telegraf, timeout, token, queue, độ lệch thời gian nguồn, đĩa và bộ nhớ. Query có thể đúng nhưng kết quả vẫn thiếu do ingestion lỗi.
7. **Không dùng trùng point key để làm bản ghi cập nhật.** Đặc biệt trên InfluxDB 3 Core, thứ tự giữ field trùng không được bảo đảm; sự kiện thay đổi trạng thái nên được ghi thành point mới.

## 10. Bài thực hành tự kiểm tra

Một cảm biến gửi nhiệt độ mỗi **10 giây**, đo liên tục trong **1 giờ** bắt đầu lúc 00:00 và kết thúc trước 01:00. Dữ liệu vào measurement/table `environment`, tags `site=hn,room=A`, field `temperature_c`. Hãy trả lời và kiểm chứng bằng một query phù hợp với phiên bản đang dùng:

1. **Có bao nhiêu point?** Nếu không mất mẫu, có `3600/10 = 360` point trong 1 giờ.
2. **Có bao nhiêu series?** Theo InfluxDB 2.x TSM, một series key (measurement + hai tags cố định); theo dòng field của 1.x, một chuỗi `temperature_c`. Nếu thêm `humidity_pct` cùng point, số point vẫn là 360 nhưng xuất hiện thêm một dãy field.
3. **Vẽ trung bình mỗi 5 phút cần gì?** Lọc time range một giờ, filter `site` và `room`, chọn `temperature_c`; nhóm theo cửa sổ 5 phút rồi lấy `mean/avg`. Với 360 mẫu, mỗi cửa sổ có 30 phép đo và toàn bộ khung có 12 điểm tổng hợp nếu dữ liệu đều.
4. **Cảnh báo cảm biến im lặng ra sao?** Kiểm tra thời điểm mới nhất của point đối với thời điểm đánh giá; nếu quá 3 phút không có điểm mới, phát tín hiệu mất dữ liệu. Không chuyển khoảng trống thành giá trị 0.
5. **Nếu hai điểm khác nhau cùng timestamp do làm tròn tới giây?** Chúng có thể trùng khóa. Cần giữ độ phân giải timestamp phù hợp hoặc thiết kế lại nhận diện sự kiện; không dựa vào overwrite để giữ giá trị cuối trên 3 Core.
6. **Nếu chuyển từ InfluxDB 2.x sang 3 Core?** Giữ ý nghĩa tags/fields/time nhưng đổi Flux sang SQL hoặc InfluxQL hỗ trợ; xác minh schema cột, retention, khả năng ingest và giới hạn truy vấn của đích.

## 11. Ghi nhớ

- **Nguồn** phát sinh quan sát; **point** đóng gói bối cảnh và giá trị ở một timestamp; **series** liên kết các giá trị theo thời gian; **query** trả lời câu hỏi bằng cách lọc và tổng hợp các point.
- **Tag** mô tả đối tượng/nhóm, **field** chứa số đo, **timestamp** xác định thời điểm. Chọn chúng theo nhu cầu filter, group và aggregate.
- **InfluxDB 1.x: InfluxQL; 2.x OSS: Flux; 3 Core: SQL/InfluxQL.** Không dùng Flux trực tiếp trong InfluxDB 3.
- **Telegraf, retention và cảnh báo** là phần nối tiếp của cùng một mô hình dữ liệu: đầu vào đúng, thời gian đúng và query đúng mới tạo được biểu đồ/cảnh báo đáng tin cậy.

### Tài liệu tham khảo chính thức

- [InfluxDB 1 OSS — Key concepts](https://docs.influxdata.com/influxdb/v1/concepts/key_concepts/): measurement, series, tags, fields, retention policy.
- [InfluxDB 2 OSS — Data elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/) và [Query fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/): series key, bucket, `_field` / `_value`.
- [InfluxDB 2 OSS — Monitoring and alerting](https://docs.influxdata.com/influxdb/v2/monitor-alert/): check, notification rule và notification endpoint.
- [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/) và [Query with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/): table, timestamp, các kiểu dữ liệu, duplicate point và SQL.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) và [Retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): SQL/InfluxQL, giới hạn query và retention riêng.
- [Telegraf output plugins](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) và [Configure Telegraf for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/): chọn output đúng phiên bản.
