# Ngăn đường dẫn thoát khỏi thư mục lưu trữ cho phép

Ứng dụng thường nhận tên file hoặc đường dẫn tương đối từ request, cấu hình, job nền hay dữ liệu import. Nếu nối chuỗi đầu vào trực tiếp với thư mục lưu trữ, người gọi có thể đưa vào thành phần như ../ để truy cập file nằm ngoài vùng ứng dụng được phép. Đây là lỗi path traversal. Trên Windows, đường dẫn tuyệt đối, drive-relative path, UNC path và dấu phân cách khác nhau còn tạo thêm trường hợp cần kiểm tra.

Một phép kiểm tra chuỗi đơn giản như kiểm tra đường dẫn bắt đầu bằng chuỗi root không đủ an toàn. Chuỗi /srv/app/data-evil cũng bắt đầu bằng /srv/app/data nhưng không nằm trong thư mục đó. Ngay cả khi dùng Path.normalize() và Path.startsWith(), symbolic link có thể dẫn ra ngoài root. Một tiến trình khác còn có thể thay directory hoặc symlink sau lúc kiểm tra nhưng trước lúc mở file, tạo ra khoảng đua TOCTOU.

Thiết kế an toàn cần nhiều lớp: chỉ nhận đường dẫn tương đối theo một quy ước rõ ràng; chuẩn hóa và so sánh bằng Path; xác minh đường dẫn thực sau khi resolve symlink; mở file với tùy chọn không theo symlink; và, khi đối thủ có thể sửa thư mục đồng thời, dùng thao tác tương đối trên directory handle như SecureDirectoryStream nếu provider hỗ trợ. Quyền filesystem và cấu trúc thư mục cũng phải hạn chế người không tin cậy thay đổi các thành phần path.

Bài học này trình bày cách xây dựng API file an toàn bằng Java Path/Files, phân biệt kiểm tra lexical với kiểm tra filesystem, xử lý symlink và TOCTOU, áp dụng nguyên tắc tương tự cho giải nén archive và kiểm thử các tình huống tấn công.

## 1. Path traversal là gì?

Path traversal xảy ra khi dữ liệu do caller kiểm soát làm ứng dụng truy cập một đường dẫn nằm ngoài thư mục mà caller được phép sử dụng.

Ví dụ ứng dụng muốn đọc:

~~~text
/var/lib/my-app/documents/report.txt
~~~

Nhưng request gửi:

~~~text
../../etc/passwd
~~~

Nếu ứng dụng thực hiện:

~~~java
Path file = Path.of("/var/lib/my-app/documents")
        .resolve(userInput);
return Files.readString(file);
~~~

thì kết quả có thể trỏ đến vị trí bên ngoài documents. Nguyên nhân là resolve() chỉ ghép các thành phần path; nó không tự áp dụng chính sách confinement cho ứng dụng.

Các nguồn đầu vào thường gặp:

- Tên file trong HTTP request hoặc API.
- Tham số command line hoặc job queue.
- Tên entry trong ZIP/TAR hoặc gói upload.
- Metadata do người dùng import.
- File name lấy từ database hoặc message broker.
- Cấu hình được sửa bởi một tài khoản có quyền thấp hơn tiến trình.

Không giả định chỉ HTTP input mới không đáng tin. Bất kỳ dữ liệu nào có thể bị thay đổi ngoài trust boundary đều cần validation.

## 2. Xác định storage root là ranh giới tin cậy

Storage root là thư mục gốc mà một chức năng được phép đọc hoặc ghi. Root phải đến từ cấu hình tin cậy của ứng dụng, không lấy từ request.

Ví dụ:

~~~text
/srv/my-app/
  private/
  uploads/
  exports/
  temp/
~~~

Một chức năng upload có thể chỉ được ghi trong uploads. Nó không được tự chọn root là /srv/my-app hoặc nhận root từ người gửi request.

Khi khởi tạo:

1. Đọc root từ cấu hình đã được kiểm soát.
2. Resolve root thành đường dẫn thực bằng toRealPath().
3. Xác minh root là directory.
4. Áp dụng owner, permission và ACL phù hợp.
5. Lưu root đã xác minh trong thành phần storage; không để caller thay root tùy ý.

Nếu root là symlink trong cấu hình, cần quyết định rõ có cho phép không. Gọi toRealPath() sẽ resolve symlink và trả đường dẫn thực. Sau đó mọi phép so sánh cần dùng cùng root thực này.

## 3. Không kiểm tra containment bằng chuỗi

Không dùng:

~~~java
String candidate = rootString + "/" + userInput;
if (candidate.startsWith(rootString)) {
    // tưởng rằng candidate nằm dưới root
}
~~~

Ví dụ root là /srv/app/data, candidate là /srv/app/data-backup/secret.txt. Kiểm tra chuỗi startsWith vẫn trả true dù candidate là thư mục ngang hàng.

Path.startsWith(Path) so sánh theo thành phần đường dẫn và filesystem provider:

~~~java
Path root = Path.of("/srv/app/data");
Path inside = Path.of("/srv/app/data/reports/a.txt");
Path sibling = Path.of("/srv/app/data-backup/a.txt");

boolean first = inside.startsWith(root);   // true
boolean second = sibling.startsWith(root); // false
~~~

Hai Path phải thuộc filesystem/provider tương thích. Không chuyển qua String để so sánh rồi tự xử lý separator, chữ hoa/thường hoặc drive letter.

## 4. Tách kiểm tra lexical khỏi kiểm tra filesystem

Có hai câu hỏi khác nhau:

| Kiểm tra | Câu hỏi | API/cách làm |
|---|---|---|
| Lexical containment | Sau khi chuẩn hóa thành phần . và .., path có nằm dưới root không? | Path.normalize(), Path.startsWith() |
| Filesystem containment | Sau khi resolve symlink và các entry thực tế, target có nằm dưới root không? | Path.toRealPath(), readAttributes() |
| Race-resistant access | File có còn nằm trong directory đã kiểm tra tại đúng thời điểm mở không? | SecureDirectoryStream hoặc cơ chế OS/provider tương đương |

normalize() chỉ xử lý cú pháp path. Nó không truy cập filesystem và không biết symlink trỏ đi đâu.

toRealPath() truy cập filesystem, resolve symbolic link theo mặc định và trả path thực. Nó yêu cầu target tồn tại. Với file mới chưa được tạo, không thể gọi toRealPath() trực tiếp trên target; thường phải resolve và xác minh parent directory trước.

Không có một phép kiểm tra path duy nhất thay thế được cả ba lớp.

## 5. Từ chối absolute path và root khác

Nếu API chỉ cho phép caller chọn file bên trong root, đầu vào nên là relative path. Từ chối:

- Path tuyệt đối như /etc/hosts.
- Windows drive path như C:\Windows\win.ini.
- UNC path như \\server\share\secret.
- Drive-relative path như C:temp\file.txt.
- Path có root component khác với storage root.

Trong Java, kiểm tra cả isAbsolute() và getRoot() != null. Trên Windows, drive-relative path có thể không được coi là absolute nhưng vẫn chứa root/drive information.

Không tự động bỏ drive hoặc root component rồi tiếp tục. Hãy từ chối đầu vào sai contract.

## 6. Kiểm tra path theo component

Một API có thể nhận relative path gồm nhiều component, nhưng cần có quy tắc rõ:

- Không cho phép component . hoặc ..
- Không cho phép component rỗng.
- Không cho phép path root hoặc absolute.
- Không cho phép separator lẫn trong một component nếu API chỉ nhận một tên file.
- Có giới hạn độ dài và số component.
- Có allowlist cho loại file hoặc phần mở rộng nếu nghiệp vụ yêu cầu.

Ví dụ bên dưới dùng chính sách portable chặt: từ chối dấu hai chấm và backslash trong tên component. Dấu hai chấm có thể tạo alternate data stream trên Windows; backslash là separator trên Windows nhưng có thể là ký tự thường trên Unix. Nếu hệ thống cần tên khác, phải đặc tả riêng cho từng provider và kiểm thử trên filesystem đích.

Nếu caller chỉ cần tên file, tốt hơn hãy nhận một basename duy nhất thay vì cả relative path. Giảm quyền biểu đạt của input sẽ giảm bề mặt tấn công.

Không “sanitize” bằng cách xóa chuỗi ../ rồi tiếp tục. Việc thay thế có thể tạo ra tên khác với tên caller dự định, tạo collision hoặc bỏ sót encoding khác. Validate và từ chối đầu vào không hợp lệ sẽ rõ ràng hơn.

## 7. Ví dụ kiểm tra lexical containment

Hàm sau nhận root đã cấu hình và chuỗi relative path. Nó từ chối absolute/rooted path, component . và .., sau đó normalize và kiểm tra containment bằng Path.startsWith().

~~~java
import java.io.IOException;
import java.nio.file.InvalidPathException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Path resolveLexicallyUnderRoot(Path configuredRoot, String input)
        throws IOException {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("Path is required");
    }

    Path root = configuredRoot.toRealPath();
    BasicFileAttributes rootAttributes = Files.readAttributes(
            root, BasicFileAttributes.class, java.nio.file.LinkOption.NOFOLLOW_LINKS);
    if (!rootAttributes.isDirectory()) {
        throw new IOException("Storage root is not a directory");
    }

    final Path relative;
    try {
        relative = root.getFileSystem().getPath(input);
    } catch (InvalidPathException invalid) {
        throw new IllegalArgumentException("Invalid path syntax", invalid);
    }

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute or rooted paths are forbidden");
    }

    if (relative.getNameCount() == 0) {
        throw new IllegalArgumentException("Empty relative path");
    }

    for (Path component : relative) {
        String name = component.toString();
        if (name.isEmpty() || name.equals(".") || name.equals("..")
                || name.indexOf(':') >= 0 || name.indexOf('\\') >= 0) {
            throw new SecurityException("Forbidden path component");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Path escapes the storage root");
    }

    return candidate;
}
~~~

Đây mới là kiểm tra lexical. Nó chưa chứng minh parent hoặc target không phải symlink dẫn ra ngoài root. Hàm cũng giả định input được diễn giải bằng filesystem provider của root. Nếu nhận path từ archive hoặc format liên nền tảng, cần chuẩn hóa quy ước separator riêng trước khi tạo Path.

## 8. Vì sao normalize() không chặn symlink?

Giả sử:

~~~text
/srv/app/uploads/
  public/
  outside -> /etc
~~~

Input là outside/passwd. Sau normalize(), candidate vẫn là /srv/app/uploads/outside/passwd và startsWith(root) trả true. Nhưng khi filesystem resolve symlink outside, target thực là /etc/passwd.

Vì vậy, lexical containment chỉ chặn traversal qua thành phần ..; nó không chặn symlink escape.

Một symlink có thể được tạo trước bởi người dùng khác, hoặc được thay sau khi ứng dụng kiểm tra. Cần xác minh real path và chọn cơ chế mở chống race.

## 9. Kiểm tra real path khi đọc file đã tồn tại

Với file đã tồn tại, có thể resolve candidate bằng toRealPath() rồi so sánh với root thực:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Path resolveExistingRegularFile(Path configuredRoot, String input)
        throws IOException {
    Path root = configuredRoot.toRealPath();
    Path candidate = resolveLexicallyUnderRoot(root, input);
    Path realTarget = candidate.toRealPath();

    if (!realTarget.startsWith(root)) {
        throw new SecurityException("Resolved target is outside storage root");
    }

    BasicFileAttributes attrs = Files.readAttributes(
            realTarget, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    if (!attrs.isRegularFile()) {
        throw new IOException("Target is not a regular file");
    }

    return realTarget;
}
~~~

Hàm này cho phép symlink nếu target cuối cùng vẫn nằm trong root. Nếu policy cấm mọi symlink, phải kiểm tra từng component bằng NOFOLLOW_LINKS và từ chối entry dạng symbolic link.

Lưu ý: gọi resolveLexicallyUnderRoot(root, input) trong ví dụ vẫn thực hiện toRealPath() trên root lần nữa. Trong code production có thể tách hàm nhận root đã canonicalize để tránh thao tác lặp, nhưng phải giữ invariant rằng root là path thực và đã được xác minh.

toRealPath() có thể ném NoSuchFileException, AccessDeniedException hoặc IOException khác. Không chuyển mọi lỗi thành “file không tồn tại”. Lỗi quyền truy cập và lỗi filesystem phải được báo riêng.

## 10. Kiểm tra parent khi tạo file mới

File mới chưa tồn tại nên không thể gọi toRealPath() trên target. Thay vào đó:

1. Kiểm tra lexical containment.
2. Lấy parent directory.
3. Gọi parent.toRealPath() để resolve symlink ở các thành phần parent.
4. Xác minh real parent vẫn nằm dưới root thực.
5. Tạo file bằng CREATE_NEW và NOFOLLOW_LINKS nếu cần tạo mới.

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveNewFileParent(Path configuredRoot, String input)
        throws IOException {
    Path root = configuredRoot.toRealPath();
    Path candidate = resolveLexicallyUnderRoot(root, input);
    Path parent = candidate.getParent();

    if (parent == null) {
        throw new SecurityException("Target has no parent directory");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new SecurityException("Parent directory escapes storage root");
    }

    Path fileName = candidate.getFileName();
    if (fileName == null) {
        throw new SecurityException("Target file name is missing");
    }

    return realParent.resolve(fileName);
}
~~~

Ví dụ này minh họa validation và trả target để tạo file mới. Không cần kiểm tra exists() trước; thao tác tạo cuối cùng phải dùng CREATE_NEW để filesystem kiểm tra điều kiện “chưa tồn tại” trong cùng thao tác mở.

Ví dụ cũng chưa chống được việc parent directory bị thay bằng symlink giữa toRealPath() và thao tác tạo. Đó là TOCTOU; phần sau trình bày cách giảm rủi ro này.

## 11. Dùng CREATE_NEW và NOFOLLOW_LINKS

Khi cần tạo file mới, dùng CREATE_NEW thay vì kiểm tra exists() rồi mở CREATE hoặc TRUNCATE_EXISTING:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.Set;

static void createNewFile(Path checkedTarget, byte[] content)
        throws IOException {
    Set<OpenOption> options = new HashSet<>();
    options.add(StandardOpenOption.CREATE_NEW);
    options.add(StandardOpenOption.WRITE);
    options.add(LinkOption.NOFOLLOW_LINKS);

    try (SeekableByteChannel channel =
                 java.nio.file.Files.newByteChannel(checkedTarget, options)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
~~~

CREATE_NEW yêu cầu tạo entry mới và thất bại nếu target đã tồn tại. NOFOLLOW_LINKS yêu cầu không theo symbolic link ở entry cuối. Điều này tránh mở nhầm một symlink cuối đã được tạo trước đó.

Tuy nhiên, tùy chọn này không tự khóa các thành phần parent. Nếu đối thủ có thể thay directory cha, đường dẫn tuyệt đối checkedTarget vẫn có thể bị phân giải qua parent mới. Cần giữ quyền ghi thư mục trong trust boundary hoặc dùng thao tác tương đối trên directory handle.

Với file đã tồn tại, không mở bằng TRUNCATE_EXISTING trước khi xác minh target và policy. Nếu cần thay thế an toàn, ghi temp file trong directory đã kiểm soát, xác minh rồi publish bằng thao tác rename/move phù hợp.

## 12. Symbolic link và chính sách lưu trữ

Có hai chính sách phổ biến:

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| Cấm mọi symlink trong storage tree | Từ chối symlink ở bất kỳ component nào | Thư mục do ứng dụng quản lý, yêu cầu confinement nghiêm |
| Cho phép symlink nếu target vẫn nằm trong root | Resolve real path rồi kiểm tra containment | Có nhu cầu alias hoặc layout link được quản trị |

Cấm symlink đơn giản hơn để audit. Nếu cho phép, cần xử lý link chain, broken link, link loop và race. Không chỉ kiểm tra symlink cuối; một parent component cũng có thể là symlink.

Để kiểm tra một entry mà không theo link:

~~~java
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

if (attrs.isSymbolicLink()) {
    throw new SecurityException("Symbolic links are not allowed");
}
~~~

Đọc attributes không theo link giúp nhận biết entry cuối. Với nested path, cần lặp qua từng component từ root và không theo symlink ở mỗi bước; kiểm tra một mình leaf không phát hiện được symlink ở parent.

## 13. TOCTOU: khoảng đua giữa kiểm tra và sử dụng

TOCTOU là viết tắt của time-of-check to time-of-use. Ứng dụng kiểm tra một path ở thời điểm T1, nhưng filesystem entry thay đổi trước lúc mở ở T2.

~~~text
Thread A                         Thread B
--------                         --------
check parent is directory
                                 rename parent
                                 create symlink to /etc
open root/parent/secret.txt
                                 
=> open may follow the new symlink
~~~

Ngay cả chuỗi sau cũng có race:

1. candidate.normalize().
2. candidate.toRealPath().
3. Verify startsWith(root).
4. Files.newByteChannel(candidate).

Ở bước 4, candidate có thể được resolve lại từ đầu và thấy một entry khác. Java không bảo đảm bốn thao tác này là một transaction filesystem.

Giảm TOCTOU bằng:

- Storage root và mọi parent chỉ cho service account tin cậy quyền tạo, xóa, rename entry.
- Không cho user không tin cậy ghi vào thư mục mà process sẽ dùng để resolve path.
- Mở directory trước rồi thực hiện thao tác tương đối qua directory handle.
- Dùng SecureDirectoryStream khi provider hỗ trợ.
- Dùng staging directory riêng có permission hạn chế cho upload/import.
- Tránh thao tác path bằng một tên đã kiểm tra rồi lại dựng path mới từ input gốc.

## 14. SecureDirectoryStream

SecureDirectoryStream là API NIO cho phép thao tác tương đối với một directory stream đã mở. Khi provider hỗ trợ, các thao tác như mở file, mở directory, xóa hoặc move có thể được thực hiện tương đối với directory handle, giảm khả năng một thành phần path bị thay giữa lúc kiểm tra và sử dụng.

API này không được mọi filesystem provider hỗ trợ. Kiểm tra bằng instanceof SecureDirectoryStream; nếu không hỗ trợ, đừng giả vờ rằng việc gọi toRealPath() đã loại bỏ race. Với threat model có đối thủ ghi đồng thời, hãy fail closed hoặc dùng một thiết kế triển khai khác đã được bảo vệ bằng quyền filesystem.

Ví dụ tạo một file mới có tên đơn, trực tiếp bên trong directory đã mở:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.Set;

static void createChildSecurely(Path trustedDirectory, String fileName,
                                byte[] content) throws IOException {
    if (fileName == null || fileName.isBlank()) {
        throw new IllegalArgumentException("File name is required");
    }
    Path directory = trustedDirectory.toRealPath();
    Path name = directory.getFileSystem().getPath(fileName);

    if (name.isAbsolute() || name.getRoot() != null
            || name.getNameCount() != 1
            || fileName.equals(".") || fileName.equals("..")
            || fileName.indexOf(':') >= 0 || fileName.indexOf('\\') >= 0) {
        throw new SecurityException("A single safe file name is required");
    }

    try (DirectoryStream<Path> stream = Files.newDirectoryStream(directory)) {
        if (!(stream instanceof SecureDirectoryStream<?>)) {
            throw new IOException("SecureDirectoryStream is not supported");
        }

        @SuppressWarnings("unchecked")
        SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

        Set<OpenOption> options = new HashSet<>();
        options.add(StandardOpenOption.CREATE_NEW);
        options.add(StandardOpenOption.WRITE);
        options.add(LinkOption.NOFOLLOW_LINKS);

        try (SeekableByteChannel channel =
                     secure.newByteChannel(name, options)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
        }
    }
}
~~~

Ví dụ chỉ nhận một component fileName và tạo file mới ngay dưới directory đã mở. Nó không nhận nested path. Với đường dẫn nhiều cấp, mở từng directory con bằng newDirectoryStream(component, NOFOLLOW_LINKS), giữ các directory stream đang mở, rồi mở file cuối cùng tương đối với stream của parent. Mọi component phải là một tên đơn; không truyền .. hoặc absolute path.

Directory stream gốc cũng cần được mở từ một root đáng tin cậy. Nếu đối thủ có thể thay chính storage root trước lúc mở root stream, cần bảo vệ root bằng quyền hệ điều hành và quy trình triển khai. SecureDirectoryStream không thay thế việc quản trị permission.

Hàm minh họa mở directory stream trong mỗi lần gọi và giả định entry của trustedDirectory cùng các parent của nó không thể bị đối thủ thay trong khoảng mở stream. Với threat model nghiêm ngặt, hãy mở root stream trong giai đoạn khởi tạo tin cậy, giữ handle đó trong service và thực hiện mọi bước traversal tương đối từ handle đã mở.

## 15. Khi SecureDirectoryStream không có sẵn

Không phải provider nào cũng trả về SecureDirectoryStream. Khi không có, lựa chọn phụ thuộc threat model:

- Nếu chỉ chống input traversal từ request và attacker không thể ghi thư mục, lexical + real-path checks, CREATE_NEW/NOFOLLOW_LINKS và permission chặt có thể phù hợp.
- Nếu attacker có thể thay directory/symlink đồng thời, các phép kiểm tra path portable không đủ để loại bỏ TOCTOU.
- Có thể chuyển thao tác nhạy cảm sang service/native helper sử dụng directory-relative APIs của hệ điều hành.
- Có thể thiết kế storage root mà chỉ service account có quyền ghi, còn upload đầu vào nằm ở một staging area riêng.
- Nếu không thể đạt guarantee cần thiết, từ chối thao tác thay vì hạ mức bảo vệ âm thầm.

Ghi rõ provider, OS và filesystem mục tiêu trong tài liệu triển khai. Hành vi symlink, rename, file locking và secure directory handle không hoàn toàn giống nhau trên mọi nền tảng.

## 16. Tạo thư mục con an toàn

Files.createDirectories() tạo các parent còn thiếu, nhưng không phải thao tác confinement chống race. Nếu caller được phép chỉ định nhiều cấp thư mục, từng component cần được xác minh và việc tạo phải diễn ra trong directory handle đã mở hoặc trong cây thư mục mà chỉ service account có thể sửa.

Không cho user tạo tên thư mục tùy ý ở vị trí có thể được một service đặc quyền sử dụng sau đó. Nếu có nhiều tenant, nên tách root theo tenant và derive tenant directory từ ID nội bộ đã xác thực, không nhận path root từ request.

Đối với directory đã tồn tại:

1. Đọc attributes với NOFOLLOW_LINKS.
2. Từ chối symbolic link nếu policy cấm.
3. Xác minh entry là directory.
4. Resolve real path và kiểm tra nằm trong root.
5. Giữ quyền kiểm soát directory trong lúc thao tác.

Nếu directory không tồn tại, tạo từng cấp theo protocol; sau mỗi bước xác minh loại entry. Trong môi trường có đối thủ ghi đồng thời, dùng SecureDirectoryStream để đi xuống từng cấp mà không re-resolve đường dẫn từ root.

## 17. Tên file và quy tắc allowlist

Nếu nghiệp vụ chỉ cần một loại file, allowlist giúp giảm bề mặt tấn công. Ví dụ:

- Chỉ cho phép ID gồm chữ ASCII, số và dấu gạch ngang.
- Tự tạo extension từ loại nội dung đã xác minh.
- Không dùng tên gốc từ upload làm storage key.
- Giới hạn độ dài tên và số component.
- Từ chối tên rỗng, . và ..

Một storage key có thể được tạo từ UUID hoặc ID nội bộ:

~~~java
String storageName = authenticatedObjectId + ".blob";
~~~

Không nối tên do user gửi trực tiếp vào đường dẫn. Nếu cần giữ tên gốc để hiển thị, lưu nó như metadata đã escape/validate; dùng storage key riêng để truy cập file.

Trên Windows, cần cân nhắc tên thiết bị dành riêng, dấu hai chấm tạo alternate data stream, dấu chấm/khoảng trắng ở cuối và ký tự không hợp lệ. Nếu cùng dữ liệu được chuyển giữa Windows và Unix, định nghĩa một quy tắc portable và từ chối tên mơ hồ.

## 18. URL decoding và double decoding

Path input đôi khi đi qua URL encoding. Chuỗi %2e%2e có thể trở thành .. sau decode. Nếu nhiều tầng middleware decode nhiều lần, một input có thể vượt qua validation ở tầng đầu rồi trở thành traversal ở tầng sau.

Quy tắc:

- Xác định chính xác tầng nào decode URL.
- Decode đúng một lần theo chuẩn giao thức.
- Validate trên giá trị cuối cùng mà filesystem provider sẽ nhận.
- Không decode lại sau khi đã kiểm tra.
- Không tự thay dấu separator hoặc percent sequence bằng chuỗi khác.

Nếu storage API nhận logical object ID thay vì path, không cần cho caller truyền separator hay thành phần directory. Đây thường là thiết kế đơn giản và an toàn hơn.

## 19. ZIP Slip khi giải nén archive

ZIP Slip là dạng path traversal trong đó tên entry của archive thoát khỏi extraction directory.

Archive có thể chứa:

~~~text
docs/readme.txt
../../startup.sh
/etc/cron.d/task
..\..\outside.txt
~~~

Không dùng:

~~~java
Path target = destination.resolve(entry.getName());
Files.copy(zipInputStream, target);
~~~

Quy trình an toàn cho mỗi entry:

1. Lấy entry name và kiểm tra quy ước separator của archive.
2. Từ chối absolute/rooted path.
3. Từ chối component . và ..
4. Resolve dưới extraction root và normalize.
5. Kiểm tra Path.startsWith(root).
6. Xử lý directory/file riêng.
7. Tạo file bằng CREATE_NEW và NOFOLLOW_LINKS trong staging tree được bảo vệ.
8. Giới hạn số entry, tổng byte giải nén, kích thước từng entry và độ sâu thư mục.
9. Từ chối duplicate/collision sau khi chuẩn hóa theo filesystem đích.
10. Chỉ publish kết quả sau khi kiểm tra toàn bộ archive.

Ví dụ kiểm tra tên entry:

~~~java
static Path resolveArchiveEntry(Path extractionRoot, String entryName)
        throws IOException {
    if (entryName == null || entryName.isBlank()
            || entryName.indexOf('\\') >= 0) {
        throw new SecurityException("Invalid archive entry name");
    }

    Path root = extractionRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(entryName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute archive entry is forbidden");
    }

    for (Path component : relative) {
        String part = component.toString();
        if (part.isEmpty() || part.equals(".") || part.equals("..")
                || part.indexOf(':') >= 0) {
            throw new SecurityException("Unsafe archive path component");
        }
    }

    Path target = root.resolve(relative).normalize();
    if (!target.startsWith(root) || target.equals(root)) {
        throw new SecurityException("Archive entry escapes extraction root");
    }
    return target;
}
~~~

Ví dụ coi dấu gạch chéo ngược là không hợp lệ vì ZIP entry dùng dấu / làm separator theo quy ước portable. Sau bước này vẫn cần xử lý symlink và TOCTOU khi tạo file; kiểm tra lexical không đủ nếu staging directory có thể bị người khác sửa.

Không trích xuất archive trực tiếp vào thư mục đang phục vụ ứng dụng. Dùng staging directory riêng, giới hạn tài nguyên, kiểm tra kết quả rồi publish theo generation hoặc atomic replacement.

## 20. Symlink entry trong archive

Một số định dạng archive hoặc thư viện mở rộng có thể biểu diễn symbolic link. Nếu extractor tạo symlink rồi tiếp tục ghi các entry sau, entry sau có thể đi qua symlink đó để thoát khỏi root.

Chính sách an toàn:

- Từ chối symlink entry nếu không có yêu cầu nghiệp vụ rõ.
- Không tạo hard link hoặc device entry từ archive không tin cậy.
- Không theo symlink khi mở directory/file trong staging.
- Nếu cần hỗ trợ symlink, chỉ cho phép target tương đối nằm trong root và tạo sau khi mọi file thường đã được xác minh; vẫn phải kiểm thử race và link chain.
- Không dùng archive metadata để cấp quyền thực thi hoặc permission đặc biệt tùy tiện.

API ZipEntry tiêu chuẩn không cung cấp đầy đủ metadata Unix cho mọi loại entry; nếu dùng thư viện khác, phải đọc rõ semantics của nó. Không suy luận một entry là file thường chỉ từ tên hoặc kích thước.

## 21. Hard link, mount point và giới hạn của containment

Path containment không đồng nghĩa mọi byte nằm trên cùng thiết bị vật lý hoặc không chia sẻ inode với bên ngoài.

- **Hard link:** một entry trong root có thể tham chiếu cùng file object với một entry khác ở nơi khác. Nếu attacker có thể tạo hard link, việc ghi file có thể làm thay đổi nội dung được truy cập qua tên khác.
- **Mount point/bind mount:** một thư mục con trong root có thể là filesystem khác hoặc mount một cây dữ liệu khác.
- **Case sensitivity:** hai tên khác chữ hoa/thường có thể trùng nhau trên filesystem không phân biệt case.
- **Unicode normalization:** hai tên nhìn giống nhau có thể có chuỗi code point khác nhau hoặc được provider chuẩn hóa khác nhau.

Nếu policy yêu cầu không đi qua mount point, Path.startsWith() không đủ. Cần kiểm soát mount namespace/volume ở cấp vận hành hoặc so sánh FileStore theo policy, đồng thời hiểu rằng kiểm tra FileStore không loại bỏ mọi race hay bind mount. Nếu policy cấm hard link, phải kiểm soát ai được tạo link và quyền trên thư mục; Java portable không có một phép kiểm tra duy nhất bảo đảm mọi trường hợp hard link an toàn.

## 22. Permission và ownership

Confinement cần được bảo vệ ở cấp filesystem:

- Storage root thuộc service account.
- User không tin cậy không có quyền rename/delete parent directory.
- File tạm và staging không nằm trong thư mục công khai có thể ghi.
- Quyền đọc/ghi tối thiểu theo từng chức năng.
- Không chạy process lưu trữ với quyền administrator/root nếu không cần.
- Tách thư mục upload, dữ liệu đã xác minh, export và secret.
- Dùng ACL phù hợp với hệ điều hành.

Nếu attacker có quyền quản trị cùng tài khoản với process, họ có thể thay file, thư mục hoặc cấu hình. Khi threat model bao gồm đối thủ đó, cần trust boundary mạnh hơn như process/service riêng, account riêng, container/volume isolation hoặc storage service.

## 23. Không để tên file quyết định quyền truy cập

Một path hợp lệ bên trong root vẫn có thể trỏ đến dữ liệu mà caller không được phép đọc. Path confinement chỉ trả lời “file nằm trong vùng nào”, không trả lời “caller có quyền với object này không”.

Trình tự nên là:

1. Xác thực danh tính caller.
2. Kiểm tra authorization với logical object ID và tenant.
3. Lấy storage key từ metadata tin cậy.
4. Resolve key dưới root đã cấu hình.
5. Mở file theo policy an toàn.
6. Ghi audit event cho thao tác nhạy cảm.

Không cho caller tự chọn tenant directory bằng path rồi coi việc nằm dưới root chung là đủ quyền.

## 24. Lưu file upload an toàn

Một luồng upload thường an toàn hơn nếu tách tên hiển thị khỏi tên lưu trữ:

~~~text
HTTP upload
    |
    v
authenticate + authorize
    |
    v
generate opaque storage ID
    |
    v
write to private staging directory with CREATE_NEW
    |
    v
validate size, type, checksum and content
    |
    v
publish under trusted storage key
    |
    v
store metadata: owner, tenant, display name, storage ID
~~~

Không dùng filename do browser gửi để quyết định vị trí lưu. Tên MIME type cũng không chứng minh nội dung thực; validate nội dung theo format và giới hạn parser.

Nếu upload bị gián đoạn, file staging chưa hoàn tất không được xem là object đã publish. Dùng trạng thái upload hoặc manifest để chỉ công bố file sau khi ghi và xác minh hoàn tất.

## 25. Xóa và rename cũng cần confinement

Path traversal không chỉ ảnh hưởng đọc/ghi. Một đường dẫn thoát root có thể xóa hoặc rename file quan trọng.

Với delete:

- Resolve dưới root và kiểm tra real path.
- Từ chối symlink nếu policy cấm.
- Không đệ quy xóa một path chưa xác minh.
- Dùng directory-relative delete khi có SecureDirectoryStream.
- Không theo symlink khi duyệt cây để cleanup.

Với rename/move:

- Xác minh cả source và destination.
- Đảm bảo cả hai nằm dưới root cho phép.
- Dùng cùng filesystem nếu yêu cầu atomic move.
- Không để destination parent bị thay trong lúc publish.
- Kiểm tra collision và symlink tại destination.

Một thao tác move có thể vượt ranh giới nếu chỉ source được kiểm tra mà destination không được kiểm tra.

## 26. Logging và phản hồi lỗi

Ghi nhận:

- Logical object ID và tenant ID.
- Root/storage namespace được sử dụng.
- Kết quả validation: absolute path, traversal component, symlink, unsupported provider.
- Loại exception filesystem.
- Thao tác: read, create, replace, delete hoặc extract.
- Correlation/request ID.

Không đưa đường dẫn hệ thống nhạy cảm hoặc stack trace đầy đủ cho caller bên ngoài. Phản hồi API có thể là access denied hoặc invalid object path; log nội bộ giữ nguyên nguyên nhân để điều tra.

Không log raw secret hoặc nội dung file. Tránh ghi input độc hại nguyên văn nếu log viewer xử lý ký tự điều khiển; encode hoặc escape trước khi ghi.

## 27. Kiểm thử path traversal

Tạo test cho các trường hợp:

| Input/tình huống | Kết quả mong đợi |
|---|---|
| reports/a.txt | Cho phép nếu parent và file hợp lệ |
| ../secret.txt | Từ chối |
| a/../../secret.txt | Từ chối |
| /etc/passwd | Từ chối absolute path |
| C:\Windows\win.ini | Từ chối trên Windows |
| C:temp\file.txt | Từ chối drive-relative path |
| \\server\share\file | Từ chối UNC/rooted path |
| . hoặc path rỗng | Từ chối |
| root sibling có prefix chuỗi giống root | Path.startsWith phải trả false |
| Parent là symlink trỏ ra ngoài | Từ chối |
| Final component là symlink trỏ ra ngoài | Từ chối |
| Symlink trỏ vào vị trí khác bên trong root | Cho phép hoặc từ chối theo policy |
| Broken symlink | Xử lý riêng, không coi là file thường |
| Parent không có quyền truy cập | Báo lỗi quyền, không tạo file khác |
| Entry bị thay sau real-path check | Secure operation hoặc permission policy ngăn race |
| Target đã tồn tại khi CREATE_NEW | FileAlreadyExistsException |
| Archive entry chứa ../ hoặc absolute path | Từ chối trước khi ghi |
| Archive chứa backslash path | Từ chối theo quy ước portable |
| Hai entry đụng tên sau normalize/case fold | Từ chối collision |
| Archive vượt giới hạn byte/entry | Dừng giải nén và xóa staging theo policy |

Test symlink và race phải chạy trên filesystem/provider hỗ trợ tương ứng. Không chỉ mock Path vì mục tiêu là xác minh hành vi thật của filesystem.

## 28. Kiểm thử TOCTOU

Một test có thể tạo hai thread:

1. Thread A resolve và kiểm tra parent directory.
2. Thread B đổi tên parent và tạo symlink cùng tên trỏ ra ngoài root.
3. Thread A thực hiện open.
4. Xác minh thao tác không đọc/ghi file bên ngoài.

Với SecureDirectoryStream, mở root stream trước, sau đó thao tác tương đối qua stream. Với fallback không hỗ trợ, test phải phản ánh permission model thực tế và xác nhận đối thủ không có quyền sửa parent. Nếu không thể chứng minh điều đó, không quảng cáo implementation là race-resistant.

Không chạy test race trên thư mục dữ liệu production. Dùng temporary directory riêng và dọn dẹp sau khi test hoàn tất.

## 29. Checklist triển khai

- Storage root đến từ cấu hình tin cậy và được canonicalize.
- API ưu tiên logical ID hoặc basename thay vì path tùy ý.
- Input chỉ là relative path theo contract.
- Từ chối absolute, rooted, drive-relative và UNC path.
- Kiểm tra từng component; không xóa ../ để “sanitize”.
- Dùng Path.normalize() và Path.startsWith(), không dùng String.startsWith().
- Resolve real path để phát hiện symlink escape.
- Có policy rõ ràng cho symlink ở mọi component.
- Với file mới, xác minh parent và dùng CREATE_NEW/NOFOLLOW_LINKS.
- Không coi exists() rồi open là một thao tác nguyên tử.
- Phân tích TOCTOU và bảo vệ quyền trên parent directory.
- Dùng SecureDirectoryStream khi provider hỗ trợ và threat model yêu cầu.
- Fail closed nếu cần race resistance nhưng provider không hỗ trợ.
- Áp dụng permission/ownership và tách staging khỏi published storage.
- Xử lý archive entry, duplicate và resource limit.
- Kiểm tra cả source lẫn destination khi move/delete.
- Tách path confinement khỏi authorization theo tenant/object.
- Có integration test với symlink, race và filesystem mục tiêu.

Ngăn đường dẫn thoát khỏi thư mục lưu trữ cần nhiều hơn một phép normalize. Path component check chặn traversal cú pháp; real-path check phát hiện symlink escape; SecureDirectoryStream hoặc directory-relative API giúp giảm TOCTOU; permission và ownership giữ cho root không bị thay ngoài ý muốn. Hãy giới hạn đầu vào thành logical ID hoặc relative path nhỏ nhất có thể, xác thực quyền object trước khi mở file, và dùng thao tác tạo mới không ghi đè. Với archive, upload, delete và rename, áp dụng cùng nguyên tắc containment cho mọi đường đi dữ liệu. Khi provider không thể bảo đảm thao tác chống race theo threat model, phải giới hạn quyền ghi thư mục hoặc từ chối thao tác nhạy cảm thay vì dựa vào kiểm tra path đã cũ.
