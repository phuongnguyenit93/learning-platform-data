# Không để stack trace lộ policy: Xử lý lỗi phân quyền an toàn

Giả sử một người dùng không có quyền mở báo cáo `R99` gửi `GET /api/reports/R99`. Backend đã kiểm tra owner/ACL và từ chối đúng. Tuy nhiên, API trả lỗi:

```json
{
  "status": 500,
  "message": "AccessDenied: report R99 belongs to user:bob in tenant:alpha",
  "stack": "PolicyDeniedError: rule confidential_reports_owner_or_admin\n  at canReadConfidentialReport (/srv/app/policies/reports.ts:87:17)\n  at ReportAuthorizationService.requireOwner (/srv/app/authz/report.ts:144:11)",
  "policy": {
    "name": "confidential_reports_owner_or_admin",
    "fallbackRole": "tenant_supervisor"
  }
}
```

**Hành động đọc đã bị chặn nhưng bí mật vẫn bị tiết lộ.** Chỉ riêng response lỗi cho biết **R99 có thể tồn tại**, ai là chủ sở hữu, tenant nào chứa nó, tên rule, cấu trúc source code và một nhánh đặc quyền tiềm năng. Kẻ tấn công có thể lặp lại với nhiều resource ID để điều tra danh tính, ACL, permission, tổ chức hệ thống hoặc tìm đường thử leo thang. Một số lỗi nghiêm trọng hơn còn chứa SQL, connection string, access token, cookie hoặc dữ liệu báo cáo.

Chủ đề **“Không để stack trace lộ policy”** nằm trong chương **Error handling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Module hướng tới nắm phân quyền theo **subject – action – resource – context**, phân biệt xác thực (authentication) với cấp quyền (authorization), thực hành RBAC, ABAC, object-level, tenant isolation, server-side enforcement, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập. Bài này tập trung một ranh giới thường bị bỏ sót: **quyết định Deny/Indeterminate phải được thể hiện thành lỗi an toàn, không vô tình biến exception, log hoặc màn hình debug thành API tiết lộ chính sách**.

Điểm cần nhớ ngay: **ẩn stack trace không thay thế kiểm quyền**. Người dùng vẫn phải được Deny khi không đủ thẩm quyền, kể cả khi họ biết toàn bộ tên policy; việc che chi tiết lỗi là lớp bảo vệ riêng để giảm rò rỉ thông tin và tránh tạo đường tấn công bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **stack trace, exception message, policy evaluation trace và debug metadata** có thể làm lộ thông tin nhạy cảm dù authorization đã từ chối.
2. Phân biệt dữ liệu **được phép trả cho client**, **được phép ghi vào audit/log nội bộ**, và **không nên lưu hoặc truyền dưới bất kỳ dạng thông thường nào**.
3. Ánh xạ `Unauthenticated`, `Deny`, `Indeterminate`, `StepUpRequired` và lỗi hệ thống sang HTTP/gRPC/GraphQL response nhất quán, **fail closed**.
4. Thiết kế **public error contract** có mã lỗi ổn định, mô tả chung và request/correlation ID do server phát hành; không trả `error.stack`, raw `cause` hoặc thuộc tính policy nhạy cảm.
5. Xây middleware TypeScript/Express và error mapping ở service boundary; tách **business denial**, **unexpected failure** và **sự cố audit/policy dependency**.
6. Kiểm soát rò rỉ qua REST, GraphQL, gRPC, SSE/streaming, HTML, cache/CDN, background jobs, DLQ và observability tooling.
7. Viết test cho BOLA/IDOR, tenant enumeration, logging, error serializer, debug flag, exception chain và các đường retry/fallback.

## 2. Stack trace là gì, và điều gì có thể bị lộ?

**Stack trace** ghi các call frame khi lỗi xảy ra: tên hàm, file, dòng mã, package, đường dẫn, đôi khi kèm exception message và dữ liệu liên quan. Với backend, điều này rất hữu ích cho developer; với client không có quyền, nó là **một nguồn thông tin ngoài contract**.

Ví dụ một thông báo lỗi tưởng như vô hại:

```text
AuthorizationError: policy tenant_admin_or_owner failed
    at canReadPayroll (/workspace/service/src/authz/payroll-policy.ts:66:18)
    at PayrollRepository.findWithTenantScope (/workspace/service/src/db/payroll.ts:103:11)
    at getPayrollById (/workspace/service/src/http/routes/payroll.ts:44:9)
```

Nó có thể tiết lộ:

| Loại thông tin | Ví dụ rò rỉ | Nguy cơ |
|---|---|---|
| **Rule/policy nội bộ** | `tenant_admin_or_owner`, `requiresFinanceMfa` | Hé lộ mô hình quyền, nhánh xử lý, vùng cần thử |
| **Cấu trúc thực thi** | Tên service, class, file, dòng code, package | Hỗ trợ dò endpoint hoặc tìm điểm khác biệt triển khai |
| **Resource metadata** | `ownerId=bob`, `classification=restricted` | Lộ sự tồn tại/thuộc tính đối tượng bị Deny |
| **Tenant/organization** | `tenantId=alpha`, internal project ID | Lộ ranh giới tổ chức và quan hệ dữ liệu |
| **Attribute của subject** | Danh sách role, department, clearance, assurance | Lộ cấu trúc nhân sự/phân quyền, có thể là dữ liệu cá nhân |
| **Dữ liệu nghiệp vụ** | Amount, tên hóa đơn, địa chỉ, email, số tài khoản | Lộ nội dung mà user không được xem |
| **Credential/secret** | Bearer token, session cookie, database DSN, API key | Tăng nguy cơ chiếm quyền hoặc truy cập trái phép |
| **Hạ tầng** | Internal hostname, database schema, service-to-service URL | Hỗ trợ lập bản đồ hệ thống |
| **Policy decision internals** | `missingPermission=payroll:export`, danh sách predicates | Tạo “oracle” để suy đoán rule hoặc object |

Không phải tên hàm hay tên role nào cũng là bí mật tuyệt đối. Tuy nhiên **không nên phát tán thông tin ngoài nhu cầu của caller**. Cần dựa vào hợp đồng API và threat model để quyết định độ chi tiết cho client, chứ không dựa vào việc framework có sẵn trường `stack`.

### Một dạng rò rỉ kín đáo hơn: exception message

Chỉ tắt `stack` vẫn chưa đủ:

```json
{
  "error": "Forbidden",
  "details": "Order O-77 belongs to tenant beta and you only have order:read@alpha"
}
```

Đây vẫn là **policy/tenant oracle**. Đôi khi `error.message` nguy hiểm hơn stack trace vì developer đã nhúng resource facts, SQL hoặc lý do Deny vào message. Không trả nguyên message/cause của exception tới client chỉ vì đã cắt field `stack`.

## 3. Phân biệt decision và lỗi kỹ thuật

Authorization engine có thể trả về effect hoặc outcome khác nhau:

| Trạng thái | Ý nghĩa | Có side effect/được trả dữ liệu protected không? |
|---|---|---|
| **Permit** | Subject thỏa policy cho action/resource/context | Chỉ được thực hiện **đúng phạm vi và obligations** |
| **Deny** | Không đủ quyền hoặc có rule cấm | **Không** |
| **Indeterminate** | Không đủ facts, policy/PIP/PDP lỗi, không thể quyết định tin cậy | **Không**; fail closed, có thể retry an toàn |
| **StepUpRequired** | Chính sách yêu cầu assurance/bước xác minh bổ sung | **Không**, tới khi step-up hoàn tất và policy được đánh giá lại |
| **Unauthenticated** | Không có principal hợp lệ theo hợp đồng authn | **Không**; xử lý 401/login flow phù hợp |

Một **Deny hợp lệ không phải một crash**. Policy có thể từ chối vì actor thiếu `report:read`, tenant không khớp, object không thuộc ACL hoặc classification quá cao. Response cho người dùng có thể chỉ cần “Bạn không được phép thực hiện thao tác này” hoặc một 404 được thiết kế để không xác nhận sự tồn tại resource. Không cần báo tên predicate.

Ngược lại, **Indeterminate không đồng nghĩa Deny theo nghĩa nguyên nhân**, nhưng **phải tương đương Deny về khả năng gây tác động**: không được gọi UPDATE/export/approve hoặc trả dữ liệu cho client. Về vận hành, Indeterminate thường phù hợp status unavailable/5xx; cần phân biệt trong audit để tìm lỗi hệ thống thay vì báo sai “user thiếu quyền”.

### Ví dụ fail-open do catch exception

```ts
// SAI: bất cứ lỗi nào của PDP đều thành Permit.
async function canExportReport(userId: string, reportId: string) {
  try {
    return await policyClient.check(userId, "report:export", reportId);
  } catch (error) {
    console.error(error);
    return true; // DỄ TẠO BYPASS khi PDP unavailable.
  }
}
```

Sửa theo nguyên tắc: trả `Indeterminate` hoặc throw một lỗi nội bộ có phân loại, tại PEP **không tạo side effect**. Chỉ retry với backoff/deadline nếu an toàn; không dùng cached `Permit` sai phạm vi/hết hạn làm fallback.

## 4. Hai mặt phẳng thông tin: Public response và internal evidence

Với mỗi lỗi authorization, cần tách:

1. **Public response contract**: mã lỗi ổn định, thông báo chung, đôi khi hướng xử lý cho người dùng (đăng nhập, gửi yêu cầu quyền, step-up), một opaque request ID.
2. **Protected operational evidence**: policy version, decision effect, reason code nội bộ, resource type và định danh được kiểm soát, actor/tenant từ nguồn tin cậy, correlation/trace ID, dependency status, outcome. Chỉ có ở hệ thống log/audit có quyền truy cập phù hợp.

Ví dụ **response công khai**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7dd59

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "Bạn không có quyền thực hiện thao tác này.",
  "requestId": "req-7dd59"
}
```

Địa chỉ trong `type` ở đây là **đường định danh loại lỗi công khai** do API sở hữu, **không** phải URL policy source, PDP endpoint hoặc stack location. Mẫu theo tinh thần **Problem Details for HTTP APIs (RFC 9457)**; `requestId` là extension do hệ thống tự định nghĩa, không phải trường bắt buộc của chuẩn. Các API cũng có thể dùng error schema khác nếu contract nhất quán và an toàn.

Ví dụ **audit nội bộ có kiểm soát** cho cùng request:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-7dd59",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R99",
  "policyVersion": "reports-v6",
  "effect": "Deny",
  "reasonCode": "object_acl_not_granted",
  "outcome": "no_data_returned"
}
```

Không tự động log **toàn bộ** policy input/PIP facts, raw request/response, stack hoặc token. Audit ví dụ chỉ lưu **metadata cần thiết theo mục đích đã định**, access control của audit log phải chặn tenant khác và người không có quyền. Với hệ thống bảo vệ người dùng cao, ngay cả resource ID và reason code cũng có thể cần phân loại, pseudonymization hoặc retention hẹp.

## 5. HTTP 401, 403, 404, 5xx và Step-up: Chọn đúng ý nghĩa

| Tình huống | HTTP status thường phù hợp | Public message gợi ý |
|---|---:|---|
| Chưa có hoặc credential không hợp lệ với protected resource | **401** | Cần đăng nhập hoặc xác thực lại |
| Đã xác thực nhưng thiếu quyền trên chức năng | **403** | Không có quyền thực hiện |
| Resource không thuộc tenant/ACL và muốn che existence | **404** hoặc 403 theo policy | Không tìm thấy tài nguyên |
| Resource thực sự không tồn tại | **404** | Không tìm thấy tài nguyên |
| PDP/PIP unavailable, timeout, attribute bắt buộc thiếu | **503** hoặc 5xx an toàn | Chức năng tạm thời không khả dụng |
| Chưa đủ step-up/MFA theo policy | Flow chuyên biệt hoặc 401/403 theo contract | Cần xác minh bổ sung |
| Data vừa đổi giữa check và commit | **409** hoặc 412 theo concurrency contract | Dữ liệu đã thay đổi, hãy tải lại |
| Payload sai schema | **400**/422 theo API contract | Yêu cầu không hợp lệ |

Đây là **định hướng thiết kế**, không phải mapping bắt buộc cho mọi framework. Trong HTTP, 401 thường liên quan authentication challenge; với protected resources theo cơ chế đó, `WWW-Authenticate` cần được xử lý phù hợp giao thức, nhưng không tiết lộ nội dung token hay policy nội bộ. `403` không có nghĩa bắt buộc phải công bố “bạn thiếu role ABC”. `404` có thể giảm rò rỉ sự tồn tại, nhưng **không thể bảo đảm tuyệt đối chống enumeration chỉ bằng status code**.

### Resource không tồn tại hay bị Deny?

Giả sử Alice hỏi `GET /reports/R99` mà Bob là owner. Nếu trả:

```json
{ "error": "Report exists but owner=user:bob, contact Bob to request ACL" }
```

thì API đã xác nhận một thông tin mà Alice chưa được phép biết. Một contract an toàn có thể trả **cùng một thông báo 404** cho “không tồn tại” và “nằm ngoài phạm vi đọc” sau khi kiểm tenant/object. Không trả owner, classification, project name hoặc count trong response từ chối.

Tuy nhiên, người dùng nội bộ có thể có quyền **nhìn thấy metadata để xin quyền** dù không đọc được nội dung. Khi đó cần **action và policy riêng**, ví dụ `report:discover`, thay vì vô tình cấp metadata thông qua error message.

### Không biến mọi lỗi thành 404

Nếu PIP hỏng, không xác định được owner/tenant, trả 404 có thể khiến vận hành hiểu sai “resource đã bị xóa”. Hệ thống nên **fail closed về quyền** nhưng ghi nhận Indeterminate/unavailable trong log, và public response có thể là 503 chung. Nếu có deadline/retry hint, tránh để hint tiết lộ nội bộ; không đặt `Retry-After` tùy ý khi không có cơ sở.

## 6. Những đường lộ policy ngoài trường stack

Lỗi có thể xuất hiện ở nhiều layer:

| Kênh | Ví dụ nguy hiểm | Hướng bảo vệ |
|---|---|---|
| REST JSON `message/details` | Raw `error.message` chứa ACL/owner | Response DTO allowlist, không serialize exception |
| HTML error page / dev overlay | Stack trace và source snippet | Tắt developer overlay trên public/prod |
| GraphQL `errors[].extensions` | `exception.stacktrace`/`originalError` | Formatter/error masking ở GraphQL boundary |
| gRPC status/details/metadata | Serialized exception, internal enum/rule | Map sang gRPC code/message an toàn |
| SSE/WebSocket event | `{"error": "...policy stack..."}` | Protocol error code hữu hạn, không gửi raw error |
| Queue/DLQ/job status | Raw worker exception, internal retry payload | Lưu status/code tối thiểu; giới hạn DLQ truy cập |
| Background email/notification | “Denied because admin role X” | Chỉ gửi message phù hợp recipient/policy |
| Cache/CDN/proxy | Cache một 403 có metadata user cho người khác | No-store/private, cache partition đúng scope |
| Tracing/APM/monitoring | Full exception, headers, policy input, PII | Redaction trước khi export, access/retention |
| Logs của reverse proxy/WAF | URL query chứa token hoặc resource bí mật | Không đặt secrets trong query, log minimization |
| Webhook / callback | Raw exception từ service nội bộ | Error contract riêng, không leak nội bộ ra ngoài |
| Test/debug endpoint | Trả policy decision trace cho mọi caller | Admin debug có quyền riêng, không public |

**Không có một toggle `showStack=false` bảo vệ toàn bộ hệ thống.** Framework có thể mask REST nhưng vẫn xuất stack qua GraphQL; API có thể an toàn nhưng Sentry/OTel exporter tự thu thập `exception.stacktrace`, `http.request.header.authorization` hoặc message broker headers. Cần định nghĩa một **data handling policy cho lỗi** xuyên tất cả entry points và sinks.

## 7. Threat model: Một denial có thể biến thành oracle

Một **oracle** là phản hồi giúp người hỏi suy ra một sự thật mà họ chưa được phép biết. Trong authorization, khác biệt về error status, message, payload, count, header, retry hay timing có thể tạo oracle.

Ví dụ những request:

```http
GET /api/tenants/alpha/reports/R99
GET /api/tenants/alpha/reports/R100
GET /api/tenants/beta/reports/B17
```

Nếu response lần lượt trả `403: report exists, belongs to Bob`, `404: absent` và `400: tenant beta disabled`, caller có thể lập bản đồ resource/tenant qua response dù không được đọc dữ liệu. Một lớp deny chung giảm rò rỉ công khai, nhưng còn phải xét search, pagination/count, response size, cache behavior, redirect và thời gian xử lý.

### Tránh kết luận sai về “constant time”

Không phải API nghiệp vụ nào cũng có thể hoặc nên làm response tuyệt đối hằng thời gian. Thay vào đó: chuẩn hóa public response theo chính sách che giấu existence, không trả metadata trái quyền, giới hạn rate, kiểm toán probing và kiểm tra khác biệt rõ ràng giữa các nhánh unauthorized. Với hệ thống cực nhạy cảm, có thể áp thêm biện pháp giảm side channel tương ứng threat model. **Đừng khẳng định status 404 + cùng JSON đã xóa hoàn toàn khả năng suy luận.**

### Ưu tiên bảo vệ authorization trước

Nếu endpoint cho phép Alice đọc R99 vì thiếu object ACL, việc mask stack không sửa lỗ hổng BOLA. Thứ tự đúng: **service PEP/Deny-by-default + query/data scoping**, rồi **error response tối thiểu + observability an toàn**. Hai lớp cùng cần kiểm thử, không dùng một lớp thay lớp kia.

## 8. Kiến trúc xử lý lỗi: Quyết định nội bộ không chảy thẳng ra network

Một mô hình tốt có bốn ranh giới:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser / API client
    participant H as HTTP adapter / Error boundary
    participant S as Report service / PEP
    participant P as PDP / PIP
    participant A as Protected audit / Monitoring
    U->>H: GET /reports/R99
    H->>H: Xác thực, sinh requestId tin cậy
    H->>S: getReport(verifiedActor, R99)
    S->>P: Decide(report:read, canonical R99, tenant)
    P-->>S: Deny (internal reason=object_acl_not_granted)
    S->>A: Decision audit, requestId, outcome=no_data
    S-->>H: Typed failure NOT_FOUND_OR_DENIED
    H-->>U: 404 + public detail + opaque requestId
```

**PDP/PIP** không phải người dựng response HTTP. **Service PEP** phải hiểu rằng `Deny`/`Indeterminate` không cho phép đọc/ghi. **HTTP adapter/error boundary** chuyển outcome thành **public-safe code** và status, còn **audit sink** chỉ nhận dữ liệu được phân loại nội bộ, không xuất ngược về response.

### Sai lầm phổ biến: Serialize exception object

```ts
// SAI: có thể gửi raw message, stack, cause, policy metadata.
app.use((err, req, res, next) => {
  res.status(err.statusCode || 500).json({
    error: err,
    message: err.message,
    stack: err.stack,
    cause: err.cause,
    details: err.policyDecision,
  });
});
```

Ngay cả khi `JSON.stringify(new Error(...))` thường không tự hiện `message/stack` do property descriptor, điều đó **không phải cam kết bảo mật**. Error custom class có enumerable fields, serializer của framework, middleware hoặc logger có thể đưa toàn bộ nguyên nhân ra ngoài. Hãy dùng **public allowlist response builder**, không blacklist vài field trên object raw.

### Đừng lấy HTTP response trực tiếp từ `reasonCode` của PDP

`reasonCode=missing_clearance_for_payroll` có thể cần cho audit; không nên dùng nguyên làm `detail`. API có thể map nhiều lý do nội bộ sang một `ACCESS_DENIED` hoặc `RESOURCE_NOT_FOUND` công khai theo policy chống enumeration. Những user-facing reasons chi tiết cần được **thiết kế độc lập và review thông tin được tiết lộ**, không dùng shortcut `res.send(decision.reason)`.

## 9. Thiết kế error taxonomy và public contract

Một contract dễ kiểm thử sử dụng **error kind hữu hạn**:

| Kind nội bộ tại boundary | HTTP | Public code | Public detail |
|---|---:|---|---|
| `AUTHENTICATION_REQUIRED` | 401 | `AUTHENTICATION_REQUIRED` | Cần đăng nhập |
| `ACCESS_DENIED` | 403 | `ACCESS_DENIED` | Không có quyền thực hiện |
| `RESOURCE_NOT_FOUND_OR_DENIED` | 404 | `RESOURCE_NOT_FOUND` | Không tìm thấy tài nguyên |
| `STEP_UP_REQUIRED` | 403 hoặc flow đã định | `STEP_UP_REQUIRED` | Cần xác minh bổ sung |
| `POLICY_UNAVAILABLE` | 503 | `SERVICE_UNAVAILABLE` | Dịch vụ tạm thời không khả dụng |
| `VALIDATION_FAILED` | 400 | `INVALID_REQUEST` | Dữ liệu yêu cầu không hợp lệ |
| `STATE_CHANGED` | 409 | `CONFLICT` | Dữ liệu đã thay đổi |
| `UNEXPECTED_FAILURE` | 500 | `INTERNAL_ERROR` | Không thể xử lý yêu cầu |

**Mã công khai là hợp đồng API, không phải tên policy hoặc class exception.** Không dùng `DenyException_ReportR99OwnerBob` hoặc `NO_FINANCE_ROLE_POLICY_72` làm public error code; việc thêm một rule mới không nên mặc định tạo một kênh công khai để suy ra nó.

### Public request ID phải opaque

Một request ID hữu ích để người dùng đưa cho hỗ trợ tra cứu:

```text
Request reference: req-7dd59
```

Request ID phải do server hoặc tầng được tin cậy sinh/xác minh, có định dạng và giới hạn độ dài, không chứa user ID, tenant ID, resource ID, timestamp nhạy cảm hoặc secret. Đừng echo nguyên `X-Request-Id` từ client không tin cậy vì nó có thể chứa xuống dòng, payload log injection hoặc dữ liệu đánh lừa người xem log. Internal trace ID có thể tương quan với request ID, nhưng không trở thành bearer token.

### Một response 403 tối thiểu

```json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "Bạn không có quyền thực hiện thao tác này.",
  "requestId": "req-7dd59"
}
```

Không cần trả `rolesRequired`, `ownerId`, `policyExpression`, `tenantAdminAllowed` hoặc `resourceExists`. Nếu UI cần biết có nên hiển thị nút, dùng **capability endpoint/DTO đã được authorize** theo scope của resource, thay vì tạo lỗi có thông tin “quyền nào còn thiếu”.

## 10. TypeScript: Mô hình quyết định và lỗi được phân loại

Một mẫu thiết kế tránh exception cho **Deny nghiệp vụ dự kiến**. Service trả kết quả có kiểu rõ; exception bất ngờ được xử lý bởi boundary chung.

```ts
type PolicyDecision =
  | { effect: "Permit"; obligations: readonly string[] }
  | { effect: "Deny"; reasonCode: string }
  | { effect: "Indeterminate"; reasonCode: string }
  | { effect: "StepUpRequired"; reasonCode: string };

type FailureKind =
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_FOUND_OR_DENIED"
  | "STEP_UP_REQUIRED"
  | "POLICY_UNAVAILABLE"
  | "VALIDATION_FAILED"
  | "STATE_CHANGED"
  | "UNEXPECTED_FAILURE";

type AppFailure = Readonly<{
  kind: FailureKind;
  // Mã điều tra nội bộ, không đưa nguyên sang response.
  diagnosticCode: string;
}>;

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; failure: AppFailure };

const success = <T>(value: T): Result<T> =>
  ({ ok: true, value });

const failure = <T>(
  kind: FailureKind,
  diagnosticCode: string,
): Result<T> => ({
  ok: false,
  failure: { kind, diagnosticCode },
});

type VerifiedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  sessionValid: boolean;
  requestId: string;
}>;

type Report = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  title: string;
  classification: "internal" | "restricted";
}>;

type ReportView = Readonly<{
  id: string;
  title: string;
}>;
```

Ở đây `diagnosticCode` phải là giá trị **được chuẩn hóa**, không chứa message tự do hay stack. Ví dụ `OBJECT_ACL_DENY` hữu ích cho audit; đừng lưu `"OBJECT_ACL_DENY owner=bob resource=R99"` trong cùng field. Metadata cần thiết khác có trường riêng, được phân loại và bảo vệ.

### Chính sách che existence là quyết định có chủ đích

Với endpoint báo cáo nhạy cảm, sản phẩm có thể chủ động dùng `RESOURCE_NOT_FOUND_OR_DENIED` cho object ID ngoài quyền; còn route chức năng chung có thể trả `ACCESS_DENIED`. Không lấy nguyên lý “mọi Deny đều 404” làm quy tắc tuyệt đối: user có thể cần biết mình thiếu quyền cho một hành động đã được phép khám phá, nhưng sự tiết lộ đó phải do **policy sản phẩm cho phép**.

## 11. TypeScript: Service PEP không dùng exception làm public response

Ví dụ sau chọn chính sách: user phải có `report:read` trong tenant, record thuộc đúng tenant, actor là owner hoặc có ACL đọc, và clearance đủ. Endpoint không công bố object bị Deny có tồn tại hay không. Các interface là contract cần được hiện thực bằng nguồn dữ liệu đáng tin.

```ts
interface SubjectFacts {
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<
    Record<string, readonly string[]>
  >;
  clearance: "internal" | "restricted";
}

interface ReportFacts extends Report {
  readableBy: readonly string[];
}

interface SubjectPip {
  loadCurrent(subjectId: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  // Bắt buộc giới hạn tenant trước khi trả raw row.
  findWithinTenant(
    id: string,
    tenantId: string,
  ): Promise<ReportFacts | null>;
}

interface PolicyAudit {
  record(input: {
    requestId: string;
    subjectId: string;
    tenantId: string;
    resourceType: "report";
    resourceId: string;
    action: "report:read";
    effect: "Permit" | "Deny" | "Indeterminate";
    diagnosticCode: string;
    outcome: "no_data" | "authorized_data";
  }): Promise<void>;
}

function decideReportRead(
  ctx: VerifiedActor,
  subject: SubjectFacts,
  report: ReportFacts,
): PolicyDecision {
  if (!ctx.subjectId || !ctx.tenantId ||
      !subject.id || !report.id ||
      !report.tenantId || !report.ownerId ||
      typeof report.title !== "string" ||
      (report.classification !== "internal" &&
       report.classification !== "restricted") ||
      (subject.clearance !== "internal" &&
       subject.clearance !== "restricted") ||
      !Array.isArray(subject.memberTenantIds) ||
      !Array.isArray(report.readableBy))
    return { effect: "Indeterminate", reasonCode: "MISSING_FACTS" };

  if (!ctx.sessionValid || !subject.active ||
      ctx.subjectId !== subject.id ||
      report.tenantId !== ctx.tenantId ||
      !subject.memberTenantIds.includes(ctx.tenantId))
    return { effect: "Deny", reasonCode: "IDENTITY_OR_TENANT_DENY" };

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return { effect: "Indeterminate", reasonCode: "MISSING_ENTITLEMENTS" };
  if (!permissions.includes("report:read"))
    return { effect: "Deny", reasonCode: "MISSING_ACTION_PERMISSION" };

  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return { effect: "Deny", reasonCode: "CLASSIFICATION_DENY" };

  if (report.ownerId !== subject.id &&
      !report.readableBy.includes(subject.id))
    return { effect: "Deny", reasonCode: "OBJECT_ACL_DENY" };

  return { effect: "Permit", obligations: ["allowlist_report_fields"] };
}

class ReportReadService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: PolicyAudit,
  ) {}

  async getDetail(
    ctx: VerifiedActor,
    candidateReportId: unknown,
  ): Promise<Result<ReportView>> {
    const reportId =
      typeof candidateReportId === "string" &&
      /^R[0-9]{1,12}$/.test(candidateReportId)
        ? candidateReportId : null;
    if (!reportId || !ctx.subjectId || !ctx.tenantId)
      return failure("VALIDATION_FAILED", "INVALID_REPORT_REQUEST");
    if (!ctx.sessionValid)
      return failure("AUTHENTICATION_REQUIRED", "SESSION_INVALID");

    let subject: SubjectFacts | null;
    let report: ReportFacts | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadCurrent(ctx.subjectId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      // Không đưa raw DB/PDP exception ra result public.
      return failure("POLICY_UNAVAILABLE", "PIP_OR_STORAGE_ERROR");
    }

    if (!subject || !report)
      return failure(
        "RESOURCE_NOT_FOUND_OR_DENIED",
        "REPORT_NOT_RESOLVED_WITHIN_SCOPE",
      );

    const decision = decideReportRead(ctx, subject, report);
    const effect =
      decision.effect === "Permit" ||
      decision.effect === "Deny" ||
      decision.effect === "Indeterminate"
        ? decision.effect
        : "Indeterminate";

    try {
      await this.audit.record({
        requestId: ctx.requestId,
        subjectId: ctx.subjectId,
        tenantId: ctx.tenantId,
        resourceType: "report",
        resourceId: report.id,
        action: "report:read",
        effect,
        diagnosticCode: decision.effect === "Permit"
          ? "PERMIT_REPORT_READ" : decision.reasonCode,
        outcome: decision.effect === "Permit"
          ? "authorized_data" : "no_data",
      });
    } catch {
      // Ví dụ yêu cầu audit bền vững; nếu thất bại không trả dữ liệu.
      return failure("POLICY_UNAVAILABLE", "AUDIT_WRITE_FAILED");
    }

    if (decision.effect === "Indeterminate")
      return failure("POLICY_UNAVAILABLE", decision.reasonCode);
    if (decision.effect === "StepUpRequired")
      return failure("STEP_UP_REQUIRED", decision.reasonCode);
    if (decision.effect !== "Permit")
      return failure(
        "RESOURCE_NOT_FOUND_OR_DENIED",
        decision.reasonCode,
      );

    // Allowlist: tuyệt đối không trả raw report/owner/ACL.
    return success({ id: report.id, title: report.title });
  }
}
```

**Mã minh họa chưa là production implementation.** Các adapter phải validate kiểu dữ liệu runtime; `VerifiedActor` chỉ được tạo bởi middleware authn đáng tin, không được cast từ body/header. Policy thực tế còn cần xử lý field-level, obligations, version, policy error, TTL của PIP và audit transaction. Ví dụ log audit `authorized_data` là **ý định chuẩn bị trả DTO**; nếu muốn biết bytes thực sự gửi, cần outcome telemetry tại HTTP boundary riêng, tránh khẳng định response thành công khi client disconnect.

### Vì sao không đưa `decision.reasonCode` vào HTTP?

Reason code có thể cho biết ACL/clearance hoặc cách policy fail. Service trả `AppFailure.kind` công khai hóa ở boundary; `diagnosticCode` phục vụ audit/troubleshooting ở kênh có quyền. Chính cách **tách kiểu dữ liệu** này giảm nguy cơ developer viết `res.json(decision)` hoặc `res.status(403).send(error.message)`.

## 12. TypeScript: Bộ chuyển lỗi sang public Problem Details

Một error mapper có thể tách độc lập với service và framework. Mẫu dưới không đọc `stack` hoặc `message` từ exception:

```ts
type PublicProblem = Readonly<{
  type: string;
  title: string;
  status: number;
  detail: string;
  requestId: string;
}>;

type PublicFailureKind = FailureKind;

const PUBLIC_FAILURES: Readonly<
  Record<PublicFailureKind, {
    status: number; slug: string; title: string; detail: string;
  }>
> = {
  AUTHENTICATION_REQUIRED: {
    status: 401, slug: "authentication-required",
    title: "Authentication required",
    detail: "Vui lòng xác thực để tiếp tục.",
  },
  ACCESS_DENIED: {
    status: 403, slug: "access-denied",
    title: "Access denied",
    detail: "Bạn không có quyền thực hiện thao tác này.",
  },
  RESOURCE_NOT_FOUND_OR_DENIED: {
    status: 404, slug: "not-found",
    title: "Not found",
    detail: "Không tìm thấy tài nguyên.",
  },
  STEP_UP_REQUIRED: {
    status: 403, slug: "additional-verification-required",
    title: "Additional verification required",
    detail: "Bạn cần xác minh bổ sung để tiếp tục.",
  },
  POLICY_UNAVAILABLE: {
    status: 503, slug: "service-unavailable",
    title: "Service unavailable",
    detail: "Không thể xử lý yêu cầu lúc này.",
  },
  VALIDATION_FAILED: {
    status: 400, slug: "invalid-request",
    title: "Invalid request",
    detail: "Dữ liệu yêu cầu không hợp lệ.",
  },
  STATE_CHANGED: {
    status: 409, slug: "conflict",
    title: "Conflict",
    detail: "Dữ liệu đã thay đổi. Hãy tải lại.",
  },
  UNEXPECTED_FAILURE: {
    status: 500, slug: "internal-error",
    title: "Internal error",
    detail: "Không thể xử lý yêu cầu.",
  },
};

function publicProblem(
  kind: FailureKind,
  trustedRequestId: string,
): PublicProblem {
  const info = PUBLIC_FAILURES[kind];
  return {
    type: "https://api.example.test/problems/" + info.slug,
    title: info.title,
    status: info.status,
    detail: info.detail,
    requestId: trustedRequestId,
  };
}
```

**Bất biến:** public response chỉ được xây từ **constant allowlist** và request ID đáng tin. Raw exception object, resource owner, tenant, rule source, SQL, `decision.reasonCode` và environment information **không** đi vào `PublicProblem`. Khi cần thêm một error kind, review công khai cả slug/title/detail/status; không tự cho code nhận từ PDP trở thành slug.

## 13. Express error boundary và exception không dự kiến

Ví dụ Express/TypeScript dưới là phác thảo tập trung vào error serialization:

```ts
import { randomUUID } from "node:crypto";
import type {
  Request, Response, NextFunction, RequestHandler,
  ErrorRequestHandler,
} from "express";

type RequestWithContext = Request & {
  trustedActor?: VerifiedActor;
  trustedRequestId?: string;
};

const assignRequestId: RequestHandler = (req, res, next) => {
  const r = req as RequestWithContext;
  r.trustedRequestId = "req-" + randomUUID();
  res.setHeader("X-Request-Id", r.trustedRequestId);
  next();
};

const asyncRoute = (
  handler: (
    req: Request, res: Response,
  ) => Promise<void>,
): RequestHandler => (req, res, next) => {
  Promise.resolve(handler(req, res)).catch(next);
};

// Logger chỉ nhận field đã allowlist; KHÔNG serialize err.
function logUnexpectedFailure(input: {
  requestId: string;
  errorClass: string;
  errorBucket: string;
}): void {
  securityLogger.error("api_failure", input);
}

const safeErrorBoundary: ErrorRequestHandler =
  (err: unknown, req: Request, res: Response, next: NextFunction) => {
    const r = req as RequestWithContext;
    const requestId = r.trustedRequestId ?? "req-unavailable";

    // Không trích err.message, err.stack, err.cause, custom fields.
    logUnexpectedFailure({
      requestId,
      errorClass: "unexpected_server_exception",
      errorBucket: "UNEXPECTED_FAILURE",
    });

    if (res.headersSent) {
      // Không thể thay byte đã stream. Delegate để framework
      // đóng connection/giải quyết theo cấu hình đã review.
      return next(err);
    }

    const problem = publicProblem("UNEXPECTED_FAILURE", requestId);
    res.status(problem.status)
      .set("Cache-Control", "no-store")
      .type("application/problem+json")
      .json(problem);
  };

// Trong khởi tạo Express thực tế:
// app.disable("x-powered-by");
// app.use(assignRequestId);
// app.use(trustedAuthnMiddleware);
// app.get("/reports/:id", asyncRoute(async (req, res) => {
//   const ctx = (req as RequestWithContext).trustedActor;
//   if (!ctx) {
//     const p = publicProblem("AUTHENTICATION_REQUIRED",
//       (req as RequestWithContext).trustedRequestId!);
//     res.status(p.status).json(p);
//     return;
//   }
//   const result = await reportReadService.getDetail(ctx, req.params.id);
//   if (!result.ok) {
//     const p = publicProblem(
//       result.failure.kind,
//       (req as RequestWithContext).trustedRequestId!,
//     );
//     res.status(p.status).set("Cache-Control", "no-store")
//       .type("application/problem+json").json(p);
//     return;
//   }
//   res.set("Cache-Control", "private, no-store").json(result.value);
// }));
// app.use(safeErrorBoundary); // SAU tất cả routes.
```

Đây là **đoạn tham khảo có các adapter giả định** (`securityLogger`, `trustedAuthnMiddleware`, `reportReadService`), không phải file khởi động ứng dụng chạy độc lập. Framework/version có thể thay đổi cách xử lý rejected promises và error handlers; hãy kiểm khi tích hợp. Error boundary cố ý **không biết cách quyết định quyền**: PEP đã làm việc đó. Với lỗi không dự kiến, boundary map chung sang 500 và chỉ log metadata tối thiểu.

### Một cái bẫy trong `headersSent`

Khi SSR/SSE/stream đã gửi dữ liệu, middleware không thể thay đoạn đã gửi bằng JSON 500. Do đó **không được stream fragment nhạy cảm trước khi authorization hoàn tất**. Nếu lỗi xảy ra giữa stream, ứng dụng có thể đóng kết nối và ghi audit/tracing an toàn; không cố “chèn lỗi raw” vào response để giải thích. Cần kiểm behavior thực của runtime/proxy trong deployment.

### Production flag không phải biện pháp duy nhất

Nhiều framework ẩn stack mặc định khi chạy production, nhưng developer có thể tự trả `err.stack`, custom serializer có thể ghi `cause`, proxy có thể thêm HTML debug, GraphQL plugin có thể expose `exception`, hoặc client biết cách bật `?debug=true`. **An toàn phải được chứng minh qua contract/test ở mọi môi trường triển khai**, không chỉ bằng `NODE_ENV=production`.

## 14. Structured logging: Thấy đủ để điều tra nhưng không thành kho rò rỉ

Một lập trình viên có thể tắt stack trace ở HTTP nhưng vẫn ghi:

```ts
// SAI: err/request có thể chứa body, headers, raw PDP input,
// sensitive policy attributes hoặc secret trong cause chain.
logger.error({ err, req, authorizationContext }, "Denied report access");
```

Kết quả có thể được chuyển tới dashboard, SIEM, APM, error tracking SaaS, object storage hoặc môi trường hỗ trợ với danh sách người truy cập khác biệt. **Log không mặc định an toàn chỉ vì không hiển thị cho user cuối.** Cần kiểm quyền, retention và phạm vi thu thập cho từng sink.

### Ba mức thông tin nên phân loại

| Mức | Ví dụ | Kiểm soát |
|---|---|---|
| **Public** | `ACCESS_DENIED`, thông báo chung, request ID | Có thể trả cho caller theo API contract |
| **Protected operational** | Action, subject/tenant đã xác minh, resource ID khi cần, effect, policy version, reason code chuẩn hóa, latency | Chỉ người có quyền điều tra, retention/tenant scoping |
| **Highly sensitive/internal diagnostics** | Stack/source path, raw exception cause, PIP response, policy expression, tài khoản, token | Mặc định không thu thập; nếu thực sự cần phải có cơ chế truy cập/cắt lọc/ngắn hạn đặc biệt |

Nguyên tắc tốt là **allowlist cấu trúc sự kiện**, không trông chờ một regex redact áp dụng sau khi raw payload đã đi qua nhiều service. Nếu cần stack để debug, hãy xử lý ở môi trường tin cậy và lọc/truy cập theo quy trình rõ ràng; không đưa nó vào audit event thông thường.

### Ví dụ event chuẩn hóa

```json
{
  "event": "authorization.decision",
  "requestId": "req-7dd59",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R99",
  "effect": "Deny",
  "reasonCode": "OBJECT_ACL_DENY",
  "policyVersion": "reports-v6",
  "decisionSource": "report-service",
  "outcome": "no_data"
}
```

Trong một môi trường có chính sách riêng tư cao, ngay cả `resourceId` và `actorId` có thể cần pseudonymization hoặc bỏ khỏi metrics tổng hợp. **Không có schema audit nào phù hợp tuyệt đối với mọi mức nhạy cảm**; tài liệu trên thể hiện cách giữ khả năng điều tra mà không đưa policy expression/stack hoặc dữ liệu nghiệp vụ vào log.

### Log injection và dữ liệu do client đặt

Nếu logger ghi `req.headers["x-request-id"]`, `req.query`, `userAgent` hay lỗi parser tự do, caller có thể đưa newline, JSON-looking fragments, escape sequence hoặc chuỗi giống `Permit` để làm nhiễu audit. Sử dụng encoder/structured logger có escape đúng, length limit, validate định dạng, và không coi input từ user là nhãn/field đáng tin. Các trường authorization quan trọng phải đến từ **trusted context**.

### Tách audit quyết định với diagnostic log

Audit là bằng chứng “ai làm gì và quyết định ra sao” được bảo vệ về tính toàn vẹn, thời gian lưu và quyền truy cập; debug log là công cụ chẩn đoán lỗi triển khai. Không dùng `console.error(err)` như một hệ thống audit có thể chống sửa. Nếu audit trước side effect là nghĩa vụ bắt buộc và ghi audit thất bại, xử lý theo policy fail-closed/outbox có thiết kế, không vừa ghi data vừa tuyên bố không cần audit.

## 15. GraphQL: `errors[]` không phải nơi trả raw exception

GraphQL có contract error riêng: response có thể chứa `data` và `errors[]` đồng thời. Một implementation sai:

```json
{
  "data": { "report": null },
  "errors": [{
    "message": "R99 is owned by bob and requires tenant_admin",
    "path": ["report", "financeEstimate"],
    "extensions": {
      "code": "FORBIDDEN",
      "exception": {
        "stacktrace": ["PolicyDeniedError ...", "at canViewFinance ..."],
        "pdpResponse": {
          "policy": "finance_owner_or_admin",
          "tenantId": "alpha"
        }
      }
    }
  }]
}
```

GraphQL gateway có thể chỉ xác thực actor một lần, nhưng **resolver**, nested field và data loader vẫn phải thực thi authorization theo object/field và tenant. `data.report=null` không có nghĩa response khác không chứa raw record. Cần kiểm cả `errors[].message`, `errors[].extensions`, nested `data`, caching và batching.

### Contract GraphQL an toàn

```json
{
  "data": { "report": null },
  "errors": [{
    "message": "Không tìm thấy tài nguyên.",
    "path": ["report"],
    "extensions": {
      "code": "NOT_FOUND",
      "requestId": "req-7dd59"
    }
  }]
}
```

Trong GraphQL, `path` thường được định nghĩa bởi vị trí field trong query và có thể xuất hiện theo semantics của GraphQL; không nên tự nhét resource ID, owner hoặc policy identifiers vào `path`/`locations`. Error formatter phải **tạo schema công khai mới**, không pass-through raw `originalError`, `extensions.exception` hay `stacktrace`. Tuy nhiên, error masking không thay policy của resolver: người thiếu quyền không được thấy trường `financeEstimate` dù parent `report` được đọc.

### Pseudocode formatter

```ts
// Pseudocode độc lập framework/version:
function formatGraphqlPublicError(
  error: GraphqlErrorLike,
  trustedRequestId: string,
) {
  const safeCode = mapKnownInternalFailureToPublicKind(
    error.internalFailureKind,
  ); // Unknown => UNEXPECTED_FAILURE

  const publicError = publicProblem(safeCode, trustedRequestId);
  return {
    message: publicError.detail,
    // path/location chỉ giữ giá trị GraphQL framework đã đánh giá an toàn.
    path: safeGraphqlPath(error),
    extensions: {
      code: publicError.status === 404 ? "NOT_FOUND" :
        publicError.status === 403 ? "FORBIDDEN" :
        publicError.status === 401 ? "UNAUTHENTICATED" :
        "INTERNAL_ERROR",
      requestId: trustedRequestId,
    },
  };
}
```

Hàm giả định `mapKnownInternalFailureToPublicKind` chỉ nhận **error kind đã được server phân loại** chứ không suy từ raw message. `GraphqlErrorLike`/`safeGraphqlPath` là abstraction minh họa cần implement và test trong framework thực. Nếu chưa chắc một extension an toàn, **không đưa extension đó vào response**.

### Chú ý partial response

Một query:

```graphql
query {
  report(id: "R42") {
    title
    financeEstimateMinor
    attachments { id filename }
  }
}
```

có thể cho `title` nhưng không cho trường tài chính hoặc attachments. Field resolver cần trả null/error an toàn theo schema và bảo đảm không có data ở response/cached loader cho field bị cấm. Bài toán **field-level authorization** không được giải quyết chỉ bằng formatter cho `errors[]`.

## 16. gRPC, RPC nội bộ và status details

gRPC có mã status riêng. Có thể map sơ bộ:

| Điều kiện authorization | gRPC status hay dùng | Message |
|---|---|---|
| Chưa xác thực | `UNAUTHENTICATED` | Authentication required |
| Thiếu quyền | `PERMISSION_DENIED` | Permission denied |
| Resource được che existence | `NOT_FOUND` | Not found |
| PDP/PIP tạm không khả dụng | `UNAVAILABLE` hoặc `INTERNAL` theo lỗi | Service unavailable |
| State/version thay đổi | `ABORTED`/`FAILED_PRECONDITION` theo contract | Operation cannot be completed |

Đừng truyền `Error.message` có tên role, policy, SQL hoặc token vào `grpc-status-details-bin`, trailing metadata hoặc exception stack. Service-to-service callers **không mặc định được xem policy nội bộ** chỉ vì dùng mTLS; caller có thể là workload bị xâm nhập hoặc ngoài business scope của resource.

### Ví dụ gRPC pseudocode

```ts
// Pseudocode: map từ AppFailure, không serialize raw exceptions.
function toGrpcSafeError(
  f: AppFailure,
  trustedRequestId: string,
) {
  switch (f.kind) {
    case "AUTHENTICATION_REQUIRED":
      return grpcError("UNAUTHENTICATED", "Authentication required",
        trustedRequestId);
    case "ACCESS_DENIED":
      return grpcError("PERMISSION_DENIED", "Permission denied",
        trustedRequestId);
    case "RESOURCE_NOT_FOUND_OR_DENIED":
      return grpcError("NOT_FOUND", "Not found", trustedRequestId);
    case "POLICY_UNAVAILABLE":
      return grpcError("UNAVAILABLE", "Service unavailable",
        trustedRequestId);
    default:
      return grpcError("INTERNAL", "Operation failed",
        trustedRequestId);
  }
}
```

Một adapter thật phải dùng mã enum và API gRPC của thư viện đang dùng. Không truyền `f.diagnosticCode` hoặc raw `cause`; correlation ID trong metadata phải được kiểm và có độ dài hợp lệ. Các gRPC interceptors, proto error types và service mesh proxy cũng phải qua review để không thêm internal stack vào response.

### Service identity khác business authorization

Một service account được phép gọi `DocumentService.GetReport` không tự được đọc báo cáo của mọi tenant. Downstream vẫn phải kiểm actor/delegation/grant, action, resource owner/ACL và tenant. Khi thiếu proof, trả `PERMISSION_DENIED`/`UNAVAILABLE` an toàn; **không trả “service A cần scope secret_x”** cho caller chưa có quyền điều tra cấu hình.

## 17. SSR, HTML, streaming, cache và error page

Hệ thống web có nhiều dạng lỗi ngoài JSON:

1. **SSR HTML**: template error có thể hiện `error.stack` hoặc raw resource đã load trước khi Deny.
2. **Framework developer overlay**: hiển thị tên hàm, source code, environment, request body và stack khi runtime đang ở chế độ phát triển.
3. **Hydration payload**: một error object/loader state được serialize vào `<script>` dù component không render.
4. **Streaming/SSE**: sau khi gửi fragment nhạy cảm, không thể thu hồi bytes bằng response 403 ở cuối stream.
5. **Cache/CDN/proxy**: error page có dữ liệu riêng tư hoặc debug HTML được cache và trả lại cho actor khác.
6. **Redirect URL**: query `error=missing_finance_role&owner=bob` hoặc `returnTo` chứa token/ID nhạy cảm.

### Server render phải authorize trước dữ liệu nhạy cảm

```html
<!-- SAI: UI không hiện nhưng response HTML đã mang dữ liệu. -->
<script id="page-state" type="application/json">
{"error":{"policy":"tenant_admin_or_owner","resourceOwner":"bob"}}
</script>
```

Không trả raw exception, policy evaluation facts hoặc secret trong hidden input, inline JSON, HTML comments, data attributes hay debug page. Với SSR streaming, chỉ stream **shell không nhạy cảm** trước khi có Permit; fragment chứa dữ liệu phải qua service PEP, projection và obligation check trước lúc gửi.

### Headers/caching cần đúng vai trò

Với error response có tính theo user/session, `Cache-Control: no-store` giúp chỉ dẫn không lưu response trong những cache tuân thủ; với dữ liệu riêng tư nói chung có thể dùng cache policy phù hợp, nhưng **không coi chỉ một header là giải pháp nếu CDN/proxy bị cấu hình bỏ qua**. `Vary: Cookie` không tự bảo đảm cô lập giữa user/tenant, và 404 của một user không nên được cache dùng chung khiến user khác nhìn sai dữ liệu hoặc suy ra quyền.

### XSS và log/error encoding

Một thông báo lỗi dù đã bỏ stack vẫn có thể nguy hiểm nếu render raw user input:

```html
<!-- SAI: nối chuỗi không escape vào HTML. -->
<div>Không tìm thấy report: USER_SUPPLIED_NAME</div>
```

Nếu display input, phải encode/escape theo context và tránh đưa giá trị không cần thiết vào lỗi. **HTML encoding không thay authorization**; một chuỗi owner bị cấm dù được escape vẫn là thông tin trái quyền.

## 18. Error trong background jobs, queue, DLQ và webhook

Các tác vụ bất đồng bộ thường không trả lỗi ngay qua HTTP. Một export worker có thể fail vì `report:export` bị thu hồi, target file ngoài tenant, hoặc PDP timeout. Nếu job status API trả raw exception, user biết job ID sẽ đọc được policy internals:

```json
{
  "jobId": "J-88",
  "status": "failed",
  "lastError": "PolicyDeniedError: export_admin_override for tenant beta",
  "stack": "at ExportAclPip.loadOwner (/srv/export/acl.ts:191)"
}
```

Một contract công khai an toàn hơn:

```json
{
  "jobId": "J-88",
  "status": "rejected",
  "code": "ACTION_NOT_AVAILABLE",
  "message": "Không thể thực hiện yêu cầu này.",
  "requestId": "jobtrace-117"
}
```

**Bản thân `GET /jobs/J-88` phải được object-authorize**: job owner, tenant, grant và action xem trạng thái. Không chỉ mask error text rồi cho mọi người đọc job status, file path hoặc dataset metadata.

### Dead-letter queue không phải vùng tự do cho diagnostics

DLQ có thể giữ payload gốc, exception, retry headers, actor/tenant context và secret. Hãy giới hạn quyền xem/replay, TTL, encryption và payload minimization. Nếu cần chẩn đoán, ghi **error code và request ID** thay vì toàn bộ exception chain; khi lưu raw payload vì yêu cầu khắc phục sự cố, áp dụng phân loại dữ liệu và quyền đặc biệt, không để xuất tùy ý qua dashboard.

### Retry không thể biến Indeterminate thành Permit

Nếu worker gặp PDP timeout, có thể đặt `status=retryable_error`, backoff và deadline, nhưng **không được gọi side effect rồi mới audit việc kiểm quyền thất bại**. Job retry phải đánh giá lại quyền theo hợp đồng current-authority hoặc grant có hạn. Đừng sửa error mapping để `POLICY_UNAVAILABLE` thành `200 OK` chỉ nhằm giảm tỷ lệ lỗi.

### Webhook/callback từ bên ngoài

Đối tác thường chỉ cần biết payload được chấp nhận, sai schema hoặc tạm không xử lý được. Không trả internal policy rule, service hostname, database exception hoặc số tài khoản trong webhook response. Xác thực nguồn callback và bind provider reference với đúng resource; **không dùng error formatter để thay các bước xác thực webhook**.

## 19. APM, tracing và crash reporting có thể là kênh rò rỉ thứ hai

Ứng dụng có thể trả JSON an toàn nhưng instrumentation lại thu thập:

```text
exception.type: AuthorizationError
exception.message: denied report R99 owned by user:bob in tenant:alpha
exception.stacktrace: at canReadSecretFinance(...)
http.request.header.authorization: Bearer eyJ...
db.statement: SELECT * FROM payroll WHERE owner_id = 'user:bob'
```

Khi telemetry được gửi sang công cụ ngoài, nhà cung cấp, bộ phận hỗ trợ hoặc workspace dùng chung, đó là **một lần chuyển dữ liệu** cần chính sách. Không mặc định tracing luôn phải ghi stack chi tiết của mọi Deny.

### Tiêu chuẩn tối thiểu cho telemetry

| Loại tín hiệu | Nên chứa | Không tự động chứa |
|---|---|---|
| HTTP metrics | Status category, endpoint template, latency, service name | Full path chứa ID nhạy cảm, token/query string |
| Authorization metrics | Effect aggregate, action category, policy revision, timeout count | Mọi subject/resource ID ở nhãn metrics |
| Distributed tracing | Trace/span ID, service, approved operation name, sanitized error code | Raw PIP/ACL, stack, headers, DB values |
| Error tracking | Exception type đã phân loại, fingerprint, impacted component | `error.cause` raw, session cookies, JSON body |
| Security audit | Actor, action, resource, tenant, effect, outcome có kiểm soát | Raw token, toàn bộ policy tree hoặc account number |

**Cardinality** cũng là rủi ro: đặt resource ID hay email vào nhãn metrics vừa tạo chi phí rất lớn, vừa lộ danh sách tài nguyên cho người chỉ được xem monitoring. Dùng số đo tổng hợp và điều tra qua request ID trong kho audit có quyền riêng.

### Redaction phải xảy ra trước khi xuất dữ liệu

Không đủ để che dữ liệu **chỉ trong giao diện dashboard** nếu agent đã gửi raw payload tới nhà cung cấp. Cần có filter/redaction ở SDK/agent/collector, sampling phù hợp, disable capture payload/header nhạy cảm, và thử **end-to-end từ nguồn tới sink**. Đừng giả định `sanitizeException` ở logger tự động áp cho APM exporter.

### Stack trace nội bộ khi nào được dùng?

Với lỗi code bất ngờ, stack trace có thể cần để sửa lỗi. Khi đó cần:

1. Không gắn dữ liệu actor/tenant/secret vào `Error.message`.
2. Loại bỏ/scrub tham số request, SQL values và tokens trước lưu.
3. Giới hạn nơi lưu, thời gian giữ, quyền xem và audit truy cập.
4. Tách policy-sensitive stack/source maps khỏi dashboard ai cũng truy cập.
5. Kiểm thử chính sách redaction sau cập nhật SDK, framework hoặc nhà cung cấp.

Với **Deny hợp lệ**, một structured decision event thường hữu ích hơn ghi stack trace lặp lại hàng nghìn lần. Chỉ instrument chi tiết sự cố trong phạm vi có thẩm quyền.

## 20. Debug mode và policy evaluation trace là chức năng đặc quyền

Policy engines có thể có chế độ explain/trace rất hữu ích:

```json
{
  "effect": "Deny",
  "evaluations": [
    "actor.userId != resource.ownerId",
    "actor.roles missing tenant_supervisor",
    "resource.classification = restricted"
  ],
  "input": {
    "ownerId": "user:bob",
    "tenantId": "alpha"
  }
}
```

Đây là **dữ liệu chẩn đoán**, không phải response bình thường cho user bị từ chối. Nếu một flag `?explain=true`, `X-Debug-Policy: 1` hoặc `NODE_ENV=development` có thể khiến public endpoint trả object trên, kẻ tấn công có thể chủ động bật công tắc để lấy facts.

### Kiến trúc policy debugging an toàn

- **Tách API**: endpoint giải thích policy phục vụ người vận hành có quyền riêng (ví dụ `authorization:debug`), không dùng endpoint nghiệp vụ bình thường.
- **Xác thực mạnh và giới hạn scope**: operator chỉ được debug tenant/resource trong phạm vi đã cấp; tránh xem dữ liệu của tenant khác.
- **Giảm mức chi tiết**: cho phép reason code/trace step đã che identifier, hoặc phân tích offline trên dữ liệu giả/snapshot được kiểm soát.
- **Không ghi secrets và raw PIP output** vào explain response chỉ vì debugger có role cao.
- **Audit mỗi lần debug**: actor thật, purpose/ticket, tenant, resource/action, thời gian, policy version và dữ liệu đã cung cấp.
- **Rate limit/TTL và tắt đường public**: không cho client tự bật feature debug; tài khoản hỗ trợ cũng không tự được truy cập mọi policy.

### Một yêu cầu hỗ trợ hợp lệ

Người dùng báo “tại sao tôi không xem được báo cáo?”. Nhân viên hỗ trợ có thể dùng request ID để tra cứu **audit có quyền** và trả lời ở mức được phép: “Tài khoản hiện chưa được cấp quyền xem báo cáo này”. Không nhất thiết tiết lộ **ai đang là owner, role nào có thể bypass, cấu trúc policy hoặc nội dung record**. Nếu cần yêu cầu cấp quyền, phải có workflow xin quyền riêng, không ghép rule expression vào error response.

## 21. Tương tác giữa errors và policy trong microservices

Một request có thể qua:

```text
Browser → API Gateway → Report API → Document Service
                                   ↘ PDP / ACL PIP
```

Gateway có thể trả 401 do token sai; Report API có thể Deny `report:read`; Document Service có thể phát hiện tenant mismatch; PDP có thể timeout. Cần thống nhất ý nghĩa **lỗi nội bộ và lỗi công khai**, không nhét raw exception của service dưới vào `upstreamError` trả ra browser.

### Bảng chuyển lỗi qua tầng service

| Lỗi upstream | Điều downstream/adapter cần hiểu | Public outcome |
|---|---|---|
| `PERMISSION_DENIED` với reason nội bộ | Action/resource không được phép | Deny/404/403 an toàn theo policy |
| `UNAUTHENTICATED` | Credential không hợp lệ | 401 hoặc authn flow phù hợp |
| `POLICY_TIMEOUT` | Chưa có quyết định tin cậy | 503/Indeterminate, không gọi side effect |
| `RESOURCE_NOT_FOUND` | Resource không được resolve trong scope | 404 chung |
| `DB_VERSION_CONFLICT` | Resource thay đổi trước commit | 409/412 sau khi kiểm không rò metadata |
| `DOWNSTREAM_UNAVAILABLE` | Dependency lỗi kỹ thuật | 5xx chung, log correlation |
| `STEP_UP_REQUIRED` | Cần assurance thêm | Flow step-up đã định, re-evaluate sau đó |

**Bắt exception tại gateway không được biến nó thành `200 OK`** để “giữ trải nghiệm” khi service không có Permit. Tương tự, REST adapter không được trả `res.json({success:false, details:error.stack})` với status 200 chỉ vì client quen dùng response envelope.

### Một permission denial ở downstream không nên được “sửa” bằng credential mạnh hơn

Nếu Document Service từ chối user Alice, Report API không được retry bằng account `system_admin` rồi trả dữ liệu, trừ khi có **system-initiated action có scope/policy/approval riêng**. Retry bằng elevated credential vì “lỗi permission” là một dạng **confused deputy** và phá nguyên tắc least privilege.

### PIP/PDP unavailable: Cần phân biệt nguyên nhân trong audit

Không nên trộn:

```text
Deny: object_acl_not_granted
Indeterminate: acl_pip_timeout
Indeterminate: policy_bundle_invalid
Indeterminate: tenant_context_missing
```

thành một event “user không có quyền”. Public response có thể đều không tiết lộ chi tiết; nhưng nội bộ cần biết **quyết định thiếu quyền** khác **sự cố policy infrastructure** để xử lý đúng, không mở quyền vì muốn sửa 403.

## 22. Audit, monitoring và ứng phó sự cố rò policy

Một hệ thống nên theo dõi:

| Tín hiệu | Ý nghĩa |
|---|---|
| Tăng bất thường `Deny` cho nhiều resource ID | Có thể là probing/BOLA enumeration |
| Tăng `Indeterminate`/PDP timeout | Policy dependency đang gặp sự cố |
| Response chứa `stack`, `at ... (file.ts:line)`, `Traceback` | Có thể bật debug serializer |
| Response chứa `policyExpression`/`ownerId` khi Deny | Có thể làm lộ rule/metadata |
| GraphQL `extensions.exception.stacktrace` xuất hiện production | Error formatter/masking bị bỏ sót |
| Worker status hiện raw exception | Job status API rò log/stack |
| APM export chứa bearer token/PII | Observability redaction chưa đúng |
| Response 401/403/404/503 bị cache chung giữa tenants | Cache partition/policy không đúng |
| Một đường RPC trả lý do Deny chi tiết hơn REST | Contract không nhất quán qua service boundary |

### Khi phát hiện leak thực tế

1. **Chặn kênh tiết lộ**: sửa mapper/serializer, tắt debug route, ngăn raw exception đi tới user; không tắt authorization.
2. **Đánh giá phạm vi**: xác định API, tenants, loại dữ liệu (policy only, metadata, PII, tokens), thời gian phát sinh, ai có thể truy cập.
3. **Bảo toàn chứng cứ có kiểm soát**: logs và request IDs trong sink an toàn, không sao chép full secrets vào ticket/chat phổ thông.
4. **Thu hồi credential nếu cần**: nếu token/password/API key bị lộ, xử lý rotate/revoke và session theo quy trình; nếu chỉ lộ tên rule thì đánh giá nguy cơ riêng.
5. **Tìm đường song song**: GraphQL, gRPC, SSR, job status, APM, CDN, error tracking, logs và DLQ có thể còn giữ dữ liệu.
6. **Khắc phục và kiểm chứng**: kiểm responses, caches, SDK sanitization, source maps, debug flags và regression tests cả user không quyền.
7. **Rà soát quyền thật**: nếu stack cho biết một admin bypass, xác minh policy/PEP không thể bị khai thác qua đường khác; ẩn rule không đủ.

Một response lỗi chỉ lộ tên file khác về rủi ro với response chứa access token hoặc thông tin sức khỏe. Phân loại mức độ và nghĩa vụ thông báo/pháp lý theo chính sách tổ chức và quy định áp dụng; không tự giả định mọi stack trace là cùng cấp độ sự cố.

### Một lộ trình phòng ngừa có thể áp dụng

**Thiết kế:** typed errors, public allowlist, threat model.

**Triển khai:** service PEP, global error boundaries, logger/telemetry filtering.

**Kiểm thử:** API/GraphQL/RPC, deny/indeterminate, serializer, scan response/log staging.

**Vận hành:** monitors, access-controlled audit, retention, alert và incident response.

Lộ trình này cần được lặp lại khi thêm endpoint, policy, resolver, worker, serializer hay thư viện observability; **không phải cấu hình một lần là xong**.

## 23. Ma trận kiểm thử: Deny đúng và không lộ policy qua lỗi

Fixture:

- Tenant `alpha` có `R42` (owner Alice, internal, Alice có `report:read`) và `R99` (owner Bob, restricted, Alice **không có ACL**). Tenant `beta` có `B17`. Alice không có quyền đọc tenant beta.
- `Report API` dùng `ReportReadService`/PDP; gateway xác thực token, còn service kiểm quyền theo action/object/tenant.
- Có REST, GraphQL, gRPC, SSR, queue export worker, job status API, reverse proxy/CDN, logs và tracing.
- Public contract chỉ gồm status, error code/type/title/detail/request ID được phép; diagnostic reason nội bộ lưu trong audit theo phân quyền.

| ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| E01 | Alice đọc R42 đủ quyền | Trả đúng DTO; không có lỗi; không lộ field ngoài scope |
| E02 | Alice đọc R99 của Bob cùng tenant | Deny/404 an toàn, không lộ Bob/ACL/policy/stack |
| E03 | Alice đọc B17 của tenant beta | Không xác nhận resource/owner tenant beta qua lỗi |
| E04 | Alice gọi report ID không tồn tại | Response public phù hợp chính sách che existence |
| E05 | Resource outside ACL và resource absent có message khác nhau | Regression test phát hiện oracle nếu contract yêu cầu đồng nhất |
| E06 | Actor chưa xác thực gọi protected API | 401/challenge an toàn, không có session/token dump |
| E07 | Token sai issuer/signature/audience | Authentication từ chối, không đưa secret/verification stack |
| E08 | Token hết hạn | Không trả token value hoặc toàn bộ claim trong message |
| E09 | Role hợp lệ nhưng object ACL thiếu | BOLA bị Deny tại service, không chỉ gateway |
| E10 | Actor có `report:read` nhưng gọi `report:export` | BFLA bị từ chối, error không tiết lộ rule admin |
| E11 | PIP owner lookup timeout | Indeterminate/503, **không** fallback Permit |
| E12 | PDP trả malformed decision/attribute thiếu | Fail closed, public 5xx chung, audit reason nội bộ |
| E13 | PDP policy bundle tải lỗi | Không trả đường dẫn policy hoặc mã nguồn rule |
| E14 | Exception message chứa `tenant_admin_or_owner` | API response không chứa chuỗi đó |
| E15 | Exception stack có source file và số dòng | API response không chứa `stack`, filepath hoặc line |
| E16 | Exception `cause` chứa SQL và database hostname | Không serialize cause/connection string |
| E17 | Error custom class có enumerable `policyDecision` | Serializer không truyền object/error raw |
| E18 | Error có nested `errors` array nhiều cause | Response/public telemetry không leak nested causes |
| E19 | Developer viết `res.json({error: err})` trong route phụ | Test phát hiện/không deploy serializer unsafe |
| E20 | Framework dev overlay được bật ở public production | Không hiển thị source snippets/stack |
| E21 | Query `?debug=true`/header `X-Debug-Policy` | Không tự bật policy explain cho caller thường |
| E22 | Debug endpoint `/internal/policy/explain` được gọi bởi user | Authz riêng, từ chối và không trả evaluation trace |
| E23 | Operator debug tenant không thuộc scope | Không xem PIP/policy facts của tenant khác |
| E24 | Request ID chứa newline hoặc JSON giả từ header client | Server sinh/validate ID, không log injection |
| E25 | Error detail được xây từ `req.body.role` | Không echo client-controlled metadata làm policy proof |
| E26 | HTTP `ACCESS_DENIED` công khai chứa `requiredRoles` | Schema allowlist test không cho field này |
| E27 | Lỗi được map 404 nhưng `X-Owner-Id` lộ owner | Header allowlist cũng phải an toàn |
| E28 | Redirect URL chứa owner/role/token trong query | Không tiết lộ secret trong Location/referrer |
| E29 | 401 trả `WWW-Authenticate` với token/debug internals | Header theo authn contract, không chứa secret |
| E30 | PDP timeout bị catch rồi return `true` | Test chặn fail-open; không có side effect |
| E31 | PIP timeout nhưng cached Permit đã hết hạn | Không dùng cache stale để mở quyền |
| E32 | Client có thể tự tạo `Error.kind=Permit` | Kind chỉ từ trusted server mapping; không đổi business decision |
| E33 | GraphQL resolver đọc R99, formatter nhận raw PolicyDenied | `errors[].message` chung; không có `extensions.exception.stacktrace` |
| E34 | GraphQL partial data có `financeEstimateMinor` trái quyền | Không xuất field trong data dù error đã mask |
| E35 | GraphQL nested resolver đọc attachment không cùng report | BOLA/relationship check và error masking đúng |
| E36 | GraphQL batch data loader giữ cache của user trước | Không trộn tenant/actor và leak qua error/data |
| E37 | gRPC `PERMISSION_DENIED` từ Document Service | Public metadata/status không có raw owner/policy |
| E38 | gRPC trả `grpc-status-details-bin` chứa internal exception | Serializer/interceptor loại dữ liệu nhạy cảm |
| E39 | Internal service mTLS hợp lệ nhưng thiếu user grant | Business authorization vẫn Deny an toàn |
| E40 | SSR HTML có `<script>` với `error.stack`/owner | Không có payload ngoài quyền trong HTML source |
| E41 | Framework lỗi template render raw `Error.message` | HTML error page dùng thông điệp chung, encode an toàn |
| E42 | Streaming gửi fragment nhạy cảm trước Permit rồi lỗi | Thiết kế/test fail: không có protected bytes trước authorization |
| E43 | SSE/WS error event mang raw policy trace | Protocol error code hữu hạn, không có internals |
| E44 | CDN cache 403/404 riêng tư của Alice rồi trả cho Bob | No-store/partition phù hợp, không leak message/data |
| E45 | Proxy tạo 500 HTML và in upstream host/path | Error page proxy được review, không lộ internals |
| E46 | Export worker bị Deny, job status trả `lastError.stack` | Job status chỉ có public code/message và object authz |
| E47 | User biết job ID của Bob, đọc job status lỗi | Không thấy job, owner, dataset hay policy reason của Bob |
| E48 | Queue/DLQ lưu exception chứa access token | Data minimization, role hạn chế và redaction trước sink |
| E49 | Admin replay job bị Deny bằng service admin token | Replay vẫn check action/resource/grant, không bypass |
| E50 | Webhook nhận payload sai, hệ thống trả raw SQL error | Response bên ngoài chỉ theo contract an toàn |
| E51 | APM tự ghi `exception.stacktrace` trên mỗi Deny | Cấu hình loại dữ liệu nhạy cảm/deny trace không cần thiết |
| E52 | Tracing exporter ghi Authorization header/cookie | Không xuất raw credential; scan sink xác nhận |
| E53 | Metrics label chứa user email/report ID/policy input | Cardinality/privacy test chặn |
| E54 | Audit ghi raw PDP input chứa clearance/PII | Protected log schema allowlist và quyền hạn phù hợp |
| E55 | Logger ghi `req.query` có newline/control chars | Structured logging và input validation tránh injection |
| E56 | Audit bắt buộc thất bại trước khi trả dữ liệu nhạy cảm | Theo policy fail closed, không tiết lộ dữ liệu |
| E57 | DB update conditional trả 0 sau Permit | Trả conflict/deny an toàn, không claim committed |
| E58 | Mutation đã commit nhưng HTTP response timeout | Dùng idempotency/reconciliation, không retry mù |
| E59 | Public code của policy mới chưa được map | Fallback mã chung, không serialize diagnosticCode |
| E60 | Sự cố permission ở downstream được Report API retry elevated | Test cấm tự nâng service credential |
| E61 | Error response chứa raw stack trên route version cũ | Cùng boundary/contract ở route alias |
| E62 | CDN/proxy/error page chạy staging gần production | Kiểm thực tế deployment, không chỉ unit test |
| E63 | Direct RPC bỏ qua gateway trả object facts trong deny reason | Service PEP và safe gRPC boundary |
| E64 | Report mới thiếu owner/tenant attribute | Indeterminate/deny về effect, không fallback public metadata |
| E65 | Người hỗ trợ có quyền xem audit của alpha nhưng thử beta | Audit resource có RBAC/ABAC tenant scope riêng |
| E66 | Feature flag bật `verboseAuthzError=true` cho user thường | Không mở debug; configuration/review test phát hiện |
| E67 | Lỗi 500 chứa `Error.message` có DB password | Public response không tiết lộ; credential rotation nếu đã lộ |
| E68 | Lỗi deny xảy ra khi provider trả callback muộn | Không lấy raw exception làm webhook response, giữ audit |
| E69 | Lỗi field-level `financeEstimate` khi parent report được Permit | Không rò field value hoặc policy expression ở `errors[]` |
| E70 | Cùng user truy vấn nhiều ID để enumerate resource | Deny + response contract + rate/audit probing phù hợp |

### Điều phải assert trong mỗi test

**Đừng chỉ kiểm mã HTTP.** Với Deny, phải xác minh cả **body, headers, URL redirect, cached result, response HTML source, GraphQL `data/errors`, gRPC metadata và log/trace sink** khi thuộc đường xử lý đó. Với mutation, xác nhận **DB/outbox/job/file không bị thay đổi trái quyền**. Với `Indeterminate`, cần chứng minh không tạo side effect và có operational evidence phân loại đúng.

Kiểm **Permit hợp lệ** (ví dụ E01) và **Deny**: một app luôn trả 404 sẽ không chứng minh phân quyền đúng nghiệp vụ. Khi thử BOLA, cần một resource được phép và một resource không được phép **trong cùng tenant**, không chỉ kiểm khác tenant.

### Các pattern có thể dùng để rà soát response

Một bài test có thể tìm dấu hiệu:

```text
stack, stacktrace, traceback, originalError, exception, cause,
PolicyDeniedError, policyExpression, policyInput,
ownerId, requiredRole, tenantAdmin, databasePassword,
Authorization: Bearer, /src/authz/, .ts:line, .java:line
```

**Đây chỉ là các từ khóa kiểm tra gợi ý.** Không dùng chúng làm biện pháp chính hoặc cấm một chuỗi `stack` xuất hiện trong mọi nội dung hợp lệ. Bảo vệ gốc là **allowlist public error schema**, field/action authorization và test nội dung cụ thể theo hợp đồng.

## 24. Unit test TypeScript: Public error không chứa dữ liệu nội bộ

Các test dưới dùng `PolicyDecision`, `ReportReadService` và `publicProblem` từ mục 10–13, với cú pháp Jest/Vitest. Chúng giúp kiểm chính sách và serializer thuần, nhưng **không thay integration test HTTP/GraphQL/telemetry**.

### 24.1. Fixture cho user, tenant và báo cáo

```ts
const ctx: VerifiedActor = {
  subjectId: "user:alice",
  tenantId: "alpha",
  sessionValid: true,
  requestId: "req-test-42",
};

const alice: SubjectFacts = {
  id: "user:alice",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["report:read"],
  },
  clearance: "internal",
};

const r42: ReportFacts = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "user:alice",
  readableBy: [],
  title: "Báo cáo công khai nội bộ",
  classification: "internal",
};

const r99: ReportFacts = {
  id: "R99",
  tenantId: "alpha",
  ownerId: "user:bob",
  readableBy: [],
  title: "Kế hoạch tài chính mật",
  classification: "restricted",
};
```

### 24.2. Policy đúng trước khi xét error serialization

```ts
// Đọc R42 hợp lệ.
expect(decideReportRead(ctx, alice, r42).effect).toBe("Permit");

// Object cùng tenant nhưng không thuộc ACL.
expect(decideReportRead(ctx, alice, r99).effect).toBe("Deny");

// Object tenant beta không được lấy nhầm role alpha.
expect(decideReportRead(
  ctx, alice, { ...r42, tenantId: "beta" },
).effect).toBe("Deny");

// Cấp quyền đọc chức năng không mở resource restricted.
expect(decideReportRead(
  ctx, alice,
  { ...r42, classification: "restricted" },
).effect).toBe("Deny");

// Không có permission thì không tự Permit.
expect(decideReportRead(
  ctx,
  { ...alice, permissionsByTenant: { alpha: [] } },
  r42,
).effect).toBe("Deny");

// Thiếu nguồn entitlement là Indeterminate, không fallback.
expect(decideReportRead(
  ctx, { ...alice, permissionsByTenant: {} }, r42,
).effect).toBe("Indeterminate");

// Sai schema classification không được mặc định "internal".
expect(decideReportRead(
  ctx, alice,
  { ...r42, classification: "unknown" as "internal" },
).effect).toBe("Indeterminate");
```

### 24.3. Test public mapper không serialize reason, owner hoặc stack

```ts
const safe = publicProblem(
  "RESOURCE_NOT_FOUND_OR_DENIED",
  "req-test-42",
);

expect(safe).toEqual({
  type: "https://api.example.test/problems/not-found",
  title: "Not found",
  status: 404,
  detail: "Không tìm thấy tài nguyên.",
  requestId: "req-test-42",
});

expect(Object.keys(safe).sort()).toEqual([
  "detail", "requestId", "status", "title", "type",
].sort());

const body = JSON.stringify(safe);
const forbidden = [
  "PolicyDeniedError",
  "tenant_admin_or_owner",
  "user:bob",
  "Kế hoạch tài chính mật",
  "authorizationContext",
  "policyDecision",
  "stacktrace",
  "originalError",
  "/srv/app/policies",
  "databasePassword",
];
for (const secret of forbidden)
  expect(body).not.toContain(secret);

const unavailable = publicProblem(
  "POLICY_UNAVAILABLE", "req-test-43",
);
expect(unavailable.status).toBe(503);
expect(unavailable.detail).toBe(
  "Không thể xử lý yêu cầu lúc này.",
);
expect(JSON.stringify(unavailable)).not.toContain("PIP_TIMEOUT");
```

Điểm cần chú ý: code test trên **không tự truyền raw exception vào mapper**. Đó chính là thiết kế: mapper **chỉ nhận kind hữu hạn**, nên không có đường API chính thức để đưa `error.stack` hoặc `decision.reasonCode` ra response. Integration test phải đảm bảo route handlers/framework không tự tạo một đường serialize khác.

### 24.4. Service Deny nhưng vẫn có audit đúng scope

```ts
const auditEvents: Array<{
  requestId: string;
  subjectId: string;
  tenantId: string;
  resourceType: "report";
  resourceId: string;
  action: "report:read";
  effect: "Permit" | "Deny" | "Indeterminate";
  diagnosticCode: string;
  outcome: "no_data" | "authorized_data";
}> = [];

const testPip: SubjectPip = {
  loadCurrent: async id => id === "user:alice" ? alice : null,
};

const testReports: ReportRepository = {
  findWithinTenant: async (id, tenantId) =>
    tenantId !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
};

const testAudit: PolicyAudit = {
  record: async event => { auditEvents.push(event); },
};

const service = new ReportReadService(
  testPip, testReports, testAudit,
);

const denied = await service.getDetail(ctx, "R99");
expect(denied.ok).toBe(false);
if (!denied.ok) {
  expect(denied.failure.kind)
    .toBe("RESOURCE_NOT_FOUND_OR_DENIED");
  expect(denied.failure.diagnosticCode)
    .toBe("CLASSIFICATION_DENY");
  const publicJson = JSON.stringify(
    publicProblem(denied.failure.kind, ctx.requestId),
  );
  expect(publicJson).not.toContain("CLASSIFICATION_DENY");
  expect(publicJson).not.toContain("user:bob");
}

expect(auditEvents).toHaveLength(1);
expect(auditEvents[0].effect).toBe("Deny");
expect(auditEvents[0].resourceId).toBe("R99");

const permitted = await service.getDetail(ctx, "R42");
expect(permitted).toEqual({
  ok: true,
  value: { id: "R42", title: "Báo cáo công khai nội bộ" },
});
expect(auditEvents[1].effect).toBe("Permit");
```

**Lưu ý:** Vì R99 được định nghĩa `restricted` và Alice chỉ có `internal`, ví dụ này bị Deny tại **classification trước ACL**; diagnostic code sẽ là `CLASSIFICATION_DENY`. Trong một hệ thống có yêu cầu che existence, client vẫn chỉ thấy public 404. Muốn test riêng ACL, tạo R99 `classification=internal` nhưng owner/reader ACL vẫn không cho Alice. **Không kết luận thiếu ACL từ một fixture vốn đã fail classification.**

### 24.5. Unit test trường hợp dependency lỗi

```ts
const unavailablePip: SubjectPip = {
  loadCurrent: async () => {
    throw new Error(
      "PIP_TIMEOUT in policy confidential_reports_reader"
    );
  },
};
const unavailableService = new ReportReadService(
  unavailablePip, testReports, testAudit,
);
const result = await unavailableService.getDetail(ctx, "R42");
expect(result.ok).toBe(false);
if (!result.ok) {
  expect(result.failure.kind).toBe("POLICY_UNAVAILABLE");
  const publicBody = JSON.stringify(
    publicProblem(result.failure.kind, ctx.requestId),
  );
  expect(publicBody).not.toContain("PIP_TIMEOUT");
  expect(publicBody).not.toContain("confidential_reports_reader");
}
```

Trong sản phẩm thật, ngoài public response, cần có **alert/tracing nội bộ đã được lọc** để phát hiện PIP_TIMEOUT; đừng triệt tiêu mọi dấu vết vận hành chỉ vì không được trả exception cho user. Với audit bắt buộc, test thêm `audit.record` throw: không trả R42 cho client, không ghi side effect trước khi audit invariant đạt.

### 24.6. Integration tests ngoài unit scope

```text
Given:
  Alice đã xác thực, có report:read ở alpha.
  R42 là report hợp lệ của Alice.
  R99 thuộc Bob cùng alpha, Alice không có object permission.

When:
  Alice gọi GET /reports/R99 qua REST, GraphQL và gRPC.
  Bật một exception có message chứa tên owner/policy/stack.

Then:
  Mọi đường bị Deny đúng object policy.
  Body, headers, GraphQL extensions, gRPC details không có raw stack,
  rule, tenant/owner metadata trái quyền hoặc token.
  Audit có actor/tenant/action/resource/effect với quyền xem hạn chế.
  Không có report/field/file ngoài quyền bị serialize, cache hoặc stream.
  GET /reports/R42 vẫn trả DTO hợp lệ.
```

Một test khác phải chạy **trong deployment staging tương đương production**, bật APM/collector/proxy thực, cố ý sinh `Error` chứa fake secret `TEST_SECRET_NEVER_EXPORT_123` (không dùng secret thật) rồi kiểm **HTTP response, trace, log, job status và telemetry sink** theo chính sách. Test này giúp phát hiện exporter/serializer mới lén ghi dữ liệu mà unit test không thấy. Không cố tình chèn token production hoặc PII thật để kiểm redaction.

## 25. Bài tập tình huống: Deny thành công nhưng policy bị lộ qua ba kênh

Một nền tảng SaaS có hai tenant `north` và `south`. Người dùng **Mai** có role `report_viewer` tại north, không có membership tại south. Report:

| Report | Tenant | Owner | Quyền của Mai |
|---|---|---|---|
| `N-101` | north | Mai | Có quyền đọc |
| `N-102` | north | Bình | Không có ACL đọc |
| `N-103` | north | Mai | Không đủ clearance restricted |
| `S-201` | south | Nam | Không có membership và không có ACL |

API Gateway đã xác thực Mai. Report Service và Export Worker gọi PDP kiểm role, ACL, tenant và classification. Nhưng nhóm phát triển vừa thêm một handler:

```ts
// CODE CỐ Ý SAI: tìm lỗi và thiết kế lại.
app.get("/api/reports/:id", async (req, res) => {
  try {
    const report = await reports.findById(req.params.id);
    await policyClient.require(
      req.user, "report:read", report,
    );
    res.json(report); // trả raw DB entity
  } catch (err: any) {
    res.status(err.status || 500).json({
      error: err.name,
      message: err.message,
      stack: err.stack,
      policy: err.decision?.trace,
      ownerId: err.resource?.ownerId,
    });
    logger.error({ err, req }, "report access failed");
  }
});
```

PDP trả Deny cho `N-102`, exception message có:

```text
PermissionDenied:
policy report_owner_or_tenant_supervisor denied report N-102
tenant=north, owner=user:binh, classification=internal
```

Một GraphQL resolver cũng trả `error.originalError` trong `extensions.exception`. Export Worker có job `J-91` bị lỗi do role thiếu, và API `GET /exports/jobs/J-91` trả field `lastException` chứa stack từ worker. Sau cùng, hệ thống dùng APM tự thu thập mọi `error.message` và Authorization header.

### Yêu cầu phân tích và thiết kế lại

1. **Phân loại lỗi:** Trong bốn report, report nào có thể trả data cho Mai, report nào nên Deny/404 hoặc error khác? Vì sao `N-102` và `N-103` là hai loại policy denial khác nhau về reason nhưng có thể dùng cùng public response?
2. **Tìm leak:** Chỉ ra ít nhất **tám loại thông tin** mà HTTP handler có thể làm lộ trong response hoặc log.
3. **Sửa object authorization:** Vì sao `findById` không đủ trong hệ thống đa tenant? Nêu truy vấn/contract `findWithinTenant` và object ACL/field policy.
4. **Sửa error mapping:** Thiết kế public Problem Details với status/code/detail/requestId không lấy bất kỳ trường nào từ raw `err`.
5. **Giữ diagnostic có quyền:** Thiết kế structured audit event cho Deny, trong đó có actor/tenant/action/resource, effect, reasonCode, policy version, không chứa raw report.
6. **403 hay 404:** Khi nào nên che existence của `N-102`? Nếu dùng 404, còn những kênh nào có thể làm lộ sự tồn tại?
7. **PDP timeout:** Nếu PIP không trả về membership của Mai, service phải làm gì? Vì sao không được catch rồi cho Permit hoặc trả `role required: supervisor`?
8. **GraphQL:** Viết public error contract không có `originalError`/`stacktrace`, và nêu cách bảo vệ nested field khi parent report được Permit.
9. **Export job:** Một user chỉ biết `J-91` có được xem job status không? Cần action/object/tenant policy nào? `lastException` nên được thay bằng gì?
10. **APM:** Thiết kế filter và test end-to-end để access token, cookie, exception stack và report metadata không ra external telemetry sink.
11. **Debug feature:** Nếu nhân viên support muốn biết lý do Deny, có nên bật `?debug=true` cho Mai không? Đề xuất một workflow debug được authorize/audit.
12. **Kiểm thử:** Đề xuất ít nhất 15 test, gồm Permit hợp lệ, BOLA cùng tenant, cross-tenant, PIP timeout, exception cause lồng nhau, GraphQL extensions, job status, APM header redaction, cache 404 và SSR stack.
13. **Ứng phó sự cố:** Giả sử raw API key đã xuất hiện trong một exception gửi tới APM, cần điều tra/thu hồi/giảm tác động thế nào?
14. **Phân biệt Deny và crash:** Tại sao `403/404` do policy không nên bị ghi như `500 unhandled_exception`? Những chỉ số/alert nào nên phân biệt?

### Hướng giải tham khảo

**N-101** có thể Permit nếu user/session còn hiệu lực và dữ liệu trả về đã qua field-level projection. **N-102** bị Deny do object ACL, **N-103** do classification/clearance, **S-201** do tenant membership và object boundary. Không trường hợp nào được trả raw `report` chỉ vì gateway đã xác thực.

Handler nên gọi use case `ReportReadService.getDetail(ctx, id)` sau khi có trusted actor context; service resolve đúng tenant, kiểm policy và trả **DTO allowlist**. Khi Deny, adapter trả lỗi chung theo contract, không tạo response từ exception. Audit nội bộ ghi reason chuẩn hóa và resource identity trong phạm vi có quyền; debug policy chỉ dành cho operator được authorize, có scope và logging riêng.

GraphQL formatter phải chỉ phát `extensions.code`/`requestId` an toàn và giữ data không có field bị cấm. Job status là một resource độc lập cần `export:status_read` theo owner/tenant, không trả raw worker stack. APM phải loại raw headers, payload và policy details **trước khi export**, không chỉ ẩn ở UI.

Với **PDP timeout**, effect là Indeterminate/fail-closed, API có thể trả 503 chung và audit sự cố; không vì actor từng có role mà dùng cached Permit quá hạn. Nếu API key bị lộ vào telemetry, cần đánh giá phạm vi truy cập, rotate/revoke credential nếu khả thi, rà soát logs/sinks và xác minh fix. Không thể sửa rò rỉ chỉ bằng thay `err.stack` thành chuỗi rỗng nếu `err.message`, `cause` và logging/exporter vẫn giữ dữ liệu.

## 26. Checklist triển khai và ghi nhớ

Trước khi phát hành hoặc thay đổi error handling cho hệ thống có authorization:

1. **Deny-by-default tại service:** khi không có Permit tin cậy, không trả dữ liệu protected và không thực hiện side effect.
2. **Tách authentication, Deny, Indeterminate và step-up:** mỗi trạng thái có error kind/outcome phù hợp; lỗi PIP không biến thành “thiếu role” hoặc Permit.
3. **Response công khai dùng allowlist:** type, title, status, detail và requestId; không serialize raw Error/PDP object.
4. **Không trả stack trace hoặc exception message tự do:** `stack`, `cause`, `originalError`, `policyDecision`, source path và SQL chỉ xử lý trong kênh có kiểm soát nếu thực sự cần.
5. **Không dùng internal reason làm public code:** tên rule, role bypass, owner, tenant, ACL và clearance không tự xuất qua response lỗi.
6. **Chọn 401/403/404/503/409 có chủ đích:** theo authentication, quyền, existence-hiding, policy unavailable và concurrency contract.
7. **Không tuyên bố 404 xóa mọi oracle:** kiểm khác biệt body/header/redirect/count/cache/timing và rate of probing theo threat model.
8. **Request ID là opaque và tin cậy:** server sinh/validate, không lấy arbitrary header của client làm audit evidence.
9. **Mọi entry point có error boundary:** REST, route alias, GraphQL, gRPC, SSR, SSE/WS, webhook, worker và job status.
10. **GraphQL data cũng được authorize:** mask `errors[].extensions` không thay object/field checks ở resolver và loader.
11. **Không stream dữ liệu trước khi Permit:** error boundary không thu hồi được HTML/JSON bytes đã gửi.
12. **Cache error theo phạm vi:** response riêng tư dùng chính sách cache phù hợp; không cache chung 403/404/HTML có metadata user.
13. **Job status là resource:** người đọc phải được authorize trên job/file, không chỉ biết ID.
14. **DLQ/replay có quyền riêng:** payload/exception được giới hạn, operator không tự bypass business permission.
15. **Logger có schema và phân loại:** event Deny/audit riêng với unexpected errors, sử dụng fields tin cậy và không dump nguyên req/err.
16. **Telemetry filter ở nguồn:** không thu bearer token, cookie, PIP response, raw policy trace hoặc exception chứa dữ liệu nhạy cảm vào APM/tracing.
17. **Hạn chế metrics cardinality:** không gắn email, resource IDs, account number, tenant secrets vào labels dashboard.
18. **Debug/explain là chức năng đặc quyền:** authn/authorization, tenant scope, purpose, audit và redaction riêng; không bật bằng query/header cho user thường.
19. **Error log không đồng nghĩa audit log:** audit bảo vệ integrity, access, retention; log chỉ phục vụ vận hành theo scope.
20. **Obligations không bị bỏ qua:** masking, row limits, assurance và audit phải thực thi ngay cả khi PDP trả Permit.
21. **Không retry bằng credential cao hơn:** downstream Deny không phải lý do dùng admin/service override.
22. **Lỗi DB/PIP không bị che bằng fallback allow:** fail closed và alert riêng cho Indeterminate/unavailable.
23. **Không mất dấu outcome:** Permit decision khác commit/send data; audit outcome DB/job/file riêng khi cần.
24. **Không log input tự do thành trường tin cậy:** chống log injection, giới hạn độ dài, escape và validate header/request ID.
25. **Kiểm thử nội dung thực:** body, headers, redirects, HTML source, GraphQL `data/errors`, gRPC details, cache, worker status và telemetry.
26. **Kiểm thử BOLA và tenant isolation:** ít nhất một object được phép, một object bị Deny cùng tenant, một object khác tenant.
27. **Kiểm thử môi trường gần production:** framework error pages, proxy/CDN, APM exporter, debug flags và source map/stack sanitization.
28. **Giám sát rò rỉ và sự cố:** scan stack/policy/credential trong output và sinks; định nghĩa alert, credential rotation và investigation workflow.
29. **Review khi thêm policy/field/SDK:** error mapper mới, resolver mới, custom exception và agent observability có thể tạo đường leak mới.
30. **Ưu tiên kiểm quyền thật:** ẩn policy không sửa được thiếu PEP/PDP hoặc ACL; cả authorization và error handling đều cần đúng.

### Ba câu hỏi trước khi cho một error response ra ngoài

1. **Caller có quyền biết thông tin này không?** Nếu không, owner/tenant/role/rule/debug details không được trở thành error detail.
2. **Nếu policy engine hoặc service thất bại, có action/row/field protected nào vô tình được trả hay commit không?**
3. **Thông tin lỗi có thể xuất hiện ở đâu ngoài body HTTP — headers, GraphQL/gRPC, SSR, job, log, trace, APM hoặc cache — và ở mỗi nơi có ai được phép xem?**

Khi chưa trả lời được, một error handler chưa nên được xem là an toàn chỉ vì đã tắt debug stack trên giao diện.

**Ghi nhớ:** **Authorization từ chối đúng nhưng error response tiết lộ policy vẫn là một lỗ hổng thông tin.** Hãy để **service PEP/PDP** quyết định chủ thể được phép thực hiện **action trên resource trong tenant/context nào**, còn **error boundary** chỉ xuất mã lỗi và thông điệp công khai đã review. Giữ reason code/diagnostics ở audit hoặc kênh vận hành được bảo vệ, không truyền raw `stack`, `message`, `cause` hoặc policy trace sang client, worker status hay telemetry không được phép. Kết hợp **fail closed, public schema allowlist, log/trace minimization, audit, cache isolation và kiểm thử đa entry point** giúp ngăn stack trace trở thành đường rò rỉ chính sách.
