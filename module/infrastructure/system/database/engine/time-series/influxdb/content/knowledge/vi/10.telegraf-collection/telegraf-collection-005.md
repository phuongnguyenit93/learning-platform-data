# Đọc JSON, CSV và dữ liệu Prometheus bằng parser phù hợp

## Mục tiêu: biến dữ liệu nguồn thành metric có thể ghi vào InfluxDB

Một hệ thống có thể nhận nhiệt độ cảm biến qua REST API trả về JSON, file đo lường theo ca dưới dạng CSV và metrics của máy chủ từ endpoint Prometheus. Cả ba đều chứa con số, nhưng cấu trúc, kiểu dữ liệu, nhãn và timestamp rất khác nhau. Nếu Telegraf đọc nhầm parser, bỏ qua giá trị chuỗi/Boolean hoặc dùng sai thời gian, dữ liệu vẫn có thể được ghi vào InfluxDB nhưng sai ý nghĩa.

Bài này thuộc chương **Thu thập với Telegraf** của module DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Trọng tâm là **chọn input parser và cấu hình ánh xạ dữ liệu**:

- **JSON:** chọn parser phù hợp với object phẳng, object lồng nhau và array.
- **CSV:** xác định header, kiểu cột, tag columns, measurement và timestamp.
- **Prometheus exposition:** scrape endpoint hoặc nhận dữ liệu được push; chọn cách chuyển metric theo sản phẩm InfluxDB đích.

Telegraf không lưu nguyên payload thô như một kho tài liệu. Input plugin đọc dữ liệu, parser chuyển nó thành **Telegraf metrics** (measurement name, tags, fields và timestamp), sau đó processor/aggregator có thể biến đổi trước khi output serialize và ghi vào InfluxDB. Do đó, parser là ranh giới nơi cần kiểm tra **cấu trúc, kiểu, thời gian và chất lượng dữ liệu**.

Sau bài học, bạn có thể chọn parser theo định dạng nguồn, viết cấu hình TOML có thể kiểm thử, hiểu dữ liệu đầu ra mà parser tạo ra, nhận diện lỗi timestamp/type và chọn đúng cách đọc Prometheus khi đích là InfluxDB 3.

## 1. Chọn đúng input plugin và parser

Không phải parser nào cũng tự kết nối đến nguồn. **Input plugin** quyết định Telegraf lấy dữ liệu bằng cách nào; **data_format** quyết định cách giải mã payload sau khi nhận.

| Nguồn | Input plugin thường dùng | Parser/format | Kiểu thu thập |
|---|---|---|---|
| File JSON/CSV hoàn chỉnh | inputs.file | json, json_v2, xpath_json, csv | Đọc toàn bộ file trong mỗi chu kỳ gather |
| File log/CSV chỉ nối thêm dòng | inputs.tail | Parser tương ứng | Theo dõi phần mới được append |
| HTTP API trả JSON | inputs.http | json, json_v2, xpath_json tùy cấu trúc | Polling endpoint |
| HTTP webhook gửi JSON | inputs.http_listener_v2 | Parser JSON phù hợp | Lắng nghe dữ liệu push |
| Prometheus endpoint /metrics | inputs.prometheus | Prometheus parser nội bộ | Telegraf chủ động scrape |
| Prometheus push exposition | inputs.http_listener_v2 | data_format = "prometheus" | Telegraf nhận request push |

### Parser và serializer là hai chiều khác nhau

- **Input parser:** JSON/CSV/Prometheus → Telegraf metrics.
- **Output serializer:** Telegraf metrics → Line Protocol, JSON, CSV, Prometheus hoặc định dạng đích khác.

Ví dụ data_format = "json" trong inputs.file nghĩa là **đọc JSON**. Nếu đặt data_format = "json" trong outputs.file, Telegraf lại **xuất JSON**. Hai cấu hình không thể thay thế nhau.

```mermaid
flowchart LR
    A["JSON / CSV / Prometheus"] --> B["Input plugin"]
    B --> C["data_format parser"]
    C --> D["Telegraf metric"]
    D --> E["Processor / aggregator"]
    E --> F["Output serializer"]
    F --> G["InfluxDB output"]
```

**Chọn theo nguồn trước, theo cấu trúc sau.** File tĩnh đọc bằng inputs.file; log tăng dần dùng inputs.tail; endpoint Prometheus được scrape bằng inputs.prometheus. Không cần ép mọi dữ liệu đi qua inputs.file chỉ vì nó hỗ trợ nhiều parser.

## 2. Đọc JSON: parser json, json_v2 hay xpath_json?

Telegraf có ba parser JSON chính. Chọn parser dựa vào cấu trúc tài liệu và mức độ cần kiểm soát:

| Parser | Phù hợp khi | Cách chọn dữ liệu | Kiểu dữ liệu |
|---|---|---|---|
| json | JSON object phẳng hoặc array các object phẳng | Tự flatten các giá trị; có thể lọc bằng json_query | Số thành field; string/Boolean cần cấu hình thêm |
| json_v2 | Cần chọn giá trị cụ thể từ object lồng nhau; đang duy trì cấu hình GJSON hiện có | GJSON path, field, tag, object | Chỉ định type riêng cho từng field |
| xpath_json | JSON lồng nhau, nhiều array hoặc cấu trúc mới cần ánh xạ rõ | XPath 1.0, metric_selection, tags, fields | Có hàm chuyển đổi type và giữ native JSON type |

Tài liệu Telegraf hiện hành khuyến nghị **xpath_json cho cấu hình mới**, đặc biệt khi xử lý array; json_v2 vẫn hữu ích để duy trì cấu hình hiện hữu và chọn path bằng GJSON. json phù hợp nhất khi payload phẳng và không cần điều khiển type phức tạp.

### 2.1. JSON phẳng với parser json

Giả sử file sensor-flat.json chứa:

```json
{
  "device_id": "sensor-07",
  "site": "factory-a",
  "temperature_c": 27.4,
  "humidity_pct": 61.0,
  "online": true,
  "state": "normal",
  "timestamp": "2026-12-07T08:00:00Z"
}
```

Cấu hình:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/sensor-flat.json"]
  name_override = "environment"
  data_format = "json"
  tag_keys = ["device_id", "site"]
  json_string_fields = ["online", "state"]
  json_time_key = "timestamp"
  json_time_format = "2006-01-02T15:04:05Z07:00"
```

Kết quả logic mong đợi:

```text
environment,device_id=sensor-07,site=factory-a humidity_pct=61.0,online=true,state="normal",temperature_c=27.4 1796630400000000000
```

Timestamp số ở ví dụ là Unix nanosecond tương ứng 2026-12-07T08:00:00Z; giá trị thực được parser tính từ timestamp đầu vào. Các điểm cần nhớ:

- JSON number được chuyển thành field; parser json thường đọc numeric values thành float.
- String và Boolean bị bỏ qua nếu không được đưa vào tag_keys hoặc json_string_fields.
- Object lồng nhau được flatten bằng cách nối tên khóa; ví dụ {"cpu":{"user":12.5}} có thể thành field cpu_user.
- Array ở cấp cao nhất có thể tạo một metric cho mỗi object; với cấu trúc nested array cần parser khác.
- json_time_key phải đi cùng json_time_format; nếu không chỉ định timestamp, Telegraf gán thời điểm đọc dữ liệu.

**Rủi ro:** nếu bỏ quên json_string_fields, một field Boolean như online có thể biến mất mà không gây lỗi rõ ràng. Nếu cần giữ integer, chọn type chính xác bằng json_v2 hoặc xpath_json thay vì mặc định chấp nhận mọi số thành float.

### 2.2. JSON lồng nhau với json_v2

Giả sử API trả:

```json
{
  "gateway": {"name": "gw-01"},
  "timestamp": 1796630400,
  "device": {
    "id": "sensor-07",
    "readings": {
      "temperature": 27.4,
      "humidity": 61,
      "active": true
    }
  }
}
```

json_v2 dùng **GJSON path** để chọn từng giá trị:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/sensor-nested.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "environment"
    timestamp_path = "timestamp"
    timestamp_format = "unix"

    [[inputs.file.json_v2.tag]]
      path = "device.id"
      rename = "device_id"

    [[inputs.file.json_v2.tag]]
      path = "gateway.name"
      rename = "gateway"

    [[inputs.file.json_v2.field]]
      path = "device.readings.temperature"
      rename = "temperature_c"
      type = "float"

    [[inputs.file.json_v2.field]]
      path = "device.readings.humidity"
      rename = "humidity_pct"
      type = "int"

    [[inputs.file.json_v2.field]]
      path = "device.readings.active"
      rename = "online"
      type = "bool"
```

Trong cấu hình trên:

- measurement_name đặt measurement rõ ràng.
- timestamp_path chọn thời gian Unix giây; timestamp_format phải khớp đơn vị thực.
- tag và field có thể lấy dữ liệu từ các nhánh JSON khác nhau.
- rename tách tên trong payload khỏi tên chuẩn hóa của metric.
- type ép kiểu field; nếu dữ liệu không chuyển đổi được, parser báo lỗi thay vì âm thầm coi là số khác.

json_v2 cũng hỗ trợ object để mở rộng array/object thành nhiều metric. Nếu tài liệu có nhiều array lồng nhau, cần kiểm tra kỹ quy tắc mở rộng: mỗi phần tử array có thể tạo metric riêng; những giá trị chung của object cha có thể được đưa vào từng metric con.

### 2.3. JSON array và cấu trúc lồng nhau với xpath_json

Đây là lựa chọn nên cân nhắc cho cấu hình mới khi API trả một gateway với nhiều sensor:

```json
{
  "gateway": {
    "name": "Main Gateway",
    "location": "factory-a"
  },
  "timestamp": 1796630400,
  "sensors": [
    {"id": "sensor-07", "temp": 27.4, "humidity": 61, "active": true},
    {"id": "sensor-08", "temp": 25.1, "humidity": 58, "active": false}
  ]
}
```

Cấu hình:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/gateway.json"]
  data_format = "xpath_json"

  [[inputs.file.xpath]]
    metric_selection = "/sensors/*"
    metric_name = "string('environment')"
    timestamp = "/timestamp"
    timestamp_format = "unix"

    [inputs.file.xpath.tags]
      device_id = "id"
      gateway = "/gateway/name"

    [inputs.file.xpath.fields]
      temperature_c = "number(temp)"
      humidity_pct = "number(humidity)"
      online = "active = 'true'"
```

Kết quả dự kiến gồm hai metric:

```text
environment,device_id=sensor-07,gateway=Main\ Gateway humidity_pct=61,online=true,temperature_c=27.4 1796630400000000000
environment,device_id=sensor-08,gateway=Main\ Gateway humidity_pct=58,online=false,temperature_c=25.1 1796630400000000000
```

Những chi tiết quan trọng:

- JSON object được ánh xạ thành cây truy vấn; key thành node con.
- Phần tử array là các node con không tên. Chọn /sensors/* để tạo **một metric cho mỗi sensor**.
- Nếu chọn /sensors thay vì /sensors/*, parser chọn container array; các truy vấn tương đối như id có thể không tìm thấy giá trị.
- XPath number(temp) tạo float; biểu thức so sánh active = 'true' tạo Boolean.
- Tag luôn là string; timestamp_format = "unix" diễn giải timestamp là giây.
- field_selection mặc định có thể tạo string fields; nếu dùng batch selection và muốn giữ type JSON gốc, bật xpath_native_types = true.

### 2.4. Chọn parser JSON theo dấu hiệu thực tế

| Dấu hiệu payload | Parser nên thử trước | Lý do |
|---|---|---|
| Một object phẳng, chỉ cần numeric fields và vài tags | json | Cấu hình ngắn |
| Object phẳng nhưng cần giữ Boolean/string và timestamp | json với json_string_fields, json_time_key | Chưa cần path phức tạp |
| Cấu trúc lồng nhau, muốn chọn path cụ thể; đang có GJSON config | json_v2 | Chọn field, tag, object |
| Array lồng nhau, một metric cho mỗi phần tử | xpath_json | XPath metric_selection thể hiện rõ phần tử cần tách |
| Cần type theo từng trường và query nhiều cấp | xpath_json hoặc json_v2 | Kiểm soát schema đầu ra |

**Không bật optional = true cho mọi path chỉ để hết lỗi.** Tùy chọn này có thể bỏ qua lỗi khi path không khớp, nhưng cũng làm mất tín hiệu khi upstream đổi cấu trúc JSON. Chỉ dùng khi tài liệu nguồn cho phép một số field thực sự tùy chọn và có kiểm tra chất lượng dữ liệu bổ sung.

## 3. Đọc CSV: header, kiểu cột, tags và timestamp

CSV thường đến từ thiết bị đo, hệ thống SCADA, báo cáo theo ca hoặc file export. Parser mặc định tạo **một Telegraf metric cho mỗi hàng**, các cột trở thành fields. Bạn cần cấu hình rõ những cột nào là tags, cột nào xác định measurement và cột nào chứa thời gian.

### 3.1. File CSV mẫu

```csv
measurement,time,device_id,site,temperature_c,humidity_pct,online
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,27.4,61.0,true
environment,2026-12-07T08:01:00Z,sensor-07,factory-a,27.6,60.8,true
environment,2026-12-07T08:02:00Z,sensor-08,factory-a,25.1,58.0,false
```

Tạo cấu hình:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/environment.csv"]
  data_format = "csv"
  csv_header_row_count = 1
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
  csv_column_types = [
    "string", "string", "string", "string",
    "float", "float", "bool"
  ]
  csv_delimiter = ","
  csv_trim_space = true
  csv_skip_errors = false
```

Giải thích:

- csv_header_row_count = 1: hàng đầu tiên là tên cột.
- csv_measurement_column: lấy tên measurement từ cột measurement, cột này không còn là field.
- csv_tag_columns: device_id và site trở thành tags; những cột khác không phải measurement/timestamp trở thành fields.
- csv_timestamp_column và csv_timestamp_format: dùng thời gian của bản ghi thay vì thời điểm file được đọc.
- csv_column_types là danh sách **theo vị trí cột**, không phải map theo tên. Khi thêm/đổi thứ tự cột, phải cập nhật danh sách.
- csv_skip_errors = false: giữ lỗi parse hiển thị rõ để không âm thầm bỏ các hàng sai.

Kết quả logic:

```text
environment,device_id=sensor-07,site=factory-a humidity_pct=61.0,online=true,temperature_c=27.4 1796630400000000000
environment,device_id=sensor-07,site=factory-a humidity_pct=60.8,online=true,temperature_c=27.6 1796630460000000000
environment,device_id=sensor-08,site=factory-a humidity_pct=58.0,online=false,temperature_c=25.1 1796630520000000000
```

Các timestamp minh họa tương ứng thời gian UTC trong CSV. Nếu bỏ csv_timestamp_column, Telegraf mặc định gán thời điểm hiện tại cho mỗi metric; khi đọc lại cùng file qua nhiều chu kỳ, điều đó có thể tạo các điểm mới ở thời gian khác nhau.

### 3.2. CSV không có header

Nếu file chỉ có dữ liệu:

```csv
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,27.4,61.0,true
environment,2026-12-07T08:01:00Z,sensor-07,factory-a,27.6,60.8,true
```

Bạn phải đặt csv_header_row_count = 0 và khai báo csv_column_names theo đúng thứ tự:

```toml
[[inputs.file]]
  files = ["/var/lib/telegraf/input/environment-no-header.csv"]
  data_format = "csv"
  csv_header_row_count = 0
  csv_column_names = [
    "measurement", "time", "device_id", "site",
    "temperature_c", "humidity_pct", "online"
  ]
  csv_column_types = [
    "string", "string", "string", "string",
    "float", "float", "bool"
  ]
  csv_measurement_column = "measurement"
  csv_tag_columns = ["device_id", "site"]
  csv_timestamp_column = "time"
  csv_timestamp_format = "2006-01-02T15:04:05Z07:00"
```

Khi csv_header_row_count = 0, csv_column_names là bắt buộc. Một cột để tên rỗng sẽ bị parser bỏ qua; cần kiểm tra vị trí để tránh các giá trị phía sau bị ánh xạ lệch.

### 3.3. Các tùy chọn CSV hữu ích

| Tùy chọn | Dùng khi | Lưu ý |
|---|---|---|
| csv_header_row_count | Có một hoặc nhiều hàng header | Nhiều hàng có thể được ghép tên cột |
| csv_column_names | Không có header hoặc muốn ghi đè tên | Theo thứ tự cột |
| csv_column_types | Muốn cố định int/float/bool/string | Theo thứ tự cột; tránh type thay đổi giữa file |
| csv_tag_columns | Một số cột là chiều lọc/nhóm | Các cột khác thành fields |
| csv_measurement_column | Mỗi hàng có tên measurement | Cột này không thành field |
| csv_timestamp_column | File chứa event/sample time | Phải đi cùng csv_timestamp_format |
| csv_timezone | Timestamp dùng Go time layout có timezone abbreviation hoặc không offset | Unix timestamp luôn là UTC |
| csv_delimiter | CSV dùng ;, tab hoặc dấu phân cách khác | Phải khớp file thực tế |
| csv_comment | File có hàng comment | Chỉ hàng bắt đầu bằng ký tự comment được bỏ qua |
| csv_trim_space | File có khoảng trắng thừa đầu giá trị | Bật khi phù hợp với dữ liệu nguồn |
| csv_metadata_rows | File có metadata trước header | Metadata có thể được chuyển thành tags |
| csv_skip_values | Có sentinel như chuỗi rỗng hoặc N/A cần bỏ qua | Cẩn thận không biến dữ liệu thiếu thành số 0 |
| csv_skip_errors | Muốn parser bỏ hàng không hợp lệ | Mặc định false; bật true có thể che mất dữ liệu lỗi |

### 3.4. CSV có dấu phẩy bên trong giá trị

CSV hợp lệ có thể chứa dấu phẩy trong field đã quote:

```csv
measurement,time,device_id,site,note,temperature_c
environment,2026-12-07T08:00:00Z,sensor-07,factory-a,"khu A, tầng 2",27.4
```

Hãy dùng parser CSV đúng chuẩn, không tách bằng cut -d,, split(",") hoặc regex đơn giản. Những cách tách thủ công sẽ làm cột note thành hai phần và đẩy các giá trị phía sau sang sai cột. Nếu note là field string, giữ đúng quy tắc quote của CSV; parser sẽ xử lý trước khi Telegraf tạo metric.

## 4. Đọc Prometheus exposition format

Prometheus endpoint thường cung cấp văn bản tại /metrics. Dữ liệu có metadata HELP/TYPE, tên metric, labels và sample value. Telegraf có thể **chủ động scrape** endpoint hoặc **nhận dữ liệu push** bằng listener.

### 4.1. Ví dụ Prometheus text exposition

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{method="GET",status="200"} 84721
http_requests_total{method="POST",status="500"} 13

# HELP node_cpu_seconds_total Total CPU time in seconds.
# TYPE node_cpu_seconds_total counter
node_cpu_seconds_total{cpu="0",mode="idle"} 18472.1

# HELP node_memory_MemAvailable_bytes Memory available in bytes.
# TYPE node_memory_MemAvailable_bytes gauge
node_memory_MemAvailable_bytes 5836500992
```

HELP và TYPE mô tả metric family; sample lines mang labels và giá trị. Các kiểu thường gặp:

- **Counter:** bộ đếm tích lũy, thường chỉ tăng trừ khi process reset; ví dụ http_requests_total.
- **Gauge:** giá trị có thể tăng hoặc giảm; ví dụ bộ nhớ khả dụng.
- **Histogram:** phân phối quan sát qua các bucket, thường có các sample _bucket, _sum, _count.
- **Summary:** số liệu quan sát kèm quantile, _sum, _count.

Đừng coi counter là gauge tức thời; khi phân tích tốc độ request, cần tính rate/delta và xử lý reset. Với histogram/summary, phải giữ đúng cấu trúc bucket/quantile và không nhầm một sample bucket với giá trị latency trung bình.

### 4.2. Scrape endpoint bằng inputs.prometheus

Nếu ứng dụng hoặc node exporter đã mở endpoint:

```toml
[[inputs.prometheus]]
  urls = [
    "http://node-exporter:9100/metrics",
    "http://app-metrics:8080/metrics"
  ]
  metric_version = 1
  ignore_timestamp = false
  url_tag = "url"
```

inputs.prometheus tự gọi endpoint và dùng Prometheus parser nội bộ. metric_version điều khiển cách chuyển Prometheus metric thành Telegraf metric. Với InfluxDB 3, chọn **version 1** để tránh layout version 2 tạo một measurement chung với rất nhiều field keys và bảng rộng, thưa.

### 4.3. Phân biệt metric version 1 và 2

| Cấu hình | Metric name trong Telegraf | Label | Field | Đặc điểm |
|---|---|---|---|---|
| metric_version = 1 | Tên Prometheus metric trở thành measurement | Prometheus labels thành tags | Field key tổng quát theo sample type, như counter/gauge | Nhiều measurement riêng, layout dày hơn |
| metric_version = 2 | Mọi sample dùng measurement prometheus | Labels thành tags | Tên Prometheus metric trở thành field key | Layout thưa; phù hợp một số đích dạng cột/round-trip Prometheus |

Ví dụ version 1:

```text
http_requests_total,method=GET,status=200,url=http://app:8080/metrics counter=84721
node_memory_MemAvailable_bytes,url=http://node:9100/metrics gauge=5836500992
```

Ví dụ version 2:

```text
prometheus,method=GET,status=200,url=http://app:8080/metrics http_requests_total=84721
prometheus,url=http://node:9100/metrics node_memory_MemAvailable_bytes=5836500992
```

Hai layout là **hai cách biểu diễn khác nhau** của cùng dữ liệu nguồn. Với **InfluxDB 3 Core/Enterprise**, cấu hình metric_version = 1 theo hướng dẫn tích hợp Telegraf của InfluxData. Với InfluxDB 2 OSS/Cloud (TSM), cả hai layout có thể được dùng; chọn version 2 nếu cần khớp cách Flux prometheus.scrape() hoặc round-trip qua Prometheus serializer.

### 4.4. Nhận Prometheus push bằng HTTP listener

Khi nguồn gửi exposition thay vì để Telegraf scrape:

```toml
[[inputs.http_listener_v2]]
  service_address = ":8080"
  paths = ["/metrics"]
  data_format = "prometheus"
  prometheus_metric_version = 1
  prometheus_ignore_timestamp = false
```

Điểm cần phân biệt:

- inputs.prometheus dùng tùy chọn metric_version.
- Parser data_format = "prometheus" dùng prometheus_metric_version.
- Nếu dùng data_format = "openmetrics", tùy chọn tương ứng là openmetrics_metric_version.
- prometheus_ignore_timestamp = true bỏ timestamp có trong sample và dùng thời điểm parser nhận dữ liệu; mặc định false giữ timestamp nguồn.

Listener mở cổng mạng nên cần cấu hình TLS/authentication hoặc giới hạn network theo kiến trúc triển khai. Ví dụ trên minh họa parser, không phải cấu hình bảo mật hoàn chỉnh để công khai Internet.

### 4.5. Timestamp và độ chính xác Prometheus

Prometheus exposition có thể chứa timestamp sau sample value, thường ở millisecond. Nếu endpoint không cung cấp timestamp, Telegraf dùng thời điểm scrape/parse. Nếu cần giữ timestamp nguồn, để ignore_timestamp = false hoặc prometheus_ignore_timestamp = false tùy input. Prometheus Remote Write là giao thức protobuf riêng, không phải text exposition; nếu nguồn gửi Remote Write, chọn parser prometheusremotewrite thay cho prometheus.

Telegraf có tùy chọn precision ở agent. Nếu dữ liệu nguồn có timestamp millisecond mà precision bị giảm về giây, các sample trong cùng giây có thể mất độ phân giải khi xuất. Hãy đặt precision đủ chi tiết cho workload và kiểm tra Line Protocol đầu ra trước khi ghi thật.

## 5. Kiểm tra parser trước khi nối InfluxDB

Không nên đưa parser mới vào production ngay. Trước hết, kiểm tra output của Telegraf để xem dữ liệu đã trở thành metric như mong muốn chưa.

### 5.1. Chạy một lần ở chế độ test

```bash
telegraf --config ./telegraf.conf --test
```

--test chạy input, processor và aggregator để thu thập một lần, in metric ra stdout dưới dạng Line Protocol và thoát. **Output plugins không được thực thi** trong chế độ này, nên đây là cách xem parser tạo measurement/tags/fields/timestamp mà không ghi vào InfluxDB.

Với service input/listener, Telegraf có thể thoát trước khi nhận dữ liệu push; dùng --test --test-wait 10 để giữ tiến trình trong khoảng thời gian chờ dữ liệu. Nếu muốn chạy pipeline đầy đủ một lần, bao gồm output plugin, dùng --once sau khi đã xác minh đích ghi.

### 5.2. Dùng outputs.file trong lab nếu cần xem dữ liệu serialized

Có thể tạo cấu hình lab riêng:

```toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

outputs.file ghi metric đã serialize ra stdout/file. Cách này hữu ích khi muốn kiểm tra pipeline có processor/aggregator hoặc muốn lưu một mẫu Line Protocol để so sánh. Không để đồng thời nhiều output ghi vào production chỉ để debug nếu chưa kiểm soát lượng dữ liệu.

### 5.3. Ghi vào InfluxDB 3 sau khi parser đạt

Khi đã kiểm tra parser, có thể thêm output:

```toml
[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "SET_FROM_SECRET_STORE"
  database = "lab_metrics"
```

Token lấy từ secret store/biến môi trường. Trong môi trường thật, thay endpoint và database bằng đích đã cấp quyền; không ghi token trực tiếp vào file cấu hình được commit.

**Lưu ý với inputs.file:** plugin đọc **toàn bộ nội dung file trong mỗi chu kỳ**. Nếu dùng file CSV/JSON tĩnh có timestamp cố định và để agent chạy lâu, cùng dữ liệu có thể được gửi lặp lại ở mỗi chu kỳ. Với file chỉ append thêm log, dùng inputs.tail; với file batch cần xử lý đúng một lần, dùng job/trigger phù hợp hoặc đảm bảo timestamp/identity và hành vi ghi trùng đã được kiểm chứng.

## 6. Kiểm soát chất lượng dữ liệu sau parse

Parser không thể tự hiểu hết ý nghĩa nghiệp vụ của payload. Cần kiểm tra các tình huống sau trước khi cho dữ liệu đi vào output:

| Vấn đề | JSON | CSV | Prometheus |
|---|---|---|---|
| Thiếu field | Path không khớp hoặc key không có; có thể bị bỏ qua | Cột rỗng/thiếu giá trị | Sample/family không được expose ở lần scrape |
| Sai type | JSON string "27.4" có thể cần ép float | Type inference có thể khác giữa file | Sample value thường numeric |
| Timestamp | json_time_key/timestamp_path và format phải khớp | Cần csv_timestamp_column + format | Có thể giữ timestamp nguồn hoặc dùng scrape time |
| Array/nhiều record | Chọn parser phù hợp để tách metric | Mỗi hàng là một metric | Mỗi sample/label set thành metric |
| Metadata/labels | Chọn key thành tag có chủ đích | csv_tag_columns | Prometheus labels thành tags |
| Dữ liệu lạ | Unknown key có thể thành field mới | Cột mới/đổi thứ tự có thể làm lệch schema | Label mới tạo series khác |

### 6.1. Kiểm tra timestamp và timezone

Các format Unix phổ biến:

| Dữ liệu đầu vào | Telegraf format | Đơn vị |
|---|---|---|
| 1796630400 | unix | giây |
| 1796630400000 | unix_ms | millisecond |
| 1796630400000000 | unix_us | microsecond |
| 1796630400000000000 | unix_ns | nanosecond |

Unix timestamp luôn là UTC. Nếu dữ liệu nguồn là chuỗi ngày giờ không có offset, cần khai báo layout Go reference time và timezone tương ứng. Tránh timezone abbreviation mơ hồ; ưu tiên timestamp ISO 8601 có Z hoặc offset rõ ràng.

### 6.2. Tránh biến nhãn động thành cardinality không kiểm soát

Prometheus labels như method, status, region, device có thể hữu ích làm tags. Nhưng label chứa request_id, email, URL query string hoặc chuỗi duy nhất cho mỗi request có thể tạo số tổ hợp rất lớn. Với InfluxDB 1/2 TSM, điều này làm tăng series cardinality và chi phí index; với InfluxDB 3, label/field động cũng làm tăng số cột/độ rộng schema hoặc chi phí truy vấn.

Chọn tags là chiều phân nhóm ổn định, có miền giá trị dự kiến. Giá trị tự do như log message hoặc JSON payload nên được giữ thành field string hoặc xử lý riêng, không tự động biến mọi key thành tag.

### 6.3. Không để parser âm thầm bỏ dữ liệu lỗi

- Với CSV, giữ csv_skip_errors = false trong giai đoạn kiểm thử; chỉ bật skip khi đã có thống kê lỗi và quy trình xử lý hàng bị bỏ.
- Với JSON, không đặt mọi path thành optional = true nếu upstream schema được kỳ vọng cố định.
- Với Prometheus, theo dõi scrape errors và kiểm tra content type; không mặc định endpoint luôn trả exposition format đúng.
- Dùng telegraf --debug khi cần log chi tiết; không đưa token hoặc payload nhạy cảm vào log chia sẻ.
- Giữ một mẫu payload hợp lệ và một mẫu lỗi trong bộ kiểm thử parser để phát hiện thay đổi cấu trúc nguồn.

## 7. Thực hành tổng hợp: ba nguồn, một pipeline

Một hệ thống nhà máy có:

1. REST API trả JSON nested từ gateway, mỗi gateway có nhiều sensor.
2. File CSV export theo phút từ bộ điều khiển cũ.
3. Node exporter và ứng dụng web cung cấp Prometheus /metrics.

Quyết định cấu hình:

| Nguồn | Input | Parser | Điểm cần kiểm soát |
|---|---|---|---|
| Gateway JSON nested | inputs.http hoặc inputs.file | xpath_json | Một sensor thành một metric; device_id là tag; timestamp lấy từ nguồn |
| CSV lịch sử | inputs.file hoặc inputs.tail | csv | Header, type theo cột, timestamp UTC; tránh đọc lại file tĩnh nhiều lần |
| Node exporter/app | inputs.prometheus | Prometheus parser nội bộ | metric_version = 1 khi ghi InfluxDB 3; giữ labels cần thiết |

Sau khi parser đạt, tất cả metrics đi qua pipeline Telegraf rồi output đến database InfluxDB. Parser không quyết định query language của server: nếu đích là InfluxDB 3, ứng dụng truy vấn SQL/InfluxQL; nếu đích là InfluxDB 2, bucket và Flux có thể là mô hình phù hợp. Điều cần thống nhất ở tầng ingest là **tên metric, tags, field types, timestamp và đơn vị**.

## 8. Bài tập tự đánh giá

### Bài A — Chọn parser JSON

Payload:

```json
{
  "time": 1796630400,
  "sensors": [
    {"id": "s-01", "temperature": 26.4, "online": true},
    {"id": "s-02", "temperature": 25.8, "online": false}
  ]
}
```

Hỏi: dùng json, json_v2 hay xpath_json để tạo một metric cho mỗi sensor, giữ id thành tag, temperature thành float và online thành Boolean?

**Đáp án gợi ý:** xpath_json với metric_selection = "/sensors/*", timestamp = "/time", timestamp_format = "unix", tags.id = "id", fields.temperature = "number(temperature)", fields.online = "online = 'true'". json_v2 cũng có thể thực hiện với object path và type rõ ràng; json phẳng không phải lựa chọn thuận tiện cho array lồng nhau.

### Bài B — Tìm lỗi CSV

File có cột time,device_id,temp_c nhưng cấu hình đặt csv_timestamp_column = "timestamp" và csv_column_types = ["string","float","string"].

**Lỗi:** timestamp column không tồn tại; thứ tự type không khớp cột. Cần dùng csv_timestamp_column = "time" và type theo đúng thứ tự ["string","string","float"] (nếu ba cột theo thứ tự đã nêu). Đồng thời khai báo csv_timestamp_format.

### Bài C — Chọn Prometheus metric version

Đích là InfluxDB 3 Core. Endpoint có http_requests_total và node_memory_MemAvailable_bytes.

**Đáp án:** cấu hình [[inputs.prometheus]] metric_version = 1. Khi đó tên metric Prometheus thành measurement, labels thành tags và giá trị được lưu vào field theo sample type. Nếu dùng listener nhận pushed exposition, đặt prometheus_metric_version = 1 trong parser data_format = "prometheus".

## 9. Ma trận xử lý lỗi

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| JSON chỉ còn số, mất string/Boolean | Parser json bỏ qua string/bool chưa cấu hình | Thêm tag_keys/json_string_fields hoặc dùng parser khác |
| JSON nested không sinh metric con | Dùng parser flat hoặc chọn sai path | Dùng json_v2/xpath_json; kiểm tra array selector |
| xpath_json có tag nhưng thiếu field | XPath tương đối sai hoặc chọn container thay vì array element | Kiểm tra metric_selection; với array dùng /key/* |
| Field số thành string | field_selection mặc định tạo string hoặc CSV column type sai | Dùng type conversion rõ ràng |
| CSV có cột bị lệch | Header/column names/types không cùng thứ tự; quoted comma | Kiểm tra header, delimiter, column order bằng file mẫu |
| CSV timestamp thành thời gian đọc | Không cấu hình timestamp column/format | Khai báo cột thời gian và format |
| Timestamp lệch 7 giờ | Chuỗi local time thiếu timezone hoặc format sai | Dùng ISO 8601 có offset; khai báo timezone khi cần |
| Prometheus tạo một table rộng, nhiều null ở InfluxDB 3 | metric_version = 2 | Chuyển metric_version = 1 nếu phù hợp |
| Prometheus sample dùng sai thời điểm | ignore_timestamp hoặc parser ignore timestamp bật | Kiểm tra timestamp nguồn và tùy chọn ignore |
| Dữ liệu file tĩnh lặp lại | inputs.file đọc lại toàn bộ file mỗi chu kỳ | Dùng inputs.tail cho file append hoặc cơ chế one-shot |
| Telegraf test không thấy dữ liệu push | Service input không nhận kịp trước khi test thoát | Dùng --test-wait hoặc chạy service input bình thường |
| Dữ liệu parse đúng nhưng InfluxDB từ chối | Output/API/auth/schema đích | Tách lỗi parser khỏi lỗi output; xem HTTP response/log output |

## 10. Checklist trước khi bật parser trên production

- [ ] Đã xác định nguồn là file, HTTP polling, HTTP push hay Prometheus scrape.
- [ ] Parser phù hợp cấu trúc JSON/CSV/Prometheus; không dùng parser flat cho nested array.
- [ ] Có payload mẫu đại diện, payload thiếu field và payload sai type để test.
- [ ] Đã xác minh measurement name, tags, fields và field types bằng output Line Protocol.
- [ ] Timestamp lấy đúng từ nguồn hoặc chủ động dùng parse/scrape time; timezone và precision được xác định.
- [ ] CSV header, delimiter, cột tag, measurement và timestamp không lệch vị trí.
- [ ] Prometheus metric_version/prometheus_metric_version được chọn theo InfluxDB đích.
- [ ] Các label có cardinality lớn được xem xét trước khi thành tags.
- [ ] Đã dùng telegraf --test để kiểm tra parser; chỉ chạy --once khi muốn thử cả output.
- [ ] Đã kiểm tra file static có bị đọc lặp và service input có nhận đủ dữ liệu push.
- [ ] Có log/metric theo dõi parse errors, scrape errors và số lượng metric bị bỏ.

## Tài liệu chính thức để đối chiếu

1. [Telegraf — Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/) — chọn parser, tag/field và timestamp.
2. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/) — danh sách parser và lựa chọn JSON.
3. [Telegraf — JSON input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/) — JSON phẳng, json_query, string fields và timestamp.
4. [Telegraf — JSON v2 input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/) — GJSON path, field, tag, object và type conversion.
5. [Telegraf — XPath JSON parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/) — XPath 1.0, array selection, native types và field conversion.
6. [Telegraf — CSV input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/csv/) — header, type, tag columns, timestamp, metadata và lỗi parse.
7. [Telegraf — Prometheus input parser](https://docs.influxdata.com/telegraf/v1/data_formats/input/prometheus/) và [Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scrape, push parser và metric version.
8. [InfluxDB 3 Core — Configure Telegraf](https://docs.influxdata.com/influxdb3/core/write-data/use-telegraf/configure/) — lựa chọn Prometheus metric version khi ghi vào Core.
9. [Telegraf — File input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/file/) — đọc file hoàn chỉnh mỗi chu kỳ; phân biệt file và tail.
10. [Telegraf — Test input configuration](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/) — --test, --test-wait và --once.

**Ghi nhớ:** chọn parser không chỉ để đọc được payload. Parser phải tạo ra metric có **measurement, tags, fields, types và timestamp đúng nghĩa**. JSON cần parser theo cấu trúc; CSV cần ánh xạ cột có thứ tự; Prometheus cần đúng layout theo InfluxDB đích. Kiểm tra Line Protocol đầu ra trước khi bật ghi thật là cách nhanh nhất để phát hiện lỗi ingest ở đúng tầng.
