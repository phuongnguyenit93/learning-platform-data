# User message an toàn — Thông báo lỗi an toàn cho người dùng trong hệ thống phân quyền

## Mục tiêu học tập

Mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS** nhấn mạnh: phải nhận diện **principal, action, resource, context**, phân biệt **authentication** với **authorization**, kiểm soát RBAC/ABAC, quyền trên object và tenant **ở server**, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập.

Trong chương **Error handling**, chủ đề **User message an toàn** tập trung vào câu hỏi: **Khi một thao tác bị từ chối hoặc hệ thống không thể đưa ra quyết định phân quyền đáng tin, thông điệp gửi đến người dùng phải nói gì — và tuyệt đối không nên tiết lộ điều gì?**

Sau bài này, người học có thể:

1. Phân biệt **public user message**, **HTTP/API error contract**, **internal authorization reason**, **audit event** và **support diagnostics**.
2. Chọn phù hợp giữa **401, 403, 404, 409, 429, 500/503** theo trạng thái xác thực, quyền, tính tồn tại có thể công bố và lỗi phụ thuộc.
3. Giữ kín thông tin về **object/tenant không được phép biết**, role/grant cụ thể, policy expressions, account state, raw tokens và kiến trúc nội bộ.
4. Viết thông báo **ngắn, chính xác, có hành động tiếp theo, dễ bản địa hóa và hỗ trợ accessibility**, nhưng không gợi ý cách vượt policy.
5. Áp dụng **deny by default/fail closed** khi thiếu kết quả PDP/PIP hoặc session không đáng tin; không trả thành công chỉ vì cần một UX đẹp.
6. Thiết kế **error envelope an toàn** cho REST, GraphQL, gRPC, batch, background jobs, UI và CLI; quản lý request/correlation ID không bị giả.
7. Thực hành TypeScript xử lý lỗi phân quyền, giới hạn disclosure, audit/telemetry và ma trận kiểm thử BOLA/IDOR, enumeration, cache, timing, tenant isolation.
8. Đánh giá tình huống thực tế và dùng checklist trước khi đưa error handling vào production.

> **Nguyên tắc cốt lõi:** Một thông báo lỗi tốt cần đủ thông tin để người dùng thực hiện bước hợp lệ tiếp theo, nhưng không biến cơ chế từ chối quyền thành một API tra cứu bí mật, dữ liệu hoặc cấu trúc phân quyền.

## 1. Tại sao thông báo lỗi cũng là một ranh giới bảo mật?

Một API cần bảo vệ dữ liệu hóa đơn theo tenant:

~~~http
GET /api/invoices/invoice-81
Authorization: Bearer <token>
~~~

Nếu user An ở tenant **north** yêu cầu một hóa đơn **thuộc south**, một implementation thiếu cẩn trọng có thể trả:

~~~json
{
  "status": 403,
  "message": "Invoice invoice-81 exists in tenant south. Owner: chi@example.test. You need FINANCE_ADMIN_SOUTH permission."
}
~~~

Dù server **đã chặn** việc trả dữ liệu hóa đơn, error này vẫn tiết lộ:

- Hóa đơn **invoice-81 có tồn tại**.
- Nó thuộc tenant **south**.
- Người sở hữu hoặc người liên quan.
- Tên role cụ thể và mô hình quyền nội bộ.
- Một đường gợi ý để attacker tìm cách chiếm quyền.

Vì vậy, **response body, status code, headers, thời gian phản hồi và khác biệt hành vi** đều có thể trở thành kênh lộ thông tin.

Một response thận trọng trong tình huống cần **che existence** có thể là:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Không tìm thấy tài nguyên",
  "status": 404,
  "code": "RESOURCE_UNAVAILABLE",
  "detail": "Tài nguyên không tồn tại hoặc bạn không thể truy cập.",
  "requestId": "req-opaque-81"
}
~~~

Tên domain, error codes và requestId đều chỉ là ví dụ. Một hệ thống có thể chọn text khác, nhưng khi policy đòi che tài nguyên, **không được xác nhận resource thuộc tenant khác hoặc có role nào mở khóa được nó**.

### 1.1. Chặn truy cập không đồng nghĩa chặn rò rỉ

~~~text
Access enforcement:
    attacker cannot receive protected invoice body.

Error confidentiality:
    attacker cannot learn protected invoice metadata
    from the denial response.

Both are required.
~~~

Một PEP có thể DENY đúng nhưng error mapper ở API lại tiết lộ PIP/PDP reason, object owner hay policy grants. Lỗi này khác với BOLA cho phép đọc toàn object, nhưng vẫn là một lỗi **information disclosure** có thể hỗ trợ enumeration và tấn công tiếp theo.

### 1.2. Các nguồn rò rỉ từ error handling

| Kênh | Ví dụ thông tin bị lộ | Cách hạn chế |
| --- | --- | --- |
| **Response body** | Owner, email, tenant, amount, private resource name | Dùng safe public copy |
| **HTTP status** | 403 cho existing, 404 cho missing | Đồng nhất khi conceal-existence |
| **Headers** | Debug policy ID, internal host, upstream trace | Allowlist headers |
| **Timing** | Existing object cần truy vấn PDP, missing trả ngay | Review side channels theo threat model |
| **Response length** | Different payload fields cho existing/hidden | Cùng response contract khi conceal |
| **Redirect** | Đến URL admin hoặc tenant private | Kiểm redirect target và quyền |
| **Frontend notifications** | Toast chứa raw exception/message | Hiển thị message catalog, không dump errors |
| **Logs hiển thị cho user** | Stack trace, SQL, role expressions | Tách support audit khỏi public UI |
| **GraphQL extensions** | Internal resolver/SQL error | Sanitize error object |
| **gRPC status details** | Internal resource ownership metadata | Limit public status details |
| **Batch item errors** | Items của tenant khác tồn tại | Per-item disclosure policy |
| **Email/push/webhook** | Private payment/project metadata | Nội dung tối thiểu và đúng người nhận |
| **Caching/CDN** | User B nhận response chứa details của A | Private/no-store, đúng cache key |
| **Localization** | Translation chứa placeholder nội bộ | Bản dịch an toàn, không render context tùy ý |

### 1.3. Cân bằng minh bạch và bảo mật

**Không phải mọi 403 đều phải biến thành 404.** Nếu user đã được phép biết một tài nguyên tồn tại và hiểu vì sao mình bị chặn, 403 có thể phù hợp và UX tốt hơn. Mục tiêu không phải giấu tất cả thông tin trong mọi hoàn cảnh; mục tiêu là **chỉ công bố thông tin mà caller có quyền biết**.

Ví dụ:

- User được quyền xem **payment-81** nhưng không được **approve** nó: có thể trả **403** cùng thông báo an toàn như “Bạn không có quyền phê duyệt giao dịch này.”
- User không được biết một tài liệu bí mật có tồn tại: có thể trả **404** như tài liệu thật sự không tồn tại.
- User chưa đăng nhập: **401** cùng hướng dẫn đăng nhập nếu đó là một protected API dùng HTTP authentication.
- User đã đăng nhập nhưng xác thực bổ sung chưa đủ: response cần diễn tả **step-up required** theo API contract, không tự cấp quyền.

**Disclosure policy là một phần của authorization**, không chỉ là lựa chọn câu chữ sau khi PDP ra quyết định.

## 2. Phân biệt thông điệp công khai và lý do nội bộ

Một phép kiểm có thể có nhiều kết quả:

~~~text
authenticated actor: user:an
action: invoice.read
requested id: invoice-S81
actual resource tenant: south
caller active tenant: north
object policy: DENY
internal reason: TENANT_SCOPE_MISMATCH
public disclosure: CONCEAL_EXISTENCE
execution: BLOCKED
~~~

Kết quả này cần được biểu diễn ở **hai lớp khác nhau**:

1. **Public response:** thông tin tối thiểu theo policy và UI contract; không xuất actual tenant, owner hoặc internal reasons.
2. **Internal audit/diagnostics:** thông tin đủ để bảo mật/vận hành điều tra, có quyền xem và bảo vệ riêng.

### 2.1. Không trả nguyên PDP/PIP reason cho client

Một policy engine có thể có internal reasons như:

~~~text
ROLE_MISSING: finance.read.all_tenants
OBJECT_OWNER_MISMATCH: resource.ownerId != actor.id
TENANT_MISMATCH: south vs north
ABAC_DENY: deviceTrustLevel=LOW
POLICY_RULE_ID: prod-finance-allow-17
PIP_TIMEOUT: authz-graph-db-shard-3
~~~

Thông tin này **có ích trong audit bảo vệ** nhưng không phải public message. Tùy tình huống, public response nên rút gọn thành:

~~~json
{
  "code": "ACCESS_DENIED",
  "message": "Bạn không có quyền thực hiện thao tác này.",
  "requestId": "req-opaque-82"
}
~~~

hoặc conceal-existence:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.",
  "requestId": "req-opaque-83"
}
~~~

Không gửi **policy trace** hoặc danh sách roles cần có như một hình thức hỗ trợ debug cho caller không được phép biết chúng.

### 2.2. Public message, error code và support request ID

| Trường | Mục đích | Public được không? |
| --- | --- | --- |
| code | Mã ổn định để client quyết định UX hợp lệ | Có, nếu không leak trạng thái riêng |
| message/detail | Câu ngắn giải thích điều người dùng có thể làm | Có, qua catalog |
| status | HTTP status hoặc protocol status | Có, theo contract |
| requestId | Tham chiếu tra cứu hỗ trợ | Có nếu opaque, server-issued |
| retryAfter | Hướng dẫn thử lại khi policy phù hợp | Có nếu không leak secret/queue state |
| internalReason | Lý do chi tiết từ PDP | Thường không |
| policyId/policyExpression | Nội dung chính sách | Không mặc định |
| resourceTenantId/ownerEmail | Metadata có thể nhạy cảm | Chỉ nếu caller có quyền biết |
| accessToken/OTP | Secret | Tuyệt đối không |
| stackTrace/SQL/hostnames | Chi tiết implementation | Không |
| executionOutcome | Trạng thái commit/provider | Có thể công bố nếu được authorize đọc |

### 2.3. Mã lỗi ổn định không có nghĩa mã lỗi siêu chi tiết

Một client có thể cần các code:

~~~text
AUTHENTICATION_REQUIRED
ACCESS_DENIED
RESOURCE_UNAVAILABLE
STEP_UP_REQUIRED
REQUEST_CONFLICT
TOO_MANY_REQUESTS
SERVICE_UNAVAILABLE
~~~

Nhưng **ROLE_FINANCE_ADMIN_MISSING_ON_TENANT_SOUTH** là ví dụ một code quá chi tiết cho public API. Mã lỗi cũng là dữ liệu quan sát được và có thể bị dùng làm công cụ enumeration.

### 2.4. Hướng dẫn hành động tiếp theo nhưng không dạy bypass

Thông điệp an toàn nên:

- Giải thích kết quả ở mức user có quyền biết.
- Hướng dẫn đăng nhập lại, dùng tài khoản thích hợp, kiểm tra đường dẫn hoặc liên hệ hỗ trợ bằng requestId.
- Không hiện mã nội bộ, role hierarchy, policy conditions, tên reviewer bảo mật hoặc thông tin nhạy cảm của người khác.
- Không khuyến khích người dùng “thử các ID khác” hay “chuyển tenant cho khớp”.
- Không yêu cầu gửi password/token/OTP cho support.

## 3. Chọn 401, 403, 404 và các status liên quan

HTTP status là một phần của public security contract. Không cần dùng một mã cho mọi lỗi, nhưng phải có logic nhất quán với authentication, resource disclosure và failure modes.

### 3.1. Bảng ánh xạ nền tảng

| Tình huống | Status thường phù hợp | Public message gợi ý |
| --- | --- | --- |
| Chưa xác thực khi cần xác thực | **401 Unauthorized** | “Bạn cần đăng nhập để tiếp tục.” |
| Credential sai/hết hạn | **401** | “Phiên đăng nhập không hợp lệ hoặc đã hết hạn.” |
| Đã xác thực nhưng thiếu quyền action | **403 Forbidden** | “Bạn không có quyền thực hiện thao tác này.” |
| Resource không tồn tại | **404 Not Found** | “Không tìm thấy tài nguyên.” |
| Resource tồn tại nhưng caller không được biết | **404** nếu conceal policy | “Không tìm thấy tài nguyên hoặc không thể truy cập.” |
| Có quyền xem object nhưng workflow state không cho action | **409 Conflict** hoặc 403 tùy contract | “Thao tác chưa thể thực hiện ở trạng thái hiện tại.” |
| Có ETag/version precondition sai | **412 Precondition Failed** khi dùng điều kiện HTTP phù hợp | “Dữ liệu đã thay đổi. Hãy tải lại và thử lại.” |
| Payload không hợp schema | **400/422** tùy contract | “Dữ liệu gửi lên không hợp lệ.” |
| Quá nhiều requests | **429 Too Many Requests** | “Bạn đang thao tác quá thường xuyên. Vui lòng thử lại sau.” |
| PDP/PIP hoặc dependency không khả dụng | **503 Service Unavailable** khi outage tạm thời | “Hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau.” |
| Exception nội bộ không mong đợi | **500 Internal Server Error** | “Đã xảy ra lỗi. Vui lòng thử lại hoặc liên hệ hỗ trợ.” |

**Status cụ thể là lựa chọn API contract theo ngữ nghĩa**, không phải checklist máy móc. Một workflow bị business policy từ chối có thể dùng 403, 409 hoặc error domain code khác tùy tiêu chuẩn; điều quan trọng là không đổi DENY thành PERMIT và không leak metadata.

### 3.2. 401 là chưa xác thực, không phải “thiếu role”

Trong HTTP authentication, 401 thường đi kèm **WWW-Authenticate challenge** phù hợp với scheme dùng, ví dụ Bearer.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Cache-Control: no-store
Content-Type: application/json

{
  "code": "AUTHENTICATION_REQUIRED",
  "message": "Bạn cần đăng nhập để tiếp tục."
}
~~~

Không trả nguyên token, claims, token validation stack hoặc user email trong 401. Nếu một API dùng bearer token theo chuẩn riêng, các challenge parameters cần tuân ngữ nghĩa giao thức và không làm lộ token hoặc nội bộ không cần thiết.

### 3.3. 403 khi caller đã xác thực nhưng thiếu quyền

Một ví dụ hợp lý nếu caller được phép biết payment-81:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/json

{
  "code": "ACCESS_DENIED",
  "message": "Bạn không có quyền phê duyệt giao dịch này.",
  "requestId": "req-opaque-84"
}
~~~

**Không nên trả:** “Role của bạn là STAFF_LEVEL_1 nhưng cần FINANCE_SUPER_ADMIN và approver của payment-81 là chi@example.test.” Trừ khi hệ thống có chức năng chính thức cho phép xem policy/approval metadata, đây là thông tin không nên đặt vào một lỗi thông thường.

### 3.4. 404 để che tồn tại theo disclosure policy

Nếu user ở tenant north không có quyền **discover** tài nguyên tenant south, cả hai request sau nên có kết quả public tương đương:

~~~text
GET /api/invoices/actually-missing-id
  -> 404 RESOURCE_UNAVAILABLE

GET /api/invoices/real-id-owned-by-south
  -> 404 RESOURCE_UNAVAILABLE
~~~

Khi conceal-existence là yêu cầu, phải review **status, response body, error type, headers, cache behavior và khác biệt timing đáng kể**. Chỉ đổi thông điệp nhưng vẫn trả 403 cho existing và 404 cho missing sẽ tiết lộ sự tồn tại.

### 3.5. 404 không được thay server enforcement

Một hệ thống có thể luôn trả 404 cho object ngoài quyền, nhưng nếu trước đó đã đọc toàn bộ object, ghi log public có PII hoặc thực hiện side effect thì 404 không sửa được lỗ hổng.

~~~text
Authenticate -> resolve canonical resource scope
-> decide discover/read/action permissions
-> choose safe response
-> execute only when explicitly authorized
~~~

Không trả 404 để che việc ứng dụng đang **fail-open** hoặc sử dụng object dữ liệu trái quyền.

### 3.6. 429 và 503 không tự là authorization DENY

**429** là kiểm soát tốc độ; nó không thay action/resource authorization. Một attacker gửi chậm vẫn có thể khai thác BOLA nếu guard object thiếu.

**503** phù hợp khi PDP/PIP/identity source không thể bảo đảm quyết định. **Fail closed** nghĩa là không thực thi protected operation; message có thể hướng dẫn thử lại, nhưng không cho frontend tự giả định request đã thành công.

### 3.7. Thông điệp khi trạng thái không chắc chắn

Đôi khi backend đã gửi lệnh payment, bị timeout và không rõ outcome. Không trả “Giao dịch thất bại” nếu có thể tiền đã chuyển, cũng không trả “Thành công” khi chưa xác nhận.

Ví dụ với caller **đã có quyền xem** payment:

~~~json
{
  "code": "OPERATION_PENDING_VERIFICATION",
  "message": "Hệ thống đang xác minh kết quả. Vui lòng kiểm tra trạng thái trước khi gửi lại.",
  "requestId": "req-opaque-85"
}
~~~

Cần idempotency/reconciliation và status API được authorize; một thông điệp an toàn không thể thay tính đúng đắn của transaction.

## 4. Viết user message an toàn nhưng vẫn hữu ích

Một thông điệp bảo mật quá mơ hồ có thể khiến người dùng liên tục thử lại; quá chi tiết có thể tiết lộ tài nguyên, role, tenant hoặc luồng nội bộ. Cần có **message catalog** được review để cân bằng.

### 4.1. Mẫu diễn đạt nên dùng

| Tình huống | Thông điệp tiếng Việt gợi ý | Hành động hợp lệ |
| --- | --- | --- |
| Chưa đăng nhập | “Bạn cần đăng nhập để tiếp tục.” | Mở luồng đăng nhập chính thức |
| Session hết hạn | “Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.” | Reauthenticate |
| Thiếu permission nhưng object đã được discover | “Bạn không có quyền thực hiện thao tác này.” | Quay lại hoặc dùng quy trình yêu cầu quyền chính thức |
| Object bí mật không được discover | “Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.” | Kiểm tra đường dẫn hoặc liên hệ hỗ trợ với requestId |
| Step-up cần thiết | “Cần xác minh bổ sung để tiếp tục thao tác.” | Mở challenge do server cấp |
| Approval chưa đạt | “Thao tác chưa đáp ứng điều kiện phê duyệt.” | Quay lại quy trình review hợp lệ |
| Resource thay đổi | “Dữ liệu đã thay đổi. Vui lòng tải lại rồi thử lại.” | Refresh resource; không tự retry mutation |
| Quá nhiều yêu cầu | “Bạn đã thao tác quá thường xuyên. Vui lòng thử lại sau.” | Chờ theo contract |
| Policy dependency lỗi | “Hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau.” | Retry theo hướng dẫn, tránh duplicate mutation |
| Internal server error | “Đã xảy ra lỗi. Vui lòng thử lại hoặc liên hệ hỗ trợ.” | Gửi requestId, không gửi token |
| Pending provider outcome | “Hệ thống đang xác minh kết quả giao dịch.” | Xem trạng thái qua endpoint được cấp quyền |

Những thông điệp trên là **ví dụ**, cần điều chỉnh voice/tone, ngữ cảnh, accessibility và loại action, đồng thời bảo đảm không lộ chính sách ngoài disclosure được phép.

### 4.2. Mẫu thông điệp không nên dùng

| Không nên trả | Vì sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| “Invoice-81 thuộc tenant south.” | Tenant disclosure | “Không tìm thấy hoặc không thể truy cập.” |
| “Bạn cần role RootFinanceAdmin.” | Lộ role/permission model | “Bạn không có quyền thực hiện thao tác này.” |
| “Tài liệu này thuộc CEO và đang bảo mật.” | Lộ owner/classification | “Không tìm thấy tài nguyên.” |
| “API rolePolicyV13 là DENY do ABAC deviceTrust<2.” | Lộ policy internals | “Không thể thực hiện thao tác.” |
| “Database shard payments-db-3 timeout.” | Lộ infrastructure | “Hiện chưa thể xử lý yêu cầu.” |
| “Bearer token eyJ... hết hạn lúc ...” | Lộ token | “Phiên đăng nhập không hợp lệ hoặc đã hết hạn.” |
| “OTP 123456 không khớp.” | Có thể lộ factor | “Mã xác minh không hợp lệ hoặc đã hết hạn.” |
| “Account chi@example.test không tồn tại.” trong recovery | Account enumeration | Thông điệp trung lập theo recovery flow |
| “Hóa đơn này là 90.000.000 VND nên bạn bị chặn.” | Lộ amount của object ngoài quyền | Không nói amount nếu caller chưa được xem |
| “Bạn đã thử đọc 19 invoice của south.” | Lộ phạm vi giám sát hoặc tenant | Thông báo an toàn theo tài khoản/session hiện tại |
| “Permission missing on /admin/roles/finance-superuser.” | Gợi ý attack surface | Chỉ trả action-level denial khi được phép |
| “Gửi ảnh chụp token và toàn bộ response để hỗ trợ.” | Khuyến khích lộ bí mật | “Cung cấp mã yêu cầu, không gửi mật khẩu/mã xác minh.” |

### 4.3. Không suy thông điệp từ raw exception string

Một anti-pattern ở UI:

~~~typescript
// SAI: backend/DB/debug text có thể lộ trực tiếp.
try {
  await api.deleteDocument(docId);
} catch (err) {
  toast.error(String(err));
}
~~~

Tương tự, backend không nên:

~~~typescript
// SAI: public response được dựng từ debug detail.
res.status(403).json({
  error: err.message,
  stack: err.stack,
  policyTrace: err.details
});
~~~

Thay vì vậy, dùng **public code được allowlist** để chọn bản dịch/message; giữ internal details trong audit có kiểm soát.

### 4.4. Một thông điệp cần trả lời đúng câu hỏi UX

Một lỗi “Không có quyền” có thể là:

- User thiếu quyền đọc object.
- User có quyền đọc nhưng thiếu quyền sửa.
- User đã được mời vào tenant nhưng chưa được kích hoạt.
- User bị chặn do giới hạn workflow.
- User đã rời khỏi dự án.
- Policy engine không xác định được quyền vì outage.

Không nên ép chúng thành cùng một thông điệp nếu người dùng có thể được cung cấp **hướng xử lý hợp lệ** mà không rò thông tin. Ví dụ: nếu đã rõ user được phép xem trạng thái hồ sơ của mình, có thể nói “Hồ sơ đang chờ phê duyệt” thay vì generic 403.

**Điều kiện:** Mọi hướng dẫn chi tiết phải dựa vào **authorization cho việc xem chính chi tiết ấy**, không chỉ vì frontend đã có tên resource.

### 4.5. Không tiết lộ tên người phê duyệt khi không cần

Với hành động high-risk cần two-person approval, thông báo có thể là:

> “Thao tác chưa đủ xác nhận cần thiết để tiếp tục.”

Không mặc định trả:

> “Bạn phải nhờ giám đốc tài chính tại tenant south, chi@example.test, cấp quyền TIER_3.”

Nếu màn hình review chính thức cho phép thấy danh sách approvers thuộc dự án của user, đó là **một action/resource riêng**, phải được server authorize và chỉ trả fields cần thiết.

### 4.6. Không dùng từ ngữ gây hiểu nhầm về bảo mật

- Không nói “Không tồn tại” như một xác nhận chắc chắn khi thực chất policy cố tình **che existence**, trừ khi contract dùng generic 404 mà người dùng không suy khác.
- Không nói “Tài khoản của bạn đã bị khóa” nếu API chưa được phép tiết lộ account state.
- Không nói “Thao tác đã hủy thành công” chỉ vì authorization DENY; không có side effect cần được xác nhận.
- Không nói “Giao dịch thất bại” khi provider outcome vẫn UNKNOWN.
- Không gợi ý “Thử lại bằng tài khoản admin” như cách vượt chặn; hướng dẫn quy trình được phê duyệt nếu có.

### 4.7. Cách trình bày yêu cầu quyền hợp lệ

Nếu ứng dụng có **access request workflow** và user được quyền xem resource metadata tối thiểu, CTA có thể dẫn tới yêu cầu quyền:

~~~text
Bạn không có quyền chỉnh sửa mục này.
Bạn có thể gửi yêu cầu truy cập theo quy trình của tổ chức.
~~~

Không đưa tên role, owner hoặc grant path trừ khi việc công bố các dữ kiện đó cũng có authorization. Một **request access** không nên tự chấp thuận hoặc trực tiếp cấp role cho người gửi.

## 5. Conceal-existence: tránh biến API thành công cụ dò tài nguyên

Một lỗi thường gặp:

~~~text
GET /documents/real-hidden-id -> 403
GET /documents/missing-id     -> 404
~~~

Attacker có thể thử nhiều IDs và đo status để biết resource nào tồn tại, dù không đọc được nội dung.

### 5.1. Phân biệt discover/read/action permissions

Một mô hình hữu ích:

- **discover:** caller được biết object tồn tại, tên cơ bản hoặc đường dẫn không?
- **read:** caller được nhận nội dung hay metadata nhạy cảm không?
- **write/execute:** caller được sửa/xóa/thực thi action không?

Ví dụ:

~~~text
document: doc-81
caller: user:an
discover(doc-81) = PERMIT
read(doc-81)     = DENY
edit(doc-81)     = DENY
~~~

Nếu caller có discover, 403 cho read có thể hợp lệ và dễ hiểu.

Ngược lại:

~~~text
document: secret-doc-S91
caller: user:an
discover(secret-doc-S91) = DENY
read(secret-doc-S91)     = DENY
~~~

Server nên xử lý request theo một **conceal policy**: không xác nhận object tồn tại trong public response.

### 5.2. Một bảng quyết định disclosure

| Authenticated? | Resource tồn tại? | Discover permission | Action permission | Public outcome thường hợp lý |
| --- | --- | --- | --- | --- |
| Không | Chưa cần tra cứu | Không áp dụng | Không áp dụng | 401 |
| Có | Không | Không áp dụng | Không áp dụng | 404 |
| Có | Có | DENY | DENY | 404 conceal |
| Có | Có | PERMIT | DENY | 403, thông điệp theo action |
| Có | Có | PERMIT | PERMIT | Thực thi/thông tin đúng quyền |
| Có | Có | INDETERMINATE | Unknown | Fail closed theo error/disclosure policy |
| Có | Không đủ dữ kiện để biết | Unknown | Unknown | Không PERMIT; tránh công bố tình trạng object |

**Không bắt buộc luôn kiểm discover trước read:** implementation có thể kết hợp policy để tránh nhiều round trips, nhưng **kết quả disclosure phải đúng** và không trả resource metadata trước khi PERMIT.

### 5.3. Cẩn trọng với 404 cho collection và search

Một user không được quyền xem item trong collection không nên nhận:

~~~json
{
  "totalCount": 100,
  "items": [],
  "message": "Bạn chỉ được xem 4 trong số 100 documents"
}
~~~

nếu totalCount bao gồm tài liệu hidden. Search/list/count/filter/export đều phải thực thi authorization ở **query/data access layer**; thông điệp “Không tìm thấy kết quả phù hợp” chỉ an toàn nếu chính result set không lộ hidden items.

### 5.4. Không trả existence qua related-resource errors

Một error trên invoice có thể vô tình tiết lộ vendor/customer:

~~~json
{
  "error": "Invoice-81 exists but its vendor supplier-top-secret cannot be accessed"
}
~~~

Ngay cả khi invoice được phép discover, **vendor** có thể là resource khác với permission khác. Thông báo không được tiết lộ dữ liệu của related objects chưa được grant.

### 5.5. BOLA/IDOR vẫn phải kiểm ở server

Không có message nào sửa được code:

~~~typescript
// SAI: load object và trả thông tin trước authorization.
const invoice = await db.invoices.findUnique({
  where: { id: req.params.id }
});
res.json({
  ownerName: invoice.ownerName,
  amount: invoice.amount,
  canEdit: await canEdit(req.user, invoice)
});
~~~

Nếu caller không có read grant, response đã lộ dữ liệu trước khi tính canEdit. Cần **query-scoped authorization hoặc object check trước serialization**, cùng field-level policy.

### 5.6. Timing và kích thước response

Nếu nonexistent ID trả 404 sau 2 ms, còn hidden existing object trả cùng 404 sau 400 ms và có header khác, một attacker có thể thống kê để suy existence.

Các biện pháp có thể xem xét:

- Tối ưu luồng kiểm giống nhau và giảm khác biệt hệ thống khi conceal.
- Không thêm fields/debug headers theo nhánh hidden existing.
- Kiểm cache status, CDN, ETag và content length; dùng no-store cho response nhạy cảm.
- Rate limit/monitor enumeration, đồng thời không coi rate limit là permission.
- Test thống kê timing trong threat model thực tế, tránh hứa **constant-time** cho DB/HTTP chung khi không thể bảo đảm.
- Không tiết lộ existence qua response khác như “permission request sent to owner” nếu caller chưa có discover grant.

Không nên cố sửa timing bằng một sleep cố định rồi kết luận đã an toàn: latency mạng/DB và các side channels khác vẫn có thể khác.

### 5.7. Khả năng dò ID không thay authorization

Dù IDs là UUID khó đoán, attacker có thể lấy chúng từ logs, URLs, referer, email, backups hoặc link bị chia sẻ. **ID chỉ là locator, không phải quyền**. Error handling phải đúng cả khi attacker biết một ID có thật ở tenant khác.

## 6. Các lỗi đăng nhập, khôi phục tài khoản và thay đổi quyền

### 6.1. Account enumeration qua login/recovery

Một giao diện login sai:

~~~text
Email Alice exists -> "Sai mật khẩu"
Email Bob missing  -> "Không có tài khoản này"
~~~

Attacker có thể thu thập danh sách accounts. Với các flow nơi policy yêu cầu tránh enumeration, dùng thông điệp trung lập:

~~~text
Thông tin đăng nhập không hợp lệ.
~~~

hoặc recovery:

~~~text
Nếu thông tin khớp tài khoản có thể khôi phục,
hướng dẫn sẽ được gửi qua kênh đã đăng ký.
~~~

**Không hứa email đã gửi** nếu hệ thống chưa phát hành yêu cầu; cần diễn đạt trung lập chính xác và triển khai rate limits, abuse detection, timing review, MFA và account recovery security.

### 6.2. Lỗi MFA/OTP

Tránh trả chi tiết quá mức về OTP state, số lần thử còn lại, phương thức MFA của người khác hoặc thông tin device. Nhưng với một user đã xác thực đủ quyền quản lý phiên của mình, có thể cung cấp hướng dẫn recovery chính thức.

Không log OTP, passkeys private material, recovery codes hoặc signed challenge tokens trong public error hay audit.

### 6.3. Lỗi khi role hoặc tenant membership bị thay đổi

Một user vừa bị thu hồi quyền có thể gặp 403. Message công khai không nên dump toàn bộ **role history, người thu hồi quyền, security rule và hiệu lực revocation** nếu những dữ kiện đó không được grant.

Một tài khoản có quyền xem trang thành viên/permission audit của chính tenant có thể có UI riêng để hiểu thay đổi; đó là một **authorized read action**, không phải default response cho mọi 403.

### 6.4. Session hết hạn và không thể kiểm tra session

Khác nhau:

~~~text
Session verified expired:
  401 and sign-in guidance when HTTP auth applies.

Session store unavailable; validity cannot be established:
  no protected action; typically temporary service error.

Session verified active but role missing:
  403 or conceal 404 according to disclosure policy.
~~~

Không chuyển mọi lỗi identity provider thành “Sai mật khẩu” hoặc “Bạn bị khóa” nếu thực tế chỉ là outage. Dù public message được đơn giản hóa, audit vẫn phải phân biệt nguyên nhân.

### 6.5. Các luồng invitation và tenant switching

Một invitation ID có thể là token nhạy cảm. Error message không nên xác nhận tenant private, inviter email hoặc danh sách users khi invitation không hợp lệ và caller chưa được phép xem thông tin.

Khi tenant switch thất bại, không tiết lộ tenant IDs khác user có thể thử, cũng không tự làm lại request dưới tenant mặc định có quyền rộng hơn.

## 7. Audit và support diagnostics phải có ranh giới riêng

Một hệ thống chỉ ghi public message vào log thường không đủ chẩn đoán. Ngược lại, một hệ thống trả full debug log cho client là quá nguy hiểm.

### 7.1. Mẫu sự kiện nội bộ khi access bị từ chối

~~~json
{
  "eventId": "authz-audit-771",
  "requestId": "req-opaque-83",
  "timestamp": "2026-11-28T12:00:00Z",
  "actorPrincipalId": "user:an",
  "callingServiceId": "svc:document-api:prod",
  "action": "invoice.read",
  "resourceType": "invoice",
  "resourceReference": "invoice-S81",
  "actorTenantId": "north",
  "resourceTenantId": "south",
  "policyVersion": "invoice-policy-v12",
  "decision": "DENY",
  "internalReasonCode": "TENANT_SCOPE_MISMATCH",
  "disclosureDecision": "CONCEAL",
  "publicStatus": 404,
  "publicCode": "RESOURCE_UNAVAILABLE",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Ví dụ **audit nội bộ** này có dữ liệu mà user không được xem. Phải có permission riêng cho **audit.read**, data retention, encryption và access logging. Không cho support staff tùy ý đọc raw events của mọi tenant.

### 7.2. Không gửi nguyên audit record cho frontend

Frontend chỉ cần:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.",
  "requestId": "req-opaque-83"
}
~~~

Dựa vào requestId, một support agent được phân quyền có thể tra audit an toàn. **RequestId không nên là password hoặc bearer capability cấp quyền truy cập audit**.

### 7.3. Request ID phải không tạo kênh lộ

- Ưu tiên ID do server sinh hoặc validate và normalize ID từ gateway tin cậy.
- Không để caller gửi **X-Request-ID** chứa newline, markup, shell commands, SQL fragments rồi chèn nguyên vào log.
- Không đưa tên tenant, user email, internal hostname hoặc resource classification vào ID.
- Giới hạn length/character set để chống log injection và payload amplification.
- Log/requestId được truy cập bởi support workflow có quyền, không cho người có requestId tra toàn bộ record.
- Đối với tracing, phân biệt correlation ID (để liên kết) với authentication/authorization proof; correlation không phải permission.

### 7.4. Audit phải phân biệt quyết định và kết quả thực thi

~~~text
PDP decision = DENY
PEP outcome = blocked
DB state = unchanged
Public response = 404 conceal

PDP decision = PERMIT
PEP outcome = allowed
DB state = transaction conflict
Public response = 409

PDP decision = INDETERMINATE
PEP outcome = blocked
Public response = 503 sanitized
~~~

Nếu audit cho thấy **DENY nhưng database vẫn commit hoặc protected data đã trả**, đó là **enforcement mismatch**, không phải chỉ lỗi câu chữ. Cần điều tra và vá đường bypass.

### 7.5. Bảo vệ dữ liệu nhạy cảm trong log

Không log raw:

- Access/refresh tokens, Authorization headers, cookies, API keys, OTP/MFA secrets.
- Full password, recovery code, private key, KMS material.
- Sensitive object bodies, payment account numbers, patient/employee records ngoài mục đích.
- Arbitrary exception strings từ SQL/HTTP/PDP không có filter.
- Raw user-supplied error description có thể chèn newline hoặc ký tự điều khiển.

Nên log structured fields có allowlist, internal reason code, policy version, trusted principal/resource references và execution outcome, với data minimization. **Audit không phải nơi được phép lưu mọi thứ chỉ vì user không nhìn thấy nó.**

## 8. Thiết kế error contract có kiểm soát

Một API nên có **hợp đồng phản hồi ổn định** để web/mobile/CLI xử lý đúng mà không dựa vào raw exception text. Có thể sử dụng JSON envelope riêng hoặc cấu trúc **Problem Details** theo quy ước HTTP được áp dụng trong hệ thống.

### 8.1. Cấu trúc phản hồi public gợi ý

~~~json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Không thể thực hiện thao tác",
  "status": 403,
  "detail": "Bạn không có quyền thực hiện thao tác này.",
  "code": "ACCESS_DENIED",
  "requestId": "req-opaque-87"
}
~~~

Khi chọn Problem Details, phải tuân theo contract của service. Các fields **type/title/status/detail** có ý nghĩa cụ thể, còn **code/requestId** là extension được hệ thống định nghĩa; client không nên parse câu tiếng Việt để suy ra reason.

### 8.2. Error code để máy xử lý; message dành cho con người

Client có thể dựa vào:

~~~text
AUTHENTICATION_REQUIRED -> mở luồng sign-in
STEP_UP_REQUIRED -> mở challenge do server cấp
ACCESS_DENIED -> thông báo quyền hạn + action hợp lệ
RESOURCE_UNAVAILABLE -> hiển thị empty/not-found state
REQUEST_CONFLICT -> reload và tránh duplicate mutation
TOO_MANY_REQUESTS -> retry theo chính sách
SERVICE_UNAVAILABLE -> retry an toàn sau khi kiểm outcome
~~~

Không nên dựa vào:

~~~typescript
// SAI: locale thay đổi khiến logic app lỗi,
// đồng thời câu chữ chi tiết có thể lộ policy.
if (error.message.includes("FINANCE_ADMIN")) {
  navigate("/admin-roles");
}
~~~

**Public code không được encode secret existence**. Nếu API đã chọn conceal 404, code/error type phải đồng nhất giữa resource hidden và resource nonexistent, không dùng **HIDDEN_OBJECT** khác **UNKNOWN_ID**.

### 8.3. Versioning và backward compatibility

Một thay đổi message từ:

~~~text
"Bạn không có quyền truy cập."
~~~

sang:

~~~text
"Không thể thực hiện thao tác này."
~~~

không nên làm hỏng client logic. Dùng **stable code + versioned API contract**, coi message là presentation field. Nếu thay đổi quyết định 403→404 để che existence, đó là thay đổi **observable security behavior**, cần review, kiểm thử clients, caching/CDN, monitoring và docs.

### 8.4. URL trong error response cũng phải an toàn

Không tự đưa đường dẫn role-admin hoặc tenant private vào response:

~~~json
{
  "nextAction": "https://internal-admin.prod.example/tenants/south/roles"
}
~~~

Nếu cung cấp **helpUrl**, **loginUrl** hoặc **actionUrl**, chúng phải đến từ allowlist đáng tin, đúng environment/domain, không nhận open redirect từ query parameter, không chứa token/PIN/PII trong URL và không tiết lộ resource ngoài quyền.

### 8.5. Không để code lỗi trở thành một oracle

Một response có thể che message nhưng trả nhiều codes:

~~~text
AUTHZ_OWNER_DENY
AUTHZ_TENANT_SOUTH_DENY
AUTHZ_GROUP_FINANCE_DENY
AUTHZ_RESOURCE_DELETED_AFTER_APPROVAL
~~~

Attacker vẫn học được cấu trúc và trạng thái. **Mã lỗi cũng cần kiểm disclosure** như body text. Mã chi tiết dành cho server audit và support đã phân quyền, không mặc định dành cho mọi client.

### 8.6. Một contract không cần hiển thị mọi chi tiết

Đừng nhầm **transparency** với **dump toàn bộ policy**. Một user không được xem object chỉ cần thông báo an toàn. Nếu user được phép xem lịch sử access/approval của chính mình, đó là một **endpoint riêng được authorize**, không phải thông tin mặc định của 403.

## 9. TypeScript: mô hình hóa kết quả phân quyền trước khi dựng thông báo

Một thiết kế an toàn tách **authorization result**, **disclosure decision** và **public error rendering**. Ví dụ dưới đây dùng TypeScript giả định có trusted identity adapter, policy evaluator và data store.

### 9.1. Kiểu dữ liệu phân quyền và disclosure

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Disclosure =
  | "CONCEAL_EXISTENCE"
  | "REVEAL_ACTION_DENIAL";

type VerifiedActor = {
  principalId: string;
  activeTenantId: string;
  authenticated: true;
};

type InvoiceResource = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
  version: number;
  status: "DRAFT" | "ISSUED" | "PAID";
};

type AuthorizationResult =
  | { decision: "PERMIT"; policyVersion: string }
  | {
      decision: "DENY" | "NOT_APPLICABLE";
      disclosure: Disclosure;
      internalReasonCode: string;
      policyVersion: string;
    }
  | {
      decision: "INDETERMINATE";
      internalReasonCode: string;
      policyVersion?: string;
    };

interface TrustedIdentity {
  verifyRequest(): Promise<VerifiedActor | null>;
}

interface TrustedInvoices {
  // Truy xuất metadata chỉ trong trust boundary ở server.
  // Không tự serialize kết quả này cho caller.
  findMetadataById(id: string): Promise<InvoiceResource | null>;
}

interface TrustedAuthorization {
  evaluate(input: {
    actor: VerifiedActor;
    action: "invoice.read";
    invoice: InvoiceResource;
  }): Promise<AuthorizationResult>;
}

interface SafeAudit {
  write(input: {
    requestId: string;
    principalRef?: string;
    action: "invoice.read";
    invoiceRef?: string;
    decision: Decision | "AUTHENTICATION_REQUIRED";
    internalReasonCode: string;
    publicCode?: PublicCode;
    policyVersion?: string;
  }): Promise<void>;
}

type PublicCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

type SafePublicProblem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  code: PublicCode;
  requestId: string;
};
~~~

Điểm quan trọng: **internalReasonCode** và **policyVersion** có trong trusted decision/audit nhưng không thuộc **SafePublicProblem**. Không dùng spread operator để copy toàn bộ internal result sang response.

### 9.2. Một catalog thông báo được review

~~~typescript
const safeProblems = {
  AUTHENTICATION_REQUIRED: {
    status: 401,
    type: "https://api.example.test/problems/authentication-required",
    title: "Cần đăng nhập",
    detail: "Bạn cần đăng nhập để tiếp tục."
  },
  ACCESS_DENIED: {
    status: 403,
    type: "https://api.example.test/problems/access-denied",
    title: "Không thể thực hiện thao tác",
    detail: "Bạn không có quyền thực hiện thao tác này."
  },
  RESOURCE_UNAVAILABLE: {
    status: 404,
    type: "https://api.example.test/problems/resource-unavailable",
    title: "Không tìm thấy tài nguyên",
    detail: "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập."
  },
  SERVICE_UNAVAILABLE: {
    status: 503,
    type: "https://api.example.test/problems/service-unavailable",
    title: "Tạm thời không thể xử lý",
    detail: "Hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau."
  },
  INTERNAL_ERROR: {
    status: 500,
    type: "https://api.example.test/problems/internal-error",
    title: "Đã xảy ra lỗi",
    detail: "Đã xảy ra lỗi. Vui lòng thử lại hoặc liên hệ hỗ trợ."
  }
} as const satisfies Record<
  PublicCode,
  { status: number; type: string; title: string; detail: string }
>;

function makeSafeProblem(
  code: PublicCode,
  trustedRequestId: string
): SafePublicProblem {
  const item = safeProblems[code];
  return {
    type: item.type,
    title: item.title,
    status: item.status,
    detail: item.detail,
    code,
    requestId: trustedRequestId
  };
}
~~~

**Catalog chỉ chứa strings được review**, không nội suy tenantId, resourceId, roles hay thông báo lỗi database. Type URL ở đây là ví dụ định dạng, không yêu cầu một website đã được triển khai. Trong hệ thật, dùng domain thuộc quyền quản lý và link tài liệu công khai không lộ metadata.

### 9.3. Ánh xạ decision sang public code

~~~typescript
function codeForAuthorization(
  result: AuthorizationResult
): PublicCode {
  switch (result.decision) {
    case "PERMIT":
      throw new Error("PERMIT is not an error response");
    case "INDETERMINATE":
      return "SERVICE_UNAVAILABLE";
    case "DENY":
    case "NOT_APPLICABLE":
      return result.disclosure === "CONCEAL_EXISTENCE"
        ? "RESOURCE_UNAVAILABLE"
        : "ACCESS_DENIED";
  }
}
~~~

**Không dùng DEFAULT return ACCESS_DENIED cho mọi exception không biết nguyên nhân**, vì một dependency failure có thể được hiểu sai là user thiếu quyền. Trong execution layer, mọi trạng thái không có explicit PERMIT vẫn **không chạy protected action**. Internal monitoring cần biết khác biệt DENY/INDETERMINATE.

### 9.4. PEP đọc resource nội bộ nhưng chỉ trả dữ liệu sau PERMIT

~~~typescript
type ReadInvoiceResult =
  | { kind: "ok"; invoice: Pick<InvoiceResource, "id" | "version" | "status"> }
  | { kind: "error"; publicCode: PublicCode };

async function readInvoiceWithAuthorization(
  invoiceId: string,
  identity: TrustedIdentity,
  invoices: TrustedInvoices,
  policy: TrustedAuthorization,
  audit: SafeAudit,
  requestId: string
): Promise<ReadInvoiceResult> {
  const actor = await identity.verifyRequest();
  if (!actor) {
    await audit.write({
      requestId,
      action: "invoice.read",
      decision: "AUTHENTICATION_REQUIRED",
      internalReasonCode: "MISSING_OR_INVALID_CREDENTIAL",
      publicCode: "AUTHENTICATION_REQUIRED"
    });
    return {
      kind: "error",
      publicCode: "AUTHENTICATION_REQUIRED"
    };
  }

  if (!/^[A-Za-z0-9_-]{1,128}$/.test(invoiceId)) {
    // Trả response không tiết lộ id có khớp thật hay không.
    return { kind: "error", publicCode: "RESOURCE_UNAVAILABLE" };
  }

  const invoice = await invoices.findMetadataById(invoiceId);
  if (!invoice) {
    await audit.write({
      requestId,
      principalRef: actor.principalId,
      action: "invoice.read",
      invoiceRef: invoiceId,
      decision: "NOT_APPLICABLE",
      internalReasonCode: "RESOURCE_NOT_FOUND",
      publicCode: "RESOURCE_UNAVAILABLE"
    });
    return { kind: "error", publicCode: "RESOURCE_UNAVAILABLE" };
  }

  const authz = await policy.evaluate({
    actor,
    action: "invoice.read",
    invoice
  });

  if (authz.decision !== "PERMIT") {
    const code = codeForAuthorization(authz);
    await audit.write({
      requestId,
      principalRef: actor.principalId,
      action: "invoice.read",
      invoiceRef: invoice.id,
      decision: authz.decision,
      internalReasonCode: authz.internalReasonCode,
      publicCode: code,
      policyVersion: authz.policyVersion
    });
    return { kind: "error", publicCode: code };
  }

  await audit.write({
    requestId,
    principalRef: actor.principalId,
    action: "invoice.read",
    invoiceRef: invoice.id,
    decision: "PERMIT",
    internalReasonCode: "POLICY_ALLOWED",
    policyVersion: authz.policyVersion
  });

  // Chỉ public projection sau khi đã PERMIT.
  return {
    kind: "ok",
    invoice: { id: invoice.id, version: invoice.version, status: invoice.status }
  };
}
~~~

**Lưu ý:** Nhánh PERMIT không có public error code. Trong mẫu đơn giản, **publicCode là optional** ở audit adapter; production nên dùng discriminated union để bắt buộc publicCode khi DENY và không có ở PERMIT. Success chỉ xuất **projection** của invoice đã được phép đọc, không serialize toàn bộ metadata nội bộ.

### 9.5. Tách audit PERMIT với audit DENY

~~~typescript
type AuditOutcome =
  | {
      requestId: string;
      action: "invoice.read";
      decision: "PERMIT";
      principalRef: string;
      invoiceRef: string;
      policyVersion: string;
      enforcementOutcome: "read_allowed";
    }
  | {
      requestId: string;
      action: "invoice.read";
      decision: "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
      principalRef?: string;
      invoiceRef?: string;
      internalReasonCode: string;
      publicCode: PublicCode;
      enforcementOutcome: "blocked";
    };
~~~

Trong implementation thực, **dùng union này thay interface audit đơn giản ở 9.1** để chặt chẽ hơn: cấm public error code ở PERMIT và bắt buộc khi DENY/unknown. Để phản hồi user, vẫn chỉ dùng **SafePublicProblem**, không đưa **AuditOutcome** vào JSON.

### 9.6. HTTP adapter chỉ render safe public code

~~~typescript
interface MinimalResponse {
  status(code: number): MinimalResponse;
  setHeader(name: string, value: string): void;
  json(value: unknown): void;
}

function sendSafeError(
  response: MinimalResponse,
  code: PublicCode,
  requestId: string
): void {
  const problem = makeSafeProblem(code, requestId);

  response.setHeader("Content-Type", "application/problem+json");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader("X-Request-ID", requestId);

  if (code === "AUTHENTICATION_REQUIRED") {
    response.setHeader("WWW-Authenticate", 'Bearer realm="api"');
  }

  response.status(problem.status).json(problem);
}
~~~

**response.status() và Content-Type** cần tùy framework; mẫu ở trên giả định response adapter hỗ trợ chaining. RequestId phải **do trusted server/gateway tạo hoặc normalize**, không dùng raw client header không được validate. Header allowlist, proxy/CDN và CORS config cũng phải được kiểm.

### 9.7. Exception boundary: không copy raw errors

~~~typescript
async function handleUnexpectedFailure(
  response: MinimalResponse,
  trustedRequestId: string,
  logInternalError: (err: unknown) => void,
  err: unknown
): Promise<void> {
  // Logger phải redaction/filter trước khi ghi.
  logInternalError(err);

  // Mọi exception bất ngờ đều không tự cấp permission.
  sendSafeError(response, "INTERNAL_ERROR", trustedRequestId);
}
~~~

Không dùng:

~~~typescript
// SAI: lỗi hệ thống và thông tin PIP/DB bị xuất ra user.
response.status(500).json({
  message: err.message,
  cause: err.cause,
  stack: err.stack
});
~~~

Một PIP/PDP exception có thể được phân loại thành **SERVICE_UNAVAILABLE** khi có bằng chứng là dependency error; không tự đoán mọi exception là do user bị từ chối. Dù công bố mã gì, **fail closed và không side effect** vẫn là yêu cầu.

### 9.8. Ghi chú quan trọng về mẫu code

- Đây là **code minh họa**, chưa phải ứng dụng hoàn chỉnh, chưa có typed exceptions, localization service hay actual DB transaction.
- PEP phải load resource metadata vào trust boundary nhưng chỉ serialize **projection đã qua quyền**.
- Khi policy trả **NOT_APPLICABLE**, không được chuyển thành PERMIT.
- **Disclosure** cần được quyết định từ policy tin cậy; nếu caller không được discover object, response phải giống not found.
- Nếu policy evaluator trả INDETERMINATE vì không đủ PIP data, không thực thi action.
- Response không được chèn raw **internalReasonCode**, tenant owner, role names hoặc stack trace.
- Audit write failure cần failure policy rõ (khi audit là bắt buộc cho high-risk action, có thể phải chặn trước commit); không vì audit exception mà chuyển DENY thành ALLOW.
- Query/schema ở backend cần lọc object/tenant để giảm khả năng đọc trái quyền ngay từ data access layer.
- Một route lỗi khác (batch/GraphQL/admin) không được bypass safe mapper và business PEP.

## 10. Message catalog, bản địa hóa và accessibility

Một public code có thể có nhiều bản dịch, nhưng **semantic disclosure không đổi theo locale**. Người dùng chọn tiếng Việt/Anh không được khiến API trả role/tenant details ở một bản dịch.

### 10.1. Catalog minh họa

~~~yaml
# Ví dụ message catalog, không phải file cấu hình được tạo trong nhiệm vụ.
AUTHENTICATION_REQUIRED:
  vi: "Bạn cần đăng nhập để tiếp tục."
  en: "Please sign in to continue."
ACCESS_DENIED:
  vi: "Bạn không có quyền thực hiện thao tác này."
  en: "You do not have permission to perform this action."
RESOURCE_UNAVAILABLE:
  vi: "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập."
  en: "The resource was not found or is unavailable to you."
STEP_UP_REQUIRED:
  vi: "Cần xác minh bổ sung để tiếp tục thao tác."
  en: "Additional verification is required to continue."
REQUEST_CONFLICT:
  vi: "Dữ liệu đã thay đổi. Vui lòng tải lại và thử lại."
  en: "This information has changed. Reload and try again."
SERVICE_UNAVAILABLE:
  vi: "Hiện chưa thể xử lý yêu cầu. Vui lòng thử lại sau."
  en: "We cannot process your request right now. Try again later."
~~~

### 10.2. Không cho placeholder tự ý đưa dữ liệu vào

Một catalog nguy hiểm:

~~~text
"No permission for {resourceOwnerEmail}
 on tenant {tenantName}.
 Needed rule: {policyExpression}."
~~~

Dù không có raw debug string, placeholders này vẫn tiết lộ thông tin. Nếu cần chèn tên object, phải xác minh **caller có quyền xem đúng field** đó. Không dựa vào client-supplied owner/title để tạo message và tránh HTML injection.

### 10.3. Localization fallback an toàn

Khi thiếu bản dịch tiếng Việt, dùng **fallback message đã review** và giữ nguyên public code/disclosure. Không fallback sang raw exception, internal English message hoặc template có debug fields.

Locale input từ header hoặc query cần được chuẩn hóa/allowlist để tránh path traversal khi hệ thống load resource translation files.

### 10.4. Accessibility cho web/mobile

Một UI tốt cần:

- Thông báo đặt gần thao tác thất bại và có mức ưu tiên phù hợp.
- Với error blocking, dùng semantics accessible như **role=alert** hoặc vùng live announcement phù hợp (trong frontend framework), không spam người đọc màn hình.
- Không chỉ dùng màu đỏ; có text và icon/label dễ hiểu.
- Nút “Đăng nhập lại”, “Tải lại” hoặc “Liên hệ hỗ trợ” chỉ hiện khi hành động đúng.
- Không tự focus vào vùng chứa thông tin nhạy cảm của tenant khác.
- Hướng dẫn retry/idempotency rõ với hành động có hậu quả như thanh toán/xóa.
- Giữ text ngắn, không dùng internal jargon như PIP/PDP hoặc “ABAC policy conflict” trong message cho end user nếu họ không cần biết.

### 10.5. Không tạo sai lầm trong error modal/toast

Một toast có thể được chụp màn hình, lưu telemetry, gửi support hoặc hiển thị trên máy dùng chung. Tránh render private object title, số tiền, số tài khoản hoặc tên reviewer nếu UI chưa xác minh quyền xem những fields ấy.

**UX bảo mật không chỉ là status code**: push notification, modal, email, analytics event và downloadable error report cũng cần cùng disclosure policy.

## 11. Thông báo lỗi trong REST, GraphQL, gRPC, WebSocket và batch

Một sản phẩm thường có nhiều đường vào cùng action: REST, GraphQL, gRPC, webhook, WebSocket, background worker và CLI. **Đổi giao thức không được làm đổi permission** hoặc cho phép trả dữ liệu nội bộ do lỗi serialization.

### 11.1. REST và Problem Details

REST nên sử dụng **HTTP status** phản ánh ý nghĩa response và **public code** được tài liệu hóa. Nếu dùng Problem Details:

~~~json
{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Không tìm thấy tài nguyên",
  "status": 404,
  "detail": "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.",
  "code": "RESOURCE_UNAVAILABLE",
  "requestId": "req-opaque-91"
}
~~~

Nếu hidden existing và missing cần không phân biệt được, cả hai dùng cùng type, code, status và công thức tạo public detail. Đừng thêm **isHidden=true**, **actualTenantId** hoặc **policyDecision=DENY** chỉ trong trường hợp hidden.

**Cần kiểm cả headers:** CORS, Cache-Control, ETag, Server-Timing, WWW-Authenticate, Location, Set-Cookie, Retry-After và bất kỳ debug/trace header nào. Một field bị xóa khỏi JSON nhưng còn trong header vẫn là disclosure.

### 11.2. GraphQL: HTTP 200 không có nghĩa request thành công

GraphQL có thể trả lỗi trong **errors** ngay cả khi HTTP transport trả 200, tùy protocol và server configuration. Một response an toàn:

~~~json
{
  "data": {
    "invoice": null
  },
  "errors": [
    {
      "message": "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.",
      "extensions": {
        "code": "RESOURCE_UNAVAILABLE",
        "requestId": "req-opaque-92"
      }
    }
  ]
}
~~~

Những cảnh báo:

- **Không copy raw resolver exception** sang message hoặc extensions.debug.
- Không cho extensions chứa SQL, tenant, owner, authorization rule hay stack.
- **Field-level authorization:** trường nhạy cảm phải null/omitted theo GraphQL schema/authorization contract, không để dữ liệu ở các sibling fields.
- **Aliases/batching:** attacker có thể đo hidden IDs qua nhiều aliases; áp quyền per object và giới hạn query complexity.
- **Introspection:** schema metadata cần chính sách riêng nếu trong schema có internal-only capabilities.
- **Error paths:** GraphQL path có thể chứa field/index/alias do caller yêu cầu; không đưa internal object IDs hoặc root private type names ngoài contract.
- **Partial data:** response có một số fields hợp lệ không có nghĩa có thể trả fields đã bị DENY.

### 11.3. gRPC: status codes và details

Một ánh xạ gợi ý:

| Tình huống | gRPC status thường dùng |
| --- | --- |
| Chưa xác thực hoặc credential không hợp lệ | UNAUTHENTICATED |
| Đã xác thực nhưng thiếu action | PERMISSION_DENIED |
| Resource absent/hidden theo disclosure policy | NOT_FOUND |
| Conflict về state/version | ABORTED hoặc FAILED_PRECONDITION theo contract |
| Rate/quota hạn chế | RESOURCE_EXHAUSTED |
| Dependency/PDP unavailable | UNAVAILABLE |
| Internal unexpected failure | INTERNAL |

Nếu gửi **google.rpc.Status details** hoặc error metadata, vẫn cần allowlist thông tin công khai; không tự trả toàn bộ rich error từ exception/PDP. Một caller có thể không được phép biết resource ID nằm trong error details.

Với **gRPC streaming**, permission mở stream không tự cho phép đọc mọi business message. Nếu ứng dụng phát dữ liệu trước khi kiểm quyền, status PERMISSION_DENIED gửi sau đó **không thu hồi được bytes đã phát**.

### 11.4. WebSocket và Server-Sent Events (SSE)

Một kết nối WebSocket/SSE có thể cần:

- Xác thực lúc mở kết nối.
- Authorization theo topic/channel/subscription.
- Authorization theo tenant/object cho từng event hoặc stream partition.
- Token expiry/revocation/reauthorization policy cho long-lived connection.
- Thông báo đóng kết nối an toàn, không rò tên channel hoặc object khác tenant.

Không nên gửi:

~~~json
{
  "event": "subscription_denied",
  "privateChannel": "tenant.south.payments",
  "owner": "finance-admin",
  "requiredRole": "BANK_SUPERUSER"
}
~~~

khi caller không được phép discover channel.

Một message phù hợp hơn là **subscription unavailable** cùng client-safe code; internal logs nắm lý do thật.

### 11.5. Batch APIs và per-item disclosure

Một batch request:

~~~json
{
  "documentIds": ["doc-N81", "doc-S91", "does-not-exist"]
}
~~~

Nếu doc-N81 thuộc north, doc-S91 thuộc south và caller chỉ có grant north, response không nên xác nhận doc-S91 tồn tại:

~~~json
{
  "results": [
    { "requestedId": "doc-N81", "status": "ok" },
    {
      "requestedId": "doc-S91",
      "code": "RESOURCE_UNAVAILABLE"
    },
    {
      "requestedId": "does-not-exist",
      "code": "RESOURCE_UNAVAILABLE"
    }
  ]
}
~~~

**requestedId do caller đã gửi** có thể được echo nếu API contract và privacy policy cho phép, nhưng không bổ sung owner/tenant/status của hidden object. Batch phải kiểm **từng item**, kể cả khi user có quyền trên item đầu tiên.

Nếu requestId hay requestedId có nội dung không an toàn, validate/escape trước khi hiển thị để ngăn HTML/log injection.

### 11.6. Async jobs và background worker

Một API có thể trả 202 Accepted khi job được tạo, sau đó worker xử lý. Cần phân biệt:

~~~text
request accepted for processing
job authenticated/authorized at enqueue
job authorized at execution or valid delegated scope
job execution committed/failed/pending
public job status visible only to authorized caller
~~~

Nếu worker từ chối một job do thiếu grant, job-status API hoặc push notification **không được tiết lộ hidden resource metadata**. Không trả public “Thành công” khi worker thực tế DENY; cũng không phát raw worker stack trace vào notification.

Một job có thể được enqueue khi user còn quyền nhưng quyền bị revoke trước lúc chạy. Policy phải xác định **reauthorize at execution** hoặc một delegation có expiry/scope rõ; thông báo “Đã nhận yêu cầu” không phải authorization vĩnh viễn.

### 11.7. CLI, admin script và internal API

CLI có thể hữu ích hơn web trong việc hiển thị error code và requestId, nhưng **không được xem mọi CLI caller là trusted admin**. Một script dùng service account chỉ được xem reasons chi tiết nếu chính service identity có quyền trên diagnostics.

Ví dụ output:

~~~text
Error: ACCESS_DENIED
Bạn không có quyền thực hiện thao tác này.
Request ID: req-opaque-93
~~~

Đừng in toàn bộ Authorization header, cloud secret, private resource payload hoặc debug policy stack vào stdout/stderr mặc định — các log này dễ được lưu vào CI/CD artifacts.

### 11.8. Webhooks và callback từ bên ngoài

Khi webhook sender không có quyền hoặc signature không hợp lệ:

- Phản hồi gọn, không tiết lộ webhook secret/version, merchant account, private resource, signature expected value.
- Chỉ tin sender authentication và message provenance sau verify.
- Không tạo business side effect khi error, kể cả khi provider retry.
- Rate limit/record attempts theo privacy policy; không trả chi tiết có thể giúp đoán signing secret.
- Những lỗi asynchronous cần được tra qua kênh support an toàn, không dump internal logs vào response.

## 12. Frontend: hiển thị lỗi an toàn không thay server enforcement

Frontend có thể giúp UX nhưng **không phải ranh giới authorization**. Ẩn button Delete hoặc hiển thị toast ACCESS_DENIED không ngăn một caller gửi request trực tiếp tới API.

### 12.1. Một mapping frontend tối thiểu

~~~typescript
type SafeErrorCode =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "STEP_UP_REQUIRED"
  | "REQUEST_CONFLICT"
  | "TOO_MANY_REQUESTS"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

const viMessages: Record<SafeErrorCode, string> = {
  AUTHENTICATION_REQUIRED: "Bạn cần đăng nhập để tiếp tục.",
  ACCESS_DENIED: "Bạn không có quyền thực hiện thao tác này.",
  RESOURCE_UNAVAILABLE:
    "Không tìm thấy tài nguyên hoặc tài nguyên không thể truy cập.",
  STEP_UP_REQUIRED: "Cần xác minh bổ sung để tiếp tục thao tác.",
  REQUEST_CONFLICT: "Dữ liệu đã thay đổi. Vui lòng tải lại.",
  TOO_MANY_REQUESTS: "Bạn đang thao tác quá thường xuyên.",
  SERVICE_UNAVAILABLE: "Hiện chưa thể xử lý yêu cầu.",
  INTERNAL_ERROR: "Đã xảy ra lỗi. Vui lòng thử lại."
};

function safeMessageForCode(rawCode: unknown): string {
  if (typeof rawCode !== "string") {
    return viMessages.INTERNAL_ERROR;
  }
  if (Object.prototype.hasOwnProperty.call(viMessages, rawCode)) {
    return viMessages[rawCode as SafeErrorCode];
  }
  return viMessages.INTERNAL_ERROR;
}
~~~

Chỉ lấy code từ **hợp đồng API**. Không dùng raw error.detail nếu backend có thể trả ngẫu nhiên thông tin, đặc biệt khi migration service còn chưa dùng safe mapper.

### 12.2. Không dùng raw HTML

Sai:

~~~typescript
// SAI: err.message có thể chứa untrusted content.
errorContainer.innerHTML = serverError.message;
~~~

Dùng text rendering/escaping của framework, hoặc textContent khi thao tác DOM; tốt hơn là render **localized message catalog** và chỉ chèn placeholders được phép sau khi validate/disclosure check.

Một chuỗi từ server có thể chứa HTML/JavaScript, điều khiển Unicode hoặc JSON escape khiến UI/telemetry bị injection, kể cả khi lỗi xuất phát từ PIP hoặc upstream service.

### 12.3. Frontend không được tự kết luận “bị khóa” từ 403

403 có thể do thiếu role, workflow denial, tenant mismatch hoặc action không phù hợp. Frontend không nên tự xóa account/session hoặc chuyển tenant khác chỉ vì gặp 403.

401 có thể dẫn đến sign-in, nhưng cần kiểm **đúng endpoint, token type, session contract và redirect an toàn**; không tạo login redirect loop khi identity provider đang lỗi.

### 12.4. Step-up UX cần chống phishing và lộ secret

Nếu code STEP_UP_REQUIRED:

- Challenge phải đến từ **server và identity flow đáng tin**, không lấy URL tùy ý trong response body.
- Hiển thị rõ hành động người dùng đang xác nhận ở mức đã có quyền biết.
- Không yêu cầu gửi OTP/token cho support.
- Không coi step-up completion là PERMIT cho object; backend phải reauthorize.
- Sau khi challenge hết hạn, có message trung lập; không tiết lộ thiết bị/nguồn MFA của người khác.

### 12.5. Retry UX cho high-risk action

Một nút “Thử lại” có thể nguy hiểm với payment/delete/role changes:

- Nếu request chưa rõ outcome, frontend phải dùng **idempotency key** hoặc status/reconciliation endpoint.
- Không tự gửi payment mới vì thấy **SERVICE_UNAVAILABLE**.
- Với 409/412, yêu cầu tải lại và đánh giá transaction mới trước khi retry.
- Không thay amount, beneficiary, actor/tenant hoặc token audience để “thử cách khác”.
- Chỉ báo “Đã hoàn tất” khi backend có execution outcome xác thực, không phải khi UI toast đã hiển thị.

### 12.6. Xử lý loading/empty state an toàn

Không để giao diện sau 404 hidden resource hiển thị:

~~~text
Invoice đã tồn tại nhưng hiện bạn không có quyền.
Owner: Finance South.
~~~

có thể do client cache từ trước. Khi user chuyển tenant/session hoặc role revoked, clear/invalidate cache được thiết kế đúng; không gửi stale object details trong snackbar/modal do một request mới bị DENY.

### 12.7. Analytics/telemetry là một kênh xuất dữ liệu

Một frontend có thể gửi error event đến analytics SDK. Không đưa vào tracking payload:

- URL đầy đủ chứa invite token, reset token hoặc private object reference.
- Raw Authorization header hay message body.
- User email hoặc tenant name nhạy cảm trong debug reason.
- Full stack trace/server exception.
- Request body với tài liệu, payment, medical/employee data.

Gửi **safe error code, service/route class, opaque requestId** nếu được phép và tuân privacy policies.

## 13. Các đường lộ lỗi qua infrastructure và caching

### 13.1. CDN và proxy cache

Một error 404/403 chứa thông tin user-specific không được cache công khai để user khác nhận. Với protected API, **Cache-Control: no-store** thường là lựa chọn an toàn cho lỗi authentication/authorization nhạy cảm.

Tùy kiến trúc, proxy/CDN vẫn cần kiểm:

- Cache key có phân biệt Authorization/session/tenant đúng không?
- Status 404 có bị negative-cache lâu trong khi quyền user vừa thay đổi không?
- Caching layer có tự thay text/headers hoặc redirect sang trang công khai không?
- Có leak response qua shared cache khi user switch account?
- ETag/Last-Modified/Content-Range có suy ra hidden object state không?

**No-store là một phần, không phải toàn bộ giải pháp**. Ở edge còn phải cấu hình cache bypass, auth headers và invalidation đúng.

### 13.2. Response headers và debug flags

Các headers có thể lộ:

~~~text
X-Debug-Policy-Id: finance-private-allow-17
X-Resource-Tenant: south
X-Resource-Owner: user-chi
X-Backend-Host: authz-db-prod-03
X-SQL-Error: permission denied for table...
~~~

Một allowlist headers nên giữ các fields cần thiết: Content-Type, Cache-Control, request ID đã sanitize, WWW-Authenticate đúng contract và các security headers liên quan. Không để debug mode của staging tự bật ở production.

### 13.3. Redirect, URL và Referer

Không đặt token recovery, invoice private name hoặc role/path nội bộ vào URL hỗ trợ. Một redirect đến external domain có thể truyền query/path qua browser history, referrer hoặc analytics.

Nếu trả loginUrl/helpUrl trong error, lấy từ trusted configuration/allowlist, không dùng untrusted returnUrl gây open redirect.

### 13.4. CORS và cross-origin data exposure

CORS không thay authentication/authorization. Một cấu hình CORS quá rộng kèm credential có thể để website khác đọc error bodies hoặc protected responses trong browser, tùy request context và cookies.

Vì vậy:

- Chỉ cho trusted origins theo policy.
- Kiểm credentialed requests, preflight và Vary: Origin khi cần.
- Không dựa vào “browser không cho đọc” để bảo vệ API trước server-side callers.
- Error responses phải áp đúng CORS/security headers, không mở rộng thành * với credentials.
- Cross-site request forgery và token/session controls vẫn cần độc lập.

### 13.5. Service mesh và gateway lỗi có thể khác app

Một proxy có thể tạo 401/403/404 trước khi request đến application, với body/headers khác thông điệp chuẩn. Một access denial có thể đến từ:

~~~text
WAF / CDN
  -> API gateway
  -> service mesh
  -> application PEP
  -> database/RLS
~~~

Cần định nghĩa contract cho **các lớp có thể trực tiếp trả response**; tránh upstream proxy tự xuất stack, policy rules, internal principal hoặc metadata mà app không kiểm.

Không thể chỉ sửa exception handler ở application rồi giả định mọi 403 đều an toàn.

### 13.6. Error response và content negotiation

Nếu API hỗ trợ JSON, HTML, XML hoặc text/plain, mọi format phải có safe error mapping. Một developer có thể sanitize JSON nhưng HTML error page vẫn in stack trace hoặc framework debug screen.

Test tất cả media types/Accept headers quan trọng; không bật development exception page trên production.

### 13.7. HTTP HEAD và metadata

Một HEAD request không có response body nhưng status, Content-Length, ETag, Last-Modified và cache headers vẫn có thể tiết lộ resource existence/size. Conceal policy phải áp cho HEAD và metadata methods, không chỉ GET.

## 14. Fail closed: lỗi phân quyền không trở thành thao tác thành công

### 14.1. Các loại lỗi từ hệ thống quyết định quyền

| Trạng thái | Ý nghĩa | Hành vi an toàn |
| --- | --- | --- |
| PERMIT | Đã xác định đủ điều kiện quyền | Có thể tiếp tục, vẫn kiểm business/transaction |
| DENY | Có rule từ chối | Chặn |
| NOT_APPLICABLE | Không có allow rule phù hợp | Default deny |
| INDETERMINATE | PIP/PDP không thể xác minh đầy đủ | Không thực thi protected action |
| Authentication unavailable | Không xác minh identity | Không chấp nhận request như authenticated |
| Resource lookup unavailable | Không biết tenant/owner/status | Không cho action dựa vào guess |
| Policy snapshot stale quá SLA | Không đủ freshness | Revalidate hoặc fail closed |
| Audit required nhưng audit unavailable | Không bảo đảm obligation | Với action yêu cầu audit bền vững, chặn hoặc dùng cơ chế durable phù hợp |
| Side effect outcome unknown | Có thể đã commit | Reconcile/idempotency; không tự báo failure |

### 14.2. Anti-pattern: “Cho qua để người dùng không thấy lỗi”

~~~typescript
// SAI: PDP timeout không được biến thành cấp quyền.
let allowed = true;
try {
  allowed = await pdp.canDeleteDocument(actor, documentId);
} catch (_) {
  allowed = true;
}
if (allowed) {
  await db.deleteDocument(documentId);
}
~~~

Cách đúng:

~~~typescript
const decision = await pdp.check({
  principal: actor,
  action: "document.delete",
  resourceId: documentId
});

if (decision !== "PERMIT") {
  // Chọn safe code theo denial/disclosure/error classification.
  // Không thực hiện delete.
  return deniedResult;
}

await deleteWithTrustedObjectAndVersionChecks();
~~~

Trường hợp PDP throw phải được catch bởi **error boundary fail closed**. Không có một response body đẹp nào bù được việc xóa nhầm tài liệu.

### 14.3. Không che lỗi hệ thống bằng message sai ngữ nghĩa

Nếu PIP bị timeout, “Bạn không có quyền” có thể khiến người dùng đi xin role không cần thiết. Khi policy cho phép công bố outage, nên dùng **SERVICE_UNAVAILABLE** cùng retry guidance, nhưng không tiết lộ tên PIP cluster/instance.

Tuy nhiên nếu error classification chính xác sẽ tiết lộ resource existence trong một endpoint nhạy cảm, có thể cần ưu tiên **conceal-disclosure contract**. Tính đúng đắn của response và confidentiality phải được xem xét cùng nhau.

### 14.4. Không lạm dụng 404 để che mọi lỗi

Trả 404 cho mọi thứ gồm service outage có thể gây:

- Client xóa local bookmark/cache vì tin resource đã mất.
- CDN negative caching làm user mất quyền xem sau khi hệ thống hồi phục.
- Người vận hành không phân biệt outage với unauthorized access.
- Retry logic không xử lý sự cố tạm thời.

Nếu conceal policy yêu cầu 404 cho hidden object, chỉ áp tại những trường hợp được xác định; lỗi unknown cần một contract fail-closed được review, không tự trả thành công hoặc xác nhận existence.

### 14.5. Error handling trong giao dịch rủi ro cao

Một giao dịch thanh toán/phân quyền role có thể có:

~~~text
Authorization PERMIT
DB transaction commits execution intent
Provider request times out
Outcome UNKNOWN
~~~

Thông điệp “Thất bại, hãy thử lại” có thể khiến gửi lại tiền. Cần **pending verification, stable idempotency reference, status endpoint được authorize** và reconciliation. Thông điệp an toàn phải phản ánh **execution outcome thực** ở mức caller có quyền biết.

## 15. Ma trận negative tests cho User message an toàn

Đừng chỉ assert **status=403**. Cần kiểm tra **response body, public code, headers, cache, timing đáng kể, side effects và internal audit**. Một DENY đúng không được làm lộ thông tin về tài nguyên hoặc tenant khác.

**Fixture:**

- User **An** thuộc tenant **north**, có thể đọc doc-N81 và xem invoice inv-N81 nhưng không có quyền approve.
- User **Chi** thuộc tenant **south**, sở hữu doc-S91, inv-S91 và pay-S91.
- An không có permission discover/read với tài nguyên south.
- API cung cấp REST, GraphQL, gRPC, batch, export worker, WebSocket, CLI và audit support; có API gateway/CDN, PIP/PDP, frontend và telemetry.

### 15.1. Authentication và 401

| Test | Kết quả mong đợi |
| --- | --- |
| Không token gọi protected invoice API | 401, hướng dẫn sign-in trung lập |
| Token sai signature/issuer | Không PERMIT, không in verification details |
| Token hết hạn | 401 theo auth contract, không có private resource metadata |
| Token sai audience | Không PERMIT, không leak token claims |
| Client gửi X-User-Id=admin nhưng không credentials | Không thành authenticated principal |
| Identity provider outage | Fail closed, không dùng fallback admin |
| WWW-Authenticate challenge | Đúng scheme, không raw token/secret |
| 401 body in email hoặc ID account thật | Phát hiện information disclosure |
| Session revoked nhưng JWT chưa hết hạn | Không PERMIT ngoài freshness SLA |
| Open redirect trong login flow | Không chuyển hướng sang untrusted domain |
| Locale ngoài allowlist | Safe fallback, không raw exception |
| ID token dùng như API access token | Reject theo token-type policy |

### 15.2. 403/404 và tài nguyên không được discover

| Test | Kết quả mong đợi |
| --- | --- |
| An sửa doc-N81 nhưng chỉ có read | 403 an toàn nếu được discover |
| An đọc doc-S91 có thật | 404 RESOURCE_UNAVAILABLE nếu conceal policy |
| An đọc một ID không tồn tại | Public status/code/detail giống hidden |
| 404 hidden trả code HIDDEN, 404 missing trả NOT_FOUND | Negative test phát hiện oracle |
| 403 trả required role ADMIN_FINANCE | Phát hiện policy disclosure |
| 403 trả actual tenant south | Phát hiện tenant leak |
| 403 trả owner email/beneficiary | Phát hiện resource metadata leak |
| 404 hidden có debug header riêng | Phát hiện header oracle |
| HEAD hidden trả ETag/size nhưng GET 404 | Phát hiện metadata leak |
| Search/count gồm cả hidden results | Không công bố số lượng ngoài quyền |
| Batch chứa doc-N81, doc-S91, missing | Hidden và missing item cùng public result |
| Error related-resource lộ vendor/owner bí mật | Không công bố related metadata |
| Known UUID thật ở tenant khác | Vẫn DENY/conceal |
| Hidden existing khác missing về timing đáng kể | Threat-model timing review |
| User được discover nhưng không read | Không xuất object nội dung; 403 theo contract |
| An gọi DELETE lên hidden doc-S91 | Không side effect và không lộ existence |
| Resource vừa đổi tenant | Không dùng metadata stale để xuất thông tin |
| Public response chứa policy ID/ABAC expression | Test fail |

### 15.3. PIP/PDP và fail closed

| Test | Kết quả mong đợi |
| --- | --- |
| PDP trả DENY | Không protected data/side effects |
| PDP trả NOT_APPLICABLE | Default deny |
| PDP trả INDETERMINATE | Fail closed, lỗi sanitized |
| PIP thiếu tenant metadata | Không suy tenant từ body |
| PDP/PIP timeout | Không PERMIT, không in internal host/stack |
| Global catch biến exception thành true | Test phát hiện fail-open |
| Policy cache quá stale sau revoke | Không PERMIT ngoài SLA |
| Audit bắt buộc nhưng audit sink outage | Xử lý theo durability obligation, không silent bypass |
| DB commit failed sau PERMIT | Không báo thành công |
| Provider timeout sau khi nhận lệnh | UNKNOWN/reconcile, không gửi mới vô điều kiện |
| Caller sửa action=read khi request delete | Backend vẫn check delete |
| Proxy mặc định trả framework stack | Sanitized ở đúng layer |
| Log có access token hoặc OTP | Secret/privacy test fail |
| Public reason PIP_TIMEOUT_HOSTNAME_SHARD_3 | Không xuất internal reason |
| Worker nhận role=admin trong event | Không tin metadata không xác thực |

### 15.4. GraphQL, gRPC, streams và background jobs

| Test | Kết quả mong đợi |
| --- | --- |
| GraphQL HTTP 200 chứa raw resolver exception | Sanitized errors/extensions |
| GraphQL extensions có SQL query/stack | Không leak |
| GraphQL aliases probe 100 hidden IDs | Per-object conceal và query controls |
| GraphQL partial data chứa sibling private field | Field-level authorization bảo vệ |
| gRPC PERMISSION_DENIED chứa tenant name trong rich status | Sanitized |
| gRPC hidden/missing đều có NOT_FOUND theo policy | Public contract đồng nhất |
| gRPC stream gửi data trước khi check | Test phát hiện irreversible leak |
| WebSocket join private channel | Không lộ tên/owner channel |
| SSE stream sau role revoke | Tuân revocation/reauthorization SLA |
| Async job có user bị revoke trước execution | Không side effect trái quyền |
| Job-status endpoint nhận ID của tenant khác | Không tiết lộ status/existence |
| Webhook invalid signature | Không tiết lộ expected signature |
| Email export failure chứa private file title | Không gửi metadata ngoài quyền |
| CLI in cloud token, SQL or policy trace | Sanitized stdout/stderr |
| Legacy admin endpoint bypass mapper | Negative test phát hiện |

### 15.5. Frontend, locale, accessibility và telemetry

| Test | Kết quả mong đợi |
| --- | --- |
| Frontend hiển thị err.message raw | Chỉ dùng safe catalog |
| Locale thiếu bản dịch | Fallback đã review, không raw stack |
| Locale có path traversal string | Không load file ngoài allowlist |
| Error HTML/script trong server field | Không render bằng innerHTML |
| Toast chứa private object title sau 403 | Chỉ hiển thị fields caller được xem |
| Screen reader không đọc blocking error | A11y test phát hiện |
| Error chỉ báo bằng màu | Bổ sung text/semantics |
| 403 làm frontend tự logout | Không nhầm authz với authn |
| 401 và identity provider outage gây redirect loop | UX contract xử lý đúng |
| Step-up URL từ untrusted error param | Chặn open redirect/phishing |
| Step-up success nhưng thiếu object grant | Backend vẫn DENY |
| Message yêu cầu user gửi OTP cho support | Security content test fail |
| Unknown error code hiển thị raw exception | Safe fallback |
| Analytics SDK gửi raw Authorization header | Không gửi secrets |
| Cached details tenant cũ còn trên UI sau 404 | Cache/session isolation xử lý |

### 15.6. Headers, caching và requestId

| Test | Kết quả mong đợi |
| --- | --- |
| CDN cache user-specific 403/404 dùng chung | Cache isolation/no-store phù hợp |
| Hidden 404 bị negative-cache lâu sau grant update | Review invalidation policy |
| Header X-Resource-Tenant chứa south | Loại bỏ |
| Header X-Policy-Debug chứa internal role path | Loại bỏ |
| Header Server-Timing tiết lộ resource branch | Side-channel review |
| RequestId từ client có newline/control chars | Validate/regenerate |
| RequestId chứa user email hoặc tenant | Opaque identifier |
| User có requestId của người khác tra audit | Vẫn phải authorize audit.read |
| CORS quá rộng với credentials | Security config review |
| HelpUrl/loginUrl redirect đến untrusted host | Allowlist |
| text/html error page bật debug traceback | Sanitized |
| HEAD/Range trả metadata trong khi GET hidden | Không leak |
| Retry-After lộ state hạn mức nhạy cảm của user khác | Kiểm disclosure |
| Error có ETag riêng cho existing hidden object | Không public metadata |

### 15.7. User-facing message và side effects

| Test | Kết quả mong đợi |
| --- | --- |
| Error says “Số tiền 50m của Chi bị chặn” | Không lộ payment ngoài quyền |
| Error says “Bạn phải trở thành FinanceSuperAdmin” | Không lộ grant path |
| Access request flow tự cấp quyền sau lỗi | Không tự approve |
| 403 nhưng DB row đã cập nhật | Critical enforcement mismatch |
| 404 hidden nhưng content đã streaming một phần | Critical data leak |
| 409 do resource version conflict | Không commit stale transaction |
| 503 do PDP outage | Không chạy protected operation |
| 429 rate limiting nhưng caller có object ID trái quyền | Rate limit không thay BOLA check |
| Payment UNKNOWN nhưng UI báo Failed, khuyến khích retry | Test phát hiện duplicate risk |
| Error message theo tiếng Việt khác disclosure tiếng Anh | I18n security review |
| Support UI với requestId hiển thị toàn audit cross-tenant | Permission review |

### 15.8. Bất biến quan trọng cho test tự động

~~~text
For each protected operation:
  authenticate principal;
  derive canonical action and resource at server;
  only explicit PERMIT may execute;
  DENY/NOT_APPLICABLE/INDETERMINATE do not execute;
  choose public error from reviewed catalog;
  never include secret/policy/tenant metadata without permission;
  keep internal audit separately protected.

For each concealed-existence resource:
  hidden-existing and nonexistent produce equivalent
  public code/status/type/detail and allowed headers;
  do not leak via count, cache, stream or related objects.

For a high-risk mutation:
  response represents the actual commit/outcome contract;
  UNKNOWN is not silently rewritten as failed or succeeded;
  idempotency/reconciliation protects retries.
~~~

Một negative test cần dùng **ID có thật nhưng ngoài quyền**, không chỉ ID không tồn tại. Kiểm thêm database state, event broker, downstream provider sandbox và logs khi request bị chặn.

## 16. Kiểm thử differential và tránh kết luận sai

### 16.1. So sánh public error shape

~~~typescript
type PublicErrorShape = {
  status: number;
  code: string;
  title: string;
  detail: string;
  type: string;
  cacheControl: string | null;
};

type HttpTestClient = (path: string) => Promise<{
  status: number;
  body: Record<string, unknown>;
  headers: Record<string, string>;
}>;

async function publicShape(
  get: HttpTestClient,
  path: string
): Promise<PublicErrorShape> {
  const r = await get(path);
  return {
    status: r.status,
    code: String(r.body.code),
    title: String(r.body.title),
    detail: String(r.body.detail),
    type: String(r.body.type),
    cacheControl: r.headers["cache-control"] ?? null
  };
}

async function assertHiddenEqualsMissing(
  get: HttpTestClient,
  hiddenExistingPath: string,
  nonexistentPath: string
): Promise<void> {
  const hidden = await publicShape(get, hiddenExistingPath);
  const missing = await publicShape(get, nonexistentPath);
  if (JSON.stringify(hidden) !== JSON.stringify(missing)) {
    throw new Error("Conceal-existence response differs");
  }
}
~~~

Đây chỉ là **test helper minh họa**. RequestIds thường khác nhau giữa requests, nên phải kiểm riêng format/không lộ PII, không yêu cầu equality. Còn phải kiểm **content length, ETag, Location, timing quan sát được, redirect, cache/CDN** và mọi response fields khác.

### 16.2. Timing tests phải có threat model

Latency HTTP/DB có jitter do cache/network. Nếu timing side channel là rủi ro đáng kể, cần nhiều samples, so sánh distributions và kiểm confounders. Thêm một sleep cố định không bảo đảm constant-time cho toàn hệ thống.

### 16.3. Test chính trạng thái thực

Một 403 không đủ chứng minh DELETE chưa chạy; test cần kiểm object vẫn nguyên trong trusted fixture. Một 404 không chứng minh dữ liệu chưa bị gửi qua streaming trước lỗi. Khi PDP PERMIT nhưng DB conflict, frontend không được báo committed.

### 16.4. Test đa personas/locale

Test anonymous, user cùng tenant thiếu action, user khác tenant, support impersonation read-only, tenant admin, service worker, suspended user và người có discover nhưng không read. Locale vi/en phải giữ **cùng disclosure**, dù byte strings khác nhau.

### 16.5. Test mọi đường trả lỗi

~~~text
API Gateway / WAF / CDN
-> REST middleware and controller
-> GraphQL/gRPC
-> async batch/worker/job status
-> object storage/database/RLS
-> frontend/mobile/CLI
-> audit/observability pipeline
~~~

Global exception handler tốt không sửa được một route đã serialize private data trước khi authorization. Mọi đường cần kiểm server-side PEP, data projection và safe error envelope.

## 17. Bài tập tình huống: API đã DENY nhưng error vẫn tiết lộ dữ liệu tenant khác

**Bối cảnh:** Một ứng dụng SaaS quản lý hóa đơn và tài liệu cho hai tenants **north** và **south**.

- **An** thuộc north, được đọc/sửa hóa đơn của north nhưng không được biết tài liệu confidential của south có tồn tại.
- **Chi** thuộc south, sở hữu invoice **inv-S91**, số tiền **90.000.000 VND**, liên kết document **doc-S92** và một beneficiary riêng.
- **Bình** là support operator được phép xem một số audit metadata khi có support case, nhưng không có quyền truy cập mọi invoice.
- API có REST endpoint **GET /api/invoices/:id**, **POST /api/invoices/:id/approve**, GraphQL **invoice(id)** và gRPC **InvoiceService.Get**.
- Backend đã có PDP kiểm principal/action/resource/tenant và thường trả DENY cho An khi An gửi **inv-S91**.
- Tuy nhiên error mapper trả **403** cho object có thật và **404** cho object không tồn tại.
- Response 403 có text: “Invoice inv-S91 thuộc tenant south; cần role FinanceManagerSouth, owner Chi.”
- Một custom error header **X-Policy-Rule: allow-finance-south-v12** cũng được trả trong 403.
- GraphQL resolver throw nguyên exception, khiến **extensions.exception.stacktrace** chứa database query.
- Mobile app hiển thị raw serverError.message và gửi nguyên response body tới analytics SDK.
- Một CDN cache một số 404 theo URI trong 10 phút, không xét Authorization và tenant/session.
- Resource **doc-S92** có thể được dò qua HEAD; HEAD trả **ETag** khi ID thật, GET bị 404.
- PIP đôi khi timeout; một middleware catch lỗi rồi trả **403 ROLE_MISSING** thay vì 503.
- Support audit API chỉ cần requestId để trả internal event, không kiểm **audit.read** permission.
- Người dùng có thể tự gửi **X-Request-ID** chứa email, dấu xuống dòng hoặc ký tự điều khiển.
- Một email export worker báo “Export thất bại: tài liệu mật của Chi không được phép tải”, gửi cho An.
- Một payment operation có provider timeout sau khi execution intent được commit; frontend báo “Giao dịch thất bại. Hãy thử lại” và tạo idempotency key mới.
- Team chỉ kiểm **HTTP status** trong tests và cho rằng authorization đã an toàn vì không trả full invoice JSON.

### 17.1. Câu hỏi tình huống

1. Backend DENY đúng action đọc invoice đã đủ bảo vệ confidentiality chưa?
2. Vì sao 403 cho inv-S91 và 404 cho unknown invoice ID là một kênh dò existence?
3. Nếu An không có discover grant với inv-S91, response thích hợp nên là gì?
4. Có phải mọi 403 đều phải biến thành 404 không? Cho ví dụ ngoại lệ hợp lệ.
5. Response 403 nêu tên owner, tenant và role vi phạm nguyên tắc nào?
6. Bỏ fields owner/tenant trong JSON nhưng giữ X-Policy-Rule có đủ không?
7. GraphQL HTTP 200 với errors chứa stack trace nguy hiểm thế nào?
8. Mobile app hiển thị raw exception và gửi analytics tạo thêm đường rò gì?
9. CDN cache 404 chung theo URI có thể gây vấn đề gì khi permission thay đổi?
10. HEAD trả ETag cho doc-S92 nhưng GET 404 có tiết lộ existence không?
11. PIP timeout có phải là user thiếu role không?
12. Trong trường hợp PIP timeout, protected action phải xử lý thế nào?
13. Có nên trả internal policy rule, database shard hoặc error stack cho user để họ tự debug không?
14. Chỉ cần requestId là có thể xem audit không? Vì sao?
15. RequestId nên được sinh và validate ra sao?
16. Email worker có nên nhắc tên tài liệu mật của Chi trong lỗi gửi An không?
17. Ở GraphQL batch/aliases, An có thể thử nhiều resource IDs trong một request; phải kiểm quyền thế nào?
18. Nếu user thuộc north được quyền xem invoice của north nhưng không được approve, thông báo 403 nào hữu ích mà vẫn an toàn?
19. Provider timeout sau khi payment intent đã commit có chứng minh money movement thất bại không?
20. Vì sao frontend tạo idempotency key mới ngay khi thấy timeout có nguy cơ nhân đôi payment?
21. Nên phân biệt public code và internal reason trong audit thế nào?
22. Negative tests nào chứng minh sau khi sửa không chỉ body JSON mà mọi kênh disclosure đều được bảo vệ?

### 17.2. Gợi ý lời giải

1. **Chưa.** Error body/status/headers, GraphQL extensions, timing, cache và email vẫn có thể tiết lộ resource metadata, dù main handler không trả full object.
2. Existing bị 403 còn missing bị 404 giúp attacker thử IDs và biết ID nào tồn tại.
3. Khi policy yêu cầu conceal, trả **404 RESOURCE_UNAVAILABLE** với public contract không phân biệt hidden-existing và nonexistent; không nêu tên tenant hoặc owner.
4. **Không.** Nếu caller đã có discover grant với invoice thuộc tenant của mình nhưng thiếu quyền approve, **403** an toàn và hữu ích hơn.
5. Vi phạm **data minimization, least disclosure và object/tenant authorization** đối với metadata; error không được dùng như read endpoint.
6. **Không.** Header cũng là kênh public disclosure; phải lọc toàn bộ response, không chỉ body.
7. GraphQL lỗi có thể lộ SQL, tên bảng, query parameters, internal service names, policy logic; **errors/extensions** cần sanitize.
8. Mobile hiển thị private detail cho người dùng và analytics SDK có thể nhận dữ liệu sang hệ thống ngoài phạm vi cho phép; phải dùng safe catalog và telemetry tối thiểu.
9. Shared 404 negative cache có thể trộn user sessions/tenants hoặc giữ trạng thái không truy cập được sau khi grant thay đổi; dùng cache isolation/no-store và policy invalidation phù hợp.
10. **Có.** ETag của HEAD có thể chứng minh object tồn tại hay thay đổi dù GET 404; disclosure policy phải áp với HEAD và metadata.
11. **Không.** PIP timeout là không đủ dữ kiện phân quyền, thường là **INDETERMINATE**; không được ghi nhầm thành missing role.
12. **Fail closed:** không thực hiện protected action, trả lỗi tạm thời đã sanitize khi phù hợp; audit vẫn ghi dependency failure.
13. **Không mặc định.** Những thông tin này thuộc internal audit/support đã được phân quyền.
14. **Không.** RequestId là correlation reference, không phải bearer capability; cần authenticate/authorize **audit.read** và tenant scope.
15. Dùng opaque server-issued ID hoặc validate input trusted gateway, giới hạn charset/length, không lộ email/tenant và tránh newline/log injection.
16. **Không.** Error notification cũng là user message; chỉ dùng safe code và context An được xem.
17. Phải authorize **từng item/field**, cùng conceal semantics, không tự cấp quyền cho toàn bộ batch vì item đầu hợp lệ.
18. Có thể báo “Bạn không có quyền phê duyệt giao dịch này”, nếu quyền discover invoice đã xác minh; không nêu required role hoặc private reviewer.
19. **Không.** Timeout có thể xảy ra sau khi provider đã nhận lệnh; outcome UNKNOWN cần reconciliation.
20. Idempotency key mới có thể tạo **payment execution intent thứ hai**; cần giữ reference ổn định và kiểm provider status trước khi retry.
21. Public code như **RESOURCE_UNAVAILABLE** chỉ cho user; internal audit có thể ghi **TENANT_SCOPE_MISMATCH, policyVersion, principal, resourceRef** trong kho có quyền bảo vệ.
22. Test status/code/body/headers cho hidden vs nonexistent; HEAD/ETag, GraphQL stack, gRPC details, frontend toast, analytics, email, CDN caching, audit access, PDP outage, requestId injection, worker và side effects.

### 17.3. Một phương án sửa đúng nguyên tắc

~~~mermaid
flowchart TD
    A["Client request with actor credential"] --> B["Authenticate actor"]
    B --> C{"Authenticated?"}
    C -->|"Không"| U["401 + safe message"]
    C -->|"Có"| D["Resolve canonical action and resource metadata"]
    D --> E["Business PEP/PDP + discover policy"]
    E --> F{"Decision"}
    F -->|"PERMIT"| G["Read scoped projection / execute safe transaction"]
    F -->|"DENY and conceal"| H["404 RESOURCE_UNAVAILABLE"]
    F -->|"DENY but discover allowed"| I["403 ACCESS_DENIED"]
    F -->|"INDETERMINATE"| J["Fail closed + safe service error"]
    G --> K["Audit decision and actual outcome"]
    H --> K
    I --> K
    J --> K
    U --> K
    K --> L["Response uses safe catalog; diagnostics protected separately"]
~~~

Các thay đổi quan trọng:

1. **Trusted identity/authorization** ở backend, không dựa frontend hoặc token raw.
2. **Conceal-existence** nhất quán trong public status, code, text, headers và các media types.
3. **Không serialize PDP/PIP exceptions**, owner, tenant, role names hoặc stack trong lỗi.
4. **Safe message catalog**, localization fallback đã review và frontend không render raw error.
5. **No-store/cache isolation**, kiểm HEAD, GraphQL, gRPC, webhooks, worker và notifications.
6. **Support audit** có quyền riêng, requestId chỉ dùng correlation.
7. **INDETERMINATE fail closed**, không gán nhầm user thiếu role.
8. **Provider unknown outcome** dùng reconciliation và idempotency, không báo failure sai.
9. **Negative tests** dùng invoice thật ngoài tenant và kiểm database/event/payment side effects.
10. **Governance:** review error contract như một bề mặt bảo mật, không chỉ chỉnh copy UX.

## 18. Checklist xây dựng User message an toàn

### 18.1. Phân loại lỗi và quyết định công bố

- [ ] Có phân biệt authentication, authorization, resource absence, conflict, rate limit và dependency outage.
- [ ] Authorization xét principal, action, resource, context **ở server**, không dựa UI.
- [ ] Không có explicit PERMIT thì không thực hiện protected action.
- [ ] Có disclosure policy: khi nào được công bố object tồn tại, khi nào che.
- [ ] 401 dùng đúng cho unauthenticated HTTP request, với challenge phù hợp.
- [ ] 403 cho authenticated caller thiếu action khi resource discovery được phép.
- [ ] 404 cho hidden-existing theo policy với public shape giống nonexistent.
- [ ] 409/412 dùng theo business state/version contract và không tiết lộ object khác tenant.
- [ ] 429 không thay RBAC/ABAC/object authorization.
- [ ] 500/503 sanitized khi hệ thống không đưa ra quyết định đáng tin; fail closed.
- [ ] High-risk async outcome UNKNOWN không được mô tả sai thành success/failure.
- [ ] Không có public code khác nhau làm oracle cho hidden vs nonexistent.

### 18.2. Thông điệp cho người dùng

- [ ] Public messages đến từ catalog được review, không copy exception/PDP reason.
- [ ] Lời giải thích đủ hữu ích nhưng không nêu role graph, policy ID/expressions ngoài quyền.
- [ ] Không nêu tenant/owner/resource/beneficiary/amount mà caller không được xem.
- [ ] Không tiết lộ stack trace, SQL, internal hostname, token, OTP hoặc secret.
- [ ] Khi user có discover permission, thông điệp có thể cụ thể hơn theo action hợp lệ.
- [ ] Hướng dẫn bước tiếp theo là đăng nhập, step-up, refresh hoặc support hợp pháp.
- [ ] Không khuyên “thử ID khác”, “dùng admin” hoặc “gửi OTP/token cho support”.
- [ ] Error code ổn định cho client, message có thể thay theo locale.
- [ ] I18n vi/en và fallback đều giữ nguyên disclosure semantics.
- [ ] Placeholders được kiểm quyền field và escaped trước khi render.
- [ ] UI không render raw server exceptions bằng innerHTML.
- [ ] Accessibility hỗ trợ screen reader, text và focus phù hợp.
- [ ] Status page/notification/email/push không làm lộ hidden object metadata.

### 18.3. API contract và các giao thức

- [ ] REST có status/code/detail nhất quán với privacy policy.
- [ ] Nếu dùng Problem Details, không đưa internal extensions hoặc debug stack vào response.
- [ ] GraphQL errors/extensions được sanitize, field-level authorization bảo vệ partial data.
- [ ] gRPC status/details không lộ resource metadata hoặc policy internals.
- [ ] WebSocket/SSE chỉ stream dữ liệu sau authorization, có policy reauthorization/revocation.
- [ ] Batch check từng item và không xác nhận hidden items qua item codes/count.
- [ ] Export/search/list/count/error reports không chứa hidden resource metadata.
- [ ] Async worker và job-status endpoint kiểm actor/delegation/tenant.
- [ ] CLI và admin tools không mặc định xem được debug chỉ vì chúng là CLI.
- [ ] Gateway, WAF, mesh và proxy-generated errors cũng phải sanitize.
- [ ] HTTP HEAD/OPTIONS/Range/content negotiation không tạo đường existence leak.
- [ ] Headers ETag/Last-Modified/Server-Timing/Location không lộ hidden object.
- [ ] CORS, cache/CDN và 404 negative caching được cấu hình phù hợp.

### 18.4. Audit, support và vận hành

- [ ] Internal reason/audit tách khỏi public message.
- [ ] Audit ghi principal, action, protected resource reference, decision và enforcement outcome.
- [ ] Audit phân biệt DENY, NOT_APPLICABLE, INDETERMINATE và dependency failure.
- [ ] Audit/read access có permission riêng; requestId không tự cấp quyền xem.
- [ ] RequestId opaque và trusted, giới hạn charset/length, không log injection.
- [ ] Logs/metrics/telemetry không chứa raw credentials, OTP hay private payload.
- [ ] PolicyVersion/internal reason chỉ ở kênh được phân quyền.
- [ ] Monitoring có thể phát hiện DENY nhưng protected data/DB mutation vẫn xảy ra.
- [ ] 401/403/404 metrics được aggregate với privacy/cardinality controls.
- [ ] Support hướng dẫn người dùng chỉ chia sẻ requestId và thông tin không nhạy cảm cần thiết.
- [ ] Khi audit là obligation bắt buộc, outage không tự dẫn đến fail-open.
- [ ] Thay đổi error contract có review bảo mật, rollout và test clients/CDN.

### 18.5. Negative tests trước production

- [ ] Test authenticated user cùng tenant thiếu action với object thật.
- [ ] Test user khác tenant dùng **ID thật** của hidden resource.
- [ ] Test hidden-existing và nonexistent có cùng public error contract.
- [ ] So body, code, status, headers, response length/cache và timing theo threat model.
- [ ] Test role/permission leak và raw policy trace trong mọi error paths.
- [ ] Test PIP/PDP timeout, absent policy, stale grants và fail-closed behavior.
- [ ] Test REST/GraphQL/gRPC/WebSocket/SSE/batch/worker/CLI tương ứng.
- [ ] Test frontend locale fallback, untrusted HTML, requestId và analytics telemetry.
- [ ] Test CDN cache isolation, token switch và permission revoke.
- [ ] Test HEAD/ETag/Range, related-resource errors, search/count/export.
- [ ] Test error responses không chứa secrets hoặc tên cluster/SQL/stack.
- [ ] Test DENY không tạo database mutation, audit breach hay external side effect.
- [ ] Test high-risk UNKNOWN outcome không tạo duplicate retry.
- [ ] Test support audit chỉ truy cập được qua actor có grant.
- [ ] Test impersonation chỉ hiển thị user context được phép, không nâng quyền.
- [ ] Test every translation preserves data disclosure policy.

## Ghi nhớ

**Một thông báo lỗi phân quyền an toàn không chỉ “đẹp” hay “dễ hiểu”.** Nó là một phần của ranh giới bảo mật, vì response status, JSON body, headers, timing, cache, GraphQL/gRPC details, notifications và logs đều có thể tiết lộ sự tồn tại của object, tenant, vai trò, quy tắc nội bộ hoặc thông tin nhạy cảm.

Hãy **tách public user message khỏi internal authorization reason**, chỉ trả **mã lỗi và lời hướng dẫn được review** theo quyền công bố của caller; dùng **401 khi chưa xác thực, 403 khi đã xác thực nhưng không có quyền, 404 khi cần che sự tồn tại**, cùng các status khác theo contract. **PDP/PIP lỗi hoặc decision không xác định phải fail closed, không chuyển thành PERMIT.** Cuối cùng, kiểm thử bằng **ID tài nguyên có thật ngoài tenant**, so sánh hidden/missing trên mọi kênh và xác minh **không có protected data hoặc side effect** trước khi coi error handling là an toàn.










