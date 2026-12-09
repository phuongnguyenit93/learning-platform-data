# Những khác biệt hệ điều hành cần kiểm tra khi thiết kế lưu trữ

Một chương trình Java có thể chạy trên Windows, Linux và macOS, nhưng điều đó không có nghĩa mọi thao tác trên tệp đều có cùng kết quả. Hành vi thực tế còn phụ thuộc vào hệ thống tệp đang được gắn, cấu hình mount, quyền của tiến trình, nhà cung cấp FileSystem của Java và việc dữ liệu nằm trên ổ cục bộ hay qua mạng.

Khi thiết kế lưu trữ bền vững bằng tệp, cần kiểm tra các khác biệt này trước khi chọn cách đặt tên, tạo thư mục, ghi nguyên tử, khóa, sao lưu và phục hồi. Mục tiêu là để ứng dụng giữ đúng dữ liệu và báo lỗi có thể xử lý được trong môi trường triển khai thực tế.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: sử dụng **Path**, **Files**, định dạng bản ghi và tổ chức thư mục trong Java; đồng thời xem xét các điều kiện hệ điều hành ảnh hưởng đến ghi nguyên tử, đồng bộ dữ liệu, khóa liên tiến trình, kiểm soát toàn vẹn và khôi phục sự cố.

## 1. Hệ điều hành không quyết định một mình hành vi của tệp

Không nên suy luận rằng một hệ điều hành luôn có một kiểu hành vi tệp duy nhất. Ví dụ, Windows thường dùng NTFS nhưng cũng có thể truy cập FAT/exFAT, ổ mạng SMB hoặc thiết bị rời. Linux có thể dùng ext4, XFS, Btrfs, NFS hoặc nhiều hệ thống tệp khác. macOS thường dùng APFS nhưng cũng có thể làm việc với ổ định dạng khác.

| Khía cạnh | Khác biệt có thể gặp | Điều cần làm trong ứng dụng |
|---|---|---|
| Phân biệt chữ hoa, chữ thường | Có hệ thống tệp phân biệt tên Data và data, có hệ thống xem chúng là cùng tên | Dùng mã định danh an toàn, tránh chỉ khác chữ hoa/thường |
| Ký tự tên tệp | Windows hạn chế nhiều ký tự và tên thiết bị; POSIX có quy tắc khác | Tạo tên tệp từ mã đã kiểm tra, không dùng trực tiếp tên do người dùng nhập |
| Quyền truy cập | POSIX thường dùng mode bit và umask; Windows thường dùng ACL | Kiểm tra loại attribute view và cấu hình quyền theo nền tảng |
| Symbolic link | Cách tạo, quyền tạo và cách phân giải liên kết khác nhau | Xác định rõ có chấp nhận symbolic link hay không |
| Xóa hoặc đổi tên tệp đang mở | POSIX thường cho phép gỡ tên tệp đang mở; Windows có thể từ chối tùy chế độ chia sẻ handle | Đóng stream/channel trước khi xóa hoặc đổi tên |
| Khóa tệp | Cơ chế khóa và mức độ hợp tác phụ thuộc hệ điều hành, provider và hệ thống tệp | Kiểm thử trên môi trường thật; mọi tiến trình ghi phải theo cùng quy ước |
| Di chuyển nguyên tử | Không phải mọi provider hoặc cặp vị trí đều hỗ trợ ATOMIC_MOVE | Xử lý AtomicMoveNotSupportedException và xác định chính sách khi không hỗ trợ |
| Độ bền sau sự cố | Cache, thiết bị, hệ thống tệp và metadata thư mục ảnh hưởng kết quả | Dùng force đúng chỗ và kiểm thử phục hồi trên thiết bị triển khai |
| Timestamp và dung lượng | Độ phân giải thời gian, quota và dung lượng khả dụng khác nhau | Không dùng timestamp làm đồng hồ chính xác; luôn xử lý lỗi khi ghi |
| Theo dõi thay đổi | WatchService có thể dùng native event hoặc cơ chế polling | Xem sự kiện là tín hiệu để kiểm tra lại trạng thái, không phải nhật ký đầy đủ |

Các mô tả như “Linux phân biệt chữ hoa/thường” hoặc “Windows không xóa được tệp đang mở” chỉ là xu hướng phổ biến, không phải hợp đồng đúng cho mọi volume và mọi cách mở tệp. Hãy kiểm tra **hệ thống tệp thực tế** và hành vi của Java provider đang chạy.

## 2. Xây dựng đường dẫn theo Path

Không tự ghép đường dẫn bằng dấu gạch chéo. Dùng **Path.resolve** để nối từng thành phần; Java sẽ dùng quy tắc của provider tương ứng.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path recordFile = recordsDir.resolve("user-1001.dat");
~~~

**normalize()** loại bỏ thành phần dư thừa về mặt cú pháp như dấu chấm và một số cặp dấu chấm kép. Nó không truy cập hệ thống tệp và không phát hiện symbolic link dẫn ra ngoài thư mục gốc.

Cần chú ý các đường dẫn đặc thù của Windows. Chẳng hạn, chuỗi Java "C:\\data\\records" biểu diễn đường dẫn tuyệt đối có ổ đĩa, còn "C:data\\records" là đường dẫn tương đối với thư mục hiện hành trên ổ C. Đường dẫn UNC như "\\\\server\\share\\folder" lại có quy tắc riêng. Ứng dụng nên nhận một thư mục gốc rõ ràng từ cấu hình, chuyển nó thành đường dẫn tuyệt đối và không tự diễn giải chuỗi đường dẫn bằng cách cắt ghép.

Nếu ứng dụng nhận đường dẫn từ cấu hình hoặc người dùng, cần quy định rõ đường dẫn đó là tương đối với thư mục nào. Không mặc định thư mục làm việc hiện tại luôn là thư mục cài đặt ứng dụng; thư mục làm việc có thể thay đổi khi chạy qua service manager, IDE, container hoặc tác vụ lập lịch.

## 3. Quy tắc đặt tên tệp và Unicode

### 3.1. Phân biệt chữ hoa và chữ thường

Một số volume phân biệt Account.dat và account.dat; một số volume xem hai tên đó là cùng một tệp. Cấu hình mặc định của macOS thường không phân biệt chữ hoa/thường, nhưng vẫn có volume được định dạng theo chế độ phân biệt. Vì vậy, không được suy ra đặc tính này chỉ từ tên hệ điều hành.

Nếu mã bản ghi được chuyển trực tiếp thành tên tệp, hai mã chỉ khác chữ hoa/thường có thể va chạm trên một số môi trường. Cách đơn giản là chuẩn hóa mã theo quy tắc nghiệp vụ trước khi lưu hoặc dùng một mã kỹ thuật có bảng chữ cái ổn định như UUID dạng chữ số hex và dấu gạch ngang.

Không nên tự chuyển mọi tên sang chữ thường nếu mã nghiệp vụ có phân biệt hoa/thường. Hãy định nghĩa quy tắc chuẩn hóa một lần ở tầng miền dữ liệu, sau đó áp dụng giống nhau khi tạo, đọc, cập nhật và xóa.

### 3.2. Ký tự bị hạn chế và tên dành riêng

Trên các hệ thống POSIX, một thành phần tên tệp không thể chứa dấu gạch chéo xuôi hoặc ký tự NUL. Windows còn hạn chế các ký tự như dấu nhỏ hơn, dấu lớn hơn, dấu hai chấm, dấu ngoặc kép, dấu gạch chéo, dấu gạch chéo ngược, dấu gạch đứng, dấu hỏi, dấu sao, các ký tự điều khiển và thường không chấp nhận dấu chấm hoặc dấu cách ở cuối tên. Windows cũng có các tên thiết bị dành riêng như CON, PRN, AUX, NUL, COM1 và LPT1 trong nhiều dạng đặt tên.

Để giảm khác biệt, không nên dùng tên hiển thị của người dùng làm tên tệp. Dùng mã định danh được kiểm tra theo một tập ký tự nhỏ, còn tên hiển thị được lưu bên trong nội dung bản ghi.

~~~java
static String recordFileName(String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
    }
    return id + ".dat";
}
~~~

Mẫu trên loại bỏ nhiều ký tự gây vấn đề trên các hệ thống phổ biến. Nếu hệ thống cần giữ mã Unicode hoặc tên do người dùng đặt, cần có quy tắc xử lý tên dành riêng, chuẩn hóa Unicode, độ dài và va chạm sau chuẩn hóa.

### 3.3. Chuẩn hóa Unicode và độ dài

Hai chuỗi nhìn giống nhau có thể được biểu diễn bằng các chuỗi mã Unicode khác nhau, ví dụ một ký tự có thể là một code point dựng sẵn hoặc một ký tự cơ sở kèm dấu kết hợp. Một số hệ thống tệp hoặc provider có thể chuẩn hóa tên theo cách riêng; không nên giả định mọi hệ thống lưu cùng một chuỗi byte cho tên hiển thị giống nhau.

Nếu tên Unicode là một phần của khóa nghiệp vụ, hãy định nghĩa chuẩn hóa Unicode ở tầng ứng dụng và lưu giá trị chuẩn hóa trong dữ liệu. Tránh tự chuẩn hóa tên tệp mà không có chính sách va chạm, vì hai tên đầu vào khác nhau có thể trở thành cùng một tên sau chuẩn hóa.

Độ dài tối đa của một thành phần tên hoặc cả đường dẫn phụ thuộc hệ thống tệp, API hệ điều hành, cấu hình và cách mã hóa. Đừng giả định mọi nơi đều chấp nhận cùng một giới hạn ký tự. Dùng tên ngắn, cấu trúc thư mục có độ sâu vừa phải và kiểm thử với đường dẫn dài trong môi trường mục tiêu.

## 4. Quyền truy cập: POSIX mode và Windows ACL

Trên nhiều hệ thống POSIX, quyền truy cập thường được biểu diễn bằng các bit đọc, ghi, thực thi cho chủ sở hữu, nhóm và người khác. Quyền mặc định khi tạo tệp còn chịu ảnh hưởng của umask và quyền kế thừa từ thư mục.

Windows thường sử dụng Access Control List (ACL), trong đó quyền có thể được kế thừa từ thư mục cha và gán cho người dùng hoặc nhóm cụ thể. Một chuỗi quyền kiểu rw------- không thể diễn đạt đầy đủ mô hình ACL của Windows.

Java NIO hỗ trợ nhiều attribute view. Trước khi dùng một loại quyền, hãy kiểm tra provider có hỗ trợ hay không:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static void restrictOwnerAccess(Path file) throws IOException {
    FileStore store = Files.getFileStore(file);

    if (store.supportsFileAttributeView("posix")) {
        Files.setPosixFilePermissions(
            file,
            PosixFilePermissions.fromString("rw-------")
        );
    } else if (store.supportsFileAttributeView("acl")) {
        // Cần cấu hình ACL phù hợp với chính sách triển khai.
        // Không thể thay ACL bằng một chuỗi POSIX mode bit.
    } else {
        throw new UnsupportedOperationException(
            "Hệ thống tệp không cung cấp attribute view phù hợp"
        );
    }
}
~~~

Đoạn mã minh họa cách kiểm tra khả năng hỗ trợ, không tự cấu hình ACL trên Windows. Với dữ liệu nhạy cảm, hãy thiết lập ACL trong bước triển khai hoặc dùng AclFileAttributeView với danh sách principal và quyền cụ thể. Kiểm tra cả quyền của thư mục cha vì quyền thư mục ảnh hưởng khả năng liệt kê, tạo, đổi tên và xóa mục con.

Một số lưu ý khi thiết kế:

- Không giả định Files.setPosixFilePermissions hoạt động trên mọi hệ thống tệp; provider có thể ném UnsupportedOperationException.
- Quyền của tệp mới có thể chịu ảnh hưởng của thư mục cha, umask hoặc ACL kế thừa.
- Quyền đọc tệp và quyền đi qua thư mục cha là hai điều kiện khác nhau.
- Chạy ứng dụng dưới tài khoản dịch vụ có quyền tối thiểu cần thiết.
- Không ghi dữ liệu bí mật vào thư mục tạm dùng chung nếu chưa kiểm soát quyền truy cập.

## 5. Symbolic link và kiểm soát đường dẫn

Symbolic link có thể khiến một đường dẫn nằm trong thư mục dữ liệu về mặt văn bản nhưng lại trỏ đến vị trí khác. Vì vậy, kiểm tra normalize() và startsWith() là cần thiết nhưng chưa đủ nếu thư mục có thể bị người khác thay đổi.

Ví dụ, ứng dụng dự định đọc data/records/user-1001.dat, nhưng thư mục records có thể bị thay bằng symbolic link trỏ ra ngoài thư mục dữ liệu. Khi đó thao tác mở tệp có thể truy cập một vị trí khác với dự định.

Java mặc định thường đi theo symbolic link khi kiểm tra thuộc tính. Có thể yêu cầu không đi theo liên kết trong một số thao tác bằng LinkOption.NOFOLLOW_LINKS:

~~~java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

if (Files.isSymbolicLink(recordFile)) {
    throw new SecurityException("Không chấp nhận symbolic link cho bản ghi");
}

boolean regularFile = Files.isRegularFile(
    recordFile,
    LinkOption.NOFOLLOW_LINKS
);
~~~

Kiểm tra này hữu ích nhưng vẫn có thể gặp race condition: một tiến trình khác có thể thay đổi đường dẫn sau lúc kiểm tra và trước lúc mở. Với thư mục dữ liệu do người dùng khác có thể ghi, cần hạn chế quyền sửa thư mục, dùng thao tác tương đối với directory handle khi provider hỗ trợ SecureDirectoryStream, hoặc thiết kế vùng dữ liệu mà chỉ tài khoản dịch vụ sở hữu mới có quyền thay đổi.

Không nên gọi toRealPath() như một giải pháp duy nhất cho mọi trường hợp. Phương thức này phân giải đường dẫn qua hệ thống tệp và mặc định đi theo symbolic link, nhưng không tự loại bỏ khoảng thời gian giữa kiểm tra và thao tác sau đó.

## 6. Xóa và đổi tên tệp đang được mở

Hành vi khi một tệp đang được mở rồi bị xóa hoặc đổi tên khác nhau giữa các hệ điều hành và chế độ chia sẻ handle.

Trên nhiều hệ thống POSIX, thao tác xóa loại bỏ tên tệp khỏi thư mục. Nếu một tiến trình vẫn giữ file descriptor mở, tiến trình đó có thể tiếp tục truy cập nội dung cho đến khi đóng descriptor. Trên Windows, thao tác xóa hoặc đổi tên có thể thất bại nếu một handle khác đang mở tệp mà không cho phép chia sẻ quyền xóa hoặc đổi tên.

Điều này ảnh hưởng trực tiếp đến quy trình cập nhật bằng tệp tạm. Một ứng dụng có thể chạy ổn trên Linux nhưng gặp AccessDeniedException hoặc lỗi vào/ra khi thay thế tệp trên Windows vì một reader khác vẫn đang giữ tệp mở.

Các nguyên tắc nên áp dụng:

1. Dùng try-with-resources để đóng Reader, Writer, InputStream, OutputStream và FileChannel.
2. Không giữ handle lâu hơn thời gian cần thiết.
3. Trước khi xóa hoặc thay thế tệp, bảo đảm các luồng do chính ứng dụng mở đã được đóng.
4. Nếu nhiều thread cùng đọc và ghi, phối hợp bằng khóa ở tầng ứng dụng để tránh thay thế khi reader còn phụ thuộc vào tệp cũ.
5. Xử lý lỗi xóa hoặc đổi tên như một kết quả có thể xảy ra; không coi đó là trường hợp không thể xuất hiện.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readText(Path file) throws IOException {
    try (var reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        StringBuilder text = new StringBuilder();
        String line;
        while ((line = reader.readLine()) != null) {
            text.append(line).append('\n');
        }
        return text.toString();
    }
}
~~~

Ví dụ đóng reader trước khi phương thức trả kết quả. Với tệp lớn, nên xử lý theo dòng hoặc khối thay vì ghép toàn bộ nội dung vào một chuỗi; điểm quan trọng ở đây là thời gian sống của handle được giới hạn trong phạm vi tài nguyên.

## 7. Di chuyển nguyên tử và thay thế bản ghi

Ghi trực tiếp lên tệp hiện có có nguy cơ để lại nội dung dở dang nếu tiến trình dừng giữa lúc ghi. Một cách phổ biến là ghi phiên bản mới vào tệp tạm cùng thư mục, đồng bộ nội dung tệp tạm rồi di chuyển nó sang tên chính.

Tệp tạm nên nằm cùng thư mục với tệp đích vì thao tác nguyên tử thường yêu cầu hai đường dẫn thuộc cùng hệ thống tệp. Không nên mặc định java.io.tmpdir nằm trên cùng volume với thư mục dữ liệu; thư mục tạm hệ thống có thể ở một ổ hoặc mount khác.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeTempFile(Path temp, String content) throws IOException {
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
}

static void moveAtomically(Path temp, Path target) throws IOException {
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

Đây là phần cốt lõi của quy trình, giả định tệp tạm đã được tạo an toàn trong thư mục đích. Khi dùng ATOMIC_MOVE, cần hiểu các giới hạn của API:

- Provider có thể ném AtomicMoveNotSupportedException nếu không hỗ trợ thao tác nguyên tử.
- Di chuyển qua hai hệ thống tệp khác nhau thường không thể thực hiện nguyên tử.
- Khi có ATOMIC_MOVE, các tùy chọn khác như REPLACE_EXISTING bị bỏ qua theo hợp đồng API; nếu đích đã tồn tại, hành vi thay thế hay thất bại phụ thuộc implementation.
- Không nên cho rằng ATOMIC_MOVE đồng nghĩa dữ liệu đã bền vững sau khi mất điện.
- Hành vi trên hệ thống tệp mạng hoặc volume đặc biệt cần được kiểm thử riêng.

Nếu ứng dụng cần thay thế một tệp đích đã tồn tại, hãy xác định chính sách rõ ràng cho từng provider. Có thể dùng tên phiên bản bất biến rồi cập nhật một manifest hoặc con trỏ nhỏ theo một quy trình đã kiểm thử. Nếu provider không thể đáp ứng tính nguyên tử bắt buộc, ứng dụng nên báo lỗi và giữ lại bản cũ thay vì âm thầm chuyển sang cách ghi có rủi ro cao hơn.

## 8. Khóa tệp và phối hợp giữa các tiến trình

Java cung cấp FileChannel.lock() và tryLock() để lấy khóa trên một vùng của tệp. Tuy nhiên, mức độ cưỡng chế khóa phụ thuộc hệ điều hành và hệ thống tệp. Có môi trường dùng khóa mang tính hợp tác, có môi trường áp dụng cách xử lý khác; một chương trình không tuân theo quy ước vẫn có thể ghi dữ liệu.

Một cách tổ chức thường dùng là giữ một tệp khóa ổn định cạnh mỗi bản ghi:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withRecordLock(Path dataFile, IoAction action)
        throws IOException {
    Path lockFile = dataFile.resolveSibling(
        dataFile.getFileName().toString() + ".lock"
    );

    try (FileChannel channel = FileChannel.open(
             lockFile,
             StandardOpenOption.CREATE,
             StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
~~~

Ví dụ trên minh họa phạm vi khóa; phần đọc, kiểm tra, sửa và ghi bản ghi phải nằm bên trong action. Trong ứng dụng thực tế, cần quyết định rõ khóa theo từng bản ghi hay khóa toàn bộ kho dữ liệu.

Các giới hạn cần nhớ:

- Mọi tiến trình cập nhật cùng bản ghi phải dùng đúng một tệp khóa và cùng quy ước.
- Không xóa tệp khóa sau mỗi lần sử dụng. Xóa rồi tạo lại có thể khiến hai tiến trình giữ khóa trên hai đối tượng tệp khác nhau.
- Khóa tệp không thay thế đồng bộ thread trong cùng JVM; hai thread có thể gặp OverlappingFileLockException khi yêu cầu vùng khóa chồng lấn.
- Đóng channel sẽ giải phóng các khóa gắn với channel đó.
- Trên NFS, SMB hoặc hệ thống tệp phân tán, cần kiểm thử hành vi khóa, mất kết nối và khôi phục; không suy ra từ kết quả trên ổ cục bộ.

Nếu không thể bảo đảm tất cả writer tuân thủ khóa, hãy dùng một tiến trình dịch vụ duy nhất làm chủ dữ liệu hoặc chuyển sang hệ quản trị có cơ chế giao dịch phù hợp.

## 9. force, fsync và giới hạn của độ bền

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của hệ điều hành và thiết bị lưu trữ. Theo hợp đồng Java, bảo đảm mạnh nhất áp dụng khi tệp nằm trên thiết bị lưu trữ cục bộ; với thiết bị từ xa, không có cùng mức bảo đảm. Đây là một phần quan trọng của quy trình ghi bền vững, nhưng không phải lời hứa độc lập với phần cứng rằng mọi dữ liệu chắc chắn sống sót sau mọi kiểu mất điện.

Cần phân biệt ba việc:

- **Ghi vào channel:** dữ liệu được chuyển từ bộ nhớ ứng dụng qua các lớp đệm của hệ điều hành.
- **Force nội dung tệp:** yêu cầu đẩy cập nhật nội dung và, khi truyền true, cả metadata của tệp xuống thiết bị lưu trữ.
- **Độ bền của thao tác đổi tên:** tên tệp và mục thư mục cũng là metadata. Việc đồng bộ tệp tạm không tự động bảo đảm mục thư mục sau khi đổi tên đã bền vững trên mọi nền tảng.

Một số hệ thống POSIX có thao tác đồng bộ thư mục để tăng độ bền của thay đổi tên. Java NIO không cung cấp một cách đồng bộ directory hoạt động đồng nhất trên mọi provider và hệ điều hành; mở channel trên thư mục có thể không được hỗ trợ. Nếu yêu cầu phục hồi sau mất điện ở mức nghiêm ngặt, phải xác định nền tảng và hệ thống tệp được hỗ trợ, sau đó kiểm thử quy trình trên đúng thiết bị và xem xét giải pháp nền tảng chuyên biệt.

Không nên tuyên bố rằng force(true) đảm bảo chống mất điện trong mọi trường hợp. Cache của thiết bị, bộ điều khiển lưu trữ, cấu hình mount và cách hệ thống tệp triển khai đồng bộ đều ảnh hưởng kết quả.

## 10. Timestamp, thứ tự liệt kê và theo dõi thay đổi

Thời gian sửa đổi của tệp không có độ phân giải giống nhau trên mọi hệ thống tệp. Một số hệ thống lưu timestamp với độ phân giải cao, số khác làm tròn hoặc cập nhật theo bước thời gian lớn hơn. Vì vậy, hai lần ghi liên tiếp có thể có timestamp bằng nhau.

Không dùng lastModifiedTime() làm số phiên bản, khóa đồng bộ hoặc bằng chứng duy nhất để kết luận dữ liệu đã thay đổi. Hãy lưu version counter, sequence number hoặc checksum trong bản ghi nếu ứng dụng cần phát hiện thay đổi.

Thứ tự trả về từ Files.list() hoặc Files.walk() không được bảo đảm là thứ tự tên, thời gian hay thứ tự tạo. Nếu nghiệp vụ cần thứ tự xác định, hãy sắp xếp rõ ràng sau khi liệt kê.

WatchService giúp nhận thông báo về thay đổi trong thư mục, nhưng cách triển khai có thể khác theo provider. Sự kiện có thể được gộp, bị trễ hoặc tràn hàng đợi; ứng dụng phải xử lý OVERFLOW bằng cách quét lại thư mục và đối chiếu trạng thái. Dùng watcher để giảm độ trễ phát hiện thay đổi, không dùng nó thay cho nhật ký giao dịch bền vững.

## 11. Dung lượng, quota và hệ thống tệp mạng

Một lần kiểm tra dung lượng trước khi ghi không bảo đảm lần ghi sau sẽ thành công. Tiến trình khác có thể tiêu thụ dung lượng, quota người dùng có thể bị chạm ngưỡng hoặc hệ thống tệp có thể chuyển sang chỉ đọc.

FileStore cho phép lấy thông tin về nơi lưu trữ:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void logStore(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);

    System.out.println("Name: " + store.name());
    System.out.println("Type: " + store.type());
    System.out.println("Usable bytes: " + store.getUsableSpace());
    System.out.println("Total bytes: " + store.getTotalSpace());
}
~~~

Thông tin này hữu ích cho chẩn đoán và giám sát, nhưng dung lượng khả dụng chỉ là ảnh chụp tại thời điểm gọi. Luôn xử lý lỗi IOException khi ghi, kể cả khi trước đó dung lượng có vẻ đủ.

Với lưu trữ qua mạng, còn có thể gặp mất kết nối, độ trễ, cache phía client, lỗi mount và khác biệt trong cách thực thi khóa hoặc đổi tên. Không giả định rằng một thao tác thành công trên ext4 hoặc NTFS cục bộ sẽ có cùng ngữ nghĩa trên NFS hay SMB. Nếu sản phẩm hỗ trợ network share, hãy ghi rõ cấu hình nào được hỗ trợ và chạy kiểm thử tích hợp trên đúng giao thức, phiên bản server và client.

## 12. Kiểm tra khả năng của FileStore và provider khi chạy

Java cho phép kiểm tra một số đặc tính tại thời điểm chạy thay vì suy luận chỉ từ tên hệ điều hành:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectStorage(Path directory) throws IOException {
    FileStore store = Files.getFileStore(directory);

    System.out.println("File store: " + store.name());
    System.out.println("Type: " + store.type());
    System.out.println("POSIX view: "
        + store.supportsFileAttributeView("posix"));
    System.out.println("ACL view: "
        + store.supportsFileAttributeView("acl"));
    System.out.println("Basic view: "
        + store.supportsFileAttributeView("basic"));
}
~~~

Kết quả giúp ứng dụng chọn nhánh xử lý phù hợp, ví dụ chỉ đặt POSIX permissions khi view đó có hỗ trợ. Tuy nhiên, FileStore không phải phép thử đầy đủ cho mọi đặc tính như phân biệt hoa/thường, độ bền sau mất điện, hành vi khóa trên mạng hay khả năng thay thế nguyên tử. Những thuộc tính này cần kiểm thử chức năng trên volume đích.

Có thể ghi lại thông tin hệ thống tệp trong log khởi động để hỗ trợ điều tra sự cố. Tránh ghi thông tin nhạy cảm như đường dẫn chứa tên tài khoản hoặc dữ liệu khách hàng vào log công khai.

## 13. Ma trận kiểm thử trước khi triển khai

Nên chạy cùng một bộ kiểm thử vòng đời trên từng môi trường mà sản phẩm tuyên bố hỗ trợ. Có thể tổ chức ma trận như sau:

| Nhóm kiểm tra | Kịch bản | Kết quả cần xác nhận |
|---|---|---|
| Đường dẫn | Đường dẫn tương đối, tuyệt đối, thư mục làm việc khác nhau | Dữ liệu luôn nằm dưới thư mục gốc đã cấu hình |
| Tên tệp | Hoa/thường, dấu cách cuối, ký tự đặc biệt, Unicode, tên dài | Tên được từ chối hoặc ánh xạ nhất quán, không ghi đè bản ghi khác |
| Quyền | Không có quyền đọc, ghi, tạo hoặc xóa | Ứng dụng báo lỗi rõ ràng và không tuyên bố thao tác thành công |
| Symbolic link | Đường dẫn bản ghi là liên kết hoặc thư mục cha bị thay bằng liên kết | Ứng dụng tuân thủ chính sách cho phép hoặc từ chối liên kết |
| Handle đang mở | Một reader giữ tệp trong khi writer thay thế hoặc xóa | Hành vi được kiểm soát và lỗi được xử lý |
| Atomic move | Tệp tạm cùng thư mục, khác volume, đích đã tồn tại | Biết trường hợp hỗ trợ, trường hợp thất bại và chính sách thay thế |
| Khóa | Hai tiến trình cùng cập nhật một bản ghi | Không mất cập nhật khi cả hai tuân thủ giao thức khóa |
| Sự cố | Dừng tiến trình ở các bước ghi tạm, force và move | Khi khởi động lại, phát hiện và phục hồi trạng thái theo chính sách |
| Dung lượng | Hết dung lượng hoặc chạm quota trong lúc ghi | Tệp chính cũ vẫn được bảo toàn theo thiết kế; lỗi được ghi nhận |
| Mạng | Ngắt kết nối share trong lúc đọc, ghi và khóa | Ứng dụng báo lỗi, không nhầm trạng thái chưa xác định với thành công |
| Timestamp | Ghi nhiều lần trong khoảng thời gian ngắn | Logic phiên bản không phụ thuộc độ phân giải timestamp |
| Watcher | Nhiều thay đổi nhanh và hàng đợi tràn | Ứng dụng quét lại để đồng bộ trạng thái |

Không phải mọi sản phẩm đều cần hỗ trợ mọi loại volume. Hãy xác định ma trận nền tảng được hỗ trợ, ví dụ Windows với NTFS cục bộ, Linux với ext4 hoặc XFS, macOS với APFS. Nếu hỗ trợ thêm ổ di động hoặc network share, bổ sung chúng thành môi trường kiểm thử riêng.

## 14. Quy trình thiết kế có tính di động

Khi thiết kế một kho dữ liệu dạng tệp, có thể đi theo trình tự sau:

1. **Xác định môi trường hỗ trợ:** hệ điều hành, phiên bản Java, hệ thống tệp, ổ cục bộ hay mạng, tài khoản chạy ứng dụng.
2. **Chọn cấu trúc tên:** dùng mã định danh an toàn, tên ngắn, không phụ thuộc chữ hoa/thường và không lấy tên hiển thị làm tên tệp.
3. **Chọn thư mục gốc:** cấu hình rõ ràng, tạo thư mục cha bằng Files.createDirectories, kiểm soát quyền truy cập.
4. **Quy định định dạng:** charset, version, trường bắt buộc, checksum và cách nâng cấp dữ liệu cũ.
5. **Thiết kế ghi:** dùng CREATE_NEW cho bản ghi mới; với cập nhật, dùng tệp tạm cùng thư mục, force và chính sách ATOMIC_MOVE rõ ràng.
6. **Thiết kế đồng bộ:** xác định phạm vi khóa, tệp khóa ổn định và quy ước bắt buộc cho mọi tiến trình ghi.
7. **Thiết kế phục hồi:** quyết định cách xử lý tệp tạm còn sót, bản ghi hỏng, bản sao lưu và trạng thái sau lỗi không xác định.
8. **Kiểm thử trên volume thật:** xác nhận quyền, rename, lock, timestamp, dung lượng và hành vi khi mất kết nối.

Một ứng dụng Java có tính di động tốt khi nó dựa vào hợp đồng của API, kiểm tra khả năng của provider, giới hạn các giả định về hệ thống tệp và có kiểm thử cho từng môi trường hỗ trợ. Điều này giúp dữ liệu được bảo vệ tốt hơn khi ứng dụng chuyển từ máy phát triển sang máy chủ hoặc sang một hệ thống tệp khác.

