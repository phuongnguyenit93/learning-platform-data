# Xử lý trường hợp di chuyển qua hai hệ thống tệp

Di chuyển một tệp giữa hai thư mục trên cùng hệ thống tệp thường có thể được thực hiện bằng thao tác đổi tên (*rename*). Khi nguồn và đích nằm trên hai hệ thống tệp hoặc hai volume khác nhau, thao tác đổi tên nguyên tử thường không khả thi. Ứng dụng phải sao chép byte sang hệ thống tệp đích, xác minh bản sao, công bố tệp mới rồi mới xóa nguồn. Quy trình này gồm nhiều bước và không phải một giao dịch nguyên tử trên cả hai nơi.

Đây là tình huống thường gặp khi chuyển dữ liệu từ ổ tạm sang ổ lưu trữ lâu dài, di chuyển tệp tải lên sang kho chính, chuyển dữ liệu giữa các mount point hoặc triển khai backup/restore trên volume khác. Nếu ứng dụng coi `Files.move()` luôn là một rename nguyên tử, nó có thể để lại tệp dở dang, mất nguồn hoặc báo lỗi trong khi đích đã được tạo.

Điểm quan trọng là phải xác định rõ trạng thái nào được xem là thành công. Với di chuyển qua hai hệ thống tệp, một quy trình an toàn thường theo thứ tự: tạo tệp tạm ở đích, sao chép đầy đủ, đồng bộ, xác minh, công bố nguyên tử trong hệ thống tệp đích, sau đó mới xóa nguồn. Nếu ứng dụng dừng giữa chừng, nó phải có thể nhận diện và tiếp tục hoặc dọn dẹp trạng thái còn dang dở.

## Vì sao rename nguyên tử không hoạt động giữa hai hệ thống tệp?

Hệ thống tệp quản lý tên, metadata và vùng dữ liệu theo cách riêng. Một thao tác rename trong cùng hệ thống tệp thường chỉ cần thay đổi metadata liên kết tên với đối tượng dữ liệu. Vì không phải sao chép toàn bộ nội dung, hệ thống tệp có thể cung cấp thao tác đổi tên nguyên tử: người đọc thấy tên cũ hoặc tên mới, không thấy một nửa tên.

Khi nguồn và đích nằm trên hai hệ thống tệp khác nhau, chúng có thể có không gian inode, bảng cấp phát, volume hoặc giao thức lưu trữ riêng. Hệ thống tệp đích không thể chỉ đổi một mục tên để nhận quyền sở hữu dữ liệu đang nằm trên volume nguồn. Nội dung phải được sao chép sang vùng lưu trữ đích trước.

Ví dụ:

```text
Volume A (source)                 Volume B (destination)
-----------------                 ----------------------
uploads/report.bin                archive/report.bin
        |                                  ^
        |                                  |
        +------ không thể rename nguyên tử-+
                 qua hai file system
```

Ngay cả khi hai đường dẫn có cùng máy chủ hoặc cùng ổ đĩa vật lý, chúng vẫn có thể thuộc hai `FileStore` khác nhau do mount point, volume, phân vùng hoặc provider. Ngược lại, hai thư mục khác nhau có thể nằm trên cùng một hệ thống tệp và hỗ trợ rename nguyên tử.

## `Files.move()` thực hiện điều gì?

`Files.move(source, target, options...)` là API chuẩn để di chuyển hoặc đổi tên một mục. Hành vi phụ thuộc provider, tùy chọn và quan hệ giữa nguồn với đích.

| Cách gọi | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| `Files.move(source, target)` | Yêu cầu di chuyển theo khả năng của provider | Nếu không thể đổi tên trực tiếp, provider có thể thực hiện copy rồi delete; thao tác khi đó không nguyên tử |
| `Files.move(source, target, ATOMIC_MOVE)` | Yêu cầu di chuyển nguyên tử | Nếu không thể thực hiện nguyên tử, thường nhận `AtomicMoveNotSupportedException`; không có fallback copy/delete tự động theo yêu cầu nguyên tử |
| `Files.move(source, target, REPLACE_EXISTING)` | Cho phép thay thế đích đã tồn tại theo semantics của provider | Không làm cho thao tác trở thành nguyên tử |
| `Files.move(source, target, ATOMIC_MOVE, REPLACE_EXISTING)` | Yêu cầu atomic move và đồng thời truyền tùy chọn thay thế | Khi dùng `ATOMIC_MOVE`, hành vi nếu đích đã tồn tại là phụ thuộc triển khai; không giả định mọi provider đều áp dụng `REPLACE_EXISTING` giống nhau |

Nếu nguồn và đích thuộc hai provider khác nhau, hợp đồng của `Files.move()` cho phép provider thực hiện copy và delete. Nếu cùng provider nhưng khác `FileStore`, thao tác đổi tên có thể thất bại do khác thiết bị hoặc provider có thể dùng cơ chế sao chép. Chi tiết cụ thể không giống nhau trên mọi nền tảng.

Khi yêu cầu `ATOMIC_MOVE`, ứng dụng phải sẵn sàng xử lý `AtomicMoveNotSupportedException`. Không được bắt mọi `IOException` rồi coi đó là dấu hiệu khác hệ thống tệp; lỗi cũng có thể do thiếu quyền, nguồn không tồn tại, đích không hợp lệ, hết dung lượng hoặc lỗi thiết bị. Chỉ fallback khi đã xác định nguyên nhân và chính sách cho phép.

### Giới hạn của atomic move

Atomic move chỉ bảo vệ thao tác công bố tên trong phạm vi provider và hệ thống tệp hỗ trợ. Nó không đồng bộ nội dung xuống thiết bị lưu trữ, không khóa writer, không tạo giao dịch giữa nhiều tệp và không bảo đảm metadata thư mục đã bền vững sau mất điện.

Với `ATOMIC_MOVE`, các tùy chọn khác có thể bị bỏ qua theo hợp đồng API. Nếu đích đã tồn tại, provider được quyền thay thế hoặc thất bại theo cách triển khai. Khi cần công bố một phiên bản mới mà không ghi đè nhầm dữ liệu, nên dùng tên generation duy nhất hoặc một giao thức khóa và manifest có quy tắc rõ ràng.

## Vì sao không nên copy thẳng vào tên đích?

Một cách làm dễ viết nhưng nguy hiểm là:

```java
Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING);
Files.delete(source);
```

Nếu người đọc mở `target` trong khi copy đang diễn ra, họ có thể nhìn thấy tệp mới chỉ được ghi một phần. Nếu tiến trình dừng giữa lúc copy, tên đích có thể tồn tại với nội dung không hoàn chỉnh. Nếu ứng dụng xóa nguồn trước khi xác minh đích, dữ liệu có thể mất.

Quy trình an toàn hơn dùng tệp tạm nằm ngay trong thư mục đích:

```text
1. source trên FileStore A vẫn còn nguyên
2. tạo destination/.move-123.part trên FileStore B
3. copy source -> .move-123.part
4. force và xác minh .move-123.part
5. atomic move .move-123.part -> destination/final-name
6. xóa source trên FileStore A
```

Tệp tạm và tên công bố cuối cùng nằm cùng thư mục đích nên bước công bố có thể dùng atomic move nếu hệ thống tệp đích hỗ trợ. Bản sao chưa hoàn chỉnh không xuất hiện dưới tên mà người đọc chính thức sử dụng.

## Quy trình copy, verify, publish, delete

Một quy trình di chuyển qua hai hệ thống tệp nên có các giai đoạn riêng.

### 1. Chuẩn bị và xác định chính sách

Trước khi copy, xác định:

- Nguồn là tệp thông thường, symbolic link, thư mục hay loại mục khác.
- Có cho phép writer sửa nguồn trong khi copy không.
- Đích có tên duy nhất hay có thể đã tồn tại.
- Có cần giữ thời gian, quyền, owner, ACL, extended attributes hoặc metadata khác không.
- Checksum nào được dùng để xác minh bản sao.
- Khi ứng dụng dừng ở mỗi bước, trạng thái sẽ được nhận diện và phục hồi ra sao.

Nguồn phải ổn định trong suốt quá trình copy. Cách đơn giản là khóa writer theo giao thức ứng dụng hoặc chuyển nguồn sang trạng thái bất biến trước khi copy. Nếu nguồn vẫn có thể bị sửa, kích thước và checksum của bản sao có thể phản ánh một trạng thái trộn giữa nhiều thời điểm.

### 2. Tạo tệp tạm trong hệ thống tệp đích

Tệp tạm phải nằm trên cùng hệ thống tệp với tên đích cuối. Cách này tăng khả năng bước công bố bằng rename nguyên tử. Tạo tên tạm bằng `Files.createTempFile()` để tránh đụng tên với tiến trình khác.

Không đặt tệp tạm trong thư mục hệ thống tệp nguồn rồi mới move sang đích. Nếu hai bên khác `FileStore`, bước cuối vẫn phải copy lần nữa hoặc thất bại khi yêu cầu atomic move.

### 3. Sao chép đầy đủ

Có thể dùng `Files.copy()` cho trường hợp đơn giản hoặc `FileChannel` khi cần kiểm soát luồng byte, checksum và đồng bộ. Không giả định một lần gọi `FileChannel.read()` hoặc `write()` sẽ xử lý hết buffer; phải lặp cho đến khi hoàn tất.

Nếu dùng `Files.copy()`, các tùy chọn như `COPY_ATTRIBUTES` và `NOFOLLOW_LINKS` ảnh hưởng đến metadata và symbolic link. Mặc định, copy có thể theo symbolic link và sao chép nội dung đích; nếu cần giữ chính link, phải chọn `NOFOLLOW_LINKS` và xác minh provider hỗ trợ hành vi đó.

### 4. Đồng bộ dữ liệu tệp tạm

Sau khi copy, dùng `FileChannel.force(true)` nếu yêu cầu độ bền đòi hỏi nội dung và metadata tệp được yêu cầu đẩy xuống thiết bị lưu trữ. `force(true)` không làm cho việc copy trở thành nguyên tử và không tự đồng bộ metadata của thư mục chứa tên tệp.

Mức bảo đảm sau mất điện phụ thuộc hệ điều hành, thiết bị, controller và hệ thống tệp. Nếu cần bảo đảm tên sau rename tồn tại sau crash/power loss, có thể cần đồng bộ thư mục bằng cơ chế riêng của nền tảng; Java NIO không cung cấp cách di động để bảo đảm điều đó trên mọi provider.

### 5. Xác minh bản sao

Trước khi công bố, kiểm tra ít nhất:

- Kích thước bản sao bằng kích thước nguồn đã chốt.
- Checksum bản sao bằng checksum nguồn.
- Header, magic, version và cấu trúc bản ghi hợp lệ nếu định dạng có header.
- ID hoặc khóa nghiệp vụ bên trong tệp đúng với đối tượng cần chuyển.
- Metadata cần thiết đã được áp dụng theo chính sách.

CRC32 phù hợp phát hiện lỗi truyền hoặc lưu trữ ngẫu nhiên; SHA-256 giúp so sánh nội dung với xác suất va chạm rất thấp. Nếu cần xác thực chống sửa đổi có chủ đích, dùng HMAC hoặc chữ ký số với khóa được bảo vệ. Checksum không thay thế khóa writer: nó chỉ xác minh byte đã đọc ở thời điểm tính toán.

### 6. Công bố trong hệ thống tệp đích

Khi tệp tạm đã hoàn chỉnh, dùng `Files.move(temp, target, ATOMIC_MOVE)` để đổi tên bên trong hệ thống tệp đích. Nếu provider không hỗ trợ atomic move, không tự động copy thẳng vào tên cuối rồi coi đó là tương đương. Hãy dừng và chọn fallback đã được thiết kế rõ.

Để tránh xung đột tên, có thể dùng tên generation duy nhất hoặc khóa điều phối việc công bố. Không dựa vào `Files.exists(target)` rồi mới move như một bảo đảm không ghi đè: giữa kiểm tra và move có thể có tiến trình khác tạo tên đó, và semantics đích đã tồn tại khi dùng `ATOMIC_MOVE` phụ thuộc provider.

### 7. Xóa nguồn sau khi đích đã công bố

Chỉ xóa nguồn sau khi đích đã được công bố và xác minh. Nếu xóa nguồn thất bại, trạng thái đúng là **đích đã có, nguồn vẫn còn**. Đây không phải lý do để xóa đích; ứng dụng cần ghi nhận công việc dọn nguồn còn chờ và thử lại sau.

Sau bước này, di chuyển mới hoàn tất theo nghĩa cả hai điều kiện đều đúng: bản sao đích đã công bố và tên nguồn đã được gỡ bỏ. Nếu tiến trình dừng giữa hai điều kiện, phục hồi phải nhận ra trạng thái đích đã công bố để không copy hoặc ghi đè mù quáng.

## Ví dụ Java: copy sang tệp tạm, xác minh rồi công bố

Ví dụ sau minh họa di chuyển một tệp thông thường. Nguồn được giả định là ổn định trong toàn bộ quá trình; ứng dụng phải khóa writer hoặc dùng snapshot bất biến. Đích là một tên generation mới, chưa được tiến trình khác sử dụng.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32;

public final class CrossFileStoreMove {
    private CrossFileStoreMove() {}

    private static long crc32(Path path) throws IOException {
        CRC32 crc = new CRC32();
        try (var input = Files.newInputStream(path, LinkOption.NOFOLLOW_LINKS)) {
            byte[] buffer = new byte[64 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                crc.update(buffer, 0, count);
            }
        }
        return crc.getValue();
    }

    public static void moveAcrossFileStores(Path source, Path target)
            throws IOException {
        Path src = source.toAbsolutePath().normalize();
        Path dst = target.toAbsolutePath().normalize();
        Path destinationDirectory = dst.getParent();
        if (destinationDirectory == null) {
            throw new IOException("Đích phải có thư mục cha");
        }

        Files.createDirectories(destinationDirectory);

        if (Files.isSymbolicLink(src)
                || !Files.isRegularFile(src, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Ví dụ này chỉ hỗ trợ tệp thông thường");
        }

        long expectedSize = Files.size(src);
        long sourceChecksumBefore = crc32(src);
        Path temp = Files.createTempFile(
            destinationDirectory, ".move-", ".part");
        boolean published = false;

        try {
            long copied = 0;
            try (FileChannel input = FileChannel.open(
                        src, StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS);
                 FileChannel output = FileChannel.open(
                        temp, StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {

                ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
                int count;
                while ((count = input.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    copied += count;
                    buffer.flip();
                    while (buffer.hasRemaining()) {
                        output.write(buffer);
                    }
                    buffer.clear();
                }
                output.force(true);
            }

            if (copied != expectedSize || Files.size(src) != expectedSize) {
                throw new IOException("Nguồn thay đổi kích thước trong lúc copy");
            }

            long sourceChecksumAfter = crc32(src);
            long destinationChecksum = crc32(temp);
            if (sourceChecksumBefore != sourceChecksumAfter
                    || sourceChecksumBefore != destinationChecksum
                    || Files.size(temp) != expectedSize) {
                throw new IOException("Bản sao không khớp nguồn");
            }

            try {
                Files.move(temp, dst, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                throw new IOException(
                    "FileStore đích không hỗ trợ công bố nguyên tử", e);
            }
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }

        try {
            Files.delete(src);
        } catch (IOException cleanupFailure) {
            throw new IOException(
                "Đích đã được công bố; nguồn vẫn còn và cần dọn dẹp lại: " + src,
                cleanupFailure);
        }
    }
}
```

Đoạn mã dùng CRC32 để minh họa so sánh nội dung, không phải xác thực mật mã. Nó đọc nguồn trước và sau copy để phát hiện thay đổi thông thường, nhưng kiểm tra checksum không tạo khóa độc quyền và không chứng minh nguồn không bị sửa rồi khôi phục byte trong khoảng giữa. Trong hệ thống có writer đồng thời, phải khóa nguồn hoặc tạo snapshot bất biến.

`ATOMIC_MOVE` ở đây chỉ áp dụng cho bước đổi tên tệp tạm sang tên cuối trong thư mục đích. Nếu provider đích không hỗ trợ, phương thức giữ nguồn và báo lỗi; nó không công bố tệp cuối bằng một copy không nguyên tử. Tên đích nên là tên generation duy nhất hoặc được bảo vệ bằng giao thức khóa vì hành vi khi đích đã tồn tại là phụ thuộc provider.

Nếu `Files.delete(src)` thất bại sau khi công bố, phương thức báo rõ rằng đích đã có và nguồn vẫn còn. Caller cần lưu trạng thái công việc để thử lại bước xóa, không chạy lại toàn bộ quy trình theo cách có thể ghi đè đích.

## Cách đơn giản hơn với `Files.copy()`

Nếu không cần kiểm soát checksum trong lúc copy, có thể dùng `Files.copy()` để sao chép sang tệp tạm:

```java
Path temp = Files.createTempFile(destinationDirectory, ".copy-", ".part");
boolean published = false;
try {
    Files.copy(source, temp, StandardCopyOption.REPLACE_EXISTING,
               StandardCopyOption.COPY_ATTRIBUTES);

    // Mở temp bằng FileChannel và gọi force(true) nếu cần.
    verifyCopy(source, temp);
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}

// Chỉ xóa source sau khi target đã được công bố và xác minh.
```

`COPY_ATTRIBUTES` yêu cầu sao chép các thuộc tính tệp mà provider hỗ trợ; nó không bảo đảm mọi metadata đặc thù như ACL, owner, extended attributes hoặc alternate data streams được giữ nguyên trên mọi nền tảng. Nếu thuộc tính là một phần của yêu cầu nghiệp vụ, phải kiểm tra và áp dụng riêng.

`Files.copy()` không tự xóa nguồn. Đây là lợi thế khi muốn tách rõ giai đoạn copy và delete. Không truyền `REPLACE_EXISTING` nếu tệp tạm mới được tạo và không cần thay thế; nếu dùng tệp tạm đã tạo sẵn thì phải cho phép ghi đè chính tệp tạm đó. Không dùng tùy chọn này cho tên đích cuối nếu không có chính sách ghi đè rõ ràng.

## Phát hiện hai hệ thống tệp

`Files.getFileStore(path)` trả về `FileStore` chứa một mục hiện có. Với nguồn và thư mục cha đích đã tồn tại, có thể lấy thông tin để chẩn đoán:

```java
FileStore sourceStore = Files.getFileStore(source);
FileStore destinationStore = Files.getFileStore(destinationDirectory);

System.out.println(sourceStore.name() + " / " + sourceStore.type());
System.out.println(destinationStore.name() + " / " + destinationStore.type());
```

Thông tin `name()` và `type()` hữu ích cho log và chẩn đoán, nhưng không nên so sánh chuỗi tên hoặc loại để kết luận chắc chắn hai đường dẫn có thể atomic move. `FileStore.equals()` cũng phụ thuộc provider. Cách đáng tin cậy hơn là yêu cầu atomic move và xử lý `AtomicMoveNotSupportedException` theo chính sách.

`Files.getFileStore()` yêu cầu đường dẫn được chỉ định tồn tại. Vì vậy, hãy dùng thư mục cha đích đã tạo, không dùng một đường dẫn tệp đích chưa tồn tại để lấy `FileStore`.

## Metadata khi di chuyển qua hệ thống tệp

Copy dữ liệu không nhất thiết giữ nguyên mọi metadata. Mỗi hệ thống tệp có thể hỗ trợ tập thuộc tính khác nhau.

| Metadata | Khả năng khi copy qua FileStore khác | Cần lưu ý |
|---|---|---|
| Nội dung byte | Có thể sao chép đầy đủ | Phải kiểm tra kích thước và checksum |
| Thời gian sửa đổi | Có thể giữ với `COPY_ATTRIBUTES` | Độ chính xác timestamp có thể khác |
| Thời gian truy cập/tạo | Phụ thuộc provider | Có thể không được hỗ trợ hoặc không thể đặt lại |
| POSIX permissions | Phụ thuộc hệ thống tệp đích | Quyền nguồn có thể không hợp lệ trên đích |
| Owner/group | Phụ thuộc quyền và nền tảng | Tiến trình thường không có quyền đặt owner tùy ý |
| ACL | Phụ thuộc provider và mô hình bảo mật | Cần kiểm tra ACL sau khi copy |
| Extended attributes | Không được bảo đảm phổ quát | Có thể cần sao chép riêng |
| Hard link | Không thể giữ quan hệ hard link xuyên FileStore | Bản copy là một đối tượng mới |
| Symbolic link | Phải quyết định copy link hay nội dung đích | Đường dẫn đích có thể không còn hợp lệ ở vị trí mới |

Nếu metadata có ý nghĩa bảo mật hoặc nghiệp vụ, hãy xác định danh sách thuộc tính bắt buộc, kiểm tra sau copy và từ chối công bố nếu không đạt. Không mặc định `COPY_ATTRIBUTES` là bản sao đầy đủ mọi thuộc tính.

## Di chuyển symbolic link và thư mục

Trước khi di chuyển, phải xác định nguồn là loại mục nào. `Files.isRegularFile(source)` mặc định đi theo symbolic link; dùng `NOFOLLOW_LINKS` khi cần kiểm tra chính mục tên.

Với symbolic link, có hai chính sách khác nhau:

- **Di chuyển chính link:** giữ đường dẫn được lưu trong link. Sau khi chuyển sang thư mục khác, link tương đối có thể trỏ đến vị trí khác hoặc trở thành dangling.
- **Sao chép nội dung đích:** đi theo link rồi sao chép dữ liệu mà link trỏ đến. Kết quả là tệp thông thường, không còn là symbolic link.

Không tự động chọn một trong hai chính sách. Đặc tả backup hoặc migration cần nói rõ có giữ liên kết hay vật chất hóa nội dung.

Di chuyển thư mục qua hai FileStore phức tạp hơn tệp đơn. Cần duyệt cây, sao chép từng tệp và thư mục, xử lý symbolic link, quyền, tệp đang mở, thứ tự tạo thư mục, checksum và lỗi từng phần. Sau khi toàn bộ cây đích được xác minh, mới công bố một manifest hoặc đổi tên thư mục staging trong FileStore đích. Chỉ xóa cây nguồn sau khi trạng thái đích đã được xác nhận. Không giả định `Files.move()` có thể di chuyển một cây thư mục không rỗng qua hai hệ thống tệp một cách portable.

## Phục hồi khi tiến trình dừng giữa chừng

Di chuyển qua hai FileStore là một quy trình nhiều bước. Hãy xem nó như một state machine để xác định hành vi khi khởi động lại.

| Trạng thái quan sát được | Ý nghĩa | Hành động phục hồi |
|---|---|---|
| Chỉ có nguồn | Chưa copy hoặc chưa công bố đích | Có thể bắt đầu lại nếu nguồn hợp lệ và không có công việc khác |
| Nguồn và tệp `.part` | Copy chưa hoàn tất hoặc chưa publish | Xác minh owner/generation; xóa tệp tạm không hoàn chỉnh hoặc tiếp tục theo journal |
| Nguồn và đích cuối đã xác minh | Đích đã publish, xóa nguồn chưa hoàn tất | Giữ đích, thử lại bước xóa nguồn |
| Chỉ có đích cuối đã xác minh | Di chuyển đã hoàn tất, hoặc nguồn đã được dọn | Đánh dấu hoàn tất theo manifest |
| Đích cuối tồn tại nhưng checksum sai | Đích hỏng hoặc tên bị dùng sai | Cách ly và báo lỗi; không xóa nguồn |
| Nguồn và đích cùng tên logic nhưng nội dung khác | Xung đột hoặc hai writer cạnh tranh | Dừng và giải quyết theo generation/ID; không ghi đè mù quáng |

Một journal hoặc manifest có thể lưu `operationId`, đường dẫn nguồn, đường dẫn đích, checksum, kích thước, generation và trạng thái hiện tại. Cần ghi journal theo thứ tự bền vững phù hợp trước khi thực hiện bước không thể đảo ngược. Khi khởi động lại, ứng dụng đọc journal và kiểm tra trạng thái thực tế trên cả hai FileStore.

Không chỉ dựa vào tên `.part` để xóa tệp tạm. Tệp có thể thuộc một tiến trình đang chạy. Dùng tên có operation ID, metadata nhận diện và cơ chế lease/lock; chỉ dọn những operation đã hết hạn hoặc được xác nhận không còn owner.

### Vì sao không thể xóa nguồn ngay sau khi bắt đầu copy?

Nếu nguồn bị xóa trước khi đích được công bố và xác minh, lỗi hết dung lượng hoặc mất kết nối có thể khiến không còn bản dữ liệu hoàn chỉnh. Thứ tự copy trước, verify sau, publish rồi mới delete giữ lại ít nhất một bản hợp lệ trong phần lớn trạng thái có thể phục hồi.

Đổi lại, trong một khoảng thời gian hai bản cùng tồn tại. Hệ thống phải tránh đọc hai bản như hai đối tượng độc lập hoặc cho phép writer cập nhật một bản trong khi bản kia đã được công bố. Một ID/generation ổn định và manifest trạng thái giúp giải quyết điều đó.

## Đồng thời và idempotency

Hai worker có thể cùng yêu cầu di chuyển một nguồn đến cùng đích. Nếu không có điều phối, chúng có thể tạo hai tệp tạm, cùng công bố hoặc một worker xóa nguồn trong khi worker kia vẫn đang copy.

Các biện pháp cần thiết:

- Dùng `operationId` ổn định cho một yêu cầu di chuyển.
- Khóa theo ID bản ghi hoặc ghi một trạng thái `MOVING` trong metadata nghiệp vụ.
- Chỉ một worker được quyền công bố generation đích.
- Tên staging phải duy nhất và gắn với operation ID.
- Nếu đích đã tồn tại, xác minh generation/checksum/ID trước khi coi đó là kết quả của cùng operation.
- Xóa nguồn chỉ khi bản đích tương ứng đã được xác minh và không còn writer hợp lệ trên nguồn.
- Thiết kế thao tác retry có thể chạy lại mà không ghi đè một đích khác hoặc xóa nhầm nguồn mới.

`FileLock` có thể hỗ trợ phối hợp các tiến trình hợp tác, nhưng nó không tự khóa tên đường dẫn và không ngăn tiến trình không tuân thủ. Tệp khóa phải nằm trong thư mục tin cậy, có vòng đời ổn định và cùng một giao thức được mọi writer sử dụng.

## Các lỗi cần xử lý riêng

| Lỗi | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| `AtomicMoveNotSupportedException` | FileStore đích không hỗ trợ atomic rename | Giữ nguồn; dùng copy-to-temp rồi publish bằng cơ chế đích hỗ trợ, hoặc dừng nếu không thể bảo đảm |
| `FileSystemException` kiểu cross-device | Rename qua volume khác không được hỗ trợ | Xác định nguyên nhân; thực hiện quy trình copy/verify/publish/delete |
| `AccessDeniedException` | Quyền đọc nguồn, ghi đích hoặc xóa nguồn không đủ | Giữ dữ liệu; báo quyền cần thiết, không fallback mù quáng |
| `NoSuchFileException` | Nguồn bị xóa/đổi tên hoặc thư mục đích biến mất | Đọc lại journal và trạng thái thực tế; không giả định operation chưa chạy |
| `FileAlreadyExistsException` | Tên tạm hoặc đích bị chiếm | Dùng operation ID mới hoặc xác minh đích thuộc cùng operation |
| `FileSystemException` do hết dung lượng | Đích không còn chỗ | Giữ nguồn, dọn staging của operation không hợp lệ và thử lại sau |
| Lỗi xóa nguồn sau publish | Đích đã công bố nhưng nguồn vẫn còn | Ghi trạng thái cleanup pending; thử lại xóa, không xóa đích |
| Checksum không khớp | Copy dở, nguồn thay đổi hoặc lỗi lưu trữ | Không publish; giữ nguồn, cách ly staging và điều tra |

Không nên bắt `IOException` chung rồi chuyển sang `Files.copy()` bất kể nguyên nhân. Nếu nguồn không tồn tại hoặc quyền bị từ chối, copy cũng thất bại và có thể tạo trạng thái khó hiểu hơn. Phân loại lỗi, giữ nguồn và ghi lại trạng thái operation trước khi retry.

## Kiểm thử di chuyển qua hai FileStore

Kiểm thử trên hai thư mục cùng ổ đĩa không chứng minh quy trình cross-filesystem hoạt động. Cần tạo môi trường có hai FileStore/volume thực sự khác nhau, chẳng hạn volume riêng, mount point riêng hoặc môi trường thử nghiệm tương đương.

Các ca kiểm thử quan trọng:

1. Di chuyển tệp nhỏ, tệp lớn và tệp rỗng; xác minh kích thước và checksum.
2. Nguồn và đích cùng FileStore; xác minh đường đi atomic move.
3. Nguồn và đích khác FileStore; xác minh quy trình copy, publish và delete.
4. Từ chối atomic move; xác minh nguồn còn nguyên và tệp staging được dọn theo chính sách.
5. Hết dung lượng trong lúc copy; đích cuối không xuất hiện và nguồn vẫn còn.
6. Dừng tiến trình sau copy, sau force, sau publish và trước khi delete; xác minh phục hồi theo từng trạng thái.
7. Nguồn bị thay đổi trong lúc copy; xác minh checksum/lock phát hiện hoặc giao thức snapshot ngăn thay đổi.
8. Đích đã tồn tại với cùng checksum và với checksum khác; xác minh idempotency và xử lý xung đột.
9. Không đủ quyền xóa nguồn; xác minh đích vẫn được giữ và cleanup pending được ghi nhận.
10. Tệp có symbolic link, hard link, ACL hoặc metadata đặc thù; xác minh chính sách bảo toàn rõ ràng.
11. Hai tiến trình cùng di chuyển một operation; chỉ một tiến trình được công bố và xóa nguồn.
12. Backup và restore sau một operation dở dang; xác minh journal/manifest đủ để tiếp tục an toàn.

Kiểm thử crash nên dừng tiến trình ở các điểm có thể quan sát được, không chỉ ném exception trong cùng một luồng. Mục tiêu là chứng minh sau khi khởi động lại, hệ thống không mất bản dữ liệu hợp lệ và không công bố bản sao chưa xác minh.

## Quy trình quyết định

Trước khi di chuyển, hãy xác định:

1. **Nguồn và đích có cùng FileStore không?** Nếu không chắc, thử yêu cầu atomic move và xử lý lỗi theo hợp đồng; `FileStore.name()`/`type()` chỉ hỗ trợ chẩn đoán.
2. **Có yêu cầu atomicity ở tên đích không?** Nếu có, staging phải nằm trên FileStore đích và bước publish cần atomic move trong FileStore đó.
3. **Nguồn có thể thay đổi trong lúc copy không?** Nếu có, cần khóa hoặc snapshot bất biến.
4. **Cần giữ metadata nào?** Quy định nội dung, timestamps, permissions, ACL, owner và symbolic link.
5. **Làm thế nào xác minh bản sao?** Dùng kích thước, checksum, header và khóa nghiệp vụ.
6. **Khi nào được xóa nguồn?** Chỉ sau khi đích đã được công bố và xác minh.
7. **Phục hồi ra sao nếu dừng giữa bước?** Dùng operation ID, journal/manifest và trạng thái idempotent.
8. **Đã thử trên hai FileStore thực tế chưa?** Kiểm tra quyền, dung lượng, atomic move, force và hành vi backup/restore.

## Kết luận

Di chuyển qua hai hệ thống tệp không thể được xem như một rename nguyên tử duy nhất. Hãy sao chép vào tệp tạm ngay trên FileStore đích, đồng bộ và xác minh nội dung, công bố bằng atomic move trong hệ thống tệp đích nếu được hỗ trợ, rồi mới xóa nguồn. Nếu copy, publish hoặc delete thất bại, giữ lại bản dữ liệu hợp lệ và ghi trạng thái để phục hồi. Quy trình cần xác định rõ metadata, symbolic link, khóa writer, idempotency và các điểm crash. Với cách tiếp cận copy–verify–publish–delete, ứng dụng có thể chuyển dữ liệu giữa volume khác nhau mà vẫn kiểm soát được trạng thái dở dang và tránh mất dữ liệu khi gặp lỗi.
