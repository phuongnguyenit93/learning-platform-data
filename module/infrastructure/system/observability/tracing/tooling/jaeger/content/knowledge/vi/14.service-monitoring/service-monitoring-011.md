# Phân biệt metric suy ra từ span với metric ứng dụng độc lập

## Mục tiêu

Trong hệ thống quan sát, metric và trace thường cùng mô tả một service nhưng được tạo theo hai cách khác nhau. **Metric suy ra từ span** được tổng hợp từ các span mà OpenTelemetry pipeline nhận được, ví dụ request rate, error count và duration histogram. **Metric ứng dụng độc lập** được code ứng dụng chủ động ghi nhận bằng Micrometer hoặc OpenTelemetry Metrics API, ví dụ số đơn hàng được chấp nhận, số lần cache hit, độ sâu hàng đợi hoặc số lần nghiệp vụ bị từ chối.

Hai nhóm metric bổ sung cho nhau nhưng không thể thay thế hoàn toàn. Span-derived metrics giúp tạo RED metrics nhanh từ dữ liệu tracing và gắn chúng với service/operation. Application metrics đo trực tiếp khái niệm nghiệp vụ hoặc trạng thái nội bộ mà span không nhất thiết thể hiện. Chúng cũng có nguồn dữ liệu, sampling behavior, độ chính xác và giới hạn cardinality khác nhau.

Trong module `OBSERVABILITY_TRACING_TOOLING_JAEGER`, Jaeger v2 nhận span qua OpenTelemetry/OTLP, xử lý traces pipeline, lưu trace và cung cấp Query/UI. Jaeger Service Performance Monitoring có thể sử dụng metrics được tạo từ span thông qua Span Metrics connector và metrics backend tương ứng. Các metric ứng dụng độc lập thường được xuất tới hệ thống metrics như Prometheus hoặc qua OpenTelemetry Collector; chúng không tự động trở thành RED metrics của Jaeger chỉ vì cùng thuộc một service.

Sau bài học, bạn có thể:

- Giải thích nguồn tạo và ý nghĩa của span-derived metrics với application metrics.
- Hiểu Span Metrics connector tạo RED metrics từ span như thế nào.
- Nhận biết sampling, filter và instrumentation ảnh hưởng tới độ đầy đủ của metric suy ra từ span.
- Chọn metric ứng dụng phù hợp cho chỉ số nghiệp vụ và trạng thái nội bộ.
- Tránh đếm trùng request khi tổng hợp client span và server span.
- Thiết kế dimensions có cardinality thấp và đối chiếu metrics với trace.
- Chọn đúng nguồn metric cho dashboard, alert và điều tra trong Jaeger.

## Hai nguồn metric khác nhau

### Metric suy ra từ span

Span-derived metrics được tạo bằng cách quan sát span trong traces pipeline. Một connector như Span Metrics nhận span, đọc các trường như service, operation, span kind, status và duration, rồi tổng hợp thành metric.

Các metric thường gặp:

- Số operation/request được quan sát trong một khoảng thời gian.
- Số operation được đánh dấu lỗi.
- Histogram duration của span theo service và operation.
- Các dimension như `service.name`, `span.name`, `span.kind` và `status.code`.

Nguồn dữ liệu là span đã được tạo, sample, export, tiếp nhận và chuyển tới connector. Nếu một span không được tạo hoặc bị loại trước connector, nó không đóng góp vào metric đó.

### Metric ứng dụng độc lập

Application metrics được code ứng dụng ghi trực tiếp qua API metrics. Ví dụ:

- `orders_accepted_total`: số đơn hàng được chấp nhận.
- `orders_rejected_total`: số đơn hàng bị từ chối theo lý do nghiệp vụ.
- `payment_authorization_total`: số lần gọi hoặc kết quả xác thực thanh toán theo phân loại đã chọn.
- `cache_hits_total` và `cache_misses_total`: số lần cache hit/miss.
- `queue_depth`: số message đang chờ xử lý tại thời điểm đo.
- `active_sessions`: số session hiện đang hoạt động.

Những metric này được ghi tại nơi ứng dụng biết trạng thái hoặc kết quả nghiệp vụ. Chúng không cần phải suy luận từ span và có thể được ghi ngay cả khi tracing sampling không giữ request đó, miễn là metrics instrumentation và export pipeline hoạt động.

## So sánh theo mục đích và đặc tính dữ liệu

| Tiêu chí | Metric suy ra từ span | Metric ứng dụng độc lập |
|---|---|---|
| Nguồn | Span trong traces pipeline | Code ứng dụng gọi Counter, Gauge, Histogram hoặc instrument tương đương |
| Phạm vi | Hoạt động đã được instrument thành span | Bất kỳ sự kiện hoặc trạng thái nào ứng dụng chủ động đo |
| Ví dụ | Request rate, error rate, span duration | Đơn hàng hợp lệ, cache hit, queue depth, business rejection |
| Phụ thuộc sampling trace | Có thể có | Thông thường không, nếu metrics pipeline riêng không bị sampling theo trace |
| Độ chi tiết | Theo service/operation/span attributes đã chọn | Theo khái niệm và dimensions do ứng dụng thiết kế |
| Quan hệ với trace | Có thể dùng cùng metadata của span để drill down | Có thể liên kết qua exemplars hoặc trace context nếu backend hỗ trợ và được cấu hình |
| Rủi ro chính | Thiếu span, đếm trùng, filter, sampling và cardinality | Instrumentation sai ngữ nghĩa, bỏ sót nhánh code và cardinality |

Không có loại nào luôn chính xác hơn. Metric span-derived phản ánh các span mà pipeline quan sát được. Application metric phản ánh những sự kiện mà code đã instrument. Cần xác định câu hỏi cần trả lời trước khi chọn nguồn.

## Span Metrics connector tạo RED metrics ra sao?

Một cấu hình Jaeger v2 có thể fan-out span tới hai đích: Jaeger storage exporter để lưu trace và Span Metrics connector để tạo metrics. Connector hoạt động như exporter trong traces pipeline và receiver trong metrics pipeline.

```mermaid
flowchart TD
    A[Ứng dụng tạo span] --> B[OTLP receiver]
    B --> C[Traces pipeline processors]
    C --> D[Jaeger storage exporter]
    C --> E[Span Metrics connector]
    D --> F[(Trace storage)]
    E --> G[Metrics pipeline]
    G --> H[Prometheus exporter]
    H --> I[(Prometheus)]
    I --> J[Jaeger Monitor / metrics dashboards]
    F --> K[Jaeger Query / Trace Search]
```

Connector tổng hợp dữ liệu span thành request count, error count và duration histogram theo dimensions đã cấu hình. Prometheus scrape endpoint do metrics exporter mở. Jaeger Query có thể được cấu hình để truy vấn metrics backend cho SPM/Monitor. Trace storage vẫn là đường lưu span chi tiết để mở một request cụ thể.

Ví dụ cấu trúc pipeline:

```yaml
connectors:
  spanmetrics: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter, spanmetrics]

    metrics/spanmetrics:
      receivers: [spanmetrics]
      processors: [batch]
      exporters: [prometheus]
```

Đây là cấu trúc minh họa. Tên component connector có thể là `spanmetrics` hoặc `span_metrics` tùy phiên bản được đóng gói trong Jaeger binary. Hãy kiểm tra component registry/tài liệu của release đang chạy và dùng nhất quán tên đó ở phần khai báo, traces exporter và metrics receiver.

### RED metrics phản ánh span nào?

Span Metrics connector tổng hợp span mà nó nhận. Cần hiểu loại span được tính:

- **SERVER span:** thường đại diện cho request được service nhận vào. Đây thường là lựa chọn phù hợp để đếm request phục vụ service-level RED.
- **CLIENT span:** đại diện cho lời gọi outbound từ service tới dependency. Có ích để đo latency/error của lời gọi dependency.
- **INTERNAL span:** đại diện cho operation nội bộ; không nhất thiết là một request HTTP/RPC độc lập.
- **CONSUMER/PRODUCER span:** đại diện cho hoạt động messaging; cách diễn giải count và duration phụ thuộc semantics của instrumentation.

Nếu tổng hợp cả client và server span như thể chúng là cùng một loại request, một lần gọi liên service có thể được đếm ở cả caller lẫn callee. Đây không nhất thiết là lỗi: chúng mô tả hai phía của cùng một lời gọi. Nhưng nếu dashboard muốn đếm request đến service, hãy lọc hoặc phân nhóm theo span kind phù hợp.

Ví dụ một request đi từ `checkout-service` tới `payment-service` tạo client span ở checkout và server span ở payment. Đếm cả hai rồi cộng thành tổng request hệ thống sẽ đếm một lời gọi hai lần. Đếm server span theo từng service cho biết lượng request mà từng service nhận; đếm client span cho biết lượng lời gọi mà từng service phát ra.

## Application metrics ghi nhận điều gì?

Application metrics hữu ích khi khái niệm cần đo không trùng với span lifecycle. Một request có thể hoàn tất thành công ở tầng HTTP nhưng nghiệp vụ bên trong bị từ chối vì tồn kho không đủ. Nếu span chỉ ghi HTTP 200, RED metrics suy ra từ span có thể xem request là thành công, trong khi application metric `orders_rejected_total` tăng.

Ví dụ với Micrometer trong Java:

```java
@Service
public class OrderService {

    private final Counter accepted;
    private final Counter rejected;

    public OrderService(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Orders accepted by business validation")
                .register(registry);
        this.rejected = Counter.builder("orders.rejected")
                .description("Orders rejected by business validation")
                .register(registry);
    }

    public OrderResult place(Order order) {
        if (!hasInventory(order)) {
            rejected.increment();
            return OrderResult.rejected("out_of_stock");
        }

        accepted.increment();
        return persist(order);
    }
}
```

Ví dụ chỉ minh họa vị trí ghi metric; `MeterRegistry`, dependency injection và kiểu kết quả cần được cấu hình theo ứng dụng. Counter tăng tại nhánh nghiệp vụ nên phản ánh số lần accepted/rejected ngay cả khi HTTP request kết thúc với status 200.

Với OpenTelemetry Metrics API, có thể dùng Counter cho số sự kiện tích lũy, Histogram cho phân phối giá trị như số item hoặc thời gian nghiệp vụ, và Observable Gauge cho trạng thái được đọc tại thời điểm collection. Chọn instrument theo semantics, không dùng Gauge thay cho Counter của sự kiện đã xảy ra.

## Vì sao hai loại metric có thể khác nhau?

### Sampling ở SDK

Head sampling có thể loại trace trước khi span được export. Span Metrics connector không thể tính metric từ span mà nó không nhận. Nếu tracing sample 10% request, span-derived request count có thể thấp hơn traffic thực tế theo cách phụ thuộc sampling policy và SDK. Một số connector/pipeline không tự biết sampling ratio để nhân ngược số liệu thành tổng request chính xác.

Application metrics được ghi qua metrics SDK riêng thường không phụ thuộc trace sampling. Nếu mỗi request tăng một counter, counter vẫn ghi nhận mọi request dù trace tương ứng bị loại, miễn metrics pipeline không bị mất dữ liệu.

### Filter và sampling trong Collector

Nếu filter hoặc tail-sampling processor nằm trước Span Metrics connector trong traces pipeline, connector chỉ nhận dữ liệu còn lại sau processor. Metric suy ra từ span vì vậy phản ánh tập span sau xử lý. Nếu cần metric từ tất cả span nhưng trace storage chỉ giữ một tập được tail-sample, cần thiết kế pipeline/fan-out riêng để connector nhận đúng tập dữ liệu mong muốn. Không giả định connector tự bỏ qua sampling/filter đặt trước nó.

### Instrumentation coverage

Application metric chỉ được tăng ở các nhánh code có instrumentation. Nếu một nhánh trả về sớm mà không cập nhật counter, metric nghiệp vụ sẽ thiếu. Span-derived metric cũng chỉ bao phủ operation có span tương ứng. Một background task không được instrument có thể không xuất hiện trong RED metrics nhưng vẫn có application metrics nếu code ghi nhận nó.

### Ngữ nghĩa lỗi khác nhau

Span status ERROR, HTTP status code, exception event và business rejection là các khái niệm khác nhau. Ví dụ:

- HTTP 200 nhưng đơn hàng bị từ chối do quy tắc nghiệp vụ: transport thành công, nghiệp vụ không thành công.
- HTTP 500 do lỗi nội bộ: thường là request lỗi ở cả transport lẫn nghiệp vụ.
- HTTP 404 cho tài nguyên không tồn tại: có thể là lỗi theo chính sách một API, nhưng có thể là kết quả bình thường theo chính sách khác.
- Timeout phía client: client span có thể lỗi trong khi server span không có hoặc vẫn đang xử lý.

Do đó, error rate từ span phụ thuộc cách instrumentation đặt status và cách connector phân loại. Application metrics có thể định nghĩa rõ loại business outcome riêng.

### Aggregation và thời gian

Span duration đo khoảng thời gian của một operation cụ thể. Application histogram có thể đo thời gian nghiệp vụ từ lúc nhận order tới lúc commit, bao gồm hoặc loại trừ những bước khác nhau. Hai histogram chỉ so sánh trực tiếp khi ranh giới đo, đơn vị và population tương ứng.

Prometheus scrape interval, metric temporality, aggregation window và timestamp của span cũng ảnh hưởng cách biểu đồ hiển thị. Không yêu cầu hai biểu đồ có giá trị giống nhau nếu chúng đo khác đối tượng hoặc khác khoảng thời gian.

## Chọn nguồn metric cho từng câu hỏi

| Câu hỏi | Nguồn phù hợp | Lý do |
|---|---|---|
| Service nhận bao nhiêu request HTTP? | Server span metrics hoặc application request counter | Cả hai có thể đo request; cần xác định sampling và semantics |
| Lời gọi tới payment mất bao lâu? | Client span duration metrics và trace | Span thể hiện dependency call và trace cho biết chi tiết request |
| Có bao nhiêu đơn hàng được chấp nhận? | Application business counter | Span không tự hiểu kết quả nghiệp vụ nếu không được instrument rõ |
| Có bao nhiêu order bị từ chối do hết hàng? | Application counter theo reason đã giới hạn | Đây là outcome nghiệp vụ, không nhất thiết là HTTP error |
| Queue đang có bao nhiêu message chờ? | Application/runtime gauge hoặc broker metric | Span không phải nguồn thích hợp cho trạng thái hiện tại của queue |
| Cache hit ratio là bao nhiêu? | Application/cache metrics | Cache instrumentation biết hit/miss trực tiếp |
| Request nào gây ra latency bất thường? | Trace và span details | Cần Trace ID, span tree, attributes và dependency timing |
| Error rate theo operation tăng ở đâu? | Span-derived RED metrics kết hợp application metrics | RED phát hiện operation; business metrics giúp phân loại kết quả |

Thông thường nên dùng span-derived metrics cho RED và drill-down, application metrics cho business/runtime state, còn trace để phân tích từng request. Cả ba có thể cùng xuất hiện trong Prometheus hoặc một metrics backend, nhưng cần đặt tên, labels và dashboard rõ ràng để không trộn ngữ nghĩa.

## Cardinality và chất lượng dimensions

Span-derived metrics lấy dimensions từ span/resource attributes. Nếu đưa mọi attribute vào labels, các giá trị động như user ID, order ID, request ID, URL có ID hoặc SQL query có thể tạo hàng triệu time series. Application metrics cũng gặp vấn đề tương tự nếu code gắn label có giá trị không giới hạn.

Nguyên tắc:

- Dùng `service.name`, `span.name`, `span.kind`, status và route template đã chuẩn hóa.
- Tránh `trace_id`, `span_id`, `user_id`, `order_id`, email hoặc session ID làm metric labels.
- Dùng tập giá trị hữu hạn cho `outcome`, `reason`, `region` hoặc `payment_method`.
- Không ghi message payload hay exception message đầy đủ vào labels.
- Giới hạn histogram buckets theo SLO và nhu cầu dashboard.
- Theo dõi số series, memory và query latency sau khi thêm dimensions.

Trace attributes có thể chứa thông tin chi tiết phục vụ điều tra mà không nhất thiết đưa hết thành metric labels. Metric cần dimensions ổn định và có thể tổng hợp; trace có thể giữ nhiều chi tiết hơn nhưng vẫn phải tuân thủ chính sách dữ liệu nhạy cảm.

## Liên kết metrics với trace

Span-derived metrics có mối liên hệ tự nhiên với span vì chúng được tạo từ span. Tuy nhiên, metric tổng hợp thường không giữ một Trace ID riêng cho mỗi sample; nếu đưa Trace ID vào label sẽ gây cardinality nghiêm trọng. Để drill down từ một metric tới trace, có thể dùng exemplars nếu metrics backend, SDK/connector và dashboard hỗ trợ.

Application metrics có thể ghi exemplar mang trace context cho một số observation, nếu instrumentation và exporter/backend hỗ trợ. Exemplar giúp chuyển từ một điểm hoặc bucket metric tới một trace mẫu mà không biến Trace ID thành label cho mọi time series.

Nếu exemplar không được cấu hình, vẫn có thể pivot thủ công bằng service, operation, time range, duration và tags. Đây là cách phổ biến khi dùng Jaeger Monitor cùng Trace Search: Monitor phát hiện service/operation bất thường, sau đó Query tìm các trace cùng khoảng thời gian.

Không giả định mọi application metric tự động có liên kết trace. Cần kiểm tra support của Micrometer/OpenTelemetry registry, exporter, Prometheus và giao diện dashboard đang dùng.

## Kiến trúc triển khai cùng Jaeger v2

Một kiến trúc có thể thu thập cả hai loại metric:

```mermaid
flowchart TD
    A[Java service] --> B[OpenTelemetry tracing SDK]
    A --> C[Micrometer / OTel Metrics SDK]
    B -->|OTLP traces| D[Jaeger v2]
    D --> E[Trace storage]
    D --> F[Span Metrics connector]
    F --> G[Metrics pipeline]
    C -->|OTLP metrics hoặc Prometheus scrape| H[Metrics backend]
    G --> H
    H --> I[Dashboards / alerts]
    E --> J[Jaeger Query]
    I --> K[Chọn service/operation bất thường]
    K --> J
```

Trong kiến trúc này, tracing SDK tạo span và gửi OTLP tới Jaeger. Span Metrics connector tạo RED metrics từ các span nhận được. Đồng thời, application metrics SDK ghi business/runtime metrics và gửi tới metrics backend theo đường độc lập. Dashboard có thể hiển thị cả hai nhóm, còn Jaeger Query dùng trace storage để mở request chi tiết.

Nếu application metrics dùng OTLP, chúng có thể đi qua một OpenTelemetry Collector riêng hoặc pipeline metrics được cấu hình. Nếu dùng Micrometer Prometheus registry, Prometheus có thể scrape endpoint ứng dụng trực tiếp. Không cần ép tất cả metric qua Jaeger; Jaeger là backend truy vết và Query/Monitor, còn metrics backend chuyên dụng thường đảm nhiệm lưu trữ, alert và dashboard metrics tổng quát.

### Đặt tên metric rõ ràng

Tên metric nên phản ánh nguồn và semantics:

| Metric minh họa | Nguồn | Ý nghĩa |
|---|---|---|
| Span-derived calls | Span Metrics connector | Số span operation được tổng hợp theo dimensions |
| Span-derived duration histogram | Span Metrics connector | Phân phối duration của span |
| `http_server_requests_seconds` | Application/framework instrumentation | Thời gian request theo semantics của framework |
| `orders_accepted_total` | Business code | Số order được chấp nhận |
| `orders_rejected_total` | Business code | Số order bị từ chối |
| `queue_depth` | Queue/broker instrumentation | Số message đang chờ |

Tên metric thực tế phụ thuộc connector, registry và exporter; bảng trên dùng tên minh họa, không phải cam kết tên mặc định của Jaeger. Hãy kiểm tra raw metrics trước khi viết PromQL hoặc alert rule.

## Ví dụ phân tích hai nguồn metric không khớp

Giả sử trong cùng 5 phút:

- Application counter ghi nhận 10.000 request vào `checkout-service`.
- Span-derived calls metric chỉ ghi nhận khoảng 1.000 server spans.
- `orders_rejected_total` tăng 300.
- Error rate từ span metrics gần như không đổi.

Có thể có nhiều nguyên nhân:

1. SDK head sampling giữ khoảng 10% trace, nên span-derived calls thấp hơn application request count.
2. Application counter tăng ở mọi request, trong khi tracing chỉ export trace được sample.
3. Business rejection được trả bằng HTTP 200 và span không đặt status ERROR; vì vậy span-derived error rate không tăng.
4. Hai metric có thể có khác biệt về scrape window hoặc aggregation boundary.

Quy trình kiểm tra:

1. Xác nhận application counter tăng đúng một lần trên mỗi request.
2. Kiểm tra sampler và tỷ lệ sample thực tế ở SDK.
3. Kiểm tra filter processor hoặc tail sampling trước Span Metrics connector.
4. Kiểm tra Span Metrics connector đang tổng hợp span kind nào.
5. Kiểm tra cách instrumentation đặt span status cho business rejection.
6. So sánh cùng time window, service và operation.
7. Dùng trace mẫu để xác nhận một order bị từ chối có HTTP status, span status và business attributes như thế nào.

Nếu kết quả phù hợp với sampling 10% và business rejection không được phân loại là span error, hai metric không mâu thuẫn. Chúng trả lời hai câu hỏi khác nhau: có bao nhiêu request theo application counter và có bao nhiêu span được connector quan sát/đánh dấu lỗi.

## Chẩn đoán khi metrics lệch nhau

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Span-derived calls thấp hơn application request count | Head sampling, filter, thiếu span instrumentation hoặc connector chỉ nhận một số span kind | Kiểm tra sampler, pipeline processors và connector dimensions |
| Span-derived error rate thấp hơn business rejection | Business outcome không được ghi thành span ERROR | Kiểm tra span status, attributes và application business counters |
| Application metrics bằng 0 nhưng trace vẫn có | Metrics instrumentation/exporter không hoạt động | Kiểm tra registry, metrics endpoint, OTLP metrics exporter và scrape target |
| Span metrics bằng 0 nhưng trace có | Connector chưa được nối đúng hoặc pipeline không nhận span | Kiểm tra connector khai báo ở traces exporter và metrics receiver |
| Calls tăng gấp đôi so với dự kiến | Đang cộng client và server spans hoặc có instrumentation trùng | Phân nhóm `span.kind`, kiểm tra agent/SDK instrumentation |
| Duration histogram khác latency dashboard | Ranh giới đo hoặc population khác nhau | So sánh span kind, server/client, time window và bucket boundaries |
| Prometheus có metric nhưng Jaeger Monitor trống | Query metrics backend hoặc Monitor UI chưa cấu hình đúng | Kiểm tra Jaeger Query metrics backend và UI configuration |
| Cardinality tăng đột biến | Dynamic attributes được đưa thành metric labels | Kiểm tra labels và loại ID/path/query động |
| Metric và trace lệch thời gian | Scrape interval, aggregation window hoặc clock skew | Đồng bộ clock và đối chiếu cùng time range |

Quy trình khoanh vùng:

1. Xác định metric đang so sánh đo cùng khái niệm hay không.
2. So sánh cùng service, operation, time window và đơn vị.
3. Kiểm tra application instrumentation và span instrumentation.
4. Kiểm tra sampling, filter và span kind trước connector.
5. Kiểm tra exporter, Prometheus scrape và metrics backend.
6. Mở trace đại diện để xác minh status, duration và business outcome.
7. Điều chỉnh dashboard/alert theo semantics thực tế, không ép hai nguồn metric phải bằng nhau.

## Thực hành có hướng dẫn

### Bài 1: tạo RED metrics từ span

1. Chạy Jaeger v2 với OTLP receiver, storage exporter và Span Metrics connector.
2. Kết nối metrics pipeline với Prometheus.
3. Gửi request từ một service đã instrument.
4. Kiểm tra request count, error count và duration histogram trong Prometheus.
5. Mở cùng trace trong Jaeger và đối chiếu service, operation, span kind.

### Bài 2: thêm application business metrics

1. Thêm counter `orders_accepted_total` và `orders_rejected_total` vào code nghiệp vụ.
2. Gửi request thành công và request bị từ chối theo quy tắc nghiệp vụ.
3. Kiểm tra business counters trong metrics backend.
4. Mở trace của request bị từ chối và xem HTTP status, span status cùng attributes.
5. Giải thích vì sao business rejection không nhất thiết làm span-derived error rate tăng.

### Bài 3: quan sát ảnh hưởng sampling

1. Giữ application metrics pipeline độc lập với trace sampling.
2. Chạy thử với sampling 100%, ghi request counter và span-derived calls.
3. Giảm trace sampling trong môi trường local/staging.
4. Gửi cùng lượng request và so sánh hai nguồn metric.
5. Xác nhận application counter vẫn đo mọi request trong khi span-derived metric giảm theo số span được export.
6. Khôi phục sampling policy sau thử nghiệm.

### Bài 4: tránh đếm trùng client/server

1. Tạo một request từ `checkout-service` gọi `payment-service`.
2. Xác nhận có client span ở checkout và server span ở payment.
3. Kiểm tra metric được nhóm theo `span.kind`.
4. Tính riêng số request server nhận và số dependency call client phát ra.
5. Giải thích vì sao cộng hai nhóm sẽ không phải tổng số request end-to-end duy nhất.

**Kết quả mong đợi:** có thể chọn đúng nguồn metric cho từng câu hỏi, giải thích chênh lệch hợp lý và dùng trace để xác minh một điểm dữ liệu cụ thể.

## Checklist thiết kế và vận hành

- [ ] RED metrics từ span được dùng cho câu hỏi về service/operation đã instrument.
- [ ] Application metrics được dùng cho business outcome và trạng thái nội bộ.
- [ ] Hiểu metric span-derived chỉ phản ánh span mà connector nhận được.
- [ ] Đã xem xét head sampling, filter và tail sampling trước connector.
- [ ] Đã phân biệt client/server/producer/consumer span khi đếm request.
- [ ] Error semantics phù hợp với chính sách ứng dụng và SLO.
- [ ] Application counters được tăng tại đúng điểm nghiệp vụ, không bị tăng trùng.
- [ ] Dimensions/labels có cardinality thấp và không chứa ID động.
- [ ] Histogram boundaries phù hợp với SLO và latency cần quan sát.
- [ ] Metrics backend và Jaeger Query được cấu hình đúng cho Monitor nếu cần.
- [ ] Đã kiểm tra raw metric names, units, labels và scrape windows.
- [ ] Đã đối chiếu metrics với trace mẫu trong cùng service/time range.

## Nguyên tắc ghi nhớ

Metric suy ra từ span tổng hợp những span mà traces pipeline nhận được; nó thuận tiện để tạo RED metrics và drill down theo service/operation. Metric ứng dụng độc lập được code ghi trực tiếp để đo business outcome hoặc trạng thái nội bộ, thường không phụ thuộc trace sampling. Hai nguồn có thể khác nhau do sampling, filter, span kind, error semantics và aggregation. Hãy chọn nguồn theo câu hỏi, kiểm soát cardinality và dùng trace để xác minh nguyên nhân thay vì yêu cầu các con số phải luôn bằng nhau.

## Tài liệu tham khảo

- [Jaeger Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/architecture/spm/) — RED metrics, Span Metrics connector và metrics backend.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — traces/metrics pipelines, storage exporter và Query metrics configuration.
- [OpenTelemetry Collector Connectors](https://opentelemetry.io/docs/collector/components/connector/) — cách connector nối pipeline và tạo metrics từ traces.
- [Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector) — dimensions, histogram và metric generation từ span.
- [OpenTelemetry Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/) — Counter, Gauge, Histogram và instrument semantics.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/) — application metrics instrumentation trong Java.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — span kind, status, attributes và timestamps.
