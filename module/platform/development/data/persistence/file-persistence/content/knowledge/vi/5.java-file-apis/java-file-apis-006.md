# Sao chép, di chuyển và đổi tên tệp

## 1. Ba thao tác và mục đích sử dụng

Trong Java, Path biểu diễn vị trí của một tệp hoặc thư mục, còn Files cung cấp các thao tác trên hệ thống tệp. Khi tổ chức dữ liệu bền vững, ứng dụng thường cần sao chép một bản backup, di chuyển dữ liệu sang thư mục khác hoặc đổi tên tệp sau khi hoàn tất một lần ghi.

Ba thao tác này có mục đích khác nhau:

- **Sao chép (copy):** tạo một mục mới từ nội dung của mục nguồn; sau khi sao chép, nguồn vẫn còn.
- **Di chuyển (move):** chuyển mục nguồn sang đường dẫn đích; khi thành công, đường dẫn nguồn không còn là vị trí của mục đó.
- **Đổi tên (rename):** là một trường hợp di chuyển mà đường dẫn mới thường nằm trong cùng thư mục, chỉ thay đổi tên mục.

Các API chính là:

| Nhu cầu | API |
| --- | --- |
| Sao chép tệp | Files.copy(source, target, options...) |
| Di chuyển tệp | Files.move(source, target, options...) |
| Đổi tên tệp | Files.move(source, target, options...) |
| Tạo thư mục cha | Files.createDirectories(path) |
| Kiểm tra cùng một mục | Files.isSameFile(path1, path2) |
| Kiểm tra tồn tại | Files.exists(path) hoặc Files.notExists(path) |

Không nên xem copy, move và rename là các thao tác có cùng bảo đảm. Copy thường tạo dữ liệu mới và có thể để lại đích dở dang khi lỗi. Move có thể chỉ là đổi tên metadata nếu cùng hệ thống tệp, hoặc có thể phải sao chép rồi xóa nguồn nếu đi qua ranh giới hệ thống tệp. Đổi tên nguyên tử còn phụ thuộc nhà cung cấp hệ thống tệp.

## 2. Chuẩn bị đường dẫn đích

Trước khi thao tác, hãy xác định đường dẫn nguồn và đích bằng Path. Không nên ghép đường dẫn bằng cách nối chuỗi có dấu gạch chéo vì dấu phân cách và quy tắc đường dẫn khác nhau giữa các hệ điều hành.

~~~java
import java.nio.file.Path;

Path source = Path.of("data", "tasks", "task-001.json");
Path target = Path.of("backup", "tasks", "task-001.json");
~~~

Nếu thư mục cha của đích chưa tồn tại, Files.copy và Files.move không tự tạo toàn bộ cây thư mục cha. Có thể tạo trước bằng:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void ensureParentDirectory(Path target) throws IOException {
    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }
    Files.createDirectories(parent);
}
~~~

createDirectories tạo cả các thư mục cha còn thiếu. Nếu thư mục đã tồn tại, thao tác không báo lỗi chỉ vì lý do đó. Tuy nhiên, nếu một thành phần cùng tên là tệp thường hoặc ứng dụng không có quyền tạo thư mục, phương thức vẫn có thể ném IOException.

Nên chuẩn hóa đường dẫn và kiểm tra nó nằm trong vùng dữ liệu được phép trước khi dùng khóa do người dùng cung cấp để tạo đường dẫn. normalize() loại bỏ các thành phần dư như dấu chấm và xử lý dấu chấm kép theo cú pháp đường dẫn, nhưng không tự giải quyết symbolic link hoặc quyền truy cập.

## 3. Sao chép tệp với Files.copy

Cách đơn giản nhất là gọi Files.copy(source, target):

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void copyFile(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.copy(source, target);
}
~~~

Nếu đích chưa tồn tại, Java tạo tệp đích và sao chép nội dung. Nếu đích đã tồn tại, thao tác mặc định thất bại thay vì ghi đè. Hành vi này giúp tránh vô tình làm mất một bản dữ liệu đã có.

### 3.1. Ghi đè tệp đích

Nếu chính sách cho phép thay thế đích hiện có, dùng StandardCopyOption.REPLACE_EXISTING:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void copyAndReplace(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.copy(
            source,
            target,
            StandardCopyOption.REPLACE_EXISTING);
}
~~~

Khi dùng REPLACE_EXISTING, mục tại đường dẫn đích có thể bị thay thế. Nếu đích là symbolic link, thao tác thay thế tác động lên chính liên kết tại đường dẫn đích theo quy tắc của provider; không nên giả định nội dung mà liên kết đang trỏ tới sẽ được cập nhật. Khi đích là thư mục không rỗng, việc thay thế thường không thể thực hiện và có thể ném lỗi.

Copy không phải thao tác nguyên tử. Nếu quá trình sao chép thất bại, tệp đích có thể đã được tạo hoặc chứa một phần nội dung. Vì vậy, với dữ liệu quan trọng, không nên copy thẳng lên tệp đang được người đọc sử dụng. Hãy sao chép vào một tệp tạm rồi xác minh và công bố bằng thao tác move phù hợp.

### 3.2. Sao chép thuộc tính với COPY_ATTRIBUTES

Mặc định, việc sao chép tập trung vào nội dung và không bảo đảm mọi thuộc tính của nguồn được giữ nguyên. Nếu cần giữ một số thuộc tính như thời điểm sửa đổi cuối, có thể dùng StandardCopyOption.COPY_ATTRIBUTES:

~~~java
Files.copy(
        source,
        target,
        StandardCopyOption.COPY_ATTRIBUTES);
~~~

Việc sao chép thuộc tính phụ thuộc vào hệ thống tệp và provider. Những thuộc tính được hỗ trợ và độ chính xác khi sao chép có thể khác nhau giữa nền tảng. Không nên giả định rằng quyền truy cập, owner, ACL, extended attributes hoặc mọi metadata đều được giữ nguyên. Nếu ứng dụng dựa vào một thuộc tính cụ thể, hãy đọc lại thuộc tính sau khi copy và kiểm thử trên môi trường triển khai.

### 3.3. Xử lý symbolic link

Symbolic link là một mục trỏ đến một đường dẫn khác. Khi sao chép dữ liệu có symbolic link, cần quyết định ứng dụng muốn sao chép nội dung đích mà liên kết trỏ tới hay sao chép chính liên kết.

Tùy chọn LinkOption.NOFOLLOW_LINKS yêu cầu không đi theo symbolic link khi thao tác copy với nguồn. Ví dụ:

~~~java
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;

Files.copy(
        source,
        target,
        LinkOption.NOFOLLOW_LINKS,
        StandardCopyOption.COPY_ATTRIBUTES);
~~~

Hỗ trợ sao chép chính symbolic link còn phụ thuộc provider và hệ điều hành. Nếu ứng dụng cần backup chính xác cấu trúc liên kết, phải kiểm thử trên hệ thống đích và xác định rõ cách xử lý link hỏng, link trỏ ra ngoài thư mục dữ liệu hoặc vòng lặp liên kết.

### 3.4. Sao chép thư mục

Một lời gọi Files.copy(sourceDirectory, targetDirectory) không tự sao chép toàn bộ cây thư mục. Với nguồn là thư mục, API tạo thư mục đích rỗng; các mục con cần được duyệt và sao chép riêng.

Có thể dùng Files.walkFileTree để sao chép đệ quy:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;

static void copyDirectory(Path sourceRoot, Path targetRoot)
        throws IOException {
    Path source = sourceRoot.toAbsolutePath().normalize();
    Path target = targetRoot.toAbsolutePath().normalize();

    if (target.startsWith(source) || source.startsWith(target)) {
        throw new IOException("Thư mục nguồn và đích không được lồng nhau");
    }

    Files.walkFileTree(source, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path directory, BasicFileAttributes attrs)
                throws IOException {
            Path relative = source.relativize(directory);
            Path destination = target.resolve(relative);
            Files.createDirectories(destination);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs)
                throws IOException {
            Path relative = source.relativize(file);
            Path destination = target.resolve(relative);
            Files.createDirectories(destination.getParent());

            Files.copy(
                    file,
                    destination,
                    LinkOption.NOFOLLOW_LINKS,
                    StandardCopyOption.COPY_ATTRIBUTES);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

Mặc định walkFileTree không đi theo symbolic link thư mục. Ví dụ trên yêu cầu copy từng mục mà không theo symbolic link; nếu provider không hỗ trợ sao chép link, thao tác có thể thất bại. Mã minh họa chưa xử lý việc hợp nhất vào một cây đích đã có dữ liệu, xung đột tên, lỗi một phần hoặc phục hồi toàn bộ cây. Với backup quan trọng, nên sao chép vào một thư mục thế hệ mới, xác minh xong rồi mới công bố.

Nếu cây nguồn thay đổi trong lúc duyệt, bản sao có thể chứa dữ liệu thuộc các thời điểm khác nhau. Để tạo backup nhất quán, cần khóa writer, dùng snapshot bất biến hoặc một cơ chế snapshot của hệ thống lưu trữ.

## 4. Di chuyển tệp với Files.move

Di chuyển một tệp sang đường dẫn mới:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void moveFile(Path source, Path target) throws IOException {
    ensureParentDirectory(target);
    Files.move(source, target);
}
~~~

Khi thành công, mục nguồn được chuyển sang đường dẫn đích. Nếu đích đã tồn tại, thao tác mặc định thất bại. Để thay thế mục tại đường dẫn đích, có thể dùng REPLACE_EXISTING:

~~~java
import java.nio.file.StandardCopyOption;

Files.move(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING);
~~~

Không nên dùng tùy chọn ghi đè nếu chưa xác định rõ dữ liệu nào được phép thay thế. Đặc biệt, nếu đích là thư mục hoặc chứa dữ liệu cần giữ, thao tác thay thế có thể thất bại hoặc gây mất dữ liệu theo chính sách của ứng dụng.

### 4.1. Di chuyển trong cùng hệ thống tệp

Khi nguồn và đích ở cùng hệ thống tệp, provider thường có thể thực hiện move bằng cách thay đổi tên hoặc vị trí mục trong hệ thống tệp. Cách này thường nhanh hơn copy toàn bộ nội dung.

Tuy nhiên, không nên dựa vào giả định rằng mọi move cùng hệ thống tệp đều nguyên tử. Nếu cần bảo đảm nguyên tử, hãy yêu cầu rõ bằng StandardCopyOption.ATOMIC_MOVE và xử lý trường hợp provider không hỗ trợ.

### 4.2. Di chuyển qua các hệ thống tệp khác nhau

Nếu nguồn và đích nằm trên hai hệ thống tệp khác nhau, thao tác đổi tên đơn giản có thể không thực hiện được. Provider có thể phải sao chép dữ liệu sang đích rồi xóa nguồn. Hành vi này phụ thuộc provider và không có bảo đảm nguyên tử như một lần đổi tên trong cùng hệ thống tệp.

Khi move không nguyên tử gặp lỗi, trạng thái của nguồn và đích có thể không xác định hoàn toàn: đích có thể đã được tạo một phần, nguồn có thể vẫn còn hoặc đã bị xóa tùy thời điểm và provider. Vì vậy, với dữ liệu quan trọng, hãy dùng quy trình chuyển dữ liệu có thể xác minh:

1. Sao chép nguồn sang một vị trí tạm ở hệ thống tệp đích.
2. Xác minh kích thước, checksum và cấu trúc dữ liệu.
3. Đồng bộ dữ liệu nếu yêu cầu độ bền cần điều đó.
4. Công bố bản đích bằng move/rename phù hợp.
5. Chỉ xóa nguồn sau khi bản đích đã được xác minh và commit.
6. Ghi nhận kết quả để có thể tiếp tục hoặc phục hồi nếu tiến trình dừng giữa chừng.

Đừng xóa nguồn ngay sau khi bắt đầu copy. Nếu ứng dụng mất điện hoặc hết dung lượng giữa quá trình, dữ liệu có thể mất cả bản hoàn chỉnh lẫn bản nguồn.

## 5. Đổi tên tệp bằng Files.move

Java không có một phương thức Files.rename riêng. Đổi tên là thao tác move đến một đường dẫn mới, thường cùng thư mục:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path renameFile(Path source, String newName)
        throws IOException {
    Path parent = source.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Không xác định được thư mục cha");
    }

    Path target = parent.resolve(newName);
    return Files.move(source, target);
}
~~~

Ví dụ, đổi draft.json thành published.json trong cùng thư mục:

~~~java
Path source = Path.of("data", "draft.json");
Path target = source.resolveSibling("published.json");

Files.move(source, target);
~~~

Nếu tên đích đã tồn tại, move mặc định thất bại. Khi muốn thay thế, phải quyết định có dùng REPLACE_EXISTING hay không. Hãy tránh xây dựng tên mới từ chuỗi không được kiểm tra; tên tệp có thể chứa thành phần đường dẫn hoặc tên dành riêng trên hệ điều hành.

## 6. Di chuyển nguyên tử với ATOMIC_MOVE

Với lưu trữ bền vững, một tình huống phổ biến là ghi bản mới vào tệp tạm rồi đổi tên để người đọc chỉ nhìn thấy bản cũ hoặc bản mới. Tùy chọn StandardCopyOption.ATOMIC_MOVE yêu cầu thao tác move được thực hiện như một thao tác nguyên tử theo khả năng của provider.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void atomicMove(Path source, Path target) throws IOException {
    Files.move(
            source,
            target,
            StandardCopyOption.ATOMIC_MOVE);
}
~~~

Nếu provider không hỗ trợ thao tác nguyên tử, Java ném AtomicMoveNotSupportedException. Khi tính nguyên tử là yêu cầu bắt buộc, ứng dụng nên báo lỗi và giữ lại dữ liệu nguồn thay vì âm thầm thực hiện move không nguyên tử.

### 6.1. Hành vi khi đích đã tồn tại

Khi dùng ATOMIC_MOVE, các tùy chọn move khác có thể bị bỏ qua. Nếu đường dẫn đích đã tồn tại, việc thay thế hay thất bại phụ thuộc vào provider. Do đó, không thể giả định rằng kết hợp ATOMIC_MOVE với REPLACE_EXISTING sẽ có hành vi giống nhau trên mọi hệ điều hành và hệ thống tệp.

Nếu ứng dụng cần thay thế một tệp đã tồn tại, hãy kiểm thử đúng provider và môi trường triển khai. Có thể thiết kế giao thức dùng tên thế hệ duy nhất rồi cập nhật một manifest/con trỏ bằng thao tác nguyên tử đã được xác minh. Cách này giảm phụ thuộc vào hành vi thay thế một tên đích đang tồn tại.

### 6.2. Atomic move không đồng nghĩa dữ liệu đã bền vững

Tính nguyên tử và độ bền là hai bảo đảm khác nhau:

- Atomic move nói về việc thay đổi tên/vị trí được quan sát như một bước.
- Độ bền nói về việc nội dung và metadata có tồn tại sau khi mất điện hoặc hệ điều hành khởi động lại hay không.

Một move nguyên tử không tự bảo đảm nội dung đã được đồng bộ xuống thiết bị. Nếu cần bảo vệ snapshot trước sự cố nguồn điện, phải đồng bộ nội dung tệp tạm trước khi công bố và xem xét đồng bộ metadata thư mục sau khi đổi tên bằng cơ chế phù hợp nền tảng.

## 7. Mẫu thay thế tệp bằng tệp tạm

Mẫu thường dùng cho một snapshot là:

1. Tạo tệp tạm trong cùng thư mục với tệp đích.
2. Copy hoặc ghi toàn bộ nội dung mới vào tệp tạm.
3. Kiểm tra kích thước và checksum.
4. Gọi FileChannel.force(true) nếu cần yêu cầu đồng bộ dữ liệu và metadata của tệp.
5. Move tệp tạm đến tên đích bằng ATOMIC_MOVE.
6. Dọn tệp tạm nếu thao tác thất bại.

Ví dụ sau minh họa copy một tệp nguồn vào tệp tạm rồi công bố bằng atomic move. Ví dụ yêu cầu provider hỗ trợ atomic move và giả định nội dung nguồn không thay đổi trong lúc copy.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void copyAndPublish(Path source, Path target) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(
            parent, "." + absoluteTarget.getFileName() + ".", ".tmp");
    boolean published = false;

    try {
        Files.copy(
                source,
                temporary,
                StandardCopyOption.REPLACE_EXISTING,
                StandardCopyOption.COPY_ATTRIBUTES);

        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Không thể công bố bản sao bằng atomic move", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Mẫu này giữ bản đích hiện tại cho đến khi tệp tạm sẵn sàng để công bố. Tuy nhiên, nếu đích đã tồn tại, hành vi của atomic move phụ thuộc provider. Hãy chọn chiến lược tên thế hệ duy nhất hoặc kiểm thử chính xác khả năng thay thế trên môi trường triển khai. Nếu cần bảo đảm toàn vẹn mạnh hơn, hãy xác minh checksum của tệp tạm trước khi move.

Đối với nguồn đang được một tiến trình khác ghi, copy có thể lấy nội dung không nhất quán. Cần phối hợp khóa hoặc tạo snapshot bất biến trước khi sao chép.

## 8. Phân biệt các tùy chọn quan trọng

Các tùy chọn được truyền dưới dạng CopyOption:

| Tùy chọn | Dùng với | Ý nghĩa |
| --- | --- | --- |
| StandardCopyOption.REPLACE_EXISTING | copy, move | Cho phép thay thế mục đích đích đã tồn tại theo quy tắc của thao tác/provider |
| StandardCopyOption.COPY_ATTRIBUTES | copy | Yêu cầu sao chép thuộc tính tệp được provider hỗ trợ |
| StandardCopyOption.ATOMIC_MOVE | move | Yêu cầu thao tác di chuyển nguyên tử |
| LinkOption.NOFOLLOW_LINKS | copy | Không đi theo symbolic link nguồn khi sao chép |

Không phải mọi tùy chọn đều áp dụng cho mọi API. COPY_ATTRIBUTES không phải tùy chọn của move; ATOMIC_MOVE không phải tùy chọn của copy. Khi kết hợp ATOMIC_MOVE với các tùy chọn khác, hãy nhớ provider có thể bỏ qua các tùy chọn còn lại.

## 9. Kiểm tra nguồn và đích trước khi thao tác

Trước khi copy hoặc move, ứng dụng có thể kiểm tra sự tồn tại, loại mục và quyền truy cập:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void validateCopySource(Path source) throws IOException {
    if (Files.notExists(source)) {
        throw new IOException("Không tìm thấy nguồn: " + source);
    }
    if (!Files.isRegularFile(source)) {
        throw new IOException("Nguồn không phải tệp thường: " + source);
    }
    if (!Files.isReadable(source)) {
        throw new IOException("Không có quyền đọc nguồn: " + source);
    }
}
~~~

Các phép kiểm tra như exists, isRegularFile và isReadable chỉ phản ánh trạng thái tại thời điểm kiểm tra. Tệp có thể bị xóa, thay đổi hoặc quyền có thể thay đổi trước khi thao tác tiếp theo xảy ra. Vì vậy, vẫn phải xử lý ngoại lệ từ Files.copy hoặc Files.move.

Nếu cần xác định hai đường dẫn có trỏ đến cùng một tệp hay không, dùng Files.isSameFile(path1, path2) khi cả hai tồn tại và provider hỗ trợ xác định. So sánh chuỗi đường dẫn hoặc gọi normalize() không đủ để chứng minh hai đường dẫn trỏ đến cùng một đối tượng, nhất là khi có symbolic link.

## 10. Các ngoại lệ thường gặp

| Ngoại lệ | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| NoSuchFileException | Nguồn hoặc thư mục cha không tồn tại | Kiểm tra đường dẫn và thứ tự tạo thư mục |
| FileAlreadyExistsException | Đích đã tồn tại và không cho phép thay thế | Chọn tên khác hoặc chính sách thay thế rõ ràng |
| DirectoryNotEmptyException | Thay thế hoặc xóa thư mục không rỗng | Xác định chính sách hợp nhất/xóa nội dung |
| AccessDeniedException | Không đủ quyền hoặc mục đang bị hệ điều hành giữ | Kiểm tra quyền và trạng thái file handle |
| AtomicMoveNotSupportedException | Provider không hỗ trợ atomic move | Báo lỗi nếu tính nguyên tử là bắt buộc hoặc dùng giao thức khác |
| FileSystemException | Lỗi hệ thống tệp, thiết bị, tên hoặc trạng thái mục | Ghi nhận getFile() và getReason() để chẩn đoán |
| IOException | Lỗi I/O tổng quát, thiết bị hoặc dung lượng | Giữ nguồn, xác minh đích và phục hồi theo giao thức |

Không nên bắt mọi ngoại lệ rồi bỏ qua. Nếu copy thất bại giữa chừng, đích có thể đã chứa một phần dữ liệu. Nếu move thất bại trong tình huống không nguyên tử, trạng thái nguồn/đích có thể cần được kiểm tra lại trước khi thử lần nữa.

## 11. Những giới hạn cần nhớ khi copy và move

### 11.1. Copy không tạo snapshot nhất quán tự động

Nếu một tiến trình ghi nguồn trong khi tiến trình khác copy, nội dung bản sao có thể không tương ứng với một thời điểm nghiệp vụ duy nhất. Cần khóa writer, tạo snapshot bất biến hoặc dùng cơ chế snapshot của hệ thống tệp.

### 11.2. Copy thư mục cần duyệt đệ quy

Files.copy trên một thư mục không sao chép đệ quy nội dung bên trong. Ứng dụng phải dùng walkFileTree, xác định cách xử lý symbolic link, quyền truy cập, tệp đặc biệt và lỗi từng mục.

### 11.3. Move xuyên hệ thống tệp không có cùng bảo đảm với rename

Không giả định một move giữa hai volume là một lần đổi tên nguyên tử. Nếu cần chuyển dữ liệu quan trọng, hãy copy sang đích, xác minh, công bố và chỉ xóa nguồn sau cùng.

### 11.4. Atomic move không phải giao dịch nhiều tệp

Một atomic move chỉ công bố một mục tại đường dẫn đích. Nếu ứng dụng cần cập nhật đồng thời dữ liệu, chỉ mục và manifest, cần thiết kế thêm giao thức commit, journal hoặc snapshot theo thế hệ.

### 11.5. Đồng bộ dữ liệu và đồng bộ thư mục là việc riêng

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp. Nó không tự bảo đảm metadata thư mục sau đổi tên đã được ghi bền. Nếu cần cam kết chống mất điện, phải xét đồng bộ thư mục bằng cơ chế phù hợp nền tảng và kiểm thử thiết bị lưu trữ thực tế.

## 12. Kiểm thử copy, move và rename

Nên kiểm thử cả trường hợp thành công và các điều kiện lỗi:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Copy đến đích chưa tồn tại | Nội dung đích khớp nguồn và nguồn vẫn còn |
| Copy khi đích đã tồn tại | Mặc định báo lỗi; REPLACE_EXISTING tuân theo chính sách |
| Copy với COPY_ATTRIBUTES | Các thuộc tính cần thiết được đọc lại và đối chiếu |
| Copy symbolic link | Link được theo hoặc giữ nguyên đúng theo lựa chọn |
| Copy thư mục | Tất cả mục cần thiết được sao chép; xử lý link và lỗi rõ ràng |
| Move cùng hệ thống tệp | Nguồn biến mất và đích chứa dữ liệu đúng |
| Move qua volume khác | Kiểm tra hành vi provider và phục hồi khi copy/delete bị gián đoạn |
| Atomic move không được hỗ trợ | Ứng dụng nhận AtomicMoveNotSupportedException và xử lý đúng |
| Đích tồn tại khi dùng atomic move | Hành vi được xác minh trên provider triển khai |
| Thiếu dung lượng hoặc quyền | Không xóa nguồn trước khi đích được xác minh |
| Tiến trình dừng giữa thao tác | Có thể nhận diện tệp tạm, bản đã commit và bản cần phục hồi |

Unit test có thể dùng thư mục tạm do Files.createTempDirectory tạo ra để tránh tác động dữ liệu thật. Tuy nhiên, kiểm thử atomic move, quyền truy cập, symbolic link và move xuyên volume phải chạy trên môi trường tương ứng với production; một thư mục tạm trên cùng ổ đĩa không mô phỏng được khác biệt giữa hai hệ thống tệp.

## 13. Quy trình lựa chọn thao tác

Có thể áp dụng các câu hỏi sau:

1. Nếu cần giữ nguyên nguồn và tạo một bản mới, dùng copy.
2. Nếu cần chuyển vị trí và có thể loại bỏ tên nguồn sau khi thành công, dùng move.
3. Nếu chỉ thay tên trong cùng thư mục, dùng move với đường dẫn đích mới.
4. Nếu người đọc không được thấy trạng thái công bố dở, tạo tệp tạm rồi dùng atomic move đã kiểm thử.
5. Nếu nguồn và đích có thể nằm trên hai hệ thống tệp, thiết kế copy – verify – publish – delete.
6. Nếu sao chép cây thư mục, dùng duyệt đệ quy và xác định rõ chính sách symbolic link.
7. Nếu cần bảo vệ qua mất điện, bổ sung đồng bộ dữ liệu và metadata theo khả năng nền tảng.

## 14. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Nguồn và đích đã được xác định, chuẩn hóa chưa? | Đường dẫn hợp lệ trong vùng dữ liệu cho phép |
| Thư mục cha đích đã tồn tại chưa? | Được tạo bằng createDirectories khi cần |
| Đích tồn tại thì xử lý thế nào? | Có chính sách fail hoặc replace rõ ràng |
| Có cần giữ thuộc tính tệp không? | Chọn COPY_ATTRIBUTES và xác minh thuộc tính |
| Có symbolic link không? | Có chính sách follow/no-follow |
| Nguồn có thể thay đổi trong lúc copy không? | Có khóa hoặc snapshot nhất quán |
| Có cần atomic move không? | Provider được kiểm thử và lỗi không hỗ trợ được xử lý |
| Có thể move qua volume khác không? | Có quy trình copy, verify, publish và delete |
| Dữ liệu tạm được dọn thế nào? | Có quy tắc nhận diện và phục hồi tệp tạm |
| Có cần độ bền qua mất điện không? | Có force dữ liệu và xem xét đồng bộ thư mục |
| Đã kiểm thử lỗi và phục hồi chưa? | Có kết quả cho đích tồn tại, thiếu quyền, hết dung lượng và dừng giữa thao tác |

Hiểu đúng sự khác nhau giữa sao chép, di chuyển và đổi tên giúp ứng dụng Java kiểm soát được vòng đời của dữ liệu trên hệ thống tệp. Khi lựa chọn đúng API, xác định rõ tùy chọn và kiểm thử hành vi của provider, các thao tác này có thể trở thành nền tảng đáng tin cậy cho backup, triển khai snapshot và tổ chức dữ liệu bền vững.
