# Giảm blind spot trong distributed system

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện những điểm mù quan sát (*observability blind spot*) trên luồng xử lý phân tán, đặc biệt tại ranh giới dịch vụ, hàng đợi và ranh giới tin cậy.
2. Thiết kế tín hiệu logs, metrics, traces và security audit đủ để lần theo một yêu cầu, kể cả khi có retry, timeout hoặc xử lý bất đồng bộ.
3. Áp dụng correlation ID, distributed tracing, context propagation và kiểm tra độ phủ để thu hẹp điểm mù một cách có thể đo lường.
4. Bảo vệ dữ liệu telemetry theo các nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giảm bề mặt tấn công.
5. Xây dựng quy trình kiểm chứng điểm mù qua tình huống lỗi thực tế thay vì chỉ dựa vào dashboard có màu xanh.

## 1. Blind spot là gì và vì sao nguy hiểm?

Trong hệ thống phân tán, một yêu cầu có thể đi qua API gateway, nhiều microservice, database, message broker, worker và dịch vụ bên thứ ba. **Blind spot** là đoạn xử lý hoặc trạng thái quan trọng mà đội vận hành không thể quan sát hoặc không thể liên kết với các đoạn khác bằng dữ liệu đáng tin cậy. Hệ thống vẫn có thể phát sinh logs và metrics dày đặc nhưng không giải đáp được: yêu cầu nào bị ảnh hưởng, lỗi bắt đầu từ đâu, hành động bảo mật nào đã diễn ra, và kết quả cuối cùng có đúng không.

Ví dụ, hệ thống đặt hàng nhận `POST /orders`, ghi đơn và trả `202 Accepted`. Một worker sau đó thanh toán qua nhà cung cấp bên ngoài. Nếu API chỉ ghi log rằng đã nhận yêu cầu, worker chỉ ghi log lỗi với mã nội bộ riêng, còn hàng đợi không có số liệu độ trễ, đội vận hành sẽ không biết một đơn bị thất bại ở bước nào. Nếu log ở bước xác thực cũng thiếu dấu vết, đội bảo mật khó phân biệt lỗi kỹ thuật với việc truy cập bị từ chối đúng chính sách.

**Observability** giúp suy luận trạng thái bên trong hệ thống từ các tín hiệu bên ngoài. **Monitoring** thường kiểm tra những điều đã dự tính trước như CPU, độ trễ hoặc tỉ lệ lỗi. Giảm blind spot cần cả hai: chỉ báo sớm cho lỗi đã biết và khả năng điều tra đường đi không lường trước. Đây cũng là một phần của *secure design*: phát hiện hành vi bất thường, kiểm chứng chính sách ở từng ranh giới tin cậy và tránh đưa ra quyết định kiến trúc dựa trên thông tin thiếu.

Một dashboard "mọi service đều healthy" chưa chứng minh được hành trình người dùng hoạt động. Các service có thể khỏe riêng lẻ trong khi sự kiện bị kẹt giữa chúng, một nhánh fan-out thất bại hoặc tác vụ được xử lý hai lần.

## 2. Lập bản đồ luồng xử lý và ranh giới tin cậy

Trước khi thêm công cụ, hãy vẽ **đường đi thực tế của một giao dịch quan trọng**, gồm cả nhánh lỗi và nơi lưu trạng thái. Xác định điểm vào, điểm ra, call đồng bộ, event bất đồng bộ, retry, timeout, nhánh xử lý song song, thành phần do bên thứ ba quản lý và nơi có quyết định cấp quyền.

```mermaid
flowchart LR
    U[Client] --> G[API gateway]
    G --> A[Order API]
    A --> D[(Order DB)]
    A --> Q[(Message broker)]
    Q --> W[Payment worker]
    W --> P[Payment provider]
    W --> D
    W --> E[Notification worker]

    G -. Xác thực / rate limit .-> A
    A -. Trace context .-> Q
    Q -. Trace context .-> W
    W -. Kết quả / retry .-> P
```

Đối với sơ đồ trên, hỏi ở từng cạnh: **Ai gọi ai? Có thể mất hoặc nhân đôi dữ liệu ở đâu? Quyết định bảo mật nào được thực hiện? Tín hiệu nào chứng minh bước đó đã bắt đầu, kết thúc và có kết quả?**

| Vị trí dễ có điểm mù | Triệu chứng | Tín hiệu cần bổ sung |
| --- | --- | --- |
| Gateway → ứng dụng | Client nhận `403`, ứng dụng không thấy request | Gateway access log có quyết định từ chối, route đã chuẩn hóa, request/trace ID và lý do từ chối ở mức an toàn |
| Ứng dụng → database | Timeout nhưng không biết do pool, query hay khóa | Client span cho thao tác DB; metrics thời gian chờ connection, query latency, số lỗi và timeout |
| Producer → broker | API trả `202` nhưng job không chạy | Kết quả publish/ack, số message đang đợi, tuổi message lớn nhất, dead-letter count |
| Broker → consumer | Một job chậm hoặc bị xử lý lặp | Consumer span, message ID, attempt count, thời gian từ enqueue đến xử lý và kết quả idempotency |
| Worker → API bên ngoài | Có retry nhưng chỉ lưu lỗi cuối | Mỗi attempt có outcome, tổng thời gian, timeout, response code dạng nhóm và trạng thái circuit breaker |
| Luồng fan-out | Một nhánh thành công che mất nhánh lỗi | Trace chứa các nhánh; kết quả từng nhánh và quy tắc xác định thành công tổng thể |
| Xác thực/ủy quyền | Truy cập bị từ chối nhưng không biết chính sách nào | Audit event có actor định danh phù hợp, resource, policy ID/version, decision, reason code và request ID |
| Pipeline telemetry | Dashboard im lặng khi exporter bị lỗi | Metrics của collector/exporter: ingest, drop, queue, retry, lag và heartbeat |

Những vị trí không kiểm soát được mã nguồn, như CDN hoặc dịch vụ thanh toán bên ngoài, vẫn cần đo tại **ranh giới do mình sở hữu**: thời điểm bắt đầu/kết thúc, mã trạng thái, timeout và tỷ lệ yêu cầu bị ảnh hưởng. Không thể kết luận nguyên nhân ở bên trong nhà cung cấp chỉ từ một HTTP `504` ở phía mình.

## 3. Thiết kế hợp đồng telemetry cho mỗi chặng

Ba nguồn tín hiệu chính bổ trợ cho nhau, không thay thế cho nhau:

| Tín hiệu | Trả lời câu hỏi | Ví dụ thiết kế |
| --- | --- | --- |
| **Metrics** | Lỗi xảy ra với tần suất và quy mô nào? | `http_requests_total{service,route,status_class}`, độ trễ p95/p99, queue lag, retry count |
| **Traces** | Một giao dịch đi qua những chặng nào, tắc ở đâu? | Gateway span → API span → producer span → consumer span → provider call |
| **Structured logs** | Chính xác sự kiện, trạng thái hay quyết định nào đã xảy ra? | `payment.retry_scheduled`, `authz.denied` cùng `trace_id`, `span_id`, reason code |

Với thao tác nhạy cảm, bổ sung **security audit event** có tính đầy đủ và kiểm soát truy cập riêng. Audit trail dùng để quy trách nhiệm hoặc chứng minh quyết định bảo mật; trace lấy mẫu và log debug thông thường không bảo đảm đủ cho mục đích này.

Một hợp đồng tối thiểu cho mỗi chặng quan trọng nên mô tả:

- **Identity của thao tác:** service, operation/route ở dạng chuẩn hóa, deployment version, environment và vùng/zone khi hữu ích.
- **Liên kết:** `trace_id`, `span_id`, thông tin parent/link, `correlation_id` hoặc business operation ID đã được kiểm soát dữ liệu nhạy cảm.
- **Vòng đời:** lúc bắt đầu, lúc kết thúc, duration, outcome (`success`, `denied`, `timeout`, `error`, `cancelled`) và reason code có từ vựng ổn định.
- **Tác động:** kích thước hoặc số lượng dữ liệu xử lý, số attempt, queue wait, đích phụ thuộc ở dạng nhóm an toàn.
- **Tính tin cậy:** metadata thời gian, dấu hiệu sample, số telemetry bị mất và mức độ hoàn chỉnh của liên kết.

Đặc biệt, **outcome của một service không tự động là outcome của giao dịch**: một API trả `202` chỉ xác nhận đã nhận hoặc đã đưa công việc vào hàng đợi theo ngữ nghĩa API đó. Cần tín hiệu kết thúc từ worker hoặc từ trạng thái nghiệp vụ để biết giao dịch đã thực sự hoàn tất.

### Metrics nên đo ở ranh giới nào?

Theo mô hình RED cho các API, theo dõi *Rate, Errors, Duration*. Với tài nguyên và hàng đợi, bổ sung *Utilization, Saturation* (chẳng hạn connection pool usage và queue backlog). Với xử lý bất đồng bộ, hai con số khác nhau cần được tách riêng:

- **Queue waiting time:** từ lúc broker nhận message tới lúc consumer bắt đầu xử lý.
- **Processing time:** từ khi consumer bắt đầu đến khi hoàn thành hoặc thất bại.

Nếu chỉ đo processing time, một worker chạy nhanh vẫn có thể che giấu tình trạng job nằm trong hàng đợi hàng giờ. Đừng dùng `trace_id`, `user_id`, raw URL hoặc message ID làm nhãn metrics vì cardinality có thể tăng rất lớn; dùng chúng trong trace/log có bảo vệ và chỉ dùng nhãn đã chuẩn hóa cho metrics.

## 4. Liên kết ngữ cảnh xuyên dịch vụ

### 4.1 Distributed tracing và correlation ID

Thông thường, mỗi giao dịch quan sát được mang một **trace ID**, mỗi công đoạn mang một **span ID**. Span mô tả tên thao tác, thời gian, thuộc tính và lỗi; quan hệ parent-child hoặc span link thể hiện đường đi. **Correlation ID** có thể dùng như một khóa tra cứu nghiệp vụ hoặc vận hành khi trace bị lấy mẫu, song cần định nghĩa rõ nguồn sinh, phạm vi và thời hạn sử dụng.

Với HTTP, dùng chuẩn W3C Trace Context (`traceparent`, và `tracestate` khi cần) qua các hop có thể kiểm soát. Ví dụ minh họa về định dạng:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Mỗi dịch vụ tạo span mới khi xử lý; các dịch vụ không cần sao chép `span_id` của nhau. Với hệ thống có service mesh, kiểm tra span được tạo ở tầng proxy và ứng dụng để tránh coi hai đoạn trùng lặp là hai giao dịch khác nhau.

**Trace context là dữ liệu theo dõi, không phải bằng chứng xác thực.** Không lấy `trace_id`, baggage hay header do client cung cấp làm cơ sở quyết định `allow/deny`. Ở ingress phải kiểm tra cú pháp, kích thước, chính sách tin cậy; có thể tạo trace mới hoặc liên kết với trace được cấp từ ngoài theo chính sách. Danh tính người dùng và tenant phải đến từ cơ chế xác thực/ủy quyền đã kiểm chứng.

### 4.2 Qua hàng đợi và xử lý bất đồng bộ

Lỗi phổ biến là ngữ cảnh bị đứt khi một HTTP request đẩy công việc vào queue. Producer cần truyền trace context qua metadata/message headers được broker hỗ trợ, consumer cần trích xuất rồi tạo span xử lý mới. Nếu một message bắt nguồn từ nhiều sự kiện hoặc được gom batch, sử dụng **span links** để thể hiện nhiều nguồn thay vì gán bừa một parent.

```text
HTTP: POST /orders
  └─ order.create                [trace A]
      ├─ database.insert
      └─ queue.publish
           → message headers: traceparent, correlation_id (đã kiểm soát)
                └─ queue.consume
                    ├─ payment.attempt #1 → timeout
                    ├─ payment.attempt #2 → success
                    └─ order.mark_paid
```

Đây là **pseudocode** cho cách truyền ngữ cảnh; API cụ thể khác nhau theo SDK và broker:

```text
on_publish(order_event):
    headers = telemetry.inject_context(current_context)
    headers["correlation_id"] = safe_operation_id
    broker.publish(topic="payment.requested", headers=headers, body=order_event)
    record_metric("message_publish", result="acknowledged_or_failed")

on_consume(message):
    parent_context = telemetry.extract_context(message.headers)
    with telemetry.start_consumer_span("payment.process", parent_context):
        record_queue_wait(message.created_at)
        attempt_payment_with_explicit_timeout_and_retry_events()
        acknowledge_only_according_to_processing_contract()
```

Trong thực tế, phải xác định riêng **phạm vi tin cậy của message headers**. Consumer không tự động chấp nhận header do bên ngoài gửi để quyết định tenant hoặc quyền. Nếu cần xử lý lại, *retry* phải gắn `attempt` vào cùng thao tác logic nhưng vẫn phân biệt được mỗi lần gọi. Message ID hỗ trợ chống trùng lặp và điều tra; nó không thay thế idempotency key hoặc thiết kế xử lý đúng một lần ở cấp nghiệp vụ.

### 4.3 Logs có cấu trúc và có thể nối với traces

Một log hữu ích cần nội dung nhất quán, tránh chỉ ghi chuỗi khó truy vấn như `something went wrong`:

```json
{
  "timestamp": "2026-12-03T04:10:11.123Z",
  "level": "WARN",
  "service": "payment-worker",
  "operation": "payment.process",
  "event": "provider.timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "correlation_id": "op_7e32",
  "attempt": 2,
  "dependency": "payment-provider",
  "timeout_ms": 2000,
  "outcome": "retry_scheduled"
}
```

Dữ liệu trong ví dụ chỉ để minh họa. Log thực tế không nên chứa mật khẩu, access token, session cookie, thông tin thẻ hoặc nguyên văn payload. Nếu cần nhận diện một đối tượng, dùng định danh nội bộ có chính sách truy cập hoặc phép ánh xạ phù hợp; không biến hash tùy tiện thành giải pháp ẩn danh vì các giá trị có không gian nhỏ có thể bị dò ngược.

## 5. Những kiểu lỗi dễ bị telemetry bỏ sót

| Trường hợp | Vì sao dễ gây hiểu nhầm | Cách thể hiện rõ |
| --- | --- | --- |
| **Timeout** | Client hết thời gian chờ trong khi server có thể vẫn đang chạy | Span client có timeout; span server ghi trạng thái thực, timeout budget và tác vụ có bị hủy không |
| **Retry** | Lỗi tạm thời biến mất sau lần thử thành công | Ghi số attempt, delay, tổng thời gian và kết quả từng attempt; giám sát retry amplification |
| **Circuit breaker** | Không có request xuống dependency nên không có lỗi phía dependency | Ghi quyết định `open/half-open/closed`, số call bị từ chối cục bộ và fallback outcome |
| **Fan-out** | Nhánh thành công khiến tổng thể trả `200` dù dữ liệu thiếu | Span cho từng nhánh, chính sách partial success và metric mức hoàn chỉnh kết quả |
| **Cancellation** | Hết request nhưng job nền vẫn chạy | Liên kết cancellation/deadline với việc dừng tác vụ và theo dõi orphan work |
| **Duplicate delivery** | Message được xử lý hai lần mà logs đều báo success | Theo dõi duplicate detection, idempotency outcome và business operation ID |
| **Dead-letter queue** | Lỗi biến mất khỏi active queue | Đếm message vào DLQ, độ tuổi, nguyên nhân và tỷ lệ xử lý lại thành công |
| **Thay đổi cấu hình/policy** | Lỗi trùng thời điểm deploy nhưng không có ngữ cảnh | Gắn version, config revision, policy version và deployment event vào dashboard/trace |

Một vấn đề khác là **clock skew**: các máy có đồng hồ lệch có thể khiến timeline trông như sự kiện xảy ra ngược. Dùng thời gian monotonic trong process để tính duration khi có thể, đồng bộ đồng hồ hệ thống, và dựa vào quan hệ parent/link, message enqueue/dequeue cùng các mốc đo tại một bên để suy luận thứ tự. Không mặc định timestamp của hai máy bất kỳ là bằng chứng tuyệt đối về quan hệ nhân quả.

Hãy phân biệt **"không xảy ra lỗi"** và **"không thấy dữ liệu lỗi"**. Nếu một pod chết trước khi flush telemetry, thiếu log không cho phép kết luận thao tác đã thành công. Có thể bổ sung server-side acknowledgment, metric tồn đọng, kiểm tra trạng thái cuối từ database và synthetic transaction để tạo bằng chứng độc lập.

## 6. Thu thập đủ dữ liệu nhưng tránh tạo rủi ro bảo mật

Observability có thể trở thành một mặt phẳng chứa dữ liệu nhạy cảm và cửa ngõ truy cập liên dịch vụ. Cần thiết kế ngay từ đầu theo các nguyên tắc bảo mật của module:

1. **Đặc quyền tối thiểu:** mỗi service chỉ có quyền ghi đến endpoint telemetry cần thiết; người xem log/trace được phân quyền theo môi trường, vai trò và tenant. Quyền xuất dữ liệu hoặc thay đổi chính sách lưu trữ cần kiểm soát chặt hơn quyền chỉ xem dashboard.
2. **Mặc định an toàn:** instrumentation ghi những trường được phép (*allowlist*), chuẩn hóa route và error code, cắt bỏ dữ liệu nhạy cảm trước khi gửi. Không mặc định thu nguyên request/response body rồi trông chờ lọc ở dashboard.
3. **Phòng vệ chiều sâu:** TLS trong truyền tải, xác thực giữa producer/collector/backend, phân vùng dữ liệu, mã hóa khi lưu phù hợp và audit việc xem/truy xuất telemetry. Redaction ở nguồn vẫn cần thiết dù backend đã có access control.
4. **Ranh giới tin cậy:** coi inbound trace headers, baggage và metadata từ đối tác là dữ liệu không tin cậy; xác thực identity và tenant qua luồng bảo mật riêng. Giới hạn kích thước và số lượng thuộc tính để giảm nguy cơ lạm dụng tài nguyên.
5. **Giảm bề mặt tấn công:** tắt endpoint debug công khai, loại bỏ exporter không dùng, giới hạn cổng collector và không bật trace chi tiết vô thời hạn ở production.
6. **Xử lý lỗi theo hướng bảo vệ hệ thống:** lỗi exporter không được tự động bỏ qua bước authorization hay làm lộ dữ liệu. Với audit bắt buộc theo chính sách, thiết kế cơ chế ghi bền vững, kiểm soát backpressure và quy tắc ứng xử khi audit sink không khả dụng; không âm thầm tuyên bố audit đã ghi thành công.

**Sampling là một quyết định về dữ liệu, không chỉ tối ưu chi phí.** Head sampling có thể bỏ lỡ giao dịch hiếm trước khi biết nó lỗi; tail sampling có thể giữ trace chậm/lỗi nhưng cần bộ nhớ và cơ chế thu gom phù hợp. Dùng chiến lược có ngân sách và phù hợp SLO, ví dụ giữ tỷ lệ cao hơn cho đường đi hiếm và lỗi đã quan sát được, song vẫn phải giám sát tỉ lệ lấy mẫu, số trace bị drop và phân bố tuyến được quan sát. Không suy luận tỉ lệ lỗi toàn hệ thống bằng cách đếm trực tiếp số trace đã sample nếu không hiệu chỉnh thiên lệch.

**Security audit không được phụ thuộc vào việc trace được sample hay không.** Các sự kiện truy cập và thay đổi quyền cần cơ chế lưu giữ đáng tin cậy riêng theo mức rủi ro và chính sách của tổ chức. Tăng log level trong sự cố cũng cần giới hạn thời gian, người được quyền thao tác và lọc dữ liệu trước khi thu thập.

## 7. Quan sát chính pipeline observability

Điểm mù nguy hiểm nhất là *mất chính telemetry*. Cần đo và cảnh báo cho pipeline từ SDK/agent đến collector và kho lưu trữ:

| Thành phần | Chỉ báo sức khỏe cần có | Hành động khi bất thường |
| --- | --- | --- |
| SDK/exporter | Số batch gửi, lỗi gửi, queue đầy, số span/log bị drop | Kiểm tra giới hạn buffer, cấu hình exporter, lỗi mạng |
| Collector | Ingest rate, export failures, retry, queue length, memory và CPU | Mở rộng hoặc điều chỉnh pipeline; tìm nghẽn theo receiver/exporter |
| Broker/transport | Lag, backlog age, lỗi publish và mất kết nối | Kiểm tra consumer và xác nhận truyền dữ liệu |
| Backend | Độ trễ ingest/index, query failures, quota và retention | Kiểm tra khả năng truy vấn và giới hạn lưu trữ |
| Dashboard/alert | Dữ liệu mới nhất cách hiện tại bao lâu, thiếu series từ service quan trọng | Cảnh báo về **data missing** chứ không diễn giải rỗng là zero |

Các dịch vụ quan trọng nên có heartbeat hoặc một probe được kiểm soát, đi qua luồng thực rồi kiểm tra end-to-end dấu vết đến được backend. Black-box synthetic checks như tạo đơn thử trong môi trường an toàn cung cấp góc nhìn độc lập với instrumentation. Đừng đặt ngưỡng cảnh báo chỉ trên giá trị lỗi lớn hơn 0: khi nguồn dữ liệu ngừng gửi, alert phải nhận biết trường hợp **thiếu tín hiệu**.

Nếu collector quá tải, phải biết telemetry nào bị drop và chính sách ưu tiên dữ liệu nào được áp dụng. Nếu ghi đồng bộ vào collector gây chậm đường đi xử lý, hãy đánh giá buffer bất đồng bộ có giới hạn và cơ chế giảm tải. Tách yêu cầu về độ bền của audit trail khỏi telemetry phục vụ debug để tránh một chính sách chung gây thất thoát hoặc chặn hệ thống ngoài dự kiến.

## 8. Đo độ phủ blind spot và gắn với trải nghiệm người dùng

Độ phủ không chỉ là "đã cài agent cho tất cả pod". Một cách đánh giá hữu ích là lập *critical journey matrix* gồm các cạnh quan trọng trong đường đi nghiệp vụ và bằng chứng quan sát bắt buộc cho từng cạnh.

| Chặng trên hành trình thanh toán | Trace liên kết? | Metric kết quả? | Có bằng chứng trạng thái cuối? |
| --- | --- | --- | --- |
| Gateway → order API | Có | Có | HTTP outcome |
| Order API → queue | Có | Có | Broker ack hoặc publish failure |
| Queue → payment worker | **Chưa** | Có | Job state |
| Worker → payment provider | Có | Có | Payment outcome |
| Worker → order DB | Có | Có | Order marked paid/failed |

Nếu hệ thống có 5 cạnh *critical* và 4 cạnh đáp ứng đầy đủ các điều kiện quy định, độ phủ cạnh ở ví dụ là **4/5 = 80%**. Đây chỉ là chỉ số nội bộ để ưu tiên cải thiện, không phải xác suất truy vết thành công hay bằng chứng hệ thống an toàn. Nên đánh trọng số cao hơn cho đường đi nhạy cảm và theo dõi cả tính *đúng* của liên kết, không chỉ sự hiện diện của một ID.

Song song đó, thiết lập SLI/SLO theo kết quả end-to-end. Chẳng hạn: **99,9% yêu cầu tạo đơn hợp lệ phải đến trạng thái thanh toán kết thúc trong 5 phút**, với định nghĩa rõ mẫu số, cửa sổ thời gian và trạng thái nào được tính là thành công. Nếu chỉ theo dõi HTTP `2xx`, hệ thống có thể đạt SLO trên dashboard dù worker mắc kẹt. Với một SLO theo tỷ lệ 99,9% trong cửa sổ 30 ngày, error budget về *tỷ lệ yêu cầu* là 0,1% tổng số yêu cầu đủ điều kiện; không tự động quy đổi thành số phút downtime khi SLI đo theo request.

Để phát hiện "span biến mất", có thể đối chiếu các mốc độc lập: số yêu cầu publish được broker xác nhận, số message bắt đầu xử lý và số thao tác có trạng thái cuối. Sai lệch phải xét độ trễ cho phép, retention và retry; không kỳ vọng mọi counter bằng nhau tại từng giây. Dữ liệu mismatch là manh mối điều tra, chưa đủ kết luận thất thoát.

## 9. Quy trình triển khai theo từng bước

**Bước 1 — Chọn hành trình trọng yếu.** Ưu tiên giao dịch có ảnh hưởng lớn đến khách hàng hoặc liên quan xác thực, cấp quyền, thanh toán và dữ liệu nhạy cảm. Ghi rõ trạng thái kết thúc hợp lệ và ngưỡng thời gian.

**Bước 2 — Vẽ dependency graph và trust boundaries.** Liệt kê tất cả hop (kể cả edge, queue, bên thứ ba), đường lỗi, nhánh retry/fallback và nơi cần audit. Đánh dấu vùng không sở hữu source code.

**Bước 3 — Định nghĩa telemetry contract.** Chọn tên operation, outcome, reason code, nhãn metrics an toàn và các trường correlation. Xác định nơi phát sinh ID, cách truyền nó và chính sách lưu dữ liệu.

**Bước 4 — Instrument từ ingress đến kết quả cuối.** Ưu tiên propagation qua async boundary, client/server spans và metric kết quả end-to-end; bổ sung structured logs tại các quyết định hoặc lỗi cần giải thích. Không bắt đầu bằng cách tăng log debug toàn cục.

**Bước 5 — Chứng minh độ phủ bằng lỗi kiểm soát.** Thử timeout từ provider, worker crash trước ack, message trùng, DLQ, fan-out partial failure, `403` tại gateway và collector mất kết nối. Với mỗi kịch bản, xác nhận có thể trả lời "bước nào, tác động tới giao dịch nào, kết quả cuối ra sao".

**Bước 6 — Đặt dashboard, alert và runbook.** Cảnh báo theo SLO, queue age, error rate, audit pipeline và data missing. Runbook phải chỉ rõ các truy vấn theo trace ID/correlation ID, cách đối chiếu database state và nơi chuyển cấp khi phụ thuộc bên ngoài bị lỗi.

**Bước 7 — Kiểm tra sau thay đổi.** Mỗi khi thêm service, thay broker, đổi policy hoặc phát hành nhánh xử lý mới, cập nhật bản đồ và chạy lại kịch bản cần thiết. Độ phủ là thuộc tính của kiến trúc đang vận hành, không phải việc cài đặt một lần.

## 10. Tình huống thực hành: đơn hàng bị treo ở trạng thái pending

**Bối cảnh:** API trả `202` cho yêu cầu thanh toán, metric độ trễ API vẫn tốt, nhưng một số đơn giữ trạng thái `PENDING` hơn 15 phút. Gateway và order API có trace, payment worker có log nhưng không nối được với trace. Broker không đo tuổi message và dashboard không có điều kiện "không nhận dữ liệu".

**Nhiệm vụ:** Xác định điểm mù chính, đề xuất ba thay đổi ưu tiên và thiết kế phép kiểm chứng sau sửa.

**Hướng giải tham khảo:**

1. **Điểm mù:** thiếu context propagation từ producer qua message headers đến consumer; thiếu queue waiting time/backlog age; thiếu tín hiệu kết quả end-to-end. API response `202` không chứng minh thanh toán xong.
2. **Thay đổi ưu tiên:** truyền trace context an toàn và tạo consumer span; thêm metrics queue age/DLQ/retry cùng cảnh báo khi thiếu dữ liệu; đo SLI từ thời điểm tiếp nhận đơn tới trạng thái `PAID` hoặc `FAILED` trong thời hạn quy định. Log sự kiện quyết định xử lý có `correlation_id` và outcome mà không chứa dữ liệu thanh toán nhạy cảm.
3. **Kiểm chứng:** phát thử các đơn với marker trong môi trường kiểm thử; làm chậm consumer, mô phỏng provider timeout và tái phát message. Quan sát được thời gian ở queue, các attempt, kết quả idempotency và trạng thái cuối. Ngắt đường telemetry để xác nhận alert data missing hoạt động, đồng thời kiểm tra đường authorization và xử lý nghiệp vụ không thay đổi ngoài chính sách sự cố đã thiết kế.

Một dashboard hữu ích cho kịch bản này phải cho phép bắt đầu từ **một đơn hàng bị treo**, tìm trace hoặc correlation ID, nhìn được quãng thời gian nằm trong queue, từng lần gọi provider và trạng thái cuối trong database. Khi một đoạn không có span, dashboard cần có tín hiệu khác chứng minh không phải toàn bộ pipeline đã im lặng.

## 11. Checklist đánh giá một thiết kế quan sát an toàn

- [ ] Có bản đồ các critical journey, nhánh lỗi và trust boundary được cập nhật.
- [ ] Mỗi hop quan trọng có bằng chứng bắt đầu, kết thúc, outcome và latency; chặng async có queue wait riêng.
- [ ] Trace context được truyền qua HTTP và broker theo quy tắc rõ ràng; span links được dùng khi không có quan hệ parent-child đơn giản.
- [ ] Có thể truy từ sự cố người dùng tới request, attempt, dependency và trạng thái nghiệp vụ cuối.
- [ ] Retry, timeout, fallback, duplicate, DLQ, cancellation và partial success đều có dấu hiệu điều tra.
- [ ] Metrics không dùng nhãn cardinality cao; sampling được đo và hiểu thiên lệch.
- [ ] Audit event cho quyết định bảo mật được lưu theo hợp đồng riêng, không phụ thuộc vào trace sampling.
- [ ] Không lưu secrets hoặc payload nhạy cảm trong logs, spans, headers theo dõi; collector và backend được giới hạn quyền truy cập.
- [ ] Pipeline telemetry có metrics drop, lag, retry và alert khi thiếu dữ liệu.
- [ ] Có thử nghiệm lỗi kiểm soát và tiêu chí chấp nhận gắn với SLI/SLO end-to-end.

## Kết luận

Giảm blind spot không đồng nghĩa với ghi lại mọi byte dữ liệu. Một thiết kế tốt xác định **những sự kiện nào phải có bằng chứng**, liên kết chúng xuyên các chặng phân tán và bảo vệ chính dữ liệu quan sát. Khi tracing, metrics, structured logs, audit trail và kiểm tra độ phủ được thiết kế cùng ranh giới tin cậy, đội kỹ thuật có thể chẩn đoán lỗi nhanh hơn, đo đúng trải nghiệm thực tế và kiểm chứng rằng các quyết định bảo mật thực sự có hiệu lực trong lúc hệ thống gặp sự cố.
