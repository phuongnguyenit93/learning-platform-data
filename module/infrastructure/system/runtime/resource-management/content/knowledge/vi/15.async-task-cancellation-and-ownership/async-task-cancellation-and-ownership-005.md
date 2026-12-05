# Đóng I/O để hỗ trợ dừng tác vụ đang chờ khi API cho phép

## Vì sao chỉ interrupt đôi khi chưa đủ?

Một tác vụ bất đồng bộ có thể đang chờ đọc socket, chờ file I/O, đợi database hoặc chờ response từ HTTP service. Khi caller hủy task, `Future.cancel(true)` thường gửi tín hiệu interrupt tới thread đang chạy. Nhưng interrupt là một yêu cầu hợp tác; nó không cưỡng bức dừng mọi loại I/O hoặc native call.

Một số API phản hồi interrupt bằng cách ném `InterruptedException` hoặc đóng channel. Một số API cho phép thread khác đóng resource để đánh thức thao tác đang block. Một số thư viện chỉ hỗ trợ timeout hoặc lệnh cancel riêng; một số native call không thể bị dừng an toàn ngay lập tức.

Vì vậy, khi API cho phép, cách dừng task đang chờ hiệu quả hơn là kết hợp **cancellation signal, interrupt và đóng đúng I/O resource mà task sở hữu**. Việc đóng resource có thể làm thao tác đang chờ thất bại và đưa task về đường cleanup. Cách này chỉ an toàn khi ownership rõ ràng: không đóng nhầm socket, channel hoặc connection đang được task khác dùng chung.

## 1. Cancellation là yêu cầu dừng, không phải cưỡng bức kết thúc

Trong Java, cancellation thường gồm nhiều bước:

1. Caller hoặc coordinator đánh dấu task đã bị hủy.
2. Gửi interrupt nếu task đang chạy trên thread có thể interrupt.
3. Đóng resource I/O riêng của task nếu API hỗ trợ đóng từ thread khác để unblock.
4. Task nhận tín hiệu qua exception, interrupt flag hoặc callback.
5. Task dừng công việc mới, cleanup tài nguyên trong `finally`/`try-with-resources`.
6. Owner xác nhận task đã thực sự kết thúc và tài nguyên đã được trả.

`Future.cancel(true)` không có nghĩa mọi code trong task đã dừng ngay. Nó yêu cầu interrupt thread thực thi nếu task đã bắt đầu; task có thể bỏ qua interrupt, bị kẹt trong native call hoặc cần thời gian cleanup. Trạng thái Future có thể chuyển sang cancelled trước khi code trong task hoàn tất việc thoát và cleanup.

Không release memory lease, connection permit hoặc resource ownership chỉ vì `cancel()` trả về `true`. Chỉ release khi task không còn sử dụng resource, hoặc khi API đã xác nhận thao tác được hủy và resource đã được đóng/thu hồi an toàn.

## 2. Phân biệt interrupt, timeout và close

| Cơ chế | Ý nghĩa | Giới hạn |
|---|---|---|
| Interrupt | Đặt interrupt status và yêu cầu thread hợp tác dừng | Không tự dừng mọi blocking I/O hoặc native call |
| Timeout | Giới hạn thời gian một thao tác chờ | Khi timeout, API có thể ném exception; cần cleanup và dừng bước tiếp theo |
| Close resource | Kết thúc resource đang được dùng; một số API sẽ đánh thức thread đang block | Chỉ đóng resource đúng ownership; hành vi phụ thuộc API |
| API-specific cancel | Yêu cầu driver/client/hệ thống hủy thao tác cụ thể | Có thể best-effort hoặc phụ thuộc server/driver |
| Deadline tổng | Giới hạn toàn bộ vòng đời request/task | Phải truyền thời gian còn lại cho từng dependency |

Các cơ chế này bổ trợ nhau. Timeout bảo vệ task khỏi chờ vô hạn; interrupt truyền tín hiệu dừng; close giúp unblock một số thao tác; API-specific cancel yêu cầu dependency dừng xử lý nếu hỗ trợ.

### 2.1. Không phải mọi InputStream đều được đảm bảo unblock khi close

Không có một quy tắc chung rằng gọi `close()` trên bất kỳ `InputStream` nào từ thread khác sẽ luôn đánh thức một thread đang block trong `read()`. Hành vi phụ thuộc implementation và loại I/O.

Với `Socket` của Java, `Socket.close()` làm socket đóng; thread đang block trong thao tác đọc trên socket sẽ nhận `SocketException` khi thao tác được đánh thức. Với channel triển khai `InterruptibleChannel`, JDK định nghĩa rõ hành vi khi interrupt hoặc khi channel bị đóng từ thread khác. Với thư viện file/network/native khác, phải đọc contract và kiểm thử trên đúng phiên bản.

Không gọi `close()` bừa bãi trên resource dùng chung với mục tiêu đánh thức một task. Nếu một connection hoặc channel được nhiều task cùng sử dụng, đóng nó có thể làm hỏng thao tác của tất cả borrower.

## 3. Ownership: ai được quyền đóng resource?

Ownership xác định component nào chịu trách nhiệm về vòng đời của resource. Trong task bất đồng bộ, nên phân biệt:

- **Owner**: tạo/mở resource hoặc nhận ownership từ pool; chịu trách nhiệm đóng/trả resource đúng lúc.
- **Borrower**: sử dụng resource trong một scope được cấp; phải tuân thủ hợp đồng lease.
- **Cancellation coordinator**: yêu cầu task dừng và có thể gọi cancellation hook để đóng resource task-owned.
- **Task**: dừng sử dụng resource, xử lý exception và chạy cleanup.

Một số quy tắc quan trọng:

1. Mỗi resource có một owner chịu trách nhiệm cleanup cuối cùng.
2. Cancellation coordinator chỉ đóng resource được đăng ký rõ là thuộc task đó.
3. Không đóng shared `HttpClient`, connection pool, datasource hoặc socket dùng chung để hủy một request riêng lẻ.
4. Với resource mượn từ pool, trả lease theo API của pool; không tự đóng physical resource nếu contract chỉ yêu cầu trả lease.
5. `close()` nên idempotent nếu API cho phép; nếu không, dùng ownership token/atomic state để bảo đảm chỉ cleanup một lần.
6. Task không được tiếp tục truy cập resource sau khi đã chuyển ownership hoặc resource đã bị đóng.

### 3.1. Resource riêng và resource dùng chung

| Resource | Cancellation thường nên tác động vào | Tránh làm |
|---|---|---|
| Socket riêng của một task | Đóng socket đó để unblock read/write | Đóng socket của task khác |
| `SocketChannel` riêng | Đóng channel hoặc interrupt thread đang block theo contract | Đóng shared channel khi nhiều task multiplex |
| FileChannel riêng | Đóng channel task-owned | Đóng channel dùng chung bởi các worker |
| JDBC statement riêng | `Statement.cancel()` nếu driver hỗ trợ; đóng statement/result set theo lifecycle | Đóng cả `DataSource` hoặc pool để hủy một query |
| JDBC connection mượn từ pool | Hủy statement; sau đó đóng logical connection để trả về pool khi an toàn | Giả định `Connection.close()` luôn đóng physical socket |
| HTTP request | Hủy request/future theo API client; đóng response body stream nếu đang sở hữu | Đóng shared `HttpClient` cho một request |
| Direct buffer riêng | Ngừng truy cập và trả lease về buffer pool | Reuse buffer khi I/O vẫn còn đọc/ghi |
| Shared executor | Cancel task cụ thể và dừng admission theo owner | Shutdown executor dùng chung từ một request bất kỳ |

## 4. Đóng Socket để đánh thức read đang block

`Socket.close()` là ví dụ dễ hiểu về việc đóng resource để unblock I/O. Khi một thread đang đọc từ socket và thread khác đóng socket, thao tác đọc đang chờ sẽ thất bại bằng `SocketException` khi được đánh thức. Với `ServerSocket.close()`, thread đang block trong `accept()` cũng được đánh thức bằng lỗi socket đóng.

Ví dụ task sở hữu một socket riêng:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

final class SocketReadTask implements Callable<String> {
    private final InetSocketAddress address;
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final AtomicReference<Socket> activeSocket = new AtomicReference<>();
    private final int connectTimeoutMillis;
    private final int readTimeoutMillis;
    private final int maxBytes;

    SocketReadTask(InetSocketAddress address,
                   int connectTimeoutMillis,
                   int readTimeoutMillis,
                   int maxBytes) {
        this.address = address;
        this.connectTimeoutMillis = connectTimeoutMillis;
        this.readTimeoutMillis = readTimeoutMillis;
        this.maxBytes = maxBytes;
    }

    void cancelIo() {
        cancelled.set(true);
        Socket socket = activeSocket.get();
        if (socket != null) {
            try {
                socket.close(); // Đánh thức read đang block trên socket riêng này.
            } catch (IOException closeFailure) {
                // Ghi metric/log có sampling trong ứng dụng thực tế.
            }
        }
    }

    @Override
    public String call() throws Exception {
        if (cancelled.get()) {
            throw new CancellationException("Task cancelled before start");
        }

        Socket socket = new Socket();
        if (!activeSocket.compareAndSet(null, socket)) {
            socket.close();
            throw new IllegalStateException("Task already owns an active socket");
        }

        try (socket) {
            if (cancelled.get()) {
                throw new CancellationException("Task cancelled before connect");
            }

            socket.connect(address, connectTimeoutMillis);
            socket.setSoTimeout(readTimeoutMillis);

            if (cancelled.get()) {
                throw new CancellationException("Task cancelled before read");
            }

            byte[] bytes = socket.getInputStream().readNBytes(maxBytes);

            if (cancelled.get()) {
                throw new CancellationException("Task cancelled during read");
            }
            return new String(bytes, StandardCharsets.UTF_8);
        } finally {
            activeSocket.compareAndSet(socket, null);
        }
    }
}
```

Coordinator có thể kết hợp hai tín hiệu:

```java
SocketReadTask task = new SocketReadTask(
        address, 1_000, 2_000, 8_192);
Future<String> future = executor.submit(task);

// Khi deadline/caller cancellation xảy ra:
task.cancelIo();
future.cancel(true);
```

Ví dụ minh họa race quan trọng: task đăng ký socket vào `activeSocket` trước khi bắt đầu connect/read; nếu cancellation đến trước khi socket được đăng ký, cờ `cancelled` vẫn được kiểm tra sau khi đăng ký và task sẽ không bắt đầu I/O. Nếu cancellation đến khi read đang block, coordinator đóng đúng socket task-owned để đánh thức read. `try-with-resources` vẫn là nơi task cleanup bình thường; `Socket.close()` có thể được gọi nhiều lần mà không làm resource mở lại.

Nếu I/O hoàn tất đúng lúc cancellation đến, task vẫn có thể đã tạo ra kết quả trước khi quan sát cờ hủy. Lớp điều phối phải kiểm tra trạng thái request/generation/deadline trước khi commit hoặc trả kết quả cho caller; đóng socket không thay thế bước xác thực kết quả muộn.

Trong ứng dụng thật, cần ghi nhận lỗi khi đóng resource thay vì im lặng bỏ qua; giới hạn kích thước dữ liệu; kiểm soát connect/read timeout; và bảo đảm socket không được chia sẻ với task khác. `SO_TIMEOUT` áp dụng cho thao tác đọc trên socket; connect timeout được truyền riêng vào `connect()`.

## 5. InterruptibleChannel: contract rõ cho NIO

`InterruptibleChannel` là interface cho các channel có thể bị đóng khi thread đang block trong I/O bị interrupt hoặc khi channel bị đóng từ thread khác.

Với channel đang block:

- Nếu thread bị interrupt, channel đóng, thread nhận `ClosedByInterruptException` và interrupt status được đặt.
- Nếu thread khác đóng channel, thread đang block nhận `AsynchronousCloseException`.

Các class phổ biến triển khai contract này gồm `FileChannel`, `SocketChannel` và một số channel khác.

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        Path.of("input.bin"), StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        process(buffer);
        buffer.clear();
    }
}
```

Nếu một thread khác sở hữu channel và cần hủy task, đóng channel có thể đánh thức thread đang block theo contract `InterruptibleChannel`. Sau khi nhận exception, task phải ngừng sử dụng channel và chạy cleanup. Không dùng channel sau khi đã bị đóng.

### 5.1. SocketChannel và Selector

Với non-blocking `SocketChannel` được quản lý qua `Selector`, task thường chờ `select()`. Để đánh thức selector, gọi `selector.wakeup()`; thao tác này làm một thread đang ở trong `select()` trở về. Sau đó thread kiểm tra cancellation state, hủy key/đóng channel và cleanup theo owner.

`SelectionKey.cancel()` đánh dấu key không còn hợp lệ nhưng không nên được xem là cơ chế duy nhất để đánh thức một thread đang chờ `select()`. Kết hợp `wakeup()` khi cần đánh thức selector và đóng channel task-owned nếu phải kết thúc kết nối.

## 6. Timeout và close là hai lớp bảo vệ khác nhau

Đóng resource giúp dừng thao tác khi cancellation xảy ra; timeout giúp thao tác tự kết thúc nếu cancellation không đến hoặc dependency không phản hồi. Một task I/O nên có timeout ở nhiều lớp:

| Thao tác | Timeout cần xem xét |
|---|---|
| Kết nối socket | Connect timeout |
| Đọc socket | Read timeout hoặc deadline tổng |
| Lấy connection từ pool | Acquisition timeout |
| Query database | Query timeout và cancellation API |
| HTTP request | Request timeout, connect timeout và cancellation |
| Chờ semaphore/lock | Acquisition timeout |
| Toàn bộ task | Deadline tổng từ lúc nhận đến lúc hoàn tất |

Không cộng timeout riêng một cách máy móc. Nếu request có deadline 3 giây và đã dùng 2 giây để lấy connection, query không thể tiếp tục dùng thêm timeout 3 giây. Hãy truyền thời gian còn lại cho mỗi dependency.

`Socket.setSoTimeout()` giới hạn thời gian chờ của một thao tác đọc; nó không đặt connect timeout và cũng không tự giới hạn toàn bộ chuỗi nhiều lần đọc. Nếu mỗi lần read có thể nhận một phần dữ liệu rồi chờ tiếp, cần deadline tổng để tránh task kéo dài vô hạn qua nhiều lần read thành công nhỏ.

## 7. Hành vi theo từng API I/O

### 7.1. HTTP Client

Với `java.net.http.HttpClient`:

- Có thể đặt timeout trên `HttpRequest.Builder.timeout(Duration)`.
- `HttpClient.send()` là API đồng bộ và có thể ném `InterruptedException` khi thread bị interrupt.
- `sendAsync()` trả `CompletableFuture`; caller có thể yêu cầu hủy future, nhưng cancellation của exchange và việc remote server dừng xử lý không nên được giả định là tức thời.
- Nếu dùng `BodyHandlers.ofInputStream()`, caller sở hữu response body stream và phải đóng stream sau khi dùng xong.

Ví dụ:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

try (InputStream body = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream()).body()) {
    return body.readAllBytes();
}
```

Nếu dùng async future, gọi `cancel(true)` là yêu cầu hủy. Kiểm tra tài liệu JDK đang chạy về hành vi cancellation và đóng body/resource khi response đã được cung cấp. Không đóng shared `HttpClient` để hủy một request riêng lẻ.

### 7.2. JDBC

JDBC cung cấp `Statement.cancel()` để yêu cầu hủy statement đang chạy nếu driver và DBMS hỗ trợ. `Statement.setQueryTimeout(seconds)` đặt timeout query theo contract của driver/JDBC. Cả hai cần được kiểm thử với driver và database thực tế.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setQueryTimeout(3);
    try (ResultSet result = statement.executeQuery()) {
        return mapRows(result);
    }
}
```

Nếu một thread khác cần hủy query, nó có thể gọi `statement.cancel()` khi driver hỗ trợ. Không mặc định đóng `DataSource` hoặc toàn bộ pool để hủy một query. Sau khi statement/result set đã cleanup, đóng logical `Connection` để trả về pool theo contract. Việc hủy trên server, trạng thái connection sau cancel và khả năng tái sử dụng connection phụ thuộc driver/database; theo dõi pool và loại bỏ connection lỗi theo chính sách của pool.

### 7.3. File và stream

Với `FileChannel`, contract `InterruptibleChannel` xác định hành vi khi interrupt/close trong lúc block. Với `InputStream` hoặc thư viện file khác, hành vi close từ thread khác phụ thuộc implementation. Đọc tài liệu cụ thể và kiểm thử trên OS/JDK triển khai.

Không đóng một stream đang được nhiều consumer cùng đọc nếu ownership không cho phép. Nếu cần hủy một consumer, hãy dùng stream/channel riêng cho consumer đó hoặc một abstraction có cancellation handle riêng.

### 7.4. Asynchronous channels

Với `AsynchronousSocketChannel`, thao tác đọc/ghi trả `Future` hoặc dùng `CompletionHandler`. Hủy Future yêu cầu hủy thao tác; đóng channel sẽ làm các thao tác đang chờ kết thúc với lỗi đóng bất đồng bộ theo contract. Completion handler phải phân biệt completion thành công, lỗi và cancellation để cleanup buffer/lease đúng một lần.

### 7.5. Native và foreign function call

Không thể giả định interrupt hoặc đóng một Java wrapper sẽ dừng an toàn native function đang chạy. Cần API cancellation riêng từ thư viện, timeout ở tầng native hoặc cơ chế thiết kế để native call có thể kiểm tra cancellation. Nếu không hỗ trợ, task có thể chỉ dừng sau khi native call trả về.

Không giải phóng native memory hoặc handle khi native function vẫn có thể truy cập nó. Việc free sớm có thể gây use-after-free, memory corruption hoặc crash process.

## 8. Race giữa cancellation và đăng ký resource

Một lỗi phổ biến xảy ra khi cancellation đến đúng lúc task đang mở resource:

1. Task kiểm tra `cancelled == false`.
2. Coordinator đặt `cancelled = true` nhưng chưa thấy resource nào để đóng.
3. Task mở socket/channel rồi bắt đầu read.
4. Không còn cancellation event mới để đóng resource; task bị block.

Để tránh race, task cần công bố resource đang sở hữu bằng một handle thread-safe và kiểm tra cancellation sau khi đăng ký. Mẫu socket ở mục 4 làm điều này bằng `AtomicReference` và kiểm tra cờ hai lần.

Với abstraction tổng quát, có thể dùng một `CancellationScope` có thao tác `register(resource)` và `cancel()`. Contract của scope phải đảm bảo:

- Nếu đã cancelled trước khi register, resource mới được đóng ngay và không được dùng.
- Nếu cancel xảy ra đồng thời với register, một trong hai phía sẽ đóng resource.
- Nếu task unregister resource trước cancellation, coordinator không còn đóng resource đó.
- Nếu cancel đã đóng resource, task không tiếp tục sử dụng nó.
- Cleanup không chạy hai lần nếu resource không hỗ trợ close idempotent.

Không dùng một biến boolean riêng lẻ mà không đồng bộ với bước đăng ký resource. Cancellation state và active resource phải có một protocol phối hợp rõ.

## 9. Cleanup và trả ownership đúng thời điểm

### 9.1. `try-with-resources` cho cleanup bình thường

`try-with-resources` đảm bảo `close()` được gọi khi block kết thúc bình thường hoặc do exception. Khi cancellation đóng resource từ thread khác, task vẫn đi qua finally/close path để kết thúc scope.

```java
try (Socket socket = openSocket()) {
    performRequest(socket);
} // close dù thành công, lỗi hoặc exception.
```

Nếu cancellation coordinator cũng có thể gọi close, cần biết API close có idempotent hay không. Với resource không idempotent, dùng một owner/close-once guard để chỉ một phía thực hiện release cuối cùng.

### 9.2. Không trả buffer khi I/O vẫn đang dùng

Nếu direct buffer được pool quản lý, task giữ lease cho đến khi I/O hoàn tất hoặc được hủy và callback xác nhận không còn truy cập buffer. Trả buffer về pool ngay khi gọi `Future.cancel(true)` có thể khiến task hoặc native I/O vẫn ghi vào vùng nhớ đã được cấp cho task khác.

Với asynchronous I/O, ownership của buffer phải kéo dài đến completion/cancellation callback theo contract của API. Không suy luận rằng future đã cancelled đồng nghĩa kernel hoặc native layer đã ngừng truy cập buffer.

### 9.3. Logical close và physical close

Đối với connection pool, `Connection.close()` thường trả logical connection về pool thay vì đóng physical socket ngay. Điều này chỉ an toàn sau khi statement/result set và thao tác đang chạy đã kết thúc theo contract driver/pool. Đóng physical connection từ ngoài pool có thể làm hỏng borrower khác nếu connection được chia sẻ sai cách.

## 10. Deadline, cancellation token và task state

Một task nên có trạng thái rõ ràng:

| State | Ý nghĩa | Hành động |
|---|---|---|
| `NEW` | Chưa bắt đầu | Có thể cancel trước khi cấp phát resource |
| `RUNNING` | Đang xử lý | Kiểm tra cancellation tại checkpoint |
| `WAITING_IO` | Đang chờ I/O | Dùng timeout và đóng resource task-owned nếu API hỗ trợ |
| `CANCEL_REQUESTED` | Đã nhận yêu cầu hủy | Không bắt đầu công việc mới; phát interrupt/close |
| `CLEANING_UP` | Đang đóng resource/trả lease | Không cấp lại tài nguyên cho task khác trước khi cleanup an toàn |
| `COMPLETED` | Kết thúc thành công | Kết quả được commit |
| `FAILED` | Kết thúc do lỗi | Ghi nhận nguyên nhân và cleanup |
| `CANCELLED` | Đã dừng và cleanup xong | Có thể release ownership và permit |

`CANCEL_REQUESTED` khác `CANCELLED`: yêu cầu đã được gửi chưa có nghĩa task đã dừng. Chỉ chuyển sang `CANCELLED` sau khi task đã thoát và resource cleanup hoàn tất.

Deadline nên được truyền xuyên suốt các bước. Nếu deadline đã hết, không bắt đầu I/O mới. Nếu đang chờ I/O, dùng timeout hoặc cancellation hook phù hợp; sau đó xác minh task thực sự dừng trước khi trả permit.

## 11. Ví dụ phối hợp Future, timeout và resource close

```java
ExecutorService executor = Executors.newFixedThreadPool(8);
SocketReadTask task = new SocketReadTask(
        address, 1_000, 2_000, 8_192);
Future<String> future = executor.submit(task);

try {
    return future.get(3, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    task.cancelIo();       // Đóng socket task-owned để unblock I/O nếu đang chờ.
    future.cancel(true);   // Đồng thời gửi interrupt tới worker.
    throw timeout;
} catch (InterruptedException interrupted) {
    task.cancelIo();
    future.cancel(true);
    Thread.currentThread().interrupt();
    throw interrupted;
}
```

Đoạn code minh họa cách phát hai tín hiệu khi caller hết deadline hoặc bị interrupt. Trong production, executor là resource có owner riêng và phải được shutdown theo lifecycle của service; không tạo rồi bỏ quên executor cho mỗi request.

`Future.get(timeout)` chỉ giới hạn thời gian caller chờ kết quả. Khi timeout, nó không tự động dừng task; vì vậy code gọi `cancelIo()` và `cancel(true)`. Ngược lại, `cancel(true)` cũng không chứng minh cleanup đã hoàn tất. Nếu caller cần biết chính xác lúc task dừng, task nên phát một completion signal riêng từ `finally`, và đường cancel trước khi task bắt đầu phải được xử lý riêng.

## 12. Quan sát và kiểm thử cancellation

Các metric nên có:

| Metric | Mục đích |
|---|---|
| Cancellation requested | Số yêu cầu hủy từ caller/deadline/shutdown |
| Cancellation completed | Số task thực sự kết thúc sau cleanup |
| Cancellation latency | Thời gian từ request đến khi task dừng hoàn toàn |
| I/O close count/failure | Số resource bị đóng để unblock và lỗi khi đóng |
| Timeout by dependency | Phân biệt connect/read/query/request timeout |
| In-flight task age | Phát hiện task chờ lâu bất thường |
| Resource lease active | Connection/buffer/file/channel còn được giữ |
| Late completion | Kết quả trả về sau khi task đã bị cancel hoặc deadline hết |

### 12.1. Test các race quan trọng

1. Cancel trước khi task bắt đầu.
2. Cancel giữa lúc tạo resource và đăng ký handle.
3. Cancel ngay trước khi bắt đầu read.
4. Cancel khi socket/channel đang block.
5. Timeout tự xảy ra trước cancellation của caller.
6. Resource close ném exception.
7. I/O hoàn tất đồng thời với cancellation.
8. Cancel lặp nhiều lần.
9. Task bị interrupt nhưng thư viện không phản hồi.
10. Shutdown executor khi task đang chờ I/O.

Kiểm tra sau mỗi test: task có kết thúc trong giới hạn kỳ vọng không; resource có đóng/trả đúng một lần không; không có buffer được reuse quá sớm; connection pool không bị leak; interrupt flag được giữ đúng khi cần; không có callback/response muộn ghi đè state đã cancel.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi `Future.cancel(true)` | Task có thể vẫn block trong API không phản hồi interrupt | Kết hợp timeout và close/cancel API-specific khi được hỗ trợ |
| Đóng shared socket/client/pool | Làm hỏng tác vụ khác | Chỉ đóng resource task-owned hoặc handle riêng |
| Giả định mọi `InputStream.close()` unblock read | Task có thể vẫn kẹt | Kiểm tra contract implementation; dùng API có semantics rõ |
| Đóng connection pool để hủy một query | Ảnh hưởng toàn bộ service | Cancel statement/request cụ thể |
| Release permit ngay khi cancel được yêu cầu | Task vẫn chạy và giữ resource | Release sau khi task thực sự dừng/cleanup xong |
| Trả direct buffer khi async I/O chưa kết thúc | Use-after-reuse và dữ liệu bị ghi đè | Giữ lease đến completion/cancel confirmation |
| Chỉ dùng timeout ở caller | Task nền vẫn chạy sau khi caller bỏ chờ | Gắn timeout với cancellation và resource close |
| Cancel trước khi resource được publish mà không kiểm tra lại | Resource mở sau cancellation và không ai đóng | Dùng registration protocol và kiểm tra cancelled sau register |
| Nuốt `InterruptedException` | Shutdown/cancellation không lan truyền | Khôi phục interrupt hoặc kết thúc theo hợp đồng |
| Xem Future cancelled là task terminated | Cleanup có thể chưa xong | Theo dõi completion thực tế từ worker/finally |
| Free native memory khi native call còn chạy | Memory corruption/crash | Chờ API xác nhận dừng trước khi giải phóng |

## 14. Checklist thiết kế cancellation và ownership

Trước khi đưa task bất đồng bộ vào production, hãy xác nhận:

1. Ai là owner của socket/channel/stream/statement/buffer/connection lease?
2. Resource có được dùng riêng bởi task hay được chia sẻ?
3. API có phản hồi interrupt, close, timeout hoặc cancel riêng theo contract nào?
4. Có connect/read/query/request timeout và deadline tổng không?
5. Cancellation state có được đăng ký trước khi task bước vào blocking I/O không?
6. Race giữa cancel và resource registration đã được xử lý chưa?
7. Resource close có idempotent không; nếu không, ai bảo đảm close đúng một lần?
8. Task có cleanup trong `finally`/try-with-resources không?
9. Buffer/connection permit chỉ được trả sau khi I/O thực sự ngừng sử dụng resource chưa?
10. `InterruptedException` có được xử lý đúng và không bị nuốt không?
11. Future cancellation có được phân biệt với task termination không?
12. Có metric cancellation latency, close failure, timeout và resource lease không?
13. Đã test cancel trước start, trong connect/read, lúc completion, khi timeout và khi shutdown chưa?

## Kết luận

Đóng I/O có thể giúp dừng tác vụ đang chờ khi API định nghĩa rõ hành vi đó, chẳng hạn đóng `Socket` để đánh thức read đang block hoặc đóng `InterruptibleChannel` để kết thúc thao tác chờ. Nhưng `close()` không phải cơ chế hủy phổ quát cho mọi `InputStream`, driver, HTTP client hay native call. Phải kiểm tra contract và kiểm thử trên đúng implementation.

Thiết kế cancellation quanh ownership: task đăng ký resource mà nó sở hữu, coordinator phát cancellation/interrupt và đóng đúng resource task-owned, task xử lý exception rồi cleanup trong `finally`. Kết hợp timeout và deadline để không chờ vô hạn; không đóng shared pool/resource, không trả buffer/permit trước khi I/O thật sự kết thúc, và không xem `Future.cancel(true)` là bằng chứng task đã cleanup xong. Như vậy, cancellation có thể giải phóng worker và tài nguyên một cách có kiểm soát mà không làm hỏng tác vụ khác.
