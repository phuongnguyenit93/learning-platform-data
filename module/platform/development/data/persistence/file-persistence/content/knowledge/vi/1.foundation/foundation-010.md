# Các thuật ngữ cốt lõi và trình tự học File Persistence

## Mục tiêu của bài học

File Persistence là cách một ứng dụng lưu trạng thái vào tệp để dữ liệu vẫn còn sau khi tiến trình kết thúc hoặc máy khởi động lại. Trong Java, nền tảng thường dùng là NIO.2 với `Path`, `Files`, `FileChannel` và các kiểu dữ liệu mô tả nội dung tệp.

Trong phạm vi module này, người học đi từ thao tác đọc và ghi cơ bản đến các cơ chế bảo vệ dữ liệu: định dạng bản ghi, tổ chức thư mục, ghi nguyên tử, đồng bộ dữ liệu xuống thiết bị lưu trữ, khóa giữa nhiều tiến trình, kiểm soát toàn vẹn, khôi phục sau sự cố, sao lưu và kiểm thử.

Một thao tác ghi thành công ở cấp API chưa tự động chứng minh dữ liệu đã an toàn trước mọi sự cố. Muốn thiết kế đúng, cần hiểu từng lớp của quá trình ghi và xác định rõ ứng dụng đang bảo vệ dữ liệu trước loại lỗi nào.

## 1. File Persistence và các thuật ngữ nền tảng

### File Persistence

**Persistence** là tính bền vững của dữ liệu qua vòng đời của tiến trình. Biến trong bộ nhớ thường mất khi tiến trình dừng; dữ liệu được ghi ra tệp có thể được đọc lại ở lần chạy sau.

File Persistence phù hợp với dữ liệu có cấu trúc vừa phải, cấu hình, trạng thái cục bộ, nhật ký, bản xuất hoặc dữ liệu mà ứng dụng muốn tự quản lý bằng hệ thống tệp. Khi có nhiều truy cập đồng thời, truy vấn phức tạp, giao dịch nhiều bản ghi hoặc yêu cầu phân tán, cần đánh giá liệu một cơ sở dữ liệu có phù hợp hơn hay không.

### Các API Java thường gặp

| Thuật ngữ | Ý nghĩa | Vai trò |
|---|---|---|
| `Path` | Đối tượng biểu diễn đường dẫn đến tệp hoặc thư mục | Ghép, chuẩn hóa và phân giải vị trí lưu trữ |
| `Files` | Lớp tiện ích của Java NIO.2 | Tạo thư mục, đọc, ghi, sao chép, di chuyển và kiểm tra tệp |
| `FileChannel` | Kênh đọc/ghi dữ liệu theo byte | Ghi theo bộ đệm, khóa vùng tệp và yêu cầu đồng bộ dữ liệu |
| `StandardOpenOption` | Các tùy chọn mở tệp | Chỉ định tạo mới, ghi thêm, ghi đè hoặc chỉ đọc |
| `StandardCopyOption` | Các tùy chọn sao chép/di chuyển | Chọn hành vi như thay thế đích hoặc di chuyển nguyên tử |
| `FileLock` | Khóa một vùng của tệp qua `FileChannel` | Phối hợp truy cập giữa các tiến trình trên hệ thống hỗ trợ |

`Path` chỉ mô tả vị trí; nó không chứa dữ liệu. `Files` cung cấp các thao tác cấp cao, còn `FileChannel` cho phép kiểm soát chi tiết hơn đối với luồng byte và đồng bộ dữ liệu.

### Byte, văn bản, mã hóa và bản ghi

Tệp cuối cùng được lưu dưới dạng byte. Nếu dữ liệu là văn bản, ứng dụng cần thống nhất cách chuyển đổi giữa ký tự và byte bằng một **charset** (bảng mã). Với dữ liệu văn bản mới, UTF-8 thường là lựa chọn phù hợp.

**Serialization** là quá trình chuyển đối tượng hoặc cấu trúc dữ liệu trong chương trình thành dạng có thể lưu hoặc truyền đi. **Deserialization** là quá trình đọc dạng đã lưu và dựng lại dữ liệu trong chương trình.

**Record** (bản ghi) là một đơn vị dữ liệu có thể nhận diện trong tệp, chẳng hạn một dòng JSON đại diện cho một giao dịch. **Record format** quy định cách phân định ranh giới bản ghi, thứ tự trường, kiểu dữ liệu, mã hóa và quy tắc tương thích phiên bản.

Không nên dựa vào thứ tự trường ngầm định hoặc cách biểu diễn riêng của một phiên bản ứng dụng mà không có quy ước định dạng. Khi cấu trúc thay đổi, một trường phiên bản như `formatVersion` giúp chương trình biết cách đọc dữ liệu cũ.

## 2. Các thuộc tính cần phân biệt khi bảo vệ dữ liệu

Bốn khái niệm dưới đây thường xuất hiện cùng nhau nhưng giải quyết các vấn đề khác nhau.

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Atomicity (tính nguyên tử) | Người đọc có thể nhìn thấy trạng thái ghi dở không? | Sau khi thay tệp, người đọc thấy bản cũ hoặc bản mới hoàn chỉnh |
| Durability (tính bền vững) | Sau khi xác nhận ghi, dữ liệu có còn sau sự cố không? | Nội dung và metadata cần thiết đã được đồng bộ theo mức bảo đảm của hệ điều hành và thiết bị |
| Consistency (tính nhất quán) | Dữ liệu sau cập nhật có thỏa quy tắc nghiệp vụ không? | Số dư không âm, mã định danh không trùng |
| Integrity (tính toàn vẹn) | Có phát hiện được dữ liệu bị thiếu hoặc thay đổi ngoài dự kiến không? | Độ dài và checksum không khớp thì từ chối bản ghi |

Một thao tác thay tệp nguyên tử không tự đảm bảo nội dung đúng nghiệp vụ. Ngược lại, dữ liệu hợp lệ khi kiểm tra trong bộ nhớ vẫn có thể bị ghi dở nếu ứng dụng ghi đè trực tiếp lên tệp đang sử dụng.

### Buffering, flush và fsync

Hệ điều hành thường dùng bộ đệm để gom dữ liệu trước khi ghi xuống thiết bị lưu trữ. Vì vậy cần phân biệt:

- Ghi dữ liệu vào bộ đệm của thư viện hoặc kênh.
- Đẩy dữ liệu qua các lớp đệm của hệ điều hành.
- Yêu cầu hệ điều hành đồng bộ dữ liệu và metadata xuống thiết bị lưu trữ.

Trong Java, `FileChannel.force(true)` yêu cầu cập nhật nội dung tệp và metadata của tệp ra thiết bị lưu trữ theo khả năng của hệ thống. Đây là API thường dùng khi cần mức bảo đảm cao hơn thao tác `write` thông thường. Tuy nhiên, kết quả thực tế còn phụ thuộc hệ điều hành, hệ thống tệp, trình điều khiển và bộ nhớ đệm của thiết bị.

Từ **fsync** thường dùng để chỉ thao tác đồng bộ tương tự ở cấp hệ điều hành trên các nền tảng Unix. Không nên hiểu rằng gọi `force(true)` là đã bảo đảm mọi metadata của thư mục chứa tệp cũng được ghi bền vững. Việc đồng bộ entry của thư mục sau khi đổi tên tệp không có một cách triển khai Java thuần túy, khả chuyển trên mọi hệ điều hành. Nếu yêu cầu chịu được mất điện ở mức nghiêm ngặt, cần xác định và kiểm thử bảo đảm của nền tảng triển khai.

## 3. Chọn định dạng bản ghi

Định dạng phải giúp ứng dụng xác định được dữ liệu bắt đầu và kết thúc ở đâu, đọc lại ổn định và phát hiện dữ liệu không hợp lệ.

| Định dạng | Cách tổ chức | Khi phù hợp | Điểm cần chú ý |
|---|---|---|---|
| JSON document | Một tài liệu JSON chứa toàn bộ trạng thái | Cấu hình hoặc tập dữ liệu nhỏ, thường được đọc/ghi như một đơn vị | Cập nhật thường phải ghi lại cả tệp |
| JSON Lines (NDJSON) | Mỗi dòng là một đối tượng JSON | Nhật ký hoặc tập bản ghi có thể nối thêm | Phải xử lý dòng cuối bị ghi dở và quy tắc xuống dòng |
| CSV | Mỗi dòng là một hàng, các trường được phân tách | Dữ liệu dạng bảng đơn giản và cần trao đổi với công cụ khác | Cần quy tắc escape dấu phẩy, dấu nháy và xuống dòng |
| Binary | Bản ghi được mã hóa thành byte theo cấu trúc xác định | Dữ liệu lớn hoặc cần định dạng gọn, có kiểm soát | Phải định nghĩa byte order, độ dài, phiên bản và cách tương thích |

Với định dạng bản ghi nối tiếp, nên có cách xác định ranh giới rõ ràng. Ví dụ, JSON Lines dùng ký tự xuống dòng làm ranh giới; định dạng nhị phân có thể dùng trường độ dài ở đầu bản ghi. Nếu dữ liệu chứa chính ký tự phân tách, định dạng phải quy định cách escape.

Một bản ghi có thể mang các trường bao như sau:

```json
{
  "formatVersion": 1,
  "sequence": 42,
  "payload": {
    "accountId": "A-102",
    "balance": 125000
  },
  "checksum": "..."
}
```

Ví dụ trên chỉ minh họa cấu trúc. Ứng dụng cần định nghĩa thuật toán checksum, phạm vi byte được tính và cách xử lý khi phiên bản định dạng thay đổi.

## 4. Tổ chức thư mục và đường dẫn

Tổ chức thư mục giúp phân biệt dữ liệu đang hoạt động, tệp tạm, khóa và bản sao lưu. Một bố cục minh họa:

```text
data/
  records/       # dữ liệu đang được ứng dụng sử dụng
  journal/       # nhật ký thay đổi nếu thiết kế cần replay
  locks/         # tệp khóa ổn định giữa các tiến trình
  tmp/           # tệp tạm trong quá trình chuẩn bị cập nhật
  backups/       # các thế hệ bản sao lưu
```

Không phải ứng dụng nào cũng cần đủ các thư mục trên. Chỉ tạo cấu trúc đáp ứng cách lưu trữ đã chọn; tránh để tệp tạm, bản sao lưu và dữ liệu chính trộn lẫn khiến quá trình khôi phục khó xác định bản nào đã được công bố.

Ví dụ sau dùng các API Java 11 trở lên; nhận chuỗi JSON qua tham số `jsonText`. Mã dùng `Path` và `Files` để tạo thư mục và ghi văn bản:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveUser(String jsonText) throws IOException {
    Path dataRoot = Path.of("data").toAbsolutePath().normalize();
    Path userFile = dataRoot.resolve("records").resolve("user-42.json");

    Files.createDirectories(userFile.getParent());

    Files.writeString(
        userFile,
        jsonText,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
}
```

Đoạn mã minh họa thao tác ghi cơ bản. `TRUNCATE_EXISTING` làm rỗng tệp cũ trước khi ghi, vì vậy không nên dùng trực tiếp cho dữ liệu quan trọng nếu ứng dụng cần giữ bản cũ khi tiến trình dừng giữa chừng. Khi cập nhật dữ liệu quan trọng, hãy xem xét ghi vào tệp tạm rồi công bố bằng thao tác di chuyển nguyên tử.

Nếu đường dẫn có thành phần do người dùng cung cấp, không ghép trực tiếp đầu vào đó thành đường dẫn tùy ý. Hãy giới hạn ký tự hoặc ánh xạ định danh sang tên tệp hợp lệ. Có thể chuẩn hóa đường dẫn và kiểm tra nó vẫn nằm trong thư mục gốc:

```java
Path root = Path.of("data").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Đường dẫn nằm ngoài thư mục dữ liệu");
}
```

Kiểm tra bằng `normalize()` chỉ xử lý đường dẫn theo cấu trúc từ vựng. Nếu thư mục có symbolic link hoặc có thể bị thay đổi bởi tác nhân khác, cần thêm biện pháp kiểm tra theo mô hình quyền truy cập và hệ thống tệp thực tế.

## 5. Quy trình cập nhật tệp an toàn

Một quy trình cập nhật điển hình gồm các bước:

1. Xác định đường dẫn đích và tạo thư mục cha nếu cần.
2. Đọc bản hiện tại, phân tích định dạng và xác thực dữ liệu.
3. Tạo nội dung mới hoàn chỉnh trong bộ nhớ hoặc luồng xuất.
4. Ghi nội dung vào tệp tạm nằm cùng hệ thống tệp với tệp đích.
5. Gọi `force(true)` khi yêu cầu độ bền vững cần được nâng cao.
6. Di chuyển tệp tạm sang vị trí công bố bằng `ATOMIC_MOVE` nếu hệ thống tệp hỗ trợ.
7. Dọn tệp tạm còn sót theo quy tắc khôi phục đã thiết kế.

Tệp tạm nên nằm cùng thư mục hoặc ít nhất cùng hệ thống tệp với đích, vì di chuyển giữa hai hệ thống tệp thường không thể thực hiện như một thao tác đổi tên nguyên tử.

Ví dụ sau minh họa kỹ thuật ghi vào tệp tạm rồi di chuyển. Method cần được đặt bên trong một lớp Java:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, "write-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Hệ thống tệp không hỗ trợ di chuyển nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

Đây là khung minh họa, không phải lời hứa rằng mọi hệ thống tệp đều có cùng hành vi. Java quy định rằng khi dùng `ATOMIC_MOVE`, việc thay thế đích đã tồn tại có thể phụ thuộc implementation; cần kiểm tra hành vi trên hệ điều hành và hệ thống tệp triển khai. Nếu thao tác nguyên tử là điều kiện bắt buộc, không được âm thầm chuyển sang ghi đè thông thường khi `ATOMIC_MOVE` không được hỗ trợ.

Tính nguyên tử của thao tác di chuyển giúp tránh để người đọc quan sát một tệp đích bị ghi từng phần trong lúc công bố. Nó không tự bảo đảm dữ liệu mới đã bền vững sau mất điện. Vì vậy, atomicity và durability phải được thiết kế và kiểm thử riêng.

## 6. Đồng bộ truy cập giữa nhiều luồng và tiến trình

Nếu hai tác nhân cùng đọc, sửa và ghi một tệp, một cập nhật có thể ghi đè cập nhật còn lại. Đây là **race condition** (điều kiện tranh chấp). Ví dụ, hai tiến trình cùng đọc giá trị 10; mỗi tiến trình tăng lên 11 và ghi lại. Kết quả cuối là 11 thay vì 12.

**Lock** (khóa) giúp các tác nhân phối hợp quyền truy cập vào vùng dữ liệu chung. Java cung cấp `FileChannel.lock()` và `tryLock()` để yêu cầu khóa tệp hoặc một vùng tệp:

Các import cần thiết là `FileChannel`, `FileLock`, `Files`, `Path` và `StandardOpenOption`. Đoạn sau đặt bên trong một method:

```java
Path lockFile = Path.of("data", "locks", "records.lock");
Files.createDirectories(lockFile.getParent());

try (FileChannel channel = FileChannel.open(
         lockFile,
         StandardOpenOption.CREATE,
         StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    // Thực hiện chu trình đọc - kiểm tra - sửa - ghi khi đang giữ khóa.
}
```

Một số điểm cần nhớ:

- File lock có khác biệt theo hệ điều hành và hệ thống tệp; trên nhiều nền tảng, đây là khóa mang tính advisory, nghĩa là mọi tiến trình ghi dữ liệu phải tự tuân thủ giao thức khóa.
- Các khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException`; ứng dụng nhiều luồng thường cần thêm khóa trong JVM, chẳng hạn `ReentrantLock`.
- Dùng một tệp khóa riêng, có đường dẫn ổn định. Nếu ứng dụng thay thế tệp dữ liệu bằng rename trong lúc đang khóa chính tệp dữ liệu, một tiến trình khác có thể mở đối tượng tệp mới và khóa một đối tượng khác. Không xóa rồi tạo lại tệp khóa trong khi các tiến trình vẫn đang dùng nó.
- Khóa chỉ có ích khi mọi bên tham gia đều tuân thủ cùng giao thức. Cần xác định rõ phạm vi khóa: một tệp, một bản ghi hay toàn bộ kho dữ liệu.

Với thao tác read-modify-write, khóa phải bao phủ toàn bộ chu trình để tránh một tiến trình đọc dữ liệu cũ rồi ghi đè kết quả của tiến trình khác.

## 7. Kiểm soát tính toàn vẹn

Tệp có thể bị cắt cụt, hỏng một phần, đọc nhầm phiên bản hoặc bị thay đổi ngoài dự kiến. **Integrity check** là bước kiểm tra để phát hiện những trường hợp đó trước khi dữ liệu được sử dụng.

Một thiết kế bản ghi có thể kiểm tra:

- Phiên bản định dạng có được hỗ trợ không.
- Độ dài nội dung có đúng với số byte thực tế không.
- Các trường bắt buộc có tồn tại và đúng kiểu không.
- Giá trị có thỏa ràng buộc nghiệp vụ không.
- Checksum có khớp với nội dung đã lưu không.

Checksum như CRC32 hoặc SHA-256 có thể giúp phát hiện thay đổi ngoài dự kiến. Checksum không phải cơ chế xác thực người gửi: nếu cần chống việc một tác nhân chủ động sửa nội dung và tính lại checksum, cần cơ chế có khóa như MAC hoặc chữ ký số.

Không nên deserialize rồi tin mọi giá trị ngay lập tức. Hãy giới hạn kích thước bản ghi, xác thực cấu trúc, kiểm tra phiên bản và áp dụng quy tắc nghiệp vụ trước khi đưa dữ liệu vào trạng thái đang hoạt động.

## 8. Khôi phục sau sự cố

**Crash recovery** là quá trình đưa ứng dụng trở lại một trạng thái hợp lệ sau khi tiến trình dừng đột ngột hoặc hệ thống gặp lỗi.

Khi dùng tệp tạm và công bố bằng rename, có thể hình dung các tình huống:

| Thời điểm xảy ra sự cố | Trạng thái có thể gặp | Hướng xử lý |
|---|---|---|
| Trước khi ghi xong tệp tạm | Tệp tạm thiếu dữ liệu | Không xem tệp tạm là bản đã công bố |
| Sau khi ghi tệp tạm, trước khi di chuyển | Tệp đích cũ còn, tệp tạm có thể tồn tại | Kiểm tra và dọn tệp tạm theo quy tắc |
| Sau khi di chuyển | Tệp đích có thể là bản mới | Đọc, xác thực và kiểm tra checksum trước khi sử dụng |
| Trong khi nối thêm bản ghi | Bản ghi cuối có thể chưa hoàn chỉnh | Bỏ qua hoặc phục hồi theo ranh giới bản ghi đã xác thực |

Một chiến lược khôi phục cần định nghĩa rõ đâu là **điểm commit** (thời điểm cập nhật được xem là đã công bố), cách nhận diện dữ liệu hoàn chỉnh và cách xử lý tệp tạm còn sót. Không nên tự động chọn tệp có thời gian sửa đổi mới nhất mà không xác thực nội dung.

Với nhật ký chỉ nối thêm, mỗi bản ghi có thể chứa sequence number, độ dài và checksum. Khi khởi động, ứng dụng đọc tuần tự, xác thực từng bản ghi và dừng tại bản ghi đầu tiên không hoàn chỉnh hoặc không hợp lệ. Nếu có cơ chế replay, thao tác replay nên có tính **idempotent**: chạy lại cùng một thay đổi không làm phát sinh kết quả sai hoặc nhân đôi tác động.

Nếu cần lưu nhiều thế hệ dữ liệu, có thể giữ các tệp generation bất biến và một chỉ mục hoặc manifest trỏ đến thế hệ đang hoạt động. Cách này giúp giữ lại bản trước để phục hồi, nhưng bản thân việc cập nhật manifest cũng phải có quy trình công bố và xác thực.

## 9. Sao lưu và khôi phục bản sao

**Backup** là bản sao được giữ để phục hồi khi dữ liệu chính bị mất, hỏng hoặc bị ghi sai. Một bản sao nằm cạnh tệp chính trên cùng ổ đĩa không bảo vệ được trước mọi loại sự cố.

Một quy trình backup đáng tin cậy cần xác định:

- Thời điểm chụp dữ liệu và cách tạo snapshot nhất quán khi ứng dụng vẫn đang ghi.
- Vị trí lưu bản sao, ưu tiên có bản sao trên thiết bị hoặc hệ thống độc lập.
- Quy tắc đặt tên theo thời điểm hoặc generation, thời hạn lưu và cách dọn bản cũ.
- Cách xác minh bản sao bằng kích thước, checksum hoặc kiểm tra đọc lại.
- Các bước restore và cách xác nhận ứng dụng hoạt động với dữ liệu được khôi phục.

Nếu sao chép tệp đang thay đổi mà không có khóa hoặc snapshot, bản backup có thể chứa trạng thái không nhất quán. Có thể phối hợp khóa, tạm dừng ghi trong thời gian ngắn, hoặc dùng thiết kế generation bất biến để tạo bản sao ổn định.

Backup chỉ được xem là hữu ích sau khi đã thử khôi phục. Một quy trình cần ghi lại bản sao ở đâu, cách chọn bản phù hợp, cách xác thực và cách quay lại hoạt động sau restore.

## 10. Kiểm thử độ tin cậy

Kiểm thử File Persistence cần bao gồm cả dữ liệu hợp lệ và các điểm thất bại trong vòng đời ghi.

| Nhóm kiểm thử | Tình huống cần thử | Điều cần xác nhận |
|---|---|---|
| Đọc/ghi cơ bản | Tệp chưa tồn tại, rỗng, có Unicode, dữ liệu lớn | Đọc lại đúng byte hoặc đúng giá trị |
| Đường dẫn | Thư mục cha chưa tồn tại, đường dẫn sai, tên đầu vào bất thường | Không ghi nhầm ra ngoài thư mục gốc |
| Định dạng | Thiếu trường, sai kiểu, phiên bản không hỗ trợ | Từ chối hoặc chuyển đổi theo chính sách rõ ràng |
| Ghi nguyên tử | Lỗi trước khi ghi xong, trước khi move và sau khi move | Không công bố bản ghi dở; bản cũ được giữ theo cam kết |
| Đồng thời | Nhiều luồng hoặc tiến trình cùng cập nhật | Không mất cập nhật ngoài dự kiến |
| Toàn vẹn | Tệp bị cắt cụt hoặc checksum sai | Phát hiện và chuyển sang quy trình lỗi/khôi phục |
| Recovery | Khởi động lại khi còn tệp tạm hoặc nhật ký dở | Chọn đúng dữ liệu đã commit |
| Backup | Tạo bản sao, làm hỏng bản chính rồi restore | Dữ liệu khôi phục đọc được và nhất quán |

Nên đặt các bài kiểm thử đọc/ghi trong thư mục tạm riêng để không làm ảnh hưởng dữ liệu thật. Để kiểm tra các điểm lỗi, có thể tách quy trình ghi thành các bước hoặc dùng một lớp lưu trữ có thể giả lập lỗi tại từng bước. Kiểm thử mô phỏng không thay thế hoàn toàn việc thử trên hệ điều hành và hệ thống tệp sẽ triển khai.

Các cam kết về rename nguyên tử, khóa liên tiến trình và độ bền vững cần được kiểm tra trên môi trường mục tiêu. Một bài kiểm thử chạy tốt trên máy phát triển chưa đủ để chứng minh hành vi giống hệt trên mọi nền tảng.

## 11. Trình tự học File Persistence

Nên học theo thứ tự dưới đây vì mỗi bước tạo nền tảng cho bước tiếp theo. Trong từng bước, hãy viết một ví dụ nhỏ, chạy được và đọc lại dữ liệu sau khi chương trình kết thúc.

| Bước | Nội dung học | Bài thực hành và kết quả cần đạt |
|---|---|---|
| 1. Đường dẫn và API | `Path`, `Files`, tạo thư mục, đọc và ghi tệp | Lưu một cấu hình UTF-8, khởi động lại chương trình và đọc lại được |
| 2. Byte và định dạng | Charset, serialization, record, JSON/CSV/JSON Lines/binary | Chọn một định dạng, ghi nhiều bản ghi và phân tích lại đúng ranh giới |
| 3. Cấu trúc lưu trữ | Quy ước tên tệp, thư mục, phiên bản định dạng, đường dẫn an toàn | Tổ chức dữ liệu theo định danh và từ chối đường dẫn nằm ngoài thư mục gốc |
| 4. Cập nhật nguyên tử | Tệp tạm, `ATOMIC_MOVE`, xử lý lỗi khi công bố | Cập nhật tệp mà người đọc không thấy nội dung ghi dở |
| 5. Độ bền vững | Buffer, `FileChannel.force(true)`, giới hạn của đồng bộ dữ liệu | Xác định điểm commit và mức bảo đảm mà nền tảng cung cấp |
| 6. Truy cập đồng thời | Race condition, `FileLock`, khóa trong JVM | Cho nhiều tác nhân cập nhật chung dữ liệu mà không mất thay đổi |
| 7. Toàn vẹn | Xác thực schema, độ dài, checksum và phiên bản | Phát hiện tệp bị cắt cụt hoặc sai cấu trúc trước khi sử dụng |
| 8. Khôi phục | Tệp tạm, nhật ký, sequence number, idempotency | Khởi động lại từ các trạng thái lỗi mô phỏng và chọn đúng bản đã commit |
| 9. Sao lưu | Snapshot, generation, retention, restore | Tạo bản sao, xác minh và phục hồi thành công |
| 10. Kiểm thử tích hợp | Lỗi ghi, truy cập đồng thời, khác biệt nền tảng | Có bộ kiểm thử bao phủ vòng đời lưu trữ và ghi rõ giới hạn đã xác minh |

Không nên bắt đầu bằng khóa, checksum hay recovery khi chưa nắm rõ cách biểu diễn và đọc lại dữ liệu. Ngược lại, một ví dụ đọc/ghi cơ bản chỉ là điểm khởi đầu; ứng dụng có dữ liệu quan trọng cần bổ sung cơ chế bảo vệ tương ứng với rủi ro thực tế.

## 12. Checklist khi thiết kế một kho dữ liệu dạng tệp

Trước khi đưa một cách lưu trữ vào sử dụng, hãy trả lời được các câu hỏi sau:

- Dữ liệu nào cần được giữ lại sau khi tiến trình dừng?
- Một đơn vị cập nhật là toàn bộ tệp hay một bản ghi?
- Định dạng có quy định charset, ranh giới bản ghi và phiên bản không?
- Nếu tiến trình dừng giữa lúc ghi, bản nào được xem là bản hợp lệ?
- Điểm commit nằm ở bước nào và cần đồng bộ dữ liệu đến mức nào?
- Có thể có nhiều luồng hoặc tiến trình cùng đọc/ghi không? Giao thức khóa là gì?
- Làm sao phát hiện dữ liệu thiếu, sai định dạng hoặc bị thay đổi?
- Khi khởi động lại, ứng dụng nhận diện và xử lý tệp tạm hoặc nhật ký dở như thế nào?
- Backup có nhất quán không và đã thử restore chưa?
- Những bảo đảm nào đã được kiểm thử trên hệ điều hành và hệ thống tệp mục tiêu?

Khi trả lời rõ các câu hỏi này, người học có thể giải thích được không chỉ cách gọi API Java để ghi một tệp, mà còn cách dữ liệu được công bố, bảo vệ, kiểm tra và phục hồi trong suốt vòng đời của ứng dụng.

