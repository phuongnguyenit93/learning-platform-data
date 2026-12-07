# Khôi phục từ checkpoint và xử lý dữ liệu được phát lại

Một pipeline dataflow có thể chạy trong thời gian dài, giữ state theo khóa, đọc dữ liệu từ nhiều partition và ghi kết quả sang hệ thống bên ngoài. Khi worker bị lỗi, hệ thống cần tiếp tục từ một điểm mà dữ liệu đã đọc, state đã cập nhật và output đã commit vẫn khớp nhau. Nếu chỉ khởi động lại process mà không khôi phục đúng tiến độ, pipeline có thể bỏ sót event, xử lý lặp hoặc tạo kết quả không nhất quán.

**Checkpoint** là snapshot nhất quán của tiến độ và state tại một thời điểm logic. Khi phục hồi, runtime nạp checkpoint gần nhất còn hợp lệ, đặt source về vị trí tương ứng, khôi phục operator state và xử lý lại phần dữ liệu chưa thuộc checkpoint đã commit. Dữ liệu được đọc lại trong quá trình này gọi là **replayed data**.

Bài học thuộc chương **Lỗi và khôi phục** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào checkpoint barrier, source offset, operator state, sink commit, aligned/unaligned checkpoint, replay, duplicate handling, restore và schema evolution.

## 1. Vì sao cần checkpoint?

Giả sử pipeline có đồ thị:

```mermaid
flowchart LR
    S["Source / broker"] --> P["Parse + validate"]
    P --> A["Keyed aggregate"]
    A --> J["Join / enrich"]
    J --> K["Sink / database"]
```

Operator aggregate giữ tổng theo tài khoản. Sau khi đọc 10 triệu event, worker có thể đã cập nhật state cho hàng triệu key. Nếu worker dừng và chỉ đọc lại dữ liệu từ đầu, hệ thống phải tốn thời gian tính lại toàn bộ và có thể ghi output trùng. Nếu worker tiếp tục từ offset mới nhất nhưng state bị mất, những event cũ đã được cộng vào tổng sẽ không còn trong state.

Checkpoint kết hợp **vị trí input** với **state xử lý** để tạo điểm khôi phục:

- Source đã đọc đến đâu?
- Operator state phản ánh những event nào?
- Dữ liệu đang nằm giữa các operator đã được xử lý ra sao?
- Sink đã commit output tới đâu?

Checkpoint không chỉ là bản sao RAM. Nó là giao thức phối hợp giữa các thành phần của dataflow để ghi nhận một trạng thái có thể tiếp tục xử lý.

## 2. Snapshot nhất quán gồm những gì?

Một checkpoint phân tán thường cần lưu hoặc xác định:

| Thành phần | Nội dung |
| --- | --- |
| Source progress | Offset, sequence number, cursor hoặc vị trí đọc của từng partition |
| Operator state | Keyed state, operator state, timers, window state, aggregate và metadata |
| Channel/in-flight state | Event đã rời upstream nhưng chưa được downstream xử lý, nếu giao thức yêu cầu lưu |
| Logical progress | Checkpoint ID, epoch/barrier, watermark/frontier hoặc tiến độ tương đương |
| Sink transaction state | Transaction đang mở, transaction đã pre-commit hoặc commit marker |
| Metadata | Job/operator identity, parallelism, state schema/version và tham chiếu snapshot |

Không phải runtime nào cũng lưu tất cả các mục trong cùng một file. Một số phần được lưu ở source, state backend hoặc sink; checkpoint metadata liên kết chúng thành một điểm khôi phục logic.

### Consistent cut

Một snapshot nhất quán phải tránh tình trạng ghi nhận một phía của message mà bỏ qua phía còn lại. Ví dụ:

- Source offset đã được lưu sau event E, nhưng operator state snapshot lại được chụp trước khi E được áp dụng. Sau restore, source bắt đầu sau E trong khi state chưa chứa E; event bị mất khỏi kết quả.
- Operator state đã chứa E, nhưng source offset được lưu trước E. Sau restore, source phát lại E và operator cộng E thêm lần nữa; kết quả bị duplicate.

Checkpoint barrier và channel state giúp runtime xác định một consistent cut trên toàn đồ thị.

## 3. Checkpoint barrier hoạt động như thế nào?

Trong mô hình barrier-based checkpoint, coordinator yêu cầu source phát một barrier có checkpoint ID. Barrier đi theo luồng dữ liệu và đánh dấu ranh giới giữa phần dữ liệu trước và sau checkpoint.

```mermaid
flowchart LR
    S["Source"] -->|"events"| A["Operator A"]
    A -->|"events + barrier"| B["Operator B"]
    B --> K["Sink"]
    C["Checkpoint coordinator"] -. "trigger checkpoint 42" .-> S
    S -. "barrier 42" .-> A
```

Quy trình khái quát:

1. Coordinator trigger checkpoint N.
2. Source ghi nhận offset/sequence tương ứng và phát barrier N vào từng output channel.
3. Operator nhận barrier trên các input channel theo quy tắc alignment của runtime.
4. Operator snapshot state tại ranh giới checkpoint.
5. Barrier được chuyển tiếp xuống downstream.
6. Sink ghi nhận trạng thái transaction/output tương ứng.
7. Coordinator xác nhận checkpoint hoàn tất khi các thành phần cần thiết đã acknowledge.

Barrier không phải event nghiệp vụ và không đi vào kết quả người dùng. Nó là marker điều khiển để các operator phối hợp snapshot.

### Barrier và watermark khác nhau

| Barrier | Watermark |
| --- | --- |
| Đánh dấu ranh giới checkpoint/epoch | Biểu thị tiến độ event time |
| Dùng để snapshot state và source progress | Dùng để trigger window và xử lý late event |
| Có checkpoint ID hoặc metadata điều khiển | Mang mốc thời gian logic |
| Điều phối tính nhất quán phục hồi | Điều phối tiến độ thời gian dữ liệu |

Watermark không thay thế checkpoint barrier. Một pipeline có thể cần cả hai: watermark để quyết định cửa sổ đã tiến tới đâu, checkpoint để khôi phục state và tiến độ sau lỗi.

## 4. Aligned checkpoint

Với aligned checkpoint, operator đợi barrier đến từ tất cả input channel trước khi snapshot và chuyển barrier tiếp. Khi barrier từ một input đến trước, operator tạm dừng xử lý dữ liệu trên channel đó trong lúc vẫn có thể tiếp tục xử lý các channel chưa nhận barrier.

```mermaid
flowchart TD
    A["Input 1: barrier N arrives"] --> W["Wait for other inputs"]
    B["Input 2: events before barrier"] --> W
    W --> C["Input 2: barrier N arrives"]
    C --> S["Snapshot operator state"]
    S --> F["Forward barrier N"]
```

Alignment bảo đảm operator snapshot sau khi đã xử lý đúng phần dữ liệu trước barrier trên tất cả input. Nó phù hợp khi các channel có thể bắt kịp nhau và buffer đủ để giữ dữ liệu trong thời gian chờ.

### Chi phí alignment

Nếu một input chậm, operator có thể phải chờ lâu:

- Barrier ở input nhanh đến trước;
- Input nhanh bị block hoặc buffer lại;
- Input chậm tiếp tục xử lý phần trước barrier;
- Checkpoint hoàn tất muộn hơn;
- Queue và backpressure có thể tăng.

Độ trễ này gọi là alignment time. Khi alignment kéo dài, checkpoint có thể timeout dù các operator vẫn xử lý event bình thường.

## 5. Unaligned checkpoint và channel state

Unaligned checkpoint cho phép snapshot khi các barrier chưa được căn chỉnh đầy đủ. Runtime lưu cả state của operator và dữ liệu đang in-flight trong channel/buffer để có thể khôi phục đúng luồng sau này.

```mermaid
flowchart LR
    A["Fast input"] -->|events in flight| C["Operator"]
    B["Slow input"] -->|barrier delayed| C
    C --> S["Snapshot operator + channel state"]
    S --> R["Restore state and buffered events"]
```

Ưu điểm:

- Giảm thời gian chờ alignment khi một input chậm;
- Có thể giúp checkpoint hoàn tất dưới backpressure;
- Hữu ích với pipeline có network channel backlog lớn.

Trade-off:

- Snapshot có thể lớn hơn do chứa channel state;
- Restore phải nạp lại cả dữ liệu in-flight;
- Storage và network I/O cho checkpoint có thể tăng;
- Không phải runtime hoặc cấu hình nào cũng hỗ trợ giống nhau.

Aligned và unaligned là hai chiến lược checkpoint khác nhau, không phải mức đảm bảo đúng đắn khác nhau. Cả hai đều phải bảo toàn consistent cut theo giao thức runtime.

## 6. Source offset và vị trí replay

Source progress thường được lưu theo partition:

```text
Checkpoint 42:
  topic=orders, partition=0, nextOffset=1201
  topic=orders, partition=1, nextOffset=987
  topic=orders, partition=2, nextOffset=1450
```

Giá trị offset ở ví dụ là vị trí tiếp theo cần đọc. Một số API ghi offset cuối đã xử lý thay vì next offset; cần hiểu chính xác quy ước của source connector để tránh lệch một bản ghi.

Khi restore:

1. Đọc checkpoint metadata.
2. Khôi phục source partition assignment phù hợp.
3. Seek hoặc resume từng partition tại offset được lưu.
4. Khôi phục operator state tương ứng với chính các offset đó.
5. Tiếp tục đọc các event chưa thuộc checkpoint đã commit.

### Vì sao không dùng offset mới nhất của broker?

Offset mới nhất của broker có thể vượt xa vị trí mà operator state đã xử lý. Nếu seek đến latest, các event đã được broker nhận nhưng chưa được state snapshot phản ánh sẽ bị bỏ qua.

Ngược lại, nếu seek quá sớm mà không có dedup/transaction, event đã nằm trong state và sink có thể được áp dụng lần nữa.

### Source hữu hạn và vô hạn

Với file hoặc batch source, source có thể lưu file position, record index hoặc split progress. Với stream vô hạn, source thường lưu offset/sequence theo partition và tiếp tục tiêu thụ khi phục hồi. Source connector cần bảo đảm vị trí đã lưu có thể replay được trong retention của nguồn.

Nếu dữ liệu đã hết retention trước khi restore, checkpoint có thể không đủ để khôi phục. Cần lưu raw event/archive hoặc có quy trình rebuild từ bản sao bền vững.

## 7. Operator state được snapshot và restore

Operator state có thể gồm:

- Keyed state theo accountId/customerId/deviceId;
- Operator list/union state;
- Window contents, aggregate và timer;
- Deduplication keys hoặc sequence đã xử lý;
- Cache/metadata nếu chúng ảnh hưởng tính đúng đắn;
- State migration/version metadata.

Khi snapshot, runtime phải ghi lại mapping giữa state và operator identity/partition/key group. Khi parallelism thay đổi, state có thể phải redistribute sang worker mới.

### Snapshot đồng bộ và bất đồng bộ

Một số runtime tách quá trình snapshot thành:

1. Chụp/copy một điểm nhất quán của state;
2. Tiếp tục xử lý event;
3. Ghi phần snapshot ra durable storage ở background.

Cách này giảm thời gian operator bị block, nhưng yêu cầu state backend có cơ chế snapshot/copy-on-write hoặc tương đương. Nếu ghi snapshot thất bại, checkpoint đó không được coi là hoàn tất.

### Incremental checkpoint

Thay vì ghi toàn bộ state mỗi lần, incremental checkpoint chỉ ghi phần thay đổi và tham chiếu tới các segment/snapshot trước. Điều này giảm lượng I/O khi state lớn nhưng làm metadata và lifecycle phức tạp hơn:

- Segment cũ phải được giữ khi checkpoint mới còn tham chiếu;
- Xóa checkpoint phải không xóa dữ liệu còn được checkpoint khác dùng;
- Restore cần đủ chuỗi file/manifest;
- Storage corruption ở segment dùng chung có thể ảnh hưởng nhiều checkpoint.

## 8. Sink commit và đảm bảo không ghi trùng

Checkpoint của source và operator chưa tự động bảo đảm side effect ở sink chỉ xảy ra một lần. Giả sử worker gửi output O tới database, database commit thành công nhưng phản hồi bị mất. Worker thấy timeout và không biết O đã commit hay chưa.

Nếu worker retry O mà sink không idempotent, output có thể được ghi hai lần.

### At-least-once và exactly-once

| Semantics | Cách hiểu | Rủi ro |
| --- | --- | --- |
| At-most-once | Mỗi event được thử tối đa một lần | Có thể mất event khi lỗi xảy ra |
| At-least-once | Event chưa được xác nhận có thể được phát lại | Có thể xử lý/ghi output trùng |
| Exactly-once effect | Kết quả quan sát ở sink tương đương mỗi event chỉ được áp dụng một lần | Cần transaction/idempotency và recovery protocol xuyên suốt |

Exactly-once không có nghĩa mỗi function trong code chỉ chạy đúng một lần. Sau failure, operator có thể chạy lại; điều cần bảo đảm là trạng thái/output được commit có hiệu ứng đúng một lần theo hợp đồng.

### Two-phase commit ở sink

Một sink transactional có thể phối hợp với checkpoint theo ý tưởng:

1. **Begin transaction:** mở transaction gắn với checkpoint/epoch.
2. **Write:** ghi các output thuộc transaction.
3. **Pre-commit:** khi nhận barrier, flush và chuẩn bị commit nhưng chưa công bố kết quả.
4. **Checkpoint complete:** coordinator xác nhận snapshot đã bền vững.
5. **Commit:** sink commit transaction tương ứng.
6. **Recover:** nếu worker restart, sink tra cứu transaction pending và commit/abort theo checkpoint đã hoàn tất.

```mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source/Operator
    participant K as Transactional Sink
    C->>S: Trigger checkpoint N
    S->>K: Write outputs in transaction N
    S->>K: Pre-commit N
    S-->>C: Snapshot complete
    C->>K: Notify checkpoint N complete
    K->>K: Commit transaction N
```

Đây là mô hình khái quát. Runtime và sink connector có thể dùng giao thức khác, nhưng phải có cách liên kết transaction với checkpoint và khôi phục trạng thái commit.

### Idempotent sink

Nếu sink không hỗ trợ transaction phân tán, có thể dùng idempotency key/version:

- Gán event ID ổn định;
- Ghi output theo khóa duy nhất hoặc upsert;
- Lưu version/sequence và chỉ chấp nhận phiên bản mới hơn;
- Gộp ghi output với dedup marker trong cùng transaction database nếu có thể.

Ví dụ, câu lệnh INSERT ... ON CONFLICT DO UPDATE theo event ID có thể ngăn một event retry tạo thêm dòng mới. Nhưng nếu output là phép cộng vào balance, cần lưu processed event ID và cập nhật balance atomically; chỉ upsert bản ghi event không tự bảo đảm aggregate không cộng trùng.

## 9. Replay: điều gì xảy ra sau restore?

Replay là đọc lại event từ source hoặc log sau khi khôi phục checkpoint. Replay là hành vi bình thường trong hệ thống fault-tolerant, không nhất thiết biểu thị lỗi.

Ví dụ:

```text
Checkpoint 42:
  source nextOffset = 1201
  account A balance = 500
  sink committed through checkpoint 42

Failure occurs while processing offsets 1201..1210

Restore checkpoint 42:
  restore balance = 500
  seek source to offset 1201
  replay 1201.. and continue
```

Các event từ offset 1201 trở đi được đọc lại vì chúng chưa thuộc checkpoint 42. Nếu sink chỉ commit theo checkpoint, output tương ứng cũng cần được rollback/abort hoặc idempotent để lần replay tạo kết quả đúng.

### Duplicate có thể xuất hiện ở đâu?

- Source phát lại event vì offset chưa commit;
- Network retry gửi lại message;
- Operator retry callback sau timeout;
- Sink đã commit nhưng acknowledgement bị mất;
- DLQ replay đưa event cũ vào luồng chính;
- Một job mới chạy lại cùng batch/source range.

Không phải duplicate nào cũng có thể loại bỏ ở source. Operator và sink cần có chiến lược identity/version phù hợp với semantics nghiệp vụ.

## 10. Replay an toàn và idempotency

Một thao tác idempotent cho cùng kết quả quan sát khi được áp dụng nhiều lần với cùng identity/version.

Ví dụ:

| Thao tác | Idempotent? | Điều kiện |
| --- | --- | --- |
| Ghi event theo unique eventId | Có thể | Unique constraint/upsert đúng |
| Cộng balance thêm 100 | Không | Retry sẽ cộng thêm lần nữa |
| Upsert trạng thái đơn hàng theo version | Có thể | Version cũ không ghi đè version mới |
| Gửi email | Thường không | Cần outbox/idempotency hoặc dedup phía gửi |
| Ghi snapshot theo checkpoint ID | Có thể | Checkpoint ID duy nhất và ghi atomic |

### Deduplication state

Một operator có thể giữ tập event ID đã xử lý:

```text
if eventId not in processed:
    apply event to state
    add eventId to processed
else:
    skip duplicate
```

Việc kiểm tra ID và cập nhật state phải atomic hoặc nằm trong cùng transaction. Nếu đánh dấu processed trước khi cập nhật state, worker crash có thể khiến event bị bỏ qua dù state chưa đổi. Nếu cập nhật state trước rồi mới đánh dấu, replay có thể áp dụng event lần nữa.

Dedup state cũng cần TTL/retention. Xóa event ID quá sớm có thể khiến một replay cũ được áp dụng lại. Thời gian giữ phải dựa trên giới hạn replay, source retention và yêu cầu nghiệp vụ.

### Sequence/version theo key

Với state theo tài khoản hoặc đơn hàng, sequence tăng dần theo key có thể giúp bỏ qua bản ghi cũ và phát hiện gap:

```text
Current version: 17
Incoming version: 18 -> apply
Incoming version: 18 -> duplicate, skip
Incoming version: 16 -> stale, reject/reconcile
Incoming version: 20 -> gap at 19, wait or reconcile
```

Version phải được cấp từ nguồn có thẩm quyền và có semantics rõ. Không nên dùng timestamp wall-clock làm sequence nếu nhiều producer có thể lệch đồng hồ hoặc tạo cùng timestamp.

## 11. Phục hồi state và schema evolution

Checkpoint được tạo bởi phiên bản code cũ có thể cần được đọc bởi phiên bản code mới sau deploy. Nếu cấu trúc state thay đổi, restore có thể thất bại hoặc đọc sai dữ liệu.

### Các thay đổi schema thường gặp

- Thêm field mới có default;
- Đổi tên field;
- Đổi kiểu số hoặc kiểu collection;
- Thay key serializer;
- Đổi cách mã hóa state;
- Tách/gộp operator hoặc đổi operator identity;
- Thay đổi key partitioning hoặc key group mapping.

### Chiến lược tương thích

1. Dùng serializer có schema version rõ ràng.
2. Định nghĩa default và migration cho field mới.
3. Giữ backward/forward compatibility theo khả năng của runtime.
4. Thử restore checkpoint cũ bằng binary mới trước khi rollout.
5. Dùng savepoint/export snapshot khi cần nâng cấp có kiểm soát.
6. Giữ checkpoint cũ trong thời gian rollback còn khả thi.

Không đổi serializer/key schema tùy tiện khi state đang tồn tại. Một thay đổi tưởng như nhỏ có thể làm runtime không thể định vị hoặc giải mã keyed state cũ.

### Checkpoint và savepoint

Tên gọi phụ thuộc nền tảng, nhưng thường có khác biệt:

| Checkpoint | Savepoint |
| --- | --- |
| Phục hồi tự động sau failure | Snapshot chủ động cho deploy, nâng cấp hoặc di chuyển job |
| Có thể được runtime quản lý và xóa theo retention | Thường được giữ lâu hơn theo yêu cầu vận hành |
| Tối ưu cho recovery thường xuyên | Tối ưu cho lifecycle operation có kiểm soát |

Hãy kiểm tra semantics của runtime cụ thể. Không giả định mọi hệ thống có cùng cách lưu, tương thích hay xóa checkpoint/savepoint.

## 12. Chọn checkpoint interval và retention

Checkpoint quá thường xuyên làm tăng I/O, CPU và metadata overhead. Checkpoint quá thưa làm tăng lượng event phải replay và có thể kéo dài recovery.

Một cách nhìn đơn giản:

\[
Recovery\ replay\ window \approx Checkpoint\ interval
\]

Nếu checkpoint thành công mỗi 60 giây, khi failure xảy ra ngay trước checkpoint tiếp theo, hệ thống có thể cần replay gần một phút dữ liệu, cộng thêm thời gian restore và xử lý backlog.

### Những yếu tố cần cân nhắc

- State size và tốc độ state thay đổi;
- Checkpoint duration và storage throughput;
- Source retention và khả năng replay;
- Sink transaction timeout;
- Recovery time objective (RTO);
- Recovery point objective (RPO);
- Tần suất failure và mức độ chấp nhận replay;
- Số checkpoint cần giữ để rollback.

### RTO và RPO

- **RPO:** lượng tiến độ/dữ liệu có thể phải xử lý lại hoặc mất trong kịch bản được thiết kế.
- **RTO:** thời gian từ khi failure xảy ra đến khi pipeline hoạt động ổn định trở lại.

Trong pipeline có replay được và checkpoint nhất quán, RPO thường được biểu diễn bằng khoảng tiến độ kể từ checkpoint gần nhất; dữ liệu chưa checkpoint được đọc lại thay vì mất. RTO phụ thuộc thời gian phát hiện, tải snapshot, restore state, replay backlog và sink catch-up.

Không chỉ đo thời gian checkpoint hoàn thành. Cần đo cả restore duration, replay throughput và thời gian bắt kịp realtime.

## 13. Failure trong lúc checkpoint

Checkpoint có thể thất bại do timeout, storage unavailable, worker crash, barrier alignment quá lâu hoặc snapshot state lỗi.

Khi checkpoint N thất bại:

- Không đánh dấu N là checkpoint hoàn tất;
- Không xóa checkpoint gần nhất còn hợp lệ;
- Abort hoặc cleanup transaction sink gắn với N theo giao thức;
- Tiếp tục chạy từ checkpoint trước nếu runtime cho phép;
- Trigger checkpoint mới sau khi nguyên nhân được khắc phục.

Nếu checkpoint chỉ ghi được một phần file, metadata commit/manifest phải ngăn runtime coi snapshot dở dang là hợp lệ. Storage nên có cơ chế atomic publish/manifest hoặc commit marker.

### Checkpoint timeout

Timeout có thể do alignment time cao, snapshot state quá lớn, disk/network storage chậm, operator bị block bởi external call, backpressure làm barrier không tới được downstream hoặc task bị treo/GC pause dài.

Tăng timeout có thể giúp checkpoint hoàn tất trong workload hợp lệ, nhưng không sửa nguyên nhân như unbounded state, network saturation hoặc deadlock. Hãy xem checkpoint duration theo từng phase/operator.

## 14. Restore, rescale và thay đổi topology

Khi khôi phục cùng parallelism, runtime thường map state trở lại task tương ứng. Khi parallelism thay đổi, keyed state có thể phải redistribute theo key group hoặc partition assignment.

Các điểm cần bảo đảm:

- Operator identity ổn định hoặc có mapping migration;
- State được chia lại đúng key/partition;
- Source partition assignment khớp với source progress đã checkpoint;
- Timer và watermark được khôi phục đúng;
- Event in-flight không bị mất hoặc phát hai lần;
- Sink transaction cũ được commit/abort đúng;
- Không có hai worker cùng sở hữu state/key ngoài ý muốn.

Nếu không thể restore checkpoint do thay đổi topology/schema, có thể cần migration job, savepoint hoặc rebuild state từ nguồn lịch sử. Không nên xóa checkpoint cũ trước khi xác nhận bản mới restore thành công.

## 15. Ví dụ Java 17: mô hình hóa checkpoint và replay

Ví dụ sau minh họa các thành phần cần phối hợp. Đây là mô hình đơn giản trong một tiến trình, không thay thế giao thức checkpoint của một distributed runtime.

```java
import java.util.Map;

record Checkpoint(
    long checkpointId,
    Map<String, Long> sourceOffsets,
    Map<String, Long> balances,
    long sinkCommittedCheckpoint
) {}

final class AccountProcessor {
    private final Map<String, Long> balances = new java.util.HashMap<>();

    void apply(String accountId, long delta) {
        balances.merge(accountId, delta, Math::addExact);
    }

    Map<String, Long> snapshot() {
        return Map.copyOf(balances);
    }

    void restore(Map<String, Long> snapshot) {
        balances.clear();
        balances.putAll(snapshot);
    }
}
```

Tạo checkpoint từ state và source progress:

```java
Map<String, Long> offsets = Map.of(
    "orders-0", 1201L,
    "orders-1", 987L
);

AccountProcessor processor = new AccountProcessor();
processor.apply("A-1", 500);

Checkpoint checkpoint = new Checkpoint(
    42L,
    offsets,
    processor.snapshot(),
    42L
);
```

Khôi phục và replay:

```java
AccountProcessor recovered = new AccountProcessor();
recovered.restore(checkpoint.balances());

long nextOffset = checkpoint.sourceOffsets().get("orders-0");
System.out.println("Resume orders-0 at " + nextOffset);

// Source adapter seeks to nextOffset and emits uncommitted events again.
// Sink adapter must coordinate commit or use idempotency keys.
```

Trong triển khai thực, source offsets, operator snapshot và sink commit không được chụp bằng ba lệnh rời rạc không đồng bộ. Chúng phải được liên kết bằng barrier/transaction protocol để checkpoint đại diện cho cùng một consistent cut.

Map.copyOf tạo snapshot bất biến ở mức map, nhưng nếu value là object mutable lồng nhau thì cần copy sâu hoặc serializer/snapshot mechanism phù hợp. Ví dụ dùng Long nên value immutable.

## 16. Quy trình khôi phục sau failure

Một recovery workflow tổng quát:

1. **Detect:** phát hiện task/worker/job failure và xác định checkpoint gần nhất đã hoàn tất.
2. **Fence:** ngăn worker cũ tiếp tục ghi output hoặc cập nhật state sau khi ownership đã chuyển.
3. **Load metadata:** đọc checkpoint manifest, operator identity, source offsets và sink transaction metadata.
4. **Restore state:** nạp keyed/operator/channel state và timer.
5. **Restore source:** gán partition và seek đúng offset/sequence.
6. **Resolve sink:** commit/abort transaction pending hoặc bật idempotency/dedup protocol.
7. **Replay:** xử lý lại dữ liệu chưa được checkpoint/commit.
8. **Resume:** mở admission, tiếp tục backpressure-aware processing.
9. **Verify:** kiểm tra output, source lag, state invariant và checkpoint mới.

### Fencing worker cũ

Trong failover, worker cũ có thể chưa biết nó đã mất quyền sở hữu và tiếp tục gửi output. Cần fencing token, lease epoch hoặc generation ID để sink/state store từ chối thao tác từ owner cũ.

Ví dụ worker generation 7 bị thay bằng generation 8. Sau khi generation 8 được cấp quyền, sink phải từ chối write từ generation 7. Nếu không có fencing, hai worker có thể cùng ghi state hoặc output sau một network partition.

## 17. Kiểm thử và quan sát replay

Các ca kiểm thử quan trọng:

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Worker crash trước checkpoint | Restore checkpoint cũ và replay phần sau đó |
| Worker crash sau snapshot nhưng trước checkpoint complete | Snapshot dở không được coi là committed |
| Sink commit nhưng ack mất | Recovery không tạo output trùng |
| Source offset lệch với state | Kiểm tra không bỏ sót hoặc áp dụng hai lần |
| Checkpoint storage unavailable | Checkpoint thất bại rõ ràng, checkpoint cũ còn dùng được |
| Aligned checkpoint gặp input chậm | Alignment time/timeout được quan sát |
| Unaligned checkpoint có backlog lớn | Channel state size và restore duration hợp lý |
| Schema thay đổi | Checkpoint cũ restore/migrate hoặc deploy fail an toàn |
| Parallelism thay đổi | Keyed state được redistribute đúng |
| Worker cũ quay lại sau failover | Fencing ngăn stale writer |
| DLQ replay | Event ID/version không gây duplicate |

Metric nên theo dõi:

- Checkpoint ID, success/failure, duration, size và age;
- Alignment duration, barrier travel time và channel state bytes;
- Restore duration, state load throughput và replayed record count;
- Source offset/lag trước và sau recovery;
- Sink pending/pre-committed/committed/aborted transaction;
- Duplicate detected, idempotency hit và version conflict;
- Time to catch up với realtime sau replay;
- State size, schema version và migration failure.

### Đối soát sau recovery

Không chỉ xác nhận job ở trạng thái RUNNING. Hãy so sánh số event source đã đọc với số event đã xử lý/commit, tổng count/sum hoặc business invariant theo cùng snapshot, số duplicate bị loại, số event chuyển DLQ, sink transaction/checkpoint ID, source lag và throughput sau khi bắt kịp.

Nếu có event bị replay, cần xác định chúng được xử lý lại có chủ đích hay do offset/commit sai. Đối soát phải dùng cùng phạm vi thời gian/epoch để tránh so sánh hai trạng thái khác nhau.

## 18. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Snapshot state mà không lưu source progress | Restore có thể bỏ sót hoặc replay sai phạm vi | Checkpoint nhất quán giữa source và operator |
| Commit offset trước khi state bền vững | Event có thể mất khi worker crash | Commit theo checkpoint protocol |
| Restore source từ latest thay vì checkpoint offset | Bỏ qua event chưa được state phản ánh | Seek đúng vị trí trong checkpoint |
| Replay mà sink không idempotent | Side effect bị ghi trùng | Transaction, event ID hoặc versioned upsert |
| Coi checkpoint là exactly-once tự động | External sink vẫn có thể duplicate | Phối hợp sink commit protocol |
| Xóa checkpoint cũ quá sớm | Mất đường rollback/restore | Retention theo policy và xác nhận checkpoint mới |
| Bỏ qua channel state khi dùng unaligned checkpoint | Event in-flight có thể mất/trùng | Restore cả channel state theo runtime |
| Thay serializer/key schema không migration | State cũ không đọc được hoặc đọc sai | Versioning và compatibility test |
| Không fencing worker cũ | Stale worker tiếp tục ghi | Lease/generation/fencing token |
| Chỉ kiểm tra job RUNNING sau restore | Không phát hiện data loss/duplicate | Đối soát source, state, sink và replay |

## 19. Bài tập tự kiểm tra

**Câu 1.** Vì sao checkpoint phải liên kết source offset với operator state?

*Đáp án:* Nếu offset tiến xa hơn state, event có thể bị bỏ sót; nếu offset lùi hơn state, event đã áp dụng có thể bị replay và tính trùng.

**Câu 2.** Barrier của checkpoint khác watermark ở điểm nào?

*Đáp án:* Barrier đánh dấu ranh giới snapshot để khôi phục; watermark biểu thị tiến độ event time để trigger window/late-event logic.

**Câu 3.** Aligned checkpoint phải chờ điều gì tại operator nhiều input?

*Đáp án:* Barrier của tất cả input channel phải đến ranh giới checkpoint trước khi operator snapshot và forward barrier.

**Câu 4.** Unaligned checkpoint lưu thêm loại dữ liệu nào?

*Đáp án:* Channel/in-flight state, tức các event đang nằm trong buffer/đường truyền tại thời điểm snapshot.

**Câu 5.** Sink đã commit nhưng acknowledgement bị mất. Cần làm gì để replay an toàn?

*Đáp án:* Dùng transaction/checkpoint commit protocol hoặc idempotency key/version để retry không tạo side effect trùng.

**Câu 6.** Vì sao worker cũ cần bị fencing sau failover?

*Đáp án:* Worker cũ có thể chưa biết nó mất ownership và tiếp tục ghi. Fencing token/generation khiến state store hoặc sink từ chối stale write.

## Ghi nhớ

**Checkpoint là consistent snapshot của source progress, operator state và sink commit progress.** Barrier xác định ranh giới snapshot; aligned checkpoint chờ các input căn chỉnh, còn unaligned checkpoint lưu thêm channel state để giảm thời gian chờ. Khi restore, runtime nạp state, khôi phục source offset và replay phần chưa thuộc checkpoint đã commit.

Replay là một phần bình thường của phục hồi. Nó có thể tạo duplicate nếu sink không idempotent hoặc transaction không được phối hợp. Hãy dùng event ID/version, transactional sink, checkpoint retention, schema migration và fencing; sau restore phải đối soát state, source progress và output. Một pipeline chỉ được xem là phục hồi đúng khi dữ liệu không mất, side effect không bị áp dụng trùng ngoài hợp đồng và luồng xử lý đã bắt kịp ổn định.
