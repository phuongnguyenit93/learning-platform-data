# Giới hạn quan sát để tránh làm thay đổi tải hoặc lộ dữ liệu

> **Ý chính:** Telemetry không miễn phí. Metric có quá nhiều nhãn làm tăng số time series; log và trace cho từng record có thể tiêu thụ CPU, network, disk và memory; exporter đồng bộ có thể chặn worker của pipeline. Payload, exception, URL, SQL và baggage còn có thể làm lộ dữ liệu nhạy cảm. Thiết kế quan sát an toàn cần giới hạn volume, cardinality, kích thước và thời gian giữ dữ liệu; xử lý telemetry bất đồng bộ với queue hữu hạn; lấy mẫu có chủ đích; lọc dữ liệu ngay tại nguồn; và bảo vệ quyền truy cập, truyền tải, lưu trữ.

Bài học thuộc chương **Gỡ lỗi và quan sát** của module **DATAFLOW_PROGRAMMING**. Nội dung đặt observability vào chính đồ thị dataflow: instrumentation chạy cùng task xử lý, telemetry đi qua exporter và collector, rồi được lưu trong hệ thống monitoring. Trọng tâm là giữ cho quan sát không làm thay đổi đáng kể latency, throughput, backpressure hoặc semantics của pipeline; đồng thời tránh đưa payload, định danh cá nhân, secret và thông tin nghiệp vụ nhạy cảm vào telemetry.

## 1. Observability cũng là một workload

Một pipeline xử lý một triệu event mỗi phút. Nếu mỗi event tạo:
- Một log đầy đủ payload.
- Một trace span cho từng bước nhỏ.
- Nhiều metric có nhãn chứa event ID.
- Một bản stack trace khi retry.

Thì hệ thống quan sát có thể tạo ra nhiều dữ liệu hơn dữ liệu nghiệp vụ cần xử lý. Exporter, collector và backend phải nhận, serialize, nén, truyền và lưu lượng telemetry đó.

~~~mermaid
flowchart LR
    A["Dataflow workers"] --> I["Instrumentation"]
    I --> Q["Bounded telemetry queue"]
    Q --> E["Async exporter"]
    E --> C["Collector"]
    C --> B["Observability backend"]
    Q -. "overflow / sampling" .-> D["Drop low-priority telemetry"]
~~~

Instrumentation tiêu thụ CPU và allocation trong worker. Exporter dùng thread, queue và network riêng. Collector và backend có giới hạn ingest, index và retention. Nếu không đặt budget, telemetry có thể tạo thêm tải đúng lúc hệ thống đang quá tải.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện chi phí CPU, memory, network và storage của telemetry.
2. Giới hạn cardinality của metric và kích thước log/trace.
3. Dùng sampling để cân bằng khả năng điều tra và chi phí.
4. Đưa export sang đường bất đồng bộ có queue hữu hạn.
5. Xác định dữ liệu được phép ghi và redaction tại nguồn.
6. Quản lý baggage, correlation ID và định danh giả danh.
7. Bảo vệ telemetry bằng quyền truy cập, mã hóa và retention.
8. Kiểm thử overhead và xác minh observability không làm thay đổi semantics của pipeline.

## 2. Bốn loại telemetry và chi phí khác nhau

| Loại | Câu hỏi trả lời | Chi phí/rủi ro chính |
| --- | --- | --- |
| **Metrics** | Hệ thống đang hoạt động ở mức nào? | Cardinality, số series, scrape/export và aggregation |
| **Logs** | Một sự kiện cụ thể đã xảy ra điều gì? | Volume, payload lớn, stack trace và dữ liệu nhạy cảm |
| **Traces** | Một request đi qua những stage nào? | Số span, attribute/event, sampling và lưu trace |
| **Profiles** | CPU/memory được dùng ở đâu? | Overhead lấy mẫu, dữ liệu stack và quyền truy cập |

Không dùng một loại telemetry cho mọi câu hỏi. Metrics phù hợp theo dõi xu hướng và SLO; logs giải thích sự kiện; traces nối các stage; profiles tìm điểm nóng tài nguyên.

Một thiết kế tốt chọn mức chi tiết vừa đủ cho câu hỏi vận hành và có thể tăng chi tiết tạm thời khi điều tra.

## 3. Đặt telemetry budget trước khi instrument

Mỗi pipeline nên có ngân sách quan sát, ít nhất cho:
- CPU time dành cho instrumentation và serialization.
- Allocation rate do log/trace/metric.
- Memory cho queue và buffer exporter.
- Network egress.
- Ingest rate tại collector/backend.
- Storage và retention.
- Cardinality tối đa của metric.
- Tỷ lệ trace/log được giữ.
- Kích thước tối đa của một event telemetry.

Ví dụ một budget ban đầu có thể đặt:
- Metric dimensions chỉ dùng tập giá trị hữu hạn.
- Không ghi payload nghiệp vụ.
- Trace sampling 5% cho traffic bình thường, có parent-based decision.
- Log debug tắt ở production; warning/error có rate limit.
- Exporter queue có capacity hữu hạn và drop telemetry quan sát khi đầy.
- Audit event đi qua hệ thống lưu trữ riêng có durability.

Các con số phải được benchmark theo throughput và yêu cầu điều tra thực tế. Không sao chép một tỷ lệ sampling hay queue size từ hệ thống khác mà không đo.

## 4. Metric cardinality: tránh tạo hàng triệu time series

Mỗi tổ hợp tên metric và bộ attribute tạo ra một time series riêng trong nhiều backend. Nếu một metric có nhãn orderId, userId hoặc requestId, số series có thể tăng theo số record.

Ví dụ nguy hiểm:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order_id"), order.id(),
        AttributeKey.stringKey("customer_id"), order.customerId()
    )
);
~~~

Với hàng triệu order/customer, backend phải lưu và truy vấn một số lượng series rất lớn. Chi phí memory, index và query tăng nhanh.

### 4.1. Dùng dimension có tập giá trị hữu hạn

Ví dụ phù hợp hơn:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("stage"), "enrich",
        AttributeKey.stringKey("outcome"), "success"
    )
);
~~~

Dimension thường phù hợp:
- stage hoặc operator name cố định.
- outcome: success, error, timeout, rejected.
- event type từ enum có giới hạn.
- region hoặc runner.
- error class đã chuẩn hóa.
- queue name đã định nghĩa.

Dimension cần tránh:
- user ID, order ID, email, IP nếu mỗi giá trị tạo series riêng.
- URL đầy đủ chứa path ID hoặc query.
- exception message tự do.
- SQL statement chứa literal.
- key nghiệp vụ tùy ý.
- timestamp hoặc random token.

### 4.2. Route template thay cho raw URL

Dùng route template như /orders/{id} thay vì /orders/938472. Với HTTP metric, attribute route nên phản ánh template ổn định; không đưa query string hoặc path chứa định danh vào nhãn.

### 4.3. Cardinality budget

Ước lượng số series gần đúng:

\[
SeriesCount \approx MetricNames \times \prod_i AttributeValues_i
\]

Ví dụ một metric có 4 stage, 3 outcome và 5 region có tối đa 60 tổ hợp trước khi xét các dimension khác. Thêm user ID với hàng triệu giá trị có thể làm cardinality tăng đột biến.

Đây là ước lượng cho tổ hợp attribute, không phải số chính xác của backend. Cần theo dõi active series, churn và số series mới.

## 5. Chọn metric phù hợp, không ghi mọi thứ thành metric

Dùng:
- Counter cho số event, lỗi, retry hoặc drop.
- Histogram/distribution cho latency, payload size hoặc queue wait.
- Gauge cho snapshot có ý nghĩa và được cập nhật có kiểm soát.
- Runtime metric cho heap, GC, CPU, thread và queue.

Không tạo metric riêng cho từng event. Không dùng counter tích lũy để đại diện state hiện tại nếu không có cơ chế giảm/reset phù hợp.

Histogram bucket quá chi tiết cũng làm tăng chi phí. Chọn bucket dựa trên SLO và phân phối thực tế, ví dụ latency dưới 10 ms, 50 ms, 100 ms, 500 ms và 1 s nếu đó là các ngưỡng có ý nghĩa.

## 6. Log có cấu trúc nhưng không log toàn bộ payload

Log có cấu trúc giúp lọc theo field mà không cần parse chuỗi tự do. Tuy nhiên, structured logging không có nghĩa là đưa toàn bộ object vào log.

Ví dụ nên ghi:

~~~java
logger.info(
    "order processing completed",
    kv("event_type", "OrderCaptured"),
    kv("stage", "persist"),
    kv("outcome", "success"),
    kv("duration_ms", durationMs),
    kv("correlation_id", correlationId)
);
~~~

Tránh:

~~~java
logger.info("processing order: {}", order);
~~~

Object toString có thể chứa email, địa chỉ, token, payment metadata hoặc dữ liệu không dự định xuất khỏi process.

### 6.1. Allowlist field

Định nghĩa field được phép ghi cho từng event log:
- event type.
- stage.
- outcome.
- error category.
- duration.
- retry attempt trong giới hạn.
- correlation ID đã được phê duyệt.
- phiên bản ứng dụng hoặc pipeline.

Mọi field khác mặc định không ghi. Cách allowlist an toàn hơn việc cố tìm và xóa tất cả trường nhạy cảm sau khi serialize một object lớn.

### 6.2. Không log secret và credential

Không ghi:
- Authorization header.
- Access/refresh token.
- Cookie và session secret.
- Password, API key, private key.
- Connection string chứa credential.
- Query parameter có token.
- Request/response body chưa được lọc.

Exception message từ thư viện cũng có thể chứa URL, SQL hoặc input. Không giả định stack trace luôn an toàn để xuất ra log.

## 7. Redaction phải xảy ra trước khi telemetry rời process

Nếu dữ liệu nhạy cảm đã được gửi tới collector hoặc backend, redaction ở dashboard là quá muộn. Dữ liệu vẫn có thể tồn tại trong queue, network capture, retry buffer hoặc storage.

Một luồng an toàn:

~~~mermaid
flowchart LR
    A["Application data"] --> F["Allowlist / classify"]
    F --> R["Redact or tokenize"]
    R --> T["Telemetry SDK"]
    T --> E["Exporter"]
    E --> C["Collector"]
    C --> B["Backend"]
    B --> U["Authorized users"]
~~~

Áp dụng kiểm tra tại nhiều boundary:
1. Instrumentation chỉ chọn field cần thiết.
2. Processor/exporter áp dụng chính sách redaction bổ sung.
3. Collector chặn hoặc xóa field không được phép.
4. Backend giới hạn quyền truy cập và retention.

Không gửi dữ liệu thô rồi trông chờ collector luôn nhận được cơ hội lọc. Nếu exporter retry hoặc ghi buffer cục bộ, dữ liệu nhạy cảm đã có thể được lưu ở nơi ngoài dự kiến.

## 8. Pseudonymization không phải anonymization

Đôi khi cần nối nhiều event của cùng một entity mà không lưu trực tiếp định danh. Có thể dùng token giả danh được tạo bằng HMAC hoặc token ngẫu nhiên có mapping được bảo vệ.

Không nên dùng hash không khóa của email hoặc số điện thoại rồi coi đó là ẩn danh. Không gian giá trị có thể đoán được và attacker có thể dò ngược bằng dictionary.

Nguyên tắc:
- Chỉ tạo token khi có nhu cầu điều tra hợp lệ.
- Dùng HMAC với secret được quản lý riêng hoặc token ngẫu nhiên.
- Không ghi secret HMAC vào telemetry.
- Tách mapping giữa token và danh tính khỏi hệ thống observability.
- Xoay key theo policy và cân nhắc ảnh hưởng tới khả năng nối lịch sử.
- Giới hạn quyền truy cập token và thời gian lưu.

Pseudonymous identifier vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại với một người. Cần áp dụng chính sách bảo vệ tương ứng.

## 9. Trace sampling: giữ đủ dấu vết mà không ghi mọi request

Tracing tạo span cho các operation trong một trace. Với throughput lớn, ghi 100% trace có thể tốn nhiều CPU, network và storage.

Có hai thời điểm lấy mẫu phổ biến:

| Cách | Quyết định | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Head sampling | Quyết định sớm khi trace bắt đầu | Giảm overhead từ đầu | Chưa biết request cuối cùng có lỗi hay không |
| Tail sampling | Quyết định sau khi collector nhận trace | Có thể ưu tiên trace lỗi/chậm | Collector phải buffer và nhận đủ span liên quan |

### 9.1. Parent-based head sampling

Khi service đầu tiên quyết định sample một trace, các service downstream nên tôn trọng sampling decision trong trace context để không tạo trace rời rạc.

Ví dụ cấu hình minh họa với OpenTelemetry Java SDK:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.05)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();
~~~

Tỷ lệ 0,05 tương ứng khoảng 5% trace root được chọn theo sampler ratio. Đây là ví dụ cấu hình; cần kiểm tra SDK version và policy của hệ thống. Head sampler không biết kết quả cuối cùng, nên một số lỗi hiếm có thể không được sample.

### 9.2. Tail sampling

Tail sampling có thể giữ trace có error, latency cao hoặc thuộc route quan trọng. Tuy nhiên:
- Collector cần buffer trace trong một khoảng thời gian.
- Phải định tuyến các span cùng trace tới cùng một tail-sampling decision point.
- Collector cần giới hạn memory và queue.
- Nếu span bị drop trước collector, tail sampler không thể khôi phục chúng.
- Chính sách phải xử lý trace thiếu span hoặc đến trễ.

Tail sampling chuyển một phần chi phí từ application sang collector; nó không loại bỏ chi phí.

### 9.3. Không sample audit event như trace thông thường

Audit/security event có yêu cầu lưu giữ riêng. Không dùng tỷ lệ trace sampling để quyết định có ghi nhận một hành động bảo mật hoặc thay đổi nghiệp vụ bắt buộc hay không. Hãy gửi audit event qua kênh durable, có kiểm soát quyền và retention riêng.

## 10. Giới hạn số span và kích thước span

Không tạo một span cho mọi vòng lặp nhỏ hoặc mọi record nếu throughput rất lớn. Thay vào đó:
- Span cho operation có ý nghĩa: read batch, transform stage, external call, sink commit.
- Dùng event count và duration để mô tả batch.
- Tránh gắn toàn bộ payload vào span attribute.
- Giới hạn số span event và attribute.
- Không tạo attribute key động.
- Tránh span lồng nhau quá sâu.
- Dùng link khi cần liên hệ batch/async operation thay vì giữ một trace khổng lồ.

Ví dụ span của batch có thể chứa số phần tử và kết quả tổng hợp, không cần liệt kê mọi record ID.

## 11. Baggage và context propagation

Trace context giúp nối span qua process. Baggage cho phép truyền key/value tùy chọn qua các service, nhưng baggage có thể lan rộng tới downstream và third-party.

Không đưa vào baggage:
- Email, số điện thoại, tên hoặc địa chỉ.
- Access token hoặc session secret.
- Payment details.
- Payload hoặc dữ liệu nghiệp vụ lớn.
- Danh sách ID có cardinality cao.

Chỉ truyền các field không nhạy cảm, kích thước nhỏ và có allowlist. Kiểm tra context propagation qua HTTP, messaging và async boundary; không tự động copy toàn bộ request context vào mọi message.

Correlation ID cũng cần có policy. Dùng ID ngẫu nhiên hoặc token có giới hạn scope; không dùng trực tiếp email/order detail làm correlation field.

## 12. Export bất đồng bộ với queue hữu hạn

Không nên gửi log, metric hoặc span đồng bộ tới network ngay trên thread xử lý event. Khi backend chậm, worker có thể bị block và làm giảm throughput pipeline.

Dùng batch/async exporter có:
- Queue hữu hạn.
- Batch size giới hạn.
- Export timeout.
- Retry có giới hạn.
- Backoff.
- Chính sách overflow rõ ràng.
- Metric theo dõi số telemetry bị drop.

Ví dụ minh họa với OpenTelemetry Java SDK:

~~~java
BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(spanExporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

Các giá trị trên chỉ là điểm bắt đầu để minh họa queue/batch/timeout; phải benchmark và kiểm tra API của phiên bản SDK đang dùng.

### 12.1. Queue đầy thì làm gì?

Telemetry quan sát thường có thể drop có kiểm soát khi queue đầy, thay vì chặn thread nghiệp vụ vô hạn. Cần:
- Đếm số log/span/metric bị drop.
- Ưu tiên giữ lỗi hoặc sự kiện có giá trị điều tra cao nếu backend hỗ trợ policy.
- Giới hạn retry và export timeout.
- Phát cảnh báo khi telemetry loss vượt ngưỡng.
- Không để exporter tự tạo queue vô hạn.

Audit event hoặc business event bắt buộc không được gửi qua queue telemetry best-effort. Chúng cần durable channel có acknowledgement và retry semantics riêng.

### 12.2. Exporter lỗi không được làm sập dataflow

Nếu observability backend mất kết nối:
- Worker tiếp tục xử lý theo policy.
- Queue telemetry giữ trong giới hạn.
- Exporter retry có backoff và timeout.
- Telemetry bị drop được đếm.
- Không lặp log lỗi export với tần suất không giới hạn.

Đây là nguyên tắc fail-open cho telemetry vận hành, nhưng không áp dụng cho audit/security control có yêu cầu bắt buộc.

## 13. Rate limit log và chống log storm

Một lỗi dependency có thể làm hàng triệu event thất bại cùng lúc. Nếu mỗi event ghi stack trace đầy đủ, hệ thống vừa quá tải vừa khó tìm tín hiệu quan trọng.

Các kỹ thuật:
- Rate limit log theo error class/stage.
- Log mẫu một số lỗi, kèm counter tổng.
- Ghi summary theo khoảng thời gian.
- Dùng exponential backoff cho log cảnh báo lặp.
- Giữ một số mẫu đại diện và số lần bị suppress.
- Không log lại toàn bộ exception ở mọi tầng nếu đã log ở boundary.

Ví dụ:
- Counter ghi 250.000 lỗi timeout.
- Log chi tiết giữ 10 mẫu đầu và một summary mỗi phút.
- Trace sampling giữ một phần request lỗi để điều tra.
- Alert dựa trên tỷ lệ lỗi và SLO, không dựa vào số dòng log.

Không sample security event hoặc audit event bắt buộc. Rate limit phải giữ được bằng chứng cần thiết theo policy.

## 14. Sampling log theo loại sự kiện

Một policy có thể phân loại:
- INFO thành công lặp lại: sample hoặc aggregate.
- DEBUG: tắt mặc định, bật tạm thời theo scope.
- WARN: rate limit nhưng giữ summary.
- ERROR: giữ một tỷ lệ cao hơn, nhưng tránh log storm.
- Security/audit: durable và theo retention policy riêng.

Sampling nên có seed hoặc quy tắc xác định nếu cần so sánh giữa lần chạy. Ghi lại sample rate trong metadata để người phân tích hiểu dữ liệu quan sát không đầy đủ.

Nếu sample 1% của một loại event, không thể suy ra chính xác mọi trường hợp hiếm hoặc chuỗi nhân quả riêng lẻ. Dùng metric tổng hợp để biết tổng lượng, trace/log mẫu để hiểu nguyên nhân.

## 15. Giới hạn payload, exception và stack trace

Một span hoặc log event có thể bị phình do:
- Request/response body.
- SQL query và bind parameter.
- Exception message chứa input.
- Stack trace dài.
- Nested object được serialize.
- Header và baggage không được lọc.

Hãy đặt:
- Max attribute count.
- Max string length.
- Max event count per span.
- Max log record size.
- Allowlist field.
- Quy tắc truncate có marker.
- Redaction cho URL, header và exception.

Không truncate theo cách làm mất hoàn toàn mã lỗi hoặc correlation ID cần cho điều tra. Giữ field chẩn đoán có giá trị, loại bỏ nội dung nhạy cảm và dữ liệu lặp.

## 16. Bảo vệ telemetry khi truyền và lưu

Telemetry có thể chứa thông tin nội bộ về topology, dependency, endpoint, stack trace và hành vi người dùng. Cần bảo vệ như một kho dữ liệu vận hành.

Các biện pháp:
- TLS/mTLS khi gửi qua network.
- Encryption at rest ở collector/backend.
- RBAC theo team, environment và data classification.
- Audit việc truy cập và export dữ liệu.
- Retention ngắn nhất đáp ứng mục tiêu.
- Xóa hoặc expire dữ liệu theo policy.
- Phân vùng production/non-production.
- Giới hạn download và chia sẻ dashboard.
- Quản lý secret cho exporter credential.
- Không cho người dùng không cần thiết xem raw trace/log.

Dữ liệu nhạy cảm không nên xuất hiện trong telemetry chỉ vì backend có authentication. Least privilege và data minimization vẫn cần thiết.

## 17. Retention và phân loại dữ liệu

Không cần giữ mọi telemetry với cùng thời gian.

| Dữ liệu | Ví dụ policy cần xác định |
| --- | --- |
| High-volume metrics | Retention theo nhu cầu trend và SLO |
| Debug logs | Retention ngắn, tắt hoặc sample ở production |
| Error logs | Giữ theo thời gian điều tra và policy |
| Traces | Sample, retention ngắn hơn hoặc theo tier |
| Audit events | Durable retention theo yêu cầu kiểm soát |
| Profiles | Giới hạn truy cập và thời gian lưu do có thể lộ stack/context |

Thời gian cụ thể phụ thuộc chính sách tổ chức, pháp lý và nhu cầu vận hành. Không tự đặt một retention chung cho mọi loại telemetry.

## 18. Dynamic debugging có giới hạn

Trong incident, đội vận hành có thể cần tăng log level hoặc sampling. Nếu bật debug toàn hệ thống vô thời hạn, tải và dữ liệu thu thập có thể tăng đột biến.

Một cơ chế debug tạm thời nên có:
- Scope theo service, stage, tenant hoặc trace.
- TTL tự hết hạn.
- Tỷ lệ sample tối đa.
- Allowlist field vẫn được giữ.
- Quyền bật/tắt có audit.
- Giới hạn thời gian và số record.
- Metric cho biết debug override đang hoạt động.

Không bật payload logging để giải quyết vấn đề nếu có thể dùng correlation ID, error category, timing hoặc sanitized field.

## 19. Profiling và diagnostic cũng có overhead

CPU profiler, heap dump, thread dump và Java Flight Recorder có mức overhead và rủi ro dữ liệu khác nhau.

| Công cụ | Mục đích | Lưu ý |
| --- | --- | --- |
| JFR | Sự kiện runtime, allocation, lock, thread và I/O | Chọn event và duration phù hợp |
| CPU sampling profiler | Tìm hot method | Sampling vẫn có overhead; benchmark khi bật |
| Heap dump | Phân tích object retention | Có thể chứa payload, credential hoặc PII |
| Thread dump | Xem trạng thái thread và stack | Stack có thể chứa tên class, URL hoặc input |
| Allocation profiling | Tìm nơi tạo object | Có thể làm tăng chi phí khi bật chi tiết cao |

Không thu heap dump hoặc profile đầy đủ vào nơi có quyền truy cập rộng. Xử lý file diagnostic như dữ liệu nhạy cảm, giới hạn người nhận và xóa theo retention.

## 20. Đo overhead của observability

So sánh pipeline ở các cấu hình:
1. Instrumentation tối thiểu.
2. Metrics cơ bản.
3. Metrics + sampled traces.
4. Metrics + traces + structured logs.
5. Debug/profiling được bật có giới hạn.

Đo:
- Throughput và p50/p95/p99 latency.
- CPU time và allocation rate.
- Heap/GC pause.
- Worker memory.
- Export queue depth và dropped telemetry.
- Network egress.
- Collector ingest và backend indexing.
- Cost theo event hoặc theo giờ.

Chạy cùng dataset, concurrency, runner, worker size và thời gian warm-up. So sánh cả steady-state lẫn burst và backend outage. Không kết luận chỉ từ một lần chạy ngắn.

### 20.1. Ngưỡng chấp nhận

Đặt ngưỡng overhead phù hợp với SLO của pipeline. Ví dụ một pipeline latency-sensitive có thể yêu cầu p99 tăng không quá một tỷ lệ nhỏ khi bật telemetry chuẩn; một batch pipeline có thể ưu tiên tổng throughput và cost.

Ngưỡng phải được quyết định theo nghiệp vụ. Nếu instrumentation vượt budget, giảm span/event, cardinality, payload hoặc sampling trước khi tăng worker chỉ để chạy telemetry.

## 21. Không để telemetry thay đổi semantics của pipeline

Instrumentation nên quan sát và không làm thay đổi kết quả nghiệp vụ.

Tránh:
- Gọi network đồng bộ trong DoFn chỉ để ghi log.
- Dùng telemetry exporter làm sink của business event.
- Ném exception nghiệp vụ khi backend metrics không khả dụng.
- Dùng metric callback có side effect.
- Thêm retry vô hạn cho export.
- Dùng mutable global state để đếm chính xác trên worker phân tán.
- Để logging lock serialize mọi event.
- Đưa instrumentation vào critical section đang bảo vệ state.

Nếu telemetry không gửi được, pipeline nên tiếp tục theo policy đã định và ghi nhận telemetry loss bằng cơ chế độc lập hoặc metric cục bộ có giới hạn.

## 22. Quy trình thiết kế telemetry an toàn

1. **Xác định câu hỏi vận hành:** cần biết freshness, throughput, lỗi hay dependency latency?
2. **Phân loại dữ liệu:** public, internal, confidential, personal hoặc secret.
3. **Chọn loại telemetry:** metric, log, trace hay profile.
4. **Đặt cardinality budget:** giới hạn attribute và dimension.
5. **Đặt volume budget:** sample rate, event/span count và log rate.
6. **Allowlist field:** chỉ ghi dữ liệu thực sự cần.
7. **Redact tại nguồn:** trước khi serialize/export.
8. **Giới hạn kích thước:** payload, attribute, exception và stack.
9. **Export bất đồng bộ:** queue hữu hạn, batch, timeout và retry giới hạn.
10. **Định nghĩa overflow:** drop telemetry best-effort và đếm loss.
11. **Bảo vệ backend:** TLS, RBAC, encryption và retention.
12. **Đặt dynamic debug TTL:** scope, rate và audit.
13. **Load test:** đo overhead và backend outage.
14. **Review định kỳ:** cardinality, access log, retention và field mới.

Mỗi instrumentation change cần được review như một thay đổi production: có owner, budget, data classification, rollback và cách kiểm chứng.

## 23. Runbook khi telemetry làm tăng tải

Khi latency hoặc memory tăng sau khi bật observability:
1. So sánh deployment và instrumentation thay đổi gần nhất.
2. Kiểm tra export queue depth và dropped telemetry.
3. Xem exporter có block worker hoặc retry liên tục không.
4. Kiểm tra log rate, stack trace volume và payload size.
5. Kiểm tra active metric series và cardinality churn.
6. Xem span per request và attribute/event count.
7. Kiểm tra collector ingest, backend indexing và network egress.
8. Tắt hoặc giảm debug override theo scope.
9. Giảm sampling/verbosity nếu telemetry vượt budget.
10. Xác minh business throughput và output correctness sau thay đổi.

Không tắt toàn bộ observability trong một lần nếu vẫn cần metric sức khỏe tối thiểu. Giữ một baseline set nhỏ để theo dõi quá trình recovery.

## 24. Runbook khi phát hiện dữ liệu nhạy cảm trong telemetry

Nếu log/trace/metric chứa dữ liệu không được phép:
1. Xác định field, nguồn instrumentation và phạm vi record bị ảnh hưởng.
2. Hạn chế quyền truy cập ngay theo quy trình incident.
3. Dừng hoặc redact field tại nguồn.
4. Kiểm tra queue, retry buffer, collector và backend có bản sao không.
5. Xác định retention, export và nơi dữ liệu đã được chia sẻ.
6. Thực hiện xóa/expire theo policy và quy trình được phê duyệt.
7. Xoay credential nếu secret đã bị lộ.
8. Kiểm tra dashboard, alert, trace baggage và log forwarding.
9. Thêm test ngăn field xuất hiện trở lại.
10. Ghi lại phạm vi, thời gian và hành động khắc phục.

Không coi việc xóa field khỏi dashboard là xóa dữ liệu gốc. Cần xem mọi bản sao, index, backup và downstream export theo quy trình tổ chức.

## 25. Ví dụ: policy log có allowlist và sampling

Ví dụ minh họa một bộ lọc đơn giản trước khi ghi log. Trong production, nên dùng logging framework/filter đã được kiểm thử thay vì tự xây dựng parser chuỗi:

~~~java
record SafeOrderLog(
    String eventType,
    String stage,
    String outcome,
    String correlationId,
    long durationMs
) {}

void logCompleted(Order order, String correlationId, long durationMs) {
    SafeOrderLog event = new SafeOrderLog(
        "OrderProcessed",
        "persist",
        "success",
        approvedCorrelationId(correlationId),
        durationMs
    );

    logger.info("order processing completed: {}", event);
}
~~~

Ví dụ chỉ tạo object log từ field đã duyệt. Nó không serialize Order đầy đủ. approvedCorrelationId phải kiểm tra format và scope; không được trả lại email, token hoặc định danh cá nhân chỉ vì caller truyền vào.

### 25.1. Metric drop và exporter queue

Nên theo dõi riêng:
- Telemetry queue occupancy.
- Export failure count.
- Dropped log/span count.
- Export latency.
- Collector rejected data.
- Backend ingest lag.

Không dùng chính exporter đang nghẽn làm cách duy nhất báo rằng exporter đang nghẽn. Có thể dùng runtime health metric cục bộ, log rate-limited hoặc health endpoint với cardinality thấp.

## 26. Bài thực hành: instrument pipeline đơn hàng có giới hạn

Một pipeline xử lý 50.000 event/s. Đội vận hành muốn:
- Đo throughput và latency mỗi stage.
- Trace request qua ba service.
- Ghi lỗi có correlation ID.
- Theo dõi top stage chậm.
- Điều tra event bị trễ.
- Không ghi email, địa chỉ, payment token hoặc payload.
- Giữ p99 latency không tăng quá ngân sách đã thống nhất.
- Không để observability backend outage làm dừng pipeline.

Hãy thiết kế policy và trả lời:

1. Metric nào cần có và attribute nào có cardinality hữu hạn?
2. Vì sao không dùng orderId hoặc customerId làm metric label?
3. Nên tạo span ở mỗi record hay ở batch/stage boundary?
4. Head sampling và tail sampling khác nhau ở đâu?
5. Làm sao giữ trace context nhất quán qua ba service?
6. Baggage nào được phép truyền?
7. Exporter queue đầy thì xử lý thế nào?
8. Log lỗi lặp lại 100.000 lần trong một phút cần rate limit ra sao?
9. Correlation ID có thể là email được hash không? Vì sao?
10. Những field nào phải redact trước khi export?
11. Ai được xem raw trace và heap dump?
12. Benchmark nào chứng minh telemetry nằm trong overhead budget?

<details>
<summary>Gợi ý lời giải</summary>

Dùng counter cho processed/error/retry và histogram cho stage latency, event age, queue wait; attribute chỉ gồm stage, outcome, event type và region có tập giá trị hữu hạn. Không đưa orderId/customerId vào metric dimension vì cardinality sẽ tăng theo traffic. Tạo span ở request, external call và stage boundary; với throughput rất cao có thể trace theo batch hoặc sample theo policy. Parent-based sampling giữ trace context; tail sampling có thể ưu tiên error/slow trace nhưng collector phải buffer và nhận đủ span.

Baggage chỉ chứa context nhỏ, không nhạy cảm và có allowlist. Exporter queue hữu hạn, batch/timeout/retry giới hạn; khi đầy drop telemetry best-effort và đếm loss, không block pipeline. Log lỗi lặp lại bằng rate limit và summary counter. Hash email không phải anonymization; dùng correlation token ngẫu nhiên hoặc HMAC được quản lý nếu thực sự cần liên kết, vẫn áp dụng bảo vệ dữ liệu cá nhân. Redact body, email, address, payment token, authorization header, cookie và SQL bind values trước export. Raw trace/heap dump chỉ dành cho role được phê duyệt, có audit và retention. Benchmark cùng workload ở nhiều mức instrumentation, đo throughput, p99, CPU, allocation, memory, network, queue và backend ingest.

</details>

### Câu hỏi tự kiểm tra

1. **Vì sao telemetry có thể làm chậm dataflow?** Instrumentation, serialization, queue, export và backend đều tiêu thụ tài nguyên.
2. **Metric cardinality tăng khi nào?** Khi attribute có quá nhiều giá trị hoặc tổ hợp giá trị.
3. **Có nên dùng order ID làm metric label?** Không; dùng log/trace correlation có kiểm soát nếu cần.
4. **Head sampling quyết định khi nào?** Khi trace bắt đầu, trước khi biết kết quả cuối.
5. **Tail sampling cần gì?** Collector buffer và đủ span liên quan trước khi quyết định.
6. **Exporter queue nên vô hạn không?** Không; queue hữu hạn và overflow policy rõ.
7. **Queue telemetry đầy có nên block worker nghiệp vụ?** Thông thường không; drop telemetry best-effort và ghi nhận loss.
8. **Hash email có ẩn danh không?** Không; có thể dò ngược và vẫn có khả năng liên kết cá nhân.
9. **Redaction nên xảy ra khi nào?** Tại nguồn trước khi telemetry rời process, có thể bổ sung ở processor/collector.
10. **Audit event có nên sample như trace không?** Không; cần kênh durable theo policy riêng.
11. **Heap dump có thể chứa dữ liệu nhạy cảm không?** Có; phải giới hạn quyền và retention.
12. **Làm sao biết instrumentation có overhead chấp nhận được?** Benchmark cùng workload và so sánh latency, throughput, CPU, memory, network và cost.

## 27. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Telemetry** | Dữ liệu quan sát như metrics, logs, traces và profiles |
| **Cardinality** | Số tổ hợp series/attribute khác nhau |
| **High-cardinality label** | Nhãn có tập giá trị lớn hoặc không giới hạn |
| **Sampling** | Chỉ giữ một phần log, trace hoặc profile theo policy |
| **Head sampling** | Quyết định sampling lúc trace bắt đầu |
| **Tail sampling** | Quyết định sampling sau khi collector nhận trace |
| **Exporter queue** | Buffer chờ gửi telemetry |
| **Backpressure** | Điều tiết producer theo capacity consumer |
| **Redaction** | Loại bỏ hoặc che dữ liệu nhạy cảm |
| **Pseudonymization** | Thay định danh bằng token có thể liên kết theo cơ chế được bảo vệ |
| **Baggage** | Context key/value truyền qua các service |
| **Retention** | Thời gian giữ dữ liệu |
| **Data minimization** | Chỉ thu thập dữ liệu cần thiết |
| **Telemetry loss** | Dữ liệu quan sát bị drop hoặc không export được |
| **Overhead budget** | Ngân sách tài nguyên dành cho observability |

## 28. Kết luận

Observability cần được thiết kế như một workload có budget và data classification riêng. Metrics phải có cardinality hữu hạn; logs và traces cần giới hạn volume, payload và sampling; exporter phải bất đồng bộ với queue hữu hạn, timeout và overflow policy. Redaction phải xảy ra trước khi dữ liệu rời process, còn baggage, correlation ID, stack trace và diagnostic dump cần được xem xét như dữ liệu có thể nhạy cảm.

Không dùng telemetry best-effort thay cho audit hoặc business event durable. Bảo vệ backend bằng mã hóa, least privilege và retention phù hợp. Cuối cùng, benchmark với cùng workload để chứng minh instrumentation không làm vi phạm latency, throughput hoặc memory SLO. Một hệ thống quan sát tốt phải giúp tìm lỗi mà không trở thành nguồn gây tải mới hoặc một kênh rò rỉ dữ liệu.
