# Các điểm mở rộng tryAcquire, tryRelease và biến thể shared

## 1. AQS giải quyết bài toán gì?

`AbstractQueuedSynchronizer` (AQS) là framework trong `java.util.concurrent.locks` để xây dựng các bộ đồng bộ dựa trên một trạng thái số nguyên và hàng đợi các luồng đang chờ. Thay vì tự viết toàn bộ cơ chế xếp hàng, đánh thức và phối hợp nhiều luồng, lớp con định nghĩa cách một thao tác **thử lấy** hoặc **thử nhả** tài nguyên; AQS cung cấp các vòng acquire/release để quản lý việc chờ.

Các lớp chuẩn như `ReentrantLock`, `Semaphore`, `CountDownLatch` và `ReentrantReadWriteLock` sử dụng các ý tưởng của AQS. Đây là nền tảng triển khai quan trọng của thư viện đồng thời Java và vẫn còn áp dụng trong Java hiện đại.

AQS không phải một lock cụ thể và cũng không tự quyết định ý nghĩa của trạng thái. Lớp con quy định `state` biểu diễn điều gì, khi nào một luồng được phép tiến vào và khi nào việc nhả tài nguyên có thể đánh thức waiter.

Bài thuộc chương **AQS và LockSupport** của module **JAVA_VERSION_JAVA5**. Trọng tâm là các điểm mở rộng:

- `tryAcquire(int)` và `tryRelease(int)` cho chế độ độc quyền.
- `tryAcquireShared(int)` và `tryReleaseShared(int)` cho chế độ chia sẻ.
- `isHeldExclusively()` để mô tả quyền sở hữu độc quyền.
- `getState()`, `setState(int)` và `compareAndSetState(int, int)` để quản lý trạng thái.
- Các template method `acquire`, `release` và biến thể shared do AQS cung cấp.

Các ví dụ dùng cú pháp Java 5. Mục tiêu là hiểu hợp đồng extension point để đọc và đánh giá synchronizer, không khuyến khích tự viết AQS khi các primitive chuẩn đã đáp ứng yêu cầu.

## 2. AQS quản lý state và hàng đợi chờ

Một lớp con của AQS thường dùng state để mô tả trạng thái đồng bộ. AQS cung cấp các phương thức protected:

| Phương thức | Vai trò |
|---|---|
| `getState()` | Đọc trạng thái hiện tại |
| `setState(int)` | Ghi trạng thái |
| `compareAndSetState(expect, update)` | Cập nhật trạng thái bằng CAS |

State là số nguyên có semantics volatile. Các phương thức trên được thiết kế để lớp con triển khai chuyển trạng thái an toàn khi nhiều luồng cạnh tranh.

Ý nghĩa của state hoàn toàn do synchronizer quyết định. Ví dụ:

- Mutex đơn giản: `0` là rảnh, `1` là đang được giữ.
- Reentrant lock: state có thể là số lần giữ khóa.
- Semaphore: state là số permit còn khả dụng.
- CountDownLatch: state là số lần đếm còn lại.

AQS còn quản lý hàng đợi các luồng không thể acquire ngay. Khi thao tác thử thất bại, template method của AQS đưa luồng vào hàng đợi và phối hợp việc chờ/đánh thức. Lớp con không cần tự tạo queue hoặc tự điều phối từng waiter.

Hàng đợi AQS hỗ trợ cả chế độ exclusive và shared. Không dựa vào cấu trúc node, tên field hoặc thuật toán nội bộ cụ thể của một phiên bản JDK; hãy dựa vào hợp đồng protected API và tài liệu Java.

## 3. Hai nhóm chế độ: exclusive và shared

AQS có hai kiểu acquire:

**Exclusive mode**: tại một thời điểm chỉ một luồng được acquire thành công. Đây là mô hình của mutex và write lock.

**Shared mode**: nhiều luồng có thể acquire cùng lúc nếu trạng thái cho phép. Đây là mô hình của semaphore có nhiều permit, read lock hoặc latch cho phép nhiều waiter tiếp tục khi điều kiện đạt.

| Đặc điểm | Exclusive | Shared |
|---|---|---|
| Điểm thử lấy | `tryAcquire(int)` | `tryAcquireShared(int)` |
| Điểm thử nhả | `tryRelease(int)` | `tryReleaseShared(int)` |
| Template acquire | `acquire(int)` | `acquireShared(int)` |
| Template release | `release(int)` | `releaseShared(int)` |
| Kết quả acquire | boolean trong hook | số âm, 0 hoặc dương |
| Số luồng được giữ | Thường một owner | Có thể nhiều luồng |

Một synchronizer có thể chỉ hỗ trợ exclusive, chỉ hỗ trợ shared hoặc phối hợp cả hai. Chỉ override những extension point mà abstraction của lớp con thực sự cần.

Không trộn hai mode tùy tiện. Ví dụ, không dùng `acquireShared` cho mutex độc quyền chỉ vì muốn nhiều luồng cùng chờ; quyền được vào vùng bảo vệ phải phản ánh đúng invariant dữ liệu.

## 4. tryAcquire: thử lấy quyền độc quyền

`tryAcquire(int arg)` là điểm mở rộng để lớp con quyết định một luồng có thể lấy quyền độc quyền ngay lúc này hay không.

Hợp đồng cơ bản:

- Trả `true` nếu luồng hiện tại đã lấy được quyền.
- Trả `false` nếu chưa thể lấy; AQS sẽ quản lý việc xếp hàng/chờ qua template acquire.
- Hook phải là thao tác thử không blocking; không tự gọi `park()` hoặc chờ một luồng khác bên trong hook.
- Ý nghĩa của `arg` do lớp con định nghĩa, chẳng hạn số đơn vị hoặc mode cần acquire.

AQS cung cấp template `acquire(arg)`. Template gọi `tryAcquire(arg)`; nếu thất bại, AQS xếp luồng vào hàng đợi và chờ đến khi có cơ hội thử lại.

Ví dụ mutex dùng state `0`/`1`:

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class MutexSync extends AbstractQueuedSynchronizer {

    protected boolean tryAcquire(int acquires) {
        if (acquires != 1) {
            throw new IllegalArgumentException("acquires phải bằng 1");
        }

        if (compareAndSetState(0, 1)) {
            setExclusiveOwnerThread(
                Thread.currentThread()
            );
            return true;
        }

        return false;
    }
}
~~~

CAS chỉ cho một luồng chuyển state từ `0` sang `1`. Những luồng khác thấy state đã khác `0`, trả `false` và để AQS đưa vào hàng đợi.

Ví dụ này là mutex không reentrant. Nếu owner gọi acquire lần nữa, CAS thất bại và owner có thể tự chờ chính mình. Muốn reentrancy, lớp con phải nhận diện owner hiện tại và tăng hold count thay vì chỉ dùng state `0`/`1`.

## 5. tryRelease: thử nhả quyền độc quyền

`tryRelease(int arg)` quyết định một thao tác release có làm synchronizer chuyển sang trạng thái có thể cho waiter khác acquire hay không.

Hợp đồng:

- Trả `true` khi quyền độc quyền đã được nhả hoàn toàn và waiter có thể được đánh thức.
- Trả `false` nếu tài nguyên vẫn còn được giữ, ví dụ một reentrant lock vẫn còn hold count lớn hơn 0.
- Nếu luồng gọi không có quyền release theo quy tắc của synchronizer, hook thường ném `IllegalMonitorStateException`.
- Việc thay đổi state và owner phải tuân thủ đúng giao thức của lớp con.

Với mutex đơn giản:

~~~java
protected boolean tryRelease(int releases) {
    if (releases != 1) {
        throw new IllegalArgumentException("releases phải bằng 1");
    }

    if (!isHeldExclusively()) {
        throw new IllegalMonitorStateException();
    }

    setExclusiveOwnerThread(null);
    setState(0);
    return true;
}
~~~

Template `release(arg)` gọi hook. Khi hook trả `true`, AQS thực hiện bước đánh thức/lan truyền cơ hội acquire cho waiter phù hợp.

Không trả `true` nếu trạng thái vẫn bị giữ. Nếu synchronizer reentrant và hold count giảm từ 3 xuống 2, waiter khác chưa được phép acquire; hook cần trả `false`. Chỉ lần release cuối cùng, khi hold count về 0, mới trả `true`.

## 6. isHeldExclusively: xác định owner hiện tại

`isHeldExclusively()` cho biết luồng hiện tại có đang sở hữu synchronizer theo chế độ độc quyền hay không.

Với mutex ví dụ:

~~~java
protected boolean isHeldExclusively() {
    return getState() == 1
        && getExclusiveOwnerThread() == Thread.currentThread();
}
~~~

Phương thức này hữu ích khi lớp con cần kiểm tra quyền sở hữu trong thao tác như release hoặc khi dùng `ConditionObject`.

Không suy ra owner chỉ từ state nếu state không mã hóa danh tính luồng. State `1` cho biết mutex đang bị giữ, nhưng cần owner thread để xác định luồng nào được quyền nhả.

Với synchronizer shared như semaphore, thường không có một owner duy nhất; `isHeldExclusively()` không phải phép kiểm tra phù hợp cho shared acquisition.

## 7. Template acquire và release của AQS

Sau khi định nghĩa các hook, lớp con thường gọi template method thay vì tự quản lý hàng đợi.

| Template method | Hành vi |
|---|---|
| `acquire(arg)` | Acquire exclusive; chờ không interruptible |
| `acquireInterruptibly(arg)` | Acquire exclusive; có thể hủy chờ bằng interruption |
| `tryAcquireNanos(arg, nanos)` | Acquire exclusive với timeout |
| `release(arg)` | Release exclusive và đánh thức waiter khi hook cho biết đã nhả hoàn toàn |
| `acquireShared(arg)` | Acquire shared; chờ không interruptible |
| `acquireSharedInterruptibly(arg)` | Acquire shared; có thể hủy chờ |
| `tryAcquireSharedNanos(arg, nanos)` | Acquire shared với timeout |
| `releaseShared(arg)` | Release shared và lan truyền đánh thức nếu hook yêu cầu |

Template method chứa logic phối hợp queue, retry và chờ. Lớp con chỉ mô tả quy tắc chuyển trạng thái thông qua hook.

Đoạn sau minh họa wrapper gọi các template method của AQS. Nó ghép với các hook `MutexSync` ở các mục trước; ví dụ `SimpleMutex` hoàn chỉnh được trình bày ở mục 19:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

final class Mutex {
    private final MutexSync sync = new MutexSync();

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly()
            throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long timeout, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(
            1,
            unit.toNanos(timeout)
        );
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }
}
~~~

Để wrapper gọi được phép thử ngay, lớp con có thể cung cấp một phương thức public nhỏ:

~~~java
boolean tryAcquireOnce() {
    return tryAcquire(1);
}
~~~

Phương thức này phải nằm trong `MutexSync`, nơi có thể gọi protected hook. Wrapper chỉ chuyển yêu cầu sang synchronizer; nó không tự truy cập state.

## 8. Shared mode: hợp đồng đặc biệt của tryAcquireShared

`tryAcquireShared(int arg)` trả về một số nguyên thay vì boolean. Ba miền kết quả có ý nghĩa khác nhau:

| Kết quả | Ý nghĩa |
|---|---|
| Số âm | Acquire thất bại; chưa được phép vào |
| `0` | Acquire thành công, nhưng hiện không thể cấp thêm shared acquisition |
| Số dương | Acquire thành công và có thể vẫn còn khả năng cấp thêm shared acquisition |

AQS dùng kết quả này để quyết định có cần đưa luồng vào hàng đợi hay có thể tiếp tục lan truyền shared acquisition cho waiter khác.

Ví dụ semaphore có permit:

- Nếu số permit không đủ, trả số âm.
- Nếu lấy vừa hết permit, trả `0`.
- Nếu sau khi lấy vẫn còn permit, trả số dương.

Hook vẫn phải là thao tác thử không blocking. Nếu không đủ permit, trả số âm để template `acquireShared` quản lý việc chờ; không tự `sleep()` hoặc `park()` bên trong hook.

## 9. tryReleaseShared: nhả và lan truyền shared acquisition

`tryReleaseShared(int arg)` thực hiện cập nhật trạng thái khi một luồng nhả tài nguyên shared.

Hợp đồng:

- Trả `true` nếu việc release có thể làm một hoặc nhiều waiter shared tiến triển và AQS nên thực hiện lan truyền.
- Trả `false` nếu không cần thực hiện bước lan truyền đánh thức.
- Hook có trách nhiệm cập nhật state an toàn khi nhiều luồng release đồng thời.

Với semaphore, tăng số permit là một lần release có thể cho phép waiter tiếp tục. Vì thế, sau khi CAS tăng state thành công, hook thường trả `true`.

Khác với exclusive release, không có một owner duy nhất cần được xóa. Nhiều luồng có thể release permit theo chính sách của synchronizer.

Không dùng `tryReleaseShared` để biểu diễn một thao tác release độc quyền. Hai hook có hợp đồng khác nhau và AQS sử dụng chúng trong hai mode khác nhau.

## 10. Ví dụ shared synchronizer: cổng permit tối giản

Ví dụ sau minh họa state là số permit còn lại. Nó chỉ nhằm giải thích hook shared; trong ứng dụng thực tế, ưu tiên dùng `Semaphore` chuẩn nếu cần semaphore.

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class PermitSync extends AbstractQueuedSynchronizer {

    PermitSync(int permits) {
        if (permits < 0) {
            throw new IllegalArgumentException("permits âm");
        }
        setState(permits);
    }

    protected int tryAcquireShared(int acquires) {
        if (acquires <= 0) {
            throw new IllegalArgumentException("acquires phải dương");
        }

        for (;;) {
            int available = getState();
            int remaining = available - acquires;

            if (remaining < 0) {
                return -1;
            }

            if (compareAndSetState(available, remaining)) {
                return remaining;
            }
        }
    }

    protected boolean tryReleaseShared(int releases) {
        if (releases <= 0) {
            throw new IllegalArgumentException("releases phải dương");
        }

        for (;;) {
            int current = getState();
            int next = current + releases;

            if (next < current) {
                throw new Error("Vượt miền permit");
            }

            if (compareAndSetState(current, next)) {
                return true;
            }
        }
    }

    boolean tryAcquireSharedOnce(int acquires) {
        return tryAcquireShared(acquires) >= 0;
    }
}

final class PermitGate {
    private final PermitSync sync;

    PermitGate(int permits) {
        sync = new PermitSync(permits);
    }

    void acquire() throws InterruptedException {
        sync.acquireSharedInterruptibly(1);
    }

    boolean tryAcquire() {
        return sync.tryAcquireSharedOnce(1);
    }

    void release() {
        sync.releaseShared(1);
    }
}
~~~

Kết quả `0` vẫn là acquire thành công; vì vậy phép kiểm tra là `>= 0`, không phải `> 0`.

Ví dụ này không triển khai fairness và không thay thế `Semaphore`. Nó chỉ làm rõ cách state, CAS và ba miền kết quả của `tryAcquireShared` phối hợp với template shared acquire.

## 11. Phân biệt mutex và semaphore qua state

Hai synchronizer có thể cùng dùng một `int state`, nhưng ý nghĩa và hook khác nhau:

| Thành phần | Mutex exclusive | Semaphore shared |
|---|---|---|
| State | `0` rảnh, `1` đang giữ | Số permit còn |
| Acquire hook | `tryAcquire` | `tryAcquireShared` |
| Thành công | `true` | `0` hoặc số dương |
| Thất bại | `false` | Số âm |
| Release hook | `tryRelease` | `tryReleaseShared` |
| Release thành công | Trả `true` khi nhả hoàn toàn | Trả `true` khi có thể đánh thức waiter |
| Số luồng đồng thời | Một owner | Theo số permit |

Không có quy ước rằng state bằng 0 luôn có nghĩa là rảnh. Với semaphore, state bằng 0 có nghĩa là không còn permit; với latch, state bằng 0 có thể nghĩa là điều kiện đã hoàn tất. Lớp con định nghĩa semantics.

## 12. ConditionObject và yêu cầu của exclusive synchronizer

AQS cung cấp `ConditionObject` cho synchronizer độc quyền. Một lớp con có thể tạo condition:

~~~java
final class MutexSync extends AbstractQueuedSynchronizer {
    // tryAcquire, tryRelease, isHeldExclusively...

    Condition newCondition() {
        return new ConditionObject();
    }
}
~~~

Condition cho phép một luồng chờ predicate trong khi tạm nhả quyền độc quyền, rồi lấy lại quyền trước khi tiếp tục. Các thao tác `await`, `signal` và `signalAll` cần tuân thủ quyền sở hữu lock.

Để condition hoạt động đúng:

- `isHeldExclusively()` phải xác định chính xác owner hiện tại.
- `tryRelease(savedState)` phải nhả hoàn toàn synchronizer khi condition wait bắt đầu.
- Khi được signal, luồng chờ được chuyển về cơ chế acquire và phải lấy lại trạng thái sở hữu trước khi `await()` trả về.
- Code gọi condition phải kiểm tra predicate trong vòng `while`.

Ví dụ cách dùng:

~~~java
lock.lock();
try {
    while (!conditionIsTrue()) {
        condition.await();
    }
    consumeCondition();
} finally {
    lock.unlock();
}
~~~

Không dùng `ConditionObject` cho semaphore shared như thể nó là condition của một mutex. Condition gắn với exclusive ownership và phụ thuộc hợp đồng release/reacquire của synchronizer.

## 13. AQS phối hợp với LockSupport như thế nào?

`LockSupport` cung cấp các primitive thấp cấp để tạm dừng và đánh thức một thread:

- `park()`: tạm dừng thread hiện tại cho đến khi có permit, interrupt hoặc một lần thức dậy khác theo hợp đồng.
- `unpark(thread)`: cấp permit cho thread chỉ định.
- `parkNanos(nanos)`: chờ tối đa khoảng thời gian tương đối.
- `parkUntil(deadline)`: chờ đến thời điểm tuyệt đối tính theo mili giây từ epoch, thường được tạo bằng `System.currentTimeMillis()`.

AQS dùng cơ chế park/unpark để quản lý waiter sau khi chúng được đưa vào hàng đợi. Lớp con thường không cần gọi trực tiếp `LockSupport`; hãy để AQS thực hiện phần điều phối.

Nếu tự xây dựng synchronizer hoàn toàn mới, cần hiểu các đặc điểm:

- Mỗi thread có tối đa một permit park đang chờ; nhiều lần `unpark` không cộng dồn thành nhiều permit.
- `unpark(thread)` trước `park()` có thể để lại permit, nên lần `park()` tiếp theo không nhất thiết chặn.
- `park()` có thể trở về giả (spurious return); luôn kiểm tra lại điều kiện trong vòng lặp.
- Interrupt làm `park()` trở về nhưng không tự xóa interrupt status.
- `park()` không nhả monitor đang giữ từ khối `synchronized`.

`park/unpark` chỉ cung cấp cơ chế chờ và đánh thức. Không dùng việc thread vừa thức dậy làm bằng chứng rằng điều kiện nghiệp vụ đã đúng; phải đọc lại state qua cơ chế đồng bộ thích hợp.

## 14. Vì sao tryAcquire không được tự park?

Một lỗi thiết kế là đưa cả logic chờ vào hook:

~~~java
protected boolean tryAcquire(int arg) {
    while (getState() != 0) {
        LockSupport.park();
    }

    return compareAndSetState(0, 1);
}
~~~

Cách này phá vỡ mô hình AQS:

- Luồng không được đăng ký đúng cách trong hàng đợi của AQS.
- Có thể bỏ lỡ tín hiệu hoặc thức dậy nhưng không có cơ chế queue/retry đúng.
- Không phối hợp chuẩn với interruption và timeout của template method.
- Có thể tạo vòng chờ bận hoặc deadlock khó chẩn đoán.
- AQS không thể điều phối waiter theo hợp đồng của nó.

`tryAcquire` phải chỉ thử chuyển state và trả kết quả ngay. Nếu thất bại, template `acquire` mới đưa thread vào queue, park và thử lại theo giao thức AQS.

Tương tự, `tryAcquireShared` phải trả số âm khi không đủ điều kiện. Không tự `sleep`, `wait` hay `park` bên trong hook.

## 15. Visibility và thứ tự bộ nhớ

AQS dùng state volatile cùng CAS để đồng bộ chuyển trạng thái. Hợp đồng acquire/release của synchronizer tạo quan hệ memory consistency giữa thao tác release thành công và acquire tương ứng sau đó.

Điều này giúp dữ liệu được cập nhật trước khi release có thể được quan sát bởi luồng acquire thành công tiếp theo theo giao thức đồng bộ.

Tuy nhiên, lớp con phải thiết kế state transition đúng:

- Ghi dữ liệu cần công bố trước khi release state.
- Chỉ báo release hoàn tất khi invariant đã được khôi phục.
- Không truy cập dữ liệu bảo vệ ngoài giao thức acquire/release.
- Không xem `park/unpark` là thay thế cho state volatile/CAS.
- Không công bố object mutable rồi tiếp tục sửa nó mà không đồng bộ.

Nếu một synchronizer trả `true` quá sớm từ `tryRelease`, waiter có thể được đánh thức trong khi invariant chưa sẵn sàng. Nếu trả `false` sai, waiter có thể không được đánh thức dù tài nguyên đã khả dụng. Giá trị trả về của hook là một phần correctness, không chỉ là tối ưu hiệu năng.

## 16. Quan sát hàng đợi chỉ dành cho monitoring

AQS cung cấp một số phương thức quan sát như:

| Phương thức | Ý nghĩa |
|---|---|
| `hasQueuedThreads()` | Có thread đang chờ trong queue không |
| `getQueueLength()` | Ước lượng số thread đang chờ |
| `hasQueuedThread(thread)` | Thread cụ thể có đang chờ không |
| `getFirstQueuedThread()` | Ước lượng thread đứng đầu queue |

Các phương thức này phục vụ chẩn đoán, giám sát hoặc hiển thị trạng thái. Kết quả có thể thay đổi ngay sau khi gọi vì thread liên tục enqueue, dequeue hoặc được đánh thức.

Không dùng `getQueueLength()` để quyết định correctness như “nếu chỉ có một waiter thì được phép bỏ qua lock”. Việc kiểm tra queue và cập nhật state không tạo thành một thao tác nguyên tử.

Lớp con có thể cung cấp metric riêng, nhưng nên giữ các phương thức giám sát không can thiệp vào state đồng bộ.

## 17. Khi nào nên tự mở rộng AQS?

AQS là công cụ cho người xây dựng thư viện hoặc primitive đồng bộ chuyên biệt. Trong ứng dụng thông thường, hãy ưu tiên API có sẵn:

| Yêu cầu | API chuẩn nên cân nhắc |
|---|---|
| Mutual exclusion | `ReentrantLock` hoặc `synchronized` |
| Đọc song song, ghi độc quyền | `ReentrantReadWriteLock` |
| Giới hạn số thao tác đồng thời | `Semaphore` |
| Chờ một số công việc hoàn tất | `CountDownLatch` |
| Đồng bộ nhiều phase và party động | `Phaser` |
| Đồng bộ một nhóm cố định qua nhiều vòng | `CyclicBarrier` |

Chỉ cân nhắc tự viết AQS khi có một abstraction mới với invariant rõ ràng, các API chuẩn không biểu đạt được yêu cầu và nhóm phát triển có thể kiểm thử concurrency ở mức nghiêm túc.

Tự viết synchronizer đòi hỏi xem xét interruption, timeout, reentrancy, fairness, shared propagation, condition, serialization và memory visibility. Một lỗi nhỏ ở hook có thể gây mất tín hiệu, deadlock hoặc hỏng dữ liệu khó tái hiện.

Không truy cập các class nội bộ của JDK hoặc sao chép chi tiết queue implementation từ một phiên bản cụ thể. Chỉ mở rộng qua API public/protected được tài liệu hóa.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Để `tryAcquire` tự chờ hoặc park | Bỏ qua queue và chính sách của AQS | Hook chỉ thử state và trả ngay |
| Trả `true` từ `tryRelease` khi vẫn còn owner | Waiter có thể vào vùng độc quyền quá sớm | Chỉ trả true khi release hoàn toàn |
| Trả `false` sau khi đã nhả hoàn toàn | Waiter có thể không được đánh thức | Trả đúng tín hiệu release theo invariant |
| Nhầm `0` trong shared acquire là thất bại | Từ chối một acquire đã thành công | Nhớ số âm mới là thất bại |
| Trả số dương khi không đủ permit | Cho phép quá số lượng tài nguyên | CAS state và trả số âm khi remaining âm |
| Quên kiểm tra owner trong exclusive release | Thread khác có thể nhả khóa | Xác minh `isHeldExclusively()` |
| Dùng state mà không có quy tắc rõ ràng | Chuyển trạng thái không nhất quán | Định nghĩa state machine trước khi code |
| Dùng `ConditionObject` với shared synchronizer | Sai giả định exclusive ownership | Chỉ dùng condition với synchronizer exclusive phù hợp |
| Tin rằng park/unpark xác nhận predicate | Tiếp tục khi điều kiện vẫn sai | Kiểm tra lại predicate trong vòng lặp |
| Dùng queue length làm điều kiện đồng bộ | Race giữa quan sát và hành động | Dùng acquire/release state transition |
| Tự viết synchronizer khi API chuẩn đã đủ | Tăng rủi ro concurrency | Ưu tiên Lock, Semaphore, Latch, Barrier, Phaser |

## 19. Ví dụ thực hành: wrapper mutex tối giản

Ví dụ đầy đủ sau ghép AQS exclusive hook với interface `Lock`. Nó minh họa cơ chế; trong ứng dụng thật, hãy dùng `ReentrantLock` nếu cần mutex reentrant, fairness và hành vi đã được kiểm thử rộng rãi.

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

public final class SimpleMutex implements Lock {

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException();
            }

            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(
                    Thread.currentThread()
                );
                return true;
            }

            return false;
        }

        protected boolean tryRelease(int releases) {
            if (releases != 1) {
                throw new IllegalArgumentException();
            }

            if (!isHeldExclusively()) {
                throw new IllegalMonitorStateException();
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                && getExclusiveOwnerThread()
                    == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        Condition newCondition() {
            return new ConditionObject();
        }

        boolean isLocked() {
            return getState() != 0;
        }
    }

    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly()
            throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long time, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(
            1,
            unit.toNanos(time)
        );
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }
}
~~~

Các đặc điểm có chủ đích của ví dụ:

- State `0` là unlocked, `1` là locked.
- `tryAcquire` chỉ CAS và trả kết quả, không tự chờ.
- `tryRelease` chỉ cho owner hiện tại nhả khóa.
- `release` của AQS thực hiện đánh thức waiter khi hook trả true.
- Wrapper dùng template method cho acquire, timeout và interruption.
- Mutex không reentrant; owner gọi `lock()` lần nữa sẽ tự chờ. Không dùng thay `ReentrantLock` trong code nghiệp vụ.
- `ConditionObject` dựa trên hợp đồng exclusive ownership; caller vẫn phải chờ predicate trong vòng `while`.

Ví dụ là một synchronizer tối giản để đọc hiểu extension point. Nó không phải thư viện production đã được kiểm thử mọi tình huống như fairness, serialization, tải cực cao hoặc tích hợp phức tạp.

## 20. Bài tập tự kiểm tra

### Bài 1 — tryAcquire

Một exclusive synchronizer trả `false` từ `tryAcquire(arg)`. Điều gì xảy ra tiếp theo khi caller dùng `acquire(arg)`?

**Đáp án:** AQS quản lý việc đưa thread vào hàng đợi, chờ và thử acquire lại. Hook không nên tự block.

### Bài 2 — tryRelease

Một reentrant lock có hold count giảm từ 2 xuống 1. `tryRelease` nên trả `true` hay `false`?

**Đáp án:** `false`, vì lock vẫn còn được giữ. Chỉ khi hold count về 0 mới release hoàn toàn và cho waiter khác cơ hội acquire.

### Bài 3 — Shared acquire

`tryAcquireShared(arg)` trả `0`. Acquire thành công hay thất bại?

**Đáp án:** Thành công, nhưng hiện không có khả năng cấp thêm shared acquisition theo trạng thái vừa kiểm tra. Chỉ số âm mới biểu thị thất bại.

### Bài 4 — Shared release

Một semaphore tăng permit bằng CAS thành công. `tryReleaseShared` thường trả gì?

**Đáp án:** `true`, để AQS có thể lan truyền đánh thức các waiter shared nếu có.

### Bài 5 — Owner

Vì sao mutex cần kiểm tra `getExclusiveOwnerThread()` khi release?

**Đáp án:** State cho biết lock đang bị giữ nhưng không tự xác định thread nào được quyền nhả. Chỉ owner hợp lệ mới được release.

### Bài 6 — LockSupport

`unpark(thread)` được gọi trước khi thread gọi `park()`. Permit có bị mất không?

**Đáp án:** Không. Một permit được ghi nhận cho thread; lần park tiếp theo có thể tiêu thụ permit và không chặn. Permit không tích lũy thành số lượng không giới hạn.

### Bài 7 — Spurious return

`park()` trở về nhưng điều kiện acquire vẫn chưa đúng. Thread nên làm gì?

**Đáp án:** Kiểm tra lại predicate/state trong vòng lặp. Không xem việc park trở về là bằng chứng đã lấy được tài nguyên.

### Bài 8 — Chọn API

Ứng dụng chỉ cần semaphore giới hạn tối đa tám request đồng thời. Có nên tự viết AQS shared synchronizer không?

**Đáp án:** Không cần. Dùng `Semaphore(8)` chuẩn; chỉ tự mở rộng AQS khi có semantics chuyên biệt mà API chuẩn không đáp ứng.

## 21. Ghi nhớ khi áp dụng trong Java hiện đại

**AQS cung cấp bộ khung queue và acquire/release; lớp con chỉ định nghĩa quy tắc chuyển state qua các hook.** Với exclusive mode, `tryAcquire` trả boolean và `tryRelease` chỉ trả true khi quyền độc quyền đã được nhả hoàn toàn. Với shared mode, `tryAcquireShared` trả số âm khi thất bại, 0 khi thành công nhưng không thể cấp thêm ngay, và số dương khi thành công đồng thời vẫn có thể cấp thêm; `tryReleaseShared` trả true khi cần lan truyền cơ hội đánh thức waiter.

Các hook phải thử state nhanh, không tự chờ hoặc park. Hãy dùng template acquire/release của AQS để quản lý queue, interruption và timeout. `LockSupport` là primitive thấp cấp phía dưới; `park` có thể thức dậy giả và `unpark` cấp tối đa một permit, nên luôn kiểm tra lại điều kiện.

AQS phù hợp khi xây dựng một synchronizer chuyên biệt có state machine và invariant rõ ràng. Với nhu cầu phổ biến, ưu tiên `ReentrantLock`, `Semaphore`, `CountDownLatch`, `ReentrantReadWriteLock`, `CyclicBarrier` hoặc `Phaser`. Hiểu đúng hợp đồng `tryAcquire`, `tryRelease` và shared variants giúp đọc thư viện đồng thời, đánh giá hành vi và tránh tự triển khai một cơ chế đồng bộ phức tạp khi chưa cần thiết.
