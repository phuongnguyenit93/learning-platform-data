# Kiểm tra hợp đồng bộ nhớ, tiến triển và hủy chờ

`AbstractQueuedSynchronizer` (AQS) và `LockSupport` là nền tảng của nhiều cơ chế đồng bộ trong Java. AQS quản lý trạng thái đồng bộ và hàng đợi thread chờ; LockSupport cung cấp thao tác `park`/`unpark` mức thấp để tạm dừng và đánh thức thread. Khi dùng các cơ chế này, cần hiểu ba hợp đồng riêng: **dữ liệu được công bố giữa các thread như thế nào, một thread có thể tiến triển ra sao, và việc chờ được hủy bằng interrupt hoặc timeout như thế nào**.

Không thể suy ra rằng thread đã được đánh thức thì dữ liệu tự động an toàn, rằng hàng đợi chờ FIFO bảo đảm thread chạy đúng thứ tự, hoặc rằng interrupt sẽ dừng task ngay lập tức. Bài này giải thích những giới hạn đó và cách sử dụng các API hiện hành trong Java hiện đại.

Bài thuộc chương **AQS và LockSupport** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào hợp đồng công khai của AQS, LockSupport, Lock/Condition và các primitive phối hợp thread. Không cần tự xây synchronizer mức thấp nếu `Lock`, `Semaphore`, `CountDownLatch` hoặc `BlockingQueue` đã đáp ứng yêu cầu.

## 1. Vai trò của AQS và LockSupport

Hai thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| `AbstractQueuedSynchronizer` | Framework để xây lock và synchronizer dựa trên trạng thái nguyên tử cùng hàng đợi thread chờ |
| `LockSupport` | Primitive `park`/`unpark` để block và đánh thức một thread |
| `ReentrantLock`, `Semaphore`, `CountDownLatch` | Các abstraction mức cao đã triển khai chính sách đồng bộ cụ thể |

AQS hỗ trợ chế độ **exclusive** (một thread sở hữu quyền đồng bộ) và **shared** (nhiều thread có thể cùng được cấp quyền tùy trạng thái). Lớp con định nghĩa ý nghĩa của state và điều kiện acquire/release; AQS đảm nhiệm phần quản lý hàng đợi và cơ chế chờ.

LockSupport không phải một lock hay queue công việc. Nó không tự kiểm tra điều kiện nghiệp vụ, không bảo vệ một cấu trúc dữ liệu và không thay thế `volatile`, atomic variable hoặc lock.

## 2. Hợp đồng bộ nhớ: đánh thức thread không đồng nghĩa công bố dữ liệu

Khi một thread ghi dữ liệu rồi đánh thức thread khác, thread nhận tín hiệu cần có một quan hệ memory ordering phù hợp để nhìn thấy dữ liệu mới. Chỉ gọi `unpark(thread)` rồi gọi `park()` không phải cách thay thế cho một biến đồng bộ.

Javadoc của `LockSupport` yêu cầu dùng biến `volatile` hoặc atomic để điều khiển thời điểm park/unpark. Thứ tự giữa các lời gọi park/unpark được duy trì đối với truy cập volatile, nhưng không nhất thiết đối với truy cập biến thường. Vì vậy, hãy công bố predicate bằng volatile hoặc atomic:

```java
import java.util.concurrent.locks.LockSupport;

final class Gate {
    private volatile boolean open;
    private volatile Thread waiter;

    void awaitOpen() throws InterruptedException {
        Thread current = Thread.currentThread();
        waiter = current;
        try {
            while (!open) {
                if (Thread.interrupted()) {
                    throw new InterruptedException();
                }
                LockSupport.park(this);
            }
        } finally {
            waiter = null;
        }
    }

    void open() {
        open = true;
        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

Trong ví dụ một waiter này, `open` là predicate volatile. Nếu `open()` chạy trước khi thread gọi `park`, waiter đọc thấy `open == true` và không park. Nếu `open()` chạy sau khi waiter kiểm tra predicate nhưng trước khi waiter park, permit từ `unpark` được giữ lại và lần park kế tiếp trở về. Ví dụ chỉ hỗ trợ một waiter; registry nhiều waiter cần một cơ chế quản lý waiter phù hợp.

Nếu dữ liệu được ghi vào field thường rồi chỉ dùng `unpark` để báo, không có bảo đảm memory visibility tương ứng. Hãy dùng volatile/atomic predicate, hoặc dùng lock/unlock có hợp đồng đồng bộ rõ ràng.

## 3. Memory semantics của AQS state

AQS dùng một giá trị state nguyên tử kiểu `int` làm trạng thái đồng bộ cơ bản. Lớp con truy cập state qua:

- `getState()`
- `setState(int)`
- `compareAndSetState(int, int)`

Các thao tác state này có semantics đồng bộ nguyên tử/volatile. Tuy nhiên, AQS chỉ theo dõi trạng thái `int` đó trong cơ chế đồng bộ. Nếu lớp con có các field bổ sung, lớp con phải bảo đảm cách đọc/ghi các field đó an toàn bằng giao thức đồng bộ thích hợp.

Ví dụ minh họa ý tưởng state của một synchronizer độc quyền:

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;

final class SimpleMutex extends AbstractQueuedSynchronizer {
    @Override
    protected boolean tryAcquire(int ignored) {
        if (compareAndSetState(0, 1)) {
            setExclusiveOwnerThread(Thread.currentThread());
            return true;
        }
        return false;
    }

    @Override
    protected boolean tryRelease(int ignored) {
        if (getState() == 0
                || getExclusiveOwnerThread() != Thread.currentThread()) {
            throw new IllegalMonitorStateException();
        }
        setExclusiveOwnerThread(null);
        setState(0);
        return true;
    }

    void lock() {
        acquire(1);
    }

    void unlock() {
        release(1);
    }
}
```

Đây là phác thảo synchronizer không reentrant để minh họa vai trò của state; ứng dụng thông thường nên dùng `ReentrantLock`. Ví dụ cho thấy state `0/1` được cập nhật bằng CAS và release. Các field bổ sung như owner phải được cập nhật nhất quán với quy tắc sở hữu; không nên mở rộng ví dụ thành synchronizer production nếu chưa xác định đầy đủ reentrancy, fairness, interrupt, serialization và các trường hợp cạnh tranh.

## 4. Memory consistency của Lock và các synchronizer mức cao

API `Lock` quy định các thao tác lock/unlock thành công có hiệu ứng đồng bộ bộ nhớ tương ứng với monitor lock/unlock. Các thay đổi trước khi thread nhả lock được công bố cho thread lấy cùng lock sau đó.

Một số hợp đồng tương tự trong `java.util.concurrent`:

| Cơ chế | Quan hệ công bố dữ liệu |
| --- | --- |
| `Lock` | Unlock thành công happens-before lần lock thành công tiếp theo trên cùng lock |
| `Semaphore` | Các hành động trước `release()` happens-before hành động sau một `acquire()` thành công tương ứng |
| `CountDownLatch` | Các hành động trước `countDown()` happens-before hành động sau khi `await()` trả về thành công |
| `BlockingQueue` | Các hành động trước khi đặt phần tử vào queue happens-before hành động sau khi thread khác truy cập hoặc lấy phần tử đó |
| `volatile` | Ghi vào một field volatile happens-before lần đọc volatile tương ứng sau đó |

Hãy dùng abstraction mức cao để nhận hợp đồng bộ nhớ được tài liệu hóa. Không tự tạo giao thức publish dữ liệu dựa trên suy đoán về thứ tự CPU hoặc chi tiết triển khai của JVM.

## 5. Permit của `LockSupport`

Mỗi thread có tối đa một permit cho `LockSupport`:

- `unpark(thread)` làm permit của thread đó sẵn sàng nếu chưa có.
- Nếu thread đang park, nó được đánh thức.
- Nếu thread chưa park, lần `park` tiếp theo có thể trở về ngay và tiêu thụ permit.
- Nhiều lần `unpark` trước khi permit được tiêu thụ không tích lũy thành nhiều permit.

Đây không phải `Semaphore` với số permit tăng dần. Một lần `unpark` không tương ứng với một thông điệp được lưu vào queue.

Ví dụ:

```java
Thread worker = new Thread(() -> {
    LockSupport.park();
    System.out.println("park đã trở về");
});

worker.start();
LockSupport.unpark(worker);
```

Nếu `unpark` xảy ra trước lúc worker gọi `park`, permit vẫn được giữ để lần `park` đó không block. Tuy nhiên, không nên dùng permit như một bộ đếm sự kiện; nếu cần đếm, lưu predicate/count trong atomic hoặc dùng `Semaphore`/queue phù hợp.

## 6. `park()` có thể trở về vì nhiều lý do

`park()` không cho biết nguyên nhân khiến nó trở về. Các nguyên nhân gồm:

1. Thread khác gọi `unpark` cho thread hiện tại.
2. Thread hiện tại bị interrupt.
3. Lời gọi trở về giả (spurious return).

Với `parkNanos`, còn có trường hợp hết thời gian chờ. Với `parkUntil`, deadline đã đến cũng làm lời gọi trở về.

Vì vậy, luôn gọi park trong vòng lặp kiểm tra lại predicate:

```java
while (!canProceed()) {
    LockSupport.park(this);
}
```

Không viết logic kiểu “park trở về nghĩa là đã nhận tín hiệu và có thể tiếp tục”. Thread chỉ được tiếp tục khi điều kiện chia sẻ thực sự cho phép.

## 7. Dùng blocker để hỗ trợ chẩn đoán

Các overload nhận blocker được khuyến nghị:

- `park(Object blocker)`
- `parkNanos(Object blocker, long nanos)`
- `parkUntil(Object blocker, long deadline)`

Blocker mô tả đối tượng đồng bộ khiến thread phải chờ. Công cụ giám sát có thể đọc blocker qua `LockSupport.getBlocker(thread)` để hỗ trợ chẩn đoán thread đang park vì lý do nào.

```java
LockSupport.park(this);
```

Ở đây `this` thường là synchronizer đang quản lý thread chờ. Blocker chỉ phục vụ quan sát; nó không phải lock, không bảo vệ state và không thay đổi semantics của permit.

## 8. Hủy chờ bằng interrupt

`LockSupport.park()` không ném `InterruptedException`. Nếu thread bị interrupt, park trở về và interrupt status vẫn được giữ. Caller phải kiểm tra status hoặc dùng `Thread.interrupted()` nếu muốn đọc và xóa status để chuyển thành `InterruptedException`.

```java
while (!condition.get()) {
    LockSupport.park(this);
    if (Thread.currentThread().isInterrupted()) {
        return; // Hợp đồng của phương thức chọn dừng khi bị interrupt.
    }
}
```

Nếu API của bạn khai báo `throws InterruptedException`, có thể chuyển tín hiệu thành exception:

```java
while (!condition.get()) {
    LockSupport.park(this);
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }
}
```

`Thread.interrupted()` kiểm tra và xóa cờ interrupt của thread hiện tại. Chỉ dùng cách này khi phương thức đang chuyển tín hiệu thành exception hoặc có chủ đích xử lý interrupt. Nếu chỉ kết thúc phương thức mà không ném exception, thường giữ status bằng `isInterrupted()` và để tầng gọi quyết định.

## 9. Chờ có thời hạn bằng `parkNanos`

`parkNanos(blocker, nanos)` giới hạn thời gian block của một lần gọi, nhưng vẫn có thể trở về sớm do unpark, interrupt hoặc spurious return. Vì vậy, caller cần tính deadline và kiểm tra lại predicate:

```java
boolean awaitDone(AtomicBoolean done, long timeoutNanos)
        throws InterruptedException {
    long deadline = System.nanoTime() + timeoutNanos;

    while (!done.get()) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return false;
        }

        LockSupport.parkNanos(this, remaining);
    }
    return true;
}
```

Ví dụ giả định method nằm trong một synchronizer có blocker là `this`. Deadline dựa trên `System.nanoTime()` để đo thời lượng trôi qua; không dùng đồng hồ lịch như `System.currentTimeMillis()` cho timeout tương đối vì đồng hồ lịch có thể được điều chỉnh.

`parkUntil(blocker, deadlineMillis)` dùng deadline tuyệt đối tính theo milliseconds từ Epoch. Chọn nó khi nghiệp vụ thật sự có mốc thời gian tuyệt đối; với timeout tương đối, thường dùng `parkNanos` và `System.nanoTime()`.

Timeout của park chỉ giới hạn thời gian chờ theo phép đo thời gian của thread. Nó không bảo đảm scheduler sẽ chạy thread ngay khi hết hạn, cũng không giới hạn thời gian xử lý sau khi thread được đánh thức.

## 10. Không để mất tín hiệu: predicate là nguồn sự thật

Một giao thức đúng không dựa vào số lần park/unpark mà dựa vào trạng thái chia sẻ:

```text
Waiter                                Signaller
  |                                      |
  | công bố waiter                       |
  | đọc predicate = false                |
  |                                      | ghi predicate = true
  |                                      | unpark(waiter)
  | park()                               |
  |                                      |
  | thức dậy hoặc trở về giả              |
  | đọc lại predicate                    |
  | predicate = true -> tiếp tục          |
```

Nếu signaller công bố predicate trước rồi mới unpark, waiter không bị phụ thuộc vào việc lời gọi unpark xảy ra trước hay sau park: hoặc waiter nhìn thấy predicate đã đúng, hoặc permit giúp park trở về. Predicate volatile/atomic là nguồn sự thật; permit chỉ là cơ chế đánh thức.

Không đặt một thao tác park khác không liên quan giữa lời gọi unpark và lần park đang chờ permit. Permit chỉ có một và có thể bị lần park trung gian tiêu thụ. Javadoc cũng cảnh báo việc sử dụng park trung gian, kể cả gián tiếp qua class loading, có thể dẫn đến một lần unpark bị tiêu thụ ngoài dự kiến.

## 11. Hủy chờ khi dùng `Lock`

API `Lock` có các cách acquire với hợp đồng interrupt khác nhau:

| Phương thức | Hành vi khi thread bị interrupt trong lúc chờ |
| --- | --- |
| `lock()` | Không hủy việc chờ chỉ vì interrupt; thread tiếp tục đợi lấy lock |
| `lockInterruptibly()` | Hủy việc chờ và ném `InterruptedException` |
| `tryLock()` | Thử ngay, không chờ |
| `tryLock(timeout, unit)` | Chờ tối đa timeout và có thể ném `InterruptedException` |

Ví dụ dùng acquire có thể hủy:

```java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Nếu thread bị interrupt trước hoặc trong lúc chờ lock, `lockInterruptibly()` ném exception và không vào vùng `try` bảo vệ critical section. Nếu lock đã được lấy, khối `finally` bảo đảm giải phóng.

Chọn `lock()` khi chính sách yêu cầu chờ đến khi lấy được lock bất kể interrupt trong lúc chờ. Chọn `lockInterruptibly()` khi shutdown, cancellation hoặc deadline phải có thể hủy việc chờ.

## 12. `Condition.await()` cũng là một điểm hủy chờ

`Condition.await()` giải phóng lock liên kết trong lúc chờ. Khi được signal hoặc bị interrupt, thread phải lấy lại lock trước khi method trở về hoặc ném exception:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    consumeReadyState();
} catch (InterruptedException e) {
    // await đã reacquire lock trước khi ném exception.
    Thread.currentThread().interrupt();
    return;
} finally {
    lock.unlock();
}
```

Predicate phải nằm trong vòng `while` vì thread có thể thức dậy giả hoặc điều kiện đã thay đổi trước khi nó lấy lại lock. Nếu interrupt xảy ra trong lúc await, exception được ném và interrupt status bị xóa; ví dụ khôi phục status trước khi rời phương thức.

Không gọi `Condition.signal()` như một cách thay thế cho việc cập nhật predicate. Hãy cập nhật trạng thái dưới lock, sau đó signal waiter phù hợp.

## 13. AQS có hàng đợi FIFO nhưng không tự bảo đảm FIFO chạy

AQS quản lý các thread chờ trong hàng đợi FIFO. Tuy nhiên, cần tách ba việc:

1. **Thứ tự vào hàng đợi:** thread thất bại khi acquire có thể được xếp vào queue.
2. **Quyền acquire:** lớp con quyết định điều kiện thành công trong `tryAcquire` hoặc `tryAcquireShared`; chính sách non-fair có thể cho thread mới chen lên trước waiter.
3. **Lịch CPU:** sau khi acquire thành công, scheduler vẫn quyết định thread nào được chạy và chạy bao lâu.

Vì vậy, FIFO wait queue không đồng nghĩa:

- Mọi thread acquire thành công theo FIFO tuyệt đối.
- Mỗi thread được chạy ngay khi đến đầu queue.
- Có giới hạn trên cho thời gian chờ.
- Thứ tự hoàn tất công việc giống thứ tự đến.

Nếu cần fair acquisition, dùng synchronizer có hỗ trợ fairness như `new ReentrantLock(true)` hoặc `new Semaphore(permits, true)`. Ngay cả fair mode cũng không tạo ra deadline hay bảo đảm scheduler.

## 14. Progress: blocking, lock-free và wait-free

Ba khái niệm mô tả khả năng tiến triển của thuật toán đồng thời:

| Tính chất | Ý nghĩa |
| --- | --- |
| Blocking | Một thread bị giữ trong critical section có thể ngăn thread khác tiến triển |
| Lock-free | Trong hệ thống có cạnh tranh, ít nhất một operation tiếp tục hoàn tất; một thread riêng lẻ vẫn có thể retry hoặc bị đói |
| Wait-free | Mỗi operation hoàn tất trong số bước hữu hạn được chặn trên, bất kể thread khác làm gì |

Lock dựa trên AQS thường là cơ chế blocking: thread chờ được park cho đến khi có cơ hội acquire lại. CAS bên trong AQS không biến toàn bộ lock thành lock-free; abstraction bên ngoài vẫn có thể block.

Một CAS loop đơn giản có thể có tính chất lock-free nhưng không wait-free. Một thread có thể liên tục thua CAS trước thread khác. Không được suy ra rằng mọi thread đều hoàn tất trong số lần thử hữu hạn chỉ vì thuật toán không dùng monitor.

## 15. Timeout chỉ giới hạn chờ, không bảo đảm thời điểm chạy

Các API như `tryLock(timeout, unit)`, `Condition.await(timeout, unit)`, `parkNanos` và `Semaphore.tryAcquire(timeout, unit)` giới hạn khoảng thời gian chờ theo hợp đồng API. Chúng không bảo đảm:

- Thread được scheduler chạy chính xác khi timeout hết.
- Công việc sau khi acquire hoàn tất trước deadline.
- Toàn bộ phase hoặc request kết thúc trong cùng timeout.
- Thread khác sẽ nhả lock trước một thời điểm cụ thể.

Với deadline nghiệp vụ, dùng một deadline chung dựa trên `System.nanoTime()` cho các bước chờ liên tiếp. Không đặt lại toàn bộ timeout ở mỗi lần retry, vì tổng thời gian có thể vượt ngân sách ban đầu.

## 16. Cancellation ở cấp task không cưỡng bức dừng code

`Future.cancel(true)` yêu cầu hủy task và, nếu task đang chạy, yêu cầu interrupt thread thực thi. Đây là tín hiệu hợp tác; task phải kiểm tra interrupt hoặc gọi các API blocking có thể phản ứng với interrupt.

```java
Future<?> future = executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneBoundedUnitOfWork();
    }
});

// Tầng điều phối yêu cầu task dừng.
future.cancel(true);
```

Nếu task đang chờ ở `lockInterruptibly()`, `Condition.await()` hoặc `BlockingQueue.take()`, interrupt có thể làm lời gọi kết thúc bằng `InterruptedException`. Nếu task đang chạy vòng tính toán không kiểm tra interrupt, nó có thể tiếp tục dù future đã được cancel.

Cancellation không rollback side effect đã xảy ra và không tự giải phóng tài nguyên mà task không quản lý bằng `finally`/`try-with-resources`. Hãy thiết kế điểm kiểm tra cancellation, cleanup và trạng thái kết quả rõ ràng.

## 17. Khi nào nên tự mở rộng AQS?

`AbstractQueuedSynchronizer` là framework mức thấp để triển khai synchronizer mới. Chỉ cân nhắc khi abstraction chuẩn không đáp ứng hợp đồng cần thiết và có thể mô tả rõ:

- State nào được biểu diễn bằng giá trị nguyên tử?
- Điều kiện acquire/release ở exclusive hoặc shared mode là gì?
- Khi nào một release cho phép waiter tiếp tục thử acquire?
- Fairness có cần thiết không?
- Chờ có interruptible và timeout không?
- Có cần condition queue không?
- Các field phụ được công bố và bảo vệ như thế nào?

Đối với nhu cầu thông thường, ưu tiên `ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore`, `CountDownLatch`, `CyclicBarrier`, `Phaser` và `BlockingQueue`. Chúng đã cung cấp hợp đồng đồng bộ được kiểm thử rộng rãi.

Nếu thật sự tạo synchronizer tùy chỉnh, cần kiểm thử race condition, interrupt, timeout, cancellation, reentrancy nếu có, fairness và memory visibility. Không copy một đoạn AQS ngắn rồi xem đó là lock production đầy đủ.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `unpark` tự công bố mọi field thường | Thread được đánh thức nhưng có thể không thấy dữ liệu theo hợp đồng mong muốn | Dùng volatile/atomic predicate hoặc lock |
| Coi `park()` trở về là đã được signal | Bỏ qua spurious return hoặc interrupt | Kiểm tra lại predicate trong vòng lặp |
| Coi permit là counter | Nhiều unpark không tích lũy thành nhiều permit | Dùng Semaphore hoặc queue nếu cần đếm |
| Park không truyền blocker | Khó quan sát nguyên nhân thread đang chờ | Dùng overload có blocker |
| Dùng `lock()` khi cần cancellation | Thread tiếp tục chờ dù đã bị interrupt | Dùng `lockInterruptibly()` hoặc timed `tryLock` |
| Bắt `InterruptedException` rồi bỏ qua | Task không còn tuân thủ yêu cầu dừng | Truyền tiếp, hoặc khôi phục status và kết thúc |
| Nghĩ FIFO queue của AQS là FIFO execution | Nhầm queue order với acquire policy và CPU scheduling | Xác định fairness của synchronizer và giới hạn scheduler |
| Nghĩ CAS bên trong AQS làm lock thành lock-free | Thread vẫn có thể bị block khi chờ lock | Phân biệt thuật toán nội bộ với progress contract bên ngoài |
| Retry timeout với ngân sách mới vô hạn | Tổng thời gian vượt deadline | Dùng deadline chung và tính remaining time |
| Gọi `Future.cancel(true)` rồi giả định task đã dừng | Task có thể bỏ qua interrupt | Viết task interrupt-aware và cleanup đúng cách |
| Dùng AQS cho nhu cầu đã có abstraction chuẩn | Tăng rủi ro lỗi đồng bộ và bảo trì | Ưu tiên Lock, Semaphore, Latch, Phaser hoặc Queue |

## 19. Bài thực hành

### Bài 1: Dữ liệu có được công bố bởi unpark không?

Thread A ghi `int result = 42` vào field thường rồi gọi `LockSupport.unpark(threadB)`. Thread B trở về từ `park()` và đọc `result`.

**Câu hỏi:** Chỉ dựa trên unpark/park có thể kết luận thread B nhìn thấy 42 không?

**Đáp án:** Không. Dùng biến volatile/atomic để công bố predicate hoặc lock có memory consistency contract; park/unpark không thay thế cơ chế công bố field thường.

### Bài 2: Unpark xảy ra trước park

Thread A gọi `unpark(B)` trước khi B gọi `park()`.

**Đáp án:** Permit của B được giữ; lần park tiếp theo có thể trở về ngay và tiêu thụ permit. Permit chỉ có một, không tích lũy thành counter.

### Bài 3: Park trở về nhưng predicate vẫn false

Thread B gọi `park()` và trở về dù chưa có thread nào unpark.

**Đáp án:** Đây có thể là spurious return hoặc interrupt. B phải kiểm tra lại predicate và chính sách interrupt trước khi tiếp tục hoặc park lần nữa.

### Bài 4: Chọn API acquire

Một request đang chờ lock phải được hủy khi caller timeout hoặc shutdown.

**Gợi ý:** Dùng `lockInterruptibly()` hoặc `tryLock(timeout, unit)`; thiết kế caller truyền interrupt/cancellation và cleanup.

### Bài 5: Future đã cancel nhưng task vẫn chạy

Một task chạy vòng lặp tính toán không kiểm tra interrupt. Caller gọi `future.cancel(true)`.

**Đáp án:** Cancel yêu cầu interrupt nhưng không cưỡng bức dừng code. Task phải kiểm tra interrupt hoặc dùng thao tác blocking có thể bị interrupt, rồi tự kết thúc và cleanup.

## 20. Quy tắc áp dụng trong Java hiện đại

1. Dùng AQS để hiểu nền tảng của synchronizer hoặc xây primitive tùy chỉnh khi thực sự cần; ưu tiên API mức cao cho ứng dụng.
2. Dùng volatile/atomic predicate để phối hợp với `LockSupport`; không dựa vào unpark để công bố field thường.
3. Xem permit là trạng thái nhị phân tối đa một, không phải bộ đếm sự kiện.
4. Luôn park trong vòng lặp kiểm tra predicate vì park có thể trở về do unpark, interrupt, timeout hoặc spurious return.
5. Dùng overload park có blocker để hỗ trợ chẩn đoán.
6. Phân biệt park giữ interrupt status với các API interruptible ném `InterruptedException` và thường xóa status khi ném.
7. Chọn `lockInterruptibly()` hoặc timed `tryLock` khi việc chờ cần hủy được; `lock()` không phản ứng với interrupt trong lúc chờ.
8. Không nhầm FIFO wait queue của AQS với FIFO acquire, lịch CPU hoặc deadline.
9. Phân biệt blocking, lock-free và wait-free; CAS trong implementation không tự thay đổi progress contract của abstraction.
10. Xem `Future.cancel(true)` là yêu cầu hủy hợp tác; task phải phản ứng với interrupt và cleanup.

## Tài liệu API tham khảo

- [LockSupport — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [AbstractQueuedSynchronizer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html)
- [Lock — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [java.util.concurrent — Memory Consistency Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)

Kiểm tra đúng hợp đồng bộ nhớ, tiến triển và hủy chờ giúp tránh những giả định nguy hiểm khi xây đồng bộ nhiều luồng. Dùng predicate volatile/atomic làm nguồn sự thật, chọn API acquire có interrupt/timeout đúng yêu cầu và chỉ dùng AQS/LockSupport trực tiếp khi abstraction mức cao không đủ diễn đạt chính sách cần thiết.
