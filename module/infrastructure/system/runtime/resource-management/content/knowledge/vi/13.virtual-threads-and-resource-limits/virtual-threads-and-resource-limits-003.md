# Lựa chọn tác vụ phù hợp với mô hình nhiều hoạt động chờ I/O

## 1. Virtual thread phù hợp với loại công việc nào?

Virtual thread trong Java được thiết kế để hỗ trợ số lượng lớn tác vụ có thời gian chờ đáng kể, đặc biệt là các tác vụ I/O blocking như gọi HTTP, truy vấn database, đọc file hoặc chờ message. Thay vì giữ một OS thread cho mỗi tác vụ đang chờ, JVM có thể tạm unmount virtual thread khỏi carrier thread trong các thao tác blocking được hỗ trợ, rồi dùng carrier đó cho virtual thread khác.

Mô hình này giúp viết code đồng bộ, tuần tự và dễ đọc mà vẫn xử lý được nhiều hoạt động chờ đồng thời. Nó đặc biệt hữu ích cho service có nhiều request độc lập, mỗi request thực hiện một vài lời gọi I/O và phần lớn thời gian là chờ network hoặc dependency.

Virtual thread không làm một phép tính CPU-bound chạy nhanh hơn. Nó cũng không tăng số connection database, socket, file descriptor, băng thông hoặc CPU quota mà ứng dụng được cấp. Nếu tạo hàng chục nghìn virtual thread cùng lúc để gọi một database chỉ hỗ trợ vài chục connection, nút thắt vẫn nằm ở database và connection pool.

Vì vậy, lựa chọn tác vụ cần dựa trên thời gian CPU thực sự cần, thời gian chờ, số hoạt động đồng thời và giới hạn của tài nguyên bên ngoài. Mục tiêu là dùng virtual thread để biểu diễn concurrency I/O một cách đơn giản, đồng thời giữ admission control và resource budget ở đúng ranh giới.

## 2. Hiểu mô hình virtual thread và carrier thread

Virtual thread là đối tượng `Thread` do JVM quản lý. Khi chạy, nó được mount lên một platform thread, còn gọi là carrier thread. Carrier thread là OS thread thực thi mã Java của virtual thread tại thời điểm đó.

Khi virtual thread đi vào một thao tác blocking mà JVM có thể hỗ trợ unmount, virtual thread được tạm dừng và tách khỏi carrier. Carrier có thể chạy một virtual thread khác. Khi thao tác hoàn tất, virtual thread được scheduler xếp lịch để tiếp tục chạy trên một carrier phù hợp.

```mermaid
flowchart TD
    A[Virtual thread A bắt đầu] --> B[Mount lên carrier C1]
    B --> C[Gọi API I/O blocking]
    C --> D[Unmount và chờ I/O]
    D --> E[Carrier C1 chạy virtual thread B]
    E --> F[I/O của A hoàn tất]
    F --> G[A được scheduler xếp lịch lại]
    G --> H[Mount lên carrier C2 hoặc C1]
    H --> I[Virtual thread A tiếp tục]
```

Điểm quan trọng:

- Một virtual thread không sở hữu riêng một OS thread trong toàn bộ vòng đời.
- Nhiều virtual thread có thể dùng chung một nhóm carrier thread.
- Blocking I/O được hỗ trợ có thể nhường carrier để tác vụ khác chạy.
- Khi virtual thread chạy CPU-bound, nó vẫn cần carrier và CPU như các thread khác.
- Một số tình huống có thể pin virtual thread vào carrier, làm carrier không thể chạy virtual thread khác trong thời gian đó.

Virtual thread được thiết kế theo mô hình thread-per-task: tạo một virtual thread cho mỗi tác vụ thay vì cố gắng tái sử dụng virtual thread trong một pool cố định. Chi phí tạo virtual thread thấp hơn nhiều so với platform thread, nhưng không bằng không; mỗi task vẫn giữ stack state, context, object được capture và tài nguyên nghiệp vụ.

## 3. Nhận diện I/O-bound và CPU-bound

### 3.1. Tác vụ I/O-bound

Một tác vụ thường được xem là I/O-bound khi tổng thời gian hoàn thành chủ yếu nằm ở chờ một tài nguyên bên ngoài, ví dụ:

- Gửi HTTP request và chờ response từ dịch vụ khác.
- Truy vấn database và chờ kết quả qua JDBC.
- Đọc/ghi file hoặc object storage, sau khi xác minh hành vi của API và nền tảng.
- Nhận dữ liệu từ socket hoặc message broker.
- Chờ một API blocking của thư viện được hỗ trợ bởi runtime.

Socket/network I/O qua các API JDK được hỗ trợ là trường hợp điển hình để virtual thread unmount khi chờ. File I/O cần thận trọng hơn: một số thao tác filesystem có thể giữ carrier trong lúc chờ do giới hạn của hệ điều hành hoặc implementation; runtime có thể bù bằng cách tạm mở rộng scheduler parallelism. Vì vậy, không giả định mọi lời gọi file đều nhường carrier giống socket I/O. Hãy benchmark API, filesystem và JDK thực tế, đồng thời giới hạn số thao tác file đồng thời.

Ví dụ, một request cần 5 ms CPU để parse và xử lý kết quả nhưng chờ database 80 ms. Nếu có nhiều request độc lập, virtual thread giúp mỗi request có thể giữ luồng code tuần tự trong lúc chờ mà không cần một platform thread riêng cho từng request.

### 3.2. Tác vụ CPU-bound

Tác vụ CPU-bound dành phần lớn thời gian thực hiện tính toán trên CPU:

- Nén/giải nén dữ liệu trong bộ nhớ.
- Mã hóa, hashing hoặc xử lý ảnh.
- Tính toán số học, mô phỏng hoặc phân tích dữ liệu lớn.
- Parse hoặc transform một payload lớn khi thao tác chủ yếu là tính toán.
- Vòng lặp xử lý collection lớn mà không chờ I/O.

Tạo nhiều virtual thread cho các tác vụ CPU-bound không làm tăng năng lực tính toán. CPU vẫn có số core hữu hạn. Nếu số tác vụ runnable vượt xa số core, chúng cạnh tranh CPU, tăng context switching và có thể làm latency xấu đi.

Với CPU-bound work, dùng một executor có số worker hữu hạn, thường bắt đầu quanh số CPU khả dụng rồi benchmark để điều chỉnh theo workload và CPU quota. Queue cũng cần hữu hạn để giới hạn backlog.

### 3.3. Tác vụ hỗn hợp

Nhiều request vừa gọi I/O vừa xử lý CPU. Có thể dùng virtual thread cho luồng điều phối blocking I/O, sau đó chuyển đoạn tính toán nặng sang một CPU executor có giới hạn.

Không nên chuyển mọi method sang executor khác một cách máy móc. Mỗi lần handoff thêm queue, context propagation, cancellation và xử lý lỗi. Chỉ tách khi phần CPU có thể chiếm carrier quá lâu hoặc cần giới hạn riêng để bảo vệ CPU.

## 4. Bảng lựa chọn tác vụ

| Loại tác vụ | Virtual thread | Cách tổ chức nên cân nhắc | Lưu ý |
|---|---|---|---|
| HTTP/JDBC blocking với nhiều request độc lập | Phù hợp | Một virtual thread cho mỗi request/tác vụ | Giới hạn concurrency và connection ở downstream |
| Socket/network blocking I/O | Phù hợp với API JDK được hỗ trợ | Virtual thread theo request/operation | Đóng socket; giới hạn connection và file descriptor |
| File blocking I/O | Phụ thuộc API, OS và filesystem | Thử nghiệm virtual thread hoặc cô lập file I/O bằng pool hữu hạn | Một số thao tác có thể giữ carrier; đo scheduler compensation và throughput |
| Fan-out gọi nhiều dịch vụ I/O | Phù hợp nếu có budget | Virtual thread cho từng nhánh, có deadline | Giới hạn số lời gọi đồng thời theo dependency |
| Tính toán CPU-bound dài | Không tạo lợi ích về CPU | Platform-thread executor có giới hạn | Tách CPU budget và queue hữu hạn |
| Công việc hỗn hợp I/O + CPU ngắn | Có thể phù hợp | Virtual thread điều phối, xử lý CPU trong cùng luồng nếu ngắn | Đo thời gian CPU và độ dài đoạn chạy liên tục |
| Công việc hỗn hợp có CPU nặng | Phù hợp cho phần I/O | Chuyển đoạn CPU nặng sang executor riêng | Tránh làm carrier bận quá lâu |
| Event loop hoặc callback yêu cầu thread affinity | Cần xem xét | Giữ mô hình event loop nếu API phụ thuộc affinity | Không chạy blocking tùy tiện trên event loop |
| Native call hoặc thư viện có blocking không tương thích | Cần thử nghiệm | Cô lập bằng pool platform thread nếu cần | Có thể pin carrier hoặc không hỗ trợ interrupt |
| Tác vụ best-effort có thể mất | Có thể phù hợp | Virtual thread cùng admission control | Xác định rõ drop/retry semantics |

Không chọn virtual thread chỉ dựa vào số lượng thread hiện tại. Hãy đo tỷ lệ thời gian chờ, CPU time, concurrency, resource wait và đặc tính thư viện thực tế.

## 5. Mô hình thread-per-task

### 5.1. Tạo virtual thread trực tiếp

Với một tác vụ độc lập, có thể dùng `Thread.startVirtualThread()`:

```java
Thread.startVirtualThread(() -> {
    try {
        String response = httpClient.send(request, bodyHandler).body();
        process(response);
    } catch (IOException failure) {
        recordFailure(failure);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        recordCancellation();
    }
});
```

Đây là cách đơn giản để minh họa một virtual thread cho một tác vụ. Trong service thực tế, cần quản lý kết quả, lỗi, deadline, cancellation và số tác vụ được nhận; không nên tạo task vô hạn chỉ vì việc tạo virtual thread rẻ.

### 5.2. Dùng ExecutorService cho vòng đời tác vụ

Java 21 cung cấp `Executors.newVirtualThreadPerTaskExecutor()` để tạo một executor khởi chạy virtual thread mới cho mỗi task:

```java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> first = executor.submit(() -> fetchProfile(userId));
    Future<List<Order>> second = executor.submit(() -> fetchOrders(userId));

    String profile = first.get(500, TimeUnit.MILLISECONDS);
    List<Order> orders = second.get(500, TimeUnit.MILLISECONDS);
    render(profile, orders);
}
```

Ví dụ dùng hai tác vụ I/O độc lập. Khi một virtual thread chờ network, carrier có thể chạy tác vụ khác. `ExecutorService` trong ví dụ được đóng bằng try-with-resources; `close()` thực hiện shutdown và chờ các task đã được nhận hoàn tất theo hợp đồng của ExecutorService.

Trong ứng dụng server sống lâu, executor thường thuộc lifecycle của service và được đóng trong shutdown hook/lifecycle callback. Không tạo rồi đóng một executor mới cho mỗi request nếu không có lý do rõ ràng.

### 5.3. Không tạo pool cố định cho virtual thread

Không nên dùng một fixed thread pool chỉ để giữ một số lượng virtual thread cố định. Điều đó đưa mô hình trở lại kiểu pool thread-per-worker và làm mất lợi ích thread-per-task.

Nếu cần giới hạn số tác vụ được nhận, hãy giới hạn admission hoặc tài nguyên mà task sử dụng, thay vì pool virtual thread. Ví dụ, một semaphore có thể giới hạn số truy vấn database đang chạy đồng thời; một rate limiter có thể giới hạn tốc độ gọi dịch vụ ngoài.

## 6. Giới hạn concurrency dù virtual thread rẻ

`newVirtualThreadPerTaskExecutor()` không đặt một giới hạn hữu hạn cho số task được submit. Nếu producer gửi nhanh hơn tốc độ hoàn thành, ứng dụng vẫn có thể tạo lượng lớn virtual thread đang chờ, mỗi thread giữ dữ liệu và context của task.

Giới hạn concurrency cần được đặt ở ranh giới tiếp nhận request hoặc dependency. Ví dụ sau dùng semaphore để giới hạn số tác vụ được nhận vào một service:

```java
final class RequestService implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(500);

    boolean submit(RequestData data) {
        if (!inFlight.tryAcquire()) {
            return false; // Caller có thể trả 429/503 hoặc backpressure.
        }

        try {
            executor.execute(() -> {
                try {
                    process(data);
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RejectedExecutionException shuttingDown) {
            inFlight.release();
            throw shuttingDown;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
```

`RequestData` nên là dữ liệu bất biến, độc lập với request object có vòng đời ngắn của web framework. Ví dụ dùng một semaphore để giới hạn tổng số task đã nhận nhưng chưa hoàn tất. Khi không lấy được permit, caller phải phản hồi hoặc điều tiết upstream thay vì giữ request vô hạn.

Trong code production, cần xử lý ngoại lệ khi tạo task, shutdown và các đường hủy trước khi task bắt đầu sao cho permit luôn được trả đúng một lần. Không release permit cả ở callback hủy lẫn `finally` nếu không có state bảo vệ, vì có thể làm số permit vượt giới hạn.

## 7. Giới hạn theo từng tài nguyên bên ngoài

### 7.1. Database và connection pool

Virtual thread giúp nhiều request chờ connection mà không cần giữ một platform thread riêng cho mỗi request. Nhưng connection pool vẫn có số connection hữu hạn. Nếu database chỉ chịu được 30 truy vấn đồng thời, tạo 5.000 virtual thread không biến database thành hệ thống xử lý được 5.000 truy vấn cùng lúc.

Hãy cấu hình:

- Maximum connection theo năng lực database và tổng số instance ứng dụng.
- Connection acquisition timeout.
- Query timeout và request deadline.
- Giới hạn số truy vấn đang hoạt động theo service hoặc tenant nếu cần.
- Backpressure khi pending borrower tăng.

Ví dụ dùng semaphore để giới hạn số thao tác database đồng thời:

```java
private final Semaphore databaseSlots = new Semaphore(30);

Order loadOrder(long orderId) throws InterruptedException, SQLException {
    if (!databaseSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException("Database capacity is busy");
    }

    try (Connection connection = dataSource.getConnection()) {
        return queryOrder(connection, orderId);
    } finally {
        databaseSlots.release();
    }
}
```

Giới hạn 30 chỉ là ví dụ. Nếu cùng connection pool được dùng bởi nhiều service path, semaphore riêng phải tính tới tổng nhu cầu và không được tạo ra deadlock giữa các permit. Connection vẫn phải được đóng bằng try-with-resources để trả về pool.

### 7.2. HTTP client và dịch vụ downstream

Virtual thread phù hợp với blocking HTTP call khi client/JDK hỗ trợ mô hình blocking đó. Tuy nhiên, mỗi request downstream vẫn dùng socket, file descriptor, connection pool entry, buffer và quota của dịch vụ đích.

Hãy giới hạn số lời gọi đồng thời theo dependency, đặt connect/read/request timeout, dùng deadline xuyên suốt request và áp dụng circuit breaker hoặc load shedding khi dependency suy giảm. Retry cần backoff, jitter, giới hạn lần thử và idempotency; retry ngay trong hàng nghìn virtual thread có thể khuếch đại sự cố.

### 7.3. File, socket và descriptor của hệ điều hành

Virtual thread không làm tăng giới hạn file descriptor hoặc socket của process. Một virtual thread có thể chờ I/O mà không chiếm carrier trong thời gian chờ được hỗ trợ, nhưng socket/file đang mở vẫn tiêu thụ tài nguyên hệ điều hành.

Đóng stream, channel và socket đúng lifecycle; đặt timeout; theo dõi số descriptor, socket đang mở, connection pending và lỗi `Too many open files`. Không mở một socket cho mỗi tác vụ rồi giữ nó vô thời hạn chỉ vì virtual thread có chi phí thấp.

### 7.4. CPU và native resources

Các đoạn xử lý CPU dài vẫn cạnh tranh cùng CPU quota. Thư viện native có thể dùng native thread riêng, cấp phát native memory hoặc giữ lock. Cần lập ngân sách cho CPU, direct memory, thread stack và native resource như khi dùng platform thread.

## 8. Backpressure và admission control

Virtual thread làm giảm chi phí biểu diễn tác vụ đang chờ; nó không thay thế kiểm soát tải. Nếu mọi request đều được nhận, hệ thống có thể chuyển backlog từ queue của executor sang hàng nghìn virtual thread đang chờ semaphore, connection hoặc socket.

Các cách kiểm soát tải:

- **Semaphore/bulkhead:** giới hạn số operation đồng thời trên một dependency hoặc vùng tài nguyên.
- **Rate limiter:** giới hạn tốc độ nhận request hoặc gọi downstream.
- **Deadline và timeout:** dừng chờ khi kết quả không còn hữu ích.
- **Bounded queue ở biên tiếp nhận:** chỉ dùng khi có lý do cần buffer; giới hạn cả số task và dung lượng payload.
- **Load shedding:** từ chối sớm request ít ưu tiên khi hệ thống quá tải.
- **Backpressure upstream:** giảm fetch/poll, pause consumer hoặc báo producer giảm tốc.
- **Circuit breaker:** ngăn tiếp tục gửi tải vào dependency đang lỗi.

Một nguyên tắc hữu ích là giới hạn theo tài nguyên thực sự bị tranh chấp. Nếu database là nút thắt, giới hạn database operation; nếu dịch vụ ngoài có quota 100 request/giây, dùng rate limiter; nếu toàn bộ request giữ nhiều memory, giới hạn tổng in-flight request.

Không nên tạo một semaphore duy nhất cho mọi loại công việc nếu các dependency có năng lực khác nhau. Tách budget theo dependency để một dịch vụ chậm không chiếm hết khả năng xử lý của các đường độc lập.

## 9. Pinning: khi virtual thread giữ carrier

Virtual thread có thể bị pin vào carrier trong một số trường hợp. Khi bị pin, thao tác blocking không thể unmount virtual thread theo cách thông thường, nên carrier bị giữ trong suốt thời gian đó. Nếu nhiều virtual thread bị pin cùng lúc, số carrier khả dụng cho công việc khác có thể giảm.

### 9.1. Synchronized và khác biệt theo phiên bản JDK

Trong JDK 21 đến JDK 23, virtual thread có thể bị pin khi blocking trong một `synchronized` method hoặc block. JEP 491 được đưa vào JDK 24 để loại bỏ việc pin virtual thread chỉ vì đang giữ monitor Java trong synchronized method/block.

Vì vậy, khi chạy JDK 21–23, hãy kiểm tra các vùng synchronized có thể thực hiện blocking I/O hoặc chờ lâu. Trên JDK 24 trở lên, monitor synchronization không còn tự nó gây kiểu pinning này, nhưng lock contention vẫn có thể làm thread chờ và vẫn ảnh hưởng latency.

### 9.2. Native và foreign function

Khi virtual thread gọi native method hoặc foreign function mà runtime không thể unmount, nó có thể tiếp tục giữ carrier trong lúc native call chạy/block. Thư viện native, JNI hoặc driver cần được kiểm thử với JDK và workload thực tế.

Nếu native call có thể block lâu, cân nhắc cô lập nó trong một pool platform thread có giới hạn để tránh chiếm carrier của scheduler virtual thread. Việc cô lập cũng cần giới hạn số thread và timeout; không tạo native thread không giới hạn.

### 9.3. Phát hiện pinning

Java Flight Recorder có event `jdk.VirtualThreadPinned` để quan sát các khoảng virtual thread bị pin. Có thể dùng JFR/JDK Mission Control để xem stack trace và thời lượng sự kiện. Tên event, cấu hình mặc định và cách ghi nhận có thể khác theo JDK; kiểm tra recording profile của runtime đang chạy.

Không tăng scheduler parallelism ngay khi thấy pinning. Trước hết xác định stack nào gây pin, thời gian giữ carrier và số carrier bị ảnh hưởng. Sửa vùng blocking, nâng JDK phù hợp hoặc cô lập native call nếu cần.

## 10. ThreadLocal và dữ liệu gắn với thread

Virtual thread hỗ trợ `ThreadLocal`, nhưng mô hình thread-per-task thay đổi cách dùng nó. Nếu tạo một virtual thread cho mỗi request, giá trị ThreadLocal thường sống theo vòng đời của task thay vì được tái sử dụng giữa nhiều request như worker thread trong pool. Dù vậy, hàng chục nghìn virtual thread cùng giữ object lớn vẫn có thể làm heap tăng đáng kể.

Các lưu ý:

- Không lưu object graph lớn trong ThreadLocal nếu chỉ cần truyền một vài giá trị context.
- Cẩn trọng với `InheritableThreadLocal`: giá trị có thể được sao chép sang virtual thread con, làm tăng retention và có thể vô tình truyền dữ liệu nhạy cảm.
- Dọn ThreadLocal trong `finally` nếu task hoặc thread có thể sống lâu hơn request.
- Không dùng ThreadLocal để quản lý connection hoặc resource cần pool toàn ứng dụng; ownership nên nằm ở abstraction có lifecycle rõ ràng.
- Truyền context tường minh qua tham số hoặc cơ chế context phù hợp với framework khi có thể.

Virtual thread không nên được pool để tái sử dụng giữa nhiều task. Nếu một task cần dữ liệu theo request, gắn dữ liệu vào lifecycle của task giúp tránh việc rò rỉ context từ request trước sang request sau.

## 11. Cancellation, interrupt và deadline

Trong mô hình nhiều I/O, timeout và cancellation là phần quan trọng của quản lý tài nguyên. Một virtual thread có thể bị interrupt, nhưng không phải mọi thư viện hoặc native call đều phản ứng đúng với interrupt.

Thiết kế nên có:

- Deadline tổng cho request.
- Connect timeout, read timeout và timeout lấy connection riêng.
- Timeout khi chờ semaphore hoặc quota.
- Cancellation khi caller disconnect hoặc request hết deadline.
- `finally`/try-with-resources để đóng socket, connection, stream và trả permit.
- Idempotency nếu task có thể được retry sau timeout.

Ví dụ, `Future.cancel(true)` yêu cầu interrupt thread đang chạy. Task phải kiểm tra interruption hoặc dùng API blocking có semantics interruptible. Nếu task đang trong native call không phản hồi interrupt, caller hết thời gian chờ không có nghĩa tài nguyên đã được giải phóng.

Không giữ connection trong lúc thực hiện xử lý CPU lâu hoặc gọi dependency khác nếu không cần. Mượn resource sát thời điểm dùng và trả ngay sau operation để giảm thời gian chiếm giữ.

## 12. Quan sát và vận hành hệ thống dùng virtual thread

Không chỉ theo dõi số platform thread. Với workload virtual thread, cần theo dõi cả số tác vụ logic và các tài nguyên bị giới hạn.

| Nhóm | Metrics nên theo dõi | Câu hỏi vận hành |
|---|---|---|
| Request/task | In-flight request, số task đang chạy/chờ, task duration | Có bao nhiêu công việc đang giữ context? |
| Virtual thread | Số virtual thread, start/end rate, trạng thái và pinning event | Có task bị treo hoặc pin carrier không? |
| Carrier/platform thread | Carrier count, CPU usage, runnable/blocked, scheduler activity | Carrier có bị chiếm lâu hoặc CPU bão hòa không? |
| Database | Active/idle connection, pending borrower, acquire latency | Virtual thread có đang chờ pool quá lâu không? |
| HTTP/downstream | Active connection, request rate, latency, timeout, retry | Dependency có bị quá tải không? |
| OS resources | File descriptor, socket, native memory, RSS | Có cạn tài nguyên ngoài heap không? |
| Admission control | Semaphore permits, rejection, wait duration | Hệ thống đang giới hạn tải ở đâu? |
| Runtime | Heap, allocation, GC pause, CPU throttling | Nhiều tác vụ đồng thời có làm tăng memory/CPU pressure không? |

JFR hữu ích để phân tích virtual thread start/end, pinning và thời gian thực thi. Thread dump có thể chứa rất nhiều virtual thread nên cần chọn định dạng/công cụ và cách lấy dump phù hợp phiên bản JDK. Tránh lấy snapshot quá thường xuyên trên production nếu số lượng task rất lớn.

Metrics nên có cardinality hữu hạn. Không dùng request ID, user ID hoặc tên task động làm label. Có thể phân nhóm theo endpoint, loại dependency hoặc loại operation.

## 13. Ví dụ tách I/O và CPU workload

Một service cần tải hồ sơ từ hai dịch vụ ngoài rồi tính điểm tổng hợp. Hai lời gọi I/O độc lập có thể chạy trên virtual thread; phép tính CPU nặng được đưa vào executor hữu hạn:

```java
final class AggregationService implements AutoCloseable {
    private final ExecutorService ioExecutor =
            Executors.newVirtualThreadPerTaskExecutor();

    private final ThreadPoolExecutor cpuExecutor =
            new ThreadPoolExecutor(
                    Runtime.getRuntime().availableProcessors(),
                    Runtime.getRuntime().availableProcessors(),
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(200),
                    new ThreadPoolExecutor.AbortPolicy());

    Result aggregate(long userId) throws Exception {
        Future<Profile> profile = ioExecutor.submit(
                () -> profileClient.fetch(userId));
        Future<List<Event>> events = ioExecutor.submit(
                () -> eventClient.fetch(userId));

        Profile p = profile.get(800, TimeUnit.MILLISECONDS);
        List<Event> e = events.get(800, TimeUnit.MILLISECONDS);

        Future<Result> calculation = cpuExecutor.submit(
                () -> calculateScore(p, e));
        return calculation.get(200, TimeUnit.MILLISECONDS);
    }

    @Override
    public void close() {
        ioExecutor.shutdown();
        cpuExecutor.shutdown();
        try {
            if (!ioExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                ioExecutor.shutdownNow();
            }
            if (!cpuExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                cpuExecutor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            ioExecutor.shutdownNow();
            cpuExecutor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ minh họa ranh giới workload; triển khai production cần thêm xử lý timeout, cancel sibling task khi một nhánh thất bại, shutdown có thời hạn và đóng dependency theo lifecycle. Hai lần `Future.get(800 ms)` trong ví dụ có thể tiêu tốn tổng cộng lâu hơn 800 ms; hệ thống thực tế nên truyền một deadline tổng và tính thời gian còn lại cho từng lần chờ. `availableProcessors()` là điểm bắt đầu cho CPU pool, nhưng cần kiểm tra CPU quota và benchmark thực tế. Queue CPU có giới hạn để không tích lũy phép tính không thể chạy kịp.

`shutdownNow()` chỉ yêu cầu interrupt task đang chạy và trả về task chưa bắt đầu; nó không cưỡng bức dừng được code không hợp tác. Task phải phản ứng với interruption, đóng resource trong `finally` và có timeout cho native/I/O operation. Sau grace period, lifecycle nên ghi nhận executor chưa kết thúc thay vì giả định mọi task đã dừng.

Không nhất thiết phải tách CPU executor nếu phần tính toán rất ngắn và không làm carrier bị chiếm lâu. Đo CPU time, throughput và tail latency trước khi thêm một tầng scheduling.

## 14. Những sai lầm thường gặp

- **Cho rằng virtual thread làm CPU nhanh hơn:** nó chủ yếu giảm chi phí giữ platform thread trong lúc chờ. CPU-bound work vẫn bị giới hạn bởi số core.
- **Tạo virtual thread vô hạn mà không admission control:** thread rẻ nhưng payload, context và tài nguyên downstream vẫn có giới hạn.
- **Dùng virtual thread như fixed pool:** làm mất mô hình thread-per-task. Giới hạn tài nguyên bằng semaphore, quota hoặc rate limiter.
- **Bỏ qua connection pool:** hàng nghìn virtual thread có thể cùng chờ vài chục connection và giữ request context.
- **Chạy CPU loop dài trên virtual thread:** carrier bị chiếm bởi công việc không nhường CPU. Dùng CPU executor có giới hạn khi cần.
- **Block trong vùng có thể pin:** kiểm tra JDK version, synchronized blocking trên JDK 21–23 và native/foreign calls.
- **Cho rằng mọi thư viện blocking đều unmount:** driver hoặc native library có thể pin hoặc không hỗ trợ cancellation. Kiểm thử đúng phiên bản.
- **Không đặt timeout:** virtual thread có thể chờ rất lâu và tiếp tục giữ object/resource khác.
- **Giữ connection trong khi làm việc khác:** làm pool cạn dù database query đã xong. Trả resource ngay sau khi dùng.
- **Theo dõi mỗi platform thread:** bỏ qua số task logic, virtual thread, pending borrower và resource wait.

## 15. Checklist lựa chọn và triển khai

- Tác vụ dành phần lớn thời gian cho I/O blocking hay CPU computation?
- API blocking và thư viện đang dùng có tương thích với virtual thread trên JDK mục tiêu không?
- Có thao tác native/foreign hoặc vùng blocking có nguy cơ pin carrier không?
- Đã xác định JDK version và hành vi synchronized/pinning tương ứng chưa?
- Số request/task in-flight có được giới hạn không?
- Database connection, HTTP connection, socket và file descriptor có budget riêng không?
- Có timeout, deadline, cancellation và retry policy không?
- CPU-bound work có executor và queue hữu hạn riêng khi cần không?
- ThreadLocal/InheritableThreadLocal có giữ dữ liệu lớn hoặc context không cần thiết không?
- Tài nguyên được đóng/trả trong mọi đường kết thúc, kể cả exception và cancellation không?
- Có metrics cho virtual thread, carrier, pinning, pending connection và admission wait không?
- Đã thử tải đỉnh, dependency chậm, timeout và shutdown dưới workload đại diện chưa?

## 16. Kết luận

Virtual thread phù hợp với mô hình nhiều tác vụ độc lập chủ yếu chờ I/O blocking, vì JVM có thể tạm unmount tác vụ đang chờ khỏi carrier và dùng carrier cho công việc khác. Nó giúp giữ phong cách code đồng bộ dễ đọc mà hỗ trợ concurrency cao. Với CPU-bound work, virtual thread không tạo thêm năng lực CPU; dùng executor platform thread có giới hạn khi cần kiểm soát phép tính.

Chi phí thread thấp không làm tài nguyên bên ngoài trở nên vô hạn. Connection pool, database, socket, file descriptor, CPU, heap và native memory vẫn cần budget, timeout và backpressure. Hãy dùng thread-per-task cho I/O, admission control ở biên nhận tải, giới hạn riêng theo dependency, theo dõi pinning theo JDK và kiểm thử cancellation. Cách lựa chọn này giúp tận dụng virtual thread mà vẫn giữ runtime ổn định khi số hoạt động chờ tăng cao.
