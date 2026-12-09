# Tệp thông thường, liên kết tượng trưng và liên kết cứng

Trong một hệ thống tệp, tên tệp và dữ liệu của tệp là hai khái niệm khác nhau. Một đường dẫn như `data/users.bin` giúp ứng dụng tìm đến một mục trong thư mục; mục đó trỏ đến đối tượng lưu trữ dữ liệu thực tế. Một đối tượng có thể được truy cập qua nhiều tên, hoặc một tên có thể dẫn ứng dụng đến một đường dẫn khác. Vì vậy, khi làm việc với Java NIO, cần phân biệt **tệp thông thường (regular file)**, **liên kết tượng trưng (symbolic link)** và **liên kết cứng (hard link)**.

Sự khác nhau ảnh hưởng trực tiếp đến việc đọc ghi, xóa, sao lưu, duyệt thư mục và bảo vệ dữ liệu. Nếu ứng dụng coi mọi đường dẫn là một tệp độc lập, nó có thể vô tình sửa dữ liệu qua một tên khác, xóa nhầm đích liên kết hoặc đọc dữ liệu nằm ngoài thư mục dự kiến.

## Tên đường dẫn và đối tượng dữ liệu

Hãy hình dung thư mục là nơi lưu các mục tên. Mỗi mục tên liên kết đến một đối tượng trong hệ thống tệp. Trên nhiều hệ thống kiểu Unix, đối tượng này được mô tả bằng inode; trên Windows/NTFS có các cấu trúc và mã định danh tệp tương ứng. Chi tiết triển khai khác nhau, nhưng mô hình khái niệm hữu ích là:

```text
Thư mục
  |
  +-- "report.bin" --------+
  |                        |
  +-- "report-copy.bin" ---+----> Đối tượng tệp chứa dữ liệu
  |
  +-- "latest" ----------------> Liên kết tượng trưng: "report.bin"
```

Trong sơ đồ, `report.bin` và `report-copy.bin` có thể là hai tên cứng cùng trỏ đến một đối tượng dữ liệu. `latest` là một liên kết tượng trưng: nội dung của nó là đường dẫn để hệ thống tệp tiếp tục phân giải. Liên kết tượng trưng không trở thành một tên cứng của đối tượng mà nó trỏ đến.

Không nên đồng nhất mô hình inode với mọi hệ thống tệp. Đây là cách giải thích phổ biến trên hệ thống POSIX; trên hệ thống khác, cấu trúc nội bộ có thể khác. Java cung cấp API ở mức trừu tượng để thao tác với đường dẫn và thuộc tính, còn khả năng cụ thể phụ thuộc nhà cung cấp hệ thống tệp, hệ điều hành và quyền truy cập.

## Tệp thông thường (regular file)

Tệp thông thường chứa một luồng byte do ứng dụng đọc hoặc ghi. Ví dụ gồm tệp văn bản, JSON, CSV, ảnh, tệp nhị phân, cơ sở dữ liệu SQLite và tệp nhật ký. Tệp thông thường không phải thư mục và cũng không phải bản thân một liên kết tượng trưng.

Một tệp thông thường có thể được truy cập bằng nhiều đường dẫn nếu có nhiều hard link. Khi đó các đường dẫn là những tên khác nhau của cùng một đối tượng. Vì vậy, “tên tệp” không nhất thiết xác định duy nhất một vùng dữ liệu.

Trong Java, `Files.isRegularFile(path)` mặc định đi theo liên kết tượng trưng. Nếu `path` là symbolic link trỏ đến một tệp thông thường đang tồn tại, phương thức có thể trả về `true`. Muốn kiểm tra chính mục đường dẫn mà không đi theo symbolic link, hãy truyền `LinkOption.NOFOLLOW_LINKS` hoặc đọc `BasicFileAttributes` với tùy chọn này.

```java
boolean targetIsRegularFile = Files.isRegularFile(path);
boolean entryIsRegularFile = Files.isRegularFile(
    path,
    LinkOption.NOFOLLOW_LINKS
);
boolean entryIsSymbolicLink = Files.isSymbolicLink(path);
```

Hai biến đầu trả lời hai câu hỏi khác nhau. Biến thứ nhất hỏi đối tượng mà đường dẫn phân giải đến có phải tệp thông thường không; biến thứ hai hỏi chính mục tên có phải tệp thông thường không, không theo symbolic link.

## Liên kết tượng trưng (symbolic link)

Symbolic link là một mục hệ thống tệp chứa đường dẫn đến một mục khác. Khi chương trình truy cập symbolic link theo cách thông thường, hệ điều hành phân giải đường dẫn được lưu trong link rồi tiếp tục truy cập đích.

Ví dụ, `current.json` có thể chứa đường dẫn tương đối `versions/v3.json`. Khi mở `current.json`, ứng dụng nhận nội dung của `versions/v3.json`. Nếu thay đích link thành `versions/v4.json`, cùng đường dẫn `current.json` sẽ dẫn đến phiên bản mới.

Các đặc điểm quan trọng:

- Symbolic link có thể trỏ đến tệp hoặc thư mục, tùy hệ thống tệp và nền tảng.
- Link có thể trỏ đến một đường dẫn nằm trên hệ thống tệp hoặc ổ đĩa khác nếu nền tảng cho phép.
- Link có thể được tạo trước khi đích tồn tại. Khi đó nó là **dangling link** (liên kết treo); đường dẫn link vẫn tồn tại nhưng việc theo link không tìm thấy đích.
- Link lưu một đường dẫn, không giữ đối tượng đích tồn tại. Nếu đích bị đổi tên hoặc xóa, link có thể trở thành dangling.
- Với đường dẫn đích tương đối, hệ thống phân giải nó tương đối với thư mục chứa symbolic link, không phải thư mục làm việc hiện tại của tiến trình.

Symbolic link hữu ích khi cần một tên ổn định cho dữ liệu có thể thay đổi vị trí hoặc phiên bản. Ví dụ, một ứng dụng có thể dùng `config/current.json` trỏ đến tệp cấu hình phiên bản đang hoạt động. Tuy nhiên, ứng dụng cần xác định rõ cách xử lý khi link hỏng hoặc trỏ ra ngoài thư mục dữ liệu.

### Tạo và đọc symbolic link trong Java

```java
Path dataDir = Path.of("data");
Path target = dataDir.resolve("versions/v3.json");
Path link = dataDir.resolve("current.json");

Files.createDirectories(target.getParent());
Files.createSymbolicLink(link, Path.of("versions/v3.json"));

Path storedTarget = Files.readSymbolicLink(link);
System.out.println("Link trỏ đến: " + storedTarget);
```

`Files.createSymbolicLink(link, target)` tạo link tại `link`, với đích được cung cấp ở `target`. Ví dụ dùng đích tương đối để link có thể tiếp tục hoạt động nếu cả thư mục `data` được di chuyển cùng cấu trúc. Đích tương đối được phân giải từ thư mục chứa link.

Tạo symbolic link có thể thất bại do hệ thống tệp không hỗ trợ, quyền người dùng không đủ hoặc chính sách của hệ điều hành. Trên một số cấu hình Windows, việc tạo link yêu cầu quyền phù hợp hoặc chế độ nhà phát triển. Mã ứng dụng cần xử lý `IOException`, `UnsupportedOperationException` và các lỗi quyền thay vì giả định thao tác luôn thành công.

## Liên kết cứng (hard link)

Hard link là một tên thư mục bổ sung trỏ trực tiếp đến cùng đối tượng tệp với một tên khác. Nó không lưu đường dẫn đến tên gốc. Nếu `report.bin` và `report-copy.bin` là hard link của nhau, cả hai tên cùng truy cập một nội dung và metadata của cùng đối tượng.

Các đặc điểm quan trọng:

- Đọc hoặc ghi dữ liệu qua một tên sẽ được nhìn thấy khi truy cập qua tên hard link còn lại, vì chúng dùng chung đối tượng dữ liệu.
- Xóa một tên hard link chỉ gỡ tên đó. Dữ liệu vẫn tồn tại khi còn tên hard link khác hoặc còn tiến trình đang mở đối tượng theo quy tắc của hệ thống.
- Nếu tên ban đầu bị xóa hoặc đổi tên, hard link còn lại vẫn truy cập được dữ liệu. Nó không cần phân giải tên ban đầu.
- Hard link thông thường chỉ được tạo trong cùng một hệ thống tệp/volume. Không thể dùng nó để liên kết trực tiếp hai tệp trên hai volume khác nhau.
- Hệ thống tệp thường không cho tạo hard link đến thư mục để tránh chu trình trong cấu trúc thư mục. Quy tắc chi tiết phụ thuộc nền tảng.
- Không phải mọi hệ thống tệp hoặc nhà cung cấp Java đều hỗ trợ tạo hard link; quyền truy cập cũng có thể giới hạn thao tác.

Hard link phù hợp khi cần thêm một tên cho cùng dữ liệu trên cùng hệ thống tệp. Nó không phù hợp để tạo bản sao độc lập. Nếu sửa nội dung qua `report-copy.bin`, nội dung quan sát qua `report.bin` cũng thay đổi.

### Tạo hard link trong Java

```java
Path original = Path.of("data/report.bin");
Path alias = Path.of("data/report-copy.bin");

Files.createLink(alias, original);

boolean sameObject = Files.isSameFile(original, alias);
System.out.println("Cùng đối tượng: " + sameObject);
```

Thứ tự tham số của `Files.createLink` là đường dẫn tên mới trước, đối tượng hiện có sau: `createLink(link, existing)`. Tệp đích phải tồn tại. Nếu `existing` là symbolic link, việc tạo hard link đến chính link hay đến đích của nó phụ thuộc triển khai; tránh dựa vào hành vi này nếu cần mã chạy nhất quán trên nhiều nền tảng. Nếu alias đã tồn tại, hệ thống thường báo lỗi thay vì tự ghi đè. Ứng dụng nên xử lý trường hợp tệp đã có, quyền bị từ chối, khác volume và hệ thống tệp không hỗ trợ.

`Files.isSameFile(a, b)` kiểm tra hai đường dẫn có xác định cùng một tệp hay không theo khả năng của hệ thống tệp. Phương thức này hữu ích hơn so sánh chuỗi `Path`, bởi hai đường dẫn khác nhau về mặt văn bản vẫn có thể trỏ đến cùng đối tượng thông qua hard link hoặc symbolic link.

## So sánh ba loại đường dẫn

| Đặc điểm | Tệp thông thường | Symbolic link | Hard link |
|---|---|---|---|
| Bản chất | Đối tượng chứa luồng byte | Mục chứa một đường dẫn đích | Tên bổ sung của cùng đối tượng tệp |
| Khi đọc theo đường dẫn | Đọc nội dung của tệp | Thông thường đi theo link và đọc đích | Đọc cùng nội dung với tên liên kết khác |
| Khi đích bị xóa | Tên đó không còn truy cập được | Link có thể trở thành dangling | Tên hard link còn lại vẫn truy cập dữ liệu |
| Có thể trỏ đến thư mục | Không áp dụng; bản thân nó không phải thư mục | Có thể, tùy nền tảng | Thông thường không |
| Có thể vượt volume | Không phải quan hệ liên kết | Có thể, tùy đường dẫn và nền tảng | Không |
| Nhiều tên có cùng dữ liệu | Có thể nhờ hard link | Nhiều link có thể cùng trỏ đến một đích | Có; các tên cùng trỏ trực tiếp đến đối tượng |
| Xóa một tên | Gỡ mục tên; dữ liệu được thu hồi theo quy tắc hệ thống tệp | Xóa chính link, không xóa đích | Gỡ một tên; các hard link khác vẫn còn |
| Nguy cơ thường gặp | Ghi đè hoặc hỏng nội dung | Đích biến mất hoặc link dẫn ra ngoài phạm vi | Tưởng alias là bản sao độc lập rồi sửa nhầm dữ liệu chung |

## Nhận biết loại mục bằng Java NIO

`BasicFileAttributes` cho phép đọc loại và một số thuộc tính cơ bản. Để phân biệt chính mục tên với đích mà link trỏ đến, hãy dùng `LinkOption.NOFOLLOW_LINKS`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class InspectEntry {
    public static void inspect(Path path) throws IOException {
        BasicFileAttributes entry = Files.readAttributes(
            path,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );

        if (entry.isSymbolicLink()) {
            Path target = Files.readSymbolicLink(path);
            System.out.println("Symbolic link -> " + target);

            // Đọc thuộc tính theo mặc định sẽ theo link đến đích.
            try {
                BasicFileAttributes targetAttributes = Files.readAttributes(
                    path,
                    BasicFileAttributes.class
                );
                System.out.println("Đích là tệp thông thường: "
                    + targetAttributes.isRegularFile());
            } catch (java.nio.file.NoSuchFileException e) {
                System.out.println("Link không có đích hiện tại");
            }
        } else if (entry.isRegularFile()) {
            System.out.println("Tệp thông thường");
        } else if (entry.isDirectory()) {
            System.out.println("Thư mục");
        } else {
            System.out.println("Loại mục khác");
        }
    }
}
```

`isOther()` trong `BasicFileAttributes` có thể giúp nhận biết một số loại mục không phải tệp thông thường, thư mục hay symbolic link, chẳng hạn thiết bị hoặc pipe trên nền tảng có hỗ trợ. Không phải hệ thống tệp nào cũng cung cấp đầy đủ mọi loại thuộc tính.

Lưu ý: ví dụ trên phân loại mục tại thời điểm gọi `readAttributes`. Nếu một tiến trình khác có quyền thay đổi thư mục đồng thời, mục có thể bị thay thế giữa lúc kiểm tra và lúc mở. Việc kiểm tra thuộc tính rồi mới sử dụng đường dẫn không tạo thành một thao tác nguyên tử.

## Những hành vi Java dễ gây nhầm lẫn

### Phương thức mặc định có thể đi theo symbolic link

Nhiều thao tác của `Files` mặc định làm việc với đích của symbolic link. Ví dụ, `Files.isRegularFile(path)`, `Files.isDirectory(path)`, `Files.size(path)` và `Files.readAttributes(path, ...)` thông thường phân giải link. Khi cần kiểm tra chính mục link, hãy dùng phương thức chuyên biệt như `Files.isSymbolicLink`, hoặc truyền `NOFOLLOW_LINKS` cho API hỗ trợ tùy chọn này.

Một trường hợp dễ nhầm là `Files.exists`:

```java
boolean targetExists = Files.exists(link);
boolean linkEntryExists = Files.exists(
    link,
    LinkOption.NOFOLLOW_LINKS
);
```

Nếu `link` là dangling symbolic link, `targetExists` có thể là `false`, trong khi `linkEntryExists` là `true`. Ngoài ra, `Files.exists` có thể trả về `false` khi không xác định được sự tồn tại do lỗi quyền hoặc lỗi truy cập. Vì vậy, không nên diễn giải mọi kết quả `false` là chắc chắn không có mục tên.

### Xóa và di chuyển link

`Files.delete(link)` xóa chính mục symbolic link khi đường dẫn là một symbolic link; nó không xóa tệp đích. Với hard link, `Files.delete` gỡ tên được chỉ định; các hard link khác vẫn truy cập cùng dữ liệu. Dữ liệu chỉ được hệ thống thu hồi khi không còn tên hoặc tham chiếu mở nào theo quy tắc của hệ thống tệp.

Khi di chuyển một symbolic link bằng `Files.move`, đối tượng được di chuyển là chính link. Khi sao chép, mặc định `Files.copy` đi theo symbolic link và sao chép nội dung đích; truyền `LinkOption.NOFOLLOW_LINKS` để yêu cầu sao chép chính link nếu nhà cung cấp hỗ trợ. Hãy chọn rõ hành vi này trong quy trình backup hoặc đồng bộ thư mục.

### Chuẩn hóa đường dẫn không giống phân giải link

`Path.normalize()` chỉ loại bỏ các thành phần đường dẫn dư thừa theo cú pháp, chẳng hạn `.` hoặc một cặp `..` có thể rút gọn. Nó không truy cập hệ thống tệp và không biết một thành phần là symbolic link. `Path.toRealPath()` truy cập hệ thống tệp để lấy đường dẫn thực đã phân giải; theo mặc định, thao tác này đi theo symbolic link và yêu cầu đường dẫn có thể phân giải được.

`Files.isSameFile(a, b)` hữu ích khi cần biết hai đường dẫn có cùng đối tượng hay không. `BasicFileAttributes.fileKey()` có thể cung cấp khóa nhận dạng tệp nếu nhà cung cấp hỗ trợ, nhưng giá trị này là opaque, có thể là `null`, và không nên được lưu như một định danh bền vững xuyên lần khởi động hoặc xuyên hệ thống tệp.

### Duyệt thư mục có thể gặp symbolic link

Các API duyệt cây thư mục cần có chính sách rõ ràng. `Files.walk` mặc định không đi theo symbolic link. Nếu yêu cầu `FileVisitOption.FOLLOW_LINKS`, chương trình có thể đi vào cây thư mục bên ngoài hoặc gặp chu trình do link trỏ ngược lên thư mục cha. Khi đi theo link, cần xử lý `FileSystemLoopException` và giới hạn phạm vi duyệt.

## Ảnh hưởng đến lưu trữ dữ liệu bền vững

Ba loại mục này tạo ra các hành vi khác nhau khi cập nhật và khôi phục dữ liệu.

**Ghi qua hard link làm thay đổi dữ liệu chung.** Nếu `state.bin` và `state-alias.bin` là hard link, thao tác ghi hoặc cắt ngắn nội dung qua một tên ảnh hưởng đến tên còn lại. Vì vậy, hard link không phải cơ chế tạo snapshot độc lập cho dữ liệu đang thay đổi.

**Thay thế nguyên tử một tên hard link có thể tách tên đó khỏi các alias còn lại.** Giả sử hai tên đang cùng trỏ đến đối tượng A. Ứng dụng ghi tệp tạm B rồi di chuyển B thay thế `state.bin`. Sau khi thay thế thành công, `state.bin` trỏ đến B, còn `state-alias.bin` vẫn trỏ đến A. Đây là khác biệt quan trọng giữa ghi đè nội dung tại chỗ và thay thế mục tên bằng một đối tượng mới.

**Symbolic link có thể khiến ứng dụng ghi ra ngoài thư mục dữ liệu.** Nếu ứng dụng mở `data/current.json` để ghi và mục này là link trỏ đến một vị trí khác, thao tác ghi thông thường có thể cập nhật đích. Không nên giả định một đường dẫn nằm dưới thư mục dữ liệu thì đối tượng cuối cùng cũng nằm trong thư mục đó.

**Sao lưu phải xác định có theo link hay không.** Nếu công cụ backup đi theo symbolic link, bản sao có thể chứa dữ liệu bên ngoài cây thư mục ban đầu hoặc lặp lại cùng nội dung ở nhiều nơi. Nếu backup giữ nguyên link, đích của link có thể không tồn tại ở máy khôi phục. Nếu backup dùng hard link để tiết kiệm dung lượng, các bản backup có thể chia sẻ cùng dữ liệu và không độc lập khi một phía bị sửa.

Với dữ liệu cần khôi phục đáng tin cậy, hãy xác định rõ backup lưu nội dung, giữ nguyên link hay lưu metadata về link. Nếu cần snapshot, dùng cơ chế snapshot hoặc bản sao độc lập phù hợp với hệ thống lưu trữ; chỉ dùng hard link cho dữ liệu bất biến hoặc khi đã hiểu rõ cách công cụ backup xử lý thay đổi.

## An toàn khi xử lý đường dẫn do người dùng cung cấp

Symbolic link tạo ra một rủi ro quan trọng: đường dẫn có vẻ nằm trong thư mục được phép nhưng khi phân giải lại dẫn ra nơi khác. Ví dụ, một ứng dụng chỉ cho phép tải tệp lên `uploads/`, nhưng kẻ có quyền tạo link trong thư mục đó có thể làm `uploads/avatar.png` trỏ đến một tệp ngoài vùng lưu trữ.

Một số nguyên tắc giảm rủi ro:

- Không tin rằng `normalize()` hoặc kiểm tra chuỗi `startsWith()` đủ để ngăn thoát khỏi thư mục gốc; các phép kiểm tra cú pháp không phân giải symbolic link.
- Khi cần kiểm tra link, đọc thuộc tính với `NOFOLLOW_LINKS` và quyết định rõ có cho phép link hay không.
- Giới hạn quyền ghi trên thư mục dữ liệu để người không tin cậy không thể thay thế mục tên giữa lúc ứng dụng kiểm tra và mở tệp.
- Với thao tác nhạy cảm trong thư mục có thể bị tiến trình khác sửa đồng thời, cân nhắc `SecureDirectoryStream` nếu nhà cung cấp hệ thống tệp hỗ trợ. API này cho phép thao tác tương đối với thư mục đã mở và giảm một số rủi ro thay đổi đường dẫn giữa các bước.
- Không dùng `toRealPath()` như một bảo đảm tuyệt đối chống race condition: đường dẫn có thể bị thay đổi sau khi kiểm tra.
- Khi xóa hoặc dọn dẹp, xác định rõ cần xóa link hay nội dung đích. Tránh tự động đi theo link trong các thao tác đệ quy nếu chưa có chính sách.

## Chọn loại nào cho từng nhu cầu?

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Lưu nội dung JSON, ảnh, log hoặc bản ghi độc lập | Tệp thông thường | Dữ liệu được lưu trực tiếp và dễ kiểm soát vòng đời |
| Có một tên ổn định trỏ đến phiên bản cấu hình hiện hành | Symbolic link | Có thể đổi đích mà không phải đổi đường dẫn mà ứng dụng sử dụng |
| Có thêm tên cho cùng dữ liệu trên một volume | Hard link | Không cần sao chép nội dung và không phụ thuộc tên ban đầu |
| Tạo bản backup độc lập có thể sửa riêng | Bản sao thực hoặc snapshot phù hợp | Hard link chia sẻ dữ liệu nên không độc lập |
| Tham chiếu thư mục dùng chung hoặc vị trí có thể đổi | Symbolic link, nếu chính sách cho phép | Có thể trỏ đến thư mục hoặc vị trí khác |
| Lưu dữ liệu do nhiều tiến trình cập nhật | Chọn cơ chế lưu trữ và khóa phù hợp; thường cân nhắc cơ sở dữ liệu | Loại link không tự cung cấp giao dịch hoặc điều phối ghi |

Trước khi chọn, hãy trả lời ba câu hỏi: ứng dụng cần chia sẻ **dữ liệu** hay chỉ chia sẻ **đường dẫn**; khi xóa một tên thì dữ liệu phải còn hay mất; và khi sao lưu/khôi phục thì cần giữ nguyên quan hệ liên kết hay tạo nội dung độc lập. Những câu trả lời này giúp tránh dùng link như một bản sao hoặc một cơ chế giao dịch mà nó không cung cấp.

## Kết luận

Tệp thông thường là nơi chứa luồng byte. Symbolic link lưu một đường dẫn và được phân giải đến đích khi ứng dụng đi theo link. Hard link là một tên khác của cùng đối tượng dữ liệu, vì vậy các tên chia sẻ nội dung. Trong Java, hãy dùng `Files.isSymbolicLink`, `BasicFileAttributes`, `LinkOption.NOFOLLOW_LINKS`, `Files.readSymbolicLink`, `Files.createSymbolicLink`, `Files.createLink` và `Files.isSameFile` đúng với câu hỏi cần trả lời. Khi ghi, xóa, duyệt hoặc sao lưu dữ liệu quan trọng, luôn xác định rõ thao tác đang tác động lên mục tên, link hay đối tượng đích.
