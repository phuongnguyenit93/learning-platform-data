# Định dạng Prometheus text, OpenMetrics và thương lượng nội dung

## Mục tiêu bài học

Khi Prometheus scrape một endpoint, thành công không chỉ có nghĩa là kết nối HTTP trả về mã 200. Nội dung phản hồi còn phải là **định dạng exposition** mà Prometheus có thể hiểu và phải được khai báo bằng **HTTP Content-Type** phù hợp. Hai cách biểu diễn văn bản thường gặp là **Prometheus text format** (truyền thống, phiên bản 0.0.4) và **OpenMetrics text format** (chuẩn hóa, phiên bản 1.0.0). Prometheus và exporter có thể chọn định dạng thông qua **HTTP content negotiation**.

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này thuộc chương **Thu thập** và kết nối cơ chế scrape với việc thiết kế metric/label, lưu vào TSDB, truy vấn PromQL, recording/alerting rules, tích hợp Grafana và chẩn đoán vấn đề hiệu năng. Sau bài học, bạn sẽ có thể:

1. Đọc được một response của endpoint `/metrics` và phân biệt payload metrics với các HTTP headers.
2. Nhận biết cú pháp Prometheus text, metadata `HELP`/`TYPE`, nhãn, mẫu dữ liệu, histogram và timestamp.
3. Giải thích những quy tắc nổi bật của OpenMetrics, bao gồm `# UNIT`, `# EOF`, metadata và cách biểu diễn Counter.
4. Hiểu vai trò của `Accept`, `Content-Type`, `Content-Encoding`, `scrape_protocols` và `fallback_scrape_protocol`.
5. Phân tích các lỗi scrape do trả sai định dạng hoặc headers; kiểm tra endpoint và điều chỉnh cách xuất metrics.

> **Phạm vi phiên bản:** các ví dụ ưu tiên Prometheus text **0.0.4** và OpenMetrics text **1.0.0**. Prometheus hiện hỗ trợ thêm những protocol/biến thể khác như Protobuf hoặc Prometheus text 1.0.0. Cấu hình, validation và lựa chọn mặc định có thể thay đổi giữa các phiên bản; khi vận hành cần đối chiếu phiên bản server và client library thực tế.

## 1. Exposition format nằm ở đâu trong luồng scrape?

Một ứng dụng hoặc exporter mở endpoint HTTP, thường là `/metrics`. Trong chu kỳ `scrape_interval`, Prometheus gửi request đến target, nhận HTTP response, giải mã payload theo giao thức tương ứng, gắn nhãn target, xử lý metric relabeling và ghi mẫu hợp lệ vào **TSDB**.

```mermaid
sequenceDiagram
    participant P as Prometheus
    participant E as Ứng dụng / Exporter
    participant T as Local TSDB
    P->>E: GET /metrics + Accept: các định dạng hỗ trợ
    E-->>P: HTTP 200 + Content-Type + metrics body
    Note over P: Chọn parser theo Content-Type
    Note over P: Kiểm tra cú pháp, metric/label, giới hạn
    P->>T: Ghi các mẫu hợp lệ
    Note over P,T: PromQL, rules và Grafana đọc dữ liệu đã ingest
```

Trong sơ đồ, **Accept** là thông điệp của bên *thu thập* về những định dạng có thể xử lý; **Content-Type** là cam kết của bên *xuất metrics* về định dạng mà nó **thực sự trả về**. Cùng một endpoint có thể trả Prometheus text hoặc OpenMetrics tùy vào khả năng của thư viện và request.

Phân biệt ba lớp rất dễ nhầm:

| Lớp | Ví dụ | Công dụng |
|---|---|---|
| HTTP request | `GET /metrics`, `Accept: ...` | Prometheus hỏi endpoint và đề xuất các định dạng chấp nhận được. |
| HTTP response headers | `Content-Type: text/plain; version=0.0.4` | Exporter khai báo cách diễn giải body. |
| Response body | `http_requests_total{status="200"} 42` | Các dòng metrics, giá trị, nhãn, metadata và có thể timestamp/exemplar. |

Lớp nào lỗi cũng có thể ảnh hưởng đến `up`: một target có thể **trả HTTP 200 nhưng scrape vẫn thất bại** do `Content-Type` sai hoặc body không đúng định dạng đã khai báo. Ngược lại, `up=1` chứng minh scrape gần nhất thành công, không xác nhận ứng dụng đang phục vụ nghiệp vụ tốt.

## 2. Prometheus text exposition 0.0.4

### 2.1. HTTP response và quy tắc cơ bản

Một response minh họa cho định dạng truyền thống:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP http_requests_total Total HTTP requests handled.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders/{id}",status="200"} 142
http_requests_total{method="GET",route="/orders/{id}",status="500"} 3
# HELP worker_queue_depth Current number of queued tasks.
# TYPE worker_queue_depth gauge
worker_queue_depth{queue="priority"} 7
```

**Lưu ý:** các dòng `HTTP/1.1` và `Content-Type` là headers, **không thuộc body**. Endpoint phải kết thúc dòng metrics cuối bằng ký tự xuống dòng `\n`; code block phía trên chỉ trình bày để người đọc nhận dạng.

Các quy tắc điển hình:

- Payload văn bản sử dụng **UTF-8**, chia thành các dòng kết thúc bằng LF (`\n`); dòng cuối cũng cần LF.
- Dòng bắt đầu bằng `# HELP` mô tả ý nghĩa metric; `# TYPE` mô tả kiểu dữ liệu. Dòng comment khác bị bỏ qua theo định dạng truyền thống.
- Mỗi sample có **metric name**, tập nhãn tùy chọn, **giá trị số**, và có thể có **timestamp**.
- Các dòng thuộc cùng một metric family được đặt cùng nhóm, với metadata đứng trước mẫu; không tự ý lặp lại sample có cùng tên metric và cùng bộ nhãn trong một lần xuất.
- Tên metric/label dạng truyền thống dùng tập ký tự tương thích với legacy Prometheus. Hệ sinh thái Prometheus mới còn hỗ trợ tên UTF-8 thông qua cơ chế định dạng/escaping tương ứng, không nên tự giả định mọi client cũ đều hiểu.

### 2.2. Cú pháp một sample

Với tên và nhãn theo kiểu truyền thống, hình dạng thường gặp là:

```text
metric_name{label_a="value_a",label_b="value_b"} numeric_value [timestamp_ms]
```

Trong đó:

| Phần | Ý nghĩa |
|---|---|
| `metric_name` | Đại lượng đo, ví dụ `http_requests_total`, `process_resident_memory_bytes`. |
| `label_a="value_a"` | Chiều phân tích; có thể có nhiều cặp key-value hoặc không có label. |
| `numeric_value` | Giá trị mẫu, ví dụ `142`, `0.25`, `1e3`; định dạng hỗ trợ các giá trị đặc biệt như `NaN`, `+Inf`, `-Inf`. |
| `timestamp_ms` | **Tùy chọn**; nếu có, là Unix epoch tính bằng **mili giây** trong Prometheus text 0.0.4. |

Ví dụ cùng một thời điểm:

```text
http_requests_total{method="GET",status="200"} 142 1700000000000
worker_queue_depth 7 1700000000000
```

Hai timestamp `1700000000000` trên chỉ mang tính minh họa. Trong monitoring ứng dụng thông thường, **nên để Prometheus gắn timestamp lúc scrape**, thay vì tự chèn timestamp vào mọi sample. Tự tạo timestamp không phù hợp có thể làm dữ liệu cũ, trùng timestamp hoặc lệch thời gian, gây khó đánh giá `rate()` và cảnh báo.

Một sample không có nhãn vẫn hợp lệ:

```text
worker_queue_depth 7
```

Nhãn có ý nghĩa rất quan trọng. Hai dòng:

```text
http_requests_total{status="200"} 142
http_requests_total{status="500"} 3
```

biểu diễn **hai time series khác nhau** vì `status` khác nhau. Prometheus thường gắn nhãn target như `job` và `instance` vào dữ liệu sau khi scrape; bạn không nhất thiết nhìn thấy các nhãn này trong response body gốc.

### 2.3. `HELP`, `TYPE` và ký tự escape

```text
# HELP http_requests_total Total HTTP requests handled.
# TYPE http_requests_total counter
http_requests_total{method="POST",route="/checkout",status="201"} 502
```

- `# HELP <metric> <mô tả>` cung cấp thông tin cho người đọc/công cụ; với format 0.0.4, backslash và ký tự xuống dòng trong phần HELP phải được escape.
- `# TYPE <metric> <type>` khai báo kiểu. Những kiểu truyền thống gồm `counter`, `gauge`, `histogram`, `summary`, `untyped`.
- `TYPE` phải xuất hiện **trước sample đầu tiên** thuộc metric đó; cùng metric không được khai báo `HELP` hoặc `TYPE` mâu thuẫn hoặc lặp nhiều lần.
- Giá trị label phải đặt trong dấu nháy kép; dấu nháy kép và backslash phải escape đúng cách. Ví dụ để biểu diễn dấu nháy trong một label value, dùng `\"` trong payload chứ không chèn dấu `"` chưa escape.

Điều sau thường **không phải lỗi** trong text 0.0.4:

```text
queue_depth 7
```

Metric có thể không đi kèm `HELP`/`TYPE`, nhưng sẽ thiếu metadata để hiểu và kiểm tra contract. Khi viết instrumentation, hãy khai báo rõ type, đơn vị trong tên và mô tả; dùng **client library Prometheus chính thức/phù hợp ngôn ngữ** để tránh tự thao tác escape và metadata.

### 2.4. Histogram và Summary là nhiều mẫu, không phải một con số duy nhất

Một **classic histogram** tên `http_request_duration_seconds` được biểu diễn qua nhiều chuỗi:

```text
# HELP http_request_duration_seconds HTTP request duration in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 12
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 29
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 34
http_request_duration_seconds_sum{route="/checkout"} 8.7
http_request_duration_seconds_count{route="/checkout"} 34
```

Các `_bucket` là **số tích lũy** quan sát không vượt giới hạn trên `le`; bucket `le="+Inf"` phải có, và với cùng nhóm nhãn nó bằng `_count`. Giá trị `_sum` là tổng thời lượng quan sát, đơn vị giây. Không đọc `_bucket{le="0.5"}=29` thành “29 request nằm trong khoảng từ 0.1 tới 0.5 giây”: 29 là tổng số request **không vượt quá 0.5 giây**, bao gồm bucket nhỏ hơn.

Một **Summary** có thể cung cấp các quantile và luôn có số lượng/tổng quan sát theo cấu trúc thông dụng:

```text
# HELP rpc_duration_seconds RPC duration in seconds.
# TYPE rpc_duration_seconds summary
rpc_duration_seconds{route="/checkout",quantile="0.5"} 0.12
rpc_duration_seconds{route="/checkout",quantile="0.99"} 0.82
rpc_duration_seconds_sum{route="/checkout"} 49.3
rpc_duration_seconds_count{route="/checkout"} 300
```

Quantiles của Summary do ứng dụng tính (nếu thư viện hỗ trợ/cấu hình), không được cộng hay lấy trung bình tùy tiện giữa các instance để ra p99 toàn cụm. Khi cần p95/p99 cho nhiều replica với cửa sổ truy vấn linh hoạt, thường chọn histogram phù hợp.

### 2.5. Giới hạn của định dạng legacy

Prometheus text 0.0.4 **dễ đọc và phổ biến**, nhưng ít thể hiện trực tiếp những metadata/khả năng nâng cao như unit metadata hoặc exemplars theo chuẩn OpenMetrics. Tính chặt chẽ phụ thuộc parser và công cụ kiểm tra. Đây là lý do OpenMetrics chuẩn hóa thêm một số quy tắc, trong khi vẫn giữ cảm giác quen thuộc của định dạng text.

## 3. OpenMetrics text 1.0.0

### 3.1. Mục tiêu của OpenMetrics

**OpenMetrics** chuẩn hóa cách trao đổi metrics giữa các hệ thống theo một đặc tả rõ ràng hơn. Nó vẫn dùng các dòng UTF-8 dễ đọc, nhưng quy định chặt về **metric family**, cách khai báo kiểu và đơn vị, điểm kết thúc payload, timestamp, và hỗ trợ metadata nâng cao như **exemplars**. OpenMetrics không phải PromQL, không phải giao thức push dành riêng cho Pushgateway và cũng không đồng nghĩa với OpenTelemetry/OTLP.

Ví dụ một response hợp lệ theo OpenMetrics text 1.0.0:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests counter
# HELP checkout_requests Total successful checkout requests.
checkout_requests_total{route="/checkout",status="200"} 120
# TYPE checkout_duration_seconds histogram
# UNIT checkout_duration_seconds seconds
# HELP checkout_duration_seconds Time spent processing checkout requests.
checkout_duration_seconds_bucket{le="0.1"} 8
checkout_duration_seconds_bucket{le="0.5"} 18
checkout_duration_seconds_bucket{le="+Inf"} 20
checkout_duration_seconds_sum 5.6
checkout_duration_seconds_count 20
# EOF
```

Ở đây, body phải **kết thúc bằng `# EOF`**. Trong payload thật, mỗi dòng kết thúc bằng LF; theo đặc tả OpenMetrics, nên có LF sau `# EOF` và không dùng CRLF. Nếu exporter gửi `application/openmetrics-text` nhưng quên `# EOF`, parser OpenMetrics có thể từ chối toàn bộ scrape dù HTTP vẫn trả `200 OK`.

**Cú pháp Counter khác biệt dễ gây nhầm lẫn:** Trong OpenMetrics 1.0, dòng metadata dùng **tên MetricFamily gốc** `checkout_requests`, còn sample dùng `checkout_requests_total`. Đối với Prometheus text 0.0.4, metadata Counter thường dùng chính tên có hậu tố `_total`:

```text
# Prometheus text 0.0.4
# TYPE checkout_requests_total counter
checkout_requests_total 120
```

```text
# OpenMetrics text 1.0.0 (body)
# TYPE checkout_requests counter
checkout_requests_total 120
# EOF
```

Vì vậy, **chỉ sửa header từ `text/plain` sang `application/openmetrics-text` chưa chắc biến một payload legacy thành OpenMetrics hợp lệ**. Thư viện xuất phải hỗ trợ và chuyển đổi đúng metric family/cấu trúc nội dung.

### 3.2. Khối metadata và `# UNIT`

OpenMetrics dùng metadata gắn với một **MetricFamily**. Những dòng quan trọng:

| Metadata | Ý nghĩa | Ví dụ |
|---|---|---|
| `# TYPE` | Kiểu metric family; `counter`, `gauge`, `histogram`, `summary`, `info`, `stateset`, ... | `# TYPE checkout_duration_seconds histogram` |
| `# HELP` | Mô tả mục đích phép đo | `# HELP checkout_duration_seconds Processing duration.` |
| `# UNIT` | Đơn vị vật lý/logical khi biết; yêu cầu cách đặt tên tương ứng | `# UNIT checkout_duration_seconds seconds` |
| `# EOF` | Dấu kết thúc **toàn bộ exposition**, không phải mỗi metric | `# EOF` |

Quy tắc đơn vị: nếu metric family được khai báo unit, tên của nó phải có hậu tố `_<unit>` tương ứng. Ví dụ `checkout_duration_seconds` với `# UNIT checkout_duration_seconds seconds` là hợp lý; `checkout_duration` khai báo đơn vị `seconds` mà tên không có hậu tố thì không hợp lệ theo quy tắc đó.

Đặc tả yêu cầu các metric family không bị **xen kẽ** tùy tiện. Ví dụ không nên bắt đầu `# TYPE` của một family, xuất vài mẫu, chuyển sang family khác rồi quay lại family cũ. Metadata cùng loại của một family không được khai báo nhiều lần. Khi xuất từ thư viện client, việc nhóm metrics thường được xử lý tự động.

### 3.3. Timestamp OpenMetrics dùng giây

Nếu explicit timestamp được xuất trong OpenMetrics text, nó là **Unix epoch tính theo giây**, có thể có phần thập phân:

```text
# TYPE last_event_timestamp_seconds gauge
# UNIT last_event_timestamp_seconds seconds
last_event_timestamp_seconds 1700000000 1700000000.125
# EOF
```

Ở dòng sample trên:

- `1700000000` **đầu tiên** là **giá trị Gauge** (biểu diễn thời điểm sự kiện).
- `1700000000.125` **thứ hai** là **timestamp của mẫu** theo OpenMetrics.

Hãy so sánh với timestamp `1700000000125` **mili giây** của Prometheus text 0.0.4 cho cùng thời điểm. Đưa số mili giây vào vị trí timestamp của OpenMetrics là lỗi nguy hiểm vì có thể dẫn tới timestamp quá xa hiện tại hoặc bị từ chối.

Mặc định, exporter đo số liệu **hiện tại** thường không cần gắn timestamp explicit; nên để bên scrape gắn timestamp. Khi cần biết thời điểm xảy ra một sự kiện, dùng Gauge có giá trị timestamp như `last_event_timestamp_seconds` thay vì cố gán timestamp scrape thành thời điểm sự kiện.

### 3.4. Exemplars: đường dẫn từ histogram tới trace

OpenMetrics có thể gắn **exemplar** vào một mẫu phù hợp để lưu ví dụ về một quan sát cụ thể, thường kèm `trace_id`. Đây là metadata liên kết với dấu vết chẩn đoán, **không phải label series thông thường**.

```text
# TYPE checkout_duration_seconds histogram
# UNIT checkout_duration_seconds seconds
checkout_duration_seconds_bucket{le="0.1"} 8
checkout_duration_seconds_bucket{le="0.5"} 18 # {trace_id="a1b2c3d4"} 0.31
checkout_duration_seconds_bucket{le="+Inf"} 20
checkout_duration_seconds_sum 5.6
checkout_duration_seconds_count 20
# EOF
```

Ở ví dụ trên, exemplar `trace_id="a1b2c3d4"` đi kèm giá trị quan sát `0.31` giây. Exemplar không biến mỗi trace thành một chuỗi thời gian mới giống như đặt `trace_id` trực tiếp vào label của mọi sample. Hỗ trợ exemplars còn phụ thuộc vào client, cấu hình Prometheus, remote storage và cách Grafana hiển thị; cần kiểm tra khả năng hỗ trợ thực tế.

### 3.5. `_created` và các thông tin bổ sung

OpenMetrics còn hỗ trợ các timestamp **created/start** tùy kiểu metric, chẳng hạn `_created`, để cung cấp thêm ngữ cảnh về vòng đời Counter/Histogram/Summary khi producer xuất. Sự hiện diện của trường này **phụ thuộc client**, không được suy ra từ việc một Counter có `_total`. Không xem thiếu `_created` là bằng chứng exporter đã lỗi.

Định dạng OpenMetrics 1.0 cũng mô tả các type nâng cao như `Info`, `StateSet` và `GaugeHistogram`; tuy vậy khả năng ingest, ánh xạ về series và truy vấn ở Prometheus phụ thuộc phiên bản và cách triển khai. Trọng tâm vận hành ban đầu vẫn là metrics hữu ích, nhãn có cardinality kiểm soát và khả năng scrape ổn định.

## 4. So sánh hai định dạng text

| Tiêu chí | Prometheus text 0.0.4 | OpenMetrics text 1.0.0 |
|---|---|---|
| HTTP `Content-Type` | `text/plain; version=0.0.4` | `application/openmetrics-text; version=1.0.0` |
| Encoding | UTF-8, các dòng kết thúc LF | UTF-8, các dòng kết thúc LF; quy tắc format chặt hơn |
| Kết thúc body | Dòng cuối cần LF | **Bắt buộc** có dấu `# EOF`, nên thêm LF cuối |
| Metadata | `HELP`, `TYPE` | `HELP`, `TYPE`, `UNIT`, `EOF` |
| Counter | Type metadata thường dùng tên `requests_total` | Metadata family `requests`; sample `requests_total` |
| Timestamp sample explicit | Unix **milliseconds** | Unix **seconds**, có thể là số thập phân |
| Histogram/Summary | Các series `_bucket`, `_sum`, `_count` và quantiles theo quy tắc legacy | Tương tự về ý nghĩa, nhưng có cấu trúc/metadata theo đặc tả OpenMetrics |
| Exemplars, metadata bổ sung | Không có cách biểu diễn đầy đủ như OpenMetrics 1.0 trong legacy text | Có mô tả chính thức, phụ thuộc hỗ trợ thực tế |
| Tình huống | Endpoint cũ, tương thích rộng, debug bằng mắt | Endpoint mới, chuẩn hóa metadata và tương tác liên hệ trace |

Hai định dạng đều biểu diễn **metrics**, không tự quyết định rule alert, retention, federation hay cách Grafana truy vấn. Khi đã ingest thành chuỗi hợp lệ, cùng một câu hỏi PromQL về request/giây thường có cùng ý nghĩa dù sample ban đầu được chuyển bằng định dạng text nào.

Ví dụ với Counter `checkout_requests_total` đã ingest:

```promql
sum(rate(checkout_requests_total{job="checkout"}[5m]))
```

Biểu thức này tính tốc độ request/giây trung bình của năm phút gần nhất theo các series phù hợp. Không đặt `trace_id`, `request_id` hay `user_id` thành label của Counter để “tăng chi tiết”: điều đó tạo nhiều chuỗi và khiến TSDB tốn RAM/đĩa, bất kể exposition format.

## 5. HTTP content negotiation hoạt động như thế nào?

### 5.1. `Accept` là yêu cầu của Prometheus

Khi gửi GET, Prometheus có thể đưa danh sách các media type nó đọc được trong header `Accept`. Một ví dụ **giản lược**:

```http
GET /metrics HTTP/1.1
Host: checkout-1:8080
Accept: application/openmetrics-text;version=1.0.0;q=1.0, text/plain;version=0.0.4;q=0.5
```

Trong ví dụ, bên thu thập ưu tiên OpenMetrics 1.0 (`q=1.0`) và chấp nhận Prometheus text 0.0.4 với độ ưu tiên thấp hơn (`q=0.5`). `q` là trọng số theo HTTP, **không phải version**, không phải chất lượng metric và không phải tốc độ scrape.

Trong thực tế, `Accept` của Prometheus có thể dài hơn và gồm Prometheus text 1.0.0, OpenMetrics 0.0.1, OpenMetrics 1.0.0, hoặc protobuf; thứ tự/phân bố protocol phụ thuộc **phiên bản server, cấu hình và lựa chọn native histogram**.

### 5.2. Exporter chọn và trả `Content-Type`

Nếu exporter hỗ trợ OpenMetrics, nó có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
```

Nếu chỉ có Prometheus text, exporter có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

Điểm cốt lõi là **Content-Type phải khớp với body thực tế**. Parser dùng khai báo này để giải mã metrics. Không được báo OpenMetrics nhưng trả payload thiếu `# EOF`; cũng không được trả Protobuf binary và khai báo `text/plain`.

```mermaid
flowchart TB
    A["Prometheus gửi GET với Accept"] --> B{"Exporter hỗ trợ định dạng nào?"}
    B -->|OpenMetrics được chọn| C["Content-Type: application/openmetrics-text;version=1.0.0"]
    B -->|Prometheus text được chọn| D["Content-Type: text/plain;version=0.0.4"]
    C --> E["Body đúng OpenMetrics, có # EOF"]
    D --> F["Body đúng Prometheus text"]
    E --> G["Prometheus parse + ingest"]
    F --> G
```

Nếu exporter không hỗ trợ định dạng được ưu tiên, nó cần chọn **định dạng được cả hai phía hỗ trợ** và khai báo chính xác. Trong những tình huống không thương lượng được, cần xử lý rõ ràng theo hợp đồng HTTP/protocol của endpoint; không giả định mọi phiên bản Prometheus tự đoán đúng format.

### 5.3. `Content-Type` khác `Content-Encoding`

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8
Content-Encoding: gzip
```

Ở ví dụ này, **định dạng logic** là OpenMetrics text, còn **payload trên đường truyền** được nén gzip. Prometheus giải nén body rồi parse theo Content-Type. `Accept-Encoding: gzip` trong request liên quan đến thương lượng **nén**, không chọn Prometheus text hay OpenMetrics. Có header đúng nhưng body nén hỏng thì scrape vẫn có thể thất bại.

### 5.4. Escaping names và UTF-8

Từ Prometheus 3.0, hỗ trợ tên metric/label dạng UTF-8 được mở rộng, nhưng các thành phần cũ có thể chỉ chấp nhận tập tên legacy. Các giao thức text mới cho phép thương lượng cơ chế biểu diễn/escape tên bằng tham số `escaping`, chẳng hạn:

```http
Accept: application/openmetrics-text;version=1.0.0;escaping=allow-utf-8;q=0.9, text/plain;version=0.0.4;q=0.5
```

Một số chế độ:

| Giá trị | Ý nghĩa |
|---|---|
| `allow-utf-8` | Giữ tên UTF-8 khi cả exporter và bên thu thập hỗ trợ. |
| `underscores` | Biến ký tự không thuộc tập tên legacy thành dấu gạch dưới. |
| `dots` | Mã hóa dấu chấm theo quy tắc riêng, để phân biệt với dấu gạch dưới sẵn có. |
| `values` | Mã hóa ký tự không tương thích thành dạng dựa trên mã Unicode nhằm giữ khả năng phân biệt tên. |

Đây là chuyện **tên metric/label**, không phải cấm UTF-8 trong **label values**. Nếu đang dùng thư viện cũ và exporter tự viết, cách ít rủi ro là giữ tên metric/label theo quy ước truyền thống, chuẩn hóa các đơn vị `_seconds`, `_bytes`, `_total` và dùng thư viện biết xuất đúng format.

## 6. `scrape_protocols` và `fallback_scrape_protocol` trong `prometheus.yml`

Prometheus có thể cấu hình danh sách protocol được ưu tiên ở cấp job (và tùy schema phiên bản ở phạm vi toàn cục). Ví dụ một job cố định hỗ trợ hai định dạng text:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: checkout
    metrics_path: /metrics
    scrape_protocols:
      - OpenMetricsText1.0.0
      - PrometheusText0.0.4
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
```

Cấu hình này biểu thị danh sách và độ ưu tiên **mà Prometheus đưa vào thương lượng**; nó **không ép** exporter tự biến payload thành OpenMetrics nếu exporter chưa có khả năng xuất loại đó. Tên enum có phân biệt chữ hoa/chữ thường, ví dụ `OpenMetricsText1.0.0`, `PrometheusText0.0.4`, `PrometheusProto`.

### 6.1. Vì sao Prometheus 3.0 nghiêm ngặt hơn?

Ở Prometheus 2.x, endpoint không có `Content-Type` rõ ràng có thể được đọc theo giả định Prometheus text truyền thống. **Từ Prometheus 3.0, nếu Content-Type bị thiếu, không phân tích được hoặc không thuộc loại hỗ trợ, scrape sẽ thất bại theo mặc định.** Cách xử lý này tránh việc parser suy đoán sai định dạng.

Với exporter cũ mà bạn **đã xác nhận** body thực sự là Prometheus text 0.0.4 nhưng chưa trả header đúng, có thể dùng cấu hình tương thích tạm thời:

```yaml
scrape_configs:
  - job_name: legacy-exporter
    metrics_path: /metrics
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["old-exporter:9100"]
```

Giải thích chính xác:

1. `fallback_scrape_protocol` dùng khi **response Content-Type trống, không phân tích được hoặc không hợp lệ** theo điều kiện hỗ trợ của phiên bản.
2. Nó giúp chỉ định parser thay vì phỏng đoán; **không sửa** được body hỏng, HTTP 500, timeout, authentication hoặc đường dẫn `/metrics` sai.
3. Không dùng fallback chỉ để che một endpoint đang xuất OpenMetrics nhưng khai báo `text/plain`: hãy sửa exporter và header trước.
4. Nên bỏ fallback khi exporter đã được nâng cấp. Sau khi sửa cần kiểm tra từng target và số series thu được.

> **Lưu ý vận hành:** các cờ và danh sách protocol của Prometheus đã thay đổi qua các phiên bản. Hãy chạy `promtool check config` cùng phiên bản với Prometheus triển khai và kiểm tra tài liệu cấu hình tương ứng, nhất là khi nâng cấp từ v2 lên v3.

## 7. Ví dụ quan sát trực tiếp bằng `curl`

### 7.1. Xem headers và payload mặc định

Khi một exporter đang chạy ở `localhost:8080`:

```bash
curl -sS -i http://localhost:8080/metrics
```

`-i` cho thấy cả HTTP status/headers và body. Ghi nhận ba điểm: **status code**, **Content-Type thực tế**, **nội dung body**. Đừng chỉ nhìn dòng đầu của body; với OpenMetrics cần xem cuối response có `# EOF` hay không.

### 7.2. Yêu cầu Prometheus text 0.0.4

```bash
curl -sS -i \
  -H 'Accept: text/plain;version=0.0.4' \
  http://localhost:8080/metrics
```

Nếu exporter hỗ trợ format legacy, dự kiến Content-Type phù hợp và body dùng metadata `# TYPE requests_total counter` cho Counter `requests_total`; **không cần `# EOF`**. Hãy kiểm tra response thật, vì exporter có thể có hành vi riêng hoặc không hỗ trợ định dạng được yêu cầu.

### 7.3. Yêu cầu OpenMetrics 1.0.0

```bash
curl -sS -i \
  -H 'Accept: application/openmetrics-text;version=1.0.0' \
  http://localhost:8080/metrics
```

Nếu exporter hỗ trợ OpenMetrics, response nên khai báo `application/openmetrics-text; version=1.0.0`, có thể kèm `charset=utf-8` và **kết thúc body bằng `# EOF`**. Với Counter, đối chiếu `TYPE` của family với sample `_total`.

### 7.4. Chạy linter cho Prometheus text

Với endpoint trả định dạng Prometheus text thông thường:

```bash
curl -fsS \
  -H 'Accept: text/plain;version=0.0.4' \
  http://localhost:8080/metrics | promtool check metrics
```

Lệnh `promtool check metrics` đọc dữ liệu metrics từ standard input để kiểm tra tính nhất quán và khuyến nghị linter. Dùng `promtool` đúng phiên bản, đảm bảo exporter thực sự trả loại dữ liệu kỳ vọng. Không xem lệnh này là thay thế cho kiểm thử scrape thực tế, nhất là khi cần xác nhận **HTTP Content-Type, thương lượng OpenMetrics hay chuyển đổi protobuf**.

### 7.5. Kiểm tra từ phía Prometheus

Ví dụ cấu hình scrape:

```yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    metrics_path: /metrics
    static_configs:
      - targets: ["checkout-1:8080"]
```

Chạy kiểm tra file config trước khi áp dụng:

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Sau khi reload/restart Prometheus, mở trang **Status → Targets**, xem `Last Scrape`, `Last Error` và biểu thức:

```promql
up{job="checkout"}
```

Nếu target còn trong cấu hình nhưng scrape thất bại, `up` sẽ là **0** tại thời điểm scrape gần nhất. Xem thông báo lỗi chi tiết để biết do header, body, HTTP status, timeout hay TLS. Nếu target **không có trong danh sách** vì service discovery/relabeling, không thể suy ra trạng thái chỉ từ việc không có `up`.

Một số metric tự giám sát scrape giúp nhìn sâu hơn:

```promql
# Số mẫu từ endpoint trước khi metric relabeling
scrape_samples_scraped{job="checkout"}

# Số mẫu sau metric relabeling
scrape_samples_post_metric_relabeling{job="checkout"}

# Thời gian của lần scrape
scrape_duration_seconds{job="checkout"}
```

Các metric này cho biết tải, số mẫu và độ trễ scrape. Chúng **không tự chỉ ra** payload theo OpenMetrics hay Prometheus text: hãy xem Content-Type trên response và logs/last error khi cần chẩn đoán protocol.

## 8. Các lỗi thường gặp: phân biệt lỗi giao thức, parser và dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP 200 nhưng `up=0` | Header `Content-Type` thiếu/sai hoặc body parse thất bại | Xem Last Error, `curl -i`, đối chiếu MIME và body |
| Trước khi nâng Prometheus vẫn scrape được, lên v3 thì lỗi | Exporter cũ không trả Content-Type hợp lệ | Sửa exporter; chỉ dùng `fallback_scrape_protocol` tạm thời nếu đã xác minh body |
| `Content-Type: application/openmetrics-text` nhưng parser báo thiếu EOF | Body thiếu `# EOF` hoặc EOF không nằm ở cuối | Dùng OpenMetrics encoder đúng chuẩn; không tự sửa header |
| Counter `_total` bị xử lý/hiển thị lạ sau đổi format | Nhầm tên metadata family trong OpenMetrics với sample name legacy | So sánh `# TYPE requests counter` và `requests_total`; kiểm tra exporter |
| Metrics xuất timestamp không hợp lệ | Nhầm mili giây của legacy với giây của OpenMetrics, hoặc nguồn clock lệch | Thường bỏ explicit timestamp; nếu bắt buộc, dùng đơn vị đúng |
| Parser báo trùng sample hoặc duplicate metrics | Hai dòng trùng metric name + label set, hoặc label bị xóa khiến series trùng | Kiểm tra instrumentation và relabeling, đảm bảo mỗi sample định danh duy nhất |
| Parser từ chối label values | Dấu nháy/backslash chưa được escape, ký tự xuống dòng thật làm vỡ mẫu | Sử dụng client library và xác minh body thô |
| `Content-Encoding: gzip` nhưng trả bytes chưa nén | Header nén và payload không khớp | Sửa middleware nén, đừng đổi Content-Type để lách |
| Metrics không xuất hiện dù `up=1` | Ứng dụng chưa instrument, filter đã drop, đổi tên metric, exporter xuất ít series | Kiểm tra endpoint, metric relabeling, `scrape_samples_*` |
| Nhiều samples, TSDB tăng đột biến sau thay đổi exporter | Thêm nhãn động hoặc histogram buckets, thay vì lỗi định dạng | Kiểm soát cardinality, nhãn, loại metric và lượng scrape |

### 8.1. Ba phản hồi lỗi để tự phân tích

**Trường hợp A — Missing Content-Type:** HTTP 200, body đúng legacy nhưng không có `Content-Type`. Trong Prometheus 3.x, mặc định scrape có thể thất bại do không xác định được protocol. Sửa endpoint thành:

```http
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

**Trường hợp B — Header nói OpenMetrics, body lại legacy:**

```http
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests_total counter
checkout_requests_total 12
```

Body trên **không có `# EOF`** và TYPE của Counter theo lối legacy, không phải response OpenMetrics hoàn chỉnh. Không nên ép Prometheus bỏ qua lỗi; hãy thay exporter encoder hoặc trả đúng `text/plain;version=0.0.4` nếu chỉ hỗ trợ legacy.

**Trường hợp C — Sai đơn vị timestamp:**

```text
# TYPE worker_queue_depth gauge
worker_queue_depth 7 1700000000000
# EOF
```

Nếu body này được khai báo **OpenMetrics 1.0**, timestamp cuối `1700000000000` được diễn giải là **giây**, không phải mili giây. Chỉnh thành `1700000000` hoặc bỏ timestamp để Prometheus quyết định.

### 8.2. Chẩn đoán theo một trình tự nhất quán

1. Xác định **target thực tế** và `metrics_path`, `scheme`, port trong Prometheus.
2. Kiểm tra HTTP status và headers **từ môi trường Prometheus** (DNS, TLS, auth, timeout có thể khác máy cá nhân).
3. Xem `Accept` request và `Content-Type` response: MIME type, version, tham số `escaping` nếu có.
4. Kiểm tra body **theo format response đã khai báo**: LF, HELP/TYPE, nhãn, time series, EOF, timestamp, duplicate samples.
5. Dùng client library/encoder chuẩn để sửa phía ứng dụng, sau đó chạy `promtool check metrics` trên legacy text nếu phù hợp.
6. Quan sát `up`, Last Error, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling` và cardinality sau khi nạp lại cấu hình.

Nếu vẫn không thấy metrics trong Grafana, cần tách **sự cố scrape/ingest** với **sự cố truy vấn**: kiểm tra metric có tồn tại trong Prometheus và labels có đúng không, rồi mới xem datasource hoặc PromQL trong Grafana.

## 9. Bài thực hành: kiểm tra một exporter hỗ trợ hai định dạng

**Bối cảnh:** Bạn vận hành API checkout và muốn hỗ trợ cả Prometheus legacy lẫn Prometheus mới. API cần xuất Counter `checkout_requests_total` theo nhãn `result` và Gauge `worker_queue_depth`. Đảm bảo các endpoint thử nghiệm hoạt động và nội dung thực là metrics.

### 9.1. Dự kiến response cho Prometheus text

Khi gửi `Accept: text/plain;version=0.0.4`, response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8

# HELP checkout_requests_total Total checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{result="success"} 168
checkout_requests_total{result="error"} 4
# HELP worker_queue_depth Current queued work.
# TYPE worker_queue_depth gauge
worker_queue_depth 3
```

Hai series Counter có cùng tên nhưng khác label `result`. Endpoint phải thực sự kết thúc bằng LF; không cần `# EOF` với format này.

### 9.2. Dự kiến response cho OpenMetrics

Khi gửi `Accept: application/openmetrics-text;version=1.0.0`, response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/openmetrics-text; version=1.0.0; charset=utf-8

# TYPE checkout_requests counter
# HELP checkout_requests Total checkout requests.
checkout_requests_total{result="success"} 168
checkout_requests_total{result="error"} 4
# TYPE worker_queue_depth gauge
# HELP worker_queue_depth Current queued work.
worker_queue_depth 3
# EOF
```

Chú ý Counter **khác ở tên metadata**, còn các sample vẫn có `_total`. Kết quả metrics nghiệp vụ là như nhau. Sau khi ingest, có thể dùng một PromQL cho cả hai trường hợp:

```promql
sum by (result) (rate(checkout_requests_total{job="checkout"}[5m]))
```

### 9.3. Các bài kiểm thử có thể thực hiện

1. **Yêu cầu hai định dạng** bằng `curl -i -H 'Accept: ...'`; ghi lại HTTP status, Content-Type và 10 dòng cuối body.
2. **So sánh Counter** trong `# TYPE` và tên sample giữa hai response. Tìm và giải thích `# EOF`.
3. **Thử bỏ `# EOF`** trong bản response OpenMetrics của môi trường thử nghiệm; ghi nhận lỗi scrape/parser và khôi phục.
4. **Thử trả sai Content-Type** trong lab (ví dụ body OpenMetrics nhưng header legacy); đối chiếu lỗi và không đưa thay đổi này vào production.
5. **Thử xóa Content-Type** trên exporter cũ; quan sát khác biệt khi scrape bằng Prometheus 3.x và xác nhận cách sửa chuẩn là trả header hợp lệ.
6. **Tăng giá trị Counter** bằng cách gọi API và dùng `rate()` để kiểm tra biến thiên; từ đó xác nhận thay đổi format không làm thay đổi ý nghĩa phép đo.
7. **Thử thêm nhãn động theo request** trên bản giả lập, ước lượng số series tạo ra; giải thích vì sao cả hai format đều không giải quyết được cardinality xấu.

### 9.4. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một response HTTP 200 có thể khiến `up=0`?

**Đáp án:** Mã HTTP thành công chỉ là một điều kiện. Nếu Content-Type không hợp lệ, payload không parse được, có sample trùng hoặc các giới hạn scrape bị vi phạm, lần scrape vẫn thất bại.

**Câu 2.** `Content-Type: text/plain;version=0.0.4` và `Content-Encoding: gzip` có mâu thuẫn không?

**Đáp án:** Không. Content-Type xác định format sau giải nén; Content-Encoding xác định nén dữ liệu trên đường truyền. Body gzip phải thực sự được nén đúng.

**Câu 3.** OpenMetrics 1.0 có bắt buộc phải thêm `# EOF` không?

**Đáp án:** Có. Đây là dấu kết thúc exposition; nên có LF sau đó.

**Câu 4.** Counter `checkout_requests_total` trong OpenMetrics được mô tả bằng `# TYPE checkout_requests_total counter` giống legacy không?

**Đáp án:** Theo quy tắc OpenMetrics 1.0, metadata dùng tên family gốc `checkout_requests`, còn sample dùng hậu tố `_total`.

**Câu 5.** Timestamp explicit `1700000000` có cùng ý nghĩa trong hai text format không?

**Đáp án:** Không. Trong Prometheus text 0.0.4 nó là **mili giây** từ epoch; trong OpenMetrics 1.0 nó là **giây** từ epoch.

**Câu 6.** Nên làm gì khi exporter cũ không có Content-Type sau khi nâng Prometheus 3.x?

**Đáp án:** Sửa exporter trả Content-Type đúng. Có thể dùng `fallback_scrape_protocol: PrometheusText0.0.4` như biện pháp tương thích tạm thời **chỉ khi body thật sự là legacy text 0.0.4**, rồi loại bỏ fallback sau khi nâng cấp.

**Câu 7.** Đổi từ text 0.0.4 sang OpenMetrics có làm metric `request_id` cardinality cao trở nên rẻ không?

**Đáp án:** Không. Cardinality phụ thuộc vào tên metric và tập giá trị labels được ingest. Cần thiết kế labels đúng và giới hạn việc xuất các giá trị động tại nguồn.

## 10. Ghi nhớ cho vận hành

- **Prometheus text 0.0.4** và **OpenMetrics text 1.0.0** đều là định dạng **truyền metrics qua HTTP**, không phải hai hệ quản trị TSDB hay hai ngôn ngữ truy vấn.
- `Accept` cho biết **định dạng Prometheus có thể nhận**; `Content-Type` cho biết **định dạng exporter thực sự gửi**. `Content-Encoding` phục vụ nén, không phải chọn protocol metrics.
- Legacy text có `# HELP`, `# TYPE`, sample và timestamp **mili giây** nếu được khai báo. OpenMetrics dùng `# UNIT` khi có đơn vị, dấu kết thúc **`# EOF`**, và timestamp **giây**.
- Đối với **Counter OpenMetrics 1.0**, metadata khai báo family không có hậu tố `_total`, còn sample mang hậu tố `_total`.
- **Prometheus 3.x kiểm tra Content-Type chặt hơn**; `fallback_scrape_protocol` chỉ nên là biện pháp tương thích tạm thời khi biết chắc định dạng thật.
- **Client library** nên chịu trách nhiệm format và negotiation; tự viết endpoint phải tuân thủ escape, nhóm metric, metadata, EOF và timestamp. Format đúng không thay thế được thiết kế nhãn có cardinality hợp lý.
- Xác minh **HTTP response → parser → scrape status → TSDB → PromQL → Grafana** theo thứ tự để tránh chẩn đoán nhầm một lỗi protocol thành lỗi dashboard.

## Tài liệu tham khảo

- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): mô tả Prometheus text, OpenMetrics, metadata, timestamp, histogram và Protobuf.
- [Prometheus — Scrape protocol content negotiation](https://prometheus.io/docs/instrumenting/content_negotiation/): quy tắc `Accept`, `Content-Type`, quality values và protocol negotiation.
- [OpenMetrics specification 1.0](https://github.com/prometheus/OpenMetrics/blob/main/specification/OpenMetrics.md): quy tắc MetricFamily, đơn vị, timestamp, exemplar, UTF-8 và `# EOF`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_protocols`, `fallback_scrape_protocol` và các tùy chọn scrape.
- [Prometheus — Migration to 3.0](https://prometheus.io/docs/prometheus/latest/migration/): thay đổi khi thiếu Content-Type, tương thích với exporter cũ.
- [Prometheus — UTF-8 name escaping schemes](https://prometheus.io/docs/instrumenting/escaping_schemes/): tham số `escaping` và các cách biểu diễn tên metrics.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check metrics` và `check config`.
