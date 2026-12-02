# Giới hạn số lượng nhóm, bộ đệm và dữ liệu chờ ghép

Một pipeline có thể chạy đúng trên 1.000 bản ghi thử nghiệm nhưng cạn bộ nhớ khi nhận 100 triệu bản ghi thật. Nguyên nhân thường không chỉ là tổng số bản ghi: một phép `groupingBy` có thể tạo quá nhiều khóa, một hàng đợi có thể tích tụ dữ liệu nhanh hơn tốc độ tiêu thụ, hoặc một phép join phải giữ hàng nghìn bản ghi chưa tìm được đối tác. Trong luồng liên tục, những cấu trúc này có thể tăng mãi nếu không có giới hạn và chính sách thu hồi.

Trong chương **Thuật toán và tài nguyên** của module **DATA_PROCESSING**, mục tiêu là thiết kế **ngân sách tài nguyên và hợp đồng khi chạm giới hạn** cho các bước chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp. Bài kết hợp Java Collections/Stream API với cách nhìn của batch, streaming và xử lý phân tán; làm rõ bộ nhớ, CPU, thời gian chờ, điều tiết tải (*backpressure*), xử lý lỗi và cách kiểm chứng rằng việc giới hạn tài nguyên **không âm thầm làm sai kết quả**.

> Nguyên tắc: giới hạn tài nguyên phải đi cùng **quyết định ngữ nghĩa**. Khi hết chỗ, không được tự bỏ một nhóm, một bản ghi chờ ghép hay một sự kiện đang xếp hàng mà vẫn công bố kết quả như thể dữ liệu đầy đủ.

## 1. Ba loại giới hạn giải quyết ba nguy cơ khác nhau

| Loại trạng thái | Đơn vị chiếm chỗ | Nguyên nhân tăng | Hậu quả nếu không kiểm soát |
|---|---|---|---|
| **Số nhóm** (*group cardinality*) | Một khóa nhóm cùng accumulator | Nhiều `customerId`, SKU, tenant, cửa sổ | `HashMap`/state backend phình, checkpoint chậm, OOM |
| **Bộ đệm/hàng đợi** (*buffer/backlog*) | Một bản ghi hoặc một thông điệp đang chờ bước sau | Producer nhanh hơn consumer, sink chậm, retry | Độ trễ tăng, heap/đĩa đầy, backpressure lan ngược |
| **Dữ liệu chờ ghép** (*pending join*) | Một bản ghi bên trái/phải đang chờ match | Hai luồng đến lệch, khóa thiếu, cửa sổ rộng | State join lớn, match quá muộn hoặc fan-out lớn |

Ba kích thước không thể thay thế cho nhau:

- Một nhóm khách hàng nóng chỉ chiếm **một khóa** nhưng có thể nhận hàng triệu sự kiện/giây, làm nghẽn CPU hoặc gây overflow accumulator.
- Hàng triệu khóa mỗi khóa chỉ có một sự kiện có thể làm nhóm chiếm rất nhiều RAM dù tổng lượng dữ liệu nhỏ.
- Một queue có giới hạn **1.000 phần tử** vẫn có thể vượt RAM nếu phần tử là payload nhiều MB.
- Một join chỉ giữ 50 khóa nhưng mỗi khóa chứa 100.000 bản ghi chờ cũng rất lớn.

Vì vậy, cần đo ít nhất **số khóa**, **số bản ghi**, **bytes ước lượng**, **tuổi bản ghi lâu nhất** và **tốc độ tăng/giảm**; đồng thời kiểm tra bội số match có thể sinh ra ở đầu ra.

## 2. Xác định ngân sách tài nguyên trước khi chọn thuật toán

Giả sử một operator được cấp ngân sách bộ nhớ hữu dụng `M`. Một cách lập kế hoạch sơ bộ:

\[
M_{\text{state}} + M_{\text{buffers}} +
M_{\text{pendingJoin}} + M_{\text{inFlight}} +
M_{\text{overhead}} \le M_{\text{usable}}.
\]

Trong đó:

- `M_state`: các accumulator, keyed state, cửa sổ, dấu khử trùng.
- `M_buffers`: queue, buffer đầu vào/đầu ra và các lô chưa ghi.
- `M_pendingJoin`: sự kiện hai phía còn chờ match, metadata thời gian, chỉ mục.
- `M_inFlight`: các bản ghi hiện đang xử lý, serialize, network và output chưa được ack.
- `M_overhead`: Java object headers, `HashMap` buckets, GC, thread stacks, runtime, cache, checkpoint buffers và các chi phí khác.

Đây là **mô hình ngân sách**, không phải khẳng định có thể đo chính xác heap bằng cách cộng kích thước payload. Cấu trúc Java trong bộ nhớ thường tốn nhiều hơn số byte của JSON hoặc dữ liệu thô; cần đo thực nghiệm trong JVM và runtime cụ thể.

### Ví dụ ước lượng theo số khóa và TTL

Giả sử hệ nhận trung bình **1.200 khóa nhóm mới/giây**, mỗi nhóm sống khoảng **5 phút** và ít được làm mới TTL:

\[
1{,}200 \times 300 = 360{,}000\ \text{nhóm đang hoạt động (ước lượng)}.
\]

Nếu mỗi entry được giả định chiếm **256 byte** gồm nội dung và metadata, phần state thô khoảng:

\[
360{,}000 \times 256 = 92{,}160{,}000\ \text{byte}
\approx 87.9\ \text{MiB}.
\]

Nếu bộ nhớ thực gồm object, index và chi phí runtime lớn hơn ước tính thô, mức sử dụng có thể cao hơn đáng kể. Với 8 worker, **không tự chia 360.000 cho 8** nếu phân phối khóa bị lệch: một `hot key`, tenant lớn hoặc nhiều cửa sổ cùng tồn tại có thể làm một worker vượt giới hạn dù tổng hệ thống còn RAM.

Đối với queue, một ước lượng đơn giản theo thông lượng:

\[
\Delta backlog \approx (\lambda_{\text{in}}-\lambda_{\text{out}})\times \Delta t
\]

khi tốc độ vào `\lambda_in` vượt tốc độ xử lý `\lambda_out` trong khoảng thời gian `\Delta t` và không có điều tiết/ngắt nguồn. Nếu producer gửi 4.000 bản ghi/giây, sink chỉ nhận 3.000 bản ghi/giây trong 60 giây, backlog tăng khoảng **60.000 bản ghi**. Với payload trung bình 1 KiB, chỉ phần dữ liệu đã xấp xỉ 58,6 MiB, **chưa tính** overhead và những bản ghi vượt kích thước trung bình.

### Bốn nhóm hạn mức cần công bố

| Hạn mức | Ví dụ | Bảo vệ điều gì? |
|---|---|---|
| **Count quota** | `maxGroups=50_000`, `maxPending=10_000` | Số entry/key, index và áp lực state |
| **Byte quota** | `maxQueuedBytes=64 MiB` | Tránh phần tử lớn làm vô hiệu hạn mức theo số lượng |
| **Age/retention quota** | Bản chờ ghép tối đa theo event-time hoặc SLA xác định | Không giữ dữ liệu vô hạn |
| **Rate/concurrency quota** | Số tác vụ I/O đang chạy, tốc độ tạo nhóm mới | Bảo vệ CPU, network, pool kết nối và sink |

Hạn mức nên tính ở **cấp operator, partition/worker và toàn job**. Nếu từng worker có giới hạn 20.000 pending mà job tự mở từ 4 lên 20 worker, tổng dung lượng tối đa có thể tăng gấp 5; phải dự trù ngân sách chung tương ứng.

## 3. Khi chạm giới hạn, hệ thống phải làm gì?

Không có một chính sách đúng cho mọi workload. Các chiến lược và tác động:

| Chiến lược | Khi phù hợp | Cảnh báo về độ đúng |
|---|---|---|
| **Backpressure / chặn nhận thêm** | Nguồn có thể tạm dừng, có ack/retry | Không được ack nguồn trước khi dữ liệu được lưu hoặc chuyển giao bền vững |
| **Reject có mã lỗi, retry sau** | Nguồn có khả năng retry, giới hạn tải rõ ràng | Retry vô hạn không điều tiết có thể tạo bão tải |
| **Spill ra đĩa/ngoài RAM** | Batch/external sort, state lớn | Cần tính cả dung lượng đĩa, I/O và khôi phục |
| **Partition/shard theo khóa** | Nhiều khóa, có thể chia owner | Không sửa được vấn đề hot key hay fan-out ngữ nghĩa |
| **Finalize và evict đúng hạn** | Cửa sổ đã chốt, session hết hạn, state không còn cần | Xóa sớm có thể làm mất late event hoặc cho replay tính lại |
| **Giữ Top-K/approximate sketch** | Chỉ cần top nhóm hoặc distinct xấp xỉ | **Thay đổi câu hỏi và sai số**, không thể gọi là tổng hợp chính xác |
| **Quarantine/dead-letter có kiểm soát** | Bản ghi lỗi, thiếu tham chiếu quá hạn | Phải đảm bảo nhánh lỗi thực sự lưu được dữ liệu và có quy trình xử lý |
| **Fail job an toàn** | Yêu cầu tính đúng cao, không có lựa chọn bảo toàn khác | Tốt hơn phát báo cáo im lặng bị thiếu hàng |

**Không chọn “drop oldest” như mặc định** cho giao dịch tài chính, tồn kho hoặc event bắt buộc xử lý. Nếu ứng dụng telemetry chấp nhận sampling/drop, hãy công bố rõ tỷ lệ lấy mẫu, số bản ghi bị bỏ, phạm vi ảnh hưởng và không trình bày kết quả như dữ liệu đầy đủ.

### Admission control cần diễn ra trước khi gây tác động

Nếu biết không còn khả năng giữ một sự kiện chờ join, quyết định **từ chối/điều tiết** nên xảy ra **trước khi ack** và trước khi tạo tác động downstream khó đảo ngược. Khi vừa ghi state vừa phát output, phải xét tính nguyên tử hoặc giao thức idempotency; một điều kiện kiểu `if (queue.size() < limit)` rồi mới `queue.add()` trên nhiều thread không tạo thao tác admission nguyên tử.

## 4. Số nhóm tăng thế nào trong `groupingBy` và keyed aggregation?

Giả sử một pipeline cần tổng số cent theo `(tenantId, customerId)`. Trong Java:

```java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

record Sale(String eventId, String tenantId,
            String customerId, long amountCents) {}
record GroupKey(String tenantId, String customerId) {}

List<Sale> sales = List.of(
    new Sale("e1", "T1", "C1", 100L),
    new Sale("e2", "T1", "C2", 200L),
    new Sale("e3", "T1", "C1", 300L)
);

Map<GroupKey, Long> sums = sales.stream().collect(
    Collectors.groupingBy(
        s -> new GroupKey(s.tenantId(), s.customerId()),
        Collectors.summingLong(Sale::amountCents)
    )
);
// T1/C1 = 400; T1/C2 = 200
```

`Collectors.groupingBy` hữu ích cho **tập hữu hạn vừa bộ nhớ**, nhưng không có tham số “tối đa K khóa”. Số phần tử trong map kết quả tăng theo số khóa khác nhau, không theo một giới hạn ngầm của Stream API.

Độ phức tạp ước lượng cho `n` sự kiện và `g` khóa khác nhau, dùng hash map với phân phối hash hợp lý: thời gian thường khoảng `O(n)` trung bình và bộ nhớ theo `O(g)` cho accumulator, cộng bộ nhớ nguồn và overhead. Đây không phải bảo đảm thời gian xấu nhất; các hàm hash, xử lý dữ liệu, rehash và trường hợp dữ liệu đối kháng có thể khiến chi phí tăng.

Các điểm thường gây tăng cardinality:

- Gộp nhầm khóa nghiệp vụ với `eventId`/`traceId` luôn khác nhau: gần như **mỗi bản ghi thành một nhóm**.
- Dùng chuỗi timestamp đến mili- hoặc micro-giây làm nhóm mà không gom cửa sổ.
- Bỏ `tenantId` rồi phát hiện trùng khóa, sau đó sửa sang khóa nhiều chiều làm số nhóm tăng.
- Không chuẩn hóa giá trị kênh, ID, locale; cùng một thực thể bị tách thành nhiều nhóm.
- Giữ state theo `(key, window)`: một khách có thể xuất hiện trong nhiều cửa sổ còn hiệu lực.
- Không xóa nhóm sau khi cửa sổ/session đã chốt, dẫn tới tích lũy từ nhiều ngày.

**Đừng chữa “quá nhiều nhóm” bằng cách bỏ các phần của khóa nghiệp vụ.** Gộp các tenant vào cùng customerId có thể làm hỏng tính tách biệt và số liệu. Phải biết hợp đồng chính xác rồi chọn giới hạn/chiến lược.

## 5. Java 17: accumulator có `maxGroups` và admission rõ ràng

Ví dụ sau minh họa một **batch aggregator đơn luồng** giữ tổng cent theo khách. Trước khi nhận **một khóa mới**, nó kiểm `maxGroups`. Nếu đạt hạn mức, hàm **ném lỗi trước khi thay đổi state** thay vì âm thầm bỏ một nhóm khác.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class BoundedGroupTotals {
    private final int maxGroups;
    private final Map<GroupKey, Long> totals = new HashMap<>();

    BoundedGroupTotals(int maxGroups) {
        if (maxGroups <= 0) {
            throw new IllegalArgumentException("maxGroups must be positive");
        }
        this.maxGroups = maxGroups;
    }

    void add(Sale sale) {
        Objects.requireNonNull(sale, "sale");
        if (sale.tenantId() == null || sale.tenantId().isBlank()
                || sale.customerId() == null || sale.customerId().isBlank()
                || sale.eventId() == null || sale.eventId().isBlank()
                || sale.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid sale");
        }

        GroupKey key = new GroupKey(
            sale.tenantId(), sale.customerId()
        );
        Long previous = totals.get(key);
        if (previous == null && totals.size() >= maxGroups) {
            throw new IllegalStateException("GROUP_CAPACITY_EXCEEDED");
        }

        // Tính trước khi ghi, tránh cập nhật bằng số đã overflow.
        long next = Math.addExact(
            previous == null ? 0L : previous,
            sale.amountCents()
        );
        totals.put(key, next);
    }

    int groupCount() {
        return totals.size();
    }

    Map<GroupKey, Long> snapshot() {
        return Map.copyOf(totals);
    }
}
```

Sử dụng:

```java
BoundedGroupTotals groups = new BoundedGroupTotals(2);

groups.add(new Sale("e1", "T1", "C1", 100L)); // nhóm 1
groups.add(new Sale("e2", "T1", "C2", 200L)); // nhóm 2
groups.add(new Sale("e3", "T1", "C1", 300L)); // cập nhật nhóm cũ

// groups.groupCount() == 2
// groups.snapshot().get(new GroupKey("T1","C1")) == 400L

try {
    groups.add(new Sale("e4", "T1", "C3", 500L));
} catch (IllegalStateException capacity) {
    // Chưa được coi là đã xử lý e4.
    // Chuyển sang cơ chế retry/spill/fail theo pipeline.
}
```

Sau khi e4 bị từ chối, `maxGroups` vẫn là 2, các tổng hiện có không bị giảm. **Việc bắt exception ở ví dụ không có nghĩa được ack/bỏ e4**: caller phải giữ được input để retry hoặc phát sự cố và không công bố kết quả như đã xử lý đủ dữ liệu.

### Những bảo đảm mà ví dụ chưa cung cấp

- `HashMap` không thread-safe; dùng một thread hoặc owner duy nhất cho state. `synchronized` hoặc `ConcurrentHashMap` cũng chưa giải quyết giới hạn toàn job hay checkpoint.
- `maxGroups` chỉ giới hạn **số khóa**, không giới hạn bytes của khóa, số sự kiện/giây, overhead JVM hoặc các bản ghi nguồn còn giữ.
- `Map.copyOf` tạo bản sao của map; nếu số nhóm lớn, việc snapshot cũng tiêu tốn bộ nhớ tạm. Với kết quả lớn, cần cơ chế streaming/spill/snapshot của backend.
- `Sale.eventId` không dùng trong phép cộng: giả định dữ liệu **đã khử trùng sự kiện theo danh tính** ở ranh giới trước. Replay chưa khử trùng sẽ cộng hai lần.
- Không có phương thức evict: ví dụ dành cho tập hữu hạn có giới hạn. Với streaming phải kết hợp **cửa sổ, state backend và chính sách đóng/thu hồi**.
- Không có bảo đảm nguyên tử với sink. Việc `add` thành công và việc ghi kết quả ra ngoài là hai thao tác khác nhau cần phối hợp.

Nếu yêu cầu “một nhóm mỗi ngày”, khóa có thể là `(tenantId, customerId, businessDate)` và số nhóm tăng theo ngày đang mở. Chỉ xóa các nhóm của ngày cũ khi late-data/window policy và khả năng cập nhật kết quả đã cho phép.

## 6. Khi nhóm vượt ngân sách: chọn hướng giải đúng ngữ nghĩa

### 6.1. Batch: phân vùng hoặc external aggregation

Khi không đủ RAM để giữ mọi nhóm:

1. **Hash-partition theo khóa nhóm** ra nhiều bucket trên đĩa, để mọi bản ghi cùng `GroupKey` rơi vào **cùng bucket**.
2. Đọc từng bucket có kích thước phù hợp, tính tổng chính xác bằng map, ghi kết quả.
3. Nếu một bucket vẫn quá lớn, chia tiếp theo cùng khóa/hash hoặc dùng **external sort theo khóa**, rồi reduce các bản ghi liên tiếp cùng khóa.
4. Đối soát số bản ghi và tổng tiền giữa input với output theo hợp đồng, đồng thời kiểm tra overflow.

Chia input thành các chunk tùy ý rồi **ghi tổng cuối cho từng chunk** không tự tạo kết quả toàn cục: cùng một customer có thể nằm ở nhiều chunk, nên cần bước **merge partial aggregates theo cùng khóa**. Với phép `SUM` số nguyên (có kiểm tra overflow) và `COUNT`, partial results có thể được gộp theo các quy tắc tương ứng. Với distinct khách hoặc top-K không đơn giản, cần giữ thông tin đủ để merge đúng.

### 6.2. Streaming: key/window state và dọn đúng hạn

Với số nhóm tăng theo cửa sổ, có thể:

- Giới hạn số cửa sổ đồng thời dựa trên window size, slide và allowed lateness.
- Dùng keyed state trên backend có TTL/timer và checkpoint.
- Dọn state **sau khi** hết trách nhiệm nhận late event theo hợp đồng.
- Giới hạn số nhóm đang mở và từ chối/backpressure khi quá ngân sách, thay vì xóa bất kỳ nhóm nào.

**Eviction theo LRU** chỉ phù hợp khi dữ liệu được phép mất khỏi cache hoặc có thể nạp lại chính xác từ nguồn. Nếu nhóm đang chứa tổng doanh thu chưa chốt và LRU xóa nó, những sự kiện tiếp theo có thể làm tổng bắt đầu lại từ 0 và báo cáo sai.

### 6.3. Chỉ cần Top-K hoặc ước lượng

Nếu câu hỏi thật sự là “10 khách có doanh thu cao nhất”, có thể tối ưu theo thuật toán Top-K, nhưng với **dữ liệu cập nhật theo dòng**, việc chỉ giữ 10 nhóm hiện đang dẫn đầu **không đủ** để tìm chính xác Top-K cuối khi những nhóm bị bỏ sau đó tiếp tục nhận đóng góp. Cần thuật toán và state đủ điều kiện, hoặc hai lượt xử lý/hợp nhất chính xác.

Nếu KPI chấp nhận ước lượng, có thể dùng sketch/histogram hoặc thuật toán heavy hitters và công bố sai số. Đây là **thay đổi đặc tả chỉ số**, không phải một cách âm thầm làm cho kết quả chính xác vừa bộ nhớ.

## 7. Bộ đệm có giới hạn: số phần tử, bytes và thời gian chờ

Buffer hấp thụ chênh lệch ngắn hạn giữa producer và consumer. Nhưng buffer vô hạn chỉ biến nghẽn tải tạm thời thành OOM muộn hơn.

```text
Reader (nhanh) -> [queue hữu hạn] -> Transformer -> [queue hữu hạn] -> Sink (chậm)
                       ^                               ^
                  limit & metrics                 limit & metrics
                       |
                backpressure upstream
```

Các câu hỏi cần trả lời:

- **Dung lượng:** tối đa bao nhiêu phần tử, bao nhiêu bytes, bao nhiêu bản ghi đang xử lý?
- **Thời hạn:** phần tử lâu nhất được chờ bao lâu? Có timeout và xử lý đúng khi quá hạn không?
- **Admission:** khi đầy, producer chờ, retry, spill, hay trả lỗi? Ai giữ quyền sở hữu bản ghi?
- **Ack:** mốc nào cho phép cam kết offset/ack nguồn? Việc đưa vào queue **RAM** chưa phải lưu bền.
- **Dừng/restart:** dữ liệu đang trong queue có bị mất khi crash không? Có replay an toàn không?
- **Công bằng:** một tenant hoặc hot key có thể chiếm hết queue, làm những nhóm khác bị đói không?

### Java 17: `ArrayBlockingQueue` có giới hạn

`ArrayBlockingQueue` có sức chứa cố định và thao tác `offer`/`take` đồng bộ giữa các thread. Ví dụ:

```java
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.TimeUnit;

final class BoundedInbox<T> {
    private final ArrayBlockingQueue<T> queue;

    BoundedInbox(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        queue = new ArrayBlockingQueue<>(capacity);
    }

    void submit(T item, long maxWaitMillis)
            throws InterruptedException {
        Objects.requireNonNull(item, "item");
        if (maxWaitMillis < 0) {
            throw new IllegalArgumentException("Negative wait");
        }
        boolean accepted = queue.offer(
            item, maxWaitMillis, TimeUnit.MILLISECONDS
        );
        if (!accepted) {
            throw new IllegalStateException("INBOX_CAPACITY_EXCEEDED");
        }
    }

    T take() throws InterruptedException {
        return queue.take();
    }

    int queuedCount() {
        return queue.size();
    }
}
```

Trong mô hình hai thread, producer gọi `submit`; consumer gọi `take` rồi xử lý. Nếu queue đầy, producer chờ tối đa `maxWaitMillis`; nếu vẫn đầy thì nhận lỗi rõ ràng. **Caller phải giữ bản ghi chưa được nhận để retry hoặc chuyển sang cơ chế bền**, không bỏ qua exception và tiếp tục ack.

Trong ứng dụng thật:

- Không dùng một lời gọi chặn lâu trong event loop không cho phép block; chọn API bất đồng bộ/backpressure tương ứng.
- Bắt `InterruptedException` ở tầng có quyền điều phối, khôi phục trạng thái interrupt hoặc hủy tác vụ phù hợp; không nuốt ngắt để tiếp tục nhận thêm vô hạn.
- Queue hạn chế **số phần tử đang chờ**, không bao gồm các phần tử consumer đã lấy ra nhưng chưa ghi xong. Cần quota `inFlight` riêng.
- Dung lượng theo `count` không thay giới hạn `bytes`, đặc biệt khi thông điệp có payload kích thước biến động.
- Queue RAM không tạo durability. Muốn replay không mất cần lưu nguồn/offset hoặc hàng đợi bền, cùng chính sách ack chính xác.

### Kiểm soát bytes

Một thiết kế byte quota có thể theo dõi `reservedBytes`. Trước khi enqueuing một payload, tính kích thước theo **biểu diễn thực được chọn**, từ chối payload vượt `maxItemBytes`, rồi **đặt trước quota một cách nguyên tử**. Sau khi dequeue/xử lý hoặc hủy có kiểm soát, giải phóng reservation đúng một lần.

Đếm byte của JSON thô không phản ánh chính xác heap Java (object/header/array/GC). Hãy dùng phép đo/cấu hình thực nghiệm và headroom; định nghĩa rõ `queuedBytes` tính cả serialization, index hay chỉ payload. Cần thiết kế thứ tự reservation và `queue.offer` để khi offer thất bại **hoàn lại quota**, tránh rò rỉ reservation hoặc race giữa nhiều producer.

## 8. Dữ liệu chờ ghép: rủi ro khác queue thông thường

Join giữa hai nguồn phải quyết định một bản ghi phía trái được giữ bao lâu khi chưa có dữ liệu phía phải. Ví dụ đọc dòng mua hàng trước khi danh mục sản phẩm được nạp:

```text
Order O1 (SKU-X) ---> [pending by SKU-X] -----+
                                               |
Catalog SKU-X (category=BOOK) -----------------+---> Enriched O1
```

Không phải mọi join đều cần buffer từng record. Nếu bảng reference đủ nhỏ và snapshot đã sẵn có, có thể xây `Map<SKU, Reference>` trước rồi lookup; nếu reference không bao giờ đến, bản chờ cần **timeout/rejected path** hoặc công bố thiếu thông tin theo chính sách.

Một pending join có thể cần giới hạn:

| Giới hạn | Ví dụ | Mục đích |
|---|---|---|
| Tổng pending mỗi worker | 10.000 orders | Tránh chiếm toàn heap |
| Pending trên mỗi key | 100 orders/SKU | Một SKU thiếu reference không chiếm hết ngân sách |
| Bytes mỗi order/bộ đệm | 16 KiB/order, 64 MiB tổng | Chặn payload khổng lồ |
| Tuổi pending | 5 phút processing-time hoặc theo watermark | Không giữ mãi khóa không thể match |
| Số match phát ra mỗi đợt | 500 output/in-flight | Tránh nổ bộ đệm output khi một reference mở khóa nhiều order |
| Số key reference cache | Theo snapshot/version | Giới hạn dimension cache riêng, tránh nhầm với pending |

**Giới hạn pending không đủ để giới hạn fan-out:** nếu phép join là N:M, một khóa có 1.000 sự kiện trái và 300 sự kiện phải có thể sinh **300.000 cặp đầu ra**, dù chỉ có một key. Phải kiểm soát **match multiplicity**, output quota và ranh giới nghiệp vụ, không chỉ số khóa hoặc số bản ghi đang chờ.

## 9. Java 17: chờ reference có quota tổng và quota mỗi khóa

Ví dụ sau mô phỏng một phép làm giàu **N:1**, ở đó mỗi SKU có **một bản catalog bất biến trong một snapshot**. Catalog có thể đến sau order. Hệ giữ đơn chờ theo SKU, giới hạn đồng thời **tổng số order** và **số order mỗi SKU**. Khi catalog xuất hiện, các order đang đợi được đưa ra để caller xử lý.

Đây là bài tập về *admission và cardinality*, **không phải** cài đặt production streaming join: không có event-time window, TTL, checkpoint, sink transaction hay durability. Nếu giá/danh mục thay đổi theo thời gian, cần temporal/as-of join theo phiên bản có hiệu lực, không dùng một cache hiện tại cho mọi order.

### Mô hình dữ liệu

```java
record Purchase(String purchaseId, String sku, long amountCents) {}
record Catalog(String sku, String category) {}
record EnrichedPurchase(Purchase purchase, String category) {}
```

### Bộ ghép có giới hạn

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class BoundedCatalogJoin {
    private final int maxPendingTotal;
    private final int maxPendingPerSku;
    private final Map<String, Catalog> references = new HashMap<>();
    private final Map<String, ArrayDeque<Purchase>> pending = new HashMap<>();
    private int pendingTotal;

    BoundedCatalogJoin(int maxPendingTotal, int maxPendingPerSku) {
        if (maxPendingTotal <= 0 || maxPendingPerSku <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }
        this.maxPendingTotal = maxPendingTotal;
        this.maxPendingPerSku = maxPendingPerSku;
    }

    private static void validatePurchase(Purchase p) {
        if (p == null || p.purchaseId() == null
                || p.purchaseId().isBlank()
                || p.sku() == null || p.sku().isBlank()
                || p.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid purchase");
        }
    }

    Optional<EnrichedPurchase> accept(Purchase purchase) {
        validatePurchase(purchase);
        Catalog ref = references.get(purchase.sku());
        if (ref != null) {
            return Optional.of(
                new EnrichedPurchase(purchase, ref.category())
            );
        }

        ArrayDeque<Purchase> queue = pending.get(purchase.sku());
        int perSku = queue == null ? 0 : queue.size();
        if (pendingTotal >= maxPendingTotal
                || perSku >= maxPendingPerSku) {
            // Không thêm vào pending; caller phải retry/spill.
            throw new IllegalStateException("JOIN_PENDING_CAPACITY");
        }
        if (queue == null) {
            queue = new ArrayDeque<>();
            pending.put(purchase.sku(), queue);
        }
        queue.addLast(purchase);
        pendingTotal++;
        return Optional.empty();
    }

    List<EnrichedPurchase> onCatalog(Catalog ref) {
        if (ref == null || ref.sku() == null
                || ref.sku().isBlank()
                || ref.category() == null
                || ref.category().isBlank()) {
            throw new IllegalArgumentException("Invalid catalog");
        }

        Catalog existing = references.get(ref.sku());
        if (existing != null && !existing.equals(ref)) {
            throw new IllegalStateException(
                "CONFLICTING_CATALOG_SNAPSHOT"
            );
        }
        if (existing != null) {
            return List.of(); // Bản catalog giống hệt đã được nhận.
        }

        references.put(ref.sku(), ref);
        ArrayDeque<Purchase> waiting = pending.remove(ref.sku());
        if (waiting == null) {
            return List.of();
        }
        List<EnrichedPurchase> output = new ArrayList<>(waiting.size());
        for (Purchase purchase : waiting) {
            output.add(new EnrichedPurchase(
                purchase, ref.category()
            ));
        }
        pendingTotal -= waiting.size();
        return List.copyOf(output);
    }

    int pendingCount() {
        return pendingTotal;
    }
}
```

Ví dụ:

```java
BoundedCatalogJoin join = new BoundedCatalogJoin(3, 2);

Optional<EnrichedPurchase> p1 =
    join.accept(new Purchase("P1", "SKU-X", 1000));
Optional<EnrichedPurchase> p2 =
    join.accept(new Purchase("P2", "SKU-X", 2000));
// p1/p2 = Optional.empty(): đang chờ; pendingCount() == 2

try {
    join.accept(new Purchase("P3", "SKU-X", 3000));
} catch (IllegalStateException capacity) {
    // Quota mỗi SKU bị chạm; P3 KHÔNG được ack như đã xử lý.
}

List<EnrichedPurchase> matched =
    join.onCatalog(new Catalog("SKU-X", "BOOK"));
// matched.size() == 2; pendingCount() == 0

Optional<EnrichedPurchase> p4 =
    join.accept(new Purchase("P4", "SKU-X", 4000));
// p4.isPresent() == true vì catalog đã có.
```

### Những giới hạn chưa được giải quyết trong code

- Đơn luồng: `HashMap`, `ArrayDeque` và `pendingTotal` không được cập nhật đồng thời bởi nhiều thread.
- `Optional.empty()` có nghĩa “đã **nhận vào state RAM để chờ**”, không có nghĩa bản ghi đã được lưu bền hay đã phát output.
- `onCatalog` lấy pending ra trước khi caller ghi output; nếu tiến trình chết sau đó, các purchase có thể mất. Production cần **state bền/checkpoint + replay hoặc outbox/idempotent sink**, không ack chỉ vì đã lấy ra khỏi queue.
- Một lần `onCatalog` có thể tạo danh sách lớn; cần stream/batch output với backpressure và không xóa state trước khi đảm bảo giao nhận khi quy mô lớn.
- Không có deadline/TTL: nếu catalog không bao giờ đến, bản ghi đọng lại cho đến khi hết quota. Cần chính sách timeout và chuyển giao bản ghi không match sang kênh kiểm soát.
- `references` cũng tăng theo số SKU; cần quota/snapshot version/eviction riêng. Nếu catalog được cập nhật hoặc có nhiều revision, phải dùng mô hình temporal chứ không “last received wins”.
- `Purchase` có thể bị gửi lại; code không dedup `purchaseId`. Nếu không có cơ chế chống trùng upstream/sink, một purchase có thể được join và phát hai lần.

**Điểm học quan trọng:** quota tổng và quota theo khóa chỉ đảm bảo không có **số lượng pending vô hạn trong cấu trúc này**. Nó không chứng minh dữ liệu không mất khi crash, không giới hạn bytes của từng record, và không giải quyết tính đúng của join khi thời gian, phiên bản hay cardinality thay đổi.

## 10. TTL và watermark: giải phóng pending đúng thời điểm

Trong **stream–stream join**, hai phía có thể đến sai thứ tự. Giữ một bản ghi đến khi chắc chắn không còn đối tác hợp lệ đòi hỏi **điều kiện hoàn tất** theo kiểu join và thời gian.

Giả sử một sự kiện trái có `eventTime = t_L` và có thể match sự kiện phải nếu:

\[
t_L - 2\text{ phút} \le t_R \le t_L + 5\text{ phút}.
\]

Để biết một bản ghi trái sẽ **không** còn match mới, hệ cần căn cứ vào **watermark tiến độ bên phải**, khoảng cho phép trễ và chính sách cửa sổ. Một quy tắc khái niệm là chỉ giải phóng state của bản ghi trái sau khi phía phải đã vượt **thời điểm mới nhất còn có thể match** `t_L + 5 phút`, cộng các điều kiện allowed lateness mà runtime áp dụng. Ranh giới `>` hoặc `>=` và cách xóa theo timer phải tuân thủ framework cụ thể, nhất là tại biên khoảng.

Tương tự, phía phải phải được giữ đến khi watermark phía trái vượt ngưỡng phù hợp. **Không được áp cùng một TTL processing-time 5 phút** cho cả hai phía rồi kết luận không còn match, vì event đến muộn có thể vẫn thuộc cửa sổ hợp lệ.

### Thời điểm hết hạn và quyết định đầu ra

| Tình huống | Hành vi có thể đúng |
|---|---|
| INNER JOIN, không có match khi hết hạn | Không phát kết quả match; ghi số unmatched/expired để đối soát |
| LEFT OUTER JOIN, hết hạn không có match | Phát bản ghi left với phần reference thiếu theo policy |
| Phát outer join tạm rồi match đến muộn | Có thể cần update/retraction của kết quả trước |
| Late event còn nằm trong allowed lateness | Bổ sung match và sửa kết quả được phép cập nhật |
| Late event vượt hạn đã công bố | Side output/quarantine/historical correction theo hợp đồng |

**Watermark không bảo đảm tuyệt đối không có late event**; nó là công cụ xác định mức tiến độ theo chính sách. Nếu yêu cầu sửa lịch sử bất kể muộn bao lâu, một pending state TTL ngắn không đủ: cần changelog, snapshot hoặc đường backfill/reconciliation có khả năng tái dựng kết quả.

### Xóa state cần đi kèm khả năng sửa sai

Trạng thái join có thể được dọn sau khi hết hạn xử lý thường xuyên, nhưng kết quả cuối có thể còn phải lưu lâu trong sink. Nếu phát lại dữ liệu lịch sử, pipeline phải biết đang tái tính một snapshot và thay thế output nào. **TTL của pending join** và **thời hạn lưu dữ liệu nghiệp vụ** là hai chính sách khác nhau.

## 11. Tránh bùng nổ kết quả join do fan-out

Ngay cả khi pending được giới hạn, join vẫn có thể sinh số kết quả rất lớn nếu một khóa có nhiều bản ghi hai phía:

\[
\text{matches}(k)=L(k)\times R(k)
\]

với điều kiện join equality đơn giản, mọi cặp trong cùng khóa đều hợp lệ và không có điều kiện thời gian/loại bổ sung.

Ví dụ một key có 1.000 dòng trái và 300 dòng phải có thể sinh **300.000 cặp đầu ra**. Khi phía phải đến cùng lúc, một phép `flatMap` xây `List` tất cả match trước khi ghi có thể đẩy heap lên rất cao. Giới hạn `maxPending=1_300` **không giới hạn** `matches=300_000`.

Các lựa chọn kỹ thuật:

1. **Rà soát cardinality nghiệp vụ:** lẽ ra là N:1, hay N:M thật sự? Có bỏ thiếu điều kiện `tenantId`, version, currency, event-time?
2. **Semi-join/EXISTS** nếu chỉ cần biết có đối tác; không sinh toàn bộ cặp.
3. **Lookup một phiên bản tham chiếu** đã xác nhận unique nếu ý định là enrichment N:1.
4. **Chunk đầu ra và backpressure** nếu thật sự cần mọi cặp; bảo vệ in-flight output và sink.
5. **Quy tắc giới hạn match hoặc quota** chỉ khi được nghiệp vụ công nhận; không tự cắt 300.000 thành 1.000 rồi gọi là kết quả chính xác.
6. **Quan sát hot key và fan-out ratio**; tách phép join/partition phù hợp nhưng không thay ngữ nghĩa.

Khóa nóng có thể tạo nghẽn CPU và network ngay cả khi state chiếm ít bytes. Vì vậy bộ giới hạn phải xem cả **số match/giây, số output trong chuyến bay và thời gian xử lý per key**.

## 12. Chi phí thuật toán: đếm cả state và dữ liệu trung gian

| Công đoạn | Cách triển khai | Chi phí điển hình | Rủi ro cần giám sát |
|---|---|---|---|
| Group sum trên hash map | Một accumulator/key | `O(n)` thời gian trung bình, `O(g)` state | Số nhóm `g` tăng, key dài, hot key |
| Sort toàn bộ | `stream.sorted(...)` | `O(n log n)` thời gian; bộ nhớ tùy nguồn/triển khai | Dữ liệu lớn hơn RAM, sort stateful |
| Top-K bằng heap | Giữ K ứng viên | `O(n log(K+1))`, `O(K)` heap | K lớn; nếu cần Top-K theo nhóm đang cập nhật thì state phức tạp hơn |
| Exact distinct | `HashSet<Key>` | `O(n)` trung bình, `O(d)` state | Số giá trị khác nhau `d` tăng |
| Approx distinct | Sketch tương thích | Bộ nhớ phụ thuộc cấu hình | Sai số; không dùng làm dedup chính xác |
| Queue bounded | `ArrayBlockingQueue` | Thường `O(1)` mỗi offer/take | Capacity theo count không giới hạn bytes |
| Hash join bounded | Index rồi lookup | Lookup trung bình nhanh; output phụ thuộc số match | State hai phía, fan-out và late data |
| Join nested-loop không index | Quét các bản ghi một phía cho mỗi bản ghi phía kia | Có thể tiến gần `O(L×R)` | CPU và lượng cặp bùng nổ |
| External sort/aggregation | Spill, sort, merge | Phụ thuộc I/O và số lượt merge | Dung lượng đĩa, checkpoint và dọn file tạm |

Các độ phức tạp là mô tả ý tưởng thuật toán, **không bảo đảm latency thực tế**. Với Java, `Collectors.groupingBy` và `sorted` có thể tạo trạng thái trung gian đáng kể; với streaming phân tán, chi phí thêm của network shuffle, serialization, state backend, checkpoint và garbage collection thường quyết định mức tài nguyên.

### Vì sao giới hạn cả CPU, I/O và số tác vụ?

Một operator có `maxGroups` nhưng mỗi event gọi API tra cứu mất 200 ms có thể tích queue nhanh nếu không giới hạn số request đồng thời. Tăng concurrency không ngừng có thể làm cạn connection pool, file descriptor hoặc quota đối tác. Đặt giới hạn số lời gọi đang xử lý, timeout, retry có backoff/jitter và circuit breaker khi phù hợp; luôn đo **tốc độ vào, tốc độ ra và thời gian chờ**.

## 13. Batch, streaming và phân tán cần cơ chế giới hạn khác nhau

### 13.1. Batch có tập hữu hạn

Với batch, có thể xác định sơ bộ số dòng, kích thước file, số nhóm ước lượng và giới hạn bộ nhớ trước khi chọn thuật toán. Nếu dữ liệu quá lớn:

- Dùng reader streaming theo chunk; không `readAllBytes` rồi mới `stream()` cho file không vừa RAM.
- Hash partition/external sort để giảm số nhóm phải giữ đồng thời.
- Ghi partial results có khóa và checkpoint/resume nếu job lớn; merge đúng theo associative operation và dữ liệu đã chuẩn hóa.
- Dùng temporary output và bước publish sau khi kiểm đếm, tránh xuất báo cáo chưa đủ khi job fail giữa chừng.
- Tách các file/bản ghi lỗi có metadata; không để một ngoại lệ khiến toàn bộ kết quả tạm bị trình bày như đã hoàn tất.

**Chunk size không được thay đổi kết quả nghiệp vụ**: dữ liệu nguồn và cùng hợp đồng, cùng cách khử trùng và merge phải cho kết quả tương đương bất kể kích thước từng lô. Nếu chọn Top-K hoặc approximate, ghi rõ phạm vi và sai số.

### 13.2. Streaming chạy liên tục

Streaming thường không có tổng độ dài cuối; việc “đợi tất cả sự kiện” là không thực tế. Các giới hạn nên áp lên:

- Queue/buffer giữa stage, kể cả record in-flight.
- State của `(key,window)` và pending join theo watermark/allowed lateness.
- Tốc độ tạo key mới và thời gian giữ state.
- Số lần retry/độ tuổi bản ghi lỗi, không retry vô hạn không kiểm soát.
- Throughput sink và cơ chế backpressure upstream.
- Lượng checkpoint, thời gian restore và state backend bytes.

Một cửa sổ đã **phát kết quả** không nhất thiết có thể xóa state ngay; các event đến muộn có thể cần cập nhật hoặc retraction. Nếu cho phép late updates, output cần `UPSERT` theo khóa kết quả (ví dụ `(tenantId,key,windowStart,windowEnd)`) hoặc giao thức thay thế rõ ràng; append một tổng mới có thể làm consumer cộng nhầm các kết quả tạm.

### 13.3. Xử lý phân tán

State có thể được chia theo key, nhưng hạn mức mỗi worker và hạn mức toàn job phải nhất quán:

```text
Source -> partition by key
          |         |         |
        Worker A  Worker B  Worker C
          |         |         |
        state A   state B   state C
          |         |         |
        sink with explicit output key/version
```

Lưu ý:

- **Ownership:** cùng `GroupKey` hoặc join key cần gặp cùng owner state hay một kho cập nhật nguyên tử phù hợp.
- **Rescale:** chuyển/restore state đúng key; nếu mất state dedup, replay có thể thành sự kiện mới.
- **Hot key/skew:** một key rất lớn có thể chạm quota per-key trước khi tổng job đầy.
- **Snapshot version:** bảng tham chiếu broadcast phải cùng phiên bản; thay đổi giữa các worker có thể làm join khác số match.
- **Quota tổng:** hạn mức 10.000 pending/worker với 20 worker cho phép tối đa 200.000 pending; ngân sách và sink phải chịu được.
- **Exactly-once:** state quota, checkpoint và idempotent sink là các cơ chế khác nhau; giới hạn queue không tự đảm bảo xử lý đúng một lần.

`parallelStream()` chạy trong một JVM không tự cung cấp phân phối dữ liệu giữa máy, watermark, checkpoint hoặc backpressure của một distributed streaming engine.

## 14. Quan sát và đối soát khi hệ thống chạm quota

Nên theo dõi chỉ số **tại mỗi stage** và theo loại khóa/phạm vi, không dùng từng event ID làm nhãn metric có cardinality vô hạn.

| Metric | Định nghĩa và hành động |
|---|---|
| `active_group_keys` | Số khóa nhóm đang giữ, so với `maxGroups` |
| `group_key_create_rate` | Tốc độ sinh khóa mới; dự báo áp lực state |
| `state_bytes_estimate` / `checkpoint_bytes` | Dung lượng state và chi phí lưu/restore |
| `queue_depth` / `queue_bytes` | Hàng đợi đang chiếm bao nhiêu phần tử/bytes |
| `queue_oldest_age` | Lượt chờ lâu nhất, đo độ trễ tích lũy |
| `inflight_count` / `inflight_bytes` | Bản ghi đã lấy khỏi queue nhưng chưa xử lý/ack xong |
| `pending_join_total` | Tổng bản ghi chờ ghép |
| `pending_join_per_key_max` | Phát hiện hot key chiếm nhiều state |
| `join_pending_expired` | Số bản ghi hết hạn chờ theo chính sách |
| `join_matched` / `join_unmatched` | Đối soát kết quả ghép và ngoại lệ |
| `max_matches_per_event` | Phát hiện fan-out đột biến |
| `backpressure_duration` | Tổng thời gian bị chặn do downstream |
| `capacity_rejections{reason}` | Số lần từ chối quota, có được retry hay không |
| `retry_age` / `retry_count` | Backlog bị quay vòng quá lâu |
| `input_count` / `accepted_count` / `rejected_count` | Cân bằng dữ liệu ở cùng một ranh giới |
| `sink_commit_lag` / `checkpoint_duration` | Hiệu năng sink và khả năng phục hồi |

**Không đồng nhất “nhận vào RAM” với “đã xử lý”.** Một bộ đếm `accepted_to_queue` phải khác `processed_successfully`, còn `rejected_due_to_capacity` chỉ nói chưa nhận vào stage. Nếu nguồn còn lưu và sẽ retry, bản ghi không nhất thiết đã mất; nhưng hệ thống phải biết ai sở hữu và bao giờ retry.

### Bất biến có thể kiểm tra

Đối với một batch đã đóng và mỗi bản ghi qua bước phân loại chính xác một lần:

\[
\text{inputRows} =
\text{processedRows}+\text{pendingRows}+
\text{rejectedRows}
\]

**chỉ khi** các nhóm đếm này được định nghĩa **rời nhau, cùng cutoff** và pending không bị tính hai lần khi chuyển trạng thái. Trong streaming có replay, phải tách **delivery attempts** và **unique business events**; không áp công thức của một lượt batch lên các counter toàn thời gian của nhiều lần xử lý rồi báo mất dữ liệu.

Đối với một join một-một có tham chiếu bất biến, mỗi purchase có thể nằm đúng một trong các trạng thái: **đã match**, **đang pending**, **đã hết hạn được xử lý qua side output**, hoặc **bị từ chối trước admission**. Nếu một purchase cùng lúc xuất hiện ở hai trạng thái do race/replay, cần kiểm tra checkpoint/ack và idempotency. Với join N:M, số **output rows** có thể lớn hơn số purchase, nên không dùng phương trình một-một để kiểm số cặp khớp.

## 15. Kiểm thử giới hạn và các tình huống xấu nhất

Một test chỉ chạy dữ liệu nhỏ dưới quota sẽ không phát hiện các lỗi mất dữ liệu khi tải cao.

| Kịch bản | Cách tạo | Kết quả cần chứng minh |
|---|---|---|
| Đạt đúng `maxGroups` | Tạo đúng K khóa mới | K khóa tồn tại, dữ liệu được cộng đúng |
| Vượt quota nhóm | Tạo khóa K+1 | Không mất nhóm cũ; sự kiện mới được retry/spill/fail có báo cáo |
| Ghi vào nhóm cũ khi đầy | Tiếp tục gửi cùng khóa | Vẫn cập nhật nếu không vi phạm quota/overflow khác |
| Một khóa cực dài | Payload/key lớn | Byte quota và validation chặn OOM dù count còn thấp |
| Queue đầy | Producer nhanh hơn sink | Timeout/backpressure đúng; không ack dữ liệu chưa bền |
| Consumer crash | Lấy phần tử rồi chết trước sink commit | Replay/idempotency đảm bảo không mất/nhân dữ liệu |
| Pending tổng đầy | Nhiều SKU thiếu reference | Admission rõ, hạn mức tổng không vượt |
| Pending per-key đầy | Một SKU nhận nhiều order | Không chiếm hết quota của các SKU khác |
| Catalog đến trễ | Order chờ rồi reference đến | Match đúng, pending giảm và không phát trùng |
| Catalog không bao giờ đến | Không có reference trong retention | Hết hạn/side output theo hợp đồng, không kẹt vô hạn |
| Reference conflict | Hai bản khác nhau cùng key trong snapshot | Báo lỗi, không tùy tiện lấy bản đến cuối |
| Join 1:N hoặc N:M | Một key khớp nhiều dòng | Có fan-out đúng theo grain hoặc bị chặn bằng hợp đồng |
| Late event sát watermark | Event gần ranh giới cửa sổ | Match/expire đúng điều kiện engine đã khai báo |
| Rescale | Chuyển owner state sang worker khác | Không mất pending/groups/dedup marker |
| Skew | Một tenant chiếm 90% load | Quota per-key, latency và fairness được đo |
| Quota bytes | Một message rất lớn giữa nhiều message nhỏ | Không thể vượt ngân sách do chỉ kiểm số phần tử |
| Overflow tổng | Tổng cent vượt `long` | Phát hiện lỗi trước cập nhật nửa chừng |
| Nhiều lần retry | Cùng event được gửi lại sau lỗi quota | Kết quả cuối không cộng/ghép hai lần |

### Kiểm tra Java ở ranh giới quota nhóm

```java
BoundedGroupTotals agg = new BoundedGroupTotals(2);
agg.add(new Sale("e1", "T1", "C1", 100L));
agg.add(new Sale("e2", "T1", "C2", 200L));
agg.add(new Sale("e3", "T1", "C1", 300L));

if (agg.groupCount() != 2
        || agg.snapshot().get(new GroupKey("T1", "C1")) != 400L) {
    throw new AssertionError("Existing group update failed");
}

boolean refused = false;
try {
    agg.add(new Sale("e4", "T1", "C3", 500L));
} catch (IllegalStateException expected) {
    refused = true;
}
if (!refused || agg.groupCount() != 2
        || agg.snapshot().containsKey(new GroupKey("T1", "C3"))) {
    throw new AssertionError("New group bypassed quota");
}
```

### Kiểm tra Java ở ranh giới pending join

```java
BoundedCatalogJoin join = new BoundedCatalogJoin(3, 2);
join.accept(new Purchase("P1", "SKU-X", 1000));
join.accept(new Purchase("P2", "SKU-X", 2000));

boolean refusedHotSku = false;
try {
    join.accept(new Purchase("P3", "SKU-X", 3000));
} catch (IllegalStateException expected) {
    refusedHotSku = true;
}
if (!refusedHotSku || join.pendingCount() != 2) {
    throw new AssertionError("Per-SKU quota failed");
}

List<EnrichedPurchase> released =
    join.onCatalog(new Catalog("SKU-X", "BOOK"));
if (released.size() != 2 || join.pendingCount() != 0) {
    throw new AssertionError("Pending join drain failed");
}
```

**Các test trên chỉ kiểm ranh giới logic cục bộ.** Production phải bổ sung kiểm thử đồng thời nhiều producer, crash giữa pending và output, checkpoint/restore, quota bytes, TTL, watermark, hot key, chậm sink kéo dài và backfill lịch sử. Cần so với kết quả của một batch tham chiếu trên **cùng tập sự kiện, cùng schema và cùng chính sách thời gian**, không chỉ so số dòng cuối.

## 16. Checklist trước khi triển khai giới hạn tài nguyên

1. **Grain của state là gì?** Một nhóm, một `(key,window)`, một sự kiện chờ join hay một phần tử queue?
2. **Giới hạn theo count, bytes, age và concurrency** đã có ở cấp per-key, worker và toàn job chưa?
3. **Phần tử lớn nhất và hot key** được kiểm tra riêng chưa, hay chỉ dựa vào số phần tử trung bình?
4. Khi chạm quota, hệ **chờ, retry, spill, chuyển side output hay fail**? Có nhánh nào âm thầm drop dữ liệu không?
5. **Ack/offset** được xác nhận khi nào? Việc nhận vào queue RAM có bị nhầm thành đã xử lý bền vững không?
6. Group đang hoạt động có thể bị **evict** mà không làm mất tổng, hay chỉ được xóa sau khi chốt cửa sổ?
7. Join cần giữ mỗi phía **đến mốc nào** theo event-time, watermark, allowed lateness và loại join?
8. Phép join có **fan-out N:M** không? Có quota output/in-flight và quy tắc cardinality rõ ràng không?
9. Khi state được **checkpoint/restore/rescale**, ownership, deadline và những bản chưa ack có được bảo toàn không?
10. Những phép tính nào có thể **overflow** hoặc tạo state chưa nhất quán? Có tính trước và ghi nguyên tử khi cần không?
11. Các metric `queueDepth`, `pendingAge`, `activeGroups`, `capacityRejections`, `lateEvents` và `sinkLag` có cùng phạm vi đo không?
12. Có thử **tải cực hạn, key skew, payload lớn, nguồn đến trễ, crash và retry** với một kết quả tham chiếu chính xác không?
13. Nếu dùng **approximation/Top-K/sampling**, người tiêu dùng có biết rõ số liệu không còn là thống kê đầy đủ/chính xác không?

**Kết luận:** giới hạn số nhóm, bộ đệm và dữ liệu chờ ghép là bài toán đồng thời về **thuật toán, tài nguyên và ngữ nghĩa dữ liệu**. Count quota bảo vệ số entry; byte quota bảo vệ kích thước; age/window/TTL bảo vệ thời gian lưu; backpressure và concurrency quota bảo vệ tốc độ. Nhưng mọi giới hạn phải đi cùng một hợp đồng khi đầy: giữ dữ liệu chờ đúng cách, retry/spill/side output có kiểm chứng hoặc fail an toàn. Chỉ khi quản lý được cardinality, fan-out, checkpoint và ranh giới ack, pipeline DATA_PROCESSING mới có thể hoạt động ổn định ở quy mô lớn **mà không đánh đổi tính đúng đắn của kết quả**.
