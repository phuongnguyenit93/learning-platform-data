# Đọc từ collection, tệp, truy vấn hoặc nguồn sự kiện

## 1. Mục tiêu và vị trí của bước đọc dữ liệu

Trong một pipeline **DATA_PROCESSING**, bước đọc dữ liệu là nơi dữ liệu bên ngoài đi vào hệ thống xử lý. Cùng một logic chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp có thể nhận đầu vào từ nhiều loại nguồn:

- **Collection trong bộ nhớ**: danh sách, tập hợp, bản đồ hoặc các đối tượng đã được ứng dụng nạp sẵn.
- **Tệp**: CSV, TSV, JSON Lines, Parquet hoặc các tệp được lưu trên ổ đĩa hay hệ thống lưu trữ đối tượng.
- **Truy vấn dữ liệu**: cơ sở dữ liệu quan hệ thông qua JDBC, kho dữ liệu hoặc một API truy vấn.
- **Nguồn sự kiện**: message broker, event log, change data capture (CDC) hoặc luồng phát dữ liệu liên tục.

Công việc của bước đọc không đơn thuần là lấy được dữ liệu. Bộ đọc còn phải xác định **đọc cái gì, từ thời điểm nào, với phiên bản lược đồ nào, theo thứ tự nào, lặp lại có an toàn không**, và khi dữ liệu sai hoặc nguồn tạm lỗi thì xử lý như thế nào.

Sau bài học, người học có thể:

1. Chọn cách đọc phù hợp giữa Java Collections/Stream API, tệp, truy vấn và luồng sự kiện.
2. Phân biệt nguồn **hữu hạn** (bounded) và **không hữu hạn** (unbounded); hiểu sự khác nhau giữa thao tác đọc và xử lý theo luồng.
3. Viết mã Java đọc dữ liệu có kiểm soát tài nguyên, kiểm tra định dạng và chuyển đổi về mô hình chung.
4. Thiết kế đọc theo lô, đọc tăng dần và đọc theo sự kiện với các quy tắc về offset, checkpoint, retry và idempotency.
5. Kiểm chứng số lượng và tính đúng đắn của bản ghi trước khi đưa vào các bước transform, group, join hoặc aggregate.

## 2. Đặt hợp đồng đọc trước khi chọn API

Giả sử hệ thống tiếp nhận giao dịch để tính tổng tiền theo khách hàng. Bất kể nguồn nào, tầng đọc cần tạo ra một mô hình nội bộ nhất quán:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime) {}
~~~

**Hợp đồng ví dụ**: mỗi sự kiện có `eventId` duy nhất; `amount` là giá trị thập phân theo đơn vị tiền chính, không âm; `currency` là mã tiền tệ; `eventTime` là thời điểm sự kiện theo UTC. Nếu hợp đồng bên ngoài sử dụng cent, millisecond hoặc tên trường khác, tầng đọc phải chuyển đổi có chủ đích.

| Khía cạnh hợp đồng | Câu hỏi bắt buộc |
| --- | --- |
| Phạm vi | Toàn bộ dữ liệu, một khoảng thời gian, một partition hay thay đổi mới? |
| Kiểu dữ liệu và schema | Trường nào bắt buộc; đơn vị, null, enum, phiên bản và mặc định được hiểu ra sao? |
| Tính nhất quán | Có cần ảnh chụp dữ liệu tại một thời điểm hay chấp nhận bản ghi thay đổi khi đang đọc? |
| Thứ tự | Có cần sắp xếp theo khóa/thời gian hay chỉ cần một tập bản ghi? |
| Trùng lặp và thiếu hụt | Nguồn có thể trả lại cùng bản ghi hoặc bỏ sót bản ghi trong trường hợp nào? |
| Giới hạn tài nguyên | Dữ liệu có thể nằm trọn trong RAM không; bộ đọc có cần phân trang/giới hạn tải? |
| Truy vết | Ghi được tên tệp, dòng, khóa truy vấn, topic/partition/offset hoặc thời gian đọc không? |
| Xử lý lỗi | Lỗi định dạng, lỗi tạm thời và nguồn bị ngắt được retry, cách ly hay dừng ở đâu? |

Đọc một bản ghi thành công **chưa** bảo đảm nó sẽ được xử lý đúng một lần. Để đạt tính đúng đắn, cần xét cả phương thức ghi kết quả, khử trùng lặp và khả năng chạy lại.

### 2.1. Bounded, unbounded và batch, streaming

- **Nguồn bounded** có ranh giới kết thúc rõ, chẳng hạn một `List` hoặc một tệp hoàn chỉnh.
- **Nguồn unbounded** có thể tiếp tục nhận dữ liệu không giới hạn, chẳng hạn một topic sự kiện.
- **Batch** xử lý một tập dữ liệu theo đợt có điểm hoàn thành. Batch cũng có thể lấy dữ liệu từ nguồn unbounded bằng cách cố định một khoảng offset hoặc thời gian.
- **Streaming** xử lý dữ liệu từng phần khi dữ liệu đến. Không phải cứ dùng `java.util.stream.Stream` là có streaming liên tục: Java Stream API thường duyệt một nguồn hữu hạn và không tự cung cấp checkpoint, watermark hay cơ chế giao nhận sự kiện.

~~~mermaid
flowchart LR
    A["Collection"] --> E["Đọc và giải mã"]
    B["Tệp"] --> E
    C["Truy vấn"] --> E
    D["Nguồn sự kiện"] --> E
    E --> F["Kiểm tra và chuẩn hóa"]
    F --> G["Lọc / biến đổi / join"]
    G --> H["Nhóm / tổng hợp / ghi kết quả"]
    E --> I["Lỗi định dạng, lỗi nguồn"]
    F --> I
    I --> J["Retry / quarantine / DLQ"]
~~~

Ranh giới giữa **đọc và chuẩn hóa** đặc biệt hữu ích: một bộ chuyển đổi phiên bản dữ liệu có thể được dùng lại cho đầu vào từ tệp lịch sử, cơ sở dữ liệu và luồng sự kiện.

## 3. Đọc dữ liệu từ Java Collections

Collection là nguồn đơn giản nhất khi các đối tượng đã có trong RAM. `List` bảo toàn thứ tự phần tử; `Set` biểu diễn tập hợp không trùng theo quy tắc `equals/hashCode`; `Map` truy cập theo khóa và không tự bảo đảm cùng thứ tự giữa các kiểu triển khai.

### 3.1. Duyệt và xử lý bằng Stream API

Ví dụ sử dụng Java 17 trở lên:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class CollectionReadExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("p-1", "c-1", new BigDecimal("12.50"), "USD",
                    Instant.parse("2026-11-29T01:00:00Z")),
            new Payment("p-2", "c-2", new BigDecimal("5.00"), "USD",
                    Instant.parse("2026-11-29T01:01:00Z")),
            new Payment("p-3", "c-1", new BigDecimal("7.25"), "USD",
                    Instant.parse("2026-11-29T01:02:00Z"))
        );

        Map<String, BigDecimal> totalByCustomer = payments.stream()
            .filter(p -> p.amount().signum() >= 0)
            .collect(Collectors.groupingBy(
                Payment::customerId,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));

        System.out.println(totalByCustomer);
        // {c-1=19.75, c-2=5.00} (thứ tự khóa không được bảo đảm)
    }
}
~~~

Luồng xử lý gồm các bước **source → filter → group → aggregate**. `stream()` chỉ tạo một cách duyệt; các thao tác như `filter`, `map` là trung gian và được thực thi khi có thao tác kết thúc như `collect`. Một `Stream` đã tiêu thụ không được tái sử dụng.

Trong ví dụ trên, bộ lọc loại các giá trị âm nhằm minh họa thao tác; trong pipeline sản xuất, **giá trị không hợp lệ nên được đếm và cách ly theo chính sách**, không âm thầm bỏ qua. Nếu có nhiều loại tiền, phải nhóm theo cả **customerId** và **currency**, tránh cộng USD với EUR.

### 3.2. Khi nào cách đọc này phù hợp?

Collection thích hợp cho dữ liệu đã được tải sẵn, danh mục nhỏ, dữ liệu giả lập, unit test, batch quy mô vừa hoặc bước trung gian sau một truy vấn đã giới hạn kết quả. Nó không tự giải quyết vấn đề đọc vài chục triệu bản ghi từ một nguồn bên ngoài.

Những điểm cần kiểm soát:

- **Bộ nhớ**: toàn bộ Collection thường đã ở RAM. `stream()` không làm giảm dung lượng các phần tử đã được lưu.
- **Tính thay đổi**: nếu một luồng khác sửa `ArrayList` trong lúc duyệt, kết quả có thể không ổn định hoặc phát sinh `ConcurrentModificationException`. Cần snapshot, đồng bộ hoặc cấu trúc dữ liệu phù hợp.
- **Tính thứ tự**: `HashMap` và `HashSet` không cam kết thứ tự duyệt ổn định. Nếu cần, sắp xếp tường minh hoặc dùng cấu trúc hỗ trợ thứ tự.
- **Song song**: `parallelStream()` không mặc định nhanh hơn; tránh side effect trên biến dùng chung và cân nhắc thread pool, thứ tự, khối lượng công việc.
- **Nguồn lặp**: duyệt Collection nhiều lần có thể được, nhưng kết quả thay đổi nếu Collection bị cập nhật giữa các lượt.

Có thể tạo snapshot bằng `List.copyOf(collection)` khi không có phần tử null, song đây chỉ là **bản sao nông (shallow copy)**: đối tượng con có thể vẫn thay đổi nếu chúng có trạng thái mutable.

## 4. Đọc dữ liệu từ tệp

Tệp là nguồn phổ biến của batch: export CSV/TSV, nhật ký JSON Lines, dữ liệu lịch sử hoặc file ingest từ hệ thống khác. Trước khi đọc, cần biết **đường dẫn, mã hóa ký tự, định dạng, delimiter, schema, quy tắc header và liệu tệp đã ghi xong hay chưa**.

### 4.1. Chọn API đọc tệp trong Java

| API | Phù hợp | Cần chú ý |
| --- | --- | --- |
| `Files.readAllLines(path, UTF_8)` | Tệp nhỏ, mẫu thử | Nạp tất cả dòng vào bộ nhớ |
| `Files.newBufferedReader(...)` | Đọc tuần tự, có thể gắn số dòng và xử lý lỗi từng dòng | Phải đóng reader bằng try-with-resources |
| `Files.lines(path, UTF_8)` | Pipeline lazy qua Stream API | Stream mang tài nguyên I/O, phải đóng; lỗi I/O trong lúc duyệt có thể xuất hiện dưới dạng `UncheckedIOException` |
| `Files.newInputStream(...)` | Dữ liệu nhị phân, giải nén hoặc thư viện parser riêng | Quản lý buffer, bộ giải mã và việc đóng stream |
| Thư viện định dạng (CSV, Parquet, Avro, JSON) | Định dạng có quy tắc escape, schema hoặc nhị phân | Chọn parser đúng định dạng và kiểm tra tương thích schema |

Không dùng `String.split(",")` như một CSV parser tổng quát: dữ liệu như `"Hà Nội, Việt Nam"` hoặc trường chứa dấu xuống dòng trong dấu ngoặc kép cần parser hiểu quy tắc trích dẫn. Ví dụ tiếp theo dùng **TSV đơn giản** với hợp đồng xác nhận **không có tab hoặc xuống dòng bên trong trường**.

### 4.2. Ví dụ đọc TSV theo dòng và xử lý từng bản ghi

Giả sử file `payments.tsv` có nội dung UTF-8:

~~~text
event_id	customer_id	amount	currency	event_time
p-1	c-1	12.50	USD	2026-11-29T01:00:00Z
p-2	c-2	5.00	USD	2026-11-29T01:01:00Z
p-3	c-1	7.25	USD	2026-11-29T01:02:00Z
~~~

Thay vì gom tất cả vào một `List`, phương thức sau đọc và chuyển từng dòng cho callback. Mỗi dòng cần chính xác năm trường; trường thiếu hoặc sai định dạng sẽ làm batch dừng và nêu số dòng để điều tra.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.HashMap;
import java.util.Map;
import java.util.function.Consumer;

public class TsvReaderExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    static Payment parseRow(String line, long lineNumber) {
        String[] fields = line.split("\t", -1); // Giữ cả trường rỗng
        if (fields.length != 5 ||
            fields[0].isBlank() || fields[1].isBlank() ||
            fields[3].isBlank()) {
            throw new IllegalArgumentException(
                "Invalid fields at line " + lineNumber);
        }

        try {
            BigDecimal amount = new BigDecimal(fields[2]);
            if (amount.signum() < 0 || amount.scale() > 2) {
                throw new IllegalArgumentException(
                    "Invalid amount at line " + lineNumber);
            }
            return new Payment(
                fields[0], fields[1], amount, fields[3],
                Instant.parse(fields[4])
            );
        } catch (NumberFormatException | DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "Invalid value at line " + lineNumber, ex);
        }
    }

    static void readTsv(Path path, Consumer<Payment> onPayment)
            throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String header = reader.readLine();
            if (!"event_id\tcustomer_id\tamount\tcurrency\tevent_time"
                    .equals(header)) {
                throw new IllegalArgumentException("Unexpected TSV header");
            }

            String line;
            long lineNumber = 1;
            while ((line = reader.readLine()) != null) {
                lineNumber++;
                if (line.isBlank()) {
                    continue; // Quy định của ví dụ: cho phép dòng trống
                }
                onPayment.accept(parseRow(line, lineNumber));
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Map<String, BigDecimal> totals = new HashMap<>();
        readTsv(Path.of("payments.tsv"), payment ->
            totals.merge(payment.currency(), payment.amount(),
                    BigDecimal::add)
        );
        System.out.println(totals); // {USD=24.75}
    }
}
~~~

Đây là ví dụ **fail-fast**, thích hợp khi yêu cầu dữ liệu phải sạch tuyệt đối: lỗi xuất hiện sau vài dòng có thể khiến quá trình đã cập nhật bộ tổng hợp trong bộ nhớ nhưng chưa hoàn tất. Với pipeline có ghi ra database hoặc hệ thống khác, cần **transaction, staging hoặc sink idempotent** để việc chạy lại không gây ghi một phần hay nhân đôi kết quả.

Đối với khối lượng lớn, có thể áp dụng chính sách **quarantine theo dòng**: ghi thông tin `fileId`, `lineNumber`, lý do lỗi và bản ghi đã che dữ liệu nhạy cảm, đồng thời tăng bộ đếm lỗi. Chỉ tiếp tục khi tỷ lệ lỗi nằm trong ngưỡng nghiệp vụ cho phép. Không tự động bỏ hàng lỗi mà không có chỉ số đối soát.

### 4.3. Tính nguyên vẹn của tệp và đọc tăng dần

Một vấn đề độc lập với parser là **thời điểm tệp sẵn sàng**. Nếu đọc tệp trong lúc hệ thống khác còn đang ghi, chương trình có thể thấy tệp bị cắt cụt và không biết đó là lỗi hay kết thúc dữ liệu. Các cách thường dùng:

1. Writer ghi vào tên tạm, hoàn tất ghi và đóng tệp, rồi đổi tên thành tệp sẵn sàng theo quy ước của hệ thống lưu trữ.
2. Dùng manifest hoặc marker `_SUCCESS` để liệt kê chính xác các file thuộc batch.
3. Ghi checksum, kích thước và số bản ghi dự kiến để đối chiếu trước khi xử lý.
4. Gắn `fileId`, thời điểm ingest và trạng thái xử lý để tránh xử lý lại cùng file ngoài ý muốn.

Với kho lưu trữ đối tượng hoặc hệ thống phân tán, quy tắc rename có thể khác filesystem cục bộ; nên dựa vào manifest/commit protocol mà nền tảng hỗ trợ.

Khi đọc nhiều tệp, thứ tự `Files.list()` không mặc nhiên có ý nghĩa nghiệp vụ. Hãy dùng manifest, tên phân vùng hoặc sắp xếp theo quy tắc đã công bố. Cần định nghĩa cách xử lý tệp trùng tên, tệp đến muộn và tệp được nạp lại.

## 5. Đọc dữ liệu từ truy vấn

Truy vấn cơ sở dữ liệu phù hợp khi cần lọc theo điều kiện, truy xuất một tập dữ liệu có cấu trúc, join với bảng nguồn hoặc lấy snapshot phục vụ batch. Trong Java, **JDBC** cho phép đọc qua `Connection`, `PreparedStatement` và `ResultSet`.

### 5.1. Ví dụ JDBC duyệt từng hàng

Giả sử bảng `payments` có các cột:

- `event_id`, `customer_id`: chuỗi.
- `amount`: kiểu thập phân chính xác.
- `currency`: chuỗi.
- `event_time`: `TIMESTAMP WITH TIME ZONE` hoặc kiểu tương đương do JDBC driver hỗ trợ.

Ví dụ đọc khoảng `[from, to)`, sử dụng tham số ràng buộc thay vì nối chuỗi SQL trực tiếp:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.function.Consumer;

public class JdbcReaderExample {
    record Payment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime) {}

    static void readPayments(Connection connection,
                             Instant from,
                             Instant to,
                             Consumer<Payment> onPayment)
            throws SQLException {
        String sql = """
            SELECT event_id, customer_id, amount, currency, event_time
            FROM payments
            WHERE event_time >= ? AND event_time < ?
            ORDER BY event_time, event_id
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {
            statement.setObject(1,
                OffsetDateTime.ofInstant(from, ZoneOffset.UTC));
            statement.setObject(2,
                OffsetDateTime.ofInstant(to, ZoneOffset.UTC));
            statement.setFetchSize(500); // Gợi ý, phụ thuộc driver
            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    BigDecimal amount = rs.getBigDecimal("amount");
                    OffsetDateTime time = rs.getObject(
                        "event_time", OffsetDateTime.class);
                    Payment payment = new Payment(
                        rs.getString("event_id"),
                        rs.getString("customer_id"),
                        amount,
                        rs.getString("currency"),
                        time.toInstant()
                    );
                    onPayment.accept(payment);
                }
            }
        }
    }
}
~~~

`onPayment` được gọi lần lượt cho từng hàng, nên ví dụ **không tự tạo danh sách chứa tất cả dữ liệu**. Tuy nhiên, JDBC driver vẫn có thể tải trước nhiều hàng: `setFetchSize`, cấu hình cursor, transaction và khả năng stream thực tế **phụ thuộc driver, cơ sở dữ liệu và chế độ kết nối**. Cần kiểm tra tài liệu driver đang dùng.

`OffsetDateTime` giả định kiểu thời gian có offset hoặc khả năng ánh xạ tương đương. Nếu cột lưu thời gian địa phương không có timezone, phải định nghĩa múi giờ tại ranh giới đọc; không tự xem mọi giá trị là UTC.

### 5.2. Giới hạn phạm vi, phân trang và đọc tăng dần

Đọc toàn bảng bằng `SELECT *` mỗi lần chạy dễ gây quá tải hệ nguồn. Một chiến lược đơn giản hơn là **watermark tăng dần** theo `updated_at` hoặc `event_time`. Tuy nhiên, chỉ nhớ timestamp lớn nhất có thể **bỏ sót** các hàng trùng timestamp hoặc hàng đến muộn.

Một kiểu **keyset pagination** với cặp khóa tăng dần có dạng (cú pháp ví dụ, tùy hệ CSDL):

~~~sql
SELECT event_id, customer_id, amount, currency, event_time
FROM payments
WHERE event_time > :last_time
   OR (event_time = :last_time AND event_id > :last_id)
ORDER BY event_time, event_id
LIMIT :batch_size;
~~~

Muốn phân trang đúng, cần bảo đảm cặp `(event_time, event_id)` xác định thứ tự ổn định và duy nhất trong phạm vi đọc. Việc đọc tăng dần qua nhiều lần chạy còn cần một **ranh giới chốt dữ liệu** và chính sách đối với bản ghi được chèn muộn hoặc cập nhật trong quá khứ. Đối với các cập nhật/xóa có ý nghĩa nghiệp vụ, chỉ quét theo `event_time` thường không đủ; cân nhắc `updated_at`, log thay đổi hoặc **CDC**.

| Vấn đề | Cách xử lý |
| --- | --- |
| Tải quá nhiều hàng vào bộ nhớ | Duyệt `ResultSet` từng hàng, cấu hình fetch/cursor và xử lý tiếp có giới hạn |
| Trang thay đổi trong lúc đọc | Xác định mức cô lập/snapshot hoặc giới hạn thời gian cố định |
| `OFFSET` trên bảng lớn | Cân nhắc keyset pagination với khóa ổn định |
| Bản ghi bị sửa hoặc xóa | Dùng mốc thay đổi đáng tin cậy hoặc CDC nếu cần phản ánh thay đổi |
| Trùng dữ liệu khi retry | Lưu checkpoint và ghi đích idempotent theo khóa nghiệp vụ |
| Truy vấn chậm/khóa tài nguyên | Chọn cột cần thiết, chỉ mục, batch size, timeout và đo tải nguồn |
| SQL injection | Dùng tham số của `PreparedStatement`; không ghép input tùy ý vào SQL |

**Checkpoint không nên được cập nhật trước khi dữ liệu tương ứng đã được ghi thành công.** Nếu ghi checkpoint trước rồi tiến trình lỗi, hàng còn lại có thể bị bỏ sót. Nếu ghi kết quả trước rồi checkpoint lỗi, lần chạy tiếp có thể đọc lại; vì vậy sink cần idempotent hoặc có cơ chế transaction phù hợp.

### 5.3. Snapshot, isolation và truy vấn kéo dài

Truy vấn tại hai thời điểm khác nhau có thể thấy hai tập dữ liệu khác nhau vì các transaction đồng thời cập nhật bảng. Nếu yêu cầu một báo cáo nhất quán, cần lựa chọn transaction isolation hoặc khả năng snapshot của nguồn, đồng thời cân bằng chi phí khóa và thời lượng transaction.

Tính nhất quán của một `ResultSet` và tính nhất quán của **nhiều trang truy vấn** không nhất thiết giống nhau. Cần kiểm tra theo đúng hệ quản trị dữ liệu, đặc biệt khi đọc hàng triệu dòng trong thời gian dài.

## 6. Đọc từ nguồn sự kiện liên tục

Nguồn sự kiện cung cấp các bản ghi khi sự kiện phát sinh: thanh toán thành công, thao tác người dùng, thay đổi dữ liệu hoặc tín hiệu thiết bị. Ví dụ thực tế bao gồm Kafka, RabbitMQ, log CDC và các nền tảng streaming; mỗi nền tảng có quy tắc riêng về xác nhận đã xử lý, lưu trữ, retry và thứ tự.

Một bản ghi sự kiện thường cần nhiều metadata hơn payload:

~~~json
{
  "schemaVersion": 1,
  "eventId": "p-101",
  "customerId": "c-7",
  "amount": "12.50",
  "currency": "USD",
  "eventTime": "2026-11-29T01:00:00Z"
}
~~~

Ngoài JSON trên, hệ thống tiếp nhận nên biết **topic/stream**, **partition**, **offset/sequence number**, **thời điểm nhận**, **khóa sự kiện**, **schema ID** (nếu có) và thông tin truy vết. `eventTime` do nguồn phát ra có thể khác xa `ingestTime` khi mạng nghẽn hoặc có replay.

### 6.1. Sự khác nhau giữa đọc sự kiện và đọc collection

Đọc sự kiện thường không có thời điểm kết thúc tự nhiên, vì vậy một phép `collect(toList())` cho toàn luồng có thể làm tăng bộ nhớ không giới hạn. Thay vào đó, consumer cần xử lý theo **từng sự kiện hoặc một lô giới hạn**, đưa dữ liệu tới sink rồi chỉ xác nhận đã xử lý theo quy tắc giao nhận.

Các vấn đề phải giải quyết gồm:

- **Backpressure**: khi downstream chậm hơn upstream, giới hạn tốc độ nhận, số bản ghi đang xử lý hoặc tạm dừng nhận.
- **Delivery semantics**: at-most-once có thể mất bản ghi; at-least-once cho phép trùng; exactly-once cần hiểu rõ ranh giới bảo đảm của framework và sink.
- **Ordering**: thứ tự có thể được giữ trong partition hoặc khóa nhất định, không mặc nhiên là thứ tự toàn cục.
- **Checkpoint/offset**: lưu vị trí đã xử lý để tiếp tục sau khi restart; phối hợp với việc ghi đầu ra.
- **Event time**: cửa sổ thời gian, watermark và độ trễ dữ liệu phải dựa trên hợp đồng rõ ràng.
- **State**: join và aggregate theo cửa sổ có thể cần state có hạn sử dụng và quy tắc khôi phục.
- **Schema version**: sự kiện v1 và v2 có thể xen kẽ; phải chọn adapter theo từng bản ghi.

### 6.2. Minh họa backpressure bằng Java Flow

`java.util.concurrent.Flow` trong Java cung cấp các giao diện `Publisher`, `Subscriber` và `Subscription`. Đây là ví dụ về **mô hình yêu cầu dữ liệu theo nhu cầu**, không phải mã consumer chuyên dụng cho Kafka/RabbitMQ.

~~~java
import java.util.concurrent.Flow;
import java.util.function.Consumer;

public class FlowReadingExample {
    static class OneByOneSubscriber<T> implements Flow.Subscriber<T> {
        private final Consumer<T> process;
        private Flow.Subscription subscription;

        OneByOneSubscriber(Consumer<T> process) {
            this.process = process;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            try {
                process.accept(item); // Minh họa xử lý đồng bộ
                subscription.request(1);
            } catch (RuntimeException ex) {
                subscription.cancel();
                System.err.println("Processing failed: " + ex.getMessage());
            }
        }

        @Override
        public void onError(Throwable throwable) {
            System.err.println("Upstream failed: " + throwable.getMessage());
        }

        @Override
        public void onComplete() {
            System.out.println("Publisher completed");
        }
    }
}
~~~

`request(1)` yêu cầu thêm một phần tử sau khi xử lý xong phần tử trước; một `Publisher` tuân thủ hợp đồng Flow sẽ không gửi vượt quá số lượng được yêu cầu. Tuy nhiên, ví dụ chưa thực hiện lưu checkpoint bền vững, xác nhận broker, retry hay xử lý bất đồng bộ; các bước này phải được thiết kế theo công nghệ và hợp đồng hệ thống thực tế.

Nếu `process.accept(item)` chỉ đưa công việc sang thread khác rồi trả về, việc gọi `request(1)` ngay lập tức **không còn giới hạn theo số công việc thật sự hoàn tất**. Khi xử lý bất đồng bộ, cần giới hạn số công việc đang chạy và yêu cầu thêm dữ liệu khi một công việc hoàn thành theo chính sách đã định.

### 6.3. Từ offset đến kết quả đầu ra

Ví dụ một consumer đọc sự kiện với chế độ **at-least-once**:

1. Nhận bản ghi tại partition P, offset N.
2. Xác định phiên bản schema, kiểm tra và chuẩn hóa payload.
3. Kiểm tra `eventId` để ngăn xử lý trùng trong phạm vi nghiệp vụ.
4. Biến đổi, join hoặc tổng hợp; ghi kết quả an toàn vào sink.
5. Chỉ sau khi bước ghi thành công mới đánh dấu offset/checkpoint tương ứng hoàn tất theo cơ chế được dùng.

Nếu tiến trình dừng giữa bước 4 và 5, bản ghi có thể được phát lại. Sink dùng **upsert theo khóa ổn định**, transaction phù hợp hoặc dedup để dữ liệu không bị nhân đôi.

Khi nhiều partition chạy song song, phải giữ quan hệ giữa checkpoint với các bản ghi đã xử lý xong trong **từng partition**. Không đánh dấu offset lớn nếu còn bản ghi trước đó chưa hoàn tất mà hệ thống không có cơ chế theo dõi khoảng trống an toàn.

### 6.4. Event time, processing time và cửa sổ

Giả sử cửa sổ tổng hợp là **5 phút theo event time**. Giao dịch có `eventTime = 09:02` nhưng đến hệ thống lúc `09:08` có thể thuộc cửa sổ `[09:00, 09:05)` dù lúc xử lý đã sang 09:08. Framework cần quy tắc **watermark** và cho phép hoặc loại bản ghi đến muộn theo chính sách; loại bỏ âm thầm có thể làm thiếu tiền trong báo cáo.

Thay đổi định dạng timestamp, đơn vị giây/mili giây hoặc múi giờ trong schema nguồn có thể chuyển bản ghi sang cửa sổ khác. Do đó, chuẩn hóa thời gian phải xảy ra **trước** windowing và phải được kiểm thử bằng tình huống đến muộn, out-of-order và replay.

## 7. Bảng so sánh lựa chọn nguồn và chiến lược đọc

| Tiêu chí | Collection | Tệp | Truy vấn | Sự kiện |
| --- | --- | --- | --- | --- |
| Dữ liệu điển hình | Đã ở RAM, thường hữu hạn | Batch hữu hạn, có thể chia file | Snapshot hoặc tăng dần | Liên tục, thường không hữu hạn |
| API Java | Collections, Stream API | NIO `Files`, reader, parser | JDBC/driver | Client broker, `Flow` hoặc framework |
| Tiêu chí tiến độ | Số phần tử đã duyệt | File/dòng/byte, manifest | Khóa phân trang, watermark, snapshot | Topic/partition/offset, checkpoint |
| Rủi ro tài nguyên | Dung lượng RAM | File lớn, I/O, file chưa hoàn tất | Connection, fetch/cursor, tải database | Lag, buffer, state, backpressure |
| Rủi ro dữ liệu | Collection mutable, thứ tự | Encoding, lỗi dòng, duplicate file | Trang không ổn định, thay đổi đồng thời | Duplicate, out-of-order, đến muộn |
| Retry | Duyệt lại snapshot | Đọc lại file/dòng theo chính sách | Chạy lại trang/khoảng | Đọc lại từ offset/checkpoint |
| Trường hợp phù hợp | Test, bảng nhỏ, bước giữa | Import, export, backfill | Batch theo điều kiện, snapshot | Near-real-time, CDC, event-driven |

Các cách đọc có thể phối hợp trong cùng một hệ thống. Ví dụ: batch nạp dữ liệu lịch sử từ tệp, truy vấn cơ sở dữ liệu để lấy thông tin tham chiếu, rồi tiếp nhận sự kiện mới từ broker để cập nhật kết quả theo thời gian thực.

## 8. Thiết kế một ranh giới ingest dùng chung

Để thay đổi nguồn mà ít ảnh hưởng logic nghiệp vụ, có thể thiết kế các thành phần:

~~~mermaid
flowchart TD
    A["Nguồn: Collection / File / Query / Event"] --> B["Source reader"]
    B --> C["Envelope: vị trí nguồn + payload + schemaVersion"]
    C --> D["Parse và validate"]
    D -->|Hợp lệ| E["Canonical Payment"]
    D -->|Sai| F["Quarantine / DLQ + metrics"]
    E --> G["Dedup / idempotency"]
    G --> H["Filter / transform / join / aggregate"]
    H --> I["Sink / kết quả"]
    I --> J["Checkpoint hoặc commit tiến độ"]
~~~

**Envelope** chứa hai loại dữ liệu tách biệt:

- **Payload nghiệp vụ**: eventId, customerId, amount, currency, eventTime.
- **Metadata nguồn**: `sourceType`, `sourceId`, `fileName + lineNumber`, `queryCursor` hoặc `topic + partition + offset`, schema version và ingest time.

Không nhất thiết mang tất cả metadata sang bảng nghiệp vụ cuối cùng, nhưng cần lưu đủ để điều tra nguồn gốc, tránh đọc trùng và tái hiện lỗi.

### 8.1. Chuẩn hóa và kiểm tra trước khi join/tổng hợp

Thứ tự vận hành có thể là:

1. **Đọc** bytes/rows/events kèm metadata.
2. **Parse** theo định dạng và schema version.
3. **Validate** trường bắt buộc, kiểu, miền giá trị, ràng buộc liên trường.
4. **Normalize** tên trường, đơn vị tiền, timestamp, khóa join và mô hình `Payment`.
5. **Dedup** theo `eventId` hoặc khóa nghiệp vụ phù hợp, xét phạm vi thời gian và nguồn.
6. **Filter, map, join, group, aggregate** theo mục tiêu bài toán.
7. **Ghi kết quả + cập nhật tiến độ** với cơ chế phục hồi rõ ràng.

Các bước có thể được tổ chức và tối ưu khác nhau theo nền tảng, nhưng hợp đồng kết quả cần giữ được tính đúng đắn sau retry và replay. Đừng coi `sourceId + position` tương đương hoàn toàn với `eventId`: một sự kiện nghiệp vụ có thể được phát lại với offset khác hoặc xuất hiện ở hai nguồn khác nhau.

### 8.2. Khi nào nên đọc thành Collection, khi nào nên xử lý ngay?

- **Đọc thành Collection** khi dữ liệu có giới hạn kích thước đã biết và cần truy cập ngẫu nhiên hoặc sử dụng lại.
- **Đọc từng dòng/hàng** khi bộ dữ liệu lớn, logic có thể xử lý tăng dần và không đòi hỏi giữ toàn bộ dữ liệu.
- **Đọc thành từng lô nhỏ** khi sink hỗ trợ batch insert, tối ưu I/O hoặc cần kiểm soát giao dịch.
- **Dùng framework streaming** khi cần trạng thái bền vững, event-time window, checkpoint phân tán, nhiều partition và phục hồi phức tạp.

Việc đọc theo luồng chỉ tiết kiệm bộ nhớ khi **các bước sau cũng có giới hạn bộ nhớ**. Ví dụ, nhóm hàng triệu khóa độc nhất bằng `groupingBy` trên toàn dữ liệu vẫn cần lưu trạng thái tương ứng, cho dù đầu vào được đọc tuần tự.

## 9. Lỗi đọc dữ liệu, khả năng phục hồi và kiểm soát tải

Không phải lỗi nào cũng nên retry. Cần phân biệt **lỗi tạm thời** có thể tự hồi phục và **lỗi dữ liệu/hợp đồng** cần can thiệp hoặc cách ly.

| Tình huống | Ví dụ | Cách xử lý tham khảo |
| --- | --- | --- |
| Lỗi tạm thời | Timeout JDBC, broker mất kết nối | Retry có backoff, giới hạn số lần và metric |
| Dữ liệu không hợp lệ | JSON thiếu field, số tiền sai | Quarantine/DLQ, ghi lý do và nguồn gốc |
| Schema không hỗ trợ | Consumer gặp phiên bản tương lai | Dừng hoặc cách ly theo chính sách; cảnh báo |
| Nguồn không toàn vẹn | Tệp còn ghi dở, thiếu file trong manifest | Chờ file được commit hoặc từ chối batch |
| Nguồn quá nhanh | Queue lag tăng, sink chậm | Giảm số phần tử yêu cầu, hạn chế concurrency |
| Sink tạm lỗi | Database đích không nhận ghi | Retry giới hạn, giữ tiến độ chưa commit |
| Bản ghi trùng | Broker phát lại; batch chạy lại | Dedup hoặc upsert idempotent |
| Dữ liệu đến muộn | Event thuộc cửa sổ đã đóng | Quy tắc lateness, cập nhật kết quả hoặc cách ly |

**Quarantine** nên lưu dấu vết đủ để chạy lại sau khi sửa lỗi nhưng không in toàn bộ dữ liệu nhạy cảm ra log. Khi lỗi kéo dài, hệ thống cần có ngưỡng dừng để tránh tạo ra báo cáo sai với vẻ bề ngoài “thành công”.

**Backpressure** là khả năng buộc tốc độ sản xuất/đọc đầu vào phù hợp với tốc độ tiêu thụ thực tế. Với tệp, có thể xử lý từng dòng trong vòng lặp đồng bộ; với JDBC là số hàng fetch và lượng công việc đang xử lý; với broker là cơ chế pause/resume, số bản ghi poll và giới hạn nhiệm vụ đồng thời. Không nên chỉ tăng số thread để chữa mọi vấn đề lag vì có thể làm database đích quá tải hơn.

## 10. Kiểm chứng tính đúng đắn của bước đọc

Các bộ đếm quan trọng nên được ghi theo **source**, **schemaVersion**, **partition/file** và **khoảng thời gian** khi thích hợp:

- `records_read`: số bản ghi đầu vào đã tiếp nhận.
- `records_parsed`, `records_invalid`: số parse hợp lệ và số bị từ chối.
- `records_deduplicated`: số bản ghi bị xác định trùng theo khóa nghiệp vụ.
- `records_processed`, `records_written`: số bản ghi qua bước transform và ghi sink.
- `source_lag`, `read_duration`, `retry_count`: độ trễ và độ ổn định.
- `join_match_rate`, `aggregate_total`: tín hiệu cảnh báo lỗi ngữ nghĩa khi schema hoặc khóa thay đổi.

Không mặc định rằng `records_read = records_written`: pipeline có thể lọc, gom nhóm, join hoặc loại bản ghi trùng. Thay vào đó, định nghĩa **phương trình đối soát phù hợp từng bước**, chẳng hạn:

\[
\text{received} = \text{parsed} + \text{invalid}
\]

với điều kiện mỗi bản ghi được phân loại đúng một lần tại bước parse, rồi kiểm tra số bản ghi sau dedup và filter theo chính sách cụ thể.

### 10.1. Ma trận kiểm thử cho từng nguồn

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Collection rỗng | Trả kết quả rỗng hợp lệ, không lỗi chia cho 0 hoặc null |
| Collection có phần tử trùng | Chính sách trùng rõ ràng: giữ hay dedup theo eventId |
| Tệp đúng định dạng | Dòng đầu/cuối được đọc đủ; kết quả tổng hợp đúng |
| Tệp có BOM, encoding khác, delimiter sai | Báo lỗi định dạng rõ ràng theo hợp đồng |
| Tệp bị cắt cụt / được ghi dở | Batch không đánh dấu hoàn tất |
| Tệp một triệu dòng | Bộ nhớ ổn định nhờ đọc theo dòng và sink có giới hạn |
| Truy vấn trả 0 hàng / nhiều trang | Không bỏ sót hoặc lặp do khóa phân trang |
| Bản ghi bị sửa trong lúc truy vấn | Kết quả phù hợp snapshot/isolation đã công bố |
| JDBC timeout giữa chừng | Đóng tài nguyên; retry/checkpoint không tạo thiếu hụt |
| Broker phát lại cùng eventId | Sink không nhân đôi kết quả |
| Broker nhận out-of-order | Thứ tự/window được xử lý theo chính sách |
| Event đến muộn qua watermark | Không tự ý tính vào cửa sổ sai |
| Schema v1/v2 xen kẽ | Adapter chuyển đổi đúng trước khi join và aggregate |
| Sink chậm | Giới hạn số bản ghi đang xử lý; lag được đo |
| Restart sau khi ghi sink nhưng trước checkpoint | Kết quả vẫn idempotent và tiến độ có thể phục hồi |

Với xử lý tiền, hãy thêm các phép đối soát theo **currency** và tập dữ liệu chuẩn có kết quả biết trước. Ví dụ ba thanh toán USD ở mục 4.2 phải cho tổng **24.75 USD**, còn hai bản ghi của khách hàng `c-1` phải cho **19.75 USD**.

## 11. Tình huống thực hành: hợp nhất dữ liệu lịch sử và giao dịch mới

Một ứng dụng thương mại điện tử muốn dựng bảng doanh thu theo khách hàng:

- **Tệp TSV** chứa 3 tháng giao dịch lịch sử, chia theo ngày.
- **Database** chứa danh mục khách hàng và trạng thái hiện tại.
- **Topic sự kiện** liên tục phát giao dịch mới với khả năng phát lại.
- **Collection** chứa tập mã tiền tệ được chấp nhận trong phiên xử lý.

Hãy thiết kế pipeline đáp ứng việc backfill lịch sử và sau đó cập nhật liên tục.

**Hướng triển khai tham khảo:**

1. Dùng manifest để xác định tập tệp lịch sử đã hoàn tất, ghi nhận fileId và checksum; không phụ thuộc vào thứ tự liệt kê thư mục.
2. Dùng bộ đọc tệp và adapter để chuyển tất cả giao dịch về `Payment`; tách lỗi parse ra quarantine.
3. Truy vấn dữ liệu tham chiếu khách hàng theo snapshot hoặc với quy tắc hiệu lực thời gian đã định; làm rõ join theo dữ liệu lịch sử hay trạng thái hiện tại.
4. Chuẩn hóa `customerId` ở cả hai phía và tính tỷ lệ join thành công.
5. Tính tổng từ lịch sử theo khách hàng **và currency**, có cơ chế chạy lại không nhân đôi.
6. Xác định **điểm cắt chuyển từ lịch sử sang stream** bằng timestamp/offset/khóa được ghi nhận phù hợp hợp đồng nguồn. Nếu hai nguồn chồng lấn, dùng `eventId` để dedup; nếu tồn tại khoảng trống, phải backfill cho đủ.
7. Tiếp nhận event mới, xử lý out-of-order và độ trễ theo quy tắc cửa sổ; chỉ commit tiến độ sau ghi kết quả thành công.
8. Đối soát số sự kiện duy nhất, số lỗi, tỷ lệ join và tổng tiền từng ngày trước khi chấp nhận kết quả.

Lưu ý: một tập hợp file lịch sử cộng với luồng live **không tự tạo thành ảnh chụp nhất quán**. Để không thiếu hoặc đếm trùng tại điểm chuyển giao, cần một cơ chế chốt ranh giới đáng tin cậy giữa snapshot và event log, như CDC snapshot phối hợp vị trí log hoặc khóa nghiệp vụ có thể đối chiếu.

### Bài tập mở rộng

1. Thay ví dụ TSV bằng JSON Lines; đưa `schemaVersion` vào từng bản ghi và giải mã v1/v2 về cùng `Payment`.
2. Viết kiểm thử cho một dòng thiếu `event_time`, amount âm, và timestamp không hợp lệ; xác định chính sách fail-fast hay quarantine.
3. Chọn chiến lược phân trang JDBC khi nhiều hàng có cùng `event_time`. Giải thích tại sao chỉ lưu `last_time` có thể bỏ sót dữ liệu.
4. Mô phỏng một sự kiện bị phát lại hai lần và một sự kiện đến muộn 7 phút; giải thích tác động lên tổng hợp theo cửa sổ 5 phút.
5. Thêm các chỉ số đối soát giữa bước đọc, validate, dedup, join và write. Định nghĩa khi nào phải dừng batch hoặc cảnh báo.

## 12. Checklist trước khi đưa bộ đọc vào vận hành

- Đã xác định nguồn bounded/unbounded, phạm vi đọc và ranh giới dữ liệu.
- Đã công bố schema, encoding, khóa nghiệp vụ, đơn vị, timezone và quy tắc null.
- Đã lựa chọn cách duyệt giới hạn RAM, đóng tài nguyên và hạn chế tải nguồn.
- Đã xử lý phiên bản schema, dữ liệu sai định dạng và nguồn lỗi tạm thời.
- Đã định nghĩa tính nhất quán snapshot hoặc vị trí offset/checkpoint.
- Đã có cơ chế tránh bỏ sót/trùng khi retry, restart, backfill và chuyển từ batch sang stream.
- Đã kiểm tra tác động lên join, aggregation, state, window và watermark.
- Đã có metric, đối soát đầu vào/đầu ra, test lỗi và phương án replay.

**Kết luận:** Collection, tệp, truy vấn và nguồn sự kiện khác nhau về cách truy xuất, tuổi thọ dữ liệu, tài nguyên và cơ chế phục hồi. Một pipeline DATA_PROCESSING đáng tin cậy cần thống nhất hợp đồng dữ liệu tại ranh giới ingest, kiểm soát tốc độ đọc và tài nguyên, đồng thời bảo đảm khả năng đối soát và chạy lại trước khi thực hiện các phép xử lý với Java Collections, Stream API hoặc hệ thống streaming phân tán.
