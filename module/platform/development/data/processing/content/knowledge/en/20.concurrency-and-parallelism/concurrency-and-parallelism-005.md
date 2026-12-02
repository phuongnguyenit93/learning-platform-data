# Tránh cuộc đua khi cập nhật bộ tích lũy dùng chung

> **Chương:** Đồng thời và song song  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **race condition**, **data race** và **lost update** khi nhiều worker cập nhật cùng một accumulator.
2. Phân biệt **atomicity, visibility, happens-before, tính xác định và idempotency**; hiểu vì sao `volatile` không biến `count++` thành một phép tăng nguyên tử.
3. Nhận diện nguy cơ của `HashMap`, `ArrayList`, mutable holder và lambda có side effect khi dùng `parallelStream`.
4. So sánh **worker-local state rồi merge**, **parallel collector**, **ConcurrentHashMap.merge/compute**, **synchronized/Lock** và **AtomicLong/LongAdder**.
5. Viết ví dụ **Java 17** chứng minh một lost update có kiểm soát và tính đúng một báo cáo từ ba chiến lược an toàn.
6. Xác định ranh giới nguyên tử cho **count+sum**, **dedup+aggregate**, **UPDATE chuyển nhóm** và **checkpoint+sink**.
7. Phân tích **hot key, contention, phân hoạch, bộ nhớ, backpressure và replay** trong batch, streaming và xử lý phân tán.
8. Kiểm thử việc tăng số worker/đổi chunk size, kiểm tra bất biến và đối soát kết quả theo khóa.

## 2. Bài toán: song song hóa tổng tiền đã thu

Pipeline nhận các sự kiện `CAPTURED` đã được validate, cùng đơn vị **VND**, mỗi `eventId` tương ứng **một giao dịch phân biệt**. Cần tính số giao dịch và tổng tiền theo `accountId`.

| eventId | accountId | amountVnd |
| --- | --- | ---: |
| E01 | A | 100000 |
| E02 | B | 70000 |
| E03 | A | 50000 |
| E04 | B | 40000 |
| E05 | A | 30000 |
| E06 | B | 10000 |
| E07 | A | 20000 |
| E08 | B | 5000 |

Kết quả **đúng** của cùng tập dữ liệu:

| Tài khoản | count | totalVnd |
| --- | ---: | ---: |
| A | 4 | 200000 |
| B | 4 | 125000 |
| **Tổng** | **8** | **325000** |

Dùng một vòng lặp tuần tự, ta có thể cập nhật từng tổng theo khóa. Nhưng khi tăng từ một thread lên nhiều thread và cho chúng **cùng sửa một `HashMap<String,MutableSummary>`**, kết quả có thể thiếu tiền dù mọi event đã được đọc đủ và chương trình không ném exception.

**Bất biến nghiệp vụ:** tăng số luồng, đổi thứ tự xử lý hoặc chia input thành các chunk khác nhau **không được thay đổi count/sum**, khi input, hợp đồng, trạng thái khởi đầu và phiên bản quy tắc giống nhau.

Lưu ý: ví dụ tập trung vào race khi aggregate **sau validation/dedup**. Trong nguồn có giao nhận at-least-once, phải thêm cơ chế dedup/replay riêng; dùng concurrent map không tự chống cộng lại một sự kiện bị gửi hai lần.

## 3. Lost update: một dòng Java không đồng nghĩa một thao tác nguyên tử

### 3.1. Hai luồng cùng đọc rồi ghi đè

Giả sử tổng hiện tại của A là 100000 VND. Hai worker nhận thêm:

- Worker 1: +50000 VND.
- Worker 2: +30000 VND.

Mã dễ viết:

~~~java
totalVnd += amountVnd;
~~~

Nhưng thực chất nó gồm các bước **đọc giá trị cũ, cộng và ghi giá trị mới**. Một lịch xen kẽ có thể là:

| Bước | Worker 1 | Worker 2 | Giá trị chung |
| ---: | --- | --- | ---: |
| 1 | Đọc 100000 | | 100000 |
| 2 | | Đọc 100000 | 100000 |
| 3 | Tính 150000 | | 100000 |
| 4 | | Tính 130000 | 100000 |
| 5 | Ghi 150000 | | 150000 |
| 6 | | Ghi 130000 | **130000** |

Tổng đúng là **180000**, nhưng kết quả còn **130000**. Nếu hai lần ghi xảy ra theo thứ tự ngược lại, kết quả có thể là 150000. Đây là **lost update**, không phải lỗi làm tròn hay thiếu dữ liệu nguồn.

`count++`, `sum += x` và chuỗi `map.get(key)` → tính mới → `map.put(key,newValue)` cũng có cùng vấn đề khi nhiều thread cùng thao tác trên một state không được đồng bộ đúng phạm vi.

### 3.2. Race condition và data race

- **Race condition:** tính đúng phụ thuộc vào timing/thứ tự xen kẽ của các hành động cạnh tranh; có thể xảy ra trong bộ nhớ JVM, transaction database hoặc workflow phân tán.
- **Data race:** các luồng truy cập xung đột tới cùng một vùng bộ nhớ, ít nhất một truy cập ghi, mà không có quan hệ đồng bộ/happens-before phù hợp theo Java Memory Model.
- **Lost update:** một biểu hiện cụ thể, khi một ghi đè mất hiệu ứng của ghi khác.
- **Check-then-act race:** hai luồng cùng thấy một điều kiện còn đúng rồi cùng hành động, ví dụ cùng kiểm tra một eventId chưa được xử lý.

Ngay cả nếu mỗi phép đọc/ghi riêng lẻ có vẻ “nhanh”, một nghiệp vụ gồm **nhiều thao tác** vẫn có thể không nguyên tử.

### 3.3. HashMap chung và đối tượng mutable cùng gặp rủi ro

Phản ví dụ:

~~~java
// Giả sử totals và payments đã được khai báo.
Map<String, Long> totals = new HashMap<>();

payments.parallelStream().forEach(payment -> {
    long old = totals.getOrDefault(
        payment.accountId(), 0L
    );
    totals.put(
        payment.accountId(),
        Math.addExact(old, payment.amountVnd())
    );
});
~~~

Có hai vấn đề:

1. `HashMap` thông thường **không thread-safe cho việc sửa đồng thời**.
2. Chuỗi `get–add–put` **không nguyên tử**, nên có thể mất cập nhật cả khi việc đọc và ghi đơn lẻ được bọc đồng bộ một cách chưa đủ.

Không cần có `ConcurrentModificationException` mới chứng minh sai: lỗi có thể chỉ thể hiện qua **số tiền đầu ra không đúng**. Iterator fail-fast không phải cơ chế bảo đảm thread safety.

Nếu map chứa `MutableSummary` với `count` và `sum` có thể thay đổi, ngay cả việc đổi map thành `ConcurrentHashMap` **chưa bảo vệ những trường mutable bên trong value** khi các luồng cùng nhận về một object rồi sửa nó.

## 4. Atomicity, visibility, ordering và idempotency

### 4.1. Atomicity: một thao tác không bị chen vào giữa

**Atomicity** phải được hiểu theo **phạm vi**:

- `AtomicLong.incrementAndGet()` nguyên tử với **một biến đếm**.
- `ConcurrentHashMap.merge(key,value,fn)` nguyên tử ở phạm vi **cập nhật một key** theo hợp đồng của map.
- Một đoạn `synchronized` nguyên tử với các luồng **cùng tuân thủ lock/monitor đó**.
- Hai phép merge cho **hai key** khác nhau không mặc nhiên tạo một transaction chung.
- Đánh dấu event đã xử lý trong set rồi cập nhật tổng ở map khác cũng không tự nguyên tử.

Ví dụ:

~~~java
count.incrementAndGet();
sum.addAndGet(amount);
~~~

Đây là hai thao tác riêng. Một thread khác có thể đọc `count` mới và `sum` cũ. Để xuất một snapshot nhất quán của cặp **(count,sum)**, cần một state object có phiên bản và cập nhật/đọc nguyên tử phù hợp, lock hoặc commit/snapshot protocol.

### 4.2. `volatile` giải quyết visibility, không giải quyết read-modify-write

~~~java
final class WrongFix {
    private volatile long totalVnd;

    void add(long amount) {
        totalVnd += amount; // VẪN có thể lost update
    }
}
~~~

`volatile` giúp quy định visibility/ordering của các lần đọc/ghi trường đó, nhưng **không gom** chuỗi đọc–cộng–ghi thành một thao tác nguyên tử. Nó phù hợp với một số trạng thái đơn giản như cờ dừng, không đủ để cập nhật tổng từ nhiều luồng.

### 4.3. Happens-before cho phép publish kết quả đã hoàn tất

Java cung cấp quan hệ đồng bộ qua `synchronized`, `Lock`, các lớp atomic/concurrent và task completion. Ví dụ, sau khi gọi `Future.get()` và task hoàn thành, main thread có thể đọc **map kết quả riêng** mà worker tạo ra và đã publish qua `Future`.

Tuy nhiên, việc main thread đợi tất cả `Future` **không sửa lại những lost updates đã xảy ra** nếu trước đó các worker cùng sửa một shared `HashMap` không đồng bộ.

**Happens-before** giữa điểm hoàn tất và reader không thay thế **atomicity trong lúc cập nhật**.

### 4.4. Determinism và idempotency là hai thuộc tính khác nhau

- **Determinism:** cùng tập input hợp lệ, hợp đồng và snapshot/rule version, cho cùng **kết quả logic**, không phụ thuộc scheduler trong phạm vi phép tính được phép hoán đổi/kết hợp.
- **Idempotency:** cùng một event/change được giao lại nhưng **hiệu ứng nghiệp vụ** không cộng lại lần thứ hai.

Một `ConcurrentHashMap` hoàn toàn thread-safe vẫn có thể cộng hai lần E01 nếu nguồn gửi **E01 hai lần**. Một pipeline dedup theo eventId vẫn có thể mất tiền khi crash sau khi ghi marker dedup nhưng trước khi cập nhật aggregate.

## 5. Các điểm dễ có race trong pipeline DATA_PROCESSING

| Công đoạn | Cách làm rủi ro | Hệ quả |
| --- | --- | --- |
| Global count/sum | Nhiều luồng gọi `count++`, `total += x` | Lost update |
| Group-by theo key | Shared `HashMap<Key,MutableSummary>` | Sai tổng, thao tác map cạnh tranh |
| Dedup | `contains(id)` rồi `add(id)` rồi cộng | Hai worker cùng nhận một ID |
| Exact distinct | Shared `HashSet` không đồng bộ | Sai số lượng, dữ liệu state sai |
| Top-K | Nhiều luồng sửa chung một `PriorityQueue` | Mất ứng viên, heap không hợp lệ |
| Join | Hai nhánh thêm/xóa state chờ theo khóa | Missed match hoặc double match |
| Window | Update cùng keyed state khi timer evict | Mất update hoặc tái tạo state sai |
| UPDATE/DELETE | Rút ở group cũ và thêm group mới tách transaction | Chỉ cập nhật nửa nghiệp vụ |
| Sink | Nhiều writer ghi cùng key thiếu version | Stale result ghi đè |
| Checkpoint | Commit offset trước khi state/sink hoàn tất | Mất event sau restart |

**Thread safety của từng container là điều kiện chưa đủ** cho một workflow có nhiều state, source offset và sink. Phải xác định đúng **ranh giới được phép quan sát/commit**.

## 6. Nguyên tắc ưu tiên: không chia sẻ mutable accumulator nếu tránh được

Nếu phép tổng hợp có thể phân rã thành các kết quả cục bộ rồi hợp nhất, thường nên dùng thiết kế:

~~~mermaid
flowchart TB
    S["Nguồn đã validate / dedup"] --> P["Chia chunk hoặc partition"]
    P --> A["Worker A: local Map"]
    P --> B["Worker B: local Map"]
    P --> C["Worker C: local Map"]
    A --> M["Merge partial accumulators"]
    B --> M
    C --> M
    M --> V["Đối soát count/sum theo key"]
    V --> O["Publish output đã kiểm chứng"]
~~~

Lý do:

1. Mỗi worker chỉ cập nhật **map cục bộ của riêng mình**.
2. Không có shared-mutable-state contention giữa các worker trong lúc tính partial summary.
3. Bộ điều phối đợi task hoàn tất rồi merge tuần tự, hoặc dùng một combiner thuần có tính kết hợp.
4. Result theo một khóa có thể được xây từ **tổng các partial results**, không dựa vào thứ tự scheduling.

Với trạng thái `Summary(count,sum)`, phép combine đúng là:

\[
(c_1,s_1)\oplus(c_2,s_2)
=(c_1+c_2,\;s_1+s_2).
\]

Phần tử đơn vị là `(0,0)`. Trên `long`, phép cộng cần phát hiện overflow. Với tiền có phần thập phân, dùng kiểu/scale chính xác phù hợp; không coi `double` là lựa chọn mặc định cho tiền.

**Đánh đổi:** worker-local map có thể cần \(P\times K\) state khi P worker đều thấy K khóa. Số worker lớn hoặc số khóa rất lớn có thể làm tăng peak heap/GC; khi đó cần partitioning, spill, external aggregation hoặc state backend.

## 7. Java 17: một race có kiểm soát và ba giải pháp đúng

### 7.1. Phạm vi demo

Đoạn mã Java 17 dưới đây **độc lập và có thể biên dịch** với một tệp `SafeAccumulatorExample.java`. Nó:

- Dùng `CyclicBarrier` buộc hai task **cùng đọc count=0** trước khi ghi để minh họa lost update **theo lịch được kiểm soát**, không dựa vào may rủi.
- Tính cùng dữ liệu theo ba cách: **local map + merge sau Future.get**, **parallel collector có combiner đúng**, **ConcurrentHashMap.merge theo key**.
- Kiểm tra cả ba kết quả bằng `Map.equals` và in output đã sắp theo khóa.
- Không kết nối broker/sink, không mô phỏng UPDATE/DELETE hay exactly-once across crash. Dữ liệu đã được xem là **hợp lệ và phân biệt eventId**.

### 7.2. Code đầy đủ

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class SafeAccumulatorExample {

    record Payment(String eventId, String accountId, long amountVnd) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || amountVnd <= 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
        }
    }

    record Summary(long count, long totalVnd) {

        static Summary one(Payment payment) {
            return new Summary(1L, payment.amountVnd());
        }

        static Summary combine(Summary a, Summary b) {
            return new Summary(
                Math.addExact(a.count(), b.count()),
                Math.addExact(a.totalVnd(), b.totalVnd())
            );
        }
    }

    // Demo có CHỦ ĐÍCH gây lost update.
    static long forcedLostUpdate() throws Exception {
        class UnsafeCounter { long value = 0L; }

        UnsafeCounter counter = new UnsafeCounter();
        CyclicBarrier bothHaveRead = new CyclicBarrier(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Callable<Void> increment = () -> {
                long before = counter.value; // cả hai đọc 0
                bothHaveRead.await();         // đợi nhau đọc
                counter.value = before + 1L; // cả hai ghi 1
                return null;
            };

            Future<Void> a = pool.submit(increment);
            Future<Void> b = pool.submit(increment);
            a.get();
            b.get();
            return counter.value;
        } finally {
            pool.shutdownNow();
        }
    }

    static Map<String, Summary> summarizeLocal(
        List<Payment> chunk
    ) {
        Map<String, Summary> local = new HashMap<>();
        for (Payment payment : chunk) {
            local.merge(
                payment.accountId(),
                Summary.one(payment),
                Summary::combine
            );
        }
        return local;
    }

    // Các task chỉ sửa map cục bộ, main thread merge sau get().
    static Map<String, Summary> withLocalMerge(
        List<Payment> source
    ) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            List<Future<Map<String, Summary>>> futures =
                new ArrayList<>();

            final int chunkSize = 2;
            for (int from = 0; from < source.size();
                    from += chunkSize) {
                int to = Math.min(from + chunkSize, source.size());
                List<Payment> chunk = source.subList(from, to);

                futures.add(
                    pool.submit(() -> summarizeLocal(chunk))
                );
            }

            Map<String, Summary> merged = new HashMap<>();

            for (Future<Map<String, Summary>> future : futures) {
                // get() đợi worker hoàn tất.
                for (var entry : future.get().entrySet()) {
                    merged.merge(
                        entry.getKey(),
                        entry.getValue(),
                        Summary::combine
                    );
                }
            }

            return Map.copyOf(merged);
        } finally {
            pool.shutdownNow();
        }
    }

    // Collector tạo partial results và combine đúng phép tính.
    static Map<String, Summary> withParallelCollector(
        List<Payment> source
    ) {
        return source.parallelStream().collect(
            Collectors.toMap(
                Payment::accountId,
                Summary::one,
                Summary::combine
            )
        );
    }

    // Shared map nhưng cập nhật atomic theo key.
    static Map<String, Summary> withConcurrentMerge(
        List<Payment> source
    ) {
        ConcurrentMap<String, Summary> shared =
            new ConcurrentHashMap<>();

        source.parallelStream().forEach(payment ->
            shared.merge(
                payment.accountId(),
                Summary.one(payment),
                Summary::combine
            )
        );

        // Copy sau khi stream đã kết thúc, không có writer.
        return Map.copyOf(shared);
    }

    static void printTotals(Map<String, Summary> results) {
        results.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "%s count=%d totalVnd=%d%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().totalVnd()
            ));

        Summary grand = results.values().stream().reduce(
            new Summary(0L, 0L),
            Summary::combine
        );
        System.out.printf(
            "count=%d totalVnd=%d%n",
            grand.count(), grand.totalVnd()
        );
    }

    public static void main(String[] args) throws Exception {
        long lost = forcedLostUpdate();
        if (lost != 1L) {
            throw new AssertionError(
                "Lost-update demo changed"
            );
        }
        System.out.println(
            "forcedLostUpdate=" + lost + "; correctCount=2"
        );

        List<Payment> source = List.of(
            new Payment("E01", "A", 100_000L),
            new Payment("E02", "B", 70_000L),
            new Payment("E03", "A", 50_000L),
            new Payment("E04", "B", 40_000L),
            new Payment("E05", "A", 30_000L),
            new Payment("E06", "B", 10_000L),
            new Payment("E07", "A", 20_000L),
            new Payment("E08", "B", 5_000L)
        );

        Map<String, Summary> expected = Map.of(
            "A", new Summary(4L, 200_000L),
            "B", new Summary(4L, 125_000L)
        );

        Map<String, Summary> local =
            withLocalMerge(source);
        Map<String, Summary> collector =
            withParallelCollector(source);
        Map<String, Summary> concurrent =
            withConcurrentMerge(source);

        if (!expected.equals(local)
                || !expected.equals(collector)
                || !expected.equals(concurrent)) {
            throw new AssertionError("Aggregation mismatch");
        }

        printTotals(local);
        System.out.println(
            "localMerge=PASS parallelCollector=PASS"
            + " concurrentMerge=PASS"
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Kết quả dự kiến:

~~~text
forcedLostUpdate=1; correctCount=2
A count=4 totalVnd=200000
B count=4 totalVnd=125000
count=8 totalVnd=325000
localMerge=PASS parallelCollector=PASS concurrentMerge=PASS
RECONCILIATION=PASS
~~~

### 7.3. Tại sao lost update xảy ra chắc chắn trong demo?

`CyclicBarrier` chỉ dùng để **điều phối thí nghiệm**: cả hai task phải đọc `counter.value=0` xong mới được đi tới lệnh gán. Do đó mỗi task ghi cùng giá trị `1`. Hai task hoàn thành nhưng đếm còn **1**, cho thấy lỗi read-modify-write không nguyên tử.

Nếu thay `counter.value` bằng `volatile long` nhưng vẫn giữ cả chuỗi **đọc riêng → barrier → ghi riêng**, vẫn có thể mất cập nhật; visibility không biến phép toán nhiều bước thành atomic.

### 7.4. Tại sao local merge an toàn?

- Mỗi task tạo `HashMap` của riêng mình; không worker khác sửa map đó.
- `source` là list không sửa, `Payment` và `Summary` là `record` bất biến.
- `Future.get()` đợi task hoàn tất và publish kết quả để thread chính sử dụng.
- Thread chính là luồng duy nhất sửa map `merged`; ở đây dùng `HashMap.merge` là hợp lệ.
- `Summary::combine` có phép cộng đúng count/sum; `Math.addExact` phát hiện overflow.
- `Map.copyOf` được gọi sau khi merge hoàn tất; nó không phải checkpoint bền vững.

### 7.5. Tại sao parallel collector phù hợp?

`Collectors.toMap` có value mapper và **merge function**. Khi worker hoặc framework kết hợp partial maps, hai summary cùng key được cộng đúng từng trường. Với phép toán kết hợp, kết quả không phụ thuộc cách phân nhóm; không cần chia sẻ mutable accumulator trực tiếp qua lambda `forEach`.

**Lưu ý:** `parallelStream()` với tập nhỏ không nhất thiết nhanh hơn `stream()`; mã mẫu dùng nó để giải thích ngữ nghĩa. Parallel collector không cung cấp watermark/checkpoint/distributed state và cũng không tự dedup giao nhận lặp.

### 7.6. Tại sao concurrent merge an toàn?

`ConcurrentHashMap.merge` bảo vệ **cập nhật của một key** theo thread-safe contract. `Summary` bất biến nên không có thread nào thay từng trường trong object đã lưu.

Điều cần nhớ:

- Atomic per-key **không phải** transaction nhiều key/map.
- Merge function nên **thuần, ngắn, không side effect**; tránh gọi HTTP hoặc ghi sink bên trong.
- `Map.copyOf(shared)` chỉ được gọi **sau** khi terminal operation của parallel stream hoàn tất; một phép duyệt trong lúc writer còn chạy không là snapshot nhất quán toàn cục.
- Không thể suy ra exactly-once end-to-end từ một concurrent container.

## 8. Chọn công cụ đồng bộ theo phạm vi cần bảo vệ

| Cơ chế | Phù hợp khi | Không tự bảo đảm |
| --- | --- | --- |
| `synchronized` | Một critical section đơn giản, cùng monitor | Không atomic giữa nhiều dịch vụ/sink |
| `ReentrantLock` | Lock có try/finally, timeout, chính sách riêng | Không tự ngăn deadlock khi lấy nhiều lock |
| `AtomicLong` | Một count/sum cập nhật nguyên tử | Không cho snapshot atomic của hai trường |
| `LongAdder` | Metric contention cao, không đòi đọc tức thời chính xác tuyệt đối trong lúc cập nhật | `sum()` không atomic khi writer còn chạy |
| `ConcurrentHashMap.merge` | Atomic update tại mỗi key | Không atomic multi-key hoặc dedup+sum |
| `AtomicReference<Summary>` | CAS nguyên tử cho một object bất biến | Có thể retry lambda; không cập nhật sink cùng lúc |
| Local accumulators | Batch có combiner đúng, tránh shared state | Tốn local memory và merge |
| Keyed single-writer state | Streaming operator có owner theo key | Cần checkpoint, rebalance, output idempotent |

### 8.1. `synchronized`: cặp count+sum được bảo vệ cùng lúc

~~~java
final class LockedTotals {
    private long count;
    private long totalVnd;

    synchronized void accept(long amountVnd) {
        long newCount = Math.addExact(count, 1L);
        long newTotal = Math.addExact(totalVnd, amountVnd);
        count = newCount;
        totalVnd = newTotal;
    }

    synchronized String snapshot() {
        return "count=" + count + ", totalVnd=" + totalVnd;
    }
}
~~~

`accept` và `snapshot` dùng **cùng monitor**, vì vậy reader không quan sát cặp trường ở giữa hai lần gán. Nhưng một **global lock** dùng cho mọi tài khoản có thể trở thành bottleneck khi tăng worker; cân nhắc shard/key locks hoặc local combine nếu phù hợp.

Không giữ lock quá lâu để gọi network/database, trừ khi đặc tả thực sự yêu cầu và đã chấp nhận rủi ro latency/deadlock.

### 8.2. `AtomicLong` và tràn số

~~~java
java.util.concurrent.atomic.AtomicLong total =
    new java.util.concurrent.atomic.AtomicLong();

total.updateAndGet(
    old -> Math.addExact(old, amountVnd)
);
~~~

Đoạn minh họa giả định `amountVnd` hợp lệ. Lambda trong `updateAndGet` có thể bị gọi lại khi compare-and-set bị cạnh tranh: **không đặt side effect trong lambda**. `Math.addExact` giúp phát hiện overflow; `addAndGet` nguyên tử nhưng không tự báo tràn số học.

Hai atomic riêng cho count/sum vẫn không cho snapshot nhất quán của **cặp** trong lúc writer hoạt động. Có thể dùng immutable `Summary` và một atomic reference hoặc keyed lock khi cần.

### 8.3. `LongAdder` là công cụ throughput, không phải transaction

`LongAdder` thích hợp cho các bộ đếm với contention cao. Song `sum()` được gọi **trong lúc các luồng đang update** không phải snapshot atomic tuyệt đối; hai adder riêng càng không phải cặp count/sum cùng version.

Nó cũng không dedup event và không lưu bền vững sau crash. Với KPI tiền cần audit, dùng nó chỉ khi đã định nghĩa rõ điểm quiescence/snapshot hoặc có protocol kiểm chứng và ghi bền vững thích hợp.

### 8.4. `ConcurrentHashMap.compute` và value bất biến

~~~java
ConcurrentHashMap<String, Summary> totals =
    new ConcurrentHashMap<>();

totals.compute(payment.accountId(), (key, previous) -> {
    Summary old = previous == null
        ? new Summary(0L, 0L) : previous;

    return new Summary(
        Math.addExact(old.count(), 1L),
        Math.addExact(old.totalVnd(), payment.amountVnd())
    );
});
~~~

Đây là đoạn minh họa trong phạm vi đã có `Payment` và `Summary`, không phải chương trình độc lập. `compute` của **ConcurrentHashMap** bảo vệ cập nhật tại một key. Hàm mapping cần ngắn, không sửa thêm key khác và không gọi dịch vụ ngoài; kết quả count+sum là **một value object bất biến**.

Nếu UPDATE chuyển tiền từ tài khoản A sang B, hai lần `compute` riêng **không** tạo một transaction atomic cho hai account.


## 9. Java Stream API: collector đúng tốt hơn side effect vào map chung

### 9.1. `parallelStream` không làm một lambda tùy ý trở nên thread-safe

Một cách viết dễ sai:

~~~java
// Phản ví dụ: payments là dữ liệu có kiểu đã validate.
Map<String, Long> sums = new HashMap<>();

payments.parallelStream().forEach(payment -> {
    long before = sums.getOrDefault(
        payment.accountId(), 0L
    );
    sums.put(
        payment.accountId(),
        Math.addExact(before, payment.amountVnd())
    );
});
~~~

Các lời gọi `getOrDefault` và `put` có thể xen kẽ; map cũng không thread-safe cho shared writes. Đổi thành `ConcurrentHashMap` nhưng vẫn giữ **`get` rồi `put` riêng** chưa sửa được lost update. Phải dùng **`merge/compute` atomically trên cùng key** hoặc bỏ shared map bằng collector/local state.

### 9.2. `Collections.synchronizedMap` có giới hạn

Một synchronized wrapper có thể làm **từng method** của map được đồng bộ, nhưng chuỗi gồm **nhiều lời gọi** vẫn có thể bị chen ngang:

~~~java
Map<String, Long> sums =
    java.util.Collections.synchronizedMap(
        new HashMap<>()
    );

// VẪN KHÔNG đủ khi nhiều thread dùng cùng sums:
long old = sums.getOrDefault(account, 0L);
sums.put(account, old + amount);
~~~

Nếu cần dùng wrapper, phải đồng bộ cả critical section trên **đúng monitor của wrapper**:

~~~java
synchronized (sums) {
    long old = sums.getOrDefault(account, 0L);
    sums.put(account, Math.addExact(old, amount));
}
~~~

Đây là đoạn minh họa có `account` và `amount` hợp lệ. Kiểu lock toàn map sẽ serialize mọi key, kể cả A và B độc lập. Với yêu cầu throughput cao, cân nhắc `ConcurrentHashMap.merge` hoặc worker-local maps.

### 9.3. Combiner, identity và tính kết hợp

Khi chạy parallel reduce/collect, thứ tự gộp partial results có thể khác tuần tự. Với `(count,sum)` số nguyên:

\[
(0,0)\oplus x=x,\quad
(x\oplus y)\oplus z=x\oplus(y\oplus z),
\]

trong phạm vi không overflow. Vì vậy `Summary::combine` phù hợp.

Một số phép **không được tùy tiện gộp lại theo bất cứ thứ tự nào**:

| Phép tính | Bẫy | Cách thiết kế |
| --- | --- | --- |
| Average | Trung bình của các average không trọng số | Merge `sum,count` rồi chia |
| Subtraction | `(a-b)-c` khác `a-(b-c)` | Không dùng phép trừ như associative combiner |
| “Last event” | Phụ thuộc scheduler/encounter order | Max theo event time + tie-breaker/version |
| Money với `double` | Thứ tự cộng khác gây sai số floating point | Integer units/BigDecimal và quy tắc rounding |
| Concatenation có side effect | Các worker ghi ngoài thứ tự | Aggregate thuần rồi sort/publish |
| Top-K khi DELETE | Chỉ giữ K ứng viên không đủ để tìm phần tử thay | Index/changelog hoặc recompute |
| Distinct exact | Cần state theo ID | Dùng set/sort/partition/dedup store có contract |
| Min/max có correction | Xóa cực trị không suy ra cực trị kế | Giữ multiset/index hoặc recompute |

Trên số nguyên `long`, `Math.addExact` phát hiện overflow thay vì âm thầm wrap. Trong hệ phân tán, nếu một partial sum tràn miền trong khi kết quả cuối giả định không tràn do có số âm bù nhau, nên chọn miền số/bộ biểu diễn phù hợp **cho mọi partial aggregation**, không chỉ kết quả cuối.

### 9.4. `groupingByConcurrent` không bảo vệ mọi thứ bên trong

`Collectors.groupingByConcurrent` có thể tạo một concurrent map và hỗ trợ tích lũy đồng thời theo đặc tính collector. Nhưng:

- `CONCURRENT` và `UNORDERED` có ngữ nghĩa riêng; đừng giả định thứ tự output như một list tuần tự.
- Không được tự ý lấy các `List`/value đang được collector tích lũy để sửa từ thread khác.
- Hàm classifier/merge không nên có shared mutable side effect.
- Kết quả chỉ nên được duyệt/xuất bản khi quá trình collect đã hoàn thành hoặc được đồng bộ theo contract.
- Nếu báo cáo cần thứ tự ổn định, **sort kết quả sau aggregate** thay vì dựa vào iteration của concurrent map.

`parallelStream()` cũng không cung cấp checkpoint, watermark, keyed state backend hay transactional sink. Nó là API xử lý luồng dữ liệu Java, không thay thế toàn bộ streaming engine.

### 9.5. `forEachOrdered` không phải bản vá kiến trúc

`forEachOrdered` có ngữ nghĩa thứ tự trên **ordered stream**, nhưng việc đưa cập nhật mutable shared state vào side effect vẫn khó kiểm thử, giảm khả năng song song và dễ sai khi nguồn không có thứ tự. Hãy ưu tiên collector/reduce thuần hoặc stage stateful với owner và ranh giới commit rõ ràng.

## 10. Dedup và accumulator: hai thao tác đúng riêng lẻ chưa chắc đúng cùng nhau

### 10.1. Check-then-act race trên event ID

Một consumer at-least-once có thể nhận cùng E02 ở hai worker. Mã sai:

~~~text
if eventId chưa có trong seen:
    thêm eventId vào seen
    cộng tiền vào summary
~~~

Nếu hai worker cùng kiểm tra trước khi bất kỳ worker nào thêm ID, cả hai có thể **cùng cộng**.

Dùng concurrent set với atomic `add` có thể tránh việc hai thread cùng đi vào nhánh trên **một tiến trình đang chạy**:

~~~java
if (seenEventIds.add(payment.eventId())) {
    totals.merge(
        payment.accountId(),
        payment.amountVnd(),
        Math::addExact
    );
}
~~~

Nhưng **đó chưa phải một giao dịch**. Nếu `seenEventIds.add` thành công rồi process crash/trong lúc cập nhật total bị lỗi, sự kiện có thể bị đánh dấu “đã xử lý” mà tiền chưa được cộng. Sau replay, consumer thấy ID đã tồn tại và **bỏ mất đóng góp**.

Ngược lại, nếu cộng trước rồi chưa đánh dấu ID mà crash, replay có thể **cộng hai lần**. Để đúng end-to-end, cần thiết kế cả **dedup state, summary state, source progress và sink commit**.

### 10.2. Những hướng bảo vệ ranh giới nghiệp vụ

Tùy hệ thống có thể chọn:

1. **Keyed single-owner state:** cùng business key đi đến một owner, việc kiểm tra ID và cập nhật accumulator được xử lý tuần tự; checkpoint đồng bộ với source progress.
2. **Transaction trên state store/database:** ghi dedup marker và aggregate state trong một giao dịch có isolation và retry phù hợp.
3. **Event sourcing + replay:** lưu event log bất biến có ID/version rồi tái tính từ snapshot/changelog; dùng output version để tránh ghi trùng khi chạy lại.
4. **Chunk-local dedup + merge có chứng minh:** chỉ khi có cơ chế bảo đảm một event không được nhiều partition nhận như **hai event độc lập**, hoặc có bước global dedup trước merge.
5. **Idempotent sink/changelog:** dùng khóa ổn định để ghi tổng phiên bản mới hoặc delta có unique change ID.

Một `synchronized` trong một JVM không bảo vệ **hai JVM** chạy độc lập cùng ghi database. Trong hệ phân tán, cần owner fencing, database transaction, version precondition hoặc giao thức commit rõ ràng.

### 10.3. Revision không phải duplicate

Một thanh toán `paymentId=P1` có thể có:

~~~text
eventId=E1 paymentId=P1 revision=1 amount=100000
eventId=E2 paymentId=P1 revision=2 amount=80000
~~~

Nếu revision 2 là **trạng thái thay thế**, phép tổng hợp đúng cần rút **100000** rồi cộng **80000** — tác động ròng **−20000**, không phải thêm 80000.

Dedup theo eventId chỉ cho biết **E1 và E2 là hai event khác nhau**, không cho biết chúng có phải **hai khoản tiền độc lập**. Phải có contract về snapshot replacement, delta/correction, version ordering và before image.

Nếu correction cũng đổi account hoặc cửa sổ event time, có thể phải rút đóng góp khỏi **khóa cũ** rồi thêm vào **khóa mới**. Hai `ConcurrentHashMap.merge` riêng **không làm thao tác này atomic** trên cả hai key.

### 10.4. Tránh snapshot nửa cập nhật

Ví dụ một UPDATE chuyển `P1` từ A/10:00 50000 VND sang B/10:01 80000 VND:

~~~text
Trạng thái đầu:
    A/10:00 += 50000
    B/10:01 += 0

Cần chuyển:
    A/10:00 -= 50000, count -= 1
    B/10:01 += 80000, count += 1
~~~

Nếu reader quan sát giữa hai lệnh, có thể thấy tổng toàn hệ thống bị giảm 50000 hoặc chưa tăng 80000. Nếu worker chết giữa chừng, có thể tồn tại trạng thái hỏng.

Các chiến lược là transaction nhiều key nếu backend hỗ trợ; phát correction log có idempotency rồi consumer rebuild; hoặc tạo **output revision** chỉ công bố sau khi các nhóm cùng revision được tính/đối soát xong. Cần bảo đảm consumer **không** xem các trạng thái tạm là snapshot hoàn chỉnh.

## 11. Song song trong batch, micro-batch và hệ phân tán

### 11.1. Chia input chunk không đồng nghĩa chia theo khóa

Có hai chiến lược:

- **Partition theo file/chunk/source offset:** mỗi worker có một tập record. Cùng account có thể nằm ở nhiều chunk; cuối cùng cần **merge partial summaries**.
- **Partition theo `GroupKey`:** mọi record cùng khóa được chuyển đến owner của khóa. Worker owner có thể cập nhật state theo thứ tự đã xác định, tránh hai writer heap cùng sửa key.

Trong batch, local map rồi merge thường đơn giản. Trong streaming, keyed state tồn tại **xuyên micro-batch**; nếu mỗi lô tạo map rỗng rồi công bố như tổng cuối, cùng account ở nhiều lô sẽ bị tách thành nhiều kết quả sai.

### 11.2. Aggregate cục bộ rồi shuffle

~~~mermaid
flowchart LR
    S["Input đã validate"] --> P["Chia source partitions"]
    P --> A["Worker 1 local count/sum"]
    P --> B["Worker 2 local count/sum"]
    A --> X["Shuffle by GroupKey"]
    B --> X
    X --> M["Merge partial summaries"]
    M --> Q["Đối soát count/sum"]
    Q --> O["Versioned output sink"]
~~~

Nếu event cùng ID có mặt ở hai partition, **local combine không tự dedup toàn cục**. Cần cơ chế dedup/idempotency đúng phạm vi, trước hoặc đồng thời với merge.

### 11.3. Keyed ownership và rescaling

Khi tăng số worker từ 2 lên 8, một account có thể chuyển owner. Nếu worker mới bắt đầu cập nhật state trống trong lúc worker cũ vẫn giữ tổng, hệ thống có thể công bố **hai tổng độc lập** cho cùng key.

Quy trình tốt cần:

1. Chốt một ranh giới nguồn/state hợp lệ.
2. Checkpoint và chuyển/khôi phục đúng keyed state.
3. Cập nhật partition ownership và timer.
4. Chặn writer cũ bằng **epoch/fencing/version** khi đã mất quyền sở hữu.
5. Tiếp tục từ source progress nhất quán; đối soát output theo key và epoch.

Không thể thay cơ chế fencing giữa các JVM bằng `synchronized` vì monitor chỉ hoạt động **trong một JVM**.

### 11.4. Hot key và lock contention

Nếu tài khoản A tạo 80% event, một `ConcurrentHashMap.merge("A",...)` vẫn bị cạnh tranh cao. Tăng thread có thể chỉ làm tăng thời gian chờ chứ không tăng throughput.

Có thể:

- **Local combine** nhiều đóng góp A trong một chunk rồi merge một lần.
- **Sharding/salting tạm thời:** chia partial sum thành subkey, gộp về A ở tầng cuối.
- **Keyed single-owner actor:** tránh nhiều thread cùng sửa một state, nhưng phải đo throughput của owner.
- **Batch I/O:** không ghi sink mỗi event.
- **State backend/spill:** xử lý số khóa lớn hơn heap.

Chỉ chia subkey nếu phép toán **merge chính xác**. Dedup, min/max sau DELETE, Top-K cập nhật hoặc temporal join cần trạng thái và hợp đồng phức tạp hơn count/sum.

## 12. Cửa sổ thời gian và các cuộc đua với timer

### 12.1. Cùng key, cùng window, hai worker

Một aggregate theo `(accountId, minuteStartUtc)` có thể nhận:

~~~text
Worker 1: A/10:00 +100000
Worker 2: A/10:00  +50000
~~~

Nếu cả hai tự sửa chung `MutableWindowAggregate` bằng `count++` và `sum += amount`, kết quả có thể thiếu tiền. Nếu chúng gửi **partial states** được merge đúng, tổng phải là **150000**.

Ngay cả khi thread-safe, GroupKey vẫn phải đúng: `(tenantId, accountId, windowStartUtc)` có thể cần thiết để tránh trộn hai tài khoản trùng ID từ những tenant khác nhau. **Thread safety không bảo đảm đúng grain.**

### 12.2. Eviction là một thao tác cạnh tranh

Một timer muốn chốt/evict window A/10:00 đúng lúc worker nhận sự kiện đến muộn hợp lệ:

~~~text
Timer: đóng và xóa window A/10:00
Worker: cộng một khoản vào window A/10:00
~~~

Nếu state update và timer không được phối hợp, event có thể bị mất hoặc tạo lại một window rỗng rồi tính ra tổng sai. Cần:

- Dùng **event time** đã chuẩn hóa, cùng watermark/allowed lateness policy.
- Serialize hoặc atomic state update/timer trên cùng keyed state.
- Xác định rõ khi nào phát **early, on-time, late correction**.
- Nếu state đã evict, có đường **backfill/quarantine/adjustment** theo nghiệp vụ.
- Giữ dedup horizon phù hợp replay horizon.
- Khôi phục timers cùng state khi checkpoint/rebalance.

**Watermark không phải mutex** và không bảo đảm tuyệt đối rằng sẽ không còn sự kiện cũ đến. Nó là cơ chế tiến triển event time phục vụ trigger/retention theo chính sách.

### 12.3. Session merge chạm nhiều state entries

Với session window, một event muộn có thể **nối hai phiên**. Ngoài cộng count/sum, phải:

- Gộp khoảng thời gian `[start,end)` và state tương ứng.
- Thay đổi session identity/phiên bản nếu cần.
- Retract hoặc supersede những kết quả phiên cũ đã công bố.
- Upsert session hợp nhất đúng revision.
- Checkpoint/commit các thay đổi này một cách có thể replay.

Một per-key atomic merge trên map **không tự giải quyết transaction nhiều session IDs và nhiều dòng sink**.

## 13. Bộ nhớ, backpressure và chi phí tăng parallelism

### 13.1. Mô hình bộ nhớ đơn giản

Gọi \(P\) là số worker, \(C\) là số record/chunk, \(K_p\) là số accumulator trong worker \(p\), \(Q\) là số record trong queue và \(B\) là buffer/state khác.

\[
M_{\text{working}}\approx M_{\text{runtime}}
+\sum_{p=1}^{P}\left(M_{\text{chunk},p}+M_{\text{state},p}\right)
+M_{\text{queue}}(Q)+B.
\]

Điều này chỉ là mô hình khái niệm, không phải công thức tính byte JVM chính xác. `HashMap` bucket, object header, GC, off-heap, codec, checkpoint và serialization đều cần đo thực tế.

Tăng P từ 2 lên 16 có thể giữ **nhiều map cục bộ cùng lúc**, và có thể làm heap/RSS tăng dù mỗi chunk vẫn là 1000 dòng.

### 13.2. So sánh các lựa chọn về hiệu năng

| Phương án | Điểm mạnh | Rủi ro chính |
| --- | --- | --- |
| Một global `synchronized` accumulator | Dễ chứng minh atomicity trên một JVM | Lock nóng, throughput thấp |
| `ConcurrentHashMap.merge` | Cập nhật song song các key khác nhau | Contention ở hot key |
| Worker-local accumulator | Không sửa shared state giữa worker | Tốn local memory, merge overhead |
| Parallel collector | Ngắn gọn, combiner đúng | Scheduling/merge overhead, peak memory |
| Keyed state backend | State bền vững cho streaming | Shuffle, serialization, checkpoint |
| Database transaction | Bảo đảm nghiệp vụ theo isolation của DB | Lock contention, random I/O, QPS |

Một benchmark chỉ đo **events/s** không chứng minh báo cáo đúng. Phải đồng thời đo count/sum reconciliation, lock wait, p95/p99 latency, heap/RSS, GC, queue depth và hiệu năng lúc replay.

### 13.3. False sharing và contention

**False sharing** có thể xảy ra khi các thread sửa các counter độc lập nhưng dữ liệu nằm trên cùng cache line, gây traffic cache-coherence. Đây chủ yếu là vấn đề **hiệu năng**, không phải lời giải thích cho việc bỏ lock/atomic khi chúng cần cho tính đúng.

Chỉ tối ưu padding, striping, `LongAdder` hoặc số thread sau khi profile chứng minh bottleneck. Không đổi sang phép cập nhật không đồng bộ để lấy benchmark nhanh hơn mà mất tính đúng.

### 13.4. Backpressure khi nguồn nhanh hơn sink

Nếu nguồn tạo 12000 event/giây còn downstream/sink xử lý được 9000 event/giây, backlog tăng khoảng **3000 event/giây**. Sau 60 giây là **180000 events chờ** nếu không điều tiết.

Tăng worker chỉ hữu ích nếu bottleneck **có thể song song hóa**. Nếu sink bị giới hạn QPS hoặc một account nóng phải serial, việc tăng thread có thể tạo thêm queue/lock contention.

Giải pháp:

- Bounded queues, giới hạn **in-flight tasks/chunks** và record size.
- Pause/pull từ broker hoặc durable spool khi nguồn không thể chậm lại.
- Retry có backoff, quản lý connection pool và hạn mức batch I/O.
- Theo dõi source lag, queue depth, throughput, state size và checkpoint duration.
- Không âm thầm bỏ **CAPTURED hợp lệ** để tránh OOM.

Queue giới hạn số phần tử chưa hẳn giới hạn byte nếu một record có thể cực lớn; cần data-size contract rõ.

## 14. Checkpoint, replay và exactly-once end-to-end

### 14.1. Hai nguồn sai số khác nhau

**Race trên heap**: hai worker cùng cập nhật tổng, mất một đóng góp dù nguồn không gửi trùng.

**Replay**: cùng event được gửi lại do lỗi mạng/restart, cộng hai lần dù thao tác cập nhật vào state hoàn toàn atomic.

Có thể xảy ra **cả hai** trên cùng pipeline. Sửa race bằng `ConcurrentHashMap` không tự sửa replay; sửa replay bằng dedup không tự sửa race khi nhiều key/state bị cập nhật không nhất quán.

### 14.2. Phạm vi state phải khôi phục

~~~text
Source progress:
    topic / partition / offset hoặc source snapshot / position

Processing state:
    dedup marker / business revision
    keyed count+sum / windows / timers
    rule version / reference snapshot version

Output:
    output key / revision
    transaction hoặc commit marker
~~~

Ví dụ:

~~~text
1. Đọc E01
2. Cộng vào tổng A: +100000
3. Ghi kết quả ra sink
4. Crash trước checkpoint offset
5. Broker giao lại E01
~~~

Nếu sink chỉ nhận “cộng thêm 100000” không có idempotency, E01 có thể bị cộng **hai lần**. Nếu chỉ đánh dấu ID trong một kho khác trước lúc cộng, crash có thể làm **mất đóng góp**.

Cần checkpoint/source progress nhất quán với state, đồng thời sink có transaction/upsert/idempotency key hoặc output changelog được commit theo cơ chế tương ứng.

### 14.3. Exactly-once không tự có từ lock hoặc atomic

- `synchronized` bảo vệ critical section trong một JVM.
- `ConcurrentHashMap.merge` bảo vệ cập nhật theo key trong một map.
- Checkpoint của streaming engine có thể bảo vệ state và source progress theo cơ chế engine.
- Sink database/object storage/API có **giao thức commit riêng**.

**Exactly-once end-to-end** chỉ có thể khẳng định khi toàn bộ nguồn, state, output visibility và replay được thiết kế/kiểm chứng tương ứng. Không suy kết luận ấy từ một thành phần đơn lẻ.

### 14.4. Output là delta hay tổng thay thế?

Một sink có thể nhận:

~~~text
Delta:
    key=A@10:00, changeId=C101, +50000

Upsert tổng:
    key=A@10:00, revision=3, totalVnd=150000
~~~

Với **delta**, consumer phải có idempotency theo `changeId` để tránh cộng lại khi retry.

Với **tổng thay thế**, consumer phải giữ revision hợp lệ mới nhất; **không cộng hai tổng revision cũ và mới** như hai khoản thu. Khi có UPDATE/DELETE hoặc session merge, còn cần retraction/tombstone cho khóa kết quả bị thay thế.

## 15. Ma trận chọn giải pháp

| Bài toán | Hướng giải quyết | Điều cần kiểm chứng |
| --- | --- | --- |
| Batch ít dữ liệu, một tổng | Loop/`stream().reduce` tuần tự | Count/sum, overflow |
| Batch lớn, nhiều CPU | Local maps + combiner/merge | Peak memory, kết hợp đúng |
| Parallel Stream theo account | `Collectors.toMap` với merge function thuần | Không side effect, output theo key |
| Các thread cập nhật cùng map | `ConcurrentHashMap.merge/compute` + immutable value | Atomicity per-key, hot key |
| Một counter đơn | `AtomicLong` hoặc `LongAdder` tùy yêu cầu | Snapshot chính xác hay metric tạm |
| Cặp count+sum | Immutable `Summary` dưới lock/atomic per-key update | Reader thấy cặp cùng revision |
| Dedup và tổng cần commit cùng nhau | Transaction hoặc keyed owner/checkpoint | Không mất/nhân khi crash |
| UPDATE đổi account/window | Transaction/changelog correction có version | Rút cũ, cộng mới, output nhất quán |
| Streaming window/session | Keyed state + timers, watermark, checkpoint | Late-event/eviction race |
| Group-by phân tán | Local combine + shuffle theo GroupKey | Chỉ một kết quả cuối/key |
| Hot key 80% tải | Pre-aggregation/hai tầng merge | Throughput và tính đúng |
| Sink QPS thấp | Batch I/O và bounded queue | Replay/idempotency và latency |

**Ưu tiên thực tế:** thiết kế ownership và giảm shared mutable state trước; chọn atomic primitive đúng phạm vi; rồi đối soát và benchmark. Song song hóa sai một bộ tích lũy có thể làm KPI “nhanh hơn” bằng cách **bỏ mất đóng góp**, không phải cải thiện hiệu năng.

## 16. Kiểm thử, đối soát và phát hiện race

### 16.1. Các bất biến của bài học

**Bất biến 1 — Số lượng:** với tám `eventId` CAPTURED phân biệt, tổng count phải bằng **8**.

**Bất biến 2 — Tổng tiền:**

\[
\sum_{\text{input}}amountVnd
=\sum_{\text{groups}}totalVnd
=325000\ \mathrm{VND}.
\]

**Bất biến 3 — Đúng theo khóa:** A=(4,200000), B=(4,125000); chỉ so tổng toàn tập có thể bỏ sót lỗi chuyển đóng góp giữa nhóm.

**Bất biến 4 — Độc lập số worker/chunk:** cùng input và rule phải tạo cùng map với 1, 2, 4, 8 worker hoặc chia chunk `[2,2,2,2]`, `[3,3,2]`, `[5,3]`.

**Bất biến 5 — Không sửa shared mutable state thiếu đồng bộ:** hoặc worker-local, hoặc operation atomic per-key, hoặc lock/transaction bao đúng phạm vi.

**Bất biến 6 — Cặp count+sum nhất quán tại điểm công bố:** output sau khi worker hoàn tất hoặc sau commit/snapshot phù hợp, không xuất bản trạng thái giữa hai update.

**Bất biến 7 — Không tràn số:** `Math.addExact` hoặc kiểu số thích hợp báo lỗi thay vì wrap giá trị tiền.

**Bất biến 8 — Replay idempotent:** cùng event/changelog chỉ đóng góp một lần trong phạm vi hợp đồng, kể cả khi crash sau khi ghi sink.

**Bất biến 9 — Đúng phiên bản/đồng hồ:** output của cùng run dùng cùng rule/timezone/reference version; window/late-event policy không phụ thuộc scheduler ngoài hợp đồng.

**Bất biến 10 — Key ownership hợp lệ khi rebalance:** không có hai worker cũ/mới cùng công bố hai bản tổng cuối cho một logical key.

### 16.2. Ma trận kiểm thử

| Tình huống | Kỳ vọng | Lỗi cần bắt |
| --- | --- | --- |
| Hai worker cùng đọc count=0 rồi ghi old+1 | Mô phỏng trả 1, đúng lẽ ra 2 | Lost update |
| `volatile long count` với `count++` | Không coi là atomic | Nhầm visibility |
| `HashMap` bị viết trong `parallelStream.forEach` | Bị từ chối ở thiết kế | Shared state race |
| Worker-local map rồi merge | A=200000, B=125000 | Mất partial result |
| Parallel collector với `Summary.combine` | Cùng kết quả oracle | Combiner sai |
| `ConcurrentHashMap.merge` đồng thời cùng key | Đúng một hiệu ứng mỗi input phân biệt | Get-put race |
| Synchronized wrapper nhưng get-put ngoài lock | Không đủ | Check-then-act |
| Hai `AtomicLong` riêng count/sum | Không phải atomic pair | Đọc snapshot nửa cập nhật |
| `LongAdder.sum()` khi writer còn chạy | Chỉ là giá trị quan sát, không là committed snapshot | Nhầm throughput counter |
| `parallelStream` với nhiều chunk sizes | Cùng logical result | Order-dependent reduce |
| Average của các partial averages | Phải phát hiện sai | Thiếu count trong combiner |
| Cùng eventId đến hai worker | Chỉ một đóng góp | Dedup race |
| Crash sau dedup trước aggregate | Không mất event | Marker và sum lệch |
| Crash sau sink trước checkpoint | Không cộng trùng | Replay không idempotent |
| UPDATE chuyển A sang B | Hai nhóm đúng revision | Nửa giao dịch |
| Timer evict khi late event đến | Theo policy, không mất event hợp lệ | Window state race |
| Rebalance khi key còn state | Một owner hợp lệ hoặc fencing | Hai kết quả cuối |
| Hot key chiếm 80% | Có kế hoạch contention/backpressure | Tăng threads làm nghẽn |
| Tổng vượt `Long.MAX_VALUE` | Báo overflow | Wrap nguyên tiền |
| Producer nhanh hơn sink | Queue bounded, lag được theo dõi | RAM tăng vô hạn |

### 16.3. Kiểm thử chủ động xen kẽ thay vì chỉ chạy may rủi

Race condition có thể **không xuất hiện** trên môi trường dev, nhưng lại xảy ra dưới JIT, GC, CPU scheduler hoặc throughput lớn.

Cách kiểm chứng hiệu quả:

1. Dùng `CyclicBarrier`/`CountDownLatch` để **ép hai worker đọc cùng giá trị cũ**, tạo lost update có kiểm soát.
2. Thay giải pháp bằng local merge hoặc atomic per-key update, so với **oracle tuần tự**.
3. Thay số worker và chunk sizes; so **toàn bộ map count/sum**, không chỉ một grand total.
4. Thử cùng account nhiều event, nhiều account độc lập và **hot key**.
5. Thêm duplicate, eventId conflict và out-of-order business revision.
6. Tiêm crash giữa dedup, aggregate, checkpoint và sink commit.
7. Thử UPDATE đổi key/window và session merge với output retraction.
8. Đo lock contention, queue depth, heap/RSS, GC, p95/p99 latency trên tải đại diện.

**Stress test hữu ích nhưng không chứng minh tuyệt đối không có race**. Thiết kế đúng dựa trên ownership, nguyên tử và hợp đồng có thể giải thích được.

### 16.4. Metric vận hành

| Metric/metadata | Vai trò |
| --- | --- |
| `recordsIn/accepted/filtered` | Phạm vi dữ liệu xử lý |
| `duplicateEventIds`, `conflicts` | Chất lượng dedup/replay |
| `countByKey`, `sumByKey`, `grandTotal` | Đối soát |
| `workerCount`, `partitionCount`, `inFlightChunks` | Mức song song |
| `lockWait`, `mergeDuration`, `contentionRate` | Nút thắt đồng bộ |
| `hotKeyRate`, `skewRatio` | Phân phối khóa |
| `heapPeak`, `RSS`, `GCpause` | Bộ nhớ/GC |
| `queueDepth`, `sourceLag`, `sinkLatency` | Backpressure |
| `checkpointDuration`, `restoreCount` | Khôi phục |
| `sinkRetries`, `outputRevision` | Publish/idempotency |
| `schema/rule/referenceVersion` | Tái lập ngữ nghĩa |
| `reconciliationMismatch` | Cảnh báo số liệu sai |

Đừng ghi payload tài chính nhạy cảm chỉ để tìm race; dùng định danh đã bảo vệ, mã lỗi, key/partition/offset và phiên bản theo chính sách truy cập.

## 17. Checklist trước khi triển khai song song

Với mỗi công đoạn `groupBy/reduce/join/window`, cần trả lời:

1. **Grain là gì?** Event, payment, business revision hay result row; có dedup trước aggregate chưa?
2. **Shared mutable state nào tồn tại?** `Map`, `Set`, mutable values, cache, timer, output buffer?
3. **Ranh giới atomic cần tới đâu?** Một field, một key, cặp count+sum, hai key hay dedup+aggregate+sink?
4. **Có thể tách local state rồi merge không?** Combiner có associative, identity, kiểu tiền/overflow rõ ràng không?
5. **Nếu phải share, công cụ nào phù hợp?** Lock, atomic, `ConcurrentHashMap.merge`, keyed owner, database transaction?
6. **Reader có được đọc state đang ghi không?** Nếu có, điểm snapshot/commit nào bảo đảm tính nhất quán?
7. **Trạng thái có sống qua nhiều micro-batch và worker không?** Rebalance/checkpoint đúng cách?
8. **Nếu có UPDATE/DELETE/late event?** Làm sao rút đóng góp cũ, timer/evict, correction/output revision?
9. **Nếu broker giao lại sau crash?** Dedup marker, state, source offset và sink cùng ranh giới?
10. **Tài nguyên được giới hạn thế nào?** P worker, C record/chunk, K keys, queue, hot key, heap/RSS và sink QPS?
11. **Có baseline đúng để đối soát không?** Dùng oracle tuần tự/immutable snapshot và so từng key.
12. **Khi lỗi, có publish sai không?** Fail/quarantine, rollback, retry, backfill/manifest được định nghĩa rõ.

Một mô tả thiết kế đủ rõ:

> “Các payment CAPTURED VND đã validate/dedup được phân chia cho worker batch; mỗi worker chỉ sửa local `Map<GroupKey,Summary>`. Partial summaries được merge bằng phép `(count,sum)` chính xác, phát hiện overflow và đối soát theo key trước publish. Khi chạy streaming, keyed state có một owner hợp lệ cho mỗi key, checkpoint nhất quán với dedup, source progress và sink revision. UPDATE/DELETE có before/after, không chỉ cộng after image. Giám sát hot key, contention, queue lag và kết quả đối chứng.”

## 18. Bài tập vận dụng

**Bài 1 — Lost update.** Tổng ban đầu là 100000 VND. Worker A cộng 50000, worker B cộng 30000 nhưng cả hai đã đọc 100000 trước khi ghi. Có thể còn những giá trị sai nào?

**Đáp án:** **130000** hoặc **150000**, tùy worker ghi sau; tổng đúng phải là **180000 VND**.

**Bài 2 — `volatile`.** Thay `long count` bằng `volatile long count` rồi vẫn dùng `count++` từ nhiều thread có đủ không?

**Đáp án:** Không. Visibility không biến read-modify-write thành atomic operation; dùng atomic increment, lock hoặc local reduction.

**Bài 3 — Shared HashMap.** Chỉ đổi `HashMap` thành `ConcurrentHashMap`, vẫn dùng `get` rồi `put` riêng. Đã hết lost update chưa?

**Đáp án:** Chưa. Phải dùng `merge/compute` với thao tác nguyên tử theo key hoặc thiết kế state cục bộ.

**Bài 4 — Worker-local.** Hai worker có partial A=(2,150000) và A=(2,50000). Merge đúng ra sao?

**Đáp án:** A=(4,200000); không xuất hai partial như hai tổng cuối cùng.

**Bài 5 — Hai atomic.** Một `AtomicLong` cho count, một cho sum. Reader đang đọc trong lúc worker update có bảo đảm cặp nhất quán không?

**Đáp án:** Không. Cần snapshot/lock hoặc lưu `Summary` bất biến được cập nhật nguyên tử theo key.

**Bài 6 — Dedup.** Hai worker cùng kiểm tra `!seen.contains(E01)` rồi cùng cộng tiền. Đó là lỗi gì?

**Đáp án:** Check-then-act race; cùng E01 có thể đóng góp hai lần. Cần atomic decision và commit nhất quán với aggregate.

**Bài 7 — Crash.** E01 được thêm vào dedup store rồi crash trước khi cộng tổng. Khi replay, E01 bị coi là đã xử lý. Điều gì sai?

**Đáp án:** **Mất đóng góp**. Cần transaction/checkpoint cho dedup và tổng cùng ranh giới.

**Bài 8 — Average.** Worker 1 có sum=300, count=2; worker 2 sum=100, count=1. Average toàn tập là bao nhiêu?

**Đáp án:** \((300+100)/(2+1)=400/3\approx133{,}33\), không phải trung bình hai average.

**Bài 9 — Hot key.** Tài khoản A chiếm 80% lưu lượng. Tăng worker từ 4 lên 32 có chắc nhanh hơn?

**Đáp án:** Không. Key A có thể gây lock contention; cần benchmark và xem local combine/hai tầng aggregate hoặc keyed owner.

**Bài 10 — Chuyển nhóm.** P10 chuyển từ A/10:00 50000 sang B/10:01 80000. Hai lần `ConcurrentHashMap.merge` riêng đã bảo đảm snapshot nhất quán chưa?

**Đáp án:** Chưa. Cần rút khỏi nhóm cũ và thêm vào nhóm mới qua transaction/changelog/revision phù hợp, không công bố trạng thái nửa cập nhật.

**Bài 11 — Song song và tràn số.** Mọi cập nhật được khóa chính xác nhưng tổng `long` vượt miền giá trị. Kết quả có tự đúng không?

**Đáp án:** Không. Đồng bộ chỉ giải quyết race, còn overflow cần `Math.addExact` hoặc một biểu diễn số lớn/chính xác thích hợp.

**Bài 12 — Late event.** Timer định xóa window A/10:00 khi worker nhận event hợp lệ muộn cho cùng window. Phải bảo vệ gì?

**Đáp án:** Phối hợp update với timer trên keyed state, áp dụng watermark/allowed-lateness policy, checkpoint/correction đúng; không để evict và update cạnh tranh tự do.

**Bài 13 — Output.** Một sink nhận tổng A revision 2 là 150000, revision 3 là 180000. Có được cộng cả hai để ra 330000 không?

**Đáp án:** Không nếu chúng là **giá trị tổng thay thế**. Phải chọn revision hợp lệ mới nhất hoặc dùng changelog/retraction theo hợp đồng.

**Bài 14 — Oracle.** Với tám payment mẫu, kết quả A, B và toàn tập phải là gì?

**Đáp án:** A=(4,200000 VND), B=(4,125000 VND); tổng **8 khoản, 325000 VND**. Đối soát tất cả key, không chỉ tổng toàn bộ.

---

**Ghi nhớ:** Một bộ tích lũy dùng chung có thể mất cập nhật vì **read–compute–write không nguyên tử**, dù Java chỉ viết một dòng hoặc chương trình chạy không báo lỗi. Trong DATA_PROCESSING, ưu tiên **worker-local state + combiner đúng** hoặc **cập nhật nguyên tử theo khóa với owner/lock rõ ràng**. Khi cần đồng bộ nhiều state, dedup, UPDATE chuyển nhóm, checkpoint và sink, phải mở rộng thiết kế tới **transaction/replay/idempotent output**. Thread safety trong một JVM là bước cần thiết ở đúng phạm vi, **không tự bảo đảm tính đúng nghiệp vụ hay exactly-once end-to-end**.
