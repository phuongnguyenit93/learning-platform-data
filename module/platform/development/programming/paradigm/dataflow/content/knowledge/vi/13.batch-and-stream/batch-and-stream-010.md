# Giới hạn thao tác toàn cục trên đầu vào không kết thúc

Trong **dataflow programming**, một pipeline streaming có thể nhận dữ liệu liên tục mà không có tín hiệu kết thúc tự nhiên. Nguồn sự kiện, telemetry, log hoặc thay đổi trạng thái có thể hoạt động nhiều ngày hoặc lâu hơn. Trong một số trường hợp, ta chỉ muốn xử lý **N phần tử đầu tiên**, chỉ thực hiện tối đa **N thao tác**, hoặc dừng một nhánh sau khi đã thu đủ số kết quả cần thiết.

Đây là bài toán **giới hạn toàn cục (global limit)** trên một luồng không kết thúc. Bộ đếm phải áp dụng xuyên suốt subscription hoặc workflow; nó không được tự đặt lại sau mỗi batch, mỗi partition hay mỗi cửa sổ thời gian trừ khi nghiệp vụ yêu cầu như vậy. Khi đạt giới hạn, pipeline cần dừng nhận hoặc dừng phát thêm dữ liệu theo đúng hợp đồng, đồng thời xử lý các tác vụ đang chạy và tín hiệu hủy.

Bài học này phân biệt global limit với giới hạn theo batch/window, làm rõ giới hạn đang đếm đầu vào, thao tác được nhận hay kết quả thành công, và phân tích các vấn đề về thứ tự, concurrency, cancellation và thực thi phân tán. Ví dụ Java dùng `Flow` để minh họa việc nhận đúng một prefix hữu hạn từ nguồn không kết thúc.

## 1. Bài toán: nguồn không kết thúc nhưng công việc có giới hạn

Giả sử một hệ thống nhận sự kiện cảm biến liên tục. Một tác vụ kiểm tra chỉ cần xử lý 100 sự kiện đầu tiên sau khi được kích hoạt rồi kết thúc. Nguồn vẫn hoạt động và có thể tiếp tục phát hàng triệu sự kiện.

```mermaid
flowchart LR
    S["Infinite source"] --> L["Global take(100)"]
    L --> P["Process first 100"]
    P --> R["Result / complete"]
    L -. "cancel upstream" .-> S
```

Toán tử giới hạn cần làm ba việc:

1. Theo dõi số phần tử hoặc thao tác đã được tính vào giới hạn.
2. Không cho phép phần tử vượt quá giới hạn đi vào phạm vi công việc bị giới hạn.
3. Khi đạt N, dừng upstream nếu có thể và kết thúc nhánh downstream theo semantics đã chọn.

Với `take(N)`, kết quả là prefix tối đa N phần tử của luồng theo thứ tự quan sát được. Nếu nguồn có ít hơn N phần tử và kết thúc, kết quả chứa tất cả phần tử đó. Nếu nguồn không kết thúc và có ít nhất N phần tử, nhánh `take` có thể hoàn tất ngay sau khi nhận phần tử thứ N.

**Nguồn không kết thúc không có nghĩa mọi nhánh của pipeline phải chạy mãi.** Một toán tử giới hạn có thể tạo ra một nhánh hữu hạn từ nguồn dài hạn.

## 2. "Global" nghĩa là gì?

Global limit dùng một ngân sách đếm chung cho toàn bộ phạm vi được chỉ định. Ví dụ, nếu giới hạn là 100 thì tổng số phần tử được chấp nhận vào thao tác không vượt quá 100, bất kể chúng đến từ batch nào hoặc partition nào.

| Kiểu giới hạn | Phạm vi đếm | Ví dụ |
| --- | --- | --- |
| Global limit | Toàn bộ subscription/job/scope | Chỉ xử lý 100 sự kiện đầu tiên của một lần chạy |
| Per-batch limit | Đặt lại ở mỗi batch | Mỗi batch tối đa 100 bản ghi |
| Per-window limit | Đặt lại ở mỗi cửa sổ | Mỗi phút lấy tối đa 100 sự kiện |
| Per-key limit | Bộ đếm riêng theo khóa | Mỗi customer tối đa 10 thao tác |
| Per-partition limit | Bộ đếm riêng theo partition | Mỗi partition xử lý tối đa 100 phần tử |
| Rate limit | Giới hạn theo thời gian | Tối đa 100 request/giây |

Các khái niệm này không thể thay thế nhau. Global limit 100 cho cả job khác với 100 phần tử mỗi phút; per-partition limit 100 trên 8 partition có thể cho phép tổng cộng 800 phần tử.

### Ví dụ: global và per-batch

Giả sử nguồn vô hạn được chia thành batch 50 phần tử:

```text
Batch 1: 50 phần tử
Batch 2: 50 phần tử
Batch 3: 50 phần tử
...```

- Global limit 100: lấy 50 phần tử của batch 1 và 50 phần tử đầu của batch 2; dừng sau tổng 100.
- Per-batch limit 100: mỗi batch 50 phần tử đều được xử lý; tổng không có giới hạn hữu hạn.
- Per-window limit 100/phút: mỗi phút có thể xử lý tối đa 100 phần tử; sau một giờ giới hạn tổng có thể lên đến 6.000.

Nếu bộ đếm bị tạo lại bên trong callback xử lý từng batch, đó không còn là global limit.

## 3. Phải xác định chính xác đang giới hạn điều gì

"Tối đa N" có thể mang nhiều nghĩa khác nhau. Trước khi triển khai, hãy chọn một đại lượng rõ ràng:

| Loại giới hạn | Đếm tại thời điểm nào? | Ý nghĩa |
| --- | --- | --- |
| Input limit | Khi phần tử được lấy từ nguồn | Tối đa N đầu vào được tiêu thụ |
| Admission limit | Khi phần tử được nhận vào phạm vi xử lý | Tối đa N phần tử được chấp nhận |
| Operation-attempt limit | Ngay trước mỗi lần gọi thao tác | Tối đa N lần thử thực hiện |
| Success limit | Khi thao tác hoàn tất thành công | Thu tối đa N kết quả thành công |
| Output limit | Khi phần tử được phát xuống downstream | Phát tối đa N kết quả |
| Unique-item limit | Khi một ID nghiệp vụ mới được ghi nhận | Tối đa N đối tượng khác nhau |

Ví dụ, pipeline có filter:

```mermaid
flowchart LR
    S["Source"] --> F["filter(valid)"]
    F --> L["take(100)"]
    L --> P["Expensive operation"]
    P --> O["Output"]
```

Trong sơ đồ này, giới hạn đếm 100 **phần tử hợp lệ sau filter**. Nguồn có thể phải phát nhiều hơn 100 phần tử để tìm đủ 100 phần tử hợp lệ.

Nếu đặt giới hạn trước filter:

```text
Source -> take(100) -> filter(valid)
```

thì chỉ 100 phần tử đầu vào đầu tiên được kiểm tra; số phần tử hợp lệ đầu ra có thể ít hơn 100.

Vị trí của limit trong đồ thị làm thay đổi ngữ nghĩa và chi phí. Đặt limit trước bước tốn kém thường giúp tránh xử lý thừa, nhưng phải bảo đảm đúng điều kiện nghiệp vụ.

### Retry có tính vào giới hạn không?

Nếu một phần tử được thử ba lần, có ít nhất hai cách đếm:

- **Giới hạn số lần thử:** ba lần gọi đều tiêu thụ ngân sách.
- **Giới hạn số phần tử nghiệp vụ:** cả ba lần retry vẫn thuộc một item; chỉ item mới tiêu thụ một slot.

Tương tự, giới hạn N lần gọi API khác với giới hạn N đơn hàng thành công. Cần ghi rõ retry có tiêu thụ ngân sách hay không và dùng idempotency key nếu thao tác có side effect.

## 4. Semantics của take/limit trên stream vô hạn

Với một luồng có thứ tự:

```text
Input:  1, 2, 3, 4, 5, 6, 7, 8, ...
take(5)
Output: 1, 2, 3, 4, 5
```

Sau khi phát phần tử thứ 5, toán tử `take(5)` không cần chờ nguồn hoàn tất. Nó có thể:

1. Đánh dấu giới hạn đã đạt.
2. Không chuyển thêm phần tử xuống downstream.
3. Gửi tín hiệu cancel đến subscription upstream.
4. Phát completion xuống downstream nếu nó là một toán tử trung gian có trách nhiệm kết thúc nhánh.

Một subscriber ở cuối pipeline khi tự hủy subscription sẽ không nhất thiết nhận `onComplete` từ upstream. **Cancel là yêu cầu dừng nhận dữ liệu, không phải tín hiệu hoàn tất bình thường.** Một toán tử `take` có thể chủ động hoàn tất phía downstream sau khi đã phát đủ N phần tử, nhưng phải xử lý riêng hai phía của subscription.

### N bằng 0

`take(0)` không phát phần tử nào. Một triển khai đúng nên kết thúc nhánh ngay và hủy upstream nếu nhánh này không còn nhu cầu dữ liệu. Không nên request một phần tử rồi mới nhận ra giới hạn bằng 0.

### N lớn hơn số phần tử có thể có

Nếu nguồn hữu hạn có 20 phần tử và limit là 100, toán tử phát 20 phần tử rồi nhận completion tự nhiên từ nguồn. Kết quả không cần chờ đủ 100.

Nếu nguồn không kết thúc nhưng chỉ có 50 phần tử thỏa filter và limit yêu cầu 100 phần tử hợp lệ, nhánh sẽ tiếp tục chờ dữ liệu; nó không thể tự hoàn tất chỉ vì tốc độ đến thấp.

## 5. Global limit khác window limit và batch limit

### Global limit

Bộ đếm sống xuyên suốt một subscription hoặc scope:

```text
processedTotal = 0
for each incoming item:
    if processedTotal == N:
        stop
    process(item)
    processedTotal += 1
```

### Per-window limit

Bộ đếm đặt lại ở mỗi window:

```text
on window start:
    windowCount = 0

for each item in current window:
    if windowCount < N:
        process(item)
        windowCount += 1
```

### Per-batch limit

Bộ đếm đặt lại khi bắt đầu batch mới. Điều này phù hợp nếu mỗi batch là một đơn vị nghiệp vụ độc lập, nhưng không thể dùng để bảo đảm tổng số thao tác của cả job.

| Yêu cầu | Cơ chế phù hợp |
| --- | --- |
| Chỉ lấy 1.000 sự kiện đầu tiên kể từ lúc job khởi chạy | Global take(1.000) |
| Mỗi phút lấy tối đa 1.000 sự kiện | Per-window limit |
| Mỗi trang xử lý tối đa 100 dòng | Per-page/per-batch limit |
| Mỗi khách hàng tối đa 5 thao tác | Per-key budget |
| Tối đa 500 request trong bất kỳ 1 giây nào | Rate limiter có window/token bucket |

## 6. Thứ tự và concurrency: phần tử nào được tính trước?

Trên một subscription tuần tự có thứ tự xác định, global limit N thường có nghĩa là N phần tử đầu tiên theo thứ tự của nguồn.

Khi xử lý song song, nhiều phần tử có thể đến hoặc được kiểm tra đồng thời. Nếu chỉ dùng biến đếm thường:

```java
if (count < limit) {
    count++;
    process(item);
}
```

nhiều worker có thể cùng đọc một giá trị `count` trước khi tăng, dẫn đến vượt giới hạn hoặc race condition.

### Atomic counter cũng cần dùng đúng cách

Dùng `getAndIncrement()` rồi kiểm tra có thể giúp xác định slot:

```java
long slot = counter.getAndIncrement();
if (slot < limit) {
    process(item);
}
```

Nhưng counter vẫn tăng cho mọi item bị từ chối, có thể overflow trong luồng vô hạn rất dài và không hoàn lại slot nếu item không được nhận. Nếu chỉ cần reservation tối đa N slot, một vòng compare-and-set (CAS) có giới hạn rõ ràng hơn:

```java
boolean tryReserve(AtomicLong admitted, long limit) {
    while (true) {
        long current = admitted.get();
        if (current >= limit) {
            return false;
        }
        if (admitted.compareAndSet(current, current + 1)) {
            return true;
        }
    }
}
```

CAS bảo đảm chỉ có tối đa N lượt reservation thành công trong một JVM, miễn là counter chỉ được thay đổi theo giao thức này. Cần quyết định slot được giữ đến khi nào và có được hoàn lại khi task bị hủy trước khi bắt đầu hay không.

### Reservation trước hay đếm sau?

- **Reserve trước khi gọi thao tác:** bảo đảm không khởi chạy quá N thao tác; slot được cấp nguyên tử trước side effect.
- **Đếm sau khi thành công:** bảo đảm tối đa N kết quả thành công được ghi nhận, nhưng có thể đã có nhiều hơn N thao tác chạy đồng thời.
- **Đếm khi phát output:** bảo đảm downstream nhận tối đa N output, nhưng công việc upstream có thể đã tiêu tốn tài nguyên hoặc thực hiện side effect.

Nếu yêu cầu là "không gọi API quá 100 lần", phải reserve trước mỗi lần gọi. Nếu yêu cầu là "chỉ hiển thị tối đa 100 kết quả", có thể giới hạn ở đầu ra, nhưng vẫn nên giới hạn công việc upstream để tránh lãng phí.

## 7. Fan-out: một input tạo nhiều thao tác

Một phần tử đầu vào có thể tạo nhiều task con. Khi đó phải xác định limit áp dụng cho **parent**, **child** hay **tổng operation**.

Ví dụ một đơn hàng có 10 dòng hàng:

```text
Global limit = 100 operations

Order A -> 10 line tasks
Order B -> 20 line tasks
Order C -> 80 line tasks
```

Nếu limit đếm parent order, ba đơn hàng tiêu thụ 3 slot. Nếu limit đếm child operation, A và B đã dùng 30 slot; C chỉ có thể được cấp tối đa 70 slot còn lại. Nếu một parent chỉ được xử lý trọn vẹn hoặc bỏ toàn bộ, phải reserve ngân sách cho cả nhóm trước khi mở rộng.

Một số lựa chọn:

| Chính sách | Hành vi |
| --- | --- |
| Limit parent | Mỗi input cha tiêu thụ một slot, bất kể số con |
| Limit child | Mỗi task con tiêu thụ một slot |
| Atomic group reservation | Chỉ mở rộng parent nếu reserve được toàn bộ số slot cần thiết |
| Partial fan-out | Tạo tối đa số child còn budget và đánh dấu kết quả một phần |
| Weighted budget | Task đắt hơn tiêu thụ nhiều đơn vị ngân sách |

Không nên âm thầm cắt bớt child nếu nghiệp vụ cần xử lý đủ mọi dòng hàng. Khi không đủ budget, phải trả trạng thái rõ như `REJECTED_LIMIT`, `PARTIAL` hoặc đưa phần còn lại sang workflow khác.

## 8. Nhiều partition: giới hạn cục bộ không phải giới hạn toàn cục

Giả sử nguồn được chia thành 8 partition và mỗi worker có counter riêng bằng 100. Tổng số phần tử có thể được xử lý là:

\[
8\times100=800,
\]

không phải 100 trên toàn job.

Để bảo đảm global limit N trong hệ phân tán, cần một cơ chế ngân sách chung:

```mermaid
flowchart TD
    C["Global coordinator / budget"] --> W1["Worker 1"]
    C --> W2["Worker 2"]
    C --> W3["Worker 3"]
    C --> WN["Worker N"]
    W1 --> S["Shared limit N"]
    W2 --> S
    W3 --> S
    WN --> S
```

Các cách thường dùng:

- **Central atomic reservation:** worker xin slot từ coordinator hoặc storage có phép cập nhật nguyên tử.
- **Static quota:** chia trước N slot cho các partition sao cho tổng quota bằng N.
- **Leased quota:** coordinator cấp một lô slot cho worker; worker dùng dần và trả phần chưa dùng theo giao thức lease.
- **Transactional counter:** cập nhật counter trong transaction cùng với việc ghi nhận thao tác, nếu storage hỗ trợ.

Static quota đơn giản và tránh tranh chấp coordinator, nhưng có thể để dư slot ở partition ít dữ liệu trong khi partition khác hết quota. Lease tăng hiệu quả nhưng cần xử lý worker chết, lease hết hạn và slot đã dùng nhưng chưa được xác nhận.

### "First N" phân tán có thể không xác định

Nếu nhiều partition phát đồng thời, "N phần tử đầu tiên" có thể có hai nghĩa:

1. **N phần tử đầu tiên coordinator quan sát được:** kết quả phụ thuộc network delay và lịch worker.
2. **N phần tử sớm nhất theo event time hoặc sequence nghiệp vụ:** cần quy tắc sắp thứ tự, watermark hoặc cơ chế đồng bộ giữa partition.

Global counter có thể bảo đảm tổng số slot không vượt N, nhưng không tự xác định phần tử nào là "đầu tiên" theo thời gian nghiệp vụ. Nếu cần deterministic first-N, phải định nghĩa thứ tự chung trước khi cấp slot; điều này có thể làm tăng latency vì coordinator phải chờ dữ liệu từ partition chậm.

## 9. Cancellation và công việc đang in-flight

Khi limit đạt N, toán tử có thể hủy subscription upstream. Tuy nhiên, cancellation thường là tín hiệu hợp tác (cooperative):

- Upstream cần kiểm tra trạng thái hủy và ngừng tạo thêm dữ liệu.
- Các phần tử đã được phát hoặc đang nằm trong buffer có thể vẫn tồn tại.
- Task đã bắt đầu có thể không dừng ngay, nhất là khi đang gọi I/O không hỗ trợ cancellation.
- Callback có thể đến sau khi limit đã đạt; downstream phải bỏ qua output vượt giới hạn.
- Tài nguyên như connection, file handle hoặc permit phải được giải phóng.

Nếu upstream prefetch 1.000 phần tử trong khi limit chỉ còn 5, có thể có nhiều phần tử đã được lấy khỏi nguồn trước khi cancellation lan đến. Một toán tử có thể giảm prefetch hoặc chỉ request phần còn lại để hạn chế phần việc thừa.

**Cancel không đồng nghĩa rollback.** Nếu một trong các N thao tác đã ghi dữ liệu hoặc gửi thanh toán, hủy subscription không tự đảo ngược side effect đó. Cần transaction, idempotency hoặc compensating action nếu nghiệp vụ yêu cầu.

## 10. Ví dụ Java: lấy đúng N phần tử từ nguồn không kết thúc

Java `Flow` cung cấp `Publisher`, `Subscriber` và `Subscription`, nhưng không có sẵn một toán tử `take(N)` trong API chuẩn. Ví dụ sau tạo một publisher đếm vô hạn và một subscriber yêu cầu tối đa N phần tử, sau đó hủy subscription.

Đây là publisher đồng bộ tối giản để minh họa semantics. Một publisher production cần xử lý concurrency, serialization callback, demand overflow và cancellation theo đầy đủ hợp đồng Reactive Streams/`Flow`.

```java
import java.util.concurrent.Flow;

public class GlobalTakeDemo {
    static final class InfiniteCounterPublisher
            implements Flow.Publisher<Long> {
        @Override
        public void subscribe(Flow.Subscriber<? super Long> subscriber) {
            subscriber.onSubscribe(new Flow.Subscription() {
                private long next = 1;
                private boolean cancelled;

                @Override
                public synchronized void request(long n) {
                    if (cancelled) {
                        return;
                    }
                    if (n <= 0) {
                        cancelled = true;
                        subscriber.onError(
                                new IllegalArgumentException(
                                        "request must be positive"));
                        return;
                    }

                    for (long emitted = 0;
                         emitted < n && !cancelled;
                         emitted++) {
                        subscriber.onNext(next++);
                    }
                }

                @Override
                public synchronized void cancel() {
                    cancelled = true;
                }
            });
        }
    }

    static final class FirstNSubscriber
            implements Flow.Subscriber<Long> {
        private final long limit;
        private long received;
        private Flow.Subscription subscription;

        FirstNSubscriber(long limit) {
            if (limit < 0) {
                throw new IllegalArgumentException(
                        "limit must not be negative");
            }
            this.limit = limit;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            if (limit == 0) {
                subscription.cancel();
                System.out.println("limit reached: 0");
                return;
            }
            subscription.request(limit);
        }

        @Override
        public void onNext(Long value) {
            received++;
            System.out.println("received=" + value);

            if (received == limit) {
                subscription.cancel();
                System.out.println("limit reached: " + received
                        + "; upstream cancelled");
            }
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("stream failed: " + error);
        }

        @Override
        public void onComplete() {
            System.out.println("upstream completed naturally");
        }
    }

    public static void main(String[] args) {
        long globalLimit = 5;
        new InfiniteCounterPublisher().subscribe(
                new FirstNSubscriber(globalLimit));
    }
}
```

Lưu thành `GlobalTakeDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac GlobalTakeDemo.java
java GlobalTakeDemo
```

Kết quả:

```text
received=1
received=2
received=3
received=4
received=5
limit reached: 5; upstream cancelled
```

Publisher không phát `onComplete` vì nguồn vốn không kết thúc tự nhiên; subscriber đã chủ động cancel sau phần tử thứ năm. Một toán tử `take` đầy đủ nếu đứng giữa hai stage sẽ còn phải phát completion xuống downstream của nó.

### Điều gì bảo đảm không vượt limit trong ví dụ?

- Subscriber chỉ request đúng N phần tử.
- Publisher phát theo demand và kiểm tra cờ `cancelled` trước mỗi lần phát.
- Khi nhận đủ N, subscriber gọi `cancel()` ngay trong callback.
- Vòng phát của publisher dừng vì cờ hủy đã được đặt.

Ví dụ này xử lý một subscriber và callback đồng bộ; không dùng để thay thế một thư viện reactive đã được kiểm chứng. Với nhiều worker, cần một bộ đếm atomic hoặc coordinator chung thay cho biến `received` cục bộ.

## 11. Ví dụ CAS: reserve tối đa N thao tác trong một JVM

Nếu nhiều thread cùng nhận input và chỉ được phép khởi chạy tối đa N thao tác, có thể reserve slot bằng `AtomicLong`:

```java
import java.util.concurrent.atomic.AtomicLong;

public class GlobalBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    public GlobalBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    public boolean tryReserve() {
        while (true) {
            long current = reserved.get();
            if (current >= limit) {
                return false;
            }
            if (reserved.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public long reservedCount() {
        return reserved.get();
    }
}
```

Trước khi gọi thao tác:

```java
if (budget.tryReserve()) {
    performOperation(item);
} else {
    rejectOrStop(item);
}
```

Đây là ví dụ dùng chung một instance `GlobalBudget` cho các worker trong cùng JVM. Counter không được reset theo batch nếu muốn global limit. Mỗi slot được reserve một lần và không tự trả lại sau khi thao tác thất bại; đó là semantics **giới hạn số lần được nhận/thử**. Nếu muốn chỉ đếm thao tác thành công, phải thiết kế state khác để phân biệt reserved, succeeded và failed.

CAS bảo vệ giới hạn trong một process, không phải toàn cluster. Nếu nhiều instance có counter riêng bằng N, tổng số reservation vẫn có thể vượt N.

## 12. Giới hạn theo số thành công và giới hạn theo số lần thử

Giả sử cần tối đa 100 thao tác thành công:

- Nếu reserve 100 slot và 10 thao tác thất bại, chỉ còn tối đa 90 thành công nếu không cấp lại slot.
- Nếu cấp lại slot khi thất bại, tổng số lần thử có thể lớn hơn 100 nhưng số thành công vẫn không vượt 100.
- Nếu nhiều thao tác đang chạy song song và chỉ kiểm tra counter sau khi thành công, có thể có hơn 100 thao tác đã thực thi trước khi phát hiện đủ 100 success.

Do đó, "tối đa 100 thành công" và "tối đa 100 lần thực thi" là hai hợp đồng khác nhau.

| Hợp đồng | Cách cấp slot |
| --- | --- |
| Tối đa N lần thử | Reserve trước mỗi attempt; không trả slot khi thất bại |
| Tối đa N input được nhận | Reserve khi admission; retry cùng input theo policy riêng |
| Tối đa N success | Ghi nhận/commit success atomically và chặn output vượt N; side effect đã chạy không tự rollback |
| Tối đa N output | Đếm trước khi emit; discard output vượt limit |
| Tối đa N unique IDs | Reserve theo khóa duy nhất bằng storage/transaction phù hợp |

Nếu thao tác có side effect, cần quyết định slot được tiêu thụ tại thời điểm **admission**, **bắt đầu attempt** hay **commit thành công**. Không rõ điểm này sẽ dẫn đến đếm sai khi retry, timeout hoặc crash.

## 13. Giới hạn toàn cục trong hệ phân tán

Trong distributed dataflow, worker có thể chạy trên nhiều process hoặc máy. Một biến atomic trong mỗi worker không đủ để bảo đảm một ngân sách toàn cục.

### Central reservation

Coordinator hoặc storage cung cấp thao tác nguyên tử:

```text
tryReserve(jobId, limit):
    atomically:
        if reserved[jobId] >= limit:
            return DENIED
        reserved[jobId] += 1
        return GRANTED
```

Worker chỉ chạy thao tác sau khi nhận `GRANTED`. Cách này bảo đảm tổng reservation không vượt N nếu thao tác reservation thực sự atomic và mọi worker dùng cùng coordinator.

Đánh đổi là coordinator có thể trở thành bottleneck hoặc điểm lỗi. Có thể cấp lease theo lô để giảm số lần gọi, nhưng cần xử lý lease hết hạn, worker chết và slot đã dùng nhưng chưa ghi nhận.

### Static quota theo partition

Có thể chia N thành quota \(N_i\) cho từng partition:

\[
\sum_{i=1}^{P}N_i=N.
\]

Ví dụ N=1.000 và 4 partition, mỗi partition nhận 250 slot. Cách này bảo đảm tổng không vượt 1.000 mà không cần tranh chấp mỗi lần. Nhưng nếu partition 0 có nhiều dữ liệu còn partition 1 ít dữ liệu, quota dư ở partition 1 không tự chuyển sang partition 0.

### Exactly-once không tự đến từ global counter

Worker có thể reserve slot, thực hiện side effect, rồi crash trước khi lưu kết quả. Khi retry, hệ thống phải biết reservation đó đã được sử dụng chưa. Cần kết hợp reservation ID, idempotency key, transaction hoặc trạng thái bền vững để tránh vừa tiêu thụ hai slot vừa lặp side effect.

## 14. Limit, filter, map, flatMap và aggregate

Vị trí của limit ảnh hưởng số lượng dữ liệu được xử lý:

| Pipeline | Ý nghĩa |
| --- | --- |
| `source → take(N) → map` | Tối đa N input được map |
| `source → filter(P) → take(N)` | Tìm tối đa N input thỏa P; có thể đọc hơn N input |
| `source → take(N) → filter(P)` | Chỉ kiểm tra N input đầu; output có thể ít hơn N |
| `source → flatMap(f) → take(N)` | Tối đa N output sau khi mở rộng; parent cuối có thể bị cắt giữa các child |
| `source → take(N) → flatMap(f)` | Tối đa N parent, nhưng có thể tạo nhiều hơn N child output |
| `source → take(N) → aggregate` | Aggregate chỉ trên prefix N phần tử |

Một số toán tử cần toàn bộ input mới tạo được kết quả, như sort toàn cục hoặc tính tổng cuối cùng trên một stream không kết thúc. Những toán tử đó không thể tự hoàn tất nếu nguồn không kết thúc. Đặt `take(N)` trước chúng tạo ra một input hữu hạn; đặt sau chúng không giải quyết việc toán tử upstream đang chờ toàn bộ stream.

## 15. Quan sát và kiểm thử global limit

Các metric nên phân biệt rõ loại bộ đếm:

- `limit_input_seen_total`: tổng input đã quan sát.
- `limit_reserved_total`: số slot đã cấp.
- `limit_operation_started_total`: số attempt đã bắt đầu.
- `limit_success_total`: số thao tác thành công.
- `limit_output_emitted_total`: số output đã phát.
- `limit_rejected_total`: số input bị từ chối vì hết budget.
- `limit_cancelled_total`: số subscription/task bị hủy.
- `limit_in_flight`: số thao tác đang chạy.

Kiểm thử nên bao gồm:

| Ca kiểm thử | Kết quả cần xác nhận |
| --- | --- |
| Limit bằng 0 | Không request hoặc xử lý input |
| Limit bằng 1 | Chỉ nhận/phát một phần tử |
| N nhỏ hơn lượng dữ liệu | Dừng sau N theo semantics |
| N lớn hơn nguồn hữu hạn | Phát hết nguồn rồi complete tự nhiên |
| N trên nguồn vô hạn | Hủy upstream khi đủ N |
| Filter trước limit | Có thể đọc nhiều hơn N input để tìm N match |
| Nhiều worker cùng reserve | Tổng reservation không vượt N |
| Retry | Counter phản ánh đúng attempts hoặc unique items theo hợp đồng |
| Fan-out | Limit áp dụng đúng cho parent hay child |
| Nhiều partition | Tổng quota toàn cục không vượt N |
| Cancel khi có task in-flight | Không phát output vượt N; side effect được xử lý theo policy |

Đừng chỉ kiểm tra số output. Cần xác nhận upstream có thực sự dừng tạo dữ liệu, số thao tác side effect không vượt giới hạn, và phần việc đang chạy được xử lý đúng khi cancellation xảy ra.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đặt counter bên trong mỗi batch | Bộ đếm reset; tổng vượt global limit | Đặt counter ở scope của job/subscription |
| Dùng counter riêng trên từng partition | Tổng có thể bằng N nhân số partition | Coordinator chung hoặc quota có tổng bằng N |
| Check rồi increment không nguyên tử | Nhiều worker cùng nhận slot cuối | CAS, semaphore hoặc transaction |
| Đếm output nhưng muốn giới hạn side effect | Thao tác thừa đã xảy ra trước khi bị bỏ output | Reserve trước side effect |
| Cancel nhưng upstream không hợp tác | Nguồn vẫn tiếp tục tạo công việc | Truyền cancellation đến nguồn và kiểm tra trạng thái |
| Nhầm cancel với complete | Đợi `onComplete` từ nguồn vô hạn và chờ mãi | Phân biệt terminal signal của downstream với upstream cancellation |
| Retry không có semantics | Không rõ retry tiêu thụ slot hay không | Định nghĩa attempt/item/success budget |
| Limit sau flatMap nhưng muốn giới hạn parent | Một parent có thể sinh quá nhiều child | Đặt limit trước flatMap hoặc dùng budget cho child |
| Dùng take sau sort trên stream vô hạn | Sort chờ nguồn kết thúc nên take không chạy | Giới hạn trước sort hoặc dùng window/top-K có semantics rõ |
| Dùng first-N phân tán nhưng không định nghĩa thứ tự | Kết quả thay đổi theo network/scheduler | Định nghĩa arrival order hoặc event-time ordering |

## 17. Bài tập áp dụng

### Bài 1 — Global hay per-window?

Một job đọc telemetry không kết thúc và yêu cầu chỉ xử lý 10.000 sự kiện đầu tiên kể từ lúc job khởi chạy. Có nên reset counter mỗi phút không?

**Gợi ý:** Không. Reset mỗi phút tạo per-window limit; global counter phải tồn tại xuyên suốt job.

### Bài 2 — Filter trước take

Nguồn phát liên tục 1.000 sự kiện, chỉ 10% thỏa predicate. Muốn lấy 100 sự kiện hợp lệ đầu tiên, cần đặt limit ở đâu?

**Gợi ý:** `filter(P) → take(100)`. Hệ thống có thể cần đọc khoảng 1.000 input để tìm đủ 100 match; đây chỉ là kỳ vọng theo tỷ lệ trung bình, không phải bảo đảm.

### Bài 3 — Nhiều partition

Có 5 partition, mỗi partition được cấu hình limit 200. Tổng số input tối đa có thể được xử lý là bao nhiêu?

**Gợi ý:** Tối đa 1.000. Nếu yêu cầu global limit 200, phải chia quota có tổng 200 hoặc dùng reservation chung.

### Bài 4 — Limit thao tác và retry

Một thao tác được thử tối đa 3 lần. Nếu global limit là 100 lần gọi API, 40 input đều retry đủ 3 lần có thể tiêu thụ bao nhiêu slot?

**Gợi ý:** 120 attempts nếu không có giới hạn khác; global attempt budget 100 sẽ dừng trước khi đủ 40 input. Nếu limit đếm unique input thì kết quả khác.

### Bài 5 — Cancel và side effect

Worker thứ 5 đã gửi yêu cầu thanh toán trước khi coordinator thông báo global limit vừa đạt. Có thể giả định cancel sẽ thu hồi yêu cầu đó không?

**Gợi ý:** Không. Cancel không rollback side effect đã gửi. Cần reserve trước khi gọi, idempotency và đối soát trạng thái giao dịch.

### Bài 6 — Fan-out

Một parent tạo 50 child, global child budget còn 20. Hệ thống nên làm gì?

**Gợi ý:** Theo hợp đồng: từ chối toàn bộ parent nếu cần xử lý trọn nhóm; hoặc chỉ tạo 20 child và đánh dấu partial nếu nghiệp vụ cho phép. Không âm thầm bỏ 30 child.

## 18. Checklist thiết kế global limit

Trước khi triển khai, hãy xác định:

1. Limit áp dụng cho job, subscription, tenant, partition hay window?
2. Đang đếm input, admission, attempts, successes, outputs hay unique IDs?
3. Bộ đếm được tạo ở scope nào và khi nào được reset?
4. Limit đặt trước hay sau filter, map, flatMap và side effect?
5. Thứ tự "đầu tiên" là arrival order, source order hay event-time order?
6. Có nhiều worker/partition không; counter có cần coordinator hoặc quota chung không?
7. Khi đạt N, upstream có hỗ trợ cancel/pause không?
8. Xử lý các task in-flight và output đến muộn thế nào?
9. Retry có tiêu thụ budget không; reservation có được hoàn lại không?
10. Với fan-out, budget đếm parent hay child?
11. Limit bằng 0 và nguồn kết thúc trước N được xử lý ra sao?
12. Metric nào chứng minh không vượt giới hạn và không tạo side effect thừa?

## 19. Tổng kết

Giới hạn toàn cục trên một nguồn không kết thúc là một **hợp đồng về phạm vi và số lượng công việc**. Global limit giữ một ngân sách đếm xuyên suốt job hoặc subscription; per-batch, per-window và per-partition limit có phạm vi khác và có thể tạo tổng lớn hơn nhiều.

Hãy định nghĩa rõ đang giới hạn input, lần thử, thao tác được nhận, kết quả thành công hay output. Đặt limit đúng vị trí trong đồ thị; dùng cancellation để dừng upstream khi đủ N; kiểm soát task in-flight và xử lý side effect đã bắt đầu. Khi chạy song song hoặc phân tán, cần reservation nguyên tử hoặc quota có tổng được kiểm soát, đồng thời xác định rõ thứ tự của "N phần tử đầu tiên".

Một global limit đúng không chỉ bảo đảm bộ đếm không vượt N. Nó còn bảo đảm **phạm vi đếm, hành vi dừng, concurrency, retry và tác động nghiệp vụ** đều tuân theo cùng một semantics có thể kiểm chứng.
