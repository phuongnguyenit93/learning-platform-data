# Log reason: Ghi lý do của quyết định phân quyền

## 1. Log reason là gì và vì sao cần?

Trong chương **Logging** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **log reason** là việc ghi lại **lý do có cấu trúc** giải thích tại sao hệ thống đưa ra một quyết định phân quyền cụ thể. Một bản ghi có thể nói Alice được phép đọc báo cáo R17, nhưng để điều tra và kiểm thử, người vận hành cần biết thêm **quy tắc nào đã cho phép**, **điều kiện nào không đạt** hoặc **vì sao không thể đánh giá quyền**.

Module này xem xét phân quyền thông qua **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Lý do trong log cần phản ánh đúng những thành phần đó: quyền RBAC, thuộc tính ABAC, quyền trên đối tượng, ranh giới tenant, nghĩa vụ step-up và quyết định được thực thi ở server.

**Ví dụ:** Alice thuộc tenant A, có role Analyst và được chia sẻ báo cáo R17. Server cho Alice chạy báo cáo vì ACL và phạm vi dữ liệu đều hợp lệ. Một sự kiện audit có thể chứa:

~~~text
decision = PERMIT
action = report:run
resource = R17
reasonCode = REPORT_ACL_AND_DATA_SCOPE_GRANTED
policyVersion = v12
~~~

Ngược lại, Bob thử tải báo cáo tương tự nhưng không có quyền export:

~~~text
decision = DENY
action = report:export
resource = R17
reasonCode = MISSING_REQUIRED_PERMISSION
policyVersion = v12
~~~

**Reason code không phải lời nhắn cho người dùng.** Người dùng có thể chỉ nhận câu “Bạn không có quyền thực hiện thao tác này”, còn log nội bộ lưu mã lý do chính xác để đội vận hành đối chiếu với chính sách. Việc tách này giúp tránh tiết lộ cấu trúc role, ACL hoặc sự tồn tại của tài nguyên ngoài tenant.

Sau bài học, người học có thể:

1. Phân biệt **decision**, **reason**, **error** và **outcome** của hành động.
2. Thiết kế taxonomy reason code ổn định cho PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE và yêu cầu xác minh bổ sung.
3. Xác định nơi tạo, nơi kiểm chứng và nơi ghi lý do từ PDP đến PEP.
4. Chuyển lý do nội bộ thành HTTP response an toàn, không lộ thông tin ngoài quyền.
5. Ghi đủ bối cảnh phục vụ kiểm toán, phát hiện sai chính sách và truy vết lỗi mà không lưu bí mật.
6. Kiểm thử tính chính xác, tính đầy đủ, độ ổn định và ranh giới tenant của reason log.

## 2. Phân biệt decision, reason, error và outcome

Các khái niệm này nên được lưu thành trường riêng:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Decision** | Có được phép thực hiện hành động không? | PERMIT, DENY, INDETERMINATE |
| **Reason** | Vì sao policy đưa ra quyết định đó? | MISSING_REQUIRED_PERMISSION, TENANT_MISMATCH |
| **Error** | Có lỗi kỹ thuật nào xảy ra khi đánh giá hoặc thực thi? | POLICY_STORE_TIMEOUT, INVALID_POLICY_RESPONSE |
| **Outcome** | Hành động nghiệp vụ sau quyết định có hoàn tất không? | SUCCEEDED, FAILED, CANCELLED |

Giả sử policy trả PERMIT cho yêu cầu xuất dữ liệu. Job sau đó thất bại do database timeout. Hai thông tin đều đúng và phải được ghi riêng:

~~~text
AUTHORIZATION_DECISION  PERMIT  EXPORT_PERMISSION_GRANTED
EXPORT_JOB_OUTCOME      FAILED  DATA_SOURCE_TIMEOUT
~~~

Không biến lỗi database thành **DENY** nếu policy đã cho phép; cũng không coi PERMIT là chứng cứ job đã chạy xong. Khi có retry, một ý định có thể được đánh giá quyền nhiều lần nhưng chỉ có một outcome nghiệp vụ.

**Reason code phải phản ánh căn cứ thực sự được hệ thống kiểm tra.** Nếu backend chưa đánh giá ownership, không được ghi OWNERSHIP_CONFIRMED chỉ vì người dùng có role Editor. Log sai lý do làm sai lệch kết quả kiểm toán, tạo cảm giác quyền đã được bảo vệ dù enforcement đang có lỗ hổng.

## 3. Taxonomy lý do phân quyền

Một hệ thống nên định nghĩa **bộ mã lý do có kiểm soát**, thay vì tạo chuỗi tùy ý ở từng controller. Tên bên dưới là **mẫu đề xuất**, không phải tên chuẩn bắt buộc của một giao thức hay framework.

| Decision hoặc trạng thái | Reason code minh họa | Ý nghĩa |
| --- | --- | --- |
| PERMIT | ROLE_PERMISSION_GRANTED | Vai trò hiện hành cấp quyền hành động |
| PERMIT | RESOURCE_ACL_GRANTED | ACL của đối tượng cho phép thao tác |
| PERMIT | OWNER_AND_SCOPE_GRANTED | Ownership và phạm vi dữ liệu thỏa chính sách |
| PERMIT | APPROVED_ELEVATION_ACTIVE | Grant tạm thời hợp lệ, có phạm vi và hạn dùng |
| DENY | MISSING_REQUIRED_PERMISSION | Không có quyền chức năng bắt buộc |
| DENY | RESOURCE_ACL_NOT_GRANTED | ACL đối tượng không cấp quyền |
| DENY | TENANT_SCOPE_VIOLATION | Tài nguyên nằm ngoài tenant được phép |
| DENY | DATA_SCOPE_VIOLATION | Dòng/cột dữ liệu yêu cầu vượt phạm vi |
| DENY | SEPARATION_OF_DUTIES_VIOLATION | Người đề xuất không được tự phê duyệt |
| DENY | RESOURCE_STATE_RESTRICTED | Trạng thái hiện tại của đối tượng cấm hành động |
| NOT_APPLICABLE | NO_APPLICABLE_POLICY | Không có quy tắc nào xử lý yêu cầu |
| INDETERMINATE | POLICY_DECISION_UNAVAILABLE | Không thể lấy quyết định policy đáng tin cậy |
| INDETERMINATE | REQUIRED_ATTRIBUTE_UNAVAILABLE | Thiếu thuộc tính bắt buộc và không thể xác minh |
| STEP_UP_REQUIRED | AUTHENTICATION_ASSURANCE_INSUFFICIENT | Mức bảo đảm xác thực chưa đủ |
| APPROVAL_REQUIRED | INDEPENDENT_APPROVAL_MISSING | Cần phê duyệt độc lập chưa hoàn tất |

**Authentication failure** cũng nên có taxonomy riêng, chẳng hạn NO_VALID_SESSION hoặc TOKEN_EXPIRED. Đó là lý do **không thể xác thực chủ thể**, chưa phải lý do policy quyết định Deny cho một chủ thể đã được xác minh. Không trộn hai loại sự kiện khiến người xem log khó biết kiểm tra nào đã diễn ra.

### Lý do ưu tiên và lý do bổ sung

Một yêu cầu có thể vi phạm nhiều điều kiện đồng thời. Ví dụ Bob vừa thiếu report:export vừa yêu cầu báo cáo thuộc tenant khác. Policy phải từ chối trong cả hai trường hợp, nhưng log cần chọn **primaryReasonCode** nhất quán để phân tích theo số liệu.

Một quy tắc ưu tiên có thể là:

1. Không có principal tin cậy → từ chối ở authentication, chưa đánh giá policy.
2. Không xác minh được tenant và tài nguyên trong scope → từ chối hoặc trả “not visible”.
3. Có quyền tới đối tượng nhưng thiếu action permission → MISSING_REQUIRED_PERMISSION.
4. Có quyền chức năng nhưng thiếu giới hạn dữ liệu/điều kiện/approval → mã lý do chuyên biệt.
5. Lỗi hạ tầng khi đánh giá → INDETERMINATE với mã nguyên nhân kỹ thuật.

Đây chỉ là **chính sách chọn lý do**, không phải thứ tự bắt buộc mọi hệ thống. Điều quan trọng là quyết định cuối cùng và reason code tương ứng phải chính xác. Có thể lưu thêm **contributingReasonCodes** đã được chuẩn hóa, nhưng không nên thu thập toàn bộ thông tin ngoài quyền chỉ để tạo lời giải thích đầy đủ.

## 4. Lý do do ai tạo và ai được tin?

**Policy Decision Point (PDP)** đánh giá các quy tắc; **Policy Enforcement Point (PEP)** áp dụng quyết định ở API, service, data access hoặc worker. Reason cần được phát sinh từ **ngữ cảnh đáng tin cậy** của quá trình đó.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as API / PEP
    participant D as PDP / Policy Engine
    participant L as Log / Audit Pipeline
    participant S as Resource Service

    C->>P: Yêu cầu action trên resource
    P->>P: Xác thực và nạp tenant từ principal
    P->>S: Tải resource trong tenant/scope
    P->>D: Evaluate subject/action/resource/context
    D-->>P: decision + primaryReasonCode + policyVersion
    P->>P: Validate decision, enforce scope/obligations
    P->>L: Ghi decision + reason đã chuẩn hóa
    alt PERMIT với đủ điều kiện
        P->>S: Thực thi với scope hợp lệ
        S-->>P: Outcome
    else DENY hoặc INDETERMINATE
        P-->>C: Lỗi công khai phù hợp
    end
~~~

Server không được tin các trường do client tự khai như:

~~~json
{
  "actorId": "admin",
  "tenantId": "tenant-a",
  "decision": "PERMIT",
  "reasonCode": "ADMIN_OVERRIDE"
}
~~~

Một payload như vậy chỉ là **dữ liệu do người dùng kiểm soát**, không phải quyết định của hệ thống. Nếu nhận trường reason từ một dịch vụ khác, phải xác minh **service identity**, phạm vi và tính hợp lệ của thông điệp; không chấp nhận header tự do từ trình duyệt rồi dùng làm nguồn audit.

**Nguồn tin cậy** cho các trường thường là:

- actorId, tenantId, sessionId: từ authentication middleware và tenant context đã kiểm tra.
- action: từ handler hoặc policy vocabulary do server định nghĩa.
- resourceId, resourceOwner, resourceTenant: từ đối tượng thực tế được truy vấn theo scope đáng tin cậy.
- decision, primaryReasonCode, policyId/version: từ PDP hoặc authorization layer đã kiểm tra kiểu và schema.
- enforcementScope: từ PEP sau khi tính và áp dụng scope.
- requestId/traceId: từ middleware/cơ chế tracing được kiểm soát.

## 5. Thiết kế schema của reason log

Một bản ghi có cấu trúc nên đủ để **tái dựng đường quyết định** mà không cần lưu đầy đủ dữ liệu nhạy cảm.

| Trường | Mục đích | Lưu ý |
| --- | --- | --- |
| eventType, eventVersion | Phân loại và phiên bản schema log | Ví dụ AUTHORIZATION_DECISION, version 1 |
| eventId | ID duy nhất của bản ghi | Dùng chống trùng trong log pipeline |
| decisionId | ID của một lần đánh giá quyền | Nhiều event ở PDP/PEP có thể tham chiếu cùng ID |
| occurredAt | Thời điểm quyết định | Theo đồng hồ đáng tin cậy phía server |
| requestId, traceId, operationId | Liên kết request, job hoặc thao tác nghiệp vụ | ID không phải bằng chứng quyền |
| actorId, principalType | Chủ thể được đánh giá | Có thể cần phân biệt user và service |
| tenantId | Tenant đang được bảo vệ | Không lấy nguyên từ body/query không xác thực |
| action | Hành động chuẩn hóa | Ví dụ invoice:read, role:grant |
| resourceType, resourceId | Đối tượng cụ thể | Có thể phải băm/ẩn theo phân loại dữ liệu |
| decision | Kết quả đánh giá | PERMIT/DENY/... theo enum |
| primaryReasonCode | Lý do chính theo taxonomy | Enum có version |
| contributingReasonCodes | Lý do phụ, nếu cần | Giới hạn số lượng/độ nhạy |
| policyId, policyVersion | Chính sách áp dụng | Truy vết thay đổi policy |
| evaluator, enforcementPoint | Nơi ra/thi hành quyết định | Phục vụ điều tra lệch PDP/PEP |
| scopeRef hoặc scopeFingerprint | Tham chiếu phạm vi dữ liệu hiệu lực | Tránh ghi danh sách bản ghi nhạy cảm |
| obligations | Điều kiện như MFA/approval cần đáp ứng | Ghi trạng thái, không ghi proof/OTP |
| evaluationStatus | Đánh giá hoàn tất hay gặp lỗi | Tách khỏi outcome nghiệp vụ |

### Ví dụ PERMIT có lý do

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-1001",
  "decisionId": "dec-2001",
  "requestId": "req-3001",
  "occurredAt": "2026-11-28T10:01:00Z",
  "actorId": "user-84",
  "principalType": "user",
  "tenantId": "tenant-a",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "inv-42",
  "decision": "PERMIT",
  "primaryReasonCode": "RESOURCE_ACL_GRANTED",
  "policyId": "invoice-access",
  "policyVersion": "v7",
  "evaluationStatus": "COMPLETE",
  "enforcementPoint": "invoice-api",
  "scopeFingerprint": "scope-ref-a10"
}
~~~

### Ví dụ DENY có lý do nội bộ

~~~json
{
  "eventType": "AUTHORIZATION_DECISION",
  "eventVersion": 1,
  "eventId": "evt-1002",
  "decisionId": "dec-2002",
  "requestId": "req-3002",
  "occurredAt": "2026-11-28T10:01:20Z",
  "actorId": "user-85",
  "principalType": "user",
  "tenantId": "tenant-b",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "restricted-resource-ref",
  "decision": "DENY",
  "primaryReasonCode": "TENANT_SCOPE_VIOLATION",
  "policyId": "invoice-access",
  "policyVersion": "v7",
  "evaluationStatus": "COMPLETE",
  "enforcementPoint": "invoice-api"
}
~~~

Trong ví dụ, **restricted-resource-ref** là tham chiếu được kiểm soát thay cho ID thực ở phạm vi audit không được phép tiết lộ thêm. Không nên truy vấn thêm metadata của tài nguyên ngoài tenant chỉ để làm đẹp bản ghi log. Một request không tìm thấy trong scope có thể được ghi **RESOURCE_NOT_VISIBLE** thay vì khẳng định TENANT_SCOPE_VIOLATION, vì hệ thống chưa chắc biết đối tượng có tồn tại ở tenant khác.

## 6. Lý do nội bộ và thông báo công khai

**Không serialize reasonCode nội bộ thành response theo mặc định.** Nhiều lý do bảo mật hữu ích cho quản trị nhưng không thích hợp để tiết lộ cho người gọi.

| Lý do nội bộ | Điều cần giữ bí mật | Phản hồi công khai ví dụ |
| --- | --- | --- |
| RESOURCE_ACL_NOT_GRANTED | Ai đang sở hữu/được chia sẻ đối tượng | 403 ACCESS_DENIED |
| TENANT_SCOPE_VIOLATION | Đối tượng có tồn tại ở tenant khác không | 404 NOT_FOUND nếu policy che tồn tại |
| MISSING_REQUIRED_PERMISSION | Tên quyền/role nhạy cảm | 403 ACCESS_DENIED |
| DATA_SCOPE_VIOLATION | Phòng ban hoặc tập bản ghi ngoài quyền | 403 ACCESS_DENIED |
| AUTHENTICATION_ASSURANCE_INSUFFICIENT | Chính sách rủi ro chi tiết | 403 STEP_UP_REQUIRED, chỉ khi đã qua quyền nền tảng |
| POLICY_DECISION_UNAVAILABLE | Hạ tầng nội bộ, địa chỉ PDP hoặc stack trace | 503 SERVICE_UNAVAILABLE |

**401 Unauthorized** thường dùng khi chưa có thông tin xác thực hợp lệ; **403 Forbidden** khi chủ thể đã biết nhưng không được làm; **404 Not Found** có thể dùng để tránh lộ sự tồn tại của tài nguyên; **503 Service Unavailable** cho sự cố đánh giá quyền tạm thời. Tên mã HTTP không thay thế enforcement. Mọi trường hợp không thể cho phép một cách đáng tin cậy đều phải dừng thao tác được bảo vệ.

Một phản hồi mẫu:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-3002

{
  "error": {
    "code": "ACCESS_DENIED",
    "message": "Bạn không có quyền thực hiện thao tác này.",
    "requestId": "req-3002"
  }
}
~~~

Log nội bộ vẫn có reasonCode đủ chi tiết để phân tích; client chỉ nhận mã công khai ổn định. Nếu chọn **404 để che giấu**, body, thông điệp và các yếu tố dễ quan sát khác cần nhất quán với trường hợp tài nguyên thật sự không tồn tại. Dù API trả 404, audit vẫn có thể ghi quyết định từ chối thích hợp trong phạm vi dữ liệu được phép truy vết.

## 7. Những lỗi sinh reason code từ exception

Một lỗi kỹ thuật không tự cho biết người dùng **không có quyền**. Phải phân biệt:

**Deny có căn cứ:** PDP nhận đủ dữ liệu và xác định resource ACL không cho phép hành động. Reason nên là RESOURCE_ACL_NOT_GRANTED.

**Không áp dụng policy:** Không có rule nào áp dụng cho tài nguyên. Trong mô hình default deny, PEP từ chối với NO_APPLICABLE_POLICY.

**Không thể đánh giá:** PDP timeout, thiếu thuộc tính bắt buộc, response policy không hợp lệ. Kết quả là INDETERMINATE với POLICY_DECISION_UNAVAILABLE hoặc REQUIRED_ATTRIBUTE_UNAVAILABLE, **fail closed**.

Không dùng mẫu nguy hiểm:

~~~typescript
// SAI: lỗi hạ tầng được biến thành một lý do cho phép.
try {
  return await policyEngine.evaluate(input);
} catch {
  return { decision: "PERMIT", reasonCode: "POLICY_FALLBACK" };
}
~~~

Cũng không nên bắt mọi exception rồi gắn reasonCode=MISSING_REQUIRED_PERMISSION: việc này khiến đội vận hành tưởng policy từ chối bình thường trong khi dịch vụ quyết định quyền đang bị lỗi.

### Phân biệt nhiều tầng lý do

Một truy vấn có thể bị từ chối do **resource state** trước khi policy chạy, do **PDP Deny**, hoặc do **PEP không thể áp dụng scope**. Nên ghi **evaluationStage** để tránh diễn giải sai:

~~~text
AUTHENTICATION
RESOURCE_RESOLUTION
POLICY_EVALUATION
OBLIGATION_CHECK
DATA_SCOPE_ENFORCEMENT
OPERATION_EXECUTION
~~~

Nếu tầng data access từ chối vì không thể áp dụng row filter, reason phải phản ánh vấn đề ở **DATA_SCOPE_ENFORCEMENT**, không ghi thành “PDP trả DENY” khi PDP chưa từng đưa ra kết quả đó.

## 8. Ví dụ TypeScript: reason code an toàn và kiểm tra chặt

Ví dụ sử dụng kết quả có kiểu rõ ràng. Các interface và repository là mô phỏng, nhưng trình tự bảo mật có thể áp dụng cho backend thực tế.

~~~typescript
type Principal = {
  id: string;
  tenantId: string;
  roles: string[];
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedWith: string[];
  classification: "internal" | "restricted";
};

type PermitReason =
  | "RESOURCE_ACL_GRANTED"
  | "OWNER_AND_SCOPE_GRANTED";

type DenyReason =
  | "MISSING_REQUIRED_PERMISSION"
  | "RESOURCE_ACL_NOT_GRANTED"
  | "DATA_SCOPE_VIOLATION";

type IndeterminateReason =
  | "POLICY_DECISION_UNAVAILABLE"
  | "REQUIRED_ATTRIBUTE_UNAVAILABLE";

type AuthzDecision =
  | { kind: "PERMIT"; reasonCode: PermitReason; policyVersion: string }
  | { kind: "DENY"; reasonCode: DenyReason; policyVersion: string }
  | { kind: "NOT_APPLICABLE"; reasonCode: "NO_APPLICABLE_POLICY" }
  | { kind: "INDETERMINATE"; reasonCode: IndeterminateReason };

async function evaluateDocumentRead(
  principal: Principal,
  document: DocumentResource
): Promise<AuthzDecision> {
  // Chặn vượt tenant trước khi tính quyền trên đối tượng.
  // Lớp gọi hàm phải kiểm tra resource visibility và log lý do
  // dưới dạng không tiết lộ ID của đối tượng ngoài tenant.
  if (document.tenantId !== principal.tenantId) {
    return {
      kind: "DENY",
      reasonCode: "DATA_SCOPE_VIOLATION",
      policyVersion: "v5"
    };
  }

  try {
    return await policyService.evaluate({
      subject: principal,
      action: "document:read",
      resource: document,
      context: { tenantId: principal.tenantId }
    });
  } catch (error) {
    operationalLogger.error("POLICY_EVALUATION_FAILED", {
      safeErrorClass: classifyErrorWithoutSecrets(error)
    });
    return {
      kind: "INDETERMINATE",
      reasonCode: "POLICY_DECISION_UNAVAILABLE"
    };
  }
}

async function readDocument(
  principal: Principal,
  documentId: string,
  requestId: string
) {
  // Không truy vấn tài nguyên tenant khác chỉ để biết nó tồn tại.
  const document = await documentRepo.findWithinTenant(
    documentId,
    principal.tenantId
  );
  if (!document) {
    await audit.record({
      eventType: "AUTHORIZATION_PRECHECK",
      requestId,
      actorId: principal.id,
      tenantId: principal.tenantId,
      action: "document:read",
      decision: "DENY",
      primaryReasonCode: "RESOURCE_NOT_VISIBLE"
    });
    throw publicNotFound();
  }

  const decision = await evaluateDocumentRead(principal, document);

  // Ghi lý do chuẩn hóa cùng context đáng tin cậy.
  await audit.record({
    eventType: "AUTHORIZATION_DECISION",
    requestId,
    actorId: principal.id,
    tenantId: principal.tenantId,
    action: "document:read",
    resourceType: "document",
    resourceId: document.id,
    decision: decision.kind,
    primaryReasonCode: decision.reasonCode,
    policyVersion:
      "policyVersion" in decision ? decision.policyVersion : null
  });

  switch (decision.kind) {
    case "PERMIT":
      return documentService.readWithinAuthorizedScope(
        principal, document
      );
    case "DENY":
    case "NOT_APPLICABLE":
      throw publicAccessDenied();
    case "INDETERMINATE":
      throw publicAuthorizationUnavailable();
    default:
      // Không có nhánh mặc định cho phép.
      throw publicAuthorizationUnavailable();
  }
}
~~~

**Giới hạn của ví dụ:** Một bản triển khai thực tế cần kiểm tra schema PDP trả về và tính hợp lệ của reasonCode trước khi ghi; không được ép kiểu response tùy ý thành AuthzDecision. Kết quả PERMIT có thể kèm phạm vi dòng/cột và các obligation bắt buộc; **readWithinAuthorizedScope** phải thực thi các giới hạn đó, thay vì tự động đọc toàn bộ document chỉ vì có PERMIT. Lựa chọn dùng DATA_SCOPE_VIOLATION cho tình huống tenant mismatch trong hàm minh họa có thể được thay bằng TENANT_SCOPE_VIOLATION nếu taxonomy enum được mở rộng; điều quan trọng là định nghĩa thống nhất giữa các service.

Hệ thống lớn nên tách **ReasonCode enum**, **PublicErrorCode enum** và **OperationalErrorCode enum** thành các cấu trúc rõ ràng. Logic mapping nằm ở một nơi được kiểm thử, tránh mỗi endpoint tự tạo mã lỗi khác nhau cho cùng tình huống.

## 9. Lý do của RBAC, ABAC, ACL và phạm vi dữ liệu

Để reason log hỗ trợ điều tra, cần biết **kiểu kiểm tra** nào thực sự tác động lên quyết định:

| Cơ chế | Tình huống cho phép | Tình huống từ chối |
| --- | --- | --- |
| **RBAC** | role Analyst có report:run | Thiếu report:export |
| **ABAC** | Đủ classification, department, time/context | Thiếu thuộc tính hoặc dataClass vượt mức được cấp |
| **Object-level ACL** | Report R17 đã chia sẻ cho Alice | Bob cùng role nhưng chưa có ACL trên R17 |
| **Tenant isolation** | Subject và resource cùng tenant hợp lệ | User tenant B cố truy cập tài nguyên tenant A |
| **Ownership** | Chủ sở hữu được sửa đối tượng của mình | Người dùng sửa đối tượng của người khác |
| **Separation of duties** | Người duyệt độc lập có quyền duyệt | Người tạo yêu cầu tự phê duyệt |

Ví dụ một quyết định từ chối có thể có các lý do ứng viên:

~~~text
primaryReasonCode: RESOURCE_ACL_NOT_GRANTED
contributingReasonCodes:
  - MISSING_REQUIRED_PERMISSION
policyId: report-export-policy
policyVersion: v12
~~~

Chỉ ghi **contributingReasonCodes** nếu engine thật sự đánh giá và phép ghi phù hợp với quy tắc riêng tư. Với mô hình short-circuit, nếu policy dừng ngay tại kiểm tra tenant, không được suy đoán thêm role/ACL của tài nguyên vốn không được phép xem.

### PERMIT có nghĩa vụ bổ sung

Một quyết định có thể là:

~~~text
basePermission = GRANTED
obligation = STEP_UP_REQUIRED
effectiveExecution = BLOCKED_UNTIL_STEP_UP
~~~

Trong trường hợp này **không nên ghi một sự kiện cuối cùng PERMIT cho hành động chưa được phép thực thi**. Có thể ghi kết quả trung gian với reasonCode AUTHENTICATION_ASSURANCE_INSUFFICIENT và trạng thái STEP_UP_REQUIRED. Chỉ khi chủ thể hoàn thành nghĩa vụ, policy được đánh giá lại và PEP chấp nhận thực thi thì mới ghi PERMIT cho bước thực thi tương ứng.

Đối với quyền nâng tạm thời hoặc break-glass, lý do có thể tham chiếu grant tạm thời đã được duyệt, người cấp quyền, phạm vi và hạn dùng thông qua ID được bảo vệ. Không lưu bí mật xác thực hoặc toàn bộ nội dung phiếu phê duyệt trong reason log.

## 10. Khi nào phải giữ lý do thô, khi nào chỉ ghi mã?

Một PDP đôi khi tạo **policy evaluation trace**: đường rule được xét, thuộc tính của người dùng, biểu thức Boolean, phiên bản dữ liệu và thông tin đối tượng. Trace này rất hữu ích khi debug nhưng có thể chứa nhiều dữ liệu nhạy cảm.

Nên phân biệt ba mức:

1. **Event lý do tiêu chuẩn:** decision, primaryReasonCode, policy/version, actor, action, resource reference, requestId. Đây là cấu trúc dùng thường xuyên.
2. **Diagnostic metadata có kiểm soát:** rule ID, evaluation stage, thời gian đánh giá, mã dependency bị lỗi, scope fingerprint. Chỉ bật khi cần và có kiểm soát.
3. **Detailed policy trace:** dành cho tình huống điều tra được phê duyệt, có giới hạn thời gian, quyền truy cập và cơ chế lọc phù hợp; không tự động ghi vào log đại trà.

**Không dùng exception.message hoặc JSON.stringify toàn bộ principal/resource làm reason.** Một message có thể chứa email, token, SQL parameter, đường dẫn nội bộ, dữ liệu khách hàng hoặc cấu trúc chính sách nhạy cảm. Cũng không lưu địa chỉ tài nguyên ngoài quyền trong log có thể được khách hàng tự tải xuống.

Trong các hệ thống nhiều tenant, ngay cả actorId và resourceId cũng có thể là dữ liệu nhạy cảm, cần phân quyền xem log, chính sách lưu giữ và giảm thiểu dữ liệu.

## 11. Mã lý do phải nhất quán qua cache, microservices và job

### Quyết định từ cache

Khi cache giữ một kết quả PERMIT hoặc DENY, log cần thể hiện **nguồn quyết định**:

~~~json
{
  "decision": "PERMIT",
  "primaryReasonCode": "RESOURCE_ACL_GRANTED",
  "decisionSource": "CACHE",
  "policyVersion": "v12",
  "decisionCreatedAt": "2026-11-28T09:00:00Z",
  "requestId": "req-3003"
}
~~~

Một quyết định cache chỉ hợp lệ nếu khóa bao gồm các thuộc tính có ảnh hưởng tới quyền: subject, tenant, action, resource, data scope và policy version khi phù hợp. Log reason không biến kết quả stale thành hợp lệ. Cần thiết kế TTL/invalidation để quyền bị thu hồi có hiệu lực theo chính sách; với hành động rủi ro cao, có thể bắt buộc đánh giá lại trước commit.

### Microservices

Service A xác thực caller, service B sở hữu tài nguyên. Nếu B đánh giá policy, reason chuẩn của B cần được ghi ở điểm B có ngữ cảnh tài nguyên thật. A không nên tự biến một response **403** từ B thành reason “người dùng chưa đăng nhập” nếu authentication đã thành công.

Log nên có **sourceService**, **decisionId**, **requestId/traceId**, **evaluationStage**, và phân biệt:

- **callingServiceId:** danh tính workload/service đang gọi.
- **effectiveSubjectId:** người dùng hoặc subject cuối cùng có quyền đang được xét.
- **initiatingActorId:** người thực sự khởi tạo khi có delegation/impersonation.

Những trường này chỉ được gắn dựa trên ngữ cảnh ủy quyền đã xác minh, không lấy từ header tự do của client.

### Background jobs

Job export có thể được tạo khi Alice có quyền, rồi chạy sau khi Alice mất quyền. Reason log lúc tạo job không đủ chứng minh quyền lúc thực thi. Nếu policy yêu cầu tái kiểm tra, worker phải ghi **quyết định mới** tại thời điểm chạy, có jobId, initiatingActorId, tenantId, policyVersion và reason riêng.

Một retry có thể tạo nhiều decision event. Nên giữ **operationId** để phân biệt số lần kiểm tra quyền và số hiệu ứng nghiệp vụ; reason log không đồng nghĩa với action outcome.

## 12. Bảo vệ log reason và phòng rò rỉ thông tin

Reason log là dữ liệu bảo mật có giá trị. Bản ghi có thể tiết lộ ai có quyền đặc biệt, tài nguyên nào tồn tại, vai trò nào được cấp, những sự kiện bị từ chối và thiết kế chính sách nội bộ.

Biện pháp:

- **Data minimization:** chỉ ghi các thuộc tính cần thiết; dùng mã enum, tham chiếu hoặc fingerprint có bảo vệ cho dữ liệu nhạy cảm.
- **Structured logging:** cố định schema, kiểu dữ liệu và giới hạn kích thước; escape/normalize chuỗi không tin cậy để chống log injection.
- **Authorization cho log API:** chỉ người vận hành/kiểm toán được cấp quyền mới xem, tìm kiếm hoặc xuất log; giữ cách ly tenant.
- **Retention:** xác định thời hạn lưu theo rủi ro, nhu cầu điều tra và quy định áp dụng; tránh lưu vô hạn dữ liệu định danh.
- **Integrity:** kiểm soát sửa/xóa, phân quyền ghi, có thể dùng append-only storage hoặc cơ chế chống sửa theo yêu cầu.
- **Secrets redaction:** không ghi credential, cookie, bearer token, OTP, secret, raw payload nhạy cảm hoặc số tài khoản đầy đủ.
- **Correlation an toàn:** dùng requestId và decisionId để tra cứu, không dùng chúng làm bằng chứng cấp quyền.

### Vấn đề enumeration

Nếu API trả:

~~~text
404: Report R18 không tồn tại.
403: Report R17 tồn tại nhưng thuộc tenant khác.
~~~

thì người gọi có thể đoán tài nguyên nào tồn tại. Trong trường hợp chính sách che giấu, cả hai nhánh nên trả phản hồi công khai nhất quán như **NOT_FOUND**. Log nội bộ chỉ ghi điều thực sự đã biết, ví dụ RESOURCE_NOT_VISIBLE. Nếu server không truy vấn được ngoài tenant, **không giả định** rằng resource thuộc tenant khác.

## 13. Độ tin cậy của reason log và xử lý lỗi logging

Một hệ thống có thể **ra quyết định đúng nhưng ghi log thất bại**. Cần định nghĩa trước cách xử lý theo mức độ rủi ro:

| Tình huống | Hành vi đề xuất |
| --- | --- |
| Ghi operational log ở endpoint đọc ít nhạy cảm bị lỗi | Có thể tiếp tục nếu policy cho phép, đồng thời cảnh báo/ghi metric |
| Audit của hành động cấp role đặc quyền là bắt buộc | Không commit khi không bảo đảm audit theo chính sách |
| PDP timeout, reasonCode không lấy được | Fail closed; ghi mã INDETERMINATE/UNAVAILABLE từ tầng thực thi nếu còn khả năng |
| Audit sink tạm ngừng sau commit với outbox | Giữ event đã ghi bền vững trong outbox, retry và giám sát backlog |
| Không thể phân loại exception | Dùng mã ổn định UNKNOWN_EVALUATION_FAILURE, không phát tán exception thô |

Với thay đổi nhạy cảm, có thể ghi **authorization decision + business mutation + audit outbox** trong cùng database transaction, sau đó chuyển event sang audit store. Đây là cách hạn chế việc thay đổi đã commit nhưng không có sự kiện tương ứng. Tuy nhiên, outbox bảo đảm bản ghi trong database nghiệp vụ, **không đồng nghĩa** audit store đã nhận ngay; cần giám sát retry, độ trễ và dead-letter handling.

Không được dùng việc ghi log thành công như tín hiệu cấp quyền. **PEP phải chặn hoặc cho phép dựa trên quyết định chính sách hợp lệ**, kể cả khi một event reason chưa thể gửi tới nơi tổng hợp.

## 14. Theo dõi chất lượng taxonomy và phát hiện bất thường

Reason code có ích để đo các xu hướng:

| Chỉ số | Điều có thể phát hiện |
| --- | --- |
| DENY theo primaryReasonCode | Policy nào thường từ chối, nơi UI dẫn người dùng sai quyền |
| INDETERMINATE/POLICY_DECISION_UNAVAILABLE | Sự cố PDP/attribute provider hoặc lỗi tích hợp |
| NO_APPLICABLE_POLICY tăng sau deploy | Thiếu rule cho action/resource mới |
| TENANT_SCOPE_VIOLATION hoặc RESOURCE_NOT_VISIBLE tăng | Thử IDOR/BOLA, link lỗi hoặc truy cập sai tenant |
| STEP_UP_REQUIRED tăng | Thay đổi policy rủi ro hoặc hành vi của người dùng |
| PERMIT bằng grant tạm thời tăng | Sử dụng đặc quyền JIT/break-glass cần rà soát |
| Lý do UNKNOWN tăng | Lỗi schema, mapping hoặc thiếu instrumentation |

Không kết luận có tấn công chỉ từ một reasonCode; các trường hợp truy cập sai có thể do bug client, link cũ hoặc thay đổi quyền hợp lệ. Kết hợp tần suất, chủ thể, nguồn request, policy version, hành động, tài nguyên và kết quả nghiệp vụ.

### Kiểm soát cardinality

Không đưa resourceId, userId hoặc nội dung message tự do vào **tên reasonCode** hay label metric dùng để tổng hợp số liệu. Một metric như:

~~~text
authorization_decisions_total{
  decision="DENY",
  reason="RESOURCE_ACL_NOT_GRANTED",
  action="report:export"
}
~~~

thường dễ tổng hợp hơn việc tạo reason duy nhất cho từng user hoặc report. Các ID chi tiết có thể nằm trong log/audit được bảo vệ, còn metric dùng label có số lượng giá trị được quản lý.

Khi thay đổi taxonomy, nên version hóa schema, công bố danh sách mã hợp lệ và cập nhật dashboard/test cùng lúc. Không âm thầm đổi ý nghĩa của **MISSING_REQUIRED_PERMISSION** giữa các phiên bản chính sách.

## 15. Tình huống thực hành: truy cập báo cáo của nhiều tenant

Hệ thống SaaS có hai tenant **T-A** và **T-B**:

| Chủ thể hoặc tài nguyên | Thông tin |
| --- | --- |
| Alice | Analyst thuộc T-A, có report:run và quyền trên R17, chỉ đọc D1 |
| Bob | Analyst thuộc T-A, có report:run nhưng chưa được chia sẻ R17 |
| Carol | Exporter thuộc T-A, có report:run và report:export trên R17 |
| Dave | Admin thuộc T-B, không có quyền trên tài nguyên T-A |
| Report R17 | Thuộc T-A, dữ liệu D1 và D2 |

Backend tải report theo tenant, đánh giá RBAC/ACL/ABAC, áp dụng phạm vi dữ liệu và trả quyết định. Hệ thống có policy version v12.

### Bài tập

Hãy xác định **decision**, **primaryReasonCode nội bộ**, **phản hồi công khai** và hành vi thực thi trong từng trường hợp:

1. Alice chạy R17, yêu cầu dữ liệu D1.
2. Alice chạy R17 nhưng cố lấy cả dữ liệu D2.
3. Bob gọi API chạy R17 trực tiếp bằng ID.
4. Dave thay tenantId trên URL rồi gọi R17.
5. Carol được phép export R17 nhưng data warehouse timeout khi job chạy.
6. Policy engine lỗi khi đánh giá report:export của Carol.
7. Người có quyền export bị yêu cầu step-up nhưng chưa hoàn thành.
8. Alice chạy cùng report qua hai service; cả PDP và PEP cùng ghi reason cho một decisionId.

### Gợi ý đáp án

| Tình huống | Decision / reason | Phản hồi và thực thi |
| --- | --- | --- |
| 1 | PERMIT / RESOURCE_ACL_GRANTED hoặc code phù hợp với kết hợp ACL và data scope | Chỉ trả D1; log scope thực thi |
| 2 | DENY / DATA_SCOPE_VIOLATION, hoặc PERMIT cho phần giao hợp lệ nếu hợp đồng API quy định lọc | Tuyệt đối không trả D2; log đúng hành vi đã chọn |
| 3 | DENY / RESOURCE_ACL_NOT_GRANTED | 403 hoặc 404 theo chính sách; không đọc R17 |
| 4 | DENY / RESOURCE_NOT_VISIBLE hoặc TENANT_SCOPE_VIOLATION nếu đã xác minh hợp lệ | Che sự tồn tại theo policy; không truy cập tenant A |
| 5 | PERMIT / EXPORT_PERMISSION_GRANTED, sau đó outcome FAILED / DATA_SOURCE_TIMEOUT | Không ghi DENY giả cho policy; liên kết event bằng operationId |
| 6 | INDETERMINATE / POLICY_DECISION_UNAVAILABLE | 503 hoặc lỗi phù hợp; fail closed, không export |
| 7 | STEP_UP_REQUIRED / AUTHENTICATION_ASSURANCE_INSUFFICIENT | Chặn thực thi; chỉ khởi tạo bước xác minh khi quyền nền tảng hợp lệ |
| 8 | Hai event có thể tham chiếu cùng decisionId và phân biệt eventSource | Không đếm thành hai lần cấp quyền độc lập |

## 16. Ma trận kiểm thử log reason

| Kiểm thử | Kỳ vọng |
| --- | --- |
| PERMIT do role hợp lệ | Reason phản ánh permission đã kiểm tra, có policy version |
| PERMIT do ACL đối tượng | Reason cho phép dựa đúng ACL, không chỉ suy diễn từ role |
| Người dùng thiếu action permission | DENY với mã nội bộ ổn định, không trả quyền chi tiết ra client |
| Truy cập resource ngoài tenant | Không lộ resource; reason không chứa dữ liệu chưa được phép biết |
| Yêu cầu vượt row/field scope | Không trả dữ liệu bị cấm; reason phản ánh ràng buộc |
| PDP trả NOT_APPLICABLE | Default deny, ghi NO_APPLICABLE_POLICY |
| PDP timeout hoặc response sai schema | Fail closed; reason INDETERMINATE thích hợp |
| Authentication thất bại trước PDP | Không bịa sự kiện PERMIT/DENY từ policy chưa chạy |
| Chưa đáp ứng step-up hoặc approval | Không log PERMIT cuối cho hành động chưa được thực thi |
| Policy version thay đổi sau deploy | Reason gắn đúng phiên bản được dùng để đánh giá |
| Cache trả decision đã hết hạn | Không dựa vào PERMIT stale; log nguồn quyết định và tái kiểm tra |
| Job chạy sau khi quyền bị thu hồi | Decision tại thời điểm thực thi phản ánh quyền mới |
| Hai service log cùng decisionId | Có thể liên kết và phân biệt nguồn, tránh đếm trùng |
| Client gửi reasonCode giả | Backend không chấp nhận reason do client tự khai |
| Reason chứa newline hoặc ký tự điều khiển | Structured log chống chèn dòng giả |
| Audit sink không hoạt động với hành động bắt buộc kiểm toán | Không commit nếu không đáp ứng được yêu cầu audit |
| Request chứa token, dữ liệu cá nhân | Reason log không lộ secret/raw payload |

Test nên chạy ở **API/service integration level** với nhiều principal, ít nhất hai tenant và những policy có rule rõ ràng. Ngoài kiểm tra event được ghi, cần khẳng định **quyền thực tế đã được thực thi đúng**; một event mang mã DENY vẫn không an toàn nếu endpoint trả dữ liệu.

### Ví dụ assertion trong test

~~~typescript
it("logs a stable deny reason without revealing ACL details", async () => {
  await fixture.createReport({
    id: "R17",
    tenantId: "T-A"
  });
  await fixture.createUser({
    id: "bob",
    tenantId: "T-A",
    permissions: ["report:run"]
  });

  const response = await api.runReportAs("bob", "R17");

  expect(response.status).toBe(403);
  expect(response.body.error.code).toBe("ACCESS_DENIED");
  expect(JSON.stringify(response.body)).not.toContain(
    "RESOURCE_ACL_NOT_GRANTED"
  );

  const events = await auditSink.byRequestId(
    response.headers["x-request-id"]
  );
  const deny = events.find(
    (event: any) => event.eventType === "AUTHORIZATION_DECISION"
  );

  expect(deny).toMatchObject({
    actorId: "bob",
    tenantId: "T-A",
    action: "report:run",
    resourceId: "R17",
    decision: "DENY",
    primaryReasonCode: "RESOURCE_ACL_NOT_GRANTED"
  });
  expect(deny.policyVersion).toBeDefined();
});
~~~

Đây là mã test minh họa, giả định API hợp đồng trả 403 cho tình huống ACL thiếu. Nếu sản phẩm che giấu resource, test có thể kỳ vọng 404 với body NOT_FOUND; **event nội bộ và thực thi quyền vẫn phải đúng theo policy**.

## 17. Checklist đưa vào sản phẩm

- [ ] Mỗi decision quan trọng có reasonCode ổn định, được tạo từ bước kiểm tra thực tế.
- [ ] Phân biệt decision, reason, operational error và outcome nghiệp vụ.
- [ ] Có taxonomy cho PERMIT, DENY, NOT_APPLICABLE, INDETERMINATE và nghĩa vụ bổ sung.
- [ ] Mã lý do được định nghĩa và version hóa tập trung; không dùng message tự do làm enum.
- [ ] Có chính sách chọn primary reason và contributing reasons, tránh suy luận khi chưa đánh giá.
- [ ] Ghi actor, tenant, action, resource reference, policy ID/version, decisionId và requestId từ nguồn tin cậy.
- [ ] Phản hồi công khai dùng mã lỗi riêng, không tiết lộ ACL, tenant khác hoặc rule nội bộ.
- [ ] PDP, PEP, service và job log theo đúng evaluation stage, có thể đối soát bằng ID.
- [ ] Lý do gắn với effective data scope và nghĩa vụ khi những yếu tố này ảnh hưởng quyền.
- [ ] Log không ghi token, credential, raw request, dữ liệu nhạy cảm hoặc policy trace không cần thiết.
- [ ] Tìm kiếm, export và xem log có authorization và cách ly tenant; schema chống log injection.
- [ ] Audit bắt buộc có lưu bền vững và quy trình xử lý khi sink lỗi.
- [ ] Metric lý do có cardinality kiểm soát và không đếm trùng quyết định qua retry/microservices.
- [ ] Test xác minh cả lý do trong log lẫn hành vi chặn/cho phép thực tế ở server.

**Ghi nhớ:** Ghi lý do phân quyền giúp trả lời **vì sao** hệ thống cho phép, từ chối hoặc không xác định được quyền truy cập. Một reason log đúng phải gắn với quyết định thực sự, có ngữ cảnh và phiên bản chính sách đáng tin cậy, tránh làm lộ dữ liệu ngoài quyền và được đối chiếu với hành động mà PEP đã thực thi.
