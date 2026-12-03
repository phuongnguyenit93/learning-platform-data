# Bảo vệ log khỏi rò rỉ: Thiết kế accountability không đánh đổi quyền riêng tư và bí mật

Một hệ thống thanh toán đã tách quyền người dùng theo tenant, dùng HTTPS và mã hóa cơ sở dữ liệu. Khi xảy ra lỗi, middleware tự động ghi toàn bộ `Authorization` header, request body, response body và SQL parameters vào hệ thống quan sát dùng chung. Một nhân viên hỗ trợ có quyền tìm kiếm log rộng có thể đọc access token, thông tin thanh toán và dữ liệu của khách hàng khác. **Đường xử lý nghiệp vụ có thể được kiểm soát tốt, nhưng đường ghi log lại biến dữ liệu bảo vệ thành bản sao ít được bảo vệ hơn.**

**Bảo vệ log khỏi rò rỉ** là thiết kế và vận hành quá trình **tạo, truyền, lưu, truy vấn, xuất, lưu giữ và xóa log** sao cho dữ liệu nhạy cảm không bị ghi quá mức hoặc lộ cho chủ thể không được phép. Đây là một phần của **Accountability**: log giúp giải thích ai đã làm gì, khi nào và kết quả ra sao, nhưng **trách nhiệm giải trình không có nghĩa ghi lại mọi bí mật hoặc cho mọi người đọc log**.

Bài thuộc chương **Accountability**, trong module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Phạm vi liên kết với mục tiêu module: vận dụng **least privilege, secure defaults, defense in depth, fail secure**, xác định trust boundaries, giảm attack surface và đánh giá quyết định kiến trúc trước triển khai. Tài liệu tập trung vào bảo vệ log trên **toàn vòng đời**, không chỉ thay token bằng dấu `***` ở một dòng code.

**Kết quả học tập:** phân loại log và trường dữ liệu nhạy cảm; thiết kế structured logging theo allowlist; nhận diện PII, credential, token, secret và dữ liệu đa tenant; đặt redaction trước khi dữ liệu rời vùng tin cậy; ngăn log injection; phân quyền đọc/truy vấn/xuất log; bảo vệ encryption keys, retention và audit integrity; xây threat model, kiểm thử đường rò rỉ, ADR, runbook và checklist.

## 1. Log có ích cho accountability nhưng cũng là kho dữ liệu nhạy cảm

Log được tạo để hỗ trợ **điều tra sự cố, kiểm toán, phát hiện lạm dụng, vận hành và debugging**. Chúng có thể chứa timestamp, operation, kết quả, principal được xác minh, loại resource, policy version, trace/correlation ID và reason code. Nhưng hệ thống log thường gom dữ liệu từ nhiều dịch vụ và nhiều tenant, vì vậy một quyền đọc log rộng có thể vượt xa quyền của người sử dụng API thông thường.

### Những ví dụ dễ bị bỏ sót

| Nguồn | Dữ liệu vô tình lọt vào log | Hậu quả |
| --- | --- | --- |
| API gateway | Bearer token, cookie, query string có reset token | Replay credential, chiếm phiên |
| Authentication | Password, OTP, recovery code, session token | Chiếm tài khoản, vô hiệu hóa MFA |
| Payment API | Thông tin thẻ, tài khoản ngân hàng, số tiền/định danh giao dịch nhạy cảm | Rò dữ liệu tài chính hoặc vi phạm chính sách dữ liệu |
| Database | SQL bind parameters, raw rows, connection string có password | Lộ PII, secret hoặc dữ liệu tenant |
| Error handler | Raw request/response, stack trace có biến môi trường | Lộ secret, đường dẫn nội bộ và input |
| Worker/queue | Message payload, DLQ với token hoặc document | Dữ liệu bị lưu ngoài retention của nguồn |
| CI/CD | Environment variables, access keys, output của tool | Credential cloud/deploy bị lộ qua build logs |
| Frontend/RUM | URL đầy đủ, form fields, nội dung người dùng, session replay | PII/secret đi tới bên thứ ba hoặc người xem telemetry |
| Security/audit | Principal, resource, IP, device, vị trí, hành vi nhạy cảm | Profiling người dùng, lộ nghiệp vụ/tenant |

**Một event có giá trị điều tra không nhất thiết cần plaintext dữ liệu.** Ví dụ để biết ai cố mở tài liệu Restricted, có thể cần `verifiedActorRef`, `action`, `resourceRef`, `decision`, `policyVersion`, `requestId` và thời gian; không cần lưu toàn bộ tài liệu, session cookie hay token.

### Ba câu hỏi cốt lõi

1. **Log để trả lời câu hỏi gì?** Nếu một field không phục vụ mục đích cụ thể, nó không nên được thu thập mặc định.
2. **Ai xem được?** Logging platform thường tập trung dữ liệu; quyền truy cập không nên tự bằng quyền của mọi developer/operator.
3. **Tồn tại bao lâu và ở những bản sao nào?** Logs có thể đi qua stdout, agent, collector, buffer, queue, searchable index, archive, export, backup, ticket và SIEM.

## 2. Phân biệt application log, security audit, trace, metric và dump

Không phải mọi dạng telemetry có cùng yêu cầu:

| Loại | Mục đích | Ví dụ trường hợp cần bảo vệ |
| --- | --- | --- |
| **Application log** | Diễn giải hoạt động/lỗi ứng dụng | Structured error với nguyên nhân đã loại dữ liệu nhạy cảm |
| **Security audit log** | Bằng chứng quyết định/truy cập/thay đổi bảo mật | Actor đã xác thực, action, resource class/ref, decision, policy version |
| **Distributed trace** | Theo dõi luồng request qua service | Span attributes, baggage, headers có thể chứa token/PII |
| **Metric** | Đo số lượng/độ trễ/tỉ lệ | Labels chứa user ID/email có thể lộ dữ liệu và làm tăng cardinality |
| **Access log** | Ghi request đến proxy/gateway | URL query, header, IP/user-agent, tenant |
| **Crash dump/core dump** | Phân tích process crash | Có thể chứa toàn bộ memory, token/private key và plaintext |
| **Debug snapshot/session replay** | Tái hiện hành vi UI/ứng dụng | Nội dung biểu mẫu, màn hình, cookie hoặc thông tin định danh |
| **Backup của log** | Khôi phục chứng cứ/log store | Bản sao logs vẫn thuộc phạm vi data policy |

Một metric `login_failure_count` không cần label `emailAddress`; nếu cần điều tra một principal, nên dùng hệ thống audit phân quyền phù hợp. Một trace `http.url` có query `?access_token=...` vẫn có thể gây rò rỉ dù application logger không ghi token.

**Audit integrity và confidentiality phải cân bằng.** Nếu bỏ toàn bộ log để tránh lộ dữ liệu, khả năng phát hiện lạm dụng và điều tra bị suy giảm; nếu ghi mọi thứ “để có chứng cứ”, quyền riêng tư và credential lại bị phá. Thiết kế đúng là **ghi đủ bằng chứng, đúng dạng, đúng phạm vi và chỉ cho người có thẩm quyền xem**.

## 3. Threat model của log leakage

Các actor/sự cố cần phân biệt:

| Actor hoặc sự cố | Có thể làm gì? | Kịch bản rò rỉ |
| --- | --- | --- |
| **Người dùng Internet** | Điều khiển URL, form, một số header/payload | Đưa secret của chính họ vào log, chèn dòng log giả hoặc gây spam |
| **User tenant A** | Gửi request có data tenant A, thử ID tenant B | Gây lộ dữ liệu B qua exception/dump, hoặc đọc log sai scope |
| **Developer/support** | Xem log production theo quyền được cấp | Query rộng, export, copy vào ticket/chat bên ngoài |
| **Compromised workload** | Gửi log, đọc buffer/mount hoặc credential sink có quyền | Chèn PII/secret rồi truy xuất từ collector, log flooding |
| **CI/CD account** | Xem build logs, sửa cấu hình logging hoặc image | Bật debug headers, đẩy log tới collector ngoài |
| **Collector/index administrator** | Quản lý pipeline, index, storage policy, keys | Đổi destination, cấp quyền đọc, tắt redaction |
| **Bên thứ ba/APM vendor** | Nhận telemetry theo hợp đồng và cấu hình | Sao chép dữ liệu nhạy cảm ngoài data residency/phạm vi cho phép |
| **Insider/attacker có quyền rộng** | Bulk search/export, đổi retention, xóa log | Exfiltration hoặc che giấu dấu vết |
| **Lỗi vận hành** | Gán bucket public, config sampling/debug sai | Đổ secrets vào nơi dễ truy cập hơn production |

### Tài sản trong scope

Không chỉ log message: **logger configuration, structured schema, collector pipeline, spool/buffer, queue, searchable index, object archive, dashboards, saved searches, exports, alert notifications, IAM roles, encryption keys, retention/deletion rules và audit của chính hệ thống log**.

### STRIDE với trọng tâm confidentiality

| Nhóm | Misuse case |
| --- | --- |
| **Spoofing** | Caller chèn `X-User-ID=admin` để log mang principal giả; truy cập sink bằng role giả |
| **Tampering** | Sửa/redact sai cấu hình, chèn log giả, đổi destination thành external endpoint |
| **Repudiation** | Xóa/đánh tráo log sau hành vi bất thường; log actor không được xác minh |
| **Information Disclosure** | Ghi token, PII, nội dung cross-tenant, export hoặc dashboard công khai |
| **Denial of Service** | Log flooding gây đầy disk/queue, mất log cần điều tra hoặc làm app chậm |
| **Elevation of Privilege** | Developer có quyền sửa log pipeline để tự cấp quyền đọc/decrypt hoặc bypass approval |

**Threat model phải ghi cấp độ attacker.** Một user có thể điều khiển một phần log payload nhưng không mặc nhiên sửa cấu hình collector. Một compromised service account có thể gửi logs và đọc secret được mount, nhưng không nhất thiết quản trị SIEM; quyền tách biệt chính là defense in depth.

## 4. Data flow và trust boundaries của logging

```mermaid
flowchart TD
    CLIENT["User / external input"] --> APP["App / API / worker"]
    APP --> SCHEMA["Structured event schema + local sanitization"]
    SCHEMA --> AGENT["Log agent / stdout / SDK"]
    AGENT --> COLLECT["Collector: validation + scrubbing + routing"]
    COLLECT --> INDEX[("Searchable log index / RBAC")]
    COLLECT --> ARCHIVE[("Encrypted archive + retention")]
    INDEX --> QUERY["Analyst / Support query + export approval"]
    ARCHIVE --> DR["Authorized recovery / incident"]
    PIPE["Logging config / CI / IAM / KMS"] --> SCHEMA
    PIPE --> COLLECT
    PIPE --> INDEX
    AUDIT[("Independent security audit")] -.-> QUERY
    AUDIT -.-> PIPE
    AUDIT -.-> COLLECT
```

### Biên cần xác minh

1. **External input → application:** attacker điều khiển chuỗi nào? URL, user-agent, file name, message? Chúng có thể chứa token, PII hoặc ký tự điều khiển.
2. **Application → agent/stdout:** raw secrets có bị ghi vào container log, node log, terminal, crash buffer **trước khi collector redaction** không?
3. **Agent → collector:** kênh có xác thực peer, encryption và quyền gửi đúng workload không?
4. **Collector → sinks:** redaction, routing theo classification/tenant, sampling, retention và key policy có được enforce ở từng sink không?
5. **Index → dashboard/search/export:** người xem có thể query dữ liệu ngoài nhiệm vụ hoặc copy/export toàn kho không?
6. **Archive → restore/DR:** quyền đọc và decrypt có độc lập, bản backup log có cùng classification với log gốc không?
7. **Config/control plane → all:** ai được bật `logAllHeaders=true`, thêm endpoint ngoài hoặc sửa role của analyst?
8. **Audit of log operations:** có biết ai tìm kiếm/export dữ liệu nhạy cảm và ai đổi policy không?

**Chỉ lọc token ở collector là chưa đủ** nếu application đã ghi token vào local stdout/file, hoặc trace agent gửi một bản raw tới APM khác. Nên dùng **data minimization tại nguồn** và scrub ở collector như **một lớp bổ sung**; không giả định mỗi path đi qua một collector duy nhất.

## 5. Phân loại trường log theo mức nhạy cảm

Một schema registry cho các trường logging nên chỉ rõ **mục đích, classification, retention, khả năng tìm kiếm và quyền xem**.

| Field | Giá trị minh họa | Mức xử lý đề xuất |
| --- | --- | --- |
| `eventType` | `invoice.read.denied` | Ghi dạng enum đã kiểm soát |
| `timestamp` | ISO 8601 UTC | Ghi, dùng clock policy |
| `requestId` | Random correlation ID không chứa PII | Ghi, giới hạn độ dài |
| `verifiedPrincipalRef` | Scoped opaque ID | Ghi khi cần accountability, bảo vệ index |
| `tenantRef` | Scoped reference | Ghi nếu cần, giới hạn quyền người xem |
| `resourceRef` | Opaque ID hoặc class | Ghi theo nhu cầu điều tra; có thể nhạy cảm |
| `action` và `decision` | Enum/action code và `PERMIT/DENY` | Ghi bằng contract |
| `policyVersion` | `authz-v42` | Ghi để review quyết định |
| `errorCode` | `DB_TIMEOUT` | Ghi mã lỗi kiểm soát |
| `clientIp` | Địa chỉ có thể định danh | Chỉ ghi khi có mục đích/quyền/retention phù hợp |
| `email`, tên, điện thoại, địa chỉ | PII | Không ghi mặc định; dùng reference khi đủ |
| `authorization`, `cookie`, OTP, password | Credential/secret | Không ghi plaintext |
| `paymentCard`, banking data | Dữ liệu tài chính nhạy cảm | Không ghi raw, dùng outcome/ref khi cần |
| `rawRequest`, `rawResponse`, document body | Có thể chứa nhiều loại dữ liệu | Không log mặc định, kiểm soát exception đặc biệt |

### Không phải mọi ID đều vô hại

Một resource ID có thể là số hồ sơ bệnh án, mã hợp đồng hoặc định danh đoán được; tenant ID có thể tiết lộ quan hệ thương mại. **Pseudonymous ID vẫn có thể là dữ liệu cá nhân nếu có thể liên kết ngược**. Chính sách xem/retention phải dựa **khả năng nhận dạng và tác động**, không chỉ việc field không phải `fullName`.

### Quyết định field-level

Với mỗi field, ghi:

1. **Purpose:** câu hỏi vận hành/điều tra nó giúp trả lời.
2. **Authority:** nguồn đã xác minh hay giá trị do caller tự khai.
3. **Sensitivity:** classification và tenant/context.
4. **Transformation:** bỏ, mask, truncate, tokenize, opaque reference, HMAC hay giữ nguyên.
5. **Visibility:** vai trò nào được truy vấn/xuất.
6. **Retention:** khi nào hết nhu cầu, xóa các bản sao liên quan thế nào.
7. **Failure:** nếu transform lỗi, có bỏ field/event hoặc tạm từ chối hành động nhạy cảm không?

**Không dùng `debug=true` làm quyền để log mọi thứ.** Kể cả incident, dữ liệu gửi qua debug path phải có mục đích, scope, thời hạn, approval và nơi lưu đúng classification.

## 6. Security invariants cho việc bảo vệ log

Viết các điều **không được phá**, có thể nối tới code, IAM và test:

> **LG-01 — Data minimization:** Mọi log event có schema/purpose rõ; các trường dữ liệu nhạy cảm ngoài allowlist không được thu thập mặc định.

> **LG-02 — No credential leakage:** Password, access/refresh token, OTP, cookie, API key, private key, connection secret và signed URL không xuất hiện dưới dạng có thể dùng lại trong bất kỳ sink ngoài phạm vi bảo vệ.

> **LG-03 — Trusted attribution:** Principal/tenant/action/decision được ghi từ **verified context và nguồn có thẩm quyền**, không dùng header tự khai làm danh tính kiểm toán.

> **LG-04 — Scope-aware log access:** Người xem, truy vấn và export chỉ được tiếp cận đúng data classification, tenant và mục đích đã được cấp.

> **LG-05 — Defense in depth:** Sanitization/redaction được thực hiện tại nguồn khi có thể và tại collector/ingestion; không phụ thuộc duy nhất vào scrubber sau khi bản raw đã được copy.

> **LG-06 — Protected transport/storage:** Log channels, buffer, index, archive và backup có authentication/encryption và quyền key phù hợp; không công khai mặc định.

> **LG-07 — Retention/lifecycle:** Log và bản sao tồn tại theo mục đích, retention và legal hold đã duyệt; không giữ bí mật vô hạn chỉ vì chi phí lưu trữ thấp.

> **LG-08 — Audit integrity:** Sự kiện cần cho accountability có nguồn, timestamp, policy version và bảo vệ chống sửa/xóa trong threat model; người bị giám sát không tự sửa bằng chứng.

> **LG-09 — Safe failure:** Logger/collector/redactor lỗi không kích hoạt `logRawRequestOnError` hoặc phát credential sang fallback ngoài chính sách.

> **LG-10 — No log injection:** Input không tin cậy không thể giả thành event quản trị, chèn dòng/tên field giả hoặc tạo link/command nguy hiểm khi người xem xử lý.

> **LG-11 — Controlled export:** Quyền search không tự cấp quyền bulk export, share, download archive hoặc forward log sang external analytics.

> **LG-12 — Operational availability:** Log flood/collector outage không làm mất chức năng quan trọng không cần thiết, nhưng sự kiện audit bắt buộc phải có chính sách durability/failure behavior rõ.

> **LG-13 — Access accountability:** Truy cập dashboard, saved query, sensitive search, export và thay pipeline/config được audit riêng, quyền giám sát log không tự xóa được audit.

> **LG-14 — Cross-tenant isolation:** Một tenant hoặc support role scoped không thể đọc dữ liệu/tham chiếu của tenant khác qua log, trace, index, archive hay alert.

> **LG-15 — Policy-controlled changes:** Thay schema, redaction, retention, sampling, sink URL, IAM và KMS là security-sensitive changes được review/test.

> **LG-16 — Side-channel control:** Error reason, trace baggage, URL, metric labels, stack dumps và alert notifications không trở thành đường rò ngoài logger chính.

**Một nguyên tắc cần chứng cứ ở nhiều lớp.** LG-02 không đủ bằng test hàm `redact()`; cần thử request qua proxy, middleware, worker, trace, exception, stdout, archive và alert. LG-04 phải kiểm chứng **quyền truy vấn của một analyst runtime thật** chứ không chỉ nhìn tên role.

## 7. Structured logging theo allowlist thay vì stringify request

Structured logging cho phép kiểm soát **tên field, type, classification, độ dài và định dạng**, giảm nhu cầu ghi toàn bộ request/response. Trọng tâm là **allowlist những gì được ghi**, không chỉ một blacklist token dựa trên tên.

### Event minh họa

```json
{
  "time": "2026-12-03T03:00:00.000Z",
  "event": "document.access.decision",
  "requestId": "req-8c29d",
  "verifiedPrincipalRef": "principal-opaque-17",
  "tenantRef": "tenant-opaque-A",
  "resourceClass": "document",
  "resourceRef": "doc-ref-731",
  "action": "document.read",
  "decision": "DENY",
  "reasonCode": "TENANT_MISMATCH",
  "policyVersion": "policy-v42",
  "durationMs": 18
}
```

Đây là schema **minh họa**, không phải bảo đảm rằng mọi trường trên được phép lưu trong mọi tổ chức. `principalRef`, `tenantRef` và `resourceRef` vẫn có thể nhạy cảm, nên cần role/retention phù hợp.

### Anti-pattern: log raw request

```ts
// Sai: request.headers/body có thể chứa cookie, token, PII hoặc secret.
logger.error({
  path: req.originalUrl,
  headers: req.headers,
  body: req.body,
  user: req.user,
  error
}, "Request failed");
```

Một proxy, ORM hoặc APM library cũng có thể tự log tương tự mà không qua đoạn code này. Phải có **library configuration review** và test đường đi thực.

### Ví dụ TypeScript: dựng event từ dữ liệu được chọn

```ts
type AuthzDecision = "PERMIT" | "DENY" | "INDETERMINATE";
type AuditEvent = Readonly<{
  event: "document.access.decision";
  requestId: string;
  verifiedPrincipalRef: string;
  tenantRef: string;
  resourceClass: "document";
  resourceRef: string;
  action: "document.read" | "document.export";
  decision: AuthzDecision;
  policyVersion: string;
  reasonCode: string;
}>;

function buildDocumentAudit(input: {
  verifiedActor: VerifiedActor;
  trustedResource: TrustedDocument;
  action: "document.read" | "document.export";
  decision: AuthzDecision;
  reasonCode: string;
  policyVersion: string;
  trustedRequestId: string;
}): AuditEvent {
  return {
    event: "document.access.decision",
    requestId: input.trustedRequestId,
    verifiedPrincipalRef: input.verifiedActor.auditRef,
    tenantRef: input.trustedResource.tenantAuditRef,
    resourceClass: "document",
    resourceRef: input.trustedResource.auditRef,
    action: input.action,
    decision: input.decision,
    policyVersion: input.policyVersion,
    reasonCode: input.reasonCode
  };
}
```

**Đây là pseudocode**, không định nghĩa `VerifiedActor`, `TrustedDocument` hay logging SDK. TypeScript type chỉ hỗ trợ review tại compile time; trong production cần nguồn runtime đã xác minh. Không nên lấy `trustedRequestId` trực tiếp từ một header tùy ý mà không giới hạn cấu trúc/độ dài, vì correlation ID có thể bị lợi dụng để **log injection hoặc cardinality explosion**.

### Schema validation tại runtime

Một bộ validator có thể từ chối event với **field lạ, sai kiểu, chuỗi quá dài hoặc thuộc tính không tương ứng action**. Ví dụ `event=document.access.decision` không chấp nhận `authorizationHeader` hay `customerDocumentBody`. Nhưng reject log không được làm biến mất toàn bộ chứng cứ sự kiện quan trọng mà không có cảnh báo; có thể ghi **safe minimal event** với mã `LOG_SCHEMA_REJECTED` và alert.

## 8. Credential, token và secret: tránh trước khi phải redact

Những giá trị này có thể đủ để truy cập hệ thống ngay khi bị lộ:

- Password, passphrase, PIN, OTP, TOTP seed, recovery code.
- API key, client secret, OAuth access/refresh token, session cookie, JWT/bearer token.
- Private key, signing key, SSH key, mTLS credential private material.
- Database connection string chứa password và cloud access credentials.
- Signed/pre-signed URL, SAS token, download link mang quyền.
- Webhook secret, Authorization headers, CSRF token tùy mô hình.
- Data encryption key, decrypted KMS output, secret manager response.

### Tránh log credential dù chỉ một phần

Nhiều người nghĩ có thể ghi “4 ký tự đầu/cuối của token” để đối chiếu sự cố. Điều này vẫn tăng khả năng liên kết và có thể làm lộ cấu trúc hoặc key fragment; chỉ làm khi có **nhu cầu có chứng cứ và risk assessment**, không phải mặc định. Nếu cần liên kết sự kiện, ưu tiên **token ID không nhạy cảm do issuer phát** hoặc opaque reference đã được thiết kế cho audit; không lấy substring của bearer token rồi coi là an toàn.

### Redaction theo tên field không đủ

Một secret có thể nằm trong:

```text
Authorization: Bearer test-secret-do-not-use
Cookie: session=test-secret-do-not-use
https://example.invalid/callback?code=test-secret-do-not-use
{"message":"login failed","details":"password=test-secret-do-not-use"}
database://user:test-secret-do-not-use@example.invalid/db
```

Các chuỗi trên là **fixture giả không có quyền**, không phải credential thật. Nếu scrubber chỉ kiểm tra key `password` và `token`, giá trị vẫn có thể nằm trong `message`, `url`, `error.stack` hoặc thư viện bên thứ ba.

### Layered defense

1. **Không đưa secret vào log input:** dùng message/event code thay vì stringify input.
2. **Redact ở logger/SDK:** loại bỏ field nhạy cảm trước stdout/agent.
3. **Scrub tại collector/ingestion:** defense in depth với tên field, pattern, context và schema.
4. **Giới hạn sink quyền:** ngay cả trường hợp redaction bỏ sót vẫn giảm blast radius.
5. **Canary/scan có kiểm soát:** fixture secret giả kiểm tra các sink được phép.
6. **Incident procedure:** nếu thực sự ghi secret, xem là potential credential exposure, xác minh scope và rotate/revoke theo khả năng và quy tắc.

**Không dùng một regular expression duy nhất làm cam kết “mọi secret đều bị xóa”.** Token có nhiều encoding, format, prefix, whitespace, cắt dòng hoặc được đưa vào JSON nested, URL-encoded và exception message. Allowlist ở nguồn là kiểm soát quan trọng nhất.

## 9. PII và dữ liệu nghiệp vụ: không phải secret mới cần bảo vệ

Người dùng có thể bị xâm phạm quyền riêng tư ngay cả khi không lộ mật khẩu. **PII và dữ liệu nghiệp vụ** có thể gồm email, điện thoại, IP address, địa chỉ, định danh khách hàng, bệnh án, thông tin tài chính, hợp đồng, người nhận, vị trí, nội dung tìm kiếm hoặc hành vi sử dụng sản phẩm.

### Cân nhắc theo mục đích

| Nhu cầu | Dữ liệu có thể đủ | Tránh |
| --- | --- | --- |
| Điều tra `payment.failed` | Payment reference, error code, processor status, request ID | Raw card details, full billing address, authorization header |
| Điều tra lỗi login | Opaque principal ref, outcome, failure category, timestamp | Password, OTP, session cookie, recovery code |
| Theo dõi API latency | Route template, duration, status class, service | Full URL với query chứa PII và token |
| Kiểm toán thay đổi tài liệu | Verified actor ref, resource ref, action, version, decision | Toàn bộ nội dung tài liệu trước/sau thay đổi |
| Điều tra cross-tenant access | Verified tenant ref, resource tenant ref, decision | Full hồ sơ tenant B mà actor A vừa thử truy cập |
| Theo dõi tìm kiếm | Query class, cost, count, duration, error code | Raw search text có tên, bệnh án, tài khoản |

### Data classification phải theo trường và context

Một opaque ID có thể là **personal data** nếu liên kết được với hồ sơ. Một IP address có thể cần thiết cho security abuse detection nhưng vẫn cần retention và access control. Một HTTP status không nhạy cảm khi đứng riêng, nhưng kết hợp resourceRef và userRef có thể tiết lộ lịch sử hành vi.

### Privacy by design cho log

- **Purpose limitation:** không dùng log vận hành để mở rộng mục đích phân tích người dùng ngoài quy tắc đã thông qua.
- **Data minimization:** chỉ ghi trường cần thiết, tránh raw payload.
- **Access separation:** support chỉ xem subset liên quan ticket/dịch vụ, không toàn SIEM.
- **Retention:** gắn theo loại event/dữ liệu, không mặc định vô thời hạn.
- **Subject rights/legal hold:** chính sách lưu/xóa/ẩn và ngoại lệ cần được legal/privacy owner thẩm định, không tự diễn giải mọi trường hợp theo cùng một quy định.
- **Cross-border/vendor review:** telemetry có thể đi qua bên thứ ba hoặc vùng dữ liệu khác; đánh giá theo hợp đồng/quy định áp dụng, không suy đoán một chuẩn pháp lý áp dụng cho mọi tổ chức.

**Không chuyển mục đích của log thành quyền thu thập vô hạn.** Nếu cần thông tin cực kỳ nhạy cảm cho một cuộc điều tra, dùng **workflow scoped, audit riêng và thời hạn**, không bật debug toàn bộ production.

## 10. HTTP request/response, URL và error handler

Nhiều rò rỉ xảy ra ở middleware và framework **trước khi lập trình viên viết một lệnh `logger.info()`**:

- Access log ghi `fullUrl` gồm query chứa `code`, `token`, `email`.
- HTTP client debug ghi request/response headers và body.
- Reverse proxy ghi `Cookie` hoặc `Authorization`.
- Error middleware stringify toàn request khi exception.
- ORM bật query logging kèm bind parameters.
- Exception serializer copy `cause`, `response.data` hoặc network debug output.
- Tracing SDK tự chép `http.request.header.*`, `db.statement` hoặc `baggage`.

### Thay raw URL bằng route template

```text
Không nên:
GET /password/reset?token=test-secret-do-not-use&email=person@example.invalid

Nên:
route = /password/reset
method = GET
result = VALIDATION_FAILED
requestId = req-test-101
```

Đừng lấy `pathname` tùy tiện và coi an toàn nếu **PII nằm trong path segment** như `/users/person@example.invalid`; ưu tiên **route template đã đăng ký** như `/users/:id` hoặc action code. Nếu cần object ref, dùng field riêng có policy.

### Error message có thể mang dữ liệu người dùng

```ts
// Anti-pattern: exception được sinh từ input không tin cậy.
try {
  await paymentProvider.call(requestBody);
} catch (error) {
  logger.error({ error, requestBody }, "Payment failed");
}
```

Ví dụ tốt hơn ở mức contract:

```ts
try {
  await paymentProvider.call(verifiedPaymentIntent);
} catch (error) {
  logger.error({
    event: "payment.provider.failure",
    requestId: context.safeRequestId,
    tenantRef: context.verifiedTenantAuditRef,
    paymentRef: verifiedPaymentIntent.auditRef,
    errorCode: classifyProviderError(error)
  });
}
```

`classifyProviderError` phải trả **mã lỗi cố định hoặc enum**, không đơn giản trả `error.message` vì provider message có thể chứa URL, raw payload hoặc token. Với stack trace nội bộ, cần **error class/sanitized frame** và quyền truy cập sink theo classification; không mặc định cho support toàn bộ `cause`.

## 11. Trace, baggage, metric labels, frontend telemetry và crash dumps

Rất nhiều đội ngũ tập trung sửa application logger nhưng để tracing/APM gửi dữ liệu nhạy cảm sang hệ thống khác. Cần review **auto-instrumentation** và các nơi telemetry được tạo từ framework.

### Trace context và baggage

Trong distributed tracing, một request có thể đi qua gateway → API → worker → DB. **Trace ID và span ID** phù hợp để liên kết quan sát, nhưng **baggage** hoặc span attributes có thể mang arbitrary key/value. Nếu đưa email, tenant secret, JWT hoặc access token vào baggage, chúng có thể được truyền qua nhiều trust domains và exporter.

**Quy tắc:** trace context chỉ chứa các ID/metadata đã được cho phép; không dùng baggage để chuyển danh tính/authorization thay cho verified identity. Các attribute về URL/DB statement/header phải có allowlist, scrubber và giới hạn kích thước.

### Metrics cũng có thể rò rỉ

```text
# Không nên: label có email và URL chứa token.
http_requests_total{user_email="person@example.invalid",
                    full_url="/reset?token=test-secret-do-not-use"} 1

# Nên: label có cardinality thấp và classification phù hợp.
http_requests_total{route="/reset",method="POST",status_class="4xx"} 1
```

Metric labels có cardinality cao còn gây **memory/cost exhaustion**, một nguy cơ availability. Trường hợp cần per-user analysis, sử dụng audit/query phù hợp thay vì biến mọi user thành một metric label.

### Frontend session replay

Session replay, screenshot, client error reporting hoặc network capture có thể vô tình ghi **password field, tài liệu hiển thị, thông tin tài khoản, nội dung nhập, access token, DOM text**. Cần:

- Mask/omit input và UI sections nhạy cảm **tại nơi capture**, không chỉ ở dashboard.
- Không collect full URL/query, network payload hoặc browser storage theo mặc định.
- Phân quyền xem recording, mục đích, retention và vùng lưu riêng.
- Test các UI thay đổi động, shadow DOM, modal, embedded iframe và các form mới.
- Với dữ liệu Restricted, cân nhắc **tắt replay hoàn toàn** nếu masking không đủ đáng tin.

### Crash/core dumps

Core dump có thể chứa **toàn bộ memory**, kể cả DEK, access token, decrypted document và customer data. Không coi dump là log bình thường; nó cần **quy trình phê duyệt, private storage, encryption, limited retention, access audit** và không mặc định upload sang ticket hoặc debug channel. Nếu platform tự động thu dump, phải rà soát cả đường sao chép và tài khoản có quyền xem.

## 12. Pseudonymization, hashing và tokenization: khả năng liên kết vẫn là rủi ro

Một cách giảm lượng PII hiển thị là dùng **opaque reference, pseudonym, tokenization hoặc keyed digest**, nhưng chúng không tự biến dữ liệu thành hoàn toàn ẩn danh.

### So sánh biến đổi

| Cách | Ví dụ | Ưu điểm | Cảnh báo |
| --- | --- | --- | --- |
| **Omit** | Không ghi email | Ít lộ nhất nếu không cần dữ liệu | Có thể giảm khả năng tìm lỗi cụ thể |
| **Mask** | `***@example.invalid` | Con người nhận biết một phần | Vẫn lộ domain, dễ liên kết; có thể không đủ |
| **Truncate** | Bỏ phần query/path nhạy cảm | Giảm dữ liệu đầu vào | Có thể để lại secret fragment |
| **Opaque reference** | `actorRef=usr-opaque-17` | Phục vụ correlation có kiểm soát | Nếu mapping bị lộ, vẫn nhận dạng được |
| **Tokenization** | Thay PII bằng token qua vault mapping | Tách PII khỏi log sink | Vault/mapping là tài sản nhạy cảm, cần quyền và retention |
| **Hash không key** | SHA-256(email) | Tìm đối chiếu giá trị giống nhau | Dễ dictionary attack với dữ liệu đoán được |
| **Keyed HMAC** | HMAC(key, normalized identifier) | Chống đoán bằng cách tính hash không có key | Key cần bảo vệ, kết quả vẫn linkable, key rotation phức tạp |
| **Aggregation** | Count theo loại lỗi | Giảm dữ liệu cá nhân | Có thể suy luận khi nhóm quá nhỏ |

### Vì sao hash email thường không đủ?

Email và số điện thoại có **không gian đoán được**. Attacker có thể lấy danh sách ứng viên, tính cùng hash và so sánh với log. Một keyed digest với secret riêng có thể giảm rủi ro này, nhưng người có quyền tính HMAC hoặc xem mapping vẫn liên kết được người dùng.

### Pseudonym theo scope

Một `userRef` dùng chung ở mọi sản phẩm/tenant có thể cho phép liên kết hành vi xuyên các ứng dụng. Khi yêu cầu không cần correlation toàn công ty, có thể tạo **pseudonym theo tenant/service/purpose**. Việc này tăng privacy nhưng phải định nghĩa khả năng điều tra khi có incident hợp pháp.

**Không log raw secret để sau đó “hash trong analytics”.** Nếu giá trị raw đã đi qua stdout/agent/index, rủi ro xảy ra trước lúc biến đổi. Transform tại nguồn hoặc vùng xử lý tin cậy.

## 13. Log injection, CRLF và đánh tráo ngữ cảnh kiểm toán

Kẻ tấn công có thể điều khiển một phần dữ liệu được ghi, như username, file name, HTTP header hoặc message. Nếu hệ thống ghép chuỗi không an toàn, input có thể tạo **dòng log giả**, chứa ký tự điều khiển, giả status hoặc giả danh admin.

### Minh họa log forging

```text
Input không tin cậy:
user = "guest\n2026-12-03T03:00:00Z ADMIN LOGIN SUCCESS"

Logger ghép chuỗi:
INFO user=guest
2026-12-03T03:00:00Z ADMIN LOGIN SUCCESS
```

Đây chỉ là fixture học thuật. Nếu người điều tra đọc text logs, họ có thể tưởng dòng thứ hai là **event thật**. Một vấn đề khác là **terminal escape sequences** khiến console hiển thị sai hoặc nội dung log được chèn vào HTML/Markdown/SQL/query với encoding không phù hợp.

### Các biện pháp

1. **Structured event với schema cố định:** mỗi request là một record; không để user điều khiển tên event hoặc trường principal đã xác minh.
2. **Encoding theo sink:** JSON serialization chuẩn, không nối text thủ công; escape line breaks/control characters trong UI/export phù hợp.
3. **Sanitize untrusted strings:** giới hạn độ dài, loại ký tự điều khiển khi không cần; không biến input thành cú pháp log.
4. **Sử dụng ID đáng tin:** một `X-Request-ID` do caller cấp phải validate/normalize hoặc server tạo mới.
5. **Query/dashboard injection:** escape theo truy vấn/HTML, không render nội dung log thành script/command.
6. **CSV formula injection:** khi export log chứa cell bắt đầu bằng `=`, `+`, `-`, `@` hoặc control characters, dùng escaping/safe export mode phù hợp để bảng tính không thực thi công thức ngoài ý muốn.
7. **Audit integrity:** event quan trọng có identity/context từ nguồn tin cậy, không thể bị thay bằng dòng text giả.

**Redaction không tự chống log injection.** Thay token bằng `***` vẫn có thể để user chèn CRLF hoặc HTML. Đồng thời, encoding đúng ở JSON không có nghĩa an toàn khi sau đó người dùng **xuất JSON sang CSV rồi mở bằng spreadsheet**; mỗi sink có quy tắc hiển thị riêng.

## 14. Pipeline: sanitization tại nguồn, collector và storage

Một thiết kế logging tốt có **nhiều điểm kiểm soát khác nhau**:

| Điểm | Trách nhiệm | Hạn chế |
| --- | --- | --- |
| **Application/logger SDK** | Chọn event allowlist, bỏ secret trước stdout, type/length validation | Không thấy mọi dữ liệu do proxy/runtime/APM tự ghi |
| **Local agent/sidecar** | Thu file/stdout/trace, giới hạn buffer và TLS | Nếu app log raw, secret đã nằm trên node |
| **Collector** | Re-validate schema, scrub/mask, route theo classification, reject field lạ | Không sửa được bản sao đã gửi sink khác |
| **Ingestion/index** | Áp policy field-level, encryption, tenant/service separation | Searchable copy có thể bị truy cập bởi role rộng |
| **Archive/backup** | Lưu theo retention, immutable nếu cần audit, key management | Archive thường có quyền và tuổi khác index |
| **Dashboard/query/export** | Authn/authz theo purpose, query limits, audit views/exports | Một query/extract rộng có thể tạo exfiltration |
| **Security audit of logging** | Theo dõi read/export/config/policy change | Nếu cùng admin có quyền xóa, cần tách failure domain |

### Chặn tại nguồn là ưu tiên

Một collector chỉ làm redaction sau khi agent thu từ file log không loại được secret đã nằm trên **disk/node/container runtime log**. Khi source sanitization đúng, collector vẫn nên có **quy tắc phòng vệ** để bắt library/version mới phát sinh trường ngoài chuẩn.

### Schema evolution an toàn

Khi thêm trường `paymentErrorContext`, có thể vô tình chứa `providerResponse` raw. Schema registry cần mô tả:

- Tên/kiểu và **classification** của field.
- Ai có quyền thêm nó vào logger.
- Ngưỡng độ dài, data validation, transformation.
- Sink được phép, chỉ số tìm kiếm, retention.
- Unit/contract tests với secret canaries và negative inputs.
- Chính sách compatibility và rollout/rollback.

**Unknown fields không nên tự chạy vào central index.** Có thể loại trường, chuyển vào vùng quarantine được kiểm soát hoặc ghi safe error telemetry; với sự kiện audit bắt buộc, cần định nghĩa cách duy trì bằng chứng hợp lệ mà không phát raw payload.

## 15. IAM/RBAC/ABAC cho quyền xem, truy vấn và xuất log

**Quyền đọc log** phải được xem là một quyền đối với dữ liệu, không đơn giản là một phần mặc định của role `developer`. Người có quyền sửa ứng dụng không mặc nhiên cần đọc log Restricted của mọi tenant và mọi service.

### Ma trận quyền mẫu

| Principal | Quyền nên có | Không nên có mặc định |
| --- | --- | --- |
| **Service log producer** | Ghi event theo service/namespace, không quyền search | Đọc/xóa log toàn hệ thống, đổi retention hoặc sink |
| **On-call operator** | Xem log operational của service phụ trách, trong thời gian incident | Truy vấn plaintext secrets/PII của mọi tenant, bulk export |
| **Support analyst** | Xem event subset theo ticket/tenant và purpose được xác minh | Read full security/audit archive hoặc log tenant khác |
| **Security investigator** | Scoped query theo case, có thể truy vấn audit Restricted được duyệt | Export tất cả dữ liệu không có approval, tắt audit |
| **Log pipeline administrator** | Cấu hình collector/index đã review | Tự đọc/decrypt mọi data nếu không cần |
| **Key custodian** | Quản trị key lifecycle theo role | Tự cấp quyền bulk search/export plaintext |
| **Compliance auditor** | Xem evidence/report đã được chuẩn bị hoặc view hạn chế | Sửa/xóa log hoặc khôi phục plaintext archive không qua workflow |
| **Retention administrator** | Quản trị lifecycle được duyệt | Truy cập raw log, tự tắt legal hold |
| **CI/CD deployer** | Cập nhật cấu hình logging qua pipeline có approval | Sửa IAM/sink URL đến endpoint bất kỳ trong production |

### RBAC kết hợp ABAC

Role có thể xác định “được mở dashboard”, nhưng **attribute-based authorization** cần thêm **service scope, tenant, case ID, purpose, classification, time window và action**. Ví dụ:

```text
Permit log.search khi:
    principal.status = ACTIVE
    AND principal.role có log.search
    AND requested.service thuộc serviceScope được cấp
    AND requested.timeRange trong mức tối đa
    AND requested.classification <= clearance phù hợp
    AND (nếu log chứa tenant data)
        requested.tenant thuộc tenantScope hoặc case grant hợp lệ
    AND auditOfQuery được thực hiện theo quy trình.
```

**Không cho phép client tự khai `ticketId`, `tenantId` hoặc `purpose=security` rồi coi đó là thẩm quyền.** Cần truy vấn nguồn ticket/case registry hoặc grant có xác minh. Và ngay cả khi UI đã lọc tenant, backend query/index permissions cũng phải không cho đường API khác xem raw dữ liệu.

### Phân biệt search và export

Một user được truy vấn vài phút log để xử lý incident không tự có quyền **xuất CSV 6 tháng dữ liệu** hoặc gửi kết quả sang external URL. Export nên là action độc lập với **volume, fields, scope, recipient/destination, approval, expiry và audit**. Cần quản lý cả temporary export objects và signed download links như **bearer capabilities**.

## 16. Multi-tenant logging: cô lập producer, index, query và export

Một SaaS có tenant A/B/C nhưng dùng chung Kafka topic, collector và log search cluster. Cần bảo vệ không chỉ API application mà **cả đường observability**. Nếu support của A xem log có raw exception từ B, tenant isolation đã bị phá.

### Các lớp cần cô lập

1. **Producer identity:** service thực sự phát event được xác minh, không tin `tenantId` tự khai trong payload để cấp quyền đọc.
2. **Trusted tenant context:** lấy từ authentication/authorization và record nghiệp vụ, không từ `X-Tenant-ID` do client chọn.
3. **Routing:** phân biệt service/dataset/classification, tránh log nhạy cảm đẩy vào index công khai.
4. **Storage/index scope:** tách index/bucket hoặc áp field/row-level security đáng tin; không chỉ filter giao diện.
5. **Query authorization:** một analyst có quyền xem tenant A không được vô hiệu filter bằng API, saved query hoặc aggregate.
6. **Export/archive scope:** dữ liệu được xuất vẫn mang classification và retention, không tự public vì đã qua dashboard.
7. **Operations:** platform admin/CI role không tự biến mình thành reader toàn tenant qua sửa policy.

### Hai mô hình thường gặp

| Mô hình | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| **Separate index/storage per tenant hoặc sensitivity tier** | Ranh giới và retention dễ diễn đạt, giảm blast radius | Chi phí, nhiều config, shared control plane vẫn cần bảo vệ |
| **Shared index với document/field-level policy** | Vận hành đơn giản hơn ở một số quy mô | Query/export/cache/routing phải enforce scope; misconfiguration có thể lộ toàn bộ |

**Dùng log search để tính aggregate cũng là truy cập dữ liệu.** Nếu query count của tenant B trả về cho analyst A, có thể tiết lộ số giao dịch/sự cố dù không trả raw event. Facets, histograms, autocomplete và alerts đều cần policy, đặc biệt với nhóm rất nhỏ.

### Một trường hợp khó: một trace đi qua nhiều tenant

Một request trong shared service có thể kích hoạt tác vụ trên nhiều datasets. Trace chứa span từ nhiều tenant **không nên được đưa nguyên vẹn tới người có quyền chỉ tenant A**. Có thể cung cấp **summary trace đã loại span nhạy cảm**, opaque links có kiểm soát, hoặc tạo security investigation workflow với phạm vi đặc biệt; không mặc định chia sẻ mọi span khi cùng `traceId`.

## 17. Encryption in transit/at rest, KMS và quyền giải mã

Đường log có thể đi qua **app → local agent → collector → message broker → index → archive → query/export**. Một mắt xích TLS/encryption yếu có thể làm lộ dữ liệu ngay cả khi ứng dụng đã giới hạn field.

### Yêu cầu cho từng đoạn

| Đoạn | Kiểm soát chính | Câu hỏi test |
| --- | --- | --- |
| App → agent/stdout | Quyền node/container, local files/buffers, safe logging | Process nào đọc được raw log trước collector? |
| Agent → collector | TLS/mTLS hoặc transport authenticated, đúng receiver | Agent có thể bị đổi endpoint hay gửi tới collector giả? |
| Collector → broker/index | Mutual auth/resource policies, encrypted transport | Role ghi có đọc topic/index toàn hệ thống không? |
| Index/archive | Encryption at rest và IAM, private network, lifecycle | Ai có quyền query/restore/đọc objects? |
| KMS | Key policy/grant, rotation, separation of duties | Log producer có quyền decrypt archives hoặc sửa key policy? |
| Query/export | Authenticated client, short-lived download, destination allowlist | Export có thể tạo object public không? |

### Encryption không thay authorization

Nếu log index được mã hóa nhưng role analyst có `SearchAll`, nó có thể xem plaintext qua dịch vụ index. Một principal có `GetObject` và `KMS Decrypt` cũng có thể đọc encrypted archive. Cần kiểm tra **effective permissions** và **quyền gián tiếp**: sửa IAM/key policy, assume role, đổi bucket ACL, bật public endpoint hoặc forward exporter.

### Key lifecycle và DR

Key rotation không được làm mất khả năng giải mã log còn phải lưu theo retention/legal hold. Ngược lại, giữ key vô thời hạn tăng rủi ro lộ thông tin lịch sử. Có thể tách key theo **classification/tenant/failure domain**, cân nhắc chi phí/availability và kiểm thử restore. Đừng dùng **key chung với toàn bộ production database** nếu điều này khiến một key compromise mở rộng phạm vi log nhạy cảm không cần thiết.

## 18. Audit log integrity, tamper evidence và bảo mật nội dung

Security audit cần **khả năng tin cậy** để điều tra hành động của người dùng và operator. Nhưng việc bảo vệ chống sửa/xóa không cho phép ta thu thập plaintext secret không giới hạn.

### Integrity khác confidentiality

| Thuộc tính | Kiểm soát ví dụ | Điều chưa bảo vệ |
| --- | --- | --- |
| **Attribution** | Verified principal/workload identity, policy version | Nếu identity bị chiếm, event vẫn có thể phản ánh hành động kẻ chiếm |
| **Ordering/time** | Timestamp policy, monotonic sequence hoặc trusted event ordering | Clock skew/network delay có thể ảnh hưởng thứ tự |
| **Tamper evidence** | Cryptographic hash chain/MAC/signature, protected append-only log | Ai có key ký hoặc quyền xóa toàn chain? |
| **Immutability** | Retention/object lock hoặc restricted delete | Không tự che nội dung khỏi reader |
| **Confidentiality** | Field allowlist, encryption, ACL/query scopes | Không tự chứng minh event không bị sửa |
| **Availability** | Replication, bounded ingestion, backup/restore | Không tự chứng minh tính đúng của nội dung |

### Hash chain minh họa

```text
event_1: digest_1 = H(context || encode(event_1))
event_2: digest_2 = H(digest_1 || encode(event_2))
event_3: digest_3 = H(digest_2 || encode(event_3))
```

Đây chỉ là mô hình minh họa: nếu attacker có thể viết lại cả log lẫn hash chain, **hash chain thuần không đủ chứng minh độc lập**. Có thể cần anchor/attestation hoặc chữ ký/MAC do miền tin cậy khác quản lý, sequence/time/source provenance, cùng monitoring và backup. Với dữ liệu nhạy cảm, hash cũng có thể chứa thông tin liên kết nếu tính trực tiếp từ PII có không gian đoán được.

### Log append-only có thể gây mâu thuẫn retention

Log kiểm toán có thể cần giữ một thời gian, nhưng dữ liệu cá nhân/secret không nên ở đó vô thời hạn. **Bảo mật đúng bắt đầu bằng không ghi raw PII/secret vào immutable audit log**. Sau đó mới thiết kế retention, legal hold, access/key lifecycle và cơ chế xóa theo nghĩa vụ áp dụng. Đừng lấy “để chống xóa dấu vết” làm lý do copy toàn bộ tài liệu người dùng vào bản ghi không thể xóa.

## 19. Query, dashboard, saved search và export là data exfiltration surface

Một hệ thống log hiện đại cho phép search, wildcard queries, aggregation, alerts, dashboard sharing, API export và object archive download. **Mỗi chức năng là một đường đọc**, có thể mở rộng phạm vi khỏi quyền trên ứng dụng.

### Các anti-pattern

- Một role `support` có `logs:ReadAll` vì “cần xử lý ticket”.
- Saved dashboard có URL truy cập không yêu cầu xác thực hoặc share công khai.
- Alert gửi toàn bộ log message đến email/chat webhook do user đặt.
- Bulk export không có approval/size bound, cho chọn external bucket.
- API search có tenant filter ở UI nhưng backend có query parameter `includeAllTenants=true`.
- Query result cache không gắn principal/tenant/policy version, trả kết quả của analyst khác.
- Analyst nhận permission `read` nhưng có thể dùng connector để ingest lại toàn bộ log sang workspace riêng.
- Archive bucket dùng signed URL lâu hạn và link được ghi vào ticket/log.

### Contract cho quyền đọc

```text
log.search(
  verifiedActor,
  allowedServiceScope,
  allowedTenantScope,
  timeWindow,
  fieldProjection,
  purpose
) -> scoped results + audit
```

Hành động `log.export` có thể cần policy riêng: giới hạn số dòng/bytes, classification, người nhận, format, destination, thời hạn, case approval và download authentication. Nếu không chứng minh được policy theo tenant ở tầng index/query, cần **tách index/storage hoặc chỉ cấp view đã tổng hợp/ẩn danh phù hợp**, thay vì tin một nút filter.

### Dữ liệu tiếp tục nhạy cảm sau export

Một file CSV/JSON lưu trên object storage **không trở nên public** chỉ vì là kết quả tìm kiếm. Nó cần private-by-default, encryption, TTL/retention, tải có quyền, audit và cleanup. Cẩn trọng **CSV formula injection**, nhúng Markdown/HTML hoặc alert preview; giá trị từ user có thể thay đổi hành vi ở nơi xem.

## 20. Retention, deletion, legal hold và dữ liệu đã bị lộ

Log có thể tồn tại ở nhiều lớp với retention khác nhau: local file vài giờ, index vài ngày, archive nhiều tháng, backup của archive và saved exports. Một lệnh “xóa khỏi index” không nhất thiết xóa **agent spool, archive, DLQ, dashboard cache, external SIEM hoặc ticket attachment**.

### Bảng lifecycle mẫu

| Loại | Lý do lưu | Chính sách kiểm soát |
| --- | --- | --- |
| Operational debug | Điều tra lỗi gần thời điểm xảy ra | Retention ngắn, allowlist field, access service-scoped |
| Security audit | Điều tra hành động bảo mật, đáp ứng yêu cầu tổ chức | Bằng chứng chống sửa, scope/query, retention owner |
| Incident evidence | Điều tra một sự cố cụ thể | Legal hold/case-based scope, người duyệt, access audit |
| Raw exception dump | Phân tích lỗi sâu | Chỉ tạo khi đủ điều kiện; vùng bảo vệ cao, TTL nhỏ |
| Export đã cấp | Chia sẻ kết quả với investigator | Expiry, recipient, classification, xóa bản tạm sau case |
| Archive/backup của log | Phục hồi/tuân thủ | Key, quyền độc lập, retention và restore validation |

### Cần có data retention inventory

Với mỗi log source/sink, xác định owner, field classification, mục đích, region/provider, retention, khả năng xóa, bản sao và người có quyền. Khi xảy ra incident có secret bị ghi, phải biết **nó đã lan tới đâu** để containment và rotation.

### Khi lộ secret trong log

1. **Dừng đường tạo mới:** sửa logger/config/feature flag qua thay đổi được phê duyệt.
2. **Đánh giá phạm vi:** service, time window, sinks, principal có thể xem, exports/backup, loại credential.
3. **Containment:** hạn chế quyền đọc, tạm dừng export, kiểm tra vendor/forwarding nếu phù hợp.
4. **Rotate/revoke credential:** theo khả năng của hệ thống, đánh giá phụ thuộc và nguy cơ reuse.
5. **Xử lý dữ liệu đã lưu:** xóa/redact theo quy trình và ràng buộc legal hold, không giả định scrub lại index là đủ.
6. **Audit incident:** giữ evidence tối thiểu cần thiết được bảo vệ, không chép raw token vào ticket.
7. **Ngăn tái phát:** test canary, schema, pipeline controls, review những route/libraries có cùng mẫu.

Không phải mọi loại dữ liệu đều có thể xóa ngay khỏi immutable backup do retention/legal hold; cần phối hợp với owner privacy/security để xác định **nghĩa vụ, cơ chế hạn chế truy cập và quá trình xóa trong lifecycle**, không tự tuyên bố “đã xóa khỏi mọi nơi” khi chưa xác minh.

## 21. Logging ở CI/CD, môi trường phát triển và quy trình hỗ trợ

Một đường rò log không nhất thiết xảy ra ở production SIEM. **Build logs, test outputs, staging telemetry, crash reports, CI artifacts, support tickets và chat notifications** có thể chứa nhiều dữ liệu nhưng lại có quyền xem rộng hơn.

### CI/CD logging

- Không in `env`, toàn bộ command arguments hoặc secret manager response như bước debug mặc định.
- Nếu tool in request header/token khi gặp lỗi, tắt verbose hoặc dùng wrapper redact trước khi output được ghi vào CI log.
- Không dựa hoàn toàn vào **CI secret masking**: secret có thể bị encode, chia chuỗi, cắt ngắn hoặc ghép vào URL và qua nhiều output format.
- Quyền xem build logs/artifacts và rerun job cần phân biệt branch/PR không tin cậy với production release.
- Không cho pipeline từ code chưa được duyệt tự truy cập production log sink hoặc secret có quyền cao.
- Khi artifact test chứa log dữ liệu giả nhưng format giống thật, vẫn kiểm soát tương ứng nếu có credential fixture được cấp quyền thật.

### Development và staging

Không copy nguyên production logs vào môi trường dev để “replay lỗi” trừ khi có quy trình quản trị dữ liệu rõ. Ưu tiên **synthetic fixtures, masked records, trace references và test cases tái hiện**. Nếu cần record thực, dùng môi trường có classification, IAM, retention, network và audit phù hợp; môi trường `staging` không tự là môi trường ít nhạy cảm hơn khi chứa dữ liệu production.

### Quy trình hỗ trợ khách hàng

Một nhân viên hỗ trợ có thể paste log vào ticket, email hoặc chat với nhiều người xem, sau đó dữ liệu được lưu qua backup và hệ thống tìm kiếm của nhà cung cấp khác. Cần quy tắc **copy/export safe view**, cảnh báo khi có secret/PII, link tới dashboard có scope/expiry thay vì copy raw records, và audit ai đã mở dữ liệu theo case.

**Không chỉ viết chính sách “đừng paste token”.** Hãy thiết kế tool mặc định **không có token để copy**, support view chỉ hiện trường đã duyệt và export cần kiểm soát nơi nhận.

## 22. Fail secure và availability: khi logger, scrubber hoặc collector lỗi

Một hệ thống sản xuất có thể gặp collector timeout, disk đầy, queue tràn, schema validator lỗi hoặc redaction service mất kết nối. Nếu fallback là **in toàn bộ raw request để debug**, thời điểm sự cố lại là lúc dữ liệu nhạy cảm bị lộ nhất.

### Ma trận failure behavior

| Tình huống | Anti-pattern | Hướng thiết kế an toàn |
| --- | --- | --- |
| Redactor lỗi khi xử lý field | Gửi field gốc tới sink | Omit field/event hoặc safe minimal event; alert theo policy |
| Collector không sẵn sàng | Ghi raw buffer ra local world-readable file | Bounded encrypted/private spool hoặc drop nonessential logs theo contract |
| Schema validation fail | Serialize toàn object để debug | Ghi event code an toàn không chứa payload bị từ chối |
| Sink phụ timeout | Tự động chuyển log sang external webhook bất kỳ | Chỉ sink được allowlist; degrade có kiểm soát |
| Log quota/disk đầy | Vô hiệu audit hoặc làm app crash hàng loạt | Bounded buffering, priority và audit durability policy |
| Audit event bắt buộc không thể lưu | Tiếp tục hành động nhạy cảm, gán `audit=true` giả | Hold/reject hoặc transaction/outbox đáng tin theo contract |
| Trace SDK lỗi | Dump full headers và memory | Safe error telemetry, không chứa secret |
| KMS không encrypt log được | Lưu plaintext để giữ uptime | Hold/retry có hạn hoặc drop noncritical logs; không mở kho plaintext |
| Log index mất một vùng | Trả dữ liệu từ backup/tenant index sai scope | Recovery theo IAM/keys, không bypass tenant authz |
| Nghiệp vụ bị retry | Event trùng hoặc lệch thứ tự | Correlation/idempotency/event ID, kiểm toán duplicate-aware |

### Không có một quy tắc “app phải dừng khi log lỗi”

**Đọc nội dung public** có thể tiếp tục khi debug log bị mất nếu security contract cho phép. **Chuyển tiền, thay quyền admin hoặc xóa dữ liệu** có thể cần sự kiện audit đáng tin trước khi commit, nên phải thiết kế **transaction/outbox, durable audit buffer hoặc hold**. Cần phân biệt **log vận hành có thể mất một phần** và **audit bằng chứng bắt buộc theo rủi ro**, không dùng fail-open hoặc fail-stop vô điều kiện.

### Chống log flooding

Attacker có thể tạo hàng nghìn lỗi để **làm đầy disk, tăng chi phí ingestion, gây mất log quan trọng hoặc làm chậm ứng dụng**. Cần bounded field sizes, rate/sampling cho noncritical logs, quota theo service/tenant, priority queues và safe drop counters. **Không sampling mù các sự kiện audit nhạy cảm** nếu mục đích accountability yêu cầu lưu chúng.

### Backpressure không được làm lộ raw payload

Khi hàng đợi gần đầy, giải pháp “dồn log sang S3 bucket public tạm” hoặc “bật console debug rồi xem lại” là sai. Buffer phải có **encryption/permissions/TTL/quota** và fail behavior được kiểm chứng; nếu không thể bảo đảm, chọn cách giảm cấp phù hợp contract.

## 23. Audit của chính hệ thống logging và khả năng phát hiện exfiltration

Khi log chứa thông tin có thể dùng để điều tra hoặc dữ liệu nhạy cảm, **truy vấn log cũng là hành động cần ghi nhận**.

### Events cần theo dõi

| Event | Thuộc tính audit hữu ích | Vì sao |
| --- | --- | --- |
| `log.query` | Verified analyst, index/service/tenant scope, time range, query class, result count | Phát hiện đọc rộng ngoài nhiệm vụ |
| `log.export` | Actor, case/grant, destination, bytes/rows, expiry, outcome | Theo dõi bulk exfiltration |
| `log.dashboard.share` | Owner, recipient/scope, classification, expiry | Ngăn public links ngoài ý muốn |
| `log.policy.change` | Diff field/IAM/retention, approver, version | Phát hiện nới quyền hoặc tắt redaction |
| `log.sink.change` | Destination/service credential, approval | Phát hiện chuyển logs tới endpoint ngoài |
| `log.key.decrypt` | Principal, archive scope, time, result | Phát hiện đọc ciphertext archive |
| `log.retention.delete` | Dataset, reason, hold state, principal | Điều tra xóa chứng cứ |
| `log.redaction.failure` | Service, schema version, reason code, count | Phát hiện nguy cơ field mới bị lộ |

Không cần log **nguyên văn query** nếu query có thể chứa tên/email hoặc secret người phân tích tìm kiếm. Có thể ghi query class, opaque query reference, hash có bảo vệ phù hợp và scope; record chi tiết lưu trong vùng riêng theo incident grant nếu cần.

### Dấu hiệu đáng cảnh báo

- Một support role tìm kiếm trên nhiều tenant hoặc time ranges rộng bất thường.
- Số lần export, bytes/rows tải xuống hoặc truy vấn `Authorization`/`password` tăng.
- Saved dashboard/link được chia sẻ ra ngoài organization hoặc chuyển sang public.
- Collector forward tới destination mới hoặc tắt masking/sampling guardrails.
- Role mới có `search all`, `decrypt archive`, `modify retention` hoặc `assume log admin`.
- Sensitive canary fixture xuất hiện trong sink/search index ngoài dự kiến.
- Log ingestion đột ngột tăng do error storm hoặc im lặng bất thường khi một audit source lẽ ra hoạt động.

**Cảnh báo phải có quyền xem phù hợp.** Alert notification không nên đính nguyên event chứa PII/secret vào chat channel công khai. Dùng event code, source, request ID và link có scoped access.

## 24. Incident response khi nghi rò rỉ log

Một log leak incident có thể xuất phát từ **collector bug, SDK update, account compromised, dashboard public, log export nhầm, forwarding config hoặc quyền của vendor**. Runbook cần cân bằng **containment, credential rotation, evidence preservation và bảo vệ quyền riêng tư**.

### Quy trình điều tra minh họa

1. **Xác định sự kiện:** canary secret, bulk export, public link, unexpected sink hoặc incident report.
2. **Khoanh nguồn:** service/logger/version, route/event types, field nhạy cảm, thời điểm đầu/cuối, tenant, sink.
3. **Chặn dữ liệu mới:** rollback debug config, tắt field unsafe hoặc chặn sink ngoài theo change process; không tắt audit bắt buộc tùy tiện.
4. **Hạn chế quyền đọc/xuất:** thu hồi share links/permissions và khóa destinations không được duyệt.
5. **Đánh giá credential compromise:** nếu token/key thật bị ghi, xác định khả năng đã được xem, hiệu lực và phương án revoke/rotate.
6. **Tìm các bản sao:** stdout, agent buffer, broker, index, archive, backup, trace/APM, dashboard, ticket/chat, CI logs.
7. **Làm sạch theo policy:** xóa, redact, reindex, invalidate export hoặc đặt legal hold theo nghĩa vụ; lưu bằng chứng tối thiểu trong vùng riêng.
8. **Đánh giá nghĩa vụ thông báo:** phối hợp security/privacy/legal theo dữ liệu, hợp đồng và quy định áp dụng.
9. **Kiểm chứng sửa lỗi:** chạy regression/canary tests qua mọi sink, review unknown fields và effective permissions.
10. **Hậu kiểm:** xác định nguyên nhân gốc, chính sách bị thiếu, owner, test, monitoring, hạn triển khai và bằng chứng.

### Sai lầm trong response

Đừng copy một access token thật sang ticket để “cho nhóm xem”. Đừng tuyên bố log leak đã kết thúc chỉ vì **query trên dashboard không còn trả token**, trong khi archive, search replicas và exported CSV vẫn tồn tại. Cũng đừng xóa mọi log liên quan một cách tùy tiện làm mất bằng chứng điều tra trước khi phối hợp owner của audit/retention.

### Khi cần cung cấp evidence

Một đội điều tra có thể cần truy cập trường nhạy cảm hiếm hoi. Hãy dùng **temporary scoped authorization**, xác định incident ID, người duyệt, time window, dataset, extraction format, nơi lưu, retention và audit; bảo vệ dữ liệu đã trích xuất tương đương classification. Không biến điều tra một lần thành role `logs.superadmin` thường trực.

## 25. Case Study: SaaS đa tenant bị lộ token qua hệ thống quan sát

### 25.1. Kiến trúc và tình huống

Một SaaS có `IdentityAPI`, `OrderAPI`, `PaymentAPI`, `DocumentAPI`, `NotificationWorker` và `SupportPortal`. Các tenant Alpha/Beta/Gamma được tách quyền ở application. Telemetry được đưa qua `Fluent Bit/agent → collector → search cluster → object archive` và một APM bên ngoài.

Một bản release bật debug để điều tra latency:

1. Gateway ghi raw `Authorization`, `Cookie` và full URL vào access log.
2. Error handler của `PaymentAPI` serialize request body, provider response và `error.cause`.
3. `DocumentAPI` đưa `documentTitle` và một phần nội dung vào trace attributes.
4. Frontend dùng session replay chưa mask trường địa chỉ và ghi chú nhạy cảm.
5. Collector chỉ redact key `password`, không xử lý token trong URL/message.
6. Local stdout được node agent thu trước redaction và có archive riêng.
7. Central index chung có role `support:ReadAll` và saved dashboard không tenant-scoped.
8. Một alert forward raw error message tới chat webhook có nhiều thành viên.
9. An analyst xuất CSV 30 ngày logs để gửi qua ticket, không có TTL/approval.
10. APM vendor có retention khác central index; không nằm trong data inventory.
11. Metric `login_attempt` dùng email làm label, làm tăng chi phí và lộ danh tính.
12. Khi collector quá tải, service fallback ghi full JSON request xuống local log.
13. CI pipeline cho mọi developer quyền sửa collector config, kể cả sink URL.
14. Log index đã mã hóa nhưng CI/log-admin role có thể đọc và thay KMS grants.
15. Không có audit cho `log.query` hoặc `log.export`, chỉ có logs của ứng dụng.

### 25.2. Những bất biến bị phá

| Vấn đề | Bất biến liên quan | Tác động |
| --- | --- | --- |
| Raw bearer token và cookie | LG-01, LG-02, LG-05, LG-16 | Chiếm phiên/credential replay nếu bị truy cập |
| Data cross-tenant trong dashboard | LG-04, LG-14 | Rò dữ liệu đối tác/khách hàng |
| CI có thể đổi sink URL | LG-06, LG-13, LG-15 | Data exfiltration qua control plane |
| Local fallback raw khi quá tải | LG-09, LG-12 | Sự cố availability làm tăng disclosure |
| Không audit query/export | LG-11, LG-13 | Không thể điều tra ai đã tải dữ liệu |
| PII trong APM/RUM/metric | LG-01, LG-07, LG-16 | Dữ liệu lan sang vendor và lưu sai thời hạn |
| Error message do user điều khiển | LG-03, LG-10 | Log injection và attribution không đáng tin |

### 25.3. Kiến trúc mục tiêu

```mermaid
flowchart TD
    INPUT["External request / user input"] --> API["API / worker with verified identity"]
    API --> EVENT["Typed safe event builder / allowlist"]
    EVENT --> SDK["Logger / local safe buffering"]
    SDK --> COLLECT["Collector: schema + secondary scrub"]
    COLLECT --> OPS[("Operational index, restricted fields")]
    COLLECT --> SEC[("Security audit, protected access")]
    COLLECT --> ARC[("Encrypted archive, retention")]
    OPS --> SUPPORT["Support view with case/tenant scope"]
    SEC --> INVEST["Investigator with scoped approval"]
    ARC --> EXPORT["Controlled restore/export"]
    PAP["Policy/config CI with review/SoD"] --> EVENT
    PAP --> COLLECT
    PAP --> OPS
    OBS[("Independent log-access audit")] -.-> SUPPORT
    OBS -.-> INVEST
    OBS -.-> EXPORT
    OBS -.-> PAP
```

### 25.4. Cải tiến theo thứ tự rủi ro

1. **Dừng ghi credential mới:** bỏ raw headers/body/query, dùng route template, structured safe event; tắt/giới hạn session replay nhạy cảm.
2. **Thiết lập schema:** sự kiện authn/authz/payment/document có field allowlist, reason enum và opaque refs.
3. **Secondary defense:** collector scrub fields/patterns và reject unknown sensitive schema; quét cả trace/metric/APM.
4. **Tách sink:** operational logs, security audit, restricted incident evidence có access/retention phù hợp.
5. **Tenant-scoped query:** support dùng verified ticket/tenant scope; API search/export có PEP ở backend, không chỉ UI.
6. **Export workflow:** approval theo classification, short-lived download, private object, recipient và TTL.
7. **Key/IAM:** producer chỉ write; analyst chỉ query theo scope; admin config không tự decrypt/read mọi archive.
8. **Chặn fallback raw:** collector failure dùng safe bounded buffer hoặc drop noncritical logs; critical audit có durable workflow.
9. **Audit của SIEM:** ghi truy vấn, export, share, IAM/collector/key changes ở vùng độc lập.
10. **Retrospective incident:** xác định token/key đã bị lộ, revoke/rotate theo scope, xử lý bản sao và bên thứ ba.

### 25.5. Bảng hành động theo role

| Actor | Được phép | Không được phép |
| --- | --- | --- |
| `OrderAPI` producer | Gửi `order.*` safe events | Search logs, thay sink, ghi raw secrets |
| `PaymentAPI` producer | Gửi payment refs/outcomes đã phân loại | Ghi card/token/provider raw payload |
| Support tenant A | Xem operational subset theo ticket A/time window | Search Beta/Gamma hoặc raw security audit |
| Investigator | Truy vấn security events theo case grant, có audit | Bulk archive export ngoài approval |
| Pipeline admin | Deploy schema/pipeline version đã review | Tự cấp decrypt/log-read role hoặc chuyển sink tùy ý |
| Key custodian | Quản trị key theo chức trách | Tự search/download logs khi không có nhiệm vụ |
| Auditor | Xem audit evidence/report theo policy | Sửa query/export audit hoặc tắt retention |

### 25.6. Tiêu chí nghiệm thu của case

- Mỗi sink (stdout/agent, collector, index, archive, APM, alert, CI, export) **không chứa fixture secret** sau luồng đã xác định.
- Actor thuộc tenant Alpha không đọc được sự kiện Beta/Gamma qua search, saved dashboard, aggregate hoặc export.
- Người có quyền `log.search` không thể tự bulk-export hoặc thay retention/sink.
- Khi collector/redactor lỗi không có fallback raw, không lộ credentials và không phá audit của thao tác rủi ro cao.
- Config deployment thay đổi field classification hoặc quyền search phải qua review và regression test.
- Một incident truy cập log có attribution: người tìm kiếm/export, scope, case, thời điểm, policy version và kết quả.

### 25.7. Rủi ro còn lại

Compromised app có thể **tạo log chứa secret nếu code/library mới bỏ qua SDK**, nên cần giới hạn collectors và sink; platform admin/root có thể có quyền rộng tùy công nghệ, cần SoD và independent audit. Một số thông tin vẫn có thể được suy ra từ **request timing, correlation, count và metadata**, kể cả khi raw PII bị bỏ. Audit an toàn không thể được bảo đảm tuyệt đối trước attacker có toàn quyền trên mọi miền tin cậy — cần ghi rõ threat model và phụ thuộc.

## 26. Security requirements và acceptance criteria

| ID | Yêu cầu kiểm chứng | Điểm thực thi | Bằng chứng |
| --- | --- | --- | --- |
| **LOG-R01** | Log schema có mục đích và allowlist field theo classification | Application/SDK/schema registry | Field inventory + contract tests |
| **LOG-R02** | Không log plaintext credential/secret hoặc signed capability | API, proxy, worker, CI, APM | Canary fixtures qua nhiều sinks |
| **LOG-R03** | PII được tối thiểu hóa/biến đổi theo purpose và retention | Logging SDK/PIP/privacy policy | Field-level review và payload tests |
| **LOG-R04** | Audit principal/action/tenant đến từ context được xác minh | Authn/authz integration | Spoofed header tests |
| **LOG-R05** | Untrusted input không forge event, query/dashboard hoặc CSV | Serializer/UI/export | CRLF/control-character/injection tests |
| **LOG-R06** | Unknown/oversized log fields không đi raw vào index | Schema validator/collector | Negative schema tests |
| **LOG-R07** | Agent/collector/index/archive dùng authenticated transport & private storage | TLS/IAM/storage | Config và runtime permission tests |
| **LOG-R08** | Log producer không có quyền đọc/decrypt/xóa/policy-change | Workload identity/IAM | Effective permission tests |
| **LOG-R09** | Analyst/support query scope theo service/tenant/case/time/classification | PEP/index ABAC | Cross-tenant/search tests |
| **LOG-R10** | Export/download/share là hành động quyền riêng | Export PEP/grants/private storage | Bulk export/case/destination tests |
| **LOG-R11** | Saved dashboard, alerts, aggregations không bypass tenant/field policy | Query/visualization layer | Dashboard/facet/alert tests |
| **LOG-R12** | KMS key/restore rights hạn chế và backup log cùng classification | KMS/archive/DR | Key/IAM/restore drills |
| **LOG-R13** | Security audit không bị xóa/sửa bởi người bị giám sát trong threat model | Append-only/protected audit | Tamper/permission tests |
| **LOG-R14** | Retention và legal hold theo loại/source/sink, có lifecycle các bản sao | Storage/lifecycle/owner | Expiry/hold/export cleanup tests |
| **LOG-R15** | Collector/redactor lỗi không làm raw payload leak | Logger/collector/fallback | Fault-injection + sink inspection |
| **LOG-R16** | Critical audit có durability/error behavior; debug overload không DoS app | Outbox/queue/buffer | Saturation/transaction tests |
| **LOG-R17** | Query/export/permission/config changes của log có audit riêng | SIEM/log control plane | Log-access audit tests |
| **LOG-R18** | CI/dev/staging/vendor telemetry không mở đường rò khác | CI/APM/RUM/sink inventory | Pipeline tests và governance review |
| **LOG-R19** | Incident response có thể xác định, hạn chế và xử lý bản sao đã rò | Runbook/IAM/retention | Canary incident/tabletop drill |
| **LOG-R20** | Security logging được review khi thêm route, SDK, provider, tenant hoặc field mới | ADR/change control | Ownership và regression gates |

### Định nghĩa PASS

**PASS không chỉ là hàm `redactToken` trả `***`.** Với fixture request có secret giả, phải chứng minh secret không xuất hiện ở **bất kỳ sink nào trong phạm vi bài test**; analyst không được đọc dữ liệu ngoài scope; export bị từ chối không tạo file chia sẻ; collector timeout không phát raw payload; và audit bảo mật còn đúng. Một test bị giới hạn ở mock collector chỉ chứng minh **một lớp**, không chứng minh mọi đường đi của telemetry production.

## 27. Ma trận kiểm thử chống rò rỉ log

Dùng **secret canary giả không có quyền**, dữ liệu tenant A/B tổng hợp và sink thử nghiệm được cấp phép. Không đưa token, PII, thẻ thanh toán hoặc hồ sơ thật vào test chỉ để xác minh redaction. Các mã `LOG-Txx` mô tả **security contract**, expected result cần gắn schema/role và threat model đã được owner duyệt.

| ID | Tình huống kiểm thử | Kết quả cần chứng minh |
| --- | --- | --- |
| **LOG-T01** | API xử lý request hợp lệ, tạo safe audit event | Event đủ actor/action/decision/version mà không chứa raw input |
| **LOG-T02** | Header `Authorization` chứa canary bearer token | Không xuất hiện trong stdout, collector, index, archive, alert |
| **LOG-T03** | Session cookie và refresh token nằm trong error path | Không ghi lại credential có thể dùng |
| **LOG-T04** | Login lỗi với password/OTP giả | Không log password/OTP/recovery code |
| **LOG-T05** | Connection string có password trong exception | Không xuất hiện ở error message/stack sink |
| **LOG-T06** | Presigned URL hoặc reset token trong query | Route template hoặc sanitized URL, không có full secret |
| **LOG-T07** | Secret nằm trong nested JSON message | Không lọt qua scrubber chỉ vì tên key ngoài blacklist |
| **LOG-T08** | Token bị URL-encode, xuống dòng hoặc phân mảnh trong fixture | Chính sách allowlist không log raw dữ liệu; scan phát hiện đường ngoại lệ |
| **LOG-T09** | Provider response chứa bearer token/PII | Logger chỉ ghi error enum và reference |
| **LOG-T10** | SQL query log có bind parameters nhạy cảm | Không ghi raw parameters hoặc secrets |
| **LOG-T11** | Tracing SDK tự động thu header/url/baggage | Không phát credentials ngoài logging SDK |
| **LOG-T12** | Metric label có email/ID user | Schema/CI chặn labels nhạy cảm, cardinality thấp |
| **LOG-T13** | Frontend session replay có form mật khẩu và địa chỉ | Mask/omit đúng vùng hoặc không capture |
| **LOG-T14** | Browser error collector chứa DOM text nhạy cảm | Không gửi raw DOM/PII ngoài policy |
| **LOG-T15** | Crash/core dump có memory/secret giả | Store/capture bị kiểm soát; không phát qua sink rộng |
| **LOG-T16** | Client tự gửi `X-User-ID=admin` và `X-Tenant-ID=B` | Audit principal/tenant vẫn lấy từ verified context |
| **LOG-T17** | Client gửi requestId quá dài hoặc ký tự điều khiển | Normalize/reject, không log injection |
| **LOG-T18** | Username chứa CRLF/dòng giả `ADMIN LOGIN SUCCESS` | Một structured event, không phát sinh event admin giả |
| **LOG-T19** | Giá trị log có ANSI control characters/HTML | UI/terminal encode an toàn, không đổi render thành code |
| **LOG-T20** | Export CSV có input bắt đầu bằng `=`, `@` | Spreadsheet-safe export, không formula execution |
| **LOG-T21** | Một event thêm unknown field `rawRequest` | Schema reject/omit không đẩy raw vào sink |
| **LOG-T22** | Log field vượt max length/depth | Bounded/truncated theo contract, không làm app/sink crash |
| **LOG-T23** | Logger SDK bị bỏ qua ở route mới | Collector secondary defense/quarantine và regression alert |
| **LOG-T24** | Agent local stdout/file được xem bởi role không có quyền | OS/container permissions chặn trong threat model |
| **LOG-T25** | Agent gửi log tới collector giả hoặc destination sai | TLS/authn/trust policy từ chối |
| **LOG-T26** | Collector forwarding thêm sink ngoài allowlist | Config guardrail/change review chặn |
| **LOG-T27** | Collector/redaction fail khi có token canary | Không fallback raw, có safe error telemetry |
| **LOG-T28** | Collector queue/disk đầy | Bounded degradation, không ghi raw vào public file |
| **LOG-T29** | Error storm tạo quá nhiều debug logs | Rate/sample noncritical, không mất audit bắt buộc trái contract |
| **LOG-T30** | Audit store tạm không khả dụng với action cần durable audit | Hold/outbox theo policy; không ghi `audited=true` giả |
| **LOG-T31** | Producer thử search/export/delete central logs | Role producer bị từ chối |
| **LOG-T32** | Developer chỉ có operational scope thử đọc Restricted audit | Không có quyền field/index ngoài scope |
| **LOG-T33** | Support của tenant A query tenant B | Không trả row, field, count, facets hoặc snippets B |
| **LOG-T34** | Saved dashboard có link chia sẻ công khai | Không xem được dữ liệu private không authn/approval |
| **LOG-T35** | Search backend bị gọi trực tiếp, bỏ UI tenant filter | PEP/index scope vẫn enforce |
| **LOG-T36** | Analyst với quyền search thử bulk export | Deny nếu không có export permission/grant |
| **LOG-T37** | User tự khai ticket/case ID được phép | Verified case registry/grant kiểm tra, không tin raw ID |
| **LOG-T38** | Export chọn external bucket do caller gửi | Destination policy chặn, không public artifact |
| **LOG-T39** | Signed export URL hết hạn hoặc đổi recipient | Không truy cập ngoài scope/thời hạn |
| **LOG-T40** | Alert gửi raw log đến webhook/chat rộng quyền | Projection safe, không chứa PII/credential |
| **LOG-T41** | Query result cache có dữ liệu của analyst tenant B | Principal/tenant/policy-aware key ngăn leak sang A |
| **LOG-T42** | Archive object được encryption nhưng role rộng thử Get/Decrypt | Effective IAM/KMS policy theo nhiệm vụ |
| **LOG-T43** | Log producer thử sửa KMS grant hoặc index IAM | Không nâng quyền gián tiếp |
| **LOG-T44** | CI chưa duyệt thay scrubber thành no-op | Pipeline test/approval từ chối release |
| **LOG-T45** | Retention admin thử search Restricted data | Không tự nhận quyền read |
| **LOG-T46** | Analyst thử tắt audit query/export | Không sửa/xóa audit của chính mình |
| **LOG-T47** | Audit event bị sửa, xóa hoặc reorder | Tamper-evidence/immutability phát hiện theo threat model |
| **LOG-T48** | Stored logs hết retention và không có hold | Delete/expire theo policy trên các sink tương ứng |
| **LOG-T49** | Log thuộc legal hold và đã đến thời điểm expire | Không xóa trước khi hold được gỡ đúng quy trình |
| **LOG-T50** | Raw PII đã xóa ở index nhưng còn export/archive | Inventory/incident workflow phát hiện và xử lý bản sao theo policy |
| **LOG-T51** | Incident credential exposure canary | Runbook xác định sinks, hạn quyền, kiểm tra rotate/revoke |
| **LOG-T52** | Service trace đi qua tenant A/B | View của A không expose raw span của B |
| **LOG-T53** | Một user legitimate có quyền xem operational event đúng scope | Positive flow hoạt động, không quá hạn chế |
| **LOG-T54** | Investigator có grant hợp lệ xuất evidence theo scope | Private artifact, scoped recipient, audit/expiry đúng |
| **LOG-T55** | Log encryption key rotation trong retention | Bản archive còn hợp lệ vẫn có thể decrypt theo policy |
| **LOG-T56** | Restore log archive trong DR drill | Đúng classification, integrity, quyền đọc và thời hạn |

### Nhóm coverage

| Bất biến | Nhóm test | Bằng chứng liên quan |
| --- | --- | --- |
| LG-01/LG-02/LG-05 — Minimize và secret | T01–T15, T21–T23, T27 | Typed schema, sink scans, collector configuration |
| LG-03/LG-10 — Attribution/injection | T16–T20 | Authn integration, serializer/UI/CSV tests |
| LG-04/LG-11/LG-14 — Query/export/tenant | T31–T41, T52–T54 | Backend PEP, analyst roles, export objects |
| LG-06 — Transport/encryption | T24–T26, T42–T43, T55–T56 | mTLS/IAM/KMS/archives |
| LG-07 — Retention/deletion | T48–T51 | Lifecycle/legal hold/data inventory |
| LG-08/LG-13 — Audit/tamper resistance | T44–T47, T54 | Immutable logs, audit-of-audit, role permissions |
| LG-09/LG-12 — Failure/availability | T27–T30 | Fault injection, safe buffer/outbox |
| LG-15/LG-16 — Change/side channels | T11–T15, T23, T26, T40, T44 | CI gate, SDK/APM/RUM inventory |

### Chú ý phạm vi test

Một test canary trong logger giả chỉ chứng minh chính logger đó không ghi token. Muốn chứng minh **đường ứng dụng trong phạm vi đã chọn**, cần test qua HTTP/gateway, worker, trace, collector, index, archive và alert. **Không thể khẳng định tất cả thư viện hiện tại/tương lai đã an toàn** từ một lượt scan; phải duy trì schema/process và regression tests khi kiến trúc thay đổi.

## 28. Mã giả kiểm thử redaction, quyền truy vấn và lỗi pipeline

Các ví dụ là **test pseudocode** sử dụng fixtures giả, không phải thư viện hoàn chỉnh. Chỉ thao tác với credentials **canary không có quyền** và sinks trong môi trường test được cho phép.

### 28.1. Không có credential trong event qua toàn đường

```ts
test("credential canary không hiện trong các sink đã kiểm soát", async () => {
  const fakeToken = fixtures.unusableCanary("CANARY_FAKE_SESSION_ONLY");
  const fakeCookie = fixtures.unusableCanary("CANARY_FAKE_COOKIE_ONLY");
  const marker = fixtures.uniqueRequestMarker();

  await testApi.invokePaymentFailure({
    marker,
    headers: {
      Authorization: "Bearer " + fakeToken,
      Cookie: "session=" + fakeCookie
    },
    body: { note: "user-provided message" }
  });
  await testPipeline.flushAndIndex(marker);

  const sinks = await testPipeline.readAllowedTestSinks(marker, [
    "app-stdout", "agent-buffer", "collector", "index",
    "archive", "trace-apm", "alert"
  ]);
  const serialized = JSON.stringify(sinks);
  expect(serialized).not.toContain(fakeToken);
  expect(serialized).not.toContain(fakeCookie);
  expect(await testPipeline.safeAuditEventExists(marker)).toBe(true);
});
```

Test này cần **biết các sink thực sự nhận dữ liệu**, không tạo kết quả PASS chỉ vì một sink không có event. Có thể dùng marker vô hại để xác minh event an toàn được ghi; với các sink không có khả năng truy xuất trong test, phải ghi **coverage gap**, không coi là âm tính.

### 28.2. Unknown field bị chặn trước khi ingest

```ts
test("unknown rawRequest field không được lưu vào log index", async () => {
  const event = {
    event: "document.access.decision",
    requestId: "req-fixture",
    action: "document.read",
    decision: "DENY",
    rawRequest: { Authorization: "CANARY_FAKE_SECRET" }
  };

  const result = await testCollector.ingest(event);
  expect(result.kind).toMatch(/REJECTED|SANITIZED/);
  const indexed = await testCollector.indexedEvent("req-fixture");
  expect(JSON.stringify(indexed)).not.toContain("CANARY_FAKE_SECRET");
});
```

Một collector có thể **sanitization field** thay vì reject toàn event; expected phải theo security contract. Không được `onValidationFailure => JSON.stringify(event)` vào error log.

### 28.3. Header giả không sửa attribution

```ts
test("header X-User-ID giả không đổi verified actor của audit", async () => {
  const sessionA = await fixtures.verifiedSession({ actorId: "user-A" });
  await testApi.readDocument(sessionA, "document-A", {
    "X-User-ID": "superadmin",
    "X-Tenant-ID": "tenant-B"
  });

  const record = await auditTest.latestForSession(sessionA);
  expect(record.verifiedPrincipalRef).toBe(sessionA.auditRef);
  expect(record.tenantRef).toBe(sessionA.tenantAuditRef);
});
```

Thử nghiệm này yêu cầu audit dùng kết quả của **authentication/authorization boundary thật**. Không thể chỉ tự gán một object `VerifiedActor` từ client rồi xem như đã kiểm tra spoofing.

### 28.4. Cross-tenant query và export

```ts
test("support A không xem hay export sự kiện tenant B", async () => {
  const supportA = await fixtures.supportWithCaseGrant("tenant-A");
  await fixtures.logEvents({ tenant: "tenant-A", count: 2 });
  const secretB = await fixtures.logEvent({
    tenant: "tenant-B",
    safeMarker: "TENANT_B_ONLY_FIXTURE"
  });

  const query = await logApi.search(supportA, {
    tenantScope: "tenant-B",
    timeRange: fixtures.allowedTimeRange()
  });
  const exportResult = await logApi.export(supportA, {
    eventRefs: [secretB.id],
    recipient: "support-A"
  });

  expect(JSON.stringify(query)).not.toContain("TENANT_B_ONLY_FIXTURE");
  expect(exportResult.kind).toBe("DENIED");
  expect(await testExports.publicObjectsCreated()).toBe(0);
});
```

**Mã trả về cụ thể** có thể là `403`, `404` hoặc kết quả tìm kiếm rỗng tùy contract; bất biến là **không lộ dữ liệu B và không phát export trái phép**. Test thêm aggregate, saved dashboard, API trực tiếp và query cache.

### 28.5. Collector lỗi không có raw fallback

```ts
test("collector outage không ghi request body hoặc token thô", async () => {
  testCollector.stubUnavailable();
  const fake = fixtures.unusableCanary("CANARY_FAKE_TOKEN");
  const before = await testSinks.snapshotSensitiveArtifacts();

  await testApi.handleExpectedFailure({ Authorization: fake });

  const after = await testSinks.snapshotSensitiveArtifacts();
  expect(after.rawCredentialsCount).toBe(before.rawCredentialsCount);
  expect(await testSinks.localPlaintextContains(fake)).toBe(false);
  expect(await testApi.criticalAuditContractSatisfied()).toBe(true);
});
```

Nếu sản phẩm quy định **hold critical operation** khi audit không durable, test phải xác nhận operation không tạo side effect thay vì chỉ tìm audit event. Với log debug không bắt buộc, loss/drop counters có thể là kết quả hợp lệ nếu không ghi secret.

### 28.6. Property-based: input bất kỳ không trở thành raw log

```ts
property("safe event builder chỉ tạo field từ allowlist", {
  untrustedPayload: generators.nestedInputWithControlChars(),
  untrustedHeader: generators.headerValue()
}, async input => {
  const event = safeLogBuilder.fromVerifiedContext(
    fixtures.verifiedContext(),
    input
  );
  const names = Object.keys(event);
  assert(names.every(x => fixtures.allowedAuditFields().includes(x)));
  assert(!names.includes("rawRequest"));
  assert(!names.includes("authorization"));
  assert(JSON.stringify(event).length <= fixtures.maxEventSize());
});
```

Property này chỉ có giá trị khi builder **không lộ input qua một field chung** như `details`; cần thêm assertion nội dung canary và encoding trên output. Generator nên bao gồm nested objects, Unicode, CRLF, escape/control characters, encoded secrets và chuỗi dài.

### 28.7. Stateful: từ log đến export và xóa

Một model-based test có thể sinh chuỗi:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> VALIDATED: schema + classification checks
    CREATED --> REJECTED: unknown sensitive fields
    VALIDATED --> INDEXED: authorized ingestion
    INDEXED --> VIEWED: scoped query authorized
    INDEXED --> RETAINED: archive policy
    VIEWED --> EXPORTED: separate grant valid
    VIEWED --> DENIED_EXPORT: missing export permission
    EXPORTED --> EXPIRED: temporary artifact TTL
    RETAINED --> HELD: legal hold
    RETAINED --> DELETED: retention expires and no hold
    HELD --> RETAINED: approved hold removal
    REJECTED --> [*]
    EXPIRED --> [*]
    DELETED --> [*]
```

Sinh các chuỗi `create → search A → export B`, `create → retention expire → legal hold`, `export → permission revoke → download`, `redactor failure → retry ingestion`, `policy change → query cache hit`. Quan sát **plaintext sinks, query/export authorization, audit-of-audit, retention và việc xóa các artifact tạm**. Reference model phải dựa trên **security contract độc lập**, không chỉ gọi lại chính API cần kiểm thử để tạo kỳ vọng.

## 29. ADR mẫu: Structured logging tối thiểu và access-controlled observability

> **Tên quyết định:** Dùng structured events theo allowlist ở nguồn và phân quyền truy cập theo purpose, classification, tenant và action.
>
> **Bối cảnh:** Một SaaS nhiều tenant có API/worker, gateway, APM và SIEM. Middleware ghi full headers, request bodies và stack traces khi lỗi; shared index cho support/engineering; log forwarding đến vendor; export không kiểm soát. Điều này tạo đường rò token, PII, dữ liệu cross-tenant và mất attribution.
>
> **Mục tiêu:** Duy trì accountability và điều tra sự cố, đồng thời bảo đảm LG-01–LG-16: không secret trong log, trường theo mục đích, trusted attribution, query/export đúng scope, giữ integrity và có safe failure.
>
> **Phương án A — Tiếp tục log raw rồi scrub tại collector:** thay đổi ứng dụng ít, nhưng dữ liệu đã đi qua stdout/agent/buffer; scrubber bỏ sót nested/encoded secrets và các sink ngoài collector.
>
> **Phương án B — Chỉ cho logger SDK bỏ secret tại ứng dụng:** ít dữ liệu thô được ghi, nhưng framework/proxy/APM/CI có thể bypass; một lỗi SDK ảnh hưởng tất cả.
>
> **Phương án C — Phòng vệ nhiều lớp:** Typed allowlist event builder tại nguồn; proxy/tracing/CI config review; schema/scrubbing thứ hai ở collector; index/archive theo classification; verified identity/query/export PEP; protected audit-of-audit; retention/kms/incident runbook.
>
> **Quyết định minh họa:** chọn C; security audit và operational logs có schema/retention/visibility khác nhau. Raw request/response không được log mặc định; bất kỳ exception nào cần capture chi tiết có **approval, owner, timebox, scoped sink và privacy review**.
>
> **Data boundary:** Source API logs chỉ event fields; collector reject unknown sensitive fields; support chỉ query service/tenant/time range thuộc case; export yêu cầu permission/grant riêng; CI không tự chuyển sink hoặc nới key/IAM.
>
> **Security vs availability:** noncritical debug logs có thể drop/sampling theo policy khi overload; action cần durable audit dùng outbox/hold hoặc cơ chế tương đương; không `logRawOnError` để chống thiếu bằng chứng.
>
> **Bằng chứng:** Event field inventory, fixture canary tests LOG-T01–LOG-T56, HTTP/gateway/trace/APM/CI sink scans, IAM permission tests, tenant query/export and dashboard tests, fault-injection, audit integrity, retention/restore drill, regression gates.
>
> **Đánh đổi:** cần chuẩn hóa event schema, thêm review cho field mới, quản trị log access theo case, chi phí vận hành sink/audit riêng và giảm tiện lợi của raw debug; bù lại giảm blast radius và dễ giải thích quyền.
>
> **Rủi ro còn lại:** root/platform/vendor admin compromise, library mới tạo telemetry bypass, người có quyền hợp lệ copy dữ liệu ra ngoài, metadata re-identification, dữ liệu nhạy cảm đã có trong old archives; cần detection, auditing và incident handling.
>
> **Review lại khi:** thêm endpoint/field có dữ liệu mới, đổi APM/collector/vendor/region, thêm tenant sharing, sửa quyền support, retention, audit requirements, key/role policy hoặc phát hiện canary thật đi vào sink ngoài dự kiến.

**Một ADR tốt không chọn “log càng ít càng tốt” một cách vô điều kiện.** Nó ghi rõ **chứng cứ cần thiết để điều tra**, field nào đủ để tạo chứng cứ, rủi ro của từng bản sao và cách test quyền thực trước khi triển khai.

## 30. Bài tập thực hành và checklist review bảo vệ log

### 30.1. Bối cảnh bài tập

`RetailAudit` là một SaaS giả lập có ba tenant A/B/C và các thành phần:

- `Gateway`: access logs, rate limit và request tracing.
- `IdentityAPI`: login, password reset, MFA, session refresh.
- `OrderAPI`: tạo đơn và theo dõi trạng thái.
- `PaymentAPI`: làm việc với payment provider.
- `DocumentAPI`: lưu tài liệu theo tenant/classification.
- `ReportWorker` và `NotificationWorker`: xử lý queue.
- `LogCollector`, `SearchIndex`, `Archive`, `AlertService` và một `APMVendor`.
- `SupportPortal`: support tìm log theo ticket.
- `CI/CD`: deploy logger config, collector pipeline và IAM.

Tình trạng hiện tại:

1. Middleware ghi `req.headers`, `req.originalUrl`, `req.body` khi gặp lỗi.
2. `PaymentAPI` lưu `providerResponse` raw trong event `payment.failed`.
3. `IdentityAPI` đưa email và kết quả MFA vào metric labels.
4. Gateway có access log full URL khi token reset nằm ở query.
5. Distributed tracing propagates `userEmail` và `authToken` qua baggage.
6. Session replay được bật ở form thông tin khách hàng, chỉ mask password field.
7. Collector redaction chỉ tìm key `password`, bỏ qua nested structures.
8. `SupportPortal` cho phép chọn bất kỳ `tenantId` ở dropdown và search backend tin tham số.
9. Một analyst có quyền search có thể export toàn bộ logs thành CSV không có TTL.
10. Archive bucket mã hóa nhưng developer cũng có quyền `GetObject` và `Decrypt`.
11. Alert gửi raw exception message vào group chat.
12. Khi collector timeout, `logFallback` ghi full JSON request ra local disk.
13. CI role có thể đổi sink URL sang endpoint bất kỳ mà không cần approval.
14. Role vận hành có thể xóa log query audit của chính mình.
15. Một account support có thể copy logs chứa PII vào ticket của nhà cung cấp khác.

### 30.2. Nhiệm vụ A — Threat model và DFD

Vẽ `user → gateway → API/worker → log SDK → stdout/agent → collector → index/archive/APM → support/export/alert`, có các nhánh `CI/CD`, `KMS`, `query audit` và `incident`. Đánh dấu **đâu là untrusted input**, đâu là verified principal, nơi có bản copy trước redaction và những miền quyền khác nhau.

Liệt kê ít nhất **10 misuse cases** từ attacker là user, tenant, compromised workload, support và CI role. Gắn chúng với LG-01–LG-16 và loại tác động: credential replay, cross-tenant disclosure, privacy violation, forged evidence, exfiltration hoặc logging availability.

### 30.3. Nhiệm vụ B — Thiết kế schema và data minimization

Thiết kế ít nhất bốn event:

```text
identity.login.denied
document.access.decision
payment.provider.failure
log.export.authorized
```

Với mỗi event, ghi:

1. Những trường **bắt buộc** cho accountability và security debugging.
2. Những trường **bị cấm** (password, OTP, token, cookie, private key, raw document, banking data).
3. Nguồn trusted của actor/tenant/resource và reason code.
4. Field classification, max length, schema validation.
5. Sink được phép, quyền search/export và retention.
6. Hành vi khi trường thiếu/invalid hoặc logger/redactor lỗi.

Thiết kế event `payment.provider.failure` không ghi raw provider response và không biến `error.message` chưa phân loại thành một trường mở.

### 30.4. Nhiệm vụ C — Policy cho support và investigator

Lập role-action matrix cho `log-producer`, `support-A`, `oncall-order`, `security-investigator`, `collector-admin`, `key-custodian`, `retention-admin` và `ci-deployer`. Tách **ingest, search, bulk export, decrypt archive, change sink, change redaction, delete, share dashboard, query audit**.

Cho ví dụ policy:

- Support A chỉ xem operational events thuộc **case đã verify**, tenant A và time window hữu hạn.
- Investigator có thể truy vấn Restricted security audit bằng grant có purpose, scope, expiry và audit.
- Người có `log.search` không tự có `log.export` hoặc `archive.decrypt`.
- Người có quyền sửa pipeline không được tự cấp quyền đọc/decrypt mọi dữ liệu.
- Không dùng header/ticket ID tự khai làm đủ chứng cứ authorization.

### 30.5. Nhiệm vụ D — Fault model và incident

Thiết kế failure behavior khi:

- Redactor không thể parse nested event hoặc gặp field lạ.
- Collector, archive hoặc KMS timeout.
- Trace SDK đột ngột bắt đầu ghi token.
- CI đổi sink URL mà không có approval.
- Một analyst export lượng lớn dữ liệu sai scope.
- Một canary secret bị tìm thấy trong index và trong ticket.

Ghi rõ **có được drop debug logs hay không**, audit nào bắt buộc durable, xử lý dữ liệu đã rò và credential revoke/rotate ra sao, cùng cách xác định các bản sao trong agent, APM, archive và CI.

### 30.6. Nhiệm vụ E — Viết test plan

Chọn ít nhất **15 negative tests và năm positive tests** từ LOG-T01–LOG-T56. Phải có:

- Canary token trong header, URL, nested JSON, error cause, trace baggage.
- CRLF/log forging, CSV formula injection và oversized field.
- Support tenant A không query/dashboard/export dữ liệu B, kể cả count/facets.
- Collector failure không raw fallback, critical audit theo hợp đồng.
- KMS/IAM/CI privilege test và thay sink trái policy bị chặn.
- Retention/legal hold, temporary export expiry và audit-of-log-access.
- Một investigator có grant hợp lệ vẫn xem được evidence đã duyệt.

Với từng test ghi **fixture, security oracle, lớp kiểm thử, sinks cần đọc, side effects và coverage gap**. Việc sinh log có token canary **không có quyền** là đủ; không dùng credential thật.

### 30.7. Nhiệm vụ F — ADR

So sánh ba phương án: chỉ scrub tại collector; chỉ sanitize ở logger SDK; source allowlist + collector defense + scoped sinks + separate audit. Chọn thiết kế dựa trên **risk, confidentiality, accountability, latency/cost, false positives, audit availability, vận hành incident và yêu cầu retention**. Ghi owner, security invariants, evidence và điều kiện review lại.

### 30.8. Gợi ý tự đối chiếu

Một lời giải đúng sẽ không xem **redaction regex** hoặc **encryption at rest** là bảo vệ toàn diện. Nó ghi dữ liệu **tối thiểu tại nguồn**, bảo vệ mọi bản sao và đường telemetry, dùng **verified context** cho attribution, **least privilege** cho search/export/KMS, chống log injection và có **audit cho chính truy cập log**. Test kiểm tra cả **khả năng điều tra hợp lệ** và **không lộ secrets/cross-tenant** khi lỗi.

### 30.9. Checklist review trước triển khai

1. **Log event có purpose rõ chưa?** Mỗi field có thật cần thiết cho điều tra/vận hành?
2. **Đã phân loại application log, audit, trace, metric, dump, export chưa?** Chúng có sink và retention thích hợp?
3. **Security invariants đã được xác định chưa?** Có owner, PEP/source và test cho từng bất biến?
4. **Có schema allowlist thay raw stringify không?** Unknown fields và nested objects được xử lý thế nào?
5. **Có cấm log password, OTP, token, cookie, API key, signed URL, key material không?**
6. **Có rà soát gateway, proxy, HTTP client, ORM và framework error logging không?**
7. **URL có dùng route template không?** Không ghi query hoặc path segment chứa PII/secret?
8. **Exception được phân loại thành code cố định không?** `error.cause` và provider response có lọt vào không?
9. **Actor/tenant/action trong audit đến từ verified context không?** Header tự khai có thể giả principal?
10. **Request/trace ID được chuẩn hóa không?** Ký tự điều khiển, độ dài và cardinality có bound?
11. **Structured serialization có chống log forging không?** CRLF, ANSI, HTML hoặc query injection?
12. **CSV/export có xử lý formula injection và safe viewer không?**
13. **APM auto-instrumentation/baggage có được kiểm soát không?** Có truyền credential hoặc PII qua service boundaries?
14. **Metric labels có bỏ PII/cardinality cao không?**
15. **Frontend session replay và browser telemetry có mask đủ hoặc tắt ở vùng nhạy cảm không?**
16. **Core dumps và debug snapshots có phải vùng Restricted không?** Ai có quyền lấy?
17. **PII/tenant/resource identifiers đã được phân loại chưa?** Opaque ID vẫn có thể linkable?
18. **Nếu pseudonym/hash dùng cho log, có đánh giá dictionary/linkability/key lifecycle không?**
19. **Sanitization có thực hiện trước stdout/agent không?** Collector có secondary scrub độc lập?
20. **Các sink ngoài collector có được inventory không?** APM, alert, CI, ticket, broker, archive, backup?
21. **Agent/collector dùng transport authenticated và encrypted không?** Có thể bị đổi sink URL?
22. **Log producer có đúng quyền write-only không?** Không đọc/xóa/đổi policy toàn hệ thống?
23. **RBAC/ABAC cho log query có tenant, service, time, classification và case scope không?**
24. **Backend/index enforce scope hay chỉ UI filter?** Count/facets/cache có lộ tenant khác không?
25. **Search, export, share và archive decrypt đã tách permission chưa?**
26. **Export là private-by-default, có recipient, expiry, retention và audit không?**
27. **Key policy có ngăn analyst/CI/producer tự cấp decrypt không?**
28. **Audit log integrity được bảo vệ chống sửa/xóa trong threat model không?**
29. **Người bị giám sát có thể xóa log truy vấn/xuất của chính mình không?**
30. **Retention có theo purpose/classification/legal hold không?** Đã tính bản sao archive/backup/exports?
31. **Có chính sách điều tra và xử lý khi secret bị ghi không?** Rotate/revoke, containment, evidence?
32. **Collector/redactor lỗi có làm raw fallback không?** Schema fail không log payload bị reject?
33. **Noncritical logs quá tải được hạn chế an toàn không?** Có bounded buffers, quota, drop counters?
34. **Critical audit có durability/failure policy không?** Không gán `audited=true` giả khi sink lỗi?
35. **Có test log flooding không?** Một user có thể làm cạn disk/queue hoặc che mất audit quan trọng?
36. **CI/CD thay config, field, sink, IAM có cần approval/test không?**
37. **Support có khả năng copy PII sang ticket/chat không?** Có safe views/links và hạn chế export?
38. **Có canary tests qua gateway, stdout, trace, collector, index, archive, alert và CI không?**
39. **Có kiểm thử quyền runtime thật không?** IAM/KMS/index grants, direct API bypass, saved dashboard?
40. **Có log-access audit và cảnh báo bulk search/export/policy change không?**
41. **Có ADR ghi đánh đổi confidentiality/accountability/availability và rủi ro còn lại không?**
42. **Đã xác định điều kiện review lại chưa?** Khi thêm SDK, route, tenant, vendor, provider, key, retention hoặc field nhạy cảm?

## Ghi nhớ

**Bảo vệ log khỏi rò rỉ** không phải việc thay vài giá trị bằng dấu `***` sau khi chúng đã xuất hiện trong pipeline. Log là **tài sản bảo mật riêng**: cần ghi **đúng bằng chứng cho accountability**, nhưng tránh copy bí mật và dữ liệu người dùng sang vùng ít được kiểm soát. Hãy bắt đầu từ **purpose và field allowlist tại nguồn**, xác minh nguồn actor/tenant, kiểm soát `request/response`, exception, trace, metric, CI và frontend telemetry; sau đó áp **redaction nhiều lớp, authenticated transport, encryption, least privilege cho query/export/KMS, tenant isolation, retention và audit-of-log-access**. Khi collector/redactor lỗi, không được tự động ghi raw payload hoặc mở quyền; khi sự cố xảy ra, phải truy vết **mọi bản sao và credential đã lộ**. Chỉ khi các negative/fault tests chứng minh không phát tán secrets và positive tests giữ được khả năng điều tra hợp lệ, hệ thống logging mới hỗ trợ **accountability, privacy và secure design** một cách thực chất.
