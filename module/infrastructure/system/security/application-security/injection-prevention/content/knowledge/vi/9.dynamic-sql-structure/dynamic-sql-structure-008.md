# Dynamic schema: xây dựng SQL an toàn khi tên schema thay đổi theo ngữ cảnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **dynamic schema** trong SQL là trường hợp ứng dụng lựa chọn tên schema/namespace tại thời điểm chạy, chẳng hạn kiến trúc nhiều tenant với một schema cho mỗi tenant.
2. Phân biệt **identifier** như tên schema, bảng, cột với **giá trị dữ liệu** trong truy vấn; giải thích vì sao placeholder thông thường không thay thế tên schema.
3. Thiết kế đường đi từ tenant được xác thực và phân quyền tới schema được cấp phát bởi hệ thống, thay vì tin chuỗi `schema` do client gửi.
4. Dựng tên đối tượng SQL bằng API identifier-quoting phù hợp, bind riêng các giá trị bằng parameterized query.
5. Nhận diện rủi ro `search_path`, connection pooling, quyền `USAGE`/`CREATE`, dynamic DDL, migration và nhầm lẫn giữa các tenant.
6. Xây dựng bộ kiểm thử chứng minh không thể chèn cú pháp SQL hoặc truy cập schema không thuộc quyền, kể cả khi tên schema có ký tự đặc biệt hoặc request được sửa trực tiếp.

## 1. Dynamic schema là gì?

Trong cơ sở dữ liệu quan hệ, **schema** là một không gian tên chứa các đối tượng như bảng, view, function và sequence. Ví dụ với PostgreSQL:

```sql
SELECT id, total_cents
FROM tenant_alpha.orders
WHERE id = 42;
```

Ở đây, `tenant_alpha` là **tên schema**, `orders` là **tên bảng**, `id` là **tên cột**, còn `42` là **giá trị** được dùng để lọc dữ liệu. Khi ứng dụng cho phép schema được chọn lúc thực thi, nó đang tạo **cấu trúc SQL động**, khác với chỉ thay đổi giá trị trong `WHERE`.

Một trường hợp phổ biến là SaaS nhiều khách hàng (multi-tenant):

```text
Database: rental_platform
├── app_control
│   └── tenant_registry        # Ánh xạ tenant được cấp quyền -> schema
├── tenant_a1
│   ├── orders
│   └── invoices
├── tenant_b2
│   ├── orders
│   └── invoices
└── tenant_c3
    ├── orders
    └── invoices
```

Ứng dụng muốn thực thi cùng một loại truy vấn với những bảng nằm trong schema khác nhau tùy tenant. Việc đổi schema có thể xuất hiện trong truy vấn thông thường, tác vụ báo cáo, job nền, provisioning và migration.

**Lưu ý về thuật ngữ:** *dynamic schema* ở bài này nghĩa là **chọn hoặc quản lý tên schema của database trong SQL động**. Nó không có nghĩa là JSON Schema để validate request, cũng không đồng nghĩa việc sửa cấu trúc cột tùy ý cho mỗi request. Các vấn đề kiểu JSON và migration có liên quan nhưng có mục đích riêng.

## 2. Vì sao dynamic schema dễ tạo SQL injection?

Giả sử API nhận `X-Tenant-Schema` rồi ghép trực tiếp vào tên bảng:

```python
# KHÔNG AN TOÀN: schema_name đến từ HTTP header.
schema_name = request.headers["X-Tenant-Schema"]
order_id = request.args["orderId"]

query = (
    f"SELECT id, total_cents FROM {schema_name}.orders "
    f"WHERE id = {order_id}"
)
cur.execute(query)
```

Code trên có **hai ranh giới bị phá vỡ**:

- `schema_name` được coi như **identifier/cú pháp SQL** do client quyết định.
- `order_id` được ghép thành **biểu thức SQL** thay vì một tham số giá trị.

Kẻ tấn công có thể thử đưa dấu nháy, dấu chấm, dấu cách hoặc cú pháp SQL vào vị trí schema để thay đổi câu lệnh. Nhưng ngay cả khi `schema_name` chỉ gồm chữ và số, ứng dụng vẫn có lỗi **phân quyền** nếu người dùng của tenant A được phép tự chọn schema tenant B. Injection và truy cập chéo tenant là hai rủi ro riêng biệt, cần xử lý đồng thời.

Một cách sửa nửa vời vẫn chưa đủ:

```python
# VẪN KHÔNG AN TOÀN CHO SCHEMA nếu giá trị này do client kiểm soát:
cur.execute(
    f"SELECT id FROM {schema_name}.orders WHERE id = %s",
    (validated_order_id,),
)
```

`order_id` đã được bind nhưng **tên schema vẫn bị nội suy vào cú pháp**. Đây là lý do phải thiết kế riêng phần cú pháp động.

## 3. Tách bốn vai trò: tenant, schema, identifier và value

Các vai trò không được gộp chung thành một chuỗi:

| Khái niệm | Ví dụ | Nguồn có thẩm quyền | Cách sử dụng |
| --- | --- | --- | --- |
| **Principal** | Người dùng/ứng dụng đã đăng nhập | Session/token đã xác minh | Xác định ai đang gọi |
| **Tenant ID** | `ten_7f...` | Tenant registry và kiểm tra quyền thành viên | Chọn phạm vi dữ liệu được phép |
| **Schema name** | `tenant_7f...` | Metadata cấp phát bởi hệ thống | Đưa vào SQL như identifier đã được quote |
| **Value** | Order ID, trạng thái, ngày | Request sau kiểm tra kiểu/miền giá trị | Bind qua placeholder của driver |

Mô hình luồng xử lý:

```mermaid
flowchart TD
    A["Client gửi tenantId / orderId"] --> B["Xác thực principal"]
    B --> C["Kiểm tra principal được phép dùng tenantId"]
    C --> D["Tra registry: tenantId -> schema_name"]
    D --> E["Quote schema/table thành SQL identifier"]
    A --> F["Parse và validate orderId"]
    E --> G["Dựng SQL template"]
    F --> H["Bind value riêng"]
    G --> I["DB driver thực thi"]
    H --> I
    I --> J["DB quyền tối thiểu + trả dữ liệu trong phạm vi"]
```

Trong thiết kế này, `tenantId` có thể là một lựa chọn hợp lệ do client gửi **nếu** hệ thống hỗ trợ người dùng thuộc nhiều tenant. Dù vậy, server luôn xác minh quyền thành viên hoặc quyền tác vụ, sau đó dùng một **bản ghi registry đáng tin cậy** để suy ra schema. Không lấy `schema_name` từ header, path, cookie hoặc JSON do client tự khai làm nguồn quyền.

Việc lưu `schema_name` trong database không tự khiến nó đáng tin: metadata có thể bị thay đổi bởi đường quản trị lỗi, import hoặc tài khoản bị xâm nhập. Quá trình cấp phát phải giữ tính toàn vẹn của registry và giới hạn ai được sửa mapping.

## 4. Placeholder chỉ đại diện value, không đại diện schema

Trong PostgreSQL/Psycopg, một giá trị có thể được bind bằng `%s`:

```python
cur.execute(
    "SELECT id FROM app_control.tenant_registry WHERE tenant_id = %s",
    (authorized_tenant_id,),
)
```

Tuy nhiên, lệnh sau không thể sử dụng placeholder để làm **tên schema**:

```python
# SAI về ngữ pháp và mục đích:
cur.execute(
    "SELECT id FROM %s.orders WHERE id = %s",
    (schema_name, order_id),
)
```

Placeholder là **một biểu thức giá trị**, không phải token đại diện cho identifier, dấu chấm phân tách, tên bảng hoặc phần SQL tùy ý. Database cần phân tích các tên đối tượng khi xây dựng truy vấn; một string value không trở thành tên schema hợp lệ chỉ bằng cách bind.

Giải pháp là dùng **API dựng cấu trúc SQL an toàn theo dialect/driver** và lựa chọn identifier từ metadata đã được phân quyền. Trong Psycopg 3, `psycopg.sql.Identifier` đảm nhận việc quote identifier đúng chuẩn PostgreSQL:

```python
from psycopg import sql

statement = sql.SQL(
    "SELECT id, total_cents FROM {} WHERE id = %s"
).format(sql.Identifier(schema_name, "orders"))

with conn.cursor() as cur:
    cur.execute(statement, (validated_order_id,))
    row = cur.fetchone()
```

`sql.Identifier(schema_name, "orders")` tạo một **qualified identifier** gồm hai thành phần được quote riêng biệt, dạng `"tenant_a1"."orders"`. Không viết `sql.Identifier(schema_name + ".orders")`, vì cách đó sẽ coi cả chuỗi chứa dấu chấm như **một identifier duy nhất**.

### Quote identifier khác với đặt dấu nháy cho literal

```text
Identifier:  "tenant_a1"."orders"
String data: 'tenant_a1'
```

Nháy kép bảo vệ tên đối tượng theo quy tắc PostgreSQL; nháy đơn thường đánh dấu string literal. Không tự thêm nháy kép bằng `'"' + userInput + '"'` hoặc tự viết regex escape dấu nháy: dễ sai với dialect, thành phần tên và giới hạn định dạng. Ưu tiên API của driver/SQL builder đã được kiểm chứng.

**Identifier quoting chỉ ngăn chuỗi biến thành cú pháp SQL ngoài ý muốn. Nó không cấp quyền.** Nếu người dùng có thể chọn một tên schema hợp lệ nhưng không thuộc tenant của họ, API vẫn có lỗ hổng truy cập.

## 5. Ví dụ thực tế: truy vấn trong schema của tenant được cấp quyền

Ví dụ Python dùng Psycopg 3. Chức năng `require_tenant_access` đại diện cho một service đã xác minh principal, tenant, membership và quyền thao tác, không phải một hàm chấp nhận mù quáng ID từ client:

```python
from psycopg import sql

def list_orders_for_tenant(
    conn,
    principal,
    requested_tenant_id: str,
    requested_status: str,
) -> list[tuple]:
    allowed_statuses = {"new", "paid", "cancelled"}
    if requested_status not in allowed_statuses:
        raise ValueError("Trạng thái đơn hàng không hợp lệ")

    # Service phân quyền: raise nếu principal không được truy cập tenant.
    tenant_id = require_tenant_access(
        principal, requested_tenant_id, action="orders.read"
    )

    # Registry thuộc quyền quản lý của ứng dụng, không phải request.
    with conn.cursor() as cur:
        cur.execute(
            "SELECT schema_name FROM app_control.tenant_registry "
            "WHERE tenant_id = %s AND is_active = TRUE",
            (tenant_id,),
        )
        registry_row = cur.fetchone()

    if registry_row is None:
        raise LookupError("Tenant chưa được cấp phát")

    schema_name = registry_row[0]
    # Registry và quyền ghi mapping phải được bảo vệ ở tầng provisioning.
    # Có thể kiểm tra thêm naming policy ở đây để phát hiện dữ liệu hỏng.
    if not isinstance(schema_name, str) or not schema_name.startswith("tenant_"):
        raise RuntimeError("Metadata schema không hợp lệ")

    query = sql.SQL(
        "SELECT id, total_cents, created_at "
        "FROM {} WHERE status = %s ORDER BY created_at DESC LIMIT %s"
    ).format(sql.Identifier(schema_name, "orders"))

    with conn.cursor() as cur:
        cur.execute(query, (requested_status, 50))
        return cur.fetchall()
```

Các phần `require_tenant_access`, `conn` và thiết kế registry là giả định, phục vụ mục đích giảng giải; chúng cần được triển khai phù hợp với hệ thống thực tế. Đặc biệt, `startswith("tenant_")` chỉ là một **kiểm tra vệ sinh metadata**, **không** xác minh quyền và không đủ để chứng minh tên schema có đúng định dạng nội bộ. Trong sản phẩm, nên định nghĩa chính sách tên chặt hơn (ví dụ mapping UUID nội bộ sang tên do provisioning tạo), giới hạn unique và khóa quyền cập nhật registry.

Ở đây có ba rào chắn chính:

1. **Authorization**: chỉ tenant được phép mới đi tới bước tra registry.
2. **Identifier API**: mọi tên schema/table được quote theo quy tắc SQL, không bị diễn giải thành câu lệnh bổ sung.
3. **Value binding**: `status` và `LIMIT` là tham số dữ liệu, không bị nội suy vào cú pháp.

Nếu cùng một người dùng được xem nhiều tenant, API cũng cần quyết định rõ có hỗ trợ chọn tenant chủ động hay không, và phải kiểm tra lại quyền mỗi lần thực hiện hành động nhạy cảm. Không dùng một `tenantId` cũ hoặc cache quyền không cập nhật làm bảo đảm mặc định cho mọi request.

## 6. Sinh tên schema ở bước provisioning, không ở mỗi request

Schema-per-tenant thường cần thao tác **cấp phát** (*provisioning*). Thay vì để client truyền tên schema tự do, server có thể tạo tên từ định danh nội bộ đã được chuẩn hóa hoặc từ một mã ngẫu nhiên duy nhất:

```python
import uuid

def new_schema_name() -> str:
    return "tenant_" + uuid.uuid4().hex
```

Hàm trả về chuỗi ký tự thường, chỉ gồm tiền tố cố định và 32 chữ số hex, không chứa dấu chấm hoặc ký tự điều khiển. Tuy nhiên, tính an toàn toàn diện còn phụ thuộc vào việc **đăng ký mapping một cách nguyên tử**, kiểm tra trùng và quản lý vòng đời tenant.

Ví dụ phần DDL cho một tác vụ provisioning đã được phân quyền:

```python
from psycopg import sql

schema_name = new_schema_name()

with conn.cursor() as cur:
    cur.execute(
        sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema_name))
    )
    cur.execute(
        sql.SQL(
            "CREATE TABLE {} ("
            "id BIGINT PRIMARY KEY, "
            "status TEXT NOT NULL, "
            "total_cents BIGINT NOT NULL, "
            "created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP"
            ")"
        ).format(sql.Identifier(schema_name, "orders"))
    )
```

Đây chỉ là **lõi minh họa DDL**. Tác vụ triển khai thật cần giao dịch/provisioning workflow, migration version, phân quyền tạo schema, xử lý lỗi và rollback, cấp quyền cho runtime role, audit và cập nhật tenant registry sau khi cấp phát thành công. Không chạy `CREATE SCHEMA` trực tiếp từ request người dùng thông thường hoặc cho runtime API quyền quản trị database.

Nếu tên schema là biến do người vận hành cung cấp trong một công cụ migration, vẫn phải dùng `Identifier` và kiểm tra nguồn lệnh; “công cụ nội bộ” không đảm bảo mọi biến đều là dữ liệu tin cậy.

## 7. search_path: tránh phụ thuộc vào namespace ngầm định

PostgreSQL hỗ trợ `search_path` để chọn thứ tự tìm kiếm các đối tượng không được viết đầy đủ schema. Ví dụ:

```sql
SELECT id FROM orders;
```

Tên `orders` trên có thể được resolve đến bảng khác nhau tùy `search_path` của session. Nếu một schema do vai trò ít tin cậy có quyền tạo đối tượng được đặt sớm trong `search_path`, các tên bảng, function hoặc đối tượng khác có thể bị **shadowing**: hệ thống dùng đối tượng khác với ý định.

Tình huống rủi ro:

```text
Kỳ vọng: app_control.audit_events
Thực tế: search_path trỏ tới tenant_untrusted, app_control
=> Tên audit_events không có schema qualification có thể resolve sai.
```

Biện pháp:

- **Ưu tiên tên fully qualified** cho bảng quan trọng: `"schema"."table"` bằng API identifier, thay vì thay `search_path` theo request rồi gọi bảng không có schema.
- Giới hạn quyền `CREATE` trong các schema xuất hiện ở search path của tài khoản runtime. Không đặt schema mà bên ít tin cậy có thể tạo object vào đường tìm kiếm của thao tác có quyền cao.
- Xem xét quyền của các role, function `SECURITY DEFINER`, extension và temporary object; tránh để tên object không đầy đủ phụ thuộc vào một search path có thể bị chi phối ngoài ý muốn.
- Nếu bắt buộc dùng `search_path`, thiết lập nó dưới quyền của code tin cậy, dùng nguyên tắc phạm vi transaction và reset đúng cách; không tin chuỗi được lấy từ client.

**Lưu ý:** không nên giải quyết vấn đề bằng cách đưa tên schema trực tiếp vào một chuỗi `SET search_path = ` rồi nối thêm input. Đó vẫn là việc đặt dữ liệu vào cú pháp SQL. Với trường hợp cần đổi đường tìm kiếm, nên tìm API/cơ chế SQL parameter hoặc identifier phù hợp với giao thức và kiểm soát quyền, đồng thời kiểm thử hành vi pool kết nối thực tế.

## 8. Connection pooling và rò rỉ ngữ cảnh tenant

Ứng dụng web thường tái sử dụng kết nối database qua pool. Nếu request A thiết lập `search_path` hoặc một biến session rồi trả kết nối về pool mà không reset, request B có thể vô tình thực thi trên **schema của A**. Rủi ro này tồn tại ngay cả khi tên schema được quote và người dùng không chèn được ký tự SQL.

```mermaid
sequenceDiagram
    participant A as Request tenant A
    participant P as Connection pool
    participant DB as PostgreSQL
    participant B as Request tenant B
    A->>P: Mượn connection #7
    A->>DB: Đặt search_path theo tenant A
    A->>P: Trả connection chưa reset
    B->>P: Mượn connection #7
    B->>DB: Query bảng orders không qualified
    DB-->>B: Nguy cơ đọc nhầm schema tenant A
```

Thực hành khuyến nghị:

1. Tốt nhất, đưa schema vào **fully qualified identifier của mỗi câu truy vấn** và hạn chế tối đa state phụ thuộc request trong session.
2. Nếu cần cấu hình theo transaction, dùng lệnh và API tương ứng để thiết lập trong phạm vi transaction, quản lý `commit`/`rollback` nhất quán, kiểm tra behavior khi exception và khi pool trả kết nối.
3. Không dựa vào cơ chế reset mặc định mà chưa kiểm thử phiên bản pool/driver đang dùng; bảo đảm cả `search_path`, temporary table, role hoặc biến session nhạy cảm đều không rò rỉ.
4. Tại background job và hệ thống bất đồng bộ, truyền **tenant context đã xác minh** một cách tường minh; không dựa vào global mutable variable hay thread-local bị dùng sai.
5. Thực hiện test xen kẽ tenant A/B trên cùng pool, kể cả khi request bị lỗi hoặc transaction rollback.

Với PostgreSQL, `SET LOCAL` trong transaction có phạm vi khác với `SET` ở mức session. Tuy nhiên, việc chọn cơ chế nào phải dựa trên hạ tầng/driver cụ thể; dùng fully qualified names thường đơn giản hơn để giữ ranh giới truy vấn rõ ràng.

## 9. Database privileges: lớp bảo vệ ngoài ứng dụng

Schema là không gian tên, **không tự động là ranh giới phân quyền tuyệt đối**. Quyền truy cập phải được cấu hình cho vai trò database.

Trong PostgreSQL, `USAGE` trên một schema cho phép role phân giải tên object trong schema, nhưng để đọc bảng còn cần quyền như `SELECT` trên bảng đó. `CREATE` trên schema cho phép tạo object trong schema và phải được giới hạn chặt.

| Quyền/thiết lập | Rủi ro khi cấp quá rộng | Hướng phòng vệ |
| --- | --- | --- |
| `USAGE` trên schema | Có thể phân giải tên object, kết hợp quyền bảng không mong muốn | Chỉ cấp cho runtime role cần truy cập |
| `SELECT/INSERT/UPDATE/DELETE` trên bảng | Truy cập/sửa dữ liệu của tenant khác khi app có lỗi | Quyền tối thiểu; cân nhắc role riêng theo tenant hoặc tier |
| `CREATE` trên schema | Tạo object shadowing/khác ý định | Chỉ cấp cho provisioning/migration role tin cậy |
| Quyền DDL/owner/superuser | Thay schema, policy, object tùy ý | Không dùng role quản trị trong xử lý API thường |
| `search_path` có schema không đáng tin | Object không qualified bị resolve sai | Fully qualified names và kiểm soát CREATE |

Một runtime role chung được cấp quyền đọc tất cả schema có thể vẫn phục vụ hệ thống nhưng làm tăng **blast radius** nếu ứng dụng bị lỗi logic hoặc bị chiếm quyền. Đối với hệ thống cần cách ly mạnh, có thể dùng role/credential theo tenant, database riêng hoặc hạ tầng cô lập khác. Kiến trúc schema-per-tenant chỉ là **một lựa chọn thiết kế**, không thay thế phân quyền và chính sách bảo vệ dữ liệu.

**Row-level security (RLS)** áp dụng chính sách cấp hàng trong bảng và có thể hữu ích khi nhiều tenant dùng chung bảng; nó không tự giải quyết việc caller được truy cập **schema nào** trong mô hình schema-per-tenant. Hai chiến lược có phạm vi khác nhau.

## 10. Migration và DDL động an toàn

Đổi cấu trúc bảng cho nhiều schema đòi hỏi quản lý phiên bản. Một lỗi phổ biến là dựng `ALTER TABLE` hay `CREATE INDEX` bằng cách ghép `schema_name` từ một file hoặc bảng cấu hình không được kiểm soát.

Nguyên tắc:

1. Chạy migration bằng một **role chuyên dụng** có quyền cần thiết, tách với tài khoản runtime xử lý HTTP.
2. Danh sách tenant và schema đến từ registry đã xác minh, không từ query string tùy ý.
3. Dựng identifier bằng builder của driver, còn giá trị cấu hình được bind khi SQL cho phép. Không tự quote tên chứa dấu chấm.
4. Ghi version migration và kết quả từng tenant; tổ chức retry, lock và rollback phù hợp để không để các tenant ở trạng thái khó kiểm soát.
5. Kiểm soát quyền DDL của extension, function, trigger và default privileges; đánh giá tác động khi ứng dụng phải hỗ trợ đồng thời nhiều phiên bản schema.

Ví dụ minh họa một câu DDL an toàn về **cú pháp tên đối tượng**:

```python
from psycopg import sql

def add_order_source_column(cur, trusted_schema: str):
    statement = sql.SQL(
        "ALTER TABLE {} ADD COLUMN source TEXT"
    ).format(sql.Identifier(trusted_schema, "orders"))
    cur.execute(statement)
```

Hàm này **không** nên nhận `trusted_schema` trực tiếp từ request công khai. Nó phải được gọi từ migration job được cấp quyền sau khi chọn tenant và version phù hợp. `Identifier` ngăn tên schema làm biến dạng câu SQL, nhưng không ngăn migration chạy nhầm một schema hợp lệ khác nếu registry hoặc authorization sai.

### Quyền của SECURITY DEFINER và function

Với PostgreSQL, function `SECURITY DEFINER` chạy trong ngữ cảnh quyền của chủ sở hữu function. Khi function tham chiếu object không qualified hoặc sử dụng dynamic SQL, `search_path` không đáng tin có thể làm thay đổi object được gọi. Khi phát triển function có đặc quyền, cần dùng schema qualification, đặt search path an toàn theo khuyến nghị của PostgreSQL, hạn chế quyền thực thi và parameterize SQL động. Không coi việc gọi function thông qua parameterized query là đủ nếu bên trong function có ghép SQL.

## 11. Dynamic schema trong ORM và query builder

ORM có thể cung cấp các API biểu diễn schema/table bằng metadata thay vì tự ghép string. Ví dụ, một query builder thường hỗ trợ thuộc tính `schema` hoặc namespace và tự quote identifier khi sinh SQL.

```text
Pseudocode:
    approvedSchema = tenantRegistry.lookup(authorizedTenantId)
    table = QueryBuilder.table("orders", schema=approvedSchema)
    query = table.select("id", "total_cents")
                 .where("status", "=", validatedStatus)
    db.execute(query)
```

Mã trên chỉ mô tả ý tưởng; tên phương thức thay đổi theo ORM. Đừng mặc định ORM tự phân quyền tenant hoặc mọi API hỗ trợ parameterization giống nhau. Cần kiểm tra:

- API `schema`/table-name có **quote identifier** thật sự hay nối chuỗi thô.
- Những API `raw`, `literal`, native SQL hoặc expression fragment có nhận chuỗi từ request hay không.
- Cách ORM cache mapping/model hoặc prepared plan có thể lẫn schema giữa các tenant nếu cache key thiếu tenant.
- Session/connection pool của ORM có giữ `search_path` hoặc role tenant giữa các request hay không.
- Migration tool có áp dụng đúng schema mapping và danh sách tenant đã cấp phát hay không.

Một số framework hỗ trợ `schema_translate_map` hoặc cơ chế tương đương. Đây là tiện ích để chuyển namespace khi sinh SQL, **không phải giấy chứng nhận bảo mật**: vẫn phải bảo vệ nguồn schema, quyền của tài khoản database và vòng đời session.

## 12. Rủi ro khác: tên hợp lệ nhưng quyết định sai

Không phải mọi lỗ hổng trong dynamic schema đều do ký tự injection. Các trường hợp phổ biến gồm:

- **Cross-tenant access:** người dùng tenant A gửi `tenantId` của B; nếu server chỉ kiểm tra schema tồn tại thì có thể đọc dữ liệu B.
- **Registry poisoning:** một tác vụ quản trị hoặc import cho phép sửa `schema_name` của tenant; câu query dùng identifier quoting hoàn toàn đúng nhưng trỏ sai dữ liệu.
- **Search-path confusion:** truy vấn không qualified lấy bảng khác sau khi session đã thay đường tìm kiếm.
- **Connection reuse leak:** request mới mượn connection còn role/search_path của request trước.
- **Identifier collision:** cách chuyển đổi tenant ID sang schema name bị cắt, không unique hoặc thay đổi quy tắc chữ hoa/thường, dẫn đến nhiều tenant cùng trỏ một schema.
- **DDL privilege escalation:** endpoint hỗ trợ tùy biến schema nhưng chạy bằng database owner/superuser.
- **Dynamic query structure:** ứng dụng đã quote schema nhưng vẫn ghép `sortBy`, `filter` hay tên cột động trực tiếp từ input.
- **Second-order injection:** một schema name hoặc SQL fragment được lưu trong registry bằng truy vấn an toàn, nhưng được job khác ghép vào SQL text khi sử dụng lại.

Cần phân biệt rõ từng loại: **identifier quoting** bảo vệ cú pháp; **registry integrity và authorization** bảo vệ đối tượng được chọn; **DB permissions và connection lifecycle** bảo vệ phạm vi thực thi; **parameter binding** bảo vệ các giá trị.

## 13. Checklist thiết kế API có schema động

| Câu hỏi review | Cách làm cần đạt |
| --- | --- |
| Client có gửi schema name trực tiếp không? | Không làm nguồn có thẩm quyền; dùng tenant ID và lookup registry sau authorization |
| Quyền tenant được kiểm tra ở đâu? | Mỗi thao tác kiểm tra membership/role đối với tenant đã chọn |
| Schema name được sinh ra thế nào? | Do provisioning có quyền, có unique, naming policy và mapping toàn vẹn |
| Identifier đi vào SQL bằng cách nào? | API `Identifier`/SQL builder đúng dialect, quote từng thành phần |
| Value như order ID/status được xử lý thế nào? | Schema validation rồi bind bằng placeholder |
| Có `ORDER BY`, tên cột/table động khác không? | Enum/allowlist và mảnh SQL hằng của server |
| Có dựa vào `search_path` không? | Ưu tiên qualified names; nếu có thì quản lý scope/reset/pool |
| Database role có những quyền gì? | Quyền tối thiểu; DDL tách khỏi runtime |
| Có thể đọc schema tenant khác nếu lỗi app không? | Đánh giá cách ly qua DB role, network, monitoring và test chéo tenant |
| ORM/driver có raw escape hatch không? | Audit, giới hạn sử dụng, kiểm tra quoting/binding thực tế |
| Có truy vấn trong job nền/migration không? | Cùng nguyên tắc quyền, registry và builder như luồng API |
| Lỗi và log có lộ tên schema/SQL/secret không? | Xử lý lỗi nhất quán, log có cấu trúc, che dữ liệu nhạy cảm |

Việc dùng schema-per-tenant đôi khi làm tăng chi phí migration, quản lý connection và object count. Khi chọn kiến trúc, hãy cân nhắc giữa chung bảng kèm `tenant_id`/RLS, schema-per-tenant và database-per-tenant theo yêu cầu phân lập, vận hành và hiệu năng. Không có lựa chọn nào thay thế được kiểm tra quyền ở ứng dụng.

## 14. Kiểm thử bảo mật cho dynamic schema

Các thử nghiệm chỉ thực hiện trong môi trường được phép, với hai tenant mẫu có dữ liệu phân biệt rõ. Cần quan sát **schema/table thực tế được truy vấn**, quyền database và kết quả nghiệp vụ, không chỉ HTTP status.

| Tình huống | Đầu vào/thao tác thử | Kỳ vọng |
| --- | --- | --- |
| Tenant hợp lệ | Principal A yêu cầu tenant A | Chỉ đọc schema A, dữ liệu đúng quyền |
| Truy cập chéo tenant | Principal A yêu cầu tenant B | Từ chối tại authorization, không truy vấn B |
| Header schema giả | `X-Tenant-Schema: tenant_b2` | Không ảnh hưởng schema được chọn |
| Tên schema có ký tự đặc biệt | Registry kiểm thử chứa dấu nháy, dấu chấm hoặc khoảng trắng | Không thoát khỏi identifier; có thể từ chối theo naming policy |
| Dấu chấm trong schema | Registry giả lập tên `tenant.a` | Nếu được chấp nhận, phải coi là **một schema name**, không tự chia làm schema.table |
| Giá trị SQL injection | `status` chứa dấu nháy/toán tử | Vẫn là bound value, không đổi SQL predicate |
| ORDER BY injection | `sortBy` chứa SQL fragment | Bị từ chối nếu ngoài allowlist |
| Schema không tồn tại | Tenant có mapping lỗi hoặc chưa provision | Trả lỗi kiểm soát, không fallback sang `public` hoặc schema khác |
| Tenant bị khóa | Registry `is_active = FALSE` | Không truy cập dù tên schema còn tồn tại |
| Pool tái sử dụng | Truy vấn A rồi B trên cùng connection | B không đọc nhầm dữ liệu A, kể cả sau lỗi/rollback |
| Quyền CREATE sai | Runtime role thử tạo object ngoài nhiệm vụ | Database từ chối; runtime không có quyền DDL |
| Search-path shadowing | Tạo object giả trong schema ít tin cậy ở test DB | Query quan trọng vẫn resolve đúng object |
| Migration nhiều tenant | Cập nhật từng schema theo danh sách cấp quyền | Không nhảy tenant hoặc sửa schema ngoài registry |
| Registry bị thay đổi | Giả lập mapping sai trong môi trường test | Phát hiện sai chính sách/không ghi đè âm thầm |
| ORM session cache | Luân phiên tenant với cùng ORM session/pool | SQL và mapping không giữ nhầm schema |

### Gợi ý kiểm thử tự động

Một test tích hợp có thể thiết lập bảng `orders` cho tenant A và B với dữ liệu nhận diện khác nhau. Đăng nhập bằng principal chỉ thuộc A, gọi API với hai tenant ID và xác minh:

1. Tenant A trả đúng dòng của A.
2. Tenant B bị từ chối, dù `tenantId` có đúng định dạng và B thực sự tồn tại.
3. Nếu thêm `X-Tenant-Schema` do client tự tạo, kết quả không đổi.
4. Nếu query chứa dấu nháy hoặc chuỗi giống SQL ở field dữ liệu, cấu trúc truy vấn vẫn giữ nguyên.
5. Sau request A bị lỗi, request B vẫn dùng schema và quyền đúng khi mượn connection từ pool.

Đối với thử nghiệm ở repository, có thể kiểm tra statement được tạo có qualified identifier đúng, còn `status`, `orderId` được chuyển dưới dạng tham số riêng. Không log thông tin xác thực hoặc dữ liệu cá nhân thật.

## 15. Bài tập tình huống: API báo cáo nhiều tenant

Một endpoint báo cáo nhận:

```http
GET /reports?tenantId=tenant-b&sort=created_at%20DESC HTTP/1.1
Host: api.example.test
X-Database-Schema: tenant_b
```

Code hiện tại:

```python
# KHÔNG AN TOÀN — minh họa các lỗi cần phát hiện.
schema = request.headers["X-Database-Schema"]
sort = request.args["sort"]
sql_text = f"SELECT * FROM {schema}.invoices ORDER BY {sort}"
cur.execute(sql_text)
```

Service dùng một tài khoản database có quyền đọc tất cả schema; trước đó nó cũng gọi `SET search_path` để phục vụ một tính năng khác và trả connection lại pool.

**Câu hỏi:** Hãy nêu các lỗi bảo mật chính và đề xuất thiết kế sửa, gồm cả các ca kiểm thử xác nhận không truy cập chéo tenant.

**Gợi ý đáp án:**

1. `X-Database-Schema` là header client có thể tự đặt; không được lấy làm nguồn schema. Server phải xác thực principal, kiểm tra quyền đối với `tenantId`, rồi tra registry đã được bảo vệ.
2. Tên schema là **identifier**: dựng `"schema"."invoices"` bằng API quote identifier của driver (ví dụ `sql.Identifier(schema_name, "invoices")`), không dùng f-string chứa tên raw.
3. `sort` là một **mảnh cú pháp SQL**: chỉ nhận enum như `newest|oldest`, ánh xạ sang `created_at DESC|ASC` là hằng trong code. Nếu có các giá trị lọc khác, bind bằng placeholder.
4. Runtime role có quyền đọc tất cả tenant làm tăng tác động nếu ứng dụng bị lỗi. Cần đánh giá giới hạn quyền hoặc cách ly DB role/credential theo tenant, tách tài khoản DDL và áp dụng audit.
5. Không dùng `search_path` tồn dư trong connection pool để chọn schema. Ưu tiên qualified names và kiểm thử reset state sau lỗi, rollback, release connection.
6. Từ chối tenant không có quyền, tenant inactive hoặc mapping không tồn tại; không fallback âm thầm sang `public`.
7. Kiểm thử principal A yêu cầu schema B bằng header, query và job nền; thử sort ngoài allowlist, value có ký tự SQL và tái sử dụng connection A/B.

Phác thảo câu truy vấn an toàn:

```python
from psycopg import sql

# schema_name do registry sau authorization trả về.
sort_map = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
}

if sort_key not in sort_map:
    raise ValueError("sort không hợp lệ")

statement = sql.SQL(
    "SELECT id, total_cents FROM {} "
    "WHERE status = %s ORDER BY {} LIMIT %s"
).format(
    sql.Identifier(schema_name, "invoices"),
    sort_map[sort_key]
)
with conn.cursor() as cur:
    cur.execute(statement, (validated_status, 100))
    rows = cur.fetchall()
```

Trong ví dụ, `schema_name` phải đến từ registry có quyền kiểm soát, `sort_key` từ enum đã kiểm tra, `validated_status` là dữ liệu được bind, còn `conn` phải dùng tài khoản database phù hợp. Việc cú pháp SQL không còn bị injection **không tự chứng minh** người dùng được phép xem hóa đơn trong schema đó.

## Ghi nhớ

**Dynamic schema là bài toán chọn một phần cấu trúc SQL tại thời điểm chạy, không chỉ thay đổi một giá trị.** Placeholder dùng cho dữ liệu, còn tên schema/table là identifier phải được dựng bằng API quote identifier đúng dialect. Nguồn schema phải được suy ra sau **authorization** từ registry do hệ thống kiểm soát; không tin header hoặc request do client gửi. Kết hợp **fully qualified names**, kiểm soát `search_path`, quản lý connection pool, quyền database tối thiểu, migration có kiểm soát, validation và kiểm thử chéo tenant để giữ cả **ranh giới cú pháp SQL** lẫn **ranh giới dữ liệu giữa các tenant**.
