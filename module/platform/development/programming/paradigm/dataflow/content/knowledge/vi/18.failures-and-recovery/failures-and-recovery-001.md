# Phân loại lỗi bản ghi, lỗi toán tử và lỗi hạ tầng

Một pipeline dataflow chạy qua nhiều nguồn, operator, queue, state store và sink. Lỗi có thể xuất hiện ở từng phần của đồ thị, nhưng phạm vi ảnh hưởng và cách khôi phục không giống nhau. Một bản ghi sai schema thường chỉ cần cách ly bản ghi đó; một operator có bug có thể làm hỏng mọi bản ghi đi qua nó; một broker hoặc node bị lỗi có thể làm gián đoạn cả partition hay toàn bộ job.

Phân loại lỗi theo **đối tượng bị lỗi và phạm vi ảnh hưởng** giúp chọn đúng hành động: từ chối bản ghi, retry một thao tác, cách ly dữ liệu, restart operator, khôi phục checkpoint hay phục hồi hạ tầng. Nếu xử lý mọi exception bằng cùng một chính sách retry, pipeline có thể lặp vô hạn với dữ liệu sai, làm tăng tải lên dịch vụ đang hỏng hoặc che giấu lỗi logic.

Bài học thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào ba lớp lỗi chính: lỗi bản ghi, lỗi toán tử và lỗi hạ tầng; cách phân biệt lỗi tạm thời với lỗi lâu dài; và cách bảo toàn dữ liệu, state cùng tiến độ xử lý trong quá trình phục hồi.

## 1. Ba lớp lỗi trong một pipeline

Xét pipeline đọc sự kiện đơn hàng, kiểm tra dữ liệu, cập nhật state và ghi kết quả:

```mermaid
flowchart LR
    S["Source / broker"] --> D["Decode + validate"]
    D --> O["Business operator"]
    O --> ST[("State backend")]
    O --> K["Sink / database"]
    S -. "Infrastructure failure" .-> S
    D -. "Record failure" .-> D
    O -. "Operator failure" .-> O
```

| Lớp lỗi | Đối tượng lỗi | Ví dụ | Phạm vi ảnh hưởng thường gặp |
| --- | --- | --- | --- |
| **Record failure** | Một bản ghi hoặc một sự kiện | JSON hỏng, thiếu trường bắt buộc, giá trị ngoài miền nghiệp vụ | Một event, đôi khi một nhóm event liên quan |
| **Operator failure** | Logic hoặc instance của operator | Null dereference, bug chuyển trạng thái, state không nhất quán, lỗi xử lý batch | Một callback, task, partition hoặc toàn bộ job tùy cách lỗi lan truyền |
| **Infrastructure failure** | Tài nguyên hoặc dịch vụ nền tảng | Node mất kết nối, broker/storage ngừng hoạt động, disk đầy, network partition | Một worker, một vùng triển khai hoặc toàn hệ thống |

Đây là phân loại theo nơi phát sinh và phạm vi tác động, không chỉ theo tên exception. Ví dụ, timeout gọi database có thể là lỗi phụ thuộc tạm thời trong operator, còn database cluster mất kết nối là sự cố hạ tầng. Hai tình huống có thể tạo ra cùng một exception type nhưng cần cách xử lý khác nhau.

### Không phải mọi lỗi đều thuộc đúng một lớp

Một sự cố có thể tạo ra chuỗi lỗi:

1. Storage bị chậm khiến thao tác ghi trong operator timeout.
2. Operator retry liên tục làm queue tăng.
3. Buffer đầy và source bị backpressure.
4. Worker hết memory rồi bị restart.

Nguyên nhân gốc là hạ tầng storage, nhưng triệu chứng xuất hiện ở operator và queue. Cần ghi nhận cả **root cause** lẫn **observed failure** để tránh chỉ xử lý triệu chứng.

## 2. Lỗi bản ghi (record-level failure)

Record failure xảy ra khi một event cụ thể không thể được giải mã, xác thực hoặc xử lý theo hợp đồng dữ liệu. Bản ghi thường là đơn vị nhỏ nhất có thể cách ly mà không làm dừng các bản ghi khác.

### Nhóm lỗi bản ghi thường gặp

| Nhóm | Ví dụ | Xử lý thường phù hợp |
| --- | --- | --- |
| Encoding / parsing | Byte sequence không hợp lệ, JSON/XML sai cú pháp | Reject hoặc quarantine với raw payload |
| Schema | Thiếu field bắt buộc, kiểu dữ liệu không tương thích | Reject, schema compatibility hoặc migration |
| Validation | Amount âm, timestamp không hợp lệ, ID rỗng | Reject theo rule và ghi lý do |
| Business rule | Trạng thái đơn hàng không cho phép chuyển tiếp | Reject, chờ event bổ sung hoặc xử lý nghiệp vụ riêng |
| Reference data | Mã sản phẩm hoặc tài khoản không tồn tại | Retry có giới hạn nếu dữ liệu tham chiếu có thể đến sau; nếu không thì quarantine |
| Payload limit | Bản ghi vượt giới hạn kích thước | Reject hoặc chuyển sang luồng xử lý payload lớn |

Một bản ghi sai cú pháp thường không trở nên hợp lệ chỉ vì retry. Ngược lại, một bản ghi tham chiếu tới tài khoản vừa được tạo có thể hợp lệ sau khi dữ liệu tham chiếu được đồng bộ. Phân loại cần xét khả năng lỗi tự biến mất theo thời gian.

### Poison record

**Poison record** là bản ghi luôn làm cùng một bước xử lý thất bại. Nếu pipeline retry bản ghi đó vô hạn, nó có thể chiếm worker, chặn các bản ghi sau trong cùng partition, làm checkpoint không tiến và tạo log/alert lặp lại. Restart không giải quyết được vấn đề vì bản ghi vẫn được replay.

Poison record cần được nhận diện bằng event ID, source partition/offset hoặc fingerprint của payload. Sau số lần thử được giới hạn, hệ thống nên cách ly bản ghi và cho luồng chính tiếp tục nếu semantics nghiệp vụ cho phép.

### Dead-letter queue và quarantine

Dead-letter queue (DLQ) lưu bản ghi không thể xử lý trong luồng chính để kiểm tra, sửa và replay sau. Một dead-letter envelope hữu ích thường có:

- Raw payload hoặc tham chiếu tới payload bền vững;
- Event ID và source partition/offset;
- Tên source, operator và phiên bản schema;
- Error code, exception class và thông báo đã loại bỏ dữ liệu nhạy cảm;
- Attempt count và thời điểm xử lý;
- Correlation ID, trace ID và checkpoint/epoch liên quan.

DLQ không phải nơi bỏ mọi exception. Nó phù hợp với lỗi có thể cô lập theo bản ghi. Nếu operator đang gặp bug hoặc state backend mất kết nối, đẩy toàn bộ traffic vào DLQ sẽ che giấu sự cố và có thể làm mất khả năng phục hồi đúng.

### Không xác nhận offset trước khi quarantine bền vững

Nếu source là broker có offset, chỉ commit/ack bản ghi sau khi:

1. Bản ghi đã được xử lý thành công; hoặc
2. Bản ghi lỗi đã được ghi bền vững vào DLQ/quarantine theo hợp đồng.

Nếu commit offset trước khi DLQ ghi thành công, một sự cố ngay sau đó có thể làm mất bản ghi. Nếu DLQ ghi thành công nhưng offset chưa commit, replay có thể tạo bản sao trong DLQ; khi đó DLQ cần idempotency key hoặc cơ chế dedup.

## 3. Lỗi toán tử (operator-level failure)

Operator failure xảy ra trong quá trình chạy logic của một node: map, filter, join, aggregate, window, stateful processor hoặc sink adapter. Lỗi có thể do code, state, concurrency hoặc phụ thuộc bên ngoài.

### Các nhóm lỗi toán tử

| Nhóm | Ví dụ | Tín hiệu nhận biết |
| --- | --- | --- |
| Logic / programming bug | Null dereference, index sai, invariant bị vi phạm | Lặp lại với cùng input hoặc cùng code path |
| State inconsistency | Counter âm ngoài dự kiến, version gap, state deserialize lỗi | Có thể ảnh hưởng nhiều event cùng key |
| Concurrency | Race condition, deadlock, lost update | Không ổn định theo tải hoặc thứ tự thread |
| Serialization / schema evolution | State snapshot cũ không tương thích code mới | Thường xuất hiện khi deploy/restore |
| External dependency | API timeout, database overload, connection reset | Có thể hồi phục sau một khoảng thời gian |
| Resource pressure | Queue tăng, heap/native memory tăng, thread pool cạn | Thường đi cùng latency và backpressure |

### Lỗi tạm thời và lỗi xác định

Operator cần phân biệt:

- **Transient failure:** có khả năng thành công nếu thử lại sau, như timeout ngắn, connection reset hoặc rate limit có retry-after.
- **Permanent/deterministic failure:** cùng code và input sẽ tiếp tục thất bại, như bug logic, schema không hỗ trợ hoặc vi phạm invariant.
- **Unknown failure:** chưa đủ bằng chứng để quyết định; cần giới hạn retry và giữ đủ thông tin để điều tra.

Retry một lỗi xác định nhiều lần chỉ lặp lại cùng kết quả. Restart task cũng không sửa bug logic; nó chỉ khởi chạy lại cùng code với cùng dữ liệu/state. Nếu lỗi luôn tái diễn tại cùng offset, có thể đó là poison record hoặc deterministic operator bug.

### Phạm vi cô lập của operator

Tùy runtime, operator có thể chạy trong một callback trên một event, một task xử lý một partition, một task xử lý nhiều key, một process chứa nhiều operator hoặc một job phân tán gồm nhiều worker.

Lỗi trong một callback có thể được bắt và chuyển thành record failure nếu nguyên nhân gắn với event đó. Lỗi làm hỏng state hoặc invariant của operator thường cần fail task để tránh tiếp tục phát kết quả sai. Không nên bắt mọi `Throwable` rồi bỏ qua, vì lỗi nghiêm trọng có thể khiến runtime tiếp tục chạy với state không còn đáng tin cậy.

## 4. Lỗi hạ tầng (infrastructure failure)

Infrastructure failure phát sinh từ tài nguyên hoặc dịch vụ mà pipeline phụ thuộc. Chúng có thể làm nhiều operator cùng thất bại dù code xử lý dữ liệu không đổi.

### Nhóm sự cố hạ tầng

| Thành phần | Sự cố | Tác động có thể có |
| --- | --- | --- |
| Compute / worker | Process crash, máy mất điện, container bị kill | Task mất và cần được schedule lại |
| Network | Partition, DNS lỗi, packet loss, connection reset | Source, state store hoặc sink không truy cập được |
| Broker / source | Broker unavailable, leader change, partition tạm mất | Đọc dữ liệu bị gián đoạn hoặc retry |
| State backend | Storage unavailable, disk full, snapshot lỗi | Không checkpoint/restore được hoặc state read/write thất bại |
| Sink / database | Database failover, connection pool cạn, write timeout | Output bị chậm, không rõ commit đã xảy ra hay chưa |
| Resource manager | Không cấp được slot, quota cạn, autoscaling lỗi | Task không khởi động hoặc thiếu capacity |
| Clock / coordination | Clock skew, coordinator unavailable | Timeout, lease hoặc tiến độ checkpoint bất thường |

### Phân biệt lỗi hạ tầng với lỗi do operator gây quá tải

Một worker hết memory có thể là sự cố node, nhưng cũng có thể do operator giữ state không giới hạn hoặc tạo unbounded queue. Cần xem xu hướng trước khi lỗi xảy ra:

- Heap tăng đều theo số event: nghi ngờ state/queue leak;
- Memory tăng đột ngột trên mọi worker: có thể là traffic burst hoặc payload bất thường;
- Một worker tăng cao hơn nhiều worker khác: có thể là hot key hoặc partition skew;
- Disk đầy ở state backend: có thể do snapshot retention hoặc cleanup lỗi;
- Nhiều service timeout cùng lúc: có thể là network hoặc hạ tầng chung.

Restart có thể giải phóng tài nguyên tạm thời nhưng không khắc phục nguyên nhân gốc như state leak, queue vô hạn hoặc workload vượt capacity.

## 5. Ma trận quyết định: reject, retry, restart hay recover

Không có một chính sách duy nhất cho mọi lỗi. Có thể dùng ma trận sau làm điểm bắt đầu:

| Tình huống | Hành động đầu tiên | Nếu vẫn thất bại |
| --- | --- | --- |
| Payload không parse được | Reject/quarantine record | DLQ và alert theo tỷ lệ |
| Vi phạm business rule | Reject hoặc chờ điều kiện nghiệp vụ | Side output/reconciliation |
| Dependency timeout ngắn | Retry có giới hạn và backoff | Circuit breaker, giảm demand hoặc fail task |
| Rate limit | Tôn trọng retry-after, điều tiết concurrency | Backpressure và alert |
| Bug operator lặp lại | Fail task/job, giữ offset và state có thể phục hồi | Sửa code rồi replay |
| State invariant bị hỏng | Dừng phạm vi bị ảnh hưởng, bảo toàn snapshot/log | Restore checkpoint hoặc rebuild state |
| Worker/node crash | Scheduler restart task trên worker khỏe | Restore state và replay dữ liệu chưa commit |
| Broker/storage outage | Retry kết nối có backoff, giữ checkpoint | Chờ hạ tầng phục hồi, tránh ack tiến độ quá sớm |
| Disk full / capacity exhausted | Giảm admission, giải phóng theo retention an toàn | Mở rộng hoặc sửa cấu hình/tài nguyên |

Quyết định nên dựa trên **khả năng phục hồi**, **phạm vi lỗi**, **tính đúng đắn của state** và **hợp đồng dữ liệu**. Nếu không chắc lỗi thuộc lớp nào, giới hạn số lần retry, giữ nguyên thông tin chẩn đoán và nâng cấp mức độ xử lý khi vượt ngưỡng.

## 6. Retry có giới hạn và backoff

Retry phù hợp với lỗi tạm thời. Một chiến lược thường dùng là exponential backoff có jitter:

\[
delay_n = \min(cap,\ base \times 2^{n-1}) + jitter
\]

Trong đó base là khoảng chờ ban đầu, n là lần thử, cap là giới hạn delay và jitter là thành phần ngẫu nhiên để nhiều worker không retry đồng loạt.

Ví dụ với base 200 ms và cap 5 s, các khoảng chờ cơ sở tăng dần 200 ms, 400 ms, 800 ms, 1,6 s, 3,2 s rồi tối đa 5 s. Jitter phân tán thời điểm retry để giảm retry storm.

### Các giới hạn cần có

- Maximum attempts: số lần thử tối đa cho một thao tác hoặc event;
- Maximum elapsed time: tổng thời gian retry không vượt deadline;
- Backoff cap: khoảng chờ không tăng vô hạn;
- Concurrency limit: số retry đồng thời có giới hạn;
- Retry budget: tỷ lệ/tổng số retry được phép trong một khoảng thời gian;
- Cancellation: ngừng retry khi job/task bị hủy hoặc deadline đã hết.

Không retry lỗi validation, lỗi permission cố định, schema không tương thích hoặc bug xác định nếu không có thay đổi nào làm nguyên nhân biến mất. Với HTTP 429 hoặc lỗi có Retry-After, ưu tiên tuân thủ thời điểm được yêu cầu thay vì retry dồn dập.

### Tránh retry lồng nhau

Nếu client database tự retry 3 lần, operator retry 5 lần và workflow bên ngoài retry 4 lần, một thao tác logic có thể tạo đến 60 lần gọi. Hãy xác định lớp nào sở hữu retry, tổng deadline và tổng attempt budget. Các lớp thấp hơn nên trả lỗi có phân loại để lớp điều phối quyết định.

### Không chặn event loop khi backoff

Trong pipeline reactive hoặc event-loop, gọi `Thread.sleep()` trong callback sẽ chiếm thread xử lý và làm các event khác bị nghẽn. Nên dùng scheduler/timer bất đồng bộ để lên lịch retry, giữ giới hạn số tác vụ in-flight và truyền backpressure về upstream.

## 7. Dead-letter queue, quarantine và replay

DLQ là cơ chế cô lập bản ghi; quarantine là vùng giữ dữ liệu hoặc state cần kiểm tra; replay là quá trình đưa dữ liệu đã lưu trở lại pipeline sau khi nguyên nhân được xử lý.

### Một dead-letter envelope nên có gì?

| Trường | Mục đích |
| --- | --- |
| eventId | Nhận diện bản ghi và deduplicate |
| source, partition, offset | Xác định vị trí dữ liệu gốc |
| rawPayload hoặc payloadRef | Giữ dữ liệu để phân tích/replay |
| schemaVersion | Xác định cách decode |
| operator, operatorVersion | Xác định nơi và phiên bản xử lý lỗi |
| errorCode, errorClass | Phân loại nguyên nhân |
| attemptCount, firstFailedAt, lastFailedAt | Theo dõi retry |
| correlationId, traceId | Liên kết log và trace |

Không ghi password, token, dữ liệu cá nhân hoặc secret vào DLQ/log nếu không có chính sách bảo vệ phù hợp. Có thể lưu payload trong storage kiểm soát truy cập và chỉ ghi reference vào envelope.

### Quy trình replay an toàn

1. Xác định nguyên nhân và sửa dữ liệu hoặc code.
2. Chọn tập event cần replay theo source offset, event ID hoặc khoảng thời gian.
3. Giữ metadata gốc để audit và trace.
4. Replay vào luồng có idempotency key/version rõ ràng.
5. So sánh số bản ghi nhận, thành công, bị từ chối và còn lỗi.
6. Chỉ đóng incident khi dữ liệu được xử lý hoặc có quyết định nghiệp vụ về phần không thể phục hồi.

Replay không nên làm lẫn dữ liệu lịch sử vào luồng realtime mà không có marker. Có thể dùng replay topic/stream riêng, gắn replay batch ID và giữ thứ tự theo key nếu state phụ thuộc thứ tự.

## 8. Restart, checkpoint và replay source

Khi operator hoặc worker không thể tiếp tục an toàn, runtime có thể restart task và khôi phục state từ checkpoint. Một checkpoint nhất quán thường phối hợp state của operator, source offsets/sequence, dữ liệu in-flight giữa các operator nếu runtime yêu cầu, tiến độ epoch/barrier và trạng thái commit của sink hoặc transaction.

```mermaid
flowchart TD
    E["Failure detected"] --> S["Stop affected task/region"]
    S --> C["Load latest consistent checkpoint"]
    C --> R["Restore operator state"]
    R --> P["Recreate source positions"]
    P --> D["Replay uncommitted input"]
    D --> K["Resume processing"]
    K --> M["Commit/checkpoint new progress"]
```

Nếu state được khôi phục từ checkpoint tại thời điểm T nhưng source offset lại bắt đầu sau T, dữ liệu có thể bị bỏ sót. Nếu source replay từ trước T mà sink không idempotent, output có thể bị ghi trùng. Khôi phục phải giữ quan hệ nhất quán giữa state, source progress và external side effect.

### Restart scope

| Phạm vi | Khi phù hợp | Trade-off |
| --- | --- | --- |
| Restart một task/operator | Lỗi cô lập, state và input của task có thể restore độc lập | Ít gián đoạn nhưng cần bảo đảm cạnh và state ownership |
| Restart một region/subgraph | Nhiều operator phụ thuộc cùng bị ảnh hưởng | Khôi phục đồng bộ một vùng, phạm vi gián đoạn lớn hơn |
| Restart toàn job | Checkpoint hoặc coordination chung bị ảnh hưởng | Đơn giản hóa nhất quán toàn graph nhưng thời gian phục hồi lớn |

Tên gọi và khả năng restart phụ thuộc runtime. Điều quan trọng là xác định phạm vi state và dependency phải khôi phục cùng nhau.

### Retry và restart khác nhau

- Retry thử lại một thao tác hoặc một event trong cùng task.
- Restart tạo lại task/process và có thể khôi phục state từ checkpoint.
- Replay đọc lại dữ liệu từ source hoặc DLQ.
- Rebuild tính lại state từ log/snapshot khi checkpoint không còn dùng được.

Các hành động này có thể phối hợp nhưng không thay thế cho nhau. Restart một operator không đảm bảo dữ liệu lỗi được sửa; replay không đảm bảo side effect không trùng; retry không sửa state đã hỏng.

## 9. Idempotency và exactly-once effects

Trong hệ thống phân tán, timeout không cho biết chắc thao tác đã thất bại. Ví dụ sink đã commit giao dịch nhưng phản hồi bị mất; worker thấy timeout và retry. Nếu sink không idempotent, cùng một output có thể được ghi hai lần.

### Idempotent operation

Một thao tác idempotent cho cùng kết quả quan sát khi được áp dụng lặp lại với cùng identity/version. Ví dụ upsert theo event ID, ghi kết quả theo khóa và version, dùng idempotency key cho API thanh toán hoặc ghi output và checkpoint trong cùng transaction nếu nền tảng hỗ trợ.

Một phép cộng balance = balance + delta không tự idempotent. Nếu retry cùng delta hai lần, số dư bị cộng hai lần. Có thể lưu event ID đã áp dụng cùng transaction hoặc dùng sequence/version để từ chối bản ghi trùng.

### Exactly-once là hợp đồng xuyên suốt

Checkpoint của engine chỉ giải quyết một phần bài toán. Để side effect chỉ được quan sát một lần, cần phối hợp source có offset/sequence replay được, state backend snapshot nhất quán, operator deterministic hoặc có kiểm soát side effect, sink hỗ trợ transaction/idempotency/commit protocol và recovery biết chính xác phần nào đã commit.

Nếu một thành phần ngoài pipeline không hỗ trợ transaction hoặc idempotency, cần nói rõ semantics thực tế có thể là at-least-once và thiết kế dedup/reconciliation tương ứng.

## 10. Failure isolation, supervision và backpressure

Failure isolation giới hạn phạm vi lỗi để một event hoặc một operator không làm dừng toàn bộ đồ thị khi không cần thiết.

### Các ranh giới cô lập

- **Record boundary:** bắt lỗi decode/validation cho từng event; chuyển bản ghi lỗi sang reject/DLQ.
- **Operator boundary:** bắt lỗi phụ thuộc tạm thời; bảo vệ invariant; fail task khi state không đáng tin cậy.
- **Task/region boundary:** restart các operator có state/dependency liên quan.
- **Job boundary:** fail toàn graph khi consistency hoặc coordination toàn cục bị mất.
- **Infrastructure boundary:** điều phối failover, reschedule và khôi phục service/tài nguyên.

Không nên cô lập lỗi bằng cách bỏ qua exception rồi tiếp tục cập nhật state. Nếu một delta đã cập nhật một phần state nhưng chưa phát output tương ứng, tiếp tục xử lý có thể làm state và output lệch nhau.

### Backpressure khi downstream lỗi

Khi sink chậm hoặc lỗi, queue phía trước tăng occupancy; bounded buffer đạt ngưỡng; producer bị block, giảm demand hoặc nhận reject theo policy. Nếu dùng unbounded queue, pipeline có thể tiếp tục nhận dữ liệu trong khi downstream không tiêu thụ, dẫn tới memory exhaustion. Backpressure bảo vệ tài nguyên nhưng không sửa lỗi sink; cần retry có giới hạn, circuit breaker hoặc failover.

### Circuit breaker

Circuit breaker tạm ngừng gọi dependency khi tỷ lệ lỗi vượt ngưỡng:

- **Closed:** cho phép request bình thường;
- **Open:** từ chối hoặc fail-fast request trong thời gian cooldown;
- **Half-open:** cho một số request thử để xác định dependency đã phục hồi chưa.

Circuit breaker tránh retry storm và giúp downstream có thời gian phục hồi. Nó nên kết hợp timeout, bulkhead/concurrency limit và chính sách lưu/điều tiết dữ liệu.

## 11. Ví dụ Java 17: phân loại kết quả xử lý bản ghi

Ví dụ sau tách kết quả thành ba trạng thái: accepted, rejected và retryable. Nó minh họa ranh giới bản ghi; việc retry thực tế do scheduler/worker quản lý.

```java
public final class RecordBoundary {
    record InputRecord(String eventId, long amount) {}

    sealed interface Outcome
        permits Accepted, Rejected, RetryableFailure {}

    record Accepted(String eventId) implements Outcome {}
    record Rejected(String eventId, String reason) implements Outcome {}
    record RetryableFailure(String eventId, String reason) implements Outcome {}

    interface Sink {
        void write(InputRecord record) throws TransientDependencyException;
    }

    static final class TransientDependencyException extends Exception {
        TransientDependencyException(String message) {
            super(message);
        }
    }

    static Outcome process(InputRecord record, Sink sink) {
        if (record.eventId() == null || record.eventId().isBlank()) {
            return new Rejected(null, "missing eventId");
        }
        if (record.amount() < 0) {
            return new Rejected(record.eventId(), "amount must be non-negative");
        }

        try {
            sink.write(record);
            return new Accepted(record.eventId());
        } catch (TransientDependencyException error) {
            return new RetryableFailure(
                record.eventId(), error.getMessage()
            );
        }
    }
}
```

Caller có thể xử lý từng outcome:

```java
RecordBoundary.Outcome outcome = RecordBoundary.process(record, sink);
if (outcome instanceof RecordBoundary.Accepted accepted) {
    acknowledgeSource(accepted.eventId());
} else if (outcome instanceof RecordBoundary.Rejected rejected) {
    writeToDurableDeadLetterQueue(rejected);
} else if (outcome instanceof RecordBoundary.RetryableFailure retryable) {
    scheduleBoundedRetry(retryable);
}
```

Các method acknowledgeSource, writeToDurableDeadLetterQueue và scheduleBoundedRetry đại diện cho adapter của runtime, không phải API JDK. Ví dụ dùng sealed interface và record, đều có trong Java 17.

Điểm quan trọng là lỗi validation trở thành kết quả reject gắn với bản ghi; lỗi dependency tạm thời trở thành retryable outcome. Lỗi logic ngoài dự kiến vẫn cần được ghi nhận và có thể làm task fail để tránh tiếp tục với state không an toàn.

## 12. Lỗi trong batch và side effect một phần

Batch operator gom nhiều event thành một lần xử lý để giảm overhead. Khi một batch lỗi, cần xác định mức độ thành công của từng phần tử:

- **Atomic batch:** toàn bộ batch commit hoặc rollback cùng nhau;
- **Partial success:** một số phần tử đã thành công, phần còn lại thất bại;
- **Unknown outcome:** sink timeout nên worker không biết thao tác đã commit hay chưa.

Nếu batch gồm 100 event và sink ghi thành công 60 event trước khi connection bị ngắt, retry cả batch có thể ghi trùng 60 event đầu. Nếu bỏ cả batch, 40 event còn lại có thể bị mất. Cần hợp đồng rõ về transaction, kết quả từng phần tử hoặc idempotency key.

### Cách xử lý batch failure

1. Nếu sink hỗ trợ transaction nguyên tử, rollback hoặc commit toàn batch theo hợp đồng.
2. Nếu sink trả kết quả từng phần tử, chỉ retry các phần tử thất bại và giữ lại trạng thái thành công.
3. Nếu kết quả commit không rõ, retry bằng idempotency key hoặc truy vấn trạng thái trước khi ghi lại.
4. Nếu một event làm cả batch lỗi, có thể tách batch để cô lập poison record, nhưng chỉ khi thao tác tách không tạo side effect trùng.
5. Ghi nhận batch ID, event IDs, số phần tử thành công/thất bại và sink transaction ID để đối soát.

Không nên mặc định một exception ở batch nghĩa là mọi event trong batch đều thất bại. Cũng không nên tự động chia nhỏ và retry một batch có side effect không idempotent.

## 13. Quan sát lỗi và xác định nguyên nhân gốc

Log một exception đơn lẻ không đủ để phân loại lỗi trong pipeline phân tán. Cần gắn lỗi với vị trí và tiến độ xử lý:

| Dữ liệu chẩn đoán | Câu hỏi cần trả lời |
| --- | --- |
| Job, operator, task/worker ID | Lỗi phát sinh ở đâu? |
| Source, partition, offset/sequence | Bản ghi hoặc vùng dữ liệu nào bị ảnh hưởng? |
| Event ID, key, schema version | Có phải một poison record hoặc một key cụ thể? |
| Attempt count và retry delay | Lỗi lặp bao nhiêu lần, có retry storm không? |
| Checkpoint ID, epoch, watermark | Pipeline đã phục hồi tới tiến độ nào? |
| Exception class, error code, root cause | Lỗi dữ liệu, logic hay dependency? |
| Trace/correlation ID | Các lỗi ở source, operator và sink có cùng một request không? |
| State size, queue occupancy, memory, CPU | Có dấu hiệu nghẽn hoặc cạn tài nguyên không? |

### Metric cần theo dõi

- Record accepted, rejected, quarantined và DLQ write failure;
- Operator failure count theo operator/version và partition;
- Retry attempts, retry exhausted, retry delay và circuit breaker state;
- Task/job restart count và recovery duration;
- Checkpoint success/failure, duration, size và age của checkpoint gần nhất;
- Source lag, uncommitted offset và số event replay;
- Queue occupancy, backpressure time, throughput và latency p95/p99;
- Sink timeout, transaction conflict, duplicate suppression và partial batch failure;
- DLQ depth, oldest message age và replay success rate.

Đặt alert theo tỷ lệ và xu hướng thay vì chỉ theo tổng số lỗi. Một vài record validation bị reject có thể là bình thường; tỷ lệ reject tăng đột ngột sau một lần deploy có thể báo hiệu schema incompatibility. Một lần task restart có thể tự phục hồi; restart lặp liên tục cho thấy lỗi chưa được xử lý.

### Correlate thay vì chỉ đếm

Khi nhiều operator cùng timeout, hãy đối chiếu thời điểm với trạng thái broker, database, network và resource manager. Nếu chỉ một partition lỗi với cùng event ID, nghiêng về record hoặc key-specific issue. Nếu nhiều partition và nhiều dependency cùng lỗi, nghiêng về sự cố hạ tầng chung.

## 14. Quy trình xử lý sự cố

Một playbook có thể áp dụng theo trình tự:

1. **Xác định phạm vi:** một event, một key, một partition, một task hay toàn job?
2. **Bảo vệ dữ liệu:** xác nhận source offset, checkpoint và sink commit; không ack dữ liệu chưa được xử lý hoặc quarantine bền vững.
3. **Phân loại:** record failure, operator failure hay infrastructure failure; đánh dấu transient, deterministic hoặc unknown.
4. **Giảm tác động:** áp dụng backpressure, giới hạn retry, mở circuit breaker hoặc tạm dừng nguồn nếu cần.
5. **Chọn recovery:** reject/DLQ, retry, restart task/region/job, restore checkpoint hoặc rebuild state.
6. **Xác minh:** kiểm tra source lag, state consistency, output count, duplicate và DLQ.
7. **Đối soát:** so sánh input, output và trạng thái sink; xử lý phần chưa chắc chắn.
8. **Đóng sự cố:** lưu root cause, thời gian phục hồi, dữ liệu bị ảnh hưởng và biện pháp phòng ngừa.

### Ví dụ quyết định theo tình huống

| Dấu hiệu | Nhận định ban đầu | Hành động |
| --- | --- | --- |
| Một event luôn lỗi parse tại cùng offset | Record failure / poison record | Quarantine bền vững, commit offset theo hợp đồng, tiếp tục partition nếu an toàn |
| Mọi event cùng operator đều lỗi sau deploy | Operator bug hoặc schema/state incompatibility | Dừng task/job, giữ checkpoint, rollback/fix code rồi restore/replay |
| Nhiều worker timeout khi gọi cùng database | Dependency/infrastructure failure | Backoff, circuit breaker, giảm demand, kiểm tra database và connection pool |
| Một task restart liên tục với cùng state snapshot | Deterministic state/operator failure | Ngừng restart loop, giữ snapshot/log, điều tra invariant và schema |
| Sink timeout nhưng có thể đã commit | Unknown outcome | Tra cứu transaction/idempotency key trước khi retry |
| Queue tăng và heap tăng theo thời gian | Consumer chậm hoặc unbounded state/queue | Backpressure, tìm bottleneck, giới hạn admission và sửa nguyên nhân tăng state |

## 15. Kiểm thử khả năng chịu lỗi

Không nên chỉ kiểm thử đường chạy thành công. Dataflow cần được thử với lỗi có kiểm soát để xác minh ranh giới cô lập và semantics phục hồi.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Payload sai schema | Chỉ event đó bị reject/quarantine; event hợp lệ vẫn đi tiếp |
| Poison record trong một partition | Retry có giới hạn; DLQ bền vững; offset không bị commit quá sớm |
| Operator ném exception xác định | Task/job fail theo policy; không nuốt lỗi và phát output sai |
| Dependency timeout rồi phục hồi | Backoff có giới hạn, retry thành công, không retry storm |
| HTTP 429 / rate limit | Tuân thủ retry-after và giảm concurrency |
| Worker bị kill giữa lúc xử lý | Restore checkpoint và replay đúng phần chưa commit |
| Sink commit nhưng phản hồi bị mất | Retry không tạo side effect trùng |
| Batch partial success | Chỉ phần cần thiết được retry hoặc có thể đối soát |
| State backend unavailable | Checkpoint/write failure được phát hiện; state không bị đánh dấu thành công giả |
| Disk full hoặc queue đầy | Backpressure/overflow policy bảo vệ tài nguyên và phát alert |
| Partition/network tạm mất | Task phục hồi, source progress không bị bỏ sót |
| Deploy schema mới | Snapshot cũ được restore/migrate hoặc deploy bị chặn an toàn |

### Đo thời gian phục hồi

Nên đo:

- **Detection time:** từ lúc lỗi bắt đầu đến lúc hệ thống nhận diện;
- **Mitigation time:** thời gian để ngăn lỗi lan rộng;
- **Recovery time:** thời gian để pipeline xử lý lại ổn định;
- **Data reconciliation time:** thời gian xác minh không mất hoặc ghi trùng dữ liệu.

Một task restart thành công chưa có nghĩa dữ liệu đã được khôi phục đầy đủ. Cần xác nhận source lag trở lại bình thường, checkpoint mới được tạo và output đối soát đúng.

## 16. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Retry mọi exception | Lỗi xác định lặp vô hạn, retry storm | Phân loại lỗi và đặt retry budget |
| Đẩy mọi lỗi vào DLQ | Che giấu bug operator hoặc sự cố hạ tầng | Chỉ quarantine lỗi có thể cô lập theo record |
| Commit source offset trước khi xử lý/DLQ bền vững | Có thể mất dữ liệu | Ack sau khi output hoặc quarantine đã được xác nhận |
| Restart liên tục cùng một lỗi xác định | Crash loop, checkpoint không tiến | Dừng restart loop, giữ chẩn đoán và sửa nguyên nhân |
| Bắt mọi Throwable rồi bỏ qua | Runtime có thể tiếp tục với state hỏng | Chỉ bắt lỗi dự kiến; để lỗi nghiêm trọng fail theo supervision policy |
| Retry lồng nhau ở nhiều lớp | Số lần gọi tăng theo cấp số nhân | Chọn một retry owner và chia sẻ deadline/budget |
| Dùng Thread.sleep trong event loop | Chặn worker và làm nghẽn pipeline | Lên lịch retry bất đồng bộ |
| Retry batch sau partial commit mà không idempotency | Ghi trùng side effect | Transaction, per-item result hoặc idempotency key |
| Coi restart là sửa được memory leak | Sự cố quay lại sau một thời gian | Sửa state/queue growth và giới hạn tài nguyên |
| Chỉ log exception message | Không xác định được partition, offset và root cause | Thêm event ID, operator, checkpoint, attempt và trace context |
| Coi checkpoint là bảo đảm exactly-once toàn hệ thống | Sink ngoài có thể vẫn ghi trùng | Phối hợp source, state backend và sink commit protocol |

## 17. Bài tập tự kiểm tra

**Câu 1.** Một JSON sai cú pháp luôn làm cùng một event lỗi tại cùng offset. Đây thường là loại lỗi nào và nên xử lý ra sao?

*Đáp án:* Record failure/poison record. Không retry vô hạn; lưu raw payload và metadata vào DLQ bền vững, sau đó xử lý offset theo hợp đồng source.

**Câu 2.** Sau một lần deploy, tất cả event đi qua một operator đều gây NullPointerException. Có nên đưa từng event vào DLQ không?

*Đáp án:* Không. Dấu hiệu nghiêng về operator bug. Cần fail task/job theo policy, giữ checkpoint và source progress, sửa code rồi restore/replay.

**Câu 3.** Database timeout nhưng có thể đã commit transaction. Retry ngay có an toàn không?

*Đáp án:* Không nếu thao tác không idempotent. Cần tra cứu transaction hoặc retry với idempotency key/version để tránh side effect trùng.

**Câu 4.** Worker bị kill khi đang xử lý. Những trạng thái nào cần phối hợp khi khôi phục?

*Đáp án:* Operator state, source offset/sequence, dữ liệu in-flight nếu runtime yêu cầu, epoch/checkpoint progress và trạng thái commit của sink.

**Câu 5.** Một dependency trả rate limit. Nên retry với tần suất tối đa hay điều tiết?

*Đáp án:* Tuân thủ retry-after, dùng backoff/jitter, giới hạn concurrency và truyền backpressure để tránh làm dependency quá tải thêm.

**Câu 6.** Vì sao task restart thành công chưa đủ chứng minh incident đã được xử lý?

*Đáp án:* Cần xác nhận state và source progress nhất quán, dữ liệu replay không mất/trùng, sink output đúng và pipeline đã tạo checkpoint mới.

## Ghi nhớ

**Record failure** thường gắn với một event và có thể reject hoặc quarantine; **operator failure** gắn với logic/state của node và có thể cần fail task/job; **infrastructure failure** ảnh hưởng tài nguyên hoặc dịch vụ nền tảng và thường cần failover, retry có backoff hoặc restore. Hãy phân biệt lỗi transient với lỗi deterministic trước khi chọn retry.

Một pipeline có khả năng phục hồi cần ranh giới cô lập rõ, DLQ bền vững, retry có giới hạn, backpressure, checkpoint nhất quán và sink idempotent/transactional. Sau restart hoặc replay, phải đối soát source progress, state và output. Khôi phục chỉ hoàn tất khi dữ liệu được bảo toàn và luồng xử lý trở lại ổn định, không chỉ khi process đã chạy lại.
