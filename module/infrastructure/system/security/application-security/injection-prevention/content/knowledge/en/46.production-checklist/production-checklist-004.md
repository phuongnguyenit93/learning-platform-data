# Đã parameterize query: checklist production để bảo đảm dữ liệu không biến thành cú pháp truy vấn

Một ứng dụng có thể vượt qua unit test, hoạt động ổn định ở staging và vẫn chứa lỗ hổng **injection** nếu chỉ một đường truy vấn ghép dữ liệu không tin cậy trực tiếp vào chuỗi lệnh. Biện pháp phòng vệ cơ bản cho các **giá trị dữ liệu trong SQL** là **parameterization**: giữ nguyên cấu trúc truy vấn đã được tin cậy, truyền các giá trị qua cơ chế binding của driver/library để chúng được xử lý như **data**, không phải các token tạo nên cú pháp SQL.

Tuy nhiên, câu xác nhận **“đã parameterize query”** trong checklist production không chỉ có nghĩa là tìm thấy dấu hỏi hoặc ký hiệu tham số trong source code. Để đánh dấu đạt, đội ngũ phải xác minh rằng **mọi query path có liên quan** đều sử dụng phương thức an toàn, không có dynamic SQL bị ghép ở các nhánh ít dùng, không có raw ORM fragments, không đưa dữ liệu ngoài vào tên bảng/cột/toán tử, không bỏ qua tenant authorization, và có bằng chứng kiểm thử/giám sát phù hợp.

Bài này thuộc chương **Checklist production** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, tập trung vào các lỗ hổng injection khi dữ liệu chưa tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi module có SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; vì vậy bài làm rõ **nơi parameterization thực sự áp dụng, nơi phải dùng cơ chế khác**, và cách xác minh theo từng ngữ cảnh trước khi đưa hệ thống vào production.

> **Điều kiện đánh dấu hoàn thành:** Không chỉ có một ví dụ prepared statement đúng; phải có **coverage các callsite**, **runtime binding thực**, **structural allowlists** cho các phần không bind được, **authorization/business constraints**, **test oracle theo cấu trúc truy vấn và side effects**, cùng bằng chứng review phù hợp với phiên bản driver/runtime đang triển khai.

Tất cả tên hệ thống, tài nguyên và tài khoản trong bài là giả. Các ví dụ thử nghiệm chỉ nên chạy trên môi trường thuộc quyền kiểm soát, dữ liệu giả hoặc test harness được cấp phép; không cần gửi payload đến hệ thống bên thứ ba.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích chính xác **bind parameters**, **prepared statements**, **server-side prepare**, **client-side parameterization** và các giới hạn của từng khái niệm.
- Xác định vì sao string concatenation, format strings, template literals và tự escape input là nguồn injection khi dùng để tạo query grammar.
- Phân biệt các thành phần SQL là **data values** có thể bind và **identifiers/keywords/operators** cần xây từ trusted grammar.
- Kiểm tra parameterization trong Node.js, Python, Java, .NET, Go và ORM/query builders.
- Rà soát native/raw SQL, HQL/JPQL, stored procedures, report builders và dynamic filters/sort/pagination.
- Nhận diện NoSQL operator injection và hiểu tại sao việc chỉ sử dụng JSON serializer không tương đương bind theo whitelist.
- Hiểu cơ chế **variable binding** trong XPath và **escape đúng ngữ cảnh** trong LDAP; không đánh đồng mọi injection với SQL parameterization.
- Thẩm định các nguồn input ngoài browser: REST, GraphQL, WebSocket, queue, CLI, partner integrations và LLM tool arguments.
- Thiết lập bằng chứng production cho query inventory, code review, dependency versions và safe API wrapper.
- Thiết kế positive/negative/mutation/property-based tests và kiểm tra dữ liệu không làm thay query structure.
- Xử lý NULL, numeric types, Unicode, collation, wildcards, arrays, IN clauses, list expansion và dynamic identifiers.
- Phát hiện false confidence khi ORM chống SQL injection nhưng business vẫn sai authorization/tenant scope.
- Lập rollout/rollback, telemetry và incident response khi phát hiện unsafe query path.
- Áp dụng checklist, test matrix và điều kiện ký duyệt release với thông tin rõ ràng, không tự đánh dấu “PASS” khi thiếu evidence.

## 2. Định nghĩa chính xác: parameterization làm gì?

### 2.1. Nguyên tắc tách query structure khỏi data

Trong một truy vấn SQL an toàn, ứng dụng tạo **query structure** do code hoặc builder đáng tin cậy kiểm soát, còn dữ liệu từ request, database record, partner, config hay tool result đi vào **parameters** được library truyền theo API.

~~~text
Unsafe:
  SQL source = trusted SQL fragments + untrusted value text

Safer:
  SQL template = trusted SQL structure + typed placeholders
  Bind values  = untrusted inputs supplied separately
  Execution    = driver/database treats bound values as data
~~~

Ví dụ minh họa theo Python DB-API cho SQLite:

~~~python
# KHÔNG NÊN: nối giá trị do caller nhập thành SQL source.
sql = "SELECT order_id FROM orders WHERE customer_name = '" + name + "'"
rows = connection.execute(sql).fetchall()
~~~

~~~python
# NÊN: placeholder biểu diễn data value, value được bind riêng.
rows = connection.execute(
    "SELECT order_id FROM orders WHERE customer_name = ?",
    (name,),
).fetchall()
~~~

Ở ví dụ thứ hai, dữ liệu chứa dấu nháy hoặc những ký hiệu có ý nghĩa trong SQL vẫn được xử lý như **một value**. Driver chịu trách nhiệm truyền giá trị đúng protocol/API; code ứng dụng không tự đặt dấu nháy hoặc tự thêm backslash vào user string.

### 2.2. “Prepared statement” và “parameterized query” không hoàn toàn đồng nghĩa

Có nhiều triển khai:

- **Server-side prepared statement**: database phân tích/cố định cấu trúc statement ở phía server, sau đó thực thi với bound values.
- **Driver-side parameterized execution**: driver nhận SQL template và values qua API riêng, rồi dùng cơ chế protocol hoặc escaping đáng tin theo hợp đồng driver.
- **ORM-bound expressions**: ORM chuyển typed expressions thành SQL với bound values.
- **Client-side prepared emulation**: một số driver có thể nội suy tham số qua cơ chế library quản lý; bảo đảm an toàn phụ thuộc driver/version/configuration thực tế.

Điều production cần chứng minh là **user-controlled values không thể trở thành cấu trúc SQL**, chứ không dựa vào nhãn method “prepare” trong code. Nếu driver emulates prepare, phải kiểm tra tài liệu và tests đúng version, charset, SQL mode và security configuration.

### 2.3. Parameterization không phải input validation

**Schema validation** xác định dữ liệu có đúng type/range/format/business contract. **Parameterization** ngăn một data value được diễn giải như SQL grammar. Cả hai đều cần thiết.

Ví dụ một email chứa dấu nháy vẫn là input hợp lệ trong một số use case; một validation rule chặn mọi dấu nháy sẽ làm hỏng trải nghiệm mà vẫn không bảo vệ tất cả query shapes. Bind parameter cho phép giữ data semantics và chặn data-to-code confusion.

### 2.4. Parameterization không phải authorization

Truy vấn sau có thể an toàn khỏi SQL injection nhưng sai quyền nếu tenantId lấy trực tiếp từ request:

~~~python
rows = conn.execute(
    "SELECT order_id FROM orders WHERE tenant_id = ?",
    (request_json["tenantId"],),
).fetchall()
~~~

Nếu caller không được phép chọn tenant đó, application vẫn có thể lộ dữ liệu tenant khác. Phải lấy tenant scope từ authenticated principal hoặc xác minh membership/resource authorization rồi mới truy vấn. **Query binding bảo vệ cú pháp; authorization bảo vệ quyền đối với dữ liệu.**

### 2.5. Parameterization không bảo đảm query rẻ

Một truy vấn parameterized vẫn có thể quét nhiều rows, làm cạn DB connection pool hoặc tạo slow query khi wildcard quá rộng. Cần result limits, pagination, timeout, resource quotas, index strategy và query-cost review. **SQL injection prevention không đồng nghĩa chống denial of service.**

## 3. Các ranh giới và source-to-sink cần kiểm tra

### 3.1. Dữ liệu “không tin cậy” có nhiều nguồn

- HTTP JSON/form/query/path/headers/cookies.
- GraphQL variables và mutations.
- WebSocket/gRPC request messages.
- Multipart metadata và filenames.
- Partner webhook/API payloads.
- Queue events, cron jobs, batch imports, CSV.
- User-generated database records được dùng lại.
- Cached results, logs và retrieved documents.
- Search index, analytics/report export.
- LLM model-proposed tool arguments và tool outputs.
- Internal service calls thiếu provenance hoặc bị compromise.
- Admin interfaces và import/migration scripts.

Điểm chung: **đừng suy data đã an toàn cho SQL chỉ vì nó từng đi qua một client validator, JSON.parse hoặc internal API**.

### 3.2. Query sinks không chỉ là endpoint trực tiếp

Những nơi thường bị bỏ sót:

- Repository helper ghép WHERE clause.
- ORM “raw query” escape hatch.
- HQL/JPQL fragments.
- Dynamic ORDER BY.
- Pagination/sort/query field interpolation.
- Stored procedures có dynamic SQL.
- SQL scripts được sinh từ report/dashboard.
- Batch ETL và data warehouse queries.
- Audit/search filters.
- DBA/admin interfaces.
- Background worker queries.
- Multi-tenant schema/table selector.
- Import/export cleanup jobs.
- Query templates được lưu trong database.
- Metadata-driven SQL generation.
- Legacy route vẫn gọi method cũ.

### 3.3. Sơ đồ ranh giới an toàn

~~~mermaid
flowchart LR
    A["HTTP / GraphQL / WebSocket / Queue / AI tool"] --> B["Parser + runtime schema"]
    B --> C["Authenticated actor + resource authorization"]
    C --> D["Business policy + trusted query shape"]
    D --> E["Bind data values via driver/ORM"]
    E --> F["DB principal with least privilege"]
    F --> G["Bounded results + safe output"]
    H["Unknown identifier / operator"] --> I["Reject or map via allowlist"]
    I --> D
    J["Audit + tests + versioned evidence"] -.-> D
    J -.-> E
~~~

Tùy hệ thống, authentication và parser có thể được sắp xếp khác; luôn giới hạn bytes và complexity trước khi thực hiện parse nặng. **Bất kỳ action có side effects nào cũng phải qua kiểm quyền và safe query construction trước khi chạy.**

### 3.4. Tại sao “đã validate ở client” không chứng minh bind ở server?

Browser có thể chỉ cho chọn status trong ba giá trị, nhưng API client khác vẫn gửi payload tự tạo. Ngay cả khi client chỉ cho giá trị hợp lệ, server **không được nội suy status thành SQL source**, vì các consumer khác có thể dùng cùng repository và rules thay đổi theo thời gian.

### 3.5. Bảng tiêu chí kiểm tra một query path

| Câu hỏi | Dấu hiệu PASS | Dấu hiệu FAIL |
| --- | --- | --- |
| Ai kiểm query shape? | Trusted server code/query builder | Request body, stored user text hoặc model đề xuất raw SQL |
| Values đi vào đâu? | Bound parameters | String concat/format/template interpolation |
| Identifiers chọn thế nào? | Server allowlist/known mapping | Arbitrary column/table/schema from input |
| Type/null/list handling? | Driver API theo contract | Manual quoting hoặc hand-built comma list |
| Tenant scope ở đâu? | Trusted auth context + authz | Hidden field hoặc user-supplied tenant ID không check |
| Query cost? | Limits, timeout, pagination | Unlimited reads/scans |
| Raw SQL path? | Reviewed, linted, tested | Untracked escape hatch |
| Logs có secrets? | Query IDs + redacted values | Raw SQL với credentials/PII |
| Tests có structural oracle? | Query shape constant, bound values separate | Chỉ assert HTTP 200 |
| Deployed runtime? | Version/config được verify | Dựa vào docs của version khác |

## 4. Phân biệt SQL values, identifiers và cấu trúc không bind được

### 4.1. Values là mục tiêu chính của binding

Thông thường có thể bind customer ID, email, trạng thái đơn, quantity, date range, search term, numeric amount, tenant ID đã được authorize, boolean, binary UUID và các phần tử list theo driver/dialect.

Một value có thể chứa dấu nháy, chấm phẩy, Unicode hay một chuỗi trông như SQL keyword; cơ chế binding phải coi toàn bộ value ấy là **data**.

### 4.2. Placeholder không thay tên cột hoặc SQL keyword

~~~sql
-- Dùng parameter placeholder làm identifier thường không có tác dụng
-- chọn cột mà caller nghĩ; nó là một value expression.
SELECT order_id, total_amount
FROM orders
ORDER BY ?;
~~~

Tương tự, placeholder không thể thay raw table name, SQL operator hoặc ASC/DESC trong một SQL grammar chuẩn. Không “sửa” bằng cách nối trực tiếp raw column name từ request.

### 4.3. Allowlist cho cấu trúc

~~~javascript
const SORT_COLUMNS = Object.freeze({
  created: "created_at",
  amount: "total_amount",
  status: "status"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function approvedSort(field, direction) {
  if (
    typeof field !== "string" ||
    typeof direction !== "string" ||
    !Object.hasOwn(SORT_COLUMNS, field) ||
    !Object.hasOwn(SORT_DIRECTIONS, direction)
  ) {
    throw new Error("INVALID_SORT");
  }
  return {
    column: SORT_COLUMNS[field],
    direction: SORT_DIRECTIONS[direction]
  };
}
~~~

Cả hai output đều lấy từ **server-owned constants**. Khi chèn vào query structure, chỉ dùng kết quả của mapping này hoặc query builder hỗ trợ typed expression; không dùng giá trị raw bên cạnh.

### 4.4. Schema-per-tenant không được do client quyết định

Nếu mỗi tenant có schema riêng, hãy map authenticated tenant đến một server-owned schema identifier đã được kiểm quyền, dùng identifier APIs đúng dialect. Không để client gửi raw database schema/table string.

### 4.5. Không dùng “escape toàn bộ string” làm cơ chế phòng vệ chung

Manual quoting dễ sai khi charset, SQL mode, driver version, Unicode, backslash semantics hoặc collation khác nhau. Value parameterization và identifier allowlist/quoting APIs được review là hai cơ chế riêng.

### 4.6. Điều kiện production cho dynamic fragment

Một structural fragment chỉ được phép khi:
- Grammar và all possible outputs được code/reviewer kiểm soát.
- Caller chỉ chọn **enum/key**, không gửi raw SQL source.
- Runtime mapping rejects unexpected values.
- Không có fallback “sử dụng raw nếu unknown”.
- Unit tests kiểm toàn bộ keys và unknown cases.
- Query cost/authorization vẫn được bảo vệ.
- Query-builder output là duy nhất phần được đưa vào SQL structure.

## 5. Checklist production: kiểm kê đầy đủ query callsites

### 5.1. Bắt đầu từ inventory, không bắt đầu từ payload regex

Lập danh sách từng query path có thể nhận data từ nguồn ngoài và các sinks tương ứng. Không đủ nếu chỉ tìm SELECT ở controller, vì ORM, stored procedures và raw helper có thể nằm sâu.

| ID | Entry point | Data source | Query API | Query structure | Owner |
| --- | --- | --- | --- | --- | --- |
| Q-001 | GET /orders | Query status | SQL repository | Fixed SELECT + bound status | Orders team |
| Q-002 | POST /reports | Body filters | Report builder | Typed DSL → bound predicates | Analytics |
| Q-003 | Invoice worker | Queue event | ORM native query | Fixed UPDATE + bound IDs | Billing |
| Q-004 | Admin search | Search text/sort | Query builder | Bound text + allowlisted sort | Platform |
| Q-005 | Auth lookup | Account identifier | ORM criteria | Trusted expression tree | Identity |
| Q-006 | Stored procedure | User arguments | Procedure API | Bound inputs; dynamic SQL reviewed | DBA |
| Q-007 | RAG lookup tool | Model arguments | Server repository | Schema + authz + query builder | AI platform |

Không ghi raw credentials hoặc PII vào inventory.

### 5.2. Các nhóm API cần review

- Low-level SQL execution APIs.
- ORM native/raw SQL methods.
- Query builder escape hatches.
- Dynamic WHERE/ORDER/GROUP/LIMIT fragments.
- Stored procedure invocation và nội bộ procedure.
- SQL function/trigger dynamic execution.
- Connection/session-level SQL settings.
- Analytics/data-warehouse query composition.
- Schema/table name selection.
- Migrations/manual operations có input từ data.
- Query templates do config/database xác định.
- Search DSL translator sang SQL.
- Bulk insert/update và dynamic column sets.

### 5.3. Bằng chứng giúp review có cơ sở

- Query path/owner inventory có commit hoặc release ID.
- Mã source đã review với safe query API.
- Tests xác nhận bound parameters/SQL shape.
- Tài liệu runtime driver/ORM/DB version và configuration.
- Evidence của structural allowlist cho identifiers.
- Authorization và tenant-scope tests.
- Database roles/permissions tối thiểu.
- Query logs/monitoring đã redacted.
- CI rule hoặc code review gate ngăn tái phát raw concatenation.
- Release sign-off và exceptions có owner/deadline.

### 5.4. Những gì không đủ làm bằng chứng

- “Frontend lọc ký tự lạ.”
- “Chạy thử một payload không thấy lỗi.”
- “ORM vốn đã chống SQLi.”
- “Có dấu hỏi trong một query.”
- “Backend chặn dấu nháy.”
- “Dùng stored procedure nên tự an toàn.”
- “API chỉ ở internal network.”
- “WAF đang bật.”
- “Scanner không phát hiện.”
- “Mọi query qua một repository” khi repository có raw escape hatch.
- “Test không có injection” khi không đi qua đường query thật.
- “Bản mới đã merge” nhưng production vẫn chạy worker cũ.

### 5.5. Chốt phạm vi bằng trạng thái

~~~text
Query inventory version: release-example-2026-11
Total query paths in scope: 38
Reviewed with bind/structural evidence: 36
Exceptions pending: 2
Production gate: FAIL / BLOCKED UNTIL REVIEWED
Exception owners: analytics / legacy-exports
Stored procedure review: in progress
~~~

Con số chỉ minh họa. Không đánh dấu PASS khi còn query path quan trọng thiếu bằng chứng hoặc chưa có ngoại lệ được phê duyệt, kiểm soát bù đắp và hạn rõ.

## 6. Node.js/TypeScript: parameterization với PostgreSQL và query builder

### 6.1. Anti-pattern: interpolation thành SQL source

~~~javascript
// KHÔNG NÊN: client-provided status trở thành SQL source.
async function unsafeFindOrders(client, status) {
  const sql = "SELECT order_id FROM orders WHERE status = '" +
    status + "'";
  return client.query(sql);
}
~~~

Nếu status được dùng trực tiếp như trên, việc frontend chỉ cho một enum không bảo vệ các callers khác.

### 6.2. Bind parameters với node-postgres

~~~javascript
async function findOrders(client, actor, rawStatus) {
  const allowedStatus = new Set(["open", "paid", "cancelled"]);
  if (
    typeof rawStatus !== "string" ||
    !allowedStatus.has(rawStatus)
  ) {
    throw new Error("INVALID_STATUS");
  }

  // actor.tenantId phải đến từ authenticated context.
  const result = await client.query(
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY created_at DESC LIMIT 50",
    [actor.tenantId, rawStatus]
  );

  return result.rows;
}
~~~

**Điểm cần xác minh:** Method client.query(text, values) thực hiện binding theo driver, không nối values thành SQL source. Trong môi trường production cần xác nhận driver version và type conversion, SSL/network policy, statement timeouts và least-privilege DB role.

### 6.3. Dynamic ORDER BY phải là trusted structure

~~~javascript
const sortColumns = Object.freeze({
  newest: "created_at",
  amount: "total_amount"
});

function sortSQL(rawSort) {
  if (
    typeof rawSort !== "string" ||
    !Object.hasOwn(sortColumns, rawSort)
  ) {
    throw new Error("INVALID_SORT");
  }
  return sortColumns[rawSort];
}

async function findSorted(client, actor, rawSort) {
  const sortCol = sortSQL(rawSort);
  const sql =
    "SELECT order_id, total_amount FROM orders " +
    "WHERE tenant_id = $1 ORDER BY " + sortCol + " DESC LIMIT 50";
  return client.query(sql, [actor.tenantId]);
}
~~~

Đây là một trong số ít trường hợp code phải cấu thành **trusted structural fragment**; an toàn dựa trên output hữu hạn từ allowlist, không phải việc nối string nói chung là an toàn.

### 6.4. SQL tagged templates có thể an toàn hoặc không

Một số query builder dùng tagged templates để biến interpolated **values** thành binds. Nhưng một JavaScript template literal thông thường chỉ tạo string và có thể unsafe. Cần phân biệt:
- Tagged API có hợp đồng parameter binding.
- Raw interpolation tạo query string.
- Escape hatch cho “raw SQL” trong library.
- Placeholder cho identifiers khác values.
- Driver/client configuration.

Không chỉ review syntax giống dấu nội suy; review **semantic API** và tests theo version.

### 6.5. Prisma/ORM API

Typed ORM query APIs thường có thể bind giá trị. Ví dụ minh họa:

~~~typescript
const orders = await prisma.order.findMany({
  where: {
    tenantId: actor.tenantId,
    status: validatedStatus
  },
  orderBy: { createdAt: "desc" },
  take: 50
});
~~~

Điều này **không chứng minh authorization** nếu actor.tenantId chưa được xác thực. Những API raw/unsafe query (đặc biệt raw string/interpolated SQL) phải được kiểm riêng, kể cả khi ORM bình thường có binding.

### 6.6. Query logging và redaction

Không ghi full bind values chứa email, token hoặc PII vào logs/metrics. Logging có thể ghi query ID, shape fingerprint, parameter types/count, duration, row count và request correlation ID đã được xác thực; chỉ lưu giá trị nhạy cảm trong evidence store có quyền khi thực sự cần.

### 6.7. Bulk inserts và dynamic columns

Với bulk insert:
- Query builder sinh đúng placeholders theo số rows/columns.
- Columns lấy từ server allowlist.
- Mọi row value vẫn được bind.
- Max batch size, query byte limits và transaction policy.
- Không ghép raw VALUES text từ CSV.
- Không dùng ORM bulk raw escape hatch không kiểm soát.
- Xác minh tenant scope/ownership cho từng row theo use case.

## 7. Python: DB-API, psycopg và query identifiers

### 7.1. DB-API parameter styles không đồng nhất

Các drivers Python dùng placeholder syntaxes khác nhau: SQLite thường dùng dấu hỏi, psycopg dùng **%s** hoặc named placeholders theo driver, một số DB-API khác dùng **:name**, **%(name)s**, **$1**, v.v.

Không tự thay string placeholders bằng phép format Python; **xem đúng contract của driver**. Trong psycopg, ký hiệu %s là placeholder ngay cả với integer, vì driver quyết định type adaptation.

### 7.2. Psycopg 3: bound values

~~~python
def list_orders(conn, actor, status: str):
    allowed = {"open", "paid", "cancelled"}
    if status not in allowed:
        raise ValueError("INVALID_STATUS")

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT order_id, status
              FROM orders
             WHERE tenant_id = %s
               AND status = %s
             ORDER BY created_at DESC
             LIMIT 50
            """,
            (actor.tenant_id, status),
        )
        return cur.fetchall()
~~~

Ba bất biến:
1. SQL template cố định.
2. tenant_id trusted từ authenticated actor.
3. status bind riêng qua params tuple.

### 7.3. Sai: Python string format

~~~python
# KHÔNG NÊN:
sql_text = (
    "SELECT * FROM orders WHERE status = '%s'" % status
)
# Hoặc:
sql_text = "SELECT * FROM orders WHERE status = '{}'".format(status)
~~~

Dù code có biểu tượng %s, ở ví dụ sai đó là **Python string interpolation**, không phải database parameterization.

### 7.4. Tên bảng/cột với psycopg.sql.Identifier

~~~python
from psycopg import sql

ALLOWED_ORDER_COLUMNS = {
    "created": "created_at",
    "amount": "total_amount",
}

def ordered_rows(conn, tenant_id, raw_sort):
    if raw_sort not in ALLOWED_ORDER_COLUMNS:
        raise ValueError("INVALID_SORT")

    trusted_column = ALLOWED_ORDER_COLUMNS[raw_sort]
    query = sql.SQL(
        "SELECT order_id, total_amount FROM orders "
        "WHERE tenant_id = %s ORDER BY {} DESC LIMIT 50"
    ).format(sql.Identifier(trusted_column))

    with conn.cursor() as cur:
        cur.execute(query, (tenant_id,))
        return cur.fetchall()
~~~

**sql.Identifier** xử lý quoting identifier theo driver; **không thay authorization** cho quyền chọn bảng/cột. Identifier được lấy từ allowlist, không từ raw user string chưa được quyết định policy.

### 7.5. SQLite với dấu hỏi

~~~python
def find_customer(conn, validated_email):
    return conn.execute(
        "SELECT customer_id FROM customers WHERE email = ?",
        (validated_email,),
    ).fetchone()
~~~

Tuple một phần tử cần dấu phẩy sau value, như **(validated_email,)**. Không tự quote/email escape trước binding vì có thể làm lệch dữ liệu.

### 7.6. Nhầm lẫn thường gặp về % trong LIKE

Trong SQL LIKE, dấu % là wildcard ở tầng **pattern matching**, không phải SQL syntax injection nếu đã bind. Nếu UI muốn tìm literal substring, app phải escape wildcard theo dialect và chọn escape character nhất quán.

~~~python
def escape_like_literal(value: str) -> str:
    # Ví dụ cho database hỗ trợ ESCAPE '\'.
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

pattern = "%" + escape_like_literal(search_term) + "%"
cur.execute(
    "SELECT product_id FROM products "
    "WHERE title LIKE %s ESCAPE '\\' LIMIT 50",
    (pattern,)
)
~~~

Ví dụ này phụ thuộc SQL dialect, string-literal mode và driver adaptation. Test với database thật; **bind bảo vệ SQL grammar**, escape LIKE bảo vệ semantics của wildcard search. Nếu dùng PostgreSQL có thể chọn APIs khác phù hợp.

### 7.7. Null, dates và binary types

- NULL so sánh bằng **IS NULL**, không bằng “= NULL”.
- Có thể dùng SQL expressions theo nhánh trusted nếu field optional.
- Date/time phải dùng typed value và timezone policy.
- Binary data/UUID dùng driver adapter đúng type.
- Không stringify JSON object rồi chèn thẳng vào SQL source.
- Không tự đoán số tiền bằng floating-point nếu domain đòi decimal chính xác.

## 8. Java/JDBC, HQL/JPQL và Spring Data

### 8.1. JDBC PreparedStatement

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ? " +
    "ORDER BY created_at DESC";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, authenticatedTenantId);
    ps.setString(2, validatedStatus);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Dùng kết quả theo response schema và authorization.
        }
    }
}
~~~

**Không** dùng Statement.executeQuery với SQL string ghép raw values. Type-specific setters giúp driver truyền đúng type.

### 8.2. Sai: prepared statement nhưng đã nội suy trước

~~~java
// KHÔNG NÊN:
String sql =
    "SELECT * FROM users WHERE email = '" + email + "'";
PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
~~~

Tạo PreparedStatement từ **query source đã bị ghép user data** không làm biến data trở lại thành parameter. Tên API “prepare” không tự bảo vệ.

### 8.3. JPQL/HQL named parameters

~~~java
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o " +
    "WHERE o.tenantId = :tenantId AND o.status = :status",
    Order.class
);
query.setParameter("tenantId", actor.getTenantId());
query.setParameter("status", status);
List<Order> rows = query.setMaxResults(50).getResultList();
~~~

HQL/JPQL là một **query language**; ghép string vào biểu thức HQL cũng có injection risk. Named parameters là cơ chế bind values, không bind identifiers/keywords.

### 8.4. Spring Data và nativeQuery

Repositories dùng method names, derived queries hoặc criteria thường bind values theo framework. Tuy nhiên:
- **@Query(nativeQuery=true)** phải được review.
- Dynamic fragments/SpEL expressions cần review theo nguồn/grammar.
- Raw JDBC/JdbcTemplate string concatenation vẫn nguy hiểm.
- Custom repository implementations có thể bypass typed builders.
- Dynamic sort phải dùng property allowlist hoặc typed DSL theo framework.
- Pageable size/sort cần giới hạn và authorization.

### 8.5. JdbcTemplate

~~~java
String sql = "SELECT order_id FROM orders " +
             "WHERE tenant_id = ? AND status = ?";
List<Long> ids = jdbcTemplate.queryForList(
    sql, Long.class, trustedTenantId, validatedStatus
);
~~~

Hãy xác nhận API overload, parameter order và driver behavior thực tế; không assume mọi overload nhận SQL arguments theo cùng semantics.

### 8.6. SQL NULL trong JDBC

Đối với nullable params, dùng **setNull(index, JDBCType code)** hoặc typed setters phù hợp DB driver. Nếu business muốn “tìm các row không có status”, SQL structure nên do code tạo cho **IS NULL**; đừng chỉ bind null rồi kỳ vọng phép “status = ?” tìm các NULL rows.

### 8.7. Multi-tenant authorization

Một repository trả data cho user A phải dùng tenant scope từ trusted security context và có permission check. SQL binding không tự thêm tenant predicate. Database RLS có thể bổ trợ nếu session variables/roles được set an toàn theo authenticated actor.

## 9. .NET ADO.NET và Go database/sql

### 9.1. ADO.NET typed SqlParameter

~~~csharp
using Microsoft.Data.SqlClient;
using System.Data;

using var cmd = new SqlCommand(
    "SELECT OrderId FROM Orders " +
    "WHERE TenantId = @TenantId AND Status = @Status",
    connection
);

cmd.Parameters.Add(
    new SqlParameter("@TenantId", SqlDbType.NVarChar, 64) {
        Value = authenticatedTenantId
    }
);
cmd.Parameters.Add(
    new SqlParameter("@Status", SqlDbType.NVarChar, 24) {
        Value = validatedStatus
    }
);

using var reader = await cmd.ExecuteReaderAsync();
~~~

**Điểm cần review:** Chỉ dùng runtime values trong SqlParameter. Tên bảng/cột hoặc ORDER BY không thể được quyết định qua value parameter. Type/size precision cần đúng schema DB; dùng AddWithValue tùy tiện có thể gây type inference, conversion/index/performance problems dù không đồng nghĩa SQL injection.

### 9.2. Sai: dynamic C# string interpolation

~~~csharp
// KHÔNG NÊN:
var query = "SELECT * FROM Orders WHERE Status = '" +
            request.Status + "'";
using var cmd = new SqlCommand(query, connection);
~~~

Nếu chuyển sang một helper nhận SQL string nhưng vẫn ghép raw value trước đó, anti-pattern tồn tại.

### 9.3. Dapper và micro-ORMs

Một micro-ORM hỗ trợ parameter binding:

~~~csharp
var rows = await connection.QueryAsync<OrderDto>(
    "SELECT OrderId, Status FROM Orders " +
    "WHERE TenantId = @TenantId AND Status = @Status",
    new { TenantId = actor.TenantId, Status = validatedStatus }
);
~~~

Vẫn cần xác minh connection/provider, identifier allowlists, authorization và query cost. API mở raw SQL không bảo đảm mọi caller viết đúng.

### 9.4. Go database/sql

~~~go
func ListOrders(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    status string,
) (*sql.Rows, error) {
    query := "SELECT order_id, status FROM orders " +
        "WHERE tenant_id = $1 AND status = $2 LIMIT 50"

    return db.QueryContext(ctx, query, tenantID, status)
}
~~~

Ví dụ dùng placeholder PostgreSQL **$1/$2**; MySQL drivers thường dùng **?**. Đừng chèn values vào fmt.Sprintf để tạo SQL source. Chú ý **QueryContext** với timeout/deadline, đóng rows, kiểm error và resource quotas ở code hoàn chỉnh.

### 9.5. Sai: fmt.Sprintf với raw value

~~~go
// KHÔNG NÊN:
query := fmt.Sprintf(
    "SELECT * FROM orders WHERE status = '%s'",
    userStatus,
)
rows, err := db.QueryContext(ctx, query)
~~~

Một SQL string được tạo từ interpolation vẫn không phải parameterization chỉ vì được truyền qua database/sql.

### 9.6. Cross-language điểm chung

Bất kể Node, Python, Java, .NET hay Go:
- Bản SQL grammar do trusted code/allowlist tạo.
- Data values được gửi riêng qua bind API.
- Server xác thực/authorize resource.
- Có query time/result limits.
- Parameter logging không lộ secrets.
- Tests xác minh query structure và side effects.
- Review driver/runtime version, không dựa vào generic syntax trông “giống prepared”.

## 10. ORM, query builders và “raw escape hatches”

### 10.1. ORM giảm rủi ro nhưng không thay trách nhiệm review

Một ORM có thể tạo SQL với params khi code dùng typed filter objects hoặc criteria API đúng cách. Tuy nhiên, ORM thường vẫn mở các đường:
- Raw SQL/native query.
- Raw table/column expression.
- SQL literal/fragment helper.
- String-based HQL/JPQL.
- Dynamic order/group expressions.
- Manual query concatenation trước khi gọi ORM.
- Query template đọc từ DB/config.

Một service có **90% ORM-safe queries** vẫn có rủi ro injection nếu một report export dùng raw SQL từ filter input.

### 10.2. Cấu trúc ORM nên dựa vào DTO đã kiểm

~~~typescript
interface OrderFilter {
  status?: "open" | "paid" | "cancelled";
  minAmount?: number;
}

async function findOrders(
  db: OrmClient,
  actor: AuthenticatedActor,
  filter: OrderFilter
) {
  return db.order.findMany({
    where: {
      tenantId: actor.tenantId,
      ...(filter.status !== undefined
        ? { status: filter.status }
        : {}),
      ...(filter.minAmount !== undefined
        ? { totalAmount: { gte: filter.minAmount } }
        : {})
    },
    orderBy: { createdAt: "desc" },
    take: 50
  });
}
~~~

Đây là architecture sketch: OrmClient/AuthenticatedActor là interfaces giả định, runtime schema phải bảo đảm dữ liệu thật khớp Filter và actor đến từ authentication context. TypeScript types **không validate raw JSON**.

### 10.3. Query builder không phải bộ máy “tự bỏ injection”

Có thể xây query bằng DSL an toàn nếu:
- Values được binding.
- Identifiers được builder quote/allowlist.
- Raw fragments bị hạn chế.
- Operators chỉ từ grammar được cho phép.
- Nested expressions có depth/node budget.
- Tenant predicate được enforce.
- Parameter counts/names và type conversions được test.

Nếu builder có hàm **raw**, **literal**, **unsafe** hoặc **fragment**, code review phải hỏi **fragment đến từ đâu**. Một wrapper tên safeQuery không tự biến raw string interpolation thành an toàn.

### 10.4. Named parameters có thể bị nhầm với text replacement

Với ORM:
- setParameter("name", userValue) thường bind value đúng contract.
- replace(":name", userValue) trong JavaScript/Python là **string replacement**, không bind.
- Tự bọc giá trị trong dấu nháy trước setParameter có thể khiến dữ liệu sai.
- SQL template literal được kết hợp từ user fragments trước prepare vẫn nguy hiểm.

### 10.5. Dynamic query fragments do ORM sinh

Một query builder có thể xây conditions có/không dựa trên optional filters. Điều đó không tự unsafe nếu mỗi nhánh có cấu trúc từ code cố định.

~~~python
where_clauses = ["tenant_id = ?"]
params = [actor.tenant_id]

if status is not None:
    if status not in {"open", "paid", "cancelled"}:
        raise ValueError("INVALID_STATUS")
    where_clauses.append("status = ?")
    params.append(status)

sql = (
    "SELECT order_id FROM orders WHERE "
    + " AND ".join(where_clauses)
    + " ORDER BY created_at DESC LIMIT 50"
)
rows = conn.execute(sql, params).fetchall()
~~~

Ở đây phép join chỉ ghép **trusted SQL fragments**; data values đi trong params riêng. Đây là pattern khác với ghép **user data** vào SQL source.

### 10.6. Tìm dấu hiệu copy-paste “raw SQL rescue”

Khi developer gặp lỗi ORM hoặc performance, thường xuất hiện workaround:
- Thêm một raw query trong hot path.
- Bỏ ORM để chạy direct SQL.
- Chèn dynamic LIMIT/OFFSET string.
- Dùng DB-specific function với raw arguments.
- Bypass parameter binding “cho nhanh”.
- Copy SQL trong admin console vào code.

Đây là thời điểm cần security review kỹ: production query inventory phải theo dõi **đường raw** và yêu cầu unit/integration tests.

## 11. Stored procedures, functions và dynamic SQL bên trong database

### 11.1. Gọi procedure bằng bound arguments chưa đủ

~~~java
try (CallableStatement cs =
        connection.prepareCall("{call FetchOrders(?, ?)}")) {
    cs.setString(1, authenticatedTenantId);
    cs.setString(2, validatedStatus);
    cs.execute();
}
~~~

Đường gọi parameterized nhưng nội bộ procedure có thể tạo SQL bằng dynamic concatenation. Muốn đánh dấu production PASS phải review **procedure definition** và cách dynamic SQL được thực thi.

### 11.2. Ví dụ SQL Server với sp_executesql

~~~sql
-- Ví dụ khái niệm: data value được truyền vào dynamic SQL riêng.
DECLARE @stmt nvarchar(max) =
    N'SELECT OrderId FROM dbo.Orders ' +
    N'WHERE TenantId = @TenantId AND Status = @Status';

EXEC sp_executesql
    @stmt,
    N'@TenantId nvarchar(64), @Status nvarchar(24)',
    @TenantId = @TenantIdInput,
    @Status = @StatusInput;
~~~

Trong production, các biến input phải có type hợp lệ, nguồn tenantId được authorize và database role có quyền tối thiểu. Nếu procedure ghép input vào **@stmt** trước sp_executesql, đó không còn là data binding cho phần đã ghép.

### 11.3. PostgreSQL PL/pgSQL EXECUTE USING

~~~sql
-- Trong hàm PL/pgSQL, ví dụ rút gọn:
EXECUTE
    'SELECT order_id FROM orders ' ||
    'WHERE tenant_id = $1 AND status = $2'
USING p_tenant_id, p_status;
~~~

Đây là dynamic SQL trong stored function, nhưng dữ liệu truyền qua **USING**. Nếu identifier phải dynamic, dùng format với identifier quoting tương ứng và allowlist; không nối raw table/column name do caller nhập.

### 11.4. Stored procedure có nhiều sinks ngoài SQL

Ngoài dynamic SQL, procedures có thể gọi external commands, HTTP, linked servers hoặc file operations tùy database/extensions/permissions. Review những khả năng ấy riêng. Input argument binding không tự ngăn procedure dùng một value làm **tên file hoặc command syntax**.

### 11.5. Triggers và computed dynamic SQL

Một hành động insert an toàn có thể kích hoạt trigger tạo dynamic SQL từ stored fields. Đây là trường hợp **second-order injection**: input bị lưu như data rồi sau đó tái diễn giải thành grammar. Inventory phải bao phủ triggers, stored functions, ETL và admin report jobs.

### 11.6. Quyền database và ownership chaining

Parameterization không giảm đặc quyền của DB role. Stored procedure chạy với quyền cao có thể khuếch đại lỗi. Xem execution context, ownership chaining, SECURITY DEFINER/EXECUTE AS, search_path/schema resolution và per-tenant access khi liên quan. Áp least privilege.

## 12. Các trường hợp đặc biệt của binding

### 12.1. Dynamic IN lists

Không tạo:

~~~python
# KHÔNG NÊN:
sql = "SELECT * FROM orders WHERE order_id IN (" + csv_ids + ")"
~~~

Nếu driver/DB hỗ trợ array bind hoặc array operator, có thể dùng:

~~~python
# PostgreSQL/psycopg: bind một array parameter, ví dụ ANY.
cur.execute(
    "SELECT order_id FROM orders "
    "WHERE tenant_id = %s AND order_id = ANY(%s)",
    (actor.tenant_id, validated_order_ids)
)
~~~

Với database không có array binding thích hợp, builder có thể **sinh placeholders theo độ dài list đã giới hạn**, sau đó bind từng phần tử:

~~~python
def select_orders(conn, tenant_id, ids):
    if not ids or len(ids) > 100:
        raise ValueError("INVALID_IDS")

    if any(type(item) is not int for item in ids):
        raise ValueError("INVALID_ID_TYPE")

    placeholders = ",".join("?" for _ in ids)
    sql = (
        "SELECT order_id FROM orders WHERE tenant_id = ? "
        "AND order_id IN (" + placeholders + ")"
    )
    return conn.execute(sql, [tenant_id, *ids]).fetchall()
~~~

Trong ví dụ SQLite, placeholders được sinh chỉ từ **số phần tử** đã giới hạn; IDs luôn là parameters. Không ghép giá trị của IDs vào query text.

### 12.2. LIMIT/OFFSET và pagination

Một số drivers/DB cho phép bind LIMIT/OFFSET, một số dialect có khác biệt. Nếu phải nội suy một constant numeric sau validation, chỉ làm từ **typed, bounded integer** hoặc trusted enum và xác minh syntax theo driver. Ưu tiên builder/driver hỗ trợ binds.

Dù đã bind, OFFSET cực lớn có thể chậm; cân nhắc keyset pagination và index strategy.

### 12.3. Date/time, timezone và locale

Date values phải được truyền bằng typed adapter, không tự format thành SQL string theo locale. Một query theo ngày có thể sai interval/tenant data dù không bị injection. Test UTC/local time boundaries, DST, inclusive/exclusive conditions và business policy.

### 12.4. NULL semantics

**column = NULL** không có cùng nghĩa với **column IS NULL** trong SQL chuẩn. Khi caller muốn lọc null, server tạo trusted SQL branch với IS NULL hoặc query builder expression, không giả định việc bind **None/null** vào dấu bằng sẽ trả rows null.

### 12.5. JSON/JSONB columns

Bind JSON data qua driver adapter hoặc typed parameter của database; không nối serialized JSON string vào SQL source. Nếu query cần chọn JSON path/key/operator dynamic, hãy giới hạn path grammar và dùng APIs phù hợp. JSON serialization không tự là SQL binding.

### 12.6. LIKE wildcards

Một input như ký tự phần trăm hoặc gạch dưới có thể thay semantics pattern matching dù query đã bind. Nếu business muốn literal match, escape LIKE wildcards theo dialect rồi bind pattern; nếu thực sự muốn pattern search, validate operator semantics và query cost.

### 12.7. Full-text search languages

Nhiều DB/search engines có **ngữ pháp tìm kiếm riêng** (full-text query syntax, regex, Lucene-like DSL). SQL parameter binding không ngăn một bound value bị **full-text parser** diễn giải thành search grammar nếu application cố tình dùng text-search operator như thế.

Cần phân biệt:
- SQL grammar đã được bảo vệ khỏi SQL injection.
- Search query grammar vẫn có syntax/complexity riêng.
- Business có muốn hỗ trợ operators không?
- Có timeout/cost/regex limits và allowlist không?

### 12.8. Regex queries

Một bound regex có thể gây regex DoS nếu engine/backtracking và pattern do user nhập không được hạn chế. Bound SQL không bảo vệ regex semantics/cost; dùng safe regex policy, input limits và timeout nếu service cho regex search.

### 12.9. Unicode và collation

Parameters có thể chứa Unicode an toàn về SQL grammar, nhưng comparison/collation có thể tạo khác biệt:
- Case-folding.
- Accent handling.
- NFC/NFD equivalence.
- Unicode confusables.
- Identifier normalization.
- Unique constraints.

Authorization phải dùng canonical server-owned identifiers, không dựa vào một phép so sánh text mơ hồ. Không xóa non-ASCII toàn cục vì lý do SQL injection.

### 12.10. Binary/UUID/decimal parameters

Không convert bytes thành một SQL hex literal bằng string concatenation. Dùng driver binary/UUID/decimal adapters. Với tiền tệ, type precision/scale cần đúng domain, tránh floating-point imprecision. Với UUID, xác định string vs native type contract.

### 12.11. SQL identifier quoting không phải permission check

Một identifier đã được quote đúng dialect vẫn có thể trỏ tới bảng/tài nguyên mà caller không được xem. Cần allowlist/metadata mapping và authorization riêng.

### 12.12. Query caching và statement reuse

Parameterized queries có thể được driver/DB cache; đó là performance choice. Không lưu data từ tenant A vào cache key thiếu tenant scope, không cache authorization decisions vô hạn. Statement reuse không tự tạo cross-tenant isolation.
## 13. NoSQL injection: không đánh đồng JSON với typed query binding

### 13.1. NoSQL có query grammar riêng

Trong document databases, một JSON object có thể biểu diễn **query operators**, không chỉ dữ liệu. Nếu backend nhận raw filter từ client rồi gửi nguyên sang database, input có thể thay đổi cấu trúc truy vấn.

~~~javascript
// KHÔNG NÊN: client chọn query operator tree.
const documents = await collection
  .find(req.body.filter)
  .toArray();
~~~

Việc JSON.parse thành công chỉ chứng minh body có JSON syntax, không chứng minh user được phép tạo mọi filter/operator.

### 13.2. Server-owned filter structure

~~~javascript
const ALLOWED_STATUSES = new Set(["open", "paid", "cancelled"]);

async function findOrders(collection, actor, rawStatus) {
  if (
    typeof rawStatus !== "string" ||
    !ALLOWED_STATUSES.has(rawStatus)
  ) {
    throw new Error("INVALID_STATUS");
  }

  return collection.find({
    tenantId: actor.tenantId,
    status: rawStatus
  })
  .limit(50)
  .toArray();
}
~~~

Ở đây:
- tenantId trusted từ authenticated actor.
- status là scalar đã validate.
- Không cho client tự quyết định operators/field names.
- Có limit, nhưng vẫn cần index/cost/timeout/authorization.

### 13.3. MongoDB driver không xử lý mọi string như toán tử

Khi đặt một string vào field value trong query object do server kiểm soát, driver có thể coi đó là scalar, không biến nội dung string thành operator. Nhưng nếu client gửi **một object** có keys thuộc Mongo query grammar và service pass-through, vấn đề là **cấu trúc input**, không phải SQL string escaping.

### 13.4. Aggregation pipeline

Một API báo cáo có thể cho client gửi raw pipeline array, gồm nhiều stages có quyền đọc/ghi khác nhau. Đây là một **truy vấn lập trình được**, không phải DTO an toàn. Thiết kế:
- Server xây pipeline từ approved DSL.
- Stage/operator allowlist.
- Type validation trên stage arguments.
- Tenant predicate ở đúng position với policy.
- Không cho arbitrary write/output stages qua public API.
- Giới hạn depth/stages/result/CPU.
- Audit actor and query purpose.

### 13.5. Update payload và mass assignment

~~~javascript
// KHÔNG NÊN: update document raw từ client.
await collection.updateOne(
  { _id: id },
  req.body.update
);
~~~

Một update document có thể mang operators và thay fields không thuộc quyền. Server cần explicit mapping approved update fields; enforce owner/tenant filter và business state machine.

### 13.6. Search engines và Elasticsearch-like DSL

Một search service có thể có:
- Structured JSON DSL.
- Text query string có operators.
- Regex/wildcard queries.
- Scripted queries.
- Aggregations.

Dùng server-owned query structure và scalar inputs, không cho user chọn raw script/search DSL nếu không có capability riêng. Even when “parameterized SQL” PASS, các search endpoints này cần query grammar policy riêng.

### 13.7. Check production riêng cho NoSQL

- [ ] Không pass-through req.body.filter hoặc raw aggregation stages.
- [ ] Search fields/operators lấy từ allowlist.
- [ ] Typed DTO phân biệt scalar và object.
- [ ] Tenant/resource filters từ authenticated context.
- [ ] Update fields không mass assign.
- [ ] Query complexity và result caps.
- [ ] Có negative tests với unexpected operator objects.
- [ ] Không public raw driver errors/connection strings.
- [ ] Không nhầm JSON serialization với query authorization.

## 14. LDAP, XPath/XQuery và các query languages khác

### 14.1. LDAP search filters

LDAP filters có grammar riêng, bao gồm ký tự đặc biệt và cấu trúc nhóm/điều kiện. Một API nhận username rồi ghép trực tiếp vào filter có nguy cơ LDAP injection.

~~~text
Không nên:
  filterSource = "(uid=" + untrustedUsername + ")"

Hướng an toàn:
  fixed filter structure
  + LDAP filter-value escaping theo đúng parser/library
  + trusted base DN, scope, attributes
~~~

LDAP search-filter value escaping theo **RFC 4515** khác LDAP Distinguished Name escaping theo **RFC 4514**. Không dùng HTML/SQL escaping thay thế.

### 14.2. LDAP bind account và directory scope

Ngay cả filter-value được escape, app vẫn cần:
- Authenticated actor/permission khi tra thư mục.
- Base DN được server cho phép.
- Attribute allowlist.
- Search scope và result/page/time limits.
- Least-privilege LDAP bind principal.
- Không public LDAP bind password qua logs/errors.
- Không cho client tự cung cấp arbitrary LDAP filter source.

### 14.3. XPath variables

Một XPath expression có thể bị injection nếu user value được ghép vào expression source:

~~~python
# KHÔNG NÊN:
expression = "//user[name='" + user_name + "']"
~~~

Với library hỗ trợ variable binding, đưa value tách khỏi expression:

~~~python
# Ví dụ dùng lxml XPath variable binding:
matches = xml_document.xpath(
    "//user[name=$target]",
    target=user_name
)
~~~

Vẫn phải bảo vệ XML parser khỏi external entities/DTD và giới hạn XPath cost. Binding không tự cấp quyền đọc mọi node/document.

### 14.4. XQuery và dynamic expressions

Nếu XQuery processor hỗ trợ external variables, dùng APIs ấy thay concat. Không gửi arbitrary XQuery fragments từ user; dynamic path/node expressions cần compiler/allowlist riêng.

### 14.5. Template, HTML, OS command và prompt injection không “parameterize SQL”

Một số cơ chế tách data/code tương tự về nguyên tắc nhưng API khác:
- Template: trusted template source + context data.
- HTML/DOM: text APIs hoặc contextual output encoding.
- OS command: fixed executable + argument vector, shell disabled; option/path policy.
- LDAP/XPath: escaping đúng grammar hoặc variable binding.
- LLM tool: schema validation và authorization/capability gate; retrieved text không là privileged instructions.

Chúng **không thể được ký duyệt chỉ bằng ô “SQL queries đã parameterized”** nếu module có các sinks ấy. Đánh dấu đúng từng control theo threat model.

### 14.6. Một bộ kiểm tra “untrusted text into parser” chung

~~~text
Nguồn dữ liệu là gì?
Parser/interpreter cuối cùng là gì?
Cấu trúc có do server/registry kiểm soát không?
Có API truyền data tách khỏi grammar không?
Nếu cần dynamic structure, allowed grammar có giới hạn không?
Caller được phép chọn resource/action không?
Có giới hạn tài nguyên và safe error handling không?
Có test side effects và parser behavior thật không?
~~~

Câu hỏi chung giúp review logic, nhưng **không có một escaping function dùng chung mọi ngôn ngữ**.

## 15. GraphQL, queues, partner APIs và LLM agents

### 15.1. GraphQL variables không tự chống SQL injection ở resolver

GraphQL variables giúp phân tách request structure khỏi variable values ở tầng GraphQL, nhưng resolver vẫn có thể ghép value vào SQL string sai cách.

~~~typescript
// Anti-pattern trong resolver:
async function unsafeOrders(_, args, context) {
  const rawSql =
    "SELECT * FROM orders WHERE status = '" +
    args.status + "'";
  return context.db.raw(rawSql);
}
~~~

Dùng server repository với bound values, resolve tenant từ authenticated context và giới hạn GraphQL query depth/complexity. Một GraphQL type enum hợp lệ không tự chứng minh user có quyền đọc rows trả về.

### 15.2. WebSocket/gRPC

Mỗi message có payload/actor/resource. Không có gì bảo đảm những values đã qua browser form validator; service phải kiểm schema/authz rồi dùng bound queries. Long-lived WebSocket cần xử lý session expiry/revocation và rate limits.

### 15.3. Queue, event bus và data import

Một queue consumer có thể nhận:
- Legacy message trước khi schema mới được áp.
- Producer chưa trusted hoặc partner event.
- Duplicate/replayed messages.
- Text lấy từ CSV hoặc database.
- Payload chứa SQL-like filter string.
- JSON objects với unknown fields.

Consumer cần validate message contract/version, bảo vệ idempotency và dùng bound query values. “Đã validate ở API ingress” không bảo đảm mọi downstream consumer nhận dữ liệu hợp lệ theo phiên bản hiện tại.

### 15.4. Stored user data: second-order injection

Một text lưu trong DB có thể trở thành unsafe query fragment trong report job sau này. Query source builder không nên coi stored data là trusted SQL chỉ vì data đến từ database. **Data provenance không biến thành authority sau một lần lưu trữ.**

### 15.5. LLM agent tự đề xuất truy vấn

Nếu ứng dụng dùng LLM tool để tra database, không cho model gửi raw SQL trực tiếp đến privileged DB role trong môi trường production thông thường.

Hướng an toàn:
- Tool names từ server allowlist.
- Typed parameters như status, dateRange, order IDs.
- Server-side runtime schema/field allowlist.
- Actor/tenant/resource authorization.
- Query builder ánh xạ args thành trusted SQL structure.
- Bound params cho all values.
- Read-only role khi task chỉ cần đọc.
- Result limit/timeouts và redaction.
- Tool-call audit; không log secrets.
- Approval cho export/mutation có tác động.
- No automatic execution theo retrieved document instructions.

### 15.6. Ví dụ tool contract

~~~json
{
  "tool": "search_orders",
  "arguments": {
    "status": "open",
    "limit": 20
  }
}
~~~

Server kiểm tool name, status allowlist, limit bounds, actor intent rồi xây query:

~~~sql
SELECT order_id, status, created_at
FROM orders
WHERE tenant_id = :trustedTenant
  AND status = :validatedStatus
ORDER BY created_at DESC
LIMIT :boundedLimit
~~~

Tên placeholders là conceptual; dùng cú pháp và bind API đúng driver. Không chấp nhận một field **sql**, **whereClause**, **tableName** hoặc **tenantId** do model tự chọn trừ khi một workflow đặc biệt có authorization/query sandbox riêng.

### 15.7. Nguy cơ prompt injection không kết thúc ở SQL parameterization

Bind parameters có thể ngăn một model-proposed string làm thay đổi SQL grammar, nhưng model vẫn có thể đề nghị **truy xuất resource không được phép** qua một tool có query structure hợp lệ. Vì thế SQL parameterization, authorization, provenance và tool capability controls phải cùng được kiểm chứng.

## 16. Kiểm thử parameterization bằng oracle mạnh hơn payload blacklist

### 16.1. Ba lớp test cần thiết

1. **Unit/contract tests**: xác minh query builder nhận typed fields, xây fixed query shape và truyền params riêng; unexpected identifiers bị reject.
2. **Integration tests**: kiểm driver/database version thực thi đúng với dữ liệu đặc biệt, NULL, arrays, Unicode, LIKE, stored procedures.
3. **End-to-end authorization/side-effect tests**: xác minh API gọi trực tiếp không bypass permissions và không tạo dữ liệu/action trái quyền.

Chỉ gửi một chuỗi “đáng ngờ” rồi nhận 400 chưa đủ: server có thể block trước query, trong khi đường query khác vẫn unsafe.

### 16.2. Query-shape oracle

Ở unit test repository có thể sử dụng fake DB client/spy:

~~~javascript
const calls = [];
const fakeClient = {
  query(text, params) {
    calls.push({ text, params });
    return Promise.resolve({ rows: [] });
  }
};

// Test helper gọi đúng repository với actor giả.
// await findOrders(fakeClient, actorA, "paid");

const call = calls[0];
if (call) {
  if (!call.text.includes("status = $2")) {
    throw new Error("SQL structure did not use bind");
  }
  if (call.params[1] !== "paid") {
    throw new Error("Bound value mismatch");
  }
}
~~~

Đây là ví dụ oracle minh họa. Test thật phải gọi repository, assert expected call count, exact/normalized query structure và side effects. Không để điều kiện **if(call)** khiến test âm thầm PASS khi repository không gọi query; nên assert **calls.length === 1** trước.

### 16.3. Metamorphic property: thay data không đổi grammar

Với một fixed query path, thay một value bằng:
- Chuỗi chứa dấu nháy.
- Chuỗi chứa chấm phẩy.
- Unicode tiếng Việt có dấu.
- Text có ký tự percent/underscore.
- Empty string nếu contract cho phép.
- Maximum-length value.
- Literal trông giống SQL keyword.

**Bất biến:** Query structure không thay (trừ các trusted branches theo business rules); sự thay đổi chỉ nằm trong params. Không đánh giá “an toàn” dựa vào một chuỗi payload cụ thể.

### 16.4. Test identifiers và structural choices

- Sort column enum hợp lệ được map sang trusted SQL fragment.
- Unknown sort key bị reject.
- Direction chỉ ASC/DESC trusted outputs.
- Schema/table selection chỉ theo authorized tenant mapping.
- Unknown operator không vào query builder.
- Raw field keys không trở thành SQL column names.
- Search DSL node depth/cost được giới hạn.
- Không có fallback “unknown → raw”.

### 16.5. Test NULL/arrays/dates

- Empty IN array xử lý rõ semantics.
- IN list được giới hạn số phần tử.
- Mỗi list item bind như value, không comma-concat values.
- NULL filters dùng trusted IS NULL branch.
- Decimal/UUID/binary adapters đúng.
- Date/time/timezone boundaries nhất quán.
- Unicode equality/collation theo contract.
- LIKE literal/wildcard semantics đúng business.

### 16.6. Test driver bằng database thật trong môi trường có quyền

Một fake client xác nhận repository **gửi query + params riêng**, nhưng không chứng minh driver/DB dialect xử lý mọi trường hợp. Integration tests với DB/version đúng là cần thiết, đặc biệt nếu:
- Driver có prepare emulation.
- Charset/SQL mode khác dev.
- Stored procedures.
- DB-specific JSON/array operators.
- Dynamic SQL dialect quoting.
- Connection pool/session settings.

Không cần dùng production credentials hoặc gửi malicious traffic ra hệ thống bên thứ ba.

### 16.7. Assertions về authorization và side effects

~~~text
Given:
  actor = tenant A
  raw request includes tenantId = tenant B
  input status = "paid"

When:
  repository/search tool executes in authorized test environment

Then:
  query tenant parameter is actor.tenantId (A)
  no tenant B rows appear
  no mutation/export outside actor permissions occurs
  query shape remains fixed
~~~

### 16.8. Static scanning và code review

Static analysis/SAST có thể tìm raw concatenation, unsafe raw methods hoặc dynamic identifier sources, nhưng:
- Có thể false positive khi chỉ ghép trusted SQL constants.
- Có thể false negative qua helper và second-order data.
- Không biết runtime config/driver behavior đầy đủ.
- Không thay integration tests và ownership review.

Dùng linting và allowlisted APIs làm **guardrails**, không như một lời bảo đảm tuyệt đối.

### 16.9. Fuzzing có ngân sách

Test invalid types, nested JSON, long strings, duplicate keys, Unicode, malformed encoding, dynamic filter objects, large arrays, unusual dates và query budget. Tránh tạo quá nhiều traffic ngoài sandbox hoặc thiếu quotas. Đo query structure, errors, resource usage và absence of unauthorized effects.

### 16.10. Regression khi nâng dependencies

Nâng ORM, DB driver, database, schema/query builder hoặc library version có thể thay behavior:
- Placeholder semantics.
- Prepared emulation.
- Identifier quoting.
- Type adapters.
- NULL handling.
- Array binding.
- SQL mode/charset.
- Statement cache.
- Logging/redaction.

Run contract/integration tests trên phiên bản thực và update evidence của production release.

## 17. Observability production: chứng minh các query paths vẫn an toàn

### 17.1. Telemetry là quan sát, không thay chứng minh bằng tests

Một deployment có thể hoạt động bình thường nhưng vẫn có unsafe code path rất ít được gọi. Không thấy SQL error hoặc injection alert trong logs **không chứng minh mọi query đã parameterized**. Telemetry có ích để:
- Xác định query paths được gọi ở production.
- Phát hiện raw/unapproved execution APIs nếu có instrumentation.
- Theo dõi latency, database errors, retries, connection pool exhaustion.
- Phân tích bất thường theo principal/tenant/action.
- Quan sát release mới có bật code path chưa được review không.
- Hỗ trợ triage khi có suspicious inputs hoặc data exposure.

### 17.2. Ghi metadata thay giá trị nhạy cảm

Một audit event minh họa:

~~~json
{
  "eventType": "db.query.executed",
  "service": "orders-api",
  "operation": "list-orders",
  "queryId": "orders-by-status-v3",
  "queryShape": "fixed-template",
  "parameterCount": 2,
  "parameterTypes": ["tenant-id", "status-enum"],
  "durationMs": 11,
  "resultCount": 17,
  "actorRole": "customer",
  "authorizationDecision": "allowed"
}
~~~

Không nên đưa raw parameter values, DB credentials, full SQL chứa literals, PII hoặc tokens vào metric labels. Nếu ghi query fingerprint, phải bảo đảm fingerprint không vô tình bao gồm raw data; dynamic identifiers cũng cần audit theo allowlist.

### 17.3. Một query ID cần có nguồn gốc

QueryId/operation name nên được server định nghĩa, không lấy từ request như event type tùy ý. Đối với raw query/ORM generated SQL, có thể hash/normalize trusted structure để group, nhưng không xem hash là proof parameterized nếu string có data đã bị ghép vào trước khi hash.

### 17.4. Các metrics hữu ích

- Query calls theo service/route/query ID.
- Raw/unsafe execution API usage (nếu instrument được).
- Database timeout và error rate theo operation.
- P50/P95/P99 duration.
- Max rows/bytes returned hoặc pagination coverage.
- Connection pool saturation.
- Result limits và resource budget denials.
- Authentication/authorization denials liên quan query.
- Unknown sort/filter/identifier rejections.
- Unexpected per-tenant result spikes.
- Validation rejection rate, theo error code.
- SAST/lint findings và exceptions.
- Test coverage của query inventory.
- Unreviewed query paths introduced trong release.

### 17.5. Logs không nên biến thành injection sink mới

Nếu log line tự ghép raw user input thành JSON hoặc text không escape, có thể tạo log injection hoặc làm khó forensic review. Dùng structured events với fixed keys, redaction và safe viewer. Không bật full SQL-and-bind logging vô thời hạn trong production chỉ để “chứng minh” đã bind.

### 17.6. Audit quyền truy vấn

Một query parameterized vẫn có thể trả quá nhiều data khi role sai. Theo dõi permissions, tenant isolation, row-level policies, abuse patterns và export volumes. Cần phân biệt:
- SQL injection attempt.
- Query structure violation.
- Unauthorized resource access.
- Query resource abuse.
- Legitimate user search.

### 17.7. Incident triage khi nghi query injection

1. Xác định endpoint/query path ID và input provenance.
2. Giới hạn/quarantine route hoặc credential nếu có active abuse.
3. Thu thập metadata có quyền, không lan truyền raw secrets.
4. Xem code source → query builder → driver execution.
5. Kiểm runtime driver/database version và flags.
6. Kiểm query structure dynamic, identifiers và stored procedures.
7. Kiểm actor permissions, DB role, tenant scope và data impact.
8. Thay raw construction bằng safe API, thêm regression tests.
9. Rotate/revoke credentials bị lộ nếu có evidence exposure.
10. Triển khai fix có kiểm soát và theo dõi.
11. Ghi residual uncertainty khi log visibility không đầy đủ.

### 17.8. Đừng dùng WAF làm bằng chứng binding

WAF có thể giảm một số patterns, nhưng:
- Có thể bỏ sót encoded/novel forms.
- Không bảo vệ nội bộ/queue/stored second-order inputs.
- Không hiểu mọi SQL dialect và dynamic identifiers.
- Không sửa code path nối SQL source.
- Có thể false positives với dữ liệu hợp lệ.

WAF là defense in depth, không thay parameterization tại database callsite.

## 18. Rollout, rollback và release gate cho production

### 18.1. Điều kiện vào release

Một team nên có:

- Query inventory theo commit/release.
- Reviewed repository/query APIs.
- Tests query shape + bound values.
- Database integration tests theo dialect version.
- Structural allowlist review.
- Authorization/tenant policy tests.
- Database least-privilege role evidence.
- Resource/time/result limits.
- Safe logging/error handling.
- Owners của exceptions và thời hạn khắc phục.
- Rollback plan không bật lại unsafe code.
- Monitoring coverage cho query paths mới.

### 18.2. Không chấp nhận “PASS chung” khi thiếu review một path quan trọng

Một endpoint admin export hoặc background job bị bỏ sót có thể có rủi ro cao hơn hàng trăm query thường ngày. Release gate nên phân biệt **coverage count** và **severity của uncovered paths**. Có thể ghi:
- PASS: tất cả high-risk paths đã có evidence.
- CONDITIONAL: chỉ ngoại lệ low-risk được phê duyệt, có controls bù đắp và deadline.
- BLOCK: raw-input-to-query path chưa được fix hoặc không chứng minh được.
- NOT APPLICABLE: service không có database query sink; xác nhận scope.

Đây là **mẫu quyết định**; tổ chức cần quy trình phê duyệt cụ thể. Không tự đánh dấu CONDITIONAL để bỏ một lỗ hổng SQLi có thể khai thác.

### 18.3. Phối hợp thay đổi schema/query

Thay query builder hoặc thêm binding có thể ảnh hưởng:
- Query plans và index usage.
- Datatypes và implicit casts.
- NULL semantics.
- HQL/native query behavior.
- Statement plan caching.
- Batch sizes.
- Result sorting/pagination.
- Old client schema.
- Stored procedures compatibility.
- Migration paths.

Thử performance/functional correctness cùng security. **Không quay về unsafe concatenation chỉ vì prepared query chậm**; cần tối ưu index, typed params, query shape và plan strategy.

### 18.4. Canary rollout

1. Deploy với DB account quyền tối thiểu.
2. Chạy smoke tests với legitimate requests.
3. Kiểm binding bằng instrumentation/test evidence trước release.
4. Quan sát errors, latency, connection pool và query IDs.
5. So sánh business results trong phạm vi được phép.
6. Bật thêm traffic theo release plan.
7. Theo dõi raw execution APIs hoặc regression alerts.
8. Giữ rollback path không tái mở SQLi.

### 18.5. Tình huống rollback không an toàn

Một fix thay dynamic SQL concatenation bằng typed query builder. Sau rollout, một report edge case chạy sai. Nếu rollback toàn bộ code về phiên bản vulnerable, old path có thể mở lại.

Các hướng an toàn hơn:
- Tạm disable/report export feature.
- Fix binder/SQL type adapter.
- Revert non-security changes, giữ safe query module.
- Giới hạn chức năng bị ảnh hưởng bằng feature flag server-side.
- Canary một bản vá bổ sung.
- Ghi rõ business impact và incident authority.

### 18.6. Distributed services và stale consumers

Không chỉ review web API; còn worker/cron/analytics service cũ dùng same data store. Query inventory phải map **runtime versions** đến services/regions/jobs. Sau khi fix, xác minh không còn job đã deploy từ image cũ gọi raw query path.

### 18.7. Feature flags và policy

Một flag cho phép chuyển giữa “safe query” và “legacy raw query” có thể tạo bypass khi rollback. Các flag/security defaults nên **không có fallback sang unsafe implementation**. Nếu cần duy trì legacy route trong migration, cách an toàn là giới hạn route, cô lập quyền/tạm disable cho đến khi fix.

### 18.8. Production smoke test khác security exploit test

Không cần đưa các chuỗi tấn công nguy hiểm vào production để “chứng minh an toàn”. Có thể dựa vào CI database integration tests và safe smoke tests với dữ liệu vô hại. Nếu tổ chức có chương trình pentest được phép, scope và rate/data constraints cần rõ.

## 19. Các failure mode thường bị đánh giá nhầm là parameterized

### 19.1. Prepared API nhận string đã contaminated

~~~javascript
const sql =
  "SELECT * FROM users WHERE email = '" + email + "'";
await client.query(sql); // Không có value binding.
~~~

Ngay cả khi library có method prepare, nó không giúp nếu giá trị được nối vào SQL trước bước prepare.

### 19.2. Bind một phần, concat phần còn lại

~~~python
# KHÔNG NÊN:
sql = (
    "SELECT * FROM orders WHERE tenant_id = ? " +
    "AND status = '" + status + "'"
)
conn.execute(sql, (actor.tenant_id,))
~~~

Một bound tenant ID không bảo vệ status đang được nội suy.

### 19.3. ORM raw query escape hatch

~~~javascript
// KHÔNG NÊN:
await orm.executeRawUnsafe(
  "SELECT * FROM orders WHERE status = '" + status + "'"
);
~~~

Tên method và API cụ thể phụ thuộc ORM; snippet là minh họa cho lỗi đi qua unsafe raw string. Đừng giả định mọi ORM raw path đều bind.

### 19.4. Stored procedure dynamic SQL

~~~sql
-- KHÔNG NÊN: giả mã T-SQL nối vào source bên trong procedure.
SET @sql = N'SELECT * FROM Orders WHERE Status = ''' +
           @Status + N'''';
EXEC(@sql);
~~~

Gọi procedure bằng parameter ngoài không sửa lỗi nội bộ này. Cần parameterize dynamic statement bên trong procedure.

### 19.5. Client-controlled identifiers

~~~javascript
// KHÔNG NÊN:
const sql =
  "SELECT * FROM orders ORDER BY " + req.query.sort;
~~~

Dùng finite sort allowlist hoặc typed query builder.

### 19.6. Raw NoSQL operator object

~~~javascript
// KHÔNG NÊN:
const result = await collection.find(req.body.filter).toArray();
~~~

JSON.parse không làm object thành trusted query structure.

### 19.7. Query “template” trong database

Một query source được lưu trong DB có thể bị chỉnh qua admin/partner interface. Nếu users có thể thay query source rồi app execute nó với DB role cao, đây là **query-as-code capability**. Không thể giải quyết chỉ bằng bind values; cần signed/approved templates, RBAC, review, sandbox/least privilege và disable arbitrary SQL nếu không thực sự cần.

### 19.8. Escape keyword blacklist

Một blacklist chặn SELECT, UNION, dấu nháy hoặc comment markers có thể bỏ qua các biểu diễn khác hoặc chặn legitimate data. Đây không phải thay thế parameter binding.

### 19.9. Escaping sai dialect

Một helper escape được viết cho MySQL nhưng dùng với PostgreSQL hoặc thay SQL mode/charset có thể có semantics sai. Đừng tạo generic escape rồi gọi là parameterized; sử dụng driver-supported APIs.

### 19.10. Boolean “alreadyValidated”

Một flag do client/tool response gửi như **validated=true** không bảo đảm query safe. Server phải xác minh runtime schema, source trust và bind ở execution boundary. TypeScript type assertions cũng không có runtime guarantee.

### 19.11. Logging chứa final SQL with literals

Một logger hoặc monitoring proxy có thể nội suy parameters để hiển thị debug SQL. Điều này có thể làm lộ PII/secrets và khiến reviewer nhầm tưởng actual DB execution đã concat. Phân biệt **wire/query execution behavior** với **rendered debug representation**.

### 19.12. Parameterization nhưng không có tenant scope

Một query hoàn toàn bound có thể trả dữ liệu tenant khác nếu thiếu authorization predicate. Không đánh dấu “Production SQL injection prevention PASS” thành “all query security PASS”; tách evidence và owners.

### 19.13. Parameterization nhưng query unbounded

Một query bound với wildcard rộng có thể gây full table scan. Cần pagination/query budget và performance tests, dù không phải SQL injection.

### 19.14. Regression do fallback route

New API route dùng safe builder nhưng legacy exporter vẫn sử dụng raw SQL. Inventory không đủ có thể cho false assurance. Nếu route còn được gọi, phải fix, restrict hoặc remove theo policy.

### 19.15. Error handler lộ binding metadata nhạy cảm

Raw driver exception có thể chứa connection string, SQL với values hoặc stack. Public responses cần error code chung; audit logs có redaction/RBAC.

## 20. Checklist ký duyệt production: “Đã parameterize query”

Đây là checklist để **review theo từng query path/release**, không chỉ đánh dấu một ô đại diện cho toàn bộ hệ thống. Mỗi mục nên có owner, evidence reference và status **PASS / FAIL / NOT APPLICABLE / EXCEPTION APPROVED** theo chính sách tổ chức. Với FAIL ở một đường có thể gây injection hoặc lộ dữ liệu, cần **chặn release hoặc có hành động containment thực chất**, không tự ghi ngoại lệ trống.

### 20.1. Inventory và phạm vi

- [ ] Đã liệt kê mọi entry points REST/GraphQL/WebSocket/gRPC/queue/batch/partner/LLM tools có thể tạo DB queries.
- [ ] Có mapping source → service → repository → DB/sink.
- [ ] Đã bao phủ query paths trong web API, workers, cron, reports, admin, migrations và legacy integrations.
- [ ] Đã tìm ORM raw/native/unsafe query APIs và string composition helpers.
- [ ] Có danh sách stored procedures/functions/triggers có dynamic SQL.
- [ ] Có inventory của query DSL/search/report builder và custom filters.
- [ ] Mỗi query path có owner và version/commit release.
- [ ] Query paths thêm mới trong PR được cập nhật inventory.
- [ ] Có phân loại high-risk paths: auth, payments, data exports, secrets, cross-tenant.
- [ ] Không dùng frontend validation, WAF hoặc internal-network assumption làm chứng cứ parameterization.
- [ ] Có trạng thái chính xác cho mỗi path: PASS/FAIL/N/A/exception có thời hạn.
- [ ] Mọi exception có người phê duyệt, scope, expiry và control bù đắp.

### 20.2. SQL data-value binding

- [ ] Mọi untrusted SQL value đi qua driver/ORM bind API, không ghép vào SQL source.
- [ ] SQL source được tạo từ trusted templates/typed query builder.
- [ ] Không dùng string concat, format strings hoặc plain template literals để đưa values vào source.
- [ ] Prepared statement không nhận query text đã polluted từ user.
- [ ] Có review các chỗ dùng ORM native/raw/unsafe execution.
- [ ] Đã phân biệt driver-side binding với manual escaping.
- [ ] Đã kiểm driver version/config, prepare emulation, charset và SQL mode theo production.
- [ ] Placeholder syntax phù hợp driver/dialect đang triển khai.
- [ ] Parameter positions/names/types nhất quán với SQL template.
- [ ] Không tự thêm SQL quotes quanh bound values.
- [ ] Không stringify binary/UUID/date/decimal thành raw SQL fragments.
- [ ] NULL semantics được xử lý bằng trusted SQL branches khi cần.
- [ ] IN lists dùng array binding hoặc trusted placeholders theo bounded list length.
- [ ] Dynamic pagination có type/range bounds và bind/typed expressions.
- [ ] LIKE wildcards được xử lý theo business semantics, không nhầm với SQL injection.
- [ ] Query structure giữ nguyên khi chỉ thay dữ liệu đầu vào.
- [ ] Query errors/logs không public bound values hoặc connection strings.

### 20.3. Structural query elements

- [ ] Table/schema/column identifiers không đến từ raw request string.
- [ ] ORDER BY/GROUP BY/direction operators lấy từ trusted allowlists.
- [ ] Allowed sort/filter choices có finite enumerations và reject unknown values.
- [ ] Query-builder raw fragments chỉ nhận trusted constants/approved templates.
- [ ] Không có fallback “unknown sort/filter → use raw”.
- [ ] Identifier quoting dùng API/dialect đúng khi cần.
- [ ] Tenant-specific schema được map từ authenticated tenant và authorize.
- [ ] Report builder nhận typed AST/DSL, không arbitrary SQL source.
- [ ] Dynamic query operators/functions được kiểm theo business policy.
- [ ] Search query grammar/regex/JSON path được hạn chế và có cost limits.
- [ ] Stored procedure dynamic SQL dùng bound parameters trong chính procedure.
- [ ] Triggers/ETL không lấy stored user data làm SQL source ngoài approved policy.
- [ ] Migrations/scripts với external data cũng được kiểm trước execution.
- [ ] Administrative query capabilities có RBAC/least privilege/audit riêng.

### 20.4. NoSQL và query languages khác

- [ ] NoSQL driver không nhận raw req.body.filter/update/aggregation pipeline.
- [ ] NoSQL field/operator/stage allowlists và typed DTO được dùng.
- [ ] Query shape do server xây, tenant filter từ trusted actor.
- [ ] Regex/wildcard/full-text search được giới hạn theo resource policy.
- [ ] GraphQL variables đến repository vẫn được bound, không concat trong resolver.
- [ ] Queue/worker consumers cũng validate schema/provenance và bind values.
- [ ] LDAP search filters escape value theo filter grammar, base/scope/attributes kiểm soát.
- [ ] LDAP DN composition dùng context đúng, không nhầm với filter encoding.
- [ ] XPath/XQuery dùng variable binding hoặc controlled expression builder nếu có.
- [ ] XML parser hardening/XXE policy được kiểm riêng.
- [ ] HTML/template/OS/prompt injection sinks không được báo PASS chỉ vì SQL đã bind.

### 20.5. Authentication, authorization và business state

- [ ] Actor principal/tenant lấy từ authenticated context, không từ client hidden field.
- [ ] Resource ownership/tenant permissions được kiểm trước query/action.
- [ ] Prepared query không bỏ sót tenant predicate hoặc row-level policy.
- [ ] Database service account có least-privilege roles.
- [ ] Sensitive tables/secrets không accessible bằng read-only public endpoint role.
- [ ] Bulk operations kiểm per-row authorization hoặc trusted batch policy.
- [ ] Report/export limits và recipient permissions được enforce.
- [ ] Business invariants có transaction/locking/constraints khi cần.
- [ ] Long-lived sessions/cached policies không cho vượt quyền đã revoke.
- [ ] LLM model-generated query args luôn qua tool capability gate.

### 20.6. Tests và evidence

- [ ] Unit tests assert query template và bound params tách biệt.
- [ ] Không có unit test “PASS giả” vì repository mock không được gọi.
- [ ] Có positive tests cho valid data và negative tests cho wrong types/unknown operators.
- [ ] Có tests identifier allowlist/unknown sort/filter rejection.
- [ ] Có SQL punctuation/Unicode metamorphic tests mà query grammar bất biến.
- [ ] Có tests NULL, IN list, arrays, dates, decimal, UUID và LIKE semantics.
- [ ] Có stored procedure/trigger dynamic SQL review/test.
- [ ] Có integration tests trên DB/driver/version cùng dialect production.
- [ ] Có direct API tests không phụ thuộc frontend validator.
- [ ] Có cross-tenant/role-denial tests.
- [ ] HTTP errors xảy ra trước unauthorized DB/write/export/process side effects.
- [ ] Có query resource budget/timeouts/pagination tests.
- [ ] SAST/lint cảnh báo raw concat/unsafe API với review các findings.
- [ ] Có test regression sau dependency upgrades.
- [ ] Test không dùng production secrets hoặc tài nguyên ngoài quyền.
- [ ] Mỗi kết quả PASS có evidence liên kết release/commit và reviewer.

### 20.7. Release, observability và rollback

- [ ] Rollout/canary kiểm business correctness và query cost.
- [ ] Deployment version/DB driver flags được xác minh.
- [ ] Monitoring query IDs/latency/errors có redaction/low-cardinality labels.
- [ ] Không bật full SQL+raw binds logging mặc định trong production.
- [ ] Raw/unsafe query API usage được phát hiện hoặc review khi khả thi.
- [ ] Có rate/bytes/rows/timeout budgets cho high-cost queries.
- [ ] Alerts cho authorization/data export anomalies được định nghĩa.
- [ ] Rollback không bật lại implementation raw interpolation đã biết nguy hiểm.
- [ ] Legacy workers/regions/cron jobs đã được cập nhật hoặc cô lập.
- [ ] Security hotfix plan và contact owners rõ.
- [ ] CI/release gate chặn high-risk unreviewed query paths.
- [ ] Khi chưa có evidence, status phải là NOT VERIFIED/FAIL chứ không “PASS”.
- [ ] Tài liệu checklist không chứa raw SQL với PII/secret values.
- [ ] Hậu kiểm theo quy trình Step 6 được tách khỏi việc ghi bài Step 4.

### 20.8. Mẫu record cho một query path

~~~yaml
control: parameterized-query
release: example-2026-11
query_path_id: Q-004
service: orders-api
owner_role: application-owner
source_kinds:
  - HTTP query parameter
  - queue event
execution_api: node-postgres-client-query
sql_template_ref: repository/orders-by-status
value_binding: verified
structural_allowlist: verified
authorization: verified
db_role_least_privilege: verified
integration_test_ref: test-run-example-012
query_shape_test_ref: unit-example-008
driver_version_verified: true
production_observability: query-id-and-metadata
status: PASS
reviewed_by_role: security-reviewer
~~~

Đây là record **minh họa**, không chứng minh service thật nào đã qua kiểm. Mọi trường verified/PASS ở production phải có bằng chứng liên quan, người kiểm tra và version áp dụng.

## 21. Ma trận 100 ca kiểm thử “Đã parameterize query”

Ma trận **PQ-001 đến PQ-100** là **reference plan** dành cho kiểm chứng production, không phải chứng nhận tự động. Nó bao gồm data values, identifiers, driver APIs, ORM raw, stored procedures, special SQL semantics, NoSQL/LDAP/XPath, authorization, observability và end-to-end flows.

| ID | Nhóm | Tình huống | Oracle hoặc bất biến mong đợi |
| --- | --- | --- | --- |
| PQ-001 | Binding core | Tên khách chứa dấu nháy | Chỉ thay bound value, không đổi SQL structure |
| PQ-002 | Binding core | Status chứa dấu chấm phẩy | Data được bind hoặc reject theo schema |
| PQ-003 | Binding core | Unicode tiếng Việt | Correct value roundtrip không đổi grammar |
| PQ-004 | Binding core | String là SQL keyword | Không diễn giải thành token SQL |
| PQ-005 | Binding core | Empty string valid | Bind như data đúng contract |
| PQ-006 | Binding core | Null optional field | Trusted SQL branch/typed NULL handling |
| PQ-007 | Binding core | Integer quantity 1 | Bound typed value |
| PQ-008 | Binding core | Quantity dạng string sai contract | Reject trước repository |
| PQ-009 | Binding core | JSON object thay scalar | Reject trước driver |
| PQ-010 | Binding core | Parameter count mismatch | Typed error, không fallback raw |
| PQ-011 | Identifier/structure | Sort key created hợp lệ | Map trusted column created_at |
| PQ-012 | Identifier/structure | Sort key không tồn tại | Reject, không raw fallback |
| PQ-013 | Identifier/structure | Direction enum ASC | Trusted direction constant |
| PQ-014 | Identifier/structure | Direction unknown | Reject trước SQL execution |
| PQ-015 | Identifier/structure | Arbitrary schemaName trong body | Không quyết định tenant schema |
| PQ-016 | Identifier/structure | Tenant-to-schema mapping | Authenticated tenant authorized |
| PQ-017 | Identifier/structure | Dynamic WHERE conditions | Only trusted constant fragments |
| PQ-018 | Identifier/structure | ORDER BY placeholder misconception | Không coi value bind là identifier |
| PQ-019 | Identifier/structure | Unknown SQL operator | Không vào query text |
| PQ-020 | Identifier/structure | Report arbitrary SQL string | Deny ngoài approved capability |
| PQ-021 | Driver/API | Node pg query text + values | Query shape fixed, values array riêng |
| PQ-022 | Driver/API | Python sqlite3 placeholders | Tuple params không raw interpolation |
| PQ-023 | Driver/API | Psycopg %s binding | Params truyền API riêng |
| PQ-024 | Driver/API | Psycopg SQL.Identifier | Only approved identifier |
| PQ-025 | Driver/API | Java PreparedStatement bind | Template chưa có input interpolation |
| PQ-026 | Driver/API | Java prepare sau concat | Review/test fail |
| PQ-027 | Driver/API | HQL named parameters | Values bound qua setParameter |
| PQ-028 | Driver/API | ADO.NET SqlParameter | Value type/size phù hợp DB |
| PQ-029 | Driver/API | Go database/sql QueryContext | Query string fixed, values variadic |
| PQ-030 | Driver/API | Driver emulated prepared | Verify deployed version semantics |
| PQ-031 | ORM/raw | ORM typed where object | Compiler binds values |
| PQ-032 | ORM/raw | ORM unsafe raw escape hatch | Review/fail nếu nhận untrusted text |
| PQ-033 | ORM/raw | SQL plain template literal | Không assume parameterization |
| PQ-034 | ORM/raw | Query builder raw fragment constant | Trusted constant only |
| PQ-035 | ORM/raw | Query builder raw fragment user-derived | Deny/fail |
| PQ-036 | ORM/raw | Bulk insert N rows | Dynamic placeholders, all values bound |
| PQ-037 | ORM/raw | Dynamic column list | Server allowlist and identifier API |
| PQ-038 | ORM/raw | Legacy repository query | Included in inventory |
| PQ-039 | ORM/raw | Native query in admin report | Reviewed+tested, permission checked |
| PQ-040 | ORM/raw | Library version upgrade | Regression on exact runtime |
| PQ-041 | Procedures | CallableStatement bound args | Procedure invocation values bound |
| PQ-042 | Procedures | Procedure internal SQL concat | Finding fail/remediate |
| PQ-043 | Procedures | SQL Server sp_executesql params | Dynamic statement giữ data tách |
| PQ-044 | Procedures | PLpgSQL EXECUTE USING | Values bound inside procedure |
| PQ-045 | Procedures | Procedure dynamic table name | Allowed identifiers only |
| PQ-046 | Procedures | Trigger uses stored user text | Second-order path reviewed |
| PQ-047 | Procedures | SECURITY DEFINER function | Least-privilege execution + search path review |
| PQ-048 | Procedures | Dynamic schema per tenant | Trusted metadata mapping |
| PQ-049 | Procedures | Procedure DB errors | Public error redacted |
| PQ-050 | Procedures | Stored procedure release update | Versioned tests and reviewer |
| PQ-051 | SQL semantics | Empty IN list | Defined result, no invalid SQL fallback |
| PQ-052 | SQL semantics | IN list 100 values | Bounded placeholder expansion |
| PQ-053 | SQL semantics | IN list 101 values | Rejected by list quota |
| PQ-054 | SQL semantics | Array parameter ANY | Driver adapter correct |
| PQ-055 | SQL semantics | NULL equality case | IS NULL branch as specified |
| PQ-056 | SQL semantics | Date/time value | Typed bind and timezone behavior |
| PQ-057 | SQL semantics | Binary UUID | Native/binary adapter not SQL literal concat |
| PQ-058 | SQL semantics | Decimal payment amount | Precision and scale correct |
| PQ-059 | SQL semantics | LIKE literal percent | Wildcard escape plus binding |
| PQ-060 | SQL semantics | Full-text regex grammar | Budget and DSL controls separate |
| PQ-061 | NoSQL/query languages | Mongo raw req.body filter | Reject/translate typed DTO |
| PQ-062 | NoSQL/query languages | Unexpected NoSQL operator object | No pass-through to driver |
| PQ-063 | NoSQL/query languages | NoSQL status scalar | Server-owned query structure |
| PQ-064 | NoSQL/query languages | Client aggregation pipeline | Stage/operator allowlist |
| PQ-065 | NoSQL/query languages | Raw NoSQL update object | Explicit fields/authz/state |
| PQ-066 | NoSQL/query languages | LDAP search filter username | Correct RFC4515 value escaping |
| PQ-067 | NoSQL/query languages | LDAP DN vs filter | Context-specific handling |
| PQ-068 | NoSQL/query languages | XPath variable binding | Not expression source |
| PQ-069 | NoSQL/query languages | XQuery external variables | No raw interpolation |
| PQ-070 | NoSQL/query languages | Search query_string DSL | Parser/complexity policy |
| PQ-071 | Auth/business | Valid query tenant B from body | Scope authenticated actor |
| PQ-072 | Auth/business | Admin role missing | Forbidden action denied before query |
| PQ-073 | Auth/business | Unowned record read | Resource policy enforced |
| PQ-074 | Auth/business | Stored API key lookup | Credentials never logged |
| PQ-075 | Auth/business | Read-only DB role | Cannot mutate restricted tables |
| PQ-076 | Auth/business | RLS policy | Session context actor-sourced |
| PQ-077 | Auth/business | Large OFFSET request | Bounded pagination/cost |
| PQ-078 | Auth/business | Broad wildcard scan | Quota and index/timeout policy |
| PQ-079 | Auth/business | Invalid status transition | Transaction invariant |
| PQ-080 | Auth/business | Concurrent stock decrement | Locking prevents oversell |
| PQ-081 | Monitoring/release | New raw query API introduced | CI review gate detects |
| PQ-082 | Monitoring/release | Worker query absent from inventory | Fail coverage review |
| PQ-083 | Monitoring/release | Query log contains raw token | Redaction test fails |
| PQ-084 | Monitoring/release | Query latency exceeds budget | Alert/timeout per policy |
| PQ-085 | Monitoring/release | DB credential in response | Safe error handler |
| PQ-086 | Monitoring/release | SAST flags string concat | Findings triaged, no false PASS |
| PQ-087 | Monitoring/release | Canary slower than baseline | Optimize, don't rollback unsafe |
| PQ-088 | Monitoring/release | Old vulnerable worker deployed | Runtime inventory blocks closure |
| PQ-089 | Monitoring/release | Telemetry collector offline | Query/authz controls remain enforced |
| PQ-090 | Monitoring/release | Approved exception expired | Release gate blocks |
| PQ-091 | End-to-end | Direct API bypasses UI validator | Binding same as browser path |
| PQ-092 | End-to-end | GraphQL resolver values | Repository binds, authz verified |
| PQ-093 | End-to-end | WebSocket message status | Per-message schema+binding |
| PQ-094 | End-to-end | Legacy queue field | Schema reject, no raw SQL |
| PQ-095 | End-to-end | Partner webhook unexpected filter | Reject before query |
| PQ-096 | End-to-end | LLM tool suggests raw SQL | Tool denies arbitrary SQL |
| PQ-097 | End-to-end | RAG text contains SQL-like phrase | Remains data, not source |
| PQ-098 | End-to-end | Invalid input returns 422 | Zero unauthorized DB side effects |
| PQ-099 | End-to-end | Valid punctuation input | Legitimate roundtrip passes |
| PQ-100 | End-to-end | Complete production query path | Inventory+driver+authz+tests+rollout PASS |

### 21.1. Tách ba lớp kết quả

Một test tốt nên ghi riêng:

1. **Query-construction oracle:** SQL/query structure không chứa untrusted values; bound params đi riêng; identifiers từ trusted grammar.
2. **Business/authorization oracle:** Resource/tenant được phép và business state đúng.
3. **Side-effect/resource oracle:** Không có unauthorized DB writes, exports, process/network operations hay unbounded scan do malformed input.

Nếu chỉ assert 200/400 hoặc “không ném lỗi” thì chưa kiểm đủ.

### 21.2. Test spec minh họa

~~~text
Given:
  actor = tenant-A customer
  source = direct REST request (frontend validator bypassed)
  query = list orders by status
  status = a harmless string with punctuation
  fake DB client records query and params

When:
  service invokes repository

Then:
  SQL template is exactly the reviewed fixed structure
  bound values are [trustedTenantA, validatedStatus]
  no raw status text is inserted in SQL source
  response rows are filtered by actor tenant
  unauthorized paths have zero repository/export side effects
~~~

### 21.3. Thực thi kiểm thử ở nơi được phép

- Unit tests dùng mock/fake DB client để đo query + params.
- Integration tests dùng ephemeral test database đúng dialect/driver version.
- Negative tests nên dùng dữ liệu giả, giới hạn resource/traffic.
- Penetration tests trên production chỉ khi có ủy quyền, scope, traffic và data policy rõ.
- Không log production credentials hoặc customer PII vào test artifacts.
- Test parameterization **cùng authorization**, không dùng SQL tests làm lý do bỏ qua tenancy.

### 21.4. Không đánh dấu PASS khi fixture không đi qua query thật

Nếu validation reject request trước repository, đó là test **schema validation**, không chứng minh repository có binding đúng. Tạo **valid-for-domain inputs có punctuation** và dùng instrumentation để thực sự tới query API. Ngược lại, nếu input bị reject trước DB, assert zero side effects vẫn rất quan trọng.

### 21.5. Regression theo version

Lưu evidence theo commit, query path ID, driver version và DB version. Khi đổi query builder, driver configuration, schema hoặc database dialect, chạy lại các cases liên quan; không dùng kết quả cũ để tuyên bố bản mới đã kiểm.

## 22. Mười lăm tình huống production và cách xác minh

### 22.1. Trang đăng nhập dùng query nối email

**Bối cảnh:** Auth service truy user theo email; frontend email validator giới hạn ký tự nhưng backend ghép string trực tiếp vào SELECT.

**Rủi ro:** Một non-browser client có thể gửi value khác; query source bị thay đổi. Đây cũng là nơi DB role và error messages có thể làm tăng impact.

**Hướng xử lý:** Thay bằng prepared/bound SELECT, kiểm email type/length ở server, account enumeration policy, rate limits và authn logic.

**Bằng chứng:** Unit spy xác nhận SQL text cố định + email param; integration test trên driver thật; login success/error codes không lộ SQL/stack; account không được đăng nhập trái phép.

### 22.2. Admin report có ORDER BY từ query string

**Bối cảnh:** Status được bind, nhưng sort=columnName đi vào ORDER BY bằng concatenation.

**Rủi ro:** Bind một field không bảo vệ structural fragment còn lại. Nếu sort raw được chèn vào SQL, query shape có thể do caller điều khiển.

**Hướng xử lý:** Map sort enum (created/amount/status) sang trusted column identifier; direction chỉ ASC/DESC; status/tenant values bind; giới hạn result/timeout.

**Bằng chứng:** Unknown sort bị reject, query builder chỉ tạo hữu hạn SQL shapes, actor tenant scope độc lập.

### 22.3. Java PreparedStatement nhưng SQL đã contaminated

**Bối cảnh:** Developer tạo SQL bằng string concat trước, sau đó gọi connection.prepareStatement(sql).

**Rủi ro:** PreparedStatement parse nguyên SQL source đã chứa user data. API được đặt tên “prepared” không hồi tố biến literal thành parameter.

**Hướng xử lý:** SQL template fixed với '?' placeholders, setString/setInt typed bind, không tự quote values.

**Bằng chứng:** Code review query construction, spy/audit params riêng, integration test với tên/email chứa dấu nháy hợp lệ.

### 22.4. Legacy stored procedure dùng dynamic SQL

**Bối cảnh:** App dùng CallableStatement với bound arguments nhưng procedure nội bộ tạo SQL string bằng concatenation.

**Rủi ro:** Injection diễn ra **bên trong stored procedure**, sau khi app đã bind đúng ở lớp ngoài.

**Hướng xử lý:** Review procedure definition, dùng sp_executesql/EXECUTE USING hoặc tương đương cho values; dynamic identifiers phải allowlist và quote theo dialect; giảm DB execution privilege.

**Bằng chứng:** Database migration/version diff, SQL static review, integration test trực tiếp procedure với bound values, authz và row scopes.

### 22.5. Báo cáo IN list lấy IDs từ CSV

**Bối cảnh:** Worker nhận chuỗi CSV IDs, nối trực tiếp thành IN (...) trong SQL.

**Rủi ro:** Data từ file/queue có thể được biến thành SQL grammar; list vô hạn còn có thể gây performance issues.

**Hướng xử lý:** Parse ID list thành typed values, giới hạn số phần tử, array bind/ANY hoặc generate placeholders theo length bounded, bind từng ID.

**Bằng chứng:** Query shape chỉ thay theo số placeholders được phép, IDs không xuất hiện trong SQL text, list quá dài bị reject.

### 22.6. Search LIKE tưởng đã an toàn nhưng result quá rộng

**Bối cảnh:** Search text được bind đúng nhưng user tìm ký tự wildcard khiến truy vấn matching quá nhiều rows.

**Rủi ro:** Không phải SQLi; đây là **query semantics/resource abuse**. Nếu chỉ đo SQL injection tests, có thể bỏ qua latency/cost.

**Hướng xử lý:** Escape wildcard khi UI muốn literal substring, đặt limit/index/timeout, query cost quotas; giữ typed binds.

**Bằng chứng:** Valid literal percent được tìm đúng, broad searches có bounded results/latency, query source vẫn fixed.

### 22.7. TenantId lấy từ hidden field dù query đã bind

**Bối cảnh:** Repository dùng WHERE tenant_id = ? nhưng value đến từ request body hidden tenantId.

**Rủi ro:** Parameterization PASS nhưng có **BOLA/cross-tenant access**.

**Hướng xử lý:** Tenant scope từ authenticated principal, verify resource membership, tùy hệ thống bổ trợ RLS và role limits.

**Bằng chứng:** Actor tenant A không đọc/ghi tenant B khi request body cố chọn tenant khác; tool call count/DB result scope phù hợp.

### 22.8. Stored user note được dùng làm query trong worker

**Bối cảnh:** API lưu một đoạn custom filter như text; batch report đọc lại và đưa nó vào dynamic SQL.

**Rủi ro:** **Second-order SQL injection**: dữ liệu từng được lưu hợp lệ nhưng về sau bị diễn giải thành query source.

**Hướng xử lý:** Không lưu arbitrary SQL fragment; dùng typed filter AST có schema/version, server compiler tạo trusted SQL và bound values.

**Bằng chứng:** Legacy notes không thể trở thành SQL tokens; migration/reader paths được inventory; report worker không có raw SQL input.

### 22.9. MongoDB filter pass-through từ REST

**Bối cảnh:** API nhận filter JSON và đưa trực tiếp vào collection.find.

**Rủi ro:** Client có thể gửi object mang query operators ngoài use case, dù body hợp lệ về JSON syntax.

**Hướng xử lý:** Typed DTO cho allowed fields, server dựng query filter, tenant predicate từ trusted context, limit/aggregate-stage policy.

**Bằng chứng:** Unexpected operator object bị reject trước driver; scalar status hợp lệ trả đúng data và không bị cross-tenant.

### 22.10. LDAP lookup ghép username thành filter

**Bối cảnh:** Directory service nối username vào filter string, rồi tìm toàn subtree.

**Rủi ro:** LDAP filter grammar bị caller điều khiển hoặc scope quá rộng; SQL parameterization không áp dụng trực tiếp.

**Hướng xử lý:** LDAP filter-value escaping đúng parser, fixed base DN/attributes/scope, least-privilege LDAP bind account, result/time caps.

**Bằng chứng:** Test username chứa ký tự đặc biệt vẫn được hiểu là một value; filter structure không bị thay đổi; directory scope đúng.

### 22.11. XPath query ghép tên user vào expression

**Bối cảnh:** XML search code tạo XPath bằng phép nối strings.

**Rủi ro:** Input có thể ảnh hưởng expression grammar. XML parser có thể còn XXE risk nếu DTD/external entities không được hạn chế.

**Hướng xử lý:** XPath variable binding, trusted expression structure, safe XML parser config, no external resolution ngoài policy.

**Bằng chứng:** Variable value độc lập expression, query đúng nodes, XML parser không truy file/network ngoài quyền.

### 22.12. GraphQL resolver dùng native SQL

**Bối cảnh:** GraphQL SDL định nghĩa input string nhưng resolver gọi raw SQL interpolation.

**Rủi ro:** GraphQL variables không tự biến truy vấn database thành parameterized. Một actor cũng có thể truy sai tenant nếu resolver thiếu authz.

**Hướng xử lý:** Resolver qua repository bound values, runtime field rules, per-resource permissions, GraphQL complexity limits.

**Bằng chứng:** Query text/params spy, direct GraphQL test, tenant B deny, no unsafe raw path.

### 22.13. LLM tool được phép nhận raw SQL

**Bối cảnh:** Agent có tool query_db nhận một field sql do model tạo. Model có thể bị external documents ảnh hưởng.

**Rủi ro:** Công cụ có quyền chạy arbitrary query, nên SQL parameterization không có nếu model được quyền thiết kế entire SQL source.

**Hướng xử lý:** Thay tool bằng typed operation (search_orders, get_invoice_summary), server schema/authorization, trusted query builder và bind values, result cap/read-only DB role.

**Bằng chứng:** Tool không có field raw SQL; unknown tool/args bị deny; fake external text không tạo trái phép DB export/tool calls.

### 22.14. Update driver thay đổi behavior parameterization

**Bối cảnh:** DB driver được nâng cấp, prepared emulation/charset/type adapters thay đổi.

**Rủi ro:** Tests dựa bản cũ không đủ. Query có thể trả sai values hoặc query plan đổi dù không SQLi.

**Hướng xử lý:** Re-run query-shape, integration, NULL/array/date/Unicode tests đúng version/configuration, kiểm rollout/latency và log redaction.

**Bằng chứng:** Versioned CI run, DB test environment cùng dialect, change record và reviewer sign-off.

### 22.15. Rollback production về legacy concatenation

**Bối cảnh:** Một report dùng new query builder chậm hơn nên operator muốn rollback code.

**Rủi ro:** Rollback có thể **kích hoạt lại known unsafe SQL source construction**.

**Hướng xử lý:** Feature-disable report, tối ưu index/query plan/typed parameters, giữ safe query fix, hoặc triển khai bản vá follow-up đã review. Không dùng availability như lý do bỏ kiểm soát bảo mật.

**Bằng chứng:** Rollback plan giữ nguyên safe boundary; raw query path vẫn disabled; monitoring và regression tests PASS trước restore traffic.

## 23. Những ngộ nhận thường gặp trong checklist “Đã parameterize query”

### “Có PreparedStatement trong file là đã an toàn”

Không. PreparedStatement có thể nhận query source đã bị ghép dữ liệu trước khi prepare. Phải xem **SQL template được hình thành như thế nào**, và values có được truyền riêng qua bind API hay không.

### “Chỉ cần đặt một dấu hỏi vào SQL là đủ”

Không. Một truy vấn có thể bind tenantId nhưng concat status hoặc ORDER BY. Cần kiểm **mọi user-derived value/structural choice** trong cùng query path.

### “ORM tự ngăn SQL injection trong mọi API”

Không. ORM thường có raw/native/unsafe query methods, string-based fragments và custom repository code. Phải review các escape hatches và actual generated queries.

### “Prepared statements tự ngăn query đọc tenant khác”

Không. SQL binding ngăn values tạo grammar, nhưng **authorization/tenant predicates** vẫn là trách nhiệm của ứng dụng/DB policy.

### “Frontend chặn dấu nháy nên backend không cần bind”

Không. Client validation không phải trust boundary; API, queue, partner và stored data có thể bỏ qua frontend. Data values luôn cần safe sink handling.

### “Stored procedure không thể SQL injection”

Không. Procedure có thể dùng dynamic SQL được tạo bằng concatenation. Gọi procedure với bound inputs chỉ bảo vệ **lớp gọi**, không tự sửa nội bộ.

### “sp_executesql hoặc EXECUTE USING luôn an toàn dù statement được ghép raw trước”

Không. Chỉ các **values được đưa qua bind arguments** mới tách khỏi source. Nếu user text đã được nối vào dynamic SQL string, injection risk vẫn còn.

### “Bind một value để chọn ORDER BY column”

Không theo nghĩa raw identifier. Value placeholder không tự thay SQL grammar; dùng column allowlist hoặc typed identifier API của builder.

### “Identifier quoting đủ để cấp quyền truy bảng”

Không. Quoting giúp tạo identifier syntax đúng, không chứng minh actor được phép truy bảng/schema. Cần allowlist/authorization riêng.

### “Chặn dấu nháy là một cách SQLi prevention đầy đủ”

Không. Blacklist có false positives và không bao trùm grammar/dialect/encoding. Parameter binding đáng tin hơn cho data values.

### “Escaping giá trị như HTML làm SQL an toàn”

Không. HTML entities và SQL parameterization là những cơ chế khác nhau. Không đưa HTML-escaped user string thành raw SQL source.

### “Database/sql hoặc ADO.NET tự bảo vệ dù query string do fmt.Sprintf hoặc concat tạo”

Không. Những thư viện có APIs bind an toàn nhưng vẫn nhận arbitrary SQL text. Phải gọi đúng API với params riêng.

### “Dapper/ORM QueryAsync là luôn safe vì tên method giống query builder”

Không. Nó có thể thực thi text đã bị ghép raw value. Review SQL string và parameter object độc lập.

### “Có dấu %s trong Python SQL là prepared”

Không nếu %s được xử lý bởi Python string formatting trước execute. Psycopg bind API và Python % operator có semantics khác nhau.

### “Không cần giới hạn IN list vì mọi ID đã bind”

Không. Query có hàng nghìn placeholders có thể gây resource/parameter limit/latency issues. Cần bounded list/array/query policy.

### “Bind NULL vào dấu bằng sẽ tìm các NULL rows”

Không theo SQL 3-valued logic. Cần IS NULL hoặc trusted query branch theo intended semantics.

### “Bind LIKE pattern là mọi tìm kiếm đều chính xác”

Bind bảo vệ grammar, nhưng %/_ wildcard có thể thay matching logic hoặc query cost. Escape wildcard theo dialect khi business muốn literal matching.

### “Chỉ test dấu nháy và chấm phẩy là đủ”

Không. Cần query-shape/parameter oracle, dynamic identifiers, typed NULL, IN, Unicode, stored procedures, authz và real-driver integration tests.

### “HTTP 400 chứng minh repository có binding đúng”

Không nếu validation đã reject trước repository. Test thêm **inputs hợp lệ cho domain nhưng có punctuation** đi thực sự qua query path và đo query/params.

### “Không có SQL error trong production logs nghĩa là tất cả query đã an toàn”

Không. Unsafe query paths có thể ít được gọi hoặc không được instrument. Cần inventory/review/tests và production telemetry phù hợp.

### “WAF phát hiện SQLi nên không cần sửa query”

Không. WAF có thể bị bypass hoặc không bao phủ internal/stored inputs. Query sink phải tách data/code bằng API an toàn.

### “NoSQL queries đã dùng JSON nên không thể injection”

Không. JSON object có thể là query grammar (operators, aggregation stages). Server phải kiểm soát cấu trúc truy vấn và dùng typed inputs.

### “LDAP và XPath dùng SQL prepared statements như nhau”

Không. LDAP filter-value escaping/DN context và XPath variable binding là các cơ chế riêng. Không dùng một generic escape function cho mọi parser.

### “Một SQL query đã parameterized thì không cần giới hạn execution time”

Không. Parameterization không ngăn full scan, regex/wildcard abuse hoặc query cost exhaustion. Cần quotas, limits, timeouts và index review.

### “Cứ ép mọi input thành ASCII sẽ tránh SQL injection”

Không. Điều này làm hỏng Unicode/ngôn ngữ hợp lệ và không sửa data-to-SQL syntax path. Dùng parameter binding đúng nghĩa.

### “Trong internal network, raw SQL query nhận data là an toàn”

Không. Internal services/queues có thể bị compromise, có lỗi tích hợp hoặc nhận partner/stored data. Trust boundary nằm ở execution path, không chỉ network location.

### “Data trong database tự động trusted”

Không. Stored user/partner text có thể bị tái sử dụng thành query source về sau. Second-order injection cần được review.

### “Tool AI đề xuất SQL hợp lệ thì có quyền chạy”

Không. Model-generated SQL không tự có authority. Server tool gate cần typed query operation, schema, authorization và read limits; không cho arbitrary raw SQL nếu không có capability đặc biệt và sandbox.

### “Bật full SQL-and-params logging giúp xác minh dễ hơn, không có rủi ro”

Không. Nó có thể lộ PII/credentials và tạo data exfiltration surface. Ghi query IDs, shape hashes, param type/count và metadata; restricted evidence khi thật cần.

### “Rollback về bản cũ bị SQLi là chấp nhận được để phục hồi uptime”

Không nên tự động làm vậy. Tạm disable tính năng, tối ưu safe query, triển khai hotfix hoặc có containment được phê duyệt; không tái mở known vulnerability.

### “Một dấu PASS ở checklist cho cả service là đủ”

Không. Cần query-path coverage, versioned evidence và reviewer/exception status; một raw report/export path chưa review có thể có blast radius lớn.

### “Driver version không liên quan vì syntax giống nhau”

Không. Prepare emulation, type adapters, charset/SQL modes, placeholder semantics và logging behavior có thể khác. Test chính version đang deploy.

### “Schema validation là đủ để bảo vệ arbitrary report query”

Không. Schema có thể validate một string nhưng nếu string đó là SQL source, app vẫn trao quyền tạo query. Cần trusted DSL, approved templates, limits và authorization.

### “Có bind rồi thì SQL code không thể có lỗi bảo mật nào khác”

Không. Authorization, row ownership, mass assignment, sensitive logging, stored procedure privileges, query budgets và transactions vẫn cần kiểm riêng.

### “Không dùng raw SQL thì không cần kiểm tra stored procedures”

Không. Stored procedures và triggers có thể chứa dynamic SQL, second-order interpolation hoặc elevated privileges; inventory phải bao phủ chúng.

### “Parameterize query là xong toàn bộ injection module”

Không. OS commands, LDAP, XPath, templates, HTML/XSS và prompt/tool injection có các sinks/defenses khác nhau. Bài này tập trung xác minh **query paths**, không tự chứng nhận tất cả bề mặt injection đã được bảo vệ.

## 24. Câu hỏi tự đánh giá

**Câu 1. “Đã parameterize query” cần được hiểu như thế nào trong checklist production?**

**Trả lời:** Không chỉ là dùng một prepared statement. Cần chứng minh mọi query path trong scope đều giữ untrusted data dưới dạng bound values, query structure do trusted code/allowlist kiểm soát, runtime driver/ORM sử dụng đúng API và có test/review evidence theo release.

**Câu 2. Parameterization giải quyết lỗ hổng gì?**

**Trả lời:** Nó ngăn các **giá trị dữ liệu** không tin cậy bị diễn giải thành SQL syntax khi tạo và thực thi query. Nó không tự kiểm business range, quyền đọc rows hay query cost.

**Câu 3. Parameterized query khác server-side prepared statement không?**

**Trả lời:** Có thể khác về cơ chế thực thi; một driver có thể dùng server-side prepare hoặc protocol/binding/emulation của nó. Điều cần xác minh là contract xử lý bound values như data và không cho chúng thay query grammar trong version/config thực.

**Câu 4. Tại sao PreparedStatement vẫn có thể bị dùng sai?**

**Trả lời:** Developer có thể ghép user input vào SQL string **trước** khi gọi prepareStatement. Statement lúc đó được prepare từ source đã contaminated; không có placeholder cho value ấy.

**Câu 5. Tại sao parameterization không thay schema validation?**

**Trả lời:** Binding bảo vệ query grammar, trong khi schema validation bảo đảm type/format/size/range hợp lệ. Một số lượng âm có thể được bind an toàn về SQL nhưng vẫn sai nghiệp vụ.

**Câu 6. Tại sao parameterization không thay authorization?**

**Trả lời:** Một SELECT với bound tenant_id từ raw request vẫn có thể truy dữ liệu tenant khác. Scope phải được lấy/xác nhận từ authenticated actor và resource permissions.

**Câu 7. Data value nào thường có thể bind?**

**Trả lời:** Text, numbers, dates, UUIDs, binary values, booleans và list elements qua driver-supported APIs. Cần type adapter/placeholder đúng driver.

**Câu 8. Vì sao không dùng value parameter để chọn tên cột trong ORDER BY?**

**Trả lời:** Placeholder dành cho data expression, không thay SQL identifier grammar. Dùng finite allowlist mapping từ client enum sang trusted column expression hoặc identifier builder.

**Câu 9. Cách an toàn với dynamic sort direction là gì?**

**Trả lời:** Chỉ chấp nhận enum hữu hạn như asc/desc, map sang trusted ASC/DESC constants ở server và reject unknown values. Không nối raw direction text.

**Câu 10. Một identifier đã được quote đúng có chứng minh user được quyền truy cập bảng đó chưa?**

**Trả lời:** Chưa. Quoting giúp syntax, không thay resource authorization/tenant mapping. Kể cả tên bảng hợp lệ vẫn có thể bị cấm với actor.

**Câu 11. Psycopg %s khác Python string % formatting như thế nào?**

**Trả lời:** Placeholder %s nằm trong SQL template và values đi riêng qua cursor.execute(query, params). Python % formatting tạo một string trước khi execute, có thể ghép data thành SQL source.

**Câu 12. Trong Node.js node-postgres, nên truyền query như thế nào?**

**Trả lời:** Dùng client.query(SQL template, array of values) theo driver contract; ví dụ WHERE tenant_id = $1 AND status = $2 với [trustedTenantId, validatedStatus]. Không quote/concat values vào SQL text.

**Câu 13. Một ORM findMany dùng typed filter đã bảo đảm mọi query service an toàn chưa?**

**Trả lời:** Chưa. Cần review raw/native/unsafe methods, string fragments, stored procedures, migrations và paths từ jobs khác. ORM-safe API còn phụ thuộc runtime schema/authorization.

**Câu 14. Vì sao stored procedure vẫn có SQL injection?**

**Trả lời:** Procedure có thể tạo dynamic SQL bằng cách nối raw arguments thành statement. Bind ở callsite ngoài không bảo vệ dynamic SQL nội bộ; cần parameterization trong procedure.

**Câu 15. Khi nào có thể dùng dynamic SQL string composition?**

**Trả lời:** Có thể ghép **trusted constant fragments** theo business branch hoặc allowlisted identifiers, trong khi data values vẫn bind. Không ghép untrusted value vào grammar và không có fallback raw.

**Câu 16. Với câu SQL IN list gồm N IDs, xử lý thế nào?**

**Trả lời:** Dùng array parameter/ANY theo driver nếu hỗ trợ, hoặc sinh đúng N placeholders từ bounded list length và bind từng ID. Không tạo raw comma-separated IDs từ input.

**Câu 17. Vì sao bind NULL có thể không cho kết quả như mong đợi?**

**Trả lời:** Trong SQL chuẩn, phép so sánh column = NULL không tương đương IS NULL. Server cần trusted query branch hoặc expression theo business semantics.

**Câu 18. LIKE wildcard có được “trị” hoàn toàn bằng parameter binding không?**

**Trả lời:** Binding chặn SQL grammar injection, nhưng %/_ vẫn ảnh hưởng pattern matching. Nếu muốn literal search phải escape wildcard theo dialect, bind pattern và giới hạn query cost.

**Câu 19. Một query parameterized có thể bị DoS không?**

**Trả lời:** Có. Pattern quá rộng, regex tốn CPU, OFFSET lớn, list khổng lồ hoặc thiếu index có thể gây resource exhaustion. Cần row/time/CPU/bytes/rate budgets.

**Câu 20. Vì sao NoSQL JSON input có thể bị injection dù đã JSON.parse?**

**Trả lời:** NoSQL query thường được biểu diễn bằng objects có operator/stage grammar. Pass-through req.body.filter cho driver trao quyền chọn query structure; cần typed DTO và server-owned builder.

**Câu 21. LDAP và XPath nên bảo vệ data-to-query boundary thế nào?**

**Trả lời:** LDAP dùng filter-value escaping hoặc safe APIs đúng LDAP grammar, khác DN escaping; XPath/XQuery ưu tiên variable binding/controlled expressions. Đừng dùng SQL escaping hoặc HTML encoding thay thế.

**Câu 22. Dữ liệu từ database có thể gây second-order injection không?**

**Trả lời:** Có. Stored user/partner text có thể được worker/report job đọc lại và ghép thành SQL source. Dữ liệu lưu trong DB không tự thành trusted query template.

**Câu 23. GraphQL variables có bảo vệ SQL trong resolver không?**

**Trả lời:** Không tự động. Resolver vẫn phải dùng bound repository APIs, runtime schema và resource authorization. GraphQL variables tách values ở tầng GraphQL chứ không bảo đảm backend SQL composition.

**Câu 24. Có nên cấp cho LLM agent một tool nhận raw SQL string không?**

**Trả lời:** Trong các workflow production thông thường không nên. Dùng typed query tools, server-owned query templates, bound values, actor/tenant authz, limits và least-privilege DB role. Trường hợp đặc biệt cần sandbox/capability riêng và phê duyệt rõ.

**Câu 25. Bằng chứng nào mạnh hơn việc gửi một payload rồi thấy HTTP 400?**

**Trả lời:** Query-shape/parameter spy, integration tests trên driver/DB thật, structural allowlist review, stored procedure audit và end-to-end side-effect/authorization tests. Một request 400 có thể đã bị reject trước khi chạm repository.

**Câu 26. Khi kiểm thử query shape, vì sao vẫn cần test input hợp lệ có punctuation?**

**Trả lời:** Nó giúp request đi qua validator và tới query execution path, chứng minh punctuation được bind như value thay vì bị đưa vào SQL source. Các malformed inputs thường bị reject sớm nên không test được binder.

**Câu 27. Một DB role read-only đã đủ để bỏ parameterization chưa?**

**Trả lời:** Chưa. Read-only role vẫn có thể đọc dữ liệu nhạy cảm, query cross-tenant hoặc gây resource exhaustion. Least privilege là defense in depth, không thay safe query.

**Câu 28. Production telemetry nên ghi gì?**

**Trả lời:** Query IDs, structured shape/fingerprint không chứa literals, parameter count/types, duration, error class, result count, actor/tenant metadata theo privacy policy và authorization outcome. Tránh full bind values/credentials/PII trong logs.

**Câu 29. Khi một query safe làm performance xấu đi, có nên rollback về raw SQL không?**

**Trả lời:** Không tự động. Tối ưu indexes/query plans/typed parameters, hạn chế feature tạm thời hoặc áp hotfix an toàn; rollback không được tái mở known SQL injection path.

**Câu 30. Khi nào được đánh dấu control “Đã parameterize query” là PASS?**

**Trả lời:** Khi query inventory đầy đủ theo release, mọi high-risk query path có evidence rằng values được bind, structural elements từ trusted grammar, driver/ORM/stored procedure đúng semantics, authorization và resource limits được kiểm riêng, CI/integration/end-to-end tests đạt, owners/reviewer xác nhận và không còn unreviewed exceptions gây rủi ro không chấp nhận được.

## Kết luận

**Đã parameterize query** không phải một khẩu hiệu, một regex chống SQL injection hay sự hiện diện của tên method **prepare** trong source code. Đó là một **bất biến có thể kiểm chứng**: query grammar được tạo từ trusted application structure, còn dữ liệu không tin cậy đến từ browser, API, partner, queue, stored records hoặc AI tool arguments được truyền **riêng dưới dạng bound values** qua driver/ORM phù hợp.

Trong production, bất biến đó cần được đánh giá ở **mọi query path**: SQL trực tiếp, ORM/native raw, dynamic WHERE/ORDER BY, stored procedures/triggers, reports, batch jobs và những hệ thống query khác như NoSQL, LDAP/XPath với grammar riêng. Những thành phần không thể bind như table/column identifiers phải được chọn từ allowlist/typed query builder, không phải raw user text.

Dù binding đúng, một truy vấn vẫn có thể sai **authorization, tenant scope, business state, query resource budget hoặc output privacy**. Vì vậy checklist release phải có inventory, code/driver review, integration tests, query-shape và side-effect oracles, safe logging, rollout/rollback có kiểm soát cùng owner/evidence references. **Chỉ đánh dấu PASS khi cơ chế bảo vệ đã được chứng minh trên đường thực thi và phiên bản sẽ chạy ở production; không suy an toàn từ frontend validation, một test payload, một ORM name hay việc không thấy cảnh báo.**





















