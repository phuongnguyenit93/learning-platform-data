# Tạo thư mục và tệp với điều kiện tồn tại tường minh

Khi lưu dữ liệu bằng tệp trong Java, thao tác tạo phải thể hiện rõ ứng dụng mong đợi điều gì nếu đường dẫn đã tồn tại. Có trường hợp ứng dụng cần tạo một thư mục nếu chưa có và dùng lại thư mục hiện tại; có trường hợp phải tạo một tệp mới và từ chối nếu tên đã được dùng; cũng có trường hợp cần mở tệp cũ để thay toàn bộ nội dung hoặc nối thêm dữ liệu.

Java NIO cung cấp các API trong **Path**, **Files** và **StandardOpenOption** để diễn đạt từng ý định. Chọn đúng API và tùy chọn giúp tránh ghi đè dữ liệu ngoài ý muốn, xử lý được nhiều tiến trình cùng chạy và phân biệt lỗi cấu hình với lỗi lưu trữ.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**. Trong một kho dữ liệu dạng tệp, việc tạo thư mục và tệp là bước đầu của vòng đời bản ghi. Những lựa chọn ở bước này ảnh hưởng đến tổ chức thư mục, định dạng bản ghi, khả năng ghi bền vững, khóa liên tiến trình và phục hồi khi ứng dụng gặp sự cố.

## 1. Xác định ý định trước khi gọi API

Trước khi tạo một đường dẫn, hãy trả lời câu hỏi: nếu đối tượng đã tồn tại thì ứng dụng muốn làm gì?

| Ý định | API hoặc tùy chọn phù hợp | Hành vi khi đã tồn tại |
|---|---|---|
| Tạo đúng một thư mục mới | **Files.createDirectory** | Báo lỗi |
| Bảo đảm cả cây thư mục tồn tại | **Files.createDirectories** | Dùng lại thư mục đã tồn tại |
| Tạo tệp rỗng mới | **Files.createFile** | Báo lỗi |
| Mở tệp để tạo mới, cấm ghi đè | **CREATE_NEW** | Báo lỗi |
| Tạo nếu thiếu, giữ nội dung cũ nếu đã có | **CREATE** và **WRITE** | Mở tệp hiện tại |
| Tạo nếu thiếu, thay toàn bộ nội dung | **CREATE**, **TRUNCATE_EXISTING** và **WRITE** | Xóa nội dung cũ khi mở |
| Chỉ nối thêm vào cuối tệp | **CREATE**, **APPEND** và **WRITE** | Giữ nội dung cũ và ghi nối tiếp |

Không có một lựa chọn mặc định phù hợp cho mọi tình huống. Ví dụ, tạo một bản ghi người dùng mới thường phải từ chối nếu mã bản ghi đã được dùng. Trong khi đó, tạo thư mục chứa dữ liệu thường nên có tính lặp an toàn: gọi nhiều lần vẫn thu được cùng một thư mục.

## 2. Chuẩn bị đường dẫn bằng Path

Dùng **Path** để biểu diễn đường dẫn và **resolve** để nối các thành phần. Không ghép tên thư mục bằng dấu phân cách của một hệ điều hành cụ thể.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path userFile = recordsDir.resolve("user-1001.properties");
~~~

**toAbsolutePath()** chuyển đường dẫn tương đối thành đường dẫn tuyệt đối theo thư mục làm việc hiện tại. **normalize()** loại bỏ các thành phần dư thừa về mặt cú pháp như dấu chấm và một số cặp dấu chấm kép. Các phương thức này không tạo thư mục, không kiểm tra quyền truy cập và không tự phát hiện symbolic link trỏ ra ngoài thư mục gốc.

Nếu tên tệp đến từ dữ liệu bên ngoài, hãy kiểm tra mã định danh trước khi dùng nó làm thành phần đường dẫn. Một cách đơn giản là chỉ chấp nhận tập ký tự được quy định cho mã bản ghi:

~~~java
static String fileNameFor(String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
    }
    return "record-" + id + ".properties";
}
~~~

Kiểm tra tên giúp giảm nguy cơ đường dẫn thoát khỏi thư mục dữ liệu và tránh nhiều ký tự không tương thích giữa hệ điều hành. Nếu thư mục dữ liệu có thể bị người khác sửa đổi, việc kiểm tra chuỗi đường dẫn vẫn chưa đủ để chống thay thế symbolic link giữa lúc kiểm tra và lúc mở tệp.

## 3. Tạo một thư mục mới bằng createDirectory

**Files.createDirectory(path)** tạo đúng thư mục ở đường dẫn được chỉ định. Thư mục cha phải tồn tại. Nếu đường dẫn đích đã tồn tại, phương thức báo lỗi thay vì âm thầm dùng lại.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordsDir = Path.of("data", "records");

Files.createDirectories(recordsDir.getParent());
Files.createDirectory(recordsDir);
~~~

Đây là lựa chọn phù hợp khi sự tồn tại trước đó là điều kiện bất thường cần phát hiện. Ví dụ, một bước cài đặt cần tạo thư mục phiên làm việc với tên duy nhất; nếu tên đã tồn tại, chương trình có thể tạo mã khác hoặc báo xung đột.

Nếu thư mục cha chưa tồn tại, thao tác tạo một cấp có thể thất bại với **NoSuchFileException**. Hãy tạo các cấp cha trước hoặc dùng **createDirectories** khi muốn tạo toàn bộ cây thư mục.

**createDirectory** thực hiện việc kiểm tra và tạo thư mục như một thao tác hệ thống tệp, tránh kiểu kiểm tra trước rồi mới tạo. Các thuộc tính ban đầu có thể truyền qua đối số **FileAttribute** nếu provider hỗ trợ.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

Path privateDir = Path.of("data", "private");
Files.createDirectories(privateDir.getParent());

FileAttribute<?> permissions = PosixFilePermissions.asFileAttribute(
    PosixFilePermissions.fromString("rwx------")
);

Files.createDirectory(privateDir, permissions);
~~~

Ví dụ quyền POSIX chỉ dùng được trên hệ thống tệp hỗ trợ POSIX attribute view. Provider không hỗ trợ có thể ném **UnsupportedOperationException**. Trên Windows, cần thiết kế ACL theo tài khoản và nhóm triển khai thay vì giả định chuỗi quyền POSIX có cùng ý nghĩa.

## 4. Bảo đảm cây thư mục tồn tại bằng createDirectories

Trong ứng dụng lưu trữ dữ liệu, thư mục gốc và các thư mục con thường cần được bảo đảm tồn tại trước mỗi lần ghi. **Files.createDirectories(path)** tạo cả những thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đích đã tồn tại.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordsDir = Path.of("data", "records")
                      .toAbsolutePath()
                      .normalize();

Files.createDirectories(recordsDir);
~~~

Có thể gọi đoạn mã này nhiều lần. Nếu thư mục đã tồn tại, phương thức không tạo bản sao và tiếp tục bình thường. Nếu một thành phần đường dẫn đang là tệp thông thường thay vì thư mục, thao tác sẽ thất bại.

Một hàm tiện ích có thể chuẩn hóa đường dẫn, bảo đảm thư mục tồn tại và trả về đường dẫn đã chuẩn hóa:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NotDirectoryException;
import java.nio.file.Path;
import java.nio.file.LinkOption;

static Path ensureDirectory(Path directory) throws IOException {
    Path absolute = directory.toAbsolutePath().normalize();
    Files.createDirectories(absolute);

    if (!Files.isDirectory(absolute, LinkOption.NOFOLLOW_LINKS)) {
        throw new NotDirectoryException(absolute.toString());
    }
    return absolute;
}
~~~

Trong ví dụ, kiểm tra cuối không đi theo symbolic link. Do đó, nếu chính đường dẫn đích là symbolic link trỏ đến thư mục, hàm sẽ từ chối. Nếu chính sách của ứng dụng cho phép symbolic link đến thư mục, dùng **Files.isDirectory(absolute)** mà không truyền **NOFOLLOW_LINKS**. Hãy chọn một chính sách rõ ràng và áp dụng nhất quán.

Kiểm tra sau khi tạo hữu ích để xác nhận loại đối tượng mà ứng dụng nhận được, nhưng không phải biện pháp chống mọi cuộc đua trên thư mục không đáng tin cậy. Một tiến trình có quyền sửa thư mục có thể thay đổi đường dẫn giữa các thao tác. Với dữ liệu quan trọng, chỉ tài khoản dịch vụ nên có quyền sửa cây thư mục dữ liệu; trường hợp cần chống thay đổi đồng thời từ bên ngoài phải xem xét **SecureDirectoryStream** khi provider hỗ trợ.

Cần lưu ý rằng **createDirectories** không phải giao dịch nhiều bước. Nếu phương thức tạo được một vài thư mục cha rồi gặp lỗi ở cấp sâu hơn, các thư mục đã tạo có thể vẫn còn. Ứng dụng cần chấp nhận trạng thái một phần này hoặc có quy trình dọn dẹp riêng nếu nghiệp vụ yêu cầu.

## 5. Tạo tệp rỗng mới bằng createFile

**Files.createFile(path)** tạo một tệp rỗng mới. Nếu tệp đã tồn tại, phương thức báo **FileAlreadyExistsException**. Nếu thư mục cha chưa tồn tại, ứng dụng phải tạo thư mục cha trước.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordFile = Path.of("data", "records", "user-1001.properties");
Files.createDirectories(recordFile.getParent());

Files.createFile(recordFile);
~~~

Đây là lựa chọn phù hợp khi cần tạo một tệp rỗng để một bước khác ghi nội dung sau đó, hoặc khi việc đặt chỗ tên tệp là một thao tác độc lập.

Việc kiểm tra tên đã được sử dụng và tạo tệp mới được thực hiện như một thao tác nguyên tử theo hợp đồng của API. Vì vậy, nếu hai tiến trình cùng gọi **createFile** trên một đường dẫn, chỉ một tiến trình có thể tạo thành công; tiến trình còn lại nhận lỗi trùng tệp.

Tuy nhiên, **createFile** chỉ tạo một tệp rỗng. Nếu tiến trình dừng sau khi tạo nhưng trước khi ghi nội dung, tệp rỗng vẫn tồn tại. Ứng dụng cần quy định cách nhận diện bản ghi chưa hoàn chỉnh, chẳng hạn dùng phần mở rộng tạm, trường trạng thái trong bản ghi hoặc quy trình ghi tệp tạm rồi công bố tên chính thức.

## 6. Tạo và ghi nội dung với CREATE_NEW

Khi tạo bản ghi mới, thường cần bảo đảm rằng một bản ghi có cùng mã không bị ghi đè. Dùng **CREATE_NEW** cùng **WRITE** trong **Files.newOutputStream** hoặc **Files.newBufferedWriter**.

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

**CREATE_NEW** yêu cầu tạo tệp mới và thất bại nếu đường dẫn đã tồn tại. Kiểm tra tồn tại và tạo tệp được kết hợp thành một thao tác nguyên tử, tránh khoảng thời gian giữa hai lệnh mà tiến trình khác có thể chiếm tên tệp.

Nếu tệp đã tồn tại, **FileAlreadyExistsException** cho biết mã bản ghi đang bị trùng hoặc có một đối tượng khác đã chiếm đường dẫn. Tầng nghiệp vụ có thể chuyển lỗi này thành thông báo như “Bản ghi đã tồn tại” hoặc yêu cầu chọn mã khác.

Đây là lựa chọn phù hợp cho thao tác tạo mới. Không nên dùng **CREATE** nếu yêu cầu là cấm ghi đè, vì **CREATE** cho phép mở tệp hiện có.

## 7. Phân biệt CREATE, TRUNCATE_EXISTING và APPEND

Các tùy chọn mở tệp mô tả cách ứng dụng muốn xử lý nội dung hiện có. Cần truyền chúng một cách tường minh để người đọc mã nguồn thấy rõ ý định.

### 7.1. Tạo nếu thiếu và thay toàn bộ nội dung

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveSnapshot(Path file, String content) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(content);
    }
}
~~~

Nếu tệp chưa tồn tại, **CREATE** tạo tệp. Nếu tệp đã tồn tại, **TRUNCATE_EXISTING** làm rỗng nội dung trước khi ghi. Dùng cho ảnh chụp dữ liệu hoặc tệp cấu hình có thể tái tạo.

Không dùng cách ghi trực tiếp này cho bản ghi quan trọng nếu ứng dụng cần giữ phiên bản cũ khi tiến trình bị dừng giữa lúc ghi. Khi đó, hãy ghi nội dung mới vào tệp tạm, đồng bộ theo yêu cầu rồi thay thế tệp chính theo chính sách nguyên tử đã kiểm thử.

### 7.2. Mở tệp hiện có và giữ phần đuôi cũ

~~~java
try (var channel = Files.newByteChannel(
        file,
        StandardOpenOption.WRITE)) {
    // Ghi qua channel theo vị trí hiện tại.
}
~~~

Khi chỉ truyền **WRITE**, tệp phải tồn tại; nội dung không tự động bị cắt cụt. Vị trí ghi ban đầu thường ở đầu tệp. Nếu ghi một nội dung ngắn hơn nội dung cũ, phần byte cũ ở cuối tệp có thể còn lại. Đây là nguồn gây lỗi định dạng nếu ứng dụng tưởng rằng thao tác đã thay toàn bộ tệp.

Vì vậy, nếu ý định là thay toàn bộ nội dung, hãy truyền **TRUNCATE_EXISTING** rõ ràng hoặc dùng quy trình thay thế tệp tạm. Nếu ý định là chỉ sửa một vùng dữ liệu, cần quản lý vị trí và kích thước tệp có chủ đích.

### 7.3. Tạo nếu thiếu và nối vào cuối

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendLog(Path file, String line) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND,
            StandardOpenOption.WRITE)) {
        writer.write(line);
        writer.newLine();
    }
}
~~~

**APPEND** yêu cầu dữ liệu được ghi ở cuối tệp. Nếu nhiều tiến trình cùng nối dữ liệu, không nên mặc định mỗi lời gọi ghi hoặc mỗi dòng là một bản ghi logic nguyên vẹn trên mọi hệ thống tệp. Nếu log phải giữ cấu trúc từng bản ghi, hãy dùng khóa, một tiến trình ghi tập trung hoặc cơ chế nhật ký được thiết kế cho nhiều writer.

Không kết hợp tùy tiện **APPEND** với **TRUNCATE_EXISTING** hoặc **CREATE_NEW**. Một số tổ hợp tùy chọn không hợp lệ hoặc có ngữ nghĩa không phù hợp với ý định. Chọn đúng một chính sách mở cho mỗi thao tác.

## 8. Vì sao không nên kiểm tra exists rồi mới tạo

Một cách viết dễ gặp là:

~~~java
if (!Files.exists(file)) {
    Files.createFile(file);
}
~~~

Đoạn mã này có lỗi tranh chấp. Sau khi tiến trình A kiểm tra tệp chưa tồn tại nhưng trước khi A tạo tệp, tiến trình B có thể tạo cùng đường dẫn. Khi A gọi **createFile**, thao tác sẽ thất bại vì tệp đã tồn tại.

Khoảng thời gian giữa kiểm tra và hành động được gọi là race condition hoặc TOCTOU (time-of-check to time-of-use). Kiểm tra trước không khóa đường dẫn và không giữ chỗ tên tệp.

Hãy gọi trực tiếp thao tác có điều kiện mong muốn:

~~~java
try {
    Files.createFile(file);
} catch (java.nio.file.FileAlreadyExistsException ex) {
    // Xử lý trường hợp một đối tượng đã chiếm đường dẫn.
}
~~~

Tương tự, dùng **CREATE_NEW** khi mở luồng ghi nếu cần tạo mới và từ chối trùng tên. Với thư mục, dùng **createDirectories** khi mục tiêu là bảo đảm thư mục tồn tại; dùng **createDirectory** khi sự tồn tại trước đó phải được coi là xung đột.

### 8.1. Files.exists không trả lời được mọi trường hợp

**Files.exists(path)** trả về **false** khi tệp không tồn tại, nhưng cũng có thể trả về **false** khi không thể xác định sự tồn tại, ví dụ do thiếu quyền truy cập hoặc lỗi hệ thống tệp. **Files.notExists(path)** cũng có thể trả về **false** khi không thể xác định.

Do đó, nếu cả **exists** và **notExists** đều trả về **false**, trạng thái là chưa xác định. Không được diễn giải kết quả đó thành “chắc chắn không tồn tại”.

Các phương thức này phù hợp cho hiển thị trạng thái hoặc tối ưu hóa không mang tính quyết định. Khi quyết định tạo, ghi, đọc hoặc xóa, hãy thực hiện thao tác và xử lý ngoại lệ của chính thao tác đó.

## 9. Bảng lựa chọn API theo yêu cầu nghiệp vụ

| Yêu cầu | Cách triển khai | Lý do |
|---|---|---|
| Khởi động ứng dụng, bảo đảm thư mục dữ liệu có mặt | **createDirectories** | Có thể gọi nhiều lần và tự tạo các cấp cha còn thiếu |
| Tạo thư mục phiên làm việc duy nhất | **createDirectory** hoặc **createTempDirectory** | Phát hiện trùng tên hoặc cấp tên duy nhất |
| Tạo bản ghi mới, cấm trùng mã | **createFile** hoặc **CREATE_NEW** | Tạo mới có kiểm tra trùng tên nguyên tử |
| Ghi ảnh chụp cấu hình có thể tái tạo | **CREATE**, **TRUNCATE_EXISTING**, **WRITE** | Tạo nếu thiếu và thay toàn bộ nội dung |
| Nối sự kiện vào tệp log | **CREATE**, **APPEND**, **WRITE** | Giữ nội dung cũ và ghi thêm ở cuối |
| Chỉ sửa tệp đã tồn tại | **WRITE** cùng thao tác cập nhật có kiểm soát | Không vô tình tạo một tệp mới khi đường dẫn sai |
| Cập nhật bản ghi quan trọng | Tệp tạm, force và move theo chính sách đã kiểm thử | Giảm nguy cơ để lại nội dung dở dang trong tệp chính |

Điều kiện tồn tại nên được xem là một phần của hợp đồng nghiệp vụ. Ví dụ, “tạo bản ghi mới” có nghĩa là trùng mã phải thất bại; “đảm bảo thư mục dữ liệu” có nghĩa là thư mục đã có thì tiếp tục; “lưu snapshot” có nghĩa là thay toàn bộ nội dung; “ghi log” có nghĩa là nối thêm.

## 10. Xử lý ngoại lệ khi tạo thư mục và tệp

Các ngoại lệ thường gặp giúp xác định nguyên nhân và chọn cách phản hồi:

| Ngoại lệ | Tình huống thường gặp | Hướng xử lý |
|---|---|---|
| **FileAlreadyExistsException** | Đường dẫn đích đã có đối tượng khi dùng thao tác chỉ tạo mới | Báo trùng mã, chọn tên khác hoặc kiểm tra trạng thái theo nghiệp vụ |
| **NoSuchFileException** | Thiếu thư mục cha khi tạo một cấp hoặc đường dẫn biến mất | Tạo thư mục cha đúng cách hoặc kiểm tra cấu hình đường dẫn |
| **NotDirectoryException** | Một thành phần cần là thư mục nhưng thực tế là tệp | Báo lỗi cấu trúc thư mục và yêu cầu sửa dữ liệu triển khai |
| **AccessDeniedException** | Tiến trình không có quyền tạo hoặc ghi | Kiểm tra tài khoản chạy ứng dụng và quyền thư mục |
| **DirectoryNotEmptyException** | Thao tác xóa thư mục trong khi còn nội dung | Dọn các mục con theo chính sách trước khi xóa |
| **UnsupportedOperationException** | Provider không hỗ trợ thuộc tính hoặc tùy chọn được yêu cầu | Chọn nhánh tương thích hoặc xác định môi trường không được hỗ trợ |
| **IOException** | Lỗi vào/ra, thiết bị đầy, quota, lỗi mount hoặc lỗi khác | Ghi log, giữ trạng thái lỗi và áp dụng quy trình phục hồi |

Không nên bắt mọi ngoại lệ rồi bỏ qua. Nếu thao tác tạo bản ghi thất bại nhưng chương trình vẫn trả về thành công, tầng gọi có thể tiếp tục xử lý một bản ghi chưa từng được lưu. Hãy chuyển lỗi thành kết quả nghiệp vụ rõ ràng, đồng thời giữ nguyên nguyên nhân gốc để chẩn đoán.

Ví dụ xử lý trùng tên riêng biệt:

~~~java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean tryCreateEmptyFile(Path file) throws IOException {
    try {
        Files.createFile(file);
        return true;
    } catch (FileAlreadyExistsException ex) {
        return false;
    }
}
~~~

Hàm trả về **true** khi tạo mới thành công và **false** khi tên đã được sử dụng. Các lỗi khác vẫn được ném ra để tầng gọi xử lý. Không nên chuyển mọi **IOException** thành **false**, vì như vậy sẽ đánh đồng trùng tên với lỗi quyền truy cập, thiết bị hoặc đường dẫn.

## 11. Tạo tệp và thư mục tạm

Java cung cấp **Files.createTempFile** và **Files.createTempDirectory** để tạo tên tạm duy nhất. Các phương thức này hữu ích khi cần staging dữ liệu trước khi công bố bản ghi chính thức hoặc tạo vùng làm việc riêng cho một tác vụ.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Files.createDirectories(dataRoot);
Path tempDir = Files.createTempDirectory(dataRoot, "import-");
Path tempFile = Files.createTempFile(tempDir, "record-", ".tmp");
~~~

Nếu cần tệp tạm nằm cùng thư mục với tệp đích để chuẩn bị thay thế nguyên tử, hãy truyền thư mục cha của tệp đích vào **createTempFile**. Không mặc định thư mục tạm hệ thống cùng volume với kho dữ liệu.

Tệp tạm cũng cần có chính sách dọn dẹp. Nếu ứng dụng bị dừng đột ngột, tệp tạm có thể còn lại. Khi khởi động, chỉ dọn các tệp thuộc quy ước đặt tên và thư mục do ứng dụng quản lý; không xóa tệp chỉ vì tên của nó có đuôi **.tmp** nếu không xác định được quyền sở hữu.

## 12. Kiểm thử điều kiện tồn tại

Các bài kiểm thử nên dùng thư mục tạm để không tác động đến dữ liệu thật. **Files.createTempDirectory** có thể tạo vùng thử nghiệm riêng cho mỗi lần chạy.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void verifyCreateSemantics() throws IOException {
    Path sandbox = Files.createTempDirectory("file-api-test-");
    Path nested = sandbox.resolve("data").resolve("records");
    Path record = nested.resolve("user-1001.dat");

    Files.createDirectories(nested);
    if (!Files.isDirectory(nested)) {
        throw new AssertionError("Thư mục chưa được tạo");
    }

    Files.createFile(record);

    boolean duplicateRejected = false;
    try {
        Files.createFile(record);
    } catch (java.nio.file.FileAlreadyExistsException ex) {
        duplicateRejected = true;
    }

    if (!duplicateRejected) {
        throw new AssertionError("Tạo tệp trùng phải bị từ chối");
    }
}
~~~

Ví dụ tập trung vào ngữ nghĩa tạo thư mục và tệp. Trong bộ kiểm thử hoàn chỉnh, cần bổ sung bước dọn thư mục thử nghiệm bằng cách xóa các mục con trước thư mục cha. Có thể dùng JUnit để biến các điều kiện này thành assertion tự động.

Các tình huống cần kiểm tra:

1. Tạo cây thư mục khi chưa có.
2. Gọi **createDirectories** lần thứ hai và xác nhận vẫn thành công.
3. Dùng **createDirectory** trên đường dẫn đã có và xác nhận nhận lỗi.
4. Dùng **createFile** trên đường dẫn đã có và xác nhận nhận lỗi.
5. Hai tiến trình cùng dùng **CREATE_NEW** cho một tên và chỉ một tiến trình tạo được.
6. Ghi với **TRUNCATE_EXISTING** và xác nhận nội dung cũ được thay hoàn toàn.
7. Ghi với **APPEND** và xác nhận nội dung cũ vẫn còn.
8. Thử thiếu quyền, thiếu thư mục cha, đường dẫn có thành phần không phải thư mục và thiết bị hết dung lượng.
9. Kiểm tra hành vi trên các hệ điều hành và hệ thống tệp nằm trong phạm vi hỗ trợ.

## 13. Những nguyên tắc cần giữ trong mã nguồn

- Xác định rõ điều kiện khi đường dẫn đã tồn tại trước khi chọn API.
- Dùng **createDirectories** để bảo đảm cây thư mục; dùng **createDirectory** khi cần tạo đúng một thư mục mới.
- Dùng **createFile** hoặc **CREATE_NEW** để cấm tạo trùng tên.
- Truyền **CREATE**, **TRUNCATE_EXISTING**, **APPEND** và **WRITE** một cách tường minh theo ý định.
- Tránh mô hình kiểm tra bằng **Files.exists** rồi mới thực hiện thao tác tạo mang tính quyết định.
- Phân biệt lỗi trùng tên với lỗi quyền truy cập, đường dẫn và thiết bị.
- Dùng charset rõ ràng, thường là UTF-8, cho dữ liệu văn bản.
- Giới hạn quyền ghi trên thư mục dữ liệu để tránh thay đổi đường dẫn ngoài dự kiến.
- Với dữ liệu quan trọng, không coi việc tạo được tệp rỗng là lưu thành công; cần xác nhận nội dung đã được ghi và có thể đọc lại.
- Kiểm thử điều kiện tồn tại, ghi đè, nối thêm và tranh chấp giữa các tiến trình trên môi trường triển khai.

Khi API thể hiện đúng ý định của ứng dụng, hành vi tạo thư mục và tệp trở nên dễ dự đoán hơn. Điều đó tạo nền tảng cho các bước ghi bản ghi, kiểm soát toàn vẹn, cập nhật an toàn và khôi phục dữ liệu trong hệ thống lưu trữ bằng tệp.

