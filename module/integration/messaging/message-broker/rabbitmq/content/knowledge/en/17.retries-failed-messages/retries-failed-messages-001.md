# Phân loại lỗi tạm thời, lỗi dữ liệu và lỗi nghiệp vụ không thể thử lại

**Chương:** Thử lại và thông điệp lỗi  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing và gửi nhận qua Java/Spring AMQP; liên hệ publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một consumer xử lý `OrderPaid` thất bại. Đoạn xử lý ngắn sau trông có vẻ hợp lý:

```java
try {
    orderService.process(message);
    channel.basicAck(deliveryTag, false);
} catch (Exception ex) {
    channel.basicNack(deliveryTag, false, true);
}
```

Nhưng `catch (Exception)` đã xóa mất thông tin quan trọng nhất: **vì sao xử lý thất bại, và xử lý lại chính message ấy có khả năng thành công hay không?**

- Database tạm mất kết nối 10 giây: **có khả năng** thành công sau khi phụ thuộc hồi phục.
- Payload JSON có trường `quantity="abc"` thay vì số nguyên: nhận lại **cùng bytes** 1.000 lần cũng không sửa dữ liệu.
- Yêu cầu hoàn tiền một giao dịch **không được hoàn tiền theo quy tắc đã xác lập**: thử lại có thể vừa vô ích, vừa gây tải hoặc hành động sai.
- Gọi API thanh toán timeout sau khi gửi: ứng dụng **không biết giao dịch đã thực hiện hay chưa**; retry mù có thể tạo giao dịch kép.
- Event đã được xử lý và RabbitMQ giao lại vì ACK mất: không phải “lỗi”, mà là **duplicate delivery** cần xử lý idempotent.

Một hệ thống nhắn tin đáng tin cậy không có một chính sách `retry=true` cho mọi exception. Nó cần **taxonomy lỗi**, **tiêu chí phân loại**, **ngân sách retry**, **điểm dừng**, **cơ chế lưu bằng chứng** và **quy tắc ACK/transfer ownership**.

> **Nguyên tắc:** Chỉ thử lại khi có lý do cụ thể tin rằng **điều kiện gây lỗi có thể thay đổi**, việc thực hiện lại **an toàn** và thử lại nằm trong **giới hạn đã định**. Nếu dữ liệu không hợp lệ hoặc nghiệp vụ xác nhận từ chối vĩnh viễn, hãy dừng retry và đưa vào đường xử lý lỗi/triage phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại **TRANSIENT**, **PERMANENT_DATA**, **PERMANENT_BUSINESS**, **UNKNOWN_OUTCOME** và **DUPLICATE** bằng bằng chứng, không dựa duy nhất vào tên exception.
2. Xác định lỗi nào cần **retry**, lỗi nào phải **reject no-requeue**, lỗi nào cần **reconciliation/idempotency** thay vì retry mù.
3. Giải thích vì sao một lỗi `HTTP 409`, `404`, `429` hoặc `timeout` có thể cần chính sách khác nhau tùy ngữ cảnh.
4. Phân biệt **listener retry tại chỗ**, **broker requeue**, **retry queue có delay**, **parking DLQ** và **quorum delayed retry**.
5. Áp dụng `basicAck`, `basicReject`, `basicNack` đúng semantics trong RabbitMQ AMQP 0.9.1.
6. Thiết lập **max attempts, backoff, jitter, deadline, retry budget** và dừng khi downstream quá tải.
7. Hiểu tại sao mất ACK hoặc publisher confirm làm kết quả không xác định và tạo nhu cầu **idempotency**.
8. Viết Java AMQP 0.9.1 lab phân loại bốn thông điệp mẫu và xử lý transient qua retry queue, permanent qua DLX→DLQ.
9. Xây Spring AMQP listener với phân biệt fatal exception, retryable exception và cơ chế xử lý khi listener không được gọi vì convert lỗi.
10. Thiết kế metrics, fault-injection tests và runbook vận hành tránh poison-message loop, mất việc hoặc lặp tác động nghiệp vụ.

## 2. Taxonomy: phân loại theo khả năng phục hồi, không theo exception class đơn thuần

Các nhóm tối thiểu:

| Nhóm | Bản chất | Ví dụ | Hành động mặc định có điều kiện |
|---|---|---|---|
| **TRANSIENT** | Điều kiện bên ngoài có khả năng thay đổi trong khoảng thời gian hợp lý | DB timeout, HTTP 503, rate limit 429, lock contention | Retry **có delay + giới hạn**, giữ nguồn bền |
| **PERMANENT_DATA** | Bytes/schema không phù hợp contract; gửi lại nguyên vẹn không tự sửa | JSON sai cấu trúc, thiếu eventId, loại trường sai | Không retry cùng payload; quarantine/DLQ, sửa nguồn |
| **PERMANENT_BUSINESS** | Domain đã từ chối một tác vụ theo quy tắc/trạng thái có tính kết thúc | Refund không đủ điều kiện, event chuyển trạng thái bất hợp lệ | Ghi kết quả từ chối, ACK hoặc parking/audit theo contract |
| **UNKNOWN_OUTCOME** | Side effect có thể đã xảy ra nhưng client không nhận kết quả | Payment timeout sau gửi request, DB commit response mất | **Tra cứu/reconcile + idempotency key** trước hành động khác |
| **DUPLICATE/STALE** | Logical event đã xử lý hoặc version cũ | Redelivery vì ACK mất, relay publish lại sau confirm timeout | Không lặp side effect; ACK sau kiểm chứng đã commit |
| **OPERATIONAL_BLOCKER** | Thiếu cấu hình/quyền/topology hoặc lỗi phụ thuộc kéo dài | Sai credentials, exchange mất, schema registry bị cấu hình sai | Alert, circuit breaker, dừng tự động retry nóng |

**Không phải mọi dữ liệu không thể xử lý là vĩnh viễn.** Nếu payload hợp lệ nhưng dịch vụ tra cứu schema tạm unavailable, lỗi ở **dependency**, không phải bytes. Ngược lại, thông báo `TimeoutException` từ một API gây tác động không idempotent có outcome **UNKNOWN**, không được tự gắn nhãn TRANSIENT rồi gửi lặp.

### 2.1. Mỗi nhóm cần một câu hỏi quyết định

- **TRANSIENT:** Điều kiện nào phải thay đổi để lần sau thành công? Dự kiến khi nào?
- **DATA:** Có thể sửa bằng chờ đợi hay phải sửa nội dung/producer/schema?
- **BUSINESS:** Một thay đổi domain hợp lệ trong tương lai có cho phép thao tác này không? Contract có muốn retry không?
- **UNKNOWN:** Có evidence nào cho biết side effect đã xảy ra? Có idempotency key/lookup API không?
- **DUPLICATE:** Có bằng chứng bền rằng eventId này đã commit thành công ở subscription này không?

### 2.2. Cùng mã HTTP nhưng khác bản chất

| Tín hiệu | Có thể là | Quyết định phụ thuộc |
|---|---|---|
| `HTTP 503` | TRANSIENT | Downstream outage, backoff và deadline |
| `HTTP 429` | TRANSIENT / policy throttle | `Retry-After`, rate limit chung, retry budget |
| `HTTP 400` | DATA | Request sai contract; sửa payload |
| `HTTP 401/403` | OPERATIONAL_BLOCKER hoặc BUSINESS | Token hết hạn có thể refresh; không tự lặp vô hạn nếu quyền không có |
| `HTTP 404` | DATA/BUSINESS/TRANSIENT | Đối tượng sai ID; đã xóa; hoặc eventual consistency khi mới tạo |
| `HTTP 409` | BUSINESS hoặc TRANSIENT | Invalid state cuối cùng; hoặc optimistic concurrency cần refresh state |
| `HTTP 500` | TRANSIENT/UNKNOWN | Endpoint đã commit nhưng response lỗi? |
| Socket timeout | TRANSIENT/UNKNOWN | Timeout trước gửi hay sau khi server nhận? Side effect idempotent không? |
| Duplicate-key | DUPLICATE hoặc lỗi dữ liệu | Cùng eventId đã xử lý; hay hai event tranh cùng business version? |
| SQL deadlock | TRANSIENT | Transaction rollback thật; retry an toàn theo budget |
| SQL integrity violation | DATA/BUSINESS | Dữ liệu sai hoặc trạng thái không đáp ứng constraint |

Một bảng HTTP status mapping có thể là **gợi ý**, nhưng không đủ để thay contract của service và ranh giới transaction.

## 3. Decision tree phân loại lỗi tại consumer

```mermaid
flowchart TD
    START["Nhận delivery kèm eventId"] --> VALID{"Envelope/schema đọc được?"}
    VALID -->|"Không"| DATA["PERMANENT_DATA<br/>quarantine/triage"]
    VALID -->|"Có"| DEDUP{"Event đã commit ở subscription này?"}
    DEDUP -->|"Có"| DUP["DUPLICATE<br/>không lặp effect; ACK"]
    DEDUP -->|"Chưa"| RUN["Thử xử lý nghiệp vụ"]
    RUN --> OUT{"Kết quả?"}
    OUT -->|"Commit thành công"| ACK["ACK sau commit"]
    OUT -->|"Phụ thuộc có thể hồi phục"| TEMP["TRANSIENT"]
    OUT -->|"Payload/semantic không hợp lệ"| DATA
    OUT -->|"Domain từ chối kết thúc"| BUS["PERMANENT_BUSINESS"]
    OUT -->|"Side effect chưa rõ đã xảy ra"| UNK["UNKNOWN_OUTCOME"]
    TEMP --> BUDGET{"Còn retry budget,<br/>deadline và an toàn?"}
    BUDGET -->|"Có"| DELAY["Lên lịch retry có backoff<br/>và durable handoff"]
    BUDGET -->|"Không"| PARK["Parking DLQ / alert"]
    BUS --> POLICY{"Contract yêu cầu audit/parking?"}
    POLICY -->|"Có"| PARK
    POLICY -->|"Không"| ACKB["Ghi terminal outcome rồi ACK"]
    UNK --> RECON["Reconcile trạng thái đích<br/>với idempotency key"]
```

**Lưu ý:** Sơ đồ mô tả **quyết định nghiệp vụ**. Broker không tự hiểu `InvalidSchemaException` hay `InsufficientFundsException` thuộc nhóm nào. RabbitMQ chỉ nhận các hành động protocol như ACK/NACK/reject và thực thi queue policy/DLX đã cấu hình.

### 3.1. Mỗi đường đi đều cần một terminal state

Không thể để message luân chuyển vô hạn với trạng thái “đợi xem sao”.

```text
RECEIVED
  -> VALIDATING
  -> PROCESSING
     -> APPLIED_AND_COMMITTED -> ACK
     -> TRANSIENT -> WAITING_RETRY -> PROCESSING
     -> DATA_ERROR -> QUARANTINED
     -> BUSINESS_REJECTED -> RECORDED_TERMINAL -> ACK / PARKING
     -> UNKNOWN -> RECONCILING -> APPLIED / RETRY / MANUAL_REVIEW
```

Nếu tới `MAX_ATTEMPTS` mà vẫn TRANSIENT, bản chất lỗi có thể còn tạm thời; tuy nhiên **quyết định vận hành phải là STOP_AUTO_RETRY và alert/parking**, không đổi nhãn thành “schema error”.

## 4. Lỗi tạm thời: chỉ retry khi có điều kiện thay đổi được

### 4.1. Ví dụ thường gặp

- Database connection pool đầy trong một đợt tải, có khả năng phục hồi.
- Database deadlock/serialization failure và transaction đã rollback.
- HTTP downstream trả `503 Service Unavailable` trong rolling restart.
- `429 Too Many Requests` kèm thời gian nên chờ.
- DNS/network lỗi ngắn khi backend cluster chuyển leader.
- Distributed lock hoặc token bucket không cấp ngay, có deadline hợp lý.
- RabbitMQ connection tạm đứt khi publisher đang chuyển message; cần xử lý **confirm UNKNOWN**.

### 4.2. Retry chỉ có ích khi nguyên nhân có khả năng hồi phục

Một câu hỏi kiểm tra tốt:

> “Nếu gửi lại nguyên message này 10 giây nữa, **bên ngoài** có điều gì khác để kết quả thay đổi không?”

Nếu có (ví dụ DB lên lại), retry hợp lý. Nếu không (ví dụ `quantity="abc"`), retry vô ích. Nếu chưa biết side effect xảy ra chưa (payment timeout), **không chọn retry trước khi kiểm tra idempotency**.

### 4.3. Retry tại chỗ hay sau delay?

| Phương án | Khi phù hợp | Giới hạn |
|---|---|---|
| In-process retry ngắn | Lỗi rất ngắn, transaction có thể làm lại | Giữ callback/thread, có thể giữ delivery Unacked |
| Broker `requeue=true` | Muốn trả delivery ngay; có cơ chế chống loop khác | Có thể redeliver tức thì, retry storm |
| Retry queue + TTL + DLX | Cần delay xuyên process restart | Default DLX transfer có at-most-once caveat; TTL không là đồng hồ chuẩn xác |
| Quorum delayed retry 4.3+ | Quorum queue và version/cấu hình hỗ trợ | Cơ chế linear backoff, không thay retry budget của app |
| Outbox/inbox scheduler | Cần durable workflow, jitter, deadline và audit tùy chỉnh | Thêm DB/state/worker |
| Circuit breaker | Downstream unavailable diện rộng | Không tự giữ message; phải phối hợp backpressure/durable source |

### 4.4. Đừng biến lỗi toàn hệ thống thành hàng triệu retry độc lập

Khi payment API outage 5 phút, 100 pods đồng thời retry mỗi 100 ms sẽ làm endpoint vừa hồi phục đã quá tải tiếp. Dùng:

- Backoff và **jitter**.
- Retry budget theo service và tenant.
- Circuit breaker, bulkhead và concurrency cap.
- Tôn trọng `Retry-After` khi contract yêu cầu.
- Fail-fast hoặc giữ trong nguồn bền khi downstream chưa sẵn sàng.
- Observability/alert thay vì log một stack trace cho mỗi lần retry.

## 5. Lỗi dữ liệu: cùng payload sẽ vẫn sai sau khi retry

### 5.1. Nhóm dữ liệu không hợp lệ

| Tình huống | Phân loại | Cách xử lý |
|---|---|---|
| JSON bị thiếu dấu ngoặc | PERMANENT_DATA | Quarantine và sửa producer/serializer |
| `quantity="abc"` khi schema cần số | PERMANENT_DATA | Không retry bytes cũ |
| `eventId` rỗng nhưng contract bắt buộc | PERMANENT_DATA | Reject/quarantine; khó idempotent |
| Enum `eventType` không hỗ trợ theo version hiện tại | Thường DATA/COMPATIBILITY | Đánh giá schema rollout, không hot retry |
| Payload không qua checksum/signature | DATA/SECURITY | Cách ly, bảo mật và audit |
| Thông điệp vượt max size đã công bố | PERMANENT_DATA | Reject, không phân tích unbounded |
| Schema registry tạm unavailable | **TRANSIENT dependency** | Retry có delay, không kết luận bytes sai |
| Consumer triển khai version cũ trong rolling rollout | COMPATIBILITY/OPERATIONAL | Fix rollout/upcast đúng kế hoạch |

Nếu schema v3 chưa được consumer hiện tại hỗ trợ, có thể **nâng consumer** rồi replay thông điệp cũ. Nhưng đó là **một thay đổi phần mềm/contract**, không phải lý do tự động retry cùng message 10.000 lần mỗi giây.

### 5.2. Lỗi decode có thể xảy ra trước khi business handler chạy

Trong Spring AMQP, `MessageConverter` có thể ném exception trước khi method gắn `@RabbitListener` được gọi. Một `try/catch` bên trong listener **không bắt được** những lỗi ấy.

Spring sử dụng `ConditionalRejectingErrorHandler` mặc định để xác định một số lỗi fatal (message conversion, validation/method argument mismatch...) và reject no-requeue thay vì loop vô hạn; có các tùy chọn/phiên bản liên quan đến `x-death` và manual ack. Phải test đúng Spring AMQP version và error handler thực tế. <https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html>

### 5.3. Quarantine tốt cần đủ dữ liệu điều tra

Một message data-error nên có:

- `eventId`, `schemaVersion`, `contentType`, `sourceQueue`.
- Mã lỗi ổn định `INVALID_JSON`, `MISSING_FIELD`, `UNSUPPORTED_VERSION`.
- Hash payload hoặc payload đã được mã hóa và giữ trong kho phân quyền.
- Thời điểm, producer app version, consumer version, correlation/trace ID.
- Lý do không retry tự động.
- Quy trình sửa schema/producer rồi **replay có kiểm soát**.

**Không log nguyên payload nhạy cảm** vào cả application log, metric label hoặc exception stack trace mặc định.

## 6. Lỗi nghiệp vụ không thể thử lại: terminal outcome không phải hạ tầng lỗi

### 6.1. Ví dụ permanent theo contract

- `RefundRequested` cho giao dịch đã hết thời hạn hoàn tiền và quy tắc không cho ngoại lệ.
- `OrderCancelled` sau khi đơn hàng đã giao xong, contract xác định từ chối cuối cùng.
- Chuyển trạng thái `CANCELLED -> PAID` bị cấm bởi domain state machine.
- Người yêu cầu không có quyền thực hiện thao tác và quyền đó không được tự cấp bởi retry.
- Event vi phạm unique business invariant và không có quy trình sửa tự động.
- Reference đến một thực thể đã bị xóa vĩnh viễn, không còn nguồn đối chiếu hợp lệ.

Trong các tình huống này, **retry giống hệt** có thể tăng tải và gây rối audit, nhưng không đổi kết quả domain.

### 6.2. Không nhầm “business rejected” với “message nên bị bỏ”

Có hai lựa chọn đúng tùy contract:

1. **Terminal ACK:** ghi bền trạng thái `REJECTED_BUSINESS` và lý do vào bảng nghiệp vụ/audit, sau đó ACK. Message đã được **xử lý để ra quyết định từ chối**, không nhất thiết “thất bại hệ thống”.
2. **Parking DLQ:** nếu cần nhân viên xử lý, sửa policy, điều tra hoặc replay có điều kiện, reject no-requeue với DLX đã được cấu hình.

Không chọn parking chỉ để mọi lỗi đều ở một nơi. DLQ không tự hiểu ý nghĩa của một quyết định domain.

### 6.3. Điều kiện “không thể thử lại” có thể thay đổi theo thời gian

`INSUFFICIENT_STOCK` không phải luôn terminal: sản phẩm có thể nhập hàng trong 2 giờ, hoặc business rule có thể yêu cầu thông báo hết hàng ngay. Nếu hệ thống là **đặt hàng chờ nhập**, nó có thể là `WAITING_BUSINESS_CONDITION`, một workflow khác với network transient. Nếu khách đã hết thời hạn thanh toán, đó có thể là terminal.

Tương tự, `HTTP 409` do optimistic version conflict có thể được xử lý bằng reload state và retry transaction **với precondition mới**; nó không mặc định là permanent.

**Classification là contract theo ngữ cảnh, không phải bảng mã lỗi bất biến cho mọi hệ thống.**

### 6.4. Business retry có thể là một sự kiện mới

Khi khách sửa dữ liệu đơn hàng rồi yêu cầu thao tác lại, đó thường là **command mới** có correlation tới command cũ, không phải replay mù logical event cũ như cũ. Cần phân biệt:

```text
eventId=E-100, payload invalid
  -> rejected + parked

customer fixes address and resubmits
  -> eventId=E-101, new valid business command
  -> track causationId=E-100
```

Không tự sửa bytes của một event đã commit trong audit rồi giả định đây vẫn là cùng logical event ban đầu.

## 7. Unknown outcome: timeout không chứng minh thất bại

### 7.1. API thanh toán là ví dụ điển hình

```mermaid
sequenceDiagram
    participant C as Consumer
    participant PSP as Payment API
    participant DB as Business DB
    participant Q as RabbitMQ
    Q->>C: ChargePayment(eventId=E-77)
    C->>PSP: POST charge idempotencyKey=E-77
    PSP->>PSP: Có thể đã ghi charge
    PSP--xC: Response mất hoặc timeout
    Note over C: UNKNOWN_OUTCOME<br/>chưa biết charge thành công?
    C->>PSP: GET operation status by key
    PSP-->>C: Confirmed / not-found / pending
    C->>DB: Reconcile theo trạng thái tin cậy
    DB-->>C: COMMIT
    C-->>Q: ACK sau khi đã có kết luận bền
```

Không làm:

```java
catch (SocketTimeoutException e) {
    paymentApi.charge(orderId, amount); // nguy cơ charge lần hai
}
```

Nếu API hỗ trợ **idempotency key có hiệu lực qua retries**, dùng **cùng key**; nếu không, cần query trạng thái hoặc manual reconciliation trước khi gửi thêm lệnh.

### 7.2. RabbitMQ publisher confirm UNKNOWN

Publisher gửi persistent message nhưng mất connection trước khi thấy confirm:

- Broker **có thể đã nhận và persist**.
- Broker cũng **có thể chưa nhận**.
- Để đạt at-least-once publish, publisher giữ outbox và retry cùng `eventId`.
- Consumer phải chống trùng vì retry có thể tạo thêm queued copy.

`basicPublish()` trả về bình thường không chứng minh consumer đã xử lý. Publisher confirm ACK không tự chứng minh message đã vào **đúng business queue** nếu mandatory return/alternate exchange không được xem xét.

### 7.3. Database commit outcome UNKNOWN

Nếu client DB mất connection đúng lúc COMMIT, đừng gọi `rollback()` cục bộ rồi mặc định transaction chắc chắn chưa commit. Cần đọc trạng thái bằng business transaction ID/idempotency marker trong DB hoặc reconciliation procedure.

**Nguyên tắc:** khi outcome mơ hồ, hỏi **“có phép kiểm tra tác động thật không?”** trước khi retry tác động không idempotent.

## 8. Consumer ACK/NACK/reject: hành vi giao thức khác với taxonomy lỗi

RabbitMQ không đọc exception của ứng dụng. Broker chỉ biết consumer đã **acknowledge**, **reject/nack** hoặc **mất channel**.

| Lệnh AMQP 0.9.1 | Ý nghĩa broker | Khi nên dùng |
|---|---|---|
| `basicAck(tag,false)` | Delivery đã hoàn tất; xóa trách nhiệm của broker | Business commit hoặc durable handoff thành công |
| `basicReject(tag,false)` | Reject không requeue; dead-letter nếu source có DLX | Data/permanent cần parking |
| `basicNack(tag,false,false)` | NACK không requeue; dead-letter nếu có DLX | Terminal sau retry hết budget và có DLX |
| `basicReject(tag,true)` | Requeue | Chỉ với cơ chế hạn chế retry và delay phù hợp |
| `basicNack(tag,false,true)` | Requeue | Có nguy cơ redelivery ngay, hot loop |
| `basicNack(tag,true,false)` | NACK nhiều Unacked ≤ tag | Cực kỳ thận trọng khi consumer xử lý song song |
| Channel/connection đóng khi Unacked | Broker có thể requeue/redeliver | Crash/restart, không nhất thiết lỗi payload |

### 8.1. ACK sau commit, không ACK sau khi chỉ enqueue vào RAM

```java
// NGUY HIỂM:
executor.execute(() -> business.process(message));
channel.basicAck(tag, false); // Task chưa chắc đã chạy!
```

JVM có thể chết ngay sau ACK; broker không giữ message, executor queue mất theo RAM. Đúng hơn là ACK sau **DB commit** hoặc sau khi đã chuyển trách nhiệm tới **durable inbox** được commit.

### 8.2. Phân loại lỗi không quyết định tự động DLQ nào

Nếu source queue có:

```text
dead-letter-exchange = orders.parking.dlx
dead-letter-routing-key = dead.orders
```

thì cả `basicReject(false)` vì invalid JSON và `basicNack(false,false)` vì hết retry budget đều đi qua **cùng DLX/routing key**. Muốn tách `data.dlq`, `business.dlq` và `retry.dlq` cần thiết kế routing khác ở application hoặc topology, không thể kỳ vọng broker đọc exception type.

### 8.3. DLX và DLQ có thể thiếu hoặc không route

Reject no-requeue **không có nghĩa** message chắc chắn nằm trong DLQ. Source phải có DLX, exchange phải tồn tại, DLQ phải có binding đúng. Default dead-lettering có những failure modes **at-most-once**; source quorum có option at-least-once DLX với điều kiện riêng. <https://www.rabbitmq.com/docs/dlx>

**Vận hành tốt:** test cả messageId lẫn `x-death.reason/queue` ở DLQ; không chỉ assert source queue Ready về 0.

### 8.4. Requeue hot loop

```mermaid
flowchart LR
    Q[("orders.work")] --> C["Consumer"]
    C -->|"DB vẫn down"| N["basicNack(requeue=true)"]
    N --> Q
```

Khi dependency hỏng kéo dài, consumer có thể nhận cùng event liên tục, dùng CPU/network, chiếm broker I/O và làm starvation những messages khác.

Prefetch `1` không biến vòng lặp này thành retry có delay. Thay bằng cơ chế **bounded retry** có backoff/retention, hoặc dừng consumer và circuit-breaker sau khi bảo đảm nguồn bền.

## 9. Retry budget: giới hạn số lần, thời gian và sức chứa

### 9.1. Định nghĩa attempts

Nên thống nhất:

- `attempt=1`: lần xử lý nghiệp vụ đầu tiên.
- `maxAttempts=4`: **tối đa bốn lần xử lý tổng cộng**, gồm lần đầu.
- `retryCount=max(0,attempt-1)`: số lần thử lại đã bắt đầu.
- `deadline`: thời hạn cuối theo SLA/SLO mà kết quả vẫn còn ý nghĩa.
- `maxAge`: tuổi logical event tối đa để auto retry.
- `maxTotalDelay`: thời gian cộng dồn tối đa dành cho retry.
- `retryBudget`: tỷ lệ/số retry so với xử lý thành công hoặc năng lực downstream.

Hai hệ thống có thể định nghĩa `maxRetries` trong thư viện khác `maxAttempts`. Hãy đọc đúng tài liệu API và ghi rõ cách đếm.

### 9.2. Backoff cố định, exponential và jitter

Ví dụ không tính jitter:

\[
d_k = \min(d_{\max},\, d_0 \times 2^{k-1})
\]

Trong đó `k=1` là lần retry thứ nhất, `d0=1s` và `dmax=30s`:

| Retry thứ k | Delay trần cơ bản | Lịch minh họa |
|---:|---:|---|
| 1 | 1 s | Sau thất bại đầu |
| 2 | 2 s | Sau thất bại thứ hai |
| 3 | 4 s | Sau thất bại thứ ba |
| 4 | 8 s | Sau thất bại thứ tư |
| 5 | 16 s | Sau thất bại thứ năm |
| 6 trở đi | ≤30 s | Chạm cap |

Với **full jitter**, chọn:

\[
d^{\mathrm{actual}}_k \sim U(0,\,d_k)
\]

Jitter giúp tránh hàng loạt consumers/pods retry cùng một thời điểm. Tuy nhiên 0 là giá trị có thể, nên cần đảm bảo policy tối thiểu nếu workload không cho phép retry tức thì.

### 9.3. Không retry quá thời hạn nghiệp vụ

Một event `ReserveInventory` có TTL nghiệp vụ 10 phút. Nếu sau 12 phút vẫn retry, business action có thể trở nên sai dù DB đã phục hồi. Contract nên có `expiresAt`/deadline, kiểm tra mỗi lần thực thi và dừng/quarantine khi hết hạn.

**Message TTL trong RabbitMQ và deadline nghiệp vụ là hai khái niệm khác nhau.** TTL có thể loại message theo broker policy; business deadline quyết định có còn được phép áp dụng side effect hay không.

### 9.4. Phân biệt số delivery với số business attempts

- Publisher retry có thể tạo nhiều **queue copies**.
- Broker redelivery có thể giao cùng queued message nhiều lần.
- Spring in-process retry có thể gọi handler nhiều lần trong **một delivery**.
- `x-death.count` chỉ tăng theo **dead-letter events** của cặp queue/reason, không đại diện mọi business attempts.
- `redelivered=true` chỉ nói một delivery được giao lại, không là counter.

Nếu cần ngân sách chính xác qua crash, lưu `(subscription,eventId,attemptState,deadline)` trong **nguồn bền** hoặc dùng broker mechanism phù hợp; không chỉ dùng `AtomicInteger` trong một JVM.

### 9.5. Retry exhausted không làm lỗi thành loại khác

Sau bốn lần timeout, root cause vẫn có thể là transient. Nhưng **hành động vận hành** là `RETRIES_EXHAUSTED → PARKED/ALERT`.

Cách đặt tên tốt:

```text
classification = TRANSIENT
retryable      = false  // hết budget hiện tại
disposition    = PARKED_FOR_MANUAL_REVIEW
lastError      = DOWNSTREAM_503
```

Không ghi `classification=PERMANENT_DATA` chỉ vì đã thử nhiều lần.

## 10. Kiến trúc gợi ý: phân loại trước, routing/retry sau

```mermaid
flowchart LR
    P["Publisher + confirms"] --> X{"orders.events"}
    X --> W[("orders.work")]
    W --> C["Consumer + classification"]
    C -->|"SUCCESS/DUPLICATE"| A["Commit + ACK"]
    C -->|"TRANSIENT, còn budget"| R["Durable retry scheduler<br/>delay/backoff"]
    R --> W
    C -->|"DATA permanent"| D[("data parking DLQ")]
    C -->|"BUSINESS terminal"| B["Audit result + ACK<br/>hoặc business DLQ"]
    C -->|"UNKNOWN"| U[("Reconciliation inbox/outbox")]
    C -->|"Retry exhausted"| E[("failed parking DLQ")]
```

Sơ đồ là **kiến trúc mục tiêu**; RabbitMQ chỉ tự thực thi những chuyển hướng đã khai báo bằng exchange, queue binding, DLX và client actions. Không có built-in consumer hiểu các nhánh `TRANSIENT`, `PERMANENT_DATA` hoặc `UNKNOWN`.

### 10.1. Tách “lưu lỗi” và “lên lịch thử lại”

Một parking DLQ dùng để triage không có nghĩa message sẽ tự động chạy lại. Retry queue dùng TTL và DLX có thể trả message về work queue, nhưng phải có **giới hạn attempts**. Nếu broker hỗ trợ native quorum delayed retry, hãy xem liệu nó phù hợp version, durability và SLA trước khi tạo vòng TTL/DLX phức tạp.

### 10.2. Hai failure windows cần thiết kế riêng

**Consumer business commit → ACK:**

```text
DB commit thành công → connection mất trước ACK
→ broker có thể redeliver
→ consumer cần idempotency
```

**Republish sang retry queue → ACK nguồn:**

```text
Retry publish ACK từ broker → ACK source thất lạc
→ source có thể redeliver
→ retry queue cũng đã có bản
→ hai copies logical event có thể tồn tại
```

Không có một AMQP transaction mặc định tạo atomic exactly-once giữa hai queue và DB. Cần `eventId` ổn định, publisher confirms, duplicate suppression và durable state.

## 11. Bài lab Java AMQP 0.9.1: phân loại bốn thông điệp

Lab cô lập này cho thấy **một classification policy tạo ra các disposition khác nhau**:

1. `E-OK`: thành công ngay, ACK.
2. `E-TEMP`: lỗi phụ thuộc giả lập ở hai lần đầu; **republish có confirm** vào retry queue, retry queue chờ TTL rồi DLX trả về work; lần thứ ba thành công.
3. `E-DATA`: envelope sai format; **reject no-requeue** để broker đưa vào parking DLQ.
4. `E-BUSINESS`: domain rule từ chối vĩnh viễn; trong demo chọn **parking DLQ** để kiểm tra, không retry.

**Kết quả cần assert:** hai logical events thành công (`E-OK` và `E-TEMP`), `E-TEMP` có hai retry handoffs, hai dead letters permanent ở DLQ, và mỗi permanent message có `x-death.reason=rejected`.

Lab **không** mô phỏng payment timeout unknown, DB idempotency bền hoặc cluster failover. Phần thử nghiệp vụ chỉ dùng Set trong RAM.

### 11.1. Môi trường

- JDK 17+.
- RabbitMQ AMQP 0.9.1, ví dụ local `localhost:5672`.
- Java client 5.x.
- Không có consumer khác và không có chính sách toàn vhost ảnh hưởng các queue lab.
- Các tên exchange/queue mới có UUID suffix; không purge/xóa queue chung.

Nếu cần broker **lab riêng** và cổng đang trống:

```bash
docker run -d --name rabbitmq-failure-classification-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Đây là credentials **local lab**, không dùng production. Không tạo container nếu cổng đã có broker khác; đổi host port/connection settings hoặc dùng môi trường được phép.

Dependency Maven minh họa:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

### 11.2. Topology

```mermaid
flowchart LR
    P["Publisher<br/>4 logical events"] --> WE{"work exchange<br/>direct"}
    WE --> W[("work queue<br/>manual ACK")]
    W --> C["Classifier"]
    C -->|"SUCCESS"| ACK["business success<br/>basicAck"]
    C -->|"TRANSIENT attempt 1,2"| RETRY[("retry.wait<br/>x-message-ttl=700ms")]
    RETRY -->|"expired"| WE
    C -->|"DATA/BUSINESS permanent<br/>basicReject(false)"| DE{"parking DLX"}
    DE --> DLQ[("parking DLQ")]
```

**Một điểm quan trọng:** retry queue có DLX trỏ về **work exchange**, còn work queue có DLX trỏ về **parking exchange**. Đó là hai **mối quan hệ nguồn→DLX** khác nhau, không phải mọi dead letter đều là message lỗi vĩnh viễn.

### 11.3. Code Java đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

public final class FailureClassificationLab {
    private static final long CONFIRM_TIMEOUT_MS = 5_000;
    private static final int MAX_RETRY_HANDOFFS = 2;

    private enum Category {
        SUCCESS, TRANSIENT, PERMANENT_DATA, PERMANENT_BUSINESS
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);
        String workExchange = "lab.failure.work.ex." + suffix;
        String workQueue = "lab.failure.work.q." + suffix;
        String retryQueue = "lab.failure.retry.q." + suffix;
        String parkingExchange = "lab.failure.dead.ex." + suffix;
        String parkingQueue = "lab.failure.dead.q." + suffix;

        // Callback basic.return chạy trên client dispatch thread.
        Set<String> returnedIds = ConcurrentHashMap.newKeySet();
        Set<String> applied = new HashSet<>();
        int retryHandoffs = 0;

        try (Connection connection =
                     factory.newConnection("failure-classifier-" + suffix);
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel();
             Channel worker = connection.createChannel();
             Channel parkingReader = connection.createChannel()) {

            admin.exchangeDeclare(
                    workExchange, BuiltinExchangeType.DIRECT, true);
            admin.exchangeDeclare(
                    parkingExchange, BuiltinExchangeType.DIRECT, true);

            admin.queueDeclare(
                    parkingQueue, true, false, false,
                    Map.of("x-queue-type", "classic"));
            admin.queueBind(
                    parkingQueue, parkingExchange, "dead");

            Map<String, Object> workArgs = new HashMap<>();
            workArgs.put("x-queue-type", "classic");
            workArgs.put("x-dead-letter-exchange", parkingExchange);
            workArgs.put("x-dead-letter-routing-key", "dead");

            admin.queueDeclare(
                    workQueue, true, false, false, workArgs);
            admin.queueBind(workQueue, workExchange, "work");

            Map<String, Object> retryArgs = new HashMap<>();
            retryArgs.put("x-queue-type", "classic");
            retryArgs.put("x-message-ttl", 700);
            retryArgs.put("x-dead-letter-exchange", workExchange);
            retryArgs.put("x-dead-letter-routing-key", "work");

            admin.queueDeclare(
                    retryQueue, true, false, false, retryArgs);

            publisher.confirmSelect();
            publisher.addReturnListener(returned ->
                    returnedIds.add(
                            returned.getProperties().getMessageId()));

            // Publish 4 events, mỗi eventId khác nhau.
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-OK", "ok|E-OK", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-TEMP", "transient|E-TEMP", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-DATA", "not-an-envelope", 0, returnedIds);
            publishConfirmed(
                    publisher, workExchange, "work",
                    "E-BUSINESS", "business|E-BUSINESS",
                    0, returnedIds);

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(15);

            while (System.nanoTime() < deadline) {
                GetResponse response =
                        worker.basicGet(workQueue, false);

                if (response == null) {
                    if (applied.size() == 2
                            && admin.queueDeclarePassive(parkingQueue)
                                    .getMessageCount() == 2) {
                        break;
                    }
                    Thread.sleep(40);
                    continue;
                }

                long tag = response.getEnvelope().getDeliveryTag();
                String eventId = response.getProps().getMessageId();

                int retryCount = retryCount(response);
                Category category = classify(response, retryCount);

                switch (category) {
                    case SUCCESS:
                        // CHỈ MÔ PHỎNG idempotency trong RAM.
                        applied.add(eventId);
                        worker.basicAck(tag, false);
                        System.out.println("ACK success " + eventId
                                + " retryCount=" + retryCount);
                        break;

                    case TRANSIENT:
                        if (retryCount >= MAX_RETRY_HANDOFFS) {
                            // Hết budget: parking, không loop.
                            worker.basicReject(tag, false);
                            System.out.println(
                                    "PARK exhausted " + eventId);
                            break;
                        }

                        // Publish vào retry queue và ĐỢI confirm
                        // TRƯỚC KHI ACK delivery tại work queue.
                        publishConfirmed(
                                publisher, "", retryQueue,
                                eventId,
                                new String(
                                        response.getBody(),
                                        StandardCharsets.UTF_8),
                                retryCount + 1,
                                returnedIds);

                        worker.basicAck(tag, false);
                        retryHandoffs++;
                        System.out.println("SCHEDULE retry " + eventId
                                + " nextRetryCount=" + (retryCount + 1));
                        break;

                    case PERMANENT_DATA:
                    case PERMANENT_BUSINESS:
                        // Đã có DLX trên work queue.
                        // Lỗi được log phân loại ở ứng dụng.
                        // x-death.reason sẽ là rejected cho cả hai.
                        worker.basicReject(tag, false);
                        System.out.println(
                                "PARK " + category + " event=" + eventId);
                        break;
                }
            }

            require(applied.equals(Set.of("E-OK", "E-TEMP")),
                    "Expected 2 successful logical event IDs");
            require(retryHandoffs == 2,
                    "Transient event must schedule 2 retries");
            require(
                    admin.queueDeclarePassive(parkingQueue)
                            .getMessageCount() == 2,
                    "Expected exactly 2 parked messages");

            Set<String> parkedIds = new HashSet<>();
            for (int i = 0; i < 2; i++) {
                GetResponse parked =
                        parkingReader.basicGet(parkingQueue, false);
                require(parked != null, "Expected parking delivery");

                String eventId = parked.getProps().getMessageId();
                require(parkedIds.add(eventId),
                        "Unexpected duplicate in clean lab");

                String reason = deathReason(parked);
                require("rejected".equals(reason),
                        "Expected x-death.reason=rejected");
                System.out.println("DLQ eventId=" + eventId
                        + " reason=" + reason);

                parkingReader.basicAck(
                        parked.getEnvelope().getDeliveryTag(), false);
            }

            require(
                    parkedIds.equals(Set.of("E-DATA", "E-BUSINESS")),
                    "Only permanent messages should be parked");

            System.out.println("PASS: transient retried, "
                    + "permanent parked, success ACKed");
            System.out.println("Resources prefix: lab.failure.*."
                    + suffix);

            // Chỉ xóa các tài nguyên lab có suffix này
            // SAU KHI đã lưu bằng chứng. Queue durable không
            // tự xóa khi Connection đóng.
        }
    }

    private static Category classify(
            GetResponse response, int retryCount) {

        String text = new String(
                response.getBody(), StandardCharsets.UTF_8);
        String[] fields = text.split("\\|", -1);
        String eventId = response.getProps().getMessageId();

        if (fields.length != 2
                || eventId == null
                || !eventId.equals(fields[1])) {
            return Category.PERMANENT_DATA;
        }

        return switch (fields[0]) {
            case "ok" -> Category.SUCCESS;
            case "transient" ->
                    retryCount < MAX_RETRY_HANDOFFS
                            ? Category.TRANSIENT : Category.SUCCESS;
            case "business" -> Category.PERMANENT_BUSINESS;
            default -> Category.PERMANENT_DATA;
        };
    }

    private static int retryCount(GetResponse response) {
        Map<String, Object> headers =
                response.getProps().getHeaders();
        if (headers == null) {
            return 0;
        }
        Object raw = headers.get("app-retry-count");
        return raw instanceof Number
                ? ((Number) raw).intValue() : 0;
    }

    private static void publishConfirmed(
            Channel channel, String exchange, String routingKey,
            String eventId, String body, int retryCount,
            Set<String> returnedIds) throws Exception {

        Map<String, Object> headers = new HashMap<>();
        headers.put("app-retry-count", retryCount);

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .headers(headers)
                        .build();

        channel.basicPublish(
                exchange, routingKey, true, props,
                body.getBytes(StandardCharsets.UTF_8));

        // ACK từ broker không chứng minh consumer đã xử lý.
        channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);

        // Mandatory return có thể đi cùng publisher ACK.
        require(!returnedIds.contains(eventId),
                "Unroutable eventId=" + eventId);
    }

    private static String deathReason(GetResponse response) {
        Map<String, Object> headers =
                response.getProps().getHeaders();
        require(headers != null, "Missing headers");

        Object history = headers.get("x-death");
        require(history instanceof List<?>, "Missing x-death");
        List<?> events = (List<?>) history;
        require(!events.isEmpty(), "Empty x-death");

        Object first = events.get(0);
        require(first instanceof Map<?, ?>,
                "Invalid x-death AMQP table");

        return String.valueOf(
                ((Map<?, ?>) first).get("reason"));
    }

    private static void require(boolean pass, String detail) {
        if (!pass) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 11.4. Output minh họa

```text
ACK success E-OK retryCount=0
SCHEDULE retry E-TEMP nextRetryCount=1
PARK PERMANENT_DATA event=E-DATA
PARK PERMANENT_BUSINESS event=E-BUSINESS
SCHEDULE retry E-TEMP nextRetryCount=2
ACK success E-TEMP retryCount=2
DLQ eventId=E-DATA reason=rejected
DLQ eventId=E-BUSINESS reason=rejected
PASS: transient retried, permanent parked, success ACKed
```

Thứ tự log có thể khác do TTL/delivery scheduling; không assert thứ tự dòng. Quan trọng là **hai message permanent không được retry**, và message transient hoàn tất sau hai lần hẹn lại.

### 11.5. Phân tích đúng về x-death và counter trong lab

Message `E-TEMP` vào `retryQueue` rồi hết TTL nên có thể mang `x-death.reason=expired` khi trở lại work queue. Trong code lab, khi **ứng dụng publish lại message** sang retry queue, nó **tạo BasicProperties mới** và **chỉ copy app-retry-count**, không dùng `x-death.count` làm số lần xử lý.

Hai message `E-DATA` và `E-BUSINESS` được broker dead-letter từ work queue nên có `x-death.reason=rejected`. Header ấy **không cho biết** data hay business; phân loại đến từ code và cần được ghi vào logs/audit tương ứng.

### 11.6. Những giới hạn cần công bố

- Đây là **lab**, không phải ứng dụng sản xuất hoàn chỉnh.
- Idempotency dùng `HashSet` RAM; khi JVM crash, state biến mất.
- `E-TEMP` được lập trình để thành công ở retry thứ hai; không có DB/API outage thật.
- Retry queue TTL dùng delay gần đúng, không hứa thời gian chính xác tuyệt đối.
- Source→retry publish ACK rồi source ACK **không atomic**, duplicate vẫn có thể xảy ra.
- Default DLX route từ retry queue về work hoặc từ work về parking có at-most-once caveat; khi cần an toàn mạnh hơn, đánh giá source quorum at-least-once DLX và các điều kiện.
- Trường `app-retry-count` là header ứng dụng; không dùng nó làm security boundary từ nguồn không tin cậy.
- Cần bổ sung try/catch/reconnect, metrics, source outbox và durable idempotency trước production.
- Chỉ dọn đúng queues/exchanges có UUID suffix của lab, không purge chung.

## 12. Spring AMQP: phân loại exception trước khi container quyết định

Spring có nhiều lớp xử lý lỗi:

1. **Message converter** có thể fail **trước khi gọi listener**.
2. Listener chạy validation/domain processing và có thể throw exception.
3. Retry interceptor (nếu cấu hình) có thể thử lại trong/giữa deliveries.
4. Container/error handler quyết định ACK, reject/no-requeue hoặc requeue.
5. Broker DLX/policy quyết định nơi nhận message bị reject.

### 12.1. Mã listener phân biệt dữ liệu, nghiệp vụ và dependency

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ClassifiedOrderListener {
    private final OrderProcessor processor;

    public ClassifiedOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = "orders.work",
            containerFactory = "ordersListenerContainerFactory")
    public void handle(Message message) {
        try {
            // OrderProcessor là application service.
            // Phải commit business transaction/idempotency
            // trước khi method return thành công.
            processor.validateAndProcessOnce(message.getBody());

        } catch (InvalidOrderMessageException badData) {
            throw new AmqpRejectAndDontRequeueException(
                    "DATA_PERMANENT", badData);

        } catch (PermanentOrderDecisionException terminal) {
            // Demo chọn parking; nếu business rejection
            // đã là kết quả được commit, có thể ACK thay vì DLQ.
            throw new AmqpRejectAndDontRequeueException(
                    "BUSINESS_TERMINAL", terminal);

        } catch (TemporaryDependencyException transientError) {
            // Không thay bằng ARADRE ngay: để retry policy
            // xử lý có giới hạn rồi mới parking.
            throw transientError;
        }
    }
}
```

Các class `OrderProcessor`, `InvalidOrderMessageException`, `PermanentOrderDecisionException` và `TemporaryDependencyException` do ứng dụng tự định nghĩa.

### 12.2. AUTO là Spring container ACK sau listener, không phải broker autoAck

Với `AcknowledgeMode.AUTO`, Spring ACK khi listener hoàn tất thành công. `AcknowledgeMode.NONE` mới gần với broker-level autoAck. Nếu listener chỉ đưa việc vào executor RAM rồi return, AUTO có thể ACK **trước khi business effect commit**.

Không vừa tự `basicAck` rồi để AUTO ACK cùng delivery nếu không hiểu rõ container contract.

### 12.3. Cấu hình bounded retry ở listener container

Ví dụ Spring Boot cho SimpleMessageListenerContainer:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password từ SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 4
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 2s
```

**Giải thích:** `default-requeue-rejected: false` giúp tránh một listener exception sau khi retry hết lại được requeue vô hạn; broker dead-letter nếu queue có DLX. Giá trị `max-attempts` ở Spring Boot thuộc contract config của Boot; kiểm tra phiên bản framework đang chạy.

**Cảnh báo quan trọng:** cấu hình Spring Retry mặc định **không tự phân biệt mọi exception nghiệp vụ**. Một `AmqpRejectAndDontRequeueException` từ listener có thể vẫn bị retry interceptor bọc/chạy lại trước khi tới container nếu retry classifier chưa loại nó. Muốn **data/business permanent không retry ngay cả trong interceptor**, cần cấu hình `RetryPolicy` với **exception classifier** theo root cause và `traverseCauses=true`, hoặc phân tầng listener/validation trước retry advice.

Đừng trình bày YAML trên như bảo đảm “chỉ transient được retry” khi chưa thử đúng exception cause chain.

### 12.4. Cấu hình RetryOperationsInterceptor chi tiết hơn

Spring AMQP có `RetryInterceptorBuilder` và `MessageRecoverer`. Ví dụ minh họa cơ chế, cần bổ sung classifier/transaction context khi đưa vào production:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

public class ListenerRetryConfiguration {
    public RetryOperationsInterceptor boundedAdvice() {
        return RetryInterceptorBuilder.stateless()
                .maxRetries(3)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }
}
```

`RejectAndDontRequeueRecoverer` reject no-requeue sau khi retry policy hết budget, cho phép broker DLX xử lý nếu topology đúng. Phải **gắn advice** vào listener container và cài **exception classification** thay vì dùng interceptor này như một tính năng tự động không cần thiết kế.

Nếu listener tham gia một transaction bao phủ callback hoặc cần rollback của delivery xuyên retry, cân nhắc **stateful retry**; stateless không phù hợp với mọi transaction model. Với stateful, cần message identity ổn định và xử lý trường hợp thiếu `messageId` đúng version. <https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html>

### 12.5. Lỗi xảy ra trước khi listener được gọi

`ConditionalRejectingErrorHandler` mặc định của Spring AMQP nhận diện một số lỗi fatal:

- `MessageConversionException`.
- Validation / method argument mismatch.
- Một số exception do method conversion hoặc type mismatch.

Nếu fatal, container có thể reject no-requeue để tránh poison loop. Khi message đã có `x-death` và gặp fatal exception, các tùy chọn như `discardFatalsWithXDeath`, `rejectManual` có thể làm thay đổi kết quả theo version.

**Test cả “invalid bytes trước listener”** chứ không chỉ exception do business method throw. Source queue cần DLX/binding nếu muốn giữ lại message bị reject.

### 12.6. RepublishMessageRecoverer không đồng nghĩa broker DLX

Spring có `RepublishMessageRecoverer`: sau retry exhausted, **ứng dụng tự publish** message lỗi tới một exchange khác. Khi recoverer xử lý và return bình thường, delivery nguồn có thể được ACK, nên **không** phải broker dead-letter và không tự tạo `x-death`.

Với yêu cầu safety khi republish, xem `RepublishMessageRecovererWithConfirms` để kiểm confirm/returns trước khi coi transfer thành công. Vẫn cần idempotency vì ACK nguồn có thể mất sau republish thành công.

**Không trộn “Spring republisher” với “RabbitMQ DLX republish” như một cơ chế duy nhất.**

## 13. Quy tắc idempotency cho mọi nhánh có thể retry

### 13.1. Một logical event có thể xuất hiện nhiều lần

```text
Logical event ID: E-177
  Publish attempt 1 → confirmed but confirm ACK lost
  Publish attempt 2 → same eventId
  Delivery attempt 1 → DB commit, consumer ACK lost
  Delivery attempt 2 → redelivery

Business effect expected: exactly once per subscription/eventId
```

Không nên suy từ message `redelivered=false` rằng eventId chưa từng được xử lý; publisher retry tạo **một queued copy mới** có thể chưa được broker đánh dấu redelivered.

### 13.2. Unique constraint + transaction

```sql
CREATE TABLE processed_events (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscription, event_id)
);

CREATE TABLE inventory_reservations (
    order_id VARCHAR(150) PRIMARY KEY,
    quantity BIGINT NOT NULL DEFAULT 0
);
```

Tư duy transaction:

```text
BEGIN DB TX
  INSERT processed_events(subscription,eventId,payloadHash)
    IF NOT EXISTS
  IF insert succeeded:
      apply business side effect
  ELSE:
      validate stored payload hash/identity
      do not repeat business effect
COMMIT

Only after commit:
  ACK RabbitMQ delivery
```

Không đưa `INSERT` và business update vào **hai giao dịch độc lập**; nếu crash giữa chừng, idempotency marker có thể nói “đã xử lý” trong khi side effect chưa xảy ra.

### 13.3. Retry có thể thay đổi trạng thái ngoài message

Một request bị từ chối vì “không có đủ tồn kho” rồi được retry sau nhập hàng có thể thành công, nhưng nó còn cần kiểm `deadline`/thời hạn đặt hàng và state của đơn hàng; đừng áp action cũ khi đã hết hiệu lực. Idempotency **không thay thế** kiểm tra business preconditions.

### 13.4. External API không tham gia transaction DB

Nếu consumer charge thẻ, gửi email hoặc gọi third-party API, DB uniqueness **không tự** làm side effect bên ngoài exactly-once. Dùng idempotency key ở downstream hoặc outbox/workflow bảo đảm có thể reconcile.

## 14. RabbitMQ 4.3+ quorum delayed retry và delivery-limit

### 14.1. Native delayed retry là một lựa chọn khác TTL+DLX

Theo RabbitMQ 4.4, quorum queues từ **4.3** hỗ trợ delayed retry configurable với **linear backoff** cho messages được returned:

```text
delay = min(min_delay × delivery_count, max_delay)
```

Hỗ trợ cấu hình queue args/policy như `delayed-retry-type`, `delayed-retry-min`, `delayed-retry-max` theo docs/version. Loại retry có thể áp cho all/failed/returned. **Không tự dùng nhầm exponential backoff** của application cho một cơ chế broker vốn dùng linear delay.

### 14.2. basic.reject và basic.nack khác nhau về poison counting

Theo RabbitMQ 4.3+:

- `basic.reject` với requeue có thể tăng **failed-delivery count**.
- `basic.nack` với requeue **không** tăng `delivery-count` trong semantics mới.
- `x-acquired-count` ghi số lần broker giao/acquire; khác `x-delivery-count`.
- Quorum default delivery limit bắt đầu từ RabbitMQ 4.0 là **20** (có thể cấu hình).
- Vì vậy nếu consumer dùng `basic.nack(requeue=true)` lặp liên tục và chỉ dựa `delivery-limit` để đưa poison message vào DLQ, thông điệp **có thể loop không giới hạn** trên phiên bản 4.3+.

Nguồn: <https://www.rabbitmq.com/docs/quorum-queues>.

### 14.3. Quorum delivery-limit không thay application classification

Poison limit là **hàng rào bảo vệ broker**, không đọc domain rule. Một message không hợp lệ có thể bị reject đúng lần đầu mà không cần chờ quá 20 deliveries. Một lỗi transient có thể cần retry vài lần với backoff tùy SLO, không phải dùng delivery-limit như scheduler.

### 14.4. Default DLX và at-least-once dead-lettering

Default dead-lettering nội bộ có failure modes **at-most-once transfer**. Source quorum queue có thể bật `dead-letter-strategy=at-least-once` với `overflow=reject-publish` và các điều kiện khác; source giữ pending tới khi target xác nhận nhưng có thể tạo **duplicate** ở DLQ.

Đừng tuyên bố “đã có DLQ nên không mất message” nếu chưa kiểm chứng queue type, routing, confirm/strategy và failure model. <https://www.rabbitmq.com/docs/dlx>

## 15. Kiểm thử phân loại: cần cả positive và negative tests

Một bộ regression không chỉ kiểm happy path `OK → ACK`. Cần cả test khẳng định **lỗi vĩnh viễn không bị retry** và **lỗi tạm thời không bị discard sớm**.

| ID | Input / fault | Category mong đợi | Hành động phù hợp | Oracle |
|---|---|---|---|---|
| **F-00** | Payload hợp lệ, DB OK | SUCCESS | Commit + ACK | Effect count=1 |
| **F-01** | DB timeout trước transaction | TRANSIENT | Retry bounded | Eventually applied once |
| **F-02** | DB deadlock rollback | TRANSIENT | Retry transaction | Không partial commit |
| **F-03** | HTTP 503 ngắn | TRANSIENT | Backoff + jitter | Retry count ≤ max |
| **F-04** | HTTP 429 + Retry-After | TRANSIENT/rate limited | Respect delay | Không bắn quá rate |
| **F-05** | JSON syntax sai | PERMANENT_DATA | Reject→DLQ | Retry count=0 |
| **F-06** | Thiếu required eventId | PERMANENT_DATA | Quarantine | Không tự tạo random eventId để che |
| **F-07** | Converter fail trước listener | PERMANENT_DATA | Spring fatal handling | Listener không chạy, DLQ nhận |
| **F-08** | Unsupported schema version | DATA/COMPATIBILITY | Quarantine/rollout | Không hot loop |
| **F-09** | Order đã giao, yêu cầu cancel vĩnh viễn bị cấm | PERMANENT_BUSINESS | Audit+ACK/parking | Không tác động state |
| **F-10** | Inventory thiếu nhưng workflow cho đợi nhập | BUSINESS_WAIT | Workflow deadline | Không nhầm lỗi network |
| **F-11** | Optimistic lock conflict | TRANSIENT/CONFLICT | Reload+retry with bounded attempts | Version invariant |
| **F-12** | Payment request timeout sau send | UNKNOWN_OUTCOME | Reconcile/idempotency | Không double charge |
| **F-13** | Publisher confirm timeout | UNKNOWN_OUTCOME | Outbox retry same eventId | Business effect once |
| **F-14** | Consumer crash sau DB commit trước ACK | DUPLICATE on redelivery | Dedup + ACK | Không lặp effect |
| **F-15** | Source queue không có DLX | DISPOSITION CONFIG ERROR | Alert | Không giả vờ “parked” |
| **F-16** | Retry queue TTL expired, DLX target down | TRANSFER FAILURE | Detection, recovery plan | Không âm thầm coi success |
| **F-17** | Transient kéo dài đến max attempts | RETRY_EXHAUSTED | Parking+alert | Không endless loop |
| **F-18** | Quorum `basic.nack(requeue=true)` liên tục | HOT REQUEUE | Chặn, policy lại | Không dựa vào delivery-limit |
| **F-19** | Hai messages cùng eventId nhưng payload khác | IDENTITY CONFLICT | Quarantine/audit | Không ACK duplicate giả |
| **F-20** | DLQ operator replay | REPLAY | Confirm-first, dedup | Không effect lần hai |
| **F-21** | Schema registry outage nhưng payload valid | TRANSIENT DEPENDENCY | Delay retry | Không đưa DATA DLQ sai |
| **F-22** | Payment API thiếu idempotency support | UNKNOWN + RISK | Manual reconciliation | Không auto duplicate |
| **F-23** | Retry sau deadline nghiệp vụ | EXPIRED_BUSINESS | Stop + audit | Không áp lệnh đã hết hạn |
| **F-24** | Queue overflow reject-publish | PUBLISH NOT ACCEPTED | Backpressure, outbox retained | Không mất nguồn event |
| **F-25** | Two replicas/pods retry cùng event | DEDUP/CONCURRENCY | DB unique+lock | Exactly one DB effect |

### 15.1. Dùng fault injection đúng điểm cắt

Muốn kiểm F-14, phải dừng consumer **sau khi DB COMMIT nhưng trước khi ACK**; không dùng sleep ngẫu nhiên rồi cho rằng đã chứng minh failure window.

Muốn kiểm F-12, mock API phải có nhánh **server đã commit nhưng response bị mất**, không chỉ trả exception trước khi xử lý.

Muốn kiểm F-05, đảm bảo converter thực sự nhận **malformed bytes**, không phải business method tự throw một lỗi có cùng tên.

### 15.2. Invariants quan trọng

```text
For event E-101:
  durableSourceExistsOrAlreadyCommitted = true
  businessEffectCount(E-101, subscription) <= 1
  autoRetryAttempts(E-101) <= configuredMaxAttempts
  permanentDataRetryCount(E-101) = 0
  terminalOutcomeEventuallyRecorded(E-101) = true

If UNKNOWN:
  no repeated non-idempotent action before reconciliation
```

Không thể yêu cầu hệ thống lúc nào cũng hoàn tất trong 1 giây khi downstream có thể outage lâu; liveness invariant cần **deadline/assumption**.

## 16. Observability: metric nào giúp phát hiện phân loại sai?

| Metric đề xuất | Tín hiệu |
|---|---|
| `consumer_success_total` | Message xử lý và commit thành công |
| `consumer_transient_failure_total` | Lỗi phụ thuộc có thể retry |
| `consumer_data_rejection_total` | Payload/schema không hợp lệ |
| `consumer_business_terminal_total` | Nghiệp vụ từ chối kết thúc |
| `consumer_unknown_outcome_total` | Side effect chưa biết kết quả |
| `consumer_duplicate_suppressed_total` | Duplicate không lặp effect |
| `retry_scheduled_total` | Số durable retry handoffs |
| `retry_attempts_total` | Số business processing attempts |
| `retry_exhausted_total` | Hết budget/điểm dừng |
| `retry_queue_oldest_age_seconds` | Backlog retry có bị trì hoãn quá lâu? |
| `parking_dlq_messages_ready` | Số messages cần triage |
| `parking_dlq_oldest_age_seconds` | Tồn đọng triage |
| `publisher_confirm_unknown_total` | Publish không rõ outcome |
| `publisher_returns_total` | Không route tới queue đích |
| `downstream_circuit_open_total` | Phụ thuộc outage/rate limit |
| `business_reconciliation_pending` | Số yêu cầu UNKNOWN cần tra soát |
| `db_pool_pending` / `db_deadlock_total` | Nút thắt DB |
| `queue_messages_ready` / `queue_messages_unacknowledged` | Workload đang chờ và đang xử lý |
| `consumer_redelivery_total` | ACK mất, crash hoặc broker retry |

Tên metric là **gợi ý instrumentation**, không khẳng định RabbitMQ exporter cung cấp đúng các tên này.

### 16.1. Đừng dùng eventId làm metric label

`eventId`, `orderId` và transactionId có cardinality lớn; để trong structured log/trace với quyền truy cập phù hợp. Labels Prometheus nên là `service`, `queue`, `failureClass`, `errorCode` có số giá trị hữu hạn.

### 16.2. Ghi error record có cấu trúc

```json
{
  "eventId": "E-101",
  "subscription": "order-processor",
  "failureClass": "TRANSIENT",
  "errorCode": "DB_CONNECTION_TIMEOUT",
  "attempt": 2,
  "maxAttempts": 4,
  "nextRetryAt": "2026-11-28T09:00:04Z",
  "deadlineAt": "2026-11-28T09:10:00Z",
  "disposition": "WAITING_RETRY",
  "sourceQueue": "orders.work",
  "retryQueue": "orders.retry.wait",
  "lastErrorRef": "trace-abc-123"
}
```

Không ghi raw credentials, auth headers, payment tokens hoặc body chứa PII vào logs/DLQ không được phân quyền.

### 16.3. Dấu hiệu classification đang sai

- `transient_failure_total` tăng nhưng `retry_success_total` gần 0 qua thời gian dài.
- Queue Ready=0 trong khi Unacked cao và DB pool saturated: có thể đã giữ quá nhiều retry trong callbacks.
- Schema error gây nhiều chục redeliveries: fatal/poison policy chưa hoạt động.
- DLQ chứa 80% lỗi 503 ngắn: retry budget có thể quá nhỏ hoặc downstream chưa được phục hồi đúng cách.
- Payment side effects bị trùng trong khi eventId trùng: idempotency chưa bền.
- Sau khi nâng Spring AMQP, fatal conversion errors biến mất khỏi DLQ: xem `ConditionalRejectingErrorHandler` và `discardFatalsWithXDeath`.

## 17. Runbook cho một đợt lỗi hàng loạt

### Bước 1 — Đóng băng việc gây hại, không purge ngay

Khi DLQ tăng đột biến, đừng purge. Ghi thời điểm, queue/vhost, application release, broker version, policy và error codes. Nếu consumer đang hot requeue gây tải, giảm concurrency/circuit-open trong phạm vi vận hành cho phép.

### Bước 2 — Phân loại bằng mẫu có kiểm chứng

Lấy mẫu eventIds, failure cause và payload metadata được bảo vệ. Kiểm schema, validation, DB/API status và event business state. Đừng suy tất cả lỗi là transient chỉ vì xảy ra cùng lúc.

### Bước 3 — Xác định mức độ lan truyền

- Chỉ một message/schema version hay mọi messages?
- Chỉ một tenant hay toàn hệ thống?
- Một instance hay mọi pods?
- Có publisher returns/confirm timeouts không?
- Có quorum unavailability/connection blocked/disk alarm không?

### Bước 4 — Chọn chiến lược từng nhóm

- **DATA:** dừng retry, sửa producer/consumer compatibility, quarantine và audit.
- **BUSINESS TERMINAL:** ghi quyết định từ chối; ACK/parking theo contract.
- **TRANSIENT:** giảm tải, chờ dependency khỏe, retry có backoff + budget.
- **UNKNOWN:** reconciliation và idempotency; không lặp tác động mù.
- **DUPLICATE:** xác minh marker, ACK khi đã xử lý.
- **OPERATIONAL BLOCKER:** sửa quyền/topology/config, không đổi classification message.

### Bước 5 — Replay có kiểm soát

Khi muốn replay DLQ:

1. Chọn đúng tập eventIds và business deadline.
2. Kiểm tra downstream đã sẵn sàng và code đã sửa.
3. Giữ logical `eventId`, thêm `replayAttemptId` riêng cho audit.
4. Publish với confirms + mandatory/returns checks; không ACK DLQ trước bằng chứng route phù hợp.
5. Dùng consumer idempotent vì confirm/ACK loss có thể tạo duplicate.
6. Tôn trọng aggregate ordering/version khi replay event cũ.
7. Theo dõi throughput, p99 latency, DLQ age và downstream saturation.

### Bước 6 — Đặt regression test cho nguyên nhân gốc

Nếu incident do malformed JSON bị requeue 30.000 lần, regression phải chứng minh **malformed bytes được reject no-requeue ngay cả khi listener không chạy**, không chỉ “JSON parser throw exception”.

## 18. Anti-pattern cần phát hiện trong code review

| Anti-pattern | Vì sao sai | Thay thế |
|---|---|---|
| `catch(Exception) { nack(true); }` | Retry mọi loại lỗi, dễ hot loop | Classify và bounded delay retry |
| `catch(Exception) { ack(); }` | Có thể xóa message chưa commit | ACK sau commit/durable handoff |
| Data error retry 100 lần | Bytes không tự sửa | Quarantine, fix producer/schema |
| Business reject được coi DB outage | Gây tải, sai domain | Terminal decision + audit |
| Payment timeout retry charge key mới | Double charge | Stable idempotency key + status query |
| `maxRetries` không có deadline | Retry lệnh hết hiệu lực | Deadline + maxAttempts + budget |
| Retry count chỉ ở RAM | Crash reset budget | Durable counter/appropriate broker mechanism |
| Dùng `x-death.count` làm số handler attempts | Không cùng khái niệm | App attempt state |
| Source DLX không có target binding | Discard khi reject | Declare/bind và test |
| Mọi error ném vào một DLQ chung | Khó triage và sai retention/security | Phân nhóm severity/service/tenant |
| Spring AUTO + fire-and-forget executor | ACK trước business commit | Async completion hoặc durable inbox |
| Spring retry mọi exception rồi `defaultRequeueRejected=true` | Có thể redelivery vô hạn sau exhaustion | Classifier + terminal routing |
| Republish retry rồi ACK source không confirm | Có thể mất transfer | Confirm/return check trước ACK |
| Quorum `basic.nack(true)` dựa delivery limit | 4.3+ không tăng failed-delivery count | Retry control riêng và đúng version |
| Coi 429 là lỗi dữ liệu | Không tôn trọng rate limiter | Backoff/Retry-After |
| Coi 409 luôn permanent | Có thể là optimistic conflict | Inspect domain/transaction contract |
| Coi 404 luôn transient | Nhiều 404 là resource không tồn tại vĩnh viễn | Có bằng chứng eventual consistency mới retry |
| Log raw stack traces chứa secrets | Rò rỉ dữ liệu | Redaction, structured errors |
| Purge DLQ để “sửa dashboard” | Xóa bằng chứng và dữ liệu | Triage/replay/archive có audit |

## 19. Bài tập và câu hỏi thực hành

### Bài A — Phân loại tình huống

Điền `TRANSIENT`, `PERMANENT_DATA`, `PERMANENT_BUSINESS`, `UNKNOWN` hoặc `DUPLICATE`:

1. DB trả `SQLTransientConnectionException` trước khi transaction bắt đầu.
2. JSON bị thiếu ngoặc đóng.
3. API thanh toán timeout sau khi gửi POST, không biết server đã charge chưa.
4. Message với eventId đã có trong bảng processed_events, hash trùng.
5. Đơn hàng đã SHIPPED, command CANCEL vĩnh viễn bị cấm.
6. Schema registry không truy cập được trong 10 giây.
7. Consumer nhận message có field tiền là chuỗi `"one dollar"`.
8. HTTP 409 từ optimistic locking khi version mới đã được commit.

**Đáp án gợi ý:** (1) TRANSIENT; (2) DATA; (3) UNKNOWN; (4) DUPLICATE; (5) BUSINESS; (6) TRANSIENT dependency; (7) DATA; (8) cần reload state: có thể retry transaction có điều kiện, không tự permanent.

### Bài B — Lỗi số lượng sản phẩm âm

Event `ReserveStock(quantity=-2)` vào consumer. Đây là malformed JSON, semantic validation hay business terminal? Nêu nguồn dữ liệu và contract cần kiểm để quyết định. Nếu correction đến qua một command mới, vì sao không nên retry bytes cũ?

### Bài C — basicAck, basicNack và basicReject

Cho ba cases:

- Success DB commit.
- Invalid schema phải đi DLQ.
- Downstream 503 và còn retry budget.

Chọn cách RabbitMQ ACK/reject, và chỉ ra vì sao `basicNack(requeue=true)` tức thì không phải delayed retry.

### Bài D — Unknown payment outcome

Viết sequence diagram khi charge thành công trên PSP nhưng response timeout. Thiết kế một idempotency key ổn định và API tra cứu kết quả. Nếu PSP không hỗ trợ idempotency và tra cứu, làm sao hạn chế double charge?

### Bài E — Backoff

`maxAttempts=4` gồm lần đầu, `d0=2s`, multiplier 2, `maxDelay=10s`. Tính ba delays cơ bản giữa các attempts: **2s, 4s, 8s**, trước jitter. Nếu business deadline còn 3 giây thì có nên hẹn retry tiếp 8 giây?

### Bài F — Java lab

Chạy `FailureClassificationLab` trên broker lab và ghi:

- Số lần E-TEMP được republish vào retry queue.
- Số lần E-TEMP handler được gọi.
- Hai eventIds trong parking DLQ.
- `x-death.reason` của parking events.
- Vì sao `x-death` trên message từ retry queue không bằng app retry attempts.
- Điều gì có thể xảy ra nếu publisher confirm timeout sau khi message đã vào retry queue nhưng trước khi source ACK?

### Bài G — Spring converter error

Một message invalid `content_encoding` fail trước khi listener vào method. Tại sao `try/catch InvalidPayloadException` trong listener không bắt được? Error handler nào phải được kiểm tra? Tại sao cần assert DLQ routing thay vì chỉ thấy exception log?

### Bài H — Business condition chưa chắc terminal

Khách yêu cầu ReserveStock, kho tạm không đủ nhưng nghiệp vụ là “pre-order giữ chỗ trong 48 giờ”. Đây có thực sự là `PERMANENT_BUSINESS` không? Thiết kế deadline, condition trigger hoặc scheduled workflow thay vì network retry vài giây.

### Bài I — Retry budget qua crash

Một transient event có maxAttempts=4. Consumer chạy hai lần rồi pod restart, biến `AtomicInteger` reset về 0. Giải thích cách lưu attempt durable và vì sao giới hạn broker `delivery-limit` không luôn đồng nghĩa số lần business method chạy.

### Bài J — Test data poison

Tạo malformed JSON và một hợp lệ sau đó. Test phải assert:

- Malformed không chiếm consumer mãi mãi.
- Malformed đi parking hoặc được audit terminal.
- Message hợp lệ được xử lý.
- Không có hot loop hoặc chặn toàn queue.
- Không mất message do DLX thiếu binding.

### Bài K — Khi nào cần trả thành công thay vì retry?

Một eventId lặp được nhận vì ACK mất, processed_events đã có dòng khớp hash. Vì sao handler nên **ACK sau khi kiểm chứng đã xử lý**, thay vì lại gọi payment API hoặc đưa vào DLQ?

### Bài L — Thiết kế ma trận riêng

Với service `inventory-reserver`, hãy lập 10 cases có các cột:

```text
ScenarioId | ErrorCode | FailureClass | RetryableNow |
MaxAttempts | Deadline | DelayPolicy | AckDisposition |
DLQDestination | Evidence | ExpectedBusinessEffect
```

Ít nhất hai cases phải là negative test phát hiện **data poison được retry** và **unknown side effect bị thực hiện hai lần**.

## 20. Checklist production trước khi bật retry

- [ ] Có taxonomy và error codes ổn định cho DATA, BUSINESS, TRANSIENT, UNKNOWN, DUPLICATE.
- [ ] Classification dựa trên **contract nguyên nhân và side effect**, không chỉ exception class hoặc HTTP status.
- [ ] Phân biệt schema invalid với schema registry/serializer dependency outage.
- [ ] Business terminal được ghi audit; không tự retry chỉ để hy vọng state đổi.
- [ ] Payment/external API timeout có idempotency key hoặc reconciliation.
- [ ] `eventId` ổn định xuyên publisher retries và consumer redeliveries.
- [ ] Có unique constraint + DB transaction để chống duplicate business effects.
- [ ] ACK sau business commit hoặc durable handoff, không ACK khi task còn trong RAM.
- [ ] Retry có maxAttempts, maxAge/deadline, backoff, jitter và budget.
- [ ] Tuân thủ rate limiter/Retry-After và áp circuit breaker khi outage diện rộng.
- [ ] Không `basicNack(requeue=true)` nóng vô hạn cho mọi exception.
- [ ] Có quyết định retry exhausted → parking/alert/triage thay vì vô hạn.
- [ ] Source queue có DLX phù hợp và DLQ có binding đúng; đã test no-binding.
- [ ] Biết default DLX at-most-once caveat và quorum at-least-once prerequisites nếu yêu cầu.
- [ ] Spring listener có chính sách cho lỗi converter **trước method invocation**.
- [ ] Spring Retry classifier loại permanent exceptions, xét nested causes.
- [ ] Đã xác minh `defaultRequeueRejected` và recoverer xử lý sau retry exhausted.
- [ ] Không nhầm `RepublishMessageRecoverer` với broker dead-lettering.
- [ ] Quorum 4.3+ sử dụng đúng hiểu biết `basic.reject`/`basic.nack` và delivery-limit.
- [ ] Retry queue/parking DLQ có retention, quota, metrics và quyền hạn phù hợp.
- [ ] Có audit với failureClass, eventId, attempt, deadline, sourceQueue và disposition.
- [ ] Metrics có labels bounded, logs/traces có redaction.
- [ ] Đã test crash sau business commit trước ACK và sau retry republish confirm trước source ACK.
- [ ] Không purge production DLQ hoặc xóa volume để “dọn retry”.
- [ ] Có runbook kiểm root cause và replay bằng publisher confirms/returns + idempotency.
- [ ] Có SLA cho triage và alert khi DLQ oldest age vượt giới hạn.
- [ ] Thực nghiệm gây lỗi chỉ chạy trên tài nguyên lab được sở hữu riêng.

## 21. Tổng kết và tài liệu tham khảo

**Sáu kết luận trọng tâm:**

1. **Không retry mọi exception.** Chỉ retry lỗi có khả năng hồi phục, action an toàn và còn budget/deadline. Retry malformed data hoặc terminal business decision chỉ tạo poison loop.
2. **Lỗi dữ liệu cần quarantine/sửa nguồn; lỗi nghiệp vụ terminal cần một kết quả domain/audit rõ ràng.** Không phải mọi nghiệp vụ từ chối đều cần DLQ, nhưng không được âm thầm bỏ bằng chứng quan trọng.
3. **Timeout sau side effect là UNKNOWN_OUTCOME.** Không retry mù request không idempotent; dùng idempotency key, lookup/reconciliation và nguồn bền.
4. **RabbitMQ chỉ hiểu ACK/NACK/reject và queue policy.** Classification là trách nhiệm ứng dụng; `requeue=true` có thể loop nóng, `requeue=false` chỉ đến DLQ nếu DLX/routing hoạt động.
5. **Retry cần kiểm soát end-to-end.** Backoff+jitter, budget, deadline, circuit breaker, publisher confirms khi republish, ACK đúng thời điểm và durable idempotency.
6. **Spring và RabbitMQ versions ảnh hưởng semantics.** Converter có thể fail trước listener; Spring retry/recoverer có default behavior riêng; quorum 4.3+ khác nhau giữa `basic.reject` và `basic.nack` khi requeue.

**Tài liệu chính thức để đối chiếu theo version:**

1. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, requeue, publisher outcomes.
2. [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, DLX policy/routing, `x-death`, at-most-once caveat.
3. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, RabbitMQ 4.3+ `basic.reject` vs `basic.nack`, delayed retry và at-least-once dead-lettering.
4. [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): TTL của message/retry queue và queue expiry.
5. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): overflow và tác động đến publish/retry.
6. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure, at-least-once, duplicate và recoverability.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel lifecycle, ACK thread safety, publisher confirms.
8. [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal exceptions và xử lý trước listener.
9. [Spring AMQP — Resilience and Recovering from Errors](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptor, classifier, recoverers và stateful/stateless retry.
10. [Spring AMQP — Message Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledge modes, `defaultRequeueRejected`, concurrency và prefetch.
11. [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, returns, republish confirmations.
12. [Spring Retry — Reference](https://docs.spring.io/spring-retry/reference/): retry policies, backoff và exception classification.

Phân loại lỗi đúng là bước đầu tiên để thiết kế retry an toàn: **TRANSIENT thì thử lại có giới hạn; DATA thì sửa nguồn và quarantine; BUSINESS terminal thì ghi quyết định; UNKNOWN thì đối soát; DUPLICATE thì xác minh và bỏ tác động lặp**. Khi ánh xạ những quyết định ấy vào RabbitMQ với DLX, publisher confirms, ACK đúng thời điểm và idempotency bền, hệ thống vừa phục hồi được khi hạ tầng chập chờn, vừa tránh làm trầm trọng lỗi dữ liệu hoặc lỗi nghiệp vụ không thể sửa chỉ bằng retry.
