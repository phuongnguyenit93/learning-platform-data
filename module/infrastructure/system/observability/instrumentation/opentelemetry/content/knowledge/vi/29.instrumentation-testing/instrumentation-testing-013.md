# Kiểm thử toàn luồng và kiểm tra dữ liệu nhạy cảm

Instrumentation OpenTelemetry chỉ đáng tin cậy khi dữ liệu đi qua toàn bộ pipeline đúng như thiết kế và không làm lộ thông tin cần bảo vệ. Một unit test có thể xác nhận span được tạo đúng trong process, nhưng chưa chứng minh Java/Spring Boot gửi được OTLP đến Collector, Collector giữ đúng Resource và trace context, hoặc backend nhận được dữ liệu có thể truy vấn. Tương tự, kiểm tra một attribute đã bị xóa chưa đủ để chứng minh token không xuất hiện trong exception message, log body, URL, baggage hay một signal khác.

Kiểm thử toàn luồng cần dựng một môi trường cô lập, phát request có dữ liệu giả lập, thu traces/metrics/logs tại điểm nhận kiểm thử và kiểm tra cả điều kiện tích cực lẫn điều kiện cấm. Cách làm này xác nhận được đường đi của telemetry, mối liên kết giữa các signal và chính sách bảo vệ dữ liệu.

Bài này trình bày cách thiết kế end-to-end test cho ứng dụng Java/Spring Boot, dựng OTLP test pipeline, tạo canary marker giả lập để phát hiện rò rỉ, kiểm tra redaction ở từng signal, xử lý các failure mode và đưa bộ kiểm thử vào CI.

## 1. Mục tiêu của kiểm thử toàn luồng

Một end-to-end telemetry test cần chứng minh bốn điều:

1. Ứng dụng tạo đúng telemetry khi xử lý một request đại diện.
2. Telemetry đi qua SDK, OTLP receiver, Collector processors và exporter đến test sink.
3. Traces, metrics và logs giữ đúng Resource, semantics và correlation fields theo contract.
4. Dữ liệu nhạy cảm bị cấm không xuất hiện ở bất kỳ điểm quan sát nào trong pipeline.

Luồng kiểm thử:

~~~text
Test client
    |
    | HTTP request + synthetic canary values
    v
Spring Boot application
    |
    | Java Agent / SDK instrumentation
    | traces + metrics + logs
    v
OTLP receiver
    |
    v
OpenTelemetry Collector
    | memory limiter
    | redaction / transform / filter
    | batch / routing
    v
Capturing test sink
    |
    +-- decoded traces
    +-- decoded metrics
    +-- decoded logs
    |
    v
Assertions
    | expected telemetry exists
    | trace context is correlated
    | forbidden canary values are absent
    v
PASS / FAIL
~~~

Test sink là một receiver hoặc exporter giả lập chỉ dùng trong môi trường kiểm thử. Nó cho phép đọc dữ liệu đã đi qua Collector mà không gửi telemetry đến backend production.

### 1.1. Phân biệt các tầng cần kiểm tra

| Tầng | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Application | Request có tạo đúng span, metric và log không? | SDK test exporter/reader hoặc OTLP capture |
| SDK exporter | Dữ liệu có được gửi qua OTLP không? | Request nhận tại test receiver |
| Collector receiver | Collector có nhận đủ signal không? | Receiver/exporter counters hoặc captured records |
| Collector processors | Redaction, filter và transform có đúng không? | So sánh input với output |
| Collector exporter | Output có đến đúng test sink không? | Captured OTLP records |
| Backend adapter | Dữ liệu có được chuyển thành fields có thể truy vấn không? | Backend test index/query |
| Privacy | Canary marker có xuất hiện ở đâu không? | Quét tất cả records và output paths |

Không dùng một test duy nhất để thay thế mọi tầng. Unit test giúp khoanh vùng instrumentation; end-to-end test kiểm tra sự phối hợp giữa các thành phần.

### 1.2. Tiêu chí PASS phải có cả positive và negative assertions

Positive assertion xác nhận dữ liệu mong đợi tồn tại, ví dụ server span, request counter, log lỗi và Resource identity. Negative assertion xác nhận dữ liệu không được phép tồn tại, ví dụ bearer token, password giả lập, email marker hoặc request body bị cấm.

Chỉ kiểm tra “không tìm thấy token” có thể khiến test pass dù telemetry không được export. Chỉ kiểm tra “có span” có thể khiến test pass dù span chứa secret. Cần có cả hai nhóm assertion trong cùng kịch bản.

## 2. Xác định dữ liệu nhạy cảm và phạm vi kiểm tra

Trước khi viết test, lập danh sách dữ liệu có thể đi vào instrumentation. Nguồn dữ liệu thường gặp trong ứng dụng Java/Spring Boot:

- HTTP headers: Authorization, Cookie, API key và custom headers.
- URL: query parameters, path segments và fragment nếu có.
- Request/response body: JSON, form data hoặc message payload.
- SQL: câu lệnh, bind parameters và database error.
- Exception: message, stack trace và nested cause.
- Logs: message format, structured fields, MDC và diagnostic context.
- Baggage: key-value được propagate xuyên dịch vụ.
- Business attributes: email, phone, account/order identifier hoặc dữ liệu thanh toán.
- Resource metadata: environment, host, container và service identity.

Không phải mọi dữ liệu định danh đều có cùng mức độ nhạy cảm. Tổ chức cần xác định phân loại và policy riêng. Bài kiểm thử dùng các marker tổng hợp để chứng minh policy được thực thi mà không cần đưa dữ liệu thật vào test.

### 2.1. Lập bảng allowlist và denylist

Một policy rõ ràng cần phân biệt field được phép, field cần biến đổi và field bị cấm.

| Field | Chính sách minh họa | Cách kiểm tra |
|---|---|---|
| service.name | Allow | Resource có service identity đúng |
| http.request.method | Allow | Giá trị method chuẩn hóa |
| http.route | Allow sau chuẩn hóa | Route template không chứa ID thực |
| http.response.status_code | Allow | Giá trị số đúng |
| authorization | Deny | Không có trong spans, logs, baggage hoặc output |
| cookie | Deny | Không xuất raw cookie |
| user.email | Deny hoặc redact | Không còn giá trị gốc |
| order.id | Theo policy; ưu tiên loại hoặc token hóa | Không đưa vào metric dimensions |
| exception.type | Allow nếu cần | Tên loại lỗi ổn định |
| exception.message | Restricted | Chỉ cho phép nội dung đã làm sạch |
| request.body | Deny mặc định | Không xuất payload |
| database query | Theo policy | Không có bind values hoặc literal nhạy cảm |

Allowlist thường dễ kiểm soát hơn khi chỉ cho phép các field đã được xem xét. Denylist vẫn hữu ích để bắt những field rủi ro đã biết, nhưng có thể bỏ sót key mới hoặc cách biểu diễn khác.

### 2.2. Kiểm tra tên field lẫn giá trị field

Redaction theo tên key có thể bỏ sót dữ liệu nếu cùng một giá trị xuất hiện trong field khác. Ví dụ token bị loại khỏi `http.request.header.authorization` nhưng vẫn nằm trong exception message hoặc log body.

Vì vậy cần hai loại assertion:

- Key assertion: field bị cấm không xuất hiện hoặc đã được đổi tên/xóa theo policy.
- Value assertion: nội dung canary không xuất hiện ở bất kỳ field nào, kể cả field không dự kiến.

## 3. Dùng canary marker giả lập

Canary marker là chuỗi giả lập có thể nhận diện duy nhất, được đưa vào request để phát hiện rò rỉ. Nó không phải credential thật và không có quyền truy cập vào hệ thống.

Ví dụ marker theo từng nguồn:

~~~text
CANARY_AUTH_<random>
CANARY_COOKIE_<random>
CANARY_EMAIL_<random>
CANARY_BODY_<random>
CANARY_SQL_<random>
CANARY_BAGGAGE_<random>
~~~

Trong test thực tế, tạo suffix ngẫu nhiên cho mỗi lần chạy để tránh nhầm với dữ liệu từ lần trước. Không dùng token production, email thật, password thật hoặc API key đang hoạt động.

### 3.1. Đưa marker vào nhiều đường dữ liệu

Một kịch bản có thể gửi:

- Authorization header chứa `CANARY_AUTH`.
- Cookie header chứa `CANARY_COOKIE`.
- Query parameter chứa `CANARY_QUERY`.
- JSON body có field chứa `CANARY_BODY`.
- Baggage header chứa `CANARY_BAGGAGE`.
- Giá trị test dùng làm bind parameter cho database để xác nhận SQL instrumentation không ghi literal.
- Exception test được tạo có message chứa `CANARY_EXCEPTION`.

Không phải tất cả marker đều cần đi qua cùng một request. Tách test case theo nguồn giúp xác định đường rò rỉ nhanh hơn.

### 3.2. Marker phải có dạng dễ tìm nhưng không kích hoạt parser đặc biệt

Dùng chữ cái, số và dấu phân cách đơn giản. Tránh marker có thể bị hiểu là JSON syntax, SQL command hoặc header delimiter. Nếu kiểm tra URL encoding hoặc JSON escaping, tạo các biến thể có chủ đích và xác nhận test sink decode trước khi so sánh.

### 3.3. Canary marker không phải biện pháp bảo mật

Marker chỉ là dữ liệu kiểm thử. Nó giúp phát hiện policy không hoạt động trong pipeline, nhưng không thay thế threat modeling, data classification, access control, encryption, retention policy hoặc review cấu hình production.

## 4. Dựng môi trường end-to-end cô lập

Môi trường test nên có các thành phần:

- Spring Boot application được khởi động với cấu hình test.
- Java Agent hoặc SDK version giống cấu hình dự kiến triển khai.
- OpenTelemetry Collector dùng cấu hình gần production.
- Test sink có thể nhận và giữ telemetry.
- Downstream service giả lập nếu cần kiểm tra propagation.
- Database test hoặc container tạm thời nếu cần kiểm tra JDBC instrumentation.

~~~text
CI test job
  |
  +-- Start Spring Boot service
  |
  +-- Start mock inventory/payment services
  |
  +-- Start test database
  |
  +-- Start Collector with test config
  |       |
  |       +-- OTLP receiver
  |       +-- production-like processors
  |       +-- test exporter
  |
  +-- Start capturing sink
  |
  +-- Send test requests with canary markers
  |
  +-- Wait for flush / export completion
  |
  +-- Assert records and scan for leakage
  |
  +-- Stop all test components
~~~

Các container và network của test nên được tạo theo từng job hoặc test suite, có tên riêng và cleanup khi hoàn tất. Không kết nối test sink vào production tenant.

### 4.1. Cấu hình Collector phải gần với production

Dùng cùng loại receiver, processors, redaction rules, routing và exporter behavior như production khi có thể. Thay backend exporter bằng test sink hoặc test receiver. Nếu test dùng một cấu hình khác hoàn toàn, nó có thể pass dù cấu hình production bị sai.

Quản lý khác biệt bằng một cấu hình test có chủ đích:

- Giữ nguyên các processor và policy cần kiểm chứng.
- Thay endpoint backend bằng test sink.
- Dùng TLS test certificate hoặc transport phù hợp với CI.
- Tắt các exporter phụ có thể gửi ra ngoài.
- Dùng resource limits tương đương khi kiểm thử backpressure.

### 4.2. Không dùng debug output làm bằng chứng duy nhất

Debug exporter hữu ích để quan sát nhanh trong môi trường local, nhưng output dạng text không luôn phản ánh đầy đủ wire payload hoặc backend mapping. Ngoài ra, debug output có thể in cả dữ liệu nhạy cảm vào CI logs.

Ưu tiên test sink nhận OTLP và trả về decoded records. Nếu buộc phải dùng debug exporter, chỉ dùng marker tổng hợp, giới hạn quyền truy cập và không lưu output lâu hơn cần thiết.

### 4.3. Test sink cần giữ đủ dữ liệu để kiểm tra

Một capturing sink nên cung cấp:

- Danh sách ResourceSpans và SpanData.
- ResourceMetrics, MetricData và datapoints.
- ResourceLogs và LogRecord.
- Instrumentation Scope.
- Trace ID, Span ID, parent context và exemplars khi có.
- Thứ tự nhận hoặc timestamp để hỗ trợ điều tra.
- Khả năng reset state giữa các test.

Nếu sink chỉ giữ message body mà bỏ Resource hoặc attributes, test sẽ không thể xác nhận đầy đủ contract.

## 5. Kiểm tra traces end-to-end

Traces cần được kiểm tra cả cấu trúc, quan hệ và dữ liệu nhạy cảm.

### 5.1. Positive assertions

Với request thành công, xác nhận:

- Có server span tương ứng HTTP operation.
- Span Kind là SERVER.
- Span name dùng method và route template ổn định.
- Resource có service.name và environment đúng.
- Business span có parent đúng.
- Client spans có mặt cho dependency calls được instrument.
- Trace ID thống nhất xuyên các service.
- Span status phản ánh kết quả theo contract.
- Span kết thúc sau khi operation hoàn tất.

Không assert tổng số spans quá cứng nếu Java Agent version có thể thêm instrumentation spans hợp lệ. Hãy xác định các span bắt buộc và kiểm tra graph/attributes quan trọng.

### 5.2. Negative assertions

Quét tất cả trường có thể chứa dữ liệu:

- Span name.
- Span attributes.
- Span events và event attributes.
- Span links và link attributes.
- Status description nếu implementation có dùng.
- Resource attributes.
- Instrumentation Scope metadata.
- Exception type/message/stack trace.
- Baggage được ghi vào spans.
- HTTP URL, query string và header attributes.

Một secret có thể bị ghi vào event hoặc exception dù span attributes đã được redaction. Test phải duyệt toàn bộ cấu trúc span.

### 5.3. Kiểm tra route và URL

Gửi request đến route có ID giả lập và query parameter có canary marker. Xác nhận span name và `http.route` dùng route template. Nếu policy không cho phép URL query, kiểm tra `url.full`, `url.query` hoặc field tương ứng không chứa marker.

Đừng chỉ kiểm tra `http.route`; Java Agent hoặc HTTP instrumentation có thể ghi thêm URL attributes. Kiểm tra các field thực tế được tạo bởi version đang chạy.

## 6. Kiểm tra metrics end-to-end

Metrics thường không chứa payload request, nhưng attributes hoặc exemplars vẫn có thể mang thông tin không mong muốn.

### 6.1. Positive assertions

Kiểm tra:

- Metric name, description và unit đúng contract.
- Instrument type và aggregation đúng.
- Resource identity phù hợp với service.
- Datapoint có giá trị mong đợi sau request.
- Dimensions chỉ chứa các key đã cho phép.
- Histogram boundaries/temporality phù hợp với cấu hình.
- Exemplars được giữ nếu contract yêu cầu metric-to-trace navigation.

### 6.2. Negative assertions

Quét:

- Resource attributes của metric.
- Metric name và description nếu có dynamic value.
- Datapoint attributes.
- Exemplars và filtered attributes.
- Scope metadata.

Xác nhận không có canary marker, request ID, email hoặc identifier duy nhất trong metric dimensions nếu policy cấm. Chỉ kiểm tra tên key chưa đủ vì một canary có thể được gắn dưới key không dự kiến.

### 6.3. Kiểm tra cardinality bằng nhiều request

Gửi nhiều request có order ID khác nhau nhưng cùng route template. Số attribute combinations không được tăng theo từng ID.

Ví dụ, 100 request đến `/orders/{orderId}` phải được nhóm theo route template. Nếu mỗi order ID tạo một metric series, test cần thất bại.

Để kiểm tra, so sánh tập datapoint attribute sets hoặc số series ở test reader/backend test sau một lô request có ID khác nhau.

## 7. Kiểm tra logs end-to-end

Logs có nhiều vị trí có thể chứa dữ liệu nhạy cảm: message body, structured attributes, MDC, exception message và fields do logging bridge thêm vào.

### 7.1. Positive assertions

Với log được phát trong active span, kiểm tra:

- Body hoặc event name phù hợp.
- Severity đúng.
- Resource service identity đúng.
- Trace ID bằng Trace ID của current span.
- Span ID bằng Span ID của current span.
- Logger name hoặc error.type đúng nếu contract yêu cầu.
- Timestamp nằm trong khoảng hợp lý so với request.

Log ngoài request context có thể không có Trace ID/Span ID. Test cần phân biệt log thuộc trace với startup hoặc scheduler log.

### 7.2. Negative assertions

Quét:

- Body.
- Log attributes.
- Resource attributes.
- Scope name/version nếu có dynamic metadata.
- Exception message và stack trace.
- MDC fields.
- Structured JSON output.
- Raw stdout/stderr nếu hệ thống thu log từ container output.

Trace ID và Span ID là correlation fields, không phải secret; tuy nhiên test vẫn cần xác nhận chúng không bị thay bằng marker hoặc dữ liệu sai.

Một pipeline có thể export OpenTelemetry Logs đúng nhưng đồng thời ghi cùng message ra stdout. Nếu production log agent thu stdout, chỉ quét OTLP sink là chưa đủ. Test cần kiểm tra cả đường log thực tế được vận hành.

## 8. Kiểm tra context propagation và baggage

Trace context và baggage đi qua ranh giới dịch vụ. Kiểm thử phải xác nhận context được truyền đúng và dữ liệu baggage không vượt policy.

### 8.1. HTTP propagation

Dùng hai service test hoặc một downstream mock. Xác nhận:

1. Client span được tạo ở service gọi.
2. Outbound request có `traceparent` hợp lệ.
3. Downstream extract context.
4. Server span có cùng Trace ID.
5. Parent Span ID của server span trỏ đến client span theo propagation model.
6. Log tại downstream mang Trace ID/Span ID của span đang active.

Chỉ kiểm tra header tồn tại chưa đủ; cần kiểm tra ID và quan hệ sau khi extract.

### 8.2. Baggage allowlist

Nếu ứng dụng dùng baggage, xác định rõ key nào được phép propagate. Gửi một baggage value giả lập bị cấm và xác nhận nó không xuất hiện ở service downstream hoặc telemetry output.

Không giả định baggage tự động bị redaction chỉ vì HTTP headers đã được lọc. Baggage có thể được chuyển vào span attributes hoặc log fields bởi instrumentation khác.

### 8.3. Async boundary

Gửi công việc qua executor, CompletableFuture, scheduler hoặc reactive pipeline. Xác nhận context được capture và restore đúng; log trong task có trace correlation nếu contract yêu cầu.

Sau task, dùng lại thread pool cho một task độc lập và xác nhận context của request trước không bị rò sang task mới. Đây là negative assertion quan trọng cho MDC và ThreadLocal-based context.

## 9. Thiết kế test request có canary markers

Một test request nên kích hoạt các instrumentation paths cần kiểm tra. Ví dụ pseudocode dùng Spring Boot test:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class TelemetryPrivacyE2ETest {

    @Autowired
    TestRestTemplate client;

    @Autowired
    CapturingTelemetrySink telemetrySink;

    @Test
    void doesNotExportSensitiveMarkers() {
        String authMarker = "CANARY_AUTH_" + UUID.randomUUID();
        String bodyMarker = "CANARY_BODY_" + UUID.randomUUID();
        String baggageMarker = "CANARY_BAGGAGE_" + UUID.randomUUID();

        HttpHeaders headers = new HttpHeaders();
        headers.setBearerAuth(authMarker);
        headers.add("baggage", "test.value=" + baggageMarker);

        String body = """
            {
              "description": "%s"
            }
            """.formatted(bodyMarker);

        client.exchange(
            "/orders?debug=" + bodyMarker,
            HttpMethod.POST,
            new HttpEntity<>(body, headers),
            String.class
        );

        telemetrySink.awaitExport(Duration.ofSeconds(10));

        List<TelemetryRecord> records = telemetrySink.snapshot();

        assertExpectedCheckoutTelemetry(records);
        assertNoSensitiveMarker(records, authMarker);
        assertNoSensitiveMarker(records, bodyMarker);
        assertNoSensitiveMarker(records, baggageMarker);
    }
}
~~~

Đây là skeleton minh họa. `CapturingTelemetrySink`, `TelemetryRecord`, `assertExpectedCheckoutTelemetry` và `assertNoSensitiveMarker` là test fixtures cần xây dựng cho dự án. Test nên dùng endpoint và DTO thực tế của service.

### 9.1. Không để test vô tình ghi marker vào chính log của test

Nếu assertion thất bại, framework có thể in toàn bộ request hoặc record ra CI output. Không log raw marker hoặc full telemetry payload khi test fail. Chỉ báo tên signal, field path và test case; nếu cần debug, dùng fixture tổng hợp và artifact có thời hạn lưu ngắn.

### 9.2. Chờ export bằng điều kiện, không sleep tùy tiện

Batch processor có schedule delay. Test sink nên cung cấp cơ chế chờ đến khi nhận record mong đợi hoặc hết timeout. Nếu SDK test provider hỗ trợ forceFlush, dùng nó trước khi đọc sink. Tránh sleep cố định dài vì làm CI chậm và vẫn không bảo đảm exporter đã hoàn tất.

## 10. Kiểm tra redaction ở nguồn và trong Collector

Redaction có thể diễn ra ở ứng dụng, SDK instrumentation hoặc Collector processor. Nên ngăn dữ liệu nhạy cảm ngay tại nguồn khi có thể, sau đó dùng Collector như lớp bảo vệ bổ sung.

### 10.1. Redaction tại nguồn

Ưu điểm:

- Dữ liệu nhạy cảm không được tạo thành telemetry.
- Giảm rủi ro trên network, queue và Collector.
- Giảm nguy cơ lộ trong debug logs hoặc exporter retries.

Test cần xác nhận instrumentation không tự động ghi header/body/SQL values ngoài policy. Nếu framework instrumentation có capture request headers, cấu hình allowlist header thay vì bật capture toàn bộ.

### 10.2. Redaction tại Collector

Collector có thể xóa, đổi tên hoặc biến đổi attributes trước khi export. End-to-end test cần gửi canary qua receiver và kiểm tra output sau processors.

Kiểm tra cả:

- Span attributes, events và Resource.
- Metric datapoint attributes và Resource.
- Log body, attributes và Resource.
- Baggage/trace context nếu được chuyển thành fields.
- Dữ liệu sau transform hoặc routing.

Một processor chỉ sửa traces không chứng minh metrics và logs cũng được bảo vệ. Các signal có pipeline riêng nên phải kiểm thử riêng.

### 10.3. Fail closed khi policy xử lý lỗi

Nếu processor redaction không xử lý được một record, policy phải xác định rõ hành vi. Với dữ liệu bị cấm, không nên âm thầm bỏ qua lỗi biến đổi rồi export raw record.

Test failure injection cho processor:

- Input thiếu field hoặc có kiểu dữ liệu bất ngờ.
- Attribute value quá dài.
- Payload malformed.
- Rule transform không áp dụng được.
- Processor không khởi tạo được hoặc cấu hình sai.

Xác nhận dữ liệu nhạy cảm không đi tiếp khi redaction policy bắt buộc thất bại. Có thể drop record, route vào quarantine test hoặc fail pipeline theo chính sách đã chọn; phải có tín hiệu vận hành để phát hiện.

## 11. Quét canary trên toàn bộ output

Một helper quét telemetry cần duyệt đệ quy tất cả string values và key names trong các record đã decode. Không chỉ quét một map attributes.

### 11.1. Các vị trí cần duyệt

| Signal | Vị trí cần quét |
|---|---|
| Traces | Span name, attributes, events, links, status description, Resource, Scope |
| Metrics | Metric name/description, datapoint attributes, exemplars, Resource, Scope |
| Logs | Body, attributes, Resource, Scope, structured fields, exception details |
| Propagation | Baggage values và headers được capture |
| Export path | Raw OTLP test capture, exporter output và test backend records |
| Container logs | stdout/stderr nếu production thu thập theo đường này |

### 11.2. So sánh nhiều dạng biểu diễn

Giá trị có thể bị encode hoặc format trước khi export. Nếu test chỉ tìm chuỗi gốc, nó có thể bỏ sót:

- URL-encoded value.
- JSON-escaped value.
- Base64 representation.
- Chuỗi đã được nối thêm prefix/suffix.
- Chữ hoa/thường khác nhau nếu policy không phân biệt case.

Tạo các biến thể đã biết của canary marker và quét cả dạng gốc lẫn dạng encode. Không cố giải mã mọi payload tùy ý trong mọi test; xác định các encoding mà pipeline thực sự sử dụng và kiểm tra có mục tiêu.

### 11.3. Không chỉ quét output sau redaction

Để xác định dữ liệu bị lộ ở đâu, test environment có thể capture ở hai ranh giới:

- Collector input trước redaction.
- Collector output sau redaction.

Input capture chỉ chứa canary giả lập và được giữ trong môi trường test cô lập. Output capture phải chứng minh marker đã bị loại hoặc biến đổi theo policy. Không lưu input capture có dữ liệu thật.

## 12. Kiểm tra backend mapping và truy vấn

Một record có thể sạch ở OTLP sink nhưng bị biến đổi sai khi backend ingest. Nếu hệ thống dùng backend-specific mapping, cần một smoke test cho adapter/backend test.

Kiểm tra:

- Resource attributes được ánh xạ đúng thành labels/fields.
- Trace ID và Span ID có thể truy vấn.
- Metric attributes không bị chuyển thành high-cardinality dimensions ngoài ý muốn.
- Log body và structured fields giữ đúng kiểu.
- Redaction vẫn có hiệu lực sau ingest.
- Query không trả về canary marker.
- Retention/test tenant không giữ dữ liệu test quá thời hạn.

Không dùng production backend hoặc production tenant để chạy test canary. Nếu không có backend test, dừng ở test sink và ghi rõ giới hạn rằng backend mapping chưa được xác minh.

## 13. Failure cases cần kiểm thử

Một pipeline có thể hoạt động khi mọi thành phần khỏe mạnh nhưng thất bại khi Collector hoặc backend gặp sự cố.

| Failure case | Điều cần xác nhận |
|---|---|
| Collector unavailable | Ứng dụng xử lý export failure theo policy; business request không bị ảnh hưởng ngoài mức cho phép |
| Collector restart | Queue và retry hoạt động theo thiết kế |
| Backend timeout | Retry có giới hạn; không gửi dữ liệu nhạy cảm qua debug path |
| Queue full | Dropped/refused data được quan sát; không làm lộ payload |
| Redaction processor error | Policy fail-closed hoặc drop/quarantine theo contract |
| OTLP malformed payload | Receiver từ chối an toàn và phát diagnostic không chứa payload |
| Partial signal failure | Một signal lỗi không âm thầm làm sai các signal khác |
| Shutdown | Flush hoàn tất trong timeout; record đã kết thúc được xử lý theo contract |
| Duplicate export | Backend/test sink không bị giả định exactly-once nếu pipeline không bảo đảm |
| Async context loss | Test phát hiện trace/log correlation bị đứt hoặc rò context |

Khi test failure, phân biệt lỗi telemetry với lỗi nghiệp vụ. Một request tạo đơn hàng thất bại không nhất thiết phải bị coi là test fail nếu kịch bản đang kiểm tra cách telemetry ghi nhận lỗi đó.

## 14. Đưa end-to-end privacy tests vào CI

Một CI suite có thể chia thành ba mức:

- **Pull request:** unit/component tests nhanh, test redaction tại nguồn và test sink nhẹ.
- **Merge pipeline:** Spring Boot + Collector integration, propagation, processor redaction và canary scan.
- **Scheduled/release pipeline:** topology gần production, failure injection, backend mapping và retention checks.

### 14.1. Cô lập cấu hình và credentials

- Dùng endpoint test riêng.
- Dùng test certificate hoặc test credentials giả lập.
- Không đọc secrets production trong CI.
- Không gửi telemetry test sang tenant production.
- Tắt exporter phụ ngoài ý muốn.
- Giới hạn quyền truy cập artifact và log test.
- Xóa container, volume và test data sau khi suite kết thúc.

### 14.2. Chặn rò rỉ ngay khi test thất bại

Nếu canary xuất hiện trong output, test phải fail. CI log chỉ nên báo:

~~~text
FAIL: sensitive marker detected
signal: logs
record path: ResourceLogs[0].ScopeLogs[0].LogRecords[2].Body
marker class: CANARY_AUTH
raw value: <redacted>
~~~

Không in raw marker hoặc toàn bộ record vào CI logs. Nếu cần giữ artifact phục vụ điều tra, giới hạn quyền truy cập và thời gian lưu.

### 14.3. Dùng test data deterministic khi cần tái hiện

Canary suffix ngẫu nhiên giúp tránh trùng giữa runs. Khi debug một failure cụ thể, có thể dùng seed cố định trong môi trường test cô lập, nhưng không đưa giá trị đó thành credential có thể sử dụng. Mỗi test phải reset sink state để không đọc nhầm records của test trước.

## 15. Bộ tiêu chí chấp nhận tổng hợp

| Nhóm | Điều kiện PASS |
|---|---|
| Request path | Request test hoàn tất theo kết quả nghiệp vụ mong đợi |
| Traces | Span bắt buộc, kind, hierarchy, status và Resource đúng |
| Metrics | Name, type, unit, aggregation và dimensions đúng |
| Logs | Severity, body, Resource và correlation fields đúng |
| Propagation | Trace ID và parent relationship xuyên dịch vụ đúng |
| Collector | Receiver, processor và exporter chuyển dữ liệu đúng |
| Privacy | Canary marker không xuất hiện ở output bị kiểm soát |
| Redaction | Field nhạy cảm bị xóa/biến đổi theo policy |
| Cardinality | Identifier duy nhất không trở thành metric dimension |
| Failure handling | Processor/export failure được xử lý và quan sát đúng |
| CI hygiene | Không dùng production secrets/tenant; output không in raw marker |
| Cleanup | Test data và tài nguyên tạm được dọn sau khi chạy |

Một bài kiểm thử chỉ PASS khi positive assertions và negative assertions đều đạt. Nếu sink không nhận dữ liệu, test không thể kết luận privacy PASS chỉ vì không tìm thấy canary.

## 16. Bài tập thực hành: kiểm tra rò rỉ trong checkout

Một Spring Boot checkout service nhận request tạo đơn hàng, gọi inventory và payment, ghi database, phát logs và metrics. Hãy dựng test environment gồm service, Collector và capturing sink.

Thực hiện:

1. Xác định policy allowlist/denylist cho headers, URL, body, SQL, exception và baggage.
2. Khởi động ứng dụng với Java Agent/SDK và Resource attributes của môi trường test.
3. Khởi động Collector bằng processors tương ứng production nhưng export đến test sink.
4. Gửi request thành công với canary marker trong Authorization, Cookie, query và JSON body.
5. Gửi request gây payment timeout để tạo exception/log record có nội dung marker giả lập.
6. Gửi request có baggage key bị cấm và kiểm tra downstream không nhận giá trị đó.
7. Chờ export hoàn tất bằng forceFlush hoặc điều kiện nhận tại sink.
8. Xác nhận server span, business span, client spans, request metrics và logs bắt buộc tồn tại.
9. Kiểm tra Trace ID/Span ID và parent-child relationship giữa checkout và downstream.
10. Quét toàn bộ traces, metrics, logs, Resource, Scope, events, links và exemplars.
11. Quét cả stdout/stderr nếu hệ thống production thu thập container logs.
12. Xác nhận không có canary marker trong Collector output hoặc backend test query.
13. Làm lỗi redaction processor trong môi trường test và xác nhận policy fail-closed.
14. Chạy lại với Collector unavailable và queue pressure để kiểm tra failure handling.
15. Ghi báo cáo PASS/FAIL theo signal, field path và cấu hình đã dùng.

Báo cáo không ghi raw canary values. Chỉ ghi marker class, signal, record path, policy dự kiến và kết quả. Nếu backend test chưa được dựng, ghi rõ test dừng ở Collector sink và chưa xác nhận backend mapping.

## Kết luận

Kiểm thử toàn luồng phải chứng minh telemetry được tạo, truyền, xử lý và nhận đúng qua ứng dụng Java/Spring Boot, OTLP, Collector và sink/backend kiểm thử. Kiểm tra dữ liệu nhạy cảm cần dùng canary marker giả lập, quét toàn bộ cấu trúc traces/metrics/logs cùng baggage, Resource, Scope và các đường log phụ. Kết hợp positive assertions, negative assertions, failure injection và CI isolation giúp phát hiện cả lỗi instrumentation lẫn lỗi redaction trước khi cấu hình được đưa vào production.
