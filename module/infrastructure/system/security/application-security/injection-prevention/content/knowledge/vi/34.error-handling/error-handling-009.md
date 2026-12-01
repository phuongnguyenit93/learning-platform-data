# Exception mapping

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **exception mapping** là chuyển lỗi từ parser, thư viện, database, hạ tầng hoặc nghiệp vụ thành **phản hồi API có ngữ nghĩa ổn định**, không đơn thuần là đổi tên exception.
- Phân biệt **validation failure, authentication failure, authorization failure, domain conflict, dependency failure, transaction conflict và unexpected bug**; chọn hành vi HTTP/GraphQL/gRPC phù hợp.
- Xây **public error catalog** với code, status, title, message, retry guidance và correlation ID; không phản chiếu SQL/NoSQL query, stack trace, internal path, secrets, token hay exception cause.
- Hiểu cách **mapping theo loại lỗi + operation context + resource policy**, thay vì kiểm chuỗi `error.message`, tin `error.code` do client gửi hoặc ánh xạ toàn bộ lỗi SQLSTATE thành một HTTP code.
- Dùng **default-deny mapping** cho lỗi không xác định; tránh biến mọi lỗi thành `400` hoặc bắt ngoại lệ rồi trả thành công giả.
- Thiết kế exception boundaries, wrapping/cause chain, transaction rollback, idempotent retry, cancellation và timeout.
- Triển khai ví dụ Node.js/TypeScript, Express, Python/FastAPI, SQLAlchemy, Java/Spring, GraphQL và gRPC.
- Viết unit/integration tests kiểm **public response, error logging, quyền truy cập, concurrency, cache và những đường lỗi nằm ngoài controller**.
- Phân biệt mapping an toàn với phòng chống injection tại sink: dùng SQL parameter binding, NoSQL operator allowlists, authorization và contextual output handling **ngay cả khi API đã ẩn internal exceptions**.

Bài thuộc chương **Error handling**, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection; các biện pháp gồm tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. **Exception mapping** là một lớp ở ranh giới **internal failure → external response**: nó giảm rò rỉ chi tiết và giúp client xử lý lỗi, nhưng **không thay thế** các rào chống injection và phân quyền ở nơi thực thi. `SPECIAL_NOTE` được cung cấp rỗng; không có ràng buộc học thuật bổ sung.

## 1. Vì sao cần exception mapping?

Giả sử client gọi:

~~~http
POST /api/reports
Content-Type: application/json
Authorization: Bearer [token-gia]

{"name":"Báo cáo Q4","pageSize":20}
~~~

Trong cùng một endpoint có thể phát sinh:

- Body JSON không parse được.
- Trường `pageSize` không đúng kiểu hoặc vượt giới hạn.
- Session hết hạn.
- User không có quyền tạo report trong workspace này.
- Tên report đã tồn tại theo quy tắc nghiệp vụ.
- Repository gặp SQL unique violation hoặc deadlock.
- Dịch vụ tạo PDF tạm thời không phản hồi.
- Một bug gây `TypeError`/`NullPointerException`.

Nếu API trả thẳng `exception.message`, client buộc phải suy đoán chuỗi message của framework/driver, và nhiều nhánh sẽ làm lộ thông tin nội bộ.

**Exception mapping** tạo một hợp đồng chung:

~~~json
{
  "code": "REPORT_NAME_CONFLICT",
  "message": "Tên báo cáo đã được sử dụng trong không gian làm việc này.",
  "requestId": "req_7f82c1"
}
~~~

Hoặc với lỗi không rõ nguyên nhân:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể xử lý yêu cầu vào lúc này.",
  "requestId": "req_7f82c1"
}
~~~

Client nhận **code ổn định và thông điệp có thể sử dụng**, trong khi server vẫn giữ chi tiết đủ để điều tra theo request ID.

## 2. Exception gốc không phải API contract

Exception do thư viện ném có thể mang:

~~~text
type: QueryFailedError
code: 23505
constraint: uq_reports_workspace_name
detail: Key (workspace_id, name)=(w_12, Q4) already exists
sql: INSERT INTO reports ...
parameters: [...]
stack: src/repositories/ReportRepository.ts:83
cause: postgres driver error
~~~

Những trường này phục vụ **chẩn đoán nội bộ**. Chúng không được tự động trở thành JSON schema công khai. Một ORM upgrade có thể thay `error.message` hoặc `error.meta`; client không nên phụ thuộc vào những chi tiết đó.

Ngược lại, error code `REPORT_NAME_CONFLICT` là một phần của **public contract** do ứng dụng chủ động duy trì qua các phiên bản.

Tách hai đối tượng:

~~~text
Internal exception:
  type + cause + diagnostic details + stack + driver codes

Public API problem:
  code + safe message + HTTP semantics + optional requestId
~~~

Không có yêu cầu phải serialize toàn bộ internal exception chỉ vì nó được bọc trong một class tên `ApiError`.

## 3. Luồng trust boundary

~~~mermaid
flowchart TD
  A["Untrusted request / external event"] --> B["Parse + schema validation"]
  B --> C["Authentication + authorization"]
  C --> D["Business service"]
  D --> E["Repository / DB / third-party"]
  E --> F{"Thành công?"}
  F -->|"Có"| OK["Approved result"]
  F -->|"Không"| G["Internal exception + cause chain"]
  G --> H["Operation-aware classifier"]
  H --> I{"Known approved public condition?"}
  I -->|"Có"| J["Public error catalog"]
  I -->|"Không"| K["Generic internal/dependency response"]
  J --> L["HTTP/GraphQL/gRPC adapter"]
  K --> L
  G --> M["Restricted telemetry + correlation ID"]
  G -. "Không serialize nguyên lỗi" .-> L
~~~

Ranh giới bảo mật nằm giữa `G` và `L`: từ **exception chứa dữ liệu chẩn đoán** sang **representation chỉ chứa field được phép**.

Bên cạnh đó, validation/authorization/query safety trước `G` vẫn phải chính xác. **Ẩn thông báo SQL không làm một truy vấn nối chuỗi trở nên an toàn.**

## 4. Bốn loại quyết định khác nhau

Đừng trộn các câu hỏi sau:

| Quyết định | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Classification** | Nội bộ đã xảy ra loại lỗi nào? | Unique violation, timeout, invalid JSON |
| **Public mapping** | Client được biết điều gì? | `409 REPORT_NAME_CONFLICT` |
| **Recovery** | Hệ thống có retry/rollback không? | Retry cả transaction có giới hạn |
| **Telemetry** | Người vận hành cần quan sát gì? | Operation ID, category, latency, requestId |

Một SQLSTATE `40001` cho biết transaction có serialization failure; **nó không tự quyết định** HTTP status, public message hay có retry an toàn hay không.

Một lỗi `403` từ upstream không chứng minh caller cuối cùng thiếu quyền: có thể là service account nội bộ thiếu permissions. Cần phân loại theo **operation và trust boundary thật**.

## 5. Những thành phần của một exception mapping policy

Policy tối thiểu nên nêu:

1. **Tập known domain error codes** mà client được phép xử lý.
2. **HTTP status/protocol status** cho từng code, theo API contract.
3. **Thông điệp an toàn** và cách localization; không copy raw driver message.
4. **Nguồn xác thực quyết định**: ai tạo domain error và context nào chứng minh nó hợp lệ?
5. **Default behavior** cho unexpected exceptions.
6. **Error boundaries**: controller, middleware, gateway, worker, GraphQL resolver, stream.
7. **Quy tắc retry/cancellation/rollback** theo action và idempotency.
8. **Correlation/observability**: requestId, operation name, error category.
9. **Data classification** cho logs, traces và message templates.
10. **Kiểm thử dương tính/âm tính** cho mapping và disclosure.
11. **Versioning/backward compatibility** của public error contract.
12. **Ranh giới quyền**: tránh tiết lộ user/resource existence không được phép.

Nếu code có hàng chục `catch` mỗi nơi tự trả JSON, đó là dấu hiệu cần một **central public boundary** cộng với những nơi phân loại **domain errors** một cách có chủ đích.

## 6. Phân loại theo nguồn nhưng không rập khuôn

Một ma trận nền tảng:

| Loại lỗi | Tín hiệu thường gặp | Hành vi công khai tham khảo |
| --- | --- | --- |
| HTTP/body parsing | Malformed JSON, unsupported content type | `400`/`415` theo contract |
| Schema/field validation | Kiểu/range/enum không hợp lệ | `400` hoặc `422` |
| Authentication | Không có/không hợp lệ credentials | `401` |
| Authorization | Không có quyền trên action/resource | `403`, đôi khi `404` |
| Not found | Resource không tồn tại hoặc không visible | `404` |
| Known business conflict | Slug trùng, state transition bị cấm | `409` nếu phù hợp |
| Optimistic concurrency | Version/ETag không khớp | `409` hoặc `412` theo contract |
| Rate limiting | Quá quota | `429` |
| Unexpected DB/driver/ORM | Missing column, unknown SQLSTATE | Generic `500` |
| Upstream unavailable | Dependency fail, gateway failure | `502`/`503`/`504` theo thực tế |
| Bug nội bộ | TypeError, invariant violated | Generic `500` |
| Client canceled | Request/stream đã đóng | Kết thúc/cancel an toàn; có thể không còn response |

**Status là ngữ nghĩa của API**, không phải bản sao của vendor error code. Không phải mọi DB unique violation đều là lỗi `409` công khai; không phải mọi database permission error đều là HTTP `403` dành cho user.

## 7. Public error DTO: kiểu dữ liệu riêng

Dạng JSON đơn giản:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {"field":"pageSize","code":"OUT_OF_RANGE"}
  ],
  "requestId": "req_7f82c1"
}
~~~

Nên xây DTO mới với các property allowlisted, không dùng:

~~~js
// KHÔNG AN TOÀN với error object từ driver/ORM.
res.status(500).json({
  ...error,
  message: error.message,
  cause: error.cause,
  debug: error.stack
});
~~~

Các nguyên tắc:

- `code`: mã của ứng dụng, được định nghĩa sẵn.
- `message`: text an toàn từ catalog, không nhận raw error message.
- `fieldErrors`: tên **public request fields**, không phải DB columns hay relation paths nhạy cảm.
- `requestId`: opaque, không chứa PII, không cấp quyền xem logs.
- `status`: chính xác với transport; client không phải đoán từ message.
- `details`/`extensions` nếu có: chỉ các fields đã review, không arbitrary object.
- Không echo raw request body, headers, authorization tokens, SQL params hoặc stack trace.

## 8. RFC 9457 Problem Details

Với REST/HTTP, một lựa chọn là **RFC 9457 Problem Details for HTTP APIs**. Ví dụ:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.test/problems/report-name-conflict",
  "title": "Tên báo cáo đã được sử dụng",
  "status": 409,
  "detail": "Vui lòng chọn tên khác.",
  "code": "REPORT_NAME_CONFLICT",
  "requestId": "req_7f82c1"
}
~~~

Các trường chuẩn gồm `type`, `title`, `status`, `detail`, `instance` (nếu cần); `code` và `requestId` là extension members.

Điểm cần lưu ý:

- Media type phù hợp: `application/problem+json`.
- `type` là **URI định danh loại vấn đề**, không phải link do client cung cấp.
- HTTP status line vẫn là status của response; `status` trong body cần nhất quán.
- `detail` là thông tin thích hợp cho caller, không phải `error.message` nội bộ.
- `instance` có thể dùng tham chiếu sự cố nhưng không buộc phải là URL truy cập công khai.
- Problem Details **không tự sanitize**: nếu nhét SQL vào `detail`, vẫn lộ SQL.

Một API có error envelope riêng không nhất thiết phải đổi format ngay; mục tiêu là **một contract công khai rõ và ổn định**.

## 9. Known error và unknown exception

Thay vì blacklist tên class của thư viện, dùng **default deny**:

~~~text
Input error đã biết, được code tạo:
  → public validation code + field code

Permission denial được authz xác nhận:
  → public access/not-found policy

Business conflict được operation xác nhận:
  → approved domain code

DB/driver/service error chưa biết:
  → generic internal/dependency response + restricted telemetry
~~~

Cần phân biệt **lỗi có type hợp lệ** với **lỗi có nguồn đáng tin**. Một package bên thứ ba có thể ném object chứa `code="BAD_USER_INPUT"` nhưng message lại là raw SQL. Không tự tin `error.code` hoặc `extensions.code` từ mọi tầng.

Một internal exception có thể giữ `cause` nhằm phục vụ điều tra, nhưng **không serialize cause chain** qua public error boundary.

## 10. Thứ tự ưu tiên khi map lỗi

Một thứ tự thiết kế hợp lý:

1. Nếu request **không được parse**: trả lỗi parser/public transport tương ứng.
2. Nếu **validation** theo public schema thất bại: trả input field codes được duyệt.
3. Nếu **chưa xác thực**: trả authn error, không gọi repository chỉ để xác định chi tiết.
4. Nếu **không có quyền**: authz quyết định `403`/`404` theo resource exposure policy.
5. Nếu một **domain invariant được xác minh** thất bại: trả known business error.
6. Nếu downstream hạ tầng lỗi: phân loại khả năng retry và dependency status, không lộ upstream internals.
7. Với mọi lỗi còn lại: generic `500` và correlation ID.

Đây là **thứ tự logic**, không phải yêu cầu mọi API phải chạy lại các checks sau khi DB ném lỗi. Khi một repository đã ném unique violation, handler cần xét **operation context** thay vì suy ra identity/authorization từ lỗi SQL.

**Không sửa lỗi phân quyền bằng cách chuyển exception của DB thành thông báo “Forbidden” tùy ý.** Quyền user là quyết định của application authz, không phải database connection grants.

## 11. Exception taxonomy theo “có thể public hay không”

Một cách chia:

~~~text
PublicDomainError:
  server-created code thuộc catalog
  không mang raw driver detail

ValidationFailure:
  public field codes thuộc schema
  không echo raw input

DependencyFailure:
  category + retry policy
  internal cause không public

UnexpectedFailure:
  không biết trước
  generic public response
  restricted diagnostic event
~~~

Không dùng một boolean `isOperational=true` để cho qua mọi message: “operational error” có thể vẫn chứa SQL, table names hoặc PII. Tốt hơn là **mapping sang public descriptor mới**, thay vì để lỗi tự quyết định format của chính nó.

## 12. Error mapping không phải error swallowing

Anti-pattern:

~~~js
try {
  await chargeCustomer();
  return {ok: true};
} catch {
  return {ok: true}; // SAI: thông báo thành công giả.
}
~~~

Tác hại:

- Client nghĩ thao tác đã hoàn tất trong khi DB transaction rollback.
- Hệ thống có thể tạo duplicates khi client retry.
- Audit và reconciliation mất khả năng xác định trạng thái thật.
- Security monitoring bỏ qua failures có ý nghĩa.
- External side effects có thể đã xảy ra một phần.

Hướng đúng: **bảo toàn semantic thất bại**, rollback/compensate khi cần, trả trạng thái tương ứng và chỉ **giảm thông tin nội bộ** trong thông báo công khai. Đối với operation đã commit nhưng response thất bại, cần thiết kế idempotency/status lookup thay vì chỉ trả “thành công” hoặc retry mù.

## 13. Validation mapping: chỉ đưa public field names vào lỗi

Ví dụ API nhận:

~~~json
{
  "name": "Báo cáo quý",
  "pageSize": 10000
}
~~~

Nếu schema công bố `pageSize` từ 1 đến 100, lỗi có thể là:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {"field":"pageSize","code":"OUT_OF_RANGE"}
  ]
}
~~~

Không trả raw parser/ORM error có tên cột `reports.internal_quota`, SQL statement hoặc toàn bộ request body.

Nguyên tắc:

- Validation dựa trên **public request schema**, không vào bảng/cột DB.
- `fieldErrors` chỉ gồm public fields và codes được review.
- Không echo raw input như passwords, access tokens, email hoặc PII.
- Không đưa regex, stack trace hoặc internal DTO paths vào JSON.
- Phân biệt malformed JSON (`400`) và schema-invalid data (`400`/`422` theo contract).
- Validation **không thay authentication hoặc authorization**. Một `tenantId` đúng format chưa chắc thuộc người gọi.

## 14. Authentication mapping không tiết lộ nội bộ xác thực

Sai:

~~~json
{
  "message": "JWT signature check failed at auth.internal",
  "keyId": "kid_private_9",
  "userEmail": "someone@example.test"
}
~~~

Hướng công khai:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTH_REQUIRED",
  "message": "Cần xác thực để tiếp tục."
}
~~~

`WWW-Authenticate` và body cần tuân thủ authentication scheme và API contract; không tự gắn raw token, JWT claims hoặc identity-service stack vào message.

Signup, login và password-reset còn có nguy cơ **account enumeration**: cùng một public code có thể chưa đủ nếu status/timing/response size khác nhau theo việc tài khoản tồn tại. Xử lý theo threat model và abuse controls của từng luồng.

## 15. Authorization mapping theo principal, resource, action

Một user đăng nhập yêu cầu `GET /api/projects/p_999` nhưng dự án thuộc tenant khác. Có thể dùng `403` hoặc `404` theo chính sách tiết lộ resource existence.

Điều không được làm:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "Project p_999 belongs to tenant-b",
  "ownerId": "user-92"
}
~~~

Điều cần làm:

1. Xác thực principal/tenant/scope từ **trusted server context**.
2. Kiểm quyền **từng resource/action**, không chỉ “đã đăng nhập”.
3. Với row-level data, gắn tenant/owner/ACL predicates vào repository query khi thích hợp.
4. Với field-level data, dùng DTO/projection/resolver authorization.
5. Chọn public `403`/`404` dựa trên chính sách, không dựa vào `SQLSTATE 42501`.
6. Không để error messages hoặc cache tiết lộ sự tồn tại của data ngoài quyền.

**Exception mapping không sửa BOLA/IDOR** nếu SQL đã trả unauthorized rows. Nó chỉ đảm bảo error output không tiết lộ thêm dữ liệu.

## 16. Domain errors: sở hữu ngữ nghĩa nghiệp vụ

Một API có thể cho phép chọn slug công khai:

~~~json
{
  "slug": "winter-campaign"
}
~~~

Nếu slug đã được dùng trong đúng scope, API có thể trả:

~~~json
{
  "code": "WORKSPACE_SLUG_TAKEN",
  "message": "Tên định danh đã được sử dụng."
}
~~~

Điều kiện để map:

- Operation đúng là tạo/chỉnh slug được công khai.
- Sự trùng lặp đã được xác nhận bằng domain logic hoặc known DB constraint.
- Caller được phép biết thông tin uniqueness đó.
- Mã và message không mang raw SQL, keys, constraint names hay data ngoài quyền.

Với unique email khi signup, công khai “Email đã tồn tại” có thể làm lộ account existence; mapping phải xét **độ nhạy cảm của resource**, không chỉ database error category.

## 17. SQLSTATE/driver errors cần operation-aware adapter

Một số mã PostgreSQL hay gặp:

| SQLSTATE | Loại lỗi | Mapping cần xem xét |
| --- | --- | --- |
| `23505` | Unique violation | Operation/constraint và privacy policy |
| `23503` | Foreign key violation | Reference visibility, tenant, integrity |
| `23502` | Not-null violation | Public validation hay lỗi server-managed field |
| `23514` | Check violation | Rule miền được công bố hay schema bug |
| `22001` | String data right truncation | Validator nên kiểm trước DB |
| `22P02` | Invalid text representation | Parse typed value, không lộ raw SQL |
| `40001` | Serialization failure | Retry toàn transaction nếu an toàn |
| `40P01` | Deadlock | Rollback, bounded retry theo policy |
| `57014` | Query canceled | Timeout/cancel context, không mặc định `504` |
| `42501` | Insufficient DB privilege | Không tự biến thành user `403` |
| `08006` | Connection failure | Dependency availability, giấu DSN/hostname |

Ví dụ adapter chỉ áp cho thao tác tạo slug:

~~~js
function classifyCreateWorkspace(error) {
  if (
    error?.code === "23505" &&
    error?.constraint === "uq_workspaces_tenant_slug"
  ) {
    return "WORKSPACE_SLUG_TAKEN";
  }
  return null;
}
~~~

Không dùng chung rule `23505 → WORKSPACE_SLUG_TAKEN` cho các bảng khác. Với SQLite, MySQL, SQL Server, Prisma hoặc SQLAlchemy, error shape và codes có thể khác. Dùng adapter riêng và tests theo vendor/version.

**SQLSTATE là dữ liệu chẩn đoán**, không tự trở thành public API error code.

## 18. NoSQL/search backend errors cũng cần rào thông tin

MongoDB, Elasticsearch hoặc một search engine có thể trả exception chứa tên collection/index, filter, aggregation pipeline, query DSL, shard/host và fields nội bộ.

Sai:

~~~js
catch (error) {
  res.status(500).json({
    message: error.message,
    details: error
  });
}
~~~

Hướng đúng:

- Input validation cho field/operator/filter/sort keys.
- Dùng **structured query builders** với operators do code quyết định.
- Repository chỉ tạo domain error với known conditions.
- Unknown driver errors đi qua generic public mapper.
- Logs/traces không dump toàn bộ filter hoặc aggregation pipeline chứa PII.
- Error UI không phản chiếu raw search syntax diagnostics.

Một JSON filter parse thành công vẫn có thể gây **NoSQL injection** nếu keys như operators được chuyển trực tiếp vào query engine. Exception mapper không thay query-shape allowlist.

## 19. External dependency errors: không phản chiếu upstream status mù quáng

Nếu object storage trả `403`, có thể do **service credential của ứng dụng** thiếu quyền, không phải user cuối thiếu quyền tạo report.

Sai:

~~~js
return res.status(upstream.status)
  .json(upstream.errorBody);
~~~

Tình huống tương tự:

- Upstream `404` là internal resource missing.
- Upstream `429` là quota của service account.
- Upstream `500` chứa vendor debug fields.
- Gateway timeout làm caller không biết operation đã commit hay chưa.

Thiết kế **dependency adapter** xác định operation, expected status, retryability, idempotency và safe failure category. Chỉ giữ public statuses/messages do API sở hữu; không truyền raw upstream hostname, error message, credentials hoặc URLs nội bộ.

## 20. Retry không tự suy ra từ exception class

Một lỗi có vẻ tạm thời không có nghĩa retry luôn an toàn:

~~~text
DB serialization failure:
  rollback transaction → có thể retry unit of work

GET object storage timeout:
  thường có thể retry trong giới hạn

Payment POST timeout:
  không rõ charge đã xử lý chưa → cần idempotency/reconciliation

Create order timeout:
  có thể đã commit → không tạo lại mù quáng
~~~

Các nguyên tắc:

1. Bounded attempts, exponential backoff/jitter và time budget.
2. Chỉ retry operation được xác nhận retry-safe.
3. Với PostgreSQL serialization/deadlock, retry **toàn transaction**, không chỉ statement cuối.
4. Không phát external side effects trước commit rồi retry.
5. Không chồng retries từ client/gateway/service/SDK thành retry storm.
6. Khi hết budget, public mapping vẫn phải đúng tình trạng/contract.
7. Telemetry giữ attempt count/category nhưng không raw SQL/headers/PII.

Không dùng `message.includes("timeout")` làm quyết định duy nhất.

## 21. Transaction rollback và unknown outcome

Cần phân biệt:

- **Definitely rolled back:** server xác nhận transaction không commit.
- **Definitely committed:** ứng dụng đã nhận commit success.
- **Unknown outcome:** mất kết nối hoặc timeout khi gửi commit/command, không biết external side effect đã hoàn thành chưa.

Với giao dịch nhạy cảm, có thể cần:

- Idempotency key được lưu, scoped theo actor/operation.
- Transactional outbox cho event/notification.
- Status lookup endpoint có authorization.
- Reconciliation workflow với audit.
- Mã public riêng cho “trạng thái đang xác minh” nếu client contract hỗ trợ.

**Mapping generic `503` + “hãy thử lại” có thể không đủ** khi request có thể đã thành công. Xác định outcome/retry semantics là trách nhiệm nghiệp vụ riêng, không chỉ là thông báo lỗi.

## 22. Typed public error catalog trong TypeScript

Một thiết kế giúp hạn chế accidental raw message:

~~~ts
const PUBLIC_ERRORS = {
  VALIDATION_ERROR: {
    status: 400,
    message: "Dữ liệu yêu cầu không hợp lệ."
  },
  AUTH_REQUIRED: {
    status: 401,
    message: "Cần xác thực."
  },
  ACCESS_DENIED: {
    status: 403,
    message: "Không có quyền thực hiện yêu cầu."
  },
  NOT_FOUND: {
    status: 404,
    message: "Không tìm thấy tài nguyên."
  },
  WORKSPACE_SLUG_TAKEN: {
    status: 409,
    message: "Tên định danh đã được sử dụng."
  },
  REPORT_NAME_TAKEN: {
    status: 409,
    message: "Tên báo cáo đã được sử dụng."
  }
} as const;

type PublicCode = keyof typeof PUBLIC_ERRORS;

class DomainFailure extends Error {
  constructor(readonly publicCode: PublicCode) {
    super(publicCode);
    this.name = "DomainFailure";
  }
}

function mapFailure(error: unknown) {
  if (
    error instanceof DomainFailure &&
    Object.hasOwn(PUBLIC_ERRORS, error.publicCode)
  ) {
    const item = PUBLIC_ERRORS[error.publicCode];
    return {
      status: item.status,
      code: error.publicCode,
      message: item.message
    };
  }

  return {
    status: 500,
    code: "INTERNAL_ERROR",
    message: "Không thể xử lý yêu cầu vào lúc này."
  };
}
~~~

Đây là ví dụ mapping **lỗi nghiệp vụ đã biết**. `DomainFailure` chỉ do trusted service/repository adapters phát sinh sau điều kiện đã kiểm. Nếu code third-party có khả năng tự tạo class này với mã không phù hợp, cần siết ranh giới và review nguồn phát sinh.

Không có constructor nhận free-form public `message` từ driver; unknown errors fail closed. TypeScript chỉ bảo vệ compile-time, còn runtime phải kiểm các giá trị đến từ plugin/JavaScript.

## 23. Adapter theo nghiệp vụ thay vì global SQLSTATE mapping

Một chức năng tạo report dùng PostgreSQL driver:

~~~ts
async function createReport(
  db: DbClient,
  principal: Principal,
  input: {name: string}
) {
  // Validation và assertCanCreateReport(principal) đã chạy.
  try {
    const result = await db.query(
      `INSERT INTO reports (workspace_id, name)
       VALUES ($1, $2)
       RETURNING id`,
      [principal.workspaceId, input.name]
    );
    return result.rows[0];
  } catch (error: unknown) {
    const pg = error as {
      code?: unknown;
      constraint?: unknown;
    };

    if (
      pg?.code === "23505" &&
      pg.constraint === "uq_reports_workspace_name"
    ) {
      throw new DomainFailure("REPORT_NAME_TAKEN");
    }
    throw error;
  }
}
~~~

`DbClient`/`Principal` là interface của ứng dụng cần định nghĩa theo dự án. Code minh họa ngắn để nhấn mạnh **operation-specific interpretation**:

- `23505` chỉ được chuyển thành `REPORT_NAME_TAKEN` tại repository operation tạo report có constraint phù hợp.
- Không trả constraint name, SQL query hay `error.detail` ra HTTP.
- `workspaceId` phải là trusted authorization scope, không lấy raw body làm authority.
- Nếu driver trả một error structure khác, fallback vẫn generic.
- Không dùng `REPORT_NAME_TAKEN` để map lỗi unique email hoặc quota nội bộ.

## 24. Lỗi ngoài business controller cũng cần mapping

Nhiều ngoại lệ có thể phát sinh:

~~~text
Client
  ↓
HTTP parser / proxy / body limit
  ↓
Authentication / rate middleware
  ↓
JSON parser / schema validator
  ↓
Controller / service / repository
  ↓
Response serializer / stream
~~~

Cần kiểm:

- Invalid JSON và body quá lớn.
- Unsupported method/media type.
- Auth middleware và rate-limiter denial.
- GraphQL document parse/validation errors.
- ORM transaction cleanup/connection pooling.
- Response serializer lỗi hoặc headers đã gửi.
- WebSocket/subscription operation errors.
- Async job, webhook callback hoặc gateway fallback.

**Một central controller `catch` không đảm bảo tất cả public error paths đã được map.** Cần adapters tại framework/gateway và tests trên deployed transport.

## 25. Node.js/Express: central error boundary

Với `mapFailure()` ở mục 22, Express có thể dùng middleware cuối chuỗi:

~~~ts
import express from "express";
import {randomUUID} from "node:crypto";

const app = express();

app.use((req, res, next) => {
  // Sinh request ID phía server.
  res.locals.requestId = randomUUID();
  res.setHeader("X-Request-ID", res.locals.requestId);
  next();
});

app.use(express.json({limit: "64kb"}));

// Đăng ký routes và authentication middleware tại đây.

app.use((
  error: unknown,
  req: express.Request,
  res: express.Response,
  next: express.NextFunction
) => {
  const mapped = mapFailure(error);

  safeTelemetry({
    requestId: res.locals.requestId,
    operationId: "http.request",
    category: mapped.code
  });

  if (res.headersSent) return next(error);

  res.setHeader("Cache-Control", "no-store");
  return res.status(mapped.status).json({
    code: mapped.code,
    message: mapped.message,
    requestId: res.locals.requestId
  });
});
~~~

`safeTelemetry` là helper nội bộ cần triển khai, không được dump raw exception. Route handlers và phần authentication/authorization được lược bỏ trong ví dụ. Error handler với bốn tham số phải đăng ký **sau routes**; async error propagation cần khớp Express 4/5 hay framework hiện sử dụng.

Sai:

~~~ts
res.status(500).json({
  ...error,
  message: error.message,
  stack: error.stack
});
~~~

Nó chuyển internal exception thành API contract. Nếu streaming headers đã được gửi, không thể an toàn đổi một response đang dở sang JSON error mới; cần dừng/đóng stream theo protocol và ghi telemetry riêng.

## 26. Parser errors trong Express: map có chủ đích

JSON parser, upload middleware, authentication và rate limiter có thể ném lỗi **trước controller**. Đừng map tất cả thành generic `500`, nhưng cũng đừng trả raw message hoặc raw request body.

Một adapter framework-specific có thể trả:

~~~json
{
  "code": "INVALID_JSON",
  "message": "Nội dung JSON không hợp lệ."
}
~~~

Đối với `413 Payload Too Large`, `415 Unsupported Media Type`, `405 Method Not Allowed`, `429 Too Many Requests`, hãy định nghĩa thông điệp công khai và headers phù hợp.

Hàm phân loại cần dựa vào **documented type/code/status từ middleware thực sự chạy**, không vào `error.message.includes("Unexpected token")`. Cẩn thận với các exception có `.body`, `.expose` hoặc `.status`: không tự sao chép mọi thuộc tính vào response. Test malformed JSON chứa chuỗi canary giả để bảo đảm response không echo nguyên input.

## 27. Python/FastAPI: map domain exceptions và unknown exceptions

Ví dụ FastAPI:

~~~python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from uuid import uuid4

app = FastAPI(debug=False)

PUBLIC_CATALOG = {
    "VALIDATION_ERROR": (400, "Dữ liệu không hợp lệ."),
    "ACCESS_DENIED": (403, "Không có quyền thực hiện."),
    "REPORT_NAME_TAKEN": (409, "Tên báo cáo đã được sử dụng."),
}

class DomainFailure(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(DomainFailure)
async def known_error(request: Request, exc: DomainFailure):
    if exc.code in PUBLIC_CATALOG:
        status, message = PUBLIC_CATALOG[exc.code]
        code = exc.code
    else:
        status, message = 500, "Không thể xử lý yêu cầu."
        code = "INTERNAL_ERROR"
    return JSONResponse(
        status_code=status,
        headers={"Cache-Control": "no-store"},
        content={
            "code": code,
            "message": message,
            "requestId": request.state.request_id,
        },
    )

@app.exception_handler(Exception)
async def unknown_error(request: Request, exc: Exception):
    # Telemetry nội bộ có category/requestId, không public str(exc).
    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store"},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Không thể xử lý yêu cầu.",
            "requestId": getattr(request.state, "request_id", "unavailable"),
        },
    )
~~~

Đoạn này minh họa cách xây **public response mới**. Production cần handlers cụ thể cho `HTTPException`, request validation/Pydantic errors, security middleware và các error paths ngoài router. `debug=False` không ngăn một route tự trả `{"detail": str(exc)}`. Kiểm framework version và actual HTTP response.

## 28. SQLAlchemy/psycopg: adapter trước public boundary

SQLAlchemy có thể bọc DBAPI error thành `IntegrityError`, với `.orig` là nguyên nhân gốc và `.statement`/`.params` có thể chứa query/values.

~~~python
from sqlalchemy.exc import IntegrityError

def create_report(session, principal, input_data):
    try:
        with session.begin():
            report = Report(
                workspace_id=principal.workspace_id,
                name=input_data.name,
            )
            session.add(report)
            session.flush()
            report_id = report.id
        return report_id
    except IntegrityError as exc:
        original = exc.orig
        sqlstate = getattr(original, "sqlstate", None)
        diag = getattr(original, "diag", None)
        constraint = getattr(diag, "constraint_name", None)

        if (
            sqlstate == "23505" and
            constraint == "uq_reports_workspace_name"
        ):
            raise DomainFailure("REPORT_NAME_TAKEN") from None

        raise
~~~

`Report` là ORM model và session được quản lý ở application; ví dụ phụ thuộc PostgreSQL DBAPI có diagnostics phù hợp. Code thực cần transaction semantics đúng, có permission, input validation và integration tests.

Không trả:

~~~python
return {
    "message": str(exc),
    "statement": exc.statement,
    "params": exc.params,
}
~~~

Nếu driver không có diagnostic fields như mong đợi, mapper **không tự đoán bằng raw message** mà để generic fallback. Ẩn params trong ORM logging là kiểm soát khác, không thay public error mapper.

## 29. Java/Spring: exception translation không tự che thông tin

Spring có thể chuyển JDBC errors thành `DataAccessException`, `DataIntegrityViolationException` hoặc `DuplicateKeyException`. Chúng vẫn có root causes và SQL metadata.

Sai:

~~~java
// KHÔNG AN TOÀN.
@ExceptionHandler(DataAccessException.class)
public ResponseEntity<String> leak(DataAccessException e) {
    return ResponseEntity.status(500)
        .body(e.getMostSpecificCause().getMessage());
}
~~~

Hướng an toàn bằng `@RestControllerAdvice`:

~~~java
@RestControllerAdvice
public class ApiErrorAdvice {
    @ExceptionHandler(DomainException.class)
    public ResponseEntity<Map<String, Object>> known(
        DomainException exception, HttpServletRequest request
    ) {
        PublicProblem problem = catalog.lookup(exception.getCode());
        String requestId = trustedRequestId(request);

        return ResponseEntity.status(problem.status()).body(Map.of(
            "code", problem.code(),
            "message", problem.message(),
            "requestId", requestId
        ));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception, HttpServletRequest request
    ) {
        return ResponseEntity.status(500).body(Map.of(
            "code", "INTERNAL_ERROR",
            "message", "Không thể xử lý yêu cầu.",
            "requestId", trustedRequestId(request)
        ));
    }
}
~~~

Các types/helpers/imports là **pseudocode cấu trúc**, cần tự triển khai và kiểm unknown codes trong `catalog.lookup` để fail closed. Spring 6+ có `ProblemDetail` nếu API dùng RFC 9457. Kiểm cả lỗi ngoài controller như Spring Security filter chain và default error endpoint.

## 30. GraphQL: xử lý `errors` và `extensions`

GraphQL execution có thể trả partial data cùng errors:

~~~json
{
  "data": {"report": null},
  "errors": [{
    "message": "Không thể tải báo cáo.",
    "path": ["report"],
    "extensions": {"code": "INTERNAL_SERVER_ERROR"}
  }]
}
~~~

Vấn đề là raw resolver exceptions có thể xuất hiện trong `errors[].message`, `extensions`, `originalError` hoặc stacktrace. Một Apollo-style formatter:

~~~js
function formatPublicGraphQLError(formattedError) {
  const messages = {
    BAD_USER_INPUT: "Dữ liệu không hợp lệ.",
    UNAUTHENTICATED: "Cần xác thực.",
    FORBIDDEN: "Không có quyền truy cập."
  };

  // Production phải xác minh nguồn lỗi trusted domain/validation.
  const candidate = formattedError.extensions?.code;
  const code = Object.hasOwn(messages, candidate)
    ? candidate
    : "INTERNAL_SERVER_ERROR";

  return {
    message: messages[code] ?? "Không thể xử lý yêu cầu.",
    extensions: {code}
  };
}
~~~

**Ví dụ này không tự xác minh trusted error origin.** Nếu một resolver/plugin tự gắn public-looking code cho một internal exception, cần policy khác để phân loại đúng. Giữ `path`/`locations` nếu client contract yêu cầu, nhưng không copy raw `extensions` hoặc ORM query. GraphQL-over-HTTP có status behavior riêng; một lỗi field có thể đến client trong response HTTP `200`, vẫn phải được mask.

## 31. gRPC/gateway: status nội bộ không tự thành status công khai

Trong gRPC có các mã như `INVALID_ARGUMENT`, `UNAUTHENTICATED`, `PERMISSION_DENIED`, `NOT_FOUND`, `ALREADY_EXISTS`, `FAILED_PRECONDITION`, `RESOURCE_EXHAUSTED`, `UNAVAILABLE`, `DEADLINE_EXCEEDED`, `INTERNAL`.

Một upstream service báo `PERMISSION_DENIED` vì **service account thiếu quyền đọc bucket**. Nếu gateway chuyển nguyên sang user `403`, nó đã nhầm **quyền của service identity** với **quyền người dùng cuối**.

Một mapping an toàn cần:

1. Xác định operation và service boundary.
2. Phân biệt domain error mà caller được phép biết với dependency failure.
3. Không phản chiếu raw upstream `details`, trailers, SQL, hostname hoặc credentials.
4. Giữ request/trace ID đã kiểm soát để điều tra.
5. Cân nhắc retry/idempotency trước khi chuyển một timeout thành response hướng dẫn thử lại.
6. Test HTTP → gRPC → repository → gRPC → HTTP ở public gateway.
7. Không giả định mọi mã gRPC có HTTP status tương ứng 1:1 trong mọi kiến trúc.

**Một error từ dịch vụ nội bộ vẫn có thể chứa dữ liệu không nên đưa ra internet.**

## 32. Correlation ID thay vì đưa stack trace ra response

Public response:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể xử lý yêu cầu.",
  "requestId": "req_7f82c1"
}
~~~

Restricted telemetry:

~~~json
{
  "requestId": "req_7f82c1",
  "operationId": "reports.create.v2",
  "errorCategory": "DB_UNEXPECTED",
  "durationMs": 218,
  "attempt": 1
}
~~~

Các nguyên tắc:

- Sinh ID phía server, hoặc chỉ chấp nhận ID đã được trusted gateway xác minh và giới hạn độ dài/ký tự.
- Không phản chiếu `X-Request-ID` thô chứa newline hoặc attacker-controlled content.
- RequestId là **khóa tương quan**, không cấp quyền đọc logs.
- Không dùng email, username, secret, SQL hoặc input body làm request ID.
- Với async workers, có trace/causation IDs nhưng vẫn xác định actor/scope riêng.
- Không trả debug SQL/host/stack trong response headers dưới tên `X-Debug-*`.
- Nếu hệ thống logging lỗi, public error handler vẫn trả safe response.

## 33. Logging: ghi metadata tối thiểu, không dump exception object

Không nên:

~~~js
logger.error({
  error,
  requestBody,
  headers,
  sql: error.sql
});
~~~

Các logger có thể tự serialize `error.message`, `stack` và nested `cause`. Thay bằng một event allowlisted:

~~~js
safeLogger.error({
  operationId: "reports.create.v2",
  requestId: trustedRequestId,
  category: "DB_CONFLICT_UNEXPECTED",
  durationMs: Math.max(0, durationMs)
});
~~~

Rủi ro trong observability:

- ORM SQL logging có cả bind parameters, tokens/PII.
- APM/tracing bắt DB statement, raw query literals hoặc connection metadata.
- Metric labels chứa message/URL/user ID gây high-cardinality và data leak.
- Log exports sang CSV/HTML có thể tạo output injection ở trình xem.
- Dashboard có quyền đọc rộng hơn phạm vi dữ liệu nó chứa.
- Retention/replication/bên thứ ba làm dữ liệu nhạy cảm sống lâu hơn dự kiến.

Khi bắt buộc cần stack hoặc query fingerprint, giữ trong **restricted diagnostic channel** với redaction, access control, audit và retention. Không coi nó là nội dung thích hợp cho public API.

## 34. Redaction không chỉ là thay chữ “password”

Một phương pháp quá hẹp:

~~~js
const safe = rawMessage.replaceAll(
  "password=",
  "password=[REDACTED]"
);
~~~

Nó không phát hiện bí mật nằm ở SQL literals, bind arrays, nested JSON, `cause`, Cookie, Authorization header, DSN, file paths hoặc driver-specific metadata.

Giải pháp:

1. **Tránh thu thập raw sensitive fields** từ đầu nếu có thể.
2. Chỉ cho những telemetry attributes do ứng dụng xác định.
3. Giới hạn độ dài, số lượng fields và độ sâu của events.
4. Mask tại logging SDK, collector và backend khi cần.
5. Tách public error DTO khỏi internal diagnostic object.
6. Kiểm bằng canary strings giả trong staging.
7. Quản lý permissions/retention của observability backend.

**Không đưa một exception qua regex “sanitize” rồi gửi nó cho client.** Tạo một public error DTO mới từ catalog.

## 35. Side channels và enumeration

Dù đã ẩn SQL text, API vẫn có thể làm lộ thông tin qua:

- `404` so với `403` cho tài nguyên ngoài tenant.
- `409` email đã tồn tại ở signup.
- Lỗi chỉ xuất hiện khi ID thực tồn tại.
- Response body size hoặc thời gian khác biệt giữa hai nhánh.
- Cache phục vụ error body của principal khác.
- Retry-after hoặc lỗi index/constraint đặc biệt theo record.

Giảm rủi ro bằng:

- Authorization trên principal/tenant/resource/action.
- API policy về conceal existence.
- Public errors tránh nêu owner/tenant mà caller không có quyền biết.
- Rate limits và monitoring probing.
- Cache isolation, không share nhầm response nhạy cảm.
- Test cross-user/cross-tenant, không chỉ happy path.

Mapping là một lớp trong **information disclosure prevention**, không thay truy vấn có tenant scope, field-level authorization hoặc phòng chống injection ở sink.

## 36. Unit tests: known errors và unknown fallback

Với `DomainFailure`/`mapFailure` ở mục 22:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

test("known error trả public descriptor", () => {
  assert.deepEqual(
    mapFailure(new DomainFailure("REPORT_NAME_TAKEN")),
    {
      status: 409,
      code: "REPORT_NAME_TAKEN",
      message: "Tên báo cáo đã được sử dụng."
    }
  );
});

test("unknown driver error không lộ query", () => {
  const raw = Object.assign(
    new Error("SELECT * FROM private_reports"),
    {
      code: "23505",
      sql: "SELECT * FROM private_reports",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-internal:5432")
    }
  );

  const result = mapFailure(raw);
  assert.equal(result.status, 500);
  assert.equal(result.code, "INTERNAL_ERROR");

  const body = JSON.stringify(result);
  for (const value of [
    "SELECT", "private_reports", "SECRET-TEST-TOKEN",
    "db-internal", "23505", "parameters", "stack"
  ]) {
    assert.equal(body.includes(value), false);
  }
});

test("object tự khai public code không được tin", () => {
  const fake = {
    publicCode: "REPORT_NAME_TAKEN",
    message: "raw SQL from driver"
  };

  assert.equal(mapFailure(fake).code, "INTERNAL_ERROR");
});
~~~

Đây là tests minh họa của **mapping thuần**; chúng phải chạy cùng module/bộ transpiler TS mà dự án sử dụng. Không dùng credentials thật để tạo exception canary.

## 37. Test SQLSTATE mapping phải kiểm đúng constraint/operation

Với `classifyCreateWorkspace()` ở mục 17:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("constraint slug đúng được nhận diện", () => {
  assert.equal(classifyCreateWorkspace({
    code: "23505",
    constraint: "uq_workspaces_tenant_slug"
  }), "WORKSPACE_SLUG_TAKEN");
});

test("unique email không thành slug conflict", () => {
  assert.equal(classifyCreateWorkspace({
    code: "23505",
    constraint: "uq_users_email",
    detail: "person@example.test exists"
  }), null);
});

test("unknown error không dựa raw message", () => {
  assert.equal(classifyCreateWorkspace({
    code: "UNKNOWN",
    message: "duplicate key for slug"
  }), null);
});
~~~

Các kiểm thử này bảo đảm **default deny** trong adapter, nhưng không thay DB integration test. Sau khi nâng ORM/driver hoặc đổi migrations/constraint names, chạy lại tests với error shape mới.

## 38. HTTP integration test: kiểm response sau serializer

Một test factory nhận fake repository để mô phỏng lỗi:

~~~js
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

// createApp({repository, safeTelemetry}) là test seam
// của ứng dụng; không phải helper có sẵn.

test("DB error không lộ qua API response", async () => {
  const raw = Object.assign(
    new Error("relation private_reports does not exist"),
    {
      sql: "SELECT * FROM private_reports",
      parameters: ["SECRET-TEST-TOKEN"],
      cause: new Error("db-private-host:5432")
    }
  );

  const app = createApp({
    repository: {
      createReport: async () => {throw raw;}
    },
    safeTelemetry: () => {}
  });

  const response = await request(app)
    .post("/api/reports")
    .send({name: "Quarterly report"});

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const body = JSON.stringify(response.body);
  for (const secret of [
    "SELECT", "private_reports", "SECRET-TEST-TOKEN",
    "db-private-host", "sql", "cause", "stack"
  ]) {
    assert.equal(body.includes(secret), false);
  }
});
~~~

`createApp` là dependency-injected test app do dự án triển khai. Cần kiểm response **headers**, cache policy, auth middleware, proxy/gateway và cả default error pages.

Chỉ unit test một mapper không chứng minh GraphQL/gRPC, framework parsing hoặc streaming paths an toàn.

## 39. Ma trận kiểm thử Exception mapping

| Đường lỗi | Tín hiệu | Public behavior kỳ vọng |
| --- | --- | --- |
| JSON parser | Malformed body chứa canary | `400`, không echo body |
| Schema validation | Field ngoài range | Public field code |
| Authentication | Token sai/hết hạn | `401`, không lộ JWT internals |
| Authorization | Record tenant khác | `403`/`404` theo policy |
| Business conflict | Report name trùng | Known `409` khi phù hợp |
| SQL unique khác | `23505` unknown constraint | Generic error |
| SQL FK/NOT NULL | `23503`/`23502` unexpected | Không lộ schema |
| SQL deadlock | `40P01` | Bounded retry/rollback |
| Serialization | `40001` | Retry toàn transaction nếu safe |
| DB role | `42501` | Không tự là API `403` |
| DB unavailable | Connection failure | Safe dependency status |
| NoSQL | Filter/collection in exception | Không raw query |
| Upstream service | Internal `403` | Không tự echo thành user `403` |
| GraphQL | Raw resolver exception | Mask message/extensions |
| gRPC | Detailed status/trailer | Không leak metadata |
| Gateway/proxy | Default error page | Không internal hosts/versions |
| Cache | Error của tenant A | Không phục vụ tenant B |
| Stream | Error sau headers | Không chèn JSON sai protocol |
| Worker | Job failure | Status/audit đúng actor |
| Telemetry | SQL/secret canary | Redaction/ACL |
| Unknown error | Arbitrary object | Generic default |
| Deployment | Debug toggled | No public stack/query |

Ngoài status/body, cần kiểm database state và external side effects sau mutation failure, để phát hiện **“catch rồi trả thành công”**.

## 40. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai |
| --- | --- |
| `res.json(error)` | Dump exception internals |
| `message=error.message` | Lộ SQL, PII, stack |
| `23505 → 409` toàn cục | Không xét constraint và privacy |
| `42501 → user 403` | DB grants khác user permissions |
| Upstream `403 → public 403` | Nhầm service identity và user |
| Catch mọi lỗi trả `400` | Client bị quy trách nhiệm sai |
| Catch rồi báo `200 OK` | Thành công giả |
| Retry vô hạn sau timeout | Duplicate side effects/retry storm |
| Filter `SELECT` khỏi message | Không đủ cho query/cause/params |
| Chỉ tắt debug mode | Custom handler vẫn có thể leak |
| Error class có chữ Public là safe | Có thể mang raw data |
| Tin GraphQL `extensions.code` mọi nguồn | Dễ phân loại sai |
| User gửi requestId tùy ý | Log/header injection và correlation sai |
| Log full error + headers | Lộ PII/token/SQL |
| Mapping chỉ trong controller | Bỏ proxy, parser, auth, stream |
| Chỉ unit test mapper | Không chứng minh public response |
| Error mapping thay authorization | Vẫn có BOLA/IDOR |
| Error mapping thay prepared SQL | Vẫn SQL injection |

## 41. Tình huống tự phân tích

**A — API trả lỗi PostgreSQL `error.message`.**

*Phân tích:* Driver message có thể chứa SQL/constraint. Unknown internal error phải dùng generic public response và correlation ID.

**B — Email signup ném `23505`.**

*Phân tích:* Có thể là account enumeration hoặc một constraint khác. Cần mapping theo operation/constraint và privacy policy.

**C — Object storage trả `403`.**

*Phân tích:* Có thể service credentials sai, không phải user thiếu quyền. Dùng dependency adapter.

**D — Payment timeout sau khi gửi command.**

*Phân tích:* Không biết outcome; dùng idempotency và reconciliation, không retry mù.

**E — GraphQL formatter tin mọi `extensions.code`.**

*Phân tích:* Xác minh nguồn domain/validation error và xây public response mới, không copy raw extensions.

**F — Error về project khác tenant chứa owner ID.**

*Phân tích:* Lộ resource metadata ngoài quyền. Kiểm authz và dùng conceal-existence policy.

**G — Handler chuyển failure thành `200 OK`.**

*Phân tích:* Không được che failure semantics. Kiểm commit/rollback và báo trạng thái thật.

**H — Transaction bị serialization failure.**

*Phân tích:* Retry cả unit of work trong giới hạn, rollback cũ, không chỉ statement lỗi.

**I — Team tắt debug page nhưng route còn `res.json(err)`.**

*Phân tích:* Test public boundary vẫn phát hiện leak; sửa handler.

**J — Logger ghi toàn bộ SQL params vào dashboard dùng chung.**

*Phân tích:* An toàn response chưa đủ. Giới hạn telemetry data và quyền truy cập.

**K — Proxy tạo lỗi với internal hostname trước route.**

*Phân tích:* Mapping cần bao phủ cả reverse proxy/default error templates.

**L — ORM upgrade thay constraint metadata.**

*Phân tích:* Fallback phải generic, bổ sung adapter/regression tests; không đưa raw message ra ngoài để chữa lỗi.

## 42. Checklist code review

- [ ] Public error catalog có codes, status, safe messages và versioning.
- [ ] Unknown exceptions mặc định generic response.
- [ ] Không serialize raw error, stack, cause, SQL/NoSQL query, params hoặc secret.
- [ ] Mapping phân biệt parser, validation, authn, authz, domain, dependency và bug.
- [ ] Domain error chỉ từ trusted server code và operation context.
- [ ] SQLSTATE/ORM codes không được copy làm public messages.
- [ ] Unique conflicts chỉ map khi đúng known constraint/resource privacy policy.
- [ ] Không dùng database permission error để quyết định HTTP `403` cho user.
- [ ] Không phản chiếu upstream HTTP/gRPC status/detail mù quáng.
- [ ] Authz theo principal/tenant/resource/action chạy độc lập exception mapping.
- [ ] SQL values có bound parameters, identifiers và NoSQL operators có allowlist.
- [ ] RFC 9457 `detail` và extensions chỉ chứa approved data.
- [ ] GraphQL errors/extensions được mask, không lộ ORM/driver internals.
- [ ] Transaction rollback đúng, không trả success giả.
- [ ] Retry có giới hạn và tương thích idempotency/unknown outcome.
- [ ] Parser/auth/filter/gateway/streaming paths đều có error policy.
- [ ] RequestId opaque, do server tạo/validate, không là capability token.
- [ ] Logging/tracing dùng fields đã duyệt, redaction, ACL và retention.
- [ ] Không log raw body/Authorization/Cookie/SQL bind values mặc định.
- [ ] Có unit tests known/unknown mapping và fake public errors.
- [ ] Có integration tests SQLSTATE/driver semantics khi cần.
- [ ] Có negative HTTP/GraphQL/gRPC tests với canary SQL/stack/secrets.
- [ ] Có kiểm database state và external side effects sau exceptions.
- [ ] Có kiểm cache không cross-tenant và proxy default error pages.
- [ ] Upgrade framework/ORM/driver đều chạy regression tests.
- [ ] Có runbook khi lỗi đã làm lộ credentials/PII.

## 43. Rollout và versioning exception mapping

Thay đổi mapping có thể gây breaking changes khi client phụ thuộc vào HTTP status/public code. Quy trình đề xuất:

1. Liệt kê consumers và các public codes đang dùng.
2. Định nghĩa schema/contract tests cho status, code và optional fields.
3. Review privacy/authorization và retry semantics của mỗi code.
4. Thêm negative tests với canary SQL, secrets, nested causes.
5. Chạy staging với chính framework/gateway configuration dự kiến.
6. Theo dõi known-vs-unknown error rate và retry saturation.
7. Rollout theo version/canary, có rollback path.
8. Không mở debug output công khai chỉ để giải quyết client mismatch.
9. Cập nhật tài liệu SDK và runbook hỗ trợ.

## 44. Khi phát hiện exception mapping làm lộ dữ liệu

Nếu API đã trả query, stack, tokens hoặc internal URLs:

1. Xác định ranh giới bị ảnh hưởng: endpoint, HTTP/GraphQL/gRPC, gateway hay log.
2. Đánh giá dữ liệu có thể đã lộ: chỉ schema metadata hay PII/credentials.
3. Chặn leak bằng safe mapper và loại raw exception serialization.
4. Rà CDN/proxy caches, telemetry exports, logs và dashboards.
5. Rotate/revoke secrets khi incident policy yêu cầu.
6. Sửa root cause tại controller/framework/ORM/formatter.
7. Kiểm SQL injection và authorization riêng nếu cùng path có lỗi.
8. Thêm regression tests chứa fake canary strings.
9. Review các endpoints dùng chung error mapper.
10. Chia sẻ evidence qua kênh hạn quyền; không dán raw secret vào ticket công khai.

## 45. Ghi nhớ

- **Exception mapping** chuyển lỗi nội bộ sang **public error contract**, không phải format lại `error.message`.
- **Phân loại theo loại lỗi và operation context**; không sao chép SQLSTATE/ORM vendor codes hoặc upstream status mù quáng.
- **Known domain errors** chỉ public khi có policy xác nhận; **unknown exceptions mặc định generic** và giữ SQL/params/stack/PII trong hệ thống chẩn đoán hạn quyền.
- **RFC 9457** chuẩn hóa cấu trúc HTTP error nhưng không tự đảm bảo `detail` hoặc extensions an toàn.
- **Retry, rollback và idempotency** là quyết định nghiệp vụ/transaction riêng; mapping không được tạo thành công giả hoặc duplicate side effects.
- **REST, GraphQL, gRPC, gateway, middleware và workers** đều có những lỗi có thể đi theo đường khác nhau; cần kiểm tại boundary thực.
- **Correlation IDs và structured telemetry tối thiểu** cho phép hỗ trợ vận hành mà không cần tiết lộ exception internals.
- **Injection prevention, authorization và exception mapping là các lớp độc lập**. Thiết kế bền vững kết hợp **safe query APIs + quyền đúng + typed domain errors + default-deny public mapping + data-minimized observability + end-to-end negative tests**.



