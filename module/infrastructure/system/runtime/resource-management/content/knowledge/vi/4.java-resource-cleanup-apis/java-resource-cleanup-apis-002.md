# Quản lý nhiều tài nguyên bằng try-with-resources

## Vì sao cần quản lý nhiều tài nguyên theo một scope?

Một thao tác runtime thường cần nhiều tài nguyên cùng lúc. Khi đọc và chuyển một file, ứng dụng có thể mở input stream, output stream và buffer. Khi truy vấn cơ sở dữ liệu, ứng dụng có thể giữ connection, prepared statement và result set. Khi gọi dịch vụ HTTP, ứng dụng có thể giữ response body, stream giải mã và file đích.

Mỗi tài nguyên đều cần được kết thúc đúng lúc. Nếu quên đóng một stream hoặc connection, file descriptor và socket có thể bị giữ lại; connection pool có thể cạn; buffer native có thể tiếp tục chiếm bộ nhớ; các tác vụ khác phải chờ dù phần xử lý chính đã hoàn tất. Vấn đề trở nên khó hơn khi trong cùng một thao tác có nhiều tài nguyên phụ thuộc lẫn nhau và một bước khởi tạo hoặc xử lý có thể ném exception.

Java cung cấp **try-with-resources** để gắn vòng đời của nhiều tài nguyên vào một khối lệnh. Các tài nguyên được khai báo trong phần resource specification sẽ tự động được đóng khi khối `try` kết thúc, kể cả khi có exception hoặc `return`. Cơ chế này giúp thể hiện ownership ngay tại nơi sử dụng và bảo đảm thứ tự đóng theo nguyên tắc ngược với thứ tự khởi tạo.

Trong quản lý tài nguyên runtime, try-with-resources là công cụ quan trọng để quản lý file, stream, socket, JDBC resource và các handle triển khai `AutoCloseable`. Nó hỗ trợ thu hồi xác định theo scope; việc đặt giới hạn tải, timeout, pool size và quản lý tài nguyên bất đồng bộ vẫn cần được thiết kế riêng.

## 1. Điều kiện để một tài nguyên dùng được với try-with-resources

Tài nguyên phải triển khai interface `java.lang.AutoCloseable`. Interface này định nghĩa phương thức `close()`:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

`java.io.Closeable` kế thừa `AutoCloseable` và thu hẹp kiểu exception của `close()` thành `IOException`. Nhiều API Java phổ biến đã triển khai một trong hai interface này, chẳng hạn:

| Nhóm | Ví dụ |
|---|---|
| File và stream | `InputStream`, `OutputStream`, `Reader`, `Writer`, `BufferedReader` |
| NIO | `FileChannel`, `DirectoryStream`, các stream I/O được tạo bởi `Files.lines()`, `Files.list()` và `Files.walk()` |
| Mạng | `Socket`, `ServerSocket`, `SocketChannel` |
| JDBC | `Connection`, `Statement`, `PreparedStatement`, `ResultSet` |
| Tài nguyên tùy chỉnh | Class tự triển khai `AutoCloseable` để giải phóng handle hoặc trả lease về pool |

Không phải mọi object cần cleanup đều triển khai `AutoCloseable`. Ví dụ, `Lock`, `Semaphore`, một số API native và một số handle của thư viện bên thứ ba yêu cầu thao tác `unlock()`, `release()` hoặc API riêng. Với các tài nguyên này, dùng `try/finally` hoặc tạo wrapper `AutoCloseable` có hợp đồng rõ ràng.

### 1.1. Hợp đồng của `close()`

`close()` là điểm kết thúc quyền sử dụng tài nguyên. Ý nghĩa cụ thể tùy API:

- Đóng file stream thường đóng file descriptor bên dưới.
- Đóng socket kết thúc hoặc giải phóng socket theo trạng thái giao thức.
- Đóng JDBC connection lease do connection pool cấp thường trả lease về pool; nó không nhất thiết đóng physical connection ngay lập tức.
- Đóng `Files.lines(path)` hoặc `Files.walk(path)` giải phóng tài nguyên I/O mà stream đang giữ.
- Đóng wrapper stream thường đóng cả stream bên dưới nếu wrapper được thiết kế theo quy tắc đóng dây chuyền.

Không nên giả định mọi `close()` đều giống nhau. Cần đọc hợp đồng API để biết thao tác đó đóng tài nguyên vật lý, trả lease về pool hay chỉ giải phóng một lớp wrapper.

Vì `AutoCloseable.close()` khai báo `throws Exception`, compiler có thể yêu cầu method gọi try-with-resources phải bắt hoặc khai báo exception phát sinh từ cả khởi tạo, phần thân và đóng tài nguyên. Nhiều kiểu cụ thể như `Closeable` chỉ ném `IOException`, nhưng vẫn cần xử lý lỗi đóng theo hợp đồng của kiểu thực tế.

## 2. Cú pháp và quy tắc hoạt động

Cú pháp cơ bản:

```java
try (ResourceType resource = acquireResource()) {
    use(resource);
}
```

Có thể khai báo nhiều tài nguyên trong cùng phần resource specification, ngăn cách bằng dấu chấm phẩy:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Các quy tắc quan trọng:

1. Tài nguyên được khởi tạo theo thứ tự từ trái sang phải.
2. Khi khối `try` kết thúc, tài nguyên được đóng theo thứ tự ngược lại, từ phải sang trái.
3. Nếu khởi tạo một tài nguyên thất bại, các tài nguyên đã khởi tạo thành công trước đó vẫn được đóng.
4. Tài nguyên được đóng khi khối kết thúc bình thường, do `return`, `break`, `continue` hoặc do exception.
5. Nếu phần thân ném exception và `close()` cũng ném exception, exception từ phần thân được giữ làm exception chính; lỗi khi đóng được gắn vào danh sách suppressed exceptions.
6. Nếu phần thân không ném exception nhưng một hoặc nhiều lần `close()` thất bại, lỗi đóng đầu tiên theo thứ tự thực thi đóng được ném ra; các lỗi đóng tiếp theo được suppressed.

Nếu phần thân đã tính được giá trị để `return` nhưng một lần `close()` thất bại, exception từ cleanup sẽ được truyền ra ngoài thay cho giá trị trả về. Vì vậy, caller cần xử lý cả lỗi trong thao tác chính lẫn lỗi khi kết thúc tài nguyên.

Trong cấu trúc `try` có thêm `catch` và `finally`, việc đóng resource hoàn tất trước khi control đi vào `catch` tương ứng; khối `finally` chạy sau phần `try`/`catch`. Do đó, code trong `catch` có thể xử lý lỗi đóng, còn code trong `finally` không nên giả định resource vẫn mở.

Sơ đồ vòng đời:

```mermaid
flowchart TD
    A[Bắt đầu try] --> B[Khởi tạo resource 1]
    B --> C[Khởi tạo resource 2]
    C --> D[Khởi tạo resource tiếp theo]
    D --> E[Chạy phần thân try]
    E --> F[Đóng resource cuối cùng]
    F --> G[Đóng resource theo thứ tự ngược]
    G --> H[Chuyển tới catch/finally hoặc tiếp tục sau try]
    C -. Khởi tạo thất bại .-> G
    D -. Khởi tạo thất bại .-> G
    E -. Exception / return .-> F
```

Sơ đồ biểu diễn ý tưởng chung: chỉ những resource đã khởi tạo thành công mới cần đóng. Nếu bước khởi tạo resource thứ ba thất bại, resource thứ nhất và thứ hai vẫn được đóng theo thứ tự ngược.

### 2.1. Thứ tự khởi tạo và đóng

Ví dụ có ba tài nguyên A, B và C:

```java
try (Resource a = openA();
     Resource b = openB();
     Resource c = openC()) {
    use(a, b, c);
}
```

Thứ tự là:

| Giai đoạn | Thứ tự |
|---|---|
| Khởi tạo | `openA()` → `openB()` → `openC()` |
| Sử dụng | `use(a, b, c)` |
| Đóng | `c.close()` → `b.close()` → `a.close()` |

Thứ tự đóng ngược giúp xử lý đúng quan hệ phụ thuộc thường gặp: C được tạo dựa trên B, B được tạo dựa trên A; do đó C kết thúc trước B và A. Nếu resource C phụ thuộc resource B, không đóng B trước khi C hoàn tất.

### 2.2. Resource được khai báo trong try có scope giới hạn

Biến khai báo trong phần resource specification chỉ dùng được trong phần thân `try` tương ứng. Sau khi khối kết thúc, tài nguyên đã được đóng và biến không còn nằm trong scope.

```java
try (var reader = Files.newBufferedReader(path)) {
    String line = reader.readLine();
    process(line);
}
// reader đã được đóng và không dùng được ở đây.
```

Không trả resource đã đóng ra ngoài khối. Nếu caller cần tiếp tục sử dụng, ownership phải được chuyển giao và việc đóng phải thuộc scope của caller.

## 3. Quản lý nhiều tài nguyên trong cùng một khối

### 3.1. Sao chép dữ liệu giữa hai file

Một thao tác sao chép cần input stream và output stream. Cả hai đều phải đóng dù đọc, ghi hoặc flush thất bại.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copy(Path source, Path target) throws java.io.IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {
        input.transferTo(output);
    }
}
```

Input được mở trước, output được mở sau; khi kết thúc, output được đóng trước input. Điều này phù hợp vì output là tài nguyên được khởi tạo sau và có thể cần hoàn tất thao tác ghi trước khi input kết thúc. Nếu không tạo được output, input đã mở vẫn được đóng tự động.

`transferTo()` có từ Java 9. Với phiên bản Java cũ hơn, có thể đọc/ghi theo buffer trong vòng lặp, nhưng vẫn giữ nguyên cấu trúc try-with-resources.

### 3.2. JDBC: connection, statement và result set

Một truy vấn JDBC thường có quan hệ phụ thuộc: `PreparedStatement` được tạo từ `Connection`; `ResultSet` được tạo từ `PreparedStatement`. Có thể khai báo cả ba trong cùng một try-with-resources:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

String findStatus(DataSource dataSource, long jobId) throws java.sql.SQLException {
    String sql = "select status from jobs where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, jobId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
            return null;
        }
    }
}
```

`ResultSet` đóng trước, sau đó `PreparedStatement`, cuối cùng là `Connection`. Cấu trúc lồng nhau thể hiện rõ result set chỉ sống trong lúc đọc kết quả; statement sống trong lúc truy vấn; connection sống trong toàn bộ thao tác database.

Nếu `DataSource` dùng connection pool, `connection.close()` thường trả lease về pool. Vì vậy, code ứng dụng phải gọi `close()` ngay cả khi query ném exception. Không giữ connection trong thời gian xử lý CPU lâu hoặc gọi HTTP nếu không cần thiết, vì connection lease bị giữ lâu làm giảm năng lực phục vụ của pool.

### 3.3. Đọc stream do Files trả về

Một số phương thức của `Files` trả về `Stream` có liên kết với tài nguyên I/O. Những stream này phải được đóng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<String> findLargeLines(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines = Files.lines(path)) {
        return lines
                .filter(line -> line.length() > 200)
                .collect(java.util.stream.Collectors.toList());
    }
}
```

`Files.lines()`, `Files.list()` và `Files.walk()` có thể giữ file descriptor hoặc directory handle cho đến khi stream được đóng. Việc terminal operation hoàn tất không nên được xem là thay thế cho `close()`; hãy quản lý các stream I/O bằng try-with-resources.

Không phải mọi Java Stream đều sở hữu tài nguyên ngoài heap. Stream từ collection thường không giữ file/socket. Tuy nhiên, nếu API stream có hợp đồng `close()` hoặc được tạo từ nguồn I/O, hãy đóng theo hợp đồng của nguồn.

## 4. Tài nguyên phụ thuộc nhau và thứ tự đóng

### 4.1. Dùng một resource specification khi quan hệ rõ ràng

Khi các tài nguyên độc lập về mặt khởi tạo hoặc có thể khai báo tuần tự trong cùng scope, một khối try-with-resources giúp code ngắn và thứ tự đóng dễ thấy.

Ví dụ, mở reader và writer:

```java
try (var reader = Files.newBufferedReader(source);
     var writer = Files.newBufferedWriter(target)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
```

Writer được đóng trước reader. Nếu writer phụ thuộc vào reader trong quá trình xử lý, việc đóng writer trước thường vẫn hợp lý vì phần ghi phải kết thúc trước khi reader bị đóng.

### 4.2. Dùng try lồng nhau khi scope khác nhau

Không phải mọi resource đều có cùng thời gian sống. Nếu một resource ngoài cần sống lâu hơn resource bên trong, có thể dùng try lồng nhau:

```java
try (var connection = dataSource.getConnection()) {
    configureSession(connection);

    try (var statement = connection.prepareStatement(SQL);
         var result = statement.executeQuery()) {
        consume(result);
    }

    recordAudit(connection);
}
```

Trong ví dụ này, statement và result set chỉ cần trong phạm vi truy vấn. Connection còn được dùng để ghi audit sau truy vấn, nên scope của connection bao trùm scope bên trong.

### 4.3. Khởi tạo resource sau phụ thuộc trước

Nếu resource B cần resource A để khởi tạo, A phải được tạo trước B. Khi đóng, B được đóng trước A.

```java
try (var socket = new java.net.Socket(host, port)) {
    var input = socket.getInputStream();
    var output = socket.getOutputStream();
    exchange(input, output);
}
```

Socket là resource duy nhất trong specification; các stream được dùng trong scope của socket. `Socket.close()` kết thúc socket và giải phóng các stream gắn với nó. Cách này tránh đóng cùng một tài nguyên nền qua nhiều handle. Nếu một API khác yêu cầu đóng riêng stream, hãy theo đúng hợp đồng của API đó.

Một nguyên tắc review quan trọng là không đóng trùng cùng một tài nguyên vật lý qua nhiều wrapper hoặc alias. Nếu wrapper ngoài đã chịu trách nhiệm đóng delegate, chỉ quản lý wrapper ngoài cùng trong resource specification.

## 5. Điều gì xảy ra khi khởi tạo hoặc xử lý thất bại?

### 5.1. Khởi tạo resource thứ hai thất bại

Giả sử resource A đã mở thành công nhưng resource B không mở được:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Nếu `newOutputStream(target)` ném `IOException`, phần thân `try` không chạy. Java vẫn gọi `input.close()` để giải phóng input đã mở. Không cần viết thêm `finally` để đóng input.

Điều này rất quan trọng khi mở nhiều resource theo chuỗi: mỗi lần khởi tạo thành công được ghi nhận và tự động cleanup nếu một lần khởi tạo sau đó thất bại.

### 5.2. Exception trong phần thân và exception khi đóng

Khi phần thân ném exception, Java vẫn đóng toàn bộ resource theo thứ tự ngược. Nếu một hoặc nhiều `close()` cũng ném exception, exception ban đầu vẫn là exception chính. Các lỗi khi đóng được gắn vào bằng cơ chế *suppressed exception*.

Ví dụ minh họa:

```java
final class DemoResource implements AutoCloseable {
    private final String name;

    DemoResource(String name) {
        this.name = name;
    }

    void use() throws java.io.IOException {
        throw new java.io.IOException("Lỗi khi dùng " + name);
    }

    @Override
    public void close() throws java.io.IOException {
        throw new java.io.IOException("Lỗi khi đóng " + name);
    }
}

try (var first = new DemoResource("A");
     var second = new DemoResource("B")) {
    first.use();
} catch (Exception e) {
    System.out.println("Exception chính: " + e.getMessage());
    for (Throwable suppressed : e.getSuppressed()) {
        System.out.println("Exception khi cleanup: " + suppressed.getMessage());
    }
}
```

Trong ví dụ này, phần thân ném lỗi khi dùng A. Khi thoát khối, B được đóng trước A; cả hai lần đóng đều thất bại. Lỗi khi dùng A là exception chính; hai lỗi đóng được truy cập qua `getSuppressed()` theo thứ tự phát sinh.

Không nên chỉ log `e.getMessage()` rồi bỏ qua stack trace hoặc suppressed exceptions. Nếu lỗi đóng là dấu hiệu file system, socket hoặc pool gặp sự cố, thông tin đó có thể rất quan trọng để tìm nguyên nhân.

### 5.3. Không có exception trong phần thân nhưng close thất bại

Nếu phần thân chạy thành công nhưng `close()` ném exception, exception đóng sẽ được truyền ra ngoài khối try. Với nhiều resource, resource được đóng cuối cùng theo thứ tự thực thi đóng sẽ là nơi tạo exception chính đầu tiên; lỗi từ những lần đóng tiếp theo được thêm vào suppressed exceptions.

Do đó, try-with-resources không làm cho lỗi cleanup biến mất. Nó bảo đảm mọi lần đóng đều được thử và giữ lại thông tin lỗi một cách có cấu trúc.

### 5.4. So sánh với try/finally thủ công

Code thủ công dễ mắc lỗi khi cả phần thân và `close()` cùng ném exception:

```java
Resource resource = open();
try {
    use(resource);
} finally {
    resource.close();
}
```

Nếu `use()` ném exception và `close()` cũng ném exception, exception từ `close()` có thể che mất lỗi ban đầu. Khi có nhiều resource, code còn phải lồng `try/finally` và tự bảo đảm đóng theo thứ tự ngược.

Try-with-resources xử lý các trường hợp này tự động và giữ lỗi đóng dưới dạng suppressed exception. Chỉ dùng `try/finally` thủ công khi tài nguyên không triển khai `AutoCloseable` hoặc cần một giao thức cleanup đặc thù; khi đó phải bảo toàn exception gốc và tránh bỏ sót resource.

## 6. Tái sử dụng biến resource và khác biệt phiên bản Java

Từ Java 7, có thể khai báo biến mới trong phần resource specification. Từ Java 9, có thể dùng một biến đã được khai báo bên ngoài nếu biến đó là `final` hoặc *effectively final*:

```java
java.io.BufferedReader reader = Files.newBufferedReader(path);
try (reader) {
    process(reader);
}
```

Java 9 cho phép tham chiếu biến resource hiện có mà không cần khai báo lại tên biến. Sau khi khối kết thúc, reader vẫn là biến trong scope bên ngoài nhưng tài nguyên đã đóng; không tiếp tục dùng nó.

`var` chỉ được hỗ trợ từ Java 10 cho biến cục bộ có kiểu suy luận. Ví dụ `try (var input = ...)` cần Java 10 trở lên. Nếu dự án chạy Java 8 hoặc Java 9, khai báo kiểu tường minh. Hãy chọn cú pháp theo phiên bản JDK mà dự án biên dịch và chạy. `Stream.toList()` chỉ có từ Java 16; ví dụ dùng `Collectors.toList()` ở trên tương thích với Java 8 trở lên.

Không thể dùng một biến đã bị gán lại trong phần resource specification kiểu Java 9, vì biến phải là final hoặc effectively final. Điều này giúp Java xác định ổn định handle nào cần đóng.

## 7. Tự triển khai AutoCloseable cho tài nguyên riêng

Khi ứng dụng quản lý một nhóm resource liên quan, có thể tạo một class triển khai `AutoCloseable` để gom ownership vào một đối tượng. Ví dụ, một component mở file tạm và cung cấp writer:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class TemporaryReport implements AutoCloseable {
    private final BufferedWriter writer;
    private boolean closed;

    TemporaryReport(Path path) throws IOException {
        this.writer = Files.newBufferedWriter(path);
    }

    void writeLine(String line) throws IOException {
        if (closed) {
            throw new IllegalStateException("Report đã đóng");
        }
        writer.write(line);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        writer.close();
    }
}
```

Caller có thể dùng:

```java
try (var report = new TemporaryReport(java.nio.file.Paths.get("report.tmp"))) {
    report.writeLine("runtime resource summary");
    report.writeLine("all resources released");
}
```

Class `TemporaryReport` sở hữu writer và chịu trách nhiệm đóng writer. Caller chỉ sở hữu `TemporaryReport` trong scope. Không cần khai báo đồng thời cả `TemporaryReport` và `report.writer` trong cùng try-with-resources, vì khi đóng report, writer đã được đóng theo ownership của wrapper.

Ví dụ này minh họa idempotent close trong một luồng sử dụng. Nếu cùng một instance có thể được đóng đồng thời từ nhiều thread, trường `closed` cần được bảo vệ bằng đồng bộ hóa hoặc cơ chế atomic phù hợp. Không tự ý thêm thread-safety nếu API không yêu cầu, nhưng phải nêu rõ hợp đồng sử dụng.

### 7.1. Quy tắc khi viết `close()`

- Đóng các resource nội bộ theo thứ tự ngược với thứ tự tạo.
- Cố gắng cleanup các resource còn lại ngay cả khi một lần đóng thất bại.
- Không che mất exception gốc nếu cleanup được gọi trong một luồng xử lý lỗi.
- Quy định rõ `close()` có thể gọi nhiều lần hay chỉ một lần.
- Không để object tiếp tục cung cấp handle sau khi đã đóng.
- Nếu cleanup có thể block, cần cân nhắc timeout hoặc một API shutdown riêng phù hợp.

Nếu class sở hữu nhiều resource, cách đơn giản là để chính class dùng try-with-resources nội bộ trong `close()` hoặc tạo một cấu trúc đóng tuần tự có xử lý lỗi. Tránh viết vòng lặp đóng resource mà dừng ngay ở lỗi đầu tiên khiến các resource còn lại bị rò rỉ.

## 8. Resource không hỗ trợ AutoCloseable

Một số tài nguyên có API acquire/release nhưng không triển khai `AutoCloseable`. Ví dụ `Lock` cần `unlock()` và `Semaphore` cần `release()`. Dùng `finally` để bảo đảm hành động kết thúc:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Với semaphore:

```java
permits.acquire();
try {
    performLimitedWork();
} finally {
    permits.release();
}
```

Nếu muốn dùng try-with-resources, có thể tạo wrapper biểu diễn permit lease:

```java
final class PermitLease implements AutoCloseable {
    private final Semaphore semaphore;
    private boolean released;

    PermitLease(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    @Override
    public void close() {
        if (!released) {
            released = true;
            semaphore.release();
        }
    }
}

PermitLease acquirePermit(Semaphore semaphore) throws InterruptedException {
    semaphore.acquire();
    return new PermitLease(semaphore);
}

try (var ignored = acquirePermit(permits)) {
    performLimitedWork();
}
```

Wrapper giúp biểu diễn permit như một lease có scope. Trong triển khai đa luồng, nếu cùng một lease có thể bị đóng từ nhiều thread, cần bảo vệ thao tác release để không trả permit nhiều lần. Đối với `Lock`, không chuyển lease sang thread khác nếu hợp đồng của lock yêu cầu unlock trên chính thread đã lock.

## 9. Tài nguyên bất đồng bộ và giới hạn của lexical scope

Try-with-resources đóng resource khi luồng điều khiển rời khỏi khối `try`. Nó không tự chờ một tác vụ bất đồng bộ đã được gửi đi.

Ví dụ không an toàn:

```java
try (var input = Files.newInputStream(path)) {
    executor.submit(() -> consume(input));
} // input có thể đóng trước khi task bắt đầu hoặc hoàn tất.
```

Task có thể bắt đầu sau khi stream đã đóng. Cần chọn một trong các thiết kế:

- Xử lý đồng bộ bên trong scope rồi mới đóng.
- Chờ task hoàn tất bên trong scope, với timeout phù hợp.
- Chuyển ownership của resource cho task và để task tự đóng khi hoàn tất.
- Đọc dữ liệu cần thiết vào object độc lập trước khi đóng resource, rồi truyền dữ liệu đó cho task.

```java
void submitFile(Path path, ExecutorService executor) throws IOException {
    executor.submit(() -> {
        // Task tự mở resource sau khi worker bắt đầu chạy.
        try (InputStream input = Files.newInputStream(path)) {
            consume(input);
        } catch (IOException e) {
            reportFailure(e);
        }
    });
}
```

Đoạn trên giả định `Path`, `Files`, `InputStream`, `IOException`, `ExecutorService`, `consume` và `reportFailure` đã được import hoặc định nghĩa trong ứng dụng. Task nhận `Path`, sau đó tự mở và sở hữu stream trong scope của chính nó. Nếu task bị từ chối hoặc bị hủy trước khi chạy, file stream chưa được mở nên không có handle bị bỏ quên. Khi task đang chạy, cancellation vẫn cần được xử lý hợp tác; `try-with-resources` đóng stream khi task thực sự rời khỏi khối. Đây thường là cách đơn giản hơn chuyển một handle đang mở qua ranh giới bất đồng bộ.

Với `CompletableFuture`, có thể gắn cleanup vào completion stage, nhưng cần bảo đảm mọi nhánh success/failure/cancel đều đi qua một điểm release duy nhất. Không để try-with-resources đóng resource ngay sau khi tạo future nếu future còn dùng resource.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng nhiều resource nhưng chỉ đóng resource cuối cùng | Các handle khác bị leak | Khai báo tất cả trong try-with-resources hoặc scope lồng nhau |
| Đóng theo thứ tự tạo | Dependency bị đóng khi resource phụ thuộc vẫn còn dùng | Để try-with-resources đóng theo thứ tự ngược |
| Mở resource sau nhưng khởi tạo thất bại, quên đóng resource trước | Leak khi setup fail | Khai báo các resource trong cùng specification hoặc lồng try |
| Đóng cả wrapper và delegate như hai resource riêng | Double close hoặc lỗi trạng thái | Chỉ quản lý wrapper sở hữu delegate |
| Nghĩ stream đã terminal operation là tự đóng | File descriptor có thể còn mở | Đóng stream I/O bằng try-with-resources |
| Bắt exception rồi bỏ `getSuppressed()` | Mất nguyên nhân cleanup | Ghi log đầy đủ exception và suppressed exceptions |
| Dùng TWR với resource không triển khai `AutoCloseable` | Không biên dịch | Dùng `finally` hoặc wrapper lease |
| Gửi resource cho task async rồi rời khối | Task dùng resource đã đóng | Chờ hoàn tất hoặc chuyển ownership cho task |
| Nghĩ TWR tự áp timeout | `close()` có thể block lâu | Thiết kế timeout/cancellation riêng theo API |
| Dùng `var` trong dự án JDK cũ | Không biên dịch | Dùng kiểu tường minh theo phiên bản Java |

## 11. Checklist review try-with-resources

Khi review code quản lý nhiều tài nguyên, hãy kiểm tra:

1. Mọi resource cần cleanup có triển khai `AutoCloseable` hoặc có `finally` tương ứng không?
2. Các resource được khai báo trong cùng specification hay nested scope phù hợp với thời gian sống thực tế không?
3. Thứ tự khởi tạo và đóng có phản ánh quan hệ phụ thuộc không?
4. Nếu resource ở giữa khởi tạo thất bại, các resource đã mở trước đó có được đóng không?
5. Nếu phần thân ném exception và close cũng thất bại, exception chính và suppressed exceptions có được giữ lại không?
6. Wrapper có đóng delegate không, và code có vô tình đóng cùng tài nguyên hai lần không?
7. Với connection pool, `close()` có nghĩa là trả lease về pool hay đóng physical connection?
8. Có stream I/O nào như `Files.lines()`, `Files.list()` hoặc `Files.walk()` chưa được đóng không?
9. Resource có bị sử dụng sau khi scope kết thúc hoặc được gửi sang task bất đồng bộ không?
10. Có timeout và cancellation phù hợp cho thao tác acquire/use/close có thể block không?
11. Phiên bản Java của dự án có hỗ trợ cú pháp đang dùng không?
12. Log/metric có ghi nhận lỗi cleanup, thời gian giữ lease và pool exhaustion không?

## Kết luận

Try-with-resources gắn vòng đời của nhiều tài nguyên `AutoCloseable` với một scope, khởi tạo từ trái sang phải và đóng từ phải sang trái. Nếu một bước khởi tạo thất bại, các resource đã mở vẫn được đóng. Nếu cả phần thân và `close()` đều thất bại, Java giữ exception của phần thân làm lỗi chính và lưu lỗi cleanup trong suppressed exceptions.

Khi quản lý file, stream, JDBC, socket và các resource phụ thuộc nhau, hãy chọn scope theo vòng đời thực tế, khai báo theo thứ tự phụ thuộc, tránh đóng trùng wrapper/delegate và kiểm tra mọi đường lỗi. Với resource không triển khai `AutoCloseable` hoặc được chuyển sang tác vụ bất đồng bộ, cần có hợp đồng release/ownership riêng. Làm đúng các quy tắc này giúp ứng dụng giải phóng file descriptor, socket, connection lease và buffer đúng lúc, giảm nguy cơ leak và cạn pool khi tải tăng.
