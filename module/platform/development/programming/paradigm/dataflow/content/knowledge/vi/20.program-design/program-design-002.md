# Xác định kết quả quan sát được và bất biến cần giữ

Khi thiết kế một chương trình dataflow, ta thường bắt đầu bằng cách vẽ source, operator, queue, dependency và sink. Nhưng một graph chạy được chưa chắc đã đúng. Hai graph có thể dùng cùng dữ liệu và cùng phép biến đổi nhưng cho kết quả khác nhau khi record đến sai thứ tự, task retry, consumer chậm hoặc worker phục hồi sau sự cố.

Để thiết kế có thể kiểm chứng, cần xác định hai điều trước khi chọn operator hay runtime:

- **Kết quả quan sát được (observable behavior):** điều gì mà caller, downstream consumer, người vận hành hoặc hệ thống bên ngoài có thể nhìn thấy và dựa vào?
- **Bất biến (invariant):** thuộc tính nào phải luôn đúng trong mọi trạng thái hợp lệ, kể cả khi chạy đồng thời, retry, timeout hoặc recovery?

Ví dụ với pipeline xử lý thanh toán, output mong muốn có thể là mỗi payment đã xác nhận chỉ được ghi nhận một lần theo `paymentId`; tổng tiền trong ledger phải bằng tổng các giao dịch đã commit; một payment bị từ chối không được làm tăng doanh thu; và khi consumer chậm, pipeline không được tích lũy queue vô hạn.

Bài này thuộc chương **Thiết kế chương trình** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ xây hợp đồng hành vi trước khi triển khai graph: xác định input/output, state transition, safety/liveness, ordering, delivery semantics, backpressure, failure/recovery và cách kiểm thử bằng invariant.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả observable behavior ở ranh giới source, operator, API và sink.
2. Viết precondition, postcondition và invariant cho một dataflow pipeline.
3. Phân biệt safety property với liveness property.
4. Định nghĩa rõ ordering, duplicate, retry, timeout, cancellation và error semantics.
5. Xác định invariant xuyên suốt nhiều partition/worker thay vì chỉ kiểm tra từng operator riêng lẻ.
6. Thiết kế backpressure và giới hạn tài nguyên như một phần của hợp đồng.
7. Kiểm tra tính nhất quán giữa state, source offset và external side effect sau recovery.
8. Chuyển yêu cầu thành assertion, property-based test, model-based test và metric vận hành.

## 1. Bắt đầu từ kết quả có thể quan sát

Một chương trình thường có nhiều chi tiết nội bộ không cần xuất hiện trong hợp đồng. Ví dụ runtime có thể fuse `filter → map`, chạy một hay nhiều thread, dùng queue hay callback, nhưng consumer chỉ cần biết record hợp lệ được biến đổi ra sao và khi nào kết quả có thể được xem là hoàn tất.

Hãy mô tả hệ thống qua các ranh giới quan sát:

| Ranh giới | Điều cần xác định | Ví dụ |
| --- | --- | --- |
| **Input/source** | Record hợp lệ, timestamp, key, schema và nguồn phát | Payment có `paymentId`, `amount`, `currency`, `eventTime`. |
| **Operator** | Quy tắc biến đổi và state được cập nhật | Chỉ payment `AUTHORIZED` mới đi vào bước capture. |
| **Graph output** | Record nào được phát, bị loại hoặc chuyển nhánh | Payment bị từ chối phát rejection event. |
| **External sink** | Effect nào được commit và có thể nhìn thấy | Ledger ghi một entry theo `paymentId`. |
| **Control plane** | Completion, failure, cancellation và checkpoint | Job báo complete khi mọi partition đã drain. |
| **Operations** | Metric, log, trace và trạng thái overload | Queue depth, retry count, processing lag. |

### Observable behavior không đồng nghĩa với implementation

Một hợp đồng tốt mô tả điều consumer có quyền dựa vào, không khóa hệ thống vào một cấu trúc nội bộ không cần thiết.

Ví dụ:

- Hợp đồng: mọi payment có cùng `paymentId` được xử lý idempotently.
- Implementation có thể: keyed state, database unique constraint, transactional upsert hoặc deduplication store.
- Hợp đồng: output của một account giữ đúng thứ tự sequence.
- Implementation có thể: partition theo account, sequence check hoặc reorder buffer.

Nếu hợp đồng chỉ yêu cầu kết quả cuối cùng, không nên vô tình hứa rằng output luôn phát theo thứ tự input toàn cục. Nếu consumer cần ordering, phải nêu rõ phạm vi ordering: per key, per partition hay toàn graph.

### Phân loại output

Một pipeline thường có nhiều loại output khác nhau:

| Output | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Business result** | Kết quả nghiệp vụ đã được chấp nhận | `PaymentCaptured`. |
| **Rejected/filtered** | Input không thỏa điều kiện | `PaymentRejected` hoặc side output. |
| **Progress/intermediate** | Kết quả tạm thời, chưa final | Early window aggregate, progress event. |
| **Control signal** | Điều khiển lifecycle | Watermark, barrier, completion, cancellation. |
| **Operational signal** | Phục vụ quan sát | Retry metric, lag, error log. |

Không nên trộn progress snapshot với business result final nếu consumer không thể phân biệt chúng. Mỗi loại cần schema hoặc metadata chỉ rõ trạng thái và semantics.

## 2. Viết hợp đồng bằng precondition, postcondition và invariant

Có thể mô tả một operator bằng ba nhóm điều kiện:

- **Precondition:** điều kiện input/state phải thỏa trước khi operator chạy.
- **Postcondition:** điều gì phải đúng sau khi operator hoàn tất thành công.
- **Invariant:** điều gì phải đúng trước và sau mọi transition hợp lệ.

Ví dụ operator capture payment:

```text
Precondition:
  paymentId is present
  amount > 0
  currency is supported
  current status == AUTHORIZED

Postcondition on success:
  status == CAPTURED
  exactly one ledger effect exists for paymentId
  captured amount == authorized amount

Invariant:
  CAPTURED payment is never captured again
  ledger amount equals sum of committed captures
  rejected payment does not change captured total
```

Precondition giúp xác định input validation; postcondition mô tả kết quả của một lần xử lý; invariant bảo vệ toàn bộ lifecycle dù transition được gọi nhiều lần.

### Invariant cần viết có thể kiểm tra

Tránh câu chung chung như “dữ liệu phải chính xác” hoặc “pipeline phải ổn định”. Hãy chuyển chúng thành mệnh đề có thể assert:

- `count(ledger entries by paymentId) <= 1`.
- `capturedAmount <= authorizedAmount`.
- `queueDepth <= configuredCapacity`.
- `nextOffset` luôn lớn hơn hoặc bằng offset tiếp theo chưa được commit.
- Mỗi output final tham chiếu đúng một input version/checkpoint đã hoàn tất.

Một invariant có thể được kiểm tra ở unit test, integration test, database constraint hoặc metric. Chọn nơi kiểm tra gần nhất với nơi invariant có thể bị phá vỡ.

## 3. Safety và liveness

Hai nhóm thuộc tính giúp mô tả một chương trình chạy đúng trong cả trạng thái bình thường lẫn khi có sự cố.

### Safety: điều xấu không bao giờ xảy ra

Safety property nói rằng hệ thống không được đi vào trạng thái vi phạm. Ví dụ:

- Không ghi nhận một payment đã capture hai lần.
- Không phát output cho record chưa vượt qua validation.
- Không làm mất thứ tự sequence trong cùng account nếu hợp đồng yêu cầu ordering.
- Không để queue vượt capacity đã cấu hình.
- Không commit sink transaction của checkpoint chưa complete.

Một vi phạm safety có thể được chứng minh bằng một execution trace hữu hạn: chỉ cần tìm được một chuỗi transition dẫn tới trạng thái sai.

### Liveness: điều tốt cuối cùng phải xảy ra

Liveness nói rằng một tiến trình hợp lệ cuối cùng phải tiến triển, ví dụ:

- Một record hợp lệ cuối cùng được xử lý hoặc chuyển sang trạng thái lỗi rõ ràng.
- Một checkpoint được hoàn tất hoặc bị abort trong timeout đã định nghĩa.
- Một consumer tiếp tục nhận dữ liệu khi downstream đã có capacity.
- Một job batch cuối cùng phát completion sau khi input đóng và mọi task đã drain.

Liveness luôn cần giả định môi trường: worker được scheduler cấp thời gian, network cuối cùng phục hồi, dependency không lỗi vĩnh viễn và retry policy còn ngân sách. Nếu không nêu giả định, câu “mọi record cuối cùng được xử lý” có thể không thể bảo đảm.

### Bảng ví dụ

| Yêu cầu | Loại | Cách kiểm chứng |
| --- | --- | --- |
| Một payment không bị capture hai lần | Safety | Unique constraint/idempotency test. |
| Record hợp lệ cuối cùng được xử lý khi dependency phục hồi | Liveness | Integration test có retry và fault recovery. |
| Queue không vượt 1.000 record | Safety | Stress test và assertion trên queue capacity. |
| Job kết thúc sau khi input đóng và queue drain | Liveness | Completion test với nguồn finite. |
| Checkpoint không restore từ snapshot dở | Safety | Failure injection khi đang upload. |

### Timeout là kết quả có ý nghĩa

Nếu một yêu cầu không thể hoàn tất trong deadline, pipeline nên phát/ghi nhận trạng thái `TIMED_OUT` hoặc `DEADLINE_EXCEEDED`. Không nên biến timeout thành success rỗng, vì consumer sẽ không phân biệt được “không có kết quả” với “chưa có kết quả do lỗi”.

## 4. Invariant cục bộ và invariant toàn graph

Một operator có thể đúng khi xét riêng nhưng toàn graph vẫn sai do ordering, concurrency hoặc boundary giữa state và side effect.

### Invariant cục bộ

Invariant cục bộ chỉ phụ thuộc state của một operator hoặc một partition:

- Bộ đếm không âm.
- Mỗi record sau validation có schema hợp lệ.
- Window state chỉ nhận event thuộc window theo event time.
- Queue của operator không vượt capacity.

### Invariant xuyên operator

Invariant xuyên graph liên hệ nhiều node hoặc nhiều hệ thống:

- Mọi debit đã commit phải có credit tương ứng trong ledger kép.
- Source offset và operator state phải mô tả cùng một checkpoint cut.
- Mọi record phát ra từ join phải có đủ hai phía match theo semantics.
- Sink chỉ commit output tương ứng với checkpoint hoàn tất.

- Tổng output cuối bằng tổng input hợp lệ sau khi áp dụng quy tắc filter/transform.

```mermaid
flowchart LR
    S["Source + offset"] --> V["Validate"]
    V --> T["Transform / keyed state"]
    T --> A["Aggregate"]
    A --> K["Transactional sink"]
    I1["Invariant: valid input only"] -.-> V
    I2["Invariant: state and offset align"] -.-> T
    I3["Invariant: aggregate conservation"] -.-> A
    I4["Invariant: commit follows checkpoint"] -.-> K
```

Các invariant toàn graph thường cần integration test hoặc end-to-end test. Unit test từng operator không thể chứng minh offset, state và sink transaction luôn đồng bộ khi worker crash.

### Conservation invariant

Với pipeline chỉ lọc và biến đổi số lượng, có thể định nghĩa quan hệ bảo toàn:

```text
input_count
  = accepted_count
  + rejected_count
  + pending_count
```

Tại thời điểm job đã drain, `pending_count = 0`. Nếu có retry/duplicate, phải định nghĩa count theo event identity hoặc logical record, không đếm số lần callback được gọi.

Với tổng tiền:

```text
accepted_amount
  = committed_amount
  + rejected_amount
  + pending_amount
```

Phương trình này chỉ đúng nếu mọi nhánh dùng cùng đơn vị tiền, rounding rule và trạng thái commit. Không cộng amount của nhiều currency trực tiếp nếu chưa quy đổi theo một rate/version được xác định.

## 5. Mô hình trạng thái và transition hợp lệ

Invariant trở nên dễ kiểm tra khi state machine được định nghĩa rõ. Thay vì để status là một string tùy ý, liệt kê các trạng thái hợp lệ và transition được phép.

Ví dụ lifecycle payment:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATED: schema and business rules pass
    RECEIVED --> REJECTED: invalid input
    VALIDATED --> AUTHORIZED: authorization succeeds
    VALIDATED --> REJECTED: authorization denied
    AUTHORIZED --> CAPTURED: capture committed
    AUTHORIZED --> EXPIRED: authorization expires
    CAPTURED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

Các transition như `REJECTED → CAPTURED` hoặc `CAPTURED → AUTHORIZED` không hợp lệ trong mô hình này. Nếu nghiệp vụ cho phép refund, chargeback hoặc retry authorization, cần bổ sung trạng thái/transition riêng thay vì tái sử dụng trạng thái cũ với ý nghĩa mơ hồ.

### State transition contract

Một transition có thể mô tả:

```text
transition(currentState, command) ->
    Accepted(nextState, events)
  | Rejected(reason)
  | RetryableFailure(reason)
  | PermanentFailure(reason)
```

- `Accepted`: command hợp lệ và tạo state mới cùng domain event.
- `Rejected`: command không hợp lệ theo business rule; không thay đổi state.
- `RetryableFailure`: dependency tạm thời lỗi; retry theo policy.
- `PermanentFailure`: lỗi không thể giải quyết bằng retry tự động.

Không nên trả cùng một `false` cho tất cả trường hợp vì caller cần quyết định retry, thông báo người dùng hay đưa record vào dead-letter queue.

### Immutable state và version

State token bất biến giúp transition dễ replay và so sánh:

```java
record AccountState(String accountId, long version, long balance) {}
record Deposit(String transactionId, long amount) {}
```

Khi cập nhật, kiểm tra version hiện tại và tạo state mới với `version + 1`. Version giúp phát hiện stale update, optimistic concurrency conflict và duplicate command. Nếu hai worker cùng đọc version 7 rồi ghi version 8, chỉ một update nên commit; update còn lại phải retry hoặc merge theo quy tắc được định nghĩa.

## 6. Ordering, concurrency và determinism

Một dataflow graph có thể chạy nhiều record song song. Vì vậy, thứ tự operator nhận input không nhất thiết là thứ tự sink phát output. Trước khi chọn concurrency model, hãy xác định ordering contract.

### Các phạm vi ordering

| Phạm vi | Cam kết | Ví dụ |
| --- | --- | --- |
| **Global order** | Toàn bộ output theo một thứ tự xác định | Một log sequence duy nhất. |
| **Per-partition order** | Thứ tự giữ trong từng partition | Offset của từng source partition. |
| **Per-key order** | Thứ tự giữ cho cùng key; key khác có thể song song | Các lệnh của cùng `accountId`. |
| **Unordered** | Không cam kết thứ tự; consumer phải dùng key/version nếu cần | Enrichment độc lập cho nhiều customer. |

Global ordering thường đòi hỏi coordination hoặc một điểm tuần tự hóa, làm giảm parallelism. Nếu nghiệp vụ chỉ cần thứ tự per-account, partition theo `accountId` có thể cho phép các account xử lý song song mà vẫn giữ thứ tự trong mỗi account.

### Race condition và lost update

Giả sử hai event cùng cập nhật balance:

```text
Initial balance = 100
Worker A reads 100, adds 20 -> 120
Worker B reads 100, subtracts 10 -> 90
A writes 120
B writes 90
```

Kết quả cuối `90` đã làm mất cập nhật `+20`. Invariant balance phải phản ánh cả hai transaction không được bảo vệ chỉ bằng việc mỗi operator chạy đúng riêng lẻ. Cần serialize theo key, atomic update, transaction hoặc optimistic version check.

### Determinism

Một phép xử lý deterministic tạo cùng kết quả logic khi nhận cùng input, state và configuration. Determinism hỗ trợ replay, debugging và kiểm thử. Các nguồn nondeterminism thường gặp:

- Đọc đồng hồ hệ thống bên trong operator thay vì dùng event timestamp làm input.
- Dùng random value không được seed/ghi nhận.
- Dựa vào iteration order của unordered collection.
- Merge kết quả floating-point theo thứ tự thay đổi.
- Side effect tới hệ thống ngoài không có transaction/idempotency.

Nếu một giá trị ảnh hưởng output, hãy đưa nó thành input tường minh hoặc ghi nhận nó trong event/state để replay có thể tái tạo cùng quyết định.

### Commutativity và parallel execution

Hai transition có thể chạy song song an toàn nếu chúng độc lập hoặc có phép merge giao hoán/kết hợp theo semantics. `sum` trên integer không overflow có thể merge theo nhiều thứ tự; phép nối chuỗi có thứ tự, cập nhật balance mutable hoặc aggregate floating-point có thể khác kết quả theo thứ tự thực thi.

Không nên dùng nhãn “thread-safe” để thay thế phân tích semantics. Một collection thread-safe vẫn có thể cho kết quả nghiệp vụ sai nếu hai transition hợp lệ bị áp dụng theo thứ tự không được phép.

## 7. Delivery semantics, duplicate và retry

Trong hệ thống phân tán, một record có thể được gửi lại nếu acknowledgement bị mất hoặc task được khôi phục từ checkpoint. Vì vậy, thiết kế phải nói rõ output có thể duplicate hay không và nơi nào chịu trách nhiệm deduplicate.

### Delivery semantics

| Semantics | Ý nghĩa quan sát được | Điều consumer cần biết |
| --- | --- | --- |
| **At-most-once** | Một record có thể bị bỏ nếu lỗi xảy ra ở ranh giới không retry | Chấp nhận khả năng mất theo hợp đồng. |
| **At-least-once** | Record cuối cùng được giao lại khi cần nhưng có thể xuất hiện nhiều lần | Consumer phải idempotent hoặc deduplicate. |
| **Exactly-once effect** | Effect được quan sát như thể chỉ áp dụng một lần trong phạm vi cam kết | Source/state/sink cần phối hợp transaction, checkpoint hoặc idempotency. |

Exactly-once effect không có nghĩa callback không bao giờ chạy lại. Task có thể thực thi lại; điều cần bảo đảm là duplicate execution không tạo duplicate business effect.

### Event identity và idempotency

Mỗi event có thể mang `eventId` duy nhất. Consumer lưu ID đã áp dụng hoặc dùng unique constraint/upsert theo ID:

```text
if eventId already committed:
    return previous result
else:
    apply state transition
    persist eventId and effect atomically
```

Nếu lưu event ID và cập nhật business state trong hai transaction độc lập, crash giữa hai bước vẫn có thể gây duplicate hoặc mất effect. Dedup marker và state update cần atomic hoặc được bảo vệ bởi transaction/outbox protocol.

### Retry policy là một phần của hợp đồng

Retry cần quy định:

- Loại lỗi nào được retry (timeout, network reset, rate limit).
- Loại lỗi nào không retry (schema invalid, business rejection, permission denied).
- Số lần retry tối đa và tổng deadline.
- Backoff, jitter và giới hạn retry đồng thời.
- Event nào được đưa vào dead-letter/quarantine sau khi hết retry.
- Retry có giữ ordering per key hay có thể vượt qua event đang lỗi.


Retry vô hạn có thể giữ partition bị kẹt và chặn mọi event sau nó. Nếu cho phép skip hoặc dead-letter, cần nói rõ consumer có thể quan sát gap sequence hay không.

## 8. Backpressure và resource invariant

Backpressure không chỉ là một tính năng hiệu năng. Nó bảo vệ invariant về bộ nhớ, queue, số request đồng thời và khả năng phản hồi của pipeline.

Nếu producer phát nhanh hơn consumer trong thời gian dài, queue không giới hạn sẽ tăng cho tới khi hết memory hoặc latency vượt SLA. Một hợp đồng tốt đặt giới hạn và xác định producer/consumer phải phản ứng ra sao khi đạt giới hạn.

### Resource invariant

Ví dụ:

```text
queueDepth <= queueCapacity
inFlightRequests <= maxConcurrentRequests
bufferedBytes <= maxBufferedBytes
processingTime(record) <= recordDeadline
```

Giới hạn phải áp dụng xuyên suốt các buffer liên quan. Giới hạn mỗi queue riêng lẻ không bảo đảm tổng memory bounded nếu một pipeline có hàng trăm queue và mỗi queue đều được phép đầy.

### Chính sách khi đầy

| Chính sách | Hành vi | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Wait/request less** | Tạm dừng nhận thêm và chờ demand/capacity | Reactive Streams hoặc bounded channel | Có thể tăng latency và tạo head-of-line blocking. |
| **Reject/error** | Từ chối input mới với lỗi overload rõ ràng | API cần phản hồi nhanh, caller có thể retry | Caller phải hiểu retry-after/deadline. |
| **Drop newest/oldest** | Bỏ record theo policy | Telemetry hoặc dữ liệu best-effort | Chỉ dùng khi mất dữ liệu được cho phép rõ ràng. |
| **Coalesce** | Gộp nhiều update thành giá trị mới nhất | Snapshot state, metrics gauge | Không phù hợp event ledger cần giữ mọi event. |
| **Spill/persist** | Ghi buffer xuống storage | Batch lớn, cần giữ record | Tăng disk I/O và yêu cầu cleanup/recovery. |

Không có policy chung cho mọi loại data. Với thanh toán, drop không hợp lệ; với telemetry gauge, coalesce có thể chấp nhận được. Observable contract phải nêu rõ record nào có thể bị reject/drop và cách consumer nhận biết.

### Demand trong Reactive Streams

Reactive Streams biểu diễn demand bằng `request(n)`: subscriber cho publisher biết có thể nhận thêm tối đa bao nhiêu phần tử theo giao thức. Publisher không được phát vượt demand. Tuy nhiên, demand không tự giới hạn mọi memory trong hệ thống; operator có thể có prefetch buffer, async in-flight request hoặc queue nội bộ, nên cần resource budget tổng thể.

### Backpressure và fairness

Một consumer chậm không nên làm một tenant chiếm toàn bộ queue/buffer của hệ thống. Có thể cần quota per-key/tenant, fair scheduling, weighted queue hoặc admission control. Các chính sách này phải giữ invariant rằng một luồng không vượt resource budget đã cấp.

## 9. Failure, cancellation và recovery semantics

Một chương trình cần định nghĩa trạng thái quan sát được khi operator, worker, network hoặc sink lỗi.

### Phân loại lỗi

| Loại lỗi | Ví dụ | Hành vi thường gặp |
| --- | --- | --- |
| **Validation/business rejection** | Amount âm, currency không hỗ trợ | Reject/side output; không retry tự động. |
| **Transient infrastructure** | Network timeout, rate limit, worker restart | Retry có backoff và deadline. |
| **Permanent dependency** | Credential sai, schema incompatible | Fail rõ ràng hoặc quarantine; cần can thiệp. |
| **Poison record** | Một record luôn làm parser/operator crash | Cách ly record, ghi error context và tiếp tục nếu policy cho phép. |
| **Process/task failure** | Worker chết giữa lúc update state | Restore checkpoint và replay theo semantics. |

Không nên gom mọi lỗi vào một nhánh `onErrorContinue` hoặc retry vô hạn. Cần phân biệt lỗi record, lỗi operator, lỗi task và lỗi toàn job vì phạm vi recovery khác nhau.

### Cancellation contract

Khi caller hủy một computation, cần định nghĩa:

- Có ngừng nhận input mới ngay không?
- Các task đang chạy có được interrupt/cancel không?
- Request I/O in-flight có được hủy ở dependency không?
- State/transaction đang mở được commit hay rollback?
- Có phát completion/cancelled signal và giải phóng buffer không?


Cancellation thường mang tính cooperative. Một task không kiểm tra cancellation hoặc một API blocking không hỗ trợ interrupt có thể tiếp tục chạy sau khi caller đã hủy. Vì vậy, cần deadline và cancellation propagation xuyên graph.

### Recovery contract

Sau khi restore checkpoint, pipeline phải khôi phục đồng bộ:

- Source offsets/sequence đã chụp.
- Operator/keyed state.
- Channel/in-flight records nếu checkpoint mode yêu cầu.
- Timer, watermark và window state.
- Sink transaction hoặc idempotency metadata.


Một invariant quan trọng là source position và operator state phải mô tả cùng consistent cut. Nếu offset tiến trước state, record có thể mất; nếu state tiến trước offset, record có thể bị áp dụng lại. Sink commit cần gắn với checkpoint hoặc idempotent để replay không nhân đôi effect.

## 10. Error output và dead-letter contract

Nếu một record không thể xử lý, consumer cần biết record nào lỗi, lỗi ở bước nào và có thể retry hay không. Một error envelope có thể gồm:

```text
ProcessingError(
    eventId,
    stageId,
    errorCode,
    retryable,
    attempt,
    occurredAt,
    correlationId,
    originalPayloadReference
)
```

Không nhất thiết copy toàn bộ payload vào log hoặc dead-letter store; có thể lưu reference có quyền truy cập và retention phù hợp. Cần tránh ghi secret hoặc dữ liệu nhạy cảm vào error message.

### Error side output

Một graph có thể tách hai nhánh:

```mermaid
flowchart LR
    I["Input event"] --> V["Validate / process"]
    V -->|"Accepted"| O["Business output"]
    V -->|"Rejected / failed"| E["Error side output"]
    E --> D["DLQ / quarantine"]
```

Error side output phải có semantics riêng: record được retry bao nhiêu lần, DLQ có ordering không, ai được phép replay, replay có dùng cùng event ID không và replay có thể tạo side effect trùng không.

## 11. Ví dụ xuyên suốt: payment pipeline với invariant tường minh

Xét pipeline nhận lệnh capture payment. Mỗi payment đã được authorize trước đó. Pipeline phải bảo đảm một payment chỉ tạo tối đa một ledger entry, amount capture khớp amount được authorize và duplicate command không tạo effect mới.

```mermaid
flowchart LR
    S["Payment command"] --> V["Validate event and amount"]
    V --> K["Key by paymentId"]
    K --> T["State transition"]
    T -->|"Accepted"| L["Atomic ledger write"]
    T -->|"Rejected"| E["Rejection output"]
    L --> O["Capture result"]
```

### Hợp đồng của pipeline

**Input:** `eventId`, `paymentId`, `amount`, `currency` và metadata nguồn.

**Preconditions:** event ID duy nhất theo request; payment tồn tại ở trạng thái `AUTHORIZED`; amount dương và bằng số tiền đã authorize; currency khớp.

**Postconditions khi thành công:** payment chuyển sang `CAPTURED`; ledger có đúng một entry cho `paymentId`; output chứa cùng `eventId` và kết quả commit.

**Invariants:**

- Số ledger entry theo `paymentId` không vượt quá một.
- Payment `CAPTURED` không thể capture lần nữa.
- `capturedAmount == authorizedAmount`.
- Duplicate `eventId` trả lại kết quả đã ghi nhận, không tạo ledger entry mới.
- Rejection không làm thay đổi captured total.

### State machine Java 17

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class PaymentInvariantDemo {
    enum Status { AUTHORIZED, CAPTURED }
    enum Outcome { CAPTURED, REJECTED, DUPLICATE, CONFLICT }

    record PaymentState(Status status, long authorizedAmount, long capturedAmount, String currency) {}
    record CaptureCommand(String eventId, String paymentId, long amount, String currency) {}
    record LedgerEntry(String paymentId, String eventId, long amount, String currency) {}
    record Result(Outcome outcome, String reason, LedgerEntry entry) {}

    private final Map<String, PaymentState> payments = new HashMap<>();
    private final Map<String, LedgerEntry> ledgerByPayment = new HashMap<>();
    private final Map<String, Result> resultByEvent = new HashMap<>();
    private final Map<String, CaptureCommand> commandByEvent = new HashMap<>();

    public synchronized void authorize(String paymentId, long amount, String currency) {
        if (amount <= 0 || payments.containsKey(paymentId) || currency == null) {
            throw new IllegalArgumentException("invalid or existing payment");
        }
        payments.put(paymentId, new PaymentState(Status.AUTHORIZED, amount, 0, currency));
    }

    public synchronized Result capture(CaptureCommand command) {
        Objects.requireNonNull(command);
        Objects.requireNonNull(command.eventId());
        Result previous = resultByEvent.get(command.eventId());
        if (previous != null) {
            if (!command.equals(commandByEvent.get(command.eventId()))) {
                return new Result(Outcome.CONFLICT, "idempotency key reused with different payload", null);
            }
            return new Result(Outcome.DUPLICATE,
                    "replay of previous outcome: " + previous.outcome(), previous.entry());
        }

        PaymentState current = payments.get(command.paymentId());
        if (command.amount() <= 0 || current == null
                || current.status() != Status.AUTHORIZED
                || command.amount() != current.authorizedAmount()
                || !Objects.equals(command.currency(), current.currency())) {
            Result rejected = new Result(Outcome.REJECTED, "precondition failed", null);
            commandByEvent.put(command.eventId(), command);
            resultByEvent.put(command.eventId(), rejected);
            return rejected;
        }

        if (ledgerByPayment.containsKey(command.paymentId())) {
            Result rejected = new Result(Outcome.REJECTED, "already captured", null);
            commandByEvent.put(command.eventId(), command);
            resultByEvent.put(command.eventId(), rejected);
            return rejected;
        }

        LedgerEntry entry = new LedgerEntry(command.paymentId(), command.eventId(),
                command.amount(), command.currency());
        ledgerByPayment.put(command.paymentId(), entry);
        payments.put(command.paymentId(), new PaymentState(
                Status.CAPTURED, current.authorizedAmount(), command.amount(), current.currency()));

        Result accepted = new Result(Outcome.CAPTURED, "committed", entry);
        commandByEvent.put(command.eventId(), command);
        resultByEvent.put(command.eventId(), accepted);
        return accepted;
    }

    public synchronized void assertInvariants() {
        for (Map.Entry<String, PaymentState> item : payments.entrySet()) {
            PaymentState state = item.getValue();
            LedgerEntry entry = ledgerByPayment.get(item.getKey());
            if (state.status() == Status.CAPTURED) {
                if (entry == null || state.capturedAmount() != state.authorizedAmount()
                        || entry.amount() != state.authorizedAmount()) {
                    throw new IllegalStateException("captured payment invariant violated");
                }
            } else if (entry != null) {
                throw new IllegalStateException("non-captured payment has ledger entry");
            }
        }
    }

    public static void main(String[] args) {
        PaymentInvariantDemo demo = new PaymentInvariantDemo();
        demo.authorize("P-100", 500, "VND");
        CaptureCommand command = new CaptureCommand("E-1", "P-100", 500, "VND");
        System.out.println(demo.capture(command));
        System.out.println(demo.capture(command)); // duplicate: no second ledger effect
        demo.assertInvariants();
    }
}
```

`synchronized` chỉ làm ví dụ an toàn trong một JVM. Trong hệ phân tán, state transition, unique ledger key và idempotency result cần được ghi atomically bằng transaction hoặc compare-and-set/version check. Nếu lưu ledger và `resultByEvent` riêng rẽ, crash giữa hai lần ghi vẫn có thể làm retry không nhận ra effect trước đó.

Một production contract cũng cần lưu fingerprint của request theo `eventId`; nếu cùng ID được gửi lại với payload khác, phải trả conflict thay vì trả kết quả cũ một cách im lặng.

## 12. Kiểm thử invariant thay vì chỉ kiểm tra ví dụ

Một unit test thường kiểm tra một input cụ thể và output mong đợi. Cách đó cần thiết nhưng chưa đủ cho dataflow có nhiều record, concurrency và failure. Nên kiểm tra invariant qua nhiều chuỗi event và nhiều cách sắp lịch.

### Unit test theo operator contract

Mỗi operator nên có test cho:

- Input hợp lệ và output đúng schema/value.
- Input không hợp lệ và error/rejection rõ ràng.
- State transition hợp lệ và transition bị cấm.
- Boundary values: rỗng, 0, số lớn, null/optional, timestamp biên.
- Duplicate input và retry cùng event ID.
- Overflow, timeout và cancellation theo hợp đồng.


### Property-based testing

Property-based test sinh nhiều input thay vì chỉ dùng một vài fixture. Ví dụ với pipeline sum:

```text
For every generated list of valid amounts:
  pipelineSum(events) == referenceSum(events)
  committedCount == numberOfAcceptedUniqueEventIds
  queueDepth never exceeds capacity
```

Có thể sinh event duplicate, event sai schema, amount âm và thứ tự ngẫu nhiên để kiểm tra invariant. Khi test fail, framework thường shrink input để tìm chuỗi nhỏ nhất làm lộ lỗi.

### Model-based testing

Nếu có state machine, tạo một model đơn giản chạy tuần tự làm oracle. Sau đó gửi cùng command vào implementation dataflow song song và so sánh state/output quan sát được. Với mỗi command, kiểm tra implementation vẫn tương đương model theo semantics đã định nghĩa.

### Metamorphic testing

Một số phép biến đổi input không nên thay đổi kết quả:

- Thêm duplicate event có cùng idempotency key không làm tăng ledger total.
- Chia input thành batch khác nhau không làm đổi aggregate cuối nếu phép aggregate associative theo semantics.
- Thay đổi thứ tự event của các key độc lập không làm đổi kết quả cuối.
- Chạy lại từ checkpoint và replay cùng suffix không làm duplicate committed effect.


Metamorphic property rất hữu ích khi không dễ viết expected output cho dataset lớn.

## 13. Kiểm thử concurrency và failure injection

Invariant thường bị phá vỡ ở interleaving giữa nhiều task. Hãy chủ động tạo các tình huống cạnh tranh:

| Kịch bản | Invariant cần kiểm tra |
| --- | --- |
| Hai worker cùng capture một `paymentId` | Chỉ một ledger entry được commit. |
| Cùng event được deliver đồng thời hai lần | Một effect; lần sau nhận kết quả idempotent/duplicate. |
| Event sequence 12 đến trước 11 trên cùng key | Ordering policy được giữ hoặc event 11 bị từ chối theo contract. |
| Consumer dừng đọc trong một khoảng thời gian | Queue/buffer không vượt resource budget. |
| Worker crash sau state update nhưng trước offset commit | Restore không mất hoặc áp dụng trùng record. |
| Sink timeout sau khi đã commit nhưng ACK bị mất | Retry không tạo side effect thứ hai. |
| Checkpoint timeout khi một input channel chậm | Checkpoint abort/retry theo policy; state vẫn nhất quán. |
| Cancel khi async request đang in-flight | Request được cancel hoặc kết quả muộn bị bỏ theo contract. |

### Deterministic scheduler

Trong unit/integration test, nếu có thể điều khiển executor/scheduler, hãy chạy các interleaving quan trọng theo thứ tự định trước. Ví dụ tạm dừng worker A sau khi đọc version, cho worker B commit trước, rồi tiếp tục A để xác minh optimistic concurrency conflict được phát hiện.

### Fault injection

Có thể inject lỗi tại ranh giới:

- Trước/sau khi ghi state.
- Trước/sau khi ghi idempotency marker.
- Trước/sau khi sink commit.
- Khi queue đầy hoặc network timeout.
- Khi checkpoint barrier đi qua graph.
- Trong lúc restore serializer/state version.


Điều cần kiểm tra là trạng thái quan sát được sau recovery, không chỉ việc process khởi động lại thành công.

## 14. Observability: đo invariant trong vận hành

Một số invariant có thể được theo dõi bằng metric hoặc alert:

| Metric | Invariant/behavior quan sát |
| --- | --- |
| `accepted_events_total` | Số event được chấp nhận theo contract. |
| `rejected_events_total{reason}` | Input bị từ chối theo nhóm lý do hữu hạn. |
| `duplicate_events_total` | Tỷ lệ duplicate/replay được nhận diện. |
| `committed_effects_total` | Số business effect đã commit. |
| `queue_depth{operator}` | Queue depth không vượt capacity. |
| `in_flight_requests{operator}` | Số request đang chạy không vượt concurrency limit. |
| `processing_lag_seconds{source}` | Độ trễ xử lý so với source/event time theo định nghĩa. |
| `state_version_conflicts_total{operator}` | Số lần update stale version bị từ chối/retry. |
| `checkpoint_failures_total{reason}` | Checkpoint lỗi theo nhóm nguyên nhân. |
| `dead_letter_events_total{stage}` | Số event chuyển sang quarantine/DLQ. |

Metric là tín hiệu thống kê, không thay thế constraint cứng. Ví dụ `duplicate_events_total` tăng không nhất thiết là vi phạm nếu hệ thống chủ đích at-least-once và deduplicate thành công. Ngược lại, invariant “không có hai ledger entry cùng payment ID” nên được bảo vệ bằng unique constraint/transaction ở nơi commit.

### Log và trace

Log/trace nên mang correlation ID, event ID, key đã được pseudonymize khi cần, operator/stage ID, attempt và checkpoint/version. Không đưa payload nhạy cảm hoặc high-cardinality ID vào metric label. Trace có thể nối source receive → operator transition → sink commit để giải thích một output đến từ input nào.

## 15. Checklist thiết kế trước khi triển khai

Trước khi chuyển một yêu cầu nghiệp vụ thành dataflow graph, hãy trả lời các câu hỏi sau:

### Input và output

- Input schema, key, event ID và timestamp là gì?
- Input nào hợp lệ, input nào bị reject hoặc quarantine?
- Output là business event, snapshot tạm thời, delta hay control signal?
- Consumer được phép giả định ordering ở phạm vi nào?
- Output final được xác định bằng điều kiện nào?

### State và invariant

- State nào được giữ theo key/partition/operator?
- Transition hợp lệ và transition bị cấm là gì?
- Invariant cục bộ và xuyên graph nào phải luôn đúng?
- Có conservation equation nào để đối chiếu input/output không?
- State version, deduplication key và ownership được xác định ra sao?

### Concurrency và delivery

- Các event nào có thể chạy song song; event nào phải serialize theo key?
- Delivery là at-most-once, at-least-once hay exactly-once effect trong phạm vi nào?
- Retry có thể làm callback chạy lại không; sink có idempotent không?
- Duplicate, out-of-order và stale update được xử lý thế nào?

### Resource và lifecycle

- Queue, buffer, in-flight request và state có giới hạn nào?
- Backpressure khi downstream chậm được truyền về đâu?
- Cancellation, deadline, timeout và shutdown có semantics gì?
- Checkpoint ghi source position, state, timer và channel data ra sao?
- Sau recovery, invariant nào được kiểm tra trước khi resume output?

### Vận hành và kiểm chứng

- Có unit/property/model-based test nào cho invariant?
- Có failure injection cho các ranh giới commit/replay không?
- Metric/alert nào phát hiện invariant có nguy cơ bị phá vỡ?
- Có correlation ID để truy vết input tới output không?
- Có thể rollback/version hóa schema và state khi deploy không?


## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ mô tả graph, không mô tả output contract | Không biết output nào final, duplicate hay provisional | Định nghĩa schema, trạng thái và ordering ở từng boundary. |
| Dùng “exactly once” mà không nêu phạm vi | Consumer hiểu sai guarantee của sink/source | Nêu rõ source-to-state, state-to-sink hay end-to-end và cơ chế bảo đảm. |
| Kiểm tra invariant ở từng operator riêng lẻ | Lỗi xuyên graph vẫn lọt qua | Bổ sung integration/model-based test và end-to-end invariant. |
| Không có event identity | Retry tạo effect trùng khó phát hiện | Event ID ổn định và idempotency store/constraint. |
| State update và dedup marker ghi riêng | Crash giữa hai lần ghi làm duplicate hoặc mất effect | Transaction hoặc atomic compare-and-set. |
| Không định nghĩa ordering | Event đến sai thứ tự làm state sai | Chọn global/per-key/per-partition/unordered contract. |
| Retry mọi lỗi vô hạn | Partition bị kẹt, queue tăng và liveness mất | Phân loại lỗi, deadline, retry budget và DLQ. |
| Queue không giới hạn | Memory tăng tới OOM | Bounded queue, demand, admission control hoặc spill. |
| Bỏ qua cancellation propagation | Task/request vẫn chạy sau khi caller hủy | Truyền cancellation/deadline qua mọi async boundary. |
| Chỉ test happy path | Duplicate, race và recovery không được phát hiện | Property-based, concurrency và failure-injection test. |

## 17. Bài tập tự kiểm tra

**Câu 1.** Một pipeline xử lý mỗi `accountId` song song nhưng phải giữ thứ tự transaction trong cùng account. Observable contract nên ghi gì?

**Đáp án:** Ordering được bảo đảm per-key (`accountId`); các account khác nhau có thể xử lý song song. Cần sequence/version để phát hiện gap hoặc out-of-order trong cùng key.

**Câu 2.** Vì sao `queueDepth <= capacity` là safety property còn “record hợp lệ cuối cùng được xử lý” là liveness property?

**Đáp án:** Queue vượt capacity là trạng thái sai có thể chỉ ra ngay; liveness yêu cầu một tiến trình cuối cùng xảy ra và phụ thuộc giả định scheduler/dependency tiếp tục hoạt động.

**Câu 3.** Source deliver cùng event hai lần. Invariant nào giúp ngăn ghi ledger hai lần?

**Đáp án:** Event ID ổn định và idempotency marker được ghi atomically cùng business effect; unique constraint theo payment ID có thể bảo vệ thêm invariant một ledger entry mỗi payment.

**Câu 4.** Hai worker cùng đọc state version 7 rồi cùng ghi version 8. Cơ chế nào phát hiện lost update?

**Đáp án:** Optimistic concurrency/compare-and-set yêu cầu update chỉ thành công nếu version vẫn là 7; worker thua phải reload và retry/merge theo contract.

**Câu 5.** Vì sao queue bounded chưa đủ để bảo đảm memory của toàn graph bounded?

**Đáp án:** Có thể có nhiều queue, prefetch buffer, async request và state store. Cần resource budget tổng thể và giới hạn concurrency/in-flight bytes trên toàn pipeline.

**Câu 6.** Một checkpoint restore state sau khi áp dụng offset 100, nhưng source tiếp tục từ offset 100 theo quy ước next offset. Điều gì xảy ra?

**Đáp án:** Offset 100 có thể được xử lý lại. Nếu state đã phản ánh record 100, next offset phải là 101. Cần thống nhất rõ offset là last processed hay next to read.

**Câu 7.** Khi caller cancel computation, có thể chỉ đánh dấu future là cancelled mà không dừng network request in-flight không?

**Đáp án:** Có thể làm như vậy về mặt API nhưng request vẫn chạy và tiêu thụ tài nguyên. Contract nên quy định cancellation propagation tới dependency hoặc cách bỏ kết quả muộn và giải phóng resource.

**Câu 8.** Một metric `duplicate_events_total` tăng. Điều đó có luôn chứng minh invariant bị vi phạm không?

**Đáp án:** Không. Với at-least-once, duplicate delivery có thể bình thường nếu deduplicate thành công. Cần đối chiếu committed effect/unique constraint và tỷ lệ duplicate thực sự tạo side effect.

**Câu 9.** Vì sao test model-based hữu ích cho pipeline có state machine?

**Đáp án:** Một model tuần tự đơn giản làm oracle. Cùng chuỗi command được chạy qua implementation dataflow; so sánh state/output giúp phát hiện sai khác do concurrency, ordering hoặc retry.

## Ghi nhớ

- **Observable behavior** là hợp đồng mà caller/downstream/operations có thể dựa vào: schema, output, ordering, finality, error và completion.
- **Precondition, postcondition và invariant** mô tả input hợp lệ, kết quả một transition và thuộc tính phải luôn đúng.
- **Safety** ngăn trạng thái xấu; **liveness** yêu cầu tiến triển cuối cùng dưới các giả định môi trường rõ ràng.
- **Invariant toàn graph** có thể liên hệ source offset, operator state, channel data và sink commit; unit test đơn lẻ không đủ chứng minh.
- **Ordering** phải có phạm vi rõ: global, per-partition, per-key hoặc unordered.
- **Retry/duplicate** cần event identity, idempotency và transaction/atomic update; exactly-once nói về effect trong phạm vi được bảo đảm.
- **Backpressure/resource bounds** là invariant vận hành; queue, buffer, in-flight request và state cần budget.
- **Cancellation, timeout, error side output và recovery** phải có semantics tường minh.
- **Property-based, model-based, concurrency và failure-injection tests** giúp kiểm tra invariant qua nhiều execution trace.

Một chương trình dataflow đáng tin cậy bắt đầu từ câu hỏi **consumer được phép quan sát điều gì và điều gì phải luôn đúng?** Khi các câu trả lời được viết thành hợp đồng, state machine và invariant có thể kiểm tra, ta mới chọn graph, scheduler và runtime để thực thi chúng.
