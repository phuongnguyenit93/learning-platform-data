# Xóa tệp và xử lý thư mục không rỗng

Trong Java, xóa một tệp đơn giản thường chỉ cần một lời gọi `Files.delete`. Nhưng xóa một thư mục không rỗng là một công việc khác: ứng dụng phải duyệt các mục con, xóa tệp và thư mục con trước, rồi mới xóa được thư mục cha. Nếu một mục không thể xóa vì thiếu quyền, đang được sử dụng hoặc gặp lỗi thiết bị, cây thư mục có thể chỉ bị xóa một phần.

Với ứng dụng lưu trữ dữ liệu bền vững, thao tác xóa cần có chính sách rõ ràng: xóa mục nào, có được đi theo symbolic link không, lỗi giữa chừng sẽ được xử lý ra sao và lần chạy lại có an toàn không. Bài này trình bày API Java NIO để xóa tệp, xóa thư mục rỗng và xóa cây thư mục một cách có kiểm soát.

## 1. Xóa một tệp hoặc thư mục rỗng

Java NIO cung cấp hai phương thức cơ bản trong `java.nio.file.Files`:

- `Files.delete(path)` xóa mục được chỉ định. Nếu mục không tồn tại, phương thức ném `NoSuchFileException`.
- `Files.deleteIfExists(path)` xóa mục nếu nó tồn tại và trả về `true`; nếu không tồn tại, trả về `false`.

Hai phương thức này xóa được tệp thông thường, symbolic link và thư mục rỗng. Nếu đường dẫn là thư mục còn mục con, thao tác thường thất bại với `DirectoryNotEmptyException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void deleteOne(Path path) throws IOException {
    Files.delete(path);
}

static boolean deleteOneIfPresent(Path path) throws IOException {
    return Files.deleteIfExists(path);
}
```

`deleteIfExists` hữu ích khi dọn tệp tạm hoặc thực hiện thao tác có thể được gọi lại. Kết quả `false` cho biết không có mục nào được xóa tại thời điểm gọi. Các lỗi khác như thiếu quyền, thư mục không rỗng hoặc lỗi hệ thống tệp vẫn có thể phát sinh; không nên coi `deleteIfExists` là thao tác luôn thành công.

### Xóa symbolic link

Khi đường dẫn cuối cùng là symbolic link, `Files.delete` và `Files.deleteIfExists` xóa chính mục liên kết, không đi theo liên kết để xóa đích. Điều này quan trọng khi dọn thư mục chứa liên kết trỏ ra ngoài vùng dữ liệu.

Ví dụ:

```java
Path link = Path.of("data", "current");
if (Files.isSymbolicLink(link)) {
    Path target = Files.readSymbolicLink(link);
    System.out.println("Removing link to: " + target);
    Files.delete(link); // xóa liên kết, không xóa target
}
```

Đích có thể là tệp, thư mục, đường dẫn không tồn tại hoặc một vị trí ở file store khác. Xóa liên kết không đồng nghĩa với xóa dữ liệu tại đích.

## 2. Vì sao thư mục không rỗng không thể xóa trực tiếp?

Một thư mục chứa các mục con cần được làm rỗng trước khi xóa. Ví dụ:

```text
data/
  users/
    42.json
    73.json
  index/
    users.idx
```

Gọi `Files.delete(Path.of("data"))` sẽ thất bại vì `data` còn `users` và `index`. Muốn xóa toàn bộ cây, ứng dụng phải xóa theo thứ tự từ dưới lên:

1. Xóa các tệp trong `users`.
2. Xóa thư mục `users` khi đã rỗng.
3. Xóa tệp `users.idx` trong `index`.
4. Xóa thư mục `index` khi đã rỗng.
5. Xóa thư mục `data` sau cùng.

Thứ tự này gọi là **duyệt hậu thứ tự (post-order traversal)**: xử lý các mục con trước khi xử lý thư mục cha.

```mermaid
flowchart TD
    A[Nhận thư mục gốc cần xóa] --> B[Liệt kê mục con]
    B --> C{Mục con là thư mục?}
    C -- Có --> D[Duyệt đệ quy thư mục con]
    D --> E[Xóa thư mục con sau khi rỗng]
    C -- Không --> F[Xóa tệp hoặc symbolic link]
    E --> G{Còn mục con khác?}
    F --> G
    G -- Có --> B
    G -- Không --> H[Xóa thư mục hiện tại]
```

Java có sẵn `Files.walkFileTree` để duyệt cây thư mục và xử lý đúng thời điểm trước/sau khi duyệt một thư mục. Đây thường là lựa chọn rõ ràng hơn khi cần xóa đệ quy.

## 3. Xóa đệ quy bằng `Files.walkFileTree`

`Files.walkFileTree` gọi các phương thức của `FileVisitor` khi gặp tệp, thư mục hoặc lỗi. Với `SimpleFileVisitor`, ta chỉ cần ghi đè những bước cần thiết.

Ví dụ sau xóa toàn bộ cây bắt đầu tại `root`:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTree(Path root) throws IOException {
    Files.walkFileTree(root, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFileFailed(
                Path file,
                IOException exc) throws IOException {
            throw exc;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory,
                IOException exc) throws IOException {
            if (exc != null) {
                throw exc;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
```

Vai trò của từng callback:

- `visitFile` được gọi cho tệp và cả symbolic link nếu không yêu cầu theo liên kết. Xóa mục tại đây.
- `visitFileFailed` được gọi khi không thể truy cập một mục. Ví dụ trên ném lại lỗi để báo rằng cây chưa được xóa hoàn chỉnh.
- `postVisitDirectory` được gọi sau khi các mục con đã được xử lý. Chỉ xóa thư mục khi quá trình duyệt không báo lỗi.

`Files.walkFileTree(root, visitor)` mặc định không theo symbolic link thư mục. Nếu `root` chính là một symbolic link, liên kết được xử lý như một mục liên kết và bị xóa; đích của nó không bị duyệt hay xóa. Đây thường là hành vi mong muốn cho thao tác dọn cây dữ liệu.

Không thêm `FileVisitOption.FOLLOW_LINKS` khi xóa đệ quy trừ khi có yêu cầu rất cụ thể và đã phân tích đầy đủ ranh giới an toàn. Theo liên kết có thể khiến thao tác đi ra ngoài thư mục gốc hoặc gặp vòng lặp.

## 4. Xử lý thư mục gốc không tồn tại

`walkFileTree` thường báo `NoSuchFileException` nếu đường dẫn bắt đầu không tồn tại. Nếu nghiệp vụ muốn “đảm bảo thư mục đã biến mất” và coi trường hợp chưa tồn tại là thành công, có thể kiểm tra mục bằng `readAttributes` với `NOFOLLOW_LINKS`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTreeIfPresent(Path root) throws IOException {
    try {
        Files.readAttributes(
            root,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );
    } catch (NoSuchFileException missing) {
        return;
    }

    deleteTree(root);
}
```

Đọc thuộc tính với `NOFOLLOW_LINKS` giúp nhận biết chính mục gốc, kể cả khi nó là dangling symlink. Nếu mục không tồn tại, phương thức kết thúc bình thường. Các lỗi quyền hoặc lỗi I/O khác vẫn được truyền ra ngoài để caller quyết định.

Có thể xảy ra race condition: mục bị xóa sau bước `readAttributes` nhưng trước khi `walkFileTree` bắt đầu. Nếu ứng dụng cần chịu được thay đổi đồng thời, cần định nghĩa rõ cách retry và kiểm soát quyền sửa cây thư mục. Không nên bắt mọi `IOException` rồi bỏ qua vì như vậy có thể che giấu việc một phần dữ liệu vẫn còn.

## 5. Giới hạn an toàn: chỉ xóa bên trong thư mục được phép

Nếu đường dẫn xóa được ghép từ dữ liệu bên ngoài, cần ngăn path traversal như `../../important`. Cũng cần xem xét symbolic link trong các thư mục cha.

Ví dụ kiểm tra đường dẫn con đã tồn tại trước khi xóa:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveChildForDeletion(Path trustedRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute()) {
        throw new SecurityException("Absolute paths are not allowed");
    }

    Path root = trustedRoot.toRealPath();
    Path candidate = root.resolve(supplied).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Refusing to delete outside the data root");
    }

    Path parent = candidate.getParent();
    if (parent == null || !parent.toRealPath().startsWith(root)) {
        throw new SecurityException("Parent directory escapes the data root");
    }

    // Nếu candidate là symlink ra ngoài, xóa candidate sẽ xóa chính link.
    // walkFileTree mặc định không theo symlink.
    return candidate;
}
```

Sau đó có thể gọi `deleteTreeIfPresent(resolveChildForDeletion(root, relative))`. Kiểm tra `startsWith` của `Path` so sánh theo thành phần đường dẫn, tránh lỗi so khớp chuỗi tiền tố như `data` và `data-old`.

Đoạn mã trên là lớp kiểm tra đầu vào và cấu trúc đường dẫn. Nó không loại bỏ hoàn toàn TOCTOU: nếu một tiến trình không tin cậy có thể thay thư mục cha bằng symlink sau khi kiểm tra nhưng trước lúc duyệt/xóa, đường dẫn có thể bị chuyển hướng. Cách phòng vệ chính là giữ root và các thư mục cha dưới quyền sở hữu của tài khoản dịch vụ, không cho bên không tin cậy sửa cấu trúc. Với yêu cầu chống race mạnh hơn, cân nhắc `SecureDirectoryStream` khi provider hỗ trợ hoặc API đặc thù hệ điều hành.

### Chính sách với symbolic link

Khi xóa cây thư mục, hãy xác định rõ:

- Nếu gặp symlink bên trong cây, xóa liên kết hay giữ lại?
- Có bao giờ được theo liên kết để xóa đích không?
- Symlink trỏ ra ngoài root có được phép tồn tại trong dữ liệu không?
- Có cần ghi log đường dẫn đích của liên kết trước khi xóa không?

Mặc định an toàn cho thao tác dọn cây là không theo liên kết. `Files.delete(link)` xóa chính symlink; `walkFileTree` không bật `FOLLOW_LINKS` sẽ không đệ quy vào thư mục đích.

## 6. Lỗi có thể xảy ra khi xóa

Xóa là thao tác có tác dụng phụ. Nếu xóa được một số tệp rồi gặp lỗi, không có rollback tự động để khôi phục những tệp đã mất.

| Lỗi hoặc tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `NoSuchFileException` | Đường dẫn không tồn tại hoặc bị xóa trước khi truy cập | Quy định rõ xóa thiếu có phải là thành công; dùng `deleteIfExists` khi phù hợp |
| `DirectoryNotEmptyException` | Thư mục vẫn còn mục con | Duyệt và xóa các mục con trước |
| `AccessDeniedException` | Thiếu quyền, ACL hoặc volume chỉ đọc | Kiểm tra quyền trên thư mục cha và tài khoản chạy JVM |
| `FileSystemException` | Lỗi hệ thống tệp, chia sẻ tệp, thiết bị hoặc provider | Đọc thông tin đường dẫn và nguyên nhân; retry có giới hạn nếu lỗi tạm thời |
| `FileSystemLoopException` | Duyệt có theo symbolic link và gặp vòng lặp | Tránh `FOLLOW_LINKS` khi dọn cây hoặc xử lý vòng lặp tường minh |
| Tệp đang mở | Hệ điều hành/provider có quy tắc chia sẻ khác nhau | Đóng stream/channel trước khi xóa; xử lý khác biệt nền tảng |
| Hết dung lượng hoặc lỗi thiết bị | Có thể ảnh hưởng thao tác metadata hoặc các bước dọn dẹp liên quan | Báo lỗi và giữ trạng thái phục hồi có thể quan sát |

Trên hệ thống kiểu Unix, một tệp đang mở thường có thể bị unlink; dữ liệu vẫn được giữ cho tới khi handle cuối cùng đóng. Trên Windows, việc xóa có thể thất bại nếu một handle đang mở không cho phép chia sẻ quyền xóa. Vì vậy, hãy đóng `InputStream`, `OutputStream`, `FileChannel` và các tài nguyên liên quan trước khi xóa, đồng thời kiểm thử trên hệ điều hành triển khai.

Quyền xóa thường phụ thuộc quyền trên thư mục chứa mục đó. Trên hệ thống POSIX, thao tác xóa entry trong thư mục thường cần quyền ghi và quyền thực thi trên thư mục cha; quyền ghi nội dung của chính tệp không phải lúc nào cũng là điều kiện quyết định. Trên Windows, ACL và thuộc tính read-only có thể ảnh hưởng theo cách khác.

## 7. Xử lý xóa một phần và retry

Giả sử cây có 100 tệp. 60 tệp đầu đã xóa thành công, tệp thứ 61 bị từ chối quyền. Khi đó:

- 60 tệp đã mất và không thể phục hồi bằng cách bắt ngoại lệ.
- Thư mục cha và các mục chưa xóa vẫn còn.
- Lần chạy tiếp theo phải tiếp tục xử lý phần còn lại hoặc chuyển sang quy trình khôi phục từ backup.

Vì vậy, thao tác xóa đệ quy nên được thiết kế theo hướng có thể chạy lại:

1. Dùng `deleteIfExists` cho mục có thể đã bị xóa bởi lần chạy trước hoặc bởi tiến trình khác.
2. Khi gặp lỗi, ghi log đường dẫn, loại thao tác và nguyên nhân cụ thể.
3. Không đánh dấu toàn bộ tác vụ hoàn tất nếu còn mục chưa xóa.
4. Cho phép retry có giới hạn với lỗi tạm thời; không retry vô hạn với lỗi quyền hoặc cấu hình.
5. Nếu dữ liệu quan trọng, xác nhận backup hoặc chính sách lưu giữ trước khi bắt đầu xóa.

### Đưa vào vùng cách ly trước khi xóa

Với một số ứng dụng, có thể đổi tên thư mục cần xóa sang vùng cách ly (quarantine) rồi xóa nền sau. Người dùng thấy dữ liệu đã bị loại khỏi vị trí hoạt động, trong khi tiến trình dọn dẹp có thể retry độc lập.

```text
data/
  active/                 # dữ liệu đang được ứng dụng sử dụng
  quarantine/
    delete-<unique-id>/   # chờ xóa hoàn toàn
```

Việc di chuyển thư mục sang quarantine cần cùng hệ thống tệp nếu muốn dùng rename nguyên tử; provider phải hỗ trợ thao tác tương ứng. Đây chỉ là một bước đổi tên logic, không xóa nội dung và không bảo đảm toàn bộ cây đã bị xóa. Cần có tác vụ dọn quarantine, lưu trạng thái và cảnh báo khi một mục bị kẹt lâu.

Không nên coi `deleteOnExit` là cơ chế dọn dẹp chính cho ứng dụng server. Nó chỉ yêu cầu JVM thử xóa mục khi JVM kết thúc bình thường; không giải quyết được tiến trình bị kill, mất điện, lỗi xóa hoặc cây thư mục lớn cần quản lý trạng thái.

## 8. Xóa tệp không đồng nghĩa với xóa an toàn dữ liệu khỏi thiết bị

`Files.delete` loại bỏ tên hoặc mục thư mục khỏi không gian tên của hệ thống tệp. Nó không cam kết ghi đè mọi bản sao byte trên thiết bị lưu trữ.

Với SSD, thiết bị flash, hệ thống tệp copy-on-write, snapshot, journal, backup hoặc storage ảo hóa, các block cũ có thể vẫn tồn tại ở nơi khác hoặc không thể được ứng dụng định vị trực tiếp. Ghi đè nội dung tệp trước khi xóa cũng không phải bảo đảm xóa an toàn phổ quát.

Nếu dữ liệu nhạy cảm cần được xử lý theo chính sách xóa an toàn, hãy thiết kế từ đầu: mã hóa dữ liệu bằng khóa riêng, quản lý vòng đời khóa, kiểm soát snapshot/backup và áp dụng quy trình hủy khóa hoặc quy trình sanitization phù hợp với nền tảng lưu trữ. API xóa tệp thông thường không thay thế các biện pháp đó.

## 9. Kiểm thử xóa tệp và thư mục

Nên tạo cây thư mục tạm trong mỗi bài kiểm thử và dọn nó trong `finally` hoặc một fixture riêng. Các trường hợp cần kiểm tra:

1. Xóa tệp thường và xác nhận tệp không còn tồn tại.
2. Xóa tệp không tồn tại bằng `deleteIfExists` và xác nhận kết quả `false`.
3. Xóa thư mục rỗng thành công.
4. Xóa thư mục không rỗng bằng `Files.delete` và xác nhận `DirectoryNotEmptyException`.
5. Xóa cây nhiều cấp với tệp ở nhiều nhánh.
6. Xóa cây có symbolic link trỏ ra ngoài và xác nhận đích bên ngoài vẫn còn.
7. Xử lý dangling link và link loop mà không theo liên kết.
8. Mô phỏng thiếu quyền hoặc tệp đang mở trên hệ điều hành đích.
9. Làm một mục con xóa thất bại, xác nhận tác vụ báo lỗi và lần retry xử lý được phần còn lại.
10. Kiểm tra đường dẫn `..`, đường dẫn tuyệt đối và nỗ lực xóa chính thư mục root.

Giả sử phương thức `deleteTree` ở mục 3 được đặt trong lớp `FileTreeDeleter`. Ví dụ kiểm thử ngắn với JUnit có thể xác nhận hành vi của API cơ bản:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DeleteFilesTest {
    @TempDir
    Path temp;

    @Test
    void deleteIfExistsReturnsFalseForMissingEntry() throws Exception {
        Path missing = temp.resolve("missing.txt");
        assertFalse(Files.deleteIfExists(missing));
    }

    @Test
    void nonEmptyDirectoryCannotBeDeletedDirectly() throws Exception {
        Path directory = Files.createDirectory(temp.resolve("data"));
        Files.writeString(directory.resolve("record.txt"), "data");

        assertThrows(DirectoryNotEmptyException.class,
            () -> Files.delete(directory));
    }

    @Test
    void recursiveDeleteRemovesNestedTree() throws Exception {
        Path directory = Files.createDirectories(
            temp.resolve("data/users/active"));
        Files.writeString(directory.resolve("42.txt"), "user");

        FileTreeDeleter.deleteTree(temp.resolve("data"));

        assertFalse(Files.exists(temp.resolve("data")));
    }
}
```

Kiểm thử symbolic link cần điều kiện hệ điều hành và quyền tạo link phù hợp. Nếu môi trường CI không hỗ trợ, nên đánh dấu kiểm thử theo điều kiện nền tảng thay vì bỏ qua toàn bộ kiểm thử xóa cây.

## 10. Checklist trước khi xóa dữ liệu thật

- Đường dẫn mục tiêu đã được chuẩn hóa và xác minh nằm trong vùng dữ liệu được phép chưa?
- Có từ chối xóa chính thư mục gốc hoặc thư mục hệ thống ngoài ý muốn không?
- Chính sách symbolic link có rõ ràng và nhất quán không?
- Các stream và channel liên quan đã đóng chưa?
- Có cần backup, xác nhận người dùng hoặc vùng quarantine trước khi xóa không?
- Nếu xóa một phần rồi lỗi, trạng thái và cách retry được ghi nhận ở đâu?
- Có log và metric cho số mục đã xóa, số mục thất bại và thời gian dọn dẹp không?
- Có kiểm thử trên hệ điều hành và file store triển khai thực tế không?

## Kết luận

`Files.delete` và `Files.deleteIfExists` xóa một mục hoặc thư mục rỗng; thư mục không rỗng cần được duyệt và xóa hậu thứ tự. `Files.walkFileTree` cung cấp callback để xóa tệp, xử lý lỗi và xóa thư mục sau cùng. Khi triển khai, cần tránh theo symbolic link ngoài ý muốn, giới hạn đường dẫn trong root tin cậy, xử lý lỗi xóa một phần và thiết kế retry có kiểm soát. Xóa tên tệp cũng không đồng nghĩa với sanitization dữ liệu trên thiết bị, nên yêu cầu xóa an toàn phải được giải quyết ở cấp mã hóa và vận hành lưu trữ.
