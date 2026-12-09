# Vai trò của File, Path, Files và FileSystem

Java có nhiều API để làm việc với tệp và thư mục. Bốn kiểu thường gặp là `File`, `Path`, `Files` và `FileSystem`. Chúng liên quan với nhau nhưng giải quyết các trách nhiệm khác nhau: `File` là API cũ trong `java.io`, `Path` biểu diễn một đường dẫn, `Files` cung cấp các thao tác trên đường dẫn, còn `FileSystem` đại diện cho một hệ thống tệp cùng nhà cung cấp thực hiện các thao tác đó.

Khi thiết kế lưu trữ dữ liệu bền vững, hiểu đúng ranh giới này giúp chọn API phù hợp, xử lý ngoại lệ rõ ràng và tránh nhầm một đường dẫn với một tệp đang mở. Phần lớn ứng dụng Java hiện đại nên dùng Java NIO.2 (`Path`, `Files`, `FileSystem`) cho mã mới, đồng thời biết cách chuyển đổi với `File` khi tích hợp thư viện cũ.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`. Các ví dụ sử dụng API có trong Java 11 trở lên. Một số đoạn mã là phần thân phương thức; hãy khai báo `throws IOException` hoặc xử lý ngoại lệ tương ứng khi đưa vào chương trình.

Java NIO.2 được giới thiệu từ Java 7. Bài học dùng thêm một số phương thức tiện ích mới hơn như `Path.of`, `Files.readString` và `Files.writeString`, vì vậy các ví dụ hoàn chỉnh yêu cầu Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt vai trò của `java.io.File`, `java.nio.file.Path`, `Files` và `FileSystem`.
- Tạo, ghép, chuẩn hóa và chuyển đổi đường dẫn bằng `Path`.
- Thực hiện đọc, ghi, sao chép, di chuyển, xóa và truy vấn thuộc tính bằng `Files`.
- Hiểu vai trò của filesystem provider và khả năng làm việc với hệ thống tệp mặc định hoặc hệ thống tệp khác.
- Quản lý stream, channel và `FileSystem` đúng vòng đời.
- Chọn API và cách xử lý lỗi phù hợp cho ứng dụng lưu trữ bền vững.

## 1. Bức tranh tổng thể

Có thể hình dung mối quan hệ giữa các API như sau:

```text
Path  ----------------------> mô tả vị trí trong một FileSystem
  |                                      |
  |                                      v
  +-------------------------------> Files
                                         |
                                         v
                              FileSystemProvider
                                         |
                                         v
                              hệ điều hành / ZIP / provider khác

File (java.io) --toPath()--> Path của default FileSystem
```

| API | Vai trò chính | Có giữ nội dung tệp không? |
|---|---|---|
| `java.io.File` | API cũ mô tả tên đường dẫn và cung cấp một số thao tác cơ bản | Không. |
| `java.nio.file.Path` | Giá trị biểu diễn đường dẫn trong một `FileSystem` cụ thể | Không. |
| `java.nio.file.Files` | Các thao tác tĩnh đọc/ghi, tạo/xóa, copy/move và truy vấn thuộc tính | Không giữ nội dung sau khi thao tác kết thúc; một số phương thức trả về stream/channel cần đóng. |
| `java.nio.file.FileSystem` | Đại diện một hệ thống tệp, cung cấp đường dẫn, root, file store và các view được hỗ trợ | Không phải nội dung tệp; quản lý ngữ cảnh filesystem và provider. |

Một `Path` không chứng minh rằng tệp đã tồn tại. `Files` mới thực hiện thao tác I/O để kiểm tra hoặc thay đổi trạng thái. Khi mở một tệp, `Files.newInputStream`, `Files.newOutputStream` hoặc `FileChannel.open` trả về một tài nguyên riêng; tài nguyên này phải được đóng.

## 2. `java.io.File`: API đường dẫn kiểu cũ

`File` có từ các phiên bản Java đầu tiên. Nó biểu diễn một tên tệp hoặc thư mục và cung cấp các phương thức như `exists()`, `isFile()`, `isDirectory()`, `mkdir()`, `delete()` và `listFiles()`.

```java
import java.io.File;

File directory = new File("data");
File file = new File(directory, "records.txt");

if (directory.exists() && directory.isDirectory()) {
    System.out.println(file.getAbsolutePath());
}
```

`File` không phải file handle và không mở nội dung. Đối tượng `File` chỉ mang thông tin tên đường dẫn; để đọc hoặc ghi byte, mã cũ thường kết hợp với `FileInputStream`, `FileOutputStream`, `FileReader` hoặc `FileWriter`.

### Giới hạn cần biết

- Nhiều phương thức trả về `boolean`. Khi trả về `false`, ứng dụng thường không biết rõ nguyên nhân là tệp không tồn tại, thiếu quyền hay lỗi I/O khác.
- `list()` và `listFiles()` có thể trả về `null` khi không liệt kê được thư mục. Người gọi phải xử lý trường hợp này.
- `mkdir()` chỉ tạo một thư mục; `mkdirs()` cố tạo cả các thư mục cha còn thiếu. Cả hai trả về `boolean`, nên thông tin lỗi khá hạn chế.
- `renameTo()` có hành vi phụ thuộc nền tảng và không cung cấp đầy đủ tùy chọn hay ngoại lệ như NIO.2.
- `File` không có API thống nhất cho attribute view, symbolic link, thao tác atomic move và các thao tác đường dẫn nâng cao.

Ví dụ, đoạn mã sau khó phân biệt các lý do khiến thao tác thất bại:

```java
File target = new File("data/records.txt");
if (!target.delete()) {
    System.err.println("Không xóa được tệp");
}
```

Trong mã mới, `Files.delete(target.toPath())` thường tốt hơn vì ném ngoại lệ có kiểu, chẳng hạn `NoSuchFileException`, `AccessDeniedException` hoặc `DirectoryNotEmptyException`, giúp xử lý và ghi log chính xác hơn.

### Chuyển đổi giữa `File` và `Path`

`File.toPath()` tạo một `Path` tương ứng trong filesystem mặc định. `Path.toFile()` chuyển ngược lại nhưng chỉ được hỗ trợ với đường dẫn thuộc filesystem mặc định; với filesystem khác, phương thức có thể ném `UnsupportedOperationException`.

```java
import java.io.File;
import java.nio.file.Path;

File legacyFile = new File("data/records.txt");
Path path = legacyFile.toPath();

File backToFile = path.toFile();
```

Chuyển đổi này hữu ích khi một thư viện cũ yêu cầu `File`, còn phần lưu trữ của ứng dụng dùng `Path` và `Files`. Không nên chuyển đổi qua lại nhiều lần trong toàn bộ mã nguồn; hãy giữ `Path` làm kiểu chính trong lớp mới và chỉ chuyển ở ranh giới tích hợp.

## 3. `Path`: biểu diễn đường dẫn

`Path` thuộc `java.nio.file`. Nó biểu diễn một chuỗi tên gồm các thành phần theo quy tắc của filesystem đang sở hữu nó. `Path` là immutable: các thao tác như `resolve`, `normalize` và `resolveSibling` trả về một `Path` mới, không sửa đối tượng ban đầu.

### Tạo đường dẫn

```java
import java.nio.file.Path;

Path relative = Path.of("data", "records.txt");
Path absolute = Path.of("D:/app/data/records.txt");
Path fromString = Path.of("data/records.txt");
```

Các chuỗi đường dẫn có thể dùng dấu phân cách theo quy tắc của provider. Khi tạo đường dẫn từ các thành phần riêng, `Path.of("data", "records.txt")` giúp tránh tự nối chuỗi bằng dấu `/` hoặc `\\`.

Đường dẫn tương đối được diễn giải dựa trên thư mục làm việc hiện tại của tiến trình hoặc ngữ cảnh được provider quy định. Vì thư mục làm việc có thể khác giữa IDE, service, container và môi trường production, ứng dụng nên lấy thư mục dữ liệu từ cấu hình và tạo đường dẫn từ một root rõ ràng.

### Ghép đường dẫn với `resolve`

`resolve` ghép một thành phần hoặc đường dẫn con vào đường dẫn gốc:

```java
Path dataRoot = Path.of("var", "app-data");
Path customerFile = dataRoot.resolve("customers").resolve("customer-1001.dat");
```

Nếu đối số truyền vào `resolve` là một đường dẫn tuyệt đối, kết quả là đường dẫn tuyệt đối đó thay vì được ghép vào root. Vì vậy, không được truyền trực tiếp tên đường dẫn do người dùng cung cấp vào `resolve` mà không kiểm tra.

### Chuẩn hóa và chuyển thành đường dẫn tuyệt đối

`normalize()` loại bỏ các thành phần dư thừa theo cú pháp đường dẫn, chẳng hạn `.` và một số cặp `name/..`:

```java
Path input = Path.of("data", "customers", "..", "records.txt");
Path normalized = input.normalize();
Path absoluteNormalized = normalized.toAbsolutePath().normalize();
```

Đây là chuẩn hóa từ vựng; nó không truy cập filesystem và không xác minh symbolic link. Ví dụ `data/link/../records.txt` có thể cho kết quả khác về đối tượng thực tế nếu `link` là symbolic link. Không dùng `normalize()` đơn lẻ làm biện pháp bảo vệ ranh giới thư mục.

### `toRealPath()`

`toRealPath()` yêu cầu provider phân giải đường dẫn thực tế. Thông thường nó yêu cầu đối tượng tồn tại, loại bỏ các thành phần dư thừa, xử lý symbolic link theo mặc định và trả về đường dẫn tuyệt đối. Có thể truyền `LinkOption.NOFOLLOW_LINKS` nếu muốn provider không đi theo symbolic link trong quá trình phân giải.

```java
Path real = Path.of("data", "records.txt").toRealPath();
```

Phương thức này có thể ném `IOException` nếu đường dẫn không tồn tại, không đủ quyền hoặc không thể phân giải. Nó hữu ích để kiểm tra và ghi nhận vị trí thật của tệp hiện có, nhưng không loại bỏ hoàn toàn race condition: filesystem vẫn có thể thay đổi sau khi gọi.

### So sánh và phân tích thành phần

Một số phương thức hữu ích:

- `getFileName()` lấy thành phần tên cuối.
- `getParent()` lấy đường dẫn cha nếu có.
- `getRoot()` lấy root của đường dẫn tuyệt đối nếu có.
- `getNameCount()` và `getName(index)` truy cập các thành phần.
- `startsWith()` và `endsWith()` so sánh theo quy tắc của provider.
- `relativize()` tạo đường dẫn tương đối từ một đường dẫn gốc đến đường dẫn khác tương thích.

```java
Path file = Path.of("data", "customers", "customer-1001.dat");

System.out.println(file.getFileName()); // customer-1001.dat
System.out.println(file.getParent());   // data/customers
System.out.println(file.getNameCount());
```

Không giả định mọi filesystem đều phân biệt chữ hoa/chữ thường hoặc xử lý Unicode giống nhau. Cách so sánh và chuẩn hóa tên có thể phụ thuộc provider và hệ điều hành.

### URI và đường dẫn

`Path.toUri()` tạo URI đại diện đường dẫn. `Paths.get(uri)` hoặc `FileSystems.getFileSystem(uri)` có thể được dùng khi đã có provider phù hợp. URI hữu ích khi tích hợp với API Java khác, nhưng URI và chuỗi đường dẫn không thể thay thế tùy tiện cho nhau: URI có quy tắc escape và cấu trúc riêng.

## 4. `Files`: thao tác trên tệp và thư mục

`Files` là lớp tiện ích gồm các phương thức tĩnh. Hầu hết phương thức nhận `Path` và ủy quyền thao tác cho filesystem provider của đường dẫn đó.

### Kiểm tra trạng thái

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

boolean exists = Files.exists(path);
boolean regularFile = Files.isRegularFile(path);
boolean directory = Files.isDirectory(path);
boolean readable = Files.isReadable(path);
```

Các phương thức kiểm tra này thuận tiện cho hiển thị hoặc quyết định sơ bộ, nhưng kết quả chỉ phản ánh trạng thái quan sát tại thời điểm gọi. `Files.exists` có thể trả về `false` nếu không xác định được trạng thái, ví dụ do lỗi quyền truy cập. Tệp có thể bị xóa hoặc thay đổi ngay sau khi kiểm tra. Khi thực hiện thao tác chính, hãy gọi trực tiếp phương thức tương ứng và xử lý ngoại lệ.

Nếu cần kiểm tra symbolic link, dùng `Files.isSymbolicLink(path)`. Một số phương thức kiểm tra thuộc tính nhận `LinkOption.NOFOLLOW_LINKS` để yêu cầu không đi theo link.

### Tạo tệp và thư mục

```java
Path directory = Path.of("data", "customers");
Files.createDirectories(directory);

Path file = directory.resolve("customer-1001.dat");
Files.createFile(file);
```

`createDirectories` tạo cả các thư mục cha còn thiếu và không báo lỗi chỉ vì thư mục đã tồn tại (nếu đối tượng hiện có là thư mục phù hợp). `createDirectory` chỉ tạo một thư mục tại vị trí được chỉ định và thất bại nếu thư mục đã tồn tại. `createFile` tạo tệp mới và thất bại nếu tên đã tồn tại; việc tạo mới được thực hiện theo thao tác filesystem để tránh kiểu kiểm tra trước rồi tạo sau.

Khi cần tệp tạm, dùng `Files.createTempFile` hoặc `Files.createTempDirectory`. Nên đặt thư mục tạm trong cùng filesystem với đích nếu dự định dùng atomic move sau đó.

### Đọc và ghi văn bản

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "message.txt");

Files.writeString(path, "Xin chào\n", StandardCharsets.UTF_8);
String content = Files.readString(path, StandardCharsets.UTF_8);
```

`readString` và `writeString` phù hợp với tệp văn bản nhỏ hoặc vừa. Các phương thức tiện ích này đọc/ghi toàn bộ nội dung theo hợp đồng của chúng; không nên dùng cho tệp rất lớn nếu không muốn giữ toàn bộ nội dung trong bộ nhớ. Luôn chỉ rõ charset để tránh phụ thuộc charset mặc định của môi trường.

### Đọc và ghi theo luồng

Với dữ liệu lớn hoặc xử lý từng bản ghi, dùng stream/reader/writer và đóng tài nguyên bằng `try-with-resources`:

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`process` là phương thức nghiệp vụ do ứng dụng định nghĩa. Đối với dữ liệu nhị phân, dùng `Files.newInputStream` hoặc `Files.newOutputStream`. Các stream trả về cần được đóng; nếu không, ứng dụng có thể giữ handle và làm cạn tài nguyên hệ điều hành hoặc cản trở thao tác đổi tên/xóa trên một số nền tảng.

### Copy, move và delete

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path source = Path.of("data", "records.txt");
Path backup = Path.of("backup", "records.txt");
Files.createDirectories(backup.getParent());
Files.copy(source, backup, StandardCopyOption.REPLACE_EXISTING);

Path archived = Path.of("data", "records-previous.txt");
Files.move(source, archived, StandardCopyOption.REPLACE_EXISTING);
```

`Files.copy` có thể nhận các tùy chọn như `REPLACE_EXISTING` và `COPY_ATTRIBUTES`. Việc sao chép thuộc tính phụ thuộc provider; không giả định mọi thuộc tính đều được sao chép chính xác.

`Files.move` hỗ trợ đổi tên hoặc di chuyển. `ATOMIC_MOVE` yêu cầu thao tác nguyên tử nếu provider hỗ trợ; nếu không, có thể ném `AtomicMoveNotSupportedException`. Khi dùng atomic move và đích đã tồn tại, hành vi thay thế phụ thuộc implementation; `REPLACE_EXISTING` không tạo một bảo đảm di động rằng mọi provider đều thay thế tệp cũ. Nếu nguyên tử là yêu cầu bắt buộc, hãy xem lỗi không hỗ trợ atomic move là lỗi cần xử lý, không tự động fallback mà không đánh giá rủi ro.

`Files.delete` thất bại nếu đường dẫn không tồn tại hoặc không thể xóa. `Files.deleteIfExists` trả về `false` nếu không có đối tượng để xóa và `true` nếu xóa thành công. Cả hai vẫn có thể ném ngoại lệ khi quyền, loại đối tượng hoặc trạng thái filesystem không cho phép.

`Files.createDirectories` phù hợp khi chuẩn bị root lưu trữ vì nó tạo cả các thư mục cha còn thiếu. Nếu đường dẫn đã tồn tại nhưng là một tệp thường, thao tác sẽ thất bại; hãy không coi lời gọi này là bảo đảm rằng mọi đối tượng hiện có đều là thư mục hợp lệ.

## 5. `FileSystem`: hệ thống tệp và provider

`FileSystem` đại diện cho một hệ thống tệp đang được truy cập. Nó cung cấp:

- `getPath(...)` để tạo `Path` thuộc filesystem đó.
- `getRootDirectories()` để liệt kê các thư mục gốc.
- `getFileStores()` để xem các file store mà filesystem cung cấp.
- `getPathMatcher(...)` để tạo bộ so khớp đường dẫn theo glob hoặc regex.
- `supportedFileAttributeViews()` để xem các nhóm thuộc tính được hỗ trợ.
- `provider()` để truy cập `FileSystemProvider` đã tạo filesystem.

### Filesystem mặc định

Phần lớn ứng dụng dùng filesystem mặc định của JVM:

```java
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;

FileSystem defaultFs = FileSystems.getDefault();
Path data = defaultFs.getPath("data", "records.txt");
```

`Path.of(...)` cũng tạo đường dẫn từ filesystem mặc định. `FileSystems.getDefault()` hữu ích khi cần xem root, file store hoặc attribute view.

### FileSystemProvider

`FileSystemProvider` là lớp trừu tượng phía dưới thực hiện thao tác cho một loại filesystem. Provider mặc định thường làm việc với filesystem của hệ điều hành. Provider khác có thể cung cấp ZIP/JAR filesystem hoặc filesystem tùy biến.

Điều này giải thích vì sao `Files` không tự cài đặt từng thao tác riêng cho Windows, Linux hay ZIP: nó nhận `Path`, lấy provider của đường dẫn và ủy quyền thao tác. Do đó, một số khả năng, thuộc tính và giới hạn phụ thuộc provider.

### Làm việc với ZIP filesystem

JDK có provider ZIP filesystem trong module `jdk.zipfs` ở các bản phân phối hỗ trợ module này. Có thể mở một tệp ZIP như một `FileSystem`, sau đó dùng cùng `Path` và `Files` để truy cập nội dung bên trong:

```java
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

Path zip = Path.of("data", "archive.zip").toAbsolutePath();
URI zipUri = URI.create("jar:" + zip.toUri());

try (FileSystem zipFs = FileSystems.newFileSystem(zipUri, Map.of())) {
    Path entry = zipFs.getPath("/reports/summary.txt");
    if (Files.exists(entry)) {
        String text = Files.readString(entry);
        System.out.println(text);
    }
}
```

Đoạn mã giả định ZIP đã tồn tại và có provider ZIP filesystem trên runtime. `FileSystem` được đóng khi thoát khối `try`; sau khi đóng, không tiếp tục dùng các `Path` thuộc filesystem đó. `Files.readString(entry)` ở đây dùng charset UTF-8 mặc định của overload Java 11; nếu nội dung có charset xác định, hãy dùng overload nhận `Charset`.

Không phải mọi `Path` đều thuộc cùng một filesystem. Không ghép hoặc so sánh tùy tiện một `Path` của default filesystem với một `Path` của ZIP filesystem. Tạo đường dẫn con từ chính `FileSystem` sở hữu nó, như `zipFs.getPath(...)`.

## 6. Thuộc tính, file store và loại đối tượng

`Files` cung cấp các phương thức đọc thuộc tính cơ bản như `size`, `getLastModifiedTime`, `isDirectory` và `readAttributes`. `FileSystem` cho biết nhóm attribute view mà provider hỗ trợ; một số thuộc tính đặc thù chỉ có trên một số hệ điều hành hoặc filesystem.

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path path = Path.of("data", "records.txt");
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

System.out.println("Regular file: " + attrs.isRegularFile());
System.out.println("Directory: " + attrs.isDirectory());
System.out.println("Symbolic link: " + attrs.isSymbolicLink());
System.out.println("Bytes: " + attrs.size());
System.out.println("Modified: " + attrs.lastModifiedTime());
```

`NOFOLLOW_LINKS` yêu cầu đọc thuộc tính của symbolic link thay vì đối tượng đích nếu chính đường dẫn là link. Nếu bỏ tùy chọn này, provider thường đi theo link. Hãy chọn rõ hành vi phù hợp với logic và mô hình bảo mật của ứng dụng.

`Files.getFileStore(path)` trả về `FileStore` chứa đường dẫn. Có thể truy vấn tên, loại, dung lượng còn trống và các thuộc tính hỗ trợ:

```java
var store = Files.getFileStore(path);
System.out.println("Store: " + store.name());
System.out.println("Type: " + store.type());
System.out.println("Usable bytes: " + store.getUsableSpace());
```

Dung lượng còn trống chỉ là ảnh chụp tại thời điểm truy vấn; tiến trình khác có thể tiêu thụ dung lượng ngay sau đó. Không dùng phép kiểm tra dung lượng làm bảo đảm rằng lần ghi kế tiếp chắc chắn thành công.

## 7. Duyệt thư mục với `Files`

`Files.list`, `Files.walk` và `Files.find` trả về `Stream` cần đóng. Dùng `try-with-resources` để giải phóng tài nguyên duyệt thư mục:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path root = Path.of("data");

try (var paths = Files.list(root)) {
    paths.forEach(System.out::println);
}

try (var paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(System.out::println);
}
```

`Files.list` chỉ duyệt một cấp con; `Files.walk` duyệt cây thư mục theo độ sâu mặc định. Các phương thức duyệt không theo symbolic link mặc định; nếu bật tùy chọn theo link, cần cẩn thận với vòng lặp và đường dẫn dẫn ra ngoài root.

Với cây thư mục lớn, tránh thu thập tất cả đường dẫn vào một danh sách nếu không cần. Xử lý từng phần tử trong stream giúp giảm bộ nhớ. Nếu cần xử lý lỗi theo từng tệp, `FileVisitor` và `Files.walkFileTree` cho phép quyết định tiếp tục, bỏ qua hoặc dừng khi gặp lỗi.

## 8. Xử lý ngoại lệ và thiết kế API lưu trữ

NIO.2 sử dụng ngoại lệ có kiểu để mô tả nhiều tình huống I/O. Một số ngoại lệ thường gặp:

| Ngoại lệ | Tình huống thường gặp |
|---|---|
| `NoSuchFileException` | Đường dẫn hoặc một thành phần cần thiết không tồn tại. |
| `FileAlreadyExistsException` | Tạo mới hoặc di chuyển đến đích đã tồn tại trong trường hợp không cho phép thay thế. |
| `AccessDeniedException` | Thiếu quyền hoặc thao tác bị hệ thống/provider từ chối. |
| `DirectoryNotEmptyException` | Xóa thư mục vẫn còn nội dung. |
| `AtomicMoveNotSupportedException` | Provider không hỗ trợ yêu cầu atomic move. |
| `FileSystemException` | Lỗi filesystem có thông tin đường dẫn, file khác hoặc lý do cụ thể. |
| `IOException` | Lớp cha cho nhiều lỗi I/O. |

Không bắt mọi ngoại lệ rồi bỏ qua. Lớp lưu trữ nên cung cấp thông tin đủ để tầng gọi quyết định retry, báo lỗi nghiệp vụ, phục hồi backup hoặc dừng thao tác. Nếu chuyển ngoại lệ sang một ngoại lệ miền dữ liệu, hãy giữ nguyên nguyên nhân bằng constructor có `cause`.

Ví dụ một phương thức đọc cấu hình dữ liệu:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String readRecord(Path dataRoot, String recordName) throws IOException {
    Path fileName = Path.of(recordName);
    if (recordName.isBlank() || fileName.isAbsolute() || fileName.getRoot() != null
            || fileName.getNameCount() != 1
            || recordName.equals(".") || recordName.equals("..")) {
        throw new IllegalArgumentException("Tên bản ghi không hợp lệ");
    }

    Path record = dataRoot.resolve(fileName);
    return Files.readString(record, StandardCharsets.UTF_8);
}
```

Ví dụ trên giới hạn tên đầu vào ở một thành phần đường dẫn, phù hợp khi quy ước `recordName` chỉ là tên tệp. Trong hệ thống thực tế, cần xác định rõ quy tắc cho ký tự đặc biệt, symbolic link và quyền truy cập. Nếu phải bảo vệ một thư mục gốc trước tác nhân không tin cậy, kiểm tra chuỗi hoặc `normalize()` đơn thuần chưa đủ; cần xử lý symbolic link và race condition theo mô hình triển khai.

## 9. Chọn API nào trong tình huống nào?

| Nhu cầu | API nên dùng | Lý do |
|---|---|---|
| Tích hợp thư viện cũ nhận `File` | `File` ở ranh giới tích hợp, chuyển qua `toPath()` | Giữ tương thích với API legacy. |
| Xây dựng đường dẫn từ cấu hình | `Path.of`, `resolve`, `normalize` | Tách thao tác đường dẫn khỏi I/O. |
| Đọc/ghi văn bản nhỏ | `Files.readString`, `Files.writeString` | Ngắn gọn, chỉ rõ charset. |
| Đọc/ghi dữ liệu lớn | `Files.newInputStream`, `newOutputStream`, reader/writer hoặc `FileChannel` | Xử lý theo luồng, kiểm soát tài nguyên. |
| Tạo thư mục dữ liệu | `Files.createDirectories` | Tạo cả các thư mục cha còn thiếu. |
| Copy, move, delete | `Files.copy`, `Files.move`, `Files.deleteIfExists` | Ngoại lệ và tùy chọn rõ ràng. |
| Đọc metadata | `Files.readAttributes`, `getFileStore` | Truy vấn thuộc tính có kiểu và khả năng provider. |
| Duyệt cây thư mục | `Files.walk` hoặc `walkFileTree` | Hỗ trợ xử lý đệ quy và lỗi duyệt. |
| Làm việc với ZIP hoặc filesystem tùy biến | `FileSystem`, `FileSystems`, provider tương ứng | Dùng chung mô hình `Path`/`Files` trên filesystem khác. |

Một lớp truy cập dữ liệu bền vững thường nhận một `Path` root từ cấu hình, tạo các đường dẫn con bằng `resolve`, thực hiện I/O qua `Files` hoặc `FileChannel`, và không để tầng nghiệp vụ tự nối chuỗi đường dẫn. Cách tổ chức này giúp kiểm thử bằng thư mục tạm và thay đổi vị trí lưu trữ mà không sửa logic nghiệp vụ.

## 10. Những nhầm lẫn thường gặp

### Cho rằng `File` là tệp đang mở

`File` chỉ biểu diễn tên đường dẫn. Tài nguyên mở được quản lý bởi stream hoặc channel. Phải đóng stream/channel để giải phóng handle.

### Cho rằng `Path` đã tồn tại

Tạo `Path` không truy cập filesystem. Chỉ thao tác như `Files.exists`, `readAttributes`, `newInputStream` hoặc `createFile` mới kiểm tra hoặc thay đổi trạng thái thật.

### Dùng `normalize()` để xác minh đường dẫn an toàn

`normalize()` chỉ xử lý cú pháp. Nó không giải quyết symbolic link hoặc thay đổi đồng thời. Cần kiểm tra ranh giới filesystem theo mô hình bảo mật phù hợp.

### Dùng `exists()` rồi mới mở tệp như một bảo đảm

Trạng thái có thể thay đổi giữa hai lời gọi. Hãy thực hiện thao tác thật và xử lý ngoại lệ của thao tác đó.

### Quên đóng stream trả về từ `Files`

Các phương thức như `Files.list` và `Files.walk` trả về stream giữ tài nguyên duyệt. Luôn dùng `try-with-resources`; stream đọc/ghi cũng cần đóng tương tự.

### Cho rằng mọi `Path` đều tương thích

`Path` thuộc một filesystem cụ thể. Không trộn đường dẫn của default filesystem với đường dẫn ZIP filesystem hoặc provider khác trong một phép ghép/di chuyển tùy tiện.

### Coi atomic move là bảo đảm có ở mọi nơi

`ATOMIC_MOVE` phụ thuộc provider và filesystem. Nếu yêu cầu nguyên tử quan trọng, cần kiểm tra hỗ trợ và xác định hành vi khi không được hỗ trợ.

## 11. Quy trình thực hành đề xuất

Khi xây dựng một lớp lưu trữ tệp mới, có thể tiến hành theo thứ tự:

1. Xác định `FileSystem` cần dùng; thông thường là filesystem mặc định.
2. Đọc thư mục root từ cấu hình và tạo `Path` tuyệt đối theo quy ước của ứng dụng.
3. Tạo các đường dẫn con bằng `resolve`, giới hạn tên đầu vào theo quy tắc nghiệp vụ.
4. Dùng `Files.createDirectories` để chuẩn bị thư mục nếu cần.
5. Chọn API I/O theo loại dữ liệu: văn bản, nhị phân, dữ liệu lớn hoặc truy cập ngẫu nhiên.
6. Dùng `try-with-resources` cho stream, channel và filesystem có vòng đời riêng.
7. Xử lý ngoại lệ có kiểu và ghi log đường dẫn tương đối cùng nguyên nhân.
8. Kiểm tra metadata, định dạng và tính toàn vẹn theo yêu cầu lưu trữ.
9. Kiểm thử với tệp thiếu, thư mục, symbolic link, thiếu quyền, dữ liệu lớn và lỗi I/O.

## Bài tập thực hành

Viết một lớp `FileRecordStore` nhận `Path dataRoot` trong constructor. Lớp có các phương thức tạo thư mục, ghi một bản ghi UTF-8, đọc bản ghi, liệt kê tên bản ghi và xóa bản ghi. Dùng `Path.resolve` để tạo đường dẫn và `Files` cho thao tác I/O. Giới hạn đầu vào để mỗi bản ghi chỉ là một tên tệp đơn giản.

Tiếp theo, viết một adapter nhỏ cho thư viện cũ nhận `java.io.File`; adapter chuyển từ `Path` sang `File` tại ranh giới tích hợp. Thử thay `dataRoot` bằng thư mục tạm trong kiểm thử để xác minh lớp lưu trữ không phụ thuộc thư mục làm việc của tiến trình.

Cuối cùng, mở một ZIP filesystem, đọc một entry bằng `Path` và `Files`, sau đó đóng filesystem. Thử dùng lại `Path` sau khi đóng để quan sát vòng đời tài nguyên. Ghi lại khác biệt giữa `File`, `Path`, `Files` và `FileSystem` trong từng thao tác.
