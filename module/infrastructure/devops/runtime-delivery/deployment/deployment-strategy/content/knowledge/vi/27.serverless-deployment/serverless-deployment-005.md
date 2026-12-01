# Phân biệt đường gọi đồng bộ với xử lý sự kiện bất đồng bộ

Trong kiến trúc serverless, một function có thể được gọi trực tiếp qua HTTP/API và trả kết quả ngay cho caller, hoặc được kích hoạt bởi một event/message rồi xử lý độc lập ở phía sau. Hai cách này khác nhau về thời gian phản hồi, mức độ ghép nối, cơ chế retry, cách xử lý lỗi, khả năng mở rộng và trải nghiệm người dùng. Chọn sai mô hình có thể khiến request giữ kết nối quá lâu, function timeout, message bị xử lý lặp, queue backlog tăng hoặc caller tưởng công việc đã hoàn tất trong khi thực tế mới chỉ được tiếp nhận.

Đường gọi **đồng bộ (synchronous)** phù hợp khi caller cần kết quả ngay để tiếp tục một bước tương tác. Đường xử lý **bất đồng bộ (asynchronous)** phù hợp khi công việc có thể hoàn thành sau, cần tách tải, chịu được thời gian xử lý dài hoặc cần retry độc lập. Trong nhiều hệ thống, hai mô hình kết hợp với nhau: API đồng bộ xác thực và ghi nhận yêu cầu, sau đó phát event để worker xử lý; caller nhận mã theo dõi và truy vấn trạng thái hoặc nhận callback khi hoàn tất.

Bài học này giải thích cách chọn và triển khai hai đường xử lý trong môi trường serverless, nơi function có thể được kích hoạt bởi API Gateway, queue, event bus, object storage, scheduler hoặc workflow orchestrator. Nội dung cũng liên hệ tới phát hành phiên bản mới, tương thích event schema, quan sát release và rollback an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt request-response đồng bộ với event-driven bất đồng bộ.
2. Chọn mô hình theo yêu cầu latency, thời lượng công việc, coupling và trải nghiệm người dùng.
3. Thiết kế API tiếp nhận công việc bất đồng bộ và trả operation ID.
4. Xử lý timeout, retry, idempotency, duplicate delivery và partial failure.
5. Phân biệt queue, event bus, pub/sub và workflow orchestration.
6. Thiết kế backpressure, concurrency limit, DLQ và cơ chế replay.
7. Theo dõi correlation ID, trace context và trạng thái xử lý xuyên các function.
8. Quản lý event schema và tương thích phiên bản khi triển khai serverless.
9. Kết hợp sync và async để đáp ứng SLO, kiểm soát chi phí và rollback.

## 1. Hai mô hình xử lý chính

### 1.1. Đường gọi đồng bộ: caller chờ kết quả

Trong mô hình đồng bộ, caller gửi request tới API/function, chờ function thực thi và nhận response trong cùng một luồng tương tác. Ví dụ:

- Frontend gọi API để lấy hồ sơ người dùng.
- Service gọi function tính phí vận chuyển và cần kết quả để báo giá.
- API kiểm tra quyền truy cập hoặc validate dữ liệu trước khi chấp nhận giao dịch.
- Một service gọi function nội bộ để tính toán ngắn, có giới hạn thời gian rõ ràng.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant F as Serverless Function
    participant D as Database / Service
    C->>G: HTTP request
    G->>F: Invoke đồng bộ
    F->>D: Đọc / ghi / tính toán
    D-->>F: Kết quả
    F-->>G: HTTP response
    G-->>C: 2xx / 4xx / 5xx
```

Caller nhận kết quả cuối của operation hoặc lỗi trong cùng request. Vì caller giữ kết nối chờ, thời gian thực thi, thời gian chờ dependency và thời gian truyền response đều ảnh hưởng latency đầu cuối.

### 1.2. Xử lý sự kiện bất đồng bộ: caller không chờ công việc hoàn tất

Trong mô hình bất đồng bộ, producer gửi event/message tới queue hoặc event bus. Hệ thống tiếp nhận và lưu/định tuyến thông điệp; worker/function xử lý sau đó. Producer thường chỉ nhận xác nhận rằng thông điệp đã được tiếp nhận, không phải kết quả nghiệp vụ cuối cùng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API / Producer
    participant Q as Queue / Event Bus
    participant W as Serverless Worker
    participant D as Database / External API
    C->>A: Submit job
    A->>Q: Publish message
    Q-->>A: Accepted / message ID
    A-->>C: 202 Accepted + operation ID
    Q->>W: Deliver event
    W->>D: Process work
    D-->>W: Result
    W->>D: Persist status/result
```

Caller kết thúc request sớm; công việc tiếp tục độc lập. Kết quả được lưu để caller truy vấn, hoặc hệ thống gửi callback/webhook/notification khi hoàn tất.

### 1.3. So sánh nhanh

| Tiêu chí | Đồng bộ (sync) | Bất đồng bộ (async) |
| --- | --- | --- |
| Quan hệ thời gian | Caller chờ operation | Producer và consumer tách thời gian |
| Response ban đầu | Kết quả hoặc lỗi của operation | Xác nhận đã nhận/đưa vào xử lý |
| Latency người dùng | Phải nằm trong budget của request | Có thể trả nhanh, kết quả đến sau |
| Thời lượng công việc | Thường ngắn, có giới hạn | Có thể dài, chia bước hoặc retry |
| Coupling | Caller phụ thuộc availability/latency của downstream | Giảm coupling thời gian; vẫn phụ thuộc contract và broker |
| Retry | Caller/gateway/service retry; dễ tạo duplicate nếu không idempotent | Broker/event source có thể retry delivery; consumer phải idempotent |
| Backpressure | Thường biểu hiện thành latency, timeout hoặc reject | Queue backlog, throttling và concurrency control |
| Quan sát | Một request/trace thường có response cuối | Cần theo dõi message, operation và các bước xử lý riêng |
| Phù hợp | Đọc dữ liệu, validate, thao tác nhanh cần kết quả ngay | Email, export, media processing, batch, workflow dài |

Không có mô hình nào luôn tốt hơn. Một API có thể dùng sync cho bước xác thực/ghi nhận và async cho công việc tốn thời gian.

## 2. Chọn mô hình theo yêu cầu của hệ thống

### 2.1. Khi nào nên dùng đồng bộ?

Dùng sync khi:

- Caller thực sự cần kết quả để quyết định bước tiếp theo.
- Công việc ngắn và thời gian thực thi có thể dự đoán.
- Dependency cần thiết có SLO latency phù hợp.
- Request có thể hoàn tất trong timeout của client, gateway, runtime và downstream.
- Việc trả lỗi ngay có giá trị hơn việc xếp hàng chờ xử lý.

Ví dụ: tra cứu số dư, kiểm tra quyền, tính giá đơn giản, validate coupon hoặc lấy cấu hình. Với thao tác ghi có side effect, cần idempotency nếu client retry sau timeout vì server có thể đã commit nhưng response bị mất.

### 2.2. Khi nào nên dùng bất đồng bộ?

Dùng async khi:

- Công việc dài hơn request timeout hoặc có thời lượng khó dự đoán.
- Có thể chấp nhận kết quả tới sau.
- Muốn hấp thụ traffic burst bằng queue buffer.
- Cần retry độc lập khi dependency tạm thời lỗi.
- Một event cần kích hoạt nhiều consumer độc lập.
- Có thể chia workflow thành các bước có trạng thái bền vững.
- Người dùng có thể nhận operation ID và kiểm tra trạng thái sau.

Ví dụ: tạo báo cáo lớn, gửi email, xử lý ảnh/video, đồng bộ dữ liệu, xử lý webhook, tạo hóa đơn PDF hoặc chạy tác vụ hậu giao dịch.

### 2.3. Không dùng async để che giấu một API không có thiết kế trạng thái

Trả `202 Accepted` chỉ có ý nghĩa khi hệ thống đã tiếp nhận công việc một cách đáng tin cậy và caller có cách biết trạng thái. Nếu API trả 202 trước khi message được ghi bền vững, sự cố process có thể làm mất yêu cầu. Nếu không có operation ID, status endpoint hoặc callback contract, caller không biết công việc thành công hay thất bại.

### 2.4. Ma trận quyết định

| Nhu cầu | Mô hình gợi ý | Lý do |
| --- | --- | --- |
| Đọc dữ liệu nhỏ, cần ngay | Sync | Kết quả nhanh, luồng đơn giản |
| Validate trước khi nhận yêu cầu | Sync | Caller cần biết có thể tiếp tục hay không |
| Tạo report mất vài phút | Async | Không giữ HTTP request trong thời gian dài |
| Gửi email/SMS sau giao dịch | Async | Có thể retry độc lập và không chặn response chính |
| Gọi nhiều service để tạo một kết quả cần ngay | Sync hoặc workflow có timeout | Cần quyết định có trả kết quả tổng hợp trong request không |
| Xử lý file sau khi upload | Event-driven async | Object event kích hoạt worker |
| Nhiều consumer phản ứng với cùng sự kiện | Event bus/pub-sub | Tách producer khỏi từng consumer |
| Chuỗi bước dài, có trạng thái và bù trừ | Workflow orchestration | Quản lý retry, timeout và compensation theo bước |

## 3. Đường gọi đồng bộ trong serverless

### 3.1. Request lifecycle

Một request sync thường trải qua:

1. Client gửi request và có thể truyền idempotency/correlation key.
2. API Gateway xác thực, áp dụng quota/rate limit và chuyển request.
3. Runtime khởi tạo hoặc tái sử dụng execution environment.
4. Function validate input, gọi dependency và thực hiện logic.
5. Function trả response; gateway ánh xạ thành HTTP response.
6. Client nhận kết quả hoặc timeout/connection error.

Cold start, queueing nội bộ của nền tảng, network, dependency latency và serialization đều có thể nằm trong latency tổng. Cần đo p50/p95/p99 chứ không chỉ đo thời gian code chạy bên trong function.

### 3.2. Timeout là ngân sách đầu cuối

Timeout của client, API Gateway, function runtime và dependency cần được cấu hình nhất quán. Ví dụ, nếu client timeout sau 5 giây nhưng function tiếp tục chạy 20 giây, client có thể retry trong khi operation đầu vẫn đang xử lý. Nếu gateway timeout ngắn hơn runtime, caller nhận lỗi dù function có thể hoàn tất side effect sau đó.

Một quy tắc thiết kế:

- Timeout dependency phải thấp hơn deadline còn lại của request.
- Function cần kiểm tra deadline/cancellation trước khi bắt đầu bước mới.
- Tổng timeout downstream không được vượt budget đầu cuối.
- Response cần có error code phân biệt timeout, validation và dependency failure.
- Operation ghi dữ liệu cần idempotency hoặc trạng thái để xử lý retry sau timeout.

Không tăng timeout vô hạn để xử lý tác vụ dài. Nếu công việc không thể hoàn tất trong budget tương tác, chuyển sang async.

### 3.3. Giới hạn đồng bộ của nền tảng

Serverless platform thường có giới hạn về:

- Thời gian chạy tối đa của invocation.
- Kích thước request/response.
- Số connection đồng thời.
- Memory/CPU và ephemeral storage.
- Concurrency theo function/account/region.
- Thời gian giữ kết nối qua API Gateway hoặc load balancer.

Giới hạn cụ thể khác nhau theo nhà cung cấp và loại trigger. Cần kiểm tra cấu hình runtime đang dùng thay vì giả định một con số chung. Dù function runtime cho phép chạy lâu, client/gateway có thể có timeout ngắn hơn nhiều.

### 3.4. Lỗi một phần trong chuỗi gọi sync

Giả sử API gọi inventory, payment và shipping tuần tự. Nếu payment thành công nhưng shipping timeout, caller nhận lỗi nhưng payment side effect đã xảy ra. Không thể coi HTTP 500 là toàn bộ workflow chưa làm gì.

Các lựa chọn:

- Thiết kế transaction/idempotency ở mức nghiệp vụ.
- Dùng saga/workflow orchestration cho nhiều bước có compensation.
- Trả trạng thái `pending` và tiếp tục xử lý async.
- Ghi operation state bền vững trước khi gọi side effect.

Không dùng một request sync dài làm transaction phân tán giữa nhiều hệ thống.

## 4. Thiết kế API tiếp nhận công việc bất đồng bộ

### 4.1. Mẫu `202 Accepted` và operation ID

Một API async có thể trả:

```http
POST /v1/reports
Idempotency-Key: 4f7f3b1a-...
Content-Type: application/json

{
  "reportType": "monthly-sales",
  "period": "2026-10"
}
```

Response:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_8f3c1
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op_8f3c1",
  "status": "queued",
  "statusUrl": "/v1/operations/op_8f3c1"
}
```

`202` xác nhận request đã được chấp nhận xử lý, không khẳng định report đã hoàn thành. API cần chỉ trả 202 sau khi operation/message được lưu bền vững hoặc có cơ chế đảm bảo không mất việc giữa lúc commit trạng thái và publish event.

### 4.2. Status resource

Caller có thể truy vấn:

```http
GET /v1/operations/op_8f3c1
```

Ví dụ response:

```json
{
  "operationId": "op_8f3c1",
  "status": "running",
  "createdAt": "2026-11-30T08:00:00Z",
  "updatedAt": "2026-11-30T08:00:12Z",
  "progress": {
    "completed": 3,
    "total": 8
  }
}
```

Các trạng thái thường dùng:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `queued` | Đã tiếp nhận, đang chờ worker |
| `running` | Worker đang xử lý |
| `succeeded` | Công việc hoàn tất thành công |
| `failed` | Công việc thất bại và không còn retry tự động |
| `cancel_requested` | Đã yêu cầu hủy, chưa chắc dừng ngay |
| `cancelled` | Đã dừng an toàn theo policy |
| `expired` | Quá thời hạn xử lý hoặc operation không còn hợp lệ |

Status transition cần được kiểm soát để không ghi đè `succeeded` thành `failed` do một retry cũ tới muộn. Dùng conditional update/version hoặc state machine phù hợp.

### 4.3. Callback và webhook

Thay vì polling liên tục, hệ thống có thể gửi callback khi operation hoàn tất. Callback cần:

- Xác thực người gửi và chữ ký/timestamp nếu phù hợp.
- Retry có giới hạn khi receiver tạm thời lỗi.
- Event ID để deduplicate callback trùng.
- Timeout ngắn và không chờ receiver xử lý toàn bộ công việc.
- Quy tắc retry/backoff và DLQ cho callback delivery.
- Không gửi dữ liệu nhạy cảm vượt phạm vi hợp đồng.

Callback cũng là một lần giao thông điệp bất đồng bộ; receiver phải chấp nhận duplicate và thứ tự có thể thay đổi nếu contract không bảo đảm.

### 4.4. Polling có backoff

Nếu client polling status, dùng `Retry-After`, exponential backoff và jitter. Tránh polling mỗi 100 ms cho hàng nghìn operation vì tạo tải lên API/status database lớn hơn tải công việc thực tế. Có thể cung cấp webhook, server-sent events hoặc WebSocket khi cần cập nhật gần thời gian thực, nhưng các kênh đó vẫn cần reconnect và cơ chế resume.

## 5. Queue, event bus và pub/sub

### 5.1. Queue

Queue thường phân phối message tới một consumer trong nhóm xử lý. Mục tiêu chính là buffer công việc và điều tiết tốc độ xử lý.

Đặc điểm:

- Producer không cần biết worker cụ thể.
- Message được giữ tới khi được xử lý/ack hoặc hết retention.
- Có thể cấu hình visibility timeout/lease, retry và DLQ.
- Consumer scale theo queue depth/age hoặc policy.
- Một message có thể được giao lại nếu ack không hoàn tất đúng hạn.

Queue phù hợp cho task processing, email, export, resize ảnh, import dữ liệu và workload cần backpressure.

### 5.2. Event bus

Event bus định tuyến event tới một hoặc nhiều subscriber theo rule/filter. Một event như `OrderCreated` có thể kích hoạt inventory analytics, email, fraud detection và data warehouse consumer độc lập.

Đặc điểm:

- Producer phát event mô tả sự kiện đã xảy ra.
- Subscriber nhận bản phân phối theo rule.
- Các consumer có thể có retry/retention riêng tùy nền tảng.
- Một event có thể fan-out tới nhiều hệ thống.
- Cần schema governance và quản lý consumer version.

Event bus phù hợp tích hợp nhiều bounded context hoặc phản ứng theo domain event. Không nên dùng event bus như một RPC sync trá hình; producer không nên giả định mọi consumer đã hoàn tất khi publish thành công.

### 5.3. So sánh queue và event bus

| Đặc điểm | Queue | Event bus |
| --- | --- | --- |
| Mục tiêu | Phân phối công việc | Phát tán sự kiện tới subscriber |
| Consumer | Thường một consumer trong nhóm xử lý mỗi message | Có thể nhiều subscriber độc lập |
| Backlog | Thể hiện lượng task đang chờ | Tùy bus/subscription và retention |
| Retry | Thường gắn với message/consumer group | Thường có policy theo target/subscription |
| Ví dụ | `GenerateInvoiceJob` | `InvoiceGenerated` |
| Câu hỏi chính | Ai sẽ thực hiện task này? | Thành phần nào cần biết sự kiện này đã xảy ra? |

Tên gọi và semantics khác nhau giữa dịch vụ cloud. Một số hệ thống có thể kết hợp topic, subscription, queue và bus; cần đọc rõ delivery guarantee và retry model.

### 5.4. Event không đồng nghĩa command

- **Command:** yêu cầu một thành phần thực hiện hành động, ví dụ `GenerateInvoice`.
- **Event:** thông báo điều gì đã xảy ra, ví dụ `InvoiceGenerated`.

Command thường có một owner chịu trách nhiệm thực thi; event có thể có nhiều subscriber. Đặt tên và contract rõ giúp consumer hiểu semantics và tránh thực hiện side effect ngoài ý định.

## 6. Delivery semantics, retry và idempotency

### 6.1. At-most-once, at-least-once và effectively-once

Các hệ thống messaging thường cung cấp một trong các kiểu giao nhận:

- **At-most-once:** message có thể mất nhưng không được giao lại; phù hợp khi mất một event chấp nhận được.
- **At-least-once:** message được retry cho tới khi ack/đạt policy; có thể giao trùng.
- **Exactly-once:** semantics được giới hạn trong một phạm vi cụ thể của broker/transaction; không tự động bảo đảm side effect ở database/API bên ngoài chỉ xảy ra một lần.

Trong nhiều kiến trúc serverless, nên thiết kế consumer theo at-least-once và idempotency. “Exactly once” toàn bộ workflow qua nhiều hệ thống là cam kết rất khó; thường đạt hiệu quả bằng deduplication, transactional outbox/inbox và idempotent operation.

### 6.2. Vì sao message có thể được xử lý trùng?

Ví dụ worker:

1. Nhận message `m-123`.
2. Ghi payment record thành công.
3. Process bị timeout trước khi ack message.
4. Broker hết visibility timeout và giao lại message.
5. Worker khác nhận lại `m-123` và có nguy cơ charge lần hai.

Vì thế, consumer cần kiểm tra event/message ID hoặc idempotency key và ghi nhận kết quả xử lý bền vững.

### 6.3. Idempotency key

Một operation idempotent có thể được thực hiện nhiều lần nhưng tạo cùng kết quả nghiệp vụ như một lần. Có thể dùng:

- Message ID do broker cấp nếu ổn định qua retry.
- Event ID do producer tạo.
- Business operation ID.
- Idempotency key được caller gửi.

Ví dụ pseudocode:

```python
def handle_payment(event):
    key = event["paymentOperationId"]

    existing = db.get_processed_operation(key)
    if existing:
        return existing.result

    with db.transaction():
        # Unique constraint trên operation_id ngăn hai worker commit trùng.
        result = payment_service.capture(
            amount=event["amount"],
            provider_key=key,
        )
        db.insert_processed_operation(key, result)
        return result
```

Đây là pseudocode. Trong thực tế, external payment provider không nằm trong transaction database; cần dùng provider idempotency key, state machine, outbox/inbox hoặc reconciliation để xử lý trường hợp provider thành công nhưng database commit thất bại.

### 6.4. Retry có backoff và jitter

Retry hữu ích với lỗi tạm thời như rate limit, network timeout hoặc dependency unavailable. Một policy thường gồm:

- Exponential backoff.
- Jitter để tránh nhiều worker retry cùng lúc.
- Maximum attempts hoặc maximum age.
- Phân loại retryable và non-retryable error.
- Deadline tổng của operation.
- DLQ hoặc failure destination sau khi hết retry.

Không retry lỗi validation, permission hoặc schema incompatibility mãi mãi. Không đặt retry ở mọi tầng mà không có budget; caller retry 3 lần, gateway retry 3 lần và worker retry 5 lần có thể tạo 45 attempt cho một operation.

### 6.5. Visibility timeout và processing timeout

Với queue có visibility timeout, message tạm thời không được giao cho consumer khác trong lúc xử lý. Nếu worker chạy lâu hơn visibility timeout, message có thể được giao lại trong khi worker đầu vẫn đang làm. Cấu hình timeout/lease cần dựa trên processing duration, heartbeat/extension và shutdown behavior.

Nếu worker bị terminate, message chưa ack có thể xuất hiện lại. Điều đó là bình thường trong at-least-once delivery; idempotency và checkpoint giúp xử lý an toàn.

## 7. Ordering, partitioning và concurrency

### 7.1. Không giả định event tới đúng thứ tự

Event bus/queue phân tán có thể giao message trễ, trùng hoặc ngoài thứ tự tùy dịch vụ. Nếu thứ tự nghiệp vụ quan trọng:

- Dùng partition/message group key theo entity cần giữ thứ tự.
- Gắn aggregate version hoặc sequence number.
- Consumer kiểm tra version trước khi apply event.
- Xử lý event đến muộn bằng ignore, buffer hoặc reconciliation theo domain rule.
- Không dựa vào timestamp client làm thứ tự tuyệt đối.

### 7.2. Concurrency limit

Serverless có thể scale nhanh theo queue backlog hoặc request rate. Nếu concurrency vượt capacity database/API downstream, latency và error tăng. Cần đặt:

- Reserved/provisioned concurrency hoặc giới hạn instance theo nền tảng.
- Maximum concurrency của event source mapping/subscription.
- Queue consumer batch size.
- Connection pool và rate limit downstream.
- Per-tenant quota nếu cần fairness.

Concurrency limit là cơ chế bảo vệ dependency, không chỉ là tối ưu chi phí. Đặt quá thấp làm backlog tăng; đặt quá cao gây overload.

### 7.3. Batch processing

Worker có thể nhận một batch message mỗi invocation để giảm overhead. Cần xác định:

- Batch size tối đa và batch window.
- Partial batch failure có thể báo message nào thất bại không.
- Retry toàn batch hay chỉ message lỗi.
- Message nào đã xử lý thành công trước khi function timeout?
- Có idempotency ở từng message không?

Nếu một message lỗi khiến cả batch được retry, các message đã xử lý thành công có thể chạy lại. Dùng partial batch response khi nền tảng hỗ trợ và consumer idempotent.

### 7.4. Backpressure

Queue hấp thụ burst nhưng không làm biến mất tải. Nếu tốc độ producer lâu dài cao hơn consumer throughput, backlog sẽ tăng.

Theo dõi:

- Queue depth và age của message cũ nhất.
- Publish rate và consume/complete rate.
- Retry/redelivery/DLQ rate.
- Worker concurrency và duration.
- Dependency throttling/latency.

Giải pháp gồm giới hạn producer, rate limit, tăng consumer capacity trong giới hạn dependency, giảm batch, ưu tiên queue, hoặc từ chối sớm công việc không còn giá trị. Đừng chỉ scale worker vô hạn khi bottleneck là database.

## 8. Workflow orchestration cho xử lý nhiều bước

### 8.1. Khi nào cần orchestrator?

Nếu công việc gồm nhiều bước, mỗi bước có retry/timeout và cần lưu trạng thái, có thể dùng workflow engine thay vì một function dài hoặc nhiều queue rời rạc.

Ví dụ tạo đơn hàng:

1. Validate order.
2. Reserve inventory.
3. Authorize payment.
4. Create shipment.
5. Confirm order.

Nếu bước 4 thất bại sau khi bước 3 thành công, workflow có thể chạy compensation như release inventory hoặc void authorization theo business rule.

### 8.2. Orchestration và choreography

| Mô hình | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Orchestration | Một workflow coordinator quản lý thứ tự, trạng thái và retry | Quy trình nhiều bước, cần theo dõi end-to-end và compensation |
| Choreography | Các service phản ứng với event của nhau, không có coordinator trung tâm | Domain event đơn giản, consumer độc lập, coupling thấp |

Choreography có thể tạo chuỗi event khó theo dõi nếu không có correlation/causation ID. Orchestration giúp thấy trạng thái tổng nhưng coordinator có thể trở thành thành phần cần quản lý availability và versioning.

### 8.3. Timeout và compensation

Timeout của một step không chứng minh side effect chưa xảy ra. Trước khi chạy compensation, kiểm tra trạng thái thực tế của bước trước và dùng idempotency key. Compensation là hành động nghiệp vụ bù trừ, không phải rollback database tự động.

### 8.4. Durable workflow

Workflow dài nên lưu state bền vững ngoài execution memory của function. Không giữ một invocation mở nhiều giờ chỉ để chờ callback. Dùng task token/callback pattern, timer hoặc persisted workflow state theo khả năng của orchestrator.

## 9. Kết hợp sync và async

### 9.1. Mẫu tiếp nhận nhanh, xử lý phía sau

Một thiết kế thường gặp:

```mermaid
flowchart LR
    C[Client] --> A[Sync API]
    A --> V[Validate + authorize]
    V --> O[(Operation store)]
    V --> Q[Queue / Event bus]
    Q --> W[Async worker]
    W --> D[(Business data)]
    W --> O
    C --> S[Status API]
    S --> O
```

API xác thực và ghi operation state, sau đó enqueue công việc. Worker cập nhật trạng thái `running`, `succeeded` hoặc `failed`. Client dùng operation ID để polling hoặc nhận callback.

### 9.2. Tránh dual-write giữa database và queue

Nếu API ghi operation vào database rồi publish message, có thể xảy ra:

- Database commit thành công nhưng publish thất bại: operation bị kẹt không có worker.
- Publish thành công nhưng database commit thất bại: worker nhận message không tìm thấy operation.

Transactional outbox là một giải pháp phổ biến: ghi business state và outbox record trong cùng transaction; một publisher riêng đọc outbox và phát message, đánh dấu đã gửi. Consumer có inbox/deduplication để xử lý event lặp.

Không giả định database transaction có thể bao trùm queue/service bên ngoài nếu nền tảng không hỗ trợ distributed transaction.

### 9.3. API sync chỉ chờ tới bước an toàn

Một số bước nên hoàn tất đồng bộ trước khi trả 202:

- Authentication/authorization.
- Input validation và quota check.
- Kiểm tra idempotency key.
- Ghi operation request/outbox bền vững.
- Xác nhận request đã được tiếp nhận.

Các bước nặng như render report, xử lý video hoặc gọi nhiều external service có thể chạy async. Không trả 202 trước khi đã có bằng chứng durable acceptance.

### 9.4. Khi nào cần trả kết quả sync dù có queue?

Có thể dùng async nội bộ nhưng vẫn chờ kết quả trong một budget ngắn nếu operation thường hoàn tất nhanh. Tuy nhiên, khi hết deadline, API phải có semantics rõ: trả operation ID/status hoặc timeout có khả năng operation tiếp tục. Không được để client hiểu nhầm rằng timeout đồng nghĩa công việc đã bị hủy.

## 10. Error handling và Dead-Letter Queue

### 10.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Transient | Network reset, 429, dependency tạm unavailable | Retry có backoff/jitter |
| Permanent/business | Input invalid, account closed, unsupported operation | Đánh dấu failed, không retry tự động |
| Compatibility | Event schema/enum không được hỗ trợ | Quarantine/DLQ, sửa consumer hoặc schema |
| Poison message | Payload luôn làm worker crash | Giới hạn retry, DLQ và điều tra |
| Infrastructure | Runtime outage, permission/service outage | Retry theo policy và alert |
| Unknown | Không phân loại được | Giới hạn retry, log/trace và chuyển DLQ để tránh retry storm |

### 10.2. DLQ dùng để làm gì?

Dead-Letter Queue lưu message không xử lý thành công sau policy retry. DLQ giúp:

- Cách ly poison message khỏi luồng chính.
- Giữ payload/metadata để điều tra theo retention policy.
- Theo dõi số lượng và tuổi message lỗi.
- Replay sau khi sửa consumer hoặc dữ liệu.
- Đối soát các operation bị ảnh hưởng.

DLQ không phải nơi để bỏ quên lỗi. Cần owner, alert, retention, quy trình phân loại và điều kiện replay. Replay phải kiểm tra idempotency và tương thích schema.

### 10.3. Replay an toàn

Trước khi replay:

1. Xác định nguyên nhân message thất bại đã được xử lý.
2. Kiểm tra consumer version/schema tương thích.
3. Xác minh operation chưa hoàn tất ở hệ thống ngoài.
4. Dùng cùng event ID/idempotency key để deduplicate.
5. Replay theo batch nhỏ và theo dõi kết quả.
6. Ghi audit ai replay, số message và thời điểm.

Không replay toàn bộ DLQ trực tiếp vào production nếu chưa phân loại message và đánh giá side effect.

## 11. Event schema và tương thích phiên bản

### 11.1. Event contract là API bất đồng bộ

Event được producer phát ra và consumer đọc sau đó; producer và consumer có thể được deploy ở thời điểm khác nhau. Vì vậy schema event cần được version hóa và quản lý như public API.

Ví dụ event:

```json
{
  "eventId": "evt_01J...",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T08:00:00Z",
  "aggregate": {
    "type": "Order",
    "id": "ord_123",
    "version": 7
  },
  "data": {
    "currency": "VND",
    "totalMinor": 12500000
  }
}
```

Đây là ví dụ minh họa; không đưa dữ liệu cá nhân hoặc payment secret vào event. Dùng minor unit/decimal representation có quy ước rõ để tránh lỗi floating-point khi biểu diễn tiền.

### 11.2. Thay đổi schema tương thích

Thường an toàn hơn khi:

- Thêm field optional có default rõ ràng.
- Consumer bỏ qua field không biết nếu contract cho phép.
- Giữ semantics của field hiện có.
- Thêm event type mới thay vì đổi nghĩa event cũ.
- Duy trì consumer đọc được event cũ trong retention/replay window.

Rủi ro cao khi:

- Đổi tên/xóa field đang dùng.
- Đổi kiểu dữ liệu hoặc đơn vị.
- Thêm enum value mà consumer cũ xử lý exhaustive.
- Đổi semantics hoặc thứ tự event.
- Đưa field bắt buộc mới vào event producer trong khi consumer cũ chưa hỗ trợ.

### 11.3. Expand-migrate-contract cho event

Một rollout tương thích có thể:

1. Deploy consumer có thể đọc schema cũ và mới.
2. Kiểm thử consumer với message cũ, mới và message không đúng thứ tự.
3. Deploy producer bắt đầu phát schema mới hoặc cả hai field trong giai đoạn chuyển tiếp.
4. Theo dõi tỷ lệ consumer version, parse failure và DLQ.
5. Chờ hết retention/replay window của event cũ.
6. Chỉ loại bỏ field/format cũ ở release sau khi mọi consumer đã chuyển đổi.

Đừng xóa field cũ ngay khi producer mới được deploy; queue có thể còn message cũ và DLQ có thể được replay nhiều ngày sau.

### 11.4. Deploy producer và consumer theo thứ tự

Trong nhiều thay đổi schema additive, deploy consumer đọc được cả hai format trước, sau đó mới deploy producer phát format mới. Nếu producer phát message mới trước khi consumer hỗ trợ, message có thể vào DLQ. Với event fan-out, kiểm tra mọi subscriber, không chỉ consumer chính.

### 11.5. Rollback consumer

Nếu consumer v2 lỗi sau khi đã nhận event schema mới, rollback về v1 chỉ an toàn nếu v1 đọc được các message đã phát. Nếu không, giữ queue và deploy hotfix/adapter hoặc forward-fix. Không xóa message để “làm sạch backlog” nếu chưa có quyết định nghiệp vụ.

## 12. Bảo mật và quyền truy cập

### 12.1. Xác thực producer và consumer

- Producer chỉ được publish vào queue/topic/event bus được phép.
- Consumer chỉ được consume đúng subscription/queue cần thiết.
- Dùng IAM/workload identity hoặc service identity ngắn hạn khi có thể.
- Mã hóa in-transit và at-rest theo policy.
- Hạn chế quyền replay/purge queue và đọc DLQ.
- Tách quyền vận hành và quyền xem payload nhạy cảm.

### 12.2. Validate event như input không đáng tin

Event có thể đến từ service cũ, retry, partner hoặc nguồn bị xâm nhập. Consumer cần:

- Validate schema và kích thước payload.
- Xác minh tenant/owner và quyền thao tác.
- Không tin dữ liệu producer chỉ vì message nằm trong queue nội bộ.
- Chống injection và kiểm tra URL/resource nếu worker fetch nội dung.
- Không log token, PII hoặc payload đầy đủ nếu không cần.

### 12.3. Poison message và resource exhaustion

Giới hạn payload size, processing time, memory và concurrency. Một message chứa file rất lớn hoặc cấu trúc lồng sâu có thể làm function tốn tài nguyên hoặc crash liên tục. Đặt quota, validation và quarantine path.

## 13. Observability cho sync và async

### 13.1. Metrics của đường sync

- Request rate, success/error rate và timeout rate.
- p50/p95/p99 end-to-end latency.
- Cold start/init duration và function duration.
- Throttle/concurrency saturation.
- Dependency call count, latency và retry.
- Client disconnect và response status.

### 13.2. Metrics của đường async

- Message publish/accept rate.
- Queue depth và age of oldest message.
- Consumer invocation rate và processing duration.
- Success/failure/retry/redelivery count.
- DLQ depth/age.
- Operation completion latency từ accepted tới terminal state.
- Concurrency/throttle và dependency saturation.
- Duplicate/deduplication count.

Queue depth thấp không nhất thiết có nghĩa hệ thống khỏe nếu message bị reject trước khi enqueue hoặc consumer lỗi trước khi ack. Kết hợp publish rate, accepted count và operation status.

### 13.3. Correlation và distributed tracing

Mỗi operation nên có:

- `operationId`: định danh công việc nghiệp vụ.
- `eventId`/`messageId`: định danh một event/message.
- `correlationId`: nối các bước của một workflow.
- `causationId`: event/request gây ra event hiện tại.
- `traceId`/`spanId`: nối distributed trace.
- `service.version`/release ID: xác định phiên bản producer và consumer.

Truyền trace context qua message headers/attributes theo chuẩn như W3C Trace Context nếu SDK/broker hỗ trợ. Khi một event được fan-out, các nhánh có thể có trace/span relationship riêng nhưng vẫn giữ correlation/causation. Không dùng ID có cardinality cao làm metric label; giữ chúng trong log/trace.

### 13.4. Theo dõi end-to-end latency

Với async, đo ít nhất hai loại thời gian:

- **Queue wait:** từ lúc message được publish/accepted tới lúc consumer bắt đầu.
- **Processing duration:** từ lúc consumer bắt đầu tới khi hoàn tất.
- **Operation latency:** từ lúc API chấp nhận tới terminal state.

Nếu chỉ đo function duration, backlog có thể tăng hàng giờ mà dashboard vẫn cho thấy worker xử lý nhanh. Alert nên dựa vào age của message và SLO hoàn tất operation.

## 14. Triển khai phiên bản mới cho function và event consumer

### 14.1. Sync API deployment

Với API đồng bộ, có thể dùng weighted alias/routing, canary hoặc blue-green nếu nền tảng hỗ trợ. Theo dõi error rate, latency, throttle, cold start và dependency behavior theo version. Client có thể giữ connection tới version cũ trong một khoảng ngắn; schema/API contract phải tương thích.

### 14.2. Async consumer deployment

Với queue consumer, trong lúc rollout có thể tồn tại v1 và v2 cùng đọc message. Cần xác định:

- Consumer nào nhận message và event source mapping có chia traffic hay không.
- Message đã nhận bởi v1 có được v1 xử lý đến hết không.
- v2 có đọc được message cũ đang backlog không.
- v1 có đọc được message mới do producer phát ra không.
- Retry/DLQ có thể giao lại message cho version khác không.
- Schema migration và replay window có tương thích không.

Không giả định việc đổi function version sẽ chuyển toàn bộ message đang xử lý một cách nguyên tử. Kiểm tra semantics của event source mapping, concurrency và deployment controller.

### 14.3. Canary cho consumer

Có thể triển khai candidate consumer với một queue/subscription thử nghiệm, traffic mirror hoặc routing có kiểm soát nếu broker hỗ trợ. Không để hai consumer cùng thực hiện side effect cho một message chỉ để “so sánh output”. Nếu dùng shadow processing, candidate cần read-only/sandbox hoặc tách side effect hoàn toàn.

### 14.4. Rollback function

Rollback function code không hoàn tác event đã publish hoặc side effect đã thực hiện. Trước khi quay về version cũ:

- Xác minh event schema tương thích.
- Dừng/giảm concurrency nếu cần để tránh backlog tăng.
- Giữ operation state và idempotency records.
- Kiểm tra message đang in-flight và retry/DLQ.
- Đối soát payment, email, webhook hoặc dữ liệu đã ghi.
- Xác minh function version/alias và event source mapping sau rollback.

Nếu version cũ không đọc được message mới, roll-forward consumer hoặc dùng adapter là lựa chọn an toàn hơn.

### 14.5. Feature flag và event version

Feature flag có thể điều khiển nhánh logic, nhưng event schema đã phát ra tồn tại lâu hơn flag. Tắt flag không thể thu hồi message cũ. Quản lý event schema, producer version và consumer compatibility độc lập với flag state.

### 14.6. Áp dụng Recreate, Rolling Update, Blue-Green và Canary

Các tên chiến lược mô tả cách chuyển phiên bản và traffic. Serverless platform thường quản lý execution environment thay cho người vận hành, nên cách hiện thực có thể là function version/alias, revision, traffic split hoặc event source mapping; không nhất thiết có Pod/instance để thao tác trực tiếp.

| Chiến lược | Với HTTP/function đồng bộ | Với queue/event consumer bất đồng bộ | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| **Recreate** | Thay implementation hiện tại bằng revision mới; nếu nền tảng không giữ revision cũ sẵn sàng, có thể có khoảng gián đoạn hoặc cold start tăng | Dừng consumer cũ rồi bật consumer mới; cần xử lý invocation/message đang chạy và backlog | Availability trong lúc thay, in-flight request, message chưa ack và khả năng quay lại artifact cũ |
| **Rolling Update** | Chuyển dần execution capacity/traffic sang revision mới; hai version có thể cùng phục vụ | Thay worker theo batch/concurrency; v1 và v2 có thể cùng đọc queue | Tương thích API/event schema, idempotency và quan sát error/latency theo version |
| **Blue-Green** | Chuẩn bị revision Green, test rồi chuyển alias/route từ Blue sang Green; giữ Blue cho rollback | Chuẩn bị consumer Green riêng hoặc mapping mới, kiểm tra trước khi chuyển nguồn message; tránh hai bên cùng side effect | Cutover, in-flight invocation, queue ownership, schema và side effect đã phát sinh |
| **Canary** | Chia một tỷ lệ request nhỏ cho candidate bằng weighted alias/traffic routing nếu nền tảng hỗ trợ | Chỉ chuyển một phần message/cohort khi broker/mapping hỗ trợ; nếu không, dùng queue/subscription riêng với routing có kiểm soát | Traffic share thực tế, sample floor, observation window, duplicate side effect và DLQ |

Không phải mọi queue trigger đều hỗ trợ chia traffic theo phần trăm giữa hai function version. Với consumer async, cách an toàn có thể là một subscription/queue thử nghiệm hoặc routing theo message attribute; cần xác minh semantics của broker. Không chạy Blue và Green cùng consume một queue nếu điều đó làm một message bị xử lý hai lần hoặc phá ownership.

### 14.7. Quality gate cho hai đường xử lý

Trước khi tăng traffic hoặc concurrency cho candidate, dùng guardrail phù hợp với từng loại invocation:

| Gate | Sync API | Async consumer |
| --- | --- | --- |
| Correctness | Status/response contract và business invariant | Event schema, operation state và side effect đúng |
| Reliability | 5xx, timeout, throttle và dependency error | Retry/redelivery, processing failure và DLQ rate |
| Latency | p95/p99 end-to-end response | Queue age và operation completion latency |
| Capacity | Concurrency, cold start, downstream pool | Backlog, consumer concurrency và dependency saturation |
| Compatibility | Client/API version | Producer/consumer version và event replay window |

Chỉ promote khi đủ request/message sample và telemetry mới. Nếu candidate sync trả response nhanh nhưng async backlog tăng, release chưa đạt; nếu consumer xử lý nhanh nhưng business invariant sai hoặc duplicate payment tăng, phải dừng theo safety policy. Khi rollback, xác minh cả version đang nhận invocation lẫn event/message đã được phát trước đó.

## 15. Chi phí và hiệu năng

### 15.1. Sync

Sync có thể đơn giản và tiết kiệm thành phần trung gian, nhưng invocation duration dài giữ concurrency và có thể làm caller retry khi timeout. Một dependency chậm có thể kéo dài toàn bộ request và gây cascading latency.

### 15.2. Async

Async thêm chi phí queue/event bus, storage trạng thái, callback/status endpoint và observability. Đổi lại, worker có thể scale theo backlog, retry độc lập và không giữ client connection. Nếu queue backlog lớn, chi phí lưu trữ/retention và invocation retry có thể tăng.

### 15.3. Cold start và provisioned concurrency

Đường sync tương tác nhạy với cold start vì người dùng chờ response. Provisioned/warm concurrency có thể giảm latency khởi động nhưng tăng chi phí nền. Async worker thường có thể chấp nhận latency khởi động cao hơn, nhưng workload realtime hoặc queue age SLO thấp vẫn cần warm capacity.

### 15.4. Batch và concurrency tối ưu

Batch lớn có thể giảm invocation overhead nhưng tăng thời gian một invocation, memory và phạm vi retry. Concurrency cao tăng throughput nhưng có thể làm downstream quá tải. Chọn batch/concurrency dựa trên benchmark, dependency capacity, message age SLO và retry behavior.

## 16. Tình huống thực tế

### Tình huống A — API tạo báo cáo timeout

API gọi function tạo báo cáo PDF mất 90 giây. Gateway timeout sau 29 giây; client nhận lỗi nhưng function vẫn có thể tiếp tục và tạo file.

**Cách xử lý:** chuyển sang async. API xác thực, tạo operation ID, ghi request bền vững và trả 202. Worker tạo báo cáo, lưu kết quả và cập nhật trạng thái. Client polling hoặc nhận callback.

### Tình huống B — Queue message được giao hai lần

Worker capture payment thành công nhưng timeout trước khi ack. Message được giao lại và worker mới capture lần nữa.

**Cách xử lý:** dùng idempotency key ở payment provider, processed-operation store có unique constraint và reconciliation. Không dựa vào việc tăng visibility timeout như biện pháp duy nhất.

### Tình huống C — Consumer v1 không hiểu event mới

Producer v2 thêm enum `PARTIALLY_FULFILLED`. Consumer v1 dùng switch exhaustive và đưa message vào DLQ.

**Cách xử lý:** deploy consumer tương thích trước producer, định nghĩa fallback cho enum chưa biết hoặc version event riêng; kiểm thử backlog/replay và theo dõi DLQ.

### Tình huống D — Queue backlog tăng liên tục

Producer publish 2.000 message/phút, consumer xử lý 1.200 message/phút. Queue age tăng dù function không có lỗi.

**Cách xử lý:** đánh giá throughput, batch, concurrency và dependency capacity. Tăng worker có giới hạn, tối ưu processing hoặc rate limit producer; theo dõi oldest message age và downstream saturation.

### Tình huống E — API trả 202 nhưng message bị mất

API ghi operation vào database, trả 202 rồi mới publish queue. Process crash giữa hai bước khiến operation không bao giờ được worker xử lý.

**Cách xử lý:** dùng transactional outbox hoặc cơ chế durable acceptance tương đương. Publisher retry outbox record; worker idempotent và cập nhật trạng thái operation.

### Tình huống F — Rollback consumer làm backlog lỗi

Consumer v2 đã nhận message schema v2. Sau rollback về v1, queue redeliver các message v2 và v1 không parse được.

**Cách xử lý:** giữ queue, không purge; triển khai adapter/hotfix đọc cả schema hoặc roll-forward consumer. Đối soát message trong DLQ và replay sau khi đã xác minh.

## 17. Runbook xử lý sync và async

| Bước | Đường sync | Đường async |
| --- | --- | --- |
| 1. Xác định | Request ID, route, status, caller deadline | Operation ID, event/message ID, queue/subscription |
| 2. Phạm vi | Request rate, latency, error và dependency | Publish rate, queue age/depth, consumer throughput, DLQ |
| 3. Tìm nguyên nhân | Trace từ gateway qua function/dependency | Trace/event correlation qua producer, broker, consumer |
| 4. Containment | Rate limit, circuit breaker, pause rollout hoặc fallback | Giới hạn producer/concurrency, pause consumer/replay, quarantine poison message |
| 5. Recovery | Retry có idempotency hoặc trả lỗi rõ | Retry/backoff, DLQ, replay có kiểm soát hoặc roll-forward consumer |
| 6. Verify | Response latency/error và business result | Operation terminal state, backlog age, duplicate và side effect |
| 7. Close | Ghi request/trace và release version | Ghi event schema, consumer version, message IDs và reconciliation |

### 17.1. Khi sync timeout

1. Xác định server đã nhận request và commit side effect chưa.
2. Tìm request/trace ID và operation state.
3. Không retry thao tác ghi nếu chưa có idempotency key hoặc cách tra trạng thái.
4. Giảm timeout dependency/circuit breaker nếu downstream đang lỗi.
5. Nếu công việc dài, chuyển sang async với durable acceptance.

### 17.2. Khi async backlog/DLQ tăng

1. Kiểm tra publish/accepted rate và consumer completion rate.
2. Xem oldest message age và concurrency/throttle.
3. Phân loại transient, permanent, compatibility và poison message.
4. Giới hạn producer hoặc điều chỉnh worker trong capacity dependency.
5. Giữ DLQ, xác minh idempotency và schema trước replay.
6. Kiểm tra version rollout và consumer compatibility.

## 18. Checklist thiết kế

### Sync path

- [ ] Công việc có thể hoàn tất trong end-to-end timeout budget.
- [ ] Timeout của client, gateway, function và dependency nhất quán.
- [ ] Có request/correlation ID và trace.
- [ ] Thao tác ghi có idempotency hoặc cơ chế tra trạng thái sau timeout.
- [ ] Dependency có timeout, retry budget và circuit breaker phù hợp.
- [ ] Response phân biệt accepted, completed và failed.

### Async path

- [ ] Durable acceptance trước khi trả 202.
- [ ] Có operation ID/status resource hoặc callback contract.
- [ ] Consumer idempotent và chịu được duplicate/out-of-order delivery.
- [ ] Retry có backoff/jitter, maximum attempts/age và phân loại lỗi.
- [ ] Có DLQ, owner, alert, retention và replay procedure.
- [ ] Concurrency/batch được giới hạn theo capacity dependency.
- [ ] Theo dõi queue age, completion latency và operation state.
- [ ] Event schema version hóa và tương thích producer/consumer.

### Deployment và vận hành

- [ ] Test producer và consumer theo contract trước rollout.
- [ ] Deploy consumer hỗ trợ schema mới trước producer khi cần.
- [ ] Canary/shadow không tạo side effect trùng.
- [ ] Rollback kiểm tra message đã phát, in-flight, DLQ và schema compatibility.
- [ ] Logs/traces/metrics có release version và correlation IDs.
- [ ] Có reconciliation cho payment, notification và side effect ngoài hệ thống.

## 19. Bài tập thực hành

### Bài tập 1 — Chọn sync hay async

Một API nhận yêu cầu xuất báo cáo có thể mất từ 5 giây tới 4 phút. Client hiện timeout sau 20 giây. Hãy đề xuất API contract và luồng xử lý phù hợp.

**Gợi ý:** sync chỉ nên xác thực, tạo operation và durable enqueue; trả 202 + operation ID/status URL. Worker xử lý async, cập nhật trạng thái, client polling có backoff hoặc nhận callback.

### Bài tập 2 — Timeout nhưng payment có thể đã thành công

Client gọi API capture payment, chờ 5 giây rồi timeout. Không biết provider đã capture hay chưa. Client muốn retry.

**Gợi ý:** dùng idempotency key ổn định, truy vấn trạng thái operation/provider trước retry và lưu transaction state. Không tạo key mới cho mỗi lần retry cùng một nghiệp vụ.

### Bài tập 3 — Tính backlog

Producer phát 1.500 message/phút; consumer xử lý 1.000 message/phút trong 30 phút. Ước tính backlog tăng thêm nếu không có message nào được loại bỏ. Nêu hai cách xử lý và một rủi ro khi chỉ tăng concurrency.

**Gợi ý:** chênh lệch 500 message/phút, backlog tăng khoảng 15.000 message. Có thể tăng worker có giới hạn hoặc giảm/rate-limit producer, tối ưu xử lý. Tăng concurrency không giới hạn có thể làm database/dependency quá tải.

### Bài tập 4 — Event schema khi rollout

Producer v2 thêm field bắt buộc `currency` và enum mới. Consumer v1 vẫn đang chạy và queue có message cũ. Hãy lập thứ tự deploy tương thích.

**Gợi ý:** mở rộng consumer trước để đọc event cũ/mới và xử lý enum chưa biết; phát event mới sau khi consumer đủ khả năng; giữ field/format cũ qua retention/replay window; chỉ contract ở release sau.

### Bài tập 5 — Replay DLQ an toàn

DLQ có 4.000 message do consumer timeout. Một số message có thể đã ghi database trước khi timeout. Hãy đề xuất quy trình replay.

**Gợi ý:** phân loại lỗi, kiểm tra operation/event ID và side effect, xác minh consumer đã sửa, dùng idempotency/deduplication, replay theo batch nhỏ và theo dõi duplicate/DLQ/operation status. Lưu audit và không purge DLQ trước đối soát.

## Ghi nhớ

- Sync phù hợp khi caller cần kết quả ngay và operation nằm trong timeout/latency budget.
- Async tách thời gian producer-consumer, hấp thụ burst và hỗ trợ retry nhưng cần operation state, queue monitoring và DLQ.
- `202 Accepted` chỉ xác nhận đã tiếp nhận bền vững; không có nghĩa công việc đã hoàn tất.
- Timeout không chứng minh side effect chưa xảy ra; thao tác ghi cần idempotency và cơ chế tra trạng thái.
- Queue thường phân phối task; event bus phát event tới nhiều subscriber. Event không phải RPC.
- At-least-once có thể giao trùng; consumer phải idempotent và replay phải có kiểm soát.
- Backpressure cần giới hạn producer/concurrency theo capacity downstream; queue chỉ hấp thụ tải chứ không xóa tải.
- Workflow dài cần state bền vững, timeout từng bước và compensation theo nghiệp vụ.
- Event schema là API bất đồng bộ; consumer/producer cần tương thích trong rollout và replay window.
- Rollback function không thu hồi event hoặc side effect đã phát; cần đối soát và kiểm tra message cũ/mới.
