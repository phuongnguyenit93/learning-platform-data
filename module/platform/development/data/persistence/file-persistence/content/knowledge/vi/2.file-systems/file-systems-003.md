# Phân biệt tên tệp, định danh tệp và đối tượng đang được mở

Khi làm việc với tệp trong Java, ta thường dùng một `Path` để chỉ đến dữ liệu, rồi mở tệp bằng `Files`, `FileChannel` hoặc một luồng I/O. Cách viết này dễ khiến ta nghĩ rằng tên tệp, bản thân tệp và đối tượng đang được mở là cùng một thứ. Trên hệ thống tệp, chúng là ba khái niệm khác nhau.

Một tên như `records/current.log` là một mục tên trong một thư mục. Định danh tệp mô tả đối tượng mà mục tên đó đang trỏ tới trong hệ thống tệp. Khi chương trình mở tệp, hệ điều hành cấp một tài nguyên truy cập, thường được biểu diễn bằng file descriptor hoặc handle; Java bọc tài nguyên đó trong `FileChannel`, `InputStream`, `OutputStream` hoặc một đối tượng tương tự. Ba khái niệm này có vòng đời và hành vi khác nhau khi tệp được đổi tên, thay thế, liên kết hoặc bị một tiến trình khác cập nhật.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, việc phân biệt chúng là nền tảng để thiết kế lưu trữ bền vững bằng tệp qua `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Các quyết định về ghi nguyên tử, `fsync`, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố và backup đều phụ thuộc vào việc ứng dụng hiểu chính xác mình đang thao tác với tên nào, đối tượng dữ liệu nào và handle nào.

## 1. Ba khái niệm cần tách biệt

### Tên tệp và đường dẫn

Tên tệp là tên của một mục trong thư mục, ví dụ `records.log`. Đường dẫn (`Path`) mô tả cách đi qua cây thư mục để tìm mục đó, ví dụ `data/records/records.log` hoặc `D:/app-data/records/records.log`.

Trong Java, `Path` là một đối tượng biểu diễn đường dẫn theo quy tắc của `FileSystem` tương ứng. Nó không phải nội dung tệp, cũng không phải một handle đã mở. Một `Path` có thể được tạo ngay cả khi tệp chưa tồn tại:

```java
import java.nio.file.Path;

// Path.of(...) có từ Java 11.
Path path = Path.of("data", "records", "records.log");
System.out.println(path.getFileName()); // records.log
System.out.println(path.toAbsolutePath());
```

Đường dẫn tương đối được diễn giải dựa trên thư mục làm việc hiện tại của tiến trình. Vì vậy, cùng một chuỗi `data/records/records.log` có thể chỉ đến những vị trí khác nhau khi ứng dụng được chạy từ thư mục khác nhau.

Một số thao tác trên `Path` chỉ biến đổi cách biểu diễn:

- `normalize()` loại bỏ các thành phần `.` và rút gọn một số cặp `..` theo cú pháp đường dẫn. Nó không cần truy cập hệ thống tệp và không chứng minh rằng hai đường dẫn sau chuẩn hóa là cùng một đối tượng.
- `toAbsolutePath()` tạo đường dẫn tuyệt đối dựa trên thư mục làm việc hiện tại nếu đường dẫn ban đầu là tương đối. Nó không nhất thiết kiểm tra tệp có tồn tại.
- `toRealPath()` yêu cầu phân giải đường dẫn trên hệ thống tệp. Theo mặc định, thao tác này đi theo symbolic link và cần đường dẫn có thể phân giải được.

Ví dụ:

```java
Path relative = Path.of("data", "records", "..", "records.log");
Path normalized = relative.normalize();
Path absolute = normalized.toAbsolutePath();

System.out.println(normalized);
System.out.println(absolute);
```

`normalized` có thể được rút gọn về `data/records.log`, nhưng kết quả đó chỉ là biểu diễn đường dẫn đã chuẩn hóa về mặt cú pháp. Nếu thư mục chứa symbolic link, mount point hoặc có thay đổi đồng thời, việc phân giải thực tế vẫn cần hệ thống tệp quyết định.

Tên tệp cũng không có một quy tắc chung cho mọi hệ điều hành. Một số hệ thống tệp phân biệt chữ hoa và chữ thường, một số hệ thống khác thì không; quy tắc chuẩn hóa Unicode và ký tự hợp lệ cũng có thể khác nhau. Không nên giả định `Report.txt` và `report.txt` luôn là hai tệp riêng biệt hoặc luôn là cùng một tệp.

### Định danh của đối tượng tệp

Định danh tệp là cách hệ thống tệp nhận diện đối tượng dữ liệu mà một mục tên đang tham chiếu. Tùy hệ thống, định danh có thể liên quan đến inode, file ID hoặc một khóa nội bộ khác. Java không đưa ra một định dạng định danh toàn cục, ổn định và có thể lưu trữ lâu dài cho mọi hệ thống tệp.

Điều quan trọng là một đối tượng tệp có thể có nhiều tên:

- **Hard link:** hai mục tên trong cùng phạm vi hệ thống tệp có thể cùng tham chiếu một đối tượng tệp. Ghi qua một tên sẽ thay đổi nội dung mà tên còn lại nhìn thấy.
- **Symbolic link:** một mục tên chứa tham chiếu đến một đường dẫn khác. Khi đi theo symbolic link, ứng dụng thường truy cập đối tượng tại đích của liên kết.
- **Đổi tên:** một mục tên có thể được chuyển sang tên khác mà đối tượng dữ liệu vẫn là đối tượng đó.
- **Thay thế:** một đường dẫn có thể được gắn với đối tượng tệp mới. Tên đường dẫn giữ nguyên nhưng đối tượng mà lần mở tiếp theo tìm thấy đã thay đổi.

Do đó, đường dẫn là cách tìm đối tượng qua không gian tên của hệ thống tệp; nó không phải định danh bất biến của đối tượng.

### Đối tượng đang được mở

Khi chương trình mở tệp, hệ điều hành tạo một tài nguyên truy cập gắn với đối tượng được tìm thấy tại thời điểm mở. Trong Java, tài nguyên đó được biểu diễn qua `FileChannel`, `SeekableByteChannel`, `InputStream`, `OutputStream` hoặc API khác.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.log");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    System.out.println("Kích thước nhìn qua channel: " + channel.size());
    // Đọc dữ liệu qua channel trong phạm vi tài nguyên đang mở.
}
```

`FileChannel` là một đối tượng truy cập đang sống trong chương trình. Nó có trạng thái riêng như vị trí đọc/ghi hiện tại và có thể được dùng để đọc, ghi, khóa hoặc đồng bộ dữ liệu theo API hỗ trợ. Đóng channel giải phóng tài nguyên liên quan. Việc giữ một biến `Path` sau đó không giữ cho channel còn mở; ngược lại, đóng channel cũng không xóa mục tên tệp.

## 2. Bảng so sánh

| Khía cạnh | Tên tệp/đường dẫn (`Path`) | Định danh đối tượng tệp | Đối tượng đang mở (`FileChannel`, stream...) |
|---|---|---|---|
| Trả lời câu hỏi | Tìm tệp ở đâu? | Đó là đối tượng dữ liệu nào? | Chương trình đang truy cập tệp bằng tài nguyên nào? |
| Phạm vi | Không gian tên thư mục | Cơ chế nhận diện của hệ thống tệp | Một lần mở hoặc tài nguyên truy cập |
| Được tạo khi nào | Có thể tạo chỉ bằng chuỗi đường dẫn | Khi hệ thống tệp có đối tượng tương ứng | Khi thao tác mở thành công |
| Có thể tồn tại khi tệp chưa có | Có | Không có đối tượng hiện hữu để nhận diện | Không thể mở để đọc nếu tệp chưa tồn tại; có thể tạo mới với tùy chọn phù hợp |
| Ảnh hưởng khi đổi tên | Đường dẫn cũ có thể không còn tìm thấy tệp | Đối tượng có thể giữ nguyên | Handle đã mở có thể tiếp tục gắn với đối tượng cũ, tùy nền tảng |
| Ảnh hưởng khi thay thế tệp tại cùng đường dẫn | Chuỗi `Path` không đổi | Đối tượng mới có định danh khác | Handle cũ có thể vẫn truy cập đối tượng đã mở trước đó |
| Kết thúc vòng đời | Khi đối tượng Java không còn được tham chiếu hoặc phạm vi xử lý kết thúc | Khi đối tượng được hệ thống tệp thu hồi theo quy tắc của nó | Khi channel/stream đóng hoặc tài nguyên bị hệ thống thu hồi |

Không nên dùng ba khái niệm thay thế cho nhau trong thiết kế. Chẳng hạn, lưu chuỗi đường dẫn vào cấu hình chỉ lưu vị trí dự kiến; nó không bảo đảm rằng lần chạy sau đường dẫn vẫn trỏ đến đúng nội dung đã có hôm nay.

## 3. Một đường dẫn có thể trỏ tới cùng hoặc khác đối tượng

Giả sử thư mục dữ liệu có cấu trúc:

```text
application-data/
  records.log
  records-current.log
  records-link.log
```

`records-current.log` có thể là hard link của `records.log`; `records-link.log` có thể là symbolic link trỏ đến `records.log`. Ba đường dẫn khác nhau có thể dẫn đến cùng một đối tượng theo cách hệ thống tệp xử lý liên kết.

Java cung cấp `Files.isSameFile(...)` để kiểm tra hai đường dẫn hiện hữu có cùng tham chiếu đến một tệp hay không:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean refersToSameFile(Path first, Path second) throws IOException {
    return Files.isSameFile(first, second);
}
```

Phương thức này có thể cần truy cập hệ thống tệp và có thể ném `IOException`, chẳng hạn khi không thể kiểm tra một đường dẫn. Nó hữu ích để so sánh hai đường dẫn tại thời điểm kiểm tra, nhưng không khóa hệ thống tệp để bảo đảm quan hệ đó không thay đổi ngay sau khi phương thức trả về.

`Files.readAttributes(...)` cho phép lấy thuộc tính cơ bản, bao gồm `fileKey()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Object readFileKey(Path path) throws IOException {
    BasicFileAttributes attributes = Files.readAttributes(
            path,
            BasicFileAttributes.class);
    return attributes.fileKey();
}
```

`fileKey()` là giá trị opaque do provider cung cấp. Giá trị này có thể là `null`; nếu có, nó chỉ nên được dùng theo phạm vi và bảo đảm mà provider đó quy định. Không nên xem nó là ID duy nhất vĩnh viễn, ghi vào cơ sở dữ liệu rồi kỳ vọng dùng được sau khi di chuyển ổ đĩa, sao chép tệp, khôi phục backup hoặc thay đổi hệ thống tệp.

Ví dụ, khi sao chép `records.log` sang một thư mục backup, bản sao thường là một đối tượng tệp mới dù nội dung byte giống hệt. Ngược lại, khi tạo hard link, hai đường dẫn có thể cùng tham chiếu một đối tượng. So sánh nội dung, so sánh đường dẫn và so sánh định danh đối tượng là ba phép kiểm tra khác nhau.

## 4. Symbolic link và hard link ảnh hưởng thế nào?

### Symbolic link

Symbolic link là một mục tên trỏ đến một đường dẫn khác. Khi ứng dụng mở symbolic link theo cách thông thường, hệ thống sẽ phân giải liên kết và mở đối tượng tại đích. Đích có thể bị di chuyển, bị thay thế hoặc không còn tồn tại; khi đó đường dẫn qua symbolic link có thể không phân giải được.

Java cho phép kiểm tra một đường dẫn có phải symbolic link hay không bằng `Files.isSymbolicLink(path)`. Khi đọc thuộc tính, có thể dùng `LinkOption.NOFOLLOW_LINKS` để yêu cầu không đi theo liên kết trong thao tác thuộc tính:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectLink(Path path) throws IOException {
    if (Files.isSymbolicLink(path)) {
        System.out.println("Đây là symbolic link");
    }

    BasicFileAttributes attributes = Files.readAttributes(
            path,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS);
    System.out.println("Loại mục tên: " + (attributes.isSymbolicLink()
            ? "symbolic link"
            : "không phải symbolic link"));
}
```

Kiểm tra symbolic link trước khi mở tệp không loại bỏ được mọi rủi ro thay đổi đồng thời. Một tiến trình khác có thể thay mục tên giữa bước kiểm tra và bước mở. Đây là một dạng lỗi TOCTOU (*time of check to time of use*): đối tượng được kiểm tra và đối tượng được sử dụng có thể không còn là một.

### Hard link

Hard link là một mục tên bổ sung cho cùng đối tượng tệp. Xóa một hard link thường chỉ xóa mục tên đó; dữ liệu vẫn còn nếu còn hard link khác hoặc handle đang mở giữ đối tượng theo quy tắc của hệ thống. Không phải mọi hệ thống tệp hoặc quyền truy cập đều hỗ trợ tạo hard link theo cùng cách.

Vì nhiều tên có thể cùng tham chiếu một đối tượng, việc chỉ kiểm tra một tên rồi kết luận không còn ai truy cập dữ liệu là không an toàn. Khi quản lý dữ liệu quan trọng, ứng dụng cần hiểu chính sách liên kết và quyền sở hữu của thư mục dữ liệu.

## 5. Điều gì xảy ra khi đổi tên hoặc thay thế tệp?

Đổi tên thường thay đổi mục tên trong thư mục. Trên hệ thống tệp hỗ trợ thao tác nguyên tử trong cùng một hệ thống tệp, việc đổi tên có thể làm cho người đọc nhìn thấy tên cũ hoặc tên mới tại ranh giới thao tác. Tuy nhiên, hành vi cụ thể khi đích đã tồn tại và độ bền của thay đổi thư mục phụ thuộc nền tảng cùng tùy chọn API.

Một quy trình lưu dữ liệu thường dùng tệp tạm rồi thay thế tệp đích:

```text
1. Ghi phiên bản mới vào records.tmp
2. Hoàn tất ghi và yêu cầu đồng bộ nội dung tệp tạm
3. Di chuyển records.tmp thành records.log
4. Khi yêu cầu độ bền cao, xử lý đồng bộ metadata thư mục theo khả năng nền tảng
```

Giả sử tiến trình A đã mở `records.log` trước khi tiến trình B thay thế đường dẫn đó bằng một tệp mới. Trên nhiều hệ thống kiểu Unix, handle của A vẫn có thể tham chiếu đối tượng cũ, trong khi một lần mở `records.log` mới sẽ truy cập đối tượng mới. Trên Windows, khả năng đổi tên hoặc xóa một tệp đang mở còn phụ thuộc cách handle được mở và chế độ chia sẻ. Không được giả định mọi hệ điều hành đều có hành vi giống nhau.

Hệ quả thực tế là một tiến trình có thể tiếp tục đọc nội dung cũ qua channel đang mở trong khi tiến trình khác đã công bố phiên bản mới tại đường dẫn. Nếu ứng dụng cần mọi tiến trình cùng quan sát một phiên bản, cần một giao thức phối hợp rõ ràng: khóa, số phiên bản, thông báo thay đổi hoặc quy trình đóng và mở lại tài nguyên.

## 6. Channel đang mở không phải là đường dẫn

Khi mở một `FileChannel`, ứng dụng tạo một tài nguyên truy cập. Channel có thể giữ vị trí đọc/ghi riêng và thực hiện thao tác trên đối tượng đã được mở. Nếu chương trình giữ `Path` rồi gọi `Files.readString(path)` ở một thời điểm khác, thao tác đó sẽ phân giải đường dẫn tại thời điểm mới; nó có thể tìm thấy một đối tượng khác nếu mục tên đã bị thay thế.

Ví dụ minh họa khác biệt về thời điểm phân giải:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readFromOpenedChannel(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("Tệp quá lớn cho ví dụ này");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                break;
            }
        }
        buffer.flip();
        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    }
}

static byte[] readByResolvingPathAgain(Path path) throws IOException {
    return Files.readAllBytes(path);
}
```

Hai hàm trên có thể đọc hai phiên bản khác nhau nếu đường dẫn bị thay thế giữa hai lần mở. Hàm thứ nhất đọc qua channel đã mở; hàm thứ hai yêu cầu hệ thống tệp phân giải lại đường dẫn khi được gọi. Ví dụ dùng mảng byte để làm rõ ý tưởng; với tệp lớn, nên đọc theo từng buffer thay vì cấp phát toàn bộ kích thước tệp.

Tài nguyên đang mở cũng có trạng thái và giới hạn riêng:

- Channel có thể có vị trí hiện tại; các thao tác đọc/ghi dùng vị trí này có thể ảnh hưởng lẫn nhau nếu nhiều luồng chia sẻ cùng channel.
- Khóa tệp, nếu được tạo qua `FileChannel`, gắn với tài nguyên và quy tắc khóa của nền tảng. Đóng channel sẽ giải phóng các khóa liên quan.
- Một channel đã đóng không thể tiếp tục dùng; ứng dụng phải mở lại tài nguyên nếu cần truy cập.
- Việc đóng channel giải phóng handle, không đồng nghĩa xóa tệp hoặc xóa bản ghi.

## 7. Rủi ro kiểm tra rồi mới mở: TOCTOU

Một mẫu mã dễ mắc lỗi là kiểm tra tệp tồn tại, kiểm tra quyền hoặc kiểm tra symbolic link, rồi sau đó mới mở:

```java
if (Files.exists(path) && !Files.isSymbolicLink(path)) {
    // Một tiến trình khác có thể thay đổi mục tên tại đây.
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        // Đọc dữ liệu.
    }
}
```

Khoảng thời gian giữa kiểm tra và mở tạo cơ hội cho một tiến trình khác thay thế mục tên. Vì vậy, kết quả kiểm tra không phải cam kết về đối tượng sẽ được mở sau đó.

Đối với dữ liệu thông thường trong thư mục do ứng dụng sở hữu, cách xử lý có thể là:

1. Mở tài nguyên trực tiếp với tùy chọn phù hợp và xử lý ngoại lệ nếu thao tác thất bại.
2. Đọc thuộc tính của tài nguyên hoặc đường dẫn trong cùng quy trình làm việc, rồi xác minh dữ liệu sau khi mở khi API và nền tảng cho phép.
3. Dùng thư mục dữ liệu có quyền truy cập được kiểm soát, tránh cho tác nhân không tin cậy thay thế mục tên.
4. Với thao tác nhạy cảm trong thư mục có thể bị thay đổi đồng thời, cân nhắc API thao tác tương đối theo thư mục như `SecureDirectoryStream` nếu provider hỗ trợ; không giả định API này luôn có sẵn.

`toRealPath()` giúp phân giải một đường dẫn tại thời điểm gọi, nhưng nếu sau đó ứng dụng mở lại chuỗi đường dẫn, nó vẫn có thể gặp thay đổi đồng thời. Chuyển đường dẫn thành dạng tuyệt đối hoặc canonical không tự tạo ra một handle an toàn và không loại bỏ TOCTOU.

## 8. Áp dụng vào thiết kế lưu trữ bền vững

Khi thiết kế một kho tệp, cần xác định rõ trách nhiệm của từng khái niệm:

| Công việc | Khái niệm cần quan tâm | Câu hỏi thiết kế |
|---|---|---|
| Lưu vị trí dữ liệu trong cấu hình | `Path` hoặc chuỗi đường dẫn | Đường dẫn tương đối dựa trên thư mục nào? Ai có quyền thay đổi thư mục? |
| Phát hiện hai tên cùng trỏ một đối tượng | Định danh tệp, `Files.isSameFile` | Hai mục tên có phải cùng một đối tượng tại thời điểm kiểm tra? |
| Kiểm tra thuộc tính đối tượng | `BasicFileAttributes`, `fileKey()` | Provider có cung cấp file key không và bảo đảm của nó là gì? |
| Đọc/ghi một phiên bản dữ liệu | `FileChannel` hoặc stream đang mở | Channel đang truy cập phiên bản nào? Khi nào phải đóng và mở lại? |
| Cập nhật nguyên tử | Tệp tạm, di chuyển/đổi tên | Người đọc đang mở có thể tiếp tục nhìn thấy phiên bản cũ không? |
| Phối hợp nhiều tiến trình | `FileLock` và giao thức phiên bản | Mọi tiến trình có tuân theo cùng một quy ước khóa không? |
| Khôi phục sau sự cố | Bản ghi, backup và metadata | Đường dẫn hiện tại có trỏ đến bản đã xác minh hay không? |

### Ví dụ: đọc một bản ghi theo phiên bản

Giả sử ứng dụng lưu bản ghi hiện hành ở `records/current.json`. Một thành phần có thể mở tệp và giữ channel để đọc. Trong khi đó, thành phần ghi tạo tệp tạm rồi thay thế tên `current.json` bằng phiên bản mới.

Nếu reader giữ channel cũ, nó có thể tiếp tục đọc phiên bản đã mở. Reader mới mở `current.json` sau khi thay thế có thể đọc phiên bản mới. Nếu ứng dụng cần tránh việc hai thành phần xử lý hai phiên bản khác nhau mà không biết, có thể đưa số phiên bản vào nội dung bản ghi, ví dụ:

```json
{
  "formatVersion": 1,
  "recordVersion": 42,
  "updatedAt": "2026-12-09T02:00:00Z",
  "payload": {
    "state": "active"
  }
}
```

Khi đọc, ứng dụng kiểm tra `formatVersion` và `recordVersion`, sau đó gắn phiên bản này với trạng thái đã nạp trong bộ nhớ. Khi ghi, ứng dụng có thể xác minh phiên bản nền chưa bị tiến trình khác thay đổi trước khi công bố phiên bản mới. Việc so sánh phiên bản không thay thế khóa hoặc thao tác nguyên tử; nó bổ sung một cách phát hiện xung đột ở tầng ứng dụng.

### Quản lý vòng đời tài nguyên

Nên giới hạn phạm vi channel và stream bằng `try-with-resources` để bảo đảm tài nguyên được đóng khi hoàn tất:

```java
try (FileChannel channel = FileChannel.open(
        Path.of("data", "records.log"),
        StandardOpenOption.READ)) {
    // Thực hiện các thao tác đọc cần thiết.
}
```

Tránh giữ channel mở lâu hơn mức cần thiết nếu ứng dụng thường xuyên thay thế tệp, cần giải phóng khóa hoặc chạy trên nền tảng hạn chế thao tác đổi tên/xóa tệp đang mở. Nếu thiết kế chủ động giữ channel lâu dài, phải quy định cách phát hiện phiên bản cũ, cách đóng và mở lại, cùng cách phối hợp với writer.

## 9. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| `Path` chính là tệp | `Path` chỉ biểu diễn cách tìm một mục tên trong hệ thống tệp |
| Hai đường dẫn khác nhau luôn là hai tệp khác nhau | Hard link hoặc symbolic link có thể khiến nhiều đường dẫn dẫn đến cùng đối tượng |
| Hai chuỗi đường dẫn giống nhau luôn chỉ cùng dữ liệu theo thời gian | Mục tên có thể bị thay thế giữa hai lần truy cập |
| `fileKey()` là ID vĩnh viễn | Giá trị có thể null, phụ thuộc provider và không phải định danh lưu trữ lâu dài có tính khả chuyển |
| Đổi tên tệp sẽ tự cập nhật mọi `Path` trong chương trình | Đối tượng `Path` không tự theo dõi thay đổi của hệ thống tệp |
| Channel đang mở luôn đọc nội dung mới nhất tại đường dẫn | Channel có thể tiếp tục gắn với đối tượng đã mở trước khi đường dẫn bị thay thế |
| `toRealPath()` loại bỏ mọi cuộc đua đường dẫn | Đường dẫn vẫn có thể thay đổi sau khi phân giải và trước khi mở |
| Đóng channel là xóa tệp | Đóng channel giải phóng tài nguyên truy cập; mục tên và dữ liệu vẫn được quản lý riêng |

## 10. Checklist khi xử lý tệp quan trọng

- [ ] Xác định đường dẫn tương đối được neo vào thư mục nào; ưu tiên truyền `Path` rõ ràng vào thành phần lưu trữ.
- [ ] Không dùng so sánh chuỗi hoặc `normalize()` để kết luận hai đường dẫn cùng đối tượng.
- [ ] Khi cần so sánh hai mục tên hiện hữu, cân nhắc `Files.isSameFile()` và xử lý `IOException`.
- [ ] Không phụ thuộc `fileKey()` như một định danh vĩnh viễn hoặc có thể mang sang hệ thống khác.
- [ ] Xác định ứng dụng có cho phép symbolic link hoặc hard link trong thư mục dữ liệu hay không.
- [ ] Hiểu rằng channel đã mở có thể tiếp tục gắn với phiên bản cũ khi tên tệp được thay thế; kiểm tra hành vi trên hệ điều hành triển khai.
- [ ] Dùng `try-with-resources` để đóng channel và stream đúng lúc.
- [ ] Tránh dựa vào kết quả kiểm tra đường dẫn ở một thời điểm để bảo đảm đối tượng được mở ở thời điểm sau.
- [ ] Thiết kế khóa và số phiên bản nếu nhiều tiến trình có thể cùng đọc hoặc ghi.
- [ ] Kiểm thử đổi tên, thay thế, symbolic link, hard link và mở đồng thời trên hệ thống tệp mục tiêu.

## 11. Tự kiểm tra

1. Vì sao `Path.of("data/records.log")` vẫn có thể được tạo khi tệp chưa tồn tại?
2. Hai đường dẫn khác nhau có thể cùng tham chiếu một đối tượng tệp trong những trường hợp nào?
3. `Files.isSameFile()` và so sánh hai chuỗi đường dẫn trả lời hai câu hỏi khác nhau ra sao?
4. Vì sao không nên lưu `fileKey()` làm ID vĩnh viễn cho một bản ghi trong hệ thống backup?
5. Nếu tiến trình A đã mở một channel rồi tiến trình B thay thế tệp tại cùng đường dẫn, A và một reader mở mới có thể nhìn thấy những phiên bản nào?
6. Vì sao kiểm tra `Files.exists()` rồi mới gọi `FileChannel.open()` có thể tạo ra lỗi TOCTOU?
7. Khi nào ứng dụng cần đóng và mở lại channel sau một lần cập nhật nguyên tử?

Một hệ thống lưu trữ tệp đáng tin cậy cần phân biệt vị trí, đối tượng và tài nguyên truy cập. `Path` giúp ứng dụng tìm một mục tên; hệ thống tệp quyết định mục tên đó đang tham chiếu đối tượng nào; channel hoặc stream giữ tài nguyên mà chương trình đã mở. Khi đổi tên, thay thế, liên kết hoặc truy cập đồng thời, ba lớp này có thể thay đổi độc lập. Hiểu được ranh giới đó giúp ứng dụng tránh đọc nhầm phiên bản, phối hợp nhiều tiến trình chính xác hơn và xây dựng quy trình ghi, khôi phục dữ liệu an toàn hơn.
