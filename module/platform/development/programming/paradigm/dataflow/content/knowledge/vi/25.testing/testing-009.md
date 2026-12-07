# Tiêm lỗi, phát lại dữ liệu và kiểm tra trạng thái sau khôi phục

## 1. Vì sao cần kiểm thử phục hồi?

Một dataflow pipeline có thể chạy đúng trong điều kiện bình thường nhưng vẫn làm mất dữ liệu hoặc tạo kết quả trùng khi source, operator, network, checkpoint hoặc sink gặp sự cố. Kiểm thử phục hồi phải chứng minh hệ thống giữ được các invariant nghiệp vụ sau khi lỗi xảy ra và dữ liệu được phát lại.

Trong **DATAFLOW_PROGRAMMING**, công việc thường được chia thành nhiều stage nối bằng quan hệ phụ thuộc. Một event có thể đã được đọc từ source, cập nhật state trong operator, nằm trong queue, được gửi tới sink hoặc đã tạo side effect bên ngoài. Lỗi xảy ra ở mỗi ranh giới có thể dẫn tới kết quả khác nhau.

Kiểm thử cần trả lời:

- Nếu worker dừng sau khi đọc event nhưng trước khi cập nhật state, event có được đọc lại không?
- Nếu state đã cập nhật nhưng checkpoint chưa hoàn tất, runtime phục hồi từ trạng thái nào?
- Nếu sink đã ghi thành công nhưng source offset chưa được xác nhận, replay có tạo bản ghi trùng không?
- Nếu checkpoint bị hỏng hoặc storage không truy cập được, hệ thống chọn checkpoint nào?
- Nếu một partition bị chậm hoặc một event luôn gây lỗi, pipeline có bị kẹt không?
- Sau recovery, số lượng event, tổng giá trị, thứ tự theo key và side effect có còn đúng không?

**Tiêm lỗi (fault injection)** chủ động tạo lỗi tại một điểm có kiểm soát để kiểm tra hành vi của hệ thống. **Replay** chạy lại dữ liệu từ đầu, từ checkpoint hoặc từ offset đã chọn. **Recovery verification** đối chiếu state và output sau khi khôi phục với kết quả mong đợi.

```mermaid
flowchart TD
    A["Define invariants and fault model"] --> B["Run baseline pipeline"]
    B --> C["Capture checkpoint and offsets"]
    C --> D["Inject fault at a known boundary"]
    D --> E["Restart / restore"]
    E --> F["Replay required input range"]
    F --> G["Verify state, output and side effects"]
    G --> H{"All invariants hold?"}
    H -->|Yes| I["Record recovery evidence"]
    H -->|No| J["Find loss, duplicate or divergence"]
    J --> A
```

Bài học thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào việc kiểm chứng pipeline khi có lỗi, đặc biệt là sự nhất quán giữa source position, operator state, checkpoint, replay và sink.

Sau bài học, bạn có thể:

- Xây dựng fault model theo từng stage và failure boundary.
- Tiêm lỗi xác định và lỗi phân tán có kiểm soát.
- Thiết kế thử nghiệm quanh checkpoint, source offset và sink commit.
- Phát lại dữ liệu mà không tạo side effect trùng ngoài chính sách.
- Kiểm tra state bằng invariant, checksum, count, aggregate và event identity.
- Kiểm thử retry, timeout, backpressure, poison event và dead-letter queue.
- Phân biệt deterministic fault test với chaos experiment.
- Đo recovery time, replay throughput và độ trễ bắt kịp backlog.

## 2. Bắt đầu bằng invariant nghiệp vụ

Không thể kết luận recovery đúng chỉ vì process khởi động lại hoặc queue trở về rỗng. Trước tiên phải định nghĩa điều gì cần luôn đúng đối với dữ liệu và trạng thái.

Ví dụ pipeline xử lý giao dịch:

```text
Source: transaction events
  -> Validate
  -> Aggregate by accountId
  -> Persist ledger entry
  -> Publish account balance
```

Các invariant có thể gồm:

- mỗi event hợp lệ được áp dụng đúng một lần về mặt kết quả nghiệp vụ;
- event bị từ chối có lý do và không làm thay đổi số dư;
- số dư cuối bằng số dư ban đầu cộng tổng delta của các event được chấp nhận;
- event theo cùng account giữ thứ tự nghiệp vụ yêu cầu;
- source offset chỉ tiến qua dữ liệu đã được xử lý theo protocol;
- checkpoint chỉ được xem là hoàn tất khi state và source position nhất quán;
- replay không gửi payment, email hoặc notification trùng ngoài chính sách;
- event lỗi được retry hoặc đưa vào DLQ, không biến mất âm thầm.

### 2.1. Viết invariant thành phép kiểm tra

Ví dụ:

\[
Balance_{final}(a)=Balance_{initial}(a)+
\sum_{e\in Accepted(a)}e.delta
\]

Với mỗi account a, tính tổng delta từ tập event hợp lệ độc lập rồi so sánh với state sau recovery. Không dùng chính state của pipeline làm nguồn duy nhất để tạo expected result; như vậy có thể lặp lại cùng một lỗi trong cả actual và expected.

### 2.2. Kiểm tra cả positive và negative outcome

Một test chỉ xác nhận event hợp lệ đã được ghi là chưa đủ. Cần xác nhận event invalid, duplicate, unauthorized hoặc poison event không làm thay đổi state sai. Với mỗi loại lỗi, xác định event được retry, quarantine, skip có audit hay làm pipeline fail.

### 2.3. Xác định phạm vi exactly-once

“Exactly-once” cần được định nghĩa ở cấp độ kết quả quan sát được: một event có thể được giao nhiều lần nhưng sink chỉ áp dụng một lần; hoặc một transaction bao gồm source offset và sink commit được phối hợp. Không mặc định rằng framework checkpoint tự bảo đảm mọi HTTP call hoặc database side effect chỉ chạy một lần.

## 3. Xây dựng fault model

Fault model mô tả thành phần có thể lỗi, dạng lỗi, phạm vi ảnh hưởng và cách hệ thống dự kiến phản ứng. Dùng nó để chọn điểm tiêm lỗi thay vì ngẫu nhiên làm hỏng môi trường.

| Vùng | Dạng lỗi | Câu hỏi cần kiểm chứng |
|---|---|---|
| Source | Disconnect, timeout, partition unavailable | Có reconnect và tiếp tục từ đúng position không? |
| Source data | Duplicate, out-of-order, malformed event | Dedup, ordering và validation hoạt động thế nào? |
| Operator | Exception, crash, slow task | State và in-flight record được khôi phục ra sao? |
| Network | Delay, packet loss, partition, connection reset | Retry/backoff và timeout có giới hạn không? |
| Queue/buffer | Full, memory pressure, consumer chậm | Backpressure, drop hoặc spill policy có đúng không? |
| Checkpoint | Timeout, write failure, corrupt snapshot | Có bỏ checkpoint dở dang và restore bản hợp lệ không? |
| State backend | Read/write failure, disk full | State có bị đánh dấu hỏng hoặc phục hồi từ backup không? |
| Sink | Reject, timeout, commit ambiguity | Retry có tạo duplicate side effect không? |
| Runtime | Worker/process/node/zone crash | Scheduler và failover có khôi phục graph không? |
| Dependency | Rate limit, unavailable, slow response | Bulkhead, circuit breaker và retry budget có hiệu quả không? |
| Control plane | Coordinator/metadata unavailable | Checkpoint và task reassignment có an toàn không? |
| Clock | Clock skew, timestamp jump | Watermark, TTL và window có sai lệch không? |

### 3.1. Phân loại lỗi theo khả năng phục hồi

- **Transient:** lỗi tạm thời như network reset, service 503 hoặc broker leader change. Có thể retry có giới hạn.
- **Permanent:** lỗi dữ liệu hoặc quyền như schema invalid, authorization denied. Retry vô hạn không giải quyết được.
- **Ambiguous outcome:** client timeout sau khi gửi request nhưng không biết server đã commit hay chưa. Cần idempotency key hoặc truy vấn trạng thái.
- **Infrastructure failure:** process/node/storage/network hỏng. Cần restart, failover hoặc restore.
- **Byzantine/corruption:** dữ liệu hoặc response sai nhưng có vẻ hợp lệ. Cần validation, checksum và reconciliation.

### 3.2. Xác định failure boundary

Vẽ các điểm mà trạng thái hoặc side effect thay đổi:

1. Source đã đọc record.
2. Record đã vào queue.
3. Operator đã cập nhật state.
4. Checkpoint đã snapshot state.
5. Sink đã ghi record.
6. Sink transaction đã commit.
7. Source position đã được checkpoint/commit.
8. Consumer đã xác nhận output.

Tiêm lỗi ngay trước và ngay sau từng ranh giới để kiểm tra cả hai phía. Các trường hợp “đã commit nhưng chưa nhận ACK” thường quan trọng vì client không thể biết chắc side effect đã xảy ra hay chưa.

## 4. Deterministic fault injection và chaos testing

Hai cách tiếp cận bổ sung cho nhau:

| Cách tiếp cận | Đặc điểm | Mục tiêu |
|---|---|---|
| Deterministic fault injection | Lỗi được kích hoạt tại điểm, thời điểm hoặc số lần xác định | Tái hiện bug và kiểm tra invariant |
| Chaos experiment | Tạo lỗi trong môi trường tích hợp với phạm vi, thời lượng và điều kiện dừng rõ ràng | Kiểm tra khả năng chịu lỗi thực tế và tương tác hệ thống |

### 4.1. Bắt đầu bằng test xác định

Ví dụ luôn làm sink timeout sau event thứ 50. Test có thể lặp lại và so sánh kết quả sau recovery. Đây là cách tốt để phát hiện lỗi logic và tạo regression test.

### 4.2. Chaos không có nghĩa là phá tùy ý

Chaos experiment cần:

- giả thuyết rõ ràng, ví dụ mất một worker không làm mất event đã xác nhận;
- phạm vi giới hạn theo service, partition hoặc môi trường;
- baseline metric trước khi thử;
- thời gian chạy và điều kiện dừng;
- rollback/kill switch;
- người theo dõi và quyền can thiệp;
- tiêu chí pass/fail gắn với SLO.

Không chạy thử nghiệm gây mất dữ liệu hoặc gián đoạn production ngoài phạm vi đã được phê duyệt. Bài học này dùng môi trường local, test hoặc staging có dữ liệu giả lập.

### 4.3. Từ chaos finding thành regression test

Khi chaos experiment phát hiện một lỗi, tái hiện lỗi đó bằng fault injection xác định ở mức nhỏ nhất có thể. Sau khi sửa, giữ regression test để lỗi không quay lại.

## 5. Kiểm thử checkpoint và source position

Checkpoint là một ảnh chụp nhất quán của trạng thái cần thiết để tiếp tục xử lý. Với một dataflow runtime, checkpoint thường liên quan tới:

- operator state/keyed state;
- source position hoặc split/partition offset;
- timer, watermark và window state;
- metadata của graph/runtime;
- sink transaction hoặc commit handle nếu sink hỗ trợ giao thức phù hợp.

Một checkpoint chỉ nên được xem là hoàn tất sau khi runtime xác nhận toàn bộ phần cần thiết đã được lưu theo protocol. Snapshot đang ghi dở không được dùng như checkpoint hợp lệ.

### 5.1. Source offset và operator state phải nhất quán

Giả sử source có offset 100, 101, 102. Operator state đã tính tới event 101. Nếu checkpoint lưu state đã gồm event 101 nhưng source position lại trỏ về 101 để đọc lại, event 101 có thể được áp dụng lần nữa. Nếu source position nhảy tới 103 nhưng state mới chỉ gồm event 100, event 101 và 102 có thể bị bỏ qua.

Checkpoint phải tạo một consistent cut: source position và state phản ánh cùng một ranh giới xử lý.

```mermaid
flowchart LR
    S["Source offsets"] --> O["Operator state"]
    O --> K["Checkpoint barrier"]
    K --> P["Persist snapshot + positions"]
    P --> C{"Checkpoint complete?"}
    C -->|Yes| V["Eligible for restore"]
    C -->|No| D["Discard incomplete snapshot"]
```

### 5.2. Barrier và in-flight record

Trong runtime hỗ trợ barrier-based checkpoint, barrier đi qua graph để xác định ranh giới snapshot. Với nhiều input, operator cần phối hợp barrier và xử lý các record đã đến trước/sau barrier đúng semantics. Alignment hoặc unaligned checkpoint có cách xử lý in-flight data khác nhau.

Test nên tạo tải đồng thời ở nhiều input, cố tình làm một input chậm và xác minh checkpoint không bỏ sót record đang in-flight.

### 5.3. Kiểm tra checkpoint hỏng

Tiêm lỗi khi ghi snapshot, làm metadata thiếu hoặc mô phỏng storage không truy cập được. Xác minh runtime:

- không đánh dấu snapshot chưa hoàn tất là hợp lệ;
- vẫn giữ checkpoint gần nhất đã hoàn tất;
- báo rõ lỗi và nguyên nhân;
- không ghi đè bản checkpoint tốt bằng bản hỏng;
- có thể restore từ bản hợp lệ theo retention policy.

### 5.4. Kiểm tra compatibility khi restore

Thay đổi serializer, schema, operator ID hoặc topology có thể ảnh hưởng state restore. Cần test restore qua phiên bản nâng cấp, kiểm tra migration/compatibility và xác nhận key/state được gán đúng operator.

## 6. Replay từ đầu, checkpoint và offset

Replay có nhiều mức:

- **Full replay:** đọc lại toàn bộ event còn lưu từ điểm đầu đã chọn.
- **Checkpoint replay:** restore state từ checkpoint gần nhất rồi đọc tiếp từ source position đi kèm.
- **Offset replay:** đọc lại một range hoặc partition bắt đầu tại offset chỉ định.
- **Selective replay:** chỉ chạy lại một nhóm key, tenant hoặc event đã quarantine; cần bảo đảm không phá ordering và invariant liên quan.

### 6.1. Full replay

Full replay hữu ích để tái tạo state từ event history, kiểm tra logic mới hoặc đối soát. Nó có thể tốn nhiều thời gian và cần sink riêng hoặc chế độ dry-run để tránh tạo side effect production.

### 6.2. Checkpoint replay

Checkpoint replay thường giảm thời gian khôi phục: nạp state đã lưu rồi tiếp tục từ offset tương ứng. Cần xác minh checkpoint bao gồm đúng state, source position, watermark và metadata cần thiết.

### 6.3. Offset replay

Offset replay cho phép tái xử lý một đoạn dữ liệu. Trước khi thực hiện, phải biết offset là inclusive hay exclusive, thứ tự theo partition, retention còn đủ không và sink có dedup hay không.

### 6.4. Replay nhanh hơn tốc độ live

Replay có thể chạy nhanh hơn tốc độ phát ban đầu. Điều này giúp bắt kịp backlog nhưng cũng có thể làm quá tải sink hoặc dependency. Đặt rate limit, batch size và concurrency riêng cho replay; đo thời gian bắt kịp thay vì chỉ đo tốc độ đọc source.

## 7. At-least-once, at-most-once và effectively-once

Delivery semantics ảnh hưởng cách diễn giải kết quả sau replay.

| Semantics | Đặc điểm | Rủi ro |
|---|---|---|
| At-most-once | Event được thử xử lý tối đa một lần | Có thể mất event khi lỗi |
| At-least-once | Event được giao lại cho tới khi xác nhận theo policy | Có thể xử lý trùng |
| Exactly-once processing | Runtime phối hợp state/source để mỗi input ảnh hưởng state nhất quán một lần trong phạm vi giao thức | Không tự bao phủ mọi external side effect |
| Effectively-once outcome | Có thể replay nhiều lần nhưng kết quả quan sát được không bị nhân đôi nhờ transaction/dedup | Phụ thuộc sink và identity |

### 7.1. Retry không đồng nghĩa duplicate luôn an toàn

Nếu một API tạo hóa đơn đã commit nhưng response bị mất, retry cùng request có thể tạo hóa đơn thứ hai. Client cần idempotency key ổn định hoặc endpoint cho phép truy vấn kết quả theo request ID.

### 7.2. Exactly-once cần ranh giới rõ

Một runtime có thể bảo đảm state/operator và source position được khôi phục nhất quán, nhưng nếu sink là HTTP API không hỗ trợ idempotency hoặc transaction, side effect vẫn có thể lặp. Mô tả chính xác phạm vi guarantee thay vì nói chung rằng toàn pipeline exactly-once.

### 7.3. Transactional sink

Với sink hỗ trợ transaction/checkpoint integration, output có thể được commit chỉ khi checkpoint hoàn tất theo protocol. Test cần bao gồm prepare, commit, abort và coordinator failure; xác minh transaction chưa commit không lộ dữ liệu một phần.

## 8. Idempotency và deduplication khi replay

Idempotency nghĩa là áp dụng cùng một event nhiều lần vẫn cho cùng kết quả quan sát được như áp dụng một lần, trong phạm vi được định nghĩa.

### 8.1. Event identity

Mỗi event cần ID ổn định, chẳng hạn eventId, transactionId hoặc tổ hợp source partition và offset. Không tạo UUID mới mỗi lần replay vì như vậy sink không nhận ra đây là cùng một event.

### 8.2. Dedup state

Sink có thể lưu event ID đã xử lý trong cùng transaction với cập nhật nghiệp vụ. Nếu chỉ lưu event ID trong cache tạm, process restart có thể làm mất dedup state và duplicate xuất hiện trở lại.

### 8.3. Upsert và version check

Upsert theo business key có thể ngăn insert trùng nhưng chưa chắc ngăn side effect trùng. Với dữ liệu có version, sink có thể chỉ chấp nhận version lớn hơn version đã lưu. Cần định nghĩa cách xử lý event đến muộn hoặc replay ngược thứ tự.

### 8.4. Retention của dedup key

Dedup record phải được giữ ít nhất lâu bằng khoảng thời gian event có thể được replay. Nếu event có thể replay sau 30 ngày nhưng dedup key chỉ giữ 7 ngày, duplicate vẫn có thể xảy ra.

## 9. Kiểm tra trạng thái sau khôi phục

Sau khi job chạy lại, cần xác minh cả trạng thái nội bộ lẫn output bên ngoài. Không chỉ kiểm tra process đang RUNNING.

### 9.1. Kiểm tra state theo invariant

Với account aggregate:

\[
ExpectedBalance(a)=OpeningBalance(a)+
\sum_{e\in ValidEvents(a)}e.delta
\]

So sánh expected balance tính độc lập với state sau recovery. Nếu có rounding, dùng quy tắc decimal/precision nghiệp vụ thay vì so sánh floating-point tùy tiện.

### 9.2. Kiểm tra event coverage

Tập event đã xử lý cần được đối chiếu với tập event được phép xử lý:

- không thiếu event hợp lệ;
- duplicate không làm tăng side effect;
- event invalid được ghi nhận trong rejected/DLQ;
- event ngoài replay range không bị xử lý lại ngoài ý muốn.

### 9.3. Kiểm tra thứ tự

Với mỗi key, xác minh sequence/version tăng theo hợp đồng. Không giả định toàn bộ distributed stream có một total order toàn cục; ordering thường chỉ được bảo đảm trong partition hoặc key.

### 9.4. Kiểm tra timer và watermark

Stateful stream có window, timer hoặc event-time watermark phải được kiểm tra sau restore. Watermark nhảy sai có thể đóng window quá sớm, bỏ late event hoặc phát kết quả window hai lần.

### 9.5. Kiểm tra side effect

Đếm email/payment/notification/job external đã tạo theo event ID. Một record trong database đúng chưa đủ nếu external API đã bị gọi hai lần.

## 10. Reconciliation: đối soát độc lập

Reconciliation so sánh kết quả pipeline với một nguồn dữ liệu hoặc phép tính độc lập. Đây là cách phát hiện sai lệch mà log runtime không thể tự phát hiện.

Các chỉ số có thể đối chiếu:

- số event đọc, accepted, rejected, processed và committed;
- tổng amount/count theo partition, account hoặc time window;
- min/max offset và gap trong sequence;
- số event ID duy nhất và duplicate count;
- checksum/hash theo batch hoặc partition;
- tổng state trước và sau recovery;
- số output và external side effect theo event ID.

### 10.1. Checksum theo partition

Chia dữ liệu theo partition hoặc key range, tính count và checksum từ input đã chấp nhận, rồi so sánh với output/state. Nếu tổng toàn cục bằng nhau nhưng một partition thiếu và partition khác thừa, kiểm tra theo partition sẽ phát hiện rõ hơn.

### 10.2. Không chỉ so sánh tổng

Hai lỗi có thể triệt tiêu nhau: một event bị mất 100 đơn vị và một event bị nhân đôi 100 đơn vị làm tổng cuối vẫn đúng. Vì vậy, kết hợp aggregate với event ID, count, sequence và phân phối theo key.

### 10.3. Oracle độc lập

Expected result nên được tính từ fixture/input chuẩn bằng một implementation đơn giản hoặc truy vấn đối soát độc lập. Không tái sử dụng chính code path đang kiểm thử để tạo expected output.

## 11. Tiêm lỗi tại từng giai đoạn

Một bộ test có hệ thống nên thử lỗi trước/sau các điểm quan trọng.

| Điểm tiêm lỗi | Hành vi mong đợi | Điều cần kiểm tra sau recovery |
|---|---|---|
| Sau source read, trước state update | Event được đọc lại nếu chưa checkpoint | Không thiếu event |
| Sau state update, trước checkpoint | Restore state checkpoint cũ rồi replay | State không cộng event hai lần |
| Trong checkpoint write | Snapshot dở dang bị loại | Restore bản hoàn tất trước đó |
| Sau sink write, trước checkpoint/offset commit | Event có thể được replay | Sink idempotent/transaction tránh duplicate |
| Sau checkpoint complete | Restore từ checkpoint mới | Tiếp tục đúng next offset |
| Khi network partition | Retry hoặc pause theo policy | Không vượt retry budget, không mất dữ liệu |
| Khi sink timeout mơ hồ | Xác minh commit bằng idempotency key | Không tạo side effect trùng |
| Khi worker chết | Runtime restart task | State/partition ownership đúng |
| Khi poison event xuất hiện | Retry giới hạn rồi quarantine/DLQ | Các event sau tiếp tục nếu policy cho phép |
| Khi restore snapshot lỗi | Chọn checkpoint hợp lệ khác hoặc fail rõ | Không chạy với state không đáng tin |

### 11.1. Lỗi sau sink write là trường hợp quan trọng

Giả sử sink đã commit event E nhưng ACK không tới worker. Worker timeout và phát lại E. Nếu sink không có idempotency key, kết quả có thể được ghi hai lần. Đây là lỗi ambiguous outcome; chỉ retry không giải quyết được.

### 11.2. Lỗi sau state update

Nếu state chỉ nằm trong memory và chưa checkpoint, worker restart cần restore snapshot cũ rồi replay event. Nếu runtime tiếp tục dùng state đã cập nhật nhưng đọc lại cùng event, state có thể bị cộng hai lần. Test cần xác minh state restore và source offset cùng một checkpoint boundary.

## 12. Retry, backoff và dead-letter queue

Retry phù hợp với lỗi transient, không phải mọi lỗi.

### 12.1. Retry có giới hạn

Một retry policy cần:

- phân loại retryable/non-retryable;
- maximum attempts hoặc deadline;
- exponential backoff;
- jitter để tránh nhiều worker retry cùng lúc;
- retry budget và giới hạn concurrency;
- metric/log cho từng attempt;
- idempotency key cho side effect.

### 12.2. Poison event

Poison event là event luôn làm một operator thất bại, ví dụ payload không hợp lệ hoặc giá trị vượt invariant. Retry vô hạn làm partition kẹt và các event sau không tiến triển.

Sau số lần thử đã định, có thể quarantine/DLQ theo hợp đồng. DLQ nên giữ:

- payload gốc hoặc bytes gốc;
- event ID, source partition/offset;
- schema/version;
- error type/message và stack context phù hợp;
- attempt count và timestamp;
- pipeline version và correlation ID.

### 12.3. Replay từ DLQ

Trước khi replay DLQ, sửa nguyên nhân gốc hoặc xác nhận dữ liệu đã được xử lý đúng. Giữ event ID ban đầu, giới hạn tốc độ, xác định thứ tự và kiểm tra idempotency. Không tạo event ID mới chỉ để vượt dedup.

### 12.4. Retry storm

Nếu dependency đang quá tải, retry nhanh có thể làm tình trạng nặng hơn. Test cần mô phỏng 429/503, timeout và recovery của dependency; kiểm tra backoff, jitter, circuit breaker, bulkhead và retry budget.

## 13. Backpressure và recovery khi consumer chậm

Sau outage, source có thể tiếp tục tích lũy backlog. Khi worker trở lại, replay có thể làm downstream quá tải nếu tốc độ đọc cao hơn năng lực sink.

Nếu backlog là B record, năng lực xử lý là C record/giây và input mới tiếp tục đến với tốc độ λ, thời gian drain gần đúng:

\[
t_{drain}\approx\frac{B}{C-\lambda},\qquad C>\lambda
\]

Nếu C nhỏ hơn hoặc bằng λ, backlog không giảm. Cần tăng capacity, giảm input, giới hạn replay hoặc xử lý theo batch.

### 13.1. Kiểm tra queue bound

Queue cần giới hạn theo item và byte. Khi queue đầy, hệ thống phải pause source, truyền backpressure, spill sang storage, drop theo policy hoặc fail có kiểm soát. Unbounded queue có thể biến outage thành memory exhaustion.

### 13.2. Recovery throughput

Đo:

- tốc độ replay;
- tốc độ input live đồng thời;
- tốc độ commit sink;
- lag/oldest event age;
- thời gian từ restart tới khi bắt kịp;
- CPU, memory, network và checkpoint overhead.

### 13.3. Slow dependency

Tiêm delay hoặc rate limit ở sink để xác minh pipeline không tạo quá nhiều in-flight request, không vượt quota và không retry vô hạn. Sau khi dependency hồi phục, backlog cần giảm theo dự kiến.

## 14. Stateful window, watermark và late event

Stateful operator có thể giữ aggregate theo key/window, timer và watermark. Recovery phải khôi phục đúng các thông tin này, không chỉ giá trị aggregate.

### 14.1. Window state

Test các trường hợp:

- checkpoint khi window còn mở;
- crash sau khi nhận một phần event trong window;
- replay event trước/sau watermark;
- late event nằm trong allowed lateness;
- timer được kích hoạt đúng một lần theo semantics;
- cleanup state sau khi window hết hạn.

### 14.2. Watermark

Watermark biểu diễn tiến độ event time theo chính sách của source/runtime. Khi restore, watermark phải tiếp tục từ trạng thái nhất quán. Nếu watermark đi quá xa, event đến muộn có thể bị loại; nếu quá chậm, state có thể tích lũy.

### 14.3. Timer và side effect

Timer callback có thể phát output hoặc gọi external service. Nếu timer được khôi phục và chạy lại, side effect cần idempotent hoặc được commit cùng checkpoint protocol.

## 15. Kiểm thử deterministic với Java

Có thể thêm failpoint ở boundary để test tái hiện được lỗi. Failpoint chỉ bật trong test; production mặc định dùng implementation no-op và không nhận điều khiển tùy ý từ request bên ngoài.

Ví dụ Java 17:

```java
import java.util.concurrent.atomic.AtomicReference;

enum FailurePoint {
    AFTER_SOURCE_READ,
    AFTER_STATE_UPDATE,
    AFTER_SINK_WRITE,
    BEFORE_CHECKPOINT_COMPLETE
}

@FunctionalInterface
interface FaultInjector {
    void hit(FailurePoint point);
}

final class InjectedFailure extends RuntimeException {
    InjectedFailure(FailurePoint point) {
        super("Injected failure at " + point);
    }
}

final class OneShotFaultInjector implements FaultInjector {
    private final AtomicReference<FailurePoint> target =
            new AtomicReference<>();

    void failOnceAt(FailurePoint point) {
        target.set(point);
    }

    @Override
    public void hit(FailurePoint point) {
        if (target.compareAndSet(point, null)) {
            throw new InjectedFailure(point);
        }
    }
}
```

Pipeline gọi injector tại boundary:

```java
Event event = source.readNext();
faults.hit(FailurePoint.AFTER_SOURCE_READ);

state.apply(event);
faults.hit(FailurePoint.AFTER_STATE_UPDATE);

sink.commit(event);
faults.hit(FailurePoint.AFTER_SINK_WRITE);

faults.hit(FailurePoint.BEFORE_CHECKPOINT_COMPLETE);
checkpointStore.complete(snapshot(state, source.position()));
```

Đoạn trên là pseudocode wiring: commit là sink đã xác nhận ghi bền vững; source, state, sink và checkpointStore là abstraction của ứng dụng. Trong runtime thực tế, checkpoint completion có thể do coordinator quản lý; failpoint phải được đặt ở hook/test harness tương ứng, không tự giả định worker được phép commit checkpoint.

### 15.1. Vì sao failpoint one-shot?

Failpoint chỉ kích hoạt một lần để recovery path có thể chạy tiếp. Nếu lỗi vẫn liên tục được tiêm sau restart, test có thể chỉ chứng minh hệ thống không thể hoạt động khi lỗi không bao giờ biến mất. Muốn kiểm thử sustained failure, cần một test riêng với thời gian/attempt giới hạn.

### 15.2. Không bật failpoint tùy tiện ở production

Failpoint phải bị giới hạn trong test build, test profile hoặc một control plane được bảo vệ nghiêm ngặt. Không để request người dùng có thể gửi tên failpoint để làm hỏng pipeline.

## 16. Ví dụ sink idempotent cho replay

Ví dụ sau minh họa một sink in-memory: mỗi account lưu balance cùng tập event ID đã áp dụng. ConcurrentHashMap.compute cập nhật nguyên tử state của một account, giúp event replay không cộng delta lần thứ hai trong cùng process.

```java
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

record AccountEvent(
        String eventId,
        String accountId,
        long delta) {}

record AccountState(
        long balance,
        Set<String> appliedEventIds) {}

final class IdempotentLedgerSink {
    private final ConcurrentHashMap<String, AccountState> accounts =
            new ConcurrentHashMap<>();

    void apply(AccountEvent event) {
        accounts.compute(event.accountId(), (accountId, current) -> {
            AccountState old = current == null
                    ? new AccountState(0L, Set.of())
                    : current;

            if (old.appliedEventIds().contains(event.eventId())) {
                return old;
            }

            Set<String> nextIds =
                    new HashSet<>(old.appliedEventIds());
            nextIds.add(event.eventId());

            long nextBalance =
                    Math.addExact(old.balance(), event.delta());
            return new AccountState(
                    nextBalance, Set.copyOf(nextIds));
        });
    }

    AccountState stateOf(String accountId) {
        return accounts.getOrDefault(
                accountId, new AccountState(0L, Set.of()));
    }
}
```

Test có thể gọi apply cùng event hai lần rồi xác nhận balance chỉ thay đổi một lần. Đây chỉ là mô hình minh họa trong memory: process restart sẽ làm mất cả balance và event ID. Trong production, dedup record và business update phải được lưu bền trong cùng transaction hoặc dùng sink protocol tương đương. Dedup retention cũng phải bao phủ thời gian replay tối đa.

## 17. Kịch bản thực hành: crash sau sink commit

Xét một account có số dư ban đầu 1.000. Source phát event E1 với delta +200 và E2 với delta -50.

### 17.1. Baseline

Không tiêm lỗi:

| Event | Delta | Balance sau event |
|---|---:|---:|
| Opening | — | 1.000 |
| E1 | +200 | 1.200 |
| E2 | -50 | 1.150 |

Expected balance cuối là 1.150 và hai event ID phải xuất hiện đúng một lần trong ledger.

### 17.2. Tiêm lỗi

1. Pipeline đọc E1.
2. Operator xử lý E1.
3. Sink commit E1.
4. Worker chết trước khi checkpoint/source position phản ánh E1 đã hoàn tất.
5. Runtime restore checkpoint trước E1.
6. Source phát lại E1.

Nếu sink không idempotent, balance có thể thành 1.400 sau lần replay E1 rồi tiếp tục xử lý E2. Nếu sink dedup theo event ID trong transaction, lần ghi E1 thứ hai được nhận diện là duplicate và balance vẫn là 1.150 sau khi E2 hoàn tất.

### 17.3. Tiêu chí pass

- E1 có thể được giao lại nhưng chỉ ảnh hưởng balance một lần.
- E2 không bị bỏ qua.
- Ledger chứa đúng event ID E1 và E2.
- Source position sau recovery tiến tới vị trí sau E2.
- Không có side effect ngoài dự kiến.
- Recovery time và replay throughput đạt mục tiêu.

## 18. Thiết kế test suite theo tầng

Không phải lỗi nào cũng cần chaos test. Chia test theo tầng giúp phát hiện bug nhanh và giới hạn phạm vi rủi ro.

| Tầng | Ví dụ | Mục tiêu |
|---|---|---|
| Unit | Failpoint trong operator, dedup, state transition | Kiểm tra logic nhỏ và invariant |
| Component | Source + operator + sink giả lập | Kiểm tra boundary và retry |
| Integration | Broker/database thật trong môi trường test | Kiểm tra offset, transaction, checkpoint |
| Recovery | Kill/restart worker, restore snapshot | Kiểm tra state và replay |
| Load/soak | Tải cao, chạy dài, backlog | Kiểm tra capacity và state growth |
| Chaos | Network partition, node/zone failure có giới hạn | Kiểm tra tương tác failure domain |
| Reconciliation | So sánh input/output/state độc lập | Phát hiện sai lệch nghiệp vụ |

### 18.1. Test deterministic trước

Đầu tiên dùng fake clock, controllable future, in-memory source, deterministic scheduler và failpoint. Điều này giúp tái hiện lỗi mà không phụ thuộc timing ngẫu nhiên.

### 18.2. Test integration tiếp theo

Dùng broker/database thật hoặc containerized dependency để kiểm tra semantics mà fake không mô phỏng đầy đủ: transaction isolation, offset commit, broker rebalance, network timeout và storage behavior.

### 18.3. Chaos ở staging

Chỉ sau khi có baseline và regression test mới chạy thử worker kill, network delay/loss hoặc dependency outage trên staging. Theo dõi SLO và dừng ngay nếu vượt blast radius.

### 18.4. Kiểm thử CompletableFuture và Reactive Streams

Với CompletableFuture, dùng future do test kiểm soát thay vì sleep để quyết định lúc sink hoàn tất. Test có thể cho future pending, hoàn tất bình thường hoặc exceptional tại một thời điểm xác định; sau đó kiểm tra trạng thái dependent stage, retry và recovery.

Ví dụ minh họa:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeoutException;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

CompletableFuture<SinkAck> sinkAck = new CompletableFuture<>();
CompletableFuture<PipelineResult> run =
        pipeline.process(event, () -> sinkAck);

assertFalse(run.isDone());

// Mô phỏng sink đã nhận request nhưng ACK bị timeout.
sinkAck.completeExceptionally(
        new TimeoutException("acknowledgement timed out"));

assertThrows(CompletionException.class, run::join);

// Khôi phục checkpoint, replay cùng eventId và xác minh sink idempotent.
pipeline.restore(lastCompletedCheckpoint);
pipeline.replay(event);
assertEquals(expectedBalance, pipeline.balanceOf(event.accountId()));
```

Đặt phần thân minh họa trong một test method của JUnit 5. Pipeline, SinkAck, PipelineResult và event trong ví dụ là kiểu của test harness. Điểm quan trọng là test điều khiển được thời điểm future hoàn tất và sau đó kiểm tra state sau replay; không dùng Thread.sleep để đoán callback đã chạy.

Với Flow/Reactive Streams, dùng TestPublisher/TestSubscriber của thư viện đang chọn hoặc một publisher giả có demand được điều khiển. Kiểm tra subscriber request từng batch, cancel giữa stream, nhận onError, nhận terminal signal và subscriber chậm. Xác minh source offset chỉ tiến theo contract, buffer không vượt giới hạn và cancel một subscriber không vô tình dừng subscriber khác nếu source được chia sẻ.

Nếu test callback chạy trên executor riêng, chờ dependent future hoặc terminal latch có timeout hữu hạn. Không shutdown executor trước khi callback cần kiểm tra đã có cơ hội chạy.

## 19. Đo recovery và tiêu chí chấp nhận

Recovery time không chỉ là thời gian process restart:

\[
T_{recovery}=T_{detect}+T_{restart}+T_{restore}+T_{replay}+T_{catchup}
\]

Trong đó:

- T_detect: thời gian phát hiện lỗi;
- T_restart: thời gian khởi tạo worker/job;
- T_restore: thời gian nạp checkpoint/state;
- T_replay: thời gian xử lý lại dữ liệu cần thiết;
- T_catchup: thời gian bắt kịp input live.

Đây là mô hình phân rã để lập ngân sách. Một số pha có thể chồng lấp trong runtime; khi đánh giá RTO, hãy đo end-to-end thực tế và tránh cộng trùng các khoảng thời gian song song.

### 19.1. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian tối đa cho phép để dịch vụ phục hồi.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất theo thời gian hoặc theo hợp đồng nghiệp vụ.

RPO bằng 0 chỉ có ý nghĩa khi xác định rõ dữ liệu nào đã được xác nhận và source/sink commit semantics. Một checkpoint thành công không tự chứng minh external side effect đã được commit exactly-once.

### 19.2. Tiêu chí go/no-go

- mọi invariant nghiệp vụ đều đúng sau recovery;
- không có event hợp lệ bị mất;
- duplicate được loại bỏ hoặc xử lý theo semantics đã định;
- offset và state khớp consistent boundary;
- checkpoint hỏng không được dùng để restore;
- DLQ giữ đủ dữ liệu và metadata để điều tra/replay;
- recovery time nằm trong RTO;
- data loss nằm trong RPO;
- backlog giảm và bắt kịp live input trong thời hạn;
- dashboard, alert và runbook có thể chỉ ra lỗi tại boundary nào.

### 19.3. Bằng chứng cần lưu

Mỗi lần test nên lưu test ID, pipeline version, input fixture/hash, fault point, checkpoint ID, source offsets, worker restart time, replay range, output checksum, duplicate/missing count, recovery duration và log/correlation ID. Bằng chứng này giúp so sánh giữa các lần thay đổi code hoặc cấu hình.

## 20. Bài tập tự thực hành

**Bài 1 — Fault boundary.** Một worker chết sau khi source đọc event nhưng trước khi state update. Runtime cần làm gì để không mất event?

**Bài 2 — Checkpoint consistency.** Vì sao snapshot operator state và source offset phải đại diện cùng một ranh giới xử lý?

**Bài 3 — Ambiguous sink outcome.** HTTP sink đã commit nhưng response timeout. Vì sao retry có thể tạo duplicate? Nêu hai cách giảm rủi ro.

**Bài 4 — Idempotency retention.** Pipeline cho phép replay dữ liệu trong 30 ngày nhưng dedup key chỉ giữ 7 ngày. Điều gì có thể xảy ra vào ngày thứ 20?

**Bài 5 — Poison event.** Một event luôn làm parser ném exception. Vì sao retry vô hạn nguy hiểm? Thiết kế policy phù hợp.

**Bài 6 — State verification.** Vì sao chỉ so sánh tổng amount cuối cùng có thể không phát hiện được event bị mất và event khác bị duplicate?

**Bài 7 — Window recovery.** Sau restore, watermark nhảy vượt event-time của một số record đến muộn. Có thể xảy ra lỗi gì? Cần kiểm tra những state nào?

**Bài 8 — Replay throughput.** Backlog 1.200.000 event, consumer xử lý 8.000 event/s và input live tiếp tục đến 2.000 event/s. Ước lượng thời gian drain backlog nếu capacity giữ ổn định.

**Bài 9 — Exactly-once.** Runtime khôi phục operator state đúng nhưng gọi lại HTTP API gửi email. Vì sao checkpoint không đủ? Cần thêm cơ chế gì?

**Bài 10 — Chaos experiment.** Thiết kế một thử nghiệm làm mất kết nối database trong staging. Nêu giả thuyết, phạm vi, metric, điều kiện dừng và tiêu chí pass.

### Gợi ý đáp án

- **Bài 1:** Restore checkpoint có source position trước event đó rồi đọc lại event. Nếu event đã được xác nhận ở source trước khi state bền vững, phải kiểm tra protocol đảm bảo replay.
- **Bài 2:** Nếu offset tiến xa hơn state sẽ mất dữ liệu; nếu state tiến xa hơn offset sẽ replay lại event và có nguy cơ áp dụng trùng. Cần consistent cut.
- **Bài 3:** Server có thể đã commit nhưng client không nhận ACK. Dùng idempotency key ổn định và truy vấn trạng thái theo request ID hoặc transactional sink.
- **Bài 4:** Event cũ replay sau 20 ngày có thể không còn dedup key và bị áp dụng lần nữa. Dedup retention phải bao phủ replay horizon hoặc dùng identity/version bền vững.
- **Bài 5:** Retry vô hạn làm partition kẹt, tăng tải và không sửa dữ liệu sai. Giới hạn attempt/deadline, phân loại lỗi và chuyển event sang DLQ/quarantine có audit.
- **Bài 6:** Một khoản thiếu và một khoản thừa cùng giá trị có thể triệt tiêu trong tổng. Kiểm tra event ID, count, partition/key, sequence và aggregate.
- **Bài 7:** Window có thể đóng sớm, late event bị drop hoặc output lặp. Kiểm tra watermark, timer, window state, allowed lateness và emitted-result identity.
- **Bài 8:** Năng lực dư là 8.000 - 2.000 = 6.000 event/s. Thời gian drain xấp xỉ 1.200.000 / 6.000 = 200 giây, tức 3 phút 20 giây.
- **Bài 9:** Checkpoint bảo vệ state/source trong phạm vi runtime, không tự giao dịch với external email API. Dùng idempotency key, outbox hoặc transactional integration.
- **Bài 10:** Giả thuyết: mất DB tạm thời không làm mất event đã nhận; pipeline backpressure hoặc retry có giới hạn. Chỉ ngắt DB test trong staging, theo dõi error rate, queue/lag, retry, DLQ, duplicate và RTO. Dừng nếu queue vượt ngưỡng, dữ liệu sai hoặc dependency khác bị ảnh hưởng. Pass khi DB hồi phục, backlog drain, invariant đúng và không có duplicate side effect.

## 21. Tổng kết

Kiểm thử phục hồi phải bắt đầu từ invariant nghiệp vụ và fault model. Tiêm lỗi tại source, operator, checkpoint, network và sink để kiểm tra cả trước/sau các ranh giới commit. Source position và operator state phải thuộc cùng một consistent checkpoint; replay cần giữ event identity, ordering, retention và idempotency để tránh mất hoặc nhân đôi side effect.

Trong **DATAFLOW_PROGRAMMING**, recovery không kết thúc khi worker đã khởi động lại. Hãy xác minh state, event coverage, timer/watermark, sink output và external side effect bằng oracle độc lập; đối soát count, checksum, sequence và aggregate. Kết hợp deterministic fault injection, integration test và chaos experiment có kiểm soát. Đo RTO/RPO, replay throughput và thời gian bắt kịp backlog, rồi lưu bằng chứng để mỗi thay đổi pipeline đều có thể kiểm tra lại.
