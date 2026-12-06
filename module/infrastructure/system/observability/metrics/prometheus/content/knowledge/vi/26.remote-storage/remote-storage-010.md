# remote_read lấy dữ liệu mẫu và khác biệt với chuyển cả biểu thức PromQL đi xử lý

## 1. Tình huống: biểu đồ chỉ một đường nhưng truy vấn dùng rất nhiều RAM

Một đội vận hành Prometheus chỉ giữ dữ liệu TSDB cục bộ 15 ngày, đồng thời đưa metrics vào backend lưu trữ dài hạn 90 ngày. Để dùng dữ liệu cũ trên một Prometheus query endpoint, họ bật `remote_read`. Sau đó một dashboard Grafana tính:

```promql
sum by(service) (
  rate(http_requests_total{
    cluster="prod-east",
    service="checkout"
  }[5m])
)
```

Dashboard hiển thị một đường requests/giây nhưng Prometheus query node tiêu thụ hàng GB memory và băng thông lớn khi xem 30–90 ngày. Vì sao không chỉ gửi cả `sum(rate(...))` đến backend, nhận vài trăm điểm đã tính sẵn?

**Điểm cốt lõi:** giao thức Prometheus **Remote Read** đọc những *raw time series samples/chunks* đáp ứng **label matchers và time bounds**. Query engine của Prometheus đang phục vụ truy vấn thực hiện `rate`, `sum`, `histogram_quantile` và phần còn lại của PromQL. Remote Read **không phải** API chuyển nguyên biểu thức PromQL cho backend tính rồi gửi kết quả.

Chủ đề này thuộc chương **Lưu trữ từ xa**, đúng đề bài **“remote_read lấy dữ liệu mẫu và khác biệt với chuyển cả biểu thức PromQL đi xử lý”**, trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Mạch kiến thức liên quan đến scrape, service discovery, target/metric relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana và xử lý cardinality/hiệu năng.

### Mục tiêu

Sau bài, người học có thể:

- Phân biệt remote-read protocol, Prometheus HTTP Query API, remote write và query frontend.
- Giải thích tại sao remote read trả raw series/chunks thay vì kết quả PromQL đã aggregate.
- Mô tả `ReadRequest`, `Query`, label matchers, time bounds, `ReadHints`, `SAMPLES` và `STREAMED_XOR_CHUNKS`.
- Cấu hình `remote_read.url`, `read_recent`, `required_matchers`, `filter_external_labels`, `remote_timeout` và xác thực.
- Xác định external labels ở phía remote-read client và server, tránh query trả rỗng do mismatch.
- Lượng hóa tradeoff network/CPU/RAM khi phải fetch hàng triệu samples cho một kết quả nhỏ.
- Chạy lab hai Prometheus riêng để kiểm tra dữ liệu raw được đọc qua `/api/v1/read`.
- So sánh với việc gửi nguyên PromQL qua `/api/v1/query` hoặc `/api/v1/query_range` đến backend.
- Phân tích read_recent, overlap dữ liệu, staleness, HA replicas, retention, timeout và performance.
- Chọn kiến trúc remote raw fetch hay backend-side query evaluation theo nhu cầu, với checklist và runbook.

## 2. Hai sơ đồ làm rõ nơi PromQL chạy

### 2.1. Khi Grafana gọi Prometheus có remote_read

```mermaid
flowchart LR
    G["Grafana / API client"] -->|"Toàn PromQL expression"| A["Prometheus A<br/>/api/v1/query(_range)"]
    A --> E["PromQL engine trên A"]
    E --> S["Storage selector<br/>label matchers + time"]
    S --> L["Local TSDB trên A"]
    S --> RC["Remote Read client A"]
    RC -->|"Protobuf ReadRequest"| B["Remote server B<br/>/api/v1/read"]
    B -->|"Raw series/chunks"| RC
    RC --> E
    L --> E
    E -->|"Final evaluated result"| G
```

Grafana gửi **cả biểu thức** tới Prometheus A. Nhưng Prometheus A **chỉ gửi yêu cầu lấy series thô** cho remote server B. Các bước `rate`, `sum by`, `histogram_quantile`, arithmetic và vector matching thực thi trong query engine của **A**.

### 2.2. Khi Grafana gọi query API của backend trực tiếp

```mermaid
flowchart LR
    G["Grafana / client"] -->|"Toàn biểu thức PromQL<br/>/api/v1/query_range"| Q["Remote backend query API"]
    Q --> QE["Query engine / frontend"]
    QE --> S["Backend storage/shards"]
    S --> QE
    QE -->|"Kết quả đã tính toán"| G
```

Ở mô hình này, backend **nếu có PromQL query engine tương thích** xử lý biểu thức rồi trả kết quả. Nó có thể phân tán, cache, split và downsample theo kiến trúc riêng. Đây là **đánh giá biểu thức từ xa** (remote expression evaluation), không phải Prometheus remote-read protocol thuần túy.

### 2.3. Bảng so sánh

| Đặc điểm | `remote_read` | Gửi PromQL đến query API backend |
| --- | --- | --- |
| Request gửi đi | Label matchers, start/end timestamps, hints tùy chọn | Toàn PromQL expression + instant time hoặc start/end/step |
| Endpoint thường gặp | `POST /api/v1/read` | `GET/POST /api/v1/query` hoặc `/api/v1/query_range` |
| Format trên wire | Protobuf, Snappy; response dạng samples hoặc streamed chunks | HTTP Query API JSON và các định dạng backend hỗ trợ |
| Nơi tính `sum(rate(...))` | Prometheus **phía truy vấn** | **Backend** nhận query |
| Network payload | Raw series/samples/chunks đáp ứng selector | Thường kết quả đã tính, có thể nhỏ hơn nhiều |
| Khả năng phân tán PromQL | Không phải bản chất của remote read | Có thể có nếu query backend được thiết kế hỗ trợ |
| Local TSDB integration | Có thể kết hợp với remote storage layer | Phụ thuộc backend/query frontend, không mặc định |
| Rủi ro chính | Transfer volume, memory, local CPU, overlap | Compatibility, query backend limits, tenant, backend compute |
| Mức ổn định protocol | Remote Read được Prometheus ghi là **chưa ổn định** | HTTP API Prometheus/query backend có hợp đồng riêng |

Không phải mọi backend có `/api/v1/read` đều có `/api/v1/query_range`, và ngược lại. Phải kiểm tra tài liệu của từng sản phẩm.

## 3. Các tầng xử lý cụ thể của sum(rate(counter[5m]))

Với biểu thức:

```promql
sum by(service) (
  rate(http_requests_total{
    service="checkout",
    cluster="prod-east"
  }[5m])
)
```

Prometheus A thực hiện theo ý nghĩa:

1. Parse PromQL thành expression tree và chọn các series cần lấy.
2. Tìm selectors `__name__="http_requests_total"`, `service="checkout"`, `cluster="prod-east"`.
3. Xác định time bounds cần đủ samples cho `rate(...[5m])`, gồm phần trước evaluation timestamp.
4. Đọc dữ liệu từ local TSDB và remote-read sources phù hợp.
5. Remote B nhận label selectors/time bounds, trả raw counter samples/chunks.
6. A giải mã samples và tính `rate` **riêng từng series** để xử lý counter resets.
7. A thực hiện `sum by(service)`, gộp các instance/status/route theo grouping.
8. A trả kết quả cuối cho Grafana bằng query API JSON.

### 3.1. Remote Read không mang một trường “promql”

Một remote `ReadRequest` chuẩn không chứa:

```text
promql = "sum by(service) (rate(http_requests_total[5m]))"
```

nó chứa selector matchers/time bounds. Vì vậy backend không được yêu cầu tính `rate` hay `sum` và trả một scalar/vector đã tổng hợp trong giao thức này.

### 3.2. Hints không phải hợp đồng pushdown full expression

Giao thức có `ReadHints` như `func`, `step_ms`, `range_ms`, `grouping`. Backend có thể tận dụng để tối ưu storage retrieval theo implementation.

Nhưng `hints.func="rate"` không bảo đảm backend sẽ tự tính `rate`, và `hints.grouping=["service"]` không biến request thành PromQL `sum by(service)`. **ReadHints không thay thế toàn expression tree**. Hành vi của backend có thể chuyên biệt, nhưng semantics Remote Read tiêu chuẩn vẫn là trả samples/chunks.

### 3.3. Query range còn lấy nhiều hơn output

`rate(metric[5m])` ở một điểm cần nhiều samples trong cửa sổ 5 phút. Với một `query_range` 24 giờ, phép đánh giá lặp tại nhiều bước, raw storage fetch phải bao phủ các cửa sổ và tính cả thời điểm trước start. Độ rộng panel Grafana hoặc số điểm vẽ **không trực tiếp giới hạn số raw samples phải đọc**.

## 4. Cấu trúc giao thức Remote Read

Prometheus định nghĩa Protobuf message `ReadRequest` trong `remote.proto`. Bản rút gọn để học:

```proto
message ReadRequest {
  repeated Query queries = 1;
  repeated ResponseType accepted_response_types = 2;
}
message Query {
  int64 start_timestamp_ms = 1;
  int64 end_timestamp_ms = 2;
  repeated LabelMatcher matchers = 3;
  ReadHints hints = 4;
}
```

**Đây là mô tả schema, không phải JSON request**. Endpoint `/api/v1/read` đòi payload Protobuf theo protocol và Snappy compression; không thể thử bằng cách gửi chuỗi JSON với `curl -d` thông thường.

| Trường | Ý nghĩa |
| --- | --- |
| `queries` | Một hoặc nhiều điều kiện lấy dữ liệu |
| `start_timestamp_ms` | Bắt đầu khoảng dữ liệu, Unix **milliseconds** |
| `end_timestamp_ms` | Kết thúc khoảng dữ liệu, Unix **milliseconds** |
| `matchers` | Label equality/inequality/regex/negative regex |
| `hints` | Gợi ý truy vấn, backend có thể sử dụng |
| `accepted_response_types` | Loại payload response client chấp nhận, thứ tự ưu tiên |

### 4.1. Mô phỏng logic của request

```json
{
  "queries": [
    {
      "start_timestamp_ms": 1796520000000,
      "end_timestamp_ms": 1796523600000,
      "matchers": [
        {"name": "__name__", "type": "EQ", "value": "http_requests_total"},
        {"name": "cluster", "type": "EQ", "value": "prod-east"},
        {"name": "service", "type": "RE", "value": "checkout|payments"}
      ]
    }
  ],
  "accepted_response_types": ["STREAMED_XOR_CHUNKS", "SAMPLES"]
}
```

Đây là **minh họa để đọc hiểu**, không phải on-wire JSON. Timestamp và labels không phải dữ liệu thật của một cụm.

### 4.2. HTTP Query API lại khác

Query API nhận những tham số như:

```http
GET /api/v1/query?query=up%7Bjob%3D%22prometheus%22%7D
```

hoặc:

```bash
curl -G -fsS 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T01:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:00:00Z' \
  --data-urlencode 'step=60s'
```

Query engine của **server được gọi** mới tính toàn biểu thức. Client nhận dữ liệu dạng `resultType` và `result` trong JSON success response.

## 5. Các loại Remote Read response

Remote Read hỗ trợ tối thiểu hai dạng được định nghĩa trong schema:

| ResponseType | Payload | Ý nghĩa |
| --- | --- | --- |
| `SAMPLES` | `ReadResponse` gồm `QueryResult`/`TimeSeries`/raw samples | Dễ tương thích nhưng response có thể lớn và dùng RAM cao |
| `STREAMED_XOR_CHUNKS` | Stream `ChunkedReadResponse` chứa compressed chunks | Giảm overhead/buffering, phù hợp đọc nhiều raw samples |

### 5.1. Response SAMPLES

Với type `SAMPLES`, server trả dữ liệu tương tự:

```text
QueryResult[0]
  TimeSeries labels:
    __name__="up", job="checkout", instance="node-a"
  samples:
    (timestamp_ms, 1)
    (timestamp_ms, 1)
    ...
```

Đây là raw samples, chưa phải kết quả `avg_over_time`, `rate` hoặc `sum`.

### 5.2. Response STREAMED_XOR_CHUNKS

Stream trả các chunk được mã hóa phục vụ tiết kiệm băng thông/bộ nhớ. Protocol hỗ trợ framing và kiểm tra CRC cho stream messages. Chunks có thể chứa float samples hoặc các histogram-compatible representations theo schema/version.

**Streaming raw chunks ≠ remote computation pushdown.** Query engine vẫn cần giải mã/duyệt chúng để đánh giá PromQL.

### 5.3. Thương lượng và compatibility

Client có thể ưu tiên `STREAMED_XOR_CHUNKS` trước `SAMPLES`. Nếu không khai báo accepted types, server tương thích cũ mặc định có thể trả `SAMPLES`. Nếu receiver không hỗ trợ bất kỳ type nào được client chấp nhận, sẽ xảy ra lỗi protocol.

Đừng suy rằng backend hỗ trợ Remote Write v2 thì tự động hỗ trợ mọi loại response Remote Read: đây là **hai giao thức riêng**.

### 5.4. Remote Read API chưa ổn định

Tài liệu chính thức Prometheus ghi rõ Remote Read **không được coi là stable API**, có thể thay đổi giữa các bản non-major. Vì vậy cần pin/test binary/backend versions, verify protocol compatibility và có kế hoạch rollback khi upgrade.

## 6. Quy mô dữ liệu thô và chi phí truy vấn

Giả sử 10.000 series, mỗi series scrape 15 giây một lần; query 24 giờ:

\[
10\,000 \times \frac{24\times 3600}{15} \approx 57\,600\,000
\]

Đây là **57,6 triệu samples thô**. Một query aggregate thành 1 series ở step 60 giây chỉ trả:

\[
\frac{24\times 3600}{60}+1=1\,441\ \text{điểm}.
\]

Đây là phép ước tính theo số samples; truy vấn thật có thể đọc thêm phần cửa sổ `rate` và thay đổi do staleness, caching, downsampling, relabeling và chunk boundaries.

### 6.1. Vì sao phản hồi chỉ vài KB nhưng máy query vẫn tốn RAM?

- Prometheus A phải nhận/duyệt nhiều raw series.
- Nén XOR/streaming giảm wire bytes nhưng không giảm số lượng datapoints phải tham gia toán tử.
- `rate` phải tính trên từng series, xử lý counter resets trước `sum`.
- `histogram_quantile` của classic histogram cần các buckets `le` riêng.
- Query có thể tạo nhiều vector trung gian trước aggregation.
- `--query.max-samples` và `--query.timeout` có thể chặn truy vấn quá lớn.

### 6.2. Chi phí không tỷ lệ với số lines trên dashboard

Một dashboard chỉ có hai panels có thể gây tải cao nếu mỗi panel quét 90 ngày của metric hàng triệu series. Ngược lại, một dashboard nhiều panels được lọc chặt theo service và recording rules có thể nhẹ hơn.

Các yếu tố ảnh hưởng:

| Yếu tố | Khi tăng, chi phí thường... |
| --- | --- |
| Số series match | Tăng CPU/RAM/bytes |
| Time range | Tăng raw samples |
| Scrape frequency | Tăng samples trong mỗi khoảng |
| Số query_range steps | Tăng evaluation work |
| Histogram buckets/series | Tăng cardinality |
| Multiple remote_read endpoints | Có thể tăng fan-out và data duplication |
| Mức độ nén/chunk reuse | Có thể giảm transmission nhưng không xóa compute |
| Concurrent dashboard viewers | Tăng áp lực query engine và remote backend |

Không nên hứa remote read luôn chậm hoặc luôn tiêu thụ một con số RAM cố định. Đo theo workload thật và lựa chọn kiến trúc phù hợp.

## 7. Hai cách để xem dữ liệu dài hạn từ Grafana

### 7.1. Cách A: Grafana → Prometheus → remote_read

```text
Grafana --full PromQL--> Prometheus query engine
                          ├── local TSDB
                          └── remote_read --raw samples--> remote storage
                          └── evaluate PromQL tại đây
```

Ưu điểm: ít phải đổi Grafana datasource; query có thể kết hợp dữ liệu local/remote theo storage layer. Nhược điểm: query node Prometheus chịu tải raw samples và compute.

### 7.2. Cách B: Grafana → remote backend query API

```text
Grafana --full PromQL--> remote query frontend/backend
                           ├── tìm blocks/shards
                           ├── evaluate PromQL
                           └── trả final vector/matrix
```

Ưu điểm khi backend đủ khả năng: tính toán gần dữ liệu, hỗ trợ caching, splitting, sharding, dedup, downsampling theo sản phẩm. Nhược điểm: cần đúng datasource/tenant/role và semantics PromQL tương thích, có thể đổi cách đọc data local/remote.

### 7.3. Không nhầm các URL

| URL | Dùng cho | Không dùng cho |
| --- | --- | --- |
| `/api/v1/read` | Protobuf Remote Read raw series | Grafana Prometheus datasource HTTP query mặc định |
| `/api/v1/write` | Remote Write ingest receiver | `remote_read.url` |
| `/api/v1/query` | Instant PromQL expression | Remote Read transport |
| `/api/v1/query_range` | Range PromQL expression | Remote Read transport |
| `/metrics` | Exposition format của exporter | Remote query/write API |

Một backend có thể công bố URL khác path mặc định, hoặc có riêng ingest/query gateways. **Lấy endpoint chính thức của provider, không đoán bằng hostname.**

## 8. Cấu hình remote_read tối thiểu

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-east

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

remote_read:
  - name: archive-read
    url: "https://remote-storage.example.net/api/v1/read"
    remote_timeout: 30s
    read_recent: false
    filter_external_labels: true
```

Domain `example.net` là placeholder, không phải endpoint khả dụng. Đường `/api/v1/read` chỉ đúng khi backend thực sự triển khai Remote Read protocol tại đó.

### 8.1. Những trường quan trọng

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `url` | Remote Read endpoint |
| `name` | Định danh source trong logs/metrics, nên duy nhất |
| `remote_timeout` | Giới hạn thời gian request; default trong docs là `1m` |
| `read_recent` | Có query remote khi local storage được coi là đã có đủ recent data? default `false` |
| `filter_external_labels` | Có dùng external labels làm selectors cho remote? default `true` |
| `required_matchers` | Equality matchers phải có trong selector để truy vấn remote |
| `headers` | Custom HTTP headers theo contract; không override những headers bị Prometheus quản lý |
| `basic_auth`/`authorization`/`oauth2`/`tls_config` | Bảo mật kết nối tùy auth policy |

### 8.2. Chạy promtool trên version đích

```bash
promtool check config ./prometheus.yml
```

Check config xác minh nhiều lỗi schema/PromQL, nhưng không chứng minh receiver hỗ trợ Remote Read, TLS/credentials hợp lệ hay data tồn tại. Đừng chỉnh production endpoint khi chưa có quyền và backup config/reload plan.

### 8.3. Không cần bật Remote Write Receiver

`remote_read` là **client** đọc. `--web.enable-remote-write-receiver` dành cho **nhận remote write** ở `/api/v1/write`, không phải điều kiện bắt buộc để Prometheus dùng `remote_read`. Endpoint `/api/v1/read` của Prometheus phục vụ remote-read client là chức năng khác.

## 9. read_recent: tránh đọc trùng dữ liệu mới

Theo cấu hình chính thức:

`read_recent` quyết định có gọi remote đọc những khoảng thời gian mà **local storage được xem là đã có đủ dữ liệu** hay không.

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    read_recent: false
```

Với mặc định `false`, mục tiêu thường là dùng local cho khoảng recent và remote cho lịch sử nằm ngoài vùng local coverage. Đây **không phải tham số gán cứng X ngày** hoặc tự chỉnh remote retention.

### 9.1. Khi bật true

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    read_recent: true
```

Khi đó truy vấn recent cũng có thể liên hệ remote-read source, kể cả khi local được xem là đầy đủ. Điều này có thể tăng băng thông/latency và tạo vùng overlap dữ liệu. Remote backend có thể ingest trễ vài phút nên chưa có sample mới nhất.

**Không bật `read_recent=true` chỉ vì “muốn chắc chắn không mất dữ liệu”.** Nó không tự sửa network lag, data gap, label mismatch hay duplicates.

### 9.2. Ví dụ retention

Local retention 15 ngày; remote storage có 90 ngày. Query data từ 45 ngày trước cần remote nếu local đã xóa. Nhưng query historical 45 ngày có thể fetch nhiều raw samples về query node, gây tải. Nếu backend có query engine, cân nhắc gửi expression trực tiếp.

## 10. required_matchers: giới hạn remote sources theo selector

`required_matchers` là tập equality matchers phải hiện diện trong selector mới sử dụng một remote-read endpoint.

```yaml
remote_read:
  - name: archive-prod-east
    url: "https://remote-storage.example.net/api/v1/read"
    required_matchers:
      cluster: prod-east
      environment: production
```

Một selector đủ điều kiện:

```promql
http_requests_total{
  cluster="prod-east",
  environment="production",
  service="checkout"
}
```

Một selector quá rộng:

```promql
http_requests_total{service="checkout"}
```

có thể không kích hoạt remote read đó, nhưng vẫn lấy local series, nên người dùng tưởng remote hoạt động do biểu đồ vẫn có dữ liệu.

### 10.1. Equality khác regex

Matcher `cluster=~"prod-.*"` không tương đương equality matcher `cluster="prod-east"` trong yêu cầu này. Nếu cần nhiều clusters, thiết kế routes/query sources phù hợp; đừng thay required matcher bằng regex không được hỗ trợ trong config map.

### 10.2. required_matchers không phải biện pháp phân quyền

Nó chỉ kiểm soát **client side selection**, không thay authorization ở remote endpoint. Người dùng có quyền direct network access đến remote storage có thể gọi endpoint theo những policy khác. Phân quyền tenant phải ở gateway/backend.

## 11. filter_external_labels và hai chiều external labels

Prometheus `global.external_labels` giúp phân biệt nguồn Prometheus trong các giao tiếp bên ngoài. Nó không tự ghi thêm nhãn vào mọi series local TSDB.

Ví dụ query-side:

```yaml
global:
  external_labels:
    cluster: prod-east
    replica: query-a

remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    filter_external_labels: true
```

Tài liệu Remote Read API mô tả hai cơ chế:

- Khi **phục vụ remote read** qua `/api/v1/read`, Prometheus thêm own external labels vào series trả về và xử lý incoming equality matchers khớp external labels bằng cách rewrite chúng để local TSDB có thể tìm các series vốn không chứa nhãn đó.
- Khi **sử dụng remote read**, querying Prometheus có thể gửi own external labels làm equality matchers và loại chúng khỏi response khi tích hợp vào local query view.

### 11.1. Dữ liệu trống do mismatch

Giả sử remote có:

```text
up{job="api",cluster="prod-west",replica="b"} 1
```

nhưng querying Prometheus gắn `cluster="prod-east"` trong `external_labels`. Với `filter_external_labels: true`, client có thể gửi thêm equality matcher `cluster="prod-east"`, khiến backend không trả series dù dữ liệu `prod-west` tồn tại.

### 11.2. filter_external_labels=false

```yaml
remote_read:
  - url: "https://remote-storage.example.net/api/v1/read"
    filter_external_labels: false
```

Hữu ích khi querying Prometheus cần đọc các clusters khác external labels của nó, nhưng phải hiểu series labels/merge/overlap và đảm bảo backend enforce tenant access. Không dùng tùy chọn này để bypass bảo mật.

### 11.3. Local vs remote labels

Một truy vấn local:

```promql
up{cluster="prod-east"}
```

có thể rỗng nếu `cluster` chỉ nằm trong external labels. Khi phục vụ remote read, series có thể được thêm nhãn theo quy tắc riêng. **Đừng kết luận local TSDB đã chứa label chỉ vì remote reader nhìn thấy nó.**

### 11.4. HA replicas và trùng series

Hai Prometheus cùng scrape targets, external labels `replica=a/b` giúp phân biệt sources; query layer cần biết quy tắc dedup nếu muốn không đếm kép. Remote Read không tự là cơ chế HA dedup. Nếu vô tình bỏ replica/cluster labels trước khi remote write hoặc remote read, có thể xảy ra collisions/duplicate series.

## 12. Ba mức “remote” khác nhau

| Mức | Ví dụ | Chuyển gì? |
| --- | --- | --- |
| Raw fetch | Prometheus `remote_read` | Label matchers + time → raw samples/chunks |
| Storage hints | `ReadHints` từ client | Gợi ý để backend tối ưu, không buộc thực thi toàn PromQL |
| Full expression evaluation | Grafana gọi remote `/api/v1/query_range` | Full PromQL → backend đánh giá kết quả |
| Distributed query execution | Query frontend/queriers của backend | AST/query được split/shard/aggregate theo implementation |

Không suy rằng backend chạy nhiều nodes thì remote-read tự được parallelize thành distributed PromQL. Một phép kiểm tra trực quan: xem đường API có nhận **full expression** hay chỉ **selectors/time bounds**.

## 13. Bảo mật remote_read: TLS, auth và dữ liệu nhạy cảm

Remote Read có thể trả **raw metrics** với địa chỉ IP nội bộ, labels hạ tầng, thông tin service/tenant và số liệu hoạt động. Kết nối phải có chính sách bảo mật tương đương một API đọc dữ liệu telemetry có thể nhạy cảm.

### 13.1. Basic Auth qua file

```yaml
remote_read:
  - name: archive-basic
    url: "https://metrics-read.example.net/api/v1/read"
    basic_auth:
      username: "prometheus-reader"
      password_file: "/etc/prometheus/secrets/remote-read-password"
```

File password nằm **trên filesystem của tiến trình Prometheus**, không phải máy Grafana hay laptop của operator. Tránh khai báo `password: "plaintext"` trong Git.

### 13.2. Bearer token qua authorization

```yaml
remote_read:
  - name: archive-bearer
    url: "https://metrics-read.example.net/api/v1/read"
    authorization:
      type: Bearer
      credentials_file: "/etc/prometheus/secrets/remote-read-token"
```

Token cần quyền **read đúng tenant/scope**, không cần write hoặc admin. Không gắn token vào URL/query string và không in secret trong logs.

### 13.3. TLS với CA nội bộ

```yaml
remote_read:
  - name: archive-mtls
    url: "https://metrics-read.internal.example.net/api/v1/read"
    tls_config:
      ca_file: "/etc/prometheus/pki/remote-ca.pem"
      server_name: "metrics-read.internal.example.net"
      cert_file: "/etc/prometheus/pki/client.crt"
      key_file: "/etc/prometheus/pki/client.key"
```

Đây là ví dụ **mTLS**, chỉ hoạt động khi gateway/server trust client certificate và kiểm tra quyền. Nếu chỉ cần TLS server authentication, bỏ `cert_file` và `key_file`. Không dùng `insecure_skip_verify: true` làm cách sửa lâu dài khi CA/SAN sai.

### 13.4. OAuth2 khi backend hỗ trợ

```yaml
remote_read:
  - name: archive-oauth2
    url: "https://metrics-read.example.net/api/v1/read"
    oauth2:
      client_id: "prometheus-query-prod"
      client_secret_file: "/etc/prometheus/secrets/oauth-client-secret"
      token_url: "https://auth.example.net/oauth2/token"
      scopes: ["metrics.read"]
```

`metrics.read` chỉ là **scope minh họa**; scope/audience thật do identity provider yêu cầu. `basic_auth`, `authorization` và `oauth2` thường loại trừ nhau trong cùng cấu hình HTTP client; không khai báo chồng để thử vận may.

### 13.5. Tenant headers và identity phải đi cùng nhau

Một backend multi-tenant có thể dùng header do provider định nghĩa, chẳng hạn:

```yaml
remote_read:
  - name: example-multitenant
    url: "https://metrics-read.example.net/api/v1/read"
    authorization:
      credentials_file: "/etc/prometheus/secrets/remote-read-token"
    headers:
      X-Scope-OrgID: "payments"
```

`X-Scope-OrgID` không phải yêu cầu của mọi remote-read protocol. Nếu backend dùng header này, gateway phải ràng buộc tenant với identity đã xác thực; **không** tin một client tự đặt header là đủ authorization.

### 13.6. Thực hành bảo mật

- HTTPS, hostname verification và CA hợp lệ.
- Chỉ mở ingress/egress tới remote-read gateway theo network policy.
- Least-privilege **read-only** credential, hết hạn/rotation/audit.
- Kubernetes Secret/secret store mount thay vì ConfigMap/Git.
- Không leak response raw labels trong tickets, screenshots hoặc debug logs công khai.
- Rate limiting/query budgets trên backend tránh một user đọc toàn bộ tenant.
- Nếu cần query nhiều tenants, dùng một query layer có authorization rõ, không tự tắt label filters để vượt ranh giới truy cập.

## 14. Local và remote sources: overlap, stale data và HA

Một Prometheus cấu hình `remote_read` có thể nhìn thấy local TSDB và một hoặc nhiều remote sources. Nhưng đây không phải phép nối “cứ có hai bản là tăng độ chính xác”:

- Local và remote có thể chứa **cùng series và timestamp**.
- Remote Write ingest có thể bị trễ so với local.
- Remote backend có retention/downsampling khác.
- Hai Prometheus replicas có external labels khác nhau.
- Một nguồn có missing data/recording rules đã đổi tên.
- Các nguồn có cùng labelsets nhưng duplicate/out-of-order samples.

### 14.1. Overlap không phải cách sửa data gap

Giả sử source Prometheus ghi local ngay lập tức, remote backend nhận trễ 60 giây. Bật `read_recent=true` có thể làm query recent truy cập cả hai; nó **không** tăng freshness và có thể làm tình huống phức tạp hơn.

Khi query trả rỗng hoặc lặp series, kiểm tra:

1. Time range có thực sự nằm trong retention local/remote không?
2. `read_recent` đang true/false?
3. `filter_external_labels` có làm sai matchers?
4. Remote backend có ingest delay không?
5. Có nguồn khác gửi cùng labelsets không?
6. Query/frontend HA dedup ở đâu, theo `replica` hay theo cơ chế backend?

### 14.2. Staleness và lookback

Prometheus query engine sử dụng semantics staleness/lookback để xác định series còn hiện diện tại một evaluation timestamp. Khi remote trả raw samples lịch sử, engine vẫn phải áp dụng semantics query phù hợp.

Một instant query ở `time=now` có thể không thấy data của ngày hôm qua, dù remote read đã lấy được lịch sử khi query ở timestamp đó. Query range phải có mốc `start/end` thực tế chứa dữ liệu.

### 14.3. Multi-replica raw series không tự được HA dedup

Ví dụ remote có hai series:

```text
http_requests_total{service="checkout",cluster="prod",replica="a"}
http_requests_total{service="checkout",cluster="prod",replica="b"}
```

Nếu query:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

có thể đếm đôi lượng traffic. Không sửa bằng cách chia 2 mù quáng vì một replica có thể thiếu data. Cần HA dedup được cấu hình ở backend/query layer hoặc một kế hoạch query chọn nguồn phù hợp.

### 14.4. External labels chỉ bổ sung khi thiếu, không overwrite

Nếu series vốn có `cluster="staging"`, `global.external_labels.cluster="production"` không ghi đè thành production. Khi remote read gửi equality matchers, giá trị thực của series quyết định có match không. Kiểm tra labels từ ingest/relabel trước khi sửa query filters.

## 15. ReadHints, native histograms và query features nâng cao

### 15.1. ReadHints thường xuất hiện để làm gì?

Trong schema Protobuf, `ReadHints` có thể bao gồm:

```proto
message ReadHints {
  int64 step_ms = 1;
  string func = 2;
  int64 start_ms = 3;
  int64 end_ms = 4;
  repeated string grouping = 5;
  bool by = 6;
  int64 range_ms = 7;
}
```

Một remote backend có thể dùng những gợi ý này để chọn blocks, chunks hoặc tối ưu đường đọc. Không nên xem chúng như AST PromQL đầy đủ hoặc cam kết remote tính xong một phép aggregate nào đó.

### 15.2. Native histogram cần protocol support

Nếu metrics là **native histogram** thay vì float samples hoặc classic histogram buckets, cần xác minh remote-read server/client và response formats có thể trao đổi đúng chunk type. Một số clients cũ chỉ hiểu float/XOR samples hoặc xử lý histograms khác phiên bản mới.

Không suy rằng hỗ trợ **Remote Write 2.0** tự động đồng nghĩa mọi dạng **Remote Read** histograms đều tương thích. Test actual PromQL query và histogram results qua remote.

### 15.3. Exemplars/metadata không nhất thiết qua con đường raw read như PromQL samples

Remote write có extensions cho exemplars/metadata. Remote Read Protobuf và PromQL storage path chủ yếu phục vụ samples/chunks. Đừng mặc định query qua `remote_read` cũng sẽ lấy trọn metadata/exemplars như Grafana trace linking ở mọi backend. Kiểm tra endpoint riêng/khả năng tích hợp của hệ thống.

### 15.4. PromQL semantics ở querying engine

Một remote backend có thể lưu dữ liệu chính xác nhưng querying Prometheus ở version khác sẽ có semantics/feature flags riêng cho subqueries, native histogram arithmetic hoặc functions mới. Ngược lại, query trực tiếp backend sẽ dùng PromQL implementation của backend đó. Khi kiểm chứng, ghi rõ versions, query string và timestamps.

## 16. Lab hai Prometheus cô lập: nguồn có data, client chỉ remote_read

Bài lab này giúp chứng minh: **Prometheus B không scrape gì nhưng có thể query dữ liệu của Prometheus A qua Remote Read, và PromQL vẫn chạy ở B**.

Đây là các lệnh cho người học trên Linux/WSL/macOS với binary Prometheus phù hợp, không phải lệnh Worker đang chạy trong repository. Chỉ dùng paths mới và ports chỉ bind loopback.

### 16.1. Sơ đồ lab

```mermaid
flowchart LR
  SRC["Prometheus nguồn A<br/>127.0.0.1:19090"] -->|"self-scrape"| TS["TSDB A"]
  CLIENT["Prometheus B<br/>127.0.0.1:19091<br/>scrape_configs: []"] -->|"POST /api/v1/read"| SRC
  SRC -->|"raw samples/chunks"| CLIENT
  CURL["curl /api/v1/query"] -->|"PromQL expression"| CLIENT
  CLIENT -->|"vector/matrix JSON"| CURL
```

Nơi dữ liệu nằm:

- A scrape chính nó mỗi 15 giây, có raw metric `up{job="remote-source-self"}`.
- B không scrape target nào, TSDB local không có series này.
- Khi B nhận PromQL query và remote-read A, dữ liệu từ A xuất hiện trong query result của B.

### 16.2. Chuẩn bị thư mục mới

```bash
LAB="/tmp/prometheus-remote-read-lab"

test ! -e "$LAB" || {
  echo "Lab folder already exists; choose a new path" >&2
  exit 1
}

mkdir -p "$LAB/source-data" "$LAB/client-data"
```

**Không** chạy lệnh xóa đệ quy trên thư mục TSDB đang sử dụng. Nếu lab path tồn tại, chọn path khác thay vì xóa dữ liệu tùy tiện.

### 16.3. Cấu hình Prometheus A (source)

Tạo `$LAB/source.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: remote-source-self
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

Không bật `external_labels` ở bước đầu để giảm nhầm lẫn label matching; sẽ có thí nghiệm external labels riêng.

### 16.4. Chạy nguồn A

```bash
promtool check config "$LAB/source.yml"

prometheus \
  --config.file="$LAB/source.yml" \
  --storage.tsdb.path="$LAB/source-data" \
  --web.listen-address=127.0.0.1:19090
```

Chạy ở terminal A. Cổng 19090 là ví dụ; nếu bận, phải chọn port khác và cập nhật cả target/URL.

### 16.5. Kiểm tra source có raw samples

Ở terminal thứ hai:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}'
```

Chờ một vài lần scrape; query phải trả sample `1` nếu source scrape chính nó thành công.

### 16.6. Cấu hình Prometheus B (query client)

Tạo `$LAB/client.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs: []

remote_read:
  - name: loopback-source
    url: "http://127.0.0.1:19090/api/v1/read"
    remote_timeout: 15s
    read_recent: true
    filter_external_labels: false
```

**Giải thích hai lựa chọn cho lab:**

- `read_recent:true` giúp B hỏi A cho time range recent trong khi TSDB local B không có raw source series.
- `filter_external_labels:false` giữ lab đơn giản, không tự thêm matcher external label của B vào request.

HTTP không có TLS ở đây **chỉ vì localhost lab**. Không copy cấu hình plaintext này sang remote server production.

### 16.7. Chạy client B

```bash
promtool check config "$LAB/client.yml"

prometheus \
  --config.file="$LAB/client.yml" \
  --storage.tsdb.path="$LAB/client-data" \
  --web.listen-address=127.0.0.1:19091
```

**Không** dùng cùng TSDB path với A. Mỗi instance phải có data directory và lock riêng.

### 16.8. Query raw sample thông qua B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}'
```

Kỳ vọng B trả `up` cho job `remote-source-self` **dù B không scrape gì**. Đây là bằng chứng B lấy dữ liệu từ A qua `remote_read`.

Nếu response rỗng:

- Kiểm tra A còn hoạt động và đã có `up`.
- Kiểm tra client B đã nạp config đúng.
- Kiểm tra URL/port/network namespace.
- Đặt query time ở thời điểm source có data.
- Kiểm tra remote-read logs/metrics và HTTP errors.

### 16.9. Tính biểu thức PromQL tại B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])'
```

B cần fetch raw `up` samples trong phút gần nhất từ A rồi tự tính `avg_over_time`. Với self scrape khỏe, kết quả thường gần 1.

Có thể thử:

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=sum by(job) (avg_over_time(up{job="remote-source-self"}[1m]))'
```

**Điểm học:** A không được gửi nguyên biểu thức `sum(avg_over_time(...))` để tính; A chỉ phục vụ raw series qua remote-read endpoint.

### 16.10. Query range trên B

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query_range' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:10:00Z' \
  --data-urlencode 'step=30s'
```

Timestamp chỉ là **minh họa**. Phải đổi sang khoảng thực tế A đang có samples; nếu chạy lab vào ngày/giờ khác, response rỗng là đúng.

### 16.11. So sánh với direct query API trên A

```bash
curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=avg_over_time(up{job="remote-source-self"}[1m])'
```

Khi gọi A trực tiếp, **A** đánh giá expression bằng TSDB local. Khi gọi B, **B** đánh giá expression bằng raw samples lấy từ A qua Remote Read. Hai kết quả có thể giống nhau nhưng đường compute khác nhau.

Một cách kiểm tra bổ sung là quan sát HTTP requests `/api/v1/read` ở A và remote-read client metrics trên B trong `/metrics`; đừng suy từ một phép so output bằng nhau rằng compute chạy ở cùng chỗ.

### 16.12. Dừng lab

Dừng hai tiến trình qua terminal tương ứng trước khi thao tác vào data directories. Không xóa source/backup production và không expose `/api/v1/read` không xác thực ra bên ngoài.

## 17. Lab mở rộng: tác động của external labels

### 17.1. Gắn external_labels cho A

Trên bản config A của lab, thêm:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: lab-east
```

Sau khi validate/reload theo quy trình lab, A có thể trả external label `cluster="lab-east"` khi phục vụ Remote Read, mặc dù raw TSDB local của A chưa có label cluster.

### 17.2. So nhãn qua hai query endpoints

Trên A (local HTTP query):

```promql
up{job="remote-source-self",cluster="lab-east"}
```

có thể rỗng vì cluster chỉ là external label, không thuộc raw local series.

Trên B (Remote Read từ A, filter false):

```promql
up{job="remote-source-self",cluster="lab-east"}
```

có thể trả data, do A bổ sung external labels khi phục vụ `/api/v1/read`.

### 17.3. Trường hợp client filter mismatch

Cho B có `external_labels.cluster=lab-west` và `filter_external_labels=true`, trong khi A trả `cluster=lab-east`. Client có thể thêm equality matcher `cluster=lab-west` và không có series match. Đây là lý do phải quản lý external labels giữa sender/reader và backend một cách có chủ đích.

### 17.4. Tránh quy nạp quá mức từ lab

Nếu target tự nó đã có `cluster`, external labels không ghi đè. Nếu remote storage không phải Prometheus mà là một backend khác, cách map external labels và query may vary. Test trên version/backend thật trước production.

## 18. Lab mở rộng: required_matchers và read_recent

### 18.1. Thử required_matchers

Trên B, khi A đã có nhãn `cluster` trong Remote Read response, cấu hình:

```yaml
remote_read:
  - name: loopback-source
    url: "http://127.0.0.1:19090/api/v1/read"
    read_recent: true
    filter_external_labels: false
    required_matchers:
      cluster: lab-east
```

Hai truy vấn:

```promql
up{job="remote-source-self"}
```

```promql
up{job="remote-source-self",cluster="lab-east"}
```

Thông thường chỉ selector có equality matcher bắt buộc được chuyển đến remote source; source local B không scrape nên query đầu có thể rỗng. Nếu backend/Prometheus version có quy tắc đặc biệt khi external labels được bổ sung, kiểm tra raw labels, logs và request metrics trước khi kết luận.

### 18.2. Thử read_recent

Trong lab client B không có local data, `read_recent:true` dùng để chắc chắn gọi remote ngay ở recent timestamps. Khi chuyển thành `false`, Prometheus có thể bỏ remote fetch ở một số khoảng được local coi là đầy đủ. Đừng biến kết quả một phiên bản thành bảo đảm universal; kiểm tra time ranges và query logs.

### 18.3. Không tạo nhiều lab configs không kiểm soát

Đổi từng tùy chọn một, kiểm tra `promtool check config` rồi reload/restart server B **theo cách được cấp phép**. Ghi lại mỗi tình huống trước/sau, không thay đồng thời external labels, required_matchers và read_recent rồi khó xác định nguyên nhân.

## 19. So sánh hiệu năng thực tế: một plan thử nghiệm

Mục tiêu không phải benchmark lab localhost mà để thiết lập phương pháp:

| Kiểm tra | Remote Read path | Direct backend query API |
| --- | --- | --- |
| Query expression | Giữ nguyên | Giữ nguyên |
| Evaluation time range | Cùng timestamps | Cùng timestamps |
| Time step | Cùng step | Cùng step |
| Data scope | Cùng labels, tenant, retention | Cùng labels, tenant, retention |
| Query compute | Prometheus B | Backend query server |
| Traffic network đo | Giữa B và remote-read server | Giữa Grafana và backend |
| Memory/CPU đo | B + remote read backend | Remote query backend/query frontend |
| Đối chiếu output | Kết quả PromQL của B | Kết quả PromQL từ backend |
| Tính năng khác nhau | Local+remote data merge | Backend sharding, caching, downsampling nếu có |

### 19.1. Chọn workload đại diện

Thử ba nhóm truy vấn:

1. **Hẹp:** một series `up{instance="..."}` trong 1 giờ.
2. **Trung bình:** `sum by(job)(rate(http_requests_total[5m]))` của một service trong 24 giờ.
3. **Rộng:** `histogram_quantile(0.95,sum by(service,le)(rate(..._bucket[5m])))` của nhiều services trong 30 ngày.

Không chạy query rất rộng trên production trong giờ cao điểm chỉ để benchmark. Dùng staging/sampled dataset/quota query phù hợp.

### 19.2. Cách đọc số liệu

- Query API total duration, query engine sample usage.
- Memory peak/Go heap và CPU của querying Prometheus.
- Network ingress/egress giữa query node và storage.
- Số series/chunks trả về từ remote.
- Backend query/remote read request duration, errors, cache hit.
- Query concurrency, timeouts và limit violations.
- So values/timestamps để đảm bảo hai đường xử lý cùng semantics.

### 19.3. Caching không tự chứng minh pushdown

Một remote read backend có thể cache raw chunks, làm query nhanh, nhưng vẫn không tính toàn `sum(rate(...))`. Ngược lại direct query API có thể dùng query cache. Cần biết phép toán thực chạy ở đâu, thay vì chỉ nhìn duration thấp.

## 20. Theo dõi remote-read client và query engine

Khi Remote Read chậm, cần đo **cả client query Prometheus, network và remote backend**. Các Prometheus releases có thể khác tên/self-metrics, nên phải kiểm tra `/metrics` và HELP text trên binary cụ thể.

### 20.1. Metrics remote-read client

Một số metric families được Prometheus remote read client định nghĩa gồm:

- `prometheus_remote_read_client_queries_total`: tổng số requests tới remote read, thường có labels như remote name, endpoint, response type và HTTP code.
- `prometheus_remote_read_client_queries`: số remote read queries đang diễn ra.
- `prometheus_remote_read_client_request_duration_seconds`: histogram thời gian thực hiện phần request; với response streamed, duration metric có thể phản ánh giai đoạn request ban đầu mà **không tính toàn bộ thời gian xử lý stream**, tùy version.

Cần kiểm tra labels thực: không giả định mọi binary đều có `remote_name`, `code` hoặc `response_type` giống nhau.

### 20.2. Mẫu truy vấn rate requests

```promql
sum by(code) (
  rate(prometheus_remote_read_client_queries_total[5m])
)
```

Nếu metric có nhãn `code`, kết quả phản ánh remote-read request rate theo HTTP code. Nếu metric không có nhãn đó hoặc tên khác, điều chỉnh sau khi xem raw series.

### 20.3. Số remote queries in-flight

```promql
sum(prometheus_remote_read_client_queries)
```

Một số lượng tăng kéo dài có thể gợi ý backend chậm hoặc quá nhiều concurrent queries. So cùng độ trễ query của Prometheus engine và receiver.

### 20.4. Request latency percentile

Khi histogram buckets tồn tại với tên nói trên:

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(
      prometheus_remote_read_client_request_duration_seconds_bucket[5m]
    )
  )
)
```

**Không đồng nhất p95 này với toàn bộ thời gian stream/PromQL evaluation.** Prometheus source code chú thích rằng với streamed response, histogram duration của request có thể chỉ đo phần gọi ban đầu, không bao gồm toàn bộ processing stream. Để đánh giá latency người dùng, theo dõi thời gian query API end-to-end từ Grafana/client.

### 20.5. Query engine và HTTP metrics

Các metrics thường gặp:

- `prometheus_engine_query_duration_seconds`: thời gian các giai đoạn query.
- `prometheus_engine_queries`: số queries đang thực hiện.
- `prometheus_http_requests_total`: HTTP requests theo handler/code.
- `process_resident_memory_bytes` và Go runtime metrics: memory pressure.
- Metrics network/CPU từ node/container: resource saturation.

Có version/config xuất các metrics này với labels hoặc phase khác nhau. Không dựa vào một tên duy nhất nếu metric không tồn tại.

### 20.6. Chỉ số cần có trên receiver

- Số remote-read requests và response code.
- Query/backend storage latency.
- Số series/samples/chunks được trả và bytes response.
- Cache hits/misses, block reads, object-store I/O nếu backend hỗ trợ.
- Backend CPU/RAM, concurrency và throttling.
- Tenant quotas, denied requests và query limits.

Một query có HTTP 200 mà Prometheus query engine phải tải hàng triệu samples vẫn có thể đẩy CPU/memory lên cao; **thành công không đồng nghĩa hiệu quả**.

## 21. Giới hạn PromQL để tránh làm cạn tài nguyên query node

Các flags Prometheus thường dùng để bảo vệ query path gồm:

| Giới hạn | Mục tiêu |
| --- | --- |
| `--query.timeout` | Tránh một query chạy quá lâu |
| `--query.max-samples` | Giới hạn số samples xử lý trong query engine |
| `--query.max-concurrency` | Giới hạn số queries thực hiện đồng thời |

**Không tự tăng ba giới hạn lên rất lớn** khi query chậm: điều đó có thể khiến Prometheus OOM hoặc ảnh hưởng scraping/alerting rules. Bắt đầu bằng:

1. Chọn đúng metric selector, job, cluster, service và tenant.
2. Thu hẹp time range và số bước query range.
3. Dùng recording rules/pre-aggregation nếu phù hợp.
4. Đánh giá backend direct query API cho truy vấn dài/rộng.
5. Kiểm tra remote backend index/cache/downsampling.
6. Sau khi hiểu tải thực tế mới chỉnh query concurrency/limits có kiểm soát.

### 21.1. Recording rules có thể giảm compute nhưng không tự backfill lịch sử

Nếu query RPS thường xuyên:

```yaml
groups:
  - name: example-precompute
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by(cluster, service) (
            rate(http_requests_total[5m])
          )
```

Recording rule tạo kết quả theo thời điểm rule **được đánh giá**, không tự đi ngược 90 ngày và tính lại các sample lịch sử khi vừa cấu hình `remote_read`. Muốn historical aggregated data, cần data/recording series trước đó hoặc quy trình backfill được hỗ trợ.

### 21.2. Query raw duration histogram có thể nặng hơn counter

Classic histogram có rất nhiều `_bucket{le="..."}` series. Query:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="prod-east"
    }[5m])
  )
)
```

cần các raw bucket counters trên mọi instances/routes/status phù hợp trước khi tổng hợp. Nếu đòi 90 ngày của toàn cluster, số series/chunks có thể rất lớn. Bỏ nhãn `le` trước `histogram_quantile` không phải một tối ưu hợp lệ; nó làm sai phân phối.

### 21.3. Tránh metric label cardinality động

Series chứa `request_id`, `user_id` hoặc raw URL làm remote-read trả nhiều series khó tổng hợp. Giải pháp lâu dài là chuẩn hóa instrument labels và retention, không chỉ thêm `topk`: `topk` thường giới hạn **output sau khi backend/query engine đã đọc/tính toán dữ liệu đầu vào**.

## 22. Troubleshooting: no data dù remote có samples

Một checklist thứ tự hữu ích:

1. Truy vấn cùng metric **trực tiếp tại source** ở một timestamp đã biết có data.
2. Kiểm tra đúng endpoint `remote_read.url`, không phải `/api/v1/query`.
3. Kiểm tra Prometheus đã nạp config remote_read mới và `promtool check config`.
4. Xem `read_recent` và time range; query có nằm trong khoảng local được coi đầy đủ không?
5. Xem `required_matchers` có lọc không gửi request không?
6. Xem `filter_external_labels` và các external label values có làm mismatch không?
7. Kiểm tra network/TLS/auth/tenant headers.
8. Đọc remote-read client metrics và logs về HTTP status/response type.
9. Trên remote backend, kiểm tra labels/time bounds, retention và sample type.
10. Chạy lại **cùng expression/time** qua querying Prometheus và backend query API (nếu có).

### 22.1. Vấn đề không nằm ở Remote Read nếu metric chưa từng được gửi

Nếu backend remote được nạp bằng `remote_write` từ Prometheus sender và một `write_relabel_configs` đã loại metric, remote read không thể sinh lại samples bị loại. Kiểm tra nguồn ingest contract trước khi đổi client query settings.

### 22.2. No data do timestamp

```bash
curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="remote-source-self"}' \
  --data-urlencode 'time=2026-12-06T03:05:00Z'
```

Lệnh chỉ trả series nếu tại mốc đó source có sample theo semantics lookback. Nếu lab chạy ngày khác, chọn timestamp tương ứng. Query `now` không đại diện cho data từ một snapshot năm ngoái.

### 22.3. No data do nhãn ngoài

Nếu required matchers đòi `cluster=prod-east` nhưng series chỉ có `cluster=prod-west`, client có thể không gọi remote hoặc remote không trả series. Đừng biến tình huống này thành “Prometheus TSDB hỏng” khi lỗi thực ở data scoping.

### 22.4. No data do source đổi tên metric

Metrics từ Spring Boot/Micrometer, Node Exporter, kube-state-metrics hoặc exporters khác có thể dùng tên/labels khác nhau giữa versions. Kiểm tra metric thực với HTTP query trên source và kỹ thuật instrumentation trước khi kết luận Remote Read bị lỗi.

## 23. HTTP errors và lỗi protocol

| Dấu hiệu | Giải thích khả dĩ | Bước tiếp |
| --- | --- | --- |
| HTTP **401** | Token sai/hết hạn hoặc thiếu credential | Secret file, OAuth2 token, auth gateway |
| HTTP **403** | Không đủ quyền đọc/tenant mismatch | Scope, IAM, tenant policy |
| HTTP **404** | URL trỏ sai path hoặc proxy route | Xác minh endpoint chính thức `/api/v1/read` |
| HTTP **405** | Probe dùng GET không được backend hỗ trợ | Remote Read dùng POST Protobuf |
| HTTP **400/415** | Payload Protobuf/encoding/response type không hợp | Version/compatibility, protocol logs |
| HTTP **429** | Query quota/rate limit | Giảm concurrency, quota/backoff theo backend |
| HTTP **5xx** | Backend/gateway/storage failure | Receiver logs, storage health, retry policy |
| Context deadline exceeded | Remote read timeout quá ngắn hoặc query nặng | Network latency, time range, backend CPU |
| TLS x509 unknown authority | CA chain hoặc certificate không trust | `tls_config.ca_file` đúng |
| TLS hostname mismatch | URL/SAN/SNI sai | DNS/certificate đúng, không disable verify |
| Remote read không được gọi | Required matchers/read_recent logic | Time range/query selector/config |
| Có 200 nhưng query rỗng | Labels/time/retention/backend query semantics | Raw series/time checks |
| Query OOM hoặc max samples | Raw fetch rất rộng | Giới hạn matchers/time hoặc query backend trực tiếp |
| Overlap/duplicate series | Nhiều sources cùng nhãn | External labels, HA dedup/merge plan |

### 23.1. API JSON error và Remote Read transport error khác nhau

Người dùng query Prometheus B qua `/api/v1/query_range` có thể nhận JSON:

```json
{
  "status": "error",
  "errorType": "execution",
  "error": "remote read request failed"
}
```

JSON này chỉ là **mẫu minh họa** về Query API error. Gốc lỗi có thể là remote-read HTTP/protocol/TLS; cần đọc logs B và backend. Không giả định mọi phiên bản dùng đúng `errorType`/text như ví dụ.

### 23.2. GET /api/v1/read không phải health check

Nếu gọi:

```bash
curl -fsS 'http://127.0.0.1:19090/api/v1/read'
```

và nhận lỗi, đó chưa chứng minh remote read endpoint hỏng. Giao thức này dùng **POST với Snappy-compressed Protobuf**, không phải GET JSON.

Để biết server sống, dùng `/-/ready` hoặc Query API thích hợp. Để kiểm tra Remote Read đúng protocol, dùng một Prometheus remote-read client thực hoặc công cụ Protobuf phù hợp.

### 23.3. Không tăng timeout để che unauthenticated 403

Timeout không giúp giải quyết 401/403/404/encoding mismatch. Thay vì chỉnh `remote_timeout: 10m`, hãy phân loại lỗi theo status trước.

## 24. Query results khác nhau giữa hai đường xử lý: không vội kết luận một bên sai

Khi so kết quả:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

ở (A) querying Prometheus `remote_read` và (B) backend query API, chúng có thể khác vì:

- Hai query được đánh giá tại **timestamps khác nhau** (dùng `time=...` khi so).
- Query range `step`, lookback hoặc `rate` window khác nhau.
- Một bên chỉ đọc local recent, một bên đọc remote đã bị ingestion lag.
- Local + remote overlap hoặc external labels bị thêm/xóa.
- Backend có downsampling, dedup, partial results hoặc caching theo cấu hình.
- `required_matchers` khiến querying Prometheus không đọc đủ series.
- Hai bên dùng PromQL engine/feature flags/sample types khác.
- Một bên bỏ các series do tenancy/permission.

### 24.1. Protocol đúng không đủ, semantics vẫn cần kiểm thử

Một kết quả scalar bằng nhau ở một timestamp không chứng minh mọi query đều tương đương. So cả:

- Raw series labels và sample timestamps.
- Simple instant vector `up`.
- Range vector sample count.
- Counter rate/aggregate.
- Classic/native histogram queries nếu dùng.
- Staleness/missing data, HA dedup và external label filters.

### 24.2. Dùng timestamp tuyệt đối

```bash
T='2026-12-06T03:10:00Z'
Q='sum(rate(http_requests_total{service="checkout"}[5m]))'
```

Gửi cùng `Q` và `T` cho cả hai query APIs. Không so “Last 15m” được mở ở hai thời điểm khác nhau rồi tuyên bố dữ liệu không nhất quán.

## 25. Khi nào nên chọn remote_read?

### 25.1. Phù hợp khi

- Bạn đã có Prometheus query endpoint và cần đọc một phần dữ liệu cũ từ kho remote.
- Workload có **ít series**, phạm vi hẹp, time range không quá lớn.
- Muốn phối hợp local TSDB với remote storage trong một Prometheus query engine.
- Backend chỉ có Remote Read API, chưa có PromQL query service cho client.
- Đội vận hành chấp nhận theo dõi/tối ưu query CPU/RAM/network ở Prometheus đang truy vấn.
- Bạn hiểu read_recent, external labels, matching và version compatibility.

### 25.2. Cần cân nhắc giải pháp khác khi

- Query tổng hợp 30–365 ngày trên hàng triệu series.
- Có hàng trăm viewers và nhiều dashboard query đồng thời.
- Cần HA dedup, sharding, multi-tenant controls và query caching.
- Backend đã cung cấp **Prometheus-compatible HTTP Query API** mạnh.
- Raw samples transfer từ remote về một Prometheus query node trở thành bottleneck.
- Thường xuyên gặp `query.max-samples`/timeouts/OOM.
- Muốn tách query workload nặng khỏi Prometheus đang scrape/rule evaluation quan trọng.

### 25.3. Bảng lựa chọn

| Yêu cầu | Lựa chọn khởi đầu | Kiểm chứng bắt buộc |
| --- | --- | --- |
| Đọc data cũ của một job | `remote_read` | Required matchers/time/version |
| Xem vài metrics recent từ remote | `remote_read` với read_recent phù hợp | Ingest lag/overlap |
| Dashboard 90 ngày query tổng service | Backend query API nếu có | Compute location, cost, PromQL compatibility |
| HA dedup nhiều replicas | Query layer có HA-aware dedup | Không đếm đôi, đúng replica label |
| Nguồn dữ liệu nhiều clusters/tenants | Query frontend có authorization | Tenant isolation và external label filters |
| Không có remote query API, chỉ remote-read | Prometheus query engine qua remote_read | Memory/timeout budgets |
| Chuyển local metrics sang remote storage | `remote_write` | Receiver ingest/retention; **không phải remote_read** |
| Restore local TSDB sau mất đĩa | Snapshot/backup/restore | Remote read **không phải backup local database** |

## 26. Runbook on-call: dashboard 90 ngày timeout

Một dashboard hiển thị `p95 latency` trong 90 ngày, `/api/v1/query_range` trên Prometheus B timeout sau 1 phút.

### Bước 1 — Xác định query path

Grafana datasource trỏ Prometheus B hay remote backend query frontend? Nếu trỏ B, xem B có `remote_read` nào, và server B mới là nơi evaluate PromQL.

### Bước 2 — Rút gọn query

Từ:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

thử scope hẹp hơn:

```promql
histogram_quantile(
  0.95,
  sum by(service, le) (
    rate(http_request_duration_seconds_bucket{
      cluster="prod-east",
      service="checkout"
    }[5m])
  )
)
```

Nếu query hẹp nhanh, nguyên nhân có thể là cardinality/coverage của selector rộng, không chỉ network.

### Bước 3 — Giảm time range có kiểm soát

So 1h, 24h, 7d, 30d trên cùng selector. Đo duration và memory/cpu. Một query tăng tuyến tính hay vượt ngưỡng ở 30d giúp chọn giải pháp đúng: pre-aggregation/query backend/retention, thay vì nâng timeout tùy tiện.

### Bước 4 — Kiểm tra remote-read client

Trên Prometheus B, xem request counts, duration, inflight, errors và logs. Trên backend, xem chunks returned, bytes/query, query duration và storage IO.

### Bước 5 — Kiểm tra data identity

Đừng gộp hai replicas thành cùng raw series: xác minh `cluster,replica`, external labels và backend dedup config. Một query p95 qua hai replicas không được trung bình p95 từng replica.

### Bước 6 — So direct backend query API

Nếu backend có `/api/v1/query_range`, chạy cùng PromQL/start/end/step với quyền tenant thích hợp. Xem tốc độ và query result. Nếu backend phân tán tốt hơn, xem xét chuyển Grafana datasource/query frontend, đồng thời định nghĩa local-vs-remote query semantics.

### Bước 7 — Nghiệm thu

Sau thay đổi:

- Không timeout trong mức tải mong đợi.
- p95 values và labels đúng phạm vi.
- Data gaps/HA dedup được kiểm soát.
- Query CPU/RAM/network ở Prometheus B không gây ảnh hưởng scrape/rule evaluation.
- Dashboard và alerting vẫn có mục tiêu/chủ sở hữu, query cost phù hợp.

## 27. Các lỗi hiểu khái niệm thường gặp

| Phát biểu sai | Sự thật |
| --- | --- |
| “remote_read gửi cả PromQL cho backend” | Nó gửi label matchers/time bounds, nhận raw samples/chunks |
| “SAMPLES trả kết quả sum(rate())” | SAMPLES là raw time series data |
| “STREAMED_XOR_CHUNKS có nghĩa compute chạy từ xa” | Stream chỉ thay đổi cách vận chuyển/mã hóa dữ liệu |
| “ReadHints.func là lệnh buộc remote tính rate” | Hints là thông tin tối ưu, không phải full PromQL AST |
| “/api/v1/read chính là /api/v1/query_range” | Hai endpoints/protocols khác nhau |
| “Remote Write thì tự có Remote Read” | Write và Read độc lập, backend phải hỗ trợ từng protocol |
| “Bật remote_read làm Grafana có 90 ngày ngay” | Cần retention/backend query/time labels đúng |
| “read_recent=true luôn nhiều data hơn” | Có thể tăng overlap/lag và không chữa data loss |
| “required_matchers cho quyền tenant” | Nó là filter ở client, không phải auth |
| “external_labels ghi đè mọi labels local” | Chỉ thêm nếu thiếu; không tự ghi vào local TSDB |
| “Đọc từ hai HA replicas rồi sum là đúng gấp đôi” | Dễ bị double counting |
| “Query output nhỏ nên query input rẻ” | Raw samples/chunks có thể cực lớn |
| “Query trả rỗng nghĩa là remote server chết” | Có thể do matchers/time/lookback/retention |
| “Timeout nên tăng max-samples vô hạn” | Có thể gây OOM và giảm reliability |
| “Bật cache nghĩa là đã pushdown” | Cache data/raw chunks khác evaluation location |
| “Remote read API được bảo đảm stable giữa mọi version” | Prometheus docs ghi chưa stable |
| “Grafana nên trực tiếp dùng /api/v1/read làm URL data source” | Grafana thường cần query API có evaluation |
| “Remote read là backup thay thế TSDB” | Query mechanism không tự cho quy trình restore/retention |

## 28. Checklist cấu hình và nghiệm thu remote_read

### 28.1. Trước triển khai

- [ ] Xác minh backend hỗ trợ **Remote Read**, không chỉ Remote Write hoặc HTTP Query API.
- [ ] Lấy đúng URL/path từ provider; không suy từ `/api/v1/query_range`.
- [ ] Ghi source/target Prometheus/backend versions và hỗ trợ response type.
- [ ] Xác định scope series, time range, cardinality và query concurrency.
- [ ] Quyết định query PromQL chạy tại Prometheus hay backend dựa vào workload.
- [ ] Có quyền TLS/auth read-only đúng tenant, không lộ credentials.
- [ ] Rõ `read_recent`, `required_matchers` và `filter_external_labels`.
- [ ] Kiểm tra source/remote external labels và HA replica identities.
- [ ] Có baseline query/labels/timestamps để nghiệm thu.
- [ ] Có rollback plan để gỡ remote read mà không ảnh hưởng scrape/alerts.

### 28.2. Sau cấu hình

- [ ] `promtool check config` PASS trên binary đích.
- [ ] Prometheus đã nạp cấu hình mới, logs không báo lỗi.
- [ ] Raw selector nhỏ đã query được qua remote-read client.
- [ ] Có bằng chứng remote `/api/v1/read` được gọi, không chỉ local data.
- [ ] Instant và range query có samples đúng timestamps.
- [ ] Test hàm `avg_over_time`/`rate`/`sum` thực thi trên querying Prometheus.
- [ ] External labels không tự gây missing series hoặc cross-tenant leakage.
- [ ] Query recent không có overlap hoặc lag ngoài mong đợi.
- [ ] Query lịch sử ngoài local retention hoạt động đúng.
- [ ] Không có HTTP 4xx/5xx, TLS lỗi hoặc timeout lặp lại.
- [ ] Remote-read client metrics/request duration được giám sát.
- [ ] Query engine RAM/CPU và `--query.max-samples` không vượt ngân sách.

### 28.3. Khi chọn backend direct query

- [ ] Backend query API trả đúng PromQL semantics/histogram support.
- [ ] Grafana datasource trỏ **query endpoint**, không nhầm ingest/read endpoint.
- [ ] Query được đo cùng time range/step/labels, có đối chiếu kết quả.
- [ ] Backend frontend/dedup/downsampling được cấu hình theo yêu cầu.
- [ ] Tenant/auth, caching và query limits phù hợp.
- [ ] Có phương án chạy query recent/historical và tránh data overlap.

## 29. Bài tập có đáp án

**Bài 1.** Dashboard hỏi `sum(rate(http_requests_total[5m]))` qua querying Prometheus B có `remote_read` từ A. `rate` và `sum` chạy ở đâu?

*Đáp án:* Trong **PromQL engine của B**; A phục vụ raw series/chunks theo matchers/time.

**Bài 2.** Vì sao một query trả 100 điểm nhưng B có thể phải đọc 5 triệu raw samples?

*Đáp án:* Kết quả chỉ là aggregate output, còn rate/quantile cần rất nhiều raw samples trước khi tính.

**Bài 3.** `POST /api/v1/read` nhận body JSON `{"query":"up"}` không?

*Đáp án:* Không. Remote Read dùng Protobuf/Snappy theo schema, không phải JSON HTTP PromQL query API.

**Bài 4.** Một server hỗ trợ `/api/v1/query_range` có chắc hỗ trợ `/api/v1/read` không?

*Đáp án:* Không. Đây là hai giao thức/endpoint khác nhau; đọc docs backend.

**Bài 5.** Streaming chunks có nghĩa remote đã tính p95 không?

*Đáp án:* Không; nó chỉ thay đổi cách truyền raw chunks.

**Bài 6.** ReadHints có thể giúp remote tối ưu, nhưng có buộc nó thực thi toàn PromQL?

*Đáp án:* Không. Hints không phải full expression AST.

**Bài 7.** Local storage đủ dữ liệu recent và `read_recent=false`. Prometheus có cần gọi remote cho mọi recent query?

*Đáp án:* Không. Mục tiêu của cấu hình là tránh remote fetch khi local được xem đầy đủ.

**Bài 8.** Remote storage có `cluster=prod-west`, client external label `cluster=prod-east`, `filter_external_labels=true`. Điều gì có thể xảy ra?

*Đáp án:* Client thêm equality matcher không khớp, remote query trả rỗng.

**Bài 9.** Tại sao `required_matchers.cluster=prod-east` không nên dùng như tenant authorization?

*Đáp án:* Vì filter ở client, không chặn người có direct access đến backend. Server phải enforce auth.

**Bài 10.** `up{job="api"}` local trả 1 nhưng remote historical query rỗng. Có chắc remote-read hỏng?

*Đáp án:* Không. Kiểm tra time range, remote retention, required matchers, external labels và actual backend series.

**Bài 11.** Hai remote HA replicas chứa cùng traffic, dùng `sum(rate(...))` không dedup có vấn đề gì?

*Đáp án:* Có thể double counting. Cần HA-aware dedup hoặc chọn nguồn.

**Bài 12.** `remote_write` đã thành công thì truy vấn `remote_read` chắc chắn có data?

*Đáp án:* Không. Backend phải hỗ trợ cả hai protocols, data scope và index/retention; cần test remote source.

**Bài 13.** Muốn query 90 ngày của triệu series, giải pháp nào đáng thử thay thế remote_read?

*Đáp án:* Backend query API/query frontend đánh giá toàn PromQL gần dữ liệu và có khả năng phân tán/caching, nếu backend hỗ trợ.

**Bài 14.** Vì sao không mở `remote_timeout=60m` ngay để query 90 ngày không timeout?

*Đáp án:* Query vẫn có thể cạn RAM/CPU; cần scope/pre-aggregation/query architecture trước.

**Bài 15.** Trong lab B không scrape targets nhưng query được `up` của A. Điều đó chứng minh gì?

*Đáp án:* B đọc raw data từ A qua remote read. Khi B query `avg_over_time(up[1m])`, B tính hàm trên dữ liệu ấy.

**Bài 16.** Bật `filter_external_labels=false` có tự cho quyền đọc mọi tenant không?

*Đáp án:* Không. Backend cần auth/authorization độc lập; tùy chọn chỉ đổi client-side matching.

**Bài 17.** Từ đâu biết một backend thật sự xử lý PromQL từ xa?

*Đáp án:* Client gửi full expression tới query API của backend, nhận vector/matrix evaluated results; tài liệu/backend metrics xác nhận compute location.

**Bài 18.** Tại sao hai query với cùng expression có kết quả khác nhau?

*Đáp án:* Có thể khác evaluation timestamp, step, lookback, labels, remote lag, dedup, feature/version hoặc source scope; cần so tuyệt đối.

**Bài 19.** Nếu remote-read response dùng `SAMPLES` thay vì chunks, semantics `sum(rate(...))` thay đổi không?

*Đáp án:* Không theo mục đích protocol; khác cách truyền raw data và overhead, compute vẫn ở querying Prometheus.

**Bài 20.** Giá trị `read_recent=true` có biến local Prometheus thành remote query frontend phân tán không?

*Đáp án:* Không. Nó chỉ điều khiển có hỏi remote cho recent ranges; không chuyển toàn PromQL ra backend.

## 30. Tóm tắt

- **`remote_read` không gửi toàn PromQL.** Nó gửi label matchers, thời gian và optional hints, nhận raw samples/chunks. Querying Prometheus mới tính các phép toán.
- **`/api/v1/read` khác `/api/v1/query(_range)`**: một bên là Protobuf Remote Read, bên kia là HTTP API để đánh giá PromQL và trả kết quả.
- **`SAMPLES`** và **`STREAMED_XOR_CHUNKS`** là hai cách truyền data; streaming giúp giảm overhead nhưng không tự pushdown tính toán.
- **ReadHints** có thể phục vụ tối ưu storage, không phải hợp đồng remote phải tính toàn expression.
- Một biểu đồ chỉ vài trăm điểm có thể yêu cầu tải **hàng triệu raw samples** từ remote, gây CPU/RAM/network pressure ở Prometheus query node.
- **`read_recent`, `required_matchers`, `filter_external_labels`** là các thiết lập quan trọng liên quan đến coverage/chi phí/no-data; không thay thế auth.
- External labels có semantics hai phía; mismatch dễ khiến remote read trả rỗng. HA replicas cần cơ chế dedup rõ ràng.
- Khi backend có PromQL query API mạnh, việc gửi **toàn biểu thức tới backend** có thể giảm truyền raw series và mở khả năng distributed query, caching, sharding; cần xác minh thực tế, không giả định.
- Lab hai Prometheus với một bên không scrape chứng minh raw data được đọc từ nguồn, còn PromQL được tính tại querying node.
- Đo remote-read client metrics, query engine, memory/CPU/network; luôn so đúng timestamps/labels/source và phân loại 4xx/5xx/TLS/timeout trước khi tối ưu.

### Tài liệu tham khảo chính thức

- [Prometheus — Storage: Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/): phân biệt remote write/read, khẳng định Prometheus nhận raw series cho label selectors/time ranges và tự evaluate PromQL.
- [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): endpoint `/api/v1/read`, external labels, samples và streamed chunks, lưu ý API chưa ổn định.
- [Prometheus — Configuration: remote_read](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `url`, `read_recent`, `required_matchers`, `filter_external_labels`, `remote_timeout`, auth/TLS.
- [Prometheus — Querying HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `/api/v1/query_range` và formats kết quả.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, lookback, staleness, time selectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `avg_over_time`, `histogram_quantile`.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching và math operators.
- [Prometheus — Remote Read meets Streaming](https://prometheus.io/blog/2019/10/10/remote-read-meets-streaming/): lý do streamed chunks giảm overhead, protocol negotiation và compatibility.
- [Prometheus — Remote protocol schema (remote.proto)](https://github.com/prometheus/prometheus/blob/main/prompb/remote.proto): `ReadRequest`, `Query`, `SAMPLES`, `STREAMED_XOR_CHUNKS`.
- [Prometheus — ReadHints schema (types.proto)](https://github.com/prometheus/prometheus/blob/main/prompb/types.proto): các trường tối ưu đọc dữ liệu.
- [Prometheus — Storage remote client implementation](https://github.com/prometheus/prometheus/blob/main/storage/remote/client.go): các self-metrics của remote-read client và ghi chú về streamed request duration.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): endpoint exposure và credentials.
