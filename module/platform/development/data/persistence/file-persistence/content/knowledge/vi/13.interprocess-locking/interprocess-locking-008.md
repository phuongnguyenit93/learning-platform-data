# Quản lý vòng đời khóa khi đóng kênh hoặc tiến trình kết thúc

Trong ứng dụng lưu dữ liệu bằng tệp, khóa liên tiến trình giúp nhiều tiến trình phối hợp khi cùng truy cập một kho dữ liệu. Java cung cấp **FileLock** thông qua **FileChannel** để một tiến trình yêu cầu khóa một vùng của tệp. Khóa có hiệu lực trong một khoảng thời gian xác định và gắn với kênh đã mở.

Vòng đời khóa cần được quản lý rõ ràng: mở kênh, lấy khóa, thực hiện vùng công việc được bảo vệ, hoàn tất hoặc xử lý lỗi, nhả khóa và đóng kênh. Nếu kênh bị đóng, các khóa do kênh đó giữ sẽ được giải phóng. Khi tiến trình kết thúc, hệ điều hành giải phóng các khóa của tiến trình; tệp dùng làm nơi khóa vẫn có thể tồn tại trên đĩa.

Điểm quan trọng là **khóa được giải phóng không có nghĩa giao dịch dữ liệu đã hoàn tất**. Nếu tiến trình dừng giữa lúc ghi, tệp đích vẫn có thể chứa dữ liệu dở dang. Khóa chỉ điều phối quyền truy cập; tính nguyên tử, độ bền, xác thực và phục hồi vẫn cần cơ chế riêng.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Quản lý vòng đời khóa là một phần của thiết kế khóa liên tiến trình nhằm tránh writer chồng lấn, tránh giữ khóa quá lâu và giúp tiến trình tiếp theo tiếp tục công việc an toàn sau khi tiến trình trước đóng kênh hoặc kết thúc bất thường.

## 1. FileLock đại diện cho điều gì?

**FileLock** là đối tượng đại diện cho khóa một vùng tệp được lấy thông qua FileChannel. Có hai dạng chính:

- **Exclusive lock:** chỉ một bên được cấp quyền khóa vùng đó theo cơ chế của hệ điều hành và provider.
- **Shared lock:** cho phép nhiều bên cùng giữ khóa đọc trên vùng đó nếu nền tảng hỗ trợ.

Một số phương thức chính:

| API | Ý nghĩa |
|---|---|
| FileChannel.lock() | Chờ để lấy khóa độc quyền trên toàn bộ tệp |
| FileChannel.lock(position, size, shared) | Chờ để lấy khóa trên vùng byte chỉ định |
| FileChannel.tryLock() | Thử lấy khóa độc quyền ngay; không chờ nếu vùng đang bị khóa |
| FileChannel.tryLock(position, size, shared) | Thử lấy khóa vùng byte mà không chờ |
| FileLock.release() | Nhả khóa |
| FileLock.isValid() | Kiểm tra đối tượng khóa còn hợp lệ hay không |
| FileLock.close() | Nhả khóa; FileLock hỗ trợ AutoCloseable |

Khóa có thể bảo vệ toàn bộ tệp hoặc chỉ một vùng byte. Ví dụ, nếu một tệp chứa nhiều bản ghi có offset cố định, ứng dụng có thể khóa vùng của một bản ghi. Tuy nhiên, cần tính toán vùng byte và tránh hai giao dịch khóa chồng lấn ngoài ý muốn.

Một lời gọi lock() có thể chờ lâu nếu tiến trình khác đang giữ khóa. tryLock() phù hợp khi ứng dụng muốn tự quyết định việc chờ, trả lỗi bận hoặc thử lại sau một khoảng thời gian.

## 2. Khóa gắn với kênh, không phải một cờ tồn tại lâu trong tệp

Một hiểu nhầm phổ biến là cho rằng tệp .lock tồn tại thì tài nguyên đang bị khóa. Thực tế, cơ chế FileLock được hệ điều hành quản lý. Tệp được dùng làm đối tượng khóa có thể vẫn nằm trên đĩa ngay cả khi không có tiến trình nào đang giữ khóa.

Ví dụ, ứng dụng tạo account-1001.lock lần đầu. Tiến trình A mở tệp này và lấy FileLock. Khi A nhả khóa hoặc kết thúc, tệp account-1001.lock vẫn còn. Tiến trình B có thể mở chính tệp đó và lấy khóa sau khi khóa của A đã được giải phóng.

~~~text
Tệp account-1001.lock vẫn tồn tại trên đĩa
             |
             +-- Tiến trình A giữ FileLock
             |       |
             |       +-- A release() hoặc đóng channel
             |               |
             |               v
             |          Khóa được giải phóng
             |
             +-- Tiến trình B lấy FileLock sau đó
~~~

Không nên xóa tệp khóa sau mỗi lần sử dụng. Trên các hệ thống cho phép xóa một tệp đang mở, tiến trình A có thể vẫn giữ khóa trên đối tượng tệp cũ trong khi tiến trình B tạo một tệp mới cùng tên và khóa đối tượng mới. Khi đó hai tiến trình có thể nghĩ rằng chúng đang khóa cùng tài nguyên nhưng thực tế khóa hai đối tượng tệp khác nhau.

Vì vậy, với giao thức khóa sidecar, hãy tạo tệp khóa ổn định và giữ tên của nó trong suốt vòng đời kho dữ liệu. Không truncate, rename hoặc xóa tệp khóa trong quy trình dọn dữ liệu thông thường.

## 3. Vòng đời cơ bản của một FileLock

Một quy trình khóa độc quyền thường gồm các bước:

1. Xác định đường dẫn khóa ổn định cho tài nguyên.
2. Mở FileChannel với quyền phù hợp.
3. Gọi lock() hoặc tryLock() để lấy FileLock.
4. Kiểm tra kết quả lấy khóa.
5. Thực hiện toàn bộ vùng công việc cần phối hợp.
6. Hoàn tất ghi, force và commit theo yêu cầu.
7. Nhả FileLock.
8. Đóng FileChannel.

Sơ đồ:

~~~text
Mở FileChannel
      |
      v
Yêu cầu FileLock
      |
      v
Đã lấy khóa?
  |          |
  | Có       | Chưa / lỗi
  v          v
Thực hiện    Chờ, trả bận hoặc xử lý lỗi
công việc
  |
  v
Hoàn tất hoặc xử lý lỗi
  |
  v
FileLock.release()
  |
  v
FileChannel.close()
~~~

Trong thực tế, dùng **try-with-resources** giúp đóng FileLock và FileChannel kể cả khi phần công việc phát sinh ngoại lệ. Tài nguyên được đóng theo thứ tự ngược với thứ tự khai báo, vì vậy FileLock được đóng trước rồi FileChannel mới đóng.

## 4. Dùng try-with-resources để tránh rò rỉ khóa

Ví dụ khóa độc quyền toàn bộ tệp sidecar:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderLock(Path lockPath) throws IOException {
    Path absoluteLock = lockPath.toAbsolutePath().normalize();
    Files.createDirectories(absoluteLock.getParent());

    try (FileChannel lockChannel = FileChannel.open(
                absoluteLock,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        // Đọc trạng thái, kiểm tra, ghi tệp tạm và commit tại đây.
        // FileLock vẫn được giữ trong toàn bộ vùng này.
    }
}
~~~

Tệp khóa được mở với CREATE và WRITE. Không dùng TRUNCATE_EXISTING vì nội dung tệp khóa không cần bị xóa mỗi lần lấy khóa. Trong nhiều thiết kế, tệp khóa thậm chí không cần chứa byte nào; điều quan trọng là các tiến trình cùng khóa đúng một đối tượng tệp ổn định.

Khi rời khỏi khối try:

1. lock.close() được gọi, tương đương nhả khóa.
2. lockChannel.close() được gọi.
3. Nếu phần thân khối ném ngoại lệ, tài nguyên vẫn được đóng.
4. Nếu thao tác đóng cũng lỗi, ngoại lệ đóng được lưu dưới dạng suppressed exception theo quy tắc try-with-resources.

Có thể gọi lock.release() tường minh khi muốn xác định rõ điểm nhả khóa trước khi channel đóng. Nếu dùng try-with-resources, không cần gọi release thêm lần nữa trừ khi có lý do về luồng điều khiển; đóng một FileLock đã được release là thao tác không còn hiệu lực.

Ví dụ nhả khóa nhưng vẫn giữ channel để tiếp tục một thao tác không cần khóa:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    FileLock lock = channel.lock();
    try {
        performProtectedWork();
    } finally {
        lock.release();
    }

    // Channel vẫn mở, nhưng vùng tệp không còn được khóa bởi lock này.
    performUnprotectedWork();
}
~~~

Phần việc sau release không còn được bảo vệ bởi FileLock. Chỉ đặt nó ở ngoài vùng khóa nếu không còn phụ thuộc vào trạng thái cần phối hợp với tiến trình khác.

## 5. Đóng FileChannel sẽ giải phóng các khóa liên quan

Một FileLock gắn với FileChannel đã dùng để lấy khóa. Theo hợp đồng Java, đóng channel giải phóng các khóa do channel đó giữ. Vì thế, đóng channel là một đường giải phóng quan trọng, kể cả khi mã chưa gọi FileLock.release() trực tiếp.

Ví dụ:

~~~java
FileChannel channel = FileChannel.open(
    lockPath,
    StandardOpenOption.CREATE,
    StandardOpenOption.WRITE
);

FileLock lock = channel.lock();

try {
    performCriticalWork();
} finally {
    channel.close();
}
~~~

Trong ví dụ này, đóng channel giải phóng khóa liên quan. Tuy nhiên, cách viết rõ ràng hơn vẫn là try-with-resources hoặc release khóa trong finally rồi đóng channel. Điều đó giúp người đọc thấy ranh giới sở hữu tài nguyên.

Không nên đóng một channel dùng chung trong khi một thread khác vẫn đang thực hiện thao tác được bảo vệ. Nếu thread A đóng channel do thread B sở hữu, thao tác của B có thể thất bại và khóa bị giải phóng sớm. Hãy để thành phần sở hữu channel quản lý vòng đời và không chia sẻ quyền đóng một cách tùy tiện.

Nếu một channel giữ nhiều FileLock trên các vùng không chồng lấn, đóng channel sẽ giải phóng các khóa liên quan đến channel đó. Do đó, một channel dùng chung cho nhiều giao dịch cần có quản lý vòng đời rất rõ ràng; đóng nó có thể ảnh hưởng tới mọi giao dịch đang dựa vào các khóa đó.

## 6. release() và close() khác nhau thế nào?

| Thao tác | Tác động |
|---|---|
| FileLock.release() | Nhả một khóa cụ thể, channel vẫn có thể tiếp tục mở và dùng cho I/O |
| FileLock.close() | Gọi cơ chế đóng của FileLock, tương đương release |
| FileChannel.close() | Đóng channel, giải phóng tài nguyên và các khóa do channel giữ |
| Kết thúc tiến trình | Hệ điều hành giải phóng các khóa của tiến trình khi tài nguyên được thu hồi |

Nếu cần tiếp tục dùng channel sau khi nhả khóa, gọi release() trên FileLock. Nếu không cần channel nữa, đóng cả FileLock và channel.

Không dùng FileLock.isValid() như một cơ chế đồng bộ thay thế. Phương thức này chỉ cho biết đối tượng khóa còn hợp lệ tại thời điểm kiểm tra; trạng thái có thể thay đổi ngay sau đó nếu channel đóng hoặc khóa bị giải phóng.

Một đối tượng FileLock đã mất hiệu lực không thể dùng để chứng minh tiến trình vẫn đang sở hữu quyền truy cập. Mọi thao tác quan trọng phải được thực hiện trong khoảng thời gian khóa thực sự còn được giữ.

## 7. Điều gì xảy ra khi tiến trình kết thúc bình thường?

Khi tiến trình Java kết thúc và hệ điều hành thu hồi các handle/file descriptor của tiến trình, các khóa do tiến trình giữ được giải phóng. Điều này áp dụng khi ứng dụng kết thúc bình thường sau khi đóng tài nguyên, và cũng là cơ chế thu hồi ở cấp hệ điều hành khi tiến trình không còn tồn tại.

Tuy nhiên, ứng dụng vẫn nên chủ động đóng tài nguyên:

- try-with-resources bảo đảm nhả khóa theo luồng điều khiển bình thường.
- Đóng channel giúp giải phóng handle sớm và rõ ràng.
- Chủ động đóng giúp tránh phụ thuộc vào thời điểm garbage collection hoặc shutdown.
- Các hook shutdown không nên là cơ chế duy nhất để nhả khóa vì chúng không chạy trong mọi kiểu kết thúc.

Không nên dựa vào finalize() hoặc Cleaner để quản lý khóa nghiệp vụ. Việc thu hồi tự động có thể diễn ra muộn và không bảo đảm đúng thời điểm. Khóa cần được nhả tại ranh giới giao dịch, bằng quản lý tài nguyên tường minh.

## 8. Điều gì xảy ra khi tiến trình bị kill hoặc crash?

Nếu tiến trình bị kill, JVM crash hoặc bị hệ điều hành kết thúc, hệ điều hành thu hồi tài nguyên của tiến trình và giải phóng khóa do tiến trình đó giữ. Các tiến trình khác sau đó có thể lấy khóa.

Khi máy khởi động lại sau sự cố, các khóa do kernel quản lý trước đó không còn tồn tại. Tệp sidecar vẫn có thể còn trên đĩa, nhưng sự tồn tại của nó không có nghĩa khóa đang được giữ.

Cần phân biệt hai trạng thái:

- **Khóa hệ điều hành:** trạng thái đang được kernel quản lý; được giải phóng khi tiến trình kết thúc hoặc tài nguyên liên quan được đóng.
- **Tệp khóa:** đối tượng tệp ổn định được các tiến trình dùng để yêu cầu cùng một khóa; có thể tồn tại lâu dài.

Một ứng dụng không nên thấy tệp .lock rồi kết luận tiến trình trước vẫn còn sống. Cũng không nên xóa tệp khóa chỉ vì PID ghi trong nội dung tệp không còn tồn tại. PID có thể được tái sử dụng, dữ liệu marker có thể cũ và thao tác xóa có thể làm mất điểm đồng bộ chung.

### 8.1. Tiến trình còn sống nhưng bị treo

Nếu tiến trình vẫn tồn tại nhưng bị deadlock, dừng ở breakpoint hoặc chờ một dịch vụ vô thời hạn, hệ điều hành vẫn xem tiến trình là chủ sở hữu tài nguyên. FileLock tiếp tục được giữ cho tới khi channel đóng hoặc tiến trình thực sự kết thúc. Việc một tiến trình khác hết thời gian chờ không làm khóa tự hết hạn.

Không xóa sidecar hoặc tự tạo một khóa mới để vượt qua tiến trình đang treo. Làm vậy có thể tạo hai writer cùng sửa một dữ liệu. Nếu hệ thống cần thu hồi quyền sở hữu khi tiến trình mất khả năng hoạt động, phải có cơ chế giám sát và fencing token hoặc một dịch vụ điều phối có thẩm quyền. FileLock tự nó không phải lease có thời hạn.

## 9. Khóa được giải phóng không có nghĩa dữ liệu đã rollback

Giả sử tiến trình A lấy khóa, cắt tệp chính, ghi được một phần payload rồi bị kill. Kernel giải phóng khóa khi A kết thúc. Tiến trình B có thể lấy khóa ngay sau đó, nhưng tệp chính vẫn có thể chứa dữ liệu dở dang.

~~~text
Tiến trình A
    |
    +-- Lấy khóa
    |
    +-- Mở tệp chính và cắt nội dung cũ
    |
    +-- Ghi một phần dữ liệu mới
    |
    +-- Crash
          |
          v
Hệ điều hành giải phóng FileLock
          |
          v
Tiến trình B lấy được khóa
          |
          v
Tệp chính vẫn có thể bị hỏng
~~~

FileLock chỉ ngăn các tiến trình tuân thủ giao thức cùng vào vùng công việc được bảo vệ. Nó không phải transaction manager và không tự hoàn tác các thao tác I/O đã thực hiện.

Để bảo vệ dữ liệu:

1. Ghi nội dung mới vào tệp tạm riêng.
2. Ghi đủ byte và kiểm tra lỗi.
3. Gọi force khi yêu cầu độ bền cần.
4. Đóng channel và xác minh nội dung tạm.
5. Công bố bằng thao tác move nguyên tử nếu provider hỗ trợ.
6. Giữ khóa sidecar xuyên suốt chuỗi read-modify-write và commit.
7. Khi khởi động, xác minh bản chính, generation và tệp staging trước khi tiếp tục.

Khóa và quy trình ghi an toàn giải quyết hai vấn đề khác nhau nhưng phải được phối hợp.

## 10. Vì sao nên khóa tệp sidecar ổn định?

Khi ứng dụng thay thế tệp dữ liệu bằng rename, đối tượng tệp tại đường dẫn đích có thể thay đổi. Khóa trực tiếp tệp dữ liệu có nguy cơ không còn đại diện cho cùng một đối tượng mà tiến trình khác mở sau khi rename.

Ví dụ:

~~~text
Trước rename:
account.dat  ---> đối tượng tệp A
Process A khóa account.dat (A)

Sau khi thay thế bằng rename:
account.dat  ---> đối tượng tệp B
Process A vẫn giữ khóa trên đối tượng A
Process B mở account.dat và có thể khóa đối tượng B
~~~

Hai tiến trình lúc này có thể giữ khóa trên hai đối tượng tệp khác nhau dù cùng dùng chuỗi đường dẫn account.dat.

Cách phổ biến là dùng sidecar lock file có tên ổn định:

~~~text
records/
  account-1001.dat
  account-1001.lock
~~~

Mọi tiến trình muốn đọc-sửa-ghi account-1001 phải lấy khóa trên account-1001.lock, sau đó mới đọc hoặc thay thế account-1001.dat. Tệp dữ liệu có thể được thay thế; tệp khóa phải giữ nguyên đối tượng và đường dẫn.

Không xóa, rename hoặc tạo lại sidecar lock file trong khi kho đang hoạt động. Nếu cần dọn thư mục, chỉ dọn các tệp dữ liệu và staging đã được xác định an toàn; giữ lại tệp khóa ổn định.

## 11. Dùng khóa sidecar trong toàn bộ giao dịch

Ví dụ dưới đây khóa một bản ghi trong suốt quá trình chuẩn bị và công bố tệp tạm. Nếu nội dung mới phụ thuộc dữ liệu hiện tại, hãy đọc bản ghi sau khi đã lấy khóa rồi mới biến đổi:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void updateRecord(Path root, String id, String newContent)
        throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();
    Files.createDirectories(absoluteRoot);

    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
    }

    Path lockPath = absoluteRoot.resolve("record-" + id + ".lock");
    Path target = absoluteRoot.resolve("record-" + id + ".dat");

    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        Path temp = Files.createTempFile(
            absoluteRoot, ".record-" + id + "-", ".tmp"
        );

        try {
            byte[] bytes = newContent.getBytes(StandardCharsets.UTF_8);

            try (FileChannel dataChannel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    dataChannel.write(buffer);
                }
                dataChannel.force(true);
            }

            // Có thể đọc lại, parse và xác minh checksum của temp tại đây.
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (IOException | RuntimeException ex) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                ex.addSuppressed(cleanupFailure);
            }
            throw ex;
        }
    }
}
~~~

Ví dụ minh họa vòng đời khóa sidecar. Trong ứng dụng thực tế:

- Phải xác thực ID trước khi ghép vào tên tệp.
- Cần đọc trạng thái hiện tại sau khi lấy khóa nếu nội dung mới phụ thuộc dữ liệu cũ.
- Cần xác minh tệp tạm trước khi công bố.
- Hành vi thay thế đích đã tồn tại khi dùng ATOMIC_MOVE phụ thuộc provider và phải kiểm thử trên filesystem triển khai.
- force(true) trên tệp tạm không tự đồng bộ metadata thư mục sau rename trên mọi nền tảng.
- Nếu move hoặc cleanup thất bại, cần ghi nhận trạng thái và phục hồi theo generation/transaction ID thay vì retry mù quáng.

Điểm quan trọng của ví dụ là FileLock được giữ cho tới khi thao tác công bố kết thúc hoặc phát sinh lỗi. Khi rời khối try, FileLock được đóng trước FileChannel khóa.

## 12. tryLock và xử lý khi khóa đang bận

tryLock() không chờ vô hạn. Nếu tiến trình khác đang giữ vùng khóa, phương thức có thể trả về null. Nếu một thread khác trong cùng JVM đã giữ vùng khóa chồng lấn, lời gọi có thể ném **OverlappingFileLockException**.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryUpdate(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock acquired = channel.tryLock();
        if (acquired == null) {
            return false;
        }

        try (FileLock lock = acquired) {
            performUpdate();
            return true;
        }
    }
}
~~~

Giá trị trả về false có nghĩa là chưa lấy được khóa vì vùng đó hiện không khả dụng theo kết quả của provider. Nó không phải bằng chứng dữ liệu bị hỏng.

Ứng dụng có thể:

- Trả lỗi tạm thời cho caller.
- Đưa yêu cầu vào hàng đợi.
- Thử lại sau một khoảng backoff có giới hạn.
- Ghi metric về thời gian chờ và tỷ lệ tranh chấp.

Không retry liên tục trong vòng lặp nóng. Cách đó tiêu thụ CPU, làm tăng áp lực lên filesystem và khiến các tiến trình khác khó lấy khóa hơn.

OverlappingFileLockException cần được xem là dấu hiệu phối hợp trong JVM chưa đúng hoặc cùng JVM đang cố lấy khóa chồng lấn. Không nên coi ngoại lệ này giống null; nó thường yêu cầu sửa giao thức khóa nội bộ.

## 13. FileLock và nhiều thread trong cùng JVM

FileLock được giữ thay mặt cho toàn bộ JVM, không phải một thread riêng lẻ. JVM duy trì thông tin về các khóa đang giữ. Khi một thread khác trong cùng JVM yêu cầu vùng khóa chồng lấn, lời gọi có thể ném OverlappingFileLockException thay vì chờ như một khóa thread thông thường.

Điều này có nghĩa FileLock không thay thế **ReentrantLock**, **synchronized** hoặc **ReentrantReadWriteLock**. Nếu ứng dụng có nhiều thread và nhiều process, thường cần hai lớp phối hợp:

1. Khóa trong JVM để điều phối thread và tránh các yêu cầu FileLock chồng lấn.
2. FileLock trên sidecar ổn định để phối hợp với các tiến trình khác.

Thứ tự lấy khóa phải thống nhất. Ví dụ, mọi đường đi đều lấy khóa trong JVM trước, sau đó mới lấy FileLock. Nếu một đường đi lấy FileLock trước rồi chờ khóa JVM trong khi đường khác làm ngược lại, có thể tạo deadlock.

Với nhiều reader trong cùng JVM, không thể mặc định mỗi reader đều lấy một shared FileLock chồng lấn. Cần một bộ quản lý khóa cấp tiến trình có đếm reader và giữ một shared OS lock chung, hoặc đơn giản hơn là serialize các lần lấy FileLock trong JVM. Thiết kế cho phép nhiều reader cục bộ cùng đọc trong khi vẫn có writer từ process khác cần được triển khai và kiểm thử cẩn thận.

## 14. Shared lock và exclusive lock

Một FileLock có thể là shared hoặc exclusive:

- Shared lock thường được dùng cho đọc.
- Exclusive lock thường được dùng cho ghi.
- Hệ điều hành/provider có thể không hỗ trợ shared lock và chuyển yêu cầu sang exclusive lock.
- Kênh dùng để lấy shared lock phải có quyền đọc phù hợp; exclusive lock cần quyền ghi phù hợp.

Ví dụ yêu cầu shared lock trên toàn bộ tệp:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {

    readConsistentSnapshot();
}
~~~

Nếu tệp khóa chưa tồn tại, mở READ sẽ thất bại; cần tạo tệp khóa ổn định trong bước khởi tạo hoặc dùng một kênh có quyền phù hợp để tạo trước. Không mở hoặc thay thế tệp khóa theo cách làm thay đổi đối tượng tệp giữa các lần sử dụng.

Shared lock không phải lúc nào cũng tạo được song song thực sự giữa các tiến trình. Hành vi còn phụ thuộc filesystem, provider và hỗ trợ của hệ điều hành. Nếu ứng dụng cần đảm bảo nhiều reader nhưng loại trừ writer, hãy kiểm thử trên đúng nền tảng triển khai.

Ngữ nghĩa khóa là tư vấn (advisory) hay bắt buộc (mandatory) phụ thuộc hệ điều hành và filesystem. Trên hệ thống dùng khóa tư vấn, tiến trình không tuân thủ giao thức vẫn có thể ghi tệp. Không giả định khóa sẽ cưỡng chế mọi chương trình truy cập; tất cả thành phần của ứng dụng cần dùng cùng quy ước khóa.

## 15. Interrupt khi đang chờ FileLock

Lời gọi FileChannel.lock() có thể chờ khi vùng tệp đang bị khóa. Nếu thread bị interrupt trong lúc chờ, Java có thể đóng channel và ném **FileLockInterruptionException**. Cờ interrupt của thread được giữ theo hợp đồng API.

Điều này khác với ReentrantLock.lockInterruptibly(): với FileChannel, việc ngắt thread đang chờ lấy khóa có thể làm channel bị đóng. Vì vậy, không dùng một channel dùng chung cho các yêu cầu độc lập nếu việc interrupt một yêu cầu có thể đóng channel mà các yêu cầu khác đang cần.

Nếu cần hủy thao tác đang chờ:

- Mỗi giao dịch nên sở hữu channel khóa riêng hoặc có quản lý sở hữu tương đương.
- Xử lý FileLockInterruptionException và các lỗi đóng channel.
- Không tiếp tục dùng channel đã bị đóng.
- Khôi phục cờ interrupt nếu tầng xử lý bắt InterruptedException và không truyền nó lên.
- Không nhầm việc hủy yêu cầu lấy khóa với rollback một giao dịch ghi đã bắt đầu.

Nếu thread bị interrupt sau khi đã lấy khóa và đang thực hiện I/O, việc interrupt không tự động rollback dữ liệu. Ứng dụng cần kiểm tra trạng thái giao dịch và hoàn tất hoặc phục hồi theo chính sách.

## 16. Đóng channel từ thread khác

Một channel có thể bị đóng bởi thread khác. Khi đó, các thao tác I/O đang chờ trên channel có thể thất bại; các FileLock gắn với channel cũng được giải phóng khi channel đóng.

Không nên dùng thao tác đóng channel như một cách thông thường để “cướp” khóa từ thread khác. Nếu thread A đang giữ khóa và thực hiện cập nhật, thread B đóng channel có thể làm A mất khóa giữa vùng critical section. Các tiến trình khác có thể lấy khóa trong khi A vẫn đang chạy phần logic còn lại nếu A chưa nhận ra lỗi.

Thiết kế tốt nên có một chủ sở hữu rõ ràng:

- Thread thực hiện giao dịch sở hữu channel khóa.
- Chỉ thread hoặc thành phần quản lý vòng đời được phép đóng channel.
- Yêu cầu hủy được truyền qua cờ hoặc cơ chế điều phối.
- Giao dịch kiểm tra hủy tại các ranh giới an toàn.
- Trước khi nhả khóa, trạng thái commit hoặc phục hồi phải được xác định.

Nếu cần đóng channel từ thread khác để hủy một thao tác đang block, phải xem đó là đường lỗi có kiểm soát, không phải quy trình giải phóng khóa thông thường.

## 17. FileLock không phải stale-lock marker

Một số hệ thống tự xây khóa bằng cách tạo tệp rỗng hoặc ghi PID vào tệp rồi xem sự tồn tại của tệp là đang khóa. Cách này khác với FileLock.

| Cơ chế | Khi tiến trình kết thúc | Trạng thái sau crash |
|---|---|---|
| FileLock do OS quản lý | Kernel thu hồi khóa khi tiến trình/handle kết thúc | Khóa không còn được giữ; sidecar file vẫn có thể còn |
| Tệp marker chứa PID | Nội dung tệp vẫn còn | Có thể để lại marker cũ cần quy trình phát hiện stale |
| Tạo tệp bằng CREATE_NEW | Tệp vẫn tồn tại sau khi tiến trình chết | Tiến trình sau phải tự quyết định marker có stale không |

Không xóa sidecar FileLock chỉ vì nó tồn tại. Ngược lại, với một giao thức marker file tự xây, chỉ xóa sau khi có cơ chế lease, fencing token hoặc xác minh chủ sở hữu đủ tin cậy. PID đơn lẻ không đủ vì có thể được tái sử dụng và không xác định được tiến trình có còn sở hữu giao dịch hay không.

Nếu đã dùng FileLock, hãy dựa vào kết quả lấy khóa từ hệ điều hành để xác định vùng khóa đang bận, không dựa vào nội dung hoặc thời gian sửa của tệp sidecar.

## 18. Khóa trên filesystem mạng

Trên filesystem mạng như NFS hoặc SMB, hành vi FileLock phụ thuộc giao thức, client, server và cấu hình. Mất kết nối có thể khiến client không biết thao tác khóa hoặc commit đã hoàn tất ở phía server hay chưa.

Cần xem xét:

- Khóa có được truyền và thực thi nhất quán giữa mọi client không.
- Server có phục hồi trạng thái khóa sau restart như thế nào.
- Client mất kết nối khi đang giữ khóa sẽ được xử lý ra sao.
- Thời gian lease hoặc cơ chế reclaim của giao thức có ảnh hưởng tới quyền sở hữu không.
- Rename nguyên tử và force có cùng ngữ nghĩa như filesystem cục bộ không.
- Một thao tác trả lỗi có thể đã hoàn tất phía server hay chưa.

Không suy luận từ kết quả trên NTFS hoặc ext4 cục bộ rằng cùng mã sẽ có hành vi giống trên mọi share. Nếu cần nhiều máy cùng ghi, phải thử nghiệm thực tế với đúng giao thức và có transaction ID/generation để nhận diện kết quả không chắc chắn.

## 19. Nhiều khóa và thứ tự giải phóng

Một giao dịch có thể cần khóa nhiều tài nguyên, chẳng hạn hai bản ghi và một manifest. Nếu các tiến trình lấy khóa theo thứ tự khác nhau, có thể tạo deadlock liên tiến trình.

~~~text
Process A                         Process B
---------                         ---------
Giữ lock A                        Giữ lock B
Chờ lock B                        Chờ lock A
        \                         /
         \------ DEADLOCK --------/
~~~

Hãy xác định thứ tự toàn cục, ví dụ:

1. Khóa kho hoặc manifest.
2. Khóa bản ghi theo ID đã chuẩn hóa và sắp xếp.
3. Thực hiện cập nhật.
4. Nhả khóa bản ghi theo thứ tự ngược lại.
5. Nhả khóa manifest cuối cùng.

Mọi tiến trình phải tuân thủ cùng thứ tự. Nếu dùng cả khóa JVM và FileLock, thứ tự giữa hai lớp khóa cũng phải nhất quán.

Dùng try-with-resources lồng nhau hoặc một cấu trúc quản lý tài nguyên duy nhất để bảo đảm khóa được nhả theo thứ tự ngược khi có lỗi. Không bỏ qua IOException từ release hoặc close; ghi nhận ngoại lệ chính và suppressed exception để chẩn đoán.

## 20. Lỗi trong vùng khóa và phục hồi

Nếu thao tác trong vùng khóa ném IOException, try-with-resources sẽ nhả FileLock và đóng channel khi rời khối. Điều đó bảo vệ vòng đời tài nguyên, nhưng ứng dụng vẫn phải xác định trạng thái dữ liệu.

Một quy trình lỗi nên phân biệt:

- Lỗi trước khi bắt đầu ghi: bản dữ liệu hiện tại có thể vẫn nguyên vẹn.
- Lỗi khi ghi tệp tạm: tệp chính có thể vẫn nguyên vẹn; staging cần được dọn hoặc cách ly.
- Lỗi force: trạng thái độ bền chưa xác định; không xác nhận commit.
- Lỗi move: cần kiểm tra tệp chính và staging vì kết quả có thể không rõ, nhất là trên filesystem từ xa.
- Lỗi cleanup: tệp tạm có thể còn sót; ghi log và xử lý khi khởi động.
- Tiến trình bị dừng đột ngột: khóa được OS thu hồi, nhưng dữ liệu có thể dở dang.

Không giữ khóa vô thời hạn chỉ vì cleanup thất bại. Nhả khóa khi giao dịch đã chuyển sang trạng thái lỗi/khôi phục được xác định. Nếu cần khóa để phục hồi, tiến trình tiếp theo lấy cùng sidecar lock rồi thực hiện quy trình recovery dưới khóa.

## 21. Khởi động lại và xử lý tệp staging còn sót

Sau khi tiến trình trước crash, tiến trình mới có thể lấy khóa vì OS đã thu hồi khóa cũ. Trước khi tiếp tục ghi, nó cần kiểm tra trạng thái kho.

Một trình tự phục hồi có thể là:

1. Lấy sidecar lock tương ứng.
2. Đọc tệp chính và xác minh header, version, length và checksum.
3. Kiểm tra manifest hoặc generation commit nếu có.
4. Tìm tệp staging theo quy ước tên của ứng dụng.
5. Xác minh staging; không tự động công bố chỉ vì timestamp mới hơn.
6. Nếu bản chính hợp lệ và staging chưa commit, tiếp tục dùng bản chính và cách ly staging.
7. Nếu bản chính hỏng, tìm backup hoặc generation đã commit gần nhất.
8. Ghi log quyết định phục hồi và nhả khóa.

Không xóa tất cả tệp .tmp trong thư mục ngay khi khởi động. Có thể có tiến trình khác đang hoạt động hoặc tệp tạm thuộc một giao dịch khác. Chỉ dọn các staging mà ứng dụng xác định được quyền sở hữu và trạng thái.

## 22. Kết hợp khóa JVM với FileLock

Một kho tệp có thể được truy cập bởi nhiều thread trong mỗi JVM và nhiều JVM trên cùng máy. Cần hai tầng phối hợp:

~~~text
Thread A ----\
Thread B -----+--> Khóa trong JVM --> FileLock sidecar --> Giao dịch tệp
Thread C ----/                                |
                                               v
                                  Các JVM khác cùng khóa sidecar
~~~

Khóa trong JVM giúp:

- Điều phối reader/writer giữa các thread.
- Tránh OverlappingFileLockException do các thread trong cùng JVM yêu cầu vùng khóa chồng lấn.
- Xác định rõ thứ tự và phạm vi giao dịch trong tiến trình.

FileLock giúp:

- Phối hợp với các tiến trình khác cùng tuân thủ giao thức.
- Bảo vệ vùng dữ liệu trong khoảng thời gian tiến trình giữ khóa.
- Được hệ điều hành thu hồi khi tiến trình hoặc channel kết thúc.

Mọi đường truy cập phải lấy các khóa theo cùng thứ tự. Nếu một thao tác chỉ lấy khóa JVM mà bỏ FileLock, nó vẫn có thể xung đột với tiến trình khác. Nếu một thao tác chỉ lấy FileLock mà không điều phối thread cục bộ, nó có thể gặp OverlappingFileLockException hoặc không có ngữ nghĩa read/write như mong muốn.

## 23. Kiểm thử vòng đời khóa

Kiểm thử cần xác nhận khóa được nhả trong mọi đường đi và tiến trình khác có thể tiếp tục sau khi channel hoặc tiến trình chủ sở hữu kết thúc.

| Tình huống | Cách kiểm thử | Kết quả cần xác nhận |
|---|---|---|
| Đóng FileLock | Lấy khóa rồi đóng FileLock | Tiến trình khác có thể lấy khóa sau đó |
| Đóng channel | Lấy khóa rồi đóng channel mà không release riêng | Khóa gắn với channel được giải phóng |
| Ngoại lệ trong critical section | Ném IOException trong khối try | FileLock và channel đều được đóng |
| Kết thúc bình thường | Tiến trình A lấy khóa rồi thoát | Tiến trình B có thể lấy khóa |
| Kill tiến trình | Dừng A đột ngột khi giữ khóa | OS thu hồi khóa; B có thể tiếp tục sau khi kernel xử lý kết thúc |
| JVM crash | Dùng tiến trình thử nghiệm gây crash có kiểm soát | Khóa được thu hồi và dữ liệu được recovery |
| Interrupt khi chờ | Ngắt thread đang chờ lock | Xử lý FileLockInterruptionException và channel đã đóng |
| tryLock bận | A giữ khóa, B gọi tryLock | B nhận null và không vào vùng được bảo vệ |
| Overlap trong cùng JVM | Hai channel trong một JVM yêu cầu vùng chồng lấn | Xử lý OverlappingFileLockException |
| Xóa sidecar | Thử xóa/recreate lock file trong lúc có khóa | Xác nhận vì sao giao thức cấm thay thế sidecar |
| Rename tệp dữ liệu | Giữ sidecar lock rồi thay thế data file | Các tiến trình vẫn phối hợp qua cùng sidecar |
| Hai tiến trình cùng cập nhật | Chạy A và B trên cùng bản ghi | Không có lost update khi cả hai tuân thủ giao thức |
| Crash giữa ghi và commit | Kill sau khi ghi staging nhưng trước move | Bản chính cũ còn hợp lệ; staging được nhận diện |
| Filesystem mạng | Ngắt kết nối quanh thời điểm lấy/nhả khóa | Trạng thái lỗi và retry được xử lý theo giao thức |

Dùng hai tiến trình Java độc lập để kiểm thử liên tiến trình. Hai thread trong cùng JVM không đủ để chứng minh FileLock hoạt động đúng giữa các process.

Không thử nghiệm kill, crash hoặc mất điện trên dữ liệu thật. Dùng thư mục và volume thử nghiệm có thể khôi phục.

## 24. Những nguyên tắc cần giữ trong mã nguồn

- Mở FileChannel và lấy FileLock trong cùng phạm vi sở hữu tài nguyên.
- Dùng try-with-resources để đóng FileLock trước khi đóng channel.
- Đóng channel sẽ giải phóng các khóa do channel giữ; không đóng channel dùng chung tùy tiện.
- Giữ khóa trong toàn bộ read-modify-write và commit cần phối hợp.
- Dùng sidecar lock file ổn định khi tệp dữ liệu có thể được thay thế bằng rename.
- Không xóa, rename hoặc tạo lại sidecar lock file trong lúc kho hoạt động.
- Không nhầm sự tồn tại của tệp khóa với trạng thái khóa của hệ điều hành.
- Phân biệt null từ tryLock với OverlappingFileLockException trong cùng JVM.
- Kết hợp khóa JVM khi nhiều thread cùng yêu cầu FileLock.
- Dùng thứ tự lấy khóa thống nhất khi một giao dịch cần nhiều tài nguyên.
- Xử lý interrupt và việc channel bị đóng trong lúc chờ khóa.
- Không xem việc OS giải phóng khóa sau crash là rollback dữ liệu.
- Xác minh tệp chính, staging, generation và checksum sau sự cố.
- Kiểm thử trên đúng filesystem, đặc biệt với NFS/SMB hoặc môi trường chia sẻ.
- Không bỏ qua lỗi release, close hoặc suppressed exception.
- Giữ backup độc lập và quy trình phục hồi có thể diễn tập.

FileLock có vòng đời gắn với channel và tài nguyên mà hệ điều hành quản lý. Đóng FileLock hoặc channel sẽ nhả khóa; khi tiến trình kết thúc, hệ điều hành cũng thu hồi khóa của tiến trình. Tệp sidecar có thể tiếp tục tồn tại để các tiến trình sau dùng chung một điểm khóa. Thiết kế đúng phải giữ sidecar ổn định, quản lý tài nguyên bằng try-with-resources và kết hợp khóa với ghi an toàn cùng quy trình phục hồi, vì việc khóa được giải phóng không tự làm cho dữ liệu dở dang trở nên hợp lệ.

