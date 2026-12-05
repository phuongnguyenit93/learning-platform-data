# Chính sách công bằng và giới hạn bảo đảm lập lịch

Trong chương trình nhiều luồng, nhiều thread có thể cùng chờ một lock hoặc một điều kiện để tiếp tục công việc. **Fairness (công bằng)** là chính sách quyết định luồng đang chờ nào được ưu tiên tiếp cận tài nguyên đồng bộ. Java cung cấp lựa chọn fair/non-fair cho một số cơ chế như `ReentrantLock`, `ReentrantReadWriteLock` và `Semaphore`.

Fair lock có thể giảm việc một thread liên tục chen lên trước các thread đã chờ lâu. Đổi lại, chi phí điều phối thường cao hơn và throughput có thể giảm. Quan trọng hơn, fairness của lock chỉ điều chỉnh thứ tự cạnh tranh tại cơ chế đồng bộ; nó không biến JVM hay hệ điều hành thành scheduler thời gian thực, không bảo đảm một thread được chạy đúng thời điểm và không đặt ra giới hạn thời gian chờ tuyệt đối.

Bài thuộc chương **Lock và Condition** của module `JAVA_VERSION_JAVA5`. Các API được trình bày vẫn áp dụng trong Java hiện đại. Trọng tâm là cách chọn chính sách công bằng, hiểu hàng đợi `Condition`, xử lý `tryLock` và thiết kế đồng bộ mà không dựa vào những bảo đảm lập lịch mà API không cung cấp.

## 1. Fairness trong đồng bộ có nghĩa gì?

Giả sử một lock đang được thread A giữ. Các thread B, C và D lần lượt đến và chờ lấy lock. Khi A nhả lock, cơ chế fair thường ưu tiên thread đã chờ lâu nhất trong hàng đợi tranh quyền.

```text
Lock đang do A giữ

B đến trước ----\
C đến sau -------+----> hàng đợi chờ lock
D đến cuối -----/

A unlock
   |
   v
Fair policy: ưu tiên thread đã chờ lâu nhất
Non-fair policy: thread mới có thể chen lên trước
```

Fairness thường được hiểu là **công bằng tại điểm cấp quyền lock**, không phải cam kết toàn bộ chương trình chạy theo FIFO. Sau khi một thread được cấp lock, nó vẫn có thể bị scheduler tạm dừng, bị block vì I/O hoặc nhường CPU cho thread khác.

## 2. Fair và non-fair ReentrantLock

ReentrantLock mặc định dùng chính sách non-fair. Có thể chọn fair khi khởi tạo:

```java
Lock unfairLock = new ReentrantLock();
Lock fairLock = new ReentrantLock(true);
```

Với fair lock, khi có nhiều thread đang tranh chấp, lock có xu hướng ưu tiên thread chờ lâu nhất. Với non-fair lock, thread mới có thể lấy lock trước một thread đang chờ nếu nó đến đúng lúc lock vừa được nhả.

| Tiêu chí | Non-fair lock | Fair lock |
| --- | --- | --- |
| Cách cấp lock khi tranh chấp | Có thể cho thread mới chen lên trước | Ưu tiên thread chờ lâu hơn |
| Throughput | Thường cao hơn do giảm chi phí xếp hàng nghiêm ngặt | Có thể thấp hơn do phải tôn trọng thứ tự chờ |
| Độ biến thiên thời gian chờ | Có thể lớn; một thread có thể bị trì hoãn lâu | Thường dễ dự đoán hơn ở mức tranh chấp lock |
| Starvation tại lock | Có khả năng xảy ra trong tải tranh chấp kéo dài | Giảm nguy cơ một thread liên tục bị vượt mặt |
| Thứ tự hoàn tất công việc | Không được bảo đảm | Không được bảo đảm |

Ví dụ chọn fair lock:

```java
private final ReentrantLock lock = new ReentrantLock(true);

public void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

Luôn đặt `unlock()` trong `finally`. Fairness không thay thế quy tắc giải phóng lock đúng cách.

## 3. Fairness không phải bảo đảm thời gian thực

Fair lock không bảo đảm:

- Thread sẽ được cấp CPU ngay sau khi được cấp lock.
- Thread sẽ lấy lock trong một số mili giây cụ thể.
- Các thread hoàn tất công việc theo thứ tự đã lấy lock.
- Một thread không bao giờ bị trì hoãn bởi GC, I/O, page fault hoặc scheduler.
- Toàn bộ tài nguyên khác trong hệ thống cũng được phân phối công bằng.

Ví dụ, B được cấp lock trước C. Ngay sau khi B lấy lock, scheduler có thể tạm dừng B. C chưa thể vào vùng critical section vì B vẫn giữ lock. Thời điểm B tiếp tục chạy phụ thuộc scheduler và các yếu tố runtime.

Do đó, fair lock có thể cải thiện tính công bằng của **quyền truy cập lock**, nhưng không phải cơ chế deadline hay real-time scheduling. Nếu nghiệp vụ có deadline, cần thiết kế timeout, giới hạn thời gian critical section, xử lý quá hạn và giám sát latency riêng.

## 4. tryLock có thể bỏ qua fairness

Đây là ngoại lệ dễ bị bỏ sót. Với ReentrantLock được cấu hình fair, lời gọi `tryLock()` không tham gia chính sách xếp hàng công bằng: nếu lock đang rảnh, nó có thể lấy lock ngay cả khi thread khác đã chờ lâu hơn.

```java
ReentrantLock lock = new ReentrantLock(true);

if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

Nếu cần tôn trọng fairness, dùng overload có timeout:

```java
try {
    if (lock.tryLock(0, TimeUnit.SECONDS)) {
        try {
            updateSharedState();
        } finally {
            lock.unlock();
        }
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
```

`tryLock(0, unit)` gần giống thử ngay nhưng vẫn đi qua đường xử lý có xét chính sách fairness và có thể phát hiện interrupt. Nếu muốn chờ trong một khoảng thời gian hữu hạn, truyền timeout dương.

| API | Có chờ? | Tôn trọng fair policy? |
| --- | --- | --- |
| `lock()` | Có thể chờ đến khi lấy được lock | Có |
| `lockInterruptibly()` | Có thể chờ; có thể bị interrupt | Có |
| `tryLock()` | Không chờ | Không; có thể chen lên trước |
| `tryLock(timeout, unit)` | Chờ tối đa timeout | Có |
| `tryLock(0, unit)` | Không chờ theo thời gian nhưng dùng overload timed | Có |

Khi thiết kế một abstraction yêu cầu fairness, không nên vô tình dùng `tryLock()` ở một nhánh code rồi kỳ vọng toàn bộ đường truy cập đều theo thứ tự fair.

## 5. Fairness trong ReentrantReadWriteLock

ReentrantReadWriteLock có thể được tạo ở chế độ fair hoặc non-fair:

```java
ReentrantReadWriteLock fairRw =
    new ReentrantReadWriteLock(true);

Lock readLock = fairRw.readLock();
Lock writeLock = fairRw.writeLock();
```

Ở chế độ fair, lock cố gắng tuân theo thứ tự đến của các thread chờ:

- Một writer đang chờ lâu có thể ngăn reader mới đến tiếp tục chen vào.
- Khi lock được nhả, writer chờ lâu nhất hoặc nhóm reader đã chờ lâu hơn các writer có thể được cấp quyền theo chính sách của lock.
- Reader và writer vẫn phải tuân thủ quy tắc tương thích: nhiều reader có thể cùng giữ read lock, nhưng writer cần quyền độc quyền.

Ở chế độ non-fair, thứ tự cấp read/write lock không được xác định chặt chẽ. Throughput thường cao hơn, nhưng reader hoặc writer có thể bị trì hoãn lâu trong tải cạnh tranh kéo dài.

Chọn fair read-write lock khi việc tránh writer bị đói hoặc cần độ công bằng tương đối giữa reader và writer quan trọng hơn throughput tối đa. Chọn non-fair khi tải đọc/ghi cần throughput cao và hệ thống chấp nhận biến thiên thời gian chờ.

## 6. Fairness của lock không đồng nghĩa FIFO của dữ liệu

Ba khái niệm cần tách biệt:

| Khái niệm | Điều được sắp thứ tự |
| --- | --- |
| Fair lock | Thread nào được ưu tiên lấy lock |
| FIFO queue | Phần tử nào được lấy khỏi hàng đợi trước |
| Scheduler của JVM/hệ điều hành | Thread nào được cấp CPU và chạy tại thời điểm nào |

Một fair lock không tự làm queue nghiệp vụ thành FIFO. Ngược lại, FIFO queue cũng không bảo đảm consumer được cấp CPU công bằng. Nếu hệ thống cần cả hai thuộc tính, phải chọn cấu trúc queue và cơ chế đồng bộ tương ứng.

## 7. Condition: thread chờ điều kiện và phải lấy lại lock

Condition cho phép một lock có nhiều hàng đợi chờ theo các điều kiện logic khác nhau. Nó thường được tạo từ `Lock.newCondition()`:

```java
ReentrantLock lock = new ReentrantLock(true);
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Các thao tác quan trọng:

- `await()` giải phóng lock hiện tại và chờ tín hiệu hoặc interrupt.
- `signal()` đánh thức một thread đang chờ trên condition.
- `signalAll()` đánh thức tất cả thread đang chờ trên condition.

Khi một thread được signal, nó **chưa được tiếp tục ngay**. Nó phải cạnh tranh để lấy lại lock trước khi `await()` trở về. Vì vậy, fairness của lock có ảnh hưởng đến thứ tự reacquire, nhưng không biến `signal()` thành việc chuyển quyền lock tức thì.

## 8. Quan hệ giữa signal và fairness

Luồng xử lý khái quát:

```text
Thread B                         Thread A
   |                                |
   | lock.lock()                    | lock.lock()
   | condition.await()              |
   | giải phóng lock                 | cập nhật trạng thái
   | chuyển sang condition queue    | condition.signal()
   |                                | unlock()
   |                                |
   | được chuyển sang hàng đợi lock |
   | chờ reacquire lock             |
   | lock được cấp lại              |
   | await() trở về                 |
```

`signal()` chỉ thông báo rằng một waiter có thể tiếp tục cạnh tranh. Thread được đánh thức phải reacquire lock trước khi tiếp tục vùng code sau `await()`.

Với ReentrantLock fair, thứ tự reacquire lock ưu tiên thread chờ lâu hơn theo chính sách fair. Tuy nhiên, không nên suy ra mọi Condition hoặc mọi implementation lock đều bảo đảm cùng một thứ tự FIFO cho waiter. Hãy dựa vào hợp đồng của implementation đang dùng, và luôn viết code đúng ngay cả khi thứ tự signal không như mong đợi.

## 9. Dùng while quanh await, không dùng if

Thread chờ condition phải kiểm tra lại predicate sau khi thức dậy:

```java
lock.lock();
try {
    while (!conditionIsSatisfied()) {
        condition.await();
    }
    performOperation();
} finally {
    lock.unlock();
}
```

Không nên viết:

```java
if (!conditionIsSatisfied()) {
    condition.await();
}
performOperation();
```

Lý do:

- `await()` có thể trở về do spurious wakeup.
- `signal()` không bảo đảm predicate vẫn đúng khi waiter reacquire lock.
- Một thread khác có thể lấy tài nguyên trước thread vừa thức dậy.
- `signalAll()` có thể đánh thức nhiều thread nhưng chỉ một số thread có thể thỏa predicate.

Vòng `while` đảm bảo mỗi thread kiểm tra lại điều kiện trong khi đang giữ lock.

## 10. Ví dụ bounded buffer với hai Condition

Ví dụ sau dùng một fair ReentrantLock, một condition cho producer chờ queue có chỗ và một condition cho consumer chờ queue có phần tử:

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock(true);
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity phải > 0");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (queue.size() == capacity) {
                notFull.await();
            }
            queue.add(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (queue.isEmpty()) {
                notEmpty.await();
            }
            E item = queue.remove();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

Trong ví dụ:

- Producer chờ trên `notFull` khi buffer đầy.
- Consumer chờ trên `notEmpty` khi buffer rỗng.
- Sau khi thêm phần tử, producer signal một consumer.
- Sau khi lấy phần tử, consumer signal một producer.
- `while` kiểm tra lại điều kiện sau mỗi lần thức dậy.
- `lockInterruptibly()` cho phép thread đang chờ lock phản ứng với interrupt.

Fair lock điều chỉnh cạnh tranh lấy lock. Nó không bảo đảm producer và consumer thay phiên nhau tuyệt đối, cũng không bảo đảm một item được xử lý trong thời gian cố định.

## 11. signal hay signalAll?

| Phương thức | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `signal()` | Đánh thức một waiter | Một thay đổi trạng thái thường chỉ cho phép một waiter tiến hành |
| `signalAll()` | Đánh thức tất cả waiter | Trạng thái thay đổi có thể làm nhiều waiter đủ điều kiện hoặc cần phát lại predicate |

`signalAll()` không có nghĩa tất cả thread cùng chạy qua critical section. Chúng vẫn phải reacquire lock, lần lượt kiểm tra predicate và có thể quay lại chờ.

Gọi `signalAll()` quá thường xuyên có thể tạo hiệu ứng thundering herd: nhiều thread thức dậy, tranh lock, kiểm tra điều kiện rồi phần lớn lại ngủ. Ngược lại, dùng `signal()` khi một thay đổi có thể giải phóng nhiều công việc đôi khi làm giảm throughput nếu không có lần signal tiếp theo.

Chọn theo predicate và số waiter có thể tiến triển, không chọn chỉ theo thói quen.

## 12. Fairness trong Semaphore

Semaphore cũng hỗ trợ constructor có tham số fairness:

```java
Semaphore fairSlots = new Semaphore(10, true);
Semaphore nonFairSlots = new Semaphore(10);
```

Fair semaphore ưu tiên các thread chờ lâu hơn tại điểm cấp permit khi có tranh chấp. Nó hữu ích khi giới hạn số request đồng thời và muốn tránh một số thread liên tục lấy permit trước những thread đã chờ.

Giống ReentrantLock, lời gọi `tryAcquire()` không chờ và không tôn trọng fairness setting; nó có thể lấy permit ngay khi permit sẵn sàng. Các overload acquire có timeout đi qua chính sách xếp hàng công bằng.

Semaphore kiểm soát số permit, không phải quyền sở hữu vùng critical section như lock. Chọn semaphore khi cần giới hạn số hoạt động đồng thời; chọn lock khi cần bảo vệ trạng thái dùng chung theo vùng loại trừ tương hỗ.

## 13. Đánh đổi hiệu năng và hiện tượng convoy

Fairness có chi phí:

- Thread phải được quản lý theo thứ tự chờ chặt hơn.
- Một thread chậm hoặc bị scheduler tạm dừng ở đầu hàng đợi có thể làm thread sau phải chờ, tạo hiệu ứng convoy.
- Throughput tổng thể có thể giảm so với non-fair lock.
- Độ biến thiên thời gian chờ giữa các thread có thể giảm trong workload tranh chấp.

Non-fair lock thường tận dụng tốt tình huống thread đang chạy tiếp tục lấy lock khi lock vừa được nhả, giảm chuyển đổi và chi phí xếp hàng. Nhưng dưới tải liên tục, một số thread có thể bị vượt mặt nhiều lần.

Không nên chọn fair lock chỉ vì tên gọi nghe an toàn hơn. Cần xác định vấn đề thực tế là starvation, latency tail hay throughput, rồi đo bằng workload đại diện.

## 14. Quan sát fairness và contention

ReentrantLock cung cấp một số phương thức quan sát:

| API | Ý nghĩa |
| --- | --- |
| `isFair()` | Kiểm tra lock được cấu hình fair hay không |
| `isLocked()` | Kiểm tra lock đang được giữ tại thời điểm gọi |
| `isHeldByCurrentThread()` | Kiểm tra thread hiện tại có giữ lock không |
| `getQueueLength()` | Ước lượng số thread đang chờ lấy lock |
| `hasQueuedThreads()` | Kiểm tra có thread đang chờ trong hàng đợi lock hay không |
| `hasWaiters(condition)` | Ước lượng có thread đang chờ trên condition hay không; phải giữ lock tương ứng |
| `getWaitQueueLength(condition)` | Ước lượng số waiter trên condition; phải giữ lock tương ứng |

Các giá trị queue length là ước lượng và có thể thay đổi ngay sau khi đọc. Không dùng chúng để viết logic đồng bộ kiểu “nếu không có waiter thì bỏ qua signal” hoặc để quyết định đúng/sai của nghiệp vụ.

Nên quan sát:

- Thời gian chờ lock ở percentile cao (p95/p99).
- Thời gian giữ lock và độ dài critical section.
- Số thread chờ và tần suất contention.
- Throughput trước/sau khi đổi fair policy.
- Thời gian chờ theo nhóm request để tìm starvation.

Nếu thời gian giữ lock quá dài, đổi fair policy thường không giải quyết được nguyên nhân gốc. Hãy rút ngắn critical section hoặc giảm chia sẻ trạng thái trước.

## 15. Khi nào nên chọn fair lock?

Fair policy đáng cân nhắc khi:

- Nhiều thread cạnh tranh lâu dài và có dấu hiệu một số thread bị đói.
- Mỗi thread cần cơ hội truy cập tương đối công bằng.
- Độ ổn định của thời gian chờ quan trọng hơn throughput tối đa.
- Critical section ngắn và chi phí fairness đã được đo.
- Có yêu cầu vận hành cần giảm biến thiên giữa các caller.

Non-fair thường phù hợp khi:

- Throughput là ưu tiên chính.
- Lock contention thấp hoặc thời gian giữ lock ngắn.
- Không có bằng chứng về starvation.
- Scheduler và workload đã có cơ chế giới hạn tải khác.

Fairness không thay thế rate limiting, admission control, timeout, cancellation hoặc thiết kế lock granularity. Các cơ chế này giải quyết những vấn đề khác nhau.

## 16. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ fair lock bảo đảm thread được chạy đúng hạn | Fairness chỉ điều chỉnh cấp lock, không điều khiển CPU scheduler | Đo latency và thiết kế deadline/timeout riêng |
| Dùng `tryLock()` rồi kỳ vọng fair ordering | Untimed `tryLock()` có thể chen lên trước | Dùng `tryLock(timeout, unit)` nếu cần tôn trọng fairness |
| Nghĩ `signal()` trao lock ngay cho waiter | Waiter phải reacquire lock trước khi `await()` trở về | Giữ predicate trong `while` và hiểu bước reacquire |
| Dùng `if` quanh `await()` | Có thể thức dậy giả hoặc predicate đã thay đổi | Luôn kiểm tra lại bằng `while` |
| Gọi `signalAll()` cho mọi thay đổi nhỏ | Có thể tạo thundering herd | Chọn signal hay signalAll theo số waiter có thể tiến triển |
| Dùng fair lock để chữa critical section quá dài | Thread vẫn phải chờ lâu khi lock bị giữ | Rút ngắn vùng khóa và tránh I/O trong lock |
| Coi queue length là số liệu chính xác | Các API chỉ trả ước lượng tại thời điểm gọi | Dùng metrics để quan sát, không dùng làm điều kiện đồng bộ |
| Nghĩ fair lock bảo đảm thứ tự hoàn tất | Thread được cấp lock trước vẫn có thể bị scheduler tạm dừng | Tách thứ tự cấp lock khỏi thứ tự hoàn tất công việc |
| Bật fairness cho mọi lock | Có thể giảm throughput mà không giải quyết vấn đề thật | Chỉ bật ở điểm contention có yêu cầu công bằng |

## 17. Bài thực hành

### Bài 1: Fair lock có bảo đảm thứ tự hoàn tất?

Thread B chờ lock trước thread C. B được cấp lock trước, nhưng scheduler tạm dừng B ngay sau khi lấy lock.

**Câu hỏi:** Có thể khẳng định B hoàn tất critical section trước C không?

**Đáp án:** Không thể kết luận về thời điểm hoàn tất chỉ từ fairness. B được ưu tiên cấp lock, nhưng scheduler có thể tạm dừng B; fairness không bảo đảm lịch CPU hoặc thứ tự hoàn tất.

### Bài 2: Vì sao tryLock vượt hàng đợi?

Một `ReentrantLock(true)` đang được thread A giữ; B đã chờ. A unlock và C gọi `tryLock()` đúng lúc lock rảnh.

**Đáp án:** Untimed `tryLock()` không tôn trọng fairness setting và có thể cho C lấy lock trước B. Dùng overload timed nếu cần áp dụng fair policy.

### Bài 3: Vì sao phải dùng while?

Một consumer chờ `notEmpty`. Sau khi được signal và reacquire lock, một consumer khác đã lấy phần tử cuối cùng.

**Đáp án:** Consumer đầu tiên phải kiểm tra lại queue. Nếu dùng `if`, nó có thể tiếp tục như thể queue còn phần tử và gây lỗi. Dùng `while (queue.isEmpty()) await()`.

### Bài 4: Chọn signal hay signalAll

Một producer thêm đúng một phần tử vào buffer đang có nhiều consumer chờ.

**Gợi ý:** `signal()` thường phù hợp vì chỉ một consumer có thể lấy phần tử mới thêm. Nếu thay đổi trạng thái làm nhiều waiter đủ điều kiện hoặc có nhiều loại predicate cùng bị ảnh hưởng, cân nhắc `signalAll()` hoặc signal theo từng đơn vị tài nguyên.

### Bài 5: Chọn fair hay non-fair

Một service có throughput cao, lock contention thấp và không ghi nhận thread bị đói. Có cần bật fair cho mọi lock không?

**Đáp án:** Không có lý do mặc định để bật. Giữ non-fair thường hợp lý hơn; chỉ đổi khi có yêu cầu hoặc số liệu chứng minh fairness cải thiện hành vi cần thiết.

## 18. Quy tắc áp dụng trong Java hiện đại

1. Dùng fair `ReentrantLock` hoặc `ReentrantReadWriteLock` khi cần ưu tiên thread chờ lâu và chấp nhận chi phí throughput.
2. Nhớ fairness của lock không bảo đảm CPU scheduling, deadline hay thứ tự hoàn tất.
3. Không dùng untimed `tryLock()` nếu đường code đó bắt buộc tôn trọng fair policy; dùng overload timed phù hợp.
4. Với `Condition`, `signal()` chỉ đánh thức waiter; waiter phải reacquire lock trước khi tiếp tục.
5. Luôn đặt predicate của `await()` trong vòng `while` để xử lý spurious wakeup và cạnh tranh sau signal.
6. Chọn `signal()` hay `signalAll()` theo số waiter có thể tiến triển và tránh thundering herd.
7. Dùng fairness của `Semaphore` khi cần công bằng trong cấp permit; không nhầm permit với quyền sở hữu lock.
8. Đo contention, thời gian chờ và thời gian giữ lock trước khi bật fairness rộng rãi.
9. Giữ critical section ngắn, tránh I/O hoặc callback không kiểm soát khi đang giữ lock.
10. Dùng timeout, interrupt và cancellation cho giới hạn thời gian; fairness không thay thế các cơ chế này.

Fairness là một chính sách điều phối quyền truy cập, không phải lời hứa về lịch chạy của toàn bộ hệ thống. Khi hiểu rõ giới hạn đó, có thể chọn fair hay non-fair lock dựa trên yêu cầu starvation, latency và throughput, đồng thời sử dụng `Condition` đúng cách để các thread chờ và tiếp tục theo predicate an toàn.
