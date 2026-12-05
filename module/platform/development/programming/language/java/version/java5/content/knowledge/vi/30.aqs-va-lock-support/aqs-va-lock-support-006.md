# ConditionObject và điều kiện hỗ trợ của bộ đồng bộ

## 1. ConditionObject giải quyết vấn đề gì?

Một bộ đồng bộ độc quyền thường cần hai hàng đợi có mục đích khác nhau:

- **Hàng đợi đồng bộ (synchronization queue):** các luồng đang tranh quyền lấy khóa.
- **Hàng đợi điều kiện (condition queue):** các luồng đã lấy khóa nhưng tạm thời phải chờ một predicate của trạng thái dùng chung.

`AbstractQueuedSynchronizer` (AQS) cung cấp nền tảng để xây dựng bộ đồng bộ dựa trên một trạng thái và cơ chế xếp hàng luồng. Lớp `ConditionObject` của AQS triển khai `Condition`, cho phép một synchronizer ở chế độ độc quyền tạo các điều kiện chờ gắn với chính synchronizer đó.

Ví dụ, một mutex bảo vệ biến `ready`. Luồng gọi `await()` khi `ready` còn false. Luồng khác lấy mutex, đổi `ready` thành true rồi gọi `signalAll()`. Luồng chờ được chuyển sang hàng đợi đồng bộ và phải lấy lại mutex trước khi tiếp tục.

`ConditionObject` không phải công cụ chờ độc lập và không tự bảo vệ dữ liệu. Nó dựa vào hợp đồng của synchronizer tạo ra nó. Nếu synchronizer không thể nhả hoàn toàn quyền độc quyền và lấy lại đúng trạng thái đó, `await()` không thể hoạt động đúng.

## 2. AQS và hai chế độ đồng bộ

AQS quản lý trạng thái đồng bộ thông qua một giá trị `int` và các thao tác acquire/release. Tùy thiết kế, synchronizer có thể hỗ trợ:

| Chế độ | Ý nghĩa | Ví dụ API |
| --- | --- | --- |
| Exclusive | Một luồng giữ quyền tại một thời điểm | `ReentrantLock`, write lock của `ReentrantReadWriteLock` |
| Shared | Nhiều luồng có thể cùng lấy quyền | `Semaphore`, `CountDownLatch`, read lock |

Các lớp con AQS định nghĩa quy tắc lấy và nhả quyền bằng những hook như `tryAcquire`, `tryRelease`, `tryAcquireShared` và `tryReleaseShared`.

`ConditionObject` hỗ trợ chế độ **exclusive**. Một condition cần biết luồng hiện tại có sở hữu độc quyền synchronizer không, cần nhả quyền đó khi chờ và phải lấy lại quyền trước khi tiếp tục. Một quyền shared có thể được nhiều luồng giữ cùng lúc, nên không đáp ứng hợp đồng condition độc quyền này.

Điều đó không có nghĩa mọi lớp con AQS đều tự động có condition. Synchronizer phải cung cấp đúng các hành vi độc quyền và công khai condition theo hợp đồng của nó. Các synchronizer chỉ dùng shared mode như `Semaphore` và `CountDownLatch` không cung cấp `ConditionObject` theo cách này.

## 3. Hợp đồng mà ConditionObject cần từ synchronizer

Một implementation condition dựa trên AQS cần các hành vi sau:

1. **Nhận biết quyền sở hữu độc quyền:** `isHeldExclusively()` phải trả về true chỉ khi thread hiện tại đang sở hữu synchronizer theo đúng quy tắc.
2. **Nhả hoàn toàn trạng thái khi chờ:** `await()` lưu trạng thái đồng bộ hiện tại rồi giải phóng quyền độc quyền, để thread khác có thể lấy quyền và thay đổi predicate.
3. **Lấy lại đúng trạng thái trước khi trở về:** khi được signal, timeout hoặc interruption, waiter phải reacquire synchronizer với trạng thái đã lưu trước khi lời gọi condition kết thúc.
4. **Bảo vệ thao tác signal:** `signal()` và `signalAll()` chỉ được gọi khi thread hiện tại sở hữu quyền độc quyền.

Trong AQS, `ConditionObject` sử dụng các cơ chế acquire/release của synchronizer. Khi chờ, nó giải phóng trạng thái đã lưu; khi tiếp tục, nó acquire lại trạng thái đó. Phần triển khai cụ thể của hàng đợi là chi tiết nội bộ của JDK; code ứng dụng nên dựa vào hợp đồng API, không phụ thuộc cấu trúc node hoặc tên field nội bộ.

### 3.1. Vai trò của từng hook

| Hook hoặc thao tác | Trách nhiệm |
| --- | --- |
| `tryAcquire(int)` | Thử lấy quyền độc quyền với tham số state |
| `tryRelease(int)` | Nhả quyền; trả true khi trạng thái độc quyền đã được giải phóng |
| `isHeldExclusively()` | Kiểm tra thread hiện tại có đang giữ quyền độc quyền |
| `acquire(int)` | Cơ chế AQS chờ đến khi lấy được quyền |
| `release(int)` | Cơ chế AQS nhả quyền và đánh thức successor phù hợp |
| `new ConditionObject()` | Tạo wait set cho một predicate |

Với synchronizer tái nhập, tham số state được lưu khi chờ có thể là số lần giữ khóa. `tryRelease(savedState)` phải nhả toàn bộ số lần giữ hiện tại; sau khi waiter được đánh thức, `tryAcquire(savedState)` phải khôi phục đúng số lần giữ đó. Chỉ nhả một lần trong khi thread đang giữ khóa nhiều lần sẽ khiến waiter vẫn giữ quyền và có thể chặn writer khác.

## 4. Condition queue và synchronization queue

Một waiter trên condition chưa phải là thread đang tranh quyền trong synchronization queue. Nó chỉ được chuyển sang hàng đợi đồng bộ khi có signal hoặc khi kết thúc chờ theo interruption/timeout.

```text
                 Thread giữ exclusive lock
                           |
                    kiểm tra predicate
                           |
             predicate chưa thỏa mãn
                           |
                      await()
                           |
             lưu state và nhả hoàn toàn
                           |
                 Condition wait queue
                           |
           signal() / signalAll() / timeout
                           |
             chuyển waiter sang sync queue
                           |
                 chờ acquire lại lock
                           |
                await() mới trả về
```

`signal()` không trao quyền sở hữu synchronizer ngay cho waiter. Thread phát tín hiệu vẫn giữ lock cho đến khi tự nhả. Waiter được chuyển sang hàng đợi đồng bộ và phải cạnh tranh lấy lock theo chính sách của synchronizer.

Mỗi `ConditionObject` có wait set riêng. Một synchronizer có thể tạo nhiều condition để phân nhóm waiter theo predicate, ví dụ `notEmpty`, `notFull` hoặc `stateChanged`.

## 5. Ví dụ: một mutex AQS tối giản có ConditionObject

Ví dụ này minh họa hợp đồng AQS, không nhằm thay thế `ReentrantLock` trong ứng dụng thông thường. Mutex được cố ý thiết kế **không tái nhập**: thread đã giữ mutex gọi `lock()` lần nữa sẽ không lấy được khóa lần hai.

```java
import java.util.concurrent.locks.AbstractQueuedSynchronizer;
import java.util.concurrent.locks.Condition;

public final class SimpleMutex {
    private final Sync sync = new Sync();

    public void lock() {
        sync.acquire(1);
    }

    public void unlock() {
        sync.release(1);
    }

    public Condition newCondition() {
        return sync.newCondition();
    }

    private static final class Sync extends AbstractQueuedSynchronizer {
        @Override
        protected boolean tryAcquire(int acquires) {
            if (acquires != 1) {
                throw new IllegalArgumentException("acquires must be 1");
            }

            Thread current = Thread.currentThread();
            if (compareAndSetState(0, 1)) {
                setExclusiveOwnerThread(current);
                return true;
            }
            return false;
        }

        @Override
        protected boolean tryRelease(int releases) {
            if (releases != 1
                    || getState() != 1
                    || getExclusiveOwnerThread() != Thread.currentThread()) {
                throw new IllegalMonitorStateException();
            }

            setExclusiveOwnerThread(null);
            setState(0);
            return true;
        }

        @Override
        protected boolean isHeldExclusively() {
            return getState() == 1
                    && getExclusiveOwnerThread() == Thread.currentThread();
        }

        Condition newCondition() {
            return new ConditionObject();
        }
    }
}
```

Các điểm quan trọng:

- `tryAcquire(1)` chỉ thành công khi CAS chuyển state từ 0 sang 1.
- Khi lấy khóa thành công, synchronizer ghi nhận thread sở hữu độc quyền.
- `tryRelease(1)` chỉ cho owner nhả khóa và đưa state về 0.
- `isHeldExclusively()` giúp `ConditionObject` xác nhận thread gọi `await` hoặc `signal` đang sở hữu mutex.
- `newCondition()` tạo condition gắn với chính instance `Sync`.

Ví dụ tối giản này không xử lý fairness, tái nhập, serialization hoặc mọi chính sách production. Nếu cần một lock thông dụng, hãy dùng `ReentrantLock`; tự viết AQS chỉ hợp lý khi đang xây dựng một abstraction đồng bộ có yêu cầu riêng và có thể kiểm chứng kỹ.

## 6. Sử dụng ConditionObject qua giao diện Condition

Caller nên làm việc với interface `Condition`, không phụ thuộc trực tiếp vào lớp triển khai `ConditionObject`.

```java
import java.util.concurrent.locks.Condition;

public final class ReadyGate {
    private final SimpleMutex lock = new SimpleMutex();
    private final Condition readyCondition = lock.newCondition();
    private boolean ready;

    public void awaitReady() throws InterruptedException {
        lock.lock();
        try {
            while (!ready) {
                readyCondition.await();
            }
            useReadyState();
        } finally {
            lock.unlock();
        }
    }

    public void markReady() {
        lock.lock();
        try {
            ready = true;
            readyCondition.signalAll();
        } finally {
            lock.unlock();
        }
    }

    private void useReadyState() {
        // Đọc trạng thái đã được bảo vệ bởi lock.
    }
}
```

`ready` được đọc và ghi dưới cùng mutex. `await()` nhả mutex trong khi chờ, nhờ đó `markReady()` có thể lấy khóa, cập nhật trạng thái và signal. Khi được đánh thức, waiter lấy lại mutex trước khi thoát `await()`.

### 6.1. Vì sao predicate phải nằm trong while?

Không nên dùng `if (!ready) await()`. Condition cho phép spurious wakeup; ngoài ra, waiter có thể được signal nhưng một thread khác thay đổi predicate trước khi waiter lấy lại lock. Vì vậy, sau mỗi lần thức dậy, waiter phải kiểm tra lại điều kiện:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyState();
} finally {
    lock.unlock();
}
```

Tín hiệu chỉ báo rằng trạng thái có thể đã thay đổi, không phải lời bảo đảm rằng predicate chắc chắn đúng.

## 7. Quy tắc signal và signalAll

`ConditionObject.signal()` chuyển một waiter phù hợp khỏi condition queue sang synchronization queue. `signalAll()` chuyển tất cả waiter hiện có của condition đó.

| Thao tác | Hành vi | Cách chọn |
| --- | --- | --- |
| `signal()` | Đánh thức một waiter | Một waiter có thể tiến triển sau thay đổi |
| `signalAll()` | Đánh thức mọi waiter | Nhiều waiter có thể cùng đủ điều kiện hoặc cần thoát khi đóng |

Các thao tác này yêu cầu thread gọi đang sở hữu độc quyền synchronizer. Gọi signal ngoài lock hoặc từ thread không phải owner sẽ vi phạm hợp đồng và thường ném `IllegalMonitorStateException`.

Sau khi signal, thread phát tín hiệu vẫn giữ lock. Waiter chỉ có thể tiếp tục sau khi lấy lại lock; do đó, nên cập nhật predicate trước rồi signal trong cùng critical section.

Không dùng `signal()` nếu chỉ một waiter được đánh thức có thể không thỏa predicate trong khi waiter khác đã đủ điều kiện. Trong tình huống nhiều nhóm predicate, tách nhiều condition hoặc dùng `signalAll()` tùy giao thức.

## 8. await, interruption và timeout

`Condition` cung cấp nhiều cách chờ còn áp dụng trong Java hiện đại:

| Phương thức | Ý nghĩa |
| --- | --- |
| `await()` | Chờ đến khi được signal hoặc có sự kiện kết thúc chờ; có thể ném `InterruptedException` |
| `awaitUninterruptibly()` | Tiếp tục chờ dù bị interrupt; trạng thái interrupt được duy trì theo hợp đồng API |
| `awaitNanos(long)` | Chờ tối đa thời gian tính bằng nanosecond và trả thời gian còn lại |
| `await(long, TimeUnit)` | Chờ tối đa thời hạn với đơn vị chỉ định và trả boolean cho biết được signal hay hết thời gian |

Với các biến thể có timeout, caller vẫn phải kiểm tra predicate trong `while`. Timeout chỉ kết thúc thời gian chờ; nó không tự làm predicate đúng và cũng không tự hủy tác vụ bên ngoài.

Khi `await()` ném `InterruptedException`, Condition bảo đảm thread đã reacquire synchronizer trước khi exception được truyền ra. Do đó, caller vẫn phải nhả lock trong `finally`:

```java
lock.lock();
try {
    while (!ready) {
        readyCondition.await();
    }
    useReadyState();
} finally {
    lock.unlock();
}
```

Nếu API tầng trên có thể khai báo `throws InterruptedException`, hãy truyền tiếp tín hiệu hủy. Nếu phải bắt exception, khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` rồi kết thúc hoặc xử lý theo hợp đồng tác vụ.

## 9. Điều kiện bắt buộc để custom synchronizer hỗ trợ Condition

Một custom synchronizer muốn cung cấp `ConditionObject` cần đáp ứng tất cả điều kiện sau:

1. Có chế độ độc quyền và xác định rõ owner.
2. `isHeldExclusively()` nhận diện đúng thread sở hữu.
3. `tryRelease(savedState)` có thể nhả toàn bộ trạng thái độc quyền được lưu trước khi chờ.
4. `tryAcquire(savedState)` có thể khôi phục trạng thái đó sau khi waiter được đánh thức.
5. Các thao tác cập nhật predicate và signal dùng cùng synchronizer.
6. Mọi đường đọc/ghi predicate tuân theo cùng quy tắc đồng bộ.

Nếu thiếu một điều kiện:

- `await()` có thể ném `IllegalMonitorStateException` vì thread không sở hữu lock.
- Thread chờ có thể không nhả hoàn toàn quyền độc quyền, khiến updater không bao giờ lấy được lock.
- Thread được đánh thức có thể không reacquire được state đã lưu.
- `signal()` có thể đánh thức sai nhóm hoặc không tạo tiến triển.
- Dữ liệu có thể bị race nếu predicate được đọc/ghi ngoài giao thức khóa.

Đặc biệt, synchronizer tái nhập cần xử lý đúng số lần giữ. Giả sử thread đang giữ lock ba lần, `await()` phải nhả toàn bộ ba lần để updater lấy khóa. Khi tiếp tục, nó phải lấy lại đủ ba lần. Một implementation chỉ nhả một lần sẽ giữ lock trong lúc chờ và làm sai semantics.

## 10. ConditionObject và các synchronizer chuẩn

Không phải mọi synchronizer trong JDK đều hỗ trợ condition:

| Synchronizer | Chế độ chính | Hỗ trợ Condition? | Lý do |
| --- | --- | --- | --- |
| `ReentrantLock` | Exclusive | Có | Có owner và hỗ trợ nhả/reacquire đầy đủ |
| `ReentrantReadWriteLock.WriteLock` | Exclusive | Có | Write lock là quyền độc quyền |
| `ReentrantReadWriteLock.ReadLock` | Shared | Không | `newCondition()` không được hỗ trợ |
| `Semaphore` | Shared permits | Không | Không có quyền sở hữu độc quyền theo hợp đồng Condition |
| `CountDownLatch` | Shared wait | Không | Mô hình đếm một chiều, không phải exclusive lock |

Nếu ứng dụng cần nhiều predicate chờ trên một mutex, `ReentrantLock.newCondition()` thường là lựa chọn trực tiếp. Không cần tự tạo subclass AQS chỉ để có `ConditionObject`.

## 11. LockSupport đứng ở lớp thấp hơn

`LockSupport` cung cấp các thao tác park/unpark ở mức thấp:

- `park()` tạm dừng thread hiện tại cho đến khi được unpark, interrupt hoặc có thể thức dậy không do tín hiệu rõ ràng.
- `unpark(thread)` cấp permit cho thread đích; permit có thể được dùng để làm một lần park tiếp theo không chặn. Permit không cộng dồn; nhiều lần unpark trước khi park vẫn chỉ để lại tối đa một permit.
- Các overload có blocker hoặc timeout hỗ trợ quan sát và giới hạn chờ.

`park()` cũng có thể trở về do spurious return. Nếu thread đã bị interrupt, park có thể trở về ngay và không xóa cờ interrupt. Vì vậy, code dùng trực tiếp LockSupport phải kiểm tra predicate, permit và trạng thái interrupt trong vòng lặp phù hợp.

AQS dùng cơ chế park/unpark để quản lý các thread đang chờ lấy quyền đồng bộ. `ConditionObject` phối hợp với AQS để quản lý condition wait set và chuyển waiter về sync queue.

Không nên tự ghép `park()`/`unpark()` để thay thế `Condition` nếu cần chờ predicate được bảo vệ bởi lock. `LockSupport` không tự cung cấp:

- Predicate và vòng kiểm tra trạng thái.
- Quan hệ nhả hoàn toàn/reacquire lock.
- Phân nhóm condition waiter.
- Hợp đồng owner cho signal.

Nếu dùng `LockSupport` trực tiếp, ứng dụng phải tự thiết kế giao thức trạng thái, permit, interrupt, spurious return và memory visibility. Với phần lớn ứng dụng, `Lock`, `Condition`, `BlockingQueue`, `Semaphore` hoặc synchronizer chuẩn dễ kiểm chứng hơn.

## 12. Memory visibility và happens-before

Condition không phải một cơ chế công bố dữ liệu độc lập với synchronizer. Tính nhất quán bộ nhớ đến từ giao thức lock:

- Thread cập nhật predicate khi đang giữ exclusive lock.
- Thread gọi signal khi vẫn giữ lock đó.
- Waiter được đánh thức và phải reacquire cùng synchronizer.
- Các thay đổi được thực hiện trước khi nhả lock được công bố cho thread lấy lại lock.

Không dùng một biến cờ thường được đọc/ghi ngoài lock rồi kỳ vọng `signal()` làm các truy cập đó an toàn. Nếu predicate là nhiều trường, mọi trường tham gia invariant phải được bảo vệ bởi cùng giao thức hoặc được biểu diễn bằng trạng thái immutable/atomic phù hợp.

## 13. Lỗi thường gặp khi triển khai ConditionObject

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cho synchronizer shared mode tạo condition độc quyền | Không có hợp đồng owner và full release phù hợp | Chỉ cung cấp condition cho exclusive mode |
| `isHeldExclusively()` trả true sai | Thread không sở hữu có thể await/signal | Kiểm tra owner và state chính xác |
| `tryRelease` chỉ nhả một phần state | Updater không lấy được lock khi waiter chờ | Nhả hoàn toàn saved state |
| `tryAcquire` không khôi phục saved state | Waiter trở lại với trạng thái giữ khóa sai | Reacquire đúng state đã lưu |
| Dùng `if` quanh `await()` | Spurious wakeup hoặc predicate đổi sau signal | Dùng `while` |
| Gọi signal trước khi cập nhật predicate | Waiter thức dậy nhưng điều kiện vẫn sai | Cập nhật predicate trước, signal trong cùng lock |
| Nghĩ signal chuyển quyền sở hữu lock | Waiter tiếp tục trước khi reacquire | Nhớ signal chỉ chuyển waiter sang sync queue |
| Gọi await/signal không giữ đúng synchronizer | Ném `IllegalMonitorStateException` | Giữ đúng exclusive lock |
| Dùng park/unpark như Condition | Thiếu predicate và hợp đồng lock | Dùng Condition hoặc tự xây giao thức đầy đủ chỉ khi thật cần |
| Tự viết AQS cho trường hợp đã có API chuẩn | Tăng độ phức tạp và rủi ro đồng bộ | Ưu tiên ReentrantLock và synchronizer JDK |

## 14. Khi nào nên tự xây synchronizer trên AQS?

Chỉ cân nhắc khi cần một primitive đồng bộ có semantics riêng mà các API chuẩn không thể biểu đạt rõ, ví dụ:

- Một khóa độc quyền có chính sách cấp quyền đặc thù.
- Một synchronizer kết hợp nhiều trạng thái và quy tắc acquire/release riêng.
- Một abstraction đồng bộ dùng chung trong thư viện hạ tầng và có thể kiểm thử concurrency chuyên sâu.

Trước khi tự xây, hãy xem xét `ReentrantLock`, `ReentrantReadWriteLock`, `Semaphore`, `CountDownLatch`, `CyclicBarrier`, `Phaser` và `BlockingQueue`. AQS giúp tái sử dụng hàng đợi chờ và cơ chế acquire/release, nhưng không tự chứng minh thuật toán của subclass là đúng.

Với custom synchronizer, cần kiểm tra các tình huống tranh chấp, interruption, timeout, reentrancy nếu có, fairness nếu cam kết, serialization nếu hỗ trợ và memory visibility. Các kiểm thử concurrency nên tập trung vào invariant và khả năng tiến triển, không chỉ kiểm tra một lần chạy tuần tự.

## 15. Bài tập tự kiểm tra

### Bài 1: ConditionObject hỗ trợ chế độ nào?

Một custom AQS synchronizer chỉ triển khai shared acquire/release. Có thể dùng `ConditionObject` để chờ như một exclusive lock không?

**Đáp án:** Không. ConditionObject dựa trên exclusive ownership, full release và reacquire của synchronizer. Shared mode không đáp ứng hợp đồng đó.

### Bài 2: isHeldExclusively

Vì sao `isHeldExclusively()` phải nhận diện đúng thread hiện tại?

**Đáp án:** `await`, `signal` và `signalAll` chỉ hợp lệ khi thread gọi đang sở hữu synchronizer. Kiểm tra owner sai có thể cho phép thread không giữ khóa thao tác trên condition.

### Bài 3: Full release

Một lock tái nhập đang được giữ ba lần. Khi gọi `await()`, synchronizer cần làm gì?

**Đáp án:** Lưu trạng thái ba lần giữ, nhả toàn bộ quyền độc quyền để thread khác có thể cập nhật predicate, rồi reacquire và khôi phục đủ ba lần trước khi await trả về.

### Bài 4: signal có trao khóa ngay không?

Thread A gọi signal trong khi giữ lock. Thread B đang chờ condition có thể lập tức chạy trong critical section không?

**Đáp án:** Không. B được chuyển sang synchronization queue và phải chờ lấy lại lock sau khi A nhả.

### Bài 5: Vì sao cần while?

Thread được signal, nhưng khi reacquire lock thì predicate đã sai. Cách xử lý?

**Đáp án:** Kiểm tra lại trong while và tiếp tục await nếu predicate chưa thỏa. Signal không phải bảo đảm predicate đúng tại thời điểm waiter chạy.

### Bài 6: Condition và LockSupport

Vì sao không thay `Condition.await()` bằng `LockSupport.park()` trong một vùng khóa?

**Đáp án:** park không tự nhả lock, không quản lý condition wait set và không reacquire synchronizer. Nếu vẫn giữ lock khi park, updater có thể không lấy được khóa để đổi predicate và unpark.

### Bài 7: Synchronizer chuẩn

Vì sao `ReentrantLock` có condition còn `Semaphore` không có?

**Đáp án:** ReentrantLock có quyền sở hữu độc quyền và hỗ trợ nhả/reacquire đầy đủ. Semaphore chủ yếu quản lý permit shared, không cung cấp exclusive ownership contract cho ConditionObject.

### Bài 8: Khi nào không nên tự viết AQS?

Ứng dụng chỉ cần mutex tái nhập và hai condition. Nên bắt đầu từ đâu?

**Đáp án:** Dùng `ReentrantLock` và gọi `newCondition()` hai lần. Chỉ viết AQS khi có semantics đồng bộ riêng mà API chuẩn không đáp ứng.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): framework xây dựng synchronizer và ConditionObject.
- [Java SE 25 API — AbstractQueuedSynchronizer.ConditionObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.ConditionObject.html): hợp đồng condition của AQS.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeout và interruption.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark ở mức thấp.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): synchronizer độc quyền có hỗ trợ Condition dùng trực tiếp.

**Ghi nhớ:** ConditionObject chỉ phù hợp với synchronizer độc quyền có thể xác định owner, nhả hoàn toàn trạng thái khi await và reacquire đúng trạng thái trước khi trả về. Signal chuyển waiter về synchronization queue chứ không trao lock ngay. Trong ứng dụng thông thường, ưu tiên Condition qua ReentrantLock; chỉ tự xây AQS khi thật sự cần một primitive đồng bộ riêng.
