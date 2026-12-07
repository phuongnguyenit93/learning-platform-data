# Chọn dừng toàn đồ thị, cô lập nhánh hoặc chuyển bản ghi lỗi

> **Ý chính:** Khi một bước trong dataflow gặp lỗi, phạm vi xử lý phải phù hợp với phạm vi ảnh hưởng. Dừng toàn đồ thị khi tính đúng đắn của kết quả chung không còn được bảo đảm; cô lập một nhánh khi nhánh đó độc lập và có thể tạm ngừng mà không làm sai luồng chính; chuyển một bản ghi sang error stream hoặc dead-letter queue khi lỗi chỉ thuộc về bản ghi đó và có thể xử lý riêng. Chọn sai phạm vi có thể làm mất dữ liệu, tạo kết quả không nhất quán hoặc khiến một lỗi nhỏ dừng cả hệ thống.

Bài học thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Nội dung kết nối chiến lược xử lý lỗi với đồ thị phụ thuộc dữ liệu, pipeline, lập lịch, ghép luồng, backpressure, xử lý phân tán và cách hiện thực bằng Java CompletableFuture hoặc Reactive Streams. Trọng tâm là phân loại lỗi, xác định ranh giới lỗi, thiết kế retry và error channel, giữ khả năng replay, và chọn chính sách có thể giải thích được.

## 1. Một lỗi, ba phạm vi xử lý

Giả sử một pipeline nhận đơn hàng, kiểm tra dữ liệu, tính giá, cập nhật tồn kho và gửi dữ liệu sang ba nhánh:

- Nhánh chính ghi đơn hàng đã xác nhận.
- Nhánh phân tích cập nhật dashboard.
- Nhánh thông báo gửi email cho khách hàng.

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> P["Calculate price"]
    P --> I["Update inventory"]
    I --> O["Confirmed order"]
    O --> D["Database sink"]
    O --> A["Analytics branch"]
    O --> N["Notification branch"]
~~~

Một lỗi có thể xuất hiện ở nhiều vị trí và có phạm vi khác nhau:

1. **Lỗi toàn đồ thị:** state tồn kho không thể xác định hoặc database chính mất kết nối, khiến kết quả xác nhận đơn hàng không đáng tin cậy.
2. **Lỗi một nhánh:** dịch vụ dashboard tạm ngừng nhưng việc ghi nhận đơn hàng và tồn kho vẫn có thể tiếp tục đúng.
3. **Lỗi một bản ghi:** một đơn hàng có mã tiền tệ không hỗ trợ hoặc thiếu trường bắt buộc, trong khi các đơn khác vẫn hợp lệ.

Ba tình huống cần ba chính sách khác nhau. Không nên dùng một cơ chế xử lý lỗi chung cho tất cả mà không xét semantics.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lỗi dữ liệu, lỗi phụ thuộc, lỗi tài nguyên và lỗi vi phạm invariant.
2. Xác định khi nào cần fail-fast và dừng toàn graph.
3. Cô lập nhánh tùy chọn mà vẫn giữ được độ tin cậy của luồng chính.
4. Chuyển bản ghi lỗi sang error stream hoặc dead-letter queue (DLQ).
5. Kết hợp retry có giới hạn, timeout, circuit breaker, bulkhead và backpressure.
6. Thiết kế error envelope, replay và quan sát để phục hồi có kiểm soát.

## 2. Phân loại lỗi trước khi chọn chiến lược

Tên exception không đủ để quyết định phạm vi xử lý. Hãy phân loại theo nguyên nhân và mức ảnh hưởng.

| Loại lỗi | Ví dụ | Phạm vi thường gặp | Hướng xử lý ban đầu |
| --- | --- | --- | --- |
| **Data/validation error** | Thiếu field, sai format, giá trị ngoài miền | Một record | Reject hoặc đưa sang error stream |
| **Business rejection** | Tồn kho không đủ, hạn mức bị vượt | Một command/record | Trả kết quả nghiệp vụ từ chối |
| **Transient dependency error** | HTTP 503, timeout ngắn, database failover | Một request hoặc một nhánh | Retry có giới hạn, circuit breaker |
| **Persistent dependency failure** | Database chính không truy cập được lâu | Nhiều operator/graph | Pause, fail hoặc chuyển sang durable buffer theo hợp đồng |
| **Resource exhaustion** | Hết memory, disk đầy, queue không thể tăng | Process, node hoặc graph | Backpressure, admission control, restart có điều kiện |
| **Invariant/state corruption** | Version state không hợp lệ, checkpoint không nhất quán | Có thể ảnh hưởng nhiều record | Dừng phạm vi liên quan, điều tra và phục hồi |
| **Programming/configuration bug** | Null ngoài dự kiến, sai schema deployment | Thường lặp lại với nhiều record | Fail-fast hoặc quarantine deployment; không retry vô hạn |

### 2.1. Data error khác business rejection

Hai trường hợp thường bị nhầm:

- quantity bằng chuỗi "abc" không parse được là lỗi dữ liệu.
- quantity bằng 10 nhưng tồn kho chỉ còn 3 là quyết định nghiệp vụ từ chối.

Business rejection thường là kết quả hợp lệ của quy tắc domain, không phải lỗi hạ tầng. Không nên gửi mọi đơn bị từ chối vào DLQ như thể hệ thống đã xử lý thất bại.

### 2.2. Transient và permanent

- **Transient:** có thể thành công nếu thử lại sau một khoảng thời gian, ví dụ timeout do mạng hoặc dịch vụ tạm quá tải.
- **Permanent:** thử lại cùng input và cùng điều kiện thường không thay đổi kết quả, ví dụ schema không hợp lệ hoặc giá trị không được hỗ trợ.

Một lỗi ban đầu có thể trở thành permanent sau khi vượt số lần retry. Cần lưu nguyên nhân gốc và số lần thử để người vận hành phân biệt lỗi dữ liệu với lỗi phụ thuộc đã retry cạn.

## 3. Khi nào nên dừng toàn đồ thị?

Dừng toàn graph phù hợp khi tiếp tục xử lý có thể tạo ra kết quả sai, mất tính nhất quán hoặc làm hỏng state chung.

Các tình huống thường gặp:

- Nguồn dữ liệu không đáng tin cậy hoặc không thể xác định offset an toàn.
- State store chính mất khả năng ghi và không có durable buffer được thiết kế trước.
- Checkpoint/state bị hỏng hoặc không thể khôi phục invariant.
- Một bước bắt buộc thất bại và mọi output phía sau đều phụ thuộc vào bước đó.
- Phiên bản schema/configuration mới không tương thích với dữ liệu đang đọc.
- Có nguy cơ ghi kết quả nghiệp vụ sai nếu tiếp tục.

~~~mermaid
flowchart TD
    E["Critical operator error"] --> C{"Can correctness be preserved?"}
    C -->|Yes| R["Retry / recover operator"]
    C -->|No| S["Stop graph"]
    S --> P["Restore checkpoint or fix cause"]
    P --> V["Validate state and offsets"]
    V --> G["Restart graph"]
~~~

Dừng graph là lựa chọn bảo vệ tính đúng đắn. Tuy nhiên, dừng không tự rollback side effect đã xảy ra ở hệ thống ngoài. Nếu một payment API đã nhận lệnh trước khi graph dừng, phục hồi phải dựa vào idempotency key hoặc transaction của sink.

### 3.1. Fail-fast và restart

Một chiến lược fail-fast:

1. Đánh dấu job/graph ở trạng thái failed.
2. Ngừng nhận input mới theo khả năng của source.
3. Dừng hoặc cancel các task liên quan.
4. Ghi nhận lỗi gốc, task, partition, offset và checkpoint gần nhất.
5. Phục hồi nguyên nhân hoặc rollback deployment.
6. Khôi phục state và source position.
7. Replay phần dữ liệu cần thiết.
8. Xác nhận output và side effect không bị lặp ngoài chính sách.

Một số runtime có thể restart toàn job từ checkpoint; một số hỗ trợ restart từng task hoặc region. Phạm vi restart phải phù hợp với phạm vi consistency mà runtime bảo đảm.

### 3.2. Dừng có kiểm soát khác với process crash

Khi có thể, hệ thống nên ngừng nhận thêm dữ liệu, drain phần việc đã được chấp nhận, commit checkpoint và đóng sink theo hợp đồng. Nếu lỗi nghiêm trọng khiến các bước này không an toàn, cần ưu tiên bảo toàn state bền vững và phục hồi từ checkpoint hợp lệ.

Không nên giả định cancel một future hoặc subscription sẽ hoàn tác mọi thao tác I/O đang chạy.

## 4. Khi nào nên cô lập một nhánh?

Cô lập nhánh phù hợp khi nhánh đó có thể thất bại độc lập và output của nó không phải điều kiện để nhánh chính tạo kết quả hợp lệ.

Ví dụ đơn hàng đã được lưu thành công, nhưng nhánh analytics không hoạt động:

~~~mermaid
flowchart TD
    O["Confirmed order"] --> M["Main transaction"]
    O --> A["Analytics branch"]
    O --> N["Notification branch"]
    A -->|Failure| Q["Analytics retry queue"]
    Q --> A
    M --> D["Order database"]
    N --> E["Email provider"]
~~~

Hệ thống có thể tiếp tục xử lý đơn hàng nếu analytics chỉ phục vụ dashboard và có durable queue để gửi lại sau. Nhưng nếu nhánh thất bại là bước chống gian lận bắt buộc trước khi xác nhận thanh toán, không được xem nó là optional.

### 4.1. Điều kiện để cô lập an toàn

Trước khi cô lập, cần trả lời:

- Nhánh có thực sự độc lập về nghiệp vụ không?
- Nhánh có thể xử lý lại từ event log/outbox không?
- Dữ liệu chờ có nơi lưu bền vững không?
- Có giới hạn queue và chính sách khi queue đầy không?
- Downstream có chấp nhận dữ liệu đến trễ không?
- Có thể quan sát backlog và thời gian phục hồi không?
- Khi nào phải nâng lỗi nhánh thành lỗi toàn graph?

Nếu nhánh không có durable buffer, cô lập có thể biến lỗi tạm thời thành mất dữ liệu. Nếu nhánh bắt buộc để bảo đảm invariant, tiếp tục luồng chính có thể tạo kết quả không hợp lệ.

### 4.2. Tách tài nguyên và failure boundary

Cô lập về mặt logic chưa chắc cô lập được tài nguyên. Nếu nhánh analytics dùng chung thread pool, connection pool hoặc queue với nhánh chính, nó vẫn có thể làm cạn tài nguyên của toàn graph.

Nên cân nhắc:

- Executor/worker pool riêng.
- Queue hữu hạn riêng.
- Timeout và concurrency limit riêng.
- Circuit breaker cho dependency của nhánh.
- Durable outbox/stream riêng.
- Ngưỡng backlog và chính sách admission control.

Đây là cách áp dụng bulkhead: một nhánh bị nghẽn không chiếm hết tài nguyên của các nhánh khác.

## 5. Khi nào nên chuyển một bản ghi lỗi?

Chuyển record sang error stream phù hợp khi lỗi có thể xác định và cô lập ở cấp record, trong khi các record khác vẫn có thể xử lý.

Ví dụ:

- JSON không parse được.
- Thiếu orderId.
- Giá trị enum không được hỗ trợ.
- Một record vượt giới hạn domain đã định.
- Record đã retry một dependency đến giới hạn và cần xử lý thủ công hoặc replay sau.

~~~mermaid
flowchart TD
    I["Incoming record"] --> V["Validate / process"]
    V --> D{"Success?"}
    D -->|Yes| O["Normal output"]
    D -->|No| C{"Retryable?"}
    C -->|Yes| R["Bounded retry"]
    R --> X{"Retry succeeded?"}
    X -->|Yes| O
    X -->|No| DLQ["Error stream / DLQ"]
    C -->|No| DLQ
    DLQ --> H["Inspect, repair, replay"]
~~~

Không nên chuyển mọi lỗi sang DLQ ngay lập tức. Nếu database tạm thời ngừng hoạt động, đưa hàng triệu record vào DLQ sẽ làm mất khả năng xử lý tự động và tạo thêm một hệ thống backlog cần vận hành. Lỗi transient nên được retry có giới hạn, pause hoặc buffer tùy hợp đồng.

### 5.1. Error stream và dead-letter queue

- **Error stream:** một luồng dữ liệu dành cho record không thể đi tiếp trên đường xử lý chính. Nó có thể dùng cho validation error, rejected record hoặc dữ liệu cần xử lý ngoại lệ.
- **Dead-letter queue (DLQ):** nơi lưu message đã thất bại sau chính sách retry/handling đã định. DLQ thường gắn với khả năng điều tra và replay.

Tên gọi tùy framework. Điều quan trọng là định nghĩa rõ record nào được gửi vào đó, lý do gì, giữ bao lâu và ai chịu trách nhiệm xử lý.

## 6. Ma trận quyết định: graph, branch hay record?

| Câu hỏi | Dừng toàn graph | Cô lập nhánh | Chuyển record lỗi |
| --- | --- | --- | --- |
| Lỗi ảnh hưởng đến đâu? | Invariant hoặc dependency chung | Một nhánh độc lập | Một input cụ thể |
| Có thể tiếp tục mà vẫn đúng? | Thường không | Có, nếu nhánh optional và dữ liệu được giữ | Có, với record hợp lệ khác |
| Cần giữ dữ liệu? | Checkpoint/source offset | Durable queue/outbox của nhánh | Error stream/DLQ |
| Retry ở đâu? | Restart/recover graph hoặc region | Retry nhánh | Retry record |
| Ví dụ | State store chính hỏng | Analytics sink tạm lỗi | JSON sai schema |
| Rủi ro nếu chọn sai | Kết quả sai hoặc state hỏng | Mất output nhánh hoặc cạn tài nguyên | DLQ quá tải hoặc bỏ sót lỗi hệ thống |

Một quy tắc thực tế:

1. Nếu lỗi có thể làm sai invariant hoặc kết quả dùng chung, dừng phạm vi graph cần thiết.
2. Nếu lỗi nằm ở nhánh optional và có durable recovery path, cô lập nhánh.
3. Nếu lỗi thuộc về một record, định danh được và không làm sai state của record khác, chuyển record sang error stream sau chính sách retry phù hợp.

## 7. Retry có giới hạn và backoff

Retry hữu ích với lỗi transient, nhưng retry vô hạn có thể giữ task mãi, làm queue tăng và khuếch đại sự cố.

Một retry policy thường có:

- Maximum attempts.
- Initial delay.
- Exponential backoff.
- Jitter để nhiều worker không retry cùng lúc.
- Timeout cho từng attempt và tổng thời gian.
- Danh sách exception được phép retry.
- Hành vi sau khi retry cạn.

Ví dụ exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó \(d_0\) là delay ban đầu, \(d_{\max}\) là giới hạn và \(n\) là số lần retry đã thực hiện. Jitter thêm một độ ngẫu nhiên có giới hạn để tránh retry storm.

Không retry lỗi validation không thể sửa bằng thời gian. Không retry một thao tác side effect không idempotent nếu không có idempotency key hoặc cơ chế tra cứu trạng thái.

### 7.1. Retry ở đúng cấp

- Retry record khi chỉ một record gặp lỗi tạm thời và có thể xử lý độc lập.
- Retry branch khi một dependency của nhánh bị gián đoạn.
- Restart task/region/graph khi runtime state hoặc nhiều operator cần phục hồi đồng bộ.

Retry cùng một request ở nhiều tầng có thể nhân số lần gọi. Ví dụ client retry 3 lần, service retry 3 lần và database driver retry 3 lần có thể tạo tối đa 27 lần thử ở một chuỗi lỗi. Nên xác định một tầng sở hữu retry hoặc phối hợp rõ tổng ngân sách.

## 8. Timeout, circuit breaker và bulkhead

Ba kỹ thuật này giải quyết các vấn đề khác nhau:

- **Timeout:** giới hạn thời gian chờ một thao tác.
- **Circuit breaker:** tạm ngừng gọi dependency đang lỗi liên tục, cho nó thời gian hồi phục.
- **Bulkhead:** giới hạn tài nguyên dành cho một nhánh hoặc dependency để lỗi không lan rộng.

~~~mermaid
flowchart LR
    R["Request"] --> B["Bulkhead limit"]
    B --> C{"Circuit open?"}
    C -->|No| T["Call with timeout"]
    C -->|Yes| F["Fallback / queue / fail"]
    T --> S["Dependency"]
    S -->|Success| O["Result"]
    S -->|Repeated failures| C
~~~

Circuit breaker thường có các trạng thái:

- **Closed:** request đi qua; thống kê lỗi.
- **Open:** chặn request mới trong một khoảng thời gian.
- **Half-open:** cho một số request thử để xác định dependency đã phục hồi chưa.

Fallback chỉ an toàn nếu nghiệp vụ chấp nhận kết quả thay thế. Không nên trả dữ liệu giả cho bước thanh toán hoặc tồn kho chỉ để graph tiếp tục chạy.

## 9. Thiết kế error envelope cho record lỗi

Một record đưa vào error stream cần đủ thông tin để điều tra và replay:

~~~json
{
  "eventId": "evt-1042",
  "source": "orders-topic",
  "partition": 7,
  "offset": 98124,
  "recordKey": "order-42",
  "failedStage": "validate-order",
  "errorType": "SchemaValidationError",
  "errorMessage": "currency is required",
  "attempt": 1,
  "firstFailedAt": "2026-12-06T10:05:00Z",
  "lastFailedAt": "2026-12-06T10:05:00Z",
  "payloadRef": "object://error-payload/evt-1042",
  "pipelineVersion": "orders-v3"
}
~~~

Các field hữu ích:

- Event ID và source position để xác định bản ghi gốc.
- Stage/operator và phiên bản pipeline gây lỗi.
- Error type, message và stack/reference có kiểm soát.
- Số lần thử, thời điểm lỗi đầu/cuối.
- Payload gốc hoặc reference đến payload đã lưu an toàn.
- Correlation ID/trace ID.
- Trạng thái xử lý, người/worker xử lý và thời điểm replay.

Không nên chỉ lưu message lỗi rồi bỏ payload và source offset. Khi đó việc sửa dữ liệu và replay sẽ khó hoặc không thể thực hiện.

### 9.1. Bảo vệ dữ liệu trong DLQ

Payload có thể chứa thông tin nhạy cảm. Hãy áp dụng quyền truy cập tối thiểu, encryption, retention phù hợp và redaction cho log. Error stream không nên trở thành nơi lưu dữ liệu vô thời hạn hoặc mở rộng quyền truy cập ngoài nhu cầu xử lý lỗi.

## 10. Poison record và vòng lặp lỗi

Poison record là bản ghi luôn làm một bước thất bại theo cùng cách. Nếu source offset chỉ được commit sau khi xử lý thành công, một poison record có thể khiến consumer đọc lại đúng record đó mãi mãi và không tiến lên.

Các dấu hiệu:

- Cùng event ID xuất hiện lỗi lặp lại.
- Retry count tăng nhưng kết quả không thay đổi.
- Partition lag tăng trong khi throughput gần bằng 0.
- Consumer restart liên tục tại cùng offset.

Cách xử lý:

1. Xác định lỗi là permanent hay transient.
2. Nếu permanent, chuyển record sang error stream/DLQ theo hợp đồng.
3. Nếu cần sửa dữ liệu, tạo bản corrected event có audit trail.
4. Commit/advance source position theo semantics bảo đảm record đã được lưu vào nơi xử lý lỗi.
5. Replay sau khi logic hoặc dữ liệu được sửa.

Không nên bỏ qua offset chỉ để pipeline chạy tiếp nếu chưa có bằng chứng record đã được lưu bền vững. Cần tránh cả hai tình huống: mất record và kẹt vô hạn tại một record.

## 11. Đảm bảo không mất dữ liệu khi chuyển lỗi

Khi gửi record sang DLQ, cần phối hợp thao tác ghi DLQ và xác nhận source offset. Nếu consumer commit offset trước khi DLQ ghi thành công, record có thể mất. Nếu DLQ ghi thành công nhưng offset chưa commit, record có thể được gửi lại và tạo duplicate.

Các giải pháp thường dùng:

- Transaction bao gồm consume position và publish DLQ nếu broker/runtime hỗ trợ.
- Idempotency key dựa trên event ID.
- Outbox hoặc durable staging store.
- Consumer DLQ upsert/deduplicate theo event ID.
- Replay có checkpoint và audit trạng thái.

Một mục tiêu thực tế là **at-least-once delivery kết hợp idempotent handling**. Exactly-once end-to-end cần sự phối hợp cụ thể giữa source, state store, runtime và sink; không thể suy ra chỉ từ việc có DLQ.

## 12. Cô lập nhánh nhưng vẫn giữ được dữ liệu

Một nhánh optional có thể bị chậm hoặc lỗi trong khi luồng chính vẫn hoạt động. Để không làm mất output nhánh, hãy dùng một đường lưu trữ độc lập:

~~~mermaid
flowchart TD
    E["Committed domain event"] --> M["Main processing"]
    E --> O["Outbox / durable log"]
    O --> R["Branch relay"]
    R --> A["Optional analytics"]
    R --> N["Optional notification"]
    A -->|Failure| Q["Analytics retry backlog"]
    N -->|Failure| D["Notification retry backlog"]
    Q --> A
    D --> N
~~~

Main processing commit domain event và outbox record. Relay có thể phát lại event cho từng nhánh. Mỗi nhánh có retry, concurrency limit và backlog riêng. Consumer nhánh cần idempotent vì relay có thể gửi lại.

Cần xác định khi nào nhánh được xem là quá chậm:

- Backlog vượt ngưỡng dung lượng.
- Độ trễ vượt SLA.
- Retry age vượt thời hạn nghiệp vụ.
- Outbox storage gần đầy.

Khi vượt ngưỡng, hệ thống có thể throttle nguồn, từ chối một số loại traffic, chuyển nhánh sang chế độ degraded hoặc dừng graph nếu nhánh đó thực tế là bắt buộc.

## 13. Java: phân biệt lỗi nhánh tùy chọn với lỗi luồng chính

Ví dụ Java 17 dùng CompletableFuture để biểu diễn hai nhánh. mainFlow là nhánh bắt buộc; analyticsFlow là nhánh tùy chọn và được chuyển lỗi thành trạng thái thiếu kết quả.

~~~java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

record Order(String id) {}
record MainResult(String orderId, boolean committed) {}
record AnalyticsResult(String orderId) {}
record CombinedResult(
    MainResult main,
    Optional<AnalyticsResult> analytics
) {}

class OrderPipeline {
    CompletionStage<MainResult> mainFlow(Order order) {
        // Persist the business transaction.
        return CompletableFuture.completedFuture(
            new MainResult(order.id(), true)
        );
    }

    CompletionStage<AnalyticsResult> analyticsFlow(Order order) {
        // Call an optional analytics dependency.
        return CompletableFuture.completedFuture(
            new AnalyticsResult(order.id())
        );
    }

    CompletionStage<CombinedResult> process(Order order) {
        CompletableFuture<MainResult> main =
            mainFlow(order).toCompletableFuture();

        CompletableFuture<Optional<AnalyticsResult>> analytics =
            analyticsFlow(order)
                .handle((value, error) -> {
                    if (error != null) {
                        recordAnalyticsFailure(order, error);
                        return Optional.<AnalyticsResult>empty();
                    }
                    return Optional.of(value);
                })
                .toCompletableFuture();

        return main.thenCombine(
            analytics,
            CombinedResult::new
        );
    }

    void recordAnalyticsFailure(Order order, Throwable error) {
        // Persist a branch failure event or update an outbox record.
    }
}
~~~

Trong ví dụ, lỗi mainFlow vẫn làm kết quả tổng hợp thất bại; lỗi analytics được chuyển thành Optional.empty(). Phần ghi nhận lỗi nhánh cần có cơ chế bền vững nếu output analytics phải được gửi lại.

Ví dụ minh họa semantics điều phối, không phải triển khai outbox hoàn chỉnh. Trong production, không nên chỉ ghi log trong recordAnalyticsFailure rồi bỏ event; cần durable retry record hoặc outbox.

## 14. Reactor: retry có giới hạn và chuyển record lỗi

Ví dụ dưới đây minh họa một luồng xử lý từng record. Lỗi transient được retry có giới hạn; lỗi validation hoặc dependency sau khi retry cạn được đưa sang error publisher.

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Flux<Result> results = source.flatMap(record ->
    process(record)
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .filter(this::isTransient)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()
                )
        )
        .onErrorResume(
            ValidationException.class,
            error -> deadLetter.publish(
                ErrorEnvelope.from(record, error)
            ).then(Mono.<Result>empty())
        )
        .onErrorResume(
            TransientDependencyException.class,
            error -> deadLetter.publish(
                ErrorEnvelope.from(record, error)
            ).then(Mono.<Result>empty())
        ),
    32
);
~~~

Trong ví dụ:

- flatMap cho phép tối đa 32 record được xử lý đồng thời qua toán tử này.
- Retry.backoff giới hạn số lần retry và tăng khoảng chờ.
- isTransient chỉ chọn lỗi được phép retry.
- Khi lỗi permanent hoặc retry cạn, record được ghi vào DLQ.
- deadLetter.publish phải hoàn tất việc ghi bền vững trước khi luồng xem record đó đã được xử lý.

Nếu thao tác ghi DLQ thất bại, lỗi đó phải tiếp tục được truyền lên để runtime không âm thầm bỏ record. Cũng cần quyết định thứ tự output: flatMap có thể phát kết quả theo thứ tự hoàn tất; nếu cần ordering, dùng toán tử phù hợp và chấp nhận đánh đổi concurrency/buffer.

Không nên dùng onErrorContinue như một cơ chế DLQ tổng quát. Nó có thể làm lỗi bị bỏ qua ở phạm vi rộng hơn dự kiến và khiến việc xác định record nào đã được xử lý trở nên khó khăn.

## 15. Kiểm thử chính sách lỗi

Các tình huống cần kiểm thử:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Một record sai schema | Record được chuyển sang error stream; record hợp lệ tiếp tục |
| Dependency lỗi ngắn rồi hồi phục | Retry thành công trong ngân sách |
| Dependency lỗi kéo dài | Circuit mở hoặc branch backlog tăng có giới hạn |
| Nhánh optional lỗi | Nhánh chính vẫn đúng; lỗi nhánh được lưu bền vững |
| Nhánh bắt buộc lỗi | Graph/region dừng theo consistency contract |
| DLQ không ghi được | Không commit source position làm mất record |
| Process crash sau khi ghi DLQ | Redelivery không tạo duplicate ngoài chính sách |
| Poison record | Không kẹt partition vô hạn |
| Queue nhánh đầy | Backpressure/admission control theo hợp đồng |
| Restart từ checkpoint | State, offset và retry state nhất quán |
| Replay record đã sửa | Kết quả đúng và side effect không lặp |

Nên kiểm thử cả lỗi ở đầu, giữa và cuối pipeline; lỗi đồng thời ở nhiều nhánh; timeout sau khi dependency đã nhận request; và lỗi trong lúc commit/ack.

## 16. Quan sát và cảnh báo

Theo dõi theo graph, operator, branch và record class:

- Graph/job state: running, restarting, failed, degraded.
- Failure count theo exception class và operator.
- Retry attempts, retry age và retry exhaustion.
- Circuit breaker state và số request bị short-circuit.
- Branch backlog, oldest event age và publish latency.
- DLQ input rate, size, age và replay success rate.
- Source lag, committed offset và redelivery count.
- Queue depth, backpressure time và dropped/rejected count.
- Checkpoint duration, restore duration và restart count.

Alert nên phân biệt:
- Lỗi dữ liệu tăng: có thể thay đổi ở producer/schema.
- Retry tăng: dependency hoặc network có vấn đề.
- Một branch backlog tăng: nhánh optional đang mất khả năng theo kịp.
- DLQ tăng nhanh: lỗi permanent hoặc retry policy không phù hợp.
- Graph restart liên tục: lỗi có phạm vi lớn hoặc recovery không thành công.

## 17. Quy trình chọn chiến lược và phục hồi

1. **Phân loại lỗi:** data, business, transient dependency, resource, invariant hay bug.
2. **Xác định phạm vi:** record, operator, branch, process, region hay toàn graph.
3. **Đánh giá correctness:** tiếp tục có làm sai state/output hoặc bỏ mất dependency bắt buộc không?
4. **Chọn hành động:** reject record, retry, isolate branch, pause hoặc stop graph.
5. **Bảo vệ dữ liệu:** checkpoint, durable queue, outbox, DLQ và source offset.
6. **Giới hạn tài nguyên:** timeout, retry budget, queue capacity, concurrency và circuit breaker.
7. **Đảm bảo idempotency:** event ID, command ID, deduplication và transaction.
8. **Phục hồi:** sửa nguyên nhân, replay dữ liệu cần thiết và xác minh side effect.
9. **Quan sát:** theo dõi backlog, error rate, recovery time và kết quả cuối.
10. **Rút kinh nghiệm:** cập nhật schema, capacity, retry policy hoặc graph boundary khi cần.

Mỗi nhánh nên có một failure contract: lỗi nào được retry, lỗi nào làm nhánh degraded, khi nào backlog được xem là không an toàn và điều kiện nào nâng lỗi lên phạm vi graph.

## 18. Bài thực hành: đơn hàng, analytics và notification

Một pipeline nhận 5.000 đơn hàng/giây. Sau bước validate và tính giá, graph có ba nhánh:

- Ghi đơn hàng và cập nhật tồn kho: bắt buộc.
- Cập nhật analytics dashboard: tùy chọn, chấp nhận trễ tối đa 5 phút.
- Gửi email xác nhận: tùy chọn, phải gửi lại khi provider phục hồi.

Các sự cố:

1. Một record có currency không nằm trong danh sách hỗ trợ.
2. Database tồn kho timeout và không rõ transaction đã commit hay chưa.
3. Analytics trả HTTP 503 trong 3 phút.
4. Email provider lỗi liên tục 20 phút.
5. DLQ storage tạm thời không ghi được.

Hãy trả lời:

1. Sự cố nào nên xử lý ở cấp record?
2. Khi nào phải dừng graph hoặc ít nhất dừng luồng xác nhận đơn hàng?
3. Analytics có thể cô lập bằng durable outbox và backlog riêng thế nào?
4. Email provider cần retry/circuit breaker và idempotency key ra sao?
5. Vì sao timeout database không đủ để kết luận transaction thất bại?
6. Nếu DLQ không ghi được, có nên commit source offset không?
7. Metric nào cho biết nhánh analytics sắp vượt SLA 5 phút?

<details>
<summary>Gợi ý lời giải</summary>

- Currency không hỗ trợ là lỗi dữ liệu/domain của một record; reject theo nghiệp vụ hoặc đưa error stream tùy hợp đồng.
- Database tồn kho là dependency bắt buộc. Nếu không xác định được transaction đã commit, phải tra cứu theo transaction/idempotency key hoặc phục hồi từ trạng thái bền vững trước khi xác nhận lại; không retry mù. Nếu không thể bảo đảm state nhất quán, dừng luồng xác nhận hoặc graph trong phạm vi cần thiết.
- Analytics là nhánh tùy chọn nếu dashboard cho phép trễ. Ghi domain event và outbox trong transaction, relay riêng, queue hữu hạn, theo dõi oldest event age và replay khi dịch vụ hồi phục.
- Email dùng retry có giới hạn, circuit breaker và command ID ổn định; provider hoặc consumer cần deduplicate để retry không gửi lặp ngoài ý muốn.
- DLQ không ghi được thì không được xác nhận record đã xử lý thành công. Giữ source position hoặc durable staging để tránh mất record.
- Theo dõi backlog size, oldest event age, publish latency, retry rate và dự báo thời gian drain so với SLA 5 phút.

</details>

### Câu hỏi tự kiểm tra

1. **Khi nào dừng toàn graph?** Khi tiếp tục có thể làm sai invariant hoặc kết quả phụ thuộc bắt buộc.
2. **Khi nào cô lập nhánh?** Khi nhánh độc lập, có durable recovery path và luồng chính vẫn đúng.
3. **Khi nào chuyển record sang DLQ?** Khi lỗi có thể cô lập ở cấp record và retry/validation policy đã xác định.
4. **Business rejection có phải system failure không?** Không; đó có thể là kết quả domain hợp lệ.
5. **Vì sao retry cần giới hạn?** Để tránh retry storm, backlog tăng và giữ tài nguyên vô hạn.
6. **Nếu DLQ publish thất bại thì sao?** Phải truyền lỗi hoặc giữ record ở nguồn/durable staging, không được âm thầm commit offset.
7. **Cô lập nhánh có đồng nghĩa không ảnh hưởng graph không?** Không; nhánh dùng chung tài nguyên vẫn có thể gây cạn pool hoặc queue.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Fail-fast** | Dừng sớm khi lỗi khiến tiếp tục không an toàn |
| **Failure scope** | Phạm vi bị ảnh hưởng: record, operator, branch hoặc graph |
| **Branch isolation** | Cô lập lỗi của một nhánh độc lập |
| **Error stream** | Luồng riêng chứa record không xử lý được trên đường chính |
| **Dead-letter queue (DLQ)** | Nơi lưu message lỗi để điều tra và xử lý lại |
| **Poison record** | Record luôn làm consumer/operator thất bại |
| **Retry budget** | Giới hạn số lần hoặc tổng thời gian retry |
| **Exponential backoff** | Tăng thời gian chờ giữa các lần retry |
| **Circuit breaker** | Ngừng gọi dependency đang lỗi liên tục trong một khoảng |
| **Bulkhead** | Tách giới hạn tài nguyên giữa các nhánh |
| **Durable outbox** | Lưu bền vững ý định phát event/command cùng transaction |
| **Idempotency key** | Định danh ổn định để nhận diện request được gửi lại |
| **Replay** | Phát lại dữ liệu đã lưu để xử lý hoặc phục hồi |
| **Backpressure** | Điều tiết tốc độ upstream theo khả năng downstream |

## 20. Kết luận

Dừng toàn đồ thị, cô lập nhánh và chuyển bản ghi lỗi là ba chính sách ở ba phạm vi khác nhau. Dừng graph bảo vệ invariant và tính nhất quán khi lỗi ảnh hưởng tới kết quả chung. Cô lập nhánh giữ luồng chính hoạt động khi nhánh optional có durable recovery path. Error stream/DLQ giúp tách record lỗi để điều tra, sửa và replay mà không chặn các record hợp lệ khác.

Để các chính sách này an toàn, cần phân loại lỗi đúng, retry có giới hạn, timeout, idempotency, durable queue, checkpoint và source offset nhất quán. Cần theo dõi backlog, retry, DLQ và recovery time để biết hệ thống đang phục hồi hay chỉ chuyển lỗi sang một nơi khác.
