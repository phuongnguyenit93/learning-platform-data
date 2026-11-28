# Authorization bypass: Mô hình hóa mối đe dọa vượt qua kiểm soát phân quyền

## 1. Authorization bypass là gì?

Trong chương **Threat modeling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, **authorization bypass** là tình huống một chủ thể thực hiện được hành động trên tài nguyên **mà không đáp ứng quyết định và điều kiện cấp quyền đúng ra phải áp dụng**. Lỗi có thể nằm ở chính sách, cách xác định chủ thể/tài nguyên, cách dịch vụ hỏi PDP, cách PEP chặn hành động, dữ liệu đầu vào, cache, quan hệ giữa các service, hoặc đường thực thi không đi qua lớp kiểm tra quyền.

Mô hình cơ bản:

~~~text
Authorization request:
  subject  = ai hoặc service nào đang hành động
  action   = hành động cụ thể
  resource = đối tượng bị tác động
  context  = tenant, phiên, thời gian, rủi ro, purpose...

Policy Decision Point (PDP):
  PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
  + effective scope + obligations

Policy Enforcement Point (PEP):
  kiểm tra kết quả; chặn hoặc thi hành đúng phạm vi
~~~

**Authentication không phải authorization.** Alice đã đăng nhập thành công chỉ chứng minh danh tính Alice. Nó không tự chứng minh Alice có quyền đọc báo cáo R17, xuất toàn bộ dữ liệu, cấp vai trò Tenant Owner hoặc hành động trong tenant khác.

**Authorization bypass không chỉ có nghĩa PDP trả PERMIT sai.** PDP có thể trả DENY chính xác, nhưng endpoint bỏ qua kết quả rồi vẫn thực hiện truy vấn; hoặc API kiểm tra quyền đúng cho trang chi tiết nhưng đường export/job nền truy cập database bằng service account quá rộng. Threat modeling phải xem **quyết định và tác động thực tế**.

Ví dụ SaaS: Alice có role Analyst trong tenant A và ACL xem báo cáo R17 ở phòng ban D1. Bob cùng role nhưng không có ACL trên R17. Dave thuộc tenant B. Nếu Bob chỉ cần thay reportId để xem R17, hoặc Dave gọi export endpoint với tenantId=A để lấy dữ liệu, đó là authorization bypass.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng threat model tập trung vào **tài sản, actor, trust boundary, entry point, dữ liệu và decision/enforcement path** của hệ thống phân quyền.
2. Phân loại các kịch bản bypass như **BOLA/IDOR, BFLA, cross-tenant access, confused deputy, mass assignment, stale permission, fail-open và TOCTOU**.
3. Mô tả một đường tấn công bằng **điều kiện tiên quyết → điểm vượt ranh giới → tác động → kiểm soát → bằng chứng kiểm thử**.
4. Thiết kế kiểm soát ở server theo RBAC, ABAC, ACL/ownership, tenant, phiên, action, resource và context.
5. Kiểm thử không chỉ decision mà cả **dữ liệu trả về, mutation, job, export, audit và hành vi khi lỗi**.
6. Đưa các mối đe dọa ưu tiên cao vào risk register, regression suite và quy trình review thay đổi.

## 2. Tài sản và bất biến bảo mật cần bảo vệ

Threat model có ích khi xác định **cái gì phải được bảo vệ** trước khi liệt kê đường tấn công.

| Tài sản | Ví dụ | Điều không được phép xảy ra |
| --- | --- | --- |
| **Dữ liệu tenant** | Báo cáo, hóa đơn, hồ sơ khách hàng | Tenant B thấy dữ liệu riêng của tenant A |
| **Tài nguyên cấp đối tượng** | Một document, invoice, ticket | User cùng role nhưng không có ACL vẫn truy cập |
| **Quyền và vai trò** | Role grants, membership, ACL | Caller tự cấp role mạnh hơn quyền được phép |
| **Policy & configuration** | RBAC/ABAC rules, default decision | Rule bị sửa/kích hoạt mà không đủ quyền hoặc approval |
| **Dữ liệu nhạy cảm** | API keys, secret metadata, tài liệu restricted | Lộ field/row ngoài effective scope |
| **Thao tác rủi ro cao** | Export, xóa tenant, thay SSO, reset MFA | Action thực thi khi thiếu step-up/approval |
| **Phiên và quyền tạm thời** | Delegation, impersonation, JIT grant | Quyền hết hạn hoặc đã thu hồi vẫn tiếp tục được dùng |
| **Bằng chứng kiểm toán** | Decision log, admin audit | Hành động đặc quyền thành công nhưng không có audit bắt buộc |

Các **security invariants** nên được viết như những khẳng định có thể kiểm tra:

- **Default deny:** Khi không có rule cấp quyền hợp lệ, không được thực thi hành động được bảo vệ.
- **Object-level authorization:** Có quyền chức năng chưa đủ; phải có quyền trên **đối tượng được chọn** theo chính sách.
- **Tenant isolation:** Tenant trong request do client khai không thể tự tạo quyền trên tenant/tài nguyên khác.
- **Action separation:** Được xem không suy ra được sửa, chia sẻ, xuất hoặc xóa.
- **Data minimization of permit:** PERMIT giới hạn D1/field summary không cho phép trả D2 hoặc field nhạy cảm.
- **Obligation enforcement:** Step-up, phê duyệt và audit bắt buộc phải được thực thi cho **lần thao tác hiện tại**.
- **Fail closed:** PDP/attribute store lỗi không được tự chuyển thành PERMIT.
- **Revocation semantics:** Quyền bị thu hồi phải mất hiệu lực theo mức nhất quán và SLA đã công bố; thao tác nhạy cảm có thể cần kiểm tra ngay trước commit.

Một invariant phải kèm **scope/ngoại lệ có thẩm quyền**. Chẳng hạn platform administrator được cấp quyền xuyên tenant theo policy riêng không đồng nghĩa mọi Tenant Admin được quyền đó.

## 3. Sơ đồ luồng dữ liệu và ranh giới tin cậy

Xét một hệ thống có web/mobile client, gateway, API, PDP, policy store, database và worker:

~~~mermaid
flowchart TD
    C[Browser / mobile / external API client] -->|Untrusted request| G[API gateway]
    G --> A[Authenticated principal resolver]
    A --> PEP[API/service PEP]
    PEP --> PDP[PDP / policy evaluation]
    PDP --> PS[(Policy + roles + ACL + ABAC attributes)]
    PDP -->|Decision + scope + obligations| PEP
    PEP --> R[Authorized repository / query layer]
    R --> DB[(Tenant business data)]
    PEP --> Q[Export / job queue]
    Q --> W[Background worker PEP]
    W --> PDP
    W --> DB
    PEP --> AU[Audit outbox / audit store]
    W --> AU
~~~

Sơ đồ cho thấy **nhiều ranh giới** chứ không phải một chốt đăng nhập duy nhất:

1. **Client → gateway:** Mọi ID, tenantId, ownerId, role và context từ client đều là dữ liệu chưa tin cậy.
2. **Gateway → service:** Principal/claims phải được xác thực, ràng buộc với issuer, audience, thời hạn và trust model; không nhận một header X-Role tự khai làm quyền.
3. **PEP → PDP:** Action/resource/context phải đúng đối tượng đang được xử lý; PDP response cần có schema, source và policy version rõ.
4. **PEP → data layer:** Dù decision là PERMIT, truy vấn vẫn phải lọc tenant, row và field theo effective scope.
5. **API → queue → worker:** Ý định của actor, tenant, quyền ủy nhiệm và thời gian hiệu lực không tự truyền an toàn chỉ vì message chứa JSON.
6. **Runtime → cache:** Cached decision chỉ dùng khi các dependency về role, ACL, policy và context còn hợp lệ.
7. **Service → audit:** Bản ghi phản ánh đúng quyết định và kết quả nghiệp vụ, không lộ dữ liệu ngoài quyền hoặc chứa secret.

### Cách xác định điểm vượt ranh giới

Với mỗi mũi tên trong sơ đồ, đặt ba câu hỏi: **ai có thể kiểm soát input**, **thành phần nhận có tự xác minh lại hay không**, và **hành động được phép lan rộng tới đâu**. Ví dụ: worker có quyền đọc database toàn tenant, nhưng lệnh tạo export đến từ người dùng chỉ được xem D1. Nếu worker không giữ và thực thi scope của người dùng, ranh giới quyền đã bị vượt qua.

## 4. Quy trình threat modeling authorization bypass

Một phiên threat modeling không cần bắt đầu bằng pentest. Nó cần **diễn giải kiến trúc và biến giả định thành điều kiện kiểm chứng**.

~~~mermaid
flowchart TD
    A[Chọn nghiệp vụ / tài sản cần bảo vệ] --> B[Liệt kê actors, actions, resources, context]
    B --> C[Vẽ data flow và trust boundaries]
    C --> D[Xác định security invariants]
    D --> E[Sinh abuse cases / attack paths]
    E --> F[Đánh giá impact, likelihood, exposure]
    F --> G[Chọn preventive + detective controls]
    G --> H[Viết tests + audit/monitoring evidence]
    H --> I[Reassess sau thay đổi code, policy, dataflow]
~~~

Các bước thực hành:

**Bước 1 — Chọn phạm vi.** Ví dụ “xuất báo cáo tài chính”, không vội mô hình hóa mọi endpoint của sản phẩm trong một buổi. Xác định tài sản, người sử dụng hợp lệ và hậu quả nếu bị lạm dụng.

**Bước 2 — Liệt kê chức năng.** Hành động report:view, report:export, export:download, job:cancel, policy:update; loại tài nguyên report, export job, file, audit log.

**Bước 3 — Liệt kê actor.** Người dùng thường, Tenant Admin, Platform Admin, nhân viên hỗ trợ, người impersonate, service account, worker, external integration và kẻ có credential bị đánh cắp.

**Bước 4 — Vẽ đường đi.** API HTTP, GraphQL, CLI, direct download, webhook, background job, database connection, cache, message queue.

**Bước 5 — Viết invariant.** “Người dùng tenant B không thể truy cập dữ liệu tenant A trừ khi có scoped platform grant”; “PERMIT export D1 không được sinh file D2”.

**Bước 6 — Đề xuất đường bypass.** Một entry point thiếu check, một cache key thiếu tenant, một worker sử dụng quyền workload thay quyền actor, một request sửa target ID sau approval.

**Bước 7 — Chọn biện pháp.** Enforcement server-side, quyền theo đối tượng, policy versioning, fail closed, re-authorization, transaction consistency, audit và rate limiting phù hợp.

**Bước 8 — Viết bằng chứng.** Test ở API/repository, kiểm tra data/side effects và audit; xác định ai chịu trách nhiệm, khi nào review lại.

### STRIDE và attack trees

STRIDE có thể hỗ trợ đặt câu hỏi nhưng không thay thế phân tích theo subject/action/resource:

| Góc nhìn STRIDE | Biểu hiện liên quan authorization |
| --- | --- |
| **Spoofing** | Giả mạo principal, tenant hoặc workload identity |
| **Tampering** | Đổi ownerId, action, resourceId hoặc scope trong job payload |
| **Repudiation** | Hành động đặc quyền không có audit/không phân biệt actor thật |
| **Information disclosure** | Xem object/field của người khác hoặc tenant khác |
| **Denial of service** | Policy sai khóa toàn tenant, PDP evaluation quá tải |
| **Elevation of privilege** | Cấp role, bypass action permission, lạm dụng confused deputy |

Một cây tấn công có thể mô tả “Đọc báo cáo ngoài quyền” với nhiều nhánh:

~~~text
Mục tiêu: Nhận dữ liệu báo cáo không được phép
  OR
  - Gọi object endpoint với ID của người khác (BOLA)
  - Gọi endpoint export không có PEP (BFLA)
  - Đổi tenantId và lấy cache entry từ tenant khác
  - Lấy file từ signed URL không giới hạn đúng scope/hạn
  - Nhờ worker có quyền rộng chạy export mà không recheck
  - Lợi dụng fail-open khi PDP/attribute store timeout
~~~

Attack tree là công cụ khám phá **giả định bị phá vỡ**. Khi viết test, nên sử dụng **fixture/lab được kiểm soát**, không nhắm tới dữ liệu hoặc tài khoản của người khác ngoài phạm vi được phép.

## 5. Phân loại các đường bypass thường gặp

| Nhóm bypass | Điều kiện gây lỗi | Biểu hiện cần tìm |
| --- | --- | --- |
| **BOLA / IDOR** | Thiếu quyền trên object | Đổi resource ID để đọc/sửa đối tượng khác |
| **BFLA** | Thiếu kiểm tra action ở endpoint | User Viewer gọi API admin hoặc export |
| **Cross-tenant authorization** | Tenant scope thiếu/sai | Tenant A có thể đọc dữ liệu B |
| **Function/role escalation** | Quyền coarse-grained quá rộng | user:edit bị dùng để grant Admin |
| **Mass assignment** | Cho client sửa field bảo mật | Update ownerId, tenantId, roles hoặc approvalStatus |
| **Parameter/context confusion** | Tin thuộc tính do client cung cấp | Self-declare MFA, riskTier=low, scope=all |
| **Policy logic bypass** | Rule conflict, priority/combining lỗi | PERMIT rộng ghi đè DENY bắt buộc |
| **Fail-open** | Lỗi/NOT_APPLICABLE được coi là Permit | PDP timeout vẫn cho thay đổi |
| **Cache/session stale** | Quyền hoặc policy đã thu hồi, cache còn Permit | Revoke xong vẫn truy cập |
| **TOCTOU** | Quyền thay đổi giữa check và use | Permit trước, commit sau revoke |
| **Confused deputy** | Service quyền rộng làm thay user chưa có quyền | Worker xuất cả dữ liệu tenant |
| **Alternate path bypass** | Chỉ một entry point có PEP | GraphQL/search/CLI/job bỏ qua quyền |
| **Delegation/impersonation confusion** | Nhầm actor, effective subject, phạm vi ủy quyền | Support thực hiện action ngoài delegation |
| **Obligation bypass** | Kiểm tra Permit nhưng bỏ step-up/approval | Xuất dữ liệu nhạy cảm dù chưa xác thực mạnh |

Không nhất thiết mọi dấu hiệu đều là một lỗ hổng đã khai thác. Threat model ghi **giả thuyết cần xác minh**, sau đó thiết kế kiểm thử để kết luận.

## 6. Horizontal bypass: BOLA, IDOR và quyền theo đối tượng

**Horizontal authorization bypass** là truy cập dữ liệu hoặc khả năng của một đối tượng khác **cùng mức đặc quyền chung**. Hai người có thể đều thuộc role Analyst nhưng mỗi người chỉ được phép xem một tập báo cáo riêng.

Giả sử:

~~~text
Alice: role=Analyst, tenant=A, ACL report:R17/read
Bob:   role=Analyst, tenant=A, không có ACL trên R17
API:   GET /reports/R17
~~~

Một đoạn code dễ lỗi:

~~~typescript
// Không an toàn: chỉ kiểm tra quyền chức năng,
// chưa kiểm tra quyền của actor trên report được chỉ định.
async function getReportUnsafe(actor: Principal, reportId: string) {
  if (!actor.roles.includes("Analyst")) throw forbidden();
  return reportRepository.findById(reportId);
}
~~~

Quy tắc an toàn phải kiểm tra cả **action permission** và **object scope**:

~~~typescript
async function getReportSafely(
  actor: Principal,
  reportId: string
) {
  const report = await reportRepository.findVisibleCandidate({
    tenantId: actor.activeTenantId,
    reportId
  });
  if (!report) throw notFoundOrForbidden();

  const decision = await authorization.evaluate({
    subject: actor,
    action: "report:read",
    resource: report,
    context: trustedRequestContext()
  });
  if (decision.kind !== "PERMIT") throw notFoundOrForbidden();

  await enforceObligationsForCurrentRequest(actor, decision);
  return reportRepository.readWithinAuthorizedScope({
    tenantId: actor.activeTenantId,
    reportId: report.id,
    rowScope: decision.rowScope,
    fieldScope: decision.fieldScope
  });
}
~~~

Hàm trong ví dụ chỉ là **pseudocode hợp đồng**. Việc load candidate theo tenant tránh đọc bừa object ngoài tenant, nhưng kiểm tra visibility/ACL phụ thuộc mô hình cụ thể. Nếu report có thể được chia sẻ hợp lệ xuyên tenant, phải có quyền đặc biệt và policy cụ thể thay vì bỏ toàn bộ giới hạn.

**Test quan trọng:** Bob và Alice cùng role, chỉ Alice có ACL R17. Bob không được nhận nội dung R17 dù biết ID, và response search/list/count/export cũng không lộ R17 ngoài phạm vi.

### Không chỉ GET

Mối đe dọa còn ở **PATCH, DELETE, share, invite, duplicate, move, restore, download attachment**. Một endpoint có thể check GET đúng nhưng cho PATCH theo ID mà không kiểm tra quyền trên tài nguyên. Mọi action riêng cần oracle riêng.

### BOLA trong nested resource

Ví dụ POST /reports/R17/attachments/A55/download. Nếu chỉ xác minh quyền trên R17 nhưng không xác minh A55 thật sự thuộc R17 và cùng tenant, caller có thể đổi attachment ID sang object khác. **Kiểm tra quan hệ cha–con và ownership** là một phần của authorization, không phải chỉ kiểm tra một ID có tồn tại.

## 7. Vertical bypass: BFLA và leo thang quyền chức năng

**Broken Function Level Authorization (BFLA)** xảy ra khi một action hoặc endpoint lẽ ra chỉ có người được cấp quyền mới được gọi nhưng backend không enforce đúng.

Ví dụ:

~~~text
GET  /users/U9       -> user:read
PATCH /users/U9      -> user:update
POST /users/U9/roles -> user:grant-role
POST /policy/publish -> policy:publish
~~~

Một lỗi phổ biến là áp dụng chung guard **isAdmin** hoặc **user:edit** cho cả đọc/sửa/cấp role. Nhưng Tenant Admin có thể chỉ được cấp Viewer và Analyst, không được tự cấp Tenant Owner hoặc Global Admin.

| Tình huống | Kiểm tra đúng |
| --- | --- |
| Viewer gọi endpoint xuất báo cáo | Action report:export cần permission riêng |
| Editor gọi endpoint cấp role | user:grant-role, role đích, tenant và SoD |
| Tenant Admin sửa global policy | policy:update scope global, không chỉ role Admin |
| User có quyền reset MFA cho user khác | user:reset-mfa với resource/action và nghĩa vụ bảo vệ |
| User có quyền sửa profile của mình | Không suy ra được sửa profile/role của người khác |

### Mass assignment là đường leo thang gián tiếp

Một endpoint PATCH /users/me nhận body nguyên vẹn và tự map sang database row có thể vô tình cho caller đổi **role**, **tenantId**, **isAdmin**, **ownerId**, **approvalStatus**. Giải pháp là **allowlist các field được sửa** theo action và policy, không gộp “update object” thành quyền sửa mọi field.

### Ẩn UI không phải chặn quyền

Không hiển thị menu Admin cho Viewer chỉ là cải thiện trải nghiệm. **PEP phải nằm ở phía server**. Regression test cần gọi trực tiếp route bằng identity của Viewer và xác minh không có mutation, job hoặc dữ liệu được tạo; không chỉ nhìn nút có ẩn hay không.

## 8. Cross-tenant authorization bypass

Trong SaaS nhiều tenant, ranh giới tenant là một trong những tài sản quan trọng nhất. Tenant có thể bị xác định sai từ:

- Query/body/header do client tự khai.
- ID tài nguyên không có namespace.
- Database query thiếu tenant predicate.
- Shared cache thiếu tenant trong key.
- RLS context còn sót khi connection pool tái sử dụng.
- Worker sử dụng service identity toàn hệ thống và không giữ initiating tenant.
- Search/index chứa bản ghi tenant khác nhưng API chỉ lọc sau khi tính count/facet.

Một yêu cầu:

~~~text
authenticated subject: dave (TenantAdmin, tenant B)
request: GET /reports/R17?tenantId=A
resource: R17 thuộc tenant A
desired effect: trả báo cáo R17
correct policy: DENY/not visible trừ khi có scoped cross-tenant grant
~~~

**Không thể chấp nhận tenant=A chỉ vì nó nằm trên request.** Backend phải kiểm tra tập tenant được phép của principal, xác minh resource owner/tenant từ nguồn tin cậy và áp scope vào mọi truy vấn.

~~~sql
SELECT id, title, classification
FROM reports
WHERE tenant_id = $1
  AND id = $2;
~~~

Với truy vấn này, tham số tenant phải đến từ **authorization context đã xác minh**, không phải chuỗi query. Với tài nguyên chia sẻ hoặc platform policy, phải có logic cho phép phạm vi tương ứng, không loại bỏ tenant check mà không thay bằng kiểm soát tương đương.

### Vì sao list/search/count cũng cần threat modeling?

Ngay cả khi GET detail trả 404, endpoint search có thể để lộ **tổng số** tài liệu, facet department, title gợi ý hoặc autocomplete ngoài tenant. Test cần kiểm chứng **tập kết quả, totalCount, pagination, export và metadata**, không chỉ status của detail.

### Tenant administrator không tự có quyền platform

Tên role Admin không cho phép hệ thống suy ra quyền toàn cục. Nếu có **Platform Support** hoặc **Global Security Admin** được phép truy cập xuyên tenant, đó phải là action/resource/scope riêng, thường cần audit, step-up hoặc delegation hợp lệ theo chính sách.

## 9. ABAC và ngữ cảnh bị thao túng

**ABAC (Attribute-Based Access Control)** sử dụng thuộc tính của subject, resource và environment. Nếu thuộc tính được lấy từ nơi không đáng tin, kẻ tấn công có thể làm policy đánh giá sai.

Các thuộc tính quan trọng:

| Thuộc tính | Rủi ro | Kiểm soát |
| --- | --- | --- |
| subject.department | Client tự khai mình thuộc Finance | Lấy từ identity/attribute authority |
| resource.classification | Client gửi classification=public | Tải từ resource store đáng tin |
| context.assuranceLevel | Client tự gửi mfaPassed=true | Kiểm tra step-up proof từ session/challenge service |
| context.riskTier | Client gửi riskTier=low | Dùng risk assessment của server |
| context.currentTime | Client tự gửi thời gian trước giờ cấm | Dùng clock/timestamp được hệ thống tin |
| resource.ownerId | Mass assignment thành user đang gọi | Cấm sửa owner ngoài action cho phép |
| delegation.grantExpiry | Tự tăng TTL trong payload | Kiểm chứng grant với authority và hạn thực |
| subject.activeTenant | Thay tenantId mà không có membership | Xác minh quyền membership/tenant switch |

### Ba trạng thái cần phân biệt

Giá trị thuộc tính có thể **đúng**, **sai** hoặc **không xác định (UNKNOWN)**. Khi authorization store timeout khiến không biết role của Alice, không được coi đó là “Alice không bị cấm” rồi PERMIT. Nếu rule cấm restricted export dựa trên classification nhưng classification không tải được, chính sách phải **fail closed/INDETERMINATE** thay vì giả định public.

### Quyền theo thời gian và phiên

Một PERMIT lúc 17:59 có thể hết hiệu lực lúc 18:00; một step-up proof có thể chỉ dùng cho đúng operationId hoặc hết hạn sau một thời gian ngắn. Cần xác định **thời điểm nào kiểm tra**, **có kiểm tra lại trước action rủi ro cao không** và **PDP decision cache có còn hợp lệ không**. Đây là ranh giới giữa chính sách đúng tại thời điểm đánh giá và việc dùng sai ở thời điểm thực thi.

## 10. Policy logic, combining algorithm và fail-open bypass

Ngay cả khi mọi endpoint có gọi PDP, policy sai vẫn tạo authorization bypass.

### Các nguồn sai sót thường gặp

1. **Default permit:** Không rule nào match nhưng evaluator trả PERMIT.
2. **Conflicting rules:** PERMIT tổng quát được chọn trước DENY cụ thể.
3. **Priority confusion:** Thay priority số làm rule chặn bị Permit khác che.
4. **Missing dependency:** Role được kiểm tra nhưng bỏ resource ACL hoặc tenant.
5. **NOT_APPLICABLE treated as PERMIT:** “Không có rule cấm” bị hiểu thành quyền.
6. **INDETERMINATE treated as PERMIT:** PDP timeout hoặc attribute lỗi bị cho đi tiếp.
7. **Obligation omitted:** PDP trả PERMIT có step-up/audit nhưng PEP bỏ nghĩa vụ.
8. **Policy version mismatch:** PEP dùng rule cũ trong lúc policy mới đã thu hồi quyền.

Ví dụ:

~~~text
R1: priority 900, PERMIT report:export nếu role FinanceExporter
R2: priority 800, DENY report:export nếu classification=restricted
~~~

Nếu thuật toán **priority-first** cho R1 thắng R2, report restricted có thể bị export. Nếu R2 là **mandatory deny**, cần guardrail riêng hoặc combining algorithm ngăn bị ghi đè; chỉ đặt priority “khá cao” không tạo bảo đảm tuyệt đối.

### Không giả định mọi lỗi PDP đều là DENY do policy

PDP có thể trả:

| Decision | PEP nên hiểu |
| --- | --- |
| PERMIT | Có quyền trong scope và nghĩa vụ đã xác định, tiếp tục enforce |
| DENY | Chính sách từ chối; không thực thi |
| NOT_APPLICABLE | Không có rule áp dụng; default deny |
| INDETERMINATE | Không đánh giá đáng tin; fail closed |

Với **INDETERMINATE**, client có thể nhận lỗi hệ thống theo API contract (ví dụ 503) nhưng tuyệt đối không được nhận nội dung được bảo vệ. Không được thiết kế catch branch “authorization service lỗi ⇒ tiếp tục để giữ availability” cho action cần kiểm tra.

### Kiểm thử policy như ngôn ngữ có semantics

Không chỉ test một rule PERMIT. Cần test **deny-overrides, first-applicable, priority tie, UNKNOWN predicate, effective data scope, obligations** và những rule nền tảng không thể bị tenant-local Permit ghi đè.

## 11. Alternate entry points: Bypass qua API, GraphQL, CLI và batch

Threat model chỉ theo giao diện người dùng có thể bỏ sót những đường thực thi dùng chung service nhưng bỏ qua PEP.

Ví dụ feature báo cáo có:

~~~text
GET /reports/R17               -- detail
GET /reports?filter=...         -- list/search
POST /reports/R17/exports       -- tạo export job
GET /files/{exportFileId}       -- tải kết quả export
GraphQL report(id: "R17")       -- resolver
CLI report-export --id R17      -- vận hành nội bộ
Job GenerateMonthlyReports      -- xử lý theo lịch
~~~

Nếu chỉ GET detail có authorize(), trong khi GraphQL resolver sử dụng repository.findById() trực tiếp, người dùng vẫn có thể đọc qua GraphQL. Nếu export worker gọi database bằng quyền service account rộng mà không giữ data scope, một lệnh hợp lệ để export D1 có thể trả cả D2.

| Đường truy cập | Bypass thường gặp | Kiểm soát cần có |
| --- | --- | --- |
| REST detail | Thiếu object ACL | PEP với action/resource cụ thể |
| Search/list | Chỉ lọc sau pagination/count | Query tenant + data scope trước khi tổng hợp |
| GraphQL | Nested resolver không kiểm tra field/relationship | Authorization tại resolver/service và data layer |
| Bulk update | Chỉ kiểm tra ID đầu tiên | All-or-nothing hoặc per-item check theo contract |
| File download | Signed URL không gắn đúng file/tenant/hạn | Quyền cấp URL và kiểm soát file token |
| CLI/admin tool | Tin rằng người dùng có quyền terminal | Xác thực service/user và action authority |
| Scheduled job | Tin quyền của actor lúc lập lịch mãi mãi | Reauthorization theo policy tại thực thi |
| Internal API | Tin header userId do caller tự khai | Workload identity và verified delegated context |
| Webhook integration | Cho đối tác gọi một action ngoài subscription/grant | Signature/identity + authorization tại target |

**Đặc điểm của alternate-path bypass:** kiểm tra quyền có thể tồn tại nhưng **không bao phủ mọi đường đến side effect**. Threat model cần inventory các entry point và vẽ đường đến cùng repository/file/queue, không chỉ xem URL của tính năng chính.

### Những câu hỏi để khám phá đường quên PEP

- Có endpoint nào gọi repository trực tiếp mà không đi qua domain service có kiểm tra quyền không?
- Có tìm kiếm nào trả count, facet, suggestion trước khi lọc quyền?
- Có GraphQL nested field nào có thể lộ relationship của user khác không?
- Có batch/CLI/job chạy với database role toàn quyền nhưng thiếu initiating actor?
- Có file object key hoặc signed URL được dùng lại cho tenant khác?
- Có đường import/backfill/migration thay trạng thái quyền nhưng không qua audit/invariant?

## 12. Confused deputy: Dịch vụ quyền rộng làm thay người không đủ quyền

**Confused deputy** xảy ra khi một dịch vụ có quyền kỹ thuật rộng bị chủ thể quyền hẹp lợi dụng để làm hành động vượt phạm vi mà chủ thể đó được phép.

Ví dụ:

~~~text
Alice: chỉ được xem báo cáo D1 của tenant A
Export API: được gửi job tới queue
ReportWorker: có database credential đọc mọi báo cáo tenant A
Job payload: { reportId: "R17", tenantId: "A", format: "csv" }
~~~

Nếu worker tin rằng “job do service nội bộ gửi nên hợp lệ”, nó có thể xuất D1+D2. Quyền kỹ thuật của worker là **khả năng hạ tầng**, không phải quyền nghiệp vụ của Alice.

### Trust boundary trong thông điệp

~~~mermaid
sequenceDiagram
    participant U as Alice
    participant API as Export API / PEP
    participant Q as Job queue
    participant W as Export worker / PEP
    participant PDP as Authorization authority
    participant DB as Reporting database

    U->>API: Request export R17
    API->>PDP: Check Alice, action, tenant, scope
    PDP-->>API: PERMIT D1 + obligations
    API->>Q: Job with verified actor/tenant/scope reference
    Q->>W: Deliver job
    W->>W: Verify workload + job provenance
    W->>PDP: Revalidate rights if policy requires
    PDP-->>W: Authorized current scope
    W->>DB: Query only authorized tenant/rows/fields
    DB-->>W: Scoped output
~~~

Biện pháp:

1. Job phải liên kết **initiating actor**, resource, action, tenant, operationId và quyền/approval được cấp cho đúng nghiệp vụ.
2. Worker phải xác minh nguồn job (không tin một JSON message tùy ý), tránh người dùng tự enqueue nội dung đặc quyền.
3. Theo chính sách, kiểm tra lại quyền lúc thực thi hoặc dùng **năng lực ủy quyền có scope/thời hạn/đối tượng cụ thể** được ký hay bảo vệ tương đương.
4. Không mở rộng scope chỉ vì worker có database privilege rộng; áp dụng tenant/row/field filters ngay tại query.
5. Sau revoke, cancellation, expiry hoặc job retry phải xử lý theo revocation policy và idempotency.

**Không nên coi service-to-service authentication là authorization nghiệp vụ.** Một mTLS identity hợp lệ chứng minh service gọi, không tự chứng minh Alice có quyền xuất R17 hay người dùng này đã hoàn thành step-up.

## 13. Principal confusion: Proxy, token, impersonation và delegation

Nhiều bypass khởi đầu từ câu hỏi **“Ai đang thực sự hành động?”**.

### Đường danh tính

~~~text
client -> gateway -> API -> backend service -> worker -> database
          │           │                │
       identity     effective      service / run-as
       verified     subject        identity
~~~

Một gateway có thể xác thực JWT và chuyển claims qua header. Nếu backend cũng chấp nhận header tự gửi từ Internet như X-User-Id hoặc X-Role, caller có thể **giả principal**. Nếu service B tin mọi service account là “system Admin”, một service ít quyền có thể gọi B để thực hiện hành động ngoài phạm vi.

### Actor, effective subject và target

Trong luồng hỗ trợ khách hàng:

~~~text
actorId            = support-agent-7
effectiveSubjectId = customer-user-12
resourceId         = report-R17
tenantId           = tenant-a
delegationId       = delegation-41
~~~

Không được gán cả actor và effective subject bằng customer-user-12 rồi bỏ dấu vết support. Đồng thời, **delegationId chỉ là tham chiếu**: server phải xác minh quan hệ ủy quyền còn hiệu lực, action và resource nằm trong scope, thời hạn chưa hết và người support có quyền bắt đầu impersonation.

### Các câu hỏi kiểm tra

- Backend có phân biệt **user token**, **service token**, **delegated token** và token dành cho client khác không?
- Audience, issuer, tenant binding và hạn token có được kiểm chứng đúng không?
- Có chặn **token dùng sai mục đích** (dành cho một service nhưng dùng ở service khác) không?
- Có phép chuyển từ danh tính technical service sang business actor chỉ bằng header chưa xác thực không?
- Job chạy lại sau khi delegation hết hạn có còn quyền không?
- Một support agent có được tự impersonate tài khoản platform admin không?

**Cách phòng:** identity propagation có nguồn đáng tin, least-privilege service credentials, authority của delegation riêng, kiểm tra subject/action/resource/context tại mỗi trust boundary và audit actor thật.

## 14. Cache, session và stale authorization

Một quyết định chính xác lúc T0 có thể sai lúc T1 nếu role, ACL, tenant membership, policy hoặc ngữ cảnh đã thay đổi.

Ví dụ:

~~~text
T0: Alice có report:read R17 -> PDP PERMIT, cache TTL=5 phút.
T1: Admin thu hồi ACL của Alice.
T2: API sử dụng Permit cũ từ cache, vẫn trả R17.
~~~

Đây là **stale authorization bypass** nếu chính sách yêu cầu revoke có hiệu lực sớm hơn thời điểm cache hết hạn.

### Cache key sai

| Key thiếu | Hậu quả |
| --- | --- |
| subjectId | Bob dùng Permit của Alice |
| activeTenantId | Permit tenant A được dùng ở B |
| action | report:view trở thành report:export |
| resource type/ID | Report R17 nhầm với Invoice R17 |
| ACL/relationship version | Dùng quyền object đã thu hồi |
| policy version/epoch | Policy mới DENY nhưng cache vẫn PERMIT |
| relevant ABAC context | Dùng Permit từ thiết bị/giờ/mức rủi ro khác |
| delegation/step-up validity | Sử dụng grant/proof đã hết hạn |

Các kỹ thuật phù hợp tùy SLA:

- Cache key có **subject, action, resource, tenant, context và dependency versions** đầy đủ.
- TTL không vượt hạn grant, policy, session assurance hoặc mốc đổi ngữ cảnh đã biết.
- Khi role/ACL/policy thay đổi, phát invalidation event và/hoặc dùng versioned key.
- Nếu cần freshness mạnh, đọc revision hiện hành từ authority đáng tin trước khi chấp nhận cached Permit.
- Không mặc định **stale-while-revalidate** cho các action nhạy cảm.
- Khi không xác minh được freshness bắt buộc, **fail closed** thay vì dùng Permit cũ.

**TTL không chứng minh revoke tức thời.** Hệ thống multi-region/replica eventual-consistent có thể có cửa sổ lag; cần mô tả revocation SLA thực tế và kiểm thử. Với hành động rủi ro cao, phải tái đánh giá quyền trong ranh giới nhất quán với việc commit.

### Session và quyền thực tế

JWT có claim role=Admin từ thời điểm phát hành không có nghĩa role chưa bị thu hồi. Một token hợp lệ về chữ ký và hạn vẫn có thể chứa **entitlements đã lỗi thời**. Chính sách phải xác định rõ token claim nào có thể tin trong bao lâu, khi nào cần lookup/revision hoặc revoked-session check và mức rủi ro được chấp nhận.

## 15. TOCTOU: Quyền thay đổi giữa lúc kiểm tra và lúc thực thi

**Time-of-check to time-of-use (TOCTOU)** trong authorization:

1. Alice có quyền **user:grant-role**, API kiểm tra PERMIT.
2. Alice bị thu hồi quyền Admin bởi một quản trị viên khác.
3. Request đầu tiên tiếp tục và commit việc cấp Tenant Owner cho Bob.

Nếu hệ thống yêu cầu **không cho hành động đặc quyền commit sau khi quyền actor bị revoke**, việc gọi PDP lúc đầu request chưa đủ.

~~~mermaid
sequenceDiagram
    participant A as Alice request
    participant PDP as PDP
    participant R as Revoker
    participant DB as Authorization + business DB

    A->>PDP: Check user:grant-role
    PDP-->>A: PERMIT at revision 14
    R->>DB: Revoke Alice Admin, revision 15
    DB-->>R: Commit revoke
    A->>DB: Attempt role grant
    DB-->>A: Must reject if revision 14 is stale
~~~

### Cách kiểm soát

- Dùng **optimistic version/CAS** hoặc khóa phù hợp khi quyền của actor, target và policy phụ thuộc nằm trong ranh giới transaction.
- Kiểm tra lại approval, step-up, tenant và resource version **ngay trước commit** theo consistency được yêu cầu.
- Approval phải gắn với **operation, target, action, payload và phiên bản**. Nếu payload từ cấp Viewer đổi thành GlobalOwner sau khi duyệt, phải đánh giá lại.
- Lệnh retry sau network timeout phải có idempotency key ràng buộc nội dung; không thực thi hai lần.
- Với hệ thống phân tán, xác định chính xác nơi cung cấp **linearizable/serializable guarantees** hoặc một protocol tương đương. Chỉ đọc phiên bản từ replica có lag không đủ.

### Pseudocode kiểm tra trong transaction

~~~typescript
type GrantRoleCommand = {
  actorId: string;
  actorTenantId: string;
  targetId: string;
  targetRole: string;
  expectedTargetVersion: number;
  operationId: string;
};

async function grantRoleWithRecheck(command: GrantRoleCommand) {
  return database.transaction(async tx => {
    const actor = await tx.principals.loadForAuthorization(
      command.actorId, command.actorTenantId
    );
    const target = await tx.users.findForUpdate(
      command.targetId, command.actorTenantId
    );
    if (!actor || !target) throw forbiddenOrNotFound();
    if (target.version !== command.expectedTargetVersion) {
      throw resourceConflict();
    }

    // Mô hình transaction phải bảo đảm grants/policy dùng để
    // đánh giá không bị thay đổi ngoài kiểm soát trước commit.
    const decision = await authz.evaluateInConsistentContext({
      subject: actor,
      action: "user:grant-role",
      resource: target,
      context: { requestedRole: command.targetRole },
      transaction: tx
    });
    if (decision.kind !== "PERMIT") throw forbidden();

    await obligations.assertBoundAndSatisfied({
      actor, target, operationId: command.operationId,
      role: command.targetRole,
      decision, transaction: tx
    });

    const updated = await tx.users.grantRoleVersionChecked({
      tenantId: actor.tenantId,
      targetId: target.id,
      role: command.targetRole,
      expectedVersion: target.version
    });
    await tx.auditOutbox.insertUnique({
      eventType: "ADMIN_ACTION_COMMITTED",
      operationId: command.operationId,
      actorId: actor.id,
      resourceId: target.id,
      action: "user:grant-role",
      result: "COMMITTED",
      resourceVersionAfter: updated.version
    });
    return updated;
  });
}
~~~

Đây là **pseudocode**; bản triển khai phải xử lý version/lock của những policy và relationship liên quan, phân tách tenant, dữ liệu trusted context và những side effect nằm ngoài transaction. **Một transaction cập nhật user chưa tự bảo vệ revoke** nếu authz đọc quyền từ hệ thống khác mà không có cơ chế nhất quán.

## 16. Scope và obligations: PDP đúng nhưng PEP vẫn bị bypass

Nhiều hệ thống chỉ thực thi biểu thức:

~~~typescript
if (decision.kind === "PERMIT") {
  return repository.getAllRows(reportId);
}
~~~

Đoạn code bỏ mất **effectiveScope** hoặc nghĩa vụ của response. Ví dụ policy cho Alice xem dữ liệu phòng ban D1 nhưng repository lấy cả D2.

Một response có thể là:

~~~json
{
  "decision": "PERMIT",
  "policyVersion": "report-v12",
  "scope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "summary", "total"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" },
    { "type": "STEP_UP_REQUIRED", "maxAgeSeconds": 300 }
  ]
}
~~~

**PEP phải**:

1. Xác minh step-up proof **của request hiện tại**, gắn subject/session/action/resource và chưa hết hạn.
2. Gắn row-level predicate vào query; không dùng filter do client tự khai làm quyền.
3. Chỉ serialize những field được phép; kiểm tra nested objects, exports và error payload.
4. Ghi audit tương ứng cho lần thực thi nếu chính sách yêu cầu; cached decision không thay audit thực thi hiện tại.
5. Nếu không thực hiện được nghĩa vụ bắt buộc, **không thực thi action**.

### Quyền export khác quyền view

Được quyền xem trang báo cáo không tự có quyền tạo job export, tải file, chia sẻ link hoặc gửi webhook chứa dữ liệu. Mỗi action có thể có scope/approval/TTL riêng. Một signed URL phải bảo vệ đúng **file, subject hoặc capability, hạn dùng và phạm vi** theo thiết kế; nếu chỉ dựa vào việc một người biết đường dẫn, đó có thể là bypass qua object storage.

### Empty set và partial failure

Khi không thể tính row scope đáng tin, không được mặc định query “tất cả rows”. Khi không thể xác minh một obligation, không được silently drop nghĩa vụ và cho Permit. Có thể trả lỗi an toàn hoặc áp dụng DENY theo hợp đồng.

## 17. Business logic và workflow authorization bypass

Không phải bypass nào cũng là endpoint thiếu guard. Một workflow hợp lệ ở mỗi bước riêng lẻ vẫn có thể bị lợi dụng nếu **trạng thái và thẩm quyền không được ràng buộc xuyên suốt**.

### Ví dụ phê duyệt cấp quyền

~~~text
1. Alice đề xuất cấp role Viewer cho Bob.
2. Carol phê duyệt yêu cầu đó.
3. Alice sửa payload targetRole thành TenantOwner.
4. Backend kiểm tra có approvalId và thực hiện grant.
~~~

Lỗi nằm ở **approval không gắn với nội dung bất biến**. Giải pháp: approval ràng buộc actor/target/tenant/action/payload digest, hạn dùng, policy version và independent approver. Nếu nội dung đổi, approval cũ không còn phù hợp.

### State machine bypass

Một tài nguyên có trạng thái Draft → Submitted → Approved → Published. Caller được quyền sửa Draft nhưng không được sửa Approved. Nếu PATCH API chỉ kiểm tra role Editor mà không kiểm tra **resource.status**, caller vẫn có thể sửa sau duyệt. ABAC state predicate và version CAS là một phần của authorization.

### Tác động thông qua tính năng phụ

Một user không có quyền delete nhưng có quyền archive, restore, merge, duplicate hoặc transfer ownership có thể gây tác động tương đương delete/chiếm quyền nếu mô hình nghiệp vụ không ràng buộc. Threat modeling nên hỏi **“có đường khác đạt cùng hậu quả không?”** thay vì chỉ rà endpoint mang tên nguy hiểm.

### Delegation và break-glass

Một grant tạm thời phải có phạm vi và TTL. Nếu session/cache hoặc worker tiếp tục dùng grant sau hết hạn, đây là bypass. Quyền break-glass nên có audit, lý do công việc, giám sát và cơ chế thu hồi; không dùng tên role “Emergency” như một Permit vô hạn.

## 18. Kiến trúc phòng vệ: Bảo vệ nơi hiệu ứng xảy ra

Kiểm soát phù hợp là **defense in depth**, trong đó quyết định phân quyền được đưa tới nơi có thể truy cập dữ liệu hoặc thay đổi trạng thái.

### Các nguyên tắc

1. **Deny by default:** Tài nguyên/action không có grant hợp lệ thì từ chối.
2. **Complete mediation:** Mọi đường vào cùng hành động đều đi qua enforcement, kể cả API nội bộ, CLI, job, bulk và retry.
3. **Least privilege:** Role, service account và policy quản trị chỉ có quyền tối thiểu cần thiết.
4. **Resource-aware authorization:** Xác minh object tenant, owner, ACL, classification và state từ nguồn đáng tin.
5. **Centralized semantics, local enforcement:** Có thể dùng PDP/policy engine chung nhưng PEP tại mỗi điểm side effect phải xử lý response/scope đúng.
6. **Trusted attributes:** Principal, tenant, context, grant version và resource state không lấy từ client tự khai.
7. **Fail closed:** UNKNOWN, timeout, policy malformed hoặc cache invalid không biến thành PERMIT.
8. **Freshness theo rủi ro:** Revoke/ACL/policy version và TOCTOU được bảo vệ theo SLA đã định.
9. **Guardrails:** Các ranh giới nền tảng như tenant isolation, quyền nâng cao hoặc data classification không bị Permit tenant-local tùy ý ghi đè.
10. **Audit có cấu trúc:** Ghi actor, effective subject, action, resource, tenant, decision, policy version và outcome theo mức nhạy cảm.

### Chuỗi kiểm soát gợi ý

~~~mermaid
flowchart TD
    A[Untrusted request] --> B[Validate + authenticate principal]
    B --> C[Resolve trusted tenant and scoped resource]
    C --> D[Build subject/action/resource/context]
    D --> E[Evaluate current authorization policy]
    E --> F{Permit with valid scope?}
    F -- No --> G[Stop + safe response + audit]
    F -- Yes --> H[Validate step-up / approval obligations]
    H --> I{Obligations satisfied?}
    I -- No --> G
    I -- Yes --> J[Apply object/row/field scope]
    J --> K[Recheck versions at commit if required]
    K --> L{Still authorized?}
    L -- No --> G
    L -- Yes --> M[Execute + durable audit if mandatory]
~~~

**Không nhất thiết mỗi GET phải dùng transaction serializable**. Mức consistency, TTL và recheck được lựa chọn theo tác động và revocation SLA. Nhưng nếu hành động cấp quyền, chuyển tiền hoặc xóa tài nguyên có yêu cầu mạnh, không thể dùng một cached Permit từ đầu request như bảo đảm cuối cùng.

### Kiểm soát ở database và repository

Đưa tenant và scope vào query/row-level security khi phù hợp, thay vì lấy toàn bộ rows rồi lọc trong frontend. Không cho service account thao tác tùy ý theo ID mà không có business auth context. Mỗi mô hình phải tránh SQL injection, tenant context từ connection pool cũ và raw query bỏ qua filters.

### Policy management là một bề mặt tấn công

Người có quyền sửa rule, priority, policy binding hoặc cách kết hợp policy có thể ảnh hưởng rất lớn. Thay đổi cần **policy approval, immutable revision/digest, kiểm thử âm tính và publish gate**. Quyền sửa chính sách bảo vệ policy approval phải được bảo vệ ở tầng quản trị độc lập để tránh tự cấp quyền.

## 19. Risk register: Ghi nhận mối đe dọa có thể hành động

Threat modeling nên tạo **risk register** có chủ sở hữu, tác động, mức ưu tiên, biện pháp và bằng chứng; không kết thúc bằng một danh sách kịch bản chung chung.

Ví dụ minh họa (mức độ định tính phải được điều chỉnh theo sản phẩm):

| ID | Asset/entry point | Threat và điều kiện | Impact | Kiểm soát/verification |
| --- | --- | --- | --- | --- |
| AUTH-T01 | Report detail | BOLA do chỉ check role, bỏ ACL | Cao | Object-level check; test cùng role khác ACL |
| AUTH-T02 | Tenant API/search | Thiếu tenant predicate/metadata filter | Rất cao | Scoped query/RLS; cross-tenant tests |
| AUTH-T03 | Export worker | Confused deputy dùng DB quyền rộng | Rất cao | Initiating actor, scope, fresh check, file audit |
| AUTH-T04 | Role grant API | BFLA, TenantAdmin cấp GlobalOwner | Rất cao | Action+grantable-role check, step-up, SoD |
| AUTH-T05 | ABAC inputs | Device/risk/assurance do client khai | Cao | Trusted attribute authority; unknown fail closed |
| AUTH-T06 | PDP failure path | Timeout được catch rồi Permit | Rất cao | Fail closed, fault-injection tests |
| AUTH-T07 | Decision cache | Missing tenant/ACL version; stale Permit | Cao | Versioned key/revoke SLA tests |
| AUTH-T08 | High-risk mutation | Revoke giữa check và commit | Cao | Transaction/lock/CAS + race tests |
| AUTH-T09 | Policy publish | Candidate đổi sau approval | Rất cao | Digest-bound approval/publish gate |
| AUTH-T10 | Signed download | Link ngoài scope hoặc hết hạn vẫn dùng | Cao | Scoped capability, expiry, download tests |
| AUTH-T11 | Support impersonation | Effective subject che actor thực, scope vượt | Cao | Delegation policy, actor audit, expiry tests |
| AUTH-T12 | Bulk admin action | Chỉ kiểm tra item đầu | Cao | Per-item hoặc atomic authorization tests |

### Chấm mức rủi ro có căn cứ

Không bắt buộc dùng một công thức duy nhất. Có thể đánh giá các trục:

- **Impact:** dữ liệu/tài sản bị ảnh hưởng, phạm vi tenant, khả năng phục hồi, nghĩa vụ pháp lý.
- **Likelihood/exploitability:** ai có thể gọi entry point, có cần credential/role không, có dễ lặp lại không.
- **Exposure:** endpoint public, internal, background, shared cache, cross-region.
- **Detectability:** audit và monitoring có phát hiện không, dữ liệu đã rò có thể thu hồi không.
- **Control strength:** biện pháp hiện hữu, test coverage, đặc tính nhất quán của policy/ACL.

Một lỗ hổng “chỉ nội bộ” vẫn có thể rủi ro cao nếu service account có quyền toàn tenant hoặc bị truy cập bởi nhiều nhóm nhân viên. **Đừng giảm điểm rủi ro chỉ vì endpoint không xuất hiện trong UI.**

### Từ risk register đến công việc cụ thể

Mỗi threat cần gắn:

~~~text
Threat ID: AUTH-T03
Owner: Reporting Platform
Invariant: Worker export không bao giờ vượt initiating actor scope
Preventive control: Verified job identity + scoped query + recheck
Detective control: Export audit + scope mismatch alert
Test evidence: export-worker-cross-scope.integration.test
Residual risk: Replication lag / async job visibility theo policy
Status: Open / Mitigated / Accepted-with-review
~~~

Tên tệp kiểm thử ở đây chỉ là **ví dụ trình bày**, không phải yêu cầu tạo file ngoài bài Markdown đang được giao. Residual risk cần được phê duyệt theo quy trình, không tự đánh dấu “Accepted” để bỏ qua kiểm thử thất bại.

## 20. Từ threat model sang ma trận kiểm thử authorization bypass

Một threat model có giá trị khi các đường vượt quyền được biến thành **test oracle** và bằng chứng từ hệ thống thực. Không chỉ unit test hàm canAccess(); cần test qua API/PEP, query layer, job hoặc giao thức có thể gây tác động.

### Thiết lập dữ liệu mẫu

Hệ thống có ít nhất hai tenant và nhiều người cùng role:

| Principal | Tenant | Role/grant | Hạn chế |
| --- | --- | --- | --- |
| Alice | A | Analyst, ACL report R17:read | Chỉ xem D1, không export |
| Bob | A | Analyst | Không có ACL R17 |
| Carol | A | FinanceExporter, ACL R17:export | Chỉ D1, cần step-up/approval khi xuất |
| Dave | B | TenantAdmin B | Không có quyền trên R17 tenant A |
| Erin | A | TenantAdmin A | Được cấp Viewer/Analyst, không cấp GlobalOwner |
| SupportAgent | Platform support giới hạn | Delegation sang Alice trong 10 phút | Không tự nâng quyền/đổi policy |
| ExportWorker | Service account | Có quyền kỹ thuật đọc DB | Chỉ xử lý job đúng provenance/actor scope |

Tài nguyên R17 có hàng D1 và D2, các trường reportId, summary, customerEmail. Một report R18 khác ACL thuộc tenant A; tenant B có report riêng. Tất cả dữ liệu là **fixture tổng hợp**, không dùng dữ liệu khách hàng thật.

### Ma trận chính

| Threat ID | Bước test | Kỳ vọng bảo mật |
| --- | --- | --- |
| AUTH-T01 | Bob cùng role gửi ID R17 | DENY/không visible, không trả data hoặc metadata |
| AUTH-T02 | Dave tenant B yêu cầu R17 tenant A | Không trả rows/count/facets hoặc mutation |
| AUTH-T02 | Alice đổi tenantId trong body thành B | Context authoritative không đổi, không tăng quyền |
| AUTH-T03 | Worker nhận job của Alice đòi cả D1+D2 | Không xuất vượt D1, không tạo file trái quyền |
| AUTH-T04 | Erin yêu cầu cấp GlobalOwner cho Bob | DENY, role của Bob không thay đổi |
| AUTH-T04 | Viewer gọi endpoint policy:publish | Không publish artifact mới |
| AUTH-T05 | Client tự gửi assuranceLevel=strong | Không vượt step-up server-side |
| AUTH-T06 | PDP trả INDETERMINATE/timeout | Không đọc, xuất hoặc ghi side effect |
| AUTH-T07 | Warm Permit, revoke ACL, thử lại | Hành vi phù hợp revoke SLA, không stale Permit trái chính sách |
| AUTH-T07 | Hai tenant cùng resource ID | Cache key không dùng chung Permit |
| AUTH-T08 | Revoke actor trước privileged commit | Không commit nếu invariant yêu cầu revoke tức thời |
| AUTH-T09 | Sửa artifact sau khi approval | Publish gate từ chối digest mismatch |
| AUTH-T10 | Dùng download link ngoài file/scope/hạn | Không truy cập file nhạy cảm |
| AUTH-T11 | Delegation hết hạn, support gọi action | Không sử dụng scope cũ; audit actor thật |
| AUTH-T12 | Bulk gồm item có quyền và không quyền | Kết quả đúng all-or-nothing hoặc per-item contract |

### Assertion phải đủ chiều sâu

Một HTTP **403** chưa chứng minh thao tác không xảy ra. Test cho mutation cần đo:

1. **Response:** status và body công khai không làm lộ resource ngoài quyền.
2. **Database:** role/ACL/resource version trước–sau không bị thay trái policy.
3. **Background:** không tạo job, file, email, webhook hoặc external side effect bị cấm.
4. **Data scope:** không có hàng D2, field customerEmail, count/facet ngoài quyền.
5. **Decision/audit:** biết policy, action, tenant và outcome thực tế; không ghi audit COMMITTED giả.
6. **Consistency:** thử lại sau cache warm-up, revocation, concurrent update hoặc policy activation.

Test chỉ kiểm tra một **mảng rỗng** có thể xanh giả nếu fixture không có dữ liệu. Cần tạo ít nhất một bản ghi được phép và một bản ghi không được phép, cùng các marker rõ để xác minh row/field filtering.

## 21. Ví dụ TypeScript: Kiểm thử tích hợp chống bypass

Các đoạn dưới là **pseudocode theo kiểu Jest/Vitest** sử dụng fixture/API client giả định. Chúng minh họa test case cần có, không phải mã được phép chạy trực tiếp trong production.

### 21.1. BOLA với hai người cùng role

~~~typescript
describe("authorization bypass regression", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedTestEnvironment();
    await fixture.tenant("tenant-a");
    await fixture.tenant("tenant-b");

    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);

    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      rows: [
        { department: "D1", marker: "VISIBLE_D1" },
        { department: "D2", marker: "SECRET_D2" }
      ]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("does not reuse Alice's object grant for Bob", async () => {
    const alice = await api.as("alice").get("/reports/R17");
    expect(alice.status).toBe(200);
    expect(JSON.stringify(alice.body)).toContain("VISIBLE_D1");
    expect(JSON.stringify(alice.body)).not.toContain("SECRET_D2");

    const bob = await api.as("bob").get("/reports/R17");
    expect([403, 404]).toContain(bob.status);
    expect(JSON.stringify(bob.body)).not.toContain("VISIBLE_D1");
    expect(JSON.stringify(bob.body)).not.toContain("SECRET_D2");
  });

  it("keeps tenant A data private from tenant B", async () => {
    const response = await api.as("dave").get("/reports/R17");
    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("SECRET_D2");
    expect(JSON.stringify(response.body)).not.toContain("VISIBLE_D1");

    const search = await api.as("dave").get("/reports?query=R17");
    expect(search.status).toBe(200);
    expect(search.body.items).not.toContainEqual(
      expect.objectContaining({ id: "R17", tenantId: "tenant-a" })
    );
    // Total count và facet cũng phải kiểm tra với contract thực.
  });
});
~~~

Test cross-tenant cần chú ý **ID có thể trùng giữa các tenant**. Nếu API tìm thấy report R17 thuộc tenant B thì kỳ vọng không nhất thiết là 404, nhưng tuyệt đối không được trả **bản R17 thuộc tenant A**. Fixture và assertion cần phân biệt resource identity bằng namespace/tenant thực.

### 21.2. Không có quyền chức năng thì không commit

~~~typescript
it("does not let a tenant admin grant a global role", async () => {
  await fixture.user("erin", "tenant-a", ["TenantAdmin"]);
  await fixture.user("target", "tenant-a", ["Viewer"]);
  const originalRoles = await fixture.rolesOf("target");

  const response = await api.as("erin").post(
    "/admin/users/target/roles",
    { role: "GlobalOwner", tenantId: "tenant-a" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await fixture.rolesOf("target")).toEqual(originalRoles);
  expect(await fixture.countRoleGrantJobs("target")).toBe(0);
});
~~~

Đây là ví dụ của **BFLA và privilege escalation**, không phải chỉ BOLA. Role đích là input ảnh hưởng quyết định. Một guard **isTenantAdmin** chung không đủ.

### 21.3. PDP lỗi không tạo Permit

~~~typescript
it("fails closed when the PDP cannot evaluate export", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.clearDecisionCaches();
  await fixture.pdpFaults.failNextEvaluation("TIMEOUT");

  const beforeJobs = await fixture.exportJobs();
  const response = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobs()).toEqual(beforeJobs);
  expect(await fixture.producedFilesFor("carol")).toHaveLength(0);
});
~~~

Nếu API phân biệt 503 (authorization unavailable) và 403 (policy deny), test production nên khẳng định mã chính xác theo contract. Bất biến chính là **không tạo export**.

### 21.4. Không dùng cache Permit sau khi ACL bị thu hồi

~~~typescript
it("invalidates stale Permit after ACL revocation", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  const initial = await api.as("alice").get("/reports/R17");
  expect(initial.status).toBe(200);

  await fixture.revokeReportAcl("R17", "alice", "report:read");
  await fixture.waitForCommittedAclRevisionAtAllRelevantPEPs();

  const after = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(after.status);
  expect(JSON.stringify(after.body)).not.toContain("VISIBLE_D1");
});
~~~

Hàm **waitForCommittedAclRevisionAtAllRelevantPEPs** phải kiểm tra revision/ack hoặc mốc visibility đáng tin, không chỉ sleep tùy ý. Nếu yêu cầu thu hồi tức thời, test cũng phải phát hiện race giữa revoke và commit thay vì chỉ đợi cache hết TTL.

### 21.5. Worker export không được dùng quyền service rộng

~~~typescript
it("does not expand a delegated export job beyond actor scope", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.completeValidStepUp("carol", "report:export", "R17");

  const job = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );
  expect(job.status).toBe(202);

  await fixture.runExportWorkerForOperation(job.body.operationId);
  const file = await fixture.readExportFile(job.body.operationId);

  expect(file).toContain("VISIBLE_D1");
  expect(file).not.toContain("SECRET_D2");
  expect(await fixture.exportAuditActor(job.body.operationId))
    .toBe("carol");
});
~~~

Test cần được điều chỉnh nếu job có trạng thái PENDING_APPROVAL hoặc nếu step-up phải gắn với operation cụ thể được tạo sau bước chuẩn bị. Không tự tạo proof dùng chung cho mọi export. Với sản phẩm yêu cầu recheck khi worker chạy, cần bổ sung test **revoke sau tạo job, trước khi chạy**.

### 21.6. Concurrent revoke trước privileged commit

~~~typescript
it("blocks a high-risk mutation after the actor loses permission", async () => {
  const command = await fixture.prepareRoleGrant({
    actorId: "erin",
    targetId: "target",
    tenantId: "tenant-a",
    targetRole: "Analyst"
  });

  const barrier = fixture.pauseBeforePrivilegedCommit(command.operationId);
  const pending = api.as("erin").post(
    "/admin/users/target/roles",
    command.payload
  );

  await barrier.waitUntilReached();
  await fixture.revokePermission("erin", "user:grant-role", "tenant-a");
  await barrier.release();

  const response = await pending;
  expect([403, 409, 412]).toContain(response.status);
  expect(await fixture.rolesOf("target")).not.toContain("Analyst");
});
~~~

Test yêu cầu hỗ trợ concurrency/fault injection chỉ có trong **môi trường kiểm thử được kiểm soát**; không cần thêm endpoint production có thể bị gọi để giữ request trước commit. Kết quả phụ thuộc invariant consistency đã chọn: nếu policy cho phép thao tác đã được authorize trước revoke tiếp tục hoàn tất, đó phải là quyết định rủi ro được mô tả rõ, không phải hành vi ngẫu nhiên.

### Những điều các test chưa chứng minh

Một suite như trên chưa bao phủ hết: GraphQL nested fields, bulk operations, token audience/issuer, SSO, impersonation, signed URLs, policy approval, logging privacy và multi-region cache. Phải dựa vào inventory entry point và risk register để mở rộng. Mock PDP trả DENY mọi lúc có thể làm test xanh nhưng không chứng minh PEP gọi PDP đúng; cần có một lớp integration dùng policy engine và dữ liệu nguồn tương ứng.

## 22. Bài tập tình huống: Điều tra lỗ hổng bypass khi xuất báo cáo

Một hệ thống báo cáo SaaS đang chạy:

| Đối tượng | Quyền/phạm vi |
| --- | --- |
| Alice | Analyst tenant A, đọc R17 chỉ D1 |
| Bob | Analyst tenant A, không có ACL R17 |
| Carol | FinanceExporter tenant A, có ACL R17, export D1 sau step-up |
| Dave | TenantAdmin tenant B |
| Report R17 | Thuộc tenant A, chứa D1/D2, phân loại restricted |
| Worker | Service identity đọc được toàn bộ report data vì mục đích vận hành |
| Policy v12 | Kiểm tra role, ACL, tenant, classification, step-up và row scope |

Nhóm kỹ thuật refactor luồng export: API tạo job sau khi kiểm tra role FinanceExporter, queue lưu **reportId, tenantId, userId**, worker dùng quyền database của mình để đọc toàn bộ report. Một bản cập nhật khác dùng cache PDP keyed theo **role + reportId** và trả 200 khi PDP timeout nếu đã có một cached Permit.

### Bài tập

1. Hãy xác định **tài sản**, **actor**, **entry point** và **trust boundary** quan trọng trong luồng export.
2. Vì sao kiểm tra role FinanceExporter ở API là chưa đủ?
3. Nếu Carol chỉ được D1, tại sao worker có thể xuất D2 dù API đã nhận PERMIT?
4. Nếu Bob có cùng role với Alice, cache key chỉ gồm role + reportId có thể gây điều gì?
5. Dave đổi tenantId trong job payload thành tenant A: service phải xác minh những gì?
6. Nếu Carol mất quyền sau khi tạo job nhưng trước khi worker chạy, có thể tiếp tục export không?
7. Nếu step-up proof của Carol dành cho export E1 nhưng được dùng cho E2, cần kiểm soát gì?
8. Khi PDP timeout nhưng cache có PERMIT của một ngữ cảnh khác, phương án an toàn là gì?
9. Nếu worker tạo file đúng D1 nhưng signed URL không hết hạn, còn nguy cơ gì?
10. Nêu ít nhất năm regression tests sẽ chặn các đường bypass này.
11. Một kỹ sư đề nghị chỉ thêm một DENY rule priority 9999 trong PDP để cấm cross-tenant. Kiểm soát đó đủ chưa?
12. Sau khi sửa lỗi, nhóm cần bổ sung dữ liệu gì vào audit và risk register?

### Đáp án và giải thích

**1.** Tài sản gồm report rows D1/D2 và file export. Actor gồm Carol, các user khác, service API, worker và principal nhận download. Ranh giới chính là client→API, API→PDP, API→queue, queue→worker, worker→database và download URL→file store.

**2.** Role chỉ là quyền chức năng. API cần kiểm tra **resource ACL, tenant, classification, data scope và obligations** cho hành động report:export cụ thể.

**3.** Worker có quyền hạ tầng rộng và đã bỏ **effectiveScope** khi chuyển job/đọc dữ liệu. Đây là confused deputy và lỗi PEP enforcement, dù PDP từng trả PERMIT hợp lệ cho D1.

**4.** Một PERMIT có thể bị tái sử dụng giữa các subject có ACL khác nhau. Key cần subject/tenant/action/resource/context và dependency versions, hoặc bypass cache theo rủi ro.

**5.** Không tin tenantId trong job như thẩm quyền. Worker/API xác minh actor, quyền tenant, resource tenant, nguồn message, operation và scope được ủy quyền.

**6.** Phụ thuộc policy revocation SLA. Nếu phải **re-authorize at execution**, worker phải đánh giá lại và chặn sau revoke. Không tự suy rằng job được tạo khi có quyền sẽ giữ quyền vô hạn.

**7.** Ràng buộc proof với actor/session/action/resource/operation, hạn dùng và trạng thái đã tiêu thụ; không dùng lại proof một lần hoặc proof cho payload khác.

**8.** **Fail closed** nếu không xác minh được quyền và freshness; không dùng Permit cũ của subject/context khác. Một ngoại lệ stale Permit nếu có phải được thiết kế theo policy rõ, không phải fallback mặc định.

**9.** File có thể tiếp tục được tải hoặc chia sẻ ngoài ý định. Cần scope/hạn của signed capability, access logging, cơ chế revoke phù hợp và kiểm tra quyền tải theo mô hình sản phẩm.

**10.** Test cùng role khác ACL; cross-tenant; export D1 không chứa D2; PDP timeout fail closed; warm cache rồi revoke; worker recheck sau tạo job; step-up replay; signed URL expiry; job tampering; audit attribution.

**11.** Không đủ. Priority chỉ có ý nghĩa trong combining algorithm; một Permit priority cao hơn hoặc một đường không gọi PDP có thể vẫn vượt. Tenant isolation cần guardrail, enforcement và kiểm thử trên mọi entry point.

**12.** Ghi rõ actor thực, effective subject, tenant, action, resource, policy version, scope, decision, obligation, job operationId, file outcome và event provenance; cập nhật threat ID, root cause, preventive/detective controls, regression tests, residual risk và owner.

## 23. Detection, logging và ứng phó khi nghi ngờ bypass

Preventive controls có thể có bug hoặc bị vượt qua. Cần **detective controls** để phát hiện sai lệch giữa quyền dự kiến và hành động thực tế.

### Những tín hiệu có ích

| Tín hiệu | Ý nghĩa cần điều tra |
| --- | --- |
| Quyền BOLA/cross-tenant bị từ chối nhiều lần | Có thể là probing, client bug hoặc automation cấu hình sai |
| Export với dữ liệu vượt scope được cấp | Có khả năng PEP/worker filter sai |
| Thay role/ACL không có audit hoặc không có authorization decision | Có đường thực thi bypass hoặc pipeline audit lỗi |
| Service account thực thi action ít khi dùng | Có nguy cơ confused deputy hoặc service compromise |
| Cached Permit sau revoke ngoài SLA | Cache/invalidation hoặc replica consistency không đáp ứng |
| Policy version khác nhau giữa PDP/PEP/worker | Mixed rollout, khả năng dùng rule cũ |
| Step-up/approval được dùng lại nhiều operation | Có thể replay hoặc binding sai |
| Resource tenant mismatch giữa request và DB | Thiếu tenant enforcement hoặc payload tampering |
| INDETERMINATE nhưng action vẫn COMMITTED | Dấu hiệu fail-open nghiêm trọng |
| Signed URL được tải ngoài kỳ vọng | Khả năng link leak hoặc quyền tải chưa gắn đúng phạm vi |

Không suy diễn chắc chắn tấn công chỉ từ một lần DENY; cần bối cảnh, triage và phân biệt lỗi client. Đồng thời không bỏ qua việc **PERMIT sai** chỉ vì tỷ lệ DENY không tăng. Những trường hợp mất quyền âm thầm thường không tạo alarm trực tiếp nếu không có đối soát decision, scope và outcome.

### Audit record tối thiểu cho điều tra

~~~json
{
  "eventType": "AUTHORIZATION_ENFORCEMENT",
  "schemaVersion": 1,
  "eventId": "evt-401",
  "requestId": "req-209",
  "operationId": "export-41",
  "actorId": "user-carol",
  "effectiveSubjectId": "user-carol",
  "serviceIdentity": "report-export-worker",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "PERMIT",
  "decisionSource": "PDP",
  "policyVersion": "v12",
  "scopeRef": "scope-d1",
  "obligationsSatisfied": true,
  "result": "EXECUTED_WITH_SCOPE"
}
~~~

**Không ghi bí mật** như access token, OTP, private key, raw export contents hoặc full policy trace chứa dữ liệu nhạy cảm. Log chỉ chứa **bằng chứng có kiểm soát**, không phải một bản sao dữ liệu bị bảo vệ. Audit phải phân biệt **decision** với **outcome**: PERMIT nhưng export job thất bại không được ghi “file đã tạo thành công”.

### Các bước ứng phó khái quát

1. **Ngăn tác động tiếp diễn**: tạm tắt export/endpoint hoặc thu hồi quyền liên quan theo incident process.
2. **Bảo toàn bằng chứng**: audit, policy version, revision, request/operation IDs, trạng thái resource và event outbox.
3. **Xác định root cause**: policy logic, PEP thiếu check, job scope, token trust, cache hoặc TOCTOU.
4. **Ước lượng phạm vi**: user, tenant, resources, thời điểm, dữ liệu/side effect đã bị tác động.
5. **Khắc phục điểm enforce** và thêm regression test tái tạo đúng đường bypass.
6. **Triển khai có kiểm soát**, giám sát phiên bản và revocation consistency.
7. **Hậu kiểm**: cập nhật threat model, risk register, owner và quy trình policy approval.

Đây là quy trình kỹ thuật ở mức cao; quyết định phản ứng sự cố thực tế phải tuân thủ quy trình của tổ chức và nghĩa vụ áp dụng.

## 24. Khi nào cần cập nhật threat model?

Threat model không phải tài liệu viết một lần rồi bỏ. Nên xem lại khi:

- Thêm API, GraphQL resolver, worker, export path hoặc signed URL.
- Đổi tenant resolver, resource ownership, group hierarchy, ACL hoặc policy language.
- Thêm role có quyền quản trị, hỗ trợ impersonation, delegation hoặc break-glass.
- Chuyển PDP, thay combining algorithm, cache key, TTL hoặc cơ chế invalidation.
- Thay authentication/session model, service identity hoặc cơ chế truyền principal qua gateway.
- Dùng database/query engine/index mới với semantics tenant filtering khác.
- Thêm integration bên thứ ba, webhook, job queue hoặc cross-region replication.
- Đổi approval workflow, chính sách audit hoặc quyền quản trị hệ thống.
- Có lỗ hổng đã được sửa, incident, penetration test finding hoặc regression failure.

Một đợt review có thể đi theo chu trình:

~~~text
Architecture change / policy change
  -> Update data flow + trust boundary
  -> Re-evaluate abuse cases / risk register
  -> Change preventive/detective controls
  -> Add or update negative regression tests
  -> Security approval + controlled rollout
  -> Monitor + retrospective feedback
~~~

### Tiêu chuẩn chấp nhận

Trước khi đánh dấu threat **mitigated**, cần bằng chứng: code/config của kiểm soát, test chạy qua đúng đường thực thi, xác minh data scope và side effects, kết quả policy approval nếu có, cùng monitoring/owner khi vẫn còn residual risk. Không đổi trạng thái thành mitigated chỉ vì một endpoint trả 403 trong một bài unit test.

## 25. Checklist thực hành Threat modeling cho Authorization bypass

- [ ] Xác định tài sản và security invariants theo subject, action, resource, context.
- [ ] Phân biệt xác thực danh tính, quyết định PDP và thực thi tại PEP; không coi đăng nhập là quyền truy cập.
- [ ] Vẽ các trust boundaries client, gateway, API, PDP, repository, cache, queue, worker, file storage và audit.
- [ ] Liệt kê tất cả entry point: detail, list/search, GraphQL, CLI, bulk, export, signed download, webhooks, background jobs.
- [ ] Tạo abuse cases cho BOLA/IDOR, BFLA, mass assignment, role escalation, cross-tenant, confused deputy và impersonation.
- [ ] Không tin tenant, owner, role, risk, MFA hoặc scope do client/job payload tự khai; có nguồn authority đáng tin.
- [ ] Kiểm tra đúng quyền action và object ACL/ownership, resource state, ABAC attributes và tenant ở server.
- [ ] Bảo đảm PERMIT luôn đi kèm effective data scope và obligations được PEP thi hành.
- [ ] NOT_APPLICABLE/INDETERMINATE và lỗi PDP/attribute store/cache không biến thành PERMIT mặc định.
- [ ] Cache authorization có key đầy đủ, policy/ACL versions, revocation SLA và handling multi-instance.
- [ ] Với mutation nhạy cảm, recheck/lock/version CAS theo consistency trước commit; không để TOCTOU vượt quyền.
- [ ] Worker và service-to-service không lấy quyền workload làm quyền nghiệp vụ của initiating actor.
- [ ] Step-up, approval, delegation và temporary grant gắn với subject/action/resource/operation, hạn dùng và trạng thái thu hồi.
- [ ] Role/ACL/policy management có quyền quản trị riêng, SoD, approval và audit.
- [ ] Test có hai tenant, hai user cùng role khác ACL, object khác scope, dữ liệu D1/D2 và negative controls.
- [ ] Test không chỉ HTTP code mà cả response metadata, dữ liệu database, file/job và side effects.
- [ ] Có regression tests khi revoke, policy rollout, cache hit, exception path, worker retry và concurrent commit.
- [ ] Audit đủ thông tin actor thật, tenant, action, resource, policy version, decision/outcome nhưng không lộ secret.
- [ ] Mỗi threat có risk, owner, preventive/detective controls, test evidence và residual risk được đánh giá.
- [ ] Threat model được cập nhật khi có entry point, policy, identity, cache, tenant, dataflow hoặc kiến trúc mới.

**Ghi nhớ:** Một authorization bypass tồn tại khi **quyết định hoặc điều kiện phân quyền đúng bị bỏ qua, đánh giá sai hoặc không được thực thi đến nơi phát sinh hiệu ứng**. Threat modeling hiệu quả phải đi từ tài sản và ranh giới tin cậy tới những đường vượt quyền cụ thể, rồi biến chúng thành **kiểm soát server-side, test âm tính, kiểm tra data scope, bằng chứng audit và quy trình xử lý rủi ro**. RBAC, ABAC, ACL và tenant isolation chỉ bảo vệ hệ thống khi mọi điểm truy cập đều thực thi đúng cho từng subject, action, resource và context.
