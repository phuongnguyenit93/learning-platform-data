# Vòng đời từ tạo, đọc, cập nhật đến xóa dữ liệu trên tệp

Một ứng dụng chỉ thực sự lưu được dữ liệu bền vững khi dữ liệu vẫn còn sau khi tiến trình kết thúc hoặc máy khởi động lại. Với lưu trữ bằng tệp trong Java, vòng đời cơ bản gồm bốn thao tác: tạo tệp để ghi dữ liệu mới, đọc và kiểm tra dữ liệu đã lưu, cập nhật dữ liệu hiện có, rồi xóa dữ liệu khi không còn cần thiết.

Java cung cấp hai API nền tảng cho công việc này:

- **Path** biểu diễn đường dẫn đến tệp hoặc thư mục. Nó mô tả vị trí, không tự thực hiện thao tác đọc ghi.
- **Files** cung cấp các thao tác tạo thư mục, tạo tệp, đọc, ghi, sao chép, di chuyển và xóa.

Các ví dụ trong bài dùng Java 11 trở lên để có **Path.of**, **Files.readString** và **Files.writeString**. Những nguyên tắc về đường dẫn, vòng đời và xử lý lỗi vẫn áp dụng khi dùng API tương đương ở các phiên bản Java cũ hơn.

## 1. Mô hình vòng đời của một tệp dữ liệu

Một tệp dữ liệu thường đi qua chuỗi trạng thái sau:

1. **Chưa tồn tại:** ứng dụng chưa lưu bản ghi.
2. **Đã tạo:** đường dẫn và tệp đã được tạo; nội dung có thể vẫn chưa đầy đủ.
3. **Đã ghi hợp lệ:** nội dung đã được ghi theo định dạng mà ứng dụng hiểu.
4. **Đang được sử dụng:** ứng dụng đọc hoặc cập nhật bản ghi.
5. **Đã xóa:** tên tệp không còn tồn tại trong thư mục.

Không nên đồng nhất việc tạo được tệp với việc lưu thành công dữ liệu. Một tiến trình có thể bị dừng giữa lúc ghi, khiến tệp còn tồn tại nhưng chỉ chứa một phần nội dung. Vì vậy, ứng dụng cần xác định định dạng bản ghi, kiểm tra dữ liệu sau khi đọc và có chiến lược cập nhật an toàn.

Ví dụ, một ứng dụng lưu hồ sơ người dùng có thể tổ chức dữ liệu như sau:

~~~text
data/
└── records/
    ├── user-1001.properties
    ├── user-1002.properties
    └── user-1003.properties
~~~

Mỗi tệp lưu một bản ghi. Cách tổ chức này giúp tìm, sao lưu và xóa từng bản ghi dễ dàng. Nếu ứng dụng cần truy vấn nhiều tiêu chí hoặc cập nhật nhiều bản ghi trong cùng một giao dịch, lưu trữ bằng tệp có thể trở nên phức tạp; khi đó cần cân nhắc cơ chế lưu trữ phù hợp hơn.

Một định dạng bản ghi đơn giản có thể dùng các cặp khóa và giá trị:

~~~properties
version=1
id=user-1001
name=Nguyen Van An
status=ACTIVE
~~~

Ví dụ dùng **java.util.Properties** để minh họa việc đọc và ghi định dạng này. Với dữ liệu phức tạp hơn, có thể dùng JSON, CSV hoặc định dạng nhị phân cùng thư viện chuyên dụng. Dù chọn định dạng nào, ứng dụng nên quy định rõ phiên bản, mã hóa ký tự, trường bắt buộc và cách xử lý dữ liệu không hợp lệ.

## 2. Chuẩn bị Path và cấu trúc thư mục

Nên gom đường dẫn dữ liệu dưới một thư mục gốc do ứng dụng quản lý. Dùng **resolve** để nối các thành phần đường dẫn thay vì tự ghép chuỗi bằng dấu gạch chéo; cách viết này phù hợp với quy tắc đường dẫn của hệ điều hành.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path recordFile = recordsDir.resolve("user-1001.properties");
~~~

**normalize()** loại bỏ các thành phần đường dẫn dư thừa về mặt cú pháp, chẳng hạn **.** và một số cặp **..**. Nó không kiểm tra tệp có tồn tại hay không, cũng không tự ngăn được việc đi qua symbolic link.

Nếu tên tệp được tạo từ dữ liệu người dùng, hãy kiểm tra giá trị đó trước khi đưa vào đường dẫn. Ví dụ sau chỉ chấp nhận mã bản ghi gồm chữ ASCII, chữ số, dấu gạch dưới và dấu gạch ngang:

~~~java
import java.nio.file.Path;

static Path recordPath(Path dataRoot, String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
    }

    Path root = dataRoot.toAbsolutePath().normalize();
    Path file = root.resolve("records")
                    .resolve(id + ".properties")
                    .normalize();

    if (!file.startsWith(root)) {
        throw new IllegalArgumentException("Đường dẫn nằm ngoài thư mục dữ liệu");
    }
    return file;
}
~~~

Kiểm tra **startsWith** giúp phát hiện đường dẫn thoát khỏi thư mục gốc do thành phần **..**. Đây là kiểm tra đường dẫn theo cấu trúc; nếu thư mục dữ liệu có thể bị người khác thay đổi hoặc chứa symbolic link không đáng tin cậy, ứng dụng còn phải kiểm soát quyền truy cập thư mục và kiểm tra liên kết theo chính sách bảo mật của mình.

Trước khi tạo tệp con, cần tạo thư mục cha. **Files.createDirectories** tạo cả các thư mục còn thiếu và không báo lỗi chỉ vì thư mục đích đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = recordPath(dataRoot, "user-1001");
Files.createDirectories(file.getParent());
~~~

Không nên gọi **Files.exists** rồi mới tạo tệp với suy nghĩ rằng thao tác đó bảo đảm tệp chưa tồn tại. Một tiến trình khác có thể tạo tệp giữa hai lệnh. Hãy dùng chính sách mở tệp phù hợp để hệ điều hành xử lý tình huống tranh chấp.

## 3. Tạo tệp và lưu bản ghi mới

Có hai việc cần phân biệt:

- Tạo thư mục chứa dữ liệu bằng **Files.createDirectories**.
- Tạo tệp và ghi nội dung bằng **Files.createFile**, **Files.write** hoặc **Files.writeString**.

Nếu cần tạo một tệp rỗng, dùng **Files.createFile**. Lệnh này báo **FileAlreadyExistsException** nếu tệp đã có. Nếu cần tạo và ghi nội dung trong một thao tác, dùng **CREATE_NEW** để tránh vô tình ghi đè bản ghi cũ.

~~~java
import java.io.IOException;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Properties;

static void createRecord(Path file, String id, String name) throws IOException {
    Files.createDirectories(file.getParent());

    Properties record = new Properties();
    record.setProperty("version", "1");
    record.setProperty("id", id);
    record.setProperty("name", name);
    record.setProperty("status", "ACTIVE");

    StringWriter buffer = new StringWriter();
    record.store(buffer, "User record");

    Files.writeString(
        file,
        buffer.toString(),
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );
}
~~~

**CREATE_NEW** yêu cầu tạo tệp mới và thất bại nếu tên tệp đã được sử dụng. Đây là lựa chọn phù hợp cho thao tác tạo bản ghi, vì một lệnh tạo trùng không được âm thầm thay thế dữ liệu cũ.

**Properties.store(Writer, ...)** ghi dữ liệu qua **Writer**; khi đọc, dùng **Properties.load(Reader)** để áp dụng cùng cách giải mã ký tự. Trong ví dụ, **Files.writeString** mã hóa nội dung bằng UTF-8. Luôn chỉ định charset rõ ràng để dữ liệu tiếng Việt không phụ thuộc cấu hình mặc định của máy.

Đoạn mã trên phù hợp với ví dụ cơ bản. Nếu dữ liệu quan trọng và cần chịu được sự cố ngay trong lúc tạo, hãy ghi vào tệp tạm, yêu cầu hệ điều hành đồng bộ nội dung xuống thiết bị lưu trữ, rồi chuyển tệp tạm thành tên chính thức. Việc tạo tên chính thức đồng thời với nhiều tiến trình vẫn cần cơ chế khóa hoặc một quy tắc phân quyền ghi thống nhất.

## 4. Đọc và kiểm tra dữ liệu

Với tệp nhỏ, **Files.readString** đọc toàn bộ nội dung thành một chuỗi. Với tệp có cấu trúc như ví dụ, có thể dùng **Files.newBufferedReader** và **Properties.load**:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

static Properties readRecord(Path file, String expectedId) throws IOException {
    Properties record = new Properties();

    try (Reader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        record.load(reader);
    }

    String version = record.getProperty("version");
    String id = record.getProperty("id");
    String name = record.getProperty("name");

    if (!"1".equals(version)) {
        throw new IOException("Phiên bản bản ghi không được hỗ trợ");
    }
    if (!expectedId.equals(id)) {
        throw new IOException("Mã bản ghi không khớp với đường dẫn");
    }
    if (name == null || name.isBlank()) {
        throw new IOException("Bản ghi thiếu tên");
    }

    return record;
}
~~~

Khối **try** tự đóng **Reader**, kể cả khi quá trình phân tích dữ liệu phát sinh lỗi. Sau khi đọc, ứng dụng kiểm tra phiên bản, mã định danh và các trường bắt buộc trước khi sử dụng. Tệp có thể tồn tại nhưng sai định dạng, bị cắt cụt hoặc chứa dữ liệu cũ hơn phiên bản hiện tại.

Đối với tệp lớn, tránh đọc toàn bộ nội dung vào bộ nhớ. Dùng **BufferedReader** để xử lý từng dòng hoặc **InputStream** để xử lý dữ liệu theo từng khối. Nếu dùng **Files.lines**, phải đóng **Stream** bằng try-with-resources:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
    lines.forEach(line -> {
        // Phân tích và xử lý từng dòng
    });
}
~~~

Không nên dựa vào một lần gọi **Files.exists** để kết luận lần đọc sau chắc chắn thành công. Tệp có thể bị xóa, đổi tên hoặc thay quyền truy cập ngay sau lần kiểm tra. Hãy thực hiện thao tác đọc và xử lý các ngoại lệ mà thao tác đó trả về.

## 5. Cập nhật bản ghi an toàn

Cách cập nhật đơn giản là mở tệp hiện tại rồi ghi đè nội dung mới. Tuy nhiên, nếu ứng dụng bị dừng giữa lúc ghi, tệp có thể chỉ còn một phần nội dung mới. Với dữ liệu cần bảo vệ, nên ghi toàn bộ phiên bản mới vào một tệp tạm nằm cùng thư mục, sau đó đổi tên tệp tạm thành tệp chính.

Quy trình cập nhật thường gồm:

1. Đọc bản ghi hiện tại.
2. Kiểm tra định dạng và các điều kiện nghiệp vụ.
3. Thay đổi dữ liệu trong bộ nhớ.
4. Ghi phiên bản mới vào tệp tạm.
5. Gọi **FileChannel.force(true)** để yêu cầu đồng bộ nội dung và metadata của tệp.
6. Di chuyển tệp tạm sang tên chính bằng **ATOMIC_MOVE** nếu hệ thống tệp hỗ trợ.
7. Dọn tệp tạm nếu quá trình cập nhật thất bại.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
        parent,
        absoluteTarget.getFileName().toString() + ".",
        ".tmp"
    );

    boolean moved = false;
    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        try {
            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            // Phương án dự phòng này không bảo đảm tính nguyên tử.
            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.REPLACE_EXISTING
            );
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Tệp tạm được tạo trong cùng thư mục với tệp đích để tăng khả năng hai tệp nằm trên cùng hệ thống tệp, điều kiện thường cần cho thao tác đổi tên nguyên tử. **force(true)** yêu cầu đồng bộ dữ liệu và metadata của tệp tạm trước khi thay thế tệp chính.

**ATOMIC_MOVE** chỉ hoạt động khi nhà cung cấp hệ thống tệp hỗ trợ. Nhánh dự phòng dùng **REPLACE_EXISTING** có thể giúp ứng dụng tiếp tục hoạt động, nhưng không còn bảo đảm rằng người đọc chỉ thấy toàn bộ phiên bản cũ hoặc toàn bộ phiên bản mới. Nếu tính nguyên tử là yêu cầu bắt buộc, hãy dừng và báo lỗi khi không hỗ trợ thay vì dùng nhánh dự phòng. Hành vi thay thế tệp đích khi kết hợp **ATOMIC_MOVE** còn phụ thuộc nhà cung cấp hệ thống tệp; cần kiểm thử trên môi trường triển khai thực tế.

Có thể kết hợp hàm trên với **Properties** để cập nhật trường tên:

~~~java
import java.io.IOException;
import java.io.StringWriter;
import java.nio.file.Path;
import java.util.Properties;

static void updateName(Path file, String expectedId, String newName)
        throws IOException {
    Properties record = readRecord(file, expectedId);
    record.setProperty("name", newName);

    StringWriter buffer = new StringWriter();
    record.store(buffer, "User record");
    writeAtomically(file, buffer.toString());
}
~~~

Hàm này minh họa thao tác đọc, thay đổi rồi ghi lại. Nếu có nhiều tiến trình cùng cập nhật, hai tiến trình có thể cùng đọc phiên bản cũ và lần ghi sau làm mất thay đổi của lần ghi trước. Khi đó cần khóa xuyên tiến trình bao trọn cả chuỗi đọc, kiểm tra, thay đổi và ghi.

## 6. Đồng bộ khi nhiều tiến trình cùng truy cập

**FileLock** của Java có thể dùng để phối hợp các tiến trình cùng tuân theo một quy ước khóa. Một cách phổ biến là dùng một tệp khóa riêng cạnh tệp dữ liệu:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path lockPath = file.resolveSibling(
    file.getFileName().toString() + ".lock"
);

try (FileChannel channel = FileChannel.open(
         lockPath,
         StandardOpenOption.CREATE,
         StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    // Đọc bản ghi, kiểm tra, cập nhật và ghi tệp
    // trong cùng phạm vi khóa.
}
~~~

Tất cả tiến trình ghi vào cùng bản ghi phải dùng cùng quy ước và cùng tệp khóa. **FileLock** thường mang tính hợp tác: một tiến trình không lấy khóa vẫn có thể ghi nếu nó bỏ qua quy ước. Khóa tệp cũng không thay thế việc đồng bộ luồng trong cùng JVM; các khóa chồng lấn trong một JVM có thể phát sinh **OverlappingFileLockException**.

Không xóa tệp khóa sau mỗi lần sử dụng. Nếu một tiến trình đang khóa một tệp rồi tiến trình khác xóa tên tệp đó và tạo tệp khóa mới, các tiến trình có thể vô tình khóa hai đối tượng tệp khác nhau. Giữ tên tệp khóa ổn định trong suốt thời gian các tiến trình có thể truy cập dữ liệu.

## 7. Xóa tệp và dọn dẹp dữ liệu

Để xóa một bản ghi, dùng **Files.deleteIfExists**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteRecord(Path file) throws IOException {
    return Files.deleteIfExists(file);
}
~~~

Kết quả **true** cho biết tệp đã bị xóa; **false** nghĩa là tệp không tồn tại tại thời điểm thao tác. Nếu cần phân biệt các tình huống lỗi, hãy để ngoại lệ được xử lý ở tầng gọi:

- **NoSuchFileException:** đường dẫn không tồn tại tại thời điểm thao tác.
- **AccessDeniedException:** tiến trình không có quyền cần thiết hoặc hệ điều hành từ chối thao tác.
- **DirectoryNotEmptyException:** thư mục còn chứa mục con nên không thể xóa bằng thao tác xóa thư mục thông thường.
- **IOException:** lỗi vào/ra khác, cần ghi log và quyết định có thử lại hay không.

Muốn xóa cả một cây thư mục, phải xóa các tệp con trước rồi mới xóa thư mục cha. Có thể duyệt bằng **Files.walk** và sắp xếp đường dẫn theo thứ tự ngược:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.stream.Stream;

static void deleteTree(Path directory) throws IOException {
    if (!Files.exists(directory)) {
        return;
    }

    try (Stream<Path> paths = Files.walk(directory)) {
        for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Ví dụ dùng **Stream.toList**, có từ Java 16. Với Java 11, có thể dùng **collect(Collectors.toList())** thay thế. Chỉ gọi hàm xóa cây trên thư mục mà ứng dụng xác định rõ quyền sở hữu; kiểm tra lại đường dẫn gốc trước khi xóa để tránh xóa nhầm dữ liệu ngoài phạm vi.

Xóa tệp thường chỉ loại bỏ tên tệp khỏi hệ thống tệp. Nó không bảo đảm dữ liệu đã bị ghi đè vật lý hoặc không thể khôi phục, đặc biệt trên SSD, hệ thống tệp có journal hoặc thiết bị lưu trữ có cơ chế wear-leveling. Nếu yêu cầu là xóa an toàn theo quy định, cần chính sách phù hợp với loại thiết bị và hệ thống lưu trữ.

## 8. Độ bền, phục hồi và sao lưu

Tính nguyên tử và tính bền vững giải quyết hai vấn đề khác nhau:

- **Nguyên tử:** người đọc không quan sát thấy một phần của nội dung mới trong lúc thay thế tệp, nếu thao tác nguyên tử được hỗ trợ và các bên truy cập tuân theo quy ước.
- **Bền vững:** dữ liệu đã được xác nhận ghi vẫn tồn tại sau sự cố mất điện hoặc hệ điều hành dừng đột ngột.

**FileChannel.force(true)** yêu cầu đồng bộ nội dung và metadata của tệp. Tuy vậy, bảo đảm cuối cùng còn phụ thuộc hệ điều hành, hệ thống tệp, bộ điều khiển và thiết bị lưu trữ. Với yêu cầu chịu được mất điện nghiêm ngặt, cần xem xét đồng bộ metadata thư mục sau thao tác đổi tên; Java NIO không cung cấp cách đồng bộ thư mục hoạt động đồng nhất trên mọi nền tảng.

Một chính sách phục hồi nên trả lời được các câu hỏi sau:

- Nếu còn tệp **.tmp** sau khi khởi động lại, ứng dụng sẽ bỏ qua, kiểm tra hay khôi phục nó?
- Nếu tệp chính không đọc được, có bản sao lưu hợp lệ để phục hồi không?
- Làm thế nào để nhận biết bản ghi bị cắt cụt hoặc sai định dạng?
- Khi nâng cấp định dạng, ứng dụng có thể đọc phiên bản cũ hoặc chuyển đổi an toàn không?

Có thể lưu phiên bản định dạng trong từng bản ghi, kiểm tra trường bắt buộc và dùng checksum để phát hiện nội dung bị thay đổi ngoài dự kiến. Sao lưu nên tạo từ một trạng thái nhất quán; nếu có nhiều tiến trình ghi, hãy phối hợp cùng cơ chế khóa hoặc dùng quy trình snapshot riêng. Một lệnh sao chép tệp trong lúc tiến trình khác đang ghi không tự động tạo ra bản sao nhất quán.

## 9. Kiểm thử toàn bộ vòng đời

Nên kiểm thử trên thư mục tạm để không tác động đến dữ liệu thật. Một bài kiểm thử vòng đời tối thiểu cần xác nhận:

1. Tạo bản ghi mới thành công.
2. Tạo lại cùng mã bản ghi trả về lỗi trùng tệp và không làm mất dữ liệu cũ.
3. Đọc lại nhận được đúng giá trị đã ghi, kể cả ký tự tiếng Việt.
4. Tệp sai phiên bản hoặc thiếu trường bắt buộc bị từ chối.
5. Cập nhật xong thì lần đọc tiếp theo nhận được giá trị mới.
6. Xóa bản ghi thành công; gọi xóa lần nữa cho kết quả không còn tệp.
7. Hai tiến trình cập nhật đồng thời không âm thầm ghi mất dữ liệu khi cả hai tuân thủ cùng cơ chế khóa.

Với thao tác cập nhật nguyên tử, nên kiểm tra thêm tình huống lỗi trước khi di chuyển tệp tạm và tình huống hệ thống tệp không hỗ trợ **ATOMIC_MOVE**. Nếu ứng dụng cần độ bền cao, hãy kiểm thử quy trình phục hồi từ tệp tạm, bản sao lưu và bản ghi không hợp lệ. Các kiểm thử này giúp phát hiện lỗi về hành vi thực tế của hệ thống tệp mà kiểm thử chỉ dựa trên chuỗi trong bộ nhớ không thể tìm ra.

## 10. Những nguyên tắc cần giữ trong mã nguồn

- Dùng **Path** và **resolve** để quản lý đường dẫn; không ghép đường dẫn bằng chuỗi tùy tiện.
- Chọn charset rõ ràng, thường là UTF-8, cho dữ liệu văn bản.
- Dùng **CREATE_NEW** khi tạo bản ghi để tránh ghi đè ngoài ý muốn.
- Đọc và xác thực định dạng trước khi dùng dữ liệu.
- Với bản ghi quan trọng, ghi tệp tạm rồi thay thế tệp chính; hiểu rõ giới hạn của **ATOMIC_MOVE** và **force**.
- Khóa xuyên tiến trình nếu nhiều tiến trình có thể cùng thực hiện thao tác đọc-sửa-ghi.
- Đóng stream, reader, writer và channel bằng try-with-resources.
- Xử lý ngoại lệ theo ý nghĩa nghiệp vụ; ghi log đủ đường dẫn và thao tác nhưng tránh ghi dữ liệu nhạy cảm vào log.
- Sao lưu từ trạng thái nhất quán và có quy trình kiểm tra, phục hồi bản sao.
- Kiểm thử cả đường đi thành công lẫn tệp thiếu, tệp hỏng, quyền truy cập bị từ chối và lỗi trong lúc cập nhật.

Khi thiết kế vòng đời tệp, hãy xem mỗi lần ghi là một thay đổi trạng thái cần được kiểm tra và có cách phục hồi. Cách tiếp cận này giúp ứng dụng Java quản lý dữ liệu tệp có trật tự, hạn chế ghi đè ngoài ý muốn và giảm nguy cơ mất dữ liệu khi có sự cố.

