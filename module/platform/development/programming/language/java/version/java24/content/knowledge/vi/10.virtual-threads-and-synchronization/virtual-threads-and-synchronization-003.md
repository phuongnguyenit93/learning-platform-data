# Hành vi `synchronized` và monitor khi virtual thread chặn trong JDK 24

> **Phạm vi — Virtual thread và `synchronized`.** Trong **JDK 24**, **JEP 491 — Synchronize Virtual Threads without Pinning** thay đổi cách JVM phối hợp *virtual threads* với **Java object monitors**. Virtual thread có thể nhả *carrier thread* trong các trường hợp chặn gắn với `synchronized` hoặc `Object.wait()` mà trước đây gây pinning. Đây là **cải tiến JVM đã phát hành chính thức**, không phải preview và không cần `--enable-preview`. Quy tắc đồng bộ của Java vẫn còn nguyên; JDK 24 không còn thuộc vòng cập nhật phổ biến vào **29/11/2026**, vì vậy ứng dụng dài hạn nên chạy trên dòng JDK còn được bảo trì, chẳng hạn **JDK 25 LTS** hoặc một bản mới hơn phù hợp.

## 1. Vấn đề mà JEP 491 giải quyết

**Virtual threads** đã trở thành tính năng chuẩn của Java từ **JDK 21 (JEP 444)**. Chúng cho phép mỗi tác vụ chặn I/O được biểu diễn bằng một `Thread` nhẹ, thay vì phải giữ một OS thread trong suốt thời gian chờ.

Khi virtual thread đang thực thi Java code, JVM **mount** nó lên một **carrier thread** (platform thread) để chạy. Nếu gặp một thao tác chặn mà JVM hỗ trợ, virtual thread có thể **unmount**, giải phóng carrier cho tác vụ khác. Lúc đủ điều kiện chạy tiếp, virtual thread có thể được mount trên **một carrier khác**.

**Pinning** xảy ra khi virtual thread đang chặn nhưng **không thể unmount**. Carrier và OS thread liên quan bị chiếm cho đến khi tình huống chặn kết thúc. Nếu nhiều virtual thread bị pin lâu và thường xuyên, hệ thống có thể thiếu carrier để phục vụ các tác vụ còn lại.

**Trước JDK 24**, một tình huống pinning phổ biến là gọi thao tác chặn **bên trong khối/phương thức `synchronized`**; chờ vào monitor đang bị chiếm cũng có thể giữ carrier. **Từ JDK 24**, JEP 491 loại bỏ nguyên nhân pinning do **Java monitors** trong các trường hợp thông thường.

| Tình huống | JDK 21–23 | JDK 24 trở lên có JEP 491 |
| --- | --- | --- |
| Virtual thread ngủ/chờ I/O hỗ trợ unmount khi đang giữ `synchronized` | Có thể **pin carrier** vì đang giữ monitor | Có thể **unmount dù vẫn giữ monitor** |
| Virtual thread bị chặn khi **tranh chấp để vào monitor** | Có thể làm carrier bị chặn | Có thể **unmount** trong khi chờ monitor |
| `Object.wait()` / chờ lấy lại monitor sau `notify` | Có hạn chế về carrier và khả năng mở rộng | Có thể **unmount** trong lúc chờ; vẫn tuân thủ giao thức `wait`/`notify` |
| Chặn khi có **native/JNI hoặc FFM frame** | Vẫn có thể pin | **Vẫn có thể pin**; JEP 491 không xử lý nguyên nhân này |
| Tranh chấp khóa, deadlock, khóa giữ quá lâu | Vẫn là rủi ro | **Vẫn là rủi ro**; JEP 491 không thay đổi tính loại trừ lẫn nhau |

Điểm then chốt: **“unmount được” không có nghĩa “monitor đã được nhả”**. Một virtual thread có thể ngừng chạy trên carrier nhưng **vẫn sở hữu monitor** trong khi chờ I/O hoặc ngủ ở bên trong `synchronized`.

## 2. Ba khái niệm cần tách bạch

### Carrier thread

Carrier là **platform thread** thực thi phần Java code của virtual thread khi virtual thread được mount. Một virtual thread không cố định vào một carrier trong toàn bộ vòng đời.

### Object monitor

Mỗi đối tượng Java thông thường có cơ chế **intrinsic monitor** dùng cho `synchronized`. Chỉ một thread tại một thời điểm được sở hữu monitor, với quy tắc **reentrancy**: cùng một thread đã giữ monitor có thể vào lại monitor đó.

Java cung cấp hai dạng cú pháp cơ bản:

```java
// Khóa monitor của LOCK.
synchronized (LOCK) {
    updateSharedState();
}

// Khóa monitor của this.
synchronized void updateSharedState() {
    // Chỉ một thread cùng lúc được chạy vào monitor của instance này.
}
```

Phương thức `static synchronized` dùng monitor của đối tượng `Class` tương ứng. `synchronized` cũng bảo đảm **happens-before** giữa việc unlock và lần lock tiếp theo trên cùng monitor; JEP 491 **không thay đổi Java Memory Model**.

### Pinning

Pinning là ràng buộc giữa **virtual thread và carrier** trong lúc virtual thread bị chặn. Nó khác hoàn toàn với việc sở hữu monitor:

- **Giữ monitor:** các thread khác phải chờ trước khi vào *cùng monitor*; đây là quy tắc khóa.
- **Pin carrier:** OS thread không thể nhận virtual thread khác trong thời gian chặn; đây là vấn đề khả năng mở rộng của cơ chế scheduling.
- **JEP 491:** làm giảm **pin carrier do monitor**, không loại bỏ nguyên tắc **giữ monitor**.

Một ứng dụng có thể **không còn pin carrier mà vẫn có throughput thấp** vì hàng trăm virtual thread xếp hàng sau cùng một monitor.

## 3. Luồng chạy khi virtual thread chặn trong `synchronized`

Giả sử một virtual thread vào khối:

```java
synchronized (lock) {
    Thread.sleep(200);
}
```

Trên **JDK 24 với JEP 491**, tình huống bình thường được diễn giải như sau:

1. Virtual thread **V1** đang mount trên carrier **C1**.
2. V1 vào monitor `lock` và sở hữu nó.
3. V1 gọi `Thread.sleep(200)`. Vì đây là thao tác chờ JVM có thể tạm dừng, V1 có thể **unmount** khỏi C1 **dù vẫn giữ monitor**.
4. C1 rảnh để chạy virtual thread khác. Tuy nhiên, virtual thread **V2** muốn vào **cùng monitor `lock`** vẫn phải đợi.
5. Khi hết thời gian ngủ, V1 được scheduler tiếp tục trên một carrier (có thể khác C1), thoát vùng `synchronized`, nhả monitor; V2 mới có thể vào monitor theo lịch của JVM.

```mermaid
sequenceDiagram
    participant V1 as Virtual thread V1
    participant M as Monitor lock
    participant C as Carrier C1
    participant V2 as Virtual thread V2
    V1->>C: Mount, chạy Java
    V1->>M: synchronized(lock) - lấy monitor
    V1-->>C: sleep - unmount
    Note over C: Carrier rảnh cho virtual thread khác
    V2->>M: Muốn vào cùng monitor
    M-->>V2: Chờ, chưa sở hữu monitor
    Note over V1,M: V1 vẫn sở hữu monitor khi đang ngủ
    V1->>C: Được scheduler resume (carrier bất kỳ)
    V1->>M: Thoát synchronized, nhả monitor
    M-->>V2: Có thể vào khi được JVM cấp monitor
```

Đây là **mô hình khái niệm**, không phải cam kết về carrier ID cụ thể hay thứ tự chính xác giữa nhiều waiter. Không suy ra rằng `Thread.sleep` luôn làm virtual thread unmount trong **mọi** call stack, vì **native frame** hoặc trạng thái JVM đặc biệt vẫn có thể gây pinning.

## 4. Tranh chấp để vào monitor: virtual thread không giữ OS thread chỉ vì phải đợi

Tình huống thứ hai: V1 đã giữ khóa `lock`, V2 chạy đến `synchronized (lock)` nhưng chưa thể vào.

```java
synchronized (lock) {
    // Chỉ thread đang sở hữu monitor được đi tiếp.
}
```

Từ JDK 24, JVM hỗ trợ virtual thread **chờ monitor ở trạng thái có thể unmount**, không cần chiếm carrier trong toàn bộ thời gian tranh chấp monitor Java thông thường. Khi monitor sẵn sàng và V2 được cho phép tiếp tục, scheduler có thể mount V2 để chạy.

Điều **không thay đổi**:

- V2 **không** được chạy vào vùng quan trọng trước khi có khóa.
- Monitor vẫn có tính loại trừ lẫn nhau.
- Không có hứa hẹn **fairness** hoặc thứ tự FIFO cho các virtual thread đang chờ.
- `synchronized` vẫn có thể trở thành nút nghẽn khi vùng quan trọng lớn hoặc rất nhiều thread tranh chấp.
- Một chương trình khóa không đúng thứ tự vẫn có thể **deadlock**.

Cần phân biệt **carrier không bị pin** với **tác vụ không phải chờ**: công việc vẫn phải chờ monitor, chỉ là các OS thread có thể được sử dụng hiệu quả hơn.

## 5. `Object.wait()`: nhả monitor, ngủ và lấy lại monitor

`Object.wait()` khác với `Thread.sleep()` trong `synchronized`.

| Hành vi | `Thread.sleep(...)` bên trong `synchronized` | `lock.wait(...)` |
| --- | --- | --- |
| Điều kiện gọi | Có thể gọi trong/ngoài `synchronized` | Thread hiện tại **phải đang sở hữu monitor của `lock`** |
| Monitor đang sở hữu | **Giữ nguyên** monitor khi ngủ | **Nhả monitor của `lock`** khi bắt đầu chờ |
| Thread khác được vào `lock` trong lúc chờ? | Không, nếu monitor vẫn do V1 giữ | Có, khi V1 đã nhả monitor và thread khác giành được nó |
| Khi kết thúc chờ | Tiếp tục sau `sleep`; monitor vẫn đang giữ nếu còn trong khối | Phải **lấy lại monitor của `lock`** trước khi `wait` trả về |
| Cơ chế JEP 491 | Có thể unmount thay vì pin | Có thể unmount trong quá trình wait/reacquire |
| Rủi ro cần chú ý | Giữ monitor lâu, làm thread khác đợi | Spurious wakeup, missed signal nếu viết sai điều kiện, interruption |

**Các quy tắc `wait`/`notify` không thay đổi** vì JEP 491:

- Chỉ được gọi `lock.wait()`, `lock.notify()`, `lock.notifyAll()` khi thread đang sở hữu **monitor của `lock`**; sai gây `IllegalMonitorStateException`.
- `wait()` nhả **monitor của đối tượng đang wait**; những monitor khác thread đang sở hữu không tự được nhả.
- Sau `notify` hoặc `notifyAll`, thread được đánh thức **chưa tiếp tục ngay** nếu chưa lấy lại được monitor.
- Cần dùng **vòng `while` kiểm tra điều kiện**, vì có *spurious wakeup* và vì điều kiện có thể thay đổi trước lúc lấy lại khóa.
- `InterruptedException` phải được xử lý có chủ đích; khi bắt lỗi và không truyền tiếp, thường nên khôi phục interrupt flag để caller thấy tín hiệu hủy.

### Ví dụ `wait`/`notifyAll` với hai virtual thread

Tạo `MonitorWaitDemo.java`:

```java
public class MonitorWaitDemo {
    private static final Object LOCK = new Object();
    private static boolean ready;

    public static void main(String[] args) throws InterruptedException {
        Thread waiter = Thread.ofVirtual().name("waiter").start(() -> {
            try {
                synchronized (LOCK) {
                    while (!ready) {
                        LOCK.wait();
                    }
                    System.out.println("Waiter: ready = " + ready);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println("Waiter bị hủy");
            }
        });

        Thread notifier = Thread.ofVirtual().name("notifier").start(() -> {
            try {
                Thread.sleep(100);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                return;
            }
            synchronized (LOCK) {
                ready = true;
                LOCK.notifyAll();
            }
        });

        waiter.join();
        notifier.join();
    }
}
```

Biên dịch/chạy trên JDK 24:

```sh
javac --release 24 MonitorWaitDemo.java
java MonitorWaitDemo
```

Kết quả dự kiến:

```text
Waiter: ready = true
```

Khi waiter gọi `LOCK.wait()`, nó **nhả monitor** để notifier có thể cập nhật `ready`; việc waiter chờ không buộc phải giữ một carrier chỉ vì đây là `Object.wait()` của Java. Thứ tự lên lịch chính xác không được bảo đảm, nhưng **vòng `while` và thay đổi biến `ready` dưới cùng monitor** khiến giao thức tránh mất thông báo trong ví dụ.

## 6. Ví dụ về giữ monitor quá lâu: đã hết pinning nhưng vẫn tuần tự

Tạo `SynchronizedContentionDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SynchronizedContentionDemo {
    private static final Object LOCK = new Object();
    private static int completed;

    public static void main(String[] args) throws Exception {
        List<Future<Integer>> futures = new ArrayList<>();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 10; i++) {
                futures.add(executor.submit(() -> {
                    synchronized (LOCK) {
                        Thread.sleep(50); // Ví dụ cố tình giữ monitor khi chờ.
                        return ++completed;
                    }
                }));
            }
            for (Future<Integer> future : futures) {
                future.get(); // Chờ và nhận exception của task, nếu có.
            }
        }

        System.out.println("completed = " + completed);
    }
}
```

Chạy:

```sh
javac --release 24 SynchronizedContentionDemo.java
java SynchronizedContentionDemo
```

Kết quả:

```text
completed = 10
```

Mặc dù có **10 virtual thread**, chỉ **một thread** tại một thời điểm ở trong monitor `LOCK`, và mỗi task giữ monitor trong khoảng 50 ms. Vì thế thời gian tổng thể dễ bị **tuần tự hóa** gần bằng tổng thời gian chờ cộng chi phí lên lịch. JEP 491 giúp **carrier không bị kẹt chỉ vì vùng monitor Java này**, nhưng **không khiến cùng một monitor cho phép nhiều thread truy cập đồng thời**.

### Cách cải thiện nếu việc chờ không cần khóa

Nếu phần chờ không dùng chung trạng thái cần bảo vệ, rút ngắn vùng quan trọng:

```java
int sequence;
synchronized (LOCK) {
    sequence = ++completed;
}

// Thao tác chờ/I/O mô phỏng thực hiện ngoài monitor.
Thread.sleep(50);
return sequence;
```

Đoạn trên minh họa hướng **giảm lock hold time**; đặt vào thân `Callable<Integer>` thay cho phần `synchronized` trong ví dụ. Nó cho phép các task thực hiện `sleep` đồng thời hơn, trong khi việc tăng `completed` vẫn được bảo vệ. Trong ứng dụng thật, chỉ tách thao tác ra ngoài vùng khóa khi **không phá bất biến, tính nguyên tử và thứ tự nghiệp vụ**.

## 7. Khi nào `synchronized` vẫn nên dùng và khi nào chọn `ReentrantLock`?

**JDK 24 không bắt buộc đổi mọi `synchronized` thành `ReentrantLock`.** Lời khuyên cũ “virtual thread bị pin trong synchronized nên phải thay hết” là **lỗi thời với JEP 491**.

Dùng `synchronized` khi:

- Bảo vệ trạng thái nhỏ, vùng quan trọng ngắn, giao thức đơn giản.
- Không cần chờ lock có timeout hoặc hủy bỏ khi chờ lock.
- Tính rõ ràng và kiểm tra bất biến quan trọng hơn tính năng quản lý khóa nâng cao.

Chọn `ReentrantLock` hoặc primitive đồng bộ khác khi **thật sự cần khả năng riêng của chúng**, như:

- `tryLock()`, `tryLock(timeout, unit)`, `lockInterruptibly()`.
- Một hoặc nhiều `Condition` với các hàng đợi chờ riêng.
- Trường hợp cần quan sát/kiểm soát chính sách khóa tường minh hoặc thiết kế lại granularity.

Ví dụ `ReentrantLock` hợp lệ:

```java
import java.util.concurrent.locks.ReentrantLock;

class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int count;

    int reserve() {
        lock.lock();
        try {
            return ++count;
        } finally {
            lock.unlock(); // Luôn nhả khóa, kể cả khi có exception.
        }
    }
}
```

`ReentrantLock` **không tự động làm chương trình nhanh hơn**, cũng không được dùng để che giấu việc giữ khóa qua lời gọi I/O dài. Chọn loại khóa dựa trên **hợp đồng đồng bộ** và số liệu tranh chấp thực tế.

## 8. Pinning nào vẫn còn sau JEP 491?

JEP 491 tập trung vào **Java object monitors**. Virtual thread vẫn có thể bị pin nếu call stack chứa **native method**, **JNI** hoặc lời gọi **Foreign Function & Memory API (FFM)** trong khi xảy ra thao tác chặn không thể unmount. Một số trạng thái nội bộ JVM, nhất là **class initialization**, có thể cũng ảnh hưởng khả năng unmount; biểu hiện cụ thể phụ thuộc JDK, VM implementation và patch version.

| Loại chặn | Nhận định với JDK 24+ |
| --- | --- |
| `Thread.sleep`/I/O hỗ trợ unmount bên trong **Java `synchronized`** | **Không bị pin chỉ vì monitor** |
| Tranh chấp để lấy **monitor Java** | Có thể unmount trong thời gian chờ |
| `Object.wait` trên monitor Java | Có thể unmount; quy tắc monitor và wait/notify vẫn giữ |
| Native/JNI/FFM frame đang hoạt động rồi gặp chặn | **Có thể pin**; cần đo |
| Một số đường class loading / class initialization | **Có thể giữ carrier** tùy đường thực thi/JDK |
| Blocking I/O không hỗ trợ unmount trên nền tảng cụ thể | Có thể vẫn chiếm platform thread; đo trên OS/JDK thực tế |
| CPU-bound loop | Không phải pinning do blocking; virtual thread không giúp tăng tốc xử lý CPU |

**Không được suy từ việc một stack trace có `synchronized` rằng JEP 491 không hoạt động.** Cần xem **nguyên nhân chặn, native frame, class initialization và JFR event**. Cũng không được kết luận một chương trình “không còn pinning” chỉ vì không thấy `jdk.VirtualThreadPinned` trong một lần chạy nhẹ; sự kiện có ngưỡng thời gian và yêu cầu workload phù hợp.

Đối với một hệ thống sử dụng thư viện mã nguồn gốc, JNI, FFM hoặc I/O đặc biệt, cần đánh giá với **bản JDK, nhà cung cấp và nền tảng đích** trước khi triển khai.

## 9. Quan sát pinning và monitor contention bằng JFR

**Java Flight Recorder (JFR)** là công cụ phù hợp để quan sát các virtual thread và những lần pinning còn tồn tại.

Các sự kiện hữu ích:

| JFR event | Ý nghĩa |
| --- | --- |
| `jdk.VirtualThreadPinned` | Virtual thread bị chặn **trong lúc đang pinned**; mặc định bật với ngưỡng khoảng **20 ms** |
| `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Thống kê vòng đời virtual thread; thường **tắt theo mặc định** để giảm overhead |
| `jdk.VirtualThreadSubmitFailed` | Thất bại khi scheduler không thể nhận/cấp lịch cho một tác vụ virtual thread |
| `jdk.JavaMonitorEnter` | Thời gian thread phải chờ để vào monitor đang tranh chấp |
| `jdk.JavaMonitorWait` | Hoạt động chờ monitor qua `Object.wait` |

`jdk.JavaMonitorEnter` và `jdk.JavaMonitorWait` giúp tìm **nút nghẽn monitor** ngay cả khi **không có pinning**. Khả năng lưu event, ngưỡng và fields cụ thể phụ thuộc **profile JFR của JDK**.

### Bắt bản ghi trong một lần chạy thử

```sh
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true SynchronizedContentionDemo
```

Đọc các sự kiện:

```sh
jfr summary virtual-threads.jfr

jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait virtual-threads.jfr
```

Khi ứng dụng đang chạy, có thể bắt ghi bằng `jcmd`:

```sh
jcmd <PID> JFR.start name=virtual-monitor duration=60s filename=virtual-monitor.jfr settings=profile
```

Thay `<PID>` bằng **PID thực** của JVM; thời gian ghi và cấu hình JFR có thể điều chỉnh. Một vài sự kiện có thể không xuất hiện do threshold hoặc cấu hình hiện hành; đây **không phải** bảo đảm không có chặn/pinning.

Khi JDK có các fields chi tiết, `jdk.VirtualThreadPinned` có thể chỉ rõ **blocking operation**, **pinned reason**, stack trace và **carrier thread**. Hãy ưu tiên dữ liệu JFR của JVM thực tế thay vì cố định một schema field cho mọi vendor/release.

### Cờ cũ đã lỗi thời

**Không dùng `-Djdk.tracePinnedThreads=full` hoặc `short` làm phương pháp chẩn đoán trên JDK 24+.** Đây là lựa chọn dành cho thế hệ JDK 21–23; JEP 491 loại bỏ cơ chế chẩn đoán này khi cải tiến monitor. Dùng **JFR** và công cụ thread dump hiện hành thay thế. Việc cờ cũ không còn in log **không chứng minh ứng dụng không bị pinning**.

## 10. Thread dump và cách phân biệt WAITING/BLOCKED/pinning

JDK 24 cung cấp thread dump cho cả virtual threads qua `jcmd`:

```sh
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Trong dump, tìm những virtual thread đang chờ I/O, đang chờ monitor hoặc đang chờ điều kiện. Sử dụng JSON nếu cần đưa vào công cụ phân tích.

Cần phân biệt:

- **Java thread state `BLOCKED`** thường chỉ ra thread đang chờ lấy intrinsic monitor; **không có nghĩa đang pin carrier**.
- **`WAITING`/`TIMED_WAITING`** mô tả điều kiện chờ; cũng **không tự cho biết** carrier đã được giải phóng hay chưa.
- **`jdk.VirtualThreadPinned`** của JFR cho biết sự kiện pinning vượt ngưỡng, và là nguồn phù hợp hơn để chẩn đoán carrier bị giữ.
- **JFR monitor contention** cho biết thời gian đợi monitor, là vấn đề độc lập với pinning.

Đối với một deadlock hoặc độ trễ cao, cần kết hợp dump, JFR, log nghiệp vụ và tình trạng các resource pool. Thread dump dành cho virtual threads có thể **không có đầy đủ** object addresses/monitor details như dump platform threads truyền thống; không giả định mọi công cụ phân tích thread dump cũ đều đã hiểu virtual threads.

## 11. Kiểm thử khả năng mở rộng sau khi nâng lên JDK 24+

Đánh giá dưới tải thực tế cần tách ít nhất **ba loại chỉ tiêu**:

| Vấn đề | Dấu hiệu | Cách đo |
| --- | --- | --- |
| **Carrier pinning** | Virtual threads chặn khi đang giữ carrier | `jdk.VirtualThreadPinned`, nguyên nhân/stack JFR, throughput khi tăng concurrency |
| **Monitor contention** | Nhiều task chờ cùng khóa, critical section quá dài | `jdk.JavaMonitorEnter`/`Wait`, thread dump, profiling |
| **Downstream/resource bottleneck** | Hết connection pool, file descriptor, rate limit, DB/socket và tăng p99 | Metric hệ thống, DB pool, queue length, timeout, error rate, request latency |

Một bộ thử nghiệm có ý nghĩa:

1. **Đường baseline:** chạy cùng mã với JDK cũ (nếu còn môi trường tương thích để thử), rồi JDK mới với cùng workload.
2. **Thời gian chặn trong monitor:** cho virtual thread ngủ/chờ I/O trong `synchronized` và quan sát `jdk.VirtualThreadPinned`; lưu ý vẫn có thể thấy monitor contention.
3. **Chờ lấy monitor:** tạo nhiều virtual thread vào cùng khóa để đo thời gian chờ monitor và quan sát không có pinning riêng do monitor.
4. **`Object.wait`/notify:** kiểm tra vòng `while`, timeout, interrupt, notify đúng monitor và việc reacquire khóa.
5. **Native/FFM:** nếu ứng dụng gọi thư viện native, tạo testcase chặn đại diện để xác minh pinning còn lại.
6. **Load test production-like:** kiểm thử hệ điều hành, container CPU quota, scheduler parallelism, số kết nối DB và tỉ lệ lỗi/timeout của downstream.

**Không cần dùng `jdk.virtualThreadScheduler.parallelism` làm “cờ sửa lỗi pinning”.** Đây là tùy chọn **chẩn đoán/tuning** phụ thuộc runtime; giảm parallelism có thể làm benchmark nhạy hơn với carrier bị giữ nhưng cũng làm sai lệch hiệu năng thực tế. Thông số hợp lý phải được quyết định từ workload, JVM và giới hạn tài nguyên.

## 12. Lựa chọn công nghệ và trạng thái tính năng hiện nay

Một số khái niệm trong hệ sinh thái Java 24 dễ bị nhầm trạng thái:

| Khả năng | Trạng thái trong JDK 24 | Hướng sử dụng |
| --- | --- | --- |
| Virtual threads (`Thread.ofVirtual`, executor per task) | **Tính năng chuẩn từ Java 21, JEP 444** | Dùng cho bài toán nhiều tác vụ chờ I/O |
| Synchronize Virtual Threads without Pinning | **Cải tiến JVM trong JDK 24, JEP 491** | Không cần bật preview; nâng JDK để nhận cải tiến |
| `synchronized` và `Object.wait/notify` | **Cơ chế Java tiêu chuẩn từ lâu** | Giữ đúng khóa, happens-before và giao thức wait/notify |
| Scoped Values / Structured Concurrency | Có API preview trong JDK 24 | Kiểm tra trạng thái riêng theo JDK đích; không cần chúng để dùng JEP 491 |
| Stream Gatherers / Class-File API | **Final trong Java 24** | API chuẩn riêng, không điều khiển pinning monitor |
| AOT / mật mã hậu lượng tử | Các khả năng JVM/JDK/API độc lập | Cần xét cờ, provider và JDK thực tế, không liên quan trực tiếp monitor |

**Chọn phiên bản triển khai:** Java 24 là dòng non-LTS phát hành tháng 03/2025 và đã kết thúc đợt cập nhật thông thường trong năm 2025. Nếu mục tiêu là dùng JEP 491 lâu dài, chọn **JDK 25 LTS hoặc một bản còn được bảo trì** với cập nhật bảo mật và xác minh nhà phân phối có hỗ trợ phù hợp. Đừng giữ JDK 24 chỉ vì cải tiến `synchronized` đã được đưa vào bản đó.

Các JDK có **VM implementation** khác nhau có thể có lộ trình hỗ trợ chi tiết khác nhau; đối với trường hợp nhạy về carrier/pinning, **không dùng tên “JDK 24” làm bằng chứng rằng tất cả bản phân phối đều có cùng bản vá và hành vi vận hành**.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “`synchronized` luôn pin virtual thread.” | Lỗi thời với **JDK 24+ có JEP 491** trong các trường hợp monitor Java thông thường |
| “Khi unmount, khóa cũng được thả.” | **Sai**: giữ monitor trong `synchronized` qua `sleep`/I/O; chỉ `Object.wait` nhả monitor đang wait |
| “Không pin thì không còn tranh chấp khóa.” | **Sai**: thread vẫn chờ khi monitor đang được sở hữu |
| “Dùng `ReentrantLock` sẽ luôn nhanh hơn.” | Không có bảo đảm; phải xét nghiệp vụ và đo contention |
| “`Thread.State.BLOCKED` nghĩa là carrier bị pin.” | Hai khái niệm khác nhau |
| “Không có sự kiện JFR pinned nghĩa là không có pinning.” | JFR phụ thuộc ngưỡng, cấu hình và tải |
| “Mọi thao tác native cũng unmount từ Java 24.” | **Sai**: JNI/FFM và một số trạng thái VM vẫn có thể giữ carrier |
| “Phải bật `--enable-preview` để dùng JEP 491.” | **Sai**: đây là thay đổi JVM chính thức từ Java 24 |
| “Cờ `jdk.tracePinnedThreads` vẫn là phương pháp nên dùng trên Java 24.” | Cờ chẩn đoán cũ đã bị loại bỏ; dùng JFR |
| “Virtual threads làm xử lý CPU nhanh hơn.” | Chúng chủ yếu tăng khả năng phục vụ đồng thời **khi tác vụ chờ**, không tăng tốc tính toán CPU |

## 14. Checklist khi review code và vận hành

- [ ] Biết môi trường dùng **JDK 24+ đã tích hợp JEP 491**, đồng thời thuộc dòng **còn được cập nhật** khi chạy production.
- [ ] Đã xác định **monitor nào** đang giữ, thread nào đang chờ, và có thể có native/FFM frame trên stack hay không.
- [ ] Không tự động thay hết `synchronized` bằng `ReentrantLock`; giữ thiết kế đơn giản nếu đúng.
- [ ] Đã giảm thời gian giữ khóa ở nơi có contention thực tế, tránh I/O không cần thiết trong vùng quan trọng.
- [ ] `Object.wait` nằm trong `synchronized` trên đúng object, dùng `while` kiểm tra điều kiện và xử lý interrupt.
- [ ] Có **JFR** `jdk.VirtualThreadPinned` và các sự kiện monitor phù hợp, thay vì dựa vào cờ `jdk.tracePinnedThreads` cũ.
- [ ] Đã thử dưới tải thực, xem **throughput, p95/p99 latency, connection pool, timeouts**, CPU và carrier saturation.
- [ ] Với native library, FFM hoặc các đường class initialization, đã kiểm tra các trường hợp pinning còn lại.
- [ ] Không dùng virtual threads như một pool cố định để giới hạn tài nguyên; dùng **`Semaphore`**, connection pool hoặc rate limiter đúng nhu cầu.
- [ ] Đã kiểm thử chính xác trên **JDK vendor/patch, OS và container** mà hệ thống sẽ triển khai.

## Tài liệu tham khảo chính thức

- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — thiết kế và thay đổi monitor trong JDK 24.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — virtual threads là tính năng chuẩn từ Java 21 và khái niệm pinning.
- [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — carrier, unmount, pinning còn lại, JFR, thread dump và hướng dẫn sử dụng.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html) — xác nhận hướng dẫn chẩn đoán và triển khai trên dòng LTS mới.
- [Oracle Java 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) — thông tin chẩn đoán `jdk.VirtualThreadPinned` và các trường chi tiết.
- [Java SE 24 API — `Object.wait`/`notify`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Object.html) — quan hệ monitor, wait set, notify/reacquire, interruption.
- [Java SE 24 API — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — các thao tác `Thread.ofVirtual()`, `sleep`, `join`.
- [Java SE 24 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html) — các chế độ lock, timeout và interruption.
- [Oracle JDK 24 — `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — tạo JFR và thread dump.
- [Oracle JDK 24 — `jfr`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jfr.html) — xuất/đọc các sự kiện Flight Recorder.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — đối chiếu hỗ trợ và vòng đời JDK khi chọn bản triển khai.
