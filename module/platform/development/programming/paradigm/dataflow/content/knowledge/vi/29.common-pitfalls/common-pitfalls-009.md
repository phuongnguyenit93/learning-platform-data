# Nối luồng không giới hạn mà không giới hạn dữ liệu chờ

## Mục tiêu bài học

Trong **Dataflow Programming**, phép join giữa hai luồng dữ liệu thường phải giữ lại record của một phía để chờ record tương ứng từ phía còn lại. Nếu hai luồng không có giới hạn thời gian, state retention hoặc chính sách xử lý record không có đối tác, vùng nhớ chờ có thể tăng liên tục. Pipeline ban đầu chạy tốt trong vài phút nhưng sau nhiều giờ có thể tăng heap, checkpoint, disk usage và latency cho tới khi worker mất ổn định.

Vấn đề không chỉ nằm ở queue. Join operator có state riêng theo key, window và thời gian chờ. Một queue đầu vào có giới hạn vẫn không bảo vệ được join state nếu operator tiếp tục tích lũy record chưa ghép cặp. Ngược lại, đặt TTL tùy tiện để giảm state có thể loại bỏ record vẫn còn quyền được ghép theo contract.

Sau bài học, người học có thể:

- Giải thích vì sao stream-stream join có thể tạo state không giới hạn.
- Phân biệt equi-join, interval/window join, stream-table join và temporal join.
- Ước lượng số record và byte cần giữ theo input rate và retention time.
- Nhận diện hot key, lệch tốc độ hai luồng và output fan-out.
- Dùng event time, watermark và allowed lateness để xác định lúc state an toàn được dọn.
- Phân biệt TTL tài nguyên với giới hạn ngữ nghĩa của phép join.
- Thiết kế bounded state, backpressure, overflow và late-data policy.
- Kiểm thử duplicate, out-of-order, idle partition, recovery và state cleanup.
- Theo dõi join state, unmatched record age, output cardinality và checkpoint cost.

## 1. Vì sao join hai luồng có thể giữ dữ liệu vô hạn?

Với bảng hữu hạn, join có thể đọc hai phía, ghép theo key rồi kết thúc. Với hai stream không có điểm kết thúc, record ở phía trái có thể cần chờ một record ở phía phải xuất hiện trong tương lai.

~~~mermaid
flowchart LR
    L["Left stream"] --> JL["Join state: left"]
    R["Right stream"] --> JR["Join state: right"]
    JL --> J["Join operator"]
    JR --> J
    J --> O["Joined output"]
~~~

Ví dụ:

- Luồng A nhận sự kiện OrderCreated.
- Luồng B nhận sự kiện PaymentAuthorized.
- Join theo orderId.

Nếu một order chưa có payment, operator phải giữ order để chờ. Nếu payment không bao giờ đến, order có thể nằm trong state mãi mãi. Nếu payment đến sau vài giờ, retention phải đủ dài để vẫn ghép đúng theo contract.

### Equi-join không giới hạn thời gian

Với join chỉ theo key:

~~~text
orders JOIN payments ON orders.orderId = payments.orderId
~~~

Nếu mọi payment tương lai đều có thể ghép với một order cũ, operator không thể tự biết khi nào order cũ không còn khả năng có match. Nếu không có thêm quy tắc như window, versioned table, tombstone hoặc retention, state lịch sử có thể tăng theo thời gian.

### Một phía nhanh hơn phía còn lại

Giả sử order đến nhanh nhưng payment đến chậm hoặc mất. Join state phía order tăng dù queue giữa source và operator có giới hạn. Nếu payment stream tạm dừng, record chờ ghép vẫn tiếp tục tích lũy cho tới khi có backpressure hoặc giới hạn state.

### Không chỉ record chưa ghép mới cần giữ

Với one-to-many hoặc many-to-many join, một record có thể ghép với nhiều record đến sau. Ngay cả khi đã có một match, operator vẫn có thể cần giữ record đó tới hết cửa sổ join để tìm thêm match hợp lệ.

Vì vậy, không thể luôn xóa record ngay sau lần match đầu tiên.

## 2. Phân biệt các loại join trên dữ liệu luồng

| Kiểu join | Cách ghép | State cần giữ | Giới hạn thường dùng |
|---|---|---|---|
| Stream-stream equi-join | Cùng key, không giới hạn thời gian | Lịch sử theo key | Retention/TTL hoặc semantics bảng changelog |
| Window join | Cùng key trong một window | Record của các window còn mở | Window size, watermark, allowed lateness |
| Interval join | Timestamp nằm trong khoảng tương đối | Record còn có thể match theo interval | Before/after bound và watermark |
| Stream-table join | Stream lookup vào bảng/state hiện tại | Table/cache hoặc version cần thiết | Table lifecycle, version retention |
| Temporal/versioned join | Match theo key và phiên bản có hiệu lực tại event time | Lịch sử version còn cần truy vấn | Version retention và time bound |
| Outer join | Giữ record để quyết định có match hay không | Record chưa thể kết luận unmatched | Watermark/timeout và late policy |

### Chọn đúng semantics trước khi đặt TTL

Window join và interval join có giới hạn tự nhiên theo thời gian. Equi-join không giới hạn thời gian không có cơ sở để tự loại lịch sử nếu contract cho phép match với record đến bất kỳ lúc nào.

Nếu nghiệp vụ thực sự chỉ cần ghép order với payment trong 24 giờ, hãy biểu diễn giới hạn đó thành interval/window contract. Không chỉ đặt TTL 24 giờ ở state backend rồi giả định đó là semantics của nghiệp vụ.

### Stream-table join

Nếu một stream được ghép với bảng dimension hiện tại, operator có thể chỉ cần bản ghi mới nhất theo key. Nhưng cần xác định:

- Bảng có changelog hay chỉ là snapshot?
- Event được ghép với phiên bản tại processing time hay event time?
- Update và delete có được truyền tới operator?
- Cache có thể stale bao lâu?
- Khi restore, snapshot/version nào được dùng?

Nếu cần lịch sử phiên bản, giữ duy nhất giá trị mới nhất có thể làm thay đổi kết quả.

## 3. Ước lượng join state theo tốc độ và thời gian giữ

Một ước lượng ban đầu cho state phía trái:

\[
N_L \approx \lambda_L \times T_L
\]

Trong đó:

- \(N_L\): số record phía trái đang được giữ trung bình.
- \(\lambda_L\): tốc độ record phía trái cần giữ, đơn vị record/giây.
- \(T_L\): thời gian trung bình record phải chờ trước khi được match hoặc được xác định là hết khả năng match.

Tương tự:

\[
N_R \approx \lambda_R \times T_R
\]

### Ví dụ

Giả sử:

- Orders cần giữ với tốc độ 2.000 record/giây.
- Payments cần giữ với tốc độ 1.500 record/giây.
- Mỗi phía có thời gian giữ trung bình 120 giây.

Số record state trung bình:

\[
N_L + N_R \approx (2.000 + 1.500) \times 120 = 420.000
\]

Nếu mỗi record sau deserialize và state metadata chiếm trung bình 1,5 KiB:

\[
M \approx 420.000 \times 1,5\,KiB \approx 615,2\,MiB
\]

Đây là ước lượng state payload thô. Cần cộng index, hash table, serialization buffer, checkpoint overhead, object reference và các bản sao trong runtime.

### Đo percentile thay vì chỉ dùng average

Record size và thời gian chờ có thể lệch mạnh. Một số key có lượng event rất lớn hoặc một số record có đối tác đến muộn hơn nhiều. Khi lập budget, cần đo:

- p50/p95/p99 record size.
- p50/p95/p99 unmatched age.
- State bytes theo partition và theo key group.
- Số active key.
- Số record chờ trên key lớn nhất.
- Tỷ lệ record hết retention mà chưa match.

### Output cardinality

Với một key trong một cửa sổ có \(n_L\) record trái và \(n_R\) record phải, many-to-many join có thể phát tối đa:

\[
N_{output} = n_L \times n_R
\]

Một hot key có 1.000 order và 800 payment trong cùng interval có thể tạo tới 800.000 cặp output. Giới hạn state không tự giới hạn output explosion; cần kiểm tra cardinality và quy tắc uniqueness nghiệp vụ.

## 4. Window, interval và retention

### Window join

Window join chỉ ghép các record cùng key nằm trong cùng cửa sổ thời gian.

~~~mermaid
flowchart TD
    L["Left events"] --> W["Window assignment"]
    R["Right events"] --> W
    W --> J["Join matching keys in window"]
    J --> O["Joined records"]
    W --> C["Cleanup after completeness frontier"]
~~~

Ví dụ tumbling window 5 phút:

- Order và payment phải thuộc cùng window 5 phút.
- Sau khi window đóng và allowed lateness kết thúc, state có thể được dọn.
- Event đến sau thời điểm cleanup được xử lý theo late-data policy.

Window làm rõ giới hạn ghép cặp, nhưng window dài hơn sẽ tăng state và latency.

### Interval join

Interval join dùng khoảng thời gian tương đối giữa hai event. Ví dụ:

~~~text
payment.eventTime ∈
[order.eventTime - 10 minutes,
 order.eventTime + 2 hours]
~~~

Order có thể ghép với payment xảy ra trước tối đa 10 phút hoặc sau tối đa 2 giờ. Khoảng này là business rule và là căn cứ để tính retention.

### Retention hai phía có thể khác nhau

Với interval join bất đối xứng:

- Record trái có thể chờ record phải tới hết giới hạn phía tương lai.
- Record phải có thể chờ record trái theo giới hạn phía ngược lại.

Không mặc định hai phía có cùng TTL. Xác định thời điểm cleanup từ giới hạn interval và watermark của stream đối diện.

Ví dụ nếu điều kiện là:

~~~text
left.time - 10 minutes <= right.time
right.time <= left.time + 2 hours
~~~

Thì record trái tại thời điểm t chỉ hết khả năng có match khi watermark phía phải vượt qua t + 2 giờ, cộng allowed lateness theo policy. Record phải tại thời điểm t chỉ hết khả năng có match khi watermark phía trái vượt qua t + 10 phút, cộng allowed lateness theo policy.

Đây là cách suy ra theo interval đã nêu; runtime cụ thể có thể định nghĩa watermark cleanup và boundary inclusivity khác nhau. Kiểm tra semantics của engine đang dùng và test tại đúng thời điểm biên.

### TTL không thay thế window semantics

TTL theo processing time có thể hết hạn khi hệ thống bị outage hoặc consumer chậm, dù event time vẫn nằm trong interval hợp lệ. Ngược lại, TTL quá dài giữ record sau khi watermark đã chứng minh không còn match hợp lệ.

Tách rõ:

- **Semantic retention:** khoảng thời gian record còn quyền được match.
- **Resource TTL:** chính sách giới hạn tài nguyên và cleanup của runtime.

Hai giá trị cần phối hợp, nhưng không được để resource TTL âm thầm thay đổi kết quả join.

## 5. Event time, watermark và late events

### Event time và processing time

- Event time là thời điểm sự kiện thực sự xảy ra theo dữ liệu nguồn.
- Processing time là thời điểm worker xử lý record.

Nếu join dựa trên event time, record đến muộn vẫn có thể hợp lệ. Dùng processing-time timeout để xóa state có thể làm mất match hợp lệ khi broker lag hoặc network outage.

### Watermark

Watermark là tín hiệu tiến độ thời gian, thể hiện runtime cho rằng các event có timestamp trước một mốc đã gần như đến đủ theo policy nguồn.

Với hai input, watermark tổng thường bị chi phối bởi input chậm hơn. Nếu một partition im lặng nhưng runtime không đánh dấu idle, watermark có thể đứng yên và join state không được cleanup.

### Idle partition

Khi partition không có dữ liệu, cần quyết định runtime có thể đánh dấu partition idle hay không. Đánh dấu idle giúp watermark tiến lên, nhưng record đến muộn từ partition đó có thể bị xem là late. Cần kiểm thử:

- Thời gian inactivity trước khi đánh dấu idle.
- Khi partition hoạt động lại, watermark được xử lý thế nào.
- Late event được accept, side-output hay reject.
- Có thể phát correction/retraction cho output đã phát không.

### Allowed lateness

Allowed lateness cho phép event đến sau watermark trong một khoảng bổ sung. Nó tăng thời gian giữ state và có thể tạo update cho kết quả đã phát.

Khi cleanup, hãy xác định:

- Watermark nào quyết định record không còn match được?
- Allowed lateness được cộng vào interval/window ra sao?
- Late event sau cleanup được route đi đâu?
- Downstream có hiểu update/retraction không?

### Watermark không phải đồng hồ wall-clock

Watermark là tiến độ logic dựa trên event time và policy nguồn. Không thay thế nó bằng Instant.now() khi quyết định cleanup event-time join.

## 6. Watermark bị kẹt và lệch tốc độ hai luồng

Một input có thể nhanh hơn nhiều so với input còn lại. Join state của phía nhanh tăng trong lúc operator chờ watermark phía chậm.

~~~mermaid
flowchart LR
    A["Fast input"] --> J["Join state grows"]
    B["Slow / idle input"] --> J
    B -. "watermark stalls" .-> J
    J --> S["State / checkpoint pressure"]
~~~

### Dấu hiệu

- Input rate hai phía chênh lệch lớn.
- Watermark một phía đứng yên.
- Unmatched record age tăng.
- State bytes tăng theo thời gian.
- Checkpoint duration tăng.
- Disk state hoặc compaction backlog tăng.
- Output join giảm dù input vẫn tăng.

### Cách điều tra

1. So sánh input rate theo từng partition và key.
2. Xem watermark từng input/partition.
3. Tìm partition idle, lagging hoặc bị backpressure.
4. Đo unmatched records và oldest unmatched age theo phía.
5. Kiểm tra event timestamp bất thường hoặc clock skew.
6. Đối chiếu broker lag và downstream latency.

### Không chỉ tăng state limit

Tăng state limit có thể kéo dài thời gian trước khi lỗi xuất hiện, nhưng không giải quyết nguyên nhân nếu watermark bị kẹt hoặc một stream ngừng phát. Hãy xử lý nguồn chậm, idle policy, partition skew hoặc retention contract.

## 7. Hot key và skew trong join

Join theo key thường partition dữ liệu để hai phía cùng key tới cùng operator instance. Nếu một key xuất hiện quá thường xuyên, partition đó có thể giữ phần lớn state và CPU.

### Nguyên nhân

- Một tenant hoặc customer có traffic lớn bất thường.
- Null/default key gom quá nhiều record vào cùng partition.
- Hash function phân phối kém.
- Một key có nhiều record trùng hoặc retry.
- Join condition quá rộng, tạo nhiều match.

### Cách phát hiện

Theo dõi:

- State bytes theo partition/key group.
- Max/median records per key.
- Join output count per key group.
- CPU và processing latency per subtask.
- Queue depth và watermark lag theo partition.

Không xuất raw customer ID thành metric label nếu cardinality lớn. Có thể log key đã mask hoặc dùng top-N diagnostic có kiểm soát.

### Salting key

Salting chia một hot key thành nhiều subkey để tăng parallelism. Nhưng với join, hai phía phải dùng quy tắc salt tương thích để các record có thể match.

Nếu hai phía salt độc lập, match hợp lệ có thể bị phân tán sang partition khác và không bao giờ gặp nhau. Nếu replicate một phía sang mọi salt, output có thể bị nhân đôi. Cần chứng minh:

- Cách tạo salt deterministic.
- Cách phân phối/replicate hai phía.
- Không bỏ sót cặp match.
- Không tạo duplicate output ngoài multiplicity contract.
- Final merge có đủ state và budget.

Không áp dụng salting như một thay đổi routing thuần túy nếu chưa có test join equivalence.

## 8. Join key, null và multiplicity

### Key phải có semantics ổn định

Xác định:

- Kiểu dữ liệu và canonical representation.
- Trim/case folding/normalization.
- Null và missing field có ý nghĩa gì.
- Schema version ảnh hưởng key ra sao.
- Hash/serialization ổn định giữa restart và rescale không.

Trong SQL, NULL = NULL thường không trả về true; một số API hoặc custom operator có thể xử lý null khác. Đừng dựa vào giả định nếu chưa định nghĩa contract.

### Duplicate đầu vào

Nếu source at-least-once phát lại cùng event, join có thể tạo duplicate output. Một duplicate ở phía trái có thể match với nhiều record phía phải và nhân số output.

Nếu nghiệp vụ cần deduplicate:

- Dùng event ID ổn định.
- Deduplicate trước join hoặc trong state theo contract.
- Giữ deduplication retention đủ dài cho replay.
- Không deduplicate chỉ theo payload equality nếu hai event hợp lệ có thể giống nhau.

### One-to-one hay many-to-many?

Nghiệp vụ có thể giả định mỗi order chỉ có một payment, nhưng dữ liệu thực tế có thể có authorization, capture, refund hoặc retry event. Hãy xác định cardinality:

- One-to-one.
- One-to-many.
- Many-to-one.
- Many-to-many.

Nếu yêu cầu uniqueness, kiểm tra nó như invariant và route violation để xử lý. Không âm thầm chọn record đầu tiên hoặc record cuối cùng nếu contract chưa định nghĩa.

## 9. Inner join và outer join có thời điểm kết luận khác nhau

### Inner join

Chỉ phát output khi tìm thấy match. Record không match có thể được giữ tới khi chắc chắn không còn match hợp lệ; sau đó có thể được cleanup hoặc route theo policy.

### Left outer join

Record trái chưa có match không thể phát ngay với right side null nếu một match có thể đến sau. Operator cần chờ tới khi watermark/interval chứng minh không còn match hợp lệ.

### Full outer join

Cần theo dõi record chưa match ở cả hai phía. State có thể lớn hơn inner join vì phải giữ cả hai tập unmatched records.

### Output correction

Một số engine có thể phát kết quả tạm thời rồi update/retract khi late event tới. Downstream phải hỗ trợ changelog/retraction. Nếu sink chỉ append, correction có thể tạo dữ liệu sai hoặc duplicate.

## 10. Backpressure và giới hạn state của join

Backpressure điều tiết tốc độ record đi vào operator, nhưng cần phân biệt ba nơi:

1. Queue trước join.
2. Join state đang chờ match.
3. Output buffer sau join.

Giới hạn queue không tự giới hạn join state. Join state cần budget riêng theo record, byte, key và retention.

### Các lớp bảo vệ

| Lớp | Giới hạn | Hành động khi chạm ngưỡng |
|---|---|---|
| Source | Rate, partition lag | Pause/poll chậm hoặc quota |
| Input queue | Records và bytes | Backpressure/reject theo contract |
| Join state | Total bytes, records, per-key | Pause, spill hoặc route overflow |
| In-flight join output | Concurrent emit/write | Giảm demand và bounded output buffer |
| State backend | Disk/quota/checkpoint | Alert, throttle hoặc fail có kiểm soát |

### Overflow policy

Khi join state đạt giới hạn:

- Pause input nếu source hỗ trợ và semantics cho phép.
- Giảm demand ở upstream.
- Spill sang storage có quota và durability contract.
- Reject/quarantine record mới và phát cảnh báo.
- Route unmatched/late record sang side output hoặc DLQ theo nghiệp vụ.
- Dừng job có kiểm soát nếu tiếp tục sẽ làm sai dữ liệu.

Không âm thầm drop record hoặc evict record cũ nhất chỉ để giữ process sống nếu record đó vẫn có thể match hợp lệ.

### Fairness giữa hai input

Nếu chỉ một phía được poll liên tục, state có thể nghiêng về phía đó. Có thể cần giới hạn fetch rate, cân bằng input consumption hoặc pause phía đang tạo state nhanh. Tuy nhiên, pause phải được thiết kế cùng watermark và source semantics để không làm deadlock tiến độ.

## 11. Checkpoint và state backend

Join state thường chiếm phần lớn checkpoint khi window dài, key cardinality cao hoặc unmatched records nhiều.

Theo dõi:

- Bytes state của từng input side.
- Checkpoint size và duration.
- Snapshot/restore throughput.
- Incremental state change.
- Compaction và disk I/O.
- Số expired/unmatched record được cleanup.

### Heap state và disk state

Chuyển state từ heap sang RocksDB hoặc backend disk có thể giảm áp lực heap nhưng không làm state vô hạn trở nên an toàn. Disk, compaction, checkpoint và restore vẫn có giới hạn.

### Recovery

Sau restart:

- Restore đúng state của cả hai phía.
- Restore source offsets/positions nhất quán.
- Khôi phục watermark/timer nếu runtime hỗ trợ.
- Không cleanup sớm record vẫn còn quyền match.
- Không phát lại side effect đã commit ngoài delivery contract.

### Rescale

Khi tăng parallelism, state theo key group phải được phân phối lại. Kiểm thử hot key, key serialization và record đang chờ trước/sau rescale.

## 12. Những lỗi thường gặp khi join hai luồng

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Equi-join không time bound | State tăng liên tục | Định nghĩa window/interval/retention |
| TTL tùy tiện | Bỏ mất match hợp lệ | Gắn retention với business semantics |
| Chỉ giới hạn input queue | Join state vẫn phình | Budget riêng cho join state |
| Watermark bị kẹt | Cleanup không chạy | Kiểm tra input chậm/idle partition |
| Dùng processing time cho event-time join | Record hợp lệ bị expire | Dùng watermark/event-time frontier |
| Không tính hot key | Một subtask OOM | Skew metrics, key strategy, salting có chứng minh |
| Null key gom một partition | Hot partition và match sai | Định nghĩa null semantics |
| Xóa record sau match đầu tiên | Mất many-to-many output | Giữ tới khi window/interval đóng |
| Outer join phát null quá sớm | Late match tạo mâu thuẫn | Chờ watermark/timeout theo contract |
| Duplicate source không được xử lý | Duplicate join output | Event identity và deduplication |
| Salting hai phía không tương thích | Bỏ lỡ cặp match | Deterministic compatible routing |
| Chỉ nhìn heap | Disk/checkpoint vẫn tăng | Theo dõi state backend và checkpoint |
| Evict im lặng khi đầy | Mất record | Explicit overflow/late-data policy |
| Không test restore/rescale | Mất hoặc lặp state/output | Stateful recovery tests |

## 13. Java 17: bounded pending state theo key

Ví dụ sau minh họa một buffer giữ record đang chờ match. Nó giới hạn tổng số record và số record trên mỗi key. Caller truyền mốc hết hạn đã tính từ semantics của join; với event-time join, mốc này phải dựa trên watermark/interval/allowed lateness. Ví dụ không thay thế một join engine đầy đủ hoặc state backend có checkpoint.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class BoundedPendingByKey<K, V> {
    private record Pending<V>(V value, Instant expiresAt) {}
    record Expired<K, V>(K key, V value) {}

    private final Map<K, Deque<Pending<V>>> pending = new HashMap<>();
    private final int maxTotal;
    private final int maxPerKey;
    private int total;

    BoundedPendingByKey(int maxTotal, int maxPerKey) {
        if (maxTotal <= 0 || maxPerKey <= 0 || maxPerKey > maxTotal) {
            throw new IllegalArgumentException("Invalid state limits");
        }
        this.maxTotal = maxTotal;
        this.maxPerKey = maxPerKey;
    }

    synchronized boolean add(K key, V value, Instant expiresAt) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(value);
        Objects.requireNonNull(expiresAt);

        Deque<Pending<V>> entries = pending.get(key);
        if (total >= maxTotal ||
                (entries != null && entries.size() >= maxPerKey)) {
            return false;
        }

        if (entries == null) {
            entries = new ArrayDeque<>();
            pending.put(key, entries);
        }
        entries.addLast(new Pending<>(value, expiresAt));
        total++;
        return true;
    }

    synchronized List<V> valuesFor(K key) {
        Deque<Pending<V>> entries = pending.get(key);
        if (entries == null) {
            return List.of();
        }
        return entries.stream().map(Pending::value).toList();
    }

    synchronized List<Expired<K, V>> expireThrough(Instant safeThrough) {
        Objects.requireNonNull(safeThrough);
        List<Expired<K, V>> expired = new ArrayList<>();
        Iterator<Map.Entry<K, Deque<Pending<V>>>> keys =
            pending.entrySet().iterator();

        while (keys.hasNext()) {
            Map.Entry<K, Deque<Pending<V>>> keyEntry = keys.next();
            Iterator<Pending<V>> values = keyEntry.getValue().iterator();

            while (values.hasNext()) {
                Pending<V> item = values.next();
                if (!item.expiresAt().isAfter(safeThrough)) {
                    expired.add(new Expired<>(keyEntry.getKey(), item.value()));
                    values.remove();
                    total--;
                }
            }

            if (keyEntry.getValue().isEmpty()) {
                keys.remove();
            }
        }
        return List.copyOf(expired);
    }

    synchronized int pendingCount() {
        return total;
    }
}
~~~

Caller phải gọi expireThrough với completeness frontier hiện tại và xử lý danh sách trả về trước khi tiếp tục admission. add không tự xóa record hết hạn vì việc xóa im lặng sẽ làm mất cơ hội route chúng tới unmatched/late side output.

### Cách sử dụng trong join operator

1. Xác định expiration frontier theo window/interval và watermark phù hợp.
2. Gọi expireThrough khi completeness frontier tiến lên.
3. Route các record hết hạn tới unmatched/late side output theo contract.
4. Khi record mới tới, tìm tất cả record cùng key còn trong interval.
5. Emit mọi cặp match hợp lệ theo multiplicity contract.
6. Thêm record mới vào state nếu nó còn có thể match với event tương lai.
7. Nếu add trả false, thực hiện overflow policy có quan sát; không bỏ record âm thầm.

### Điều ví dụ chưa giải quyết

Buffer trên giới hạn số phần tử, chưa giới hạn byte; production cần thêm byte budget và maximum record size. Nó cũng dùng in-memory map, chưa có checkpoint/restore, partitioning hoặc concurrent state backend. Expiration chỉ an toàn khi caller tính đúng mốc theo semantics; không truyền wall-clock tùy tiện cho event-time join.

## 14. Java 17: kiểm thử per-key limit, global limit và expiration

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;

class BoundedPendingByKeyTest {
    @Test
    void enforcesPerKeyAndGlobalLimits() {
        Instant expiry = Instant.parse("2026-12-06T12:00:00Z");
        BoundedPendingByKey<String, String> state =
            new BoundedPendingByKey<>(3, 2);

        assertTrue(state.add("customer-1", "left-1", expiry));
        assertTrue(state.add("customer-1", "left-2", expiry));
        assertFalse(state.add("customer-1", "left-3", expiry));
        assertTrue(state.add("customer-2", "right-1", expiry));
        assertFalse(state.add("customer-3", "other-1", expiry));

        assertEquals(3, state.pendingCount());
        assertEquals(
            List.of("left-1", "left-2"),
            state.valuesFor("customer-1")
        );
    }

    @Test
    void returnsExpiredRecordsForExplicitRouting() {
        Instant start = Instant.parse("2026-12-06T12:00:00Z");
        BoundedPendingByKey<String, String> state =
            new BoundedPendingByKey<>(10, 5);

        assertTrue(state.add(
            "order-42", "unmatched-order", start.plusSeconds(10)
        ));
        assertTrue(state.expireThrough(start.plusSeconds(9)).isEmpty());

        List<BoundedPendingByKey.Expired<String, String>> expired =
            state.expireThrough(start.plusSeconds(10));

        assertEquals(1, expired.size());
        assertEquals("order-42", expired.get(0).key());
        assertEquals("unmatched-order", expired.get(0).value());
        assertEquals(0, state.pendingCount());
    }
}
~~~

Test xác minh state không vượt giới hạn per-key/global và record hết hạn được trả về để caller route rõ ràng. Nó không chứng minh watermark logic của một engine cụ thể; phần đó cần integration test với runtime và source watermark thật.

## 15. Kiểm thử join state trong pipeline thực tế

### Test cardinality và matching

- Một trái ghép một phải.
- Một trái ghép nhiều phải.
- Nhiều trái ghép một phải.
- Many-to-many trong cùng interval.
- Cùng key nhưng ngoài interval.
- Null/missing key theo contract.
- Duplicate event ID.
- Hai key khác nhau nhưng payload giống nhau.

So sánh cả output values lẫn multiplicity. Đừng chỉ so sánh distinct output nếu contract cho phép nhiều match.

### Test event time và watermark

- Hai event đến đúng thứ tự.
- Event trái đến trước, event phải đến sau.
- Event phải đến trước, event trái đến sau.
- Event đến ngay trước/sau watermark.
- Event đến trong allowed lateness.
- Event đến sau cleanup frontier.
- Một input partition idle rồi hoạt động lại.
- Timestamp lệch hoặc clock skew.

### Test skew và overload

- Một hot key có hàng nghìn record.
- Một phía tăng rate đột ngột.
- Một phía dừng phát trong một khoảng thời gian.
- Join output tạo fan-out lớn.
- State đạt max total hoặc max per-key.
- Spill storage gần đầy.
- Checkpoint chậm hoặc fail.

### Test recovery

1. Phát record ở cả hai phía.
2. Chờ join state có unmatched record.
3. Tạo checkpoint.
4. Phát thêm record và tạo một số match.
5. Dừng worker tại failure boundary.
6. Restore checkpoint.
7. Phát lại record theo source recovery semantics.
8. So sánh output, state, unmatched side output và side-effect ledger.

## 16. Metrics và cảnh báo cho stream join

| Metric | Ý nghĩa |
|---|---|
| join_left_input_total | Số record vào từ phía trái |
| join_right_input_total | Số record vào từ phía phải |
| join_left_pending_records | Record trái đang chờ match |
| join_right_pending_records | Record phải đang chờ match |
| join_state_bytes | Dung lượng state join |
| join_active_keys | Số key đang có state |
| join_max_records_per_key | State lớn nhất theo một key |
| join_unmatched_age | Tuổi record chưa có đối tác |
| join_match_total | Số cặp được ghép |
| join_output_total | Số output được phát |
| join_late_event_total | Số event đến muộn |
| join_expired_unmatched_total | Số record hết khả năng match |
| join_overflow_total | Số lần chạm giới hạn state |
| input_watermark_lag | Độ trễ watermark theo input |
| join_checkpoint_bytes | Dung lượng checkpoint của join |

### Alert nên dựa trên xu hướng

- State bytes tăng liên tục qua nhiều chu kỳ window.
- Unmatched age tiến sát retention bound.
- Watermark một phía không tiến trong thời gian bất thường.
- Chênh lệch input rate hai phía kéo dài.
- Một key/partition chiếm tỷ lệ state quá lớn.
- Overflow hoặc late event tăng đột biến.
- Checkpoint duration tăng cùng state size.

Không dùng raw key làm metric label nếu key cardinality cao. Dùng partition, key group, top-N diagnostic hoặc log đã mask để điều tra chi tiết.

## 17. Bài tập vận dụng

### Bài 1 — Equi-join không giới hạn

Hai stream được join theo customerId, không có time bound. Giải thích vì sao state có thể tăng mãi và đề xuất semantics cần bổ sung.

### Bài 2 — Ước lượng state

Stream A có 4.000 record/giây, stream B có 2.500 record/giây; mỗi phía giữ trung bình 90 giây. Ước lượng tổng số record state. Nếu mỗi record chiếm 2 KiB, tính memory payload thô.

### Bài 3 — Watermark bị kẹt

Một partition của payment stream không có dữ liệu trong 20 phút. Watermark tổng đứng yên và order state tăng. Nêu cách phân biệt idle partition với broker lag hoặc consumer bị backpressure.

### Bài 4 — Interval join

Payment có thể đến trước order 5 phút hoặc sau order 90 phút. Xác định record mỗi phía cần giữ tới thời điểm nào và watermark nào quyết định cleanup.

### Bài 5 — Outer join

Một left outer join phát order với payment=null ngay khi nhận order. Payment đến sau 2 phút. Phân tích vì sao output ban đầu có thể sai và cách watermark/allowed lateness xử lý.

### Bài 6 — Hot key

Một customer tạo 40% tổng event. Đề xuất metrics và cách xử lý skew. Nếu dùng salting, chứng minh hai phía vẫn ghép đủ cặp.

### Bài 7 — Many-to-many output

Trong một window có 300 record trái và 200 record phải cùng key. Tính số cặp tối đa và đề xuất cách giới hạn cardinality theo nghiệp vụ.

### Bài 8 — Recovery

Worker restart sau khi join output đã được ghi nhưng trước khi source offset commit. Thiết kế test để xác minh duplicate output không làm lặp side effect.

### Checklist trước khi đưa stream join vào production

- Join có time bound/window/interval hoặc version-retention contract rõ ràng không?
- Mỗi phía có retention được tính từ input rate và thời gian chờ không?
- State có giới hạn theo tổng records, bytes và per-key không?
- Maximum record size và join output cardinality có được kiểm soát không?
- Watermark từng input/partition có được theo dõi không?
- Idle partition và late event có policy rõ ràng không?
- TTL có khớp semantic retention không?
- Outer join có chờ đủ lâu trước khi phát unmatched result không?
- Key normalization, null và duplicate semantics đã rõ chưa?
- Hot key/skew có được phát hiện và xử lý an toàn không?
- Backpressure có truyền tới source và không tạo unbounded buffer khác không?
- Overflow/expired record có side output, DLQ hoặc reject có thể quan sát không?
- Checkpoint/restore/rescale có giữ state và source position nhất quán không?
- Load test có bao phủ input imbalance, hot key và output fan-out không?
- Metrics có join state bytes, unmatched age, watermark lag và overflow không?

Stream join cần một quy tắc hữu hạn để biết khi nào record không còn khả năng được ghép. Window, interval, watermark và retention tạo ra quy tắc đó; state budget, backpressure và overflow policy bảo vệ tài nguyên khi dữ liệu lệch tốc độ hoặc có key nóng. Khi các giới hạn này gắn với contract nghiệp vụ và được kiểm thử qua late event, duplicate, recovery và many-to-many output, join operator có thể chạy lâu dài mà không tích lũy dữ liệu chờ vô hạn hoặc âm thầm làm sai kết quả.
