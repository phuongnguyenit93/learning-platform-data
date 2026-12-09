# Phân biệt chuẩn hóa đường dẫn và phân giải đường dẫn thực

Trong Java, một `Path` mô tả tên và cấu trúc của một đường dẫn. Bản thân đối tượng `Path` không chứng minh rằng tệp tồn tại, không xác định dữ liệu thực sự nằm ở đâu và cũng không bảo đảm đường dẫn nằm trong thư mục mà ứng dụng cho phép. Ba thao tác thường bị nhầm lẫn là **chuẩn hóa đường dẫn** (`normalize()`), **chuyển thành đường dẫn tuyệt đối** (`toAbsolutePath()`) và **phân giải đường dẫn thực** (`toRealPath()`).

Chúng giải quyết ba vấn đề khác nhau. `normalize()` rút gọn các thành phần dư thừa theo cú pháp. `toAbsolutePath()` bổ sung thư mục làm việc hiện tại khi đường dẫn còn tương đối. `toRealPath()` truy cập hệ thống tệp để phân giải đường dẫn đến mục thực tế, mặc định đi theo symbolic link và yêu cầu đường dẫn có thể phân giải được.

Phân biệt đúng các thao tác này giúp ứng dụng tạo đường dẫn ổn định, kiểm tra vùng lưu trữ, tránh lỗi khi có symbolic link và giảm nguy cơ path traversal khi xử lý tên tệp do người dùng cung cấp.

## Đường dẫn là cấu trúc, không chỉ là chuỗi

Không nên xử lý đường dẫn như một chuỗi ký tự tùy ý. Java biểu diễn đường dẫn bằng `Path`, còn `FileSystem` và `FileSystemProvider` quyết định cú pháp, dấu phân cách và cách thao tác với hệ thống tệp.

```java
Path path = Path.of("data", "customers", "customer-42.json");
System.out.println(path.getFileName());
System.out.println(path.getParent());
System.out.println(path.getRoot());
```

Trên hệ thống Unix, dấu phân cách thường là `/`. Trên Windows, đường dẫn có thể có ký tự ổ đĩa như `C:\` hoặc dạng UNC như `\\server\share`. Không nên tự ghép đường dẫn bằng cách nối chuỗi và thêm dấu `/` hoặc `\\`; hãy dùng `Path.resolve`, `getParent` và các API tương ứng.

Đường dẫn tương đối được hiểu dựa trên một thư mục gốc ngữ cảnh. Với ứng dụng Java thông thường, `toAbsolutePath()` thường dùng thư mục làm việc hiện tại của tiến trình. Thư mục này có thể khác thư mục chứa file JAR hoặc thư mục chứa mã nguồn. Vì vậy, không nên giả định đường dẫn tương đối luôn bắt đầu từ vị trí cài đặt ứng dụng.

## Chuẩn hóa đường dẫn bằng `normalize()`

`Path.normalize()` thực hiện biến đổi cú pháp trên các thành phần của đường dẫn. Nó loại bỏ thành phần `.` và rút gọn các cặp tên thông thường với `..` khi có thể. Phương thức không cần đọc thư mục hay kiểm tra tệp trên đĩa.

```java
Path input = Path.of("data", "customers", "..", "./orders", "order-7.json");
Path normalized = input.normalize();

System.out.println(input);
System.out.println(normalized);
```

Kết quả được rút gọn về dạng tương đương về mặt cú pháp, chẳng hạn `data/orders/order-7.json`. Tuy nhiên, `normalize()` không xác nhận `data`, `orders` hoặc `order-7.json` có tồn tại hay không.

Các điểm cần nhớ:

- Không có thao tác đọc metadata hoặc kiểm tra sự tồn tại trên hệ thống tệp.
- Không phân giải symbolic link.
- Không chuyển đường dẫn tương đối thành tuyệt đối.
- Không bảo đảm kết quả nằm trong một thư mục gốc cho trước.
- Không xác minh quyền đọc, ghi hoặc loại mục (tệp hay thư mục).

`normalize()` hữu ích để loại bỏ thành phần đường dẫn dư thừa trước khi so sánh hoặc tạo đường dẫn con. Nhưng nó chỉ xử lý cấu trúc tên theo cú pháp của provider.

### Vì sao symbolic link làm việc chuẩn hóa trở nên nhạy cảm?

Giả sử trong thư mục hiện tại có symbolic link `shortcut` trỏ đến `/srv/app/data/archive`. Đường dẫn `shortcut/../settings.json` có thể được hệ điều hành phân giải bằng cách đi theo `shortcut` trước, rồi đi lên thư mục cha của đích link. Trong khi đó, `normalize()` rút gọn chuỗi thành `settings.json` dựa trên các thành phần tên mà không biết `shortcut` là symbolic link.

Vì vậy, chuẩn hóa cú pháp có thể tạo ra đường dẫn khác với đối tượng mà hệ điều hành sẽ truy cập khi phân giải đường dẫn ban đầu. Khi đường dẫn có thể chứa symbolic link, không dùng `normalize()` như một phép thay thế cho việc kiểm tra hệ thống tệp.

## Chuyển thành đường dẫn tuyệt đối bằng `toAbsolutePath()`

`Path.toAbsolutePath()` chuyển một đường dẫn tương đối thành đường dẫn tuyệt đối bằng cách kết hợp nó với thư mục làm việc hiện tại theo quy tắc của provider. Nếu đường dẫn đã tuyệt đối, phương thức thường trả về chính đường dẫn tuyệt đối đó.

```java
Path relative = Path.of("data", "settings.json");
Path absolute = relative.toAbsolutePath();

System.out.println(absolute);
```

Đường dẫn tuyệt đối có root hoặc gốc volume phù hợp với hệ điều hành. Ví dụ trên Windows có thể cho kết quả bắt đầu bằng `C:\...`; trên Unix thường bắt đầu bằng `/...`.

Điều quan trọng là `toAbsolutePath()` không đồng nghĩa với `toRealPath()`:

- Nó không bắt buộc mục cuối cùng phải tồn tại.
- Nó không xác minh tất cả thành phần thư mục có tồn tại.
- Nó không mặc định phân giải symbolic link.
- Nó không loại bỏ mọi thành phần `.` hoặc `..`; nếu cần rút gọn cú pháp, có thể gọi thêm `normalize()`.

Có thể kết hợp hai thao tác khi cần một đường dẫn tuyệt đối đã rút gọn về mặt cú pháp:

```java
Path absoluteNormalized = Path.of("data", "..", "config", "app.json")
    .toAbsolutePath()
    .normalize();
```

Kết quả vẫn chỉ là đường dẫn tuyệt đối đã chuẩn hóa về cú pháp. Nó chưa phải bằng chứng rằng đường dẫn thực tế tồn tại hoặc nằm trong vùng lưu trữ an toàn.

## Phân giải đường dẫn thực bằng `toRealPath()`

`Path.toRealPath()` truy cập hệ thống tệp và trả về đường dẫn thực của một mục có thể phân giải. Theo mặc định, phương thức đi theo symbolic link, loại bỏ các thành phần dư thừa và tạo đường dẫn tuyệt đối. Nếu đường dẫn không tồn tại hoặc không thể phân giải do quyền hay lỗi hệ thống tệp, phương thức ném `IOException` hoặc ngoại lệ con phù hợp.

```java
Path requested = Path.of("data", "current", "settings.json");
Path real = requested.toRealPath();

System.out.println("Đường dẫn được yêu cầu: " + requested);
System.out.println("Đường dẫn thực: " + real);
```

Nếu `data/current` là symbolic link trỏ đến thư mục khác, `real` phản ánh đường dẫn sau khi phân giải link. Vì thế, `toRealPath()` hữu ích khi cần biết một đường dẫn hiện đang dẫn đến vị trí nào trên hệ thống tệp.

### Không theo symbolic link với `NOFOLLOW_LINKS`

`toRealPath()` nhận các tùy chọn `LinkOption`. Khi truyền `LinkOption.NOFOLLOW_LINKS`, yêu cầu phân giải sẽ không đi theo symbolic link theo chính sách của provider. Điều này hữu ích khi muốn kiểm tra chính mục link thay vì đích mà nó trỏ đến.

```java
Path linkEntry = Path.of("data", "current");

Path pathFollowingLinks = linkEntry.toRealPath();
Path pathWithoutFollowingLinks = linkEntry.toRealPath(
    LinkOption.NOFOLLOW_LINKS
);
```

Hai kết quả có thể khác nhau khi `linkEntry` là symbolic link. Nếu mục đường dẫn không tồn tại hoặc có link treo, hành vi và lỗi cần được xử lý theo API cùng provider. Không nên mặc định rằng `NOFOLLOW_LINKS` làm cho mọi thành phần đường dẫn đều được xử lý như một mục độc lập trong mọi tình huống nền tảng.

### So sánh ba thao tác

| Tiêu chí | `normalize()` | `toAbsolutePath()` | `toRealPath()` |
|---|---|---|---|
| Mục tiêu | Rút gọn cú pháp đường dẫn | Tạo đường dẫn tuyệt đối | Phân giải mục thực trên hệ thống tệp |
| Đọc hệ thống tệp | Không | Không cần kiểm tra mục đích | Có |
| Cần mục tiêu tồn tại | Không | Không | Thông thường có |
| Xử lý symbolic link | Không phân giải | Không mặc định phân giải | Mặc định đi theo link |
| Kết quả tuyệt đối | Không bảo đảm | Có | Có |
| Kiểm tra quyền truy cập | Không | Không | Có thể thất bại nếu không đủ quyền |
| Dùng để kiểm tra vùng lưu trữ thực | Không đủ | Không đủ | Hữu ích nhưng vẫn cần xử lý race condition |

## Chuỗi thao tác thường gặp

Một ứng dụng có thể kết hợp các thao tác theo mục tiêu:

```java
Path configured = Path.of("data", "customers", "..", "orders");

// Bước 1: rút gọn thành phần cú pháp.
Path normalized = configured.normalize();

// Bước 2: tạo đường dẫn tuyệt đối theo working directory.
Path absolute = normalized.toAbsolutePath();

// Bước 3: chỉ khi cần xác nhận mục thực tồn tại, phân giải trên đĩa.
Path real = absolute.toRealPath();
```

Không phải ứng dụng nào cũng cần cả ba bước. Nếu mục tiêu chưa tồn tại vì ứng dụng sắp tạo tệp mới, `toRealPath()` trên chính đường dẫn đó sẽ thất bại. Trong trường hợp này, cần xác minh thư mục cha đã tồn tại và phân giải được, sau đó tạo mục con bằng quy trình có kiểm soát.

## Đường dẫn chuẩn hóa không đồng nghĩa cùng một tệp

Hai đường dẫn có thể khác nhau về chuỗi nhưng vẫn trỏ đến cùng một đối tượng. Ví dụ:

- `data/./orders.json` và `data/orders.json` có thể được rút gọn thành cùng đường dẫn cú pháp.
- `data/current.json` có thể là symbolic link đến `data/versions/v2.json`.
- `data/orders-copy.json` có thể là hard link của `data/orders.json`.
- Trên một số hệ thống tệp, chữ hoa và chữ thường trong tên có thể được xử lý không phân biệt; trên hệ thống khác chúng có thể là hai tên khác nhau.

Không dùng so sánh chuỗi để xác định hai đường dẫn có cùng đối tượng hay không. Khi cả hai mục có thể truy cập, dùng `Files.isSameFile`:

```java
Path first = Path.of("data", "orders.json");
Path second = Path.of("data", "orders-copy.json");

if (Files.isSameFile(first, second)) {
    System.out.println("Hai đường dẫn cùng xác định một tệp");
}
```

`Files.isSameFile` có thể kiểm tra symbolic link và hard link theo khả năng của hệ thống tệp. Phương thức có thể ném `IOException` nếu không thể xác định. Nó cần truy cập hệ thống tệp, vì vậy không dùng được như một phép so sánh thuần túy cho hai đường dẫn chưa tồn tại.

`BasicFileAttributes.fileKey()` cũng có thể cung cấp khóa nhận dạng mục nếu provider hỗ trợ. Giá trị này là opaque, có thể là `null`, và không nên được xem là ID bền vững xuyên lần khởi động, xuyên hệ thống tệp hoặc sau khi tệp bị thay thế.

## Dùng đường dẫn trong ứng dụng Java

### Tạo đường dẫn con bằng `resolve()`

`resolve()` ghép một thành phần hoặc đường dẫn khác vào đường dẫn cơ sở. Nếu đối số là đường dẫn tuyệt đối, kết quả có thể chính là đối số tuyệt đối đó thay vì nằm dưới thư mục cơ sở. Vì vậy, khi nhận đường dẫn từ người dùng, không được giả định `root.resolve(input)` luôn giữ kết quả bên trong `root`.

```java
Path root = Path.of("data");
Path child = root.resolve("customers/customer-42.json");
```

Với một ID đơn giản, nên xác thực định dạng ID trước khi dùng nó làm tên tệp:

```java
String id = "customer-42";
if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
    throw new IllegalArgumentException("ID không hợp lệ");
}

Path file = root.resolve(id + ".json");
```

Đây là allowlist minh họa cho một quy tắc ID cụ thể. Quy tắc thực tế cần khớp với định dạng ID nghiệp vụ và vẫn nên kết hợp kiểm tra đường dẫn sau khi resolve.

### So sánh đường dẫn con với thư mục gốc

`Path.startsWith(Path)` so sánh theo thành phần đường dẫn, khác với `String.startsWith`. Ví dụ, chuỗi `C:\data-backup\x` bắt đầu bằng `C:\data`, nhưng nó không phải đường dẫn con của thư mục `C:\data` theo cấu trúc thành phần.

```java
Path root = Path.of("C:/app/data").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Đường dẫn nằm ngoài thư mục dữ liệu");
}
```

Kiểm tra này chặn nhiều trường hợp thoát thư mục bằng `..` và đường dẫn tuyệt đối. Tuy nhiên, nó chỉ là kiểm tra cú pháp. Nếu một thành phần bên trong `root` là symbolic link trỏ ra ngoài, đường dẫn vẫn có thể vượt khỏi vùng lưu trữ khi hệ điều hành phân giải link.

Ngoài ra, `Path.startsWith` chỉ có ý nghĩa giữa các đường dẫn tương thích với cùng provider và cùng quy tắc đường dẫn. Tránh so sánh một `Path` của provider này với đường dẫn được tạo từ provider khác.

## Kiểm tra đường dẫn thực trước khi truy cập

Nếu mục tiêu đã tồn tại, ứng dụng có thể phân giải cả root và candidate rồi so sánh:

```java
Path rootReal = configuredRoot.toRealPath();
Path candidateReal = rootReal.resolve(userSuppliedName).toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Mục tiêu thực nằm ngoài thư mục dữ liệu");
}
```

Ví dụ này minh họa nguyên tắc, nhưng cần xác thực `userSuppliedName` là đường dẫn tương đối theo chính sách ứng dụng. Nếu nó là đường dẫn tuyệt đối, `resolve()` có thể bỏ qua `rootReal`; phép kiểm tra `startsWith` sau đó phải từ chối đường dẫn ngoài root.

Với tệp mới chưa tồn tại, không thể gọi `toRealPath()` trên chính tệp đó. Có thể phân giải thư mục cha rồi tạo tên cuối:

```java
Path rootReal = configuredRoot.toRealPath();
Path candidate = rootReal.resolve(userSuppliedName).normalize();
Path parent = candidate.getParent();

if (parent == null) {
    throw new SecurityException("Thiếu thư mục cha");
}

Path parentReal = parent.toRealPath();
if (!parentReal.startsWith(rootReal)) {
    throw new SecurityException("Thư mục cha nằm ngoài vùng dữ liệu");
}

Path target = parentReal.resolve(candidate.getFileName());
```

Đoạn mã cần thêm kiểm tra rằng đầu vào là đường dẫn tương đối, không rỗng, có tên cuối hợp lệ và không thay đổi cấu trúc thư mục ngoài dự kiến. Nó cũng giả định thư mục cha tồn tại. Nếu cần tạo thư mục cha, hãy tạo từng bước trong vùng được kiểm soát rồi phân giải và xác minh lại.

## Path traversal và symbolic link

Path traversal xảy ra khi đầu vào làm ứng dụng truy cập một vị trí ngoài thư mục được phép. Một đầu vào như `../../secrets.txt` có thể thoát khỏi thư mục dữ liệu sau khi ghép đường dẫn. Symbolic link tạo thêm một tình huống: đường dẫn nhìn có vẻ nằm bên trong root nhưng một thành phần của nó trỏ đến vị trí bên ngoài.

Ví dụ, ứng dụng nhận tệp tải lên trong `uploads/`. Nếu một người có thể tạo `uploads/avatar.png` thành symbolic link trỏ đến `C:\private\credentials.txt` hoặc `/etc/some-file`, thao tác ghi theo đường dẫn đó có thể cập nhật đích của link.

Các nguyên tắc phòng tránh:

- Chấp nhận ID hoặc tên tệp theo allowlist rõ ràng; tránh nhận đường dẫn tùy ý nếu nghiệp vụ chỉ cần một tên tệp.
- Dùng `Path.resolve()` và `Path.startsWith()` để kiểm tra cấu trúc thành phần sau khi chuẩn hóa cú pháp; không dùng kiểm tra chuỗi.
- Với mục đã tồn tại, dùng `toRealPath()` để xác minh vị trí sau khi phân giải symbolic link.
- Quyết định rõ ứng dụng có cho phép symbolic link trong thư mục dữ liệu hay không. Khi không cho phép, kiểm tra mục link bằng `NOFOLLOW_LINKS` và áp dụng chính sách nhất quán cho cả quá trình mở, ghi, xóa và duyệt.
- Giới hạn quyền ghi trên thư mục để người dùng không tin cậy không thể thay thế mục tên hoặc thư mục cha.
- Không giả định việc kiểm tra đường dẫn một lần sẽ bảo vệ mọi thao tác tiếp theo.

## Rủi ro TOCTOU: đường dẫn có thể thay đổi sau khi kiểm tra

TOCTOU (time of check to time of use) là lỗi xảy ra khi trạng thái được kiểm tra và trạng thái tại thời điểm sử dụng khác nhau. Ví dụ, ứng dụng gọi `toRealPath()` để xác minh một đường dẫn nằm trong thư mục an toàn. Ngay sau đó, một tiến trình khác có quyền ghi thư mục thay symbolic link hoặc đổi tên một thư mục thành link. Khi ứng dụng mở đường dẫn, nó có thể truy cập một mục khác với mục vừa kiểm tra.

Vì thế, chuỗi thao tác `normalize()`, `toRealPath()`, kiểm tra `startsWith()` rồi `Files.newOutputStream()` không tự tạo thành một giao dịch nguyên tử. Mỗi bước có thể quan sát một trạng thái hệ thống tệp khác nhau.

Với thư mục có thể bị tiến trình khác sửa đồng thời, cân nhắc:

- Thiết lập quyền thư mục để chỉ tiến trình tin cậy có thể tạo, xóa hoặc thay thế mục tên.
- Dùng thao tác tạo mới có tùy chọn `CREATE_NEW` khi cần bảo đảm không ghi đè một mục đã tồn tại.
- Dùng `LinkOption.NOFOLLOW_LINKS` trong các API hỗ trợ khi chính sách yêu cầu không theo symbolic link; lưu ý tùy chọn áp dụng theo hợp đồng của từng API.
- Cân nhắc `SecureDirectoryStream` nếu provider hỗ trợ. API này cho phép thao tác tương đối với một thư mục đã mở và có thể giảm rủi ro một số thay đổi đường dẫn giữa lúc kiểm tra và sử dụng.
- Nếu provider không hỗ trợ cơ chế thao tác tương đối an toàn, hãy giới hạn quyền thay đổi thư mục và thiết kế vùng lưu trữ sao cho không có tác nhân không tin cậy cạnh tranh quyền ghi.

`SecureDirectoryStream` không được mọi provider hỗ trợ. Có thể kiểm tra bằng cách xem đối tượng `DirectoryStream` có triển khai interface này hay không; không nên giả định mọi hệ thống tệp mặc định đều cung cấp.

## Ví dụ tạo tệp mới với kiểm soát tên

Ví dụ sau chỉ nhận một ID đơn giản, xác minh thư mục gốc và tạo tệp mới nếu tên chưa tồn tại:

```java
Path rootReal = configuredRoot.toRealPath();

if (!id.matches("[A-Za-z0-9_-]{1,64}")) {
    throw new IllegalArgumentException("ID không hợp lệ");
}

Path target = rootReal.resolve(id + ".json").normalize();
if (!target.startsWith(rootReal)) {
    throw new SecurityException("Đường dẫn nằm ngoài root");
}

try (SeekableByteChannel channel = Files.newByteChannel(
        target,
        Set.of(StandardOpenOption.CREATE_NEW,
               StandardOpenOption.WRITE,
               LinkOption.NOFOLLOW_LINKS))) {
    ByteBuffer buffer = ByteBuffer.wrap(jsonBytes);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

Ví dụ giả định thư mục root và quyền truy cập đã được thiết lập an toàn, `id` đã được kiểm tra theo quy tắc nghiệp vụ và provider hỗ trợ các tùy chọn được dùng. `CREATE_NEW` yêu cầu tạo mục mới và thất bại nếu tên đã tồn tại; `NOFOLLOW_LINKS` yêu cầu không theo symbolic link theo hợp đồng của provider. Đây là minh họa cho việc tạo mới, chưa phải quy trình ghi nguyên tử đầy đủ cho dữ liệu quan trọng. Với dữ liệu cần độ bền cao, vẫn cần ghi tệp tạm, kiểm tra nội dung, `force`, thay thế an toàn và cơ chế khóa/phục hồi thích hợp.

## Những lỗi thường gặp

| Cách làm dễ sai | Vì sao không đủ | Cách xử lý phù hợp hơn |
|---|---|---|
| Dùng `normalize()` để kết luận tệp nằm trong root | Không phân giải symbolic link | Kiểm tra đường dẫn thực khi mục tồn tại và kiểm soát quyền thư mục |
| Dùng `String.startsWith()` | Có thể nhầm `data-old` là thư mục con của `data` | Dùng `Path.startsWith(Path)` sau khi chuẩn hóa |
| Cho rằng `toAbsolutePath()` xác nhận tệp tồn tại | Nó chỉ tạo đường dẫn tuyệt đối | Dùng `toRealPath()` khi cần xác minh mục hiện có |
| Gọi `toRealPath()` cho tệp sắp tạo | Tệp chưa tồn tại nên phân giải thất bại | Phân giải thư mục cha rồi tạo mục con có kiểm soát |
| So sánh chuỗi để xác định cùng tệp | Bỏ qua symbolic link, hard link và quy tắc hệ thống tệp | Dùng `Files.isSameFile()` khi cả hai mục truy cập được |
| Kiểm tra rồi mở đường dẫn sau đó | Mục có thể bị thay thế giữa hai thao tác | Giảm quyền thay đổi thư mục, dùng thao tác tương đối an toàn khi có hỗ trợ |

## Quy trình lựa chọn API

Hãy bắt đầu từ câu hỏi ứng dụng cần trả lời:

1. **Chỉ cần rút gọn cú pháp?** Dùng `normalize()`; không giả định nó kiểm tra hệ thống tệp.
2. **Cần đường dẫn tuyệt đối theo thư mục làm việc hiện tại?** Dùng `toAbsolutePath()`; nếu muốn rút gọn thêm, kết hợp `normalize()`.
3. **Cần biết mục hiện có được phân giải đến đâu?** Dùng `toRealPath()` và xử lý lỗi không tồn tại, quyền hoặc symbolic link.
4. **Cần kiểm tra chính mục link?** Dùng `Files.isSymbolicLink`, `readAttributes(..., NOFOLLOW_LINKS)` hoặc `toRealPath(NOFOLLOW_LINKS)` tùy mục tiêu.
5. **Cần biết hai đường dẫn có cùng đối tượng?** Dùng `Files.isSameFile()` thay vì so sánh chuỗi.
6. **Cần giới hạn truy cập trong một thư mục?** Xác thực đầu vào, resolve theo root, kiểm tra thành phần bằng `Path.startsWith`, phân giải link cho mục đã tồn tại và xử lý rủi ro TOCTOU.

## Kết luận

`normalize()` chỉ chuẩn hóa cấu trúc cú pháp; `toAbsolutePath()` tạo đường dẫn tuyệt đối theo ngữ cảnh tiến trình; `toRealPath()` truy cập hệ thống tệp để phân giải đường dẫn thực và mặc định đi theo symbolic link. Không thao tác nào trong số đó tự tạo ra một ranh giới bảo mật hoàn chỉnh. Khi lưu dữ liệu bền vững, hãy chọn API đúng mục đích, xác thực tên do người dùng cung cấp, kiểm tra cả symbolic link và quyền thư mục, đồng thời thiết kế để chịu được thay đổi đường dẫn giữa lúc kiểm tra và lúc sử dụng.
