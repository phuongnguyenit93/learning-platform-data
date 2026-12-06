# Phân biệt thu hồi bộ nhớ với đóng tệp, socket và kết nối

Java tự quản lý phần lớn object trên heap bằng garbage collector (GC), nhưng điều đó không có nghĩa mọi tài nguyên gắn với object sẽ được giải phóng đúng lúc object không còn được dùng. Một object `FileInputStream` có thể trở nên unreachable trong heap trong khi file descriptor của hệ điều hành vẫn đang mở. Một object đại diện cho socket có thể không còn được ứng dụng tham chiếu nhưng socket ở kernel vẫn chiếm tài nguyên. Một JDBC connection có thể còn giữ transaction, session và slot trong connection pool nếu không được trả lại.

GC giải quyết vòng đời của bộ nhớ Java theo reachability. Đóng tài nguyên giải quyết vòng đời của tài nguyên bên ngoài JVM theo một giao thức rõ ràng. Hai việc này liên quan nhưng không thay thế nhau.

Bài học này giúp bạn phân biệt heap memory với file descriptor, socket và database connection; xác định ai sở hữu tài nguyên; dùng `AutoCloseable` và try-with-resources; xử lý exception/cancellation; hiểu connection pooling; và chẩn đoán resource leak trong một Java process.

Sau bài học, bạn có thể:

- Giải thích vì sao object unreachable không đồng nghĩa file/socket/connection đã được đóng.
- Phân biệt memory leak với resource leak.
- Quản lý tài nguyên bằng `try-with-resources` và `AutoCloseable`.
- Xác định ownership khi truyền stream, socket hoặc connection qua nhiều lớp.
- Hiểu close semantics của stream wrapper, socket và JDBC connection pool.
- Thiết kế timeout, cancellation và shutdown để tài nguyên được release.
- Đánh giá đúng vai trò giới hạn của finalization và Cleaner.
- Dùng metrics, thread dump, JFR và công cụ hệ điều hành để điều tra leak.

## 1. Hai vòng đời khác nhau

Một Java object thường nằm trên heap và được GC thu hồi khi không còn reachable từ GC roots. Tài nguyên mà object đại diện có thể nằm ở nơi khác:

- File descriptor hoặc OS handle.
- Socket và kernel buffers.
- Database session/connection.
- Native memory hoặc handle do thư viện native cấp phát.
- File lock, pipe, process handle hoặc thiết bị.

~~~mermaid
flowchart TD
    A["Java reference"] --> B["Java object trên heap"]
    B --> C["GC quản lý reachability"]
    B --> D["Tài nguyên bên ngoài JVM"]
    C --> E["Object có thể được thu hồi"]
    D --> F["Phải close/release theo giao thức"]
    E -. "không bảo đảm thời điểm" .-> F
~~~

GC có thể thu hồi object mà không bảo đảm thời điểm hoặc hành động đóng tài nguyên bên ngoài. Ứng dụng phải chủ động kết thúc tài nguyên khi hoàn tất công việc.

### 1.1. Vòng đời của object

Một object có thể trải qua:

1. Allocation trên heap.
2. Được một hoặc nhiều reference giữ reachable.
3. Không còn reachable từ GC roots.
4. Đủ điều kiện để GC thu hồi ở một chu kỳ phù hợp.

“Đủ điều kiện” không có nghĩa GC sẽ chạy ngay. JVM quyết định khi nào collection xảy ra theo heap pressure, collector và runtime state.

### 1.2. Vòng đời của tài nguyên bên ngoài

Một tài nguyên thường có lifecycle riêng:

1. Acquire/open.
2. Sử dụng.
3. Flush/commit/shutdown nếu protocol yêu cầu.
4. Close/release.
5. Xác nhận hoặc xử lý lỗi khi close.

Tài nguyên cần được đóng ở điểm mà ứng dụng biết công việc đã hoàn tất, không phải đợi GC nhận ra wrapper object không còn được tham chiếu.

## 2. GC quản lý gì và không quản lý gì?

GC quản lý object memory trong Java heap. Nó theo dõi reachability, di chuyển object tùy collector và thu hồi vùng nhớ có thể tái sử dụng.

GC không phải trình quản lý lifecycle tổng quát cho:

- File descriptor của OS.
- Socket đang mở ở kernel.
- Connection đang chiếm slot trong pool.
- Transaction chưa commit/rollback.
- Native handle do thư viện cấp phát.
- Khóa file hoặc tài nguyên thiết bị.

Một object Java có thể chỉ là wrapper giữ handle tới tài nguyên bên ngoài. Khi wrapper không còn reachable, handle bên ngoài vẫn có thể tồn tại cho đến khi có hành động release phù hợp.

### 2.1. Ví dụ file descriptor leak

~~~java
import java.io.FileInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class FileHandleLeakDemo {
    private static final List<FileInputStream> OPEN_STREAMS =
            new ArrayList<>();

    public static void main(String[] args) throws IOException {
        for (int i = 0; i < 1_000; i++) {
            // Cố ý không close để minh họa leak trong lab.
            OPEN_STREAMS.add(new FileInputStream(args[0]));
        }
        System.out.println("open streams=" + OPEN_STREAMS.size());
    }
}
~~~

Các stream vẫn được giữ trong static list, nên cả wrapper object lẫn file descriptor đều tiếp tục sống. Nếu số lần mở tăng, process có thể chạm giới hạn file descriptor dù heap còn nhiều dung lượng.

Trong ứng dụng thật, lỗi thường tinh vi hơn: exception xảy ra trước close, một nhánh return quên release, hoặc ownership bị truyền qua nhiều lớp mà không ai chịu trách nhiệm đóng.

### 2.2. Object unreachable không phải tín hiệu close đáng tin cậy

Nếu bỏ reference:

~~~java
FileInputStream input = new FileInputStream(path);
input = null;
~~~

ứng dụng đã mất reference rõ ràng tới stream, nhưng không có bảo đảm rằng GC sẽ chạy ngay hoặc tài nguyên sẽ được đóng tại một thời điểm xác định. Nếu OS tiếp tục giữ file descriptor, nhiều lần lặp kiểu này có thể làm cạn tài nguyên trước khi GC thu hồi wrapper.

Không dùng `System.gc()` để thay cho close. Yêu cầu GC chỉ là gợi ý cho runtime và không tạo ra lifecycle guarantee cho file/socket/connection.

## 3. Memory leak và resource leak

Hai loại leak có thể xảy ra riêng rẽ hoặc cùng lúc.

| Loại | Điều bị giữ hoặc cạn | Triệu chứng thường gặp |
|---|---|---|
| Memory leak | Object/array vẫn reachable dù không còn cần | Heap after-GC tăng, retained heap lớn, OOM |
| File handle leak | File descriptor/handle không được đóng | Mở file thất bại, chạm giới hạn process/OS |
| Socket leak | Socket không close hoặc connection không kết thúc | Socket count tăng, cạn port/FD, nhiều connection idle |
| JDBC connection leak | Connection không trả về pool | Pool active chạm max, pending acquisition tăng |
| Native resource leak | Native memory/handle không release | RSS tăng, native allocation failure, process OOM |

### 3.1. Một resource leak có thể không phải memory leak

Ứng dụng có thể giữ một số lượng nhỏ wrapper object nhưng mở hàng nghìn socket hoặc file handle. Heap histogram không nhất thiết cho thấy heap growth đáng kể, trong khi OS resource đã cạn.

### 3.2. Một memory leak có thể kéo dài resource lifetime

Nếu cache hoặc static collection giữ stream/connection wrapper reachable, GC không thể thu hồi wrapper và resource cũng có thể tiếp tục mở. Đây vừa là object retention vừa là resource leak.

### 3.3. Heap dump không đủ để tìm mọi resource leak

Heap dump giúp tìm object giữ reference và đường tới GC roots. Nó không luôn cho biết đầy đủ trạng thái kernel, file descriptor hoặc pool. Cần ghép heap evidence với OS/process metrics và connection-pool metrics.

## 4. Ownership: ai phải đóng tài nguyên?

Một API quản lý tài nguyên tốt phải có quy tắc ownership rõ ràng:

- Thành phần nào mở/acquire tài nguyên?
- Thành phần nào có trách nhiệm close/release?
- Khi truyền tài nguyên sang thành phần khác, ownership có được chuyển giao không?
- Caller có được tiếp tục dùng tài nguyên sau khi method trả về không?
- Close có idempotent không?

### 4.1. Quy tắc đơn giản

Thông thường, thành phần acquire tài nguyên sẽ chịu trách nhiệm đóng nó. Nếu method nhận một stream do caller truyền vào, method đó thường không nên tự đóng stream trừ khi contract nói rõ nó nhận ownership.

Ví dụ method chỉ đọc dữ liệu nhưng không sở hữu stream:

~~~java
static long countBytes(InputStream input) throws IOException {
    long count = 0;
    byte[] buffer = new byte[8 * 1024];
    int read;
    while ((read = input.read(buffer)) != -1) {
        count += read;
    }
    return count;
}
~~~

Caller mở và đóng stream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    long size = countBytes(input);
    System.out.println(size);
}
~~~

### 4.2. Ownership transfer

Nếu một method trả về tài nguyên mới tạo, contract cần nói rõ caller nhận ownership:

~~~java
static InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = openDocument(path)) {
    process(input);
}
~~~

Method `openDocument` mở tài nguyên và chuyển quyền quản lý cho caller. Caller phải close stream.

### 4.3. Borrowed resource

Một borrowed resource là tài nguyên được truyền cho method dùng tạm nhưng method không sở hữu và không đóng:

~~~java
static void writeHeader(OutputStream output) throws IOException {
    output.write("HEADER\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
    output.flush();
    // Không close vì caller vẫn sở hữu output.
}
~~~

Chú ý: flush cũng có semantics và chi phí; chỉ flush khi contract cần dữ liệu được đẩy xuống tầng dưới ngay. Không phải method helper nào cũng cần flush.

## 5. AutoCloseable và Closeable

`AutoCloseable` là interface cho tài nguyên có thể đóng:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

`Closeable` mở rộng `AutoCloseable` và khai báo `close()` với `IOException`. Nhiều API I/O trong Java implement `Closeable`; JDBC `Connection`, `Statement` và `ResultSet` implement `AutoCloseable`.

### 5.1. Contract của close

Một implementation tốt nên xác định:

- Close giải phóng tài nguyên nào?
- Có thể gọi close nhiều lần không?
- Sau close, method nào không còn hợp lệ?
- Nếu close thất bại, trạng thái object ra sao?
- Close có thể block không?

Idempotent close có nghĩa gọi close lặp lại không gây tác dụng phụ nguy hiểm hoặc giải phóng nhầm tài nguyên. Không phải mọi API đều bảo đảm hoàn toàn giống nhau; đọc contract của từng loại resource.

### 5.2. Tạo resource wrapper riêng

Ví dụ wrapper có lifecycle rõ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class IndexedFile implements AutoCloseable {
    private final FileChannel channel;

    IndexedFile(Path path) throws IOException {
        this.channel = FileChannel.open(
                path, StandardOpenOption.READ);
    }

    long size() throws IOException {
        return channel.size();
    }

    @Override
    public void close() throws IOException {
        channel.close();
    }
}
~~~

Caller dùng:

~~~java
try (IndexedFile file = new IndexedFile(path)) {
    System.out.println(file.size());
}
~~~

Việc implement `AutoCloseable` cho phép caller dùng try-with-resources và làm ownership rõ ràng.

## 6. Try-with-resources

Try-with-resources tự động gọi `close()` cho resource khai báo trong phần header khi rời khỏi block, kể cả khi block kết thúc do exception hoặc return.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

Đây là cách ưu tiên khi dùng tài nguyên implement `AutoCloseable`.

### 6.1. Nhiều tài nguyên

~~~java
try (
    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target)
) {
    input.transferTo(output);
}
~~~

Các resource được đóng theo thứ tự ngược với thứ tự khai báo: output đóng trước, sau đó input. Điều này thường phù hợp với wrapper/resource phụ thuộc nhau.

### 6.2. Exception trong body và close

Giả sử `process(input)` ném exception, rồi `input.close()` cũng ném exception. Try-with-resources giữ exception phát sinh trong body là primary exception; exception từ close được gắn vào danh sách suppressed exceptions.

Có thể đọc:

~~~java
try {
    processFile(path);
} catch (IOException e) {
    System.err.println("primary: " + e);
    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("close failure: " + suppressed);
    }
}
~~~

Đừng bỏ qua suppressed exceptions khi điều tra lỗi I/O. Chúng có thể giải thích vì sao resource không đóng thành công hoặc vì sao trạng thái bên ngoài không như mong đợi.

### 6.3. Không tự viết finally sơ sài

Pattern dễ lỗi:

~~~java
InputStream input = null;
try {
    input = Files.newInputStream(path);
    process(input);
} finally {
    input.close(); // Có thể NPE; lỗi close có thể che lỗi chính.
}
~~~

Try-with-resources xử lý acquisition failure, close ordering và suppressed exception an toàn hơn.

### 6.4. Khai báo resource đã có sẵn

Java cho phép dùng biến final hoặc effectively final trong resource specification:

~~~java
InputStream input = Files.newInputStream(path);
try (input) {
    process(input);
}
~~~

Sau khi block kết thúc, stream đã đóng. Caller không nên tiếp tục sử dụng biến đó.

## 7. Đóng file và stream wrapper

Nhiều stream được bọc qua nhiều lớp:

~~~java
try (
    InputStream file = Files.newInputStream(path);
    BufferedInputStream buffered = new BufferedInputStream(file);
    DataInputStream data = new DataInputStream(buffered)
) {
    readRecords(data);
}
~~~

Các wrapper I/O chuẩn thường truyền close xuống stream bên dưới. Khi đóng wrapper ngoài cùng, các stream được bọc sẽ được đóng theo contract của wrapper.

### 7.1. Chỉ cần sở hữu resource gốc một lần

Ví dụ rõ ràng hơn là khai báo wrapper ngoài cùng làm resource chính:

~~~java
try (DataInputStream data = new DataInputStream(
        new BufferedInputStream(Files.newInputStream(path)))) {
    readRecords(data);
}
~~~

Đóng `data` sẽ đóng các wrapper bên dưới theo cơ chế close propagation.

### 7.2. Flush khác close

- `flush()` đẩy dữ liệu đang buffer xuống tầng dưới theo semantics của stream.
- `close()` kết thúc sử dụng resource và thường flush trước khi giải phóng nếu contract yêu cầu.

Không dùng flush thay close. Một output stream đã flush vẫn có thể giữ file descriptor hoặc socket mở.

### 7.3. Không đóng stream do caller sở hữu

Nếu một helper nhận `OutputStream` từ caller, việc đóng stream trong helper có thể làm caller không ghi tiếp được. Hãy xác định ownership bằng API contract.

Nếu cần wrapper nhưng không muốn wrapper đóng underlying stream, có thể dùng một wrapper có semantics close-shield rõ ràng. Không nên tự tạo behavior này nếu caller không hiểu contract.

## 8. Socket lifecycle

Socket đại diện cho endpoint kết nối mạng. Socket thường tiêu thụ:

- File descriptor/handle.
- Kernel send/receive buffers.
- TCP state và port.
- Connection state ở peer.
- Có thể cả TLS/native buffers trong client stack.

Kết thúc object reference không đồng nghĩa TCP connection đã được đóng. Cần gọi close theo lifecycle của socket.

### 8.1. Dùng Socket với try-with-resources

~~~java
import java.io.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

static String request(String host, int port, String message)
        throws IOException {
    try (Socket socket = new Socket(host, port)) {
        socket.setSoTimeout(2_000);
        OutputStream output = socket.getOutputStream();
        InputStream input = socket.getInputStream();

        output.write((message + "\n").getBytes(StandardCharsets.UTF_8));
        output.flush();

        ByteArrayOutputStream response = new ByteArrayOutputStream();
        byte[] buffer = new byte[1024];
        int count = input.read(buffer);
        if (count > 0) {
            response.write(buffer, 0, count);
        }
        return response.toString(StandardCharsets.UTF_8);
    }
}
~~~

Khi block kết thúc, socket được đóng. Streams lấy từ socket gắn với lifecycle của socket; không cần coi chúng là những socket độc lập.

### 8.2. Shutdown input/output và close

- `shutdownOutput()` báo không gửi thêm dữ liệu qua hướng output; TCP có thể gửi FIN sau dữ liệu đã ghi.
- `shutdownInput()` ngừng nhận dữ liệu từ hướng input theo semantics của Socket API.
- `close()` đóng socket và giải phóng tài nguyên socket.

Half-close có ích trong protocol cần báo kết thúc request nhưng vẫn đọc response. Nó không thay cho close cuối cùng.

### 8.3. Timeout không tự đóng mọi tài nguyên

`setSoTimeout()` đặt timeout cho một số thao tác đọc socket. Nó không phải deadline tổng thể cho toàn bộ request và không tự bảo đảm connection được trả về pool nếu code không đóng.

Thiết kế timeout ở các boundary:

- Connect timeout.
- Read timeout.
- Write timeout nếu client hỗ trợ.
- Overall request deadline.
- Timeout lấy connection từ pool.

Khi timeout/exception, vẫn phải đóng socket hoặc trả connection về pool.

### 8.4. SocketChannel và selectable I/O

Với NIO, `SocketChannel` cũng implement `Channel`/`Closeable` và cần close. Non-blocking I/O không có nghĩa resource tự giải phóng; channel, selector và key cũng có lifecycle riêng.

~~~java
try (var channel = java.nio.channels.SocketChannel.open()) {
    channel.connect(new java.net.InetSocketAddress(host, port));
    // Thực hiện I/O theo mode/blocking configuration.
}
~~~

Nếu dùng `Selector`, đóng selector và các channel theo ownership contract. Đừng giữ key/channel đăng ký mãi sau khi connection kết thúc.

## 9. JDBC connection và connection pool

JDBC `Connection`, `Statement` và `ResultSet` đều có thể dùng với try-with-resources.

~~~java
String sql = "select id, name from customer where id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("name");
        }
    }
}
~~~

Khi block kết thúc:

1. ResultSet được đóng.
2. PreparedStatement được đóng.
3. Connection được đóng theo JDBC API contract.

### 9.1. close() của pooled Connection có nghĩa gì?

Nếu `DataSource` dùng connection pool, object `Connection` mà ứng dụng nhận thường là proxy/wrapper. Gọi `close()` thường trả connection vật lý về pool để tái sử dụng, thay vì đóng TCP connection vật lý ngay.

Điều này vẫn là hành động release bắt buộc. Nếu không gọi close, connection tiếp tục bị pool xem là đang được mượn và các request khác có thể chờ dù database còn khỏe.

### 9.2. Connection pool không miễn trừ ownership

Ứng dụng phải:

- Lấy connection từ DataSource.
- Dùng trong transaction phù hợp.
- Commit hoặc rollback theo contract.
- Đóng connection để trả về pool.
- Không dùng connection sau close.

Pool chịu trách nhiệm quản lý physical connections; application chịu trách nhiệm trả borrowed connection.

### 9.3. Transaction lifecycle

Đóng connection không nên được dùng thay cho quyết định commit/rollback rõ ràng. Với transaction thủ công:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccount(connection);
        insertAuditRecord(connection);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            e.addSuppressed(rollbackFailure);
        }
        throw e;
    }
}
~~~

Ví dụ minh họa transaction boundary; production code cần xử lý exception type và API signature phù hợp. Nếu commit thất bại, trạng thái transaction có thể không rõ với caller; cần xử lý theo semantics database/driver.

### 9.4. Không giữ connection trong lúc xử lý lâu

Không lấy connection rồi giữ trong lúc:

- Chờ user input.
- Gọi một remote API chậm không liên quan tới transaction.
- Serialize payload lớn.
- Sleep/retry không giới hạn.
- Đưa task vào queue để xử lý sau.

Giữ connection lâu làm giảm pool capacity. Hãy lấy connection sát lúc cần, thực hiện transaction ngắn và release sớm.

## 10. Resource pool, borrowed object và physical resource

Một pool quản lý tài nguyên vật lý nhưng trả cho ứng dụng một handle/lease. Có thể mô tả:

~~~mermaid
flowchart TD
    A["Application"] --> B["Borrow connection"]
    B --> C["Pool proxy / lease"]
    C --> D["Physical connection"]
    D --> E["Database session"]
    A --> F["close()"]
    F --> G["Return lease to pool"]
    G --> C
~~~

Trong pool, `close()` trên borrowed handle thường trả lease về pool. Khi application shutdown hoặc pool quyết định retire connection, physical connection mới được đóng.

### 10.1. Không giữ borrowed resource sau khi trả pool

Sau khi gọi close, không truyền connection proxy cho thread khác hoặc dùng tiếp. Pool có thể giao physical connection đó cho request khác. Sử dụng handle cũ có thể gây lỗi dữ liệu hoặc transaction cross-talk.

### 10.2. Pool sizing

Pool quá nhỏ tạo queue/wait; pool quá lớn có thể làm database quá tải. Chọn size dựa trên DB capacity, transaction duration, workload và số application instances.

Virtual threads không làm tăng database capacity. Hàng nghìn virtual thread chờ một pool nhỏ vẫn tạo pending acquisition và giữ request context trong heap.

## 11. Cancellation, timeout và shutdown

Một resource phải được release ngay cả khi task kết thúc bất thường.

### 11.1. Exception path

Try-with-resources xử lý close khi body ném exception. Đây là lý do không nên chỉ đóng tài nguyên ở happy path.

### 11.2. Interruption

Khi thread bị interrupt trong lúc chờ:

- Dừng công việc nếu contract cho phép.
- Khôi phục interrupt status nếu bắt `InterruptedException` mà không propagate.
- Đóng hoặc trả các resource đang sở hữu.
- Không nuốt interrupt rồi tiếp tục chờ vô hạn.

~~~java
try (Socket socket = new Socket(host, port)) {
    performRequest(socket);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // try-with-resources vẫn đóng socket trước khi rời block.
}
~~~

Đây là minh họa ý tưởng; `Socket` API không ném `InterruptedException` cho mọi thao tác. Cancellation behavior phụ thuộc API/client đang dùng.

### 11.3. Shutdown theo thứ tự

Khi ứng dụng shutdown:

1. Ngừng nhận request/task mới.
2. Cho task đang chạy một khoảng thời gian hoàn tất.
3. Hủy hoặc interrupt task quá deadline.
4. Đóng pool/executor và tài nguyên do ứng dụng sở hữu.
5. Đóng client, connection pool và các shared resources.
6. Kết thúc process.

Nếu đóng database pool trước khi request đang chạy hoàn tất, request có thể thất bại khi cần connection. Nếu chờ task vô hạn, shutdown có thể treo. Cần một deadline và thứ tự lifecycle rõ.

### 11.4. Shutdown hook không thay ownership

Shutdown hook có thể đóng shared resources khi JVM shutdown bình thường, nhưng không bảo đảm chạy khi process bị kill cưỡng bức, host mất điện hoặc JVM crash. Tài nguyên cần được đóng ở normal control flow; hook chỉ là lớp bảo vệ bổ sung cho lifecycle toàn ứng dụng.

## 12. Cleaner và finalization

Finalization và Cleaner thường bị hiểu nhầm như cơ chế tự động close resource.

### 12.1. Finalization

Java finalization đã bị deprecated for removal từ JDK 18 theo JEP 421. Finalizer không có thời điểm chạy xác định, có thể làm chậm GC và gây các vấn đề bảo mật/lifecycle phức tạp. Không dùng `finalize()` để đóng file, socket hoặc connection.

### 12.2. Cleaner

`java.lang.ref.Cleaner` cho phép đăng ký một cleanup action được thực hiện khi object đủ điều kiện cleanup. Đây là cơ chế best-effort/fallback, không phải thay thế explicit close:

- Thời điểm cleanup không xác định.
- Cleaner action có thể chạy muộn.
- Process có thể kết thúc trước khi action được thực hiện.
- Cleanup action không nên giữ strong reference tới object cần được cleanup.
- Action cần đơn giản, an toàn và không phụ thuộc trạng thái object đã bị thu hồi.

Cleaner có thể là safety net cho wrapper native resource, nhưng caller vẫn phải gọi close rõ ràng.

### 12.3. Phân biệt Cleaner với try-with-resources

| Cơ chế | Thời điểm | Mục đích |
|---|---|---|
| try-with-resources | Khi control flow rời block | Đóng tài nguyên xác định |
| close() tường minh | Khi caller quyết định | Kết thúc resource lifecycle |
| Cleaner | Khi runtime thực hiện cleanup action | Fallback nếu explicit cleanup bị bỏ sót |
| GC | Khi collector quyết định | Thu hồi heap memory của object unreachable |

Không viết code dựa trên giả định Cleaner chạy ngay sau khi biến ra khỏi scope.

## 13. Direct memory và native resource

Một số object Java quản lý tài nguyên native hoặc direct memory. Ví dụ `ByteBuffer.allocateDirect()` tạo buffer có thể dùng native memory để phục vụ I/O.

Direct buffer vẫn có Java object trên heap, nhưng phần data storage có thể nằm ngoài heap. Việc bỏ reference không đồng nghĩa native memory được release ngay; việc reclaim phụ thuộc implementation và cleanup mechanism của runtime.

### 13.1. Tại sao heap còn thấp nhưng process memory cao?

Process có thể dùng:

- Java heap.
- Metaspace/class metadata.
- Thread stacks.
- Direct buffers.
- JIT code cache.
- JNI/native allocations.
- Native library memory.
- Socket/file/kernel accounting.

Vì vậy, heap usage thấp không chứng minh process còn nhiều memory hoặc native resource.

### 13.2. Theo dõi direct buffer

Có thể quan sát buffer pool qua:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

Đây là số liệu theo BufferPoolMXBean của JVM. Nó không thay thế toàn bộ native memory accounting.

## 14. Chẩn đoán file descriptor và socket leak

Khi process mở quá nhiều file/socket:

- Mở file/socket mới có thể thất bại.
- Request tạo connection mới timeout hoặc ném IOException.
- Số handle tăng theo thời gian nhưng heap có thể ổn định.
- Socket ở trạng thái CLOSE_WAIT có thể gợi ý ứng dụng chưa đóng socket sau khi peer đóng.
- Pool hoặc queue có thể giữ connection lâu hơn dự kiến.

### 14.1. Linux

Xem giới hạn file descriptor:

~~~bash
ulimit -n
~~~

Xem số descriptor của process:

~~~bash
ls -l /proc/<pid>/fd
~~~

Đếm:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Dùng `lsof`:

~~~bash
lsof -p <pid>
lsof -p <pid> -a -i
~~~

Xem socket state:

~~~bash
ss -tanp
~~~

Các command và quyền truy cập phụ thuộc distro/container. Trong container, process namespace và host visibility có thể làm kết quả khác nhau.

### 14.2. Windows

Có thể dùng:

- Process Explorer để xem handle của process.
- Resource Monitor để xem network connections.
- TCPView để quan sát TCP endpoint/state.
- Performance Monitor cho process handle count.

Tên công cụ và quyền truy cập phụ thuộc phiên bản Windows và môi trường.

### 14.3. So sánh theo thời gian

Một snapshot chỉ cho biết số lượng hiện tại. Hãy chụp theo thời gian và ghép với:

- Request rate.
- Connection pool active/idle/pending.
- Error rate và timeout.
- Thread count.
- GC/heap metrics.
- Deployment hoặc traffic burst.

Nếu handle count tăng đều sau mỗi request batch mà không giảm sau khi tải kết thúc, đó là dấu hiệu cần tìm ownership/close path.

## 15. Chẩn đoán JDBC connection leak

Các dấu hiệu phổ biến:

- Active connections chạm maximum pool size.
- Idle connections bằng 0.
- Pending borrowers tăng.
- Connection acquisition timeout.
- Database session tồn tại lâu hơn request/transaction dự kiến.

### 15.1. Pool metrics

Theo dõi:

- Active/borrowed connections.
- Idle/available connections.
- Pending/waiting threads.
- Acquire latency.
- Usage duration.
- Timeout/rejection.
- Leak detection warning nếu pool hỗ trợ.

Tên metric phụ thuộc pool implementation. Đọc tài liệu của HikariCP, application server pool hoặc pool đang dùng.

### 15.2. Leak detection threshold

Một số pool hỗ trợ leak detection threshold để cảnh báo connection được mượn quá lâu. Đây là công cụ phát hiện nghi vấn, không phải cơ chế tự đóng connection an toàn. Một transaction hợp lệ nhưng dài hơn threshold cũng có thể tạo warning.

Điều tra stack trace lúc borrow và code path close. Không tăng threshold chỉ để làm warning biến mất.

### 15.3. Transaction và connection lifetime

Connection thường nên được giữ trong transaction ngắn. Nếu transaction bao trùm network call hoặc chờ user, pool capacity sẽ bị giữ không cần thiết. Đo transaction duration và connection usage time riêng.

## 16. Dùng JFR và JVM diagnostics

JFR có thể cung cấp timeline cho file/socket I/O, thread activity, allocation và GC tùy event set/JDK.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile duration=3m filename=resource-lifecycle.jfr
~~~

Hoặc:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=resource-lifecycle filename=resource-lifecycle-snapshot.jfr
jcmd <pid> JFR.stop name=resource-lifecycle
~~~

Kiểm tra command được hỗ trợ:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 16.1. Event cần xem

Tùy JDK và recording settings, tìm các event liên quan:

- File read/write.
- Socket read/write.
- Thread park/sleep/monitor wait.
- Allocation và GC.
- Thread start/end.
- Exception và execution samples.

JFR event không nhất thiết ghi mọi thao tác close hoặc mọi resource handle. Không thấy event close không chứng minh resource chưa được đóng. Dùng JFR để tìm thời gian I/O và blocking; dùng pool/OS metrics để xác nhận resource counts.

### 16.2. Thread dump

Thread dump hữu ích để xác định:

- Thread đang block trong file/socket I/O.
- Thread chờ connection pool hoặc future.
- Thread giữ monitor trong khi thực hiện I/O.
- Worker bị kẹt vì resource acquisition.

Kết hợp stack trace với pool metrics. Một thread ở `WAITING` không tự chứng minh leak; có thể đó là worker chờ việc bình thường.

### 16.3. Heap dump

Heap dump giúp tìm:

- Stream/socket wrapper còn reachable.
- Connection proxy được giữ bởi static collection hoặc ThreadLocal.
- Queue giữ task và request context.
- Object graph ngăn resource owner được thu hồi.

Heap dump không thay thế `lsof`, Process Explorer hoặc pool metrics vì tài nguyên OS không nhất thiết được mô tả đầy đủ trong heap.

## 17. Lab — tạo và sửa file handle leak

Thí nghiệm này mở file nhiều lần và giữ stream trong một collection. Chỉ chạy trong thư mục lab với một file nhỏ.

### 17.1. Tạo leak có chủ ý

~~~java
import java.io.FileInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class ResourceLeakLab {
    private static final List<FileInputStream> OPEN =
            new ArrayList<>();

    public static void main(String[] args) throws Exception {
        String path = args[0];
        int count = Integer.parseInt(args[1]);

        for (int i = 0; i < count; i++) {
            OPEN.add(new FileInputStream(path));
            if (i % 100 == 0) {
                System.out.println("opened=" + OPEN.size());
            }
        }

        System.out.println("done; press Ctrl+C to stop");
        Thread.sleep(300_000);
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac ResourceLeakLab.java
java ResourceLeakLab ./sample.txt 1000
~~~

Trong terminal khác, theo dõi descriptor/handle count của process. Trên Linux dùng `/proc/<pid>/fd` hoặc `lsof`; trên Windows dùng Process Explorer.

### 17.2. Sửa bằng try-with-resources

~~~java
for (int i = 0; i < count; i++) {
    try (FileInputStream input = new FileInputStream(path)) {
        input.read();
    }
}
~~~

Phiên bản này đóng stream sau mỗi vòng lặp. Handle count không tăng tuyến tính theo số iteration vì mỗi file descriptor được release sau khi đọc xong.

### 17.3. Thử nghiệm exception path

Đặt một exception sau khi mở stream:

~~~java
try (FileInputStream input = new FileInputStream(path)) {
    throw new IOException("simulated failure");
}
~~~

Dù body ném exception, try-with-resources vẫn gọi close. Thử bắt exception và kiểm tra handle count sau nhiều lần lặp.

## 18. Lab — mô phỏng connection pool exhaustion

Có thể mô phỏng giới hạn connection bằng semaphore:

~~~java
import java.util.concurrent.*;

public final class PoolCapacityLab {
    private static final Semaphore CONNECTIONS = new Semaphore(3);

    static void handle(int id) {
        boolean acquired = false;
        try {
            acquired = CONNECTIONS.tryAcquire(
                    500, TimeUnit.MILLISECONDS);
            if (!acquired) {
                System.out.println(id + " timed out waiting");
                return;
            }

            System.out.println(id + " acquired connection");
            Thread.sleep(2_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            if (acquired) {
                CONNECTIONS.release();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 10; i++) {
                final int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }
}
~~~

Chỉ tối đa ba task cùng giữ permit. Các task khác chờ có timeout. Đây là mô hình đơn giản của pool exhaustion, không phải implementation connection pool đầy đủ.

Quan sát:

- Số task được submit.
- Số task đang giữ permit.
- Số task pending.
- Timeout khi chờ.
- Thời gian giữ permit.

Nếu bỏ `finally` hoặc chỉ release ở happy path, exception có thể làm permit bị mất và capacity giảm dần. Điều này mô phỏng resource leak ở tầng semaphore.

## 19. Những sai lầm thiết kế phổ biến

- Chờ GC đóng file hoặc socket.
- Mở resource trước một nhánh có thể return/throw nhưng không dùng try-with-resources.
- Đóng stream do caller sở hữu.
- Quên đóng wrapper ngoài cùng hoặc không hiểu close propagation.
- Gọi flush rồi cho rằng file/socket đã đóng.
- Giữ JDBC connection trong lúc gọi remote API.
- Không rollback transaction khi thao tác thất bại.
- Dùng Cleaner như lifecycle chính.
- Nuốt exception từ close mà không ghi nhận.
- Dùng shutdown hook thay cho close trong normal control flow.
- Không đặt timeout cho resource acquisition và I/O.
- Không trả semaphore permit trong finally.
- Tạo virtual thread không giới hạn trong khi dependency pool rất nhỏ.
- Chỉ xem heap dump mà không kiểm tra OS handles và pool metrics.

## 20. Checklist quản lý tài nguyên

### Khi thiết kế API

- [ ] Ownership của từng resource được mô tả rõ.
- [ ] Method nhận borrowed resource không tự ý close.
- [ ] Method trả resource mới nói rõ caller nhận ownership.
- [ ] Resource wrapper implement AutoCloseable khi phù hợp.
- [ ] Close contract, idempotency và post-close behavior được xác định.
- [ ] Shared resource có lifecycle và shutdown owner rõ.

### Khi viết code

- [ ] Dùng try-with-resources cho file, socket, JDBC và channel.
- [ ] Close cả exception path và early return.
- [ ] Không giữ lock khi chờ I/O hoặc connection nếu không cần.
- [ ] Flush chỉ khi protocol cần, rồi vẫn close.
- [ ] Commit/rollback transaction có chủ đích.
- [ ] Trả pool lease/permit trong finally.
- [ ] Có timeout/deadline và cancellation behavior.
- [ ] Không dựa vào finalize hoặc Cleaner để đóng resource chính.

### Khi vận hành

- [ ] Theo dõi process file descriptor/handle count.
- [ ] Theo dõi socket state và connection count.
- [ ] Theo dõi active/idle/pending connection pool.
- [ ] Theo dõi acquire latency, timeout và usage duration.
- [ ] Ghép metrics với thread dump/JFR/heap dump khi cần.
- [ ] Kiểm tra native memory và RSS nếu heap không giải thích được.
- [ ] Kiểm tra leak qua nhiều chu kỳ tải và sau khi traffic giảm.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Object unreachable thì file tự đóng ngay | GC không bảo đảm thời điểm đóng tài nguyên bên ngoài |
| System.gc() là cách release file descriptor | System.gc() chỉ là yêu cầu/gợi ý GC, không thay explicit close |
| Heap còn trống nghĩa process còn tài nguyên | File descriptors, sockets, native memory và pool capacity có giới hạn riêng |
| close() của JDBC pooled connection luôn đóng TCP | Thường nó trả borrowed connection về pool |
| flush() tương đương close() | Flush đẩy buffer; close kết thúc lifecycle |
| Method nhận InputStream luôn phải đóng nó | Phụ thuộc ownership contract; borrowed stream thường do caller đóng |
| Cleaner chạy ngay khi biến ra khỏi scope | Cleaner là best-effort và thời điểm không xác định |
| Finalizer là fallback an toàn | Finalization deprecated for removal và không phù hợp làm lifecycle chính |
| Thread dump không có deadlock nghĩa không có resource leak | Resource leak có thể xảy ra mà không có deadlock |
| Heap dump đủ để tìm socket/file leak | Cần thêm OS handle/socket và pool metrics |
| Virtual threads loại bỏ giới hạn connection | Dependency capacity vẫn cần pool, semaphore và admission control |
| Đóng connection pool là đủ cho mọi borrowed connection | Application vẫn phải close từng lease đã borrow |

## Ghi nhớ

Garbage collector quản lý reachability và bộ nhớ object trên Java heap. File descriptor, socket, JDBC connection, native memory và các tài nguyên bên ngoài có lifecycle riêng; phải được close hoặc release khi công việc hoàn tất. Object unreachable không đồng nghĩa resource đã đóng, và System.gc() không phải API đóng tài nguyên.

Hãy xác định ownership: ai acquire thì thường chịu trách nhiệm close; method nhận borrowed resource không tự ý đóng; method trả resource mới phải nói rõ caller nhận ownership. Dùng `AutoCloseable` và try-with-resources để đóng cả khi return hoặc exception, hiểu thứ tự đóng và suppressed exceptions. Với JDBC pool, close thường trả lease về pool; transaction vẫn cần commit/rollback đúng.

Timeout, cancellation và shutdown phải giải phóng resource trên mọi đường thực thi. Cleaner chỉ là fallback best-effort; finalization đã deprecated for removal. Khi điều tra, kết hợp heap evidence với OS file handles/socket state, connection-pool metrics, thread dump và JFR. Một hệ thống khỏe cần kiểm soát đồng thời heap, native/OS resources và capacity của dependency.
