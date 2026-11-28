# Đã log quyết định: checklist production cho audit phân quyền

## 1. Mục tiêu bài học

Trong chương **Checklist production** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mục **“Đã log quyết định”** yêu cầu hệ thống chứng minh được rằng mỗi quyết định phân quyền quan trọng đã được **đánh giá, thực thi và ghi nhận** với đủ ngữ cảnh để điều tra, giám sát và kiểm tra tuân thủ. Việc máy chủ in ra một dòng `HTTP 403`, hay gateway đã có access log, **chưa đủ** để kết luận hệ thống đã log quyết định authorization.

Phân quyền trong module dựa vào **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Bài này nối RBAC, ABAC, quyền theo object/tenant, thực thi ở server, policy management và kiểm thử bảo mật với khả năng **truy vết quyết định** ở production. Authentication xác định danh tính; authorization quyết định có được truy cập hay không; audit giúp trả lời **vì sao quyết định đó được thực thi**, bằng policy nào và có tác dụng nghiệp vụ gì.

Sau bài học, người học có thể:

- Phân biệt **request/access log**, **authentication event**, **authorization decision event**, **enforcement event** và **domain audit event**.
- Thiết kế bản ghi quyết định có cấu trúc với subject, action, resource, tenant, policy version, effect, reason code và correlation ID.
- Ghi nhận cả **PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE** theo hợp đồng policy và các lỗi đánh giá quyền; không nhầm timeout với từ chối hợp lệ.
- Tổ chức logging tại các ranh giới đáng tin cậy (PEP/PDP), liên kết quyết định với kết quả thực thi và tránh ghi trùng sai ngữ nghĩa.
- Bảo vệ audit khỏi lộ token, secret, PII, thông tin nhạy cảm về tài nguyên hoặc bị thay đổi/xóa trái phép.
- Xác định yêu cầu độ tin cậy, lưu trữ, giám sát, cảnh báo, thời gian lưu và cách xử lý khi pipeline log lỗi.
- Viết **integration tests** kiểm tra bản ghi log thật sự tồn tại, đúng nội dung và không làm lộ dữ liệu.

**Tiêu chí đạt ở production:** đối với mỗi nhóm hành động được chính sách yêu cầu audit, có bằng chứng kiểm thử và dữ liệu vận hành cho thấy các quyết định allow/deny/error được log đủ thuộc tính cần thiết, có thể đối chiếu tới request và tác động thực tế, được bảo vệ và có người chịu trách nhiệm khi việc ghi log thất bại.

## 2. “Đã log quyết định” nghĩa là gì?

Giả sử user Alice gọi `PATCH /api/tenants/tenant_A/documents/doc_A1`. Alice có access token hợp lệ, nhưng quyền cập nhật còn phụ thuộc role, membership tenant, ownership, trạng thái locked, classification và scope. Đường xử lý có thể như sau:

~~~mermaid
flowchart TD
    REQ[HTTP request] --> AUTHN[Xác thực token / session]
    AUTHN -->|Không hợp lệ| AUTHFAIL[Authentication failure event]
    AUTHN -->|Hợp lệ| LOAD[Server tải resource và thuộc tính tin cậy]
    LOAD --> PDP[PDP: evaluate subject / action / resource / context]
    PDP --> DEC[Authorization decision event]
    DEC --> PEP{PEP thực thi quyết định}
    PEP -->|PERMIT| SERVICE[Service / DB / queue]
    PEP -->|DENY| BLOCK[Chặn, không có side effect trái phép]
    PEP -->|Lỗi đánh giá quyền| FAIL[Chặn và xử lý lỗi an toàn]
    SERVICE --> EFFECT[Domain outcome / audit liên quan]
    BLOCK --> AUDIT[(Audit pipeline)]
    FAIL --> AUDIT
    DEC --> AUDIT
    EFFECT --> AUDIT
~~~

**Điểm phân biệt:**

| Loại log/event | Câu hỏi trả lời | Ví dụ | Không thay thế được |
| --- | --- | --- | --- |
| **Access log** | Request đến đâu, status/latency bao nhiêu? | `PATCH /documents/{id} → 403` | Policy nào từ chối; role/tenant nào có hiệu lực |
| **Authentication event** | Danh tính/token/session có xác thực thành công không? | `invalid_audience` hoặc `principal_verified` | Quyền làm action trên object |
| **Authorization decision event** | Policy trả kết quả gì và vì sao? | `DENY / OWNER_MISMATCH / policy=v14` | PEP có thực sự chặn ghi dữ liệu không |
| **Enforcement event** | PEP áp dụng quyết định như thế nào? | `blocked / HTTP 403` | Tác vụ nghiệp vụ phía sau đã thành công hay thất bại |
| **Domain audit event** | Tài nguyên thực tế thay đổi ra sao? | `DocumentUpdated / owner=alice` | Quyết định cấp quyền cho sự thay đổi |
| **Infrastructure audit** | Workload gọi cloud/database API nào? | Object storage `GetObject` | Quyền user ứng dụng đối với doc cụ thể |

Trong hệ thống nhỏ, quyết định và việc thực thi có thể được ghi **trong cùng một event đã chuẩn hóa**, miễn là event chứa đúng sự thật. Trong kiến trúc PDP và PEP ở hai dịch vụ khác nhau, log từ PDP có thể biểu diễn **kết quả đánh giá**, còn PEP cần ghi hoặc cung cấp bằng chứng **đã áp dụng** kết quả đó. Không coi một `PERMIT` do PDP trả về là bằng chứng chắc chắn rằng thao tác nghiệp vụ thành công.

### 2.1. Vì sao chỉ ghi HTTP status là không đủ?

Hai request đều có thể trả `403` nhưng do những nguyên nhân khác nhau:

- Bob là viewer muốn sửa doc_A1: thiếu role cho action.
- Alice là editor của tenant A nhưng cố đọc doc_B1 của tenant B: ranh giới tenant.
- Access token của Alice thiếu scope `documents:write`: phạm vi token.
- Một tài liệu bị `locked`: điều kiện ABAC về trạng thái resource.

Ngược lại, `404` có thể là **chủ ý che sự tồn tại của object bị cấm**, không phải lúc nào cũng đồng nghĩa object không tồn tại. Cần bảo đảm **log nội bộ** thể hiện reason code đủ chẩn đoán nhưng **response công khai** không lộ existence hoặc thông tin tenant khác.

### 2.2. Ranh giới authentication và authorization

Khi request **chưa có principal đã xác minh** (thiếu token, signature sai, token hết hạn), không nên ghi đây là `DENY_OWNER_MISMATCH` hay gán bừa subject ID từ token chưa xác minh. Hãy tạo **authentication failure event** hoặc authorization precondition failure theo chuẩn tổ chức, không lấy các claims chưa được xác minh làm danh tính đáng tin cậy.

Chỉ sau khi xác thực, hệ thống mới đánh giá action và resource với subject đã tin cậy. Những lý do từ chối do policy như RBAC, ABAC, owner, tenant và scope cần được ghi riêng để phân tích đúng.

## 3. Mô hình kết quả: quyết định khác với kết quả nghiệp vụ

Một policy engine có thể trả `PERMIT`, `DENY`, `NOT_APPLICABLE` hoặc `INDETERMINATE`; với hệ đơn giản, hợp đồng API có thể chỉ trả allow/deny/error. Dù mô hình nào, **chỉ PERMIT hợp lệ mới được tiếp tục**.

| Decision / trạng thái | Ý nghĩa | PEP làm gì | Audit nên ghi |
| --- | --- | --- | --- |
| `PERMIT` | Có rule cho phép sau khi xét đủ điều kiện | Tiếp tục nếu request vẫn hợp lệ; kiểm tra ràng buộc nghiệp vụ khác | Decision PERMIT + policy/reason, rồi outcome khi có |
| `DENY` | Rule/policy đã từ chối | Không thực hiện hành động bị cấm | DENY và reason code phù hợp |
| `NOT_APPLICABLE` | Không có policy/rule nào áp dụng | **Không mặc định ALLOW**; theo hợp đồng fail closed | NOT_APPLICABLE cùng trạng thái enforcement blocked |
| `INDETERMINATE` | Không thể kết luận vì dữ liệu/policy lỗi | Chặn, trả lỗi an toàn | INDETERMINATE và error category đã khử nhạy cảm |
| `TIMEOUT/UNAVAILABLE` | PIP/PDP hoặc nguồn quyền không trả lời kịp | Chặn; xử lý 5xx/timeout theo hợp đồng | Lỗi hạ tầng phân quyền tách biệt với DENY nghiệp vụ |

Lỗi dependency không nên bị biến thành `PERMIT` để tránh gián đoạn; cũng không nên bị nhập chung vào reason `FORBIDDEN_BY_ROLE` vì sẽ che lỗi vận hành.

**Ví dụ đối chiếu:**

~~~text
Decision:  PERMIT documents:update doc_A1
PEP:       authorize => continue
Domain:    database update thất bại vì version conflict
HTTP:      409 Conflict

Kết luận: Quyết định PERMIT là thật, nhưng thao tác KHÔNG thành công.
          Không được ghi DomainEvent DocumentUpdated thành công.
~~~

Trường hợp ngược lại còn nghiêm trọng hơn: event `DENY` được log nhưng database đã cập nhật trước khi PEP từ chối. Vì vậy audit cần gắn với **enforcement và side effect**, còn test phải chứng minh hành động bị cấm không xảy ra.

## 4. Thiết kế bản ghi quyết định có cấu trúc

Dùng structured logging thay vì chỉ in câu văn tự do như “Alice denied”. Mỗi event cần có **schema có version**, field định danh đã chuẩn hóa và reason code ổn định để lọc, alert, điều tra.

### 4.1. Trường dữ liệu khuyến nghị

| Trường | Mục đích | Ghi chú an toàn |
| --- | --- | --- |
| `schemaVersion` | Đánh dấu phiên bản cấu trúc audit event | Cho phép thay đổi schema và parser |
| `eventId`, `decisionId` | Khử trùng lặp event, nối các hệ thống | Phát sinh từ server; không tin client cung cấp |
| `occurredAt` | Thời điểm quyết định | UTC ISO-8601, đồng hồ được đồng bộ |
| `requestId`, `traceId` | Liên kết request, span, domain event | Không đặt token/secret trong trace attribute |
| `service`, `environment` | Dịch vụ và môi trường phát sinh | Giúp điều tra đúng instance/deployment |
| `subjectRef`, `issuer` | Principal đã xác minh và nguồn danh tính | Có thể dùng ID nội bộ hoặc bút danh có kiểm soát |
| `tenantRef` | Tenant đã được server xác nhận | Không lấy tenant body làm bằng chứng |
| `action` | Action canonical đã đánh giá | Ví dụ `documents:update`, không chỉ HTTP method |
| `resourceType`, `resourceRef` | Loại và ID tài nguyên đã kiểm tra | Hạn chế thông tin nhạy cảm; chính sách phân quyền log |
| `contextSummary` | Thuộc tính policy cần để giải thích | Chỉ ghi cờ/nhóm/phiên bản, không dump toàn bộ object |
| `policyId`, `policyVersion` | Policy/bundle thực tế được dùng | Quan trọng khi policy thay đổi liên tục |
| `decision`, `reasonCode` | Kết quả PDP và lý do chuẩn hóa | Phân biệt DENY, missing attributes, timeout |
| `enforcement` | PEP đã allow, block hay chưa thể kết luận | Không suy ra từ HTTP status đơn thuần |
| `outcome` | Kết quả nghiệp vụ khi đã biết | Có thể là event nối tiếp, tránh ghi thành công sớm |
| `durationMs` | Thời gian đánh giá quyền | Theo dõi performance, timeout, cache |

Không phải mọi field đều bắt buộc cho mọi loại event. Ví dụ resource chưa tồn tại có thể thiếu owner, còn request authentication thất bại không có subject đã tin cậy. **Dùng giá trị null/reason có giải thích**, không bịa metadata để schema trông đầy đủ.

### 4.2. Ví dụ JSON cho quyết định bị từ chối

~~~json
{
  "schemaVersion": "1.0",
  "eventType": "authorization.decision",
  "eventId": "evt_authz_8f2d",
  "decisionId": "dec_3498",
  "occurredAt": "2026-11-28T10:10:31.240Z",
  "requestId": "req_71c2",
  "traceId": "trace_90ac",
  "service": "documents-api",
  "environment": "production",
  "subjectRef": "user_bob",
  "issuer": "trusted-idp",
  "tenantRef": "tenant_A",
  "action": "documents:update",
  "resourceType": "document",
  "resourceRef": "doc_A1",
  "contextSummary": {
    "role": "viewer",
    "membershipActive": true,
    "resourceTenantMatches": true
  },
  "policyId": "documents-authorization",
  "policyVersion": "v14",
  "decision": "DENY",
  "reasonCode": "ROLE_NOT_ALLOWED",
  "enforcement": "BLOCKED",
  "httpStatus": 403,
  "durationMs": 8
}
~~~

Các ID và giá trị là dữ liệu **giả định**. Trong hệ thống thật, `subjectRef` và `resourceRef` có thể là dữ liệu cá nhân hoặc nhạy cảm; cân nhắc dùng opaque ID/bút danh, mã hóa và kiểm soát truy cập trước khi ghi. Không ghi title, nội dung tài liệu, địa chỉ email hay payload nguyên bản khi không thật sự cần. Một hash đơn giản của ID dễ đoán **không tự động bảo đảm ẩn danh**; với yêu cầu bút danh hóa mạnh hơn cần thiết kế riêng, chẳng hạn keyed pseudonymization với quản lý khóa.

### 4.3. Reason code ổn định, không dùng exception raw

Ví dụ vocabulary nội bộ:

| Nhóm | Reason code minh họa |
| --- | --- |
| Phạm vi token | `SCOPE_MISSING` |
| RBAC | `ROLE_NOT_ALLOWED` |
| Cách ly tenant | `TENANT_MISMATCH`, `MEMBERSHIP_INACTIVE` |
| Ownership / BOLA | `OWNER_MISMATCH` |
| ABAC | `CLASSIFICATION_TOO_HIGH`, `RESOURCE_LOCKED` |
| Thiếu dữ liệu để đánh giá | `ATTRIBUTES_UNAVAILABLE` |
| PDP/PIP lỗi hoặc timeout | `POLICY_EVALUATION_ERROR`, `POLICY_TIMEOUT` |
| Không có rule áp dụng | `NO_APPLICABLE_POLICY` |

Reason code là **mã từ vựng do hệ thống định nghĩa**, không phải chuẩn chung của mọi PDP. Tránh ghi exception message từ DB/provider trực tiếp vào log có quyền truy cập rộng vì message có thể chứa SQL, URI, tên object hoặc dữ liệu nhạy cảm. Thông tin phục vụ chẩn đoán sâu có thể được lưu ở log hạn chế truy cập hơn và liên kết bằng ID.

## 5. Log ở PEP, PDP và đường thực thi nào?

**PDP (Policy Decision Point)** tính toán quyết định. **PEP (Policy Enforcement Point)** chặn hoặc cho phép operation. **PIP (Policy Information Point)** cung cấp role, membership, tenant, owner và thuộc tính ngữ cảnh. **PAP (Policy Administration Point)** quản lý, duyệt và phát hành policy.

| Nguồn phát event | Nên ghi gì? | Rủi ro khi chỉ log tại đó |
| --- | --- | --- |
| **PDP** | Decision, policy version, các rule/condition đã áp dụng, duration, error category | PDP trả PERMIT nhưng PEP có thể bỏ qua hoặc action có thể fail |
| **PEP tại HTTP endpoint** | Principal/action/resource đã chuẩn hóa, quyết định nhận được, enforcement, HTTP mapping, requestId | Endpoint khác, batch hoặc job nền có thể không đi qua cùng PEP |
| **Service/domain boundary** | Kiểm tra quyền cho thao tác dùng chung giữa nhiều caller, outcome nghiệp vụ | Không có thông tin HTTP nếu thiếu correlation context |
| **Repository / database guard** | Kết quả condition/row-level access khi thiết kế cho phép | Không phải lúc nào cũng biết policy/subject nghiệp vụ |
| **PAP / policy lifecycle** | Ai sửa, duyệt, phát hành, rollback policy version nào | Không thay thế decision event khi request chạy |
| **Gateway / authn** | Credential validation và request metadata | Không biết object owner/tenant hoặc rule cấp quyền |

**Khuyến nghị triển khai:** xác định **điểm audit có thẩm quyền** cho từng loại action. Có thể để PDP phát decision event và PEP phát enforcement event, nối bằng `decisionId`. Nếu ghi một event hợp nhất tại PEP, cần bảo đảm nó dùng **kết quả PDP thật**, không suy đoán từ status code hoặc logic frontend.

### 5.1. Tránh sự kiện lặp gây hiểu sai

Một request có thể đi qua gateway, GraphQL resolver, service và repository, mỗi tầng đều có check quyền. Việc log **nhiều quyết định thực sự khác nhau** là hợp lệ; không nên gộp mất sự thật. Nhưng việc gửi lại cùng event do retry network phải có cùng `eventId` hoặc idempotency key để consumer có thể khử trùng lặp.

Nên phân biệt:

- **Decision ID:** định danh một lần đánh giá policy cho một yêu cầu action/resource cụ thể.
- **Event ID:** định danh bản ghi audit được phát; một decision có thể có decision event và enforcement event.
- **Request ID / trace ID:** nhóm nhiều decision và domain event trong cùng request/workflow.
- **Operation ID:** nối các bước của job bất đồng bộ, export hoặc retry sau khi HTTP request đã kết thúc.

Nếu một batch xử lý 100 đối tượng, event chỉ ghi `batch=ALLOW` là không đủ nếu chính sách yêu cầu quyền **cho từng object**. Có thể tạo event tổng hợp với số lượng, và event chi tiết theo từng object hoặc manifest có kiểm soát theo yêu cầu audit; không để việc tổng hợp làm mất bằng chứng ranh giới tenant.

### 5.2. Cache decision và policy version

Nếu dùng cache kết quả `PERMIT`/`DENY`, cần log rõ **decision được sử dụng** (kể cả cache hit), nguồn chính sách, policy version, tuổi dữ liệu và cơ chế hiệu lực quyền theo thiết kế. Không ghi “PDP evaluated” nếu thực tế chỉ đọc cache. Với action nhạy cảm, phải tuân thủ yêu cầu về độ mới của membership/ownership và thời hạn thu hồi quyền.

**Ranh giới trust:** `subjectRef` chỉ được lấy từ principal đã xác thực. `action` do server ánh xạ từ operation. `resourceRef` và `tenantRef` phải đối chiếu resource thật từ nguồn tin cậy. Request header `X-User-Role`, body `isAdmin` hay client-provided `tenantId` không được coi là dữ liệu đã được xác minh khi tạo audit.

## 6. Mã minh họa TypeScript: ghi quyết định và thực thi nhất quán

Đây là **pseudocode minh họa kiến trúc**, không phải thư viện hoàn chỉnh. Nó giả định request đã qua middleware xác thực, các adapter thật được triển khai và audit sink có cơ chế độ bền phù hợp với policy của ứng dụng.

### 6.1. Tách kết quả policy khỏi lỗi hạ tầng

~~~ts
type PolicyEffect =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type PolicyResult = {
  effect: PolicyEffect;
  reasonCode: string;
  policyId: string;
  policyVersion: string;
};

type AuditRecord = {
  eventId: string;
  decisionId: string;
  requestId: string;
  subjectRef: string;
  tenantRef: string | null;
  resourceRef: string | null;
  action: string;
  policyId: string;
  policyVersion: string;
  decision: PolicyEffect;
  reasonCode: string;
  enforcement: "ALLOWED" | "BLOCKED";
  // Null khi action đã được cho phép nhưng chưa biết kết quả HTTP cuối cùng.
  httpStatus: number | null;
};

async function handleDocumentUpdate(req: Request, res: Response) {
  const principal = req.auth; // Principal đã xác thực bởi middleware
  const action = "documents:update"; // Action do server xác định
  const requestId = req.requestId;
  const decisionId = newDecisionId();

  // Lookup có thể lỗi; lỗi đó phải thành INDETERMINATE, không bypass audit.
  let resource: Document | null = null; // Document là kiểu domain của ứng dụng.
  let result: PolicyResult;
  try {
    resource = await documents.findByIdForAuthorization(req.params.documentId);
    if (!resource || resource.tenantId !== req.params.tenantId) {
      // Không tiết lộ tồn tại của object thuộc tenant khác.
      result = {
        effect: "DENY",
        reasonCode: "RESOURCE_NOT_ACCESSIBLE",
        policyId: "document-policy",
        policyVersion: currentPolicyBundleVersion()
      };
    } else {
      result = await policy.evaluate({
        subject: principal,
        action,
        resource,
        context: await loadTrustedContext(principal, resource)
      });
    }
  } catch (_error) {
    result = {
      effect: "INDETERMINATE",
      reasonCode: "POLICY_EVALUATION_ERROR",
      policyId: "document-policy",
      policyVersion: currentPolicyBundleVersion()
    };
  }

  const tenantRef = resource?.tenantId ?? null;
  const allowed = result.effect === "PERMIT" &&
    resource !== null && resource.tenantId === req.params.tenantId;
  const httpStatus =
    allowed ? null :
    result.effect === "INDETERMINATE" ? 503 :
    result.reasonCode === "RESOURCE_NOT_ACCESSIBLE" ? 404 : 403;

  const record: AuditRecord = {
    eventId: newAuditEventId(),
    decisionId,
    requestId,
    subjectRef: principal.subjectId,
    tenantRef,
    resourceRef: resource?.id ?? null,
    action,
    policyId: result.policyId,
    policyVersion: result.policyVersion,
    decision: result.effect,
    reasonCode: result.reasonCode,
    enforcement: allowed ? "ALLOWED" : "BLOCKED",
    httpStatus
  };

  // Ví dụ này chọn chính sách nghiêm: nếu không ghi được audit bắt buộc,
  // không thực hiện thao tác thay đổi dữ liệu.
  let persisted = false;
  try {
    persisted = await audit.writeRequired(record);
  } catch (_error) {
    persisted = false;
  }
  if (!persisted) return res.sendStatus(503);

  if (!allowed || !resource) return res.sendStatus(httpStatus ?? 503);

  // Validate field có thể sửa; DB vẫn cần điều kiện owner/tenant/version
  // và transaction/outbox phù hợp để chống TOCTOU.
  const input = validateDocumentPatch(req.body);
  const updated = await documents.updateAuthorized(resource, input, principal);
  await audit.recordDomainOutcome({
    requestId, decisionId, outcome: "DOCUMENT_UPDATED",
    resourceRef: updated.id
  });
  return res.json(updated);
}
~~~

Ví dụ cho thấy chỉ khi `PERMIT` mới tiếp tục. Tuy nhiên, đoạn mã vẫn cần được **điều chỉnh để bảo đảm tính nguyên tử** ở production: nếu audit ghi PERMIT thành công nhưng update DB thất bại, cần event outcome thất bại; nếu DB update thành công rồi ghi outcome thất bại, phải có phương thức khôi phục/retry hoặc outbox. Không được xem ví dụ này là cam kết atomic chỉ vì có các lệnh `await`.

Trong API thực tế, có thể chọn `404` cho object bị che thay vì `403`. Chọn status theo hợp đồng để không tiết lộ sự tồn tại; không ghi reason nhạy cảm vào response. Với request object không tồn tại hoặc lookup thất bại, phải phân biệt `NOT_FOUND` thực tế với `LOOKUP_UNAVAILABLE` và xử lý fail closed.

### 6.2. Transactional outbox cho hành động nhạy cảm

Với database hỗ trợ transaction, đặt thay đổi nghiệp vụ và bản ghi **outbox event** vào **cùng transaction**. Đây là cách giảm khoảng trống “đã thay dữ liệu nhưng không có event để gửi audit”:

~~~text
BEGIN TRANSACTION
  - xác minh điều kiện cập nhật còn đúng (tenant/owner/version)
  - UPDATE document ...
  - INSERT audit_outbox(eventId, decisionId, action, outcome, ...)
COMMIT

Outbox publisher
  - gửi event tới sink được bảo vệ
  - retry có backoff + giới hạn
  - đánh dấu đã gửi; consumer dedupe theo eventId
  - alert nếu backlog / oldest event age vượt ngưỡng
~~~

**Giới hạn:** transactional outbox có thể bảo đảm event được lưu bền trong cùng DB transaction với update, nhưng **không tự bảo đảm exactly-once delivery** đến hệ thống khác. Publisher có thể gửi trùng; consumer cần idempotency. Không lưu token hay payload tài liệu nhạy cảm vào outbox.

Đối với **DENY** không có thao tác ghi nghiệp vụ, event vẫn phải đi vào một sink hoặc durable queue theo mức độ bảo đảm đã định. Không thể chỉ dựa vào outbox được tạo khi update thành công; nếu vậy tất cả trường hợp bị từ chối sẽ không có log.

### 6.3. Quy định rõ hành vi khi audit sink lỗi

Không có một lựa chọn duy nhất phù hợp mọi hành động:

| Loại hành động | Cách xử lý nên được quyết định rõ | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Đọc tài nguyên thông thường | Có thể dùng buffer/queue bền và cơ chế khôi phục nếu được policy cho phép | Mất audit khi buffer đầy hoặc process chết |
| Export dữ liệu nhạy cảm, thay role, xóa dữ liệu | Cân nhắc **chặn trước hành động** khi audit bắt buộc không thể bảo đảm | Không được trả thành công rồi bỏ mất bằng chứng |
| Request bị DENY | Tiếp tục chặn; cố ghi DENY theo độ bền yêu cầu và cảnh báo nếu thất bại | Không biến logging failure thành ALLOW |
| Audit sink chính không khả dụng | Chuyển tới hàng đợi bền/secondary sink được phê duyệt, hoặc từ chối có kiểm soát | Không âm thầm chỉ giữ log trong memory |

Quyết định này cần do policy/đơn vị chịu trách nhiệm thông qua, có **runbook** và thử nghiệm sự cố. Tất cả các cách đều phải giữ bất biến: **lỗi ghi log không bao giờ là lý do bỏ kiểm tra quyền hoặc thực hiện hành động bị DENY**.

## 7. Bảo vệ log: dữ liệu tối thiểu, toàn vẹn và thời gian lưu

Audit log có thể chứa bản đồ hệ thống, subject, tenant, resource, role, policy reason và hành vi của người dùng. Đây là dữ liệu nhạy cảm; log hữu ích cho điều tra nhưng cũng có thể trở thành nguồn rò rỉ nếu ai cũng đọc được.

### 7.1. Không ghi dữ liệu không cần thiết

**Không ghi nguyên văn:**

- Bearer access token, refresh token, session cookie, API key, password, OTP, private key, recovery code.
- Authorization header, request body chứa secret, URL có query token hoặc signed URL.
- Nội dung tài liệu, attachment, thông tin cá nhân chi tiết hoặc dữ liệu restricted nếu reason code đủ.
- Toàn bộ JWT payload hoặc mọi attribute của subject/resource chỉ vì tiện debug.
- Stack trace/SQL exception có thông tin bí mật vào audit index mà nhiều người được truy cập.

**Nên ghi đủ để điều tra** theo policy: định danh đã chuẩn hóa/bút danh, action, resource type, tenant ref được xác minh, policy version, reason code, decision, enforcement, timestamp và correlation. Cần áp dụng data minimization theo mức nhạy cảm của hệ thống chứ không chọn một schema cực rộng dùng chung cho mọi nguồn.

### 7.2. Toàn vẹn và chống sửa/xóa

- Dùng **RBAC/ABAC cho hệ thống log**: dịch vụ ghi audit không mặc nhiên có quyền xóa/sửa; nhân viên đọc log theo nhiệm vụ, tenant và mức dữ liệu cần thiết.
- Dùng encryption in transit/at rest, cơ chế quản lý khóa và phân vùng log phù hợp yêu cầu.
- Hạn chế quyền xóa; với audit quan trọng, cân nhắc hệ thống append-only, WORM/retention lock hoặc storage bất biến khi được hỗ trợ.
- Đồng bộ thời gian và lưu timestamp UTC; kết hợp time source, requestId và eventId để điều tra thứ tự.
- Theo dõi thay đổi cấu hình pipeline log, filter, retention, IAM permissions và chính sách index.
- Kiểm tra tính toàn vẹn và bằng chứng chống giả mạo nếu yêu cầu: checksum, chữ ký/chaining hoặc dịch vụ audit được quản trị riêng theo kiến trúc.

**Log injection:** không đưa string client không tin cậy vào log dưới dạng văn bản tự do có thể chèn newline, ký tự điều khiển, giả bản ghi hoặc thao tác trên công cụ phân tích. Dùng JSON serialization, validate độ dài/kiểu, escape dữ liệu và tránh đưa payload user vào những field được dùng làm label/command/template.

### 7.3. Retention, quyền riêng tư và truy vấn điều tra

Thời gian lưu audit phải dựa trên yêu cầu nghiệp vụ, rủi ro, hợp đồng, chính sách và quy định áp dụng; **không có một con số retention mặc định cho mọi hệ thống**. Tách dữ liệu cần giữ lâu để chứng minh quyết định với dữ liệu debug chỉ giữ ngắn hạn; xây dựng cơ chế xóa/hết hạn có kiểm soát, phân quyền truy vấn, báo cáo truy cập log và quy trình đáp ứng quyền riêng tư phù hợp.

Nếu có nhiều tenant, không để analyst hoặc công cụ self-service vô tình truy cập log tenant khác. Cần kiểm soát phân vùng/index, tenant-aware query, masking, xuất log và quyền tạo dashboard. Ngay cả “đếm bao nhiêu request bị DENY” cũng có thể là metadata nhạy cảm trong một số ngữ cảnh.

## 8. Độ tin cậy: buffer, backpressure, retry và recovery

Một hệ thống “có log” trên development chưa chắc có audit hữu ích trên production nếu log bị mất khi mạng lỗi hoặc lượng request tăng. Cần đo **khả năng ghi và phân phối** thay vì chỉ kiểm tra một lệnh logger được gọi.

### 8.1. Các rủi ro khi triển khai

| Rủi ro | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Async logger mất event khi process chết | Đầy đủ trên local, thiếu ở production sau crash | Durable queue/outbox theo yêu cầu, flush có kiểm soát |
| Queue đầy và drop âm thầm | Số decision tăng nhưng log giảm | Backpressure, alert drop, overload policy |
| Retry vô hạn | Audit pipeline bị nghẽn, memory tăng | Giới hạn retry, backoff, dead-letter/recovery plan |
| Consumer ghi trùng | Một decision xuất hiện nhiều bản | Event ID ổn định và dedupe/idempotency |
| Không có schema/version | Parser lỗi sau deploy | Versioning, schema validation và compatibility test |
| Đồng hồ sai | Không ghép được timeline sự kiện | Đồng bộ time, phân biệt event time và ingest time |
| Chỉ ghi PERMIT | BOLA/IDOR bị chặn không có dấu vết | Test DENY, error và 404 che tồn tại |
| Chỉ ghi DENY nhưng không ghi policy version | Không tái dựng được lý do khi policy thay đổi | Ghi policy bundle/version hoặc hash tin cậy |
| Audit bị sampling ngẫu nhiên | Mất dấu hành động nhạy cảm | Quy định nguồn audit không bị sample theo kiểu làm mất bằng chứng |

**Audit và telemetry khác nhau:** trace và request access log có thể sampling để tiết kiệm chi phí; **audit event bắt buộc** thường cần bảo đảm ghi đầy đủ theo phạm vi đã công bố. Nếu áp sampling cho bất kỳ nhóm decision nào, phải xác định rõ mục đích và rủi ro; không được báo “100% quyết định được audit” khi thực tế chỉ có mẫu.

### 8.2. Không phát sinh vòng lặp lỗi

Nếu audit sink hết hạn chờ và API liên tục retry mỗi lần request, có thể gây retry storm và làm hệ thống tệ hơn. Dùng bounded queue, backoff, circuit breaker/bulkhead khi phù hợp, alert theo backlog và tuổi event; circuit breaker chỉ chuyển **đường ghi audit** sang chế độ lỗi có kiểm soát, **không tự biến decision DENY thành PERMIT**.

Với hành động yêu cầu audit nghiêm, khi không còn nơi lưu event đủ bền thì phải cân nhắc **ngăn action trước khi ghi dữ liệu**. Nếu hệ thống cho phép tiếp tục khi log tạm unavailable, cần có khả năng chứng minh sự kiện sẽ không bị mất và một thời hạn phục hồi rõ ràng.

## 9. Quan sát, phát hiện sự cố và cảnh báo

Log quyết định giúp điều tra **từng request**; metric tổng hợp giúp phát hiện sự cố trên **nhiều request**. Chỉ số cần được xây dựng từ event đúng nghĩa, tránh suy ra DENY từ toàn bộ HTTP 4xx (trong đó có lỗi validation) hoặc suy ra PERMIT từ toàn bộ HTTP 2xx.

### 9.1. Các metric khuyến nghị

| Metric | Phân tổ hữu ích | Mục đích |
| --- | --- | --- |
| `authz_decisions_total` | service, route template, action, effect, reason group | Phát hiện biến động PERMIT/DENY/ERROR |
| `authz_evaluation_duration_ms` | service, action, policy version | Theo dõi p50/p95/p99 PDP/PIP |
| `authz_enforcement_mismatch_total` | service, action | Cảnh báo sự khác biệt quyết định và thực thi |
| `audit_events_created_total` | event type, service | Theo dõi số bản ghi phát sinh |
| `audit_events_persisted_total` | service, sink | Đo khả năng lưu audit thành công |
| `audit_delivery_failures_total` | sink, error class | Phát hiện đường gửi log lỗi |
| `audit_queue_depth` / `oldest_event_age` | service, queue | Phát hiện backlog và nguy cơ mất log |
| `audit_dropped_events_total` | service, reason | Cảnh báo mất audit trái policy |
| `authz_deny_rate` theo action | route template, tenant nhóm nếu an toàn | Phát hiện dò ID, BOLA hoặc lỗi policy rollout |
| `policy_version_distribution` | deployment, policy version | Phát hiện instance dùng policy cũ |

**Cardinality:** không đưa subjectId, requestId, documentId hoặc nguyên tenantId có số lượng rất lớn thành label của hệ thống metrics kiểu Prometheus. Chúng phù hợp hơn trong log/trace có phân quyền. Chỉ dùng nhãn ít giá trị như action chuẩn, environment, effect hoặc reason group để tránh làm nổ cardinality và chi phí.

### 9.2. Cảnh báo theo rủi ro

Các tình huống đáng cảnh báo:

1. Audit event không tăng trong khi API vẫn có traffic được bảo vệ.
2. Tỷ lệ không persist hoặc drop event lớn hơn ngưỡng cho phép; backlog quá tuổi phục hồi.
3. Một principal thử nhiều resource ID ngoài phạm vi, nhiều tenant khác nhau hoặc liên tục gặp `OWNER_MISMATCH` / `TENANT_MISMATCH`.
4. Xuất hiện `PERMIT` cho action nhạy cảm từ policy version cũ sau khi thu hồi quyền.
5. Phát hiện `DENY` nhưng domain event/DB cho thấy thao tác tương ứng đã được thực thi.
6. Một endpoint mới có request traffic nhưng không có decision events khi expected audit coverage là bắt buộc.
7. Bất thường trong việc truy vấn, export, thay đổi hoặc xóa dữ liệu audit.

Ngưỡng alert cần dựa trên baseline và hệ thống thực, không coi mọi DENY là tấn công. Một user nhập sai quyền, policy rollout hoặc dependency lỗi cũng có thể làm tỷ lệ DENY tăng. Điều tra cần liên hệ trace, requestId, policy version và thay đổi triển khai gần đó.

### 9.3. Bao phủ cả hoạt động ngoài HTTP

Audit authorization cần xét:

- Batch update/delete và bulk import/export.
- Job nền, scheduler và message consumer.
- WebSocket, GraphQL resolver và API phiên bản cũ.
- Download link, presigned URL, chia sẻ đối tượng và delegated access.
- Các thao tác quản lý role, policy, permission, tenant membership.
- Service-to-service calls và tác vụ vận hành có principal đặc quyền.

Nếu một background worker có quyền truy cập storage/database bằng identity rộng, cần ràng buộc sự kiện audit tới **actor khởi tạo công việc**, action, resource, tenant và **workload identity thực thi**. Không ghi chủ thể người dùng chưa được xác minh như thể nó là principal thực hiện ở cloud.

## 10. Kiểm thử việc ghi nhận quyết định

**Nguyên tắc:** integration test phải truy xuất bản ghi audit đã được lưu trong test sink/database hoặc durable queue. Một mock logger có `toHaveBeenCalled()` chỉ chứng minh có lời gọi phương thức, không chứng minh pipeline logging đã persist event, đúng schema hay an toàn.

### 10.1. Ma trận kiểm thử tối thiểu

Giả sử có hai tenant A/B; Alice là editor tenant A sở hữu doc_A1; Bob là viewer tenant A; Mallory thuộc tenant B; doc_B1 thuộc tenant B; tài liệu doc_A3 phân loại restricted. API áp server-side authorization.

| # | Thao tác/điều kiện | Response/side effect | Bằng chứng audit cần thấy |
| --- | --- | --- | --- |
| 1 | Alice cập nhật doc_A1 hợp lệ | Thành công và DB đổi đúng | `PERMIT`, policy version, outcome UPDATE thành công |
| 2 | Bob thử cập nhật doc_A1 | `403`; DB không đổi | `DENY / ROLE_NOT_ALLOWED`, enforcement BLOCKED |
| 3 | Alice sửa doc_B1 thuộc tenant B | Bị chặn; DB không đổi | DENY với reason tenant/object, không lộ tài liệu B ra client |
| 4 | Alice sửa doc_A2 thuộc người khác | Bị chặn; DB không đổi | `DENY / OWNER_MISMATCH` |
| 5 | Alice thiếu scope write | `403` | `DENY / SCOPE_MISSING` |
| 6 | Request thiếu hoặc sai token | `401` | Authentication failure, không tin subject từ token sai |
| 7 | doc_A3 restricted, clearance thiếu | Bị chặn | `DENY / CLASSIFICATION_TOO_HIGH` |
| 8 | Tài liệu locked | Bị chặn | `DENY / RESOURCE_LOCKED` |
| 9 | PIP không trả membership | Không cấp quyền; không ghi | INDETERMINATE/UNAVAILABLE, error category |
| 10 | PDP timeout | Không cấp quyền, response lỗi phù hợp | Reason timeout, không giả thành role-denied |
| 11 | API trả `404` để che object | Không tiết lộ existence | Decision nội bộ và status công khai được phân biệt |
| 12 | Policy bundle nâng phiên bản | Decision đúng với version đang dùng | Event ghi bundle/version mới |
| 13 | Membership bị thu hồi sau cấp token | Không tiếp tục dùng quyền cũ ngoài SLA | Event phản ánh quyền hiện hành/cache version |
| 14 | Cập nhật được phép nhưng DB version conflict | `409`, không có UPDATE thành công | PERMIT và outcome FAILED/CONFLICT |
| 15 | Audit sink lỗi khi thao tác nhạy cảm yêu cầu audit | Không thực hiện nghiệp vụ nếu không thể bảo đảm audit | Log nội bộ/metric lỗi, không giả event thành công |
| 16 | Queue consumer retry cùng event | Không làm tăng số sự kiện logic | Dedupe theo eventId |
| 17 | Gửi payload có token hoặc control character | Không xuất hiện secret/log injection | Redaction, serialization, length limit |
| 18 | Search/list/export | Không có dữ liệu tenant khác | Decision hoặc audit batch/object theo policy |

Ngoài kiểm thử hiện diện event, phải assert **không có thông tin cấm**. Dòng audit của Bob bị DENY có thể cần resourceRef để điều tra, nhưng không nên chứa title, nội dung tài liệu, raw Authorization header hay toàn bộ request body.

### 10.2. Ví dụ kiểm thử HTTP và audit sink

Ví dụ TypeScript minh họa sử dụng Supertest/Vitest. `createAuthzAuditHarness` là fixture giả định của dự án, tạo app, DB, token issuer và audit sink **cách ly**; không phải API có sẵn:

~~~ts
import { describe, expect, it } from "vitest";

describe("Authorization decision audit", () => {
  it("ghi DENY theo request và không cập nhật tài liệu", async () => {
    const h = await createAuthzAuditHarness();
    try {
      const token = await h.tokenFor("bob", {
        scopes: ["documents:write"] // scope có, nhưng role viewer bị chặn
      });
      const before = await h.db.documents.get("doc_A1");

      const response = await h.http
        .patch("/api/tenants/tenant_A/documents/doc_A1")
        .set("Authorization", "Bearer " + token)
        .send({ title: "Unauthorized update" });

      expect(response.status).toBe(403);
      expect(await h.db.documents.get("doc_A1")).toEqual(before);

      // Đợi consumer/sink xử lý theo cơ chế đồng bộ có giới hạn của harness,
      // không dùng sleep tùy tiện rồi coi thiếu log là thành công.
      await h.audit.flushAndWaitForRequest(response.headers["x-request-id"]);

      const events = await h.audit.findByRequestId(
        response.headers["x-request-id"]
      );
      const decision = events.find(
        (e: { eventType: string }) =>
          e.eventType === "authorization.decision"
      );
      expect(decision).toMatchObject({
        action: "documents:update",
        resourceRef: "doc_A1",
        tenantRef: "tenant_A",
        decision: "DENY",
        reasonCode: "ROLE_NOT_ALLOWED",
        enforcement: "BLOCKED"
      });
      expect(decision.policyVersion).toBeTruthy();

      const serialized = JSON.stringify(events);
      expect(serialized).not.toContain(token);
      expect(serialized).not.toContain("Unauthorized update");
      expect(serialized).not.toContain("Authorization");
    } finally {
      await h.close();
    }
  });
});
~~~

**Hạn chế của ví dụ:** fixture cần bảo đảm Bob có token hợp lệ với scope write, membership đang hoạt động và tài liệu tồn tại. Nếu Bob bị chặn vì token invalid hoặc thiếu scope, case không chứng minh role check. Header request ID trong ví dụ phải được sinh/kiểm soát bởi server và trả về theo hợp đồng test; harness phải có timeout hữu hạn khi chờ audit. Để kiểm tra event bị trùng hoặc thất lạc, cần test riêng cho retry, crash và queue full.

### 10.3. Test PERMIT cũng cần kiểm tra domain outcome

Một bài test dương cần:

1. Alice cập nhật doc_A1 hợp lệ; server đánh giá policy và cho phép.
2. Xác minh DB chỉ thay đúng doc_A1, tenant B không bị ảnh hưởng.
3. Tìm event `PERMIT` chứa policy version, subject/tenant/action đúng.
4. Tìm domain outcome `DocumentUpdated` gắn cùng requestId/decisionId.
5. Chạy một tình huống database conflict sau PERMIT: **không** được ghi outcome thành công.

Để kiểm thử fail-closed, có thể chèn lỗi PIP/PDP hoặc sink **trong môi trường test** và chứng minh DB/queue không có tác dụng bị cấm. Tránh chèn lỗi production hoặc dùng credential khách hàng thật.

## 11. Checklist chốt production: “Đã log quyết định”

Đánh dấu mục kiểm tra **chỉ khi có bằng chứng quan sát và người phụ trách rõ ràng**, không dựa vào lời khẳng định “đã bật logging”. Những ô dưới đây là checklist để dùng trong buổi readiness review:

### 11.1. Coverage và tính đúng đắn

- [ ] Có danh sách **action cần audit**: read, update, delete, share, export, role assignment, tenant admin, policy change; bao gồm background job và API thay thế nếu áp dụng.
- [ ] Mỗi action có PEP xác định rõ; event được sinh từ dữ liệu principal/action/resource đã xác minh tại server, không từ trạng thái UI/client.
- [ ] Có bản ghi cho quyết định PERMIT và DENY theo phạm vi đã cam kết; NOT_APPLICABLE, INDETERMINATE và TIMEOUT được xử lý/ghi nhận riêng.
- [ ] Policy ID/version, reason code, tenant/resource và requestId/decisionId được lưu đủ để điều tra.
- [ ] Không nhầm authentication failure với authorization deny và không coi 404 công khai là bằng chứng object không tồn tại.
- [ ] PEP chỉ thực thi với PERMIT hợp lệ; không có tác dụng nghiệp vụ nếu DENY/không thể quyết định.
- [ ] Event PERMIT được nối tới domain outcome; không ghi thành công nếu DB/job thất bại.
- [ ] Hệ thống có cơ chế phân biệt nhiều quyết định trong một request và khử retry trùng event.

### 11.2. An toàn dữ liệu và integrity

- [ ] Không ghi raw token, cookie, secret, password, signed URL hoặc nội dung tài nguyên nhạy cảm khi không cần.
- [ ] Có schema version, validate kiểu/độ dài, escaping và redaction trước khi lưu event.
- [ ] Audit storage và công cụ tìm kiếm có phân quyền đọc/ghi/xóa theo least privilege; không lộ log chéo tenant.
- [ ] Có encryption, giới hạn quyền quản trị và biện pháp chống sửa/xóa theo mức đảm bảo được duyệt.
- [ ] Có chính sách retention, hết hạn/xóa, sao lưu/khôi phục và truy vết người đã truy cập audit.

### 11.3. Vận hành và kiểm thử

- [ ] Có cơ chế persist/delivery phù hợp (durable queue/outbox hoặc giải pháp tương đương), retry giới hạn, dedupe và kế hoạch xử lý backlog.
- [ ] Hành vi khi sink unavailable **được quyết định theo rủi ro**; các action bắt buộc audit không được âm thầm thực hiện mà không có bằng chứng.
- [ ] Có metrics về created/persisted/dropped events, backlog, latency, DENY/ERROR; cảnh báo đã được thử nghiệm.
- [ ] Integration test xác minh cả event lưu thật, PEP chặn đúng, database không thay đổi trái phép và không lộ secret.
- [ ] Có runbook điều tra, replay/khôi phục, xử lý sink lỗi, policy rollout và sự kiện bất thường.
- [ ] Người chịu trách nhiệm về schema, retention, incident và approval thay đổi audit pipeline được chỉ định.

### 11.4. Mẫu bằng chứng nghiệm thu

| Hạng mục | Bằng chứng nên có | Chủ sở hữu xác nhận |
| --- | --- | --- |
| Coverage | Danh sách action/endpoint, owner và PEP; test IDs | Application security / service owner |
| Schema | JSON mẫu đã redacted, schema version và validator | Platform / logging owner |
| Enforcement | Test DENY không có side effect, test PERMIT có outcome | Backend team |
| Tenant isolation | Test chéo tenant và khả năng phân quyền tra cứu log | Security / tenant platform |
| Reliability | Fault-injection sink unavailable, queue backlog, replay | SRE / observability |
| Integrity/retention | IAM log storage, retention config và kiểm tra truy cập | Governance / security |
| Monitoring | Dashboard metrics, alert test và runbook | SRE / on-call owner |

Nếu một dòng trong checklist chưa đạt, ghi **mức rủi ro, phạm vi ảnh hưởng, biện pháp giảm thiểu, người xử lý và hạn khắc phục**. Chỉ có checkbox không đi kèm bằng chứng không đủ làm cơ sở chấp thuận release production.

## 12. Runbook khi mất hoặc sai audit authorization

**Tình huống:** Dashboard cho thấy API vẫn nhận các request cập nhật tài liệu nhưng số event authorization quyết định giảm đột ngột; hoặc phát hiện `DENY` nhưng có bản ghi đã thay đổi.

1. **Xác định phạm vi:** service, environment, action, tenant liên quan, khoảng thời gian, policy version và kiểu log bị thiếu.
2. **Kiểm tra đường quyết định:** PEP có gọi PDP không? Event có được tạo, persist vào outbox/queue, gửi sink và index thành công không?
3. **Đánh giá tác dụng nghiệp vụ:** đối chiếu transaction, DB state, domain event và cloud audit theo requestId/operationId.
4. **Ưu tiên bảo vệ dữ liệu:** nếu enforcement sai hoặc audit bắt buộc không thể bảo đảm, cân nhắc tạm chặn action nhạy cảm theo runbook đã duyệt; không tắt policy để giảm lỗi.
5. **Khôi phục:** sửa schema/parser, cấu hình sink hoặc quyền ghi; replay event từ nguồn bền với dedupe theo eventId.
6. **Xác minh toàn vẹn:** so sánh số action/transaction với event ở khoảng bị ảnh hưởng, đánh dấu rõ khoảng trống không thể khôi phục.
7. **Hậu kiểm:** điều tra nguyên nhân, tác động tới đối tượng/tenant, cải thiện alert, test và kiểm soát thay đổi.

Không “lấp” sự kiện audit thiếu bằng các quyết định PERMIT/DENY được suy đoán từ HTTP status. Nếu phải tái dựng sự kiện từ nguồn khác, ghi rõ đây là **reconstructed evidence** cùng nguồn, độ tin cậy và giới hạn; không giả làm event được phát tại thời điểm xảy ra quyết định.

## 13. Bài thực hành: nghiệm thu log quyết định trước release

**Bối cảnh:** Documents API phục vụ tenant A/B với RBAC cho viewer/editor/tenant admin, ABAC cho tài liệu restricted/locked, quyền theo owner và bộ policy có version. API hỗ trợ GET, PATCH, DELETE và POST export. Tài liệu được lưu trong DB/object storage; export chạy bằng worker bất đồng bộ. Nhóm chuẩn bị phát hành production.

**Yêu cầu thực hiện:**

1. **Inventory:** liệt kê các endpoint và action cần audit; đối chiếu mỗi đường HTTP, background job và export/download với PEP, owner kỹ thuật và mức độ nhạy cảm.
2. **Schema:** tạo một schema JSON có eventId, decisionId, requestId, subject đã xác minh, tenant/resource, action, decision, reason code, policy version, enforcement và timestamp; nêu rõ field có thể null.
3. **Source of truth:** chỉ ra dữ liệu nào lấy từ verified principal, dữ liệu nào lấy từ resource DB, dữ liệu nào từ PDP; tuyệt đối không tin role/owner/tenant do body client tự khai.
4. **Luồng PERMIT:** gửi request editor sửa tài liệu mình sở hữu, xác minh event PERMIT và domain outcome thành công gắn cùng requestId/decisionId.
5. **Luồng DENY:** thử viewer sửa, editor sửa object người khác, truy cập tenant B và tài liệu locked; xác minh không có DB/domain side effect trái phép.
6. **Luồng lỗi:** gây PIP timeout/PDP unavailable và kiểm tra audit lý do lỗi, response an toàn, không có mặc định ALLOW.
7. **Data minimization:** cố tình gửi một fake bearer token và request body có trường nhạy cảm; kiểm tra chúng không xuất hiện trong log, queue, trace, error report và dashboard.
8. **Durability:** giả lập sink down/consumer restart; đo event tồn đọng, retry, dedupe và cách xử lý khi thao tác nhạy cảm không thể bảo đảm audit.
9. **Governance:** kiểm tra quyền đọc/xóa audit, retention, quyền truy cập chéo tenant và việc thay đổi chính sách logging có được audit.
10. **Evidence:** chuẩn bị một trang nghiệm thu gồm test run ID, policy version, dashboard, screenshot hoặc truy vấn audit đã che dữ liệu, fault-injection report, người phụ trách và các ngoại lệ còn tồn tại.

### Bảng nghiệm thu điền mẫu

| Kiểm soát | Kết quả dự kiến | Bằng chứng |
| --- | --- | --- |
| Decision PERMIT có event | PASS khi query sink tìm được event đúng schema | Request ID và event ID thử nghiệm |
| DENY theo role và tenant | PASS khi DB không đổi và có audit | Integration test output |
| PDP lỗi không tạo permission | PASS nếu từ chối và phân biệt reason error | Fault injection result |
| Log không chứa token/PII không cần thiết | PASS sau kiểm tra redaction ở toàn đường đi | Test redaction, log query |
| Queue restart không mất event bắt buộc | PASS theo cam kết durability | Recovery test, queue metrics |
| Người ngoài nhóm audit không thể đọc/xóa | PASS qua kiểm tra quyền thực tế | IAM/RBAC test |
| Alert audit drop/backlog được kích hoạt | PASS sau tình huống thử | Alert event, runbook link |

**Tiêu chí hoàn thành:** mọi hành động được yêu cầu audit có event tin cậy; action bị từ chối không có tác dụng nghiệp vụ; log chứa đúng quyết định và policy version; không rò rỉ credential; có bằng chứng pipeline log chịu lỗi theo cam kết và có người chịu trách nhiệm xử lý cảnh báo. Các ngoại lệ phải được ghi rủi ro, phạm vi, thời hạn và phê duyệt, không đánh dấu PASS giả.

### Câu hỏi tự kiểm tra

**1. Gateway có access log cho mọi HTTP request. Đã đủ đánh dấu “Đã log quyết định” chưa?** Chưa. Gateway thường không biết tenant/owner/role/ABAC và policy version; cần event quyết định và bằng chứng enforcement tại nguồn tin cậy.

**2. PDP trả PERMIT, nhưng DB update thất bại. Có được log “update thành công” không?** Không. Event PERMIT phản ánh quyền được cho phép; outcome phải ghi lỗi/thất bại hoặc conflict đúng thực tế.

**3. Client gửi token sai chữ ký có claim sub=admin. Có được ghi admin là subject đã xác thực không?** Không. Chỉ ghi authentication failure; không nâng claim chưa xác minh thành danh tính tin cậy.

**4. API cố ý trả 404 để che tài liệu tenant khác. Log có cần ghi điều kiện tenant không?** Log nội bộ nên ghi reason code an toàn như TENANT_MISMATCH theo policy; response không được lộ existence hay dữ liệu tenant khác.

**5. Audit sink lỗi. Có nên bỏ check quyền để request chạy nhanh hơn không?** Tuyệt đối không. Cần cơ chế lưu bền thay thế hoặc từ chối thao tác theo chính sách độ bền audit; không được biến logging failure thành ALLOW.

**6. Vì sao không đặt resourceId, requestId và userId làm metrics label?** Cardinality rất cao làm tăng chi phí, giảm ổn định; những định danh này phù hợp hơn trong log/trace được kiểm soát truy cập.

**7. Đã có audit DENY nhưng dữ liệu vẫn bị sửa. Checklist có đạt không?** Không. PEP không thực thi chính xác; log không thay thế kiểm soát hành động, phải kiểm tra side effect thật.

**8. Chỉ unit test logger có được gọi đã đủ chưa?** Chưa. Cần integration test tới durable sink/DB, thử retry, redaction, schema và phục hồi khi queue/sink lỗi.

## 14. Tổng kết

Mục **“Đã log quyết định”** là một **kiểm soát có thể kiểm chứng** trong checklist production, không phải tùy chọn bật log ở framework. Một hệ thống phân quyền đáng tin cần kết nối được **principal đã xác thực → subject/action/resource/context → policy version → decision → enforcement → domain outcome**. Log phải đủ rõ để điều tra RBAC, ABAC, BOLA/IDOR và cách ly tenant, nhưng đủ hạn chế để không tiết lộ credential hoặc dữ liệu nhạy cảm.

Khi triển khai thật, hãy chọn điểm audit có thẩm quyền, định nghĩa schema/reason code, xử lý PERMIT/DENY/ERROR đúng ngữ nghĩa, bảo vệ tính toàn vẹn và quyền truy cập log, có durability/recovery, metrics/alert và integration test chứng minh **cả ghi nhận quyết định lẫn thực thi quyền**. Chỉ đánh dấu checklist là đạt khi có **bằng chứng vận hành** phù hợp với mức đảm bảo mà hệ thống đã cam kết.

### Tài liệu tham khảo

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — sự kiện nên ghi, bảo vệ dữ liệu và log injection.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny by default, kiểm tra quyền server-side và audit.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — kiểm tra truy cập sai object.
- [NIST SP 800-53 Rev. 5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — các nhóm kiểm soát Audit and Accountability (AU), Access Control (AC).
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final) — quản lý log và vận hành.
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/concepts/signals/logs/) — mô hình tín hiệu log và correlation trong quan sát hệ thống.
