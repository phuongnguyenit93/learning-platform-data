# Phân biệt kiểm tra tồn tại trước và xử lý kết quả thao tác thực tế

Khi làm việc với tệp trong Java, một câu hỏi thường xuất hiện trước khi đọc, ghi, tạo hoặc xóa: đường dẫn này có đang tồn tại không? Các phương thức như **Files.exists**, **Files.notExists**, **Files.isReadable** và **Files.isWritable** giúp quan sát trạng thái của đường dẫn, nhưng kết quả của chúng chỉ phản ánh điều mà Java có thể xác định tại thời điểm kiểm tra.

Giữa lúc kiểm tra và lúc thao tác, tệp có thể bị tiến trình khác tạo, xóa, đổi tên, thay quyền hoặc thay bằng symbolic link. Vì vậy, kiểm tra trước không thể bảo đảm thao tác tiếp theo sẽ thành công. Với lưu trữ dữ liệu bền vững, ứng dụng cần chọn API thể hiện trực tiếp điều kiện nghiệp vụ, thực hiện thao tác và xử lý kết quả hoặc ngoại lệ mà thao tác trả về.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ bằng **Path**, **Files**, định dạng bản ghi và tổ chức thư mục trong Java. Cách phân biệt giữa trạng thái quan sát được và kết quả thao tác thực tế giúp tránh ghi đè, nhận diện lỗi lưu trữ đúng cách và bảo vệ dữ liệu khi nhiều tiến trình cùng hoạt động.

## 1. Hai loại câu hỏi khác nhau

Khi ứng dụng gọi API kiểm tra, nó đang hỏi về trạng thái mà provider có thể quan sát tại thời điểm đó. Khi ứng dụng gọi API đọc, ghi, tạo hoặc xóa, nó yêu cầu hệ thống tệp thực hiện một hành động.

| Câu hỏi | API thường dùng | Ý nghĩa của kết quả |
|---|---|---|
| Đường dẫn có tồn tại theo cách phân giải mặc định không? | **Files.exists** | Có thể xác định là tồn tại tại thời điểm kiểm tra |
| Có thể xác định chắc chắn đường dẫn không tồn tại không? | **Files.notExists** | Chỉ xác nhận không tồn tại khi trả về true |
| Tiến trình có thể đọc đường dẫn không? | **Files.isReadable** | Kết quả kiểm tra quyền đọc tại thời điểm gọi |
| Tiến trình có thể ghi đường dẫn không? | **Files.isWritable** | Kết quả kiểm tra quyền ghi tại thời điểm gọi |
| Nội dung có thực sự đọc được không? | **Files.readString**, **Files.newInputStream** | Nội dung được đọc hoặc thao tác thất bại |
| Có thể tạo một tệp mới mà không ghi đè không? | **Files.createFile**, **CREATE_NEW** | Tệp được tạo hoặc nhận lỗi xung đột/lưu trữ |
| Có thể xóa tệp nếu nó đang tồn tại không? | **Files.deleteIfExists** | Trả về true hoặc false, hoặc ném ngoại lệ |

Ví dụ: **Files.isWritable(file)** trả về true không bảo đảm lần ghi tiếp theo thành công. Dung lượng có thể hết, quyền có thể thay đổi hoặc thiết bị có thể mất kết nối ngay sau lần kiểm tra. Ngược lại, nếu phương thức trả về false, ứng dụng cũng không nên tự kết luận rằng tệp chắc chắn không tồn tại; nguyên nhân có thể là quyền hoặc trạng thái không thể xác định.

Hãy xem các phương thức kiểm tra như công cụ quan sát, còn thao tác thực tế mới là nơi xác định ứng dụng có thể hoàn thành yêu cầu hay không.

## 2. Files.exists và Files.notExists không phải hai kết quả đối lập tuyệt đối

**Files.exists(path)** trả về true nếu đường dẫn được xác định là tồn tại. Phương thức trả về false khi đường dẫn không tồn tại hoặc khi không thể xác định sự tồn tại.

**Files.notExists(path)** trả về true chỉ khi phương thức xác định được đường dẫn không tồn tại. Phương thức trả về false nếu đường dẫn tồn tại hoặc nếu không thể xác định.

Do đó, có ba tình huống cần phân biệt:

| exists(path) | notExists(path) | Cách hiểu |
|---|---|---|
| true | false | Đường dẫn được xác định là tồn tại |
| false | true | Đường dẫn được xác định là không tồn tại |
| false | false | Không thể xác định trạng thái một cách chắc chắn |

Không nên viết logic giả định rằng nếu **exists** trả về false thì **notExists** chắc chắn trả về true. Khi cả hai cùng false, ứng dụng đang có một trạng thái chưa xác định.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectExistence(Path path) {
    boolean exists = Files.exists(path);
    boolean notExists = Files.notExists(path);

    if (exists) {
        System.out.println("Đường dẫn được xác định là tồn tại");
    } else if (notExists) {
        System.out.println("Đường dẫn được xác định là không tồn tại");
    } else {
        System.out.println("Không xác định được trạng thái đường dẫn");
    }
}
~~~

Ví dụ này phù hợp để hiển thị thông tin chẩn đoán. Không nên dùng kết quả đó làm điều kiện bảo đảm cho một thao tác ghi hoặc tạo sau đó.

## 3. Symbolic link làm thay đổi ý nghĩa của kiểm tra tồn tại

Theo mặc định, nhiều thao tác của Java NIO đi theo symbolic link để kiểm tra đối tượng đích. Điều này tạo ra một điểm dễ nhầm lẫn: bản thân liên kết có thể tồn tại trong khi tệp mà nó trỏ đến đã biến mất.

Giả sử đường dẫn **current-record.dat** là symbolic link trỏ đến **records/user-1001.dat**, nhưng tệp đích đã bị xóa:

- **Files.exists(link)** thường trả về false vì đối tượng đích không tồn tại.
- **Files.exists(link, LinkOption.NOFOLLOW_LINKS)** có thể trả về true vì chính symbolic link vẫn tồn tại.
- **Files.isSymbolicLink(link)** cho biết đường dẫn là symbolic link.

~~~java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static void inspectLink(Path path) {
    boolean targetExists = Files.exists(path);
    boolean linkEntryExists = Files.exists(
        path,
        LinkOption.NOFOLLOW_LINKS
    );
    boolean isLink = Files.isSymbolicLink(path);

    System.out.println("Target exists: " + targetExists);
    System.out.println("Link entry exists: " + linkEntryExists);
    System.out.println("Is symbolic link: " + isLink);
}
~~~

Nếu ứng dụng lưu dữ liệu trong một thư mục được kiểm soát chặt chẽ, có thể quy định rằng bản ghi không được là symbolic link. Khi cần kiểm tra loại đối tượng, dùng **Files.readAttributes** với **NOFOLLOW_LINKS** để đọc thuộc tính của chính mục đường dẫn:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectEntry(Path path) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (attrs.isSymbolicLink()) {
        throw new IOException("Không chấp nhận symbolic link");
    }
    if (!attrs.isRegularFile()) {
        throw new IOException("Đường dẫn không phải tệp thông thường");
    }
}
~~~

Đọc thuộc tính trực tiếp có thể ném **NoSuchFileException** hoặc **AccessDeniedException**. Điều đó giúp tầng gọi phân biệt một số lỗi cụ thể tốt hơn việc chỉ nhận true/false từ **exists**.

Tuy nhiên, việc đọc thuộc tính rồi mở tệp vẫn là hai thao tác riêng. Nếu tiến trình khác có quyền thay đổi thư mục, nó có thể thay mục đường dẫn giữa hai thao tác. Với dữ liệu quan trọng, hãy giới hạn quyền sửa cây thư mục cho tài khoản dịch vụ và cân nhắc **SecureDirectoryStream** khi provider hỗ trợ.

## 4. Kiểm tra quyền truy cập không bảo đảm lần thao tác tiếp theo thành công

Các phương thức **Files.isReadable**, **Files.isWritable** và **Files.isExecutable** kiểm tra khả năng truy cập theo quyền mà hệ thống có thể quan sát tại thời điểm gọi. Chúng trả về false nếu quyền tương ứng không được xác nhận hoặc không thể xác định.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectAccess(Path path) {
    System.out.println("Readable: " + Files.isReadable(path));
    System.out.println("Writable: " + Files.isWritable(path));
    System.out.println("Executable: " + Files.isExecutable(path));
}
~~~

Không nên dùng các kết quả này để kết luận rằng thao tác sau đó chắc chắn thành công. Có nhiều nguyên nhân khiến kết quả thay đổi:

- Quyền tệp hoặc quyền thư mục cha bị thay đổi.
- Tệp bị xóa hoặc thay thế sau lần kiểm tra.
- Hệ thống tệp chuyển sang chỉ đọc hoặc bị ngắt kết nối.
- Dung lượng hoặc quota bị sử dụng hết.
- Provider hoặc hệ điều hành không thể xác định chính xác quyền truy cập.
- Tệp nằm trên ổ mạng và kết nối thay đổi giữa hai thao tác.

Ví dụ, một tệp có thể được báo là ghi được nhưng thao tác ghi vẫn thất bại vì thiết bị đầy. Ngược lại, ứng dụng có thể không đọc được tệp do thiếu quyền, nhưng điều đó không có nghĩa đường dẫn không tồn tại.

Nếu mục tiêu là đọc dữ liệu, hãy mở và đọc tệp. Nếu mục tiêu là tạo tệp mới, hãy yêu cầu tạo mới. Nếu mục tiêu là ghi vào tệp hiện có, hãy mở tệp theo chế độ không tự tạo. Hãy xử lý ngoại lệ của hành động thực tế.

## 5. TOCTOU: khoảng thời gian giữa kiểm tra và sử dụng

TOCTOU là viết tắt của **time-of-check to time-of-use**. Đây là lỗi xảy ra khi chương trình kiểm tra một điều kiện, sau đó dựa vào kết quả cũ để thực hiện thao tác ở thời điểm sau.

Ví dụ tạo tệp:

~~~java
if (!Files.exists(file)) {
    Files.createFile(file);
}
~~~

Có thể xảy ra trình tự sau:

~~~text
Tiến trình A                 Tiến trình B
-------------                -------------
Kiểm tra file: chưa có
                             Tạo file thành công
Tạo file
Nhận FileAlreadyExistsException
~~~

Lệnh kiểm tra của A không giữ chỗ tên tệp. B có thể thay đổi trạng thái đường dẫn trước khi A thực hiện thao tác tạo.

Một tình huống nguy hiểm hơn xảy ra khi ứng dụng kiểm tra đường dẫn nằm trong thư mục dữ liệu, sau đó một tiến trình khác thay thư mục con bằng symbolic link trỏ ra ngoài. Lệnh mở tiếp theo có thể truy cập vị trí ngoài dự kiến.

Cách xử lý phụ thuộc mục tiêu:

- Tạo tệp mới và cấm trùng: dùng **CREATE_NEW** hoặc **Files.createFile**.
- Bảo đảm cây thư mục tồn tại: dùng **Files.createDirectories**.
- Đọc tệp hiện có: mở trực tiếp và xử lý lỗi thiếu tệp.
- Xóa tệp nếu có: dùng **Files.deleteIfExists**.
- Đọc hoặc sửa dữ liệu trong môi trường nhiều writer: dùng khóa hoặc một cơ chế điều phối thống nhất bao trọn chuỗi đọc-sửa-ghi.

Không phải mọi thao tác đều có thể gộp thành một lời gọi duy nhất. Khi phải phối hợp nhiều bước, hãy kiểm soát quyền truy cập thư mục, dùng khóa phù hợp và giảm số lần dựa vào trạng thái đã kiểm tra trước đó.

## 6. Đọc tệp và xử lý kết quả thực tế

Nếu ứng dụng muốn đọc nội dung, hãy gọi thao tác đọc trực tiếp. **Files.readString** phù hợp với tệp văn bản có kích thước vừa phải:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static String readRecord(Path file) throws IOException {
    try {
        return Files.readString(file, StandardCharsets.UTF_8);
    } catch (NoSuchFileException ex) {
        throw new IOException("Không tìm thấy bản ghi: " + file, ex);
    }
}
~~~

Ví dụ chuyển lỗi thiếu tệp thành thông báo ở tầng ứng dụng và giữ ngoại lệ gốc làm nguyên nhân. Nếu tệp không đọc được do quyền, lỗi đó tiếp tục được truyền lên dưới dạng ngoại lệ tương ứng.

Nếu nghiệp vụ xem tệp không tồn tại là kết quả bình thường, có thể trả về **Optional**. Cần bảo đảm thư mục cha đã được tạo và kiểm soát trước, để tránh nhầm việc mất cả thư mục lưu trữ với việc thiếu riêng bản ghi:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> readIfPresent(Path file) throws IOException {
    try {
        return Optional.of(Files.readString(file, StandardCharsets.UTF_8));
    } catch (NoSuchFileException ex) {
        // Chỉ xem là bản ghi vắng mặt khi thư mục cha đã được
        // thiết lập và bảo đảm tồn tại theo cấu hình ứng dụng.
        return Optional.empty();
    }
}
~~~

**NoSuchFileException** có thể phản ánh việc thiếu tệp cuối hoặc thiếu một thành phần thư mục cha. Vì vậy, chỉ chuyển ngoại lệ này thành **Optional.empty()** khi hợp đồng của ứng dụng bảo đảm thư mục cha tồn tại và việc thiếu tệp cuối là tình huống bình thường. Nếu không, cần báo lỗi cấu trúc kho dữ liệu.

Với tệp lớn, dùng **Files.newBufferedReader** hoặc **Files.newInputStream** để xử lý theo dòng hoặc khối. Dùng try-with-resources để đóng tài nguyên trong cả trường hợp đọc thành công và thất bại.

## 7. Tạo tệp mới và xử lý xung đột

Nếu nghiệp vụ yêu cầu tạo một bản ghi mới và từ chối ghi đè, hãy dùng **CREATE_NEW**. Đây là cách thể hiện điều kiện tồn tại ngay trong thao tác mở tệp:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createRecord(Path file, String content) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writer.write(content);
    }
}
~~~

Nếu tên đã được sử dụng, provider ném **FileAlreadyExistsException**. Có thể xử lý riêng xung đột này:

~~~java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean createEmptyRecord(Path file) throws IOException {
    try {
        Files.createFile(file);
        return true;
    } catch (FileAlreadyExistsException ex) {
        return false;
    }
}
~~~

Hàm chỉ chuyển lỗi trùng tên thành false. Các lỗi khác như thiếu quyền, thiếu thư mục cha hoặc lỗi thiết bị vẫn được ném ra. Không nên bắt chung **IOException** rồi trả về false, vì điều đó làm mất sự khác biệt giữa xung đột nghiệp vụ và lỗi lưu trữ.

Nếu muốn tạo thư mục gốc và tiếp tục khi nó đã có, gọi **Files.createDirectories** trực tiếp. Không cần kiểm tra **Files.exists** trước rồi mới tạo. Nếu một thành phần trên đường dẫn đang là tệp thông thường thay vì thư mục, thao tác sẽ báo lỗi và ứng dụng cần sửa cấu trúc dữ liệu.

## 8. Ghi vào tệp hiện có và phân biệt các chế độ mở

Khi ứng dụng muốn cập nhật tệp hiện có, không dùng tùy chọn tự tạo nếu việc thiếu tệp phải là lỗi. Mở với **WRITE** mà không có **CREATE** để yêu cầu tệp đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void overwriteExisting(Path file, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (SeekableByteChannel channel = Files.newByteChannel(
            file,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
~~~

Nếu tệp không tồn tại, thao tác mở thất bại. Nếu tệp tồn tại, nội dung cũ bị cắt trước khi ghi. Đây là cách ghi trực tiếp, có thể để lại nội dung dở dang nếu tiến trình dừng giữa chừng. Với bản ghi quan trọng, nên ghi tệp tạm và thay thế theo chính sách nguyên tử đã kiểm thử.

Nếu ứng dụng muốn nối thêm, dùng **APPEND** cùng **CREATE** và **WRITE**. Tuy nhiên, việc mở thành công không bảo đảm mỗi bản ghi logic sẽ không bị xen kẽ với writer khác. Cần khóa hoặc một tiến trình ghi tập trung khi định dạng yêu cầu tính nguyên vẹn của từng bản ghi.

## 9. Xóa tệp và dùng kết quả boolean

Khi mục tiêu là xóa một đường dẫn nếu nó đang tồn tại, dùng **Files.deleteIfExists**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteRecord(Path file) throws IOException {
    return Files.deleteIfExists(file);
}
~~~

Kết quả:

- **true**: thao tác đã xóa mục đường dẫn.
- **false**: mục đường dẫn không tồn tại tại thời điểm thao tác.
- Ngoại lệ: thao tác không thể hoàn thành, ví dụ do thiếu quyền, thư mục không rỗng hoặc lỗi hệ thống tệp.

Không cần kiểm tra **Files.exists** trước khi gọi **deleteIfExists**. Việc kiểm tra trước không bảo đảm đường dẫn vẫn còn khi xóa và tạo thêm một khoảng thời gian tranh chấp.

Nếu cần xóa thư mục, **deleteIfExists** chỉ xóa được thư mục rỗng. Muốn xóa cả cây thư mục, phải duyệt và xóa mục con trước. Không được bỏ qua lỗi xóa vì điều đó có thể để lại dữ liệu một phần mà ứng dụng tưởng đã dọn sạch.

## 10. Đọc thuộc tính trực tiếp khi cần biết loại đối tượng

Có lúc ứng dụng không chỉ cần biết đường dẫn có tồn tại hay không mà còn cần biết đó là tệp thường, thư mục hay symbolic link. Dùng **Files.readAttributes** để lấy một tập thuộc tính trong một thao tác:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static String describeEntry(Path path) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (attrs.isSymbolicLink()) {
        return "Symbolic link";
    }
    if (attrs.isDirectory()) {
        return "Directory";
    }
    if (attrs.isRegularFile()) {
        return "Regular file";
    }
    return "Other file-system entry";
}
~~~

Nếu đường dẫn không tồn tại, phương thức ném **NoSuchFileException**. Nếu không đủ quyền hoặc provider không thể đọc thuộc tính, thao tác có thể thất bại bằng ngoại lệ tương ứng. Điều này giúp ứng dụng có thông tin cụ thể để chẩn đoán.

Nếu muốn lấy thuộc tính của đối tượng đích sau khi đi theo symbolic link, bỏ **NOFOLLOW_LINKS**. Cần xác định rõ ứng dụng đang quan tâm đến liên kết hay đối tượng mà liên kết trỏ tới.

## 11. Xử lý ngoại lệ theo ý nghĩa thao tác

Ngoại lệ của Java NIO thường cung cấp thông tin hữu ích hơn một kết quả boolean. Một số loại thường gặp:

| Ngoại lệ | Nguyên nhân có thể gặp | Phản hồi phù hợp |
|---|---|---|
| **NoSuchFileException** | Tệp hoặc thành phần đường dẫn không tồn tại tại thời điểm thao tác | Xác định đây là bản ghi vắng mặt hay lỗi cấu trúc thư mục |
| **FileAlreadyExistsException** | Đường dẫn đã có đối tượng khi thao tác yêu cầu tạo mới | Trả xung đột mã hoặc chọn tên khác |
| **AccessDeniedException** | Tài khoản chạy ứng dụng không có quyền cần thiết | Kiểm tra quyền tệp, thư mục cha và ACL |
| **NotDirectoryException** | Một thành phần đường dẫn cần là thư mục nhưng thực tế không phải | Báo lỗi cấu trúc kho dữ liệu |
| **DirectoryNotEmptyException** | Cố xóa thư mục còn mục con | Dọn theo chính sách hoặc từ chối xóa |
| **AtomicMoveNotSupportedException** | Provider không hỗ trợ di chuyển nguyên tử được yêu cầu | Áp dụng chính sách tương thích đã xác định |
| **FileSystemException** | Lỗi hệ thống tệp có thể kèm đường dẫn và lý do | Ghi log thông tin kỹ thuật và giữ nguyên nguyên nhân |
| **IOException** | Lỗi vào/ra khác | Đánh dấu thao tác thất bại và thực hiện phục hồi nếu cần |

Không phải mọi provider đều ánh xạ mọi lỗi của hệ điều hành thành cùng một lớp ngoại lệ chi tiết. Vì vậy, tầng gọi nên giữ nguyên nguyên nhân, đường dẫn và thao tác đang thực hiện để phục vụ chẩn đoán. Tránh ghi nội dung bản ghi nhạy cảm vào log.

Một mẫu xử lý có ngữ cảnh:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static void readAndHandle(Path file) {
    try {
        String content = Files.readString(file, StandardCharsets.UTF_8);
        // Chuyển nội dung đã đọc cho tầng xử lý nghiệp vụ.
    } catch (NoSuchFileException ex) {
        // Xử lý bản ghi không có theo quy tắc nghiệp vụ.
    } catch (AccessDeniedException ex) {
        // Báo lỗi quyền truy cập kho dữ liệu.
    } catch (java.io.IOException ex) {
        // Ghi log và chuyển trạng thái thao tác thành thất bại.
    }
}
~~~

Trong ứng dụng thật, hãy tránh để nhánh xử lý lỗi thiếu tệp nuốt luôn lỗi thiếu thư mục cha nếu hai tình huống có ý nghĩa nghiệp vụ khác nhau.

## 12. Khi nào vẫn nên dùng các phương thức kiểm tra?

Các phương thức kiểm tra vẫn có ích nếu mục tiêu thật sự là quan sát hoặc hiển thị trạng thái:

- Hiển thị một biểu tượng hoặc thông báo nếu đường dẫn hiện đang được xác định là có mặt.
- Chẩn đoán quyền và thuộc tính trong trang quản trị.
- Liệt kê các mục trước khi hiển thị cho người dùng.
- Chọn nhánh tối ưu hóa mà kết quả không quyết định tính đúng đắn của thao tác sau đó.
- Ghi nhận thông tin hệ thống tệp để điều tra sự cố.

Ngay cả trong các trường hợp đó, giao diện nên chấp nhận trạng thái thay đổi sau khi kiểm tra. Ví dụ, một tệp hiển thị là tồn tại có thể bị xóa trước khi người dùng bấm mở. Khi đó thao tác mở vẫn phải xử lý **NoSuchFileException**.

Không dùng kết quả của **exists**, **isReadable** hoặc **isWritable** làm bằng chứng rằng dữ liệu đã được lưu, đã được đọc đầy đủ hoặc sẽ ghi thành công. Chỉ kết quả của thao tác cùng quy trình xác thực dữ liệu mới cho phép ứng dụng xác nhận trạng thái nghiệp vụ.

## 13. Kiểm thử trạng thái không xác định và tranh chấp

Nên kiểm thử bằng thư mục tạm để không làm thay đổi dữ liệu thật. Bộ kiểm thử cần tập trung vào kết quả thao tác, không chỉ xác nhận giá trị boolean của các phương thức kiểm tra.

| Tình huống | Cách tạo điều kiện | Kết quả cần xác nhận |
|---|---|---|
| Đường dẫn có tồn tại | Tạo tệp trước khi kiểm tra | exists trả về true trong điều kiện bình thường |
| Đường dẫn vắng mặt | Dùng tên chưa được tạo | notExists có thể xác nhận không tồn tại |
| Không xác định được | Dùng thư mục không có quyền truy cập hoặc provider giới hạn | Không diễn giải false thành chắc chắn vắng mặt |
| Symbolic link hỏng | Tạo liên kết trỏ đến mục không tồn tại nếu nền tảng hỗ trợ | Phân biệt kiểm tra theo đích và kiểm tra chính liên kết |
| Tệp biến mất sau kiểm tra | Một tiến trình xóa tệp giữa check và read | Thao tác đọc xử lý NoSuchFileException |
| Hai tiến trình tạo cùng tên | Cùng gọi CREATE_NEW | Chỉ một thao tác tạo thành công |
| Quyền thay đổi | Thu hồi quyền trước khi đọc hoặc ghi | Thao tác thực tế báo lỗi phù hợp |
| Thiết bị hoặc share mất kết nối | Ngắt kết nối trong lúc thao tác | Ứng dụng không báo thành công khi kết quả chưa hoàn tất |
| Tệp bị thay loại | Thay tệp bằng thư mục hoặc symbolic link | Xác thực thuộc tính và thao tác mở phát hiện sai lệch |

Không cần dựa vào sleep để tạo race condition một cách ngẫu nhiên. Có thể dùng hai thread hoặc hai tiến trình được điều phối bằng latch, barrier hay tín hiệu đồng bộ để buộc chúng thực hiện theo thứ tự mong muốn. Với kiểm thử hệ thống tệp mạng, phải chạy trên loại share thực tế mà ứng dụng hỗ trợ.

## 14. Quy trình quyết định khi làm việc với một đường dẫn

Có thể áp dụng quy trình ngắn sau:

1. Xác định yêu cầu nghiệp vụ: đọc, tạo mới, cập nhật, nối thêm hay xóa.
2. Chọn API có điều kiện phù hợp: **readString**, **newInputStream**, **CREATE_NEW**, **CREATE**, **TRUNCATE_EXISTING**, **APPEND**, **createDirectories** hoặc **deleteIfExists**.
3. Thực hiện thao tác trực tiếp và đóng tài nguyên bằng try-with-resources.
4. Xử lý ngoại lệ cụ thể như xung đột tên, thiếu tệp, thiếu quyền hoặc lỗi hệ thống tệp.
5. Xác thực nội dung đã đọc hoặc dữ liệu đã ghi theo định dạng bản ghi.
6. Nếu nhiều tiến trình cùng truy cập, phối hợp bằng khóa và quy ước ghi thống nhất.
7. Chỉ xác nhận thành công sau khi thao tác và các bước xác minh bắt buộc hoàn tất.

Đối với dữ liệu quan trọng, ghi trực tiếp và nhận được một lần ghi thành công vẫn chưa tự động chứng minh nội dung bền vững sau mất điện. Cần kết hợp quy trình ghi tệp tạm, đồng bộ dữ liệu, thay thế nguyên tử khi được hỗ trợ, checksum hoặc version và cơ chế sao lưu phù hợp.

## 15. Những nguyên tắc cần giữ trong mã nguồn

- Xem **Files.exists** và **Files.notExists** là phép quan sát, không phải khóa hay bảo đảm cho thao tác kế tiếp.
- Nhớ rằng cả hai cùng trả về false có nghĩa trạng thái chưa xác định.
- Hiểu rõ việc đi theo symbolic link và sử dụng **NOFOLLOW_LINKS** khi cần kiểm tra chính mục liên kết.
- Không xem **isReadable**, **isWritable** hoặc **isExecutable** là cam kết thao tác sau đó sẽ thành công.
- Dùng thao tác trực tiếp để tạo, đọc, ghi và xóa; xử lý kết quả hoặc ngoại lệ của chính thao tác đó.
- Dùng **CREATE_NEW** để tạo mới mà không ghi đè và **createDirectories** để bảo đảm cây thư mục tồn tại.
- Chỉ chuyển **NoSuchFileException** thành kết quả “không có bản ghi” khi đã bảo đảm thư mục cha tồn tại và tình huống đó là bình thường.
- Giữ nguyên nguyên nhân ngoại lệ để chẩn đoán; không đánh đồng lỗi quyền, lỗi thiết bị và xung đột nghiệp vụ.
- Kiểm soát quyền sửa thư mục dữ liệu để giảm nguy cơ TOCTOU và thay thế symbolic link.
- Với nhiều writer, dùng khóa hoặc một cơ chế điều phối thống nhất bao trọn chuỗi cập nhật.
- Chỉ xác nhận lưu thành công sau khi ghi và các bước xác minh cần thiết đã hoàn tất.

Khi tách bạch được trạng thái quan sát và kết quả thao tác, mã Java sẽ phản ánh đúng điều hệ thống tệp đã thực hiện. Đây là nền tảng để xử lý lỗi rõ ràng, tránh ghi đè ngoài ý muốn và bảo vệ dữ liệu bền vững trong suốt vòng đời của bản ghi.

