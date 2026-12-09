# Ý nghĩa của kích thước và các dấu thời gian của tệp

Khi một ứng dụng Java quản lý dữ liệu bằng tệp, kích thước và dấu thời gian thường là những metadata đầu tiên được dùng để quyết định tệp có cần đọc lại, sao lưu, dọn dẹp hay phục hồi hay không. Tuy nhiên, các con số này chỉ có ý nghĩa khi hiểu rõ chúng đo điều gì, được hệ thống tệp cập nhật ra sao và có thể sai lệch trong những tình huống nào.

`Files.size(path)` trả về kích thước logic của tệp theo byte. `BasicFileAttributes` cung cấp kích thước cùng các mốc thời gian như lần sửa đổi cuối, lần truy cập cuối và thời điểm tạo nếu hệ thống tệp hỗ trợ. Đây là thông tin hữu ích để quan sát và lập chính sách, nhưng không phải bằng chứng tuyệt đối về nội dung, danh tính hay độ bền của dữ liệu.

Trong lưu trữ bền vững, cần phân biệt kích thước logic với dung lượng thực chiếm trên thiết bị; phân biệt thời điểm sửa đổi, truy cập, tạo với thời điểm metadata thay đổi; đồng thời hiểu rằng độ chính xác, khả năng cập nhật và cách diễn giải những thuộc tính này phụ thuộc filesystem, hệ điều hành và provider Java.

## 1. Metadata của tệp là gì?

Metadata là thông tin mô tả một đối tượng trong hệ thống tệp. Tùy nền tảng và filesystem, metadata có thể gồm:

- Kích thước tệp.
- Các dấu thời gian: sửa đổi, truy cập, tạo hoặc thay đổi metadata.
- Loại đối tượng: tệp thường, thư mục, symbolic link hay đối tượng khác.
- Quyền truy cập, owner, group và các thuộc tính DOS/POSIX.
- Khóa định danh của tệp do filesystem/provider cung cấp.

Java NIO cung cấp các lớp và API chính:

| API | Vai trò |
|---|---|
| `Path` | Biểu diễn vị trí của tệp hoặc thư mục. |
| `Files.size(Path)` | Đọc kích thước theo byte. |
| `Files.getLastModifiedTime(Path)` | Đọc thời điểm sửa đổi cuối. |
| `Files.readAttributes(...)` | Đọc một nhóm thuộc tính trong một lần gọi. |
| `BasicFileAttributes` | Giao diện thuộc tính cơ bản, tương đối độc lập nền tảng. |
| `BasicFileAttributeView` | Đọc và cập nhật một số thuộc tính cơ bản. |
| `FileTime` | Biểu diễn một mốc thời gian của filesystem. |

Ví dụ, một tệp `snapshot.dat` có thể có kích thước 12.000 byte, thời điểm sửa đổi cuối là 09:30 UTC và là một tệp thường. Những thông tin đó giúp ứng dụng mô tả trạng thái của tệp tại thời điểm đọc metadata. Chúng không cho biết payload có đúng schema, checksum có hợp lệ hay bản ghi đã được đồng bộ bền vững hay chưa.

## 2. Kích thước tệp đo điều gì?

### 2.1. Kích thước logic theo byte

`Files.size(path)` trả về một giá trị `long` biểu diễn kích thước của tệp theo byte. Với tệp thường, đây là số byte logic mà nội dung tệp biểu diễn, không phải số ký tự và cũng không nhất thiết là số byte vật lý đã chiếm trên thiết bị.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileSizeExample {
    private FileSizeExample() {}

    public static long sizeInBytes(Path path) throws IOException {
        return Files.size(path);
    }
}
```

Giá trị trả về có kiểu `long` để hỗ trợ tệp lớn. Không ép sang `int` nếu chưa kiểm tra giới hạn, vì phép chuyển kiểu có thể làm tràn hoặc mất thông tin. API cũng có thể ném `IOException` nếu không đọc được metadata, đường dẫn không còn hợp lệ hoặc provider gặp lỗi.

### 2.2. Byte không phải ký tự

Kích thước của tệp văn bản phụ thuộc encoding. Một ký tự có thể chiếm một hoặc nhiều byte trong UTF-8. Trong Java, `String.length()` đếm đơn vị mã UTF-16 (code unit), không phải số byte đã ghi và cũng không luôn bằng số Unicode code point.

Ví dụ:

```java
import java.nio.charset.StandardCharsets;

String value = "Aé中🙂";
int utf16Units = value.length();
int codePoints = value.codePointCount(0, value.length());
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

System.out.println("UTF-16 units = " + utf16Units);
System.out.println("Code points = " + codePoints);
System.out.println("UTF-8 bytes = " + utf8Bytes);
```

Ba con số có thể khác nhau. Nếu ứng dụng ghi chuỗi bằng `Files.writeString`, `OutputStreamWriter` hoặc `BufferedWriter`, kích thước cuối cùng phụ thuộc encoding đã chọn và nội dung byte thực sự được ghi. Nếu cần giới hạn dung lượng upload hoặc log, hãy đo số byte sau khi mã hóa hoặc đếm byte trong quá trình stream, thay vì dùng `String.length()`.

### 2.3. Kích thước logic và dung lượng vật lý

Một tệp có kích thước logic 1 GiB không nhất thiết chiếm đúng 1 GiB trên thiết bị. Các trường hợp phổ biến:

- **Sparse file:** một số vùng logic chưa được cấp phát block vật lý. Khi đọc, các vùng trống này thường được trả về như byte zero. Kích thước logic có thể lớn hơn nhiều dung lượng block đã cấp phát.
- **Nén:** filesystem hoặc lớp lưu trữ có thể nén nội dung nên số byte vật lý nhỏ hơn kích thước logic.
- **Block allocation:** filesystem cấp phát theo block hoặc cluster. Tệp nhỏ vẫn có thể chiếm ít nhất một đơn vị cấp phát.
- **Deduplication:** các vùng nội dung giống nhau có thể dùng chung dữ liệu vật lý tùy công nghệ lưu trữ.
- **Hard link:** nhiều đường dẫn có thể cùng trỏ đến một đối tượng tệp. Cộng kích thước theo từng đường dẫn có thể đếm trùng cùng dữ liệu.
- **Snapshot hoặc copy-on-write:** nhiều phiên bản logic có thể cùng tham chiếu các block cho đến khi có thay đổi.

`BasicFileAttributes.size()` và `Files.size()` không phải API portable để đo dung lượng block vật lý. Nếu nghiệp vụ cần biết số block đã cấp phát, cần dùng API đặc thù nền tảng hoặc công cụ quản trị filesystem và ghi rõ giới hạn của phép đo.

### 2.4. Kích thước thư mục

Không nên hiểu `Files.size(directory)` là tổng kích thước các tệp con. Trên nhiều hệ thống, giá trị đó mô tả metadata của chính đối tượng thư mục và có thể phụ thuộc cách filesystem lưu danh sách entry. Nó không phải phép cộng dung lượng đệ quy.

Muốn tính tổng kích thước logic của cây thư mục, ứng dụng phải duyệt các tệp và cộng kích thước. Kết quả vẫn có thể chỉ mang tính ước lượng nếu cây thư mục thay đổi trong lúc duyệt. Cần quyết định cách xử lý symbolic link, hard link, tệp không đọc được và các đối tượng đặc biệt. Nếu theo symbolic link, cây có thể chứa vòng lặp hoặc thoát khỏi thư mục gốc; nếu không theo link, kết quả chỉ phản ánh các entry được duyệt trực tiếp.

### 2.5. Kích thước tệp và dung lượng volume

Kích thước một tệp không cho biết volume còn bao nhiêu chỗ trống. Java cung cấp `FileStore` để truy vấn thông tin dung lượng của filesystem chứa đường dẫn:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public static void printStoreSpace(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    System.out.println("Total bytes      = " + store.getTotalSpace());
    System.out.println("Usable bytes     = " + store.getUsableSpace());
    System.out.println("Unallocated bytes= " + store.getUnallocatedSpace());
}
```

`getTotalSpace()`, `getUsableSpace()` và `getUnallocatedSpace()` là thông tin về filesystem/volume, không phải thuộc tính của riêng tệp. Chúng có thể bị ảnh hưởng bởi quota, quyền của tiến trình, snapshot, reserved blocks hoặc đặc điểm của storage provider. Không nên lấy `usableSpace` làm cam kết rằng lần ghi kế tiếp chắc chắn thành công: dung lượng có thể thay đổi ngay sau khi kiểm tra.

## 3. Các dấu thời gian cơ bản

`BasicFileAttributes` định nghĩa ba mốc thời gian phổ biến. Tên gọi khá giống nhau nhưng ý nghĩa khác biệt.

| Thuộc tính | Ý nghĩa thông thường | Lưu ý |
|---|---|---|
| `lastModifiedTime()` | Thời điểm nội dung tệp được sửa đổi lần cuối. | Có thể được đặt lại bằng API; độ chính xác phụ thuộc filesystem. |
| `lastAccessTime()` | Thời điểm nội dung được truy cập lần cuối. | Có thể bị tắt, trì hoãn hoặc cập nhật theo chính sách filesystem. |
| `creationTime()` | Thời điểm tạo đối tượng tệp nếu được hỗ trợ. | Có thể không được filesystem hỗ trợ hoặc được provider thay thế bằng giá trị khác. |

### 3.1. Last modified time

`lastModifiedTime` thường thay đổi khi nội dung tệp được ghi hoặc cắt ngắn. Đây là mốc hay được dùng để sắp xếp tệp log, tìm tệp cũ hoặc quyết định dữ liệu có cần được đồng bộ sang nơi khác hay không.

Tuy nhiên, mốc này không phải bộ đếm phiên bản. Ứng dụng hoặc người dùng có thể chủ động đặt lại nó; thao tác copy có thể giữ hoặc thay đổi mốc tùy tùy chọn; filesystem có thể làm tròn timestamp; đồng hồ hệ thống có thể bị chỉnh. Hai phiên bản nội dung khác nhau thậm chí có thể có cùng kích thước và cùng `lastModifiedTime`.

### 3.2. Last access time

`lastAccessTime` có vẻ phù hợp để tìm dữ liệu ít được dùng, nhưng nhiều filesystem giảm tần suất cập nhật để tránh ghi metadata sau mỗi lần đọc. Một số cấu hình tắt cập nhật access time hoàn toàn; cấu hình khác chỉ cập nhật theo quy tắc như `relatime`.

Vì vậy, không nên dùng `lastAccessTime` làm bằng chứng rằng người dùng đã hoặc chưa đọc dữ liệu. Nếu ứng dụng cần thống kê lượt truy cập chính xác, hãy ghi sự kiện truy cập ở tầng ứng dụng với chính sách lưu trữ riêng.

### 3.3. Creation time và ctime không giống nhau

`creationTime()` là thời điểm tạo đối tượng tệp nếu filesystem/provider cung cấp. Trên hệ thống POSIX, thuật ngữ `ctime` thường có nghĩa là thời điểm metadata của inode thay đổi, ví dụ khi đổi quyền, owner hoặc một số metadata khác. `ctime` không đồng nghĩa với thời điểm tạo tệp.

`BasicFileAttributes` không định nghĩa một thuộc tính portable tên là `ctime`. Một số provider có thể cung cấp thuộc tính nền tảng riêng, nhưng ứng dụng phải kiểm tra khả năng hỗ trợ và không được diễn giải nhầm `ctime` thành creation time.

### 3.4. Dấu thời gian của thư mục

Đối với thư mục, `lastModifiedTime` thường thay đổi khi entry trực tiếp được thêm, xóa hoặc đổi tên. Việc sửa nội dung một tệp con thường cập nhật metadata của tệp con, không nhất thiết cập nhật thời gian sửa đổi của thư mục cha.

Do đó, kiểm tra timestamp của thư mục không đủ để phát hiện mọi thay đổi trong cây thư mục. Muốn phát hiện thay đổi đệ quy, cần theo dõi từng đối tượng, dùng cơ chế notification phù hợp hoặc quét lại cây theo chính sách.

## 4. Đọc metadata bằng Java NIO

### 4.1. Đọc nhóm thuộc tính với BasicFileAttributes

`Files.readAttributes` cho phép đọc nhiều thuộc tính cơ bản trong một lần gọi:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class FileMetadataExample {
    private FileMetadataExample() {}

    public static void inspect(Path path) throws IOException {
        BasicFileAttributes attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);

        System.out.println("Size: " + attrs.size() + " bytes");
        System.out.println("Regular file: " + attrs.isRegularFile());
        System.out.println("Directory: " + attrs.isDirectory());
        System.out.println("Symbolic link: " + attrs.isSymbolicLink());
        System.out.println("Other: " + attrs.isOther());
        System.out.println("Modified: " + attrs.lastModifiedTime());
        System.out.println("Accessed: " + attrs.lastAccessTime());
        System.out.println("Created: " + attrs.creationTime());
        System.out.println("File key: " + attrs.fileKey());
    }
}
```

`BasicFileAttributes` còn cung cấp `isRegularFile()`, `isDirectory()`, `isSymbolicLink()` và `isOther()` để phân biệt loại đối tượng. Không nên giả định mọi đường dẫn đều là tệp thường.

`fileKey()` là giá trị nhận diện do provider cung cấp nếu có. Giá trị này có thể là `null`, chỉ có ý nghĩa trong phạm vi provider/filesystem nhất định và không nên được lưu lâu dài như một ID toàn cục. Sau khi xóa rồi tạo lại một tệp cùng tên, đối tượng mới có thể có file key khác.

### 4.2. Quyết định có theo symbolic link hay không

Nhiều API Java mặc định đi theo symbolic link. Ví dụ `Files.size(path)` và `Files.getLastModifiedTime(path)` mặc định đọc đối tượng đích mà link trỏ tới. Với `readAttributes`, có thể truyền `LinkOption.NOFOLLOW_LINKS` để đọc thuộc tính của chính link cuối đường dẫn.

Hành vi này quan trọng khi duyệt dữ liệu do người dùng cung cấp. Nếu ứng dụng cần kiểm tra đối tượng link thay vì đối tượng đích, hãy dùng `NOFOLLOW_LINKS` và kiểm tra `isSymbolicLink()`. Tuy nhiên, tùy chọn này chỉ kiểm soát cách xử lý link ở đường dẫn cuối; các thành phần thư mục cha vẫn cần được bảo vệ theo mô hình quyền và cấu trúc thư mục của ứng dụng.

### 4.3. Định dạng thời gian

`FileTime` biểu diễn thời gian độc lập với múi giờ hiển thị. Có thể chuyển sang `Instant` để định dạng theo UTC:

```java
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.format.DateTimeFormatter;

public static String toUtc(FileTime fileTime) {
    Instant instant = fileTime.toInstant();
    return DateTimeFormatter.ISO_INSTANT.format(instant);
}
```

Khi ghi log hoặc trao đổi metadata giữa máy, UTC giúp tránh sự mơ hồ do múi giờ và giờ mùa hè. Nếu giao diện cần hiển thị giờ địa phương, hãy chuyển `Instant` sang `ZonedDateTime` với múi giờ đã chọn. Không nên biến một timestamp thành chuỗi giờ địa phương rồi dùng chuỗi đó làm khóa so sánh.

## 5. Độ chính xác và độ phân giải thời gian

Một API có thể biểu diễn thời gian đến nano giây nhưng filesystem không nhất thiết lưu được độ phân giải đó. Có filesystem làm tròn theo giây, theo khoảng hai giây hoặc theo đơn vị khác. Một số provider hỗ trợ độ chính xác cao hơn, nhưng độ chính xác quan sát được còn phụ thuộc cách hệ điều hành và thiết bị lưu timestamp.

Hai lần ghi cách nhau vài mili giây có thể tạo ra cùng một `lastModifiedTime`. Ngược lại, đồng hồ hệ thống có thể bị đồng bộ lại khiến timestamp sau nhỏ hơn timestamp trước. Vì vậy:

- Không dùng timestamp filesystem làm sequence number duy nhất.
- Không giả định `FileTime.toMillis()` giữ toàn bộ độ chính xác mà provider cung cấp.
- Khi so sánh, dùng `FileTime.compareTo()` hoặc `toInstant()` thay vì tự phân tích chuỗi.
- Nếu cần thứ tự commit, lưu sequence/generation trong nội dung bản ghi hoặc manifest.
- Khi kiểm thử, đo độ phân giải thực tế của filesystem đích thay vì giả định theo kiểu dữ liệu Java.

`FileTime` có thể biểu diễn giá trị với độ chính xác cao, nhưng độ phân giải thực tế là đặc tính của filesystem và provider. Độ chính xác biểu diễn trong Java không tự làm tăng độ chính xác của metadata lưu trên đĩa.

## 6. Metadata có thể thay đổi hoặc không đồng bộ với nội dung

### 6.1. Metadata là ảnh chụp tại thời điểm đọc

Khi ứng dụng gọi `Files.size(path)` rồi sau đó mở stream để đọc, một tiến trình khác có thể thay thế hoặc sửa tệp giữa hai thao tác. Kích thước vừa đọc có thể không còn khớp với nội dung stream nhận được. Đây là một dạng race condition kiểu time-of-check to time-of-use (TOCTOU).

`Files.readAttributes` giúp đọc nhiều thuộc tính trong một lần gọi, nhưng không tạo giao dịch khóa tệp và không đóng băng nội dung. Nếu cần xử lý một phiên bản ổn định, ứng dụng phải phối hợp với writer bằng khóa, dùng tên tệp bất biến theo generation hoặc mở đối tượng tệp theo một giao thức có kiểm soát.

### 6.2. Timestamp có thể được đặt lại

Java cho phép cập nhật thời điểm sửa đổi cuối:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

public static void setModifiedTime(Path path, Instant instant)
        throws IOException {
    Files.setLastModifiedTime(path, FileTime.from(instant));
}
```

Khả năng cập nhật và độ chính xác phụ thuộc filesystem. Vì timestamp có thể được đặt lại, nó không phải bằng chứng chống giả mạo hoặc bằng chứng kiểm toán. Nếu cần audit, hãy ghi sự kiện vào nhật ký do ứng dụng kiểm soát, có sequence number và cơ chế bảo vệ phù hợp.

### 6.3. Cache metadata và filesystem mạng

Filesystem mạng, ổ đĩa gắn ngoài, volume ảo hóa và dịch vụ lưu trữ có thể cache metadata. Một client có thể chưa thấy ngay cập nhật do client khác thực hiện. Lỗi mạng cũng có thể khiến truy vấn metadata thất bại hoặc trả về dữ liệu cũ theo semantics của provider.

Không nên giả định `Files.size` hay `lastModifiedTime` luôn là phép đọc trực tiếp từ thiết bị. Nếu nhiều máy cùng thao tác, hãy xác định consistency model của storage provider và dùng giao thức đồng bộ thích hợp.

## 7. Kích thước, timestamp và độ bền dữ liệu

Kích thước và timestamp thường được cập nhật cùng quá trình ghi, nhưng thời điểm metadata được ghi bền vững phụ thuộc API, hệ điều hành và thiết bị.

Với `FileChannel`, `force(false)` yêu cầu đồng bộ cập nhật nội dung tệp; `force(true)` yêu cầu đồng bộ cả nội dung và metadata của tệp theo hợp đồng Java. Nếu quy trình phục hồi phụ thuộc vào kích thước mới hoặc metadata của tệp, cần cân nhắc `force(true)` thay vì chỉ đồng bộ nội dung. Việc gọi `force` không đồng bộ metadata của thư mục cha sau thao tác rename; directory metadata có thể cần cơ chế riêng theo nền tảng.

Ví dụ, một ứng dụng append bản ghi vào journal có thể dựa vào kích thước tệp để xác định vị trí cuối. Nếu nội dung đã được yêu cầu đồng bộ nhưng metadata về độ dài chưa được đồng bộ theo mức cần thiết, giả định phục hồi chỉ dựa vào kích thước có thể không đúng trên mọi nền tảng. Thiết kế nên kiểm tra framing và checksum của bản ghi thay vì tin vào kích thước đơn lẻ.

Tương tự, `lastModifiedTime` mới không chứng minh dữ liệu đã bền vững. Một tệp có thể hiển thị timestamp mới trong cache của hệ điều hành trước khi mọi thay đổi được ghi xuống môi trường lưu trữ không mất điện. Muốn công bố commit bền vững, phải thiết kế quy trình đồng bộ dữ liệu và metadata, công bố tên/manifest đúng thứ tự và kiểm thử trên môi trường đích.

## 8. Dùng kích thước và timestamp trong các tác vụ phổ biến

### 8.1. Bỏ qua tệp không thay đổi

Một công cụ đồng bộ có thể lưu kích thước và `lastModifiedTime` của lần quét trước để chọn tệp cần kiểm tra lại. Đây là tối ưu hiệu năng, không phải phép xác minh chắc chắn. Nếu tệp thay đổi nội dung nhưng giữ nguyên kích thước và timestamp do độ phân giải thấp hoặc bị đặt lại, công cụ có thể bỏ sót.

Khi cần phát hiện thay đổi đáng tin cậy hơn, hãy tính hash nội dung hoặc dùng generation/version do ứng dụng quản lý. Có thể kết hợp kích thước và timestamp làm bộ lọc nhanh trước khi hash.

### 8.2. Xóa tệp cũ theo thời hạn

Chính sách retention thường dựa trên `lastModifiedTime` hoặc timestamp do ứng dụng lưu. Trước khi xóa, cần xác định “tuổi” nghĩa là thời gian kể từ lần sửa nội dung, lần tạo hay lần nghiệp vụ cuối cùng. `lastAccessTime` thường không phù hợp làm tiêu chí chính vì có thể không được cập nhật.

Một quy trình dọn dẹp an toàn nên:

1. Chỉ quét trong thư mục dữ liệu đã cấu hình.
2. Xác định rõ có đi theo symbolic link hay không.
3. Bỏ qua tệp đang hoạt động hoặc đang bị khóa theo giao thức của ứng dụng.
4. Đọc lại metadata ngay trước khi xóa để giảm nguy cơ dùng dữ liệu cũ.
5. Xử lý `IOException` và ghi log thay vì coi mọi lỗi là tệp đã xóa.
6. Nếu cần khả năng khôi phục, chuyển vào khu vực quarantine hoặc backup trước khi xóa hẳn.

Đọc lại metadata ngay trước thao tác xóa vẫn không loại bỏ hoàn toàn race condition. Với dữ liệu quan trọng, cần khóa hoặc quy trình đánh dấu trạng thái xóa có phối hợp với writer.

### 8.3. Giới hạn kích thước đầu vào

Metadata có thể giúp từ chối sớm tệp lớn hơn giới hạn, nhưng không nên là lớp bảo vệ duy nhất. Kích thước có thể thay đổi sau lần kiểm tra và tệp có thể là symbolic link trỏ đến đối tượng khác. Khi đọc stream, hãy đếm số byte thực tế và dừng khi vượt giới hạn:

```java
import java.io.IOException;
import java.io.InputStream;

public static long copyWithLimit(
        InputStream input,
        java.io.OutputStream output,
        long maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[8192];
    long total = 0;
    int count;
    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Input exceeds configured size limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }
    return total;
}
```

Đoạn mã đếm byte thực sự đọc và tránh cộng vượt giới hạn. Bên gọi vẫn phải quản lý việc đóng stream, tệp tạm, rollback khi lỗi và đồng bộ dữ liệu trước khi công bố tệp đích.

## 9. Những sai lầm thường gặp

| Giả định sai | Vì sao không đúng | Cách xử lý |
|---|---|---|
| `Files.size` là dung lượng ổ đĩa đã dùng. | Nó biểu diễn kích thước logic; sparse/compression/block allocation làm số vật lý khác đi. | Dùng công cụ đặc thù filesystem nếu cần số block đã cấp phát. |
| Kích thước thư mục là tổng kích thước tệp con. | Kích thước directory mô tả metadata của directory theo provider. | Duyệt cây và cộng từng tệp theo quy tắc rõ ràng. |
| `String.length()` bằng kích thước tệp văn bản. | Chuỗi Java và byte đã mã hóa có đơn vị khác nhau. | Đo byte sau khi encode hoặc đếm khi stream. |
| `lastModifiedTime` là thời điểm commit. | Timestamp có thể bị đặt lại, làm tròn hoặc chưa bền vững. | Lưu generation/sequence và dùng giao thức đồng bộ. |
| `creationTime` luôn có sẵn và luôn chính xác. | Filesystem/provider có thể không hỗ trợ hoặc trả về giá trị thay thế. | Kiểm tra môi trường và coi đây là metadata tùy khả năng. |
| `lastAccessTime` luôn đổi sau mỗi lần đọc. | Filesystem có thể tắt hoặc trì hoãn cập nhật. | Ghi sự kiện truy cập ở tầng ứng dụng nếu cần độ chính xác. |
| Cùng kích thước và timestamp nghĩa là cùng nội dung. | Có thể có thay đổi nội dung không làm đổi hai thuộc tính đó. | Dùng checksum/hash hoặc generation. |
| Đọc metadata rồi đọc tệp luôn cho cùng một phiên bản. | Writer khác có thể thay thế tệp giữa hai thao tác. | Dùng khóa, tên bất biến hoặc giao thức snapshot. |
| Timestamp mới nghĩa là dữ liệu đã xuống thiết bị. | Metadata có thể còn trong cache. | Đồng bộ theo hợp đồng durability và kiểm thử nền tảng. |

## 10. Checklist khi thiết kế ứng dụng lưu trữ tệp

- [ ] Đã xác định kích thước được đo theo byte logic hay dung lượng vật lý.
- [ ] Không dùng `int` để chứa kích thước tệp có thể lớn.
- [ ] Đã xác định encoding trước khi tính kích thước dữ liệu văn bản.
- [ ] Không coi `Files.size(directory)` là tổng dung lượng cây thư mục.
- [ ] Đã xác định rõ cách xử lý symbolic link và hard link khi duyệt dữ liệu.
- [ ] Đã phân biệt `lastModifiedTime`, `lastAccessTime`, `creationTime` và `ctime`.
- [ ] Không dùng timestamp filesystem làm sequence number hoặc bằng chứng toàn vẹn.
- [ ] Đã tính đến độ phân giải timestamp, cache metadata và sai lệch đồng hồ.
- [ ] Đã xử lý race condition giữa lúc đọc metadata và lúc đọc/ghi/xóa tệp.
- [ ] Nếu quy trình phục hồi phụ thuộc metadata, đã xác định bước đồng bộ phù hợp.
- [ ] Đã kiểm thử trên filesystem và storage provider thực tế.

## Kết luận

Kích thước tệp cho biết số byte logic của nội dung, còn các dấu thời gian mô tả những mốc hoạt động của đối tượng theo khả năng của filesystem. Chúng hữu ích cho quan sát, lập lịch đồng bộ, lọc dữ liệu và quản lý vòng đời tệp. Tuy nhiên, kích thước không đại diện cho dung lượng vật lý; timestamp không phải đồng hồ giao dịch; và metadata đọc được không chứng minh nội dung đã bền vững.

Trong Java, `Files`, `Path`, `BasicFileAttributes`, `BasicFileAttributeView` và `FileTime` cung cấp cách truy cập metadata tương đối portable. Thiết kế tốt cần kiểm tra loại đối tượng, xử lý symbolic link, hiểu độ chính xác của filesystem, bảo vệ trước cập nhật đồng thời và kết hợp metadata với sequence number, checksum, khóa cùng quy trình đồng bộ khi cần bảo đảm dữ liệu. Khi các giới hạn này được đưa vào thiết kế và kiểm thử, ứng dụng mới có thể sử dụng kích thước và timestamp một cách đúng đắn trong vòng đời lưu trữ bền vững.
