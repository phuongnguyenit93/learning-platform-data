# Đánh thức giả và kiểm tra điều kiện trong vòng lặp

## 1. Vì sao await phải đi cùng vòng lặp kiểm tra điều kiện?

Khi nhiều thread phối hợp qua `Lock` và `Condition`, một thread thường phải chờ cho tới khi một điều kiện chia sẻ trở thành đúng. Ví dụ:

- Consumer chờ buffer có phần tử trước khi lấy.
- Producer chờ buffer còn chỗ trước khi thêm.
- Một worker chờ trạng thái công việc chuyển sang READY.
- Thread quản lý chờ số tác vụ đang chạy giảm về 0.

`Condition.await()` tạm dừng thread và nhường lock để thread khác có thể thay đổi trạng thái. Khi được đánh thức, thread phải lấy lại lock rồi mới tiếp tục. Tuy nhiên, việc `await()` kết thúc **không chứng minh điều kiện nghiệp vụ đã đúng**.

Có thể có đánh thức giả (*spurious wakeup*), một thread khác đã thay đổi điều kiện trước khi waiter lấy lại lock, hoặc tín hiệu được phát ra cho một nhóm waiter mà chỉ một số thread có thể tiếp tục. Vì vậy, mẫu đúng là kiểm tra predicate trong `while`:

```java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }

    // Chỉ thực hiện công việc sau khi predicate đã được kiểm tra lại.
    doWork();
} finally {
    lock.unlock();
}
```

Bài thuộc chương **Lock và Condition** của module `JAVA_VERSION_JAVA5`. Các API `Lock`, `ReentrantLock` và `Condition` được giới thiệu trong Java 5 và vẫn là nền tảng chuẩn trong Java hiện đại. Trọng tâm là hiểu đánh thức giả, điều kiện chia sẻ, `signal`/`signalAll`, interruption và timeout.

**Quy tắc cần nhớ:** `await()` chỉ báo thread đã ngừng chờ theo một lý do nào đó và đã lấy lại lock. Chỉ predicate được kiểm tra dưới lock mới quyết định thread có được tiếp tục hay không.

## 2. Condition gắn với Lock như thế nào?

`Condition` cung cấp các thao tác chờ và đánh thức tương tự `wait`/`notify`, nhưng gắn với một đối tượng `Lock` cụ thể. Một lock có thể tạo nhiều condition để biểu diễn nhiều điều kiện chờ độc lập.

Ví dụ buffer có giới hạn thường cần hai condition:

- `notEmpty`: consumer chờ khi buffer rỗng.
- `notFull`: producer chờ khi buffer đầy.

```java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
```

Mọi trạng thái dùng làm predicate, chẳng hạn `count`, `putIndex` và `takeIndex`, phải được đọc và thay đổi trong cùng critical section bảo vệ bởi lock tương ứng.

### 2.1. Điều kiện chờ phải là predicate có thể kiểm tra lại

Predicate là biểu thức boolean mô tả trạng thái nghiệp vụ mà thread cần trước khi tiếp tục.

| Vai trò | Predicate cần đúng | Khi predicate sai |
| --- | --- | --- |
| Consumer lấy phần tử | `count > 0` | Chờ `notEmpty` |
| Producer thêm phần tử | `count < capacity` | Chờ `notFull` |
| Worker chạy job | `state == READY` | Chờ condition của trạng thái |
| Coordinator kết thúc | `activeTasks == 0` | Chờ condition báo thay đổi số task |

Predicate phải được kiểm tra khi đang giữ lock. Nếu đọc trạng thái ngoài lock, thread có thể quan sát giá trị không nhất quán hoặc tạo race giữa kiểm tra và thao tác chờ.

### 2.2. await phải được gọi khi đang giữ lock

Với `ReentrantLock`, gọi `Condition.await()` khi thread không giữ lock tương ứng sẽ dẫn tới `IllegalMonitorStateException`.

Mẫu chuẩn:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }

    useReadyResource();
} finally {
    lock.unlock();
}
```

`await()` giải phóng lock trong quá trình đưa thread vào trạng thái chờ. Khi được đánh thức, thread phải lấy lại lock trước khi phương thức trả về bình thường hoặc ném `InterruptedException`. Do đó, code sau `await()` tiếp tục chạy trong critical section.

Điểm này giúp thread kiểm tra lại predicate mà không cần tự tạo một khoảng trống giữa việc thức dậy và lấy lock.

## 3. Đánh thức giả là gì?

*Spurious wakeup* là trường hợp một thread đang chờ trên condition được đánh thức dù không có tín hiệu `signal()`/`signalAll()` tương ứng mà ứng dụng có thể dựa vào để kết luận predicate đã đổi.

Hợp đồng của `Condition.await()` cho phép hiện tượng này. Code phải chịu được việc `await()` trả về mà không có sự kiện nghiệp vụ mong muốn.

Ví dụ sai:

```java
lock.lock();
try {
    if (count == 0) {
        notEmpty.await();
    }

    // Sai: count vẫn có thể bằng 0.
    Job job = removeItem();
} finally {
    lock.unlock();
}
```

Nếu `await()` trả về do đánh thức giả, `count` vẫn bằng 0 và `removeItem()` có thể truy cập trạng thái không hợp lệ.

Cách đúng:

```java
lock.lock();
try {
    while (count == 0) {
        notEmpty.await();
    }

    Job job = removeItem();
} finally {
    lock.unlock();
}
```

Mỗi lần `await()` trả về, vòng lặp kiểm tra lại `count`. Nếu predicate vẫn sai, thread tiếp tục chờ.

### 3.1. Không chỉ spurious wakeup mới yêu cầu while

Ngay cả khi bỏ qua đánh thức giả, dùng `while` vẫn cần thiết vì:

1. **Một tín hiệu, nhiều waiter:** `signalAll()` đánh thức nhiều thread, nhưng chỉ một số thread có thể tiêu thụ tài nguyên khiến predicate đúng.
2. **Cạnh tranh sau khi signal:** thread được đánh thức chưa lấy lại lock ngay; một thread khác có thể lấy lock trước và làm predicate sai trở lại.
3. **Predicate phức hợp:** điều kiện có thể phụ thuộc nhiều trường; một phần trạng thái thay đổi trong lúc thread chờ.
4. **Tín hiệu không phải quyền sở hữu tài nguyên:** `signal()` không chuyển phần tử hay slot buffer trực tiếp cho waiter.

Ví dụ hai consumer cùng chờ `count > 0`. Producer thêm một phần tử rồi gọi `signalAll()`. Cả hai consumer thức dậy, nhưng consumer lấy lock trước sẽ lấy phần tử. Consumer còn lại lấy lock sau và phải chờ lại vì `count` đã trở về 0.

### 3.2. Signal không có nghĩa predicate đã được giữ cho waiter

Giả sử producer làm:

```java
lock.lock();
try {
    count++;
    notEmpty.signal();
} finally {
    lock.unlock();
}
```

`signal()` đánh thức một waiter đang chờ trên `notEmpty`, nhưng waiter chưa thể tiếp tục ngay khi producer còn giữ lock. Sau khi producer unlock, waiter và các thread khác cạnh tranh lấy lock. Thread khác có thể lấy phần tử trước.

Vì vậy, waiter luôn phải kiểm tra lại predicate dưới lock. Không coi một lần signal như giấy phép tiêu thụ tài nguyên.

## 4. Quy tắc cập nhật trạng thái và phát tín hiệu

Một giao thức condition thường có trình tự:

1. Lấy lock.
2. Cập nhật trạng thái làm thay đổi predicate.
3. Gọi `signal()` hoặc `signalAll()` trên condition liên quan.
4. Nhả lock trong `finally`.

Ví dụ producer thêm phần tử:

```java
lock.lock();
try {
    while (count == items.length) {
        notFull.await();
    }

    insertItem(item);
    count++;

    notEmpty.signal();
} finally {
    lock.unlock();
}
```

Consumer lấy phần tử:

```java
lock.lock();
try {
    while (count == 0) {
        notEmpty.await();
    }

    E item = removeItem();
    count--;

    notFull.signal();
    return item;
} finally {
    lock.unlock();
}
```

Thay đổi predicate và phát tín hiệu trong cùng critical section giúp phối hợp trạng thái với waiter. `signal()` yêu cầu thread gọi đang giữ lock tương ứng; với `ReentrantLock`, gọi khi không giữ lock thường ném `IllegalMonitorStateException`.

### 4.1. signal và signalAll khác nhau thế nào?

| Phương thức | Hành vi | Khi thường phù hợp |
| --- | --- | --- |
| `signal()` | Đánh thức một waiter được chọn trên condition | Một thay đổi thường chỉ cho phép một waiter tiếp tục, ví dụ thêm một phần tử |
| `signalAll()` | Đánh thức tất cả waiter trên condition | Trạng thái thay đổi rộng, shutdown hoặc nhiều waiter có thể cùng đủ điều kiện |

Cả hai không trao lock cho thread được đánh thức. Waiter chỉ tiếp tục sau khi lấy lại lock và predicate vẫn đúng.

### 4.2. Vì sao signalAll không loại bỏ while?

Giả sử buffer có 5 phần tử và có 10 consumer đang chờ. `signalAll()` đánh thức cả 10. Khi lần lượt lấy lock:

- Năm consumer đầu có thể lấy hết năm phần tử.
- Năm consumer còn lại thấy `count == 0`.
- Các consumer còn lại phải chờ lại.

Nếu code dùng `if`, các waiter sau có thể cố lấy phần tử dù buffer rỗng. `while` là điều kiện bảo vệ bắt buộc dù dùng `signal()` hay `signalAll()`.

### 4.3. Chọn condition đúng

Nếu một lock có nhiều condition, hãy signal condition gắn với predicate vừa thay đổi. Ví dụ:

- Thêm phần tử: signal `notEmpty`.
- Lấy phần tử: signal `notFull`.
- Chuyển trạng thái job sang READY: signal condition của waiter chờ READY.
- Đóng dịch vụ: thường cần `signalAll()` trên các condition mà waiter phải thức dậy để nhận biết trạng thái đóng.

Signal nhầm condition có thể khiến waiter cần thiết tiếp tục ngủ trong khi thread không liên quan được đánh thức.

## 5. Ví dụ đầy đủ: bounded buffer với hai Condition

Ví dụ sau cài đặt buffer có giới hạn bằng `ReentrantLock` và hai `Condition`. Tất cả truy cập vào `count`, `putIndex`, `takeIndex` và mảng đều được bảo vệ bởi cùng một lock.

Tạo tệp `BoundedBufferCondition.java`:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class BoundedBufferCondition<E> {

    private final Object[] items;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final Lock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBufferCondition(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        items = new Object[capacity];
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                notFull.await();
            }

            items[putIndex] = item;
            putIndex = (putIndex + 1) % items.length;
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

            E item = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }

    public boolean offer(E item, long timeout, TimeUnit unit)
            throws InterruptedException {

        if (item == null) {
            throw new NullPointerException("item");
        }

        long nanos = unit.toNanos(timeout);
        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                if (nanos <= 0L) {
                    return false;
                }
                nanos = notFull.awaitNanos(nanos);
            }

            items[putIndex] = item;
            putIndex = (putIndex + 1) % items.length;
            count++;

            notEmpty.signal();
            return true;
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E poll(long timeout, TimeUnit unit)
            throws InterruptedException {

        long nanos = unit.toNanos(timeout);
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                if (nanos <= 0L) {
                    return null;
                }
                nanos = notEmpty.awaitNanos(nanos);
            }

            E item = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return item;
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

Các điểm cần đọc kỹ:

- `while (count == items.length)` bảo đảm producer chỉ ghi khi còn slot.
- `while (count == 0)` bảo đảm consumer chỉ đọc khi có phần tử.
- `await()` giải phóng lock khi chờ và lấy lại lock trước khi tiếp tục.
- Sau khi thêm phần tử, producer gọi `notEmpty.signal()`.
- Sau khi lấy phần tử, consumer gọi `notFull.signal()`.
- `offer` và `poll` dùng `awaitNanos` với ngân sách thời gian còn lại thay vì đặt lại timeout đầy đủ sau mỗi lần thức dậy.
- `finally` luôn nhả lock kể cả khi return hoặc ngoại lệ.

Đây là ví dụ minh họa cơ chế condition, không nhằm thay thế mọi tính năng của `ArrayBlockingQueue`. Trong ứng dụng thông thường, ưu tiên dùng `BlockingQueue` nếu không có yêu cầu đặc biệt cần tự định nghĩa cấu trúc và điều kiện.

## 6. Timed await và deadline không bị đặt lại

`Condition` cung cấp nhiều cách chờ có thời hạn:

| Phương thức | Đặc điểm |
| --- | --- |
| `await()` | Chờ tới khi được signal, interrupt hoặc đánh thức giả |
| `awaitNanos(nanosTimeout)` | Chờ tối đa khoảng thời gian tính bằng nanosecond; trả về thời gian ước lượng còn lại |
| `await(time, unit)` | Chờ tối đa thời gian chỉ định; trả boolean cho biết có được signal trước timeout |
| `awaitUntil(Date deadline)` | Chờ tới thời điểm tuyệt đối được biểu diễn bằng `Date` |

Dù dùng overload nào, vẫn phải kiểm tra predicate trong vòng lặp. Giá trị trả về từ timed wait không thay thế điều kiện nghiệp vụ.

### 6.1. awaitNanos với remaining time

Mẫu chuẩn:

```java
long nanos = unit.toNanos(timeout);

while (!conditionIsTrue()) {
    if (nanos <= 0L) {
        return false;
    }

    nanos = condition.awaitNanos(nanos);
}

return true;
```

`awaitNanos` trả về ước lượng thời gian còn lại. Sau khi thức dậy giả hoặc nhận signal nhưng predicate vẫn sai, vòng lặp dùng giá trị còn lại để tiếp tục chờ.

Không viết:

```java
while (!conditionIsTrue()) {
    condition.await(timeout, unit);
}
```

Cách này đặt lại toàn bộ timeout sau mỗi lần thức dậy. Nếu thread liên tục thức dậy mà predicate vẫn sai, tổng thời gian chờ có thể vượt xa deadline ban đầu.

### 6.2. Dùng deadline với System.nanoTime

Nếu quy trình có nhiều bước chờ, nên tính deadline một lần bằng đồng hồ đơn điệu:

```java
long budget = unit.toNanos(timeout);
long deadline = System.nanoTime() + budget;

while (!conditionIsTrue()) {
    long remaining = deadline - System.nanoTime();

    if (remaining <= 0L) {
        return false;
    }

    condition.awaitNanos(remaining);
}

return true;
```

Dùng `System.nanoTime()` để đo khoảng thời gian trôi qua, không dùng `System.currentTimeMillis()` cho deadline tương đối vì đồng hồ lịch có thể được điều chỉnh.

Nếu dùng `awaitNanos`, có thể cập nhật trực tiếp biến `remaining` từ giá trị trả về. Nếu nhiều thao tác khác nhau cùng tiêu thụ một ngân sách thời gian, deadline chung giúp mỗi bước dùng đúng phần thời gian còn lại.

### 6.3. await(time, unit) trả true không có nghĩa predicate chắc chắn đúng

Ví dụ:

```java
boolean completedBeforeTimeout = condition.await(2, TimeUnit.SECONDS);

if (completedBeforeTimeout) {
    // Vẫn phải kiểm tra predicate; lần chờ có thể kết thúc do wakeup giả.
}
```

Giá trị `false` cho biết thời gian chờ đã hết. Giá trị `true` chỉ cho biết thời gian chờ chưa được xác định là đã hết trước khi phương thức trả về; nó không chứng minh predicate đúng hoặc bảo đảm có signal nghiệp vụ, vì đánh thức giả vẫn có thể xảy ra. Giá trị trả về không thay thế việc kiểm tra trạng thái chia sẻ dưới lock.

### 6.4. awaitUntil và đồng hồ lịch

`awaitUntil(Date deadline)` nhận thời điểm tuyệt đối. Vì `Date` biểu diễn thời gian lịch, việc chờ có thể chịu ảnh hưởng của điều chỉnh đồng hồ hệ thống. Với timeout tương đối kiểu “chờ tối đa 500 ms”, `awaitNanos` và `System.nanoTime()` thường dễ kiểm soát hơn.

Dùng `awaitUntil` khi yêu cầu thực sự gắn với thời điểm lịch và ứng dụng đã xác định cách xử lý việc đồng hồ hệ thống thay đổi.

## 7. Interruption khi đang await

`await()` là thao tác chờ có thể bị interrupt. Nếu thread đang chờ nhận interrupt, phương thức có thể ném `InterruptedException`.

Khi ngoại lệ được ném, trạng thái interrupt thường bị xóa. Với `Condition` gắn với `Lock`, thread phải lấy lại lock trước khi `await()` ném `InterruptedException`, vì vậy khối `finally` vẫn có thể unlock đúng cách.

Mẫu truyền ngoại lệ lên:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }

    useResource();
} finally {
    lock.unlock();
}
```

Nếu phương thức không thể khai báo `throws InterruptedException`, khôi phục cờ interrupt rồi kết thúc hoặc chuyển đổi thành ngoại lệ phù hợp:

```java
lock.lock();
try {
    while (!ready) {
        try {
            condition.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return;
        }
    }

    useResource();
} finally {
    lock.unlock();
}
```

Không bắt `InterruptedException` rồi bỏ qua. Nếu khôi phục cờ nhưng vẫn tiếp tục gọi `await()` trong vòng lặp không có điều kiện thoát, lần chờ tiếp theo có thể ném ngoại lệ ngay và tạo vòng lặp bận.

### 7.1. lock() và lockInterruptibly() khác nhau

- `lock()` chờ lấy lock theo hợp đồng không interruptible; interrupt không làm lời gọi này ném `InterruptedException`.
- `lockInterruptibly()` cho phép thread bị interrupt trong lúc chờ lấy lock và ném `InterruptedException`.
- `Condition.await()` chờ predicate sau khi thread đã giữ lock; thao tác chờ này có thể bị interrupt.

Nếu API cần phản ứng với cancellation ngay cả khi đang đợi lock, cân nhắc `lockInterruptibly()`.

## 8. Các lỗi thường gặp khi dùng if thay cho while

| Cách viết sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| `if (count == 0) notEmpty.await()` | Đánh thức giả có thể làm consumer đọc khi queue rỗng | Dùng `while (count == 0)` |
| Nghĩ `signal()` chuyển phần tử cho waiter | Thread khác có thể lấy phần tử trước | Kiểm tra lại predicate sau khi lấy lock |
| Dùng `signalAll()` rồi bỏ vòng lặp | Nhiều waiter cạnh tranh cùng tài nguyên | Mỗi waiter kiểm tra predicate riêng |
| Đọc predicate ngoài lock | Race giữa kiểm tra và chờ | Đọc và cập nhật predicate dưới cùng lock |
| Gọi `await()` khi không giữ lock | Có thể ném `IllegalMonitorStateException` | Lock trước khi await |
| Cập nhật trạng thái ngoài lock rồi signal | Waiter có thể thấy giao thức trạng thái không nhất quán | Cập nhật predicate và signal trong critical section |
| Reset timeout sau mỗi lần thức dậy | Tổng thời gian chờ có thể vượt deadline | Dùng remaining time/deadline |
| Bắt interruption rồi tiếp tục chờ | Worker có thể không dừng hoặc quay bận | Truyền exception hoặc restore flag rồi thoát |
| Gọi signal trên condition không liên quan | Waiter cần thiết có thể vẫn ngủ | Signal condition gắn với predicate vừa đổi |
| Nghĩ signalAll bảo đảm mọi waiter chạy | Waiter vẫn phải cạnh tranh lấy lock và kiểm tra predicate | Xem signalAll là đánh thức, không phải cấp quyền |

## 9. signal hay signalAll trong thiết kế thực tế?

Chọn `signal()` khi một thay đổi trạng thái thường chỉ cho phép một waiter tiếp tục. Ví dụ thêm một phần tử vào buffer thường chỉ cần đánh thức một consumer.

Chọn `signalAll()` khi:

- Một trạng thái toàn cục thay đổi và mọi waiter cần kiểm tra lại.
- Dịch vụ chuyển sang trạng thái đóng.
- Một điều kiện có thể cho phép nhiều waiter tiếp tục.
- Không thể xác định waiter cụ thể nào phù hợp để đánh thức.

`signalAll()` có thể tạo nhiều lần thức dậy và tranh chấp lock (*thundering herd*). Mỗi thread vẫn phải kiểm tra predicate trong `while`; các thread không đủ điều kiện sẽ chờ lại.

Không dùng `signal()` chỉ để tối ưu hiệu năng nếu giao thức có thể khiến waiter phù hợp không được đánh thức. Tính đúng đắn của predicate và điều kiện tiến triển quan trọng hơn việc giảm số thread thức dậy.

## 10. Condition và vòng đời của trạng thái đóng

Trong một buffer thực tế, có thể cần trạng thái `closed`. Khi đóng, producer không được thêm phần tử nữa và consumer cần biết khi nào không còn dữ liệu.

Predicate của consumer có thể là:

`count > 0 || closed`

Consumer chờ khi cả hai đều sai:

```java
while (count == 0 && !closed) {
    notEmpty.await();
}

if (count == 0 && closed) {
    return null; // Không còn dữ liệu và buffer đã đóng.
}

return removeItem();
```

Khi đóng buffer:

```java
lock.lock();
try {
    closed = true;
    notEmpty.signalAll();
    notFull.signalAll();
} finally {
    lock.unlock();
}
```

`signalAll()` đánh thức cả producer đang chờ chỗ trống và consumer đang chờ phần tử để chúng kiểm tra lại trạng thái `closed`. Producer sau khi thức dậy phải kiểm tra `closed` và từ chối thêm dữ liệu.

Ví dụ predicate phía producer:

```java
while (count == items.length && !closed) {
    notFull.await();
}

if (closed) {
    throw new IllegalStateException("buffer is closed");
}

insertItem(item);
count++;
notEmpty.signal();
```

Đây là ví dụ về predicate kết hợp nhiều trường. Mọi trường liên quan (`count`, `closed`) phải được bảo vệ bởi cùng lock để mỗi waiter đọc được một trạng thái nhất quán.

## 11. Bài tập tự kiểm tra

Cho đoạn mã:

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

Hãy trả lời:

1. Vì sao dùng `if` ở đây không an toàn?
2. Đánh thức giả có thể dẫn đến tình huống nào?
3. Ngay cả khi có `signal()`, vì sao predicate vẫn có thể sai lúc waiter tiếp tục?
4. `await()` giải phóng lock vào thời điểm nào và lấy lại lock khi nào?
5. Vì sao `await()` phải được gọi khi đang giữ lock?
6. `signal()` có chuyển quyền sở hữu lock cho waiter không?
7. Khi nào nên dùng `signalAll()`?
8. Vì sao `signalAll()` vẫn cần `while`?
9. `awaitNanos()` trả về thông tin gì?
10. Vì sao không nên đặt lại toàn bộ timeout sau mỗi lần thức dậy?
11. Vì sao dùng `System.nanoTime()` tốt hơn `currentTimeMillis()` cho timeout tương đối?
12. Khi `await()` ném `InterruptedException`, code nên làm gì với tín hiệu interrupt?
13. Khác biệt giữa `lock()` và `lockInterruptibly()` là gì?
14. Nếu buffer đóng, predicate của consumer nên kết hợp những trạng thái nào?

**Gợi ý đáp án:**

1. `await()` có thể trả về mà predicate vẫn sai; `if` không kiểm tra lại.
2. Consumer thức dậy khi queue vẫn rỗng rồi gọi `remove()`, dẫn tới lỗi hoặc trạng thái sai.
3. Thread khác có thể lấy phần tử trước khi waiter lấy lại lock; signal không cấp riêng tài nguyên.
4. `await()` nhả lock khi bắt đầu chờ và lấy lại lock trước khi trả về hoặc ném `InterruptedException`.
5. Condition thuộc lock; thao tác await cần giải phóng và reacquire lock theo hợp đồng.
6. Không. Waiter phải cạnh tranh lấy lại lock.
7. Khi mọi waiter cần biết trạng thái toàn cục đã thay đổi hoặc nhiều waiter có thể đủ điều kiện.
8. Vì mỗi waiter phải tự kiểm tra predicate sau khi lấy lock.
9. Ước lượng số nanosecond còn lại của timeout.
10. Vì các lần thức dậy giả hoặc signal không làm predicate đúng có thể kéo dài tổng thời gian chờ vô hạn.
11. `nanoTime()` đo elapsed time và không phụ thuộc điều chỉnh đồng hồ lịch.
12. Truyền ngoại lệ lên hoặc khôi phục cờ interrupt rồi kết thúc theo chính sách.
13. `lockInterruptibly()` có thể bị interrupt trong lúc chờ lock; `lock()` không cung cấp hành vi chờ interruptible đó.
14. `count > 0` hoặc `closed`; consumer chỉ kết thúc khi `count == 0 && closed`.

## 12. Tài liệu tham khảo

- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): hợp đồng await, signal, spurious wakeup, timeout và interruption.
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng lock, unlock và memory synchronization.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): triển khai Lock và tạo Condition.
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): chuyển đổi đơn vị thời gian.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): happens-before và đồng bộ hóa bộ nhớ.

**Ghi nhớ:** `Condition.await()` có thể thức dậy do signal, interruption, timeout hoặc đánh thức giả. Dù vì lý do nào, thread phải lấy lại lock và kiểm tra predicate trong `while` trước khi tiếp tục. Cập nhật trạng thái và signal dưới cùng lock; chọn `signal` hay `signalAll` theo số waiter có thể tiến triển; dùng remaining time cho deadline và xử lý interruption theo chính sách vòng đời của thread.
