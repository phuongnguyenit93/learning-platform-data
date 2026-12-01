# Không lộ SQL error

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra **SQL error disclosure** khi lỗi từ database, driver, ORM hoặc query builder bị phản chiếu qua HTTP/JSON, GraphQL, gRPC, logs hay các đường lỗi khác.
- Giải thích vì sao thông điệp SQL lỗi có thể chứa **tên bảng/cột, constraint/index, SQL text, bind values, đường dẫn source, host/connection metadata** và dấu hiệu về cấu trúc dữ liệu.
- Phân biệt **chặn SQL injection** với **không tiết lộ lỗi SQL**: prepared statements bảo vệ ranh giới dữ liệu/cú pháp; error boundary kiểm ranh giới thông tin chẩn đoán.
- Thiết kế **public error contract** với mã ổn định, HTTP status thích hợp, mô tả an toàn và correlation ID; không sao chép raw exception fields sang response.
- Phân loại những lỗi có thể chuyển thành lỗi nghiệp vụ đã biết, như unique constraint, foreign key, invalid state; còn lỗi không xác định phải **fail closed** với phản hồi chung.
- Hiểu vai trò của **SQLSTATE**, driver codes, ORM error categories; tránh đồng nhất một mã SQLSTATE với một thông điệp công khai trên mọi endpoint.
- Xử lý deadlock, serialization failure, timeout và connection failure theo chính sách retry/idempotency, thay vì công khai câu query hoặc báo thành công sai.
- Viết minh họa với PostgreSQL/Node.js `pg`, Python `psycopg`, SQLAlchemy, Java JDBC/Spring và Prisma; kiểm thử lỗi từ SQL qua API end-to-end.
- Phân biệt errors phục vụ client và diagnostics nội bộ, kiểm logging, tracing, redaction, least privilege, authorization và account enumeration.

Bài thuộc chương **Error handling** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây ranh giới cần kiểm soát là **SQL parser/driver exception → ứng dụng → output mà người gọi có thể đọc**. Không có yêu cầu bổ sung trong `SPECIAL_NOTE`.

## 1. Một lỗi database không phải là thông báo dành cho người dùng

Một endpoint tra cứu hóa đơn:

~~~http
GET /api/invoices/inv_123
Authorization: Bearer [token-gia]
~~~

Khi repository lỗi, API không nên trả:

~~~json
{
  "error": "QueryFailedError",
  "message": "column invoices.internal_approval_status does not exist",
  "query": "SELECT * FROM invoices WHERE tenant_id = $1 AND id = $2",
  "parameters": ["tenant-alpha", "inv_123"],
  "table": "invoices",
  "column": "internal_approval_status",
  "stack": "at InvoiceRepository.find (.../src/db/invoice.ts:74)"
}
~~~

Thông báo đó có thể hữu ích để debug **trong phạm vi nội bộ**, nhưng caller không cần biết tên bảng/cột, điều kiện tenant, query text, tham số hay source file.

Một response công khai an toàn hơn:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_7dc24f
~~~

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Không thể xử lý yêu cầu vào lúc này.",
  "requestId": "req_7dc24f"
}
~~~

**Mục tiêu không phải giấu mọi lỗi**, mà chỉ công bố những thông tin client được phép biết và có thể hành động dựa trên đó. Lỗi hệ thống không biết trước phải được xử lý bằng thông điệp chung, còn chi tiết được giữ trong telemetry có kiểm soát.

## 2. SQL error disclosure là gì?

**SQL error disclosure** xảy ra khi thông tin sinh ra từ **cú pháp truy vấn, database schema, execution plan/driver, constraint hay dữ liệu tham số** được đưa qua ranh giới tin cậy đến một caller không nên được xem.

Ví dụ các đường lộ:

- `catch (error) { return error.message; }` trong REST controller.
- GraphQL resolver ném thẳng `QueryFailedError`, formatter giữ `originalError` hoặc `extensions`.
- Web framework bật debug stack trace trên production.
- gRPC status details chứa raw SQL rồi API gateway chuyển sang JSON.
- Logging/debug endpoint công khai toàn bộ error object.
- ORM serialize các thuộc tính `sql`, `parameters`, `parent`, `original`, `cause`.
- Proxy/API gateway phản chiếu response lỗi chi tiết của upstream.

Không nhất thiết phải có SQL injection để xảy ra disclosure. Một migration thiếu cột hoặc một constraint violation hợp lệ cũng có thể trả ra cấu trúc backend.

## 3. Luồng dữ liệu: từ SQL exception đến public output

~~~mermaid
flowchart TD
  R["Request / principal / resource ID"] --> V["Validate input + authorize"]
  V --> Q["Repository: SQL được tham số hóa"]
  Q --> DB["Driver + database"]
  DB --> E{"Thành công?"}
  E -->|"Có"| D["Approved response data"]
  E -->|"Không"| X["Exception: SQLSTATE, message, query, params, cause"]
  X --> C["Classify theo operation và known condition"]
  C --> P["Tạo public error DTO từ allowlist"]
  C --> L["Restricted structured telemetry"]
  P --> H["HTTP/GraphQL/gRPC public response"]
  X -. "Không sao chép raw object" .-> H
~~~

Có hai đường độc lập từ exception:

1. **Public path:** HTTP status, business code, thông báo có thể công bố, request ID.
2. **Internal diagnostic path:** category, operation ID, correlation, latency, thông tin đã được phép ghi/đã loại nhạy cảm.

Không được để một trường `debug`, `details` hay `meta` có thể mang bất kỳ thuộc tính nào của exception đi vòng qua bước tạo public DTO.

## 4. SQL error có thể chứa những gì?

| Thuộc tính hoặc nội dung | Ví dụ | Nguy cơ |
| --- | --- | --- |
| SQL text | `SELECT ... FROM invoices ...` | Lộ bảng, joins, điều kiện quyền |
| Bind values | Email, tenant, token, transaction ID | PII/secrets và thông tin riêng |
| Table/schema name | `private.invoice_items` | Lộ mô hình dữ liệu |
| Column name | `internal_risk_score` | Lộ trường chưa công bố |
| Constraint/index | `users_email_key` | Lộ uniqueness, quan hệ và workflow |
| SQLSTATE/vendor code | `23505`, lỗi driver khác | Cung cấp tín hiệu lỗi nội bộ để suy luận |
| Data value trong detail | `Key (email)=(...) exists` | Có thể lộ tồn tại dữ liệu |
| Source location | `src/repositories/invoice.ts:74` | Lộ cấu trúc code |
| Database host/port | `db-internal:5432` | Lộ topology |
| Connection string | URI có user/password | Có thể lộ credentials |
| Stack/cause chain | Driver → ORM → service | Lộ nội bộ qua nested properties |
| Timing/retry details | Deadlock, lock wait, host failover | Có thể hỗ trợ inference/abuse |

**Đừng nhầm SQL error với chỉ một chuỗi `message`.** Một object có thể chứa các trường không enumerable, nested cause, metadata của ORM hoặc debug extensions do framework tự thêm.

## 5. Injection prevention và SQL error masking là hai lớp khác nhau

Ví dụ truy vấn không an toàn:

~~~js
// KHÔNG AN TOÀN: raw ID trở thành SQL source.
const sql = "SELECT * FROM invoices WHERE id = '" + id + "'";
const result = await db.query(sql);
~~~

Nếu ứng dụng chỉ giấu lỗi SQL, attacker có thể vẫn làm thay đổi logic query hoặc gây hệ quả khác. Không thấy syntax error **không chứng minh truy vấn an toàn**.

Hướng đúng:

~~~js
const result = await db.query(
  "SELECT id, status FROM invoices WHERE tenant_id = $1 AND id = $2",
  [trustedTenantId, validatedInvoiceId]
);
~~~

Vẫn cần error handling: khi DB timeout hoặc thiếu bảng, driver có thể kèm câu truy vấn và giá trị bind vào exception. Bởi vậy:

- **Prepared statements/parameter binding**: chặn data trở thành SQL syntax.
- **Tenant/owner/ACL predicates**: kiểm caller được đọc/sửa row nào.
- **Safe error mapper**: không phản chiếu query, driver detail hoặc stack qua public response.
- **Least-privilege DB role**: giảm hậu quả khi một code path còn lỗi.

Không dùng “không lộ SQL error” để che chở việc chưa sửa SQL injection.

## 6. Error-based SQL injection và việc tiết lộ lỗi

Trong một số hệ thống lỗi, database có thể tạo thông tin khác nhau tùy biểu thức, kiểu dữ liệu hoặc cấu trúc truy vấn. Nếu ứng dụng đưa nguyên message ra ngoài, một attacker có thể nhận tín hiệu **chi tiết hơn** về backend và dữ liệu so với response thông thường.

Nhưng ngay cả khi messages đã được làm mờ:

- SQL injection có thể còn thông qua kết quả dữ liệu trả về.
- Khác biệt trạng thái/timing có thể tạo side channel.
- Query có thể ảnh hưởng dữ liệu dù response trả lỗi chung.
- Một đường khác như logs/export/cache vẫn có thể làm rò thông tin.

Phòng vệ ưu tiên **loại bỏ injection tại query construction**; error masking là giảm lộ thông tin và độ hữu ích của một số feedback channels, không phải cách ngăn execution.

Không cần thử payload khai thác trên hệ thống không được phép để kiểm điều này: code review query boundary và tests sử dụng fake sentinel/query sẽ đủ cho bài tập nền tảng.

## 7. PostgreSQL SQLSTATE: tín hiệu có cấu trúc, không phải public message

PostgreSQL báo nhiều lỗi bằng **SQLSTATE**, một mã 5 ký tự theo phân loại lỗi SQL. Một số ví dụ thường gặp:

| SQLSTATE | Nhóm tình huống | Ý nghĩa xử lý |
| --- | --- | --- |
| `23505` | Unique violation | Có thể là conflict nghiệp vụ, cần xem constraint/action |
| `23503` | Foreign-key violation | Có thể là resource reference không hợp lệ hoặc integrity issue |
| `23502` | Not-null violation | Có thể là lỗi ứng dụng/schema hoặc input đã thiếu validation |
| `23514` | Check violation | Có thể liên quan quy tắc miền hoặc migration |
| `22001` | String data right truncation | Input quá dài hoặc mismatch schema |
| `22P02` | Invalid text representation | ID/giá trị không đúng format |
| `40001` | Serialization failure | Có thể retry toàn bộ transaction theo policy |
| `40P01` | Deadlock detected | Có thể retry có giới hạn |
| `57014` | Query canceled | Có thể do timeout/cancel, cần xác định nguồn |
| `42501` | Insufficient privilege | Cấu hình role/quyền database; không phải tự động HTTP 403 |
| `08006` | Connection failure | Tình trạng dependency, không phải lỗi client |

Các tên/mã là ví dụ PostgreSQL, **không mặc định chuyển y nguyên sang MySQL, SQL Server hoặc các ORM**. Thư viện có thể bọc thành type khác.

**SQLSTATE giúp quyết định nhánh xử lý nội bộ**, nhưng cùng một `23505` có thể là xung đột slug public hoặc uniqueness của email nhạy cảm. Vì thế error mapper phải kết hợp **operation context và chính sách dữ liệu**, không chỉ mã.

## 8. Tránh dựa vào nội dung message của driver

Một đoạn nguy hiểm và giòn:

~~~js
if (error.message.includes("duplicate key")) {
  return res.status(409).json({
    message: error.message
  });
}
~~~

Nó có ba vấn đề:

1. Driver có thể thay cách diễn đạt theo version, locale hoặc DB vendor.
2. `message` có thể kèm constraint name, email hoặc giá trị gây conflict.
3. Một thao tác nghiệp vụ có thể có nhiều unique constraints với độ nhạy khác nhau.

Hướng đúng:

~~~text
Repository operation ID + structured driver code
              ↓
Expected domain condition?
              ↓
Public business error code đã review
              ↓
Known message không mang raw DB detail
~~~

Với lỗi không match một trường hợp đã review, chọn generic internal error và ghi event nội bộ. Không cố dùng regex xóa SQL keywords trong text rồi trả phần còn lại.

## 9. Lỗi 4xx và 5xx cần phản ánh đúng bản chất

| Tình huống | Hướng HTTP status thường phù hợp | Điều kiện |
| --- | --- | --- |
| Request JSON sai | `400 Bad Request` | Parser lỗi, không lộ raw body |
| Input sai schema | `400` hoặc `422` | Hợp đồng API đã thống nhất |
| Thiếu xác thực | `401 Unauthorized` | Không đưa auth backend details |
| Không có quyền | `403` hoặc `404` | Cân nhắc anti-enumeration policy |
| Resource không tìm thấy | `404 Not Found` | Không lộ ownership/tenant khác |
| Xung đột nghiệp vụ có chủ đích | `409 Conflict` | Không lộ giá trị/constraint nhạy cảm |
| Unexpected SQL/ORM failure | `500 Internal Server Error` | Generic server error |
| Dependency/database tạm ngừng | `503`/`502`/`504` tùy kiến trúc | Không công bố internal host/topology |
| Rate limit | `429 Too Many Requests` | Có thể có `Retry-After` theo contract |

Không phải cứ thấy `23505` là `409`, thấy `42501` là `403`, hoặc timeout là `504`. HTTP status là **ngữ nghĩa của API đối với client**, còn database error là **tình trạng nội bộ** cần được diễn giải theo operation.

## 10. Public error contract: chỉ những trường đã phê duyệt

Một error envelope:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể xử lý yêu cầu vào lúc này.",
  "requestId": "req_7dc24f"
}
~~~

Với validation có thể có:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ],
  "requestId": "req_7dc24f"
}
~~~

Quy tắc:

- `code` là **API-owned constant**, không phải raw vendor error code.
- `message`/`detail` là chuỗi đã review, không copy `error.message`.
- `fieldErrors` chỉ có field names **được công bố trong request schema**.
- `requestId` do server sinh hoặc xác thực từ trusted gateway; không mang PII.
- Không tạo `details: error`, `debug: error.stack`, `original: error.cause`.
- Nếu API cho phép localization, message translation lấy từ public catalog, không thay bằng bản dịch raw DB message.

Đây là dạng **default-deny serialization**: chỉ xây đúng những thuộc tính public cần thiết.

## 11. RFC 9457 Problem Details cho lỗi SQL sau khi đã phân loại

Nếu API dùng **Problem Details for HTTP APIs (RFC 9457)**, có thể trả:

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Không thể hoàn tất yêu cầu vào lúc này.",
  "requestId": "req_7dc24f"
}
~~~

Với known business conflict:

~~~json
{
  "type": "https://api.example.test/problems/slug-conflict",
  "title": "Tên định danh đã được sử dụng",
  "status": 409,
  "detail": "Vui lòng chọn một tên định danh khác.",
  "code": "SLUG_ALREADY_IN_USE",
  "requestId": "req_a92e11"
}
~~~

`type` là problem type identifier; `title`/`status`/`detail` phải phù hợp contract. `requestId` và `code` là extension members. Chỉ dùng URL tài liệu **do API kiểm soát**.

**Problem Details không tự che SQL**: nếu `detail` là lỗi driver gốc thì response vẫn lộ nội dung. Việc bảo mật đến từ **mapper và cấu trúc dữ liệu công khai**, không phải định dạng JSON.

## 12. Known domain error phải có nguồn đáng tin

Một `ValidationError` do code tạo với **error code cố định** có thể được chuyển sang lỗi 4xx. Nhưng nếu developer viết:

~~~js
throw new PublicError("INVALID_INPUT", error.message);
~~~

thì dù error class có tên “Public”, raw driver message vẫn bị lộ.

Một domain error an toàn:

~~~js
class DomainError extends Error {
  constructor(publicCode) {
    super(publicCode);
    this.publicCode = publicCode;
  }
}

// Xác định điều kiện bằng operation context + DB structured code.
throw new DomainError("SLUG_ALREADY_IN_USE");
~~~

Đối với domain errors:

1. Constructor không nhận free-form public detail từ driver.
2. Chỉ cho code từ registry có sẵn.
3. Mã chỉ được tạo khi điều kiện nghiệp vụ có thể xác nhận.
4. Không gắn raw params/SQL vào object sẽ serialize ra ngoài.
5. Nếu cần giữ exception gốc để điều tra, cất trong `cause` nội bộ **không serialize**.

**Không tự động tin tất cả lỗi có một class name hay một `extensions.code` cụ thể** nếu nhiều plugin/layer có thể tạo chúng.

## 13. Unique violation (`23505`): chỉ map khi đúng thao tác

Giả sử người dùng tạo slug cho trang công khai:

~~~sql
INSERT INTO public_pages (tenant_id, slug, title)
VALUES ($1, $2, $3);
~~~

Nếu uniqueness của `(tenant_id, slug)` là một phần contract, có thể trả `409` với mã `SLUG_ALREADY_IN_USE`, **nhưng chỉ khi** biết chắc constraint nào bị vi phạm.

Mô hình xử lý:

~~~text
Operation: publicPages.create
SQLSTATE: 23505
Constraint: uq_public_pages_tenant_slug (server-side allowlist)
        ↓
DomainError: SLUG_ALREADY_IN_USE
        ↓
HTTP 409 + message do server định nghĩa
~~~

Không nên:

~~~json
{
  "message": "duplicate key violates unique constraint uq_public_pages_tenant_slug",
  "detail": "Key (tenant_id, slug)=(tenant-a, summer) already exists"
}
~~~

Trường `constraint` trong error là metadata **để đối chiếu nội bộ**, không được copy sang public JSON. Nếu có nhiều unique constraints trên cùng bảng hoặc lỗi đến từ một lệnh khác, không suy rằng `23505` luôn là xung đột slug.

Thêm lưu ý: uniqueness cần được database bảo đảm bằng index/constraint; **check-then-insert** bên application vẫn có race khi hai requests đồng thời. Xử lý `23505` cho known slug case có thể là phần bình thường của workflow.

## 14. Unique violation có thể làm lộ sự tồn tại tài khoản

Với signup API, database có thể có unique index trên email. Nếu response trực tiếp là:

~~~json
{
  "code": "EMAIL_ALREADY_EXISTS",
  "message": "Đã có tài khoản dùng person@example.test"
}
~~~

thì API có thể cho phép người ngoài kiểm tra email nào đã đăng ký. Đây là **account enumeration**; query có thể đã tham số hóa đúng, còn thông điệp lỗi vẫn có vấn đề riêng tư.

Các phương án tùy sản phẩm:

- Signup hoặc password reset dùng thông điệp chung, không công bố trạng thái tài khoản.
- Gửi hướng dẫn riêng qua kênh email đã được xác minh.
- Chỉ cung cấp thông tin existence cho user/role thật sự có quyền xem.
- Áp rate limiting, abuse detection, monitoring probing.
- Cân nhắc cả response status, kích thước body và timing differences.

Không có công thức chung buộc mọi API phải giấu mọi xung đột. Ví dụ slug công khai có thể cần `SLUG_ALREADY_IN_USE`, còn email chưa được xác minh thường nhạy cảm hơn. **Error policy phải gắn với mức độ nhạy cảm của resource**.

## 15. Foreign-key violation (`23503`) không phải lúc nào cũng là lỗi người dùng

Một command tạo invoice line:

~~~sql
INSERT INTO invoice_lines (invoice_id, product_id, quantity)
VALUES ($1, $2, $3);
~~~

Nếu `product_id` không tồn tại, foreign key có thể gây lỗi. Tuy nhiên, không đủ để đưa trực tiếp driver detail ra ngoài.

Những tình huống khác nhau:

1. User chọn product ID không tồn tại: có thể trả `INVALID_PRODUCT` hoặc `NOT_FOUND` nếu caller được biết.
2. Product tồn tại nhưng thuộc tenant khác: phải **không tiết lộ tồn tại trái quyền**.
3. Database có foreign-key lỗi do bug/migration: có thể là `500`, không phải yêu cầu người dùng sai.
4. Một xóa dữ liệu bị chặn bởi FK: có thể là business conflict nếu workflow công khai điều đó.

Hướng bảo vệ:

- Validate định dạng ID và quan hệ với tenant/resource trước khi mutation.
- Database vẫn giữ FK như rào integrity cuối cùng.
- Chỉ map `23503` theo **repository operation và chính sách cụ thể**.
- Tránh expose constraint name hoặc giá trị key trong `detail`.
- Khi lỗi xuất hiện do race, phân loại theo contract đã xác định, không tự biến mọi `23503` thành HTTP `400`.

## 16. Not-null, check, length và type errors

Nhóm ví dụ:

| Mã PostgreSQL | Tình huống | Trách nhiệm |
| --- | --- | --- |
| `23502` | NOT NULL bị vi phạm | Validation/schema hoặc lỗi mapping nội bộ |
| `23514` | CHECK bị vi phạm | Có thể là rule miền hoặc bug |
| `22001` | Text dài hơn giới hạn cột | Kiểm max length trước DB |
| `22P02` | Representation sai kiểu | Parse/validate typed ID trước query |

Không nên trả:

~~~text
value too long for type character varying(64)
null value in column "admin_approval_code" violates not-null constraint
invalid input syntax for type uuid: "..."
~~~

Nếu API có schema `displayName` tối đa 64 ký tự, validator có thể trả:

~~~json
{
  "code": "VALIDATION_ERROR",
  "fieldErrors": [
    {"field": "displayName", "code": "TOO_LONG"}
  ]
}
~~~

**Không cần chờ database báo lỗi** rồi dịch raw SQL message thành fieldErrors. Field được công bố là `displayName` do API schema xác định, không phải tên cột DB có thể khác hoặc nhạy cảm.

Nếu xảy ra `23502` trên một cột server-managed, đó thường là lỗi ứng dụng hoặc migration, nên generic `500`, không đổ lỗi cho người dùng.

## 17. Serialization failure (`40001`) cần retry toàn bộ transaction

Trong PostgreSQL, `40001` có thể xuất hiện khi transaction bị hủy để bảo vệ isolation/serialization semantics. Đây không phải syntax error và không phù hợp để trả chi tiết SQL cho client.

Các nguyên tắc:

- Chỉ retry **operation được xác định là retry-safe**.
- Retry **toàn bộ transaction** từ đầu, không chỉ chạy lại statement cuối cùng.
- Giới hạn số lần, dùng backoff và jitter hợp lý.
- Không gửi email/payment/webhook trước commit rồi chạy lại transaction, vì có thể lặp side effects.
- Với side effects ngoại vi, dùng outbox/idempotency keys hoặc một chiến lược nhất quán khác.
- Khi retry budget cạn, trả lỗi tạm thời theo public API contract, không lộ SQLSTATE hay query.
- Có metrics cho retry rate để nhận biết contention, không giấu mọi lỗi thành “thành công”.

Nếu caller đã được phép thực hiện action, điều đó vẫn không đảm bảo transaction retry vô hạn sẽ an toàn; cần đánh giá **ngữ nghĩa nghiệp vụ**.

## 18. Deadlock (`40P01`) và retry có giới hạn

Deadlock thường liên quan thứ tự khóa hoặc mức độ đồng thời giữa transactions. Database có thể phát sinh error để một transaction rollback.

Không nên gửi:

~~~json
{
  "message": "deadlock detected",
  "detail": "Process 12 waits for ShareLock on transaction...",
  "sql": "UPDATE invoices SET ..."
}
~~~

Thay vào đó:

1. Rollback transaction thất bại.
2. Nếu action idempotent/retry-safe, thử lại toàn bộ transaction có giới hạn.
3. Khi lỗi lặp lại, trả public error tạm thời, requestId.
4. Trong restricted telemetry, ghi `operationId`, `errorCategory=DB_DEADLOCK`, attempts, latency.
5. Investigate lock acquisition order, transaction duration và index access patterns.
6. Không đặt `transaction retry` trong generic error middleware sau khi đã có side effects bên ngoài.

**Retry là một chính sách vận hành/transaction**, không phải cách che raw SQL errors bằng vòng lặp vô hạn.

## 19. Query canceled (`57014`) và timeout

`57014` có thể liên quan query cancellation, ví dụ `statement_timeout`, cancel request hoặc chính sách hủy trong hệ thống. Không suy chỉ từ mã này rằng lỗi phải được phản hồi `504`.

Các trường hợp:

- Client đã hủy request: có thể không còn kênh để trả response.
- API đặt query timeout để bảo vệ tài nguyên: có thể trả generic `503`/`500` tùy contract.
- Gateway timeout trước khi backend xử lý xong: gateway có thể tạo `504`.
- Worker timeout: có thể cần retry/dead-letter chính sách queue.
- Lỗi do truy vấn quá đắt: cần query planning/indexing hoặc giới hạn workload.

Không đưa câu SQL, schema hoặc execution plan vào error body để giải thích vì sao timeout. Đội vận hành có thể dùng **operation name, latency, DB metrics và controlled query fingerprints** để tối ưu.

## 20. Connection failure và availability errors

SQLSTATE class `08` bao gồm các lỗi liên quan kết nối; ví dụ PostgreSQL `08006` là connection failure. Trong một số driver, lỗi mạng xảy ra **trước khi server trả SQLSTATE**, nên không thể luôn dựa vào `error.code` theo cùng một format.

Không nên trả:

~~~json
{
  "message": "Connection to db-prod-03.internal:5432 refused",
  "dsn": "postgresql://appuser:[secret]@db-prod-03.internal/app",
  "retryAddress": "db-prod-03.internal"
}
~~~

Hướng xử lý:

- Tách database availability errors khỏi validation/domain errors.
- Đặt timeout, circuit breaker, bounded retries và backpressure khi phù hợp.
- Public message chỉ nêu dịch vụ tạm thời không đáp ứng và hướng dẫn thử lại nếu hợp lý.
- Không chuyển raw hostnames, usernames, DSN, TLS details hoặc driver stack ra API.
- Trong telemetry, phân loại dependency/operation và thời gian; giới hạn đường chẩn đoán có topology thật.
- Không tự retry các non-idempotent POSTs nếu không có idempotency safeguards.

## 21. DB insufficient privilege (`42501`) không tự tương ứng HTTP 403

Một ứng dụng dùng least-privileged DB role có thể gặp:

~~~text
SQLSTATE=42501
permission denied for table internal_accounts
~~~

Đây là **quyền của database connection**, không phải quyết định người dùng hiện tại được phép hay không. Nếu application đã quyết định user có quyền nhưng kết nối thiếu `SELECT`, lỗi có thể là misconfiguration/bug nội bộ.

Không làm:

~~~js
if (error.code === "42501") {
  return res.status(403).json({message: error.message});
}
~~~

`403` cho user chỉ hợp lý khi **application authorization** xác nhận principal không được phép thực hiện action. Quyền DB và quyền API phải được phân biệt. `42501` thường cần xử lý như lỗi nội bộ, rà soát migration/grants/DB role, nhưng không vội mở quyền DB rộng lên để cho API hết lỗi.

## 22. Transaction aborted state và lỗi dây chuyền

Trong PostgreSQL, khi một statement làm transaction rơi vào trạng thái lỗi, các câu sau trong cùng transaction có thể tiếp tục thất bại cho tới rollback. Lỗi tiếp theo có thể có mã như `25P02` (in failed SQL transaction).

Các sai lầm:

- Bắt exception rồi **tiếp tục query trong transaction đã lỗi** mà không rollback.
- Trả chi tiết exception từ câu query thứ hai trong khi nguyên nhân là câu trước.
- Retry chỉ một statement mà bỏ qua state/locks.
- Gửi sự kiện ra ngoài trước commit, rồi transaction rollback.
- Trả `200` do handler nuốt lỗi dù DB chưa commit.

Cần:

1. Xác định transaction boundary rõ.
2. Rollback toàn bộ khi gặp unexpected DB error.
3. Phân loại original cause cho telemetry có giới hạn.
4. Retry toàn bộ unit of work nếu retry-safe.
5. Đảm bảo public status không báo thành công cho thao tác thất bại.
6. Có test side effects và transactional outbox cho workflow nhạy cảm.

## 23. Parameterized SQL vẫn có thể trả lỗi có chứa dữ liệu

Một đoạn truy vấn tốt:

~~~js
const result = await db.query(
  `INSERT INTO public_pages (tenant_id, slug, title)
   VALUES ($1, $2, $3)
   RETURNING id`,
  [trustedTenantId, validatedSlug, validatedTitle]
);
~~~

Nó tách values khỏi SQL syntax. Tuy nhiên driver/ORM hoặc một constraint chi tiết có thể báo lỗi chứa:

~~~text
Key (tenant_id, slug)=(tenant-a, summer) already exists.
~~~

**Không nên kết luận “đã parameterize thì error message có thể public”.** Một trong những mục đích của database exception là giúp developer nhìn thấy trạng thái query/constraint; đó không phải nội dung thiết kế cho anonymous API clients.

Tham số hóa, field/tenant authorization, mapping error và log redaction phải được áp **cùng nhau**.

## 24. Node.js `pg`: phân loại bằng code, không trả message gốc

Ví dụ error handling tại repository cho thao tác tạo public slug. `pg` trong Node.js có thể cung cấp trường `code` và `constraint` trên lỗi từ PostgreSQL.

~~~js
class ApiDomainError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

function classifyCreatePageDbError(error) {
  if (
    error?.code === "23505" &&
    error?.constraint === "uq_public_pages_tenant_slug"
  ) {
    return new ApiDomainError("SLUG_ALREADY_IN_USE");
  }

  return null; // Chưa có điều kiện known business error.
}

async function createPublicPage(db, principal, input) {
  try {
    const result = await db.query(
      `INSERT INTO public_pages (tenant_id, slug, title)
       VALUES ($1, $2, $3)
       RETURNING id`,
      [principal.tenantId, input.slug, input.title]
    );
    return result.rows[0];
  } catch (error) {
    const domainError = classifyCreatePageDbError(error);

    if (domainError) {
      // Public mapper sẽ dùng catalog messages, không dùng DB details.
      throw domainError;
    }

    // Unknown exception đi đến generic internal-error handler.
    throw error;
  }
}
~~~

Điều kiện bắt buộc ngoài snippet:

- Input `slug/title` được validate type/length theo API schema.
- `principal.tenantId` đã xác thực và có quyền tạo trang ở tenant đó.
- Constraint name trong code là **cấu hình nội bộ được review**, không nhận từ client.
- Không phải mọi `23505` đều là slug conflict.
- Không log `error.detail`, `error.query`, `error.parameters` một cách mặc định.
- Nếu driver/ORM đổi error shape, cần regression test và **fail closed**.

**Tập code công khai khác tập metadata driver**. Public mapper không được trả `error.code="23505"` như một API contract mặc định.

## 25. Node.js: central HTTP error middleware

Tiếp tục ví dụ:

~~~js
const crypto = require("node:crypto");

const PUBLIC_ERRORS = Object.freeze({
  SLUG_ALREADY_IN_USE: {
    status: 409,
    message: "Tên định danh đã được sử dụng."
  },
  VALIDATION_ERROR: {
    status: 400,
    message: "Dữ liệu yêu cầu không hợp lệ."
  },
  ACCESS_DENIED: {
    status: 403,
    message: "Không có quyền thực hiện yêu cầu."
  }
});

function publicErrorDescriptor(error) {
  if (error instanceof ApiDomainError &&
      Object.hasOwn(PUBLIC_ERRORS, error.code)) {
    return {
      code: error.code,
      ...PUBLIC_ERRORS[error.code]
    };
  }

  return {
    code: "INTERNAL_ERROR",
    status: 500,
    message: "Không thể xử lý yêu cầu vào lúc này."
  };
}

function attachRequestId(req, res, next) {
  // ID phía server, không phản chiếu raw X-Request-ID không tin cậy.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
}

function apiErrorMiddleware(error, req, res, next) {
  const descriptor = publicErrorDescriptor(error);

  // Chỉ ghi metadata đã duyệt, không serialize raw error object.
  recordSafeFailure({
    requestId: req.requestId,
    operation: req.route?.path ?? "unknown-route",
    category: descriptor.code
  });

  if (res.headersSent) return next(error);

  res.setHeader("Cache-Control", "no-store");
  return res.status(descriptor.status).json({
    code: descriptor.code,
    message: descriptor.message,
    requestId: req.requestId
  });
}
~~~

`recordSafeFailure` là hàm telemetry cần được triển khai; route middleware còn cần gắn principal từ authentication middleware. Với Express, **error middleware nhận bốn tham số** và phải được đăng ký sau routes. Với asynchronous handlers, bảo đảm errors được đưa đến handler theo version/framework.

Không expose `error.message`, `error.stack`, `error.detail`, `error.constraint`, `error.sql`, `error.parameters` hoặc `error.cause` qua response. Nếu headers đã gửi, không thể đơn giản thay một streaming response thành JSON error mới.

## 26. Python `psycopg`: bắt lỗi theo type và transaction boundary

Với `psycopg` 3, nhiều lỗi PostgreSQL được biểu diễn thành exception classes, có thể truy cập diagnostics qua `exc.diag`. Ví dụ xử lý một slug conflict được nhận diện rõ:

~~~python
import psycopg
from psycopg import errors

class DomainError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def create_page(conn, tenant_id, slug, title):
    try:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public_pages
                      (tenant_id, slug, title)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (tenant_id, slug, title),
                )
                return cur.fetchone()[0]
    except errors.UniqueViolation as exc:
        # Diagnostic metadata chỉ dùng để phân loại nội bộ.
        if exc.diag.constraint_name == "uq_public_pages_tenant_slug":
            raise DomainError("SLUG_ALREADY_IN_USE") from None

        # Lỗi unique khác chưa được xác nhận là public business case.
        raise
~~~

Điểm an toàn:

- Không gửi `str(exc)`, `repr(exc)` hoặc `exc.diag.message_detail` ra HTTP.
- Chỉ map **constraint đã review** khi đúng operation.
- Không in exception chain vào public JSON.
- Context manager transaction giúp quản lý commit/rollback; kiểm semantics của connection và framework thực.
- `tenant_id` phải là **trusted scope**, không lấy nguyên từ JSON của client.
- Validate `slug/title` và kiểm quyền trước thao tác.

Nếu lỗi không khớp known constraint, global error handler phải trả generic `500` và log metadata có kiểm soát. Đối với migration/schema lỗi, **không âm thầm đổi nó thành validation error**.

## 27. FastAPI: handler trả một public DTO mới

Ví dụ minh họa về HTTP error boundary:

~~~python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from uuid import uuid4

app = FastAPI(debug=False)

PUBLIC_ERRORS = {
    "SLUG_ALREADY_IN_USE": (
        409,
        "Tên định danh đã được sử dụng."
    ),
    "VALIDATION_ERROR": (
        400,
        "Dữ liệu yêu cầu không hợp lệ."
    ),
}

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    status, message = PUBLIC_ERRORS.get(
        exc.code,
        (500, "Không thể xử lý yêu cầu vào lúc này.")
    )

    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content={
            "code": exc.code if exc.code in PUBLIC_ERRORS
                    else "INTERNAL_ERROR",
            "message": message,
            "requestId": request.state.request_id,
        },
    )

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    # Có thể ghi category/operation/requestId vào restricted telemetry.
    # Tuyệt đối không trả raw SQL, str(exc), repr(exc) hoặc trace.
    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store"},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Không thể xử lý yêu cầu vào lúc này.",
            "requestId": getattr(
                request.state, "request_id", "unavailable"
            ),
        },
    )
~~~

Ví dụ giả định `DomainError` đã định nghĩa ở mục 26. Trong production, authentication, request validation exceptions, `HTTPException`, dependency injection và response validation cần các handlers riêng; hãy kiểm behavior thực tế của ASGI server và middleware.

`debug=False` không thay thế mapper, vì route vẫn có thể tự viết `return {"detail": str(exc)}`. Việc test phải chạy qua cả path **trước controller**, như JSON parse errors và authentication failures.

## 28. SQLAlchemy: `IntegrityError` thường bọc DBAPI exception

Với SQLAlchemy, các errors từ database có thể được bọc thành `sqlalchemy.exc.IntegrityError` hoặc các loại `DBAPIError`, chứa `.orig` là lỗi DBAPI gốc. Nhiều wrapper còn có `.statement` và `.params`.

Một pattern ở service/repository:

~~~python
from sqlalchemy.exc import IntegrityError

def create_public_page(session, tenant_id, slug, title):
    try:
        with session.begin():
            page = PublicPage(
                tenant_id=tenant_id,
                slug=slug,
                title=title,
            )
            session.add(page)
            session.flush()  # Buộc kiểm constraint trong transaction.
            page_id = page.id
        return page_id
    except IntegrityError as exc:
        original = exc.orig

        if (
            getattr(original, "sqlstate", None) == "23505"
            and getattr(
                getattr(original, "diag", None),
                "constraint_name", None
            ) == "uq_public_pages_tenant_slug"
        ):
            raise DomainError("SLUG_ALREADY_IN_USE") from None

        raise
~~~

Đoạn này dành cho PostgreSQL/DBAPI có `sqlstate`/`diag` tương thích và giả định `PublicPage` được model định nghĩa. Một số DBAPIs cung cấp `pgcode`, `code` hoặc field khác; không lấy ví dụ làm adapter tương thích mọi driver.

**Không làm:**

~~~python
# KHÔNG AN TOÀN với output từ SQLAlchemy.
return {
    "error": str(exc),
    "statement": exc.statement,
    "params": exc.params,
}
~~~

Những trường này có thể chứa SQL text và giá trị dữ liệu nhạy cảm. **Ẩn parameter formatting trong SQLAlchemy logs**, nhưng vẫn phải dùng public handler để không lộ error message.

## 29. Prisma: mã ORM không phải HTTP code mặc định

Prisma có những mã lỗi được chuẩn hóa ở cấp ORM; ví dụ `P2002` thường đại diện unique constraint failure. Tuy vậy, cách mapping đúng vẫn phụ thuộc model/operation.

Ví dụ TypeScript:

~~~ts
import { Prisma } from "@prisma/client";

class PublicDomainError extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

async function createPublicPage(
  prisma: PrismaClient,
  principal: Principal,
  input: { slug: string; title: string }
) {
  try {
    return await prisma.publicPage.create({
      data: {
        tenantId: principal.tenantId,
        slug: input.slug,
        title: input.title
      },
      select: {id: true, slug: true}
    });
  } catch (error: unknown) {
    if (
      error instanceof Prisma.PrismaClientKnownRequestError &&
      error.code === "P2002" &&
      isApprovedSlugConflict(error.meta)
    ) {
      throw new PublicDomainError("SLUG_ALREADY_IN_USE");
    }

    throw error;
  }
}
~~~

`PrismaClient`/`Principal` và `isApprovedSlugConflict` là các kiểu/hàm phải định nghĩa theo schema/version thực; helper cần đối chiếu **known model fields/unique constraint** do code review, không so sánh raw metadata một cách mong manh rồi public hóa.

Đừng serialize:

~~~js
res.status(500).json({
  code: error.code,
  meta: error.meta,
  message: error.message
});
~~~

`error.meta` hoặc message có thể chứa tên field/constraint, SQL-adjacent internals. Các `P20xx` codes là metadata của ORM, không phải danh mục public error đủ an toàn cho mọi endpoint.

## 30. Java JDBC: `SQLException` không nên được serialize

Trong JDBC, `SQLException` có các thành phần như:

- `getSQLState()` — mã SQLSTATE nếu driver cung cấp.
- `getErrorCode()` — mã vendor-specific.
- `getMessage()` — text của driver/server.
- `getNextException()` và `getCause()` — exception chain.

Một hướng mapping ở service:

~~~java
import java.sql.SQLException;

public final class DbErrorClassifier {
    public static String classifyCreateSlug(SQLException ex) {
        if ("23505".equals(ex.getSQLState())) {
            // Vẫn cần xác minh đúng constraint/operation bằng
            // adapter database-specific được review.
            return "POTENTIAL_SLUG_CONFLICT";
        }
        return "UNEXPECTED_DB_ERROR";
    }
}
~~~

**Không trả `POTENTIAL_SLUG_CONFLICT` thẳng ra API như business error**; đó chỉ là trạng thái nội bộ vì SQLSTATE `23505` chưa đủ cho biết constraint nào. Nếu không có cách chắc chắn phân biệt, trả generic lỗi rồi để UI xử lý theo contract hoặc dùng một query kiểm tra nghiệp vụ có quyền trong transaction nếu phù hợp.

Không dùng `ex.toString()` hay chuỗi ghép từ `getSQLState()`/`getMessage()` làm HTTP body.

## 31. Spring: database exception translation không tự che response

Spring có thể chuyển `SQLException` thành các loại exceptions trong data-access hierarchy, ví dụ `DataIntegrityViolationException`, `DuplicateKeyException` hoặc `DataAccessException`, tùy driver và translator.

Một exception handler không an toàn:

~~~java
// KHÔNG AN TOÀN.
@ExceptionHandler(DataAccessException.class)
public ResponseEntity<String> error(DataAccessException e) {
    return ResponseEntity.status(500)
        .body(e.getMostSpecificCause().getMessage());
}
~~~

Hướng tốt hơn: repository/service phân loại known business cases, còn unknown failures đi qua global handler:

~~~java
@RestControllerAdvice
public class PublicErrorAdvice {

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception,
        HttpServletRequest request
    ) {
        String requestId = (String) request.getAttribute("requestId");
        if (requestId == null) {
            requestId = "unavailable";
        }

        // safeTelemetry ghi mã loại lỗi/requestId,
        // không xuất getMessage()/rootCause/SQL ra response.

        return ResponseEntity.status(500).body(
            Map.of(
                "code", "INTERNAL_ERROR",
                "message", "Không thể xử lý yêu cầu.",
                "requestId", requestId
            )
        );
    }
}
~~~

Đây là **snippet cấu trúc**; imports/framework setup và handlers cho known domain/validation/auth exceptions phải được bổ sung. Kiểm cả errors từ Spring Security filters và error endpoint mặc định — chúng có thể nằm ngoài `@RestControllerAdvice`.

Không bật verbose stacktrace/message/binding-errors trên public deployment. Tùy phiên bản Spring Boot, cấu hình default error attributes khác nhau; kiểm response thực thay vì dựa vào một property name duy nhất.

## 32. Khác biệt giữa PostgreSQL, MySQL và SQL Server

Các hệ quản trị có mã lỗi/driver shape riêng:

- PostgreSQL: SQLSTATE và diagnostic fields có cấu trúc.
- MySQL: có vendor codes, SQLSTATE, message tùy server/driver; cùng một trường hợp có mã khác PostgreSQL.
- SQL Server: có error numbers/severity/state, TDS/driver metadata; không đồng nhất với PostgreSQL SQLSTATE.
- SQLite: có result/extended result codes tùy API; message có thể chứa table/index names.
- ORM: có thể bọc driver errors hoặc định nghĩa mã riêng.

Không viết policy kiểu:

~~~js
if (error.code === "23505") {
  // Xử lý mọi database và mọi ORM.
}
~~~

nếu application chạy trên nhiều DB vendors. Dùng adapter theo database/driver, unit tests tương ứng và **default-deny mapping**. Điều nhất quán xuyên DB là **public error vocabulary** do API sở hữu, không phải vendor code.

## 33. Stored procedure: exception và `RAISE` cũng là output boundary

Một stored procedure có thể dùng exception/raise cho lỗi nghiệp vụ. Với PostgreSQL, ví dụ:

~~~sql
CREATE FUNCTION reserve_slot(p_slot_id uuid)
RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
  -- Logic nghiệp vụ thực tế đã lược bỏ.
  IF p_slot_id IS NULL THEN
    RAISE EXCEPTION USING
      ERRCODE = 'P0001',
      MESSAGE = 'slot_id must be provided';
  END IF;
END;
$$;
~~~

**Đừng tự động xem message do procedure phát ra là safe public text.** Một stored function có thể kèm internal data hoặc được viết để phục vụ DBA, không phải client. Với dynamic SQL, lỗi procedure có thể lộ cả SQL source.

Lựa chọn:

1. Stored function trả status/result code được định nghĩa rõ nếu use case thích hợp.
2. Ứng dụng xác nhận caller/action và chuyển **known code** sang public domain error.
3. Unexpected `RAISE EXCEPTION` vẫn được mask thành generic error.
4. Không cho client chọn stored function name hoặc SQL fragment từ raw input.
5. Kiểm grants/`SECURITY DEFINER`/search_path và least privilege riêng.

**Không lộ SQL error không có nghĩa nuốt lỗi stored procedure và tiếp tục transaction**; xử lý rollback/state chính xác.

## 34. GraphQL: `errors` có thể chứa SQL bên trong `extensions`

Một GraphQL resolver lỗi có thể tạo:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "relation internal_invoice does not exist",
      "path": ["invoice"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "sql": "SELECT * FROM internal_invoice"
      }
    }
  ]
}
~~~

Khác với REST, GraphQL execution có thể trả `data` một phần và `errors` đồng thời; HTTP status phụ thuộc GraphQL-over-HTTP transport và loại lỗi. Nhưng **dù status là `200`**, `errors[].message`, `extensions`, `originalError` và debug stack vẫn là dữ liệu công khai nếu đến client.

Một hướng Apollo Server formatter minh họa:

~~~js
const SAFE_CODES = new Set([
  "BAD_USER_INPUT",
  "UNAUTHENTICATED",
  "FORBIDDEN",
  "NOT_FOUND"
]);

function formatPublicGraphqlError(formattedError) {
  const rawCode = formattedError.extensions?.code;
  const code = SAFE_CODES.has(rawCode)
    ? rawCode
    : "INTERNAL_SERVER_ERROR";

  const messages = {
    BAD_USER_INPUT: "Dữ liệu không hợp lệ.",
    UNAUTHENTICATED: "Cần xác thực.",
    FORBIDDEN: "Không có quyền truy cập.",
    NOT_FOUND: "Không tìm thấy tài nguyên.",
    INTERNAL_SERVER_ERROR: "Không thể xử lý yêu cầu."
  };

  return {
    message: messages[code],
    extensions: {code}
  };
}
~~~

**Giới hạn bảo mật:** Nếu các resolver/plugins được phép tự gắn `extensions.code="BAD_USER_INPUT"` với chi tiết nhạy cảm, formatter chỉ dựa vào raw code có thể phân loại sai. Production cần tin **domain error types được kiểm soát**, giữ lại `path`/`locations` khi contract yêu cầu và áp error masking phù hợp framework version.

Không copy nguyên `formattedError.extensions`, `originalError`, stack hoặc SQL query sang public JSON.

## 35. Gateway/gRPC: lỗi có thể bị biến đổi lần hai

Trong microservices:

~~~text
DB → Orders Service → gRPC/HTTP Service → API Gateway → Client
~~~

Service A có thể trả `details` chứa raw SQL; Service B/gateway lại tự động đặt `message=upstream.details`, làm lộ query. Bởi vậy:

- Mỗi service boundary cần phân biệt **public domain status** và internal diagnostics.
- Không gửi raw SQL trong gRPC status details/trailers cho untrusted consumers.
- Không để gateway copy `cause.message` hoặc upstream body chưa được kiểm sang response công khai.
- Tránh internal headers tiết lộ DB hostname, driver info hoặc trace attributes.
- Dùng operation ID/request ID xuyên services, nhưng không đưa secrets vào trace propagation.
- Với gateway timeout, policy message/status/cache phải được test độc lập với app handler.

**Một service được gọi “nội bộ” không có nghĩa thông điệp lỗi của nó có thể được công khai nguyên trạng.**

## 36. Structured logging: đủ quan sát mà không ghi raw query

Một event tối thiểu:

~~~json
{
  "requestId": "req_7dc24f",
  "operationId": "publicPages.create.v1",
  "errorCategory": "DB_UNEXPECTED_FAILURE",
  "dependency": "primary-database",
  "durationMs": 286,
  "attempt": 1
}
~~~

Chỉ ghi những fields **được allowlist**, thay vì:

~~~js
// CẦN TRÁNH nếu logger serialize toàn bộ exception.
logger.error({error, requestBody, headers}, "db failed");
~~~

Một số logger có special serializer cho `Error` tự đưa `message`, `stack`, nested cause vào log. Đối với telemetry có khả năng bị truy cập rộng, cần:

- Operation IDs từ code, không phải SQL text.
- Mã category nội bộ ổn định (DB_TIMEOUT, CONFLICT, UNEXPECTED).
- Thời gian, retry attempts, correlation ID.
- Không log Authorization/Cookie/API keys/passwords.
- Không ghi raw input/query params hoặc tenant PII ngoài nhu cầu.
- Nếu cần stack/query template, dùng **restricted diagnostic channel** với retention, audit và redaction.
- Kiểm collector/exporter, không chỉ application logger.

**Không lộ SQL ra API nhưng ghi tất cả SQL và bind values vào một dashboard công khai vẫn là rò rỉ dữ liệu.**

## 37. APM/tracing: kiểm `db.statement` và SQL attributes

Một số observability agents thu thập DB statements, spans, query text hoặc connection metadata. Những field này hữu ích khi tối ưu nhưng có thể chứa:

- SQL literals hoặc comments có thông tin user.
- Bind values/credentials ở một số drivers/configurations.
- Table names và internal DB structure.
- DB host/connection details.
- Query fragments nối từ raw input trong legacy code.

Một chính sách an toàn:

1. Đánh giá agent/SDK **đang chạy thật**, không dựa vào giả định mọi câu SQL đều được chuẩn hóa.
2. Ưu tiên **query fingerprint hoặc application operation name** với data minimization.
3. Tắt capture bind parameters/SQL literals nhạy cảm nếu không có nhu cầu/chính sách phù hợp.
4. Thiết lập retention ngắn và role-based access với restricted traces.
5. Có redaction cả ở exporter/collector và backend observability.
6. Không copy span attributes qua public HTTP headers hoặc GraphQL `extensions`.
7. Test canary strings giả trong staging để xác nhận không bị ghi/xuất nhầm.

SQL error disclosure là vấn đề **toàn bộ đường dữ liệu chẩn đoán**, không chỉ phần `catch` trong controller.

## 38. Authorization, RLS và error messages: không phản chiếu thông tin ngoài quyền

Một caller không được đọc hóa đơn của tenant khác. Nếu SQL query trả lỗi, ứng dụng không nên đưa:

~~~json
{
  "message": "invoice inv_900 belongs to tenant-blue",
  "sql": "SELECT * FROM invoices WHERE id = 'inv_900'",
  "ownerUserId": "user-92"
}
~~~

Ngay cả khi SQL không có injection, đây là **information disclosure/authorization**. Error handling không được cho biết bản ghi thuộc tenant nào, tồn tại hay trạng thái nội bộ nếu caller không có quyền.

Với PostgreSQL Row-Level Security (RLS), role/grants/policy có thể giúp hạn chế rows, nhưng:

- RLS không tự lọc driver error messages.
- DB role có đặc quyền bypass RLS có thể làm lộ dữ liệu khi repository sai.
- `tenantId` trong application context phải là trusted scope.
- Query lỗi vẫn không thể đưa raw SQL/params ra public response.
- `403`/`404` anti-enumeration policy phải được định nghĩa ở business layer, không suy từ DB `42501`.

**Chặn SQL error disclosure không giải quyết BOLA/IDOR**; mỗi resource access vẫn phải có authorization đúng.

## 39. Response status, cache, retry và thông tin công khai

Một lỗi database có thể khiến user muốn thử lại, nhưng public error không nên mô tả chi tiết cách DB vận hành.

Ví dụ lỗi tạm thời có thể retry, nếu API contract cho phép:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 30
X-Request-ID: req_7dc24f
~~~

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Dịch vụ tạm thời không sẵn sàng. Vui lòng thử lại.",
  "requestId": "req_7dc24f"
}
~~~

`Retry-After` là hướng dẫn giao thức **do API quyết định**, không phải giá trị copy từ database wait time hoặc internal failover schedule.

Quan trọng:

- Không khuyến khích retry đối với lỗi validation/authorization không thể thành công nếu request không đổi.
- Với writes, chỉ retry khi có idempotency policy; tránh tạo hai bản ghi/thu tiền hai lần.
- Không để CDN/shared proxy cache lỗi chứa thông tin user/tenant; dùng cache directives phù hợp.
- Nếu lỗi xuất hiện sau khi streaming headers/body bắt đầu, không thể chèn một error JSON hoàn toàn mới vào stream tùy ý.
- Một `500` generic là an toàn về mặt thông tin nhưng không mô tả đầy đủ tình trạng đã commit; API cần quy tắc xử lý **unknown outcome** ở các giao dịch quan trọng.

## 40. Ma trận mapping SQL error: đừng map máy móc theo mã

| DB signal | Ngữ cảnh ứng dụng | Public outcome tham khảo | Điều phải giữ nội bộ |
| --- | --- | --- | --- |
| `23505` | Tạo slug công khai, đúng unique constraint | `409 SLUG_ALREADY_IN_USE` | Constraint name/duplicate value |
| `23505` | Signup email nhạy cảm | Thông báo phù hợp anti-enumeration | Email existence/constraint |
| `23505` | Unique constraint ngoài dự kiến | Generic `500` | Schema/migration details |
| `23503` | Product ID không hợp lệ/không visible | `400`/`404` theo contract | FK name và record ngoài quyền |
| `23503` | Internal relation lỗi | Generic `500` | Schema integrity/debug |
| `23502` | Thiếu field public đã biết | Validation error ở API layer | DB column name |
| `23502` | Missing server-managed value | Generic `500` | Internal code bug |
| `23514` | Rule miền đã khai báo rõ | Domain/validation error nếu map chính xác | Raw CHECK expression |
| `22001` | Public input vượt giới hạn | Validate trước DB; safe field code | SQL type/column |
| `22P02` | Typed ID sai định dạng | `400` nếu kiểm sớm | Raw SQL/type details |
| `40001` | Retry-safe transaction | Bounded retry; lỗi chung nếu hết retries | Serialization internals |
| `40P01` | Deadlock | Bounded retry nếu phù hợp | Lock graph/process IDs |
| `57014` | Server query canceled/timeout | Temporary failure theo policy | Query text/timing internals |
| `08006` | Connection failure | Dependency unavailable | Host/DSN/TLS internals |
| `42501` | DB role thiếu GRANT | Generic internal error | Table/role permissions |
| `25P02` | Transaction đã ở trạng thái failed | Rollback, generic internal error | Original driver exception |
| Unknown | Bất kỳ operation | Default `500`, requestId | Diagnostic metadata giới hạn |

**Một mã SQLSTATE là tín hiệu, không phải quyết định authorization hoặc HTTP response hoàn chỉnh.** Dòng “validation error ở API layer” có nghĩa **API kiểm schema trước DB**; nếu DB vẫn trả `23502` unexpected, không ép nó thành lỗi người dùng chỉ để né `500`.

## 41. Unit test: Node.js mapping không phản chiếu raw DB error

Dùng `node:test` và `node:assert/strict` với functions từ các mục 24–25:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("known slug conflict được map sang mã an toàn", () => {
  const raw = Object.assign(new Error(
    'duplicate key value violates unique constraint'
  ), {
    code: "23505",
    constraint: "uq_public_pages_tenant_slug",
    detail: "Key (slug)=(secret-tenant-slug) already exists"
  });

  const mapped = classifyCreatePageDbError(raw);
  assert.ok(mapped instanceof ApiDomainError);
  assert.equal(mapped.code, "SLUG_ALREADY_IN_USE");

  const publicValue = publicErrorDescriptor(mapped);
  assert.deepEqual(publicValue, {
    code: "SLUG_ALREADY_IN_USE",
    status: 409,
    message: "Tên định danh đã được sử dụng."
  });
});

test("không map unique violation của constraint khác", () => {
  const raw = Object.assign(new Error("internal info"), {
    code: "23505",
    constraint: "uq_users_private_email",
    detail: "Private email exists"
  });

  assert.equal(classifyCreatePageDbError(raw), null);
  assert.deepEqual(publicErrorDescriptor(raw), {
    code: "INTERNAL_ERROR",
    status: 500,
    message: "Không thể xử lý yêu cầu vào lúc này."
  });
});

test("DB permission error không tự thành API forbidden", () => {
  const raw = Object.assign(new Error(
    "permission denied for table secrets"
  ), {code: "42501"});

  const mapped = publicErrorDescriptor(raw);
  assert.equal(mapped.status, 500);
  assert.equal(mapped.message.includes("secrets"), false);
});

test("raw SQLSTATE và stack không có trong public DTO", () => {
  const raw = Object.assign(new Error(
    "SELECT * FROM private_table"
  ), {
    code: "57014",
    sql: "SELECT * FROM private_table",
    parameters: ["SECRET-TEST-TOKEN"]
  });

  const publicText = JSON.stringify(publicErrorDescriptor(raw));

  for (const secret of [
    "SELECT", "private_table", "SECRET-TEST-TOKEN",
    "57014", "parameters", "stack", "sql"
  ]) {
    assert.equal(publicText.includes(secret), false);
  }
});
~~~

Đây là tests **mapping thuần**; chúng không chứng minh mọi HTTP code path, framework default response hoặc proxy đều an toàn. Dùng fake test values, không dùng production query/credentials.

## 42. HTTP integration test: injected DB error vẫn trả safe JSON

Một test seam:

~~~js
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

// createApp({repository, recordSafeFailure}) là app factory
// của dự án, với central error handler được cấu hình thật.

test("raw SQL exception không lộ qua API response", async () => {
  const dbFailure = Object.assign(
    new Error("relation private_invoices does not exist"),
    {
      code: "42P01",
      query: "SELECT * FROM private_invoices WHERE email=$1",
      parameters: ["SECRET-TEST-TOKEN"],
      detail: "schema=internal",
      cause: new Error("db-private-host:5432")
    }
  );

  const app = createApp({
    repository: {
      findVisibleInvoice: async () => {throw dbFailure;}
    },
    recordSafeFailure: () => {}
  });

  const response = await request(app)
    .get("/api/invoices/inv_test");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const entireResponse = JSON.stringify(response.body);
  for (const secret of [
    "SELECT", "private_invoices", "SECRET-TEST-TOKEN",
    "db-private-host", "schema=internal",
    "42P01", "cause", "stack"
  ]) {
    assert.equal(entireResponse.includes(secret), false);
  }
});
~~~

`createApp`/endpoint là **test factory giả định**, cần tích hợp vào dự án. Cần kiểm cả response **headers** và error serialization của server, không chỉ `response.body`. Với streaming/gateway, test ở layer thực mà caller sử dụng.

Nếu app có authorized known business conflict, viết thêm integration test rằng client nhận `409` với mã ổn định **mà không có tên unique constraint hoặc duplicate value**.

## 43. Python test: exception gốc phải ở ngoài response

Với FastAPI/SQLAlchemy/psycopg, một test tương đương có thể dùng dependency override để repository ném một lỗi giả được kiểm soát.

Bộ tiêu chí cần xác minh:

~~~text
Input request:
  GET /api/pages/private-id

Injected exception:
  message = "SELECT ... FROM internal_pages"
  sqlstate = "23505"
  constraint = "uq_private_users_email"
  params = ["SECRET-TEST-TOKEN"]
  cause = "db-internal:5432"

HTTP response:
  status = 500 (unknown internal error)
  body.code = INTERNAL_ERROR
  body.requestId = nonempty
  body không chứa SQL/params/constraint/host/stack
~~~

Với `TestClient` của FastAPI, cần cấu hình test để **nhận HTTP response của unhandled exception** (ví dụ `raise_server_exceptions=False` khi dùng `TestClient` theo phiên bản hỗ trợ); nếu test client chỉ ném exception lên test runner, đó **không phải** bằng chứng HTTP response đã được mask.

Cần test các bước:

- JSON deserialization/validation trước route.
- Auth/security middleware.
- Exception trong transaction manager và dependency cleanup.
- Error handler của framework/ASGI server.
- Response gửi qua reverse proxy ở môi trường staging.
- Logs/trace không ghi canary secret ngoài policy.

## 44. Database integration test: kiểm transaction và constraint thật

Mock lỗi giúp kiểm serialization, nhưng không chứng minh behavior của DB. Với database test cô lập:

1. Tạo fixture có known unique constraint và dữ liệu giả.
2. Gây conflict có chủ đích trong test transaction.
3. Xác minh repository nhận đúng structured code/constraint theo driver version.
4. Xác minh mapping tới public business error trong **đúng operation**.
5. Gây một unique constraint khác và xác nhận nó **không** map nhầm thành slug conflict.
6. Kiểm transaction rollback và không còn partial writes.
7. Nếu retry `40001`/`40P01`, dùng test harness được kiểm soát; không yêu cầu tạo deadlock trên production.
8. Kiểm chỉ số retry, idempotency và không duplicate external side effects.
9. Test với database role có **quyền giống production app**, không chỉ superuser/migration role.
10. Kiểm JSON response qua API gateway nếu có.

Đừng dựng thử các lỗi “thật” bằng cách tự ghép raw SQL từ untrusted strings. Test có thể dùng **fixtures và statements cố định** để kích hoạt những tình huống xác định.

## 45. Kiểm soát debug mode và cấu hình production

Những nơi dễ làm lỗi SQL xuất hiện trở lại:

- Framework “show detailed error” hoặc verbose exception page.
- ORM debug SQL logging và parameter logging.
- GraphQL `includeStacktraceInErrorResponses`/debug extensions.
- Background queue dashboard công khai serialized exception.
- Admin support portal phản chiếu raw driver error.
- API gateway/proxy default error template.
- Sentry/APM/trace exporter capture raw SQL/params mà thiếu access control.
- Query builder exception có custom `toJSON()` quá rộng.
- SDK frontend tự hiển thị `error.response.debug`.

Quy trình kiểm:

~~~text
Configuration review
     ↓
Staging with production-like settings
     ↓
Inject fake DB error with canary strings
     ↓
Inspect public HTTP/GraphQL/gRPC responses
     ↓
Inspect restricted logs/traces with approved access
     ↓
Confirm no metadata leakage or regressions
~~~

**Đừng chỉ kiểm một cờ như `NODE_ENV=production`.** Cần negative integration tests bởi một controller có thể tự viết `res.json(error)` bất kể framework debug mode.

## 46. Khi phát hiện SQL error đã bị lộ: quy trình ứng phó

Nếu ứng dụng đã trả raw SQL message/query/params ra bên ngoài:

1. **Xác định ranh giới bị ảnh hưởng:** API endpoint, GraphQL field, gateway, debug page hay log endpoint?
2. **Đánh giá dữ liệu:** chỉ tên bảng/cột/SQL template, hay đã có PII, token, credentials và bind values?
3. **Ngăn lộ tiếp:** sửa public handler, bỏ raw exception serialization, tắt verbose debug, sửa proxy fallbacks.
4. **Xem lại traces/CDN/logs:** liệu lỗi đã được cache, lưu hoặc forward ra ngoài policy?
5. **Xử lý credentials nếu cần:** rotate/revoke theo incident response policy, không coi xóa response là đủ.
6. **Kiểm SQL injection/authorization song song:** lỗi lộ query có thể gợi ý code cũng dựng query không an toàn hoặc thiếu scope.
7. **Sửa root cause:** chọn framework error mapper, repository exception adapter, known business errors được review.
8. **Thêm tests:** canary raw SQL, nested `cause`, constraint names, account enumeration và response headers.
9. **Audit các endpoint tương tự:** ORM/driver/shared middleware cùng path có thể bị lộ.
10. **Cập nhật runbook:** request ID, category, operation ID và kênh chẩn đoán có quyền.

Không đưa raw query chứa dữ liệu thật vào issue tracker công khai. Chỉ chia sẻ chứng cứ đã được phép và có kiểm soát với đội xử lý sự cố.

## 47. Các tình huống tự phân tích

**Tình huống A — API trả `error.message` từ PostgreSQL.**

*Phân tích:* Có thể lộ SQL, table/constraint, dữ liệu trong detail hoặc stack. Dùng central mapper tạo public DTO mới.

**Tình huống B — Prepared statement đúng nhưng API trả `error.detail`.**

*Phân tích:* Query binding ngăn injection ở value context, nhưng không ngăn disclosure qua exception; cần output boundary.

**Tình huống C — `23505` của email signup được trả “Email đã tồn tại”.**

*Phân tích:* Có nguy cơ enumeration. Chọn response phù hợp threat model và kênh xác minh.

**Tình huống D — Một `23505` trên slug công khai bị map thành `500`.**

*Phân tích:* Vẫn an toàn về disclosure nhưng UX có thể kém; nếu biết đúng operation/constraint, có thể map an toàn sang `409`.

**Tình huống E — DB role thiếu `SELECT`, driver báo `42501`.**

*Phân tích:* Không tự biến thành user `403`; thường là cấu hình/permission DB lỗi cần internal investigation.

**Tình huống F — Transaction bị deadlock, API retry vô hạn.**

*Phân tích:* Cần rollback, bounded retry với backoff và idempotency. Không public lock details.

**Tình huống G — GraphQL `errors[].extensions` chứa raw SQL.**

*Phân tích:* Dù HTTP status có thể là `200`, response vẫn lộ query. Cần formatError/error masking.

**Tình huống H — Admin debug dashboard hiển thị full SQL và bind values.**

*Phân tích:* Cũng là data exposure nếu dashboard/retention/ACL không phù hợp. Dùng data minimization và restricted telemetry.

**Tình huống I — API trả `404` cho tenant khác nhưng lỗi FK kể tên bản ghi.**

*Phân tích:* Error path có thể bypass privacy policy. Tránh raw FK/owner details và kiểm resource permissions.

**Tình huống J — ORM version mới thay `.orig`/`.meta`, mapper bắt sai.**

*Phân tích:* Không fallback trả raw error; regression test và default-deny generic response.

**Tình huống K — Backend đã trả safe JSON nhưng CDN vẫn cache error cũ có stack.**

*Phân tích:* Kiểm caches, gateway error pages và incident cleanup, không chỉ application code.

**Tình huống L — Unique check chạy trước insert nên “không bao giờ” có `23505`.**

*Phân tích:* Concurrent requests vẫn có thể gây uniqueness race. Database constraint là authority; xử lý known conflict có chủ đích.

## 48. Checklist code review và triển khai

- [ ] Input values được parameterize; không ghép raw user data vào SQL.
- [ ] Query có tenant/owner/ACL scope; không nhầm authorization với injection prevention.
- [ ] Không đưa `error.message`, `error.sql`, `error.query`, `error.params`, `error.parameters` vào public JSON.
- [ ] Không expose SQLSTATE/vendor code, constraint/index/table/column names theo mặc định.
- [ ] Không serialize nguyên exception/cause/ORM `parent`, `original`, `meta`, `stack`.
- [ ] Có public error catalog và **default-deny mapper**.
- [ ] Known business errors dựa trên operation + structured code + known constraint khi thích hợp.
- [ ] Không map `23505` tự động thành một thông điệp cho mọi trường hợp.
- [ ] Unique conflict nhạy cảm không gây account/resource enumeration ngoài policy.
- [ ] Foreign-key/check/not-null/data errors không bị biến thành false-positive validation response.
- [ ] Transaction failure rollback đúng, không tiếp tục trong aborted transaction.
- [ ] Retry serialization/deadlock có giới hạn, dựa trên operation retry-safe.
- [ ] Writes dùng idempotency/outbox nếu có khả năng retry external side effects.
- [ ] Không tự động map DB privilege error thành API authorization status.
- [ ] Connection timeout/availability errors không tiết lộ DSN/host/topology.
- [ ] Logs/traces thu operation ID, error category, request ID, duration có giới hạn.
- [ ] Không log raw SQL/bind values/tokens qua telemetry mặc định.
- [ ] Restricted diagnostics có access control, masking, retention, audit.
- [ ] API errors có HTTP status, public code, safe detail, requestId theo contract.
- [ ] Nếu dùng RFC 9457, extensions cũng phải được review và sanitized.
- [ ] GraphQL `errors[].message/extensions` không copy ORM/driver internals.
- [ ] gRPC/gateway/proxy không phản chiếu raw upstream error.
- [ ] Framework debug/ORM SQL logging/default error pages được kiểm thực tế.
- [ ] Error responses không bị cache sai principal/tenant.
- [ ] Có unit tests cho known/unknown mapping, vendor version changes.
- [ ] Có integration tests với database thật cho constraints/transaction behavior.
- [ ] Có negative tests response body/headers chứa canary SQL/secret/host/stack.
- [ ] Có kiểm thử path trước controller, nested resolver và streaming errors.
- [ ] Có monitoring error rates/retry saturation mà không công bố SQL.
- [ ] Có runbook ứng phó khi lỗi đã lộ query hoặc credentials.

## 49. Ghi nhớ

- **Không lộ SQL error** là nguyên tắc giữ thông tin về database query, schema, driver, constraint, bind values và stack ở **kênh chẩn đoán được kiểm soát**, không đưa thẳng vào API error.
- **SQLSTATE là tín hiệu nội bộ, không phải public API contract.** Cần xét operation/constraint/độ nhạy dữ liệu; unknown errors mặc định generic.
- **SQL injection prevention, authorization và error masking là ba lớp khác nhau.** Prepared statements không thay việc phân quyền, và error masking không sửa truy vấn nối chuỗi nguy hiểm.
- **Constraint violations không đồng nghĩa lỗi user:** unique slug có thể trở thành `409`, nhưng unique email có thể gây enumeration; `42501` DB privilege không tự là user `403`.
- **Deadlock/serialization/timeout cần rollback, bounded retry và idempotency policy**, không được giấu lỗi bằng cách retry vô hạn hoặc công bố lock/query internals.
- **Public response được tạo từ allowlist field/code; internal observability phải có data minimization.** Correlation ID cho phép debug mà không lộ raw SQL.
- **Kiểm thử tại public boundary** gồm REST, GraphQL, gateway, framework defaults, headers, logs và traces; cả error xảy ra trước controller hoặc sau khi response bắt đầu.
- Kiến trúc bền vững kết hợp **parameterized query + resource authorization + least-privilege DB roles + structured error classification + generic fallback + negative end-to-end tests**.



