# Cassandra query binding: tách CQL khỏi dữ liệu để phòng chống NoSQL injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **Cassandra Query Language (CQL)** vẫn có ranh giới giữa cú pháp truy vấn và dữ liệu, dù Apache Cassandra thuộc nhóm cơ sở dữ liệu NoSQL.
2. Dùng **prepared statements** và **bind markers** để truyền giá trị từ HTTP, mobile app, job hoặc file vào truy vấn mà không tự nối chuỗi CQL.
3. Viết ví dụ đúng với **DataStax/Apache Cassandra Java Driver 4.x** và **Python cassandra-driver**, hiểu cách chuẩn bị, bind, thực thi và tái sử dụng truy vấn.
4. Xử lý tên keyspace, bảng, cột, lựa chọn truy vấn và điều kiện động bằng **allowlist** và câu CQL do server quyết định, không dùng placeholder cho identifier.
5. Kết hợp kiểm tra kiểu, **tenant/row-level business authorization**, data modeling theo partition key, giới hạn truy vấn, batch, TTL và least privilege.
6. Xây dựng ca kiểm thử chứng minh dữ liệu có dấu nháy hoặc cú pháp giống CQL không đổi cấu trúc truy vấn và người gọi không truy cập ngoài phạm vi quyền.

## 1. Cassandra là NoSQL nhưng CQL vẫn là một ngôn ngữ có cú pháp

Apache Cassandra lưu dữ liệu theo mô hình wide-column và thường được thiết kế theo mẫu truy cập thay vì join quan hệ như SQL truyền thống. Người dùng tương tác với Cassandra qua **CQL** với các câu lệnh giống SQL, ví dụ `SELECT`, `INSERT`, `UPDATE` và `DELETE`. Tuy nhiên, CQL không hỗ trợ toàn bộ tính năng hay toán tử của SQL; không nên bê nguyên cú pháp và mẫu khai thác của một hệ quản trị quan hệ sang Cassandra.

Ví dụ truy vấn hợp lệ với một bảng Cassandra:

```sql
SELECT order_id, status, total_cents
FROM app.orders_by_tenant
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 22222222-2222-2222-2222-222222222222;
```

Trong câu CQL này, `SELECT`, `FROM`, `WHERE`, tên keyspace, bảng và cột là **cú pháp điều khiển**; hai UUID ở vị trí `tenant_id` và `order_id` là **giá trị**. Khi ứng dụng nối trực tiếp giá trị không tin cậy vào CQL text, dữ liệu có thể làm biến dạng cú pháp hoặc thay đổi cách hiểu truy vấn.

Ví dụ dễ mắc lỗi:

```java
// KHÔNG AN TOÀN: username do client gửi bị nối vào CQL text.
String username = request.getParameter("username");
String cql = "SELECT user_id FROM app.users_by_name " +
             "WHERE username = '" + username + "'";
session.execute(cql);
```

Chỉ cần một tên hợp lệ có dấu nháy như `O'Brien` cũng có thể khiến truy vấn ghép chuỗi sai cú pháp. Input ác ý có thể lợi dụng ngữ pháp và cách xử lý cụ thể của CQL để ảnh hưởng truy vấn. **Không được giả định các payload SQL cổ điển như `OR 1=1` luôn hoạt động trong CQL**: bề mặt injection thực tế phụ thuộc ngôn ngữ, driver, phiên bản và câu truy vấn.

**NoSQL injection** trong bài này chủ yếu là **CQL injection do ghép chuỗi**. Nó không giống NoSQL operator injection của MongoDB, nơi object JSON chứa toán tử như `$ne` có thể bị đưa thẳng vào bộ lọc. Cassandra vẫn cần runtime validation, nhưng biện pháp giữ cú pháp CQL không bị input đổi là **query binding**.

## 2. Ranh giới tin cậy: nguồn dữ liệu → parser → driver → CQL

Input không tin cậy có thể đến từ query/path parameter, JSON body, header, ứng dụng mobile, webhook, CSV, log hoặc giá trị đã lưu trong database. Dù được truyền qua TLS hay nằm trong hàng đợi nội bộ, dữ liệu đó **không tự trở thành cú pháp đáng tin**.

```mermaid
flowchart TD
    A["HTTP / mobile / file / message: dữ liệu ngoài"] --> B["Parse + kiểm tra kiểu và phạm vi"]
    B --> C["Xác minh principal và tenant được phép"]
    C --> D["Chọn CQL template cố định"]
    D --> E["PreparedStatement: bind typed values"]
    E --> F["Cassandra driver / CQL engine"]
    F --> G["Bảng đúng partition và quyền"]
    G --> H["Kết quả giới hạn, không lộ dữ liệu ngoài quyền"]
```

Với luồng an toàn, code ứng dụng quyết định **câu lệnh thực hiện điều gì**. Client chỉ cung cấp những giá trị được phép cho các vị trí mà driver định nghĩa là dữ liệu. Một câu CQL `SELECT ... WHERE username = ?` có một placeholder để bind chuỗi username; nội dung chuỗi không được phép tạo thêm cột, thao tác hoặc mệnh đề.

| Thành phần | Ví dụ | Ai có quyền quyết định? |
| --- | --- | --- |
| Keyspace và bảng | `app.orders_by_tenant` | Ứng dụng/configuration đáng tin; không nhận trực tiếp từ request |
| Tên cột và mẫu truy vấn | `tenant_id`, `order_id`, `SELECT` | Code server và data model |
| Giá trị filter | `tenant_id = ?`, `order_id = ?` | Request hoặc ngữ cảnh đã kiểm tra, truyền qua bind |
| Principal/tenant có quyền | Danh tính phiên, membership tenant | Authentication và authorization phía server |
| Giới hạn truy vấn | Số phần tử, paging, TTL, timeout | Chính sách ứng dụng, không giao toàn quyền cho client |

Điều kiện bắt buộc: kiểm tra quyền **khác** kiểm tra injection. Một truy vấn có placeholder có thể trả dữ liệu tenant B nếu người dùng A được phép tự chọn `tenant_id` của B mà backend không xác minh quyền.

## 3. Prepared statement và bind markers trong CQL

**Prepared statement** đại diện cho một câu CQL với cấu trúc đã xác định và các vị trí đánh dấu bằng bind marker, thường là `?` hoặc tên marker tùy khả năng của driver. Ứng dụng **prepare** câu lệnh, tạo **bound statement** với giá trị có kiểu rồi **execute**.

```text
Không an toàn:
  "SELECT ... WHERE username = '" + input + "'"

An toàn:
  CQL template: "SELECT ... WHERE username = ?"
  Bound value:  input
```

Driver chịu trách nhiệm biểu diễn giá trị theo giao thức Cassandra, thay vì yêu cầu developer tự chèn dấu nháy và escape chuỗi. Về mặt thiết kế:

1. **CQL text** phải do ứng dụng sở hữu; không ghép raw input vào trước khi gọi `prepare`.
2. **Giá trị** được bind với thứ tự và kiểu đúng của placeholder.
3. **Identifier và cú pháp động** được chọn từ tập đã phê duyệt, không coi marker giá trị là chỗ thay thế tùy ý.
4. Prepared statement không chứng minh authorization, giới hạn dữ liệu hoặc hiệu năng truy vấn.

Các driver thường cache metadata của prepared statement và có thể chuẩn bị lại câu lệnh khi node không còn thông tin đã chuẩn bị. Tái sử dụng câu CQL cố định giúp tránh chuẩn bị lặp không cần thiết, nhưng **prepared không đồng nghĩa truy vấn luôn nhanh**. Hiệu năng Cassandra còn phụ thuộc partition, clustering, replication, paging và kích thước kết quả.

## 4. Mô hình bảng mẫu: một partition cho mỗi tenant

Để minh họa các ví dụ code, giả sử keyspace `app` đã được tạo bởi provisioning đáng tin cậy và có bảng:

```sql
CREATE TABLE app.orders_by_tenant (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_cents bigint,
    note text,
    PRIMARY KEY ((tenant_id), order_id)
);
```

Trong mô hình này, `tenant_id` là **partition key**, `order_id` là **clustering column**. Điều kiện `WHERE tenant_id = ? AND order_id = ?` xác định một hàng trong partition, phù hợp với kiểu truy vấn ví dụ.

Đây chỉ là **mô hình đào tạo**, không mặc định tối ưu cho production. Partition theo riêng `tenant_id` có thể quá lớn nếu một tenant sở hữu hàng triệu đơn hàng; trong hệ thống thật, cần cân nhắc bucket theo khoảng thời gian, phân bố tenant, giới hạn kích thước partition và các mẫu truy cập thực tế. **Thiết kế partition là bài toán data modeling, không phải vấn đề được giải quyết bởi query binding.**

Một hệ thống có thể dùng thêm bảng `orders_by_status` hoặc materialized view để đáp ứng kiểu truy vấn khác; các bảng đó cũng cần cơ chế quyền và binding tương ứng.

## 5. Java Driver 4.x: chuẩn bị một lần, bind nhiều lần

Ví dụ sau sử dụng API Java Driver 4.x của Cassandra. `CqlSession` giả định được quản lý theo vòng đời ứng dụng; không tạo session mới cho từng request.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;
import java.util.UUID;

record OrderSummary(UUID id, String status, long totalCents) {}

public final class OrderRepository {
    private final CqlSession session;
    private final PreparedStatement findByTenantAndId;

    public OrderRepository(CqlSession session) {
        this.session = session;
        this.findByTenantAndId = session.prepare(
            "SELECT order_id, status, total_cents " +
            "FROM app.orders_by_tenant " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    public Optional<OrderSummary> findOne(
            UUID authorizedTenantId, UUID orderId) {
        BoundStatement bound =
            findByTenantAndId.bind(authorizedTenantId, orderId);
        Row row = session.execute(bound).one();
        if (row == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderSummary(
            row.getUuid("order_id"),
            row.getString("status"),
            row.getLong("total_cents")
        ));
    }
}
```

Đường `findByTenantAndId.bind(...)` truyền **UUID đúng kiểu** theo thứ tự marker trong CQL. Nếu một input bên ngoài chứa chuỗi giống cú pháp CQL, parser UUID ở boundary sẽ từ chối nó; nếu bảng dùng khóa text, `setString` hoặc bind kiểu string vẫn phải giữ nội dung như dữ liệu thay vì ghép chuỗi.

Ở lớp service, `authorizedTenantId` chỉ được đưa vào repository **sau khi xác thực danh tính và kiểm tra quyền truy cập tenant**. Tên biến không phải bằng chứng: API phải thực sự đảm bảo nguồn của giá trị đó đáng tin.

### Bind theo tên và theo vị trí

Tùy driver và CQL, có thể dùng marker được đặt tên để giảm nhầm vị trí:

```java
PreparedStatement ps = session.prepare(
    "SELECT order_id FROM app.orders_by_tenant " +
    "WHERE tenant_id = :tenant_id AND order_id = :order_id"
);

BoundStatement bound = ps.boundStatementBuilder()
    .setUuid("tenant_id", authorizedTenantId)
    .setUuid("order_id", orderId)
    .build();
session.execute(bound);
```

Khi cùng một tên marker xuất hiện nhiều lần hoặc dùng API bind khác, cần xem hành vi của driver cụ thể. Ưu tiên sử dụng một quy ước nhất quán trong codebase và có test kiểm chứng thứ tự/kiểu giá trị.

## 6. Python cassandra-driver: prepare và truyền tuple tham số

Ví dụ Python minh họa cùng mô hình bảng. Session và prepared statement được thiết lập trong thành phần repository lúc khởi tạo:

```python
from uuid import UUID

class OrderRepository:
    def __init__(self, session):
        self.session = session
        self.find_one_stmt = session.prepare(
            "SELECT order_id, status, total_cents "
            "FROM app.orders_by_tenant "
            "WHERE tenant_id = ? AND order_id = ?"
        )

    def find_one(self, authorized_tenant_id: UUID, order_id: UUID):
        bound = self.find_one_stmt.bind((
            authorized_tenant_id,
            order_id,
        ))
        return self.session.execute(bound).one()
```

Đối với request HTTP, chuyển text UUID sang `UUID` trong lớp xử lý đầu vào có cơ chế bắt lỗi, giới hạn độ dài và kiểm tra chính sách tenant. Không đặt `f"...{request.args['orderId']}..."` vào CQL template.

**Lưu ý khi đọc ví dụ giữa các ngôn ngữ:** các API `session.prepare`, `bind`, `setUuid` có tên khác nhau ở mỗi thư viện; marker `?`/named marker và cách mã hóa giá trị phải dùng đúng theo driver. Dùng API bind thật sự, không tự thay `?` bằng nội dung request.

## 7. Query binding không thay authorization và tenant isolation

Giả sử người dùng A thuộc tenant A, nhưng client gửi:

```json
{
  "tenantId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "orderId": "22222222-2222-2222-2222-222222222222"
}
```

Cả hai ID đều đúng định dạng UUID. Nếu service dùng thẳng `tenantId` để gọi `findOne(tenantId, orderId)`, câu CQL **không có injection**, nhưng vẫn có nguy cơ **BOLA/IDOR** nếu người dùng truy cập được order của tenant khác.

Thiết kế an toàn phải có:

- Danh tính **principal** được lấy từ session/token đã xác minh; không tin `X-User-Id`, `X-Role` hoặc `X-Tenant-Id` tự khai.
- Nếu người dùng chọn tenant, kiểm tra **membership và quyền cho hành động hiện tại**. Vai trò quản trị tenant A không tự cho phép truy cập tenant B.
- Query dùng tenant ID **đã được xác minh quyền** làm partition key, không chỉ dựa vào order ID do client gửi.
- Kiểm tra quyền đối với object cụ thể và dữ liệu liên quan (attachment, invoice, owner) khi chính sách đòi hỏi.
- Với thao tác ghi, kiểm tra quyền thay đổi và trạng thái nghiệp vụ, không chỉ quyền đọc.

```text
Controller:
  requestedTenantId, requestedOrderId <- parsed request
  principal <- verified authentication context

Service:
  authorizedTenantId <- membershipPolicy.require(principal, requestedTenantId, "orders.read")
  order <- repository.findOne(authorizedTenantId, requestedOrderId)

Response:
  chỉ những trường được phép; không tiết lộ dữ liệu tenant khác
```

Đây là pseudocode về kiến trúc; `membershipPolicy.require` phải là **kiểm tra quyền thực** chứ không phải hàm chỉ trả lại tham số. Cassandra CQL không tự bảo đảm policy cấp hàng theo HTTP principal như một ORM service có kiểm tra owner; quyền cấp bảng/keyspace của database là lớp phòng thủ bổ sung.

## 8. Dynamic CQL: bind value không áp dụng cho keyspace/table/column

Một lỗi phổ biến là nghĩ có thể đặt marker ở mọi vị trí:

```java
// SAI: marker này không đại diện tên bảng.
session.prepare("SELECT * FROM ? WHERE tenant_id = ?");
```

**Tên keyspace, bảng, cột, phép chọn truy vấn và phần cú pháp CQL** không phải là value parameter thông thường. Nếu ứng dụng cho phép client quyết định các thành phần này bằng cách nối chuỗi, ranh giới injection bị phá vỡ.

Mô hình nên dùng khi tính năng chỉ cho chọn một vài tài nguyên:

```java
// Chỉ là các câu CQL hằng do server sở hữu.
final String ordersCql =
    "SELECT order_id FROM app.orders_by_tenant WHERE tenant_id = ?";
final String invoicesCql =
    "SELECT invoice_id FROM app.invoices_by_tenant WHERE tenant_id = ?";

String cql = switch (validatedResourceKind) {
    case "orders" -> ordersCql;
    case "invoices" -> invoicesCql;
    default -> throw new IllegalArgumentException("Resource không hợp lệ");
};

PreparedStatement ps = session.prepare(cql);
session.execute(ps.bind(authorizedTenantId));
```

Hai bảng nêu trên giả định đã tồn tại và có partition key `tenant_id`. Với production, hãy **prepare/cache truy vấn khi khởi tạo component**, không prepare lại mỗi request như ví dụ ngắn. Quan trọng là `validatedResourceKind` chỉ chọn một trong các CQL template cố định, không trở thành một đoạn CQL tự do.

Nếu thật sự phải dùng keyspace động trong kiến trúc schema/keyspace-per-tenant, server cần ánh xạ tenant đã phân quyền sang identifier do provisioning quản lý. Dùng API identifier quoting/SQL-CQL builder đúng phiên bản driver, quote **từng thành phần tên** theo cú pháp CQL và tránh tự nối ký tự. **Identifier quoting không phải authorization**: một tên bảng/keyspace hợp lệ có thể vẫn thuộc tổ chức khác. Kiểm tra thêm quyền DB role, integrity của registry và behavior của connection/session.

## 9. CQL data modeling, ORDER BY, IN và ALLOW FILTERING

Prepared statement giúp tách dữ liệu khỏi cú pháp, nhưng **không khiến mọi truy vấn CQL trở nên hợp lệ hoặc hiệu quả**. Cassandra thiết kế truy vấn quanh partition key và clustering columns; không hỗ trợ join và các kiểu lọc/sắp xếp tùy ý như SQL quan hệ.

Một số tình huống:

| Yêu cầu từ client | Rủi ro nếu làm tùy tiện | Thiết kế tốt hơn |
| --- | --- | --- |
| Lọc theo status không nằm trong khóa/index | Query có thể bị từ chối hoặc cần scan/filter tốn kém | Bảng theo access pattern, index thích hợp, có giới hạn |
| Sort theo bất kỳ cột nào | CQL `ORDER BY` bị giới hạn theo clustering order và khả năng của schema | Chỉ hỗ trợ lựa chọn data model cho phép |
| `IN` với hàng nghìn phần tử | Query lớn, tăng tài nguyên và độ trễ | Giới hạn số lượng, thiết kế partition/read pattern |
| Thêm `ALLOW FILTERING` khi query lỗi | Có thể dẫn tới đọc/lọc nhiều dữ liệu ngoài dự kiến | Thiết kế bảng/index theo truy vấn, không bật tùy tiện |
| Cho client truyền nguyên mệnh đề `WHERE` | Cú pháp CQL do client kiểm soát → injection | Filter DSL rất giới hạn, server tự dựng template |
| Client chọn `LIMIT` quá lớn | Tốn tài nguyên, làm lộ nhiều dữ liệu | Kiểm tra giới hạn, paging/token phù hợp |

Không dùng `ALLOW FILTERING` làm cách sửa tự động mọi query bị Cassandra từ chối. Nó **không phải cơ chế chống injection** và có thể làm tăng tải. Tương tự, `IN` và các chức năng truy vấn có nhiều giới hạn phụ thuộc schema và phiên bản Cassandra. Hãy dùng query có thể thực thi hiệu quả theo partition key; chỉ bind các value mà CQL/driver cho phép.

Về danh sách `IN`, driver và phiên bản CQL có thể hỗ trợ những cách bind khác nhau như nhiều marker hoặc bind collection tại vị trí được hỗ trợ. Phải xác minh cách khai báo và kiểu dữ liệu cụ thể trong stack đang dùng; **không** nối một chuỗi ID do client cung cấp vào `IN (...)`. Nếu phải tạo số marker động, chỉ sinh marker từ **số lượng phần tử đã kiểm tra**, rồi bind mỗi value; áp giới hạn phần tử.

## 10. Ghi dữ liệu: INSERT, UPDATE, TTL và batch

Binding quan trọng cả với thao tác ghi:

```java
PreparedStatement updateNote = session.prepare(
    "UPDATE app.orders_by_tenant SET note = ? " +
    "WHERE tenant_id = ? AND order_id = ?"
);

BoundStatement bound = updateNote.bind(
    validatedNote, authorizedTenantId, validatedOrderId
);
session.execute(bound);
```

`validatedNote` là string đã được kiểm tra kiểu và độ dài. Dấu nháy hoặc chuỗi giống CQL trong nội dung ghi chú **vẫn chỉ là dữ liệu**.

**Quan trọng về Cassandra:** một `UPDATE` thông thường có thể mang ngữ nghĩa *upsert* khi hàng chưa tồn tại; đừng giả định giống một số database quan hệ rằng thao tác luôn sửa đúng một hàng có trước. Với tác vụ chỉ cho sửa bản ghi tồn tại hoặc cần so sánh trạng thái, phải thiết kế điều kiện ứng dụng phù hợp, cân nhắc **lightweight transaction (LWT)** và kiểm tra kết quả `[applied]` khi dùng conditional mutation.

### TTL và write timestamp

Cassandra hỗ trợ TTL cho dữ liệu ghi theo những điều kiện nhất định. Nếu nghiệp vụ cho phép client chọn TTL, phải kiểm tra **giá trị và giới hạn giữ dữ liệu** trước khi đưa vào lệnh; TTL quá ngắn có thể làm mất dữ liệu sớm, TTL quá dài có thể phá chính sách lưu trữ.

```java
// Ví dụ CQL có TTL marker; hỗ trợ cụ thể tùy phiên bản CQL/driver.
PreparedStatement updateWithTtl = session.prepare(
    "UPDATE app.orders_by_tenant USING TTL ? SET note = ? " +
    "WHERE tenant_id = ? AND order_id = ?"
);
int validatedTtlSeconds = 3600; // Kiểm tra giới hạn theo chính sách.
session.execute(updateWithTtl.bind(
    validatedTtlSeconds, validatedNote,
    authorizedTenantId, validatedOrderId
));
```

TTL không phải nơi client được phép chèn cú pháp `USING` tùy ý. Tránh cho client chọn write timestamp vượt chính sách; timestamp ảnh hưởng thứ tự thắng của các bản ghi trong cơ chế last-write-wins. Các giới hạn thời gian và retention cần được xác định trong domain service.

### Batch và điều kiện cập nhật

Cassandra `BATCH` **không nên dùng mặc định để tăng tốc mọi write**. Batch lớn hoặc trên nhiều partition có thể tăng tải và gây điểm nghẽn. Chỉ dùng khi ngữ nghĩa và data model yêu cầu; giới hạn số mutation, kích thước và số partition theo thực tế triển khai. Bind tham số cho từng statement trong batch, không tạo một chuỗi CQL ghép nhiều payload từ client.

Một conditional update dùng cú pháp CQL như `IF status = ?` có thể yêu cầu LWT và chi phí đồng thuận lớn hơn thao tác thông thường. Nếu dùng, phải kiểm tra kết quả áp dụng thay vì mặc định thành công, đồng thời bảo đảm quyền tenant/object trước khi ghi. Cơ chế LWT phục vụ điều kiện cạnh tranh, **không thay authorization**.

## 11. Database roles, least privilege và các cơ chế bảo vệ bổ sung

Một truy vấn bind đúng có thể vẫn đọc/sửa dữ liệu sai nếu service dùng credentials có phạm vi quá rộng và authorization sai. Tùy phiên bản Cassandra, hệ thống quản lý authentication/role và các quyền trên keyspace, table hoặc resource khác.

Các nguyên tắc khi vận hành:

1. Dùng danh tính database dành riêng cho service; không thực thi request thường bằng tài khoản quản trị có quyền `CREATE`, `ALTER`, `DROP` tùy ý.
2. Cấp quyền `SELECT`, `MODIFY` và những quyền cần thiết theo mô hình Cassandra/phiên bản, tránh cấp vượt nhu cầu. Chính sách business-level tenant vẫn phải kiểm tra ở ứng dụng.
3. Giới hạn endpoint cho phép DDL hoặc thay đổi role, tách đường provisioning/migration khỏi runtime API.
4. Bảo vệ credentials/secret và kết nối theo cấu hình phù hợp; không log mật khẩu, token hoặc giá trị bind nhạy cảm.
5. Cấu hình timeout, paging, retry policy, rate limiting và hạn chế dữ liệu trả về. Kiểm tra retry có thể làm lặp mutation không idempotent.
6. Đánh giá giới hạn blast radius: một tài khoản database chung có quyền với toàn bộ tenant làm tăng tác động nếu app thiếu authorization.

**Cassandra GRANT quyền trên bảng/keyspace không tự biến thành kiểm tra owner ở từng hàng.** Nếu dùng shared-table với `tenant_id` là partition key, service vẫn phải kiểm tra quyền tenant trước mọi read/write. Không suy ra row-level authorization từ việc CQL có tham số.

## 12. Second-order injection và dữ liệu từ bảng cấu hình

Không phải mọi nguồn nguy hiểm đều đến trực tiếp từ request hiện tại. Giả sử ứng dụng lưu tên bảng báo cáo bằng truy vấn có bind, sau đó một job nền đọc và ghép giá trị này vào CQL:

```text
Lúc lưu:
  INSERT INTO app.report_config (...) VALUES (?, ...)
  (tên bảng được lưu như data)

Lúc thực thi job:
  "SELECT ... FROM " + savedTableName + " WHERE tenant_id = ?"
  (tên bảng được dùng như cú pháp)
```

Lỗi có thể xuất hiện ở **lần sử dụng thứ hai**. Việc dữ liệu đã nằm trong Cassandra không có nghĩa nó có nguồn đáng tin. Khi config chọn table/keyspace, dùng **ID nghiệp vụ** đã kiểm tra và ánh xạ sang danh sách table/query template server kiểm soát; không chèn CQL fragment do người dùng từng lưu.

Các nguồn khác cần review: tên cột trong export, điều kiện tìm kiếm lưu trước, cấu hình từ tenant admin, metadata import, truy vấn do job scheduler tạo, dữ liệu trong message queue và các trường client gửi dưới dạng JSON. Khi một trường string được dùng làm identifier, phải xem lại **ai được quyền đặt giá trị đó**.

## 13. Ghi log, xử lý lỗi và quan sát truy vấn

Thao tác theo prepared statement làm rõ đường dataflow, nhưng logging/tracing cũng cần thiết kế an toàn:

- Ghi **query template/operation ID**, thời gian, kết quả, request correlation ID và tenant đã xác minh; không log mọi bound value một cách mặc định.
- Che dữ liệu nhạy cảm và hạn chế lưu raw CQL/stack trace trong response cho client. Lỗi parser, invalid type, unauthorized tenant hoặc timeout nên được ánh xạ thành mã lỗi phù hợp.
- Khi quan sát truy vấn thất bại, phân biệt **invalid query do schema CQL**, **authentication/authorization**, **unavailable/timeout** và giới hạn tài nguyên; tránh sửa lỗi bằng cách bật `ALLOW FILTERING` vô điều kiện.
- Kiểm soát dữ liệu đầu vào được phản chiếu lên dashboard: string từ Cassandra vẫn phải output-encode khi hiển thị HTML để tránh XSS.
- Nếu query dùng execution profile, consistency level hoặc speculative execution, phải xem chúng ảnh hưởng latency, retry và tính đúng đắn; đây không phải biện pháp thay thế bind parameter.

Đặc biệt, **đừng tự tạo CQL string chứa secret để “dễ debug”**. Nhiều log driver có thể lưu statement, và một số chế độ tracing có thể ghi metadata. Dùng dữ liệu kiểm thử giả khi cần kiểm tra statement.

## 14. Bộ kiểm thử Cassandra query binding

Thử nghiệm chỉ nên chạy trong môi trường được phép, trên keyspace/test cluster và dữ liệu không nhạy cảm. Xác minh cả **cấu trúc CQL được gửi** và **đối tượng thực sự được truy cập**, không chỉ status code.

| Ca kiểm thử | Input/hành vi thử | Điều mong đợi |
| --- | --- | --- |
| UUID hợp lệ | `tenant_id` và `order_id` đúng định dạng | Trả đúng một hàng hoặc không có hàng |
| UUID sai định dạng | `orderId="abc"` | Bị từ chối ở parser/validation; không ghép text vào CQL |
| Tên chứa nháy | `username="O'Brien"` | Nếu kiểu string được cho phép, bind và tìm literal; không lỗi syntax |
| Cú pháp giống truy vấn | String có dấu nháy, comment, dấu chấm phẩy | Không tạo mệnh đề hay thao tác CQL mới |
| Cột/filter động | Tên cột không thuộc allowlist | Bị từ chối trước khi tạo query |
| Keyspace/table động | Client gửi bảng/keyspace khác | Không ảnh hưởng template được server chọn |
| Object JSON thay string | `username={"$ne":null}` | Bị từ chối theo kiểu; không chuyển object bừa vào driver |
| Tenant khác | A gửi UUID tenant B | Service từ chối theo policy, dù UUID hợp lệ |
| Order khác chủ | A gửi orderId thuộc phạm vi không cho phép | Không đọc/sửa ngoài quyền |
| UPDATE không tồn tại | Gửi khóa của hàng chưa tạo | Không vô tình upsert ngoài nghiệp vụ |
| TTL không hợp lệ | TTL âm, quá ngắn hoặc quá lớn | Không thực thi mutation vi phạm chính sách |
| Danh sách lớn | `IN` có nhiều phần tử | Giới hạn số lượng, không ghép giá trị thành CQL |
| Full scan | Filter cần `ALLOW FILTERING` | Không bật tùy ý; query theo data model |
| Retry/timeout | Mạng lỗi trong lúc ghi | Không lặp side effect sai ngữ nghĩa; xử lý lỗi nhất quán |
| Background job | Table/query từ cấu hình đã lưu | Chỉ chọn template allowlisted, không second-order injection |
| Trả dữ liệu cho web | Note chứa HTML | Được render như text hoặc output-encode theo sink |

### Cách kiểm thử qua code

Với Java Driver, test ở repository có thể spy/mock lớp thực thi hoặc dùng Cassandra test cluster để xác nhận:

```text
CQL template:
  SELECT order_id, status FROM app.orders_by_tenant
  WHERE tenant_id = ? AND order_id = ?

Bound values:
  tenant_id = UUID đã được service xác minh quyền
  order_id  = UUID từ request đã được parse
```

Test auth phải có **hai tenant thực sự tồn tại với dữ liệu khác nhau**. Nếu một request của A đến B bị trả `404` chỉ vì order không tồn tại, test đó chưa chứng minh authorization. Bổ sung fixture có order thật của B, verify bị từ chối theo policy và không có thay đổi dữ liệu. Với thao tác ghi, kiểm tra cả kết quả conditional mutation và trạng thái cuối của hàng.

Các kiểm thử hợp đồng cần chứng minh không có đường code dùng `session.execute("..." + input)` hoặc `session.prepare("..." + input)` với input ở vị trí cú pháp. Static analysis có thể tìm ứng viên, nhưng vẫn cần review nguồn dữ liệu và quyền.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao chưa đúng | Phương án đúng |
| --- | --- | --- |
| “NoSQL không dùng SQL nên không injection” | CQL vẫn là ngôn ngữ có cú pháp điều khiển | Bind value bằng prepared statement |
| “CQL hỗ trợ mọi cú pháp SQL” | Cassandra có mô hình truy vấn khác SQL quan hệ | Dựa vào tài liệu CQL/driver và data model thật |
| “Prepare câu đã nối input vẫn an toàn” | Input đã bị đưa thành CQL text trước khi prepare | Chuẩn bị template cố định, bind sau |
| “Marker thay được tên bảng/keyspace” | Marker dùng cho value, không cho identifier | Allowlist và identifier API/câu query hằng |
| “Một UUID hợp lệ là có quyền xem order” | Đúng định dạng không chứng minh membership/ownership | Xác thực và object-level authorization |
| “Bind xong thì query sẽ nhanh” | Cassandra còn chịu ảnh hưởng partition và truy vấn | Thiết kế bảng theo access pattern, paging, timeout |
| “ALLOW FILTERING giúp query linh hoạt và an toàn” | Có thể tạo truy vấn tốn tài nguyên; không chống injection | Data modeling và giới hạn truy vấn |
| “UPDATE chỉ sửa hàng đang có” | Cassandra UPDATE có thể có upsert semantics | Xác định contract, dùng điều kiện/LWT khi cần |
| “Batch luôn nhanh và atomic toàn hệ thống” | Batch đa partition có chi phí và ngữ nghĩa riêng | Chỉ dùng khi cần, giới hạn và kiểm thử |
| “Role database có quyền là mọi user web đều có quyền” | DB role và quyền nghiệp vụ khác nhau | Chính sách tenant/action tại service |
| “Đã lấy từ Cassandra thì là trusted” | Dữ liệu có thể bắt nguồn từ user trước đó | Giữ data/code boundary cho mọi lần dùng |

## 16. Bài tập tình huống: API tìm đơn hàng đa tenant

Một ứng dụng dùng Cassandra nhận request:

```http
GET /orders?tenantId=bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb&orderId=22222222-2222-2222-2222-222222222222&sort=created_at
Authorization: Bearer <token-of-tenant-a-user>
X-Cassandra-Table: app.orders_by_tenant
```

Code phía backend:

```java
// KHÔNG AN TOÀN: mọi thành phần từ client đều được tin.
String table = request.getHeader("X-Cassandra-Table");
String tenant = request.getParameter("tenantId");
String order = request.getParameter("orderId");
String cql = "SELECT * FROM " + table +
    " WHERE tenant_id = " + tenant +
    " AND order_id = " + order;
session.execute(cql);
```

Developer đề xuất thêm `session.prepare(cql)` nhưng giữ nguyên phép nối chuỗi.

**Câu hỏi:** Cách sửa đó có đủ không? Hãy thiết kế lại luồng đọc/ghi và các test chứng minh cả chống injection lẫn chống truy cập chéo tenant.

**Gợi ý đáp án:**

1. **Không đủ.** Nếu ghép raw input trước rồi mới prepare, câu CQL đã bị tạo từ dữ liệu không tin cậy; chưa có placeholder giá trị.
2. `X-Cassandra-Table` là header do client kiểm soát, không được quyết định bảng. Dùng query template cố định hoặc chọn mẫu từ allowlist đã được server kiểm soát.
3. Parse `orderId`, `tenantId` thành UUID với giới hạn/validation; từ chối format sai ở boundary.
4. Xác thực token để lấy principal; kiểm tra principal có quyền `orders.read` trong tenant đề nghị. Chỉ truyền tenant ID **đã được policy xác minh** xuống repository.
5. Chuẩn bị CQL `SELECT order_id, status, total_cents FROM app.orders_by_tenant WHERE tenant_id = ? AND order_id = ?`, rồi bind hai UUID theo đúng thứ tự.
6. Không dùng `sort` tùy ý. Với truy vấn theo một order ID, sort không có ý nghĩa; nếu cần danh sách sắp xếp, thiết kế bảng theo clustering order và chỉ cho những lựa chọn CQL hỗ trợ.
7. Với cập nhật, kiểm tra quyền `orders.write`, field được phép sửa, trạng thái nghiệp vụ; nếu không được upsert, thiết kế conditional mutation và kiểm tra `[applied]`.
8. Test có hai tenant và order tồn tại thực sự; A không được đọc/sửa B, header table bị bỏ qua, CQL text giữ nguyên khi input chứa dấu nháy/cú pháp, UUID lỗi bị từ chối, giá trị TTL hoặc số lượng kết quả vượt giới hạn bị chặn.

Phác thảo lời gọi an toàn:

```java
// membershipPolicy.require() phải kiểm tra quyền thực sự.
UUID authorizedTenantId = membershipPolicy.require(
    principal, requestedTenantId, "orders.read"
);
UUID orderId = validatedOrderId;

PreparedStatement ps = session.prepare(
    "SELECT order_id, status, total_cents " +
    "FROM app.orders_by_tenant WHERE tenant_id = ? AND order_id = ?"
);
Row row = session.execute(ps.bind(authorizedTenantId, orderId)).one();
```

Trong ứng dụng thật, nên prepare/cache query khi khởi động service, không tạo mới trên mỗi request. Cần triển khai xử lý lỗi, tracing phù hợp, kiểm soát session và response DTO, đồng thời tránh dùng thông tin nhận từ client làm bằng chứng authorization.

## Ghi nhớ

**Cassandra query binding là ranh giới bảo vệ giữa dữ liệu không tin cậy và cú pháp CQL.** Chuẩn bị query template do ứng dụng kiểm soát, bind giá trị theo đúng kiểu bằng driver, và không nối raw input vào CQL trước khi prepare. Keyspace, bảng, cột và cấu trúc truy vấn phải được chọn từ các lựa chọn đáng tin; marker không thay thế identifier. Đồng thời, Cassandra không tự biết người dùng HTTP có quyền trên tenant/hàng nào: cần validation, authentication, object/tenant authorization, quyền database tối thiểu, thiết kế partition hiệu quả, giới hạn TTL/batch/scan và kiểm thử trên dữ liệu thật của môi trường thử nghiệm. SQL/NoSQL injection, XSS, OS command injection và prompt injection có sink khác nhau; luôn dùng biện pháp đúng ngữ cảnh khi dữ liệu đi tới điểm sử dụng tiếp theo.
