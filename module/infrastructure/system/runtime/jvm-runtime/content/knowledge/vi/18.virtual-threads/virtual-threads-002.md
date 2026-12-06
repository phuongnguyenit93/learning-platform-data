# Luồng ảo, luồng nền thực thi (carrier) và bộ lập lịch

## 1. Luồng ảo giải quyết vấn đề gì?

Ứng dụng máy chủ thường xử lý nhiều request đồng thời. Một request có thể dành phần lớn thời gian chờ database, HTTP service, socket, queue hoặc timer. Nếu mỗi request chiếm một platform thread trong suốt thời gian chờ, số lượng luồng hệ điều hành cần quản lý có thể tăng cao, kéo theo chi phí bộ nhớ, context switch và lập lịch.

**Virtual thread (luồng ảo)** là luồng được JVM quản lý, có chi phí tạo và duy trì thấp hơn đáng kể so với việc tạo một platform thread cho mỗi tác vụ. Java có thể duy trì rất nhiều virtual thread, trong khi chỉ dùng một số lượng nhỏ hơn các platform thread làm **carrier thread (luồng nền thực thi)** để chạy chúng trên CPU.

Virtual thread phù hợp với mô hình *thread-per-task*: mỗi request hoặc tác vụ có luồng riêng, code có thể viết theo phong cách tuần tự quen thuộc, và khi tác vụ chờ ở một thao tác blocking được JVM hỗ trợ, virtual thread có thể nhường carrier để tác vụ khác chạy.

Virtual thread không làm CPU nhanh hơn và không biến một tác vụ CPU-bound thành tác vụ chạy song song vô hạn. Lợi ích lớn nhất thường xuất hiện ở workload có nhiều tác vụ đồng thời nhưng phần lớn thời gian chờ I/O hoặc tài nguyên khác.

## 2. Phân biệt virtual thread, carrier thread và platform thread

| Khái niệm | Ai quản lý? | Vai trò |
|---|---|---|
| Virtual thread | JVM | Đại diện cho một tác vụ Java; có stack và trạng thái riêng, có thể được mount/unmount khỏi carrier |
| Carrier thread | JVM scheduler sử dụng; bản thân nó là platform thread | Cung cấp luồng thực thi để chạy virtual thread trên CPU |
| Platform thread | JVM tạo và hệ điều hành lập lịch | Luồng gắn với một luồng hệ điều hành; có thể chạy code Java hoặc làm carrier |

Một carrier thread thực chất là một platform thread được scheduler dùng để thực thi virtual thread. Nó không phải một loại luồng hệ điều hành thứ ba.

### 2.1. Mô hình M:N

Virtual thread dùng mô hình ánh xạ **M:N**: nhiều virtual thread được multiplex lên một nhóm nhỏ hơn các carrier platform thread. Hệ điều hành lập lịch các carrier; JVM scheduler quyết định virtual thread nào được chạy trên carrier nào.

```mermaid
flowchart TB
    subgraph V[Java virtual threads]
      V1[Virtual thread A]
      V2[Virtual thread B]
      V3[Virtual thread C]
      V4[Virtual thread D]
      V5[Virtual thread E]
    end
    subgraph S[JVM virtual-thread scheduler]
      Q[Hang doi va dieu phoi]
    end
    subgraph C[Carrier platform threads]
      C1[Carrier 1]
      C2[Carrier 2]
    end
    OS[Operating system scheduler]
    V1 --> Q
    V2 --> Q
    V3 --> Q
    V4 --> Q
    V5 --> Q
    Q --> C1
    Q --> C2
    C1 --> OS
    C2 --> OS
```

Sơ đồ chỉ minh họa một thời điểm. Một virtual thread không bị gắn cố định với một carrier trong toàn bộ vòng đời. Nó có thể chạy trên carrier này, unmount khi chờ, rồi được mount lên carrier khác khi tiếp tục.

### 2.2. Stack của virtual thread

Platform thread thường có stack gắn với luồng hệ điều hành. Virtual thread dùng stack được quản lý theo cơ chế continuation của JVM; các stack chunk có thể được lưu trong heap và mở rộng theo nhu cầu. Virtual thread không cần reserve một vùng native stack lớn, cố định cho mỗi tác vụ theo cách platform thread thường làm.

Điều này giúp giảm chi phí khi có rất nhiều luồng chờ. Tuy nhiên, virtual thread vẫn cần bộ nhớ cho object, stack chunk, ThreadLocal và trạng thái tác vụ. Tạo hàng triệu virtual thread không đồng nghĩa với chi phí bằng không.

## 3. Vòng đời và trạng thái của virtual thread

Một virtual thread có vòng đời Java tương tự một thread thông thường:

1. Được tạo nhưng chưa chạy (`NEW`).
2. Được `start()` và đưa vào scheduler.
3. Được mount lên carrier để thực thi.
4. Có thể unmount khi đi vào thao tác chờ/blocking mà runtime hỗ trợ.
5. Được scheduler mount lại khi có thể tiếp tục.
6. Kết thúc (`TERMINATED`) khi `run()` hoàn tất hoặc thoát do exception.

Các trạng thái `Thread.State` như `RUNNABLE`, `WAITING` hoặc `TIMED_WAITING` vẫn được sử dụng. Tuy nhiên, trạng thái Java không cho biết đầy đủ virtual thread đang nằm trong hàng đợi scheduler hay đã được mount vào carrier. Khi điều tra, nên kết hợp thread dump, JFR và thông tin carrier.

Virtual thread là daemon thread. Vì vậy, một virtual thread còn chạy không tự giữ JVM sống nếu tất cả platform thread không-daemon đã kết thúc. Ứng dụng cần có platform thread hoặc cơ chế vòng đời phù hợp để giữ tiến trình hoạt động.

## 4. Tạo virtual thread trong Java

Virtual thread được chuẩn hóa từ Java 21. Có thể tạo trực tiếp bằng builder:

```java
public class VirtualThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.ofVirtual()
                .name("report-worker")
                .start(() -> System.out.println(
                        "virtual=" + Thread.currentThread().isVirtual()));

        thread.join();
    }
}
```

Hoặc dùng factory tiện lợi:

```java
Thread thread = Thread.startVirtualThread(() -> processRequest());
thread.join();
```

`Thread.currentThread().isVirtual()` cho biết luồng hiện tại có phải virtual thread hay không.

### 4.1. Dùng ExecutorService theo mô hình một tác vụ một luồng

Trong ứng dụng, cách phổ biến là dùng `Executors.newVirtualThreadPerTaskExecutor()`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class TaskExecutorDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> first = executor.submit(() -> loadCustomer("C-100"));
            Future<String> second = executor.submit(() -> loadCustomer("C-200"));

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }

    static String loadCustomer(String id) throws InterruptedException {
        // Minh họa một thao tác chờ có thể bị interrupt.
        Thread.sleep(100);
        return "customer=" + id;
    }
}
```

Executor này tạo một virtual thread mới cho mỗi task được submit. Nó không phải pool tái sử dụng một số lượng virtual thread cố định. Khi đóng executor bằng try-with-resources, executor ngừng nhận task mới và chờ các task đã submit hoàn tất theo hợp đồng `ExecutorService.close()`.

### 4.2. Mẫu server thread-per-request

Một server có thể nhận kết nối rồi giao mỗi kết nối cho một virtual thread:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VirtualThreadServer {
    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(8080);
             ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            while (true) {
                Socket accepted = server.accept();
                executor.submit(() -> {
                    try (Socket client = accepted) {
                        handle(client);
                    } catch (IOException e) {
                        // Ghi log hoặc xử lý lỗi của kết nối này.
                    }
                });
            }
        }
    }

    static void handle(Socket client) throws IOException {
        // Đọc request, gọi service và ghi response.
    }
}
```

Ví dụ tập trung vào cấu trúc concurrency; server thực tế cần xử lý giao thức, timeout, giới hạn kết nối, lỗi và shutdown. Việc dùng virtual thread không loại bỏ nhu cầu giới hạn tài nguyên bên ngoài như connection database hoặc số request được phép xử lý đồng thời.

## 5. Carrier thread và bộ lập lịch virtual thread

### 5.1. Scheduler làm nhiệm vụ gì?

Virtual-thread scheduler là thành phần của JDK phân phối virtual thread có thể chạy lên các carrier platform thread. Scheduler phối hợp việc đưa tác vụ vào chạy, xử lý tác vụ được unmount và lên lịch lại khi tác vụ sẵn sàng tiếp tục.

Trong HotSpot/JDK hiện đại, scheduler mặc định được triển khai dựa trên `ForkJoinPool` chuyên dụng ở chế độ phù hợp cho virtual thread. Đây là chi tiết implementation, không phải API để ứng dụng điều khiển từng virtual thread.

Các điểm quan trọng:

- Scheduler có một mức parallelism mục tiêu, thường dựa trên số CPU khả dụng.
- Carrier là platform thread; hệ điều hành lập lịch carrier trên các CPU.
- Khi virtual thread unmount, carrier có thể chạy virtual thread khác.
- Scheduler không tạo một platform thread riêng cho mỗi virtual thread.
- Ứng dụng thường không cần tự quản lý carrier hoặc tự viết scheduler.

### 5.2. Scheduler khác ExecutorService của ứng dụng

`ExecutorService` là API ứng dụng dùng để submit và quản lý task. `newVirtualThreadPerTaskExecutor()` tạo virtual thread cho từng task. Scheduler là cơ chế runtime bên dưới chọn carrier để thực thi các virtual thread đó.

```text
Application code
    |
    v
ExecutorService: one virtual thread per task
    |
    v
Virtual-thread scheduler (JDK)
    |
    v
Carrier platform threads
    |
    v
Operating system / CPU
```

Không nên xây một pool nhỏ virtual thread chỉ để tái sử dụng thread như cách thường làm với platform thread. Virtual thread được thiết kế để tạo theo task rồi kết thúc. Nếu cần giới hạn số tác vụ truy cập một tài nguyên, hãy giới hạn tài nguyên đó bằng semaphore, connection pool hoặc cơ chế bulkhead.

### 5.3. Các thuộc tính scheduler

HotSpot cung cấp một số system property để điều chỉnh scheduler, thường gặp:

- `jdk.virtualThreadScheduler.parallelism`: mức parallelism mục tiêu của scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: giới hạn trên của pool carrier trong implementation tương ứng.

Ví dụ cấu hình khi khởi động:

```bash
java -Djdk.virtualThreadScheduler.parallelism=8 \
     -jar app.jar
```

Đây là các thuộc tính triển khai của JDK, không phải cách đặt giới hạn số virtual thread. Không nên tăng parallelism chỉ vì số virtual thread cao. Hãy đo CPU, thời gian chờ, pinning, throughput và giới hạn tài nguyên trước khi điều chỉnh.

## 6. Mount và unmount: virtual thread nhường carrier như thế nào?

Khi virtual thread được mount, continuation của nó đang chạy trên carrier. Nếu virtual thread gọi một thao tác blocking được JDK tích hợp để hỗ trợ virtual thread, runtime có thể lưu trạng thái stack cần thiết, unmount virtual thread khỏi carrier và để carrier thực thi một virtual thread khác.

Khi thao tác chờ hoàn tất, virtual thread trở thành runnable và scheduler có thể mount nó lên một carrier, có thể là carrier khác với trước đó.

```mermaid
sequenceDiagram
    participant V as Virtual thread A
    participant S as Scheduler
    participant C as Carrier thread
    participant IO as I/O resource
    S->>C: Mount virtual thread A
    C->>V: Execute Java code
    V->>IO: Blocking read / wait
    V->>S: Unmount and park
    Note over C: Carrier is available for other work
    S->>C: Mount virtual thread B
    C->>V: Later resume virtual thread A
    V->>IO: Continue after I/O completion
```

Việc unmount không có nghĩa tác vụ bị hủy. Virtual thread vẫn tồn tại, giữ trạng thái logic và tiếp tục từ điểm chờ khi điều kiện sẵn sàng.

### 6.1. Những thao tác blocking thường có thể unmount

JDK đã tích hợp hỗ trợ virtual thread cho nhiều thao tác chờ phổ biến, ví dụ:

- `Thread.sleep()`.
- `LockSupport.park()` và một số cơ chế đồng bộ dựa trên park.
- Nhiều thao tác I/O trong Java networking APIs.
- Chờ trên các cấu trúc đồng bộ/queue được JDK triển khai để hỗ trợ virtual thread.

Khả năng unmount phụ thuộc API và phiên bản JDK. Một thư viện native hoặc API bên ngoài có thể chặn carrier thay vì unmount virtual thread. Không nên suy luận rằng mọi lời gọi có chữ “blocking” đều tự động giải phóng carrier.

### 6.2. CPU-bound task không tự nhường carrier

Nếu virtual thread chạy vòng lặp tính toán dài mà không chờ hoặc park, nó tiếp tục chiếm carrier trong lúc chạy. Virtual-thread scheduler không biến một phép tính CPU-bound thành phép tính không chiếm luồng thực thi.

Với tác vụ CPU-bound, tổng mức song song hữu ích vẫn bị giới hạn bởi số lõi CPU và năng lực xử lý. Nếu tạo quá nhiều tác vụ CPU-bound, chúng vẫn phải tranh chấp carrier và CPU. Hãy cân nhắc executor có giới hạn phù hợp với số CPU cho phần tính toán nặng.

## 7. Pinning: khi virtual thread giữ carrier trong lúc chờ

**Pinning** xảy ra khi virtual thread không thể unmount khỏi carrier trong một tình huống cần chờ. Nếu thao tác đó block, carrier cũng bị giữ lại, làm giảm số carrier có thể chạy các virtual thread khác.

Pinning không làm chương trình sai ngữ nghĩa Java, nhưng nếu xảy ra thường xuyên hoặc kéo dài, nó có thể làm scheduler thiếu carrier và giảm khả năng mở rộng.

### 7.1. Đồng bộ hóa bằng `synchronized` ở JDK 21–23

Trong JDK 21 đến JDK 23, virtual thread có thể bị pin khi nó block trong lúc đang giữ intrinsic monitor, ví dụ trong một `synchronized` block hoặc synchronized method. Nếu code thực hiện blocking I/O khi vẫn giữ monitor, carrier có thể bị giữ trong suốt thời gian chờ.

Ví dụ cần tránh trong các JDK này nếu `writeToRemote()` có thể block lâu:

```java
class Session {
    synchronized void sendReport() throws IOException {
        // Có thể block trong I/O trong lúc đang giữ monitor.
        writeToRemote();
    }

    private void writeToRemote() throws IOException {
        // Gửi dữ liệu qua socket.
    }
}
```

Với JDK 21–23, có thể thiết kế lại vùng critical section để không giữ monitor trong lúc chờ I/O, hoặc cân nhắc `ReentrantLock` khi phù hợp. `ReentrantLock` dùng cơ chế park/unpark có thể cho phép virtual thread unmount trong lúc chờ khóa.

Không nên loại bỏ đồng bộ hóa một cách tùy tiện. Cần giữ nguyên tính đúng đắn khi truy cập trạng thái dùng chung.

### 7.2. Thay đổi từ JDK 24

JEP 491, được đưa vào JDK 24, thay đổi cách virtual thread tương tác với intrinsic monitor. Virtual thread có thể unmount khi block trong `synchronized` mà không bị pin chỉ vì đang giữ monitor như ở các phiên bản trước.

Vì vậy, với JDK 24 trở lên, không cần thay `synchronized` bằng `ReentrantLock` chỉ để tránh loại pinning do monitor. Vẫn phải giữ critical section ngắn và tránh giữ khóa trong khi thực hiện I/O dài vì điều đó có thể làm các thread khác chờ khóa, dù carrier không bị pin theo cơ chế cũ.

### 7.3. Native và foreign function

Virtual thread có thể bị pin khi thực thi native method hoặc foreign function mà runtime không thể tách continuation khỏi carrier. Nếu native call block, carrier có thể bị giữ cho đến khi lời gọi trả về.

Khi dùng JNI hoặc Foreign Function & Memory API, cần kiểm tra đặc tính blocking của thư viện native và đo số carrier bị giữ. Nếu lời gọi native có thể chờ lâu, cân nhắc tách phần đó sang một executor platform-thread riêng có giới hạn.

### 7.4. Cách xử lý pinning

- Tránh thực hiện blocking I/O lâu trong vùng `synchronized` trên JDK 21–23.
- Không giữ monitor hoặc lock lâu hơn phạm vi cần thiết.
- Kiểm tra native/foreign call có chặn carrier hay không.
- Tách các thao tác native blocking sang executor platform thread có giới hạn nếu cần.
- Dùng JFR để xác định pinning thực tế thay vì thay đổi toàn bộ code theo suy đoán.

## 8. Giới hạn tài nguyên: virtual thread nhiều không có nghĩa tài nguyên vô hạn

Virtual thread giúp giảm chi phí luồng, nhưng không tăng số kết nối database, file descriptor, connection HTTP hoặc năng lực xử lý của service phụ thuộc.

Ví dụ, ứng dụng có thể tạo hàng chục nghìn virtual thread, nhưng database chỉ cho phép một số lượng kết nối đồng thời nhỏ hơn nhiều. Nếu tất cả virtual thread cùng giữ kết nối, hệ thống vẫn có thể cạn connection pool hoặc gây quá tải database.

Hãy giới hạn tài nguyên thật:

```java
import java.util.concurrent.Semaphore;

class DatabaseGateway {
    private final Semaphore permits = new Semaphore(40);

    String query(String sql) throws InterruptedException {
        permits.acquire();
        try {
            return executeQuery(sql);
        } finally {
            permits.release();
        }
    }

    private String executeQuery(String sql) {
        // Thực hiện truy vấn bằng client database.
        return "result";
    }
}
```

Virtual thread chờ `Semaphore.acquire()` có thể park và nhường carrier nếu đường chờ được JDK hỗ trợ. Semaphore giới hạn số tác vụ đồng thời đi vào tài nguyên; nó không giới hạn số virtual thread được tạo.

Trong ứng dụng thực tế, connection pool thường đã cung cấp giới hạn kết nối. Tránh xếp chồng nhiều tầng giới hạn mà không hiểu rõ hành vi chờ và timeout.

## 9. Không nên pool virtual thread như platform thread

Với platform thread, thread pool thường giảm chi phí tạo/hủy OS thread và giới hạn concurrency. Virtual thread được thiết kế nhẹ để tạo theo task. Vì vậy, mẫu khuyến nghị thường là:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    // Mỗi task có virtual thread riêng.
}
```

Không nên tạo một pool nhỏ virtual thread chỉ để giữ chúng sống và giao nhiều task lần lượt. Làm vậy có thể làm mất lợi ích thread-per-task và khiến code quản lý vòng đời phức tạp hơn.

Tuy nhiên, vẫn cần pool hoặc semaphore cho tài nguyên hữu hạn, ví dụ:

- Pool kết nối database.
- Giới hạn request đến dịch vụ bên ngoài.
- Executor platform thread cho native call có thể block.
- Executor giới hạn số tác vụ CPU-bound.

Phân biệt “pool thread” với “pool tài nguyên” là nguyên tắc quan trọng khi chuyển ứng dụng sang virtual thread.

## 10. ThreadLocal và dữ liệu gắn với virtual thread

Virtual thread hỗ trợ `ThreadLocal` và `InheritableThreadLocal` như platform thread. Nhưng vì có thể tạo rất nhiều virtual thread, mỗi ThreadLocal value có thể làm tăng đáng kể lượng object và bộ nhớ nếu được dùng rộng rãi.

Ví dụ, lưu một object lớn trong ThreadLocal cho mỗi request có thể tạo footprint lớn khi số virtual thread tăng cao. Hãy chỉ giữ dữ liệu thực sự cần thiết và tránh cache nặng theo từng luồng.

Các lưu ý:

- `ThreadLocal` vẫn có thể hữu ích cho trạng thái ngắn hạn gắn với một tác vụ.
- Dọn dữ liệu hoặc gọi `remove()` khi vòng đời giá trị không tự kết thúc cùng tác vụ.
- Kiểm tra việc kế thừa `InheritableThreadLocal`, vì giá trị có thể được sao chép/tham chiếu khi tạo virtual thread.
- Với dữ liệu context chỉ cần truyền trong một phạm vi lời gọi, cân nhắc Scoped Values ở các JDK hỗ trợ; API này được chuẩn hóa trong Java 25.
- Không dùng ThreadLocal như một cơ chế lưu cache toàn cục cho hàng triệu virtual thread.

## 11. Hủy và interrupt virtual thread

Virtual thread hỗ trợ `interrupt()` theo mô hình Java. Interrupt là tín hiệu yêu cầu tác vụ dừng hoặc hủy thao tác chờ; nó không cưỡng bức dừng code đang chạy CPU-bound.

Ví dụ:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } catch (InterruptedException e) {
        // Ghi nhận yêu cầu dừng và kết thúc tác vụ.
        Thread.currentThread().interrupt();
    } finally {
        releaseTaskResources();
    }
});

// Ở một luồng điều phối khác:
worker.interrupt();
```

Trong ví dụ, `doOneUnitOfWork()` phải có điểm kiểm tra interrupt hoặc thao tác chờ có thể ném `InterruptedException`. Khi bắt `InterruptedException`, trạng thái interrupt thường đã được xóa; đặt lại cờ nếu cần truyền tín hiệu dừng lên tầng gọi.

Không nên nuốt interrupt rồi tiếp tục chạy vô hạn. Với task trong `ExecutorService`, hãy thiết kế timeout, cancellation và cleanup để virtual thread có thể kết thúc đúng cách.

## 12. Đo lường và chẩn đoán virtual thread

### 12.1. Java Flight Recorder

JFR cung cấp các sự kiện liên quan đến vòng đời và trạng thái virtual thread. Tùy phiên bản JDK và cấu hình recording, có thể quan sát:

- Virtual thread bắt đầu và kết thúc.
- Virtual thread được mount/unmount.
- Virtual thread bị pin trong lúc chờ.
- Thời gian park hoặc các sự kiện liên quan đến scheduler.

Trên JDK 21, sự kiện `jdk.VirtualThreadPinned` có thể giúp phát hiện virtual thread bị pin lâu hơn ngưỡng cấu hình. Có thể ghi recording:

```bash
jcmd 24680 JFR.start name=virtual-threads settings=profile duration=120s filename=virtual-threads.jfr
```

Mở file bằng Java Mission Control, lọc sự kiện `jdk.VirtualThreadPinned` và xem stack trace để tìm vùng code giữ carrier. Sự kiện và mức chi tiết phụ thuộc JDK, recording template và ngưỡng event.

### 12.2. Trace pinning trên JDK 21–23

Với một số bản HotSpot JDK 21–23, có thể dùng:

```bash
java -Djdk.tracePinnedThreads=full -jar app.jar
```

Tùy chọn này hỗ trợ in stack trace khi virtual thread bị pin trong các tình huống được runtime nhận diện. Đây là công cụ chẩn đoán phụ thuộc phiên bản; JFR thường phù hợp hơn cho việc phân tích theo thời gian. Hành vi và tính sẵn có của cờ có thể thay đổi ở các JDK mới hơn.

### 12.3. Thread dump có virtual thread

Thread dump truyền thống như `jstack` hoặc `jcmd Thread.print` chủ yếu được thiết kế quanh platform thread và có thể không hiển thị đầy đủ hàng triệu virtual thread.

JDK 21 cung cấp lệnh dump mới để ghi thông tin virtual thread:

```bash
jcmd 24680 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

Có thể dùng `-format=text` nếu muốn định dạng văn bản. Tên lệnh, tùy chọn và mức hỗ trợ cần được kiểm tra bằng:

```bash
jcmd 24680 help Thread.dump_to_file
```

Thread dump giúp tìm virtual thread đang chờ, stack trace, carrier và trạng thái liên quan tùy định dạng. Với số lượng thread rất lớn, file dump có thể lớn và tốn thời gian tạo; nên thu thập có mục tiêu.

### 12.4. Kiểm tra số liệu ứng dụng

Khi đánh giá virtual thread, hãy theo dõi cùng lúc:

- Số virtual thread đang hoạt động và số task hoàn tất.
- Số carrier và mức sử dụng CPU.
- Thời gian chờ I/O, semaphore, monitor và connection pool.
- Số sự kiện pinning và thời gian pin.
- Latency p50/p95/p99, throughput và tỷ lệ timeout.
- Heap usage, allocation rate và số lượng ThreadLocal value nếu có dấu hiệu tăng bộ nhớ.

Số lượng virtual thread lớn tự nó không phải vấn đề. Điều cần hiểu là chúng đang chờ ở đâu, bao nhiêu tác vụ thực sự chạy trên CPU và tài nguyên nào đang trở thành nút thắt.

## 13. Khi nào nên dùng virtual thread?

| Loại workload | Virtual thread có phù hợp? | Lý do |
|---|---|---|
| Nhiều request chờ database hoặc HTTP | Thường phù hợp | Có thể giữ mô hình code tuần tự trong khi giải phóng carrier lúc chờ được hỗ trợ |
| Nhiều socket connection có thao tác blocking | Thường phù hợp | JDK networking APIs hỗ trợ virtual thread trong nhiều đường I/O |
| Tác vụ chủ yếu tính toán CPU-bound | Không tạo lợi ích song song tự động | CPU vẫn là tài nguyên giới hạn; cần kiểm soát mức parallelism |
| Tác vụ gọi native library block lâu | Cần đánh giá | Native call có thể pin carrier |
| Tác vụ giữ monitor trong lúc blocking trên JDK 21–23 | Cần xem lại thiết kế | Có thể pin carrier trong thời gian giữ monitor |
| Tác vụ cần giới hạn connection hoặc rate | Phù hợp nếu có giới hạn tài nguyên riêng | Virtual thread không thay thế connection pool hoặc semaphore |

Virtual thread là một lựa chọn về mô hình concurrency. Quyết định dùng nó nên dựa trên workload, thư viện I/O, giới hạn tài nguyên và khả năng quan sát của ứng dụng.

## 14. Quy trình chuyển ứng dụng sang virtual thread

1. **Xác định workload:** tìm các request/task chờ I/O nhiều và có thể dùng mô hình thread-per-task.
2. **Kiểm tra phiên bản JDK:** virtual thread được chuẩn hóa từ Java 21; ghi rõ khác biệt pinning giữa JDK 21–23 và JDK 24 trở lên.
3. **Kiểm tra thư viện:** xác định I/O dùng JDK API, native call hay thư viện có thể block carrier.
4. **Chuyển executor:** thử `newVirtualThreadPerTaskExecutor()` cho các tác vụ phù hợp.
5. **Giới hạn tài nguyên bên ngoài:** giữ connection pool, semaphore, rate limit và timeout theo năng lực hệ thống phụ thuộc.
6. **Rà soát ThreadLocal:** đánh giá footprint, dữ liệu kế thừa và cleanup.
7. **Kiểm tra pinning:** dùng JFR và công cụ theo phiên bản JDK.
8. **Đo hiệu năng:** so sánh latency, throughput, CPU, memory, số carrier và timeout dưới tải đại diện.
9. **Kiểm tra shutdown/cancellation:** bảo đảm task được interrupt hoặc hoàn tất, tài nguyên được đóng và executor được shutdown.
10. **Triển khai từng bước:** theo dõi production metrics và quay lại nếu có regression được xác nhận.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi virtual thread có một OS thread riêng | Nhiều virtual thread dùng chung một nhóm carrier platform thread |
| Carrier thread là một loại thread hoàn toàn khác platform thread | Carrier chính là platform thread đang chạy virtual thread |
| Virtual thread luôn gắn với một carrier | Nó có thể mount và unmount, rồi tiếp tục trên carrier khác |
| Blocking I/O luôn giữ carrier | Nhiều JDK API có thể unmount virtual thread; native/foreign call và một số tình huống pinning vẫn có thể giữ carrier |
| `synchronized` luôn pin virtual thread trên mọi JDK | Monitor pinning là vấn đề ở JDK 21–23; JDK 24 cải thiện qua JEP 491 |
| Virtual thread làm CPU-bound code nhanh hơn | CPU vẫn là giới hạn; virtual thread chủ yếu giúp workload chờ nhiều |
| Nên pool virtual thread giống platform thread | Mẫu phổ biến là một virtual thread cho mỗi task; giới hạn tài nguyên riêng |
| Có thể tạo virtual thread vô hạn mà không tốn bộ nhớ | Stack chunk, ThreadLocal, object và trạng thái task vẫn tiêu thụ heap |
| Tăng số virtual thread sẽ tăng số database connection | Connection pool và semaphore mới quyết định số kết nối đồng thời |
| Thread dump truyền thống luôn hiển thị mọi virtual thread | Dùng `Thread.dump_to_file` trên JDK hỗ trợ để thu dump virtual thread phù hợp |

## 16. Tự kiểm tra kiến thức

1. Virtual thread khác platform thread ở cách quản lý và ánh xạ tới OS thread như thế nào?
2. Carrier thread là gì và vì sao nó thực chất là platform thread?
3. Mô hình M:N có ý nghĩa gì đối với scheduler?
4. Mount và unmount diễn ra trong tình huống nào?
5. Vì sao TLAB hoặc stack chunk của virtual thread không nên bị nhầm với OS stack riêng cho từng virtual thread?
6. Vì sao virtual thread phù hợp với workload I/O-bound nhưng không tự tăng tốc workload CPU-bound?
7. Pinning là gì và ảnh hưởng ra sao đến carrier availability?
8. JDK 24 thay đổi vấn đề monitor pinning như thế nào so với JDK 21–23?
9. Vì sao native/foreign call có thể vẫn pin carrier?
10. Nên giới hạn database connection bằng cách nào khi có rất nhiều virtual thread?
11. ThreadLocal có rủi ro gì khi mỗi request có virtual thread riêng?
12. JFR và `Thread.dump_to_file` hỗ trợ điều tra virtual thread ra sao?

## 17. Ghi nhớ

Virtual thread là luồng Java nhẹ được JVM lập lịch lên carrier platform thread theo mô hình M:N. Carrier được hệ điều hành lập lịch; virtual thread có thể mount khi chạy và unmount khi chờ ở thao tác được hỗ trợ, nhờ đó carrier được dùng cho tác vụ khác. Scheduler là thành phần runtime bên dưới, khác với ExecutorService mà ứng dụng dùng để tạo task. Virtual thread đặc biệt hữu ích cho workload I/O-bound, nhưng không làm CPU hoặc tài nguyên ngoài trở nên vô hạn. Hãy kiểm tra pinning theo phiên bản JDK, giới hạn connection/rate bằng cơ chế riêng và dùng JFR/thread dump để xác định virtual thread đang chờ ở đâu.
