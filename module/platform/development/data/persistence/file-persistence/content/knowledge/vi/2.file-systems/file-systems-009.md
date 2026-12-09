# Ảnh hưởng của việc đổi tên hoặc xóa tệp đang mở

Một chương trình Java có thể đang đọc hoặc ghi tệp thông qua `InputStream`, `OutputStream`, `FileChannel` hay `SeekableByteChannel` trong khi một luồng khác hoặc một tiến trình khác đổi tên, di chuyển hoặc xóa chính tệp đó. Kết quả phụ thuộc vào cách hệ điều hành và nhà cung cấp hệ thống tệp quản lý **tên tệp** và **handle đang mở**.

Trên hệ thống kiểu POSIX, một handle đã mở thường tiếp tục truy cập đối tượng tệp ngay cả khi tên của nó bị đổi hoặc bị xóa khỏi thư mục. Trên Windows, thao tác đổi tên hoặc xóa có thể bị từ chối nếu handle đang mở không cho phép chia sẻ quyền xóa. Java NIO.2 cung cấp API thống nhất, nhưng không biến các quy tắc hệ thống tệp khác nhau thành một hành vi giống nhau trên mọi nền tảng.

Bài học này thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào việc hiểu vòng đời của handle, dự đoán tác động của đổi tên/xóa, phối hợp nhiều tiến trình và thiết kế quy trình đóng, đổi tên, xóa an toàn.

Các ví dụ dùng API có trong Java 11 trở lên. Những đoạn mã minh họa phần thân phương thức; hãy khai báo `throws IOException` hoặc xử lý ngoại lệ phù hợp khi đưa vào chương trình.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt đường dẫn `Path` với handle đang mở như `FileChannel`.
- Giải thích vì sao đổi tên hoặc xóa tệp đang mở có thể cho kết quả khác nhau giữa POSIX và Windows.
- Dự đoán điều gì xảy ra với handle cũ và các lần mở tệp mới sau khi tên tệp thay đổi.
- Thiết kế quy trình đóng tài nguyên, đổi tên, xóa và xoay vòng tệp nhật ký.
- Hiểu giới hạn của khóa tệp và tránh giả định khóa tự ngăn mọi thao tác đổi tên hoặc xóa.
- Kiểm thử hành vi trên hệ điều hành và filesystem thực tế của ứng dụng.

## 1. Đường dẫn và handle là hai khái niệm khác nhau

`Path` là đối tượng Java biểu diễn tên/vị trí mà chương trình dùng để tìm một đối tượng trong hệ thống tệp. Nó không giữ tệp ở trạng thái mở và cũng không phải là tham chiếu cố định đến nội dung đã được mở trước đó.

Khi gọi `Files.newInputStream(path)` hoặc `FileChannel.open(path, ...)`, hệ điều hành/provider phân giải đường dẫn tại thời điểm mở và trả về một tài nguyên I/O. Tài nguyên này thường được gọi là handle hoặc file descriptor ở tầng hệ điều hành. Trong suốt thời gian tài nguyên còn mở, các thao tác đọc/ghi được thực hiện thông qua handle đó.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.log");

try (InputStream input = Files.newInputStream(path)) {
    int firstByte = input.read();
    System.out.println(firstByte);
}
```

Ở ví dụ trên:

- `path` tiếp tục biểu diễn tên `data/records.log`.
- `input` đại diện cho tài nguyên đã được mở thành công.
- Việc đổi tên hoặc xóa entry `data/records.log` sau khi mở có thể ảnh hưởng đến thao tác tra cứu tên, nhưng không nhất thiết làm handle hiện tại mất hiệu lực ngay lập tức.
- Khi đóng `input`, chương trình giải phóng tài nguyên theo hợp đồng của provider.

Điểm cần nhớ là một lần gọi `Files.size(path)` hoặc `Files.newInputStream(path)` sau đó sẽ phân giải tên đường dẫn ở thời điểm gọi. Nó không tự động sử dụng lại đối tượng mà một `InputStream` cũ đang giữ.

## 2. Đổi tên tệp đang mở

Đổi tên thường thay đổi entry trong thư mục: một tên cũ được thay bằng tên mới cho cùng một đối tượng tệp. Nếu filesystem hỗ trợ thao tác đổi tên trong cùng filesystem, thao tác này thường thay đổi namespace mà không sao chép toàn bộ nội dung.

### Hành vi thường thấy trên hệ thống POSIX

Trên các hệ thống kiểu POSIX, handle đang mở thường tiếp tục tham chiếu đến cùng đối tượng tệp sau khi đổi tên. Giả sử chương trình mở `current.log`, sau đó một tiến trình đổi tên nó thành `current.log.1`:

- Handle cũ tiếp tục đọc/ghi đối tượng đã mở.
- Đường dẫn `current.log.1` phân giải đến đối tượng đó sau khi đổi tên.
- Đường dẫn `current.log` không còn trỏ đến đối tượng cũ; nếu tạo một tệp mới với tên này, các lần mở mới sẽ truy cập tệp mới.

Đây là cơ chế thường được dùng khi xoay vòng log trên Unix/Linux. Tuy nhiên, nếu tiến trình ghi log giữ nguyên handle, nó vẫn tiếp tục ghi vào tệp đã được đổi tên. Nó không tự chuyển sang tệp mới vừa được tạo tại `current.log`.

### Hành vi trên Windows và các provider khác

Trên Windows, khả năng đổi tên một tệp đang mở phụ thuộc cách handle được mở, các cờ chia sẻ mà provider sử dụng, filesystem và chương trình khác đang giữ handle. Nếu một handle không cho phép chia sẻ quyền xóa/đổi tên, thao tác có thể thất bại với `IOException` hoặc một lớp ngoại lệ cụ thể như `AccessDeniedException`.

Không nên viết logic dựa trên giả định rằng đổi tên tệp đang mở luôn thành công hoặc luôn thất bại. Java NIO.2 cố gắng cung cấp API nhất quán, nhưng kết quả cuối cùng vẫn phụ thuộc provider và hệ điều hành.

### Ví dụ về đường dẫn cũ và đường dẫn mới

Giả sử một chương trình mở tệp trước khi đổi tên:

```java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path current = Path.of("data", "current.log");

// Ví dụ giả định current.log đã tồn tại.
try (FileChannel channel = FileChannel.open(
        current, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    // channel đang giữ tài nguyên của tệp được mở tại thời điểm này.
    // Một tiến trình khác có thể thử đổi tên current.log ở đây.
    // Kết quả và khả năng tiếp tục dùng channel phụ thuộc nền tảng.
}
```

Đoạn mã trên chỉ minh họa vòng đời handle; không nên dùng nó để khẳng định việc đổi tên sẽ thành công trên mọi hệ điều hành. Nếu ứng dụng cần hành vi di động, hãy phối hợp để đóng handle trước khi đổi tên.

## 3. Xóa tệp đang mở

Xóa tệp cũng cần phân biệt việc xóa **tên trong thư mục** với việc giải phóng đối tượng dữ liệu đang được handle tham chiếu.

### Trên hệ thống POSIX

Thao tác `unlink` thường loại bỏ một entry khỏi thư mục. Nếu vẫn còn handle mở đến đối tượng đó, tiến trình đang giữ handle thường tiếp tục đọc/ghi được. Tên tệp không còn tồn tại để tiến trình khác mở theo đường dẫn cũ. Dung lượng của đối tượng chỉ được thu hồi sau khi không còn entry liên kết và không còn handle mở tham chiếu đến nó.

Do đó có thể xảy ra tình huống:

1. Tiến trình A mở `data.bin`.
2. Tiến trình B xóa tên `data.bin`.
3. `Files.exists(Path.of("data.bin"))` có thể trả về `false`.
4. Handle đã mở của tiến trình A vẫn có thể đọc phần dữ liệu còn lại hoặc ghi tiếp, tùy chế độ mở và trạng thái lỗi.
5. Sau khi tiến trình A đóng handle cuối cùng và không còn hard link nào, hệ thống mới có thể thu hồi dữ liệu.

Điều này cũng giải thích vì sao một tệp lớn đã bị xóa khỏi thư mục nhưng dung lượng đĩa chưa được giải phóng: tiến trình vẫn còn giữ handle mở.

### Trên Windows

Trên Windows, xóa một tệp đang mở có thể bị từ chối nếu handle hiện tại hoặc handle từ tiến trình khác không cho phép chia sẻ quyền xóa. Ứng dụng Java thường nhận được lỗi I/O thay vì có thể dựa vào hành vi tiếp tục truy cập sau khi xóa như trên POSIX.

Một số chế độ mở và filesystem có thể cho phép đánh dấu xóa hoặc trì hoãn việc xóa cho đến khi handle được đóng. Chi tiết này phụ thuộc nền tảng và provider. Hãy coi kết quả xóa tệp đang mở là hành vi cần kiểm thử, không phải một hợp đồng di động.

### `Files.delete` không đóng handle của chương trình khác

`Files.delete(path)` và `Files.deleteIfExists(path)` thao tác trên tên đường dẫn. Chúng không tìm tất cả `InputStream`, `OutputStream` hoặc `FileChannel` đang mở trong JVM hay tiến trình khác để đóng thay.

```java
Path path = Path.of("data", "temporary.bin");

try {
    Files.deleteIfExists(path);
} catch (java.nio.file.AccessDeniedException e) {
    // Có thể do quyền truy cập, handle đang mở hoặc chính sách filesystem.
    // Ghi nhận lỗi và xử lý theo chính sách của ứng dụng.
}
```

`AccessDeniedException` không chứng minh nguyên nhân duy nhất là tệp đang mở. Quyền truy cập, ACL, trạng thái chỉ đọc, filesystem mạng hoặc lỗi provider cũng có thể dẫn đến lỗi. Hãy ghi nhận đường dẫn và ngoại lệ gốc để chẩn đoán.

## 4. Điều gì xảy ra khi mở lại đường dẫn?

Đây là điểm dễ gây lỗi trong các ứng dụng xử lý log, cache hoặc tệp dữ liệu dài hạn.

Giả sử `current.log` đang được mở. Một tiến trình đổi tên tệp đó thành `current.log.1`, sau đó tạo một `current.log` mới. Trên hệ thống POSIX:

| Thao tác | Handle cũ | Lần mở mới theo đường dẫn |
|---|---|---|
| Trước khi đổi tên | Trỏ đến tệp log ban đầu | Mở tệp log ban đầu |
| Sau khi đổi tên | Vẫn trỏ đến tệp log ban đầu | `current.log` không còn tồn tại nếu chưa tạo lại |
| Sau khi tạo `current.log` mới | Vẫn trỏ đến tệp log ban đầu, hiện có tên `current.log.1` | Mở tệp mới tại `current.log` |

Vì vậy, một tiến trình ghi log liên tục bằng `FileChannel` cũ có thể ghi vào file archive, trong khi tiến trình khác đọc `current.log` mới và không thấy những dòng vừa ghi. Đây là nguyên nhân phổ biến khiến log rotation tạo ra nhiều file nhưng dữ liệu lại nằm ở file có tên không như mong đợi.

Trên Windows, bước đổi tên có thể không thành công khi handle cũ đang mở, nên chuỗi sự kiện có thể dừng ngay ở bước đầu. Khi thiết kế giải pháp xoay vòng log, cần chọn một cơ chế phối hợp phù hợp thay vì giả định chuỗi thao tác giống nhau ở mọi nền tảng.

## 5. Quy trình di động: đóng trước khi đổi tên hoặc xóa

Nếu ứng dụng kiểm soát được vòng đời tài nguyên, cách dễ dự đoán nhất là hoàn tất I/O, đóng stream/channel rồi mới đổi tên hoặc xóa. Dùng `try-with-resources` để đảm bảo `close()` được gọi kể cả khi xảy ra ngoại lệ.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path current = Path.of("data", "current.log");
Path archived = Path.of("data", "current.log.1");

try (var writer = Files.newBufferedWriter(
        current, StandardCharsets.UTF_8)) {
    writer.write("application started");
    writer.newLine();
}

// Writer đã đóng trước khi đổi tên.
Files.move(current, archived, StandardCopyOption.REPLACE_EXISTING);
```

Tương tự, khi cần xóa:

```java
Path temporary = Path.of("data", "temporary.bin");

try (var input = Files.newInputStream(temporary)) {
    // Đọc và xử lý xong dữ liệu.
}

Files.deleteIfExists(temporary);
```

Đóng tài nguyên của chính ứng dụng không đảm bảo không có tiến trình khác đang mở tệp. Nếu nhiều tiến trình cùng dùng một tệp, cần thêm giao thức phối hợp ở cấp ứng dụng, chẳng hạn khóa, trạng thái công việc hoặc một tiến trình chịu trách nhiệm quản lý vòng đời tệp.

## 6. Xoay vòng tệp nhật ký

Một quy trình xoay vòng log thường gồm các bước: ngừng ghi, đóng handle hiện tại, đổi tên log cũ, tạo log mới và mở lại log mới. Các bước này cần được phối hợp để không mất bản ghi hoặc để hai tiến trình cùng ghi vào những tệp khác nhau ngoài dự kiến.

Một tiến trình Java có thể triển khai vòng đời writer theo dạng:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

private final Path log = Path.of("data", "current.log");

void appendRecord(String record) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            log,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {
        writer.write(record);
        writer.newLine();
    }
}
```

Ví dụ này là một phương thức trong lớp quản lý log; nó mở và đóng tệp cho mỗi lần ghi để minh họa việc không giữ handle lâu. Với tải ghi cao, mở/đóng mỗi bản ghi có thể gây chi phí đáng kể; ứng dụng thực tế thường dùng một writer sống lâu cùng cơ chế xoay vòng có khóa hoặc thông điệp điều khiển. Khi đó, tiến trình phải đóng writer trước khi đổi tên và mở lại sau khi hoàn tất.

Nếu nhiều thread trong cùng JVM cùng gọi `appendRecord`, cần đồng bộ để tránh bản ghi xen kẽ hoặc cạnh tranh việc xoay vòng. Nếu nhiều tiến trình cùng ghi, khóa trong JVM là chưa đủ; cần cơ chế phối hợp liên tiến trình và quy định rõ tiến trình nào được phép xoay vòng.

## 7. Khóa tệp có ngăn đổi tên hoặc xóa không?

Java NIO.2 cung cấp `FileLock` thông qua `FileChannel.lock()` và `tryLock()`. Khóa tệp có thể giúp nhiều tiến trình tuân theo một giao thức phối hợp khi đọc/ghi cùng dữ liệu.

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path lockPath = Path.of("data", "records.lock");

try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    // Vùng thao tác cần phối hợp giữa các tiến trình.
}
```

Không nên hiểu `FileLock` là một lệnh cấm hệ thống đối với mọi thao tác đổi tên hoặc xóa:

- Khóa tệp có thể mang tính advisory hoặc mandatory tùy hệ điều hành và filesystem. Với khóa advisory, tiến trình không tuân theo giao thức vẫn có thể đọc/ghi hoặc thay đổi tệp.
- Khóa bảo vệ vùng byte đã khóa theo cơ chế của provider; nó không tự động biến một nhóm thao tác nhiều tệp thành giao dịch.
- Khóa được giữ cho JVM và có giới hạn khi dùng để đồng bộ nhiều thread trong cùng JVM. Một khóa chồng lấn trong cùng JVM có thể dẫn đến `OverlappingFileLockException`.
- Đóng channel liên quan sẽ giải phóng các khóa mà channel đó giữ. Vì vậy, cần quản lý vòng đời channel và lock nhất quán.
- Việc đổi tên hoặc xóa một tệp đang bị khóa có thể được cho phép hoặc bị từ chối tùy nền tảng. Không dựa vào `FileLock` như bảo đảm di động chống xóa.

Một mẫu thiết kế phổ biến là dùng một tệp khóa riêng, ví dụ `records.lock`, làm điểm phối hợp cho mọi tiến trình. Tất cả tiến trình phải lấy cùng khóa trước khi đọc/ghi/đổi tên/xóa dữ liệu liên quan và nhả khóa sau khi hoàn tất. Cần xác định cách xử lý tiến trình chết, khóa được giải phóng, timeout và quyền truy cập. Nếu một tiến trình không tuân theo giao thức, tính nhất quán vẫn có thể bị phá vỡ.

Tệp khóa nên có tên và vị trí ổn định trong suốt thời gian các tiến trình phối hợp. Không xóa rồi tạo lại `records.lock` trong khi có tiến trình khác đang khóa nó: trên filesystem kiểu POSIX, tiến trình mới có thể mở một đối tượng tệp mới cùng tên, khiến hai nhóm tiến trình vô tình khóa hai đối tượng khác nhau.

## 8. `DELETE_ON_CLOSE` và vòng đời tệp tạm

`StandardOpenOption.DELETE_ON_CLOSE` yêu cầu provider cố gắng xóa tệp khi channel/stream được đóng. Tùy chọn này hữu ích cho tệp tạm chỉ cần tồn tại trong thời gian xử lý:

```java
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path temporary = Files.createTempFile("work-", ".tmp");

try (SeekableByteChannel channel = Files.newByteChannel(
        temporary,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE,
        StandardOpenOption.DELETE_ON_CLOSE)) {
    // Đọc/ghi dữ liệu tạm qua channel.
}
```

`DELETE_ON_CLOSE` là yêu cầu cho provider và có thể không được hỗ trợ đồng nhất. Tài liệu Java mô tả đây là nỗ lực xóa khi đóng; hành vi và thời điểm tên biến mất có thể khác giữa các hệ thống. Không dùng tùy chọn này để thay thế một quy trình xóa có kiểm soát đối với dữ liệu quan trọng. Nếu ứng dụng cần bảo đảm dọn dẹp, hãy xử lý ngoại lệ khi đóng và có cơ chế dọn tệp tạm còn sót lại khi khởi động.

## 9. Các lỗi cạnh tranh khi đổi tên hoặc xóa

### Kiểm tra tồn tại rồi mới thao tác

Đoạn mã sau có khoảng thời gian cạnh tranh:

```java
if (Files.exists(path)) {
    Files.delete(path);
}
```

Một tiến trình khác có thể xóa, đổi tên hoặc thay thế tệp giữa hai lời gọi. `Files.exists` chỉ phản ánh trạng thái quan sát tại thời điểm kiểm tra và cũng có thể trả về `false` khi trạng thái không xác định được. Nếu mục tiêu là xóa nếu có, hãy gọi trực tiếp `Files.deleteIfExists(path)` và xử lý ngoại lệ.

Ngay cả `deleteIfExists` cũng không tạo ra một giao dịch với các thao tác khác. Nếu nhiều tiến trình có thể cùng sửa namespace, hãy dùng giao thức phối hợp hoặc thiết kế tên tệp/manifest để nhận diện phiên bản dữ liệu.

### Đổi tên rồi mở lại bằng tên cũ

Sau khi `Files.move(oldPath, newPath)` thành công, việc mở `oldPath` có thể thất bại vì tên đó không còn tồn tại. Nếu ứng dụng muốn tiếp tục ghi, phải mở `newPath` hoặc tạo tệp mới theo quy trình đã định. Đừng giữ một `Path` cũ trong cấu hình và cho rằng nó tự cập nhật sau khi đổi tên.

### Thay thế tệp đích đang mở

Khi di chuyển một tệp khác vào tên đích đã tồn tại, provider có thể từ chối thao tác nếu tệp đích đang mở hoặc có quy tắc chia sẻ không phù hợp. Trên hệ thống cho phép thay thế entry, handle cũ có thể vẫn trỏ đến đối tượng cũ trong khi lần mở mới theo tên đích truy cập nội dung mới. Hãy kiểm thử trường hợp này nếu ứng dụng dùng `REPLACE_EXISTING`.

Nếu yêu cầu tên đích chỉ chuyển từ phiên bản cũ sang phiên bản mới trong một thao tác namespace, có thể cân nhắc `Files.move` với `StandardCopyOption.ATOMIC_MOVE` khi provider hỗ trợ. Tùy chọn này có thể ném `AtomicMoveNotSupportedException`; nó không cung cấp giao dịch nguyên tử cho nhiều tệp và cũng không tự bảo đảm dữ liệu đã được đồng bộ bền vững xuống thiết bị. Khi đích đã tồn tại, hành vi thay thế trong chế độ atomic còn phụ thuộc implementation. Cần định nghĩa chính sách lỗi và kiểm thử trên filesystem triển khai.

### Xóa khi vẫn còn writer

Trên hệ thống POSIX, writer đang giữ handle có thể tiếp tục ghi vào đối tượng đã bị unlink. Những byte đó không còn xuất hiện trong một lần mở theo đường dẫn cũ. Trên nền tảng khác, thao tác xóa có thể bị chặn. Cả hai trường hợp đều có thể gây mất khả năng tìm lại dữ liệu nếu ứng dụng không có quy trình đóng và kiểm tra trạng thái.

## 10. Hướng dẫn thiết kế và kiểm thử

Khi thiết kế vòng đời tệp, hãy trả lời rõ các câu hỏi sau:

1. Thành phần nào sở hữu handle và chịu trách nhiệm đóng nó?
2. Những thread hoặc tiến trình nào được phép đổi tên, thay thế hay xóa tệp?
3. Khi xoay vòng log, writer đang mở có phải đóng và mở lại không?
4. Nếu đổi tên hoặc xóa thất bại vì handle khác đang mở, ứng dụng sẽ retry, báo lỗi hay trì hoãn thao tác?
5. Nếu tiến trình dừng giữa các bước, trạng thái nào cho biết tệp hiện tại, tệp archive và tệp tạm?
6. Khóa liên tiến trình được đặt ở đâu và mọi tiến trình có tuân theo cùng giao thức không?

Nên kiểm thử ít nhất các tình huống:

- Đổi tên tệp đang mở bởi chính JVM.
- Xóa tệp đang mở bởi chính JVM.
- Đổi tên và xóa khi một tiến trình Java khác đang giữ handle.
- Mở lại tên cũ sau khi đổi tên và mở tên mới sau khi tạo tệp mới.
- Thay thế tệp đích đang mở bằng `REPLACE_EXISTING`.
- Xoay vòng log trong lúc writer đang ghi và xác minh mọi bản ghi xuất hiện đúng file.
- Đóng channel bình thường, đóng do ngoại lệ và dọn dẹp tệp tạm.
- Chạy các ca kiểm thử trên Windows và Linux/macOS nếu sản phẩm hỗ trợ các nền tảng đó.

Khi kiểm thử, ghi nhận hệ điều hành, phiên bản Java, filesystem, loại đường dẫn (ổ cục bộ, mạng, container hoặc filesystem ảo), tùy chọn mở tệp và ngoại lệ đầy đủ. Không suy rộng kết quả của một máy phát triển sang tất cả môi trường triển khai.

## 11. Nguyên tắc thực hành

- `Path` là tên/vị trí được phân giải khi thao tác; `FileChannel` hoặc stream giữ tài nguyên đã mở.
- Đổi tên thường thay đổi namespace. Handle cũ có thể tiếp tục truy cập đối tượng cũ, còn lần mở mới theo tên có thể truy cập đối tượng khác.
- Trên POSIX, unlink thường bỏ tên nhưng không thu hồi nội dung khi vẫn còn handle mở. Trên Windows, xóa/đổi tên có thể bị chặn bởi cách các handle được mở.
- Java NIO.2 không bảo đảm một hành vi đổi tên/xóa tệp đang mở giống nhau trên mọi provider.
- Nếu kiểm soát được vòng đời, hãy đóng stream/channel trước khi đổi tên hoặc xóa.
- Dùng `try-with-resources`, xử lý ngoại lệ và ghi log đủ ngữ cảnh.
- Dùng `FileLock` như một phần của giao thức phối hợp; không coi nó là bảo đảm tuyệt đối chống đổi tên/xóa.
- Với log rotation hoặc dữ liệu nhiều tiến trình, quy định rõ chủ sở hữu tệp, thứ tự thao tác, khóa và cách phục hồi sau lỗi.

## Bài tập thực hành

Viết một chương trình Java mở `sample.log` bằng `FileChannel`, ghi một dòng rồi giữ channel mở trong lúc một tác vụ khác thử đổi tên tệp thành `sample.log.1`. Ghi nhận kết quả trên hệ điều hành đang dùng. Sau đó tạo một `sample.log` mới và so sánh nội dung khi ghi qua channel cũ với nội dung khi mở lại đường dẫn `sample.log`.

Tiếp theo, lặp lại thử nghiệm với thao tác xóa tệp đang mở. Kiểm tra xem handle cũ còn đọc/ghi được hay không, đường dẫn có còn tồn tại không và dung lượng đĩa thay đổi vào thời điểm nào. Chạy cùng chương trình trên ít nhất hai hệ điều hành nếu có thể.

Cuối cùng, sửa chương trình để đóng channel trước khi đổi tên/xóa, thêm khóa liên tiến trình cho thao tác xoay vòng và mô phỏng tiến trình dừng giữa chừng. Xác minh rằng sau khi khởi động lại, chương trình xác định được log hiện tại, log archive và các tệp tạm còn sót lại.
