# Khóa nóng, phân bố lệch và mất cân bằng tải

> **Chương:** Xử lý phân tán  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **khóa nóng** (*hot key*), **phân bố dữ liệu lệch** (*data skew*), **mất cân bằng tải** (*load imbalance*) và **tác vụ kéo dài bất thường** (*straggler*) trong một pipeline nhiều partition.
2. Giải thích vì sao dùng `hash(key) mod P` để repartition bảo đảm gom cùng khóa nhưng **không** bảo đảm chia đều công việc khi tần suất khóa lệch.
3. Phân tích chi phí của network shuffle, phân vùng lớn, hash aggregation, join fan-out, spill, checkpoint và các tác vụ cuối kéo dài stage.
4. Triển khai Java 17 mô phỏng phân vùng thông thường và **salting + partial aggregation hai cấp**, đối chiếu `SUM/COUNT` với kết quả trực tiếp.
5. Lựa chọn giữa local combiner, chia nhỏ partition, salting, broadcast join, adaptive skew join, disk spill và thay đổi chiến lược khóa.
6. Chỉ rõ những phép toán **không** được tự ý chia một khóa: cập nhật CDC cần version/ordering, `COUNT(DISTINCT)`, `first/last`, session window và các phép phụ thuộc thứ tự.
7. Đề xuất phép đo, kiểm thử, idempotency, xử lý retry và phương án tối ưu an toàn trong batch, streaming và hệ phân tán.

## 2. Bài toán: một khách hàng chiếm phần lớn dữ liệu

Giả sử pipeline thu thập giao dịch `PAID`, chuẩn hóa dữ liệu, sau đó tính `SUM(amountUsd)` và `COUNT(*)` theo `customerId` trên một cụm bốn worker. Bộ phân vùng chọn worker bằng hàm băm trên khách hàng:

```text
partitionId = floorMod(hash(customerId), 4)
```

Quy tắc này bảo đảm mọi payment của cùng khách hàng đến cùng một partition, thuận tiện cho `groupBy(customerId)`. Nhưng nếu `c-00` chiếm 75% giao dịch, phần lớn dữ liệu vẫn tập trung vào **một** worker. Ba worker còn lại có thể hoàn thành sớm và phải chờ.

```mermaid
flowchart LR
    S[(Payments)] --> N["Normalize / filter PAID"]
    N --> H["Hash(customerId) mod P"]
    H --> P0["Partition 0: ít"]
    H --> P1["Partition 1: ít"]
    H --> P2["Partition 2: rất nhiều c-00"]
    H --> P3["Partition 3: ít"]
    P0 --> M["Shuffle / aggregate barrier"]
    P1 --> M
    P2 --> M
    P3 --> M
    M --> O[(Báo cáo cuối)]
```

**Thêm worker không tự chia được một khóa nóng.** Khi tăng số partition từ 4 lên 32, toàn bộ `c-00` vẫn đi tới **một** partition nếu chỉ dùng hash của `customerId`. Partition đó vẫn có thể chứa nhiều triệu bản ghi hoặc lượng state rất lớn.

Điều cần cân bằng không chỉ là **số hàng**, mà còn là byte, chi phí phép toán, độ nặng của join, số lần truy cập state, mạng và thời gian thực thi. Khóa nóng là một nguyên nhân, nhưng không phải nguyên nhân duy nhất của mất cân bằng tải.

## 3. Phân biệt các dạng lệch và chậm

| Khái niệm | Ý nghĩa | Dấu hiệu |
|---|---|---|
| **Key frequency skew** | Một vài khóa xuất hiện nhiều vượt trội | `customerId=c-00` chiếm 75% hàng |
| **Partition-size skew** | Một vài partition có nhiều hàng/byte hơn | Shuffle partition lớn gấp 20 lần median |
| **Cost skew** | Các hàng có chi phí xử lý khác nhau | Regex nặng, JSON sâu, remote lookup chậm |
| **Join/output skew** | Một khóa tạo số cặp join vượt trội | Một khóa khớp hàng nghìn hàng ở mỗi phía |
| **State skew** | Một số task giữ nhiều khóa/state hoặc phải cập nhật rất thường xuyên | Checkpoint/spill/GC của một task lớn |
| **Load imbalance** | Worker bận/rảnh không đều, hoàn tất lệch nhau | Nhiều worker chờ một task cuối |
| **Straggler** | Một task chậm nổi bật so với các task tương đương | p99 task duration tăng mạnh |
| **Infrastructure straggler** | Task chậm do node, disk, network, GC, không nhất thiết do dữ liệu | Cùng partition chạy nhanh ở node khác |

**Không đồng nhất hot key với partition lớn.** Một partition có thể lớn vì nhiều khóa bình thường va chạm vào cùng vùng hash; một khóa có thể gây tắc nghẽn CPU/state dù số byte không quá lớn. Một join có fan-out lớn cũng có thể tạo rất nhiều output dù input chỉ có vài hàng.

### Ví dụ về công việc không tỷ lệ thuận với hàng

- Một payment có thể cần một phép map rất rẻ; payment khác gây truy vấn hồ sơ khách hàng mất 2 giây.
- Một bản ghi có nhiều trường lồng sâu tiêu tốn CPU parse hơn một bản ghi đơn giản.
- Một `customerId` khớp 50 bản ghi lịch sử ở bảng profile, làm kết quả join nở 50 lần nếu chưa chọn phiên bản phù hợp.
- Một cửa sổ event-time có hàng triệu event thuộc một key; quản lý timer, version và state store gây tải không giống chỉ đếm row.

Vì vậy phải đo **records**, **bytes**, **output cardinality** và **processing time**, không tối ưu chỉ từ phân bố số lượng ID.

## 4. Vì sao hash partition không tự giải quyết skew?

Với P partition, phép định tuyến phổ biến:

\[
\operatorname{partition}(k)
=\operatorname{floorMod}(h(k),P).
\]

Một hàm hash tốt giúp nhiều khóa **khác nhau** phân tán tương đối đều khi khóa có phân bố phù hợp. Nhưng toàn bộ bản ghi có **cùng khóa k** luôn có cùng `h(k)` và đi đến một partition.

Giả sử có N bản ghi, một khóa chiếm tỷ lệ `q`, thì một partition sở hữu khóa đó phải xử lý **ít nhất** `qN` bản ghi trước mọi tối ưu local combiner hoặc salting. Nếu `q=0,75`, worker đó có tối thiểu 75% hàng dù cụm có 4 hay 40 worker.

### Cần định nghĩa chính xác “partition”

- **Source partition:** phạm vi dữ liệu ban đầu ở file, topic/broker hoặc shard database.
- **Shuffle partition:** phạm vi dữ liệu sau khi repartition bằng khóa.
- **Task partition:** phần việc một worker xử lý, có thể bao gồm nhiều shuffle partition.
- **Keyed state ownership:** worker chịu trách nhiệm update trạng thái của một khóa tại một thời điểm.

Các khái niệm có thể trùng nhau trong một engine nhưng không phải luôn tương đương. Ví dụ source có 40 partition cân bằng, nhưng `groupBy(customerId)` qua shuffle vẫn có thể đưa 75% record vào một partition.

**Repartition sau một phép tính đắt tiền không xóa được chi phí đã phát sinh.** Nếu trước shuffle đã thực hiện join bùng nổ cardinality, cách chia phía sau chỉ làm đều output đã nhân bản, không sửa nguyên nhân.

## 5. Mất cân bằng ảnh hưởng toàn bộ stage như thế nào?

Trong một stage có các task độc lập, `T_i` là thời gian chạy task i; nếu stage cần tất cả task hoàn tất trước khi phát kết quả thì:

\[
T_{\mathrm{stage}}\ge\max_i(T_i).
\]

Khi một task mất 120 giây, các task còn lại chỉ mất 15 giây, tổng thời gian stage vẫn bị quyết định bởi task 120 giây. Nhiều CPU rảnh không giúp nếu phần còn lại không được chia nhỏ.

### Cận dưới có ích khi phân công

Nếu tổng chi phí task là `W`, có `P` worker tương đương và task lớn nhất không thể chia có chi phí `W_{\max}`:

\[
T_{\mathrm{makespan}}\ge
\max\left(\frac{W}{P},\,W_{\max}\right).
\]

Tăng worker làm giảm cận `W/P`, nhưng không làm giảm `W_{\max}`. Khi một hot key được thực thi trong **một task không thể chia**, chỉ tăng số worker thường không giảm nút thắt đó.

### Đo queue wait và xử lý riêng biệt

`taskTotalTime = queueWaitTime + executionTime` là một phép phân rã thực dụng nếu không có các giai đoạn bổ sung. Task xuất hiện chậm có thể do **đợi scheduler/slot** lâu chứ không phải vì dữ liệu khó. Với distributed shuffle, còn phải phân biệt `shuffleFetchWait`, `spillTime`, `GCpause` và `sinkCommitWait`.

## 6. Đường đi của một khóa trong shuffle

Một pipeline phân tán thường thực hiện:

```mermaid
flowchart TD
    A[(Input partitions)] --> B["Map / filter tại nguồn"]
    B --> C["Optional local combiner"]
    C --> D["Serialize + shuffle theo key"]
    D --> E["Reduce partitions"]
    E --> F["Finalize SUM/COUNT"]
    F --> G[(Materialized output)]
```

Nếu chuyển mọi payment thô qua mạng theo `customerId`, khóa nóng có thể gây:

1. **Network shuffle skew:** một receiver phải nhận lượng byte lớn hơn nhiều receiver khác.
2. **Disk spill skew:** hash table/buffer của receiver vượt RAM, phải dùng đĩa tạm.
3. **Reduce skew:** receiver phải parse, tổng hợp và finalize nhiều hàng hơn.
4. **Checkpoint skew:** state/checkpoint của một task tốn nhiều thời gian hoặc byte.
5. **Backpressure lan ngược:** receiver chậm khiến upstream không thể đẩy tiếp; queue hay buffer ở stage trước tăng.

Nếu `SUM/COUNT` có thể **local combine** trước shuffle, một triệu payment của cùng `customerId` trên một source partition có thể được gộp thành một partial `(sum,count)` trước khi chuyển mạng. Nhưng local combine không hoàn toàn thay thế phân phối đều CPU ở bước xử lý trước combiner; nguồn vẫn phải đọc và xử lý đủ dữ liệu.

## 7. Ví dụ tính tay: hash thông thường so với salting

Tập mẫu có 17 payment hợp lệ:

- 12 payment `PAID` của `c-00`, mỗi payment `10.00 USD`.
- Một payment `PAID` cho từng khách `c-01`, `c-02`, `c-03`, `c-04`, với tiền lần lượt `5.00`, `7.00`, `9.00`, `11.00`.
- Một payment `PENDING` của `c-00`, amount `900.00`, **không đóng góp**.

Có tổng cộng **16 payment PAID** với tổng `152.00 USD`. Kết quả nghiệp vụ:

| customerId | SUM USD | COUNT |
|---|---:|---:|
| `c-00` | 120.00 | 12 |
| `c-01` | 5.00 | 1 |
| `c-02` | 7.00 | 1 |
| `c-03` | 9.00 | 1 |
| `c-04` | 11.00 | 1 |

### Phân vùng theo khóa gốc

Với bốn partition và hash của chuỗi Java `customerId`, dữ liệu mẫu sau lọc có lượng hàng:

```text
Partition 0:  1
Partition 1:  1
Partition 2: 13  ← 12 payment c-00 + 1 payment c-04
Partition 3:  1
```

Trong khi các worker khác gần rảnh, worker 2 phải xử lý phần lớn input.

### Phân tán khóa nóng thành nhiều subkey

Chọn bốn shard cho `c-00`; với mỗi payment, tạo khóa tạm:

```text
(customerId, salt)   với salt ∈ {0,1,2,3}
```

Trong demo, salt được xác định từ `eventId mod 4` và shard 0–3 được gán cho bốn worker. Mỗi worker có ba payment của `c-00` và một payment khách khác: tải thành `[4,4,4,4]`.

```text
Worker 0: (c-00,0) → (30.00,3), (c-04,0) → (11.00,1)
Worker 1: (c-00,1) → (30.00,3), (c-01,1) → ( 5.00,1)
Worker 2: (c-00,2) → (30.00,3), (c-02,2) → ( 7.00,1)
Worker 3: (c-00,3) → (30.00,3), (c-03,3) → ( 9.00,1)
```

Sau partial aggregation, bỏ `salt` rồi **merge theo customerId gốc**:

\[
(30,3)+(30,3)+(30,3)+(30,3)=(120,12).
\]

**Đây là hai cấp tổng hợp.** Nếu chỉ xuất bốn hàng `(c-00,salt)` mà không hợp nhất lại, báo cáo theo khách vẫn sai về schema/khóa. Nếu cùng payment bị đưa vào hai salt, tính đúng cũng bị phá vỡ.

## 8. Java 17 hoàn chỉnh: mô phỏng shuffle skew và two-stage aggregation

Chương trình Java SE 17 sau không cần thư viện phân tán. Nó mô phỏng:

1. Chọn các payment hợp lệ và lọc `PAID`.
2. Chia vào **4 partition theo `customerId`** như một phép shuffle thông thường.
3. Chia vào **4 partition theo salt của event** để phân tán khách hàng nóng.
4. Tạo partial `(sum,count)` trên từng partition qua `ExecutorService`, rồi merge.
5. Bỏ salt ở lượt thứ hai để ra báo cáo theo `customerId`.
6. So hai chiến lược với phép tính trực tiếp, đồng thời kiểm tra tải partition và đáp án tính tay.

**Hợp đồng giới hạn:** `eventId` là số nguyên dương duy nhất của mỗi payment, bộ dữ liệu là snapshot bất biến, số tiền USD có scale 2 và không âm, chỉ `PAID` đóng góp. Băm chuỗi `String.hashCode` dùng trong demo để quan sát số lượng partition, **không** được xem là giao thức hash ổn định xuyên mọi runtime/hệ thống phân tán.

Lưu thành `DistributedSkewExample.java` và chạy với Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Function;

public class DistributedSkewExample {
    private static final int WORKERS = 4;
    private static final int SALT_SHARDS = 4;

    enum Status { PAID, PENDING }

    record Event(
        int eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record SaltKey(String customerId, int shard) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    static Event e(
            int id, String customer, Status status, String amount) {
        return new Event(
            id, customer, status, new BigDecimal(amount)
        );
    }

    static List<Event> buildSource() {
        List<Event> input = new ArrayList<>();
        for (int id = 1; id <= 12; id++) {
            input.add(e(id, "c-00", Status.PAID, "10.00"));
        }
        input.add(e(13, "c-01", Status.PAID, "5.00"));
        input.add(e(14, "c-02", Status.PAID, "7.00"));
        input.add(e(15, "c-03", Status.PAID, "9.00"));
        input.add(e(16, "c-04", Status.PAID, "11.00"));
        input.add(e(17, "c-00", Status.PENDING, "900.00"));
        return List.copyOf(input);
    }

    static void validateSource(List<Event> source) {
        Set<Integer> seen = new HashSet<>();
        for (Event event : source) {
            if (event == null || event.eventId() <= 0
                    || !seen.add(event.eventId())
                    || event.customerId() == null
                    || !event.customerId().matches("c-[0-9]{2}")
                    || event.status() == null
                    || event.amountUsd() == null
                    || event.amountUsd().scale() != 2
                    || event.amountUsd().signum() < 0) {
                throw new IllegalArgumentException("INVALID_SOURCE");
            }
        }
    }

    static List<List<Event>> emptyPartitions(int workers) {
        List<List<Event>> partitions = new ArrayList<>();
        for (int i = 0; i < workers; i++) {
            partitions.add(new ArrayList<>());
        }
        return partitions;
    }

    // Mọi event có cùng customerId sẽ vào một partition.
    static List<List<Event>> byCustomer(
            List<Event> input, int workers) {
        List<List<Event>> partitions = emptyPartitions(workers);
        for (Event event : input) {
            int p = Math.floorMod(
                event.customerId().hashCode(), workers);
            partitions.get(p).add(event);
        }
        return partitions;
    }

    // Trong demo: eventId mod 4 là salt ổn định.
    // Những event cùng (customerId,salt) đến cùng worker.
    static List<List<Event>> bySalt(
            List<Event> input, int workers) {
        List<List<Event>> partitions = emptyPartitions(workers);
        for (Event event : input) {
            int salt = Math.floorMod(event.eventId(), SALT_SHARDS);
            int p = Math.floorMod(salt, workers);
            partitions.get(p).add(event);
        }
        return partitions;
    }

    static List<Integer> loads(List<List<Event>> partitions) {
        return partitions.stream().map(List::size).toList();
    }

    // Mỗi worker có map RIÊNG; coordinator merge kết quả.
    static <K> Map<K, Stats> aggregateParallel(
            List<List<Event>> partitions,
            Function<Event, K> keySelector) throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(partitions.size());
        try {
            List<Future<Map<K, Stats>>> futures = new ArrayList<>();
            for (List<Event> partition : partitions) {
                futures.add(pool.submit(() -> {
                    Map<K, Stats> local = new HashMap<>();
                    for (Event event : partition) {
                        K key = keySelector.apply(event);
                        local.merge(
                            key,
                            new Stats(event.amountUsd(), 1L),
                            Stats::plus
                        );
                    }
                    return Map.copyOf(local);
                }));
            }
            Map<K, Stats> merged = new HashMap<>();
            for (Future<Map<K, Stats>> future : futures) {
                future.get().forEach((key, value) ->
                    merged.merge(key, value, Stats::plus)
                );
            }
            return Map.copyOf(merged);
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Stats> direct(List<Event> input) {
        Map<String, Stats> result = new HashMap<>();
        for (Event event : input) {
            result.merge(
                event.customerId(),
                new Stats(event.amountUsd(), 1L),
                Stats::plus
            );
        }
        return Map.copyOf(result);
    }

    static Map<String, Stats> removeSalt(
            Map<SaltKey, Stats> partial) {
        Map<String, Stats> result = new HashMap<>();
        partial.forEach((key, value) ->
            result.merge(key.customerId(), value, Stats::plus)
        );
        return Map.copyOf(result);
    }

    public static void main(String[] args) throws Exception {
        List<Event> source = buildSource();
        validateSource(source);
        List<Event> paid = source.stream()
            .filter(event -> event.status() == Status.PAID)
            .toList();

        List<List<Event>> naiveParts = byCustomer(paid, WORKERS);
        List<List<Event>> saltedParts = bySalt(paid, WORKERS);

        Map<String, Stats> baseline = direct(paid);
        Map<String, Stats> naive = aggregateParallel(
            naiveParts, Event::customerId);

        Map<SaltKey, Stats> saltedPartial = aggregateParallel(
            saltedParts,
            event -> new SaltKey(
                event.customerId(),
                Math.floorMod(event.eventId(), SALT_SHARDS)
            )
        );
        Map<String, Stats> salted = removeSalt(saltedPartial);

        if (!baseline.equals(naive)
                || !baseline.equals(salted)
                || !loads(naiveParts).equals(List.of(1, 1, 13, 1))
                || !loads(saltedParts).equals(List.of(4, 4, 4, 4))
                || source.size() != 17 || paid.size() != 16
                || !baseline.get("c-00").equals(
                    new Stats(new BigDecimal("120.00"), 12L))) {
            throw new AssertionError("SKEW_RECONCILIATION_FAILED");
        }

        System.out.println(
            "Input=" + source.size() + " Paid=" + paid.size()
            + " Pending=" + (source.size() - paid.size()));
        System.out.println(
            "Hash-key partition loads: " + loads(naiveParts));
        System.out.println(
            "Salted partition loads: " + loads(saltedParts));
        new TreeMap<>(salted).forEach((customer, stats) ->
            System.out.println(
                customer + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        System.out.println("Reconciled=true");
    }
}
```

Đầu ra dự kiến:

```text
Input=17 Paid=16 Pending=1
Hash-key partition loads: [1, 1, 13, 1]
Salted partition loads: [4, 4, 4, 4]
c-00 sum=120.00 count=12
c-01 sum=5.00 count=1
c-02 sum=7.00 count=1
c-03 sum=9.00 count=1
c-04 sum=11.00 count=1
Reconciled=true
```

### Điều ví dụ chứng minh và không chứng minh

1. `byCustomer` gom cùng khách về một partition; do các chuỗi `c-00` đến `c-04` và `String.hashCode` trong demo, tải trở thành `[1,1,13,1]`. Đây là **dữ liệu được chọn để minh họa**, không phải đặc tính của mọi hash.
2. `bySalt` sử dụng `eventId mod 4` để phân 12 payment của `c-00` thành bốn phần có ba payment; bốn khách còn lại chia đều một payment/worker. Tải trở thành `[4,4,4,4]`.
3. `SaltKey(customerId,shard)` vẫn giữ danh tính khách. Nếu chỉ lấy `shard` làm khóa nhóm sẽ trộn nhiều khách; nếu không `removeSalt` sẽ chia một khách thành nhiều dòng báo cáo.
4. Mỗi task dùng `Map` cục bộ. Bước merge dùng `Stats.plus` với `BigDecimal` và `Math.addExact`, phù hợp để tổng hợp tiền và count chính xác theo ví dụ.
5. `validateSource` yêu cầu event ID duy nhất. Nếu một payment bị gửi lại qua retry, cần dedup đúng phạm vi trước khi cộng hoặc có idempotency ở phần tính toán.
6. Các task `Future` có thể hoàn thành khác thứ tự; giá trị `SUM/COUNT` cuối không đổi vì phép cộng có tính kết hợp/giao hoán trong miền đã định.
7. `ExecutorService` trong demo chạy trên **một JVM**, không phải cụm nhiều node. Code mô phỏng **quy tắc phân vùng và merge**; triển khai thật còn network shuffle, serialization, executor failure, checkpoint và sink commit.
8. Số hàng mỗi partition bằng nhau **không** bảo đảm thời gian chạy bằng nhau nếu bản ghi có chi phí khác hoặc output join mở rộng; cần benchmark trên workload thực.

**Chú ý phạm vi:** cách salting theo event ID phù hợp với partial aggregate **append-only, không yêu cầu thứ tự trên một khách**. Không áp dụng nguyên xi cho CDC theo payment version, session window hoặc `first-wins`, vì những phép toán đó có phụ thuộc trạng thái/thứ tự giữa các event cùng key.

## 9. Local combiner: giảm shuffle trước khi nghĩ tới salting

Một phép `groupBy(customerId) → SUM/COUNT` trên nguồn append-only có thể **gộp cục bộ** trước khi di chuyển dữ liệu qua mạng.

Ví dụ mỗi source partition có 100.000 payment `c-00`:

```text
Không combine:
  100.000 payment → 100.000 bản ghi qua shuffle

Có local combiner:
  100.000 payment → (customerId=c-00, sum=..., count=100.000)
  → 1 partial qua shuffle
```

Nếu có 10 source partition, receiver chỉ cần gộp 10 partial thay vì một triệu hàng thô, **với điều kiện phép tổng hợp cho phép và không làm mất metadata cần thiết**.

Ưu điểm: giảm network bytes, deserialize và áp lực heap của reducer. Hạn chế: mỗi source worker vẫn đọc tất cả input; combiner giữ state theo số key cục bộ; nếu upstream đã nóng vì remote lookup hay CPU parse, combiner không giúp giảm mọi phần chi phí.

### Phép toán nào phù hợp với combiner?

| Phép | Partial cần giữ | Có thể merge trực tiếp? |
|---|---|---|
| `SUM` | Tổng theo khóa | Có, với kiểu số và điều kiện tràn đã chốt |
| `COUNT` | Số lượng theo khóa | Có |
| `AVG` | `(sum,count)` | Có bằng tổng/đếm rồi mới finalize |
| `MIN/MAX` trên append-only | Min/max theo khóa | Có |
| `COUNT(DISTINCT id)` exact | Tập ID hoặc cấu trúc đảm bảo distinct toàn cục | Không được chỉ cộng distinct count |
| Top K theo một khóa | Local candidate top K + comparator toàn phần | Có điều kiện, cần bảo toàn tie-break |
| Median exact | Ordered state hoặc thuật toán chuyên dụng | Không thể chỉ gộp hai median |
| `last-write-wins` | Version/time và conflict policy | Phụ thuộc thứ tự/version, không cộng số lượng |

**Tiền tệ:** dùng `BigDecimal` cùng đơn vị/scale hoặc số nguyên minor unit theo hợp đồng. Thay đổi cách phân vùng khi dùng `double` có thể làm thứ tự cộng khác và gây sai khác floating-point.

## 10. Salting hai cấp: làm đúng khác làm nhanh

Salting thêm một thành phần shard vào khóa nóng để nhiều worker có thể xử lý **các đóng góp độc lập** trước khi merge theo khóa gốc:

```mermaid
flowchart LR
    S[(Events hot key c-00)] --> K["Tạo (customerId, salt)"]
    K --> A["Reducer 0: partial c-00/0"]
    K --> B["Reducer 1: partial c-00/1"]
    K --> C["Reducer 2: partial c-00/2"]
    K --> D["Reducer 3: partial c-00/3"]
    A --> M["Second-stage merge theo customerId"]
    B --> M
    C --> M
    D --> M
    M --> O[(c-00, SUM, COUNT)]
```

### Các bất biến bắt buộc

1. **Một event → một shard logic** đối với mỗi phép tổng hợp append-only, không nhân bản.
2. Shard phải được tạo **xác định từ một ID ổn định** hoặc có state theo dõi rõ, để replay không chuyển cùng event sang shard khác rồi bị cộng hai lần.
3. Mọi worker áp **cùng filter, chuẩn hóa amount, timezone, currency và schema**.
4. Các partial dùng `(sum,count)`, giữ đủ thông tin cho phép merge.
5. Lượt hai **bỏ salt** và khôi phục khóa nhóm gốc chính xác.
6. Retry task/partial chỉ có **một đóng góp được commit**; phép cộng không idempotent.
7. Theo dõi skew sau salting: bốn shard không bảo đảm bốn worker bằng nhau nếu hash vật lý va chạm hoặc chi phí mỗi event khác nhau.

### Chọn shard count

Số shard `S` càng lớn có thể giảm tải một worker nhưng tăng số partial, traffic merge và state. Nếu `S > P`, nhiều shard vẫn chia sẻ worker. Nếu `S` quá nhỏ, hot key vẫn gây nghẽn; nếu quá lớn, lợi ích giảm so với overhead.

Một lựa chọn thực tế là đo top hot keys rồi cấp shard **chỉ cho các key vượt ngưỡng**, không salting toàn bộ khóa. Việc thay đổi số shard khi job đang chạy có trạng thái cần có kế hoạch migration/checkpoint; cùng event không thể bị tính ở cả phiên bản routing cũ và mới.

## 11. Khi nào không được tách khóa nóng?

Không phải mọi phép toán đều có thể chia một key thành các phần rồi cộng kết quả:

| Tình huống | Vì sao salting tùy ý có thể sai? | Cách tiếp cận |
|---|---|---|
| CDC `UPSERT/DELETE` theo ID | Revision mới cần before image và version của bản cũ | Giữ keyed owner hoặc giao thức state/version nhất quán |
| `first/last` theo encounter order | Task completion order khác source order | Lưu ordinal, comparator/tie-break hoặc serialize per key |
| Session window | Một event có thể nối hai session trước đó ở shard khác | Phối hợp/merge session state đúng ngữ nghĩa |
| `COUNT(DISTINCT)` | Một ID xuất hiện ở nhiều shard | Dedup theo ID/hợp tập hoặc global state |
| `MIN/MAX` có sửa/xóa | Khi xóa cực trị cần biết phần tử thay thế | Ordered multiset/recompute |
| Tính percentile/median | Phân phối tổng không được mô tả chỉ bằng percentile cục bộ | Giữ state/phân bố hoặc dùng sketch có error bound |
| Giao dịch có side effect | Hai shard có thể ghi trạng thái hoặc gọi API trùng | Ownership/idempotency/transaction |

### Phân biệt event ID và khóa state

Trong ví dụ `customerId` là **khóa nhóm**, còn `eventId` là **danh tính event**. Salting theo event ID chỉ giúp khi mỗi event đóng góp độc lập vào phép aggregate.

Nếu nguồn mang các revision của **cùng paymentId**, trước tiên phải quyết định revision nào là **trạng thái hiệu lực**. Khi một payment chuyển ngày/khách, cần rút đóng góp cũ và thêm đóng góp mới. Không phát mỗi revision sang shard khác rồi cộng tất cả như các giao dịch độc lập.

**Lựa chọn kiến trúc:** có thể giữ tầng state theo `paymentId` một-owner để giải quyết version, sau đó phát delta đã chuẩn hóa đến tầng tổng hợp phân tán theo `(groupKey,salt)`. Hai tầng có giao thức replay/transaction rõ ràng.

## 12. Join skew và fan-out: một loại nút thắt khác

Với phép `orders JOIN customer_profiles ON customerId`, một key nóng có thể tạo số lượng output vượt trội.

Giả sử:

- Bên trái có 10.000 đơn của `c-00`.
- Bên phải có 20 bản ghi lịch sử profile cũng mang `c-00`.
- Câu lệnh inner join **không** chọn version/time tương ứng.

Số cặp join cho key đó có thể là:

\[
10.000\times20=200.000.
\]

Đây không chỉ là **vấn đề chia tải**: nếu nghiệp vụ mong mỗi đơn khớp **một** profile hiệu lực, đã có lỗi ngữ nghĩa khiến doanh thu có thể bị cộng 20 lần. Trước khi tối ưu, phải kiểm tra cardinality và quy tắc temporal/as-of join.

### Cách giảm join skew khi kết quả join thực sự lớn

1. **Broadcast join:** bảng nhỏ, đủ RAM, nhất quán về snapshot/version được nhân bản tới worker phía dữ liệu lớn; không shuffle tất cả hàng lớn theo key.
2. **Salting phía lớn + replicate phía nhỏ có kiểm soát:** mỗi hàng phía lớn được gán đúng một salt; mỗi hàng tham chiếu cần thiết được nhân sang các salt đó để bảo toàn các cặp join.
3. **Adaptive skew join:** engine phát hiện shuffle partition lớn và chia nhỏ phạm vi xử lý có điều kiện; phải hiểu phiên bản engine và semantic join.
4. **Sort-merge join hoặc hash join có spill:** xử lý khi build-side không vừa RAM, nhưng không tự sửa fan-out.
5. **Pre-aggregate trước join:** chỉ khi phép toán và các điều kiện join cho phép, giảm số hàng trước bước nặng.

### Salting cho join không giống salting cho SUM

Với `SUM/COUNT`, mỗi event thường đi vào **một** salted partial rồi merge theo key. Với join, nếu cả hai phía đều được chia tùy ý theo các salt độc lập, nhiều cặp hợp lệ **không tìm thấy nhau**. Có thể phải replicate phía nhỏ tới mọi salt của khóa nóng hoặc dùng thuật toán chia cặp chuyên dụng.

Với `LEFT JOIN`, `NULL` và hàng không khớp cũng cần được giữ đúng; dùng salt/replication thiếu kiểm soát có thể sinh nhiều dòng `NULL` giả hoặc làm mất hàng bên trái.

## 13. Batch hữu hạn: chia nhỏ chunk không bằng chia nhỏ khóa

Trong batch, có thể chia source thành nhiều chunk theo file/range và đưa qua một task queue động. Worker rảnh sẽ nhận chunk tiếp theo, giúp cân bằng khi chi phí từng chunk lệch.

**Nhưng nếu sau đó vẫn dùng `groupBy(customerId)` trên một reducer duy nhất cho `c-00`, skew xuất hiện lại ở shuffle stage.** Phải phân biệt:

- **Input chunk imbalance:** số hàng/byte/chi phí giữa các task đọc nguồn.
- **Shuffle skew:** số hàng/byte giữa reducer partition.
- **Aggregate state skew:** CPU/memory khi cập nhật một nhóm rất nhiều lần.
- **Output skew:** một nhóm hoặc join key sinh nhiều dòng kết quả.

Các giải pháp khác nhau: dynamic scheduling giúp input chunks, local combiner giảm shuffle, salting hai cấp chia hot aggregate, broadcast/adaptive join giảm lệch join, spill hỗ trợ khi RAM không đủ.

### Khi một partition vẫn không vừa RAM

Không nên dùng `collect(toList())` toàn bộ partition hoặc tăng heap không giới hạn. Có thể dùng external sort, hash partition nhiều lượt, partial combine hoặc disk-backed state.

**Spill đổi chi phí bộ nhớ lấy I/O và độ phức tạp**; nó không tự làm partition đều hơn. Một task có nhiều spill thường trở thành straggler, vì vậy cần đo `spillBytes` cùng `rows/bytes` và thời gian.

## 14. Streaming: hot key gây lag và ảnh hưởng watermark

Một stream không kết thúc có thể có vài khách hàng hoặc thiết bị phát event nhiều hơn phần còn lại hàng nghìn lần. Khi keyed state được phân vùng theo `customerId`:

- Một task nhận phần lớn event, có thể tạo queue/lag tăng liên tục.
- Chỉ một key có state cập nhật liên tục, tác động checkpoint, state store, GC hoặc disk I/O.
- Nếu task chậm, tiến độ xử lý theo partition và watermark có thể bị ảnh hưởng tùy cơ chế engine.
- Dữ liệu tới trễ sau khi enrich/async lookup vẫn phải thuộc **cửa sổ theo event time**, không theo thời điểm hoàn tất tác vụ.

### Phân vùng theo khóa hay theo cửa sổ?

Một hệ thống có thể gán state theo `(customerId,windowStart)`. Nếu một khách rất nóng **trong cùng một cửa sổ**, chỉ thêm windowStart vào key không đảm bảo chia tải trong cửa sổ đó. Nếu phép `SUM/COUNT` append-only, có thể làm partial aggregation theo shard rồi finalize theo `(customerId,windowStart)`.

Nếu window có correction hoặc late events, cần hỗ trợ **retraction** ở cả shard cũ và mới, và phải phân biệt state đã dọn vì TTL với dữ liệu bị mất. Khi phân vùng lại, timer/watermark/checkpoint cần được chuyển hoặc dựng lại nhất quán.

### Backpressure và rate limiting

Hot key có thể làm tốc độ input vượt khả năng xử lý của một task. Không thể giữ queue vô hạn để “chờ khi rảnh”. Cần bounded queue, backpressure tới source, quota cho dependency và theo dõi lag theo partition/tenant/key.

Một pipeline phải phát đủ doanh thu không được âm thầm drop event nóng chỉ để giảm CPU; nếu có load shedding cho telemetry thì tỷ lệ bỏ và phạm vi phải được công bố theo hợp đồng.

## 15. Rescale và thay đổi chiến lược phân vùng

Trong hệ phân tán, tăng số worker hoặc số partition có thể cần **chuyển state** và tính lại routing. Nếu dùng:

```text
partition = hash(key) mod P
```

thì thay `P` có thể làm nhiều khóa đổi partition. Với stateful processing, không thể chỉ đổi biến `P` giữa chừng rồi để dữ liệu mới đến worker khác khi state cũ vẫn nằm ở worker trước.

Các điểm cần thiết kế:

1. **Routing epoch/version:** các event của cùng key trong một giai đoạn dùng cùng quy tắc.
2. **State migration/checkpoint:** chuyển before image, dedup state, counters, timers và version của key.
3. **In-flight events:** bảo đảm không vừa xử lý ở owner cũ vừa xử lý ở owner mới gây lặp/mất.
4. **Replay/offset:** nguồn có thể phát lại sau failover; consumer phải nhận diện event/partial đã áp dụng.
5. **Barrier hoặc giao thức chuyển giao:** thời điểm bắt đầu owner mới được commit cần được xác định.

Một số engine sử dụng hash partition, key groups hoặc cơ chế assignment chuyên biệt để hỗ trợ rescale. **Không tự suy** rằng mọi engine có cùng công thức `hash(key) mod workerCount`; ví dụ bài chỉ minh họa nguyên lý.

## 16. Retry, speculation và exactly-once khi có task lệch

Một task straggler có thể được retry hoặc chạy speculative attempt trên node khác. Nếu cả hai attempt đều hoàn thành cùng một phần dữ liệu, việc **cộng cả hai partial** vào `SUM` sẽ nhân đôi.

```mermaid
flowchart TD
    T["Task partition 7"] --> A["Attempt A: rất chậm"]
    T --> B["Attempt B: speculative copy"]
    A --> C{"Atomic commit / coordinator"}
    B --> C
    C -->|Chỉ 1 attempt hợp lệ| S[(Một partial được công nhận)]
    C -->|Attempt thua| X["Bỏ partial + cleanup"]
```

### Danh tính cho các bản partial

Một kết quả trung gian có thể mang:

```text
(jobId, sourceSnapshotId, taskId, attemptId, routingEpoch)
    → partialChecksum, inputCount, outputCount, SUM, COUNT
```

Coordinator phải chỉ chọn **một attempt hợp lệ** cho cùng `(jobId,taskId)` hoặc dùng cách commit tương đương; trạng thái checkpoint/sink cần nhất quán với lựa chọn.

**Không dùng `UPDATE total = total + delta` từ mọi attempt** rồi trông cậy vào việc hủy attempt thua: hủy không nhất thiết ngăn tác dụng phụ đã được ghi. Cần staging, transaction, compare-and-set hoặc idempotent commit.

### Speculation không luôn chữa được hot key

Nếu task chậm vì **cùng một partition có dữ liệu quá lớn**, bản speculative cũng nhận cùng lượng việc và thường chậm tương tự; chi phí toàn cụm có thể tăng gấp đôi. Speculation hữu ích hơn khi nguyên nhân chậm là node bị nghẽn/GC/disk/network nhất thời và task có thể tái chạy an toàn.

Không chạy speculative task có side effect không idempotent như tạo thanh toán, gửi email hoặc ghi dữ liệu bên ngoài khi chưa có giao thức kiểm soát.

## 17. Phân biệt top hot key, top partition và top expensive operation

Không chỉ báo “partition 2 chậm”. Cần biết **vì sao**:

| Dấu hiệu | Cách đo | Hướng điều tra |
|---|---|---|
| Khóa quá phổ biến | Frequency sketch/top K keys từ input mẫu | Hot key, khả năng local combine/salting |
| Partition quá nhiều bytes | `shuffleBytesByPartition` và max/median | Hash skew, codec, kích thước bản ghi |
| Task xử lý quá lâu | `processingTimeByTask`, CPU, GC | Thuật toán hoặc node chậm |
| Join đầu ra phình to | `joinedRows/inputRows`, matches per key | Cardinality/as-of join |
| Disk spill lớn | `spillBytesRead/Written`, spill count | RAM thiếu, partition lớn |
| Shuffle fetch chậm | Network latency, fetch wait, retransmits | Node/network locality/bandwidth |
| State checkpoint lớn | State bytes, checkpoint duration | Keyed state skew, TTL, compaction |
| Queue/lag tăng | Consumer lag và backlog theo partition | Tốc độ input vượt năng lực task |
| Retry tăng bất thường | Attempts per task, timeout/error | Node lỗi, quota downstream, speculation gây tải |

Một **khóa vừa nóng vừa tốn CPU** có thể gây nghẽn lớn hơn nhiều so với một khóa chỉ có tần suất cao nhưng aggregate cực rẻ. Nếu combiner đã giảm hàng triệu event thành vài partial, nút thắt có thể chuyển sang **đọc/parse nguồn** hoặc sink thay vì reduce.

## 18. Phân tích số liệu bằng tỷ lệ skew

Một số chỉ số hữu ích:

\[
\mathrm{loadSkewRatio}
=\frac{\max(\mathrm{rowsPerPartition})}
{\operatorname{median}(\mathrm{rowsPerPartition})}
\]

và:

\[
\mathrm{timeSkewRatio}
=\frac{\max(\mathrm{processingMsPerTask})}
{\operatorname{median}(\mathrm{processingMsPerTask})}.
\]

**Ví dụ:** với tải `[1,1,13,1]`, median bằng 1 và ratio = 13. Sau salting thành `[4,4,4,4]`, median bằng 4 và ratio = 1. Đây là chỉ số **tải theo số hàng**, không phải speedup đo được.

Không dùng ratio khi median bằng 0; nhiều partition rỗng khiến tỷ số không xác định hoặc vô hạn. Hãy đồng thời báo `nonEmptyPartitions`, p50/p95/p99, max, total rows/bytes và mức hoàn thành stage.

### Đo nhiều lát cắt

Đối với hệ phân tán, quan sát theo:

- **Mỗi stage:** đọc, map, shuffle, join, reduce, write.
- **Mỗi partition:** row count, bytes, hot keys, elapsed time.
- **Mỗi node/executor:** CPU, heap/GC, disk, network và slot đang dùng.
- **Mỗi key/tenant:** frequency, state size, request rate hoặc lag.
- **Mỗi lần retry/attempt:** số kết quả được công nhận, số bị bỏ và thời gian chạy trùng.

Chỉ phân tích tỷ lệ hot key trên **đầu vào trước filter** có thể sai: nếu 75% event `c-00` đều là `PENDING`, bước `filter(PAID)` có thể làm phân bố thực tế tại shuffle hoàn toàn khác. Đo đúng **ranh giới stage đang nghẽn**.

## 19. Chiến lược chọn giải pháp theo nguyên nhân

| Nguyên nhân chính | Giải pháp ưu tiên | Rủi ro / giới hạn |
|---|---|---|
| Nhiều event cùng key, chỉ cần `SUM/COUNT` | Local combiner, salting + merge hai cấp | Idempotency partial, thêm merge stage |
| Input chunk/file lớn lệch | Chia lại chunk, dynamic scheduling | Overhead, ranh giới record/offset |
| Nhiều khóa nhỏ phân bố chưa đều | Điều chỉnh partition count/routing | State migration, hash collision |
| Key hot cần thứ tự revision | Keyed owner, coalesce có điều kiện, state migration | Không split tùy ý nếu phá ordering |
| Join fan-out hoặc nhân bản reference | Chốt cardinality/as-of, broadcast/skew join | Cần xác minh join semantics, RAM |
| Hash table quá RAM | Partial/spill, external sort, partitioned join | I/O và cleanup, không tự chữa skew |
| Chậm do node/GC/disk | Cân bằng node, đổi scheduling, retry có kiểm soát | Retry/speculation có thể tăng chi phí |
| Downstream quota làm một task nghẽn | Rate limit, bounded in-flight, backpressure | Không drop giao dịch cần đối soát |
| Session/window state nóng | Thiết kế keyed state/window, adaptive split khi hợp lệ | Timer/late events và consistency |

**Thứ tự ưu tiên hợp lý:** xác nhận phép toán đúng → đo bottleneck theo stage → giảm công việc không cần thiết → chọn chiến lược phân vùng/cấu trúc state → kiểm chứng kết quả → benchmark end-to-end. Không bắt đầu bằng “tăng partition” nếu hot key vẫn phải chạy ở một nơi.

## 20. Bộ kiểm thử cho skew và tối ưu hóa

| Ca kiểm thử | Điều kiện | Kết quả cần đạt |
|---|---|---|
| Input rỗng | Không có event | Không tạo nhóm giả |
| Một khóa duy nhất | Toàn bộ N event có cùng key | Hash skew rõ; salting + merge cho cùng SUM/COUNT |
| Khóa phân bố đều | Nhiều key với tần suất tương tự | Không thêm overhead salting vô ích |
| Tỷ lệ hot key tăng | 10%, 50%, 90% | Đo max partition load, thời gian và memory |
| Duplicate `eventId` | Một event xuất hiện hai lần | Dedup/idempotency trước khi cộng |
| Các event cùng khóa tại nhiều shard | Salt deterministic | Partial merge đúng khóa gốc |
| Đổi số shard | 2, 4, 8 | Kết quả cuối không đổi khi chuyển theo job mới |
| Thay input order | Shuffle sự kiện trong snapshot | `SUM/COUNT` chính xác như oracle |
| Record amount sai scale | `10.1` hoặc null | Reject/fail theo hợp đồng, không cộng im lặng |
| Đổi worker/partition count | 1, 4, 8 | Kết quả theo customer không thay |
| `COUNT(DISTINCT)` xuyên shard | Cùng ID ở nhiều shard | Không cộng distinct count sai |
| Chỉnh `eventTime` / customerId | Revision chuyển khóa nhóm/window | Rút old, thêm new, giữ version |
| Join một-nhiều | Nhiều reference cùng khóa | Output đúng cardinality hoặc fail thiết kế |
| Spill partition hot | RAM không đủ | Không OOM/không mất record, có quota disk |
| Attempt speculative | Hai attempt của một task | Chỉ một partial được commit |
| Worker crash khi rescale | Routing epoch thay đổi | Không mất hoặc nhân đôi state/event |
| Watermark và late data | EventTime cũ sau publish | Policy update/retraction/backfill đúng |
| Queue quá tải | Producer nhanh hơn reducer | Backpressure có giới hạn, không ăn RAM vô hạn |
| Một node có GC rất cao | Cùng partition chạy trên node khác | Phân biệt node straggler và dữ liệu skew |

### Bất biến dữ liệu

Khi các payment đã được validation/dedup và chỉ `PAID` đóng góp đúng một lần:

\[
\sum_p\mathrm{partitionRowCount}[p]=
\mathrm{numberOfEligiblePayments}.
\]

\[
\sum_k\mathrm{groupCount}[k]=
\mathrm{numberOfEligiblePayments}.
\]

\[
\sum_k\mathrm{groupSum}[k]=
\sum_{\mathrm{eligible}\ e}\mathrm{amount}(e).
\]

Trong ví dụ: `4+4+4+4=16`, `12+1+1+1+1=16` và tổng tiền `152.00 USD`. Với dữ liệu có reject/duplicate/retraction, các phương trình phải biểu diễn **đúng trạng thái ở từng stage** thay vì so thô message count với payment count.

### Property-based test

Sinh nhiều event có distribution Zipf-like hoặc cố tình tạo một hot key, rồi thử nhiều cách:

```text
baseline = directAggregate(allEligibleEvents)
naive    = merge(hashPartitionAggregate(...))
salted   = mergeByOriginalKey(saltedPartialAggregate(...))

assert baseline == naive == salted
```

Đổi thứ tự dữ liệu, kích thước chunk, số shard và số worker; giữ cùng business rules. Ngoài group equality, so event coverage/ID và thử replay có chủ đích để phát hiện double-count.

## 21. Bài tập vận dụng

**Bài 1 — Tính phân bố theo hash.** Có 100.000 thanh toán, trong đó 70.000 thuộc `c-hot`. Chia vào 16 reducer theo `hash(customerId)`. Giải thích vì sao một reducer phải nhận ít nhất 70.000 hàng và tại sao tăng lên 64 reducer chưa chắc cải thiện nút thắt này.

**Bài 2 — Chạy Java 17.** Chạy `DistributedSkewExample`, thay 12 payment hot thành 120. Thêm id duy nhất và amount `10.00`; so partition loads cho hash và salt. Tính lại SUM/COUNT khách nóng và kiểm chứng với `direct()`. Thử `SALT_SHARDS=2`, `4` và `8`, đồng thời thay `WORKERS` phù hợp.

**Bài 3 — Combiner.** Một triệu payment của `c-hot` nằm trên 10 source partition; mỗi partition giữ 100.000 payment. Nếu dùng `SUM/COUNT`, so số bản ghi phải shuffle khi gửi từng payment với khi local combine trước. Nêu giả định về input hợp lệ, idempotency và giới hạn size của local map.

**Bài 4 — AVG và COUNT(DISTINCT).** Chia doanh thu theo khách thành bốn shard. Thiết kế partial `(sum,count)` để tính AVG chính xác theo quy tắc rounding. Sau đó giải thích vì sao cộng `COUNT(DISTINCT productId)` từ bốn shard có thể sai nếu một productId xuất hiện ở nhiều shard.

**Bài 5 — Skew join.** Một khách có 5.000 order và 10 bản ghi profile lịch sử cùng khóa. Join naive tạo bao nhiêu cặp? Nếu báo cáo cần profile tại thời điểm order, hãy thêm điều kiện as-of join trước khi cân nhắc broadcast hay salting.

**Bài 6 — Streaming state và correction.** Một `customerId` phát 20.000 event/giây, bao gồm `UPSERT/DELETE` cùng `paymentId`. Thiết kế tầng state theo payment ID và tầng aggregate partial theo `(customerId,windowStart,salt)`. Chứng minh cách replay version cũ không làm tăng tổng và cách sửa eventTime chuyển đóng góp sang cửa sổ khác.

**Bài 7 — Rescale.** Một job tăng từ 4 lên 8 worker khi source còn đang phát event. Vẽ sơ đồ chuyển keyed state, routing epoch, checkpoint và xử lý in-flight events. Nếu cập nhật `P` trước khi chuyển state, có thể xảy ra sai lệch gì?

**Bài 8 — Speculative task.** Một shuffle partition mất 120 giây; sau 60 giây engine tạo thêm attempt B. Cả A và B phát partial `sum=100,count=3`. Hãy thiết kế `taskId/attemptId` và commit coordinator sao cho chỉ một partial được nhận; nêu vì sao speculation có thể không giúp nếu dữ liệu thật sự quá lớn.

**Bài 9 — Chẩn đoán.** Ba partition có số hàng `[10.000,10.500,9.800]` nhưng task thứ hai chậm gấp 20 lần. Hãy chỉ ra metric CPU, disk, GC, remote wait, join fan-out và queue wait cần đo để không vội kết luận đây là data skew.

**Bài 10 — Đối soát.** Một batch có 10.000 bản ghi nguồn, gồm 200 lỗi validation, 300 duplicate sau validation, 1.000 `PENDING` còn lại và các `PAID` hợp lệ. Hãy viết công thức số lượng sau validation/dedup/filter rồi so `sum(groupCount)` của bản hash và bản salted. Nếu có một task được retry hai lần, mô tả cách không cộng thêm partial trùng.

### Ghi nhớ

**Khóa nóng, dữ liệu lệch và mất cân bằng tải khiến một vài partition quyết định thời gian hoàn tất cả pipeline phân tán.** Hash theo khóa giúp gom dữ liệu cùng nhóm nhưng không tự chia nhỏ một khóa quá phổ biến. Hãy đo tần suất key, byte shuffle, số hàng join, state/spill và tail latency trước khi thay chiến lược. Local combiner giảm dữ liệu mạng; salting + merge hai cấp có thể san tải cho phép tổng hợp phân rã được, nhưng không được phá thứ tự CDC, dedup, session window hoặc ngữ nghĩa join. Mọi tối ưu phải giữ đúng record coverage, idempotency, checkpoint và kết quả `SUM/COUNT` có thể đối soát với nguồn.
