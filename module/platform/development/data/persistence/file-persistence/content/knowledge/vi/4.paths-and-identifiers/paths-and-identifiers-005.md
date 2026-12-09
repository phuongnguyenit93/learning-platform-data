# Kiểm tra đường dẫn có nằm trong thư mục được phép

Một ứng dụng thường nhận tên tệp từ người dùng, cấu hình, yêu cầu HTTP hoặc một mục bên trong gói nén. Ứng dụng có thể cần đọc ảnh trong thư mục tải lên, lưu báo cáo vào vùng dữ liệu riêng hoặc giải nén tài liệu vào một thư mục đích. Nếu chỉ nối chuỗi đường dẫn mà không kiểm tra, đầu vào như **../secrets/config.json** có thể khiến chương trình truy cập ra ngoài vùng dữ liệu dự kiến.

Kiểm tra đường dẫn có nằm trong thư mục được phép là một bước bảo vệ quan trọng khi làm việc với tệp trong Java. Cần phân biệt kiểm tra cấu trúc đường dẫn (lexical check) với kiểm tra vị trí thực trên filesystem (real path), hiểu ảnh hưởng của symbolic link và xử lý khoảng thời gian giữa kiểm tra với thao tác sử dụng. Một phép kiểm tra chuỗi đơn giản không đủ để bảo vệ dữ liệu.

## 1. Bài toán đường dẫn thoát khỏi thư mục gốc

Giả sử ứng dụng chỉ cho phép người dùng tải tệp từ thư mục:

~~~text
/var/app/uploads
~~~

Ứng dụng nhận tên tệp từ request rồi ghép trực tiếp:

~~~java
Path file = Path.of("/var/app/uploads/" + userInput);
byte[] data = Files.readAllBytes(file);
~~~

Nếu người dùng gửi **avatar.png**, đường dẫn trỏ đến tệp dự kiến. Nhưng nếu gửi **../../etc/passwd**, đường dẫn sau khi hệ điều hành phân giải có thể trỏ ra ngoài thư mục uploads. Đây là lỗi path traversal, còn thường được gọi là directory traversal.

Một ví dụ khác xuất hiện khi giải nén tệp ZIP. Archive có thể chứa một entry tên **../../outside.txt**. Nếu chương trình lấy tên entry rồi ghi thẳng vào thư mục giải nén, entry có thể ghi đè tệp bên ngoài thư mục đích. Lỗi này thường được gọi là Zip Slip.

Mục tiêu của kiểm tra không chỉ là loại bỏ chuỗi **..**. Ứng dụng cần bảo đảm đường dẫn sau khi xử lý vẫn là một hậu duệ hợp lệ của thư mục gốc được cho phép, xét cả quy tắc của provider và cấu trúc thật trên filesystem.

## 2. Path là cấu trúc, không phải chuỗi ký tự

Java NIO dùng **Path** để biểu diễn một đường dẫn. Một Path gồm các thành phần theo quy tắc của filesystem provider, có thể có root, tên thư mục, tên tệp và các phần tử đặc biệt như **.** hoặc **..**.

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| **isAbsolute()** | Cho biết đường dẫn có phải đường dẫn tuyệt đối hay không |
| **getRoot()** | Lấy phần root nếu có |
| **resolve(other)** | Ghép một đường dẫn khác vào đường dẫn hiện tại |
| **normalize()** | Loại bỏ các phần tử dư thừa như **.** và rút gọn cặp tên với **..** theo cú pháp |
| **startsWith(other)** | Kiểm tra đường dẫn có bắt đầu bằng một đường dẫn khác theo ranh giới thành phần hay không |
| **toAbsolutePath()** | Chuyển đường dẫn thành tuyệt đối dựa trên thư mục làm việc |
| **toRealPath()** | Lấy đường dẫn thực trên filesystem, thường phân giải symbolic link và yêu cầu đối tượng tồn tại |

Không nên nối đường dẫn bằng toán tử chuỗi hoặc tự thêm dấu gạch chéo. Windows có dấu phân cách và quy tắc ổ đĩa khác Unix; provider cũng có thể có cách diễn giải riêng. Dùng Path giúp Java xử lý những khác biệt này.

Một lỗi phổ biến là kiểm tra bằng chuỗi:

~~~java
String root = "/var/app/uploads";
String candidate = "/var/app/uploads-backup/secret.txt";

System.out.println(candidate.startsWith(root)); // true
~~~

Kết quả trên là **true** dù tệp không nằm trong thư mục uploads. Hai đường dẫn chỉ giống tiền tố ký tự. Với Path, phép so sánh theo thành phần:

~~~java
Path root = Path.of("/var/app/uploads");
Path candidate = Path.of("/var/app/uploads-backup/secret.txt");

System.out.println(candidate.startsWith(root)); // false
~~~

**Path.startsWith** không phải phép so sánh chuỗi; nó kiểm tra ranh giới thành phần theo provider của đường dẫn.

## 3. Chuẩn hóa và kiểm tra containment theo cú pháp

Với một thư mục gốc đã tồn tại, cách kiểm tra cơ bản là:

1. Chuyển thư mục gốc thành đường dẫn tuyệt đối.
2. Chuẩn hóa thư mục gốc.
3. Phân tích đầu vào thành Path bằng cùng filesystem provider.
4. Từ chối đầu vào tuyệt đối hoặc có root riêng.
5. Ghép đầu vào vào thư mục gốc rồi chuẩn hóa.
6. Kiểm tra đường dẫn kết quả vẫn bắt đầu bằng thư mục gốc.

Ví dụ:

~~~java
import java.nio.file.Path;

static Path resolveLexicallyInside(Path allowedRoot, String userInput) {
    Path root = allowedRoot.toAbsolutePath().normalize();

    if (userInput == null || userInput.isBlank()) {
        throw new IllegalArgumentException("Đường dẫn đầu vào đang rỗng");
    }

    Path requested = root.getFileSystem().getPath(userInput);

    // Chặn đường dẫn tuyệt đối và các dạng có root riêng của provider.
    if (requested.isAbsolute() || requested.getRoot() != null) {
        throw new SecurityException("Chỉ chấp nhận đường dẫn tương đối");
    }

    Path candidate = root.resolve(requested).normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Đường dẫn nằm ngoài thư mục được phép");
    }

    return candidate;
}
~~~

Tên hàm có chữ **Lexically** để nhấn mạnh đây chỉ là kiểm tra theo cú pháp đường dẫn. Hàm ngăn trường hợp đường dẫn tương đối chứa nhiều thành phần **..** thoát khỏi root. Nó chưa xác minh symbolic link hoặc vị trí thật của tệp.

### Vì sao phải kiểm tra đường dẫn tuyệt đối trước khi resolve?

Nếu đối số truyền vào **resolve** là một đường dẫn tuyệt đối, kết quả có thể chính là đường dẫn tuyệt đối đó thay vì đường dẫn được nối dưới root. Vì thế, cần từ chối đường dẫn tuyệt đối trước khi ghép.

Trên một số provider, dạng đường dẫn có root nhưng không được coi là tuyệt đối vẫn có ý nghĩa riêng. Kiểm tra cả **getRoot()** giúp tránh chấp nhận những dạng rooted path như vậy. Chi tiết cụ thể phụ thuộc filesystem provider, do đó hãy thử nghiệm với hệ điều hành triển khai.

### Vì sao dùng Path.startsWith?

**startsWith** so sánh theo thành phần đường dẫn. Ví dụ, thư mục **/srv/data** là tiền tố thành phần của **/srv/data/reports/a.csv**, nhưng không phải tiền tố thành phần của **/srv/data-old/a.csv**.

Hai Path phải thuộc filesystem provider tương thích. Trong ví dụ, đầu vào được tạo qua **root.getFileSystem().getPath(...)** để giữ cùng provider với root. Điều này cũng hữu ích khi ứng dụng dùng một filesystem khác như ZIP filesystem.

## 4. Ví dụ lưu tệp trong thư mục được phép

Giả sử ứng dụng lưu các bản xuất vào thư mục **data/exports**. Ta có thể dùng hàm kiểm tra thư mục cha thực trước khi tạo tệp:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path exportRoot = Path.of("data", "exports");
// Thư mục monthly đã được ứng dụng tạo và quản lý quyền truy cập.
Path destination = resolveNewFileParentInside(exportRoot, "monthly/report.txt");

Files.writeString(
    destination,
    "Báo cáo tháng",
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE
);
~~~

**CREATE_NEW** yêu cầu tạo tệp mới và thất bại nếu mục đích đã tồn tại. Tùy chọn này hữu ích khi không muốn vô tình ghi đè tệp cũ. Nó không tự giải quyết mọi vấn đề symbolic link ở các thư mục cha; phần đó cần được kiểm tra riêng.

Trong ứng dụng thực tế, nên lấy thư mục gốc từ cấu hình đáng tin cậy, khởi tạo và xác minh nó khi ứng dụng bắt đầu. Không lấy root trực tiếp từ request của người dùng, nếu không thì người dùng có thể tự chọn vùng mà họ muốn kiểm soát.

## 5. Symbolic link: đường dẫn hợp lệ về cú pháp nhưng trỏ ra ngoài

Chuẩn hóa chỉ xử lý các thành phần tên đường dẫn. Nó không đi vào filesystem để biết một thư mục có phải symbolic link hay không.

Giả sử cây thư mục như sau:

~~~text
/var/app/uploads/
├── images/
│   └── avatar.png
└── external -> /etc
~~~

Đầu vào **external/passwd** không chứa **..**. Sau khi resolve và normalize, đường dẫn vẫn nằm dưới **/var/app/uploads** về mặt cú pháp. Nhưng khi hệ điều hành đi theo symbolic link **external**, đối tượng thật lại là **/etc/passwd**.

Đây là lý do cần phân biệt:

- **Lexical containment:** đường dẫn sau khi resolve và normalize nằm dưới root theo cấu trúc tên.
- **Physical containment:** đối tượng thực sau khi filesystem phân giải symbolic link vẫn nằm dưới root thật.

### Kiểm tra đối tượng đã tồn tại bằng toRealPath

Với một tệp hoặc thư mục đã tồn tại, có thể lấy đường dẫn thực của cả root và candidate rồi so sánh:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveExistingInside(Path allowedRoot, String userInput)
        throws IOException {
    Path lexicalCandidate =
        resolveLexicallyInside(allowedRoot, userInput);

    Path realRoot = allowedRoot.toRealPath();
    Path realCandidate = lexicalCandidate.toRealPath();

    if (!realCandidate.startsWith(realRoot)) {
        throw new SecurityException(
            "Đối tượng thực nằm ngoài thư mục được phép");
    }

    return realCandidate;
}
~~~

**toRealPath()** mặc định đi theo symbolic link và trả về đường dẫn thực. Nếu symbolic link trong root dẫn ra ngoài, đường dẫn thực của candidate không còn bắt đầu bằng realRoot và phép kiểm tra thất bại.

Phương thức này yêu cầu đối tượng tồn tại và có thể truy cập. Nếu tệp không tồn tại, nó có thể ném **NoSuchFileException**. Nếu thiếu quyền đi qua thư mục hoặc đọc metadata, có thể phát sinh lỗi I/O hoặc lỗi truy cập. Không nên bắt mọi lỗi rồi coi như đường dẫn hợp lệ.

### Kiểm tra tệp mới cần tạo

Tệp đích chưa tồn tại nên không thể gọi **toRealPath()** trên chính tệp đó. Một cách kiểm tra thông thường là:

1. Kiểm tra cú pháp đường dẫn và containment.
2. Lấy thư mục cha của tệp đích.
3. Gọi **toRealPath()** trên thư mục cha hiện có.
4. Kiểm tra thư mục cha thực nằm trong root thực.
5. Dùng tên tệp cuối để tạo đích dưới thư mục cha thực.

Ví dụ khung xử lý:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveNewFileParentInside(Path allowedRoot, String userInput)
        throws IOException {
    Path lexicalCandidate =
        resolveLexicallyInside(allowedRoot, userInput);

    Path realRoot = allowedRoot.toRealPath();
    Path parent = lexicalCandidate.getParent();

    if (parent == null) {
        throw new SecurityException("Không có thư mục cha hợp lệ");
    }

    Path realParent = parent.toRealPath();

    if (!realParent.startsWith(realRoot)) {
        throw new SecurityException(
            "Thư mục cha thực nằm ngoài vùng được phép");
    }

    Path fileName = lexicalCandidate.getFileName();
    if (fileName == null) {
        throw new SecurityException("Thiếu tên tệp đích");
    }

    Path destination = realParent.resolve(fileName).normalize();

    if (!destination.startsWith(realRoot)) {
        throw new SecurityException("Đích tạo nằm ngoài vùng được phép");
    }

    return destination;
}
~~~

Đoạn mã giả định thư mục cha đã tồn tại. Nếu ứng dụng phải tạo nhiều thư mục con, mỗi thành phần mới cần được tạo và kiểm soát theo một giao thức phù hợp. Chỉ kiểm tra đường dẫn một lần rồi tạo một cây thư mục phức tạp có thể để lại khoảng trống cho symbolic link hoặc thay đổi đồng thời.

## 6. TOCTOU: đường dẫn có thể thay đổi sau khi kiểm tra

Ngay cả khi kiểm tra real path thành công, một tiến trình khác có quyền ghi vào cây thư mục có thể thay đổi cấu trúc sau bước kiểm tra nhưng trước lúc mở tệp. Ví dụ:

1. Ứng dụng kiểm tra **uploads/user-1/report.txt** và thấy nó nằm trong root.
2. Một tiến trình khác đổi tên thư mục **user-1** rồi đặt một symbolic link cùng tên trỏ ra ngoài.
3. Ứng dụng mở lại đường dẫn theo tên cũ.
4. Hệ điều hành đi theo symbolic link mới và truy cập một đối tượng khác.

Khoảng cách giữa kiểm tra và sử dụng này gọi là TOCTOU (time-of-check to time-of-use). Kiểm tra đường dẫn rồi mở theo đường dẫn đó không tự tạo thành một thao tác nguyên tử.

Các biện pháp giảm rủi ro:

- Không cho tài khoản không tin cậy quyền tạo, xóa hoặc đổi tên thư mục cha của vùng lưu trữ.
- Dùng thư mục gốc riêng, quyền sở hữu rõ ràng và quyền tối thiểu.
- Tạo tệp mới bằng **CREATE_NEW** khi không được phép ghi đè.
- Khi cần từ chối symbolic link ở thành phần cuối, sử dụng API mở tệp hỗ trợ **LinkOption.NOFOLLOW_LINKS**.
- Với yêu cầu bảo mật cao, dùng thao tác tương đối qua directory handle như **SecureDirectoryStream** nếu provider hỗ trợ.
- Tránh kiểm tra một đường dẫn rồi dùng lại chuỗi đầu vào ở một thời điểm khác.

**NOFOLLOW_LINKS** không phải giải pháp tổng quát cho mọi thành phần của đường dẫn. Với nhiều API, tùy chọn này chỉ kiểm soát symbolic link ở đối tượng cuối cùng; các thư mục cha vẫn có thể được phân giải theo quy tắc của provider.

## 7. SecureDirectoryStream cho thao tác tương đối an toàn hơn

**SecureDirectoryStream** là một API trong Java NIO cho phép thao tác tương đối với một thư mục đã mở. Thay vì phân giải lại toàn bộ đường dẫn từ tên root ở mỗi thao tác, chương trình giữ một handle đến thư mục và thao tác với tên tương đối bên trong handle đó.

Provider có thể không hỗ trợ API này. Có thể kiểm tra khi mở thư mục:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;

Path root = Path.of("data", "exports").toRealPath();

try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
    if (stream instanceof SecureDirectoryStream<?>) {
        System.out.println("Provider hỗ trợ SecureDirectoryStream");
    } else {
        System.out.println("Provider không hỗ trợ SecureDirectoryStream");
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể mở thư mục gốc", e);
}
~~~

Khi hỗ trợ, có thể ép kiểu sau khi đã kiểm tra loại stream và dùng các phương thức tương đối như **newByteChannel**, **newDirectoryStream**, **deleteFile** hoặc **move**. Ví dụ tạo một tệp mới ngay trong thư mục đang mở:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.nio.file.OpenOption;
import java.util.Set;

Path root = Path.of("data", "exports").toRealPath();

try (DirectoryStream<Path> stream = Files.newDirectoryStream(root)) {
    if (!(stream instanceof SecureDirectoryStream<?>)) {
        throw new UnsupportedOperationException(
            "Filesystem không hỗ trợ thao tác thư mục an toàn");
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> secure =
        (SecureDirectoryStream<Path>) stream;

    Path fileName = root.getFileSystem().getPath("report.txt");
    Set<OpenOption> options = Set.of(
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

    try (SeekableByteChannel channel =
             secure.newByteChannel(fileName, options)) {
        channel.write(ByteBuffer.wrap("Báo cáo".getBytes(
            java.nio.charset.StandardCharsets.UTF_8)));
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể tạo báo cáo an toàn", e);
}
~~~

Ví dụ chỉ tạo một tên tệp trực tiếp trong thư mục đã mở. Với đường dẫn nhiều cấp, cần đi từng thành phần bằng các directory stream tương đối và dùng **NOFOLLOW_LINKS** khi mở thư mục con để tránh đi theo symbolic link ngoài ý muốn. Mỗi stream con phải được đóng đúng cách.

SecureDirectoryStream giúp giảm phụ thuộc vào việc phân giải lại đường dẫn từ đầu và chống một số kiểu thay thế thư mục trong lúc thao tác. Nó không được mọi provider hỗ trợ và không thay thế việc thiết kế quyền trên cây thư mục.

## 8. Phòng lỗi Zip Slip khi giải nén

Khi giải nén ZIP, không được tin tên entry. Mỗi tên phải được chuyển thành Path, kiểm tra không phải absolute/rooted path, chuẩn hóa dưới thư mục đích và kiểm tra containment trước khi ghi.

Ví dụ kiểm tra tên entry:

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.util.zip.ZipEntry;

static Path resolveZipEntry(Path destinationRoot, ZipEntry entry) throws IOException {
    Path root = destinationRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(entry.getName());

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("ZIP entry dùng đường dẫn tuyệt đối");
    }

    Path output = root.resolve(relative).normalize();

    if (!output.startsWith(root)) {
        throw new SecurityException("ZIP entry thoát khỏi thư mục giải nén");
    }

    return output;
}
~~~

Với một archive có entry **docs/readme.txt**, kết quả là một tệp con của thư mục đích. Với entry **../../outside.txt**, sau normalize đường dẫn thoát ra ngoài và bị từ chối.

Khi ghi nội dung entry, nên tạo thư mục cha cần thiết và dùng **CREATE_NEW** nếu không muốn entry ghi đè tệp đã tồn tại. Nếu chính sách cho phép ghi đè, phải xác định rõ quy tắc xử lý trùng tên và bảo vệ các tệp hiện hữu.

Kiểm tra lexical containment là điều kiện bắt buộc nhưng chưa đủ nếu thư mục đích đã có symbolic link hoặc có tiến trình khác có thể thay đổi cây thư mục. Hãy giải nén vào một thư mục staging mới, do ứng dụng kiểm soát quyền truy cập, rồi xác minh kết quả trước khi chuyển sang vị trí sử dụng. Nếu môi trường có thể bị tác động đồng thời, cần áp dụng thêm biện pháp chống symlink và TOCTOU.

## 9. Những lỗi thường gặp khi kiểm tra đường dẫn

| Cách làm sai | Vấn đề | Cách xử lý |
|---|---|---|
| Dùng String.startsWith | Nhầm tiền tố ký tự với ranh giới thư mục | Dùng Path.startsWith |
| Chỉ gọi normalize | Không phân giải symbolic link | Kiểm tra real path khi đối tượng đã tồn tại |
| Không từ chối absolute path | resolve có thể bỏ qua root | Kiểm tra isAbsolute và getRoot trước khi resolve |
| Ghép bằng dấu gạch chéo | Khác biệt giữa Windows và Unix | Dùng Path.resolve |
| Kiểm tra rồi mở lại sau đó | Có thể bị thay đổi đường dẫn giữa hai thao tác | Giảm quyền ghi thư mục; dùng thao tác qua directory handle khi cần |
| Chỉ kiểm tra tệp cuối | Bỏ sót symbolic link trong thư mục cha | Xác minh toàn bộ đường dẫn thực hoặc dùng secure directory operations |
| Bỏ qua lỗi toRealPath | Có thể coi tệp không tồn tại hoặc không truy cập được là hợp lệ | Phân loại và xử lý lỗi rõ ràng |
| Giải nén trực tiếp vào thư mục dùng chung | Archive có thể ghi đè dữ liệu hoặc tương tác với symlink | Dùng staging riêng, containment check và chính sách tạo tệp rõ ràng |

Không nên dùng biểu thức chính quy để loại bỏ mọi chuỗi **..** như biện pháp chính. Một chuỗi có thể được mã hóa, dùng dấu phân cách khác hoặc được provider diễn giải theo cách riêng. Phân tích bằng Path rồi kiểm tra containment phù hợp với ngữ nghĩa filesystem hơn.

Nếu đầu vào đến từ URL, hãy giải mã theo đúng giao thức một lần ở ranh giới tiếp nhận request rồi mới chuyển thành Path. Tránh giải mã lặp lại vì một chuỗi đã được kiểm tra có thể biến thành dấu phân cách hoặc thành phần traversal sau lần giải mã tiếp theo.

## 10. Thiết kế API nhận đường dẫn an toàn

Một lớp lưu trữ nên nhận root đã được cấu hình và chỉ cung cấp các thao tác có giới hạn. Không nên để mọi tầng trong ứng dụng tự nối chuỗi và tự quyết định thư mục gốc.

Ví dụ API nhỏ:

~~~java
import java.io.IOException;
import java.nio.file.Path;

final class UploadPaths {
    private final Path realRoot;

    UploadPaths(Path configuredRoot) throws IOException {
        this.realRoot = configuredRoot.toRealPath();
    }

    Path resolveExisting(String userInput) throws IOException {
        Path lexical = resolveLexicallyInside(realRoot, userInput);
        Path realCandidate = lexical.toRealPath();

        if (!realCandidate.startsWith(realRoot)) {
            throw new SecurityException("Tệp nằm ngoài vùng upload");
        }

        return realCandidate;
    }

    private static Path resolveLexicallyInside(Path root, String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Thiếu đường dẫn");
        }

        Path relative = root.getFileSystem().getPath(input);
        if (relative.isAbsolute() || relative.getRoot() != null) {
            throw new SecurityException("Không chấp nhận đường dẫn tuyệt đối");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Đường dẫn thoát khỏi vùng upload");
        }

        return candidate;
    }
}
~~~

Lớp trên cung cấp thao tác cho đối tượng đã tồn tại. Để tạo tệp mới, cần một phương thức riêng kiểm tra thư mục cha thực và xử lý tạo tệp theo giao thức chống symlink phù hợp. Tách thao tác đọc tệp hiện có và tạo tệp mới giúp tránh giả định rằng cùng một phép kiểm tra áp dụng được cho cả hai trường hợp.

Root được chuẩn hóa và lấy real path một lần khi khởi tạo. Điều này yêu cầu root đã tồn tại và ứng dụng có quyền truy cập. Nếu cấu hình root thay đổi trong vòng đời ứng dụng, cần tạo lại đối tượng quản lý hoặc có cơ chế cập nhật root được đồng bộ.

## 11. Kiểm thử containment và symbolic link

Kiểm thử nên bao gồm cả đường dẫn hợp lệ, traversal, đường dẫn tuyệt đối, tiền tố gần giống và symbolic link. Với JUnit, **@TempDir** tạo vùng thử nghiệm riêng:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PathContainmentTest {
    @TempDir
    Path temporaryDirectory;

    private static Path resolveLexicallyInside(Path allowedRoot, String userInput) {
        if (userInput == null || userInput.isBlank()) {
            throw new IllegalArgumentException("Đường dẫn đầu vào đang rỗng");
        }

        Path root = allowedRoot.toAbsolutePath().normalize();
        Path relative = root.getFileSystem().getPath(userInput);
        if (relative.isAbsolute() || relative.getRoot() != null) {
            throw new SecurityException("Chỉ chấp nhận đường dẫn tương đối");
        }

        Path candidate = root.resolve(relative).normalize();
        if (!candidate.startsWith(root)) {
            throw new SecurityException("Đường dẫn nằm ngoài thư mục được phép");
        }
        return candidate;
    }

    private static Path resolveExistingInside(Path allowedRoot, String userInput)
            throws IOException {
        Path candidate = resolveLexicallyInside(allowedRoot, userInput);
        Path realRoot = allowedRoot.toRealPath();
        Path realCandidate = candidate.toRealPath();
        if (!realCandidate.startsWith(realRoot)) {
            throw new SecurityException("Đối tượng thực nằm ngoài thư mục gốc");
        }
        return realCandidate;
    }

    @Test
    void acceptsAChildPath() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));

        Path result = resolveLexicallyInside(root, "images/avatar.png");

        assertTrue(result.startsWith(root.toAbsolutePath().normalize()));
    }

    @Test
    void rejectsTraversalOutsideRoot() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));

        assertThrows(
            SecurityException.class,
            () -> resolveLexicallyInside(root, "../../secret.txt")
        );
    }

    @Test
    void rejectsAbsolutePath() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));
        Path absolute = temporaryDirectory.resolve("secret.txt");

        assertThrows(
            SecurityException.class,
            () -> resolveLexicallyInside(root, absolute.toString())
        );
    }

    @Test
    void rejectsSymbolicLinkThatLeavesRoot() throws IOException {
        Path root = Files.createDirectory(temporaryDirectory.resolve("uploads"));
        Path outside = Files.createDirectory(temporaryDirectory.resolve("outside"));
        Files.writeString(outside.resolve("secret.txt"), "secret");

        try {
            Files.createSymbolicLink(root.resolve("external"), outside);
        } catch (IOException | UnsupportedOperationException | SecurityException e) {
            assumeTrue(false, "Môi trường không cho phép tạo symbolic link");
        }

        assertThrows(
            SecurityException.class,
            () -> resolveExistingInside(root, "external/secret.txt")
        );
        assertFalse(root.resolve("external/secret.txt").toRealPath()
            .startsWith(root.toRealPath()));
    }
}
~~~

Nếu kiểm thử symbolic link, cần tạo một thư mục đích nằm ngoài root rồi tạo link từ bên trong root đến thư mục đó. Không phải filesystem hoặc tài khoản CI nào cũng cho phép tạo symbolic link. Có thể dùng assumption của JUnit để bỏ qua trường hợp môi trường không hỗ trợ; không được coi việc bỏ qua là bằng chứng rằng mã đã chống symlink.

Một ma trận kiểm thử hữu ích:

| Đầu vào / trạng thái | Kết quả mong đợi |
|---|---|
| Tên tệp con hợp lệ | Chấp nhận |
| Đường dẫn có thư mục con | Chấp nhận nếu nằm trong root |
| Có thành phần **../** thoát root | Từ chối |
| Đường dẫn tuyệt đối | Từ chối |
| Đường dẫn có root/drive riêng | Từ chối |
| Tên thư mục chỉ giống tiền tố root | Từ chối |
| Symbolic link trỏ ra ngoài | Từ chối sau khi xác minh real path |
| Tệp đích chưa tồn tại | Dùng quy trình kiểm tra thư mục cha |
| Không có quyền truy cập | Báo lỗi I/O hoặc quyền, không coi là hợp lệ |
| Cây thư mục bị thay đổi đồng thời | Kiểm tra biện pháp chống TOCTOU |

## 12. Những nguyên tắc cần nhớ

- Dùng **Path** để phân tích và ghép đường dẫn; tránh nối chuỗi thủ công.
- Từ chối đường dẫn tuyệt đối và đường dẫn có root riêng khi đầu vào phải là đường dẫn tương đối.
- Dùng **normalize()** để loại bỏ thành phần dư thừa, sau đó kiểm tra **startsWith(root)** theo ranh giới thành phần.
- Không nhầm lexical containment với physical containment; symbolic link có thể dẫn ra ngoài root.
- Với đối tượng đã tồn tại, dùng **toRealPath()** cho root và candidate rồi so sánh.
- Với tệp mới, kiểm tra thư mục cha thực và áp dụng giao thức tạo tệp phù hợp.
- Hiểu giới hạn TOCTOU; không cho bên không tin cậy quyền thay đổi thư mục cha.
- Dùng **SecureDirectoryStream** khi provider hỗ trợ và yêu cầu bảo mật cần thao tác tương đối qua directory handle.
- Khi giải nén ZIP, kiểm tra từng entry trước khi ghi và ưu tiên thư mục staging riêng.
- Kiểm thử trên các filesystem và hệ điều hành thực tế mà ứng dụng sẽ triển khai.

## Bài tập tự kiểm tra

1. Vì sao kiểm tra chuỗi bằng **String.startsWith** có thể chấp nhận nhầm một đường dẫn nằm ngoài thư mục gốc?
2. **normalize()** giải quyết vấn đề gì và không giải quyết được vấn đề gì?
3. Vì sao cần từ chối đường dẫn tuyệt đối trước khi gọi **root.resolve(input)**?
4. Một symbolic link nằm bên trong root nhưng trỏ đến thư mục bên ngoài. Kiểm tra lexical containment có phát hiện được không? Hãy giải thích.
5. Vì sao **toRealPath()** phù hợp với tệp đã tồn tại nhưng không thể áp dụng trực tiếp cho tệp mới chưa được tạo?
6. TOCTOU xuất hiện như thế nào khi một tiến trình khác có thể thay đổi thư mục sau bước kiểm tra?
7. Khi giải nén ZIP, cần kiểm tra những gì trước khi tạo tệp đích?
8. **SecureDirectoryStream** giúp giảm loại rủi ro nào và vì sao không thể giả định mọi filesystem đều hỗ trợ?

Khi thiết kế một API nhận đường dẫn, hãy xác định rõ root đáng tin cậy, loại thao tác (đọc đối tượng hiện có hay tạo đối tượng mới), khả năng symbolic link và quyền của các tiến trình khác trên cây thư mục. Những điều kiện đó quyết định mức kiểm tra cần thiết để giữ mọi thao tác trong vùng được phép.

