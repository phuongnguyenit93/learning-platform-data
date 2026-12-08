# Service Performance Monitoring (SPM) và mục đích của tab Monitor

Jaeger chủ yếu giúp điều tra một request cụ thể bằng trace và span. Khi cần biết một service đang xử lý bao nhiêu request, tỷ lệ lỗi thay đổi ra sao hoặc độ trễ tăng ở operation nào, người vận hành cần một góc nhìn tổng hợp theo thời gian. **Service Performance Monitoring (SPM)** cung cấp góc nhìn này trong Jaeger thông qua tab **Monitor**.

SPM sử dụng các metrics được tạo từ span để mô tả hiệu năng dịch vụ. Mô hình thường dùng là RED:

- **Rate**: số request hoặc operation được xử lý trong một đơn vị thời gian.
- **Errors**: số lượng hoặc tỷ lệ request có lỗi.
- **Duration**: phân bố thời gian xử lý, thường quan sát qua histogram và các percentile.

Tab Monitor giúp bắt đầu điều tra từ service và operation có dấu hiệu bất thường. Người vận hành có thể nhận ra service có error rate tăng, operation có latency cao hoặc lưu lượng thay đổi, sau đó mở trace trong Jaeger để xem một số request đại diện và tìm span gây chậm hoặc lỗi.

SPM không thay thế trace, log, metrics hạ tầng hay hệ thống cảnh báo. Nó tạo một lớp tổng hợp hiệu năng ở cấp service từ dữ liệu tracing; trace vẫn cần thiết để phân tích từng request, còn Prometheus hoặc metrics backend vẫn chịu trách nhiệm lưu time series và cung cấp dữ liệu truy vấn.

## SPM khác gì việc xem một trace?

Trace mô tả một request cụ thể qua các service và thao tác. SPM tổng hợp nhiều span để trả lời câu hỏi về xu hướng của service trong một khoảng thời gian.

| Góc nhìn | Trace trong Jaeger | SPM / Monitor |
| --- | --- | --- |
| Đơn vị quan sát | Một trace và các span của nó | Một service, operation và khoảng thời gian |
| Mục đích | Điều tra đường đi, dependency, lỗi và latency của request cụ thể | Phát hiện service hoặc operation có hiệu năng bất thường |
| Dữ liệu chính | Span, parent-child, attributes, events, status và timestamp | Rate, error rate và duration histogram/percentile được suy ra từ span |
| Câu hỏi thường gặp | Request này chậm ở span nào? | Service nào đang chậm hoặc có tỷ lệ lỗi tăng? |
| Thành phần lưu trữ | Trace storage | Metrics backend, thường là Prometheus hoặc backend tương thích |
| Cách tiếp tục điều tra | Mở span detail, so sánh các nhánh và dependency | Chọn service/operation/time range rồi mở trace liên quan |

Ví dụ, một trace cho thấy request **POST /checkout** mất 1,8 giây vì lời gọi payment provider. Một trace khác có thể cho thấy cùng operation chạy bình thường. Chỉ nhìn hai trace riêng lẻ chưa đủ để biết sự cố có phổ biến hay không. SPM tổng hợp hàng nghìn span trong khoảng thời gian để cho thấy latency của operation đang tăng trên diện rộng hay chỉ xuất hiện ở một vài request.

## RED metrics được tạo từ span

SPM thường tập trung vào ba nhóm chỉ số:

| Chỉ số | Ý nghĩa | Ví dụ cách đọc |
| --- | --- | --- |
| Request rate | Số thao tác được quan sát mỗi giây hoặc theo khoảng thời gian | **checkout-api** nhận 250 request/giây |
| Error rate | Tỷ lệ hoặc số thao tác có trạng thái lỗi trong tổng số thao tác | **payment.authorize** có 3% span lỗi |
| Duration | Phân bố thời gian xử lý của thao tác | P95 của **inventory.reserve** tăng lên 900 ms |

Các metrics này thường được tính từ span:

- Mỗi span phù hợp đóng góp vào số lượng operation/call.
- Span có status hoặc thuộc tính thể hiện lỗi đóng góp vào nhóm error theo quy tắc của connector.
- Thời lượng span được ghi vào histogram để tính phân bố và percentile.

Việc phân loại lỗi phụ thuộc vào cách instrumentation đặt span status và semantic attributes. Nếu ứng dụng bắt exception rồi trả response thành công nhưng không ghi lại lỗi trên span, metrics tạo từ span có thể không phản ánh lỗi nghiệp vụ đó. Ngược lại, nếu một lần retry thất bại được ghi thành span ERROR nhưng operation cuối cùng thành công, error count theo span có thể khác với tỷ lệ request nghiệp vụ thất bại. Cần hiểu đơn vị đếm của metrics trước khi dùng nó làm SLO.

### Rate

Rate cho biết service hoặc operation đang nhận và xử lý bao nhiêu thao tác trong một khoảng thời gian. Nó hữu ích để phát hiện lưu lượng tăng/giảm, traffic bất thường hoặc một operation đột nhiên không còn hoạt động.

Rate từ span là số span được connector quan sát. Nếu một logical request tạo nhiều span cùng loại do retry, connector có thể đếm từng span attempt tùy cách instrumentation tạo span. Vì vậy, không mặc định mọi metric call đều bằng số request người dùng gửi vào hệ thống.

### Errors

Error metrics cho biết số lượng hoặc tỷ lệ span được phân loại là lỗi. Điều kiện có thể dựa trên span status, span kind hoặc thuộc tính được connector hỗ trợ. Nếu instrumentation không đánh dấu lỗi nhất quán, error rate sẽ không đáng tin cậy.

Khi phân tích error rate, cần phân biệt:

- Lỗi ở span CLIENT khi gọi dependency.
- Lỗi ở span SERVER khi xử lý request.
- Lỗi của từng retry attempt.
- Lỗi cuối cùng của logical operation hoặc request đầu vào.

Một request có thể tạo nhiều span ERROR. Nếu mục tiêu là tỷ lệ request nghiệp vụ thất bại, cần xác định span nào đại diện cho request đó và thiết kế metric phù hợp; không cộng mọi span lỗi rồi coi đó là số request thất bại.

### Duration và percentile

Duration histogram ghi nhận thời gian xử lý của span. Từ histogram, metrics backend có thể tính hoặc ước lượng các percentile như P50, P90, P95 và P99.

- **P50** thể hiện mức latency ở giữa phân bố.
- **P95** cho biết 95% quan sát có thời gian không vượt quá ngưỡng đó.
- **P99** giúp nhìn phần đuôi chậm, nhưng cần đủ mẫu và histogram phù hợp.

Percentile không phải giá trị trung bình. Một operation có P50 thấp nhưng P99 rất cao có thể có một nhóm request bị chậm nghiêm trọng. Ngược lại, khi lưu lượng ít, percentile có thể dao động mạnh vì số mẫu nhỏ.

Histogram buckets quyết định độ chi tiết của phân bố. Nếu các bucket quá thưa hoặc không bao phủ vùng latency cần quan sát, percentile sẽ kém chính xác. Hãy chọn bucket dựa trên latency thực tế và mục tiêu SLO, ví dụ các mốc từ vài mili giây đến vài giây tùy loại service.

## Kiến trúc SPM: từ span đến Monitor

Jaeger không tự biến trace storage thành SPM metrics chỉ bằng việc bật tab Monitor. Một pipeline cần tạo metrics từ span, gửi chúng đến metrics backend và cấu hình Jaeger Query đọc backend đó.

Mô hình tổng quát:

~~~mermaid
flowchart TD
    A["Ứng dụng / OpenTelemetry SDK"] -->|"OTLP traces"| B["OpenTelemetry Collector"]
    B --> C["Span Metrics Connector"]
    C --> D["Metrics pipeline"]
    D --> E["Prometheus exporter / remote write"]
    E --> F[("Prometheus hoặc metrics backend")]
    B -->|"Trace exporter"| G["Jaeger v2"]
    G --> H[("Jaeger trace storage")]
    H --> I["Jaeger Query Extension"]
    F --> I
    I --> J["Jaeger UI: Monitor"]
    I --> K["Jaeger UI: Search / Trace"]
~~~

Các thành phần đảm nhiệm vai trò riêng:

1. **Ứng dụng** tạo span với resource attributes và status phù hợp.
2. **OTLP receiver** nhận trace từ ứng dụng hoặc agent.
3. **Span Metrics Connector** tổng hợp span thành metrics như số call và duration histogram.
4. **Metrics pipeline** xử lý và xuất metrics đến Prometheus hoặc metrics backend tương thích.
5. **Jaeger trace pipeline** tiếp tục gửi span đến trace storage.
6. **Jaeger Query Extension** đọc trace từ trace storage và đọc SPM metrics từ metrics backend.
7. **Monitor tab** hiển thị góc nhìn service performance dựa trên các query metrics.

Trace storage và metrics storage là hai loại backend khác nhau. Việc Jaeger Query đọc được trace không có nghĩa metrics đã được tạo hoặc backend metrics đã sẵn sàng.

## Tạo metrics từ span bằng Span Metrics Connector

Trong OpenTelemetry Collector Contrib, **Span Metrics Connector** nhận span từ traces pipeline và tạo metrics cho metrics pipeline. Connector thường tạo:

- Counter đếm số call/span.
- Histogram ghi duration.
- Các dimensions để phân nhóm theo service, operation, span kind, status hoặc thuộc tính được chọn.

Ví dụ cấu hình minh họa:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  batch: {}

connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets:
          - 2ms
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2s
          - 5s
    dimensions:
      - name: http.request.method
      - name: http.response.status_code

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/jaeger, spanmetrics]

    metrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
~~~

Đây là cấu hình minh họa cho một OpenTelemetry Collector Contrib deployment. Tên host **jaeger** phải phân giải được từ Collector; **tls.insecure: true** chỉ phù hợp với mạng thử nghiệm không dùng TLS. Trong production, cấu hình TLS và xác thực theo môi trường.

### Đọc cấu hình connector

| Thành phần | Vai trò |
| --- | --- |
| **receivers.otlp** | Nhận trace qua OTLP gRPC hoặc HTTP |
| **processors.memory_limiter** | Giới hạn bộ nhớ và tạo back-pressure khi Collector gần cạn tài nguyên |
| **processors.batch** | Gom dữ liệu để giảm số lần gửi |
| **connectors.spanmetrics** | Chuyển span thành counter và duration histogram |
| **dimensions** | Bổ sung các thuộc tính dùng để phân nhóm metrics |
| **exporters.otlp/jaeger** | Chuyển trace đến Jaeger OTLP receiver |
| **exporters.prometheus** | Expose metrics endpoint để Prometheus scrape |
| **pipelines.traces** | Gửi span vừa đến Jaeger vừa đến connector |
| **pipelines.metrics** | Nhận metrics từ connector và expose endpoint Prometheus |

Connector phải được khai báo như exporter của traces pipeline và receiver của metrics pipeline. Nếu thiếu một trong hai chỗ, metrics không được chuyển từ span sang pipeline metrics.

Tên metric và cách chuẩn hóa sang Prometheus phụ thuộc phiên bản connector và exporter. Hãy mở endpoint metrics của Collector để kiểm tra tên thực tế, labels và histogram buckets trước khi cấu hình dashboard hoặc alert dựa trên chúng.

### Chọn dimensions có cardinality hợp lý

Dimensions giúp phân nhóm metrics theo service, operation, status hoặc protocol. Tuy nhiên, mỗi dimension có thể làm tăng số time series. Ưu tiên:

- **service.name** để phân biệt service.
- **span.name** hoặc operation name để phân biệt thao tác.
- **span.kind** để tách CLIENT và SERVER khi cần.
- **status.code** hoặc thuộc tính status tương đương để phân loại lỗi.
- HTTP method hoặc route template nếu thực sự cần phân tích theo endpoint.

Tránh dimension có giá trị duy nhất hoặc thay đổi liên tục như user ID, request ID, trace ID, session ID và URL đầy đủ chứa ID. Cardinality cao làm tăng bộ nhớ, dung lượng và chi phí truy vấn của Prometheus.

Tên route nên là template ổn định, ví dụ **/orders/{orderId}**, thay vì **/orders/12345**. Không đưa dữ liệu cá nhân hoặc token vào label.

## Cấu hình Prometheus làm metrics backend

Prometheus scrape endpoint do Collector Prometheus exporter cung cấp. Ví dụ cấu hình:

~~~yaml
scrape_configs:
  - job_name: otel-spanmetrics
    scrape_interval: 15s
    static_configs:
      - targets:
          - otel-collector:8889
~~~

Host **otel-collector** phải phân giải được từ Prometheus và cổng 8889 phải được expose trong mạng nội bộ. Nếu chạy Kubernetes, tạo Service nội bộ cho metrics endpoint và cấu hình Prometheus Operator hoặc scrape job tương ứng.

Prometheus chịu trách nhiệm scrape, lưu time series, xử lý retention và thực thi PromQL. Collector exporter chỉ expose dữ liệu; nó không thay thế Prometheus storage. Nếu dùng một backend Prometheus-compatible khác, cần xác nhận cách ingest metrics và endpoint mà Jaeger Query có thể truy vấn.

### Kiểm tra metrics đã được tạo

Trước khi cấu hình Jaeger Monitor, xác nhận:

1. Collector nhận trace và traces pipeline không có lỗi.
2. Span Metrics Connector hoạt động và không báo lỗi cấu hình.
3. Endpoint Prometheus exporter trả về metrics.
4. Prometheus scrape target ở trạng thái UP.
5. Prometheus có time series cho service và operation thử nghiệm.
6. Counter tăng khi gửi request mới; histogram nhận duration tương ứng.

Nếu endpoint Collector có metrics nhưng Prometheus không có dữ liệu, kiểm tra scrape target, network và scrape errors. Nếu endpoint không có span-derived metrics, kiểm tra connector có được nối vào traces và metrics pipeline hay không.

## Kết nối Jaeger Query với metrics backend

Jaeger v2 cấu hình trace storage và metrics storage qua Jaeger Storage Extension. Query Extension cần tham chiếu đúng tên backend metrics để đọc SPM data.

Ví dụ cấu hình phần storage/query:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_main:
        memory:
          max_traces: 100000

    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: traces_main
      metrics: metrics_prometheus
    ui:
      config_file: /etc/jaeger/ui-config.json

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Ví dụ dùng memory storage cho trace để minh họa tên backend; memory không phù hợp cho production hoặc nhiều tiến trình query độc lập. Trong triển khai thật, thay bằng trace backend bền vững và cấu hình kết nối, xác thực, index/namespace theo backend đó. Metrics backend **metrics_prometheus** phải trỏ đến Prometheus mà Collector đang gửi dữ liệu tới.

Hai tên tham chiếu cần khớp:

- **jaeger_query.storage.traces** trỏ đến backend trace được khai báo trong **jaeger_storage.backends**.
- **jaeger_query.storage.metrics** trỏ đến backend metrics được khai báo trong **jaeger_storage.metric_backends**.

Nếu Jaeger Query trỏ nhầm Prometheus hoặc sai endpoint, tab Monitor có thể không tải được dữ liệu dù Prometheus khác đang có metrics.

## Bật tab Monitor trong Jaeger UI

Tab Monitor là thành phần UI để xem service performance metrics. Có thể bật menu Monitor trong file cấu hình UI:

~~~json
{
  "monitor": {
    "menuEnabled": true
  }
}
~~~

Đường dẫn file được tham chiếu trong Jaeger Query:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
~~~

Đảm bảo file JSON được mount vào đúng đường dẫn và tiến trình Jaeger có quyền đọc. Nếu file UI config đã có các thiết lập khác, thêm **monitor.menuEnabled** vào đối tượng hiện tại thay vì thay thế toàn bộ cấu hình.

Việc bật menu chỉ làm tab Monitor xuất hiện trong giao diện. Nó không tự tạo Span Metrics Connector, không khởi chạy Prometheus và không sinh dữ liệu RED. Để tab hiển thị số liệu, cần hoàn thành cả ba phần: span metrics pipeline, metrics backend và Jaeger Query metrics storage.

## Tab Monitor giúp người vận hành làm gì?

Monitor cung cấp góc nhìn theo service và operation để nhận ra nơi cần điều tra. Tùy phiên bản Jaeger UI và dữ liệu backend, giao diện có thể hiển thị:

- Lưu lượng request/call theo thời gian.
- Số lượng hoặc tỷ lệ lỗi.
- Phân bố duration và các percentile.
- Danh sách operation của service cùng chỉ số hiệu năng tương ứng.
- Khoảng thời gian có dấu hiệu bất thường để tiếp tục mở trace.

Một cách sử dụng điển hình:

1. Mở Monitor và chọn service cần theo dõi.
2. Chọn khoảng thời gian có cảnh báo hoặc phản ánh từ người dùng.
3. So sánh rate, error và duration để xác định dạng bất thường.
4. Chọn operation có error rate hoặc latency tăng.
5. Dùng Search/Trace để mở các trace đại diện trong cùng khoảng thời gian.
6. Đọc timeline, span status, dependency và events để tìm nguyên nhân.
7. Đối chiếu logs và metrics hạ tầng trước khi kết luận.

Ví dụ, Monitor cho thấy **checkout-api** có request rate ổn định nhưng P95 của **POST /checkout** tăng từ 250 ms lên 1,4 giây. Người vận hành mở trace của operation đó và thấy span CLIENT gọi **payment-service** kéo dài gần một giây. Tiếp tục xem trace phía payment và metrics của provider để xác định timeout, retry hoặc giới hạn lưu lượng.

Monitor giúp thu hẹp phạm vi; trace giải thích điều gì xảy ra trong một request. Hai góc nhìn bổ sung cho nhau.

## SPM không phải metrics hạ tầng

Metrics tạo từ span mô tả hiệu năng thao tác ở cấp ứng dụng/service. Chúng không tự cung cấp đầy đủ thông tin về CPU, memory, disk, network, thread pool hoặc connection pool.

| Nhu cầu | Nguồn dữ liệu phù hợp |
| --- | --- |
| Request rate, error rate, operation duration | Span Metrics Connector / SPM |
| CPU, memory, disk, network | Node exporter, kube-state-metrics hoặc metrics hạ tầng |
| JVM heap, GC, thread | Java runtime metrics hoặc JMX instrumentation |
| Database connections, locks, replication | Metrics exporter của database |
| Nội dung exception và sự kiện chi tiết | Log backend |
| Đường đi của request và dependency gây chậm | Jaeger trace |

Prometheus có thể lưu cả span-derived metrics và hạ tầng metrics, nhưng cần giữ tên metric và labels rõ ràng. Tab Monitor tập trung vào service performance được suy ra từ span; dashboard tổng hợp hạ tầng thường được xây dựng trong Grafana hoặc công cụ metrics tương ứng.

## Sampling ảnh hưởng đến SPM

SPM chỉ tổng hợp những span mà Span Metrics Connector nhận được. Nếu SDK head-sampling loại phần lớn trace trước khi gửi, metrics tạo từ span sẽ phản ánh tập mẫu thay vì toàn bộ traffic.

Ví dụ, SDK chỉ gửi 10% trace và connector đếm số span nhận được. Request rate suy ra từ span có thể thấp hơn đáng kể so với lưu lượng thực tế. Nếu sampling thiên lệch theo lỗi hoặc latency, error rate và duration distribution cũng có thể bị lệch.

Với tail sampling, vị trí connector trong pipeline cũng quan trọng. Nếu connector chỉ nhận span sau tail-sampling processor, metrics sẽ được tính trên các trace đã được giữ. Nếu cần SPM đại diện cho toàn bộ span, thiết kế pipeline riêng để connector nhận dữ liệu trước bước sampling chọn lọc hoặc dùng nhánh metrics không bị tail sampling loại.

Không dùng số call trong SPM làm tổng request chính xác nếu pipeline upstream có sampling hoặc filter. Với SLO và request/error rate chính thức, có thể dùng metrics được instrument trực tiếp ở ứng dụng/server hoặc nguồn thống kê không bị sampling; dùng SPM để quan sát và điều tra service performance trong phạm vi dữ liệu mà connector nhận được.

## Chất lượng dữ liệu và các giới hạn cần hiểu

### Instrumentation không đồng nhất

Nếu một service tạo span cho mọi request nhưng service khác chỉ instrument một số route, SPM giữa các service không thể so sánh trực tiếp. Hãy chuẩn hóa instrumentation ở các ranh giới HTTP/RPC và đặt **service.name** nhất quán.

Nếu một request tạo span CLIENT và SERVER cho cùng một lần gọi, connector có thể đếm cả hai span. Khi so sánh số call, cần xác định dimension **span.kind** và đơn vị đếm đang dùng. Không cộng metrics CLIENT và SERVER rồi coi đó là số request đầu vào.

### Status không phản ánh đầy đủ lỗi nghiệp vụ

Một service có thể trả HTTP 200 nhưng nội dung phản hồi biểu thị nghiệp vụ thất bại. Nếu instrumentation không đặt span status hoặc custom attribute phù hợp, SPM có thể xem span là thành công. Ngược lại, một attempt thất bại nhưng retry cuối cùng thành công có thể làm số span lỗi cao hơn số request nghiệp vụ thất bại.

Hãy định nghĩa rõ lỗi nào cần theo dõi và đảm bảo instrumentation ghi status/attributes nhất quán. Với chỉ số nghiệp vụ, tạo metrics riêng từ logic ứng dụng thay vì suy ra tất cả từ span.

### Histogram và percentile

Histogram buckets cần phù hợp với latency của service. Bucket chỉ có các mốc rất rộng sẽ không phân biệt được biến động nhỏ quanh ngưỡng SLO. Bucket quá chi tiết lại làm tăng series và chi phí lưu trữ. Đặt bucket theo dải latency thực tế và kiểm tra độ chính xác percentile.

Percentile tính từ histogram có thể là ước lượng theo bucket. Khi traffic thấp, P99 có thể biến động mạnh hoặc không đủ mẫu. Hãy hiển thị số lượng quan sát cùng percentile khi có thể để người vận hành đánh giá độ tin cậy.

### Cardinality và retention

Mỗi tổ hợp label tạo ra một time series. Thêm **user.id**, **trace.id**, URL đầy đủ hoặc request ID vào dimensions có thể làm số series tăng nhanh. Giữ dimensions ở mức service, operation, kind, status và một số thuộc tính có tập giá trị hữu hạn.

Metrics retention và trace retention là hai chính sách riêng. Jaeger trace storage có thể giữ trace trong một thời hạn, trong khi Prometheus giữ SPM metrics theo retention riêng. Khi trace đã hết hạn nhưng metrics vẫn còn, Monitor vẫn có thể cho thấy service từng chậm; tuy nhiên, không thể mở lại trace cũ nếu trace storage đã xóa dữ liệu.

## Chẩn đoán khi tab Monitor trống hoặc sai số

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không thấy tab Monitor | UI config chưa bật menu hoặc file không được load | Kiểm tra **monitor.menuEnabled**, đường dẫn config và log Jaeger Query |
| Tab có nhưng không có metrics | Chưa cấu hình metrics backend hoặc **storage.metrics** tham chiếu sai | Kiểm tra **jaeger_storage.metric_backends** và **jaeger_query.storage.metrics** |
| Prometheus không có span metrics | Connector chưa được nối vào traces/metrics pipeline | Kiểm tra connector trong exporters của traces và receivers của metrics |
| Prometheus target DOWN | Collector endpoint không truy cập được hoặc exporter chưa mở cổng | Kiểm tra scrape target, Service, DNS và port |
| Có metrics nhưng service/operation không xuất hiện như mong đợi | Thiếu **service.name**, operation name khác hoặc dimensions không phù hợp | Kiểm tra resource attributes, span name và labels |
| Request rate thấp hơn traffic thực tế | Head sampling, tail sampling hoặc filter loại span trước connector | Kiểm tra sampler và vị trí connector trong pipeline |
| Error rate cao bất thường | Retry attempt lỗi được đếm riêng hoặc status instrumentation không phản ánh request cuối | Phân biệt CLIENT/SERVER, attempt và logical operation |
| Percentile nhảy bất thường | Mẫu ít, histogram buckets không phù hợp hoặc traffic burst | Kiểm tra count, bucket và khoảng thời gian |
| Monitor lỗi truy vấn | Query Extension không kết nối được Prometheus hoặc query timeout | Kiểm tra endpoint, authentication, network và log query service |
| Metrics biến mất sớm hơn trace hoặc ngược lại | Retention của hai backend khác nhau | Kiểm tra Prometheus retention và trace storage TTL |

Quy trình kiểm tra theo thứ tự:

1. Xác nhận UI config bật menu Monitor.
2. Xác nhận Jaeger Query tham chiếu đúng metrics backend.
3. Mở Prometheus và tìm các time series được tạo từ span.
4. Kiểm tra Collector có nhận span và Span Metrics Connector có xuất metrics.
5. Kiểm tra Prometheus scrape target, query và retention.
6. Đối chiếu **service.name**, span name, kind, status và dimensions.
7. Kiểm tra sampling/filter trước connector để hiểu tập dữ liệu đang được tổng hợp.
8. Mở trace đại diện để xác minh metrics bất thường có tương ứng với span thực tế.

## Thực hành tốt khi vận hành SPM

- Chuẩn hóa **service.name**, operation name và instrumentation ở các service.
- Dùng Span Metrics Connector hoặc thành phần tương đương để tạo RED metrics từ span.
- Kết nối Jaeger Query với đúng Prometheus/metrics backend đang nhận dữ liệu.
- Bật Monitor trong UI config sau khi metrics pipeline đã sẵn sàng.
- Chọn histogram buckets theo latency và SLO của từng nhóm service.
- Giữ dimensions có cardinality thấp; không đưa ID duy nhất hoặc dữ liệu nhạy cảm vào labels.
- Xác định rõ metrics đang đếm CLIENT span, SERVER span hay logical operation.
- Đánh giá tác động của head sampling, tail sampling và filter lên tính đại diện của SPM.
- Dùng metrics backend cho cảnh báo và SLO; dùng Monitor để tìm service/operation cần điều tra.
- Mở trace từ operation bất thường để tìm span lỗi, retry, timeout và dependency gây chậm.
- Theo dõi riêng sức khỏe Collector, Prometheus, trace storage và Jaeger Query.
- Quản lý retention của metrics và trace độc lập theo yêu cầu vận hành.

## Tài liệu tham khảo

- [Jaeger v2 – Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [OpenTelemetry Collector Contrib – Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [Prometheus – Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/)
- [OpenTelemetry – Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
