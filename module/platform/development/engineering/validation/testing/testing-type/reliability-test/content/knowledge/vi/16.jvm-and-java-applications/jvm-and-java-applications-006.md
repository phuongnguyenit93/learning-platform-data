# Connection, stream và tài nguyên không được đóng

## Mục tiêu bài học

Trong ứng dụng Java chạy lâu dài, connection, stream, file handle, socket, channel và nhiều tài nguyên khác cần được giải phóng đúng lúc. Nếu code mở tài nguyên nhưng không đóng, số tài nguyên đang sử dụng có thể tăng dần theo thời gian. Hệ thống ban đầu vẫn hoạt động, sau đó bắt đầu chờ connection pool, hết file descriptor, tăng số thread, giữ buffer hoặc làm goodput giảm dù CPU chưa bão hòa.

Rò rỉ tài nguyên thường khó phát hiện bằng một lần chạy ngắn. Lỗi có thể chỉ xuất hiện khi request thất bại giữa chừng, client ngắt kết nối, stream được đọc một phần, transaction ném exception hoặc một worker bị hủy. Vì vậy, kiểm thử độ tin cậy cần quan sát vòng đời tài nguyên trong cả đường thành công lẫn đường lỗi, đồng thời thu thập bằng chứng đủ để tìm ra nơi giữ tài nguyên.

JFR (Java Flight Recorder), heap dump và thread dump cung cấp các góc nhìn khác nhau khi điều tra. JFR ghi lại hoạt động và sự kiện theo thời gian; heap dump cho thấy object còn được giữ trong heap và đường tham chiếu; thread dump cho thấy thread đang chạy, chờ hoặc bị block tại đâu. Kết hợp chúng với metric của pool và hệ điều hành giúp phân biệt nguyên nhân thay vì chỉ nhìn thấy triệu chứng.

Sau bài học, bạn có thể:

- Phân biệt resource leak, object retention, pool exhaustion và workload tăng hợp lệ.
- Quản lý vòng đời `Connection`, `InputStream`, `OutputStream`, `ResultSet`, `Statement`, socket và channel.
- Dùng `AutoCloseable` và try-with-resources để bảo đảm đóng tài nguyên khi thành công hoặc phát sinh exception.
- Xác định quyền sở hữu tài nguyên, phạm vi sử dụng và thời điểm đóng.
- Đọc JFR, heap dump và thread dump để tìm bằng chứng rò rỉ hoặc chờ tài nguyên.
- Thiết kế test lặp, test lỗi giữa chừng và soak test để phát hiện tăng trưởng tài nguyên.
- Đánh giá phục hồi của connection pool, goodput, latency và số tài nguyên sau khi tải dừng.

## 1. Resource leak là gì?

Resource leak xảy ra khi một thành phần mở hoặc nhận quyền sử dụng tài nguyên nhưng không giải phóng nó khi không còn cần thiết. Tài nguyên có thể là bộ nhớ heap, direct/native memory, file descriptor, socket, database connection, cursor, transaction, lock, thread, executor, stream hoặc handle do thư viện native quản lý.

Một object Java không còn được tham chiếu có thể được garbage collector thu hồi nếu chỉ chiếm heap. Nhưng nhiều tài nguyên bên ngoài heap cần được đóng rõ ràng. Không nên dựa vào garbage collection hoặc finalization để đóng socket, file hay database connection vì thời điểm thu hồi không xác định và có thể đến quá muộn.

### 1.1. Leak khác với sử dụng tài nguyên cao

Không phải mọi mức sử dụng tài nguyên cao đều là leak.

- **Workload tăng hợp lệ:** nhiều request đồng thời hơn khiến active connection hoặc thread tăng, rồi giảm khi tải kết thúc.
- **Cache có chủ đích:** heap tăng đến giới hạn thiết kế rồi ổn định; eviction hoạt động theo policy.
- **Pool warm-up:** connection pool mở thêm connection đến mức tối đa cấu hình rồi tái sử dụng.
- **Object retention:** object vẫn được tham chiếu lâu hơn dự kiến; có thể là leak heap hoặc cache không giới hạn.
- **Resource leak:** tài nguyên không được trả lại hoặc đóng sau khi công việc kết thúc.
- **Pool exhaustion:** pool hết phần tử rảnh; đây có thể là triệu chứng của leak, tải vượt capacity hoặc thao tác giữ connection quá lâu.

Để xác định leak, quan sát xu hướng qua nhiều chu kỳ tải và giai đoạn idle. Nếu số tài nguyên đang mở tiếp tục tăng sau khi workload dừng, hoặc không trở về vùng baseline dù request đã kết thúc, cần điều tra vòng đời và owner.

### 1.2. Hậu quả theo loại tài nguyên

| Tài nguyên | Hậu quả khi không giải phóng |
|---|---|
| Database connection | Pool cạn, request chờ, timeout và giảm goodput |
| HTTP response/body stream | Socket hoặc connection bị giữ, pool phía client thiếu connection |
| File/input/output stream | Hết file descriptor, file lock hoặc ghi dữ liệu chưa hoàn tất |
| Socket/channel | Tăng socket mở, cạn port/descriptor hoặc giữ network buffer |
| JDBC `ResultSet`/`Statement` | Cursor hoặc server-side resource còn tồn tại, giữ connection lâu |
| Direct/native buffer | Native memory tăng dù heap có vẻ ổn định |
| Thread/executor | Thread tăng, context switch và memory stack tăng; có thể làm JVM khó shutdown |
| Lock/transaction | Thread khác chờ, deadlock hoặc lock contention kéo dài |

### 1.3. Leak có thể xuất hiện muộn

Một request đơn lẻ có thể chỉ giữ thêm một connection. Nếu mỗi request đều quên đóng và traffic thấp, lỗi có thể không lộ ra ngay. Sau nhiều giờ, pool đạt giới hạn, request bắt đầu chờ và latency tăng. Đây là lý do cần test lặp và soak test thay vì chỉ chạy smoke test.

## 2. Vòng đời và quyền sở hữu tài nguyên

Mọi tài nguyên cần có owner rõ ràng: thành phần nào tạo ra, thành phần nào sử dụng và thành phần nào chịu trách nhiệm đóng. Quy tắc quan trọng là nơi tạo hoặc nơi nhận quyền sở hữu phải xác định rõ điểm kết thúc vòng đời.

### 2.1. Resource ownership

Một số nguyên tắc:

- Nếu method tạo `InputStream` hoặc `Connection` và trả quyền sở hữu cho caller, contract cần nói rõ caller phải đóng.
- Nếu method chỉ mượn một resource do caller truyền vào, method không được tự ý đóng resource đó trừ khi contract quy định.
- Nếu một pool hoặc framework quản lý resource, ứng dụng cần dùng đúng API để trả resource về pool.
- Nếu nhiều thành phần dùng chung một client hoặc connection factory, không đóng object dùng chung sau mỗi request.
- Nếu resource được chuyển qua callback hoặc async task, phải xác định ai giữ quyền sở hữu và ai đóng khi task hoàn tất/hủy.

### 2.2. Đóng resource theo thứ tự

Với resource lồng nhau, thường đóng resource được mở sau trước. Try-with-resources tự đóng theo thứ tự ngược với thứ tự khai báo. Ví dụ, reader được đóng trước stream mà nó bọc.

Khi nhiều resource phụ thuộc nhau, hãy khai báo trong cùng một try-with-resources hoặc tạo một owner rõ ràng để tránh quên đóng resource bên ngoài khi resource bên trong ném exception.

### 2.3. `AutoCloseable` và `Closeable`

`AutoCloseable` định nghĩa phương thức `close()` và cho phép sử dụng trong try-with-resources. `Closeable` là một dạng chuyên biệt hơn, thường dùng cho I/O và có quy ước đóng stream/reader/writer.

Một class tự quản lý resource nên triển khai `AutoCloseable` khi phù hợp, bảo đảm `close()` an toàn khi được gọi theo contract và giải phóng mọi resource sở hữu. Nếu `close()` có thể ném exception, cần hiểu cách exception đóng được xử lý để không che mất lỗi chính.

## 3. Try-with-resources trong Java

Try-with-resources là cách mặc định nên dùng cho resource triển khai `AutoCloseable`. JVM/compiler tạo logic gọi `close()` khi thoát khối, kể cả khi có exception hoặc `return`.

### 3.1. Ví dụ đọc file

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

`BufferedReader` được đóng dù `readLine()` trả về bình thường hay ném exception. Khi đóng reader, stream bên dưới cũng được đóng theo ownership của wrapper.

### 3.2. Ví dụ JDBC

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public int countOrders(DataSource dataSource) throws SQLException {
    String sql = "SELECT COUNT(*) FROM orders";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql);
         ResultSet resultSet = statement.executeQuery()) {
        resultSet.next();
        return resultSet.getInt(1);
    }
}
```

Các resource được đóng theo thứ tự ngược: `ResultSet`, `PreparedStatement`, rồi `Connection`. Với connection pool, `Connection.close()` thường trả logical connection về pool thay vì đóng physical socket; ứng dụng vẫn phải gọi `close()` để pool biết có thể tái sử dụng connection.

### 3.3. Exception chính và suppressed exception

Nếu phần thân `try` ném exception và `close()` cũng ném exception, try-with-resources giữ exception chính và ghi lỗi đóng vào danh sách suppressed exceptions. Khi điều tra, có thể đọc `Throwable.getSuppressed()` để không bỏ qua lỗi trong quá trình giải phóng.

```java
try (var resource = openResource()) {
    performWork(resource);
} catch (Exception e) {
    for (Throwable suppressed : e.getSuppressed()) {
        logger.warn("Resource close failed", suppressed);
    }
    throw e;
}
```

Không bỏ qua lỗi close một cách im lặng nếu nó cho thấy pool, stream hoặc storage đang gặp vấn đề.

### 3.4. Tránh tự viết `finally` thiếu an toàn

Một khối `finally` có thể bỏ sót resource thứ hai nếu resource thứ nhất ném exception khi đóng. Try-with-resources giảm lỗi này và xử lý suppressed exception nhất quán hơn.

Nếu buộc phải quản lý thủ công, đóng từng resource trong các khối bảo vệ riêng và giữ nguyên exception chính. Không để lỗi đóng một resource ngăn các resource còn lại được giải phóng.

## 4. Database connection và connection pool

Database connection thường là tài nguyên có chi phí tạo cao, vì vậy ứng dụng dùng pool để tái sử dụng. Pool chỉ hoạt động đúng khi caller trả connection về sau mỗi lần sử dụng.

### 4.1. `close()` với pooled connection

Với connection lấy từ `DataSource` có pool, gọi `close()` thường kết thúc logical lease và trả connection về pool. Nó không nhất thiết đóng physical connection tới database. Nếu không gọi `close()`, pool xem connection vẫn đang được mượn và không cấp lại cho request khác.

Không giữ connection trong field singleton hoặc cache theo request nếu không có thiết kế quản lý transaction rõ ràng. Thời gian giữ connection nên chỉ bao gồm phần công việc cần database.

### 4.2. Những đường đi dễ làm leak

- Exception xảy ra trước khi gọi `close()`.
- `ResultSet` được trả ra khỏi method và caller không đóng.
- Transaction mở trong lúc gọi HTTP dependency chậm.
- Stream được đọc một phần rồi method trả về sớm.
- Async task giữ connection nhưng cancellation không giải phóng.
- Connection được giữ trong callback hoặc thread-local quá lâu.
- Một nhánh điều kiện `return` bỏ qua cleanup.

### 4.3. Theo dõi pool

Theo dõi các metric:

- Active connections: số connection đang được mượn.
- Idle connections: số connection sẵn sàng cấp.
- Total/max connections: số đang mở và giới hạn cấu hình.
- Pending/waiting borrowers: số caller đang chờ connection.
- Acquire wait time: thời gian chờ lấy connection.
- Usage duration: thời gian connection được giữ.
- Timeout và leak-detection event nếu pool hỗ trợ.

Nếu active connection tăng dần và không giảm trong giai đoạn idle, đó là dấu hiệu cần điều tra. Nếu active luôn ở mức max nhưng usage duration cao do query chậm, vấn đề có thể là tải hoặc transaction dài chứ chưa chắc là leak.

### 4.4. Không giữ connection khi gọi dependency chậm

Một pattern nguy hiểm là mở transaction, lấy connection rồi gọi HTTP service trong khi transaction vẫn mở. Nếu HTTP service chậm, connection và lock có thể bị giữ lâu. Tách phần gọi dependency khỏi transaction khi semantics nghiệp vụ cho phép; nếu không, đặt deadline và giới hạn thời gian giữ tài nguyên rõ ràng.

## 5. HTTP connection, response body và stream

HTTP client hiện đại thường dùng connection pool hoặc connection reuse. Việc đọc hoặc đóng response body đúng cách có thể quyết định connection có được tái sử dụng hay không.

### 5.1. Đóng response body

Với Java `HttpClient` và `BodyHandlers.ofInputStream()`, response body là `InputStream` do caller phải đóng. Nếu không đọc hết body và không đóng stream, tài nguyên kết nối có thể bị giữ hoặc không được tái sử dụng hiệu quả.

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public byte[] fetch(HttpClient client, URI uri) throws Exception {
    HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
    HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        return body.readAllBytes();
    }
}
```

Trong hệ thống có giới hạn kích thước response, không nên đọc toàn bộ body vào heap mà không có giới hạn. Có thể stream từng phần và vẫn phải đóng body trong mọi đường đi.

### 5.2. Đọc một phần rồi bỏ qua

Nếu client chỉ cần header hoặc một phần body, cần dùng API/framework đúng cách để consume hoặc close response. Tùy HTTP client, việc đóng sớm có thể khiến connection không được tái sử dụng nhưng vẫn giải phóng resource; việc đọc đến hết có thể cho phép reuse. Hành vi cụ thể cần kiểm tra theo client implementation.

### 5.3. Timeout không tự đóng mọi resource

Timeout ở caller có thể làm thread ngừng chờ nhưng stream hoặc async request vẫn còn hoạt động. Cần xác minh cancellation propagation và đảm bảo response body được đóng khi request bị hủy hoặc callback thất bại.

Với async client, xác định owner của response body trong callback. Nếu callback ném exception trước khi chuyển quyền sở hữu, vẫn phải đóng body. Nếu chuyển body cho consumer khác, contract phải nói rõ consumer chịu trách nhiệm đóng.

## 6. File, socket, channel và tài nguyên I/O

### 6.1. File stream và reader/writer

Các API `Files.newInputStream`, `Files.newBufferedReader`, `Files.newOutputStream` và nhiều reader/writer trả về resource cần đóng. Đóng output stream cũng có thể flush buffer; nếu chỉ bỏ tham chiếu, dữ liệu có thể chưa được ghi đầy đủ và descriptor có thể vẫn mở.

Không giữ stream mở lâu hơn phạm vi cần thiết. Với file lớn, dùng buffer và đọc theo chunk; tránh nạp toàn bộ vào heap nếu không cần.

### 6.2. Socket và channel

Socket, `SocketChannel`, `ServerSocketChannel` và các channel khác thường triển khai `AutoCloseable`. Đảm bảo đóng khi:

- Kết nối thành công và xử lý xong.
- Handshake hoặc authentication thất bại.
- Read/write timeout.
- Client ngắt giữa chừng.
- Worker bị hủy hoặc service shutdown.

Nếu channel được chia sẻ giữa nhiều thread, cần một owner điều phối shutdown để tránh thread này đóng trong khi thread khác còn dùng.

### 6.3. Direct buffer và native resource

Một số thư viện dùng direct buffer hoặc native memory để tăng hiệu năng. Heap dump có thể không thể hiện đầy đủ lượng native memory đang sử dụng. Theo dõi direct buffer pool, native memory tracking nếu JVM được cấu hình, và metric của thư viện liên quan.

Không giả định heap ổn định đồng nghĩa toàn bộ process memory ổn định. RSS, native memory, file descriptor và socket count cũng cần được quan sát.

## 7. Thread, executor, lock và resource lifetime

Thread không phải lúc nào cũng được đóng như stream, nhưng thread và executor vẫn có vòng đời cần quản lý. Một executor được tạo cho một task mà không shutdown có thể giữ thread sống sau khi công việc đã kết thúc.

### 7.1. Executor lifecycle

Nếu component sở hữu `ExecutorService`, cần có quy trình shutdown khi component dừng:

1. Ngừng nhận task mới.
2. Gọi `shutdown()` để chờ task hiện tại hoàn tất.
3. Chờ trong thời hạn hữu hạn.
4. Nếu cần, gọi `shutdownNow()` và xử lý interrupt đúng cách.
5. Xác minh thread không còn tồn tại ngoài dự kiến.

Không shutdown executor dùng chung do framework quản lý chỉ vì một request hoàn tất.

### 7.2. Lock và transaction

Lock hoặc transaction bị giữ lâu có thể làm thread khác chờ. Dùng `try/finally` hoặc API transaction quản lý để giải phóng đúng cách. Tránh thực hiện I/O không giới hạn khi đang giữ lock hoặc transaction.

### 7.3. Thread dump giúp tìm điểm chờ

Thread dump có thể cho thấy nhiều thread đang chờ lấy connection, chờ monitor, park trong pool hoặc bị block ở socket read. Nó giúp định vị nơi thread tiêu tốn thời gian, nhưng một dump đơn lẻ không chứng minh resource leak.

Chụp nhiều thread dump cách nhau một khoảng ngắn và so sánh stack/state để biết thread có tiến triển hay bị kẹt lâu. Liên kết stack với metric pool và JFR để tìm nguyên nhân.

## 8. Dấu hiệu phát hiện resource leak

Không dùng một metric duy nhất. Leak có thể biểu hiện khác nhau tùy loại resource.

### 8.1. Dấu hiệu ở ứng dụng

- Request chờ lấy connection hoặc semaphore lâu hơn theo thời gian.
- Timeout tăng dù request rate không tăng tương ứng.
- Goodput giảm sau một thời gian chạy.
- Queue depth hoặc pending task tăng liên tục.
- Thread count tăng hoặc thread ở trạng thái WAITING/BLOCKED tăng bất thường.
- Error như pool exhausted, too many open files hoặc socket exhaustion.
- Shutdown mất nhiều thời gian vì worker hoặc stream vẫn còn mở.

### 8.2. Dấu hiệu ở JVM và hệ điều hành

- Heap sau GC có xu hướng tăng qua các chu kỳ tương đương.
- Direct/native memory hoặc RSS tăng trong khi heap không tăng tương ứng.
- Số file descriptor/socket mở tăng sau mỗi vòng workload.
- Số thread không trở về vùng baseline sau khi tải dừng.
- GC pause hoặc allocation pressure tăng do object/ buffer được giữ lâu.
- Database session hoặc server-side cursor tăng bất thường.

### 8.3. Phân biệt leak với tải cao

So sánh các giai đoạn:

1. Baseline không tải hoặc tải thấp.
2. Tải ổn định trong một khoảng thời gian.
3. Dừng workload và chờ hệ thống drain.
4. Quan sát sau khi connection, task và queue có đủ thời gian hoàn tất.
5. Lặp lại cùng workload nhiều chu kỳ.

Nếu resource tăng khi tải tăng nhưng giảm về baseline sau khi tải dừng, đó có thể là hành vi pool bình thường. Nếu mức nền tăng qua mỗi chu kỳ hoặc không giảm dù operation đã kết thúc, cần điều tra leak/retention.

## 9. Dùng JFR làm bằng chứng theo thời gian

Java Flight Recorder ghi các sự kiện JVM và ứng dụng với overhead thường thấp khi cấu hình phù hợp, nhưng overhead và dung lượng phụ thuộc event settings, thời lượng và workload. JFR giúp trả lời “điều gì xảy ra trong khoảng thời gian này?” và liên kết hoạt động resource với latency hoặc thread behavior.

### 9.1. Những loại event có ích

Tùy JDK và cấu hình recording, có thể xem:

- Thread start/end và thread park.
- Java monitor enter/wait và contention.
- Socket read/write và thời gian I/O.
- File read/write.
- Object allocation và garbage collection.
- Safepoint, CPU load và execution sample.
- Exception và custom application event.

Tên event, field và ngưỡng ghi có thể khác theo JDK version. Kiểm tra event metadata của runtime đang dùng trước khi viết truy vấn hoặc automation phụ thuộc vào một event cụ thể.

### 9.2. Ghi JFR trong một cửa sổ kiểm thử

Ví dụ lệnh với `jcmd` trên runtime hỗ trợ JFR:

```text
jcmd <pid> JFR.start name=resource-leak settings=profile duration=120s filename=resource-leak.jfr
```

Hoặc bắt đầu recording rồi dump khi cần:

```text
jcmd <pid> JFR.start name=resource-leak settings=profile
jcmd <pid> JFR.dump name=resource-leak filename=resource-leak.jfr
```

Cú pháp và option phụ thuộc JDK. Cần kiểm tra `jcmd <pid> help JFR.start` trên runtime cụ thể. Đảm bảo tài khoản có quyền attach và thư mục output đủ dung lượng, được bảo vệ phù hợp.

### 9.3. Phân tích JFR

Trong JDK Mission Control hoặc công cụ đọc JFR tương thích:

1. Chọn đúng khoảng thời gian test, fault và recovery.
2. Kiểm tra thread park, monitor contention và socket/file I/O duration.
3. So sánh allocation rate, GC và object lifetime giữa baseline và soak window.
4. Tìm stack trace lặp lại ở nơi mở resource hoặc chờ pool.
5. Đối chiếu timestamp với metric active/idle/pending của pool.
6. Kiểm tra liệu thread có tiếp tục giữ resource sau khi request timeout/cancel hay không.

JFR ghi hoạt động quan sát được, không tự động kết luận object nào là leak. Cần đối chiếu code path, ownership và trạng thái cuối của operation.

### 9.4. JFR và custom event

Ứng dụng có thể phát custom JFR event cho các mốc như resource acquired, resource released, operation ID hoặc thời gian giữ connection. Tránh đưa dữ liệu nhạy cảm hoặc ID có cardinality cao vào event mà không có policy.

Một event đo thời gian giữ connection có thể ghi resource type, operation class và duration; khi tương quan với pool metrics, nó giúp xác định đường code giữ connection lâu.

## 10. Heap dump: tìm object còn được giữ

Heap dump là ảnh chụp object graph trong heap tại một thời điểm. Nó hữu ích khi nghi ngờ object, wrapper, buffer hoặc collection vẫn được tham chiếu sau khi công việc đã kết thúc.

### 10.1. Tạo heap dump

Ví dụ lệnh với `jcmd`:

```text
jcmd <pid> GC.heap_dump /secure/path/heap-after-soak.hprof
```

Tên lệnh và option có thể khác theo JDK. Heap dump có thể lớn, gây I/O đáng kể và trong một số cấu hình có thể làm ứng dụng tạm dừng. Chỉ chụp trong môi trường và thời điểm đã đánh giá tác động; bảo vệ file vì heap có thể chứa token, dữ liệu người dùng hoặc nội dung nhạy cảm.

### 10.2. Phân tích bằng dominator tree và path to GC roots

Trong Eclipse Memory Analyzer hoặc công cụ tương đương:

- Xem histogram để biết class nào chiếm nhiều instance/bytes.
- Dùng dominator tree để tìm object giữ lượng object lớn.
- Xem retained heap để hiểu lượng bộ nhớ sẽ được giải phóng nếu object đó không còn được giữ.
- Dùng path to GC roots để tìm tham chiếu khiến object sống.
- So sánh hai heap dump ở cùng trạng thái tải/idle để tìm tăng trưởng qua thời gian.

Ví dụ, một collection static giữ nhiều response wrapper hoặc buffer có thể chỉ ra cache/list không được dọn. Một heap dump không nhất thiết cho thấy file descriptor hoặc socket native nào đang mở; cần kết hợp OS metrics và JFR.

### 10.3. Heap dump không phải bằng chứng duy nhất

Một `Connection` wrapper còn trong heap không tự động chứng minh physical connection bị leak; pool có thể giữ object để tái sử dụng. Ngược lại, native resource có thể bị leak dù object Java đã mất tham chiếu hoặc heap ổn định.

Hãy liên kết heap object với pool metric, native memory, file descriptor, JFR event và code path đóng resource.

## 11. Thread dump: tìm thread giữ hoặc chờ tài nguyên

Thread dump mô tả trạng thái thread và stack trace tại thời điểm chụp. Nó giúp nhận diện thread chờ pool, chờ lock, mắc kẹt trong I/O hoặc không phản hồi interruption.

### 11.1. Chụp thread dump

```text
jcmd <pid> Thread.print -l
```

`-l` có thể yêu cầu thông tin lock bổ sung tùy JDK. Có thể chụp nhiều lần cách nhau vài giây để so sánh. Tránh kết luận từ một dump duy nhất nếu không có bối cảnh tải và metric.

### 11.2. Mẫu dấu hiệu

- Nhiều thread ở stack `getConnection()` hoặc phương thức acquire pool: có thể pool cạn hoặc connection bị giữ lâu.
- Nhiều thread chờ cùng monitor: có thể lock contention hoặc deadlock.
- Thread ở `SocketInputStream.read` hoặc tương đương: có thể đang chờ network; kiểm tra deadline và cancellation.
- Worker vẫn chạy sau khi caller timeout: cần xác minh công việc có được thiết kế chạy nền hay cancellation không được truyền.
- Nhiều thread cùng stack và không tiến triển qua các dump: có thể bị block kéo dài.

Tên method cụ thể phụ thuộc driver, HTTP client và JDK. Hãy đọc stack từ frame ứng dụng xuống frame thư viện để tìm nơi resource được acquire và nơi đáng lẽ phải release.

### 11.3. Thread dump không chỉ ra trực tiếp owner của mọi resource

Thread dump không phải danh sách đầy đủ socket, connection hoặc file handle. Một connection có thể đang bị giữ trong object nhưng thread đã kết thúc; một resource có thể được chia sẻ giữa nhiều thread. Dùng thread dump để hiểu trạng thái thực thi, rồi đối chiếu với heap dump, JFR và metric resource.

## 12. Kết hợp JFR, heap dump và thread dump

Ba loại bằng chứng bổ sung cho nhau:

| Bằng chứng | Câu hỏi chính | Giới hạn |
|---|---|---|
| JFR | Khi nào thread/I/O/allocation/GC xảy ra? | Chỉ ghi event được bật; không tự chứng minh resource bị leak |
| Heap dump | Object nào đang được giữ và giữ bởi tham chiếu nào? | Không thể hiện đầy đủ native resource/OS handle |
| Thread dump | Thread đang chạy, chờ hoặc block ở đâu? | Là snapshot; không liệt kê mọi resource và không tự xác định leak |
| Pool/OS metrics | Có bao nhiêu connection/socket/descriptor đang mở hoặc chờ? | Cho biết mức và xu hướng nhưng không luôn chỉ ra code owner |
| Application logs/traces | Operation nào mở, dùng hoặc timeout trước khi leak biểu hiện? | Chỉ hữu ích nếu ID và mốc thời gian được liên kết |

### 12.1. Quy trình điều tra

1. Xác nhận xu hướng resource tăng bằng metric qua nhiều chu kỳ.
2. Ghi mốc workload, operation, fault và giai đoạn idle.
3. Thu JFR trong lúc triệu chứng xuất hiện.
4. Chụp thread dump để xác định thread đang giữ/chờ tài nguyên.
5. Chụp heap dump nếu nghi object retention hoặc wrapper không được giải phóng.
6. Đối chiếu stack, path to GC roots, resource ID và code path.
7. Sửa ownership/close path và chạy lại cùng workload.
8. So sánh baseline, peak, post-idle và xu hướng sau sửa.

### 12.2. Timeline minh họa

```mermaid
flowchart LR
    A[Baseline metrics] --> B[Run workload]
    B --> C[Resource count rises]
    C --> D[Capture JFR]
    D --> E[Capture thread dump]
    E --> F[Capture heap dump if needed]
    F --> G[Correlate with operation IDs and code]
    G --> H[Fix close/ownership path]
    H --> I[Repeat soak and verify recovery]
```

Thu thập dump cần cân nhắc tác động đến hệ thống. Trong production, ưu tiên recording và diagnostic có overhead thấp đã được phê duyệt; heap dump thường cần đánh giá riêng về pause, dung lượng và dữ liệu nhạy cảm.

## 13. Thiết kế test để phát hiện tài nguyên không được đóng

Test cần đi qua cả đường bình thường lẫn đường lỗi. Chỉ kiểm tra happy path thường bỏ sót leak ở exception, cancellation và early return.

### 13.1. Test đóng tài nguyên khi thành công

- Mở stream/connection, thực hiện công việc, xác minh `close()` được gọi hoặc resource trở lại pool.
- Kiểm tra active connection giảm sau khi request hoàn tất.
- Xác minh response body được đóng sau khi đọc hết.
- Kiểm tra file handle được giải phóng sau khi đọc/ghi.

### 13.2. Test đóng tài nguyên khi lỗi

Inject exception tại các điểm:

- Sau khi acquire connection nhưng trước query.
- Khi execute query hoặc đọc `ResultSet`.
- Khi parse stream hoặc deserialize response.
- Khi ghi file bị lỗi giữa chừng.
- Khi dependency timeout hoặc socket reset.
- Khi callback hoặc async task ném exception.

Sau mỗi trường hợp, xác minh resource được đóng/trả về pool và exception gốc vẫn được giữ để điều tra.

### 13.3. Test cancellation và timeout

1. Bắt đầu request giữ stream hoặc connection trong một thao tác có thể điều khiển.
2. Kích hoạt timeout/cancellation tại caller.
3. Kiểm tra tín hiệu hủy có đến worker và dependency không.
4. Xác minh response body, connection, statement và transaction được giải phóng.
5. Kiểm tra không còn worker chạy vô hạn sau khi operation kết thúc.

Không coi việc client ngừng chờ là bằng chứng server đã đóng resource.

### 13.4. Test lặp và soak

Chạy cùng workload trong nhiều chu kỳ:

- Mở và đóng connection theo tần suất ổn định.
- Đọc stream lớn và stream bị ngắt giữa chừng.
- Gọi dependency với tỷ lệ lỗi được kiểm soát.
- Tăng concurrency đến mức pool phải chịu tải nhưng không vượt policy.
- Dừng tải, chờ drain rồi đo resource count.

Quan sát xu hướng active/idle connection, pending borrower, file descriptor, socket, thread, heap sau GC và native memory. Leak thường thể hiện bằng baseline tăng dần qua các chu kỳ.

### 13.5. Test giới hạn pool

Đặt pool size nhỏ trong môi trường test để làm lộ thao tác không đóng nhanh hơn. Gửi số request đồng thời lớn hơn pool size, sau đó xác minh:

- Request được chờ hoặc từ chối theo policy.
- Khi operation kết thúc, connection trở lại pool.
- Pending borrower giảm về 0 sau khi tải dừng.
- Không có connection bị giữ do exception hoặc timeout.
- Goodput và latency trở về vùng baseline.

Không dùng pool size nhỏ làm bằng chứng duy nhất. Nó giúp tái hiện lỗi, nhưng vẫn cần kiểm tra với cấu hình gần thực tế.

## 14. Đọc kết quả qua metric reliability

Resource leak có thể chưa gây lỗi ngay nhưng làm giảm capacity hữu ích theo thời gian.

Theo dõi đồng thời:

- Goodput và logical operation completion rate.
- Request rate, retry amplification và timeout rate.
- p95/p99 latency.
- Active/idle/pending connection và acquire wait.
- Queue depth, worker utilization và thread count.
- File descriptor, socket và native/direct memory.
- Heap sau GC, allocation rate và GC pause.
- Error như pool exhaustion, too many open files hoặc rejected execution.

Một biểu hiện thường gặp là active connection tăng dần, pending borrower tăng, acquire wait kéo dài, sau đó request timeout và goodput giảm. CPU có thể vẫn thấp vì thread chủ yếu chờ resource. Nếu chỉ theo dõi CPU, nhóm có thể bỏ lỡ lỗi.

### 14.1. Kiểm tra phục hồi sau khi tải dừng

Sau khi dừng workload:

- Request đang chạy hoàn tất hoặc được hủy theo policy.
- Active connection giảm về vùng bình thường.
- Pending borrower trở về 0.
- File descriptor/socket được giải phóng.
- Thread/executor không tăng liên tục.
- Queue backlog được drain.
- Goodput và latency trở lại baseline.

Pool có thể giữ một số idle connection theo cấu hình; không yêu cầu số connection mở phải về 0. So sánh với min-idle, max-idle và policy của pool thay vì một con số tuyệt đối.

## 15. Ví dụ điều tra: connection pool cạn sau soak test

Giả sử Order Service chạy ổn định trong 20 phút đầu. Sau 90 phút, p99 latency tăng, request timeout xuất hiện và pool báo nhiều borrower đang chờ.

### 15.1. Quan sát ban đầu

| Chỉ số | Baseline | Sau 90 phút |
|---|---:|---:|
| Offered load | 120 op/s | 120 op/s |
| Goodput | 118 op/s | 72 op/s |
| Active DB connections | 8 | 40 (max) |
| Idle DB connections | 32 | 0 |
| Pending borrowers | 0 | 27 |
| p99 latency | 180 ms | 4.8 s |

Các số liệu là ví dụ minh họa. Vì offered load giữ nguyên nhưng active connection tăng đến max và goodput giảm, nhóm nghi ngờ connection bị giữ lâu hoặc không được trả lại.

### 15.2. Thu thập bằng chứng

1. Ghi JFR trong cửa sổ pool bắt đầu cạn để xem socket I/O, thread park, allocation và exception.
2. Chụp nhiều thread dump để tìm thread đang ở query, chờ connection hoặc chờ network.
3. Nếu heap retention đáng ngờ, chụp heap dump trên instance test và xem object giữ `Connection` wrapper hoặc statement.
4. Liên kết stack với trace/operation ID để xác định endpoint và nhánh code.
5. Kiểm tra log xem exception có xảy ra sau `getConnection()` nhưng trước khi `close()` hay không.

### 15.3. Nguyên nhân ví dụ

Một nhánh xử lý lỗi gọi dependency bên ngoài khi đang giữ connection. Khi dependency timeout, code trả về sớm mà không đóng connection do cleanup nằm ở nhánh thành công. Mỗi lỗi giữ lại một connection; sau đủ request, pool cạn.

### 15.4. Xác minh sau sửa

Đưa query và dependency call về đúng phạm vi transaction, dùng try-with-resources và bảo đảm exception path cũng đóng connection. Chạy lại cùng workload và fault profile. Kết quả cần cho thấy active connection dao động trong vùng dự kiến, pending borrower không tăng theo thời gian, goodput ổn định và sau khi tải dừng pool trở về trạng thái bình thường.

## 16. Checklist kỹ thuật cho code review

- [ ] Mỗi resource có owner và contract đóng rõ ràng.
- [ ] `Connection`, `Statement`, `ResultSet` được quản lý bằng try-with-resources hoặc cơ chế tương đương.
- [ ] Stream/response body được đóng cả khi đọc một phần, parse lỗi hoặc callback thất bại.
- [ ] Resource truyền vào từ caller không bị đóng nhầm.
- [ ] Resource dùng chung do framework/pool quản lý không bị đóng ở sai scope.
- [ ] Async task có quy tắc chuyển quyền sở hữu và cleanup khi cancellation.
- [ ] Transaction không giữ connection qua I/O chậm không cần thiết.
- [ ] Executor/thread có shutdown lifecycle và deadline.
- [ ] Lỗi `close()` không bị nuốt nếu ảnh hưởng đến reliability.
- [ ] Timeout và exception path không bỏ qua cleanup.
- [ ] Direct/native resource có metric và quy trình giải phóng tương ứng.

## 17. Checklist cho reliability test và điều tra

- [ ] Đã lưu baseline của pool, thread, descriptor, socket, heap và native memory.
- [ ] Workload có cả happy path, exception, timeout, cancellation và partial read.
- [ ] Đã chạy nhiều chu kỳ tải và giai đoạn idle để phát hiện baseline tăng dần.
- [ ] Đã thử với pool limit trong môi trường cô lập.
- [ ] Đã theo dõi active/idle/pending connection và acquire wait time.
- [ ] Đã thu JFR trong cửa sổ có triệu chứng và ghi JDK/settings.
- [ ] Đã chụp thread dump khi pool hoặc worker bị block.
- [ ] Đã chụp heap dump khi cần điều tra object retention và bảo vệ file dump.
- [ ] Đã đối chiếu JFR, heap dump, thread dump với metric và operation ID.
- [ ] Đã xác minh resource trở về vùng baseline sau khi workload dừng.
- [ ] Goodput, latency và queue recovery đạt tiêu chí sau sửa.
- [ ] Đã lưu artifact, timeline, nguyên nhân và kết quả kiểm thử theo Run ID.

## 18. Những sai lầm thường gặp

- **Dựa vào garbage collection để đóng tài nguyên:** thời điểm GC không xác định và không thay thế `close()`.
- **Quên `close()` trên connection pool:** logical connection không được trả lại pool.
- **Đóng resource dùng chung:** làm hỏng client, datasource hoặc executor do framework quản lý.
- **Chỉ kiểm tra happy path:** bỏ sót leak khi exception, timeout hoặc cancellation.
- **Đọc response một phần rồi bỏ stream:** connection hoặc body resource không được giải phóng đúng.
- **Giữ connection khi gọi HTTP dependency:** transaction và pool bị chiếm trong lúc chờ network.
- **Chỉ nhìn heap:** bỏ qua native memory, descriptor, socket và pool state.
- **Coi một thread dump là kết luận:** dump chỉ là snapshot; cần so sánh và tương quan metric.
- **Chụp heap dump không đánh giá tác động:** có thể gây pause, I/O lớn và lộ dữ liệu nhạy cảm.
- **Không đo sau khi tải dừng:** không phân biệt pool bình thường với resource leak tích lũy.
- **Đếm pool idle như leak:** pool có thể giữ idle connection theo cấu hình để tái sử dụng.
- **Không lưu JDK/settings và timestamp:** bằng chứng khó tái lập hoặc so sánh.

Tài nguyên được đóng đúng khi vòng đời của nó kết thúc ở mọi đường đi: thành công, exception, timeout và cancellation. Theo dõi pool/OS metrics qua nhiều chu kỳ, rồi dùng JFR để hiểu hoạt động theo thời gian, heap dump để tìm object bị giữ và thread dump để xác định nơi thread đang chờ hoặc giữ tài nguyên. Kết hợp các bằng chứng này với goodput, latency và kiểm tra sau idle giúp phát hiện leak trước khi nó biến thành pool exhaustion hoặc sự cố độ tin cậy.
