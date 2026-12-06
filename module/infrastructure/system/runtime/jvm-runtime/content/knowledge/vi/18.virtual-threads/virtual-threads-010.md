# Lựa chọn luồng nền tảng hoặc luồng ảo theo đặc điểm công việc

Java có hai cách triển khai thread thường dùng: **platform thread** gắn với một luồng hệ điều hành và **virtual thread** do JVM quản lý. Cả hai đều thực thi Java code, có stack, interrupt status và tham gia Java Memory Model. Điểm khác biệt quan trọng nằm ở chi phí tạo/sử dụng thread, cách chờ I/O, khả năng mở rộng số lượng tác vụ đồng thời và cách tài nguyên CPU được phân bổ.

Virtual thread đặc biệt hữu ích khi ứng dụng xử lý rất nhiều tác vụ độc lập, phần lớn thời gian chờ I/O hoặc chờ một thao tác có thể park. Một virtual thread có thể tạm dừng mà không giữ carrier platform thread, để carrier thực thi virtual thread khác. Nhờ đó, ứng dụng có thể dùng mô hình thread-per-request dễ đọc mà vẫn phục vụ concurrency lớn.

Platform thread vẫn phù hợp với công việc CPU-bound, số lượng thread có giới hạn, tác vụ cần gắn với tài nguyên hoặc thư viện native đặc thù, và những nơi cần kiểm soát trực tiếp số worker chạy song song. Virtual thread không làm CPU nhanh hơn và không làm tài nguyên bên ngoài trở nên vô hạn.

Bài học này đưa ra cách chọn theo đặc điểm workload, giải thích scheduler và carrier, các giới hạn pinning theo phiên bản JDK, cách quản lý tài nguyên và phương pháp đo trước khi chuyển một dịch vụ sang virtual threads.

## 1. Platform thread và virtual thread khác nhau thế nào?

**Platform thread** là thread Java được ánh xạ gần như một-một tới native operating-system thread. Khi platform thread chạy hoặc block, một OS thread được sử dụng cho nó. Việc tạo và duy trì số lượng lớn platform thread tiêu tốn tài nguyên native, stack và chi phí scheduling của hệ điều hành.

**Virtual thread** là thread do Java runtime quản lý. Nó không cần giữ một OS thread riêng trong toàn bộ vòng đời. Khi virtual thread chạy, nó được thực thi trên một platform thread gọi là **carrier thread**. Khi virtual thread thực hiện thao tác blocking được runtime hỗ trợ, nó có thể unmount khỏi carrier; carrier sau đó chạy virtual thread khác. Khi điều kiện chờ hoàn tất, virtual thread được schedule trở lại trên một carrier.

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Ánh xạ tới OS thread | Thường một-một | Nhiều virtual thread được multiplex trên ít carrier thread hơn |
| Chi phí tạo | Cao hơn, có tài nguyên native và stack riêng | Thấp hơn đáng kể trong các workload phù hợp |
| Số lượng thường dùng | Thường giới hạn theo CPU và tài nguyên | Có thể tạo số lượng rất lớn |
| Blocking I/O hỗ trợ | Giữ OS thread trong lúc block | Thường unmount để nhường carrier |
| CPU-bound work | Chạy trên OS thread; phù hợp với pool giới hạn | Vẫn cần CPU và carrier; không tăng năng lực tính toán |
| Scheduling | Chủ yếu do OS scheduler | JVM scheduler chọn carrier; OS scheduler chọn thời gian CPU cho carrier |
| Stack | Stack native của OS thread | Stack logic được quản lý bởi JVM, có thể lưu thành stack chunks trên heap |
| Phù hợp | Worker có giới hạn, CPU parallelism, tương tác native đặc thù | Nhiều tác vụ đồng thời chủ yếu chờ I/O |

Virtual thread được chuẩn hóa trong Java 21 qua JEP 444. Các JVM khác có thể có cơ chế tương tự nhưng chi tiết triển khai không nhất thiết giống HotSpot.

### 1.1. Virtual thread không phải thread pool nhỏ hơn

Một virtual thread đại diện cho một luồng thực thi riêng, có stack và trạng thái riêng. Nó không phải một task được tái sử dụng trong một worker như thread pool truyền thống.

Mô hình phổ biến là tạo một virtual thread cho mỗi tác vụ:

~~~java
Thread.startVirtualThread(() -> handleRequest());
~~~

Hoặc dùng executor tạo virtual thread cho từng task:

~~~java
try (var executor =
         java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
~~~

Executor này quản lý vòng đời và submit task; nó không tái sử dụng một nhóm virtual thread cố định. Không nên tạo một pool nhỏ virtual thread chỉ để mô phỏng platform thread pool, trừ khi có một giới hạn nghiệp vụ riêng cần áp dụng bằng semaphore hoặc cơ chế backpressure.

## 2. Quy tắc chọn nhanh theo workload

Hãy bắt đầu từ thời gian tác vụ dành cho CPU so với thời gian chờ:

- Nếu mỗi task dành phần lớn thời gian chờ database, HTTP, socket, file hoặc queue và cần phục vụ rất nhiều task đồng thời, virtual thread thường là lựa chọn tốt.
- Nếu mỗi task chủ yếu tính toán, nén, mã hóa, xử lý ảnh hoặc chạy thuật toán CPU-bound, số thread chạy đồng thời nên gần với số CPU khả dụng; platform thread pool giới hạn thường phù hợp hơn.
- Nếu workload hỗn hợp, có thể dùng virtual thread cho orchestration và blocking I/O, còn các đoạn CPU-bound được đưa qua một executor platform thread có giới hạn.
- Nếu thư viện native hoặc driver có hành vi gắn chặt với OS thread, cần kiểm tra tính tương thích và đo pinning trước khi chuyển.

### 2.1. Ma trận lựa chọn

| Đặc điểm công việc | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Hàng chục nghìn request đồng thời, mỗi request chờ nhiều lần I/O | Virtual thread | Chờ I/O hỗ trợ có thể nhường carrier |
| API gateway gọi nhiều dịch vụ downstream | Virtual thread, kèm giới hạn concurrency | Mô hình blocking dễ đọc; vẫn phải bảo vệ downstream |
| Xử lý batch tính toán nặng trên tất cả core | Platform thread pool giới hạn | Kiểm soát số worker runnable theo CPU |
| Một số ít tác vụ nền chạy lâu và tiêu thụ CPU liên tục | Platform thread | Số lượng nhỏ, quản lý CPU rõ ràng |
| Task hỗn hợp: I/O nhiều, CPU burst ngắn | Virtual thread; CPU nặng chuyển sang pool riêng | Không để CPU-bound task chiếm carrier quá lâu |
| Native library yêu cầu thread affinity | Platform thread hoặc kiểm thử chuyên biệt | Cần bảo đảm hợp đồng native |
| Ứng dụng hiện có thread pool giới hạn để bảo vệ database | Có thể chuyển worker sang virtual thread nhưng giữ giới hạn database | Giới hạn tài nguyên vẫn cần thiết |
| Workload có ít task đồng thời | Cả hai đều có thể phù hợp | Chi phí thread có thể không phải yếu tố quyết định |

Không có một tỷ lệ I/O/CPU duy nhất quyết định lựa chọn. Cần xét thời gian chờ, số task đồng thời, CPU quota, giới hạn kết nối và yêu cầu latency của dịch vụ.

## 3. Scheduler và carrier của virtual thread

Virtual thread không tự chạy trên CPU. JVM dùng một scheduler để gán virtual thread runnable lên các carrier platform thread. Trong HotSpot, scheduler mặc định được triển khai dựa trên ForkJoinPool ở chế độ work-stealing.

Có thể hình dung:

~~~text
Rất nhiều virtual threads
   VT-1   VT-2   VT-3   VT-4   ... VT-N
     \      |      /      |
      \     |     /       |
       JVM virtual-thread scheduler
                 |
       Carrier platform threads
          C1      C2      C3
           |       |       |
        OS thread OS thread OS thread
           |       |       |
                CPU cores
~~~

Số virtual thread có thể lớn hơn nhiều số carrier. Khi VT-1 block ở một thao tác hỗ trợ unmount, scheduler có thể dùng carrier đó để chạy VT-2 thay vì giữ carrier đứng chờ.

### 3.1. Carrier thread

Carrier là platform thread đang thực thi virtual thread tại một thời điểm. Virtual thread có thể chạy trên carrier khác sau khi được unmount và schedule lại. Vì vậy, không được giả định một virtual thread luôn chạy trên cùng một OS thread.

Điều này có hệ quả với code dùng ThreadLocal trên carrier, native thread-local storage hoặc thư viện giả định thread identity ổn định. ThreadLocal của virtual thread gắn với virtual thread, nhưng dữ liệu native gắn với carrier có thể có semantics khác.

### 3.2. Parallelism và số carrier

HotSpot có các thuộc tính hệ thống để điều chỉnh scheduler, chẳng hạn:

- jdk.virtualThreadScheduler.parallelism: mức parallelism mục tiêu của scheduler.
- jdk.virtualThreadScheduler.maxPoolSize: giới hạn số carrier platform thread mà scheduler có thể tạo trong một số tình huống bù đắp.

Giá trị mặc định thường dựa trên số processor mà JVM nhận diện. Các thuộc tính này là chi tiết triển khai HotSpot/JDK; hãy kiểm tra tài liệu đúng phiên bản trước khi điều chỉnh.

Tăng parallelism không phải cách để tạo thêm CPU. Nếu container chỉ có quota tương đương hai CPU, tăng số carrier runnable có thể làm tăng context switching và CPU contention mà không tăng throughput. Trước tiên hãy kiểm tra CPU quota, cpuset và mức CPU thực tế.

## 4. Virtual thread nhường carrier khi nào?

Lợi ích lớn của virtual thread xuất hiện khi nó chờ ở các thao tác blocking mà JVM có thể phối hợp. Trong những trường hợp được hỗ trợ, runtime lưu trạng thái stack của virtual thread, unmount nó khỏi carrier và để carrier chạy task khác.

Các tình huống thường phù hợp gồm:

- Chờ socket I/O qua API Java được tích hợp với virtual threads.
- Chờ queue hoặc synchronizer trong thư viện concurrent của JDK.
- Sleep hoặc park.
- Chờ một số thao tác blocking do runtime quản lý.

Khi thao tác hoàn tất hoặc tín hiệu đánh thức đến, virtual thread được đưa về trạng thái runnable và scheduler gán nó lên carrier để tiếp tục.

Không phải mọi lời gọi method có tên blocking đều unmount. Một lời gọi native hoặc thư viện bên thứ ba có thể block trực tiếp trên carrier. Cần kiểm tra API, JDK version và event pinning thay vì suy ra chỉ từ tên method.

### 4.1. Ví dụ thread-per-request

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.Executors;

public class FetchService {
    private final HttpClient client = HttpClient.newHttpClient();

    public void serveRequests() {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (URI uri : requestUris()) {
                executor.submit(() -> fetch(uri));
            }
        }
    }

    private String fetch(URI uri) throws Exception {
        var request = HttpRequest.newBuilder(uri).GET().build();
        var response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        return response.body();
    }

    private Iterable<URI> requestUris() {
        return java.util.List.of(
            URI.create("https://service-a.example"),
            URI.create("https://service-b.example"));
    }
}
~~~

Ví dụ minh họa cách tổ chức task. Trong ứng dụng thực tế, không nên submit vô hạn một lượng công việc không giới hạn mà không có backpressure, deadline, giới hạn downstream và xử lý exception. Executor virtual thread không tự giới hạn số request đồng thời.

### 4.2. Blocking không đồng nghĩa CPU bị giữ

Khi virtual thread unmount thành công, nó không giữ carrier trong lúc chờ. Nhưng request vẫn chiếm các tài nguyên khác: object trên heap, request context, buffer, connection hoặc slot trong semaphore. Virtual threads giảm chi phí thread waiting; chúng không xóa chi phí trạng thái của mỗi request.

## 5. CPU-bound và I/O-bound cần cách quản lý khác nhau

### 5.1. CPU-bound

Ví dụ:

~~~java
long checksum = 0;
for (long i = 0; i < 1_000_000_000L; i++) {
    checksum += transform(i);
}
~~~

Đoạn code này cần CPU liên tục. Virtual thread không thể unmount chỉ vì computation đang tốn CPU. Nó tiếp tục chiếm carrier và CPU cho tới khi kết thúc, yield hoặc gặp điểm chờ.

Nếu tạo hàng chục nghìn virtual thread chạy computation nặng cùng lúc, scheduler vẫn chỉ có số carrier hữu hạn và CPU có quota hữu hạn. Các task sẽ cạnh tranh nhau, tăng latency và có thể làm giảm throughput.

Với CPU-bound workload, hãy dùng một executor platform thread có số worker được giới hạn theo CPU và đo tải. Ví dụ:

~~~java
int processors = Runtime.getRuntime().availableProcessors();

var cpuExecutor = java.util.concurrent.Executors
    .newFixedThreadPool(processors);
~~~

Đây là điểm bắt đầu, không phải công thức tối ưu. Cần cân nhắc CPU quota trong container, thời gian task, blocking phụ và các dịch vụ khác dùng cùng CPU.

### 5.2. I/O-bound

Ví dụ một request gọi nhiều dependency tuần tự:

~~~java
Result handleRequest(Request request) throws Exception {
    User user = userClient.load(request.userId());
    Account account = accountClient.load(user.accountId());
    return reportClient.create(user, account);
}
~~~

Nếu mỗi lời gọi chờ network, platform thread truyền thống bị giữ trong lúc chờ. Với virtual thread và API hỗ trợ unmount, carrier có thể phục vụ task khác trong khoảng chờ. Code vẫn giữ cấu trúc tuần tự, dễ đọc và dễ xử lý exception.

### 5.3. Workload hỗn hợp

Một request có thể gọi database, sau đó thực hiện một phép tính CPU nặng. Có thể giữ orchestration trên virtual thread nhưng gửi phần tính toán nặng sang executor platform thread có giới hạn:

~~~java
var cpuExecutor = Executors.newFixedThreadPool(
    Runtime.getRuntime().availableProcessors());

try (var virtualExecutor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Result> result = virtualExecutor.submit(() -> {
        Data data = loadFromDatabase();
        return cpuExecutor.submit(() -> compute(data)).get();
    });
}
~~~

Ví dụ này chỉ minh họa phân tách tài nguyên. Trong production, cần quản lý lifecycle của cả hai executor, deadline, cancellation và exception. Tránh block trong virtual thread chờ CPU pool nếu thiết kế có thể tạo vòng chờ hoặc cạn worker; cần có giới hạn queue và timeout rõ ràng.

## 6. Không dùng virtual thread pool để giới hạn concurrency

Một khác biệt quan trọng so với thread pool truyền thống là virtual thread thường được tạo theo từng task. Nếu mục tiêu là giới hạn số request đồng thời tới database, hãy giới hạn database access trực tiếp thay vì giới hạn số virtual thread.

Ví dụ:

~~~java
import java.util.concurrent.Semaphore;

final class DatabaseGateway {
    private final Semaphore permits = new Semaphore(40);

    Result query(Query query) throws Exception {
        permits.acquire();
        try {
            return executeQuery(query);
        } finally {
            permits.release();
        }
    }

    private Result executeQuery(Query query) {
        return new Result();
    }
}
~~~

Semaphore giới hạn số tác vụ đồng thời đi vào phần database. Các virtual thread khác có thể chờ permit; trong JDK implementation phù hợp, chúng có thể park mà không giữ carrier.

Trong thực tế, hãy dùng connection pool với giới hạn phù hợp và deadline chờ connection. Semaphore chỉ là minh họa; không nên tạo hai tầng giới hạn độc lập nếu connection pool đã cung cấp giới hạn và timeout cần thiết.

### 6.1. Các tài nguyên vẫn phải giới hạn

Virtual thread không làm tăng vô hạn:

- Database connections.
- HTTP connections hoặc concurrent requests tới downstream.
- File descriptors và socket buffers.
- Memory của request, response và object graph.
- Rate limit của API bên ngoài.
- CPU, disk throughput và network bandwidth.

Hãy dùng connection pool, semaphore, bounded queue, rate limiter, timeout và backpressure ở đúng ranh giới tài nguyên.

### 6.2. Vì sao không nên pool virtual thread?

Virtual thread được thiết kế để tạo với chi phí thấp và kết thúc sau một task. Pooling chúng làm mất mô hình thread-per-task, thêm lifecycle và queue management không cần thiết. Nếu cần giới hạn tài nguyên, hãy giới hạn tài nguyên đó thay vì tái sử dụng virtual thread.

Platform thread vẫn thường được pool vì tạo OS thread tốn chi phí và cần kiểm soát số worker.

## 7. Pinning: khi virtual thread không thể unmount

Virtual thread bị **pin** khi nó đang chạy trên carrier nhưng runtime không thể tách nó khỏi carrier tại thời điểm cần block. Khi đó, carrier bị giữ trong suốt thời gian chờ. Nếu nhiều virtual thread cùng pin, số carrier khả dụng giảm và scheduler có thể không đạt được concurrency mong muốn.

Trong JDK 21–23, các trường hợp quan trọng có thể gây pinning gồm:

- Virtual thread thực hiện blocking operation khi đang giữ monitor trong vùng synchronized/method synchronized, hoặc bị block khi chờ lấy một monitor.
- Virtual thread thực hiện native hoặc foreign function call có hành vi block trong khi vẫn gắn với carrier.

Pinning do monitor đã được xử lý trong JDK 24 qua JEP 491. Native/foreign call và các trường hợp đặc thù vẫn cần được kiểm tra theo JDK và API.

### 7.1. Ví dụ pinning trên JDK 21–23

~~~java
final class LegacyClient {
    synchronized Response callRemote() throws Exception {
        return blockingNetworkCall();
    }
}
~~~

Nếu virtual thread gọi method này và thao tác network block khi monitor đang được giữ, trên JDK 21–23 virtual thread có thể bị pin vào carrier. Nhiều request cùng đi qua vùng này có thể làm carrier pool thiếu khả năng phục vụ task khác.

Giải pháp thiết kế thường là tránh giữ monitor trong lúc I/O:

~~~java
final class Client {
    private final Object lock = new Object();
    private CachedValue cached;

    Response callRemote() throws Exception {
        Config config;
        synchronized (lock) {
            config = snapshotConfig();
        }

        return blockingNetworkCall(config);
    }
}
~~~

Ví dụ này đưa I/O ra ngoài synchronized. Nếu cần đồng bộ kết quả hoặc chống tải trùng lặp, hãy thiết kế một protocol riêng. Không bỏ lock nếu nó đang bảo vệ invariant cần thiết.

### 7.2. JDK 24 và JEP 491

JEP 491 thay đổi cách đồng bộ monitor trong HotSpot để virtual thread có thể unmount khi block trong synchronized construct. Do đó, lời khuyên cũ “không bao giờ block trong synchronized vì sẽ pin virtual thread” không còn áp dụng cho monitor pinning trên JDK 24 trở lên.

Tuy nhiên, monitor contention vẫn tồn tại. Nếu thread A giữ monitor trong lúc chờ I/O, thread B vẫn không thể vào vùng synchronized dùng cùng monitor. JEP 491 giải phóng carrier cho thread đang block; nó không làm critical section ngắn hơn hoặc loại bỏ serialization.

### 7.3. Native và foreign calls

Một native method hoặc foreign function có thể chạy ngoài cơ chế blocking mà JVM biết cách unmount. Khi call đó block, virtual thread có thể vẫn giữ carrier. Hãy kiểm tra tài liệu thư viện, JFR pinning event và behavior trên đúng OS/JDK.

Nếu native call có thể block lâu, cân nhắc chạy nó trên một executor platform thread có giới hạn để bảo vệ carrier scheduler. Việc tách này cũng giúp đặt timeout và giới hạn số lời gọi native đồng thời.

## 8. ThreadLocal và trạng thái gắn với thread

Virtual thread có thể có ThreadLocal riêng. Nhưng vì có thể tạo hàng triệu virtual thread trong một workload, không nên lưu object lớn hoặc context nặng trong ThreadLocal nếu không cần thiết.

Các rủi ro:

- Mỗi virtual thread có thể giữ một bản value riêng.
- Value được giữ tới khi thread kết thúc và các tham chiếu liên quan được thu hồi.
- ThreadLocal không tự động được dọn sau mỗi request như một số người quen từ thread pool.
- Thư viện cũ có thể dùng ThreadLocal để cache buffer lớn hoặc giữ context mà không có lifecycle rõ.

Với platform thread pool, ThreadLocal value có thể tồn tại qua nhiều task vì worker được tái sử dụng; phải xóa hoặc thay context đúng cách. Với virtual thread, vòng đời ngắn hơn nhưng số thread rất lớn có thể làm tổng lượng value tăng đáng kể.

### 8.1. Không dùng ThreadLocal để gắn với carrier

ThreadLocal của virtual thread đi theo virtual thread khi nó unmount và remount trên carrier khác. Không dùng ThreadLocal của platform carrier để lưu trạng thái nghiệp vụ rồi giả định virtual thread sẽ luôn quay lại cùng carrier.

Native thread-local storage có thể gắn với OS thread thay vì virtual thread. Nếu thư viện native phụ thuộc trạng thái đó, cần xác minh semantics khi chạy trên virtual threads.

## 9. Thread identity, synchronization và shared state

Virtual thread vẫn là một Java Thread. Nó có thể dùng synchronized, Lock, Condition, volatile, Atomic classes, ThreadLocal và interrupt theo các hợp đồng Java tương ứng.

Tuy nhiên, không nên dùng identity hoặc tên thread làm khóa nghiệp vụ. Virtual thread có thể đổi carrier, và scheduler không bảo đảm affinity tới một OS thread cụ thể.

### 9.1. synchronized vẫn có ngữ nghĩa monitor

Virtual threads không thay đổi Java Memory Model. Nếu nhiều virtual thread truy cập shared mutable state, vẫn cần đồng bộ đúng cách. JDK 24 loại bỏ pinning do monitor trong trường hợp được JEP 491 xử lý, nhưng lock contention và deadlock vẫn có thể xảy ra.

### 9.2. Không giữ lock trong lúc chờ dependency

Ngay cả khi không còn pin carrier do synchronized trên JDK 24, giữ lock trong lúc gọi database hoặc HTTP vẫn có thể:

- Tuần tự hóa nhiều request.
- Làm lock owner giữ critical section rất lâu.
- Tạo lock-order cycle hoặc deadlock.
- Làm thread khác chờ trong thời gian dài.
- Làm tăng tail latency.

Tách I/O ra khỏi critical section khi semantics cho phép. Nếu phải giữ lock, hãy đo thời gian giữ và số thread chờ.

## 10. API tạo và quản lý virtual thread

Các API phổ biến từ Java 21:

~~~java
// Tạo và bắt đầu ngay một virtual thread.
Thread thread = Thread.startVirtualThread(() -> doWork());

// Tạo Thread nhưng tự gọi start.
Thread thread2 = Thread.ofVirtual()
    .name("request-", 0)
    .unstarted(() -> doWork());
thread2.start();

// Thread factory tạo virtual thread.
ThreadFactory factory = Thread.ofVirtual()
    .name("worker-", 0)
    .factory();

// Executor tạo một virtual thread cho mỗi task.
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> doWork());
}
~~~

Có thể kiểm tra loại thread:

~~~java
if (Thread.currentThread().isVirtual()) {
    // Đang chạy trên virtual thread.
}
~~~

Một số điểm cần nhớ:

- Virtual thread luôn là daemon thread.
- Không thể đổi virtual thread thành non-daemon.
- Virtual thread không có thread priority theo cách platform thread sử dụng; yêu cầu priority không phải cơ chế điều khiển scheduler phù hợp.
- Không nên dựa vào thứ tự chạy giữa các virtual thread.
- Virtual thread không có affinity cố định tới carrier.
- Thread name vẫn hữu ích cho log, nhưng hàng triệu tên thread không nên tạo log volume không kiểm soát.

### 10.1. Executor lifecycle

Executor tạo virtual thread theo task vẫn cần đóng và chờ task hoàn tất. Dùng try-with-resources khi phù hợp:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(this::load);
    String value = future.get();
}
~~~

Trong service dài hạn, executor có thể là thành phần được quản lý theo lifecycle của service. Hãy xác định shutdown, cancellation và deadline rõ ràng; không tạo executor mới cho mỗi request mà không có lý do.

## 11. Cancellation, timeout và deadline

Virtual thread không làm thay đổi nguyên tắc cancellation. Interrupt vẫn là tín hiệu phối hợp. Nếu task đang chờ ở API interruptible, nó có thể được đánh thức; nếu đang chạy CPU-bound code hoặc native call không hỗ trợ interrupt, task cần cơ chế dừng riêng.

~~~java
Future<Response> future = executor.submit(this::callRemote);

try {
    return future.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException e) {
    future.cancel(true);
    throw e;
}
~~~

Timeout trên Future không tự động bảo đảm downstream đã ngừng xử lý. Cần truyền deadline xuống HTTP client/database driver nếu API hỗ trợ, và đóng hoặc hủy resource theo hợp đồng của thư viện.

Với chuỗi nhiều dependency, dùng một deadline tổng thay vì đặt timeout đầy đủ riêng cho từng bước. Nếu mỗi bước được phép chờ 500 ms, ba bước tuần tự có thể làm tổng latency vượt 1,5 giây. Tính remaining time từ một deadline monotonic.

## 12. Quan sát virtual threads và pinning

Đừng đánh giá virtual threads chỉ bằng số thread trong một thread dump truyền thống. Cần dùng công cụ hỗ trợ virtual thread và event tương ứng của JDK.

### 12.1. Java Flight Recorder

JFR có thể cung cấp event như:

- jdk.VirtualThreadStart.
- jdk.VirtualThreadEnd.
- jdk.VirtualThreadPinned.
- jdk.VirtualThreadSubmitFailed trên các phiên bản cung cấp event này.
- Thread CPU load, socket I/O, monitor contention và các event runtime khác.

Danh sách event và cấu hình mặc định thay đổi theo JDK. Kiểm tra metadata trước khi dựa vào một event:

~~~shell
jfr metadata recording.jfr
jfr summary recording.jfr
~~~

Có thể ghi một recording profile:

~~~shell
jcmd <pid> JFR.start name=virtual-thread-analysis settings=profile duration=120s filename=virtual-thread-analysis.jfr
~~~

Sau đó lọc event nếu chúng tồn tại trong recording:

~~~shell
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadStart,jdk.VirtualThreadEnd virtual-thread-analysis.jfr
~~~

Event VirtualThreadPinned có thể cung cấp stack và thời lượng pinning, tùy phiên bản và settings. Nếu không thấy event, chưa thể kết luận không có pinning: recording có thể không bật event, ngưỡng ghi nhận có thể không phù hợp hoặc JDK không cung cấp event đó.

### 12.2. Thread dump

Có thể dùng lệnh chẩn đoán riêng cho virtual threads nếu JDK hỗ trợ:

~~~shell
jcmd <pid> help Thread.dump_to_file
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Cú pháp, format và khả năng liệt kê virtual thread phụ thuộc JDK. Hãy dùng help của tiến trình đang chạy. Thread dump JSON có thể chứa số lượng lớn thread; chọn thời điểm, lưu trữ và xử lý file có kiểm soát.

Thread dump giúp tìm virtual thread đang chờ, stack của task, lock owner và trạng thái thực thi. JFR bổ sung timeline và duration; hai nguồn nên được đọc cùng metrics ứng dụng.

### 12.3. Metrics cần theo dõi

- Số virtual thread đang sống và số task đang chạy.
- Số carrier và mức CPU của carrier.
- Số event pinning và tổng thời gian pinning.
- Queue depth và thời gian chờ ở database/HTTP pool.
- Số request đang chờ semaphore hoặc rate limiter.
- Heap occupancy, allocation rate và GC pause.
- p50/p95/p99 latency, timeout và error rate.
- CPU quota và throttling trong container.

Một ứng dụng có hàng trăm nghìn virtual thread waiting có thể hoạt động bình thường nếu heap và downstream được kiểm soát. Số lượng thread lớn tự nó không chứng minh rò rỉ hoặc scheduler bị nghẽn.

## 13. Chuyển ứng dụng platform thread sang virtual thread

Không nên thay mọi ExecutorService bằng virtual-thread executor trong một lần rồi kết luận hiệu năng từ một bài test. Chuyển đổi theo ranh giới workload:

1. Xác định pool nào chủ yếu xử lý blocking I/O.
2. Xác định pool nào giới hạn CPU hoặc bảo vệ resource.
3. Kiểm tra thư viện có hỗ trợ virtual thread và interrupt/timeout không.
4. Tìm synchronized giữ qua blocking operation trên JDK 21–23.
5. Kiểm tra native/foreign call và ThreadLocal.
6. Chuyển một workload đại diện sang thread-per-task.
7. Giữ giới hạn connection, rate và concurrency ở resource boundary.
8. Đo throughput, latency, heap, CPU, GC và pinning.
9. Mở rộng từng bước và theo dõi lỗi/timeout.

### 13.1. Không xóa mọi pool

Một số pool vẫn có nhiệm vụ quan trọng:

- CPU executor giới hạn số task compute chạy song song.
- Database connection pool giới hạn connection.
- HTTP connection pool quản lý kết nối và giới hạn theo client.
- Scheduler quản lý tác vụ định kỳ.
- Executor cho native call giới hạn số lời gọi có thể pin carrier.

Virtual thread thay đổi cách biểu diễn concurrency của tác vụ. Nó không loại bỏ nhu cầu giới hạn tài nguyên và lập lịch cho workload chuyên biệt.

### 13.2. Kiểm tra thư viện bên thứ ba

Thư viện cũ có thể:

- Block trong native method.
- Dùng ThreadLocal để cache buffer lớn.
- Giả định thread identity ổn định.
- Giữ monitor trong lúc I/O.
- Dùng synchronized hoặc lock quá rộng.
- Không phản hồi interrupt hoặc timeout.

Không cần loại bỏ thư viện ngay khi thấy các pattern này. Hãy đo trên đúng JDK và workload, sau đó chọn cách nâng cấp, cấu hình hoặc cô lập phần blocking.

## 14. Benchmark virtual threads công bằng

Một benchmark sai có thể khiến kết luận ngược. Đặc biệt, so sánh một pool 200 platform thread với một triệu virtual thread mà không giữ cùng workload, connection limit và CPU quota sẽ không có ý nghĩa.

Nguyên tắc:

- Dùng workload đại diện có thời gian chờ I/O tương tự production.
- Giữ nguyên giới hạn database, HTTP và rate limiter.
- Dùng cùng CPU quota, heap size, JDK và collector.
- Có warmup và nhiều lần chạy.
- Đo throughput, p95/p99, CPU, heap, allocation và GC.
- Ghi số task đồng thời, số carrier và pinning.
- Tách CPU-bound và I/O-bound test.
- Không dùng Thread.sleep làm đại diện đầy đủ cho network/database nếu mục tiêu là đo stack, driver hoặc connection pool.

### 14.1. Câu hỏi benchmark cần trả lời

| Chỉ số | Điều cần hiểu |
|---|---|
| Throughput | Có xử lý được nhiều request hơn không? |
| p95/p99 latency | Tail latency có cải thiện hay xấu đi? |
| CPU usage | Có giảm chi phí thread hay chỉ tăng scheduling? |
| Heap/GC | Nhiều virtual thread và request context có làm tăng heap pressure không? |
| Carrier utilization | Carrier có bị pin hoặc chạy CPU-bound quá lâu không? |
| Downstream saturation | Database/HTTP service có bị quá tải không? |
| Timeout/error | Concurrency cao có làm tăng lỗi và retry không? |

Một hệ thống có thể tăng throughput nhờ virtual threads nhưng cũng làm downstream quá tải vì trước đây platform thread pool vô tình giới hạn số request. Đây không phải lý do để quay lại mô hình thread đắt hơn; đó là tín hiệu cần đặt giới hạn concurrency đúng tại resource boundary.

## 15. Ví dụ chọn mô hình cho ba dịch vụ

### 15.1. Dịch vụ REST gọi nhiều dependency

Đặc điểm:
- Mỗi request gọi database và hai HTTP service.
- Phần lớn thời gian là network wait.
- Cần xử lý nhiều request đồng thời.

Lựa chọn khởi đầu: virtual thread per request. Giữ connection pool, timeout, rate limiter và bulkhead cho từng dependency. Đo pinning nếu chạy JDK 21–23 hoặc có native client.

### 15.2. Dịch vụ xử lý ảnh

Đặc điểm:
- Mỗi task thực hiện decode, resize và encode.
- CPU tiêu thụ gần như liên tục.
- Số worker nên theo CPU và memory bandwidth.

Lựa chọn khởi đầu: platform thread pool có giới hạn hoặc executor compute chuyên dụng. Virtual thread không tăng số core; tạo hàng nghìn virtual thread cho các phép tính nặng có thể chỉ làm tăng runnable queue và memory overhead.

### 15.3. Worker đọc message rồi gọi API

Đặc điểm:
- Worker nhận message, gọi API và chờ response.
- Có một phần xử lý CPU ngắn.
- Broker và downstream có giới hạn.

Lựa chọn khởi đầu: virtual thread cho mỗi message hoặc mỗi đơn vị công việc, nhưng giới hạn số message in-flight theo broker/downstream capacity. Nếu bước transform nặng, chuyển nó sang CPU executor riêng.

## 16. Bảng quyết định cuối cùng

| Câu hỏi | Nếu câu trả lời là có | Hướng lựa chọn |
|---|---|---|
| Task chủ yếu chờ I/O hoặc synchronizer hỗ trợ? | Có | Ưu tiên thử virtual thread |
| Cần hàng nghìn hoặc hàng chục nghìn task đồng thời? | Có | Virtual thread thường phù hợp |
| Task liên tục tiêu thụ CPU? | Có | Dùng pool platform thread giới hạn |
| Thư viện native yêu cầu OS thread affinity? | Có | Kiểm tra kỹ; có thể cô lập trên platform thread |
| Cần giới hạn database/downstream? | Có | Dùng connection pool, semaphore hoặc rate limiter |
| Code giữ synchronized trong lúc blocking? | Có | Kiểm tra JDK; JDK 21–23 có thể pin, JDK 24 xử lý monitor pinning |
| Có ThreadLocal chứa object lớn? | Có | Đánh giá tổng memory khi số virtual thread tăng |
| Không có metrics về pinning và latency? | Có | Thu JFR/metrics trước khi tuning scheduler |

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Virtual thread nhanh hơn platform thread trong mọi workload | Lợi ích chủ yếu là scalability cho nhiều task chờ; CPU-bound không tự nhanh hơn |
| Một virtual thread luôn giữ một OS thread | Virtual thread được multiplex trên carrier và có thể unmount |
| Virtual thread không dùng CPU | Khi chạy, nó dùng CPU thông qua carrier |
| Tạo hàng triệu virtual thread luôn miễn phí | Mỗi thread và task vẫn có stack state, object, context và tài nguyên |
| Virtual thread giải quyết database connection limit | Connection pool và downstream vẫn cần giới hạn |
| Nên pool virtual thread như platform thread | Thường tạo một virtual thread cho mỗi task; giới hạn resource ở nơi sử dụng |
| Mọi blocking call đều unmount | Native/foreign call và API không tích hợp có thể giữ carrier |
| synchronized luôn pin virtual thread trên mọi JDK | JDK 24 xử lý monitor pinning qua JEP 491; JDK 21–23 cần chú ý |
| JDK 24 loại bỏ mọi pinning | Native/foreign call và trường hợp đặc thù vẫn cần kiểm tra |
| Virtual thread luôn chạy trên cùng carrier | Scheduler có thể remount nó lên carrier khác |
| ThreadLocal luôn rẻ vì virtual thread nhẹ | Value trong ThreadLocal vẫn tiêu thụ heap theo số thread |
| Tăng scheduler parallelism tạo thêm CPU | Carrier nhiều hơn không tăng CPU quota hoặc core count |
| Số virtual thread lớn đồng nghĩa thread leak | Cần xem vòng đời, trạng thái, heap, tiến độ và task pending |

## 18. Quy trình chọn và triển khai

Trước khi chọn loại thread cho một service:

1. **Phân loại workload:** tỷ lệ CPU, I/O wait, lock wait và native call.
2. **Đo concurrency thực tế:** số request/task đồng thời, thời gian chờ và tail latency.
3. **Xác định tài nguyên giới hạn:** CPU, database, HTTP, file descriptor, heap và rate limit.
4. **Kiểm tra JDK:** virtual threads ổn định từ Java 21; pinning behavior khác giữa JDK 21–23 và JDK 24+.
5. **Kiểm tra dependency:** native calls, ThreadLocal, synchronized và interrupt support.
6. **Chọn mô hình:** virtual thread cho task I/O-bound nhiều; platform pool cho compute-bound hoặc native worker giới hạn.
7. **Đặt backpressure:** connection pool, semaphore, bounded queue, rate limiter và deadline.
8. **Triển khai thử:** chuyển một endpoint hoặc worker group có thể rollback.
9. **Quan sát:** JFR, thread dump, CPU, heap, GC, pinning, p95/p99 và downstream metrics.
10. **Mở rộng:** chỉ mở rộng khi kết quả cải thiện và dependency vẫn trong giới hạn.

## 19. Ghi nhớ

- Platform thread ánh xạ gần như một-một tới OS thread; virtual thread được JVM multiplex trên carrier platform threads.
- Virtual thread hữu ích cho concurrency lớn với nhiều thao tác blocking được runtime hỗ trợ.
- Khi virtual thread unmount, carrier có thể chạy task khác; virtual thread vẫn giữ trạng thái và stack riêng.
- CPU-bound task vẫn cần CPU và carrier; platform pool giới hạn thường phù hợp để kiểm soát compute parallelism.
- Không pool virtual thread chỉ để tiết kiệm chi phí tạo; tạo một virtual thread cho mỗi task là mô hình thông dụng.
- Giới hạn database, HTTP, file descriptor, memory và rate ở resource boundary, không dựa vào số worker thread.
- JDK 21–23 có thể pin virtual thread khi blocking trong synchronized hoặc native/foreign call; JEP 491 trong JDK 24 xử lý pinning do monitor.
- JDK 24 không loại bỏ mọi pinning và cũng không loại bỏ monitor contention.
- ThreadLocal của virtual thread đi theo virtual thread, nhưng value vẫn tiêu thụ heap; native thread-local có thể gắn với carrier.
- Dùng JFR pinning events, thread dump hỗ trợ virtual threads, CPU/heap/GC và downstream metrics để đánh giá.
- Chọn thread model theo workload, resource limits và số liệu; không theo một quy tắc “virtual luôn tốt hơn”.

Khi chọn giữa platform thread và virtual thread, hãy bắt đầu từ câu hỏi task đang tiêu thụ CPU hay phần lớn thời gian chờ. Virtual thread giúp biểu diễn nhiều tác vụ chờ theo mô hình thread-per-task; platform thread pool vẫn là công cụ phù hợp để giới hạn công việc CPU-bound hoặc thư viện native. Kết hợp lựa chọn đó với backpressure và đo lường đúng sẽ giúp dịch vụ mở rộng concurrency mà vẫn giữ latency và tài nguyên trong giới hạn.

