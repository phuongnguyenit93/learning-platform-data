# Gắn và tháo luồng ảo khi tác vụ bị chặn theo cơ chế hỗ trợ

## 1. Mount và unmount giải quyết vấn đề gì?

Virtual thread cho phép ứng dụng giữ mô hình một luồng cho mỗi tác vụ mà không cần một platform thread riêng cho từng tác vụ. Để làm được điều đó, JVM phải có khả năng tạm dừng một virtual thread đang chờ và dùng carrier platform thread của nó cho công việc khác.

Hai thao tác quan trọng là:

- **Mount:** gắn continuation của virtual thread vào carrier platform thread để tiếp tục thực thi Java code.
- **Unmount:** tách continuation khỏi carrier khi virtual thread đi vào một điểm chờ/blocking mà runtime hỗ trợ; carrier được giải phóng để chạy virtual thread khác.

Virtual thread vẫn là cùng một thread logic trong suốt quá trình. Nó giữ trạng thái, stack và danh tính thread của riêng mình. Sau khi điều kiện chờ hoàn tất, scheduler có thể mount nó lên carrier khác. Virtual thread không bị ràng buộc cố định với một carrier.

Mount/unmount không phải thao tác mà ứng dụng gọi trực tiếp. Đây là cơ chế nội bộ của JDK/JVM, được kích hoạt bởi các API blocking hoặc parking có hỗ trợ virtual thread.

## 2. Các thành phần tham gia

| Thành phần | Trách nhiệm |
|---|---|
| Virtual thread | Đại diện cho một tác vụ, giữ trạng thái thực thi và stack logic riêng |
| Continuation | Biểu diễn phần thực thi có thể tạm dừng và tiếp tục của virtual thread |
| Virtual-thread scheduler | Chọn virtual thread runnable để đưa lên carrier |
| Carrier thread | Platform thread thực thi continuation đã mount |
| Blocking operation | Thao tác chờ, ví dụ socket read hoặc park, có thể khiến virtual thread nhường carrier nếu được runtime hỗ trợ |
| I/O subsystem hoặc synchronization primitive | Báo khi điều kiện chờ hoàn tất để virtual thread có thể được lên lịch lại |

Trong HotSpot/JDK hiện đại, scheduler mặc định dựa trên một `ForkJoinPool` chuyên dụng. Đây là chi tiết triển khai của JDK; ứng dụng thông thường chỉ cần dùng API virtual thread và không tự quản lý continuation hay carrier.

## 3. Quy trình mount: đưa virtual thread lên carrier

Khi virtual thread được tạo và `start()`, nó trở thành runnable và được scheduler tiếp nhận. Khi có carrier sẵn sàng, scheduler mount virtual thread lên carrier để thực thi.

Ở mức khái quát:

1. Ứng dụng tạo virtual thread hoặc submit task vào `newVirtualThreadPerTaskExecutor()`.
2. Virtual thread được đưa vào trạng thái có thể chạy.
3. Scheduler chọn virtual thread và một carrier platform thread.
4. Runtime mount continuation lên carrier.
5. Carrier thực thi Java code của virtual thread.
6. Virtual thread tiếp tục cho đến khi kết thúc, nhường CPU, hoặc đi vào một thao tác chờ có thể unmount.

Mount không tạo một platform thread mới cho mỗi virtual thread. Carrier đã tồn tại trong nhóm thực thi và được tái sử dụng để chạy nhiều virtual thread theo thời gian.

## 4. Quy trình unmount khi gặp thao tác blocking được hỗ trợ

Giả sử một virtual thread đọc dữ liệu từ socket và dữ liệu chưa sẵn sàng. Với API networking được JDK tích hợp hỗ trợ virtual thread, lời gọi có thể block theo góc nhìn Java nhưng không giữ carrier trong toàn bộ thời gian chờ.

Quy trình khái quát:

1. Virtual thread đang mount trên carrier và gọi một API blocking được hỗ trợ.
2. JDK đăng ký hoặc chờ điều kiện hoàn tất ở I/O subsystem phù hợp.
3. Runtime lưu trạng thái continuation và unmount virtual thread khỏi carrier.
4. Virtual thread chuyển sang trạng thái chờ; carrier trở lại scheduler pool để chạy virtual thread khác.
5. Khi dữ liệu hoặc điều kiện chờ sẵn sàng, runtime đánh dấu virtual thread có thể chạy lại.
6. Scheduler chọn một carrier khả dụng và mount continuation trở lại.
7. Lời gọi blocking tiếp tục theo ngữ nghĩa Java, trả kết quả hoặc ném exception tương ứng.

```mermaid
sequenceDiagram
    participant V as Virtual thread
    participant C as Carrier platform thread
    participant S as Scheduler
    participant IO as I/O subsystem
    S->>C: Chọn carrier
    C->>V: Mount và thực thi
    V->>IO: Gọi socket read, dữ liệu chưa sẵn sàng
    IO-->>V: Đăng ký trạng thái chờ
    V->>S: Unmount và park
    Note over C,S: Carrier được dùng cho virtual thread khác
    IO-->>S: I/O sẵn sàng
    S->>C: Lên lịch lại virtual thread
    C->>V: Mount continuation và tiếp tục
    V->>IO: Nhận kết quả read
```

Sơ đồ là mô hình logic. Cách đăng ký I/O, đánh thức và chuyển trạng thái phụ thuộc API, hệ điều hành và phiên bản JDK.

## 5. Stack và trạng thái được giữ khi unmount

Unmount không xóa stack của virtual thread và cũng không kết thúc tác vụ. JVM giữ trạng thái cần thiết để có thể tiếp tục tại vị trí đã chờ.

Virtual thread sử dụng continuation stack được quản lý theo cơ chế của runtime. Stack có thể được chia thành các stack chunk và lưu trong heap khi không mount. Khi virtual thread tiếp tục, runtime khôi phục trạng thái thực thi trên carrier.

Những thuộc tính logic vẫn thuộc về virtual thread:

- Danh tính `Thread` và tên luồng.
- Stack trace và trạng thái thực thi Java.
- Interrupt status.
- Các giá trị `ThreadLocal`/`InheritableThreadLocal` gắn với virtual thread.
- Context class loader của virtual thread.

Ứng dụng không nên dựa vào việc một virtual thread luôn chạy trên cùng carrier. Ví dụ, không lưu trạng thái nghiệp vụ trong `ThreadLocal` của carrier hoặc giả định thread-local native của carrier chính là thread-local của virtual thread.

## 6. Những điểm chờ thường cho phép unmount

JDK đã tích hợp hỗ trợ virtual thread cho nhiều API có thể block hoặc park. Các ví dụ phổ biến gồm:

- `Thread.sleep(...)`.
- `LockSupport.park(...)` và các API dựa trên cơ chế park.
- Chờ lấy khóa qua `ReentrantLock.lock()`.
- Chờ phần tử từ các cấu trúc blocking như `BlockingQueue.take()`.
- Nhiều thao tác socket/networking trong `java.net` và `java.nio.channels` được JDK hỗ trợ.
- Một số thao tác chờ trong thư viện đồng bộ hóa của JDK.

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class QueueWaitDemo {
    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(10);

        Thread consumer = Thread.ofVirtual().start(() -> {
            try {
                // Nếu queue rỗng, virtual thread có thể park và nhường carrier.
                String value = queue.take();
                System.out.println("received=" + value);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        Thread.sleep(100);
        queue.put("ready");
        consumer.join();
    }
}
```

Khi `take()` phải chờ, implementation của blocking queue dùng cơ chế park/unpark mà virtual thread hỗ trợ. Carrier có thể được dùng cho tác vụ khác trong lúc consumer chờ. Khi producer đưa phần tử vào queue, consumer được đánh thức và scheduler đưa nó chạy lại.

Không nên suy luận rằng mọi method có tên `read`, `wait` hoặc `block` đều tự động unmount. Hãy xác định API cụ thể và phiên bản JDK; một native call hoặc thư viện bên thứ ba có thể block carrier.

## 7. Blocking I/O và giới hạn theo loại API

### 7.1. Networking API của JDK

Các API networking của JDK được thiết kế để phối hợp với virtual thread. Ví dụ, thao tác đọc socket có thể chờ dữ liệu mà không cần giữ carrier trong suốt thời gian chờ. Điều này cho phép code xử lý request viết theo phong cách blocking tuần tự mà vẫn phục vụ nhiều kết nối đồng thời.

Ví dụ khái quát:

```java
try (var socket = new java.net.Socket("example.com", 443)) {
    socket.setSoTimeout(2_000);
    // Đọc/ghi qua stream; JDK quản lý thao tác chờ phù hợp với runtime.
}
```

Ví dụ chỉ minh họa API. Kết nối TLS thực tế cần `SSLSocket` hoặc HTTP client phù hợp, và cần quản lý timeout, đóng tài nguyên cùng lỗi mạng.

### 7.2. File I/O và thư viện native

Không phải mọi thao tác I/O đều có cùng cơ chế như socket. Một số thao tác filesystem hoặc thư viện native có thể sử dụng lời gọi hệ điều hành blocking mà JDK không thể chuyển thành park/unmount theo cách tương tự networking. Trong trường hợp đó, carrier có thể bị giữ trong lúc lời gọi hoàn tất.

Tương tự, JDBC driver hoặc thư viện native có thể thực hiện blocking theo implementation riêng. Một API Java nhìn có vẻ đồng bộ không tự đảm bảo carrier được nhường. Cần kiểm tra tài liệu JDK/driver và quan sát pinning hoặc carrier utilization trong workload thực.

Nếu một thao tác native có thể block lâu và giữ carrier, có thể tách nó sang một executor platform-thread có giới hạn. Việc này cô lập số carrier bị chiếm và tạo giới hạn rõ ràng cho tài nguyên native.

## 8. Pinning: vì sao có lúc virtual thread không thể unmount?

**Pinning** xảy ra khi virtual thread không thể tách khỏi carrier tại một thời điểm cần chờ. Nếu thao tác đó block, carrier cũng bị giữ lại. Khi nhiều carrier bị pin đồng thời, scheduler có thể thiếu carrier để chạy virtual thread khác.

Các trường hợp quan trọng:

- Virtual thread đang thực thi native method hoặc foreign function.
- Trên JDK 21–23, virtual thread block trong khi đang giữ intrinsic monitor, ví dụ ở trong `synchronized`.
- Một số đường gọi runtime/thư viện có giới hạn unmount riêng.

Pinning không đồng nghĩa chương trình sai. Nó là giới hạn của khả năng giải phóng carrier tại điểm thực thi đó. Điều cần quan tâm là pinning kéo dài hoặc lặp lại có làm giảm throughput/latency hay không.

### 8.1. `synchronized` trên JDK 21–23

Trong JDK 21, 22 và 23, virtual thread có thể bị pin nếu nó thực hiện blocking operation trong khi đang giữ intrinsic monitor. Ví dụ:

```java
class ReportService {
    synchronized void sendReport() throws IOException {
        // Nếu lời gọi này block, virtual thread có thể bị pin
        // trong thời gian giữ monitor trên JDK 21–23.
        sendOverNetwork();
    }

    private void sendOverNetwork() throws IOException {
        // Gửi dữ liệu qua socket.
    }
}
```

Nếu `sendOverNetwork()` có thể chờ lâu, hãy cân nhắc thu hẹp vùng `synchronized` để không giữ monitor trong khi I/O. Chỉ thay monitor bằng `ReentrantLock` nếu semantics khóa phù hợp; không bỏ đồng bộ hóa mà không bảo toàn tính đúng đắn.

### 8.2. Thay đổi từ JDK 24

JEP 491 trong JDK 24 cải thiện hỗ trợ virtual thread khi dùng intrinsic monitor. Virtual thread có thể unmount khi block trong `synchronized` mà không bị pin chỉ vì đang giữ monitor như ở JDK 21–23.

Vì vậy, trên JDK 24 trở lên, không cần thay mọi `synchronized` bằng `ReentrantLock` chỉ để tránh monitor pinning. Tuy nhiên, giữ khóa trong khi chờ I/O vẫn có thể khiến các thread khác chờ monitor và làm giảm concurrency ở tầng ứng dụng.

### 8.3. Native method và foreign function

Virtual thread không thể tùy ý unmount khi đang thực thi native method hoặc foreign function mà runtime không thể lưu/khôi phục continuation an toàn. Nếu native call block, carrier có thể bị giữ cho đến khi lời gọi trả về.

Khi tích hợp JNI hoặc Foreign Function & Memory API, cần xác định:

- Lời gọi native có thể block bao lâu.
- Có giữ lock hoặc tài nguyên native trong lúc chờ không.
- Số carrier có thể bị chiếm đồng thời.
- Có thể tách phần blocking sang platform-thread executor riêng hay không.

## 9. ReentrantLock và monitor: phân biệt unmount với khóa logic

Một virtual thread chờ `ReentrantLock` có thể park và unmount vì thư viện khóa dùng cơ chế đồng bộ hóa hỗ trợ virtual thread. Nhưng nếu virtual thread đã lấy được lock rồi giữ lock trong lúc gọi I/O, các thread khác vẫn phải chờ lock đó.

```java
import java.util.concurrent.locks.ReentrantLock;

class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity;

    int reserve(int amount) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            // Thao tác chờ có thể unmount virtual thread,
            // nhưng lock vẫn được giữ trong lúc chờ.
            checkRemoteReservation();
            quantity -= amount;
            return quantity;
        } finally {
            lock.unlock();
        }
    }

    private void checkRemoteReservation() throws InterruptedException {
        Thread.sleep(50); // Minh họa thao tác chờ.
    }
}
```

Ví dụ cho thấy hai vấn đề khác nhau:

- Carrier có được giải phóng hay không là vấn đề mount/unmount và pinning.
- Các thread khác có bị chặn bởi lock logic hay không là vấn đề thiết kế critical section.

Unmount không tự giải phóng monitor hoặc lock mà virtual thread đang sở hữu. Vì vậy, vẫn nên giữ vùng khóa ngắn và tránh giữ khóa trong khi chờ dịch vụ bên ngoài nếu không cần thiết.

## 10. Interrupt, timeout và cancellation trong lúc unmount

Khi virtual thread đang chờ ở một API hỗ trợ, nó có thể được đánh thức do:

- I/O hoàn tất.
- Timeout hết hạn.
- Một thread khác gọi `interrupt()`.
- Điều kiện đồng bộ được thỏa mãn, ví dụ queue có phần tử hoặc lock được nhả.
- Runtime cần xử lý một sự kiện kết thúc/chờ khác.

Khi được đánh thức, virtual thread trở thành runnable để scheduler có thể mount lại. Lời gọi đang chờ tiếp tục theo hợp đồng API: trả kết quả, trả trạng thái timeout hoặc ném `InterruptedException`/exception I/O tương ứng.

Ví dụ:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        String response = waitForResponse();
        handle(response);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cancelRequest();
    } finally {
        releaseResources();
    }
});

// Luồng điều phối yêu cầu hủy:
worker.interrupt();
```

Interrupt không cưỡng bức dừng một virtual thread đang chạy CPU-bound. Code cần có điểm kiểm tra interrupt hoặc thao tác blocking có khả năng phản hồi interrupt. Không nên bắt `InterruptedException` rồi bỏ qua tín hiệu hủy.

## 11. Carrier không phải nơi lưu trạng thái nghiệp vụ của virtual thread

Do virtual thread có thể unmount khỏi carrier và sau đó mount lên carrier khác, ứng dụng không được giả định trạng thái theo carrier sẽ đi cùng virtual thread.

Các quy tắc thực hành:

- Dùng `ThreadLocal` để lưu trạng thái gắn với virtual thread khi thực sự cần; giá trị đi theo virtual thread, không theo carrier.
- Không lưu request context trong native thread-local của carrier rồi mong nó tự chuyển theo virtual thread.
- Không giả định `Thread.currentThread()` trả về carrier; trong code virtual thread, nó trả về virtual thread hiện tại.
- Không giữ resource chỉ có thể sử dụng trên đúng carrier qua một điểm unmount nếu API/resource yêu cầu thread affinity.
- Nếu thư viện native yêu cầu thread affinity, cần dùng platform thread hoặc cơ chế chuyên biệt được thư viện hỗ trợ.

## 12. Điều gì xảy ra với CPU-bound code?

Virtual thread chỉ nhường carrier khi kết thúc, park, hoặc đi vào thao tác blocking được hỗ trợ. Một đoạn code tính toán CPU-bound không tự động unmount định kỳ để nhường carrier.

Ví dụ:

```java
static long checksum(byte[] data) {
    long result = 0;
    for (byte value : data) {
        result = result * 31 + (value & 0xff);
    }
    return result;
}
```

Nếu virtual thread chạy vòng lặp này liên tục, nó tiếp tục chiếm carrier trong lúc thực thi. Scheduler không phải bộ lập lịch time-slicing cưỡng bức mọi virtual thread theo một quantum cố định. Vì vậy, nhiều virtual thread CPU-bound vẫn tranh chấp số carrier và CPU hiện có.

Với workload CPU-bound, hãy giới hạn mức song song bằng executor phù hợp với số CPU hoặc tách phần tính toán sang pool riêng. Tạo thêm virtual thread không làm tăng năng lực tính toán vật lý.

## 13. Quan sát mount, unmount và pinning

### 13.1. Java Flight Recorder

JFR là công cụ hữu ích để quan sát vòng đời và các sự kiện liên quan đến virtual thread. Tùy phiên bản JDK và recording configuration, có thể xem các sự kiện như:

- `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned` khi virtual thread bị pin đủ điều kiện ghi nhận.
- Các sự kiện scheduler hoặc thread khác giúp giải thích thời gian chờ và tải CPU.

Khởi chạy recording trên tiến trình đang chạy:

```bash
jcmd 24680 JFR.start name=virtual-thread-mount settings=profile duration=120s filename=virtual-thread-mount.jfr
```

Thay `24680` bằng PID thực tế. Mở file bằng Java Mission Control, lọc `jdk.VirtualThreadPinned` và xem stack trace để tìm đoạn code có thể giữ carrier. Event cụ thể và ngưỡng ghi phụ thuộc JDK/recording template.

JFR không nhất thiết ghi một event riêng cho mọi lần mount/unmount trong mọi cấu hình. Nếu cần quan sát chi tiết, kiểm tra event metadata của đúng JDK và chọn recording profile phù hợp.

### 13.2. Trace pinning trên JDK 21–23

Trên một số bản HotSpot JDK 21–23, có thể dùng:

```bash
java -Djdk.tracePinnedThreads=full -jar app.jar
```

Tùy chọn này có thể in stack trace khi runtime phát hiện pinning trong các trường hợp được hỗ trợ. Đây là công cụ chẩn đoán phụ thuộc phiên bản; không nên giả định nó còn hành vi giống hệt trên mọi JDK mới hơn.

### 13.3. Virtual-thread dump

Thread dump platform thread truyền thống không phải lúc nào cũng thể hiện đầy đủ số lượng lớn virtual thread. Trên JDK có hỗ trợ, có thể dùng:

```bash
jcmd 24680 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

Kiểm tra cú pháp của đúng phiên bản:

```bash
jcmd 24680 help Thread.dump_to_file
```

Dump giúp xác định virtual thread đang chờ ở đâu và stack trace của tác vụ. Với số lượng thread lớn, file có thể rất lớn; nên thu thập trong khoảng thời gian có mục tiêu.

### 13.4. Đọc số liệu cùng với application metrics

Để hiểu mount/unmount có giúp workload hay không, theo dõi đồng thời:

- Số virtual thread runnable, waiting và terminated.
- Số carrier và mức sử dụng CPU.
- Thời gian chờ socket, database, lock, queue và semaphore.
- Sự kiện pinning và stack trace tương ứng.
- Request latency p50/p95/p99, throughput và timeout.
- Connection pool, file descriptor và các giới hạn tài nguyên bên ngoài.

Số virtual thread cao không tự nó là dấu hiệu sự cố. Cần biết chúng đang chờ ở đâu và liệu carrier có bị giữ bởi thao tác không thể unmount hay không.

## 14. Ví dụ tổng hợp: nhiều tác vụ chờ I/O

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MountUnmountDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            for (int i = 0; i < 10_000; i++) {
                int requestId = i;
                executor.submit(() -> handle(requestId));
            }
        }
    }

    static void handle(int requestId) throws InterruptedException {
        // Thao tác chờ có thể unmount trong ví dụ minh họa.
        Thread.sleep(100);
        process(requestId);
    }

    static void process(int requestId) {
        // Xử lý kết quả sau khi tác vụ được mount lại.
    }
}
```

Trong thời gian `sleep`, virtual thread có thể unmount khỏi carrier. Scheduler dùng carrier đó để chạy tác vụ khác. Khi hết thời gian, virtual thread trở thành runnable và tiếp tục `process()` sau khi được mount lại.

Ví dụ không có nghĩa ứng dụng nên submit không giới hạn mọi request. Trong hệ thống thật, cần kiểm soát admission, timeout, queue, connection pool và tải của dịch vụ phụ thuộc.

## 15. Quy trình điều tra khi carrier bị giữ lâu

1. **Xác định JDK:** ghi phiên bản và vendor vì hành vi pinning, monitor và diagnostic event thay đổi theo phiên bản.
2. **Tìm thời điểm chậm:** đối chiếu latency spike với JFR và application metrics.
3. **Kiểm tra pinning event:** tìm `jdk.VirtualThreadPinned` và stack trace nếu recording có event này.
4. **Phân loại điểm blocking:** networking API, file I/O, monitor, park, native method hay foreign call.
5. **Kiểm tra lock ownership:** nếu virtual thread giữ monitor/lock khi chờ, xác định thread khác có đang bị chặn logic hay không.
6. **Kiểm tra carrier utilization:** xác định có nhiều carrier bị chiếm khiến virtual thread runnable phải chờ không.
7. **Kiểm tra API/driver:** xác nhận thư viện thực sự hỗ trợ virtual thread hay đang block trong native code.
8. **Điều chỉnh thiết kế:** rút ngắn critical section, chuyển native blocking sang platform-thread executor giới hạn hoặc dùng API có hỗ trợ.
9. **Đo lại:** so sánh pinning, carrier utilization, throughput và tail latency dưới cùng workload.

Không nên thay toàn bộ `synchronized` bằng `ReentrantLock` khi chưa xác định phiên bản và nguyên nhân. Trên JDK 24+, monitor pinning đã được cải thiện; native blocking vẫn cần được xem xét riêng.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Unmount là kết thúc virtual thread | Unmount chỉ tách continuation khỏi carrier; tác vụ vẫn tồn tại và có thể tiếp tục |
| Virtual thread luôn quay lại cùng carrier | Scheduler có thể mount nó lên carrier khác |
| Mọi blocking call đều giải phóng carrier | Chỉ các điểm chờ được runtime/API hỗ trợ mới có thể unmount; native và một số I/O có thể pin |
| Carrier thread chính là virtual thread | Carrier là platform thread thực thi continuation đã mount |
| `ThreadLocal` đi theo carrier | ThreadLocal gắn với virtual thread logic |
| Pinning và lock contention là một hiện tượng | Pinning giữ carrier; lock contention khiến thread khác chờ khóa, dù carrier có thể đã được giải phóng |
| JDK 24 vẫn pin chỉ vì đang ở trong `synchronized` | JEP 491 cho phép virtual thread unmount khi block trong intrinsic monitor |
| `ReentrantLock` loại bỏ mọi vấn đề concurrency | Nó có thể cho phép unmount khi chờ khóa, nhưng lock vẫn có thể gây contention nếu giữ quá lâu |
| JFR luôn ghi mọi lần mount/unmount | Event có sẵn và mức chi tiết phụ thuộc phiên bản và recording configuration |
| CPU-bound virtual thread tự nhường carrier định kỳ | Scheduler không cưỡng bức time-slicing; tác vụ CPU-bound có thể tiếp tục chiếm carrier |

## 17. Tự kiểm tra kiến thức

1. Mount và unmount khác nhau như thế nào?
2. Scheduler tham gia vào thời điểm nào trong vòng đời virtual thread?
3. Continuation và stack chunk giúp virtual thread tiếp tục sau khi unmount ra sao?
4. Vì sao virtual thread có thể tiếp tục trên carrier khác?
5. Nêu các API blocking/parking phổ biến có thể hỗ trợ unmount.
6. Vì sao không thể giả định mọi file I/O hoặc native call đều nhường carrier?
7. Pinning là gì và nó ảnh hưởng đến scheduler như thế nào?
8. Khác biệt về monitor pinning giữa JDK 21–23 và JDK 24 là gì?
9. Vì sao giữ `ReentrantLock` trong lúc I/O vẫn có thể làm các thread khác chờ dù carrier được giải phóng?
10. Interrupt và timeout có thể làm virtual thread đang chờ tiếp tục như thế nào?
11. JFR và virtual-thread dump giúp xác định điểm blocking ra sao?
12. Vì sao CPU-bound task không tự động hưởng lợi từ mount/unmount?

## 18. Ghi nhớ

Mount gắn continuation của virtual thread lên carrier để thực thi; unmount tách continuation khi tác vụ đi vào điểm blocking/parking được hỗ trợ, nhờ đó carrier có thể chạy virtual thread khác. Khi điều kiện chờ hoàn tất, scheduler đưa virtual thread trở lại trạng thái runnable và mount nó lên carrier khả dụng. Khả năng unmount phụ thuộc API và phiên bản JDK; native/foreign call và một số đường I/O có thể giữ carrier. JDK 24 cải thiện monitor pinning qua JEP 491, nhưng lock contention và native blocking vẫn cần được thiết kế, đo lường riêng. Dùng JFR và virtual-thread dump để xác định chính xác điểm chờ thay vì giả định mọi blocking call đều nhường carrier.
