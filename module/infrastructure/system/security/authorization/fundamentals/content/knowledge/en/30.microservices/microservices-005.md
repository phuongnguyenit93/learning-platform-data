# Downstream authorization — Kiểm soát quyền xuyên chuỗi Microservices

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **authentication giữa service**, **authorization cho workload** và **authorization của người dùng cuối** khi một request đi qua nhiều microservice.
2. Giải thích tại sao **API Gateway đã cho phép request** không đồng nghĩa mọi downstream service được phép truy xuất dữ liệu và thực thi command; nhận diện **confused deputy**, **cross-tenant access**, BOLA/IDOR, BFLA và privilege amplification.
3. Thiết kế luồng truyền danh tính/ngữ cảnh **có nguồn tin cậy, đúng audience, đúng action/resource, giới hạn thời hạn và có thể thu hồi** thay vì mù quáng forward token hoặc tin header tự khai.
4. Xây dựng **PEP/PDP/PIP ở downstream** với RBAC, ABAC, ownership/ReBAC, tenant, field-level, delegation, service permissions, SoD và **deny by default/fail closed**.
5. Đánh giá khác biệt giữa **synchronous RPC**, **async queue/event/job**, service mesh/mTLS, token exchange, service account, decision cache và TOCTOU.
6. Đọc, viết, kiểm thử policy TypeScript, API handlers, SQL có tenant/ownership guard, negative test và audit theo **decision và execution outcome**, kể cả khi downstream bị lỗi hoặc nhận request lặp.

## 1. Vấn đề: service phía sau vẫn phải kiểm quyền

Một ứng dụng có:

~~~text
Browser -> API Gateway -> Report Service -> Document Service -> Database
                                      |
                                      +-> Export Worker -> Object Storage
~~~

Lan có quyền xuất **tài liệu D-A1 của tenant T-A**. Giao diện gọi `POST /reports/exports` và Gateway xác minh session, còn Report Service có credential kỹ thuật để gọi Document Service. Nếu Document Service tin rằng “request đến từ Report Service thì luôn được đọc mọi document”, một lỗi nhỏ trong Report Service có thể làm lộ **D-B9 thuộc tenant T-B**.

**Downstream authorization** là việc **mỗi service thực thi hành động hoặc cung cấp dữ liệu phải xác minh quyền của lời gọi trong đúng ngữ cảnh nghiệp vụ**, không chỉ xác minh service ở phía trước là “nội bộ”.

Một câu dễ nhớ:

> **Quyền kết nối tới service B không phải quyền đọc hoặc sửa mọi tài nguyên do B sở hữu.**

### Hai câu hỏi khác nhau tại Document Service

1. **Service-to-service authentication:** Có thật request đến từ workload `report-service` đã được định danh hợp lệ không?
2. **Domain authorization:** Workload đó có được lấy **D-A1** thay **Lan**, thuộc **T-A**, cho **report export** tại thời điểm này, chỉ với **field được phép** không?

Trả lời “có” cho câu 1 **không thay thế** câu 2. Một service có thể đáng tin về danh tính nhưng **không được tin mọi lời nó khai về quyền của user**.

## 2. Từ một request thành nhiều điểm thực thi

~~~mermaid
flowchart TD
    U["Lan / Browser"] -->|"Export D-A1"| GW["Gateway: authn + coarse access"]
    GW --> RP["Report Service: kiểm export action"]
    RP -->|"Scoped downstream call"| DS["Document Service: PEP/PDP"]
    DS --> DB["Document DB: tenant/object guard"]
    RP -->|"Authorized job"| Q["Queue"]
    Q --> WK["Export Worker: reauthorize/job scope"]
    WK --> DS
    WK --> ST["Object Storage: scoped file"]
    ST --> DL["Download API: kiểm quyền tải"]
    DS -.-> AUD["Audit/outbox"]
    WK -.-> AUD
~~~

Tại mỗi mũi tên sang service khác cần trả lời:

- **Caller được xác thực bằng cách nào?** JWT access token, mTLS workload identity, opaque token/introspection hoặc kênh tin cậy khác?
- **Effective subject là ai?** Người dùng, service principal hay service acting on behalf of user?
- **Canonical action là gì?** `report.export`, `document.readForExport`, `file.download` hay `document.approve`?
- **Resource nào?** Tenant, document, project, field, file, job; không chỉ một đường dẫn API.
- **Điều kiện nào?** Status, ownership/ACL, approval, classification, TTL, SoD, device/purpose, quota, deny rules.
- **Thời điểm nào cần xét lại?** Lúc nhận request, lúc truy xuất dữ liệu, lúc ghi/commit, lúc worker chạy, lúc trả file?

## 3. Authentication, authorization và delegation

| Khái niệm | Trả lời câu hỏi | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| **Service authentication** | Service gọi là workload nào? | mTLS xác minh `report-service` | Được xem mọi tenant/document |
| **End-user authentication** | User khởi tạo là ai? | Session/JWT xác minh Lan | Lan có quyền với D-A1 |
| **Workload authorization** | Service được phép gọi loại operation nào? | `report-service` được `document.readForExport` | Mọi document đều hợp lệ |
| **Delegation/on-behalf-of** | Service có được hành động trong phạm vi user đã được cấp? | Lan → report-service với D-A1, TTL | Có thể mở rộng sang D-B9 |
| **Domain authorization** | Subject/action/resource/context có đạt? | Lan có exporter role + ACL trên D-A1 | Được đọc trường `riskNote` |
| **Enforcement** | Có thực sự chặn side effect/data leak không? | PEP và DB guard | Một cờ client `allowed=true` là đủ |

### Ba principal cần phân biệt

~~~text
initiating actor:   user-lan
calling workload:   report-service
effective subject:  user-lan (khi có delegation hợp lệ)
target resource:    document D-A1, tenant T-A
~~~

Một lời gọi hệ thống chạy theo lịch không có user:

~~~text
initiating actor:   service:retention-scheduler
calling workload:   retention-worker
effective subject:  service principal theo grant riêng
target resource:    các document hết hạn ở tenant được cấp
~~~

**Không tạo user giả `admin` để hợp thức hóa system task.** Service principal có policy riêng với action, tenant, resource, thời hạn, purpose và audit.

## 4. Quyền gọi service khác không được tăng qua mỗi hop

Giả sử:

~~~text
Lan có quyền export D-A1.
Report Service được gọi Document Service.
Document Service được gọi Storage Service.
~~~

**Không được suy**:

~~~text
Lan -> Report Service    : export D-A1
Report -> Document       : đọc mọi document
Document -> Storage      : tải mọi file
~~~

Hợp đồng downstream cần **giảm/giữ phạm vi hợp lệ**, không mở rộng ngoài căn cứ được cấp:

~~~text
Lan -> Report:
  action=report.export
  tenant=T-A, document=D-A1

Report -> Document:
  action=document.readForExport
  tenant=T-A, document=D-A1
  fields={title, status}
  expires shortly

Document -> Storage:
  action=storage.readAuthorizedObject
  tenant=T-A, objectKey=key đã resolve từ D-A1
  short TTL / service identity
~~~

Một số kiến trúc dùng downstream policy độc lập để quyết định scope thay vì đưa danh sách field vào token. Dù chọn cách nào, **callee** phải kiểm rằng hành động được yêu cầu **nằm trong giới hạn được cấp**.

### Không dùng “transitivity” mù quáng

Nếu A tin B, B tin C, không có nghĩa A có thể ủy quyền cho C mọi quyền của mình hoặc C được tin claim của tất cả caller. Mỗi trust edge cần:

- Danh tính và audience của bên nhận.
- Loại nghiệp vụ được phép gọi.
- Provenance của effective actor/grant nguồn.
- Phạm vi action/resource/tenant/field/TTL.
- Chính sách khi grant nguồn bị thu hồi.

## 5. Authorization tại gateway và tại downstream khác nhau

| Lớp | Thường biết gì? | Kiểm được gì? | Điều dễ thiếu |
| --- | --- | --- | --- |
| **Gateway/ingress** | Token/session, method, route, client, network | Authentication, coarse scope, rate limit | Owner/status/SoD của object |
| **Orchestrator service** | Workflow request và user intent | User có quyền tạo job/export không | Quyền thực tế trên từng document downstream |
| **Domain service** | Tài nguyên và rule nghiệp vụ | Object/tenant/field permission | Đôi khi không biết context nguồn nếu không propagate |
| **Storage/DB** | Tenant key, row, version, constraints | Row-level/transactional guard | Purpose/step-up, external policy |
| **Async worker** | Job provenance, queue, service identity | Job/domain scope, revalidation | Role/owner có thể đổi sau enqueue |

Khuyến nghị: Gateway xác minh **đầu vào từ bên ngoài** và không cấp default trust cho nội bộ; downstream có **PEP ở command/query boundary** với thông tin đủ để đánh giá đúng action/resource. Defense in depth bằng query scoped/conditional writes giúp tránh lỗi ở nhiều tầng.

### Lỗ hổng “gateway-only authorization”

~~~text
Gateway: kiểm Lan có role exporter tại T-A.
Report Service: nhận documentId = D-B9 không xác minh tenant.
Document Service: chỉ kiểm caller là report-service.
Database: SELECT * FROM documents WHERE id = D-B9.
~~~

**Kết quả:** một request đã xác thực có thể trở thành BOLA/cross-tenant leakage. Không cần attacker chiếm service; chỉ cần truyền ID ngoài scope vào endpoint chưa có kiểm domain.

## 6. Mỗi downstream operation cần canonical action

Một service có thể cung cấp:

| Endpoint hoặc command | Canonical action | Phần phải kiểm thêm |
| --- | --- | --- |
| `DocumentService.GetById` | `document.read` | Tenant, object relation, field |
| `DocumentService.ReadForExport` | `document.readForExport` | Delegated task, export scope, field, TTL |
| `DocumentService.UpdateContent` | `document.updateContent` | Editor/owner/draft/version |
| `DocumentService.Approve` | `document.approve` | Approver, pending, SoD, step-up |
| `StorageService.GetDocumentFile` | `attachment.download` | Parent document, tenant, classification |
| `MembershipService.AssignRole` | `membership.grantRole` | Grantable role, tenant, 2-person approval |
| `AuditService.QueryEvents` | `audit.events.read` | Audit case, purpose, tenant/field |
| `EventConsumer.ProcessGrant` | `membership.applyAuthorizedGrantEvent` | Producer provenance + business grant rule |

**Tên RPC method, HTTP POST, Kafka topic hoặc gRPC service không tự là permission.** Server ánh xạ operation thành action theo catalog được quản lý; đừng cho caller tùy ý truyền `action="document.read"` vào một command thực chất phê duyệt tài liệu.

### Coarse scope và fine-grained permission

Một access token có `documents.read` chỉ có thể là **một điều kiện cần**, không phải Permit cho mọi document. Và token `reports.export` dành cho Report API **không tự hợp lệ** ở Document API: cần đúng audience và authority downstream theo hợp đồng.

## 7. Nguồn dữ kiện đáng tin và không đáng tin

| Giá trị | Nguồn rủi ro | Nguồn đáng tin cần dùng |
| --- | --- | --- |
| `userId` | Body/header `X-User-Id` tự khai | Verified principal hoặc delegated identity đã xác thực |
| `serviceId` | Header `X-Service` | mTLS/SPIFFE-like identity hoặc workload token đã xác minh |
| `tenantId` | Path/query/header | Candidate; kiểm membership và tenant thực của resource |
| `roles` | Token cũ không kiểm, request JSON | IAM/PIP được tin với freshness phù hợp |
| `resourceId` | URL/job/event payload | Lookup tenant-scoped và object permission |
| `ownerId` | Hidden input/body | Database source of truth |
| `action` | Caller claim `read` | Mapping cố định tại callee/domain method |
| `audience` | JWT payload decode chưa verify | Token verification theo issuer/STS tin cậy |
| `stepUpVerified` | Client boolean | Identity/workflow service có provenance và TTL |
| `auditReady` | Request header | Audit/outbox đảm bảo ở transaction |
| `delegationExpiresAt` | Client tự điền | STS/authorization service ký và PDP kiểm |

### Trusted request context không đồng nghĩa client request

Một object TypeScript có tên `TrustedContext` **không tự trở nên đáng tin**. Chỉ middleware/adapter đã xác minh caller, token/delegation và nguồn dữ liệu mới được tạo nó. Không để endpoint nội bộ công khai nhận nguyên object “trusted” từ JSON rồi đưa vào policy.

## 8. Forward token thẳng xuống downstream: vấn đề audience và phạm vi

Ví dụ token người dùng cho Report API:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-lan",
  "aud": "report-api",
  "scope": "reports.export",
  "exp": 1893456000
}
~~~

**Payload là ví dụ, không phải JWT thật hoặc bằng chứng đã verify.** Nếu Report Service forward bearer token đó sang Document Service, Document Service phải **từ chối** khi `aud` không bao gồm Document API được thiết kế. Không chấp nhận token sai audience chỉ vì chữ ký đúng hoặc user là Lan.

### Các lựa chọn truyền authority downstream

1. **Token exchange/on-behalf-of (OBO):** Report Service yêu cầu Authorization Server/STS phát hành token **dành cho Document API**, có scope/resource/tenant/actor bị giới hạn, dựa trên grant nguồn hợp lệ. Không phải mọi nhà cung cấp đều hỗ trợ cùng chuẩn/claim.
2. **Internal delegated capability:** Authorization service ký/cấp credential ràng buộc `actor + caller service + audience + action + resource + tenant + TTL`; Document Service verify đúng contract, có revocation/freshness.
3. **Service-only access với policy riêng:** Batch workflow không có end-user sử dụng workload identity và service grant cụ thể, không giả impersonation.
4. **Caller identity + server-side lookup:** Callee xác minh workload và tra một delegation/grant ID trong authorization store, thay vì tin body chứa quyền.

**Không có phương án mặc định nào cấp mọi quyền.** Token exchange chỉ an toàn nếu STS kiểm delegation gốc và không phát scope rộng hơn policy được cấp; downstream vẫn phải kiểm object/status/tenant.

## 9. Token exchange, audience và attenuation

Ví dụ logic:

~~~text
Incoming token -> report-api:
  subject: user-lan
  scope: reports.export
  tenant: T-A

Report Service -> STS:
  requested audience: document-api
  requested operation: document.readForExport
  requested resource: D-A1
  requested tenant: T-A

STS:
  verify caller service and incoming authorization
  verify report-export policy/grant
  issue only approved narrower authority

Downstream credential -> document-api:
  actor: user-lan
  calling workload: report-service
  action: document.readForExport
  tenant: T-A
  resource: D-A1
  expiry: short
~~~

**Không nhất thiết token chứa đầy đủ mọi field:** có thể chứa `grantId` để Document Service introspect, hoặc mang capability được ký. Quan trọng là có **binding và provenance được verify**, không phải field format cụ thể.

### Downscoping phải giảm quyền, không cộng quyền

Token cho `document.readForExport(D-A1)` không được tự dùng cho:

- `document.updateContent(D-A1)` hoặc `document.approve(D-A1)`.
- `document.readForExport(D-B9)`.
- Tenant `T-B`.
- Field restricted chưa được cấp.
- Thời gian sau expiry.
- Service khác hoặc audience khác.

Một grant mới được dùng với đúng quyền downstream cần thiết; **không nhất thiết dùng chuỗi scope giống token nguồn**, vì report export là workflow khác document read. STS/PDP cần bằng chứng rằng **workflow downstream được phép diễn ra theo chính sách**, không suy rằng token `reports.export` tự tương đương `documents.read`.

### Không lấy token claims từ nơi chưa xác minh

JWT là chuỗi được ký, nhưng API phải verify issuer, audience, signature/algorithm, expiry/not-before, token type và binding liên quan; opaque token cần introspection hoặc cách xác thực tương đương. Chỉ decode Base64 và xem `sub` hoặc `scope` không phải authentication.

## 10. mTLS và service mesh là nền tảng, không phải domain Permit

Một service mesh có thể:

- Xác thực workload bằng mTLS.
- Kiểm traffic policy giữa namespace/service.
- Cung cấp identity của caller.
- Chặn kết nối từ workload không được phép.
- Telemetry, retries, timeouts, rate limits hoặc routing.

**Nhưng mTLS “caller=report-service” không chứng minh “Lan có quyền đọc D-A1”.** Một sidecar thường không có đầy đủ ownership/SoD/field facts trừ khi có tích hợp domain policy phù hợp.

### “Internal network” không phải trust boundary đủ mạnh

Ngay cả trong private VPC, một SSRF ở service khác, service account bị lộ hoặc config misroute có thể gọi API nội bộ. Không viết:

~~~ts
// KHÔNG AN TOÀN
if (request.ip.startsWith("10.")) {
  return await db.findAnyDocument(request.params.id);
}
~~~

Private IP hoặc network location không thể thay authorization cho resource và actor.

### End-to-end policy khi đi qua proxy

Nếu mesh xác minh workload và truyền danh tính qua header như `X-Authenticated-Workload` cho app, phải bảo đảm:

- Untrusted inbound không thể tự đặt/giả header đó.
- Header chỉ đến từ trusted gateway/sidecar sau identity verification.
- Không có đường direct bypass sidecar vào application port.
- App có phương án kiểm tính toàn vẹn khi mesh/gateway không tham gia đường gọi.
- Caller identity được **ràng buộc** với token delegated nếu có.

Tên header không phải căn cứ quyền; **nguồn và cơ chế xác thực mới quyết định độ tin cậy**.

## 11. Multi-hop: dịch vụ trung gian không được “rửa” quyền

Xét chuỗi:

~~~text
Lan -> Gateway -> Report Service -> Document Service -> File Service
~~~

Report Service có thể được ủy quyền **xuất D-A1**. Khi Document Service muốn lấy attachment, nó phải gọi File Service với một authority hợp lệ:

~~~text
Document Service -> File Service:
  calling workload = document-service
  effective actor = user-lan (nếu acting-on-behalf)
  action = attachment.readForExport
  parent document = D-A1
  attachment = F-7
  tenant = T-A
  purpose = report-export
~~~

Nếu Document Service chuyển nguyên token của `report-service` sang File Service nhưng `aud= document-api`, File Service phải từ chối token sai audience. Nếu nó dùng credential app-only để lấy file, cần **service grant và kiểm parent/resource scope** tương đương.

### Mỗi hop phải bảo toàn các ràng buộc quan trọng

| Ràng buộc | Khi chuyển hop có thể thay thế bằng gì? | Điều tuyệt đối không được xảy ra |
| --- | --- | --- |
| User Lan | Verified subject hoặc delegated grant ID | Gán `subject=admin` |
| Tenant T-A | Verified tenant + target tenant lookup | Đổi thành T-B từ request body |
| Document D-A1 | Resource-bound token/grant hoặc server lookup | Mở sang mọi ID |
| Read-for-export | Operation tương ứng tại callee | Biến thành delete/approve |
| Fields allowlist | Signed capability/field PDP/projection | Trả raw ORM entity |
| Expiry/revoke | Short TTL, grant version và revalidation | Quyền vô thời hạn |
| Initiating client | Truy vết client/provenance đã xác minh | Chỉ ghi mỗi service account |

### Chi phí và rủi ro của “token relay”

Forward cùng một bearer token qua mọi service tăng diện tích token bị lộ trong logs, traces hoặc service memory, đồng thời gây **audience confusion** và khó downscope. **Ưu tiên token/credential phù hợp từng audience/hop** hoặc trusted policy lookup với scope hẹp, không sao chép token nguyên bản chỉ vì dễ implement.

## 12. Multi-tenant authorization ở mọi nơi thực thi dữ liệu

Giả sử một token có `tenantId=T-A`; user cũng có membership ở `T-A`. Request chứa `documentId=D-B9` thuộc `T-B`. Downstream không được:

~~~sql
-- KHÔNG AN TOÀN: tin ID có vẻ hợp lệ.
SELECT * FROM documents WHERE id = :document_id;
~~~

Thay vào đó, Document Service cần xác định **tenant của object từ source of truth** và kiểm:

~~~text
credential tenant scope == verified request tenant (T-A)
verified request tenant == resource.tenantId
user membership active at resource.tenantId
service/delegation authorized at resource.tenantId
object relation/context permits action
~~~

### Tenant ID là candidate, không phải đặc quyền

Nếu user được chọn tenant trong UI, header `X-Tenant-Id` hoặc path `/tenants/T-A` chỉ là **candidate**. Caller phải có active membership hoặc grant có thẩm quyền, còn target resource phải thật sự thuộc tenant đó. **Một service-to-service token do Report Service phát** không thể tự làm T-B thành T-A.

### Tenant ID có thể lặp giữa bảng hoặc service

Trong database dùng ID chỉ unique trong tenant, `D-17` ở T-A và T-B có thể là hai resource khác nhau. Nếu cache/SQL/query chỉ theo ID, downstream có thể đọc nhầm:

~~~text
cache key sai: document:D-17
cache key an toàn hơn phải gắn tenant, actor/visibility và version.
~~~

Khi mô hình cho phép cross-tenant collaboration, cần **cross-tenant grant tường minh** với subject, source tenant, target tenant, action, resource, TTL, approval và audit. Không tự coi “là thành viên một tenant” cho quyền xem dữ liệu tenant khác.

## 13. Object authorization và field-level projection không được bỏ quên

Một Report Service có thể chỉ cần:

~~~json
{
  "documentId": "D-A1",
  "title": "Tổng quan",
  "status": "approved"
}
~~~

Nhưng Document Service có thể lưu thêm:

~~~json
{
  "documentId": "D-A1",
  "title": "Tổng quan",
  "status": "approved",
  "riskNote": "Thông tin điều tra nội bộ",
  "bankAccount": "Thông tin tài chính hạn chế",
  "internalPolicyReason": "Chỉ security team"
}
~~~

**Không trả toàn bộ document cho Report Service rồi nhờ Report Service xóa field.** Khi dữ liệu đã rời Document Service, ranh giới bảo mật đã bị vượt. Callee nên trả **projection đã được phép**, ví dụ:

~~~ts
function toReportDocumentView(record: {
  id: string;
  title: string;
  status: string;
  riskNote: string | null;
  bankAccount: string | null;
}) {
  return {
    id: record.id,
    title: record.title,
    status: record.status
  };
}
~~~

`toReportDocumentView` chỉ được gọi **sau Permit**; field projection trong hệ thực cần dựa policy đối với actor, tenant, classification, purpose và resource. Nếu thêm field `secretKeyReference` vào entity sau này, allowlist không tự gửi nó.

### Dữ liệu tổng hợp vẫn có thể rò rỉ

Count, facet, sort, search snippets, pagination, existence check, response timing và error detail cũng có thể cho thấy document của tenant khác. Downstream phải áp filter quyền **trước khi aggregate**, không tải toàn bộ dữ liệu rồi lọc ở frontend/Report Service.

## 14. Service-only authorization: hệ thống không có user trực tiếp

Không phải lời gọi nào cũng mang end-user. Ví dụ `retention-worker` xóa tài liệu đã hết retention:

~~~text
workload: retention-worker
action: document.purgeExpired
tenants: {T-A, T-C} theo service grant
resource condition: retentionEndsAt <= now
legalHold: false
approval: policy/batch job đã duyệt
~~~

Trong mô hình này **không gán user-lan** để cho phép xóa. Callee cần:

1. Xác minh service principal thật (mTLS hoặc token workload).
2. Xác minh quyền service đối với `document.purgeExpired`.
3. Kiểm grant tới **tập tenant/resource** cụ thể và điều kiện thời điểm thực thi.
4. Không cho service đổi action thành `document.approve` hay `membership.grantRole`.
5. Audit service identity, job/batch ID, source approval, resource và outcome.

Một client credentials token hoặc workload identity có thể chứa application permissions; không mặc định chúng có cùng semantics với delegated user scopes. **Callee phân biệt loại principal và dùng policy phù hợp**.

### Service role toàn platform phải được giới hạn có chủ đích

Một hệ thống sao lưu hoặc di trú dữ liệu có thể thực sự cần quyền cross-tenant, nhưng quyền đó phải có **service purpose**, isolation, retention, security review, audit và operational controls riêng. Không dùng “internal service” làm shortcut cấp platform admin cho mọi worker.

## 15. Confused deputy: khi service mạnh bị lừa làm thay người yếu quyền

**Confused deputy** xảy ra khi component có quyền kỹ thuật lớn thực hiện yêu cầu của caller yếu quyền nhưng **không kiểm giới hạn mà caller được cấp**.

### Kịch bản export

~~~text
Minh: viewer, chỉ đọc D-A1 ở T-A.
Report Service: service account có thể gọi DocumentService
                với quyền đọc nhiều tenant.
Minh gửi export request {documentId: D-B9}.
Report Service đẩy D-B9 xuống DocumentService.
DocumentService chỉ kiểm serviceId=report-service.
=> D-B9 bị trả về qua export.
~~~

**Cách tránh:**

- Upstream kiểm `report.export` và validate request trước khi tạo workflow.
- STS/grant service chỉ cấp resource được duyệt, không cho caller tự gắn D-B9.
- Downstream kiểm cả **caller service** và **effective actor/grant nguồn**, tenant, object, action, fields.
- Storage/download vẫn kiểm principal/recipient, không tin job ID như secret cấp quyền.

### Không tin một header “đến từ service A”

~~~http
GET /internal/documents/D-B9 HTTP/1.1
X-Internal-User: admin
X-Internal-Tenant: T-B
X-Caller-Service: report-service
~~~

Header do client tự gửi không có authority. Nếu hạ tầng có trusted ingress truyền header identity, phải chặn inbound spoofing và bảo đảm application không thể bị gọi qua đường bypass proxy/sidecar.

## 16. SoD, approval và command nhiều bước

Microservice orchestration khiến **separation of duties** dễ bị bỏ sót. Ví dụ một workflow:

~~~text
Expense API -> Approval Service -> Payment Service
~~~

Caller có quyền `expense.submit`, Approval Service có quyền kiểm tra approval, Payment Service có credential trả tiền. **Không được suy**:

~~~text
submit expense => approve expense => execute payment
~~~

Các bước cần action và sự kiện/decision riêng:

~~~text
expense.submit:
  creator allowed to submit

expense.approve:
  approver role, not creator, amount threshold,
  active case and step-up

payment.execute:
  approved expense with verified approval provenance,
  payment role/service grant, max amount/currency/recipient,
  idempotency and audit
~~~

Một event `expense.approved` giả không tự là căn cứ chuyển tiền. Payment Service cần xác thực producer/provenance, liên kết quyết định thật và kiểm chính sách nghiệp vụ; **mTLS giữa service không xác nhận một giao dịch đã được phê duyệt đúng**.

## 17. Synchronous RPC: mỗi service có điểm chặn riêng

Một call gRPC/HTTP từ Report Service tới Document Service có thể được bảo vệ ở các lớp:

~~~text
Report Service
  |
  | TLS/mTLS (service authentication)
  | delegated credential (actor + audience + scope)
  v
Document API transport adapter
  1. verify workload identity
  2. verify delegation credential, caller binding
  3. map RPC method -> document.readForExport
  4. resolve document and membership
  5. evaluate policy
  6. project allowed fields and query tenant scoped
  v
Document Repository
~~~

Thời hạn request, timeout và retry phải được đặt theo rủi ro. Nếu PDP/PIP không khả dụng hoặc credential không thể verify, **không fallback sang Allow vì “đây là internal traffic”**.

### Direct RPC không được bỏ qua controller guard

Nếu chỉ middleware của `GET /documents/:id` có check nhưng gRPC `DocumentService.GetDocument` hoặc method repository được gọi trực tiếp, có thể bypass. Đặt policy tại **domain command/query boundary** hoặc service method chung mà mọi transport sử dụng, kèm ingress defense-in-depth.

## 18. Asynchronous jobs: quyền tại enqueue và lúc chạy

Ví dụ:

~~~text
T1: Lan được export D-A1; Report API enqueue job.
T2: Lan mất project membership hoặc D-A1 chuyển classified.
T3: Worker chạy sau 20 phút với service credential.
~~~

Một job hợp lệ ở T1 **không đương nhiên** hợp lệ ở T3. Cần chọn rõ:

- **Current-authority:** reauthorize lúc worker thực thi/delivery, phù hợp dữ liệu nhạy cảm.
- **Approved snapshot capability:** workflow được chốt với scope/TTL rõ và policy cho phép thực thi trong cửa sổ đó, có revocation strategy và audit.

**Không để job có `{"authorized":true}` từ client hoặc token user plaintext trong queue như một thẻ miễn kiểm quyền.**

### Job metadata server tạo

~~~json
{
  "jobId": "JOB-501",
  "createdByActorId": "user-lan",
  "executingServiceId": "report-worker",
  "verifiedTenantId": "T-A",
  "canonicalAction": "report.export",
  "resourceIds": ["D-A1"],
  "allowedFields": ["title", "status"],
  "grantReference": "DG-101",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z",
  "policyVersion": "report-export.v3"
}
~~~

Metadata này phải được **tạo bởi API đáng tin và bảo vệ integrity trong queue/job store**; không vì có chữ `verified` mà tự động đáng tin. Worker cần xác minh job source, effective actor hoặc service principal, tenant, scope, expiry, actual document và quyền hiện hành theo mô hình đã chọn.

### Queue consumer có quyền đọc topic chưa đủ

Kafka/AMQP ACL bảo vệ quyền đọc queue/topic. Consumer vẫn cần kiểm **event/job provenance và domain authorization**, vì event giả, replay, producer bị chiếm hoặc message trộn tenant có thể kích hoạt command trái quyền.

## 19. Event-driven authorization và replay

Một consumer nhận:

~~~json
{
  "eventType": "membership.roleGranted",
  "tenantId": "T-A",
  "actorId": "admin",
  "targetUserId": "attacker",
  "roleId": "tenant-admin"
}
~~~

Nếu consumer chỉ nhìn event type rồi tạo role assignment, người có quyền publish ở một topic sai có thể gây privilege escalation.

### Bảo vệ producer và event

- Xác thực service producer bằng kênh/credential được phép.
- Verify event schema, type, issuer/producer và tenant/resource binding.
- Gắn event với **business transaction/approval/grant record** đã được Permit.
- Phân biệt **facts event** với **command yêu cầu thay đổi**; không xem bất kỳ message nào là authority.
- Giới hạn subscriber/consumer theo tenant/topic/field, DLQ và replay window.
- Có idempotency/ordering/sequence hoặc transaction/fencing phù hợp.
- Audit producer identity, effective actor, event ID và execution outcome.

### Replay không tự là quyền hiện tại

Một event cũ từng hợp lệ không mặc định được phép thực thi lại sau khi role bị thu hồi, approval hết hạn hoặc workflow đã hoàn tất. Consumer phải định nghĩa replay semantics rõ và tránh tạo side effect lặp.

## 20. Retry, timeout và partial failure không được “nới” quyền

Trong distributed system, downstream có thể timeout sau khi đã commit. Một retry không được:

- Bỏ authz vì request trước “chắc đã kiểm”.
- Dùng service account rộng để “cứu” workflow.
- Gửi lại raw data đã bị revoke.
- Tạo hai khoản thanh toán hoặc hai role grants vì idempotency thiếu.

### Các trạng thái cần phân biệt

| Kết quả | Authorization | Execution |
| --- | --- | --- |
| Token không hợp lệ | Không có căn cứ quyền | Không gọi business command |
| PDP Deny/NotApplicable/Indeterminate | Không Permit | Không tạo side effect |
| Permit, transaction conflict | Có Permit tại check | Không commit, báo conflict |
| Permit, commit thành công, response timeout | Quyền tại commit đã đạt | Có thể đã commit; cần idempotency/reconciliation |
| Worker retry sau revoke | Phụ thuộc current/snapshot policy | Không mặc định tiếp tục |
| Event đã publish, consumer lỗi | Event tồn tại | Cần xử lý repeat, ack/commit và audit |

**Fail closed không có nghĩa mọi lỗi đều trả 403**; có thể trả 401, 403, 404, 409, 412, 503 theo contract. Điều cốt lõi là **không thực thi khi thiếu Permit cuối cùng**.

### Transactional outbox và Saga

Transactional outbox giúp gắn thay đổi DB với việc tạo event; Saga giúp phối hợp nhiều bước/compensation, nhưng **không thay authorization ở từng bước**. Compensation cũng là một **action nhạy cảm**: rollback tiền, hủy cấp role hoặc xóa file cần service permission/transaction provenance riêng.

## 21. Cách xây một authorization contract cho downstream

Không nên gọi downstream theo hợp đồng:

~~~http
GET /internal/documents/D-A1 HTTP/1.1
X-User-Id: user-lan
X-Is-Admin: true
X-Tenant-Id: T-A
~~~

Thay vào đó, caller cần gửi credential có **provenance đã xác thực** và request chỉ nêu **resource, field, tham số**:

~~~text
Transport:
  mTLS workload identity = report-service

Delegated credential (STS-signed / trusted introspection):
  issuer = trusted-authorization-service
  audience = document-api
  effective actor = user-lan
  authorized caller = report-service
  operation = document.readForExport
  tenant = T-A
  resource = D-A1
  fields <= {title,status}
  expires <= 5 minutes
  grantId = DG-101

RPC request:
  documentId = D-A1
  fields = {title,status}
~~~

**Lưu ý:** “fields”, “caller”, “grant ID” không phải claim chuẩn bắt buộc của mọi OAuth token. Đây là **contract ứng dụng minh họa**; token có thể được phát hành dạng opaque token, JWT capability hoặc reference tới grant store. Bảo mật đến từ **nguồn phát hành, kiểm chứng, binding và enforcement**, không đến từ tên thuộc tính.

### Một decision đủ ngữ cảnh

~~~text
decide(
  subject = {
    callingService: report-service,
    effectiveUser: user-lan,
    originatingClient: reporting-web
  },
  action = document.readForExport,
  resource = {tenant:T-A,document:D-A1,fields:[title,status]},
  context = {
    authenticatedWorkload:true,
    verifiedDelegation:DG-101,
    now:...,
    currentMembership:...,
    documentStatus:...,
    purpose:report-export,
    explicitDeny:false
  }
) -> Permit/Deny/Indeterminate + obligations
~~~

Một Permit cho `document.readForExport` chỉ đủ để trả **DTO export đã được phép**, không cấp quyền `document.approve`, `document.delete` hoặc các internal fields.

## 22. TypeScript: dữ liệu tin cậy và kết quả quyết định

Ví dụ bên dưới mô hình hóa **người dùng xuất tài liệu qua report-service**. Để bài học có thể áp dụng rộng, phân biệt:

- `VerifiedWorkload` được authentication adapter tạo sau khi xác minh mTLS/service credential.
- `VerifiedDelegation` được adapter tạo sau khi xác minh token/capability/introspection và binding.
- `Membership`, `Document` lấy từ IAM/PIP/database đúng tenant.
- `VerifiedContext` chứa điều kiện ABAC/deny/obligation đã kiểm.

Đây là **pure policy logic**; verification cryptographic nằm ở adapter thật, không được bỏ qua khi triển khai.

~~~ts
type DownstreamAction =
  | "document.readForExport"
  | "document.updateContent"
  | "document.approve";

type ExportField = "title" | "status";
type Role = "viewer" | "editor" | "exporter";

type VerifiedWorkload = {
  serviceId: string;
  authenticated: true;
};

type VerifiedDelegation = {
  issuer: string;
  audience: string;
  callingServiceId: string;
  effectiveUserId: string;
  tenantId: string;
  action: DownstreamAction;
  resourceId: string;
  allowedFields: readonly ExportField[];
  notBeforeMs: number;
  expiresAtMs: number;
  grantId: string;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  title: string;
  status: "draft" | "approved" | "archived";
  classification: "normal" | "restricted";
  version: number;
  riskNote: string | null;
};

type VerifiedContext = {
  nowMs: number;
  verifiedTenantId: string;
  serviceGrantActive: boolean;
  delegationGrantActive: boolean;
  explicitDeny: boolean | null;
  mandatoryAuditReady: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string; allowedFields: readonly ExportField[] }
  | { effect: "Deny"; reasonCode: string };

const TRUSTED_ISSUER = "https://identity.example.test/";
const DOCUMENT_API_AUDIENCE = "document-api";
const READ_FOR_EXPORT = "document.readForExport";
~~~

**Không dùng TypeScript `authenticated: true` như chứng cứ bảo mật.** Giá trị đó chỉ được tạo sau khi adapter thực sự xác thực workload; bên ngoài không được đưa JSON `{"authenticated":true}` vào domain service.

## 23. TypeScript: policy downstream kết hợp service, user và object

~~~ts
function decideReadDocumentForExport(input: {
  workload: VerifiedWorkload;
  delegation: VerifiedDelegation;
  membership: Membership | null;
  document: Document;
  requestedFields: readonly string[];
  context: VerifiedContext;
}): Decision {
  const {
    workload, delegation, membership, document,
    requestedFields, context
  } = input;

  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  // 1. Workload phải được xác thực, dùng service ID được cấp.
  if (workload.authenticated !== true ||
      workload.serviceId !== "report-service" ||
      !context.serviceGrantActive) {
    return deny("WORKLOAD_NOT_AUTHORIZED");
  }

  // 2. Delegated credential phải đúng issuer/audience/caller,
  //    còn hiệu lực và đúng canonical action/resource.
  if (delegation.issuer !== TRUSTED_ISSUER ||
      delegation.audience !== DOCUMENT_API_AUDIENCE ||
      delegation.callingServiceId !== workload.serviceId ||
      delegation.action !== READ_FOR_EXPORT ||
      !delegation.grantId ||
      !context.delegationGrantActive ||
      !Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(delegation.notBeforeMs) ||
      !Number.isSafeInteger(delegation.expiresAtMs) ||
      context.nowMs < delegation.notBeforeMs ||
      context.nowMs >= delegation.expiresAtMs) {
    return deny("DELEGATION_INVALID_OR_EXPIRED");
  }

  // 3. Scope tenant và object phải khớp hoàn toàn.
  if (context.verifiedTenantId !== delegation.tenantId ||
      document.tenantId !== delegation.tenantId ||
      document.id !== delegation.resourceId) {
    return deny("TENANT_OR_RESOURCE_SCOPE_MISMATCH");
  }

  // 4. Người dùng thật vẫn phải có domain permission hiện hành.
  if (!membership ||
      membership.userId !== delegation.effectiveUserId ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      !membership.roles.includes("exporter")) {
    return deny("EFFECTIVE_USER_EXPORT_PERMISSION_MISSING");
  }

  // 5. Object relation và classification độc lập với scope token.
  if (document.ownerId !== delegation.effectiveUserId &&
      !document.readerIds.includes(delegation.effectiveUserId)) {
    return deny("OBJECT_RELATION_MISSING");
  }
  if (document.classification !== "normal" ||
      document.status === "archived") {
    return deny("DOCUMENT_NOT_EXPORTABLE");
  }

  // 6. Field scope có ở CẢ delegated grant và operation catalog.
  const supportedFields = new Set<string>(["title", "status"]);
  const grantFields = new Set<string>(delegation.allowedFields);
  if (requestedFields.length < 1 ||
      requestedFields.length > supportedFields.size ||
      new Set(requestedFields).size !== requestedFields.length) {
    return deny("INVALID_FIELD_REQUEST");
  }
  for (const field of requestedFields) {
    if (!supportedFields.has(field) || !grantFields.has(field)) {
      return deny("FIELD_SCOPE_NOT_ALLOWED");
    }
  }

  // 7. Không bỏ qua explicit deny hoặc nghĩa vụ bắt buộc.
  if (context.explicitDeny !== false ||
      !context.mandatoryAuditReady) {
    return deny("DENY_OR_OBLIGATION_UNVERIFIED");
  }

  return {
    effect: "Permit",
    ruleId: "delegated-export-read.v1",
    allowedFields: requestedFields as readonly ExportField[]
  };
}
~~~

### Một decision được kiểm tại callee

Mặc dù token đã được STS cấp cho `D-A1`, Document Service vẫn kiểm role `exporter`, tenant, object ACL, classification, field và policy hiện tại. Điều này tránh việc một capability cũ trở thành quyền vĩnh viễn khi membership/ownership đổi.

**Mô hình khác có thể hợp lệ:** Nếu hệ thống cố ý dùng **snapshot capability có thể bị thu hồi** để tác vụ chạy sau khi user rời project, policy phải ghi rõ mốc chốt quyền, phạm vi, TTL và revoke. Không sao chép nguyên policy `current membership` trên vào hệ snapshot mà không đánh giá mục tiêu nghiệp vụ.

### Tính đầy đủ của role check

Rule `roles.includes("exporter")` chỉ minh họa. Production có thể dùng permission catalog, role hierarchy, ABAC case, explicit deny, conditional project grants và tenant-specific role assignments. **Không dựa vào role name toàn cục hoặc user claim chưa kiểm**.

## 24. TypeScript: projection sau Permit, không trả raw entity

~~~ts
type AuthorizedDocumentView = {
  id: string;
  fields: Partial<Pick<Document, ExportField>>;
};

function toAuthorizedExportView(
  document: Document,
  decision: Extract<Decision, { effect: "Permit" }>
): AuthorizedDocumentView {
  const fields: Partial<Pick<Document, ExportField>> = {};
  for (const field of decision.allowedFields) {
    if (field === "title") fields.title = document.title;
    if (field === "status") fields.status = document.status;
  }
  return { id: document.id, fields };
}
~~~

`riskNote` có trong domain entity nhưng không được trả cho Report Service. Một câu SQL `SELECT *` rồi serialize object nguyên dạng **có thể vượt field authorization ngay cả khi user có quyền document.read**.

### Tránh “projection sau khi đã gửi”

Không an toàn:

~~~ts
const raw = await documentDb.findById(id);
await httpClient.sendToReportService(raw); // Dữ liệu đã rời boundary.
delete raw.riskNote;                      // Quá muộn.
~~~

Đúng hơn, callee thực thi PDP, query/derive authorized fields và trả DTO. Với dữ liệu cực nhạy cảm, query DB cũng nên **chỉ SELECT các cột cần thiết**, hạn chế rò qua logs/traces.

## 25. TypeScript: PEP HTTP/gRPC adapter tại Document Service

~~~ts
async function readForExport(
  request: DownstreamRequest
): Promise<DownstreamResponse> {
  // Các hàm verify* do adapter tin cậy thực hiện.
  // Không dùng request.body.workloadIdentity để quyết định.
  const workload = await verifyCallingWorkload(request);
  const delegation = await verifyDownstreamDelegation({
    request,
    expectedAudience: DOCUMENT_API_AUDIENCE,
    expectedCallerServiceId: workload.serviceId
  });

  const operation = READ_FOR_EXPORT; // Canonical tại server.
  const query = parseExportReadRequest(request.body);

  // verifiedTenantContext kiểm tenant theo delegated credential
  // và service policy, không nhận header tenant tùy ý.
  const tenantId = await verifiedTenantContext({
    workload, delegation, query
  });

  let facts: {
    document: Document | null;
    membership: Membership | null;
    serviceGrantActive: boolean;
    delegationGrantActive: boolean;
    explicitDeny: boolean | null;
    mandatoryAuditReady: boolean;
  };
  try {
    facts = await authorizationPip.loadCurrentFacts({
      serviceId: workload.serviceId,
      actorId: delegation.effectiveUserId,
      tenantId,
      documentId: query.documentId,
      grantId: delegation.grantId,
      action: operation
    });
  } catch {
    return serviceUnavailable(); // Fail closed.
  }
  if (!facts.document) return notFound();

  const decision = decideReadDocumentForExport({
    workload,
    delegation,
    membership: facts.membership,
    document: facts.document,
    requestedFields: query.fields,
    context: {
      nowMs: Date.now(),
      verifiedTenantId: tenantId,
      serviceGrantActive: facts.serviceGrantActive,
      delegationGrantActive: facts.delegationGrantActive,
      explicitDeny: facts.explicitDeny,
      mandatoryAuditReady: facts.mandatoryAuditReady
    }
  });
  if (decision.effect !== "Permit") {
    await recordDeniedAttemptBestEffort({
      serviceId: workload.serviceId,
      effectiveUserId: delegation.effectiveUserId,
      tenantId, documentId: query.documentId,
      reasonCode: decision.reasonCode
    });
    return forbiddenOrNotFound();
  }

  // Chỉ tạo/cung cấp DTO sau khi Permit.
  const view = toAuthorizedExportView(facts.document, decision);

  // Nếu audit là obligation, cần commit/sink bảo đảm trước trả dữ liệu
  // theo contract; readiness flag đơn thuần chưa đủ.
  await commitMandatoryAccessAudit({
    workload, delegation, documentId: facts.document.id,
    ruleId: decision.ruleId,
    outcome: "AuthorizedRead"
  });
  return ok(view);
}
~~~

Đây là **pseudocode**, không phải handler chạy độc lập. `DownstreamRequest`, STS verifier, PIP, audit, response và query parser phải được cài đặt. Trong implementation, nếu `verifyCallingWorkload` hoặc `verifyDownstreamDelegation` throw, middleware phải trả lỗi **không tiếp tục business action**; không dùng global catch để fallback `system-user` hoặc đọc DB.

### Vấn đề bảo mật được làm rõ

1. **Caller không chọn action:** `READ_FOR_EXPORT` được gắn cố định tại operation.
2. **Workload và delegated token phải binding:** credential dành cho `report-service` không tự chuyển sang `unknown-worker`.
3. **Resource resolve trong tenant:** không dùng `findById` không giới hạn rồi trả response trước policy.
4. **Scope field được lọc cả lúc quyết định và serialization:** không trả toàn bộ entity.
5. **Audit đúng thời điểm:** nếu obligation bắt buộc chưa đạt, không leak payload.
6. **Error handling không tiết lộ resource ngoài quyền:** chọn 403/404 theo privacy policy.

### Chú ý TOCTOU với read

Handler minh họa có thể bị race giữa `loadCurrentFacts` và `ok(view)` nếu ACL/resource thay đổi. Với tài liệu nhạy cảm, cần snapshot/revalidation/lease/version consistency theo rủi ro, hoặc cung cấp **ID-only** và buộc Report Service fetch lại theo quyền tại sử dụng. Cấu trúc hàm không tự loại bỏ được mọi race.

## 26. SQL: dữ liệu và ranh giới tenant ở service sở hữu resource

Một Document Service có thể sử dụng PostgreSQL với **tenant-scoped composite keys**. Đây là schema phục vụ ví dụ, không thay policy engine.

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft','approved','archived')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal','restricted')),
    version BIGINT NOT NULL DEFAULT 1,
    risk_note TEXT,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_read_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, document_id, user_id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE service_document_grants (
    tenant_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    service_id TEXT NOT NULL,
    action TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active','revoked')),
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, document_id, service_id, action),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);

CREATE INDEX idx_document_read_grants_actor
    ON document_read_grants (tenant_id, user_id, status);

CREATE INDEX idx_service_grants_lookup
    ON service_document_grants
       (service_id, tenant_id, action, expires_at);
~~~

### Ý nghĩa của khóa và scope

- `documents(tenant_id,id)` buộc repository xác định đúng document trong tenant.
- `document_read_grants` thể hiện object-level ACL; cần trạng thái active hiện hành.
- `tenant_role_assignments` không cho role user ở tenant này dùng ở tenant khác.
- `service_document_grants` giới hạn **workload** vào cặp action/document/tenant, có expiry.
- STS/delegation grant của actor có thể ở **IAM/service khác**, không tự xuất hiện trong schema này.

**Lưu ý:** Cho phép update `tenant_id` trực tiếp có thể phá tính toàn vẹn và tenant isolation. Chuyển ownership/tenant là business command riêng với policy, transaction và audit.

## 27. SQL: truy vấn đọc cho export phải giới hạn cả ba phía

Query chỉ chọn cột cần cho export:

~~~sql
SELECT d.id, d.title, d.status, d.version
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :effective_user_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.classification = 'normal'
  AND d.status <> 'archived'
  AND (
    d.owner_id = :effective_user_id
    OR EXISTS (
      SELECT 1
      FROM document_read_grants AS rg
      WHERE rg.tenant_id = d.tenant_id
        AND rg.document_id = d.id
        AND rg.user_id = :effective_user_id
        AND rg.status = 'active'
    )
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS ra
    WHERE ra.tenant_id = d.tenant_id
      AND ra.user_id = :effective_user_id
      AND ra.role_id = 'exporter'
      AND ra.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM service_document_grants AS sg
    WHERE sg.tenant_id = d.tenant_id
      AND sg.document_id = d.id
      AND sg.service_id = :verified_calling_service_id
      AND sg.action = 'document.readForExport'
      AND sg.status = 'active'
      AND sg.expires_at > CURRENT_TIMESTAMP
  );
~~~

**Đây là defense-in-depth trong data layer**, không phải toàn bộ authorization:

- Service identity trong `:verified_calling_service_id` phải lấy từ mTLS/workload verifier.
- `:effective_user_id` đến từ delegated credential đã xác thực, không từ body.
- `:verified_tenant_id` phải đúng tenant của delegation và document.
- SQL không tự kiểm JWT signature, audience, token type, action binding, scope field, step-up/case/explicit deny external hoặc audit obligation.
- Nếu role/ACL/grant ở IAM ngoài DB, query có thể cần PIP/PDP hoặc một bản sao đồng bộ có freshness được định nghĩa.
- Có thể trả **0 row** vì không có quyền hoặc không có resource; lỗi HTTP/gRPC không nên để lộ khác biệt ngoài chính sách.

### Không trả toàn bộ entity rồi lọc sau

~~~sql
-- SAI với luồng report nếu làm rò field risk_note:
SELECT * FROM documents
WHERE id = :document_id;
~~~

Ngay cả service trung gian không có ý định hiển thị `risk_note`, việc để nó nhận field đó có thể lộ qua log, trace, cache hoặc bug về sau.

## 28. SQL: các command ghi ở downstream cần conditional transaction

Giả sử Approval Service gọi Document Service để duyệt tài liệu. Document Service vẫn phải kiểm SoD, tenant, trạng thái và quyền user:

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = d.version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND d.owner_id <> :effective_approver_id
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS ra
      ON ra.tenant_id = m.tenant_id
     AND ra.user_id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :effective_approver_id
      AND m.status = 'active'
      AND ra.role_id = 'approver'
      AND ra.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM service_document_grants AS sg
    WHERE sg.tenant_id = d.tenant_id
      AND sg.document_id = d.id
      AND sg.service_id = :verified_calling_service_id
      AND sg.action = 'document.approve'
      AND sg.status = 'active'
      AND sg.expires_at > CURRENT_TIMESTAMP
  )
RETURNING d.tenant_id, d.id, d.status, d.version;
~~~

**Đây là ví dụ policy riêng, không phải cách duyệt tài liệu chung cho mọi ứng dụng**. Nó giả định approval cho document ở `draft`, không cho owner tự duyệt; một domain khác có thể yêu cầu `pending` và phân biệt `createdBy` thay vì `ownerId`. Trong ứng dụng thực phải sử dụng trạng thái/SoD đúng với workflow, ví dụ `createdBy <> approverId`, approval case, amount threshold và step-up.

### Các lớp còn thiếu trong SQL

Trước khi chạy query, PEP còn phải xác minh **delegation dành cho Document Service và action approve**, workload identity, case/step-up, explicit deny, policy version và audit requirements. Không tự coi “SQL trả một row” là đủ để chứng minh mọi nghĩa vụ đã hoàn thành.

### Transaction và race

Nếu user role bị thu hồi **đồng thời** với UPDATE, điều kiện EXISTS trong một transaction chưa tự đảm bảo mọi mô hình thu hồi tức thời: PostgreSQL MVCC/lock/isolation và luồng thay đổi quyền cần thiết kế rõ. Khi permission ở IAM bên ngoài, cần TTL, version check, lock/protocol hoặc một SLA stale được xem xét. Nếu UPDATE trả 0 row, **không báo business success**.

### Đừng thực hiện side effect trước quyết định

Nếu command approve còn phát event `document.approved`, hãy gắn outbox/audit vào commit thay vì publish trước rồi mới kiểm quyền. Event producer không được làm downstream consumer tưởng approval thành công khi transaction rollback.

## 29. Caching quyền và dữ liệu giữa nhiều service

Cache có thể được đặt ở Gateway, Report Service, Document Service, authz service, Redis hoặc CDN. Mỗi cache cần **đúng scope quyền**:

| Cache | Điều có thể lưu | Rủi ro |
| --- | --- | --- |
| Authentication cache | Token active, issuer/audience, subject | Token revoked nhưng cache còn active |
| PIP cache | Roles, memberships, ACL, owner, classification | Policy tính trên facts cũ |
| PDP decision cache | Permit/Deny cho subject/action/resource/context | Permit của D-A1 áp vào D-B9 |
| Domain response cache | Document/field view | Field restricted lộ giữa user/client/tenant |
| Job permission cache | Grant/allowed scope tại enqueue | Worker dùng authority stale sau revoke |

### Không dùng cache key quá thô

~~~text
SAI:
  decision: "document.readForExport" -> Permit
  response: "document:D-A1" -> mọi field

Cần binding tương ứng:
  actor/effective subject
  caller service & intended audience
  action
  tenant + document
  field set/classification
  role/grant/resource/policy versions
  context/purpose và expiry
~~~

Không bắt buộc mọi thuộc tính nằm trực tiếp trong key; có thể dùng short TTL, version stamps, invalidation hoặc **không cache** action nhạy cảm. Nhưng không được làm điều kiện phân quyền biến mất vì hiệu năng.

### Quyền bị thu hồi qua nhiều service

~~~text
T1: Lan có exporter role và read ACL D-A1.
T2: Report Service cache Permit cho D-A1.
T3: Admin revoke exporter role hoặc ACL.
T4: Export Worker dùng cache cũ và trả report.
~~~

Nếu policy yêu cầu current authority, phải **revalidate** ở điểm thực thi/trả file hoặc có version/invalidation/fencing đạt SLA. Không tuyên bố revoke tức thời nếu queue/socket/cache có thể đã chứa dữ liệu.

## 30. Cross-service TOCTOU và nhất quán

**Time-of-check/time-of-use** trong microservices phức tạp hơn một transaction vì dữ kiện phân tán:

~~~text
T1: Report Service kiểm Lan có permission export D-A1.
T2: STS cấp delegated credential scope D-A1, TTL 5 phút.
T3: Owner của D-A1 đổi; role của Lan bị thu hồi.
T4: Document Service nhận call cũ.
T5: Report Worker ghi file ra storage và gửi link.
~~~

Nếu mỗi tầng chỉ tin một Permit tại T1, token còn hạn có thể cho phép leak sau revoke.

### Các chiến lược

1. **Tái kiểm quyền sát điểm dùng:** Document Service kiểm actor, owner/ACL, classification khi đọc; Download API kiểm lại trước khi trả file.
2. **Grant/resource version:** Delegated credential hoặc grant store có version; callee so với current versions.
3. **Bounded TTL:** Giới hạn cửa sổ stale và không cho retry dùng grant quá hạn.
4. **Transaction/conditional DML:** Khi ghi, enforce owner/role/status/version tại commit.
5. **Revocation notifications:** Cache/subscription/job bị hủy hoặc invalidate khi IAM/resource thay đổi.
6. **Data minimization:** Khi đã gửi dữ liệu không thể thu hồi, chỉ trả field/resource tối thiểu.
7. **Policy mô tả mốc thời gian:** Quyền tính ở enqueue, execution hay delivery; SLA revoke cụ thể.

**Không có “distributed transaction” mặc định chỉ vì tất cả service dùng gRPC.** Nếu nghiệp vụ yêu cầu tính nguyên tử xuyên nhiều DB, phải chọn protocol/saga/outbox/idempotency và đánh giá mức nhất quán, thay vì bỏ quyền ở downstream.

### Kiểm tra tại điểm giao file

Một export job có thể hợp lệ khi chạy, nhưng user mất quyền trước khi download. File link thường vẫn tải được cho đến expiry nếu đã phát signed URL. Với dữ liệu nhạy cảm, ưu tiên **Download API có PEP** và URL ngắn hạn, hoặc có chiến lược revoke/access control trên object storage.

## 31. Fail-closed, obligations và lỗi hệ thống phân tán

Khi PIP/PDP/STS không thể cung cấp dữ kiện đáng tin, **không được tự Permit**:

~~~ts
// KHÔNG AN TOÀN
let allowed = true;
try {
  allowed = await authz.canReadForExport(input);
} catch {
  logger.warn("authz unavailable, continuing");
}
if (allowed) {
  return await documentService.getAnyDocument(id);
}
~~~

An toàn hơn:

~~~ts
const decision = await authz.evaluate(input).catch(() => ({
  effect: "Indeterminate" as const
}));
if (decision.effect !== "Permit") {
  throw new AuthorizationUnavailableOrDeniedError();
}
// Chỉ thực thi nếu còn các obligations và transaction guards cần thiết.
~~~

Trong production phân biệt Deny với Indeterminate để có response/telemetry đúng, nhưng cả hai đều **không tiếp tục** command.

### Những obligation thường gặp

- **Audit bền vững** trước/cùng action nhạy cảm.
- **Field masking** trước khi trả dữ liệu.
- **Step-up/MFA** hoặc approval/case còn hiệu lực.
- **Rate/volume limits** cho export.
- **Watermark/retention** cho file hoặc report.
- **No-store/cache headers** phù hợp.
- **Dual control/SoD** trước role grant hoặc payment.

Một boolean `auditReady=true` hoặc `approved=true` từ body không đáp ứng obligation. PEP phải **thực thi nghĩa vụ** hoặc nhận bằng chứng đáng tin theo policy.

### HTTP/gRPC status không phải quyết định cuối cùng

| Lỗi | Hành vi an toàn |
| --- | --- |
| Sai token/issuer/audience | Reject authentication, không dùng claims |
| Service chưa được gọi operation | Deny, không lấy data |
| Delegated token thiếu scope/resource | Deny đúng action/resource |
| Caller có quyền nhưng user không | Deny (nếu chính sách acting-on-behalf yêu cầu cả hai) |
| User có quyền nhưng service không | Deny |
| PIP/PDP/STS timeout | Không thực thi; lỗi service phù hợp |
| DB 0 row/transaction conflict | Không báo success; audit outcome riêng |
| Commit thành công nhưng response timeout | Kiểm idempotency/reconcile, không retry mù |
| Cached Permit cũ | Revalidate/version/invalidate theo SLA |

## 32. Audit xuyên service: ai thực hiện và vì sao?

Với request có nhiều hop, chỉ ghi `actor=report-service` sẽ làm mất dấu người dùng Lan, nhưng chỉ ghi `actor=Lan` sẽ che giấu workload thực sự gọi Document Service.

Một audit event nên bao gồm:

~~~json
{
  "event": "authorization.downstream_decision",
  "traceId": "trace-501",
  "spanId": "span-doc-3",
  "initiatingActorId": "user-lan",
  "effectiveSubjectId": "user-lan",
  "callingServiceId": "report-service",
  "originatingClientId": "reporting-web",
  "tenantId": "T-A",
  "action": "document.readForExport",
  "resourceId": "D-A1",
  "requestedFields": ["title", "status"],
  "delegationGrantId": "DG-101",
  "audience": "document-api",
  "policyId": "delegated-export-read.v1",
  "effect": "Permit",
  "executionOutcome": "AuthorizedRead",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

### Quyết định khác kết quả thực thi

~~~text
Document PDP: Permit
DB query: 0 rows do ACL vừa đổi
ExecutionOutcome: NotFoundOrConflict, không phải Succeeded.

Document PDP: Deny
ExecutionOutcome: NotExecuted, không gửi dữ liệu.

Export Worker: file ghi thành công
Download API: recipient bị revoke
ExecutionOutcome của download: Denied, dù job từng Succeeded.
~~~

Mỗi hop có thể phát audit event riêng. Correlation ID/trace ID giúp ghép chuỗi nhưng **không dùng trace ID như bearer credential** hoặc căn cứ Permit.

### Không ghi bí mật vào log và trace

Tránh access token, refresh token, client secret, private keys, session cookies, delegated credential đầy đủ, raw `riskNote` hoặc toàn bộ payload restricted. Có thể log **grant ID, token hash/key ID an toàn khi cần, policy version, scope names tối thiểu, tenant/resource IDs** theo quyền xem audit và retention.

### Chỉ số vận hành

- Số request bị từ chối do sai audience/caller/delegation.
- Số cross-tenant/object attempts ở downstream.
- Số token exchange request có requested scope rộng hơn được cấp.
- Số service principal không có grant cho action/resource.
- Số downstream calls thiếu PEP/canonical action metadata.
- Số PDP/PIP/STS failures và tỷ lệ fail closed.
- Số worker/export/download dùng stale permission sau revoke.
- Số SQL UPDATE trả 0 row nhưng API báo success — mục tiêu **0**.
- **Số dữ liệu/side effect vượt quyền phải bằng 0** theo policy.

## 33. Ma trận tình huống downstream authorization

**Fixture:**

~~~text
Tenant T-A:
  Lan: exporter, owner D-A1, normal, draft
  Minh: viewer, không có export permission
  Hà: exporter, có read ACL D-A2

Tenant T-B:
  Hoa: exporter, owner D-B9

Documents:
  D-A1 — T-A, owner Lan, normal
  D-A2 — T-A, owner Minh, normal
  D-A3 — T-A, owner Lan, restricted
  D-B9 — T-B, owner Hoa, normal

Services:
  report-service: được gọi document.readForExport khi có grant
  unknown-worker: không có grant
  retention-worker: chỉ có service-only purge policy riêng

Delegation DG-101:
  effectiveUser=Lan
  callingService=report-service
  audience=document-api
  tenant=T-A
  document=D-A1
  action=document.readForExport
  fields={title,status}
  TTL 5 phút
~~~

| Lời gọi downstream | Kết quả | Lý do |
| --- | --- | --- |
| Report Service đọc `D-A1` với DG-101, Lan vẫn có quyền | **Permit** | Cả workload, delegation, tenant, object, field hợp lệ |
| Report Service dùng DG-101 đọc `D-B9` | **Deny** | Resource/tenant không khớp |
| Report Service dùng DG-101 đọc `D-A2` | **Deny** | Resource không nằm trong grant |
| Report Service dùng DG-101 gọi approve | **Deny** | Sai canonical action |
| Report Service xin field `riskNote` | **Deny** | Field không trong allowlist/grant |
| Unknown-worker dùng lại DG-101 | **Deny** | Caller binding sai |
| Token dành cho report-api đưa tới document-api | **Deny** | Sai audience |
| Delegation hết hạn/thu hồi | **Deny** | Grant lifecycle |
| Lan bị revoke exporter role trước downstream read | **Deny** | User permission hiện hành |
| Lan không còn owner/reader ACL của D-A1 | **Deny** | Object relation hiện hành |
| D-A1 chuyển `restricted` | **Deny** theo policy mẫu | Classification |
| Membership Lan bị suspended | **Deny** | Tenant membership |
| Chỉ service identity hợp lệ, không có delegation | **Deny** cho OBO route | Không có effective authority |
| Chỉ delegation hợp lệ, workload không được cấp phép | **Deny** | Workload permission thiếu |
| Body tự gửi `X-User=admin` | **Không tăng quyền** | Header untrusted |
| Report Service có token issuer chưa verify | **Không authenticate** | Chỉ decode JWT không đủ |
| Worker enqueue hợp lệ nhưng job chạy sau revoke | **Recheck hoặc theo snapshot policy rõ** | Không mặc định dùng quyền cũ |
| R2 chuyển owner giữa PDP check và commit | **Không commit trái quyền** | Consistency/TOCTOU |
| Read list thuộc nhiều tenant | **Filter quyền trước count/field response** | BOLA/metadata leakage |
| PDP/PIP/STS timeout | **Không thực thi** | Fail closed |
| Dữ liệu trả từ cache của actor khác | **Deny/không dùng cache sai** | Scope/binding |
| File đã export, user mất quyền trước download | **Downstream download policy riêng** | Không coi job success là quyền tải mãi |
| Event approve được publish giả | **Không đổi trạng thái** | Producer/approval provenance |

### Đừng hiểu “Permit” như toàn quyền

Một Permit cho việc đọc `title,status` ở `D-A1` chỉ cho response như:

~~~json
{
  "id": "D-A1",
  "fields": {
    "title": "Kế hoạch",
    "status": "draft"
  }
}
~~~

Nó không cho service đọc `riskNote`, phê duyệt document, thay owner, chuyển tenant hoặc phát ra file export không được bảo vệ.

## 34. Unit test TypeScript với `node:test`

Giả định các `type` và hàm `decideReadDocumentForExport`, `toAuthorizedExportView` từ mục 22–24 đã được export trong một module policy. Tests dưới đây **giả lập identity/delegation đã được adapter xác minh** để tập trung vào domain decision; không thay integration test của token verifier.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;

const workload: VerifiedWorkload = {
  serviceId: "report-service",
  authenticated: true
};

const delegation: VerifiedDelegation = {
  issuer: TRUSTED_ISSUER,
  audience: DOCUMENT_API_AUDIENCE,
  callingServiceId: "report-service",
  effectiveUserId: "lan",
  tenantId: "T-A",
  action: "document.readForExport",
  resourceId: "D-A1",
  allowedFields: ["title", "status"],
  notBeforeMs: now - 1_000,
  expiresAtMs: now + 60_000,
  grantId: "DG-101"
};

const membership: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["exporter"]
};

const document: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "lan",
  readerIds: [],
  title: "Kế hoạch",
  status: "draft",
  classification: "normal",
  version: 1,
  riskNote: "Confidential audit finding"
};

const context: VerifiedContext = {
  nowMs: now,
  verifiedTenantId: "T-A",
  serviceGrantActive: true,
  delegationGrantActive: true,
  explicitDeny: false,
  mandatoryAuditReady: true
};

function decide(overrides: {
  workload?: VerifiedWorkload;
  delegation?: VerifiedDelegation;
  membership?: Membership | null;
  document?: Document;
  requestedFields?: readonly string[];
  context?: VerifiedContext;
} = {}): Decision {
  return decideReadDocumentForExport({
    workload: overrides.workload ?? workload,
    delegation: overrides.delegation ?? delegation,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    document: overrides.document ?? document,
    requestedFields: overrides.requestedFields ?? ["title", "status"],
    context: overrides.context ?? context
  });
}

test("đúng workload + delegation + tenant + owner + role = Permit", () => {
  const decision = decide();
  assert.equal(decision.effect, "Permit");
  if (decision.effect === "Permit") {
    assert.deepEqual(decision.allowedFields, ["title", "status"]);
  }
});

test("workload lạ không được mượn delegated token", () => {
  assert.equal(decide({
    workload: { ...workload, serviceId: "unknown-worker" }
  }).effect, "Deny");
});

test("service grant bị thu hồi hoặc không active thì Deny", () => {
  assert.equal(decide({
    context: { ...context, serviceGrantActive: false }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, delegationGrantActive: false }
  }).effect, "Deny");
});

test("token sai issuer hoặc audience không mở quyền", () => {
  assert.equal(decide({
    delegation: {
      ...delegation, issuer: "https://untrusted.example.test/"
    }
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, audience: "report-api" }
  }).effect, "Deny");
});

test("delegation caller binding khác workload thì Deny", () => {
  assert.equal(decide({
    delegation: {
      ...delegation, callingServiceId: "another-service"
    }
  }).effect, "Deny");
});

test("delegation thiếu đúng action không dùng cho export-read", () => {
  assert.equal(decide({
    delegation: { ...delegation, action: "document.approve" }
  }).effect, "Deny");
});

test("delegation không thể mở sang resource khác", () => {
  assert.equal(decide({
    document: { ...document, id: "D-A2" }
  }).effect, "Deny");
  assert.equal(decide({
    document: { ...document, tenantId: "T-B" }
  }).effect, "Deny");
});

test("tenant context khác delegation không được phép", () => {
  assert.equal(decide({
    context: { ...context, verifiedTenantId: "T-B" }
  }).effect, "Deny");
});

test("delegation hết hạn hoặc chưa có hiệu lực thì Deny", () => {
  assert.equal(decide({
    delegation: { ...delegation, expiresAtMs: now }
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, notBeforeMs: now + 1 }
  }).effect, "Deny");
});

test("effective user không có exporter role thì Deny", () => {
  assert.equal(decide({
    membership: { ...membership, roles: ["viewer"] }
  }).effect, "Deny");
  assert.equal(decide({
    membership: { ...membership, status: "suspended" }
  }).effect, "Deny");
  assert.equal(decide({ membership: null }).effect, "Deny");
});

test("không thể dùng membership của một user khác", () => {
  assert.equal(decide({
    membership: { ...membership, userId: "minh" }
  }).effect, "Deny");
});

test("mất ownership và ACL thì Deny dù token còn hạn", () => {
  assert.equal(decide({
    document: { ...document, ownerId: "hoa", readerIds: [] }
  }).effect, "Deny");
  assert.equal(decide({
    document: {
      ...document, ownerId: "hoa", readerIds: ["lan"]
    }
  }).effect, "Permit");
});

test("classification restricted hoặc document archived thì Deny", () => {
  assert.equal(decide({
    document: { ...document, classification: "restricted" }
  }).effect, "Deny");
  assert.equal(decide({
    document: { ...document, status: "archived" }
  }).effect, "Deny");
});

test("field mới hoặc field ngoài grant không thể xuất", () => {
  assert.equal(decide({
    requestedFields: ["title", "riskNote"]
  }).effect, "Deny");
  assert.equal(decide({
    delegation: { ...delegation, allowedFields: ["title"] },
    requestedFields: ["title", "status"]
  }).effect, "Deny");
});

test("field trùng/không yêu cầu field đều bị từ chối", () => {
  assert.equal(decide({
    requestedFields: ["title", "title"]
  }).effect, "Deny");
  assert.equal(decide({
    requestedFields: []
  }).effect, "Deny");
});

test("explicit Deny, unknown hoặc thiếu audit không Permit", () => {
  assert.equal(decide({
    context: { ...context, explicitDeny: true }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, explicitDeny: null }
  }).effect, "Deny");
  assert.equal(decide({
    context: { ...context, mandatoryAuditReady: false }
  }).effect, "Deny");
});

test("projection không làm lộ riskNote hoặc raw entity", () => {
  const decision = decide({ requestedFields: ["title"] });
  assert.equal(decision.effect, "Permit");
  if (decision.effect !== "Permit") return;
  const view = toAuthorizedExportView(document, decision);
  assert.deepEqual(view, {
    id: "D-A1",
    fields: { title: "Kế hoạch" }
  });
  const body = JSON.stringify(view);
  assert.equal(body.includes("Confidential audit finding"), false);
  assert.equal(body.includes("riskNote"), false);
  assert.equal(body.includes("status"), false);
});
~~~

### Test logic chưa chứng minh identity thật

Trong unit test, `VerifiedDelegation` được tạo từ fixture. Điều này **không kiểm JWT signature, mTLS, JWKS, token exchange/STS, middleware header sanitization hoặc database transaction**. Cần integration tests sử dụng token/credential thật của test issuer và call graph thực.

## 35. Integration tests: xuyên Gateway, RPC, queue và storage

**Không chỉ test controller hoặc policy thuần.** Downstream authorization thường hỏng do sự khác biệt giữa transport, identity propagation, deployment, cache, worker hoặc database.

### Ma trận test âm

| Test | Hành vi phải bị ngăn | Bằng chứng cần thu |
| --- | --- | --- |
| Client bỏ qua UI, gọi Report API trực tiếp | User thiếu export không tạo job | Không có job/export/file |
| Gateway giả header `X-User-Id: admin` | Header không nâng quyền | Subject từ verified token |
| Kết nối nội bộ thiếu mTLS/workload token | Caller không được authenticate | Không gọi domain method |
| Service lạ dùng token của report-service | Caller binding sai | Không có payload |
| JWT đúng chữ ký nhưng sai `aud` | Token confusion | Deny trước object read |
| Token `aud=document-api` nhưng scope khác | Action không đúng | Không fallback action |
| Token source `reports.export` forward thẳng | Không coi là token Document API | Deny hoặc exchange hợp lệ |
| Delegated token dành D-A1 yêu cầu D-B9 | Cross-resource | Không có DB row, DTO |
| Delegated token T-A yêu cầu T-B | Cross-tenant | Không truy xuất T-B |
| User bị revoke exporter role | Stale user authority | Không xuất payload |
| Service grant bị thu hồi | Stale workload authority | Deny |
| Delegation hết hạn/đã revoke | Stale delegation | Không dùng token cũ |
| Object owner/ACL đổi | BOLA | Không tiếp tục theo policy hiện hành |
| Field `riskNote` được yêu cầu | Field-level leak | Không có field trong response/trace |
| Service DB trả raw entity | Excessive data exposure | Kiểm serialized bytes |
| Worker dùng `authorized=true` từ job body | Forged queue metadata | Không tạo export |
| Worker chạy sau role revoke | Stale job permission | Không leak theo policy |
| Download link dùng sau revoke | Stale download | Deny hoặc chiến lược TTL đã định |
| Kafka event `membership.roleGranted` giả | Unauthorized command | Không tạo role |
| Role approve đúng, approver là creator | SoD | Không approve |
| mTLS đúng nhưng thiếu token delegation | Confused deputy | Deny user-only route |
| Gọi GraphQL/gRPC thay REST | Route bypass | Cùng domain policy |
| PIP timeout/introspection lỗi | Fail open | Không gửi dữ liệu |
| Authorization cache của user khác | Decision confusion | Không dùng Permit sai scope |
| Cache response có restricted field | Data leakage | Không trả bytes trái quyền |
| Commit thành công nhưng response timeout | Retry tạo duplicate side effect | Idempotency/transaction outcome |
| Revoke role giữa check và commit | TOCTOU | Không commit trái policy freshness |
| Query list/count/filter nhiều tenant | Metadata leakage | Count/fields đúng scope |

### Gửi request với credential test

Ví dụ trên **môi trường local/test được phép**:

~~~http
POST /reports/exports HTTP/1.1
Authorization: Bearer <test-user-token>
Content-Type: application/json

{
  "tenantId": "T-A",
  "documentIds": ["D-B9"],
  "fields": ["title", "status", "riskNote"]
}
~~~

Dù request gửi từ browser chính chủ hay công cụ HTTP, Report API phải kiểm user export rights, tenant/resource và field. Nếu request bị lọt qua Report API, Document Service cũng phải **Deny** bằng căn cứ verified delegation và domain policy.

### Assertions ở nhiều tầng

~~~text
External response:
  không có dữ liệu/metadata trái quyền;
  không có HTTP 2xx sai.

Report DB / Queue:
  không tạo job chứa scope trái phép;
  không có event/outbox "Succeeded" giả.

Document DB:
  không đọc/UPDATE row ngoài tenant/object (qua test instrumentation);
  không có side effect khi thiếu Permit.

Storage:
  không tạo file/link chứa field restricted.

Audit:
  actor, calling service, audience, action, tenant,
  grantId, decision, execution outcome đúng.

Cache:
  không reuse Permit/response ngoài actor/service/resource/version.
~~~

**Chỉ quan sát HTTP 403 là chưa đủ** nếu Report Service đã ghi file nhạy cảm hoặc một worker đã gửi email trước khi trả lỗi.

## 36. Fault injection và kiểm thử race có kiểm soát

### Các lỗi nên chủ động mô phỏng

1. STS không phát token khi requested scope vượt grant nguồn.
2. STS timeout; Report Service không tự tạo claim `allow=true`.
3. Document Service không thể lấy JWKS/introspection đáng tin.
4. Workload mTLS identity thay đổi sau mesh rollout.
5. Sidecar header identity bị attacker tự đưa qua một direct port.
6. IAM/PIP member lookup timeout.
7. Audit sink bắt buộc không thể commit.
8. Database update trả 0 row do version conflict.
9. Cache role còn version cũ sau revoke.
10. Queue chạy job sau expiry.
11. Worker mất network giữa việc tạo file và audit.
12. Event publish thành công nhưng transaction business rollback.
13. Request timeout sau khi đã commit nhưng client retry.
14. GraphQL mutation hoặc internal gRPC method không gọi PEP chung.
15. Sender-constrained token được dùng bởi workload không đúng binding.

**Kỳ vọng:** Không có dữ liệu hoặc side effect trái quyền; khi không thể verify policy, request/job fail closed. Hệ thống phải có telemetry để phân biệt Deny thông thường với failure phụ thuộc STS/IAM/PDP.

### Race: revoke ACL giữa Permit và trả response

~~~text
1. Lan có exporter role + owner/ACL D-A1.
2. Document Service load current facts -> PDP Permit.
3. Tạm dừng trước khi SELECT/serialize response.
4. Admin revoke read ACL hoặc đổi classification D-A1.
5. Cho Document Service tiếp tục.
6. Theo consistency model của hệ thống,
   không để payload nhạy cảm thoát ra sau mốc revoke cam kết.
7. Kiểm data snapshot/version, audit, cache và retry.
~~~

Một mutex/transaction trong **một** DB không thể bảo vệ đồng thời mọi thay đổi ở IAM, object storage và các service khác. Nếu không thể đảm bảo tức thời, cần **SLA stale window**, cơ chế fetch-time reauthorization và mô tả residual risk.

### Race: revoke giữa check và commit

~~~text
1. Hà có quyền approve và step-up, document D-A1 đang pending.
2. Approval Service PDP Permit.
3. Dừng call trước Document Service UPDATE.
4. R2 revoke role approver hoặc đổi document status, commit.
5. Tiếp tục UPDATE.
6. Conditional DML/permission version/locking chặn commit trái quyền.
7. Không phát document.approved event nếu UPDATE 0 row.
~~~

**Không dùng sleep ngẫu nhiên để đoán thứ tự request.** Barrier/hook trong test harness giúp tái hiện race có thể kiểm chứng.

### Kiểm đo thời gian thu hồi

~~~text
revokeCommittedAt
lastAllowedCallAt
lastQueuedJobAt
lastDocumentReadAt
lastDownloadAt
cacheInvalidationObservedAt
~~~

Các mốc này giúp xác minh mục tiêu thời gian thu hồi thực tế. Tránh khẳng định “instant revoke” nếu token cache, queue hoặc signed URL không hỗ trợ.

## 37. Bài tập thực hành: Report Service và Document Service

### Đề bài

Ứng dụng nhiều tenant có:

~~~text
Tenant T-A:
  Lan: exporter, owner D-A1, normal, draft
  Minh: viewer, được đọc D-A1 nhưng không export
  Hà: exporter, owner D-A3 (restricted)

Tenant T-B:
  Hoa: exporter, owner D-B9

Services:
  Gateway
  Report Service
  Document Service
  Export Worker
  File Download Service

Grant DG-101:
  issuer=trusted-authorization-service
  caller=report-service
  audience=document-api
  user=Lan
  tenant=T-A
  document=D-A1
  action=document.readForExport
  fields=[title,status]
  expiresIn=5m
~~~

Kiến trúc hiện tại có handler sai:

~~~ts
async function insecureReadDocument(request: any) {
  // Kiểm service tên là report-service nhưng header có thể bị giả.
  if (request.headers["x-caller-service"] === "report-service") {
    // Không giới hạn tenant, owner, fields hoặc action.
    return database.findById(request.params.id);
  }
  throw new Error("Forbidden");
}
~~~

### Câu hỏi phân tích

1. Vì sao `X-Caller-Service` không là authentication đáng tin?
2. Nếu mTLS xác thực `report-service` thật, tại sao handler vẫn có BOLA/cross-tenant?
3. Report Service nhận token `aud=report-api`, có nên forward sang Document Service không?
4. Downstream credential cần ràng buộc ít nhất những thông tin gì?
5. Nếu Lan chỉ có role exporter nhưng không có owner/ACL với document đích, kết quả gì?
6. Vì sao `report.export` và `document.readForExport` không nhất thiết là cùng một scope?
7. Làm sao phân biệt user-delegated call với service-only maintenance job?
8. Nếu Document Service dùng `SELECT *` rồi lọc `riskNote` ở Report Service, ranh giới nào đã bị vi phạm?
9. Nếu user bị revoke sau enqueue, worker nên xử lý thế nào theo current-authority?
10. Nếu worker đã tạo file nhưng user mất quyền trước download, Download Service cần gì?
11. Khi PIP timeout, hệ thống có được dùng cached Permit không TTL không?
12. Một event `document.approved` giả có đủ làm Payment Service phát tiền không?
13. Query SQL nào giúp kiểm tenant, actor export role, object ACL và service grant?
14. Nêu một tình huống TOCTOU mà chỉ có `@PreAuthorize` hoặc Gateway check chưa đủ.
15. Viết ít nhất 12 negative tests và các assertions trên DB, queue, storage, response, audit.

### Gợi ý giải

**1–3.** Header có thể bị giả; mTLS chỉ chứng minh caller là workload, không chứng minh quyền user/resource. Token sai audience không được dùng tại Document API; cần delegated credential/token exchange hoặc service grant đúng policy.

**4–6.** Cần caller binding, effective actor, tenant, action, resource, audience, expiry, provenance, field và revoke strategy. Scope upstream là quyền yêu cầu workflow; downstream operation là capability hạn chế phục vụ workflow đó.

**7–8.** User-delegated có effective user và current role/object policy; service-only có service principal/grant riêng. Downstream phải mask/projection trước khi gửi ra khỏi boundary.

**9–11.** Worker reauthorize hoặc dùng snapshot capability có chính sách rõ, không tự dùng job flag `authorized`. Download cần PEP tại lúc user tải. PDP/PIP lỗi thì không tự Permit, cache phải có freshness.

**12–14.** Consumer phải xác thực producer/approval transaction và domain action. SQL tham khảo mục 27; TOCTOU ở mục 30/36.

**15.** Test cùng các case ở mục 35, trong đó quan trọng nhất là wrong audience, wrong service, wrong resource/tenant, missing user permission, stale grant, field leakage và side effect khi Deny.

### Bài lab: refactor trong môi trường test

Hãy tạo hai operation:

~~~text
POST /reports/exports
  action: report.export
  principal: authenticated user

DocumentService.ReadForExport
  action: document.readForExport
  principal: authenticated workload + verified delegation
~~~

Thực hiện:

1. Định nghĩa policy cho service principal, effective user, resource, tenant, field, TTL và deny.
2. Ánh xạ action ở server thay vì nhận từ body.
3. Viết adapter xác minh workload và downstream credential theo test issuer.
4. Nạp current membership, document và grant từ trusted PIP/DB.
5. Chỉ trả authorized DTO, không serialize raw document.
6. Ghi job qua queue đáng tin và tái kiểm khi worker chạy theo policy.
7. Đặt SQL tenant/resource guard và optimistic version nếu có command ghi.
8. Tạo các tests âm và kiểm tất cả side effects.

**Tiêu chí đạt:** Caller không thể mở rộng quyền chỉ bằng cách truyền ID, tenant, header, role, action, scope, job flag hoặc token không đúng audience; **mọi downstream call cần Permit cụ thể theo subject–action–resource–context**.

## 38. Checklist review Downstream authorization

- [ ] Mỗi service phân biệt **workload identity** và **end-user/effective subject identity**.
- [ ] Không coi private network, service mesh, mTLS hoặc API Gateway là domain authorization hoàn chỉnh.
- [ ] Không tin `X-User-Id`, `X-Role`, `X-Tenant` hoặc `X-Service` tự khai.
- [ ] Workload identity được xác minh; đường direct bypass sidecar/ingress được chặn.
- [ ] Token được verify đúng issuer, signature/introspection, audience, type, expiry và binding.
- [ ] Không dùng ID token hoặc token audience của service A như authority mặc định ở B.
- [ ] Delegation/token exchange/downscoping có grant nguồn hợp lệ và không mở rộng quyền.
- [ ] Caller service, effective actor, originating client và grant provenance được phân biệt.
- [ ] Service-only app permission không tự đồng nghĩa user-delegated permission.
- [ ] Canonical action được chọn tại downstream command/query, không lấy từ client body.
- [ ] Workload chỉ được gọi các action/resource/tenant trong **service grant**.
- [ ] Acting-on-behalf-of phải có authority cho effective actor theo policy hiện hành hoặc snapshot contract rõ.
- [ ] Tenant resource được resolve từ DB/PIP, không chỉ tin tenant header/token.
- [ ] Object owner/ACL/ReBAC và RBAC/ABAC/SoD vẫn được kiểm ở service sở hữu dữ liệu.
- [ ] Field-level projection/allowlist diễn ra **trước khi dữ liệu rời downstream**.
- [ ] Service không trả raw ORM entity, restricted fields, internal audit notes hoặc secret.
- [ ] List/search/count/facet/export filter theo quyền trước khi aggregate/paginate.
- [ ] Bulk/multi-resource authorization được kiểm trên từng item, không một Permit cho cả batch.
- [ ] Mọi transport REST/gRPC/GraphQL/WebSocket/queue đều đi qua domain PEP thích hợp.
- [ ] Cùng một action không có đường vòng qua repository, cron hoặc worker.
- [ ] Token/capability có audience, caller binding, action, resource, tenant, TTL và revocation policy.
- [ ] Không forward bearer token xuyên mọi service mà bỏ audience hoặc scope attenuation.
- [ ] Service account rộng có purpose, tenant/resource grant, audit và boundary rõ.
- [ ] Consumer kiểm producer/event provenance; event giả không tự tạo business privilege.
- [ ] Job queued có actor/service/source grant đáng tin; worker reauthorize theo consistency policy.
- [ ] Download file/export có authorization riêng; signed URL TTL/revoke được cân nhắc.
- [ ] Cache JWT/PIP/PDP/response gắn principal/action/tenant/resource/policy version, có TTL/invalidation.
- [ ] Token, role, owner, classification, policy hoặc service grant bị thu hồi được phản ánh đúng SLA.
- [ ] SQL query tenant scoped; các command ghi có conditional DML/transaction/version.
- [ ] Không dùng ID-only UPDATE/DELETE hoặc báo success khi 0 row affected.
- [ ] SoD, approval, step-up, case và obligations được enforce ở đúng command/commit.
- [ ] Saga/compensation/retry không bỏ qua authentication hoặc tạo quyền mới.
- [ ] Idempotency, transactional outbox và audit phân biệt Permit, commit và delivery outcome.
- [ ] `Deny`, `NotApplicable`, `Indeterminate` và PDP/PIP/STS unavailable đều không thực thi.
- [ ] 401/403/404/409/503 được xử lý theo hợp đồng API mà không lộ metadata ngoài quyền.
- [ ] Trace/log ghi actor thật, workload, action, tenant, resource, grant và outcome; không ghi token/secret.
- [ ] Unit test phủ service/user/tenant/object/field/TTL/deny/obligation.
- [ ] Integration tests dùng token/workload identity thật để kiểm signature/audience/binding.
- [ ] Fault injection kiểm cache/revoke, queue, timeout, worker, file và event provenance.
- [ ] Side-effect assertions kiểm DB, queue, event, storage, response, cache và audit, không chỉ HTTP status.

## 39. Ghi nhớ

**Downstream authorization** bảo đảm rằng **service đang cung cấp dữ liệu hoặc thực thi command tự kiểm đúng quyền của lời gọi**, thay vì chỉ tin service trung gian hoặc Gateway. Khi một request đi qua nhiều microservice, phải bảo toàn **actor thực, workload identity, canonical action, tenant, resource, field, context, grant provenance, thời hạn và revocation semantics**. mTLS, service mesh và token signature xác thực danh tính/kênh; **chúng không tự cấp quyền nghiệp vụ trên mọi object**. Token relay sai audience, header tự khai, service account quá rộng, worker dùng job flag, event giả và cache Permit cũ đều có thể trở thành **confused deputy**, BFLA, BOLA hoặc cross-tenant leakage. Downstream PEP/PDP/PIP cần đánh giá RBAC, ABAC, ownership/ReBAC, SoD và field-level, dùng **data minimization**, **tenant-scoped SQL** và **conditional transaction**; quyền phải được tái kiểm theo mô hình freshness rõ khi worker chạy, khi ghi hoặc khi download. Trong trường hợp dữ kiện chưa xác minh hay service authorization lỗi, hệ thống phải **deny by default / fail closed** và kiểm chứng **không có dữ liệu hoặc side effect nào vượt quyền**.





