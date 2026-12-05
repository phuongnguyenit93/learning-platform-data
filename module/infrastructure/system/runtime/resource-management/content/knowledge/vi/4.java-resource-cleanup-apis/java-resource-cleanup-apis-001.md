# Closeable, AutoCloseable và hợp đồng đóng tài nguyên

Trong Java, một đối tượng có thể giữ tài nguyên ngoài heap như file descriptor, socket, kết nối cơ sở dữ liệu, bộ đệm native hoặc handle do thư viện hệ điều hành cấp phát. Garbage Collector quản lý vòng đời của đối tượng Java, nhưng không đảm bảo các tài nguyên bên ngoài được giải phóng đúng thời điểm khi ứng dụng ngừng sử dụng chúng. Vì vậy, những đối tượng sở hữu tài nguyên cần có một cách đóng rõ ràng và có thể kiểm soát.

AutoCloseable và Closeable chuẩn hóa thao tác đó. Chúng cho phép ứng dụng mô tả hành vi giải phóng qua phương thức close() và kết hợp với cú pháp try-with-resources để đóng tài nguyên một cách xác định, kể cả khi thân xử lý phát sinh ngoại lệ. Muốn dùng các API này an toàn, cần hiểu hợp đồng đóng, quyền sở hữu tài nguyên, thứ tự đóng và cách xử lý lỗi trong quá trình cleanup.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, đây là nền tảng để kiểm soát vòng đời file, socket, connection pool lease, stream và các tài nguyên runtime khác, giảm nguy cơ rò rỉ và tránh giữ tài nguyên lâu hơn cần thiết.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò và quan hệ kế thừa giữa AutoCloseable và Closeable.
- Chọn interface phù hợp khi thiết kế một đối tượng sở hữu tài nguyên.
- Mô tả hợp đồng close() về quyền sở hữu, tính lặp an toàn, trạng thái sau đóng và ngoại lệ.
- Sử dụng try-with-resources để đóng một hoặc nhiều tài nguyên đúng thứ tự.
- Hiểu ngoại lệ chính và ngoại lệ bị suppressed khi cả xử lý lẫn đóng tài nguyên đều thất bại.
- Thiết kế wrapper và nhóm tài nguyên mà không đóng nhầm tài nguyên mượn hoặc đóng trùng không cần thiết.
- Kiểm thử vòng đời và phát hiện lỗi cleanup trong ứng dụng.

## 1. Vì sao cần hợp đồng đóng tài nguyên?

Một đối tượng Java có thể trở nên không còn được tham chiếu và đủ điều kiện thu gom, nhưng file descriptor hoặc socket mà nó mở vẫn có thể tồn tại cho tới khi thư viện hoặc hệ điều hành xử lý. Thời điểm đó không phù hợp với yêu cầu vận hành: ứng dụng có thể mở file mới liên tục, giữ kết nối DB quá lâu hoặc làm cạn giới hạn socket trước khi GC chạy.

Ví dụ, nếu mỗi yêu cầu HTTP mở một file nhưng chỉ chờ GC giải phóng stream, số file descriptor đang mở có thể tăng theo tốc độ yêu cầu. Khi tiến trình chạm giới hạn của hệ điều hành, thao tác mở file mới sẽ thất bại dù heap còn nhiều bộ nhớ.

Đóng tài nguyên tường minh mang lại ba lợi ích:

1. **Giải phóng đúng thời điểm:** tài nguyên được trả lại ngay khi phạm vi công việc kết thúc.
2. **Giới hạn thời gian chiếm dụng:** connection, socket, file và buffer không bị giữ ngoài vòng đời cần thiết.
3. **Có thể kiểm chứng:** nhóm phát triển có thể kiểm thử số lần đóng, thứ tự đóng và hành vi khi cleanup thất bại.

close() là một phần của thiết kế vòng đời. Nó không phải một lời nhắc tùy chọn để GC chạy nhanh hơn, và cũng không thay thế việc thiết kế timeout, giới hạn tải hay cơ chế backpressure.

## 2. Quan hệ giữa AutoCloseable và Closeable

Hai interface đều biểu diễn một đối tượng có thao tác đóng. Closeable thuộc gói java.io và mở rộng AutoCloseable.

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}

public interface Closeable extends AutoCloseable {
    void close() throws IOException;
}
~~~

Đoạn mã trên rút gọn chữ ký để làm rõ quan hệ. Closeable thu hẹp kiểu ngoại lệ được khai báo từ Exception xuống IOException, phù hợp với các nguồn hoặc đích dữ liệu có thể gặp lỗi I/O.

| Đặc điểm | AutoCloseable | Closeable |
|---|---|---|
| Gói | java.lang | java.io |
| Quan hệ | Interface cơ sở | Mở rộng AutoCloseable |
| Chữ ký close() | throws Exception | throws IOException |
| Phạm vi | Mọi loại tài nguyên cần đóng | Thường là nguồn hoặc đích dữ liệu |
| Dùng với try-with-resources | Có | Có, vì kế thừa AutoCloseable |
| Tính lặp an toàn | Được khuyến khích mạnh | Hợp đồng Closeable quy định gọi lại trên stream đã đóng không có tác dụng |

### 2.1. Khi nào chọn AutoCloseable?

Chọn AutoCloseable khi đối tượng sở hữu tài nguyên cần được giải phóng nhưng không nhất thiết là một luồng I/O. Ví dụ:

- Một wrapper quản lý handle native.
- Một lease đại diện cho kết nối được mượn từ pool.
- Một session làm việc với thư viện bên ngoài.
- Một nhóm tài nguyên cần đóng cùng nhau.
- Một đối tượng quản lý subscription hoặc đăng ký nhận sự kiện có thao tác hủy đăng ký.

Ví dụ một lease có thể biểu diễn quyền sử dụng tài nguyên trong một khoảng thời gian:

~~~java
public interface ConnectionLease extends AutoCloseable {
    Connection connection();

    @Override
    void close();
}
~~~

Trong thiết kế này, close() có thể trả kết nối về pool thay vì đóng socket vật lý. Hợp đồng phải nói rõ điều đó để người gọi không hiểu nhầm rằng kết nối đã bị hủy.

### 2.2. Khi nào chọn Closeable?

Chọn Closeable khi kiểu đối tượng mô tả nguồn hoặc đích dữ liệu và lỗi đóng thuộc miền I/O. Các lớp stream và reader/writer trong Java thường theo mô hình này.

~~~java
public final class ReportInput implements Closeable {
    private final InputStream input;

    public ReportInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    public int read(byte[] buffer) throws IOException {
        return input.read(buffer);
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
~~~

Ví dụ này giả định ReportInput sở hữu input được truyền vào. Nếu constructor chỉ mượn stream của bên gọi, wrapper không được tự ý đóng stream đó. Quyền sở hữu phải được xác định trong tài liệu API và cách đặt tên phương thức.

### 2.3. Thu hẹp ngoại lệ trong triển khai

AutoCloseable.close() khai báo throws Exception, nhưng một triển khai không cần khai báo rộng như vậy. Hãy khai báo ngoại lệ cụ thể nhất có thể:

~~~java
public final class NativeSession implements AutoCloseable {
    @Override
    public void close() throws NativeResourceException {
        // Giải phóng handle và báo lỗi cleanup theo miền native.
    }
}
~~~

NativeResourceException là ví dụ về ngoại lệ checked riêng của API. Nếu đóng không có khả năng thất bại theo hợp đồng của lớp, có thể triển khai close() không khai báo checked exception. Chữ ký hẹp giúp người dùng API xử lý lỗi chính xác và tránh buộc mọi caller phải bắt Exception.

## 3. Hợp đồng của phương thức close()

Implement AutoCloseable hoặc Closeable mới chỉ cung cấp hình thức API. Một lớp quản lý tài nguyên cần định nghĩa rõ close() thực hiện điều gì, ai có quyền gọi và trạng thái đối tượng thay đổi ra sao.

### 3.1. Quyền sở hữu tài nguyên

Trước khi đóng, cần xác định đối tượng **sở hữu** hay chỉ **mượn** tài nguyên:

- **Owned resource:** đối tượng có trách nhiệm giải phóng tài nguyên và có thể đóng nó khi vòng đời kết thúc.
- **Borrowed resource:** đối tượng chỉ sử dụng tài nguyên do bên khác quản lý; nó không được tự ý kết thúc vòng đời của tài nguyên đó.

Ví dụ, một lớp đọc báo cáo có thể sở hữu stream do chính nó mở từ đường dẫn. Ngược lại, nếu lớp nhận một InputStream do caller truyền vào để đọc tạm thời, cần quy định rõ caller chuyển quyền sở hữu hay chỉ cho mượn.

API có thể làm rõ bằng hai factory riêng:

~~~java
public static ReportReader open(Path path) throws IOException {
    return new ReportReader(Files.newInputStream(path), true);
}

public static ReportReader wrapBorrowed(InputStream input) {
    return new ReportReader(input, false);
}
~~~

Trong ví dụ, tham số true biểu thị lớp sở hữu stream; false biểu thị stream được mượn. Constructor và phương thức close() cần tuân thủ cờ ownership đó. Một lựa chọn khác là tách hai kiểu wrapper để tránh phải mang cờ trạng thái trong cùng lớp.

Quy tắc thực tế: chỉ một thành phần nên chịu trách nhiệm đóng tài nguyên vật lý. Nhiều thành phần có thể dùng tài nguyên, nhưng quyền sở hữu phải được chuyển giao rõ ràng.

### 3.2. Đóng có nghĩa là gì?

Tùy loại tài nguyên, close() có thể:

- Đóng file hoặc socket đang mở.
- Đóng stream và giải phóng tài nguyên nền mà stream sở hữu.
- Trả connection lease về pool.
- Flush dữ liệu còn trong buffer rồi đóng đích ghi.
- Hủy đăng ký listener hoặc subscription.
- Giải phóng handle native hoặc vùng nhớ ngoài heap.
- Ngừng nhận công việc mới và giải phóng các tài nguyên nội bộ theo hợp đồng của lớp.

Không nên để tên close() gây hiểu nhầm. Ví dụ, trả connection về pool khác với đóng kết nối vật lý; ngừng nhận tác vụ khác với chờ toàn bộ tác vụ hoàn tất. Tài liệu API cần nêu rõ hành vi và thời điểm tài nguyên thực sự được trả lại.

### 3.3. Trạng thái sau khi đóng

Hợp đồng cần xác định điều gì xảy ra khi caller tiếp tục dùng đối tượng:

- Phương thức thao tác ném IOException hoặc ngoại lệ trạng thái đã đóng.
- Phương thức trả về kết quả rỗng hoặc giá trị báo đã kết thúc nếu API quy định như vậy.
- Các phương thức chỉ đọc metadata có thể tiếp tục hoạt động nếu không cần tài nguyên nền.

Không để hành vi sau close() phụ thuộc ngẫu nhiên vào implementation. Nếu lớp không cho phép tái sử dụng, hãy mô tả rõ đối tượng đã đóng là trạng thái kết thúc.

### 3.4. Tính idempotent

Một thao tác đóng idempotent có nghĩa là gọi nhiều lần không làm phát sinh thêm tác dụng phụ ngoài lần đóng đầu tiên. Closeable quy định gọi close() trên stream đã đóng không có tác dụng. AutoCloseable không bắt buộc mọi implementation phải idempotent, nhưng tài liệu Java khuyến khích mạnh đặc tính này.

Idempotence hữu ích khi nhiều nhánh điều khiển có thể cùng đi tới cleanup, hoặc khi một lớp wrapper và caller đều có thể đóng trong quá trình xử lý lỗi. Tuy vậy, idempotence không thay thế ownership: nếu hai đối tượng cùng tin rằng mình sở hữu một handle, thiết kế vẫn khó kiểm soát.

Khi triển khai close() nhiều lần, cần xác định:

- Lần gọi thứ hai có luôn an toàn không?
- Nếu lần đầu ném ngoại lệ giữa chừng, lần sau có được phép thử giải phóng tiếp không?
- Nếu hai thread gọi đồng thời, chỉ một thread thực hiện cleanup hay cả hai?
- Trạng thái đóng được cập nhật trước hay sau khi gọi API nền?

Không có một cách đánh dấu closed phù hợp cho mọi tài nguyên. Nếu đánh dấu trước khi giải phóng, lần gọi sau sẽ không thử lại khi thao tác nền thất bại. Nếu chỉ đánh dấu sau khi thành công, hai thread có thể cùng thực hiện cleanup trừ khi có đồng bộ. Hãy chọn hành vi dựa trên semantics của tài nguyên nền và ghi rõ trong hợp đồng.

### 3.5. Thread safety và gọi đồng thời

AutoCloseable không tự đảm bảo một lớp an toàn khi nhiều thread cùng sử dụng hoặc đóng. Tài liệu lớp phải nêu:

- Có cho phép thao tác đồng thời với close() không?
- close() có chờ các thao tác đang chạy hoàn tất không?
- Một thread đóng có làm thread khác đang đọc/ghi nhận lỗi ngay không?
- Nhiều lời gọi close() có được tuần tự hóa không?

Ví dụ, đóng socket có thể làm thao tác đọc/ghi đang chờ kết thúc bằng lỗi. Một wrapper khác có thể chờ tác vụ hoàn tất trước khi đóng. Đây là quyết định thiết kế của lớp, không phải thuộc tính tự động của interface.

### 3.6. Blocking, timeout và interrupt

Đóng tài nguyên có thể cần flush dữ liệu, chờ I/O hoặc đợi tác vụ dừng. Nếu close() có thể block lâu, API phải mô tả điều đó và cân nhắc cung cấp phương thức shutdown có timeout riêng.

Không nên để một thao tác cleanup có thể chờ vô hạn mà không có cơ chế quan sát hoặc kiểm soát. Đặc biệt, tài liệu AutoCloseable khuyến cáo implementation tránh ném InterruptedException, vì ngoại lệ này có thể bị xử lý như ngoại lệ đóng trong try-with-resources và ảnh hưởng trạng thái interrupt của thread. Nếu việc đóng có chờ đợi, cần thiết kế chính sách interrupt rõ ràng, giữ nguyên trạng thái interrupt khi phù hợp và không nuốt tín hiệu hủy.

## 4. Sử dụng try-with-resources

Try-with-resources được giới thiệu từ Java 7. Cấu trúc này tự động gọi close() cho từng resource đã khai báo khi rời khỏi khối try, bất kể khối lệnh kết thúc bình thường hay do ngoại lệ.

~~~java
Path source = Paths.get("input.txt");
Path target = Paths.get("output.txt");

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

Khi khối try kết thúc, output được đóng trước, sau đó input. Thứ tự đóng là ngược với thứ tự khai báo. Điều này hữu ích khi tài nguyên được xây dựng theo quan hệ phụ thuộc: tài nguyên được tạo sau thường phụ thuộc vào tài nguyên được tạo trước.

### 4.1. Khai báo nhiều tài nguyên

Có thể khai báo nhiều resource trong cùng phần đầu try, ngăn cách bằng dấu chấm phẩy. Mỗi resource phải triển khai AutoCloseable.

Ví dụ với JDBC:

~~~java
String sql = "select id, name from customer";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet resultSet = statement.executeQuery()) {

    while (resultSet.next()) {
        long id = resultSet.getLong("id");
        String name = resultSet.getString("name");
        processCustomer(id, name);
    }
}
~~~

Thứ tự đóng là ResultSet, PreparedStatement, rồi Connection. Mỗi tài nguyên được đóng ngay cả khi xử lý một bản ghi phát sinh lỗi. Trong các API pool, Connection.close() thường trả kết nối về pool; cần hiểu hợp đồng của driver hoặc pool đang sử dụng.

### 4.2. Tài nguyên phụ thuộc nhau

Nếu một wrapper sở hữu tài nguyên nền, chỉ cần khai báo wrapper ở try-with-resources:

~~~java
try (BufferedInputStream input =
         new BufferedInputStream(Files.newInputStream(source))) {
    // Đọc dữ liệu.
}
~~~

Khi input.close() được gọi, wrapper đóng stream nền mà nó sở hữu. Không cần khai báo đồng thời stream nền và wrapper nếu điều đó dẫn tới đóng cùng một tài nguyên hai lần. Dù Closeable khuyến khích đóng lặp an toàn, một chủ sở hữu duy nhất giúp vòng đời dễ hiểu hơn.

### 4.3. Khởi tạo tài nguyên có thể thất bại

Các resource trong phần khai báo được khởi tạo từ trái sang phải. Nếu khởi tạo một resource sau thất bại, các resource đã khởi tạo thành công trước đó vẫn được đóng.

Điều này đặc biệt quan trọng khi mở chuỗi tài nguyên phụ thuộc nhau, chẳng hạn mở file trước, tạo parser sau, rồi tạo một reader có buffer. Caller không phải tự viết nhiều nhánh finally để thu hồi các tài nguyên đã mở một phần.

### 4.4. Dùng biến resource đã có

Từ Java 9, try-with-resources cho phép dùng biến đã được khai báo trước nếu biến đó là final hoặc effectively final:

~~~java
InputStream input = Files.newInputStream(source);

try (input) {
    // Đọc dữ liệu.
}
~~~

Ở các phiên bản Java trước đó, khai báo biến ngay trong phần đầu try là cách tương thích phổ biến. Hãy theo chuẩn ngôn ngữ mà dự án đang sử dụng.

## 5. Ngoại lệ khi đóng và suppressed exceptions

Cleanup cũng có thể thất bại. Ví dụ, ghi dữ liệu vào file thành công một phần nhưng lỗi xảy ra khi flush hoặc đóng; socket gặp lỗi khi giải phóng; driver báo lỗi khi trả connection về pool. Một hợp đồng tốt phải bảo toàn thông tin về cả lỗi xử lý chính lẫn lỗi đóng.

### 5.1. Ngoại lệ từ thân try và từ close()

Có hai trường hợp:

1. Thân try kết thúc bình thường nhưng close() ném ngoại lệ: ngoại lệ đóng được truyền ra caller.
2. Thân try đã ném ngoại lệ, sau đó close() cũng thất bại: ngoại lệ từ thân try vẫn là ngoại lệ chính; lỗi đóng được gắn vào danh sách suppressed exceptions.

Ví dụ:

~~~java
try (Resource resource = openResource()) {
    performWork(resource); // Ném WorkException.
}
~~~

Nếu performWork() ném WorkException và resource.close() ném IOException, caller nhận WorkException là ngoại lệ chính. IOException có thể được đọc qua getSuppressed().

~~~java
try {
    useResource();
} catch (Exception failure) {
    for (Throwable suppressed : failure.getSuppressed()) {
        logCleanupFailure(suppressed);
    }
    throw failure;
}
~~~

Đây là ví dụ minh họa cách quan sát suppressed exceptions; trong ứng dụng thực tế, hãy bắt loại ngoại lệ phù hợp với API và chính sách xử lý lỗi của lớp.

### 5.2. Khi nhiều lần đóng đều lỗi

Nếu nhiều resource được khai báo, chúng vẫn được đóng theo thứ tự ngược. Khi thân try thành công nhưng nhiều thao tác đóng thất bại, lỗi từ lần đóng đầu tiên được truyền ra và các lỗi đóng tiếp theo được gắn dưới dạng suppressed. Nếu thân try đã thất bại, lỗi thân try vẫn là ngoại lệ chính và các lỗi đóng được gắn vào nó.

Vì vậy, không nên bỏ qua getSuppressed() khi điều tra lỗi cleanup. Nếu chỉ log ngoại lệ chính, nhóm vận hành có thể bỏ lỡ lỗi giải phóng file, socket hoặc connection xảy ra sau lỗi nghiệp vụ.

### 5.3. Tránh che mất ngoại lệ chính bằng finally

Mẫu thủ công sau có thể làm mất ngoại lệ ban đầu:

~~~java
Resource resource = openResource();
try {
    performWork(resource);
} finally {
    resource.close(); // Có thể che mất lỗi từ performWork().
}
~~~

Nếu cả performWork() và close() đều ném ngoại lệ, lỗi từ finally có thể thay thế lỗi ban đầu. Try-with-resources tự xử lý quan hệ ngoại lệ này và lưu lỗi đóng dưới dạng suppressed.

Khi phải dùng finally vì API không hỗ trợ AutoCloseable, cần chủ động giữ ngoại lệ chính và ghi nhận lỗi cleanup. Không được âm thầm bỏ qua lỗi đóng quan trọng.

## 6. Đóng tài nguyên trong các tình huống thực tế

### 6.1. File và stream

File stream, reader, writer và các wrapper I/O thường triển khai Closeable. Khi kết thúc thao tác, đóng stream sẽ giải phóng file descriptor và tài nguyên nền.

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(Paths.get("customers.csv"))) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

Với writer có buffer, close() thường flush phần dữ liệu còn lại rồi đóng stream. flush() chỉ đẩy dữ liệu đang đệm xuống tầng tiếp theo; nó không thay thế close() và không giải phóng file descriptor.

### 6.2. Socket

Socket thường gắn với tài nguyên hệ điều hành và kết nối mạng. Khi vòng đời phiên giao tiếp kết thúc, cần đóng socket hoặc stream sở hữu socket theo hợp đồng của API. Đóng một phía có thể làm thao tác đọc/ghi đang chờ ở thread khác kết thúc bằng lỗi; cần tính tới điều đó trong thiết kế hủy tác vụ.

Không giữ socket mở chỉ vì đối tượng Java vẫn còn được tham chiếu. Với kết nối lâu dài, hãy xác định chủ sở hữu phiên, timeout idle, heartbeat và điều kiện đóng.

### 6.3. Connection từ pool

Đối với connection pool, Connection.close() thường có nghĩa là trả lease về pool. Không nên tự suy luận rằng socket vật lý bị đóng mỗi lần gọi. Nếu caller quên đóng connection, pool có thể cạn dù DB vẫn khỏe.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("select count(*) from orders");
     ResultSet resultSet = statement.executeQuery()) {

    if (resultSet.next()) {
        long count = resultSet.getLong(1);
        recordOrderCount(count);
    }
}
~~~

Đóng ResultSet và PreparedStatement trước Connection giúp giải phóng tài nguyên phụ thuộc theo đúng thứ tự. Không giữ connection trong khi thực hiện công việc không cần DB như gọi API bên ngoài, chờ người dùng hoặc xử lý tệp lớn.

### 6.4. Buffer và tài nguyên native

Một lớp quản lý direct buffer, native handle hoặc vùng nhớ do thư viện cấp phát có thể triển khai AutoCloseable để cung cấp vòng đời tường minh. Hợp đồng cần nói rõ ai sở hữu vùng nhớ, có thể dùng sau khi đóng không và liệu close() có chờ thao tác native đang chạy hay không.

Không giả định mọi đối tượng buffer đều có thể hoặc cần được giải phóng bằng cách gọi một phương thức công khai giống nhau. Hãy dùng API được thư viện hỗ trợ và tránh dựa vào chi tiết nội bộ không được cam kết.

## 7. Thiết kế lớp sở hữu nhiều tài nguyên

Một lớp cấp cao có thể mở nhiều tài nguyên phụ thuộc nhau. Ví dụ, một reader có thể sở hữu file stream, decoder và buffer. Khi lớp đóng, cần giải phóng các tài nguyên theo thứ tự phù hợp, ngay cả khi một bước cleanup thất bại.

### 7.1. Ưu tiên composition và try-with-resources

Nếu có thể, hãy để một lớp sở hữu tài nguyên nền và để try-with-resources quản lý từng lớp độc lập. Điều này giúp tận dụng cơ chế suppressed exceptions và giảm code cleanup thủ công.

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(Files.newInputStream(path), StandardCharsets.UTF_8))) {
    consume(reader);
}
~~~

Reader ngoài cùng đóng decoder, rồi decoder đóng stream nền mà nó sở hữu. Vì vậy, ví dụ chỉ khai báo wrapper ngoài cùng. Chọn một mô hình ownership nhất quán cho toàn chuỗi và tránh khai báo riêng các delegate đã thuộc quyền sở hữu của wrapper.

### 7.2. Đóng tất cả tài nguyên ngay cả khi một bước thất bại

Nếu tự triển khai một nhóm tài nguyên, đừng dừng cleanup ngay sau lỗi đầu tiên. Những tài nguyên còn lại vẫn cần được đóng. Có thể dùng try-with-resources lồng nhau để giữ thứ tự và cơ chế suppressed tự động:

~~~java
try (FirstResource first = openFirst()) {
    try (SecondResource second = openSecond(first)) {
        try (ThirdResource third = openThird(second)) {
            perform(first, second, third);
        }
    }
}
~~~

Khi một resource được tạo dựa trên resource trước đó, cấu trúc lồng nhau làm quan hệ phụ thuộc dễ thấy. Các resource đã được tạo vẫn được đóng khi bước khởi tạo sau hoặc phần xử lý thất bại.

Nếu cần một composite AutoCloseable, phải định nghĩa rõ thứ tự đóng, cách tổng hợp ngoại lệ, hành vi khi close đồng thời và trạng thái sau một lần đóng thất bại. Tránh viết một vòng lặp đóng tài nguyên mà nuốt mọi ngoại lệ hoặc dừng sau phần tử đầu tiên.

### 7.3. Không đóng tài nguyên mượn

Một wrapper chỉ quan sát hoặc biến đổi dữ liệu không nhất thiết sở hữu stream nguồn. Nếu wrapper đóng delegate, caller có thể mất quyền sử dụng tài nguyên ngoài dự kiến.

Hai mô hình phổ biến:

- **Owning wrapper:** close() của wrapper đóng delegate.
- **Non-owning wrapper:** close() chỉ giải phóng trạng thái nội bộ của wrapper, delegate vẫn thuộc caller.

Tên factory, constructor, tài liệu và test cần nhất quán với mô hình được chọn. Không để người dùng phải đọc source code mới biết wrapper có đóng tài nguyên nền hay không.

## 8. Các lỗi thiết kế thường gặp

- **Dựa vào GC để đóng file hoặc socket:** thời điểm thu hồi không xác định và tài nguyên có thể cạn trước khi GC chạy.
- **Không xác định ownership:** caller và wrapper cùng đóng hoặc cùng nghĩ bên kia sẽ đóng.
- **Không dùng try-with-resources:** ngoại lệ ở thân xử lý có thể bỏ qua cleanup hoặc làm mất lỗi chính.
- **Đóng sai thứ tự:** đóng tài nguyên nền trước khi wrapper phụ thuộc đã hoàn tất.
- **Nuốt ngoại lệ close():** không phát hiện dữ liệu chưa flush hoặc kết nối không được trả về pool.
- **Cho rằng mọi close() đều idempotent:** AutoCloseable không bắt buộc mọi implementation phải hỗ trợ đóng lặp.
- **Cho rằng close() luôn nhanh và không block:** thao tác flush, I/O hoặc chờ tác vụ có thể kéo dài.
- **Không quy định hành vi sau close():** caller tiếp tục sử dụng đối tượng và gặp lỗi khó dự đoán.
- **Dùng flush() thay cho close():** dữ liệu được đẩy đi nhưng handle vẫn còn mở.
- **Đóng tài nguyên dùng chung quá sớm:** một thành phần kết thúc vòng đời của tài nguyên mà thành phần khác vẫn cần.
- **Chỉ xử lý ngoại lệ chính:** bỏ qua lỗi cleanup được ghi trong suppressed exceptions.

## 9. Kiểm thử hợp đồng đóng

Kiểm thử không chỉ xác nhận phương thức close() được gọi. Cần kiểm tra kết quả vòng đời và hành vi khi cleanup gặp lỗi.

### 9.1. Kiểm thử số lần đóng

Với một resource đơn giản, dùng fake hoặc mock có bộ đếm để xác nhận:

- Đóng trong try-with-resources gọi cleanup một lần khi khối kết thúc.
- Nhiều đường thoát như return hoặc exception vẫn đóng tài nguyên.
- Gọi close() lặp lại tuân thủ hợp đồng idempotence đã công bố.
- Wrapper chỉ đóng delegate nếu nó sở hữu delegate.

### 9.2. Kiểm thử thứ tự đóng

Tạo các fake resource ghi lại thứ tự gọi close(). Khi khai báo A rồi B rồi C trong try-with-resources, thứ tự mong đợi là C, B, A. Kiểm tra cả trường hợp phần thân xử lý lỗi và trường hợp khởi tạo resource sau thất bại.

### 9.3. Kiểm thử ngoại lệ suppressed

Cho phần thân try ném một exception và cho một hoặc nhiều close() cũng ném exception. Xác nhận:

- Exception từ thân là exception chính.
- Lỗi cleanup xuất hiện trong getSuppressed().
- Tất cả resource đã khởi tạo đều được thử đóng theo thứ tự.

Sau đó kiểm thử trường hợp thân xử lý thành công nhưng close() thất bại để xác nhận lỗi cleanup được truyền ra caller.

### 9.4. Kiểm thử tích hợp và tải kéo dài

Với tài nguyên hệ điều hành, kiểm tra số file descriptor, socket và connection lease trước/sau nhiều vòng công việc. Chạy tải kéo dài để quan sát xu hướng tài nguyên, queue và pool. Một unit test gọi close() thành công chưa đủ chứng minh ứng dụng không rò rỉ trong điều kiện concurrency thật.

Khi có thể, thêm kiểm thử lỗi có kiểm soát: DB mất kết nối, ghi file thất bại, socket bị ngắt hoặc thao tác native báo lỗi. Xác nhận cleanup vẫn cố gắng giải phóng những tài nguyên còn lại và log giữ được cả lỗi chính lẫn lỗi đóng.

## 10. Checklist khi thiết kế API quản lý tài nguyên

- [ ] Kiểu tài nguyên triển khai AutoCloseable hoặc Closeable phù hợp.
- [ ] Chữ ký close() khai báo ngoại lệ hẹp nhất có thể.
- [ ] Tài liệu nêu rõ tài nguyên được sở hữu hay mượn.
- [ ] Quy định chính xác close() giải phóng, trả về pool, flush hay hủy đăng ký điều gì.
- [ ] Hành vi gọi close() nhiều lần đã được xác định.
- [ ] Trạng thái và hành vi khi dùng đối tượng sau close() đã được mô tả.
- [ ] Thread safety và close đồng thời đã được quy định.
- [ ] Blocking, timeout và interrupt có chính sách rõ ràng.
- [ ] Tài nguyên phụ thuộc được đóng theo thứ tự ngược với khởi tạo.
- [ ] Lỗi cleanup được giữ lại; không che mất ngoại lệ chính.
- [ ] Wrapper không đóng nhầm tài nguyên mượn và không tạo nhiều chủ sở hữu.
- [ ] Có unit test cho số lần đóng, thứ tự, exception và ownership.
- [ ] Có kiểm thử tích hợp hoặc tải kéo dài cho file, socket, pool và native resource quan trọng.

## 11. Quy trình áp dụng trong một dịch vụ

Có thể đưa hợp đồng đóng vào quy trình phát triển theo các bước:

**1. Liệt kê tài nguyên ngoài heap.** Tìm các điểm mở file, tạo socket, lấy connection, cấp phát buffer, đăng ký listener hoặc tạo handle native.

**2. Xác định chủ sở hữu.** Với từng tài nguyên, ghi thành phần nào tạo, thành phần nào sử dụng và thành phần nào có trách nhiệm đóng. Nếu quyền sở hữu chuyển giao, đánh dấu điểm chuyển giao.

**3. Chọn interface và chữ ký.** Dùng Closeable cho nguồn/đích dữ liệu thuộc miền I/O; dùng AutoCloseable cho các loại resource khác. Thu hẹp checked exception trong implementation.

**4. Định nghĩa hợp đồng.** Mô tả tính lặp an toàn, trạng thái sau đóng, lỗi có thể xảy ra, blocking, thread safety và tác động tới các thao tác đang chạy.

**5. Tổ chức phạm vi try-with-resources.** Đặt phạm vi resource sát nơi sử dụng nhất có thể. Khai báo theo thứ tự phụ thuộc để hệ thống tự đóng theo thứ tự ngược.

**6. Kiểm tra đường lỗi.** Xem xét lỗi khi mở một phần, lỗi trong thân xử lý, lỗi close() và nhiều lỗi cùng lúc. Giữ lại suppressed exceptions.

**7. Kiểm thử và quan sát.** Kiểm tra số lần đóng, thứ tự, ownership, descriptor, socket, pool và xu hướng tài nguyên trong tải thực tế.

**8. Tài liệu hóa API.** Cập nhật ví dụ sử dụng và mô tả lifecycle để caller hiểu ai phải đóng và khi nào.

Một hợp đồng close() rõ ràng giúp mỗi tài nguyên có chủ sở hữu, điểm kết thúc và cách xử lý lỗi xác định. Khi kết hợp với try-with-resources, ứng dụng có thể thu hồi tài nguyên đúng phạm vi, hạn chế rò rỉ và giữ được bằng chứng khi quá trình cleanup gặp sự cố.
