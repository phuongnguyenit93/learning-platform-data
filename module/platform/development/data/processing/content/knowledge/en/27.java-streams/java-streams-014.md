# Đóng Stream có nguồn I/O bằng try-with-resources

## 1. Vấn đề: pipeline đã chạy xong nhưng tài nguyên vẫn có thể đang mở

Trong Java, **Stream API** giúp thiết kế pipeline xử lý dữ liệu qua các bước lọc, chuẩn hóa, biến đổi và tổng hợp. Tuy nhiên, cần phân biệt **luồng phần tử** (`Stream<T>`) với **tài nguyên I/O** (tệp, thư mục, kết nối...) cung cấp phần tử cho luồng đó.

Ví dụ, `Files.lines(path)` cho phép đọc từng dòng của tệp theo cách lười (*lazy*), phù hợp khi xử lý log hoặc dữ liệu lớn. Stream trả về giữ tài nguyên phục vụ việc đọc. Một phép toán kết thúc như `count()`, `collect()` hoặc `findFirst()` **không tự động gọi `close()`** cho Stream.

Nếu mở nhiều Stream từ tệp hoặc thư mục mà không đóng, ứng dụng có thể giữ các file descriptor/handle lâu hơn cần thiết, gây lỗi khi số lượng tài nguyên mở tăng hoặc gây khó khăn cho việc quản lý tệp trên một số hệ điều hành.

Mục tiêu của bài:

- Nhận diện Stream có nguồn I/O cần đóng, khác với Stream trên dữ liệu trong bộ nhớ.
- Dùng `try-with-resources` để đóng Stream cả khi pipeline kết thúc sớm hoặc phát sinh lỗi.
- Hiểu ai sở hữu tài nguyên khi Stream được tạo từ `Files` hoặc từ `BufferedReader`.
- Thiết kế phạm vi sử dụng Stream phù hợp với các bài toán xử lý file log, duyệt thư mục và tổng hợp dữ liệu.

## 2. Vì sao Stream có thể được dùng với try-with-resources?

`java.util.stream.BaseStream` kế thừa `AutoCloseable`; do đó các kiểu Stream như `Stream<T>`, `IntStream`, `LongStream` và `DoubleStream` đều có phương thức `close()`.

`try-with-resources` gọi `close()` khi rời khối `try`, bất kể nguyên nhân là xử lý bình thường, `return` hay ngoại lệ. Với Stream mà nguồn đăng ký thao tác dọn dẹp tài nguyên, việc đóng Stream sẽ thực hiện các thao tác ấy.

```mermaid
flowchart TD
    A["Files.lines(path): tạo Stream gắn với file"] --> B["filter / map / limit: xây pipeline lười"]
    B --> C["Terminal operation: count / collect / findFirst"]
    C --> D["Rời khối try-with-resources"]
    D --> E["close(): giải phóng tài nguyên I/O"]
    C -. "Bản thân terminal operation không tự gọi close()" .-> F["Cần khối try-with-resources"]
    F --> D
```

**Không phải mọi Stream đều cần quản lý tài nguyên bên ngoài.** Stream từ `List.stream()`, `Stream.of(...)` hay `IntStream.range(...)` thường chỉ làm việc trên dữ liệu trong bộ nhớ nên không cần đặt vào `try-with-resources`.

| Nguồn Stream | Ví dụ | Cần đóng gì? |
| --- | --- | --- |
| Đọc dòng từ tệp | `Files.lines(path)` | Đóng **Stream** trả về |
| Liệt kê thư mục | `Files.list(dir)` | Đóng **Stream** trả về |
| Duyệt cây thư mục | `Files.walk(root)`, `Files.find(...)` | Đóng **Stream** trả về |
| Dòng từ bộ đọc đã tạo riêng | `reader.lines()` | Đóng **BufferedReader** sở hữu nguồn I/O |
| Collection trong bộ nhớ | `items.stream()` | Thông thường không cần đóng |

Nguyên tắc: **đóng đối tượng được tài liệu API xác định là chủ sở hữu tài nguyên**. Chỉ vì một đối tượng có kiểu `Stream` không có nghĩa mọi tài nguyên được dùng để tạo nó đều tự động được đóng.

## 3. Mẫu chuẩn: đọc log bằng Files.lines

Giả sử file `application.log` có các dòng log; cần lấy tối đa 100 dòng lỗi đầu tiên, bỏ khoảng trắng ở hai đầu và trả về danh sách.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public final class LogReader {
    public static List<String> first100Errors(Path logPath) throws IOException {
        try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
            return lines
                    .map(String::trim)
                    .filter(line -> line.startsWith("ERROR"))
                    .limit(100)
                    .collect(Collectors.toList());
        }
    }
}
```

Diễn biến:

1. `Files.lines(...)` mở nguồn đọc và trả về `Stream<String>`.
2. `map`, `filter`, `limit` mô tả pipeline; dữ liệu được đọc khi `collect` thực thi.
3. `limit(100)` có thể kết thúc việc đọc **trước cuối tệp** nếu đã gặp đủ 100 dòng lỗi.
4. Khi `return` rời khối `try`, Java gọi `lines.close()`. Tài nguyên vẫn được đóng dù pipeline chỉ tiêu thụ một phần đầu vào.

Ví dụ sử dụng:

```java
Path logPath = java.nio.file.Paths.get("data/application.log");
List<String> errors = LogReader.first100Errors(logPath);
errors.forEach(System.out::println);
```

Ở đây chỉ **kết quả** `List<String>` đi ra khỏi phương thức. Stream đã được đóng trong phương thức, nên mã gọi không cần và cũng không thể tiếp tục đọc từ Stream đó.

### Trường hợp sai: gọi terminal operation rồi bỏ Stream

```java
// Không nên: terminal operation không bảo đảm đóng nguồn file.
long errorCount = Files.lines(logPath, StandardCharsets.UTF_8)
        .filter(line -> line.startsWith("ERROR"))
        .count();
```

Cách sửa:

```java
long errorCount;
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    errorCount = lines.filter(line -> line.startsWith("ERROR")).count();
}
```

Các pipeline sử dụng `findFirst()`, `anyMatch()`, `limit()` càng cần ràng buộc vòng đời rõ ràng vì chúng có thể dừng đọc rất sớm.

## 4. Duyệt thư mục: Files.list, Files.walk và Files.find

Không chỉ file nội dung, việc liệt kê **đường dẫn** cũng có thể giữ tài nguyên I/O. `Files.list` duyệt các mục trực tiếp trong một thư mục; `Files.walk` đi qua cây thư mục đến độ sâu được chỉ định; `Files.find` kết hợp duyệt cây với bộ lọc.

Ví dụ thu thập các đường dẫn `.csv` trong thư mục và tối đa hai cấp con:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public static List<Path> discoverCsvFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root, 2)) {
        return paths
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName().toString().endsWith(".csv"))
                .sorted()
                .collect(Collectors.toList());
    }
}
```

`Files.walk(root, 2)` gồm `root` (độ sâu 0), các mục trực tiếp (độ sâu 1) và các mục ở cấp con kế tiếp (độ sâu 2). Điều kiện `Files.isRegularFile` loại bỏ thư mục; `sorted()` giúp kết quả có thứ tự ổn định cho các đường dẫn được đọc.

**Lưu ý:** thư mục có thể thay đổi trong lúc duyệt; xử lý dữ liệu cần quyết định rõ có chấp nhận thay đổi đó hay phải dùng danh sách đầu vào được chốt trước. Việc đóng Stream chỉ giải phóng tài nguyên, không tạo ra một ảnh chụp nhất quán của hệ thống tệp.

## 5. Xử lý nhiều file: đóng cả Stream ngoài lẫn Stream trong

Một pipeline xử lý dữ liệu thực tế thường liệt kê các file rồi mở từng file để tổng hợp. Trong trường hợp này, **mỗi tài nguyên I/O có phạm vi đóng riêng**.

Ví dụ đếm tổng số dòng chứa `ERROR` ở các file `.log` trong một thư mục (không đi đệ quy):

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public static long countErrorsInLogs(Path directory) throws IOException {
    try (Stream<Path> files = Files.list(directory)) {
        return files
                .filter(Files::isRegularFile)
                .filter(path -> path.getFileName().toString().endsWith(".log"))
                .mapToLong(path -> {
                    try (Stream<String> lines =
                                 Files.lines(path, StandardCharsets.UTF_8)) {
                        return lines.filter(line -> line.contains("ERROR")).count();
                    } catch (IOException ex) {
                        // Lambda của mapToLong không khai báo checked exception.
                        throw new UncheckedIOException("Không đọc được: " + path, ex);
                    }
                })
                .sum();
    }
}
```

`files` sở hữu tài nguyên duyệt thư mục, còn mỗi `lines` sở hữu tài nguyên đọc một file. Khi tính xong mỗi `mapToLong`, Stream của file đó được đóng. Khi hoàn thành hoặc có lỗi, Stream của thư mục cũng được đóng.

Đừng đóng Stream ở trong hàm tạo rồi trả nó ra để xử lý ở ngoài:

```java
// Sai: Stream trả về đã bị đóng trước khi người gọi đọc.
public static Stream<String> brokenLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines;
    }
}
```

Nếu thiết kế API *phải* trả về Stream đọc lười, hãy **chuyển trách nhiệm đóng cho người gọi** và ghi rõ hợp đồng:

```java
// Người gọi có trách nhiệm đóng Stream được trả về.
public static Stream<String> openErrors(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8)
            .filter(line -> line.contains("ERROR"));
}

// Tại nơi gọi:
try (Stream<String> errors = openErrors(logPath)) {
    long count = errors.count();
    System.out.println(count);
}
```

Với phần lớn API xử lý batch, trả về `List`, `Map` hoặc giá trị tổng hợp sau khi đóng nguồn I/O sẽ đơn giản và ít rủi ro hơn.

## 6. Phân biệt Files.lines với BufferedReader.lines

Hai cách sau cùng cung cấp Stream các dòng văn bản, nhưng **đối tượng cần đóng khác nhau**.

**Cách A — Files.lines: đóng Stream.**

```java
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    System.out.println(lines.count());
}
```

**Cách B — Tạo BufferedReader: đóng Reader đã mở.**

```java
import java.io.BufferedReader;

try (BufferedReader reader =
             Files.newBufferedReader(logPath, StandardCharsets.UTF_8)) {
    long nonBlankLines = reader.lines()
            .filter(line -> !line.trim().isEmpty())
            .count();
    System.out.println(nonBlankLines);
}
```

`BufferedReader.lines()` tạo Stream dựa trên Reader; **đóng Stream này không mặc nhiên đồng nghĩa với đóng Reader**. Vì Reader được mở trực tiếp bằng `Files.newBufferedReader`, cách rõ ràng là đưa Reader vào `try-with-resources`. Nếu bọc một nguồn tùy chỉnh thành Stream, chỉ dùng `onClose(...)` khi cần khai báo chính xác việc dọn dẹp và đã xác định rõ quyền sở hữu tài nguyên.

## 7. Lỗi khi mở, đọc và đóng tài nguyên

Pipeline có nguồn I/O có thể thất bại ở nhiều thời điểm:

| Thời điểm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Mở nguồn | Tệp không tồn tại, không có quyền đọc | `Files.lines(...)` có thể ném `IOException` |
| Đang duyệt phần tử | Đọc lỗi giữa chừng, thư mục thay đổi | Một số API Stream I/O có thể bọc lỗi thành `UncheckedIOException` |
| Đóng nguồn | Đóng file hoặc close handler thất bại | Xem ngoại lệ được ném; khi đã có ngoại lệ chính, lỗi đóng có thể được lưu dưới dạng *suppressed exception* |

Ví dụ khi muốn báo lỗi đọc rõ ràng:

```java
try (Stream<String> lines = Files.lines(logPath, StandardCharsets.UTF_8)) {
    long count = lines.filter(line -> line.contains("ERROR")).count();
    System.out.println(count);
} catch (IOException ex) {
    System.err.println("Không mở được nguồn log: " + ex.getMessage());
} catch (UncheckedIOException ex) {
    System.err.println("Lỗi I/O khi đọc/đóng nguồn log: " + ex.getMessage());
}
```

Trong ví dụ trên cần thêm `import java.io.UncheckedIOException;`. Thực tế nên ghi log kèm nguyên nhân `ex` và quyết định dừng tác vụ, thử lại hoặc bỏ qua file theo chính sách xử lý lỗi của pipeline. Không nên bắt ngoại lệ rồi im lặng trả về dữ liệu thiếu mà không đánh dấu kết quả chưa đầy đủ.

`try-with-resources` vẫn cố gắng đóng tài nguyên khi phần thân `try` phát sinh ngoại lệ. Nếu cả xử lý và đóng đều lỗi, ngoại lệ từ lúc đóng thường xuất hiện trong `ex.getSuppressed()`, giúp giữ nguyên nguyên nhân chính khi chẩn đoán.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `Files.lines(...).count()` mà không đóng | File handle có thể còn mở | Đặt Stream trả về trong `try-with-resources` |
| Nghĩ `collect()` hoặc `forEach()` tự đóng Stream | Nhầm kết thúc tính toán với giải phóng tài nguyên | Đóng theo vòng đời nguồn I/O |
| Trả Stream từ bên trong khối `try-with-resources` | Người gọi nhận một Stream đã đóng | Trả kết quả đã tính hoặc chuyển rõ trách nhiệm đóng |
| Đóng Reader nhưng còn dùng Stream đọc từ Reader ở ngoài khối `try` | Pipeline cố đọc nguồn đã đóng | Thực hiện terminal operation khi Reader còn mở |
| Chỉ đóng Stream duyệt thư mục, quên Stream mở từng file | Rò rỉ tài nguyên ở tầng trong | Dùng `try-with-resources` cho từng nguồn được mở |
| Cho rằng `parallel()` sẽ tự quản lý đóng I/O | Tính song song không thay thế đóng tài nguyên | Thiết kế phạm vi `try` rõ ràng; cân nhắc giới hạn số file mở đồng thời |

## 9. Quy tắc áp dụng vào pipeline xử lý dữ liệu

1. **Xác định chủ sở hữu nguồn I/O:** Stream do `Files.lines/list/walk/find` trả về hay Reader/đối tượng khác đã mở nguồn?
2. **Mở tài nguyên ở phạm vi hẹp nhất có thể:** bọc Stream trong `try-with-resources` ngay nơi sẽ thực hiện terminal operation.
3. **Hoàn thành toàn bộ pipeline trong phạm vi còn mở:** bao gồm `filter`, `map`, `groupingBy`, `count`, `findFirst` và các phép xử lý khác.
4. **Đóng mọi nguồn mở thêm:** nếu một file được mở trong lambda xử lý từng đường dẫn, file đó cần khối `try-with-resources` riêng.
5. **Định nghĩa cách xử lý lỗi và kết quả thiếu:** phân biệt lỗi mở nguồn với lỗi khi đọc lười; đừng coi một phép tổng hợp bị ngắt vì lỗi là kết quả hoàn chỉnh.

Đối với module **DATA_PROCESSING**, quy tắc này là nền tảng khi ghép các thao tác chuẩn hóa, lọc, biến đổi, gom nhóm và tổng hợp bằng **Java Collections và Stream API**. Một pipeline có thể đúng về mặt tính toán nhưng vẫn không an toàn khi chạy batch trên hàng nghìn file nếu không quản lý vòng đời I/O. Ở hệ thống streaming hoặc phân tán, nguyên tắc quyền sở hữu tài nguyên vẫn quan trọng, dù cơ chế quản lý nguồn, cửa sổ thời gian, trạng thái và điều tiết tải có thể khác.

**Ghi nhớ:** *Terminal operation kết thúc một phép tính; `try-with-resources` kết thúc vòng đời tài nguyên.* Đối với Stream có nguồn I/O, cần chủ động bảo đảm cả hai.
