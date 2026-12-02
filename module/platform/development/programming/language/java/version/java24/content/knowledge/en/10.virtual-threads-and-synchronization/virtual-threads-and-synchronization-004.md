# Object.wait, tranh chấp monitor và tác động tới khả năng mở rộng

> **Chương:** Virtual thread và synchronized · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học nghiên cứu cách `Object.wait` và Java monitor hoạt động với virtual threads, thay đổi quan trọng của **JEP 491 trong JDK 24**, các nút thắt vẫn còn sau khi loại bỏ monitor pinning và cách kiểm tra bằng Java Flight Recorder (JFR). Những kiến thức này còn áp dụng trên JDK mới như 25/26/27; cần kiểm tra phiên bản JVM **đang chạy** trước khi kết luận về khả năng mở rộng.

## 1. Kết luận quan trọng trước khi đọc mã

**JEP 491 — Synchronize Virtual Threads without Pinning** được tích hợp chính thức trong **JDK 24**. Khi virtual thread phải chờ để vào một `synchronized` block/method, đang chờ `Object.wait()` hoặc thực hiện một thao tác chặn có hỗ trợ unmount trong `synchronized`, JVM **thông thường có thể tháo (unmount) virtual thread khỏi carrier thread**. Carrier là platform thread được JVM dùng để thực thi virtual thread; sau khi unmount, carrier có thể phục vụ virtual thread khác.

Tuy nhiên, **JEP 491 không bỏ mutual exclusion**: cùng một monitor chỉ cho một thread giữ lock tại một thời điểm. Một vùng `synchronized` chậm hoặc một monitor bị tranh chấp mạnh vẫn làm giảm throughput và tăng latency, ngay cả khi không còn chiếm carrier.

| Hiện tượng | Java 21–23 | **Java 24 trở đi** | Cách đọc đúng |
| --- | --- | --- | --- |
| Virtual thread chờ vào monitor đang bị giữ | Có thể chặn carrier vì **monitor pinning** | Thông thường **unmount**, carrier được dùng tiếp | **Tranh chấp monitor vẫn tồn tại**; chỉ cách chờ thay đổi |
| Virtual thread thực hiện blocking operation bên trong `synchronized` | Thường bị pin vì giữ monitor | Bình thường có thể unmount, dù **vẫn giữ lock** | Carrier được nhường nhưng các thread cần cùng monitor phải tiếp tục chờ |
| Virtual thread gọi `Object.wait()` đúng quy tắc | Có hạn chế unmount; scheduler có cơ chế bù carrier trong một số trường hợp | **Chờ monitor thông thường có thể unmount** | `wait` vẫn phải nhả monitor nhận và chiếm lại trước khi trả về |
| Blocking trong native/foreign frame hoặc một số đường đi VM | Có thể pin | **Vẫn có thể pin** | Không suy từ tên `Object.wait`/`synchronized` mà phải xem **nguyên nhân** |
| CPU-bound loop hoặc critical section làm CPU bận | Giữ carrier khi đang chạy | Vẫn giữ carrier khi đang chạy | Đây có thể là **CPU saturation**, không nhất thiết là pinning |

Nguồn xác nhận: [Oracle — Significant Changes JDK 24 (JEP 491)](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle — Virtual Threads JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Inside Java — Java 24 Stops Pinning Virtual Threads (Almost)](https://inside.java/newscast/80/) và [JEP 491](https://openjdk.org/jeps/491).

**Không còn phù hợp** khi phát triển trên JDK 24+ là lời khuyên cũ “hễ có `synchronized` là virtual thread luôn pin; phải thay toàn bộ bằng `ReentrantLock`”. Hãy đo **thời gian chờ monitor**, **thời gian giữ lock**, **pinning còn sót lại** và **giới hạn tài nguyên downstream** trước khi sửa. JEP 491 là **thay đổi triển khai JVM đã được đưa vào bản phát hành**, không phải một preview API và không yêu cầu `--enable-preview`.

## 2. Phân biệt carrier, monitor, contention, waiting và pinning

Virtual thread vẫn là một `Thread` Java. Nó được JVM **mount** lên platform thread (carrier) khi cần chạy mã; khi một phép chờ được runtime hỗ trợ, JVM có thể **unmount** nó để giải phóng carrier. Đừng nhầm số lượng virtual threads với số carrier hoặc số lõi CPU.

| Khái niệm | Ý nghĩa | Có thể xảy ra dù JEP 491 đã sửa pinning? |
| --- | --- | --- |
| **Carrier** | Platform thread thực thi virtual thread trong thời gian nó được mount | Có |
| **Monitor** | Cơ chế lock nội tại của một object, dùng qua `synchronized`; gắn với wait set | Có |
| **Monitor contention** | Một thread muốn vào monitor nhưng đang có thread khác giữ | **Có**, vì lock vẫn độc quyền |
| **`Object.wait`** | Thread đang giữ monitor **nhả monitor của đúng object đó**, đợi notify/interrupt/timeout và phải chiếm lại monitor trước khi tiếp tục | Có |
| **Pinning** | Virtual thread bị chặn nhưng **không thể unmount**, nên chiếm giữ carrier | Vẫn có thể xảy ra vì native/VM frames và một số trường hợp đặc biệt |
| **CPU-bound work** | Thread đang tính toán thay vì chờ I/O hoặc đồng bộ | Có; virtual threads không làm phép tính nhanh hơn |
| **Backpressure** | Giới hạn số công việc/tài nguyên được phép xử lý cùng lúc | Vẫn cần, nhất là khi lượng virtual threads rất lớn |

### Trạng thái thread không phải nguyên nhân pinning

Một virtual thread có thể ở trạng thái `BLOCKED` (đợi chiếm monitor), `WAITING` hoặc `TIMED_WAITING` (đợi sự kiện) nhưng **không giữ carrier** trên JDK 24+. Ngược lại, một phép chờ có vẻ bình thường có thể pin nếu stack có native/VM frame không thể unmount.

`Thread.State` giúp xác định loại chờ, **không tự chứng minh** carrier đang bị giữ. Muốn biết pinning phải xem **JFR event và stack trace**, kết hợp đo contention và throughput.

```mermaid
flowchart TD
    A["Virtual thread đang chạy trên carrier"] --> B{"Thao tác tiếp theo"}
    B -- "Chạy CPU" --> C["Tiếp tục dùng carrier để tính toán"]
    B -- "Chờ monitor hoặc Object.wait" --> D{"JDK 24+ và không có nguyên nhân cản unmount?"}
    D -- "Có" --> E["Virtual thread unmount; carrier phục vụ việc khác"]
    D -- "Không" --> F["Có thể pin; tìm pinnedReason trong JFR"]
    B -- "Chờ I/O hỗ trợ unmount" --> G["Virtual thread unmount; giải phóng carrier"]
    E --> H["Được đánh thức/chạy lại; nếu cần thì phải chiếm monitor"]
    F --> I["Phân tích native/VM frame, class initialization và JDK vendor"]
```

## 3. Ngữ nghĩa chuẩn của `Object.wait` chưa thay đổi

`Object.wait()`, `wait(long)`, `wait(long,int)`, `notify()` và `notifyAll()` vẫn là các phương thức liên quan trực tiếp tới **monitor của object gọi phương thức**. JEP 491 thay cách JVM quản lý việc chờ của virtual thread; **không thay đổi hợp đồng đồng bộ của Java**.

### 3.1. Quy tắc bắt buộc

1. **Phải sở hữu monitor của đúng object.** `lock.wait()`, `lock.notify()` và `lock.notifyAll()` thường phải nằm trong `synchronized(lock)`; nếu không, có thể nhận `IllegalMonitorStateException`.
2. **`wait` nhả mọi lần chiếm monitor của chính `lock`**, đưa thread vào wait set của `lock`. Nó **không** tự nhả những monitor của object khác mà thread đang giữ.
3. Một thread khác thay đổi điều kiện rồi gọi `notify()` hoặc `notifyAll()` trên **cùng object**. `notify` chọn một waiter tùy ý, `notifyAll` đánh thức tất cả waiters đủ điều kiện.
4. Thread vừa được đánh thức **chưa lập tức chạy qua `wait`**: nó phải chiếm lại monitor của `lock`. Nếu notifier vẫn giữ monitor hoặc có nhiều thread tranh lock, waiter tiếp tục chờ.
5. Wakeup có thể do **notification**, **timeout**, **interrupt** hoặc **spurious wakeup**. Vì thế, **luôn kiểm tra điều kiện bằng `while`**, không dùng một `if` đơn giản.
6. `InterruptedException` được ném sau khi lock đã được chiếm lại theo đặc tả và trạng thái interrupt đã được xóa khi ném; mã gọi cần quyết định hủy công việc hoặc khôi phục interrupt ở tầng phù hợp.

Nguồn: [Java SE 27 — `Object.wait` và `notifyAll`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html), [Java Language Specification `17.2 — Wait Sets and Notification](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.2).

### 3.2. Trình tự đúng khi một virtual thread đợi tín hiệu

```text
Consumer (virtual thread)                 Producer (platform hoặc virtual thread)
-------------------------------------     ---------------------------------------
synchronized(monitor) {                   ...
  while (!ready) {                        synchronized(monitor) {
    monitor.wait();  ---- nhả monitor -->    ready = true;
    [unmount carrier thông thường]          monitor.notifyAll();
  }                                         } ---- nhả monitor
  // chiếm lại monitor trước khi đi tiếp     |
}                                         Consumer được cạnh tranh lấy monitor
                                          và kiểm tra lại ready
```

`monitor.notifyAll()` **không** phải cơ chế “lưu sự kiện để dùng sau”. Nếu chưa có waiter, thông báo đó có thể không đánh thức ai; vì vậy trạng thái `ready` hoặc dữ liệu công việc phải được lưu trong biến/tập dữ liệu **được bảo vệ bằng cùng monitor**. Khi producer thay `ready` và thoát `synchronized`, consumer chiếm lại monitor sẽ quan sát được cập nhật theo quy tắc **happens-before** của Java Memory Model.

`wait(0)` nghĩa là chờ **không giới hạn thời gian**, không phải đợi 0 mili giây. Với `wait(timeout)`, thời gian chỉ là giới hạn chờ; sau khi được đánh thức/timeout, thread vẫn phải chờ **chiếm lại monitor**, nên tổng thời gian trả về có thể dài hơn timeout.

## 4. Thực hành: `Object.wait` trên virtual threads sau JDK 24

Ví dụ tự chứa không dùng preview, chỉ dùng các API chuẩn (virtual threads được chuẩn hóa từ Java 21, và JEP 491 thay đổi hành vi JVM từ Java 24).

Tạo file `VirtualWaitDemo.java`:

```java
public class VirtualWaitDemo {
    static final class Gate {
        private final Object monitor = new Object();
        private boolean open; // Mọi truy cập đều giữ monitor, không cần volatile riêng.

        void awaitOpen() throws InterruptedException {
            synchronized (monitor) {
                while (!open) {
                    monitor.wait();  // Nhả monitor; JDK 24+ có thể unmount carrier.
                }
            }
        }

        void open() {
            synchronized (monitor) {
                open = true;
                monitor.notifyAll();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Gate gate = new Gate();

        Thread consumer = Thread.ofVirtual().name("consumer").start(() -> {
            try {
                gate.awaitOpen();
                System.out.println("Consumer: điều kiện đã thỏa");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Consumer bị hủy");
            }
        });

        Thread producer = Thread.ofVirtual().name("producer").start(() -> {
            try {
                Thread.sleep(100); // Chỉ tạo chút độ trễ để quan sát.
                gate.open();
                System.out.println("Producer: đã mở");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.join();
        consumer.join();
    }
}
```

Biên dịch và chạy trên JDK **24 hoặc mới hơn**:

```text
java -version
javac -version
javac --release 24 VirtualWaitDemo.java
java VirtualWaitDemo
```

Hai thông báo có thể xuất hiện theo thứ tự khác nhau, tùy scheduler. Điều quan trọng là `consumer` **không bao giờ đi tiếp trước khi `open == true`** và không bị mất tín hiệu kể cả nếu producer chạy trước consumer vào `wait`.

**Không suy** rằng sau khi thấy ví dụ hoạt động, mọi lần `Object.wait` đều không pin: nếu trong đường gọi có native/VM frame, JVM vẫn có thể bị hạn chế unmount. Phép thử trong một JVM cụ thể nên được đối chiếu với JFR khi đánh giá pinning.

### 4.1. Ví dụ sai: dùng `if` và trông chờ `notify` là điều kiện

```java
synchronized (monitor) {
    if (!ready) {
        monitor.wait();  // Sai: spurious wakeup hoặc waiter khác đổi điều kiện.
    }
    consume(); // Có thể chạy khi ready vẫn false.
}
```

Sửa thành:

```java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }
    consume();
}
```

Tương tự, `notify()` chỉ đánh thức **một waiter tùy ý**, không nhất thiết thread mong muốn. Với nhiều điều kiện khác nhau trên cùng monitor, `notifyAll()` + vòng lặp điều kiện thường đúng đắn hơn, dù tạo nhiều wakeup và tranh chấp. Nếu cần các hàng đợi điều kiện riêng, cân nhắc `Condition`.

### 4.2. Ví dụ sai: gọi `wait` không sở hữu monitor

```java
Object monitor = new Object();
monitor.wait(); // IllegalMonitorStateException, cả virtual và platform thread.
```

Không thể khắc phục bằng cách bật `--enable-preview` hoặc tăng số carrier; đây là **lỗi giao thức đồng bộ**.

## 5. Điểm dễ nhầm: `wait` nhả monitor, `sleep` không nhả monitor

Xét hai đoạn mã:

```java
// A. Nhả monitor trong lúc chờ; thread khác có thể vào sửa trạng thái.
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
}
```

```java
// B. Giữ monitor trong suốt thời gian ngủ.
synchronized (lock) {
    Thread.sleep(1_000);
}
```

Trong **A**, `wait` nhả monitor của `lock`. Trên JDK 24+, virtual thread thường cũng có thể **unmount**, vì vậy thread khác có thể lấy `lock`, thay `ready` và gọi `notifyAll`.

Trong **B**, `Thread.sleep` chỉ nhường thời gian chạy, **không hề nhả lock**. Trên JDK 24+, virtual thread đang sleep có thể **unmount khỏi carrier** nhưng vẫn giữ monitor. Mọi thread khác cần cùng `lock` phải chờ gần một giây. Vì vậy, bỏ được pinning **không đồng nghĩa** vùng `synchronized` trở nên song song.

### 5.1. Monitor lồng nhau: `wait` chỉ nhả monitor được gọi

```java
Object outer = new Object();
Object inner = new Object();

synchronized (outer) {
    synchronized (inner) {
        inner.wait();   // Nhả inner, NHƯNG vẫn giữ outer.
    }
}
```

Nếu thread phát tín hiệu cần `outer` để thực thi, chương trình có thể bị **kẹt do cấu trúc lock**, dù carrier được giải phóng. Thiết kế lại phạm vi lock hoặc giao thức phối hợp; không tăng số virtual threads để sửa lỗi logic này.

## 6. Tranh chấp monitor vẫn hạn chế throughput

JEP 491 loại bỏ phần lớn **carrier pinning do monitor**, nhưng một monitor dùng chung vẫn biến vùng tới hạn thành hàng đợi tuần tự.

Giả sử mỗi yêu cầu giữ **cùng một monitor** trong 100 ms. Với N yêu cầu đến gần như đồng thời, chỉ một yêu cầu được vào; thời gian xử lý có thể xấp xỉ N × 100 ms nếu đoạn giữ monitor là bước chi phối. Khi mỗi yêu cầu có **monitor độc lập**, đoạn chờ kiểu `Thread.sleep` có thể diễn ra đồng thời; nhưng kết quả thực phụ thuộc cấu hình JVM, CPU, bộ nhớ, scheduler và downstream.

Thử nghiệm minh họa (không coi là benchmark chuẩn):

```java
public class MonitorContentionDemo {
    static long runCase(int count, boolean oneSharedMonitor)
            throws InterruptedException {
        Object shared = new Object();
        Thread[] tasks = new Thread[count];
        long start = System.nanoTime();

        for (int i = 0; i < count; i++) {
            Object monitor = oneSharedMonitor ? shared : new Object();
            tasks[i] = Thread.ofVirtual().start(() -> {
                synchronized (monitor) {
                    try {
                        Thread.sleep(100); // Giữ monitor trong lúc ngủ.
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });
        }

        for (Thread task : tasks) {
            task.join();
        }
        return (System.nanoTime() - start) / 1_000_000;
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println("Một monitor: " + runCase(30, true) + " ms");
        System.out.println("Mỗi task một monitor: " + runCase(30, false) + " ms");
    }
}
```

```text
javac --release 24 MonitorContentionDemo.java
java MonitorContentionDemo
```

Thời gian của **một monitor** thường lớn hơn rõ rệt, vì 30 đoạn 100 ms gần như phải tuần tự; số liệu cụ thể không cố định. **Không** dùng kết quả làm bằng chứng pinning: JVM có thể nhường carrier trong lúc từng task đang ngủ, còn bottleneck là monitor **bị giữ độc quyền**.

Cách cải thiện phải dựa trên lý do cần lock:

- Giữ critical section **ngắn**, chỉ bảo vệ thao tác đọc/ghi state thực sự cần nguyên tử; đưa I/O chậm ra ngoài lock **nếu tính đúng đắn cho phép**.
- Phân tách monitor theo khóa nghiệp vụ khi các nhóm dữ liệu **thực sự độc lập** (ví dụ theo từng tài khoản hoặc partition).
- Dùng cấu trúc đồng thời như `ConcurrentHashMap`, `LongAdder`, `BlockingQueue` khi phù hợp mô hình truy cập.
- Nếu cần tuần tự theo một thực thể, **chấp nhận giới hạn song song của thực thể đó** và dùng bounded queue/backpressure để không chất đầy lượng công việc đang chờ.
- Kiểm tra thời gian giữ lock và phụ thuộc downstream trước khi đổi loại lock.

Không thay `synchronized` bằng `ReentrantLock` chỉ với hy vọng đoạn tới hạn biến thành song song; cả hai đều chỉ cho một thread giữ cùng lock tại một thời điểm.

## 7. Pinning còn lại sau JEP 491 và cách diễn giải JFR

**Normal-case `Object.wait` trên JDK 24+ không bị pin chỉ vì nó liên quan monitor.** Nhưng JFR vẫn có thể ghi sự kiện `jdk.VirtualThreadPinned` với `blockingOperation="Object.wait"` hoặc `"Contended monitor enter"` khi không thể unmount vì **một nguyên nhân khác trong stack hoặc VM**.

Các trường hợp cần phân tích:

| Tình huống | Cách hiểu đúng từ JDK 24 trở đi |
| --- | --- |
| `Object.wait` đơn thuần, không có frame đặc biệt | Thường unmount; không mặc định là pinning |
| Contended `synchronized` thuần Java | Thường unmount; lock contention vẫn có thể làm chậm ứng dụng |
| Native method/JNI hoặc foreign function gọi ngược vào Java rồi block | Có thể không unmount vì **native frame** trên stack |
| Truy cập class đang được thread khác khởi tạo hoặc một số đường gọi VM | Có thể xảy ra **VM pinning**; quan sát `pinnedReason` |
| CPU loop lâu không có điểm chờ | Carrier bận làm việc, không nhất thiết sinh `jdk.VirtualThreadPinned` |
| Nhiều thread đang chờ connection pool hoặc semaphore | Có thể không pin nhưng vẫn thiếu tài nguyên/hàng đợi dài |

Trên Java 27, tài liệu Oracle minh họa JFR event có các trường `duration`, `blockingOperation`, `pinnedReason`, `carrierThread`, `eventThread` và `stackTrace`. Ví dụ mang tính minh họa:

```text
jdk.VirtualThreadPinned {
    duration = 150 ms
    blockingOperation = "Object.wait"
    pinnedReason = "Native or VM frame on stack"
    carrierThread = "ForkJoinPool-1-worker-4"
    stackTrace = [ ... ]
}
```

Đọc ví dụ trên là **“virtual thread gọi Object.wait trong khi một native/VM frame ngăn unmount”**; không kết luận “JEP 491 thất bại với mọi `Object.wait`”. Quan sát phụ thuộc JDK/vendor/build và đường chạy thực tế, nhất là khi ứng dụng dùng thư viện JNI, FFM, driver native hoặc code ở vùng khởi tạo lớp.

Nguồn: [Oracle — Virtual Threads Java 27, JFR Pinning Examples](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Oracle — Significant Changes JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

### 7.1. Công cụ phù hợp: JFR thay cho cờ debug pinning cũ

Hướng dẫn Java 21–23 đôi khi dùng `-Djdk.tracePinnedThreads=full`. **Cờ đó đã bị bỏ trong JDK 24** và không phải công cụ chẩn đoán pinning cho JVM hiện hành. Dùng JFR:

```bash
# Bắt đầu ứng dụng cùng flight recording (ví dụ tên artifact tùy dự án).
java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true \
     -jar app.jar

# Sau khi ứng dụng kết thúc, đọc các sự kiện đã được ghi:
jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait \
    monitor.jfr
```

Trên **Windows PowerShell**, có thể viết lệnh `java -XX:StartFlightRecording=filename=monitor.jfr,settings=profile,dumponexit=true -jar app.jar` trên một dòng để tránh khác biệt ký tự tiếp dòng. Tên tệp và đường dẫn cần phù hợp quyền ghi của ứng dụng.

Các event chính:

- **`jdk.VirtualThreadPinned`**: virtual thread đã chiếm carrier trong lúc bị chặn; xem **duration + blockingOperation + pinnedReason + stackTrace**. Trong cấu hình JFR mặc định của JDK, event thường được ghi khi kéo dài **từ khoảng 20 ms**; không có event **không chứng minh** không có pinning ngắn hơn ngưỡng.
- **`jdk.JavaMonitorEnter`**: hỗ trợ phân tích thời gian đợi **vào monitor bị tranh chấp**. Đây là tín hiệu về **lock contention**, không đồng nghĩa `jdk.VirtualThreadPinned`.
- **`jdk.JavaMonitorWait`**: theo dõi việc chờ `Object.wait`; thời gian đợi notification/timeout **không tự động là carrier pinning**.
- **`jdk.VirtualThreadSubmitFailed`**: nếu xuất hiện, xem vấn đề tài nguyên/lập lịch; không dùng số event này làm thước đo pinning đơn lẻ.

Nếu cần xem thread dump trong quá trình ứng dụng đang chạy:

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

`<PID>` là ID tiến trình Java; shell cần thay bằng số thực. Dump gồm thông tin virtual threads và có thể có lock details, nhưng **không phải ảnh chụp đồng nhất tức thời** và lệnh `Thread.dump_to_file` không tự phát hiện mọi deadlock. Đối chiếu nhiều snapshot/JFR khi hiện tượng chỉ xuất hiện dưới tải.

Nguồn: [Oracle Virtual Threads Java 27 — Debugging and JFR](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html), [Oracle JFR Troubleshooting Java 24](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html), [OpenJDK JFR Default Configuration](https://github.com/openjdk/jdk/blob/master/src/jdk.jfr/share/conf/jfr/default.jfc).

### 7.2. Bộ câu hỏi khi thấy tốc độ xử lý giảm

```mermaid
flowchart TD
    A["Throughput giảm hoặc p99 latency tăng"] --> B{"JFR ghi VirtualThreadPinned kéo dài?"}
    B -- "Có" --> C["Đọc pinnedReason, stack trace, JDK vendor/build"]
    C --> D["Điều tra native/VM frame và điểm block thực"]
    B -- "Không hoặc ít" --> E{"JavaMonitorEnter/Wait tăng mạnh?"}
    E -- "Có" --> F["Tìm monitor nóng, thời gian giữ lock, wakeup"]
    E -- "Không" --> G["Kiểm tra CPU, GC, connection pool, I/O, semaphore"]
    F --> H["Thu gọn vùng tới hạn/đổi thiết kế đồng bộ"]
    D --> I["Sửa đường native hoặc nâng version phụ thuộc nếu cần"]
    G --> J["Giới hạn tài nguyên, timeout và backpressure"]
```

**Quan trọng:** sự kiện pinning, lock contention và downstream saturation có thể cùng tồn tại. Nên đo cả **throughput, p95/p99 latency, số request in-flight, số lần chờ monitor, thời gian đợi connection pool, CPU và GC** trước và sau thay đổi.

## 8. Khi nào dùng `ReentrantLock`, `Condition` và các API đồng thời chuẩn?

`Object.wait` vẫn hợp lệ và có thể hoạt động tốt với virtual threads sau JDK 24. Tuy nhiên, ứng dụng mới nên chọn mức trừu tượng mô tả **đúng mục đích phối hợp**, thay vì viết thủ công mọi giao thức wait/notify.

| Nhu cầu | Lựa chọn | Điểm chú ý |
| --- | --- | --- |
| Bảo vệ cập nhật state nhỏ, ít tranh chấp | `synchronized` | Ngắn, dễ kiểm toán; từ JDK 24 không phải nguyên nhân pinning thông thường |
| Chờ một điều kiện gắn với monitor đơn giản | `Object.wait` + `while` + `notifyAll` | Bắt buộc giữ đúng monitor; xử lý interrupt, timeout, tín hiệu thất lạc |
| Nhiều hàng đợi điều kiện; lock interruptible; cần timeout lock | `ReentrantLock` + `Condition` | Dùng đúng `await`/`signalAll`, giữ `try/finally` để unlock |
| Producer–consumer có giới hạn hàng đợi | `BlockingQueue`, ví dụ `ArrayBlockingQueue` | Có backpressure, `put/take` hỗ trợ wait theo giao thức cao hơn |
| Chờ đúng một sự kiện hoàn tất | `CountDownLatch` hoặc `CompletableFuture` | Giảm nhu cầu viết logic `wait/notify` thủ công |
| Giới hạn đồng thời gọi dịch vụ | `Semaphore` + timeout/rate limit bên ngoài | Số virtual threads lớn **không** làm DB/API chịu được tải vô hạn |
| Bảo vệ counter cập nhật rất thường xuyên | `LongAdder`/atomic classes theo nhu cầu | Giảm tranh chấp một monitor toàn cục |

### 8.1. Cùng bài toán chờ điều kiện với `Condition`

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class ConditionGate {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition opened = lock.newCondition();
    private boolean ready;

    public void awaitOpen() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (!ready) {
                opened.await(); // Nhả ReentrantLock và chờ; sẽ chiếm lại trước khi trả về.
            }
        } finally {
            lock.unlock();
        }
    }

    public void open() {
        lock.lock();
        try {
            ready = true;
            opened.signalAll();
        } finally {
            lock.unlock();
        }
    }
}
```

`Condition.await` cũng cần vòng lặp vì có thể có spurious wakeup, và không được trộn `notifyAll` trên một monitor với `Condition.signalAll` trên lock khác rồi mong chúng đánh thức cùng hàng chờ. Cách chọn `Condition` là **quyết định thiết kế API và giao thức**, không phải bắt buộc chỉ để tránh monitor pinning trên JDK 24+.

### 8.2. Một hàng đợi có giới hạn thường thay thế tốt hơn wait/notify thủ công

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueueDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        Thread producer = Thread.ofVirtual().start(() -> {
            try {
                queue.put("event-1");  // Chờ nếu hàng đợi đã đầy.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread consumer = Thread.ofVirtual().start(() -> {
            try {
                System.out.println(queue.take()); // Chờ nếu hàng đợi rỗng.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        producer.join();
        consumer.join();
    }
}
```

`BlockingQueue` đã xử lý giao thức đồng bộ và lưu dữ liệu. Chọn capacity theo áp lực thực tế; production còn cần chính sách shutdown, timeout, lỗi và hủy. Không thay một hàng đợi bounded bằng một danh sách tăng vô hạn chỉ vì virtual threads nhẹ hơn platform threads.

## 9. Vì sao hết monitor pinning vẫn không có khả năng mở rộng vô hạn?

Virtual threads giảm chi phí của **một luồng công việc đang chờ**, nhưng **không** thay đổi định luật tài nguyên và thứ tự nghiệp vụ.

### 9.1. Ba giới hạn độc lập

1. **Mutual exclusion:** một monitor hoặc một `ReentrantLock` chung chỉ cho một thread trong vùng tới hạn. Nếu mỗi request cần giữ lock 50 ms, lock đó là điểm nghẽn ngay cả khi các thread chờ đã unmount.
2. **Downstream capacity:** một service DB có pool 20 kết nối không thể thực hiện hàng nghìn truy vấn DB đồng thời chỉ vì gọi bằng virtual threads. Số request chờ pool có thể tăng, làm p99 xấu đi và tăng timeout.
3. **CPU và bộ nhớ:** virtual threads không tăng số lõi CPU; stack, ThreadLocal, dữ liệu request và các đối tượng trong heap vẫn tiêu thụ tài nguyên. Số thread lớn quá có thể tăng áp lực GC.

### 9.2. Dùng giới hạn đồng thời cho tài nguyên thực

```java
import java.util.concurrent.Semaphore;

public class BoundedCalls {
    private final Semaphore permits = new Semaphore(20);

    public String fetch(String id) throws InterruptedException {
        permits.acquire();
        try {
            // Ví dụ: gọi một dịch vụ downstream có giới hạn năng lực.
            return callRemoteService(id);
        } finally {
            permits.release();
        }
    }

    private String callRemoteService(String id) {
        return "result-" + id; // Thay bằng client có timeout trong ứng dụng thật.
    }
}
```

`Semaphore` bảo vệ số call đang chạy, không phải kích cỡ pool carrier; thử nghiệm tải phải xác định `20` từ **khả năng của downstream**, không lấy mặc định. Với quy trình thực, thêm timeout cho cả bước chờ permit và I/O, giới hạn hàng đợi và xử lý hủy.

### 9.3. `--release` không thay đổi hành vi scheduler của runtime

Một ứng dụng được biên dịch bằng `javac --release 21` nhưng chạy trên **JDK 25** vẫn nhận hành vi monitor của **JVM 25** (đã có JEP 491). Ngược lại, class file target 24 không khiến **JVM 21** hỗ trợ major 68. Hãy xác nhận riêng:

```text
java -version
javac -version
java -XshowSettings:properties -version
```

Đối chiếu `java.home`, `java.vendor`, `java.version` và image/container đang chạy **thật**. Không dựa vào version cấu hình IDE hay Java compiler để kết luận về pinning ở server.

## 10. Kiểm thử có ý nghĩa trước và sau nâng JDK

Để đánh giá tác động JEP 491 một cách đáng tin cậy, cố định phần lớn biến môi trường rồi thay **runtime** khi so sánh. Không cần giới hạn test chỉ ở JDK 24: với hệ thống mới năm 2026, ưu tiên nhánh hỗ trợ như **JDK 25 LTS** và dùng JDK 21/23 chỉ làm baseline nếu có ứng dụng cũ.

| Kiểm thử | Kỳ vọng / điều phải đo |
| --- | --- |
| N virtual threads cùng `Object.wait` trên một gate chưa mở | Không tiêu thụ tương ứng N carrier chỉ để đợi; tiêu chí là monitor wait và pin events trên JDK thực |
| Producer gọi `notifyAll` sau khi đổi điều kiện | Waiters thức dậy, cạnh tranh chiếm monitor, kiểm tra lại `while`; không bỏ sót dữ liệu |
| Producer thông báo **trước** khi consumer vào `wait` | Consumer đọc `ready=true` rồi đi tiếp, không bị treo vì mất notification |
| Spurious wakeup / notification khi predicate vẫn false | Consumer tiếp tục chờ, không xử lý sai |
| Interrupt trong lúc consumer chờ | Consumer thoát đúng chính sách hủy, không nuốt interrupt |
| N virtual threads giữ **một monitor** để `sleep` | Thời gian tăng theo contention; pinning không phải nguyên nhân bắt buộc |
| N virtual threads giữ **monitor khác nhau** | Thời gian chờ có thể chồng lấn; xác nhận bằng measurement thay vì giả định |
| Native callback/VM frame có blocking | JFR có thể ghi `jdk.VirtualThreadPinned`; xem nguyên nhân |
| DB pool nhỏ hơn số request | Request đợi pool; đo latency, timeout và số kết nối |
| Mở/đóng JFR dưới cùng tải | Kiểm tra overhead chẩn đoán; không dùng số liệu từ các cấu hình benchmark không tương đương |

### Quy trình kiểm tra

1. **Chọn JVM thật:** ghi lại vendor, update level, OS/CPU và flags ảnh hưởng scheduler. Dùng JDK 25 LTS hoặc bản đang hỗ trợ khi xét triển khai mới.
2. **Tạo tải đại diện:** tỷ lệ I/O, số request in-flight, các vùng `synchronized` nóng, mô hình `wait/notify` và độ trễ downstream.
3. **Bật JFR khi cần điều tra:** ghi `jdk.VirtualThreadPinned`, `jdk.JavaMonitorEnter`, `jdk.JavaMonitorWait`, thời gian chặn I/O và stack trace.
4. **Phân loại bằng chứng:** carrier pinning, lock contention, CPU saturation, GC và nghẽn tài nguyên downstream là các nguyên nhân khác nhau.
5. **Thử một thay đổi nhỏ:** rút ngắn lock, sửa protocol, thêm backpressure hoặc xử lý native, rồi đo lại throughput/p99/CPU.
6. **Kiểm tra độ đúng:** chạy test về memory visibility, wakeup giả, interruption, timeout, shutdown và deadlock; cải thiện throughput không được làm mất tính đúng đắn.

## 11. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Nhiều virtual threads đang `BLOCKED` | Một monitor bị giữ lâu hoặc bị tranh chấp mạnh | Tìm lock nóng qua JFR/thread dumps; rút ngắn critical section, chia state nếu độc lập |
| Có `jdk.JavaMonitorWait` dài nhưng ít `jdk.VirtualThreadPinned` | Waiters đang chờ điều kiện; carrier có thể đã được nhường | Kiểm tra producer, predicate, notify/timeout và protocol; không kết luận pinning |
| `Object.wait` vẫn xuất hiện trong `jdk.VirtualThreadPinned` trên JDK 25/27 | Native/VM frame, class initialization hoặc trường hợp triển khai đặc biệt | Xem `pinnedReason`, `stackTrace`, vendor/build; lập test tái hiện |
| `Thread.sleep` bên trong `synchronized` làm chậm request khác | Sleep không nhả monitor | Thiết kế lại thời gian giữ lock; không dùng sleep làm cơ chế chờ điều kiện |
| `IllegalMonitorStateException` | `wait/notify` được gọi khi không sở hữu monitor của object tương ứng | Gom check/update/notify trong `synchronized(monitor)` đúng object |
| Consumer treo dù producer đã “gửi notify” | Dựa vào tín hiệu thay vì predicate lưu trạng thái; gọi sai monitor | Dùng `while` trên biến condition được lock bảo vệ, `notifyAll` khi cập nhật |
| Deadlock trong nested monitor | `wait(inner)` chỉ nhả `inner`, vẫn giữ `outer` | Phân tích thứ tự lock, phạm vi lock và đường gọi producer |
| Không thấy output từ `-Djdk.tracePinnedThreads` trên Java 24+ | Cờ chẩn đoán cũ đã bị gỡ | Dùng JFR `jdk.VirtualThreadPinned` |
| Tăng số virtual threads nhưng throughput không tăng | CPU, global monitor, DB pool, rate limit hoặc downstream saturation | Đo resource budgets, giới hạn đồng thời và thử tải |
| JFR không có pinned event | Không có pinning vượt ngưỡng của cấu hình ghi hiện tại hoặc chưa đúng cửa sổ tải | Kiểm tra cấu hình/threshold và nguồn sự kiện; **không** chứng minh tuyệt đối rằng pinning bằng 0 |

## 12. Câu hỏi ôn tập

**1. JEP 491 có loại bỏ việc phải giữ lock trong `synchronized` không?** Không. Nó thay cách virtual threads **chờ mà không giữ carrier**; mutual exclusion vẫn giữ nguyên.

**2. Một virtual thread gọi `Object.wait()` trên Java 25 có luôn pin carrier không?** Không. Với đường chờ monitor thông thường, JEP 491 cho phép unmount. Nhưng nếu đang có native/VM frame cản unmount, JFR vẫn có thể ghi pinning, kể cả với `blockingOperation="Object.wait"`.

**3. Vì sao `Thread.sleep` trong `synchronized` vẫn có thể gây latency lớn dù JVM đã sửa pinning?** Vì `sleep` không nhả monitor. Carrier có thể được giải phóng, nhưng các yêu cầu cần cùng monitor vẫn phải chờ.

**4. Vì sao `if (!ready) lock.wait()` nguy hiểm?** Vì spurious wakeups hoặc tranh chấp điều kiện; phải dùng `while (!ready) lock.wait()` và kiểm tra cùng monitor.

**5. Có nên thay mọi `synchronized` bằng `ReentrantLock` khi nâng lên JDK 25?** Không. Hãy đo monitor contention và chọn cấu trúc đồng bộ theo yêu cầu nghiệp vụ; JEP 491 đã xử lý nguyên nhân monitor pinning thông thường từ Java 24.

**6. Event JFR nào cho biết `Object.wait` đang chờ tín hiệu, và event nào chỉ riêng trường hợp bị pin?** `jdk.JavaMonitorWait` hỗ trợ quan sát chờ monitor; `jdk.VirtualThreadPinned` cho biết carrier không được nhường trong lúc bị chặn. Cần nhìn cả `pinnedReason` và stack trace.

## Tài liệu tham khảo chính thức

1. [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — thay đổi trong JDK 24, monitor enter và `Object.wait` không còn gây pinning thông thường.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận JEP 491 thuộc cải tiến JVM của Java 24.
3. [Oracle Java 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — carrier, pinning còn lại, `jdk.VirtualThreadPinned`, thread dumps và công cụ chẩn đoán hiện hành.
4. [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — ứng dụng virtual threads và JFR sau JEP 491.
5. [Java SE 27 — `Object.wait`, `notify`, `notifyAll`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html) — hợp đồng monitor, wait set, spurious wakeup, interrupt.
6. [Java Language Specification 27 `17.2 — Wait Sets and Notification](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.2) — ngữ nghĩa giao thức Java, không phụ thuộc implementation.
7. [Oracle Troubleshoot Performance Issues Using JFR (JDK 24)](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html) — monitor contention và sự kiện JFR.
8. [Inside Java — Java 24 Stops Pinning Virtual Threads (Almost)](https://inside.java/newscast/80/) — giới thiệu chính thức về phần lớn pinning được loại bỏ.
9. [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — tác động và lưu ý tương thích khi nâng cấp.

> **Ghi nhớ:** Từ Java 24, **`Object.wait` và tranh chấp monitor thông thường không còn buộc virtual threads giữ carrier** nhờ JEP 491. Nhưng **`wait` vẫn phải nhả/chiếm lại đúng monitor**, tranh chấp vẫn tuần tự hóa công việc, và pinning vẫn có thể xảy ra qua native/VM frames. Để mở rộng an toàn trên JDK hiện hành, hãy kết hợp giao thức đồng bộ đúng, JFR, đo contention và giới hạn tài nguyên downstream.
