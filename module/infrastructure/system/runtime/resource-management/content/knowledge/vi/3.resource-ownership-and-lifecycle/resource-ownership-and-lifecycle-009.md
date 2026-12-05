# Tránh double close và đóng nhầm tài nguyên dùng chung

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Bài học này tập trung vào **ownership** – quyền sở hữu tài nguyên – để xác định thành phần nào chịu trách nhiệm giải phóng, khi nào được phép gọi `close()` và làm thế nào tránh đóng hai lần hoặc đóng nhầm tài nguyên đang được nhiều thành phần dùng chung.

Đóng tài nguyên là một phần của quản lý vòng đời, nhưng gọi `close()` không đúng nơi có thể gây lỗi nghiêm trọng như giải phóng semaphore hai lần, trả connection về pool khi vẫn đang được sử dụng, làm hỏng client dùng chung hoặc khiến request khác thất bại. Ngược lại, không ai nhận trách nhiệm đóng tài nguyên có thể gây rò rỉ file descriptor, socket, thread, buffer và connection. Cần xác định rõ ai tạo, ai sở hữu, ai chỉ mượn và ai được quyền kết thúc vòng đời.

## 1. Ownership là gì?

**Ownership** là trách nhiệm quản lý toàn bộ vòng đời của một tài nguyên, bao gồm việc quyết định thời điểm cấp phát, phạm vi sử dụng, thời điểm giải phóng và cách xử lý khi quá trình đóng thất bại. Trong thiết kế phần mềm, ownership nên được thể hiện rõ trong API và cấu trúc đối tượng thay vì phụ thuộc vào suy đoán của người gọi.

Một quy tắc hữu ích là: **mỗi tài nguyên có một chủ sở hữu chịu trách nhiệm kết thúc vòng đời; các thành phần khác chỉ sử dụng tài nguyên theo hợp đồng mượn hoặc chia sẻ đã xác định**.

Ví dụ:

- Một service tạo connection pool và sở hữu pool trong suốt vòng đời ứng dụng. Request handler chỉ mượn connection từ pool.
- Một request mở file để đọc và sở hữu stream đó. Khi xử lý xong, request đóng stream.
- Một HTTP client được tạo một lần ở cấp ứng dụng và dùng chung giữa nhiều request. Request dùng client nhưng không được tự ý đóng client.
- Một buffer pool thuộc về một component quản lý bộ nhớ. Consumer mượn buffer và phải trả buffer theo đúng hợp đồng.

Ownership không nhất thiết đồng nghĩa với đối tượng đã tạo ra tài nguyên luôn là chủ sở hữu cuối cùng. Một factory có thể tạo tài nguyên rồi chuyển quyền sở hữu cho caller. Một component có thể nhận ownership từ component khác khi khởi tạo hoặc khi đăng ký tài nguyên. Điều quan trọng là thời điểm chuyển giao và trách nhiệm sau chuyển giao phải rõ ràng.

## 2. Phân biệt owned, borrowed và shared resource

Ba trạng thái sau giúp thiết kế API và review code nhất quán:

| Loại | Ý nghĩa | Quyền đóng |
|---|---|---|
| **Owned resource** | Thành phần chịu trách nhiệm vòng đời và đã nhận ownership | Chủ sở hữu có quyền và trách nhiệm đóng khi hết vòng đời |
| **Borrowed resource** | Thành phần chỉ mượn để sử dụng trong một phạm vi xác định | Không tự đóng tài nguyên gốc; chỉ kết thúc phần mượn theo hợp đồng |
| **Shared resource** | Nhiều thành phần cùng sử dụng một tài nguyên có vòng đời chung | Một lifecycle owner hoặc cơ chế quản lý tham chiếu quyết định thời điểm đóng |

Ví dụ với connection pool:

- `ApplicationRuntime` sở hữu pool.
- Một request gọi `dataSource.getConnection()` và nhận connection được mượn.
- Request đóng connection logic sau khi hoàn thành transaction; với pool, thao tác này thường trả connection về pool để tái sử dụng.
- Chỉ `ApplicationRuntime` hoặc lifecycle manager được giao ownership mới đóng pool khi ứng dụng dừng.

Nếu request handler đóng luôn pool sau khi đóng connection, các request khác có thể mất khả năng lấy connection. Nếu request không trả connection về pool, pool dần cạn dù database vẫn khỏe. Hai lỗi đều xuất phát từ việc nhầm quyền sở hữu và phạm vi vòng đời.

## 3. Vì sao double close nguy hiểm?

**Double close** xảy ra khi cùng một tài nguyên hoặc cùng một quyền giải phóng bị thực hiện nhiều lần ngoài hợp đồng của tài nguyên đó. Hậu quả tùy thuộc loại tài nguyên và cách triển khai:

- Một số stream hoặc channel có `close()` idempotent: gọi lại sau khi đóng không gây thêm tác động.
- Một số wrapper tự giải phóng buffer hoặc giảm reference count; gọi hai lần có thể làm bộ đếm xuống dưới 0 hoặc giải phóng vùng nhớ đang được nơi khác sử dụng.
- Một connection được trả về pool hai lần có thể làm trạng thái pool sai, gây cấp cùng connection cho hai borrower hoặc phát sinh lỗi tùy thư viện.
- Release một semaphore permit hai lần có thể làm số permit lớn hơn cấu hình, phá vỡ giới hạn concurrency; unlock một lock không thuộc quyền sở hữu của thread có thể phát sinh lỗi hoặc vi phạm đồng bộ.
- Một executor hoặc client dùng chung bị đóng sớm có thể khiến tác vụ đang chạy hoặc request khác thất bại.
- Một socket bị đóng khi thread khác đang sử dụng có thể làm I/O lỗi hoặc kết thúc kết nối ngoài ý muốn.

Không nên suy ra rằng mọi `close()` đều an toàn khi gọi nhiều lần. `java.io.Closeable` quy định việc đóng một đối tượng đã đóng không có hiệu lực; `AutoCloseable` rộng hơn và không đưa ra bảo đảm idempotent chung cho mọi triển khai. Hãy đọc hợp đồng của loại tài nguyên cụ thể và thiết kế để chỉ một chủ sở hữu thực hiện thao tác giải phóng.

Double close cũng có thể là triệu chứng của một vấn đề kiến trúc: nhiều lớp cùng nghĩ rằng mình sở hữu một tài nguyên, hoặc quyền sở hữu chưa được chuyển giao rõ ràng. Thêm một boolean chống đóng lặp có thể che lỗi tức thời nhưng không giải quyết được việc ai mới là người có quyền đóng.

## 4. Đóng nhầm tài nguyên dùng chung

Tài nguyên dùng chung thường sống lâu hơn một request hoặc một tác vụ. Ví dụ gồm HTTP client, connection pool, executor, scheduler, cache, metrics registry, buffer pool và các kết nối đến message broker.

Một lỗi phổ biến là đặt tài nguyên cấp ứng dụng vào phạm vi `try-with-resources` của từng request:

```java
// Sai về ownership nếu httpClient là client dùng chung của ứng dụng.
public Response handle(Request request) throws IOException {
    try (SharedHttpClient client = httpClient) {
        return client.send(request);
    }
}
```

Khi request đầu tiên hoàn tất, client dùng chung bị đóng. Request tiếp theo có thể không gửi được. Vòng đời của client không thuộc request; nó thuộc component cấp ứng dụng đã tạo hoặc nhận ownership của client.

Thiết kế đúng tách vòng đời client và vòng đời từng request/response:

```java
import java.io.IOException;

public final class ApiService {
    private final SharedHttpClient httpClient; // service sở hữu client

    public ApiService(SharedHttpClient httpClient) {
        this.httpClient = httpClient;
    }

    public Response handle(Request request) throws IOException {
        // Chỉ sử dụng client; không đóng client ở đây.
        return httpClient.send(request);
    }

    public void shutdown() throws Exception {
        // Chỉ gọi tại điểm kết thúc vòng đời của service nếu service sở hữu client.
        httpClient.close();
    }
}
```

Ví dụ trên giả định `ApiService` đã nhận ownership của `SharedHttpClient`. Nếu client chỉ được inject dưới dạng borrowed/shared reference do một container bên ngoài quản lý, `ApiService` không được đóng nó. Hợp đồng constructor cần nói rõ trường hợp nào đang áp dụng.

Một response body hoặc stream gắn với từng request có vòng đời riêng. Đóng response body thường là cần thiết để giải phóng socket hoặc trả tài nguyên về pool; thao tác đó không đồng nghĩa đóng HTTP client dùng chung. Cần phân biệt tài nguyên cấp ứng dụng với tài nguyên cấp request ngay trong API.

## 5. Quy tắc thiết kế ownership rõ ràng

### Một owner chịu trách nhiệm đóng

Mỗi tài nguyên cần một owner được xác định. Owner có thể là application runtime, service, request scope, transaction scope hoặc một resource manager. Những thành phần khác nhận reference chỉ để sử dụng.

Nếu nhiều đối tượng cùng cần quyền điều khiển vòng đời, nên có một lifecycle manager đứng ra điều phối thay vì để từng đối tượng tự đóng. Điều này đặc biệt quan trọng với pool, executor, client mạng và tài nguyên native.

### Tài nguyên có vòng đời ngắn nằm trong scope ngắn

File, stream, result set, transaction và connection được mượn thường có phạm vi sử dụng rõ ràng. Nên đặt chúng trong `try-with-resources` hoặc `finally` để chắc chắn được giải phóng khi thành công, exception hoặc cancel.

### Tài nguyên dùng chung nằm ở scope dài hơn

Pool, client, scheduler và executor thường thuộc application/service scope. Tạo chúng trong startup hoặc dependency injection container, rồi đóng tại shutdown theo thứ tự phụ thuộc. Không đặt chúng trong scope request chỉ vì request đang sử dụng chúng.

### API phải nói rõ quyền sở hữu

Tên và tài liệu API nên làm rõ hàm trả về owned resource hay borrowed resource. Ví dụ:

- `openFile()` thường trả về stream do caller sở hữu và phải đóng.
- `borrowConnection()` trả về connection mượn và caller phải trả lại theo hợp đồng pool.
- `sharedClient()` trả về tham chiếu dùng chung, caller không được đóng.
- `takeOwnership(resource)` chuyển trách nhiệm đóng cho receiver khi thao tác thành công.

Không nên dựa vào tên hàm một mình nếu semantics không phổ biến; hãy ghi rõ trong Javadoc hoặc tài liệu interface.

### Không chuyển ownership ngầm qua nhiều lớp

Nếu một method nhận tài nguyên và giữ nó sau khi method trả về, phải xác định rõ method có nhận ownership hay không. Nếu chỉ dùng tạm, không đóng tài nguyên gốc và không giữ reference vượt quá thời gian đã thỏa thuận.

## 6. `try-with-resources` và close cascade

Java cung cấp `try-with-resources` cho đối tượng triển khai `AutoCloseable`. Các resource được đóng tự động khi thoát block, kể cả khi có exception. Nếu khai báo nhiều resource trong cùng một block, chúng được đóng theo thứ tự ngược với thứ tự khởi tạo.

```java
import java.io.BufferedInputStream;
import java.io.InputStream;
import java.nio.file.Files;

try (InputStream input = Files.newInputStream(path);
     BufferedInputStream buffered = new BufferedInputStream(input)) {
    return buffered.readAllBytes();
}
```

Trong ví dụ này, `buffered` được đóng trước rồi đến `input`. `BufferedInputStream.close()` cũng đóng stream bên dưới. Việc đóng cả hai biến có thể dẫn tới gọi close trên `input` thêm lần nữa. Với stream chuẩn tuân theo hợp đồng `Closeable`, thao tác lặp này an toàn; tuy nhiên, không nên áp dụng mô hình nhiều owner cho tài nguyên có semantics khác như buffer reference-counted hoặc handle native.

Thông thường chỉ cần quản lý wrapper ngoài cùng nếu wrapper sở hữu delegate và close cascade đã được quy định. Ví dụ:

```java
try (BufferedInputStream input = new BufferedInputStream(
        Files.newInputStream(path))) {
    return input.readAllBytes();
}
```

Ở đây wrapper ngoài cùng chịu trách nhiệm đóng chuỗi stream bên dưới. Không cần khai báo riêng stream bên trong như một resource độc lập nếu wrapper đã nhận ownership của nó.

Khi nhiều resource được khai báo, exception phát sinh trong thân block được giữ làm exception chính; lỗi khi đóng resource được ghi nhận dưới dạng suppressed exception theo cơ chế của Java. Điều này giúp không làm mất lỗi xử lý ban đầu. Nếu tự viết logic `finally`, cần cẩn thận để exception trong `close()` không che mất exception đang được ném ra.

## 7. Ví dụ connection pool: đóng connection mượn, không đóng pool

Giả sử ứng dụng có một pool dùng chung. Lifecycle owner khởi tạo pool một lần và giữ nó đến khi service dừng. Request chỉ mượn connection trong phạm vi transaction:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource; // tham chiếu dùng chung
    }

    public String findName(long customerId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "select name from customer where id = ?")) {
            statement.setLong(1, customerId);
            try (ResultSet result = statement.executeQuery()) {
                return result.next() ? result.getString("name") : null;
            }
        }
    }
}
```

Repository đóng `ResultSet`, `PreparedStatement` và connection đã mượn. Với datasource có pool, đóng connection mượn thường trả connection về pool. Repository không đóng `DataSource` dùng chung vì nó không nhận ownership của pool.

Lifecycle owner có trách nhiệm đóng implementation của pool khi ứng dụng shutdown:

```java
public final class ApplicationRuntime implements AutoCloseable {
    private final ManagedDataSource dataSource;
    private final CustomerRepository repository;

    public ApplicationRuntime(ManagedDataSource dataSource) {
        this.dataSource = dataSource; // ApplicationRuntime nhận ownership
        this.repository = new CustomerRepository(dataSource);
    }

    public CustomerRepository customers() {
        return repository;
    }

    @Override
    public void close() throws Exception {
        dataSource.close(); // chỉ đóng ở cuối vòng đời ứng dụng
    }
}
```

`ManagedDataSource` ở đây là kiểu minh họa cho datasource/pool có khả năng đóng. Trong ứng dụng thực tế, cần dùng API shutdown của thư viện pool đang triển khai. Nếu dependency injection container đã sở hữu và tự đóng pool, `ApplicationRuntime` không nên đóng thêm; cần chọn đúng một lifecycle owner.

## 8. Ownership transfer: chuyển quyền sở hữu có chủ đích

Một factory thường tạo tài nguyên rồi trả cho caller. Theo hợp đồng thông thường, caller nhận ownership và chịu trách nhiệm đóng:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public static InputStream openConfig(Path path) throws IOException {
    return Files.newInputStream(path); // caller nhận ownership
}

public static void loadConfig(Path configPath) throws IOException {
    try (InputStream input = openConfig(configPath)) {
        // Đọc cấu hình; caller đóng input.
    }
}
```

Một component cũng có thể nhận ownership từ caller. Chỉ nên coi quyền sở hữu đã chuyển khi thao tác nhận tài nguyên thành công:

```java
import java.util.Objects;

public final class ResourceRegistry implements AutoCloseable {
    private AutoCloseable owned;
    private boolean closed;

    public synchronized void takeOwnership(AutoCloseable resource) {
        if (closed) {
            throw new IllegalStateException("Registry is already closed");
        }
        if (owned != null) {
            throw new IllegalStateException("A resource is already registered");
        }
        owned = Objects.requireNonNull(resource);
    }

    @Override
    public synchronized void close() throws Exception {
        if (!closed) {
            closed = true;
            AutoCloseable resource = owned;
            owned = null;
            if (resource != null) {
                resource.close();
            }
        }
    }
}
```

Ví dụ trên minh họa registry nhận ownership và xóa reference trước khi đóng để lần gọi sau không đóng lại cùng reference; trạng thái `closed` cũng ngăn đăng ký thêm tài nguyên sau khi registry đã kết thúc vòng đời. Nếu `close()` ném exception, registry vẫn xem lần đóng là đã được thử và không tự retry. Trong code production, cần quy định rõ caller còn chịu trách nhiệm nếu `takeOwnership()` thất bại. Không nên sao chép đoạn code tối giản này thành resource manager tổng quát nếu chưa xác định semantics lỗi và concurrency.

Khi chuyển ownership, tài liệu API cần trả lời:

1. Quyền sở hữu chuyển tại thời điểm gọi hay chỉ sau khi method trả về thành công?
2. Nếu receiver từ chối tài nguyên hoặc khởi tạo thất bại, ai phải đóng?
3. Caller có được tiếp tục sử dụng reference sau khi chuyển không?
4. Ai chịu trách nhiệm đóng khi application shutdown hoặc khi component bị hủy?

Quy tắc này đặc biệt quan trọng với socket, channel, buffer native và các tài nguyên có trạng thái dùng một lần.

## 9. Wrapper, delegate và quyền đóng

Wrapper thường bọc một tài nguyên khác để bổ sung logging, buffering, encryption, metrics hoặc giới hạn truy cập. Cần xác định wrapper có **sở hữu delegate** hay chỉ **mượn delegate**.

- Nếu wrapper nhận ownership, `wrapper.close()` thường đóng delegate và giải phóng tài nguyên wrapper.
- Nếu wrapper chỉ mượn delegate, `wrapper.close()` chỉ nên giải phóng trạng thái nội bộ mà wrapper sở hữu; nó không được đóng delegate.
- Nếu hợp đồng không rõ, người gọi dễ đóng cả wrapper và delegate hoặc không đóng cái nào.

Ví dụ wrapper sở hữu stream bên dưới:

```java
try (BufferedInputStream input = new BufferedInputStream(
        Files.newInputStream(path))) {
    process(input);
}
```

Ví dụ một component nhận stream dùng chung chỉ để đọc một phần dữ liệu: component nên nhận interface/reader có semantics borrowed được tài liệu hóa, hoặc nhận dữ liệu đã được sao chép vào vùng nhớ do nó sở hữu. Không nên tùy tiện bọc stream dùng chung bằng một wrapper có `close()` cascade nếu component không có quyền đóng stream gốc.

Một cách thiết kế là tách hai API: một wrapper sở hữu delegate và một wrapper không sở hữu delegate. Tên lớp nên thể hiện semantics, ví dụ `OwnedInput` và `BorrowedInput`, thay vì dùng một wrapper chung với hành vi close khó đoán.

## 10. Idempotent close và bảo vệ trạng thái đóng

Đôi khi một lớp tự quản lý tài nguyên cần bảo đảm nhiều lời gọi `close()` không giải phóng delegate nhiều lần. Có thể dùng trạng thái đóng để bảo vệ:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CloseOnce implements AutoCloseable {
    private final AutoCloseable delegate;
    private final AtomicBoolean closed = new AtomicBoolean();

    public CloseOnce(AutoCloseable delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            delegate.close();
        }
    }
}
```

`compareAndSet` đảm bảo chỉ một thread thực hiện `delegate.close()` trong ví dụ này; thread gọi `close()` đồng thời còn lại sẽ trả về ngay, không chờ thao tác đóng đầu tiên hoàn tất. Wrapper đã đánh dấu đóng trước khi delegate hoàn tất. Nếu delegate ném exception giữa chừng, lần gọi tiếp theo sẽ không thử đóng lại. Đây là chính sách **at-most-once attempt**, không phải bảo đảm tài nguyên chắc chắn đã được giải phóng. Cần chọn semantics phù hợp với loại tài nguyên và ghi rõ trong hợp đồng.

Với tài nguyên cần xử lý lỗi đóng hoặc chờ thread khác đang đóng, có thể cần state machine như `OPEN`, `CLOSING`, `CLOSED`, kèm cơ chế đồng bộ và quy tắc khi close thất bại. Không nên tự xây state machine phức tạp nếu thư viện hoặc lifecycle container đã cung cấp cơ chế quản lý đáng tin cậy.

Idempotency là lớp bảo vệ bổ sung. Nó không thay thế ownership: nếu request handler không có quyền đóng shared client thì việc bọc client bằng `CloseOnce` vẫn không khiến hành động đóng từ request trở nên đúng.

## 11. Tài nguyên tham chiếu đếm và buffer pool

Một số tài nguyên dùng reference count để cho phép nhiều consumer chia sẻ cùng vùng nhớ. Mỗi consumer nhận một reference hoặc lease; khi hoàn thành, consumer phải release đúng một lần. Khi reference count về 0, vùng nhớ mới được giải phóng hoặc trả về allocator.

Các lỗi phổ biến:

- Release hai lần khiến reference count giảm quá mức và vùng nhớ bị giải phóng khi consumer khác vẫn đang dùng.
- Quên release khiến reference count không về 0, gây leak.
- Giữ reference sau khi release dẫn đến use-after-release.
- Chuyển reference sang thread khác nhưng không chuyển hoặc tăng quyền sở hữu đúng hợp đồng.

Với buffer pooled hoặc reference-counted, không nên coi `close()` giống một lời gọi idempotent thông thường. Hãy tuân thủ hợp đồng của thư viện: mỗi lần retain/acquire phải có đúng một release tương ứng; nếu API cung cấp `retain`, `release`, `slice` hoặc `duplicate`, cần hiểu rõ thao tác nào tăng reference count và thao tác nào chia sẻ vùng nhớ.

Một mẫu tư duy hữu ích là xem mỗi lần acquire như một **lease** có thời hạn và có đúng một điểm kết thúc. Khi chuyển lease cho thành phần khác, chuyển luôn trách nhiệm release theo hợp đồng. Không để hai thành phần cùng nghĩ mình là người release cuối cùng.

## 12. Concurrency và shutdown an toàn

Đóng tài nguyên dùng chung trong khi nhiều thread còn đang sử dụng là một race condition về vòng đời. Ví dụ, thread A đang gửi request qua HTTP client trong khi thread B đóng client. Kết quả có thể là lỗi I/O, request bị hủy hoặc trạng thái nội bộ không nhất quán.

Shutdown nên được điều phối theo một trình tự rõ ràng:

1. Chuyển ứng dụng sang trạng thái ngừng nhận công việc mới.
2. Ngừng scheduler, consumer hoặc producer tạo thêm công việc.
3. Chờ request/tác vụ đang chạy hoàn thành trong thời hạn graceful shutdown.
4. Hủy các tác vụ còn lại khi deadline shutdown hết và giải phóng tài nguyên theo chính sách.
5. Đóng các dependency do ứng dụng sở hữu theo thứ tự ngược với quan hệ phụ thuộc.
6. Ghi nhận lỗi đóng và xác nhận các thread, socket, connection, buffer đã được thu hồi trong khả năng kiểm chứng.

Nếu service A sử dụng pool B và client C, A phải ngừng sử dụng chúng trước khi B/C bị đóng. Nếu scheduler có thể tạo job dùng database, scheduler cần dừng trước khi database pool đóng. Thứ tự đóng nên phản ánh đồ thị phụ thuộc: tạo theo thứ tự nào thì thường đóng theo thứ tự ngược lại.

Không để từng request tự quyết định đóng tài nguyên cấp ứng dụng. Cần có lifecycle coordinator, hook shutdown hoặc dependency injection container đảm nhiệm đúng một lần ở phạm vi phù hợp.

## 13. Những tình huống dễ nhầm lẫn

| Tình huống | Hành vi đúng | Lỗi cần tránh |
|---|---|---|
| Request mượn JDBC connection từ pool | Đóng connection mượn để trả về pool sau transaction | Đóng pool hoặc datasource trong request |
| Nhiều request dùng chung HTTP client | Client sống ở application/service scope; đóng response/body theo request | Request đầu tiên đóng client dùng chung |
| Wrapper bọc stream do caller tạo | Tài liệu rõ wrapper có nhận ownership hay không | Cả caller và wrapper cùng nghĩ mình phải đóng delegate |
| Nhiều consumer dùng buffer reference-counted | Mỗi acquire/retain có đúng một release | Release hai lần hoặc dùng buffer sau release |
| Service shutdown khi còn request | Ngừng nhận mới, drain/cancel rồi đóng dependency | Đóng pool/client ngay khi request khác còn dùng |
| Factory trả về stream mới | Caller sở hữu và đóng stream | Factory giữ reference ngầm nhưng không có lifecycle owner |
| Resource registry nhận resource | Ownership chuyển theo hợp đồng thành công/thất bại rõ ràng | Caller và registry cùng đóng hoặc cùng không đóng |
| Executor dùng chung trong ứng dụng | Lifecycle owner đóng sau khi ngừng submit và drain task | Một component con gọi `shutdown()` khi hoàn thành tác vụ riêng |

## 14. Kiểm thử ownership và close behavior

Ownership là một hợp đồng có thể kiểm thử. Không chỉ kiểm tra kết quả nghiệp vụ; cần kiểm tra tài nguyên được đóng đúng số lần, đúng thứ tự và đúng thời điểm.

Các kiểm thử hữu ích:

- **Close count:** dùng fake resource đếm số lần `close()`; xác nhận owner đóng một lần và borrower không đóng tài nguyên gốc.
- **Shared-use:** tạo hai consumer dùng chung client; đóng một consumer không làm consumer còn lại mất khả năng sử dụng client.
- **Borrow-return:** mượn connection, hoàn thành request và xác nhận connection trở lại pool; pool vẫn hoạt động cho request tiếp theo.
- **Exception path:** ném exception trong lúc xử lý và xác nhận resource vẫn được giải phóng.
- **Close failure:** cho delegate ném exception khi đóng; xác nhận lỗi được ghi nhận và chính sách retry/at-most-once đúng như hợp đồng.
- **Concurrency:** nhiều thread đồng thời gọi close; xác nhận delegate không bị đóng lặp ngoài hợp đồng.
- **Shutdown order:** xác nhận producer/scheduler dừng trước pool hoặc client mà chúng phụ thuộc.
- **Reference count:** kiểm tra acquire/retain/release cân bằng và không có use-after-release.

Ví dụ kiểm thử đơn giản cho close-once wrapper:

```java
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.assertEquals;

void closeIsIdempotent() throws Exception {
    AtomicInteger closeCount = new AtomicInteger();
    AutoCloseable delegate = closeCount::incrementAndGet;
    CloseOnce resource = new CloseOnce(delegate);

    resource.close();
    resource.close();

    assertEquals(1, closeCount.get());
}
```

Đối với shared resource, cần kiểm tra cả việc borrower không thể đóng nhầm. Có thể inject fake client vào hai service, gọi `close()` của một service con, rồi xác nhận client vẫn dùng được và chỉ lifecycle owner mới được phép đóng.

Trong production, kết hợp kiểm thử với metric vòng đời: số connection đang mượn, số FD mở, số buffer outstanding, số thread còn hoạt động sau shutdown và thời gian graceful shutdown. Một test unit pass không thay thế quan sát leak trong soak test hoặc môi trường tải thực tế.

## 15. Checklist review code

Khi review một đoạn code có `close()`, `shutdown()`, `release()` hoặc `dispose()`, hãy tự hỏi:

1. Ai đã tạo hoặc nhận ownership của tài nguyên này?
2. Đối tượng hiện tại là owner, borrower hay chỉ giữ shared reference?
3. Tài nguyên có được đóng tự động bởi wrapper, pool, framework hoặc container không?
4. `close()` có idempotent theo hợp đồng cụ thể không?
5. Có nhiều đường code cùng đóng một delegate hoặc release cùng một lease không?
6. Có đường exception, timeout, cancellation hoặc retry nào bỏ sót việc giải phóng không?
7. Nếu resource được chia sẻ giữa thread, shutdown có chờ các borrower kết thúc không?
8. Ownership có được chuyển giao rõ ràng khi truyền resource qua constructor, factory hoặc registry không?
9. Thứ tự đóng có tôn trọng quan hệ phụ thuộc không?
10. Có test xác nhận số lần close/release, hành vi shared-use và shutdown order không?

Nếu không trả lời được ai có quyền đóng, API hoặc cấu trúc component cần được làm rõ trước khi bổ sung thêm lệnh `close()`.

## 16. Những điểm cần ghi nhớ

- Ownership là trách nhiệm quản lý vòng đời và giải phóng tài nguyên; mỗi tài nguyên nên có một lifecycle owner rõ ràng.
- Owned, borrowed và shared resource có quyền đóng khác nhau; borrower không tự ý đóng tài nguyên gốc dùng chung.
- Double close có thể vô hại với một số `Closeable`, nhưng nguy hiểm với pool, semaphore, buffer reference-counted và tài nguyên native.
- `try-with-resources` phù hợp với tài nguyên có scope ngắn; wrapper có close cascade thường nên là điểm đóng duy nhất khi nó sở hữu delegate.
- Connection mượn từ pool cần được trả về pool; pool chỉ được đóng bởi component sở hữu vòng đời pool.
- Ownership transfer phải nêu rõ thời điểm chuyển, hành vi khi thất bại và trách nhiệm đóng sau chuyển giao.
- Idempotent close là biện pháp bảo vệ bổ sung, không thay thế việc phân định quyền sở hữu.
- Shutdown an toàn cần ngừng nhận việc mới, drain/cancel tác vụ, rồi đóng dependency theo thứ tự phù hợp.
- Kiểm thử close count, shared-use, exception path, concurrency và shutdown order để phát hiện double close, đóng nhầm và leak.

Quản lý ownership đúng giúp mỗi tài nguyên được giải phóng đúng lúc bởi đúng thành phần. Nhờ đó, ứng dụng tránh đóng nhầm tài nguyên dùng chung, giảm rò rỉ và giữ các pool, socket, buffer cùng những thành phần runtime hoạt động ổn định trong suốt vòng đời của chúng.
