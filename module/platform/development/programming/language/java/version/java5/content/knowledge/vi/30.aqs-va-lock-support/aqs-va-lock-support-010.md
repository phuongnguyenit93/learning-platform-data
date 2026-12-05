# Ranh giới giữa sử dụng công cụ có sẵn và tự xây bộ đồng bộ

Java cung cấp sẵn nhiều công cụ phối hợp thread trong `java.util.concurrent` và `java.util.concurrent.locks`. Trong phần lớn ứng dụng, nên bắt đầu bằng các API này: `ReentrantLock` cho vùng độc quyền, `Semaphore` để giới hạn số hoạt động đồng thời, `CountDownLatch` để chờ một nhóm công việc, `BlockingQueue` để chuyển dữ liệu giữa producer và consumer, hoặc `CompletableFuture` để kết hợp kết quả bất đồng bộ.

`AbstractQueuedSynchronizer` (AQS) và `LockSupport` là nền tảng mức thấp để xây dựng synchronizer. Chúng phù hợp khi cần tạo một primitive đồng bộ có hợp đồng riêng, có thể tái sử dụng và không thể biểu diễn rõ ràng bằng API chuẩn. Chúng không phải lựa chọn mặc định cho mọi logic đa luồng.

Ranh giới cần xác định là: **bài toán đang cần một công cụ phối hợp đã có, hay thực sự cần định nghĩa một primitive đồng bộ mới?** Quyết định đúng giúp giảm lỗi race condition, deadlock, starvation, lost wakeup và chi phí bảo trì.

## 1. Bắt đầu từ semantics của bài toán

Trước khi chọn API, hãy diễn đạt yêu cầu bằng hành vi quan sát được:

- Chỉ một thread được vào vùng cập nhật tại một thời điểm?
- Nhiều reader có thể chạy đồng thời nhưng writer phải độc quyền?
- Chỉ cho phép tối đa N hoạt động cùng lúc?
- Một thread phải chờ cho đến khi N sự kiện hoàn tất?
- Nhiều worker phải gặp nhau ở cuối mỗi phase?
- Producer cần chờ khi queue đầy, consumer cần chờ khi queue rỗng?
- Nhiều tác vụ bất đồng bộ cần kết hợp kết quả hoặc xử lý lỗi?

Sau đó chọn abstraction có semantics khớp với yêu cầu. Không bắt đầu bằng câu hỏi “làm sao dùng AQS?” khi bài toán chỉ là giới hạn số request hoặc đợi một batch.

## 2. Ma trận chọn API chuẩn

| Yêu cầu | API nên xem xét | Vì sao phù hợp |
| --- | --- | --- |
| Bảo vệ critical section độc quyền, cần tái nhập | `synchronized` hoặc `ReentrantLock` | Có cơ chế ownership và memory visibility được định nghĩa |
| Cần chờ lấy lock có interrupt hoặc timeout | `ReentrantLock` | Có `lockInterruptibly()` và timed `tryLock()` |
| Nhiều reader, một writer | `ReentrantReadWriteLock` | Read lock chia sẻ, write lock độc quyền |
| Đọc optimistic cho dữ liệu phù hợp, không cần tái nhập | `StampedLock` | Có optimistic read và stamp-based validation |
| Giới hạn tối đa N thao tác đồng thời | `Semaphore` | Permit được acquire/release nhiều lần |
| Chờ N sự kiện hoàn tất một lần | `CountDownLatch` | Bộ đếm giảm về 0 và mở waiter |
| Đồng bộ nhóm thread qua nhiều vòng | `CyclicBarrier` hoặc `Phaser` | Hỗ trợ rendezvous hoặc nhiều phase |
| Producer-consumer và backpressure | `BlockingQueue` | Đã xử lý queue thread-safe và thao tác chờ |
| Chia sẻ một giá trị hoặc bộ đếm | `AtomicBoolean`, `AtomicInteger`, `AtomicLong`, `AtomicReference` | Cập nhật nguyên tử trên một giá trị/reference |
| Bộ đếm metrics có contention cao | `LongAdder` | Tối ưu cho cập nhật cộng dồn, không dùng làm quota chính xác |
| Kết hợp kết quả bất đồng bộ | `Future`, `CompletableFuture` | Biểu diễn completion, kết quả và exception |

Các API trên vẫn là thành phần chuẩn trong Java hiện đại. Một số API được bổ sung sau Java 5: `Phaser` từ Java 7; `StampedLock`, `CompletableFuture` và `LongAdder` từ Java 8. Nếu phải hỗ trợ JDK cũ hơn, cần kiểm tra baseline biên dịch và chọn API có sẵn ở phiên bản thấp nhất được hỗ trợ.

### 2.1. Ví dụ: giới hạn số request

Yêu cầu: một dịch vụ chỉ cho phép tối đa 20 request cùng lúc truy cập tài nguyên đắt tiền. Đây là bài toán permit, không cần tự viết queue và state machine:

```java
import java.util.concurrent.Semaphore;

public final class LimitedService {
    private final Semaphore permits = new Semaphore(20);

    public Result handle(Request request) throws InterruptedException {
        permits.acquire();
        try {
            return accessResource(request);
        } finally {
            permits.release();
        }
    }

    private Result accessResource(Request request) {
        // Thực hiện công việc cần giới hạn concurrency.
        return new Result();
    }
}
```

`Semaphore` đã cung cấp permit, chờ, interrupt và các overload timeout. Tự xây một synchronizer chỉ để đếm 20 permit sẽ phải giải quyết lại các vấn đề mà API chuẩn đã xử lý.

### 2.2. Ví dụ: đợi tất cả task kết thúc

Nếu thread điều phối cần chờ một nhóm task hoàn tất một lần, `CountDownLatch` thể hiện ý định trực tiếp:

```java
CountDownLatch done = new CountDownLatch(taskCount);

for (Task task : tasks) {
    executor.execute(() -> {
        try {
            task.run();
        } finally {
            done.countDown();
        }
    });
}

if (!done.await(30, TimeUnit.SECONDS)) {
    cancelOutstandingTasks();
}
```

Ví dụ dùng lambda nên cú pháp này yêu cầu Java 8+; `CountDownLatch` và `ExecutorService` đã có từ Java 5. Nếu baseline dự án là JDK 5, có thể viết phần submit bằng anonymous `Runnable` mà vẫn giữ nguyên semantics phối hợp.

Trong code thực tế, cần tính cả task bị từ chối hoặc bị hủy trước khi chạy; latch chỉ đếm tín hiệu và không tự thu thập kết quả. Tuy vậy, không cần subclass AQS để có semantics đếm giảm về 0 một lần.

## 3. Khi nào nên dùng synchronized hoặc Lock?

Nếu yêu cầu chỉ là bảo vệ một vùng code và công bố dữ liệu giữa các thread, `synchronized` thường là lựa chọn ngắn gọn:

```java
private final Object lock = new Object();
private int balance;

public void deposit(int amount) {
    synchronized (lock) {
        balance += amount;
    }
}
```

Dùng `ReentrantLock` khi cần khả năng mà monitor entry không cung cấp trực tiếp, chẳng hạn:

- Chờ lấy lock có thể interrupt bằng `lockInterruptibly()`.
- Thử lấy lock không chờ hoặc có timeout.
- Chọn fairness.
- Tạo nhiều `Condition` riêng cho một lock.

```java
private final ReentrantLock lock = new ReentrantLock();

public boolean tryUpdate() throws InterruptedException {
    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        return false;
    }
    try {
        updateState();
        return true;
    } finally {
        lock.unlock();
    }
}
```

Không chuyển sang AQS chỉ vì cần một lock. `ReentrantLock` đã là synchronizer được xây trên nền AQS và cung cấp hợp đồng ownership, reentrancy, interruption, timeout cùng Condition.

## 4. AQS là framework để xây primitive đồng bộ

`AbstractQueuedSynchronizer` là lớp công khai trong `java.util.concurrent.locks`, được đưa vào từ Java 5. AQS cung cấp phần khung:

- Một state kiểu `int`, được truy cập qua `getState()`, `setState()` và `compareAndSetState()`.
- Các đường acquire/release ở chế độ exclusive và shared.
- Hàng đợi thread chờ khi không lấy được quyền ngay.
- Hỗ trợ cancellation, interruption và timeout trong các dạng acquire tương ứng.
- `ConditionObject` cho synchronizer độc quyền có triển khai đúng hợp đồng.
- Cơ chế phối hợp park/unpark qua `LockSupport`.

Lớp con phải định nghĩa ý nghĩa state và điều kiện chuyển trạng thái thông qua các hook như `tryAcquire`, `tryRelease`, `tryAcquireShared` và `tryReleaseShared`.

### 4.1. AQS không tự quyết định state có nghĩa gì

Ví dụ, state `0` và `1` có thể biểu diễn mutex rảnh/đang giữ; với semaphore, state có thể là số permit còn lại; với latch, state có thể là số tín hiệu chưa nhận. Đây là quy ước do synchronizer thiết kế.

Trước khi viết subclass, phải mô tả invariant:

- State hợp lệ gồm những giá trị nào?
- Thread nào có quyền thay đổi state?
- Điều kiện acquire chính xác là gì?
- Điều kiện release nào làm waiter có thể tiến lên?
- Có reentrancy hay không?
- Shared acquire có thể cấp quyền cho bao nhiêu waiter?

Nếu không thể viết các quy tắc này thành điều kiện rõ ràng, chưa nên bắt đầu implementation.

### 4.2. Exclusive và shared

| Chế độ | Hợp đồng | Ví dụ |
| --- | --- | --- |
| Exclusive | Một thread giữ quyền tại một thời điểm | Mutex, write lock |
| Shared | Nhiều thread có thể cùng được cấp quyền khi state cho phép | Semaphore có nhiều permit, read lock |

Một synchronizer có thể chỉ cần một chế độ. Không cần triển khai shared hook nếu API không có semantics chia sẻ; cũng không nên cố dùng exclusive mode để mô phỏng một semaphore nếu API chuẩn đã có sẵn.

## 5. Dấu hiệu thực sự cần custom synchronizer

Chỉ nên cân nhắc subclass AQS khi đồng thời có các điều kiện:

1. Bài toán cần một primitive đồng bộ có hợp đồng riêng, có thể dùng lại ở nhiều nơi.
2. Các API chuẩn như Lock, Semaphore, latch, barrier, phaser, queue và atomic không diễn đạt đúng semantics đó.
3. State machine có thể được mô tả rõ bằng invariant và phép chuyển trạng thái nguyên tử.
4. Có thể xác định đầy đủ cách xử lý waiter, cancellation, interruption, timeout và fairness.
5. Có năng lực kiểm thử cạnh tranh và duy trì implementation khi JDK hoặc yêu cầu ứng dụng thay đổi.

Ví dụ có thể cần custom synchronizer: một primitive có state machine chuyên biệt gồm nhiều trạng thái quyền truy cập và quy tắc cấp quyền riêng, không thể mô hình hóa sạch bằng một lock cộng với semaphore hoặc queue. Ngay cả trong trường hợp đó, trước tiên hãy thử tổ hợp các API chuẩn; chỉ chuyển sang AQS nếu tổ hợp làm hợp đồng khó hiểu hoặc không thể bảo đảm invariant.

### 5.1. Không dùng AQS cho business state machine thông thường

Một đơn hàng có trạng thái `NEW`, `PAID`, `SHIPPED`, `CANCELLED` không tự động cần AQS. Nếu đây là chuyển trạng thái nghiệp vụ, hãy dùng mô hình domain, transaction hoặc compare-and-set ở tầng lưu trữ phù hợp. AQS điều phối quyền truy cập thread trong một JVM; nó không thay thế transaction database, optimistic locking ở database hoặc phối hợp nhiều process.

Tương tự, không dùng AQS để:

- Tạo một task scheduler khi `ScheduledExecutorService` đáp ứng yêu cầu.
- Xây queue khi `BlockingQueue` đã có semantics phù hợp.
- Đợi kết quả của một task khi `Future` hoặc `CompletableFuture` đã đủ.
- Thay thế rate limiter phân tán bằng state trong một JVM.

## 6. Những trách nhiệm custom AQS phải tự giải quyết

Subclass AQS không chỉ là viết một phép CAS. Một synchronizer có thể dùng trong production cần xác định và kiểm chứng nhiều khía cạnh.

| Trách nhiệm | Câu hỏi cần trả lời |
| --- | --- |
| State invariant | State nào hợp lệ? Có thể overflow không? |
| Ownership | Ai được release? Có reentrant không? |
| Acquire | CAS thất bại thì retry hay enqueue? |
| Release | Khi nào state được giải phóng hoàn toàn? |
| Shared propagation | Một release có thể mở bao nhiêu waiter? |
| Fairness | Thread mới có được barging không? |
| Interruption | Waiter bị interrupt thì rời queue ra sao? |
| Timeout | Hết hạn thì cancellation được xử lý thế nào? |
| Condition | Predicate nào được chờ và lock được release/reacquire ra sao? |
| Memory visibility | Dữ liệu trước release được công bố cho acquire thế nào? |
| Diagnostics | Có thể quan sát owner, waiter và contention bằng cách nào? |

Đặc biệt, waiter được unpark không đồng nghĩa đã được cấp quyền. Nó phải thử acquire lại; state transition mới là nguồn xác định quyền. Không đặt side effect nghiệp vụ vào hook có thể bị gọi lại nhiều lần.

### 6.1. Ví dụ một state machine exclusive tối giản

Đoạn sau chỉ minh họa ranh giới trách nhiệm của lớp con. Nó là mutex học tập, không phải implementation thay thế `ReentrantLock`:

```java
final class BasicMutex extends AbstractQueuedSynchronizer {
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

    @Override
    protected boolean isHeldExclusively() {
        return getState() == 1
                && getExclusiveOwnerThread() == Thread.currentThread();
    }
}
```

Ví dụ này chỉ có state `0/1`, không reentrant và không có chính sách fairness riêng. Nó chưa phải `Lock` hoàn chỉnh và không nên được dùng như một thư viện đồng bộ production. Nếu cần lock độc quyền trong ứng dụng, dùng `ReentrantLock`.

## 7. Ranh giới của LockSupport

`LockSupport` cung cấp primitive park/unpark mức thấp. Mỗi thread có tối đa một permit:

- `unpark(thread)` trước `park()` vẫn để lại permit cho lần park tiếp theo.
- `park()` có thể trả về do permit, interrupt hoặc spurious return.
- Nhiều lần `unpark()` không tạo thành một bộ đếm permit.
- `unpark()` chỉ giúp thread chạy tiếp; nó không cấp ownership của lock hay chứng minh predicate nghiệp vụ đã đúng.

Khi dùng trực tiếp, code phải có predicate được công bố an toàn và vòng lặp kiểm tra:

```java
while (!ready) {
    LockSupport.park(this);
    if (Thread.currentThread().isInterrupted()) {
        return;
    }
}
useResource();
```

Đoạn trên chỉ thể hiện cấu trúc cần có. Một implementation thật còn phải quản lý đăng ký waiter, nhiều thread chờ, cancellation, timeout, race giữa registration và unpark, cũng như cách dọn trạng thái waiter khi thread rời cuộc chờ.

### 7.1. Khi nào không nên dùng LockSupport trực tiếp?

Không dùng trực tiếp chỉ để:

- Thay `Thread.sleep()` cho một khoảng thời gian.
- Tạo một mutex đơn giản.
- Đánh thức một thread mà không có predicate.
- Tạo queue hoặc semaphore từ đầu.
- Né tránh việc chọn API `Lock`, `Condition`, `BlockingQueue` hoặc `CountDownLatch`.

Nếu cần một custom synchronizer có queue, AQS thường là điểm mở rộng phù hợp hơn so với tự quản lý danh sách waiter và park/unpark. Nếu chỉ cần ứng dụng phối hợp thread, API mức cao thường an toàn và dễ bảo trì hơn cả hai lựa chọn mức thấp.

## 8. Các API nội bộ của JDK không phải nền tảng ứng dụng

AQS và LockSupport là API công khai được tài liệu hóa. Chi tiết implementation bên trong JDK có thể thay đổi theo phiên bản. Ứng dụng nên dựa vào hợp đồng công khai, không phụ thuộc vào:

- Tên node hoặc cấu trúc hàng đợi nội bộ.
- Cách JDK bố trí field hoặc bit trong state của một implementation cụ thể.
- Các package nội bộ như `sun.*` hoặc `jdk.internal.*`.
- Cơ chế nội bộ không được Java SE API công khai cam kết.

Không gọi trực tiếp internal `Unsafe` hoặc sao chép implementation của một lớp JDK rồi phụ thuộc vào chi tiết private. Nếu cần hành vi của `ReentrantLock`, `Semaphore` hay `CountDownLatch`, hãy dùng chính API đó.

## 9. Kiểm thử và vận hành custom synchronizer

Nếu custom synchronizer thật sự cần thiết, kiểm tra theo các tình huống đồng thời thay vì chỉ kiểm tra đường chạy đơn thread:

- Nhiều thread cùng tranh acquire và release.
- Thread bị interrupt trước khi acquire, trong khi chờ và sau khi acquire.
- Timeout xảy ra gần thời điểm release.
- Thread bị hủy khi đang xếp hàng.
- Release xảy ra trước khi waiter park.
- Shared waiter được đánh thức theo số quyền còn lại.
- Exception trong critical section không làm rò ownership.
- Fairness hoặc barging đúng với hợp đồng đã chọn.
- Không có lost wakeup, deadlock hoặc state âm/vượt giới hạn.
- Memory visibility được xác nhận bằng stress test và hợp đồng happens-before.

Stress test hữu ích nhưng không chứng minh tuyệt đối không có race. Cần giữ implementation nhỏ, có invariant viết thành tài liệu, review bởi người hiểu concurrency và dùng công cụ kiểm thử chuyên biệt khi rủi ro đủ cao.

### 9.1. Metrics và chẩn đoán

Đo thời gian chờ acquire, thời gian giữ lock, số lần timeout, số waiter, số lần retry CAS và tỷ lệ cancellation. Chỉ thu thập thông tin chẩn đoán qua API công khai; tránh dùng snapshot queue như điều kiện quyết định tính đúng vì trạng thái có thể đổi ngay sau khi đọc.

Nếu contention cao, trước khi thay synchronizer hãy xem có thể:

- Giảm thời gian critical section.
- Giảm phạm vi dữ liệu dùng chung.
- Dùng immutable snapshot để reader không cần khóa lâu.
- Chuyển giao tiếp producer-consumer sang `BlockingQueue`.
- Dùng `LongAdder` cho metrics thay vì một atomic counter nóng.
- Chia nhỏ tài nguyên hoặc dùng partition để giảm tranh chấp.

## 10. Quy trình ra quyết định

Có thể dùng quy trình ngắn sau trong review thiết kế:

1. **Mô tả invariant:** điều gì phải đúng khi nhiều thread cùng chạy?
2. **Chọn semantics:** exclusive, shared, permit, one-shot signal, barrier, queue hay async result?
3. **Đối chiếu API chuẩn:** tìm abstraction có hợp đồng khớp nhất.
4. **Đo workload:** xác định contention và latency trước khi tối ưu.
5. **Chỉ mở rộng mức thấp khi cần:** nếu API chuẩn không đáp ứng, viết state machine và invariant trước khi subclass AQS.
6. **Dùng LockSupport trực tiếp ở mức cuối:** chỉ khi cần kiểm soát park/unpark và có thể kiểm chứng toàn bộ giao thức waiter.
7. **Kiểm thử và quan sát:** stress các race, interrupt, timeout, cancellation và memory visibility.

## 11. Bảng quyết định nhanh

| Nếu yêu cầu là... | Chọn trước |
| --- | --- |
| Bảo vệ một đoạn cập nhật | `synchronized` hoặc `ReentrantLock` |
| Nhiều reader, một writer | `ReentrantReadWriteLock` |
| Giới hạn concurrency | `Semaphore` |
| Đợi một nhóm task hoàn tất | `CountDownLatch` hoặc `Future` |
| Nhiều phase đồng bộ | `CyclicBarrier` hoặc `Phaser` |
| Trao đổi dữ liệu có backpressure | `BlockingQueue` |
| Cập nhật một giá trị | Atomic classes |
| Kết hợp stage bất đồng bộ | `CompletableFuture` |
| Primitive đồng bộ mới với state machine riêng | Subclass AQS sau khi loại trừ API chuẩn |
| Cơ chế waiter/parking rất đặc thù | `LockSupport` trực tiếp, chỉ khi đã thiết kế và kiểm chứng đầy đủ |

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chọn AQS trước khi mô tả invariant | Custom code phức tạp nhưng semantics không rõ | Bắt đầu từ hành vi và state machine |
| Tự viết semaphore hoặc latch phổ biến | Tái tạo lỗi mà API chuẩn đã xử lý | Dùng `Semaphore` hoặc `CountDownLatch` |
| Dùng AQS cho trạng thái nghiệp vụ | Trộn coordination thread với transaction/domain state | Dùng domain model và transaction phù hợp |
| Nghĩ AQS tự bảo đảm fairness | Lớp con quyết định chính sách và có thể cho barging | Định nghĩa fairness trong hợp đồng |
| Nghĩ unpark nghĩa là đã acquire | Waiter vẫn phải kiểm tra state | Chỉ công nhận acquire khi state transition thành công |
| Dùng park mà không có predicate | Spurious return hoặc interrupt làm code chạy sai | Kiểm tra predicate trong vòng lặp |
| Dùng LockSupport như bộ đếm tín hiệu | Permit chỉ có tối đa một | Dùng semaphore, latch hoặc queue |
| Phụ thuộc package nội bộ JDK | Code dễ hỏng khi đổi JDK | Chỉ dùng Java SE API công khai |
| Bỏ qua cancellation và timeout | Waiter có thể bị kẹt hoặc rò node | Định nghĩa lifecycle cho waiter |
| Chỉ test một thread | Không phát hiện race và deadlock | Stress test nhiều thread và các điểm tranh chấp |
| Tối ưu trước khi đo | Tăng độ phức tạp mà không cải thiện workload | Đo contention, latency và critical section |

## 13. Bài tập thực hành

### Bài 1 — Giới hạn request

Một service cần tối đa 12 request cùng lúc. Có nên tự subclass AQS để đếm permit?

**Đáp án:** không phải lựa chọn đầu tiên. `Semaphore(12)` đã có acquire/release, interrupt và timeout. Chỉ viết custom synchronizer nếu semantics có thêm quy tắc cấp quyền mà Semaphore không biểu diễn được.

### Bài 2 — Chờ batch

Một thread cần chờ 8 worker hoàn tất một lần. API nào thể hiện trực tiếp yêu cầu?

**Đáp án:** `CountDownLatch(8)`. Mỗi worker báo hoàn tất đúng một lần; nếu cần kết quả hoặc exception, kết hợp `Future` hay cấu trúc lưu kết quả riêng.

### Bài 3 — Nhiều reader

Một cache được đọc rất nhiều, ghi ít. Có nên tự viết shared synchronizer bằng AQS?

**Đáp án:** trước tiên thử `ReentrantReadWriteLock` và đo workload. Chỉ cân nhắc custom AQS khi cần semantics chia sẻ đặc biệt mà read-write lock không đáp ứng.

### Bài 4 — Unpark trước park

Thread A gọi `unpark(B)` trước khi B gọi `park()`. Có thể mất tín hiệu không?

**Đáp án:** permit được giữ lại cho thread B; lần park tiếp theo có thể trả về ngay. Nhưng permit chỉ có tối đa một và không thay thế predicate nghiệp vụ.

### Bài 5 — Khi nào dùng LockSupport trực tiếp?

Ứng dụng chỉ cần một thread chờ một điều kiện boolean. Có cần tự dùng park/unpark không?

**Đáp án:** thường không. Dùng lock/condition hoặc một abstraction chuẩn phù hợp. LockSupport trực tiếp chỉ hợp lý khi đang xây primitive mức thấp và quản lý đầy đủ waiter, predicate, interruption, timeout và cancellation.

### Bài 6 — AQS và transaction

Hai process trên hai máy cần bảo đảm chỉ một process cập nhật cùng bản ghi database tại một thời điểm. AQS có giải quyết được không?

**Đáp án:** không. AQS chỉ phối hợp thread trong JVM. Dùng transaction, optimistic/pessimistic locking hoặc cơ chế distributed coordination phù hợp ở tầng lưu trữ/hệ thống.

### Bài 7 — Dùng package nội bộ

Một implementation đọc `jdk.internal.*` để truy cập state của lock JDK nhằm tăng tốc. Đây có phải nền tảng ổn định cho ứng dụng không?

**Đáp án:** không. Package nội bộ không phải hợp đồng Java SE công khai. Dùng API chuẩn và chỉ dựa vào semantics được tài liệu hóa.

## Ghi nhớ

- Chọn công cụ theo semantics: lock, read-write lock, permit, latch, barrier, queue, atomic hay async result.
- API chuẩn là lựa chọn đầu tiên; AQS dành cho primitive đồng bộ mới có state machine và hợp đồng riêng.
- AQS cung cấp khung acquire/release và hàng đợi; lớp con vẫn phải định nghĩa invariant, ownership, fairness, cancellation, timeout và memory visibility.
- LockSupport là primitive park/unpark mức thấp; unpark không cấp ownership và park có thể trả về giả hoặc do interrupt.
- Chỉ dùng LockSupport trực tiếp khi có thể chứng minh predicate, waiter registration, lost-wakeup handling và lifecycle.
- AQS/LockSupport điều phối thread trong JVM; chúng không thay thế transaction database hoặc distributed coordination.
- Dựa vào Java SE API công khai, không phụ thuộc `sun.*`, `jdk.internal.*` hay chi tiết private của JDK.
- Đo contention và latency trước khi tự tối ưu; custom synchronizer cần stress test, review và bảo trì dài hạn.
