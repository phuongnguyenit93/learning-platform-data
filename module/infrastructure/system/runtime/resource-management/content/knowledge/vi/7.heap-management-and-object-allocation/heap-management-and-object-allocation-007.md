# Xử lý theo trang, theo lô và streaming để giảm working set

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Bài học này tập trung vào cách xử lý dữ liệu lớn theo **trang (page), theo lô (batch) và luồng (streaming)** để giới hạn working set, giảm áp lực heap và tránh việc một tác vụ giữ toàn bộ dữ liệu trong bộ nhớ.

Một tác vụ có thể cần xử lý hàng triệu bản ghi nhưng không cần giữ hàng triệu object cùng lúc. Nếu đọc toàn bộ kết quả vào `List`, parse toàn bộ file thành object graph hoặc tạo hàng đợi không giới hạn, bộ nhớ cần thiết sẽ tăng theo tổng kích thước dữ liệu. Khi chia dữ liệu thành các phần nhỏ và giải phóng tham chiếu sau mỗi phần, bộ nhớ có thể được giữ gần mức cố định theo kích thước trang/lô, số buffer và số tác vụ đồng thời.

## 1. Working set là gì?

**Working set** là tập dữ liệu và trạng thái mà một tác vụ cần giữ trong bộ nhớ tại một thời điểm để tiếp tục xử lý. Trong JVM, working set có thể gồm:

- Object đang được xử lý, object graph liên quan và dữ liệu đầu vào.
- Kết quả trung gian sau deserialize, transform, validate hoặc join.
- Buffer đọc/ghi, byte array, chuỗi và cấu trúc collection.
- Các phần tử đang chờ trong queue hoặc đang được xử lý đồng thời.
- Cache, map tra cứu, batch đang tích lũy và trạng thái transaction.
- Object được framework/ORM giữ trong persistence context hoặc session.

Working set không đồng nghĩa với tổng dữ liệu trên nguồn. Một file 20 GB có thể được xử lý với vài buffer có kích thước cố định nếu đọc tuần tự. Ngược lại, một truy vấn trả về 200.000 dòng có thể chiếm nhiều GB heap nếu mỗi dòng tạo ra nhiều object, chuỗi và collection con.

### Tổng dữ liệu, dữ liệu đang sống và allocation rate

Cần phân biệt ba khái niệm:

- **Tổng dữ liệu cần xử lý:** toàn bộ bản ghi hoặc byte nằm ở database, file, message broker hay nguồn khác.
- **Live set:** object còn được tham chiếu và chưa thể thu gom tại thời điểm quan sát.
- **Allocation rate:** tốc độ ứng dụng tạo object mới, thường biểu diễn bằng MB/giây hoặc byte/giây.

Giảm working set chủ yếu làm giảm số object phải sống đồng thời. Nó cũng có thể giảm allocation nếu tránh tạo bản sao và object trung gian, nhưng không phải lúc nào cũng vậy. Một pipeline tạo nhiều object ngắn hạn có thể có live set nhỏ nhưng allocation rate cao, dẫn đến GC hoạt động thường xuyên. Ngược lại, một cache giữ object lâu có thể làm live set lớn dù allocation rate thấp.

### Mô hình bộ nhớ đơn giản

Có thể ước lượng working set của một pipeline như sau:

\[
M_{working} \approx M_{base} + B \times S_{item} \times K + M_{buffers} + M_{inflight}
\]

Trong đó:

- `M_base` là bộ nhớ nền của ứng dụng và thư viện.
- `B` là số phần tử được giữ trong một trang hoặc batch.
- `S_item` là kích thước object graph trung bình của một phần tử.
- `K` là hệ số phản ánh số bản sao/trạng thái trung gian được giữ cùng lúc.
- `M_buffers` là bộ nhớ buffer đọc/ghi và buffer dùng chung.
- `M_inflight` là bộ nhớ cho các phần việc đang chạy song song hoặc chờ xử lý.

Đây là mô hình capacity planning, không phải phép đo heap chính xác. Object header, alignment, reference, collection capacity, String representation, native/direct memory và cấu trúc framework có thể làm kích thước thực tế khác nhiều so với kích thước payload.

## 2. Ba cách xử lý và khi nào dùng

Page, batch và streaming đều giúp giới hạn dữ liệu đang giữ, nhưng giải quyết những vấn đề hơi khác nhau:

| Cách xử lý | Cách hoạt động | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|---|
| **Pagination (theo trang)** | Chia tập dữ liệu thành các nhóm có kích thước xác định, truy xuất từng nhóm | API danh sách, quét bảng, xử lý dữ liệu có thể truy cập theo khóa/thứ tự | Chi phí truy vấn trang, tính ổn định của thứ tự, thay đổi dữ liệu giữa các trang |
| **Batch processing (theo lô)** | Gom một số phần tử thành đơn vị xử lý/ghi nhận rồi chuyển sang lô kế tiếp | Ghi database, gọi API theo nhóm, xử lý nghiệp vụ có checkpoint | Kích thước lô, transaction duration, retry và tính idempotent |
| **Streaming** | Đọc, biến đổi và chuyển từng phần tử hoặc chunk khi dữ liệu đến | File lớn, event, response body, pipeline dữ liệu liên tục | Buffer, backpressure, tốc độ producer/consumer và vòng đời stream |

Các cách này có thể kết hợp. Ví dụ, đọc database theo trang 500 bản ghi, xử lý mỗi trang theo batch 100 bản ghi, rồi gửi từng bản ghi vào một pipeline streaming có queue giới hạn. Điều quan trọng là tổng số phần tử đang tồn tại trong mọi tầng vẫn phải bị giới hạn.

## 3. Pagination: đọc dữ liệu theo trang

Pagination chia một tập kết quả thành nhiều phần có kích thước giới hạn. Mỗi lần truy vấn chỉ trả về một trang, giúp ứng dụng không phải materialize toàn bộ tập dữ liệu.

### Offset pagination

Offset pagination thường dùng `LIMIT` và `OFFSET`:

```sql
SELECT id, created_at, status
FROM orders
ORDER BY created_at, id
LIMIT 500 OFFSET 1000;
```

Truy vấn lấy 500 dòng sau 1.000 dòng đầu tiên. Cách này dễ hiểu, phù hợp với màn hình cần nhảy đến trang bất kỳ và tập dữ liệu có kích thước vừa phải.

Tuy nhiên, offset lớn có thể tốn kém: database có thể phải tìm/đọc và bỏ qua nhiều dòng trước khi trả trang cần thiết. Khi dữ liệu thay đổi giữa các lần truy vấn, bản ghi mới được thêm hoặc xóa ở phía trước offset có thể khiến trang sau bị lặp hoặc bỏ sót bản ghi. `ORDER BY` phải có thứ tự xác định; nếu cột sắp xếp không duy nhất, kết quả giữa các lần truy vấn có thể không ổn định.

### Keyset pagination (seek pagination)

Keyset pagination dùng giá trị khóa của bản ghi cuối trang trước làm mốc truy vấn trang tiếp theo:

```sql
SELECT id, created_at, status
FROM orders
WHERE (created_at, id) > (?, ?)
ORDER BY created_at, id
LIMIT 500;
```

Ứng dụng truyền `created_at` và `id` của dòng cuối trang trước vào câu truy vấn tiếp theo. Cặp `(created_at, id)` tạo thứ tự ổn định nếu `id` là duy nhất, các cột sắp xếp có giá trị không `NULL` (hoặc có quy tắc xử lý `NULL` rõ ràng) và kiểu dữ liệu có semantics so sánh phù hợp với database. Với database không hỗ trợ so sánh tuple, có thể viết điều kiện tương đương:

```sql
WHERE created_at > ?
   OR (created_at = ? AND id > ?)
```

Keyset thường hiệu quả hơn offset khi đi sâu qua tập dữ liệu lớn, đặc biệt nếu có index phù hợp với thứ tự lọc/sắp xếp. Nó phù hợp với tác vụ quét tuần tự và API dùng cursor tiếp tục.

Keyset không tự tạo snapshot bất biến. Nếu cột sắp xếp có thể thay đổi trong lúc quét, bản ghi có thể chuyển vị trí và bị bỏ sót hoặc lặp. Với tác vụ cần tính nhất quán, hãy dùng khóa bất biến, snapshot/transaction phù hợp hoặc xác định mốc dữ liệu (ví dụ `created_at <= :cutoff`) và chính sách xử lý bản ghi phát sinh sau mốc đó.

### Cursor pagination

API có thể trả một cursor opaque thay cho số trang. Cursor thường mã hóa khóa cuối trang, bộ lọc, hướng sắp xếp hoặc snapshot token. Client gửi cursor để nhận trang tiếp theo. Cursor cần được kiểm tra và có thể ký hoặc mã hóa nếu chứa thông tin nhạy cảm; không nên tin dữ liệu cursor do client tự sửa.

Cursor pagination giúp client không phụ thuộc offset và có thể tiếp tục từ vị trí trước. Tuy nhiên, cursor cần gắn với điều kiện lọc/sắp xếp đã dùng; thay đổi filter giữa chừng có thể làm cursor mất ý nghĩa.

### Chọn kích thước trang

Trang quá lớn làm tăng heap, thời gian truy vấn, payload và độ trễ; trang quá nhỏ làm tăng số round trip, overhead query và chi phí điều phối. Kích thước trang cần dựa trên:

- Kích thước object graph sau khi materialize, không chỉ số byte trong database.
- Thời gian xử lý mỗi dòng và chi phí dependency.
- Bộ nhớ dành cho request đồng thời và các buffer khác.
- Giới hạn payload/timeout của API và database.
- Khả năng retry, checkpoint và thời gian hoàn thành mỗi trang.

Ví dụ, nếu một phần tử sau khi materialize chiếm trung bình 4 KiB và trang có 500 phần tử, dữ liệu trang có thể chiếm khoảng 2 MiB trước khi tính collection overhead, bản sao và kết quả trung gian. Nếu 20 request đồng thời giữ trang như vậy, riêng phần tử trang có thể cần khoảng 40 MiB. Cần đo thực tế bằng heap profiler hoặc allocation profiling để xác định `S_item`.

## 4. Xử lý theo trang trong ứng dụng Java

Một vòng lặp pagination nên chỉ giữ trang hiện tại, xử lý xong rồi bỏ tham chiếu trước khi lấy trang tiếp theo.

Ví dụ với keyset pagination:

```java
import java.sql.SQLException;
import java.time.Instant;
import java.util.List;
import javax.sql.DataSource;

record Cursor(Instant createdAt, long id) {}

public void exportOrders(DataSource dataSource) throws SQLException {
    Cursor cursor = null; // null nghĩa là trang đầu tiên
    int pageSize = 500;

    while (true) {
        Cursor next = processPage(dataSource, cursor, pageSize);
        if (next == null) {
            break;
        }
        cursor = next;
    }
}

private Cursor processPage(DataSource dataSource,
                           Cursor cursor,
                           int pageSize) throws SQLException {
    List<OrderRow> page = fetchNextPage(dataSource, cursor, pageSize);
    if (page.isEmpty()) {
        return null;
    }

    for (OrderRow row : page) {
        writeOrder(row);
    }

    OrderRow last = page.get(page.size() - 1);
    return new Cursor(last.createdAt(), last.id());
}
```

Đoạn mã minh họa ý tưởng, giả định `fetchNextPage` xử lý cursor `null` bằng truy vấn trang đầu, các trang tiếp theo dùng khóa cuối trang trước, và `writeOrder` không giữ lại toàn bộ dữ liệu. Tách xử lý trang thành method riêng giúp tham chiếu `page` hết phạm vi khi method trả về. GC không nhất thiết chạy ngay tại thời điểm đó; điều cần bảo đảm là không còn tham chiếu sống không cần thiết tới trang cũ.

Không nên chỉ tăng page size để giảm số lần query mà không đo working set. Nếu một trang chứa các object có quan hệ hai chiều hoặc ORM giữ chúng trong persistence context, dữ liệu có thể vẫn được giữ sau khi biến `page` không còn được tham chiếu.

### Lấy đúng cột cần thiết

Tránh `SELECT *` khi tác vụ chỉ cần một vài trường. Chỉ lấy các cột cần xử lý giúp giảm dữ liệu truyền từ database, giảm object được materialize và giảm bộ nhớ tạm. Nếu có thể, thực hiện phép lọc, tổng hợp hoặc join tại database để giảm lượng dữ liệu phải chuyển về ứng dụng; cần cân bằng với CPU và tải của database.

### Tránh N+1 query khi phân trang

Nếu mỗi dòng của một trang kích hoạt thêm một truy vấn, tổng số round trip có thể tăng rất lớn. Hãy cân nhắc join, batch fetch hoặc truy vấn theo tập ID của trang. Tuy nhiên, join quá rộng có thể nhân số dòng và tạo object graph lớn; cần kiểm tra execution plan và kích thước kết quả.

## 5. Batch processing: xử lý theo lô

Batch gom nhiều phần tử thành một đơn vị xử lý. Batch thường hữu ích khi mỗi thao tác riêng lẻ có overhead lớn, ví dụ ghi từng dòng vào database hoặc gọi API từng bản ghi.

### Batch size ảnh hưởng bộ nhớ và throughput

Batch lớn có thể giảm số round trip và tăng hiệu quả xử lý, nhưng giữ nhiều object và trạng thái transaction hơn. Batch nhỏ giúp giảm working set và thời gian retry, nhưng có thể tăng overhead.

Một mô hình ước lượng:

\[
M_{batch} \approx B \times (S_{input} + S_{intermediate} + S_{result})
\]

Nếu batch 200 phần tử, mỗi phần tử có input 2 KiB, object trung gian 3 KiB và result 1 KiB, ước lượng thô là:

\[
200 \times (2 + 3 + 1)\ \text{KiB} = 1.200\ \text{KiB} \approx 1,17\ \text{MiB}
\]

Nếu xử lý 10 batch song song và mỗi batch giữ toàn bộ trạng thái, phần này có thể tăng gần 11,7 MiB, chưa tính thread, queue, connection, object overhead và buffer. Concurrency vì vậy là một phần của ngân sách bộ nhớ, không chỉ batch size.

### Ghi database theo batch

Ví dụ JDBC batch insert:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public void insertOrders(DataSource dataSource,
                         Iterable<OrderRow> orders,
                         int batchSize) throws SQLException {
    if (batchSize <= 0) {
        throw new IllegalArgumentException("batchSize must be positive");
    }
    String sql = "INSERT INTO order_archive(id, status) VALUES (?, ?)";

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            int pending = 0;

            try {
                for (OrderRow order : orders) {
                    statement.setLong(1, order.id());
                    statement.setString(2, order.status());
                    statement.addBatch();
                    pending++;

                    if (pending == batchSize) {
                        statement.executeBatch();
                        connection.commit();
                        statement.clearBatch();
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    statement.executeBatch();
                    connection.commit();
                    statement.clearBatch();
                }
            } catch (SQLException | RuntimeException e) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }
}
```

Đoạn mã minh họa commit theo từng batch; `orders` cần là nguồn có khả năng duyệt tuần tự và không materialize toàn bộ tập dữ liệu trước đó. Hành vi `executeBatch`, kết quả update count, kích thước batch tối ưu và hỗ trợ của driver phụ thuộc database/JDBC driver. Nếu batch thứ ba thất bại, hai batch trước đã commit và không thể rollback bằng transaction hiện tại; tác vụ cần checkpoint hoặc khả năng chạy lại an toàn.

Trong production cần xác định rõ:

- Một batch là transaction độc lập hay toàn bộ job là một transaction.
- Nếu retry, thao tác có idempotent không; có khóa duy nhất hoặc upsert để tránh ghi trùng không.
- Checkpoint được lưu sau khi commit hay trước khi commit.
- Xử lý một bản ghi lỗi bằng cách dừng batch, retry, dead-letter hay ghi nhận để xử lý riêng.
- Transaction dài có giữ lock, snapshot hoặc connection quá lâu không.

### Batch trong ORM

ORM có thể giữ entity đã load trong persistence context/session. Dù ứng dụng đã xử lý xong một batch, entity vẫn có thể còn được tham chiếu bởi session và làm heap tăng dần. Với Hibernate/JPA, tùy mô hình sử dụng, có thể cần `flush()` để gửi thay đổi xuống database và `clear()` để loại entity khỏi persistence context sau mỗi batch. Phải hiểu tác động tới dirty checking, cascade, lazy loading và transaction trước khi áp dụng.

Ví dụ ý tưởng:

```java
int batchSize = 100;
int count = 0;

for (SourceRow row : source) {
    Entity entity = map(row);
    entityManager.persist(entity);
    count++;

    if (count % batchSize == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}

entityManager.flush();
entityManager.clear();
```

Đây là mẫu khái niệm; transaction boundary và batching JDBC của ORM cần cấu hình riêng. `clear()` loại các entity đang được quản lý khỏi persistence context; nó không thay thế commit và không bảo đảm giải phóng object nếu ứng dụng còn giữ reference ở nơi khác.

## 6. Streaming: xử lý dữ liệu khi nó đi qua

Streaming xử lý dữ liệu từng phần tử hoặc chunk khi nguồn cung cấp, thay vì chờ tải xong toàn bộ. Một pipeline thường gồm:

\[
Source \rightarrow Read \rightarrow Transform \rightarrow Buffer \rightarrow Sink
\]

Ví dụ, đọc từng dòng từ file, parse thành record, validate và ghi sang database. Nếu mỗi bước xử lý xong rồi chuyển dữ liệu đi, bộ nhớ có thể gần như không phụ thuộc tổng kích thước file.

### Streaming file theo dòng

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.function.Consumer;

public void importFile(Path path, Consumer<ImportRecord> sink) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        String line;
        while ((line = reader.readLine()) != null) {
            ImportRecord record = parse(line);
            validate(record);
            sink.accept(record);
        }
    }
}
```

`BufferedReader` chỉ giữ buffer đọc cùng dòng hiện tại và các object mà `parse`, `validate`, `sink` cần. `Consumer` trong ví dụ là điểm chuyển giao cho sink; sink phải ghi/đẩy dữ liệu theo cách có giới hạn, không gom mọi record vào collection. Streaming chỉ thực sự giới hạn bộ nhớ khi mọi tầng phía sau cũng có giới hạn.

Với dòng đầu vào rất dài, `readLine()` vẫn tạo một String cho toàn bộ dòng đó. Nếu định dạng cho phép record cực lớn, cần giới hạn kích thước record hoặc dùng parser theo token/chunk thay vì đọc cả dòng thành String.

### Streaming kết quả JDBC

JDBC `fetchSize` có thể yêu cầu driver lấy dữ liệu theo từng nhóm thay vì buffer toàn bộ result set. Cách thực hiện phụ thuộc driver và cấu hình kết nối; `setFetchSize()` là hint, không phải cam kết mọi driver sẽ dùng server-side cursor.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public void streamOrders(DataSource dataSource) throws SQLException {
    String sql = "SELECT id, status FROM orders ORDER BY id";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             sql, ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY)) {
        statement.setFetchSize(500);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                processRow(resultSet);
            }
        }
    }
}
```

`processRow` cần xử lý hoặc chuyển giao dữ liệu theo cách có giới hạn, không gom mọi dòng vào collection. Một số driver chỉ dùng cursor khi transaction đang mở (ví dụ cần tắt auto-commit); một số driver cần bật tùy chọn riêng để cursor/fetch thực sự có hiệu lực. Hãy kiểm tra tài liệu driver và quan sát heap trong tải thử. Cursor có thể giữ transaction hoặc snapshot lâu, gây ảnh hưởng vacuum, lock hoặc tài nguyên database; cần cân bằng giữa streaming và thời gian giữ transaction.

### Streaming byte/chunk

Với file nhị phân hoặc response body, đọc vào buffer cố định:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

public void copy(InputStream input, OutputStream output) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    int read;

    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
```

Buffer 64 KiB được tái sử dụng cho mỗi lần đọc. Cách này tránh tạo byte array có kích thước bằng toàn bộ file. Cần xác định ai sở hữu và đóng `input`/`output`; method trên chỉ sử dụng stream được truyền vào và không tự đóng chúng. Caller hoặc lifecycle owner phải quản lý vòng đời.

### Streaming JSON/XML và parser sự kiện

Các API như `readAllBytes()`, `readTree()` hoặc deserialize toàn bộ JSON thành object graph có thể giữ toàn bộ payload trong heap. Với dữ liệu lớn, cân nhắc parser theo token/event (ví dụ Jackson streaming API) để xử lý từng object hoặc trường rồi bỏ tham chiếu trước khi đọc phần tiếp theo.

Streaming parser cũng có giới hạn cần chú ý: một token/string rất lớn vẫn có thể cần buffer lớn; parser có thể giữ context của object cha; ứng dụng có thể vô tình gom mọi kết quả vào list. Cần giới hạn kích thước field/record và kiểm tra cách parser quản lý buffer.

## 7. Backpressure và queue có giới hạn

Trong pipeline streaming, tốc độ producer có thể lớn hơn tốc độ consumer. Nếu producer tiếp tục tạo object và đưa vào queue không giới hạn, queue sẽ trở thành nơi giữ toàn bộ working set và heap tăng liên tục.

**Backpressure** là cơ chế làm chậm producer hoặc từ chối thêm dữ liệu khi consumer không theo kịp. Các cách thường dùng:

- Queue có giới hạn theo số phần tử hoặc tổng byte.
- Producer chờ trong thời gian hữu hạn khi queue đầy.
- Consumer báo tín hiệu để upstream giảm tốc hoặc tạm dừng đọc.
- Giới hạn số tác vụ đang xử lý đồng thời.
- Từ chối sớm, drop có chủ đích hoặc chuyển sang durable queue khi phù hợp nghiệp vụ.

Ví dụ bounded queue trong Java:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<ImportRecord> queue = new ArrayBlockingQueue<>(500);

// Chạy trên producer thread.
void produce(BlockingQueue<ImportRecord> queue) throws InterruptedException {
    while (hasNextRecord()) {
        ImportRecord record = readNextRecord();
        queue.put(record);
    }
}

// Chạy đồng thời trên consumer thread riêng.
void consume(BlockingQueue<ImportRecord> queue) throws InterruptedException {
    while (running) {
        ImportRecord next = queue.take();
        process(next);
    }
}
```

Hai vòng lặp trên là hai phần của pipeline và phải chạy đồng thời trên các thread riêng, không chạy tuần tự trong cùng một thread. Trong ứng dụng thực tế cần có tín hiệu kết thúc consumer, cơ chế dừng, timeout, xử lý exception và shutdown. `put()` có thể chờ vô hạn nếu consumer chết; cân nhắc `offer(record, timeout, unit)` và cách xử lý khi hết thời gian.

Queue giới hạn theo số phần tử vẫn có thể tiêu thụ quá nhiều bộ nhớ nếu kích thước mỗi phần tử biến động lớn. Khi payload có kích thước không đồng nhất, hãy giới hạn theo byte hoặc đặt giới hạn kích thước tối đa cho từng phần tử. Theo dõi queue depth, queue bytes, tuổi phần tử lâu nhất và thời gian chờ.

## 8. Bounded concurrency: giới hạn số việc đang chạy

Ngay cả khi queue hữu hạn, việc chạy quá nhiều batch song song vẫn có thể làm working set tăng. Nếu mỗi tác vụ giữ một batch 5 MiB và có 40 tác vụ đồng thời, riêng batch có thể giữ khoảng 200 MiB.

Một ngân sách thô cho concurrency:

\[
M_{parallel} \approx N_{active} \times M_{per\ task} + M_{queue}
\]

`N_active` là số tác vụ đồng thời và `M_per task` là working set cực đại hoặc percentile cao của một tác vụ. Hãy giới hạn cả active tasks lẫn queue. Không submit hàng triệu `CompletableFuture` vào một executor có queue không giới hạn chỉ vì mỗi task nhỏ.

Ví dụ executor có số worker và queue cố định:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int workers = 4;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

`CallerRunsPolicy` làm thread submit thực hiện tác vụ khi executor quá tải, qua đó có thể tạo backpressure tự nhiên. Chính sách này không phù hợp với mọi nơi, ví dụ thread event loop hoặc request thread có latency nghiêm ngặt. Có thể dùng `AbortPolicy` để từ chối và xử lý rõ ràng. Lựa chọn rejection policy cần dựa trên ngữ cảnh và bảo đảm không làm hỏng giao thức gọi.

## 9. Checkpoint, retry và tính nhất quán

Xử lý theo trang/lô thường kéo dài và có thể bị gián đoạn. **Checkpoint** lưu vị trí đã xử lý thành công để job có thể tiếp tục mà không phải bắt đầu lại từ đầu.

Checkpoint có thể là:

- Khóa cuối cùng đã xử lý trong keyset pagination.
- Offset byte hoặc vị trí record trong file.
- ID message hoặc sequence number đã xác nhận.
- Trang/lô cuối đã commit trong database.

Checkpoint phải được cập nhật theo thứ tự nhất quán với kết quả xử lý. Nếu ghi checkpoint trước khi commit dữ liệu, sự cố có thể khiến job bỏ qua phần chưa ghi. Nếu commit dữ liệu xong nhưng chưa ghi checkpoint, job có thể chạy lại phần đã ghi. Vì vậy, thao tác ghi cần idempotent hoặc kết quả và checkpoint cần được commit nguyên tử trong cùng transaction khi có thể.

Ví dụ, job xử lý các đơn hàng theo ID:

1. Đọc các ID lớn hơn `last_processed_id` theo thứ tự tăng dần.
2. Xử lý một batch và ghi kết quả bằng khóa duy nhất để tránh insert trùng.
3. Commit kết quả cùng checkpoint trong cùng transaction nếu dữ liệu nằm cùng database.
4. Chỉ chuyển sang batch tiếp theo sau khi commit thành công.

Nếu sink là dịch vụ bên ngoài, không phải lúc nào cũng có transaction phân tán. Có thể dùng idempotency key, outbox/inbox pattern hoặc cơ chế deduplication để xử lý retry an toàn.

## 10. Những cách vô tình làm mất lợi ích của streaming

Một pipeline có thể bắt đầu bằng streaming nhưng vẫn dùng bộ nhớ tăng theo tổng dữ liệu nếu một tầng giữ lại kết quả:

- Dùng `Files.readAllLines()` hoặc `InputStream.readAllBytes()` với file lớn.
- Gọi `ResultSet` rồi map toàn bộ kết quả vào `List` trước khi xử lý.
- Dùng `Stream.toList()` hoặc `collect(toList())` cho nguồn rất lớn.
- Gửi mọi phần tử vào queue không giới hạn.
- Giữ toàn bộ response body hoặc payload trong cache để phục vụ debug.
- ORM giữ entity trong persistence context sau khi batch đã xử lý.
- Tạo các task async giữ reference tới payload cho đến khi task hoàn tất.
- Dùng retry queue không giới hạn khi downstream đang lỗi.
- Ghi log toàn bộ object/payload hoặc lưu exception context chứa object graph lớn.

Hãy kiểm tra toàn bộ đường đi dữ liệu, từ nguồn đến sink. Một tầng cuối cùng tích lũy dữ liệu vẫn có thể làm heap tăng dù tầng đọc đã xử lý theo chunk.

## 11. Đo lường working set và hiệu quả

Không chọn batch size chỉ bằng cảm giác. Cần đo heap và hành vi xử lý dưới workload đại diện.

### Metric nên theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Heap | Used, committed, max và live set sau GC | Xem dữ liệu có được giải phóng sau mỗi trang/lô hay không |
| Allocation | Allocation rate, object allocation theo class | Phát hiện tạo quá nhiều object trung gian hoặc bản sao payload |
| GC | Young/old GC count, pause time, promotion, allocation failure | Xem batch/streaming có làm tăng GC pressure hay giữ object lâu không |
| Pipeline | Page/batch size, active batch, queue depth/bytes, processing time | Liên hệ cấu hình với working set và throughput |
| I/O | Fetch latency, database round trip, read/write throughput | Xác định batch nhỏ có tạo overhead I/O quá lớn không |
| Đầu ra | Records/sec, error rate, retry, checkpoint lag | Đánh giá hiệu quả và khả năng phục hồi |
| Container | RSS/working set, direct memory và memory limit | Phát hiện bộ nhớ ngoài heap và nguy cơ OOM kill |

### Quan sát bằng công cụ JVM

- **JFR:** xem allocation sample, object allocation theo thread/class, GC và thời gian xử lý.
- **GC log:** xem tần suất GC, pause, heap sau GC và xu hướng promotion.
- **Heap histogram/heap dump:** xác định class nào giữ nhiều object và đường tham chiếu giữ object sống.
- **Native Memory Tracking:** khi được bật, hỗ trợ phân tích một số nhóm native memory của JVM; không đại diện toàn bộ memory kernel/container.
- **Metrics ứng dụng:** ghi batch size, queue depth, active task, thời gian từng giai đoạn và số byte đang giữ.

Một thử nghiệm hữu ích là chạy cùng workload với nhiều batch size, ví dụ 100, 250, 500 và 1.000 phần tử. So sánh throughput, p95/p99 processing time, peak heap, live set sau GC, allocation rate, GC pause và số lỗi. Chọn điểm cân bằng giữa throughput và memory headroom.

### Xác định working set có thực sự giảm

Sau khi hoàn thành một trang hoặc batch, quan sát heap sau GC hoặc live object trend. Nếu heap tăng theo từng batch và không ổn định, có thể còn reference bị giữ trong cache, collection, session hoặc queue. Nếu heap dao động lớn nhưng live set sau GC ổn định, có thể allocation rate cao nhưng không nhất thiết có leak. Cần kết hợp heap dump, allocation profile và GC log để phân biệt.

## 12. Ví dụ tổng hợp: import file lớn vào database

Giả sử một file chứa 5 triệu bản ghi CSV. Mỗi record khi parse thành object chiếm trung bình 1,5 KiB; nếu tải toàn bộ vào một list, riêng object graph có thể cần xấp xỉ:

\[
5.000.000 \times 1,5\ \text{KiB} \approx 7,15\ \text{GiB}
\]

Con số thực tế có thể cao hơn do `ArrayList`, reference, String, byte array, object header và dữ liệu trung gian. Một container có heap limit 4 GiB không thể giữ toàn bộ tập này.

Thiết kế theo luồng và batch:

1. Đọc file bằng `BufferedReader` từng dòng.
2. Parse và validate từng record.
3. Thêm record hợp lệ vào batch tối đa 250 phần tử.
4. Khi batch đầy, ghi bằng JDBC batch và commit.
5. Ghi checkpoint theo vị trí record đã commit.
6. Xóa nội dung batch hoặc tạo batch mới, rồi tiếp tục đọc.
7. Giới hạn số batch đồng thời; trong ví dụ ban đầu chỉ chạy một batch tại một thời điểm.

Nếu mỗi record chiếm 1,5 KiB và batch có 250 phần tử, phần object record vào khoảng 375 KiB. Cộng thêm buffer đọc, JDBC driver buffer, statement parameter, transaction state và object trung gian, working set vẫn cần đo nhưng nhỏ hơn rất nhiều so với giữ 5 triệu record. Nếu tăng concurrency lên 8 batch, phần record có thể tăng gần 8 lần; do đó không nên thêm worker mà không tính lại ngân sách.

Khi database chậm, producer đọc file cần bị chặn bởi batch/queue hữu hạn. Nếu producer tiếp tục đọc nhanh và giữ các record trong queue, lợi ích streaming sẽ biến mất. Nếu một batch lỗi, cần xác định commit đã xảy ra chưa, rollback phần hiện tại và retry an toàn dựa trên khóa duy nhất hoặc checkpoint.

## 13. Chọn chiến lược phù hợp

| Nhu cầu | Chiến lược gợi ý | Lý do |
|---|---|---|
| API hiển thị danh sách và cần nhảy trang | Offset pagination cho tập vừa; keyset/cursor cho tập lớn hoặc cuộn tiếp | Cân bằng tính tiện dụng và chi phí truy vấn |
| Quét hàng triệu dòng theo khóa | Keyset pagination hoặc database cursor | Tránh offset lớn và giữ mỗi phần dữ liệu có giới hạn |
| Import file lớn | Streaming reader + batch ghi | Không materialize toàn file và giảm round trip ghi |
| Export file lớn | Đọc theo cursor/page + streaming writer | Ghi kết quả từng phần, tránh giữ toàn bộ output |
| Gửi nhiều request đến API | Batch endpoint nếu được hỗ trợ, concurrency giới hạn và queue hữu hạn | Giảm overhead nhưng kiểm soát tải downstream |
| Xử lý event liên tục | Streaming consumer với backpressure và checkpoint | Điều tiết tốc độ và phục hồi sau lỗi |
| ORM cập nhật nhiều entity | Batch write, flush/clear theo chunk phù hợp | Giới hạn persistence context và dirty checking |

Không có một kích thước trang hoặc batch tối ưu cho mọi hệ thống. Chọn dựa trên kích thước object thực tế, giới hạn heap/container, thời gian xử lý, throughput, latency, transaction semantics và khả năng retry.

## 14. Quy trình triển khai và kiểm chứng

1. **Đo baseline:** ghi heap live set, allocation rate, GC, thời gian xử lý và throughput khi chạy cách hiện tại.
2. **Xác định nguồn giữ dữ liệu:** database result, file parser, collection, ORM session, queue, cache hay task async.
3. **Chọn ranh giới phần việc:** page size, batch size, chunk size và concurrency; tính bộ nhớ cực đại ước lượng.
4. **Thiết kế thứ tự và checkpoint:** chọn keyset/snapshot, transaction boundary, idempotency và cách retry.
5. **Giới hạn mọi buffer/queue:** kiểm tra cả tầng producer, transform và sink; đặt timeout và backpressure.
6. **Đo lại dưới tải đại diện:** so sánh throughput, latency, peak heap, live set sau GC, allocation và lỗi.
7. **Thử tình huống lỗi:** downstream chậm, batch lỗi, process restart, record bất thường và dữ liệu thay đổi trong lúc quét.
8. **Theo dõi sau triển khai:** cảnh báo queue tăng, heap sau GC tăng liên tục, allocation rate bất thường, checkpoint lag và retry tăng.

Khi tối ưu, chỉ thay đổi một hoặc một nhóm biến có quan hệ rõ ràng, chẳng hạn page size hoặc concurrency, để biết nguyên nhân của kết quả. Một thay đổi giảm heap nhưng làm database quá tải hoặc kéo dài transaction không phải cải thiện toàn hệ thống.

## 15. Những điểm cần ghi nhớ

- Working set là dữ liệu và trạng thái phải giữ trong bộ nhớ tại một thời điểm; nó khác tổng dữ liệu cần xử lý.
- Pagination giới hạn số dòng được truy xuất mỗi lần; keyset/cursor thường phù hợp hơn offset khi quét tập dữ liệu lớn.
- Batch gom công việc để giảm overhead nhưng batch quá lớn hoặc quá nhiều batch đồng thời sẽ làm tăng heap và transaction state.
- Streaming đọc/biến đổi/ghi từng phần; lợi ích mất đi nếu bất kỳ tầng nào tích lũy toàn bộ dữ liệu hoặc dùng queue không giới hạn.
- Backpressure, queue hữu hạn và bounded concurrency giữ số phần tử đang chờ/đang xử lý trong ngân sách.
- Checkpoint phải nhất quán với commit; retry cần idempotency hoặc cơ chế chống ghi trùng.
- ORM persistence context, cache, task async và log có thể giữ reference sau khi batch đã hoàn tất.
- Đo live set, allocation rate, GC, queue, throughput và latency để chọn page/batch size dựa trên dữ liệu thực tế.

Xử lý theo trang, theo lô và streaming giúp ứng dụng làm việc với tập dữ liệu lớn mà không cần giữ toàn bộ dữ liệu trên heap. Khi kết hợp kích thước phần việc hợp lý, vòng đời reference rõ ràng, queue hữu hạn và checkpoint an toàn, runtime có thể duy trì working set ổn định, giảm áp lực GC và phục hồi tốt hơn khi tải hoặc dependency biến động.
