# Tránh phụ thuộc vào dấu phân cách và quy ước đường dẫn hệ điều hành

Một đường dẫn có thể được viết bằng chuỗi ký tự, nhưng cách hệ điều hành diễn giải chuỗi đó phụ thuộc vào filesystem và quy tắc của nền tảng. Windows thường hiển thị dấu gạch chéo ngược (`\`), trong khi Linux và macOS thường hiển thị dấu gạch chéo xuôi (`/`). Ngoài dấu phân cách, các nền tảng còn khác nhau về ký tự hợp lệ trong tên, chữ hoa/chữ thường, ổ đĩa, thư mục gốc và symbolic link.

Nếu ứng dụng Java tự nối chuỗi đường dẫn hoặc giả định mọi máy đều dùng cùng một quy ước, dữ liệu có thể được tạo sai vị trí, không mở được sau khi triển khai sang hệ điều hành khác, hoặc vô tình thoát khỏi thư mục lưu trữ dự kiến. API `java.nio.file.Path`, `Files` và `FileSystem` giúp chương trình làm việc theo quy tắc của filesystem đang sử dụng.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, các tệp dữ liệu, metadata, tệp tạm và backup cần được tìm thấy nhất quán qua các môi trường triển khai. Vì vậy, đường dẫn phải được tạo và xử lý bằng API phù hợp với provider; chuỗi chỉ nên được dùng ở ranh giới cấu hình hoặc hiển thị.

Các ví dụ dùng `Path.of(...)` nên yêu cầu Java 11 trở lên. Với dự án Java 8, có thể thay `Path.of(...)` bằng `Paths.get(...)`; các nguyên tắc về `Path`, `resolve` và provider vẫn giữ nguyên.

## 1. Dấu phân cách đường dẫn thay đổi theo filesystem

Một đường dẫn dạng văn bản thường chứa các thành phần thư mục và tên tệp. Trên Windows, đường dẫn thường được hiển thị như `D:\app-data\records\record-42.bin`; trên Linux hoặc macOS, nó thường được hiển thị như `/var/lib/example/records/record-42.bin`.

Java cung cấp dấu phân cách của filesystem mặc định qua `File.separator` hoặc `FileSystems.getDefault().getSeparator()`:

```java
import java.io.File;
import java.nio.file.FileSystems;

System.out.println(File.separator);
System.out.println(FileSystems.getDefault().getSeparator());
```

Trên Windows, kết quả thường là `\`; trên Unix-like, thường là `/`. Giá trị này hữu ích khi tương tác với API cũ nhận chuỗi hoặc khi hiển thị thông tin theo quy ước của filesystem. Tuy nhiên, không cần chèn separator bằng tay khi xây dựng một `Path`.

Không nên viết:

```java
String fileName = root + "\\records\\record-42.bin";
```

Đoạn mã trên giả định Windows. Trên Linux hoặc macOS, dấu `\` có thể được xem là ký tự bình thường trong tên thành phần, khiến đường dẫn không có cấu trúc như mong muốn.

## 2. Dùng Path.resolve thay cho nối chuỗi

`Path` biểu diễn đường dẫn theo quy tắc của một `FileSystem`. Hãy tạo các thành phần riêng rồi dùng `resolve(...)` để kết hợp:

```java
import java.nio.file.Path;

Path root = Path.of("D:/app-data/example"); // Ví dụ root tuyệt đối trên Windows
Path records = root.resolve("records");
Path record = records.resolve("record-42.bin");

System.out.println(record);
```

Khi chạy trên Windows, provider mặc định sẽ hiển thị đường dẫn theo quy tắc Windows. Trên Linux hoặc macOS, root cần được cấu hình theo vị trí hợp lệ của nền tảng đó, còn cách ghép các thành phần vẫn giữ nguyên:

```java
Path root = Path.of(configuredAbsoluteRoot);
Path record = root.resolve("records").resolve("record-42.bin");
```

`resolve` giúp API chọn dấu phân cách phù hợp. Cách này cũng làm rõ cấu trúc: `root` là thư mục gốc, `records` là thư mục con và `record-42.bin` là tên tệp.

Nếu dùng `java.io.File` trong mã cũ, constructor nhận parent và child cũng có thể kết hợp thành phần đường dẫn, nhưng `Path` là API hiện đại được khuyến nghị cho thao tác hệ thống tệp:

```java
import java.io.File;

File record = new File(new File("D:/app-data/example", "records"), "record-42.bin");
```

Không trộn việc tạo `Path` với thao tác cắt, thay thế separator trên chuỗi. Ví dụ `replace("\\", "/")` không biến một đường dẫn Windows thành một đường dẫn hợp lệ trên mọi hệ thống; nó chỉ thay ký tự trong chuỗi mà không giải quyết ổ đĩa, UNC, provider hoặc quy tắc tên.

## 3. Path thuộc về một FileSystem provider

`Path` không phải một chuỗi trừu tượng độc lập với filesystem. Mỗi `Path` thuộc về một `FileSystem` và provider tương ứng. `Path.of(...)` tạo đường dẫn trên filesystem mặc định của JVM:

```java
Path defaultPath = Path.of("records", "record-42.bin");
System.out.println(defaultPath.getFileSystem().provider().getScheme());
```

Filesystem mặc định thường dùng scheme `file`. Tuy nhiên, Java còn cho phép provider khác, chẳng hạn filesystem trong ZIP/JAR. Một đường dẫn thuộc ZIP filesystem phải được tạo từ chính filesystem đó; không nên ghép tùy tiện với `Path` thuộc filesystem mặc định.

Ví dụ minh họa với ZIP filesystem:

```java
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.util.Map;

URI zipUri = URI.create("jar:file:/opt/app/archive.zip");
try (FileSystem zipFs = FileSystems.newFileSystem(zipUri, Map.of())) {
    Path entry = zipFs.getPath("records", "record-42.bin");
    System.out.println(entry);
}
```

`entry` thuộc `zipFs`; các thao tác với nó phải dùng provider tương ứng và filesystem phải còn mở. Ví dụ này cần file ZIP tồn tại và provider ZIP có sẵn trong runtime. Không thể giả định một `Path` trong ZIP có thể được dùng trực tiếp như một đường dẫn tệp thông thường.

Khi xây dựng thư viện lưu trữ, nếu API nhận một `Path`, hãy giữ nhất quán provider cho những đường dẫn được kết hợp. Có thể kiểm tra filesystem qua `path.getFileSystem()` khi thiết kế cần hỗ trợ provider ngoài filesystem mặc định.

## 4. Đường dẫn tương đối, tuyệt đối và thư mục gốc

Đường dẫn tương đối không có root; nó cần một base để được diễn giải. Đường dẫn tuyệt đối có root theo quy tắc của filesystem.

```java
Path relative = Path.of("records", "record-42.bin");
Path absolute = relative.toAbsolutePath();

System.out.println(relative.isAbsolute());
System.out.println(absolute.isAbsolute());
System.out.println(absolute.getRoot());
```

`toAbsolutePath()` dựa vào ngữ cảnh của filesystem mặc định nếu đường dẫn là tương đối; nó không tự chọn storage root ổn định cho ứng dụng. Nếu vị trí lưu trữ phải độc lập với working directory, hãy lấy root từ cấu hình tuyệt đối đã chọn rồi `resolve` các thành phần con.

Trên Windows, cần chú ý sự khác nhau giữa đường dẫn có root và đường dẫn tương đối theo ổ đĩa. Ví dụ `C:\data\records` là đường dẫn tuyệt đối có root trên ổ C, trong khi `C:data\records` là đường dẫn tương đối theo thư mục hiện hành của ổ C. Không nên tự suy luận đường dẫn tuyệt đối chỉ vì chuỗi bắt đầu bằng ký tự ổ đĩa và dấu hai chấm; hãy dùng `Path.isAbsolute()` và kiểm tra root theo provider.

Windows còn hỗ trợ đường dẫn UNC như `\\server\share\folder\file.bin`, trong đó root có thể bao gồm tên máy chủ và share. Linux/macOS thường dùng `/` làm root. `Path.getRoot()` và `Path.getFileSystem()` cho biết cách provider đang biểu diễn root; không nên tự tách chuỗi để lấy ổ đĩa hoặc share.

## 5. Dùng các thao tác Path đúng mục đích

Các phương thức `Path` thường gặp có ý nghĩa khác nhau:

| Phương thức | Công dụng | Giới hạn cần nhớ |
|---|---|---|
| `resolve(other)` | Ghép thành phần hoặc đường dẫn con | Nếu `other` là đường dẫn tuyệt đối, kết quả có thể là chính `other`, không còn nằm dưới root ban đầu |
| `resolveSibling(other)` | Thay thành phần cuối bằng tên khác trong cùng thư mục cha | Không tự kiểm tra quyền hay sự tồn tại |
| `getFileName()` | Lấy thành phần cuối của đường dẫn | Có thể trả `null` với một số root |
| `getParent()` | Lấy thư mục cha | Có thể trả `null` nếu không có parent |
| `getRoot()` | Lấy root theo provider | Cách biểu diễn khác nhau giữa filesystem |
| `normalize()` | Rút gọn thành phần `.` và `..` theo cú pháp | Không truy cập filesystem, không phân giải symbolic link |
| `toAbsolutePath()` | Tạo đường dẫn tuyệt đối | Đường dẫn tương đối được neo vào ngữ cảnh hiện tại của provider |
| `toRealPath()` | Phân giải đường dẫn hiện hữu trên filesystem | Có I/O, thường đi theo symbolic link và có thể ném `IOException` |
| `relativize(other)` | Tạo đường dẫn tương đối từ một path đến path khác | Có thể lỗi nếu hai path không cùng filesystem hoặc không tương thích root |

Ví dụ:

```java
Path root = Path.of("/var/lib/example");
Path file = root.resolve("records").resolve("record-42.bin");

System.out.println(file.getFileName()); // record-42.bin
System.out.println(file.getParent());   // /var/lib/example/records
System.out.println(file.normalize());
```

Đoạn root trong ví dụ trên dành cho filesystem Unix-like. Khi viết ví dụ đa nền tảng, hãy nhận root tuyệt đối từ cấu hình thay vì cố định `/var/lib/...` hoặc `D:/...` trong logic nghiệp vụ.

### Không để resolve nhận đường dẫn tuyệt đối ngoài ý muốn

Nếu `child` là đường dẫn tuyệt đối, `root.resolve(child)` có thể trả về `child`. Vì thế, không nên truyền trực tiếp một chuỗi tùy ý từ người dùng vào `resolve` rồi cho rằng kết quả luôn ở trong root.

```java
static Path resolveFileName(Path root, String fileName) {
    if (root == null || !root.isAbsolute()) {
        throw new IllegalArgumentException("root phải là đường dẫn tuyệt đối");
    }
    if (fileName == null || fileName.isBlank()) {
        throw new IllegalArgumentException("Tên tệp không được để trống");
    }

    Path name = root.getFileSystem().getPath(fileName);
    if (name.isAbsolute() || name.getNameCount() != 1
            || name.getParent() != null || name.toString().isEmpty()
            || name.toString().equals(".") || name.toString().equals("..")) {
        throw new IllegalArgumentException("Chỉ chấp nhận một thành phần tên tệp");
    }

    Path normalizedRoot = root.normalize();
    Path candidate = normalizedRoot.resolve(name).normalize();
    if (!candidate.startsWith(normalizedRoot)) {
        throw new SecurityException("Đường dẫn nằm ngoài thư mục gốc");
    }
    return candidate;
}
```

Đoạn mã trên minh họa kiểm soát cú pháp cho một tên tệp đơn. Trong hệ thống thực tế, `root` nên là storage root tuyệt đối đã được khởi tạo và xác minh; không nên gọi `toAbsolutePath()` ở nhiều nơi để ngầm dựa vào working directory. Kiểm tra `startsWith` ở mức `Path` cũng không xử lý symbolic link trỏ ra ngoài root, nên cần kiểm soát quyền thư mục và xác minh đường dẫn thực khi phù hợp.

## 6. Tên tệp có quy ước khác nhau giữa các hệ điều hành

Ngay cả khi separator được xử lý đúng, tên tệp vẫn có thể không portable. Một số khác biệt thường gặp:

- Windows không cho phép một số ký tự trong thành phần tên như `<`, `>`, `:`, `"`, `/`, `\\`, `|`, `?`, `*` và ký tự điều khiển.
- Windows có các tên thiết bị dành riêng như `CON`, `PRN`, `AUX`, `NUL`, `COM1` đến `COM9`, `LPT1` đến `LPT9`; các tên này vẫn có thể bị dành riêng khi thêm phần mở rộng, ví dụ `CON.txt`.
- Windows thường không phân biệt chữ hoa và chữ thường trong cấu hình mặc định phổ biến, trong khi nhiều filesystem Unix-like phân biệt. Tuy nhiên, khả năng phân biệt chữ hoa/chữ thường là đặc tính filesystem và cấu hình volume, không nên suy ra tuyệt đối chỉ từ tên hệ điều hành.
- Windows thường không chấp nhận dấu chấm hoặc khoảng trắng ở cuối thành phần tên. Một số filesystem có giới hạn độ dài tên hoặc đường dẫn khác nhau.
- Quy tắc chuẩn hóa Unicode và cách so sánh tên có thể khác nhau. Hai chuỗi Unicode nhìn giống nhau có thể được biểu diễn bằng dãy code point khác nhau.

Vì vậy, không nên dùng trực tiếp tên do người dùng nhập làm tên tệp nếu kho cần di chuyển qua nhiều hệ điều hành. Có hai hướng phổ biến:

1. Dùng ID nội bộ có tập ký tự hạn chế để đặt tên tệp; lưu tên hiển thị nguyên bản trong metadata.
2. Nếu nghiệp vụ bắt buộc tên tệp phản ánh tên người dùng, định nghĩa một quy tắc chuẩn hóa và từ chối tên không hợp lệ; không tự ý đổi tên mà không giữ được ánh xạ.

Ví dụ tạo tên tệp từ ID an toàn:

```java
import java.nio.file.Path;
import java.util.Locale;
import java.util.Set;

static String portableRecordFileName(String id) {
    if (id == null || !id.matches("[A-Za-z0-9][A-Za-z0-9_-]{0,63}")) {
        throw new IllegalArgumentException("ID chỉ được chứa chữ ASCII, số, _ hoặc -");
    }

    String upper = id.toUpperCase(Locale.ROOT);
    Set<String> reserved = Set.of("CON", "PRN", "AUX", "NUL");
    if (reserved.contains(upper) || upper.matches("COM[1-9]")
            || upper.matches("LPT[1-9]")) {
        throw new IllegalArgumentException("ID trùng tên thiết bị dành riêng trên Windows");
    }

    return id + ".bin";
}

static Path recordPath(Path root, String id) {
    return root.resolve("records").resolve(portableRecordFileName(id));
}
```

Đây là một quy ước tên hẹp, dễ di chuyển giữa các filesystem thông dụng; nó không phải danh sách đầy đủ mọi giới hạn của mọi filesystem. Nếu ID được tạo tự động bằng UUID, có thể dùng chuỗi UUID làm tên tệp và lưu nhãn do người dùng chọn trong metadata.

## 7. Chuẩn hóa Unicode và so sánh tên

Unicode cho phép một ký tự có thể được biểu diễn bằng nhiều chuỗi code point tương đương về mặt hiển thị. Ví dụ, một chữ có dấu có thể được mã hóa dưới dạng ký tự dựng sẵn hoặc ký tự cơ sở kết hợp dấu. Một số filesystem chuẩn hóa tên theo quy tắc riêng; một số filesystem khác giữ nguyên chuỗi.

Nếu ứng dụng dùng tên hiển thị làm khóa nghiệp vụ, hãy xác định quy tắc chuẩn hóa ở tầng ứng dụng, ví dụ NFC, và dùng cùng quy tắc khi tạo, tra cứu và so sánh:

```java
import java.text.Normalizer;

static String canonicalDisplayName(String value) {
    return Normalizer.normalize(value, Normalizer.Form.NFC);
}
```

NFC giúp thống nhất cách biểu diễn Unicode ở tầng ứng dụng, nhưng không bảo đảm mọi filesystem sẽ coi mọi tên đã chuẩn hóa là giống nhau. Nếu cần tra cứu không phân biệt hoa thường, phải quy định riêng cách chuẩn hóa chữ hoa/chữ thường và kiểm tra xung đột. Không nên chỉ dựa vào `String.equalsIgnoreCase()` để mô phỏng đầy đủ quy tắc tên của filesystem.

Một thiết kế an toàn là tách ba giá trị: ID nội bộ ổn định, tên hiển thị gốc và khóa tìm kiếm đã chuẩn hóa. Tên tệp vật lý được tạo từ ID; tên hiển thị được giữ trong metadata; khóa tìm kiếm dùng quy tắc ứng dụng để tránh tạo hai bản ghi logic trùng nhau.

## 8. Phân biệt Path với URI và URL

`Path` là đường dẫn thuộc một filesystem provider. `URI` là định danh tài nguyên theo cú pháp URI; `URL` mô tả địa chỉ tài nguyên có thể được mở qua một giao thức. Chúng không thể thay thế trực tiếp cho nhau.

Để chuyển một `Path` của filesystem mặc định thành URI:

```java
import java.net.URI;
import java.nio.file.Path;

Path path = Path.of("data", "records", "record 42.bin").toAbsolutePath();
URI uri = path.toUri();
System.out.println(uri);
```

`toUri()` tạo URI có scheme phù hợp, thường là `file`, và xử lý ký tự cần escape theo cú pháp URI. Khi có URI `file` tương thích với provider đã cài, có thể dùng `Path.of(uri)` để chuyển ngược:

```java
Path restored = Path.of(uri);
```

Không nên tự thay dấu cách bằng `%20`, tự thay `\\` bằng `/` hoặc coi URL tải xuống là đường dẫn cục bộ. Nếu một cấu hình chứa URI, hãy kiểm tra scheme và chọn provider phù hợp. `Path.of(URI)` có thể ném lỗi nếu không có provider hỗ trợ scheme đó hoặc URI không phù hợp với provider.

## 9. Tách quy tắc hệ điều hành khỏi logic lưu trữ

Một lớp lưu trữ nên nhận `Path` đã được cấu hình thay vì tự tạo chuỗi đường dẫn theo hệ điều hành. Ví dụ:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class RecordStore {
    private final Path recordsDirectory;

    RecordStore(Path storageRoot) throws IOException {
        if (!storageRoot.isAbsolute()) {
            throw new IllegalArgumentException("storageRoot phải tuyệt đối");
        }
        this.recordsDirectory = storageRoot.normalize().resolve("records");
        Files.createDirectories(recordsDirectory);
    }

    Path pathFor(String recordId) {
        return recordsDirectory.resolve(portableRecordFileName(recordId));
    }
}
```

Trong ví dụ này, `portableRecordFileName` là hàm xác thực ID ở mục trước. `RecordStore` không cần biết separator là `\\` hay `/`; provider của `Path` xử lý điều đó. Lớp khởi động chịu trách nhiệm chọn storage root đúng cho Windows, macOS, Linux hoặc máy chủ/container.

Không nên gọi `File.separator` trong từng repository để nối chuỗi. Nếu cần hiển thị đường dẫn, dùng `path.toString()`; nếu cần lưu cấu hình có tính di động, hãy lưu quy tắc cấu hình rõ ràng và tránh giả định một chuỗi hiển thị có thể được diễn giải giống nhau trên mọi provider.

## 10. Kiểm thử tính portable

Một chương trình chạy được trên máy phát triển chưa chứng minh đường dẫn sẽ hoạt động trên môi trường triển khai. Cần kiểm thử theo provider và filesystem mục tiêu.

Các trường hợp nên kiểm tra:

1. Tạo thư mục và tệp bằng `Path.resolve(...)` trên Windows, Linux và macOS nếu sản phẩm hỗ trợ các nền tảng này.
2. Tên tệp có khoảng trắng, dấu tiếng Việt, Unicode kết hợp, dấu chấm và phần mở rộng.
3. Tên có ký tự bị cấm trên Windows hoặc tên thiết bị dành riêng.
4. Hai tên chỉ khác chữ hoa/chữ thường trên filesystem phân biệt và không phân biệt hoa thường.
5. Đường dẫn tương đối, tuyệt đối, root của filesystem và UNC nếu cần hỗ trợ Windows network share.
6. Đường dẫn trên ổ đĩa khác khi gọi `relativize(...)`.
7. Symbolic link trong thư mục dữ liệu và đường dẫn có `..`.
8. Tệp tạm, rename và `ATOMIC_MOVE` trên filesystem triển khai thực tế.
9. Provider không phải filesystem mặc định nếu thư viện có hỗ trợ ZIP hoặc provider tùy chỉnh.

Trong unit test, dùng `@TempDir` của JUnit để cấp thư mục tạm và tạo path bằng API. Không so sánh chuỗi `Path.toString()` với một separator cố định; thay vào đó, so sánh `Path` hoặc kiểm tra hành vi đọc/ghi. Nếu sản phẩm hỗ trợ nhiều hệ điều hành, nên có CI chạy test trên từng hệ điều hành mục tiêu.

## 11. Các lỗi thường gặp

| Cách làm dễ lỗi | Vấn đề | Cách xử lý |
|---|---|---|
| Nối `root + "\\records\\x.bin"` | Giả định separator Windows | Dùng `root.resolve("records").resolve(name)` |
| Nối `root + "/records/" + name` | Giả định chuỗi slash được mọi provider diễn giải giống nhau | Dùng `Path` và `resolve` |
| Dùng `File.separator` để tạo mọi đường dẫn | Separator không giải quyết root, provider hoặc tên hợp lệ | Để `Path` thực hiện kết hợp |
| Thay `\\` thành `/` để chuyển nền tảng | Không xử lý ổ đĩa, UNC và semantics của provider | Phân tích cấu hình theo nền tảng và tạo `Path` đúng provider |
| Giả định `C:data` là tuyệt đối | Đây là dạng drive-relative trên Windows | Kiểm tra `isAbsolute()` và root |
| Dùng tên người dùng trực tiếp làm tên tệp | Có thể chứa ký tự cấm, tên reserved hoặc gây va chạm chữ hoa/thường | Dùng ID an toàn và lưu tên hiển thị trong metadata |
| Dùng `normalize()` để chống symlink | `normalize()` chỉ xử lý cú pháp | Xác minh đường dẫn thực và kiểm soát quyền thư mục |
| So sánh đường dẫn bằng chuỗi | Khác separator hoặc cách hiển thị có thể làm so sánh sai | Dùng API `Path` phù hợp và `Files.isSameFile()` khi cần kiểm tra cùng đối tượng |
| Dùng `Path` mặc định với ZIP filesystem | Hai path thuộc provider khác nhau | Tạo và thao tác path từ cùng `FileSystem` |

## 12. Checklist thiết kế

- [ ] Dùng `Path` thay vì nối chuỗi để tạo đường dẫn.
- [ ] Dùng `resolve(...)` để ghép thư mục và tên tệp.
- [ ] Không giả định separator của Windows, Linux hoặc macOS.
- [ ] Dùng `File.separator` hoặc `FileSystem.getSeparator()` chỉ khi cần hiển thị hoặc tương tác với API chuỗi cũ.
- [ ] Chọn storage root tuyệt đối từ cấu hình ổn định.
- [ ] Kiểm tra `isAbsolute()`, `getRoot()` và provider khi cần xử lý root khác nhau.
- [ ] Không coi `normalize()` là thao tác phân giải filesystem hoặc chống symbolic link.
- [ ] Không truyền đường dẫn tuyệt đối tùy ý vào `resolve` khi cần giới hạn bên dưới root.
- [ ] Dùng ID tệp có tập ký tự portable; lưu tên hiển thị riêng trong metadata.
- [ ] Xác định quy tắc Unicode, chữ hoa/chữ thường và tên reserved.
- [ ] Phân biệt `Path`, `URI` và `URL`.
- [ ] Kiểm thử trên mọi hệ điều hành và provider mà ứng dụng hỗ trợ.

## 13. Tự kiểm tra

1. Vì sao `root.resolve("records").resolve("record.bin")` an toàn và dễ bảo trì hơn nối chuỗi separator thủ công?
2. `File.separator` và `FileSystems.getDefault().getSeparator()` cung cấp thông tin gì?
3. Vì sao một `Path` thuộc ZIP filesystem không nên được ghép với `Path` thuộc filesystem mặc định?
4. Trên Windows, khác biệt giữa `C:\data\file.bin` và `C:data\file.bin` là gì?
5. Vì sao tên tệp do người dùng nhập có thể hoạt động trên Linux nhưng thất bại trên Windows?
6. `normalize()` khác `toRealPath()` như thế nào?
7. Khi nào nên chuyển `Path` thành URI và vì sao không nên thay separator bằng tay để làm việc đó?

Để lưu trữ bền vững trên nhiều hệ điều hành, ứng dụng cần coi đường dẫn là đối tượng có quy tắc của filesystem thay vì một chuỗi được ghép thủ công. `Path.resolve()` xử lý cấu trúc thành phần; provider xử lý separator và root; quy tắc tên portable giúp tránh lỗi khi di chuyển dữ liệu; còn kiểm thử đa nền tảng xác nhận hành vi thực tế. Khi tách các quy tắc đó khỏi logic nghiệp vụ, kho dữ liệu có thể được mở và quản lý nhất quán trên những môi trường triển khai khác nhau.
