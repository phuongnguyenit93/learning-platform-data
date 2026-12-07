# Vai trò của InfluxDB trong hệ thống giám sát, IoT và phân tích sự kiện

> **Chương:** Tổng quan InfluxDB  
> **Học phần:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Mục tiêu:** Hiểu vì sao InfluxDB phù hợp với metrics, dữ liệu cảm biến và một phần dữ liệu sự kiện; biết thiết kế điểm dữ liệu theo `tags`, `fields`, `timestamp`, chọn đúng cách thu thập, truy vấn, lưu giữ và cảnh báo theo **phiên bản InfluxDB thực tế**.

## 1. Vấn đề InfluxDB giải quyết

Hãy hình dung hệ thống gồm 1.000 máy chủ, mỗi máy báo trạng thái CPU, bộ nhớ và độ trễ sau mỗi 10 giây. Chỉ tính **một điểm đo chứa nhiều field trên mỗi máy mỗi lần lấy mẫu**, hệ thống tạo `1.000 × 6 × 60 × 24 = 8.640.000` điểm/ngày, tương đương khoảng **259,2 triệu điểm trong 30 ngày**. Nếu mỗi điểm chứa ba field thì số giá trị field mỗi ngày là khoảng 25,92 triệu. Những con số này chưa tính cảm biến, dịch vụ ứng dụng và sự kiện.

Đặc trưng của dữ liệu đó là liên tục đến theo thời gian, thường được ghi thêm thay vì chỉnh sửa lịch sử, cần truy vấn trên **khoảng thời gian** và cần tổng hợp theo phút, giờ hoặc ngày. Người vận hành thường hỏi: “CPU trung bình 5 phút qua của từng máy là bao nhiêu?”, “Nhiệt độ thiết bị nào vượt ngưỡng?”, “Số lỗi thanh toán tăng từ lúc nào?”. Đó là nhóm truy vấn mà cơ sở dữ liệu chuỗi thời gian (*time-series database*, TSDB) được tối ưu để phục vụ.

**InfluxDB** đóng vai trò lớp lưu trữ và truy vấn dữ liệu có gắn thời gian: nhận các điểm đo, tổ chức chúng theo thời điểm và thuộc tính phân nhóm, rồi cung cấp kết quả cho dashboard, phân tích xu hướng hoặc hệ thống cảnh báo. Tùy thế hệ sản phẩm, InfluxDB sử dụng mô hình và công cụ truy vấn khác nhau; tên “InfluxDB” không có nghĩa mọi lệnh hoặc API sẽ hoạt động giống nhau trên 1.x, 2.x và 3.x.

### InfluxDB làm tốt việc gì, và không thay thế điều gì?

| Nhu cầu | Vai trò phù hợp của InfluxDB | Ranh giới cần nhớ |
| --- | --- | --- |
| Giám sát hạ tầng / ứng dụng | Lưu CPU, RAM, tỷ lệ lỗi, độ trễ, số request theo thời gian; dựng đồ thị và điều tra sự cố | Việc thu thập, hiển thị và gửi thông báo thường có thành phần riêng như Telegraf, Grafana hoặc cơ chế alert theo phiên bản |
| IoT và công nghiệp | Ghi nhiệt độ, áp suất, điện năng, trạng thái cảm biến có `device_id` và thời gian đo | Cần xử lý thiết bị mất kết nối, bản tin trùng, lệch đồng hồ và dữ liệu gửi muộn ở tầng thu thập |
| Phân tích sự kiện có cấu trúc | Đếm số lần lỗi, chuyển trạng thái, kích hoạt cảnh báo theo thời gian và theo nhóm | Không nên dùng như kho log văn bản tùy ý hoặc sổ cái sự kiện duy nhất cần khả năng tái phát, thứ tự và danh tính sự kiện tuyệt đối |
| Báo cáo xu hướng | Tính trung bình, cực đại, phần trăm, số lần xảy ra trong các cửa sổ thời gian | Báo cáo kéo dài hàng tháng/năm phụ thuộc chính sách retention, rollup và giới hạn truy vấn của **edition** đang dùng |

InfluxDB có thể bổ sung cho cơ sở dữ liệu quan hệ (dữ liệu nghiệp vụ), hệ thống log (thông điệp chi tiết), hàng đợi/luồng sự kiện như MQTT hoặc Kafka (vận chuyển và phát lại), và công cụ trực quan hóa. Ví dụ, một đơn hàng và trạng thái thanh toán gốc nên ở cơ sở dữ liệu giao dịch; InfluxDB có thể lưu *số thanh toán thất bại mỗi phút* để phát hiện bất thường.

## 2. InfluxDB nằm ở đâu trong kiến trúc?

```mermaid
flowchart LR
    A[Máy chủ / ứng dụng] --> B[Telegraf hoặc bộ thu thập]
    C[Cảm biến IoT] --> D[MQTT broker / gateway]
    D --> B
    E[Sự kiện nghiệp vụ] --> F[Ứng dụng / luồng xử lý]
    F --> B
    B --> G[InfluxDB: ghi và lưu chuỗi thời gian]
    G --> H[Dashboard / biểu đồ]
    G --> I[Truy vấn, thống kê, phát hiện bất thường]
    I --> J[Bộ đánh giá cảnh báo / thông báo]
    G --> K[Retention / tổng hợp / xuất dữ liệu]
```

Sơ đồ thể hiện các **vai trò logic**, không buộc mọi hệ thống phải đi qua Telegraf: ứng dụng có thể ghi trực tiếp bằng client library hoặc HTTP API; MQTT broker cần consumer hoặc gateway chuyển payload thành điểm InfluxDB. Một dashboard thường truy vấn InfluxDB, nhưng bản thân InfluxDB không phải lúc nào cũng đi kèm toàn bộ giao diện dashboard và bộ gửi cảnh báo.

1. **Thu thập:** tác nhân chạy gần nguồn dữ liệu lấy mẫu bằng plugin hệ thống, HTTP, Prometheus hoặc MQTT; ứng dụng có thể đẩy sự kiện trực tiếp. Xác định tần suất và khả năng mất điểm khi mất mạng.
2. **Chuẩn hóa:** thống nhất tên measurement/table, đơn vị, tag, kiểu field và timestamp. Phân biệt *thời gian sự kiện xảy ra* với *thời gian máy chủ nhận được*.
3. **Ghi:** dữ liệu thường được gửi bằng **line protocol**; có thể gom batch và nén để giảm overhead. Endpoint và token phải khớp thế hệ InfluxDB.
4. **Lưu và truy vấn:** chọn độ dài giữ dữ liệu thô, cách lấy mẫu xuống (*downsampling*) và phép tổng hợp cần thiết; lọc theo thời gian và thuộc tính trước khi xử lý tập lớn.
5. **Tiêu thụ:** dashboard, công cụ cảnh báo và ứng dụng phân tích thực hiện truy vấn. Quy tắc phát hiện phải xử lý cả trường hợp **không có điểm mới** để tránh coi “im lặng” là “khỏe mạnh”.

## 3. Từ bản tin đến chuỗi thời gian: measurement, tags, fields và timestamp

Ở mô hình line protocol, một điểm có dạng:

```text
<measurement>,<tag_key>=<tag_value> <field_key>=<field_value> <timestamp>
```

Ví dụ minh họa (timestamp cố định là Unix **nanosecond**, dùng để đọc hiểu dữ liệu chứ không phải thời điểm hiện tại):

```text
device_telemetry,site=hn01,device_id=pump07 temperature_c=38.7,pressure_bar=3.2,battery_pct=87i,alarm=false 1735689600000000000
http_request,service=checkout,region=ap_southeast_1 status_code=503i,latency_ms=218.4 1735689600000000000
device_event,site=hn01,device_id=pump07,event_type=overheat severity=2i,event_id="evt-001",message="Temperature exceeded threshold" 1735689600000000000
```

| Thành phần | Ví dụ | Công dụng | Sai lầm hay gặp |
| --- | --- | --- | --- |
| **Measurement** (1.x/2.x); thường ánh xạ thành **table** ở 3.x | `device_telemetry`, `http_request` | Nhóm các quan sát cùng ý nghĩa | Trộn metric không cùng đơn vị và cấu trúc thành một nhóm khó truy vấn |
| **Tag** | `site=hn01`, `service=checkout` | Nhãn kiểu chuỗi để lọc/nhóm theo chiều dữ liệu | Đưa `request_id`, `event_id` hoặc `user_id` duy nhất vào tag ở 1.x/2.x làm bùng số series |
| **Field** | `temperature_c=38.7`, `status_code=503i` | Giá trị quan sát để tính toán, tổng hợp; có thể là số, boolean hoặc chuỗi | Lưu mọi số thành chuỗi, khiến phép `AVG`, `MAX` hoặc so sánh số không thể thực hiện đúng |
| **Timestamp** | `1735689600000000000` | Thời điểm gắn với quan sát; mặc định là thời gian nhận nếu không được cung cấp | Nhầm giây với nanosecond; dùng thời gian ingest thay cho thời gian cảm biến đo |

Các ký hiệu phải đọc đúng: `87i` và `503i` là integer, `38.7` là float, `false` là boolean và chuỗi field phải đặt trong dấu nháy kép. Tag luôn là chuỗi và không đặt nháy kép như một giá trị field. Thời gian hiển thị theo múi giờ của dashboard; với hệ thống phân tán, nên ghi timestamp chuẩn UTC và chuyển múi giờ khi trình bày.

### Tags và độ lớn tập series

Trong InfluxDB 1.x/2.x, một **series** được xác định chủ yếu bởi measurement và tổ hợp tag; thêm nhiều tag có số giá trị duy nhất rất lớn làm tăng *series cardinality*, ảnh hưởng chi phí chỉ mục và hiệu năng. Ví dụ, `region` (vài giá trị) phù hợp làm tag; `request_id` thay đổi theo từng request không phù hợp làm tag cho metric thông thường. `device_id` có thể làm tag nếu truy vấn “một thiết bị theo thời gian” là yêu cầu thực sự, nhưng phải dự toán số thiết bị và số tổ hợp tag. Đừng nhân máy móc toàn bộ số giá trị của các tag nếu nhiều tổ hợp không tồn tại.

Ở InfluxDB 3, mô hình lưu trữ và truy vấn đã thay đổi, vì vậy không áp nguyên xi các giới hạn chỉ mục của 1.x/2.x. Tuy nhiên, số chiều truy vấn, số giá trị phân biệt, mật độ dữ liệu và số cột vẫn ảnh hưởng tốc độ, bộ nhớ và chi phí. Nguyên tắc thực hành vẫn là: **chỉ tạo tag phục vụ lọc, nhóm, định tuyến; dùng field cho giá trị quan sát hoặc mã định danh chi tiết không cần làm chiều truy vấn**.

### Timestamp, dữ liệu trùng và sự kiện độc lập

Đối với 1.x/2.x, khi ghi trùng **measurement + tag set + timestamp**, các field có thể được hợp nhất và field trùng tên nhận giá trị ghi mới. Vì thế, hai sự kiện khác nhau cùng đến trong một giây và bị làm tròn timestamp không mặc nhiên tạo thành hai bản ghi độc lập. Cần dùng độ chính xác thời gian phù hợp và thiết kế định danh hoặc kho sự kiện nguồn riêng nếu cần đảm bảo đếm đầy đủ, phát lại và kiểm toán. Đừng đưa `event_id` vào tag chỉ để chữa việc đụng timestamp mà chưa đánh giá tác động cardinality.

Đối với IoT, phân biệt ba tình huống: điểm **đến trễ** nhưng có timestamp gốc, điểm **đến lặp** do retry và khoảng **không có điểm** do thiết bị mất kết nối. Không nội suy khoảng trống thành `0` khi `0` là một giá trị đo có ý nghĩa. Nếu nguồn không cấp timestamp đáng tin, hãy ghi rõ đang đo thời gian ingest và theo dõi độ trễ nguồn-đích riêng.

## 4. Ba tình huống triển khai điển hình

### 4.1. Giám sát hệ thống và SRE

Mỗi dịch vụ phát số request, số lỗi, thời gian xử lý; mỗi máy xuất CPU, RAM, disk, mạng. Telegraf hoặc một collector nhận các metric, InfluxDB lưu chuỗi theo `host`, `service`, `region`, rồi dashboard dựng biểu đồ theo phút. Khi tỷ lệ lỗi 5xx vượt mục tiêu trong cửa sổ đủ dài, hệ thống đánh giá cảnh báo gửi tới trực vận hành.

**Câu hỏi nghiệp vụ:** “Trong 15 phút gần đây, máy nào CPU vượt 85% trong ít nhất 5 phút?”, “Lỗi 5xx của `checkout` tăng ở vùng nào?”, “Sau một lần deploy, p95 latency thay đổi ra sao?”. Để trả lời đáng tin cậy, phải định nghĩa đúng phép tổng hợp: CPU là gauge có thể lấy trung bình theo cửa sổ; counter tích lũy phải chuyển thành tốc độ/tỷ lệ và xử lý khi tiến trình khởi động lại; p95 latency không thể suy ra bằng cách lấy trung bình các p95 của từng máy nếu thiếu trọng số hoặc phân phối gốc.

**Giá trị của InfluxDB:** lịch sử ngắn hạn có độ phân giải cao để khoanh vùng sự cố và xu hướng dài hạn đã tổng hợp để dự báo tài nguyên. Metric cho biết **điều gì** bất thường, log/tracing thường cần thiết để giải thích **vì sao**.

### 4.2. IoT, nhà máy và thiết bị biên

Cảm biến máy bơm phát nhiệt độ, áp suất và trạng thái pin qua MQTT. Gateway chuẩn hóa đơn vị, đính `device_id`, `site` và thời gian đo, rồi chuyển thành line protocol để ghi InfluxDB. Người vận hành theo dõi nhiệt độ theo thiết bị, so với mức vận hành bình thường và nhận cảnh báo khi vượt ngưỡng. Khi phân tích hư hỏng, có thể so áp suất và nhiệt độ trong cùng khoảng thời gian.

**Điểm khó:** kết nối không ổn định gây gián đoạn và gửi dồn sau khi reconnect; cảm biến có đồng hồ sai; số lượng thiết bị hoặc nhãn quá lớn; bản tin sự kiện có thể trùng do QoS hoặc retry. Gateway nên có buffer và chiến lược retry phù hợp, kiểm tra đơn vị và chất lượng thời gian, lưu độ trễ tới đích. Retention cho dữ liệu thô tần suất cao thường ngắn hơn dữ liệu tổng hợp theo giờ.

**Ví dụ câu hỏi:** “Ở `site=hn01`, thiết bị nào có `MAX(temperature_c) > 80` trong 5 phút?”, “Mỗi giờ năng lượng tiêu thụ tăng bao nhiêu?”, “Thiết bị nào không gửi điểm hơn 2 phút?”. Câu cuối là phép phát hiện **vắng dữ liệu**, không tương đương truy vấn `temperature_c = 0`.

### 4.3. Phân tích sự kiện có cấu trúc

Ứng dụng thương mại điện tử phát sự kiện `payment_failed`, `payment_succeeded` hoặc `retry_started`. Dùng InfluxDB để phân tích số sự kiện theo phút, dịch vụ và vùng, phục vụ dashboard và phát hiện spike. Chỉ số như “số lỗi thanh toán mỗi phút” là chuỗi thời gian điển hình; payload chi tiết, thứ tự giao dịch và lịch sử pháp lý của từng đơn cần được giữ ở hệ thống nguồn phù hợp.

Nếu sự kiện có thể trùng, phải quyết định rõ đếm **số lần nhận** hay **số sự kiện duy nhất**, khử trùng ở luồng xử lý nếu cần. Đồng thời xác định `event_time` thay vì mặc định nhận thời điểm hệ thống ghi; nếu dữ liệu đổ muộn, truy vấn theo cửa sổ gần nhất có thể thay đổi sau đó. Cần phân biệt **event analytics** (thống kê theo thời gian) với **event sourcing** (lưu chuỗi sự kiện bất biến để tái dựng trạng thái) vì chúng có các yêu cầu khác nhau.

## 5. Chọn đúng thế hệ InfluxDB và ngôn ngữ truy vấn

| Đặc điểm | InfluxDB OSS 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Không gian dữ liệu | `database` + `retention policy` | `organization` + `bucket` (bucket gắn chính sách lưu giữ) | `database`, chứa các table |
| Ngôn ngữ truy vấn chủ đạo | **InfluxQL** | **Flux**; InfluxQL có thể dùng qua ánh xạ DBRP/tương thích | **SQL** (DataFusion) và **InfluxQL**; **không hỗ trợ Flux** |
| API ghi điển hình | `POST /write?db=...` | `POST /api/v2/write?org=...&bucket=...` | Native `POST /api/v3/write_lp?db=...`; có API tương thích ghi v1/v2 |
| Đường thu thập Telegraf | `[[outputs.influxdb]]` | `[[outputs.influxdb_v2]]` | `[[outputs.influxdb_v3]]` với Telegraf **1.38+**; có thể dùng output v1/v2 qua compatibility API |
| Lưu giữ dữ liệu | Retention policy của database | Retention của bucket | Retention theo database, mặc định không hết hạn nếu không đặt; chính sách và khả năng thay đổi phụ thuộc edition/phiên bản |
| Cơ chế cảnh báo thường gặp | Tích hợp công cụ bên ngoài hoặc Kapacitor trong hệ TICK | Checks, notification rules/endpoints và Flux tasks | Bộ xử lý/plugin hoặc hệ alert bên ngoài tùy cách triển khai; **không dùng nguyên cấu hình check/task của 2.x** |

**Lưu ý quan trọng về InfluxDB 3 Core:** tài liệu của sản phẩm mô tả giới hạn **độ rộng khoảng thời gian của một truy vấn khoảng 72 giờ**, kể cả truy vấn một đoạn dữ liệu lịch sử. Đây là giới hạn truy vấn, **không phải** mặc định tự xóa dữ liệu sau 72 giờ. Nếu cần phân tích trực tiếp cửa sổ nhiều tuần/tháng, phải kiểm tra giới hạn edition và thiết kế rollup/đường phân tích khác; không được suy diễn rằng `retention = 30d` cho phép một truy vấn SQL xuyên suốt 30 ngày trên Core.

### Cùng một câu hỏi, ba cú pháp khác nhau

Giả sử Telegraf đã thu được measurement/table `cpu`, tag `cpu=cpu-total`, tag `host` và field float `usage_idle` (phần trăm CPU nhàn rỗi). Ta muốn xem trung bình CPU nhàn rỗi theo phút trong 15 phút gần nhất:

**InfluxDB 1.x — InfluxQL** (chạy trong database đã chọn):

```sql
SELECT MEAN("usage_idle") AS "mean_idle"
FROM "cpu"
WHERE time > now() - 15m AND "cpu" = 'cpu-total'
GROUP BY time(1m), "host" fill(null)
```

**InfluxDB 2.x — Flux** (bucket ví dụ là `ops_raw`):

```flux
from(bucket: "ops_raw")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> filter(fn: (r) => r.cpu == "cpu-total")
  |> group(columns: ["host"])
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_idle")
```

**InfluxDB 3 Core — SQL** (chạy trong database đã chọn):

```sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time,
           '1970-01-01T00:00:00Z'::TIMESTAMP) AS minute_start,
  host,
  AVG(usage_idle) AS mean_idle
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY minute_start DESC;
```

Ba ví dụ có cùng mục đích nhưng **không được hoán đổi cú pháp**. Với SQL v3, `time` là cột thời gian và `host`, `cpu` là cột tag; với Flux v2, `_measurement`, `_field`, `_value` là thành phần của mô hình truy vấn Flux. Phép trung bình này trả `usage_idle`; muốn tính CPU bận, lấy `100 - mean_idle`, đồng thời kiểm tra định nghĩa metric của nguồn. Những phút không có mẫu cần được biểu diễn là thiếu dữ liệu, không tự động biến thành 0%.

## 6. Thực hành nhỏ: từ Telegraf đến truy vấn trên InfluxDB 3 Core

Ví dụ này **chỉ áp dụng cho InfluxDB 3 Core** đang chạy tại `http://localhost:8181`, đã tạo được token, có CLI `influxdb3` và **Telegraf 1.38 trở lên**. Người dùng InfluxDB 1.x/2.x dùng cấu hình tương ứng ở bảng trên, không sao chép nguyên output plugin v3. Các lệnh bên dưới minh họa trên **PowerShell**, môi trường token chỉ có hiệu lực trong phiên terminal hiện tại.

### Bước 1 — Tạo database có retention

```powershell
$env:INFLUXDB3_AUTH_TOKEN = '<TOKEN_DA_CAP>'
$env:INFLUX_TOKEN = $env:INFLUXDB3_AUTH_TOKEN
influxdb3 create database --retention-period 30d ops_demo
```

Lệnh tạo database chỉ cần chạy một lần. Ví dụ dùng retention **30 ngày** để quản lý vòng đời dữ liệu; khi chọn thời gian giữ lâu hơn, vẫn phải lưu ý giới hạn khoảng truy vấn của bản Core. Không lưu token thật vào tài liệu hay Git.

### Bước 2 — Cấu hình một input và một output

Nội dung `telegraf.conf` ví dụ:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "ops_demo"
```

`inputs.cpu` lấy metric CPU mỗi 10 giây; `outputs.influxdb_v3` gửi vào database `ops_demo` qua API native v3. Telegraf thêm tag nguồn như `host` và, với tổng CPU, tag `cpu=cpu-total`. Có thể kiểm tra dữ liệu đầu vào trước khi ghi bằng:

```powershell
telegraf --config .\telegraf.conf --test
```

Chế độ `--test` in metric thu thập để kiểm tra cấu hình, **không dùng để ghi liên tục** vào output. Sau khi thấy measurement `cpu` và field như `usage_idle`, chạy agent thông thường:

```powershell
telegraf --config .\telegraf.conf
```

Để phục vụ IoT, có thể thay hoặc bổ sung input MQTT; ví dụ sau **giả định thiết bị đã gửi payload theo InfluxDB line protocol** lên các topic, không phải JSON tùy ý:

```toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://broker.internal:1883"]
  topics = ["sensors/+/metrics"]
  data_format = "influx"
```

Một payload hợp lệ tại topic `sensors/pump07/metrics` là:

```text
device_telemetry,site=hn01,device_id=pump07 temperature_c=38.7,pressure_bar=3.2
```

Vì payload không có timestamp, InfluxDB sẽ gắn thời gian nhận/ghi; trong hệ thống cần phân tích thời điểm cảm biến thực đo, gateway nên gửi timestamp và khai báo precision đúng. Địa chỉ `broker.internal` chỉ là ví dụ; phải thay bằng MQTT broker thực tế cùng cấu hình xác thực/TLS phù hợp.

### Bước 3 — Đọc lại dữ liệu

Khi Telegraf đã ghi ít nhất vài mẫu, truy vấn SQL của **InfluxDB 3 Core**:

```powershell
influxdb3 query --database ops_demo "SELECT time, host, cpu, usage_idle FROM cpu WHERE time >= now() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 10"
```

Một truy vấn khác lấy **phần trăm CPU bận trung bình từng phút theo máy**:

```sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time,
           '1970-01-01T00:00:00Z'::TIMESTAMP) AS minute_start,
  host,
  100.0 - AVG(usage_idle) AS cpu_used_pct
FROM cpu
WHERE time >= now() - INTERVAL '15 minutes'
  AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY minute_start DESC;
```

Để đo nhiệt độ bất thường, chỉ khi đã thực sự có table `device_telemetry`, có thể chạy truy vấn sau trên cùng database:

```sql
SELECT device_id, MAX(temperature_c) AS max_temp_c
FROM device_telemetry
WHERE time >= now() - INTERVAL '5 minutes'
GROUP BY device_id
HAVING MAX(temperature_c) > 80;
```

Kết quả truy vấn là **đầu vào của logic cảnh báo**, chưa tự động gửi email hoặc paging. Cần một bộ thực thi truy vấn định kỳ, nơi lưu trạng thái cảnh báo và đầu ra thông báo phù hợp. Nếu chưa có dữ liệu cảm biến thì truy vấn cuối không có cơ sở để trả kết quả; phần CPU vẫn thực hành độc lập được.

### Nếu hệ thống đang dùng InfluxDB 2.x

Thay riêng phần output bằng plugin v2 và những giá trị đã thiết lập ở **InfluxDB OSS 2.x**:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "demo-org"
  bucket = "ops_raw"
```

Truy vấn bằng **Flux** trong phần 5; không dùng `influxdb3 query` hoặc endpoint native v3 cho một server 2.x. Còn InfluxDB 1.x dùng `outputs.influxdb`, database/retention policy và InfluxQL. Việc một máy chủ **InfluxDB 3 Core** có API tương thích ghi v1/v2 **không** biến nó thành server InfluxDB 1.x/2.x về mặt ngôn ngữ truy vấn và tính năng vận hành.

## 7. Giữ dữ liệu, downsampling và chi phí vận hành

Một thiết kế thực tế thường phân tầng độ phân giải:

| Lớp dữ liệu | Minh họa | Phục vụ | Điểm quyết định |
| --- | --- | --- | --- |
| Raw | Mẫu mỗi 10 giây trong 7–30 ngày | Điều tra sự cố chi tiết, phát hiện thay đổi nhanh | Dung lượng ingest, chi phí ghi, retention |
| Rollup 1 phút | Trung bình, cực đại, số mẫu theo phút trong vài tháng | Dashboard giám sát và so sánh theo ca/ngày | Phải giữ `count`/`max` khi nghiệp vụ cần; trung bình có thể che mất spike |
| Rollup 1 giờ/ngày | Tổng, thống kê chất lượng, phân vị tính đúng phương pháp | Dự báo năng lực và báo cáo dài hạn | Độ chính xác và giới hạn phạm vi truy vấn theo edition |

Với 1.000 máy lấy mẫu mỗi 10 giây, raw có khoảng **8,64 triệu điểm/ngày**. Nếu mỗi máy chỉ lưu một điểm rollup mỗi phút thì số điểm rollup khoảng **1,44 triệu/ngày**, giảm sáu lần số điểm (không phải cam kết giảm sáu lần dung lượng byte vì cấu trúc field, chỉ mục và nén còn khác nhau). Giữ đồng thời raw và rollup làm tăng dung lượng tổng; phép tính chi phí cần tính cả độ rộng field, số series, compaction và dự phòng.

Ở **1.x**, retention policy và các cơ chế tổng hợp định kỳ phù hợp với phiên bản được dùng; ở **2.x**, bucket retention và task/Flux hoặc pipeline bên ngoài có thể tạo dữ liệu tổng hợp; ở **3 Core**, chọn database retention và đường xử lý phù hợp với khả năng truy vấn của Core, có thể xử lý trong luồng trước khi ghi hoặc ở hệ thống khác. Không sao chép một câu lệnh tạo retention từ 1.x sang 3.x. Đặc biệt, tài liệu 3 Core dùng `none` cho lưu giữ vô hạn; không mặc định rằng `0d` mang nghĩa vô hạn như các phiên bản cũ.

### Checklist vận hành gắn với mục tiêu hệ thống

1. **Đo đúng:** định nghĩa metric, đơn vị, timezone, kiểu số, timestamp nguồn, tần suất, số lần retry và tiêu chí dữ liệu hợp lệ.
2. **Kiểm soát cardinality:** lập danh sách tag dự định dùng, đếm số giá trị thực tế; tránh request/event ID làm chiều truy vấn cho dữ liệu metrics nếu không có yêu cầu rõ ràng.
3. **Theo dõi đường ingest:** số điểm gửi/nhận, lỗi HTTP 4xx/5xx, batch retry, queue/buffer đầy, độ trễ dữ liệu và đồng hồ máy; kiểm tra quyền token, TLS, endpoint và tên bucket/database.
4. **Hạn chế query nặng:** luôn lọc khoảng thời gian và nhóm liên quan, tránh dashboard truy vấn raw vô hạn, chọn độ phân giải theo khoảng thời gian màn hình hiển thị.
5. **Cảnh báo có trạng thái:** ngưỡng, thời gian duy trì, chống báo lặp, phục hồi, mất dữ liệu và người nhận; định nghĩa riêng trường hợp thiết bị im lặng.
6. **Quản trị vòng đời:** retention, rollup, backup/khôi phục, quyền truy cập tối thiểu và kế hoạch thay đổi edition/phiên bản; xác minh khả năng truy vấn lịch sử trước khi đặt SLA báo cáo.

### Thiết kế cảnh báo: tránh ngưỡng tức thời gây nhiễu

Giả sử cảm biến máy bơm có ngưỡng nhiệt độ cao 80°C và lấy mẫu mỗi 10 giây. Quy tắc vận hành hợp lý có thể là: chỉ chuyển sang **ALERT** nếu nhiệt độ trên 80°C trong một cửa sổ tối thiểu 2 phút, và chỉ chuyển về **OK** khi xuống dưới 75°C đủ lâu (hysteresis). Song song, quy tắc **NO_DATA** kích hoạt nếu quá 2 phút không có mẫu mới. Ba quy tắc đó là logic nghiệp vụ **cần bộ xử lý có trạng thái**, không thể chỉ dựa vào một hàng SQL `MAX(temp) > 80` rồi mặc nhiên có cảnh báo hoàn chỉnh.

Trên **InfluxDB OSS 2.x**, checks → notification rules → notification endpoints là một lộ trình có sẵn; trên **1.x**, có thể dùng Kapacitor hoặc bộ alert bên ngoài; trên **InfluxDB 3 Core**, cần kiểm tra khả năng xử lý/plugin phiên bản đang chạy hoặc tích hợp hệ thống cảnh báo ngoài. Ví dụ Grafana/Alertmanager là lựa chọn kiến trúc, nhưng phải cấu hình datasource, đánh giá định kỳ và cơ chế gửi thông báo thực tế.

## 8. Chẩn đoán khi dữ liệu “biến mất” hoặc số liệu sai

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra cụ thể |
| --- | --- | --- |
| Telegraf báo chạy nhưng không thấy điểm | Chỉ chạy `--test`; output cấu hình sai; token thiếu quyền; nhầm bucket/database | Chạy agent bình thường, đọc log output, xác nhận URL/token/org/bucket hoặc database theo phiên bản |
| Dữ liệu xuất hiện vào “năm 1970” hoặc quá xa tương lai | Sai đơn vị timestamp: s, ms, µs, ns | Đối chiếu con số timestamp và tham số precision của đúng API ghi |
| Số sự kiện nhỏ hơn số bản tin thực nhận | Event trùng điểm do measurement + tags + timestamp; hệ thống upstream đã khử trùng; dữ liệu muộn | Xem cách tạo timestamp/ID, độ chính xác, tuyến retry; kiểm tra nguồn sự kiện chuẩn |
| Dashboard luôn có giá trị 0 khi thiết bị ngoại tuyến | Nội suy khoảng trống thành 0, thiếu cảnh báo NO_DATA | Dùng null/absence đúng nghĩa, theo dõi thời điểm nhận cuối cùng của thiết bị |
| Truy vấn chậm, tốn tài nguyên | Thời gian quá rộng, tag cardinality cao, quá nhiều field/cột, chưa có rollup | Giới hạn time range, kiểm tra phân bố tag, truy vấn dữ liệu tổng hợp phù hợp |
| Giữ dữ liệu 30 ngày nhưng v3 Core không truy vấn 30 ngày một lần | Nhầm retention với **giới hạn khoảng thời gian truy vấn** | Đọc tài liệu edition đang chạy, chia chiến lược phân tích/rollup hoặc chọn edition đáp ứng yêu cầu |

## 9. Tình huống tự đánh giá

Một nhà máy có **2.000 thiết bị**, mỗi thiết bị phát nhiệt độ và áp suất mỗi **5 giây** qua MQTT. Dữ liệu thô cần giữ **14 ngày**; dashboard phải xem xu hướng theo **giờ trong 6 tháng**; cảnh báo phát khi nhiệt độ vượt ngưỡng liên tục và khi thiết bị im lặng. Đội vận hành muốn dùng InfluxDB 3 Core.

Hãy thiết kế phương án bằng cách trả lời:

1. Measurement/table nên tên gì? Chọn tag nào (`site`, `device_id`, `type`...), field nào (`temperature_c`, `pressure_bar`...) và cách xác định timestamp ra sao?
2. Có bao nhiêu **điểm raw/ngày** nếu một điểm chứa cả hai field? Hệ thống cần khoảng `2.000 × (60/5) × 60 × 24 = 34.560.000` điểm/ngày; chưa tính sự kiện, retry và dữ liệu phụ. Khoản dữ liệu nào cần buffer khi kết nối MQTT gián đoạn?
3. Với Telegraf, nên dùng input nào cho MQTT? Ở InfluxDB 3 Core nên chọn output plugin nào, phiên bản Telegraf tối thiểu và cách quản lý token?
4. Có nên chỉ giữ raw 14 ngày để đáp ứng dashboard 6 tháng? Nếu cần rollup theo giờ, mỗi giờ cần lưu thống kê gì để không mất spike? Giới hạn khoảng thời gian truy vấn của InfluxDB 3 Core ảnh hưởng thiết kế báo cáo sáu tháng như thế nào?
5. Quy tắc phát hiện “nhiệt độ cao liên tục” và “mất tín hiệu” khác nhau thế nào? Làm sao tránh gửi cảnh báo lặp khi nhiều điểm liên tiếp cùng vượt ngưỡng?

Một thiết kế đạt yêu cầu phải thể hiện rõ **luồng dữ liệu, mô hình point, phép tính dung lượng tương đối, retention, đường phân tích dài hạn và hệ thống cảnh báo**. Nếu chưa trả lời được những điểm này, chưa đủ căn cứ chọn cấu hình chỉ vì InfluxDB có khả năng lưu nhiều mẫu theo thời gian.

## 10. Tài liệu chính thức để tra cứu theo phiên bản

- [InfluxDB OSS v1: line protocol và cách ghi điểm](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — cú pháp và xử lý điểm trùng.
- [InfluxDB OSS v2: line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/) và [truy vấn dữ liệu v2](https://docs.influxdata.com/influxdb/v2/get-started/query/) — tags/fields/timestamp, Flux và InfluxQL có điều kiện.
- [InfluxDB OSS v2: monitor và alert](https://docs.influxdata.com/influxdb/v2/monitor-alert/) — checks, notification rules và notification endpoints.
- [InfluxDB 3 Core: API ghi và chọn endpoint](https://docs.influxdata.com/influxdb3/core/write-data/) — API native v3 và tương thích v1/v2, các mức precision.
- [InfluxDB 3 Core: truy vấn SQL và InfluxQL](https://docs.influxdata.com/influxdb3/core/get-started/query/) — không hỗ trợ Flux, đồng thời mô tả giới hạn khoảng truy vấn của Core.
- [InfluxDB 3 Core: Telegraf `influxdb_v3`](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — yêu cầu Telegraf 1.38+ và mẫu output.
- [InfluxDB 3 Core: data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — vòng đời dữ liệu khác với phạm vi truy vấn.

**Ghi nhớ để áp dụng:** InfluxDB là nơi tổ chức, lưu và truy vấn *quan sát theo thời gian*. Hiệu quả thực tế phụ thuộc vào chất lượng điểm đo, pipeline thu thập, lựa chọn tag/field và timestamp, retention/rollup, bộ xử lý cảnh báo và **cú pháp đúng với phiên bản** đang triển khai.
