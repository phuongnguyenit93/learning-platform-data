# Deadlock, livelock, starvation và tranh chấp tài nguyên

## Mục tiêu bài học

Một chương trình đa luồng có thể không tiến triển dù tiến trình JVM vẫn chạy và CPU vẫn hoạt động. Có thread chờ khóa mãi mãi, nhiều thread liên tục nhường nhau nhưng không hoàn thành công việc, một thread liên tục bị các thread khác vượt lên, hoặc nhiều tác vụ tranh nhau một tài nguyên khiến độ trễ tăng mạnh. Những hiện tượng này có biểu hiện gần giống nhau ở cấp ứng dụng nhưng có nguyên nhân và cách xử lý khác nhau.

Bốn khái niệm cần phân biệt:

- **Deadlock:** các thread chờ lẫn nhau theo một chu trình phụ thuộc, khiến ít nhất các thread trong chu trình không thể tiếp tục.
- **Livelock:** các thread vẫn hoạt động và thay đổi trạng thái nhưng liên tục phản ứng với nhau, không hoàn thành công việc hữu ích.
- **Starvation:** một thread hoặc nhóm tác vụ không được cấp đủ thời gian CPU, khóa hoặc tài nguyên để tiến triển vì các tác nhân khác liên tục chiếm ưu thế.
- **Resource contention:** nhiều thread cạnh tranh cùng tài nguyên như monitor, lock, connection, CPU, I/O hoặc hàng đợi; hệ thống vẫn có thể tiến triển nhưng throughput và latency suy giảm.

Bài học này giải thích cơ chế, dấu hiệu nhận biết, ví dụ Java và quy trình chẩn đoán trên JVM.

Sau bài học, bạn có thể:

- Phân biệt deadlock, livelock, starvation và contention.
- Giải thích bốn điều kiện cần của deadlock.
- Đọc wait-for graph và thread dump để tìm chu trình khóa.
- Thiết kế thứ tự lấy khóa nhất quán và vùng critical section ngắn.
- Dùng `ReentrantLock`, `tryLock`, timeout và interruption phù hợp.
- Nhận diện livelock do retry, backoff hoặc phối hợp không hiệu quả.
- Phát hiện starvation trong lock, thread pool và lập lịch CPU.
- Đo tranh chấp bằng thread dump, `ThreadMXBean`, JFR và metric ứng dụng.
- Chọn biện pháp khắc phục theo nguyên nhân thay vì chỉ tăng số thread hoặc timeout.

## 1. Phân biệt bốn hiện tượng

| Hiện tượng | Trạng thái thread | Có tiến triển hữu ích? | Dấu hiệu thường gặp |
|---|---|---|---|
| Deadlock | Một nhóm thread bị chặn hoặc chờ theo chu trình | Không, đối với các thread trong chu trình | Thread A giữ lock 1 chờ lock 2; thread B giữ lock 2 chờ lock 1 |
| Livelock | Thread vẫn chạy, đổi trạng thái, retry hoặc nhường nhau | Không hoặc rất ít | CPU có thể cao nhưng tác vụ không hoàn tất |
| Starvation | Một thread liên tục không được cấp tài nguyên cần thiết | Các thread khác vẫn tiến triển | Một request/task chờ rất lâu trong khi hệ thống vẫn xử lý việc khác |
| Resource contention | Nhiều thread cùng tranh tài nguyên | Có, nhưng chậm hoặc giảm throughput | Thời gian chờ lock/queue tăng, CPU hoặc tài nguyên dùng chung bão hòa |

Một thread ở trạng thái `WAITING` không tự động có nghĩa deadlock. Nó có thể đang chờ `Future`, queue, condition hoặc một sự kiện bình thường. Tương tự, CPU cao không tự động là livelock; cần chứng minh chương trình liên tục hoạt động mà không hoàn thành công việc.

Một hệ thống có thể gặp nhiều hiện tượng cùng lúc. Ví dụ, contention trên một lock có thể làm nhiều request chậm; nếu một số thread giữ lock trong khi chờ nhau, một phần hệ thống có thể rơi vào deadlock. Hãy xác định cơ chế cụ thể trước khi chọn cách xử lý.

## 2. Deadlock là gì?

Deadlock xảy ra khi một tập thread giữ tài nguyên mà thread khác cần, đồng thời chờ tài nguyên đang bị giữ bởi thread đó. Sự phụ thuộc tạo thành chu trình nên không thread nào trong chu trình có thể tiếp tục để giải phóng tài nguyên.

Ví dụ đơn giản:

- Thread A đã giữ `lockA` và chờ `lockB`.
- Thread B đã giữ `lockB` và chờ `lockA`.
- A chỉ giải phóng `lockA` sau khi lấy được `lockB`.
- B chỉ giải phóng `lockB` sau khi lấy được `lockA`.

Cả hai cùng chờ vô hạn nếu không có cơ chế phá vỡ chu trình.

### 2.1. Bốn điều kiện cần của deadlock

Mô hình Coffman mô tả bốn điều kiện cần có thể cùng xuất hiện trong deadlock:

1. **Mutual exclusion — loại trừ lẫn nhau:** ít nhất một tài nguyên chỉ được một thread sử dụng tại một thời điểm.
2. **Hold and wait — giữ và chờ:** thread đang giữ một tài nguyên nhưng tiếp tục chờ tài nguyên khác.
3. **No preemption — không cưỡng chế thu hồi:** tài nguyên không thể bị lấy khỏi thread đang giữ một cách tùy ý; thread phải tự giải phóng.
4. **Circular wait — chờ vòng tròn:** tồn tại chuỗi thread, mỗi thread chờ tài nguyên do thread tiếp theo trong chuỗi giữ, và chuỗi khép kín.

Muốn ngăn deadlock, có thể thiết kế để ít nhất một điều kiện không còn đúng. Trong code Java, cách thực tế thường dùng là áp đặt thứ tự lấy lock toàn cục, tránh giữ nhiều lock cùng lúc hoặc dùng timeout để một thread có thể rút lui và giải phóng lock.

### 2.2. Wait-for graph

Wait-for graph biểu diễn quan hệ chờ:

- Node là thread.
- Cạnh `A -> B` nghĩa là A đang chờ một tài nguyên mà B đang giữ.
- Chu trình trong đồ thị cho thấy deadlock trong mô hình tài nguyên đơn nhất phù hợp.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"đợi lockB"| B["Thread B"]
    B -->|"đợi lockA"| A
~~~

Với nhiều instance của một loại tài nguyên, chỉ nhìn chu trình có thể cần thêm thông tin về số lượng tài nguyên và cách cấp phát. Nhưng với hai monitor/lock cụ thể như ví dụ trên, chu trình thể hiện trực tiếp quan hệ deadlock.

## 3. Tái hiện deadlock bằng synchronized

Ví dụ sau có hai lock và hai thread lấy theo thứ tự ngược nhau:

~~~java
public class DeadlockDemo {
    private static final Object LOCK_A = new Object();
    private static final Object LOCK_B = new Object();

    public static void main(String[] args) {
        Thread first = new Thread(() -> {
            synchronized (LOCK_A) {
                sleepBriefly();
                synchronized (LOCK_B) {
                    System.out.println("first acquired both locks");
                }
            }
        }, "thread-first");

        Thread second = new Thread(() -> {
            synchronized (LOCK_B) {
                sleepBriefly();
                synchronized (LOCK_A) {
                    System.out.println("second acquired both locks");
                }
            }
        }, "thread-second");

        first.start();
        second.start();
    }

    private static void sleepBriefly() {
        try {
            Thread.sleep(100);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Nếu mỗi thread lấy lock đầu tiên trước khi thread kia lấy lock thứ hai, hai thread có thể đi vào trạng thái:

~~~text
thread-first:
  owns LOCK_A
  waiting to enter LOCK_B

thread-second:
  owns LOCK_B
  waiting to enter LOCK_A
~~~

`Thread.sleep()` trong ví dụ chỉ làm tăng khả năng tái hiện tình huống; nó không phải cơ chế gây deadlock bắt buộc. Deadlock có thể xuất hiện tự nhiên khi hai đường chạy xen kẽ không thuận lợi.

Đây là chương trình demo có thể không kết thúc. Không chạy nó trong tiến trình production hoặc môi trường dùng chung. Dùng một JVM thử nghiệm riêng để chụp thread dump.

### 3.1. Vì sao synchronized có thể tạo deadlock?

`synchronized` tự động lấy monitor khi vào block/method và giải phóng monitor khi thoát block, kể cả khi thoát do exception. Nhưng nó không cung cấp timeout cho thao tác lấy monitor. Nếu thread chờ monitor đang bị thread khác giữ, nó ở trạng thái `BLOCKED` cho đến khi monitor được giải phóng.

Khi code lấy nhiều monitor, thứ tự lấy lock quan trọng. Hai phương thức độc lập có thể an toàn khi chạy riêng nhưng deadlock khi được gọi đồng thời với thứ tự khác nhau.

### 3.2. Deadlock không chỉ xảy ra với synchronized

Deadlock có thể liên quan đến:

- `ReentrantLock`, `ReadWriteLock` hoặc các synchronizer khác.
- Hai hoặc nhiều `Future` chờ kết quả của nhau.
- Thread pool bị cạn worker vì mỗi task chờ một task khác cần chạy trên cùng pool.
- Connection pool hoặc semaphore bị giữ trong lúc chờ một tài nguyên khác.
- Khóa database kết hợp với monitor trong ứng dụng.
- Callback gọi ngược vào thành phần đang giữ lock.
- Dependency giữa thread và thao tác I/O hoặc service ngoài.

Không phải mọi chu trình chờ đều được JVM phát hiện như monitor deadlock. Ví dụ, hai task có thể chờ `Future` của nhau mà không có chu trình monitor; thread dump chỉ cho thấy stack đang chờ. Cần hiểu dependency ở tầng ứng dụng.

## 4. Ngăn deadlock bằng thứ tự lấy khóa nhất quán

Một biện pháp phổ biến là định nghĩa thứ tự toàn cục cho các lock và yêu cầu mọi đường code lấy theo thứ tự đó.

Nếu thứ tự là `LOCK_A` trước `LOCK_B`, tất cả thread cần cả hai lock đều phải lấy A rồi mới lấy B.

~~~java
public final class AccountPair {
    private final Object lockA = new Object();
    private final Object lockB = new Object();

    public void updateBoth() {
        synchronized (lockA) {
            synchronized (lockB) {
                updateState();
            }
        }
    }

    private void updateState() {
        // Cập nhật trạng thái cần bảo vệ bởi cả hai lock.
    }
}
~~~

Khi mọi đường lấy lock tuân theo cùng một thứ tự, cạnh chờ chỉ có thể đi theo thứ tự tăng dần. Một chu trình khép kín đòi hỏi quay về lock nhỏ hơn, trái với quy tắc, nên circular wait bị loại bỏ.

Nếu thứ tự phải phụ thuộc object runtime, tạo một quy tắc sắp xếp ổn định, ví dụ ID bất biến của tài khoản. Không dùng `System.identityHashCode` làm khóa thứ tự duy nhất mà không xử lý trường hợp collision; identity hash không được bảo đảm duy nhất.

### 4.1. Tránh gọi code bên ngoài khi đang giữ lock

Một vùng synchronized gọi callback, logger tùy biến, listener hoặc service bên ngoài có thể không biết callback đó sẽ lấy lock nào. Điều này làm thứ tự khóa khó kiểm soát.

Mẫu rủi ro:

~~~java
synchronized (stateLock) {
    updateState();
    listener.onChanged(); // Callback có thể lấy lock khác hoặc gọi ngược.
}
~~~

Nếu có thể, cập nhật trạng thái trong lock, chụp dữ liệu cần gửi, giải phóng lock rồi mới gọi callback:

~~~java
ChangeEvent event;
synchronized (stateLock) {
    updateState();
    event = snapshotChange();
}
listener.onChanged(event);
~~~

Cần bảo đảm snapshot là nhất quán và callback không phụ thuộc vào trạng thái chỉ có thể đọc khi lock còn giữ.

### 4.2. Giảm số lock và độ phức tạp sở hữu

Các biện pháp thiết kế:

- Dùng một lock cho một invariant rõ ràng thay vì nhiều lock không có quy tắc.
- Giữ critical section ngắn.
- Không thực hiện I/O, network call hoặc chờ `Future` trong lock.
- Không giữ lock khi gọi code không kiểm soát được.
- Xác định lock owner và thứ tự lấy lock trong tài liệu thiết kế.
- Ưu tiên immutable object hoặc message passing nếu phù hợp.
- Không dùng object công khai, string literal hoặc `Class` object làm monitor tùy tiện vì thành phần khác có thể cùng đồng bộ trên đó.

## 5. Dùng ReentrantLock, timeout và interruption

Khác với `synchronized`, `ReentrantLock` cung cấp các thao tác lấy lock có thể bị interrupt và có timeout.

Ví dụ `tryLock` với timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class TimedResource {
    private final ReentrantLock lock = new ReentrantLock();

    public boolean update() throws InterruptedException {
        if (!lock.tryLock(500, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            updateState();
            return true;
        } finally {
            lock.unlock();
        }
    }

    private void updateState() {
        // Critical section ngắn.
    }
}
~~~

Nếu không lấy được lock trong 500 ms, phương thức trả `false` để caller quyết định retry, báo bận hoặc dùng fallback. `unlock()` luôn nằm trong `finally` để lock không bị giữ khi có exception hoặc return sớm.

### 5.1. Timeout không tự động sửa mọi deadlock

Nếu mọi thread đều lấy lock theo cách có timeout rồi retry ngay lập tức, chúng có thể chuyển từ deadlock sang livelock. Timeout cần đi cùng chiến lược rút lui, backoff, thứ tự lấy lock hoặc giao dịch có thể rollback.

### 5.2. tryLock không chờ

~~~java
if (lock.tryLock()) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
~~~

Dạng không tham số trả về ngay. Nó phù hợp khi ứng dụng có thể xử lý trường hợp tài nguyên đang bận. Không nên bỏ qua kết quả `false` rồi tiếp tục truy cập dữ liệu cần lock.

### 5.3. lockInterruptibly

`lockInterruptibly()` cho phép thread chờ lock phản hồi interrupt. Đây là lựa chọn hữu ích khi thao tác phải có thể hủy theo deadline hoặc khi ứng dụng cần dừng tác vụ hợp tác.

~~~java
lock.lockInterruptibly();
try {
    performWork();
} finally {
    lock.unlock();
}
~~~

Nếu phương thức bị interrupt trong lúc chờ, nó ném `InterruptedException` và chưa lấy lock. Nếu đã lấy lock, `finally` vẫn phải unlock. Không nuốt interrupt; nếu không thể ném tiếp, khôi phục trạng thái bằng `Thread.currentThread().interrupt()`.

### 5.4. ReentrantLock cần được mở khóa thủ công

`ReentrantLock` không tự unlock khi thoát block như `synchronized`. Mỗi lần lock thành công cần có lần unlock tương ứng trên đúng thread sở hữu lock.

Dùng `try/finally` ngay sau khi lấy thành công:

~~~java
lock.lock();
try {
    doWork();
} finally {
    lock.unlock();
}
~~~

Không gọi `unlock()` nếu thread chưa lấy lock; điều đó sẽ gây `IllegalMonitorStateException`.

## 6. Livelock là gì?

Livelock xảy ra khi các thread không bị chặn vĩnh viễn nhưng liên tục hoạt động và phản ứng với nhau theo cách không tạo ra tiến triển. CPU có thể được sử dụng, biến trạng thái có thể thay đổi, log có thể liên tục xuất hiện, nhưng công việc chính không hoàn thành.

Một ví dụ đời thường là hai người đi ngược chiều trong hành lang. Người thứ nhất bước sang trái, người thứ hai cũng bước sang trái; cả hai đổi sang phải cùng lúc rồi lại nhường nhau. Họ vẫn di chuyển nhưng không ai vượt qua.

### 6.1. Livelock do retry đối xứng

Hai tác vụ có thể cùng phát hiện conflict, rollback, đợi cùng một khoảng thời gian rồi retry đồng thời. Chúng lại xung đột và lặp lại.

~~~mermaid
sequenceDiagram
    participant A as Task A
    participant B as Task B
    participant R as Shared resource
    A->>R: Thử cập nhật
    B->>R: Thử cập nhật
    R-->>A: Conflict
    R-->>B: Conflict
    A->>A: Rollback và đợi 100 ms
    B->>B: Rollback và đợi 100 ms
    A->>R: Retry cùng lúc
    B->>R: Retry cùng lúc
    R-->>A: Conflict
    R-->>B: Conflict
~~~

Nếu mọi task dùng cùng thời gian retry cố định, chúng có thể tiếp tục va chạm theo nhịp giống nhau.

### 6.2. Khắc phục bằng backoff và jitter

Exponential backoff tăng dần khoảng chờ sau mỗi lần thất bại. Jitter thêm độ ngẫu nhiên để các tác vụ không retry đồng thời.

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

static void backoff(int attempt) throws InterruptedException {
    long baseMillis = 20;
    int exponent = Math.min(attempt, 6);
    long capMillis = Math.min(1_000, baseMillis << exponent);
    long delayMillis =
            ThreadLocalRandom.current().nextLong(capMillis + 1);

    TimeUnit.MILLISECONDS.sleep(delayMillis);
}
~~~

Trong hệ thống thật, cần thêm giới hạn số lần retry hoặc deadline tổng thể. Backoff không nên khiến request chờ vô hạn. Sau khi hết ngân sách retry, trả lỗi có thể xử lý, đưa vào queue hoặc chuyển sang cơ chế phối hợp khác.

### 6.3. Phân biệt livelock với deadlock

| Dấu hiệu | Deadlock | Livelock |
|---|---|---|
| Thread state | Thường `BLOCKED`, `WAITING` hoặc chờ synchronizer | Thường `RUNNABLE` hoặc liên tục chuyển trạng thái |
| CPU | Có thể thấp | Có thể cao |
| Stack trace | Dừng ở thao tác chờ tài nguyên | Lặp trong retry, rollback, yield hoặc xử lý conflict |
| Tiến triển | Chu trình chờ không thể tự phá vỡ | Hoạt động liên tục nhưng không hoàn tất |
| Biện pháp | Phá chu trình, thứ tự lock, timeout | Backoff/jitter, giới hạn retry, giảm phản ứng đối xứng |

Một snapshot thread dump không đủ kết luận livelock. Hãy chụp nhiều dump cách nhau một khoảng thời gian, đối chiếu stack trace, CPU và metric hoàn tất công việc.

## 7. Starvation là gì?

Starvation xảy ra khi một thread hoặc tác vụ liên tục không nhận được tài nguyên cần thiết để tiến triển, trong khi các thread khác vẫn được phục vụ. Thread bị starvation có thể chờ lock, CPU, worker slot, connection hoặc một nguồn tài nguyên giới hạn.

Khác deadlock, toàn hệ thống không nhất thiết dừng. Throughput tổng thể vẫn có thể tốt, nhưng một số request có latency cực lớn hoặc không hoàn tất.

### 7.1. Starvation do lock không công bằng

Một lock không bảo đảm thứ tự chờ FIFO có thể cho thread mới lấy lock trước thread đã chờ lâu. Nếu tình huống lặp lại, một thread có thể bị bỏ đói.

`ReentrantLock` hỗ trợ chế độ fairness:

~~~java
ReentrantLock fairLock = new ReentrantLock(true);
~~~

Fair lock cố gắng ưu tiên thread chờ lâu hơn theo chính sách hàng đợi của synchronizer. Điều này có thể giảm starvation do lock acquisition, nhưng không bảo đảm fairness tuyệt đối của CPU scheduler hoặc các tài nguyên khác.

Fair lock có thể giảm throughput do tăng chi phí điều phối và hạn chế khả năng tận dụng thread đang chạy. Chỉ bật khi yêu cầu fairness có ý nghĩa và đã đo.

### 7.2. Starvation do thread pool

Ví dụ một pool có hai worker. Hai task cha chiếm cả hai worker rồi submit task con vào cùng pool và chờ `Future.get()`. Task con nằm trong queue nhưng không có worker rảnh để chạy.

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Future<?> parentA = pool.submit(() -> {
    Future<?> child = pool.submit(() -> doChildWork());
    child.get(); // Worker A bị giữ trong lúc chờ.
});

Future<?> parentB = pool.submit(() -> {
    Future<?> child = pool.submit(() -> doChildWork());
    child.get(); // Worker B cũng bị giữ.
});
~~~

Nếu cả hai parent chiếm worker và chờ child, không worker nào còn để chạy child. Đây là thread-starvation deadlock trong mô hình executor, dù không cần hai monitor khóa nhau.

Cách xử lý:

- Không block chờ task con trên cùng pool có kích thước giới hạn nếu cấu trúc có thể làm cạn worker.
- Dùng composition bất đồng bộ thay vì `Future.get()` lồng nhau khi phù hợp.
- Tách executor cho loại công việc khác nhau nếu cần cô lập tài nguyên.
- Thiết kế pool size, queue và rejection policy theo workload.
- Dùng structured concurrency hoặc mô hình task phù hợp với JDK và framework đang sử dụng.

### 7.3. Starvation do ưu tiên thread

Java thread có `priority`, nhưng cách OS/JVM ánh xạ ưu tiên phụ thuộc implementation và hệ điều hành. Không nên dựa vào thread priority như cơ chế đảm bảo fairness hoặc SLA. Một thread ưu tiên thấp có thể nhận ít CPU hơn khi có nhiều thread ưu tiên cao liên tục runnable.

### 7.4. Priority inversion

Priority inversion xảy ra khi thread ưu tiên cao phải chờ lock do thread ưu tiên thấp giữ. Nếu một thread ưu tiên trung bình liên tục chiếm CPU, thread thấp không chạy đủ nhanh để giải phóng lock, khiến thread cao bị trì hoãn.

Java `synchronized` và `ReentrantLock` không cung cấp một hợp đồng portable bảo đảm priority inheritance. Hãy giảm critical section, tránh I/O trong lock, tách tài nguyên ưu tiên cao và đo trên hệ điều hành mục tiêu.

## 8. Resource contention là gì?

Resource contention là sự cạnh tranh giữa nhiều thread cho cùng một tài nguyên giới hạn. Tài nguyên có thể là monitor, lock, CPU, memory bandwidth, database connection, file descriptor, socket, queue hoặc service bên ngoài.

Contention không nhất thiết gây deadlock. Nhiều thread vẫn lần lượt lấy được lock và hoàn thành, nhưng thời gian chờ tăng khi mức cạnh tranh cao.

### 8.1. Lock contention

Một lock bảo vệ cấu trúc dữ liệu dùng chung. Khi quá nhiều thread cần lock đó, các thread phải chờ nhau.

~~~java
private final Object lock = new Object();
private long total;

public void add(long value) {
    synchronized (lock) {
        total += value;
    }
}
~~~

Nếu `add()` được gọi hàng triệu lần từ nhiều thread, lock có thể trở thành điểm nghẽn. Một thread thực hiện update, các thread khác phải chờ monitor.

Giải pháp có thể gồm:

- Giảm thời gian ở trong critical section.
- Gộp nhiều cập nhật thành một batch.
- Chia dữ liệu thành nhiều shard/stripe với lock riêng.
- Dùng cấu trúc concurrent hoặc atomic khi phù hợp.
- Dùng `LongAdder` cho bộ đếm có nhiều writer và không cần snapshot tuyến tính tức thời trong mọi lần đọc.
- Tránh một global lock bảo vệ những trạng thái không liên quan.

Không thay synchronized bằng lock-free chỉ vì thấy chữ “contention”. Lock-free structure có thể phức tạp, tăng allocation hoặc retry; hãy đo trước.

### 8.2. CPU contention

Khi số thread runnable vượt khả năng CPU xử lý, chúng cạnh tranh thời gian CPU và gây context switching. Tăng số thread có thể làm tình hình tệ hơn nếu công việc chủ yếu CPU-bound.

Dấu hiệu:

- CPU gần bão hòa.
- Run queue của OS cao.
- Thread dump có nhiều thread `RUNNABLE`.
- Throughput không tăng khi tăng worker.
- Context switching và latency tăng.

Với tác vụ CPU-bound, số worker thường cần gần với số CPU khả dụng và được điều chỉnh bằng benchmark. Với tác vụ I/O-bound, có thể cần concurrency cao hơn, nhưng phải giới hạn tài nguyên ngoài như connection và queue.

### 8.3. Connection pool và tài nguyên ngoài

Ví dụ nhiều thread tranh một connection pool chỉ có 10 connection. Khi 100 request đồng thời cần DB, phần lớn request phải chờ lấy connection.

Tăng thread pool không giải quyết được giới hạn connection; nó có thể chỉ tạo thêm thread chờ. Cần xem:

- Pool active/idle/pending.
- Thời gian chờ acquire connection.
- Thời gian giữ connection.
- Query latency và transaction duration.
- Leak connection hoặc transaction chưa đóng.
- Mức tải và giới hạn của database.

Giải pháp có thể là giảm thời gian giữ connection, đóng resource đúng cách, tối ưu query, giới hạn concurrency và điều chỉnh pool theo khả năng DB. Không tăng connection pool vô hạn vì database cũng có giới hạn.

## 9. Cách thiết kế để giảm contention

### 9.1. Thu nhỏ critical section

Chỉ giữ lock quanh thao tác cần bảo vệ invariant. Tính toán độc lập, I/O, logging phức tạp và callback nên đặt ngoài lock nếu có thể.

~~~java
Result result;
synchronized (stateLock) {
    result = updateAndSnapshot();
}

publish(result);
~~~

Nếu publish cần thứ tự tuyệt đối so với update, phải thiết kế hàng đợi hoặc sequence phù hợp; không được chuyển code ra ngoài lock mà làm mất invariant.

### 9.2. Giảm chia sẻ mutable state

- Dùng immutable object để giảm nhu cầu đồng bộ.
- Chia dữ liệu theo key hoặc partition.
- Dùng thread confinement khi dữ liệu có thể thuộc riêng một worker.
- Gửi message qua queue thay vì nhiều thread cùng sửa một object.
- Dùng atomic/adder phù hợp với ngữ nghĩa đọc ghi.

### 9.3. Dùng cấu trúc dữ liệu đúng workload

| Nhu cầu | Lựa chọn có thể cân nhắc |
|---|---|
| Một giá trị đơn giản, cập nhật nguyên tử | `AtomicInteger`, `AtomicLong`, `AtomicReference` |
| Bộ đếm nhiều writer, đọc tổng hợp | `LongAdder` |
| Map truy cập đồng thời | `ConcurrentHashMap` |
| Hàng đợi producer/consumer | `BlockingQueue` |
| Nhiều reader, ít writer | `ReadWriteLock` hoặc `StampedLock` sau khi đo |
| Dữ liệu chỉ thuộc một thread | Thread confinement hoặc ThreadLocal có cleanup |
| Tác vụ cần hủy và timeout | `Lock` interruptible, deadline và cancellation |

Không có cấu trúc nào luôn nhanh nhất. Ví dụ `ReadWriteLock` có overhead và có thể gây starvation cho writer tùy fairness/pattern; `StampedLock` không reentrant và cần xử lý optimistic read đúng cách. Hãy chọn theo semantics trước, hiệu năng sau.

### 9.4. Tránh giữ tài nguyên khi chờ tài nguyên khác

Một request giữ DB connection rồi chờ lock trong ứng dụng, trong khi request khác giữ lock và chờ DB connection, có thể tạo chu trình phụ thuộc. Thiết kế tốt cần xác định thứ tự lấy resource, giới hạn thời gian giữ và tránh chờ lâu khi đang giữ tài nguyên khan hiếm.

## 10. Chẩn đoán bằng thread dump

Thread dump là công cụ quan trọng để xác định thread đang chạy, chờ monitor, chờ synchronizer hoặc bị block.

### 10.1. Lấy thread dump bằng jcmd

Với HotSpot:

~~~bash
jcmd <pid> Thread.print -l
~~~

Tùy phiên bản JDK, có thể dùng:

~~~bash
jstack -l <pid>
~~~

`-l` yêu cầu thông tin bổ sung về lock mà công cụ hỗ trợ hiển thị. Kiểm tra `jcmd <pid> help Thread.print` trên runtime thực tế.

Thread dump thường hiển thị:

- Tên thread, ID và trạng thái.
- Stack trace hiện tại.
- Monitor mà thread đang chờ hoặc đang giữ.
- Ownable synchronizer trong các trường hợp công cụ/runtime hiển thị.
- Phần kết luận deadlock nếu HotSpot phát hiện chu trình monitor/ownable synchronizer phù hợp.

### 10.2. Nhận diện trạng thái thread

| Trạng thái | Ý nghĩa thường gặp | Cần điều tra gì? |
|---|---|---|
| `RUNNABLE` | Đang chạy hoặc sẵn sàng chạy; có thể đang thực thi native/I/O tùy tình huống | CPU, stack trace, vòng lặp, OS scheduler |
| `BLOCKED` | Đang chờ monitor intrinsic để vào synchronized | Thread nào đang giữ monitor và giữ ở đâu |
| `WAITING` | Chờ vô thời hạn một điều kiện, ví dụ `wait`, `join`, `park` | Ai sẽ đánh thức, dependency nào cần hoàn tất |
| `TIMED_WAITING` | Chờ có thời hạn, ví dụ `sleep`, timed wait hoặc park | Timeout có hợp lý, có retry loop không |

Không thể kết luận deadlock chỉ từ một thread `BLOCKED`. Một thread có thể chờ lock trong thời gian ngắn và tiếp tục bình thường. Cần xem cả owner, chuỗi chờ và nhiều thread liên quan.

### 10.3. Đọc phần deadlock trong dump

HotSpot có thể in phần tương tự:

~~~text
Found one Java-level deadlock:
=============================
"thread-first":
  waiting to lock monitor ... (object ...)
  which is held by "thread-second"

"thread-second":
  waiting to lock monitor ... (object ...)
  which is held by "thread-first"
~~~

Thông báo cụ thể thay đổi theo phiên bản. Đọc theo thứ tự:

1. Tên thread trong chu trình.
2. Monitor hoặc synchronizer thread đang chờ.
3. Thread đang sở hữu tài nguyên đó.
4. Stack frame tại vị trí lấy lock.
5. Đối chiếu các thread để tái dựng thứ tự lấy lock trong code.

### 10.4. Chụp nhiều thread dump

Nếu nghi starvation hoặc contention, một dump đơn lẻ thường không đủ. Chụp vài dump cách nhau vài giây và so sánh:

- Thread có đứng mãi ở cùng một vị trí chờ không?
- Có thread liên tục chạy một vòng lặp retry không?
- Số thread `BLOCKED` có tăng không?
- Cùng một lock có nhiều waiter không?
- Thread nào giữ lock lâu qua nhiều snapshot?
- Queue và task có tiếp tục hoàn tất không?

Với deadlock cố định, các thread trong chu trình thường giữ trạng thái chờ tương tự qua nhiều dump. Với contention, owner và waiter có thể thay đổi theo thời gian.

## 11. Phát hiện deadlock bằng ThreadMXBean

Java Management API có thể phát hiện một số dạng deadlock trong JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockCheck {
    public static void check() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No monitor/ownable-synchronizer deadlock found");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.out.println(info);
        }
    }
}
~~~

`findDeadlockedThreads()` tìm chu trình liên quan đến monitor và ownable synchronizer mà JVM hỗ trợ phát hiện. `findMonitorDeadlockedThreads()` chỉ tập trung vào monitor.

Nếu API trả `null`, điều đó chỉ có nghĩa không phát hiện deadlock thuộc phạm vi mà API kiểm tra tại thời điểm gọi. Nó không chứng minh toàn bộ ứng dụng không có logical deadlock, ví dụ hai task chờ `Future` của nhau hoặc chu trình phụ thuộc service ngoài.

Có thể chạy kiểm tra định kỳ trong diagnostic endpoint hoặc health tooling, nhưng không gọi quá thường xuyên trên hệ thống lớn nếu chưa đánh giá chi phí.

## 12. Dùng Java Flight Recorder để tìm contention

JFR ghi sự kiện runtime theo thời gian và có thể giúp xác định nơi thread phải chờ monitor, park hoặc thực hiện đồng bộ.

Bắt đầu recording trên tiến trình HotSpot đang chạy:

~~~bash
jcmd <pid> JFR.start name=contention-study settings=profile duration=120s filename=contention-study.jfr
~~~

Đọc tổng quan và metadata:

~~~bash
jfr summary contention-study.jfr
jfr metadata contention-study.jfr
~~~

Các event có thể hữu ích tùy JDK và recording settings:

- `jdk.JavaMonitorEnter`: thời gian/chờ liên quan đến vào Java monitor.
- `jdk.JavaMonitorWait`: hoạt động `Object.wait`.
- `jdk.ThreadPark`: thread park, thường liên quan synchronizer hoặc blocking utility.
- `jdk.ThreadCPULoad`: tải CPU của thread/process ở các bản hỗ trợ.
- Các event allocation, socket, file và execution sample để tương quan nguyên nhân.

Có thể in một số event nếu recording chứa chúng:

~~~bash
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark contention-study.jfr
~~~

Tên event, field và ngưỡng ghi phụ thuộc JDK/profile. Kiểm tra `jfr metadata` trước khi kết luận event không tồn tại. Recording profile có thể bỏ qua các lần chờ rất ngắn để giảm overhead; nếu cần phân tích chi tiết, dùng cấu hình phù hợp trong môi trường staging và kiểm soát kích thước file.

JFR giúp tìm lock hoặc call path gây chờ; nó không thay thế việc dựng wait-for graph khi xác nhận deadlock.

## 13. Đo contention ở cấp ứng dụng

Ngoài thread dump/JFR, cần metric thể hiện tiến triển công việc:

- Request throughput và latency percentiles (p50, p95, p99).
- Số task đang chạy, số task chờ và độ sâu queue.
- Thời gian acquire lock hoặc connection.
- Thời gian giữ lock/connection.
- Số timeout, retry, rollback và cancellation.
- Số worker bận/rảnh và thời gian task chờ worker.
- CPU utilization, run queue và context switching.
- Số thread `BLOCKED`, `WAITING`, `RUNNABLE` qua các snapshot.

Một hệ thống có throughput ổn định nhưng p99 tăng cao có thể đang có starvation hoặc contention cục bộ. Một hệ thống CPU cao nhưng completion rate không tăng có thể đang livelock hoặc retry quá mức. Một hệ thống có một nhóm thread chờ theo chu trình có thể deadlock.

### 13.1. Lock wait time và lock hold time

Hai chỉ số có ý nghĩa khác nhau:

- **Wait time:** thời gian từ lúc thread muốn lấy lock đến khi lấy được.
- **Hold time:** thời gian thread giữ lock trước khi giải phóng.

Wait time cao có thể do nhiều waiter hoặc owner giữ lâu. Hold time cao thường gợi ý critical section quá rộng, I/O hoặc callback nằm trong lock, hoặc thread bị pause trong lúc giữ lock.

Đo hai chỉ số này quanh các lock quan trọng có thể giúp xác định lock nào là bottleneck. Tránh thêm logging đồng bộ vào chính critical section vì instrumentation có thể làm thay đổi contention mà bạn đang đo.

## 14. Quy trình điều tra theo triệu chứng

### 14.1. Khi nghi deadlock

1. Chụp thread dump bằng `jcmd <pid> Thread.print -l`.
2. Tìm phần JVM báo deadlock hoặc các thread `BLOCKED`/chờ synchronizer.
3. Ghi nhận owner và waiter của từng lock.
4. Dựng wait-for graph.
5. Đối chiếu stack trace với các đoạn code lấy nhiều lock.
6. Kiểm tra callback, I/O, Future và resource ngoài trong lúc giữ lock.
7. Sửa bằng thứ tự lock nhất quán, timeout, interruption hoặc thay đổi ownership.
8. Tạo test chạy đồng thời lặp lại để xác nhận chu trình không còn.

### 14.2. Khi nghi livelock

1. Chụp nhiều thread dump và JFR trong khoảng thời gian có vấn đề.
2. Xác định thread đang `RUNNABLE` nhưng lặp cùng call path.
3. Theo dõi retry, conflict, rollback, yield và số lần hoàn tất.
4. Kiểm tra các tác vụ có cùng retry interval hoặc phản ứng đối xứng không.
5. Thêm backoff, jitter, giới hạn retry hoặc điều phối một bên thắng.
6. Xác nhận completion rate tăng và retry rate giảm.

### 14.3. Khi nghi starvation

1. Xác định request/task bị chờ lâu và tài nguyên nó cần.
2. So sánh thread/task tiến triển với thread/task bị bỏ đói.
3. Kiểm tra lock fairness, thread priority, pool queue và worker utilization.
4. Xác định một số task có chiếm worker quá lâu hoặc block chờ task con không.
5. Cô lập loại workload, giới hạn queue, tránh nested blocking và điều chỉnh fairness khi cần.
6. Kiểm tra p99 và thời gian chờ theo nhóm task sau khi sửa.

### 14.4. Khi nghi contention

1. Đo throughput, latency, queue depth và thời gian chờ tài nguyên.
2. Dùng JFR để xác định monitor/park event và call path.
3. Dùng thread dump để tìm lock owner và waiter.
4. Xác định tài nguyên giới hạn thực sự: CPU, monitor, connection, I/O hay queue.
5. Giảm critical section, giảm chia sẻ, phân vùng dữ liệu hoặc điều chỉnh concurrency.
6. Benchmark trên workload đại diện và kiểm tra cả throughput lẫn tail latency.

## 15. Bài thực hành

### Bài 1: Tái hiện và đọc deadlock

1. Biên dịch `DeadlockDemo` ở phần 3.
2. Chạy trong một JVM thử nghiệm riêng.
3. Lấy PID bằng `jcmd`.
4. Chạy `jcmd <pid> Thread.print -l`.
5. Xác định hai thread, hai monitor và chu trình chờ.
6. Sửa code để mọi thread lấy `LOCK_A` trước `LOCK_B`.
7. Chạy lại nhiều lần và xác nhận chương trình kết thúc.

### Bài 2: Thử timeout với ReentrantLock

1. Tạo hai `ReentrantLock`.
2. Tạo hai thread lấy hai lock theo thứ tự ngược nhau.
3. Dùng `tryLock(timeout, unit)` thay cho `lock()` vô thời hạn.
4. Nếu không lấy được lock thứ hai, giải phóng lock đầu tiên trong `finally`.
5. Thêm backoff có jitter trước lần thử tiếp theo.
6. Giới hạn tổng số lần retry hoặc deadline.
7. Đo số lần thành công, timeout và thời gian hoàn thành.

Bài này giúp thấy timeout có thể phá việc chờ vô hạn nhưng retry không có điều phối vẫn có thể tạo livelock.

### Bài 3: Tái hiện starvation do thread pool

1. Tạo fixed thread pool có hai worker.
2. Submit hai task cha; mỗi task submit một task con vào cùng pool rồi chờ `Future.get()`.
3. Quan sát hai worker bị giữ trong lúc task con còn nằm trong queue.
4. Chụp thread dump để thấy cả hai worker đang chờ.
5. Sửa bằng composition bất đồng bộ hoặc tách executor cho công việc con.
6. Xác nhận các task hoàn tất và queue không còn bị mắc kẹt.

### Bài 4: Đo contention

1. Tạo benchmark nhiều thread cập nhật cùng một counter được bảo vệ bởi một lock.
2. Đo throughput và latency khi tăng số thread.
3. So sánh một global lock với sharded counters hoặc `LongAdder` nếu semantics cho phép.
4. Thu JFR và tìm monitor enter/park event.
5. Chụp thread dump khi tải cao.
6. Giải thích trade-off giữa throughput, consistency và chi phí đọc giá trị.

Không so sánh các cấu trúc dữ liệu nếu chúng không cung cấp cùng semantics. Ví dụ `LongAdder.sum()` không phải snapshot tuyến tính hóa giống `AtomicLong.get()` trong mọi tình huống đồng thời.

## 16. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Mọi thread BLOCKED đều deadlock | BLOCKED chỉ cho biết đang chờ monitor; cần xác định chu trình |
| Deadlock luôn làm CPU cao | Thread trong deadlock thường chờ và có thể dùng rất ít CPU |
| CPU cao nghĩa là livelock | Cũng có thể là tính toán nặng, spin hoặc tải hợp lệ; cần kiểm tra completion |
| Timeout tự sửa deadlock | Retry đồng bộ có thể chuyển deadlock thành livelock |
| Fair lock bảo đảm không starvation | Fairness của lock không bảo đảm CPU scheduling hoặc mọi tài nguyên |
| Tăng thread pool luôn tăng throughput | Có thể tăng contention, queue và starvation |
| Thread dump một lần đủ kết luận starvation | Cần nhiều snapshot và metric tiến triển |
| ThreadMXBean phát hiện mọi logical deadlock | Nó chỉ phát hiện các dạng lock cycle trong phạm vi JVM hỗ trợ |
| ReentrantLock tự unlock khi exception | Phải gọi unlock trong finally |
| Giữ lock trong lúc I/O là vô hại | I/O kéo dài thời gian giữ lock và có thể tạo chu trình phụ thuộc |

## Ghi nhớ

Deadlock là chu trình chờ tài nguyên; ngăn nó bằng cách phá ít nhất một điều kiện cần, thường là áp đặt thứ tự lấy lock và tránh giữ lock khi gọi code bên ngoài. Livelock là hoạt động liên tục nhưng không tiến triển; backoff, jitter và giới hạn retry giúp giảm va chạm lặp lại. Starvation là một thread/task không được cấp đủ tài nguyên trong khi tác vụ khác vẫn chạy; cần xem fairness, pool và scheduler. Resource contention làm tăng thời gian chờ và giảm throughput; hãy xác định tài nguyên nghẽn trước khi tối ưu. Dùng thread dump và `ThreadMXBean` để tìm lock cycle, JFR để đo thời gian chờ, metric ứng dụng để theo dõi tiến triển và nhiều snapshot để phân biệt sự cố kéo dài với một lần chờ bình thường.

