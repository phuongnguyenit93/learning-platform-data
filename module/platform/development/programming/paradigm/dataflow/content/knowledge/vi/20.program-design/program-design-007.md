# Mô tả chính sách lỗi, thứ tự, hủy và hoàn thành

## Mục tiêu bài học

Trong **Dataflow Programming**, graph mô tả dữ liệu đi qua các operator, nhưng để chương trình vận hành đúng còn phải xác định cách graph phản ứng khi có lỗi, khi nhiều record được xử lý đồng thời, khi một nhánh bị hủy và khi nguồn dữ liệu kết thúc. Những quy tắc này là một phần của thiết kế chương trình, vì chúng quyết định record nào được phát, tác động nào đã được commit và khi nào hệ thống được phép xác nhận công việc hoàn tất.

Một pipeline cần có bốn nhóm policy liên kết với nhau:

- **Error policy:** lỗi được retry, cô lập, chuyển sang nhánh lỗi hay làm dừng graph?
- **Ordering policy:** thứ tự nào phải được giữ khi xử lý song song hoặc khi nhiều input được hợp nhất?
- **Cancellation policy:** yêu cầu hủy lan tới những node nào, công việc đang chạy được dừng ra sao và tài nguyên được giải phóng thế nào?
- **Completion policy:** khi nào một record, một stage hoặc toàn graph được xem là hoàn tất?

Sau bài học, người học có thể:

- Phân biệt lỗi, cancellation và completion trong vòng đời một record và một graph.
- Chọn fail-fast, retry, isolate-and-continue hoặc dead-letter theo contract.
- Xác định thứ tự toàn cục, theo partition/key, theo event time hoặc không bảo đảm.
- Giữ output order khi xử lý song song bằng sequence và bounded reorder buffer.
- Thiết kế cancellation có phối hợp, deadline và cleanup tài nguyên.
- Phân biệt hoàn tất xử lý với hoàn tất commit và ACK.
- Thiết kế drain, flush, checkpoint và graceful shutdown.
- Xử lý fan-out/fan-in, nhánh thất bại và race giữa cancel với commit.
- Hiện thực control flow bằng Java 17 CompletableFuture.
- Kiểm thử các trường hợp lỗi, ordering, cancellation và completion.

## 1. Vòng đời của record và graph

Một record thường đi qua nhiều trạng thái trước khi tạo ra kết quả bền vững:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Accepted
    Accepted --> Processing
    Processing --> Committed: output durable
    Processing --> Retrying: transient failure
    Retrying --> Processing: retry eligible
    Processing --> Rejected: permanent failure
    Processing --> Cancelled: cancellation accepted
    Rejected --> DeadLettered: DLQ durable
    Committed --> Acknowledged: source ACK
    DeadLettered --> Acknowledged: source ACK after DLQ
    Acknowledged --> [*]
    Cancelled --> [*]
~~~

Đây là mô hình khái niệm. Runtime cụ thể có thể có thêm trạng thái như queued, timed-out, checkpointed hoặc waiting-for-dependency. Điều quan trọng là xác định rõ các chuyển trạng thái và điều kiện được phép ACK.

### Bốn khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Error | Một operation không tạo được kết quả theo contract | Parse thất bại, database timeout |
| Retry | Thử lại một operation sau khi phân loại lỗi | Gọi lại API sau backoff |
| Cancellation | Không tiếp tục công việc theo yêu cầu hủy | User dừng job hoặc deadline hết |
| Completion | Công việc đã đạt trạng thái kết thúc theo contract | Output đã commit và source đã được ACK |

Cancellation không nhất thiết là lỗi dữ liệu và không nên tự động đưa record vào DLQ. Completion cũng không đồng nghĩa với việc một hàm đã trả về; output có thể vẫn chưa được ghi bền vững.

### Phạm vi completion

- **Record completion:** một record đã được xử lý thành công hoặc được bàn giao vào error path bền vững.
- **Operator completion:** operator đã xử lý hết input được giao và flush state/output cần thiết.
- **Partition completion:** mọi record thuộc phạm vi partition đã đạt terminal outcome và checkpoint/offset đã được commit theo policy.
- **Graph completion:** source đã kết thúc hoặc được dừng nhận input, các công việc in-flight đã được drain hoặc xử lý theo shutdown policy, các sink đã flush/commit và checkpoint cuối đã hoàn tất.

Một graph streaming vô hạn thường không có normal completion tự nhiên. Nó chạy cho tới khi có shutdown, cancellation hoặc terminal failure.

## 2. Thiết kế error policy

Không nên để mọi exception tự động làm dừng toàn bộ graph, cũng không nên nuốt mọi exception để pipeline tiếp tục. Error policy phải phản ánh mức độ ảnh hưởng của lỗi và yêu cầu nghiệp vụ.

### Phân loại lỗi

| Loại lỗi | Ví dụ | Policy thường dùng |
|---|---|---|
| Decode/schema error | Payload hỏng, field sai type | Reject hoặc DLQ |
| Business validation | Amount âm, currency không hỗ trợ | Reject, audit hoặc DLQ theo contract |
| Transient dependency | Timeout ngắn, connection reset, HTTP 503 | Retry có backoff và giới hạn |
| Throttling | HTTP 429, quota tạm thời | Tôn trọng Retry-After và giảm tốc |
| Configuration/authentication | Endpoint sai, quyền truy cập bị từ chối | Dừng/alert, chỉ retry khi có điều kiện khắc phục |
| Resource pressure | Queue đầy, pool hết connection | Backpressure, giảm concurrency |
| Programming/invariant error | Null bất ngờ, state âm, invariant bị phá | Fail task/graph và điều tra |
| Cancellation | Deadline hoặc người dùng yêu cầu dừng | Chạy cancellation protocol |

Classifier cần xét exception root cause, error code, dependency, attempt count, deadline và trạng thái circuit breaker. Không phân loại chỉ theo tên exception nếu cùng exception type có thể đại diện nhiều nguyên nhân.

### Bốn chiến lược xử lý lỗi

**Fail-fast** dừng phạm vi xử lý ngay khi gặp lỗi terminal. Phù hợp khi một phần dữ liệu sai làm kết quả tổng thể không còn đáng tin cậy, ví dụ một batch tài chính cần tính nguyên tử.

**Retry** thử lại lỗi có khả năng tự phục hồi. Retry cần max attempts, deadline, backoff, jitter và idempotency.

**Isolate-and-continue** cô lập record hoặc partition lỗi, ghi nhận error outcome rồi cho phần còn lại tiếp tục. Phù hợp khi record độc lập và nghiệp vụ cho phép xử lý từng phần.

**Dead-letter/quarantine** lưu record cùng metadata lỗi để điều tra và redrive sau. Việc ghi DLQ phải bền vững trước khi source được ACK.

### Chọn phạm vi lỗi

| Phạm vi | Ví dụ | Hành vi |
|---|---|---|
| Record-level | Một JSON không hợp lệ | Route riêng record đó |
| Key-level | State của một customer bị lỗi | Cô lập key hoặc partition nếu semantics cho phép |
| Partition-level | Broker partition không đọc được | Pause/retry/restart partition |
| Operator-level | Một dependency dùng chung lỗi | Circuit breaker hoặc restart operator |
| Graph-level | Invariant toàn cục bị phá | Fail graph và yêu cầu can thiệp |

Không biến một lỗi record thành graph failure nếu có thể cô lập an toàn. Ngược lại, không cô lập một lỗi làm hỏng state chung rồi tiếp tục phát kết quả sai.

### Error channel và typed outcome

Với lỗi nghiệp vụ dự kiến, có thể biểu diễn outcome thành các nhánh rõ ràng:

~~~text
Result =
  Success(value)
  | Rejected(reason)
  | Retryable(error, retryAfter)
  | PermanentFailure(error)
  | Cancelled(reason)
~~~

Cách biểu diễn này giúp graph định tuyến lỗi có chủ đích. Exception vẫn hữu ích cho lỗi bất ngờ hoặc lỗi hạ tầng, nhưng không nên dùng exception làm dữ liệu nghiệp vụ nếu đó là kết quả bình thường được dự kiến.

### Không retry mù quáng side effect

Nếu database đã commit nhưng response timeout, retry có thể ghi lại lần nữa. Operation có side effect cần idempotency key, unique constraint, transaction hoặc outbox/inbox. Retry scope phải được chọn sao cho không lặp những bước đã thành công mà không có cơ chế chống duplicate.

## 3. Error propagation qua graph

Một graph có thể truyền lỗi theo cạnh, chuyển lỗi thành dữ liệu hoặc cô lập lỗi tại node:

~~~mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V -->|"valid"| E["Enrich"]
    V -->|"invalid"| D["Validation DLQ"]
    E -->|"success"| P["Persist"]
    E -->|"transient"| R["Retry policy"]
    R --> E
    E -->|"permanent/exhausted"| Q["Enrichment DLQ"]
    P --> O["Output"]
~~~

### Fail-fast propagation

Khi operator phát terminal error, runtime có thể:

1. Đánh dấu operator failed.
2. Ngừng nhận input mới vào operator.
3. Propagate lỗi tới downstream hoặc supervisor.
4. Cancel các công việc liên quan.
5. Restore từ checkpoint hoặc yêu cầu restart.

Phù hợp với graph có state phụ thuộc chặt chẽ, transaction batch hoặc invariant toàn cục.

### Error side output

Operator có thể phát output thành công và error output riêng. Cách này giữ pipeline chính hoạt động khi lỗi có thể cô lập theo record.

Error side output cần capacity và durability riêng. Nếu DLQ bị chậm hoặc đầy, pipeline phải có backpressure hoặc policy dừng nhận input; không được bỏ lỗi âm thầm.

### Retry tại đúng boundary

Đặt retry quanh operation có khả năng tạm lỗi và có thể lặp an toàn. Ví dụ retry customer lookup độc lập có thể tốt hơn retry cả chuỗi decode → validate → lookup → persist.

Nếu retry cả chuỗi, các operator trước lookup có thể chạy lại. Điều này thường chấp nhận được với hàm thuần nhưng nguy hiểm với audit, counter hoặc external side effect.

### Error recovery không được che invariant violation

Nếu aggregate count âm hoặc checkpoint không tương thích, retry cùng operation có thể không khắc phục được lỗi. Những lỗi phá invariant cần fail rõ ràng, lưu đủ diagnostic và phục hồi từ trạng thái tin cậy.

## 4. Xác định ordering policy

Xử lý song song thường làm thứ tự hoàn thành khác thứ tự nhận. Trước khi chọn concurrency, hãy xác định thứ tự nào là yêu cầu nghiệp vụ.

| Ordering policy | Bảo đảm | Ví dụ |
|---|---|---|
| Global FIFO | Mọi record phát ra theo thứ tự nhận toàn graph | Một log tuần tự |
| Per-partition FIFO | Giữ thứ tự trong từng partition | Message broker partition |
| Per-key FIFO | Giữ thứ tự của cùng customer/account | Cập nhật số dư |
| Event-time order | Xử lý theo timestamp sự kiện trong giới hạn watermark/lateness | Phân tích cảm biến |
| Unordered | Không bảo đảm thứ tự giữa các record | Image thumbnail độc lập |

Ordering cần được ghi trong contract của source, edge, operator và sink. Nếu chỉ cần per-key ordering, không cần tuần tự hóa toàn graph; partition theo key và xử lý tuần tự trong mỗi key thường cho phép song song giữa các key.

### Arrival order, processing order và completion order

Ba thứ tự này khác nhau:

- Arrival order: thứ tự source phát record.
- Processing order: thứ tự operator bắt đầu xử lý.
- Completion order: thứ tự operation hoàn tất.

Ví dụ:

~~~text
Arrival:    E1, E2, E3
Start:      E1, E2, E3
Complete:   E2, E3, E1
~~~

Nếu sink phát ngay khi mỗi future hoàn tất, output sẽ là E2, E3, E1. Muốn giữ thứ tự E1, E2, E3 cần tuần tự hóa theo key hoặc dùng sequence/reorder buffer.

### Giữ thứ tự bằng sequence

Gắn sequence tăng dần trong phạm vi cần ordering:

~~~text
Input:
  (seq=1, E1)
  (seq=2, E2)
  (seq=3, E3)

Completion:
  (seq=2, result2)
  (seq=3, result3)
  (seq=1, result1)

Ordered emit:
  result1, result2, result3
~~~

Reorder buffer lưu kết quả đã xong nhưng chưa thể phát vì còn thiếu sequence trước đó.

### Bounded reorder buffer

Reorder buffer phải có giới hạn:

- Giới hạn số record và tổng byte.
- Pause hoặc giảm concurrency khi buffer gần đầy.
- Đặt timeout cho sequence bị thiếu.
- Xác định gap policy: retry, fail partition, DLQ hoặc skip có audit.
- Chỉ giải phóng record khi sequence được commit hoặc được xử lý theo gap policy.

Nếu sequence đầu tiên bị treo vô hạn, buffer có thể giữ mọi kết quả sau nó và tạo head-of-line blocking. Không dùng buffer vô hạn để che giấu lỗi ordering.

### Event-time order không giống FIFO

Event-time window thường nhận event sai thứ tự. Watermark cho biết tiến độ event-time mà runtime tin rằng phần lớn dữ liệu trước mốc đã tới; late event vẫn có thể được chấp nhận theo allowed lateness. Không nên dùng thời gian máy worker làm thay thế event time nếu nghiệp vụ yêu cầu timestamp nguồn.

## 5. Ordering khi có nhiều input và fan-in

Fan-in kết hợp nhiều source hoặc nhiều nhánh. Thứ tự giữa các input có thể không xác định nếu chúng chạy đồng thời.

### Merge hai stream

Nếu stream A và B độc lập, merge có thể phát record theo thời điểm đến:

~~~text
A: A1, A2, A3
B: B1, B2, B3

Possible merged order:
  A1, B1, B2, A2, A3, B3
~~~

Nếu cần global order, phải có sequence chung hoặc timestamp cùng quy tắc tie-breaker. Chỉ có timestamp chưa đủ nếu hai event cùng thời điểm hoặc clock không đồng bộ.

### Join hai stream

Join theo key cần xác định:

- Key equality và multiplicity.
- Time bound hoặc window nếu stream vô hạn.
- Event-time hay processing-time semantics.
- Late event và correction.
- Thứ tự phát joined result.
- State retention và cleanup.

Join output có thể phát theo thời điểm match được phát hiện chứ không theo thứ tự của một input riêng lẻ. Đây là điều cần ghi rõ nếu downstream yêu cầu ordering.

### Fan-out và nhánh độc lập

Khi một record được gửi tới nhiều nhánh, mỗi nhánh có thể hoàn tất ở thời điểm khác nhau. Có ba mô hình phổ biến:

- **All-required:** chỉ xem record hoàn tất khi tất cả nhánh bắt buộc đã commit.
- **Independent branches:** mỗi nhánh có tiến độ/ACK riêng; graph tổng thể theo dõi từng nhánh.
- **Durable handoff:** ghi một event/outbox bền vững rồi các nhánh downstream tự tiêu thụ.

Không ACK source chỉ vì nhánh nhanh đã xong nếu nhánh còn lại là output bắt buộc và chưa có durable handoff.

## 6. Cancellation policy

Cancellation là yêu cầu không tiếp tục một phần hoặc toàn bộ công việc. Nó có thể đến từ:

- Người dùng dừng job.
- Deadline hoặc timeout hết hạn.
- Upstream bị hủy hoặc không còn input.
- Một nhánh fail-fast làm các nhánh sibling không còn cần chạy.
- Hệ thống shutdown hoặc mất quyền sở hữu partition.
- Circuit breaker hoặc resource policy yêu cầu ngừng gửi request.

### Cancellation cần có phạm vi

| Phạm vi | Hành vi |
|---|---|
| Task-level | Hủy một operation hoặc một record |
| Branch-level | Hủy một nhánh fan-out |
| Partition-level | Ngừng xử lý một partition/key group |
| Graph-level | Dừng toàn bộ graph |
| Deadline cancellation | Hủy phần việc không thể hoàn tất trong thời hạn |

Yêu cầu hủy cần chỉ rõ phạm vi để không dừng nhầm các công việc độc lập.

### Lan truyền cancellation

~~~mermaid
flowchart TD
    C["Cancellation request"] --> S["Stop accepting new input"]
    S --> P["Propagate to child tasks"]
    P --> I["Signal in-flight operations"]
    I --> R["Release resources / settle state"]
    R --> F["Report cancelled or drained"]
~~~

Thông thường, cancellation đi từ scope điều phối xuống các task con. Khi một operator không còn consumer, runtime có thể truyền cancellation ngược upstream để ngừng tạo dữ liệu không cần thiết. Chiều lan truyền cụ thể phụ thuộc graph và ownership.

### Cooperative cancellation

Nhiều operation không thể bị dừng an toàn tại bất kỳ instruction nào. Cách phổ biến là cooperative cancellation:

1. Đặt cancellation token/flag.
2. Operator kiểm tra token tại điểm an toàn.
3. Không bắt đầu side effect mới sau khi nhận tín hiệu.
4. Hủy request I/O nếu client hỗ trợ.
5. Hoàn tất cleanup và trả terminal outcome.

Nếu operation không kiểm tra token và không hỗ trợ cancel, nó có thể tiếp tục chạy sau khi caller đã yêu cầu hủy.

### Cancellation không hoàn tác side effect đã commit

Nếu database đã commit một order, hủy future sau đó không xóa order đó. Muốn đảo ngược tác động cần transaction rollback trước commit hoặc một compensating action theo mô hình saga.

Vì vậy, cancellation policy phải xác định commit point:

- Trước commit: có thể hủy và không phát output.
- Sau commit nhưng trước ACK: record có thể được source phát lại; sink cần idempotency.
- Sau ACK: record đã hoàn tất theo source contract; cancellation không nên làm mất kết quả.

### CompletableFuture cancellation

CompletableFuture.cancel(true) hoàn tất future theo trạng thái cancelled/exceptional. Tham số mayInterruptIfRunning không phải cơ chế dừng chắc chắn computation đang chạy; CompletableFuture không sở hữu hoặc điều khiển đầy đủ task tạo ra nó. I/O client và task cần cơ chế cancellation riêng.

Các phương thức timeout như orTimeout làm future hoàn tất exceptionally khi hết thời gian, nhưng không đảm bảo request bên dưới đã bị hủy. Phải truyền deadline/token tới client hoặc API có hỗ trợ timeout thực sự.

## 7. Cancellation trong fan-out/fan-in

Khi graph có nhiều nhánh, cần xác định hành vi khi một nhánh thất bại hoặc bị hủy.

| Policy | Khi một nhánh lỗi | Khi phù hợp |
|---|---|---|
| Cancel siblings | Hủy các nhánh còn lại | Kết quả chỉ hợp lệ khi tất cả cùng thành công |
| Wait all | Chờ mọi nhánh kết thúc rồi tổng hợp lỗi | Cần biết đầy đủ kết quả và cleanup |
| Isolate branch | Chỉ route lỗi của nhánh đó | Nhánh độc lập, có thể tiếp tục |
| Best effort | Chấp nhận một số nhánh thất bại theo contract | Notification hoặc telemetry phụ |
| Durable handoff | Ghi outbox rồi giao từng nhánh độc lập | Nhiều sink cần tiến độ và retry riêng |

### Không cancel nhánh đã commit một cách mù quáng

Nếu nhánh A đã commit còn nhánh B thất bại, cancel A không hoàn tác commit. Khi retry cả graph, A có thể chạy lại. Cần idempotency hoặc transaction/outbox để kết quả cuối nhất quán.

### Cleanup tài nguyên

Khi cancel, cần đóng hoặc trả lại:

- HTTP request/response body.
- Database connection/transaction.
- File/channel/socket.
- Timer và scheduled retry.
- Buffer và temporary file.
- Subscription và executor task.

Cleanup nên idempotent và được gọi cả khi success, error lẫn cancellation. Tránh giữ lock trong lúc chờ I/O hoặc thực hiện cleanup không có timeout.

## 8. Completion policy: khi nào công việc thực sự xong?

Completion cần có định nghĩa ở từng boundary.

### Record completion

Một record có thể được coi là hoàn tất khi:

- Output chính đã commit bền vững; hoặc
- Record bị reject theo policy và rejection đã được lưu; hoặc
- Record được ghi vào DLQ bền vững sau khi retry hết giới hạn.

Chỉ việc operator trả về object trong memory chưa đủ để xác nhận durable completion.

### Stage completion

Một stage hữu hạn hoàn tất khi:

1. Không còn input mới được nhận.
2. Các record đang xử lý đã thành công hoặc có terminal outcome.
3. State/window/batch buffer đã flush theo contract.
4. Output của stage đã được commit hoặc chuyển bền vững sang downstream.

### Graph completion

Một graph hữu hạn có thể hoàn tất khi:

- Tất cả source phát completion hoặc được dừng nhận input.
- Các edge đã drain theo policy.
- Tất cả in-flight task đã kết thúc hoặc được hủy có kiểm soát.
- Các operator stateful đã flush window/aggregate cần thiết.
- Các sink đã flush và commit.
- Checkpoint/source position cuối đã được ghi nhất quán.

Graph streaming vô hạn không phát normal completion chỉ vì tạm thời không có record. Idle khác với completed.

### Completion signal và sink commit

Trong Reactive Streams, Publisher phát onComplete khi không còn phần tử và kết thúc bình thường; onError là terminal error. Hai terminal signal này không cùng xảy ra cho một subscription. Cancellation từ Subscriber là yêu cầu dừng, không phải tín hiệu onComplete.

Completion signal của upstream chỉ nói upstream đã kết thúc phát dữ liệu. Downstream vẫn có thể cần drain buffer, flush batch, commit transaction hoặc checkpoint trước khi graph được báo completed.

## 9. Drain, flush, checkpoint và ACK

Một quy trình graceful completion thường có thứ tự:

~~~mermaid
flowchart TD
    A["Stop accepting new input"] --> B["Drain in-flight records"]
    B --> C["Flush operator state and windows"]
    C --> D["Flush and commit sinks"]
    D --> E["Commit checkpoint / source position"]
    E --> F["Report graph completed"]
~~~

Thứ tự cụ thể phụ thuộc transaction model. Nếu source offset và sink output có thể commit trong cùng transaction, runtime có thể dùng một commit protocol chung. Nếu không, cần idempotency, outbox hoặc recovery log để xử lý crash giữa hai bước.

### Drain

Drain là ngừng nhận công việc mới nhưng cho công việc đã nhận chạy tới terminal outcome. Drain cần deadline; nếu quá hạn, hệ thống chuyển sang forced cancellation hoặc giữ checkpoint để tiếp tục sau.

### Flush

Flush đẩy dữ liệu còn trong buffer, batch hoặc window ra sink. Với aggregate theo cửa sổ, cần định nghĩa partial/final output và cách xử lý late event.

### Checkpoint

Checkpoint cần nhất quán giữa:

- Source offsets hoặc sequence đã đọc.
- Operator state.
- In-flight records hoặc barrier.
- Sink transaction/commit reference.

Checkpoint trước khi sink commit có thể khiến source replay record đã ghi; checkpoint sau khi ACK nhưng trước khi state commit có thể làm mất update. Commit protocol phải tránh khoảng hở này.

### ACK

ACK source sau khi output bền vững hoặc sau durable handoff theo contract. Nếu DLQ là terminal outcome, ACK chỉ sau khi DLQ envelope đã được ghi bền vững.

Nếu ghi output thành công nhưng ACK thất bại, source có thể redeliver. Sink phải idempotent theo event ID hoặc version để retry không tạo side effect trùng.

## 10. Graceful shutdown và forced shutdown

### Graceful shutdown

1. Ngừng nhận record mới.
2. Pause source hoặc dừng poll.
3. Drain in-flight tasks trong khoảng thời gian cho phép.
4. Flush operator state và sink buffers.
5. Commit checkpoint/offset.
6. Đóng subscription, client, connection pool và executor.
7. Báo completion.

Graceful shutdown giảm mất dữ liệu nhưng cần thời gian và có thể không hoàn tất nếu dependency bị treo.

### Forced shutdown

Khi hết shutdown deadline:

- Phát cancellation token.
- Hủy request có hỗ trợ cancellation.
- Dừng task mới.
- Lưu checkpoint hoặc trạng thái phục hồi nếu có thể.
- Không ACK record chưa có durable outcome.
- Đóng resource còn lại theo timeout.
- Báo trạng thái interrupted/failed thay vì báo completed giả.

Forced shutdown có thể làm source phát lại record. Idempotency và checkpoint recovery giúp xử lý redelivery.

### Shutdown timeout

Shutdown timeout phải lớn hơn thời gian drain/flush kỳ vọng nhưng vẫn nằm trong giới hạn orchestrator hoặc SLA. Không để shutdown chờ vô hạn; cũng không đặt timeout quá ngắn khiến mọi lần deploy đều buộc phải kill task đang commit.

## 11. Chính sách phối hợp giữa lỗi, ordering, cancellation và completion

Bốn policy không độc lập. Một quyết định ở chiều này có thể ảnh hưởng chiều khác:

| Tình huống | Error policy | Ordering | Cancellation | Completion |
|---|---|---|---|---|
| Một record sai schema | DLQ record | Giữ thứ tự hoặc gap policy | Không cần cancel graph | Hoàn tất sau DLQ durable |
| Dependency timeout | Retry có giới hạn | Có thể chặn key nếu FIFO | Deadline có thể cancel attempt | Chưa hoàn tất khi còn retry |
| Một nhánh sink lỗi | Retry/isolate/fail graph | Nhánh khác có thể đã commit | Cancel sibling theo policy | Chỉ xong khi mọi output bắt buộc được settle |
| User dừng job | Không xem là poison record | Dừng nhận input theo boundary | Propagate cancellation | Drain/flush hoặc báo cancelled |
| Source complete | Không phải error | Xử lý nốt record đã nhận | Không cancel in-flight mặc định | Drain rồi flush/commit |
| Deadline toàn graph hết | Timeout outcome | Có thể bỏ reorder gap theo policy | Cancel công việc còn lại | Không báo success nếu chưa commit |

### Ví dụ: lỗi ở record đầu trong partition FIFO

Nếu record sequence 10 retry trong 30 giây, record 11 có thể phải chờ để giữ FIFO. Nếu contract cho phép bỏ qua record lỗi sau khi ghi DLQ, partition có thể tiến tới 11. Nếu contract yêu cầu không có gap, phải dừng partition hoặc tiếp tục retry theo giới hạn đã định.

Không được âm thầm bỏ record 10 rồi phát 11 nếu downstream dựa vào chuỗi liên tục.

### Ví dụ: cancellation trong lúc sink commit

Nếu cancellation đến khi request ghi sink đang in-flight, hệ thống có thể không biết commit đã xảy ra hay chưa. Khi kết quả không rõ:

- Không giả định cancellation đồng nghĩa với rollback.
- Giữ source record chưa ACK nếu chưa biết durable outcome.
- Tra cứu commit bằng idempotency key hoặc retry upsert.
- Chỉ ACK sau khi xác định output đã được commit hoặc đã có terminal durable handoff.

## 12. Java 17: error, cancellation và ACK boundary

Ví dụ sau mô tả một record được validate, enrichment bất đồng bộ, ghi sink và chỉ ACK sau khi output commit. Nếu lỗi terminal đã được phân loại và ghi DLQ bền vững, source mới được ACK. Cancellation không bị coi là poison record và không ACK.

~~~java
import java.util.Optional;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicBoolean;

record OrderEvent(
    long sequence,
    String eventId,
    String customerId,
    long amountCents
) {}

record Customer(String id, String tier) {}

record EnrichedOrder(
    long sequence,
    String eventId,
    String customerId,
    String tier,
    long amountCents
) {}

interface CancellationToken {
    boolean isCancelled();

    default void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Processing was cancelled");
        }
    }
}

final class CancellationSource implements CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    @Override
    public boolean isCancelled() {
        return cancelled.get();
    }

    public void cancel() {
        cancelled.set(true);
    }
}

interface CustomerClient {
    CompletionStage<Optional<Customer>> lookup(
        String customerId,
        CancellationToken cancellation
    );
}

interface OrderSink {
    CompletionStage<Void> upsert(EnrichedOrder order);
}

interface TerminalFailureSink {
    // Chỉ nhận lỗi permanent hoặc lỗi đã hết retry budget.
    CompletionStage<Void> persist(OrderEvent event, Throwable cause);
}

interface RetryingOrderProcessor {
    // Gọi processOnce và retry riêng transient failure theo policy.
    CompletionStage<EnrichedOrder> processWithRetry(
        OrderEvent event,
        CancellationToken cancellation
    );
}

interface SourceAcknowledger {
    CompletionStage<Void> ack(long sequence);
}

public class OrderFlowControl {
    static OrderEvent validate(OrderEvent event) {
        if (event == null
                || event.eventId() == null
                || event.customerId() == null) {
            throw new IllegalArgumentException("Missing event/customer ID");
        }
        if (event.amountCents() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        return event;
    }

    static Throwable unwrap(Throwable error) {
        Throwable current = error;
        while ((current instanceof CompletionException
                || current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }
        return current;
    }

    static CompletionStage<EnrichedOrder> processOnce(
            OrderEvent event,
            CancellationToken cancellation,
            CustomerClient customers,
            OrderSink sink,
            Executor cpuExecutor,
            Executor ioExecutor) {

        return CompletableFuture.completedFuture(event)
            .thenApplyAsync(value -> {
                cancellation.throwIfCancelled();
                return validate(value);
            }, cpuExecutor)
            .thenComposeAsync(validated -> {
                cancellation.throwIfCancelled();
                return customers.lookup(
                    validated.customerId(), cancellation
                ).thenApply(found -> {
                    cancellation.throwIfCancelled();
                    Customer customer = found.orElseThrow(
                        () -> new IllegalArgumentException(
                            "Customer not found: " + validated.customerId()
                        )
                    );
                    return new EnrichedOrder(
                        validated.sequence(),
                        validated.eventId(),
                        validated.customerId(),
                        customer.tier(),
                        validated.amountCents()
                    );
                });
            }, ioExecutor)
            .thenComposeAsync(enriched -> {
                cancellation.throwIfCancelled();
                // Sink cần idempotency theo eventId vì commit có thể
                // thành công dù client mất response hoặc source redeliver.
                return sink.upsert(enriched).thenApply(ignored -> enriched);
            }, ioExecutor);
    }

    // RetryingOrderProcessor đã retry transient failure và chỉ trả lỗi terminal.
    static CompletionStage<Void> processAndSettle(
            OrderEvent event,
            CancellationToken cancellation,
            RetryingOrderProcessor processor,
            TerminalFailureSink failures,
            SourceAcknowledger acknowledger) {

        return processor.processWithRetry(event, cancellation).handle((saved, error) -> {
            if (error == null) {
                return acknowledger.ack(saved.sequence());
            }

            Throwable cause = unwrap(error);
            if (cause instanceof CancellationException) {
                // Giữ source record chưa ACK để recovery tiếp tục theo policy.
                return CompletableFuture.<Void>failedFuture(cause);
            }

            // Giả định classifier/retry layer đã quyết định đây là lỗi terminal.
            return failures.persist(event, cause)
                .thenCompose(ignored -> acknowledger.ack(event.sequence()));
        }).thenCompose(stage -> stage);
    }
}
~~~

### Đọc luồng xử lý

1. Validate chạy trước enrichment; lỗi validation làm stage thất bại.
2. Customer lookup nhận cancellation token để client có thể hủy request nếu hỗ trợ.
3. Trước sink, operator kiểm tra cancellation lần nữa.
4. Sink upsert phải idempotent theo event ID.
5. Khi sink hoàn tất, source mới được ACK.
6. Lỗi terminal được ghi DLQ bền vững rồi mới ACK.
7. Cancellation không được route thành DLQ và không ACK record.

Ví dụ tập trung vào control flow của một record. Retry transient cần nằm trong retry layer trước terminal failure sink. Trong production cần deadline, timeout cho từng dependency, retry budget, executor lifecycle và chính sách ordering theo sequence/key.

### Giới hạn cancellation

Cancellation token chỉ có tác dụng nếu operator và client kiểm tra hoặc đăng ký xử lý nó. Nếu request I/O không hỗ trợ hủy, operation có thể vẫn chạy tới khi timeout. Nếu sink đã commit trước khi cancellation được quan sát, lần phát lại phải an toàn nhờ idempotency.

## 13. Java 17: drain và completion barrier

Khi source hữu hạn hoặc partition được dừng nhận input, graph cần đợi các task in-flight hoàn tất, sau đó flush sink và commit checkpoint. Ví dụ khái niệm:

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

interface FlushableSink {
    CompletionStage<Void> flush();
}

interface CheckpointCommitter {
    CompletionStage<Void> commitFinalCheckpoint();
}

public class GraphCompletion {
    static CompletionStage<Void> completeAfterDrain(
            List<CompletableFuture<Void>> settledRecords,
            FlushableSink sink,
            CheckpointCommitter checkpoint) {

        CompletableFuture<Void> allSettled = CompletableFuture.allOf(
            settledRecords.toArray(CompletableFuture[]::new)
        );

        return allSettled
            .thenCompose(ignored -> sink.flush())
            .thenCompose(ignored -> checkpoint.commitFinalCheckpoint());
    }
}
~~~

Mỗi future trong settledRecords phải đại diện cho một record đã có terminal durable outcome theo policy: output commit hoặc DLQ handoff. Nếu một record bị cancel mà chưa được settle, barrier phải thất bại hoặc giữ partition ở trạng thái chưa hoàn tất.

allOf đợi mọi future kết thúc; nếu có future thất bại, chuỗi flush/checkpoint phía sau không chạy. Orchestrator cần thu thập lỗi, áp dụng fail/retry/recovery policy và chỉ gọi completion barrier khi tập record đã được settle đúng contract.

Trong graph có nhiều sink bắt buộc, flush/commit phải bao phủ tất cả sink hoặc một transactional outbox chung. Checkpoint không được tiến qua record mà output chưa bền vững.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nuốt mọi exception | Record lỗi biến mất khỏi observability | Error classification và error channel |
| Fail toàn graph vì một record invalid | Mất throughput và cô lập kém | Record-level rejection/DLQ nếu an toàn |
| Retry vô hạn | Queue và worker bị chiếm mãi | Max attempts, deadline và retry budget |
| Retry side effect không idempotent | Ghi hoặc tính trùng | Idempotency key, transaction hoặc outbox |
| Không định nghĩa ordering | Output đổi thứ tự khi tăng concurrency | Chọn global/per-key/unordered contract |
| Reorder buffer vô hạn | Memory tăng khi sequence bị thiếu | Bounded buffer và gap policy |
| Xem event time như arrival order | Window/join sai semantics | Timestamp contract và watermark |
| Cancel future nhưng không dừng I/O | Request vẫn chạy và có thể commit | Cooperative token và client cancellation |
| Xem cancellation là rollback | Side effect đã commit vẫn tồn tại | Idempotency hoặc compensating action |
| ACK khi mới xử lý trong memory | Crash làm mất output | ACK sau durable commit/handoff |
| onComplete rồi bỏ qua sink flush | Graph báo xong khi dữ liệu còn trong buffer | Completion barrier |
| Shutdown không có deadline | Process treo khi drain | Graceful timeout và forced shutdown policy |
| Cancel mọi sibling sau một lỗi phụ | Mất output nhánh độc lập | Chọn branch policy theo contract |
| Checkpoint không đồng bộ với sink | Replay gây duplicate hoặc mất dữ liệu | Transactional commit hoặc outbox/recovery log |

## 15. Bài tập vận dụng

### Bài 1 — Chọn error policy

Một graph xử lý telemetry từ 10.000 thiết bị. Một số record sai schema, trong khi database thỉnh thoảng timeout. Hãy chọn policy riêng cho hai lỗi và xác định khi nào cần dừng cả partition.

### Bài 2 — Ordering theo key

Các event cập nhật số dư của nhiều tài khoản đến theo thứ tự E1, E2, E3, E4. E1 và E3 thuộc tài khoản A; E2 và E4 thuộc tài khoản B. Thiết kế partition/concurrency để giữ thứ tự trong từng tài khoản nhưng vẫn xử lý song song giữa A và B.

### Bài 3 — Reorder buffer

Task nhận sequence 1..5 và hoàn thành theo thứ tự 2, 4, 1, 5, 3. Mô tả trạng thái buffer sau mỗi lần hoàn thành. Nếu sequence 1 không hoàn tất, hệ thống cần áp dụng giới hạn và gap policy nào?

### Bài 4 — Fan-out failure

Một order được ghi vào database và gửi sang analytics. Database commit thành công nhưng analytics timeout. Chọn all-required, independent branches hay durable handoff. Giải thích cách tránh ghi order hoặc cộng doanh thu trùng khi retry.

### Bài 5 — Cancellation race

Người dùng cancel đúng lúc sink đang ghi. Response timeout nên không biết commit đã xảy ra hay chưa. Mô tả cách dùng event ID, idempotent upsert và source ACK để phục hồi an toàn.

### Bài 6 — Completion barrier

Source phát completion nhưng còn 500 record in-flight, một window chưa flush và sink có batch trong buffer. Hãy mô tả thứ tự drain, flush, commit và checkpoint trước khi báo graph completed.

### Bài 7 — Graceful shutdown

Worker có shutdown deadline 30 giây nhưng một dependency đang timeout 60 giây. Xác định thời điểm ngừng nhận input, phát cancellation, xử lý record chưa ACK và báo trạng thái shutdown.

### Bài 8 — Kiểm thử policy

Thiết kế test cho fail-fast, isolate-and-continue, retry exhausted, per-key ordering, branch cancellation, cancellation sau sink commit và DLQ write failure. Nêu invariant cần kiểm tra.

### Checklist trước khi triển khai control policy

- Error được phân loại theo record, key, partition, operator hay graph?
- Permanent failure, transient failure và invariant violation có policy riêng không?
- Retry có max attempts, deadline, budget, backoff và idempotency không?
- Ordering là global, per-partition, per-key, event-time hay unordered?
- Parallel completion có cần sequence/reorder buffer không?
- Buffer ordering có giới hạn count/byte và gap policy không?
- Cancellation có phạm vi, token, deadline và cleanup rõ ràng không?
- Client I/O có hỗ trợ cancellation thực sự hay chỉ timeout future?
- Fan-out có quy định cancel siblings, wait all hay independent branches không?
- Completion có đợi in-flight tasks, state flush và sink commit không?
- Source ACK có xảy ra sau durable output hoặc DLQ handoff không?
- Checkpoint và source position có nhất quán với sink commit không?
- Graceful shutdown có drain deadline và forced shutdown policy không?
- Metrics có theo dõi error class, retry, reorder gap, cancel và completion latency không?

Chính sách lỗi, thứ tự, hủy và hoàn thành xác định cách một dataflow graph phản ứng trong suốt vòng đời thực thi. Error policy quyết định record hoặc phạm vi nào được retry, cô lập hay làm dừng graph; ordering policy xác định thứ tự cần giữ khi chạy song song; cancellation quy định cách dừng công việc và giải phóng tài nguyên; completion chỉ được công nhận sau khi output và state đạt durable boundary. Khi bốn policy được thiết kế cùng nhau, pipeline có thể xử lý lỗi và shutdown có kiểm soát mà vẫn giữ đúng dữ liệu, thứ tự và cam kết với downstream.
