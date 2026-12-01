# Connection pool identity: ranh giới danh tính và quyền của kết nối cơ sở dữ liệu

## 1. Connection pool identity là gì?

**Connection pool identity** là vấn đề xác định **danh tính bảo mật, quyền hạn và trạng thái phiên** của một kết nối cơ sở dữ liệu (DB connection) khi kết nối đó được **tái sử dụng** qua nhiều yêu cầu, tài khoản hoặc tenant. Trong hệ thống sử dụng connection pool, việc người dùng đã đăng nhập ứng dụng **không có nghĩa** mỗi truy vấn DB được thực thi bằng đúng tài khoản DB của người dùng ấy.

Ví dụ một API có người dùng A và B:

```text
HTTP request của A ── principal A ──┐
                                    ├── application ── shared pool ── DB login app_runtime
HTTP request của B ── principal B ──┘
```

Thường cả hai request cùng mượn **kết nối vật lý được tạo bằng một service account**, chẳng hạn `app_runtime`. DB chỉ nhìn thấy login `app_runtime` trừ khi ứng dụng dùng cơ chế chuyển ngữ cảnh/role có chủ đích. Nếu ứng dụng đặt biến phiên, đổi role, chọn schema hoặc tắt một policy cho request A rồi **trả kết nối về pool mà không khôi phục trạng thái**, request B có thể sử dụng lại trạng thái của A.

Trong module **Injection Prevention**, danh tính của kết nối liên quan trực tiếp tới **quyền mà một lỗi injection có thể khai thác**. Prepared statements làm dữ liệu không trở thành SQL syntax; **least privilege của DB account** giới hạn tác động nếu vẫn còn lỗi ở một chỗ khác. Tuy nhiên, một pool tái sử dụng không đúng ngữ cảnh có thể tạo **cross-tenant data exposure** ngay cả khi mọi câu truy vấn đã parameterize.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authenticated application principal**, **database login/current role** và **request/transaction-local tenant context**.
2. Giải thích vì sao pooled connections giữ một số **session state** giữa những lần mượn, và rủi ro khi trạng thái ảnh hưởng đến truy vấn hoặc quyền.
3. Thiết kế **least-privilege database identities** tách runtime, migration, read-only, admin và batch jobs.
4. Sử dụng **transaction-scoped context** trong PostgreSQL với giới hạn rõ ràng, kết hợp RLS và object authorization.
5. Biết các điểm cần kiểm tra với **PgBouncer**, MySQL, SQL Server và ORM/driver pools.
6. Viết code an toàn khi **borrow → begin transaction → establish context → query → commit/rollback → release**.
7. Kiểm thử việc trả kết nối không làm rò rỉ tenant/role, kể cả lỗi, timeout, cancel và xử lý đồng thời.
8. Đánh giá **blast radius của SQL injection** theo DB privileges thực, không suy từ role ứng dụng.

## 2. Ba loại identity không được đánh đồng

| Identity/ngữ cảnh | Nguồn tin cậy điển hình | Quyền và trách nhiệm |
| --- | --- | --- |
| **Application principal** | Authentication middleware xác minh session/JWT/mTLS | Người dùng hoặc workload nào đang gọi API; hành động nào được phép |
| **Database login / role** | Credential/TLS identity được dùng để mở physical connection | Những thao tác DB cho phép ở cấp login/role; tài nguyên mà một SQL injection có thể chạm tới |
| **Request/transaction context** | App tạo từ principal đã xác minh, theo đúng lifetime | Tenant ID, actor ID, audit context, RLS/session vars hoặc query scope đang áp dụng |

Ví dụ:

```text
Application principal: user-42 @ tenant-blue, role=editor
Database login:        app_runtime
Current DB role:       app_runtime (nếu không SET ROLE)
Transaction context:  app.tenant_id = tenant-blue
SQL authorization:     quyền thực tế của app_runtime + DB policies
```

**Một giá trị `tenantId` trong request body hoặc HTTP header không tự là identity đáng tin.** Nó chỉ được chấp nhận nếu application đã liên kết nó với principal và xác minh quyền truy cập tenant. Nếu dùng giá trị đó làm context cho RLS mà không xác minh, hệ thống có thể tự trao quyền nhìn dữ liệu tenant khác.

### Các câu hỏi cần trả lời cho mỗi DB connection

1. **Ai đã mở kết nối?** Account, credential, endpoint, TLS policy nào?
2. **Ai đang dùng?** Request/worker/transaction nào mượn connection, có thể chia sẻ đồng thời hay không?
3. **Trạng thái hiện tại là gì?** Role, schema/search path, session settings, transaction, temporary tables, prepared statements, locks.
4. **Khi trả về pool sẽ xảy ra gì?** Commit/rollback, reset, close/discard hay tái sử dụng với state cũ?
5. **Nếu SQL injection xảy ra** ở một câu lệnh, DB thực sự cho phép account làm gì?

Đây là **hai bài toán song song**: bảo vệ identity/tenant context qua vòng đời pool, và giới hạn DB authority của service account.

## 3. Threat model: nguồn → kết nối → truy vấn → dữ liệu

```mermaid
flowchart TD
    U["Client / webhook / queue: untrusted input"] --> A["Authentication + tenant authorization"]
    A --> B["Request context do server xác định"]
    B --> P["Pool: mượn connection bằng service account"]
    P --> T["Begin transaction + context có scope"]
    T --> Q["Parameterized query / ORM"]
    Q --> R["Database privileges + row-level policy"]
    R --> D["Chỉ dữ liệu/side effect có quyền"]
    T --> Z["Commit / rollback đúng nhánh"]
    Z --> L["Release; không để rò session identity"]
    U -.-> X["Không dùng raw tenantId/role làm quyền"]
    P -.-> Y["Không dùng DBA account cho runtime"]
```

### Những đối thủ/nguồn lỗi thường gặp

- Client gửi `tenantId` hoặc `role` giả; ứng dụng dùng giá trị này làm DB context.
- Một endpoint còn lỗi SQL injection; DB account trong pool được cấp `CREATE`/`ALTER`/`DROP` quá rộng.
- Worker của tenant A đặt session variable, request tenant B mượn lại physical connection.
- Exception làm ứng dụng thoát khỏi handler trước `ROLLBACK`, trả kết nối với transaction chưa được dọn.
- Framework hoặc pooler tái sử dụng connection khác sau mỗi statement, trong khi code giả định context session còn tồn tại.
- Một migration/admin job và runtime API chia sẻ chung credentials hoặc pool, khiến request bình thường có quyền quá mức.
- Connection failover/reconnect tạo session mới nhưng application tưởng state cũ vẫn còn.

### Bằng chứng cần có trước khi gọi là lỗ hổng

Một connection có cùng username DB qua nhiều request là **thiết kế phổ biến**, không tự là lỗ hổng. Lỗ hổng xuất hiện khi account có **quyền vượt nhu cầu**, request không được ủy quyền vẫn thấy/sửa dữ liệu, hoặc session/role/tenant state bị dùng nhầm. Cần kiểm tra **DB state và quyền thực tế**, không kết luận chỉ từ tên tài khoản.

## 4. Connection pool hoạt động ra sao và tại sao identity bị giữ lại?

Kết nối vật lý tới DB tốn chi phí mạng, TLS, xác thực và bộ nhớ/worker ở database. **Connection pool** giữ một tập kết nối để mượn lại, giảm chi phí tạo mới.

```text
Request 1  → borrow conn#7 → SQL → release conn#7
Request 2  → borrow conn#3 → SQL → release conn#3
Request 3  → borrow conn#7 → SQL → release conn#7
```

**Release** thường chỉ đưa logical connection trở lại pool; **không nhất thiết đóng TCP connection hoặc DB session**. Một số thông tin thuộc DB session có thể còn tồn tại tùy driver/pool và thao tác đã thực hiện.

| Trạng thái có thể tồn tại | Ý nghĩa | Rủi ro nếu tái sử dụng sai |
| --- | --- | --- |
| Current role/authorization context | Vai trò SQL hiện hành | Request sau có quyền sai |
| Session variables/custom settings | Tenant, actor, application tag | RLS hoặc audit dùng nhầm danh tính |
| Search path/current schema | Tên object không fully qualified được resolve thế nào | Truy vấn bảng/function không mong đợi |
| Session-level temporary tables | Dữ liệu/đối tượng tạm của session | Trộn dữ liệu hoặc tài nguyên |
| Session advisory locks | Khóa tồn tại ngoài transaction khi không release | Deadlock hoặc nghẽn tài nguyên |
| Prepared statements và server-side handles | Statement state trong session | Lỗi khi pooler chuyển connection; chính sách cần kiểm tra |
| Transaction còn mở | Snapshot, locks, transaction-local context | Request sau bị ảnh hưởng, connection bị giữ |
| Session-level isolation/read-only settings | Cách đọc/ghi và mức cô lập | Kết quả hoặc quyền thao tác khác dự kiến |

**Không được giả định mọi pool luôn reset đầy đủ tất cả state** hoặc mọi DB có cùng reset semantics. Driver/pool thường dọn các thuộc tính JDBC/connection phổ biến, nhưng session variables, user-defined state, temporary objects và custom role changes phải được kiểm tra ở chính runtime đang dùng.

## 5. Session scope, transaction scope và statement scope

Một giá trị “dùng cho request A” có lifetime khác với connection vật lý:

```text
DB session:       [────────────── connection #7 ───────────────]
Transaction A:    [ BEGIN ... COMMIT ]
Transaction B:                         [ BEGIN ... ROLLBACK ]
Request A:        [────── A ──────]
Request B:                            [──── B ────]
```

Nếu `SET` thay đổi **session state** cho connection #7, request B có thể kế thừa nếu session không được reset. Nếu context chỉ được đặt ở **transaction scope** rồi transaction kết thúc đúng, nó thường không tồn tại cho transaction tiếp theo.

| Scope | Ví dụ PostgreSQL | Lưu ý |
| --- | --- | --- |
| Statement | Tham số query `WHERE tenant_id = $1` | Rõ ràng mỗi câu lệnh, nhưng phải áp nhất quán trên mọi query |
| Transaction | `SET LOCAL` hoặc `set_config(name, value, true)` trong transaction | Cần bảo đảm query cùng transaction/connection và luôn kết thúc |
| Session | `SET app.tenant_id = ...` / `SET ROLE ...` | Có thể tồn tại qua requests; cần reset/discard có kiểm chứng |
| Pool/process | DSN credentials, pool factory, default role | Phải tách workloads có trust boundary khác nhau |

**Chọn transaction-scoped context** khi cần gửi tenant/actor tới RLS/audit trong nhiều câu truy vấn của một business transaction, và DB/driver/pooler hỗ trợ. Không dùng `SET LOCAL` như “cờ toàn request” khi request có nhiều transaction hoặc những lệnh chạy ngoài transaction.

## 6. Sai lầm điển hình: SET session variable rồi trả kết nối

Một API đa tenant dùng PostgreSQL Row Level Security (RLS) với biến phiên `app.tenant_id`. Code không an toàn về lifetime có thể:

```sql
-- Chỉ minh họa anti-pattern, không chạy trong shared pool:
SET app.tenant_id = 'tenant-a';
SELECT id, total_amount FROM orders;
-- Không RESET và connection được trả về pool.
```

Khi tenant B mượn lại physical connection này, nếu RLS phụ thuộc vào `current_setting('app.tenant_id', true)` và app **quên set context** cho một nhánh, DB có thể dùng **tenant-a**.

### Tại sao chỉ “luôn SET trước query” chưa đủ?

- Một code path mới hoặc raw query quên thiết lập context.
- Exception/cancellation xảy ra sau `SET` nhưng trước `RESET`.
- Context được thiết lập trên connection A, truy vấn ORM lại chạy trên connection B.
- Pooler chuyển session/backend ở giữa những statements.
- Một nested service gọi DB ngoài transaction và nhận connection khác.

**Cách mạnh hơn:** transaction-scoped context với lifecycle bắt buộc, guard khi context thiếu, và business/object authorization độc lập. RLS không thay việc xác minh caller được quyền dùng tenant từ authentication context.

## 7. Least privilege: account mở connection quan trọng tới mức nào?

Một SQL injection trong query cho phép attacker điều khiển SQL syntax **nếu sink không parameterize đúng**; những hành động có thể thực hiện thường bị giới hạn bởi **DB account đang chạy query** và chính sách DB áp dụng. Nếu web API đăng nhập bằng superuser/DB owner hoặc account có quyền DDL rộng, tác động tiềm năng lớn hơn nhiều.

### Phân nhóm account theo chức năng

| Identity | Quyền cần thiết | Những quyền nên tránh |
| --- | --- | --- |
| `api_runtime` | Chỉ `SELECT/INSERT/UPDATE/DELETE` cần thiết trên schema/objects cụ thể | Superuser, schema owner, `CREATE ROLE`, `ALTER`/`DROP` không cần thiết |
| `report_reader` | Read-only trên view/tables đã được duyệt | Writes, quyền đọc PII ngoài phạm vi |
| `worker_runtime` | Những thao tác batch cụ thể, có quota | Truy cập schema/system catalog nhạy cảm quá mức |
| `migration_runner` | DDL có kiểm soát trong deployment | Không dùng làm runtime connection |
| `db_admin` / break-glass | Quản trị có phê duyệt, audit và thời gian hạn chế | Không lưu credential ở web application |
| `tenant_admin` trong app | Quyền nghiệp vụ được backend xác minh | Không suy rằng app role này là DB superuser |

**Nguyên tắc:** mỗi service chỉ có quyền DB tối thiểu để hoàn thành nhiệm vụ, và runtime/migration credentials cần tách biệt. Một service có nhiều thao tác rất khác nhau có thể dùng **nhiều pool với credentials khác nhau**, nhưng không dùng việc chọn pool theo raw client parameter để “cấp quyền”.

### Quyền column, function, schema và extension cũng quan trọng

Không chỉ quan tâm quyền trên bảng: stored procedures/functions, `EXECUTE` privileges, views, schema creation, ownership, extensions, foreign data wrappers và DB-specific file/network access có thể mở rộng tác động. Role runtime nên được kiểm tra cả **quyền gián tiếp** và default privileges của schema.

**Cẩn trọng với SECURITY DEFINER / definer rights**: routine chạy bằng quyền của owner/definer có thể khuếch đại một SQL injection nếu nhận dynamic SQL không parameterize hoặc không giới hạn input. Kiểm tra riêng search path và privileges của functions loại này.

## 8. PostgreSQL: kiểm tra database login, current role và session context

PostgreSQL phân biệt nhiều khái niệm identity. Một query kiểm tra tại một connection:

```sql
SELECT
    session_user AS login_identity,
    current_user AS effective_role,
    current_role AS current_role_name,
    current_database() AS database_name,
    current_schema() AS schema_name;
```

Trong tình huống thông thường, `session_user` là identity được dùng khi thiết lập session; `current_user` là role hiệu lực cho kiểm tra quyền, có thể thay đổi theo `SET ROLE` hoặc ngữ cảnh của routine. `current_role` đồng nghĩa với `current_user` trong PostgreSQL. **Không suy app principal từ `current_user`** nếu tất cả API requests dùng cùng DB account.

### Một vài trạng thái cần quan sát

```sql
SHOW search_path;
SHOW transaction_isolation;
SHOW default_transaction_read_only;
SELECT current_setting('app.tenant_id', true) AS tenant_context;
```

`current_setting(name, true)` cho phép kiểm tra một setting tùy chỉnh mà không luôn ném lỗi nếu setting chưa được thiết lập. Với custom GUC, một số tình huống reset có thể trả chuỗi rỗng; vì vậy policy **không nên xem chuỗi rỗng là tenant hợp lệ**.

### SET ROLE cần quyền và vòng đời riêng

```sql
-- Ví dụ minh họa về role chuyển trong một phiên được phép.
SET ROLE reporting_reader;
SELECT current_user;
RESET ROLE;
```

Thành công của `SET ROLE` phụ thuộc membership/privileges và phiên bản PostgreSQL. Trên một pooled connection, nếu ứng dụng dùng `SET ROLE` ở scope phiên mà không reset, request sau có thể chạy dưới role khác. **Không coi “user đăng xuất app” là tương đương `RESET ROLE`**.

Hạn chế thay role linh hoạt theo input client. Một pattern dễ review hơn là **pool riêng cho workload**: API runtime chỉ dùng role cần thiết, reporting job dùng read-only role riêng, migration có credentials khác và không chia sẻ runtime pool.

## 9. PostgreSQL Row Level Security (RLS) và tenant context

**Row Level Security** cho phép PostgreSQL giới hạn rows mà role được xem hoặc sửa bằng các policies `USING` và `WITH CHECK`. Trong ứng dụng nhiều tenant, RLS thường là một lớp **defense in depth** bổ sung cho authorization tại application.

### Ví dụ schema khái niệm

```sql
-- Triển khai DDL bằng migration/owner role riêng,
-- KHÔNG bằng tài khoản runtime API.
CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE app.orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents >= 0)
);

ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_orders_policy ON app.orders
    FOR ALL
    TO app_runtime
    USING (
        tenant_id =
        NULLIF(current_setting('app.tenant_id', true), '')::uuid
    )
    WITH CHECK (
        tenant_id =
        NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

GRANT USAGE ON SCHEMA app TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON app.orders TO app_runtime;
```

**Giả định của ví dụ:** role `app_runtime` đã được tạo bởi quá trình quản trị và **không phải** table owner, superuser hoặc role có `BYPASSRLS`; schema/table thuộc trusted owner khác. `FORCE ROW LEVEL SECURITY` khiến owner thông thường cũng chịu RLS trên bảng khi phù hợp, nhưng không vô hiệu đặc quyền superuser/`BYPASSRLS`. SQL này chỉ là minh họa policy, không thay việc kiểm tra quyền column-level, trigger/function behavior và quyền trên các objects liên quan.

### Khi tenant context thiếu

Nếu `app.tenant_id` chưa được thiết lập hoặc là chuỗi rỗng, vế so sánh thường trả kết quả không true, nên không có row hợp lệ được phép theo policy. Với context có nội dung không phải UUID, việc ép kiểu có thể gây lỗi; **không được có fallback sang query không chịu RLS**. Thiết kế fail-closed cần được kiểm thử với cả missing/empty/malformed context.

### USING và WITH CHECK có vai trò khác nhau

| Mệnh đề | Phạm vi ý nghĩa |
| --- | --- |
| `USING` | Những rows hiện hữu mà operation được xem hoặc nhắm tới theo policy |
| `WITH CHECK` | Những row values mới được phép sau `INSERT` hoặc `UPDATE` |

Nếu chỉ giới hạn rows được đọc mà không xét row values **sau khi cập nhật**, application có thể không bảo vệ đúng thao tác chuyển tenant/owner. Trong PostgreSQL, policy syntax và cách mặc định `WITH CHECK` cho từng loại policy có quy tắc riêng; viết rõ và test cả `INSERT`/`UPDATE` để tránh hiểu nhầm.

### RLS không thay authentication và tenant authorization

Một API nhận:

```json
{"tenantId": "tenant-b"}
```

rồi đưa nguyên giá trị đó vào `app.tenant_id` có thể mở dữ liệu tenant B nếu không kiểm tra quyền. DB không tự biết người dùng HTTP là ai khi tất cả SQL dùng `app_runtime`. **Context phải xuất phát từ authenticated principal và policy tenant membership do backend xác minh**, không từ request body/path mà không kiểm soát.

## 10. Giới hạn quan trọng: custom PostgreSQL GUC không phải danh tính chống giả mạo

Một setting như `app.tenant_id` rất hữu ích để truyền **ngữ cảnh đã được ứng dụng quyết định** sang RLS. Nhưng custom application setting **không tự là bằng chứng không thể giả mạo ở cấp DB**.

Nếu ứng dụng còn một SQL injection cho phép thực thi SQL tùy ý dưới `app_runtime`, attacker có thể tìm cách **thay đổi GUC trong chính transaction/session**, tùy quyền và hình thức injection. Điều đó có thể làm mất bảo đảm mà một policy chỉ dựa vào GUC được tin cậy đang cung cấp.

### Phân tầng phòng vệ

1. **Chặn SQL injection tại sink:** parameterized statements, query builders có cấu trúc và allowlist SQL identifiers.
2. **Xác minh app tenant context:** tenant lấy từ principal/authorization, không từ JSON tùy ý.
3. **RLS theo transaction:** giảm thiệt hại từ query vô tình thiếu `tenant_id`.
4. **DB runtime role tối thiểu:** không phải owner/superuser, không có `BYPASSRLS` và DDL privileges.
5. **Khi cần DB-side identity mạnh hơn:** cân nhắc database roles/credentials theo principal hoặc một trusted DB-side mechanism thực sự xác thực identity; đánh giá cách nó tương tác với pooling, proxy và khả năng giả mạo.
6. **Kiểm thử giả định:** nếu một arbitrary SQL statement chạy bằng `app_runtime`, có thể đổi `app.tenant_id` không? Nếu có, ghi rõ đây không phải security boundary chống SQLi tùy ý.

**Phân biệt rõ:** RLS dựa vào custom GUC là lớp mạnh để chống lỗi **quên tenant predicate trong SQL do ứng dụng tạo** khi context được đặt đúng; nó **không bảo đảm** một kẻ đã chiếm khả năng chạy SQL tùy ý bằng cùng DB role không đổi được setting đó.

### Không bịa “tenant context có chữ ký” rồi tin là an toàn

Nếu thiết kế muốn đưa một token đã ký vào DB để xác minh, phải xem DB function thực hiện kiểm tra chữ ký ở đâu, ai giữ khóa, function có `SECURITY DEFINER` không, policy có thể bị bypass bằng SQL khác không và quản lý replay/expiration thế nào. Không thêm một biến `app.is_admin=true` chỉ vì nó mang tên “security context”.

## 11. Transaction-local context với SET LOCAL và set_config

PostgreSQL hỗ trợ thay đổi setting ở scope của **transaction hiện hành** bằng `SET LOCAL` hoặc `set_config(name, value, true)`.

```sql
BEGIN;
SELECT set_config(
    'app.tenant_id',
    '11111111-1111-4111-8111-111111111111',
    true
);

SELECT id, amount_cents FROM app.orders ORDER BY id;
COMMIT;
```

Đối số thứ ba `true` của `set_config` có nghĩa hiệu lực **local ở transaction hiện tại**. Khi transaction kết thúc đúng, setting local không nên lan sang transaction của request sau.

### Vì sao dùng `set_config`?

Tên setting là literal do code sở hữu, còn tenant ID được truyền **qua parameter**:

```sql
SELECT set_config('app.tenant_id', $1, true);
```

Đây là cách dễ parameterize **giá trị tenant** hơn ghép string vào câu `SET LOCAL app.tenant_id = '...'`. Đừng nối raw tenant ID vào SQL source, dù giá trị trông giống UUID.

### Những điều phải đúng trong code

- `BEGIN` thực sự bắt đầu transaction trên **chính connection** sẽ dùng để query.
- `set_config(..., true)` chạy **trong** transaction và trước những queries cần policy.
- Mọi query có liên quan dùng **cùng transaction handle**, không qua lệnh query trên pool toàn cục.
- Mọi nhánh thành công/lỗi/cancel đều **COMMIT hoặc ROLLBACK** trước khi release.
- Khi mất kết nối/rollback thất bại, **không tái sử dụng** connection còn trạng thái không rõ.
- Nếu request có nhiều transactions, phải đặt context **cho từng transaction**.

Một `SET LOCAL` chạy ngoài transaction do application chủ động kiểm soát **không phải** biện pháp tạo request-scoped identity tin cậy. Với autocommit hay transaction pooling, cần hiểu lifecycle cụ thể.

## 12. Node.js với pg Pool: một client, một transaction, một context

Ví dụ dùng package `pg` (node-postgres). Hàm nhận `principal` **đã xác thực**, chứa tenant ID đã được service kiểm tra quyền. Không gọi với `tenantId` tùy ý từ request body.

```js
import { Pool } from "pg";

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  max: 10,
});

async function loadTenantOrder(principal, orderId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("AUTH_REQUIRED");
  }
  // validateUuid/isAuthorizedTenant là code application được kiểm thử.
  if (!validateUuid(principal.tenantId) ||
      !validateUuid(orderId) ||
      !isAuthorizedTenant(principal, principal.tenantId)) {
    throw new Error("INVALID_OR_UNAUTHORIZED_CONTEXT");
  }

  const client = await pool.connect();
  let txStarted = false;
  let releaseAsBroken = false;
  try {
    await client.query("BEGIN");
    txStarted = true;

    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)",
      [principal.tenantId]
    );

    const result = await client.query(
      "SELECT id, tenant_id, amount_cents " +
      "FROM app.orders WHERE id = $1 AND tenant_id = $2",
      [orderId, principal.tenantId]
    );

    await client.query("COMMIT");
    txStarted = false;
    return result.rows;
  } catch (error) {
    if (txStarted) {
      try {
        await client.query("ROLLBACK");
        txStarted = false;
      } catch {
        releaseAsBroken = true;
      }
    }
    throw error;
  } finally {
    // pg Pool có thể loại bỏ connection khi nhận Error khi release.
    client.release(releaseAsBroken
      ? new Error("ROLLBACK_FAILED")
      : undefined);
  }
}
```

**Ý nghĩa của ví dụ:** `client.query` được dùng từ `BEGIN` tới `COMMIT`/`ROLLBACK`. Một lỗi rất thường gặp là gọi `pool.query(...)` trong đoạn transaction, vì pool có thể lấy **connection khác**, không có cùng tenant context.

Đây là code minh họa; `validateUuid` và `isAuthorizedTenant` cần được thực thi bằng validation/authorization thật. Trong production còn có error mapping, deadline, logging, transaction isolation và DB availability policy. Nếu `BEGIN` tự thất bại do kết nối hỏng, driver/pool phải được giám sát và loại bỏ connection lỗi; không dựa vào ví dụ để thay tài liệu driver.

### Anti-pattern: BEGIN trên client, SELECT trên pool

```js
const client = await pool.connect();
await client.query("BEGIN");
await client.query(
  "SELECT set_config('app.tenant_id', $1, true)",
  [trustedTenantId]
);

// Sai: có thể chạy trên physical connection khác.
const result = await pool.query("SELECT * FROM app.orders");
```

Khi review, tìm **đối tượng connection/transaction** được truyền qua service/repository, không chỉ tìm câu `BEGIN` xuất hiện trong code. Tránh sử dụng một transaction context toàn cục có thể bị ghi đè giữa các requests đồng thời.

## 13. Java/Spring + HikariCP: transaction-bound JDBC connection

Trong nhiều Spring Boot services, HikariCP quản lý physical connections, còn `@Transactional` và transaction manager điều phối một transaction được gắn vào execution context. Nếu dùng đúng **một DataSource và transaction manager**, `JdbcTemplate` thường tham gia connection đã được bind cho transaction hiện hành.

### Ví dụ Spring service

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {
    private final JdbcTemplate jdbc;
    private final TenantAccessPolicy tenantPolicy;

    public OrderQueryService(JdbcTemplate jdbc, TenantAccessPolicy tenantPolicy) {
        this.jdbc = jdbc;
        this.tenantPolicy = tenantPolicy;
    }

    @Transactional(readOnly = true)
    public List<OrderView> loadOrders(AppPrincipal principal, UUID tenantId) {
        // Policy cần dựa trên principal được xác thực.
        tenantPolicy.requireMembership(principal, tenantId);

        // Query chạy trong transaction trên connection do Spring quản lý.
        jdbc.queryForObject(
            "SELECT set_config('app.tenant_id', ?, true)",
            String.class,
            tenantId.toString()
        );

        return jdbc.query(
            "SELECT id, amount_cents " +
            "FROM app.orders WHERE tenant_id = ? ORDER BY id",
            (rs, rowNumber) -> new OrderView(
                rs.getObject("id", UUID.class),
                rs.getLong("amount_cents")
            ),
            tenantId
        );
    }
}
```

`AppPrincipal`, `TenantAccessPolicy` và `OrderView` là classes của ứng dụng; ví dụ minh họa cách **kết hợp authentication/authorization, Spring transaction và JDBC parameter binding**. `tenantPolicy.requireMembership` phải có cách xác minh quyền không phụ thuộc sai vào một RLS context chưa được đặt; trong một hệ thống thật, thiết kế transaction/data access của policy cũng cần được review.

### Những bẫy của `@Transactional`

- **Self-invocation/proxy:** nếu một method của cùng object tự gọi method `@Transactional` theo cơ chế proxy thông thường, transaction annotation có thể không có hiệu lực như kỳ vọng.
- **Multiple DataSources:** một repository dùng DataSource khác có thể không tham gia transaction/connection đã đặt context.
- **Async/reactive:** context gắn thread không tự động truyền đúng sang mọi async execution path; reactive transaction management có cơ chế riêng.
- **Exception:** rollback rules của Spring phụ thuộc loại exception và cấu hình; nếu service nuốt lỗi và vẫn commit, transaction-local context được dọn nhưng business side effects có thể sai.
- **Outer transaction:** một method chạy bên trong transaction khác có thể đã query trước khi tenant context được đặt; đặt context **trước mọi query bảo vệ bằng RLS**.
- **Read-only flag:** `@Transactional(readOnly=true)` không phải authorization và không bảo đảm mọi database operation bị chặn nếu cấu hình driver/DB không thực thi như kỳ vọng.

### HikariCP reset không phải policy bảo mật tenant

Connection pool có thể reset một số connection properties khi trả connection về pool, như autocommit/read-only/isolation tùy implementation. Nhưng **đừng giả định HikariCP tự RESET mọi custom PostgreSQL GUC hoặc role** mà code đã đặt qua raw SQL. Thiết kế session state phải có **lifetime rõ** (transaction-local) và integration test dưới cấu hình thực.

## 14. Python/psycopg 3: transaction context với pool

Thư viện `psycopg_pool` đi cùng hệ sinh thái psycopg 3 có thể quản lý connections. Ví dụ minh họa sử dụng một connection và transaction context:

```python
import os
from uuid import UUID
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=os.environ["DATABASE_URL"],
    min_size=1,
    max_size=10,
)

def load_order(principal, order_id: str):
    # validate_access là policy server, không lấy tenant trực tiếp từ JSON.
    tenant_id = UUID(str(principal.tenant_id))
    order_uuid = UUID(order_id)
    validate_access(principal, tenant_id, "orders:read")

    with pool.connection() as conn:
        with conn.transaction():
            conn.execute(
                "SELECT set_config('app.tenant_id', %s, true)",
                (str(tenant_id),),
            )
            cursor = conn.execute(
                "SELECT id, amount_cents FROM app.orders "
                "WHERE id = %s AND tenant_id = %s",
                (order_uuid, tenant_id),
            )
            return cursor.fetchall()
```

`validate_access` là hàm authorization phải do ứng dụng định nghĩa. `conn.transaction()` đảm bảo commit/rollback cho block theo behavior thư viện, còn `pool.connection()` quản lý borrow/return. Code và contract thực cần được kiểm tra theo version psycopg 3/psycopg_pool hiện dùng.

### Những điều không được quên

- Context phải được set **trước query nhạy cảm** ở transaction.
- Không gọi `pool.connection()` lần thứ hai từ helper để chạy một query cần cùng RLS context.
- Nếu một request chứa hai transactions, context phải được đặt **cả hai lần**.
- Không dùng `SET app.tenant_id` scope session như một thay thế “nhanh hơn”.
- Khi transaction bị cancel hoặc connection lỗi, tránh retry bằng SQL không có context.
- Nếu dùng SQLAlchemy, Django ORM hoặc thư viện khác, phải hiểu **transaction và connection thực** chứ không copy nguyên syntax psycopg vào ORM.

### SQLAlchemy: đừng nhầm Session với một global tenant

`Session` của SQLAlchemy quản lý transaction và DB connection theo một lifecycle; không nên dùng một mutable global Session cho nhiều requests đồng thời. Nếu cần đặt tenant GUC, hãy dùng transaction lifecycle/events được review và query trên đúng connection tham gia transaction, với server-side principal context. Kiểm tra hành vi connection checkout, nested transactions, savepoints và engine pooling trên version thực tế.

## 15. Go database/sql: `*sql.DB` là pool, `*sql.Tx` là transaction

Trong Go, `*sql.DB` đại diện cho **database handle có connection pool**, không phải một physical connection cố định. `db.QueryContext` và `db.ExecContext` có thể dùng những connections khác nhau, nên không bảo đảm state đã set trên một connection.

Khi cần nhiều statements trong **một transaction**, dùng `*sql.Tx`:

```go
package data

import (
    "context"
    "database/sql"
    "errors"
)

type Order struct {
    ID          string
    AmountCents int64
}

func ReadOrder(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    orderID string,
) (Order, error) {
    // Caller đã xác thực principal và kiểm tra tenant membership.
    if !isValidUUID(tenantID) || !isValidUUID(orderID) {
        return Order{}, errors.New("INVALID_CONTEXT")
    }

    tx, err := db.BeginTx(ctx, nil)
    if err != nil {
        return Order{}, err
    }
    defer tx.Rollback() // No-op/error sau Commit thành công.

    if _, err := tx.ExecContext(
        ctx,
        "SELECT set_config('app.tenant_id', $1, true)",
        tenantID,
    ); err != nil {
        return Order{}, err
    }

    var order Order
    err = tx.QueryRowContext(
        ctx,
        "SELECT id, amount_cents FROM app.orders "+
            "WHERE id = $1 AND tenant_id = $2",
        orderID, tenantID,
    ).Scan(&order.ID, &order.AmountCents)
    if err != nil {
        return Order{}, err
    }

    if err := tx.Commit(); err != nil {
        return Order{}, err
    }
    return order, nil
}
```

`isValidUUID` là hàm kiểm tra syntax; **tenant authorization phải đã được thực hiện** bằng principal tại service layer, không chỉ bằng UUID grammar. `defer tx.Rollback()` là pattern dọn transaction của `database/sql`; sau commit, rollback trả lỗi đã hoàn thành và thường có thể bỏ qua, nhưng **không được tự tái sử dụng `tx` sau lỗi**.

### Anti-pattern: SET qua db, query qua db

```go
// Sai: 2 lệnh db.Exec/db.Query có thể chọn 2 physical connections khác nhau.
db.ExecContext(ctx, "SELECT set_config('app.tenant_id', $1, false)", tenantID)
db.QueryContext(ctx, "SELECT * FROM app.orders")
```

Đối số thứ ba `false` của `set_config` còn đặt setting ở **session scope**, làm tăng rủi ro leak nếu connection tái sử dụng. Chọn `*sql.Tx` và `true` trong transaction đã mở, rồi kiểm tra mọi repository methods dùng đúng `tx`.

## 16. PgBouncer: session pooling, transaction pooling và statement pooling

PgBouncer là một pooler/proxy phổ biến giữa PostgreSQL clients và backend DB sessions. Nếu dùng PgBouncer bên cạnh pool trong application, có thể tồn tại **hai tầng pooling**. Chúng không đảm bảo cùng một physical PostgreSQL backend cho mọi lệnh, tùy **pooling mode**.

| Pooling mode | Mức gắn client với server backend | Hệ quả với identity/session state |
| --- | --- | --- |
| **Session pooling** | Backend được gắn trong một client session | Session state có thể còn trong thời gian đó; phải kiểm tra reset/discard khi trả |
| **Transaction pooling** | Backend được gắn trong thời gian transaction | Không dựa vào session state giữa những transactions; transaction-local context phù hợp hơn |
| **Statement pooling** | Backend được gắn ở phạm vi statement | Nhiều-statement transactions không khả dụng theo mode này; không dùng pattern BEGIN + SET LOCAL + SELECT như thể có transaction binding |

### Ví dụ luồng transaction pooling

```text
App connection A ── BEGIN ── set_config(..., true) ── SELECT ── COMMIT
                          ↳ được PgBouncer giữ cùng backend trong transaction

App connection B ── BEGIN ── set_config(..., true) ── SELECT ── COMMIT
                          ↳ có thể dùng lại backend trước, context cũ phải kết thúc
```

Thiết kế **RLS context theo transaction** phù hợp với mô hình transaction pooling nếu toàn bộ lệnh thực sự nằm trong cùng transaction và policy không phụ thuộc session state giữa transactions.

### Không dựa vào session initialization bất chấp pooling mode

Một ứng dụng có thể chạy `SET app.tenant_id = ...` khi connection được tạo. Với PgBouncer transaction pooling, “client connection” không đồng nhất với một PostgreSQL backend session cố định; giá trị session setting không được đảm bảo tồn tại đúng như application nghĩ ở mỗi transaction.

### Prepared statements và các tính năng gắn session

Server-side prepared statements, cursors, temporary tables, advisory locks và các tính năng phụ thuộc session có hỗ trợ/hạn chế khác nhau theo PgBouncer version/config. **Không tuyên bố transaction pooling luôn cấm mọi prepared statement** hoặc luôn hỗ trợ chúng theo một cách cố định; cần kiểm tra version, `max_prepared_statements` nếu có và driver behavior.

### Kiểm tra topology thực tế

Khi chuyển từ direct PostgreSQL sang PgBouncer, chạy lại integration tests cho:

- Connection/transaction lifetime.
- RLS tenant context và session cleanup.
- Prepared statements/cursors.
- Driver auto-commit và ORM connection management.
- Reconnect, failover, timeouts và transaction abort.

Sự khác biệt topology có thể khiến một unit test “SET và SELECT cùng một connection object” **không đủ chứng minh** dùng cùng backend khi pooler bật transaction/statement mode.

## 17. MySQL/MariaDB: connection identity và session variables

MySQL có cơ chế account authentication/authorization riêng và các giá trị **session-scoped**. Khi dùng JDBC, SQLAlchemy, Node.js hoặc một driver khác, các session variables và role/state có thể liên quan tới identity/routing.

### Hai hàm identity dễ bị hiểu nhầm

```sql
SELECT USER() AS connection_user,
       CURRENT_USER() AS privilege_identity,
       DATABASE() AS current_database;
```

Trong MySQL, `USER()` có thể biểu diễn user/host client cung cấp khi kết nối, còn `CURRENT_USER()` thường cho biết account được server sử dụng để kiểm tra privileges. Trong các routine có **DEFINER** context, kết quả có thể khác. **Không dùng các hàm ấy để xác minh user HTTP** nếu application dùng một DB account chung.

### Session user variables không phải tenant identity chống giả

```sql
-- Minh họa session state, không phải RLS policy.
SET @app_tenant_id = 'tenant-a';
SELECT @app_tenant_id;
```

Biến `@app_tenant_id` được gắn vào session MySQL. Nếu một connection trả về pool nhưng không reset state, request khác có thể thấy giá trị cũ. Ngoài ra, **user variable có thể được đặt bằng SQL do cùng account chạy**, nên không coi nó là authorization proof trước lỗi SQL injection.

MySQL/MariaDB **không cung cấp cùng cơ chế PostgreSQL RLS/GUC** theo một cú pháp tương đương trực tiếp. Nếu ứng dụng dùng views, stored procedures, policies hoặc query predicates để giới hạn tenant, phải review quyền của routine/view, cách xác thực caller và ngữ nghĩa session variables cụ thể.

### Driver reset và reconnect

Một số drivers hỗ trợ reset server session/connection state bằng cơ chế riêng, có thể dùng giao thức reset hoặc tạo connection mới. **Không mặc định mọi pool luôn chạy cùng thao tác reset** khi release, hoặc mọi phiên bản MySQL/MariaDB có một reset protocol tương đương. Kiểm thử các giá trị session state ở **physical connection tái sử dụng** trong version/driver hiện hành.

### Giảm phụ thuộc session variables cho tenant queries

Nếu query cần tenant filtering trong application, đưa **tenant ID đã ủy quyền** vào parameter và kiểm tra cụ thể ở query/service:

```sql
SELECT id, amount_cents
  FROM orders
 WHERE tenant_id = ?
   AND id = ?;
```

Việc dùng parameters chặn SQL syntax injection ở những vị trí giá trị, nhưng **một query khác có thể quên tenant filter**. Khi isolation yêu cầu chặt hơn, cân nhắc kiến trúc tách DB/schema/user roles hoặc giải pháp được kiểm chứng cho sản phẩm, thay vì tin một session variable không được DB xác thực.

## 18. SQL Server: EXECUTE AS, SESSION_CONTEXT và pooling

Microsoft SQL Server hỗ trợ `EXECUTE AS` để thay execution context theo quyền được cấp, và `SESSION_CONTEXT` để lưu key-value state trong session. Hai cơ chế này có thể tham gia audit/RLS, nhưng cần review ngữ nghĩa pooling và driver.

### Session identity

```sql
SELECT
    ORIGINAL_LOGIN() AS original_login_name,
    SUSER_SNAME() AS current_login_name,
    USER_NAME() AS current_database_user_name;
```

Kết quả có thể khác nhau khi dùng impersonation/execution context. Các hàm này phản ánh **SQL Server security context**, không tự xác minh principal của HTTP request.

### Một ví dụ chuyển role/identity có quyền

```sql
-- Chỉ chạy trong session đã được cấp quyền impersonation phù hợp.
EXECUTE AS USER = 'report_reader';
SELECT USER_NAME();
REVERT;
```

Nếu một exception xảy ra trước `REVERT`, một connection tái sử dụng có thể có **execution context không như dự kiến**, tùy driver và connection reset behavior. Đừng chọn `EXECUTE AS` từ raw HTTP role hoặc user-provided name.

### SESSION_CONTEXT và SQL Server RLS

```sql
EXEC sys.sp_set_session_context
    @key = N'tenant_id',
    @value = N'tenant-a';

SELECT SESSION_CONTEXT(N'tenant_id');
```

Đây là một **giá trị ngữ cảnh phiên**. Ứng dụng có thể dùng nó trong policy/audit với những giả định được kiểm chứng; nhưng không tự chứng minh caller được quyền truy cập tenant đó. Với một SQL injection cho khả năng gọi các statements tùy ý, attacker có thể ảnh hưởng session context tùy quyền và constraints. `@read_only` là một tùy chọn có ràng buộc/lifetime đặc thù; không sao chép cấu hình mà chưa xem xét pooling, MARS và version.

### Connection reset không phải mặc định có thể đoán

Các Microsoft SQL drivers và connection pooling implementations có cơ chế reset connection khi logical handle được đóng/mở lại; chi tiết state nào được reset (session context, impersonation, temporary tables, SET options) có thể phụ thuộc driver/SQL Server versions. **Test trực tiếp với driver đang sử dụng** và không biến một stored session setting thành sole authorization boundary.

### Khi RLS predicate dùng SESSION_CONTEXT

Nếu SQL Server RLS filter predicate đọc `SESSION_CONTEXT(N'tenant_id')`, hãy kiểm tra nguồn `tenant_id`, quyền đổi giá trị, mapping trong connection pool, execution context, nỗ lực truy cập cross-tenant và ảnh hưởng của retry. Như với PostgreSQL GUC, **session context do application đặt không tự bằng DB-authenticated identity**.

## 19. Oracle và cơ chế application context: cần thiết lập và xóa đúng scope

Ở Oracle, một số ứng dụng dùng **Virtual Private Database (VPD)**, application context hoặc các client identifier/audit functions để gắn identity vào session. Đặc biệt với shared pool, vấn đề là **đảm bảo context được thiết lập bởi thành phần tin cậy và được dọn đúng**.

| Khái niệm | Cần kiểm tra |
| --- | --- |
| DB login/schema | Account runtime có quyền gì; có quyền DDL/DBA ngoài nhu cầu không? |
| Client identifier | Được dùng cho tracing hay làm policy input; ai có thể đặt? |
| Application context | Namespace/attributes được bảo vệ ra sao; trusted package nào set context? |
| VPD policy | Predicate được tạo từ context nào; thiếu context fail closed không? |
| Connection pool | Session tagging/reset/cleanup hoạt động ra sao sau release/reborrow? |
| PL/SQL definer rights | Routine có mở rộng quyền hoặc dynamic SQL ngoài policy không? |

Một API như `DBMS_SESSION.SET_IDENTIFIER` có thể hữu ích cho traceability, nhưng client identifier **không tự là authentication token**. Nếu VPD dựa vào application context, cần kiểm tra cách context được thiết lập bởi trusted code và ngăn source không được phép giả lập.

**Không giả định** PostgreSQL `SET LOCAL`, MySQL user variables, SQL Server `SESSION_CONTEXT` và Oracle application contexts có lifetime hoặc guarantees giống nhau. Hãy kiểm tra tài liệu của DB/driver đang dùng và viết integration tests đúng topology.

## 20. Multi-tenant identity: một pool hay nhiều pool?

Không có một lựa chọn phù hợp cho mọi ứng dụng đa tenant:

| Mô hình | Identity/pooling | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- | --- |
| Shared DB + shared schema | Một runtime login/pool, tenant columns & RLS | Đơn giản vận hành, chia sẻ connections | Sai RLS/app context có thể gây cross-tenant leak |
| Shared DB + schema per tenant | Pool chung hoặc role/schema riêng, schema resolution | Tách namespace rõ hơn | `search_path`/schema selection injection, nhiều migrations |
| Database per tenant | Pool/credential hoặc routing theo tenant | Tách data/privileges tốt hơn theo thiết kế | Pool count, connections, secrets, lifecycle và routing phức tạp |
| DB role per principal/tenant | Nhiều DB identities hoặc proxy authentication | DB có thể nhận biết principal tốt hơn | Role explosion, credential management, pooling fragmentation |
| Dedicated service pool per workload | API read/write, reporting, migration tách pool | Giảm quyền nếu sink khác nhau | Số pools tăng; cần kiểm soát toàn cục connections |

### Đừng tạo một pool cho mỗi request

Pool theo tenant có thể hợp lý trong mô hình **database per tenant**, nhưng tạo mới một pool cho mỗi HTTP request gây chi phí kết nối, file descriptors, memory và DoS. Nếu có nhiều tenant, cần **bounded pool cache**, idle eviction, global connection budget và quotas theo tenant.

### DB role per user cũng không miễn trừ authorization

Nếu hệ thống tạo database identities riêng cho mỗi người dùng, vẫn cần xác minh role membership, connection routing, resource scope và phòng SQL injection. Không map raw user ID thành DB role name qua string concatenation. Quản trị role/credential là một hệ thống bảo mật riêng, không phải chỉ một hàm `SET ROLE`.

### Shared schema với RLS

Đây là mô hình phổ biến, nhưng yêu cầu:

- Mỗi table/view nhạy cảm có policy và default-deny hợp lý.
- App role không được bypass RLS.
- Tenant identity xuất phát từ principal/authorization và có lifetime transaction rõ.
- Queries vẫn ưu tiên explicit tenant predicates khi hợp lý.
- Các data exports, analytics, migrations và background jobs không âm thầm dùng quyền khác.

Một “super-tenant” admin feature nên có **workflow và DB role/service riêng** nếu cần đọc toàn cục; đừng cho client chỉ đặt `tenantId="*"` hoặc `app.bypass_rls=true`.

## 21. Search path, schema resolution và role/session hijacking

Identity không chỉ nằm ở username; **schema/search path** có thể làm cùng một SQL text trỏ tới những objects khác:

```sql
SHOW search_path;
SELECT current_schema();
```

Nếu ứng dụng dùng tên bảng/function không fully qualified và cho client ảnh hưởng `search_path`, một input trông như tenant slug có thể thay đổi cách resolve object. Với một số hệ thống có schema-per-tenant, đây là **vấn đề chọn namespace**, không đơn thuần là một session variable vô hại.

### Những nguyên tắc

1. Không đưa raw tenant ID/schema name vào `SET search_path` bằng string concatenation.
2. Nếu phải chọn schema động, map **business tenant ID → schema identifier thuộc allowlist do server quản lý**, và dùng DB identifier quoting/API phù hợp.
3. Giới hạn quyền `CREATE` trên các schemas có thể được ưu tiên trong `search_path`.
4. Review `SECURITY DEFINER` functions với một search path an toàn, không cho untrusted schema override.
5. Đặt/khôi phục session state theo lifecycle pool và test cross-tenant transitions.
6. Khi có thể, dùng **fully qualified object names** cho các thao tác nhạy cảm.

### SQL identifiers không bind như value

```sql
-- Không dùng $1 như một tên schema/table:
-- SELECT * FROM $1.orders;

-- Dùng các literal SQL object names đã được allowlist,
-- không nối raw request strings thành identifier.
SELECT id, amount_cents FROM app.orders WHERE id = $1;
```

Prepared statements bảo vệ các **values**, nhưng không cung cấp một cơ chế chung để bind SQL identifiers như table/schema/column names. Khi ứng dụng phải chọn object structure, dùng mapping hoặc query-builder API hỗ trợ identifier quoting và policy phù hợp.

## 22. Session cleanup: RESET, DISCARD, rollback và kiểm tra thực tế

Một connection pool an toàn cần chính sách rõ khi một connection được trả lại. **Không có một câu RESET duy nhất giải quyết mọi trạng thái trong mọi DB/driver.**

### Những thao tác khác nhau

| Thao tác | Tác động chính trong PostgreSQL | Không nên suy diễn |
| --- | --- | --- |
| `ROLLBACK` | Kết thúc transaction chưa commit, hủy transaction-local changes | Không reset mọi session-level settings đã tồn tại trước |
| `COMMIT` | Kết thúc transaction, áp changes; kết thúc local transaction settings | Không rollback business mutations |
| `RESET ROLE` | Khôi phục role setting của session | Không dọn custom GUC, temp table, locks hoặc state khác |
| `RESET ALL` | Khôi phục nhiều runtime configuration parameters về default | Không reset mọi loại session state hay business effects |
| `DISCARD ALL` | Lệnh dọn session state rộng trong PostgreSQL khi được phép | Không nên chạy tùy tiện trong transaction; có chi phí và constraints, phải tương thích pooler |
| Pool reset hook | Driver/pool có thể đặt lại một số properties hoặc chạy câu lệnh tùy biến | Phụ thuộc library/version/config và topology |

### Tránh sửa lỗi bằng lệnh cleanup tùy tiện

Thêm `RESET ALL` hoặc `DISCARD ALL` sau mỗi request có thể gây overhead, phá server-side prepared statements hoặc không chạy được trong pooling mode hiện tại. Trước hết hãy **loại bỏ session-scoped identity khi không cần**: dùng transaction-local context, query parameters, DB roles cố định và transaction handling chuẩn.

Khi cần reset session state vì legacy functionality, thiết kế và kiểm tra từng loại state, bao gồm **exception, cancellation và reconnect**. Nếu reset không thành công, connection phải bị **evict/closed**, không trả vào pool với identity chưa rõ.

### Rollback là điều kiện cần nhưng chưa đủ

`ROLLBACK` giúp ngăn một transaction lỗi tiếp tục, giải phóng locks theo transaction và dọn local settings; nó **không xoá** một session-level `SET app.tenant_id = ...` được đặt ở ngoài transaction hoặc đã commit vào session scope. Đó là lý do session vs transaction scope phải được phân biệt ngay từ thiết kế.

## 23. Authentication credentials, rotation và connection lifetime

Một pool có thể giữ physical connections đã đăng nhập từ **trước khi credentials được rotation**. Việc thay `DATABASE_URL`, cập nhật secret trong vault hoặc đổi password không nhất thiết làm **mọi session đang mở** bị ngắt ngay.

### Hai khía cạnh phải phân biệt

1. **New connection authentication:** credential nào được dùng khi pool tạo connection mới sau rotation?
2. **Existing session lifetime:** connection cũ có còn được server chấp nhận và còn quyền hiệu lực hay không?

Nếu quy trình cần thu hồi access tức thời, chỉ rotate password có thể không đủ để kết thúc các **sessions đang hoạt động**; cần cơ chế thu hồi/terminate sessions theo DB, giới hạn quyền và triển khai có kiểm soát.

### Quy trình vận hành đề xuất

- Lưu DB credentials trong secret manager, không hardcode/commit vào source.
- Có kế hoạch đổi secrets và drain/recreate pool để các connections mới nhận credential hiện hành.
- Xác định old credentials được thu hồi ở thời điểm nào và kiểm tra active connections.
- Duy trì TLS certificate verification theo cấu hình DB/driver; không dùng “disable verify” để sửa lỗi connectivity.
- Theo dõi lỗi authentication, pool exhaustion và credential expiration.
- Tách credential runtime, read-only, migration và break-glass; không cho service runtime tự động fallback sang admin password.
- Kiểm soát logs, metrics và diagnostic dumps để không ghi DSN chứa password hoặc access token.

**Đừng trả error có đầy đủ connection string cho client.** Một error kiểu “cannot authenticate to `postgres://user:secret@db-host/...`” có thể lộ bí mật; log nên chứa loại lỗi, component, request ID và môi trường nhưng không xuất secrets.

## 24. Connection ownership, asynchronous jobs và context propagation

Một request có thể gọi database từ nhiều service functions, queue jobs hoặc asynchronous callbacks. Không nên coi một **biến toàn cục có thể thay đổi** như `currentTenantId` là cách truyền identity an toàn.

### Anti-pattern: global tenant variable

```js
// Sai trong server xử lý nhiều requests song song.
let currentTenantId = null;

async function handler(req) {
  currentTenantId = req.body.tenantId;
  await doSomethingAsync();
  return queryOrders(currentTenantId);
}
```

Request A/B có thể ghi đè lẫn nhau. Hơn nữa, tenant lấy từ raw body chưa được authorization. Hãy truyền **principal/context bất biến** vào service, rồi lấy connection/transaction đúng scope.

### AsyncLocalStorage, thread locals và contextvars

Các công cụ truyền request context như Node.js `AsyncLocalStorage`, Java thread-local/context propagation hoặc Python `contextvars` có thể hữu ích cho tracing và transaction orchestration. Tuy nhiên:

- Chúng **không biến** raw tenant ID thành identity đã xác thực.
- Chúng **không bảo đảm** một ORM query dùng đúng DB connection nếu code gọi pool/engine khác.
- Context propagation có thể bị cắt qua queue, thread pool, worker process hoặc third-party libraries.
- Nếu gắn một `Transaction` object vào context, phải giới hạn lifetime, tránh dùng sau commit/release.
- Background jobs phải tự xác minh **producer/workload identity, message authorization và tenant policy**, không thừa hưởng request-scoped context của request đã kết thúc.

### Queue workers sử dụng shared pool

Một worker có thể lần lượt xử lý job tenant A, B và A. Nếu job A đặt session variable rồi kết thúc, job B phải **đặt context riêng và không nhận context cũ**. Không lưu session tenant state “một lần lúc worker startup” trừ khi pool/workload thực sự dành riêng và được bảo đảm chỉ cho một tenant.

### Parallel queries trong cùng transaction

Một DB transaction thường gắn vào một connection và driver có giới hạn cách dùng đồng thời. Không tự chạy song song các query thao tác cùng connection nếu driver/protocol không bảo đảm semantics cần thiết; nên dùng transaction API và concurrency model được hỗ trợ. Quan trọng hơn, **đừng phát tán cùng transaction/connection handle cho requests khác nhau**.

## 25. Khi xảy ra SQL injection, connection identity quyết định blast radius

Giả sử một câu query còn ghép raw input:

```js
// Chỉ minh họa anti-pattern SQL injection:
const sql = "SELECT id FROM app.orders WHERE status = '" +
  userStatus + "'";
```

Điểm lỗi trực tiếp là **SQL string construction**. Nếu một query bị attacker điều khiển cú pháp, quyền DB account trong pool và những functions/tables có thể gọi sẽ ảnh hưởng mức độ thiệt hại.

### So sánh mức rủi ro theo quyền

| Role chạy query | Rủi ro có thể mở rộng tới đâu? |
| --- | --- |
| Read-only trên view đã giới hạn | Có thể đọc ngoài logic UI trong phạm vi view/role; vẫn có rủi ro dữ liệu |
| Read/write trên các bảng ứng dụng | Có thể sửa/xóa dữ liệu trong phạm vi quyền, nếu SQL injection cho phép |
| Schema owner hoặc có `CREATE`/`ALTER` không cần thiết | Có thể tạo/thay objects, làm thay đổi semantics của truy vấn/routines |
| Role có `BYPASSRLS` hoặc superuser | Có thể vượt nhiều lớp hạn chế row-level |
| Role có quyền routines đặc quyền/extension/file/network | Có thể khuếch đại tác động tùy DB và cấu hình |

**Least privilege là defense in depth, không phải sửa SQL injection.** Một query không an toàn vẫn phải được parameterize, kể cả khi account chỉ có quyền SELECT. Ngược lại, parameterization không cho phép dùng superuser làm runtime account.

### Parameterization và scope cùng cần đúng

```sql
SELECT id, amount_cents
  FROM app.orders
 WHERE tenant_id = $1
   AND id = $2;
```

`$1` và `$2` là **SQL values**; truyền qua parameter binding giúp input không đổi SQL grammar. `tenant_id` cũng phải được lấy từ **tenant đã được principal ủy quyền**. Một parameter được bind đúng về kỹ thuật nhưng chứa tenant ID của người khác do client gửi vẫn có thể tạo **authorization vulnerability**.

### Injection vào dynamic identifier là bài toán khác

Một endpoint chọn `sortBy` từ client rồi ghép vào `ORDER BY` không thể “bind tên cột” như một value. Dùng **mapping từ business key sang SQL literal do code sở hữu**, ví dụ `newest → created_at` và `amount → amount_cents`, với field-level policy. Đừng cho caller chọn arbitrary function/schema/table name rồi dựa vào database role để chặn hậu quả.

## 26. RLS, views và SECURITY DEFINER: đừng tạo đường thoát

Trong PostgreSQL, RLS policy có thể áp cho một bảng, nhưng ứng dụng còn có **views, functions, triggers, foreign tables, materialized views và data exports**. Truy cập gián tiếp cần xem account hiệu lực và quyền của object owner.

### Những điểm cần kiểm tra

1. Runtime login có phải **table owner** hoặc role `BYPASSRLS` không?
2. Views áp quyền/row policies theo cơ chế nào trong PostgreSQL version đang chạy (owner/invoker behavior, options nếu có)?
3. `SECURITY DEFINER` functions có SQL dynamic, search path và EXECUTE permissions nào?
4. Một trigger hoặc function có thể cập nhật dữ liệu tenant khác dù câu `UPDATE` ban đầu đã bị RLS lọc không?
5. Analytics/export jobs có dùng role vượt RLS để tổng hợp dữ liệu toàn tenant không?
6. Error/debug endpoint có chạy query trên admin/migration pool không?
7. Policies có **USING** và **WITH CHECK** đúng cho các operations liên quan không?

**Không lấy một SELECT bị RLS chặn làm bằng chứng INSERT/UPDATE/DELETE và routines khác cũng bị chặn.** Phải test từng operation theo quyền thực tế.

### Database function có quyền cao

Một `SECURITY DEFINER` routine có thể hợp lệ để thực hiện thao tác được kiểm soát. Nhưng nếu nó nhận raw SQL fragments, tên bảng hoặc quyết định tenant từ untrusted input, việc chạy bằng quyền definer có thể làm **blast radius lớn hơn**. Cần **fixed SQL hoặc parameterization, input schema, search_path an toàn, EXECUTE grants tối thiểu và audit**.

### Không dùng RLS như thay thế mọi authorization

RLS là lớp lọc dữ liệu ở DB, nhưng một user có thể cần quyền **đọc** mà không có quyền **sửa** cùng một order, hoặc được sửa ghi chú nhưng không được thay giá. Những yêu cầu field/action-level này thường còn cần domain policy và SQL column grants/command APIs phù hợp.

## 27. Quan sát và audit: làm sao biết identity nào đang chạy?

Một log tốt phải tách ba trường:

```json
{
  "eventType": "db.order.read",
  "requestId": "req-91aa",
  "actorId": "user-42",
  "tenantId": "11111111-1111-4111-8111-111111111111",
  "dbPool": "api-runtime",
  "dbRole": "app_runtime",
  "outcome": "allowed"
}
```

`actorId` và `tenantId` phải xuất phát từ context đáng tin, không từ raw request body. `dbRole` có thể được xác minh bằng DB introspection trong diagnostics có giới hạn, nhưng không nên chạy một metadata query thêm vào **mọi** business query nếu không cần.

### Cần log điều gì khi pool có sự cố?

- Pool name/version, datasource, driver, DB vendor/version và pooling mode.
- Số connections active/idle/waiting; saturation và timeouts.
- Transaction abort/rollback errors, connection invalidation và eviction.
- Context policy version và loại operation, **không** log password/DSN.
- Sự kiện “missing tenant context” hoặc policy reject.
- Attempts đọc/cập nhật cross-tenant theo test hoặc signals có căn cứ.

**Không log nguyên SQL cùng toàn bộ parameters nhạy cảm** mặc định; query có thể chứa PII, token hoặc financial data. Sử dụng structured logs, query template IDs và redaction. Khi cần forensic detail, kiểm soát quyền, retention và cách truy cập.

### Metrics cardinality

Không dùng raw user ID, tenant ID hoặc SQL text làm metric labels không giới hạn. Có thể theo dõi pool saturation theo service/pool/workload và thống kê lỗi RLS theo loại, trong khi correlation ID xuất hiện ở logs/traces có kiểm soát.

### Database-side audit không thay ứng dụng

DB audit có thể quan sát role/statement, nhưng nếu một pool dùng chung `app_runtime` thì DB **không tự phân biệt user HTTP**. Muốn audit theo actor, cần trusted context propagation hoặc event correlation đáng tin. Một `application_name`/client identifier do chính connection có thể tự đặt chỉ hữu ích cho observability trong phạm vi tin cậy đã xác định, không tự là chứng chỉ caller.

## 28. Ma trận kiểm thử connection pool identity

Kiểm thử cần nhìn thấy **identity thực tại DB**, **tenant context được dùng trong query**, **database rows thực sự truy cập** và **trạng thái connection khi tái sử dụng**. Chỉ thấy HTTP `200` hoặc `403` không đủ chứng minh pool sạch.

| Nhóm | Tình huống kiểm thử | Kết quả kỳ vọng |
| --- | --- | --- |
| Baseline tenant A | Principal A đọc order A | Chỉ trả dữ liệu A được phép |
| Baseline tenant B | Principal B đọc order B | Chỉ trả dữ liệu B được phép |
| Sai tenant trong body | Principal A gửi `tenantId=B` | App policy từ chối, không set DB context thành B |
| Sai tenant trong header | Header `X-Tenant-ID=B` | Không được xem là authenticated identity |
| ID đúng format, sai quyền | Principal A yêu cầu order B | Trả lỗi/không có rows theo policy |
| Reuse vật lý A→B | Pool size=1, lần lượt request A rồi B | B không nhìn thấy context/data của A |
| Reuse B→A→B | Ba requests qua một connection | Không cross-tenant leak bất kỳ chiều nào |
| Missing context | Query RLS không gọi setup | Default deny hoặc lỗi có kiểm soát |
| Empty context | `app.tenant_id = ''` | Không khớp tenant UUID hoặc policy reject |
| Malformed context | Context không phải UUID | Không bypass RLS; lỗi có kiểm soát |
| Transaction commit | Context set local rồi commit | Không dùng context A ở transaction sau |
| Transaction rollback | Context set local rồi rollback | Không dùng context A ở transaction sau |
| Exception giữa queries | Query thứ hai throw | Rollback, release sạch hoặc evict |
| Cancel/timeout | Request bị cancel trong transaction | Không trả connection còn active transaction |
| Rollback failure | Driver báo rollback lỗi | Connection không quay lại healthy pool |
| Set session state (legacy) | `SET app.tenant_id=A` rồi release | Reset/discard được kiểm chứng; không leak |
| SET ROLE (legacy) | Chuyển reporting role rồi release | Role được restore hoặc pool tách riêng |
| Search path | Chuyển schema cho request A | B không resolve object theo A |
| Transaction handle mismatch | Context set qua client A, query chạy pool B | Test phát hiện sai connection/lỗi policy |
| Async request A/B | Requests thực hiện xen kẽ | Context không bị ghi đè qua global variable |
| Nested helper/repository | Query gọi từ service cấp sâu | Sử dụng đúng transaction handle |
| ORM implicit transaction | Lazy load/query ngoài outer transaction | Không bỏ tenant context |
| Pool reconnect | DB session bị thay giữa request | Context được thiết lập lại đúng transaction |
| PgBouncer session mode | Reuse server session | Cleanup thực và verified |
| PgBouncer transaction mode | Transaction local context | Context duy trì trong transaction, không giữa transactions |
| PgBouncer statement mode | Multi-statement transaction pattern | Không triển khai pattern không được hỗ trợ |
| Prepared statement/driver update | Driver thay behavior | Không truy cập sai tenant và không query lỗi âm thầm |
| RLS SELECT | Read A dưới context B | Không thấy row A |
| RLS INSERT | Insert row tenant khác | `WITH CHECK` reject |
| RLS UPDATE | Cố đổi tenant/owner | Không bypass `WITH CHECK`/domain policy |
| RLS DELETE | Xóa row ngoài tenant | Deny theo policy |
| Table owner/bypassrls | Runtime role privilege audit | Runtime không có owner/BYPASSRLS/superuser |
| SECURITY DEFINER | Routine được app role gọi | Không làm lộ/chỉnh dữ liệu ngoài policy |
| Migration pool | Runtime thử gọi DDL | Không có privileges |
| Read-only pool | Reporting query thử ghi | Bị DB deny |
| SQL injection regression | Input SQL metacharacters | Vẫn là query parameter, không điều khiển syntax |
| SQL injection blast radius | Role có những privileges gì? | Không có đặc quyền ngoài nhu cầu |
| Rotation | Credential đã đổi, sessions cũ | Có kế hoạch drain/revoke và test |
| Pool saturation | Nhiều requests cạnh tranh | Bounded waits/timeout; không bỏ authorization |
| Error logging | Pool/SQL error chứa DSN/password | Không lộ credentials hoặc query PII |
| Worker/queue | Job tenant A rồi B | Mỗi job được kiểm tra policy/context riêng |
| DB audit | `current_user` giống cho A và B | Không nhầm DB login là HTTP principal |

### Phân loại kết quả đúng

**Identity safety:** không có trạng thái role/tenant từ caller trước lan sang caller sau.

**Privilege boundary:** SQL chỉ chạy với quyền DB phù hợp; không dùng migration/admin identity ở runtime.

**Authorization:** người gọi chỉ được xem/sửa dữ liệu có quyền kể cả khi SQL/RLS được cấu hình đúng.

**Injection prevention:** dữ liệu không thay SQL syntax, và nếu có một SQL injection còn sót, đặc quyền DB không bị mở rộng hơn cần thiết.

Một ca test chỉ xác minh `current_user = app_runtime` ở request A và B là bình thường nhưng **không chứng minh tenant isolation**. Ngược lại, một test chỉ thấy query có `WHERE tenant_id = $1` chưa chứng minh mọi query/side effect đều có filter tương ứng.

## 29. Kiểm thử PostgreSQL an toàn bằng transaction và fixtures

Đây là bài thực hành cho **test/staging database riêng**, nơi có hai tenants và dữ liệu giả. Mục tiêu không phải khai thác SQL injection mà là xác nhận **policy mặc định từ chối khi context thiếu** và không rò giữa transactions.

### Dữ liệu mẫu

```text
Tenant A UUID: 11111111-1111-4111-8111-111111111111
Tenant B UUID: 22222222-2222-4222-8222-222222222222

Order A: tenant A, amount_cents=1000
Order B: tenant B, amount_cents=2000

DB runtime role: app_runtime, không phải table owner/BYPASSRLS
```

Giả sử fixture đã được tạo bằng **migration/fixture owner role** có quyền phù hợp. Khi test bằng `app_runtime`, không chuyển sang admin role chỉ để “chạy được query”, vì như thế không còn thử đúng ranh giới RLS.

### Các bước SQL kiểm tra

```sql
-- Transaction cho A:
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '11111111-1111-4111-8111-111111111111',
  true
);
SELECT id, tenant_id FROM app.orders ORDER BY id;
COMMIT;

-- Transaction tiếp theo, không set context:
BEGIN;
SELECT NULLIF(current_setting('app.tenant_id', true), '') AS tenant;
SELECT id, tenant_id FROM app.orders ORDER BY id;
ROLLBACK;

-- Transaction cho B:
BEGIN;
SELECT set_config(
  'app.tenant_id',
  '22222222-2222-4222-8222-222222222222',
  true
);
SELECT id, tenant_id FROM app.orders ORDER BY id;
COMMIT;
```

Kỳ vọng **theo policy minh họa ở phần 9**: transaction A chỉ trả order A; transaction thiếu context không trả rows; transaction B chỉ trả order B. Nếu thấy một khác biệt, kiểm tra session settings tồn đọng, role/table owner bypass, policy composition, grants, test fixtures và connection topology.

**Lưu ý:** PostgreSQL RLS có thể bị bypass hoặc biến đổi semantics bởi role đặc quyền, routines hoặc policies khác. Test phải kết nối bằng **đúng runtime role**; nếu chạy bằng owner/superuser, kết quả không phản ánh production.

### Kiểm thử ứng dụng qua pool size=1

Một cách buộc dễ tái sử dụng kết nối trong lab là cấu hình một pool **max size = 1** rồi thực hiện A → B → A theo thứ tự. Với PgBouncer, còn phải kiểm tra **backend identity** và pooling mode; app pool size 1 không luôn đồng nghĩa một PostgreSQL backend nếu transaction pooler ở giữa.

Không đưa cấu hình max size=1 lên production chỉ để test. Mục tiêu là tạo deterministic **borrow/release lifecycle** trong môi trường cô lập.

## 30. Node.js regression test: tenant context không tồn tại sau COMMIT/ROLLBACK

Ví dụ test dưới đây yêu cầu một **test database riêng** đã cài policy RLS như phần 9 và runtime role `app_runtime`. Nó không nên chạy với production credentials.

```js
import assert from "node:assert/strict";
import { after, test } from "node:test";
import { Pool } from "pg";

const A = "11111111-1111-4111-8111-111111111111";
const B = "22222222-2222-4222-8222-222222222222";

// Test setup phải cấp TEST_DATABASE_URL của staging/ephemeral DB,
// không dùng production DATABASE_URL.
const testPool = new Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 1,
});
after(async () => {
  await testPool.end();
});

async function assertTenantVisible(client, tenantId) {
  const result = await client.query(
    "SELECT DISTINCT tenant_id FROM app.orders ORDER BY tenant_id"
  );
  assert.ok(result.rowCount > 0, "Test fixture phải có row theo tenant");
  assert.ok(result.rows.every(row => row.tenant_id === tenantId));
}

test("SET LOCAL context chỉ sống trong transaction", async () => {
  const client = await testPool.connect();
  try {
    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)", [A]
    );
    await assertTenantVisible(client, A);
    await client.query("COMMIT");

    await client.query("BEGIN");
    const noContext = await client.query(
      "SELECT id FROM app.orders"
    );
    assert.equal(noContext.rowCount, 0);
    await client.query("ROLLBACK");

    await client.query("BEGIN");
    await client.query(
      "SELECT set_config('app.tenant_id', $1, true)", [B]
    );
    await assertTenantVisible(client, B);
    await client.query("ROLLBACK");

    await client.query("BEGIN");
    const afterRollback = await client.query(
      "SELECT id FROM app.orders"
    );
    assert.equal(afterRollback.rowCount, 0);
    await client.query("ROLLBACK");
  } finally {
    client.release();
  }
});
```

### Làm cho test đủ mạnh

- Chạy với **fixture thực sự có ít nhất một order mỗi tenant**; nếu bảng rỗng, assertion `every` có thể pass một cách vô nghĩa.
- Tạo và dọn fixtures bằng test setup quyền phù hợp, không cho `app_runtime` quyền DDL.
- Test có `try/finally` để release; trong suite thật cần thêm rollback-on-exception/evict khi rollback thất bại.
- Test riêng trường hợp **request A trả connection về pool rồi request B mượn lại**, không chỉ dùng cùng một client object liên tiếp như ví dụ.
- Test `INSERT`/`UPDATE`/`DELETE` theo `USING`/`WITH CHECK`, không chỉ đọc.
- Nếu client driver trả `tenant_id` dưới kiểu khác (UUID string/object), chuẩn hóa expected theo contract test.
- Không chạy một test RLS như vậy trong transaction được framework test runner tự mở **bên ngoài** làm che khuất transaction boundaries mà bạn đang muốn đánh giá.

### Test rò context khi exception

Trong một fixture riêng, có thể chủ động ném exception **sau khi đặt tenant context** và xác minh handler gọi rollback, rồi một request khác không thấy context cũ. Dùng repository/connection spies khi unit test và một pool size nhỏ khi integration test. **Không cần lỗi DB phá hoại**; chỉ cần lỗi nghiệp vụ hoặc query có thể rollback an toàn.

## 31. Kiểm thử phân quyền SQL thay vì tin tên role

Một điều kiện quan trọng là runtime account không được có quyền admin/DDL không cần thiết. Có thể kiểm tra ở PostgreSQL với queries quan sát:

```sql
SELECT
    current_user,
    session_user,
    rolcanlogin,
    rolsuper,
    rolbypassrls,
    rolcreatedb,
    rolcreaterole
FROM pg_roles
WHERE rolname = current_user;
```

`pg_roles` cung cấp metadata về role; có thể cần sửa query theo version và quyền quan sát. `rolsuper`, `rolbypassrls`, `rolcreatedb`, `rolcreaterole` nên là `false` cho một API runtime role thông thường trừ khi có lý do đặc biệt được review.

### Không chỉ dựa vào boolean role attributes

Role còn có **table grants, schema grants, memberships, function execute privileges và object ownership**. Một role không phải superuser nhưng là table owner hoặc có quyền `EXECUTE` trên routine definer nguy hiểm vẫn có thể vượt policy mong đợi.

### Thử negative permission trong test environment

Trong staging, xác minh `app_runtime` **không thể** tạo/drop schema/table hoặc sửa bảng quản trị, bằng policy checks hoặc câu lệnh thử trong transaction/test fixture an toàn. Không chạy DDL phá hoại trong DB dùng chung. Có thể dùng hệ thống permission-inspection/test role có owner kiểm soát để xác minh một grant không tồn tại.

**Quy tắc:** danh sách privileges phải xuất phát từ nhiệm vụ được giao cho service, không phải “role nào làm mọi test pass”. Nếu một permission test fail, sửa grant/migration plan hoặc service design, không tự nâng web API runtime thành owner/admin.

## 32. Tình huống tự đánh giá

### Tình huống A — Tenant A trả kết nối, tenant B đọc tiếp

Ứng dụng dùng `SET app.tenant_id = 'tenant-a'` trước mỗi request nhưng một nhánh lỗi không chạy `RESET`. Pool trả physical connection đã dùng cho A sang B. Một repository ở B quên đặt context.

**Phân tích:** Đây là **session-state leak qua connection pool**. Dùng transaction-local context với lifecycle bắt buộc hoặc reset/discard được kiểm chứng; RLS thiếu context phải fail closed, và mỗi request phải kiểm tra tenant từ authenticated principal. Test pool reuse size=1 để quan sát A→B.

### Tình huống B — Client được chọn tenant qua header

API xác thực user A thuộc tenant A, nhưng lấy `X-Tenant-ID` từ request làm tham số cho `set_config('app.tenant_id', ...)`. Caller gửi tenant B.

**Phân tích:** Prepared statement và `SET LOCAL` có thể đều được dùng đúng cú pháp mà **authorization vẫn sai**. Trước khi đặt DB context, backend phải kiểm tra user có quyền truy cập tenant B. Header là dữ liệu client cung cấp, không phải principal đã xác minh.

### Tình huống C — Role DB giống nhau cho mọi request

Monitoring ghi `current_user = app_runtime` cho cả user A và B. Một người kết luận đây là lỗ hổng vì DB không dùng username của từng user.

**Phân tích:** Shared service account là mô hình phổ biến. Không phải lỗi chỉ vì tên DB login giống nhau. Cần kiểm tra **least privilege, application authorization, tenant isolation, RLS context và pooling state**. Nếu yêu cầu DB phân biệt caller thực, thiết kế thêm cơ chế DB-side identity có chứng thực.

### Tình huống D — SET LOCAL chạy ngoài transaction

Handler chạy `SELECT set_config('app.tenant_id', $1, true)` qua một pool query autocommit, rồi chạy `SELECT` qua pool query khác.

**Phân tích:** Context local không bao trùm SELECT như dự kiến. Phải dùng **một explicit transaction** và một connection/transaction handle cho mọi statement. Nếu thiếu context, RLS nên từ chối, không tự fallback sang query không giới hạn.

### Tình huống E — Spring `@Transactional` không có tác dụng

Một service gọi method `@Transactional` của chính object bằng `this.loadOrders()` và tưởng Spring proxy luôn mở transaction.

**Phân tích:** Với proxy-based transaction management thông thường, self-invocation có thể bỏ qua advice. Context-setting query có thể chạy autocommit. Cần đảm bảo lời gọi đi qua transaction boundary thực và kiểm thử cùng driver/DataSource production.

### Tình huống F — PgBouncer transaction pooling và session SET

Ứng dụng chạy lệnh `SET search_path = tenant_a` khi logical app connection được mở, rồi dùng connection đó qua nhiều transactions; PgBouncer chạy transaction pooling.

**Phân tích:** Session state không còn gắn ổn định với logical client connection qua các transactions. Cần chuyển sang transaction-bound design hoặc architecture tách schema/role đúng cách, và test mapping backend thực. Không dựa vào hook “on connect” của app pool để thiết lập identity cho mọi transaction.

### Tình huống G — DB account là table owner

RLS policy đúng cú pháp, nhưng runtime role cũng là table owner và `FORCE ROW LEVEL SECURITY` không được đặt.

**Phân tích:** PostgreSQL table owner thường có khả năng bypass RLS, vì vậy query có thể thấy dữ liệu ngoài policy. Tách migration/table owner khỏi runtime role; review `FORCE ROW LEVEL SECURITY`, BYPASSRLS/superuser và grants. Test bằng **đúng role runtime**, không chỉ bằng owner migration account.

### Tình huống H — SQL injection và RLS chỉ dựa vào app.tenant_id

App dùng transaction-local tenant context và RLS, nhưng một raw SQL sink khác vẫn cho kẻ tấn công thao túng SQL bằng chính `app_runtime`.

**Phân tích:** Custom PostgreSQL GUC không tự chống giả mạo nếu arbitrary SQL có thể thay nó. Parameterization và SQL construction an toàn vẫn là biện pháp chính; RLS dựa vào GUC chỉ là defense in depth với giả định giới hạn. Kiểm soát DB permissions và xem xét stronger DB-side identity nếu threat model cần.

### Tình huống I — Dùng một pool cho migration và API

Để deploy đơn giản, service web dùng credential có `CREATE`/`ALTER`/`DROP` vì cùng credential được migration runner dùng.

**Phân tích:** Nếu web API có SQL injection hoặc logic bug, blast radius tăng rất lớn. Tách **migration identity/credential** khỏi runtime pool; kiểm tra grants/schema ownership, không lưu admin credential trong runtime environment.

### Tình huống J — Transaction rollback thất bại

Application catch lỗi, gọi `ROLLBACK` nhưng driver báo network disconnect. Code vẫn `release()` connection về pool dưới trạng thái “healthy”.

**Phân tích:** Khi không biết transaction/session state đã được dọn hay chưa, không tái sử dụng connection. Pool/driver cần **evict/close** connection hỏng. Test failure path với fault injection được kiểm soát trong staging.

### Tình huống K — MySQL dùng @tenant_id làm permission proof

Một stored routine kiểm tra `@tenant_id` và kết luận caller đã được phép đọc tenant đó, trong khi application account có thể tự `SET @tenant_id`.

**Phân tích:** User variable là state do session thiết lập, không tự xác thực HTTP principal. Cần trusted identity + authorization, hạn chế account grants, query scoping và DB-side mechanism thực sự có trust boundary nếu cần.

### Tình huống L — SQL Server EXECUTE AS không được REVERT

Một legacy routine chuyển sang một user có quyền rộng để đọc báo cáo, nhưng exception làm đường cleanup `REVERT` bị bỏ qua. Connection đi vào pool.

**Phân tích:** Đây là một **execution context cleanup** risk. Hạn chế dynamic impersonation, dùng pool/credential riêng theo workload và xác minh connection reset behavior trên SQL Server driver thật. Đừng chỉ dựa vào việc browser đã hoàn thành request.

### Tình huống M — Worker xử lý job A rồi job B

Queue consumer chạy liên tục với một pool, dùng global `currentTenantId` để ghi context. Job A tạo async callback, job B đặt global thành tenant B trước khi callback A tiếp tục.

**Phân tích:** Context bị trộn ở application trước khi chạm DB. Truyền principal/workload context theo job, validate producer/tenant, sử dụng transaction object riêng và tránh global mutable state. Test interleaving/cancellation.

### Tình huống N — Đã tách reporting role nhưng vẫn có stored procedure rộng

`report_reader` chỉ được cấp SELECT trên một view, nhưng có `EXECUTE` trên một definer routine trả raw rows từ mọi tenant.

**Phân tích:** Một bảng grants đơn giản chưa đủ. Review **indirect privileges**, SECURITY DEFINER/function execution, views, search path, schema ownership và calls được phép. SQL injection ở endpoint reporting có thể tác động vượt view nếu routine mở rộng phạm vi.

### Tình huống O — Password rotation đã hoàn tất nhưng session cũ còn tồn tại

Secret manager cập nhật password, ứng dụng reload config, nhưng pool vẫn có những physical sessions cũ đang hoạt động.

**Phân tích:** Rotation of credentials cho **kết nối mới** không nhất thiết terminate sessions đã authenticate. Cần drain/recreate pool và chính sách session revocation nếu muốn thu hồi tức thời, cũng như kiểm tra failover và tránh admin credential fallback.

### Tình huống P — RLS chặn SELECT nhưng INSERT khác tenant thành công

Team chỉ viết test `SELECT` cho policy; các thao tác `INSERT`/`UPDATE` có policy khác hoặc thiếu `WITH CHECK` phù hợp.

**Phân tích:** Kiểm thử quyền theo **từng loại thao tác**, hiện trạng row và row values mới. RLS policy và domain-level authorization phải kiểm soát cả read và write. Một SELECT test pass không suy ra mọi mutation được bảo vệ.

## 33. Checklist review connection pool identity

### Danh tính và provenance

1. Có xác định tách biệt **HTTP principal**, **DB login/current role** và **request/transaction tenant context** không?
2. DB context có được tạo từ principal/membership đáng tin, không lấy trực tiếp từ raw `tenantId`/`role` trong request không?
3. Nếu một request truy cập nhiều tenants, mỗi thao tác có xác minh quyền và giới hạn phạm vi rõ ràng không?
4. Có nơi nào dùng `current_user`, `SESSION_CONTEXT`, custom GUC hoặc client identifier như thể nó tự là HTTP authentication proof không?
5. Có biết mọi database access paths: HTTP, cron, queue, workers, cache, analytics, migration và admin không?

### Privilege và secret

6. Runtime pool có dùng **least-privilege role**, không phải owner/superuser/DBA không?
7. Migration/admin/read-only/reporting workloads có credentials và pools tách biệt theo nhu cầu không?
8. Table/schema/function/view privileges, default grants và DB role memberships đã được rà soát chưa?
9. Runtime account có `BYPASSRLS` hoặc quyền gián tiếp cho routine đặc quyền không?
10. Credentials được quản lý bằng secret manager, có rotation, session revocation/drain và TLS verification không?
11. Không có fallback sang tài khoản đặc quyền khi kết nối bằng runtime role thất bại chứ?

### Context lifetime và pool

12. Có phân biệt connection **logical handle** với physical DB session/backend không?
13. Request có dùng đúng **transaction handle** từ context setup tới query và commit/rollback không?
14. Tenant context/role có transaction scope khi phù hợp, thay vì session setting không reset không?
15. Session-level `SET ROLE`, custom GUC, search_path, temp tables hoặc locks có policy cleanup thực không?
16. Rollback/commit xảy ra trên mọi nhánh exception, timeout, cancellation và retry không?
17. Nếu rollback hoặc reset thất bại, connection có bị **evict** thay vì tái sử dụng không?
18. ORM transaction boundaries có thực sự hoạt động (proxy/self-invocation, multiple DataSources, async) không?
19. Pooler như PgBouncer có pooling mode/version/driver behavior đã được ghi nhận và test không?
20. Pool có global size budget, max wait, idle lifetime, leak detection/metrics và bounded retries không?

### Database isolation và injection

21. PostgreSQL RLS có `USING` và `WITH CHECK` thích hợp cho read/write không?
22. Runtime role không bypass RLS theo ownership, `BYPASSRLS`, superuser hoặc views/routines ngoài policy chứ?
23. Nếu RLS phụ thuộc custom GUC, đã ghi rõ **khả năng SQL injection làm giả setting** không?
24. Thiếu/malformed tenant context có fail closed không, kể cả sau reconnect hoặc session reset?
25. SQL values có được parameterize, còn dynamic identifiers có dùng mapping/allowlist không?
26. `SECURITY DEFINER`/definer-rights routines có fixed search path, execute grants tối thiểu và query construction an toàn không?
27. Có kiểm tra object-level và field/action-level authorization tại business service, không chỉ dựa vào DB role/RLS không?
28. Các reporting/export/batch jobs có tenant scope và audit policy riêng không?

### Kiểm thử và vận hành

29. Có test **A→B→A** khi cùng physical connection được tái sử dụng không?
30. Có test missing context, empty context, malformed context, wrong tenant body/header không?
31. Có test SET LOCAL + COMMIT và SET LOCAL + ROLLBACK rồi query transaction mới không?
32. Có test exception/cancel/rollback failure/pool reconnect và quyền DB sau khi release không?
33. Có test RLS SELECT/INSERT/UPDATE/DELETE, nested repository và cross-tenant writes không?
34. Có test under PgBouncer session/transaction pooling mode đang dùng không?
35. Có test runtime role không chạy DDL hoặc definer routine ngoài scope không?
36. Có integration test theo **actual DB user/driver/version**, không chỉ mock Query API không?
37. Có ghi log/metrics về pool saturation, rollback, session contamination và policy rejects nhưng không lộ credentials/PII không?
38. Khi nâng version DB, driver, pool, ORM hoặc đổi topology/credential rotation, có chạy regression tests không?
39. Báo cáo rủi ro có phân biệt **shared DB login bình thường**, **pool state leak**, **SQL injection**, **authorization failure** và **RLS bypass** không?

## 34. Hướng xử lý khi phát hiện nhầm danh tính giữa các request

Nếu phát hiện request tenant B đọc được dữ liệu tenant A, cần xử lý theo **chuỗi bằng chứng**, không chỉ thêm một `RESET` ngẫu nhiên:

```mermaid
flowchart TD
    A["Phát hiện cross-tenant data hoặc bất thường DB role"] --> B["Xác định request/tenant, query, connection/pool"]
    B --> C{"DB session state bị rò?"}
    C -->|"Có"| D["Cô lập đường code/pool, rollback/evict, sửa transaction scope"]
    C -->|"Không hoặc chưa rõ"| E["Kiểm tra auth, RLS, query predicates, views/functions"]
    D --> F["Review DB privileges và scope dữ liệu đã ảnh hưởng"]
    E --> F
    F --> G["Regression tests trên topology thực"]
    G --> H["Giảm quyền, nâng giám sát và đánh giá sự cố dữ liệu"]
```

### Một quy trình điều tra tối thiểu

1. **Ngăn truy cập sai** bằng mitigation được phê duyệt; tránh xóa traces cần điều tra.
2. Ghi request IDs, DB account, pooler mode, query template, transactions và identities bị ảnh hưởng **mà không phát tán secrets**.
3. Xác định lỗi do **source context giả**, **transaction/pool contamination**, **bypass RLS**, **query thiếu tenant predicate** hay **authorization sai**.
4. Xác minh những data classes/rows nào có thể đã bị truy cập hoặc sửa; không suy từ một error/status.
5. Sửa boundary gốc: tách credentials, explicit transaction, context từ principal, RLS và parameterized queries.
6. Test mọi nhánh exception/rollback, concurrent requests, workers và upstream poolers.
7. Thực hiện security incident handling phù hợp với chính sách của tổ chức nếu dữ liệu khách hàng có thể đã bị lộ.

### Chọn phòng vệ đúng với loại lỗi

| Lỗi chính | Sửa ở đâu? |
| --- | --- |
| Request dùng tenant do client tự chọn | Authentication/authorization + context generation |
| Tenant context còn trong pooled session | Transaction scope/cleanup/connection eviction |
| Query chạy ngoài transaction | Transaction propagation và repository API |
| Runtime DB account quá quyền | DB grants/roles, tách migration/admin pools |
| SQL injection | Parameterization + structural allowlist |
| RLS bypass qua owner/definer/view | DB ownership, policy và routine privilege review |
| Pooler khác semantics dự kiến | Pooling mode + driver/ORM integration |
| Audit chỉ thấy `app_runtime` | Trusted actor correlation, không nhầm DB user là HTTP principal |

## 35. Tổng kết

**Connection pool identity là giao điểm của authentication, DB privileges, session state và transaction lifecycle.** Cùng một physical connection có thể phục vụ nhiều users/tenants theo thời gian; ứng dụng cần bảo đảm **ngữ cảnh quyền từ request trước không bị kế thừa bởi request sau**.

Các nguyên tắc thực hành:

- **Tách ba lớp identity:** application principal đã xác minh, DB login/current role và per-operation tenant context.
- **Least-privilege DB account:** không dùng owner/admin/migration credentials trong web API pool; review cả quyền gián tiếp qua views/functions.
- **Transaction-scoped context khi phù hợp:** thiết lập bằng parameters trên chính connection/transaction sẽ query, rồi commit/rollback trước khi release.
- **Không coi custom session variable là token không thể giả:** PostgreSQL GUC, MySQL user variable, SQL Server SESSION_CONTEXT và client identifiers có trust assumptions riêng, không thay SQL injection prevention.
- **RLS là defense in depth:** kiểm tra owner/BYPASSRLS, `USING`/`WITH CHECK`, context missing fail closed và authorization ở application.
- **Tôn trọng pooling topology:** PgBouncer/ORM/driver có semantics khác; không đặt session state ở một connection rồi query ở connection khác.
- **Không bỏ sót failure paths:** exception, timeout, async, retry, rollback failed, reconnect và credential rotation đều ảnh hưởng identity lifecycle.
- **Kiểm thử state thực:** buộc reuse A→B, xác minh dữ liệu và quyền, làm negative tests cho cross-tenant access, thay vì chỉ đọc HTTP status.

**Ghi nhớ:** *Pool quản lý tài nguyên kết nối; nó không tự quản lý quyền của người dùng ứng dụng.* Danh tính bảo mật phải được **thiết lập ở đúng ranh giới, giữ đúng lifetime, dùng đúng connection và được kiểm chứng trước mỗi thao tác nhạy cảm**. Khi một lỗi SQL injection hoặc session contamination xảy ra, **DB permissions** quyết định phạm vi tác động — vì vậy hạn chế quyền và phân tách identity phải đi cùng parameterization và authorization.
