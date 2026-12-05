# await, signal và signalAll

## 1. Condition dùng để phối hợp thread theo điều kiện nào?

Khi nhiều thread chia sẻ trạng thái, một thread có thể cần chờ cho tới khi một điều kiện trở thành đúng: queue có phần tử, buffer có chỗ trống, tài nguyên đã sẵn sàng hoặc service chuyển sang trạng thái đóng. Cơ chế chờ cần nhường lock trong lúc chờ để thread khác có thể thay đổi trạng thái.

Trong Java, interface `Condition` kết hợp với `Lock` cung cấp ba thao tác cốt lõi:

- `await()`: thread đang giữ lock kiểm tra điều kiện; nếu chưa đúng, nó atomically nhả lock và chờ.
- `signal()`: đánh thức một thread đang chờ trên Condition đó.
- `signalAll()`: đánh thức tất cả thread đang chờ trên Condition đó.

Sau khi được đánh thức, thread chờ phải lấy lại lock trước khi `await()` trả về. Vì thế, thread luôn kiểm tra lại điều kiện dưới cùng lock bảo vệ trạng thái.

`Condition` được đưa vào từ Java 5 cùng framework `java.util.concurrent.locks` và vẫn là API chuẩn hiện đại. Nó đặc biệt hữu ích khi một lock cần quản lý nhiều nhóm điều kiện chờ, ví dụ producer chờ buffer có chỗ còn consumer chờ buffer có dữ liệu.

## 2. Tạo Condition từ Lock

Một `Condition` được tạo từ một đối tượng `Lock`:

```java
Lock lock = new ReentrantLock();

Condition condition = lock.newCondition();
```

Condition gắn với lock đã tạo ra nó. Để gọi `await()`, `signal()` hoặc `signalAll()`, thread phải đang giữ lock tương ứng. Nếu không, implementation thường ném `IllegalMonitorStateException`.

Ví dụ:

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

Trong thực tế, nếu muốn thread có thể dừng khi bị interrupt ngay cả lúc đang đợi lock, dùng `lockInterruptibly()`:

```java
lock.lockInterruptibly();
try {
    while (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Nếu `lockInterruptibly()` ném `InterruptedException`, lock chưa được lấy và khối `try` chưa bắt đầu. Nếu `await()` ném exception, Condition đã reacquire lock trước khi ném; khối `finally` vẫn giải phóng lock đúng cách.

## 3. await(): nhả lock trong khi chờ và lấy lại trước khi trở về

Khi thread gọi `condition.await()`, hợp đồng quan trọng là:

1. Thread phải đang giữ lock liên kết với Condition.
2. Thread được đưa vào trạng thái chờ trên Condition.
3. Lock được nhả atomically cùng với thao tác bắt đầu chờ.
4. Thread tiếp tục chờ cho tới khi được signal, bị interrupt hoặc gặp tình huống wakeup được cho phép.
5. Trước khi `await()` trả về hoặc ném `InterruptedException`, thread phải reacquire lock.

Sơ đồ:

```text
Thread A                         Thread B
--------                         --------
lock.lock()
kiểm tra predicate = false
condition.await()
  | nhả lock atomically
  |----------------------------> lock.lock()
                                 cập nhật state
                                 condition.signal()
                                 lock.unlock()
  <----------------------------- được đánh thức
reacquire lock
kiểm tra predicate lần nữa
tiếp tục hoặc await lại
lock.unlock()
```

Nếu `await()` không nhả lock, thread khác sẽ không thể vào vùng tới hạn để làm điều kiện trở thành đúng. Đây là lý do await phải gắn với một Lock và thực hiện nhả/nhận lock theo giao thức.

**Signal không chuyển quyền sở hữu lock ngay lập tức.** Thread gọi signal vẫn giữ lock cho tới khi tự unlock. Thread được đánh thức chỉ tiếp tục sau khi lấy lại lock thành công.

## 4. Luôn kiểm tra predicate trong vòng while

Mẫu đúng là:

```java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }

    performAction();
} finally {
    lock.unlock();
}
```

Không dùng `if`:

```java
lock.lock();
try {
    if (!conditionIsTrue()) {
        condition.await();
    }

    performAction(); // Có thể chạy khi điều kiện vẫn false.
} finally {
    lock.unlock();
}
```

Có ba lý do phải dùng `while`:

- **Spurious wakeup:** thread có thể thức dậy dù không nhận signal tương ứng với điều kiện nghiệp vụ.
- **Predicate có thể thay đổi trước khi thread lấy lại lock:** một thread khác có thể tiêu thụ tài nguyên trước khi thread vừa được signal reacquire lock.
- **signalAll đánh thức nhiều thread:** tất cả cùng cạnh tranh lock, nhưng chỉ một số thread có thể làm điều kiện đúng; thread còn lại phải chờ tiếp.

Vì vậy, signal chỉ là lời nhắc “hãy kiểm tra lại trạng thái”. Predicate được bảo vệ bởi lock mới là nguồn sự thật.

## 5. signal(): đánh thức một waiter

`signal()` đánh thức một thread đang chờ trên Condition. Nếu không có thread nào chờ tại thời điểm gọi, tín hiệu không được lưu lại để dành cho waiter đến sau.

```java
lock.lock();
try {
    ready = true;
    condition.signal();
} finally {
    lock.unlock();
}
```

Một số điểm quan trọng:

- Caller phải đang giữ lock liên kết với Condition.
- Nếu có nhiều waiter, API Condition không nên được hiểu là bảo đảm chọn đúng waiter theo một thứ tự nghiệp vụ cụ thể; hành vi thứ tự có thể phụ thuộc implementation.
- Thread được đánh thức chưa chạy ngay; nó phải đợi signaler nhả lock rồi reacquire lock.
- Nếu không có waiter, signal không tạo một “token” để thread tương lai bỏ qua await.

Với một producer thêm đúng một phần tử vào buffer, `signal()` trên Condition “not empty” thường phù hợp vì một consumer có thể lấy phần tử đó.

## 6. signalAll(): đánh thức tất cả waiter hiện tại

`signalAll()` đánh thức tất cả thread đang chờ trên Condition tại thời điểm gọi:

```java
lock.lock();
try {
    configurationReady = true;
    condition.signalAll();
} finally {
    lock.unlock();
}
```

Các waiter được chuyển sang cạnh tranh reacquire lock. Chúng không chạy đồng thời bên trong vùng bảo vệ bởi cùng lock; từng thread lấy lock theo cơ chế của implementation rồi kiểm tra lại predicate.

Các tình huống thường cân nhắc `signalAll()`:

- Một trạng thái toàn cục đổi từ “chưa sẵn sàng” sang “đã sẵn sàng” và mọi waiter đều có thể tiếp tục.
- Service đóng, cần đánh thức cả producer và consumer đang chờ để chúng thoát.
- Một thay đổi có thể làm predicate của nhiều nhóm waiter cùng trở thành đúng.
- Không thể xác định waiter cụ thể nào cần được đánh thức và việc chỉ đánh thức một thread có thể làm tiến trình bị kẹt.

Đánh đổi là nhiều thread có thể thức dậy rồi lần lượt phát hiện predicate vẫn chưa đúng. Hiện tượng nhiều thread tranh lock sau một lần broadcast thường được gọi là thundering herd.

## 7. Signal phải đi cùng thay đổi trạng thái dưới cùng lock

Một lỗi phổ biến là gọi signal nhưng thay đổi predicate ở ngoài lock:

```java
// Không nên: state không được bảo vệ cùng giao thức với Condition.
ready = true;

lock.lock();
try {
    condition.signal();
} finally {
    lock.unlock();
}
```

Cách đúng là thay đổi trạng thái và signal trong cùng vùng tới hạn:

```java
lock.lock();
try {
    ready = true;
    condition.signalAll();
} finally {
    lock.unlock();
}
```

Điều này tạo giao thức rõ ràng:

- Waiter kiểm tra predicate khi giữ lock.
- Nếu predicate sai, waiter gọi await; thao tác nhả lock và chờ là atomic theo hợp đồng Condition.
- Signaler lấy cùng lock, cập nhật predicate và signal.
- Waiter được đánh thức, reacquire cùng lock rồi kiểm tra predicate mới.

Nếu predicate không được bảo vệ bởi cùng lock, có thể xảy ra lost notification hoặc visibility bug. Không dựa vào signal riêng lẻ để công bố trạng thái không được đồng bộ.

## 8. Vì sao signal trước await không được ghi nhớ?

Condition không phải một semaphore. Signal không được lưu thành permit nếu chưa có waiter.

Ví dụ:

```java
lock.lock();
try {
    condition.signal(); // Hiện chưa có waiter.
} finally {
    lock.unlock();
}

// Thread khác gọi await sau đó vẫn có thể chờ.
```

Điều này không gây lỗi nếu chương trình thiết kế đúng theo predicate:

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

Nếu signaler đã đặt `ready = true` dưới cùng lock trước khi waiter vào, waiter sẽ thấy predicate đúng và không gọi await. Tín hiệu không cần được lưu vì trạng thái đã biểu diễn điều kiện cần thiết.

**Không viết logic “đợi một signal” nếu ý nghĩa thật là “đợi một điều kiện trạng thái”.** Hãy lưu trạng thái/predicate và kiểm tra nó dưới lock.

## 9. Nhiều Condition trên cùng một Lock

Một lợi ích của `Condition` là một lock có thể tạo nhiều condition queue riêng biệt. Ví dụ buffer giới hạn có hai nhóm waiter:

- Consumer chờ buffer **không rỗng**.
- Producer chờ buffer **chưa đầy**.

```java
final Lock lock = new ReentrantLock();
final Condition notEmpty = lock.newCondition();
final Condition notFull = lock.newCondition();
```

Nếu chỉ dùng một Condition và gọi `signal()`, có thể đánh thức nhầm nhóm waiter: producer được đánh thức trong khi buffer vẫn đầy, còn consumer đang cần dữ liệu vẫn ngủ. Với hai Condition riêng, producer chỉ signal nhóm consumer sau khi thêm phần tử; consumer chỉ signal nhóm producer sau khi lấy phần tử.

Sơ đồ:

```text
                    cùng một Lock
                         |
             +-----------+-----------+
             |                       |
          notEmpty                 notFull
             |                       |
       Consumer chờ             Producer chờ
       buffer có dữ liệu        buffer có chỗ
```

Các Condition có wait set riêng nhưng vẫn dùng chung lock để bảo vệ state. Đây là cách tổ chức dễ đọc và tránh đánh thức nhóm không liên quan.

## 10. Ví dụ hoàn chỉnh: bounded buffer dùng notEmpty và notFull

Ví dụ dưới đây dùng `LinkedList` làm buffer, một `ReentrantLock` và hai Condition. Mỗi thao tác kiểm tra predicate trong while, cập nhật state và signal nhóm waiter phù hợp khi vẫn giữ lock.

```java
import java.util.LinkedList;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final LinkedList<E> items = new LinkedList<E>();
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
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();
            }

            items.addLast(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }

            E item = items.removeFirst();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

Giải thích:

- Producer gọi `put`; nếu buffer đầy, nó chờ trên `notFull`.
- Consumer gọi `take`; nếu buffer rỗng, nó chờ trên `notEmpty`.
- Khi producer thêm một phần tử, nó gọi `notEmpty.signal()` để đánh thức một consumer.
- Khi consumer lấy một phần tử, nó gọi `notFull.signal()` để đánh thức một producer.
- Mọi truy cập `items` đều nằm trong cùng lock.
- Nếu thread bị interrupt trong lúc await, exception được truyền ra và finally giải phóng lock.

Đây là ví dụ minh họa Condition. Trong ứng dụng thực tế, nếu chỉ cần bounded producer-consumer queue, `ArrayBlockingQueue` hoặc một implementation `BlockingQueue` phù hợp thường đơn giản và ít lỗi hơn. Tự viết buffer chỉ hợp lý khi cần semantics riêng.

## 11. Khi nào dùng signal hay signalAll trong buffer?

Với buffer một phần tử mỗi lần:

- Sau `put`, có thêm một phần tử, thường chỉ cần đánh thức một consumer: `notEmpty.signal()`.
- Sau `take`, có thêm một chỗ trống, thường chỉ cần đánh thức một producer: `notFull.signal()`.

Nếu một thao tác thêm nhiều phần tử cùng lúc, có thể cần đánh thức nhiều consumer. Lựa chọn gồm gọi signal nhiều lần tương ứng số phần tử thêm, hoặc `signalAll()` để tất cả tự kiểm tra predicate. Cách phù hợp phụ thuộc số waiter, kích thước batch và chi phí thức dậy dư thừa.

Khi buffer đóng, mọi producer đang đợi chỗ trống và consumer đang đợi dữ liệu cần biết trạng thái mới để thoát. Khi đó `signalAll()` trên cả hai Condition thường phù hợp hơn một signal đơn lẻ.

Không dùng `signalAll()` như mặc định cho mọi lần put/take trong hệ thống tải cao; nó có thể đánh thức nhiều thread không thể tiến triển.

## 12. awaitUninterruptibly(): chờ mà không ném InterruptedException

`awaitUninterruptibly()` chờ cho đến khi được signal, nhưng không kết thúc lời gọi bằng `InterruptedException`. Nếu thread bị interrupt trong lúc chờ, nó vẫn tiếp tục đợi; khi trở về, interrupt status được giữ lại.

```java
lock.lock();
try {
    while (!ready) {
        condition.awaitUninterruptibly();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Chỉ dùng khi hợp đồng của thao tác thực sự yêu cầu không thoát vì interrupt. Nếu hệ thống cần shutdown nhanh hoặc hủy task, phương thức này có thể làm thread khó dừng.

Trong phần lớn worker/service code, `await()` có thể interrupt thường dễ phối hợp lifecycle hơn. Nếu dùng awaitUninterruptibly, vẫn cần một cơ chế predicate báo shutdown và signalAll để thread thoát.

## 13. awaitNanos(): chờ với ngân sách thời gian còn lại

`awaitNanos(long nanosTimeout)` chờ tối đa số nano giây chỉ định và trả về ước lượng thời gian còn lại. Giá trị dương cho biết có thể còn ngân sách; giá trị bằng hoặc nhỏ hơn 0 cho biết thời gian chờ đã hết.

Mẫu dùng đúng vẫn kiểm tra predicate trong vòng while:

```java
public boolean awaitReady(long timeout, TimeUnit unit)
        throws InterruptedException {
    long remaining = unit.toNanos(timeout);

    lock.lockInterruptibly();
    try {
        while (!ready) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = condition.awaitNanos(remaining);
        }
        return true;
    } finally {
        lock.unlock();
    }
}
```

Cần khai báo `ready`, `condition` và `lock` trong cùng class; đoạn trên minh họa một method của class quản lý trạng thái.

`awaitNanos` phù hợp khi cần giữ một ngân sách thời gian chờ qua nhiều lần wakeup. Nếu dùng vòng lặp và gọi lại một timeout đầy đủ sau mỗi lần thức dậy, tổng thời gian chờ có thể vượt deadline ban đầu.

## 14. await(time, unit): kết quả boolean không thay predicate

Condition cũng có phương thức timed wait:

```java
boolean signalled = condition.await(2, TimeUnit.SECONDS);
```

Giá trị trả về cho biết lời gọi được signal trước khi hết thời gian chờ theo hợp đồng API. Tuy nhiên, ngay cả khi trả true, predicate nghiệp vụ vẫn phải được kiểm tra lại dưới lock. Thread khác có thể đã thay đổi trạng thái trước khi thread này reacquire lock.

Mẫu:

```java
lock.lockInterruptibly();
try {
    long remaining = TimeUnit.SECONDS.toNanos(2);

    while (!ready) {
        if (remaining <= 0L) {
            return false;
        }
        remaining = condition.awaitNanos(remaining);
    }

    return true;
} finally {
    lock.unlock();
}
```

Trong ví dụ, kết quả cuối cùng dựa trên `ready`, không dựa riêng vào việc một lần await được signal. `awaitNanos` cũng giúp giữ nguyên ngân sách khi vòng lặp thức dậy nhiều lần.

## 15. await() và InterruptedException

`await()` là interruptible. Nếu thread bị interrupt trong khi chờ, nó có thể ném `InterruptedException`. Theo hợp đồng Condition, lock được reacquire trước khi exception được ném; trạng thái interrupt của thread bị xóa khi exception được ném.

Nếu phương thức hiện tại có thể truyền exception lên caller, thường nên khai báo `throws InterruptedException`:

```java
public void waitUntilReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}
```

Nếu bắt exception tại ranh giới không thể truyền tiếp, khôi phục interrupt status sau khi thực hiện cleanup:

```java
try {
    worker.waitUntilReady();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Không nuốt exception rồi tiếp tục vòng lặp như chưa có gì xảy ra. Interrupt thường là tín hiệu yêu cầu hủy hoặc shutdown.

## 16. Visibility và happens-before khi dùng Lock/Condition

`Condition` không thay thế Lock; nó hoạt động cùng lock bảo vệ predicate. Khi signaler cập nhật state rồi unlock, thread được đánh thức phải reacquire cùng lock trước khi await trở về.

Các thao tác unlock trên một Lock và lock thành công tiếp theo trên cùng lock tạo quan hệ memory visibility theo hợp đồng của framework locks. Vì vậy, waiter có thể nhìn thấy state mà signaler đã cập nhật trong vùng tới hạn.

Ví dụ:

```java
lock.lock();
try {
    result = computedResult;
    ready = true;
    condition.signal();
} finally {
    lock.unlock();
}
```

Thread chờ sau khi await trở về đã reacquire lock, rồi đọc `ready` và `result` dưới cùng lock. Không cần đánh dấu hai trường là volatile chỉ để truyền dữ liệu qua giao thức lock này.

Nếu thread khác đọc `result` mà không lấy lock, giao thức visibility đã bị phá vỡ. Mọi thread truy cập state dùng chung phải tuân thủ cùng cơ chế đồng bộ.

## 17. Condition khác Object.wait/notify/notifyAll

Cả monitor và Condition đều hỗ trợ chờ theo predicate, nhưng cách gắn kết khác nhau:

| Đặc điểm | Object.wait/notify | Lock/Condition |
|---|---|---|
| Cơ chế đồng bộ | Intrinsic monitor của object | Đối tượng Lock tường minh |
| Wait set | Một wait set cho mỗi monitor | Có thể tạo nhiều Condition trên một Lock |
| Nhả khi chờ | wait nhả monitor | await nhả lock liên kết |
| Lấy lại trước khi trở về | Có | Có |
| Chờ interruptible | wait ném InterruptedException | await ném InterruptedException |
| Timed wait | wait với timeout | awaitNanos/await(time, unit) |
| Lock acquisition | synchronized | lock/tryLock/lockInterruptibly |

Condition hữu ích khi cần nhiều nhóm waiter riêng biệt hoặc các tính năng của `Lock` như thử lấy lock, fairness policy hay khả năng interrupt trong lúc chờ lock.

Không trộn `synchronized` trên một object với `Condition.await()` của một ReentrantLock rồi kỳ vọng chúng phối hợp. Chúng là hai cơ chế khóa khác nhau; thread phải giữ đúng lock mà Condition liên kết.

## 18. signalAll và thundering herd

`signalAll()` đánh thức toàn bộ waiter hiện tại trên Condition. Khi nhiều thread cùng tranh một lock, chúng sẽ lần lượt reacquire lock; mỗi thread kiểm tra lại predicate. Chỉ thread mà điều kiện phù hợp mới có thể tiến hành, các thread còn lại có thể quay lại await.

Ví dụ buffer có một phần tử mới nhưng có 50 consumer đang chờ. Nếu signalAll, cả 50 consumer thức dậy; một consumer lấy phần tử, các consumer khác reacquire lock rồi thấy buffer rỗng và quay lại chờ.

Chi phí có thể gồm:

- Nhiều lần context switch.
- Tranh chấp lock.
- Cache-line contention.
- Thread thức dậy rồi lại ngủ mà không làm được việc.

Dùng signal khi một thay đổi chỉ có thể cho phép một waiter tiến triển. Dùng signalAll khi nhiều waiter cần biết trạng thái toàn cục hoặc khi shutdown phải đánh thức mọi nhóm chờ. Nếu batch cho phép nhiều waiter làm việc, có thể phát nhiều signal hoặc broadcast tùy workload và đo đạc.

## 19. Nhiều predicate và quy tắc chọn Condition

Một lock có thể quản lý nhiều predicate. Ví dụ hệ thống pipeline có các trạng thái:

- `notEmpty`: queue có phần tử.
- `notFull`: queue còn chỗ.
- `started`: worker đã được phép xử lý.
- `terminated`: service đã đóng.

Tạo Condition riêng cho nhóm waiter tương ứng giúp signal đúng nhóm và giảm wakeup không cần thiết. Tuy nhiên, mọi predicate vẫn phải được đọc/ghi dưới cùng lock nếu chúng cùng được bảo vệ bởi lock đó.

Không tạo một Condition cho mỗi phần tử hoặc mỗi request nếu số lượng tăng không kiểm soát; Condition có chi phí quản lý waiter và lifecycle. Chỉ tách khi có các nhóm chờ với predicate khác nhau rõ ràng.

## 20. Đóng service: đánh thức cả producer và consumer

Một buffer có thể cần trạng thái đóng để các thread đang chờ thoát. Khi đóng, cập nhật predicate `closed` và gọi signalAll trên cả hai Condition:

```java
public void close() {
    lock.lock();
    try {
        closed = true;
        notEmpty.signalAll();
        notFull.signalAll();
    } finally {
        lock.unlock();
    }
}
```

Các vòng chờ phải đưa trạng thái đóng vào predicate:

```java
while (items.isEmpty() && !closed) {
    notEmpty.await();
}

if (items.isEmpty() && closed) {
    return null; // Quy ước báo hết dữ liệu sau khi đã drain.
}
```

Với producer:

```java
while (items.size() == capacity && !closed) {
    notFull.await();
}

if (closed) {
    throw new IllegalStateException("buffer is closed");
}
```

Ví dụ giả định buffer không chứa null, nên `null` có thể được dùng làm tín hiệu kết thúc cho consumer. Trong API thật, có thể chọn một kiểu kết quả riêng hoặc sentinel object để biểu diễn trạng thái đóng rõ ràng.

Chỉ gọi signalAll mà không cập nhật `closed` thì waiter thức dậy sẽ thấy predicate cũ vẫn sai và quay lại await.

## 21. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi await ngoài lock | IllegalMonitorStateException | Giữ đúng Lock trước await |
| Gọi signal ngoài lock | IllegalMonitorStateException | Cập nhật predicate và signal dưới cùng lock |
| Dùng if thay while | Spurious wakeup hoặc waiter khác tiêu thụ tài nguyên khiến xử lý sai | Kiểm tra predicate trong while |
| Chỉ signal mà không cập nhật state | Waiter thức dậy nhưng predicate vẫn sai | Thay đổi trạng thái trước signal |
| Nghĩ signal được lưu nếu chưa có waiter | Thread đến sau vẫn chờ | Lưu predicate trong state |
| Nghĩ signal chuyển lock ngay cho waiter | Signaler vẫn giữ lock cho đến unlock | Để waiter reacquire sau khi signaler nhả lock |
| Dùng một Condition cho nhiều nhóm predicate | signal có thể đánh thức nhầm nhóm | Tạo Condition riêng theo predicate |
| signalAll mọi lúc | Thundering herd và tranh lock | Chỉ broadcast khi nhiều waiter cần được đánh thức |
| Nuốt InterruptedException | Mất tín hiệu hủy/shutdown | Truyền exception hoặc khôi phục interrupt |
| Chỉ kiểm tra isSignalled | Predicate có thể không còn đúng khi reacquire lock | Kiểm tra state dưới lock |
| Dùng Condition với monitor khác | Hai cơ chế không phối hợp | Không trộn synchronized/wait với Lock/Condition |
| Quên signalAll khi đóng | Thread có thể mắc kẹt trong await | Cập nhật closed và đánh thức mọi nhóm chờ |

## 22. Bài thực hành

**Bối cảnh:** Xây một buffer giới hạn để producer gửi sự kiện và consumer xử lý. Hệ thống cần dừng an toàn khi service đóng.

### Bài A — await và signal

1. Tạo class buffer có một Lock và một Condition `notEmpty`.
2. Consumer gọi take; khi queue rỗng thì await.
3. Producer thêm phần tử, cập nhật state và signal.
4. Xác minh consumer lấy được phần tử sau khi reacquire lock.
5. Giải thích vì sao await phải nằm trong while.

### Bài B — Hai Condition

1. Thêm Condition `notFull`.
2. Producer chờ khi buffer đầy.
3. Consumer lấy phần tử rồi signal notFull.
4. Chạy nhiều producer và consumer.
5. Giải thích vì sao tách notEmpty/notFull giảm việc đánh thức nhầm nhóm.

### Bài C — signal và signalAll

1. Tạo nhiều consumer đang chờ buffer rỗng.
2. Thêm một phần tử rồi gọi signal.
3. Lặp lại với signalAll.
4. Đo số thread được đánh thức, số lần quay lại await và context switch.
5. Chọn policy phù hợp cho batch một phần tử và batch nhiều phần tử.

### Bài D — Interrupt và timeout

1. Cho một thread chờ await.
2. Interrupt thread đó và kiểm tra InterruptedException.
3. Khôi phục interrupt ở tầng xử lý phù hợp.
4. Thay bằng awaitNanos với deadline hữu hạn.
5. Kiểm tra predicate vẫn được đánh giá lại sau timeout hoặc wakeup.

### Bài E — Shutdown

1. Thêm trạng thái closed.
2. Khi đóng, cập nhật state dưới lock và signalAll cả notEmpty/notFull.
3. Đảm bảo consumer drain dữ liệu còn lại rồi thoát.
4. Đảm bảo producer đang chờ được đánh thức và nhận lỗi đóng buffer.
5. Xác minh không còn thread mắc kẹt sau shutdown.

**Tiêu chí hoàn thành:** giải thích đúng await nhả và reacquire lock, phân biệt signal/signalAll, dùng predicate loop, xử lý interrupt và timeout, và xây được shutdown protocol đánh thức mọi waiter.

## 23. Ghi nhớ trọng tâm

- `Condition` được tạo từ `Lock.newCondition()`; thread phải giữ đúng lock khi gọi await, signal hoặc signalAll.
- `await()` atomically nhả lock và chờ; trước khi trở về hoặc ném InterruptedException, thread reacquire lock.
- Luôn kiểm tra predicate trong `while`, vì có spurious wakeup và trạng thái có thể đổi trước khi waiter lấy lại lock.
- `signal()` đánh thức một waiter hiện tại; nếu không có waiter, tín hiệu không được lưu lại.
- `signalAll()` đánh thức mọi waiter hiện tại trên Condition; chúng vẫn phải reacquire lock và kiểm tra predicate.
- Signal không chuyển lock ngay cho waiter; signaler giữ lock cho đến khi unlock.
- Cập nhật predicate và signal dưới cùng lock để tránh lost notification và bảo đảm visibility.
- Một Lock có thể có nhiều Condition riêng, ví dụ `notEmpty` và `notFull`, giúp đánh thức đúng nhóm waiter.
- `awaitUninterruptibly()` không ném InterruptedException và giữ interrupt status khi trở về; chỉ dùng khi chính sách thực sự cần.
- `awaitNanos()` và `await(time, unit)` hỗ trợ timed wait; vẫn phải kiểm tra predicate.
- Dùng `signalAll()` cho thay đổi toàn cục/shutdown; lạm dụng có thể gây thundering herd.
- Condition không phải semaphore và không lưu signal trước khi waiter xuất hiện.
- Không trộn monitor `wait/notify` với Lock/Condition như thể chúng dùng chung một khóa.
- Với producer-consumer thông thường, ưu tiên BlockingQueue; tự xây Condition khi cần giao thức trạng thái riêng.

### Tài liệu tham khảo chuẩn

- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Java SE API — Object.wait/notify](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
