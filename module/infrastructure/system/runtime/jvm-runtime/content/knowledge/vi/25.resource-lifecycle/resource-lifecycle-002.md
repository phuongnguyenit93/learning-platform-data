# AutoCloseable, try-with-resources và xử lý ngoại lệ khi đóng

JVM quản lý vòng đời object trên heap bằng garbage collector, nhưng nhiều tài nguyên quan trọng của ứng dụng nằm ngoài heap hoặc gắn với hệ điều hành: file descriptor, socket, database connection, transaction, lock, native handle và stream. Khi object Java không còn reachable, GC có thể thu hồi bộ nhớ heap; điều đó không bảo đảm tài nguyên bên ngoài được giải phóng đúng thời điểm.

Java cung cấp giao diện `AutoCloseable` và cú pháp `try-with-resources` để đóng tài nguyên một cách xác định khi một khối công việc kết thúc. Cơ chế này còn xử lý trường hợp cả phần thân `try` lẫn thao tác `close()` đều ném exception. Exception làm hỏng công việc chính được giữ làm exception chính; lỗi phát sinh trong lúc đóng được gắn vào danh sách suppressed exceptions để không che mất nguyên nhân ban đầu.

Hiểu đúng hợp đồng đóng tài nguyên, thứ tự đóng và quy tắc exception giúp tránh rò rỉ file/socket/connection, không làm mất lỗi gốc và giữ cho luồng xử lý dễ bảo trì. Bài học này đi từ `AutoCloseable` và `Closeable` đến cách hoạt động của try-with-resources, xử lý suppressed exception, ví dụ file/JDBC, kiểm thử và chẩn đoán lỗi trong môi trường JVM.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao GC không thay thế việc đóng tài nguyên bên ngoài heap.
2. Mô tả hợp đồng của `AutoCloseable` và quan hệ với `Closeable`.
3. Sử dụng try-with-resources cho một hoặc nhiều tài nguyên.
4. Giải thích thứ tự khởi tạo và đóng tài nguyên.
5. Phân biệt exception chính với suppressed exception.
6. Đọc suppressed exception bằng `Throwable.getSuppressed()`.
7. Xử lý lỗi trong `close()` mà không che mất lỗi của phần thân `try`.
8. Thiết kế implementation `AutoCloseable` có trạng thái và ownership rõ ràng.
9. Áp dụng try-with-resources cho file, stream, JDBC và tài nguyên native.
10. Kiểm thử thứ tự đóng, cleanup khi khởi tạo thất bại và nhiều exception cùng xảy ra.

## 1. Vì sao cần quản lý vòng đời tài nguyên tường minh?

### 1.1. Object Java và tài nguyên bên ngoài heap

Một object Java có thể đại diện cho một tài nguyên do hệ điều hành hoặc một dịch vụ bên ngoài quản lý. Ví dụ:

- `FileInputStream` giữ file descriptor hoặc handle file.
- `Socket` giữ socket và các tài nguyên mạng.
- `Connection` đại diện cho kết nối database hoặc một lease tới connection pool.
- `ResultSet` và `Statement` giữ cursor hoặc trạng thái thực thi của driver.
- `FileChannel` giữ channel và có thể gắn với native handle.
- Một wrapper JNI có thể giữ pointer, native allocation, mutex hoặc handle của thư viện C/C++.

GC chỉ biết quan hệ object/reference và các vùng nhớ mà JVM quản lý. GC không biết thời điểm nghiệp vụ phù hợp để commit transaction, đóng socket, trả connection về pool hoặc giải phóng handle native.

### 1.2. Vì sao chờ GC là không đủ?

Giả sử một request mở file rồi kết thúc. Nếu code chỉ bỏ reference tới stream, object có thể trở thành eligible for garbage collection, nhưng GC không nhất thiết chạy ngay. File handle có thể tiếp tục bị giữ trong một khoảng thời gian không xác định.

Điều này có thể dẫn tới:

- Cạn file descriptor hoặc socket.
- Database connection pool hết connection.
- Transaction giữ lock lâu hơn dự kiến.
- Buffer/native handle bị giữ ngoài heap.
- File không thể xóa hoặc thay thế trên một số nền tảng.
- Tài nguyên bị giữ qua nhiều request và làm giảm khả năng phục vụ.

Vòng đời tài nguyên cần gắn với phạm vi công việc cụ thể: mở khi bắt đầu dùng, đóng khi công việc kết thúc, kể cả khi có exception.

### 1.3. Heap memory và external resource có vòng đời khác nhau

| Loại | Cơ chế quản lý chính | Thời điểm giải phóng |
|---|---|---|
| Java object trên heap | Garbage collector | Khi object không còn reachable và GC thu gom |
| File/socket handle | API đóng tài nguyên | Khi gọi close/dispose tương ứng |
| JDBC connection | JDBC driver/pool | Khi gọi Connection.close() |
| Native allocation | Native library/JNI contract | Khi gọi hàm release tương ứng |
| Lock/transaction | API concurrency/database | Khi unlock/commit/rollback hoặc kết thúc transaction |

Một class Java có thể giữ cả heap object và external resource. Khi đó cần quản lý hai vòng đời riêng biệt.

### 1.4. Quy tắc ownership

Mỗi tài nguyên cần có một chủ sở hữu chịu trách nhiệm đóng. Một thiết kế rõ ràng phải trả lời:

- Ai mở tài nguyên?
- Ai sở hữu quyền đóng?
- Tài nguyên được chuyển giao ownership ở đâu?
- Nếu khởi tạo bước tiếp theo thất bại thì ai đóng phần đã mở?
- Có được dùng tài nguyên sau khi đóng không?
- Đóng nhiều lần có an toàn không?

Try-with-resources giúp thực thi cleanup theo lexical scope, nhưng không tự giải quyết mọi vấn đề ownership. API vẫn cần quy định rõ bên nào chịu trách nhiệm đóng.

## 2. AutoCloseable là gì?

### 2.1. Hợp đồng cơ bản

`AutoCloseable` là interface trong `java.lang`, được giới thiệu từ Java 7. Nó định nghĩa một thao tác `close()` để tài nguyên có thể được giải phóng khi không còn cần thiết.

Hợp đồng rút gọn:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

Method `close()` có thể ném `Exception`. Implementation có thể khai báo kiểu exception hẹp hơn, ví dụ `IOException` hoặc `SQLException`.

Một class triển khai `AutoCloseable` có thể được dùng trong try-with-resources:

~~~java
try (MyResource resource = new MyResource()) {
    resource.use();
}
~~~

Khi khối try kết thúc, logic đóng tài nguyên được thực hiện theo semantics của ngôn ngữ, kể cả khi phần thân kết thúc do exception.

### 2.2. AutoCloseable không tự đóng object

Chỉ triển khai interface không khiến tài nguyên tự động đóng ở mọi nơi. Tài nguyên chỉ được đóng khi code gọi `close()`, dùng try-with-resources hoặc một cơ chế quản lý vòng đời khác gọi `close()`.

~~~java
AutoCloseable resource = openResource();
// Bỏ reference không bảo đảm tài nguyên được đóng đúng lúc.
~~~

Interface là một hợp đồng mà caller có thể sử dụng; nó không phải finalizer hay cơ chế GC.

### 2.3. Closeable và AutoCloseable

`java.io.Closeable` mở rộng `AutoCloseable` và thu hẹp exception của `close()` xuống `IOException`:

~~~java
public interface Closeable extends AutoCloseable {
    void close() throws IOException;
}
~~~

| Tiêu chí | AutoCloseable | Closeable |
|---|---|---|
| Package | `java.lang` | `java.io` |
| Exception | `Exception` | `IOException` |
| Phạm vi | Tài nguyên nói chung | Tài nguyên I/O |
| Idempotence | Không bắt buộc theo hợp đồng chung | close lặp lại không tạo tác dụng thêm |
| Try-with-resources | Có | Có, vì Closeable kế thừa AutoCloseable |

Hợp đồng `AutoCloseable.close()` không yêu cầu idempotent. Gọi nhiều lần có thể tạo tác dụng phụ tùy implementation. Tuy nhiên, implementation thường nên xử lý trạng thái đóng rõ ràng và cân nhắc cho phép đóng lặp an toàn nếu điều đó phù hợp với loại tài nguyên.

### 2.4. Hợp đồng close nên nói rõ điều gì?

Một API tài nguyên tốt cần mô tả:

- Thao tác nào giải phóng tài nguyên?
- `close()` có thể ném exception nào?
- Sau khi đóng, method nào không còn được gọi?
- Gọi close nhiều lần có an toàn không?
- close có blocking không?
- Có cần thread nào sở hữu tài nguyên thực hiện close không?
- close có commit, rollback hay chỉ release tài nguyên?

Đặc biệt với database, đóng connection không đồng nghĩa commit transaction. Transaction policy cần được quản lý riêng.

## 3. try-with-resources

### 3.1. Cú pháp cơ bản

Try-with-resources là cú pháp Java 7 cho phép khai báo tài nguyên trong phần header của `try`. Mỗi resource phải là biến có kiểu triển khai `AutoCloseable`.

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(Path.of("input.txt"))) {
    String line = reader.readLine();
    System.out.println(line);
}
~~~

Khi rời khối try, `reader.close()` được gọi tự động. Việc đóng diễn ra cả khi:

- Phần thân chạy tới cuối bình thường.
- Có `return`.
- Có `break` hoặc `continue` làm thoát phạm vi tương ứng.
- Có exception được ném ra.
- Có lỗi xảy ra trong quá trình thực hiện phần thân.

Nếu khởi tạo resource thất bại, các resource đã khởi tạo thành công trước đó vẫn được đóng.

### 3.2. Thứ tự khởi tạo và đóng

Nhiều resource được khởi tạo theo thứ tự từ trái sang phải và đóng theo thứ tự ngược lại.

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    performWork();
}
~~~

Thứ tự:

1. Mở `first`.
2. Mở `second`.
3. Mở `third`.
4. Chạy phần thân.
5. Đóng `third`.
6. Đóng `second`.
7. Đóng `first`.

Đóng theo thứ tự ngược thường phù hợp với dependency: tài nguyên được mở sau có thể đang phụ thuộc tài nguyên mở trước.

~~~mermaid
flowchart TD
    A["Mở first"] --> B["Mở second"]
    B --> C["Mở third"]
    C --> D["Thực hiện công việc"]
    D --> E["Đóng third"]
    E --> F["Đóng second"]
    F --> G["Đóng first"]
~~~

### 3.3. Nếu khởi tạo một resource thất bại

Ví dụ:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    performWork();
}
~~~

Nếu `openThird()` ném exception:

- `first` đã được mở nên phải đóng.
- `second` đã được mở nên phải đóng.
- `third` chưa khởi tạo thành công nên không có instance để đóng.
- Exception từ `openThird()` được giữ làm exception chính.
- Exception phát sinh khi đóng `second` hoặc `first` được thêm vào suppressed list của exception chính.

Đây là một lợi ích quan trọng của try-with-resources: cleanup các resource đã mở vẫn diễn ra ngay cả khi quá trình khởi tạo chuỗi tài nguyên bị gián đoạn.

### 3.4. Nhiều resource trong một try

Có thể khai báo nhiều resource trong cùng một header:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

`output` được đóng trước `input` vì nó được khai báo sau. Mỗi resource được đóng một lần bởi logic try-with-resources khi phạm vi kết thúc.

Nếu thứ tự đóng có ý nghĩa nghiệp vụ, hãy khai báo theo thứ tự mở và dependency mong muốn.

### 3.5. Dùng biến đã có sẵn — Java 9 trở lên

Từ Java 9, try-with-resources cho phép dùng biến đã khai báo bên ngoài nếu biến đó là final hoặc effectively final:

~~~java
BufferedReader reader = Files.newBufferedReader(Path.of("input.txt"));

try (reader) {
    System.out.println(reader.readLine());
}
~~~

Trong ví dụ, `reader` không được gán lại sau khi khởi tạo. Cú pháp này tiện khi resource được truyền vào hoặc được chuẩn bị trước.

Ở Java 7/8, cần khai báo biến resource trong header hoặc dùng cách quản lý phù hợp với phiên bản source target.

### 3.6. Resource null

Nếu biểu thức resource đánh giá thành `null`, try-with-resources bỏ qua thao tác close cho resource đó. Điều này hữu ích khi resource là optional, nhưng không nên dùng null để che giấu lỗi khởi tạo hoặc trạng thái không hợp lệ.

## 4. Cách try-with-resources xử lý exception

### 4.1. Exception chính và exception khi đóng

Một khối try-with-resources có thể phát sinh exception từ hai nơi:

- Phần thân try hoặc quá trình khởi tạo resource.
- Method `close()` khi JVM tự động đóng resource.

Nếu phần thân đã ném exception và close cũng ném exception, exception từ phần thân được giữ làm exception chính. Exception từ close được gắn vào exception chính dưới dạng suppressed exception.

Ví dụ:

~~~java
try (Resource resource = new Resource()) {
    throw new IOException("Lỗi khi xử lý dữ liệu");
}
~~~

Giả sử `resource.close()` cũng ném `IOException("Lỗi khi đóng")`. Exception được caller nhận là lỗi xử lý dữ liệu; lỗi đóng được lưu trong `getSuppressed()`.

### 4.2. Vì sao không để close exception che exception chính?

Giả sử code đang đọc file và lỗi định dạng xảy ra trong phần thân. Sau đó đóng stream lại lỗi do filesystem hoặc thiết bị. Nếu exception đóng thay thế exception xử lý dữ liệu, người vận hành có thể mất nguyên nhân khiến tác vụ thất bại ban đầu.

Try-with-resources giữ exception chính và bảo toàn lỗi cleanup như thông tin bổ sung. Điều này giúp chẩn đoán cả lỗi nghiệp vụ lẫn lỗi giải phóng tài nguyên.

### 4.3. Đọc suppressed exceptions

`Throwable` cung cấp `getSuppressed()`:

~~~java
try (Resource resource = new Resource()) {
    throw new IOException("Primary failure");
} catch (IOException primary) {
    System.err.println("Primary: " + primary.getMessage());

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Suppressed: " + suppressed.getMessage());
    }
}
~~~

Kết quả minh họa:

~~~text
Primary: Primary failure
Suppressed: Close failure
~~~

Một exception có thể có nhiều suppressed exception nếu nhiều resource cùng ném lỗi khi đóng.

### 4.4. Khi phần thân không ném exception nhưng close thất bại

Nếu phần thân hoàn tất bình thường nhưng `close()` ném exception, exception đóng sẽ được ném ra khỏi try-with-resources và trở thành exception mà caller cần xử lý.

~~~java
try (Resource resource = new Resource()) {
    resource.use();
} catch (IOException closeFailure) {
    // Xử lý lỗi phát sinh trong quá trình đóng.
}
~~~

Nếu có nhiều resource và nhiều thao tác close cùng thất bại, resource được đóng đầu tiên trong thứ tự đóng ngược sẽ tạo exception được ném ra; lỗi close tiếp theo được gắn vào exception đó dưới dạng suppressed exception.

### 4.5. Khi khởi tạo resource thất bại

Nếu một resource trong header ném exception khi khởi tạo, exception khởi tạo là exception chính. Những resource đã khởi tạo thành công trước đó vẫn được đóng. Lỗi close trong quá trình cleanup được suppressed vào exception khởi tạo.

### 4.6. Sơ đồ exception flow

~~~mermaid
flowchart TD
    A["Khởi tạo resource và chạy thân try"] --> B{"Có exception chính?"}
    B -->|Không| C["Đóng resource"]
    C --> D{"close ném exception?"}
    D -->|Không| E["Tiếp tục bình thường"]
    D -->|Có| F["Ném exception từ close"]
    B -->|Có| G["Giữ exception chính"]
    G --> H["Đóng các resource theo thứ tự ngược"]
    H --> I{"close ném exception?"}
    I -->|Có| J["Gắn lỗi close vào getSuppressed()"]
    I -->|Không| K["Tiếp tục cleanup"]
    J --> K
    K --> L["Ném lại exception chính"]
~~~

Sơ đồ thể hiện semantics tổng quát. Compiler có thể sinh bytecode và biến tạm khác nhau theo phiên bản, nhưng hành vi quan sát được tuân theo quy tắc của ngôn ngữ.

## 5. Mô hình hóa try-with-resources bằng finally

### 5.1. Ý tưởng triển khai

Try-with-resources tương đương về mặt semantics với logic:

1. Giữ reference tới resource.
2. Theo dõi exception chính nếu có.
3. Trong cleanup, gọi close.
4. Nếu đã có exception chính, gắn exception đóng vào suppressed list.
5. Nếu chưa có exception chính, ném exception đóng.

Pseudo-code đơn giản cho một resource:

~~~java
Resource resource = open();
Throwable primary = null;

try {
    performWork(resource);
} catch (Throwable failure) {
    primary = failure;
    throw failure;
} finally {
    if (resource != null) {
        if (primary != null) {
            try {
                resource.close();
            } catch (Throwable closeFailure) {
                primary.addSuppressed(closeFailure);
            }
        } else {
            resource.close();
        }
    }
}
~~~

Đây là pseudo-code minh họa semantics, không phải bản dịch Java hoàn chỉnh có thể biên dịch trong mọi chữ ký method. Compiler xử lý chi tiết checked exception, rethrow analysis và nhiều resource.

### 5.2. finally thủ công dễ mắc lỗi

Cách viết sau có thể làm mất exception chính:

~~~java
Resource resource = open();

try {
    performWork(resource);
} finally {
    resource.close();
}
~~~

Nếu `performWork()` ném exception A rồi `close()` ném exception B, exception B có thể thay thế exception A trong luồng thoát. Người gọi không còn thấy nguyên nhân ban đầu theo cách mong muốn.

Try-with-resources tự thực hiện quy tắc suppressed exception, nên phù hợp hơn cho các resource triển khai `AutoCloseable`.

### 5.3. finally vẫn hữu ích cho cleanup không phải resource

Không phải mọi cleanup đều cần `AutoCloseable`. `finally` vẫn phù hợp cho:

- Khôi phục trạng thái tạm thời.
- Giải phóng một lock khi API không cung cấp resource wrapper.
- Reset context hoặc ThreadLocal.
- Cleanup logic không biểu diễn tự nhiên bằng `close()`.

Với lock, có thể dùng `try/finally`:

~~~java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Nếu muốn dùng try-with-resources cho lock, cần wrapper có semantics rõ ràng và tránh che giấu ownership/thread affinity của lock.

## 6. Thiết kế class triển khai AutoCloseable

### 6.1. Một resource tối giản

~~~java
import java.io.IOException;

public final class ManagedResource implements AutoCloseable {
    private boolean closed;

    public void use() throws IOException {
        if (closed) {
            throw new IOException("Resource is already closed");
        }

        System.out.println("Using resource");
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }

        closed = true;
        releaseUnderlyingResource();
    }

    private void releaseUnderlyingResource() throws IOException {
        System.out.println("Releasing underlying resource");
    }
}
~~~

Ví dụ cho thấy implementation có trạng thái đóng và không cho dùng sau khi đóng. Trong class thực tế, `releaseUnderlyingResource()` sẽ gọi API giải phóng handle/file/socket hoặc tài nguyên tương ứng.

Đặt trạng thái đóng trước hay sau khi release phụ thuộc semantics của resource. Nếu release thất bại và có thể retry, implementation phải định nghĩa trạng thái phù hợp thay vì đặt cờ một cách máy móc.

### 6.2. Đóng nhiều thành phần nội bộ

Một resource wrapper có thể sở hữu nhiều resource con. Khi đóng, nó cần cố gắng giải phóng tất cả thành phần, ngay cả khi một thành phần đóng thất bại.

~~~java
@Override
public void close() throws Exception {
    Exception failure = null;

    try {
        closeReader();
    } catch (Exception ex) {
        failure = ex;
    }

    try {
        closeWriter();
    } catch (Exception ex) {
        if (failure == null) {
            failure = ex;
        } else {
            failure.addSuppressed(ex);
        }
    }

    if (failure != null) {
        throw failure;
    }
}
~~~

Ví dụ minh họa chính sách cleanup. Thứ tự reader/writer phải phù hợp dependency thực tế. Trong code production, nên dùng cấu trúc rõ ràng, giữ đúng kiểu exception và tránh bắt quá rộng nếu không cần thiết.

Nếu các resource con đã được khai báo trong try-with-resources, có thể để ngôn ngữ quản lý thứ tự đóng thay vì tự viết logic suppressed thủ công.

### 6.3. Idempotence và trạng thái đóng

Đóng lặp có thể xảy ra do nhiều lớp cùng nghĩ mình sở hữu resource. Cần giải quyết ownership trước; việc close idempotent chỉ là lớp bảo vệ bổ sung.

- Với `Closeable`, hợp đồng yêu cầu gọi close lần nữa không tạo tác dụng thêm.
- Với `AutoCloseable` nói chung, idempotence không bắt buộc.
- Nếu implementation cho phép đóng lặp, cần bảo đảm không giải phóng native handle hai lần.
- Nếu đóng lặp là lỗi, hãy nêu rõ trong tài liệu API và dùng exception phù hợp.

### 6.4. Thread safety

Không phải resource nào cũng cho phép nhiều thread đồng thời gọi use/close. Nếu close có thể chạy trong khi thread khác đang dùng, class phải xác định chính sách:

- Không hỗ trợ concurrent close/use.
- Đồng bộ việc đóng với thao tác đang chạy.
- Có state machine để ngăn use sau close.
- Giao ownership cho một thread hoặc component.

Một cờ boolean đơn giản không tự bảo đảm thread safety. Nếu cần, dùng synchronization hoặc cơ chế lifecycle phù hợp.

### 6.5. close nên giải phóng tài nguyên, không thực hiện công việc nghiệp vụ bất ngờ

close thường là nơi flush và release theo contract của resource, nhưng không nên bất ngờ commit transaction, ghi thêm dữ liệu nghiệp vụ hoặc thực hiện thao tác dài không được mô tả.

Đối với transaction, nên gọi commit/rollback tường minh theo kết quả công việc rồi đóng connection trong try-with-resources.

## 7. Ví dụ thực tế với file và stream

### 7.1. Đọc file

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadFile {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("input.txt");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
~~~

`BufferedReader` triển khai `Closeable`, vì vậy nó dùng được trong try-with-resources. Khi vòng lặp kết thúc hoặc ném exception, reader được đóng.

### 7.2. Copy stream

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class CopyFile {
    public static void copy(Path source, Path target) throws IOException {
        try (InputStream input = Files.newInputStream(source);
             OutputStream output = Files.newOutputStream(target)) {
            input.transferTo(output);
        }
    }
}
~~~

`output` được đóng trước `input`. Nếu copy ném exception, cả hai stream vẫn được đóng. Nếu cả copy và close cùng lỗi, lỗi copy là exception chính, lỗi đóng được suppressed.

### 7.3. Flush và close

Một số output stream buffer dữ liệu. `close()` thường thực hiện flush cần thiết trước khi giải phóng resource theo contract của implementation. Nếu ứng dụng cần phát hiện lỗi ghi, hãy để exception từ close được truyền hoặc xử lý rõ ràng.

Không nên nuốt lỗi close của output stream vì dữ liệu có thể chưa được ghi thành công tới đích.

## 8. Ví dụ JDBC và database resource

### 8.1. Connection, Statement và ResultSet

JDBC định nghĩa các resource như `Connection`, `Statement`, `PreparedStatement` và `ResultSet` có thể được đóng. Các interface JDBC này hỗ trợ try-with-resources.

Ví dụ:

~~~java
String sql = "SELECT id, name FROM customer WHERE active = ?";

try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                long id = resultSet.getLong("id");
                String name = resultSet.getString("name");
                System.out.println(id + ": " + name);
            }
        }
    }
}
~~~

Thứ tự đóng là:

1. ResultSet.
2. PreparedStatement.
3. Connection.

Mỗi resource được đóng trong phạm vi sở hữu của nó. Việc đóng statement/result set trước connection giúp tránh để cursor hoặc statement còn mở sau khi connection kết thúc.

### 8.2. Connection pool

Trong ứng dụng dùng connection pool, `Connection.close()` thường trả connection về pool thay vì đóng socket vật lý ngay lập tức. Caller vẫn phải gọi close để trả lease và cho request khác sử dụng.

Nếu bỏ quên close, pool có thể cạn connection dù database server vẫn hoạt động bình thường.

### 8.3. Transaction không tự commit khi close

Try-with-resources bảo đảm gọi close. Nó không tự quyết định transaction thành công hay thất bại.

Ví dụ quản lý transaction tường minh:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        performDatabaseWork(connection);
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

Đây là mẫu khái niệm. Trong code thực tế cần cân nhắc trạng thái connection, exception translation, rollback policy và transaction manager của framework.

Nếu dùng Spring hoặc một transaction manager khác, không tự ý trộn việc quản lý transaction thủ công với transaction boundary do framework sở hữu.

### 8.4. Xử lý exception JDBC

Các exception từ query, rollback và close có thể cùng xuất hiện. Giữ lỗi nghiệp vụ/database chính và bảo toàn lỗi rollback/close dưới dạng suppressed hoặc exception cause theo policy của tầng persistence.

Khi log, ghi cả stack trace chính và suppressed exceptions. Chỉ log message của exception chính có thể bỏ sót lỗi cleanup quan trọng.

## 9. Suppressed exception chi tiết hơn

### 9.1. Throwable.getSuppressed()

Mỗi `Throwable` có thể chứa danh sách exception bị suppressed. Có thể đọc chúng:

~~~java
static void logFailure(Throwable failure) {
    System.err.println("Primary failure:");
    failure.printStackTrace(System.err);

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Suppressed failure:");
        suppressed.printStackTrace(System.err);
    }
}
~~~

Khi log, tránh chỉ in `getMessage()` vì message có thể không chứa stack hoặc ngữ cảnh đủ để chẩn đoán.

### 9.2. Nhiều close exception

Giả sử ba resource được mở theo thứ tự A, B, C. Khi đóng theo thứ tự C, B, A:

- Nếu body đã ném exception P, P là primary.
- Nếu C.close() ném C1, C1 được suppressed vào P.
- Nếu B.close() ném B1, B1 cũng được suppressed vào P.
- Nếu A.close() ném A1, A1 cũng được suppressed vào P.
- Cuối cùng P được ném ra.

Nếu body không ném exception:

- Nếu C.close() ném C1, C1 trở thành exception được ném ra.
- Nếu B.close() và A.close() cũng ném lỗi, chúng được suppressed vào C1.

### 9.3. Suppression có thể bị tắt

Một subclass của `Throwable` có thể được khởi tạo với suppression disabled thông qua constructor phù hợp. Khi đó, `addSuppressed()` không lưu các exception mới và `getSuppressed()` trả về mảng rỗng.

Đây là trường hợp đặc biệt khi thiết kế custom exception. Với exception thông thường, suppression được bật.

### 9.4. Không tự suppressed một exception vào chính nó

`Throwable.addSuppressed()` không cho phép một throwable tự suppress chính nó; thao tác đó ném `IllegalArgumentException`. Khi tự viết cleanup logic, tránh trường hợp primary và close failure thực chất là cùng một object exception.

Try-with-resources do compiler sinh ra xử lý theo semantics của ngôn ngữ, nhưng code quản lý exception thủ công vẫn phải chú ý quy tắc này.

### 9.5. Suppressed khác cause

| Quan hệ | Ý nghĩa | API |
|---|---|---|
| Cause | Exception hiện tại xảy ra do một nguyên nhân khác | `getCause()` / `initCause()` |
| Suppressed | Exception phụ phát sinh trong quá trình xử lý/cleanup | `getSuppressed()` / `addSuppressed()` |

Không dùng suppressed thay cho cause để biểu diễn nguyên nhân gốc. Hai quan hệ có ý nghĩa khác nhau trong cây exception.

## 10. Kết hợp try-with-resources với catch và finally

### 10.1. catch đứng sau try-with-resources

Có thể đặt `catch` sau khối try-with-resources:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
} catch (IOException failure) {
    throw new UncheckedIOException("Cannot read input", failure);
}
~~~

Resource được đóng trước khi exception tới catch bên ngoài. Nếu close cũng lỗi trong lúc body lỗi, suppressed exception vẫn nằm trong exception được catch.

### 10.2. finally chạy sau khi resource đóng

Nếu cấu trúc có cả catch và finally:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
} catch (IOException failure) {
    handle(failure);
} finally {
    restoreContext();
}
~~~

Logic đóng resource của try-with-resources diễn ra trước khi điều khiển chuyển sang catch/finally bên ngoài. Điều này hữu ích khi finally cần chạy sau khi resource đã được giải phóng.

### 10.3. Đừng ném exception mới từ finally một cách vô ý

Nếu catch xử lý exception rồi finally lại ném exception khác, lỗi từ finally có thể che kết quả trước đó. Cần có policy rõ ràng cho cleanup bổ sung trong finally.

Với tài nguyên triển khai `AutoCloseable`, ưu tiên để try-with-resources quản lý close và suppressed exception.

## 11. Resource factory và ownership transfer

### 11.1. Factory trả về resource

Một factory có thể tạo và trả resource:

~~~java
try (InputStream input = resourceFactory.open()) {
    consume(input);
}
~~~

Caller nhận ownership và chịu trách nhiệm đóng theo contract của factory.

### 11.2. Wrapper sở hữu resource con

Nếu một wrapper nhận stream trong constructor và chịu trách nhiệm đóng stream, wrapper có thể triển khai `AutoCloseable` và đóng stream khi wrapper đóng.

Cần ghi rõ constructor nhận ownership hay chỉ mượn resource. Nếu cả caller và wrapper đều nghĩ mình sở hữu, close lặp có thể xảy ra.

### 11.3. Borrowed resource

Một method nhận resource từ caller nhưng chỉ mượn để sử dụng thường không được tự đóng resource đó:

~~~java
void writeReport(OutputStream output) throws IOException {
    // Sử dụng output, nhưng caller vẫn sở hữu và đóng nó.
    output.write("report".getBytes(StandardCharsets.UTF_8));
}
~~~

Caller quản lý lifecycle:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    writeReport(output);
}
~~~

API nên nói rõ resource được mượn hay ownership được chuyển giao. Đây là điều quan trọng khi thiết kế thư viện và service boundary.

## 12. Kiểm thử resource lifecycle

### 12.1. Kiểm tra close được gọi khi hoàn tất bình thường

Tạo fake resource ghi nhận trạng thái đóng:

~~~java
final class TrackingResource implements AutoCloseable {
    boolean closed;

    @Override
    public void close() {
        closed = true;
    }
}
~~~

Test có thể xác nhận `closed` trở thành true sau khi khối try kết thúc.

### 12.2. Kiểm tra close khi body ném exception

Test resource đóng trong trường hợp phần thân ném exception. Xác nhận exception chính được giữ và resource đã đóng.

### 12.3. Kiểm tra suppressed exception

Dùng fake resource có `close()` ném exception. Trong body cũng ném exception. Kiểm tra:

- Exception được catch là exception từ body.
- `getSuppressed()` chứa lỗi close.
- Stack trace và message của cả hai được bảo toàn.

### 12.4. Kiểm tra nhiều resource và thứ tự đóng

Fake resource có thể ghi tên vào list khi close:

~~~java
List<String> closed = new ArrayList<>();

try (TrackingResource first = new TrackingResource("first", closed);
     TrackingResource second = new TrackingResource("second", closed)) {
    // Work
}

// Thứ tự mong đợi: second, first
~~~

Ví dụ cần constructor phù hợp cho fake resource; mục đích là kiểm chứng thứ tự đóng ngược.

### 12.5. Kiểm tra lỗi khởi tạo giữa chừng

Tạo resource thứ nhất thành công và resource thứ hai ném exception trong factory. Xác nhận resource thứ nhất vẫn được đóng và exception khởi tạo được giữ làm primary.

### 12.6. Kiểm tra không đóng resource mượn

Nếu method chỉ mượn stream/connection, test phải xác nhận method không đóng resource của caller. Caller đóng sau khi method trả về.

## 13. Chẩn đoán lỗi trong production

### 13.1. Cạn connection pool

Triệu chứng:

- Request chờ lấy connection lâu.
- Pool active connection tăng và idle connection giảm.
- Timeout khi borrow connection.
- Số connection không giảm sau khi request hoàn tất.

Hướng điều tra:

1. Xác định code path mở connection.
2. Kiểm tra mọi nhánh đều đóng connection.
3. Kiểm tra exception/return path có bỏ qua cleanup không.
4. Kiểm tra transaction bị giữ lâu.
5. Dùng pool metrics và leak detection nếu framework hỗ trợ.
6. Kiểm tra thread dump khi request đang chờ connection.

### 13.2. Cạn file descriptor/socket

Triệu chứng:

- Lỗi mở file/socket.
- Số open descriptor tăng liên tục.
- Network connection ở trạng thái bất thường.
- Process không thể tạo thêm socket hoặc file handle.

Hãy kiểm tra ownership, close path, connection lifecycle và resource wrapper. GC không phải cách khắc phục đáng tin cậy cho tài nguyên chưa được đóng.

### 13.3. Lỗi close xuất hiện sau lỗi xử lý chính

Nếu log chỉ hiển thị exception chính, suppressed exception có thể bị bỏ qua. Kiểm tra logger/framework có in toàn bộ throwable hay không. Đảm bảo telemetry không chỉ trích message.

### 13.4. close bị block

Một số close operation có thể chờ I/O, flush hoặc tương tác với remote peer. Nếu thread dump cho thấy nhiều thread bị kẹt trong close:

- Xác định loại resource và implementation.
- Kiểm tra timeout của socket/database/client.
- Kiểm tra close có thể chạy trong thread phù hợp không.
- Xem xét shutdown order và backpressure.
- Không chuyển close sang background thread nếu không có policy ownership và completion rõ ràng.

### 13.5. Native resource không được giải phóng

Wrapper JNI nên triển khai `AutoCloseable` để caller có thể đóng handle tường minh. Không dựa vào finalizer hoặc thời điểm GC để giải phóng native resource.

Nếu resource native có thể được chia sẻ, xác định reference counting hoặc ownership rõ ràng. Đóng hai lần hoặc dùng handle sau khi đóng có thể gây native crash.

## 14. Các lỗi thiết kế thường gặp

### 14.1. Nuốt exception trong close

~~~java
@Override
public void close() {
    try {
        release();
    } catch (Exception ignored) {
        // Bỏ qua lỗi
    }
}
~~~

Nuốt lỗi có thể làm ứng dụng tưởng tài nguyên đã được giải phóng thành công. Nếu close thất bại, cần truyền exception hoặc ghi nhận theo policy được tài liệu hóa.

### 14.2. Dùng finalize để đóng tài nguyên

Finalization không bảo đảm thời điểm chạy, có chi phí và đã bị deprecated for removal trong các JDK hiện đại. Không dùng finalizer làm cơ chế lifecycle chính.

Cleaner có thể hữu ích như biện pháp phòng vệ cho một số wrapper native, nhưng không thay thế close tường minh. Cleaner chạy bất đồng bộ và không cung cấp thời điểm cleanup xác định.

### 14.3. Đóng resource mà caller vẫn đang sử dụng

Một component không nên đóng resource mượn từ caller nếu contract không chuyển ownership. Đóng nhầm có thể làm code phía caller gặp lỗi khó tái hiện.

### 14.4. Đóng resource hai lần từ hai chủ sở hữu

Hai lớp cùng sở hữu một stream/connection dẫn tới double close hoặc trạng thái không nhất quán. Thiết kế ownership transfer hoặc borrowed reference rõ ràng.

### 14.5. Dùng try-with-resources cho đối tượng không nên đóng ở scope hiện tại

Không phải object nào triển khai AutoCloseable cũng nên được đóng ở bất kỳ method nào đang sử dụng nó. Ví dụ connection được transaction manager quản lý có thể không thuộc quyền đóng trực tiếp của method. Tuân theo ownership contract của framework.

### 14.6. Tự bắt Throwable rồi tiếp tục chạy

Bắt `Throwable` trong cleanup code có thể bắt cả lỗi nghiêm trọng của VM hoặc lỗi mà ứng dụng không thể phục hồi. Try-with-resources xử lý cleanup theo ngôn ngữ; code ứng dụng chỉ nên bắt loại exception mà nó có thể xử lý.

## 15. Checklist sử dụng AutoCloseable và try-with-resources

- [ ] Tài nguyên có API close/dispose rõ ràng?
- [ ] Class triển khai `AutoCloseable` hoặc `Closeable` đúng hợp đồng?
- [ ] Ownership thuộc caller hay callee?
- [ ] Resource được khai báo ngay tại nơi bắt đầu sở hữu?
- [ ] Tất cả resource được đóng khi return hoặc exception?
- [ ] Nhiều resource được khai báo theo dependency để đóng đúng thứ tự ngược?
- [ ] Nếu khởi tạo resource sau thất bại, resource trước vẫn được đóng?
- [ ] Exception chính được giữ lại khi close cũng thất bại?
- [ ] Suppressed exceptions được log/quan sát?
- [ ] close có thể gọi nhiều lần không, và contract có nói rõ?
- [ ] close có thread-safe hoặc có giới hạn thread ownership không?
- [ ] Database transaction commit/rollback được quản lý tường minh?
- [ ] Resource mượn từ caller không bị đóng nhầm?
- [ ] Test bao gồm normal exit, body failure, close failure và init failure?
- [ ] Production metrics có thể phát hiện resource exhaustion hoặc leak?

## 16. Những nhầm lẫn cần tránh

1. **Cho rằng GC sẽ đóng file/socket ngay khi object không còn được dùng.** GC quản lý heap memory, không bảo đảm thời điểm đóng external resource.
2. **Cho rằng chỉ triển khai AutoCloseable là tài nguyên tự đóng.** Caller phải dùng try-with-resources hoặc gọi close.
3. **Cho rằng AutoCloseable và Closeable có cùng exception contract.** AutoCloseable cho phép Exception; Closeable thu hẹp xuống IOException.
4. **Cho rằng mọi AutoCloseable đều bắt buộc idempotent.** Hợp đồng chung không yêu cầu; Closeable có yêu cầu đóng lặp không tạo tác dụng thêm.
5. **Cho rằng resource được đóng theo thứ tự khai báo.** Chúng được đóng theo thứ tự ngược.
6. **Cho rằng resource thứ hai khởi tạo thất bại thì resource thứ nhất bị bỏ quên.** Try-with-resources vẫn đóng những resource đã khởi tạo thành công.
7. **Cho rằng close exception luôn thay thế body exception.** Khi body đã lỗi, close exception được suppressed.
8. **Cho rằng close exception luôn bị bỏ qua.** Nếu body không lỗi, lỗi close được ném ra.
9. **Cho rằng suppressed exception giống cause.** Cause và suppressed thể hiện hai quan hệ khác nhau.
10. **Cho rằng getMessage() hiển thị mọi lỗi cleanup.** Phải xem stack trace và getSuppressed().
11. **Cho rằng finally thủ công luôn tương đương try-with-resources.** finally có thể che exception chính nếu close ném lỗi.
12. **Cho rằng Connection.close() luôn đóng socket vật lý.** Với pool, nó thường trả connection về pool.
13. **Cho rằng close connection tự commit transaction.** Commit/rollback cần policy riêng.
14. **Cho rằng method nhận resource phải đóng nó.** Nếu chỉ mượn resource, ownership vẫn thuộc caller.
15. **Cho rằng bỏ reference class là đủ để giải phóng native handle.** Native resource cần release tường minh.
16. **Cho rằng Cleaner hoặc finalizer thay thế try-with-resources.** Chúng không cung cấp cleanup xác định theo scope.
17. **Cho rằng close luôn nhanh và không block.** Một số resource cần flush hoặc giao tiếp với OS/remote peer.
18. **Cho rằng nhiều thread có thể đồng thời close/use resource an toàn.** Thread safety phụ thuộc implementation và ownership contract.

## Kết luận

`AutoCloseable` cung cấp hợp đồng đóng tài nguyên; `Closeable` là biến thể cho I/O với `IOException` và yêu cầu close idempotent. Try-with-resources gọi close tự động khi rời scope, đóng nhiều resource theo thứ tự ngược và vẫn cleanup những resource đã mở nếu bước khởi tạo sau thất bại.

Khi body hoặc resource initialization đã ném exception, exception đó được giữ làm primary; lỗi phát sinh trong close được gắn vào `getSuppressed()`. Nếu body hoàn tất bình thường nhưng close thất bại, exception close được truyền ra caller. Quy tắc này bảo toàn nguyên nhân chính mà vẫn giữ thông tin về cleanup failure.

Hãy xác định ownership trước khi dùng try-with-resources: resource do method mở thường được method đóng; resource mượn từ caller vẫn thuộc caller. Với JDBC, đóng connection trả lease về pool nhưng transaction vẫn cần commit/rollback tường minh. Với JNI, close phải giải phóng native handle đúng contract. Kết hợp try-with-resources, exception logging và test lifecycle để tránh cạn tài nguyên và giữ đầy đủ bằng chứng khi cleanup thất bại.
