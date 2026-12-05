# Condition và hàng đợi chờ theo điều kiện

## 1. Condition giải quyết vấn đề gì?

Trong chương trình nhiều luồng, một luồng thường chỉ có thể tiếp tục khi một điều kiện trạng thái trở thành đúng. Ví dụ:

- Consumer chỉ lấy dữ liệu khi buffer không rỗng.
- Producer chỉ thêm dữ liệu khi buffer còn chỗ.
- Một worker chỉ xử lý khi tài nguyên đã sẵn sàng.
- Một luồng chỉ tiếp tục khi tác vụ trước đã hoàn tất.

`java.util.concurrent.locks.Condition` cung cấp cơ chế để luồng đang giữ một `Lock` tạm thời nhường khóa và chờ điều kiện. Khi một luồng khác thay đổi trạng thái, nó có thể báo hiệu bằng `signal()` hoặc `signalAll()`.

`Condition` được đưa vào cùng framework `Lock` từ Java 5 và vẫn là API chuẩn trong Java hiện đại. Nó đặc biệt hữu ích khi một lock cần nhiều hàng đợi chờ cho các điều kiện khác nhau, chẳng hạn một hàng đợi cho consumer chờ dữ liệu và một hàng đợi cho producer chờ chỗ trống.

Sau bài học, bạn có thể:

- Tạo `Condition` từ `Lock.newCondition()`.
- Giải thích cách `await()` nhường lock và lấy lại lock trước khi tiếp tục.
- Viết vòng chờ bằng `while` để xử lý spurious wakeup và thay đổi điều kiện.
- Phân biệt `signal()` với `signalAll()`.
- Tránh lost signal bằng cách kiểm tra predicate và chờ dưới cùng một lock.
- Dùng timed wait và xử lý interrupt đúng cách.
- Xây dựng bounded buffer với hai condition độc lập.

## 2. Tạo Condition từ Lock

`Condition` được gắn với một đối tượng `Lock`. Thông thường, ứng dụng tạo lock và condition cùng nhau:

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class ConditionSetup {
    private final Lock lock = new ReentrantLock();
    private final Condition changed = lock.newCondition();
}
```

Một `Condition` không phải là một lock độc lập. Nó đại diện cho hàng đợi chờ gắn với lock đã tạo ra nó. Luồng phải giữ đúng lock đó khi gọi `await()`, `signal()` hoặc `signalAll()`.

Nếu gọi `await()` hay `signal()` khi không giữ lock tương ứng, implementation như `ReentrantLock` sẽ ném `IllegalMonitorStateException`.

### 2.1. Một lock có thể có nhiều condition

Một lock có thể tạo nhiều `Condition`, mỗi condition đại diện một nhóm luồng chờ predicate riêng:

```java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
```

- `notEmpty`: consumer chờ khi không có phần tử.
- `notFull`: producer chờ khi buffer đã đầy.

Khi producer thêm phần tử, nó báo hiệu `notEmpty`. Khi consumer lấy phần tử, nó báo hiệu `notFull`. Hai nhóm luồng không cần đánh thức lẫn nhau khi predicate của nhóm kia chưa thay đổi.

Đây là khác biệt quan trọng so với một wait set duy nhất trên intrinsic monitor: `Condition` cho phép một lock có nhiều hàng đợi chờ được đặt tên theo điều kiện nghiệp vụ.

## 3. await(): nhường lock và chờ

`await()` thực hiện một chuỗi hành động gắn kết:

1. Luồng đang giữ lock gọi `await()`.
2. Lock được nhả ra một cách nguyên tử cùng lúc luồng đi vào trạng thái chờ của condition.
3. Luồng được đánh thức bởi `signal()`, `signalAll()`, interrupt hoặc một lần thức dậy ngoài dự kiến.
4. Trước khi `await()` trả về hoặc ném `InterruptedException`, luồng phải lấy lại lock.
5. Luồng tiếp tục thực thi trong khi vẫn giữ lock.

Điều này cho phép luồng khác lấy cùng lock, thay đổi trạng thái dùng chung và báo hiệu. Nếu `await()` chỉ tạm dừng mà không nhả lock, producer sẽ không thể lấy lock để làm điều kiện chờ trở thành đúng.

Ví dụ tối giản:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }

    useReadyResource();
} finally {
    lock.unlock();
}
```

`await()` khai báo `throws InterruptedException`. Luồng có thể được yêu cầu dừng trong khi chờ; caller cần truyền exception lên hoặc xử lý theo giao thức interrupt của ứng dụng.

## 4. Luôn kiểm tra predicate trong vòng while

Không viết:

```java
lock.lock();
try {
    if (!itemsAvailable) {
        notEmpty.await();
    }
    consumeItem();
} finally {
    lock.unlock();
}
```

Hãy dùng:

```java
lock.lock();
try {
    while (!itemsAvailable) {
        notEmpty.await();
    }
    consumeItem();
} finally {
    lock.unlock();
}
```

Có ba lý do chính:

1. **Spurious wakeup:** `await()` có thể trả về dù không có signal tương ứng. Luồng phải kiểm tra lại điều kiện thực tế.
2. **Nhiều waiter cùng được đánh thức:** sau `signalAll()`, nhiều luồng tranh nhau lock. Luồng lấy lock trước có thể tiêu thụ tài nguyên khiến predicate trở lại false trước khi waiter tiếp theo chạy.
3. **Điều kiện có thể thay đổi trước khi luồng lấy lại lock:** signal chỉ làm waiter đủ điều kiện cạnh tranh để lấy lock; nó không bảo đảm predicate vẫn đúng khi waiter tiếp tục.

`Condition` không lưu một “vé cho phép” để mọi lần signal tương lai tự động làm await kế tiếp bỏ qua việc chờ. Predicate dùng chung mới là nguồn sự thật; signal chỉ giúp waiter kiểm tra lại predicate.

## 5. signal() và signalAll()

Hai phương thức báo hiệu đều phải được gọi khi đang giữ lock liên kết:

- `signal()`: đánh thức một luồng đang chờ trên condition, nếu có.
- `signalAll()`: đánh thức tất cả luồng đang chờ trên condition.

Luồng được báo hiệu chưa lập tức chạy tiếp. Nó phải cạnh tranh để lấy lại lock; chỉ sau khi lấy được lock thì `await()` mới hoàn tất và luồng mới tiếp tục.

| Tiêu chí | `signal()` | `signalAll()` |
| --- | --- | --- |
| Số waiter được chuyển khỏi hàng đợi condition | Một waiter nếu có | Tất cả waiter hiện có |
| Khi phù hợp | Một thay đổi trạng thái thường chỉ cho phép một waiter tiến triển | Thay đổi trạng thái có thể ảnh hưởng mọi waiter |
| Chi phí đánh thức | Thường thấp hơn | Có thể tạo nhiều tranh chấp lock |
| Có bảo đảm waiter chạy ngay không? | Không | Không |
| Có bảo đảm thứ tự waiter không? | Không nên giả định thứ tự nếu hợp đồng implementation không quy định | Không nên giả định thứ tự |

### 5.1. Gọi signal sau khi cập nhật trạng thái

Mẫu phổ biến:

```java
lock.lock();
try {
    ready = true;
    readyCondition.signal();
} finally {
    lock.unlock();
}
```

Luồng chờ kiểm tra `ready` và gọi `await()` dưới cùng lock. Luồng báo hiệu cập nhật `ready` và gọi `signal()` khi giữ lock đó. Nhờ vậy, việc kiểm tra predicate, nhường lock và cập nhật trạng thái được phối hợp, tránh khoảng trống khiến signal bị mất giữa lần kiểm tra và lúc bắt đầu chờ.

### 5.2. Khi nào cần signalAll?

Dùng `signalAll()` khi một thay đổi trạng thái có thể làm nhiều waiter đủ điều kiện, hoặc khi đóng tài nguyên và muốn mọi waiter thức dậy để quan sát trạng thái đóng.

Ví dụ, khi một buffer chuyển sang trạng thái `closed`, cả producer đang chờ buffer có chỗ và consumer đang chờ dữ liệu đều cần được đánh thức. Trong trường hợp này, có thể gọi `signalAll()` trên từng condition liên quan.

Không dùng `signalAll()` một cách máy móc sau mỗi thao tác thêm một phần tử vào buffer. Nếu chỉ có một phần tử mới, đánh thức một consumer thường đủ; các waiter khác sẽ tiếp tục chờ.

## 6. Tránh lost signal

Một signal được gửi khi chưa có waiter không được lưu lại để dành cho lần `await()` sau. Vì vậy, đoạn code kiểm tra predicate ngoài lock rồi mới chờ có thể mất tín hiệu:

```java
// Sai: kiểm tra trạng thái ngoài lock
if (!ready) {
    lock.lock();
    try {
        readyCondition.await();
    } finally {
        lock.unlock();
    }
}
```

Lịch chạy có thể xảy ra như sau:

1. Consumer kiểm tra `ready == false`.
2. Producer đặt `ready = true` và gọi `signal()` khi chưa có waiter.
3. Consumer lấy lock rồi gọi `await()`.
4. Không còn signal nào khác; consumer có thể chờ mãi dù `ready` đã true.

Mẫu đúng là kiểm tra predicate và gọi await trong cùng một vùng giữ lock:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyResource();
} finally {
    lock.unlock();
}
```

Producer cũng phải cập nhật predicate và báo hiệu dưới cùng lock:

```java
lock.lock();
try {
    ready = true;
    readyCondition.signalAll();
} finally {
    lock.unlock();
}
```

`await()` nhả lock nguyên tử khi bắt đầu chờ, nên producer không thể chen vào giữa lần kiểm tra predicate bên trong vùng lock và thao tác nhường lock mà làm mất signal.

## 7. Ví dụ đầy đủ: bounded buffer với hai Condition

Bounded buffer là một ví dụ điển hình:

- Producer chờ khi buffer đầy.
- Consumer chờ khi buffer rỗng.
- Khi producer thêm một phần tử, nó báo hiệu condition `notEmpty`.
- Khi consumer lấy một phần tử, nó báo hiệu condition `notFull`.

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Object[] elements;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        elements = new Object[capacity];
    }

    public void put(E element) throws InterruptedException {
        if (element == null) {
            throw new NullPointerException("element");
        }

        lock.lockInterruptibly();
        try {
            while (count == elements.length) {
                notFull.await();
            }

            elements[putIndex] = element;
            putIndex = (putIndex + 1) % elements.length;
            count++;

            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                notEmpty.await();
            }

            E element = (E) elements[takeIndex];
            elements[takeIndex] = null;
            takeIndex = (takeIndex + 1) % elements.length;
            count--;

            notFull.signal();
            return element;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

### 7.1. Phân tích put()

`put()` lấy lock interruptibly, sau đó kiểm tra `count == elements.length` trong vòng `while`. Nếu buffer đầy, producer gọi `notFull.await()`:

1. Producer nhường lock và chờ.
2. Consumer lấy phần tử, giảm `count`.
3. Consumer gọi `notFull.signal()`.
4. Producer được đánh thức, lấy lại lock.
5. Producer kiểm tra lại `count`; chỉ thêm phần tử khi buffer thực sự còn chỗ.

### 7.2. Phân tích take()

`take()` cũng dùng vòng `while`, nhưng chờ `notEmpty` khi `count == 0`. Sau khi lấy một phần tử, consumer giảm `count` và gọi `notFull.signal()` để một producer đang chờ có thể tiếp tục.

Hai condition tách biệt giúp thao tác thêm đánh thức consumer, còn thao tác lấy đánh thức producer. Nếu dùng một condition duy nhất rồi chỉ gọi `signal()`, implementation có thể đánh thức nhầm loại waiter: producer được đánh thức dù buffer vẫn đầy, trong khi consumer đủ điều kiện vẫn ngủ. Khi đó tiến độ có thể bị đình trệ.

### 7.3. Vì sao count và index không cần volatile?

Các field `count`, `putIndex`, `takeIndex` và mảng `elements` chỉ được đọc/ghi khi giữ cùng `lock`. `ReentrantLock` cung cấp quan hệ đồng bộ giữa unlock và lần lock thành công tiếp theo, nên không cần khai báo các field này là `volatile`.

Không truy cập trực tiếp các field đó ngoài vùng lock. Nếu thêm phương thức quan sát hoặc cập nhật trạng thái, phải tiếp tục tuân thủ cùng quy tắc bảo vệ.

## 8. Chờ có thời hạn

Không phải lúc nào luồng cũng nên chờ vô hạn. `Condition` cung cấp các API timed wait:

- `awaitNanos(long nanosTimeout)`: chờ theo thời lượng nano giây và trả về ước lượng thời gian còn lại.
- `await(long time, TimeUnit unit)`: chờ theo thời lượng và trả về `true` nếu được báo hiệu trước khi timeout, `false` nếu hết thời hạn.
- `awaitUntil(Date deadline)`: chờ tới một thời điểm tuyệt đối biểu diễn bằng `Date`.

Với timeout theo thời lượng, `awaitNanos()` thường thuận tiện vì có thể truyền phần thời gian còn lại qua nhiều vòng kiểm tra predicate:

```java
public boolean awaitReady(long timeout, TimeUnit unit)
        throws InterruptedException {
    long nanos = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!ready) {
            if (nanos <= 0L) {
                return false;
            }
            nanos = readyCondition.awaitNanos(nanos);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
```

Không đặt lại toàn bộ timeout sau mỗi lần thức dậy. Nếu làm vậy, nhiều spurious wakeup hoặc signal không làm predicate đúng có thể kéo dài tổng thời gian chờ vượt quá thời hạn caller yêu cầu.

`awaitNanos()` có thể trả về số âm nếu thời hạn đã hết. Sau khi thức dậy, vẫn phải kiểm tra predicate trong `while`; việc được signal không đồng nghĩa điều kiện đã đúng.

### 8.1. Dùng awaitUninterruptibly()

`awaitUninterruptibly()` chờ cho tới khi được báo hiệu, không ném `InterruptedException`. Nếu luồng bị interrupt trong khi chờ, trạng thái interrupt được giữ và có thể được quan sát sau khi phương thức trở về.

Chỉ dùng phương thức này khi hợp đồng nghiệp vụ yêu cầu luồng tiếp tục chờ dù có interrupt. Nó không phù hợp với worker cần phản hồi nhanh yêu cầu dừng của executor hoặc ứng dụng.

## 9. Xử lý InterruptedException

Các phương thức `await()`, `awaitNanos()` và timed `await(...)` có thể ném `InterruptedException`. Khi exception được ném, luồng đã lấy lại lock trước khi thoát khỏi phương thức chờ; khối `finally` vẫn phải unlock như bình thường.

Trong phương thức có thể truyền checked exception:

```java
public void waitUntilReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            readyCondition.await();
        }
        useReadyResource();
    } finally {
        lock.unlock();
    }
}
```

Trong callback không thể khai báo checked exception, có thể khôi phục cờ interrupt rồi kết thúc:

```java
try {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            readyCondition.await();
        }
        useReadyResource();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Không bắt `InterruptedException` rồi tiếp tục vòng chờ mà không ghi nhận tín hiệu. Điều đó làm luồng khó dừng và có thể khiến shutdown của executor kéo dài.

## 10. Condition so với wait/notify

`Condition` và `Object.wait()/notify()` cùng giải quyết việc chờ một điều kiện, nhưng có mô hình khóa khác nhau:

| Tiêu chí | `Object.wait()/notify()` | `Condition.await()/signal()` |
| --- | --- | --- |
| Cơ chế khóa | Intrinsic monitor của object | Một `Lock` tường minh |
| Điều kiện gọi | Phải sở hữu monitor tương ứng | Phải giữ lock liên kết với condition |
| Chờ | `wait()` nhả monitor và lấy lại trước khi trả về | `await()` nhả lock và lấy lại trước khi trả về |
| Báo hiệu | `notify()` hoặc `notifyAll()` | `signal()` hoặc `signalAll()` |
| Nhiều wait set cho một khóa | Một wait set trên mỗi object monitor | Có thể tạo nhiều Condition trên một Lock |
| Timed wait | `wait(long, int)` | `awaitNanos`, `await(time, unit)`, `awaitUntil` |
| Chờ interruptible | Có | Có |

`wait/notify` vẫn là API Java hợp lệ. Khi ứng dụng đã dùng `Lock` và cần nhiều hàng đợi chờ theo predicate, `Condition` thể hiện cấu trúc rõ ràng hơn. Không trộn lẫn monitor của object với lock của condition: gọi `synchronized(lock)` không thay thế việc gọi `lock.lock()`.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi `await()` khi không giữ lock liên kết | `IllegalMonitorStateException` | Giữ đúng Lock trước khi await |
| Dùng `if` thay vì `while` | Spurious wakeup hoặc waiter khác tiêu thụ tài nguyên có thể làm predicate sai | Luôn kiểm tra lại predicate trong vòng while |
| Cập nhật predicate ngoài lock | Data race hoặc mất tín hiệu | Bảo vệ predicate và signal bằng cùng lock |
| Nghĩ signal làm waiter chạy ngay | Waiter còn phải lấy lại lock | Nhả lock sau khi cập nhật và báo hiệu |
| Dùng `signal()` cho nhiều nhóm waiter trên cùng condition | Có thể đánh thức waiter không đủ điều kiện trong khi waiter phù hợp vẫn ngủ | Dùng condition riêng cho predicate hoặc signalAll khi thích hợp |
| Gọi `signal()` trước khi cập nhật trạng thái | Waiter có thể thức dậy nhưng predicate vẫn false | Cập nhật trạng thái rồi signal trong vùng lock |
| Dùng `signalAll()` mọi lúc | Nhiều waiter tranh lock dù chỉ một waiter có thể tiến triển | Chọn signal hay signalAll theo thay đổi predicate |
| Reset timeout sau mỗi lần thức dậy | Tổng thời gian chờ có thể vượt giới hạn | Dùng thời gian còn lại từ awaitNanos |
| Nuốt `InterruptedException` | Worker có thể không dừng theo yêu cầu | Truyền exception hoặc khôi phục interrupt rồi kết thúc |
| Nghĩ Condition tự bảo vệ object được chia sẻ | Field ngoài lock vẫn có thể race | Bảo vệ mọi truy cập predicate bằng cùng lock |

## 12. Bài tập tự kiểm tra

1. Tạo một `ReentrantLock` và hai condition `notEmpty`, `notFull`. Giải thích vì sao chúng thuộc cùng lock nhưng có hàng đợi chờ khác nhau.
2. Viết một luồng chờ `readyCondition.await()` và một luồng đặt `ready = true` rồi gọi `signal()`. Chỉ ra vùng lock cần thiết ở cả hai luồng.
3. Vì sao phải dùng `while (!ready)` thay vì `if (!ready)` trước `await()`?
4. Tạo hai waiter trên cùng condition, sau đó gọi `signal()`. Điều gì được bảo đảm và điều gì không được bảo đảm về waiter được chọn?
5. Khi nào `signalAll()` phù hợp hơn `signal()`? Nêu một ví dụ khi đóng buffer.
6. Dùng `awaitNanos()` để chờ predicate trong tối đa hai giây. Vì sao phải dùng giá trị thời gian còn lại thay vì đặt lại hai giây sau mỗi lần thức dậy?
7. Nếu producer signal trước khi consumer gọi await, vì sao consumer có thể chờ mãi? Hãy sửa bằng cùng một lock.
8. Trong bounded buffer, vì sao put báo hiệu `notEmpty`, còn take báo hiệu `notFull`?
9. Một consumer bị interrupt trong lúc await. Mô tả việc lock được lấy lại và cách caller xử lý exception.
10. So sánh một wait set của intrinsic monitor với nhiều Condition trên một Lock.

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Tạo `Condition` từ chính `Lock` bảo vệ predicate.
- Kiểm tra predicate và gọi `await()` dưới cùng lock.
- Cập nhật predicate và gọi `signal()`/`signalAll()` dưới cùng lock.
- Luôn đặt `await()` trong vòng `while`, không dựa vào một lần thức dậy.
- Dùng condition riêng cho các nhóm waiter có predicate khác nhau.
- Dùng `signal()` khi một thay đổi thường chỉ cho phép một waiter tiến triển; dùng `signalAll()` khi mọi waiter cần đánh giá lại trạng thái.
- Chọn timed wait khi cần giới hạn thời gian và dùng thời gian còn lại để tránh kéo dài timeout.
- Xử lý interrupt như một phần của giao thức dừng.
- Không coi signal là dữ liệu được lưu; predicate mới quyết định luồng có thể tiếp tục hay chưa.
- Bảo vệ mọi truy cập trạng thái dùng chung bằng cùng lock hoặc cơ chế đồng bộ được thiết kế rõ ràng.

## Tài liệu tham khảo

- [Java SE 25 API – Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html) — hợp đồng await, signal, timed wait và spurious wakeup.
- [Java SE 25 API – Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — đồng bộ tường minh và quan hệ bộ nhớ của lock.
- [Java SE 25 API – ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — triển khai Lock có hỗ trợ Condition.
- [Java SE 25 API – TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html) — chuyển đổi đơn vị thời gian cho timed wait.
- [Java Language Specification, Java SE 25 – §17.2 Wait Sets and Notification](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.2) — wait set và notification của intrinsic monitor để đối chiếu.
