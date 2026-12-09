# Xử lý liên kết tượng trưng khi truy cập dữ liệu

Một đường dẫn như `data/users/42.json` trông giống một địa chỉ cố định trong cây thư mục. Nhưng một thành phần của đường dẫn có thể là liên kết tượng trưng (symbolic link) trỏ sang nơi khác. Vì vậy, đường dẫn mà ứng dụng nhìn thấy và tệp thực sự được mở có thể không nằm cùng vị trí.

Trong ứng dụng Java lưu dữ liệu bền vững, điều này ảnh hưởng đến quyền truy cập, phạm vi thư mục dữ liệu, backup, thao tác đổi tên nguyên tử và an toàn khi nhận tên tệp từ bên ngoài. Muốn xử lý đúng, cần hiểu cách hệ điều hành phân giải liên kết, chọn chính sách rõ ràng cho từng loại dữ liệu và kiểm tra đường dẫn tại đúng thời điểm truy cập.

## 1. Liên kết tượng trưng là gì?

**Liên kết tượng trưng (symbolic link hoặc symlink)** là một mục trong hệ thống tệp chứa đường dẫn đích. Khi chương trình truy cập symlink theo cách thông thường, hệ điều hành tiếp tục phân giải đường dẫn đích của liên kết.

Ví dụ trên Linux:

```text
/srv/app/
  data/
    current -> /srv/app/releases/data-2026/
  releases/
    data-2026/
      users/
        42.json
```

Khi ứng dụng mở `/srv/app/data/current/users/42.json`, hệ điều hành đi qua liên kết `current` rồi truy cập tệp trong `releases/data-2026`. Đường dẫn bắt đầu bằng `/srv/app/data` nhưng đối tượng được mở nằm ở nhánh `releases`.

Đích của symlink có thể là đường dẫn tuyệt đối hoặc tương đối. Nếu đích là `../releases/data-2026`, đường dẫn tương đối được diễn giải từ thư mục chứa chính symlink, không phải từ thư mục làm việc hiện tại của ứng dụng.

### Symlink khác hard link như thế nào?

| Đặc điểm | Symbolic link | Hard link |
|---|---|---|
| Nội dung mục liên kết | Lưu đường dẫn tới đích | Là một tên khác trỏ tới cùng đối tượng tệp |
| Có thể trỏ qua hệ thống tệp khác | Có, vì đích là đường dẫn | Thông thường không |
| Có thể trỏ tới thư mục | Có, tùy hệ điều hành và quyền | Thường không cho người dùng thông thường tạo hard link tới thư mục |
| Đích bị xóa | Liên kết trở thành dangling link | Dữ liệu vẫn tồn tại khi còn hard link khác |
| Khi đổi tên đích | Symlink có thể không còn trỏ đúng nơi | Hard link còn lại vẫn tham chiếu cùng đối tượng dữ liệu |

Hard link không thực hiện chuyển hướng đường dẫn theo cách symlink làm. Một hard link là một tên bổ sung cho cùng đối tượng tệp; xóa một tên không nhất thiết xóa nội dung nếu còn tên khác. Java NIO không cung cấp một API portable để suy ra toàn bộ quan hệ hard link trên mọi hệ thống tệp.

Trên Windows còn có junction và các dạng reparse point. Chúng có thể làm thay đổi cách phân giải đường dẫn dù không phải lúc nào cũng được biểu diễn như symlink thông thường. Khi ứng dụng chạy trên nhiều nền tảng, cần kiểm thử với đúng loại liên kết và provider được sử dụng.

## 2. Các trạng thái liên kết cần nhận biết

Không phải liên kết nào cũng trỏ tới một đích có thể truy cập:

- **Liên kết hợp lệ:** đích tồn tại và tiến trình có quyền truy cập.
- **Liên kết treo (dangling link):** mục symlink tồn tại nhưng đích không tồn tại hoặc không thể phân giải.
- **Vòng lặp liên kết (link loop):** một chuỗi liên kết cuối cùng quay lại chính nó, trực tiếp hoặc gián tiếp.
- **Liên kết ra ngoài thư mục dữ liệu:** đích nằm ngoài vùng mà ứng dụng dự định quản lý.
- **Liên kết qua mount hoặc volume khác:** đích nằm ở một file store khác, dù chuỗi đường dẫn có vẻ thuộc cùng cây thư mục.

Ví dụ:

```text
data/
  active -> records/current.json       # liên kết có thể hợp lệ
  missing -> records/not-created.json  # dangling nếu đích chưa tồn tại
  loop-a -> loop-b
  loop-b -> loop-a                      # vòng lặp
  external -> /var/private              # trỏ ra ngoài data/
```

Khi gặp vòng lặp, thao tác theo liên kết có thể thất bại với `FileSystemLoopException` hoặc một lỗi I/O khác tùy thao tác và provider. Với dangling link, `Files.exists(path)` theo mặc định có thể trả về `false` vì nó kiểm tra đích sau khi theo liên kết. Muốn kiểm tra chính mục liên kết, cần dùng `LinkOption.NOFOLLOW_LINKS`.

## 3. Java NIO xử lý symlink như thế nào?

Các API trong `java.nio.file` thường theo symlink khi thao tác trên đường dẫn, trừ khi API hoặc tùy chọn được gọi yêu cầu không theo liên kết. Một số API quan trọng:

| API | Hành vi liên quan đến symlink |
|---|---|
| `Files.isSymbolicLink(path)` | Kiểm tra chính mục cuối của đường dẫn có phải symlink không |
| `Files.readSymbolicLink(path)` | Đọc đường dẫn đích được lưu trong symlink, không mở nội dung của đích |
| `Files.exists(path)` | Mặc định kiểm tra đích sau khi theo symlink |
| `Files.exists(path, NOFOLLOW_LINKS)` | Kiểm tra mục đường dẫn mà không theo symlink cuối |
| `Files.readAttributes(path, ..., NOFOLLOW_LINKS)` | Đọc metadata của chính symlink cuối thay vì metadata đích |
| `path.toRealPath()` | Trả về đường dẫn thực và mặc định phân giải symlink |
| `path.toRealPath(NOFOLLOW_LINKS)` | Không theo symlink khi phân giải đường dẫn |

Ví dụ kiểm tra một mục:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectEntry(Path entry) throws IOException {
    if (Files.isSymbolicLink(entry)) {
        Path target = Files.readSymbolicLink(entry);
        System.out.println("Symbolic link: " + entry);
        System.out.println("Stored target: " + target);
    }

    boolean entryExists = Files.exists(entry, LinkOption.NOFOLLOW_LINKS);
    boolean targetExists = Files.exists(entry);
    System.out.println("Entry exists: " + entryExists);
    System.out.println("Target exists: " + targetExists);

    if (entryExists) {
        BasicFileAttributes attrs = Files.readAttributes(
            entry,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );
        System.out.println("Is link: " + attrs.isSymbolicLink());
        System.out.println("Is regular file: " + attrs.isRegularFile());
        System.out.println("Is directory: " + attrs.isDirectory());
    }
}
```

Khi `entry` là dangling link, `entryExists` có thể là `true` trong khi `targetExists` là `false`. Đây là khác biệt quan trọng khi dọn tệp tạm hoặc kiểm tra thư mục dữ liệu: mục liên kết vẫn tồn tại và cần được xử lý theo chính sách, dù đích không tồn tại.

### `normalize`, `toAbsolutePath` và `toRealPath`

Ba thao tác này giải quyết các vấn đề khác nhau:

- `normalize()` loại bỏ các thành phần đường dẫn dư thừa như `.` và xử lý `..` theo cú pháp. Nó không truy cập hệ thống tệp và không phát hiện symlink.
- `toAbsolutePath()` tạo đường dẫn tuyệt đối dựa trên thư mục làm việc hiện tại nếu đường dẫn ban đầu là tương đối. Nó không tự phân giải symlink.
- `toRealPath()` yêu cầu đường dẫn có thể phân giải và mặc định theo symlink để trả về đường dẫn thực tại thời điểm gọi.

Ví dụ, nếu `data/current` là symlink trỏ tới `/srv/releases/r7`, thì:

```java
Path p = Path.of("data", "current", "users", "42.json");
System.out.println(p.normalize());
System.out.println(p.toAbsolutePath());
System.out.println(p.toRealPath());
```

Ba kết quả có thể khác nhau: đường dẫn cú pháp, đường dẫn tuyệt đối và đường dẫn sau khi phân giải liên kết. `toRealPath()` có thể ném `NoSuchFileException`, `AccessDeniedException` hoặc `FileSystemLoopException` nếu đường dẫn không thể phân giải.

## 4. Chọn chính sách xử lý liên kết

Không có một chính sách symlink phù hợp với mọi ứng dụng. Hãy quyết định dựa trên vai trò của thư mục và mức độ tin cậy của người có thể thay đổi nó.

| Chính sách | Hành vi | Trường hợp có thể dùng |
|---|---|---|
| Theo mọi liên kết | Cho phép đường dẫn chuyển tới đích của symlink | Công cụ quản trị hoặc trình duyệt cây thư mục cần hiển thị nội dung được liên kết |
| Từ chối symlink cuối | Chỉ mở mục cuối nếu nó không phải symlink | Tệp dữ liệu do ứng dụng tạo trong thư mục được kiểm soát |
| Chỉ cho phép đích nằm trong root tin cậy | Theo liên kết nhưng xác minh đường dẫn thực vẫn nằm trong vùng dữ liệu | Kho tệp nhiều người dùng cần ngăn truy cập ra ngoài thư mục riêng |
| Không theo liên kết khi duyệt | Xử lý mục symlink như một mục riêng và không đi vào đích | Dọn dẹp, kiểm kê hoặc backup cần tránh đi theo các nhánh ngoài dự kiến |
| Chỉ cho phép danh sách đích cụ thể | Kiểm tra đích theo allowlist hoặc cấu hình đã xác thực | Hệ thống có một số alias dữ liệu được quản trị rõ ràng |

Hãy áp dụng chính sách nhất quán cho đọc, ghi, xóa, di chuyển và backup. Ví dụ, nếu thao tác đọc từ chối symlink nhưng thao tác xóa lại theo symlink, ứng dụng có thể xóa nhầm dữ liệu bên ngoài vùng quản lý.

## 5. Ngăn đường dẫn thoát khỏi thư mục dữ liệu

Khi người dùng hoặc request bên ngoài cung cấp tên tệp, cần chống cả path traversal bằng `..` lẫn chuyển hướng thông qua symlink.

Giả sử thư mục dữ liệu tin cậy là `/srv/app/data`. Người dùng yêu cầu đọc `users/42.json`. Nếu đầu vào là `../../etc/passwd`, đường dẫn sau khi ghép có thể thoát khỏi root. Nếu `data/users` là symlink trỏ tới `/var/private`, ngay cả đầu vào không chứa `..` cũng có thể dẫn ra ngoài.

### Kiểm tra đường dẫn đã tồn tại

Một cách kiểm tra ở mức đường dẫn là:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveExistingInsideRoot(Path configuredRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute()) {
        throw new SecurityException("Absolute paths are not allowed");
    }

    Path root = configuredRoot.toRealPath();
    Path lexicalCandidate = root.resolve(supplied).normalize();

    // Chặn thoát root bằng thành phần .. theo cú pháp đường dẫn.
    if (!lexicalCandidate.startsWith(root)) {
        throw new SecurityException("Path escapes the data directory");
    }

    // Theo symlink rồi kiểm tra vị trí thực của đối tượng.
    Path realCandidate = lexicalCandidate.toRealPath();
    if (!realCandidate.startsWith(root)) {
        throw new SecurityException("Resolved path escapes the data directory");
    }

    return realCandidate;
}
```

`Path.startsWith` so sánh theo thành phần đường dẫn, không phải so khớp chuỗi tiền tố. Vì vậy, root `/srv/app/data` không bị nhầm với `/srv/app/data-old`. Kiểm tra đầu tiên chặn traversal về mặt cú pháp; kiểm tra thứ hai phát hiện symlink dẫn ra ngoài tại thời điểm gọi `toRealPath()`.

Đoạn mã này phù hợp để minh họa việc xác thực đường dẫn đã tồn tại. Nó không tự tạo ra bảo đảm chống thay đổi đồng thời giữa lúc kiểm tra và lúc mở tệp. Nếu một bên không tin cậy có thể thay symlink hoặc thư mục trong lúc ứng dụng chạy, đường dẫn có thể bị chuyển hướng sau khi kiểm tra.

### Tạo tệp mới trong thư mục tin cậy

Khi tạo tệp mới, đích chưa tồn tại nên không thể gọi `toRealPath()` trên chính tệp đó. Có thể xác thực thư mục cha trước, sau đó tạo tệp bằng `CREATE_NEW` để thao tác kiểm tra và tạo mục cuối diễn ra như một thao tác duy nhất theo provider:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path createNewInsideRoot(Path configuredRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute() || supplied.getFileName() == null) {
        throw new SecurityException("A relative file path is required");
    }

    Path root = configuredRoot.toRealPath();
    Path candidate = root.resolve(supplied).normalize();
    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path escapes the data directory");
    }

    Path parent = candidate.getParent();
    if (parent == null) {
        throw new SecurityException("A parent directory is required");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new SecurityException("Parent directory escapes the data directory");
    }

    Path destination = realParent.resolve(candidate.getFileName());
    // CREATE_NEW thất bại nếu mục cuối đã tồn tại, kể cả khi đó là symlink.
    try (var channel = Files.newByteChannel(
            destination,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE,
            LinkOption.NOFOLLOW_LINKS)) {
        // Ghi nội dung qua channel sau khi đã tạo thành công.
    }
    return destination;
}
```

`CREATE_NEW` yêu cầu tạo mục mới và thất bại nếu mục cuối đã tồn tại; điều này tránh mở một symlink cuối đã có để ghi vào đích của nó. `NOFOLLOW_LINKS` yêu cầu provider không theo symlink cuối khi mở. Hỗ trợ tùy chọn này phụ thuộc provider; nếu không hỗ trợ, có thể nhận `UnsupportedOperationException`.

Ví dụ trên vẫn có giới hạn quan trọng: thư mục cha có thể bị thay thế hoặc chuyển hướng sau khi `toRealPath()` kiểm tra và trước khi mở tệp. Vì thế, nó không phải giải pháp đầy đủ cho môi trường mà kẻ tấn công có thể đồng thời sửa cây thư mục. Phần tiếp theo trình bày cách giảm rủi ro race condition.

## 6. Hiểu giới hạn TOCTOU

**TOCTOU (time-of-check to time-of-use)** là lỗi xảy ra khi trạng thái tài nguyên thay đổi giữa lúc chương trình kiểm tra và lúc sử dụng tài nguyên.

Ví dụ:

1. Ứng dụng xác minh `data/users` là thư mục nằm trong root tin cậy.
2. Một tiến trình khác xóa thư mục đó và tạo symlink `data/users -> /var/private`.
3. Ứng dụng mở `data/users/42.json` theo đường dẫn cũ.
4. Hệ điều hành phân giải symlink mới và mở tệp bên ngoài root.

Vì vậy, chuỗi thao tác `normalize()`, kiểm tra `startsWith()`, `toRealPath()` rồi gọi `Files.newInputStream()` không tạo ra một giao dịch nguyên tử. Các bước kiểm tra đường dẫn rất hữu ích để chặn lỗi đầu vào và cấu hình sai, nhưng không đủ nếu thư mục có thể bị thay đổi đồng thời bởi một tác nhân không tin cậy.

### `NOFOLLOW_LINKS` bảo vệ được gì?

`LinkOption.NOFOLLOW_LINKS` yêu cầu một số API không theo symlink ở thành phần cuối của đường dẫn. Nó hữu ích khi kiểm tra mục cuối, đọc thuộc tính của chính liên kết hoặc mở một tệp mới mà không đi theo symlink cuối.

Tuy nhiên, tùy chọn này không có nghĩa là mọi thành phần thư mục cha trong đường dẫn đều được mở mà không theo liên kết. Ví dụ `root/a/b/file.txt`, nếu `a` là symlink, việc chỉ dùng `NOFOLLOW_LINKS` cho `file.txt` không tự ngăn hệ điều hành đi qua `a`.

### `SecureDirectoryStream`

Java NIO có `SecureDirectoryStream`, cho phép thao tác tương đối với một thư mục đã mở. Khi provider hỗ trợ, ứng dụng có thể mở thư mục, tiếp tục mở thư mục con với `NOFOLLOW_LINKS`, rồi thao tác trên tên tương đối bên trong handle đó. Cách này giảm nguy cơ đường dẫn bị thay đổi giữa kiểm tra và sử dụng vì các thao tác được neo vào thư mục đã mở thay vì phân giải lại toàn bộ đường dẫn từ root.

Không phải provider nào cũng cung cấp `SecureDirectoryStream`. Ứng dụng có thể kiểm tra kiểu của `DirectoryStream` trả về từ `Files.newDirectoryStream`. Nếu không có hỗ trợ, cần chọn biện pháp phù hợp với mô hình đe dọa: giới hạn quyền sửa thư mục, chạy tiến trình với quyền tối thiểu, đặt dữ liệu trong thư mục do tài khoản ứng dụng sở hữu, hoặc dùng API đặc thù nền tảng khi yêu cầu bảo mật cao. Không nên tuyên bố an toàn chống TOCTOU chỉ dựa trên kiểm tra đường dẫn dạng chuỗi.

## 7. Duyệt cây thư mục, backup và xóa dữ liệu

Các thao tác đệ quy cần chính sách liên kết rõ ràng. `Files.walk(root)` mặc định không theo symlink thư mục. Nếu thêm `FileVisitOption.FOLLOW_LINKS`, quá trình duyệt có thể đi sang cây khác hoặc gặp vòng lặp.

Ví dụ duyệt mà không theo symlink:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static void listEntries(Path root) throws IOException {
    try (var paths = Files.walk(root)) {
        paths.forEach(path -> {
            if (Files.isSymbolicLink(path)) {
                System.out.println("LINK: " + path);
            } else if (Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS)) {
                System.out.println("DIR:  " + path);
            } else {
                System.out.println("FILE: " + path);
            }
        });
    }
}
```

Khi backup, cần quyết định muốn sao chép liên kết như một mục riêng hay sao chép nội dung tại đích. Hai lựa chọn có ý nghĩa khác nhau:

- Sao chép chính symlink giữ lại đường dẫn đích được lưu trong liên kết. Khi restore sang môi trường khác, đích có thể không tồn tại hoặc có thể trỏ tới vị trí không mong muốn.
- Theo symlink để sao chép nội dung có thể đưa dữ liệu ngoài thư mục backup vào bản sao, làm tăng dung lượng hoặc vượt qua ranh giới quyền truy cập.

Khi xóa cây thư mục, tránh theo symlink nếu mục tiêu là xóa nội dung bên trong root. Nếu theo liên kết, thao tác đệ quy có thể đi ra ngoài vùng cần dọn. Hãy kiểm tra chính sách của API và visitor, đặc biệt khi xử lý junction hoặc reparse point trên Windows.

Nếu dùng `Files.walk` với `FOLLOW_LINKS`, cần xử lý lỗi `FileSystemLoopException` trong `FileVisitor.visitFileFailed` hoặc pipeline tương ứng. Cũng cần giới hạn số lượng mục và độ sâu khi dữ liệu do người dùng kiểm soát để tránh cây thư mục quá lớn hoặc vòng lặp làm cạn tài nguyên.

## 8. Liên kết tượng trưng trong thiết kế lưu trữ bền vững

Một module lưu trữ tệp nên xác định chính sách theo từng khu vực:

| Khu vực | Chính sách gợi ý | Lý do |
|---|---|---|
| Thư mục gốc dữ liệu | Cấu hình cố định, kiểm tra khi khởi động | Tránh vô tình ghi vào vị trí khác do mount hoặc link bị thay đổi |
| Tệp bản ghi do ứng dụng tạo | Từ chối symlink cuối, dùng tên do ứng dụng kiểm soát | Tránh ghi vào đích tùy ý qua liên kết |
| Thư mục con do ứng dụng sở hữu | Không cho người dùng không tin cậy thay đổi entry; kiểm tra khi tạo và mở | Giảm nguy cơ TOCTOU |
| Thư mục import từ bên ngoài | Coi là dữ liệu không tin cậy; kiểm tra link và path traversal | Tệp có thể chứa liên kết dẫn ra ngoài vùng import |
| Backup và restore | Quy định rõ lưu link hay theo đích | Tránh backup thiếu hoặc kéo theo dữ liệu ngoài dự kiến |
| Dọn tệp tạm | Kiểm tra mục cuối mà không theo link | Tránh xóa nhầm nội dung đích của symlink |

Một số nguyên tắc thực hành:

1. Giữ thư mục gốc dữ liệu dưới quyền sở hữu của tài khoản dịch vụ; hạn chế người dùng khác có quyền tạo hoặc thay thế thư mục con.
2. Không dùng tên tệp do request cung cấp trực tiếp làm đường dẫn tuyệt đối. Chỉ nhận đường dẫn tương đối theo định dạng đã quy định.
3. Dùng `Path.resolve()` và `normalize()` để xử lý cấu trúc đường dẫn, sau đó xác minh vị trí thực khi cần theo chính sách.
4. Với dữ liệu đã tồn tại, phân biệt kiểm tra mục symlink và kiểm tra đích symlink.
5. Khi tạo mới, cân nhắc `CREATE_NEW` và `NOFOLLOW_LINKS` để từ chối mục cuối đã tồn tại hoặc là liên kết.
6. Tạo tệp tạm cạnh tệp đích cho cập nhật nguyên tử, nhưng vẫn kiểm tra các thư mục cha và quyền truy cập.
7. Duyệt, backup và xóa cây thư mục theo cùng một chính sách symlink đã công bố.
8. Nếu thư mục có thể bị sửa bởi tác nhân không tin cậy trong lúc truy cập, xem xét `SecureDirectoryStream` hoặc cô lập quyền ở cấp hệ điều hành.

## 9. Các lỗi và tình huống cần xử lý

| Tình huống | Dấu hiệu hoặc ngoại lệ có thể gặp | Hướng xử lý |
|---|---|---|
| Đích symlink không tồn tại | `Files.exists(path)` trả `false`; thao tác theo link có thể ném `NoSuchFileException` | Kiểm tra mục link bằng `NOFOLLOW_LINKS`; quyết định giữ, sửa hoặc xóa link |
| Vòng lặp symlink | `FileSystemLoopException` hoặc lỗi I/O | Ngừng duyệt nhánh, ghi log và xử lý theo chính sách |
| Đích nằm ngoài root | Đường dẫn thực không bắt đầu bằng root tin cậy | Từ chối truy cập và ghi nhận sự kiện bảo mật |
| Symlink bị thay sau kiểm tra | Kết quả truy cập khác với vị trí đã xác minh | Giảm quyền sửa thư mục, dùng thao tác neo vào directory handle khi provider hỗ trợ |
| Provider không hỗ trợ `NOFOLLOW_LINKS` cho thao tác mở | `UnsupportedOperationException` | Không âm thầm bỏ yêu cầu bảo vệ; dùng cách khác hoặc từ chối thao tác |
| Không đủ quyền đọc đích | `AccessDeniedException` hoặc `IOException` | Kiểm tra quyền của tài khoản dịch vụ và chính sách ACL |
| Link dẫn qua volume khác | `toRealPath()` cho vị trí thực ở nhánh khác; file store khác | Áp dụng quy tắc cho phép/không cho phép vượt volume và kiểm tra backup, atomic move |

Không nên bắt mọi `IOException` rồi trả về “không tìm thấy”. Lỗi quyền, vòng lặp, đích hỏng và lỗi thiết bị cần được phân biệt trong log và trong kết quả nghiệp vụ. Điều này giúp vận hành phát hiện cấu hình sai hoặc hành vi truy cập bất thường.

## 10. Kiểm thử chính sách symlink

Một bộ kiểm thử nên tạo cây thư mục tạm riêng và bao phủ các trường hợp:

1. Tệp thường nằm trực tiếp trong root.
2. Symlink tương đối trỏ tới tệp bên trong root.
3. Symlink tuyệt đối trỏ tới tệp bên ngoài root.
4. Symlink thư mục dẫn ra ngoài root.
5. Dangling link và link loop.
6. Đường dẫn chứa `..` và đường dẫn tuyệt đối do người dùng cung cấp.
7. Mục cuối là symlink khi mở bằng `NOFOLLOW_LINKS`.
8. Thư mục cha bị thay đổi giữa bước kiểm tra và bước mở, nếu mô hình triển khai cho phép kiểm thử race.
9. Backup và restore khi gặp symlink, junction hoặc reparse point trên hệ điều hành đích.
10. Provider không hỗ trợ tùy chọn hoặc thao tác cần thiết.

Kiểm thử phải xác nhận cả kết quả được phép và tác dụng phụ không mong muốn: không đọc hoặc ghi ra ngoài root, không xóa đích ngoài root, không lặp vô hạn khi duyệt và không âm thầm thay đổi chính sách khi provider thiếu tính năng.

## Kết luận

Symbolic link làm cho đường dẫn nhìn thấy có thể trỏ tới một đối tượng ở vị trí khác. Java NIO cung cấp `isSymbolicLink`, `readSymbolicLink`, `NOFOLLOW_LINKS` và `toRealPath` để quan sát hoặc kiểm soát một phần hành vi này. Tuy nhiên, kiểm tra đường dẫn không tự chống được thay đổi đồng thời kiểu TOCTOU, và `NOFOLLOW_LINKS` cho thành phần cuối không ngăn mọi symlink ở thư mục cha. Một thiết kế lưu trữ an toàn cần chọn chính sách symlink nhất quán, giới hạn quyền sửa cây thư mục, xác minh root, xử lý backup và xóa đúng cách, đồng thời dùng `SecureDirectoryStream` hoặc biện pháp cấp hệ điều hành khi cần chống race condition mạnh hơn.
