# lockInterruptibly và chờ khóa có thể bị ngắt

## 1. Bối cảnh và mục tiêu

Java 5 bổ sung framework khóa tường minh trong `java.util.concurrent.locks`, gồm `Lock` và `ReentrantLock`. Khác với `synchronized`, API `Lock` cung cấp nhiều cách lấy khóa, trong đó có `lockInterruptibly()`: luồng có thể bị ngắt trong lúc chờ lấy khóa.

Khả năng này quan trọng trong ứng dụng có tác vụ nền, request có deadline hoặc quy trình cần hủy. Nếu một luồng phải chờ khóa quá lâu, cơ chế interrupt cho phép tầng điều phối yêu cầu luồng dừng chờ và xử lý việc hủy theo chính sách của ứng dụng.

Sau bài học, bạn có thể:

- Phân biệt `lock()`, `lockInterruptibly()` và `tryLock(timeout, unit)`.
- Hiểu hành vi khi interrupt xảy ra trước hoặc trong lúc chờ lấy khóa.
- Xử lý `InterruptedException` mà không vô tình làm mất tín hiệu hủy.
- Chỉ gọi `unlock()` khi luồng thực sự đã lấy khóa.
- Kết hợp interrupt với `Future.cancel(true)` và vòng đời tác vụ.
- Phân biệt interrupt khi chờ lấy lock với interrupt khi chờ trên `Condition.await()`.

## 2. Lock và khả năng chờ có thể bị ngắt

`Lock` định nghĩa các cách lấy và nhả khóa tường minh:

| Phương thức | Hành vi |
| --- | --- |
| `lock()` | Chờ lấy khóa; không kết thúc việc chờ chỉ vì luồng bị interrupt. |
| `lockInterruptibly()` | Chờ lấy khóa nhưng cho phép interrupt kết thúc việc chờ bằng `InterruptedException`. |
| `tryLock()` | Thử lấy khóa ngay; trả `false` nếu chưa lấy được. |
| `tryLock(timeout, unit)` | Chờ lấy khóa tối đa thời hạn chỉ định; có thể bị interrupt và trả `false` nếu hết thời gian. |
| `unlock()` | Nhả một lần giữ khóa; chỉ chủ sở hữu khóa mới được gọi hợp lệ. |

`ReentrantLock` là implementation phổ biến của `Lock`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

Lock lock = new ReentrantLock();
~~~

Khóa reentrant cho phép luồng đang sở hữu khóa lấy lại chính khóa đó. Mỗi lần lấy thành công làm tăng hold count; cần có số lần `unlock()` tương ứng để khóa thực sự được giải phóng.

## 3. Vì sao cần lockInterruptibly?

Giả sử luồng A đang giữ khóa để cập nhật một tài nguyên. Luồng B gọi `lock()` và phải chờ. Trong lúc đó, tầng điều phối quyết định hủy tác vụ của B.

Với `lock()`, interrupt không làm thao tác chờ khóa kết thúc; B vẫn đợi cho tới khi lấy được khóa. Nếu tác vụ đã bị hủy nhưng vẫn mắc kẹt trong lúc chờ, tài nguyên worker có thể bị giữ lâu và việc dừng tác vụ bị trì hoãn.

Với `lockInterruptibly()`, B có thể nhận `InterruptedException` khi đang chờ. Luồng có thể thoát khỏi quy trình lấy khóa mà chưa sở hữu khóa, sau đó kết thúc tác vụ hoặc truyền tín hiệu hủy lên tầng gọi.

~~~text
Thread A                         Thread B
   |                                |
   | lock.lock()                    | lock.lockInterruptibly()
   | lấy khóa                       | bắt đầu chờ
   |                                |
   |                         interrupt từ caller
   |                                |
   |                         InterruptedException
   |                                |
   |                         kết thúc việc chờ
   |                                |
   | unlock()                       |
~~~

Interrupt không tự nhả khóa mà luồng A đang giữ. Nó chỉ tác động tới luồng B đang chờ lấy khóa; quyền sở hữu khóa vẫn tuân theo quy tắc của `Lock`.

## 4. Hành vi của lockInterruptibly

Chữ ký:

~~~java
void lockInterruptibly() throws InterruptedException;
~~~

Các trường hợp cần hiểu:

1. **Khóa đang rảnh:** luồng có thể lấy khóa và tiếp tục.
2. **Khóa đang do luồng khác giữ:** luồng chờ; nếu bị interrupt trong lúc chờ, lời gọi ném `InterruptedException`.
3. **Luồng đã có trạng thái interrupt khi bắt đầu lấy khóa:** thao tác lấy khóa interruptible có thể kết thúc ngay bằng `InterruptedException`; trạng thái interrupt được xóa khi exception được ném.
4. **Lấy khóa thành công:** phương thức trả về bình thường; luồng phải nhả khóa đúng số lần trong `finally`.

Với `ReentrantLock`, nếu khóa đang rảnh thì luồng có thể lấy khóa ngay cả khi có luồng khác đang chờ, bất kể fairness được bật hay không. Khi khóa đang bận, chính sách xếp hàng và fairness ảnh hưởng tới thứ tự các luồng chờ được phục vụ.

Điểm quan trọng: `InterruptedException` làm trạng thái interrupt của luồng bị xóa. Nếu ứng dụng không xử lý hủy tại đây mà muốn tầng gọi tiếp tục nhìn thấy tín hiệu, phải khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()`.

## 5. Mẫu sử dụng an toàn: chỉ unlock khi đã acquire

Ví dụ:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class AccountService {
    private final Lock lock = new ReentrantLock();
    private int balance;

    public void deposit(int amount) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            balance += amount;
        } finally {
            lock.unlock();
        }
    }

    public int getBalance() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            return balance;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Ở đây, nếu luồng bị interrupt trong lúc chờ, `lockInterruptibly()` ném exception trước khi vào khối `try`. Do đó, `finally` không gọi `unlock()` khi luồng chưa sở hữu khóa. Nếu lấy khóa thành công, mọi đường thoát khỏi phần tới hạn đều đi qua `finally` và nhả khóa.

Đây là lý do nên đặt lời gọi `lockInterruptibly()` ngay trước `try` và chỉ gọi `unlock()` trong `finally` sau khi acquire thành công. Không viết mẫu sau:

~~~java
try {
    lock.lockInterruptibly();
    updateState();
} finally {
    lock.unlock(); // Sai nếu lockInterruptibly ném InterruptedException
}
~~~

Nếu `lockInterruptibly()` ném exception, khối `finally` vẫn chạy dù khóa chưa được lấy; `unlock()` khi đó có thể ném `IllegalMonitorStateException`.

## 6. Xử lý InterruptedException

Có hai cách xử lý phổ biến, tùy trách nhiệm của phương thức.

### 6.1. Truyền interrupt lên tầng gọi

Nếu API của bạn có thể khai báo checked exception, hãy để `InterruptedException` được truyền lên:

~~~java
public void refresh() throws InterruptedException {
    lock.lockInterruptibly();
    try {
        refreshInternalState();
    } finally {
        lock.unlock();
    }
}
~~~

Caller quyết định dừng, thử lại hoặc khôi phục interrupt. Cách này giữ nguyên ý nghĩa của tín hiệu hủy và tránh che giấu việc luồng không thể tiếp tục.

### 6.2. Khôi phục cờ interrupt rồi kết thúc

Nếu chữ ký phương thức không thể khai báo `InterruptedException`, bắt exception, khôi phục trạng thái interrupt và kết thúc hoặc chuyển trạng thái hủy:

~~~java
public boolean tryRefresh() {
    try {
        lock.lockInterruptibly();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return false;
    }

    try {
        refreshInternalState();
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

Không tiếp tục chạy công việc như thể không có interrupt sau khi đã bắt và bỏ qua exception. Làm vậy sẽ xóa tín hiệu mà tầng gọi hoặc framework có thể cần để kết thúc tác vụ.

### 6.3. Không dùng cờ interrupt thay cho quyền sở hữu khóa

`Thread.currentThread().isInterrupted()` chỉ cho biết trạng thái interrupt. Nó không chứng minh luồng đang sở hữu khóa. Chỉ cấu trúc điều khiển sau một lần lấy khóa thành công mới quyết định có được gọi `unlock()` hay không.

## 7. So sánh lock, lockInterruptibly và tryLock

| Tiêu chí | `lock()` | `lockInterruptibly()` | `tryLock(timeout, unit)` |
| --- | --- | --- | --- |
| Chờ nếu khóa bận | Có, không giới hạn thời gian. | Có, cho tới khi lấy được hoặc bị interrupt. | Có, tối đa thời hạn. |
| Phản ứng với interrupt trong lúc chờ | Không hủy thao tác chờ; cờ interrupt được giữ. | Ném `InterruptedException` và xóa cờ interrupt. | Ném `InterruptedException` và xóa cờ interrupt. |
| Có thể không lấy được khóa | Chỉ khi luồng không tiếp tục hoặc quá trình bị dừng ngoài cơ chế này. | Khi bị interrupt trước khi acquire. | Khi timeout hết hạn, trả `false`. |
| Giá trị trả về | Không có. | Không có. | `boolean`. |
| Phù hợp | Đoạn tới hạn phải chờ cho tới khi có khóa. | Tác vụ có thể bị hủy khi đang chờ khóa. | Cần deadline chờ khóa và nhánh xử lý khi không lấy được. |

Ví dụ dùng timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return;
    }
    updateState();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        lock.unlock();
    }
}
~~~

`tryLock(timeout, unit)` hữu ích khi không thể chờ vô hạn. Nếu timeout, caller có thể trả lỗi bận, đưa tác vụ vào hàng đợi khác hoặc thử lại theo chính sách. Không nên tự động retry vòng lặp liên tục mà không có backoff vì điều đó có thể làm tăng tranh chấp khóa.

Lưu ý có một overload `tryLock()` không tham số. Với `ReentrantLock` công bằng, overload không tham số có thể lấy khóa ngay cả khi có luồng khác đang chờ; overload có timeout tuân theo chính sách fairness của khóa.

## 8. Kết hợp interrupt với Future.cancel(true)

Một use case thực tế là tác vụ được gửi vào `ExecutorService` rồi caller hủy nó:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedTask implements Callable<String> {
    private final Lock lock;
    private final CountDownLatch enteringAcquire;

    LockedTask(Lock lock, CountDownLatch enteringAcquire) {
        this.lock = lock;
        this.enteringAcquire = enteringAcquire;
    }

    public String call() throws Exception {
        enteringAcquire.countDown();
        lock.lockInterruptibly();
        try {
            return "Đã lấy khóa và xử lý";
        } finally {
            lock.unlock();
        }
    }
}

public class CancelWhileWaitingDemo {
    public static void main(String[] args) throws Exception {
        final Lock lock = new ReentrantLock();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch enteringAcquire = new CountDownLatch(1);

        lock.lock();
        try {
            Future<String> future = executor.submit(
                    new LockedTask(lock, enteringAcquire));

            // Chờ worker đi tới ngay trước thao tác lấy khóa.
            enteringAcquire.await();
            // Interrupt có thể đến ngay trước hoặc trong lúc chờ lấy khóa.
            future.cancel(true);
        } finally {
            lock.unlock();
            executor.shutdown();
        }
    }
}
~~~

Trong ví dụ, main thread giữ khóa. `CountDownLatch` bảo đảm caller chỉ gửi yêu cầu hủy sau khi worker đã đi tới ngay trước thao tác lấy khóa. Tùy lịch chạy, interrupt có thể đến ngay trước khi `lockInterruptibly()` bắt đầu hoặc trong lúc lời gọi đang chờ; cả hai trường hợp đều làm thao tác acquire interruptible kết thúc bằng `InterruptedException`. Worker không lấy được khóa nên không gọi `unlock()`.

`cancel(true)` là yêu cầu hủy, không phải cưỡng chế dừng thread. Nếu task đã lấy khóa và đang chạy phần tới hạn, nó phải kiểm tra/đáp ứng interrupt ở những điểm có thể hủy an toàn. Không nên để task tiếp tục ghi dở dữ liệu rồi thoát mà không khôi phục bất biến nghiệp vụ.

Trong ứng dụng thực tế, tránh giữ khóa trong luồng điều phối lâu hơn cần thiết. Ví dụ trên giữ khóa có chủ ý để minh họa worker bị hủy trong lúc chờ.

## 9. Fairness và thứ tự chờ

`ReentrantLock` hỗ trợ lựa chọn fairness:

~~~java
Lock fairLock = new ReentrantLock(true);
Lock nonFairLock = new ReentrantLock(false);
~~~

- Khóa không công bằng có thể cho luồng mới lấy khóa trước luồng đã chờ, thường tối ưu thông lượng.
- Khóa công bằng ưu tiên luồng chờ lâu hơn theo thứ tự hàng đợi, giúp giảm nguy cơ một số luồng bị bỏ đói.
- Fairness không bảo đảm thứ tự chạy tuyệt đối của ứng dụng hoặc công bằng của bộ lập lịch hệ điều hành.
- Nếu khóa đang rảnh, `lockInterruptibly()` có thể lấy ngay dù fairness được bật.

Không bật fairness chỉ vì muốn kết quả log theo thứ tự. Fairness là chính sách phục vụ luồng đang chờ lấy khóa; nó không thay thế thứ tự nghiệp vụ hay một hàng đợi FIFO ở cấp ứng dụng.

## 10. Phân biệt interrupt khi lấy Lock và khi chờ Condition

`Condition` gắn với một `Lock` và cho phép luồng chờ một điều kiện logic. Hai thao tác có thể bị interrupt nhưng có ngữ nghĩa khác nhau:

| Thao tác | Điều kiện trước khi gọi | Khi bị interrupt |
| --- | --- | --- |
| `lockInterruptibly()` | Luồng chưa sở hữu khóa và đang cần lấy khóa. | Kết thúc việc chờ lấy khóa bằng `InterruptedException`; luồng chưa acquire khóa. |
| `Condition.await()` | Luồng phải đang sở hữu lock liên kết. | Nhả lock khi bắt đầu chờ; khi interrupt, phải lấy lại lock trước khi ném `InterruptedException`. |

Ví dụ chờ điều kiện:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final Lock lock = new ReentrantLock();
final Condition changed = lock.newCondition();
boolean ready;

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
~~~

`await()` phải được gọi khi đang giữ lock tương ứng. Nó nhả khóa trong lúc chờ và reacquire trước khi trả về hoặc ném exception. Dùng vòng `while` để kiểm tra lại điều kiện sau khi thức dậy, vì Condition cho phép spurious wakeup và tín hiệu có thể dành cho một luồng khác.

Nếu interrupt xảy ra khi `await()` đang chờ, phương thức ném `InterruptedException` sau khi đã reacquire lock. Do đó, khối `finally` vẫn cần gọi `unlock()`. Điều này khác với `lockInterruptibly()` ném exception trước khi acquire, khi đó không được gọi `unlock()`.

## 11. Memory visibility và phạm vi đoạn tới hạn

Một lần unlock trên một đối tượng `Lock` xảy ra-before một lần lock thành công tiếp theo trên cùng đối tượng khóa. Điều này giúp công bố các thay đổi được thực hiện trong đoạn tới hạn cho luồng lấy khóa sau đó.

Ví dụ:

~~~java
private final Lock lock = new ReentrantLock();
private int state;

public void update() {
    lock.lock();
    try {
        state = 42;
    } finally {
        lock.unlock();
    }
}

public int read() {
    lock.lock();
    try {
        return state;
    } finally {
        lock.unlock();
    }
}
~~~

Khi mọi truy cập tới `state` đều tuân theo cùng một khóa, việc đọc có thể nhìn thấy cập nhật được công bố bởi lần unlock trước. Nếu một đường truy cập đọc hoặc ghi `state` không lấy cùng khóa, bảo đảm này không tự áp dụng cho đường đó.

Không giữ khóa lâu hơn phạm vi cần thiết. Tránh gọi dịch vụ mạng, chờ I/O hoặc thực thi callback không kiểm soát bên trong đoạn tới hạn; thời gian giữ khóa dài làm tăng độ trễ và tranh chấp cho các luồng khác.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `lock()` tự kết thúc chờ khi thread bị interrupt. | `lock()` không interruptible; dùng `lockInterruptibly()` hoặc `tryLock(timeout, unit)` khi cần hủy việc chờ. |
| Bắt `InterruptedException` rồi bỏ qua là an toàn. | Exception xóa cờ interrupt; cần truyền tiếp, khôi phục cờ hoặc kết thúc theo chính sách hủy. |
| Có thể gọi `unlock()` trong mọi khối finally. | Chỉ được unlock nếu lần lấy khóa đã thành công và luồng đang sở hữu khóa. |
| `cancel(true)` cưỡng chế dừng tác vụ. | Nó yêu cầu interrupt; task và các API đang chặn phải hợp tác. |
| `lockInterruptibly()` và `Condition.await()` có cùng trạng thái khóa khi ném exception. | Khi lockInterruptibly ném trước acquire, luồng không sở hữu lock; await reacquire lock trước khi ném. |
| Fair lock bảo đảm thread chạy theo thứ tự tuyệt đối. | Nó ưu tiên hàng đợi chờ khóa, không điều khiển toàn bộ lịch chạy của hệ thống. |
| Lock tự bảo vệ mọi truy cập vào dữ liệu. | Chỉ các đường truy cập cùng tuân theo giao thức khóa mới được bảo vệ. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Khi luồng B đang chờ khóa bằng `lockInterruptibly()` và nhận interrupt, chuyện gì xảy ra?

**Đáp án:** Lời gọi ném `InterruptedException` và kết thúc việc chờ; B chưa sở hữu khóa. Trạng thái interrupt được xóa khi exception được ném.

**Câu 2.** `lock()` có ném `InterruptedException` khi luồng đang chờ bị interrupt không?

**Đáp án:** Không. `lock()` không hỗ trợ hủy việc chờ bằng interrupt; cờ interrupt được giữ trong khi luồng tiếp tục chờ lấy khóa.

**Câu 3.** Vì sao cần gọi `unlock()` trong `finally` sau khi lấy khóa thành công?

**Đáp án:** Để nhả khóa trên mọi đường thoát, kể cả khi phần tới hạn ném exception hoặc return sớm.

**Câu 4.** Nếu `lockInterruptibly()` ném exception trước khi lấy khóa, có được gọi `unlock()` không?

**Đáp án:** Không. Luồng chưa sở hữu khóa; gọi unlock có thể ném `IllegalMonitorStateException`.

**Câu 5.** `tryLock(1, TimeUnit.SECONDS)` trả `false` nghĩa là gì?

**Đáp án:** Hết thời hạn chờ mà luồng chưa lấy được khóa. Caller cần xử lý nhánh không acquire.

**Câu 6.** `Condition.await()` bị interrupt thì luồng có sở hữu lock khi exception được ném không?

**Đáp án:** Có. Await nhả lock trong lúc chờ nhưng reacquire lock trước khi ném `InterruptedException`.

**Câu 7.** `Future.cancel(true)` có đảm bảo một task đang thực thi dừng ngay không?

**Đáp án:** Không. Nó yêu cầu interrupt; task cần đáp ứng tín hiệu tại điểm hủy an toàn và không bỏ qua interrupt.

## Ghi nhớ

`lockInterruptibly()` cho phép luồng kết thúc việc chờ lấy khóa khi nhận interrupt, phù hợp với tác vụ có thể bị hủy hoặc có deadline. `lock()` không interruptible; `tryLock(timeout, unit)` bổ sung giới hạn thời gian chờ. Nếu `lockInterruptibly()` ném `InterruptedException`, luồng chưa sở hữu khóa và không được gọi `unlock()`; nếu bắt exception mà không truyền tiếp, hãy khôi phục cờ interrupt hoặc kết thúc theo chính sách hủy. Sau khi acquire thành công, luôn unlock trong `finally`. Phân biệt điều này với `Condition.await()`: await nhả lock khi chờ nhưng reacquire trước khi trả về hoặc ném exception.

### Tài liệu tham khảo

- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng lock, lockInterruptibly, tryLock và memory synchronization effects.
- [Java SE API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): hành vi interruptible acquisition, reentrancy và fairness.
- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal và hành vi interrupt khi chờ điều kiện.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): yêu cầu hủy tác vụ và interrupt.
- [Java SE API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): trạng thái interrupt và phương thức kiểm tra/đặt lại cờ interrupt.
