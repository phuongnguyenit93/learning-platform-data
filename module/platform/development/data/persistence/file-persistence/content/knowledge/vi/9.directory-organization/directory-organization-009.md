# Thiết kế kiểm kê dữ liệu mà không phải đọc toàn bộ nội dung

Một ứng dụng lưu trữ bằng tệp có thể quản lý hàng nghìn hoặc hàng triệu tệp. Nhiều tác vụ chỉ cần biết tệp nào đang tồn tại, nằm ở đâu, có kích thước bao nhiêu, được sửa lần cuối khi nào và thuộc nhóm dữ liệu nào. Nếu mỗi lần kiểm kê đều mở và đọc toàn bộ nội dung, ứng dụng sẽ tốn nhiều I/O, thời gian và bộ nhớ, dù tác vụ chỉ cần một danh sách mô tả tệp.

**Kiểm kê dữ liệu (file inventory)** là quá trình thu thập và duy trì thông tin mô tả các đối tượng trong cây thư mục. Có thể xây dựng inventory chủ yếu từ tên đường dẫn, cấu trúc thư mục và metadata do hệ thống tệp cung cấp, chẳng hạn loại đối tượng, kích thước và thời gian sửa đổi. Cách này tránh phải đọc payload của mọi tệp.

Trong Java, Path, Files, DirectoryStream, Files.walkFileTree, BasicFileAttributes và WatchService là những công cụ hữu ích. Tuy nhiên, kiểm kê bằng metadata vẫn phải duyệt các mục thư mục và có thể cần đọc thuộc tính của từng mục. Nó không phải thao tác miễn phí, không bảo đảm snapshot nhất quán tuyệt đối và không thể thay thế checksum khi cần xác minh nội dung.

Bài học này trình bày cách thiết kế inventory có chi phí hợp lý, cách xây dựng và cập nhật catalog, cách phát hiện thay đổi, cũng như giới hạn của metadata khi ứng dụng cần kiểm soát tính toàn vẹn dữ liệu bền vững.

## 1. Inventory lưu thông tin gì?

Inventory là catalog mô tả những đối tượng mà ứng dụng quản lý. Một entry có thể chứa:

| Trường | Mục đích |
|---|---|
| Relative path | Xác định vị trí trong thư mục gốc đã chọn |
| Object type | Phân biệt tệp thường, thư mục, symbolic link hoặc loại khác |
| Size | Theo dõi kích thước tệp theo byte |
| Last modified time | Hỗ trợ phát hiện thay đổi có thể xảy ra |
| Creation time | Thông tin tham khảo nếu provider hỗ trợ |
| File key | Định danh opaque do provider cung cấp, nếu có |
| Inventory generation | Phiên bản của lần kiểm kê hoặc snapshot |
| Status | Trạng thái như active, missing, inaccessible hoặc pending verification |
| Optional checksum | Dấu vân tay nội dung khi có yêu cầu xác minh mạnh hơn |

Không phải mọi trường đều cần thiết. Một catalog tối giản cho công cụ dọn dẹp có thể chỉ cần relative path, type, size và lastModifiedTime. Một catalog phục vụ backup hoặc đồng bộ có thể cần thêm checksum, phiên bản định dạng, trạng thái sao lưu và thời điểm xác minh gần nhất.

Nên lưu đường dẫn tương đối so với một root đã cấu hình, thay vì lưu đường dẫn tuyệt đối phụ thuộc máy triển khai. Khi khôi phục trên một máy khác, ứng dụng có thể ghép relative path vào root mới bằng Path.resolve.

Inventory không nên lưu nội dung tệp. Nếu cần đọc nội dung để tính checksum, đó là một bước xác minh riêng chỉ áp dụng cho các tệp được chọn theo chính sách.

## 2. Kiểm kê metadata khác với quét nội dung

Có ba mức kiểm tra thường gặp:

1. **Liệt kê tên:** đọc các directory entries để biết tên tệp và thư mục con.
2. **Đọc metadata:** lấy loại đối tượng, kích thước, timestamp, quyền hoặc file key.
3. **Đọc nội dung:** mở tệp, đọc byte và có thể giải mã hoặc tính checksum.

Hai mức đầu thường đủ cho việc lập catalog ban đầu. Mức thứ ba có chi phí I/O lớn hơn nhiều, đặc biệt với tệp lớn hoặc lưu trữ từ xa.

| Tác vụ | Thông tin cần | Có cần đọc payload? |
|---|---|---|
| Hiển thị danh sách tệp | Tên và loại | Không |
| Thống kê dung lượng | Kích thước | Không |
| Tìm tệp cũ | Last modified time | Không |
| Lập kế hoạch backup | Path, size, thời gian, trạng thái | Thường không ở bước lập kế hoạch |
| Xác minh nội dung backup | Checksum hoặc so sánh byte | Có |
| Phát hiện thay đổi có độ tin cậy cao | Checksum hoặc version do ứng dụng quản lý | Thường có, trừ khi có cơ chế version đáng tin cậy |

Đọc metadata vẫn có thể gây truy cập đĩa hoặc mạng. Với cây thư mục lớn, hệ điều hành và provider phải trả về directory entries, sau đó ứng dụng có thể phải gọi thêm thao tác lấy thuộc tính. Vì vậy, inventory giảm lượng dữ liệu phải đọc nhưng không biến việc kiểm kê thành O(1).

## 3. Xác định root và quy tắc phạm vi

Trước khi kiểm kê, ứng dụng cần xác định rõ thư mục gốc. Root có thể đến từ cấu hình triển khai, biến môi trường hoặc thiết lập người dùng. Không nên phụ thuộc vào working directory của tiến trình nếu ứng dụng chạy từ IDE, service manager hoặc tác vụ định kỳ.

~~~java
import java.nio.file.Path;

Path storageRoot = Path.of(
        System.getProperty("user.home"),
        ".inventory-app",
        "data").toAbsolutePath().normalize();
~~~

Quy tắc phạm vi phải nêu rõ:

- Những thư mục con nào được đưa vào inventory.
- Những thư mục nào bị loại trừ, chẳng hạn temp, cache hoặc thư mục tạm của lần xuất.
- Có đi theo symbolic link hay không.
- Tệp ẩn có được kiểm kê hay không.
- Cách xử lý tệp không đọc được, tên không hợp lệ hoặc provider không hỗ trợ một thuộc tính.
- Root có được phép thay đổi trong khi kiểm kê hay phải khóa cấu hình trong suốt lần chạy.

Nên dùng một root duy nhất cho từng inventory. Nếu có nhiều vùng lưu trữ độc lập, tạo catalog riêng hoặc ghi rõ root ID để tránh nhầm relative path giữa các vùng.

## 4. Duyệt thư mục bằng Files.walkFileTree

Files.walkFileTree duyệt cây thư mục và cung cấp BasicFileAttributes cho từng đối tượng. Cách này không cần mở nội dung tệp:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void inventory(Path root) throws IOException {
    Path absoluteRoot = root.toAbsolutePath().normalize();

    Files.walkFileTree(
            absoluteRoot,
            new SimpleFileVisitor<Path>() {
                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs) {
                    if (attrs.isRegularFile()) {
                        Path relative = absoluteRoot.relativize(file);
                        System.out.printf(
                                "%s | %d bytes | %s%n",
                                relative,
                                attrs.size(),
                                attrs.lastModifiedTime());
                    }
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFileFailed(
                        Path file, IOException error) {
                    System.err.printf(
                            "Không thể kiểm kê %s: %s%n",
                            file, error.getMessage());
                    return FileVisitResult.CONTINUE;
                }
            });
}
~~~

Ví dụ chỉ in metadata của tệp thường. Nó không gọi Files.readAllBytes, newInputStream hay mở payload. visitFileFailed cho phép ghi nhận mục không thể truy cập mà vẫn tiếp tục các nhánh khác. Trong ứng dụng thật, nên ghi lỗi vào kết quả inventory để người vận hành biết catalog có phần chưa được kiểm tra.

walkFileTree mặc định không đi theo symbolic link. Nếu truyền FileVisitOption.FOLLOW_LINKS, cây thư mục có thể dẫn ra ngoài root hoặc tạo vòng lặp; khi đó phải kiểm tra containment, xử lý vòng lặp và xác định chính sách rõ ràng. Với inventory lưu trữ bền vững, thường an toàn hơn khi ghi nhận symbolic link như một loại đối tượng riêng thay vì tự động đi theo nó.

## 5. Duyệt thư mục theo từng cấp bằng DirectoryStream

Nếu chỉ cần liệt kê một thư mục hoặc muốn tự điều khiển thứ tự duyệt, có thể dùng DirectoryStream:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void listOneDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
                 Files.newDirectoryStream(directory)) {
        for (Path entry : entries) {
            BasicFileAttributes attrs = Files.readAttributes(
                    entry,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            System.out.printf(
                    "%s | directory=%s | regular=%s | size=%d%n",
                    entry.getFileName(),
                    attrs.isDirectory(),
                    attrs.isRegularFile(),
                    attrs.size());
        }
    }
}
~~~

DirectoryStream phải được đóng, vì nó giữ tài nguyên duyệt thư mục. Ví dụ trên đọc thuộc tính của từng mục nhưng không đọc nội dung tệp. Nếu muốn duyệt đệ quy, ứng dụng có thể đưa các thư mục con vào một hàng đợi và xử lý lần lượt.

Không nên giữ hàng triệu Path trong một danh sách nếu không cần. Duyệt và ghi từng entry vào catalog hoặc xử lý theo batch giúp giới hạn bộ nhớ. Nếu cần sắp xếp toàn bộ danh sách, hãy cân nhắc chi phí lưu trữ, external sort hoặc sắp xếp theo từng phân đoạn.

## 6. Đọc metadata bằng BasicFileAttributes

BasicFileAttributes cung cấp thông tin cơ bản mà inventory thường cần:

~~~java
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class);

boolean regularFile = attrs.isRegularFile();
boolean directory = attrs.isDirectory();
boolean symbolicLink = attrs.isSymbolicLink();
long size = attrs.size();
FileTime modified = attrs.lastModifiedTime();
Object fileKey = attrs.fileKey();
~~~

Các lưu ý:

- size() là kích thước theo byte do provider báo cáo. Với thư mục, nó không phải tổng dung lượng các tệp con.
- lastModifiedTime() có độ phân giải phụ thuộc hệ thống tệp; hai lần sửa gần nhau có thể có cùng timestamp.
- creationTime() và lastAccessTime() có thể không được hỗ trợ hoặc có giá trị không chính xác theo kỳ vọng của ứng dụng.
- fileKey() có thể trả về null, có kiểu opaque và không được bảo đảm duy nhất vĩnh viễn.
- Các thuộc tính phản ánh trạng thái tại thời điểm đọc; tệp có thể thay đổi ngay sau đó.

Nếu cần đọc metadata của chính symbolic link thay vì đối tượng đích, dùng LinkOption.NOFOLLOW_LINKS:

~~~java
BasicFileAttributes linkAttrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);
~~~

Đừng xem file key là ID nghiệp vụ lâu dài. Có thể dùng nó như một gợi ý nhận diện đối tượng trong một số lần kiểm kê trên cùng provider, nhưng catalog vẫn nên có ID riêng hoặc định danh theo root và relative path.

## 7. Thiết kế schema của inventory

Một catalog có thể được lưu dưới dạng JSON Lines, CSV, định dạng nhị phân hoặc các tệp phân đoạn. JSON Lines tiện cho việc đọc từng entry và append sự kiện, nhưng cần quy định schema và version. CSV phù hợp với báo cáo dạng bảng nhưng cần escaping đúng. Định dạng nhị phân có thể nhỏ và nhanh hơn nhưng cần định nghĩa framing, version và checksum.

Ví dụ một entry JSON Lines:

~~~json
{"version":1,"rootId":"primary-data","path":"customers/2026/customer-001.json","type":"FILE","size":4096,"modifiedMillis":1796786400000,"generation":42}
~~~

Các nguyên tắc thiết kế:

- Lưu relative path theo quy tắc chuẩn hóa của ứng dụng; không tự chuyển mọi tên thành chữ thường vì hệ thống tệp có thể phân biệt hoa/thường.
- Lưu thời gian dưới dạng epoch hoặc định dạng chuẩn có múi giờ; không phụ thuộc chuỗi thời gian theo locale máy.
- Có schemaVersion hoặc version để nâng cấp catalog.
- Phân biệt entry không tồn tại, không truy cập được và chưa được kiểm tra.
- Xác định cách biểu diễn tên tệp có Unicode, dấu phân cách, dấu phẩy hoặc ký tự xuống dòng.
- Có generation hoặc snapshot ID để biết các entry thuộc cùng lần kiểm kê.
- Nếu lưu checksum, ghi rõ thuật toán, phạm vi byte và phiên bản.

Inventory có thể lớn hơn nhiều so với một tệp cấu hình. Với hàng triệu entry, nên cân nhắc phân vùng theo thư mục, hash prefix, thời gian hoặc root ID để tránh phải nạp toàn bộ catalog vào bộ nhớ.

## 8. Ghi catalog theo batch và công bố snapshot

Không nên tích lũy mọi entry vào một List rồi mới ghi nếu số lượng tệp không có giới hạn. Thay vào đó, có thể ghi từng entry vào writer đã buffer:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeInventoryHeader(Path output) throws IOException {
    Path parent = output.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Catalog không có thư mục cha");
    }
    Files.createDirectories(parent);

    try (BufferedWriter writer = Files.newBufferedWriter(
            output,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writer.write("{\"schemaVersion\":1,\"type\":\"inventory\"}");
        writer.newLine();
    }
}
~~~

Đây chỉ là ví dụ tạo tệp mới; một writer thực tế nên được mở một lần trong suốt quá trình duyệt và nhận từng entry để tránh mở/đóng cho mỗi dòng. Nếu cần một snapshot có thể được reader sử dụng ngay cả khi lần kiểm kê bị gián đoạn, hãy ghi ra tệp tạm rồi công bố sau khi hoàn tất.

Quy trình snapshot:

1. Tạo tệp tạm duy nhất trong cùng thư mục với snapshot đích.
2. Ghi header và từng entry theo batch.
3. Đóng writer và xác minh số entry, generation cùng checksum hoặc footer.
4. Nếu yêu cầu độ bền, dùng FileChannel hoặc cơ chế phù hợp để force nội dung trước khi công bố.
5. Đổi tên tệp tạm thành snapshot mới theo chính sách atomic move của provider.
6. Chỉ dọn snapshot cũ sau khi snapshot mới đã được công bố và có thể đọc lại.

Đổi tên nguyên tử phụ thuộc provider và hệ thống tệp. Việc đóng writer không tự bảo đảm metadata thư mục đã bền vững sau mất điện. Với catalog có giá trị phục hồi, cần kiểm thử quy trình công bố trên môi trường triển khai và giữ một snapshot hợp lệ trước đó.

## 9. Dùng metadata để phát hiện thay đổi

Một cách phổ biến để tránh đọc lại mọi nội dung là so sánh metadata với entry đã lưu:

- Đường dẫn mới xuất hiện: thêm entry mới.
- Đường dẫn không còn tồn tại: đánh dấu missing hoặc chờ xác minh trước khi xóa entry.
- Kích thước thay đổi: đánh dấu nội dung cần xác minh.
- Last modified time thay đổi: đánh dấu nội dung có thể đã thay đổi.
- File key thay đổi: có thể là đối tượng mới được tạo tại cùng đường dẫn, tùy provider.

Metadata là bộ lọc hiệu quả nhưng không phải bằng chứng tuyệt đối về nội dung. Một chương trình có thể ghi lại cùng số byte và khôi phục timestamp cũ; độ phân giải timestamp có thể thấp; file key có thể không có hoặc tái sử dụng. Vì vậy, so sánh metadata chỉ phù hợp khi chính sách chấp nhận mức phát hiện thay đổi theo xác suất hoặc theo đặc tính môi trường.

Một chiến lược nhiều tầng:

| Mức | Điều kiện | Hành động |
|---|---|---|
| 1 | Path và metadata không đổi | Giữ checksum cũ theo chính sách tin cậy |
| 2 | Size hoặc modified time đổi | Đánh dấu cần xác minh nội dung |
| 3 | Đối tượng mới, file key đổi hoặc metadata bất thường | Đọc nội dung và tính checksum |
| 4 | Backup/restore hoặc kiểm tra định kỳ | Xác minh checksum theo lịch, kể cả khi metadata không đổi |

Đối với dữ liệu quan trọng, cần có lịch xác minh checksum độc lập. Không nên bỏ qua kiểm tra nội dung vô thời hạn chỉ vì metadata chưa thay đổi.

## 10. Tính checksum có chọn lọc

Khi cần xác minh nội dung, đọc theo luồng để tránh nạp toàn bộ tệp vào bộ nhớ:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path file)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return digest.digest();
}
~~~

SHA-256 giúp so sánh nội dung với xác suất va chạm rất thấp, nhưng tính checksum vẫn phải đọc toàn bộ byte của tệp. Vì vậy, chỉ tính cho tệp mới, tệp có metadata thay đổi, dữ liệu quan trọng hoặc theo lịch xác minh định kỳ.

Nếu tệp có thể bị thay đổi trong lúc hash, checksum có thể phản ánh một trạng thái không nhất quán. Có thể phối hợp khóa writer, tạo snapshot hoặc đọc một phiên bản bất biến. Sau khi hash, cần so sánh lại metadata hoặc generation để phát hiện tệp đã thay đổi trong quá trình xác minh.

Checksum không thay thế kiểm soát truy cập và không xác thực nguồn gốc nếu kẻ tấn công có thể sửa cả tệp lẫn checksum catalog. Khi cần chống sửa đổi có chủ đích, dùng MAC hoặc chữ ký số và bảo vệ khóa.

## 11. Duy trì inventory tăng dần bằng WatchService

Quét toàn bộ cây thư mục có thể tốn thời gian. Java WatchService cho phép nhận sự kiện tạo, sửa hoặc xóa entry để cập nhật inventory tăng dần:

~~~java
import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.StandardWatchEventKinds;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

static void watchOneDirectory(Path directory) throws IOException {
    try (WatchService watcher =
                 FileSystems.getDefault().newWatchService()) {
        directory.register(
                watcher,
                StandardWatchEventKinds.ENTRY_CREATE,
                StandardWatchEventKinds.ENTRY_MODIFY,
                StandardWatchEventKinds.ENTRY_DELETE);

        while (!Thread.currentThread().isInterrupted()) {
            WatchKey key;
            try {
                key = watcher.take();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
            }

            for (java.nio.file.WatchEvent<?> event : key.pollEvents()) {
                if (event.kind()
                        == StandardWatchEventKinds.OVERFLOW) {
                    // Đánh dấu vùng theo dõi để quét đối soát lại.
                    continue;
                }

                Path changed = directory.resolve(
                        (Path) event.context());
                handleChange(changed, event.kind());
            }

            if (!key.reset()) {
                break;
            }
        }
    }
}
~~~

Ví dụ minh họa đăng ký một thư mục. Để theo dõi cây thư mục, ứng dụng phải đăng ký từng thư mục con hiện có và đăng ký tiếp thư mục mới khi nhận ENTRY_CREATE. Khi thư mục bị xóa hoặc key không còn hợp lệ, cần cập nhật tập đăng ký.

WatchService có những giới hạn quan trọng:

- Sự kiện có thể bị gộp hoặc mất khi hàng đợi tràn; OVERFLOW yêu cầu đối soát lại.
- Không phải provider nào cũng hỗ trợ cùng cách thức hoặc độ tin cậy.
- Sự kiện không phải nhật ký bền vững; tiến trình dừng có thể bỏ lỡ thay đổi.
- ENTRY_MODIFY không đảm bảo chỉ phát một lần hoặc chỉ sau khi writer hoàn tất.
- Một sự kiện tên tệp không tự cung cấp snapshot metadata và nội dung nhất quán.

Vì vậy, WatchService nên là cơ chế giảm độ trễ cho inventory, kết hợp với quét định kỳ hoặc đối soát sau khởi động. Không dùng event stream làm nguồn chân lý duy nhất.

## 12. Kết hợp quét nền và cập nhật sự kiện

Một thiết kế thực tế có thể dùng hai đường cập nhật:

1. **Full reconciliation:** quét cây thư mục theo lịch hoặc khi khởi động để xác minh catalog với trạng thái hiện tại.
2. **Incremental updates:** nhận WatchService events để đánh dấu entry cần cập nhật sớm.

Khi nhận sự kiện, không nhất thiết phải đọc nội dung ngay. Có thể đưa relative path vào một hàng đợi có giới hạn, gộp nhiều sự kiện cùng đường dẫn, rồi đọc metadata sau một khoảng debounce do ứng dụng quản lý. Nếu đường dẫn không còn tồn tại, đánh dấu missing; nếu tồn tại, cập nhật metadata và quyết định có cần hash hay không.

Hàng đợi phải có giới hạn để tránh bộ nhớ tăng không kiểm soát khi có quá nhiều sự kiện. Khi tràn hoặc nhận OVERFLOW, đánh dấu thư mục hoặc toàn bộ root cần reconciliation. Sau khi xử lý xong một batch, ghi checkpoint/generation để có thể tiếp tục sau khi ứng dụng khởi động lại.

## 13. Inventory không phải snapshot giao dịch

Trong lúc duyệt cây thư mục, các tiến trình khác có thể tạo, xóa, đổi tên hoặc sửa tệp. Vì thế, inventory được xây dựng trong một khoảng thời gian có thể chứa metadata thu thập ở những thời điểm khác nhau.

Ví dụ:

1. Ứng dụng kiểm kê data/a.json.
2. Một tiến trình thay thế data/b.json.
3. Ứng dụng kiểm kê data/b.json.
4. Một tiến trình xóa data/a.json.

Catalog cuối cùng có thể ghi nhận a.json tồn tại và b.json ở phiên bản mới, dù hai trạng thái đó không cùng tồn tại tại một thời điểm duy nhất.

Nếu cần snapshot nhất quán:

- Tạm dừng writer trong khoảng chụp inventory.
- Dùng snapshot của hệ thống lưu trữ hoặc volume nếu nền tảng hỗ trợ.
- Dùng generation/manifest của ứng dụng để xác định một tập dữ liệu bất biến.
- Ghi nhận thời điểm bắt đầu/kết thúc và đánh dấu snapshot là best-effort nếu không có cơ chế snapshot thực sự.

Không nên tuyên bố một lần walkFileTree là snapshot nguyên tử. Inventory có thể đủ tốt cho thống kê và lập kế hoạch, nhưng quy trình backup hoặc restore quan trọng cần cơ chế nhất quán rõ ràng.

## 14. Xử lý symbolic link, quyền và đường dẫn bất thường

Inventory cần xác định cách xử lý symbolic link. Nếu đi theo link, một thư mục con có thể dẫn ra ngoài root, tạo vòng lặp hoặc khiến cùng một tệp xuất hiện nhiều lần. Nếu không đi theo link, catalog vẫn có thể ghi nhận link như một entry và lưu loại đối tượng của nó.

Với tệp không có quyền đọc metadata, ghi trạng thái inaccessible thay vì bỏ qua im lặng. Không nên biến lỗi quyền thành trạng thái missing vì hai tình huống có ý nghĩa khác nhau.

Khi lưu relative path:

- Chuẩn hóa Path theo provider trước khi ghi catalog.
- Kiểm tra đường dẫn không thoát khỏi root khi ghép lại.
- Không so sánh đường dẫn bằng tiền tố chuỗi; dùng Path.startsWith(Path).
- Không giả định chữ hoa/chữ thường luôn tương đương.
- Giữ nguyên tên Unicode theo quy tắc của provider; nếu chuẩn hóa Unicode để so sánh, phải có chính sách rõ ràng và không ghi đè tên gốc.

Đường dẫn có thể bị thay đổi sau khi kiểm tra. Với tác vụ nhạy cảm, cần hạn chế quyền sửa cây thư mục và phối hợp khóa hoặc snapshot để giảm rủi ro TOCTOU.

## 15. Phân vùng inventory cho cây thư mục lớn

Một catalog duy nhất có thể trở thành điểm nghẽn khi số entry rất lớn. Có thể chia inventory theo:

- Root hoặc tenant ID.
- Thư mục cấp cao, chẳng hạn customers/, orders/, exports/.
- Prefix hash của relative path.
- Khoảng thời gian hoặc generation.

Ví dụ:

~~~text
inventory/
├── manifest.json
├── generation-0042/
│   ├── customers.jsonl
│   ├── orders.jsonl
│   └── exports.jsonl
└── generation-0043.pending/
~~~

Manifest có thể chỉ ra generation đang hoạt động và danh sách phân đoạn. Khi tạo generation mới, ứng dụng ghi các phân đoạn vào thư mục tạm, xác minh số entry và checksum, rồi công bố manifest mới. Reader chỉ mở các phân đoạn được manifest hiện hành tham chiếu.

Không nên dùng một thư mục chứa quá nhiều tệp nhỏ nếu hệ thống tệp hoặc công cụ vận hành bị ảnh hưởng bởi số lượng directory entries. Có thể shard dữ liệu theo prefix để giới hạn kích thước mỗi thư mục. Quy tắc shard phải ổn định và được ghi trong version của catalog.

## 16. Xóa entry cũ và chính sách retention

Một entry biến mất khỏi lần quét có thể do tệp bị xóa, quyền truy cập thay đổi, mount không sẵn sàng hoặc lỗi I/O. Vì vậy, không nên xóa entry ngay lần đầu không thấy tệp.

Một chính sách thận trọng:

1. Đánh dấu entry là MISSING_PENDING khi không tìm thấy trong một lần reconciliation.
2. Kiểm tra root và trạng thái mount; xác nhận lần quét không bị lỗi hoặc thiếu quyền.
3. Đợi một lần kiểm kê tiếp theo hoặc một khoảng thời gian phù hợp.
4. Chỉ chuyển sang DELETED khi điều kiện xác nhận đáp ứng chính sách.
5. Giữ tombstone trong thời gian cần thiết để đồng bộ hoặc audit.
6. Dọn entry cũ theo retention policy và giữ khả năng khôi phục nếu yêu cầu nghiệp vụ cần.

Nếu inventory được dùng cho backup, xóa entry ngay khi không thấy có thể làm bản backup tiếp theo xóa nhầm dữ liệu đã tạm thời không truy cập được. Trạng thái missing, inaccessible và deleted phải được phân biệt.

## 17. Đo chi phí và giới hạn hiệu năng

Chi phí kiểm kê phụ thuộc số directory entries, số lần đọc metadata, độ sâu cây thư mục, provider và độ trễ lưu trữ. Đọc metadata của một triệu tệp trên ổ cục bộ có đặc tính khác với một triệu tệp trên network filesystem.

Các biện pháp giảm chi phí:

- Không hash toàn bộ nội dung trong lần kiểm kê thông thường.
- Ghi catalog theo batch thay vì giữ mọi entry trong heap.
- Giới hạn số tác vụ metadata đồng thời để tránh quá tải thiết bị hoặc server lưu trữ.
- Gộp sự kiện WatchService cùng đường dẫn và dùng debounce.
- Duy trì snapshot và chỉ xác minh lại những entry thay đổi theo chính sách.
- Phân vùng catalog để giảm lượng dữ liệu phải đọc khi truy vấn.
- Ghi lại thời gian, số entry, số lỗi và dung lượng catalog để quan sát xu hướng.

Không tăng số luồng vô hạn với kỳ vọng inventory sẽ nhanh hơn. Nhiều thao tác metadata đồng thời có thể làm tăng seek, cạnh tranh I/O hoặc tải lên máy chủ tệp. Hãy đo trên môi trường triển khai thực tế.

## 18. Những sai lầm thường gặp

- **Đọc toàn bộ nội dung chỉ để lấy kích thước:** dùng BasicFileAttributes.size() hoặc Files.size() thay vì mở stream.
- **Xem metadata là checksum:** size và timestamp không chứng minh nội dung không đổi. Dùng hash khi cần xác minh.
- **Giữ toàn bộ Path trong danh sách:** xử lý từng entry hoặc batch để giới hạn bộ nhớ.
- **Bỏ qua lỗi truy cập:** catalog sẽ trông đầy đủ dù có nhánh chưa được kiểm tra. Ghi nhận trạng thái và lỗi.
- **Đi theo symbolic link mà không giới hạn:** có thể thoát root hoặc tạo vòng lặp. Định nghĩa chính sách link rõ ràng.
- **Dùng WatchService làm nguồn dữ liệu duy nhất:** sự kiện có thể bị mất hoặc gộp. Kết hợp reconciliation.
- **Xóa entry ngay khi không thấy:** phân biệt missing tạm thời, inaccessible và deleted.
- **Coi lần quét là snapshot nguyên tử:** dữ liệu có thể thay đổi trong khi duyệt. Dùng snapshot hoặc generation nếu cần nhất quán.
- **Dùng fileKey làm định danh lâu dài:** fileKey có thể null hoặc thay đổi theo provider. Có ID catalog riêng.
- **Công bố catalog đang ghi dở:** dùng tệp tạm, xác minh rồi công bố snapshot hoàn chỉnh.

## 19. Kiểm thử inventory

Một inventory đáng tin cậy cần kiểm thử cả cây thư mục và các thay đổi xảy ra trong lúc kiểm kê:

- Root rỗng, thư mục sâu, số lượng tệp lớn và tên Unicode.
- Tệp 0 byte, tệp lớn, thư mục rỗng và symbolic link.
- Tệp không có quyền đọc metadata hoặc thư mục con không thể truy cập.
- Tệp được tạo, sửa, đổi tên hoặc xóa trong khi đang duyệt.
- Hai tệp có cùng size và timestamp nhưng nội dung khác để chứng minh metadata không thay thế checksum.
- WatchService báo OVERFLOW hoặc key không còn hợp lệ.
- Tiến trình dừng khi đang ghi snapshot; xác minh snapshot cũ vẫn đọc được và snapshot tạm không được coi là hoàn chỉnh.
- Catalog có entry missing/inaccessible; xác minh retention không xóa nhầm dữ liệu.
- Phân vùng catalog và manifest trỏ đến generation chưa hoàn tất.
- Reconciliation sau khởi động có thể sửa các sự kiện bị bỏ lỡ.

Đối chiếu inventory với một tập tệp kiểm thử đã biết giúp xác minh số entry, tổng kích thước, loại đối tượng và trạng thái. Nếu có checksum, kiểm tra hash của nguồn và bản backup bằng cùng thuật toán.

## 20. Quy trình vận hành đề xuất

Một quy trình kiểm kê có thể vận hành theo các bước:

1. Nạp root và chính sách phạm vi từ cấu hình đã xác thực.
2. Tạo generation mới ở trạng thái PENDING.
3. Duyệt cây thư mục và thu thập metadata; không mở payload trong bước inventory thông thường.
4. Ghi entry theo batch vào các phân đoạn catalog.
5. Ghi lại lỗi, đường dẫn không truy cập được và số entry đã kiểm tra.
6. So sánh metadata với generation trước để xác định entry mới, thay đổi, missing hoặc cần hash.
7. Tính checksum có chọn lọc cho các tệp theo chính sách.
8. Xác minh manifest, số entry và checksum phân đoạn.
9. Công bố generation mới bằng manifest hoặc thao tác thay thế phù hợp.
10. Duy trì WatchService cho cập nhật tăng dần và chạy reconciliation định kỳ để sửa sai lệch.
11. Áp dụng retention cho generation cũ và tombstone sau khi snapshot mới đã được xác nhận.

Nếu hệ thống không thể chụp snapshot nhất quán, manifest nên ghi rõ đây là lần kiểm kê best-effort cùng thời điểm bắt đầu/kết thúc. Các quy trình backup hoặc restore cần dựa vào snapshot thực sự hoặc giao thức generation của ứng dụng khi yêu cầu tính nhất quán cao.

## Kết luận

Có thể kiểm kê một cây thư mục mà không đọc payload của mọi tệp bằng cách duyệt directory entries và lấy metadata qua BasicFileAttributes. Inventory nên lưu relative path, loại đối tượng, size, timestamp, generation và trạng thái truy cập; checksum chỉ được tính khi cần xác minh nội dung. Kết hợp snapshot catalog, cập nhật tăng dần bằng WatchService và reconciliation định kỳ giúp giảm I/O mà vẫn phát hiện được thay đổi. Cần nhớ metadata không phải bằng chứng toàn vẹn, WatchService không phải nhật ký bền vững và một lần duyệt thư mục không tự tạo snapshot giao dịch.
