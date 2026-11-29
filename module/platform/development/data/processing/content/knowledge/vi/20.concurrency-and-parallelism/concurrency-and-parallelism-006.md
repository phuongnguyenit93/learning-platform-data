# Dùng kết quả cục bộ rồi hợp nhất thay vì tranh chấp liên tục

## 1. Vấn đề: nhiều worker cùng cập nhật một kết quả

Trong module **DATA_PROCESSING**, pipeline đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu, kết hợp Java Collections và Stream API. Khi tăng số thread hoặc chuyển từ batch tuần tự sang song song/phân tán, một câu hỏi quan trọng xuất hiện:

> Mỗi worker nên trực tiếp cập nhật **một bảng trạng thái dùng chung**, hay tự tính **kết quả cục bộ** rồi hợp nhất ở một ranh giới xác định?

Giả sử cần tổng hợp số đơn và doanh thu theo vùng từ một snapshot chứa một triệu đơn đã hợp lệ. Có 8 worker đọc các phần dữ liệu độc lập. Nếu mọi worker đều thực hiện:

~~~java
// Phản ví dụ: HashMap chia sẻ giữa nhiều thread.
Totals old = shared.get(groupKey);
shared.put(groupKey, old.plus(new Totals(amount, 1)));
~~~

thì **hai worker có thể đọc cùng giá trị cũ rồi ghi đè nhau**. `HashMap` không thread-safe; thậm chí việc sử dụng đồng thời còn tạo rủi ro ngoài vấn đề mất cập nhật. Chuyển sang `ConcurrentHashMap` và dùng `merge` có thể làm phép cập nhật **nguyên tử theo khóa**, nhưng nếu tất cả đơn đều thuộc vài vùng nóng, các worker vẫn liên tục tranh chấp cùng các khóa.

Một cách khác:

1. Mỗi worker đọc **một tập đầu vào riêng, không chồng lặp**.
2. Worker dùng `HashMap<GroupKey, Totals>` **riêng** để cộng theo khóa; không worker nào khác được sửa map đó.
3. Worker trả về một **partial aggregate** (kết quả cục bộ).
4. Một giai đoạn **merge** kết hợp các partial theo cùng khóa.
5. Chỉ khi mọi phần bắt buộc đã hoàn thành và được đối soát, pipeline mới công bố kết quả.

Đây là mẫu thiết kế **local aggregation → merge**, còn gặp dưới tên *map-side combine*, *partial aggregation*, *partition-local reduction* hoặc *thread-confined accumulation*, tùy nền tảng.

**Ý tưởng cốt lõi:** thay vì đồng bộ hóa sau mỗi bản ghi, ta chuyển chi phí phối hợp tới **ranh giới hợp nhất**. Mẫu này thường giảm contention, nhưng không tự bảo đảm nhanh hơn trong mọi workload và **không** tự đem lại exactly-once, thứ tự xác định hay kết quả đúng nếu phép merge hoặc cách chia dữ liệu sai.

## 2. Phân biệt đồng thời, song song và tranh chấp

| Khái niệm | Ý nghĩa | Trong pipeline xử lý dữ liệu |
| --- | --- | --- |
| **Đồng thời (concurrency)** | Nhiều tác vụ có thể tiến triển trong cùng khoảng thời gian, không nhất thiết chạy thực sự cùng một lúc | Reader, transformer, writer được xen kẽ |
| **Song song (parallelism)** | Nhiều phép tính diễn ra đồng thời thực sự trên nhiều lõi/máy | Nhiều worker cùng xử lý các partition |
| **Shared mutable state** | Trạng thái có thể bị nhiều tác vụ sửa | `Map<GroupKey, Totals>` dùng chung |
| **Contention** | Các tác vụ phải chờ hoặc cạnh tranh tài nguyên chung | Cùng khóa trong `ConcurrentHashMap.compute`, lock, memory bandwidth |
| **Thread confinement** | Một đối tượng mutable chỉ thuộc quyền thao tác của một thread/tác vụ | `HashMap` cục bộ của một worker |
| **Merge/combiner** | Gộp các partial theo phép kết hợp được định nghĩa | Cộng `(sum,count)` theo vùng |

**Một chương trình đa luồng không tự nhanh hơn**. Thời gian còn phụ thuộc CPU, tốc độ đọc, số lượng dữ liệu, số nhóm, phân bố khóa, chi phí đồng bộ, bộ nhớ, GC, mạng và sink. Với dữ liệu chỉ vài nghìn dòng, chi phí tạo task và merge có thể **lớn hơn thời gian xử lý tuần tự**.

### 2.1. Sơ đồ hai kiến trúc

~~~mermaid
flowchart TB
    subgraph S["Cập nhật chung ở mỗi bản ghi"]
        A1["Worker 1"] --> M["Shared map: key -> state"]
        A2["Worker 2"] --> M
        A3["Worker 3"] --> M
        M --> SO["Output"]
    end
    subgraph L["Tích lũy cục bộ rồi hợp nhất"]
        B1["Worker 1"] --> P1["Partial map 1"]
        B2["Worker 2"] --> P2["Partial map 2"]
        B3["Worker 3"] --> P3["Partial map 3"]
        P1 --> C["Merge theo khóa"]
        P2 --> C
        P3 --> C
        C --> LO["Output đã đối soát"]
    end
~~~

Ở nhánh đầu, **mỗi dòng** có thể gây truy cập vào trạng thái chung. Ở nhánh sau, mỗi dòng thường chỉ đụng vào map riêng; số lần phối hợp ở giai đoạn merge phụ thuộc **số khóa cục bộ được tạo ra**, không nhất thiết bằng số dòng.

## 3. Chọn đúng bài toán trước khi tối ưu

Bài học dùng ví dụ **báo cáo trạng thái đơn hàng hiện hành**. Đầu vào đã được:

- Kiểm tra schema và chuẩn hóa `tenantId`, `region`, số tiền.
- Chọn **một bản hiện hành có thẩm quyền** cho mỗi `(tenantId,orderId)`.
- Lọc theo điều kiện nghiệp vụ đã chốt; ví dụ chỉ đơn đủ điều kiện, không hủy.
- Đối soát rằng không có bản sao của cùng thực thể bị tính hai lần.
- Chốt thành **snapshot bất biến**, có một tập record hữu hạn.

Từ đây, phép toán được định nghĩa là:

\[
GroupKey=(tenantId,region)
\]

\[
Aggregate(GroupKey)=
\left(\sum amountCents,\ \#orders\right)
\]

Mỗi `Order` hợp lệ đóng góp **một lần**. Đơn có `amountCents = 0` vẫn tăng `count`. Hai tenant có cùng `orderId` là hai thực thể khác nhau; không được lẫn tenant khi dedup hoặc group.

**Lý do cần chốt grain:** nếu đầu vào là **change log** chứa các revision của cùng đơn, phép cộng partial trên mọi dòng là sai: một đơn đã sửa hai lần sẽ bị tính thành nhiều đơn. Khi đó phải **dựng current state hoặc phát delta có idempotency trước**, rồi mới phân tán tổng hợp tương ứng.

### 3.1. Không đồng nhất phép tính toán học với quy tắc nghiệp vụ

Một phép cộng số học có thể hoàn toàn chính xác, nhưng báo cáo sai nếu:

- Worker A và B nhận **hai bản sao cùng orderId**;
- Join một đơn với nhiều dòng dimension tạo fan-out ngoài dự kiến;
- Một worker lọc đơn hủy, worker khác không;
- Khóa nhóm chỉ chứa `region` và bỏ `tenantId`;
- Cộng VND với USD hoặc cents với đơn vị tiền nguyên;
- Retry cùng partition làm partial cũ được merge thêm một lần;
- Một worker dùng phiên bản rule mới nhưng worker khác dùng rule cũ.

Vì vậy, **song song hóa chỉ được phép sau khi định nghĩa đầu vào, khóa, đơn vị và phép merge đủ rõ**. Tăng số worker không giải quyết lỗi hợp đồng dữ liệu.

## 4. Phép merge phải có tính chất phù hợp

### 4.1. Trạng thái trung gian đúng: sum và count

Với mỗi nhóm, lưu:

\[
S_k=(sum_k,count_k)
\]

Giữa hai partial:

\[
S_a\oplus S_b=
(sum_a+sum_b,\ count_a+count_b)
\]

Trạng thái rỗng:

\[
e=(0,0),\quad e\oplus S=S\oplus e=S
\]

Với **phép cộng nguyên không tràn** hoặc số học chính xác, phép merge có **tính kết hợp**:

\[
(S_a\oplus S_b)\oplus S_c
=S_a\oplus(S_b\oplus S_c)
\]

Và có **tính giao hoán**:

\[
S_a\oplus S_b=S_b\oplus S_a
\]

Hai tính chất này cho phép đổi **cây gộp** hoặc thứ tự các partial mà không đổi **giá trị nghiệp vụ**. Identity giúp worker không có bản ghi nào vẫn có trạng thái rỗng hợp lệ.

**Giới hạn:** `Math.addExact` kiểm tra tràn và sẽ ném lỗi thay vì trả kết quả sai; nếu tổng vượt miền `long` thì kết quả không còn được biểu diễn bằng kiểu đó. Cần chuyển sang `BigInteger`/`BigDecimal` hoặc chốt giới hạn đầu vào, không tự bỏ kiểm tra overflow để chương trình “chạy nhanh”.

### 4.2. Vì sao không nên chỉ merge các trung bình?

Worker A tính `sum=100,count=1,average=100`. Worker B tính `sum=100,count=9,average≈11.11`.

Nếu lấy trung bình của hai trung bình:

\[
\frac{100+11.11}{2}\approx55.56
\]

thì **sai** so với trung bình của 10 bản ghi:

\[
\frac{100+100}{1+9}=20
\]

**Kết quả trung gian phải mang đủ thông tin để merge đúng**: lưu `(sum,count)`, sau merge mới chia và làm tròn theo hợp đồng. Nếu chỉ giữ `average`, trọng số từng worker đã bị mất.

### 4.3. Không phải mọi phép toán đều gộp tùy ý

| Phép toán | State cục bộ | Có thể hợp nhất như thế nào? | Điều phải giữ |
| --- | --- | --- | --- |
| `sum` | Tổng | Cộng các tổng | Đơn vị, overflow, tính đúng bản ghi |
| `count` | Số lượng | Cộng các count | Cùng định nghĩa bản ghi hợp lệ |
| `average` | `(sum,count)` | Cộng từng thành phần rồi chia | Không trung bình trực tiếp average |
| `min/max` | Cực trị | Min/max các cực trị cục bộ | Tie-breaker nếu cần bản ghi nguồn |
| `top-K` | K ứng viên tốt nhất theo comparator tổng | Gộp ứng viên cục bộ rồi lấy K | Comparator và khóa phá hòa xác định |
| `distinct` | Tập ID hoặc sketch | Union/cấu trúc merge tương thích | Không cộng `distinctCount` khi có giao ID |
| `median` | Tập giá trị/structure hỗ trợ merge | Phụ thuộc thuật toán và yêu cầu chính xác | Không “trung bình các median” |
| `first/last` | Giá trị + thứ tự nguồn | Chọn theo vị trí có thẩm quyền | Không theo worker nào hoàn thành trước |
| Xử lý phụ thuộc thứ tự | State chuyển tiếp, có thể không giao hoán | Merge chỉ khi có hợp đồng rõ | Thứ tự toàn cục hoặc theo khóa |

Ví dụ, worker A thấy các ID `{DH01,DH02}`, worker B thấy `{DH02,DH03}`. Cộng hai `distinctCount=2` cho kết quả 4, trong khi union có **3 ID**. Nếu đã bảo đảm partition theo đúng ID và **không có ID trùng giữa partition**, cộng số distinct cục bộ có thể đúng; chính **điều kiện không giao nhau** tạo ra tính đúng.

### 4.4. Dấu phẩy động làm thay đổi khả năng tái lập

Số `double` là xấp xỉ nhị phân và phép cộng không kết hợp chính xác khi làm tròn ở từng bước:

~~~java
double left = (1e16 + (-1e16)) + 1.0;
double right = 1e16 + ((-1e16) + 1.0);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
~~~

Một cây merge có thể trả giá trị khác cây merge khác, dù cùng tập đầu vào. Với KPI tiền phải khớp từng đơn vị, dùng **số nguyên đơn vị nhỏ nhất**, `BigInteger` hoặc `BigDecimal` theo hợp đồng. Với dữ liệu khoa học chấp nhận sai số, có thể dùng `double` kèm chiến lược tổng ổn định số học và **dung sai kiểm chứng**, thay vì bắt mọi thứ luôn bằng nhau theo bit.

## 5. Từ một map dùng chung đến nhiều map riêng

### 5.1. Cách đơn giản nhưng sai: read–modify–write trên HashMap chia sẻ

~~~java
// Chỉ để thấy vấn đề: KHÔNG chạy đoạn này đa luồng.
Totals before = shared.get(key);
Totals after = before.plus(incoming);
shared.put(key, after);
~~~

Giữa `get` và `put`, thread khác có thể thay cùng khóa. Một lần cập nhật bị ghi đè. `HashMap` không hỗ trợ truy cập cấu trúc đồng thời khi có thread sửa; kết quả có thể sai ngay cả khi các lần tăng tưởng như độc lập.

### 5.2. Sửa tính đúng bằng ConcurrentHashMap nhưng chưa hết contention

~~~java
ConcurrentHashMap<GroupKey, Totals> shared =
        new ConcurrentHashMap<>();

shared.merge(
        key,
        new Totals(amountCents, 1),
        Totals::plus);
~~~

`merge` của `ConcurrentHashMap` cung cấp cập nhật nguyên tử **theo khóa** cho phép kết hợp. Đây là một cách hợp lệ khi nhiều worker cần đọc kết quả gần như tức thời hoặc số nhóm phân tán tương đối đều.

Nhưng nếu 90% event thuộc cùng `(tenantId,region)`, các cập nhật cùng khóa phải được điều phối; throughput có thể không tăng khi thêm thread. Cũng cần nhớ:

- `ConcurrentHashMap` **không** cung cấp transaction tự động trên nhiều khóa.
- Một snapshot duyệt map trong lúc đang cập nhật **không** mặc nhiên là ảnh nhất quán toàn cục.
- `compute`/`merge` không nên gọi I/O chậm, blocking RPC hoặc logic tự gọi cập nhật lồng nhau vào map khiến giữ vùng khóa quá lâu.
- Thay `HashMap` bằng `ConcurrentHashMap` không tự làm sink idempotent hoặc checkpoint an toàn.

### 5.3. Local map rồi merge

~~~java
// Chạy bên trong một worker; map không bị thread khác sửa.
Map<GroupKey, Totals> local = new HashMap<>();
for (Order order : myPartition) {
    GroupKey group = new GroupKey(
            order.tenantId(), order.region());
    local.merge(
            group,
            new Totals(order.amountCents(), 1),
            Totals::plus);
}

// Sau khi worker hoàn thành, gửi partial cho giai đoạn merge.
// Không tiếp tục sửa local sau khi đã bàn giao mà không có quy tắc.
return local;
~~~

Worker khác có map riêng. Trong giai đoạn merge, nhận `localA` và `localB`:

~~~java
Map<GroupKey, Totals> combined = new HashMap<>();

for (var partial : List.of(localA, localB)) {
    for (var entry : partial.entrySet()) {
        combined.merge(
                entry.getKey(), entry.getValue(), Totals::plus);
    }
}
~~~

Nếu các worker xử lý **các partition không giao nhau** từ một snapshot, cách này cho cùng kết quả như tổng hợp tuần tự khi phép merge đúng. Chi phí đồng bộ không còn phát sinh trên **mỗi đơn** tại shared map. Tuy nhiên, merge vẫn có chi phí CPU/bộ nhớ riêng, và nếu tạo quá nhiều partial map lớn thì chưa chắc nhanh hơn.

## 6. Ví dụ đầy đủ: Java 17 với ExecutorService, HashMap cục bộ và merge

Bài toán: một **snapshot đơn hiện hành** có 8 record, đã chuẩn hóa với số tiền tính bằng **cents**. Mỗi cặp `(tenantId,orderId)` là duy nhất. Cần tính `(sumCents,count)` theo `(tenantId,region)` và đối chiếu kết quả tuần tự với kết quả từ 3 worker.

| tenant | orderId | region | amountCents |
| --- | --- | --- | ---: |
| A | DH01 | HCM | 10000 |
| A | DH02 | HCM | 20000 |
| A | DH03 | HN | 7000 |
| B | DH01 | HCM | 15000 |
| A | DH04 | HCM | 0 |
| B | DH02 | HCM | 5000 |
| B | DH03 | HN | 12000 |
| A | DH05 | DN | 3000 |

**Kết quả kỳ vọng:**

| GroupKey | Sum | Count |
| --- | ---: | ---: |
| (A,DN) | 3000 | 1 |
| (A,HCM) | 30000 | 3 |
| (A,HN) | 7000 | 1 |
| (B,HCM) | 20000 | 2 |
| (B,HN) | 12000 | 1 |
| **Tất cả** | **72000** | **8** |

### 6.1. Code chạy độc lập trên Java 17

~~~java
import java.util.*;
import java.util.concurrent.*;

public final class LocalThenMergeExample {
    private LocalThenMergeExample() {}

    public record Order(
            String tenantId,
            String orderId,
            String region,
            long amountCents) {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    private static final Totals ZERO = new Totals(0, 0);

    private static final Comparator<GroupKey> GROUP_ORDER =
            Comparator.comparing(GroupKey::tenantId)
                    .thenComparing(GroupKey::region);

    // Preflight trên snapshot: ví dụ chọn từ chối trùng khóa
    // thay vì đoán revision nào thắng.
    private static List<Order> validateSnapshot(
            List<Order> input) {

        Objects.requireNonNull(input, "input");
        List<Order> snapshot = List.copyOf(input);
        Set<OrderKey> seen = new HashSet<>();

        for (Order order : snapshot) {
            Objects.requireNonNull(order, "order");
            if (order.tenantId() == null
                    || order.tenantId().isBlank()
                    || order.orderId() == null
                    || order.orderId().isBlank()
                    || order.region() == null
                    || order.region().isBlank()
                    || order.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Invalid order: " + order);
            }

            OrderKey key = new OrderKey(
                    order.tenantId(), order.orderId());
            if (!seen.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate entity in snapshot: " + key);
            }
        }
        return snapshot;
    }

    // Chỉ worker sở hữu partition được sửa map này.
    private static Map<GroupKey, Totals> aggregateChunk(
            List<Order> snapshot,
            int fromInclusive,
            int toExclusive) {

        Map<GroupKey, Totals> local = new HashMap<>();
        for (int i = fromInclusive; i < toExclusive; i++) {
            Order order = snapshot.get(i);
            GroupKey key = new GroupKey(
                    order.tenantId(), order.region());

            local.merge(
                    key,
                    new Totals(order.amountCents(), 1),
                    Totals::plus);
        }
        return local;
    }

    private static SortedMap<GroupKey, Totals> freezeSorted(
            Map<GroupKey, Totals> source) {

        SortedMap<GroupKey, Totals> ordered =
                new TreeMap<>(GROUP_ORDER);
        ordered.putAll(source);
        return Collections.unmodifiableSortedMap(ordered);
    }

    // Đường tham chiếu tuần tự để đối soát kết quả.
    public static SortedMap<GroupKey, Totals> sequential(
            List<Order> input) {

        List<Order> snapshot = validateSnapshot(input);
        return freezeSorted(
                aggregateChunk(snapshot, 0, snapshot.size()));
    }

    public static SortedMap<GroupKey, Totals> localThenMerge(
            List<Order> input,
            int requestedWorkers)
            throws InterruptedException, ExecutionException {

        if (requestedWorkers <= 0) {
            throw new IllegalArgumentException(
                    "requestedWorkers must be positive");
        }

        List<Order> snapshot = validateSnapshot(input);
        if (snapshot.isEmpty()) {
            return freezeSorted(Map.of());
        }

        int workers = Math.min(
                requestedWorkers, snapshot.size());

        // Dùng long ở phép tính ceil để tránh int overflow.
        int chunkSize = (int) (
                ((long) snapshot.size() + workers - 1) / workers);

        ExecutorService pool =
                Executors.newFixedThreadPool(workers);

        try {
            List<Callable<Map<GroupKey, Totals>>> tasks =
                    new ArrayList<>();

            // Chia tập chỉ số thành các khoảng không chồng nhau.
            // Mỗi task chỉ đọc snapshot và sửa map của chính nó.
            for (int from = 0; from < snapshot.size();) {
                int to = (int) Math.min(
                        (long) snapshot.size(),
                        (long) from + chunkSize);

                final int low = from;
                final int high = to;
                tasks.add(() ->
                        aggregateChunk(snapshot, low, high));
                from = to;
            }

            // invokeAll đợi các task hoàn thành; lỗi bên trong
            // từng task được quan sát bằng Future.get().
            List<Future<Map<GroupKey, Totals>>> futures =
                    pool.invokeAll(tasks);

            Map<GroupKey, Totals> merged = new HashMap<>();

            // Merge tại một nơi: không worker nào sửa merged.
            for (Future<Map<GroupKey, Totals>> future : futures) {
                Map<GroupKey, Totals> partial = future.get();
                for (var entry : partial.entrySet()) {
                    merged.merge(
                            entry.getKey(),
                            entry.getValue(),
                            Totals::plus);
                }
            }

            return freezeSorted(merged);
        } finally {
            // Không để lại thread pool khi exception/interrupt.
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> snapshot = List.of(
                new Order("A", "DH01", "HCM", 10000),
                new Order("A", "DH02", "HCM", 20000),
                new Order("A", "DH03", "HN", 7000),
                new Order("B", "DH01", "HCM", 15000),
                new Order("A", "DH04", "HCM", 0),
                new Order("B", "DH02", "HCM", 5000),
                new Order("B", "DH03", "HN", 12000),
                new Order("A", "DH05", "DN", 3000));

        SortedMap<GroupKey, Totals> expected =
                sequential(snapshot);
        SortedMap<GroupKey, Totals> actual =
                localThenMerge(snapshot, 3);

        System.out.println("Equal=" + expected.equals(actual));

        actual.forEach((key, totals) -> System.out.printf(
                "%s/%s => sumCents=%d, count=%d%n",
                key.tenantId(), key.region(),
                totals.sumCents(), totals.count()));

        Totals all = actual.values().stream()
                .reduce(ZERO, Totals::plus);
        System.out.println("ALL => sumCents=" + all.sumCents()
                + ", count=" + all.count());
    }
}
~~~

Kết quả dự kiến:

~~~text
Equal=true
A/DN => sumCents=3000, count=1
A/HCM => sumCents=30000, count=3
A/HN => sumCents=7000, count=1
B/HCM => sumCents=20000, count=2
B/HN => sumCents=12000, count=1
ALL => sumCents=72000, count=8
~~~

### 6.2. Vì sao cách này tránh tranh chấp liên tục?

- `snapshot` là danh sách bất biến ở cấp cấu trúc trong ví dụ; từng `Order` là record chỉ chứa chuỗi và số nguyên đã validate. Worker **đọc**, không sửa snapshot.
- Các task xử lý những khoảng chỉ số **không giao nhau**: không dòng nào được đưa vào hai task.
- Mỗi `aggregateChunk` tạo và sở hữu **một HashMap mới**; không thread nào khác cập nhật nó.
- `Future.get()` đợi worker hoàn tất và lấy kết quả sau khi task đã xong; không đọc một partial đang bị sửa.
- Luồng gọi `localThenMerge` **tự merge** các partial. Không cần lock ở mỗi bản ghi cho map tổng.
- `Totals` là record bất biến; `plus` tạo giá trị mới, có `Math.addExact` để báo tràn.
- `TreeMap` dùng comparator xác định để hiển thị theo khóa; nó **không** là cơ chế gộp nghiệp vụ, chỉ giúp thứ tự xuất ổn định.

### 6.3. Những giới hạn của code

Ví dụ thực thi trên **một snapshot hữu hạn trong một JVM**. Nó không mô phỏng Kafka, database, durable checkpoint, sink hoặc idempotent publication. `ExecutorService` hỗ trợ đồng thời trong tiến trình, không tự chuyển trạng thái giữa nhiều máy.

`invokeAll` chờ các task hoàn thành; nếu worker treo vô hạn, chương trình cũng có thể tiếp tục đợi. Hệ thống thật cần **timeout, cancellation, điều kiện dừng và chính sách retry**. Nếu một task bị lỗi, `Future.get()` ném `ExecutionException` và không được công bố bản merge dở. `shutdownNow()` gửi yêu cầu ngắt, không cam kết mọi công việc sẽ dừng tức thì nếu không kiểm tra ngắt.

Bộ kiểm tra uniqueness dùng `HashSet<OrderKey>` trước khi chia snapshot; nó là lựa chọn đơn giản cho ví dụ, có thêm chi phí bộ nhớ. Ở dữ liệu cực lớn, có thể dùng partition theo khóa rồi dedup theo state store hoặc external sort, nhưng phải bảo đảm **không có cùng entity bị tính ở hai partition**.

Nếu dữ liệu đã là **sự kiện độc lập**, uniqueness theo orderId không đúng. Hãy thay bằng uniqueness theo eventId hoặc áp logic nghiệp vụ tương ứng; việc dùng local aggregation không quyết định grain thay bạn.

## 7. Java Stream API: collector song song và combiner

Java Stream API cũng có mô hình **mỗi nhánh xử lý một phần rồi hợp nhất**, nhưng phải hiểu collector nào được dùng và tác dụng phụ nào bị cấm.

### 7.1. Một collector có phép merge đúng

Giả sử `snapshot` đã được validate và `Order`, `GroupKey`, `Totals` giống ví dụ ở phần 6:

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<GroupKey, Totals> grouped =
        snapshot.parallelStream().collect(
                Collectors.groupingBy(
                        order -> new GroupKey(
                                order.tenantId(), order.region()),
                        Collectors.reducing(
                                new Totals(0L, 0L),
                                order -> new Totals(
                                        order.amountCents(), 1L),
                                Totals::plus)));
~~~

`groupingBy` ở đây **không phải concurrent collector**. Khi chạy song song, Stream có thể tạo các map kết quả trung gian và **hợp nhất chúng** theo cơ chế collector, thay vì để mọi worker tùy ý sửa một `HashMap` toàn cục.

Mức song song và chi phí gộp phụ thuộc runtime, kích thước/spliterator nguồn, phân bố khóa và bộ gom. **Không** mặc định `parallelStream()` nhanh hơn `stream()`. Việc hợp nhất nhiều map lớn có thể đắt; với nguồn nhỏ, tạo task cũng có overhead.

### 7.2. Vì sao không dùng forEach ghi vào HashMap bên ngoài?

~~~java
// PHẢN VÍ DỤ: dữ liệu bị race, không an toàn.
Map<GroupKey, Totals> shared = new HashMap<>();

snapshot.parallelStream().forEach(order -> {
    GroupKey key = new GroupKey(
            order.tenantId(), order.region());
    shared.merge(
            key,
            new Totals(order.amountCents(), 1L),
            Totals::plus);
});
~~~

`HashMap.merge` không tự được đồng bộ khi dùng cùng một map từ nhiều thread. Nếu đổi thành `ConcurrentHashMap`, vấn đề thread safety theo khóa được cải thiện, nhưng nhiều event cùng nhóm có thể vẫn tranh chấp; đồng thời cách viết có **side effect dùng chung** khiến việc kiểm chứng và tái sử dụng pipeline khó hơn.

Nếu các bước biến đổi có tính thuần (*pure*), ưu tiên các toán tử Stream như `map/filter/collect/reduce` và collector phù hợp, tránh sửa đối tượng bên ngoài trong `parallelStream().forEach`.

### 7.3. Các thuộc tính của collector/combiner

Khi tự tạo `Collector` với container mutable, cần chú ý:

1. **Supplier** tạo container độc lập cho từng lượt tích lũy, không trả về một map dùng chung.
2. **Accumulator** chỉ sửa container mình sở hữu theo quy tắc collector.
3. **Combiner** hợp nhất hai container và trả về container hợp lệ, không bỏ phần đã có.
4. **Finisher** chuyển thành dạng kết quả cuối nếu cần; sau đó không còn task nào được sửa container đã bàn giao.
5. Phép tích lũy và combiner phải tuân thủ **identity/associativity** để kết quả không phụ thuộc cách chia nhánh trong phạm vi hợp đồng.

Không được viết combiner chỉ `return left`, vì nó làm mất toàn bộ bản ghi đã tính ở `right`. Cũng không nên trả về cùng một mutable map toàn cục từ supplier.

### 7.4. `groupingByConcurrent` không phải thuốc chữa mọi workload

`Collectors.groupingByConcurrent` trả về dạng concurrent map và có thể phối hợp tích lũy đồng thời theo cách khác. Nó thích hợp với một số workload, nhưng:

- Có thể vẫn xảy ra contention trên **nhóm nóng** hoặc container downstream.
- Không bảo đảm thứ tự đầu ra theo encounter order khi collector không có đặc tính yêu cầu.
- Không tự giải quyết duplicate, rule version, offset/checkpoint hoặc side effect ở sink.
- Không thay thế thử nghiệm hiệu năng trên số nhóm và phân bố dữ liệu thật.

Chọn giữa collector thường, concurrent collector và worker-local map dựa trên **tỷ lệ group cardinality, skew, memory và chi phí merge**, không chỉ dựa vào tên “concurrent”.

## 8. Cân đối thời gian, contention và bộ nhớ

Gọi:

- `N` là số bản ghi hợp lệ cần xử lý;
- `P` là số worker/partition thực thi đồng thời;
- `K` là số khóa nhóm khác nhau trong toàn tập;
- `K_p` là số khóa khác nhau được worker `p` gặp.

Một chiến lược worker-local với HashMap thường có:

- Khoảng **`O(N)`** thao tác tích lũy cục bộ (chi phí kỳ vọng với hash phân bố phù hợp).
- Khoảng **`O(Σ K_p)`** thao tác merge các entry cục bộ.
- Bộ nhớ cho partial maps khoảng **`O(Σ K_p)`**, cộng output và bộ đệm tác vụ.
- Cận thô `Σ K_p ≤ P×K`, nhưng số thực tế phụ thuộc dữ liệu phân bố ra sao.

Nếu có **1.000.000 đơn, 8 worker và chỉ 100 nhóm**, tối đa mỗi partial chứa 100 entry, nên tổng số entry phải merge **không quá khoảng 800**, so với **1.000.000 lần** cập nhật per-record vào map chung. Đây là **ước lượng số thao tác merge**, **không phải cam kết tốc độ**; việc tính hash và cộng trong local maps vẫn tốn tài nguyên, và giai đoạn đọc/sort/join có thể là nút nghẽn thực.

Ngược lại, nếu gần như **mỗi đơn có một khóa nhóm riêng**, thì `K≈N` và `ΣK_p≈N` khi partition không giao nhau. Khi đó local maps có thể chiếm RAM lớn mà **không làm giảm nhiều số entry merge**.

### 8.1. Đánh đổi thường thấy

| Workload | Shared ConcurrentHashMap | Worker-local rồi merge |
| --- | --- | --- |
| Ít nhóm, nhiều worker cập nhật liên tục | Có nguy cơ contention cao trên nhóm nóng | Thường giảm tranh chấp trong vòng xử lý |
| Rất nhiều nhóm, mỗi khóa ít cập nhật | Contention có thể thấp | Nhiều partial entry cần merge, tốn RAM |
| Kết quả phải đọc gần realtime giữa chừng | Có state chung để truy vấn, nhưng snapshot cần kiểm soát | Cần phát partial/chốt theo nhịp; latency công bố |
| Batch hữu hạn có ranh giới | Có thể dùng, không bắt buộc tối ưu | Thường phù hợp khi có phép merge đúng |
| Worker có bộ nhớ rất giới hạn | Một map chung có thể ít bản sao hơn | Nhiều map local có thể vượt giới hạn |
| Merge theo khóa đòi thứ tự nguồn | Không được làm mất thứ tự | Chỉ an toàn nếu combiner mang đủ thứ tự |
| Worker ở nhiều máy | Phải có state store/nhắn tin chung | Map-side combine và shuffle partial thường thuận tiện |

### 8.2. Chi phí khởi tạo, merge và GC

Tạo một map mới cho mỗi bản ghi là sai hướng; **một map cho mỗi partition/task** có ý nghĩa hơn. Nhưng tạo quá nhiều task cũng có chi phí cấp phát, Future, scheduler và GC. Nếu P rất lớn, có thể cần **partial aggregation nhiều tầng**: mỗi worker gộp theo batch, mỗi node gộp các worker cục bộ, sau đó reducer toàn cục gộp theo khóa.

Khi partial map quá lớn:

- Spill state cục bộ ra đĩa theo cơ chế có quản lý.
- Chia tiếp theo group key và merge theo phân vùng khóa.
- Dùng keyed state backend hoặc database aggregation.
- Hạn chế số task đang hoạt động đồng thời.
- Theo dõi `state_size_bytes`, số key/group và độ trễ checkpoint.

Không lấy Big-O rồi kết luận một cấu trúc luôn nhanh hơn: chi phí hash, locality, memory bandwidth, cache miss, phân bố kích thước value và workload đều ảnh hưởng.

## 9. Hot key, skew và thứ tự phân vùng

Một nhóm **rất nóng** có thể nhận phần lớn event. Chọn cách phân phối là quyết định quan trọng:

### 9.1. Chia theo từng đoạn của input

Như ví dụ Java, mỗi task xử lý một **khoảng chỉ số**. Nếu tất cả bản ghi trong một khoảng đều thuộc cùng nhóm nóng, điều đó **không gây tranh chấp map chung** vì worker có map riêng. Nhưng mỗi worker có thể xử lý số bản ghi khác nhau nếu chi phí per-record không đồng đều.

Ưu điểm: cắt input nhanh, dễ xác định partition. Hạn chế: không tự gom mọi event của một entity vào một worker, nên **không phù hợp để áp revision stateful** của entity khi các revision có thể nằm ở nhiều chunk khác nhau.

### 9.2. Phân vùng theo khóa nhóm

Nếu mỗi `GroupKey` chỉ có một owner, tất cả event của nhóm được đưa về một worker. Cách này giảm nhu cầu merge state của cùng nhóm, nhưng nhóm nóng có thể làm **một worker quá tải** trong khi những worker khác rảnh. Thêm worker không làm chia nhỏ được một nhóm nếu hợp đồng không cho phép.

### 9.3. Hai tầng pre-aggregation để giảm skew

Một chiến lược có thể:

1. **Ở map-side**, mỗi worker cộng các dòng của nhóm nóng vào partial riêng.
2. Shuffle **partial per group**, không gửi từng dòng riêng lẻ.
3. Reducer hợp nhất các partial bằng phép toán kết hợp.

Nếu cần, có thể tạo **subshard/salt** tạm cho phép tổng đơn giản, rồi gộp subshard ở cuối. Nhưng không được tự salt khóa thực thể nếu đang giải quyết thứ tự revision: hai bản cập nhật của cùng order bị chia ra hai owner có thể làm sai state.

Một phép toán chỉ cần `sum,count` thường dễ pre-aggregate hơn phép toán cần xem **toàn bộ chuỗi sự kiện có thứ tự** hoặc cần giải quyết **retraction** giữa các nhóm.

## 10. Những phép không nên merge trực tiếp

### 10.1. Giữ “bản ghi cuối cùng” theo thời điểm worker hoàn thành

Giả sử hai worker nhận bản của DH01:

~~~text
Worker A: revision 10, kết thúc lúc 12:01
Worker B: revision 9,  kết thúc lúc 12:02
~~~

Nếu hợp nhất bằng “partial đến cuối thắng”, revision 9 sẽ ghi đè revision 10. Đây là **kết quả phụ thuộc lịch thực thi**, không phải quy tắc nghiệp vụ. Phải giữ `(revision,sourceSequence,tieBreaker,payload)` theo hợp đồng và chọn bản có thứ tự **nguồn** cao nhất có thẩm quyền, đồng thời phát hiện xung đột cùng phiên bản.

### 10.2. Distinct count với phần giao

Một worker thấy ba event ID, worker khác thấy ba event ID, trong đó có một ID chung. Cộng hai count sẽ **tính trùng**. Cần partition/khử trùng đúng theo event ID, merge tập ID hoặc dùng sketch có phép merge được định nghĩa — và chấp nhận độ xấp xỉ nếu dùng sketch.

### 10.3. Sliding window và event-time state

Nếu cần cửa sổ trượt “10 bản ghi mới nhất” theo khóa, hai partial `sum=...` không đủ để biết **10 phần tử cuối theo thứ tự toàn cục**. Phải giữ cấu trúc có thứ tự hoặc chuỗi biên để hợp nhất, đồng thời xử lý bản ghi đến muộn. Với time windows, hai worker chỉ gộp được khi **cùng định danh cửa sổ theo event time** và cùng watermark/lateness policy.

### 10.4. Reassign/retract một đóng góp

Nếu đơn DH01 đã góp `10000` vào nhóm HCM rồi chuyển sang HN với số `12000`, một lần upsert đúng cần:

\[
HCM_{new}=HCM_{old}-10000
\]

\[
HN_{new}=HN_{old}+12000
\]

Nếu worker A xử lý update và worker B không có **đóng góp cũ**, cộng partial mới thôi sẽ làm HCM giữ sai 10000. Cách an toàn là tính **delta đã có nguồn gốc/version** hoặc dựng entity state theo OrderKey trước rồi mới phát các đóng góp/retraction. Trong pipeline phân tán, **hai delta và entity state** cần một ranh giới checkpoint/commit phù hợp để không chỉ ghi một nửa thay đổi.

## 11. Từ thread-local đến map-side combine phân tán

Trong một JVM, kết quả cục bộ là `HashMap` trong heap của từng task. Trong phân tán, ý tưởng tương tự nhưng khác **cơ chế chuyển giao và độ bền**:

~~~mermaid
flowchart LR
    I["Snapshot / các partition nguồn"] --> W1["Worker A: local aggregate"]
    I --> W2["Worker B: local aggregate"]
    I --> W3["Worker C: local aggregate"]
    W1 --> P1["Partial A"]
    W2 --> P2["Partial B"]
    W3 --> P3["Partial C"]
    P1 --> S["Shuffle theo GroupKey"]
    P2 --> S
    P3 --> S
    S --> R["Reducer: merge theo khóa"]
    R --> V["Đối soát sum/count"]
    V --> O["Commit và công bố output"]
~~~

Một combiner tại nguồn có thể giảm byte truyền mạng rất nhiều khi **nhiều dòng chung khóa**. Nhưng điều đó yêu cầu phép gộp **tương thích**, không tạo ra side effect không lặp được, và hệ thống vẫn phải xử lý task retry.

### 11.1. Partition và retry có thể làm partial xuất hiện nhiều lần

Giả sử partition P7 xử lý 10.000 bản ghi, ghi partial `(HCM, sum=50000,count=100)`, rồi worker chết trước khi scheduler nhận xác nhận. Scheduler chạy lại P7 và ghi **partial giống hệt**.

Nếu reducer cộng **cả hai partial**, kết quả nhóm HCM tăng gấp đôi đóng góp của P7. Chạy local aggregation **không** làm retry tự trở thành an toàn.

Các lựa chọn triển khai:

- Ghi partial theo khóa ổn định `(logicalRunId, sourceSnapshotId, partitionId, ruleVersion)` và **chỉ dùng một kết quả đã commit** cho mỗi partition.
- Stage kết quả theo `attemptId`, rồi commit một attempt **được phép** cho partition; reducer chỉ đọc các partial đã được chọn.
- Dùng transaction/checkpoint của engine nếu nguồn, state và sink cùng nằm trong phạm vi được hỗ trợ.
- Dùng idempotent upsert cho output theo khóa kết quả, không append bừa các phiên bản retry.

Không để `attemptId` ngẫu nhiên quyết định rằng hai lần xử lý cùng partition là **hai đóng góp nghiệp vụ độc lập**.

### 11.2. Rebalance và ownership

Khi chuyển partition từ worker A sang B, phải chuyển trạng thái liên quan và vị trí nguồn theo **cùng checkpoint**. Nếu A vẫn tiếp tục ghi sau khi mất quyền, có thể có hai partial cho cùng đoạn log. Dùng run/partition epoch, lease/fencing hoặc cơ chế commit có điều kiện để loại attempt cũ.

### 11.3. Không phải mọi group đều tồn tại trên một máy

Trong hệ phân tán, mỗi worker sở hữu RAM riêng. Một `HashMap` ở A không tự được B nhìn thấy. Reducer phải nhận các partial qua truyền dữ liệu/broker/đĩa hoặc state backend. Cần phân biệt:

- **Local combine:** giảm số bản ghi phải gửi.
- **Shuffle/repartition:** chuyển đóng góp tới reducer theo khóa.
- **Global merge:** tạo kết quả toàn cục được xác định từ các partial hợp lệ.
- **Publication:** công bố bản kết quả hoàn chỉnh, không phơi bày một phần chưa commit.

Một kết quả toàn cục đúng phải được đối soát từ **đủ partitions của cùng input cut và rule version**, không lấy vài partial cũ/vài partial mới rồi coi là một snapshot nhất quán.

## 12. Streaming: merge theo micro-batch không phải đóng cửa sổ nghiệp vụ

Local aggregation có thể diễn ra **liên tục** trong streaming, ví dụ mỗi worker tích lũy vài trăm event rồi gửi delta theo nhóm. Nhưng một micro-batch kết thúc **không** có nghĩa kết quả nghiệp vụ đã cuối cùng.

Ví dụ:

~~~text
Micro-batch 1: E01 (HCM,+100), E02 (HCM,+200)
Partial #1:    (HCM,+300,+2)

Micro-batch 2: E03 (HCM,+50)
Partial #2:    (HCM,+50,+1)

Aggregate:     (HCM,350,3)
~~~

Nếu sự kiện E03 là **bản gửi lại** của một sự kiện đã cộng ở micro-batch 1, `+50` có thể là sai. Nếu E03 là **sửa tiền của E01**, phải xử lý theo delta của cập nhật, không cộng nguyên ảnh mới.

### 12.1. Keyed state giúp owner theo khóa

Một operator có thể `keyBy(OrderKey)` để xây trạng thái hiện hành và tạo những delta có phiên bản. Sau đó `keyBy(GroupKey)` để cộng các delta. Local pre-aggregation các delta chỉ an toàn khi phép merge phù hợp và **các delta không bị gửi trùng ngoài khả năng khử trùng**.

Nếu cộng sum/count trên một stream vô hạn, state còn phải có **TTL, retention, checkpoint và xử lý late event**. Một map sống mãi trong một JVM không đủ để vận hành bền vững.

### 12.2. Backpressure

Khi producer phát 1.000 sự kiện/giây nhưng bước merge/sink chỉ xử lý 700 sự kiện/giây, backlog có thể tăng khoảng **300 sự kiện/giây** khi tốc độ ổn định. Nếu queue bounded giữ 3.000 sự kiện, nó có thể đầy sau **khoảng 10 giây** từ trạng thái rỗng.

Pre-aggregation có thể giảm **số partial truyền qua mạng**, nhưng không nhất thiết giảm chi phí kiểm tra schema, join hay thao tác state cho mỗi bản ghi. Cần giới hạn buffer, điều tiết nguồn và thiết kế checkpoint an toàn. **Bỏ event để giảm hàng đợi** có thể làm thay tổng/số lượng và phá ranh giới cửa sổ.

## 13. Thiết kế ranh giới commit giữa partial và kết quả

Một quy trình batch/phân tán có thể chia thành các bước:

1. **Chốt input snapshot/cut**, schema, rule version và danh sách partitions dự kiến.
2. Mỗi worker xử lý **một partition có định danh ổn định**.
3. Worker ghi partial **vào staging**, kèm `partitionId`, `attemptId`, checksum và số dòng hợp lệ.
4. Hệ thống kiểm tra mỗi partition có **một bản kết quả được chọn**, không thiếu và không trùng.
5. Merge các partial **được commit** theo GroupKey.
6. Đối soát tổng `sum/count` với các bất biến đầu vào.
7. Công bố đầu ra bằng version/transaction/manifest commit có thẩm quyền.
8. Cập nhật checkpoint hoặc trạng thái run theo giao thức bảo đảm không bỏ phần chưa commit.

~~~text
Đã đọc partition ≠ đã tính xong partial
Đã tính xong partial ≠ partial đã được commit
Đã merge trong RAM ≠ kết quả đã được công bố an toàn
Đã công bố output ≠ checkpoint nguồn tự động nhất quán
~~~

Với dữ liệu cực lớn, có thể lưu **partition-level partials** để retry chỉ một phần. Nhưng checkpoint phải gắn **input snapshot**, source positions, rule version và commit ID. Nếu đổi số worker hoặc repartition, cần quy tắc bảo đảm không nhân đôi hoặc bỏ sót bất cứ đoạn dữ liệu nào.

### 13.1. Bất biến partition coverage

Nếu snapshot gồm các bản ghi có khóa vật lý duy nhất, và `P_i` là tập bản ghi do worker i xử lý, yêu cầu:

\[
P_i\cap P_j=\varnothing\quad (i\ne j)
\]

\[
\bigcup_i P_i=D_{\mathrm{eligible}}
\]

Trong đó `D_eligible` là **toàn bộ tập bản ghi đủ điều kiện** tại input cut. Cần phân biệt bản ghi vật lý với thực thể nghiệp vụ: nếu snapshot chứa bản sao hoặc các revision, sự không chồng lặp vật lý vẫn **không đảm bảo** mỗi thực thể chỉ được tính một lần.

### 13.2. Bất biến tổng hợp

Với nhóm `g`:

\[
MergedCount_g=\sum_i PartialCount_{i,g}
\]

\[
MergedSum_g=\sum_i PartialSum_{i,g}
\]

và trên toàn bộ nhóm (nếu mỗi đơn đủ điều kiện nằm đúng một nhóm):

\[
\sum_g MergedCount_g
=|D_{\mathrm{eligible}}|
\]

\[
\sum_g MergedSum_g
=\sum_{o\in D_{\mathrm{eligible}}}o.amountCents
\]

Các đẳng thức này cho phép phát hiện thiếu/nhân partition, tính sai nhóm, hoặc lỗi lọc. Nếu bản ghi amount 0 bị đếm hai lần, **sum có thể vẫn khớp nhưng count sai**; vì vậy phải đối soát cả hai.

## 14. Quan sát contention, skew và hiệu năng bằng số đo

Không nên mặc định “cứ tăng số worker là nhanh”. Hãy đo workload cụ thể:

| Metric | Câu hỏi |
| --- | --- |
| `input_records_per_second` | Nguồn cấp được bao nhiêu bản ghi? |
| `records_processed_per_second` | Pipeline thật sự xử lý được bao nhiêu? |
| `groups_per_partition` | Mỗi local map có bao nhiêu khóa? |
| `distinct_groups_global` | Có bao nhiêu khóa kết quả? |
| `partial_entries_merged` | Merge cần xử lý bao nhiêu entry? |
| `aggregation_cpu_time` | CPU dành cho phép tính cục bộ bao nhiêu? |
| `merge_cpu_time` | Merge có thành nút nghẽn không? |
| `worker_wait_time` / `lock_contention` | Thời gian chờ đồng bộ khi dùng shared map |
| `partition_skew_ratio` | Task chậm nhất so với median, có hot partition không? |
| `peak_heap` / `gc_pause` | Bản sao map có làm tăng memory/GC không? |
| `shuffle_bytes` | Bao nhiêu byte mạng được tiết kiệm nhờ local combine? |
| `queue_depth` / `backpressure_time` | Downstream đang gây nghẽn không? |
| `retry_count` / `duplicate_partials` | Có partial bị phát lại sau lỗi không? |
| `output_count_reconciliation` | Tổng count theo nhóm có bằng expected không? |

### 14.1. Kế hoạch benchmark công bằng

Để so sánh **tuần tự**, **ConcurrentHashMap dùng chung** và **local merge**, cần chạy trên **cùng snapshot và cùng rule**. Chuẩn bị nhiều phân bố:

- **Ít nhóm nóng:** 1–10 khóa với hàng triệu event.
- **Nhóm trung bình:** vài trăm hoặc vài nghìn khóa.
- **Cardinality cao:** gần một khóa mỗi bản ghi.
- **Skew:** 90% bản ghi vào một khóa, phần còn lại phân tán.
- **Record có chi phí xử lý khác nhau:** parse/join/normalize có thể chiếm CPU lớn hơn aggregation.

Đo `p50/p95/p99` latency theo loại thao tác, throughput, wall-clock time, CPU, heap, GC và thời gian merge. Có warmup/JIT, kiểm soát số worker/heap và số lần chạy. Với microbenchmark Java, cân nhắc **JMH**; không kết luận từ một phép đo `System.nanoTime()` trên một list quá nhỏ.

**Điều kiện bắt buộc trước khi tối ưu:** tất cả phương án phải tạo ra **kết quả giống nhau theo hợp đồng**, bao gồm group keys, sum, count và cách xử lý overflow. Một giải pháp “nhanh” do bỏ mất dữ liệu không được coi là tối ưu.

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nhiều thread gọi `HashMap.get/put` chung | Race, mất cập nhật | Thread confinement hoặc concurrent structure đúng |
| Nghĩ `ConcurrentHashMap` hết tranh chấp | Hot key vẫn tạo contention | Local combine, điều chỉnh partition, đo workload |
| Local map tạo một lần cho mỗi record | Tăng allocation và GC vô ích | Một map theo task/partition/batch phù hợp |
| Quên combiner/merge | Bỏ mất đóng góp của các nhánh | Test identity, associativity, partition coverage |
| Merge các average thay vì sum/count | Mất trọng số | Lưu `(sum,count)` rồi mới chia |
| Dùng `double` và yêu cầu kết quả bit-identical | Thay cây gộp làm đổi sai số | Kiểu chính xác hoặc tolerance/thuật toán số ổn định |
| Cộng distinctCount từ các tập có giao | Đếm trùng | Dedup theo ID hoặc union/sketch |
| Lấy “bản cuối cùng” theo thứ tự task trả về | Lùi revision | Chọn theo source version/order có thẩm quyền |
| Bỏ tenant khỏi GroupKey | Lẫn dữ liệu các tenant | Khóa ghép đầy đủ |
| Chia log cập nhật tùy ý rồi cộng amount | Cộng mọi revision thành doanh thu | Dựng entity current state hoặc delta hợp lệ |
| Merge partial của cả attempt cũ và mới | Nhân đôi một partition sau retry | Stage, commit một partial theo partition |
| Công bố khi còn worker chưa hoàn tất | Báo cáo thiếu part | Quality gate đủ partition và output version |
| Đổi worker count làm đổi input cut | Không còn cùng bài toán để so | Chốt snapshot/rule/partition coverage |
| Dùng map cục bộ trong stream vô hạn mà không TTL | State tăng vô hạn | Keyed state store, retention, checkpoint |
| Đặt I/O chậm trong `compute` | Khóa nóng chờ lâu | Tách I/O khỏi hàm cập nhật per-key |
| Một phép cộng `long` tràn | Tổng sai âm thầm | `Math.addExact` hoặc kiểu số lớn hơn |

## 16. Kiểm thử để biết local-merge thật sự tương đương

### 16.1. Ma trận kiểm thử

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Tập rỗng | Trả map rỗng |
| Một bản ghi, một worker | Sum=count đúng |
| 8 dòng mẫu, 3 worker | Tổng 72000 và count 8 |
| 8 dòng mẫu, 1/2/8 worker | Mọi kết quả bằng bản tuần tự |
| Hai tenant có cùng orderId | Không gộp nhầm entity |
| Một đơn amount=0 | Count tăng, sum không đổi |
| Input có duplicate entity | Preflight từ chối; không cộng trùng |
| Một partition không có bản ghi một nhóm | Merge không làm mất các nhóm khác |
| Nhiều worker chung một khóa nóng | Kết quả đúng; không có race |
| Rất nhiều khóa, ít record/khóa | Kết quả đúng; kiểm tra RAM/merge cost |
| Tràn `long` ở local hoặc merge | Ném lỗi, không công bố output sai |
| Task thất bại giữa chừng | Không công bố partial output như kết quả hoàn chỉnh |
| Retry cùng partition | Chỉ một partial được phép đóng góp |
| Rebalance hoặc đổi partition count | Không bỏ/lặp nguồn; kết quả tương đương |
| Bản cập nhật revision thấp | Không ghi đè entity revision cao |
| Phát delta đổi vùng | Rút cũ, cộng mới; tổng toàn tenant đúng |
| Đổi thứ tự merge | Giá trị sum/count nguyên chính xác tương đương |
| Dùng `double` với nhiều thứ tự | Đánh giá theo sai số/dung sai, không ép kết quả bit-identical |
| Dữ liệu có lỗi schema | Reject/quarantine theo rule trước khi aggregate |
| Snapshot tham chiếu đổi giữa các worker | Phải phát hiện sai version, không merge hai quy tắc |

### 16.2. Một bài test đối chiếu trực tiếp

~~~java
import java.util.*;

var rows = List.of(
        new LocalThenMergeExample.Order("A", "DH01", "HCM", 10000),
        new LocalThenMergeExample.Order("A", "DH02", "HCM", 20000),
        new LocalThenMergeExample.Order("B", "DH01", "HN", 7000),
        new LocalThenMergeExample.Order("A", "DH03", "HCM", 0));

var baseline = LocalThenMergeExample.sequential(rows);

for (int workerCount : List.of(1, 2, 3, 8)) {
    var parallel =
            LocalThenMergeExample.localThenMerge(rows, workerCount);
    if (!baseline.equals(parallel)) {
        throw new AssertionError(
                "Mismatch with workerCount=" + workerCount);
    }
}

long count = baseline.values().stream()
        .mapToLong(LocalThenMergeExample.Totals::count)
        .sum();

if (count != rows.size()) {
    throw new AssertionError("Lost or duplicate rows");
}
~~~

Đặt đoạn test trong phương thức có `throws Exception` (hoặc bắt `InterruptedException/ExecutionException`). `count` chỉ đủ chứng minh khi tính đúng mỗi bản ghi một lần trong dữ liệu đã validate; nên đối chiếu **cả sum theo khóa, danh sách khóa và count** như `Map.equals` ở trên.

Test này kiểm tra bộ mô phỏng một JVM; muốn kết luận an toàn trong hệ phân tán cần thêm fault injection ở các điểm: worker chết sau khi ghi partial, reducer chết giữa merge, sink commit thành công nhưng checkpoint lỗi, lease hết hạn, partition rebalance và late correction.

### 16.3. Property-based test quan trọng

Với một tập dữ liệu đã chốt, phép cộng chính xác và grouping đúng:

1. **Partition invariance:** chia đầu vào thành các nhóm con **không giao nhau** theo nhiều cách, merge lại được cùng map kết quả.
2. **Merge associativity:** với ba partial bất kỳ, gộp trái hay phải cho cùng giá trị số học.
3. **Identity:** merge với map rỗng không đổi kết quả.
4. **Conservation:** tổng count sau merge bằng số bản ghi đủ điều kiện.
5. **Group integrity:** một bản ghi thuộc đúng một GroupKey nếu báo cáo không có fan-out.
6. **Retry idempotency:** phát lại kết quả partition đã commit không tăng sum/count lần thứ hai.
7. **No publish on failure:** thiếu bất kỳ partition bắt buộc nào thì bản công bố toàn cục chưa được xem là thành công.

Các bất biến không thể phát hiện **mọi** sai sót ngữ nghĩa, vì vậy vẫn cần kiểm tra grain, đơn vị tiền, quality rule và lineage dữ liệu nguồn.

## 17. Bài tập thực hành có đáp án

Một job tổng hợp số lượng và tiền theo `(tenantId,region)` từ snapshot hiện hành. Ba worker có các partial:

| Worker | Key | sumCents | count |
| --- | --- | ---: | ---: |
| W1 | (A,HCM) | 10000 | 1 |
| W1 | (A,HN) | 7000 | 1 |
| W2 | (A,HCM) | 20000 | 2 |
| W2 | (B,HCM) | 5000 | 1 |
| W3 | (A,HCM) | 0 | 1 |
| W3 | (B,HCM) | 15000 | 1 |

**Câu hỏi 1.** Sau merge, kết quả theo khóa là gì?

**Đáp án:**

- `(A,HCM): sum=30000,count=4`.
- `(A,HN): sum=7000,count=1`.
- `(B,HCM): sum=20000,count=2`.

Toàn bộ là `sum=57000,count=7`. Có một bản ghi giá trị 0 ở A/HCM, nên count vẫn tăng.

**Câu hỏi 2.** Vì sao không để mọi worker trực tiếp cộng vào một `HashMap` chung?

**Đáp án:** `HashMap` không an toàn khi nhiều thread cùng sửa. Dùng `ConcurrentHashMap.merge` có thể giúp cập nhật nguyên tử từng khóa, nhưng vẫn có thể tranh chấp ở nhóm nóng. Map cục bộ giúp gom nhiều bản ghi thành ít entry merge.

**Câu hỏi 3.** Nếu W2 lỗi sau khi ghi partial rồi chạy lại, reducer có được nhận cả W2 cũ và W2 mới không?

**Đáp án:** Không, trừ khi chúng thật sự đại diện **hai partition đầu vào khác nhau**. Với retry cùng partition, chỉ một partial đã commit được đóng góp vào kết quả toàn cục.

**Câu hỏi 4.** Nếu chỉ biết average của W1 là 8500 và average của W2 trên 3 dòng là khoảng 8333.33, có lấy trung bình hai số để có average chung không?

**Đáp án:** Không. Phải lấy `(sumW1+sumW2)/(countW1+countW2)` vì worker có số lượng bản ghi khác nhau; tránh làm tròn average cục bộ trước khi hợp nhất.

**Câu hỏi 5.** Nếu trong nguồn có DH01 revision 1 amount=10000 và revision 2 amount=12000, mỗi worker xử lý một revision, có cộng thành 22000 không?

**Đáp án:** Không nếu chỉ số là **giá trị đơn hiện hành**. Phải chọn revision 2 (hoặc áp delta hợp lệ) rồi mới tổng hợp. Local merge không tự hiểu revision hay tombstone.

**Câu hỏi 6.** Nếu merge dùng `double`, đổi cây merge có thể tạo output khác dù dữ liệu giống không?

**Đáp án:** Có. Dấu phẩy động có sai số và phép cộng không kết hợp chính xác; dùng số học phù hợp contract hoặc quy tắc sai số/tái lập định trước.

**Câu hỏi 7.** Nếu tất cả event thuộc một GroupKey, chia theo GroupKey có giải quyết được hot key không?

**Đáp án:** Chưa chắc: một owner có thể thành nút nghẽn. Có thể local pre-aggregate ở nhiều worker rồi gộp partial, nếu phép toán cho phép và không phá xử lý revision theo thực thể.

**Câu hỏi 8.** Với count window 100 bản ghi theo sensor, có thể merge các count cục bộ mà không giữ thứ tự không?

**Đáp án:** Không đủ để giữ **ranh giới từng cửa sổ**. Cần ordinal/source order và trạng thái cửa sổ đủ thông tin; cộng count toàn kỳ chỉ cho tổng số bản ghi chứ không xác định từng nhóm 100 mẫu.

## 18. Checklist quyết định local-merge

Trước khi chọn worker-local aggregation, hãy kiểm tra:

- **Grain:** mỗi bản ghi đóng góp một lần hay là phiên bản/điều chỉnh của thực thể?
- **GroupKey:** có đầy đủ tenant, nguồn, currency, thời gian/cửa sổ cần thiết?
- **Partition coverage:** các phần input có không chồng lặp và bao phủ đủ tập?
- **State:** dữ liệu cần tích lũy có merge được không; identity/associativity/tie-breaker đã rõ?
- **Numerics:** số nguyên/decimal có giới hạn và rounding phù hợp? Có kiểm soát tràn?
- **Contention:** nhóm nóng nhiều hay ít; shared map có thực sự là nút nghẽn?
- **Memory:** tổng số partial entry có vượt RAM/GC không; có spill/bounded concurrency?
- **Parallel API:** có tránh side effect vào map chia sẻ? Collector/combiner có đúng?
- **Distributed:** shuffle, keyed ownership, source generation và schema/rule version nhất quán?
- **Retry:** chỉ một partial được commit cho mỗi partition logic?
- **Publication:** reducer đã kiểm tra đủ partitions và đối soát trước khi công bố?
- **Verification:** có test nhiều worker count, merge tree, skew, retry/crash, overflow và late correction?

**Kết luận:** Khi phép tổng hợp có **trạng thái trung gian gộp được**, mỗi worker tự tính kết quả cục bộ rồi hợp nhất thường là chiến lược hiệu quả để giảm truy cập liên tục vào shared mutable state, đặc biệt khi nhiều bản ghi thuộc ít nhóm nóng. Tuy vậy, lợi ích hiệu năng phải được đo trên workload thật, còn tính đúng phải dựa trên **grain, khóa, ranh giới partition, tính chất phép merge, số học, retry và checkpoint**. Trong DATA_PROCESSING, thiết kế này giúp Java Collections/Stream API và pipeline batch, streaming, phân tán có thể mở rộng mà không đánh đổi sự chính xác của dữ liệu chỉ để tăng số luồng.
