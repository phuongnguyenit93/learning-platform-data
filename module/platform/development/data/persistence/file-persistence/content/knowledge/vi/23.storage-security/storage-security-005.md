# Tạo tệp tạm với quyền truy cập phù hợp

Tệp tạm thường chứa dữ liệu chưa hoàn chỉnh, bản xuất trung gian, nội dung nhạy cảm hoặc phiên bản mới trước khi được công bố. Nếu tệp được tạo với quyền quá rộng, người dùng hoặc process khác trên cùng máy có thể đọc, sửa, thay thế hoặc xóa dữ liệu trong khoảng thời gian tệp tồn tại. Việc đổi permission sau khi tạo không loại bỏ được khoảng thời gian phơi lộ đó.

Tạo tệp tạm an toàn cần xác định trước ai được truy cập, thư mục nào chứa tệp, permission nào phải được áp dụng ngay tại thời điểm tạo, cách mở lại file mà không đi theo symbolic link, và cách dọn dẹp sau khi hoàn tất hoặc crash. Tên ngẫu nhiên giúp tránh đoán tên; quyền truy cập và quyền của thư mục mới quyết định ai thực sự có thể tiếp cận nội dung.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, quy trình này gắn với Java NIO Path/Files, atomic replace, checksum, recovery và backup. Bài học tập trung vào nguyên tắc least privilege, tạo file độc quyền, permission nguyên tử khi tạo, khác biệt POSIX/ACL và vòng đời của staging file.

## 1. Tệp tạm vẫn là dữ liệu thật

Một tệp có hậu tố .tmp không tự động an toàn. Trong thời gian tồn tại, nó có thể chứa:

- Payload trước khi checksum được xác minh.
- Bản sao dữ liệu khách hàng hoặc thông tin xác thực.
- Nội dung snapshot mới chưa được publish.
- File export đang được ghi.
- Dữ liệu đã giải mã từ một nguồn được mã hóa.
- Kết quả migration hoặc compaction.

Nếu process khác có thể đọc thư mục tạm, họ có thể quan sát dữ liệu trước khi ứng dụng hoàn tất validation. Nếu họ có quyền ghi thư mục, họ có thể thay thế hoặc xóa entry tạm, gây race trong lúc ứng dụng mở hoặc publish file.

Hãy xem temp file như một tài sản dữ liệu có cùng yêu cầu bảo mật với file đích. Permission tạm thời không được rộng hơn mức cần thiết.

## 2. Ba lớp quyền cần xem xét

Quyền truy cập file phụ thuộc ít nhất ba lớp:

1. **Quyền của thư mục cha:** ai được traverse, list, tạo, rename hoặc xóa directory entry.
2. **Quyền của file:** ai được đọc, ghi hoặc thực thi nội dung.
3. **Quyền của process:** user/group, token, ACL và quyền hệ điều hành mà ứng dụng đang chạy.

File mode 0600 trên POSIX có nghĩa owner được đọc/ghi; group và others không có quyền. Nhưng nếu thư mục cha cho phép người khác xóa hoặc thay thế entry, họ vẫn có thể gây gián đoạn hoặc tấn công availability. Nếu thư mục cho phép list, tên file có thể bị lộ dù nội dung không đọc được.

Để bảo vệ nội dung, cần permission file phù hợp. Để bảo vệ namespace, cần thư mục staging được kiểm soát. Hai việc bổ sung cho nhau.

## 3. Nguyên tắc least privilege

Trước khi tạo file, trả lời:

- Process/user nào cần đọc file?
- Có process khác cần ghi file không?
- File có cần tồn tại sau khi process kết thúc không?
- Có cần cho group vận hành đọc không?
- File có chứa dữ liệu bí mật hoặc dữ liệu đã giải mã không?
- File sẽ được publish thành file chính hay chỉ là scratch data?
- Ai có quyền xóa file và thư mục staging?

Chọn tập quyền nhỏ nhất đáp ứng nhu cầu. Với temp chứa dữ liệu riêng của một service, cấu hình POSIX thường bắt đầu từ owner read/write, tức 0600. Thư mục riêng của service thường bắt đầu từ owner read/write/execute, tức 0700.

Không cấp execute cho file dữ liệu. Không cấp quyền group/others chỉ vì muốn process khác đọc file; nếu có consumer khác, dùng group hoặc ACL được xác định rõ.

## 4. Tạo file với permission ngay từ lúc tạo

Mẫu không an toàn:

~~~java
Path temp = Files.createTempFile(directory, "store-", ".tmp");
Files.setPosixFilePermissions(temp, permissions);
~~~

Ở giữa createTempFile và setPosixFilePermissions, file có thể đã tồn tại với permission mặc định của provider hoặc hệ điều hành. Nếu thư mục có thể bị user khác truy cập, đây là một cửa sổ race.

Với provider hỗ trợ POSIX attributes, truyền FileAttribute vào createTempFile để permission được áp dụng trong thao tác tạo:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path createPrivateTemp(Path directory) throws IOException {
    FileAttribute<Set<java.nio.file.attribute.PosixFilePermission>> mode =
            PosixFilePermissions.asFileAttribute(
                    PosixFilePermissions.fromString("rw-------"));

    return Files.createTempFile(directory, "store-", ".tmp", mode);
}
~~~

Provider nhận attributes như một phần của thao tác tạo. Nếu provider không hỗ trợ attribute POSIX, lời gọi có thể thất bại bằng UnsupportedOperationException hoặc lỗi tương ứng; không được âm thầm bỏ attribute rồi tiếp tục với file có quyền không xác định.

Ví dụ dùng Java NIO và POSIX file attributes. Chỉ dùng trên filesystem/provider có hỗ trợ POSIX attribute view.

## 5. Permission cho thư mục staging

File mode riêng không giải quyết mọi vấn đề namespace. Tạo thư mục staging chỉ owner có thể truy cập:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateStagingDirectory(Path parent)
        throws IOException {
    FileAttribute<?> mode = PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------"));
    return Files.createTempDirectory(parent, "store-stage-", mode);
}
~~~

Thư mục 0700 cho phép owner list, tạo, xóa và traverse; group/others không có quyền. Đảm bảo parent directory không cho attacker quyền thay thế chính thư mục staging trước khi ứng dụng dùng nó. Nếu parent là thư mục chia sẻ có quyền ghi cho người khác, cần cân nhắc thư mục riêng đã được provision trước bởi installer hoặc administrator.

Không dùng thư mục tạm toàn hệ thống như một vùng tin cậy chỉ vì tên nó là temp. Thư mục đó có thể được chia sẻ giữa nhiều user và service.

## 6. Quyền file và quyền directory khác nhau

Trên POSIX:

| Quyền | File | Directory |
|---|---|---|
| Read | Đọc nội dung | Liệt kê tên entry |
| Write | Sửa nội dung | Tạo, xóa hoặc rename entry |
| Execute | Chạy file nếu định dạng cho phép | Traverse/search directory |

Một directory cần execute để process truy cập file bên trong qua path. Nếu cần bảo vệ staging, không chỉ kiểm tra permission của file; phải kiểm tra cả owner và mode của mọi thư mục cha thuộc phạm vi tin cậy.

Directory write có thể cho phép người khác xóa hoặc thay thế một file ngay cả khi file không writable với họ. Trên POSIX, sticky bit của thư mục như /tmp giới hạn ai được xóa hoặc đổi tên entry, nhưng không thay thế quyền file và không làm thư mục trở thành vùng riêng tư. Vì vậy temp file chứa bí mật nên nằm trong directory không cho principal không tin cậy sửa entry.

## 7. Tên ngẫu nhiên và tạo độc quyền

Không tự tạo tên temp bằng timestamp hoặc counter rồi kiểm tra tồn tại:

~~~java
if (!Files.exists(candidate)) {
    Files.createFile(candidate);
}
~~~

Đây là check-then-act. Một process khác có thể tạo hoặc thay entry sau khi kiểm tra và trước khi createFile chạy.

Files.createTempFile tạo tên duy nhất trong thư mục và tạo file mới theo thao tác tạo độc quyền của provider. Không cần tự kiểm tra tên trước. Nếu tự quản lý tên, dùng CREATE_NEW để thao tác thất bại khi entry đã tồn tại:

~~~java
Files.newByteChannel(
        candidate,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE);
~~~

CREATE_NEW kết hợp kiểm tra tồn tại và tạo entry theo thao tác filesystem, tránh race kiểu check-then-create. Tên ngẫu nhiên giảm khả năng đoán; CREATE_NEW bảo đảm không mở nhầm file đã tồn tại.

## 8. Không dùng dữ liệu người dùng làm tên temp trực tiếp

Tên file tạm nên được sinh bởi API hoặc từ token ngẫu nhiên do ứng dụng quản lý. Không ghép trực tiếp tên khách hàng, đường dẫn upload, email hoặc chuỗi do người dùng gửi vào path.

Nếu cần giữ ID nghiệp vụ trong metadata:

- Validate theo allowlist và giới hạn độ dài.
- Không cho phép separator, dot-dot hoặc absolute path.
- Dùng ID ngẫu nhiên cho tên staging.
- Ghi ID nghiệp vụ trong metadata được encode, không dùng nó để quyết định đường dẫn.

Điều này giảm path traversal và tránh làm lộ thông tin qua directory listing hoặc log.

## 9. Thư mục tạm hệ thống và thư mục riêng của ứng dụng

Có hai lựa chọn phổ biến:

| Vị trí | Khi phù hợp | Điều cần kiểm tra |
|---|---|---|
| Thư mục temp của hệ điều hành | Scratch file ngắn hạn, không cần atomic publish cùng store | Owner, permission, quota, cleanup và khả năng chia sẻ giữa user |
| Thư mục staging riêng của ứng dụng | Dữ liệu nhạy cảm, cần recovery hoặc atomic move vào store | Permission directory, cùng filesystem với đích và retention |

Nếu file tạm sẽ được rename thành file đích, đặt staging trên cùng FileStore với đích và kiểm tra provider có hỗ trợ ATOMIC_MOVE. Một thư mục con riêng trong parent của store thường thuận tiện vì nằm cùng filesystem.

Nếu dùng thư mục temp của hệ điều hành trên filesystem khác, atomic move có thể thất bại. Không fallback sang copy/delete mà vẫn tuyên bố thao tác nguyên tử.

## 10. Ví dụ tạo, ghi và force temp file

Ví dụ sau tạo file với permission POSIX 0600, mở file để ghi, ghi toàn bộ buffer và force nội dung/metadata trước khi trả path:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

static Path writePrivateTemp(Path stagingDirectory, byte[] data)
        throws IOException {
    FileAttribute<Set<PosixFilePermission>> mode =
            PosixFilePermissions.asFileAttribute(
                    PosixFilePermissions.fromString("rw-------"));

    Path temp = Files.createTempFile(
            stagingDirectory, "payload-", ".tmp", mode);

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {
            ByteBuffer buffer = ByteBuffer.wrap(data);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }
        return temp;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ đã import LinkOption để mở file với NOFOLLOW_LINKS. Nó giả định staging directory đã được bảo vệ, provider hỗ trợ POSIX permissions và caller không chia sẻ path cho process không tin cậy. Trong ứng dụng thật, tính checksum và xác minh payload trước khi publish. Nếu delete cleanup thất bại, ghi nhận lỗi và để recovery xử lý file còn lại; không che mất exception gốc.

## 11. Không giả định permission mặc định là 0600

Quyền mặc định phụ thuộc provider, filesystem, user, umask, ACL inheritance và cấu hình hệ điều hành. Java NIO không nên được dùng với giả định mọi nền tảng đều tạo temp file có đúng mode 0600.

Nếu yêu cầu bảo mật cần quyền cụ thể:

1. Dùng FileAttribute ngay lúc create trên provider hỗ trợ.
2. Xác minh attribute view cần thiết có sẵn.
3. Đọc lại permission/ACL để kiểm tra kết quả theo policy.
4. Nếu không thể bảo đảm mức quyền tối thiểu, fail closed.

Kiểm tra sau khi tạo giúp phát hiện cấu hình sai nhưng không thay thế việc áp dụng permission nguyên tử ở thời điểm tạo. Nếu phải set permission sau, chỉ làm trong directory riêng mà không principal không tin cậy nào có thể truy cập.

## 12. POSIX permissions và ACL

POSIX mode biểu diễn quyền owner/group/others. ACL cho phép quy định nhiều principal và quyền chi tiết hơn. Windows thường dựa trên access control list và kế thừa ACL từ directory; các filesystem khác có thể dùng semantics riêng.

Không thể chuyển trực tiếp chuỗi 0600 thành một ACL tương đương trên mọi nền tảng. Khi triển khai đa nền tảng:

- Dùng POSIX attribute view nếu filesystem hỗ trợ POSIX.
- Dùng ACL policy do môi trường triển khai provision cho staging directory.
- Kiểm tra ACL inheritance từ parent directory.
- Dùng AclFileAttributeView để đọc/xác minh ACL nếu provider hỗ trợ.
- Nếu cần set ACL ngay trong create, xác minh provider hỗ trợ attribute đó; Java không bảo đảm một cơ chế ACL creation giống nhau trên mọi provider.
- Nếu không thể đạt policy yêu cầu, dừng tạo file nhạy cảm thay vì bỏ qua.

## 13. Kiểm tra attribute view trước khi dùng

Có thể kiểm tra filesystem hỗ trợ POSIX view:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileStore;

static boolean supportsPosix(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);
    return store.supportsFileAttributeView("posix");
}
~~~

Kiểm tra capability trước giúp chọn implementation phù hợp, nhưng filesystem có thể thay đổi hoặc mount khác giữa các môi trường. Hãy kiểm tra trên directory thực tế dùng để tạo temp, không suy luận từ hệ điều hành hoặc từ một ổ đĩa khác.

Nếu policy bắt buộc POSIX mode mà view không được hỗ trợ, không tạo file với permission mặc định rồi tiếp tục như thể đã bảo vệ.

## 14. ACL trên nền tảng không có POSIX mode

Trên Windows, quyền truy cập thường được điều khiển bởi ACL của file và directory. Một staging directory được tạo/provision với ACL chỉ cho service identity và administrator cần thiết có thể giúp file mới kế thừa quyền phù hợp.

Java cung cấp AclFileAttributeView để đọc và cập nhật ACL khi provider hỗ trợ. Việc cập nhật ACL sau khi file đã được tạo có thể tạo cửa sổ trước khi policy mới được áp dụng. Vì vậy với dữ liệu nhạy cảm, ưu tiên parent directory có ACL đúng từ trước hoặc provider hỗ trợ đặt ACL như một phần của create.

Không hard-code SID hoặc tên user cụ thể vào thư viện dùng chung. Principal và ACL nên được cấu hình bởi installer/deployment theo service account thực tế. Kiểm thử quyền bằng danh tính process khác trong môi trường triển khai.

## 15. Tránh symbolic link và path replacement

Trong thư mục mà user khác có quyền ghi, họ có thể thay một path bằng symbolic link hoặc thay directory entry giữa hai thao tác. Điều này tạo nguy cơ ứng dụng ghi nhầm vào file khác.

Biện pháp:

- Dùng directory staging do service sở hữu và không cho user khác ghi.
- Tạo temp bằng createTempFile thay vì tự kiểm tra rồi tạo.
- Khi mở lại path, dùng LinkOption.NOFOLLOW_LINKS nếu provider hỗ trợ.
- Kiểm tra file type bằng NOFOLLOW_LINKS khi cần.
- Tránh resolve path từ input không tin cậy.
- Cân nhắc SecureDirectoryStream khi provider hỗ trợ thao tác tương đối trong directory đã mở.

NOFOLLOW_LINKS giảm nguy cơ theo symbolic link ở thao tác tương ứng; nó không thay thế quyền bảo vệ directory và không ngăn mọi kiểu race nếu attacker có thể đổi directory entry.

## 16. Dùng SecureDirectoryStream khi cần thao tác tương đối

SecureDirectoryStream cho phép thao tác trên entry tương đối với directory đã mở, giúp giảm race do thay đổi path trong namespace trên provider hỗ trợ. Không phải mọi filesystem provider đều cung cấp API này.

Trước khi dựa vào nó:

1. Mở directory bằng DirectoryStream.
2. Kiểm tra instance có phải SecureDirectoryStream hay không.
3. Nếu không hỗ trợ mà threat model yêu cầu khả năng này, không âm thầm chuyển sang thao tác path không an toàn.
4. Dùng relative operations và NOFOLLOW_LINKS theo API.
5. Đóng stream sau khi hoàn tất.

Đây là biện pháp tăng cường cho môi trường namespace có thể bị thay đổi. Directory permission đúng vẫn là nền tảng.

## 17. Đừng để temp file lộ qua log hoặc tên file

Tên file có thể bị ghi vào log, metric, exception hoặc trace. Tránh đưa dữ liệu cá nhân, token, tên khách hàng hoặc nội dung payload vào prefix/suffix.

Nên dùng prefix chung như payload- và ID ngẫu nhiên. Log một opaque operation ID do ứng dụng tạo, không log nội dung nhạy cảm. Nếu cần liên kết temp với transaction, ghi transaction ID trong metadata bảo vệ hoặc journal.

Đặt suffix cố định giúp cleanup tìm candidate nhưng không nên xem suffix là bằng chứng file thuộc ứng dụng. Recovery cần xác minh owner, header, transaction ID và trạng thái trước khi xóa.

## 18. Publish temp thành file chính

Một quy trình thay thế an toàn thường là:

~~~text
Create temp with restrictive permissions
             |
             v
Write all bytes
             |
             v
Validate length and checksum
             |
             v
Force temp file
             |
             v
Set final permissions while still private
             |
             v
Atomic move to destination
             |
             v
Directory durability according to platform policy
~~~

Nếu file đích cần permission khác temp, đặt final permission trước khi publish trong staging directory riêng. Nếu thay permission sau khi publish, có thể tạo cửa sổ file đã xuất hiện với quyền không đúng.

Dùng Files.move với ATOMIC_MOVE khi provider hỗ trợ. Nếu AtomicMoveNotSupportedException xảy ra và atomic publication là yêu cầu, dừng và báo lỗi. Không fallback copy/delete mà vẫn tuyên bố thao tác atomic.

## 19. Permission của file sau khi move

Rename trong cùng filesystem thường giữ metadata permission của file; nó không tự đổi mode thành permission của file cũ bị thay thế. Do đó:

- Xác định permission cuối cùng trước publish.
- Không giả định file đích cũ truyền permission sang file mới.
- Kiểm tra ACL inheritance và semantics của provider.
- Xác minh quyền sau move nếu policy yêu cầu.
- Không mở rộng quyền sau publish nếu có thể chuẩn bị trước.

Nếu destination directory có ACL hoặc default ACL, cần kiểm tra provider thực hiện inheritance ra sao. Quy tắc POSIX mode và Windows ACL không hoàn toàn giống nhau.

## 20. Cleanup và file tạm còn lại sau crash

Temp file có thể còn lại nếu process bị kill trước cleanup. Không xóa mọi file có hậu tố .tmp khi startup.

Recovery cần:

1. Lấy recovery lock hoặc phối hợp với writer.
2. Xác minh staging directory và owner.
3. Xác định transaction ID và file metadata.
4. Kiểm tra writer lease hoặc xác nhận không còn owner.
5. Đối chiếu journal/manifest để biết file đã được publish hay chưa.
6. Giữ file còn dependency hoặc đang cần repair.
7. Chỉ xóa candidate stale đã được xác minh.

Nếu trạng thái không rõ, quarantine hoặc defer thay vì xóa. Cleanup phải idempotent vì recovery cũng có thể crash giữa chừng.

## 21. File descriptor và quyền truy cập sau khi tạo

Sau khi tạo temp, nên mở file theo quyền cần thiết và giữ phạm vi truy cập ngắn. Không mở thêm READ/WRITE nếu chỉ cần WRITE. Đóng channel khi hoàn tất ghi/force.

Trên một số hệ điều hành, process có file descriptor đang mở có thể tiếp tục truy cập file ngay cả khi permission trên path được thay đổi sau đó. Vì vậy thay permission không phải cách thu hồi ngay quyền của handle đã mở. Cần kiểm soát ai có thể mở file từ đầu và quản lý handle trong ứng dụng.

Không chia sẻ channel hoặc path staging cho plugin, script hoặc process không tin cậy.

## 22. Dữ liệu nhạy cảm trong temp

Nếu temp chứa secret, token, key material hoặc dữ liệu cá nhân:

- Giảm thời gian tồn tại của file.
- Hạn chế quyền file và directory.
- Dùng encryption-at-rest nếu threat model yêu cầu.
- Tránh ghi payload ra temp nếu có thể xử lý streaming.
- Xóa hoặc retire file theo policy sau publish.
- Bảo vệ backup, snapshot và quarantine giống file chính.
- Không dựa vào delete để chứng minh byte đã bị xóa vật lý khỏi SSD hoặc snapshot.

Nếu cần xóa an toàn theo yêu cầu pháp lý hoặc threat model, phải xét filesystem, snapshot, backup, copy-on-write và thiết bị lưu trữ; Files.delete chỉ loại bỏ directory entry theo semantics filesystem.

## 23. Ví dụ hoàn chỉnh: tạo temp rồi publish

Ví dụ sau minh họa POSIX provider. Nó giả định:

- Parent staging directory đã được tạo và kiểm soát bởi service.
- Staging và destination nằm trên cùng filesystem.
- Destination permission cuối cùng là owner read/write.
- Caller đã giữ writer lock phù hợp.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.PosixFilePermissions;

static Path writeAndPublish(
        Path stagingDirectory,
        Path destination,
        byte[] payload) throws IOException {

    var mode = PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------"));
    Path temp = Files.createTempFile(
            stagingDirectory, "publish-", ".tmp", mode);
    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                LinkOption.NOFOLLOW_LINKS)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        // Kiểm tra checksum/format trước bước này trong ứng dụng thực.
        try {
            Files.move(
                    temp,
                    destination,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException exception) {
            throw new IOException(
                    "Filesystem không hỗ trợ atomic publication",
                    exception);
        }
        return destination;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException | RuntimeException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Đây là ví dụ minh họa, chưa triển khai checksum, directory sync hoặc journal commit. Cleanup failure được gắn vào exception gốc bằng addSuppressed để không che mất lỗi ghi hoặc publish. Với ATOMIC_MOVE, các option khác có thể bị provider bỏ qua; nếu đích đã tồn tại, hành vi thay thế phụ thuộc provider. Không giả định REPLACE_EXISTING luôn được áp dụng khi kết hợp ATOMIC_MOVE; cần kiểm thử trên filesystem mục tiêu và dùng protocol publish phù hợp. Ví dụ dùng var nên yêu cầu Java 10 trở lên.

## 24. Rủi ro của temp file trong thư mục dùng chung

Nếu buộc phải dùng thư mục chia sẻ:

- Không cho user không tin cậy quyền write directory nếu không cần.
- File temp phải có permission restrictive ngay khi tạo.
- Tên phải khó đoán và được tạo độc quyền.
- Dùng NOFOLLOW_LINKS khi mở lại.
- Kiểm tra owner và file type trước khi xử lý.
- Không dựa vào tên để xác định quyền sở hữu.
- Không lưu dữ liệu nhạy cảm nếu không thể kiểm soát directory.

Một file 0600 trong directory world-writable có thể bảo vệ nội dung khỏi việc đọc trực tiếp, nhưng attacker vẫn có thể gây denial of service bằng cách xóa hoặc thay entry nếu quyền directory cho phép. Với dữ liệu quan trọng, hãy chuyển sang staging directory riêng.

## 25. Quan sát và audit

Theo dõi:

- Số temp file đang tồn tại.
- Tuổi lớn nhất của temp chưa publish.
- Số cleanup thành công/thất bại.
- Số lần permission attribute không được hỗ trợ.
- Số lỗi ACL hoặc permission verification.
- Số atomic move failure.
- Số file quarantine do owner/metadata không rõ.
- Dung lượng staging và quota.

Audit event nên ghi operation ID, service identity, directory, action, outcome và timestamp. Tránh ghi payload, secret hoặc tên file chứa thông tin cá nhân.

## 26. Kiểm thử bảo mật

Các test nên bao gồm:

1. POSIX temp file được tạo với mode 0600 ngay từ đầu.
2. Staging directory được tạo với mode 0700.
3. User/group khác không đọc được nội dung temp theo policy.
4. Provider không hỗ trợ POSIX attributes thì thao tác fail closed.
5. Không có check-then-create race khi tên đã tồn tại.
6. Symbolic link candidate không được follow khi mở lại.
7. Attacker không thể thay entry trong staging directory được bảo vệ.
8. ACL inheritance trên Windows/provider mục tiêu đúng như policy.
9. Temp có final permissions trước atomic publish.
10. AtomicMoveNotSupportedException được xử lý đúng.
11. Crash giữa create/write/force/publish để lại artifact recovery nhận diện được.
12. Cleanup không xóa file của writer còn hoạt động.
13. Cleanup lỗi không che mất lỗi ghi ban đầu.
14. Quota hoặc disk-full không làm ứng dụng publish file dở.
15. Log/audit không chứa payload hoặc secret.

Kiểm thử permission cần chạy dưới các identity khác nhau. Test chỉ chạy bằng cùng một user tạo file không chứng minh user khác không thể đọc hoặc thay thế file.

## 27. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Tạo file rồi chmod sau | Có cửa sổ permission quá rộng | Truyền FileAttribute ngay lúc create |
| Dùng thư mục temp chung như vùng tin cậy | User khác có thể list hoặc thay entry | Private staging directory |
| Kiểm tra exists rồi create | TOCTOU race | createTempFile hoặc CREATE_NEW |
| Dùng tên từ input người dùng | Path traversal hoặc lộ dữ liệu | Tên ngẫu nhiên và metadata riêng |
| Giả định mọi provider hỗ trợ POSIX | Lỗi runtime hoặc bỏ sót bảo vệ | Kiểm tra attribute view và fail closed |
| Chỉ kiểm tra permission file | Directory vẫn cho phép thay/xóa entry | Bảo vệ cả directory |
| Mở lại path trong namespace không tin cậy | Có thể theo symlink hoặc file bị thay | NOFOLLOW_LINKS và SecureDirectoryStream khi hỗ trợ |
| Publish trước khi set final permission | File xuất hiện với quyền sai | Chuẩn bị permission trước move |
| Xóa mọi .tmp khi startup | Xóa file writer đang sử dụng | Recovery lock, owner và transaction metadata |
| Tin delete là xóa vật lý an toàn | Byte có thể còn trong snapshot/SSD/backup | Retention và secure-erasure policy riêng |

## 28. Checklist triển khai

- [ ] Xác định principal cần đọc/ghi và dữ liệu có nhạy cảm không.
- [ ] Dùng staging directory do service kiểm soát.
- [ ] Tạo directory với quyền tối thiểu phù hợp.
- [ ] Tạo temp bằng createTempFile hoặc CREATE_NEW.
- [ ] Truyền permission FileAttribute ngay lúc tạo nếu provider hỗ trợ.
- [ ] Dùng 0600 cho file riêng tư và 0700 cho staging directory trên POSIX khi phù hợp.
- [ ] Kiểm tra POSIX/ACL view trên filesystem thực tế.
- [ ] Fail closed nếu không đạt policy quyền bắt buộc.
- [ ] Không dùng dữ liệu người dùng trực tiếp làm tên path.
- [ ] Dùng NOFOLLOW_LINKS và bảo vệ directory khỏi thay entry.
- [ ] Ghi, xác minh checksum và force trước publish.
- [ ] Đặt final permission trước atomic move.
- [ ] Kiểm tra ATOMIC_MOVE và cùng filesystem.
- [ ] Cleanup có coordination lock và idempotency.
- [ ] Bảo vệ backup, quarantine và log như dữ liệu chính.

## 29. Tự kiểm tra

1. Vì sao set permission sau create không loại bỏ được race window?
2. POSIX mode 0600 và 0700 có ý nghĩa gì với file và directory?
3. Vì sao quyền directory có thể cho phép xóa file dù file không writable?
4. createTempFile khác check-then-create như thế nào?
5. Khi nào cần dùng FileAttribute trong thao tác tạo?
6. Vì sao không thể giả định POSIX permissions có mặt trên mọi provider?
7. ACL inheritance ảnh hưởng file temp mới như thế nào?
8. NOFOLLOW_LINKS giảm rủi ro gì và không giải quyết được điều gì?
9. Vì sao final permission nên được chuẩn bị trước atomic publish?
10. Recovery nên làm gì với temp file còn lại sau crash nhưng chưa xác định được owner?

Tệp tạm cần được bảo vệ từ thời điểm tạo, trong suốt quá trình ghi và cho đến khi publish hoặc cleanup. Hãy dùng tên được tạo độc quyền, thư mục staging do service kiểm soát và permission nguyên tử qua FileAttribute khi provider hỗ trợ. Kiểm tra POSIX/ACL theo filesystem thực tế, tránh symlink và TOCTOU, chuẩn bị quyền cuối trước atomic move, rồi dọn file theo recovery protocol. Nếu không thể bảo đảm quyền tối thiểu, không tiếp tục với dữ liệu nhạy cảm dưới một permission mặc định chưa được xác minh.
