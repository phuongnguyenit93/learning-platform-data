# Nội dung tệp và siêu dữ liệu của tệp

Trong Java, lưu dữ liệu bền vững bằng tệp bắt đầu từ việc hiểu hai phần thường đi cùng nhau: **nội dung tệp** và **siêu dữ liệu của tệp**. Nội dung là dãy byte mà ứng dụng đọc, ghi và diễn giải theo một định dạng. Siêu dữ liệu mô tả tệp trong hệ thống tệp, chẳng hạn kích thước, thời điểm sửa đổi, loại đối tượng và quyền truy cập. Ứng dụng còn có thể định nghĩa siêu dữ liệu riêng để quản lý phiên bản bản ghi, mã định danh hoặc checksum.

Phân biệt đúng các phần này giúp chương trình đọc dữ liệu chính xác, phát hiện thay đổi, xử lý lỗi và tổ chức lưu trữ an toàn. Đây là nền tảng cho các thao tác Java NIO.2 với `Path`, `Files`, định dạng bản ghi và thư mục trong module `DATA_PERSISTENCE_FILE_PERSISTENCE`.

Các ví dụ sử dụng API có trong Java 11 trở lên, bao gồm `Path.of`, `Files.readString` và `Files.writeString`.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích nội dung tệp được lưu dưới dạng byte và vì sao cần biết định dạng, encoding khi đọc dữ liệu.
- Phân biệt siêu dữ liệu của hệ thống tệp với thông tin nằm bên trong định dạng dữ liệu của ứng dụng.
- Đọc các thuộc tính cơ bản của tệp bằng Java NIO.2.
- Nhận biết giới hạn của tên tệp, phần mở rộng, dấu thời gian và quyền truy cập khi dùng chúng làm căn cứ cho logic ứng dụng.
- Chọn cách tổ chức nội dung và siêu dữ liệu phù hợp với yêu cầu lưu trữ bền vững.

## 1. Tệp, đường dẫn và nội dung

Một tệp thông thường có thể được xem là một dãy byte được hệ thống tệp quản lý. Ứng dụng quyết định cách diễn giải dãy byte đó. Ví dụ, cùng một dãy byte có thể được đọc như văn bản UTF-8, ảnh PNG, dữ liệu nén hoặc một định dạng bản ghi do ứng dụng tự thiết kế.

Trong Java NIO.2, `Path` biểu diễn **đường dẫn** đến một đối tượng trong hệ thống tệp; bản thân `Path` không chứa nội dung tệp. `Files` cung cấp các thao tác đọc, ghi, sao chép, di chuyển và truy vấn thuộc tính của đối tượng được chỉ đến. Đường dẫn tương đối còn phụ thuộc vào thư mục làm việc hiện tại của tiến trình, vì vậy ứng dụng nên xác định rõ thư mục dữ liệu thay vì giả định mọi môi trường chạy đều có cùng working directory.

```java
import java.nio.file.Path;

Path dataDirectory = Path.of("data");
Path recordFile = dataDirectory.resolve("records.txt");
```

`recordFile` chỉ mô tả vị trí dự kiến của tệp. Muốn biết đối tượng đó có tồn tại, có phải tệp thường hay không, hoặc chứa bao nhiêu byte, chương trình phải thực hiện thao tác I/O tương ứng. Giữa lúc kiểm tra đường dẫn và lúc mở tệp, trạng thái hệ thống tệp vẫn có thể thay đổi.

### Nội dung dạng văn bản và dạng nhị phân

Byte không tự mang ý nghĩa văn bản. Khi chuyển byte thành ký tự, chương trình cần biết bộ mã ký tự (encoding). Nếu một tệp được ghi bằng UTF-8 nhưng lại được đọc bằng một charset khác, ký tự tiếng Việt có thể bị sai hoặc không giải mã được.

Với tệp văn bản, hãy chỉ rõ charset:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
```

Với tệp nhỏ, `Files.readString(path, StandardCharsets.UTF_8)` hoặc `Files.readAllBytes(path)` có thể thuận tiện. Không nên nạp toàn bộ tệp lớn vào bộ nhớ: hãy dùng `InputStream`, `BufferedInputStream`, `Reader` hoặc `BufferedReader` để xử lý theo từng phần. Cách đọc theo luồng cũng giúp giới hạn bộ nhớ và phát hiện lỗi I/O trong quá trình xử lý.

Tệp nhị phân cần được xử lý như byte, không chuyển tùy tiện sang chuỗi:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path image = Path.of("data", "photo.bin");
byte[] buffer = new byte[8192];

try (InputStream input = Files.newInputStream(image)) {
    int count;
    while ((count = input.read(buffer)) != -1) {
        // Xử lý buffer[0..count), ví dụ ghi sang đích khác.
    }
}
```

### Định dạng dữ liệu nằm trong nội dung

Hệ thống tệp không hiểu cấu trúc nghiệp vụ của ứng dụng. Nếu ứng dụng lưu danh sách giao dịch, nội dung tệp có thể gồm nhiều bản ghi JSON Lines, CSV, văn bản có phân cách hoặc định dạng nhị phân riêng. Chương trình phải xác định quy tắc phân tích, thứ tự trường, encoding, phiên bản định dạng và cách xử lý bản ghi lỗi.

Một định dạng nhị phân tự thiết kế có thể có cấu trúc như sau:

```text
+----------------+----------------+----------------+----------------+
| Magic number   | Format version | Payload length | Checksum       |
+----------------+----------------+----------------+----------------+
| Payload: các bản ghi đã mã hóa                                  ... |
+---------------------------------------------------------------------+
```

Magic number giúp nhận diện định dạng; version cho phép thay đổi cấu trúc theo thời gian; payload length hỗ trợ kiểm tra ranh giới dữ liệu; checksum giúp phát hiện một số dạng hỏng nội dung. Các trường này là **một phần của nội dung tệp**, vì chúng được ghi vào dãy byte và do ứng dụng định nghĩa. Chúng không phải thuộc tính do hệ thống tệp tự cung cấp.

Khi đọc định dạng có cấu trúc, hãy kiểm tra độ dài và phiên bản trước khi cấp phát bộ nhớ hoặc phân tích payload. Không tin một độ dài lấy từ tệp nếu chưa kiểm tra giới hạn hợp lý. Một tệp có kích thước hợp lệ ở cấp hệ thống tệp vẫn có thể chứa dữ liệu sai định dạng hoặc dữ liệu được tạo có chủ đích để làm ứng dụng tiêu thụ quá nhiều tài nguyên.

## 2. Siêu dữ liệu của hệ thống tệp

Siêu dữ liệu (metadata) mô tả đối tượng được hệ thống tệp quản lý. Tùy hệ điều hành và nhà cung cấp `FileSystem`, metadata có thể bao gồm:

| Thuộc tính | Ý nghĩa và lưu ý |
|---|---|
| Tên và đường dẫn | Vị trí tên của đối tượng trong cây thư mục; đường dẫn có thể đổi khi di chuyển hoặc đổi tên. |
| Kích thước | Số byte của tệp; thường hữu ích để ước lượng dung lượng, nhưng không chứng minh nội dung đúng. |
| Thời điểm tạo | Thời điểm tạo được hệ thống tệp ghi nhận nếu nhà cung cấp hỗ trợ; nếu không hỗ trợ, giá trị có thể bằng thời điểm sửa đổi. |
| Thời điểm sửa đổi | Thời điểm sửa đổi nội dung được hệ thống tệp ghi nhận; độ chính xác và cách cập nhật phụ thuộc hệ thống. |
| Thời điểm truy cập | Thời điểm truy cập gần nhất nếu được hỗ trợ và nếu chính sách hệ thống cho phép cập nhật. |
| Loại đối tượng | Tệp thường, thư mục, symbolic link hoặc loại đối tượng khác. |
| Quyền và chủ sở hữu | Quy định ai có thể đọc, ghi hoặc thực thi; mô hình quyền phụ thuộc nền tảng. |
| Định danh nội bộ | Một số nhà cung cấp cung cấp khóa nhận diện đối tượng; giá trị có thể không tồn tại hoặc không ổn định lâu dài. |

Java NIO.2 cung cấp `BasicFileAttributes` để đọc nhóm thuộc tính cơ bản:

Đoạn mã sau là phần thân của một phương thức khai báo `throws IOException` hoặc có xử lý ngoại lệ tương ứng.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path path = Path.of("data", "records.txt");

BasicFileAttributes attributes = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

System.out.println("Regular file: " + attributes.isRegularFile());
System.out.println("Directory: " + attributes.isDirectory());
System.out.println("Symbolic link: " + attributes.isSymbolicLink());
System.out.println("Size: " + attributes.size() + " bytes");
System.out.println("Created: " + attributes.creationTime());
System.out.println("Modified: " + attributes.lastModifiedTime());
System.out.println("Accessed: " + attributes.lastAccessTime());
System.out.println("File key: " + attributes.fileKey());
```

`Files.readAttributes` thực hiện truy vấn thật và có thể ném `IOException` nếu đường dẫn không tồn tại, không đủ quyền hoặc xảy ra lỗi I/O. Trong ví dụ, `NOFOLLOW_LINKS` yêu cầu đọc thuộc tính của symbolic link nếu chính đường dẫn là link. Bỏ tùy chọn này thường khiến thao tác đi theo link và đọc thuộc tính của đích. Chọn cách nào phụ thuộc vào việc ứng dụng muốn kiểm tra link hay đối tượng mà link trỏ tới.

Một số thuộc tính có giới hạn quan trọng:

- `fileKey()` có thể trả về `null`. Khi có giá trị, nó chỉ có ý nghĩa theo nhà cung cấp; không nên coi nó là mã định danh ổn định qua lần khởi động, thao tác sao chép hoặc hệ thống tệp khác.
- `creationTime()` có thể được suy ra hoặc có ý nghĩa khác nhau nếu nền tảng không lưu thời điểm tạo theo cách mà ứng dụng mong đợi.
- `lastAccessTime()` có thể không được cập nhật thường xuyên vì chính sách hiệu năng hoặc cấu hình của hệ thống tệp.
- `size()` trả về số byte, không phải số ký tự, số bản ghi hay dung lượng cấp phát thực tế trên thiết bị lưu trữ.

Vì vậy, metadata phù hợp cho chẩn đoán và quyết định vận hành có giới hạn; nó không tự chứng minh tính toàn vẹn hoặc tính đúng đắn của dữ liệu nghiệp vụ.

## 3. Các nhóm thuộc tính và mức độ hỗ trợ

Ngoài nhóm thuộc tính cơ bản, Java có các attribute view để truy cập thuộc tính đặc thù của nền tảng:

| Attribute view | Ví dụ thông tin | Khả năng di động |
|---|---|---|
| `BasicFileAttributeView` | Kích thước, loại đối tượng, các mốc thời gian, file key | Rộng nhất; phù hợp cho nhu cầu thông thường. |
| `PosixFileAttributeView` | Chủ sở hữu, nhóm, quyền đọc/ghi/thực thi kiểu POSIX | Chỉ có trên hệ thống/provider hỗ trợ POSIX. |
| `DosFileAttributeView` | Cờ read-only, hidden, system, archive | Phụ thuộc provider có hỗ trợ thuộc tính DOS. |
| `AclFileAttributeView` | Danh sách quyền truy cập ACL | Phụ thuộc hệ thống và provider. |
| `UserDefinedFileAttributeView` | Thuộc tính do ứng dụng hoặc người dùng định nghĩa | Không được mọi hệ thống tệp hỗ trợ; giới hạn tên và kích thước tùy provider. |

Có thể kiểm tra khả năng hỗ trợ trước khi sử dụng view:

Đoạn mã sau cũng cần được đặt trong phương thức xử lý hoặc khai báo `IOException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFileAttributes;

Path path = Path.of("data", "records.txt");
PosixFileAttributeView view = Files.getFileAttributeView(
        path,
        PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view != null) {
    PosixFileAttributes posix = view.readAttributes();
    System.out.println("Owner: " + posix.owner().getName());
    System.out.println("Permissions: " + posix.permissions());
} else {
    System.out.println("POSIX attributes are not supported here.");
}
```

Không nên giả định chương trình chạy trên Windows, Linux, macOS, ổ mạng hoặc filesystem ảo đều có cùng tập thuộc tính. Hãy kiểm tra view có sẵn và xử lý `IOException` hoặc `UnsupportedOperationException` khi thao tác cụ thể không được hỗ trợ.

## 4. Phân biệt metadata hệ thống và metadata ứng dụng

Trong một hệ thống lưu trữ, từ metadata thường được dùng cho ba nhóm thông tin khác nhau:

1. **Metadata của hệ thống tệp**: kích thước, thời gian sửa đổi, quyền truy cập, loại đối tượng. Hệ điều hành hoặc provider quản lý nhóm này.
2. **Metadata của định dạng tệp**: magic number, phiên bản schema, số lượng bản ghi, checksum hoặc chỉ mục được mã hóa bên trong tệp. Ứng dụng đọc và ghi nhóm này như nội dung.
3. **Metadata nghiệp vụ của ứng dụng**: mã chủ sở hữu dữ liệu, trạng thái xử lý, phiên bản logic, nguồn dữ liệu hoặc thời điểm nghiệp vụ. Thông tin này có thể được lưu trong header, trong từng bản ghi, trong tệp sidecar hoặc trong cơ sở dữ liệu.

Ví dụ, `lastModifiedTime` cho biết hệ thống tệp ghi nhận thời điểm sửa đổi, còn `updatedAt` trong bản ghi JSON có thể biểu thị thời điểm nghiệp vụ cập nhật một đơn hàng. Hai giá trị có thể khác nhau: ứng dụng có thể sao chép tệp, khôi phục bản backup hoặc chỉnh metadata mà không thay đổi thời điểm nghiệp vụ trong nội dung.

Nếu lưu metadata ứng dụng trong tệp sidecar, ví dụ `records.dat` và `records.dat.meta`, hãy xác định cách giữ hai tệp nhất quán. Việc thay thế nguyên tử từng tệp không tự tạo thành một giao dịch nguyên tử cho cả cặp. Nếu nội dung và metadata bắt buộc luôn khớp nhau, cân nhắc đặt chúng trong cùng một định dạng container, dùng manifest có phiên bản hoặc dùng cơ chế giao dịch phù hợp.

## 5. Loại tệp và phần mở rộng không xác nhận nội dung

Tên như `records.json` là quy ước hữu ích cho con người và công cụ, nhưng phần mở rộng không chứng minh byte bên trong là JSON hợp lệ. Tương tự, MIME type không phải bằng chứng tuyệt đối về nguồn gốc hoặc độ an toàn của tệp.

Java cung cấp `Files.probeContentType(path)` để hỏi provider hoặc cơ chế nhận diện loại nội dung:

Ví dụ giả định `path` đã được khởi tạo và phương thức bao quanh khai báo `throws IOException`.

```java
String contentType = Files.probeContentType(path);
if (contentType == null) {
    System.out.println("Không xác định được content type");
} else {
    System.out.println("Content type: " + contentType);
}
```

Kết quả có thể là `null` và cách nhận diện phụ thuộc nền tảng, cấu hình hoặc phần mở rộng. Ứng dụng vẫn phải phân tích nội dung theo định dạng mong đợi, kiểm tra giới hạn kích thước và xử lý dữ liệu sai định dạng. Không dùng tên tệp hoặc MIME type do bên gửi cung cấp làm cơ chế xác thực duy nhất.

## 6. Thời gian, kích thước và tính toàn vẹn

Kích thước và dấu thời gian rất tiện cho việc liệt kê tệp, hiển thị thông tin hoặc quyết định có cần tải lại một bản sao hay không. Tuy nhiên, hai tệp có cùng kích thước và thời điểm sửa đổi vẫn có thể chứa byte khác nhau. Dấu thời gian có thể bị thay đổi, bị làm tròn theo độ phân giải của filesystem hoặc được giữ lại khi sao chép.

Khi cần xác nhận nội dung không bị thay đổi, hãy tính hash trên byte thực tế, chẳng hạn SHA-256, và so sánh với giá trị tin cậy được lưu ở nơi phù hợp. Hash chỉ phát hiện sai khác khi giá trị tham chiếu được bảo vệ; nếu kẻ tấn công có thể thay cả tệp lẫn checksum đi kèm, checksum đơn thuần không chứng minh nguồn gốc dữ liệu. Với yêu cầu xác thực nguồn gốc, cần cơ chế chữ ký hoặc MAC và quản lý khóa phù hợp.

Khi cập nhật tệp quan trọng, quy trình thường dùng là ghi nội dung mới vào tệp tạm trong cùng thư mục, kiểm tra dữ liệu đã ghi, rồi di chuyển tệp tạm sang tên đích. Java hỗ trợ yêu cầu di chuyển nguyên tử:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

Path target = Path.of("data", "records.txt").toAbsolutePath();
Path parent = target.getParent();
Path temporary = Files.createTempFile(parent, ".records-", ".tmp");

try {
    Files.writeString(
            temporary,
            "id=1001\nstatus=READY\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);

    try {
        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException ex) {
        // Chỉ dùng fallback khi chính sách ứng dụng chấp nhận việc
        // thay thế không có bảo đảm nguyên tử.
        Files.move(temporary, target,
                StandardCopyOption.REPLACE_EXISTING);
    }
} finally {
    Files.deleteIfExists(temporary);
}
```

`ATOMIC_MOVE` phụ thuộc khả năng của filesystem và provider. Nếu yêu cầu nguyên tử là bắt buộc, ứng dụng phải xem `AtomicMoveNotSupportedException` là lỗi cần xử lý theo chính sách, thay vì tự động chấp nhận fallback. Tệp tạm nên nằm cùng filesystem với tệp đích để tăng khả năng hỗ trợ thao tác đổi tên nguyên tử.

Khi `target` đã tồn tại, hợp đồng của `Files.move` với `ATOMIC_MOVE` để ngỏ việc thay thế cho implementation quyết định: provider có thể thay tệp cũ hoặc ném `IOException`. Trong trường hợp này, `REPLACE_EXISTING` không tạo ra một bảo đảm di động rằng mọi provider đều thay thế tệp cũ. Hãy kiểm thử hành vi trên filesystem triển khai và xác định rõ chính sách nếu không thể thay thế nguyên tử.

Di chuyển nguyên tử chủ yếu bảo vệ cách tên đích chuyển từ phiên bản cũ sang phiên bản mới khi provider hỗ trợ. Nó không tự bảo đảm dữ liệu đã được ghi bền vững qua mất điện. Với yêu cầu durability cao, cần xem xét `FileChannel.force(true)` để yêu cầu đẩy nội dung và metadata của tệp xuống thiết bị; việc đồng bộ entry của thư mục và bảo đảm sau sự cố vẫn phụ thuộc nền tảng. Backup, kiểm tra khôi phục và kiểm thử trên filesystem triển khai thực tế vẫn cần thiết.

## 7. Những lỗi dễ gặp khi làm việc với metadata

### Coi `exists` là bảo đảm rằng lần mở tiếp theo sẽ thành công

`Files.exists(path)` hữu ích để hiển thị trạng thái tại thời điểm kiểm tra, nhưng kết quả có thể là `false` khi không xác định được trạng thái do thiếu quyền hoặc lỗi khác. Tệp cũng có thể bị xóa, đổi tên hoặc thay bằng symbolic link ngay sau khi kiểm tra. Vì vậy, hãy thực hiện thao tác cần thiết và xử lý ngoại lệ của chính thao tác đó.

```java
try (var input = Files.newInputStream(path)) {
    // Đọc dữ liệu.
} catch (IOException e) {
    // Xử lý tệp không tồn tại, không đủ quyền hoặc lỗi I/O.
}
```

### Dùng `lastModifiedTime` làm phiên bản dữ liệu

Hai lần ghi có thể có cùng dấu thời gian do độ phân giải của filesystem. Một chương trình khác cũng có thể chủ động đặt lại thời gian sửa đổi. Nếu cần phát hiện phiên bản hoặc thay đổi nội dung, hãy dùng số phiên bản do ứng dụng quản lý hoặc hash nội dung, tùy yêu cầu.

### Giả định mọi nền tảng có cùng quyền và thuộc tính

Quyền POSIX, ACL, cờ DOS và thuộc tính người dùng không được hỗ trợ đồng nhất. Kiểm tra khả năng của attribute view và thiết kế fallback rõ ràng. Đồng thời, `Files.isReadable` hoặc `Files.isWritable` chỉ phản ánh trạng thái quan sát tại lúc gọi; thao tác thực tế vẫn có thể thất bại.

### Tin đường dẫn do người dùng cung cấp

Nếu ứng dụng ghép tên tệp từ dữ liệu đầu vào, hãy chuẩn hóa và kiểm tra đường dẫn để ngăn truy cập ra ngoài thư mục dữ liệu dự kiến. Cần quyết định rõ cách xử lý symbolic link, vì một đường dẫn trông có vẻ nằm trong thư mục gốc vẫn có thể dẫn đến vị trí khác thông qua link. Không dựa riêng vào phép so sánh chuỗi đường dẫn để đưa ra quyết định bảo mật.

## 8. Quy trình kiểm tra một tệp trong ứng dụng Java

Khi tiếp nhận hoặc khôi phục một tệp dữ liệu, có thể tổ chức việc kiểm tra theo thứ tự sau:

1. **Xác định đường dẫn** từ thư mục dữ liệu đã cấu hình và tên tệp hợp lệ.
2. **Kiểm tra loại đối tượng** bằng thuộc tính cơ bản; quyết định có chấp nhận symbolic link hay chỉ tệp thường.
3. **Kiểm tra kích thước** trước khi đọc, áp dụng giới hạn phù hợp với nghiệp vụ và tài nguyên.
4. **Mở tệp với cách đọc phù hợp**: chỉ rõ charset cho văn bản, dùng stream cho dữ liệu lớn hoặc nhị phân.
5. **Kiểm tra định dạng bên trong**: magic number, phiên bản, độ dài trường, cấu trúc bản ghi và các quy tắc nghiệp vụ.
6. **Kiểm tra tính toàn vẹn** bằng checksum hoặc hash nếu định dạng và quy trình lưu trữ có hỗ trợ.
7. **Ghi nhận lỗi và kết quả** đủ để chẩn đoán; không xem metadata quan sát được là bằng chứng duy nhất về tính hợp lệ.

Các bước này nên được kiểm thử với tệp rỗng, tệp lớn, tệp bị cắt giữa chừng, encoding không hợp lệ, sai phiên bản, thiếu quyền, symbolic link và lỗi thiết bị. Nếu ứng dụng cần phục hồi sau sự cố, hãy kiểm thử cả trường hợp chương trình dừng giữa lúc ghi và xác minh quy trình backup có thể khôi phục dữ liệu đọc được.

## 9. Nguyên tắc thiết kế cần ghi nhớ

- Nội dung tệp là byte; muốn diễn giải đúng phải biết encoding và định dạng.
- `Path` xác định vị trí, còn `Files` thực hiện thao tác và truy vấn trạng thái.
- Dùng `BasicFileAttributes` cho thông tin cơ bản; chỉ dùng attribute view đặc thù sau khi kiểm tra khả năng hỗ trợ.
- Phần mở rộng và MIME type là gợi ý, không thay thế việc kiểm tra định dạng thực tế.
- Metadata của filesystem, metadata của định dạng và metadata nghiệp vụ có nguồn gốc, vòng đời và mức độ tin cậy khác nhau.
- Không dùng kích thước hoặc timestamp làm bằng chứng toàn vẹn; dùng hash hoặc cơ chế xác thực phù hợp khi cần.
- Với dữ liệu quan trọng, kết hợp ghi an toàn, xử lý đồng thời, backup và kiểm thử phục hồi theo yêu cầu của hệ thống.

## Bài tập thực hành

Tạo chương trình Java nhận một đường dẫn tệp từ cấu hình và in ra loại đối tượng, kích thước, thời điểm sửa đổi và content type. Sau đó mở tệp theo UTF-8, đọc từng dòng và đếm số bản ghi. Thử chạy với một thư mục, symbolic link, tệp rỗng, tệp không tồn tại và tệp có nội dung không phải UTF-8.

Tiếp theo, thêm một trường `formatVersion` vào header hoặc mỗi bản ghi. Tạo hai phiên bản tệp dữ liệu, viết logic từ chối phiên bản không hỗ trợ và kiểm tra checksum trước khi chấp nhận payload. Cuối cùng, mô phỏng tiến trình dừng trước và sau bước di chuyển tệp tạm để đánh giá ứng dụng phục hồi trạng thái như thế nào.
