# Dùng exemplar để đi từ điểm metric đến trace đại diện

## 1. Mục tiêu bài học

Trong chương **Liên kết tín hiệu** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp người vận hành quan sát metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Metrics cho biết xu hướng và mức độ của một vấn đề; traces cho thấy đường đi chi tiết của một request. **Exemplar** nối hai góc nhìn này bằng cách gắn một trace ID đại diện với một phép đo cụ thể trong một khoảng thời gian.

Khi biểu đồ latency tăng, người vận hành thường phải mở Explore, tìm trace theo service và time range, rồi thử nhiều kết quả để tìm request chậm. Exemplar giúp rút ngắn bước này: trên một điểm metric, Grafana hiển thị dấu sao; người dùng mở exemplar, đọc trace ID và truy vấn trace tương ứng trong Tempo.

Sau bài học, người học có thể:

1. Giải thích exemplar là gì và vì sao nó tạo liên kết giữa metric sample và trace.
2. Phân biệt exemplar metadata với labels của time series và với trace ID nằm trong log.
3. Xác định metric type và phép đo phù hợp để gắn exemplar, đặc biệt là histogram latency và counter.
4. Instrument ứng dụng để phát exemplar chứa trace ID theo định dạng OpenMetrics.
5. Phân biệt hai đường dữ liệu: ứng dụng phát exemplar trực tiếp và Tempo metrics-generator tạo exemplar từ spans.
6. Cấu hình lưu trữ exemplar ở Prometheus hoặc chuyển tiếp qua Grafana Alloy/remote_write.
7. Cấu hình Prometheus data source trong Grafana để liên kết exemplar với Tempo.
8. Bật exemplar trên Time series panel/Explore, đọc dấu sao và mở trace đại diện.
9. Chẩn đoán lỗi không thấy exemplar, link mở 404 hoặc trace không có trong Tempo.
10. Hiểu giới hạn do sampling, retention, buffer, time range và quyền truy cập.

> **Phạm vi:** metric names, labels, trace IDs và cấu hình trong bài là ví dụ. Chúng chỉ hoạt động khi ứng dụng/exporter, Prometheus-compatible backend, Tempo và Grafana đã được cấu hình tương ứng. Tên trường trace ID phải khớp với dữ liệu exemplar thực tế; không mặc định mọi pipeline đều dùng cùng một tên.

## 2. Exemplar là gì?

**Exemplar** là một mẫu đại diện gắn với một phép đo đã được tổng hợp trong metric. Nó thường chứa:

- Giá trị đo cụ thể, ví dụ duration của một request.
- Thời điểm của phép đo.
- Một tập nhãn exemplar (exemplar labels), thường có trace ID.

Exemplar giúp chuyển từ góc nhìn tổng hợp sang một sự kiện cụ thể. Ví dụ histogram latency cho biết p95 của checkout tăng lên; một exemplar có thể chỉ ra trace của một request mất 2,4 giây trong khoảng đó.

### 2.1. Metrics, exemplar và trace trả lời các câu hỏi khác nhau

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Metric time series | Điều gì đang thay đổi và mức độ ra sao? | p95 latency checkout tăng từ 200 ms lên 900 ms |
| Exemplar | Có phép đo cụ thể nào đại diện cho điểm dữ liệu này? | Một observation latency 2,4 s kèm trace ID |
| Trace | Request đó đi qua những service/span nào và mất thời gian ở đâu? | checkout → payment API → database |

Exemplar không thay thế trace store và không lưu toàn bộ trace. Nó chỉ cung cấp tham chiếu để mở một trace đại diện đã được lưu ở backend tracing.

### 2.2. Sơ đồ liên kết

~~~mermaid
flowchart LR
    A[Request đi qua ứng dụng] --> B[Ứng dụng tạo trace]
    A --> C[Metric observation]
    B --> D[Trace ID]
    D --> E[Exemplar metadata]
    C --> F[Counter / Histogram]
    E --> F
    F --> G[Prometheus-compatible backend]
    G --> H[Grafana Time series]
    H --> I[Exemplar star]
    I --> J[Query with Tempo]
    J --> K[Trace và spans chi tiết]
~~~

Một exemplar liên kết một metric observation với trace ID; Grafana dùng cấu hình data source để biết trace ID đó cần được mở ở tracing backend nào.

## 3. Exemplar khác metric labels như thế nào?

Đây là điểm thiết kế quan trọng. **Trace ID không nên trở thành label thông thường của time series.**

| Thuộc tính | Time series labels | Exemplar labels |
|---|---|---|
| Gắn với | Toàn bộ series | Một observation/sample đại diện |
| Mục đích | Phân biệt và lọc series | Tham chiếu tới một sự kiện/trace cụ thể |
| Cardinality | Cần thấp và ổn định | Có thể chứa trace ID có giá trị gần như duy nhất |
| Ví dụ | service=checkout, route=/checkout | traceID=4bf92f... |
| Tác động | Tạo thêm series khi có tổ hợp mới | Không tạo series mới chỉ vì trace ID thay đổi |

Nếu thêm trace_id vào labels của histogram, mỗi request có thể tạo một time series riêng. Cardinality sẽ tăng rất nhanh, làm tăng chi phí bộ nhớ, index, ingest và query.

Thay vào đó, metric giữ labels ổn định như service, route, method; exemplar gắn trace ID riêng với một observation.

### 3.1. Ví dụ cấu trúc dữ liệu

Metric series:

~~~text
http_server_request_duration_seconds_bucket{
  service="checkout",
  route="/checkout",
  le="0.5"
}
~~~

Exemplar của một observation có thể chứa:

~~~text
traceID="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

Trace ID thuộc metadata exemplar, không phải một label dùng để tạo series histogram mới. Tên field có thể là traceID, trace_id hoặc tên do instrumentation/generator cấu hình; Grafana phải được cấu hình trùng tên đó.

## 4. Khi nào nên dùng exemplar?

Exemplar đặc biệt hữu ích khi dashboard đã chỉ ra một điểm bất thường và người vận hành cần mở trace đại diện.

| Tình huống | Metric phù hợp | Trace cần mở để điều tra |
|---|---|---|
| Latency p95/p99 tăng | Histogram request duration | Request chậm, spans có duration lớn |
| Error rate tăng | Counter lỗi hoặc request counter có exemplar | Request lỗi, exception và dependency |
| Database query chậm | Histogram query duration | Trace có database/client span chậm |
| RPC timeout | Counter timeout hoặc histogram RPC duration | Trace có client/server spans liên quan |
| Queue processing kéo dài | Histogram job duration | Trace của một job xử lý lâu |

Exemplar là **điểm bắt đầu điều tra**. Nó không tự xác định nguyên nhân, không chứng minh mọi request đều bị ảnh hưởng và không đại diện cho toàn bộ population.

### 4.1. Ưu tiên histogram cho latency

Histogram ghi nhận phân bố các observations. Mỗi lần observe có thể gắn exemplar với trace ID tương ứng. Khi một histogram panel cho thấy vùng latency bất thường, exemplar giúp mở trace của một observation cụ thể.

Counter cũng có thể mang exemplar, ví dụ một lần tăng error counter gắn với trace của request gây lỗi. Tuy nhiên, với câu hỏi phân bố latency, histogram thường cung cấp góc nhìn hữu ích hơn.

## 5. Điều kiện cần có trong hệ thống

Để đi từ điểm metric đến trace đại diện, toàn bộ đường dữ liệu cần hoạt động:

1. Ứng dụng tạo trace và lấy được trace ID của request hiện tại.
2. Ứng dụng hoặc metrics-generator gắn trace ID vào exemplar của metric observation.
3. Metrics được xuất theo OpenMetrics khi dùng đường instrumentation trực tiếp.
4. Prometheus-compatible backend nhận và lưu exemplar.
5. Grafana Prometheus data source đọc được exemplar.
6. Grafana cấu hình exemplar destination trỏ tới đúng Tempo data source.
7. Trace tương ứng đã được ingest và còn trong retention của Tempo.
8. Người dùng có quyền truy cập metrics và trace backend.

Nếu thiếu một mắt xích, biểu đồ vẫn có thể hiển thị metric bình thường nhưng không có exemplar hoặc không mở được trace.

### 5.1. Hỗ trợ data source

Grafana hiển thị exemplar thông qua **Prometheus data source**. Backend phía sau phải hỗ trợ API exemplar; khả năng cụ thể phụ thuộc loại backend và phiên bản. Ví dụ tài liệu Grafana hiện hành nêu Prometheus 2.26+ và Mimir có hỗ trợ, trong khi Thanos/Cortex trong capability matrix không hỗ trợ tính năng này.

Không giả định mọi data source tương thích PromQL đều có exemplar. Kiểm tra capability của backend và phiên bản đang triển khai trước khi cấu hình dashboard.

## 6. Hai cách tạo exemplar

Có hai đường triển khai phổ biến. Chọn một đường phù hợp với kiến trúc hiện có; không nhầm cấu hình của chúng.

### 6.1. Đường A — Ứng dụng phát exemplar trực tiếp

Ứng dụng lấy trace ID từ context của request, sau đó gắn ID vào observation của counter hoặc histogram. Metrics endpoint xuất dữ liệu theo OpenMetrics; Prometheus scrape và lưu exemplar.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[OpenTelemetry / tracing SDK]
    B --> C[Trace ID trong request context]
    A --> D[Prometheus client metric observation]
    C --> D
    D --> E[OpenMetrics exposition]
    E --> F[Prometheus scrape]
    F --> G[Exemplar storage]
    G --> H[Grafana]
    H --> I[Tempo trace link]
~~~

Ví dụ Python với Prometheus client (minh họa API; cần dùng phiên bản client hỗ trợ exemplars):

~~~python
from prometheus_client import Histogram

request_duration = Histogram(
    "http_server_request_duration_seconds",
    "HTTP server request duration in seconds",
    ["service", "route"],
)

def record_request(duration_seconds, trace_id):
    request_duration.labels(
        service="checkout",
        route="/checkout",
    ).observe(
        duration_seconds,
        {"trace_id": trace_id},
    )
~~~

Trong ứng dụng thực tế, trace_id phải lấy từ span context đang hoạt động của chính request, không dùng ID giả hoặc một giá trị cố định. Metric client phải thực sự xuất exemplar qua OpenMetrics; gọi API observe với exemplar không có nghĩa mọi format exposition đều truyền nó.

### 6.2. Đường B — Tempo metrics-generator tạo exemplar

Tempo metrics-generator xử lý spans khi chúng được ingest, tạo span metrics và gắn trace ID vào exemplar. Sau đó metrics-generator remote-write metrics kèm exemplars tới Prometheus-compatible backend.

~~~mermaid
flowchart TD
    A[Ứng dụng phát spans] --> B[Tempo]
    B --> C[Metrics-generator]
    C --> D[Span metrics + exemplar trace ID]
    D --> E[Remote write<br/>send_exemplars=true]
    E --> F[Prometheus / Mimir]
    F --> G[Grafana Prometheus datasource]
    G --> H[Tempo trace destination]
~~~

Ví dụ cấu hình tối thiểu về mặt ý nghĩa:

~~~yaml
metrics_generator:
  storage:
    path: /var/tempo/generator/wal
    remote_write:
      - url: http://prometheus:9090/api/v1/write
        send_exemplars: true

overrides:
  defaults:
    metrics_generator:
      processors:
        - span-metrics
~~~

Đây là cấu hình minh họa cần điều chỉnh theo deployment. Prometheus nhận remote write phải bật endpoint remote-write receiver theo phiên bản/cấu hình, và Tempo metrics-generator phải được triển khai, cấp quyền và cấu hình remote write phù hợp.

### 6.3. So sánh hai đường

| Tiêu chí | Ứng dụng phát exemplar | Tempo metrics-generator |
|---|---|---|
| Nơi tạo exemplar | Trong code/instrumentation ứng dụng | Khi Tempo xử lý spans |
| Trace ID lấy từ | Context của request/span | Trace ID của span được ingest |
| Metric | Counter/histogram do ứng dụng tạo | Span metrics/service graph metrics |
| Đích metrics | Prometheus scrape hoặc Alloy remote write | Prometheus-compatible remote write |
| Thay đổi ứng dụng | Cần instrument metric client | Có thể giảm thay đổi metric instrumentation nếu đã có spans |
| Kiểm soát dimensions | Ở metric instrumentation | Trong metrics-generator processors/dimensions |
| Lưu ý | Cần OpenMetrics và exemplar-capable client | Cần bật processor và send_exemplars |

Không cần tạo exemplar từ cả hai đường cho cùng một phép đo nếu điều đó không có mục đích rõ ràng. Chọn nguồn metric chính để tránh hai panel có semantics khác nhau nhưng cùng tên gọi.

## 7. Bật exemplar storage trong Prometheus

Với Prometheus tự quản lý, cần bật tính năng exemplar storage theo phiên bản.

### 7.1. Feature flag

Ví dụ tham số khởi chạy:

~~~bash
--enable-feature=exemplar-storage
~~~

Prometheus documentation hiện hành mô tả exemplar storage bằng một circular buffer có kích thước cố định, lưu exemplars cho các series. Cấu hình storage.exemplars.max_exemplars điều khiển dung lượng buffer; giá trị mặc định tài liệu nêu là 100.000 exemplars.

Exemplar storage có giới hạn dung lượng, không phải kho lưu trace lâu dài. Exemplar có thể bị thay thế khi buffer đầy; thời gian tồn tại phụ thuộc volume và cấu hình. Trace gốc vẫn được lưu ở Tempo theo retention riêng.

### 7.2. OpenMetrics exposition

Exemplar được truyền qua OpenMetrics exposition. Khi scrape trực tiếp từ ứng dụng:

- Client library phải hỗ trợ exemplar.
- Endpoint phải xuất OpenMetrics, không chỉ Prometheus text format thông thường.
- Prometheus phải được bật exemplar storage.
- Scrape phải thành công và sample phải chứa exemplar.

Có thể kiểm tra endpoint bằng content negotiation:

~~~bash
curl -H "Accept: application/openmetrics-text" \
  http://application:8080/metrics
~~~

Tìm phần exemplar trong output của metric cần kiểm tra và xác nhận có field trace ID. Không đưa URL/host production hoặc dữ liệu nhạy cảm vào log kiểm tra được chia sẻ rộng rãi.

### 7.3. Nếu dùng Grafana Alloy

Alloy có thể scrape metrics có exemplar rồi remote-write tới backend. Với prometheus.remote_write, cần bật send_exemplars = true ở endpoint:

~~~river
prometheus.remote_write "default" {
  endpoint {
    url            = "https://prometheus.example.invalid/api/prom/push"
    send_exemplars = true
  }
}
~~~

URL trên chỉ là ví dụ. Dùng endpoint và authentication do tổ chức cấp; không ghi credential thật trong file dashboard hoặc tài liệu học tập.

Grafana documentation lưu ý Alloy không cần feature flag exemplar-storage như Prometheus server. Tuy vậy, phải xác minh Alloy thực sự scrape được exemplar và remote-write endpoint chấp nhận chúng.

### 7.4. Kiểm tra trạng thái chuyển tiếp

Khi cần xác minh Alloy có gửi exemplars, có thể theo dõi các metrics nội bộ liên quan đến exemplar như:

- prometheus_remote_write_wal_exemplars_appended_total
- prometheus_remote_storage_exemplars_in_total

Tên metric và khả năng có mặt phụ thuộc phiên bản/component. Giá trị tăng cho thấy exemplar được xử lý ở bước tương ứng; vẫn cần xác minh backend nhận và Grafana đọc được.

## 8. Cấu hình exemplar destination trong Grafana

Grafana cần biết exemplar trace ID phải mở ở tracing data source nào và tên field chứa ID là gì.

### 8.1. Chuẩn bị hai data sources

Cần cấu hình:

- **Prometheus data source:** truy vấn metric và exemplar.
- **Tempo data source:** truy vấn trace theo trace ID.

Hai nguồn phải trỏ đúng môi trường/tenant. Nếu Prometheus production nhưng Tempo staging, link có thể mở sai hoặc trả 404.

### 8.2. Cấu hình Prometheus data source

1. Mở **Connections → Data sources**.
2. Chọn Prometheus data source đang dùng cho dashboard.
3. Tìm phần **Exemplars** trong Settings.
4. Chọn nút **+** để thêm exemplar destination.
5. Bật **Internal link** nếu trace được lưu trong một Grafana data source.
6. Chọn Tempo data source ở mục **Data source**.
7. Điền **Label name** trùng với tên field trace ID trong exemplar labels.
8. Có thể đặt **URL label** để đổi chữ hiển thị của link.
9. Chọn **Save & test** hoặc lưu data source theo quyền quản trị.

Nếu bỏ chọn Internal link, có thể cấu hình URL bên ngoài cho tracing backend. Khi dùng external URL, phải tạo link an toàn và ánh xạ trace ID đúng cách; không nối credential hoặc raw user input vào URL.

### 8.3. Label name phải khớp chính xác

Ví dụ:

| Exemplar labels thực tế | Label name trong Grafana |
|---|---|
| traceID="..." | traceID |
| trace_id="..." | trace_id |
| traceid="..." | traceid |

Tempo metrics-generator mặc định có thể dùng tên traceID; OpenTelemetry hoặc instrumentation trực tiếp có thể dùng trace_id. Đừng chọn theo phỏng đoán. Xem exemplar labels trong dữ liệu thực tế rồi cấu hình đúng.

### 8.4. Data source được provision

Nếu Prometheus data source được provision bằng YAML/Terraform, một số trường cấu hình có thể chỉ đọc trong UI. Khi đó, cập nhật cấu hình provisioning theo quy trình quản trị thay vì cố sửa từ giao diện.

Ví dụ cấu hình datasource ở dạng rút gọn:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    url: http://prometheus:9090
    jsonData:
      exemplarTraceIdDestinations:
        - datasourceUid: tempo_uid
          name: traceID
~~~

tempo_uid là UID của Tempo data source trong Grafana, không phải URL và không phải trace ID. Thay bằng UID thật của môi trường triển khai.

## 9. Hiển thị exemplar trên Grafana Time series

Exemplar được hiển thị cạnh metric data point trong **Time series** visualization. Grafana dùng một dấu sao nổi bật để đánh dấu vị trí có exemplar.

### 9.1. Tạo panel

1. Mở dashboard và thêm panel.
2. Chọn Prometheus data source.
3. Viết PromQL query cho metric có exemplar.
4. Chọn visualization **Time series**.
5. Mở phần query/panel options và bật **Exemplars** nếu tùy chọn xuất hiện.
6. Chọn query type **Range**; exemplar không được trả về với Instant query type.
7. Chọn time range bao phủ thời điểm metric observations đã phát exemplar.
8. Lưu panel và xác nhận dấu sao xuất hiện trên biểu đồ.

Không dùng legacy Graph panel cho luồng này; tài liệu Grafana hiện hành yêu cầu Time series panel.

### 9.2. Ví dụ truy vấn latency

Giả sử ứng dụng xuất histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout",
      environment="prod"
    }[5m])
  )
)
~~~

Query trên tính p95 latency theo service/environment. Exemplar được gắn với observations của histogram; Grafana hiển thị các exemplar tương ứng nếu backend trả về chúng trong query range và panel bật hiển thị.

Lưu ý: exemplar gắn với observation/bucket data, không phải mọi điểm p95 tổng hợp đều có exemplar riêng. Dấu sao có thể xuất hiện tại vị trí thời gian của exemplar chứ không nhất thiết tại mọi điểm dữ liệu.

### 9.3. Đọc exemplar trên biểu đồ

1. Tìm dấu sao trên Time series.
2. Di chuột lên dấu sao để xem exemplar details.
3. Đọc key/value chứa trace ID, ví dụ traceID.
4. Chọn nút **Query with Tempo** (tên hiển thị phụ thuộc data source).
5. Grafana mở trace details trong Explore/trace view.

Nếu một điểm có nhiều exemplars, UI có thể hiển thị nhiều giá trị hoặc danh sách tùy phiên bản và backend.

## 10. Từ exemplar tới trace trong Tempo

Sau khi chọn exemplar, Grafana dùng trace ID để truy vấn Tempo data source đã cấu hình.

### 10.1. Đọc trace

Trong trace view, người vận hành có thể:

- Xem trace ID và thời gian bắt đầu.
- Quan sát toàn bộ spans theo dạng timeline.
- Mở rộng parent/child spans.
- So sánh duration giữa các service.
- Kiểm tra span status, events và attributes.
- Xác định span nào chiếm phần lớn latency.

### 10.2. Ví dụ điều tra request chậm

Metric cho thấy p95 checkout tăng từ 250 ms lên 1,4 s. Exemplar mở trace đại diện:

| Span | Service | Duration | Nhận xét |
|---|---|---:|---|
| POST /checkout | checkout | 1.400 ms | Server span tổng |
| authorize payment | checkout | 1.250 ms | Child span chiếm phần lớn thời gian |
| POST /authorize | payment-provider | 1.180 ms | Downstream chậm |
| SELECT payment_status | database | 12 ms | Không phải phần chậm chính |

Trace này gợi ý payment provider có thể là điểm nghẽn. Tuy nhiên cần xem thêm traces, logs và metrics của dependency trước khi kết luận nguyên nhân cho toàn bộ sự cố.

### 10.3. Đi từ trace về metrics

Luồng exemplar trong bài là **metric → trace**. Grafana cũng hỗ trợ chiều ngược lại qua **Trace to metrics**: từ span trong trace mở truy vấn metrics đã có ở Prometheus-compatible data source. Trace to metrics không đòi hỏi Tempo metrics-generator; nó cần metric tương ứng đã tồn tại và được cấu hình.

Hai chiều kết hợp giúp:

- Metrics → exemplar → trace để tìm request đại diện.
- Trace → metrics để xem xu hướng/tài nguyên quanh service hoặc span.

## 11. Exemplar từ Tempo metrics-generator

Nếu dùng Tempo metrics-generator, exemplar có thể được tạo từ spans và chuyển tới Prometheus-compatible backend.

### 11.1. Điều kiện

- Metrics-generator target đã triển khai và đang chạy.
- Có remote_write endpoint như Prometheus, Mimir hoặc Grafana Cloud Metrics.
- Ít nhất một processor được bật, ví dụ span-metrics.
- send_exemplars: true ở remote_write endpoint.
- Backend nhận được exemplars và Grafana Prometheus data source có thể đọc chúng.

Metrics-generator chỉ tạo metrics từ spans khi chúng được ingest sau khi processor được bật. Nó không backfill metrics cho trace đã ingest trước đó.

### 11.2. Chú ý về span metrics

Metrics-generator có thể tạo metric như:

- traces_spanmetrics_calls_total
- traces_spanmetrics_latency
- traces_spanmetrics_size_total

Tên metric, labels và histogram schema phụ thuộc phiên bản/cấu hình processor. Trước khi viết PromQL, kiểm tra metric thực tế trong Prometheus và xác định dimension được bật.

### 11.3. Chú ý về exemplar và tail sampling

Exemplar có thể được tạo khi metrics-generator xử lý spans, trong khi tail sampling quyết định lưu hay loại trace ở một bước khác. Vì vậy, exemplar có thể tham chiếu tới trace ID mà Tempo không còn lưu, dẫn tới link trả 404.

Đây không nhất thiết là lỗi cấu hình link. Kiểm tra sampling policy, thời gian ra quyết định, retention và việc trace có được giữ trong Tempo hay không.

## 12. Giới hạn và điều cần hiểu đúng

| Giới hạn | Ý nghĩa thực tế |
|---|---|
| Exemplar chỉ là mẫu đại diện | Không phải mọi observation đều có trace ID |
| Buffer có giới hạn | Exemplar cũ có thể bị thay thế khi buffer đầy |
| Trace retention độc lập | Metric/exemplar còn nhưng trace đã hết hạn vẫn có thể không mở được |
| Sampling | Trace tham chiếu có thể bị loại bởi head/tail sampling |
| Không có trace context | Metric observation không thể gắn trace ID đúng nếu ứng dụng không có context |
| Không phải mọi backend hỗ trợ | Prometheus-compatible không đồng nghĩa có exemplar API |
| Time range không khớp | Query có thể không lấy được exemplar ngoài khoảng truy vấn |
| High-cardinality metadata | Trace ID phải nằm trong exemplar metadata, không phải time-series labels |
| Exemplars không thay alerting | Cảnh báo vẫn cần metric/rule/alerting pipeline riêng |

### 12.1. Exemplar không phải danh sách trace đầy đủ

Nếu histogram nhận 100.000 observations nhưng chỉ có một số observations gắn exemplar, các exemplar là ví dụ được chọn, không phải toàn bộ request. Dùng chúng để mở trace đại diện và tiếp tục tìm kiếm theo service/time/status nếu cần thêm mẫu.

### 12.2. Exemplar không phải trace retention

Prometheus lưu exemplar trong buffer riêng; Tempo lưu trace spans theo retention và storage của Tempo. Hai vòng đời này độc lập. Tăng exemplar buffer không kéo dài retention của Tempo, và tăng Tempo retention không bảo đảm Prometheus vẫn giữ exemplar tương ứng.

### 12.3. Exemplar trong TraceQL metrics là cơ chế khác

Tempo TraceQL metrics cũng có thể trả exemplars cho range queries, tùy cấu hình query frontend như query_frontend.metrics.max_exemplars hoặc query hints. Đây là exemplar được trả từ TraceQL metrics query; nó khác luồng exemplar gắn với Prometheus metric sample và cấu hình Prometheus data source trong bài này.

## 13. Bảo mật và quản trị trace IDs

Trace ID không phải password hay bearer token, nhưng có thể cho phép người có quyền truy cập tìm thấy trace và metadata nội bộ. Vì vậy:

- Không dùng trace ID làm metric label thông thường.
- Không đưa trace ID vào dashboard title hoặc public URL.
- Giới hạn quyền đọc Tempo và Prometheus theo tenant/role.
- Không chia sẻ screenshot có trace details ngoài phạm vi cho phép.
- Kiểm tra data source UID, authentication và tenant khi cấu hình link.
- Không đưa credentials vào exemplar labels hoặc custom URL.

Exemplar labels nên chỉ chứa định danh cần thiết để tìm trace. Tránh đưa email, customer ID, raw URL hoặc thông tin cá nhân vào exemplar metadata.

## 14. Lab: từ histogram exemplar tới trace trong Tempo

### 14.1. Điều kiện lab

Cần:

- Grafana có Prometheus data source và Tempo data source.
- Prometheus/Mimir nhận exemplar hoặc Tempo metrics-generator remote-write exemplars.
- Ứng dụng demo phát trace và histogram exemplar, hoặc metrics-generator đã tạo span metrics exemplars.
- Time series panel và quyền Explore.

Nếu chưa có exemplar trong môi trường, có thể làm bước cấu hình với dữ liệu giả lập; không giả định trace link sẽ hoạt động nếu backend chưa ingest trace thật.

### 14.2. Bước 1 — Xác minh exemplar có được phát ra

Với đường ứng dụng trực tiếp:

1. Tạo một request demo có active trace context.
2. Ghi nhận trace ID từ context.
3. Quan sát metrics endpoint bằng OpenMetrics content negotiation.
4. Kiểm tra histogram/counter có exemplar label chứa trace ID.
5. Xác nhận Prometheus scrape target thành công.

Với đường Tempo metrics-generator:

1. Gửi trace demo vào Tempo.
2. Kiểm tra span-metrics processor đã bật.
3. Xác nhận remote_write endpoint bật send_exemplars.
4. Kiểm tra metric và exemplar ở backend metrics.

### 14.3. Bước 2 — Bật exemplar storage và remote write

Nếu dùng Prometheus trực tiếp, kiểm tra feature flag exemplar storage và cấu hình buffer. Nếu dùng Alloy, xác nhận exemplar được scrape và send_exemplars = true được đặt ở đúng endpoint. Nếu dùng Tempo metrics-generator, xác nhận send_exemplars: true trong remote_write.

### 14.4. Bước 3 — Cấu hình Grafana data source

1. Mở Prometheus data source.
2. Thêm exemplar destination.
3. Bật Internal link.
4. Chọn Tempo data source.
5. Điền Label name đúng với exemplar labels, ví dụ traceID.
6. Lưu cấu hình và kiểm tra quyền truy cập.

### 14.5. Bước 4 — Tạo Time series panel

Dùng query histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
~~~

Bật Exemplars trong query/panel options, chọn Time series visualization và time range có observations. Xác nhận dấu sao xuất hiện.

### 14.6. Bước 5 — Mở trace

1. Di chuột lên exemplar star.
2. Xác nhận trace ID được hiển thị.
3. Chọn **Query with Tempo**.
4. Đọc trace timeline và spans.
5. Kiểm tra trace ID, service, start time và duration có khớp request demo không.

### 14.7. Bước 6 — Ghi nhận kết quả

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Metrics endpoint | Có exemplar trace ID |
| Prometheus/metrics backend | Query trả metric và exemplar |
| Grafana Time series | Hiển thị exemplar star |
| Exemplar details | Có đúng trace ID |
| Tempo link | Mở đúng trace |
| Trace details | Có spans và service tương ứng |

**Điều kiện hoàn thành:** từ một điểm metric có exemplar, người học mở được trace đại diện và chỉ ra span có liên quan đến giá trị metric bất thường.

## 15. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Metric có dữ liệu nhưng không có exemplar | Ứng dụng không gắn exemplar hoặc exporter không xuất OpenMetrics | Kiểm tra metrics endpoint và client library |
| Prometheus scrape được metric nhưng không lưu exemplar | Chưa bật exemplar storage hoặc backend không hỗ trợ | Kiểm tra feature flag/version và capability |
| Alloy gửi metrics nhưng không có exemplar | Chưa scrape exemplar hoặc send_exemplars tắt | Kiểm tra Alloy component và internal metrics |
| Tempo span metrics có nhưng không có exemplar | Metrics-generator processor/remote_write chưa cấu hình đúng | Kiểm tra processors và send_exemplars |
| Exemplar xuất hiện nhưng không có Query with Tempo | Chưa cấu hình exemplar destination hoặc label name sai | Kiểm tra Prometheus datasource → Exemplars |
| Link mở sai trace backend | Chọn sai Tempo data source UID | Kiểm tra internal link destination |
| Link trả 404 | Trace không được lưu, bị tail-sampled hoặc hết retention | Tìm trace ID trực tiếp trong Tempo và kiểm tra sampling |
| Exemplar star không xuất hiện trên dashboard | Panel không phải Time series hoặc Exemplars bị tắt | Kiểm tra visualization và query options |
| Exemplar không xuất hiện với Instant query | Prometheus exemplar query chỉ hỗ trợ Range query trong Grafana | Chuyển query type sang Range và kiểm tra lại time range |
| Explore có exemplar nhưng dashboard không có | Cấu hình panel/query khác hoặc time range khác | So sánh datasource, query và thời gian |
| Chỉ một số observations có exemplar | Instrumentation chỉ gắn exemplar cho một số mẫu | Kiểm tra exemplar sampling/reservoir và client library |
| Trace ID không được nhận diện | Label name không khớp traceID/trace_id | Xem exemplar labels thực tế |
| Trace mở được nhưng sai tenant | Prometheus và Tempo dùng tenant khác nhau | Kiểm tra datasource headers/tenant mapping |
| Link chậm | Tempo query/storage hoặc mạng chậm | Kiểm tra Tempo health, backend và query latency |
| Exemplar cũ biến mất | Buffer có giới hạn hoặc backend retention | Kiểm tra exemplar buffer và time range |

### 15.1. Trình tự chẩn đoán

~~~mermaid
flowchart TD
    A[Không mở được trace từ metric] --> B{Có exemplar trên metrics endpoint?}
    B -->|Không| C[Kiểm tra instrumentation / OpenMetrics]
    B -->|Có| D{Backend lưu exemplar?}
    D -->|Không| E[Kiểm tra feature flag / remote_write]
    D -->|Có| F{Grafana hiển thị star?}
    F -->|Không| G[Kiểm tra datasource, panel và query options]
    F -->|Có| H{Query with Tempo hoạt động?}
    H -->|Không| I[Kiểm tra label name, Tempo UID, tenant]
    H -->|Có nhưng 404| J[Kiểm tra sampling, retention và trace ingest]
    H -->|Có| K[Đọc trace và spans]
~~~

## 16. Bài tập tự kiểm tra

### Bài tập A — Exemplar khác label thế nào?

Một nhóm thêm trace ID vào label trace_id của histogram để có thể tìm request. Hệ quả?

**Đáp án:** mỗi trace ID có thể tạo series mới, làm cardinality tăng mạnh. Trace ID nên nằm trong exemplar labels gắn với observation, còn metric series giữ labels ổn định như service/route.

### Bài tập B — Vì sao cần OpenMetrics?

Ứng dụng đã gọi API observe có exemplar nhưng Prometheus không thấy exemplar.

**Đáp án định hướng:** kiểm tra client library có hỗ trợ exemplar, endpoint có xuất OpenMetrics hay chỉ Prometheus text format, Prometheus có bật exemplar storage và scrape có thành công không.

### Bài tập C — Grafana không có Query with Tempo

Time series có dấu sao và trace ID, nhưng không có nút Query with Tempo. Hãy nêu các kiểm tra.

**Đáp án:** Prometheus datasource phải có exemplar destination; bật Internal link; chọn đúng Tempo datasource; Label name phải khớp field trace ID; người dùng phải có quyền truy cập.

### Bài tập D — Link Tempo trả 404

Trace ID trong exemplar có vẻ hợp lệ nhưng Tempo không tìm thấy trace.

**Đáp án định hướng:** kiểm tra trace có được ingest không, tenant, retention, tail sampling và data source UID. Với Tempo metrics-generator, exemplar có thể được tạo trước khi tail sampling quyết định giữ trace.

### Bài tập E — Có phải mọi request đều có exemplar?

Một histogram có 50.000 observations nhưng chỉ hiển thị một số exemplar.

**Đáp án:** không nhất thiết mọi observation đều có exemplar. Exemplar là mẫu đại diện và số lượng còn phụ thuộc instrumentation/client sampling, storage buffer, query range và backend.

### Bài tập F — Nên chọn đường nào?

Ứng dụng chưa có metric client nhưng đã gửi spans vào Tempo. Nhóm muốn tạo span metrics kèm exemplar.

**Đáp án định hướng:** cân nhắc Tempo metrics-generator với span-metrics processor và remote_write bật send_exemplars: true; kiểm tra Prometheus-compatible receiver và Grafana datasource.

### Bài tập G — Vì sao dashboard không nên dùng Graph panel cũ?

Metric có exemplar nhưng dashboard dùng legacy Graph visualization.

**Đáp án:** exemplar display hiện hành yêu cầu Time series panel. Chuyển panel sang Time series và bật Exemplars trong query/panel options.

### Bài tập H — Exemplar có thay thế alert không?

Một panel có exemplar star. Có thể coi đó là alert khi latency tăng không?

**Đáp án:** không. Exemplar là liên kết điều tra từ sample đến trace; alert cần rule/condition, evaluation, notification và quy trình phản ứng riêng.

### Checklist hoàn thành

- [ ] Giải thích exemplar và vai trò nối metrics với traces.
- [ ] Phân biệt exemplar labels với time-series labels.
- [ ] Chọn metric counter/histogram phù hợp.
- [ ] Biết điều kiện OpenMetrics và exemplar-capable client library.
- [ ] Biết bật exemplar storage trong Prometheus.
- [ ] Biết cấu hình Alloy/Tempo metrics-generator remote_write.
- [ ] Cấu hình Prometheus datasource trỏ tới Tempo đúng label name.
- [ ] Bật Exemplars trong Time series panel.
- [ ] Mở trace qua Query with Tempo và đọc spans.
- [ ] Hiểu sampling, buffer, retention và tenant boundaries.
- [ ] Biết chẩn đoán lỗi không có star, link sai hoặc 404.

## 17. Tài liệu tham khảo chính thức

- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/).
- [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Grafana Cloud — Configure and use exemplars](https://grafana.com/docs/grafana-cloud/send-data/traces/configure/exemplars/).
- [Prometheus — Feature flags: exemplar storage](https://prometheus.io/docs/prometheus/latest/feature_flags/).
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).
- [Prometheus — Configuration: exemplar storage](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).
- [Prometheus Python client — Exemplars](https://prometheus.github.io/client_python/instrumenting/exemplars/).
- [Grafana Tempo — Metrics-generator configuration examples](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/configuration-examples/).
- [Grafana Tempo — Metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/).
- [Grafana — Configure trace to metrics correlation](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/configure-trace-to-metrics/).

**Ghi nhớ:** exemplar là một tham chiếu từ **metric observation tới trace đại diện**. Để sử dụng được, ứng dụng hoặc Tempo metrics-generator phải tạo exemplar, Prometheus-compatible backend phải lưu/chuyển tiếp nó, Grafana phải ánh xạ đúng trace ID tới Tempo, và trace phải còn tồn tại trong đúng tenant. Giữ trace ID trong exemplar metadata thay vì time-series labels; bật Exemplars trên Time series panel; khi thấy dấu sao, mở trace để kiểm chứng spans và tìm nguyên nhân. Exemplar rút ngắn đường điều tra, nhưng không đại diện cho mọi request và không thay thế trace retention, sampling policy hay alerting.
