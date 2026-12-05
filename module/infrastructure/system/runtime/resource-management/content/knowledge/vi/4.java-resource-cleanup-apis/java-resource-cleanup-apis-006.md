# Đóng Stream có giữ tài nguyên như Files.lines và Files.walk

Trong Java, không phải mọi đối tượng `Stream` đều giữ tài nguyên bên ngoài. Tuy nhiên, một số API của `java.nio.file.Files` trả về Stream gắn với file hoặc thư mục đang mở. Các ví dụ quan trọng là `Files.lines`, `Files.list`, `Files.walk` và `Files.find`. Khi sử dụng chúng, gọi terminal operation như `forEach`, `count`, `findFirst` hoặc `collect` chỉ tiêu thụ dữ liệu; thao tác đó không tự động đóng tài nguyên nền.

Bài học này thuộc module **RUNTIME_RESOURCE_MANAGEMENT**, tập trung vào quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Đóng đúng các Stream có giữ tài nguyên giúp file descriptor và directory handle được giải phóng đúng lúc, đặc biệt khi duyệt cây thư mục lớn, xử lý file lâu hoặc kết thúc sớm do điều kiện lọc.

## 1. Vì sao một Stream có thể cần đóng?

Stream trong Java là một pipeline xử lý dữ liệu. Một pipeline thường gồm nguồn dữ liệu, các intermediate operation như `filter` và `map`, rồi terminal operation như `count` hoặc `forEach`.

Với nguồn dữ liệu trong bộ nhớ, chẳng hạn `list.stream()`, pipeline thường không sở hữu tài nguyên hệ điều hành cần đóng. Ngược lại, `Files.lines(path)` cần mở file để đọc; `Files.walk(path)` và `Files.list(path)` cần truy cập thư mục và có thể giữ các directory stream trong quá trình duyệt.

Các Stream này triển khai `AutoCloseable` thông qua `BaseStream`. Gọi `close()` sẽ chạy các close handler được đăng ký và giải phóng tài nguyên mà nguồn Stream quản lý. Vì vậy, chúng phải được đặt trong một scope có trách nhiệm đóng rõ ràng.

| Nguồn Stream | Dữ liệu được phát ra | Tài nguyên cần chú ý |
|---|---|---|
| `Files.lines(path)` | Mỗi dòng của file | File đang mở để đọc |
| `Files.list(directory)` | Các entry trực tiếp trong thư mục | Directory stream dùng để liệt kê |
| `Files.walk(start)` | Các đường dẫn trong cây thư mục | Directory stream được mở trong quá trình duyệt |
| `Files.find(start, depth, matcher)` | Các đường dẫn thỏa điều kiện | Directory stream và trạng thái duyệt |

Một điểm quan trọng: các phần tử được phát ra như `String` hoặc `Path` không phải tài nguyên mà Stream tự động đóng. `close()` đóng nguồn I/O và tài nguyên duyệt do API quản lý. Nếu mỗi phần tử là một tài nguyên riêng do ứng dụng tạo ra, ứng dụng vẫn phải quản lý vòng đời của phần tử đó.

## 2. Terminal operation không thay thế close()

Một hiểu lầm phổ biến là Stream tự đóng sau khi chạy xong terminal operation. Điều này không đúng với các Stream có tài nguyên nền.

Ví dụ sau đọc hết file nhưng không đóng Stream:

```java
long lineCount = Files.lines(path).count();
```

`count()` trả về kết quả, nhưng không có nghĩa file handle đã được đóng. Nếu đoạn code này chạy nhiều lần hoặc xử lý nhiều file, số file descriptor đang mở có thể tăng cho đến khi ứng dụng chạm giới hạn hệ điều hành.

Tương tự, thao tác ngắn mạch như `findFirst()`, `anyMatch()` hoặc `limit()` có thể dừng việc đọc sớm, nhưng không tự động gọi `close()`. Dừng tiêu thụ dữ liệu và kết thúc vòng đời nguồn dữ liệu là hai việc khác nhau.

```java
Optional<String> first = Files.lines(path)
        .filter(line -> line.contains("ERROR"))
        .findFirst();

// Stream nguồn vẫn cần được đóng.
```

Dùng try-with-resources để đóng Stream trên mọi đường thoát:

```java
try (Stream<String> lines = Files.lines(path)) {
    Optional<String> first = lines
            .filter(line -> line.contains("ERROR"))
            .findFirst();

    first.ifPresent(System.out::println);
}
```

Khi rời khỏi khối `try`, Java gọi `close()` kể cả khi thân khối kết thúc bình thường, ném exception hoặc trả về sớm. Đây là cách mặc định nên dùng với Stream được tạo từ API file.

## 3. Đóng Stream từ Files.lines

### 3.1. Đọc file theo từng dòng

`Files.lines(Path)` tạo một Stream đọc dòng theo cách lazy. Nội dung không nhất thiết được nạp toàn bộ vào heap ngay khi tạo Stream; dữ liệu được đọc khi pipeline tiêu thụ nó. Điều này phù hợp với file lớn, nhưng file sẽ tiếp tục được giữ mở cho đến khi Stream được đóng.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countLines(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    }
}
```

Nên chọn charset rõ ràng nếu định dạng file quy định encoding cụ thể. Overload `Files.lines(path)` dùng UTF-8; overload có `Charset` giúp thể hiện trực tiếp yêu cầu của ứng dụng.

### 3.2. Lọc và tổng hợp mà không giữ file lâu

Các phép toán trên Stream có thể được thực hiện bên trong scope của Stream:

```java
static long countErrorLines(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
                .filter(line -> line.contains("ERROR"))
                .count();
    }
}
```

Kết quả `long` được trả về sau khi pipeline hoàn tất; tài nguyên file được đóng trước khi phương thức kết thúc. Cách này đơn giản vì phương thức vừa mở vừa đóng nguồn dữ liệu trong cùng một scope.

### 3.3. Xử lý lỗi đọc

Có hai thời điểm có thể phát sinh lỗi:

- Khi gọi `Files.lines`, việc mở file có thể thất bại và ném `IOException`.
- Khi Stream được tiêu thụ, lỗi I/O xảy ra trong lúc đọc có thể được bọc trong `UncheckedIOException`.

Vì vậy, chỉ xử lý `IOException` tại thời điểm mở file là chưa đủ nếu ứng dụng cần phân loại lỗi đọc trong quá trình duyệt.

```java
static long countLinesSafely(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    } catch (UncheckedIOException e) {
        IOException cause = e.getCause();
        logReadFailure(path, cause);
        throw e;
    }
}
```

Ví dụ trên giữ nguyên lỗi dạng unchecked sau khi ghi log. Tùy hợp đồng của ứng dụng, có thể chuyển lỗi về một exception nghiệp vụ hoặc để caller xử lý. Điều quan trọng là khối try-with-resources vẫn đảm bảo Stream được đóng khi quá trình đọc thất bại.

### 3.4. Không tạo Stream chỉ để bỏ quên

Tránh gọi `Files.lines` trong biểu thức mà không giữ lại Stream để quản lý:

```java
// Không nên: không có scope đóng rõ ràng.
Files.lines(path).filter(this::isRelevant).forEach(this::handle);
```

Viết lại:

```java
try (Stream<String> lines = Files.lines(path)) {
    lines.filter(this::isRelevant)
         .forEach(this::handle);
}
```

Nếu một phương thức mở Stream, phương thức đó phải đóng Stream hoặc công khai rõ rằng ownership được chuyển cho caller. Không để việc đóng phụ thuộc vào garbage collector hay thời điểm JVM thu hồi đối tượng.

## 4. Đóng Stream từ Files.list, Files.walk và Files.find

### 4.1. Files.list: chỉ liệt kê entry trực tiếp

`Files.list(directory)` phát ra các entry ngay bên trong thư mục, không duyệt đệ quy toàn bộ cây thư mục.

```java
static List<Path> listRegularFiles(Path directory)
        throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        return entries
                .filter(Files::isRegularFile)
                .collect(Collectors.toList());
    }
}
```

Phương thức trả về một danh sách đã materialize. Khi `collect` hoàn tất và khối try kết thúc, directory stream được đóng. Danh sách chứa các đối tượng `Path`, không giữ directory stream đang mở.

### 4.2. Files.walk: duyệt đệ quy

`Files.walk(start)` tạo Stream duyệt cây thư mục từ đường dẫn bắt đầu. Việc duyệt diễn ra lazy; các thư mục được mở trong quá trình tiêu thụ. Stream có thể giữ nhiều directory stream trong lúc duyệt, vì thế cần đóng ngay khi không còn sử dụng.

```java
static List<Path> findLogFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName()
                        .toString()
                        .endsWith(".log"))
                .collect(Collectors.toList());
    }
}
```

Mặc định, `Files.walk` không theo symbolic link khi đi vào thư mục được liên kết. Nếu truyền tùy chọn `FileVisitOption.FOLLOW_LINKS`, ứng dụng cần xem xét liên kết vòng và lỗi `FileSystemLoopException`. Lựa chọn theo hay không theo symbolic link là quyết định về phạm vi dữ liệu và an toàn của phép duyệt.

### 4.3. Files.find: lọc bằng thuộc tính file

`Files.find` tương tự `Files.walk`, nhưng predicate nhận cả đường dẫn và `BasicFileAttributes`. Điều này hữu ích khi muốn kiểm tra thuộc tính đã được lấy trong quá trình duyệt mà không cần gọi thêm thao tác đọc metadata cho từng đường dẫn.

```java
static List<Path> findLargeFiles(Path root, long minBytes)
        throws IOException {
    try (Stream<Path> paths = Files.find(
            root,
            Integer.MAX_VALUE,
            (path, attributes) ->
                    attributes.isRegularFile()
                    && attributes.size() >= minBytes)) {
        return paths.collect(Collectors.toList());
    }
}
```

`Files.find` vẫn trả về Stream có giữ tài nguyên duyệt. Predicate chỉ quyết định phần tử nào được phát ra; nó không thay thế việc đóng Stream.

### 4.4. Short-circuit khi duyệt cây thư mục

Ví dụ sau chỉ cần tìm một file cấu hình đầu tiên:

```java
static Optional<Path> findFirstConfig(Path root)
        throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName()
                        .toString()
                        .equals("application.yml"))
                .findFirst();
    }
}
```

`findFirst()` có thể dừng duyệt trước khi đi hết cây. Khối try vẫn đóng Stream và các directory stream đang được quản lý. Điều này đặc biệt quan trọng với cây thư mục lớn hoặc khi file mục tiêu thường xuất hiện sớm.

## 5. Pipeline lazy và thời gian giữ tài nguyên

Stream dùng lazy evaluation cho intermediate operation. Những lời gọi như `filter`, `map`, `sorted` hoặc `peek` thường chỉ mô tả pipeline; chúng chưa nhất thiết đọc hết nguồn dữ liệu.

Ví dụ:

```java
Stream<String> lines = Files.lines(path);
Stream<String> errors = lines.filter(line -> line.contains("ERROR"));
// File vẫn đang mở; pipeline chưa được tiêu thụ hoặc đóng.
```

Nếu pipeline được giữ trong một field, cache hoặc callback để dùng về sau, file có thể bị giữ mở lâu hơn dự kiến. Thời gian giữ tài nguyên không chỉ phụ thuộc vào thời gian chạy terminal operation, mà còn phụ thuộc vào thời điểm Stream được tạo và đóng.

Nên áp dụng các nguyên tắc:

- Mở Stream càng gần nơi tiêu thụ càng tốt.
- Đặt việc tiêu thụ trong cùng một try-with-resources.
- Tránh lưu Stream từ `Files.lines` hoặc `Files.walk` vào field dùng chung.
- Tránh trả pipeline chưa đóng qua nhiều tầng mà không quy định rõ ownership.
- Khi chỉ cần kết quả tổng hợp hoặc danh sách, materialize kết quả bên trong scope rồi đóng Stream.
- Với thao tác short-circuit, vẫn đóng Stream ngay sau khi có kết quả.

Một Stream có thể không bao giờ được tiêu thụ nếu nhánh logic thay đổi hoặc một exception xảy ra trước terminal operation. Do đó, tạo Stream đã mở tài nguyên rồi mới quyết định có dùng hay không là cách dễ gây rò rỉ. Nếu điều kiện cho phép, hãy kiểm tra điều kiện trước khi gọi `Files.lines` hoặc `Files.walk`.

## 6. Trả Stream từ một phương thức: ai sở hữu?

Đôi khi API cần trả Stream để caller tự quyết định cách lọc hoặc tổng hợp. Khi đó, phương thức tạo Stream đã mở tài nguyên và phải chuyển ownership cho caller một cách rõ ràng.

```java
/**
 * Mở file và trả về Stream.
 * Caller chịu trách nhiệm đóng Stream được trả về.
 */
static Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
```

Caller phải đóng:

```java
try (Stream<String> lines = openLines(path)) {
    process(lines.filter(line -> !line.isBlank()));
}
```

Không nên đóng Stream ngay trong phương thức trả về, vì caller sẽ nhận một Stream đã đóng. Cũng không nên âm thầm giữ Stream trong một registry để đóng sau, trừ khi API được thiết kế như một resource manager có vòng đời riêng.

Nếu API chỉ nhận Stream để xử lý đồng bộ và không sở hữu nó, hãy mô tả rõ hợp đồng mượn:

```java
static long countNonBlank(Stream<String> lines) {
    // Hàm tiêu thụ Stream nhưng không gọi close().
    return lines.filter(line -> !line.isBlank()).count();
}

try (Stream<String> lines = Files.lines(path)) {
    long count = countNonBlank(lines);
}
```

Ở đây caller vẫn sở hữu Stream và đóng nó. Việc tiêu thụ Stream trong hàm không chuyển ownership tự động.

Nếu một phương thức nhận Stream rồi lưu nó để xử lý sau, hợp đồng không còn là mượn đồng bộ thông thường. Cần chuyển giao ownership và xác định bên nào đóng khi công việc thành công, lỗi, bị từ chối hoặc bị hủy.

## 7. Đóng Stream khi xử lý bất đồng bộ

Không được mở Stream trong một scope ngắn rồi gửi nó sang worker nếu scope đó đóng trước khi worker hoàn tất.

Ví dụ sai:

```java
try (Stream<String> lines = Files.lines(path)) {
    executor.submit(() -> lines.forEach(this::process));
}
// Stream có thể đã đóng trước khi worker bắt đầu.
```

Cách thường an toàn hơn là truyền `Path` sang worker và để worker tự mở, tự đóng Stream trong phạm vi thực thi:

```java
Future<Long> result = executor.submit(() -> {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
                .filter(line -> line.contains("ERROR"))
                .count();
    }
});
```

Cách này giúp vòng đời file gắn với vòng đời xử lý của worker. Nếu thao tác mở Stream thất bại, task báo lỗi qua Future; nếu đọc thất bại, try-with-resources vẫn đóng Stream.

Nếu bắt buộc phải chuyển một Stream đã mở sang worker, phải coi đó là chuyển giao ownership. Caller chỉ ngừng chịu trách nhiệm sau khi executor xác nhận task được chấp nhận. Worker đóng Stream sau khi hoàn tất. Nếu submit bị từ chối, caller đóng Stream. Nếu task có thể bị loại bỏ khỏi queue trước khi chạy hoặc bị hủy trước khi bắt đầu, cơ chế quản lý task phải giải phóng Stream; không thể chỉ dựa vào `finally` bên trong task vì task có thể không chạy.

Trong phần lớn tình huống, truyền `Path` hoặc dữ liệu đã materialize sẽ dễ quản lý hơn truyền một Stream đang giữ file mở qua ranh giới bất đồng bộ.

## 8. Close handler và Stream được bọc

`BaseStream.onClose` cho phép đăng ký hành động được gọi khi Stream được đóng. Đây là cơ chế hữu ích khi xây dựng một wrapper cần dọn thêm tài nguyên liên quan.

```java
try (Stream<String> lines = Files.lines(path)
        .onClose(() -> metrics.increment("file_stream_closed"))) {
    consume(lines);
}
```

Khi try-with-resources gọi `close()`, close handler đã đăng ký được thực thi. Việc đăng ký handler không tự động làm Stream đóng khi terminal operation hoàn tất. Nó chỉ bổ sung công việc cho thời điểm đóng thực sự.

Nếu wrapper tạo nhiều tài nguyên, hãy bảo đảm một lần đóng Stream sẽ dọn tất cả tài nguyên thuộc wrapper theo đúng thứ tự. Nếu close handler có thể ném exception, cần cân nhắc cách lỗi cleanup tương tác với lỗi xử lý chính. try-with-resources giữ exception chính và ghi nhận exception phát sinh trong lúc đóng dưới dạng suppressed exception.

Có thể xem suppressed exception khi cần chẩn đoán:

```java
try (Stream<String> lines = Files.lines(path)) {
    consume(lines);
} catch (IOException e) {
    for (Throwable suppressed : e.getSuppressed()) {
        logCleanupFailure(suppressed);
    }
    throw e;
}
```

Lưu ý rằng lỗi đọc trong lúc tiêu thụ có thể là `UncheckedIOException`, trong khi lỗi mở file hoặc lỗi đóng có thể được thể hiện theo hợp đồng exception tương ứng. Hãy ghi nhận cả lỗi xử lý lẫn lỗi cleanup thay vì bỏ qua một trong hai.

## 9. Khi nào nên dùng API khác Stream?

Stream tiện cho xử lý pipeline, nhưng không phải lúc nào cũng là API phù hợp nhất.

### Files.readAllLines hoặc Files.readString

Nếu file nhỏ và ứng dụng thực sự cần toàn bộ nội dung trong bộ nhớ, `Files.readAllLines` hoặc `Files.readString` có thể đơn giản hơn. Các phương thức này thực hiện đọc trong lời gọi và trả về dữ liệu đã materialize, nên caller không nhận một Stream đang giữ file mở.

Đổi lại, heap phải đủ chỗ cho nội dung và các đối tượng được tạo ra. Với file lớn, đọc toàn bộ có thể gây áp lực heap hoặc tăng thời gian GC. Chọn giữa đọc toàn bộ và đọc theo Stream dựa trên kích thước file, giới hạn bộ nhớ và cách xử lý dữ liệu.

### DirectoryStream

`Files.newDirectoryStream` trả về `DirectoryStream<Path>`, cũng là tài nguyên phải đóng. Dùng try-with-resources tương tự:

```java
try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.log")) {
    for (Path entry : entries) {
        process(entry);
    }
}
```

API này phù hợp khi muốn duyệt entry theo iterator và dùng glob filter. Không được bỏ qua `close()` chỉ vì nó không có tên là Stream.

### Files.walkFileTree

Khi cần kiểm soát chi tiết quá trình duyệt, xử lý trước/sau mỗi thư mục hoặc quyết định tiếp tục/bỏ qua cây con, `Files.walkFileTree` với `FileVisitor` có thể phù hợp hơn:

```java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) throws IOException {
        if (attrs.isRegularFile()) {
            process(file);
        }
        return FileVisitResult.CONTINUE;
    }
});
```

API này không trả về Stream để caller phải đóng. Việc duyệt đồng bộ kết thúc trong lời gọi `walkFileTree`; các lỗi được báo qua `IOException` và callback của visitor. Nó vẫn thực hiện I/O và có thể mở directory stream nội bộ, nhưng API quản lý vòng đời duyệt trong thời gian lời gọi chạy.

## 10. Tác động đến tài nguyên runtime

Không đóng Stream từ `Files.lines`, `Files.list`, `Files.walk` hoặc `Files.find` có thể gây ảnh hưởng vượt ra ngoài đoạn code tạo Stream.

**File descriptor tăng:** mỗi file đang mở tiêu thụ một file descriptor. Khi số descriptor tiến gần giới hạn process hoặc container, thao tác mở file/socket mới có thể thất bại.

**Directory handle tồn tại lâu:** một phép duyệt cây thư mục có thể giữ các directory stream trong quá trình xử lý. Nếu pipeline bị giữ lại hoặc kết thúc sớm mà không close, tài nguyên duyệt có thể tồn tại lâu hơn cần thiết.

**Tích lũy khi tải đồng thời:** một request có thể chỉ mở một Stream, nhưng hàng trăm hoặc hàng nghìn request đồng thời có thể giữ lượng lớn file và directory handle. Thời gian giữ càng dài, số tài nguyên đang mở trung bình càng tăng.

**Áp lực heap và GC:** Stream pipeline và các phần tử trung gian có thể tạo object; tuy nhiên, đóng Stream chủ yếu giải phóng tài nguyên I/O mà nguồn quản lý, không thay thế việc tối ưu allocation hoặc giải phóng các object còn được tham chiếu.

Nên theo dõi:

| Nhóm | Chỉ số hoặc tín hiệu | Ý nghĩa |
|---|---|---|
| File descriptor | Số descriptor đang mở, lỗi mở file | Phát hiện file/socket handle tích lũy |
| Stream đang hoạt động | Số Stream mở, số lần đóng, thời gian sống | Phát hiện thiếu close hoặc scope quá dài |
| Directory traversal | Số phép duyệt đồng thời, thời gian duyệt, lỗi I/O | Phát hiện duyệt quá nhiều hoặc giữ directory handle lâu |
| Thread và task | Số task chờ, task đang đọc, thời gian xử lý | Phát hiện tài nguyên bị giữ trong lúc chờ |
| JVM/container | Heap, allocation rate, CPU, memory limit | Đánh giá chi phí xử lý và tác động tổng thể |

Một cảnh báo hữu ích không chỉ đếm số Stream được tạo. Hãy so sánh số Stream mở và đóng, số file descriptor theo thời gian, mức đồng thời và thời gian xử lý. Một khoảng chênh lệch tăng liên tục giữa mở và đóng là dấu hiệu cần điều tra.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi `Files.lines(path).count()` trực tiếp | File có thể còn mở sau terminal operation | Đưa Stream vào try-with-resources |
| Cho rằng `findFirst()` tự đóng | Directory/file handle còn được giữ | Đóng Stream dù pipeline short-circuit |
| Tạo Stream rồi chỉ dùng một nhánh điều kiện | Stream mở nhưng không được tiêu thụ hoặc đóng | Kiểm tra điều kiện trước khi mở, hoặc luôn dùng try-with-resources |
| Trả Stream mà không nói ownership | Caller không biết có phải đóng không | Ghi rõ caller chịu trách nhiệm close |
| Đóng Stream trong phương thức chỉ mượn | Caller nhận Stream đã đóng | Tách hợp đồng mượn và nhận ownership |
| Gửi Stream sang executor rồi đóng ở caller | Worker đọc tài nguyên đã đóng | Worker tự mở/đóng bằng Path hoặc chuyển ownership đúng |
| Chỉ đặt cleanup trong thân task | Task bị loại bỏ trước khi chạy không được dọn | Bổ sung cleanup cho task bị bỏ hoặc hủy trước khi chạy |
| Chỉ bắt IOException khi mở file | Bỏ sót lỗi I/O trong lúc tiêu thụ Stream | Xử lý cả UncheckedIOException |
| Dùng đọc toàn bộ cho file lớn | Heap tăng mạnh, GC nặng | Dùng Stream có scope đóng rõ ràng hoặc API duyệt phù hợp |

## 12. Quy trình thực hành và kiểm thử

Khi viết code dùng các API Stream của `Files`, hãy kiểm tra theo thứ tự:

1. Xác định nguồn Stream có mở file hoặc directory handle hay không.
2. Chọn thành phần chịu ownership: phương thức tạo Stream, caller hay worker bất đồng bộ.
3. Đặt điểm mở và điểm đóng trong cùng một scope dễ nhìn thấy.
4. Bảo đảm terminal operation, short-circuit, exception và return sớm đều đi qua đường đóng.
5. Nếu trả Stream, ghi rõ caller phải đóng; nếu nhận Stream, ghi rõ API mượn hay nhận ownership.
6. Nếu xử lý bất đồng bộ, ưu tiên truyền `Path` để worker tự mở/đóng; nếu chuyển Stream, xử lý cả rejection và task bị loại bỏ trước khi chạy.
7. Chọn API thay thế nếu cần toàn bộ dữ liệu trong heap hoặc cần điều khiển traversal chi tiết.
8. Quan sát số file descriptor và thời gian giữ tài nguyên trong kiểm thử tải.

Các trường hợp nên có trong kiểm thử:

- Đọc file thành công và xác minh Stream được đóng.
- File không tồn tại hoặc không có quyền đọc.
- Lỗi xảy ra trong lúc đọc, không chỉ lúc mở.
- Terminal operation short-circuit như `findFirst` hoặc `anyMatch`.
- Exception phát sinh trong consumer hoặc predicate.
- Stream được trả cho caller và caller đóng đúng hợp đồng.
- Task bất đồng bộ được chấp nhận, bị từ chối hoặc bị hủy trước khi chạy.
- Duyệt cây thư mục lớn và kết thúc sớm.
- Lặp lại thao tác trên nhiều file để quan sát số file descriptor có trở về mức nền hay không.

Có thể tạo Stream giả với `onClose` để kiểm tra close handler đã chạy:

```java
AtomicBoolean closed = new AtomicBoolean();

try (Stream<String> stream = Stream.of("a", "b")
        .onClose(() -> closed.set(true))) {
    stream.findFirst();
}

if (!closed.get()) {
    throw new AssertionError("Stream was not closed");
}
```

Đây là kiểm tra hợp đồng đóng ở mức đơn vị. Đối với API file thật, nên bổ sung kiểm thử tích hợp và quan sát tài nguyên hệ điều hành, bởi việc close handler chạy không tự nó chứng minh mọi tài nguyên bên ngoài đều được giải phóng như mong muốn.

## 13. Checklist khi review code

- [ ] Mọi Stream tạo từ `Files.lines`, `Files.list`, `Files.walk` hoặc `Files.find` đều có chủ thể chịu trách nhiệm đóng.
- [ ] Stream được đóng bằng try-with-resources hoặc một cơ chế quản lý vòng đời tương đương.
- [ ] Không giả định terminal operation hoặc short-circuit tự đóng Stream.
- [ ] API trả Stream ghi rõ caller phải đóng.
- [ ] API nhận Stream ghi rõ chỉ mượn hay nhận ownership.
- [ ] Pipeline lazy không giữ file hoặc directory handle lâu hơn cần thiết.
- [ ] Lỗi mở file và lỗi I/O khi tiêu thụ đều được xử lý.
- [ ] Task bất đồng bộ không sử dụng Stream sau khi scope của caller đã đóng.
- [ ] Rejection, cancellation, shutdown và task bị loại khỏi queue có đường cleanup.
- [ ] Kiểm thử tải xác nhận số file descriptor và directory handle không tăng liên tục.

Đóng đúng Stream có giữ tài nguyên là một phần nhỏ nhưng quan trọng của quản lý runtime. Khi ownership được xác định rõ và việc đóng gắn với scope thực thi, ứng dụng tránh được file descriptor bị rò rỉ, directory handle tồn tại quá lâu và lỗi sử dụng tài nguyên sau khi đóng. Điều này giúp các API I/O của Java vận hành ổn định hơn dưới tải đồng thời và trong các tác vụ kéo dài.

