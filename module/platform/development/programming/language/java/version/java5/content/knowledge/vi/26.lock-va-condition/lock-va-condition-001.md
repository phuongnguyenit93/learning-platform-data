# Lock và khác biệt về khả năng điều khiển so với synchronized

## 1. Vì sao Java có Lock bên cạnh synchronized?

Khi nhiều luồng cùng thay đổi trạng thái, ứng dụng cần bảo vệ vùng tới hạn để tránh race condition. Từ Java 5, package `java.util.concurrent.locks` cung cấp interface `Lock` và các implementation như `ReentrantLock`. Chúng cho phép lập trình viên điều khiển rõ hơn cách lấy khóa, thời gian chờ, khả năng phản hồi interruption và các điều kiện chờ.

Từ khóa `synchronized` vẫn là công cụ quan trọng, gọn và an toàn cho nhiều vùng tới hạn thông thường. `Lock` bổ sung những khả năng mà cú pháp `synchronized` không biểu đạt trực tiếp, ví dụ thử lấy khóa không chờ, chờ có timeout, lấy khóa có thể bị interrupt và tạo nhiều nhóm điều kiện chờ trên cùng một lock.

`Lock` không mặc nhiên nhanh hơn `synchronized`, cũng không tự làm thuật toán đồng thời đúng. Nó trao thêm quyền điều khiển và vì vậy yêu cầu người viết chịu trách nhiệm nhả khóa đúng cách.

Sau bài học, bạn có thể:

- Hiểu hợp đồng của `Lock` và cách dùng `ReentrantLock`.
- Chọn giữa `lock`, `lockInterruptibly`, `tryLock` và `tryLock` có timeout.
- Bảo đảm luôn gọi `unlock` trong `finally`.
- Dùng `Condition` với `await`, `signal` và `signalAll`.
- Hiểu vì sao phải kiểm tra điều kiện trong vòng `while`.
- So sánh `Lock` với `synchronized` và nhận biết khi nào cần `ReadWriteLock` hoặc `StampedLock`.

## 2. Lock là một hợp đồng khóa tường minh

`Lock` là interface mô tả các thao tác lấy và nhả khóa. Những phương thức quan trọng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `lock()` | Lấy khóa; nếu luồng khác đang giữ thì chờ |
| `lockInterruptibly()` | Chờ lấy khóa nhưng cho phép interruption hủy việc chờ |
| `tryLock()` | Thử lấy khóa ngay; trả `false` nếu chưa lấy được |
| `tryLock(time, unit)` | Chờ tối đa thời gian chỉ định để lấy khóa |
| `unlock()` | Nhả khóa; chỉ luồng đang sở hữu khóa mới được gọi |
| `newCondition()` | Tạo một đối tượng `Condition` gắn với lock |

Khác với `synchronized`, việc lấy và nhả `Lock` được viết thành lời gọi API. Vì thế, code cần đặt `unlock()` trong `finally` để bảo đảm khóa được nhả cả khi thân vùng tới hạn trả về sớm hoặc ném exception.

## 3. ReentrantLock: implementation phổ biến

`ReentrantLock` là một lock có tính tái nhập (*reentrant*): luồng đang sở hữu lock có thể lấy lại chính lock đó. Mỗi lần lấy thành công làm tăng số lần giữ khóa; cần gọi `unlock()` tương ứng đủ số lần để thực sự nhả lock cho luồng khác.

Ví dụ bộ đếm an toàn luồng:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class SafeCounter {
    private final Lock lock = new ReentrantLock();
    private int value;

    public void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    public int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Mọi đường truy cập đọc/ghi `value` trong ví dụ đều lấy cùng một lock. Nếu có một phương thức khác đọc hoặc sửa `value` mà không lấy khóa, invariant an toàn luồng sẽ bị phá vỡ.

### 3.1. Vì sao unlock phải nằm trong finally?

Không nên viết:

```java
lock.lock();
updateSharedState();
lock.unlock();
```

Nếu `updateSharedState()` ném exception, lời gọi `unlock()` không được thực hiện và các luồng khác có thể bị chặn vô thời hạn.

Mẫu đúng:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Chỉ luồng sở hữu lock mới được gọi `unlock()`. Gọi từ luồng khác sẽ gây `IllegalMonitorStateException` với `ReentrantLock`. Không chuyển việc nhả khóa sang một luồng khác như cách hoàn tất công việc bất đồng bộ.

### 3.2. Reentrant không có nghĩa là có thể quên unlock

Ví dụ một phương thức đã lấy lock gọi tiếp một phương thức khác cũng lấy cùng lock:

```java
void update() {
    lock.lock();
    try {
        updatePart();
    } finally {
        lock.unlock();
    }
}

void updatePart() {
    lock.lock();
    try {
        // Có thể lấy lại cùng ReentrantLock từ cùng luồng.
    } finally {
        lock.unlock();
    }
}
```

Đây là hợp lệ vì lock có tính tái nhập. Mỗi lần `lock()` thành công phải có một lần `unlock()` tương ứng. Nếu thiếu một lần nhả, lock vẫn còn được giữ sau khi phương thức ngoài kết thúc.

## 4. Các cách lấy khóa và lựa chọn phù hợp

### 4.1. lock: chờ cho đến khi lấy được khóa

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

`lock()` đơn giản và phù hợp khi luồng phải thực hiện vùng tới hạn, không có yêu cầu timeout hay hủy việc chờ bằng interruption. Nếu luồng bị interrupt trong khi đang chờ `lock()`, trạng thái interrupt được giữ nhưng lời gọi không kết thúc chỉ vì interruption.

### 4.2. lockInterruptibly: có thể hủy việc chờ

```java
try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

`lockInterruptibly()` cho phép luồng đang chờ lấy khóa phản hồi interruption bằng `InterruptedException`. Phương thức này phù hợp khi tác vụ phải có khả năng dừng theo yêu cầu shutdown, cancellation hoặc deadline của tầng gọi.

Nếu `lockInterruptibly()` ném exception trước khi lấy được khóa, không gọi `unlock()` cho lock đó. Khối `finally` bên trong chỉ bắt đầu sau khi việc lấy khóa thành công.

### 4.3. tryLock: thử ngay, không chờ

```java
if (!lock.tryLock()) {
    return false;
}
try {
    updateSharedState();
    return true;
} finally {
    lock.unlock();
}
```

`tryLock()` trả về ngay. Nếu khóa đang được luồng khác giữ, caller có thể bỏ qua công việc, thử lại sau, dùng một đường xử lý dự phòng hoặc trả tín hiệu bận. Không nên viết vòng lặp retry không nghỉ vì có thể tạo busy spinning và làm luồng đang giữ khóa khó tiến triển.

Với một `ReentrantLock` được cấu hình fairness, lời gọi `tryLock()` không thời hạn vẫn có thể lấy khóa trước các luồng đang chờ. Nếu cần tôn trọng chính sách fairness, dùng overload có thời hạn bằng 0 (`tryLock(0, TimeUnit.SECONDS)`), đồng thời xử lý `InterruptedException`.

### 4.4. tryLock có timeout

```java
if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    return false;
}
try {
    updateSharedState();
    return true;
} finally {
    lock.unlock();
}
```

Caller chờ tối đa 200 ms để lấy khóa. Đây là lựa chọn hữu ích khi hệ thống cần giới hạn thời gian chờ lock và phản hồi quá tải thay vì giữ request vô hạn.

Overload có timeout khai báo `InterruptedException`. Nếu interruption xảy ra trong lúc chờ, caller có thể kết thúc sớm. Timeout lấy khóa cũng khác timeout xử lý toàn bộ request: sau khi lấy được khóa, code bên trong vẫn cần deadline riêng nếu có thể chờ I/O hoặc tài nguyên khác.

### 4.5. So sánh nhanh

| Nhu cầu | API |
| --- | --- |
| Chắc chắn phải vào vùng tới hạn | `lock()` |
| Chờ nhưng cần hủy được khi interrupt | `lockInterruptibly()` |
| Thử một lần, không chờ | `tryLock()` |
| Chờ tối đa một khoảng thời gian | `tryLock(timeout, unit)` |

Không dùng `tryLock()` như cách thay thế mặc định cho `lock()`. Chỉ chọn nó khi ứng dụng có hành vi rõ ràng nếu không lấy được khóa.

## 5. Fairness: công bằng khi tranh chấp khóa

`ReentrantLock` có thể được tạo với tùy chọn fairness:

```java
Lock fairLock = new ReentrantLock(true);
Lock defaultLock = new ReentrantLock();
```

- Lock không fairness thường ưu tiên throughput và có thể cho luồng mới lấy khóa trước luồng đã chờ.
- Lock fairness cố gắng ưu tiên luồng chờ lâu hơn khi tranh chấp.
- Fairness có thể làm giảm throughput do chi phí điều phối và giảm cơ hội tận dụng luồng đang chạy.
- Fairness của lock không bảo đảm scheduler của hệ điều hành sẽ chạy từng luồng đúng thứ tự hoặc không có starvation ở các tài nguyên khác.

Chỉ bật fairness khi yêu cầu nghiệp vụ hoặc số liệu vận hành cho thấy cần giảm tình trạng một số luồng phải chờ quá lâu. Không bật chỉ vì nghĩ rằng fairness luôn nhanh hoặc luôn công bằng hơn trên toàn hệ thống.

## 6. Memory visibility và happens-before của Lock

`Lock` không chỉ ngăn nhiều luồng cùng vào vùng tới hạn. Hợp đồng của nó còn quy định quan hệ bộ nhớ:

- Một lần `unlock()` thành công trên một lock xảy ra trước (*happens-before*) một lần `lock()` thành công tiếp theo trên cùng lock.
- Các thao tác ghi trong vùng tới hạn trước khi nhả khóa được công bố cho luồng lấy cùng lock sau đó.

Ví dụ:

```java
final class SharedState {
    private final Lock lock = new ReentrantLock();
    private int value;

    void write(int newValue) {
        lock.lock();
        try {
            value = newValue;
        } finally {
            lock.unlock();
        }
    }

    int read() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Luồng ghi nhả lock sau khi cập nhật. Luồng đọc lấy chính lock đó trước khi đọc `value`, vì vậy có visibility theo hợp đồng `Lock`.

Điều kiện quan trọng là mọi đường truy cập cần phối hợp phải dùng cùng đối tượng lock. Dùng hai `ReentrantLock` khác nhau để bảo vệ cùng một biến không tạo ra quan hệ happens-before chung giữa hai luồng.

## 7. Condition: nhiều nhóm chờ trên cùng một Lock

`Condition` cung cấp các thao tác chờ/đánh thức gắn với một `Lock`. Nó tương tự cơ chế `wait`/`notify` của monitor, nhưng cho phép một lock có nhiều condition queue riêng.

Tạo condition từ lock:

```java
Lock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Ví dụ hai điều kiện:

- `notEmpty`: consumer chờ khi buffer rỗng.
- `notFull`: producer chờ khi buffer đầy.

Khi producer thêm phần tử, nó có thể đánh thức consumer đang chờ `notEmpty`. Khi consumer lấy phần tử, nó có thể đánh thức producer đang chờ `notFull`. Hai nhóm chờ được tách biệt thay vì cùng chờ trên một monitor.

### 7.1. Các phương thức chính

| Phương thức | Ý nghĩa |
| --- | --- |
| `await()` | Chờ; tạm nhả lock và lấy lại lock trước khi tiếp tục |
| `awaitUninterruptibly()` | Chờ không kết thúc chỉ vì interruption; trạng thái interrupt được khôi phục khi trở về theo hợp đồng |
| `awaitNanos(nanos)` | Chờ tối đa khoảng thời gian tính bằng nanosecond |
| `await(time, unit)` | Chờ có timeout, trả về boolean cho biết có thể được signal trước timeout |
| `awaitUntil(date)` | Chờ đến thời điểm tuyệt đối hoặc được signal |
| `signal()` | Đánh thức một luồng đang chờ condition |
| `signalAll()` | Đánh thức tất cả luồng đang chờ condition |

Luồng phải đang giữ lock tương ứng khi gọi `await`, `signal` hoặc `signalAll`. Nếu không, implementation như `ReentrantLock` ném `IllegalMonitorStateException`.

### 7.2. await nhả lock và lấy lại lock

Khi gọi `condition.await()`:

1. Luồng phải đang sở hữu lock.
2. Condition ghi nhận luồng đang chờ rồi nhả lock một cách nguyên tử với việc chuyển sang trạng thái chờ.
3. Luồng khác có thể lấy lock và thay đổi trạng thái.
4. Khi được signal, timeout hoặc interruption, luồng chờ cạnh tranh lấy lại lock.
5. `await()` chỉ trả về hoặc ném `InterruptedException` sau khi luồng đã lấy lại lock.

Vì vậy, caller vẫn cần đặt `unlock()` trong `finally` bao quanh vùng đã lấy lock.

## 8. Vì sao phải dùng while quanh await?

Không nên viết:

```java
lock.lock();
try {
    if (queue.isEmpty()) {
        notEmpty.await();
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

Phải kiểm tra điều kiện bằng `while`:

```java
lock.lock();
try {
    while (queue.isEmpty()) {
        notEmpty.await();
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

Có ba lý do:

1. **Spurious wakeup:** `await()` có thể trở về mà không có signal tương ứng.
2. **Tranh chấp sau signal:** luồng khác có thể lấy phần tử trước khi waiter lấy lại lock.
3. **Điều kiện có thể thay đổi:** signal chỉ báo rằng trạng thái có thể đã thay đổi; caller phải kiểm tra lại predicate thực tế.

Quy tắc tổng quát: luôn đặt `await()` trong vòng `while` kiểm tra điều kiện bảo vệ bởi cùng lock. Không xem `signal()` như bằng chứng rằng điều kiện chắc chắn đúng khi waiter tiếp tục.

## 9. Ví dụ hoàn chỉnh: bounded buffer với hai Condition

Buffer có capacity cố định cần hai điều kiện:

- Producer chỉ thêm khi buffer chưa đầy.
- Consumer chỉ lấy khi buffer không rỗng.

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Queue<E> queue = new ArrayDeque<>();
    private final int capacity;
    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        Objects.requireNonNull(item);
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

    public int size() {
        lock.lock();
        try {
            return queue.size();
        } finally {
            lock.unlock();
        }
    }
}
```

### 9.1. Phân tích luồng hoạt động

Khi producer gọi `put`:

1. Lấy lock có thể bị interrupt.
2. Nếu buffer đầy, chờ trên `notFull`; `await()` tạm nhả lock.
3. Khi có chỗ, lấy lại lock và kiểm tra lại điều kiện.
4. Thêm phần tử rồi signal một consumer đang chờ `notEmpty`.
5. Nhả lock trong `finally`.

Khi consumer gọi `take`, quy trình tương tự theo chiều ngược lại: chờ `notEmpty` nếu rỗng, lấy phần tử, signal `notFull` để producer có thể thêm tiếp.

Ví dụ này minh họa cơ chế condition; nếu chỉ cần queue producer-consumer trong ứng dụng, `ArrayBlockingQueue` hoặc `LinkedBlockingQueue` thường là lựa chọn đơn giản hơn vì đã triển khai sẵn các quy tắc này.

### 9.2. Khi nào dùng signal và signalAll?

- Dùng `signal()` khi một thay đổi trạng thái thường chỉ cho phép một waiter tiến triển, ví dụ thêm một phần tử cho một consumer lấy.
- Dùng `signalAll()` khi thay đổi có thể làm điều kiện của nhiều waiter cùng đúng, hoặc cần đánh thức tất cả để họ tự đánh giá lại điều kiện.
- Dùng `signalAll()` có thể tạo nhiều luồng thức dậy rồi tranh chấp cùng lock (*thundering herd*), vì vậy không nên gọi tùy tiện.

Luồng gọi `signal` phải giữ lock. Thường cập nhật trạng thái trước rồi mới signal trong cùng vùng tới hạn để waiter khi lấy lại lock có thể đọc trạng thái đã được cập nhật.

## 10. Condition có timeout và xử lý interruption

Nếu consumer chỉ muốn chờ dữ liệu tối đa 500 ms:

```java
import java.util.concurrent.TimeUnit;

lock.lockInterruptibly();
try {
    long remaining = TimeUnit.MILLISECONDS.toNanos(500);
    while (queue.isEmpty() && remaining > 0L) {
        remaining = notEmpty.awaitNanos(remaining);
    }

    if (queue.isEmpty()) {
        return null;
    }
    return queue.remove();
} finally {
    lock.unlock();
}
```

`awaitNanos` trả về thời gian còn lại sau khi chờ. Vòng lặp tiếp tục kiểm tra điều kiện và thời hạn, tránh tính lại toàn bộ timeout sau mỗi lần wakeup.

`await()` và `awaitNanos()` có thể ném `InterruptedException`. Nếu tầng hiện tại không thể xử lý interruption, hãy truyền tiếp hoặc khôi phục cờ interrupt sau khi bắt exception. Không nuốt interruption rồi tiếp tục như thể tác vụ chưa bị yêu cầu dừng.

## 11. Lock và synchronized: khác biệt thực tế

| Tiêu chí | `synchronized` | `Lock` / `ReentrantLock` |
| --- | --- | --- |
| Cách lấy khóa | Cú pháp ngôn ngữ | Gọi `lock()` hoặc phương thức tương ứng |
| Nhả khóa | Tự động khi thoát block/method, kể cả exception | Phải gọi `unlock()` thường trong `finally` |
| Thử lấy khóa | Không có cú pháp tương đương trực tiếp | Có `tryLock()` |
| Chờ có timeout | Không có cú pháp monitor tương ứng | Có `tryLock(timeout, unit)` |
| Chờ lấy khóa có thể interrupt | Không trực tiếp | Có `lockInterruptibly()` |
| Nhiều nhóm điều kiện chờ | Một monitor có wait set | Có thể tạo nhiều `Condition` từ một lock |
| Fairness | Không có tùy chọn fairness trong cú pháp | `ReentrantLock` có constructor hỗ trợ fairness |
| Tính tái nhập | Có | `ReentrantLock` có |
| Ngữ nghĩa visibility | Có quy tắc monitor happens-before | Có quy tắc unlock/lock happens-before |

### 11.1. Khi nào synchronized phù hợp hơn?

Ưu tiên `synchronized` khi:

- Vùng tới hạn ngắn, đơn giản.
- Chỉ cần loại trừ lẫn nhau và visibility.
- Không cần timeout, interruptible acquisition hoặc nhiều condition.
- Muốn giảm rủi ro quên nhả khóa.

`synchronized` là lựa chọn hiện đại và được JVM tối ưu; không nên thay mọi block bằng `ReentrantLock` chỉ vì API có nhiều phương thức hơn.

### 11.2. Khi nào Lock phù hợp hơn?

Cân nhắc `Lock` khi:

- Cần thử lấy khóa và có nhánh xử lý nếu thất bại.
- Cần timeout để giới hạn thời gian chờ.
- Tác vụ phải hủy được khi luồng bị interrupt trong lúc chờ khóa.
- Cần nhiều nhóm waiter với các điều kiện khác nhau.
- Cần cấu hình fairness hoặc quan sát trạng thái khóa trong vận hành.

Việc chọn `Lock` cần đi cùng quy ước khóa rõ ràng, thứ tự lấy nhiều lock và kiểm tra mọi code path đều nhả khóa.

## 12. Tránh deadlock khi dùng nhiều Lock

Deadlock có thể xảy ra khi hai luồng lấy nhiều khóa theo thứ tự ngược nhau:

```text
Thread A                 Thread B
--------                 --------
lock X                   lock Y
chờ lock Y               chờ lock X
```

Một cách phòng tránh phổ biến là định nghĩa thứ tự toàn cục khi lấy khóa và mọi code path đều tuân thủ thứ tự đó:

```text
Luôn lấy lock X trước lock Y
Không có đường code nào lấy Y rồi mới lấy X
```

Nếu cần tránh chờ vô hạn, có thể dùng `tryLock(timeout, unit)` cho từng khóa và giải phóng các khóa đã lấy nếu không lấy được khóa tiếp theo. Nhưng timeout không tự giải quyết mọi lỗi thiết kế; cần xử lý retry, fairness và nguy cơ livelock khi nhiều luồng liên tục nhường rồi thử lại cùng lúc.

## 13. Các loại Lock khác trong Java hiện đại

### 13.1. ReentrantReadWriteLock

`ReentrantReadWriteLock` cung cấp hai lock:

- Read lock cho phép nhiều reader cùng giữ khóa nếu không có writer xung đột.
- Write lock yêu cầu quyền độc quyền để cập nhật trạng thái.

Nó có thể hữu ích khi dữ liệu được đọc thường xuyên và cập nhật ít, nhưng chi phí phối hợp có thể không đáng nếu critical section ngắn hoặc contention thấp.

Không mặc định rằng nhiều reader luôn làm ứng dụng nhanh hơn. Cần benchmark và hiểu chính sách fairness, thời gian giữ khóa và tỷ lệ đọc/ghi. Chuyển từ read lock sang write lock bằng cách nâng cấp trực tiếp có thể gây deadlock; nếu cần cập nhật, thường phải nhả read lock, lấy write lock rồi kiểm tra lại điều kiện.

### 13.2. StampedLock

`StampedLock` cung cấp write lock, read lock và optimistic read. Optimistic read cho phép đọc mà chưa lấy read lock; caller phải kiểm tra stamp bằng `validate()` và đọc lại dưới read lock nếu có writer xen vào.

Đặc điểm cần nhớ:

- Không reentrant; không dùng như `ReentrantLock`.
- Không triển khai interface `Lock` và không cung cấp `Condition`.
- Optimistic read chỉ phù hợp khi có thể kiểm tra và đọc lại nếu dữ liệu bị thay đổi.
- Cần tuân thủ chặt chẽ quy trình unlock theo stamp.

Đây là công cụ chuyên biệt cho workload đọc nhiều; dùng `ReentrantLock` hoặc `synchronized` nếu yêu cầu chỉ là vùng tới hạn thông thường.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Quên `unlock()` | Luồng khác có thể chờ mãi | Đặt `unlock()` trong `finally` |
| Gọi `unlock()` từ luồng không sở hữu | `IllegalMonitorStateException` | Chỉ luồng lấy khóa mới nhả khóa |
| Dùng `if` thay `while` quanh `await()` | Có thể tiếp tục khi điều kiện vẫn sai | Luôn kiểm tra lại predicate trong `while` |
| Gọi `signal()` khi không giữ lock | Vi phạm hợp đồng condition | Lấy lock trước khi cập nhật và signal |
| Nghĩ `signal()` chuyển lock ngay cho waiter | Waiter vẫn phải cạnh tranh lấy lại lock | Giữ logic sau await dựa trên điều kiện, không dựa vào tín hiệu |
| Dùng `tryLock()` rồi bỏ qua trạng thái thất bại | Công việc có thể không được thực hiện | Thiết kế rõ nhánh fallback/retry/reject |
| Giữ lock trong lúc gọi HTTP/database | Tăng contention và nguy cơ deadlock | Không giữ lock trong I/O chậm |
| Trộn synchronized và Lock không theo giao thức | Các đường truy cập không bảo vệ lẫn nhau | Mọi truy cập invariant phải dùng cùng cơ chế khóa |
| Lấy nhiều lock không theo thứ tự | Có thể deadlock | Định nghĩa thứ tự khóa thống nhất |
| Chọn fairness mà không đo | Throughput có thể giảm mà không giải quyết vấn đề | Chỉ bật khi có yêu cầu và đo kiểm |

## 15. Bài tập tự kiểm tra

### Bài 1: unlock trong finally

Vì sao `unlock()` cần nằm trong `finally`?

**Đáp án:** Nếu thân vùng tới hạn ném exception hoặc return sớm, `finally` vẫn chạy và nhả khóa. Nếu bỏ qua, các luồng khác có thể bị chặn vô thời hạn.

### Bài 2: Chọn cách lấy khóa

Một request chỉ được phép chờ khóa tối đa 100 ms. Nên dùng API nào?

**Đáp án:** `tryLock(100, TimeUnit.MILLISECONDS)`. Nếu trả `false`, caller cần phản hồi quá tải hoặc chọn hành vi khác; nếu bị interrupt, xử lý `InterruptedException`.

### Bài 3: Condition và vòng while

Tại sao consumer cần `while (queue.isEmpty()) notEmpty.await()` thay vì `if`?

**Đáp án:** Có thể có spurious wakeup hoặc consumer khác lấy phần tử trước khi waiter lấy lại lock. Điều kiện phải được kiểm tra lại sau mỗi lần thức dậy.

### Bài 4: signal hay signalAll

Một producer thêm đúng một phần tử vào buffer và có nhiều consumer đang chờ. Thường nên dùng phương thức nào?

**Đáp án:** `signal()` thường phù hợp vì chỉ một consumer có thể lấy phần tử vừa thêm. Nếu một thay đổi trạng thái có thể làm điều kiện của nhiều waiter cùng đúng, cân nhắc `signalAll()`.

### Bài 5: Hai Condition

Vì sao bounded buffer thường dùng `notEmpty` và `notFull` thay vì một condition duy nhất?

**Đáp án:** Producer và consumer chờ hai điều kiện ngược nhau. Hai condition giúp đánh thức đúng nhóm waiter khi buffer thay đổi, tránh đánh thức nhầm nhóm không thể tiến triển.

### Bài 6: Lock hay synchronized

Một phương thức chỉ cần bảo vệ ba phép gán ngắn và không cần timeout, interruptible acquisition hay condition riêng. Nên bắt đầu với gì?

**Đáp án:** `synchronized` thường đơn giản và ít rủi ro hơn. Chọn `Lock` khi có yêu cầu điều khiển cụ thể mà monitor không đáp ứng trực tiếp.

### Bài 7: Deadlock hai lock

Hai luồng lấy X rồi Y và Y rồi X. Điều gì có thể xảy ra?

**Đáp án:** Mỗi luồng có thể giữ một khóa và chờ khóa còn lại, tạo deadlock. Quy định thứ tự lấy khóa thống nhất và mọi code path phải tuân thủ.

### Bài 8: ReadWriteLock

Một cấu trúc có rất nhiều lần đọc, rất ít lần ghi và thời gian đọc đủ dài để contention đáng kể. Có thể cân nhắc gì?

**Đáp án:** Có thể benchmark `ReentrantReadWriteLock`. Nó cho phép nhiều reader đồng thời nhưng có overhead và chính sách fairness; chỉ giữ nếu kết quả đo tốt hơn lock độc quyền.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng lấy/nhả khóa và memory synchronization.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): tái nhập, fairness, tryLock và điều kiện.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeout và interruption.
- [Java SE 25 API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): read lock và write lock.
- [Java SE 25 API — StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): optimistic read và stamp-based locking.
- [Java Language Specification — Synchronization](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): monitor và quan hệ happens-before.

**Ghi nhớ:** `synchronized` phù hợp cho vùng tới hạn đơn giản và tự nhả monitor. `Lock` hữu ích khi cần timeout, interruption, thử lấy khóa hoặc nhiều nhóm `Condition`. Khi dùng `Lock`, luôn nhả trong `finally`; khi dùng `Condition`, luôn kiểm tra điều kiện trong `while` và chỉ await/signal khi đang giữ đúng lock.
