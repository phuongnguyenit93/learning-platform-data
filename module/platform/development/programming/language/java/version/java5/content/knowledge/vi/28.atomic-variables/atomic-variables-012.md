# Tác động của tranh chấp và vòng lặp thử lại lên hiệu năng

## 1. Atomic không đồng nghĩa với chi phí bằng không

Các lớp như `AtomicInteger`, `AtomicLong` và `AtomicReference` cung cấp thao tác nguyên tử trên một biến được chia sẻ giữa nhiều thread. Chúng thường giúp tránh khóa tường minh cho những cập nhật đơn giản như tăng bộ đếm, thay tham chiếu hoặc cập nhật trạng thái bằng compare-and-set (CAS).

Tuy nhiên, một thao tác atomic vẫn phải phối hợp với các thread khác. Khi nhiều thread liên tục cập nhật cùng một biến, chúng tranh chấp quyền ghi lên cùng vị trí bộ nhớ. Một thread có thể phải thử lại vì giá trị đã thay đổi kể từ lần đọc trước. Chi phí này tăng theo mức cạnh tranh và có thể làm throughput giảm mạnh.

Vì vậy, cần phân biệt hai câu hỏi:

- **Đúng đắn:** thao tác có atomic và có memory visibility phù hợp không?
- **Hiệu năng:** thao tác có giữ được throughput và latency chấp nhận được dưới tải đồng thời không?

Một giải pháp atomic có thể rất phù hợp khi ít tranh chấp, nhưng không nhất thiết là lựa chọn nhanh nhất khi hàng trăm thread cùng cập nhật một biến nóng. Trong một số workload, khóa độc quyền có thể hiệu quả hơn vì nó hạn chế số thread cùng tranh giành CAS và cho phép thread chờ thay vì liên tục thử lại.

Bài thuộc chương **Biến nguyên tử** của module `JAVA_VERSION_JAVA5`. Các lớp atomic được giới thiệu từ Java 5 và vẫn được dùng trong Java hiện đại. Nội dung tập trung vào chi phí tranh chấp, CAS retry, cách giảm điểm nóng, `LongAdder` và phương pháp benchmark.

## 2. CAS và vòng lặp thử lại hoạt động ra sao?

CAS (compare-and-set) nhận ba thông tin:

1. Giá trị kỳ vọng hiện tại.
2. Giá trị mới muốn ghi.
3. Thao tác chỉ thành công nếu giá trị thực tế vẫn bằng giá trị kỳ vọng tại thời điểm cập nhật nguyên tử.

Ví dụ:

```java
AtomicInteger count = new AtomicInteger(10);

boolean updated = count.compareAndSet(10, 11);
```

Nếu giá trị hiện tại vẫn là 10, thao tác cập nhật thành 11 và trả về `true`. Nếu một thread khác đã thay đổi giá trị, CAS không ghi giá trị mới và trả về `false`.

CAS không tự thực hiện lại thao tác khi thất bại. Code muốn cập nhật dựa trên giá trị mới phải đọc lại rồi thử lại:

```java
AtomicInteger count = new AtomicInteger(0);

int incrementAndGetWithCas() {
    while (true) {
        int current = count.get();
        int next = current + 1;

        if (count.compareAndSet(current, next)) {
            return next;
        }

        // Thread khác đã cập nhật trước CAS.
        // Đọc lại giá trị rồi thử lại.
    }
}
```

Vòng lặp trên minh họa cách triển khai một phép tăng. Trong code ứng dụng, nên ưu tiên phương thức có sẵn như `incrementAndGet()` hoặc `getAndIncrement()` thay vì tự viết CAS loop nếu không có logic cập nhật riêng.

### 2.1. Khi nào CAS phải thử lại?

Giả sử hai thread cùng đọc giá trị 5:

```text
Thread A                         Thread B
--------                         --------
current = 5                      current = 5
next = 6                          next = 6
CAS(5, 6) -> true
                                 CAS(5, 6) -> false
                                 đọc lại current = 6
                                 next = 7
                                 CAS(6, 7) -> true
```

Chỉ một thread có thể thành công với kỳ vọng 5. Thread còn lại phải đọc giá trị mới và tính lại.

Khi có nhiều thread:

- Nhiều thread có thể cùng đọc một giá trị.
- Chỉ một CAS tương ứng với giá trị cũ có thể thành công.
- Những thread thất bại phải đọc lại và thử tiếp.
- Một thread có thể thất bại nhiều lần liên tiếp dù hệ thống vẫn đang tiến triển.

Đây là nguyên nhân vòng lặp CAS có thể tiêu thụ CPU đáng kể dưới contention.

### 2.2. Không phải mọi atomic operation đều nhất thiết chạy bằng một vòng CAS Java-level

Các lớp atomic có thể được JVM triển khai bằng intrinsic hoặc primitive phần cứng phù hợp với nền tảng. Không nên giả định mọi lời gọi `incrementAndGet()` đều thực thi đúng đoạn vòng lặp Java minh họa ở trên.

Điều cần hiểu là **mức tranh chấp vẫn có chi phí**: nhiều thread cùng cập nhật một vị trí phải phối hợp theo một thứ tự nguyên tử. Chi tiết triển khai có thể khác nhau giữa JDK, CPU và kiến trúc.

## 3. Contention làm giảm hiệu năng như thế nào?

### 3.1. Nhiều thread tranh chấp cùng một biến

Giả sử một dịch vụ có 32 worker và tất cả đều tăng cùng `AtomicLong requestCount`. Mỗi phép tăng là atomic, nhưng mọi worker đều phải cập nhật cùng một vị trí.

Khi số thread tăng:

- Thread phải tranh chấp quyền ghi vào cùng vị trí bộ nhớ.
- CAS có thể thất bại vì giá trị đã bị thread khác thay đổi.
- Các thread đọc lại và thử lại nhiều lần.
- CPU dành thêm chu kỳ cho phối hợp và retry thay vì xử lý nghiệp vụ.
- Throughput có thể tăng chậm, chạm ngưỡng hoặc giảm khi tăng thread.

Số thread càng lớn không có nghĩa số phép cập nhật hoàn tất mỗi giây càng lớn. Điểm nóng chia sẻ có thể trở thành nút thắt của toàn hệ thống.

### 3.2. Cache coherence và di chuyển quyền sở hữu cache line

CPU hiện đại thường giữ dữ liệu trong các cache riêng. Khi nhiều core cùng ghi vào một vị trí, giao thức cache coherence phải phối hợp quyền sở hữu cache line chứa vị trí đó.

Một lần cập nhật có thể khiến cache line được chuyển quyền giữa các core. Nếu nhiều thread liên tục ghi cùng biến, việc chuyển quyền này tạo thêm độ trễ và lưu lượng liên kết giữa các cache.

Đây là lý do một biến atomic đơn lẻ có thể trở thành điểm nghẽn dù bản thân phép tính chỉ là cộng một số nguyên.

Không phải mọi lần CAS thất bại đều có cùng chi phí, và mức ảnh hưởng phụ thuộc CPU, JDK, vị trí dữ liệu cùng workload. Hãy xem cache-coherence contention là một nguyên nhân cần kiểm tra khi benchmark cho thấy hiệu năng không mở rộng theo số thread.

### 3.3. CAS retry có thể gây lãng phí CPU

Một CAS loop thường không block thread khi thất bại. Nó tiếp tục đọc và thử lại. Ưu điểm là không cần chuyển thread sang trạng thái chờ mỗi lần tranh chấp. Nhược điểm là khi cạnh tranh cao, nhiều thread có thể liên tục thực hiện công việc không tạo ra tiến triển cho chính thread đó.

Một loop tự viết như sau có thể đặc biệt tốn CPU:

```java
while (!atomic.compareAndSet(expected, update)) {
    expected = atomic.get();
    update = calculate(expected);
}
```

Nếu nhiều thread cùng chạy loop trên một biến nóng, số lần retry có thể tăng nhanh. Cần đo workload thực tế thay vì cho rằng CAS luôn rẻ hơn lock.

### 3.4. Lock cũng có chi phí, nhưng có thể tốt hơn dưới contention cao

Khóa độc quyền như `synchronized` hoặc `ReentrantLock` cũng có overhead acquire/release và có thể gây context switch khi thread phải chờ. Tuy nhiên, khóa giới hạn số thread cùng chạy critical section. Khi contention kéo dài, việc chờ có tổ chức đôi khi hiệu quả hơn để nhiều thread liên tục retry CAS.

Không có quy tắc rằng atomic luôn nhanh hơn lock hoặc lock luôn nhanh hơn atomic. Kết quả phụ thuộc:

- Số thread đồng thời.
- Thời gian cập nhật.
- Tỷ lệ đọc/ghi.
- Mức contention trên cùng biến.
- Chi phí xử lý bên trong critical section.
- Hành vi scheduler và nền tảng phần cứng.

## 4. Phân biệt lock-free, wait-free và starvation

Các thuật ngữ này mô tả tiến triển của thuật toán, không phải cam kết rằng mọi thread đều có latency thấp.

- **Lock-free:** hệ thống bảo đảm có ít nhất một thread hoàn tất thao tác trong một số bước hữu hạn; một thread riêng lẻ vẫn có thể thất bại nhiều lần.
- **Wait-free:** mỗi thread hoàn tất thao tác trong một số bước hữu hạn được giới hạn, không phụ thuộc tiến triển của thread khác.
- **Starvation:** một thread có thể bị trì hoãn kéo dài trong khi các thread khác liên tục thành công.

CAS loop thường được thiết kế theo hướng lock-free, nhưng không mặc nhiên wait-free. Một thread có thể thua CAS nhiều lần do các thread khác cập nhật trước.

Vì thế, chỉ nhìn số phép cập nhật thành công toàn hệ thống chưa đủ. Nếu nghiệp vụ quan tâm thời gian phản hồi của từng request, cần đo cả latency phân vị và độ lệch giữa các thread.

## 5. LongAdder giảm contention cho bộ đếm thống kê

`AtomicLong` phù hợp khi cần một giá trị nguyên tử duy nhất, ví dụ số thứ tự, trạng thái hoặc một phép cập nhật có điều kiện. Nhưng với bộ đếm thống kê có rất nhiều thread cùng tăng, một biến duy nhất có thể trở thành điểm nóng.

`LongAdder` được thiết kế để cải thiện throughput cập nhật trong tình huống nhiều thread cạnh tranh. Thay vì buộc mọi lần tăng cập nhật cùng một ô, implementation có thể phân tán cập nhật qua nhiều ô nội bộ rồi tổng hợp khi đọc.

Ví dụ:

```java
import java.util.concurrent.atomic.LongAdder;

final class RequestMetrics {
    private final LongAdder completedRequests = new LongAdder();

    void requestCompleted() {
        completedRequests.increment();
    }

    long completedCount() {
        return completedRequests.sum();
    }
}
```

`LongAdder` phù hợp cho số liệu như:

- Tổng request đã hoàn tất.
- Số lần cache hit/miss.
- Số event được xử lý.
- Số lỗi theo nhóm.
- Bộ đếm telemetry được cập nhật thường xuyên và đọc định kỳ.

### 5.1. Đánh đổi của LongAdder

`LongAdder.sum()` cộng các ô nội bộ tại thời điểm đọc. Khi thread khác vẫn đang cập nhật, kết quả **không phải snapshot atomic** của toàn bộ các lần tăng tại một thời điểm duy nhất.

Do đó:

| Nhu cầu | Lựa chọn phù hợp hơn |
| --- | --- |
| Bộ đếm thống kê, chấp nhận số đọc có thể không phản ánh mọi cập nhật đồng thời | `LongAdder` |
| Cần giá trị atomic duy nhất để quyết định nghiệp vụ | `AtomicLong` |
| Cần cấp số thứ tự duy nhất bằng một phép tăng atomic | `AtomicLong` |
| Cần kiểm tra rồi cập nhật một trạng thái có điều kiện | `AtomicLong`/`AtomicReference` với CAS hoặc lock |
| Cần cập nhật nhiều trường phải nhất quán cùng nhau | Lock hoặc một trạng thái immutable được thay thế atomic |

Không dùng `LongAdder.sum()` làm điều kiện cấp ID duy nhất hoặc kiểm tra giới hạn chính xác. Phân tán cập nhật giúp tăng khả năng mở rộng nhưng thay đổi semantics đọc so với `AtomicLong.get()`.

### 5.2. LongAccumulator cho phép cộng dồn bằng hàm kết hợp

`LongAccumulator` tổng quát hóa cách cộng dồn bằng một hàm kết hợp và giá trị identity. Ví dụ, có thể dùng để tích lũy giá trị lớn nhất:

```java
import java.util.concurrent.atomic.LongAccumulator;

LongAccumulator maxLatency =
        new LongAccumulator(
            new java.util.function.LongBinaryOperator() {
                @Override
                public long applyAsLong(long current, long sample) {
                    return Math.max(current, sample);
                }
            },
            Long.MIN_VALUE
        );

maxLatency.accumulate(120);
maxLatency.accumulate(85);
maxLatency.accumulate(240);

long maximum = maxLatency.get();
```

`LongAccumulator` cũng phân tán cập nhật để giảm contention. Hàm tích lũy phải phù hợp với việc kết hợp các giá trị theo thứ tự không cố định; không dùng hàm có side effect hoặc phụ thuộc thứ tự gọi.

`LongAdder` là trường hợp chuyên biệt, dễ dùng hơn khi chỉ cần cộng số lần.

## 6. Atomic update function phải an toàn khi được gọi lại

Các phương thức như `updateAndGet`, `getAndUpdate` và `accumulateAndGet` cho phép mô tả logic cập nhật bằng hàm. Dưới contention, implementation có thể gọi lại hàm sau khi CAS thất bại.

Vì vậy, hàm cập nhật nên **không có side effect** và có thể được đánh giá nhiều lần:

```java
AtomicInteger balance = new AtomicInteger(100);

int next = balance.updateAndGet(
    new java.util.function.IntUnaryOperator() {
        @Override
        public int applyAsInt(int current) {
            return current - 10;
        }
    }
);
```

Hàm trên chỉ tính giá trị mới từ giá trị hiện tại. Nếu CAS thất bại, nó có thể được gọi lại với giá trị mới.

Không làm side effect bên trong hàm:

```java
// Không nên: callback có thể được gọi nhiều lần khi có contention.
AtomicInteger count = new AtomicInteger();

count.updateAndGet(
    new java.util.function.IntUnaryOperator() {
        @Override
        public int applyAsInt(int current) {
            sendEmail(); // Side effect có thể lặp.
            return current + 1;
        }
    }
);
```

Nếu cần thực hiện side effect đúng một lần, hãy tách nó khỏi callback atomic và thiết kế giao thức riêng để xử lý trường hợp cập nhật thành công, retry hoặc lỗi. Đừng dựa vào số lần callback được gọi để suy ra số lần cập nhật thành công.

Các API update function này có từ Java 8; chúng vẫn hiện hành trong Java hiện đại. Nếu code phải chạy trên Java 5, dùng vòng lặp CAS với hàm tính toán thuần hoặc các phương thức atomic cơ bản tương thích phiên bản đó.

## 7. Giảm contention bằng cách thay đổi cấu trúc dữ liệu

Trước khi thay loại atomic, hãy kiểm tra xem có thể tránh việc mọi thread cùng cập nhật một biến không.

### 7.1. Chia bộ đếm theo nhóm

Thay vì một bộ đếm toàn cục, có thể chia thành nhiều bộ đếm theo tenant, partition, loại event hoặc shard. Mỗi nhóm có điểm cập nhật riêng và chỉ tổng hợp khi cần.

Ví dụ:

```java
ConcurrentMap<String, LongAdder> counters =
        new ConcurrentHashMap<String, LongAdder>();

void record(String category) {
    LongAdder adder = counters.get(category);

    if (adder == null) {
        LongAdder candidate = new LongAdder();
        LongAdder existing = counters.putIfAbsent(category, candidate);
        adder = existing == null ? candidate : existing;
    }

    adder.increment();
}
```

Cách này phân tán contention theo category. Nó cũng làm tăng số object và chi phí quản lý map; nếu category có cardinality rất cao, bộ nhớ có thể tăng đáng kể. Cần có chính sách giới hạn hoặc dọn nhóm không còn sử dụng nếu dữ liệu không có tập key hữu hạn.

### 7.2. Batching: gom nhiều cập nhật thành một lần

Nếu một thread xử lý nhiều event, có thể đếm cục bộ rồi cộng vào bộ đếm chia sẻ theo lô:

```java
final class WorkerCounter {
    private long localCompleted;
    private final LongAdder globalCompleted;

    WorkerCounter(LongAdder globalCompleted) {
        this.globalCompleted = globalCompleted;
    }

    // Mỗi worker sở hữu một WorkerCounter riêng.
    void onRequestCompleted() {
        localCompleted++;

        if (localCompleted >= 100) {
            globalCompleted.add(localCompleted);
            localCompleted = 0;
        }
    }
}
```

Đây là mã minh họa ý tưởng; `localCompleted` phải thuộc riêng một worker hoặc được quản lý bằng cơ chế phù hợp, không chia sẻ mutable counter này giữa các thread.

Batching giảm số lần cập nhật biến chia sẻ, đổi lại số liệu global có độ trễ và có thể mất phần chưa flush nếu worker dừng đột ngột. Với số liệu nghiệp vụ cần độ chính xác bền vững, không thay thế ghi nhận giao dịch bằng bộ đếm trong bộ nhớ.

### 7.3. Dùng biến cục bộ hoặc ThreadLocal có chủ đích

Một bộ đếm cục bộ không cần đồng bộ nếu chỉ một thread sở hữu. Có thể tổng hợp theo chu kỳ hoặc khi worker kết thúc.

`ThreadLocal` giúp gắn dữ liệu với từng thread, nhưng cần quản lý vòng đời khi dùng thread pool lâu sống. Không để dữ liệu theo request tồn tại vô hạn trong thread-local sau khi request hoàn tất. Với bộ đếm phân tán theo worker, cần có cơ chế thu thập và reset rõ ràng.

## 8. False sharing cũng có thể làm giảm khả năng mở rộng

False sharing xảy ra khi các biến độc lập nằm trên cùng cache line. Hai thread cập nhật hai biến khác nhau nhưng cache coherence vẫn phải phối hợp cache line chung.

Ví dụ khái niệm:

```text
Cache line X
+----------------------+----------------------+
| counter của thread A | counter của thread B |
+----------------------+----------------------+
          ^                         ^
        Core A                    Core B

Hai counter khác nhau, nhưng cùng nằm trong một cache line.
```

Đây không phải race condition về logic; mỗi thread có thể cập nhật biến riêng. Vấn đề là cache line bị di chuyển qua lại giữa core do cả hai cùng ghi.

Các lưu ý:

- Không thể suy ra false sharing chỉ từ tên biến hoặc thứ tự khai báo trường.
- Layout object phụ thuộc JVM, phiên bản, kiến trúc và cách cấp phát.
- `LongAdder` dùng các ô nội bộ để giảm contention; chi tiết bố trí là implementation detail.
- Không tự thêm padding thủ công trước khi đo, vì có thể tăng memory footprint mà không cải thiện workload.
- Dùng profiler hoặc benchmark chuyên biệt để xác nhận false sharing trước khi thay thiết kế.

## 9. Khi nào dùng Atomic, LongAdder hay Lock?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một phép tăng hoặc đổi giá trị độc lập | `AtomicInteger`/`AtomicLong` | Thao tác nguyên tử trên một biến |
| Nhiều thread cập nhật bộ đếm thống kê | `LongAdder` | Phân tán cập nhật để giảm điểm nóng |
| Tích lũy max/min hoặc phép kết hợp phù hợp | `LongAccumulator` | Cho phép định nghĩa hàm tích lũy |
| Cập nhật nhiều trường phải nhất quán cùng nhau | `synchronized` hoặc `Lock` | Bảo vệ invariant qua nhiều thao tác |
| Cập nhật immutable state qua một tham chiếu | `AtomicReference` với CAS | Thay toàn bộ snapshot như một đơn vị |
| Critical section có contention cao và logic phức tạp | Đo atomic và lock trên workload thật | Lock có thể hiệu quả hơn CAS retry |
| Chỉ cần map đồng thời theo key | `ConcurrentHashMap` | Có đồng bộ theo cấu trúc map, tránh khóa ngoài không cần thiết |

### 9.1. AtomicReference và immutable state

Nếu nhiều trường cần thay đổi như một đơn vị, có thể đóng gói chúng trong object bất biến rồi dùng `AtomicReference` để thay thế toàn bộ tham chiếu:

```java
final class AccountState {
    final long balance;
    final long version;

    AccountState(long balance, long version) {
        this.balance = balance;
        this.version = version;
    }
}

AtomicReference<AccountState> state =
        new AtomicReference<AccountState>(
            new AccountState(1000, 1)
        );

void deposit(long amount) {
    while (true) {
        AccountState current = state.get();
        AccountState next =
                new AccountState(
                    current.balance + amount,
                    current.version + 1
                );

        if (state.compareAndSet(current, next)) {
            return;
        }
    }
}
```

Mỗi CAS thay thế một snapshot hoàn chỉnh. Reader lấy một tham chiếu và đọc được một trạng thái nhất quán của `balance` cùng `version`.

Tuy nhiên, contention vẫn có thể làm loop retry và tạo nhiều object snapshot bị bỏ đi. Nếu logic cần phối hợp nhiều tài nguyên hoặc side effect bên ngoài, một lock và transaction boundary rõ ràng có thể phù hợp hơn.

### 9.2. Tránh lạm dụng atomic cho invariant nhiều biến

Đoạn sau không atomic dù từng trường là atomic:

```java
if (available.get() > 0) {
    available.decrementAndGet();
    reserved.incrementAndGet();
}
```

Hai thread có thể cùng đọc `available > 0`, rồi cùng giảm. Ngoài ra, giữa decrement và increment, trạng thái tổng thể tạm thời không nhất quán.

Có thể dùng một lock bảo vệ cả hai biến, hoặc đóng gói trạng thái trong một object immutable và CAS trên một `AtomicReference`. Chọn cách nào phải dựa trên độ phức tạp, contention và yêu cầu nhất quán.

## 10. Retry, backoff và spin hint

Một CAS loop tự viết đôi khi cần điều chỉnh khi contention cao. Có một số chiến lược:

- **Retry ngay:** đơn giản, thường phù hợp khi contention thấp hoặc CAS operation ngắn.
- **Backoff:** chờ một khoảng tăng dần hoặc có jitter trước khi thử lại để giảm các thread cùng va chạm.
- **Chuyển sang lock:** nếu contention kéo dài, dùng khóa có thể giảm CPU bị lãng phí cho retry.
- **Giảm chia sẻ:** partition hoặc batching thường giải quyết nguyên nhân gốc tốt hơn điều chỉnh vòng lặp.

Không thêm `Thread.sleep()` hoặc `Thread.yield()` vào mọi lần CAS thất bại theo cảm tính. Chúng thay đổi scheduling và có thể làm latency xấu hơn. Backoff cần được đo trên workload cụ thể.

Trong Java 9 trở lên, `Thread.onSpinWait()` là hint cho JVM/CPU khi thread đang ở một vòng spin ngắn:

```java
while (!conditionMet()) {
    Thread.onSpinWait();
}
```

Đây chỉ là hint tối ưu, không thay đổi tính đúng đắn và không buộc thread nhường CPU. Không dùng spin loop vô hạn để chờ sự kiện có thể đến chậm; khi cần chờ lâu, dùng lock, condition, semaphore, queue hoặc cơ chế blocking phù hợp.

## 11. Đo contention thay vì chỉ nhìn số lần retry

Khi benchmark atomic, cần thu thập những chỉ số có thể giải thích vì sao hiệu năng thay đổi:

- Throughput cập nhật mỗi giây.
- Latency của thao tác hoặc của request chứa thao tác.
- Số thread tham gia và số thread thực sự chạy đồng thời.
- Tỷ lệ reader/writer nếu có cả đọc lẫn ghi.
- CPU utilization và thời gian thread runnable.
- Số lần CAS thất bại nếu thuật toán tự quản lý retry.
- Allocation rate và GC khi dùng immutable snapshot hoặc callback tạo object.
- Mức biến động kết quả giữa các lần chạy.

Không thêm một `AtomicLong failedCas` dùng chung vào chính loop chỉ để đếm retry rồi cho rằng số liệu không ảnh hưởng benchmark. Bộ đếm đo lường đó có thể trở thành một điểm contention mới và làm thay đổi thứ đang được đo.

Nếu cần đếm retry trong thí nghiệm, có thể dùng bộ đếm cục bộ theo thread rồi tổng hợp sau, hoặc chạy một phiên profiling riêng. Ghi rõ instrumentation có mặt trong phép đo hay không.

## 12. Ví dụ JMH: so sánh AtomicLong, LongAdder và synchronized

Microbenchmark JVM dễ sai do JIT compilation, dead-code elimination, warmup, garbage collection và scheduling. Với benchmark Java hiện đại, JMH là công cụ chuyên dụng nên cân nhắc. JMH là thư viện benchmark bên ngoài JDK; `LongAdder` thuộc JDK từ Java 8. Ví dụ dưới đây chạy trên JDK hiện đại và đo throughput của thao tác cập nhật.

Tạo benchmark trong dự án JMH:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Group;
import org.openjdk.jmh.annotations.GroupThreads;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Group)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class AtomicContentionBenchmark {

    private final AtomicLong atomicCounter = new AtomicLong();
    private final LongAdder adderCounter = new LongAdder();
    private long synchronizedCounter;

    @Benchmark
    @Group("atomic")
    @GroupThreads(8)
    public void atomicIncrement() {
        atomicCounter.incrementAndGet();
    }

    @Benchmark
    @Group("adder")
    @GroupThreads(8)
    public void adderIncrement() {
        adderCounter.increment();
    }

    @Benchmark
    @Group("synchronized")
    @GroupThreads(8)
    public void synchronizedIncrement() {
        synchronized (this) {
            synchronizedCounter++;
        }
    }
}
```

Cách đọc ví dụ:

- Mỗi group có tám thread cùng cập nhật một counter dùng chung trong state của group đó.
- Group `atomic` đo `AtomicLong.incrementAndGet()`.
- Group `adder` đo `LongAdder.increment()`.
- Group `synchronized` đo phép tăng được bảo vệ bởi monitor.
- Mỗi biến thể có state riêng theo benchmark group; chúng không cùng cập nhật một counter.
- Kết quả cần được chạy nhiều fork và trên cùng môi trường.

Phép đo này tập trung vào **throughput của cập nhật**. Nó không so sánh đầy đủ chi phí đọc giá trị, semantics của snapshot hoặc yêu cầu nghiệp vụ. `LongAdder.sum()` có đặc tính nhất quán khác với `AtomicLong.get()`, nên nếu ứng dụng thường xuyên đọc sau mỗi lần tăng, cần thêm benchmark phản ánh cả tần suất đọc đó.

### 12.1. Ma trận tải cần khảo sát

Chạy benchmark với nhiều số thread thay vì chỉ một cấu hình:

| Số thread cập nhật | Điều cần quan sát |
| ---: | --- |
| 1 | Overhead cơ bản khi chưa có contention |
| 2 | Bắt đầu có cạnh tranh giữa thread |
| 4 | Khả năng mở rộng trên một số workload phổ biến |
| 8 | Mức tranh chấp cao hơn |
| 16 hoặc nhiều hơn | Xác định điểm bão hòa và hiệu năng khi quá tải |

Số thread phù hợp phụ thuộc số core, quota CPU và workload. Không suy ra kết luận chỉ từ số thread vượt số core.

### 12.2. Warmup, fork và môi trường

Một kết quả có thể tái lập cần ghi:

- Phiên bản JDK và JVM flags.
- CPU, số core và container CPU quota.
- Hệ điều hành, kiến trúc và môi trường chạy.
- Phiên bản JMH và source revision.
- Số fork, warmup iteration, measurement iteration.
- Số thread và cách tổ chức benchmark group.
- Metric, đơn vị và cấu hình đọc/ghi.

Không dùng một vòng lặp `System.nanoTime()` tự viết làm bằng chứng duy nhất. JIT có thể tối ưu code, GC và scheduler có thể làm kết quả dao động, và phép đo có thể vô tình đo overhead của harness thay vì thao tác atomic.

## 13. Cách đọc kết quả và chọn giải pháp

| Quan sát | Cách diễn giải |
| --- | --- |
| AtomicLong tốt ở ít thread nhưng giảm throughput khi thread tăng | Có thể biến dùng chung đã trở thành điểm contention |
| LongAdder cải thiện throughput cập nhật khi contention cao | Phân tán cập nhật có lợi cho workload thống kê |
| LongAdder không cải thiện ở một thread | Overhead cấu trúc phân tán có thể không cần thiết khi không có contention |
| synchronized hoặc ReentrantLock tốt hơn ở contention cao | Chi phí chờ có tổ chức thấp hơn chi phí retry trong workload đó |
| Throughput cao nhưng latency đuôi tăng | Hệ thống có thể xử lý nhiều thao tác tổng thể nhưng một số thread/request phải chờ lâu |
| CPU tăng mạnh mà throughput không tăng | Có thể đang tiêu tốn CPU cho retry hoặc cache-coherence traffic |
| Immutable CAS loop tạo allocation lớn | Snapshot bị tạo lại nhiều lần do retry |
| Chia counter theo key cải thiện kết quả | Một biến toàn cục đã là điểm nóng; phân vùng dữ liệu giúp giảm tranh chấp |

Không có ngưỡng số thread hoặc tỷ lệ contention chung để chọn `LongAdder`, atomic hay lock. Hãy chọn dựa trên semantics chính xác và số đo của workload thật.

### 13.1. Quy trình tối ưu có kiểm soát

1. Xác định biến nào đang được nhiều thread cập nhật.
2. Xác định thao tác cần atomic trên một biến hay invariant nhiều biến.
3. Đo baseline với `AtomicLong`/`AtomicInteger` hoặc lock phù hợp.
4. Tăng số thread và thay đổi tỷ lệ đọc/ghi.
5. Quan sát throughput, latency, CPU và allocation.
6. Nếu chỉ là thống kê, thử `LongAdder`.
7. Nếu có thể phân vùng dữ liệu, thử sharding hoặc batching.
8. Nếu CAS retry kéo dài, so sánh với lock thay vì tự thêm spin/backoff.
9. Kiểm tra correctness sau mỗi thay đổi.
10. Đo lại trên môi trường gần production và ghi rõ trade-off.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng atomic luôn nhanh hơn lock | Bỏ qua chi phí CAS retry và cache coherence | Benchmark cả atomic lẫn lock |
| Tăng số thread để mong throughput luôn tăng | Tăng contention và CPU lãng phí | Tìm điểm bão hòa theo workload |
| Dùng một AtomicLong toàn cục cho thống kê tần suất cao | Một vị trí trở thành điểm nóng | Thử LongAdder hoặc partition |
| Dùng LongAdder để cấp ID duy nhất | `sum()` không phải snapshot atomic cho cập nhật đồng thời | Dùng AtomicLong |
| Dùng update function có side effect | Callback có thể chạy lại khi CAS thất bại | Dùng hàm thuần, side effect sau cập nhật |
| Tự viết CAS loop dù API đã có sẵn | Tăng độ phức tạp và nguy cơ lỗi | Dùng `incrementAndGet`, `updateAndGet` phù hợp |
| Nghĩ CAS loop là wait-free | Một thread có thể thua retry nhiều lần | Đánh giá latency theo thread và contention |
| Thêm sleep/yield sau mỗi lần CAS thất bại | Scheduling và latency có thể xấu hơn | Chỉ thử backoff sau khi đo |
| Dùng spin loop vô hạn cho sự kiện đến chậm | Tiêu thụ CPU không cần thiết | Dùng cơ chế blocking |
| Đếm CAS failure bằng một atomic counter dùng chung | Bộ đếm đo trở thành điểm contention mới | Đếm cục bộ hoặc profiling riêng |
| Tự padding object để chữa false sharing | Tăng bộ nhớ và phụ thuộc layout JVM | Xác nhận bằng profiler trước |
| Chỉ đo throughput | Bỏ sót tail latency và starvation | Đo latency và phân bố theo nhóm |
| Benchmark các biến thể có semantics khác nhau | Kết quả không thể so sánh | Giữ cùng workload và invariant |

## 15. Bài tập tự kiểm tra

1. Vì sao hai thread cùng đọc một giá trị trước CAS có thể chỉ có một thread thành công?
2. Khi CAS thất bại, code cập nhật dựa trên giá trị mới thường phải làm gì?
3. Vì sao CAS retry có thể làm CPU tăng nhưng throughput không tăng tương ứng?
4. Cache coherence ảnh hưởng thế nào khi nhiều core cùng ghi một biến atomic?
5. Lock có thể nhanh hơn CAS loop trong tình huống nào?
6. Phân biệt lock-free và wait-free.
7. Vì sao một thread vẫn có thể bị starvation trong thuật toán lock-free?
8. `LongAdder` giải quyết vấn đề nào của bộ đếm chia sẻ?
9. Vì sao `LongAdder.sum()` không phù hợp để cấp ID duy nhất?
10. Vì sao callback truyền cho `updateAndGet` phải tránh side effect?
11. Batching giảm contention bằng cách nào và có trade-off gì?
12. False sharing khác race condition như thế nào?
13. Khi nào dùng `AtomicReference` với immutable snapshot?
14. Vì sao không nên đếm retry bằng một atomic counter toàn cục trong chính benchmark?
15. JMH giúp kiểm soát những yếu tố nào khi đo contention?

**Gợi ý đáp án:**

1. CAS chỉ cập nhật nếu giá trị thực tế vẫn bằng giá trị kỳ vọng; sau lần thành công đầu, giá trị đã đổi.
2. Đọc lại, tính giá trị mới rồi thử CAS với kỳ vọng mới.
3. Nhiều thread lặp lại thao tác không thành công, tiêu thụ chu kỳ CPU và tranh chấp cache line.
4. Cache line có thể phải chuyển quyền sở hữu giữa các core, làm tăng độ trễ.
5. Khi contention kéo dài và critical section đủ lớn, chờ trên lock có thể ít tốn CPU hơn việc nhiều thread liên tục retry.
6. Lock-free bảo đảm tiến triển của toàn hệ thống; wait-free bảo đảm mỗi thread hoàn tất trong số bước hữu hạn được giới hạn.
7. Các thread khác có thể liên tục thắng CAS trước thread đó.
8. Phân tán cập nhật bộ đếm để giảm tranh chấp trên một ô duy nhất.
9. `sum()` không phải snapshot atomic khi các thread vẫn cập nhật; dùng `AtomicLong` cho giá trị tuần tự chính xác.
10. Callback có thể được gọi nhiều lần khi CAS thất bại, nên side effect có thể lặp.
11. Gom nhiều cập nhật cục bộ thành một lần cập nhật chia sẻ; đổi lại số liệu global có độ trễ và có thể mất phần chưa flush.
12. False sharing là tranh chấp cache line giữa biến độc lập; race condition là truy cập đồng thời không được đồng bộ đúng dẫn tới kết quả logic không an toàn.
13. Khi nhiều trường phải được quan sát như một trạng thái nhất quán và có thể thay toàn bộ snapshot bằng một CAS.
14. Bộ đếm dùng chung làm thay đổi chính contention cần đo và gây sai lệch kết quả.
15. Warmup, fork, measurement, thread group và benchmark mode; vẫn cần workload đại diện và môi trường tương đương.

## 16. Tài liệu tham khảo

- [Java SE API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): các thao tác atomic trên số nguyên.
- [Java SE API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): cập nhật atomic trên long và CAS.
- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): cập nhật tham chiếu và hàm update.
- [Java SE API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm hiệu năng cao dưới contention và semantics của sum.
- [Java SE API — LongAccumulator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html): phép tích lũy kết hợp có thể mở rộng.
- [OpenJDK JMH](https://github.com/openjdk/jmh): công cụ benchmark JVM với warmup, fork và các chế độ đo.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): quan hệ bộ nhớ và đồng bộ hóa.

**Ghi nhớ:** Atomic bảo đảm thao tác nguyên tử trên biến, nhưng contention vẫn có chi phí. CAS loop có thể phải thử lại nhiều lần; cache coherence và điểm nóng chia sẻ có thể giới hạn throughput. Dùng `AtomicLong` khi cần giá trị atomic chính xác, `LongAdder` cho bộ đếm thống kê có nhiều cập nhật, và lock khi cần bảo vệ invariant phức tạp hoặc CAS retry quá tốn kém. Hãy benchmark workload thật, đo cả throughput lẫn latency và kiểm tra correctness trước khi chọn giải pháp.
