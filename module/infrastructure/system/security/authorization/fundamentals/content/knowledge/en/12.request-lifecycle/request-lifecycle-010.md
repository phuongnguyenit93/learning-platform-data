# Theo dõi sau request — Truy vết quyết định và kết quả phân quyền

## Mục tiêu học tập

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một yêu cầu truy cập được đánh giá theo **principal, action, resource và context**. Tuy nhiên, việc bảo vệ không kết thúc khi PDP trả **PERMIT** hoặc **DENY**, hay khi API gửi phản hồi HTTP. Sau request, hệ thống còn cần biết điều gì đã thực sự được thực thi, dữ liệu nào đã thay đổi, tác vụ bất đồng bộ ra sao và có dấu hiệu lỗ hổng truy cập hay không.

Bài **Theo dõi sau request**, thuộc chương **Request lifecycle**, giúp người học:

1. Phân biệt **xác thực**, **quyết định phân quyền**, **thực thi quyết định** và **kết quả nghiệp vụ**.
2. Liên kết dấu vết từ API/PEP, PDP/PIP, cơ sở dữ liệu, hàng đợi và worker bằng ID tương quan.
3. Thiết kế security audit event có chủ thể, hành động, tài nguyên, tenant, phiên bản chính sách, lý do, kết quả và nguồn dữ liệu đáng tin cậy.
4. Áp dụng logging, tracing, metrics, detection, audit bền vững và đối soát để phát hiện BOLA/IDOR hoặc rò rỉ xuyên tenant.
5. Theo dõi sự kiện khi HTTP đã kết thúc, đặc biệt đối với job, retry, thu hồi quyền, cache và sự cố phân quyền.
6. Viết kiểm thử xác minh không chỉ HTTP status mà cả side effect, audit và quyền truy cập thực tế.

## 1. Theo dõi sau request nghĩa là gì?

**Theo dõi sau request (post-request tracking)** là việc ghi nhận, tương quan, quan sát và kiểm tra những sự kiện xảy ra trong hoặc sau khi một yêu cầu được xử lý, nhằm trả lời:

- Ai yêu cầu? Principal đã được xác thực là ai? Có actor service và effective user riêng không?
- Action nào được yêu cầu? Resource thực nào, thuộc tenant nào, được xét theo context nào?
- Quy tắc RBAC/ABAC, ACL đối tượng, role hay membership nào tạo quyết định?
- PEP đã chặn hoặc cho phép đúng với quyết định PDP chưa?
- Mutation, file download, export hoặc job đã thực sự xảy ra không?
- Có truy cập vượt quyền, kết quả bị áp dụng sai request, sự kiện bị mất hoặc quyền cũ còn tồn tại không?

**Audit không thay thế authorization.** Hệ thống phải kiểm tra quyền **trước** khi trả dữ liệu hoặc thực hiện action. Theo dõi sau request giúp phát hiện sai lệch, điều tra, đối soát và cải thiện kiểm soát.

Ví dụ: API nhận yêu cầu xuất hóa đơn, PDP **PERMIT**, PEP tạo job và trả **202 Accepted**. Worker chưa chắc đã xuất dữ liệu. Nếu user bị thu hồi quyền trước khi worker chạy, job có thể bị **DENY**. Dashboard chỉ dựa trên HTTP 202 mà ghi **export completed** sẽ sai.

Ngược lại, API có thể trả **403 Forbidden** nhưng code đã ghi dữ liệu trước khi chạy authorization guard. Đây là lỗ hổng nghiêm trọng vì response 403 không chứng minh side effect chưa xảy ra.

### 1.1. Bốn lớp kết quả cần tách biệt

| Kết quả | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication result** | Caller có danh tính hợp lệ không? | Token được xác minh thành usr-42 |
| **Authorization decision** | Principal được phép thực hiện action trên resource không? | PDP trả DENY vì sai tenant |
| **Enforcement outcome** | PEP đã thực thi quyết định đúng không? | PEP chặn trước khi truy cập DB |
| **Execution outcome** | Nghiệp vụ đã thực sự làm gì? | Mutation committed, conflict, queued, failed |

Với job bất đồng bộ, cần thêm **completion outcome** vì kết quả cuối chỉ xuất hiện sau khi HTTP đã đóng.

**PERMIT không đồng nghĩa thao tác thành công. DENY không bảo đảm hành động đã bị chặn nếu PEP có bug. HTTP 202 là nhận xử lý, không phải hoàn thành.**

## 2. Theo dõi nằm ở đâu trong request lifecycle?

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["Xác thực principal"]
    B -->|"Không hợp lệ"| U["401 / chặn"]
    B -->|"Hợp lệ"| C["Xác định action, resource và tenant thật"]
    C --> D["PEP yêu cầu PDP quyết định"]
    D --> E{"Quyết định?"}
    E -->|"DENY / NOT_APPLICABLE / lỗi"| X["PEP chặn"]
    E -->|"PERMIT hợp lệ"| F["Thực thi obligation và nghiệp vụ"]
    F --> G{"Kết quả"}
    G --> H["Đồng bộ: committed / conflict / failed"]
    G --> J["Bất đồng bộ: enqueue, trả 202"]
    J --> K["Worker thực thi theo policy"]
    K --> L["completed / denied / failed"]
    U --> T["Audit + trace + metrics"]
    X --> T
    H --> T
    J --> T
    L --> T
~~~

Các sự kiện theo dõi có thể phát sinh **trong lúc request đang chạy** và được **tổng hợp, đối soát sau request**. Không nên chờ đến cuối rồi mới cố suy đoán các hành động đã xảy ra.

Trong kiến trúc phân quyền:

- **PEP (Policy Enforcement Point):** ghi request đã được chặn/cho phép, action thực, status, kết quả thực thi và obligation đã áp dụng.
- **PDP (Policy Decision Point):** ghi quyết định và phiên bản policy, lý do từ chối hoặc loại lỗi đánh giá ở mức cần thiết.
- **PIP (Policy Information Point):** cung cấp quan hệ membership, owner, ACL, trạng thái tài nguyên có thẩm quyền; có thể tham chiếu phiên bản dữ liệu thay vì log toàn bộ nội dung nhạy cảm.
- **PAP (Policy Administration Point):** ghi thay đổi role, grant, policy và phê duyệt; dữ liệu này giúp giải thích tại sao request trước được PERMIT nhưng request sau bị DENY.
- **Database/worker/event consumer:** ghi transaction commit, job lifecycle và kết quả side effect.

Mỗi thành phần có thể lưu sự kiện riêng, nhưng **cần mã tương quan và hợp đồng trường thống nhất**.

## 3. Dữ liệu tối thiểu cho một audit event

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| eventId | evt-920 | ID sự kiện, hỗ trợ chống xử lý trùng |
| timestamp | 2026-11-28T10:20:00Z | Thời điểm ở server, định dạng UTC |
| requestId, traceId | req-281, trace-77 | Ghép sự kiện API, PDP và downstream |
| actorPrincipalId, kind | usr-42, user | Caller thực sự được xác minh |
| effectivePrincipalId | usr-42 hoặc user được service đại diện | Tránh nhầm service identity với user |
| action | invoice.export | Hành động nghiệp vụ được chuẩn hóa |
| resourceType, resourceId | invoice, inv-811 | Đúng tài nguyên đã yêu cầu |
| tenantId | north | Tenant thực của resource hoặc scope đã kiểm chứng |
| policyVersion | policy-v18 | Phiên bản chính sách |
| authorizationDecision | PERMIT / DENY | Kết quả cuối của PDP/policy |
| decisionReason | missing_scope / tenant_mismatch | Mã lý do an toàn |
| enforcementOutcome | blocked / allowed | PEP đã chặn hay cho đi tiếp |
| executionOutcome | committed / queued / conflict / failed | Kết quả nghiệp vụ riêng |
| sourceService | invoice-api-prod | Nguồn tạo sự kiện có thẩm quyền |
| jobId / attempt | job-91 / 2 | Liên kết tác vụ bất đồng bộ và retry |

Không phải sự kiện nào cũng có đầy đủ trường. Khi request bị chặn ngay ở authentication, không nên bịa principal hay resource thật. Dùng **null/unknown** với ý nghĩa rõ ràng.

Ví dụ JSON:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-920",
  "occurredAt": "2026-11-28T10:20:00Z",
  "requestId": "req-281",
  "traceId": "trace-77",
  "sourceService": "invoice-api-prod",
  "actorPrincipal": {
    "kind": "user",
    "id": "usr-42"
  },
  "effectivePrincipalId": "usr-42",
  "action": "invoice.export",
  "resource": {
    "type": "invoice",
    "id": "inv-811",
    "tenantId": "north",
    "version": 8
  },
  "authorization": {
    "decision": "PERMIT",
    "reason": "matching_export_grant",
    "policyVersion": "policy-v18"
  },
  "enforcementOutcome": "allowed",
  "executionOutcome": "queued",
  "jobId": "job-91"
}
~~~

Đây là metadata minh họa. Không ghi **access token, session cookie, refresh token, private key, mật khẩu, full body hoặc nội dung hóa đơn** vào audit.

### 3.1. Không tin giá trị do client tự khai

Request có thể chứa **X-User-Id**, **X-Tenant-Id**, **role**, **isAdmin**, ownerId và requestId tự chọn. Chúng không phải bằng chứng quyền:

- Principal phải đến từ session/token đã xác minh hoặc workload identity tin cậy.
- Action phải được server ánh xạ từ endpoint và ý nghĩa nghiệp vụ.
- Tenant/resource thật phải tải từ kho dữ liệu đáng tin cậy hoặc PIP.
- Policy version và decision do hệ thống phân quyền cung cấp, không lấy trong body.
- Request ID do client gửi cần được validate, giới hạn kích thước; nên có serverRequestId riêng để chống giả mạo/collision/log injection.
- Reason và outcome phải phản ánh điều hệ thống đã làm, không phản ánh khẳng định của người gọi.

Audit ghi sai nguồn có thể khiến điều tra sai, ngay cả khi enforcement đã bảo vệ dữ liệu đúng.

## 4. Correlation sau HTTP request

Trong hệ thống nhiều dịch vụ, một request có thể tạo các span/sự kiện: gateway → PEP → PDP/PIP → database → queue → worker → storage. Cần phân biệt:

- **requestId/traceId:** gắn với yêu cầu HTTP và đường gọi đồng bộ.
- **operationId/jobId:** gắn với tác vụ nghiệp vụ tiếp diễn ngoài HTTP.
- **eventId:** gắn với từng sự kiện để deduplicate.
- **aggregateVersion/resourceVersion:** giúp tái dựng thứ tự thay đổi dữ liệu.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP / API
    participant D as PDP
    participant Q as Queue
    participant W as Worker
    participant L as Audit

    C->>E: POST export (req-281)
    E->>D: authorize usr-42, invoice.export, inv-811
    D-->>E: PERMIT, policy-v18
    E->>Q: enqueue job-91
    E-->>C: 202 Accepted, job-91
    E->>L: req-281: allowed / queued
    Q->>W: execute job-91
    W->>D: authorize theo chính sách job
    D-->>W: DENY nếu grant đã bị thu hồi
    W->>L: job-91: denied, không xuất dữ liệu
~~~

**Mỗi thao tác được ghi nhận theo trạng thái thực của nó.** HTTP 202 không thể được tự động tính là một bản export completed.

Log từ nhiều máy có thể đến **lệch thứ tự** vì retry, độ trễ queue và đồng hồ không đồng bộ. Dùng occurredAt và ingestedAt khi cần, sequence/version của đối tượng, ID job và attempt number; không suy transaction đã commit chỉ vì một event bắt đầu xử lý đã được phát.

### 4.1. Quyết định, thực thi và hậu quả

| Authorization | Enforcement | Execution | Diễn giải |
| --- | --- | --- | --- |
| DENY | blocked | not_started | Đúng: hành động bị chặn |
| PERMIT | allowed | committed | Được phép và thực thi thành công |
| PERMIT | allowed | conflict | Có quyền, nhưng dữ liệu/version xung đột |
| PERMIT | allowed | queued | Mới nhận job; chưa hoàn tất |
| PERMIT | blocked | not_started | Có thể do obligation không thể thực thi hoặc policy bổ sung |
| DENY | allowed | committed | **Bất thường nghiêm trọng:** nghi bypass PEP |
| INDETERMINATE | blocked | not_started | Fail closed khi không đánh giá được |
| unknown | allowed | committed | Cần điều tra: thiếu audit hoặc thiếu kiểm soát |

Một PERMIT cho **một** resource không cho phép xử lý những resource khác trong lô. Audit phải phản ánh đúng tập đối tượng mà code thực sự tác động.

### 4.2. HTTP status không nói hết sự thật

- **401:** thiếu bằng chứng xác thực hợp lệ; không phải quyết định về mọi permission.
- **403:** bị chặn theo chính sách, nhưng phải kiểm thử rằng không có side effect trước khi chặn.
- **404:** có thể che giấu resource không được phép truy cập; không suy rằng resource chắc chắn không tồn tại.
- **200/204:** kết quả API theo hợp đồng, không tự chứng minh PDP được gọi đúng.
- **202:** request/job được tiếp nhận, không phải hoàn thành.
- **409/412:** xung đột trạng thái hoặc phiên bản, có thể xảy ra sau PERMIT.
- **5xx:** lỗi hệ thống; cần xác minh mutation có commit một phần hay không.

## 5. Theo dõi BOLA/IDOR và ranh giới tenant

Giả sử user usr-42 là viewer trong tenant **north**, nhưng document **doc-99** thuộc **south**. Client gọi:

~~~http
GET /api/tenants/north/documents/doc-99 HTTP/1.1
Authorization: Bearer <access-token>
~~~

PEP phải tải document thực, xác minh tenant south, xét quyền trên doc-99 rồi **DENY** nếu không có grant hợp lệ.

Audit nên phân biệt:

- **requestedTenantId** (nếu cần cho điều tra): north từ URL, là đầu vào client.
- **resourceTenantId**: south từ kho dữ liệu, là thông tin có thẩm quyền.
- Principal đã xác thực, action document.read, resource doc-99.
- Decision DENY, reason tenant_mismatch và enforcement blocked.
- Request ID, service PEP và policy version.

Không dùng tenant tự khai làm tenant thực trong bản ghi security audit. Khi người dùng liên tục thử nhiều ID và tenant, hệ thống có thể tạo detection finding, nhưng **nhiều DENY chưa tự chứng minh có tấn công**: có thể client đang cấu hình sai.

Với API danh sách, search và export, kiểm tra thêm **kết quả trả về được lọc theo từng object hay chưa**. Không chỉ kiểm tra quyền đối với endpoint list rồi trả tất cả dữ liệu. Theo dõi số lượng, scope filter và tín hiệu scope_violation ở server; không log toàn bộ nội dung nhạy cảm.

## 6. Phân biệt audit, access log, trace, metric và business event

| Loại tín hiệu | Mục đích | Giới hạn |
| --- | --- | --- |
| **Security audit** | Bằng chứng ai được/bị từ chối, policy nào và thay đổi nào | Cần nguồn tin cậy, bảo vệ quyền đọc/ghi và thời hạn lưu |
| **HTTP access log** | Lưu lượng, route, status, latency | Không nói hết kết quả bất đồng bộ hoặc chính sách |
| **Distributed trace** | Truy vết đường gọi PEP/PDP/DB/worker | Có thể sampling, không nên mang secret/PII |
| **Metric** | Tổng hợp và cảnh báo theo action, decision, service | Không thích hợp làm bằng chứng từng resource |
| **Business event** | Diễn đạt thay đổi nghiệp vụ như export queued/completed | Cần tương quan với authorization và commit |
| **Detection finding** | Kết quả phát hiện hoạt động bất thường | Là tín hiệu điều tra, không phải kết luận vi phạm |

Các tín hiệu này **bổ sung** nhau. Sampling tracing để giảm chi phí không đồng nghĩa được phép bỏ những sự kiện audit bắt buộc cho hành động nhạy cảm.

## 7. Audit sau request bất đồng bộ

Với job tạo bởi HTTP 202, vòng đời tiếp theo cần theo dõi riêng:

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Queued --> Cancelled
    Running --> Completed
    Running --> Denied
    Running --> Failed
    Failed --> Queued: Retry có kiểm soát
    Completed --> [*]
    Denied --> [*]
    Cancelled --> [*]
~~~

Mỗi job nên có: **jobId**, parentRequestId, actorServiceId, effectivePrincipalId nếu có, action, tenant, resource scope, delegation reference, trạng thái, attemptNumber, timestamp và kết quả cuối.

**Ủy quyền tại enqueue hay tại thực thi?** Phải chọn chính sách rõ ràng:

1. Worker **kiểm tra lại quyền** tại thời điểm chạy; khi grant bị thu hồi thì job DENY.
2. Hoặc sử dụng **ủy quyền đã chốt** có nguồn tin cậy, scope, expiry, revocation và giới hạn resource được định nghĩa rõ.

Không mặc nhiên cho rằng PERMIT lúc enqueue cấp quyền cho mọi bước sau. Service principal của worker có thể có quyền kỹ thuật rộng, nhưng không được dùng quyền đó để vượt scope user được đại diện (**confused deputy**).

Retry có thể tạo side effect trùng. Dùng jobId/idempotency key, unique constraint/transaction và attemptNumber để biết đó là **nhiều lần thử cùng job**, không phải nhiều yêu cầu hợp lệ khác nhau.

## 8. Từ audit đến phát hiện hành vi bất thường

| Dấu hiệu | Khả năng cần điều tra | Hướng xử lý |
| --- | --- | --- |
| Một principal thử hàng loạt ID và nhận DENY | Dò ID/BOLA hoặc client lỗi | Phân tích user, IP, tenant, route; rate limit khi phù hợp |
| Tăng request bị tenant_mismatch | Thử vượt tenant hoặc bug ánh xạ tenant | Kiểm tra PEP và quyền object-level |
| Decision DENY nhưng transaction committed | PEP bypass, thứ tự middleware sai hoặc audit sai | Ưu tiên cao, bảo toàn bằng chứng |
| Xuất dữ liệu nhạy cảm tăng đột biến | Lạm dụng quyền export hoặc nghiệp vụ hợp lệ bất thường | Kiểm tra grant, approval, scope và owner |
| Role/grant thay đổi ngay trước thao tác nhạy cảm | Có thể là hoạt động quản trị hợp lệ hoặc đáng ngờ | Liên kết audit PAP với action/PEP |
| Tăng INDETERMINATE/PDP timeout | Sự cố PDP/PIP hoặc tấn công gây quá tải | Đảm bảo fail closed và điều tra nguồn lỗi |
| Worker hoàn thành job sau khi user bị thu hồi | Có thể sai mô hình delegation/revocation | Kiểm tra policy tại thời điểm thực thi |
| Audit pipeline trễ hoặc thiếu event | Mất khả năng điều tra, có thể thiếu dấu vết | Cảnh báo, retry, đối soát event với DB |

Alert là **tín hiệu**, không tự chứng minh ý đồ xấu. Nên dùng baseline theo service/action/tenant và mức độ nhạy cảm để giảm false positive.

### 8.1. Quy trình xử lý một finding

1. Thu thập eventId, requestId, traceId, principal và khung thời gian.
2. Đối chiếu quyết định PDP với enforcement PEP và transaction/job thực tế.
3. Kiểm tra độ tin cậy của event, khả năng mất log hoặc sai correlation.
4. Xác định phạm vi tài nguyên/tenant có thể đã bị lộ hoặc thay đổi.
5. Áp dụng biện pháp hạn chế được ủy quyền, ví dụ revoke grant hoặc khóa credential.
6. Bảo toàn bằng chứng, ghi timeline, khắc phục và kiểm thử lại.
7. Đối soát event đến trễ trước khi kết luận kết quả cuối.

## 9. Ví dụ TypeScript: ghi riêng quyết định, enforcement và execution

Đoạn code minh họa tầng PEP của một API cập nhật tài liệu. **Principal, resource và tenant phải được tạo/tải từ server**, không lấy nguyên từ body hoặc header client. Mục tiêu của ví dụ là phân biệt các kết quả trong bản ghi audit.

~~~typescript
type Action = "document.update";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type DocumentMeta = {
  id: string;
  tenantId: string;
  version: number;
};

type PolicyDecision = {
  result: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  reason: string;
  policyVersion: string;
};

type AuditEvent = {
  requestId: string;
  principalId: string;
  action: Action;
  tenantId: string;
  resourceId: string;
  policyVersion: string;
  authorizationDecision: PolicyDecision["result"];
  enforcementOutcome: "blocked" | "allowed";
  executionOutcome: "not_started" | "committed" | "conflict";
  reason: string;
};

interface TrustedServices {
  loadDocument(documentId: string): Promise<DocumentMeta | null>;
  authorize(
    principal: Principal,
    action: Action,
    document: DocumentMeta
  ): Promise<PolicyDecision>;
  updateDocumentAtVersion(
    id: string,
    expectedVersion: number,
    title: string
  ): Promise<"committed" | "conflict">;
  writeAudit(event: AuditEvent): Promise<void>;
}

async function updateDocument(
  principal: Principal,
  requestId: string,
  documentId: string,
  validatedTitle: string,
  services: TrustedServices
): Promise<{ status: 204 | 403 | 404 | 409 | 503 }> {
  if (!principal.active) return { status: 403 };

  const document = await services.loadDocument(documentId);
  if (!document || document.tenantId !== principal.activeTenantId) {
    return { status: 404 };
  }

  let decision: PolicyDecision;
  try {
    decision = await services.authorize(
      principal, "document.update", document
    );
  } catch {
    decision = {
      result: "INDETERMINATE",
      reason: "pdp_unavailable",
      policyVersion: "unknown"
    };
  }

  if (decision.result !== "PERMIT") {
    await services.writeAudit({
      requestId,
      principalId: principal.id,
      action: "document.update",
      tenantId: document.tenantId,
      resourceId: document.id,
      policyVersion: decision.policyVersion,
      authorizationDecision: decision.result,
      enforcementOutcome: "blocked",
      executionOutcome: "not_started",
      reason: decision.reason
    });
    return { status: decision.result === "INDETERMINATE" ? 503 : 403 };
  }

  const outcome = await services.updateDocumentAtVersion(
    document.id, document.version, validatedTitle
  );

  await services.writeAudit({
    requestId,
    principalId: principal.id,
    action: "document.update",
    tenantId: document.tenantId,
    resourceId: document.id,
    policyVersion: decision.policyVersion,
    authorizationDecision: "PERMIT",
    enforcementOutcome: "allowed",
    executionOutcome: outcome,
    reason: outcome
  });

  return { status: outcome === "committed" ? 204 : 409 };
}
~~~

**Giới hạn của ví dụ:**

- Mã trình bày hình dạng của audit và luồng xử lý, **chưa phải endpoint production hoàn chỉnh**. Khi principal inactive hoặc resource không tìm thấy, sản phẩm thực cần sự kiện phù hợp từ PEP/gateway mà không làm lộ thông tin.
- **writeAudit** sau khi mutation đã commit có thể thất bại, làm mất audit dù dữ liệu đã đổi. Đây là lý do các action nhạy cảm cần chiến lược bền vững như **transactional outbox** ở mục 10.
- Policy có thể thay đổi giữa lúc kiểm tra và ghi (**TOCTOU**). Version của resource chỉ giải quyết một phần: cần transaction, điều kiện mutation hoặc cơ chế đồng bộ quyền tương thích với cam kết revoke.
- **validatedTitle** chỉ là ký hiệu cho dữ liệu đã được validate. Kiểu TypeScript không tự xác minh JSON runtime.
- Kết quả trả về của PDP cần đúng request/principal/action/resource/tenant, có policyVersion và obligation đã được kiểm tra; ví dụ giả định **TrustedServices.authorize** chịu trách nhiệm xác thực các điều kiện đó.
- Với action nguy hiểm, nếu không thể bảo đảm audit bắt buộc, cần chính sách **fail closed** hoặc transaction/outbox trước khi thực thi, không để lỗi ghi log biến thành một hành động không thể truy vết.

### 9.1. Cùng một request có thể cần nhiều audit event

Ví dụ xóa tài liệu có thể sinh:

1. **authorization_evaluated**: principal được phép hay bị từ chối, policy version.
2. **document_delete_started**: PEP bắt đầu action đã được phép, có requestId.
3. **document_delete_committed**: mutation đã commit với resourceVersion mới.
4. **storage_cleanup_queued**: công việc xóa file đính kèm được chuyển sang queue.
5. **storage_cleanup_completed/failed**: kết quả sau khi worker chạy.

Không nên giả vờ rằng chỉ cần một event **request_finished** đã mô tả đầy đủ những bước này. Nhưng cũng không nên ghi quá nhiều sự kiện trùng lặp nếu không có mục đích: cần định nghĩa **hợp đồng sự kiện** và các điểm kiểm chứng chính.

## 10. Bảo đảm audit không bị mất khi database đã commit

Một lỗi kinh điển:

1. API cập nhật document thành công.
2. Process chết trước khi gửi audit event tới hệ thống tập trung.
3. Resource đã đổi, nhưng log không có bằng chứng hoàn thành.

Một phương án là **transactional outbox**: mutation nghiệp vụ và sự kiện cần gửi được ghi **trong cùng transaction** tại database sở hữu resource.

Ví dụ PostgreSQL:

~~~sql
BEGIN;

-- $1: document_id, $2: tenant_id thực đã xác minh
-- $3: expected_resource_version, $4: actor_id từ authn server
-- $5: title đã validate, $6: request_id phía server

UPDATE documents AS d
SET
    title = $5,
    version = d.version + 1
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.version = $3
RETURNING d.id, d.tenant_id, d.version;

-- Ứng dụng PHẢI kiểm tra UPDATE trả đúng một dòng.
-- Nếu không có dòng: ROLLBACK, không phát event committed.

INSERT INTO audit_outbox (
    event_id,
    event_type,
    request_id,
    resource_id,
    tenant_id,
    actor_id,
    created_at
)
VALUES (
    gen_random_uuid(),
    'document_update_committed',
    $6, $1, $2, $4, CURRENT_TIMESTAMP
);

COMMIT;
~~~

**Điều kiện sử dụng:**

- Câu lệnh trên minh họa **ghi mutation và outbox nhất quán**, không cài đặt đầy đủ RBAC/ABAC. Cần kiểm tra authorization và các điều kiện nghiệp vụ trong phạm vi nhất quán thích hợp để không xảy ra TOCTOU giữa PERMIT và mutation.
- Nếu UPDATE không ảnh hưởng một dòng hoặc INSERT outbox lỗi, phải rollback; không được phát event **committed** trước khi transaction commit thành công.
- Consumer truyền audit event có thể nhận thông điệp lặp do retry. Cần **eventId ổn định, idempotent ingest**, retry và cơ chế xử lý dead-letter.
- Nếu gửi event thất bại, outbox còn chứa bản ghi để gửi sau. Tuy vậy **có bản ghi outbox không đồng nghĩa hệ thống audit đích đã ingest**. Phải theo dõi pending, delivered và đối soát.
- Bản ghi outbox trong ví dụ tối giản. Production có thể cần event schemaVersion, action, resourceVersion, policyVersion, enforcementOutcome và payload được kiểm soát.
- Không dùng một câu lệnh INSERT event ngoài transaction rồi giả định nó sẽ luôn phù hợp với kết quả mutation.

### 10.1. Với request bị DENY thì sao?

Request DENY không nhất thiết ghi mutation. Audit có thể được sinh từ PEP/PDP với queue bền phù hợp.

Nếu pipeline audit bị lỗi:

- **Không biến DENY thành ALLOW.** Giữ nguyên chặn request và cảnh báo lỗi ghi audit.
- Với hành động mà tổ chức yêu cầu có bằng chứng audit trước khi thực hiện, có thể phải **fail closed** nếu không đảm bảo ghi sự kiện bắt buộc.
- Những action ít nhạy cảm có thể có mức bảo đảm audit khác theo chính sách đã phê duyệt; cần ghi rõ sự đánh đổi và không âm thầm mất dấu vết.

Đừng dùng logging đồng bộ không giới hạn làm ứng dụng cạn tài nguyên; cần timeout, backpressure và giám sát phù hợp, nhưng cơ chế kỹ thuật không được phá cam kết bảo mật.

## 11. Metrics và dashboard phục vụ điều tra

| Metric | Theo dõi | Lưu ý |
| --- | --- | --- |
| **authz_requests_total** | Số yêu cầu xét quyền | Phân tách theo action, decision, service khi phù hợp |
| **authz_denied_total** | Tần suất từ chối | Tăng có thể do dò quyền hoặc bug |
| **authz_indeterminate_total** | Trường hợp PDP/PIP không đánh giá được | Theo dõi fail closed và lỗi hạ tầng |
| **pdp_latency_ms** | Độ trễ trung bình/phân vị p95, p99 | Giúp phát hiện timeout và quá tải |
| **enforcement_mismatch_total** | Decision và side effect không nhất quán | Mức độ nghiêm trọng cao |
| **sensitive_action_commits_total** | Số action nguy hiểm thực sự commit | Tách khỏi số PERMIT |
| **async_jobs_denied_total** | Job bị chặn khi chạy | Có thể do revoke, tenant hoặc scope sai |
| **audit_delivery_failures_total** | Event không được ingest | Cần retry và cảnh báo |
| **audit_outbox_lag_seconds** | Thời gian outbox chờ gửi | Phát hiện pipeline mất khả năng theo dõi |
| **policy_change_to_action_seconds** | Thời gian từ thay policy/grant đến action nhạy cảm | Hỗ trợ phát hiện tổ hợp sự kiện đáng ngờ |

**Tránh cardinality cao:** Không đặt từng resourceId, principalId, requestId vào label của hệ thống metrics thông thường. Chi tiết theo đối tượng nên nằm ở audit/log/trace với quyền xem phù hợp.

Dashboard đa tenant phải áp dụng quyền xem ở server. Admin tenant A không được xem chi tiết user/resource của tenant B chỉ vì cả hai dùng chung hệ thống giám sát.

### 11.1. Sampling và dữ liệu bảo mật

Trace có thể được lấy mẫu để giảm dung lượng. Tuy nhiên, nếu chính sách yêu cầu audit đầy đủ đối với **document.delete**, **invoice.export** hay **policy.update**, không được để việc lấy mẫu trace làm mất luôn audit bắt buộc.

Có thể dùng metric tổng hợp cho giám sát thường xuyên, rồi truy cập event chi tiết khi điều tra, nhưng cần thiết kế **độ bền, retention và mức bảo vệ** riêng cho từng loại tín hiệu.

## 12. Bảo vệ bản thân hệ thống audit

Security audit cũng là tài nguyên nhạy cảm: nó có thể tiết lộ ID người dùng, cấu trúc tenant, tên action và thói quen truy cập. Thiết kế cần:

1. **Integrity:** chỉ service được ủy quyền có quyền ghi; hạn chế sửa/xóa log; cân nhắc append-only, lưu trữ chống sửa hoặc chứng thực tính toàn vẹn nếu phù hợp.
2. **Confidentiality:** chỉ người có quyền kiểm toán/điều tra được xem; chính API xem audit phải kiểm tra principal, action, tenant và resource.
3. **Availability:** outbox, queue, retry, dead-letter, alert và reconciliation khi pipeline lỗi.
4. **Data minimization:** không lưu token, secret, password, private key, full HTTP body/header, nội dung document hoặc PII không cần.
5. **Retention:** định nghĩa thời hạn lưu theo rủi ro, nhu cầu và các nghĩa vụ liên quan; không giữ vĩnh viễn chỉ vì thuận tiện.
6. **Schema version:** có định dạng và version rõ ràng, để parser không silently bỏ những trường bảo mật mới.
7. **Source authentication:** biết sự kiện đến từ service nào; không để client tự đẩy sự kiện giả là quyết định PDP/PEP.

**Hash chain hoặc chữ ký không tự bảo đảm toàn bộ log là đúng.** Nếu nguồn ghi bị xâm nhập trước khi ghi sự kiện, thông tin giả vẫn có thể được ký. Phải kết hợp bảo vệ nguồn, quyền hệ thống, phân tách vai trò và kiểm tra tính nhất quán.

### 12.1. Log injection

User-agent, URL, tên tài liệu và header do client cung cấp có thể chứa newline, ký tự điều khiển hoặc JSON giả.

Dùng **structured logging**, escape/validate dữ liệu, giới hạn độ dài và không nối thẳng dữ liệu client vào log dạng dòng. Trường reason nên dùng enum/mã chuẩn từ server, không dùng thông báo lỗi raw có thể lộ đường dẫn nội bộ, chính sách hoặc dữ liệu nhạy cảm.

Với request không đủ quyền, API có thể trả **404** để không làm lộ tài nguyên; audit nội bộ vẫn lưu reason như **tenant_mismatch** với quyền xem phù hợp.

## 13. Kiểm thử theo dõi sau request

Không chỉ assert HTTP status; phải kiểm tra **điểm thực thi, mutation, audit, correlation, retry và khả năng xem log**.

| Tình huống | Kỳ vọng |
| --- | --- |
| User đọc document đúng scope | Event có principal, action, resource, tenant thật, PERMIT và outcome hợp lệ |
| User thay ID để đọc resource tenant khác | DENY, không trả dữ liệu, audit có tenant_mismatch |
| API trả 403 nhưng handler đã ghi DB trước khi chặn | Test phát hiện side effect trái phép |
| PDP timeout | PEP fail closed, audit có indeterminate/error, không ghi permit |
| PDP PERMIT nhưng update bị version conflict | Decision PERMIT, execution conflict, không ghi committed |
| Mutation commit rồi service crash trước publish | Outbox giữ event, có retry/đối soát |
| Queue giao event hai lần | Consumer idempotent, không tạo hai kết quả nghiệp vụ |
| HTTP 202 nhưng worker bị DENY sau đó | Job denied, dashboard không báo completed |
| Grant bị revoke sau khi enqueue | Worker xử lý theo chính sách revoke/ủy quyền ở thời điểm chạy |
| Cache permit chỉ theo resourceId | Test phát hiện cấp quyền sai principal hoặc tenant |
| Admin thay role rồi ngay sau đó export lớn | Có khả năng correlate thay đổi policy với hành động |
| Audit pipeline lỗi | Có alert; hành vi theo mức bảo đảm được quy định, không mất event âm thầm |
| Người ở tenant A xem audit tenant B | Server DENY, không chỉ ẩn dữ liệu trong UI |
| Header user-agent chứa newline hoặc JSON giả | Không thể tạo log giả hoặc phá cấu trúc |
| Worker hành động thay user | Audit phân biệt actorService và effectivePrincipal |
| Trace bị sampling | Audit bắt buộc không bị sampling làm mất |
| Event đến lệch thứ tự | Reconciliation dùng eventId, version và thời điểm tin cậy |
| API list trả nhầm object khác tenant | Test phát hiện scope_violation và không lộ dữ liệu |
| Download qua storage URL còn hoạt động sau revoke | Đánh giá theo policy URL/TTL, phát hiện nếu nằm ngoài cam kết |

Mở rộng test cho API upload/download, GraphQL, bulk, webhook, scheduler, object storage, signed URL, internal service và thao tác quản trị policy.

## 14. Bài tập tình huống: HTTP thành công, hậu quả chưa rõ

**Bối cảnh:** SaaS có hai tenant **alpha** và **beta**. User **usr-50** là editor ở alpha, viewer ở beta. API **POST /exports** nhận danh sách hóa đơn, gọi PDP rồi enqueue **job-501** khi PERMIT. API trả **202**. Worker chạy sau vài phút.

Trong một sự cố:

- User gửi danh sách có một hóa đơn thuộc beta nhưng API ghi tenant theo header **X-Tenant-Id: alpha**.
- PDP trả PERMIT cho quyền export tại alpha.
- Job được enqueue; trước lúc chạy, role export của user bị thu hồi.
- Worker có service principal quyền rộng nhưng không ghi effective user.
- Retry làm xuất thêm bản thứ hai.
- Audit chỉ lưu **HTTP 202**, không có policyVersion, jobId hay correlation.

**Câu hỏi:**

1. Dashboard sai ở điểm nào nếu coi 202 là export completed?
2. Những trường audit và correlation nào cần bổ sung?
3. Vì sao tenant header gây sai cả authorization lẫn điều tra?
4. Worker cần kiểm tra lại điều gì nếu policy đòi quyền tại thời điểm thực thi?
5. Service có thể dùng quyền kỹ thuật rộng để bỏ qua quyền user không?
6. Làm gì để retry không tạo hai bản export?
7. Làm cách nào phát hiện PDP PERMIT trên một scope nhưng thực thi trên object khác scope?
8. Nếu DB commit nhưng event audit còn kẹt ở outbox thì trạng thái là gì?

**Gợi ý lời giải:**

1. **Accepted/queued** khác **completed**. Dashboard phải tách PERMIT, queued, running, denied, failed, completed và partial.
2. Cần requestId/traceId, jobId, actorService, effectivePrincipal, action, resource/tenant thực, policyVersion, decision, enforcementOutcome, executionOutcome, attempt và timestamp.
3. Header client có thể giả mạo; tenant thật phải từ dữ liệu resource. Thiếu đối chiếu gây BOLA/IDOR và audit sai phạm vi.
4. Kiểm tra membership, grant/role, tenant, scope của từng hóa đơn, delegation, trạng thái và điều kiện policy hiện hành.
5. Không. Phải xét actor service, effective user và delegated scope để tránh confused deputy.
6. Dùng idempotency key/jobId, unique constraint hoặc transaction và attemptNumber tách biệt.
7. So sánh tập resource đã được authorize với tập resource thực thi theo chứng cứ tin cậy; cảnh báo enforcement mismatch.
8. Event ở trạng thái **pending delivery**; worker retry và đối soát. Không báo hệ thống audit đích đã ghi nếu chưa có bằng chứng ingest.

## 15. Checklist triển khai

- [ ] Principal, action, resource và tenant được xác định bằng nguồn đáng tin cậy phía server.
- [ ] Authentication, authorization, enforcement, execution và job completion được ghi riêng khi cần.
- [ ] RequestId/traceId được liên kết với PDP, storage, queue và worker.
- [ ] Audit có decision, reason, policyVersion và outcome thực tế, không chỉ HTTP status.
- [ ] Không coi 202 là completed hoặc 403 là bằng chứng không có side effect.
- [ ] Mutation nhạy cảm có audit/outbox theo mức độ bền được phê duyệt.
- [ ] Retry và event trùng được xử lý idempotent; sự kiện trễ được đối soát.
- [ ] Theo dõi stale token/grant/cache và ủy quyền của job sau HTTP request.
- [ ] Có cảnh báo cho cross-tenant, DENY bất thường, export lớn, PDP error, enforcement mismatch.
- [ ] Audit/log được bảo vệ theo least privilege, tenant isolation, integrity và retention.
- [ ] Không ghi credential, full payload nhạy cảm hay cho phép client giả mạo audit.
- [ ] Test API chính, API phụ, batch, list, service-to-service và tác vụ nền.
- [ ] Có quy trình điều tra, xác nhận hậu quả thực tế và khắc phục khi phát hiện sự cố.

## Ghi nhớ

**Theo dõi sau request là một phần của request lifecycle, không chỉ là ghi HTTP access log.** Một quyết định **PERMIT** hay **DENY** mới phản ánh kết quả policy; còn phải biết **PEP có thực thi đúng hay không, tài nguyên nào thực sự bị tác động và công việc bất đồng bộ đã kết thúc ra sao**. Dấu vết đáng tin cần liên kết **principal, action, resource, tenant, context**, requestId, policyVersion, quyết định, kết quả thực thi và job. Audit có tính toàn vẹn, tracing, metrics, cảnh báo và đối soát giúp phát hiện bypass, BOLA/IDOR và quyền dư sau request, nhưng **không thay thế authorization ở server trước mỗi hành động được bảo vệ**.

