# Chụp trạng thái và tính nhất quán giữa dữ liệu với trạng thái

Một pipeline dataflow đang chạy thường giữ nhiều loại thông tin cùng lúc: vị trí đã đọc ở source, state của operator, record đang nằm trong queue, timer của window, watermark và giao dịch đang chờ ghi xuống sink. Khi worker hoặc process gặp sự cố, khôi phục riêng từng phần có thể làm dữ liệu và state lệch nhau.

Ví dụ, một operator đã cộng giao dịch `T-105` vào tổng doanh thu trong memory, nhưng source offset được lưu vẫn chỉ tới `T-104`. Nếu process crash và pipeline khôi phục từ offset cũ, `T-105` sẽ được đọc lại và cộng lần nữa. Ngược lại, nếu offset đã tiến tới `T-105` nhưng state snapshot chưa chứa giao dịch đó, sau recovery record có thể bị bỏ qua. Hai trường hợp đều xuất phát từ việc **data position và operator state không thuộc cùng một điểm nhất quán**.

Checkpoint giải quyết vấn đề bằng cách chụp một **consistent snapshot** của các thành phần liên quan tại một logical point trong luồng thực thi. Snapshot thường gắn vị trí source, state operator và trạng thái trao đổi dữ liệu; sink phải phối hợp commit để output bên ngoài khớp với checkpoint đã hoàn tất.

Bài này thuộc chương **Lỗi và khôi phục** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu consistent cut, checkpoint barrier, aligned/unaligned checkpoint, source offset, in-flight data, sink transaction, restore/replay, schema evolution và các tình huống tạo duplicate hoặc data loss.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao snapshot state riêng lẻ không đủ để khôi phục một dataflow graph.
2. Mô tả consistent cut giữa source position, operator state và channel/in-flight records.
3. Giải thích checkpoint barrier và cách aligned checkpoint tạo snapshot nhất quán.
4. So sánh aligned và unaligned checkpoint trong điều kiện backpressure.
5. Phân biệt at-least-once và exactly-once ở ranh giới state, source và external sink.
6. Thiết kế commit/abort cho sink bằng transaction hoặc idempotency.
7. Khôi phục state, offset, timer, watermark và dữ liệu đang truyền sau failure.
8. Chọn checkpoint frequency, timeout, retention và chiến lược schema/versioning phù hợp.

## 1. Vì sao phải chụp dữ liệu và state cùng nhau?

Một dataflow phân tán có nhiều loại trạng thái cần khôi phục:

| Thành phần | Ví dụ | Nếu snapshot không nhất quán |
| --- | --- | --- |
| **Source position** | Kafka partition offset, file split position, sequence number | Đọc lại record đã xử lý hoặc bỏ qua record chưa được xử lý. |
| **Operator state** | Counter, aggregation, keyed state, join buffer | Kết quả sau recovery khác với kết quả trước failure. |
| **Channel/in-flight data** | Record đang nằm giữa hai operator hoặc đang truyền giữa worker | Record bị mất hoặc xử lý hai lần. |
| **Event-time state** | Watermark, window state, timer | Window phát sớm/muộn sai hoặc timer không chạy đúng. |
| **Sink transaction state** | Transaction đã prepare, commit hoặc pending | Output bên ngoài trùng, thiếu hoặc không khớp state nội bộ. |

Checkpoint không chỉ là serialize một object. Nó là snapshot của một phần thực thi phân tán, trong đó các thành phần phải mô tả cùng một tiến độ logic.

### Ví dụ lệch giữa offset và state

Giả sử source phát lần lượt `A`, `B`, `C`; operator cộng giá trị vào `sum`:

```text
Đã xử lý: A, B
State hiện tại: sum = value(A) + value(B)
Source next offset: C
```

Snapshot hợp lệ phải ghi state đã bao gồm `A,B` và source position cho biết `C` là record tiếp theo. Hai thông tin phải cùng mô tả một ranh giới.

Nếu checkpoint ghi `next offset = D` nhưng state mới chỉ gồm `A`, `B`, record `C` có thể bị bỏ qua. Nếu checkpoint ghi `next offset = B` trong khi state đã cộng `B`, recovery có thể đọc `B` lại. Vì vậy, offset và state phải được chụp theo cùng consistent cut.

### Exactly-once không chỉ là không gọi hàm hai lần

Một record có thể được thực thi lại sau failure mà kết quả quan sát được vẫn đúng nếu state restore, replay và sink commit được phối hợp. Exactly-once thường nói về **effect được ghi nhận đúng một lần theo semantics của hệ thống**, không nhất thiết mỗi instruction chỉ chạy đúng một lần. Task có thể chạy lại; điều cần tránh là duplicate effect hoặc data loss ở ranh giới được bảo đảm.

## 2. Consistent snapshot và consistent cut

Trong graph phân tán, mỗi operator và channel có một tiến độ riêng. **Consistent cut** là tập các trạng thái cục bộ sao cho nếu snapshot ghi nhận một event đã được nhận ở phía downstream, nó cũng ghi nhận nguyên nhân/gửi event đó ở phía upstream theo quan hệ nhân quả.

Một snapshot có thể gồm:

- State của mỗi source, bao gồm vị trí tiếp tục đọc.
- State của từng operator (keyed state, operator state, accumulator, buffer logic).
- Trạng thái channel hoặc record in-flight cần thiết để nối các state cục bộ.
- Timer, watermark và metadata của window/operator.
- Metadata checkpoint ID, topology/operator ID và serializer/schema version.

```mermaid
flowchart LR
    S["Source state\nnext offset = 120"] -->|"records"| A["Operator A\nstate = sum 450"]
    A -->|"in-flight records"| B["Operator B\nstate = count 37"]
    B --> K["Sink transaction\nprepared for checkpoint 8"]
    C["Checkpoint 8"] -.-> S
    C -.-> A
    C -.-> B
    C -.-> K
```

Hình minh họa các thành phần cần liên hệ với cùng checkpoint ID. Trong runtime thực tế, sink transaction có thể commit sau khi checkpoint hoàn tất; trạng thái `prepared` và metadata commit phải được phục hồi theo protocol của connector.

### Record đã gửi nhưng chưa nhận

Giả sử operator A đã gửi record `X` sang B nhưng B chưa xử lý tại thời điểm snapshot. Có hai cách giữ consistency:

1. Snapshot channel ghi nhận `X` là in-flight để restore tiếp tục chuyển/tiêu thụ nó.
2. Chọn cut trước khi `X` được gửi/ghi nhận, để sau recovery A phát lại `X` từ state đã snapshot.

Snapshot không được vừa ghi nhận A đã gửi và B đã xử lý xong `X`, vừa bỏ `X` khỏi mọi state/channel; cũng không được làm cả A và channel cùng phát lại một cách không có deduplication.

### Consistency là thuộc tính của toàn graph

Chụp từng operator ở các thời điểm tùy ý không tự tạo thành snapshot nhất quán. Nếu A snapshot sau khi gửi nhiều record còn B snapshot trước khi nhận chúng, snapshot cần ghi lại channel data hoặc điều chỉnh tiến độ cut. Checkpoint protocol điều phối các điểm này mà không cần dừng toàn bộ graph trong suốt thời gian ghi snapshot.

## 3. Checkpoint barrier: đánh dấu một ranh giới logic

Một cơ chế phổ biến là phát **checkpoint barrier** từ source. Barrier mang checkpoint ID và đi cùng luồng record qua graph. Nó không phải business record; nó đánh dấu ranh giới giữa phần dữ liệu thuộc checkpoint hiện tại và phần dữ liệu sau checkpoint.

Với source partition, source ghi nhận vị trí đọc tương ứng khi phát barrier. Operator nhận barrier từ upstream, snapshot state theo quy tắc của runtime rồi chuyển barrier downstream. Khi barrier của checkpoint tới sink, sink có thể chuẩn bị commit dữ liệu thuộc checkpoint đó. Coordinator theo dõi các task và xác định checkpoint đã hoàn tất hay thất bại.

```mermaid
sequenceDiagram
    participant S as Source
    participant A as Operator A
    participant B as Operator B
    participant C as Coordinator
    S->>S: Snapshot source position
    S->>A: Records before barrier
    S->>A: Barrier(checkpoint 12)
    A->>A: Snapshot operator state
    A->>B: Barrier(checkpoint 12)
    B->>B: Snapshot operator state
    B->>C: Acknowledge checkpoint 12
    Note over S,B: Barrier travels with the dataflow
    C->>C: Mark complete when all required tasks acknowledge
```

### Vai trò của coordinator

Coordinator thường chịu trách nhiệm:

- Tạo checkpoint ID và khởi động checkpoint theo lịch hoặc yêu cầu.
- Theo dõi task/operator nào đã acknowledge.
- Áp dụng timeout và đánh dấu checkpoint thất bại nếu thiếu phản hồi.
- Ghi metadata để xác định snapshot nào đã hoàn tất và có thể dùng khi restore.
- Thông báo checkpoint complete/abort cho source, operator và sink connector.

Không được restore từ một checkpoint chỉ mới ghi được một phần. Metadata completion là dấu hiệu checkpoint có thể được xem là một đơn vị nhất quán; các file state tạm của checkpoint thất bại phải được bỏ qua hoặc cleanup theo backend.

## 4. Aligned checkpoint

Khi một operator có nhiều input channel, barrier từ các channel có thể đến ở thời điểm khác nhau. **Aligned checkpoint** chờ barrier của cùng checkpoint ID từ tất cả input channel trước khi snapshot state và phát barrier tiếp xuống downstream.

Ví dụ operator join nhận hai input A và B:

```mermaid
flowchart LR
    A["Input A records"] -->|"Barrier 20 arrives first"| X["Alignment at Join"]
    B["Input B records continue"] -->|"Wait for barrier 20"| X
    X --> S["Snapshot join state"]
    S --> O["Forward barrier 20"]
```

Khi barrier 20 đến từ A trước, operator tạm ngừng nhận record mới trên channel A sau barrier đó, đồng thời tiếp tục xử lý channel B cho tới khi barrier 20 của B đến. Record trên channel B trước barrier vẫn được xử lý; record trên channel A sau barrier được giữ lại/buffer theo semantics của runtime. Khi đủ barrier, operator snapshot state rồi tiếp tục.

### Vì sao alignment tạo consistency?

Tại thời điểm snapshot, operator đã xử lý mọi record trước barrier trên tất cả input. Các record sau barrier chưa được áp dụng vào state snapshot. Do đó state tương ứng với một ranh giới rõ ràng trên mọi input channel. Các record sau cut sẽ được xử lý sau khi restore hoặc nằm trong phần dữ liệu được checkpoint theo protocol.

### Chi phí alignment

Nếu một input chậm hoặc bị backpressure, barrier của input đó tới muộn. Các channel đã nhận barrier có thể bị block, làm record tiếp tục đến trên channel khác phải chờ trong buffer. Alignment time tăng có thể làm checkpoint chậm hoặc timeout.

Đây là lý do aligned checkpoint có thể rất hiệu quả khi luồng cân bằng, nhưng gây checkpoint delay khi có skew, network congestion hoặc một upstream partition bị chậm.

### Barrier alignment và record order

Runtime phải bảo toàn thứ tự record trên từng channel. Không được xử lý record sau barrier trên channel đã align trước khi snapshot state nếu làm như vậy sẽ trộn dữ liệu sau cut vào state của checkpoint hiện tại. Sau khi alignment hoàn tất, các record bị giữ được tiếp tục xử lý theo thứ tự đã định nghĩa.

## 5. Unaligned checkpoint

**Unaligned checkpoint** giảm thời gian chờ barrier alignment bằng cách chụp cả state của operator lẫn dữ liệu đang nằm trong network/input buffers. Barrier có thể đi tiếp mà không cần đợi tất cả input channel align như cách aligned checkpoint.

```mermaid
flowchart TD
    A["Input A + barrier"] --> O["Operator"]
    B["Input B records in-flight"] --> O
    O --> S["Snapshot operator state"]
    O --> Q["Snapshot in-flight channel buffers"]
    S --> C["Checkpoint storage"]
    Q --> C
    C --> R["Restore state and replay buffered records"]
```

Trong checkpoint unaligned, record đang chờ trong buffer được xem là một phần snapshot. Sau recovery, runtime khôi phục các record đó để chúng tiếp tục đi qua graph. Nhờ vậy, checkpoint ít bị kéo dài bởi một input channel chậm.

### Ưu điểm và đánh đổi

| Aligned | Unaligned |
| --- | --- |
| Chờ barrier trên mọi input channel trước khi snapshot/forward. | Không chờ đầy đủ alignment theo cách aligned; snapshot thêm in-flight buffers. |
| Snapshot channel data thường ít hơn vì barrier tạo cut qua input. | Snapshot có thể lớn do chứa nhiều record đang in-flight. |
| Có thể chậm khi backpressure hoặc input skew lớn. | Có thể giảm alignment delay dưới backpressure. |
| Restore dựa trên state và tiến độ channel đã align. | Restore cần khôi phục cả buffer/channel data đã snapshot. |

Unaligned không làm dữ liệu biến mất hoặc tự bỏ qua consistency. Nó thay cách biểu diễn consistent cut: một phần dữ liệu chưa xử lý được lưu trực tiếp trong checkpoint. Nếu network buffer lớn, checkpoint size và recovery I/O có thể tăng đáng kể.

### Khi nào cân nhắc unaligned?

- Alignment time thường xuyên cao do backpressure.
- Pipeline có nhiều input channel và skew khó loại bỏ.
- Checkpoint timeout do barrier chờ input chậm.
- Hệ thống có đủ checkpoint storage và bandwidth để lưu in-flight data.

Nếu checkpoint size, storage I/O hoặc restore duration đã là bottleneck, unaligned có thể làm tình hình xấu hơn. Cần đo alignment duration, bytes in-flight, checkpoint size và recovery time trước khi chọn.

## 6. Snapshot operator state và lưu trữ checkpoint

Sau khi checkpoint protocol xác định ranh giới, operator cần ghi state của mình vào checkpoint storage. State có thể là counter nhỏ, map theo key, buffer của join, window aggregate, timer hoặc cấu trúc lớn hơn.

### Operator state và keyed state

| Loại state | Ví dụ | Cách khôi phục |
| --- | --- | --- |
| **Operator state** | Offset nội bộ, danh sách partition assignment, state không gắn key | Gắn với operator/subtask; runtime phân phối lại theo quy tắc operator khi parallelism thay đổi. |
| **Keyed state** | Tổng doanh thu theo `customerId`, trạng thái theo `deviceId` | Gắn với key group/partition; runtime phân phối key group cho subtask khi restore. |
| **Timer state** | Event-time/processing-time timer đang chờ | Khôi phục timer cùng state để callback được kích hoạt đúng semantics. |
| **Buffer state** | Join records chưa match, pending aggregation hoặc channel data | Khôi phục record/state theo checkpoint protocol và thứ tự. |

State phải có serializer ổn định và cách xác định ownership. Nếu một key được chuyển sang subtask khác sau khi đổi parallelism, state cần được redistribute theo key group hoặc cơ chế tương đương.

### Snapshot đồng bộ và bất đồng bộ

Operator có thể cần tạo snapshot nhất quán nhanh rồi ghi dữ liệu lớn ra storage ở background. Một số state backend dùng copy-on-write, immutable snapshot handle hoặc incremental snapshot để giảm thời gian block xử lý.

- **Synchronous snapshot phase:** chụp/cố định view state hoặc tạo handle tại một điểm nhất quán.
- **Asynchronous persistence:** ghi phần state đã cố định ra remote storage/disk trong background.
- **Incremental checkpoint:** chỉ lưu phần thay đổi và tham chiếu tới file/state đã có từ checkpoint trước.

Asynchronous write không có nghĩa state có thể bị sửa tự do trong lúc serialize. Backend phải bảo đảm snapshot view không thay đổi giữa chừng, ví dụ bằng copy-on-write hoặc immutable pages. Nếu snapshot writer đọc object mutable đang bị operator sửa, checkpoint có thể chứa tổ hợp field thuộc các thời điểm khác nhau.

### Full và incremental checkpoint

| Kiểu | Nội dung | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Full checkpoint** | Toàn bộ state cần khôi phục tại thời điểm checkpoint | Đơn giản hơn khi restore độc lập. | Ghi nhiều dữ liệu, tốn I/O và storage. |
| **Incremental checkpoint** | Delta/file mới cùng tham chiếu tới state bất biến đã lưu trước | Giảm bytes ghi khi chỉ một phần state thay đổi. | Phụ thuộc chuỗi/shared files; cleanup và restore cần quản lý reference chính xác. |

Checkpoint incremental thường cần retention/garbage collection để không xóa file còn được checkpoint gần nhất tham chiếu. Khi restore, phải có đủ file nền và delta theo đúng thứ tự/version.

### Checkpoint, savepoint và backup

Checkpoint thường được runtime tạo định kỳ để phục hồi tự động sau failure. Savepoint thường là snapshot có chủ đích phục vụ nâng cấp, di chuyển hoặc dừng/khởi động lại có kiểm soát; chi tiết phụ thuộc engine. Backup storage có thể bảo vệ dữ liệu lâu dài nhưng không nhất thiết chứa consistent cut đủ để resume một job tại đúng điểm. Không nên dùng ba khái niệm thay thế cho nhau.

## 7. Source position và input replay

Source position phải được chụp cùng state operator. Với source partitioned, checkpoint có thể chứa một offset/sequence cho mỗi partition:

```text
SourceSnapshot(
    topic = "payments",
    offsets = {
        partition-0: nextOffset=1200,
        partition-1: nextOffset=845,
        partition-2: nextOffset=992
    }
)
```

Ý nghĩa của offset phải rõ là **offset cuối đã xử lý** hay **offset tiếp theo sẽ đọc**. Dùng lẫn hai quy ước tạo lỗi off-by-one dẫn tới duplicate hoặc mất record.

### Replay sau restore

Sau khi restore checkpoint `C`, source tiếp tục từ vị trí mà snapshot `C` ghi nhận. Những record sau cut sẽ được đọc lại hoặc được khôi phục từ channel state tùy checkpoint mode. Operator state phải tương ứng với các record trước cut đã được áp dụng.

```mermaid
sequenceDiagram
    participant S as Source
    participant O as Operator
    participant K as Checkpoint storage
    S->>O: A, B
    O->>O: Apply A and B to state
    S->>K: Snapshot next offset = C
    O->>K: Snapshot state after A, B
    Note over S,K: Checkpoint C completes
    O--xO: Process crashes
    K->>O: Restore operator state
    K->>S: Restore source position C
    S->>O: Replay from C
```

Nếu source không hỗ trợ replay hoặc không lưu durable log đủ lâu, checkpoint state một mình không thể tái tạo dữ liệu đã mất. Source retention phải dài hơn thời gian cần phục hồi và catch-up, có headroom cho outage.

### External source acknowledgement

Một số source có cơ chế commit offset/ack về hệ thống ngoài. Không nên commit offset độc lập trước khi checkpoint tương ứng được hoàn tất nếu việc đó khiến source xóa hoặc không phát lại record cần thiết. Một số connector trì hoãn commit external offset đến checkpoint completion; runtime vẫn lưu offset trong checkpoint để restore chính xác.

## 8. Sink consistency: dữ liệu bên ngoài phải khớp checkpoint

Checkpoint nội bộ chỉ bảo đảm khôi phục được source/operator state theo protocol. Nếu operator đã gửi kết quả ra database, object store hoặc message broker trước khi checkpoint hoàn tất, failure có thể khiến pipeline phát lại cùng record và ghi output lần nữa.

Có hai hướng phổ biến để phối hợp sink:

1. **Idempotent/upsert sink:** ghi theo business key hoặc event ID; cùng một thao tác retry không tạo thêm effect. Cần version/sequence để update cũ không ghi đè update mới.
2. **Transactional sink:** ghi output vào transaction gắn với checkpoint; prepare trước, chỉ commit khi coordinator xác nhận checkpoint hoàn tất, abort nếu checkpoint thất bại.

### Two-phase commit với checkpoint

Một transactional sink có thể phối hợp theo protocol hai pha:

```mermaid
sequenceDiagram
    participant O as Operator
    participant S as Transactional sink
    participant C as Checkpoint coordinator
    O->>S: Begin transaction for checkpoint 31
    O->>S: Write records for checkpoint 31
    C->>O: Trigger checkpoint 31
    O->>S: Pre-commit / prepare transaction
    O->>C: Acknowledge prepared state
    C->>C: Checkpoint 31 completes
    C->>S: Notify checkpoint complete
    S->>S: Commit transaction 31
```

Pha 1 (prepare): sink ghi output trong transaction chưa hiển thị như committed, rồi lưu thông tin transaction để có thể phục hồi. Pha 2 (commit): khi checkpoint tương ứng được xác nhận hoàn tất, sink commit transaction. Nếu checkpoint abort, transaction cần được abort hoặc xử lý theo recovery protocol.

### Failure giữa prepare và commit

Coordinator có thể crash sau khi sink prepare nhưng trước khi nhận/ghi nhận commit. Sink cần lưu transaction ID và trạng thái đủ bền để khi recovery coordinator có thể quyết định commit hay abort theo checkpoint metadata. Nếu transaction bị bỏ quên, có thể tạo transaction leak hoặc giữ lock/resource vô thời hạn.

Exactly-once transactional sink phụ thuộc vào:

- Transaction ID duy nhất và ổn định theo checkpoint/attempt.
- Prepare/commit/abort có semantics bền vững và idempotent.
- Checkpoint completion metadata được lưu bền vững.
- Recovery có thể tra cứu transaction pending và quyết định kết thúc.
- Sink giữ transaction đủ lâu để vượt qua outage/recovery window.

### At-least-once và exactly-once

| Semantics | Hành vi sau retry/recovery | Yêu cầu ở sink |
| --- | --- | --- |
| **At-most-once** | Có thể bỏ record nếu failure xảy ra ở ranh giới không replay | Ưu tiên không lặp; chấp nhận mất dữ liệu theo hợp đồng. |
| **At-least-once** | Record có thể được xử lý/ghi lại nhiều lần, nhưng retry nhằm tránh mất | Sink nên deduplicate hoặc chấp nhận duplicate. |
| **Exactly-once effect** | Kết quả quan sát được khớp với một lần áp dụng trong phạm vi bảo đảm | Transactional commit hoặc idempotent state update phối hợp checkpoint. |

Tên gọi semantics có thể khác theo framework và connector. Cần xác định phạm vi: source-to-state, state-to-sink hay end-to-end qua nhiều hệ thống. Một pipeline có exactly-once state nội bộ nhưng sink HTTP không idempotent vẫn có thể tạo side effect trùng.

### Idempotency key và upsert

Nếu sink không hỗ trợ transaction xuyên hệ thống, có thể dùng event ID hoặc `(checkpointId, subtaskId, sequence)` làm idempotency key. Sink lưu key đã áp dụng và từ chối duplicate. Với state dạng latest-value, upsert theo business key cộng version monotonic có thể đủ; với event ledger cần unique event ID và insert-if-absent.

Idempotency không tự giải quyết mọi trường hợp: deduplication store phải bền vững, retention phải dài hơn thời gian retry/replay, và cùng một key phải luôn đại diện cho cùng một effect. Nếu key thay đổi mỗi lần retry, duplicate vẫn xảy ra.

## 9. Những cửa sổ failure thường gặp

| Thời điểm failure | Hệ quả nếu protocol sai | Cách bảo vệ |
| --- | --- | --- |
| State đã cập nhật nhưng source position chưa tương ứng | Replay record và cộng state hai lần | Chụp offset và state theo cùng checkpoint cut. |
| Source position tiến trước state | Record bị bỏ qua sau restore | Source offset chỉ đại diện dữ liệu đã được phản ánh trong snapshot. |
| Record đang in-flight không có trong state/channel snapshot | Mất record khi khôi phục | Aligned cut hoặc snapshot in-flight buffers. |
| Sink đã ghi nhưng checkpoint chưa complete | Replay ghi duplicate | Transaction gắn checkpoint hoặc idempotent sink. |
| Checkpoint file ghi dở nhưng metadata bị coi là complete | Restore từ snapshot không đầy đủ | Commit metadata completion cuối cùng; bỏ checkpoint failed. |
| Coordinator mất sau sink prepare | Transaction pending không được kết thúc | Durable transaction handle và recovery/commit protocol. |
| Restore state bằng serializer không tương thích | State đọc sai hoặc không deserialize được | Schema evolution, serializer snapshot và migration có kiểm soát. |
| Timer/watermark không được khôi phục | Window firing sớm, muộn hoặc bị mất | Snapshot timer service, watermark và window state nhất quán. |

### Vì sao không thể chỉ snapshot state sau khi xử lý batch?

Nếu operator A nhận dữ liệu nhanh hơn B, queue A→B có thể chứa nhiều record. Chụp state A và B nhưng bỏ queue có thể làm mất record đã rời A nhưng chưa tới B. Nếu source được rewind quá xa mà channel cũng được khôi phục, record có thể xuất hiện hai lần. Checkpoint protocol phải xác định record nào thuộc state, source replay và channel snapshot để không có khoảng trống hoặc overlap sai.

## 10. Timer, watermark và state theo thời gian

Với event-time processing, state của window thường đi cùng timer và watermark. Nếu chỉ snapshot aggregate mà không snapshot timer/watermark, sau restore runtime có thể:

- Phát lại timer đã chạy và tạo output duplicate.
- Bỏ lỡ timer chưa chạy nhưng đáng lẽ phải kích hoạt.
- Cleanup window state quá sớm hoặc giữ state quá lâu.
- Xử lý late event theo watermark khác với trước failure.

Checkpoint cần lưu hoặc có khả năng tái tạo nhất quán watermark, timer registration, window state và tiến độ input. Timer có thể là processing-time hoặc event-time; semantics phục hồi của chúng khác nhau vì processing clock tiếp tục trôi khi job dừng, còn event-time watermark phụ thuộc tiến độ dữ liệu.

### Processing-time timer sau downtime

Giả sử timer được đặt tại 12:00 nhưng job phục hồi lúc 12:05. Runtime có thể kích hoạt timer quá hạn ngay khi restore, bỏ timer hoặc xử lý theo policy của engine. Hành vi này phải được xác định vì nó có thể tạo burst callback sau recovery.

### Watermark và late data sau restore

Watermark đã tiến trước checkpoint phải được khôi phục cùng state window. Nếu watermark bị lùi, event đã được xem là too-late có thể được nhận lại và window firing thay đổi. Nếu watermark tiến quá xa so với state, event còn hợp lệ có thể bị loại. Checkpoint phải gắn watermark với đúng phần dữ liệu đã được xử lý.

## 11. Schema evolution và compatibility của state

State snapshot tồn tại lâu hơn một lần deploy. Phiên bản code mới có thể thay đổi class, field, enum, key encoding hoặc cấu trúc state. Nếu serializer mới không đọc được snapshot cũ, job có thể không khôi phục được dù file checkpoint còn nguyên.

Cần xác định:

- **Serializer identity/version:** snapshot được ghi bằng serializer nào và version nào?
- **Compatibility:** có thể đọc state cũ bằng serializer mới không; thay đổi là compatible, migration-required hay incompatible?
- **State descriptor/name:** tên và schema state có được giữ ổn định không?
- **Key serializer/partitioning:** key encoding hoặc key-group mapping có thay đổi không?
- **Migration path:** có thể migrate state trong lúc restore, chạy job chuyển đổi riêng hoặc cần savepoint/backup trung gian?


### Thay đổi state an toàn

Ví dụ thêm một field nullable có default có thể tương thích nếu serializer hỗ trợ schema evolution. Đổi kiểu `long` sang cấu trúc phức tạp, đổi cách hash key hoặc đổi ý nghĩa đơn vị từ cents sang dollars có thể không tương thích về semantics dù deserialize vẫn thành công.

Một migration đúng cần bảo đảm cả **cấu trúc dữ liệu** và **ý nghĩa dữ liệu**. Nếu `amount` trước đây là cents nhưng code mới hiểu là dollars, checkpoint đọc thành công vẫn có thể tạo kết quả sai.

### Version hóa checkpoint

Metadata checkpoint nên ghi job/operator identity, topology version, parallelism/key-group mapping, serializer snapshots và state backend metadata. Khi code topology thay đổi, runtime cần biết operator state nào được giữ, đổi tên, bỏ hoặc migrate. Không nên sửa tay checkpoint file để vượt qua lỗi compatibility.

## 12. Recovery: từ checkpoint tới pipeline chạy lại

Một quy trình recovery điển hình:

1. **Phát hiện failure:** coordinator xác định task/worker không còn hoạt động và dừng hoặc restart phần liên quan theo failure policy.
2. **Chọn checkpoint hoàn tất gần nhất:** chỉ chọn checkpoint có completion metadata hợp lệ và state files còn tồn tại.
3. **Khôi phục topology/state:** tạo lại operator/subtask, restore keyed/operator state và phân phối lại state theo parallelism hiện tại nếu được hỗ trợ.
4. **Khôi phục source position:** khởi động source từ offset/sequence trong checkpoint.
5. **Khôi phục channel/timer:** nạp in-flight buffers nếu checkpoint mode yêu cầu; khôi phục watermark và timers.
6. **Khôi phục sink transaction:** commit/abort transaction pending theo checkpoint completion protocol; mở transaction cho checkpoint tiếp theo.
7. **Replay và catch up:** tiếp tục đọc input, xử lý phần sau cut và bắt kịp head của source.
8. **Xác nhận output:** kiểm tra sink version/commit và các invariant quan trọng sau recovery.


```mermaid
flowchart TD
    F["Failure detected"] --> C["Select latest completed checkpoint"]
    C --> R["Restore operator and channel state"]
    R --> S["Restore source positions"]
    S --> T["Recover pending sink transactions"]
    T --> P["Replay input after checkpoint"]
    P --> V["Validate state/output consistency"]
    V --> O["Resume normal processing"]
```

### Vì sao chọn checkpoint hoàn tất gần nhất?

Checkpoint mới hơn có thể đang ghi dở hoặc đã abort. Chỉ checkpoint được coordinator xác nhận hoàn tất mới là một recovery point đáng tin cậy. Nếu checkpoint mới nhất hoàn tất bị hỏng do storage corruption, runtime có thể cần fallback checkpoint cũ hơn hoặc fail rõ ràng; không nên tự ghép file từ nhiều checkpoint ID khác nhau.

### Replay và catch-up

Sau restore, pipeline có thể xử lý lại một lượng lớn input trong khi source vẫn tiếp tục nhận dữ liệu mới. Cần bảo đảm source retention đủ dài, sink commit không duplicate và catch-up throughput lớn hơn tốc độ input mới trong một khoảng thời gian nếu muốn giảm lag. Nếu throughput sau recovery chỉ bằng hoặc thấp hơn tốc độ input, lag sẽ không giảm.

## 13. Ví dụ Java 17: snapshot source position và operator state

Ví dụ sau mô phỏng một operator cộng doanh thu theo khách hàng. Snapshot ghi cùng `checkpointId`, offset tiếp theo của từng source partition, aggregate state và watermark. Phương thức `snapshotAfterBarrier` chỉ được gọi sau khi runtime đã đưa operator tới checkpoint boundary nhất quán.

```java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class ConsistentCheckpointDemo {
    record Event(String partition, long offset, String customerId, long amount) {}

    record CheckpointSnapshot(
            long checkpointId,
            Map<String, Long> nextOffsets,
            Map<String, Long> revenueByCustomer,
            Instant watermark) {
        CheckpointSnapshot {
            nextOffsets = Map.copyOf(nextOffsets);
            revenueByCustomer = Map.copyOf(revenueByCustomer);
            Objects.requireNonNull(watermark);
        }
    }

    static final class RevenueOperator {
        private final Map<String, Long> totals = new HashMap<>();

        void process(Event event) {
            totals.merge(event.customerId(), event.amount(), Math::addExact);
        }

        Map<String, Long> snapshotState() {
            return Map.copyOf(totals);
        }

        void restoreState(Map<String, Long> restored) {
            totals.clear();
            totals.putAll(restored);
        }

        Map<String, Long> currentTotals() {
            return Map.copyOf(totals);
        }
    }

    static CheckpointSnapshot snapshotAfterBarrier(
            long checkpointId,
            Map<String, Long> sourceNextOffsetsAtBarrier,
            RevenueOperator operator,
            Instant watermarkAtBarrier) {
        // Caller must invoke this only after the graph reaches a consistent cut.
        return new CheckpointSnapshot(
                checkpointId,
                sourceNextOffsetsAtBarrier,
                operator.snapshotState(),
                watermarkAtBarrier);
    }

    static void restore(CheckpointSnapshot snapshot, RevenueOperator operator) {
        operator.restoreState(snapshot.revenueByCustomer());
        // The source connector must seek each partition to snapshot.nextOffsets().
        System.out.println("Resume offsets: " + snapshot.nextOffsets());
        System.out.println("Restore watermark: " + snapshot.watermark());
    }

    public static void main(String[] args) {
        RevenueOperator operator = new RevenueOperator();
        operator.process(new Event("p0", 10, "C1", 100));
        operator.process(new Event("p1", 21, "C1", 50));
        operator.process(new Event("p0", 11, "C2", 80));

        CheckpointSnapshot checkpoint = snapshotAfterBarrier(
                7,
                Map.of("p0", 12L, "p1", 22L),
                operator,
                Instant.parse("2026-12-06T10:01:00Z"));

        RevenueOperator recovered = new RevenueOperator();
        restore(checkpoint, recovered);
        System.out.println(recovered.currentTotals()); // {C1=150, C2=80}
    }
}
```

Trong ví dụ, offset `12` của `p0` có nghĩa record kế tiếp cần đọc là offset 12; các record tới offset 11 đã được phản ánh trong aggregate snapshot. Tương tự, `p1` tiếp tục từ 22. Nếu ghi offset 12 nhưng state chưa cộng event offset 11, event đó bị mất; nếu state đã cộng offset 11 nhưng offset snapshot là 11, event sẽ được đọc lại.

### Giới hạn của ví dụ

- Đây là mô hình một operator và snapshot in-memory; chưa có checkpoint coordinator, barrier propagation hay durable storage.
- `snapshotAfterBarrier` giả định runtime đã tạo consistent cut; tự gọi phương thức này tại thời điểm tùy ý không bảo đảm consistency.
- Không có channel state; graph nhiều operator cần aligned cut hoặc snapshot in-flight buffers.
- Không có transactional sink; output bên ngoài vẫn cần idempotency hoặc commit protocol.
- Ví dụ chỉ lưu watermark, chưa lưu timer/window state hoặc serializer metadata.


## 14. Sink protocol: phác thảo prepare/commit

Một sink transactional thường có API tương tự dưới đây (tên method chỉ mang tính minh họa):

```text
onCheckpointBegin(checkpointId):
    tx = sink.beginTransaction(checkpointId)

write(record):
    tx.write(record)

snapshotState(checkpointId):
    handle = tx.prepareCommit()
    store transaction handle in checkpoint state

onCheckpointComplete(checkpointId):
    for each prepared handle of checkpointId:
        sink.commit(handle)

onCheckpointAborted(checkpointId):
    sink.abort(handle)
```

Điểm quan trọng là `commit` chỉ diễn ra sau khi checkpoint được xác nhận complete. Khi recovery, connector phải đọc transaction handle đã snapshot và hoàn tất commit/abort theo trạng thái coordinator. API thực tế của framework có thể khác, và không phải sink nào cũng hỗ trợ 2PC.

## 15. Chọn checkpoint interval, timeout và retention

Checkpoint thường xuyên giảm lượng input phải replay sau failure, nhưng tăng overhead snapshot, storage I/O và tải lên coordinator. Checkpoint quá thưa giảm overhead bình thường nhưng recovery có thể phải replay nhiều dữ liệu.

### Các tham số chính

| Tham số | Ý nghĩa | Nếu đặt quá thấp/ngắn | Nếu đặt quá cao/dài |
| --- | --- | --- | --- |
| **Checkpoint interval** | Khoảng thời gian giữa hai checkpoint | Snapshot overhead tăng, có thể cạnh tranh CPU/network. | Recovery replay nhiều hơn và state mất nhiều tiến độ hơn. |
| **Checkpoint timeout** | Thời gian tối đa chờ một checkpoint hoàn tất | Checkpoint chậm có thể bị abort liên tục. | Checkpoint treo lâu giữ tài nguyên và trì hoãn recovery. |
| **Min pause** | Khoảng nghỉ tối thiểu giữa hai checkpoint | Khoảng nghỉ quá ngắn làm checkpoint dày và tăng tải. | Khoảng nghỉ dài làm giảm tần suất snapshot và tăng lượng replay tiềm năng. |
| **Max concurrent checkpoints** | Số checkpoint được phép chạy đồng thời | Cho phép quá nhiều checkpoint chồng lấn làm tăng I/O, memory và contention. | Giới hạn quá thấp có thể làm checkpoint mới phải chờ checkpoint trước. |
| **Retention** | Số checkpoint hoàn tất được giữ | Quá ít lựa chọn fallback khi snapshot mới hỏng. | Tốn storage và metadata; cleanup lâu hơn. |
| **Source retention** | Thời gian source giữ log/record để replay | Có thể hết dữ liệu trước khi recovery/catch-up. | Tốn storage nhưng tăng cửa sổ phục hồi. |

### Ước lượng recovery point objective

Lượng dữ liệu cần replay được tính từ **checkpoint cut** tới thời điểm failure, không phải từ thời điểm checkpoint upload xong. Ví dụ checkpoint bắt đầu chụp ở `t=0`, hoàn tất ở `t=10s`, rồi failure xảy ra ở `t=30s`: source/operator cần khôi phục và replay khoảng 30 giây tiến độ sau cut, dù checkpoint chỉ mới hoàn tất cách failure 20 giây. Khi checkpoint chạy đều, replay thường liên quan tới interval cộng checkpoint duration; nếu checkpoint bị bỏ lỡ, source lag tăng hoặc barrier bị trì hoãn, khoảng replay có thể lớn hơn. Đây là ước lượng theo thời gian; với source có tốc độ biến động, hãy đo bằng offset/record count thực tế.

### Checkpoint duration và backpressure

Checkpoint duration có thể gồm barrier propagation/alignment, state snapshot, async upload và coordinator completion. Nếu duration liên tục gần bằng interval, checkpoint mới có thể không bắt đầu hoặc bị giới hạn bởi concurrency policy. Cần theo dõi từng phase thay vì chỉ nhìn tổng duration.

## 16. State backend và checkpoint storage

State backend quản lý cách operator state được lưu, truy cập và snapshot. Checkpoint storage lưu các file/handle và metadata để restore sau này. Hai thành phần có thể nằm cùng một hệ thống hoặc tách biệt.

| Mô hình | Cách lưu state | Đặc điểm |
| --- | --- | --- |
| **Heap state** | Object trong memory của worker | Truy cập nhanh; snapshot có thể tạo áp lực GC và cần copy/serialize. |
| **Embedded key-value state** | State trong local database như LSM tree | Phù hợp state lớn; snapshot có thể dựa trên file immutable/SST. |
| **Remote state service** | State nằm ở dịch vụ ngoài worker | Tách compute khỏi state; thêm network latency và dependency vận hành. |

Checkpoint storage có thể là distributed filesystem, object storage hoặc dịch vụ lưu trữ bền vững. Cần kiểm tra durability, consistency của metadata, encryption, access control, retention và khả năng đọc lại khi worker/region thay đổi.

### Atomic publication của checkpoint

Một cách triển khai phổ biến là ghi state files vào vị trí tạm/immutable trước, sau đó ghi metadata/manifest đánh dấu checkpoint hoàn tất. Restore chỉ sử dụng manifest complete. Nếu process crash khi đang upload file, checkpoint chưa complete phải được bỏ qua và file mồ côi được cleanup sau.

Đừng ghi đè checkpoint gần nhất theo kiểu cập nhật file đang được restore. Dùng checkpoint ID/version và immutable object/path giúp tránh reader thấy một tổ hợp file cũ-mới.

### Incremental snapshot và shared files

Incremental checkpoint có thể tham chiếu file state từ checkpoint trước. Khi xóa checkpoint cũ, storage garbage collector phải biết file nào còn được checkpoint được giữ lại tham chiếu. Xóa file nền quá sớm làm checkpoint mới không thể restore dù metadata của nó còn nguyên.

## 17. Kiểm thử failure và tính nhất quán

Checkpoint/recovery cần được kiểm thử bằng cách chủ động tạo failure tại các ranh giới, không chỉ kiểm tra job chạy bình thường.

### Ma trận failure injection

| Điểm gây failure | Điều cần xác minh |
| --- | --- |
| Trước khi source phát barrier | Restore từ checkpoint trước; input sau đó được replay. |
| Sau khi source snapshot offset, trước operator snapshot | Checkpoint chưa complete không được dùng để restore. |
| Trong lúc aligned barrier đang chờ input chậm | Checkpoint timeout/abort và job tiếp tục hoặc retry theo policy. |
| Trong lúc upload state file | Checkpoint dở không được đánh dấu complete; file mồ côi được cleanup. |
| Sau khi sink prepare, trước checkpoint complete | Recovery tìm được transaction pending và abort/commit đúng. |
| Sau checkpoint complete, trước sink commit notification | Transaction được hoàn tất khi coordinator recovery. |
| Sau sink commit, trước khi source offset external được acknowledge | Replay không tạo duplicate effect. |
| Trong lúc restore incremental checkpoint | Tất cả shared state files và delta được nạp đúng version. |
| Khi serializer/schema thay đổi | Restore thành công qua migration hoặc fail rõ với lỗi compatibility. |

### Invariant cần kiểm tra

Sau recovery, có thể đối chiếu các invariant:

- Mỗi source record thuộc phạm vi đã commit được phản ánh đúng một lần trong state/output theo semantics đã chọn.
- Source next offset khớp với state đã áp dụng trước cut.
- Không có channel record bị mất hoặc nhân đôi do barrier/snapshot protocol.
- Timer và watermark không lùi/tiến sai so với checkpoint.
- Sink chỉ hiển thị output thuộc checkpoint đã commit; transaction pending được xử lý cuối cùng.
- Restore từ cùng checkpoint và cùng input deterministic tạo cùng kết quả logic.


### Kiểm tra bằng sequence ID

Với test nhỏ, gắn sequence ID liên tục cho input, rồi sau recovery so sánh tập ID đã xử lý với tập ID kỳ vọng. Kiểm tra cả count và uniqueness: chỉ kiểm tra tổng số record có thể bỏ sót trường hợp một record bị duplicate trong khi record khác bị mất.

## 18. Metrics và cảnh báo

| Metric | Ý nghĩa |
| --- | --- |
| `checkpoint_duration_seconds{job}` | Tổng thời gian từ trigger tới completion/abort. |
| `checkpoint_alignment_seconds{operator}` | Thời gian chờ barrier alignment. |
| `checkpoint_snapshot_bytes{job}` | Bytes state/channel được snapshot. |
| `checkpoint_upload_seconds{backend}` | Thời gian ghi state lên storage. |
| `checkpoint_failures_total{reason}` | Số checkpoint thất bại theo nguyên nhân. |
| `checkpoint_last_completed_timestamp{job}` | Thời điểm checkpoint hoàn tất gần nhất. |
| `checkpoint_restore_duration_seconds{job}` | Thời gian restore sau failure. |
| `checkpoint_replay_records_total{source}` | Số record được replay sau restore. |
| `checkpoint_unaligned_buffer_bytes{job}` | Dung lượng in-flight buffer trong unaligned snapshot. |
| `sink_pending_transactions{sink}` | Số transaction đã prepare nhưng chưa commit/abort. |
| `source_lag_records{source}` | Khoảng cách giữa source head và vị trí pipeline đã xử lý. |

Cảnh báo khi checkpoint liên tục timeout/fail, last completed checkpoint quá cũ, alignment time tăng, state size tăng bất thường, pending sink transaction không giảm hoặc source retention sắp hết trước khi catch-up.

Không dùng `checkpointId`, record ID hoặc customer ID làm label metrics có cardinality cao. Giữ label ở job/operator/source/sink và nhóm failure reason hữu hạn.

## 19. Quy trình thiết kế checkpoint/recovery

1. **Xác định failure model:** process crash, worker loss, network partition, storage outage hay coordinator restart.
2. **Liệt kê state:** source positions, operator/keyed state, timers, watermarks, channel data và sink transactions.
3. **Chọn consistency protocol:** aligned hay unaligned; xác định barrier và in-flight data semantics.
4. **Chọn state backend/storage:** durability, incremental snapshot, retention và access control.
5. **Định nghĩa sink guarantee:** transaction, idempotent upsert, deduplication hay at-least-once.
6. **Định nghĩa recovery point:** checkpoint nào được xem complete, source replay bắt đầu từ đâu.
7. **Định nghĩa compatibility:** serializer/schema version, operator identity và state migration.
8. **Đặt interval/timeout/retention:** cân bằng overhead, replay volume, storage và SLA recovery.
9. **Failure-injection test:** crash ở từng ranh giới và kiểm tra invariants sau restore.
10. **Quan sát:** duration, alignment, bytes, failure reason, replay count, pending transactions và catch-up lag.


## 20. Bài tập tự kiểm tra

**Câu 1.** Operator đã áp dụng record offset 41 vào state. Checkpoint ghi state sau offset 41 nhưng source position là `nextOffset=41`. Điều gì có thể xảy ra nếu connector hiểu đây là offset tiếp theo cần đọc?

**Đáp án:** Record 41 sẽ được đọc lại và có thể áp dụng hai lần. Nếu state đã chứa record 41, next offset phải là 42 theo quy ước offset tiếp theo cần đọc.

**Câu 2.** Vì sao snapshot operator state ở hai thời điểm độc lập không nhất thiết tạo consistent snapshot?

**Đáp án:** Các record có thể đang in-flight giữa operator. Snapshot có thể ghi nhận upstream đã gửi nhưng downstream chưa nhận mà không lưu channel record, làm mất dữ liệu khi restore. Cần consistent cut bằng barrier/alignment hoặc snapshot in-flight buffers.

**Câu 3.** Trong aligned checkpoint, barrier của input A tới trước barrier của input B. Operator join thường làm gì?

**Đáp án:** Tạm ngừng nhận record sau barrier trên A, tiếp tục xử lý B tới barrier tương ứng, rồi snapshot state và forward barrier. Điều này tạo ranh giới nhất quán qua các input.

**Câu 4.** Unaligned checkpoint giảm alignment delay bằng cách nào và đánh đổi điều gì?

**Đáp án:** Snapshot cả operator state lẫn in-flight channel buffers thay vì chờ mọi input align. Checkpoint có thể lớn hơn và restore phải nạp lại buffer data.

**Câu 5.** Sink đã ghi output nhưng checkpoint chưa complete. Nếu job crash và replay, làm sao tránh duplicate effect?

**Đáp án:** Dùng transaction gắn với checkpoint và chỉ commit khi checkpoint complete, hoặc sink idempotent/deduplicate theo event ID/version. Ghi trực tiếp không có cơ chế bảo vệ có thể tạo duplicate.

**Câu 6.** Checkpoint file đã upload đủ nhưng coordinator chưa ghi metadata complete. Có được restore từ checkpoint đó không?

**Đáp án:** Không theo protocol thông thường. Chỉ checkpoint được xác nhận complete mới là recovery point; file của checkpoint dở phải được bỏ qua hoặc cleanup.

**Câu 7.** Tại sao watermark và timer phải được snapshot cùng window state?

**Đáp án:** Nếu watermark/timer lệch với state, window có thể fire hoặc cleanup sai thời điểm sau restore, dẫn đến thiếu/duplicate output hoặc nhận late event sai policy.

**Câu 8.** Một checkpoint incremental tham chiếu file state từ checkpoint cũ. Có thể xóa checkpoint cũ ngay sau khi checkpoint mới complete không?

**Đáp án:** Chỉ khi garbage collector xác nhận các file shared không còn được checkpoint mới hoặc checkpoint nào được giữ lại tham chiếu. Xóa file nền còn được dùng sẽ làm checkpoint mới không restore được.

**Câu 9.** Exactly-once có nghĩa task không bao giờ chạy lại không?

**Đáp án:** Không. Task có thể chạy lại sau failure. Exactly-once nói về effect quan sát được trong phạm vi bảo đảm; cần state/offset nhất quán và sink transaction hoặc idempotency để retry không tạo duplicate effect.

## Ghi nhớ

- **Checkpoint là consistent snapshot của graph**, không chỉ là bản serialize state của một operator.
- **Source position và operator state phải mô tả cùng một cut**; lệch offset có thể gây duplicate hoặc data loss.
- **Checkpoint barrier** đánh dấu ranh giới logic; aligned checkpoint chờ barrier từ mọi input, còn unaligned checkpoint snapshot thêm in-flight buffers.
- **Channel state, watermark và timer** là một phần cần thiết khi graph có record đang truyền hoặc xử lý theo event time.
- **Checkpoint chỉ dùng để restore khi đã complete**; file ghi dở không phải recovery point hợp lệ.
- **Exactly-once effect** cần phối hợp source replay, operator state và sink commit/idempotency; task vẫn có thể được thực thi lại.
- **Two-phase commit** chuẩn bị sink transaction trước và commit sau checkpoint completion; recovery phải xử lý transaction pending.
- **Schema/serializer version, state backend và retention** quyết định checkpoint có thể restore sau deploy hoặc failure hay không.
- **Failure injection** ở từng ranh giới giúp phát hiện duplicate, data loss và transaction leak trước production.

Khi thiết kế khôi phục, hãy xác định **record nào đã được phản ánh trong state, source sẽ đọc tiếp từ đâu, record đang truyền nằm ở đâu và output bên ngoài đã commit chưa**. Khi bốn câu trả lời này cùng tham chiếu một checkpoint hoàn tất, pipeline mới có thể tiếp tục với dữ liệu và state nhất quán.
