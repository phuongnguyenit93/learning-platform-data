# Kiểm soát liên kết tượng trưng và thay đổi đường dẫn ngoài ý muốn

Khi ứng dụng lưu dữ liệu vào một thư mục gốc, lập trình viên thường ghép đường dẫn từ storage root và tên file do request cung cấp. Cách làm này có thể mở nhầm tệp ngoài vùng lưu trữ nếu input chứa đường dẫn tuyệt đối, thành phần .., dấu phân cách khác hệ điều hành hoặc một symbolic link đã được tạo sẵn. Nguy hiểm hơn, một đường dẫn có thể hợp lệ lúc kiểm tra nhưng bị process khác thay đổi trước khi ứng dụng mở file. Đây là lỗi time-of-check to time-of-use (TOCTOU).

Với Java, Path.normalize(), Path.startsWith(), Files.isSymbolicLink(), LinkOption.NOFOLLOW_LINKS và Path.toRealPath() là các công cụ hữu ích, nhưng mỗi công cụ giải quyết một phần vấn đề. Chuẩn hóa chuỗi không chứng minh file nằm trong vùng tin cậy; kiểm tra symlink trước khi open không loại bỏ race; và NOFOLLOW_LINKS ở file cuối không tự bảo vệ các thư mục cha. Cần kết hợp xác thực input, quyền truy cập thư mục, thao tác tương đối với directory handle khi provider hỗ trợ, và kiểm thử theo hệ điều hành triển khai.

## Mục tiêu bảo vệ

Giả sử ứng dụng chỉ được phép đọc và ghi trong:

~~~text
/srv/app-data/
  customers/
  logs/
  uploads/
~~~

Một request yêu cầu đọc customers/123.bin. Ứng dụng phải bảo đảm:

- Đường dẫn đầu vào không thoát khỏi storage root.
- Không có thành phần thư mục trung gian nào chuyển hướng thao tác ra ngoài root.
- File cuối không bị theo symlink ngoài ý muốn.
- Đối tượng được mở là đối tượng đã được xác thực, không bị thay thế giữa kiểm tra và sử dụng.
- Tạo, rename và xóa file không vô tình tác động đến đích khác.
- Các thao tác cleanup, backup, scrub và recovery tuân thủ cùng quy tắc.

Phạm vi bảo vệ phải bao gồm mọi đường dẫn được lấy từ request, manifest, catalog, tên tenant, ID record, archive entry hoặc metadata cũ. Một API an toàn không thể dựa vào giả định rằng chỉ endpoint upload mới nhận input không tin cậy.

## Symbolic link và path traversal

Symbolic link là một filesystem entry trỏ đến đường dẫn khác. Khi ứng dụng mở symlink theo hành vi mặc định, hệ điều hành có thể đi theo link và truy cập file đích. Link có thể trỏ đến vị trí bên ngoài storage root hoặc đến một file khác bên trong root nhưng không thuộc đối tượng ứng dụng dự định.

Path traversal xảy ra khi input chứa thành phần đường dẫn khiến kết quả thoát khỏi thư mục gốc, thường là .. hoặc đường dẫn tuyệt đối. Ví dụ:

~~~text
root = /srv/app-data
input = ../../etc/passwd
resolved = /etc/passwd
~~~

Không chỉ có ../. Các dạng cần chú ý:

- Đường dẫn tuyệt đối như /etc/passwd hoặc C:\Windows\win.ini.
- UNC path trên Windows như \\server\share\file.
- Dấu phân cách / và \ tùy provider.
- Thành phần . và .., nhiều dấu phân cách liên tiếp.
- Tên thiết bị, drive prefix và alternate data stream trên Windows.
- Unicode normalization hoặc ký tự nhìn giống dấu phân cách.
- Tên file có dấu chấm/khoảng trắng cuối có thể được xử lý khác nhau trên một số filesystem Windows.
- Symbolic link, junction, mount point hoặc reparse point trong một thành phần cha.

Không nên tự lọc bằng cách xóa chuỗi ../ hoặc thay dấu gạch chéo. Việc lọc chuỗi dễ bỏ sót cách biểu diễn khác và có thể biến input độc hại thành tên hợp lệ ngoài dự kiến. Hãy parse bằng Path của provider đích, áp dụng allowlist theo domain và kiểm tra từng điều kiện rõ ràng.

## Phân biệt chuẩn hóa đường dẫn và xác minh đối tượng trên filesystem

Các thao tác sau không tương đương:

| API/cách làm | Bảo đảm | Không bảo đảm |
|---|---|---|
| Path.normalize() | Loại bỏ thành phần . và rút gọn cặp name/.. theo cú pháp | Không truy cập filesystem, không phát hiện symlink |
| Path.startsWith(root) | So sánh cấu trúc Path theo provider | Không chứng minh đường dẫn thực tế không đi qua link |
| Files.isSymbolicLink(path) | Kiểm tra entry cuối có phải symbolic link | Không kiểm tra mọi parent và không chống race |
| Files.readAttributes(..., NOFOLLOW_LINKS) | Đọc attributes của entry cuối mà không follow link | Không khóa entry khỏi bị thay sau đó |
| Path.toRealPath() | Trả đường dẫn thực đã phân giải, mặc định follow link | Không giữ đối tượng cố định sau khi hàm trả về |
| FileChannel.open(..., NOFOLLOW_LINKS) | Có thể từ chối symlink ở file cuối nếu provider hỗ trợ | Không tự bảo vệ mọi thành phần cha |
| SecureDirectoryStream | Cung cấp thao tác tương đối với directory handle và tùy chọn không follow link | Không có trên mọi provider; vẫn cần quyền truy cập và protocol đúng |

Path.normalize() hữu ích để loại bỏ các thành phần cú pháp, nhưng không nên dùng nó như cơ chế bảo mật duy nhất. Một đường dẫn như root/link/record.bin vẫn có thể nằm ngoài root thực nếu link trỏ ra bên ngoài.

Path.toRealPath() giúp phát hiện nơi đường dẫn đang trỏ tới. Tuy nhiên, nếu ứng dụng gọi toRealPath(), kiểm tra startsWith(root), rồi sau đó mở lại bằng pathname, một process có quyền ghi thư mục có thể thay symlink giữa hai thao tác. Kết quả kiểm tra không còn gắn với đối tượng được mở.

## Xác thực input trước khi resolve

Nếu ứng dụng chỉ cần một tên file con trực tiếp, hãy chấp nhận một filename theo allowlist thay vì một đường dẫn tùy ý. Ví dụ ID khách hàng có thể chuyển thành tên file do ứng dụng tạo:

~~~java
static String customerFileName(String customerId) {
    if (customerId == null
            || !customerId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Customer ID không hợp lệ");
    }
    return "customer-" + customerId + ".dat";
}
~~~

Cách này tránh việc caller quyết định thư mục hoặc extension. Nếu cần phân cấp thư mục, hãy tạo các thành phần từ ID đã xác thực và giữ quy tắc tên nhất quán.

Khi thật sự cần nhận relative path, hãy từ chối path tuyệt đối, root khác, thành phần .. và các dạng không thuộc format ứng dụng. Kiểm tra bằng Path chứ không chỉ bằng chuỗi:

~~~java
static Path resolveLexically(Path storageRoot, String supplied)
        throws IOException {
    Path root = storageRoot.toRealPath();
    if (supplied == null || supplied.isBlank()) {
        throw new IOException("Đường dẫn rỗng");
    }
    Path input = Path.of(supplied);

    if (input.isAbsolute() || input.getRoot() != null) {
        throw new IOException("Không chấp nhận đường dẫn tuyệt đối");
    }

    for (Path component : input) {
        if (component.toString().equals(".")
                || component.toString().equals("..")) {
            throw new IOException("Không chấp nhận thành phần . hoặc ..");
        }
    }

    Path normalized = input.normalize();
    if (normalized.toString().isEmpty()
            || normalized.getNameCount() == 0
            || normalized.startsWith("..")) {
        throw new IOException("Đường dẫn thoát khỏi storage root");
    }

    Path candidate = root.resolve(normalized).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Đường dẫn nằm ngoài storage root");
    }
    return candidate;
}
~~~

Hàm này chỉ xác minh quan hệ cú pháp giữa Path. Nó chưa kiểm tra symbolic link trong filesystem và không chống TOCTOU. Chỉ dùng nó như bước xác thực đầu vào; không coi candidate trả về là bằng chứng đủ để mở file trong thư mục mà attacker có thể thay đổi.

## Kiểm tra symbolic link ở file cuối và thư mục cha

Một lỗi phổ biến là chỉ gọi Files.isSymbolicLink(target). Hàm đó kiểm tra entry cuối. Nếu thư mục cha là link, ví dụ:

~~~text
storage/
  customers -> /outside/private
~~~

thì customers/123.bin có thể truy cập file bên ngoài dù 123.bin không phải symlink.

Nếu dùng kiểm tra theo pathname, cần kiểm tra từng thành phần từ root xuống leaf bằng NOFOLLOW_LINKS và từ chối symlink ở bất kỳ thành phần nào. Có thể dùng readAttributes với LinkOption.NOFOLLOW_LINKS để đọc attributes của từng entry.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void rejectSymlinkComponents(Path trustedRoot, Path relative)
        throws IOException {
    if (relative.isAbsolute() || relative.toString().isEmpty()) {
        throw new IOException("Relative path không hợp lệ");
    }

    Path root = trustedRoot.toRealPath();
    Path current = root;
    for (Path component : relative) {
        if (component.toString().equals(".")
                || component.toString().equals("..")) {
            throw new IOException("Thành phần path không được phép");
        }
        current = current.resolve(component);
        try {
            BasicFileAttributes attrs = Files.readAttributes(
                current,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
            if (attrs.isSymbolicLink()) {
                throw new IOException(
                    "Phát hiện symbolic link: " + current);
            }
        } catch (NoSuchFileException missing) {
            // Thành phần chưa tồn tại; các bước tạo phải dùng protocol an toàn.
        }
    }
}
~~~

Đây là kiểm tra chẩn đoán theo pathname, không phải hàng rào chống race. Entry có thể bị thay sau khi kiểm tra một component và trước khi mở component kế tiếp. Nếu thư mục không do ứng dụng kiểm soát quyền ghi, cần biện pháp handle-based hoặc giảm quyền truy cập.

## TOCTOU: kiểm tra rồi mở vẫn có thể sai

Một race điển hình:

~~~text
Ứng dụng                         Process khác
---------                         -------------
kiểm tra data/item.bin
thấy file thường
                                  xóa item.bin
                                  tạo symlink item.bin -> /secret
mở data/item.bin
đọc nội dung /secret
~~~

Khoảng thời gian giữa check và use là TOCTOU. Kiểm tra lại nhiều lần hoặc thêm sleep không giải quyết được vấn đề; nó chỉ thay đổi xác suất race.

Các cách giảm thiểu:

- Không cho user/process không tin cậy quyền ghi vào storage root và parent directories.
- Mở thư mục gốc một lần và thao tác tương đối qua directory handle khi provider hỗ trợ.
- Dùng NOFOLLOW_LINKS cho entry cuối khi mở.
- Dùng CREATE_NEW để tạo file mới, tránh theo một file đã tồn tại.
- Giữ file handle mở trong toàn bộ thao tác thay vì kiểm tra pathname rồi mở lại.
- Với file mutable, dùng lock/fencing protocol cho mọi process.
- Đối chiếu file identity khi cần phát hiện thay thế, nhưng không coi fileKey là biện pháp thay thế directory handle.

Quyền filesystem là lớp phòng vệ quan trọng nhất: nếu attacker có thể sửa các thư mục cha, mọi kiểm tra pathname có thể bị race. Storage root và các parent nên thuộc tài khoản service hoặc administrator đáng tin cậy; process không tin cậy chỉ được gửi request qua API.

## SecureDirectoryStream: thao tác tương đối với directory handle

Java NIO có SecureDirectoryStream trên một số provider. Nó cho phép mở file, mở thư mục con, move hoặc delete tương đối với một directory stream đã mở. Khi kết hợp NOFOLLOW_LINKS, ứng dụng có thể giảm phụ thuộc vào việc phân giải lại pathname tuyệt đối ở mỗi bước.

Một lợi ích quan trọng là directory handle đại diện cho thư mục đã mở. Nếu tên thư mục trên filesystem bị đổi sau khi mở handle, các thao tác tương đối vẫn gắn với directory object đã mở, thay vì tự tìm lại từ root path.

Không phải mọi provider đều hỗ trợ SecureDirectoryStream. Nếu provider không hỗ trợ và threat model có attacker đồng thời sửa parent directories, hãy fail closed hoặc dùng một cơ chế native/platform-specific đã được kiểm chứng. Không âm thầm fallback sang check-then-open và vẫn tuyên bố chống TOCTOU.

### Ví dụ Java: mở file con không follow symlink

~~~java
import java.io.ByteArrayOutputStream;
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
import java.util.Set;

final class SecureFileReader {
    private SecureFileReader() {}

    static byte[] readChild(
            Path trustedRoot,
            String fileName,
            int maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes phải >= 0");
        }

        if (fileName == null
                || !fileName.matches("obj-[A-Za-z0-9_-]{1,64}\\.dat")) {
            throw new IOException("Filename không thuộc allowlist");
        }
        Path relative = Path.of(fileName);
        if (relative.isAbsolute()
                || relative.getRoot() != null
                || relative.getNameCount() != 1
                || relative.normalize().getNameCount() != 1
                || relative.getFileName().toString().equals(".")
                || relative.getFileName().toString().equals("..")) {
            throw new IOException("Chỉ chấp nhận một filename con");
        }

        // Root và mọi parent của nó phải do service/admin tin cậy quản lý.
        Path root = trustedRoot.toRealPath();
        try (DirectoryStream<Path> stream =
                Files.newDirectoryStream(root)) {
            if (!(stream instanceof SecureDirectoryStream<?>)) {
                throw new IOException(
                    "FileSystem provider không hỗ trợ SecureDirectoryStream");
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

            Set<OpenOption> options = Set.of(
                StandardOpenOption.READ,
                LinkOption.NOFOLLOW_LINKS);

            try (SeekableByteChannel channel =
                    secure.newByteChannel(relative, options);
                 ByteArrayOutputStream output = new ByteArrayOutputStream()) {

                ByteBuffer buffer = ByteBuffer.allocate(8192);
                int count;
                int total = 0;
                while ((count = channel.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    if (count > maxBytes - total) {
                        throw new IOException("File vượt giới hạn đọc");
                    }
                    output.write(buffer.array(), 0, count);
                    total += count;
                    buffer.clear();
                }
                return output.toByteArray();
            }
        }
    }
}
~~~

Ví dụ giới hạn file là một child trực tiếp của root và chỉ đọc file nhỏ hơn maxBytes. Với file lớn, nên trả channel/stream cho caller hoặc đọc theo block mà không giữ toàn bộ nội dung trong heap. trustedRoot phải là thư mục đã được xác minh và parent của nó không do attacker kiểm soát; mở directory stream không biến một root độc hại thành root tin cậy.

SecureDirectoryStream.newByteChannel trả về SeekableByteChannel; API này không cam kết đối tượng trả về có phương thức force(). Ví dụ trên chỉ minh họa mở/đọc an toàn. Nếu cần ghi bền vững và force file qua cùng directory handle, phải xác minh khả năng provider cụ thể hoặc dùng cơ chế native/platform-specific; không giả định có thể ép mọi SeekableByteChannel thành FileChannel.

NOFOLLOW_LINKS trong newByteChannel bảo vệ entry cuối theo khả năng provider. Nếu cần truy cập đường dẫn nhiều cấp, hãy mở từng thư mục con bằng secure.newDirectoryStream(component, NOFOLLOW_LINKS), giữ child handle và tiếp tục tương đối từ handle đó. Không truyền một relative path nhiều cấp qua các thư mục có thể bị thay đổi mà chưa kiểm soát từng component.

## Mở thư mục con từng cấp

Với cấu trúc tenant/data/file, có thể đi từng cấp:

~~~java
try (DirectoryStream<Path> rootStream =
        Files.newDirectoryStream(trustedRoot.toRealPath())) {
    if (!(rootStream instanceof SecureDirectoryStream<?>)) {
        throw new IOException("Secure directory handle không khả dụng");
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> root =
        (SecureDirectoryStream<Path>) rootStream;

    try (SecureDirectoryStream<Path> tenant =
            root.newDirectoryStream(
                Path.of(validatedTenantId),
                LinkOption.NOFOLLOW_LINKS)) {
        try (SeekableByteChannel file = tenant.newByteChannel(
                Path.of(validatedFileName),
                Set.of(StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS))) {
            // Đọc từ file được mở tương đối với directory handle.
        }
    }
}
~~~

Mỗi thành phần tenant và filename vẫn cần allowlist theo domain. NOFOLLOW_LINKS ngăn follow symbolic link cho thư mục con đang mở; các quyền filesystem phải ngăn attacker thay đổi nội dung thư mục bằng cách khác. Directory handle giúp gắn thao tác vào thư mục đã mở, nhưng không thay thế xác thực tên và authorization.

## Tạo file an toàn

Khi cần tạo file mới, ưu tiên tên do ứng dụng tạo và CREATE_NEW:

~~~java
Set<OpenOption> options = Set.of(
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE,
    LinkOption.NOFOLLOW_LINKS);

try (SeekableByteChannel channel =
        secureDirectory.newByteChannel(
            Path.of(generatedFileName), options)) {
    // Ghi nội dung vào file mới.
}
~~~

CREATE_NEW yêu cầu thao tác tạo thất bại nếu entry đã tồn tại, tránh mở một file cũ theo tên đó. NOFOLLOW_LINKS bổ sung chính sách từ chối symbolic link nếu provider hỗ trợ. Nếu tên đã tồn tại, không xóa rồi tạo lại theo một chuỗi check-then-create; hãy sinh tên mới hoặc xử lý collision.

Với tệp tạm, tạo trong cùng thư mục tin cậy để việc publish/rename không đi qua FileStore khác. Dùng Files.createTempFile(parent, prefix, suffix) chỉ an toàn khi parent đã được xác minh và không bị process không tin cậy thay thế. Sau khi ghi, force nội dung, xác minh và publish bằng atomic move nếu provider hỗ trợ.

## Rename và delete không follow link ngoài ý muốn

Các thao tác rename/delete cũng cần bảo vệ. Nếu dùng pathname tuyệt đối, parent directory có thể bị thay giữa lúc kiểm tra và lúc thao tác.

Với SecureDirectoryStream, có thể:

- move một entry tương đối giữa hai directory handle đã mở.
- deleteFile một entry tương đối mà không cần resolve lại toàn bộ absolute path.
- deleteDirectory cho một thư mục con sau khi kiểm tra chính sách.

Khi cleanup cây thư mục, không bật FOLLOW_LINKS trong Files.walkFileTree nếu không có lý do rõ ràng. Mặc định visitor sẽ nhìn thấy symbolic link như một entry thay vì đi theo link. Tuy nhiên, nếu thư mục có thể bị thay đổi đồng thời, pathname cleanup vẫn có thể gặp race; hãy chỉ cleanup vùng staging do service sở hữu và không cho user ghi trực tiếp vào đó.

Không đệ quy xóa target của symlink. Khi mục tiêu là xóa entry link, hãy xóa chính link; không mở link rồi xóa nội dung ở đích.

## Path canonicalization và các giới hạn của toRealPath

Một pattern thường dùng:

~~~java
Path root = storageRoot.toRealPath();
Path real = candidate.toRealPath();
if (!real.startsWith(root)) {
    throw new IOException("Resolved path nằm ngoài storage root");
}
~~~

Đoạn này hữu ích để phát hiện path hiện tại resolve ra ngoài root. Nó không phải cơ chế chống race nếu sau đó ứng dụng mở lại candidate bằng pathname. Hơn nữa, toRealPath() yêu cầu đường dẫn tồn tại; không phù hợp trực tiếp cho tên file mới chưa được tạo.

Không dùng startsWith(String) để so prefix đường dẫn. Ví dụ /srv/data-evil có cùng prefix ký tự với /srv/data nhưng không nằm bên trong /srv/data. Hãy dùng Path.startsWith(Path) trên các Path cùng provider. Cũng cần lưu ý case sensitivity và normalization phụ thuộc filesystem.

Nếu cần so sánh canonical path, canonicalize root một lần từ cấu hình tin cậy. Nhưng đừng giữ một real path string lâu dài rồi giả định filesystem không đổi. Directory handle và quyền truy cập mới là cơ sở tốt hơn khi có concurrent mutation.

## Hard link, junction và reparse point

Symbolic link không phải cách duy nhất để một path dẫn tới dữ liệu khác:

- **Hard link:** hai directory entry có thể tham chiếu cùng một file object. Một process ghi qua tên này có thể thay đổi nội dung nhìn thấy qua tên kia.
- **Junction/mount point:** trên Windows hoặc một số hệ thống, thư mục có thể chuyển hướng qua reparse point hoặc mount.
- **Bind mount:** một cây thư mục khác có thể được gắn vào bên trong storage root.
- **Network filesystem:** server/provider có thể có semantics về link, cache và locking khác local filesystem.

Files.isSymbolicLink() không phải bộ phát hiện tổng quát cho mọi loại reparse point, mount hoặc hard link. Java NIO không cung cấp API portable để nhận diện và chặn mọi dạng alias filesystem trên mọi nền tảng.

Giảm rủi ro bằng cách giữ storage root trên volume/mount do service quản lý, không cho user tạo hard link hoặc mount point, kiểm soát ACL/ownership và giới hạn quyền tạo entry. Nếu threat model bao gồm attacker có quyền native trên cùng host, cần cơ chế OS-specific và vận hành đặc quyền phù hợp.

## Quyền truy cập và ranh giới tin cậy

Một storage root an toàn cần:

- Parent directories do administrator hoặc service account tin cậy sở hữu.
- User không tin cậy không có quyền tạo, xóa hoặc rename entry trong thư mục cha.
- Quyền đọc/ghi chỉ cấp cho process cần thiết.
- Thư mục staging, journal, manifest và backup có ACL phù hợp.
- Tên file được ứng dụng sinh hoặc kiểm tra theo allowlist.
- Symlink không được chấp nhận trong vùng dữ liệu nếu không có use case cụ thể.
- FileStore/mount point được xác định rõ khi khởi động.

Trên POSIX, kiểm tra owner và mode của root/parent theo chính sách. Trên Windows, dùng ACL và kiểm tra reparse point theo yêu cầu nền tảng. Không giả định chmod có cùng ý nghĩa trên mọi provider.

Nếu storage root do user sở hữu hoặc user có quyền ghi vào parent, một process khác có thể thay directory entry dù ứng dụng có kiểm tra cẩn thận. Tốt nhất là không cho process không tin cậy truy cập filesystem trực tiếp; cho họ gọi storage API đã xác thực và phân quyền.

## File identity và fileKey

BasicFileAttributes có thể cung cấp fileKey() để nhận diện file object theo provider. Có thể đọc fileKey trước và sau một thao tác để phát hiện entry bị thay:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Objects;

BasicFileAttributes before = Files.readAttributes(
    path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

// Thao tác mở/đọc được thực hiện ở đây.

BasicFileAttributes after = Files.readAttributes(
    path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

if (!Objects.equals(before.fileKey(), after.fileKey())) {
    throw new IOException("File entry đã thay đổi");
}
~~~

Đây chỉ là phát hiện bổ sung. fileKey có thể null, có thể không ổn định qua provider hoặc có thể được tái sử dụng sau khi file bị xóa. Đọc attributes trước rồi mở file vẫn có TOCTOU. Nếu có thể, lấy attributes qua handle/file descriptor hoặc dùng SecureDirectoryStream và giữ handle mở trong toàn bộ thao tác.

## Xử lý lỗi và không fallback không an toàn

Khi phát hiện symlink, path traversal hoặc provider không hỗ trợ thao tác an toàn:

1. Từ chối request và ghi reason code.
2. Không thử mở cùng pathname bằng API yếu hơn.
3. Không tự xóa link để “sửa” rồi tiếp tục.
4. Giữ bằng chứng và thông tin path đã chuẩn hóa, không log nội dung nhạy cảm.
5. Báo động nếu phát hiện entry trong vùng lẽ ra chỉ service được phép sửa.
6. Đưa vùng dữ liệu vào read-only/unavailable nếu nghi ngờ integrity đã bị ảnh hưởng.

Ví dụ reason code:

| Mã | Ý nghĩa |
|---|---|
| PATH_ABSOLUTE_REJECTED | Input là đường dẫn tuyệt đối |
| PATH_TRAVERSAL_REJECTED | Input thoát khỏi root theo cú pháp |
| SYMLINK_COMPONENT_REJECTED | Phát hiện link ở file hoặc parent |
| SECURE_STREAM_UNAVAILABLE | Provider không hỗ trợ SecureDirectoryStream |
| FILE_IDENTITY_CHANGED | Entry thay đổi trong lúc thao tác |
| ROOT_PERMISSION_INVALID | Storage root/parent có quyền không an toàn |
| FILESTORE_CHANGED | Đường dẫn resolve đến FileStore ngoài policy |

Không đưa raw path không tin cậy vào log theo cách có thể tạo log injection. Escape ký tự điều khiển và giới hạn độ dài.

## Kiểm thử bảo mật đường dẫn

Kiểm thử cần chạy trên từng hệ điều hành và FileSystem provider mà ứng dụng hỗ trợ. Tối thiểu:

1. Input là path tuyệt đối; request bị từ chối.
2. Input có .. ở đầu, giữa và cuối path; request bị từ chối.
3. Dùng cả / và \ trong input trên Windows và Unix provider tương ứng.
4. File cuối là symbolic link trỏ ra ngoài root; open không follow link.
5. Thành phần thư mục cha là symbolic link; thao tác bị từ chối.
6. Symlink trỏ đến file khác bên trong root; policy vẫn xác định rõ có cho phép hay không.
7. Junction/reparse point trên Windows; kiểm tra theo API/platform policy.
8. Thay symlink liên tục giữa bước check và open; secure handle path không đọc file ngoài.
9. CREATE_NEW khi tên đã tồn tại; không ghi đè file hiện có.
10. Rename/delete trong thư mục được pin; không tác động ngoài root.
11. Symlink xuất hiện trong cây cleanup; cleanup xóa link theo policy và không đi theo target.
12. Storage root bị thay quyền hoặc mount khác; startup từ chối.
13. Provider không hỗ trợ SecureDirectoryStream; hệ thống fail closed trong threat model yêu cầu chống TOCTOU.
14. fileKey null hoặc thay đổi; code không dựa duy nhất vào fileKey.
15. Hard link hoặc alias filesystem nếu nền tảng/threat model cho phép tạo.

Các bài race test nên chạy lặp với hai process: một process thực hiện thao tác storage, process kia thay entry trong thư mục thử nghiệm. Không chạy test phá hoại trên storage root production.

## Quy trình mở file an toàn

1. **Xác thực danh tính:** kiểm tra user/tenant có quyền truy cập logical object.
2. **Sinh tên:** ưu tiên tên file do ứng dụng tạo từ ID đã xác thực.
3. **Kiểm tra cú pháp:** từ chối absolute path, traversal và thành phần không thuộc format.
4. **Neo root:** mở storage root đã được xác minh và có ownership/ACL tin cậy.
5. **Đi theo directory handle:** nếu có thể, mở từng thư mục con bằng SecureDirectoryStream và NOFOLLOW_LINKS.
6. **Mở leaf:** dùng NOFOLLOW_LINKS; dùng CREATE_NEW cho file mới.
7. **Giữ handle:** đọc/ghi trên handle đã mở, không kiểm tra pathname rồi mở lại.
8. **Giới hạn tài nguyên:** giới hạn kích thước, số file và thời gian.
9. **Publish an toàn:** ghi staging, force, xác minh và atomic move trong cùng FileStore nếu hỗ trợ.
10. **Audit:** ghi reason code và metadata cần thiết cho các lần từ chối hoặc phát hiện bất thường.

## Kết luận

Kiểm soát symbolic link và thay đổi đường dẫn cần nhiều lớp bảo vệ. Path.normalize() và startsWith() giúp chặn traversal theo cú pháp; readAttributes và NOFOLLOW_LINKS giúp phát hiện hoặc từ chối symlink ở entry cuối; nhưng kiểm tra pathname trước khi mở vẫn có TOCTOU và không tự bảo vệ thư mục cha. Khi provider hỗ trợ, SecureDirectoryStream cho phép thao tác tương đối với directory handle đã mở và giảm race; nếu không hỗ trợ trong threat model cần chống race, hãy fail closed hoặc dùng cơ chế nền tảng đã được kiểm chứng. Kết hợp allowlist tên, storage root có ACL/ownership tin cậy, CREATE_NEW, handle-based I/O và kiểm thử symlink/junction/race trên hệ điều hành mục tiêu để tránh đọc, ghi, rename hoặc xóa nhầm dữ liệu bên ngoài vùng lưu trữ.
