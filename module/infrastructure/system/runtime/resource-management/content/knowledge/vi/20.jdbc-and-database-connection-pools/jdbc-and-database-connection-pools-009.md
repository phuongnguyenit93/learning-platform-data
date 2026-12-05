# Fetch size, phân trang và ngân sách bộ nhớ cho kết quả truy vấn

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Kết quả JDBC lớn là một nguồn tiêu thụ tài nguyên đáng kể: driver có thể buffer hàng dữ liệu trong heap, ứng dụng có thể giữ object đã map, `ResultSet` giữ statement và connection trong lúc đọc, còn database có thể giữ cursor hoặc transaction snapshot.

Ba kỹ thuật cần phối hợp là **fetch size**, **pagination** và **memory budget**. Fetch size điều chỉnh gợi ý số hàng driver lấy mỗi lượt; pagination chia một truy vấn lớn thành các trang có giới hạn; memory budget đặt giới hạn cho dữ liệu driver buffer, object ứng dụng, LOB, số truy vấn đồng thời và connection bị giữ. Không kỹ thuật đơn lẻ nào tự bảo đảm bộ nhớ bounded: driver có thể bỏ qua fetch size, ứng dụng vẫn có thể gom toàn bộ kết quả vào một `List`, hoặc nhiều query lớn có thể chạy đồng thời.

## 1. Vì sao kết quả truy vấn lớn gây áp lực runtime?

Một truy vấn trả về nhiều hàng đi qua nhiều lớp:

1. Database thực thi plan, đọc index/table và tạo row result.
2. Database/driver trao đổi dữ liệu qua network protocol.
3. JDBC driver buffer một hoặc nhiều batch hàng.
4. `ResultSet` chuyển giá trị cột thành kiểu Java khi ứng dụng đọc.
5. Mapper tạo DTO/entity/string/collection.
6. Ứng dụng xử lý, cache hoặc giữ kết quả cho bước tiếp theo.

Mỗi lớp có thể giữ dữ liệu cùng lúc. Ví dụ driver đang giữ batch tiếp theo trong khi ứng dụng vẫn giữ DTO của batch trước. Nếu ứng dụng thêm mọi DTO vào một `ArrayList`, bộ nhớ tăng theo tổng số hàng dù fetch size nhỏ.

### Các nguồn bộ nhớ chính

- **Driver buffers:** byte buffer, row cache, decoded value và metadata do JDBC driver quản lý.
- **Application objects:** DTO, entity, `String`, array, collection và object graph được map từ `ResultSet`.
- **LOB data:** `BLOB`/`CLOB` có thể được materialize thành `byte[]` hoặc `String` lớn nếu đọc sai API.
- **In-flight work:** nhiều query/worker đồng thời, mỗi query giữ batch riêng.
- **Queue và downstream buffer:** dữ liệu đã đọc nhưng đang chờ xử lý hoặc gửi sang dịch vụ khác.
- **Native/network memory:** socket buffer và một số vùng nhớ của driver/JVM không nhất thiết nằm hoàn toàn trong Java heap.

Vì vậy, cần đo cả heap, allocation rate, RSS/native memory, connection pool và số query đang mở.

## 2. Fetch size trong JDBC là gì?

`Statement.setFetchSize(int)` là gợi ý cho JDBC driver về số hàng nên lấy khi cần thêm dữ liệu từ database. Có thể đặt trên `Statement` hoặc `PreparedStatement` trước khi thực thi:

```java
try (PreparedStatement statement = connection.prepareStatement(SQL)) {
    statement.setFetchSize(500);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            processRow(rows);
        }
    }
}
```

Giá trị `500` có nghĩa driver được gợi ý lấy khoảng 500 hàng mỗi lượt. Nó **không phải** giới hạn tổng số hàng của query, cũng không phải giới hạn byte chính xác. Driver có thể coi đây là hint, áp dụng policy riêng hoặc bỏ qua tùy database, protocol và cấu hình.

### Các điểm cần nhớ

- Fetch size tính theo số hàng, không phải số byte.
- Hàng có 3 cột nhỏ và hàng có một LOB nhiều megabyte có chi phí rất khác nhau.
- `setFetchSize(0)` thường yêu cầu dùng default behavior của driver.
- Fetch size thường phải được đặt trước khi execute query để ảnh hưởng cách driver fetch.
- Fetch size không ngăn ứng dụng tích lũy mọi hàng vào heap.
- Fetch size lớn hơn có thể giảm round trip nhưng tăng batch buffer và memory peak.
- Fetch size quá nhỏ có thể tăng network round trip, thời gian giữ connection và transaction.

## 3. Fetch size không phải pagination

Hai cơ chế giải quyết hai vấn đề khác nhau:

| Cơ chế | Điều khiển điều gì? | Có giới hạn tổng kết quả không? |
|---|---|---|
| Fetch size | Cách driver lấy dữ liệu theo batch | Không |
| SQL pagination (`LIMIT/OFFSET`, `FETCH`) | Số hàng truy vấn trả về trong một page | Có, theo từng query |
| Keyset pagination | Vị trí tiếp tục dựa trên khóa sắp xếp | Có, theo từng query |
| `Statement.setMaxRows()` | Số hàng tối đa JDBC statement trả về | Có, nhưng không thay thế page navigation |

Ví dụ query trả 2 triệu hàng với fetch size 200 vẫn là một result set có 2 triệu hàng. Nếu ứng dụng duyệt tuần tự và không giữ lại hàng cũ, bộ nhớ có thể bounded theo driver batch và object hiện tại. Nhưng cursor/connection có thể bị giữ lâu. Nếu ứng dụng cần checkpoint, retry hoặc chia workload, pagination thường phù hợp hơn.

## 4. Chọn fetch size theo kích thước hàng và workload

Fetch size cần được đo trên workload thật. Có thể bắt đầu với các mức như 100, 500 hoặc 1.000 hàng, nhưng không có giá trị đúng cho mọi driver/query.

Các yếu tố ảnh hưởng:

- Số cột và kiểu dữ liệu được chọn.
- Độ dài trung bình và p95/p99 của `VARCHAR`, JSON, binary và LOB.
- Cách driver buffer: row-based, byte-based, cursor hoặc prefetch.
- Network latency giữa ứng dụng và database.
- Tốc độ xử lý từng hàng ở ứng dụng.
- Số query đồng thời.
- Heap limit, container memory limit và connection pool size.
- Thời gian transaction/cursor được phép tồn tại.

### Quy tắc thực tế

- Bắt đầu bằng fetch size vừa phải và tăng dần trong benchmark.
- Theo dõi heap peak, allocation rate, GC pause, query duration và connection hold time.
- Với hàng rộng hoặc có LOB, giảm fetch size và stream LOB riêng.
- Với hàng nhỏ, network latency cao và consumer nhanh, batch lớn hơn có thể cải thiện throughput.
- Không chọn fetch size chỉ dựa vào số hàng; tính cả byte/row và concurrency.

## 5. Driver behavior khác nhau

JDBC quy định `setFetchSize()` là hint. Cách biến hint thành cursor hoặc batch fetch phụ thuộc driver.

### PostgreSQL JDBC

Với PostgreSQL JDBC driver, cursor-based fetching thường yêu cầu transaction không ở auto-commit mode, `ResultSet` kiểu forward-only và fetch size dương. Nếu auto-commit bật, driver có thể lấy toàn bộ kết quả theo behavior mặc định thay vì dùng cursor như mong đợi. Chi tiết còn phụ thuộc phiên bản driver và query.

### MySQL Connector/J

MySQL Connector/J có nhiều chế độ đọc kết quả. Cursor fetch phía server thường cần cấu hình `useCursorFetch=true` cùng fetch size dương; driver có thể dùng server-side prepared statement tùy cấu hình. Một số phiên bản/chế độ streaming cũ dùng giá trị đặc biệt `Integer.MIN_VALUE`. Đây là behavior riêng của Connector/J, không phải quy tắc JDBC portable; không sao chép sentinel đó sang driver khác.

### Oracle JDBC

Oracle JDBC có cơ chế row prefetch/fetch size để điều khiển số hàng lấy mỗi round trip. Tên API và default có thể thay đổi theo driver/version. LOB prefetch và kiểu dữ liệu cũng ảnh hưởng memory.

### SQL Server và các driver khác

Driver có thể dùng cursor, adaptive buffering hoặc cơ chế riêng. Đọc tài liệu đúng phiên bản driver và xác minh bằng quan sát network/memory. Không kết luận streaming chỉ vì `setFetchSize(500)` không ném exception.

## 6. Streaming ResultSet và vòng đời connection

Streaming giúp ứng dụng xử lý từng hàng hoặc từng batch mà không materialize toàn bộ kết quả. Nhưng một `ResultSet` đang mở thường giữ `Statement` và `Connection` cho đến khi đọc xong hoặc đóng. Với connection pool, connection đó vẫn đang được borrow và không thể cấp cho request khác.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

void exportRows(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT id, status FROM orders ORDER BY id",
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {
        statement.setFetchSize(500);
        statement.setQueryTimeout(30);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                exportOne(rows.getLong("id"), rows.getString("status"));
            }
        }
    }
}
```

Ví dụ thể hiện ownership theo scope: `ResultSet` đóng trước `PreparedStatement`, rồi `Connection` được trả về pool. `TYPE_FORWARD_ONLY` và `CONCUR_READ_ONLY` thể hiện truy vấn chỉ đọc tiến; driver vẫn quyết định cách triển khai fetch. `setQueryTimeout(30)` là timeout của statement theo contract/driver, không phải deadline tổng cho toàn bộ export.

### Streaming có thể giữ connection rất lâu

Nếu `exportOne()` gọi network service hoặc xử lý CPU nặng trong mỗi vòng lặp, cursor có thể mở hàng phút. Khi đó:

- Connection bị giữ, làm pool thiếu slot.
- Transaction/cursor sống lâu ở database.
- Snapshot/MVCC có thể giữ phiên bản dữ liệu cũ và làm tăng vacuum/cleanup pressure tùy database.
- Một lỗi giữa chừng có thể buộc query chạy lại từ đầu nếu không có checkpoint.

Giữ processing trong loop nhanh và bounded. Nếu downstream chậm, cân nhắc đọc từng page hữu hạn vào batch nhỏ, đóng connection rồi mới xử lý downstream; đổi lại phải quản lý checkpoint và consistency giữa các page.

## 7. Transaction và cursor fetch

Một số driver chỉ stream qua server-side cursor khi transaction đang mở. Ví dụ PostgreSQL JDBC thường cần `autoCommit=false` cho cursor fetch. Điều này kéo theo transaction tồn tại trong suốt quá trình đọc.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setReadOnly(true);
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement = connection.prepareStatement(
                SQL, ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY)) {
            statement.setFetchSize(500);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    processRow(rows);
                }
            }
        }
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

Đây là mẫu transaction tổng quát; điều kiện cursor và cách driver quản lý transaction phải được xác minh theo database. Không để transaction đọc mở lâu hơn cần thiết. `setReadOnly(true)` là hint/thuộc tính connection theo driver; nó không thay thế quyền database chỉ đọc.

### Đừng nhầm streaming với không dùng tài nguyên server

Cursor giảm lượng dữ liệu client giữ cùng lúc, nhưng server vẫn phải giữ cursor state, query execution context và transaction resources. Streaming chuyển một phần áp lực từ heap client sang thời gian giữ connection/transaction và state phía database. Cần cân bằng cả hai phía.

## 8. Chọn cột cần thiết và giảm row width

`SELECT *` có thể tải nhiều cột không cần thiết, bao gồm JSON, text lớn, binary hoặc LOB. Fetch size 500 hàng rộng có thể tiêu tốn nhiều bộ nhớ hơn fetch size 2.000 hàng nhỏ.

Ưu tiên:

- Chỉ chọn các cột thực sự cần cho tác vụ.
- Tránh lấy LOB nếu chỉ cần metadata hoặc length.
- Dùng projection/DTO thay vì materialize entity graph không cần thiết.
- Không eager-load quan hệ phụ cho từng row nếu có thể tạo N+1 query.
- Kiểm tra kiểu dữ liệu và conversion của driver.
- Dùng index và query plan phù hợp để tránh database phải scan/sort quá nhiều hàng.

Fetch size không sửa một query có plan tệ. Nếu database mất 40 giây để sort toàn bộ bảng trước khi trả page đầu, giảm fetch size không giải quyết được chi phí thực thi đó.

## 9. Pagination bằng LIMIT và OFFSET

Offset pagination chia kết quả thành các page theo vị trí:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_at, id
LIMIT ? OFFSET ?;
```

Ứng dụng tính `offset = pageNumber * pageSize`, bind `LIMIT` và `OFFSET` theo cú pháp database hỗ trợ. PostgreSQL/MySQL có cú pháp `LIMIT/OFFSET`; SQL Server và Oracle có cú pháp phân trang khác theo phiên bản. Dùng prepared statement để bind giá trị và tránh ghép chuỗi SQL từ input.

### Bắt buộc có thứ tự ổn định

Không phân trang bằng `LIMIT/OFFSET` nếu thiếu `ORDER BY` xác định. Database không bảo đảm thứ tự hàng khi không có order. Ngay cả khi order theo một cột không duy nhất, các hàng bằng nhau có thể đổi vị trí giữa page.

Thêm unique tie-breaker, ví dụ `ORDER BY created_at, id`, trong đó `id` duy nhất. Thứ tự phải nhất quán ở mọi page.

### Offset lớn có thể đắt

Để trả page có offset 900.000, database có thể phải đọc/loại bỏ nhiều hàng trước khi trả 100 hàng cuối, tùy plan và index. Chi phí tăng theo offset và có thể gây latency cao. Offset phù hợp cho page nhỏ hoặc giao diện cần nhảy đến số trang bất kỳ; với batch export sâu, keyset pagination thường hiệu quả hơn.

## 10. JDBC code cho LIMIT/OFFSET

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

List<OrderRow> loadPage(Connection connection, long tenantId,
                        int pageSize, long offset) throws SQLException {
    if (pageSize <= 0 || pageSize > 1_000) {
        throw new IllegalArgumentException("Invalid page size");
    }
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    String sql = "SELECT id, created_at, status FROM orders "
        + "WHERE tenant_id = ? ORDER BY created_at, id LIMIT ? OFFSET ?";

    List<OrderRow> page = new ArrayList<>(pageSize);
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, tenantId);
        statement.setInt(2, pageSize);
        statement.setLong(3, offset);
        statement.setFetchSize(pageSize);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                page.add(new OrderRow(
                    rows.getLong("id"),
                    rows.getTimestamp("created_at").toInstant(),
                    rows.getString("status")));
            }
        }
    }
    return page;
}
```

Ví dụ giả định database hỗ trợ `LIMIT ? OFFSET ?` và `OrderRow` là DTO nhỏ. Kích thước page bị giới hạn ở 1.000 để tránh client yêu cầu một page quá lớn. `setFetchSize(pageSize)` chỉ là hint cho driver; `LIMIT` mới giới hạn số hàng SQL trả về. Không trả `page` rồi gom vô hạn mọi page vào một list lớn nếu mục tiêu là bounded memory.

## 11. Keyset pagination (seek method)

Keyset pagination dùng giá trị khóa của hàng cuối page trước để tìm page tiếp theo, thay vì bỏ qua một số lượng lớn hàng.

Giả sử thứ tự tăng dần theo `(created_at, id)`, query tiếp theo có thể là:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = ?
  AND (
      created_at > ?
      OR (created_at = ? AND id > ?)
  )
ORDER BY created_at, id
LIMIT ?;
```

Sau khi đọc page, lấy cặp `(created_at, id)` của hàng cuối và dùng làm cursor cho page tiếp. Điều kiện lexicographic đảm bảo các hàng có cùng timestamp vẫn được phân biệt bởi `id`.

### Vì sao keyset thường ổn định hơn offset?

- Không phải scan/skip toàn bộ hàng trước vị trí page trong nhiều plan phù hợp.
- Thêm hàng mới trước cursor không làm dịch vị trí page tiếp theo như offset.
- Không cần tính offset lớn.
- Phù hợp batch job duyệt tuần tự và checkpoint theo khóa.

Keyset không hỗ trợ nhảy tùy ý tới page số 500 nếu không có cursor của page trước. Query cần index phù hợp, ví dụ index ghép `(tenant_id, created_at, id)` theo thứ tự truy vấn.

### Null và sort direction

Ví dụ trên giả định `created_at` không null và thứ tự tăng dần. Nếu sort key cho phép null, phải xác định `NULLS FIRST/LAST` và biểu diễn cursor predicate tương ứng. Nếu sort descending, đổi toán tử so sánh và thứ tự. Luôn dùng một tie-breaker duy nhất, ổn định.

## 12. Keyset pagination trong JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

List<OrderRow> loadAfter(Connection connection, long tenantId,
                         Instant lastCreatedAt, long lastId,
                         int pageSize) throws SQLException {
    if (pageSize <= 0 || pageSize > 1_000) {
        throw new IllegalArgumentException("Invalid page size");
    }
    String sql = "SELECT id, created_at, status FROM orders "
        + "WHERE tenant_id = ? AND (created_at > ? "
        + "OR (created_at = ? AND id > ?)) "
        + "ORDER BY created_at, id LIMIT ?";

    List<OrderRow> page = new ArrayList<>(pageSize);
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, tenantId);
        statement.setTimestamp(2, Timestamp.from(lastCreatedAt));
        statement.setTimestamp(3, Timestamp.from(lastCreatedAt));
        statement.setLong(4, lastId);
        statement.setInt(5, pageSize);
        statement.setFetchSize(pageSize);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                page.add(mapOrder(rows));
            }
        }
    }
    return page;
}
```

Đoạn mã minh họa cursor không-null và DTO `OrderRow`; `mapOrder()` là mapper của ứng dụng. Cần giữ chính xác giá trị cursor theo precision của cột database: nếu chuyển timestamp sang độ chính xác thấp hơn rồi dùng lại, có thể bỏ sót hoặc lặp hàng có timestamp sát nhau. Với page đầu, dùng query riêng không có predicate cursor hoặc một sentinel được thiết kế rõ; không truyền `null` vào so sánh `>` rồi mong SQL coi đó là đầu bảng.

## 13. Consistency giữa các page

Phân trang nhiều query không tự động tạo một snapshot nhất quán. Trong lúc job chạy, dữ liệu có thể insert, delete hoặc update:

- Offset page có thể bỏ sót hoặc lặp hàng khi các hàng trước vị trí bị thêm/xóa.
- Keyset tránh dịch offset nhưng hàng có sort key bị thay đổi vẫn có thể bị bỏ qua hoặc xuất hiện lại.
- Hàng mới có key lớn hơn cursor có thể được đưa vào các page sau, dù không tồn tại lúc job bắt đầu.

Chọn semantics theo nghiệp vụ:

- **Snapshot export:** cần một snapshot nhất quán; dùng transaction/isolation hoặc database snapshot mechanism phù hợp, nhưng chú ý transaction dài giữ connection và MVCC resources.
- **Incremental scan:** dùng immutable monotonic key hoặc watermark, lưu checkpoint và chấp nhận dữ liệu mới sau watermark thuộc lần chạy sau.
- **Best-effort listing:** chấp nhận dữ liệu thay đổi trong lúc duyệt, nhưng document rõ khả năng thiếu/trùng.

### Watermark và checkpoint

Có thể chốt một upper bound lúc bắt đầu, ví dụ `max(id)` hoặc `created_at <= cutoff`, rồi keyset scan đến bound đó. Điều này ngăn phần lớn row mới xuất hiện sau thời điểm bắt đầu lọt vào job, nếu khóa phù hợp và bất biến. Với dữ liệu cập nhật/xóa, cần snapshot hoặc logic version/checkpoint mạnh hơn.

Checkpoint chỉ được ghi sau khi page đã xử lý thành công theo semantics side effect. Nếu checkpoint trước commit side effect, crash có thể làm mất dữ liệu; nếu side effect commit trước checkpoint, retry có thể xử lý trùng. Dùng idempotency/deduplication hoặc transaction/outbox khi cần.

## 14. Page size và fetch size phối hợp thế nào?

Pagination giới hạn số hàng của mỗi query; fetch size điều chỉnh cách driver lấy những hàng đó. Với page size 500 và fetch size 500, driver có thể lấy page trong một batch, nhưng không có bảo đảm một round trip. Với page size 5.000 và fetch size 500, driver có thể fetch nhiều batch cho một page.

Một số cách phối hợp:

- Page nhỏ + fetch size tương đương: memory dễ kiểm soát, nhiều query/round trip hơn.
- Page lớn + fetch size nhỏ: giảm số query page nhưng giữ cursor lâu và nhiều lần fetch.
- Page lớn + fetch size lớn: throughput có thể cao nhưng memory peak và thời gian decode batch tăng.
- Page nhỏ + fetch size lớn hơn page: hint có thể không có tác dụng vì SQL đã giới hạn số hàng.

Chọn page size theo checkpoint/retry/consistency; chọn fetch size theo driver/network/memory. Hai giá trị có liên quan nhưng không đồng nghĩa.

## 15. Ngân sách bộ nhớ cho kết quả truy vấn

Ước lượng memory peak cho một query:

\[
M_{query} \approx F \times (B_{driverRow} + B_{mappedRow}) + B_{appQueue} + B_{LOB}
\]

Trong đó `F` là fetch size hiệu dụng (không nhất thiết bằng giá trị hint), `B_driverRow` là byte/buffer driver giữ cho một hàng, `B_mappedRow` là chi phí object sau mapping, `B_appQueue` là dữ liệu chờ xử lý và `B_LOB` là LOB đang materialize/stream buffer.

Với `C` query đồng thời:

\[
M_{concurrent} \approx C \times M_{query} + M_{fixed}
\]

Đây là mô hình sizing gần đúng. Object header, alignment, string representation, driver internals, direct/native buffers, compression và GC timing làm số thực tế khác. Hãy dùng heap dump, JFR, allocation profiling và RSS/NMT để hiệu chỉnh.

### Ví dụ tính sơ bộ

Giả sử một batch hiệu dụng 500 hàng, mỗi hàng sau decode và map trung bình 4 KiB (driver + DTO cộng gộp), và mỗi query còn giữ 2 MiB buffer phụ:

\[
500 \times 4\,KiB + 2\,MiB \approx 4\,MiB
\]

Nếu có 20 query như vậy đồng thời, riêng phần dữ liệu ước lượng đã khoảng 80 MiB, chưa tính heap nền, queue downstream, LOB, connection objects và overhead khác. Nếu ứng dụng giữ tất cả 100.000 DTO, fetch size không còn là yếu tố giới hạn bộ nhớ chính.

## 16. Giới hạn concurrency theo memory và connection pool

Một query streaming thường giữ connection trong suốt thời gian `ResultSet` mở. Nếu pool có 30 connection và 30 export job chạy đồng thời, request nghiệp vụ khác có thể không còn connection để xử lý.

Đặt giới hạn riêng:

- Số export/report query đồng thời.
- Số page worker đang đọc database.
- Số batch đang chờ downstream.
- Số connection được phép dành cho bulk workload.
- Tổng byte đang giữ trong batch queue.

Có thể dùng semaphore/bulkhead để chỉ cho phép một số export lớn chạy đồng thời. Đừng dùng toàn bộ connection pool cho batch job; cân nhắc pool riêng hoặc workload class riêng nếu database và vận hành hỗ trợ.

### Pool sizing không bằng thread count

Một worker thread có thể giữ connection trong lúc query stream chạy; một virtual thread cũng vẫn giữ connection. Tăng thread không làm database có thêm capacity. Pool size phải dựa trên database max connections, query latency, transaction duration, downstream limits và số instance của service.

## 17. Tránh giữ toàn bộ kết quả trong heap

Đoạn code sau có thể làm heap tăng theo tổng số hàng:

```java
List<OrderRow> all = new ArrayList<>();
while (rows.next()) {
    all.add(mapOrder(rows));
}
```

Fetch size nhỏ không giải quyết vấn đề vì mọi DTO vẫn nằm trong `all`. Thay vào đó, xử lý từng hàng hoặc batch bounded:

```java
List<OrderRow> batch = new ArrayList<>(500);
while (rows.next()) {
    batch.add(mapOrder(rows));
    if (batch.size() == 500) {
        processBatch(batch);
        batch.clear();
    }
}
if (!batch.isEmpty()) {
    processBatch(batch);
}
```

`processBatch()` cần hoàn tất hoặc chuyển ownership dữ liệu theo queue bounded trước khi `clear()`. Nếu nó đưa batch vào unbounded executor queue, memory vẫn tăng theo tổng kết quả. Không giữ reference tới DTO sau khi xử lý nếu không cần.

### Backpressure cho downstream

Nếu database đọc nhanh hơn dịch vụ đích xử lý, producer phải chậm lại. Dùng bounded queue, semaphore hoặc reactive backpressure. Không tạo hàng nghìn future chứa DTO và không submit page vô hạn vào executor. Nếu downstream tạm ngừng, pause đọc database hoặc dừng job theo deadline.

## 18. BLOB/CLOB và dữ liệu hàng lớn

LOB có thể làm row size thay đổi rất lớn. Tránh gọi `getBytes()`/`getString()` cho nội dung nhiều megabyte nếu không cần giữ toàn bộ trong heap. Dùng `getBinaryStream()` hoặc `getCharacterStream()` và xử lý theo chunk.

```java
try (ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        try (InputStream content = rows.getBinaryStream("document_blob")) {
            copyToBoundedSink(content);
        }
    }
}
```

Stream LOB thường phụ thuộc `ResultSet`, statement và connection còn mở. Phải đọc xong/đóng stream trước khi chuyển sang hàng tiếp theo hoặc đóng result set, theo contract driver. Không enqueue LOB stream cho worker khác sau khi đóng connection. Nếu cần xử lý bất đồng bộ, spool sang file tạm có quota/ownership rõ hoặc copy sang bounded buffer trước khi release connection.

### Một row LOB có thể vượt budget dù fetch size bằng 1

Fetch size 1 vẫn không an toàn nếu một hàng chứa BLOB 2 GiB và ứng dụng materialize toàn bộ. Cần giới hạn LOB bytes, stream và kiểm tra kích thước trước khi tải nếu database cung cấp metadata đáng tin cậy; vẫn đếm byte thực tế khi đọc.

## 19. Query timeout, network timeout và deadline

`Statement.setQueryTimeout(seconds)` đặt giới hạn thời gian thực thi statement theo JDBC driver. Driver thường cố hủy statement khi hết thời gian, nhưng khả năng interrupt database operation và thời điểm trả về phụ thuộc driver/server.

`Connection.setNetworkTimeout(executor, milliseconds)` điều khiển thời gian chờ phản hồi network của connection theo JDBC API; khi hết timeout, connection có thể bị đánh dấu đóng. API này không thay thế query timeout hay deadline nghiệp vụ và cần dùng executor phù hợp.

Phân biệt:

| Giới hạn | Phạm vi |
|---|---|
| Pool acquisition timeout | Thời gian chờ mượn connection |
| Query timeout | Thời gian statement/query theo driver |
| Network timeout | Chờ network response của connection |
| Overall deadline | Toàn bộ queue wait, query, fetch, mapping và downstream processing |

Một query có thể trả hàng nhanh nhưng downstream xử lý chậm; `setQueryTimeout()` không giới hạn toàn bộ export. Dùng deadline monotonic ở tầng ứng dụng và dừng page/processing khi hết hạn. Khi cancel, đóng `ResultSet`/statement theo owner và kiểm tra connection có còn healthy để trả pool không.

## 20. Index, query plan và page latency

Pagination tốt cần query plan tốt. Với keyset query theo `(tenant_id, created_at, id)`, index ghép tương ứng có thể giúp database seek tới cursor và đọc tiếp theo thứ tự. Nếu filter/sort không khớp index, database có thể scan/sort nhiều dữ liệu cho mỗi page.

Kiểm tra:

- `EXPLAIN`/execution plan theo database.
- Rows estimated so với rows thực tế.
- Rows scanned/read so với rows returned.
- Sort/hash spill ra disk và temp space.
- Index selectivity và thứ tự cột index.
- Query latency theo page depth.
- Lock wait, I/O wait và buffer cache behavior.

Không thêm index chỉ dựa vào một query mà không xem write overhead và storage. Fetch size là client fetch control; nó không giảm số row database phải scan nếu SQL plan không hiệu quả.

## 21. Pool occupancy và thời gian giữ connection

Một query streaming có thể dùng ít heap nhưng giữ connection lâu. Connection pool đo active/idle/pending và acquisition wait; cần theo dõi thời gian từ borrow đến return.

Nếu batch job đọc 10 triệu hàng trong 20 phút trên một connection, pool có thể bị chiếm slot suốt 20 phút. Có thể chia thành keyset pages, đóng connection giữa các page và checkpoint để nhường slot; đổi lại mỗi page mở transaction/query mới và consistency phải được thiết kế.

### Không giữ connection khi gọi external service

Nếu mỗi row cần gọi HTTP service, không giữ `ResultSet`/connection mở trong lúc network call chậm nếu có thể tránh. Đọc một page bounded, đóng result set/connection, rồi xử lý page. Hoặc tách pipeline bằng bounded queue và có cơ chế backpressure. Việc chọn cách nào phụ thuộc snapshot consistency, latency và pool capacity.

## 22. Observability cho truy vấn lớn

Theo dõi theo query class/job, tránh gắn label có cardinality vô hạn như SQL literal hoặc tenant ID thô:

| Metric | Ý nghĩa |
|---|---|
| Query duration p50/p95/p99 | Thời gian thực thi/fetch theo query class |
| Rows returned | Số hàng thực tế ứng dụng đọc |
| Rows per page | Kích thước page thực tế |
| Effective fetch behavior | Số lần fetch/batch nếu driver expose |
| Page count and page latency | Phân tích chi phí theo độ sâu page |
| Bytes/LOB bytes read | Ước lượng dữ liệu qua network và LOB |
| Active cursor/resultset age | Phát hiện cursor mở quá lâu |
| Connection hold duration | Thời gian connection bị borrow |
| Pool active/idle/pending/acquire wait | Phát hiện pool exhaustion |
| Heap used/allocated/GC pause | Phát hiện materialization hoặc batch quá lớn |
| RSS/native/direct memory | Phát hiện driver/network memory ngoài heap |
| Transaction age | Phát hiện transaction/cursor sống lâu |
| Cleanup/cancel failures | Phát hiện resultset/statement không dừng đúng |

### Cảnh báo hữu ích

- Pool pending tăng cùng connection hold duration cao.
- Heap tăng theo số hàng đã đọc thay vì giữ ổn định theo batch.
- GC pause/allocation tăng khi export chạy.
- Page latency tăng mạnh theo offset.
- Transaction/cursor tồn tại quá lâu.
- LOB bytes hoặc row width vượt budget.
- Cancel query nhưng connection không trở lại pool hoặc bị evict liên tục.

## 23. Kiểm thử fetch size và pagination

Benchmark nên chạy với nhiều kích thước dữ liệu và concurrency:

1. Result set nhỏ hơn một fetch batch.
2. Result set lớn hơn nhiều lần fetch size.
3. Row hẹp và row rộng.
4. Có LOB nhỏ/lớn và stream LOB.
5. Fetch size 0/default, 100, 500, 1.000 và các mức phù hợp driver.
6. Offset page đầu và page sâu.
7. Keyset page với index đúng và thiếu index.
8. Một query và nhiều query đồng thời.
9. Consumer nhanh và consumer chậm.
10. Timeout/cancel giữa batch và connection pool return.
11. Insert/update/delete đồng thời trong lúc pagination.
12. Restart/resume job từ checkpoint.

Đo throughput, p95/p99, heap peak, allocation, GC, RSS, FD, connection hold duration, pool wait, database CPU/I/O và temp disk. Chạy trên đúng phiên bản database/JDBC driver/protocol của production.

## 24. Quy trình điều tra khi query lớn làm tăng heap hoặc cạn pool

1. **Xác định query và số hàng:** query trả bao nhiêu hàng, row width và LOB bytes thế nào?
2. **Kiểm tra cách đọc:** driver materialize toàn bộ hay cursor fetch; fetch size có thực sự được áp dụng?
3. **Kiểm tra ứng dụng:** có gom tất cả DTO vào list, cache hoặc queue không bounded không?
4. **Kiểm tra concurrency:** bao nhiêu query lớn chạy đồng thời và mỗi query giữ bao nhiêu batch?
5. **Kiểm tra pool:** connection hold duration, pending borrowers, cursor/transaction age.
6. **Kiểm tra pagination:** offset sâu, order không ổn định hoặc keyset predicate/index chưa phù hợp?
7. **Kiểm tra LOB:** có gọi `getBytes()`/`getString()` cho dữ liệu lớn không?
8. **Kiểm tra query plan:** rows scanned, sort, spill và index.
9. **Kiểm tra cancellation:** timeout có đóng result set/statement và trả/evict connection đúng không?
10. **Thử thay đổi có kiểm soát:** fetch size, page size, concurrency và bounded batch; đo lại heap/latency/pool.

Không tăng fetch size chỉ vì query chậm; nguyên nhân có thể là query plan, database lock hoặc downstream processing. Không tăng pool size nếu connection đang bị giữ quá lâu bởi export; điều đó có thể làm database quá tải hơn.

## 25. Ví dụ tổng hợp: export dữ liệu bằng keyset page và batch bounded

Một job cần export hàng triệu đơn hàng. Thiết kế phù hợp có thể:

1. Chọn cột cần thiết, tránh LOB nếu export không cần nội dung đó.
2. Xác định thứ tự bất biến/duy nhất `(created_at, id)` và index tương ứng.
3. Chốt watermark hoặc snapshot semantics cho lần export.
4. Đọc page 500 hàng bằng keyset pagination.
5. Đặt fetch size theo driver và đo thực tế.
6. Map page thành DTO nhỏ, không giữ toàn bộ export trong heap.
7. Xử lý/ghi batch vào file tạm hoặc sink bounded.
8. Đóng `ResultSet`, statement và connection sau mỗi page nếu consistency cho phép.
9. Persist checkpoint sau khi page được ghi bền vững theo semantics idempotent.
10. Áp giới hạn job concurrency, disk/memory budget, deadline và cancellation.
11. Khi restart, tiếp tục sau cursor checkpoint; tránh ghi trùng bằng output partition hoặc idempotent sink.
12. Theo dõi rows/page, page duration, heap, pool wait, connection hold và checkpoint lag.

Nếu yêu cầu một snapshot nhất quán duy nhất, không đóng/mở transaction tùy tiện giữa các page; dùng snapshot/export mechanism mà database hỗ trợ và đánh giá chi phí transaction dài. Nếu workload cho phép incremental scan theo watermark, keyset page với connection ngắn hạn thường dễ kiểm soát pool hơn.

## 26. Checklist review

Khi review code JDBC đọc kết quả lớn, hãy kiểm tra:

1. Có chọn đúng cột và tránh row/LOB quá rộng không?
2. `setFetchSize()` được đặt trước execute và behavior đã xác minh với đúng driver/version chưa?
3. Driver có thực sự cursor/stream hay vẫn materialize toàn bộ result không?
4. `ResultSet`, `Statement` và `Connection` được đóng theo đúng ownership không?
5. Cursor/transaction có giữ connection quá lâu không?
6. Fetch size, page size và concurrency có memory budget không?
7. Ứng dụng có gom toàn bộ kết quả hoặc dùng queue không bounded không?
8. Pagination có `ORDER BY` ổn định với unique tie-breaker không?
9. Offset sâu có gây scan/skip lớn; keyset có phù hợp không?
10. Keyset predicate, null ordering và index có khớp không?
11. Consistency giữa page, watermark và checkpoint có được định nghĩa không?
12. LOB có được stream thay vì materialize không?
13. Query timeout, network timeout và overall deadline có được phân biệt không?
14. Cancellation có cleanup cursor/statement và trả/evict connection đúng không?
15. Có metric heap, GC, row count, fetch/page duration, pool wait và transaction age không?

## 27. Những điểm cần ghi nhớ

- `setFetchSize()` là hint cho driver về số hàng mỗi lượt; không giới hạn tổng số hàng và không phải byte budget.
- Driver khác nhau về cursor/streaming; kiểm tra tài liệu và behavior của đúng database/JDBC driver/version.
- Streaming có thể giảm heap client nhưng giữ connection, cursor và transaction lâu hơn.
- `ResultSet`, `Statement` và `Connection` cần được đóng theo ownership; không trả connection về pool khi worker còn dùng result/LOB stream.
- Fetch size và page size là hai tham số khác nhau: fetch size điều khiển batch fetch, pagination giới hạn mỗi query.
- Offset pagination dễ nhảy page nhưng có thể đắt ở offset sâu và nhạy với dữ liệu thay đổi.
- Keyset pagination dùng cursor key ổn định, unique tie-breaker và index phù hợp; tốt cho duyệt tuần tự/checkpoint.
- Nhiều page query không tự tạo snapshot; phải xác định isolation, watermark hoặc semantics chấp nhận thay đổi.
- Không giữ toàn bộ DTO trong list; dùng batch/queue bounded và backpressure.
- Stream BLOB/CLOB theo chunk; fetch size nhỏ không bảo vệ khỏi một LOB rất lớn bị materialize.
- Memory budget phải tính fetch batch, mapped object, LOB, concurrency, queue và native memory.
- Theo dõi heap/GC/RSS, connection hold/pool wait, query/page latency, row/LOB bytes và transaction/cursor age.

Fetch size, pagination và memory budget cần được thiết kế cùng nhau. Khi driver fetch theo batch có kiểm soát, query được chia page ổn định, ứng dụng xử lý bằng batch bounded và connection/transaction được đóng đúng lúc, các truy vấn lớn có thể chạy với bộ nhớ dự đoán được mà không làm cạn connection pool hoặc gây áp lực quá mức lên database.
