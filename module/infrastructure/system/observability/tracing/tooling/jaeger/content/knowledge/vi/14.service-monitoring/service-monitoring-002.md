# Chỉ số RED: lưu lượng yêu cầu, tỷ lệ lỗi và thời lượng

Khi giám sát một service, ba câu hỏi cơ bản cần trả lời là: service đang xử lý bao nhiêu request, bao nhiêu request gặp lỗi và request mất bao lâu để hoàn tất? Bộ chỉ số RED (Rate, Errors, Duration) tập trung vào ba khía cạnh đó. RED giúp phát hiện nhanh service quá tải, tỷ lệ lỗi tăng hoặc latency xấu đi; trace trong Jaeger giúp đi sâu từ tín hiệu tổng quan đến request và span cụ thể.

Trong module Jaeger v2, trace được tiếp nhận qua OpenTelemetry/OTLP, xử lý trong pipeline và lưu để truy vấn. Jaeger cung cấp ngữ cảnh phân tán ở mức trace/span. RED metrics thường được thu thập bằng OpenTelemetry Metrics SDK hoặc instrumentation của framework, sau đó gửi đến metrics backend như Prometheus. Có thể dùng metrics để phát hiện bất thường và dùng trace Jaeger để điều tra nguyên nhân. Không nên mặc định rằng lưu trace trong Jaeger tự động tạo ra bộ RED metrics đầy đủ hoặc rằng số trace được lưu chính là số request thực tế.

## 1. RED gồm ba chỉ số nào?

| Thành phần | Câu hỏi | Đơn vị thường dùng | Ý nghĩa |
|---|---|---|---|
| Rate | Service xử lý bao nhiêu request trong một đơn vị thời gian? | request/giây (req/s) | Đo tải và xu hướng lưu lượng |
| Errors | Bao nhiêu request thất bại hoặc có kết quả không mong muốn? | error/s và error rate (%) | Đo độ tin cậy của service |
| Duration | Request mất bao lâu để hoàn tất? | mili giây hoặc giây | Đo hiệu năng và độ trễ |

RED thường được tính cho từng service và operation/route đã chuẩn hóa. Có thể tách theo phương thức HTTP, loại RPC hoặc nhóm nghiệp vụ, nhưng cần giữ số chiều ở mức kiểm soát để metrics backend không phát sinh quá nhiều time series.

## 2. Rate – lưu lượng yêu cầu

Rate là số request được xử lý trong một khoảng thời gian. Với counter tăng dần, tốc độ thường được tính bằng mức tăng của counter chia cho thời gian quan sát. Trong Prometheus, hàm rate() ước lượng tốc độ tăng mỗi giây từ một counter trong cửa sổ đã chọn.

Ví dụ, một service nhận 3.000 request trong 5 phút có rate trung bình xấp xỉ 10 request/giây. Rate có thể tăng đột biến trong một khoảng ngắn dù giá trị trung bình 5 phút vẫn thấp, vì vậy dashboard thường dùng nhiều cửa sổ như 1 phút, 5 phút và 1 giờ tùy mục tiêu giám sát.

Nên đo Rate ở ranh giới server/inbound để trả lời service nhận bao nhiêu request. Có thể đo thêm client/outbound để biết service gọi dependency bao nhiêu lần. Hai số liệu có mục đích khác nhau: một request inbound có thể tạo nhiều request outbound do fan-out hoặc retry.

Các cách phân tích Rate:

- So sánh hiện tại với baseline theo giờ/ngày để phát hiện traffic spike hoặc sụt giảm bất thường.
- Phân tách theo service và operation để xác định nơi tải tăng.
- So sánh request inbound với request outbound để phát hiện fan-out hoặc retry tăng.
- Theo dõi request đang hoạt động cùng rate để nhận biết service bị nghẽn.
- Đối chiếu với CPU, memory, connection pool và queue depth để hiểu khả năng đáp ứng.

Rate giảm đột ngột không nhất thiết có nghĩa hệ thống khỏe hơn. Có thể client không gửi request, gateway lỗi, service không nhận traffic hoặc telemetry bị mất. Cần so sánh với số liệu ở lớp trước và sau service.

## 3. Errors – số lượng và tỷ lệ lỗi

Errors đo số request có kết quả thất bại theo định nghĩa của service. Có thể theo dõi cả số lỗi mỗi giây và tỷ lệ lỗi trên tổng số request:

\[
\text{Error rate} = \frac{\text{Error requests}}{\text{Total requests}} \times 100\%
\]

Ví dụ, nếu service xử lý 2.000 request trong 5 phút và 40 request được phân loại là lỗi, error rate là 2%. Nên hiển thị cả error rate và error count: tỷ lệ có thể cao khi lưu lượng rất thấp, còn số lỗi tuyệt đối có thể tăng mạnh khi traffic lớn dù tỷ lệ không đổi.

Định nghĩa lỗi cần phù hợp với semantics của ứng dụng:

- Với HTTP, có thể xem 5xx là lỗi server; 4xx cần được phân loại theo nghiệp vụ vì một số mã là kết quả hợp lệ như validation hoặc authorization.
- Với gRPC, cần phân loại status code theo hợp đồng service; không phải mọi status khác OK đều có cùng ý nghĩa vận hành.
- Với messaging, cần phân biệt message được retry, dead-letter, reject hoặc xử lý thành công sau retry.
- Với thao tác nghiệp vụ, một HTTP 200 có thể vẫn chứa kết quả thất bại ở lớp domain; cần metric riêng nếu điều đó quan trọng.

Không nên chỉ đếm span có status ERROR rồi gọi đó là số request lỗi. Một request có thể tạo nhiều span lỗi; ngược lại, lỗi có thể được biểu diễn ở root span nhưng không xuất hiện ở span con. RED Errors nên được instrument tại ranh giới request hoặc từ metric có semantics rõ ràng.

## 4. Duration – thời lượng request

Duration đo thời gian từ khi request bắt đầu đến khi hoàn tất tại một ranh giới xác định. Với HTTP server, đó thường là thời gian xử lý request ở server. Với client, duration có thể bao gồm thời gian chờ network, server và response. Cần đặt tên metric và ranh giới đo rõ ràng để tránh so sánh hai loại thời lượng khác nhau.

Không nên chỉ theo dõi trung bình (average). Average có thể che khuất một nhóm request rất chậm. Nên dùng histogram để tính các percentile như:

- p50: một nửa request hoàn tất nhanh hơn hoặc bằng giá trị này.
- p90: 90% request hoàn tất nhanh hơn hoặc bằng giá trị này.
- p95: 95% request hoàn tất nhanh hơn hoặc bằng giá trị này.
- p99: 99% request hoàn tất nhanh hơn hoặc bằng giá trị này.

Ví dụ p50 là 80 ms nhưng p99 là 2.500 ms cho thấy phần lớn request nhanh, nhưng một nhóm nhỏ gặp độ trễ rất cao. Khi đó cần xem phân bố theo route, dependency, vùng triển khai hoặc phiên bản.

Histogram giữ số lượng quan sát trong các bucket và tổng quan sát, cho phép metrics backend tổng hợp dữ liệu từ nhiều instance. Summary/quantile được tính riêng tại từng instance thường khó tổng hợp chính xác thành percentile toàn service; chọn loại instrument phù hợp với metrics backend.

## 5. Instrument RED bằng OpenTelemetry Metrics

OpenTelemetry cung cấp API metrics để ứng dụng ghi nhận request count và duration. Các HTTP semantic conventions hiện đại định nghĩa metric như http.server.request.duration (histogram, đơn vị giây) và các thuộc tính mô tả method, route, status code, server address. Tên metric xuất ra backend có thể được chuẩn hóa khác nhau bởi exporter hoặc Prometheus translation; hãy kiểm tra tên thực tế trong metrics endpoint.

Một cách instrument ở mức khái niệm:

1. Tăng counter khi một request hoàn tất tại ranh giới server.
2. Ghi duration vào histogram bằng đơn vị giây.
3. Gắn các thuộc tính có cardinality thấp như service, route template, method và outcome.
4. Phân loại kết quả thành success/error theo quy ước đã thống nhất.
5. Export metrics đến metrics backend qua OpenTelemetry Collector hoặc exporter phù hợp.

Ví dụ code Java minh họa cách tạo counter và histogram bằng OpenTelemetry Metrics API:

    import io.opentelemetry.api.OpenTelemetry;
    import io.opentelemetry.api.common.Attributes;
    import io.opentelemetry.api.metrics.DoubleHistogram;
    import io.opentelemetry.api.metrics.LongCounter;
    import io.opentelemetry.api.metrics.Meter;

    public final class RequestMetrics {
        private final LongCounter requests;
        private final DoubleHistogram duration;

        public RequestMetrics(OpenTelemetry openTelemetry) {
            Meter meter = openTelemetry.getMeter("com.example.orders");
            this.requests = meter.counterBuilder("http.server.requests")
                .setDescription("Completed inbound HTTP requests")
                .setUnit("{request}")
                .build();
            this.duration = meter.histogramBuilder("http.server.request.duration")
                .setDescription("Inbound HTTP request duration")
                .setUnit("s")
                .build();
        }

        public void record(String method, String route, String outcome,
                           double durationSeconds) {
            Attributes attributes = Attributes.builder()
                .put("http.request.method", method)
                .put("http.route", route)
                .put("request.outcome", outcome)
                .build();
            requests.add(1, attributes);
            duration.record(durationSeconds, attributes);
        }
    }

Đây là ví dụ API để minh họa instrument; trong ứng dụng thực tế, nên ưu tiên instrumentation HTTP server có sẵn của Java agent hoặc framework để tránh đếm trùng. Nếu framework đã phát metric request/duration, không thêm counter thủ công cho cùng ranh giới mà chưa xác định cách đối chiếu. Tên instrument tùy chỉnh cũng cần theo naming convention của tổ chức và không được nhầm với tên semantic convention chuẩn.

## 6. Cardinality: chọn nhãn vừa đủ

Metrics backend tạo một time series cho mỗi tổ hợp nhãn. Nếu gắn các giá trị thay đổi theo từng request, số time series có thể tăng rất nhanh.

Nhãn thường phù hợp:

- service.name hoặc service label ổn định.
- http.request.method.
- http.route đã chuẩn hóa, ví dụ /orders/{orderId} thay vì /orders/839102.
- http.response.status_code hoặc nhóm outcome.
- deployment.environment.name.

Tránh dùng các giá trị có cardinality cao làm label:

- User ID, order ID, session ID hoặc request ID.
- URL đầy đủ chứa query string hoặc ID động.
- Trace ID hoặc span ID.
- Exception message, SQL query đầy đủ hoặc nội dung tùy ý.

Trace ID nên được dùng để liên kết metrics với trace qua exemplar nếu metrics backend và instrumentation hỗ trợ. Không nên thêm trace ID thành label của counter/histogram vì mỗi request có thể tạo một series riêng.

## 7. Ví dụ truy vấn RED bằng PromQL

Giả sử metrics backend nhận counter http_server_requests_total với nhãn service, route và outcome, cùng histogram http_server_request_duration_seconds_bucket. Tên metric và label trong ví dụ là quy ước minh họa; cần thay bằng tên thực tế do exporter đang dùng tạo ra.

**Rate – request mỗi giây:**

    sum by (service) (
      rate(http_server_requests_total[5m])
    )

**Errors – error rate theo service:**

    sum by (service) (
      rate(http_server_requests_total{outcome="error"}[5m])
    )
    /
    sum by (service) (
      rate(http_server_requests_total[5m])
    )

**Duration – p95 theo service:**

    histogram_quantile(
      0.95,
      sum by (service, le) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

**Duration – p99 theo route:**

    histogram_quantile(
      0.99,
      sum by (service, route, le) (
        rate(http_server_request_duration_seconds_bucket[5m])
      )
    )

Khi tổng hợp histogram, giữ nhãn bucket le trong phép sum by. Nếu dùng metric native histogram hoặc backend khác, cú pháp truy vấn có thể khác. Error rate cũng cần xử lý trường hợp tổng request bằng 0 để dashboard không hiển thị giá trị gây hiểu nhầm.

## 8. RED cho inbound và outbound dependency

Một service có thể nhận một request nhưng tạo nhiều lời gọi ra ngoài. Nên tách hai nhóm:

| Nhóm metric | Ranh giới đo | Dùng để |
|---|---|---|
| Server RED | Request đi vào service | Đo tải, độ tin cậy và latency mà caller nhìn thấy ở service đó |
| Client RED | Lời gọi service/dependency đi ra | Đo dependency nào được gọi nhiều, lỗi hoặc chậm |

Ví dụ checkout-service nhận 100 request/giây nhưng mỗi request gọi inventory hai lần và payment một lần. Client call rate có thể là 300 call/giây dù server request rate chỉ là 100 request/giây. Nếu retry tăng, outbound rate có thể tăng mà inbound rate không đổi.

Không cộng server request rate và client call rate thành một tổng lưu lượng duy nhất. Chúng đo các ranh giới khác nhau và có thể đếm hai phía của cùng một lời gọi. Khi điều tra, dùng server RED để xác định service đang gặp vấn đề, rồi dùng client RED và trace để xác định dependency liên quan.

## 9. Kết hợp RED metrics với trace Jaeger

Metrics và trace phục vụ hai mục đích bổ sung:

- RED metrics cho biết vấn đề xảy ra ở service/operation nào, bắt đầu khi nào và ảnh hưởng bao nhiêu request.
- Trace cho biết một request cụ thể đi qua những span nào, dependency nào chậm hoặc lỗi và quan hệ cha-con ra sao.

Luồng liên kết điển hình:

    Ứng dụng và OpenTelemetry
       |                         |
       | Metrics                 | Traces qua OTLP
       v                         v
    Prometheus              Jaeger v2
       |                         |
       v                         v
    Dashboard/alert  ---->  Chọn trace đại diện
                                 |
                                 v
                          Phân tích span/dependency

Ví dụ quy trình điều tra:

1. Dashboard cho thấy p95 của POST /orders tăng từ 200 ms lên 1.400 ms.
2. Error rate của route cũng tăng từ 0,2% lên 4%.
3. Lọc trace trong Jaeger theo service, operation và khoảng thời gian tương ứng.
4. Mở một số trace lỗi và trace chậm; kiểm tra span payment, inventory hoặc database.
5. So sánh nhiều trace để xác định dependency có vấn đề lặp lại.
6. Đối chiếu metrics của dependency và log theo trace ID để xác nhận nguyên nhân.

Nếu metrics backend hỗ trợ exemplars, histogram observation có thể mang trace ID để mở trace tương ứng. Exemplar liên kết một số quan sát metrics với trace mẫu; nó không biến toàn bộ metrics thành trace và không bảo đảm mọi request đều có exemplar.

## 10. Sampling ảnh hưởng đến RED như thế nào?

RED metrics được instrument độc lập với trace sampling có thể đếm toàn bộ request, kể cả request không được chọn trace. Đây là mô hình nên ưu tiên cho Rate, Errors và Duration ở mức service.

Nếu tính RED từ trace đã được sampling, số liệu có thể bị thiên lệch:

- Head sampling theo tỷ lệ có thể tạo ước lượng nếu policy thực sự ngẫu nhiên và có metadata về sampling, nhưng vẫn có sai số.
- Tail sampling ưu tiên lỗi/chậm làm tập trace lưu lại không còn đại diện cho phân bố request; error rate hoặc p95 tính từ tập này có thể bị phóng đại.
- Filter trong Collector có thể loại một nhóm span hoặc trace theo điều kiện, làm số liệu từ trace storage không còn tương đương traffic đầu vào.
- Trace thiếu span do exporter hoặc context propagation lỗi có thể làm phân tích dependency sai.

Vì vậy, không nên lấy số trace trong Jaeger chia cho thời gian rồi gọi đó là request rate tổng thể. Dùng counter/histogram metrics được instrument tại ranh giới request để tính RED; dùng trace đã chọn để điều tra chi tiết.

## 11. Chọn cửa sổ thời gian và percentile phù hợp

Cửa sổ truy vấn ảnh hưởng cách nhìn thấy biến động:

- Cửa sổ ngắn phản ứng nhanh với spike nhưng có thể nhiễu khi traffic thấp.
- Cửa sổ dài ổn định hơn nhưng có thể che khuất sự cố ngắn.
- p50 mô tả trải nghiệm điển hình; p95/p99 giúp thấy tail latency.
- Khi traffic ít, p99 có thể dao động mạnh do số lượng mẫu nhỏ.

Nên dùng cửa sổ phù hợp với tốc độ cập nhật dashboard và thời gian phát hiện sự cố. Khi đặt alert, kết hợp ngưỡng với thời gian duy trì (for duration) và điều kiện request volume tối thiểu nếu cần để tránh cảnh báo từ vài request lẻ.

## 12. Dùng RED làm SLI và theo dõi SLO

RED có thể cung cấp các chỉ số cấp dịch vụ để xây dựng Service Level Indicator (SLI):

- Availability/error SLI: tỷ lệ request thành công theo định nghĩa nghiệp vụ.
- Latency SLI: tỷ lệ request hoàn tất dưới một ngưỡng thời gian.
- Traffic: bối cảnh để hiểu mẫu số và mức độ ảnh hưởng.

Ví dụ SLO: 99,9% request hợp lệ hoàn tất thành công trong 30 ngày; hoặc 95% request của một route hoàn tất dưới 300 ms. Cần định nghĩa rõ request nào nằm trong phạm vi, mã lỗi nào được tính và cách xử lý request bị hủy bởi client.

Error budget là phần request được phép không đạt SLO trong kỳ. Khi error budget tiêu thụ nhanh, nhóm vận hành có thể ưu tiên ổn định service hơn việc phát hành thay đổi rủi ro. Jaeger hỗ trợ điều tra trace mẫu của request lỗi/chậm; metrics backend cung cấp mẫu số và xu hướng để đánh giá SLO.

## 13. Các lỗi thường gặp khi triển khai RED

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Request rate cao gấp đôi dự kiến | Đếm cả inbound và outbound hoặc instrument trùng | Chọn ranh giới server cho request rate và kiểm tra duplicate instrumentation |
| Error rate tăng bất thường | Phân loại mọi 4xx hoặc mọi gRPC non-OK thành lỗi | Định nghĩa error theo semantics nghiệp vụ và protocol |
| p95/p99 thấp hơn trải nghiệm thực | Histogram thiếu bucket phù hợp hoặc chỉ đo một phần request | Kiểm tra bucket, instrumentation và sampling/filters |
| Metrics cardinality tăng mạnh | Gắn user ID, request ID, trace ID hoặc URL động làm label | Dùng route template và label có cardinality thấp |
| RED từ trace khác metrics | Trace sampling hoặc tail policy làm mẫu không đại diện | Dùng metrics độc lập để tính RED tổng thể |
| Một service không có metric | Instrumentation chưa bật, exporter lỗi hoặc scrape thất bại | Kiểm tra SDK, Collector/exporter và metrics backend |
| Latency client cao nhưng server thấp | Network, queue, proxy hoặc thời gian chờ trước server | Đối chiếu client/server span và hạ tầng trung gian |
| Dashboard có rate nhưng thiếu errors | Metric không có outcome/status hoặc policy phân loại thiếu | Bổ sung thuộc tính outcome ổn định tại ranh giới request |

## 14. Thực hành tốt

- Instrument RED ở ranh giới request server và phân biệt riêng client/dependency metrics.
- Định nghĩa thống nhất thế nào là request lỗi theo HTTP, gRPC và nghiệp vụ.
- Dùng counter cho số request và histogram cho duration; theo dõi p50, p95 và p99 phù hợp.
- Dùng route template và nhãn cardinality thấp; không dùng trace ID/request ID làm label.
- Theo dõi cả error rate và error count để tránh hiểu sai khi traffic thay đổi.
- Dùng metrics không sampling làm nguồn SLI chính; dùng Jaeger trace để điều tra request cụ thể.
- Liên kết metrics với trace qua exemplar nếu backend hỗ trợ.
- Tách inbound server rate và outbound client call rate để tránh đếm trùng.
- Đặt dashboard theo service/operation/environment và thống nhất cửa sổ thời gian.
- Kiểm tra instrumentation không tạo metric hoặc span trùng ở cùng ranh giới.
- Theo dõi exporter, scrape failures và missing series để phân biệt service không có traffic với telemetry bị mất.

## 15. Tóm tắt

RED gồm Rate (lưu lượng request), Errors (số lượng/tỷ lệ lỗi) và Duration (thời lượng request). Rate cho biết tải, Errors phản ánh độ tin cậy, còn Duration cho biết trải nghiệm latency; nên dùng counter và histogram tại ranh giới request để thu thập các chỉ số này. Cần phân loại lỗi theo semantics của service, theo dõi percentile và giữ cardinality của nhãn ở mức thấp.

Trong kiến trúc Jaeger v2, OpenTelemetry Metrics cung cấp RED cho metrics backend, còn OTLP traces được gửi đến Jaeger để phân tích span và dependency. Không dùng số trace đã sampling làm request rate hoặc error rate tổng thể. Hãy dùng RED để phát hiện service/operation bất thường, chọn trace đại diện trong Jaeger để điều tra và đối chiếu metrics, logs cùng span details để xác nhận nguyên nhân.
