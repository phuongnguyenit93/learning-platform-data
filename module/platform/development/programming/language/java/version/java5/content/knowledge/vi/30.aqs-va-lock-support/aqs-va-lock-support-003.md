# Chế độ chiếm hữu độc quyền và chia sẻ

## 1. AQS là gì và vì sao có hai chế độ?

`AbstractQueuedSynchronizer` (AQS) là framework trong `java.util.concurrent.locks` để xây dựng các synchronizer như lock, semaphore và latch. AQS quản lý trạng thái đồng bộ, hàng đợi các luồng không thể tiếp tục ngay và cơ chế chặn/đánh thức. Lớp con định nghĩa ý nghĩa của trạng thái và quy tắc một luồng có được phép đi tiếp hay không.

AQS hỗ trợ hai chế độ chiếm hữu chính:

- **Exclusive mode (độc quyền):** tại một thời điểm chỉ một luồng có quyền chiếm hữu tài nguyên được bảo vệ.
- **Shared mode (chia sẻ):** nhiều luồng có thể cùng chiếm hữu nếu trạng thái đồng bộ cho phép.

Hai chế độ phản ánh hai loại bài toán khác nhau. Một mutex hoặc write lock cần độc quyền; semaphore có nhiều permit hoặc read lock có thể cho nhiều luồng cùng vào.

AQS được giới thiệu từ Java 5 và vẫn là nền tảng của nhiều synchronizer chuẩn hiện nay. Khi sử dụng thư viện đồng thời, lập trình viên thường dùng các abstraction cấp cao như `ReentrantLock`, `Semaphore`, `CountDownLatch` hoặc `ReentrantReadWriteLock`. Chỉ nên kế thừa AQS khi thật sự cần xây dựng một synchronizer chuyên biệt.

## 2. State là trạng thái do synchronizer định nghĩa

AQS duy trì một trường trạng thái đồng bộ dạng số nguyên. Lớp con quyết định giá trị đó có nghĩa gì.

Ví dụ:

| Synchronizer | Ý nghĩa state điển hình |
| --- | --- |
| Mutex không tái nhập | 0 = chưa bị chiếm, 1 = đã bị chiếm |
| Reentrant lock | Số lần luồng sở hữu tái nhập khóa |
| Semaphore | Số permit còn có thể cấp |
| CountDownLatch | Số sự kiện còn phải đếm xuống |
| Read-write lock | Kết hợp thông tin reader và writer theo quy ước của implementation |

Trong AQS, lớp con thao tác state thông qua các phương thức được cung cấp:

- `getState()`: đọc state.
- `setState(value)`: đặt state.
- `compareAndSetState(expect, update)`: cập nhật state bằng CAS.

Các phương thức này là protected. Lớp con phải định nghĩa quy tắc chuyển trạng thái hợp lệ; không có một ý nghĩa chung cho số state trong mọi synchronizer.

Ví dụ, state bằng 1 có thể nghĩa là mutex đã bị chiếm, nhưng trong một semaphore state bằng 1 có thể nghĩa là còn một permit. Không suy luận ý nghĩa state chỉ từ AQS.

## 3. Exclusive mode: chỉ một luồng được chiếm hữu

Trong chế độ độc quyền, một lần acquire chỉ thành công nếu synchronizer cho phép một luồng trở thành owner. Khi một luồng đã chiếm hữu, các luồng khác phải chờ cho đến khi tài nguyên được release.

Các hook chính:

~~~java
protected boolean tryAcquire(int arg);
protected boolean tryRelease(int arg);
~~~

Ý nghĩa:

- `tryAcquire(arg)` do lớp con triển khai, thử giành quyền độc quyền ngay tại thời điểm gọi.
- Trả `true` nếu đã chiếm được; trả `false` nếu chưa thể chiếm.
- `tryRelease(arg)` thử nhả quyền độc quyền.
- Trả `true` khi trạng thái đã được giải phóng hoàn toàn và có thể cho waiter khác tiến triển; trả `false` nếu vẫn còn hold hoặc chưa mở khóa hoàn toàn.

AQS cung cấp các phương thức điều phối như `acquire(arg)`, `acquireInterruptibly(arg)`, `tryAcquireNanos(arg, nanos)` và `release(arg)`. Các phương thức này gọi hook của lớp con, xếp hàng khi cần và quản lý chặn/đánh thức.

## 4. Ví dụ exclusive mode: ReentrantLock

`ReentrantLock` là ví dụ thực tế của synchronizer độc quyền. Một luồng có thể giữ lock; luồng khác phải chờ. Chính luồng đang giữ lock có thể tái nhập, tức lấy lại cùng lock nhiều lần.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class Inventory {
    private final Lock lock = new ReentrantLock();
    private int available;

    public void add(int quantity) {
        lock.lock();
        try {
            available += quantity;
        } finally {
            lock.unlock();
        }
    }

    public int available() {
        lock.lock();
        try {
            return available;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Mỗi lần gọi `lock()` thành công cần một lần `unlock()` tương ứng. Nếu luồng đang giữ lock gọi lại `lock()`, hold count tăng; lock chỉ được giải phóng hoàn toàn khi số lần unlock cân bằng số lần acquire.

`ReentrantLock` dùng AQS nội bộ để triển khai cơ chế độc quyền. Người dùng không cần tự viết AQS cho trường hợp thông thường này.

## 5. Shared mode: nhiều luồng có thể cùng chiếm hữu

Trong chế độ chia sẻ, synchronizer có thể cho phép nhiều luồng acquire đồng thời. Một lần acquire không nhất thiết loại trừ các lần acquire khác.

Các hook chính:

~~~java
protected int tryAcquireShared(int arg);
protected boolean tryReleaseShared(int arg);
~~~

`tryAcquireShared(arg)` trả về một số nguyên để mô tả kết quả:

| Kết quả | Ý nghĩa |
| --- | --- |
| Số âm | Không acquire được; luồng phải chờ |
| 0 | Acquire thành công, nhưng chưa thể kết luận lần shared acquire kế tiếp cũng sẽ thành công |
| Số dương | Acquire thành công và có thể còn khả năng cho shared acquire khác tiếp tục |

`tryReleaseShared(arg)` trả `true` nếu lần release có thể cho phép các shared waiter đang chờ tiến triển. AQS dùng kết quả này để quyết định việc lan truyền tín hiệu trong hàng đợi shared.

Shared mode không có nghĩa mọi luồng luôn được phép vào. Lớp con vẫn phải kiểm tra tài nguyên, permit hoặc điều kiện trạng thái trước khi trả về thành công.

## 6. Ví dụ shared mode: Semaphore

`Semaphore` là synchronizer chia sẻ. Nếu semaphore có 3 permit, tối đa ba lần acquire có thể giữ permit đồng thời; lần acquire tiếp theo phải chờ cho đến khi có permit được release.

~~~java
import java.util.concurrent.Semaphore;

public final class ConnectionLimiter {
    private final Semaphore permits = new Semaphore(3);

    public void executeRequest() throws InterruptedException {
        permits.acquire();
        try {
            callRemoteService();
        } finally {
            permits.release();
        }
    }

    private void callRemoteService() {
        // Xử lý request.
    }
}
~~~

Semaphore không gắn permit với một owner thread theo cách của ReentrantLock. Một luồng có thể release permit mà luồng khác đã acquire, nếu giao thức ứng dụng cho phép. Vì vậy, phải quản lý số permit đúng; release thừa có thể làm số permit vượt giới hạn dự kiến.

`Semaphore` sử dụng shared mode của AQS. Đây là ví dụ dễ thấy về shared acquisition: nhiều luồng cùng được phép tiến hành cho đến khi hết permit.

## 7. CountDownLatch cũng dùng shared acquisition

`CountDownLatch` cho thấy shared mode không chỉ dành cho giới hạn số lượng permit. Trong latch, các luồng gọi `await()` cùng chờ một trạng thái mở. Khi count về 0, nhiều waiter có thể cùng được giải phóng.

~~~java
CountDownLatch done = new CountDownLatch(3);

// Ba worker gọi countDown() khi hoàn tất.
// Luồng điều phối:
done.await();
continueAfterWorkers();
~~~

CountDownLatch có trạng thái đóng/mở một chiều. Shared acquire chỉ thành công khi latch đã mở; khi mở, nhiều waiter có thể tiếp tục. `countDown()` làm thay đổi state và phát tín hiệu để các shared waiter tiến triển.

Đây là khác biệt về ý nghĩa so với Semaphore: semaphore cấp một số permit có thể acquire/release nhiều lần; latch chờ một điều kiện one-shot và không reset.

## 8. So sánh exclusive và shared mode

| Tiêu chí | Exclusive mode | Shared mode |
| --- | --- | --- |
| Số luồng cùng acquire | Thường một owner | Có thể nhiều waiter/owner |
| Hook acquire | `tryAcquire` | `tryAcquireShared` |
| Hook release | `tryRelease` | `tryReleaseShared` |
| Kết quả acquire thử | boolean | số âm, 0 hoặc dương |
| Ví dụ chuẩn | ReentrantLock, write lock | Semaphore, CountDownLatch, read lock |
| Mục tiêu | Bảo vệ vùng tới hạn độc quyền | Cho phép chia sẻ theo điều kiện hoặc số permit |

Một synchronizer có thể hỗ trợ một hoặc cả hai chế độ. `ReentrantReadWriteLock` dùng exclusive mode cho write lock và shared mode cho read lock. Điều này cho phép nhiều reader cùng đọc, trong khi writer cần quyền độc quyền.

Không phải mọi class AQS đều phải triển khai cả hai nhóm hook. Chỉ triển khai chế độ mà abstraction cần hỗ trợ.

## 9. AQS kết hợp state và hàng đợi chờ

Khi một luồng không acquire được, AQS cung cấp cơ chế đưa nó vào hàng đợi chờ và chặn cho đến khi có cơ hội thử lại. Khi release làm trạng thái thay đổi, AQS có thể đánh thức waiter phù hợp.

Có thể hình dung luồng xử lý tổng quát:

~~~text
Thread gọi acquire
       |
       v
Synchronizer thử acquire
       |
   +---+---+
   |       |
 thành công thất bại
   |       |
 tiếp tục  vào hàng đợi
           |
        park/chờ
           |
      được unpark
           |
       thử lại acquire
           |
    +------+------+
    |             |
 thành công     tiếp tục chờ
~~~

Hàng đợi của AQS được thiết kế để quản lý các luồng chờ theo thứ tự. Tuy nhiên, **không được suy ra rằng mọi synchronizer AQS đều công bằng FIFO tuyệt đối**. Lớp con quyết định chính sách acquire; một implementation non-fair có thể cho luồng mới giành quyền trước waiter đã chờ.

AQS cung cấp cơ chế xếp hàng và chặn; chính sách fairness phụ thuộc synchronizer cụ thể.

## 10. FIFO queue không đồng nghĩa với fairness tuyệt đối

AQS dùng hàng đợi đồng bộ để quản lý waiter, nhưng việc có hàng đợi không tự bảo đảm không có barging (luồng mới chen lên trước).

Ví dụ `ReentrantLock`:

~~~java
Lock nonFair = new ReentrantLock();
Lock fair = new ReentrantLock(true);
~~~

- Lock mặc định là non-fair; một luồng mới có thể giành lock trước waiter đang xếp hàng nếu lock vừa rảnh.
- Fair lock cố gắng ưu tiên waiter đã chờ lâu theo thứ tự hàng đợi.
- Fairness thường làm giảm nguy cơ starvation nhưng có thể giảm throughput.
- Fairness không bảo đảm thời gian chờ tối đa vì thread scheduling và thời gian giữ lock vẫn ảnh hưởng.

Overload `tryLock()` không timeout của ReentrantLock có thể giành lock ngay cả khi lock được cấu hình fair. Nếu cần tôn trọng hàng đợi fairness, dùng `tryLock(timeout, unit)` và xử lý interrupt.

Không dùng từ “FIFO” để hứa rằng mọi lần acquire đều diễn ra đúng thứ tự submit trong mọi tình huống.

## 11. Các phương thức acquire/release chính của AQS

AQS cung cấp các phương thức điều phối ở cả hai chế độ:

| Chế độ | Chờ không interruptible | Chờ interruptible | Chờ có timeout | Release |
| --- | --- | --- | --- | --- |
| Exclusive | `acquire(arg)` | `acquireInterruptibly(arg)` | `tryAcquireNanos(arg, nanos)` | `release(arg)` |
| Shared | `acquireShared(arg)` | `acquireSharedInterruptibly(arg)` | `tryAcquireSharedNanos(arg, nanos)` | `releaseShared(arg)` |

Các phương thức acquire này điều phối việc thử lấy quyền, xếp hàng và chờ. Lớp con tập trung vào hook định nghĩa điều kiện acquire/release.

Các phương thức không interruptible vẫn có thể ghi nhận interrupt trong lúc chờ và khôi phục trạng thái interrupt trước khi hoàn tất theo hợp đồng AQS. Nếu nghiệp vụ cần hủy ngay khi bị interrupt, dùng overload interruptible.

Các phương thức có timeout cho phép caller giới hạn thời gian chờ. Timeout không tự hủy công việc nghiệp vụ khác; nó chỉ kết thúc lần chờ acquire của caller.

## 12. Các hook lớp con cần triển khai

AQS có các phương thức protected để lớp con định nghĩa giao thức đồng bộ:

| Hook | Chế độ | Vai trò |
| --- | --- | --- |
| `tryAcquire(int)` | Exclusive | Thử chiếm hữu độc quyền |
| `tryRelease(int)` | Exclusive | Thử giải phóng quyền độc quyền |
| `tryAcquireShared(int)` | Shared | Thử chiếm hữu chia sẻ |
| `tryReleaseShared(int)` | Shared | Thử giải phóng quyền chia sẻ |
| `isHeldExclusively()` | Condition | Xác định thread hiện tại có giữ độc quyền hay không |

Các hook mặc định không cung cấp quy tắc nghiệp vụ hữu ích; subclass phải override các hook phù hợp. Nếu một lớp chỉ hỗ trợ shared mode, không cần triển khai exclusive mode.

Khi thiết kế synchronizer tùy chỉnh, phải xác định:

- State biểu diễn điều gì.
- Điều kiện thành công/thất bại của acquire.
- Điều kiện release có thật sự mở tài nguyên hay không.
- Reentrancy có được hỗ trợ không.
- Thread nào có quyền release.
- Fairness có phải yêu cầu không.
- Interrupt, timeout và cancellation được xử lý ra sao.

Đặc biệt, `tryRelease` phải trả về `true` khi quyền độc quyền đã được giải phóng hoàn toàn để AQS có thể đánh thức waiter tiếp theo. Với lock tái nhập, một lần unlock khi hold count còn lớn hơn 0 không phải là giải phóng hoàn toàn.

## 13. Ví dụ custom shared synchronizer: one-shot latch

Ví dụ sau tạo một latch đơn giản bằng AQS shared mode. State 0 nghĩa là chưa mở; state 1 nghĩa là đã mở.

~~~java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

public final class OneShotLatch {
    private final Sync sync = new Sync();

    public void await() throws InterruptedException {
        sync.acquireSharedInterruptibly(1);
    }

    public void open() {
        sync.releaseShared(1);
    }

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        @Override
        protected int tryAcquireShared(int ignored) {
            return getState() == 1 ? 1 : -1;
        }

        @Override
        protected boolean tryReleaseShared(int ignored) {
            for (;;) {
                int current = getState();

                if (current == 1) {
                    return false;
                }

                if (compareAndSetState(0, 1)) {
                    return true;
                }
            }
        }
    }
}
~~~

Giải thích:

- Khi state bằng 0, `tryAcquireShared` trả số âm nên waiter phải chờ.
- Khi state bằng 1, nó trả số dương để cho phép shared acquisition và lan truyền tới các waiter khác.
- `open()` chuyển state từ 0 sang 1 bằng CAS.
- Lần release đầu tiên trả true, báo rằng shared waiter có thể tiến triển.
- Các lần open sau không thay đổi trạng thái đã mở.

Đây là latch one-shot tối giản để minh họa shared mode. Trong ứng dụng thông thường, hãy dùng `CountDownLatch` chuẩn thay vì tự triển khai nếu không có yêu cầu đặc biệt.

## 14. ConditionObject và exclusive mode

AQS cung cấp `ConditionObject` để xây dựng điều kiện chờ gắn với synchronizer độc quyền. Nó được dùng trong các lock như ReentrantLock.

Một Condition yêu cầu thread sở hữu độc quyền synchronizer khi gọi await, signal hoặc signalAll. Khi await, trạng thái giữ lock được nhả theo hợp đồng Condition; trước khi await trả về hoặc ném InterruptedException, thread phải giành lại quyền độc quyền.

`ConditionObject` không phải cơ chế chờ shared-mode tổng quát. Read lock của ReentrantReadWriteLock không hỗ trợ tạo Condition; write lock mới hỗ trợ.

Nếu custom synchronizer muốn cung cấp Condition, cần triển khai đúng `isHeldExclusively()` và bảo đảm semantics release/reacquire tương thích. Không tự tạo Condition cho shared acquisition bằng cách giả định ConditionObject sẽ quản lý quyền chia sẻ.

## 15. Quan hệ bộ nhớ và visibility

AQS dựa trên state volatile, CAS và cơ chế đồng bộ để phối hợp trạng thái giữa các luồng. Tuy nhiên, hợp đồng memory consistency mà người dùng dựa vào phải được xác định bởi synchronizer cụ thể.

Ví dụ:

- Với Lock, thao tác unlock thành công có quan hệ happens-before với lần lock thành công tiếp theo trên cùng lock.
- Với Semaphore, hành động trước release permit được công bố tới hành động sau acquire permit tương ứng theo hợp đồng Semaphore.
- Với CountDownLatch, hành động trước countDown happens-before hành động sau await thành công khi latch mở.

Khi tự xây dựng AQS subclass, phải thiết kế state transition và memory effects đúng để việc release công bố dữ liệu cho thread acquire. Không chỉ vì lớp kế thừa AQS mà mọi trường dữ liệu tùy ý đều tự động an toàn; các trường nghiệp vụ phải được truy cập thông qua giao thức đồng bộ đúng.

## 16. AQS và LockSupport

AQS sử dụng cơ chế park/unpark của `LockSupport` để chặn và đánh thức các waiter. Hai abstraction có mức độ khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| LockSupport | Cung cấp primitive park/unpark mức thấp cho thread |
| AQS | Quản lý state, hàng đợi, acquire/release và điều phối waiter |
| ReentrantLock/Semaphore/CountDownLatch | API đồng bộ cấp cao cho ứng dụng |

`LockSupport.park()` tự nó không nhả một Lock đang được giữ. Việc nhả state/lock và xếp hàng phải được synchronizer thực hiện đúng trước khi park.

Ứng dụng thông thường không nên tự phối hợp park/unpark khi một Lock, Condition, Semaphore hoặc BlockingQueue đã đáp ứng yêu cầu. Dùng primitive mức thấp sai thứ tự có thể gây mất tín hiệu, treo thread hoặc lỗi visibility.

## 17. Khi nào nên kế thừa AQS?

AQS hữu ích khi cần xây dựng synchronizer mới có quy tắc acquire/release rõ ràng và có thể biểu diễn bằng state cùng một hoặc hai chế độ.

Có thể cân nhắc AQS khi:

- Cần một lock hoặc gate tùy chỉnh không có abstraction chuẩn tương đương.
- Cần giới hạn số quyền chiếm hữu theo permit hoặc trạng thái riêng.
- Cần một giao thức đồng bộ chuyên biệt và muốn tái sử dụng hàng đợi/blocking protocol đã có.
- Có thể đặc tả và kiểm thử kỹ các trường hợp cạnh tranh, interrupt, timeout và release.

Không nên kế thừa AQS chỉ để tránh dùng synchronized hoặc vì nghĩ custom lock chắc chắn nhanh hơn. Với hầu hết ứng dụng, ưu tiên API chuẩn:

| Nhu cầu | API nên ưu tiên |
| --- | --- |
| Mutual exclusion | synchronized hoặc ReentrantLock |
| Giới hạn số tác vụ đồng thời | Semaphore |
| Chờ một nhóm task hoàn tất một lần | CountDownLatch |
| Read/write access | ReentrantReadWriteLock |
| Chờ điều kiện trong vùng lock | Condition |
| Producer-consumer | BlockingQueue |

Tự viết synchronizer làm tăng trách nhiệm về correctness, visibility, cancellation và starvation. Chỉ chọn khi abstraction chuẩn không diễn tả được yêu cầu.

## 18. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ state của AQS có ý nghĩa cố định | Dùng sai quy tắc acquire/release | Định nghĩa state theo synchronizer |
| Dùng exclusive hook cho bài toán cần nhiều reader | Chỉ một luồng có thể vào | Triển khai shared mode khi semantics cho phép |
| Dùng shared mode mà không kiểm tra permit/trạng thái | Có thể cấp quyền vượt giới hạn | Cập nhật state bằng CAS hoặc cơ chế nguyên tử đúng |
| Trả 0 hoặc số dương sai trong tryAcquireShared | AQS lan truyền hoặc chặn waiter không đúng | Tuân thủ ý nghĩa âm/0/dương của hook |
| tryRelease trả true khi lock vẫn còn hold | Waiter có thể được đánh thức quá sớm | Chỉ true khi quyền độc quyền được giải phóng hoàn toàn |
| Nghĩ AQS tự bảo đảm fairness | Luồng mới có thể barging tùy subclass | Xây dựng chính sách fairness trong quy tắc acquire |
| Nghĩ FIFO queue đồng nghĩa FIFO execution | Thread scheduling và tryAcquire vẫn ảnh hưởng thứ tự | Phân biệt hàng đợi với fairness contract |
| Tạo Condition cho shared mode | ConditionObject yêu cầu exclusive ownership | Chỉ dùng Condition với synchronizer độc quyền đúng hợp đồng |
| Dùng LockSupport.park mà không quản lý state/queue | Có thể mất tín hiệu hoặc treo thread | Dùng AQS/API chuẩn hoặc thiết kế protocol đầy đủ |
| Kế thừa AQS khi ReentrantLock/Semaphore đã đủ | Tăng độ phức tạp và rủi ro | Ưu tiên abstraction chuẩn |
| Không kiểm thử interrupt và timeout | Waiter có thể không phản hồi hủy hoặc chờ quá lâu | Triển khai và kiểm thử đầy đủ các đường acquire |

## 19. Bài tập thực hành

**Bài tập 1 — Phân loại chế độ.** Phân loại ReentrantLock, Semaphore, CountDownLatch và ReentrantReadWriteLock theo exclusive/shared mode. Giải thích state hoặc điều kiện acquire mà mỗi abstraction cần.

**Bài tập 2 — Diễn giải hook.** Với một mutex có state 0/1, viết mô tả cho `tryAcquire` và `tryRelease`. Xác định điều kiện trả true/false và vì sao release phải xác nhận đã mở hoàn toàn.

**Bài tập 3 — Shared result.** Giải thích ba giá trị âm, 0 và dương của `tryAcquireShared`. Dùng semaphore ba permit để mô tả khi nào acquire thất bại và khi nào nhiều waiter có thể tiếp tục.

**Bài tập 4 — OneShotLatch.** Đọc ví dụ AQS shared latch, mô tả state trước/sau open và giải thích vì sao lần release đầu tiên trả true còn lần sau không cần phát tín hiệu lại.

**Bài tập 5 — Fairness.** So sánh ReentrantLock mặc định và fair lock. Giải thích vì sao hàng đợi AQS không tự tạo cam kết FIFO tuyệt đối cho mọi lần acquire.

**Bài tập 6 — Condition.** Giải thích vì sao ConditionObject gắn với exclusive mode và vì sao read lock của ReentrantReadWriteLock không hỗ trợ Condition.

**Bài tập 7 — Chọn abstraction.** Với các yêu cầu mutex, giới hạn permit, chờ nhóm task hoàn tất, read/write access và gate một lần tùy chỉnh, chọn API chuẩn hay AQS subclass. Nêu chi phí bảo trì và các trường hợp cần kiểm thử.

## 20. Ghi nhớ

- AQS là framework xây dựng synchronizer, quản lý state và hàng đợi waiter; lớp con định nghĩa ý nghĩa state và điều kiện acquire/release.
- **Exclusive mode** cho một luồng chiếm hữu; **shared mode** cho phép nhiều luồng cùng acquire khi trạng thái cho phép.
- Exclusive hooks là `tryAcquire`/`tryRelease`; shared hooks là `tryAcquireShared`/`tryReleaseShared`.
- `tryAcquireShared` trả số âm khi thất bại, 0 khi thành công nhưng không bảo đảm lần shared acquire tiếp theo cũng thành công, số dương khi vẫn có thể cho shared acquire khác tiến triển.
- ReentrantLock dùng exclusive mode; Semaphore và CountDownLatch dùng shared mode; ReentrantReadWriteLock dùng cả hai cho write/read lock.
- AQS cung cấp hàng đợi và cơ chế chặn/đánh thức, nhưng fairness phụ thuộc synchronizer cụ thể; FIFO queue không tự bảo đảm FIFO execution.
- ConditionObject gắn với exclusive ownership; không dùng nó như cơ chế chờ shared-mode tổng quát.
- LockSupport là primitive mức thấp; park không tự nhả lock. AQS/API chuẩn quản lý protocol cao hơn.
- Custom AQS phải định nghĩa state, ownership, reentrancy, release, interrupt, timeout, fairness và memory effects đúng.
- Ưu tiên synchronizer chuẩn; chỉ kế thừa AQS khi cần một giao thức đồng bộ chuyên biệt và có thể kiểm chứng đầy đủ.

