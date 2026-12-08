# Phân biệt giám sát sức khỏe Jaeger với SPM của ứng dụng

Khi vận hành Jaeger v2, cần theo dõi hai đối tượng khác nhau: chính hệ thống Jaeger và hiệu năng của các dịch vụ được Jaeger quan sát. Giám sát sức khỏe Jaeger cho biết receiver, processor, exporter, Query service và storage có hoạt động ổn định hay không. Service Performance Monitoring (SPM) dùng dữ liệu span để mô tả lưu lượng, lỗi và độ trễ của ứng dụng theo service hoặc operation. Hai góc nhìn có liên quan nhưng không thay thế nhau.

Ví dụ, Jaeger có thể khỏe mạnh trong khi ứng dụng checkout liên tục trả HTTP 500. Ngược lại, ứng dụng có thể đang xử lý nhanh nhưng Jaeger exporter bị lỗi và trace không được lưu. Nếu chỉ nhìn một dashboard, nhóm vận hành dễ kết luận sai nguyên nhân. Cần có dashboard, cảnh báo và quy trình điều tra riêng cho từng lớp, sau đó liên kết chúng qua service, thời gian và trace.

## 1. Hai câu hỏi vận hành khác nhau

Giám sát sức khỏe Jaeger trả lời: **hệ thống thu nhận, xử lý, lưu và truy vấn telemetry có hoạt động đúng không?**

SPM trả lời: **các dịch vụ được quan sát đang phục vụ request với lưu lượng, tỷ lệ lỗi và độ trễ như thế nào?**

~~~text
                     Telemetry từ ứng dụng
                              |
                              v
                         OTLP receiver
                              |
                              v
                       Processor pipeline
                         /          \
                        /            \
                       v              v
               Trace storage     Span metrics
                       |              |
                       v              v
                 Jaeger Query    Metrics backend
                       |              |
                       v              v
                  Trace UI        SPM panels

Jaeger self-monitoring quan sát receiver, processor, exporter,
Query service, storage và tài nguyên của chính tiến trình.
~~~

SPM thường được tạo bằng cách chuyển span thành metrics, ví dụ qua OpenTelemetry span metrics connector, rồi ghi metrics vào backend mà Jaeger Query/UI được cấu hình để sử dụng. Self-monitoring lấy telemetry do chính tiến trình Jaeger/Collector phát ra. Hai luồng có thể cùng được scrape hoặc lưu trong một metrics backend, nhưng phải giữ nhãn và ý nghĩa riêng.

## 2. Giám sát sức khỏe Jaeger là gì?

Giám sát sức khỏe Jaeger tập trung vào khả năng vận hành của các thành phần trong hệ thống:

- **Receiver:** có nhận được OTLP request và span không; có từ chối hoặc gặp lỗi decode không.
- **Processor:** có drop span, quá tải memory limiter, batch backlog hoặc lỗi xử lý không.
- **Exporter:** có gửi được span tới storage hoặc Kafka không; retry và queue có tăng không.
- **Storage:** backend có sẵn sàng, đủ dung lượng và ghi/đọc được không.
- **Query service:** có trả lời truy vấn trong thời gian chấp nhận được không.
- **Runtime:** process có đủ CPU, memory, file descriptor, network và thread/goroutine không.
- **Kubernetes:** Pod có Ready, restart liên tục, bị OOMKilled hoặc gặp lỗi volume không.

Các tín hiệu này giúp trả lời liệu Jaeger có đang tiếp nhận và phục vụ trace ổn định. Chúng không trực tiếp nói ứng dụng có đang phục vụ request tốt hay không.

### Health, readiness và liveness

Ba khái niệm thường bị dùng lẫn:

- **Liveness:** process có còn sống và có thể tiếp tục chạy không. Nếu probe thất bại, Kubernetes có thể restart container.
- **Readiness:** instance có sẵn sàng nhận traffic mới không. Nếu probe thất bại, Pod thường bị loại khỏi endpoint phục vụ.
- **Health check của component:** kiểm tra trạng thái theo cơ chế mà extension hoặc service cung cấp.

Một liveness probe trả thành công không chứng minh storage ghi được trace. Readiness thành công cũng không chứng minh trace vừa nhận đã được index và có thể tìm thấy. Muốn kiểm tra end-to-end, cần synthetic trace hoặc kiểm thử riêng từ OTLP tới Query.

Jaeger v2 sử dụng kiến trúc component của OpenTelemetry Collector; health-check extension, endpoint quản trị và telemetry metrics phụ thuộc cấu hình cùng phiên bản image. Không mặc định port hoặc path của health endpoint nếu chưa xác minh config thực tế.

## 3. Các nhóm metric cần theo dõi cho Jaeger

Tên metric cụ thể thay đổi theo phiên bản Collector, Jaeger distribution và exporter. Hãy khám phá metrics endpoint của image đang chạy rồi chọn metric có cùng semantics. Về mặt vận hành, nên nhóm chúng như sau:

| Nhóm | Tín hiệu cần theo dõi | Ý nghĩa |
|---|---|---|
| Receiver | Accepted/refused spans, request failures, request latency | Ingestion có nhận dữ liệu được không |
| Processor | Dropped spans, memory limiter refusals, batch state | Dữ liệu có bị loại hoặc bị nghẽn giữa pipeline không |
| Exporter | Sent spans, send failures, retries, queue size/capacity | Span có rời Collector tới backend không |
| Storage | Write/read latency, errors, connection pool, disk usage | Backend có đủ khả năng ghi và phục vụ truy vấn không |
| Query | Request rate, latency, error rate, timeout | Người dùng có truy vấn được trace không |
| Runtime | CPU, memory, GC, file descriptors, restarts | Process có đang chịu áp lực tài nguyên không |
| Kafka (nếu dùng) | Produce errors, consumer lag, under-replicated partitions | Buffer có nhận và chuyển tiếp dữ liệu kịp không |

Đặc biệt quan sát sự chênh lệch giữa số span receiver chấp nhận và số span exporter gửi thành công. Chênh lệch tăng liên tục có thể chỉ ra queue backlog, processor drop hoặc exporter failure. Cần dùng metric đúng component và tính đến batch, retry, sampling cùng các pipeline branch trước khi đối soát số lượng.

## 4. SPM của ứng dụng là gì?

Service Performance Monitoring là góc nhìn hiệu năng theo service, operation hoặc nhóm request. SPM thường tập trung vào các tín hiệu RED:

- **Rate:** số request hoặc operation trong một đơn vị thời gian.
- **Errors:** số lượng hoặc tỷ lệ request/span bị lỗi.
- **Duration:** thời gian xử lý, thường thể hiện bằng histogram và percentile.

Trong hệ sinh thái Jaeger, SPM có thể dùng span metrics được sinh từ trace pipeline. Span chứa thông tin về service, operation, span kind, status, thời gian bắt đầu/kết thúc và các thuộc tính. Connector hoặc processor chuyển các thông tin đó thành metrics để metrics backend truy vấn.

SPM giúp trả lời:

- Service nào đang nhận nhiều request nhất?
- Operation nào có error rate tăng?
- Độ trễ p50, p95 hoặc p99 của service thay đổi ra sao?
- Lỗi tập trung ở service hoặc operation nào?
- Sự cố bắt đầu vào thời điểm nào?

SPM không phải metric sức khỏe của Jaeger. Một biểu đồ request rate bằng 0 có thể do ứng dụng không có traffic, do span không được gửi, do sampling, do connector hỏng hoặc do metrics backend không scrape được. Cần đối chiếu với self-monitoring và log của pipeline.

## 5. RED metrics được tạo từ span như thế nào?

Mỗi span đại diện cho một đơn vị công việc có thời điểm bắt đầu, kết thúc và ngữ cảnh. Từ span, hệ thống có thể tạo:

- Counter tăng theo số span/request thuộc nhóm được định nghĩa.
- Counter lỗi khi span có status ERROR hoặc thuộc quy tắc lỗi đã chọn.
- Histogram ghi duration theo bucket.

Một mô hình khái quát:

~~~text
Span
  +-- service.name
  +-- span.name / operation
  +-- span.kind
  +-- status
  +-- start_time
  +-- end_time
          |
          v
    Span metrics connector
          |
          +-- request count
          +-- error count
          +-- duration histogram
          |
          v
     Metrics backend
          |
          v
      Jaeger SPM
~~~

Duration được tính từ thời điểm bắt đầu và kết thúc của span. Cần thống nhất span nào đại diện cho request ở service đó. Ví dụ, SERVER span thường phản ánh thời gian service xử lý request đến; CLIENT span phản ánh lời gọi outbound. Nếu cộng cả hai loại một cách thiếu chủ đích, dashboard có thể đếm một request nhiều lần.

Không phải mọi span đều là request. Internal span, background job, messaging consumer hoặc database client có semantics khác nhau. Chọn span kind và operation phù hợp để SPM phản ánh đúng workload.

## 6. Luồng cấu hình span metrics

Trong OpenTelemetry Collector, span metrics connector có thể nhận span từ traces pipeline và phát metrics sang metrics pipeline. Cấu hình dưới đây minh họa cấu trúc kết nối; tên field, component availability và schema chính xác phải theo phiên bản Collector/Jaeger v2 image đang dùng.

~~~yaml
connectors:
  spanmetrics:
    namespace: traces
    histogram:
      explicit:
        buckets:
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2.5s
          - 5s
    dimensions:
      - name: http.request.method
      - name: http.response.status_code
      - name: deployment.environment.name

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Ví dụ này chỉ thể hiện luồng traces sang span metrics rồi sang metrics exporter. Để Jaeger UI hiển thị SPM, cần cấu hình metrics storage/query integration theo đúng Jaeger v2 release và metrics backend được hỗ trợ. Chỉ có connector và Prometheus scrape endpoint chưa tự động bảo đảm SPM panel đã được bật.

Kiểm tra các điểm:

1. Jaeger v2 image có chứa spanmetrics connector và metrics exporter cần thiết.
2. Traces pipeline gửi span tới connector.
3. Metrics pipeline nhận output từ connector.
4. Metrics backend scrape hoặc nhận metrics thành công.
5. Jaeger Query/UI được cấu hình trỏ tới metrics backend phù hợp.
6. Tên metric và label khớp query/dashboard.
7. Sampling/filtering không làm sai lệch ý nghĩa số liệu.

## 7. Sampling ảnh hưởng SPM ra sao?

SPM tính từ span được connector quan sát. Nếu span bị loại trước khi tới connector, metrics không thể đếm span đó. Điều này có thể khiến request rate và error rate thấp hơn traffic thực tế.

Ví dụ:

- Head sampling loại một tỷ lệ trace ngay tại SDK; Collector không nhận các span đó.
- Tail sampling giữ trace theo điều kiện sau khi đã nhận đủ span; nếu spanmetrics nằm sau processor tail sampling, connector chỉ thấy trace được giữ.
- Filter processor có thể loại một số service hoặc span kind trước khi connector nhận dữ liệu.

Nếu cần RED metrics đại diện cho toàn bộ traffic, thiết kế pipeline để span metrics được tạo từ luồng span đầy đủ trước sampling/drop có chủ đích, hoặc dùng metrics instrumentation trực tiếp từ ứng dụng làm nguồn RED chính. Trong Collector, connector nhận dữ liệu ở vị trí exporters của traces pipeline sau các processors trong pipeline đó; vì vậy thứ tự và cách branch pipeline quyết định connector thấy span nào.

Không giả định một tỷ lệ sampling cố định có thể dùng để nhân ngược mọi metric. Tail sampling thường giữ dữ liệu theo điều kiện, khiến mẫu không ngẫu nhiên; phép nhân theo sampling ratio có thể tạo ước lượng sai. Hãy ghi rõ dashboard dựa trên toàn bộ request hay chỉ sampled spans.

## 8. Cardinality và dimension của span metrics

Mỗi label/dimension tạo thêm chuỗi thời gian trong metrics backend. Nếu dimension có quá nhiều giá trị duy nhất, cardinality và dung lượng metrics tăng nhanh, query chậm và backend có thể quá tải.

Dimension thường hữu ích:

- service name.
- operation/span name đã được chuẩn hóa.
- span kind.
- deployment environment.
- HTTP method.
- HTTP status code hoặc nhóm status.

Dimension có rủi ro cardinality cao:

- trace ID và span ID.
- user ID, session ID hoặc customer ID.
- URL đầy đủ có path parameter.
- query string.
- request ID.
- SQL statement nguyên văn.
- exception message tùy biến.

Không đưa trace ID vào label của metrics. Trace ID có độ duy nhất rất cao và phù hợp để tìm trace, không phù hợp để làm dimension của metric. Nếu cần điều hướng từ metric tới trace, dùng exemplar hoặc cơ chế liên kết được metrics backend hỗ trợ.

Chuẩn hóa operation và route. Ví dụ, dùng /orders/{orderId} thay vì /orders/938471, để các request cùng endpoint được gộp vào một chuỗi thời gian.

## 9. Đọc latency histogram và percentile

SPM thường hiển thị p50, p95 và p99 từ histogram duration. Percentile cho biết ranh giới mà một tỷ lệ quan sát nằm dưới đó trong cửa sổ đo:

- p50 phản ánh trung vị.
- p95 phản ánh nhóm request chậm hơn phần lớn traffic.
- p99 giúp thấy tail latency nhưng nhạy với số lượng mẫu và bucket boundaries.

Không dùng trung bình để thay thế percentile khi điều tra tail latency. Một số ít request rất chậm có thể bị che bởi average.

Ví dụ PromQL khái quát:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_spanmetrics_duration_bucket[5m])
  )
)
~~~

Tên metric và label trong ví dụ cần thay bằng tên thực tế do connector/exporter tạo. Xác minh unit của duration, temporality và bucket boundaries trước khi dùng. Nếu metric lưu milliseconds nhưng dashboard giả định seconds, biểu đồ sẽ sai theo hệ số.

Bucket boundaries cần bao phủ latency thực tế. Nếu mọi request đều nằm trong một bucket lớn, p95 không đủ chính xác. Nếu có quá nhiều bucket, cardinality và chi phí lưu trữ tăng.

## 10. Dashboard self-monitoring và SPM nên tách lớp

Một dashboard vận hành có thể có hai nhóm panel riêng:

| Dashboard Jaeger health | Dashboard SPM ứng dụng |
|---|---|
| OTLP accepted/refused spans | Request rate theo service |
| Exporter send failures | Error rate theo service/operation |
| Exporter queue depth/capacity | p50/p95/p99 duration |
| Storage write latency/errors | Operation có latency cao |
| Query API latency/errors | So sánh RED theo environment |
| CPU, memory, restart, disk | Service có traffic bất thường |
| Kafka lag (nếu có) | Dependency/operation cần điều tra |

Dashboard health cho biết pipeline có xử lý telemetry được không. Dashboard SPM cho biết workload ứng dụng có tốt không. Khi có sự cố, mở cả hai theo cùng time range.

Ví dụ:

- SPM báo error rate của payment-api tăng, nhưng Jaeger health bình thường: tập trung vào trace, downstream dependency và ứng dụng.
- SPM giảm về 0 cùng lúc exporter failures tăng: có thể mất dữ liệu metrics do ingestion pipeline.
- SPM bình thường nhưng Query latency tăng: vấn đề có thể nằm ở storage/query path, không phải ứng dụng.
- Jaeger Pod restart và exporter queue tăng: cần kiểm tra khả năng mất trace dù ứng dụng vẫn khỏe.

## 11. Cảnh báo cho sức khỏe Jaeger

Các cảnh báo nên phản ánh khả năng tiếp nhận và phục vụ trace:

- Receiver refused spans tăng bất thường.
- Exporter send failures kéo dài.
- Queue utilization gần giới hạn hoặc enqueue failures tăng.
- Storage write latency/error vượt ngưỡng.
- Query API error rate hoặc latency tăng.
- Pod restart/OOM tăng.
- Disk hoặc PVC gần đầy.
- Kafka consumer lag vượt outage budget.
- Health/readiness probe thất bại.

Alert nên có runbook và thông tin component, instance, namespace, backend. Tránh alert chỉ dựa trên một process metric như CPU cao mà không có tác động quan sát được.

## 12. Cảnh báo SPM cho ứng dụng

SPM có thể hỗ trợ cảnh báo RED:

- Error ratio vượt ngưỡng trong một cửa sổ đủ dài.
- p95 hoặc p99 duration tăng so với baseline.
- Request rate giảm bất thường khi service vẫn được kỳ vọng có traffic.
- Một operation có latency hoặc lỗi tăng đột biến.
- Chênh lệch RED giữa các environment hoặc phiên bản triển khai.

Error ratio có thể tính theo:

~~~text
Error ratio = số request lỗi / tổng số request
~~~

Khi tổng request rất thấp, một lỗi có thể làm tỷ lệ tăng mạnh. Dùng điều kiện tối thiểu về traffic hoặc cửa sổ đánh giá để tránh alert nhiễu.

SPM dựa trên span cũng có thể bị thiếu dữ liệu do sampling, instrumentation hoặc filter. Nếu cần SLO alert có độ tin cậy cao, cân nhắc metrics trực tiếp từ ứng dụng hoặc gateway làm nguồn chính; dùng SPM để phân tích và drill down vào trace.

## 13. Kiểm tra tính nhất quán giữa RED metrics và trace

Khi dashboard cho thấy một service có 10.000 request nhưng trace search chỉ có 1.000 trace, chưa chắc pipeline bị lỗi. Có thể sampling giữ lại 10%, hoặc một request tạo nhiều span nhưng chỉ một số span thuộc nhóm được tính.

Để đối soát:

1. Xác định nguồn rate: application metrics, gateway metrics hay spanmetrics.
2. Xác định span kind và operation được tính.
3. Kiểm tra sampling policy ở SDK và Collector.
4. Kiểm tra filter processor và branch của spanmetrics connector.
5. Kiểm tra metrics temporality, aggregation window và scrape interval.
6. Kiểm tra dropped/refused spans và exporter failures.
7. So sánh trên cùng time range và cùng service/environment.

Không so sánh tổng span với tổng request một cách trực tiếp. Một request có thể tạo nhiều span; một trace có thể bao gồm nhiều service và operation.

## 14. Troubleshooting: Jaeger khỏe nhưng SPM trống

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Jaeger UI truy vấn trace được nhưng SPM không có dữ liệu | Span metrics connector chưa cấu hình hoặc không phát metrics | Kiểm tra traces pipeline và metrics pipeline |
| Metrics backend không có span metrics | Exporter endpoint không được scrape hoặc remote write lỗi | Kiểm tra target, exporter logs và scrape status |
| Backend có metrics nhưng Jaeger SPM trống | Query service chưa được cấu hình metrics storage hoặc query sai metric name | Kiểm tra metrics integration của Jaeger v2 release |
| SPM chỉ có một số service | Filter, resource mapping hoặc dimension config | Kiểm tra service.name và processor |
| Request rate thấp hơn ứng dụng | Sampling hoặc spanmetrics đặt sau tail sampler | Kiểm tra pipeline branch và sampling |
| Latency histogram không có bucket | Histogram config hoặc metric type sai | Kiểm tra metric descriptor và exporter |
| SPM query chậm | Cardinality hoặc time range lớn | Giảm dimension, tối ưu retention và query |
| Metrics backend đầy nhanh | Label có trace ID, user ID hoặc URL động | Loại dimension cardinality cao |

## 15. Troubleshooting: SPM tốt nhưng Jaeger không khỏe

SPM có thể vẫn hiển thị dữ liệu cũ trong khi Jaeger ingestion hoặc Query service đang lỗi. Metrics backend có retention riêng và dashboard có thể tiếp tục hiển thị dữ liệu lịch sử.

Nếu SPM có dữ liệu mới nhưng trace không tìm thấy:

- Kiểm tra Jaeger storage exporter và write errors.
- Kiểm tra trace sampling/filtering có khác branch metrics không.
- Kiểm tra trace storage backend và retention.
- Kiểm tra Query service đang trỏ đúng storage.
- Kiểm tra index/refresh delay và trace ID.

Nếu SPM không cập nhật nhưng self-monitoring vẫn tốt:

- Kiểm tra spanmetrics connector.
- Kiểm tra metrics exporter và scrape/remote write.
- Kiểm tra metrics storage/query integration.
- Kiểm tra cardinality limit hoặc ingestion rejection ở metrics backend.

Không dùng một dashboard để suy ra trạng thái của toàn bộ pipeline.

## 16. Thiết kế pipeline để tách hai loại telemetry

Nên đặt tên và tổ chức rõ các luồng:

~~~text
Jaeger/Collector internal telemetry
    -> Prometheus scrape
    -> Jaeger health dashboard

Application spans
    -> trace storage exporter
    -> Jaeger trace query

Application spans
    -> spanmetrics connector
    -> metrics exporter
    -> metrics backend
    -> Jaeger SPM / RED dashboard
~~~

Có thể dùng cùng một Prometheus-compatible backend cho self-monitoring và SPM, nhưng nên tách job, labels, scrape targets hoặc metric namespaces để tránh nhầm lẫn. Nếu có remote write hoặc multi-tenant metrics backend, xác định rõ tenant và retention của từng nguồn.

Giữ pipeline có thể quan sát được: Collector phải tự xuất metrics của receiver, processor và exporter; metrics backend phải scrape được endpoint đó; dashboard phải có panel cho lỗi export và queue. Nếu chỉ giám sát ứng dụng qua SPM, pipeline có thể mất trace mà dashboard vẫn không giải thích được nguyên nhân.

## 17. Ví dụ truy vấn và dashboard

Các truy vấn dưới đây là ví dụ khái quát, cần thay tên metric/label theo dữ liệu thực tế.

Request rate theo service:

~~~promql
sum by (service_name) (
  rate(traces_spanmetrics_calls_total[5m])
)
~~~

Error rate theo service:

~~~promql
sum by (service_name) (
  rate(traces_spanmetrics_calls_total{status_code="STATUS_CODE_ERROR"}[5m])
)
/
sum by (service_name) (
  rate(traces_spanmetrics_calls_total[5m])
)
~~~

p95 duration:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name) (
    rate(traces_spanmetrics_duration_bucket[5m])
  )
)
~~~

Các tên như calls_total, duration_bucket, service_name và status_code chỉ minh họa. Connector version, namespace, exporter translation và naming convention có thể làm tên thực tế khác. Xác nhận metric type, labels, unit và semantics bằng metric exposition hoặc backend metadata trước khi tạo alert.

## 18. Quy trình triển khai và xác minh

1. Bật self-monitoring cho Jaeger/Collector bằng telemetry metrics và health endpoint phù hợp.
2. Xác nhận Prometheus hoặc metrics backend scrape được metrics của từng component.
3. Tạo dashboard health gồm receiver, processor, exporter, storage, Query và runtime.
4. Cấu hình spanmetrics connector trong traces pipeline nếu cần SPM.
5. Nối connector sang metrics pipeline và exporter.
6. Cấu hình Jaeger Query/UI metrics storage integration theo release.
7. Kiểm tra sampling/filtering để hiểu số liệu SPM đại diện cho toàn bộ hay sampled spans.
8. Chọn dimensions có cardinality kiểm soát.
9. Gửi trace mẫu gồm success, error và nhiều operation.
10. Xác nhận trace xuất hiện trong Jaeger và RED metrics xuất hiện trong metrics backend/SPM.
11. Tạo alert riêng cho Jaeger health và application SPM.
12. Kiểm thử lỗi exporter, metrics backend và Query service để xác minh dashboard phân biệt được nguyên nhân.

## 19. Checklist vận hành

Trước production, xác nhận:

- Dashboard Jaeger health tách khỏi dashboard SPM ứng dụng.
- Receiver, processor, exporter và storage có metrics quan sát được.
- Health, readiness và liveness có semantics đúng.
- Query service có synthetic check riêng nếu cần xác minh end-to-end.
- Spanmetrics connector và metrics exporter có trong đúng image.
- Jaeger SPM/query metrics storage được cấu hình theo đúng release.
- RED metrics được định nghĩa theo span kind và operation phù hợp.
- Sampling/filtering ảnh hưởng tới SPM đã được ghi nhận.
- Dimension không chứa trace ID, span ID hoặc giá trị cardinality cao.
- Histogram bucket và duration unit phù hợp workload.
- Metrics backend có scrape/ingest và retention đủ.
- Alert SPM và alert Jaeger health có runbook riêng.
- Có kiểm thử trace thành công, trace lỗi và tình huống backend down.
- Có cách đối chiếu log, metric, trace và thời điểm sự cố.

## 20. Kết luận

Giám sát sức khỏe Jaeger theo dõi khả năng vận hành của hệ thống tracing: nhận OTLP, xử lý span, export, storage, Query và tài nguyên tiến trình. SPM theo dõi hiệu năng của ứng dụng từ span metrics, thường qua RED gồm request rate, error rate và duration. Một hệ thống Jaeger khỏe không có nghĩa ứng dụng khỏe; SPM tốt cũng không chứng minh trace storage và Query service đang hoạt động tốt.

Với Jaeger v2, hãy xây hai góc nhìn riêng và liên kết chúng bằng service, environment, thời gian và trace ID. Theo dõi self-telemetry của Collector/Jaeger để phát hiện mất dữ liệu; dùng spanmetrics và metrics backend để quan sát hiệu năng ứng dụng; kiểm soát sampling, cardinality và histogram semantics. Khi hai lớp được đo riêng, nhóm vận hành có thể phân biệt sự cố của ứng dụng với sự cố của chính nền tảng tracing.
