# Trạng thái đồng bộ và cơ chế xếp hàng chờ

`AbstractQueuedSynchronizer` (AQS) và `LockSupport` là hai nền tảng mức thấp trong `java.util.concurrent`. AQS cung cấp khung quản lý trạng thái đồng bộ, hàng đợi các thread chờ và quy tắc acquire/release. `LockSupport` cung cấp thao tác park/unpark để tạm dừng và đánh thức thread mà không cần tự xây dựng vòng lặp chờ bận.

Nhiều công cụ đồng thời quen thuộc như `ReentrantLock`, `Semaphore`, `CountDownLatch` và `ReentrantReadWriteLock` được xây dựng dựa trên AQS hoặc các cơ chế liên quan. Khi dùng các lớp này, ứng dụng thường không cần tự thao tác AQS hay LockSupport. Hiểu mô hình bên dưới giúp đọc stack trace, phân tích contention, hiểu fairness và thiết kế custom synchronizer khi thực sự cần.

## 1. Vì sao cần một khung đồng bộ và hàng đợi chờ?

Một lock độc quyền phải giải quyết hai việc khác nhau:

1. Quyết định thread nào được phép vào vùng critical section.
2. Quản lý thread chưa được phép vào: chờ ở đâu, được đánh thức khi nào và thử lấy quyền lại ra sao.

Nếu mỗi cấu trúc đồng bộ tự viết cả hai phần, logic xử lý trạng thái, cạnh tranh và chờ đợi dễ bị lặp lại. AQS tách phần khung chung khỏi chính sách đồng bộ cụ thể:

- AQS quản lý một trạng thái số nguyên, hàng đợi đồng bộ và luồng acquire/release.
- Lớp con định nghĩa ý nghĩa của state và điều kiện lấy/nhả quyền qua các hook như `tryAcquire`, `tryRelease`, `tryAcquireShared` và `tryReleaseShared`.
- Khi không thể lấy quyền ngay, AQS đưa thread vào hàng đợi và phối hợp chờ/đánh thức.
- `LockSupport` cung cấp cơ chế park/unpark được dùng trong quá trình chờ đó.

```text
                 API đồng bộ mức cao
       ReentrantLock / Semaphore / CountDownLatch
                            |
                            v
              AbstractQueuedSynchronizer
              +--------------------------+
              | state                    |
              | acquire / release        |
              | synchronization queue    |
              | condition support        |
              +--------------------------+
                            |
                            v
                       LockSupport
                    park / unpark
                            |
                            v
                         Threads
```

Sơ đồ mô tả quan hệ khái niệm. Không phải mọi synchronizer trong JDK đều bắt buộc dùng AQS, và chi tiết nội bộ của AQS có thể thay đổi giữa các phiên bản JDK.

## 2. AQS quản lý state như thế nào?

`AbstractQueuedSynchronizer` là một lớp trừu tượng công khai trong `java.util.concurrent.locks`. Nó cung cấp một biến trạng thái đồng bộ kiểu `int` cùng các thao tác đọc, ghi và compare-and-set:

- `getState()` đọc state hiện tại.
- `setState(value)` ghi state.
- `compareAndSetState(expect, update)` cập nhật state nếu giá trị hiện tại bằng giá trị kỳ vọng.

State là dữ liệu do lớp con định nghĩa ý nghĩa. AQS không tự hiểu `1` nghĩa là lock đang bị giữ hay `5` nghĩa là còn năm permit. Mỗi synchronizer thiết kế cách diễn giải state phù hợp với hợp đồng của nó.

Ví dụ về cách mã hóa state:

| Synchronizer | Ý nghĩa state có thể dùng |
| --- | --- |
| Mutex độc quyền | `0` = rảnh, `1` = đang giữ |
| Semaphore | Số permit còn lại |
| CountDownLatch | Số tín hiệu còn phải nhận |
| Read-write synchronizer | Các bit hoặc vùng bit biểu diễn reader/writer |

Đây là cách diễn giải khái niệm; cách mã hóa cụ thể thuộc implementation của từng lớp.

### 2.1. Hook do lớp con định nghĩa

Với chế độ độc quyền, lớp con thường triển khai:

- `tryAcquire(int arg)`: thử lấy quyền; trả `true` nếu thành công.
- `tryRelease(int arg)`: thử nhả quyền; trả `true` khi synchronizer đã được giải phóng hoàn toàn để waiter có thể tiến lên.
- `isHeldExclusively()`: cho biết thread hiện tại có độc quyền sở hữu synchronizer hay không, đặc biệt hữu ích với Condition.

Với chế độ chia sẻ:

- `tryAcquireShared(int arg)`: trả số âm nếu thất bại; trả 0 nếu thành công nhưng không có nghĩa lần acquire chia sẻ tiếp theo chắc chắn thành công; trả số dương nếu thành công và còn khả năng cho phép waiter chia sẻ tiếp tục.
- `tryReleaseShared(int arg)`: trả `true` nếu lần nhả có thể cho phép các acquire chia sẻ đang chờ được tiếp tục.

Các hook này chỉ thử chuyển trạng thái. AQS cung cấp vòng lặp điều phối, xử lý hàng đợi và chờ thread khi hook chưa thể cấp quyền.

## 3. Chế độ exclusive và shared

AQS hỗ trợ hai kiểu acquire chính:

**Exclusive mode**: một thread có quyền tại một thời điểm. Đây là mô hình thường dùng cho mutex và write lock.

**Shared mode**: nhiều thread có thể cùng nhận quyền nếu state cho phép. Đây là mô hình phù hợp với semaphore có nhiều permit hoặc read lock.

| Đặc điểm | Exclusive | Shared |
| --- | --- | --- |
| Số thread có thể được cấp quyền | Một thread tại một thời điểm | Có thể nhiều thread |
| Hook chính | `tryAcquire` / `tryRelease` | `tryAcquireShared` / `tryReleaseShared` |
| Ví dụ API mức cao | `ReentrantLock` | `Semaphore`, read lock |
| Khi nhả quyền | Có thể đánh thức waiter kế tiếp | Có thể lan truyền việc cấp quyền cho nhiều waiter |

Không phải mọi lớp dùng AQS đều dùng cả hai chế độ. Lớp con chọn chế độ phù hợp với semantics mà API công khai cam kết.

## 4. Hàng đợi đồng bộ: thread chờ theo cách có kiểm soát

Khi một thread gọi acquire mà không lấy được quyền ngay, AQS đưa nó vào synchronization queue. Hàng đợi này thường được mô tả là hàng đợi FIFO dựa trên cấu trúc kiểu CLH với node đại diện cho waiter.

Một luồng xử lý khái quát:

1. Thread gọi acquire.
2. AQS gọi hook `tryAcquire` hoặc `tryAcquireShared`.
3. Nếu hook thất bại, thread được đưa vào hàng đợi đồng bộ.
4. Thread kiểm tra điều kiện có thể thử lại; nếu chưa thể, nó park.
5. Khi thread giữ quyền release, AQS đánh thức waiter thích hợp.
6. Waiter được đánh thức quay lại vòng acquire và thử hook lần nữa.

```text
Thread A                  Synchronizer                Thread B
--------                  ------------                --------
acquire()
  tryAcquire -> true
      |                       state = held
      |
release()
  tryRelease -> true
      |
      +--------------------> unpark waiter
                                                       acquire()
                                                         tryAcquire
                                                         -> success
```

Trường hợp tranh chấp:

```text
Thread A giữ quyền
       |
       v
Thread B gọi acquire -> thất bại -> enqueue -> park
Thread C gọi acquire -> thất bại -> enqueue -> park
       |
Thread A release
       |
       v
Waiter được đánh thức -> thử acquire lại
       |
       v
Một thread lấy được quyền; thread còn lại tiếp tục chờ
```

Hàng đợi đồng bộ không có nghĩa mọi thread luôn được cấp quyền đúng thứ tự tuyệt đối. Một số synchronizer cho phép barging: thread mới thử lấy quyền trực tiếp và có thể thành công trước waiter đã xếp hàng. Fairness phụ thuộc chính sách của lớp đồng bộ cụ thể.

## 5. Vì sao waiter phải thử acquire lại sau khi được đánh thức?

Unpark chỉ cho thread cơ hội chạy tiếp. Nó không tự cấp quyền đồng bộ và cũng không chứng minh state đã ở trạng thái mà thread mong muốn.

Khi được đánh thức, thread phải quay lại kiểm tra điều kiện acquire:

- Waiter có thể đã mất cơ hội vì thread khác lấy quyền trước.
- Một lần release có thể chỉ đủ cho một waiter.
- Shared mode có thể cho phép một số waiter tiếp tục nhưng không phải tất cả.
- Thread có thể thức dậy do interrupt, timeout hoặc tín hiệu không gắn với việc được cấp quyền.

Vì vậy, không viết logic “được unpark nghĩa là đã sở hữu lock”. Chỉ xem acquire hoàn tất thành công khi API acquire trả về theo hợp đồng của synchronizer.

## 6. LockSupport: park và unpark

`LockSupport` là lớp tiện ích công khai cung cấp cơ chế chặn và đánh thức thread mức thấp:

- `park()`: chặn thread hiện tại nếu chưa có permit.
- `unpark(thread)`: cấp permit cho thread đích, nếu thread đó đang park thì giúp nó tiếp tục.
- `parkNanos(nanos)`: park với thời lượng tối đa theo nanosecond.
- `parkUntil(deadline)`: park đến thời điểm deadline tính theo mốc thời gian hệ thống.
- `park(blocker)` và các overload tương ứng: gắn đối tượng blocker để công cụ chẩn đoán có thêm thông tin.

Ví dụ cơ bản:

```java
import java.util.concurrent.locks.LockSupport;

Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println("Worker is waiting");
        LockSupport.park();
        System.out.println("Worker resumed");
    }
});

worker.start();

// Sau khi ứng dụng quyết định worker có thể tiếp tục:
LockSupport.unpark(worker);
```

Ví dụ minh họa cơ chế permit, nhưng ứng dụng thực tế phải dùng predicate được bảo vệ bằng volatile, atomic hoặc lock. Không dùng park/unpark một mình để bảo vệ dữ liệu chia sẻ.

### 6.1. Permit là một tín hiệu nhị phân

Mỗi thread có tối đa một permit của LockSupport:

- Nếu `unpark(thread)` xảy ra trước `park()`, permit được giữ lại; lần park tiếp theo có thể trả về ngay.
- Nếu thread đang park, unpark cấp permit và giúp nó tiếp tục.
- Gọi unpark nhiều lần khi permit đã có không tích lũy thành một hàng đợi permit; các tín hiệu được gộp ở mức một permit.
- Permit được tiêu thụ bởi một lần park trả về nhờ permit.

Đây là khác biệt quan trọng so với `notify()` trên monitor: unpark có thể cấp permit trước khi thread gọi park, nên tránh được kiểu mất tín hiệu đơn giản khi thứ tự gọi thay đổi.

### 6.2. park có thể trả về giả

`park()` và các biến thể có timeout có thể trả về mà không có permit tương ứng. Đây là spurious return. Thread cũng có thể tiếp tục vì bị interrupt.

Do đó, park phải nằm trong vòng lặp kiểm tra predicate:

```java
while (!ready) {
    LockSupport.park(this);
}
useResource();
```

Predicate `ready` phải được công bố an toàn bằng atomic, volatile hoặc một cơ chế đồng bộ phù hợp. Khi thread được unpark, nó quay lại kiểm tra `ready`; nếu predicate vẫn false, nó tiếp tục park.

### 6.3. Interrupt và park

Nếu thread đang bị interrupt, `park()` có thể trả về ngay. `park()` không xóa interrupt status. Vì vậy vòng lặp chỉ kiểm tra predicate có thể tiếp tục park/trả về ngay liên tục nếu không xử lý interrupt.

Chọn chính sách rõ ràng:

- Nếu interruption có nghĩa là hủy chờ, kiểm tra `Thread.currentThread().isInterrupted()` và thoát theo hợp đồng.
- Nếu API muốn truyền `InterruptedException`, khôi phục hoặc tiêu thụ cờ interrupt theo quy ước của tầng gọi.
- Nếu interruption không làm thay đổi predicate, không được giả định park sẽ chờ lại như trước.

`Thread.interrupted()` đọc và xóa interrupt status của thread hiện tại; `isInterrupted()` chỉ đọc mà không xóa. Dùng đúng phương thức theo chính sách interruption.

## 7. Dùng park/unpark đúng cách với predicate

Một minh họa tối giản về cổng chờ có predicate volatile:

```java
import java.util.concurrent.locks.LockSupport;

final class OneShotGate {
    private volatile boolean open;
    private volatile Thread waiter;

    public void awaitOpen() {
        waiter = Thread.currentThread();
        while (!open) {
            LockSupport.park(this);
            if (Thread.currentThread().isInterrupted()) {
                return; // Chính sách ví dụ: caller tự xử lý trạng thái dừng.
            }
        }
    }

    public void open() {
        open = true;
        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

Ví dụ chỉ minh họa một waiter và một lần mở cổng; không phải triển khai production tổng quát. Nếu có nhiều waiter, cần quản lý danh sách waiter an toàn. Nếu `open()` chạy trước khi waiter được gán, volatile predicate vẫn bảo đảm waiter nhìn thấy trạng thái mở và không park lâu; nếu `open` và waiter registration phức tạp hơn, cần giao thức đăng ký/đánh thức được đồng bộ đầy đủ.

Không tự viết synchronizer dựa trên một biến waiter đơn giản cho workload nhiều thread. Dùng AQS hoặc API cấp cao có sẵn nếu cần hàng đợi waiter, cancellation, timeout và fairness.

## 8. AQS và LockSupport phối hợp trong acquire/release

AQS dùng cơ chế park/unpark để tránh việc thread liên tục kiểm tra state và tiêu tốn CPU trong lúc chờ. Một vòng acquire điển hình có thể hiểu như sau:

1. Thử lấy quyền bằng state transition nguyên tử.
2. Nếu thất bại, đăng ký node trong synchronization queue.
3. Chỉ thread ở vị trí thích hợp mới tiếp tục thử acquire.
4. Nếu vẫn thất bại, park.
5. Khi release báo có thể có tiến triển, unpark waiter thích hợp.
6. Waiter chạy lại vòng kiểm tra state.

Đây là mô hình khái niệm. AQS còn xử lý cancellation, interrupt, timeout, shared propagation và nhiều tình huống cạnh tranh khác; không nên tự suy ra mọi chi tiết scheduling từ sơ đồ rút gọn.

### 8.1. Acquire không interruptible và interruptible

AQS cung cấp các dạng acquire có semantics khác nhau:

- `acquire(arg)`: chờ lấy quyền theo chế độ không hủy acquire chỉ vì interrupt; trạng thái interrupt được bảo toàn/khôi phục theo hợp đồng của phương thức.
- `acquireInterruptibly(arg)`: cho phép caller thoát bằng `InterruptedException` khi bị interrupt trong lúc chờ.
- `tryAcquireNanos(arg, nanos)`: chờ có thể interrupt và giới hạn thời gian.
- Các dạng shared tương ứng: `acquireShared`, `acquireSharedInterruptibly` và `tryAcquireSharedNanos`.

Lớp API mức cao thường bọc các phương thức này bằng semantics dễ dùng hơn, ví dụ `Lock.lockInterruptibly()`, `Semaphore.acquire()` hoặc timed `tryLock()`.

### 8.2. Release và đánh thức waiter

Lớp con quyết định khi nào state thực sự được giải phóng. Với exclusive mode, `tryRelease` trả true khi quyền độc quyền đã được nhả hoàn toàn; AQS khi đó có thể đánh thức waiter. Với shared mode, `tryReleaseShared` báo liệu việc nhả có thể mở đường cho shared acquire tiếp theo.

Không gọi unpark tùy tiện để “cấp lock”. Quyền sở hữu phải được xác định bởi state transition nguyên tử trong synchronizer; unpark chỉ giúp thread chờ có cơ hội thử lại.

## 9. Condition queue khác synchronization queue

Một `Condition` gắn với lock cho phép thread chờ predicate nghiệp vụ. Với AQS, `ConditionObject` quản lý một condition queue riêng:

- Thread đang giữ exclusive lock gọi `await()`.
- Thread được đưa vào condition queue và lock được nhả theo giao thức của synchronizer.
- Thread khác thay đổi predicate rồi gọi `signal()` hoặc `signalAll()` khi đang giữ lock.
- Waiter được chuyển từ condition queue sang synchronization queue.
- Waiter phải cạnh tranh lấy lại lock trước khi `await()` trả về.

```text
Condition queue                         Synchronization queue
---------------                         ---------------------
Thread gọi await()
       |
       v
   Chờ predicate
       |
       | signal / signalAll
       v
  Chuyển waiter ----------------------> Xếp hàng lấy lại lock
                                                |
                                                v
                                      Acquire thành công
                                                |
                                                v
                                        await() trả về
```

Vì waiter phải lấy lại lock trước khi tiếp tục, luôn kiểm tra predicate trong `while`, không dùng `if`:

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

`ConditionObject` của AQS được thiết kế cho exclusive synchronizer. Không tự giả định mọi shared synchronizer đều hỗ trợ Condition. Với `ReentrantLock`, `newCondition()` tạo condition phù hợp; với `ReentrantReadWriteLock`, condition chỉ được hỗ trợ từ write lock.

## 10. Ví dụ về hook AQS cho một mutex đơn giản

Thông thường nên dùng `ReentrantLock` thay vì tự viết lock. Đoạn dưới đây minh họa cách một synchronizer độc quyền có thể định nghĩa ý nghĩa state; nó là ví dụ học tập, không nhằm thay thế implementation chuẩn của JDK.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

public final class SimpleMutex implements Lock {
    private final Sync sync = new Sync();

    private static final class Sync
            extends AbstractQueuedSynchronizer {

        protected boolean tryAcquire(int ignored) {
            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(Thread.currentThread());
                return true;
            }
            return false;
        }

        protected boolean tryRelease(int ignored) {
            if (getState() == 0
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException();
            }
            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        boolean tryAcquireOnce() {
            return tryAcquire(1);
        }

        Condition newConditionObject() {
            return new ConditionObject();
        }
    }

    public void lock() {
        sync.acquire(1);
    }

    public void lockInterruptibly() throws InterruptedException {
        sync.acquireInterruptibly(1);
    }

    public boolean tryLock() {
        return sync.tryAcquireOnce();
    }

    public boolean tryLock(long time, TimeUnit unit)
            throws InterruptedException {
        return sync.tryAcquireNanos(1, unit.toNanos(time));
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newConditionObject();
    }
}
```

Trong ví dụ:

- State `0` biểu thị rảnh; state `1` biểu thị đang bị giữ.
- `tryAcquire` dùng CAS để chỉ một thread chuyển state từ 0 sang 1.
- Owner thread được ghi lại để xác thực quyền release.
- `tryRelease` chỉ cho owner nhả lock và đưa state về 0.
- `acquire`, `acquireInterruptibly` và `tryAcquireNanos` do AQS cung cấp phần queue/waiting.
- `ConditionObject` sử dụng `isHeldExclusively()` và giao thức release/reacquire của synchronizer.

Đây là mutex không tái nhập: nếu owner gọi `lock()` lần nữa, `tryAcquire` trả false và owner có thể tự chờ chính mình. Muốn hỗ trợ reentrancy phải mã hóa hold count và xử lý owner hiện tại trong `tryAcquire`/`tryRelease`, tương tự thiết kế của `ReentrantLock`.

Một implementation production còn phải xem xét fairness, serialization, overflow/argument contract, cancellation, kiểm thử cạnh tranh và các chi tiết API khác. Đừng dùng ví dụ ngắn này làm lock thay thế trực tiếp trong hệ thống.

## 11. Fairness, barging và thứ tự waiter

AQS cung cấp hàng đợi waiter, nhưng không tự áp đặt một chính sách fairness giống nhau cho mọi lớp con.

- Non-fair synchronizer có thể cho thread mới thử acquire trực tiếp trước khi xếp hàng.
- Fair synchronizer có thể kiểm tra xem có waiter đi trước hay không rồi mới cho thread mới lấy quyền.
- Waiter được unpark vẫn phải cạnh tranh lại state; được đánh thức không đồng nghĩa chắc chắn được cấp quyền.
- Scheduler có thể trì hoãn thread đã được đánh thức.

Ví dụ, `ReentrantLock(true)` dùng chính sách fair gần với thứ tự chờ; `ReentrantLock()` mặc định non-fair. `tryLock()` không tham số có thể bỏ qua fairness. Hãy đọc hợp đồng của API cụ thể thay vì cho rằng AQS bảo đảm FIFO tuyệt đối.

## 12. Memory visibility và state transition

AQS được thiết kế quanh state transition nguyên tử và các quy tắc memory ordering của Java. Với synchronizer dùng đúng acquire/release contract, các hành động trước release được công bố cho thread acquire thành công sau đó theo semantics của synchronizer.

Ví dụ ở mức API: một thread cập nhật dữ liệu trong critical section rồi unlock; thread khác lock thành công sau đó có thể quan sát các cập nhật đã được công bố:

```java
lock.lock();
try {
    sharedConfig = newConfig;
} finally {
    lock.unlock();
}

// Thread khác
lock.lock();
try {
    use(sharedConfig);
} finally {
    lock.unlock();
}
```

Không suy luận rằng gọi `unpark()` đơn lẻ là đủ để bảo vệ mọi dữ liệu chia sẻ. `LockSupport` giải quyết việc park/unpark; predicate và dữ liệu ứng dụng vẫn cần publication/synchronization đúng. Khi dùng API mức cao như `Lock`, `Semaphore` hoặc latch, dựa vào memory consistency contract được tài liệu hóa của API đó.

## 13. Khi nào nên dùng AQS hoặc LockSupport trực tiếp?

Trong code ứng dụng thông thường, ưu tiên API mức cao:

| Nhu cầu | API nên xem xét |
| --- | --- |
| Mutex độc quyền có tái nhập, interruptible wait, timeout | `ReentrantLock` |
| Nhiều reader và một writer | `ReentrantReadWriteLock` |
| Giới hạn số hoạt động đồng thời | `Semaphore` |
| Chờ một nhóm sự kiện hoàn tất một lần | `CountDownLatch` |
| Chờ nhiều thread tại các phase | `CyclicBarrier` hoặc `Phaser` |
| Chờ/ghép kết quả bất đồng bộ | `Future` hoặc `CompletableFuture` |

Chỉ cân nhắc subclass AQS khi đang xây dựng một primitive đồng bộ tái sử dụng có semantics rõ ràng mà API chuẩn hiện có không đáp ứng. Cần xác định:

- State biểu diễn điều gì và giới hạn giá trị ra sao.
- Acquire/release có exclusive hay shared.
- Khi nào một waiter được phép tiến lên.
- Có fairness hay cho phép barging.
- Cancellation, interruption và timeout hoạt động thế nào.
- Condition có được hỗ trợ không và predicate được bảo vệ ra sao.
- Memory visibility được bảo đảm như thế nào.

Chỉ dùng `LockSupport` trực tiếp khi thực sự cần xây dựng cơ chế park/unpark mức thấp và có thể chứng minh giao thức waiter registration, predicate, lost wakeup, spurious return, interruption và cancellation. Không dùng nó như một cách thay `Thread.sleep()` hoặc thay một lock chuẩn.

## 14. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Nghĩ AQS tự định nghĩa ý nghĩa state | State do subclass diễn giải | Thiết kế state machine và invariant rõ ràng |
| Nghĩ enqueue nghĩa là đã được cấp quyền | Queue chỉ quản lý thứ tự chờ | Chỉ xem acquire thành công là đã có quyền |
| Nghĩ unpark cấp lock | Unpark chỉ giúp waiter chạy tiếp | Waiter phải thử acquire lại qua state transition |
| Nghĩ waiter luôn được phục vụ FIFO tuyệt đối | Synchronizer có thể non-fair hoặc cho barging | Đọc fairness contract của API cụ thể |
| Park một lần rồi dùng dữ liệu ngay | Park có thể trả về giả hoặc do interrupt | Kiểm tra predicate trong vòng lặp |
| Dùng park/unpark mà không có predicate an toàn | Có thể đọc state cũ hoặc xử lý lost wakeup | Dùng volatile/atomic/lock và giao thức đăng ký waiter |
| Nghĩ nhiều unpark tạo nhiều permit | Permit của một thread chỉ có tối đa một | Thiết kế tín hiệu theo predicate, không đếm unpark |
| Bỏ qua interrupt khi park | Park có thể trả về ngay liên tục | Kiểm tra và xử lý interrupt status |
| Dùng getState() ngoài giao thức subclass | Quan sát state không thay thế acquire | Dùng API đồng bộ công khai |
| Gọi signal ngoài exclusive lock | Condition yêu cầu owner giữ lock liên kết | Giữ lock rồi thay predicate và signal |
| Tự viết AQS chỉ để thay ReentrantLock | Tăng rủi ro lỗi cạnh tranh và lifecycle | Dùng synchronizer chuẩn nếu đáp ứng yêu cầu |
| Dựa vào LockSupport để publication dữ liệu | Park/unpark không thay thế giao thức bảo vệ state ứng dụng | Dùng acquire/release, volatile hoặc atomic phù hợp |

## 15. Bài tập thực hành

### Bài 1 — State của mutex

Một custom mutex dùng state `0` là rảnh và `1` là đang giữ. Vì sao `tryAcquire` phải dùng compare-and-set từ 0 sang 1 thay vì `if (getState() == 0) setState(1)`?

**Đáp án:** hai thread có thể cùng đọc state 0 trước khi thread nào ghi 1, rồi cả hai cùng cho rằng mình đã lấy lock. CAS gộp kiểm tra và cập nhật thành một thao tác nguyên tử.

### Bài 2 — Exclusive và shared

Một semaphore còn 3 permit. Nhiều thread có thể cùng acquire thành công nếu mỗi thread lấy một permit không?

**Đáp án:** có, miễn state permit cho phép. Đây là shared mode; mỗi acquire làm thay đổi số permit và chỉ thất bại khi không còn đủ permit.

### Bài 3 — Unpark trước park

Thread A gọi `unpark(threadB)` trước khi B gọi `park()`. B có thể bị block vô hạn ở lần park đó không?

**Đáp án:** không vì permit được giữ lại; lần park tiếp theo có thể trả về ngay và tiêu thụ permit. Permit không tích lũy nhiều lần.

### Bài 4 — Spurious return

Một thread gọi `park()` rồi trả về dù chưa có unpark. Code có thể tiếp tục dùng tài nguyên ngay không?

**Đáp án:** không. Park có thể trả về giả; thread phải kiểm tra predicate trong vòng lặp và chỉ tiếp tục khi điều kiện nghiệp vụ đúng.

### Bài 5 — Condition queue

Một thread gọi `Condition.await()`, sau đó được signal. Nó có tiếp tục ngay khi signal được gọi không?

**Đáp án:** không. Waiter được chuyển sang synchronization queue và phải lấy lại lock thành công trước khi `await()` trả về.

### Bài 6 — Fairness

Một thread mới gọi untimed `tryLock()` trên lock non-fair trong lúc waiter đang xếp hàng. Thread mới có thể lấy lock trước waiter không?

**Đáp án:** có thể. Non-fair lock cho phép barging; không giả định queue tạo fairness tuyệt đối.

### Bài 7 — Chọn API

Một ứng dụng cần giới hạn tối đa 20 request đồng thời. Có nên tự subclass AQS để quản lý state permit không?

**Đáp án:** thường không. `Semaphore(20)` đã cung cấp semantics permit, acquire/release, interrupt và timeout. Chỉ viết custom synchronizer khi có yêu cầu cụ thể mà API chuẩn không đáp ứng.

## Ghi nhớ

- AQS cung cấp khung state, acquire/release, synchronization queue và hỗ trợ Condition; subclass định nghĩa ý nghĩa state qua các hook.
- Exclusive mode cấp quyền độc quyền; shared mode có thể cho nhiều thread cùng tiến lên nếu state cho phép.
- Thread vào hàng đợi vẫn phải thử acquire lại sau khi được đánh thức; unpark không đồng nghĩa đã sở hữu lock.
- LockSupport dùng permit tối đa một cho mỗi thread; unpark trước park vẫn được ghi nhận, nhiều unpark không tích lũy thành nhiều permit.
- Park có thể trả về giả hoặc do interrupt; luôn kiểm tra predicate trong vòng lặp và xử lý interrupt theo hợp đồng.
- Condition queue tách biệt với synchronization queue; signal chuyển waiter sang hàng đợi đồng bộ, waiter phải lấy lại lock trước khi tiếp tục.
- Fairness là chính sách của synchronizer cụ thể; AQS không tự bảo đảm FIFO tuyệt đối cho mọi lớp con.
- Ưu tiên ReentrantLock, Semaphore, CountDownLatch và các API chuẩn khác; chỉ subclass AQS hoặc dùng LockSupport trực tiếp khi thật sự cần xây dựng primitive đồng bộ mới.
