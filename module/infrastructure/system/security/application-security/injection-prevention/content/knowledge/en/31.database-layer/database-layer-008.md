# Query timeout: giới hạn thời gian truy vấn và thu hồi tài nguyên database

## 1. Query timeout là gì và tại sao thuộc phòng vệ injection?

**Query timeout** là một giới hạn thời gian dành cho một thao tác truy vấn hoặc một phần vòng đời truy cập cơ sở dữ liệu. Khi vượt ngân sách, hệ thống có thể gửi yêu cầu hủy, chấm dứt thực thi phía server, trả lỗi cho caller hoặc đóng kết nối, tùy cơ chế và database driver. Mục tiêu là tránh một request giữ CPU, bộ nhớ, khóa hoặc connection quá lâu, làm chậm những request khác và có thể dẫn đến **denial of service (DoS)**.

Trong chương **Database layer** của mô-đun **Injection Prevention**, query timeout là **biện pháp phòng vệ chiều sâu**. Một lỗi SQL/NoSQL injection có thể cho input không tin cậy thay đổi cú pháp query, tạo phép nối tốn kém, truy vấn phạm vi lớn hoặc giữ khóa lâu. Query timeout có thể **hạn chế thời gian và tài nguyên chịu ảnh hưởng**, nhưng **không ngăn input trở thành cú pháp SQL** và không thay thế parameterized queries, kiểm tra quyền, giới hạn kết quả hay thiết kế index.

Bài học này cũng áp dụng cho truy vấn hợp lệ nhưng chậm: mất index, phân trang không hợp lý, lock contention, lỗi N+1, mạng chậm, pool cạn kết nối hoặc thay đổi query plan. Một hệ thống có timeout đúng vẫn cần đo, tối ưu và kiểm soát nguyên nhân gốc.

### Sau bài này, bạn cần nắm

1. Phân biệt **server-side statement timeout**, **lock wait timeout**, **client/driver timeout**, **connection timeout**, **transaction timeout**, **HTTP deadline** và **idle-in-transaction timeout**.
2. Hiểu vì sao lỗi timeout không luôn đồng nghĩa truy vấn đã ngừng hoặc transaction đã rollback.
3. Đặt ngân sách theo từng tầng, có thời gian dự phòng cho rollback, cleanup và response.
4. Áp dụng cơ chế phù hợp trong PostgreSQL, MySQL, SQL Server và MongoDB.
5. Gắn timeout với truy vấn có tham số bằng Node.js, Go, Python hoặc Java JDBC.
6. Tránh rò cấu hình session giữa request khi sử dụng connection pool.
7. Kiểm thử **hủy truy vấn thật, giải phóng kết nối, tính toàn vẹn transaction** và quyền nghiệp vụ.
8. Quan sát timeout mà không ghi lộ dữ liệu nhạy cảm hoặc gây retry storm.

## 2. Mô hình vấn đề: một request chiếm tài nguyên thế nào?

Giả sử API xem đơn hàng nhận `orderId` rồi gọi database. Nếu truy vấn dựa trên điều kiện không có index hoặc bị sửa thành truy vấn cực rộng, một request có thể giữ một DB connection và chiếm CPU/I/O trong nhiều giây hoặc phút. Nhiều request tương tự có thể làm cạn connection pool, khiến những request vô hại xếp hàng.

```mermaid
flowchart TD
    A["HTTP input / queue event"] --> B["Validation + authorization"]
    B --> C["Parameterized query / typed query builder"]
    C --> D["DB pool: chờ lấy connection"]
    D --> E["Driver gửi query"]
    E --> F["DB parse/plan, chờ lock, thực thi"]
    F --> G["Đọc rows / stream response"]
    G --> H["Commit/rollback + cleanup"]
    C -.-> I["Deadline tổng của request"]
    D -.-> J["Pool acquisition timeout"]
    E -.-> K["Client/driver timeout"]
    F -.-> L["Server statement + lock timeout"]
    H -.-> M["Transaction/idle guards"]
```

**Một timeout đơn lẻ không bảo vệ tất cả các bước.** Ví dụ:

- Server `statement_timeout` không nhất thiết giới hạn thời gian **chờ lấy connection trong pool của ứng dụng**.
- Driver timeout có thể dừng chờ response ở client nhưng việc hủy công việc **trên DB server** phụ thuộc driver, protocol và trạng thái kết nối.
- `lock_timeout` chỉ giải quyết thời gian chờ khóa, không giới hạn CPU của truy vấn không bị lock.
- HTTP timeout kết thúc response không đảm bảo worker hoặc DB query đã dừng.
- Query `SELECT` chậm dù read-only vẫn có thể tiêu thụ CPU/I/O hoặc giữ snapshot, connection và khóa đọc.

**Nguyên tắc:** thiết kế **một ngân sách toàn request** và các **giới hạn con** có ý nghĩa, đồng thời xác nhận cả client lẫn database giải phóng tài nguyên.

## 3. Thuật ngữ và những giới hạn dễ nhầm

| Cơ chế | Thường bắt đầu từ | Giới hạn chính | Không tự bảo vệ |
| --- | --- | --- | --- |
| **HTTP request deadline** | Nhận request hoặc thời điểm handler bắt đầu | Tổng thời gian user chờ API | Query DB vẫn chạy nếu cancellation không được truyền |
| **Pool acquisition timeout** | Bắt đầu chờ connection trong pool | Thời gian hàng đợi lấy connection | Thời gian xử lý SQL đã gửi |
| **Connection/login timeout** | Thử kết nối và xác thực tới DB | Thiết lập kết nối | Một query sau khi đã kết nối |
| **Client command/query timeout** | Driver bắt đầu command | Thời gian client chờ, tùy driver | Cam kết query trên DB luôn ngừng chính xác lúc client bỏ cuộc |
| **Server statement timeout** | DB nhận/chạy command theo semantics engine | Ngân sách thực thi statement phía DB | Mọi thời gian trước khi DB nhận statement hoặc cleanup bên client |
| **Lock wait timeout** | Statement phải chờ khóa | Thời gian chờ lock | Scan CPU-intensive nhưng không bị khóa |
| **Transaction timeout** | Transaction bắt đầu, theo engine/setting | Tổng thời gian của transaction | Chính sách rollback/commit nếu engine không có guard tương ứng |
| **Idle-in-transaction timeout** | Transaction đang mở nhưng client không gửi lệnh | Connection giữ transaction rảnh quá lâu | Statement tích cực đang chạy |
| **Socket/network timeout** | Một thao tác đọc/ghi mạng | Giao tiếp qua network | Mọi bước business/database work |
| **Job/worker deadline** | Worker bắt đầu việc | Vòng đời background task | Một DB request bị bỏ mặc khi worker không truyền cancellation |

Tên tùy chọn và phạm vi khác nhau theo database, phiên bản và driver. **Không đặt một tham số tên có vẻ giống nhau ở các hệ khác rồi kỳ vọng hành vi hoàn toàn tương đương.**

### Những điểm phải xác minh

1. Timeout được áp cho **một statement**, **một transaction**, **một network read**, hay **toàn request**?
2. Giá trị đo bằng **milliseconds, seconds** hay một loại interval?
3. Timeout **chặn trước, ngắt đang chạy, hay chỉ dừng chờ**?
4. Nếu transaction gặp timeout, nó tự rollback toàn bộ hay chỉ đánh dấu lỗi statement?
5. Driver có thực sự gửi lệnh cancel tới server không? Lệnh cancel có thể đến muộn không?
6. Connection sau timeout còn khỏe để tái sử dụng hay phải đóng/loại khỏi pool?
7. Server có thể đã **commit** một thao tác trước khi client nhận lỗi timeout không?

## 4. Timeout và SQL injection: phòng vệ nào giải quyết vấn đề nào?

Ví dụ một ứng dụng có code sau:

```js
// KHÔNG AN TOÀN: raw input trở thành cú pháp SQL.
const sql = "SELECT id, state FROM orders WHERE order_id = '" +
  rawOrderId + "'";
await db.query(sql);
```

Đặt command timeout 2 giây **không sửa phép nối chuỗi**. Nếu user kiểm soát `rawOrderId`, dữ liệu có thể ảnh hưởng câu query. Timeout chỉ giảm khả năng một câu query chiếm tài nguyên quá lâu, chứ không ngăn đọc dữ liệu trái quyền hoặc những truy vấn hoàn thành rất nhanh.

Thiết kế đúng:

```js
// Cấu trúc query do server quyết định, giá trị truyền tách biệt.
const result = await db.query(
  "SELECT id, state FROM orders " +
    "WHERE tenant_id = $1 AND order_id = $2",
  [trustedTenantId, validatedOrderId]
);
```

Cần kết hợp:

- **Parameterized query/typed query builder:** giữ dữ liệu khỏi SQL syntax.
- **Allowlist cấu trúc:** tên bảng/cột, hướng sort, operator chỉ từ lựa chọn được duyệt.
- **Authorization:** xác minh user/tenant có quyền với bản ghi.
- **Least-privilege DB account:** giảm khả năng đọc/ghi đối tượng ngoài nhiệm vụ.
- **Index/pagination/query plan:** giảm chi phí query hợp lệ.
- **Timeout, quota, concurrency controls:** giới hạn tác động khi có query chậm hoặc lỗi thiết kế.

**Không coi truy vấn đã bị ngắt là bằng chứng không rò dữ liệu**. Một truy vấn sai quyền có thể trả một số kết quả nhạy cảm trước timeout; ngăn từ đầu bằng ACL và query scoping.

## 5. Thiết kế ngân sách thời gian từ ngoài vào trong

Giả sử service đặt mục tiêu response API khoảng **3 giây** trong điều kiện bình thường, có thể thiết kế ngân sách minh họa:

| Bước | Giới hạn ví dụ | Ghi chú |
| --- | --- | --- |
| Chờ connection trong pool | 200 ms | Fail fast khi pool cạn; tránh queue vô hạn |
| Statement phía DB | 1.200 ms | Chặn query giữ DB quá lâu |
| Chờ lock riêng | 250 ms | Ngắn hơn statement timeout |
| Xử lý service, serialization | 500 ms | Không để kết quả quá lớn |
| Tổng deadline request | 2.500 ms | Còn dư cho rollback, cleanup, proxy |
| Proxy/load balancer | 3.000 ms | Phải hiểu toàn bộ upstream/downstream deadlines |

Các số chỉ là **ví dụ**, không phải khuyến nghị chung cho mọi dịch vụ. Nếu request thực hiện nhiều query nối tiếp, tổng thời gian sẽ khác. Nếu service gọi hai upstream song song, ngân sách cũng phải xét thời gian thực tế và các tài nguyên dùng chung.

### Deadline propagation

Một endpoint có deadline tuyệt đối `T`. Khi tới từng bước, hãy dùng **thời gian còn lại**, không cấp lại nguyên 2 giây cho mỗi DB query. Nếu request đã tiêu 1,9 giây trước khi vào database, query không nên tiếp tục được cấp một ngân sách 2 giây mới và vượt deadline tổng.

```text
Tổng deadline còn lại: 2.500 ms
  -> pool wait
  -> query #1
  -> business check
  -> query #2
  -> commit / rollback
  -> response

Mỗi bước dùng budget còn lại,
không reset lại "2 giây" vô hạn qua từng hop.
```

Đặt deadline **bằng số đo thực tế**: p95/p99, độ lớn dữ liệu, SLA của API và quyền ưu tiên công việc. Giới hạn quá nhỏ có thể tạo lượng retry lớn; quá lớn có thể làm nghẽn pool. Cần cả performance tuning lẫn capacity planning.

## 6. PostgreSQL: statement_timeout và lock_timeout

PostgreSQL có các cấu hình thời gian khác nhau:

- `statement_timeout`: ngắt một statement nếu vượt khoảng thời gian được cấu hình, theo semantics của version/protocol.
- `lock_timeout`: ngắt statement nếu một lần chờ lock vượt giới hạn; không phải tổng thời gian chạy query.
- `idle_in_transaction_session_timeout`: kết thúc một session nằm trong transaction nhưng **idle** quá lâu, giảm nguy cơ giữ locks/snapshot.
- `idle_session_timeout`: với các version hỗ trợ, giới hạn session idle bên ngoài transaction; phải cân nhắc tác động lên connection pool.
- Những giới hạn cấp transaction khác có thể có ở các version mới; cần xác minh tính năng và ngữ nghĩa của **version đang triển khai**, không sao chép setting từ bài viết bất kỳ.

### 6.1. Cấu hình trong transaction

```sql
-- Minh họa cho một transaction ngắn trong PostgreSQL.
BEGIN;

SET LOCAL statement_timeout = '1200ms';
SET LOCAL lock_timeout = '250ms';

-- Phần sau là query minh họa; ứng dụng dùng
-- driver parameters thay cho nội suy biến.
SELECT id, state
FROM orders.orders
WHERE tenant_id = 'tenant_test'
  AND id = 'order_test';

COMMIT;
```

`SET LOCAL` giữ hiệu lực **trong transaction đang chạy** và hết hiệu lực sau khi transaction kết thúc. Đây là cách hữu ích khi một connection pool dùng cùng session cho nhiều request với ngân sách khác nhau.

**Không chạy đoạn SQL minh họa trên dữ liệu thật mà chưa điều chỉnh schema, quyền và ID**. Trong app, query phải dùng parameters. Với transaction bị timeout, việc kết thúc theo `COMMIT` như happy path không còn phù hợp: code cần bắt lỗi và **ROLLBACK**.

### 6.2. Kiểm tra cấu hình trong session

```sql
SHOW statement_timeout;
SHOW lock_timeout;
SHOW idle_in_transaction_session_timeout;

SELECT current_user, session_user, current_database();
```

Có thể đặt mặc định cho role/application theo chính sách provisioning, rồi dùng transaction-local override ở những endpoint được phép. Không thay `statement_timeout` trên toàn database thành một giá trị rất nhỏ chỉ để sửa một query chậm; ảnh hưởng tới admin jobs/migrations có thể khác hoàn toàn.

### 6.3. Lỗi timeout và trạng thái transaction

PostgreSQL thường dùng SQLSTATE **`57014`** cho lỗi `query_canceled`, bao gồm statement bị hủy. **Mã 57014 một mình không chứng minh nguyên nhân chính xác là statement_timeout**: có thể liên quan user cancel hoặc lý do cancellation khác; message/log server và context cần được đối chiếu.

Nếu một statement lỗi **trong transaction thông thường**, transaction chuyển sang trạng thái lỗi và các lệnh tiếp theo thường bị từ chối cho đến khi `ROLLBACK` (hoặc xử lý bằng savepoint theo thiết kế). Một catch block chỉ trả HTTP error nhưng không rollback có thể giữ connection/transaction sai trạng thái.

## 7. PostgreSQL: an toàn với pool và Node.js pg

Ví dụ dùng package `pg` trong Node.js, với `tenantId` và `orderId` đã được xác minh bởi authentication, schema validation và authorization layer. Mỗi request lấy một client từ pool, mở transaction rồi đặt timeout **transaction-local**:

```js
import pg from "pg";

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL,
  max: 12,
  connectionTimeoutMillis: 500,
});

export async function findOrder(trustedTenantId, validatedOrderId) {
  const client = await pool.connect();
  let inTransaction = false;
  let discardConnection = false;

  try {
    await client.query("BEGIN");
    inTransaction = true;

    await client.query("SET LOCAL statement_timeout = '1200ms'");
    await client.query("SET LOCAL lock_timeout = '250ms'");

    const result = await client.query({
      text: "SELECT id, state FROM orders.orders " +
            "WHERE tenant_id = $1 AND id = $2",
      values: [trustedTenantId, validatedOrderId],
    });

    await client.query("COMMIT");
    inTransaction = false;
    return result.rows;
  } catch (error) {
    if (inTransaction) {
      // Kết thúc transaction, kể cả khi statement đã timeout.
      try {
        await client.query("ROLLBACK");
      } catch {
        // Không đưa connection có transaction không rõ
        // trạng thái trở lại pool.
        discardConnection = true;
      }
    }
    throw error;
  } finally {
    client.release(
      discardConnection ? new Error("rollback failed") : undefined
    );
  }
}
```

### Điều ví dụ minh họa được

1. `connectionTimeoutMillis` kiểm soát việc **thiết lập/lấy kết nối theo semantics của pg pool**, không thay server query timeout.
2. `SET LOCAL` không để ngân sách query của request này thành cấu hình session dùng chung cho request kế tiếp.
3. `$1` và `$2` là PostgreSQL placeholders, không ghép raw input vào cú pháp SQL.
4. `ROLLBACK` được gọi khi truy vấn lỗi, giúp kết thúc transaction trước khi trả connection vào pool.
5. `client.release(...)` cần được gọi theo mọi nhánh; khi rollback thất bại, ví dụ yêu cầu pool **loại connection khỏi vòng tái sử dụng** theo API `pg`.

### Giới hạn cần xử lý trong production

- Nếu driver báo **connection/network error** kể cả khi rollback thành công, hoặc commit outcome không rõ, cần phân loại connection health và có thể loại khỏi pool; ví dụ chỉ đánh dấu trường hợp rollback thất bại. Xác minh API release/discard theo phiên bản `pg` đang dùng.
- Mẫu này chưa biểu diễn **deadline tổng của request** hoặc cancellation qua network. PostgreSQL server timeout bảo vệ statement dù HTTP caller ngắt, nhưng các bước chờ pool, gửi command và rollback vẫn cần policy riêng.
- Không dùng `BEGIN`/`COMMIT` bằng các lời gọi `pool.query` rời rạc: pool có thể lấy những connection khác nhau. Dùng **một client đã checkout** cho cả transaction.
- Khi pool đã cạn và hàng đợi quá lớn, cần giới hạn concurrency/queue và có cơ chế fail fast.
- Nếu resolver dùng nhiều query, mỗi statement có budget riêng nhưng **tổng transaction** vẫn có thể vượt request deadline. Cần deadline tổng và transaction lifecycle bounds.
- Nếu server role có một timeout mặc định chặt hơn, cần hiểu quyền và semantics của setting override; không để caller tự quyết định timeout tùy ý chỉ bằng một trường request.

**Tình huống thường gặp:** app trả HTTP 504 rồi bỏ quên một connection đang chờ trong pool. Đó là vấn đề lifecycle của app, không được sửa chỉ bằng nâng `statement_timeout` lên cao hơn.

## 8. Python và psycopg: transaction-local timeout

Với PostgreSQL và psycopg (API hiện đại), có thể dùng transaction context để chắc chắn commit khi thành công và rollback khi có exception.

```python
import psycopg

def load_order(
    dsn: str,
    trusted_tenant_id: str,
    validated_order_id: str,
):
    # DSN đến từ secret manager/config, không từ request.
    with psycopg.connect(dsn, connect_timeout=3) as conn:
        with conn.transaction():
            conn.execute(
                "SET LOCAL statement_timeout = '1200ms'"
            )
            conn.execute(
                "SET LOCAL lock_timeout = '250ms'"
            )

            rows = conn.execute(
                """
                SELECT id, state
                FROM orders.orders
                WHERE tenant_id = %s AND id = %s
                """,
                (trusted_tenant_id, validated_order_id),
            ).fetchall()

            return rows
```

Ở ví dụ này:

- `connect_timeout` là hạn mức **đặt kết nối**, không phải toàn bộ truy vấn.
- `SET LOCAL` thiết lập budget phía PostgreSQL trong transaction.
- `%s` là placeholder của psycopg cho **giá trị**, không phải chuỗi Python formatting được nối vào SQL.
- Context manager sẽ rollback khi exception được ném trong transaction, theo semantics của thư viện.
- `fetchall()` phù hợp khi kết quả **rất nhỏ và đã được giới hạn**, không phải mặc định cho truy vấn không có `LIMIT` hoặc phạm vi.

**Lưu ý:** một hàm tải một order theo unique key có thể trả một hàng, nhưng phải xác nhận index/unique constraint và quyền tenant thực tế. Thời gian chờ trên network, số row trả về, memory quota, timeout ở pool và retry policy còn phải cấu hình ngoài đoạn minh họa. Nếu request đã hết deadline, không nên tự mở một connection mới để tiếp tục query vô thời hạn.

## 9. Go database/sql: context deadline và cancellation

Go `database/sql` hỗ trợ các API nhận `context.Context`, giúp request truyền deadline/cancellation tới query, transaction hoặc việc chờ connection theo khả năng của driver.

```go
package orders

import (
    "context"
    "database/sql"
    "errors"
    "net/http"
    "time"
)

type Order struct {
    ID    string
    State string
}

func LoadOrder(
    r *http.Request,
    db *sql.DB,
    tenantID string,
    orderID string,
) (Order, error) {
    ctx, cancel := context.WithTimeout(
        r.Context(), 1500*time.Millisecond,
    )
    defer cancel()

    var out Order
    err := db.QueryRowContext(
        ctx,
        `SELECT id, state FROM orders.orders
         WHERE tenant_id = $1 AND id = $2`,
        tenantID,
        orderID,
    ).Scan(&out.ID, &out.State)

    if err != nil {
        if errors.Is(err, context.DeadlineExceeded) {
            return Order{}, err
        }
        if errors.Is(err, context.Canceled) {
            return Order{}, err
        }
        return Order{}, err
    }

    return out, nil
}
```

### Những điểm cần hiểu

- `r.Context()` có thể bị cancel khi client ngắt hoặc server kết thúc request; derived context thêm deadline tối đa.
- `QueryRowContext` cho phép driver nhận context trong suốt lời gọi; **cơ chế hủy statement trên database phụ thuộc driver**.
- `defer cancel()` giải phóng tài nguyên context; nó không thay `rows.Close()` nếu dùng `QueryContext` trả nhiều rows.
- Placeholder `$1`/`$2` trong ví dụ dùng cú pháp PostgreSQL; với database/driver khác cần placeholder đúng dialect.
- Phải xác định quota **chờ pool, số rows, timeout server và transaction** riêng, không kỳ vọng một context giải quyết mọi rủi ro.

### Khi trả nhiều rows

```go
rows, err := db.QueryContext(ctx, query, args...)
if err != nil {
    return err
}
defer rows.Close()

for rows.Next() {
    // Scan và xử lý có giới hạn số record.
}
if err := rows.Err(); err != nil {
    return err
}
```

Code trên chỉ là đoạn minh họa lifecycle: `ctx`, `query` và `args` phải được định nghĩa bởi caller. Một service không nên stream vô hạn kết quả chỉ vì query đã nhận context deadline; vẫn cần `LIMIT`/pagination và hạn mức output.

### Quan hệ với transaction

Nếu một mutation gồm nhiều DB statements, cần dùng `BeginTx(ctx, ...)` và bảo đảm rollback nếu không commit. Driver/context cancellation có thể làm transaction không dùng được; không tiếp tục commit một transaction khi deadline đã hết mà chưa xác nhận trạng thái. Với nghiệp vụ yêu cầu idempotency, thiết kế retry/commit outcome riêng.

## 10. Java JDBC: setQueryTimeout không thay toàn bộ deadline

JDBC `Statement.setQueryTimeout(int seconds)` và `PreparedStatement.setQueryTimeout` cho phép yêu cầu một giới hạn thời gian truy vấn bằng **giây**. Việc driver thực thi cancellation và chính xác giới hạn khác nhau theo JDBC driver/database.

Ví dụ với một `DataSource` đã cấu hình connection pool và account runtime ít quyền:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderReader {
    public static String stateFor(
            DataSource dataSource,
            String trustedTenantId,
            String validatedOrderId
    ) throws SQLException {
        String sql = """
            SELECT state
            FROM orders.orders
            WHERE tenant_id = ? AND id = ?
            """;

        try (Connection connection =
                dataSource.getConnection();
             PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setQueryTimeout(2);
            statement.setString(1, trustedTenantId);
            statement.setString(2, validatedOrderId);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null;
                }
                return result.getString("state");
            }
        }
    }
}
```

Điểm cần kiểm tra:

1. `?` placeholders giữ dữ liệu ngoài SQL syntax.
2. `setQueryTimeout(2)` là 2 giây ở API JDBC, **không phải 2 milliseconds**.
3. Driver có thể hủy statement, gửi cancel, hoặc trả lỗi theo behavior riêng; phải test DB thật.
4. `Connection.close()` khi dùng pool thường trả connection về pool; pool cần quyết định khi nào loại bỏ connection bị hỏng.
5. `dataSource.getConnection()` có thể **chờ pool** trước khi setQueryTimeout được áp; cần cấu hình pool acquisition timeout riêng.
6. Network timeout, connect/login timeout và transaction timeout không đồng nghĩa command timeout.
7. Nếu code thực hiện nhiều statement trong transaction, phải thiết kế `rollback` đúng nhánh lỗi, không dùng ví dụ SELECT ngắn này để suy ra transaction sẽ luôn tự rollback.

**Lưu ý đặc thù:** nếu middleware/ORM đặt query timeout riêng, kiểm tra thứ tự precedence và scope thực tế. Đừng tự động suy rằng annotation “timeout=2” là giây ở mọi framework.

## 11. MySQL: MAX_EXECUTION_TIME và lock wait

MySQL hỗ trợ một số cơ chế giới hạn thời gian, nhưng **phạm vi khác PostgreSQL**. Đặc biệt, `max_execution_time` và optimizer hint `MAX_EXECUTION_TIME(N)` được thiết kế cho **read-only SELECT** trong những phiên bản MySQL hỗ trợ; không coi chúng là timeout chung cho mọi `INSERT`, `UPDATE` hoặc `DELETE`.

### 11.1. Mẫu SELECT có thời gian tối đa

```sql
-- MySQL: hint N tính bằng milliseconds,
-- áp dụng cho SELECT được engine/version hỗ trợ.
SELECT /*+ MAX_EXECUTION_TIME(1200) */
       id, state
FROM orders
WHERE tenant_id = ?
  AND id = ?;
```

`?` là placeholder của prepared statement/driver. Cú pháp optimizer hint và cách engine áp dụng phải được kiểm chứng trên MySQL version thực; một hint bị bỏ qua hoặc không áp dụng **không phải cơ chế bảo vệ có thể tin mà chưa test**.

### 11.2. Chờ lock không phải thời gian thực thi

- `innodb_lock_wait_timeout` chủ yếu liên quan thời gian chờ **InnoDB row locks** trong các tình huống được hỗ trợ.
- `lock_wait_timeout` liên quan các loại chờ **metadata locks** và cơ chế khác; ngữ nghĩa không đồng nhất.
- `max_execution_time` không thay thế hai setting trên hoặc deadline của driver.
- Lock wait timeout trong MySQL thường **không mặc định rollback toàn bộ transaction** ở mọi cấu hình/trường hợp. Application phải quyết định rollback, retry hoặc trả lỗi dựa trên SQLSTATE/error code và trạng thái giao dịch.

### 11.3. Khi mutation cần deadline tổng

Với MySQL, dùng driver/transaction API có cancellation hoặc deadline thích hợp, query limits, lock-wait budgets và **transaction rollback**. Nếu driver chỉ ngừng chờ hoặc đóng connection, đừng giả định mutation chắc chắn không commit. Cần test chính xác với storage engine, isolation level và phiên bản triển khai.

**Không lấy một MySQL optimizer hint của SELECT làm bằng chứng đã giới hạn mọi thao tác ghi.**

## 12. SQL Server: CommandTimeout và SET LOCK_TIMEOUT

Trong SQL Server, `SET LOCK_TIMEOUT` kiểm soát thời gian chờ lock ở session (đơn vị **milliseconds**). Nó không giới hạn CPU của toàn bộ statement. Phần lớn client drivers có **command timeout** riêng.

### 12.1. Timeout chờ lock

```sql
-- SQL Server, trong session hiện tại.
SET LOCK_TIMEOUT 500;

SELECT Id, State
FROM dbo.Orders
WHERE TenantId = @tenantId
  AND Id = @orderId;
```

Ví dụ này có thể dừng việc chờ lock sau giới hạn theo semantics SQL Server. Nhưng một truy vấn có thể tiêu tốn CPU lâu khi **không chờ lock**, nên vẫn cần command/deadline, index và resource governance.

### 12.2. C# với Microsoft.Data.SqlClient

```csharp
using System;
using System.Data;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;

public static class OrdersDb
{
    public static async Task<string?> ReadStateAsync(
        string connectionString,
        string trustedTenantId,
        string validatedOrderId,
        CancellationToken cancellationToken)
    {
        await using var connection =
            new SqlConnection(connectionString);

        await connection.OpenAsync(cancellationToken);

        await using var command = new SqlCommand(
            "SELECT State FROM dbo.Orders " +
            "WHERE TenantId = @tenantId AND Id = @orderId",
            connection);

        command.CommandTimeout = 2; // Seconds

        command.Parameters.Add(
            "@tenantId", SqlDbType.NVarChar, 64).Value =
            trustedTenantId;

        command.Parameters.Add(
            "@orderId", SqlDbType.NVarChar, 64).Value =
            validatedOrderId;

        object? value = await command.ExecuteScalarAsync(
            cancellationToken);

        return value is null || value is DBNull
            ? null
            : (string)value;
    }
}
```

- `CommandTimeout` là thời gian của command theo API/driver, **không phải HTTP deadline**.
- `CancellationToken` giúp caller yêu cầu hủy, nhưng trạng thái server/transaction sau hủy vẫn phải được kiểm tra theo driver.
- `@tenantId`/`@orderId` là parameters, không tạo SQL động từ input.
- Kích thước và kiểu parameter nên phù hợp schema thật để tránh implicit conversion làm hỏng index; ví dụ `NVarChar(64)` chỉ minh họa.
- Nếu thực hiện nhiều thao tác ghi trong `SqlTransaction`, phải có nhánh rollback rõ và xử lý trường hợp client không biết chắc outcome sau timeout.

**Phân biệt:** `SET LOCK_TIMEOUT` là chính sách chờ khóa phía SQL Server; `CommandTimeout` là chính sách thực thi command ở client; hai cơ chế bổ sung nhau.

## 13. MongoDB: maxTimeMS và deadline của client

MongoDB có cơ chế giới hạn thời gian thực thi một số thao tác bằng `maxTimeMS`. Một số driver mới còn hỗ trợ client-side operation timeout/deadline riêng, với tên API khác nhau theo ngôn ngữ và version.

Ví dụ Node.js MongoDB driver:

```js
export async function findOrders(
  collection,
  trustedTenantId,
  validatedCustomerId
) {
  const cursor = collection.find(
    {
      tenantId: trustedTenantId,
      customerId: validatedCustomerId,
    },
    {
      projection: { _id: 0, orderId: 1, state: 1 },
      limit: 50,
      maxTimeMS: 1200,
    }
  );

  return await cursor.toArray();
}
```

Ví dụ này có nhiều lớp:

1. Query predicate được **code xác định**, không pass raw JSON filter từ client.
2. `tenantId` đến từ authentication context.
3. `projection` giới hạn field trả về.
4. `limit: 50` giới hạn số document dự kiến lấy.
5. `maxTimeMS` đặt ngân sách thực thi theo cơ chế server/driver hỗ trợ.

**Giới hạn:** `maxTimeMS` không nên được diễn giải như bảo đảm thời gian wall-clock tổng từ khi request HTTP được nhận đến khi mọi bytes được trả. Nó có semantics theo operation, cursor/getMore, server interruption points và phiên bản. Kiểm thử behavior của driver trên các thao tác thực tế; dùng deadline/cancellation cấp client và connection/pool settings bổ sung.

Giới hạn thời gian cũng không ngăn một operator injection gây đọc nhanh dữ liệu ngoài quyền. Đừng truyền `req.body.filter` nguyên vẹn tới `find` hoặc aggregation pipeline, dù có `maxTimeMS`.

## 14. Timeout, transaction và tác động ghi dữ liệu

Một trong những sai lầm nguy hiểm nhất là kết luận:

> “Client nhận timeout nên database chắc chắn chưa thực hiện thao tác.”

Điều đó **không luôn đúng**. Có thể query đã commit nhưng response bị trễ/mất; cũng có thể server đã hủy statement nhưng transaction chưa rollback; hoặc driver đóng kết nối trong khi DB chưa kịp nhận cancellation.

### 14.1. Những kết quả cần phân biệt

| Tình huống | Kết quả phía client | Khả năng phía database | Cách xử lý |
| --- | --- | --- | --- |
| DB hủy statement trước commit | Timeout/cancel error | Statement dừng, transaction có thể ở trạng thái lỗi | Rollback, kiểm tra trạng thái |
| Client hết deadline khi server vẫn xử lý | Timeout/HTTP 504 | Query có thể vẫn chạy | Propagate cancellation, server timeout và monitoring |
| Commit thành công nhưng response mất | Timeout/network error | Dữ liệu **đã commit** | Idempotency key/operation status |
| Lock wait timeout trong transaction | DB error | Tùy engine, transaction có thể vẫn mở | Rollback chủ động và test semantics |
| Pool wait timeout | Không lấy được connection | Chưa gửi query ở lần thử đó | Fail fast, không enqueue retry vô hạn |
| Network timeout | I/O error | Outcome của command có thể không rõ | Không tự retry non-idempotent mutation |

### 14.2. Idempotency cho mutation

Ví dụ API thanh toán hoặc tạo đơn hàng có thể dùng **idempotency key do server kiểm soát phạm vi** với unique constraint trong database để hạn chế tạo trùng khi client retry sau timeout.

```text
POST /orders
Idempotency-Key: key_123

Service:
  xác thực caller + tenant
  validate payload và idempotency key
  lưu operation key + trạng thái trong transaction
  chỉ tạo một đơn hàng cho cùng key và cùng request intent
  trả lại outcome của operation đã hoàn tất
```

**Không xem idempotency key như một token cấp quyền**; nó vẫn phải được scope theo principal/tenant và kiểm tra trùng key nhưng payload khác. Nếu timeout khiến outcome chưa biết, client nên có API tra cứu trạng thái, không tự ý gửi vô hạn những mutation mới.

### 14.3. Transaction giữ khóa sau lỗi

Khi exception xuất hiện, bắt lỗi rồi tiếp tục sử dụng connection mà không kết thúc transaction có thể kéo dài lock contention và leak resources. Chuẩn hóa một transaction helper luôn:

- Commit chỉ sau khi các bước cần thiết thành công.
- Rollback khi exception hoặc cancellation.
- Không tiếp tục query trong transaction đã bị đánh dấu lỗi.
- Đóng/loại connection hỏng khỏi pool.
- Ghi audit và metrics không chứa secret.
- Kiểm tra commit uncertainty khi response hoặc network thất bại.

## 15. Lock contention: vì sao timeout không thay thiết kế transaction?

Một transaction cập nhật một hàng rồi chờ HTTP call bên ngoài có thể giữ lock lâu hơn cần thiết. Query của request khác phải chờ dù bản thân SQL chỉ mất vài milliseconds khi không có lock.

### Một số anti-pattern

- Mở transaction trước khi gọi API ngoài rồi chờ network trong transaction.
- Đọc nhiều rows bằng cursor nhưng ứng dụng xử lý chậm hoặc đợi user.
- Thực hiện batch lớn bằng một transaction không chia nhỏ phù hợp.
- Dùng lock hints hoặc isolation quá mạnh mà chưa đánh giá.
- Không có index trên điều kiện cập nhật, khiến số hàng bị lock hoặc scan tăng.
- Giữ connection pool checkout trong lúc xử lý response/file không liên quan database.
- Không rollback ngay khi business validation thất bại.

### Cách thiết kế tốt hơn

1. Chuẩn bị/validate input trước transaction khi có thể.
2. Tách network call không cần atomicity khỏi khoảng thời gian giữ DB transaction.
3. Dùng transaction **ngắn**, cập nhật đúng rows và index.
4. Khi cần phối hợp ngoài DB, dùng outbox/saga/idempotent operations thay vì giữ lock trong lúc gọi dịch vụ khác.
5. Đặt `lock_timeout` phù hợp và trả lỗi có thể xử lý/retry có kiểm soát.
6. Đo **lock wait time**, thời gian transaction mở, deadlock và row contention.
7. Chạy benchmark trên workload tương đương production, không suy ra từ một query đơn lẻ.

**Timeout là lưới an toàn cuối**, không phải cách bình thường để phân phối công việc bằng cách để các transaction chờ nhau tới ngưỡng.

## 16. Query plan, index và pagination: giảm truy vấn chậm từ gốc

Một truy vấn dùng placeholder đúng và có timeout vẫn có thể chậm nếu plan không phù hợp:

```sql
SELECT id, state, created_at
FROM orders.orders
WHERE tenant_id = $1
ORDER BY created_at DESC
LIMIT $2;
```

Cần xem xét:

- Index phù hợp với tenant filter và hướng sort, theo schema thực.
- Phân trang có giới hạn, tránh `LIMIT` tùy ý từ client.
- Với dữ liệu lớn, keyset pagination có thể phù hợp hơn offset rất sâu.
- Chọn đúng cột, tránh `SELECT *` lấy dữ liệu nhạy cảm và làm tăng I/O.
- Tránh N+1 queries; batch theo data access policy.
- Đảm bảo statistics/maintenance phù hợp.
- Đánh giá cardinality, skew theo tenant, parameter-sensitive plans và workload thay đổi.
- Đặt max rows/output size ngoài timeout.

### EXPLAIN có thể làm gì?

Với PostgreSQL, `EXPLAIN` giúp xem kế hoạch dự kiến. `EXPLAIN ANALYZE` **thực sự thực thi câu truy vấn** và có thể tạo side effects với DML hoặc chiếm tài nguyên lớn, nên chỉ dùng trong môi trường có kiểm soát, dữ liệu giả hoặc theo quy trình vận hành được phê duyệt.

Không để người dùng gửi `EXPLAIN` hay raw SQL qua API công khai như một cách “kiểm tra query chậm”. Nếu cần công cụ DBA, tách quyền, audit và quotas.

## 17. Kiểm thử: chứng minh timeout được enforce và cleanup đúng

Bài test timeout cần khẳng định cả **thời gian phản hồi** lẫn **trạng thái DB và pool sau lỗi**. Một mock driver tự ném `TimeoutError` không chứng minh query thật đã bị database hủy.

### 17.1. Ma trận kiểm thử

| Ca | Điều kiện thử | Kỳ vọng |
| --- | --- | --- |
| Query nhanh | Indexed lookup với dữ liệu giả | Thành công trước budget |
| Statement vượt budget | PostgreSQL `pg_sleep` ngắn trong lab | Server hủy statement, error có kiểm soát |
| Lock bị giữ | Hai transaction test cạnh tranh row lock | `lock_timeout` chặn đúng mức |
| Pool hết connection | Giới hạn pool nhỏ, nhiều request | Chờ pool có hạn và không leak |
| Mạng chậm | Network proxy giả lập có quota | Client deadline, cleanup theo driver |
| Client disconnect | HTTP request bị cancel | Không để query/worker chạy vô hạn |
| Transaction bị timeout | Một statement lỗi giữa transaction | Rollback, connection không giữ transaction lỗi |
| Rollback thất bại | Giả lập mất kết nối ở cleanup | Loại connection khỏi pool |
| Commit response mất | Mutation giả lập network error sau commit | Không tự nhân đôi mutation; có idempotency |
| Multiple queries | Endpoint có 3 statements | Deadline tổng không bị reset ở mỗi statement |
| Nested service call | Một service gọi service khác + DB | Deadline còn lại được truyền |
| Long SELECT | Query với execution cost cao trong lab | DB/server timeout có hiệu lực |
| Read-only injection regression | Input giống SQL fragment | Không thay SQL source; timeout là lớp bổ sung |
| Row count lớn | Query trả quá nhiều rows | Pagination/row/byte quota chặn |
| Transaction idle | Session test bỏ không trong transaction | Idle timeout/cleanup theo policy |
| Lock vs CPU | Query chờ lock và query CPU bound | Hai timeout không bị nhầm chức năng |
| Multi-tenant | Caller A tra ID tenant B | Authorization đúng dù timeout không kích hoạt |
| Parallel load | Nhiều query vượt budget | Không gây retry storm/pool exhaustion |
| Session reuse | Request khác dùng cùng pooled connection | `SET LOCAL` không leak config |
| SQLSTATE classification | Hủy thủ công và statement timeout | Không suy mọi `57014` là cùng nguyên nhân |
| MySQL SELECT limit | Query vượt `MAX_EXECUTION_TIME` trong lab | Chính version áp hint hoặc có fallback |
| MongoDB maxTimeMS | Query có cost phù hợp trong lab | Driver/server behavior đã được xác nhận |
| Slow external API | DB query nhanh nhưng HTTP call chậm | Request deadline vẫn có hiệu lực |
| Monitoring | Timeout thật trong integration | Metric/trace ghi đúng, không lộ secrets |

### 17.2. Test PostgreSQL ở môi trường cô lập

Một truy vấn kiểm thử đơn giản là:

```sql
-- Chỉ dùng trên test DB và connection cô lập.
BEGIN;
SET LOCAL statement_timeout = '100ms';

-- Query không thay đổi dữ liệu, dùng để kiểm tra ngưỡng.
SELECT pg_sleep(0.3);

-- Statement trên dự kiến bị hủy; sau lỗi phải ROLLBACK.
ROLLBACK;
```

**Không chạy nguyên chuỗi SQL này trong hệ thống production.** Do statement dự kiến phát sinh lỗi, một test runner bật “stop on first error” có thể không chạy tới `ROLLBACK`; integration test cần **catch/finally** để luôn cleanup.

Ví dụ Vitest với PostgreSQL `pg`, sử dụng test database và account riêng:

```js
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import pg from "pg";

if (process.env.RUN_QUERY_TIMEOUT_TESTS !== "1" ||
    !process.env.TEST_DATABASE_URL) {
  throw new Error("ISOLATED_TEST_DATABASE_REQUIRED");
}

const pool = new pg.Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 1,
  connectionTimeoutMillis: 500,
});

beforeAll(async () => {
  const check = await pool.query("SELECT current_database() AS name");
  if (!check.rows[0].name.startsWith("test_")) {
    throw new Error("UNEXPECTED_DATABASE_NAME");
  }
});

afterAll(async () => {
  await pool.end();
});

describe("PostgreSQL statement timeout", () => {
  it("hủy statement và cho phép tái sử dụng connection", async () => {
    const client = await pool.connect();
    let broken = false;

    try {
      await client.query("BEGIN");
      await client.query("SET LOCAL statement_timeout = '100ms'");

      await expect(
        client.query("SELECT pg_sleep(0.3)")
      ).rejects.toMatchObject({ code: "57014" });

      // Transaction đã lỗi: phải rollback.
      await client.query("ROLLBACK");

      const check = await client.query("SELECT 1 AS alive");
      expect(check.rows[0].alive).toBe(1);
    } catch (error) {
      broken = true;
      try { await client.query("ROLLBACK"); } catch {}
      throw error;
    } finally {
      // pg hỗ trợ release(err) để loại connection theo phiên bản;
      // luôn xác minh API của driver triển khai.
      client.release(broken ? new Error("connection suspect") : undefined);
    }
  });
});
```

### Giới hạn của test

- Đây là **test behavior**, chưa đo chính xác độ trễ dưới tải và jitter CI; không nên assert “phải mất đúng 100ms”.
- `57014` phù hợp với cancel do timeout trong tình huống này, nhưng để phân loại nguyên nhân trong telemetry cần đối chiếu command/setting và lỗi.
- `current_database()` với prefix `test_` chỉ là **một lớp guard**; môi trường test phải được provisioning và xác minh độc lập. Không coi tên database bắt đầu bằng `test_` là chứng minh tuyệt đối đó không phải production.
- Test không được đưa URL chứa secret vào logs. Không chạy những phép thử stress cao trên môi trường dùng chung.
- Khi rollback/cancel làm connection hỏng, policy loại bỏ connection phải được kiểm tra theo phiên bản `pg` thực tế.
- Test tương tự cho MySQL, SQL Server hoặc MongoDB phải dùng **hành vi timeout riêng của engine đó**, không suy từ test PostgreSQL.

## 18. Observability và xử lý lỗi timeout an toàn

Timeout là tín hiệu vận hành quan trọng nhưng có nhiều nguyên nhân. Nếu chỉ tăng ngưỡng mỗi khi thấy lỗi, một ứng dụng có thể dần mất khả năng chống overload.

### Event logging có cấu trúc

```json
{
  "event_type": "db_query_timeout",
  "service": "orders-api",
  "db_system": "postgresql",
  "operation": "find_order_by_id",
  "query_fingerprint": "sha256:example",
  "timeout_layer": "server_statement",
  "budget_ms": 1200,
  "elapsed_ms": 1207,
  "principal_scope": "tenant_A",
  "outcome": "CANCELED",
  "request_id": "req_42"
}
```

`query_fingerprint` trên là nhãn minh họa, không phải hash tính thật. **Không log raw SQL chứa literal secrets, database password, DSN, access token hoặc toàn bộ request body.** Nếu logging query text để chẩn đoán, cần redaction và kiểm soát truy cập riêng.

### Metrics và traces

- Tỷ lệ statement timeout theo operation/endpoint/tenant.
- Pool acquisition latency, queue length, active/idle connections.
- DB execution time, lock wait time, transaction duration và timeout layer.
- Deadlocks, canceled queries, retries và circuit breaker activity.
- Query plan/hash changes, index scans và số row đọc/trả.
- Chênh lệch giữa HTTP timeout và DB cancellation thực tế.
- Rollback failures và connections bị loại khỏi pool.
- Retry amplification: bao nhiêu request được tự thử lại sau một timeout.

### Phân loại lỗi ở HTTP/API

Một timeout do service quá tải, database chậm hoặc client đã hủy có thể cần xử lý khác nhau. Không trả stack trace hoặc SQL nguyên văn. Có thể trả lỗi nhất quán với request ID và trạng thái retry chỉ khi action idempotent hoặc có idempotency key.

**Đừng tự biến mọi timeout thành HTTP 500 rồi retry lập tức trên mọi tầng.** Nếu service A retry 3 lần, proxy retry 2 lần và client retry 3 lần, một lỗi transient có thể tăng tải đáng kể.

## 19. Xử lý sự cố khi query timeout tăng

Khi tỷ lệ timeout tăng đột ngột, một quy trình điều tra có ích:

1. **Xác định tầng timeout:** HTTP, pool, connect, client query, server statement, lock hay job.
2. **Đánh giá phạm vi:** operation nào, tenant/region nào, số request, bắt đầu từ khi nào.
3. **Xem query fingerprint và metrics:** thời gian DB, lock waits, rows scanned, số connection, queue length.
4. **Tìm thay đổi gần đây:** schema/index, migration, deploy, query shape, ORM version, traffic.
5. **Kiểm tra plan và indexing** trong môi trường được phép; không chạy `EXPLAIN ANALYZE` trên query phá dữ liệu tùy ý.
6. **Xem RLS/authorization/query binding:** có một endpoint mới cho phép filter quá rộng hoặc raw SQL không?
7. **Kiểm tra transaction lifecycle:** có connection bị giữ idle, rollback thiếu, long-running transaction hoặc lock chain?
8. **Điều tra retry behavior:** lỗi có bị khuếch đại bởi retry ở nhiều tầng không?
9. **Áp giảm tải an toàn:** hạn chế concurrency, rút ngắn truy vấn, giới hạn phân trang, tạm ngừng job không thiết yếu.
10. **Sửa nguyên nhân:** tối ưu query/index, điều chỉnh batch/transaction, sửa quyền/injection nếu có.
11. **Chọn lại ngân sách theo thực đo** sau khi tối ưu; không tăng timeout như bản vá duy nhất.
12. **Thêm regression tests và alerts** phù hợp với failure mode đã gặp.

### Ví dụ lựa chọn sửa đúng

| Biểu hiện | Không nên làm ngay | Nên điều tra |
| --- | --- | --- |
| `SELECT` timeout do scan lớn | Tăng timeout từ 2s lên 60s | Index, filter, pagination, query plan |
| Query chờ lock | Tăng mọi statement timeout | Transaction giữ lock, thứ tự cập nhật, lock budget |
| Pool chờ lâu | Tăng `max` không giới hạn | Connection leak, concurrency, query latency |
| Retry storm | Thêm retry vòng lặp | Backoff + jitter, circuit breaker, idempotency |
| Query từ user quá rộng | Chỉ đặt timeout thấp | Schema constraints, auth, result cap và query cost |
| Một mutation timeout | Gửi lại ngay với key mới | Kiểm tra commit outcome và idempotency |

## 20. Những hiểu lầm thường gặp

- **“Query timeout ngăn SQL injection.”** Nó chỉ giới hạn một phần tác động thời gian; phải parameterize query.
- **“Client timeout nghĩa DB đã hủy query.”** Tùy driver/protocol; cần verify cancellation và server-side budget.
- **“HTTP 504 nghĩa transaction chưa commit.”** Response có thể mất sau khi commit; cần idempotency và status lookup.
- **“Lock timeout giới hạn cả CPU query.”** Lock wait và statement execution là hai ngân sách khác nhau.
- **“Statement timeout bao gồm chờ lấy connection từ pool.”** Thường là hai giai đoạn/tùy chọn riêng.
- **“Có 2 giây cho mỗi query nên request luôn dưới 2 giây.”** Nhiều query nối tiếp và queue time làm vượt tổng.
- **“Timeout xong có thể tiếp tục transaction như bình thường.”** Nhiều engine yêu cầu rollback hoặc kiểm tra trạng thái.
- **“Rollback chỉ cần khi có DELETE/UPDATE.”** Một read transaction cũng có thể giữ snapshot/locks hoặc lỗi state.
- **“SET session timeout dùng an toàn cho mọi pooled request.”** Session state có thể leak nếu không reset; dùng transaction-local config khi phù hợp.
- **“Một read-only query không tạo DoS.”** CPU/I/O/locks/connections có thể cạn dù chỉ SELECT.
- **“PostgreSQL 57014 luôn chỉ statement_timeout.”** Đây là lớp query cancellation rộng hơn.
- **“MySQL MAX_EXECUTION_TIME giới hạn mọi DML.”** Tính năng này có phạm vi SELECT/version-specific.
- **“SQL Server LOCK_TIMEOUT bằng CommandTimeout.”** Một cái chờ lock phía DB, cái kia là command ở driver.
- **“MongoDB maxTimeMS là deadline toàn request HTTP.”** Cần phân biệt server operation với pool/network/client.
- **“setQueryTimeout(2) là 2 milliseconds.”** JDBC `setQueryTimeout` dùng seconds.
- **“Đổi driver mà timeout behavior không đổi.”** Driver/version có thể khác về cancellation và connection health.
- **“Timeout là cách tối ưu query.”** Index, transaction design và plan mới giảm chi phí gốc.
- **“Tăng pool size luôn chữa được timeout.”** Có thể tăng số query đồng thời và làm DB tắc hơn.
- **“Retry mọi lỗi timeout sẽ ổn.”** Có thể tạo retry storm và nhân đôi mutation.
- **“Một unit test mock timeout chứng minh DB ngừng chạy.”** Phải có integration tests với engine thật.
- **“Timeout chặn data exfiltration.”** Query có thể trả dữ liệu sai quyền rất nhanh; cần ACL/tenant scope.
- **“Một cấu hình timeout chung phù hợp mọi workload.”** Read API, batch export, migration và admin job cần ngân sách/quyền khác nhau.

## 21. Checklist triển khai: Query timeout

1. Đã định nghĩa **deadline tổng** cho HTTP/worker và ngân sách con cho pool, connect, DB, lock, response chưa?
2. Đã kiểm tra đơn vị thời gian (**ms/seconds**) và phạm vi của từng timeout trên driver/database version thực không?
3. Có giới hạn pool wait/acquisition, không để request xếp hàng vô hạn không?
4. Database có server-side statement limit phù hợp với workload, không chỉ client timeout không?
5. Truy vấn có nguy cơ chờ lock có `lock_timeout`/lock-wait setting riêng, ngắn hơn statement budget khi phù hợp không?
6. Transaction có thời gian sống giới hạn; idle-in-transaction được monitor và cleanup không?
7. Với PostgreSQL pool, có dùng `SET LOCAL` trong transaction hoặc reset session đúng cách để không leak timeout settings không?
8. Có dùng parameterized SQL/typed NoSQL predicate và allowlist identifiers/operators trước khi nghĩ timeout là biện pháp bảo mật không?
9. Caller/tenant có bị kiểm tra authorization trước DB query; DB account có quyền tối thiểu không?
10. Query có index, pagination, result/byte limits, tránh N+1 và scan không giới hạn không?
11. Client cancellation có được truyền vào driver/worker, và việc DB server ngừng thực thi đã được test không?
12. Timeout có được xử lý như exception, rollback transaction và không tiếp tục dùng một connection ở trạng thái lỗi không?
13. Khi rollback/cancel thất bại, pool có loại connection nghi ngờ hỏng thay vì reuse không?
14. Với mutation, có idempotency key, transaction outcome/status lookup và policy retry riêng không?
15. Retry có exponential backoff/jitter, max attempts và tổng deadline; không nhân tải ở proxy/client/service không?
16. Có xác nhận PostgreSQL `57014` theo context, không gán nhầm mọi cancellation thành statement timeout không?
17. MySQL `MAX_EXECUTION_TIME` có được dùng đúng trên SELECT/version hỗ trợ; DML có deadline/rollback riêng không?
18. SQL Server có phân biệt `SET LOCK_TIMEOUT` với client `CommandTimeout` và transaction timeout không?
19. MongoDB `maxTimeMS` có được test trên operation/cursor/driver thực; không đồng nhất với wall-clock toàn HTTP không?
20. JDBC/Go/Python driver có dùng đúng API timeout/cancellation và đóng `Rows`/`ResultSet`/connection không?
21. Có metrics theo **timeout layer**, query fingerprint, pool wait, lock wait và transaction duration không?
22. Log và error response có tránh lộ raw SQL, DSN, token, PII hoặc internal stack trace không?
23. Integration tests có cả positive query, server timeout, lock contention, pool saturation, rollback và connection reuse không?
24. Test có dùng **DB cô lập với dữ liệu giả**, có guard chống chạy nhầm production và không stress không kiểm soát không?
25. Khi phát hiện timeout spike, quy trình có ưu tiên tìm nguyên nhân (plan/lock/pool/retry) trước khi tăng ngưỡng không?
26. Sau nâng DB/driver, có chạy lại regression test về cancellation, timeout units và session cleanup không?

**Nguyên tắc cốt lõi:** **query timeout là giới hạn sử dụng tài nguyên, không phải bộ lọc cú pháp và không phải authorization**. Hãy giữ truy vấn được tham số hóa, phạm vi dữ liệu được phân quyền, kế hoạch thực thi hợp lý và tài khoản DB ít quyền. Sau đó kết hợp **deadline tổng của request, timeout ở phía database, lock-wait budget, cancellation thực sự, rollback/cleanup và giám sát**. Điều cần chứng minh không chỉ là client nhận lỗi đúng hạn, mà còn là **database không tiếp tục tiêu thụ tài nguyên ngoài ngân sách, transaction không bị bỏ mở và dữ liệu không bị thay đổi trái ý định**.
