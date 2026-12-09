# Duyệt thư mục và đóng tài nguyên khi liệt kê tệp

Ứng dụng lưu trữ dữ liệu bằng tệp thường phải duyệt thư mục để tìm bản ghi, lập danh mục dữ liệu, chạy tác vụ bảo trì hoặc chuẩn bị bản sao lưu. Java NIO.2 cung cấp các API như `Files.list`, `Files.walk`, `Files.find` và `DirectoryStream` để thực hiện công việc này.

Điểm cần chú ý là việc liệt kê thư mục có thể giữ tài nguyên hệ thống mở trong lúc duyệt. Một `Stream<Path>` không chỉ là tập hợp đường dẫn đã nằm sẵn trong bộ nhớ: nó có thể đọc các mục theo nhu cầu và giữ một directory handle cho đến khi được đóng. Nếu quên đóng stream hoặc `DirectoryStream`, ứng dụng có thể giữ quá nhiều tài nguyên, gây lỗi mở tệp mới hoặc làm chậm tác vụ vận hành.

Sau bài học, người học có thể:

- Chọn `Files.list`, `Files.walk`, `Files.find` hoặc `DirectoryStream` theo phạm vi duyệt.
- Phân biệt liệt kê trực tiếp một thư mục với duyệt đệ quy cây thư mục.
- Đóng stream và directory handle bằng `try-with-resources`.
- Nhận biết lỗi xảy ra khi mở thư mục và lỗi phát sinh trong lúc duyệt.
- Xử lý symbolic link, độ sâu duyệt và cây thư mục lớn một cách có chủ đích.
- Thiết kế tác vụ liệt kê phù hợp với hệ thống lưu trữ dữ liệu bền vững.

## 1. Vì sao phải duyệt thư mục?

Một ứng dụng lưu mỗi bản ghi vào một tệp có thể tổ chức dữ liệu như sau:

    application-data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
        2025/
          11/
            customer-003.json
      temporary/
      backups/

Một số công việc thường cần liệt kê:

- Hiển thị các bản ghi có trong một thư mục.
- Tìm tất cả tệp JSON trong các thư mục con.
- Phát hiện tệp tạm còn sót lại sau khi ứng dụng gặp sự cố.
- Tính dung lượng dữ liệu theo nhóm hoặc theo thời gian.
- Tạo manifest liệt kê các tệp cần đưa vào bản sao lưu.
- Tìm các tệp cũ theo chính sách lưu giữ để lập kế hoạch dọn dẹp.

Liệt kê thư mục là thao tác quan sát cấu trúc tại một thời điểm. Trong lúc chương trình đang duyệt, một tiến trình khác có thể tạo, đổi tên hoặc xóa mục. Vì thế, danh sách nhận được không nên được xem như một snapshot giao dịch nhất quán nếu hệ thống tệp không cung cấp bảo đảm đó.

## 2. Các API liệt kê chính trong Java

Các API trong `java.nio.file` có phạm vi và kiểu sử dụng khác nhau:

| API | Phạm vi | Kết quả | Khi nên dùng |
| --- | --- | --- | --- |
| `Files.list(dir)` | Các mục trực tiếp trong một thư mục | `Stream<Path>` | Liệt kê một cấp |
| `Files.walk(start)` | Cây thư mục từ điểm bắt đầu | `Stream<Path>` | Duyệt đệ quy với pipeline Stream |
| `Files.find(start, depth, matcher, options...)` | Cây thư mục đến độ sâu chỉ định | `Stream<Path>` | Lọc theo đường dẫn và thuộc tính cơ bản |
| `Files.newDirectoryStream(dir)` | Các mục trực tiếp trong một thư mục | `DirectoryStream<Path>` | Duyệt từng mục bằng vòng lặp |
| `Files.walkFileTree(start, visitor)` | Cây thư mục theo callback | Kết quả duyệt và callback | Cần kiểm soát chi tiết từng giai đoạn duyệt |

`Files.list`, `Files.walk` và `Files.find` trả về stream có tài nguyên hệ thống cần được đóng. `DirectoryStream` cũng là tài nguyên phải đóng. `Files.walkFileTree` quản lý quá trình mở và đóng thư mục trong quá trình duyệt của lời gọi đó; người gọi không nhận một stream hoặc directory stream để tự giữ lại.

## 3. Liệt kê các mục trực tiếp bằng Files.list

`Files.list(directory)` tạo một `Stream<Path>` chứa các mục trực tiếp trong thư mục đã chỉ định. Phương thức không tự đi sâu vào thư mục con.

Ví dụ:

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    Path recordsDirectory = Path.of("application-data", "records");

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries.forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Không thể mở thư mục: " + e.getMessage());
    }

Khối `try-with-resources` bảo đảm `entries.close()` được gọi khi khối kết thúc bình thường hoặc khi có ngoại lệ. Việc đóng stream giải phóng tài nguyên thư mục mà thao tác liệt kê đang sử dụng.

### 3.1. Lọc tệp theo loại và phần mở rộng

Có thể kết hợp các phép lọc của Stream để chỉ xử lý những mục phù hợp:

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .filter(Files::isRegularFile)
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .forEach(System.out::println);
    }

`Files.isRegularFile(path)` mặc định đi theo symbolic link khi xác định loại đối tượng. Nếu muốn kiểm tra chính mục liên kết mà không đi theo liên kết, truyền `LinkOption.NOFOLLOW_LINKS`:

    import java.nio.file.LinkOption;

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .forEach(System.out::println);
    }

Phần mở rộng `.json` chỉ là quy ước tên. Nếu nội dung tệp quan trọng đối với nghiệp vụ, ứng dụng vẫn cần xác thực định dạng khi đọc.

### 3.2. Thứ tự và tính nhất quán

Thứ tự các mục do `Files.list` trả về không được bảo đảm. Nếu giao diện hoặc báo cáo cần thứ tự xác định, hãy sắp xếp:

    try (Stream<Path> entries = Files.list(recordsDirectory)) {
        entries
            .sorted()
            .forEach(System.out::println);
    }

Sắp xếp có thể yêu cầu lưu các phần tử trong bộ nhớ trước khi phát kết quả. Với thư mục rất lớn, hãy cân nhắc chi phí bộ nhớ và chỉ sắp xếp khi nghiệp vụ thực sự cần.

## 4. Duyệt đệ quy bằng Files.walk

`Files.walk(start)` duyệt cây thư mục bắt đầu từ `start`, bao gồm đường dẫn gốc và các mục con. Theo mặc định, độ sâu không bị giới hạn và symbolic link không được theo đuổi.

    import java.nio.file.LinkOption;

    Path storageRoot = Path.of("application-data", "records");

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Không thể bắt đầu duyệt cây: " + e.getMessage());
    }

Khác với `Files.list`, `Files.walk` đi qua các thư mục con. Điều này thuận tiện để tìm tất cả bản ghi bất kể chúng được phân vùng theo năm, tháng hoặc nhóm ID.

### 4.1. Giới hạn độ sâu

Overload `Files.walk(start, maxDepth, options...)` giới hạn số cấp duyệt. Độ sâu `0` chỉ gồm đường dẫn bắt đầu; độ sâu `1` gồm điểm bắt đầu và các mục trực tiếp của nó.

    try (Stream<Path> paths = Files.walk(storageRoot, 2)) {
        paths.forEach(System.out::println);
    }

Giới hạn độ sâu hữu ích khi cấu trúc thư mục có thể sâu bất thường hoặc tác vụ chỉ cần một số cấp nhất định. Nó cũng giúp giảm phạm vi công việc, nhưng không thay thế việc giới hạn số lượng mục hoặc thời gian chạy nếu dữ liệu có quy mô lớn.

### 4.2. Symbolic link khi duyệt cây

Mặc định, `Files.walk` không đi theo symbolic link. Nếu truyền `FileVisitOption.FOLLOW_LINKS`, quá trình duyệt có thể đi theo liên kết và đi ra ngoài cây thư mục bắt đầu. Liên kết vòng có thể gây lỗi `FileSystemLoopException`.

Chỉ bật `FOLLOW_LINKS` khi nghiệp vụ cần theo liên kết và đã có chính sách xử lý vòng lặp, quyền truy cập và ranh giới dữ liệu. Với kho bản ghi cần duyệt trong một vùng gốc xác định, mặc định không theo symbolic link thường dễ kiểm soát hơn.

## 5. Dùng Files.find khi cần thuộc tính

`Files.find(start, maxDepth, matcher, options...)` tương tự `Files.walk`, nhưng predicate nhận cả `Path` và `BasicFileAttributes`. Điều này tiện khi điều kiện lọc cần dựa trên loại đối tượng hoặc thuộc tính đã được đọc trong quá trình duyệt.

Ví dụ tìm các tệp JSON có kích thước lớn hơn 1 MiB:

    import java.nio.file.attribute.BasicFileAttributes;

    try (Stream<Path> largeJsonFiles = Files.find(
            storageRoot,
            Integer.MAX_VALUE,
            (path, attributes) ->
                attributes.isRegularFile()
                    && path.getFileName().toString().endsWith(".json")
                    && attributes.size() > 1024L * 1024L)) {
        largeJsonFiles.forEach(System.out::println);
    }

`Files.find` có thể tránh việc gọi thêm một số phương thức `Files` để đọc lại thuộc tính cơ bản trong predicate. Tuy nhiên, thuộc tính vẫn phản ánh trạng thái tại thời điểm hệ thống đọc nó; tệp có thể thay đổi sau đó.

Giá trị `Integer.MAX_VALUE` trong ví dụ cho phép duyệt đến độ sâu tối đa mà API biểu diễn. Nếu cấu trúc thư mục có độ sâu giới hạn theo nghiệp vụ, nên truyền giới hạn cụ thể để làm rõ phạm vi.

## 6. Duyệt một cấp bằng DirectoryStream

`Files.newDirectoryStream(directory)` mở một `DirectoryStream<Path>` để lặp qua các mục trực tiếp trong thư mục. Có thể dùng vòng lặp `for-each`:

    import java.io.IOException;
    import java.nio.file.DirectoryStream;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory)) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    } catch (IOException e) {
        System.err.println("Không thể liệt kê thư mục: " + e.getMessage());
    }

`DirectoryStream` là tài nguyên có thể đóng. Dùng `try-with-resources` giúp giải phóng nó ngay khi vòng lặp kết thúc hoặc khi có lỗi.

### 6.1. Lọc theo glob

Có thể truyền glob pattern để chỉ nhận tên phù hợp:

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory, "*.json")) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    }

Pattern được diễn giải theo cú pháp glob của nhà cung cấp hệ thống tệp. Ví dụ `*.json` thường khớp các tên kết thúc bằng `.json` trong chính thư mục đang duyệt. Nó không tự tìm trong các thư mục con.

Nếu cần predicate phức tạp hơn, có thể truyền `DirectoryStream.Filter<Path>`. Bộ lọc này có thể ném `IOException`, và lỗi cần được xử lý trong quá trình lặp.

### 6.2. Khi nào chọn DirectoryStream?

`DirectoryStream` phù hợp khi cần lặp từng mục một cách trực tiếp, dùng glob đơn giản hoặc tránh tạo pipeline Stream. Nó không tự duyệt đệ quy. Nếu cần đi sâu nhiều cấp, có thể kết hợp các thao tác theo cách có kiểm soát hoặc dùng `Files.walkFileTree`.

## 7. Đóng tài nguyên đúng cách

### 7.1. Stream liệt kê thư mục giữ tài nguyên

Stream thông thường có thể chỉ là pipeline xử lý dữ liệu trong bộ nhớ. Nhưng stream do `Files.list`, `Files.walk` và `Files.find` tạo ra có liên kết với tài nguyên hệ thống. Các phần tử thường được lấy theo nhu cầu khi pipeline chạy.

Do đó, gọi một terminal operation như `forEach`, `count`, `findFirst` hoặc `collect` không tự động đóng stream. Stream vẫn phải được đóng rõ ràng.

Mẫu đúng:

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        long fileCount = paths
            .filter(Files::isRegularFile)
            .count();
        System.out.println("Số tệp: " + fileCount);
    }

Mẫu dễ gây rò rỉ tài nguyên:

    Stream<Path> paths = Files.list(recordsDirectory);
    paths.forEach(System.out::println);
    // Stream chưa được đóng tại đây.

Nếu đoạn mã thứ hai được gọi lặp lại, các directory handle có thể bị giữ lại lâu hơn dự kiến. Trong một tiến trình chạy lâu, số lượng tài nguyên mở có thể tăng đến giới hạn của hệ điều hành.

### 7.2. Dùng try-with-resources

`Stream` và `DirectoryStream` đều có thể được quản lý bằng `try-with-resources`. Cơ chế này gọi `close()` tự động, kể cả khi thân khối ném ngoại lệ.

    try (Stream<Path> paths = Files.list(recordsDirectory)) {
        paths.filter(Files::isRegularFile)
            .forEach(this::processFile);
    }

Nếu có nhiều tài nguyên, có thể khai báo chúng trong cùng câu lệnh `try`:

    try (Stream<Path> paths = Files.walk(storageRoot);
         var log = Files.newBufferedWriter(logFile)) {
        paths.filter(Files::isRegularFile)
            .forEach(path -> writePath(log, path));
    }

Trong ví dụ thực tế, `writePath` cần xử lý hoặc chuyển đổi `IOException` phù hợp vì lambda của Stream không nhận trực tiếp checked exception. Khi nhiều tài nguyên được khai báo, Java đóng chúng theo thứ tự ngược với thứ tự mở.

### 7.3. Đóng sớm khi đã tìm thấy kết quả

Ngay cả khi chỉ cần phần tử đầu tiên, stream vẫn cần được đóng:

    Path firstJson;
    try (Stream<Path> paths = Files.walk(storageRoot)) {
        firstJson = paths
            .filter(Files::isRegularFile)
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .findFirst()
            .orElse(null);
    }

`findFirst()` dừng pipeline khi tìm thấy kết quả, nhưng việc dừng xử lý không đồng nghĩa với đóng tài nguyên. Khối `try` bảo đảm stream được đóng sau khi có kết quả.

### 7.4. onClose không thay thế try-with-resources

Stream hỗ trợ `onClose` để đăng ký hành động chạy khi stream được đóng. Nó không tự khiến stream đóng sau terminal operation:

    try (Stream<Path> paths = Files.list(recordsDirectory)
            .onClose(() -> System.out.println("Đã đóng stream"))) {
        paths.forEach(System.out::println);
    }

Thông báo chỉ xuất hiện khi `close()` được gọi; trong ví dụ, `try-with-resources` đảm nhận việc đó. Không dùng `onClose` như một cách thay thế quản lý vòng đời tài nguyên.

## 8. Xử lý lỗi khi mở và khi duyệt

Lỗi có thể xảy ra ở hai thời điểm khác nhau:

1. **Khi mở stream hoặc directory stream:** ví dụ thư mục không tồn tại, đường dẫn không phải thư mục hoặc tài khoản không có quyền truy cập. Lời gọi `Files.list`, `Files.walk`, `Files.find` hoặc `Files.newDirectoryStream` có thể ném `IOException`.
2. **Trong lúc duyệt:** hệ thống tệp có thể thay đổi hoặc một mục không thể truy cập. Với các stream liệt kê, lỗi I/O phát sinh trong lúc tiêu thụ stream có thể được bọc trong `UncheckedIOException`. Khi lặp `DirectoryStream`, lỗi I/O trong iterator có thể được bọc trong `DirectoryIteratorException`.

Ví dụ xử lý lỗi I/O trong pipeline:

    import java.io.UncheckedIOException;

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths.forEach(path -> {
            try {
                processFile(path);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        });
    } catch (UncheckedIOException e) {
        System.err.println(
            "Lỗi I/O trong khi duyệt: " + e.getCause().getMessage()
        );
    } catch (IOException e) {
        System.err.println(
            "Không thể bắt đầu hoặc đóng quá trình duyệt: " + e.getMessage()
        );
    }

Trong một ứng dụng thực tế, cần quyết định liệu một lỗi ở một tệp có làm dừng toàn bộ tác vụ hay chỉ ghi nhận lỗi rồi tiếp tục. Không nên âm thầm bỏ qua lỗi, đặc biệt khi đang tạo manifest backup hoặc kiểm tra tính toàn vẹn dữ liệu.

Với `DirectoryStream`, có thể xử lý riêng `DirectoryIteratorException` nếu cần lấy nguyên nhân I/O:

    import java.nio.file.DirectoryIteratorException;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(recordsDirectory)) {
        for (Path entry : entries) {
            processEntry(entry);
        }
    } catch (DirectoryIteratorException e) {
        IOException cause = e.getCause();
        System.err.println("Lỗi khi đọc mục thư mục: " + cause.getMessage());
    } catch (IOException e) {
        System.err.println("Không thể mở hoặc đóng thư mục: " + e.getMessage());
    }

`processEntry` trong ví dụ phải xử lý checked exception của riêng nó hoặc chuyển đổi theo chính sách của ứng dụng.

## 9. Duyệt cây lớn và kiểm soát chi phí

### 9.1. Stream được tiêu thụ theo pipeline

`Files.walk` và các API stream cho phép lọc, ánh xạ hoặc xử lý từng đường dẫn mà không cần chủ động tạo danh sách tất cả mục ngay từ đầu. Tuy vậy, thao tác như `sorted()` hoặc `collect(toList())` có thể cần lưu nhiều phần tử trong bộ nhớ.

Với kho dữ liệu lớn, ưu tiên xử lý từng mục:

    try (Stream<Path> paths = Files.walk(storageRoot)) {
        paths.filter(Files::isRegularFile)
            .forEach(this::enqueueForBackup);
    }

Nếu `enqueueForBackup` đưa mọi mục vào một hàng đợi không giới hạn, bộ nhớ vẫn có thể tăng. Cần cân nhắc giới hạn hàng đợi, xử lý theo lô hoặc dùng cơ chế back-pressure ở tầng ứng dụng.

### 9.2. Giới hạn phạm vi

Không nên duyệt toàn bộ một ổ đĩa hoặc thư mục dùng chung nếu tác vụ chỉ cần vùng dữ liệu của ứng dụng. Bắt đầu từ thư mục gốc được cấu hình, giới hạn độ sâu nếu có thể và lọc sớm theo loại hoặc quy ước tên.

Không dùng `Files.isRegularFile` hoặc `Files.size` trong pipeline mà không hiểu chi phí truy cập hệ thống tệp. Trên ổ mạng hoặc hệ thống tệp chậm, mỗi lần đọc thuộc tính có thể tạo thêm I/O.

### 9.3. Tránh giữ nhiều stream lồng nhau

Một lỗi thường gặp là mở stream cho nhiều thư mục rồi giữ tất cả để xử lý sau. Cách này dễ giữ quá nhiều directory handle. Nên hoàn thành và đóng stream của một thư mục trước khi chuyển sang thư mục tiếp theo, hoặc dùng `Files.walkFileTree` để thư viện điều phối việc mở/đóng khi duyệt.

### 9.4. Kết quả duyệt không phải snapshot

Nếu tiến trình khác đồng thời thêm hoặc xóa tệp, một lần duyệt có thể nhìn thấy một tập mục thay đổi tùy thời điểm và hệ thống tệp. Nếu nghiệp vụ cần danh sách nhất quán, hãy phối hợp với cơ chế khóa hoặc snapshot ở cấp ứng dụng/hệ thống lưu trữ. Chỉ riêng việc thu thập các `Path` vào một `List` không biến quá trình đọc thành snapshot nguyên tử.

## 10. Dùng Files.walkFileTree khi cần kiểm soát chi tiết

`Files.walkFileTree` sử dụng `FileVisitor<Path>` để gọi các phương thức tại từng giai đoạn duyệt. Đây là lựa chọn phù hợp khi cần:

- Xử lý trước khi vào một thư mục (`preVisitDirectory`).
- Xử lý từng tệp (`visitFile`).
- Phản ứng khi không thể truy cập một mục (`visitFileFailed`).
- Xử lý sau khi duyệt xong một thư mục (`postVisitDirectory`).
- Dừng duyệt, bỏ qua cây con hoặc tiếp tục theo kết quả trả về.

Ví dụ đếm các tệp thông thường và ghi nhận lỗi truy cập:

    import java.io.IOException;
    import java.nio.file.FileVisitResult;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.SimpleFileVisitor;
    import java.nio.file.attribute.BasicFileAttributes;

    public class DirectoryCountExample {
        static class CountingVisitor extends SimpleFileVisitor<Path> {
            private long fileCount;

            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attributes) {
                if (attributes.isRegularFile()) {
                    fileCount++;
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file,
                    IOException exception) {
                System.err.println(
                    "Không thể truy cập " + file + ": " + exception.getMessage()
                );
                return FileVisitResult.CONTINUE;
            }

            public long getFileCount() {
                return fileCount;
            }
        }

        public static void main(String[] args) throws IOException {
            Path storageRoot = Path.of("application-data", "records");
            CountingVisitor visitor = new CountingVisitor();
            Files.walkFileTree(storageRoot, visitor);
            System.out.println("Số tệp: " + visitor.getFileCount());
        }
    }

Visitor trên tiếp tục khi một mục không thể truy cập. Với tác vụ backup hoặc kiểm kê bắt buộc đầy đủ, chính sách có thể cần dừng hoặc đánh dấu kết quả là không hoàn chỉnh thay vì chỉ ghi log. Hãy chọn `CONTINUE`, `SKIP_SUBTREE` hoặc `TERMINATE` theo yêu cầu nghiệp vụ.

`walkFileTree` mặc định không theo symbolic link. Nếu truyền `FOLLOW_LINKS`, cần xử lý vòng lặp và lỗi duyệt liên kết. API này nhận trách nhiệm điều phối việc duyệt và giải phóng tài nguyên thư mục trong phạm vi lời gọi; không cần bọc một stream do nó trả về vì phương thức không trả về stream.

## 11. Ví dụ tổng hợp: tạo danh mục tệp bản ghi

Ví dụ sau liệt kê đệ quy các tệp JSON trong thư mục dữ liệu, chỉ in tệp thông thường và đóng stream ngay sau khi hoàn tất.

    import java.io.IOException;
    import java.io.UncheckedIOException;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    public class RecordCatalog {
        public static void printJsonFiles(Path storageRoot) throws IOException {
            Path recordsRoot = storageRoot.resolve("records");

            try (Stream<Path> paths = Files.walk(recordsRoot, 8)) {
                paths
                    .filter(path ->
                        Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
                    .filter(path ->
                        path.getFileName().toString().endsWith(".json"))
                    .forEach(System.out::println);
            } catch (UncheckedIOException e) {
                throw e.getCause();
            }
        }
    }

Phương thức giới hạn độ sâu ở tám cấp để tránh duyệt sâu ngoài cấu trúc dự kiến. Nó không theo symbolic link vì không bật `FOLLOW_LINKS`, và `NOFOLLOW_LINKS` trong phép kiểm tra tệp giúp không xử lý symbolic link như một tệp thông thường. Trong hệ thống thực tế, `storageRoot` cần đến từ cấu hình đã được xác thực; tác vụ tạo backup có thể cần thêm xử lý lỗi từng mục và ghi manifest.

## 12. Những nguyên tắc cần ghi nhớ

- `Files.list` chỉ liệt kê các mục trực tiếp; `Files.walk` và `Files.find` duyệt cây thư mục.
- `DirectoryStream` phù hợp với vòng lặp một cấp và hỗ trợ lọc glob.
- Stream do `Files.list`, `Files.walk` và `Files.find` trả về phải được đóng rõ ràng.
- Dùng `try-with-resources`; terminal operation không tự đóng stream.
- Đóng stream ngay cả khi đã dừng sớm bằng `findFirst`, `limit` hoặc một thao tác short-circuit khác.
- Mặc định `Files.walk` không theo symbolic link; chỉ bật `FOLLOW_LINKS` khi có chính sách xử lý vòng lặp và ranh giới.
- Thứ tự mục thư mục không được bảo đảm. Sắp xếp có chi phí bộ nhớ và thời gian.
- Phân biệt lỗi mở thư mục với lỗi I/O xảy ra trong khi tiêu thụ stream hoặc iterator.
- Với cây lớn, giới hạn phạm vi và tránh thu thập toàn bộ đường dẫn nếu không cần.
- Kết quả liệt kê có thể thay đổi khi tiến trình khác đồng thời sửa thư mục.
- Chọn `walkFileTree` khi cần kiểm soát trước/sau thư mục và xử lý lỗi từng mục.
- Với backup và kiểm tra toàn vẹn, phải ghi nhận trường hợp duyệt không đầy đủ; không báo thành công nếu đã bỏ sót tệp do lỗi truy cập.

Khi quản lý đúng vòng đời của stream và directory handle, ứng dụng có thể duyệt kho tệp ổn định trong thời gian dài. Đây là nền tảng cho các tác vụ lập danh mục, backup, phục hồi và bảo trì dữ liệu bền vững bằng Java.
