# Thu thập metrics của InfluxDB bằng endpoint hoặc công cụ phù hợp phiên bản

## Mục tiêu và phạm vi

Muốn vận hành InfluxDB ổn định, cần quan sát cả tiến trình InfluxDB lẫn máy chủ đang chạy nó. InfluxDB cung cấp endpoint và số liệu nội bộ khác nhau theo thế hệ sản phẩm; Telegraf và Prometheus có thể thu thập các số liệu đó, sau đó chuyển đến một hệ thống giám sát độc lập để lưu trữ, tạo dashboard và cảnh báo.

Bài này tập trung vào cách **thu thập metrics của chính InfluxDB**:

- **InfluxDB 1.x:** `/debug/vars` trả JSON runtime statistics; Telegraf `inputs.influxdb` là plugin phù hợp. Database `_internal` chứa số liệu tự giám sát nhưng có thể tạo overhead trên production.
- **InfluxDB 2.x:** `/metrics` trả Prometheus exposition format; dùng Telegraf `inputs.prometheus` hoặc Prometheus scrape.
- **InfluxDB 3 Core/Enterprise:** `/metrics` trả Prometheus-compatible server metrics trên HTTP API; dùng Telegraf `inputs.prometheus` hoặc Prometheus. Enterprise có system token chỉ đọc dành riêng cho metrics.

Không nhầm endpoint metrics với health check, cũng không nhầm metrics của tiến trình InfluxDB với CPU/RAM/disk của host. Đây là các nguồn dữ liệu khác nhau và nên được thu thập, lưu giữ có chủ đích.

Sau bài học, bạn có thể chọn đúng endpoint/plugin theo phiên bản, xác minh response, cấu hình Telegraf scrape, xác thực và gửi metrics đến monitoring instance, dùng Prometheus khi phù hợp, phân biệt server metrics/host metrics/usage telemetry và xử lý lỗi authentication/TLS.

## 1. Kiến trúc thu thập metrics

### 1.1. Luồng dữ liệu khuyến nghị

Một hệ thống monitoring cơ bản có ba thành phần:

1. **Target:** InfluxDB instance cần theo dõi, cung cấp endpoint metrics.
2. **Collector:** Telegraf hoặc Prometheus scrape endpoint theo chu kỳ.
3. **Monitoring backend:** InfluxDB/Prometheus/Grafana hoặc nền tảng quan sát khác để lưu dữ liệu, truy vấn và phát cảnh báo.

```mermaid
flowchart LR
    A["InfluxDB server<br/>/debug/vars hoặc /metrics"] --> B["Telegraf / Prometheus"]
    C["Host OS<br/>CPU, RAM, disk, network"] --> B
    B --> D["Monitoring InfluxDB riêng"]
    B --> E["Prometheus TSDB"]
    D --> F["Dashboard / Alert"]
    E --> F
```

Collector có thể chạy trên cùng host với InfluxDB để scrape loopback endpoint, nhưng backend nhận metrics nên nằm ngoài failure domain của server được giám sát. Nếu InfluxDB đang gặp sự cố mà chính nó là nơi lưu metrics duy nhất, bạn có thể mất dữ liệu đúng lúc cần điều tra nhất.

### 1.2. Ba nhóm số liệu cần phân biệt

| Nhóm | Nguồn | Ví dụ |
|---|---|---|
| InfluxDB server metrics | `/debug/vars` hoặc `/metrics` | HTTP requests, writes, queries, storage, runtime, task |
| Host metrics | Telegraf system inputs hoặc system exporter | CPU, RAM, filesystem, disk I/O, network, process |
| Health/version | `/health`, `/ping` hoặc endpoint tương ứng | Service sẵn sàng, version/build, process identity |

Server metrics trả lời câu hỏi InfluxDB đang xử lý workload ra sao. Host metrics cho biết tài nguyên hệ điều hành có bị cạn hay không. Health check chỉ phản ánh trạng thái phục vụ theo hợp đồng endpoint; một endpoint trả `200` không chứng minh write/query latency đang tốt.

### 1.3. Chọn collector

- Chọn **Telegraf** khi muốn gom nhiều input plugin, gắn tag, lọc metrics và gửi đến InfluxDB hoặc nhiều output khác nhau.
- Chọn **Prometheus** khi hạ tầng đã có Prometheus, cần scrape service discovery, relabeling và hệ sinh thái PromQL/Alertmanager.
- Có thể dùng đồng thời: Prometheus scrape metrics endpoint, còn Telegraf thu host metrics và các nguồn không có Prometheus exposition.

## 2. Định dạng metrics và cách đọc

### 2.1. Prometheus exposition format

Endpoint `/metrics` thường trả về văn bản Prometheus:

```text
# HELP example_requests_total Total number of requests.
# TYPE example_requests_total counter
example_requests_total{handler="/write"} 1204

# HELP example_inflight_requests Current in-flight requests.
# TYPE example_inflight_requests gauge
example_inflight_requests 7
```

Mỗi metric có tên, label tùy chọn và giá trị. Hai dòng `HELP` và `TYPE` mô tả metric:

| Type | Ý nghĩa | Cách quan sát |
|---|---|---|
| Counter | Giá trị chỉ tăng, có thể reset khi process restart | Tính tốc độ tăng theo thời gian, không chỉ nhìn giá trị tuyệt đối |
| Gauge | Giá trị có thể tăng hoặc giảm | Quan sát giá trị hiện tại, min/max và thời gian vượt ngưỡng |
| Histogram | Phân phối quan sát được theo bucket, count và sum | Dùng bucket để phân tích latency/size distribution |
| Summary | Quantile và thống kê tổng hợp tại instrumentation | Diễn giải theo metric definition; không cộng quantile giữa các instance |

Không cộng trực tiếp counter giữa các thời điểm để suy ra throughput. Với counter, cần lấy delta hoặc rate trong một cửa sổ thời gian và xử lý reset khi process restart.

### 2.2. Label và cardinality

Prometheus label được chuyển thành tag khi Telegraf parse metric. Dùng label có tập giá trị hữu hạn và ổn định như `instance`, `job`, `region`, `endpoint` hoặc `status_code` khi cần phân tích. Tránh giữ label có giá trị gần như duy nhất cho mỗi event, ví dụ request ID, trace ID hoặc raw URL chứa ID người dùng; chúng làm cardinality tăng nhanh.

Khi scrape nhiều server, phải gắn định danh target để không trộn metrics:

- `instance` hoặc `server` để xác định node.
- `cluster` để xác định cụm.
- `environment` để phân biệt dev/staging/production.
- `role` nếu kiến trúc có query node, ingest node hoặc process node.

Không dùng hostname làm tag nếu hostname thay đổi liên tục theo mỗi lần triển khai mà không có giá trị vận hành.

## 3. InfluxDB 1.x: debug vars, internal database và Telegraf

### 3.1. Endpoint debug vars là nguồn JSON metrics

InfluxDB 1.x cung cấp runtime statistics tại:

```http
GET http://localhost:8086/debug/vars
```

Response là JSON, chứa số liệu runtime và các subsystem. Telegraf `inputs.influxdb` được thiết kế để đọc endpoint này; plugin tự chuyển các nhóm số liệu thành measurement/field phù hợp. Danh sách measurement và field được xây dựng theo phiên bản InfluxDB đang chạy nên có thể khác giữa các release.

Kiểm tra endpoint:

```bash
curl --fail --silent --show-error \
  http://127.0.0.1:8086/debug/vars
```

Nếu HTTP authentication được bật, cấu hình username/password hoặc phương thức xác thực phù hợp với endpoint. Không mở `/debug/vars` ra Internet; chỉ cho phép collector từ mạng quản trị truy cập.

### 3.2. Thu thập bằng Telegraf

Ví dụ cấu hình Telegraf trên node InfluxDB 1.x:

```toml
[agent]
  interval = "10s"
  round_interval = true
  flush_interval = "10s"

[[inputs.influxdb]]
  urls = ["http://127.0.0.1:8086/debug/vars"]
  timeout = "5s"
  # Nếu endpoint yêu cầu HTTP Basic Authentication:
  # username = "SERVICE_USER_FROM_SECRET_STORE"
  # password = "SERVICE_PASSWORD_FROM_SECRET_STORE"

[[outputs.influxdb]]
  urls = ["https://monitor.example.internal:8086"]
  database = "influxdb_ops"
  username = "MONITOR_DB_USER_FROM_SECRET_STORE"
  password = "MONITOR_DB_PASSWORD_FROM_SECRET_STORE"
```

`inputs.influxdb` đọc JSON từ `/debug/vars`. `interval` xác định chu kỳ thu thập; `timeout` giới hạn thời gian chờ endpoint; `outputs.influxdb` gửi metrics đến một InfluxDB monitoring độc lập.

Các chuỗi `*_FROM_SECRET_STORE` là placeholder. Thay bằng tham chiếu secret được hỗ trợ trong môi trường Telegraf; không commit password/token thật vào file cấu hình.

Nếu monitoring backend yêu cầu TLS, dùng CA/certificate được tin cậy. Không tắt kiểm tra certificate để né lỗi cấu hình TLS.

### 3.3. Database nội bộ

InfluxDB 1.x mặc định ghi internal runtime/performance metrics vào database `_internal`. Database được tạo tự động nếu chưa có và retention policy mặc định là bảy ngày. Có thể xem measurement hiện có:

```sql
SHOW MEASUREMENTS ON "_internal";
```

Hoặc đọc thống kê:

```sql
SHOW STATS;
SHOW DIAGNOSTICS;
```

Các measurement thường gặp tùy phiên bản và subsystem gồm `httpd`, `write`, `queryExecutor`, `runtime`, `shard`, `tsm1_engine` và `database`. Không giả định mọi measurement luôn xuất hiện: một số series chỉ được tạo sau khi subsystem tương ứng đã chạy.

### 3.4. Vì sao production nên thu thập bên ngoài

`_internal` hữu ích cho phát triển và chẩn đoán, nhưng việc ghi metrics nội bộ cũng tiêu thụ tài nguyên. InfluxData không khuyến nghị dựa vào `_internal` trong production cluster bận vì overhead có thể làm nặng thêm một server vốn đang quá tải.

Đối với production:

- Dùng Telegraf `inputs.influxdb` đọc `/debug/vars`.
- Gửi metrics tới monitoring instance riêng.
- Chỉ tắt `[monitor].store-enabled` khi đã có phương án external monitoring và đã xác nhận collector hoạt động.

Thiết lập:

```toml
[monitor]
  store-enabled = false
```

`store-enabled` mặc định là `true`; biến môi trường tương ứng là `INFLUXDB_MONITOR_STORE_ENABLED`. Thay đổi cấu hình cần được áp dụng theo quy trình restart/configuration của deployment. Tắt `_internal` không đồng nghĩa với việc endpoint `/debug/vars` bị xóa; đây là hai cơ chế khác nhau.

### 3.5. Endpoint metrics Prometheus trong InfluxDB 1.x

InfluxDB 1.x còn cung cấp `/metrics` theo Prometheus exposition format, nhưng endpoint này chủ yếu xuất Go runtime metrics. Nó hữu ích để theo dõi goroutines, memory allocation và runtime; không đồng nghĩa toàn bộ InfluxDB internal metrics trong `/debug/vars` đã được chuyển sang Prometheus format.

Nếu muốn lấy Go runtime metrics bằng Prometheus, scrape `/metrics`. Nếu cần InfluxDB subsystem metrics, dùng `/debug/vars` với Telegraf `inputs.influxdb`.

## 4. InfluxDB 2.x: Prometheus endpoint

### 4.1. Endpoint và nội dung

InfluxDB OSS 2.x cung cấp:

```http
GET http://localhost:8086/metrics
Authorization: Bearer <INFLUX_TOKEN>
```

Endpoint trả Prometheus plain-text exposition format, với các nhóm metrics liên quan:

- BoltDB.
- Go runtime.
- HTTP API.
- InfluxDB objects và queries, bao gồm query controller.
- InfluxDB services.
- Storage.
- Tasks.

Ví dụ kiểm tra:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer INFLUX_METRICS_TOKEN" \
  http://127.0.0.1:8086/metrics
```

Response `200` là nội dung metrics dạng text; nếu gặp `401` hoặc `403`, kiểm tra token và cấu hình authentication thay vì kết luận endpoint không được hỗ trợ.

### 4.2. Cấu hình Telegraf Prometheus input

Telegraf dùng Prometheus input plugin để scrape endpoint:

```toml
[agent]
  interval = "15s"
  round_interval = true

[[inputs.prometheus]]
  urls = ["https://influxdb2.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb2-metrics.token"
  tls_ca = "/etc/telegraf/certs/monitoring-ca.pem"
  timeout = "5s"

[[outputs.influxdb_v2]]
  urls = ["https://monitor.example.internal:8086"]
  token = "MONITOR_INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "operations"
  bucket = "influxdb-monitoring"
```

`bearer_token` trỏ tới file chứa token thô, không thêm tiền tố `Bearer`. Telegraf tự đưa token vào Authorization header. Plugin cũng hỗ trợ secret store và `bearer_token_string`; ưu tiên file/secret store thay vì ghi token trực tiếp trong TOML.

`metric_version` quyết định cách Telegraf ánh xạ Prometheus metric thành Telegraf metric. `1` thường phù hợp khi cần mỗi metric family thành một measurement riêng; kiểm tra schema output trước khi chuẩn hóa dashboard.

### 4.3. Kiểm tra cấu hình metrics endpoint

Trong InfluxDB 2.x, tùy chọn `metrics-disabled` điều khiển HTTP `/metrics` endpoint:

| Cấu hình | Giá trị mặc định |
|---|---|
| `metrics-disabled` | `false` |
| Environment variable | `INFLUXD_METRICS_DISABLED` |
| CLI flag | `--metrics-disabled` |

Nếu endpoint trả `404` hoặc không có metrics, kiểm tra option này và cấu hình đang chạy. Không bật lại endpoint bằng cách sửa một file cấu hình không được service sử dụng; xác minh nguồn cấu hình thực tế (config file, environment variable, container arguments).

### 4.4. Health check không phải metrics scrape

InfluxDB 2.x có `/health` để trả trạng thái health summary dạng JSON. Dùng endpoint này cho liveness/readiness check; dùng `/metrics` để thu thập chuỗi số liệu hiệu năng. Một lần `/health` trả `pass` không thay thế dashboard về query latency, write throughput hoặc memory.

## 5. InfluxDB 3 Core và Enterprise: Prometheus endpoint

### 5.1. Endpoint server metrics

InfluxDB 3 Core và Enterprise cung cấp endpoint Prometheus-compatible:

```http
GET https://localhost:8181/metrics
Authorization: Bearer <INFLUX_TOKEN>
```

Endpoint dùng cổng HTTP API của InfluxDB 3 (mặc định thường là `8181`) và trả server metrics. Dùng HTTPS/TLS trong mạng production; nếu TLS termination nằm ở reverse proxy, cấu hình scrape theo endpoint thực tế và bảo vệ đường truyền nội bộ.

Kiểm tra:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer INFLUX_METRICS_TOKEN" \
  https://localhost:8181/metrics
```

### 5.2. Phân quyền scrape metrics trong Enterprise

InfluxDB 3 Enterprise hỗ trợ system resource token. Để scrape metrics, tạo token chỉ đọc resource `metrics`:

```bash
influxdb3 create token \
  --permission "system:metrics:read" \
  --name "telegraf-influxdb-metrics" \
  --expiry 1y \
  --token INFLUX_ADMIN_TOKEN
```

Token này chỉ đọc system metrics. Không dùng database token như `db:operations:read` cho `/metrics`; database permission không tương đương system permission.

### 5.3. InfluxDB 3 Core và phạm vi admin token

InfluxDB 3 Core sử dụng admin tokens có quyền hệ thống rộng. Với server đang bật authentication mặc định, endpoint `/metrics` yêu cầu token hợp lệ. Không chia sẻ operator/admin token cho nhiều collector hoặc người dùng.

Nếu phiên bản Core/deployment của bạn chưa hỗ trợ system-scoped token, dùng credential quản trị riêng cho collector, giới hạn quyền đọc secret và mạng truy cập. Chỉ cân nhắc cấu hình endpoint metrics không cần authentication khi đã xác nhận tính năng đó có trong release đang chạy và endpoint chỉ có thể truy cập từ mạng monitoring tin cậy. Không expose endpoint không xác thực ra Internet hoặc mạng người dùng.

### 5.4. Phân biệt health, ping và metrics

| Endpoint | Mục đích | Nội dung |
|---|---|---|
| `/health` | Kiểm tra service đang hoạt động | `OK` hoặc lỗi; không thay thế metrics |
| `/ping` | Lấy thông tin version/build/process | Version, revision, process ID và response headers |
| `/metrics` | Thu thập server metrics | Prometheus exposition format |

Trong Core và Enterprise, các endpoint này yêu cầu authentication theo mặc định ở các release tương ứng; dùng Bearer token. Enterprise có thể cấp riêng `system:health:read`, `system:ping:read` và `system:metrics:read` cho từng mục đích.

### 5.5. Host metrics và system metrics plugin

`/metrics` là metrics do server expose; không giả định endpoint này bao phủ mọi thông tin về filesystem, disk I/O, NIC hoặc từng CPU core của host. Thu thập host metrics riêng bằng Telegraf `inputs.cpu`, `inputs.mem`, `inputs.disk`, `inputs.diskio`, `inputs.net`, `inputs.system` hoặc exporter hệ điều hành.

InfluxDB 3 còn có official System Metrics plugin để thu CPU, memory, disk và network metrics vào database thông qua Processing Engine. Plugin này là một đường thu thập host metrics riêng, không phải tên khác của endpoint server `/metrics`. Khi dùng plugin, chọn interval phù hợp và kiểm tra plugin log để tránh bản thân việc thu thập tạo tải CPU đáng kể.

Ví dụ tạo scheduled trigger trong InfluxDB 3 Core:

```bash
influxdb3 create trigger \
  --database system_monitoring \
  --path "gh:influxdata/system_metrics/system_metrics.py" \
  --trigger-spec "every:30s" \
  system_metrics_trigger
```

System Metrics plugin yêu cầu Processing Engine được bật. Plugin thu CPU, memory, disk và network từ host nơi process chạy; lần đầu hoặc sau khi trigger restart, một số rate/delta cần hai lần thu thập liên tiếp mới có dữ liệu. Nếu cần host metrics của nhiều node, triển khai collector/plugin trên từng node cần quan sát và gắn hostname/role riêng.

## 6. Cấu hình Telegraf theo phiên bản InfluxDB

### 6.1. Bảng chọn input plugin

| InfluxDB | Endpoint nguồn | Telegraf input | Định dạng |
|---|---|---|---|
| 1.x | `/debug/vars` | `inputs.influxdb` | InfluxDB-formatted JSON |
| 1.x Go runtime | `/metrics` | `inputs.prometheus` | Prometheus text |
| 2.x | `/metrics` | `inputs.prometheus` | Prometheus text |
| 3.x Core/Enterprise | `/metrics` | `inputs.prometheus` | Prometheus-compatible text |

Không dùng `inputs.influxdb` cho `/metrics` của v2/v3; plugin đó dành cho JSON InfluxDB-formatted endpoint như `/debug/vars` v1.

### 6.2. Một Telegraf agent thu thập nhiều target

Có thể cấu hình nhiều plugin instance để thu thập nhiều InfluxDB node:

```toml
[global_tags]
  environment = "production"
  role = "influxdb"

[agent]
  interval = "15s"
  flush_interval = "15s"
  round_interval = true

[[inputs.prometheus]]
  urls = ["https://influxdb-a.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb-a.token"
  url_tag = "scrape_url"
  timeout = "5s"

[[inputs.prometheus]]
  urls = ["https://influxdb-b.example.internal:8086/metrics"]
  metric_version = 1
  bearer_token = "/etc/telegraf/secrets/influxdb-b.token"
  url_tag = "scrape_url"
  timeout = "5s"

[[outputs.influxdb_v2]]
  urls = ["https://monitor.example.internal:8086"]
  token = "MONITOR_INFLUX_TOKEN_FROM_SECRET_STORE"
  organization = "operations"
  bucket = "influxdb-monitoring"
```

Ví dụ trên minh họa hai node InfluxDB 2.x. Nếu một node dùng InfluxDB 3, thay input URL/port và token theo mục 5; nếu dùng InfluxDB 1.x, thêm `inputs.influxdb` cho `/debug/vars`.

### 6.3. Gửi metrics tới InfluxDB 3

Nếu monitoring backend là InfluxDB 3, Telegraf cần `outputs.influxdb_v3` (Telegraf v1.38.0 trở lên):

```toml
[[outputs.influxdb_v3]]
  urls = ["https://monitor-v3.example.internal:8181"]
  token = "MONITOR_V3_TOKEN_FROM_SECRET_STORE"
  database = "operations"
```

Khi scrape Prometheus metrics rồi ghi vào InfluxDB 3, đặt `metric_version = 1`. Telegraf giải mã mỗi Prometheus metric thành một Telegraf metric riêng. `metric_version = 2` gom tất cả metric name thành field trong một measurement rộng và thưa; cách này có thể làm schema kém phù hợp và query chậm trong InfluxDB 3.

### 6.4. Lọc metrics không cần thiết

Sau lần scrape đầu, xem tên measurement, field và tag thực tế. Dùng `namepass`/`namedrop`, `fieldinclude`/`fieldexclude`, `taginclude`/`tagexclude` để chỉ giữ metrics phục vụ vận hành. Không loại bỏ các counter/gauge quan trọng trước khi xác định dashboard hoặc alert sẽ dùng chúng.

Giữ số tag có cardinality cao ở mức tối thiểu. Với Prometheus labels, đặc biệt tránh request ID, trace ID, session ID và URL động.

## 7. Scrape trực tiếp bằng Prometheus

Nếu đã có Prometheus, có thể scrape trực tiếp endpoint thay vì đưa qua Telegraf. Ví dụ cấu hình khái quát:

```yaml
scrape_configs:
  - job_name: influxdb-v2
    metrics_path: /metrics
    scrape_interval: 15s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/influxdb-v2.token
    static_configs:
      - targets:
          - influxdb-a.example.internal:8086
          - influxdb-b.example.internal:8086

  - job_name: influxdb-v3
    metrics_path: /metrics
    scrape_interval: 15s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/influxdb-v3-metrics.token
    static_configs:
      - targets:
          - influxdb3.example.internal:8181
```

Đây là ví dụ Prometheus scrape config; xác nhận phiên bản Prometheus hỗ trợ `authorization.credentials_file`. Với InfluxDB 3 Enterprise, token của job v3 có thể là `system:metrics:read`. Với InfluxDB 3 Core, sử dụng phương thức token/authentication phù hợp release và chính sách nội bộ.

Prometheus scrape `/metrics` của InfluxDB 1.x chỉ lấy Go runtime metrics; để lấy InfluxDB 1.x subsystem metrics từ `/debug/vars`, dùng Telegraf `inputs.influxdb` hoặc một exporter/parser JSON thích hợp.

## 8. Xác minh collection và lưu dữ liệu

### 8.1. Kiểm tra endpoint trước khi bật service

Thực hiện theo thứ tự:

1. Xác định version/edition và port của InfluxDB.
2. Gọi đúng endpoint bằng `curl`.
3. Xác nhận HTTP status là `200`.
4. Kiểm tra content type và response format.
5. Xác nhận token/username có quyền đọc endpoint.
6. Chạy thử Telegraf input.
7. Kiểm tra dữ liệu xuất hiện trong monitoring backend.

Không kiểm tra endpoint bằng browser cá nhân nếu URL yêu cầu token; không dán token vào URL query string.

### 8.2. Test input của Telegraf

Telegraf `--test` chạy input và in metrics thu thập được ra stdout:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --input-filter prometheus \
  --test
```

Với InfluxDB 1.x:

```bash
telegraf --config /etc/telegraf/telegraf.conf \
  --input-filter influxdb \
  --test
```

`--test` giúp kiểm tra input, parser, authentication và TLS. Nó không chứng minh output đã ghi thành công vào monitoring database. Sau khi input test pass, chạy agent theo chế độ vận hành hoặc dùng `--once` để kiểm tra end-to-end một lần.

### 8.3. Kiểm tra dữ liệu ở backend

Trong InfluxDB 2.x, query bucket monitoring bằng Flux:

```flux
from(bucket: "influxdb-monitoring")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "go_goroutines")
    |> last()
```

Tên measurement cụ thể phụ thuộc metric exposition và Telegraf `metric_version`; trước khi dùng query, khám phá measurement hiện có trong bucket.

Trong InfluxDB 3, dùng SQL trên database đã cấu hình:

```sql
SHOW TABLES;
```

Sau đó query bảng metric thực tế:

```sql
SELECT *
FROM go_goroutines
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
```

Tên bảng là ví dụ; hãy thay bằng table được tạo từ metric đã scrape. Kiểm tra timestamp tăng đều theo scrape interval và tag `scrape_url`/`host` giúp phân biệt target.

### 8.4. Thiết kế bucket/database monitoring

Tạo nơi lưu metrics riêng để:

- Đặt retention phù hợp với mục tiêu điều tra.
- Tránh trộn metrics vận hành với metrics nghiệp vụ.
- Cấp quyền đọc/ghi độc lập cho Telegraf, dashboard và alert service.
- Dễ thay collector hoặc chuyển backend mà không ảnh hưởng dữ liệu ứng dụng.

Không giữ raw metrics vô hạn theo mặc định. Chọn retention theo tần suất scrape, số target, số metric family, cardinality và thời gian cần điều tra.

## 9. Các chỉ số vận hành cần quan sát

Khi xây dựng dashboard cho InfluxDB, phân nhóm metric theo câu hỏi vận hành:

| Nhóm | Câu hỏi cần trả lời | Chỉ số nên tìm trong endpoint/metrics |
|---|---|---|
| Availability | Server có còn phục vụ không? | Health check, scrape success, process uptime |
| HTTP | Request có tăng lỗi hoặc đang chờ lâu không? | Request count, status/error counters, active requests, duration |
| Write path | Ingest có bị nghẽn không? | Write request/line counters, write errors, write latency nếu có |
| Query path | Query có chậm hoặc bị queue không? | Query count, query duration, active/queued query nếu phiên bản expose |
| Storage | Engine có gặp vấn đề flush/compaction không? | Shard/storage/TSM metrics ở v1/v2; storage/file metrics ở v3 |
| Runtime | Process có thiếu tài nguyên không? | Heap/allocated memory, GC, goroutines, CPU và RSS |
| Host | Máy chủ có cạn tài nguyên không? | CPU, RAM, disk free, disk I/O latency, network |

Tên metric cụ thể thay đổi theo version và build. Luôn đọc `HELP`/`TYPE` trong exposition hoặc kiểm tra Telegraf output thay vì copy tên metric từ một phiên bản khác.

### 9.1. Counter và rate

Counter thường là tổng tích lũy kể từ khi process khởi động. Để quan sát request/second hoặc bytes/second, tính rate/delta theo cửa sổ thời gian và xử lý reset khi process restart. Không cảnh báo chỉ dựa trên giá trị counter tuyệt đối.

### 9.2. Gauge và ngưỡng

Gauge thể hiện trạng thái tại thời điểm scrape, ví dụ goroutine hiện tại hoặc active requests. Đối với gauge, dùng cửa sổ thời gian để tránh cảnh báo vì một spike rất ngắn nếu điều đó không đại diện cho sự cố kéo dài.

### 9.3. Histogram và latency

Nếu endpoint expose histogram cho latency, dùng bucket/count/sum để tính phân vị theo phương pháp mà hệ thống metrics hỗ trợ. Không lấy trung bình của các p95 đã tính riêng ở từng instance rồi coi đó là p95 toàn cụm.

## 10. Monitoring độc lập và độ tin cậy của collector

### 10.1. Watcher of watchers cho InfluxDB 1.x

Mô hình watcher of watchers đặt monitoring TICK stack trên phần cứng độc lập với cluster được theo dõi. Telegraf chạy trên từng node chính, đọc `/debug/vars` và gửi dữ liệu về monitor. Đây là cách giảm sự phụ thuộc vào `_internal` và tránh mất toàn bộ lịch sử giám sát khi primary cluster gặp sự cố.

### 10.2. Telegraf phải có khả năng chịu lỗi

Kiểm tra:

- `interval` không quá ngắn so với kích thước response và khả năng server.
- `timeout` ngắn hơn hoặc phù hợp với interval.
- Output có retry/buffer phù hợp khi monitoring backend tạm thời không khả dụng.
- Dung lượng buffer trên đĩa đủ cho khoảng gián đoạn dự kiến nếu bật persistent queue.
- Không tạo hai collector trùng nhau trên cùng target nếu không cần thiết.

Nếu collector ngừng hoạt động, dashboard có thể hiển thị dữ liệu cũ mà không báo rõ target đã mất. Theo dõi thêm scrape success/last sample age và Telegraf agent health để phát hiện khoảng trống dữ liệu.

### 10.3. Scrape interval

Interval 10–30 giây là điểm bắt đầu phổ biến cho nhiều workload, không phải chuẩn bắt buộc. Chọn interval dựa trên:

- Độ nhạy cần phát hiện sự cố.
- Kích thước response `/metrics`.
- Số node và số collector.
- Chi phí lưu trữ và cardinality.
- Tải mà endpoint metrics tạo thêm cho server.

Scrape mỗi giây có thể tạo nhiều request và dữ liệu hơn mức cần thiết. Nếu chỉ cần phát hiện trend vài phút, interval 15 hoặc 30 giây thường dễ vận hành hơn.

## 11. Bảo mật endpoint và credential

- Giữ endpoint metrics trong mạng quản trị; không public trực tiếp.
- Dùng HTTPS và CA/certificate hợp lệ khi đi qua mạng.
- Cấp token chỉ có quyền đọc metrics nếu edition hỗ trợ (InfluxDB 3 Enterprise).
- Với InfluxDB 2.x, dùng token dành riêng cho collector; không dùng Operator/admin token nếu không cần.
- Với InfluxDB 3 Core, admin token có quyền rộng; bảo vệ token như credential quản trị hệ thống.
- Đọc secret từ file hoặc secret manager; không ghi token trong repository, command history hoặc log.
- Chỉ cho phép IP/identity của collector truy cập `/metrics` và `/debug/vars`.
- Nếu buộc phải bỏ authentication cho endpoint metrics, giới hạn bind/firewall vào mạng tin cậy và xác nhận hành vi của đúng release.

Telegraf Prometheus input hỗ trợ `bearer_token` (đọc token từ file), `bearer_token_string`, HTTP Basic Authentication và TLS client configuration. Không đặt tiền tố `Bearer` vào nội dung file token vì plugin tự dựng Authorization header.

## 12. Phân biệt usage telemetry với metrics endpoint

InfluxDB 3 Core và Enterprise còn có usage telemetry gửi đến InfluxData. Đây là cơ chế riêng, không phải Prometheus `/metrics` scrape:

- Thu thập một số số liệu sử dụng sản phẩm như CPU/memory của process, write/query counts, Parquet file/row counts và Processing Engine trigger counts.
- Một số số liệu được lấy mỗi 60 giây, sau đó telemetry được gửi theo chu kỳ khoảng một giờ.
- Usage telemetry không gửi database contents, query text hoặc dữ liệu người dùng theo tài liệu sản phẩm.
- Có thể opt out bằng `--disable-telemetry-upload` hoặc `INFLUXDB3_DISABLE_TELEMETRY_UPLOAD=true`.

Tắt usage telemetry không đồng nghĩa endpoint `/metrics` bị tắt. Ngược lại, scrape `/metrics` bằng Telegraf không đồng nghĩa đã bật hoặc tắt usage telemetry.

## 13. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| InfluxDB 1.x `/debug/vars` trả 404 | Sai port/path, HTTP endpoint không bật hoặc reverse proxy không chuyển tiếp path | Kiểm tra endpoint local, bind address và proxy route |
| Telegraf `inputs.influxdb` không parse `/metrics` | Dùng plugin JSON cho Prometheus text | Dùng `inputs.prometheus` cho `/metrics` |
| InfluxDB 2.x `/metrics` trả 404 | `metrics-disabled` đang bật hoặc endpoint bị proxy chặn | Kiểm tra `INFLUXD_METRICS_DISABLED`, CLI flag và proxy |
| `/metrics` trả 401 | Thiếu/sai token hoặc sai Authorization scheme | Với v2/v3 dùng Bearer token theo API docs; kiểm tra secret file |
| `/metrics` trả 403 ở Enterprise 3 | Token là database token thay vì system token | Cấp `system:metrics:read` |
| Telegraf báo TLS handshake error | CA/SAN/hostname không khớp hoặc certificate hết hạn | Cập nhật CA/certificate và URL đúng hostname |
| Scrape thành công nhưng không có dữ liệu mới | Output lỗi, token write sai hoặc backend/bucket/database sai | Kiểm tra Telegraf output log và query backend |
| Dữ liệu xuất hiện thành một bảng quá rộng trong InfluxDB 3 | Prometheus `metric_version = 2` tạo sparse wide table | Chọn `metric_version = 1` khi ghi vào InfluxDB 3 |
| Cardinality tăng bất thường | Prometheus label động hoặc tag có giá trị duy nhất | Loại label không cần thiết, dùng taginclude/tagexclude |
| Dashboard có khoảng trống | Collector dừng, scrape timeout hoặc backend mất kết nối | Theo dõi last sample age, Telegraf health và output retry |
| CPU InfluxDB tăng sau khi bật monitoring | Interval quá ngắn hoặc response metrics quá lớn | Tăng interval, lọc metric, chuyển collection ra node khác |
| `_internal` làm cluster nặng | Ghi self-monitoring metrics trên workload production bận | Dùng external Telegraf watcher và cân nhắc `store-enabled = false` |

## 14. Bài thực hành

### Bài A — Chọn plugin đúng cho InfluxDB 1.x

Một InfluxDB 1.x expose `/debug/vars` dạng JSON. Nên dùng Telegraf input nào?

**Đáp án:** `[[inputs.influxdb]]` với `urls = ["http://localhost:8086/debug/vars"]`. `inputs.prometheus` chỉ dùng khi scrape endpoint Prometheus text như `/metrics`.

### Bài B — Chọn plugin đúng cho InfluxDB 2.x

Một InfluxDB 2.x expose `/metrics` và yêu cầu token. Cấu hình nào phù hợp?

**Đáp án:** `[[inputs.prometheus]]`, URL `/metrics`, `metric_version = 1`, và `bearer_token` trỏ đến file secret chứa token. Kiểm tra `metrics-disabled` nếu endpoint không phản hồi.

### Bài C — Cấp quyền metrics cho Enterprise 3

Telegraf chỉ cần đọc `/metrics` của InfluxDB 3 Enterprise. Có nên cấp database token `db:ops:read` không?

**Đáp án:** Không. Tạo system token `system:metrics:read`. Database token không có quyền gọi system metrics endpoint.

### Bài D — Tại sao không chỉ dùng database nội bộ?

Một cluster InfluxDB 1.x đang quá tải. Nhóm vận hành muốn theo dõi chính cluster bằng `_internal`. Rủi ro nào cần cân nhắc?

**Đáp án:** Việc ghi metrics nội bộ tạo thêm overhead trên cluster đang bận. Dùng Telegraf đọc `/debug/vars` và gửi sang monitoring instance độc lập; cân nhắc tắt `store-enabled` sau khi external collection đã xác nhận.

### Bài E — Metrics không vào InfluxDB 3

Telegraf scrape thành công, nhưng monitoring database có một table rộng với nhiều cột null. Nguyên nhân có thể là gì?

**Đáp án:** Prometheus input đang dùng `metric_version = 2`. Đổi sang `metric_version = 1` khi ghi vào InfluxDB 3 để mỗi Prometheus metric được lưu như một measurement/table riêng.

## 15. Checklist triển khai production

- [ ] Đã xác định đúng InfluxDB version, edition và endpoint.
- [ ] Đã chọn `/debug/vars` hay `/metrics` theo đúng định dạng.
- [ ] Đã phân biệt server metrics, host metrics và health check.
- [ ] Đã kiểm tra endpoint bằng HTTP request trước khi cấu hình collector.
- [ ] Đã dùng Telegraf input plugin phù hợp với phiên bản.
- [ ] Đã xác thực bằng token/credential có phạm vi tối thiểu.
- [ ] Đã dùng TLS và CA/certificate hợp lệ.
- [ ] Đã đặt scrape interval và timeout phù hợp.
- [ ] Đã lọc metric/label không cần thiết và kiểm soát cardinality.
- [ ] Đã chọn `metric_version = 1` nếu ghi Prometheus metrics vào InfluxDB 3.
- [ ] Đã gửi metrics đến monitoring backend độc lập.
- [ ] Đã kiểm tra output và timestamp trong backend.
- [ ] Đã theo dõi collector health và last sample age.
- [ ] Đã cân nhắc overhead của `_internal` trên InfluxDB 1.x production.
- [ ] Đã tách usage telemetry của InfluxDB 3 khỏi `/metrics` endpoint.
- [ ] Đã có dashboard/cảnh báo cho scrape failure, write/query, runtime và host resources.

## 16. Tài liệu chính thức để đối chiếu

1. [InfluxDB 1 OSS — internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/) — internal metrics, database nội bộ, overhead và external monitoring.
2. [InfluxDB 1 OSS — Configure a watcher of watchers](https://docs.influxdata.com/influxdb/v1/administration/monitor/external-monitor-setup/) — Telegraf trên từng node, `/debug/vars` và monitoring instance độc lập.
3. [InfluxDB 1 OSS — Performance metrics commands](https://docs.influxdata.com/influxdb/v1/administration/monitor/performance-metrics-commands/) — `SHOW STATS`, database nội bộ và `/metrics`.
4. [Telegraf — InfluxDB input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/influxdb/) — scrape `/debug/vars` cho InfluxDB v1 và gợi ý Prometheus input cho v2.
5. [InfluxDB OSS v2 — Metrics](https://docs.influxdata.com/influxdb/v2/api/metrics/) — `/metrics`, Bearer token và Prometheus exposition.
6. [InfluxDB OSS v2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/) — nhóm metrics BoltDB, Go runtime, HTTP API, storage, services và tasks.
7. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `metrics-disabled`.
8. [Telegraf — Prometheus input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/prometheus/) — scrape URLs, bearer token, TLS và metric version.
9. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — `/health`, `/ping` và `/metrics`.
10. [InfluxDB 3 Enterprise — Server information](https://docs.influxdata.com/influxdb3/enterprise/api/server-information/) — endpoint server metrics và health authentication.
11. [InfluxDB 3 Enterprise — Create a resource token](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/) — system token `system:metrics:read`.
12. [InfluxDB 3 Core — Usage telemetry](https://docs.influxdata.com/influxdb3/core/reference/telemetry/) — dữ liệu usage telemetry, tần suất và opt-out.
13. [Telegraf — Scrape Prometheus endpoints](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/) — `metric_version = 1` khi ghi Prometheus metrics vào InfluxDB 3.
14. [Telegraf — InfluxDB v3 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/) — yêu cầu Telegraf 1.38.0+, token và database.
15. [InfluxDB 3 Core — System Metrics plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/system-metrics/) — plugin thu thập CPU, memory, disk và network qua Processing Engine.
16. [InfluxDB 3 Enterprise — System Metrics plugin](https://docs.influxdata.com/influxdb3/enterprise/plugins/library/official/system-metrics/) — trigger, package dependencies, metric groups và troubleshooting.

**Ghi nhớ:** InfluxDB 1.x dùng `/debug/vars` cùng Telegraf `inputs.influxdb` để lấy subsystem metrics; `/metrics` của v1 chủ yếu là Go runtime. InfluxDB 2.x và 3.x dùng Prometheus-compatible `/metrics` với `inputs.prometheus`. InfluxDB 3 Enterprise có thể cấp system token `system:metrics:read`; Core dùng cơ chế authentication của phiên bản đang chạy và cần bảo vệ admin credential. Thu thập metrics đến một monitoring backend độc lập, theo dõi cả collector lẫn host, và kiểm tra dữ liệu thực sự xuất hiện trước khi coi hệ thống monitoring đã hoạt động.
