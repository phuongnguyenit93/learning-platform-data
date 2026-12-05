# finally và xử lý lỗi thu hồi không che mất lỗi gốc

Một ứng dụng Java thường mở file, stream, socket, connection, lock, buffer hoặc tài nguyên do thư viện bên ngoài quản lý. Những tài nguyên này cần được thu hồi đúng lúc, kể cả khi xử lý thành công, gặp exception hoặc bị hủy giữa chừng. Nếu cleanup không chạy, ứng dụng có thể giữ file descriptor, connection hoặc lock quá lâu, làm cạn tài nguyên và khiến các request khác bị nghẽn.

Khó khăn xuất hiện khi chính thao tác thu hồi cũng thất bại. Ví dụ, phần đọc dữ liệu ném IOException, sau đó close() lại ném thêm một IOException. Nếu code dùng finally và để lỗi đóng tài nguyên thoát ra trực tiếp, lỗi cleanup có thể thay thế lỗi đọc ban đầu. Khi đó, thông tin quan trọng nhất về nguyên nhân công việc thất bại bị mất.

Bài học này thuộc module RUNTIME_RESOURCE_MANAGEMENT, tập trung vào vòng đời cấp phát và thu hồi CPU, heap/off-heap, thread, file, socket, connection pool và buffer. Mục tiêu là hiểu đúng vai trò của finally, cách dùng try-with-resources, cơ chế suppressed exception và cách giữ nguyên lỗi gốc trong khi vẫn ghi nhận lỗi thu hồi.

## 1. Vì sao phải thu hồi tài nguyên trong mọi đường đi?

Garbage Collector tự động thu hồi object trên heap khi object không còn được tham chiếu, nhưng không bảo đảm tài nguyên bên ngoài được giải phóng đúng thời điểm. Một object đại diện cho file hoặc socket có thể vẫn tồn tại trong heap sau khi ứng dụng đã ngừng sử dụng tài nguyên đó. Việc chờ GC chạy để đóng file, socket hoặc connection là không an toàn.

Một số tài nguyên cần được thu hồi tường minh:

| Tài nguyên | Hành động thu hồi thường gặp | Rủi ro khi bỏ sót |
|---|---|---|
| File/input/output stream | close() | Cạn file descriptor, dữ liệu chưa được flush |
| Socket và network stream | Đóng socket/stream | Giữ kết nối, buffer và tài nguyên hệ điều hành |
| Database connection | Trả connection về pool bằng close() | Pool cạn, request khác phải chờ hoặc timeout |
| Lock | unlock() | Thread khác bị chặn vô thời hạn |
| Semaphore permit | release() | Capacity bị giữ giả tạo, công việc sau không lấy được permit |
| Buffer thuê từ pool | Trả buffer về pool hoặc release | Tăng bộ nhớ bị giữ, làm pool cạn |
| Transaction | Commit hoặc rollback theo kết quả | Giữ lock/database resource hoặc trạng thái chưa nhất quán |

Thu hồi tài nguyên cần diễn ra cả khi thân xử lý ném exception. Nếu chỉ gọi close() ở cuối luồng thành công, mọi đường lỗi đều có nguy cơ rò rỉ. Java cung cấp finally và try-with-resources để đảm bảo cleanup được thực hiện khi luồng điều khiển rời khỏi vùng try.

## 2. Cơ chế hoạt động của finally

Khối finally được thực thi khi luồng điều khiển rời khỏi khối try hoặc catch, dù kết thúc bình thường hay do exception. Nó phù hợp với các hành động cleanup cần chạy sau khi xử lý.

Ví dụ:

~~~java
Lock lock = new ReentrantLock();
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Nếu updateSharedState() ném exception, unlock() vẫn được gọi. Đây là cách bảo đảm lock được nhả sau khi đã lấy thành công.

Tuy nhiên, finally không tự động bảo toàn exception. Nếu cleanup trong finally ném exception mới, exception mới có thể thay thế exception đang được truyền ra từ try hoặc catch.

~~~java
try {
    throw new IOException("Lỗi đọc dữ liệu");
} finally {
    throw new IOException("Lỗi đóng tài nguyên");
}
~~~

Người gọi chỉ nhận được lỗi Lỗi đóng tài nguyên. Lỗi Lỗi đọc dữ liệu đã xảy ra nhưng không còn là exception được ném ra. Đây là lỗi che mất nguyên nhân gốc (exception masking).

Một return trong finally cũng có thể thay thế kết quả trả về hoặc hủy exception:

~~~java
static int readValue() {
    try {
        throw new IllegalStateException("Không đọc được giá trị");
    } finally {
        return 0; // Che mất exception đang được truyền ra.
    }
}
~~~

Vì vậy, không đặt return, break, continue hoặc thao tác ném exception không được kiểm soát trong finally. Khối này nên tập trung vào cleanup có hành vi rõ ràng.

## 3. finally phù hợp với cleanup không phát sinh exception

finally vẫn hữu ích khi thao tác cleanup có tính chất đơn giản, không ném checked exception hoặc không thể thất bại trong điều kiện sử dụng hợp lệ.

Ví dụ nhả permit sau khi đã lấy thành công:

~~~java
Semaphore permits = new Semaphore(5);
if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Đã hết capacity");
}
try {
    processMessage();
} finally {
    permits.release();
}
~~~

Điều quan trọng là chỉ đi vào try/finally sau khi lấy permit thành công. Nếu tryAcquire() trả về false, không được gọi release() vì ứng dụng sẽ tăng số permit vượt capacity ban đầu.

Một ví dụ khác là khôi phục trạng thái thread:

~~~java
boolean interruptedBefore = Thread.currentThread().isInterrupted();
try {
    performOperation();
} finally {
    if (interruptedBefore) {
        Thread.currentThread().interrupt();
    }
}
~~~

Đoạn mã minh họa việc giữ lại cờ interrupt đã có trước đó mà không đọc-xóa nó. Thông thường, không nên tự ý xóa hoặc đặt lại cờ interrupt; đây có thể là tín hiệu hủy công việc từ tầng gọi. Nếu API ném InterruptedException, hãy xử lý theo hợp đồng của tầng gọi và khôi phục cờ khi cần thiết.

Với thao tác cleanup có thể ném exception như đóng file, socket hoặc connection, nên ưu tiên try-with-resources khi tài nguyên triển khai AutoCloseable.

## 4. try-with-resources và AutoCloseable

Từ Java 7, try-with-resources cho phép khai báo tài nguyên ngay trong phần đầu của câu lệnh try. Tài nguyên phải triển khai AutoCloseable; interface Closeable cũng kế thừa AutoCloseable.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    consume(input);
}
~~~

Khi thoát khỏi khối try, Java tự gọi close() cho tài nguyên đã khởi tạo thành công. Việc đóng vẫn diễn ra khi thân xử lý kết thúc bình thường, ném exception hoặc thực hiện return.

Với một tài nguyên, cấu trúc này tương đương về mục đích với việc đặt cleanup trong finally, nhưng có thêm quy tắc xử lý exception được định nghĩa rõ: nếu thân try đã ném exception, lỗi từ close() được gắn vào exception chính dưới dạng suppressed exception.

Một class tài nguyên có thể tự triển khai AutoCloseable:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ReportFile implements AutoCloseable {
    private final BufferedWriter writer;

    ReportFile(Path path) throws IOException {
        this.writer = Files.newBufferedWriter(path);
    }

    void writeLine(String line) throws IOException {
        writer.write(line);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}
~~~

Sau đó sử dụng:

~~~java
import java.nio.file.Paths;

try (ReportFile report = new ReportFile(Paths.get("daily-report.txt"))) {
    report.writeLine("Báo cáo hoàn tất");
}
~~~

Ví dụ chuyển trách nhiệm đóng writer cho ReportFile. Trong ứng dụng thực tế, cần bảo đảm resource object có một chủ sở hữu rõ ràng và không bị đóng đồng thời từ nhiều nơi. Nếu hợp đồng yêu cầu hỗ trợ close lặp, hãy thiết kế trạng thái đóng và đồng bộ hóa phù hợp; không thêm cờ trạng thái đơn giản rồi mặc định rằng thao tác close đã thành công khi nó vừa ném exception.

### 4.1. Quy tắc đóng nhiều tài nguyên

Khi khai báo nhiều tài nguyên trong cùng try-with-resources, Java đóng chúng theo thứ tự ngược với thứ tự khai báo. Điều này hữu ích khi tài nguyên sau phụ thuộc vào tài nguyên trước.

~~~java
try (
    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target)
) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

output được đóng trước, sau đó input. Với nhiều tầng stream hoặc wrapper, hãy khai báo theo thứ tự để việc đóng ngược lại phù hợp với quan hệ phụ thuộc.

Nếu khởi tạo một tài nguyên sau thất bại, các tài nguyên đã khởi tạo thành công trước đó vẫn được đóng. Điều này giúp tránh rò rỉ khi quá trình mở nhiều tài nguyên bị lỗi giữa chừng.

### 4.2. Tài nguyên có sẵn từ trước

Từ Java 9, có thể dùng biến tài nguyên đã được khai báo bên ngoài nếu biến đó là final hoặc effectively final:

~~~java
InputStream input = Files.newInputStream(path);
try (input) {
    consume(input);
}
~~~

Trong Java 7 và Java 8, khai báo trực tiếp tài nguyên trong phần đầu try là cách tương thích phổ biến. Cần kiểm tra phiên bản Java mục tiêu trước khi sử dụng cú pháp Java 9.

## 5. Suppressed exception là gì?

Suppressed exception là exception phụ được lưu trên một exception khác thông qua Throwable.addSuppressed(). Cơ chế này giải quyết trường hợp đã có một lỗi chính nhưng thao tác cleanup cũng thất bại.

Ví dụ:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    throw new IOException("Lỗi khi phân tích nội dung");
}
~~~

Giả sử thân xử lý ném IOException và input.close() cũng ném IOException. Khi đó:

- Exception từ thân xử lý là exception chính được ném ra.
- Exception từ close() được gắn vào exception chính bằng addSuppressed().
- Người gọi có thể đọc danh sách exception phụ bằng getSuppressed().

Ví dụ kiểm tra:

~~~java
try {
    readAndProcess();
} catch (IOException primary) {
    System.err.println("Lỗi chính: " + primary.getMessage());
    for (Throwable secondary : primary.getSuppressed()) {
        System.err.println("Lỗi thu hồi: " + secondary.getMessage());
    }
    throw primary;
}
~~~

getCause() và getSuppressed() phục vụ hai mục đích khác nhau:

| Cơ chế | Ý nghĩa |
|---|---|
| getCause() | Nguyên nhân được dùng để tạo hoặc bọc exception hiện tại |
| getSuppressed() | Các exception phụ xảy ra trong quá trình xử lý/thu hồi khi đã có exception khác cần được giữ làm lỗi chính |

Không nên thay lỗi chính bằng lỗi cleanup chỉ vì cleanup xảy ra sau. Lỗi chính thường giải thích vì sao công việc thất bại; lỗi suppressed giải thích vì sao quá trình thu hồi cũng không hoàn tất như mong muốn.

### 5.1. Nhiều lỗi trong quá trình đóng

Với nhiều tài nguyên, Java đóng theo thứ tự ngược khai báo. Nếu thân xử lý đã thất bại, các lỗi phát sinh khi đóng từng tài nguyên sẽ được thêm vào danh sách suppressed của lỗi chính. Nếu thân xử lý thành công nhưng việc đóng tài nguyên đầu tiên thất bại, lỗi đóng đó được ném ra; các lỗi đóng tiếp theo được gắn suppressed vào lỗi đóng đầu tiên.

Thứ tự này giúp giữ lại mọi lỗi cleanup mà không làm mất exception đại diện cho nguyên nhân ban đầu. Khi chẩn đoán, hãy đọc cả stack trace chính lẫn phần Suppressed: do logger hoặc runtime hiển thị.

### 5.2. Không nhầm suppressed với việc bỏ qua lỗi

Suppressed exception không có nghĩa là lỗi cleanup không quan trọng. Nó vẫn được lưu lại và có thể được log hoặc kiểm tra. Điểm khác biệt là nó không thay thế exception chính.

Nếu thân xử lý thành công nhưng close() thất bại, exception từ close() vẫn được ném ra cho người gọi. Không có exception chính nào để ưu tiên trong trường hợp đó.

## 6. finally thủ công khi không dùng được try-with-resources

Một số API cũ không triển khai AutoCloseable, hoặc quy trình cleanup gồm nhiều thao tác đặc thù. Khi đó, có thể phải dùng finally. Nếu cleanup có thể ném exception, cần lưu lỗi chính và gắn lỗi cleanup vào nó.

Ví dụ với JDBC Connection, giả sử thân xử lý chỉ có thể ném SQLException, RuntimeException hoặc Error:

~~~java
static void executeUpdate(Connection connection) throws SQLException {
    Throwable primaryFailure = null;
    try {
        runUpdate(connection);
    } catch (SQLException | RuntimeException | Error failure) {
        primaryFailure = failure;
        throw failure;
    } finally {
        try {
            connection.close();
        } catch (SQLException closeFailure) {
            if (primaryFailure != null) {
                primaryFailure.addSuppressed(closeFailure);
            } else {
                throw closeFailure;
            }
        }
    }
}
~~~

Ở đây, nếu runUpdate() thất bại, lỗi đó vẫn được ném ra và lỗi close() được gắn suppressed. Nếu runUpdate() thành công nhưng close() thất bại, lỗi đóng connection được ném ra vì đó là lỗi duy nhất.

Đây là mẫu minh họa cho tình huống đặc thù. Khi API tài nguyên triển khai AutoCloseable, try-with-resources ngắn hơn và ít có nguy cơ sai sót hơn. Nếu thân xử lý có thêm loại checked exception khác, phải mở rộng khai báo và xử lý tương ứng; không sao chép nguyên mẫu mà không kiểm tra chữ ký phương thức.

### 6.1. Nếu cleanup gồm nhiều bước

Giả sử cần đóng stream, xóa file tạm và trả permit. Mỗi thao tác có thể có hành vi lỗi khác nhau. Cần quyết định:

- Thao tác nào bắt buộc phải chạy dù thao tác trước thất bại?
- Lỗi nào được xem là lỗi chính nếu thân công việc đã thành công?
- Các lỗi cleanup tiếp theo được ghi nhận ở đâu?
- Có thể retry cleanup an toàn không?

Nếu nhiều tài nguyên đều là AutoCloseable, khai báo chúng trong cùng try-with-resources để runtime quản lý thứ tự và suppressed exception. Với thao tác không phải resource, đặt trong finally riêng và bảo đảm một cleanup thất bại không vô tình ngăn các cleanup cần thiết khác chạy.

Không nên viết một khối finally dài với nhiều lệnh có thể ném exception liên tiếp mà không có cơ chế ghi nhận lỗi. Nếu lệnh đầu tiên thất bại, các lệnh sau có thể không chạy.

## 7. Thiết kế close() an toàn

Class sở hữu tài nguyên nên có quy tắc đóng rõ ràng:

1. **Xác định chủ sở hữu:** một thành phần chịu trách nhiệm đóng resource. Các thành phần mượn chỉ sử dụng theo hợp đồng, không tự ý đóng tài nguyên thuộc người khác.
2. **Đóng đúng một lần hoặc hỗ trợ đóng lặp an toàn:** nhiều API yêu cầu idempotent close để tránh lỗi khi cleanup được gọi từ nhiều nhánh. Nếu không hỗ trợ, phải làm rõ hợp đồng và tránh đóng trùng.
3. **Giải phóng tài nguyên con:** nếu class sở hữu nhiều tài nguyên, đóng tất cả tài nguyên cần thiết ngay cả khi một thao tác đóng thất bại; giữ lại các lỗi phụ.
4. **Không nuốt exception:** nếu không thể thu hồi, thông báo cho caller hoặc ghi nhận lỗi theo hợp đồng. Không bắt exception rồi bỏ qua một cách im lặng.
5. **Không thực hiện công việc kéo dài không cần thiết:** close() nên hoàn tất trong thời gian dự đoán được. Nếu cần flush mạng hoặc chờ dịch vụ ngoài, phải có timeout.
6. **Không giả định finalize sẽ thay thế close:** finalization không bảo đảm thời điểm chạy và không phù hợp làm cơ chế quản lý vòng đời tài nguyên.

AutoCloseable.close() có thể khai báo ném Exception; Closeable.close() thường giới hạn ở IOException. Chữ ký nên phản ánh loại lỗi cleanup thực tế để caller có thể xử lý phù hợp.

### 7.1. Đóng nhiều tài nguyên bên trong một class

Nếu class đã sở hữu các resource trong field, phương thức close() có thể dùng try-with-resources để đóng chúng và tận dụng suppressed exception:

~~~java
final class DualStream implements AutoCloseable {
    private final InputStream first;
    private final InputStream second;

    DualStream(InputStream first, InputStream second) {
        this.first = first;
        this.second = second;
    }

    @Override
    public void close() throws IOException {
        try (InputStream firstResource = first;
             InputStream secondResource = second) {
            // Các resource được đóng khi rời khỏi khối này.
        }
    }
}
~~~

Ví dụ giả định constructor nhận quyền sở hữu cả hai stream. Nếu constructor tự mở stream thứ nhất rồi mở stream thứ hai và lần mở thứ hai thất bại, constructor phải đóng stream thứ nhất trước khi ném lỗi ra; nếu việc đóng đó cũng thất bại, hãy gắn lỗi đóng vào lỗi khởi tạo bằng addSuppressed(). Không để hai chủ sở hữu cùng chịu trách nhiệm đóng một resource.

## 8. JDBC: đóng connection mà không làm mất lỗi SQL

JDBC là ví dụ phổ biến vì Connection, Statement và ResultSet đều có thể được đóng. Với các implementation JDBC hiện đại, chúng triển khai AutoCloseable, vì vậy có thể dùng try-with-resources:

Giả sử dataSource, orderId và hàm mapOrder đã được cung cấp trong lớp đang xử lý:

~~~java
String sql = "SELECT id, status FROM orders WHERE id = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return mapOrder(resultSet);
        }
    }
}
~~~

Các tài nguyên được đóng theo thứ tự ngược: ResultSet, PreparedStatement, rồi Connection. Khi dùng connection pool, gọi close() trên connection thường trả connection về pool; nó không nhất thiết đóng socket vật lý ngay lập tức.

Không giữ connection trong lúc xử lý dữ liệu không liên quan đến database. Lấy connection ngay trước truy vấn và trả lại ngay sau khi hoàn tất giúp giảm thời gian chiếm slot của pool.

Nếu cần transaction:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        performFirstChange(connection);
        performSecondChange(connection);
        connection.commit();
    } catch (SQLException | RuntimeException | Error failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ trên minh họa việc giữ lỗi thao tác làm lỗi chính nếu rollback cũng thất bại. Khi khối ngoài kết thúc, try-with-resources tiếp tục đóng connection; nếu close cũng lỗi trong khi exception đang được truyền ra, lỗi đóng được suppressed. Trong hệ thống thực tế, cần xử lý thêm chính sách transaction timeout, trạng thái connection không xác định và retry theo tính idempotent của nghiệp vụ.

## 9. Khi nào nên bắt và log lỗi cleanup?

Không phải lỗi cleanup nào cũng có cùng mức độ ảnh hưởng. Một số lỗi đóng file tạm có thể được ghi nhận và xử lý sau; lỗi trả connection hoặc giải phóng lock có thể làm cạn pool hoặc gây nghẽn. Quyết định xử lý cần dựa trên hợp đồng của tài nguyên.

Nguyên tắc thực tế:

- Nếu cleanup thất bại và không có lỗi chính, hãy để lỗi cleanup được báo cho caller hoặc chuyển thành lỗi nghiệp vụ có nguyên nhân đầy đủ.
- Nếu đã có lỗi chính, giữ exception đó làm lỗi được ném ra; lưu lỗi cleanup bằng suppressed exception.
- Log exception chính cùng stack trace để giữ ngữ cảnh. Khi cần, ghi thêm các suppressed exception; tránh log cùng một lỗi ở nhiều tầng gây trùng lặp.
- Không log rồi nuốt lỗi nếu caller cần biết thao tác thu hồi thất bại để quyết định retry, đánh dấu resource hỏng hoặc mở circuit.
- Nếu cleanup là best-effort và không ảnh hưởng tính đúng đắn, ghi nhận theo chính sách rõ ràng, có metric và cảnh báo nếu tần suất tăng.

Khi bọc exception, giữ cause:

~~~java
try {
    processFile();
} catch (IOException failure) {
    throw new ReportProcessingException(
            "Không thể tạo báo cáo", failure);
}
~~~

Nếu failure có suppressed exception, chúng vẫn nằm trên object cause được bọc. Công cụ logging có thể hiển thị cause chain và suppressed list; hãy xác minh cấu hình logger không cắt mất phần này.

## 10. Những lỗi triển khai thường gặp

| Cách viết | Vấn đề | Cách xử lý |
|---|---|---|
| Chỉ gọi close() ở cuối nhánh thành công | Exception giữa chừng làm bỏ qua cleanup | Dùng try-with-resources hoặc finally |
| Ném exception mới trong finally | Có thể che mất lỗi trong thân xử lý | Dùng try-with-resources hoặc gắn lỗi cleanup bằng addSuppressed() |
| return trong finally | Thay thế kết quả hoặc hủy exception trước đó | Tránh return/break/continue trong finally |
| Bắt exception từ close() rồi bỏ qua | Mất tín hiệu resource không được thu hồi | Propagate, suppressed hoặc xử lý best-effort có quan sát |
| Đóng cùng resource ở cả try và finally | Đóng hai lần, có thể gây lỗi hoặc hành vi khó đoán | Chỉ định một chủ sở hữu và một đường cleanup |
| Mở nhiều resource nhưng đóng thủ công thiếu một resource | Rò rỉ khi một thao tác đóng thất bại sớm | Khai báo nhiều resource trong try-with-resources |
| Giữ connection trong lúc xử lý không liên quan | Pool bị chiếm lâu và request khác phải chờ | Thu hẹp phạm vi try chứa connection |
| Dựa vào GC/finalize để đóng socket/file | Thời điểm thu hồi không xác định | Đóng tường minh bằng API vòng đời |
| Ghi log suppressed nhưng bỏ exception chính | Mất nguyên nhân trực tiếp của công việc thất bại | Giữ và ném lại lỗi chính |

## 11. Kiểm tra và quan sát vòng đời thu hồi

Để xác nhận cleanup hoạt động đúng, cần kiểm tra cả đường thành công lẫn đường lỗi:

1. Tài nguyên được đóng khi thân xử lý hoàn tất bình thường.
2. Tài nguyên được đóng khi thân xử lý ném checked exception.
3. Tài nguyên được đóng khi thân xử lý ném runtime exception hoặc error.
4. Khi thân xử lý và close cùng thất bại, exception thân xử lý vẫn là lỗi chính và close failure xuất hiện trong getSuppressed().
5. Khi thân xử lý thành công nhưng close thất bại, lỗi close được báo cho caller.
6. Với nhiều tài nguyên, tất cả tài nguyên đã khởi tạo được đóng theo thứ tự ngược khai báo.
7. Không có đường code nào đóng cùng resource hai lần ngoài hợp đồng được thiết kế.

Trong môi trường chạy, theo dõi số connection active/idle/pending, số file descriptor, socket, buffer đang mượn, số lần close thất bại và thời gian thu hồi nếu có. Một số liệu tăng dần sau khi tải giảm có thể cho thấy tài nguyên chưa được trả lại.

Khi điều tra, phân biệt lỗi xử lý nghiệp vụ với lỗi cleanup. Ví dụ, request thất bại do database query nhưng connection cũng không được trả về pool là hai vấn đề riêng; suppressed exception có thể giúp thấy cả hai trong cùng stack trace.

## 12. Checklist lựa chọn cấu trúc cleanup

| Tình huống | Cấu trúc nên dùng |
|---|---|
| File, stream, socket, JDBC resource triển khai AutoCloseable | try-with-resources |
| Nhiều tài nguyên cần đóng theo thứ tự | Nhiều khai báo trong một try-with-resources |
| Nhả lock sau khi đã acquire | try/finally |
| Trả semaphore permit sau khi acquire thành công | try/finally |
| Khôi phục context hoặc trạng thái thread | try/finally, bảo toàn trạng thái trước đó |
| API cũ không triển khai AutoCloseable | try/finally với quy tắc giữ lỗi chính |
| Cleanup có thể thất bại trong khi công việc cũng có thể thất bại | Ưu tiên try-with-resources; nếu thủ công, dùng suppressed exception |
| Cleanup best-effort theo nghiệp vụ | Bắt và ghi nhận lỗi theo chính sách rõ ràng, có metric |

Trước khi viết cleanup, hãy trả lời ba câu hỏi: ai sở hữu tài nguyên, thời điểm nào tài nguyên phải được trả lại, và nếu cleanup thất bại thì exception nào cần được giữ làm lỗi chính? Ba câu hỏi này giúp chọn đúng cấu trúc và tránh che mất nguyên nhân sự cố.

## 13. Tiêu chí hoàn thành

Một triển khai thu hồi tài nguyên đáng tin cậy cần đáp ứng:

- Mọi tài nguyên có chủ sở hữu và ranh giới vòng đời rõ ràng.
- Tài nguyên triển khai AutoCloseable được quản lý bằng try-with-resources khi phù hợp.
- finally luôn chạy cleanup cần thiết và không chứa return hoặc exception tùy tiện có thể che lỗi trước đó.
- Nếu thân xử lý và cleanup cùng thất bại, lỗi thân xử lý vẫn được giữ làm exception chính; lỗi cleanup được lưu trong suppressed list.
- Nếu chỉ cleanup thất bại, lỗi cleanup vẫn được báo cho caller.
- Nhiều tài nguyên được đóng theo thứ tự phù hợp với quan hệ phụ thuộc.
- Không đóng trùng, không nuốt lỗi và không dựa vào GC để thu hồi tài nguyên hệ điều hành.
- Có kiểm tra các đường thành công, exception và lỗi đóng tài nguyên; có metric để phát hiện xu hướng resource không được trả lại.

finally bảo đảm cơ hội chạy cleanup, còn try-with-resources bổ sung quy tắc đóng tài nguyên và bảo toàn exception. Khi hiểu rõ suppressed exception và quyền sở hữu tài nguyên, ứng dụng Java có thể thu hồi file, socket, connection và buffer một cách dự đoán được, đồng thời giữ lại thông tin đầy đủ để chẩn đoán khi cả công việc lẫn quá trình cleanup đều gặp lỗi.
