# Quản lý tài nguyên trong toàn bộ thời gian đọc

Khi đọc dữ liệu, một chương trình không chỉ lấy các bản ghi từ file, cơ sở dữ liệu hay mạng. Nó còn **sở hữu hoặc mượn tài nguyên** để duy trì quá trình đọc: file descriptor, stream, socket, kết nối cơ sở dữ liệu, cursor, bộ giải mã ký tự, bộ đệm, đôi khi là transaction và trạng thái của bộ tiêu thụ sự kiện. Các tài nguyên này có vòng đời và giới hạn riêng. Nếu chúng bị đóng quá sớm, pipeline sẽ lỗi khi đọc tiếp; nếu bị giữ quá lâu, chương trình có thể cạn file handle, connection hoặc bộ nhớ, nhất là khi chạy đồng thời.

Bài học nằm trong chương **Đọc dữ liệu** của module **DATA_PROCESSING**. Mục tiêu là quản lý tài nguyên từ khi mở nguồn, đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp đến khi đóng hoặc hủy thao tác. Những nguyên tắc này áp dụng cho Java Collections, Stream API, batch, streaming và xử lý phân tán, kể cả lúc gặp lỗi, hết thời gian chờ hay cần điều tiết tải.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **ai sở hữu tài nguyên**, tài nguyên được mở lúc nào, cần sống đến khi nào và ai chịu trách nhiệm đóng.
2. Phân biệt vòng đời **tài nguyên I/O**, **bộ đệm dữ liệu** và **trạng thái xử lý**; tránh nhầm việc giải phóng bộ nhớ với đóng kết nối.
3. Dùng `try-with-resources` cho file, `BufferedReader`, stream có tài nguyên, JDBC `Connection`/`Statement`/`ResultSet`.
4. Ngăn rò rỉ khi đọc hết, dừng giữa chừng, xử lý lỗi, hủy tác vụ hoặc thử lại.
5. Thiết kế đọc theo lô và đọc liên tục có giới hạn bộ nhớ, có backpressure và có chỉ số quan sát.

## 2. Tài nguyên đọc là gì?

Các đối tượng Java có thể cùng xuất hiện trong một pipeline nhưng không có cùng yêu cầu quản lý:

| Đối tượng | Tài nguyên cần quản lý | Cách kết thúc |
|---|---|---|
| `InputStream`, `FileInputStream`, `BufferedReader` | File handle, bộ đệm, bộ giải mã | `close()`, ưu tiên `try-with-resources` |
| `Files.lines(path)` | File đang mở phía sau `Stream<String>` | Đóng `Stream` sau terminal operation |
| `Files.walk(path)`, `DirectoryStream` | Handle duyệt thư mục/file | Đóng sau khi duyệt, kể cả khi dừng sớm |
| `Connection`, `PreparedStatement`, `ResultSet` JDBC | Kết nối, statement/cursor, tài nguyên driver/DB | Đóng theo thứ tự phụ thuộc; trả connection về pool |
| HTTP response body dạng `InputStream` | Socket/connection, body chưa đọc hết | Đóng body hoặc hủy request theo API |
| Kafka consumer hoặc client đọc nguồn streaming | Network connection, subscription, buffer và trạng thái consumer | Đóng theo quy trình dừng của thư viện; xử lý offset/commit riêng |
| `List`, `HashMap`, `String` thuần trong bộ nhớ | Heap Java, không có handle I/O trực tiếp | Hết tham chiếu để GC thu hồi; giới hạn kích thước theo thiết kế |

**Không phải mọi `Stream<T>` đều giữ tài nguyên ngoài heap.** Stream tạo từ `List.stream()` thường không cần đóng; stream trả về từ `Files.lines()` hoặc `Files.walk()` **phải được đóng**, bởi nguồn mở file hoặc thư mục. Cần nhìn vào **cách tạo stream**, không suy đoán từ kiểu `Stream<T>` chung.

Một `InputStreamReader` hoặc `BufferedReader` bao quanh `InputStream` vẫn thuộc cùng một chuỗi tài nguyên. Đóng lớp bao ngoài thường đóng cả lớp bên trong. Vì vậy, xác định quyền sở hữu nguồn đầu vào trước khi tự ý bọc và đóng.

### Vòng đời điển hình

```mermaid
flowchart TD
    A[Bắt đầu đơn vị công việc] --> B[Mở hoặc mượn nguồn]
    B --> C[Khởi tạo bộ giải mã và bộ đệm]
    C --> D{Còn bản ghi?}
    D -->|Có| E[Đọc và kiểm tra bản ghi]
    E --> F[Đưa vào xử lý với bộ đệm có giới hạn]
    F --> D
    D -->|Hết| G[Đóng / trả nguồn]
    E -->|Lỗi hoặc hủy| H[Giải phóng nguồn trong finally]
    F -->|Lỗi hoặc hủy| H
    H --> I[Ghi nhận và quyết định retry]
    G --> J[Hoàn tất đơn vị công việc]
```

Quy tắc cốt lõi: **tài nguyên phải còn mở trong toàn bộ khoảng thời gian có thao tác đọc phụ thuộc vào nó, và phải được giải phóng trên mọi đường kết thúc**. Điều này bao gồm kết thúc thành công, gặp ngoại lệ, đọc một phần, timeout và hủy.

## 3. Quyền sở hữu tài nguyên và phạm vi sử dụng

Hãy trả lời bốn câu hỏi cho từng nguồn:

1. **Ai mở?** Hàm này, caller, framework hay pool?
2. **Ai dùng?** Dùng hoàn toàn trong một phương thức, hay kết quả lazy còn được dùng ở nơi khác?
3. **Ai đóng?** Chính nơi mở, đối tượng được chuyển giao quyền sở hữu, hay lifecycle callback của framework?
4. **Đóng khi nào?** Sau lần đọc cuối, khi kết thúc cửa sổ/lô, khi hủy hoặc khi lỗi?

Hai kiểu API cần được định nghĩa rõ:

- **Tài nguyên thuộc quyền sở hữu của phương thức:** phương thức mở nguồn, đọc hết phần cần dùng và đóng ngay trong cùng phạm vi.
- **Tài nguyên mượn từ caller:** caller tạo và quản lý vòng đời. Phương thức dùng nguồn trong phạm vi được phép, không tự đóng trừ khi hợp đồng API nói rõ việc chuyển giao quyền sở hữu.

Ví dụ một phương thức **tự mở file** nên tự đóng:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderOwnership {
    public static long countNonEmptyLines(Path path) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            long count = 0L;
            String line;
            while ((line = reader.readLine()) != null) {
                if (!line.isBlank()) {
                    count++;
                }
            }
            return count;
        } // reader.close() chạy kể cả khi readLine() ném IOException.
    }
}
```

Nếu API nhận sẵn `InputStream`, hợp đồng phải cho biết phương thức có được đóng nó không. Ví dụ hàm `parse(InputStream borrowed)` có thể **không** đóng nguồn nếu caller còn dùng; hãy đọc trực tiếp qua bộ giải mã không đóng hoặc dùng API truyền `Reader` do caller quản lý. Tránh để một wrapper bị đóng vô tình đóng luôn stream mà caller vẫn sở hữu.

### Thời điểm đóng phải theo thao tác đọc, không theo thời điểm tạo kết quả

Một thiết kế thường gặp là trả stream lazy từ phương thức:

```java
// Sai: trả về Stream dựa vào file đã bị đóng trước khi duyệt.
static java.util.stream.Stream<String> broken(Path path)
        throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank());
    }
}
```

Khi caller gọi `count()` hoặc `forEach()`, việc đọc mới xảy ra; lúc đó stream đã đóng. Thay bằng cách **xử lý trong phạm vi mở** hoặc thiết kế đối tượng kết quả có vòng đời `AutoCloseable` với hợp đồng đóng rõ ràng.

```java
// Đúng: nguồn mở trong suốt terminal operation.
static long countFiltered(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

Các phép trung gian như `map`, `filter`, `limit` chỉ xây dựng pipeline lazy; chúng không tự đóng file. Ngay cả `limit(10).toList()` cũng không thay thế `close()`.

## 4. `try-with-resources`: nền tảng của vòng đời an toàn

`try-with-resources` áp dụng cho đối tượng triển khai `AutoCloseable` (trong đó có `Closeable`). Java tự gọi `close()` khi rời khối, kể cả khi có `return` hoặc ném ngoại lệ. Khi có nhiều tài nguyên, chúng được đóng theo **thứ tự ngược với thứ tự khai báo**.

```java
try (InputStream input = Files.newInputStream(path);
     java.io.InputStreamReader decoder =
             new java.io.InputStreamReader(input, StandardCharsets.UTF_8);
     BufferedReader reader = new BufferedReader(decoder)) {
    // reader -> decoder -> input đều còn sống trong khối.
    System.out.println(reader.readLine());
} // Đóng reader rồi decoder rồi input; close lặp có thể xảy ra.
```

Trong thực tế chỉ cần khai báo và đóng wrapper ngoài cùng nếu wrapper **sở hữu** nguồn bên trong; khai báo nhiều lớp như trên chủ yếu để minh họa. Việc đóng nhiều lần phải được đánh giá theo hợp đồng của API; đừng giả định mọi `AutoCloseable` đều an toàn khi `close()` lặp.

**Lỗi khi đọc và lỗi khi đóng có thể cùng xảy ra.** Trong `try-with-resources`, lỗi chính của phần xử lý được giữ làm ngoại lệ chính; lỗi phát sinh lúc `close()` thường nằm trong `getSuppressed()`. Khi chẩn đoán thất bại cần xem cả hai, không chỉ stack trace đầu tiên.

```java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    // Logic đọc có thể ném IOException.
} catch (IOException ex) {
    System.err.println("Lỗi đọc hoặc đóng: " + ex.getMessage());
    for (Throwable suppressed : ex.getSuppressed()) {
        System.err.println("Lỗi lúc giải phóng: " + suppressed);
    }
    throw ex;
}
```

Tránh chỉ đóng ở cuối nhánh thành công:

```java
// Sai: nếu parse() ném ngoại lệ, reader không được đóng.
BufferedReader reader = Files.newBufferedReader(path);
parse(reader);
reader.close();
```

Với `try-with-resources`, logic dọn dẹp có thể được đánh giá riêng với retry. Không nuốt lỗi đóng nếu việc đóng thất bại có thể làm sai kỳ vọng vận hành, đặc biệt với tài nguyên có transaction hoặc trạng thái cần flush.

## 5. Ví dụ hoàn chỉnh: đọc theo dòng và tổng hợp bằng Java

Giả sử file UTF-8 có mỗi dòng một sự kiện, hai cột cách nhau bởi **tab**:

```text
A    1200
B    800
A    500
```

Trong file thực tế, giữa mã khách hàng và số tiền là một ký tự tab `\\t`; ví dụ minh họa dùng khoảng cách cho dễ nhìn. `amountCents` là số nguyên biểu diễn đơn vị tiền nhỏ nhất, tránh làm tròn bằng số thực.

Đoạn Java 17+ dưới đây đọc **từng dòng**, xác thực, chuẩn hóa và cộng tổng theo khách hàng. File luôn được đóng, kể cả khi dữ liệu lỗi hoặc tràn số.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;

public class FileAggregation {
    public static Map<String, Long> aggregateByCustomer(Path path)
            throws IOException {
        Map<String, Long> totals = new HashMap<>();

        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            long lineNumber = 0L;

            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue;
                }

                String[] fields = line.split("\\t", -1);
                if (fields.length != 2 || fields[0].isBlank()) {
                    throw new IOException(
                            "Sai định dạng tại dòng " + lineNumber);
                }

                String customer = fields[0].strip()
                        .toUpperCase(Locale.ROOT);
                try {
                    long amountCents = Long.parseLong(fields[1].strip());
                    totals.merge(customer, amountCents, Math::addExact);
                } catch (NumberFormatException | ArithmeticException ex) {
                    throw new IOException(
                            "Số tiền không hợp lệ tại dòng " + lineNumber,
                            ex);
                }
            }
        }

        return totals;
    }
}
```

Với ba sự kiện mẫu, map trả về có `A = 1700` và `B = 800`. Mỗi dòng chỉ hiện diện tạm thời, vì vậy thuật toán tránh giữ tất cả bản ghi trên heap. Tuy nhiên **map kết quả vẫn chiếm khoảng `O(D)` bộ nhớ**, với `D` là số khách hàng khác nhau; không nên mô tả cách đọc từng dòng là có bộ nhớ hằng số cho toàn bộ phép tổng hợp.

Ví dụ chủ động **fail-fast** nếu gặp dòng lỗi. Trong hệ thống thật, bạn cần chọn chính sách rõ ràng: dừng toàn bộ lô, chuyển bản ghi lỗi tới dead-letter/quarantine hay bỏ qua theo quy định; mỗi lựa chọn ảnh hưởng đến tổng kiểm chứng. Nếu xử lý lô lớn, có thể áp dụng flush theo batch hoặc tổng hợp từng phân vùng, nhưng phải bảo đảm kết quả đầu ra đã được ghi bền vững trước khi bỏ trạng thái trong bộ nhớ.

### Vì sao ví dụ sử dụng `BufferedReader`?

- Chủ động định nghĩa lúc mở và đóng file; dễ kiểm soát số dòng, điều kiện dừng và xử lý lỗi.
- Đọc tuần tự nên không cần gọi `Files.readAllLines()` để giữ toàn bộ nội dung trên heap.
- Gắn bộ giải mã `UTF-8` cố định để tránh phụ thuộc charset mặc định của máy.
- Có thể dừng có kiểm soát khi downstream chậm hoặc đạt ngưỡng bản ghi xử lý.

Định dạng ví dụ dùng tab không có escape. Nếu nguồn là CSV có dấu nháy, dấu phẩy trong trường hoặc bản ghi nhiều dòng, hãy dùng parser CSV đúng chuẩn; `String.split(",")` không xử lý an toàn các trường hợp đó.

## 6. Thời gian sống của Java Stream API

Java Stream API có cơ chế đánh giá lazy: việc gọi `filter` và `map` chưa nhất thiết đọc bản ghi. Chỉ khi thực hiện thao tác cuối như `forEach`, `collect`, `count` mới tiêu thụ stream.

| Cách làm | Vấn đề | Cách quản lý |
|---|---|---|
| `Files.lines(...).filter(...)` rồi bỏ qua | File có thể còn mở | Bọc toàn bộ việc tiêu thụ trong `try-with-resources` |
| `Files.lines(...).limit(10).toList()` | Dừng sớm vẫn cần đóng stream | Đóng stream ở cuối khối `try` |
| Trả `Stream<String>` từ `try` | Caller nhận stream đã đóng | Xử lý trước khi trả hoặc xác định API chuyển quyền sở hữu |
| `List<String>.stream()` | Chỉ đọc collection trong bộ nhớ | Không cần đóng vì không có nguồn I/O ngoài heap |
| `Files.walk(root)` | Giữ tài nguyên khi duyệt cây thư mục | Đóng stream kể cả khi ngắt giữa chừng |

Ví dụ đếm số dòng hợp lệ mà không giữ kết quả từng dòng:

```java
static long countValidEvents(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

Khi I/O lỗi **trong lúc thực hiện terminal operation** với `Files.lines()`, Java có thể phát sinh `UncheckedIOException` do ngoại lệ I/O bị bọc vào runtime exception. Hãy nắm rõ cơ chế ngoại lệ của API để không bỏ sót lỗi chỉ vì phương thức trả stream ban đầu thành công.

Đừng dùng `parallelStream()` như mặc định cho đọc file: việc chia tách nguồn, thứ tự, chi phí xử lý và thread-safety của consumer có thể làm hiệu năng hoặc tính đúng đắn tệ hơn. Sử dụng Java Stream API cũng không tự biến chương trình thành hệ thống xử lý streaming lâu dài có checkpoint và quản lý offset.

## 7. Đọc từ JDBC: giữ cursor và connection đúng phạm vi

Với truy vấn cơ sở dữ liệu, `ResultSet` thường chỉ đọc được khi statement và connection tương ứng còn sống. Nếu trả `ResultSet` ra ngoài sau khi đóng connection thì caller không còn nguồn hợp lệ để đọc tiếp.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class JdbcEventReader {
    public static long sumAmounts(DataSource dataSource)
            throws SQLException {
        String sql = "SELECT amount_cents FROM events";
        long total = 0L;

        try (Connection conn = dataSource.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setQueryTimeout(30); // giây; khả năng áp dụng do driver quyết định.
            stmt.setFetchSize(500);   // gợi ý cho driver; không đảm bảo streaming.

            try (ResultSet rs = stmt.executeQuery()) {
                while (rs.next()) {
                    total = Math.addExact(
                            total, rs.getLong("amount_cents"));
                }
            }
        }
        return total;
    }
}
```

Ví dụ dùng `long` và `Math.addExact` để phát hiện tràn số. `ArithmeticException` có thể phát sinh và tài nguyên vẫn được giải phóng qua `try-with-resources`.

**Những điểm cần hiểu trong JDBC:**

1. Đóng `ResultSet` trước, sau đó `Statement`, cuối cùng `Connection`. `try-with-resources` lồng nhau thể hiện rõ thứ tự phụ thuộc.
2. Nếu sử dụng **connection pool**, `conn.close()` thường trả kết nối về pool thay vì đóng kết nối vật lý; bỏ qua `close()` có thể làm cạn pool.
3. `setFetchSize(500)` là **hint**, không phải bảo đảm server-side cursor hoặc mức dùng RAM thấp. Driver, kiểu `ResultSet`, auto-commit và cấu hình database quyết định cách fetch thật sự. Phải kiểm chứng với driver đang triển khai.
4. `setQueryTimeout()` phụ thuộc driver và thường không bao quát toàn bộ thời gian xử lý downstream. Cần phối hợp giới hạn thời gian truy vấn, socket, transaction và vòng đời của job.
5. Đọc lâu có thể giữ transaction, snapshot, khóa hoặc connection quá lâu. Phân biệt **đọc tiếp từ cursor** với **đóng transaction**, và xem xét phân trang/keyset pagination hoặc trích xuất theo lô khi phù hợp.
6. Nếu dùng `ResultSet.getLong()`, giá trị SQL `NULL` có thể được trả về thành 0; dùng `rs.wasNull()` hoặc kiểu nullable khi quy tắc nghiệp vụ cần phân biệt.

Không nên đưa trực tiếp `ResultSet` sống sang thread khác hoặc lưu vào một collection để dùng sau khi đóng statement. Hãy chuyển từng hàng sang bản ghi dữ liệu (DTO/record) độc lập với cursor trước khi truyền qua ranh giới lifecycle.

### Phân trang khác với streaming cursor

| Chiến lược | Lợi ích | Giới hạn cần kiểm soát |
|---|---|---|
| Cursor/fetch theo trang của driver | Có thể đọc tuần tự qua một truy vấn | Connection/cursor tồn tại lâu; phụ thuộc driver |
| Phân trang `OFFSET ... LIMIT` | Dễ hình dung và giới hạn mỗi lần đọc | OFFSET lớn có thể chậm; dữ liệu thay đổi gây trùng/thiếu nếu không có snapshot ổn định |
| Keyset pagination `WHERE id > lastId ORDER BY id LIMIT n` | Thường phù hợp dữ liệu lớn với khóa sắp xếp có index | Cần khóa/tiêu chí sắp xếp ổn định và hiểu quy tắc cập nhật bản ghi |
| Đọc theo khoảng khóa/thời gian | Dễ chia batch, retry theo đơn vị nhỏ | Cần ranh giới không chồng/lọt, snapshot hoặc watermark phù hợp |

Lựa chọn phụ thuộc vào mô hình nhất quán dữ liệu, chi phí mở kết nối, độ dài batch và yêu cầu không bỏ sót/đếm lặp.

## 8. Dòng dữ liệu liên tục: tài nguyên sống lâu nhưng phải có giới hạn

Trong streaming, vòng đời nguồn không kết thúc sau một lệnh đọc file ngắn. Consumer, socket hoặc subscription có thể hoạt động nhiều giờ, nhưng từng **bản ghi**, **batch**, **cửa sổ** và **checkpoint** có vòng đời nhỏ hơn.

```text
Consumer mở
  ├─ poll batch 1 -> decode -> validate -> transform -> write -> commit
  ├─ poll batch 2 -> decode -> validate -> transform -> write -> commit
  ├─ ...
  └─ cancel / shutdown -> dừng nhận -> xử lý nốt hoặc hủy có kiểm soát
                            -> xử lý trạng thái/offset theo hợp đồng
                            -> đóng consumer
```

Những nguyên tắc quan trọng:

- **Không tích lũy không giới hạn:** giới hạn số bản ghi/byte đang chờ, số request đang chạy và số connection đồng thời.
- **Backpressure:** khi downstream bị nghẽn, tạm ngừng hoặc giảm tốc đọc nếu API cho phép. Queue không giới hạn chỉ chuyển áp lực từ nguồn vào heap.
- **Giữ tài nguyên theo phạm vi phù hợp:** connection hoặc cursor có thể sống trong một batch; state của cửa sổ có thể sống qua nhiều batch; tài nguyên mạng của consumer sống theo vòng đời job.
- **Hủy đúng cách:** truyền tín hiệu dừng, kết thúc hoặc hủy I/O đang chặn theo cơ chế API, quản lý interrupt, đóng nguồn trong `finally` hoặc callback đóng của framework.
- **Checkpoint/offset:** đóng consumer không đồng nghĩa dữ liệu đã xử lý xong. Chỉ commit offset/checkpoint khi trạng thái và đầu ra tương ứng đã đạt mức bền vững theo bảo đảm xử lý đã chọn.

Nếu một bản ghi lỗi, chính sách **retry, bỏ qua, chuyển dead-letter hoặc dừng** phải tương thích với cách commit offset. Ví dụ, commit offset trước khi ghi thành công đầu ra có thể làm mất sự kiện nếu tiến trình chết; ghi xong rồi retry khi chưa commit có thể tạo bản ghi trùng nếu sink không idempotent.

### Độ dài vòng đời ở hệ thống phân tán

Ở nhiều worker, một job có thể tạo hàng trăm file reader hoặc DB connection đồng thời. Dù từng reader được đóng đúng lúc, tổng số handle vẫn quá nhiều nếu mức **parallelism** lớn hơn khả năng của file system, server hoặc connection pool. Cần giới hạn mức song song bằng semaphore/pool và tránh mở toàn bộ nguồn trước khi worker thực sự được phép đọc.

Đối với thao tác `groupBy`, `join`, tổng hợp theo cửa sổ, tài nguyên I/O nên được tách khỏi **trạng thái nghiệp vụ**. Đóng file đầu vào không có nghĩa là đã ghi checkpoint hoặc có thể bỏ state của các cửa sổ còn mở.

## 9. Xử lý lỗi, retry và đóng trong mọi nhánh

Khi đọc dữ liệu có thể xảy ra lỗi ở các giai đoạn khác nhau:

| Giai đoạn | Ví dụ lỗi | Phản ứng nên thiết kế |
|---|---|---|
| Mở nguồn | Không có quyền, file không tồn tại, pool hết connection | Ghi rõ nguồn và nguyên nhân; retry nếu tạm thời |
| Đọc | Socket timeout, file bị cắt, cursor lỗi | Dừng/bảo toàn tiến độ; đóng và mở lại từ checkpoint |
| Giải mã | Ký tự sai charset, bản ghi malformed | Fail-fast hoặc chuyển bản ghi lỗi theo chính sách |
| Xử lý | Tràn số, thiếu trường, lỗi quy tắc nghiệp vụ | Không commit tiến độ cho dữ liệu chưa xử lý đúng |
| Ghi đầu ra | Sink lỗi hoặc downstream quá tải | Backpressure, retry và chống ghi trùng |
| Đóng nguồn | Lỗi `close()`, hủy request không thành công | Ghi nhận lỗi đóng; kiểm tra tài nguyên còn bị giữ |

### Mỗi lần retry phải có vòng đời tài nguyên riêng

```text
Attempt 1: mở -> đọc một phần -> lỗi -> đóng -> quyết định vị trí retry
Attempt 2: mở -> đọc lại từ offset/checkpoint -> xử lý -> đóng
```

Không tái sử dụng một `InputStream` đã đóng hoặc một `ResultSet` lỗi mà chưa có hợp đồng phục hồi rõ ràng. Với file, có thể lưu offset byte nhưng cần lưu ý charset đa byte, newline, nén và điểm bắt đầu bản ghi; thường an toàn hơn là checkpoint ở ranh giới record hoặc batch. Với database, phải xem xét snapshot và thứ tự ổn định; một truy vấn được chạy lại có thể thấy dữ liệu khác.

Retry có thể tạo **at-least-once** delivery, nên downstream cần cơ chế idempotency/deduplication khi nghiệp vụ yêu cầu. Một giao dịch nhiều nguồn/sink cần chính sách commit phù hợp; `try-with-resources` chỉ bảo đảm nỗ lực đóng tài nguyên, không bảo đảm rollback/commit nghiệp vụ đúng.

### Xử lý ngắt và hủy

Đối với thread xử lý I/O, không được giả định `Thread.interrupt()` sẽ hủy ngay mọi thao tác chặn: hành vi tùy loại stream, socket, driver và framework. Khi bắt `InterruptedException`, thường cần khôi phục cờ ngắt bằng `Thread.currentThread().interrupt()` sau khi dọn dẹp, trừ khi API đã định nghĩa cách khác. Ưu tiên các API có timeout, cancel hoặc close chủ động và thử nghiệm shutdown trên nguồn thực tế.

## 10. Bộ nhớ, bộ đệm và giới hạn tài nguyên

Đóng file không tự giải quyết rò rỉ heap. Trong một pipeline, ta cần quản lý **hai nhóm giới hạn**:

**Tài nguyên hệ điều hành và kết nối:** số file đang mở, connection mượn từ pool, socket, cursor, thread và thời gian chờ để mở nguồn.

**Tài nguyên dữ liệu trong heap và state:** số bản ghi đang đợi, byte của batch, map tổng hợp, state theo khóa/cửa sổ và kết quả join trung gian.

Giả sử một batch chứa tối đa 1.000 sự kiện và mỗi sự kiện được giới hạn 8 KiB sau giải mã, riêng vùng dữ liệu của batch có thể lên đến khoảng **8 MiB**, chưa tính overhead của Java object, chuỗi hoặc chỉ mục. Giới hạn chỉ theo **số bản ghi** chưa đủ nếu kích thước bản ghi có thể biến thiên mạnh. Nên giới hạn cả **số phần tử lẫn byte**, hoặc áp dụng quota theo nguồn.

Một số quyết định thực tiễn:

1. Đọc từng dòng hoặc từng record thay vì `readAllBytes()`/`readAllLines()` với nguồn lớn.
2. Chỉ giữ dữ liệu cần cho bước biến đổi hoặc nhóm hiện tại; sau khi ghi thành công thì giải phóng batch.
3. Với cardinality rất cao, map `groupBy` vẫn tăng theo số khóa; chọn phân vùng, spill ra đĩa hoặc lưu trạng thái ngoài heap nếu cần.
4. Hạn chế số tác vụ I/O đồng thời theo capacity của connection pool, file descriptor và giới hạn server.
5. Đặt timeout hợp lý cho thao tác mạng/DB và thời gian chờ ở downstream; đo thời gian nguồn bị giữ trong mỗi job.

## 11. Quan sát vận hành và kiểm chứng

Một pipeline có thể chạy đúng trên dữ liệu mẫu nhưng rò rỉ tài nguyên khi gặp lỗi hiếm. Hãy đo ít nhất:

| Nhóm quan sát | Chỉ số hữu ích | Dấu hiệu cần điều tra |
|---|---|---|
| File/socket | File descriptors/handles đang mở, kết nối mạng, lỗi mở/đóng | Số lượng tăng liên tục sau mỗi batch |
| Connection pool | Active, idle, waiting, acquisition latency, timeouts | Cạn connection dù throughput giảm |
| Đọc dữ liệu | Records/s, bytes/s, read latency, số lỗi decode | Nguồn đọc chậm, batch đọc treo |
| Backpressure | Queue depth, thời gian đợi, consumer lag | Downstream không theo kịp |
| JVM | Heap, GC pause, allocation, buffer size | Dung lượng tăng vì giữ record/batch quá lâu |
| Streaming state | Số khóa/cửa sổ, state size, checkpoint duration | State không được dọn sau khi cửa sổ hoàn tất |

Đối chiếu nghiệp vụ để phát hiện rò rỉ logic: **số bản ghi đọc = số bản ghi hợp lệ + số bản ghi lỗi/loại** theo quy tắc phân loại không chồng chéo; đầu ra sau lọc/tổng hợp phải khớp các bất biến của pipeline. Không thể chỉ dựa vào việc không có exception để kết luận dữ liệu đã được xử lý đủ.

### Kịch bản kiểm thử quan trọng

- File rỗng, một dòng, rất nhiều dòng; nguồn có ký tự Unicode và dữ liệu sai định dạng.
- Dừng đọc ngay sau bản ghi đầu tiên; chắc chắn tài nguyên được đóng.
- Lỗi đọc sau khi xử lý thành công một phần; xác minh không commit tiến độ sai.
- Lỗi ghi đầu ra; xác minh không giữ reader/connection vô hạn.
- Timeout và hủy job khi đang chờ I/O; kiểm tra pool/handle trở về mức ổn định.
- Chạy song song đủ nhiều tác vụ để chạm ngưỡng pool; xác minh backpressure thay vì mở thêm vô hạn.
- Retry sau khi đóng nguồn; so sánh số bản ghi và tính idempotent của sink.

Nếu API có lớp wrapper như `BufferedReader`, response stream hoặc ResultSet, nên sử dụng công cụ quan sát của chính pool/driver/file system để xác minh giải phóng thật sự; chỉ đo heap không thể phát hiện mọi rò rỉ handle.

## 12. Những sai lầm thường gặp

1. **Mở file trong một phương thức rồi trả stream lazy ra ngoài sau khi đóng file.** Vòng đời nguồn ngắn hơn thời gian tiêu thụ.
2. **Chỉ đóng sau lệnh xử lý cuối cùng.** Nếu có lỗi giữa chừng, `close()` không chạy.
3. **Cho rằng `limit()`, `findFirst()` hoặc `count()` tự đóng file.** Terminal operation kết thúc việc tiêu thụ, nhưng nguồn có tài nguyên vẫn cần đóng theo hợp đồng.
4. **Đóng tài nguyên của caller khi chỉ được mượn.** Dễ làm hỏng các thao tác tiếp theo.
5. **Giữ connection/cursor qua nhiều batch mà không có lý do.** Dễ làm cạn pool và tăng chi phí transaction/snapshot.
6. **Đọc theo lô nhưng lưu tất cả batch vào collection.** Vẫn có nguy cơ cạn heap dù I/O được đóng đúng.
7. **Mở nhiều nguồn cùng lúc bằng parallelism không giới hạn.** Quá tải hệ thống và downstream.
8. **Retry mà không xác định checkpoint/offset và tính idempotent.** Dễ bỏ sót hoặc nhân đôi bản ghi.
9. **Nuốt lỗi `close()` hoặc không kiểm tra suppressed exception.** Khó điều tra rò rỉ.
10. **Xem giải phóng I/O là tương đương commit nghiệp vụ.** Đóng nguồn không bảo đảm dữ liệu đầu ra đã bền vững.

## 13. Bài tập vận dụng

**Bài 1 — Phạm vi stream.** Xem đoạn code:

```java
static java.util.stream.Stream<String> read(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank());
    }
}
```

Giải thích vì sao caller có thể gặp lỗi khi gọi `forEach()`. Viết lại API thành phương thức trả `List<String>` nếu file nhỏ, hoặc phương thức nhận `Consumer<String>` và xử lý từng dòng khi file còn mở nếu file lớn.

**Bài 2 — Rò rỉ connection.** Một hệ thống có pool 20 connection. Mỗi request mở connection và chỉ đóng khi hoàn tất toàn bộ thao tác mạng với downstream. Khi downstream chậm, pool thường xuyên hết connection. Đề xuất ranh giới thực thi để đọc dữ liệu vào batch giới hạn, giải phóng JDBC sớm, rồi mới chờ downstream; phân tích thêm rủi ro dữ liệu thay đổi giữa các batch.

**Bài 3 — Retry an toàn.** Một consumer đọc 500 sự kiện, ghi thành công 300 rồi lỗi. Nêu rủi ro khi retry cả batch, khi commit offset trước khi ghi và khi commit sau khi ghi. Đề xuất chiến lược idempotency hoặc checkpoint theo nghiệp vụ.

**Bài 4 — Phân biệt giới hạn.** Một reader đóng file hoàn toàn nhưng bộ nhớ vẫn tăng theo mỗi batch. Hãy chỉ ra cách một `List` không giới hạn, `groupBy` cardinality cao hoặc state cửa sổ không được giải phóng tạo ra hiện tượng này.

**Bài 5 — Shutdown.** Một job đang đọc dữ liệu từ socket và bị yêu cầu dừng. Trình bày thứ tự dừng nhận bản ghi, quyết định xử lý phần còn tồn, commit tiến độ khi phù hợp và đóng kết nối. Cho biết vì sao chỉ gọi `Thread.interrupt()` không phải lúc nào cũng đủ.

## 14. Ghi nhớ

Với bất kỳ nguồn đọc nào, hãy thiết kế vòng đời theo công thức: **xác định quyền sở hữu → mở trong phạm vi nhỏ nhất đủ dùng → tiêu thụ toàn bộ thao tác phụ thuộc → giải phóng trên mọi nhánh → chỉ xác nhận tiến độ khi đầu ra/trạng thái đã an toàn**. `try-with-resources` là công cụ chủ đạo cho tài nguyên `AutoCloseable` trong Java, nhưng quản lý tài nguyên đầy đủ còn đòi hỏi giới hạn bộ đệm, số connection, backpressure, timeout, retry, checkpoint và kiểm chứng kết quả ở mức pipeline DATA_PROCESSING.
