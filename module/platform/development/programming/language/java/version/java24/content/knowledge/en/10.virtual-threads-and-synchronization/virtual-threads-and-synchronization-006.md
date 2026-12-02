# Đánh giá lại lựa chọn `synchronized` và `ReentrantLock` theo nhu cầu khóa

## 1. Mục tiêu và thay đổi từ Java 24

Trong ứng dụng xử lý nhiều yêu cầu, lập trình viên thường phải bảo vệ một đối tượng chia sẻ: số dư tài khoản, hàng đợi công việc, bộ nhớ đệm hoặc một trạng thái được cập nhật đồng thời. Java có hai công cụ quen thuộc:

- **`synchronized`**: khóa monitor gắn với một đối tượng; cú pháp gọn, tự giải phóng khóa khi thoát vùng đồng bộ.
- **`ReentrantLock`**: khóa tường minh thuộc `java.util.concurrent.locks`; hỗ trợ thử khóa không chờ, đợi có thời hạn, đợi có thể hủy qua interrupt, các `Condition` độc lập và tùy chọn fairness.

Trước Java 24, một lời khuyên phổ biến khi dùng **virtual threads** là thay những vùng `synchronized` có blocking I/O kéo dài bằng `ReentrantLock` để giảm **carrier-thread pinning**. Lời khuyên đó có lý do trong **JDK 21–23**, nhưng cần được cập nhật.

**JEP 491 — Synchronize Virtual Threads without Pinning được tích hợp trong JDK 24.** Kể từ đây, virtual thread có thể sử dụng monitor, chờ lấy monitor và thực hiện các thao tác blocking thông thường khi đang giữ monitor mà không bị pin **chỉ vì `synchronized`**. `Object.wait()` cũng được xử lý để có thể unmount khi chờ. Vì vậy, khi ứng dụng chạy **JDK 24+**, không nên chuyển hàng loạt `synchronized` sang `ReentrantLock` *chỉ để tránh pinning do monitor*.

| Mốc JDK | Ý nghĩa đối với quyết định khóa |
| --- | --- |
| **JDK 21–23** | Virtual threads đã có; monitor khi blocking có thể giữ carrier. Khi không thể nâng JDK, `ReentrantLock` là một phương án giảm pinning trong các điểm thường xuyên blocking. |
| **JDK 24** | [JEP 491](https://openjdk.org/jeps/491) tích hợp: thay đổi cách HotSpot xử lý monitor trong virtual threads. Có thể chọn `synchronized` hay `ReentrantLock` dựa vào **yêu cầu khóa**, không dựa vào lời khuyên pinning đã lỗi thời. |
| **JDK 25 LTS, 26–27** | Cải tiến JEP 491 tiếp tục được áp dụng. `ReentrantLock` vẫn có lợi ích riêng, còn `synchronized` vẫn là cách bảo vệ trạng thái hợp lệ và thường đơn giản hơn. |

**Mốc cập nhật: 29/11/2026.** Bài thuộc module `JAVA_VERSION_JAVA24`, song các lựa chọn thực hành hướng đến JDK còn được sử dụng hiện nay, đặc biệt **JDK 25 LTS**. Bản Java 24 là non-LTS nên với triển khai dài hạn cần kiểm tra chính sách hỗ trợ của nhà cung cấp. Đây là **thay đổi triển khai JVM**, không phải một cú pháp Java SE mới hay API preview; **không cần `--enable-preview`** để sử dụng `synchronized`, virtual threads hoặc `ReentrantLock` trên JDK 24+.

### Sau bài học, bạn có thể

1. Giải thích **monitor contention**, **carrier pinning**, **unmounting** và những gì JEP 491 đã xử lý.
2. Chọn `synchronized` cho khóa phạm vi ngắn, `ReentrantLock` khi cần timeout/interrupt/fairness/Condition.
3. Viết mã khóa tường minh có `try/finally`, bảo đảm không bỏ quên `unlock()`.
4. Tách biệt **pinning** với **lock contention**, **long critical section** và **resource saturation**.
5. Kiểm thử, quan sát bằng JFR/thread dump và xây dựng kế hoạch nâng cấp mà không phá vỡ tính đúng.

## 2. Pinning không đồng nghĩa với cạnh tranh khóa

**Virtual thread** là một `Thread` do Java runtime lập lịch. Khi chạy, nó được **mount** lên một platform thread gọi là **carrier**. Trong nhiều thao tác blocking được JDK hỗ trợ, virtual thread có thể **unmount** và giải phóng carrier để chạy virtual thread khác.

**Pinning** xảy ra nếu virtual thread phải chặn nhưng không thể unmount, nên carrier vẫn bị giữ. Trên JDK 21–23, virtual thread đang giữ monitor của `synchronized` có thể bị pin khi thực hiện blocking; JDK 24+ giải quyết nguyên nhân này bằng JEP 491. Tuy vậy, pinning vẫn có thể xuất hiện ở tình huống khác, chẳng hạn **native/JNI/foreign calls**, một số đường thực thi trong **class loading/class initialization** hoặc khi stack có native/VM frame không thể unmount. JEP 491 **không cam kết loại bỏ mọi pinning**.

**Lock contention** lại là việc nhiều thread cạnh tranh **cùng một quyền sở hữu khóa**. Sau JEP 491, virtual thread đợi monitor có thể không chiếm carrier, nhưng vẫn phải **đợi thread giữ monitor nhả khóa**. Vì vậy ứng dụng vẫn có thể chậm nếu một thread giữ khóa quá lâu.

```mermaid
flowchart TD
    A["Virtual thread chuẩn bị chờ"] --> B{"Vì sao phải chờ?"}
    B -->|"Đợi monitor/ReentrantLock"| C["Contended lock"]
    C --> D["JDK 24+: có thể unmount<br/>nhưng vẫn đợi khóa"]
    B -->|"Native/foreign call có frame không unmount"| E["Có thể pin carrier"]
    B -->|"Blocking I/O do JDK hỗ trợ"| F["Thường có thể unmount"]
    D --> G["Tối ưu thời gian giữ khóa, thiết kế dữ liệu"]
    E --> H["Đo JFR, kiểm tra native/class init"]
    F --> I["Giới hạn tài nguyên bằng cơ chế thích hợp"]
```

**Ví dụ:** Một monitor bảo vệ cập nhật counter trong vài nanosecond là rất khác monitor bao quanh việc gọi HTTP mất 500 ms. Trên JDK 24+, HTTP có thể không pin carrier chỉ vì monitor, nhưng yêu cầu khác dùng **cùng monitor** vẫn phải đợi khoảng 500 ms. Thay bằng `ReentrantLock` mà vẫn giữ khóa suốt HTTP call **không loại bỏ tính tuần tự đó**.

## 3. Bảng chọn `synchronized` hay `ReentrantLock`

| Nhu cầu | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Bảo vệ vài trường/collection và bất biến lớp | **Ưu tiên** khi không cần điều khiển nâng cao | Dùng được nhưng nhiều mã quản lý hơn |
| Tự nhả khóa khi ra khỏi block/method | **Có**, kể cả khi ném exception | **Không tự nhả**; bắt buộc `unlock()` trong `finally` |
| Cùng thread vào khóa nhiều lần | **Có** (reentrant) | **Có** (reentrant), theo số lần `lock()`/`unlock()` |
| Chờ khóa có thể bị interrupt | Lúc **đang chờ vào `synchronized`**: không | `lockInterruptibly()` hỗ trợ |
| Thử lấy khóa ngay, có nhánh dự phòng | Không có primitive `tryLock` của monitor | `tryLock()` trả về `boolean` |
| Thời hạn lấy khóa | Không có timed monitor-enter | `tryLock(time, unit)` |
| Chính sách fairness khi cấp khóa | Không cấu hình được | `new ReentrantLock(true)` ưu tiên thread chờ lâu dưới cạnh tranh, có chi phí |
| Nhiều hàng đợi điều kiện độc lập | `wait/notify/notifyAll` trên một monitor | `newCondition()` tạo các điều kiện riêng |
| Ghi nhận queue/owner phục vụ chẩn đoán | Dùng thread dump/JFR monitor events | Có `isLocked()`, `getQueueLength()`, `getHoldCount()`… (chỉ dùng quan sát) |
| Có thể gây deadlock, contention, critical section dài | **Có** | **Có** |
| Pinning do monitor trên JDK 24+ | **JEP 491 đã giải quyết** | Không có lợi thế đặc biệt chỉ vì pinning này |

**Quy tắc chọn:** Nếu chỉ cần “mỗi lần một thread sửa trạng thái” với phạm vi rõ ràng, **`synchronized` là lựa chọn dễ kiểm tra**. Chỉ thêm `ReentrantLock` khi một nhu cầu cụ thể biện minh cho độ phức tạp bổ sung: timeout, interruptible acquisition, `Condition`, fairness hoặc cách điều phối khóa nâng cao.

Hai kiểu khóa đều bảo đảm **mutual exclusion** và **memory visibility** đúng khi các luồng truy cập cùng dữ liệu theo một giao thức khóa nhất quán. Một hành động unlock/monitor exit *happens-before* lần lock/monitor enter phù hợp sau đó; dùng đúng khóa mới tạo được ý nghĩa đồng bộ.

## 4. Trường hợp cơ bản: giữ `synchronized`, kể cả với virtual threads

Ví dụ một counter chia sẻ, nhiều virtual threads đồng thời gọi `increment()`. Dùng khóa trên **chính đối tượng counter** với một cặp phương thức `synchronized` là hợp lệ. Không cần thay sang `ReentrantLock` cho JDK 24+.

Tạo file **`MonitorCounterDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorCounterDemo {
    static final class Counter {
        private long value;

        synchronized void increment() {
            value++;
        }

        synchronized long current() {
            return value;
        }
    }

    public static void main(String[] args) throws Exception {
        Counter counter = new Counter();
        List<Future<?>> jobs = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 1_000; i++) {
                jobs.add(executor.submit(counter::increment));
            }
            // Future.get() vừa đợi hoàn tất, vừa đưa lỗi task ra caller.
            for (Future<?> job : jobs) {
                job.get();
            }
        }

        System.out.println("Expected = 1000");
        System.out.println("Actual = " + counter.current());
    }
}
```

Chạy bằng **JDK 24 hoặc 25+**:

```bash
javac --release 24 MonitorCounterDemo.java
java MonitorCounterDemo
```

Kết quả ổn định:

```text
Expected = 1000
Actual = 1000
```

Lý do: cùng một monitor bảo vệ cả cập nhật và đọc. Lệnh `value++` **không nguyên tử** nếu không có cơ chế đồng bộ; bỏ `synchronized` sẽ tạo data race và kết quả có thể sai, dù virtual threads có số lượng lớn.

**Chú ý:** `synchronized` cho phép đoạn ngắn như ví dụ. Không nên dùng `synchronized(this)` trong một lớp mà bên ngoài có thể khóa cùng object tùy ý nếu điều đó tạo coupling không mong muốn. Với các phương thức nội bộ, một khóa riêng cho trạng thái là lựa chọn khác:

```java
final class AccountState {
    private final Object balanceLock = new Object();
    private long balance;

    void credit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        synchronized (balanceLock) {
            balance = Math.addExact(balance, amount);
        }
    }

    long balance() {
        synchronized (balanceLock) {
            return balance;
        }
    }
}
```

`balanceLock` là `private final` để tránh code bên ngoài vô tình dùng cùng monitor. `Math.addExact` phát hiện tràn số `long`; đây là lựa chọn về tính đúng của nghiệp vụ, độc lập với virtual threads.

## 5. Khi nào `ReentrantLock` là lựa chọn thực sự cần thiết?

### 5.1. Mẫu khóa an toàn: `try/finally`

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private long count;

    void increment() {
        lock.lock();
        try {
            count++;
        } finally {
            lock.unlock();
        }
    }

    long current() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

`lock.lock()` đứng **trước** `try`: nếu không lấy được khóa và chưa sở hữu nó, code sẽ không đi vào khối `finally` để unlock nhầm. Khi `lock()` thành công, mọi nhánh bình thường/exception trong `try` đều giải phóng khóa tại `finally`.

**Không trộn** `synchronized(monitorObject)` với `lock.lock()` rồi nghĩ chúng bảo vệ cùng tài nguyên. Đây là **hai cơ chế sở hữu khóa khác nhau**, dù trường `lock` cũng là một Object. Nếu một luồng dùng monitor còn luồng khác chỉ dùng `ReentrantLock` để sửa cùng state, chương trình có thể vẫn data race.

### 5.2. Đợi khóa có timeout

Giả sử hệ thống xử lý giao dịch chỉ muốn **đợi tối đa 200 ms để vào vùng tới hạn**, sau đó trả thông báo bận thay vì chờ vô hạn.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class DeadlineAccount {
    private final ReentrantLock lock = new ReentrantLock();
    private long balance;

    public boolean tryCredit(long amount) throws InterruptedException {
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }

        // Chỉ giới hạn thời gian *chờ lấy khóa*.
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            balance = Math.addExact(balance, amount);
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`tryLock(time, unit)` trả `false` khi hết thời gian mà chưa lấy được khóa và có thể ném `InterruptedException` nếu tác vụ bị interrupt. **Timeout này không tự giới hạn thời gian chạy bên trong vùng tới hạn sau khi đã lấy được khóa.** Nếu code bên trong bị treo I/O, bản thân `tryLock(200, ...)` không hủy được I/O.

Nếu không có yêu cầu “bỏ cuộc sau 200 ms”, dùng `synchronized` thường dễ hiểu hơn.

### 5.3. Cho phép hủy khi đang chờ lấy khóa

`ReentrantLock.lockInterruptibly()` cho phép hủy việc **chờ lấy khóa** theo tín hiệu interrupt:

```java
void updateInterruptibly(ReentrantLock lock, Runnable action)
        throws InterruptedException {
    lock.lockInterruptibly();
    try {
        action.run();
    } finally {
        lock.unlock();
    }
}
```

Ngược lại, một thread đang bị kẹt khi **chờ vào `synchronized`** không thể khiến việc chờ monitor-enter kết thúc chỉ bằng `Thread.interrupt()`. Chú ý điểm khác biệt: **`Object.wait()` có thể bị interrupt**, nhưng đó là thao tác *chờ điều kiện sau khi đã vào monitor*, khác với chờ **giành quyền vào monitor**.

Đối với `lock()` thông thường, `ReentrantLock` cũng không cung cấp semantics hủy việc chờ như `lockInterruptibly()`. Hãy chọn đúng phương thức thay vì nghĩ mọi lần sử dụng `ReentrantLock` đều interruptible.

### 5.4. Fairness: quyền ưu tiên, không phải cam kết thời gian

`new ReentrantLock(true)` ưu tiên thread đã chờ lâu hơn **khi có cạnh tranh**, nhưng có thể giảm throughput. Nó **không bảo đảm hệ điều hành/JVM lập lịch thread công bằng**, không bảo đảm mọi tác vụ đạt deadline, và không thay thế cơ chế lập lịch hàng đợi nghiệp vụ.

Một chi tiết quan trọng: `tryLock()` **không tôn trọng fairness setting** nếu khóa đang trống (có thể “chen hàng”). Ngược lại, `tryLock(0, TimeUnit.SECONDS)` tuân theo chính sách fairness trong phạm vi semantics của timed acquisition và có thể bị interrupt. Chỉ bật fair lock nếu benchmark và tiêu chí sản phẩm cho thấy lợi ích.

### 5.5. Reentrancy: hai công cụ đều hỗ trợ

Một thread có thể vào nhiều block `synchronized` trên **cùng monitor**; số lần vào/ra phải cân bằng. `ReentrantLock` cũng có hold count; mỗi lần `lock()` thành công cần một lần `unlock()` tương ứng. `ReentrantLock.getHoldCount()` có thể hỗ trợ chẩn đoán, nhưng không phải cách thiết kế logic nghiệp vụ.

**Không** khóa ở một virtual thread rồi yêu cầu virtual thread khác gọi `unlock()`: một `ReentrantLock` thuộc thread giữ khóa, và thread không phải owner sẽ nhận `IllegalMonitorStateException`. Cần chọn thiết kế truyền dữ liệu/queue phù hợp nếu nghiệp vụ muốn “bàn giao” công việc giữa thread.

## 6. Khi nào cần `Condition` thay cho `wait/notify`?

`Object.wait()`/`notifyAll()` vẫn hoạt động và **không lỗi thời**; chúng thuộc mô hình monitor. Trong thiết kế producer/consumer phức tạp, `ReentrantLock` có thể tạo **nhiều `Condition` riêng**, chẳng hạn `notEmpty` và `notFull`. Như vậy thread chờ **còn chỗ** và thread chờ **có dữ liệu** thuộc hai hàng đợi điều kiện khác nhau.

Ví dụ bộ đệm cố định với `ReentrantLock` (tạo file **`BoundedBuffer.java`**):

```java
import java.util.ArrayDeque;
import java.util.Objects;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<T> {
    private final ArrayDeque<T> items = new ArrayDeque<>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(T item) throws InterruptedException {
        Objects.requireNonNull(item, "item");
        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();    // nhả lock khi chờ và lấy lại trước khi return
            }
            items.addLast(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public T take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }
            T value = items.removeFirst();
            notFull.signal();
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Tại sao dùng `while` thay `if`? `Condition.await()` **có thể thức dậy không vì điều kiện đã thành đúng** (*spurious wakeup*), hoặc một thread khác đã thay đổi buffer sau khi signal. Sau khi lấy lại khóa, luôn kiểm tra lại bất biến “đầy/rỗng”.

`await()` **nhả lock** trong thời gian chờ, sau đó **lấy lại lock trước khi trở về**. `signal()` chỉ đánh thức waiter; waiter còn phải cạnh tranh để lấy lại khóa. Vì vậy, không gọi `await()`/`signal()` nếu không giữ đúng lock; nó sẽ ném `IllegalMonitorStateException`. Không giả định `signal()` làm thread khác chạy ngay lập tức.

Trong ứng dụng thật, nếu chỉ cần hàng đợi thread-safe có giới hạn, **ưu tiên `ArrayBlockingQueue` hoặc `LinkedBlockingQueue` phù hợp** thay vì tự viết `BoundedBuffer`. Mục đích ví dụ là minh họa **lý do thực tế để chọn `ReentrantLock`** chứ không khuyến khích viết lại primitive đồng bộ đã có trong JDK.

### So sánh với `wait/notifyAll`

```java
final class MonitorGate {
    private boolean open;

    synchronized void awaitOpen() throws InterruptedException {
        while (!open) {
            wait(); // nhả monitor và đợi điều kiện
        }
    }

    synchronized void open() {
        open = true;
        notifyAll();
    }
}
```

Mẫu này vẫn hợp lệ trên JDK 24+; JEP 491 xử lý tình trạng pinning liên quan monitor. Nếu chỉ có một điều kiện đơn giản, `synchronized` + `wait/notifyAll` có thể đủ. Khi có nhiều điều kiện độc lập hoặc cần timeout/interruptible acquisition, `ReentrantLock` + `Condition` thường diễn đạt ý định rõ hơn.

## 7. Lựa chọn khóa không thay thế thiết kế vùng tới hạn

Một lock bảo vệ **bất biến của shared state**, chứ không phải công cụ tăng tốc I/O. Trên virtual threads, lỗi hiệu năng điển hình là giữ **một khóa toàn cục suốt một thao tác chậm**.

### 7.1. Mã đúng về mutual exclusion nhưng tạo hàng đợi không cần thiết

```java
final class Catalog {
    private final Object lock = new Object();

    void updateAndCallRemote() {
        synchronized (lock) {
            // Cập nhật trạng thái dùng chung...
            // Sau đó gọi HTTP/JDBC 500 ms khi vẫn giữ lock.
        }
    }
}
```

Trên JDK 24+, virtual thread có thể unmount khi I/O mà không bị pin vì `synchronized`. Tuy nhiên, **mọi thread cần cùng `lock` đều phải chờ**. Thay đoạn trên bằng `ReentrantLock` mà giữ nguyên toàn bộ critical section **không xóa chờ đợi đó**.

Nếu có thể, tách công việc như sau:

1. Dưới khóa, đọc/cập nhật các trường cần bất biến và **tạo snapshot** dữ liệu để gửi ra ngoài.
2. Nhả khóa.
3. Thực hiện HTTP/JDBC với snapshot.
4. Nếu kết quả remote cần áp dụng trở lại trạng thái, vào khóa lần nữa và **kiểm tra lại version/bất biến**. Không coi hai critical sections là một transaction nguyên tử.

Đây là lựa chọn kiến trúc cần xét semantics: nếu remote call và cập nhật state phải nguyên tử với nhau, chỉ tách khóa mà không có giao thức nhất quán sẽ tạo race. Với những yêu cầu như vậy, cân nhắc optimistic versioning, transaction hoặc thiết kế actor/queue.

### 7.2. Giới hạn kết nối, không dùng khóa bảo vệ một tài nguyên trừu tượng

Một **Semaphore** phù hợp khi muốn cho phép **tối đa N thao tác đồng thời** đến API ngoài. Một `ReentrantLock` chỉ cho phép **một owner** tại một thời điểm và không phải công cụ biểu diễn “tối đa 10 request”:

```java
import java.util.concurrent.Semaphore;

final class RemoteQuota {
    private final Semaphore slots = new Semaphore(10);

    void callRemote() throws InterruptedException {
        slots.acquire();
        try {
            // Gọi dịch vụ ngoài (có thể blocking).
        } finally {
            slots.release();
        }
    }
}
```

Ví dụ trên giới hạn tối đa 10 tác vụ trong vùng được bảo vệ. Nếu đã có connection pool giới hạn 10 connections, nó có thể tự giới hạn mức đồng thời; không nên chồng nhiều semaphore khi không có mục tiêu riêng.

Tương tự, **không pool virtual threads** để giới hạn concurrency. Dùng một virtual thread theo tác vụ, và giới hạn đúng nguồn lực khan hiếm bằng semaphore/connection pool/backpressure.

## 8. Những lỗi cần tránh khi chuyển giữa hai kiểu khóa

| Cách viết/suy nghĩ sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| “JDK 24+ vẫn phải thay mọi `synchronized` bằng `ReentrantLock` để tránh pinning.” | Thừa refactor, tăng nguy cơ thiếu `unlock`; bỏ qua JEP 491. | Giữ `synchronized` khi đáp ứng nhu cầu; đo đạc trước khi thay đổi. |
| Gọi `lock.lock()` nhưng không có `finally` | Khi ném exception, khóa có thể bị giữ mãi, dẫn tới treo. | `lock(); try { ... } finally { unlock(); }`. |
| `unlock()` khi `tryLock()` trả `false` | Không sở hữu khóa, có thể nhận `IllegalMonitorStateException`. | Chỉ unlock khi đã lấy khóa thành công. |
| Coi `tryLock(timeout)` là timeout của **toàn bộ** thao tác | Code trong critical section vẫn có thể chạy quá thời hạn. | Đặt deadline riêng cho I/O/operation và quy định hủy rõ ràng. |
| Coi `lock()` và `lockInterruptibly()` giống nhau | Hệ thống cần hủy task khi chờ khóa nhưng không thể xử lý interrupt đúng. | Chọn phương thức khóa theo hợp đồng hủy. |
| Chuyển một method sang `ReentrantLock` nhưng method khác vẫn `synchronized` trên object khác | Các đường ghi/đọc cùng shared state không còn đồng bộ với nhau. | Quy định một giao thức khóa nhất quán cho từng bất biến. |
| Dùng `synchronized(this)` ở class public mà client cũng có thể khóa object | Tạo coupling hoặc deadlock khó giải thích. | Cân nhắc `private final Object lock` nếu chỉ bảo vệ trạng thái nội bộ. |
| Dùng `if` trước `Condition.await()` | Thức dậy giả hoặc race khiến buffer bị đọc/ghi sai. | Luôn dùng `while (predicate-not-satisfied) await()`. |
| Bật fair lock mặc định “để chắc chắn nhanh hơn” | Fair lock có thể giảm throughput rõ rệt. | Đo theo latency, starvation và nhu cầu nghiệp vụ. |
| Đọc `getQueueLength()` rồi đưa ra quyết định khóa cần tuyệt đối chính xác | Kết quả chỉ là ước lượng, thay đổi ngay sau khi đọc. | Dùng để quan sát, không thay `tryLock` hoặc condition predicate. |
| Cố khắc phục deadlock bằng đổi `synchronized` sang `ReentrantLock` | Deadlock vẫn có nếu thứ tự nắm giữ khóa tạo vòng chờ. | Giữ thứ tự lấy khóa nhất quán; timeout có thể hỗ trợ hồi phục nhưng không thay thiết kế. |
| Cho rằng JEP 491 loại bỏ mọi pinning | Pinning còn qua native/foreign calls, một số class initialization. | Theo dõi JFR `jdk.VirtualThreadPinned` trên runtime đích. |

### Tính đúng quan trọng hơn chỉ số benchmark

Trong quá trình chuyển mã từ monitor sang explicit lock, hãy giữ nguyên:

- **Lock scope**: mọi đường đọc/ghi bất biến phải đi qua cùng cơ chế.
- **Exception safety**: khóa luôn được nhả đúng số lần.
- **Memory visibility**: không đọc dữ liệu chia sẻ từ đường không có đồng bộ.
- **Interrupt policy**: khi có `InterruptedException`, propagate hoặc xử lý theo giao thức ứng dụng, không nuốt bỏ tín hiệu hủy.
- **Ordering/conditions**: nếu dùng `Condition`, điều kiện chờ phải được kiểm tra dưới khóa và trong vòng lặp.
- **Ownership**: không chuyển chủ sở hữu `ReentrantLock` giữa các thread.

## 9. Đo pinning, contention và hiệu năng trên JDK hiện hành

Không thể kết luận một lock tốt hơn qua vài lần chạy demo hoặc thời gian `System.nanoTime()` trong main method. Benchmark khóa cần có mức contention, số thread, tần suất I/O và cách tạo tải phù hợp. Trên virtual threads, nên đo **throughput**, **p95/p99 latency**, thời gian chờ khóa, CPU, số carrier threads, bộ nhớ, số virtual threads hoạt động và giới hạn tài nguyên phía downstream.

### 9.1. JFR cho pinning còn lại

Trên JDK 24+ có thể khởi động JFR:

```bash
java -XX:StartFlightRecording=filename=locks.jfr,dumponexit=true MyApplication
```

Sau khi ứng dụng kết thúc:

```bash
jfr print --events jdk.VirtualThreadPinned locks.jfr
```

Sự kiện `jdk.VirtualThreadPinned` dùng để nhận diện các tình huống virtual thread **thật sự pin carrier**; theo tài liệu Oracle, ngưỡng mặc định của event là **20 ms**. Có thể cấu hình event/threshold trong JFR để phù hợp workload. **Không thấy event không đủ chứng minh hoàn toàn không có contention**, vì monitor/lock queue là một vấn đề khác, và pinning ngắn hơn ngưỡng có thể không được ghi.

Ngoài ra, xem `jdk.JavaMonitorEnter`, `jdk.ThreadPark` hoặc thread dumps khi cần phân tích lock contention. Có thể tạo dump dạng text hoặc JSON qua:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Thay `<PID>` bằng process ID thực tế. Khi phân tích nhiều virtual threads, công cụ như **Java Mission Control** giúp lọc event, thời gian chờ và stack traces; cấu hình JFR cụ thể cần phù hợp khối lượng dữ liệu thu thập.

**Đừng áp dụng máy móc `-Djdk.tracePinnedThreads=full` từ các hướng dẫn JDK 21 cũ:** thuộc tính đó thuộc chẩn đoán trước JEP 491 và đã bị loại bỏ trong JDK 24+. Trên JDK hiện hành hãy dùng **JFR** và thread dump.

### 9.2. Checklist đo có ý nghĩa

| Câu hỏi | Phép đo hoặc test cần có |
| --- | --- |
| Monitor thực sự gây contention không? | So sánh thời gian chờ monitor và latency ở tải thấp/trung bình/cao; JFR monitor events. |
| Carrier có bị pin không? | JFR `jdk.VirtualThreadPinned`, lý do pinning, stack có native/class init hay không. |
| Có ích khi đổi sang `ReentrantLock` không? | Benchmark **cùng critical section/cùng tải**, xét throughput và latency; ghi nhận thêm chi phí vận hành. |
| Hệ thống thực sự cần timeout không? | Test nhiều thread giữ khóa, `tryLock` hết thời gian, khi task bị interrupt. |
| Fair lock có giảm tail latency hay starvation không? | Kiểm tra phân phối thời gian chờ dưới contention, cùng thông lượng tổng. |
| Có giới hạn tài nguyên không? | Theo dõi connection pool, socket/file descriptors, request concurrency, downstream queue. |
| Đường lỗi có nhả khóa không? | Test ném exception trong critical section, hủy task, timeout, wakeup giả của condition. |

### 9.3. Thí nghiệm so sánh hai kiểu khóa

Để tránh đưa benchmark nhiễu vào kết luận, hãy tạo hai implementation cùng hợp đồng:

1. `CounterSync` dùng `synchronized` để bảo vệ `increment` và `current`.
2. `CounterLock` dùng `ReentrantLock`, với `try/finally`.
3. Dùng cùng dữ liệu, số lượng virtual threads và số lần cập nhật; chạy khởi động JVM/warmup hợp lý rồi đo nhiều vòng độc lập.
4. Chạy trên đúng JDK/CPU/GC sẽ triển khai, lưu lại cấu hình và phân phối kết quả; không kết luận từ chênh lệch vài phần trăm trong một lần đo.
5. Thêm kịch bản I/O chậm **bên ngoài** và **bên trong** critical section để phân biệt pinning với lock contention. Không suy diễn rằng “không pin” nghĩa là “không chờ”.

Khi cần benchmark mức micro, dùng **JMH** và thiết lập trạng thái chia sẻ đúng. Đối với ứng dụng thật, load test end-to-end đáng tin cậy hơn khi quyết định bảo vệ API và dữ liệu.

## 10. Quyết định nâng cấp từ JDK 21 lên JDK 25 LTS

Giả sử một dịch vụ đang chạy **JDK 21**, dùng virtual threads cho thao tác JDBC/HTTP, và đội ngũ trước đây đã chuyển nhiều block `synchronized` sang `ReentrantLock` để tránh carrier pinning. Nếu nâng runtime lên **JDK 25 LTS**, nên đánh giá lại từng vị trí:

| Hiện trạng | Khuyến nghị sau khi nâng JDK |
| --- | --- |
| Một monitor đơn giản bảo vệ state, critical section ngắn | **Giữ `synchronized`**; JEP 491 đã giải quyết pinning do monitor. |
| ReentrantLock chỉ được dùng vì tài liệu JDK 21 khuyên tránh monitor | **Có thể cân nhắc** quay về `synchronized` nếu giảm được code và không thay semantics; không bắt buộc refactor ngược khi code đã ổn định. |
| ReentrantLock dùng `tryLock` có timeout, `lockInterruptibly` hoặc nhiều `Condition` | **Giữ ReentrantLock** vì đó là yêu cầu riêng, vẫn đúng trên JDK mới. |
| ReentrantLock fairness bật vì SLA công bằng | **Giữ nếu có bằng chứng cần fairness**, đo throughput và đuôi latency. |
| Thread bị pin trong JNI/FFM hoặc class initialization | JEP 491 **không giải quyết tất cả**; kiểm tra stack trace/JFR và cấu trúc call path. |
| Nhiều request vẫn phải đợi một lock lớn bọc quanh remote call | Xem lại critical section, ranh giới transaction và concurrency design; chỉ nâng JDK không loại bỏ hàng đợi chờ khóa. |

Một kế hoạch thay đổi phù hợp:

1. **Lưu baseline**: JDK/vendor, flags, tốc độ xử lý, lỗi pinning và p95/p99 latency trước nâng cấp.
2. **Nâng runtime và dependencies**, chạy unit/integration/load tests. Đảm bảo ứng dụng/JDBC/HTTP client đã hỗ trợ JDK đích.
3. **Phân tích JFR và thread dump** sau nâng cấp. Xác định pinning còn lại là native/class init hay contention.
4. **Giữ nguyên loại khóa nếu không có nhu cầu thay**, để giới hạn phạm vi thay đổi. Nếu muốn giản lược ReentrantLock, chứng minh code không dựa vào timed/interrupt/fairness/Condition.
5. **Điều chỉnh giới hạn tài nguyên** bằng connection pools và semaphore nơi thích hợp; không pool virtual threads.
6. **Bảo vệ tính đúng** bằng kiểm thử race, deadlock, exception release, interrupt, timeout, condition predicates và rollback ở tầng nghiệp vụ.

JEP 491 là một **cải tiến runtime có giá trị**: nó làm cho thiết kế dùng `synchronized` và virtual threads dễ triển khai hơn mà không cần viết lại mọi vùng đồng bộ.

## 11. Bài tập và câu hỏi tự đánh giá

1. Chạy `MonitorCounterDemo` với 1.000 và 20.000 tasks. Giải thích vì sao tất cả kết quả vẫn chính xác nhưng throughput có thể đổi theo contention.
2. Viết lại `MonitorCounterDemo.Counter` thành `ReentrantLock`. Bảo đảm tất cả đường cập nhật/đọc dùng cùng khóa và luôn `unlock()` trong `finally`.
3. Tạo hai virtual threads, một thread giữ khóa 1 giây, thread kia gọi `tryLock(100, TimeUnit.MILLISECONDS)`. Xác minh thread sau có thể từ bỏ, nhưng không kết luận rằng thread đầu bị timeout.
4. Tạo một task chờ `lockInterruptibly()` rồi interrupt task đó; so sánh hành vi với thread đang chờ vào `synchronized`.
5. Đọc `BoundedBuffer` và giải thích vì sao có hai `Condition`, tại sao dùng `while`, và vì sao `signal()` không có nghĩa thread được đánh thức đã chạy xong.
6. Giả sử một REST endpoint bọc HTTP call trong `synchronized`. Phân tích ba vấn đề độc lập: carrier pinning trên JDK 21, carrier pinning trên JDK 25 và contention dù không pin.
7. So sánh `ReentrantLock(true)` với `ReentrantLock()` trong test contention có nhiều virtual threads, báo cả throughput lẫn phân phối thời gian chờ; không coi “fair” là “nhanh”.
8. Ghi JFR với `jdk.VirtualThreadPinned` trên JDK 25/27. Thử đường native/foreign có blocking (nếu môi trường có) và so với đoạn `synchronized` có `Thread.sleep`; giải thích giới hạn của cách quan sát.
9. Đọc một tài liệu cũ khuyên thay toàn bộ `synchronized` bằng `ReentrantLock`; viết lại khuyến nghị phù hợp với JEP 491 và nhu cầu khóa thực tế.

## 12. Tài liệu chính thức và kết luận

- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): thay đổi của JDK 24, nguyên nhân pinning trước đây và lý do không còn cần đổi từ `synchronized` sang `ReentrantLock` chỉ để tránh pinning.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): nguồn gốc API virtual threads và mô hình thread-per-task.
- [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): carrier, pinning, `Executors.newVirtualThreadPerTaskExecutor`, JFR.
- [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): hướng dẫn áp dụng hiện hành, virtual-thread scheduler, `jdk.VirtualThreadPinned`, không pool virtual threads, giới hạn tài nguyên.
- [Oracle JDK 27 — ReentrantLock API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): `tryLock`, `lockInterruptibly`, fairness, conditions và nguyên tắc `try/finally`.
- [Oracle JDK 27 — Lock API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Lock.html): semantics của các phương thức lock, timed/interruptible acquisition.
- [Oracle JDK 27 — Condition API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/Condition.html): `await`, `signal`, spurious wakeups và điều kiện ownership.
- [Java Language Specification — `17 Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): quy tắc monitor, synchronization order và happens-before.
- [Oracle JDK 27 — Object API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): hợp đồng `wait`, `notify` và `notifyAll`.

**Ghi nhớ:** Trên **JDK 24+**, `synchronized` **không còn pin virtual thread chỉ vì giữ hoặc chờ monitor** nhờ JEP 491. Vì vậy, hãy chọn `synchronized` cho mutual exclusion đơn giản và tự giải phóng khóa; chọn `ReentrantLock` khi thực sự cần `tryLock`, timeout, interruptible acquisition, fairness hay nhiều `Condition`. Dù dùng khóa nào, các vấn đề **contention, critical section quá dài, deadlock, pinning qua native code và giới hạn downstream** vẫn phải được thiết kế và đo đạc riêng.

