# Xác định thành phần cấp phát, sử dụng và chịu trách nhiệm thu hồi

## Vì sao ownership quyết định độ ổn định của runtime?

Một ứng dụng runtime thường tạo ra và sử dụng nhiều loại tài nguyên: object trên heap, direct buffer, thread, CPU slot, file, socket, kết nối cơ sở dữ liệu và các phần tử trong pool. Mỗi tài nguyên có cách cấp phát và kết thúc vòng đời khác nhau. Object Java có thể được garbage collector (GC) thu hồi khi không còn reachable; file descriptor, socket và kết nối phải được đóng hoặc trả về pool đúng cách; thread pool cần được dừng; CPU permit phải được trả lại khi tác vụ kết thúc.

Khi không xác định rõ **ai sở hữu tài nguyên**, các lỗi thường gặp là:

- Tài nguyên không được giải phóng vì mọi thành phần đều nghĩ thành phần khác sẽ đóng nó.
- Một thành phần đóng tài nguyên trong khi thành phần khác vẫn đang sử dụng.
- Tài nguyên dùng chung bị đóng quá sớm hoặc bị giữ mãi vì không có chủ thể chịu trách nhiệm kết thúc.
- Pool bị cạn vì borrower quên trả lease, hoặc tài nguyên được trả về pool nhiều lần.
- Cleanup không chạy khi có exception, timeout, cancel hoặc shutdown.

Trong quản lý tài nguyên runtime, ownership là hợp đồng xác định thành phần nào chịu trách nhiệm điều phối vòng đời của tài nguyên. Hợp đồng này phải trả lời được: ai tạo hoặc nhận tài nguyên, ai được phép sử dụng, quyền sở hữu có được chuyển giao hay chỉ cho mượn, ai đóng hoặc trả lại, và điều gì xảy ra khi thao tác thất bại.

## 1. Phân biệt cấp phát, sử dụng và sở hữu

Ba vai trò này có liên quan nhưng không nhất thiết thuộc cùng một thành phần.

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| **Allocator / Factory** | Tạo mới hoặc lấy tài nguyên từ hệ điều hành, JVM hay pool | `Files.newInputStream()`, `new Socket()` / `SocketChannel.open()`, `DataSource.getConnection()`, tạo `ExecutorService` |
| **User / Borrower** | Sử dụng tài nguyên trong phạm vi và thời gian được cấp | Đọc stream, chạy query trên connection, ghi dữ liệu vào buffer, thực thi task trên executor |
| **Owner** | Đặt chính sách vòng đời, quyết định chia sẻ/chuyển giao, bảo đảm cleanup và xử lý lỗi | Service quản lý executor, request scope sở hữu response body, connection pool quản lý physical connection |
| **Releaser** | Thực hiện hành động kết thúc hợp đồng sử dụng | Gọi `close()`, trả lease về pool, release semaphore permit, shutdown executor |

Trong trường hợp đơn giản, một thành phần vừa tạo, vừa dùng, vừa đóng tài nguyên. Khi tài nguyên được chia sẻ hoặc được pool quản lý, các vai trò tách nhau. Ví dụ, `DataSource`/connection pool sở hữu physical connection; code xử lý request chỉ mượn một connection lease. Khi borrower gọi `close()` trên lease, pool thường nhận lại connection để tái sử dụng thay vì đóng socket vật lý ngay lập tức.

**Quy tắc thiết kế:** mỗi tài nguyên cần có một owner chịu trách nhiệm cuối cùng. Có thể có nhiều borrower, nhưng quyền sử dụng và thời điểm kết thúc phải được quy định rõ. Nếu quyền sở hữu chuyển từ A sang B, thời điểm chuyển giao và trách nhiệm cleanup sau chuyển giao phải xác định được.

## 2. Mô hình vòng đời tài nguyên

Một vòng đời phổ biến có thể mô tả bằng các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Acquired: allocate / borrow
    Acquired --> InUse: start use
    InUse --> InUse: reuse within scope
    InUse --> Releasing: close / return / cancel
    Acquired --> Releasing: setup failed
    Releasing --> Released: cleanup succeeds
    Releasing --> Failed: cleanup fails
    Failed --> Released: retry / fallback cleanup
    Released --> [*]
```

Đây là mô hình khái niệm. Một pool có thể có thêm trạng thái `IDLE`, `VALIDATING`, `EVICTED`; một socket có thể có trạng thái half-closed; một task có thể có trạng thái queued, running, cancelled hoặc completed. Điều quan trọng là không để tài nguyên rơi vào trạng thái không ai theo dõi.

### 2.1. Acquire: nhận quyền sử dụng

Acquire có thể là cấp phát mới hoặc mượn từ pool. Trước khi acquire, cần biết:

- Thành phần nào tạo tài nguyên và thành phần nào trở thành owner?
- Acquire có giới hạn số lượng không?
- Có timeout khi chờ tài nguyên không?
- Nếu acquire thất bại giữa chừng, phần đã tạo được cleanup thế nào?
- Borrower nhận quyền sở hữu thực sự hay chỉ nhận một lease có thời hạn?

Acquire không giới hạn là nguồn gốc của nhiều dạng cạn tài nguyên. Ví dụ, nếu mỗi request mở một connection mới mà không có max size, số socket có thể tăng theo lưu lượng cho đến khi database hoặc hệ điều hành từ chối thêm kết nối.

### 2.2. Use: sử dụng trong phạm vi hợp đồng

Borrower chỉ nên dùng tài nguyên trong thời hạn và quyền hạn đã được cấp. Nếu API cho phép dùng đồng thời, phải có quy tắc thread-safety. Nếu API chỉ cho một borrower tại một thời điểm, không chia sẻ cùng handle cho nhiều request.

Phạm vi sử dụng nên được biểu diễn rõ bằng lexical scope, request scope, task scope hoặc lease. Scope càng rõ thì càng dễ bảo đảm cleanup khi có exception hoặc timeout.

### 2.3. Release: đóng, trả lại hoặc chuyển giao

Release không có một ý nghĩa duy nhất:

- **Close**: kết thúc tài nguyên sở hữu trực tiếp, ví dụ đóng file stream hoặc socket do component tạo.
- **Return**: trả tài nguyên mượn về pool, ví dụ đóng JDBC connection lease.
- **Shutdown**: ngừng nhận công việc mới và kết thúc một service quản lý tài nguyên, ví dụ executor hoặc server listener.
- **Release permit**: trả lại quyền sử dụng một phần ngân sách, ví dụ semaphore permit sau khi hoàn tất công việc CPU.
- **Transfer**: chuyển quyền sở hữu cho thành phần khác; bên nhận tiếp quản cleanup.

Không được đồng nhất các thao tác này. Đóng một connection lease thường khác với đóng physical connection; hủy một task không đồng nghĩa thread đang chạy đã dừng ngay; bỏ tham chiếu object không đồng nghĩa native memory được trả về hệ điều hành tức thời.

## 3. Nguyên tắc xác định owner

### 3.1. Owner theo phạm vi sống

Owner thường là thành phần có vòng đời bao trùm tài nguyên. Nếu một server sống suốt thời gian ứng dụng chạy, thành phần khởi động ứng dụng có thể sở hữu server socket và executor phục vụ server. Nếu một file chỉ cần trong một lần xử lý, request hoặc method đang xử lý có thể sở hữu stream đó.

| Phạm vi | Ví dụ owner phù hợp | Kết thúc vòng đời |
|---|---|---|
| Application | HTTP client dùng chung, scheduler, connection pool, executor chính | Application shutdown |
| Service | Cache nội bộ, worker pool riêng, client đến một dependency | Service stop/redeploy |
| Request / Job | File stream, DB connection lease, response body, buffer tạm | Request/job complete hoặc fail |
| Task | CPU permit, lock, temporary buffer | Task complete/cancel |
| Pool lease | Connection hoặc buffer được mượn | Trả lease về pool |

Một thành phần cấp ứng dụng có thể sở hữu pool, còn request sở hữu lease mượn từ pool. Khi request kết thúc, lease được trả lại; khi ứng dụng shutdown, pool mới đóng các physical connection còn lại.

### 3.2. Owner phải có quyền kết thúc tài nguyên

Một thành phần chỉ nên được xem là owner nếu nó có thể điều phối cleanup hoặc ủy quyền cleanup một cách rõ ràng. Nếu code tạo socket nhưng handle được chuyển qua nhiều tầng mà không ghi rõ ai đóng, ownership đã bị mất.

Khi chuyển giao, hãy thể hiện bằng API và tên gọi. Ví dụ `openFile()` trả về một stream mà caller phải đóng; `borrowConnection()` trả về lease mà caller phải đóng để trả về pool; `registerSharedClient()` nhận một client do nơi khác sở hữu thì không nên tự đóng client đó khi service dừng.

### 3.3. Không đóng tài nguyên chỉ vì không còn dùng trong một nhánh code

Tài nguyên dùng chung cần owner sống lâu hơn borrower. Một request không được đóng shared HTTP client hoặc shared executor sau khi hoàn tất, vì các request khác còn đang sử dụng. Ngược lại, owner không được shutdown pool khi vẫn còn borrower hợp lệ, trừ khi chính sách shutdown đã ngừng nhận request và chờ hoặc hủy các borrower theo thời hạn.

### 3.4. Ownership đơn nhất, borrowing có giới hạn

Thiết kế an toàn thường có một owner chính và nhiều borrower. Borrower không được tự ý chuyển tiếp quyền sở hữu nếu API không cho phép. Nếu cần chuyển, hãy xác định rõ điểm chuyển giao và bảo đảm owner cũ không còn cleanup lần nữa.

Reference counting có thể dùng cho tài nguyên chia sẻ, nhưng cần xử lý các tình huống tăng/giảm reference đồng thời, release lặp, reference bị quên và chu trình tham chiếu. Với tài nguyên có vòng đời đơn giản, scope rõ ràng và `try-with-resources` thường dễ kiểm soát hơn.

## 4. Ownership theo từng loại tài nguyên runtime

### 4.1. Heap object và cache

Với object Java thông thường, JVM/GC quản lý vùng nhớ vật lý. Tuy nhiên, **quyền sở hữu logic** vẫn nằm ở component giữ tham chiếu và quyết định thời gian object được giữ sống. Ví dụ, cache service là owner logic của các entry cache; request chỉ đọc hoặc sử dụng dữ liệu được trả về.

Rò rỉ heap thường xuất hiện khi owner logic giữ tham chiếu lâu hơn yêu cầu: cache không có eviction, listener không được deregister, map static tăng liên tục, thread-local giữ object theo thread lâu dài hoặc callback giữ closure tham chiếu đến request context.

Trách nhiệm của owner logic gồm:

- Đặt giới hạn kích thước và chính sách eviction/TTL cho cache.
- Xóa listener, callback và tham chiếu khi component hoặc request kết thúc.
- Không giữ request, response hoặc entity graph lớn trong object singleton nếu không cần.
- Làm rõ object mutable có được chia sẻ giữa các thread không và ai được phép sửa.

GC chỉ thu hồi object không còn reachable. Nó không biết dữ liệu nào đã hết giá trị về mặt nghiệp vụ. Việc bỏ tham chiếu và quản lý cache vẫn là trách nhiệm của ứng dụng.

### 4.2. Native memory và direct buffer

Direct buffer hoặc vùng nhớ native nằm ngoài Java heap. Owner cần quản lý dung lượng tối đa, số lượng buffer đồng thời và vòng đời sử dụng. Với direct buffer được quản lý thông qua `ByteBuffer`, không nên dựa vào giả định rằng buffer sẽ được giải phóng ngay khi biến ra khỏi scope. Cơ chế dọn dẹp phụ thuộc JVM; API `ByteBuffer` phổ thông không cung cấp một `close()` chuẩn cho caller.

Một thiết kế dễ kiểm soát là để một buffer pool sở hữu các buffer, borrower mượn buffer trong một lease và trả lại sau khi hoàn tất. Pool phải giới hạn tổng dung lượng, xác thực trạng thái buffer trước khi tái sử dụng và ngừng cấp phát buffer đã hỏng. Khi pool shutdown, pool bỏ các tham chiếu mà nó sở hữu; việc thu hồi native memory của direct buffer vẫn theo cơ chế dọn dẹp của JVM, không nên giả định diễn ra đồng bộ ngay tại thời điểm bỏ tham chiếu. Nếu dùng API native hoặc Foreign Function & Memory API có `Arena`/`MemorySegment` trong JDK hỗ trợ, owner cần đóng arena theo hợp đồng của API.

Không được trả buffer về pool trong khi tác vụ bất đồng bộ vẫn còn đọc/ghi nó. Điều này tạo data race hoặc khiến dữ liệu request này bị request khác ghi đè. Nếu cần chuyển buffer cho task nền, ownership của lease phải được chuyển giao hoặc giữ cho đến khi task hoàn tất.

### 4.3. Platform thread, virtual thread và executor

Thread được tạo bởi JVM/hệ điều hành, nhưng owner thực tế thường là executor hoặc component quản lý concurrency. Code gửi task vào executor không sở hữu thread worker; nó sở hữu vòng đời của task hoặc dữ liệu mà task đang mượn.

Owner của executor cần:

- Cấu hình số worker tối đa và hàng đợi có giới hạn.
- Quy định cách từ chối task khi quá tải.
- Ngừng nhận task mới khi shutdown.
- Chờ task đang chạy trong một khoảng thời gian xác định.
- Hủy task còn lại hoặc phát tín hiệu dừng theo cơ chế hợp tác khi hết thời hạn.
- Giải phóng tài nguyên gắn với worker như `ThreadLocal` khi worker kết thúc hoặc khi task scope yêu cầu.

Không nên để từng request tạo executor mới nếu executor có thể dùng chung ở cấp service. Cũng không nên để request tự shutdown executor dùng chung sau khi gửi task.

Ví dụ quản lý executor theo vòng đời service:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class ReportService implements AutoCloseable {
    private final ExecutorService workers = new ThreadPoolExecutor(
            8, 8, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy());

    void submit(Runnable task) {
        workers.submit(task);
    }

    @Override
    public void close() {
        workers.shutdown(); // Không nhận thêm task mới.
        try {
            if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                workers.shutdownNow(); // Yêu cầu các task hợp tác dừng.
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool chưa dừng hoàn toàn");
                }
            }
        } catch (InterruptedException e) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdownNow()` thường gửi interrupt và trả về các task chưa bắt đầu; nó không cưỡng bức dừng an toàn mọi đoạn code đang chạy. Task cần kiểm tra interruption hoặc dùng API có timeout để có thể kết thúc hợp tác. Đoạn code minh họa một chính sách shutdown; ứng dụng thực tế cần ghi nhận task còn chạy và xử lý lỗi theo yêu cầu dịch vụ.

Virtual thread thay đổi chi phí tạo thread nhưng không làm biến mất ownership của task và tài nguyên task đang giữ. Một triệu virtual thread vẫn có thể giữ quá nhiều socket, connection lease, buffer hoặc request context nếu ứng dụng cho phép tất cả cùng tiến đến dependency mà không có giới hạn tải.

### 4.4. CPU slot, semaphore và tác vụ

CPU không phải object được `close()`. Ứng dụng thường kiểm soát mức song song bằng executor, semaphore hoặc admission control. Thành phần quản lý limiter sở hữu ngân sách permit; task mượn permit khi bắt đầu vùng công việc giới hạn CPU và trả lại khi kết thúc.

```java
import java.util.concurrent.Semaphore;

final class CpuBoundService {
    private final Semaphore permits = new Semaphore(4);

    void process() throws InterruptedException {
        permits.acquire();
        try {
            performCpuWork();
        } finally {
            permits.release();
        }
    }

    private void performCpuWork() {
        // Công việc tính toán cần giới hạn mức song song.
    }
}
```

`finally` bảo đảm permit được trả lại cả khi xử lý ném exception. Nếu permit được chuyển qua callback bất đồng bộ, phải chuyển trách nhiệm release cho callback hoàn tất cuối cùng và không release ở cả hai nơi. Một limiter chỉ có ý nghĩa nếu mọi đường vào vùng công việc đều tuân thủ cùng hợp đồng.

Giới hạn CPU của container do cgroup/runtime triển khai áp dụng. Semaphore hoặc executor ở ứng dụng giúp kiểm soát mức song song nội bộ; chúng không thay thế CPU quota của container. Owner cần phối hợp hai lớp để tránh tạo quá nhiều runnable task khi container đã bị throttling.

### 4.5. File, stream và file descriptor

Thành phần mở file hoặc stream thường là owner trực tiếp và phải đóng khi hoàn thành. Java hỗ trợ `AutoCloseable`, vì vậy `try-with-resources` là lựa chọn mặc định:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

String firstLine(Path path) throws java.io.IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Khi method trả dữ liệu đã đọc, stream có thể được đóng ngay trong method. Nếu method trả stream cho caller, hợp đồng phải nói rõ caller trở thành owner và cần đóng stream. Không nên mở stream rồi trả một object chỉ chứa stream mà không tài liệu hóa ownership.

Với file handle dùng chung hoặc memory-mapped file, owner phải sống đủ lâu cho tất cả borrower. Không đóng channel hoặc unmap vùng nhớ trong khi consumer còn truy cập. Với file descriptor giới hạn, cần theo dõi số handle mở và thời gian sống để phát hiện leak.

### 4.6. Socket và kết nối mạng

Socket thường có nhiều tầng owner:

- Server component sở hữu listening socket và đóng nó khi server dừng.
- Connection handler sở hữu socket của một client trong suốt phiên xử lý.
- Request handler có thể mượn stream hoặc buffer từ connection nhưng không được đóng connection nếu connection còn phục vụ request khác.
- HTTP client dùng chung có thể sở hữu connection manager/pool; request chỉ mượn stream/response body và phải đóng body để trả connection về pool.

Đóng sai tầng có thể làm rớt kết nối đang dùng hoặc gây leak. Với giao thức keep-alive, đóng response body đúng cách thường giúp client tái sử dụng connection. Nếu response body bị bỏ quên, connection có thể không quay lại pool và pool dần cạn.

Timeout cũng thuộc hợp đồng ownership: connect timeout giới hạn thời gian thiết lập kết nối; read/write timeout giới hạn chờ I/O; idle timeout/lifetime giới hạn thời gian connection nằm trong pool. Timeout cần đi kèm cleanup để socket hoặc lease không tiếp tục bị giữ sau khi request đã hết hạn.

### 4.7. Connection pool và lease

Connection pool là owner của tập physical connection. Borrower lấy một connection lease, sử dụng rồi gọi `close()` để trả lease về pool. Không được tự đóng underlying socket hoặc connection vật lý nếu API pool quy định `close()` chỉ là thao tác return.

Ví dụ với JDBC:

```java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select status from jobs where id = ?")) {
    statement.setLong(1, jobId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
    }
}
```

Nếu `dataSource` được cấu hình với connection pool, `connection.close()` thường trả lease về pool. Pool quản lý physical connection, kiểm tra connection hợp lệ, idle eviction và shutdown. Request chỉ chịu trách nhiệm trả lease kể cả khi query thất bại.

Pool owner phải đặt:

- `maxPoolSize` phù hợp với ngân sách ứng dụng và giới hạn connection của dependency.
- Acquisition timeout để request không chờ vô hạn.
- Idle timeout và maximum lifetime để loại connection không còn phù hợp.
- Validation/health check phù hợp để tránh cấp connection đã hỏng.
- Metric số connection active, idle, pending borrower, timeout và leak detection.

Nếu nhiều service cùng dùng một database, giới hạn pool phải tính trên tổng số replica và mức scale tối đa. Một pool size hợp lý ở một instance có thể tạo ra quá nhiều kết nối khi triển khai hàng chục replica.

### 4.8. Buffer, queue và cache có giới hạn

Buffer có thể được owner cấp phát cho từng request, lấy từ pool hoặc chia sẻ trong pipeline. Owner phải xác định thời điểm dữ liệu được tiêu thụ xong và khi nào buffer được tái sử dụng. Không reuse buffer trước khi I/O bất đồng bộ hoàn tất.

Queue là nơi giữ công việc và thường đồng thời giữ object, payload, buffer hoặc tham chiếu đến request. Queue không giới hạn có thể biến một đợt quá tải ngắn thành tăng heap liên tục. Owner của queue cần đặt capacity, chính sách reject/drop, timeout và backpressure.

Cache owner cần giới hạn dung lượng và chính sách eviction. TTL một mình không phải lúc nào cũng đủ nếu việc xóa entry chỉ diễn ra khi có truy cập; cần cân nhắc eviction theo kích thước hoặc cơ chế dọn dẹp định kỳ.

## 5. Cleanup đúng cách khi có lỗi và bất đồng bộ

### 5.1. Cleanup phải nằm trên mọi đường thoát

Một đoạn code có thể thoát qua return, exception, timeout, cancellation hoặc shutdown. Cleanup đặt ở cuối method mà không dùng `finally` hoặc `try-with-resources` có thể bị bỏ qua khi một nhánh ném lỗi.

```java
var permitAcquired = false;
try {
    limiter.acquire();
    permitAcquired = true;
    doWork();
} finally {
    if (permitAcquired) {
        limiter.release();
    }
}
```

Ví dụ trên cho thấy cần theo dõi việc acquire đã thành công trước khi release. Với tài nguyên `AutoCloseable`, `try-with-resources` thường đơn giản và ít lỗi hơn.

### 5.2. Đóng theo thứ tự ngược với thứ tự tạo

Nếu A tạo B và B tạo C, C thường phụ thuộc vào B, B phụ thuộc vào A. Khi kết thúc, hãy đóng C trước B rồi A. `try-with-resources` đóng các resource theo thứ tự ngược với thứ tự khai báo.

Ví dụ: mở connection, tạo statement, mở result set thì đóng result set, statement, rồi trả connection. Với service, có thể dừng nhận request trước, chờ request hoàn tất, đóng các resource request scope, sau đó mới shutdown pool/client mà request phụ thuộc.

### 5.3. Cleanup cần idempotent và an toàn khi gọi lặp

Trong môi trường có retry, cancel và shutdown đồng thời, cùng một cleanup có thể được gọi từ nhiều đường code. API `close()` hoặc release nên có quy tắc rõ cho lần gọi thứ hai: no-op, báo lỗi có kiểm soát hoặc ghi nhận vi phạm. Không để release lặp làm tăng số permit hoặc đưa cùng connection vào pool hai lần.

Nếu cleanup có thể chạy đồng thời, cần đồng bộ trạng thái hoặc dùng abstraction bảo đảm chỉ một bên thực hiện release. Không dùng một boolean không đồng bộ làm cơ chế bảo vệ khi nhiều thread cùng gọi.

### 5.4. Cancellation phải truyền tới chủ thể đang giữ tài nguyên

Hủy future không bảo đảm tác vụ đang chạy dừng ngay. Task cần nhận cancellation signal, kiểm tra interrupt, áp timeout cho I/O và đóng tài nguyên khi kết thúc. Nếu một task nền giữ connection lease, buffer hoặc semaphore permit, owner của task phải bảo đảm cleanup khi task complete hoặc cancel.

Với callback bất đồng bộ, không đóng tài nguyên ngay sau khi đăng ký callback nếu callback vẫn cần nó. Có thể giữ lease cho đến khi stage hoàn tất và dùng một completion handler duy nhất để release cả success lẫn failure.

### 5.5. Không che mất lỗi gốc khi cleanup thất bại

Cleanup có thể ném exception. `try-with-resources` giữ exception trong phần thân làm lỗi chính và ghi nhận lỗi đóng như suppressed exception. Nếu tự viết `finally`, hãy tránh để exception cleanup ghi đè lỗi nghiệp vụ ban đầu; ghi log đầy đủ và áp dụng chính sách retry/fallback phù hợp.

## 6. Thiết kế API thể hiện ownership

API tốt giúp caller biết mình nhận ownership hay chỉ mượn tài nguyên.

| Dạng API | Hợp đồng cần thể hiện |
|---|---|
| `open...()` trả `AutoCloseable` | Caller sở hữu handle và phải đóng |
| `borrow...()` / `acquire...()` trả lease | Caller phải return/close lease trong mọi đường thoát |
| `getShared...()` trả client dùng chung | Caller chỉ sử dụng; không đóng nếu không phải owner |
| `create...()` chuyển tài nguyên cho caller | Ownership được chuyển tại thời điểm trả về |
| `register...()` nhận tài nguyên bên ngoài | Phải nói rõ component nhận quyền sở hữu hay chỉ mượn |
| `submit(task)` vào executor | Executor sở hữu worker; caller/task sở hữu dữ liệu task theo hợp đồng riêng |

Tên method không thay thế tài liệu hợp đồng, nhưng tên như `borrow`, `open`, `create`, `shared`, `close` giúp người dùng API nhận biết ý định. Có thể dùng wrapper/lease type riêng thay vì trả thẳng handle nếu cần phân biệt rõ physical resource và quyền mượn.

Ví dụ một wrapper biểu diễn lease:

```java
interface ConnectionLease extends AutoCloseable {
    java.sql.Connection connection();

    @Override
    void close(); // Trả lease về pool.
}
```

Hợp đồng của `close()` phải nói rõ nó return lease về pool, không đóng pool. Caller không nên giữ `Connection` bên trong lease sau khi lease đã đóng.

## 7. Ownership và shutdown của ứng dụng

Shutdown là thời điểm kiểm tra rõ nhất chất lượng ownership. Một trình tự shutdown thường gồm:

1. Ngừng nhận request hoặc task mới.
2. Đánh dấu service không còn nhận lease mới và ngừng phát sinh công việc phụ.
3. Chờ request/task đang chạy hoàn tất trong thời hạn drain.
4. Hủy hoặc yêu cầu dừng các công việc còn lại khi hết thời hạn.
5. Đóng tài nguyên scope ngắn còn đang được owner quản lý.
6. Shutdown executor, client và connection pool theo thứ tự phụ thuộc.
7. Ghi nhận resource còn mở, task còn chạy hoặc cleanup thất bại trước khi process kết thúc.

Thứ tự thực tế tùy kiến trúc. Ví dụ, nếu executor cần database để hoàn tất task đang chạy, database pool phải còn mở cho đến khi executor drain xong. Nếu đóng database trước, các task có thể lỗi hàng loạt trong giai đoạn shutdown.

Shutdown cần có deadline. Chờ vô hạn khiến rollout hoặc deploy bị treo; dừng ngay lập tức có thể làm mất công việc hoặc để lại giao dịch dở dang. Chính sách cần cân bằng thời gian drain, độ tin cậy và yêu cầu sẵn sàng của dịch vụ.

## 8. Quan sát ownership và phát hiện leak

Một tài nguyên khó quản lý nếu không đo được số lượng và vòng đời của nó. Nên thu thập metric theo owner hoặc pool:

| Loại tài nguyên | Metric hữu ích |
|---|---|
| Heap/cache | Entry count, estimated size, eviction, hit/miss, tuổi entry, heap after GC |
| Direct/off-heap buffer | Tổng capacity/used, số buffer đang mượn, idle, allocation/reuse, thời gian giữ lease |
| Thread/executor | Active worker, queue depth, completed/rejected task, task age, shutdown duration |
| CPU limiter | Permit đang dùng, thời gian chờ permit, reject/timeout, mức song song |
| File/socket | Open FD, socket state, connection age, số lần open/close, lỗi close |
| Connection pool | Active/idle/pending, acquisition latency, timeout, leak detection, connection lifetime |
| Queue | Current depth, capacity, enqueue/dequeue rate, oldest item age, rejected item |

Các log nên gắn resource với owner và scope: request/job id, pool name, service name, thời điểm acquire, thời gian giữ, lý do release và kết quả cleanup. Không ghi thông tin nhạy cảm như credential hoặc payload đầy đủ chỉ để truy vết tài nguyên.

Một số dấu hiệu thường gặp:

- Số connection active tăng nhưng không giảm sau khi request kết thúc: kiểm tra borrower quên close hoặc task bị treo.
- Open file descriptor tăng đều theo thời gian: kiểm tra stream, socket, file watcher và error path.
- Số buffer đang mượn luôn cao hơn số tác vụ I/O đang chạy: kiểm tra lease không được trả hoặc callback chưa hoàn tất.
- Queue depth và tuổi task tăng: kiểm tra backpressure, giới hạn tải và dependency chậm.
- Thread count tăng theo thời gian: kiểm tra tạo executor lặp, thread không kết thúc và task bị block.
- Heap sau GC tăng cùng cache entry count: kiểm tra owner logic có giới hạn dung lượng và eviction không.

Không nên kết luận leak chỉ từ một snapshot. Hãy xem xu hướng theo thời gian, so sánh với throughput và tải, đồng thời đối chiếu số lượng acquire/release. Nếu acquire tăng nhanh hơn release trong thời gian dài sau khi tải đã ổn định, đó là tín hiệu cần điều tra.

## 9. Ví dụ tổng hợp: xử lý một request có nhiều resource

Giả sử một request nhận file, truy vấn database và gửi kết quả qua socket. Một ownership map có thể như sau:

| Tài nguyên | Thành phần cấp phát/owner | Borrower | Hành động kết thúc |
|---|---|---|---|
| Request body stream | HTTP server/request scope | Handler | Đóng khi body đã đọc hoặc request kết thúc |
| DB connection lease | Connection pool | Repository/handler | `close()` để trả lease về pool |
| Prepared statement/result set | Repository | Logic truy vấn | Đóng trước khi trả connection lease |
| Temporary buffer | Request scope hoặc buffer pool | Parser/encoder | Clear và trả pool sau khi consumer cuối cùng hoàn tất |
| Response socket | HTTP server/client connection manager | Response writer | Hoàn tất response; đóng body/connection theo API server |
| CPU permit | Service limiter | Handler/task | Release trong `finally` sau vùng CPU-bound |

Trình tự xử lý nên thể hiện rõ scope:

```java
Response handle(Request request, DataSource dataSource,
                Semaphore cpuPermits) throws Exception {
    Payload payload;
    cpuPermits.acquire();
    try {
        var input = request.body(); // Request scope quản lý vòng đời body stream.
        payload = parse(input);
    } finally {
        cpuPermits.release();
    }

    try (var connection = dataSource.getConnection();
         var statement = connection.prepareStatement(
                 "select result from tasks where id = ?")) {
        statement.setLong(1, payload.taskId());
        try (var result = statement.executeQuery()) {
            if (!result.next()) {
                return Response.notFound();
            }
            String value = result.getString(1);
            cpuPermits.acquire();
            try {
                return Response.ok(encode(payload, value));
            } finally {
                cpuPermits.release();
            }
        }
    }
}
```

Đây là ví dụ minh họa ranh giới ownership, không phải một framework HTTP hoàn chỉnh. Trong hệ thống thực tế, cần xác định request body do framework tự đóng hay handler phải đóng; nếu framework sở hữu body thì handler không được đóng sai hợp đồng. Cũng cần giới hạn thời gian acquire connection và CPU permit, xử lý cancellation, và bảo đảm response không giữ buffer sau khi method kết thúc.

Điểm cần kiểm tra khi review code là: mỗi resource có owner không, mỗi lease có release trên mọi đường thoát không, borrower có dùng sau khi release không, và shutdown có giữ các owner cấp cao sống đủ lâu để borrower hoàn tất không.

## 10. Các lỗi ownership thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mở file/socket nhưng không đóng trong error path | FD tăng, cạn tài nguyên | `try-with-resources`, xác định owner ngay tại nơi mở |
| Hai component cùng nghĩ mình là owner | Double close hoặc race | Chỉ định một owner; component khác chỉ mượn |
| Không component nào nhận ownership | Leak | Chuyển ownership tường minh khi tạo/trả handle |
| Request đóng shared client/executor | Request khác lỗi | Để application/service scope sở hữu tài nguyên dùng chung |
| Borrower quên trả connection/buffer lease | Pool cạn | Scope rõ, auto-close wrapper, leak detection |
| Release permit ở cả callback và caller | Permit vượt mức | Chỉ định một điểm release cuối cùng |
| Trả buffer trước khi async I/O hoàn tất | Data race, dữ liệu hỏng | Giữ lease đến completion cuối cùng |
| Shutdown dependency trước worker | Task lỗi khi drain | Đóng theo thứ tự phụ thuộc và có deadline |
| Queue hoặc pool không giới hạn | Tăng bộ nhớ, độ trễ, số kết nối | Capacity, timeout, reject và backpressure |
| Chỉ dựa vào GC để giải phóng native resource | Thu hồi chậm hoặc không đúng lúc | Dùng API cleanup rõ ràng và owner quản lý vòng đời |

## 11. Checklist xác định ownership khi thiết kế hoặc review

Với mỗi tài nguyên runtime, hãy trả lời các câu hỏi sau:

1. **Resource là gì?** Heap object, native buffer, thread, permit, file, socket, connection, queue hay cache entry?
2. **Ai cấp phát?** Thành phần nào gọi API tạo mới hoặc lấy từ pool?
3. **Ai là owner cuối cùng?** Thành phần nào có trách nhiệm bảo đảm tài nguyên kết thúc đúng lúc?
4. **Ai được sử dụng?** Có một borrower hay nhiều borrower? Dùng đồng thời có an toàn không?
5. **Ownership hay lease?** Handle được chuyển quyền sở hữu hay chỉ được mượn và phải trả?
6. **Release bằng cách nào?** `close`, return, shutdown, release permit hay transfer?
7. **Release ở đâu?** Có nằm trong `try-with-resources`, `finally` hoặc completion handler bao phủ mọi đường thoát không?
8. **Điều gì xảy ra khi lỗi/cancel/timeout?** Tài nguyên có được giải phóng và task có dừng hợp tác không?
9. **Có giới hạn không?** Max size, queue capacity, timeout, TTL, admission control hoặc CPU/memory limit nào áp dụng?
10. **Quan sát bằng gì?** Có metric acquire/release, in-use, idle, age, timeout và leak không?
11. **Shutdown theo thứ tự nào?** Owner có dừng nhận công việc, drain borrower và đóng dependency đúng thứ tự không?

Nếu không trả lời được câu hỏi “ai sẽ đóng hoặc trả lại tài nguyên này khi request thất bại?”, ownership chưa được thiết kế đầy đủ.

## Kết luận

Ownership là hợp đồng vòng đời của tài nguyên runtime. Allocator tạo hoặc cấp tài nguyên; borrower sử dụng trong một scope; owner chịu trách nhiệm cuối cùng về giới hạn, chia sẻ và cleanup; releaser thực hiện close, return, shutdown hoặc release permit theo hợp đồng. Các vai trò có thể nằm trong cùng một component hoặc tách ra khi dùng pool và tài nguyên dùng chung.

Thiết kế tốt bắt đầu bằng một owner rõ ràng, scope sử dụng hữu hạn, quyền mượn/chuyển giao minh bạch và cleanup bao phủ cả success, exception, timeout, cancellation lẫn shutdown. Khi kết hợp với pool/queue có giới hạn và metric theo dõi acquire/release, ứng dụng có thể kiểm soát heap, off-heap, thread, CPU, file, socket, connection và buffer mà không để leak hoặc đóng nhầm tài nguyên đang được sử dụng.
