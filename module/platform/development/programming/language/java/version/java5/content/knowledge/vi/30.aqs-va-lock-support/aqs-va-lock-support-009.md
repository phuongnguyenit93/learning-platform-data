# Đánh thức giả, tín hiệu ngắt và kiểm tra điều kiện

## 1. Bối cảnh và mục tiêu

Trong lập trình đồng thời, một luồng thường phải chờ cho đến khi trạng thái dùng chung thỏa mãn một điều kiện: hàng đợi có phần tử, tài nguyên sẵn sàng, tác vụ hoàn tất hoặc bộ đệm còn chỗ. Java cung cấp nhiều cơ chế chờ và đánh thức, gồm `Object.wait/notify`, `Condition.await/signal` và primitive mức thấp `LockSupport.park/unpark`.

Các cơ chế này không bảo đảm rằng mỗi lần một luồng thức dậy thì điều kiện nghiệp vụ đã đúng. Một luồng có thể thức dậy do tín hiệu, timeout, interrupt hoặc một lần trả về giả (spurious wakeup). Vì vậy, **điều kiện cần được kiểm tra lại sau mỗi lần thức dậy; vòng lặp `while` mới là cấu trúc đúng để chờ predicate**.

`AbstractQueuedSynchronizer` (AQS) là nền tảng xây dựng nhiều synchronizer của Java như `ReentrantLock`, `Semaphore` và `CountDownLatch`. AQS phối hợp trạng thái đồng bộ, hàng đợi waiter và cơ chế park/unpark. Người dùng API thông thường nên làm việc qua `Lock`, `Condition` và các synchronizer cấp cao; không dựa vào chi tiết nội bộ của AQS như một hợp đồng ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt tín hiệu đánh thức với điều kiện nghiệp vụ cần chờ.
- Viết vòng chờ đúng bằng `while` cho `Condition.await()` và `Object.wait()`.
- Hiểu interrupt, timeout và spurious wakeup.
- Biết `LockSupport.park()` có thể trả về giả và không tự xóa interrupt status.
- Phân biệt ngữ nghĩa của `Condition.await()` với `LockSupport.park()`.
- Hiểu vai trò của AQS mà không phụ thuộc chi tiết triển khai nội bộ.

## 2. Predicate là nguồn sự thật

Giả sử consumer cần chờ cho đến khi hàng đợi không còn rỗng. Điều kiện cần kiểm tra là `queueNotEmpty`, không phải “đã nhận được một lần signal”.

Signal chỉ thông báo rằng trạng thái có thể đã thay đổi. Sau khi thức dậy, luồng phải lấy lại quyền đồng bộ và kiểm tra predicate:

~~~text
Consumer                         Producer
   |                                |
   | lấy lock                       |
   | kiểm tra queue rỗng            |
   | await()                        |
   | nhả lock và chờ                |
   |                                | lấy lock
   |                                | thêm phần tử
   |                                | signal()
   | chờ lấy lại lock               | nhả lock
   | lấy lại lock                   |
   | kiểm tra queue                 |
   | predicate đúng -> tiếp tục     |
~~~

Ngay cả khi một luồng được signal, một luồng khác có thể giành lock trước và lấy phần tử vừa được thêm. Khi consumer đầu tiên lấy lại lock, queue có thể rỗng trở lại. Nếu code dùng `if` thay cho `while`, consumer có thể tiếp tục như thể có dữ liệu dù predicate đã sai.

Nguyên tắc:

1. Predicate được đọc và cập nhật dưới cùng một cơ chế đồng bộ.
2. Luồng chờ kiểm tra predicate trước khi chờ.
3. Nếu predicate chưa đúng, luồng chờ.
4. Sau khi thức dậy và lấy lại lock, luồng kiểm tra predicate lại.
5. Chỉ rời vòng lặp khi predicate thật sự đúng hoặc có một điều kiện kết thúc khác như timeout/interrupt.

## 3. Spurious wakeup là gì?

Spurious wakeup là trường hợp thao tác chờ trả về dù không có tín hiệu tương ứng mà ứng dụng mong đợi. Hợp đồng của các API chờ cho phép hiện tượng này; code phải luôn an toàn nếu nó xảy ra.

Các cơ chế có thể trả về vì nhiều nguyên nhân:

- Condition được signal hoặc signalAll.
- Object monitor được notify hoặc notifyAll.
- Hết timeout.
- Luồng bị interrupt.
- Primitive park trả về giả theo hợp đồng API.

Không nên suy luận rằng “phương thức chờ đã trả về” đồng nghĩa với “điều kiện đã đúng”. Điều kiện chỉ đúng khi predicate được kiểm tra và xác nhận dưới giao thức đồng bộ của ứng dụng.

## 4. Condition.await phải nằm trong vòng while

`Condition` được tạo từ một `Lock`. Luồng phải giữ lock tương ứng khi gọi `await()`. Khi bắt đầu chờ, await nhả lock; khi được đánh thức, nó phải lấy lại lock trước khi trả về bình thường hoặc ném `InterruptedException`.

Ví dụ sai:

~~~java
lock.lock();
try {
    if (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
~~~

Nếu await trả về do spurious wakeup hoặc do một waiter khác đã tiêu thụ tài nguyên, `useResource()` có thể chạy khi `ready` vẫn false.

Ví dụ đúng:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class ReadinessGate {
    private final Lock lock = new ReentrantLock();
    private final Condition changed = lock.newCondition();
    private boolean ready;

    public void awaitReady() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!ready) {
                changed.await();
            }
            useReadyResource();
        } finally {
            lock.unlock();
        }
    }

    public void markReady() {
        lock.lock();
        try {
            ready = true;
            changed.signalAll();
        } finally {
            lock.unlock();
        }
    }

    private void useReadyResource() {
        // Chỉ chạy khi ready đã được xác nhận dưới lock.
    }
}
~~~

Producer cập nhật `ready` khi giữ cùng lock rồi signal. Consumer kiểm tra `ready` trong vòng while khi giữ lock. Nếu signal đến trước khi consumer gọi await, consumer sẽ thấy `ready == true` và không chờ; signal không cần được lưu như một event riêng vì predicate mới là trạng thái quyết định.

### Vì sao phải cập nhật predicate dưới lock?

Nếu writer cập nhật `ready` ngoài lock nhưng reader kiểm tra trong lock, giao thức đồng bộ không còn nhất quán. Việc cập nhật predicate và signal nên nằm trong vùng bảo vệ bởi cùng lock để reader không bỏ lỡ chuyển trạng thái giữa bước kiểm tra và bước bắt đầu chờ.

Thông thường gọi `signal()` hoặc `signalAll()` khi đang giữ lock liên kết. Waiter chỉ có thể tiếp tục sau khi signaller nhả lock và waiter lấy lại được lock.

## 5. Dùng signal hay signalAll?

`signal()` đánh thức một waiter đang chờ trên Condition. `signalAll()` đánh thức tất cả waiter; từng luồng phải tranh lấy lại lock rồi kiểm tra predicate.

| Phương thức | Hành vi | Khi cân nhắc |
| --- | --- | --- |
| `signal()` | Chọn một waiter để đánh thức. | Một thay đổi có thể giúp một waiter tiến triển và các waiter tương đương. |
| `signalAll()` | Đánh thức mọi waiter hiện tại. | Nhiều predicate có thể được thỏa mãn hoặc cần mọi waiter đánh giá lại trạng thái. |

`signalAll()` có thể tạo một đợt tranh chấp lock (thundering herd): nhiều luồng thức dậy nhưng chỉ một luồng lấy lock tại một thời điểm. Tuy nhiên, `signal()` không phải lúc nào cũng đúng hơn. Nếu các waiter chờ những điều kiện khác nhau trên cùng Condition, signal nhầm waiter có thể khiến waiter phù hợp vẫn ngủ trong khi không còn tín hiệu mới. Có thể dùng nhiều Condition cho các predicate riêng, hoặc signalAll khi cần mọi waiter đánh giá lại.

Signal không phải permit tích lũy. Nếu không có waiter nào, lời gọi signal không tạo một token để waiter đến sau nhận được. Vì vậy, luôn cập nhật predicate trước; waiter đến sau sẽ kiểm tra trạng thái và không cần dựa vào signal cũ.

## 6. Timeout: vẫn phải kiểm tra predicate

Một lần chờ có timeout cũng có thể trả về vì signal, timeout hoặc spurious wakeup. Không coi kết quả trả về của await là bằng chứng duy nhất cho predicate.

Ví dụ chờ tối đa một khoảng thời gian bằng `awaitNanos`:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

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
~~~

`awaitNanos` trả về ước lượng thời gian còn lại. Vòng lặp dùng giá trị còn lại đó thay vì khởi động lại toàn bộ timeout sau mỗi lần thức dậy. Nếu dùng lại timeout đầy đủ sau từng spurious wakeup, tổng thời gian chờ có thể vượt deadline ban đầu.

Với nhiều lần tính deadline, có thể dùng `System.nanoTime()` vì đây là đồng hồ đơn điệu phù hợp đo khoảng thời gian. Không dùng `System.currentTimeMillis()` để đo timeout tương đối nếu đồng hồ hệ thống có thể được điều chỉnh.

## 7. Interrupt khi chờ Condition

`Condition.await()` là thao tác interruptible:

- Nếu luồng bị interrupt trong lúc chờ, await ném `InterruptedException`.
- Khi exception được ném, trạng thái interrupt của luồng bị xóa.
- Trước khi ném exception, await lấy lại lock liên kết.
- Do đó, khối finally bên ngoài vẫn phải nhả lock như bình thường.

Ví dụ truyền interrupt lên caller:

~~~java
public void awaitReady() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}
~~~

Nếu không thể khai báo `InterruptedException`, bắt exception, khôi phục cờ interrupt rồi kết thúc:

~~~java
public boolean tryAwaitReady() {
    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return false;
    }

    try {
        while (!ready) {
            try {
                condition.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return false;
            }
        }
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

Trong nhánh await bị interrupt, luồng đã reacquire lock trước khi exception được ném, nên finally phải gọi unlock. Điều này khác với `lockInterruptibly()` ném exception trước khi lấy được lock: khi đó không được unlock.

`awaitUninterruptibly()` tiếp tục chờ bất kể interrupt. Khi phương thức trả về, trạng thái interrupt được đặt lại nếu luồng đã bị interrupt trong thời gian chờ. Chỉ dùng khi nghiệp vụ thật sự yêu cầu không hủy việc chờ; không chọn nó chỉ để tránh xử lý checked exception.

## 8. Object.wait cũng cần vòng while

Monitor intrinsic có cùng nguyên tắc kiểm tra predicate:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
    useReadyResource();
}
~~~

`wait()` phải được gọi khi luồng đang sở hữu monitor. Nó nhả monitor trong lúc chờ và lấy lại monitor trước khi trả về hoặc ném `InterruptedException`. Sau khi lấy lại monitor, predicate phải được kiểm tra lại.

So sánh:

| Cơ chế | Khóa được nhả khi chờ? | Khóa được lấy lại trước khi tiếp tục? | Có thể spurious wakeup? |
| --- | --- | --- | --- |
| `Object.wait()` | Monitor tương ứng được nhả. | Có. | Có. |
| `Condition.await()` | Lock liên kết được nhả. | Có. | Có. |
| `LockSupport.park()` | Không tự nhả monitor hoặc Lock nào. | Không có cơ chế reacquire tự động. | Có. |

`Thread.sleep()` không nhả monitor hay Lock đang được giữ. Đừng dùng sleep để thay thế wait/await hoặc để đồng bộ thứ tự giữa các thread.

## 9. LockSupport.park và unpark

`LockSupport` cung cấp primitive mức thấp để tạm dừng một thread và cho phép thread khác đánh thức nó:

- `park()` tạm dừng thread hiện tại cho đến khi có unpark, interrupt hoặc một lần trả về giả.
- `unpark(thread)` làm cho một permit park của thread đích trở nên khả dụng.
- Permit chỉ có trạng thái nhị phân: tối đa một permit được giữ; nhiều lần unpark trước park không tích lũy thành nhiều permit.
- Nếu unpark xảy ra trước park, lần park tiếp theo có thể tiêu thụ permit và trả về ngay.
- park không ném `InterruptedException` và không xóa interrupt status; nếu thread đã bị interrupt, park có thể trả về ngay.

Ví dụ:

~~~java
import java.util.concurrent.locks.LockSupport;

public final class OneShotSignal {
    private final Thread waiter;
    private volatile boolean open;

    public OneShotSignal(Thread waiter) {
        this.waiter = waiter;
    }

    public boolean await() {
        while (!open) {
            if (Thread.currentThread().isInterrupted()) {
                return false;
            }
            LockSupport.park(this);
        }
        return true;
    }

    public void signal() {
        open = true;
        LockSupport.unpark(waiter);
    }
}
~~~

`open` là predicate và được khai báo volatile để công bố trạng thái. `unpark` là tín hiệu đánh thức; vòng while vẫn kiểm tra `open` sau mỗi lần park. Nếu interrupt xảy ra, phương thức trả false và giữ nguyên interrupt status cho caller.

Đây chỉ là minh họa một waiter đã được xác định trước. Nếu có nhiều waiter, cần quản lý danh sách thread, vòng đời waiter, race giữa đăng ký/hủy đăng ký và chính sách đánh thức. Không tự xây dựng bộ đồng bộ phức tạp bằng park/unpark nếu `Condition` hoặc một synchronizer chuẩn đã đáp ứng yêu cầu.

### park không giống Condition.await

`Condition.await()` nhả lock liên kết và lấy lại lock trước khi trả về/throw. `LockSupport.park()` chỉ park thread; nó không nhả bất kỳ lock nào mà thread đang giữ.

Nếu thread gọi park trong khi vẫn giữ một monitor hoặc Lock cần thiết cho thread khác để thay đổi predicate, hệ thống có thể deadlock. Khi cần chờ predicate dưới một khóa, ưu tiên Condition hoặc Object.wait.

## 10. Interrupt status: kiểm tra và xóa

Java có hai cách thường gặp để kiểm tra trạng thái interrupt:

| API | Kết quả | Có xóa cờ interrupt? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Trả trạng thái interrupt của thread hiện tại. | Không. |
| `Thread.interrupted()` | Trả trạng thái interrupt của thread hiện tại. | Có; đọc và xóa cờ. |

`InterruptedException` từ các thao tác chờ interruptible thường được ném sau khi trạng thái interrupt đã bị xóa. Nếu catch exception và không truyền tiếp, khôi phục trạng thái bằng:

~~~java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không viết vòng lặp bỏ qua interrupt:

~~~java
while (!ready) {
    try {
        condition.await();
    } catch (InterruptedException ignored) {
        // Sai: tiếp tục chờ và làm mất yêu cầu hủy.
    }
}
~~~

Nếu luồng phải tiếp tục chờ bất kể interrupt, dùng `awaitUninterruptibly()` có chủ đích hoặc ghi nhận yêu cầu hủy để xử lý sau; đừng nuốt exception một cách vô tình.

## 11. AQS liên hệ với LockSupport như thế nào?

`AbstractQueuedSynchronizer` là framework nền để xây dựng các synchronizer có trạng thái chia sẻ và hàng đợi luồng chờ. Nhiều API chuẩn dựa trên AQS, ví dụ:

- `ReentrantLock`: trạng thái sở hữu và số lần giữ khóa.
- `Semaphore`: trạng thái permit.
- `CountDownLatch`: trạng thái đếm và chờ về 0.
- `ReentrantReadWriteLock`: phối hợp quyền đọc và ghi.

Ở mức khái niệm, synchronizer thử thay đổi trạng thái; nếu chưa thể cấp quyền, thread được đưa vào hàng đợi và có thể park. Khi trạng thái thay đổi, một hoặc nhiều waiter được unpark để thử lại. Thread được đánh thức vẫn phải kiểm tra điều kiện acquire; unpark không có nghĩa là nó đã sở hữu khóa hoặc có permit.

Chi tiết hàng đợi, node, cờ trạng thái và cách AQS phối hợp park/unpark là chi tiết triển khai. Không dựa vào chúng để viết logic ứng dụng. Dùng API công khai của Lock, Semaphore, CountDownLatch, Condition hoặc các synchronizer cấp cao khác.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| await/wait trả về nghĩa là predicate đã đúng. | Có thể do signal, timeout, interrupt hoặc spurious wakeup; phải kiểm tra lại trong while. |
| Dùng if là đủ vì chỉ có một signal. | Thread khác có thể lấy lock và thay đổi trạng thái trước waiter; dùng while. |
| signal lưu lại một event cho waiter đến sau. | Signal không phải permit tích lũy; predicate phải lưu trạng thái cần quan sát. |
| park chỉ trả về khi có unpark. | park cũng có thể trả về do interrupt hoặc spurious return. |
| park tự xóa interrupt status. | park không ném InterruptedException và không xóa cờ interrupt. |
| park nhả Lock giống Condition.await. | park không tự nhả bất kỳ lock/monitor nào. |
| unpark tích lũy số lần gọi. | Permit park tối đa là một; nhiều unpark không tạo hàng đợi permit. |
| signal nghĩa là waiter chạy ngay. | Waiter phải lấy lại lock; scheduler quyết định thời điểm chạy. |
| AQS nội bộ là hợp đồng ổn định cho ứng dụng. | Dựa vào API công khai; chi tiết queue và state có thể thay đổi giữa JDK. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Vì sao `Condition.await()` phải nằm trong vòng `while`?

**Đáp án:** Vì await có thể trả về do spurious wakeup hoặc signal khi predicate chưa còn đúng; vòng while buộc kiểm tra lại trạng thái dưới lock.

**Câu 2.** `signal()` có lưu tín hiệu nếu hiện tại không có waiter không?

**Đáp án:** Không. Signal không tích lũy như permit; waiter đến sau phải kiểm tra predicate đã được cập nhật hay chưa.

**Câu 3.** Khi `Condition.await()` ném `InterruptedException`, luồng có đang giữ lock liên kết không?

**Đáp án:** Có. Await lấy lại lock trước khi ném exception; finally cần nhả lock.

**Câu 4.** `LockSupport.park()` có xóa interrupt status không?

**Đáp án:** Không. Park có thể trả về ngay khi thread bị interrupt nhưng giữ nguyên cờ.

**Câu 5.** Vì sao không dùng `if` quanh `Object.wait()`?

**Đáp án:** Wait có thể thức dậy giả hoặc predicate bị luồng khác thay đổi trước khi waiter lấy lại monitor; dùng while.

**Câu 6.** `unpark(thread)` gọi trước `park()` có bị mất hoàn toàn không?

**Đáp án:** Không nhất thiết. Một permit được giữ lại để lần park tiếp theo có thể trả về ngay; permit không tích lũy quá một.

**Câu 7.** AQS đánh thức một thread có nghĩa là thread đó đã lấy được lock chưa?

**Đáp án:** Chưa. Thread chỉ được đánh thức để thử lại thao tác acquire; nó phải giành được trạng thái đồng bộ trước khi tiếp tục.

## Ghi nhớ

Signal và wakeup chỉ là gợi ý để kiểm tra lại trạng thái; predicate mới là nguồn sự thật. Đặt `Condition.await()` và `Object.wait()` trong vòng `while`, cập nhật predicate dưới cùng lock rồi signal. Await nhả lock khi chờ và reacquire trước khi trả về hoặc ném exception. `LockSupport.park()` có thể trả về giả hoặc do interrupt, không nhả lock và không xóa interrupt status; `unpark` cung cấp tối đa một permit. AQS dùng các primitive này để xây dựng synchronizer, nhưng ứng dụng nên dựa vào API cấp cao thay vì chi tiết triển khai nội bộ.

### Tài liệu tham khảo

- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, spurious wakeup, interrupt, timeout và signal.
- [Java SE API — `LockSupport`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark, permit và interrupt behavior.
- [Java SE API — `AbstractQueuedSynchronizer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework xây dựng synchronizer và ConditionObject.
- [Java SE API — `Object.wait`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html#wait()): monitor wait, notify và interrupt.
- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status và các phương thức kiểm tra interrupt.
