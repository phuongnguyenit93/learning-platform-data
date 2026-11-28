# Đã định nghĩa subject, resource, action: Checklist đưa phân quyền lên production

Một hệ thống có thể dùng RBAC, ABAC, ACL, policy engine và middleware đầy đủ nhưng vẫn cho phép truy cập trái quyền nếu **không xác định rõ ai đang yêu cầu, đang tác động lên tài nguyên nào và muốn thực hiện hành động gì**. Ví dụ, endpoint `POST /projects/p_10/members` chỉ kiểm tra người gọi đã đăng nhập và có role `admin`, nhưng không biết role đó thuộc tenant/dự án nào và liệu hành động đang làm là **mời thành viên** hay **cấp vai trò quản trị**. Chính sự mơ hồ này tạo ra lỗ hổng.

Mục **“Đã định nghĩa subject resource action”** trong chương **Checklist production** yêu cầu hệ thống có một **hợp đồng phân quyền nhất quán, có thể kiểm chứng** trước khi phát hành. Với mỗi điểm truy cập, phải biết:

- **Subject:** chủ thể nào thực sự thực hiện hoặc được ủy quyền thực hiện yêu cầu?
- **Resource:** tài nguyên cụ thể nào và phạm vi tenant/project/owner nào chịu tác động?
- **Action:** hành động nghiệp vụ chính xác nào được yêu cầu?
- **Context:** hoàn cảnh đáng tin cậy nào ảnh hưởng quyền, ví dụ tenant đang hoạt động, MFA, thời gian, trạng thái tài nguyên và loại phiên?

Bài thuộc mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`, gắn trực tiếp với xác thực khác phân quyền, RBAC/ABAC, quyền đối tượng/tenant, cưỡng chế ở server, quản lý policy, audit và kiểm thử truy cập sai phạm vi.

**Tiêu chí hoàn thành quan trọng nhất:** không có endpoint, handler, job nền hay thao tác dữ liệu nhạy cảm nào phải tự đoán `subject`, `resource` hoặc `action`; không có thuộc tính quyết định quyền nào được mặc nhiên tin chỉ vì client gửi đến.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa ba thành phần `subject`, `resource`, `action` và `context` theo hợp đồng có kiểu, phạm vi và nguồn dữ liệu rõ ràng.
2. Xây bảng ánh xạ endpoint → action → resource → nơi kiểm tra và owner, bao phủ API, batch, worker, GraphQL, download, quản trị và service-to-service.
3. Tránh nhầm **đăng nhập hợp lệ** với **có quyền thực hiện hành động**, nhầm role ở tenant A với role ở tenant B, hoặc dùng quyền của service account cho người dùng cuối.
4. Thiết kế authorization request/decision, kiểm tra tại server và áp dụng deny-by-default/fail-closed khi không định danh được đủ thành phần.
5. Tạo ma trận positive/negative tests, audit contract và bằng chứng **go/no-go** trước production.

## 1. Vì sao cần chốt subject–resource–action trước khi triển khai?

Một câu hỏi phân quyền đúng không phải “user có role editor không?”, mà là:

> **Chủ thể S có được phép làm hành động A trên tài nguyên R trong ngữ cảnh C hay không?**

Ta có thể biểu diễn khái niệm:

```text
authorize(subject, action, resource, context) -> decision

decision = Permit | Deny | Indeterminate | NotApplicable

Chỉ thực thi nếu:
  final decision == Permit
  AND mọi obligation bắt buộc được áp dụng
  AND phiên bản policy/dữ kiện đúng theo cam kết nhất quán
```

| Thành phần | Phải trả lời | Lỗi thường gặp nếu không định nghĩa |
| --- | --- | --- |
| Subject | Ai gọi? Ai được ủy quyền? Đến từ nguồn nào? | Lấy `userId` từ body; service account trở thành “admin thay user” |
| Action | Đang đọc, sửa, xóa, cấp role hay xuất dữ liệu? | Dùng chung `write` cho cả cập nhật tài liệu lẫn cấp quản trị |
| Resource | Đối tượng nào, ID nào, tenant/scope/owner nào? | Kiểm tra role toàn cục rồi truy cập object theo ID bất kỳ |
| Context | Tenant, thời gian, assurance, trạng thái, policy revision? | Chấp nhận `tenantId` từ path mà không xác minh membership |
| Decision/Enforcement | Ai quyết định và ai chặn trước side effect? | PDP trả `Deny` nhưng service vẫn ghi DB |

**Nhận xét:** ba thành phần trong tên bài là nền tảng; `context` không phải phần “tùy chọn có cũng được” khi policy cần ABAC, tenant hoặc điều kiện session. Tuy nhiên không nên đưa tùy tiện mọi header/IP/giá trị client thành thuộc tính quyền đáng tin.

### 1.1. Thực trạng cần sửa trước production

Ví dụ ứng dụng SaaS quản lý dự án dùng API:

```http
PATCH /tenants/t_red/projects/p_10/documents/doc_7
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Updated","ownerId":"u_42","tenantId":"t_red"}
```

Server cần phân biệt:

- `access-token` được xác minh để lấy **subject** và thông tin phiên, nhưng token hợp lệ **chưa cấp quyền** cho `doc_7`.
- Method `PATCH` chỉ là một gợi ý; **action** nên là `document:update_metadata` hoặc một tên nghiệp vụ rõ nghĩa.
- `doc_7` phải được nạp từ store đáng tin để xác định **resource** và tenant/project thực. `ownerId` trong body là **dữ liệu được đề xuất sửa**, không phải thuộc tính owner đang được tin để quyết định.
- `t_red` và `p_10` từ URL cần được đối chiếu membership, quan hệ tài nguyên và scope, không được coi là bằng chứng quyền.

Nếu không rõ thao tác đổi `ownerId` có cần action riêng `document:transfer_ownership` hay không, **hợp đồng action chưa sẵn sàng để đưa production**.

## 2. Subject: Xác định chủ thể thực sự, không chỉ một chuỗi user ID

**Subject** là thực thể nhân danh ai mà yêu cầu được đánh giá. Có thể là người dùng, tài khoản máy, workload, service principal hoặc một principal được ủy quyền. Ở kiến trúc nhiều tầng, cần phân biệt **actor khởi phát** với **credential đang thực thi**.

### 2.1. Hợp đồng subject tối thiểu

| Trường | Câu hỏi | Nguồn đáng tin |
| --- | --- | --- |
| `principal_type` | User, service, workload, support identity? | Hệ thống xác thực/identity mapping |
| `principal_id` | ID ổn định trong domain nào? | Token/session đã xác minh, identity directory |
| `identity_issuer` | Ai đã xác minh danh tính? | Auth middleware / mTLS / trusted federation |
| `tenant_memberships` | Subject thuộc tenant nào, role/scope nào? | Membership/role store đáng tin |
| `active_tenant` | Request đang hoạt động trong tenant nào? | Tenant được chọn **và đã kiểm tra** với membership |
| `session_assurance` | Mức xác thực/MFA, độ mới, loại phiên? | Dữ kiện từ server/IdP đã kiểm chứng |
| `delegation` | Ai khởi phát, ủy quyền action nào, trong scope nào? | Server-side job grant/capability/ủy nhiệm đã xác minh |
| `authorization_revision` | Quyền/role đã thay đổi đến bản nào? | Nguồn quản lý quyền hoặc cache có consistency rõ |

Không nhất thiết mọi policy đều dùng tất cả trường. Nhưng mỗi thuộc tính **có thể làm thay đổi quyết định cấp quyền** phải có định nghĩa, kiểu và nguồn thẩm quyền.

### 2.2. User đã đăng nhập vẫn có thể không có quyền

```text
subject = user:u_42
roles = [
  { tenant: t_red, project: p_10, role: project_viewer }
]

document:read   trên t_red/p_10/doc_7 -> có thể Permit
document:update trên t_red/p_10/doc_7 -> Deny
document:read   trên t_red/p_20/doc_8 -> Deny nếu không grant
document:read   trên t_blue/doc_9    -> Deny nếu không ủy quyền hợp lệ
```

Role nên có **scope gắn kèm**. Một chuỗi `"admin"` trơ trọi không cho biết quyền thuộc project, tenant hay platform; nếu dùng sai có thể dẫn đến privilege escalation ngang hoặc vượt tenant.

### 2.3. Actor gốc và service identity

Một user `u_42` tạo export job; worker chạy bằng credential cloud `export-worker-prod`. Hai danh tính đóng vai trò khác nhau:

```text
initiating_actor = user:u_42
executing_principal = service:export-worker-prod
delegated_action = report:export
authorized_tenant = t_red
authorized_report_ids = [r_17, r_18]
job_id = job_902
```

**Bất biến:** service account có thể có quyền kỹ thuật đọc storage, nhưng **không tự có quyền nghiệp vụ xuất mọi báo cáo thay user**. Worker cần xác minh ủy nhiệm và quyền theo hợp đồng tại thời điểm thực thi hoặc sử dụng capability đã được giới hạn và phê duyệt. Không tin actor ID viết tùy ý trong payload queue.

### 2.4. Checklist cho subject

- [ ] Mỗi entry point có xác định rõ người gọi chưa xác thực, user hay service principal không?
- [ ] Danh tính đến từ credential/session/mTLS đã kiểm chứng, không lấy trực tiếp từ request body/header tự khai?
- [ ] Subject ID có namespace/issuer rõ để tránh trùng ID giữa tenant hoặc identity provider?
- [ ] Role/group/ACL binding luôn có scope, tenant và thời gian hiệu lực khi cần?
- [ ] Dữ kiện MFA, session age và revoked status lấy từ nguồn đã tin cậy?
- [ ] Job/worker ghi cả initiating actor, executing principal và delegated permission không?
- [ ] Có chính sách với anonymous/guest, disabled user, deleted user, service rotation và impersonation?

## 3. Resource: Định nghĩa đối tượng đích và ranh giới sở hữu

**Resource** là đối tượng hoặc tập đối tượng được bảo vệ. Nó có thể là tài liệu, báo cáo, bản ghi DB, dự án, tenant, người dùng mục tiêu, policy, role assignment, audit event, storage object, API token hoặc tác vụ nền.

### 3.1. Hợp đồng resource tối thiểu

| Trường | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| `resource_type` | `document`, `report`, `role_assignment`, `policy`... | Không áp chính sách nhầm loại tài nguyên |
| `resource_id` | Định danh cụ thể theo namespace | Chặn BOLA/IDOR trên từng đối tượng |
| `tenant_id` | Tenant sở hữu hoặc quản lý | Giới hạn cross-tenant |
| `project_id`/`parent_id` | Quan hệ với scope cấp trên | Kiểm tra quyền thừa kế và project ACL |
| `owner_id` | Chủ sở hữu theo dữ liệu thực | Chính sách chỉ owner được sửa |
| `classification` | Mức nhạy cảm | Che trường, hạn chế export, MFA |
| `status` | `draft`, `locked`, `archived`... | Chỉ cho sửa khi phù hợp trạng thái |
| `authz_revision` | Phiên bản thuộc tính quyết định quyền | Hỗ trợ chặn TOCTOU/cache stale |

**Không nên gán resource duy nhất là URL.** `/documents/123` không cho biết tài liệu 123 thuộc tenant nào và đang có trạng thái gì. Các thuộc tính phục vụ quyết định phải được server giải quyết từ nguồn có thẩm quyền.

### 3.2. Quan hệ tài nguyên và scope

```mermaid
flowchart TD
    T[Tenant t_red] --> P1[Project p_alpha]
    T --> P2[Project p_beta]
    P1 --> D1[Document doc_1]
    P2 --> D2[Document doc_2]
    D1 --> A1[Attachment attachment_1]
    T --> RP[Role assignments]
    T --> AP[Audit records]
```

Một role được cấp ở `p_alpha` không tự cho phép đọc `doc_2` của `p_beta`. Quyền đọc tài liệu `doc_1` cũng không mặc nhiên cho phép xem mọi attachment nếu chúng có classification và ACL riêng. Sự thừa kế scope phải được nêu rõ trong policy, không suy ra từ tên endpoint.

**Danh sách và truy vấn tổng hợp** cũng là resource surface. `GET /documents` có thể cần action `document:list` trên tập đã lọc; mỗi item trả về phải thỏa quyền `document:read` hoặc một chính sách listing tương đương. `COUNT`, facet, search, autocomplete và pagination có thể làm lộ sự tồn tại của tài nguyên cấm nếu bộ lọc quyền được áp dụng quá muộn.

### 3.3. Resource chưa tồn tại khi tạo mới

Với `POST /projects/p_alpha/documents`, tài liệu chưa có ID. Resource được kiểm tra có thể là **container đích** (project `p_alpha`) cộng với loại tài nguyên cần tạo, thuộc tính dự kiến và owner/tenant được server xác định:

```text
subject = user:u_42
action = document:create
resource = project:p_alpha / child_type:document
context.proposed_classification = internal
context.proposed_owner = u_42 (được server validate)
```

Không đánh giá quyền `document:update` trên một ID giả để “tận dụng” logic check. Sau khi tạo, nếu hệ thống tự cấp ACL hoặc đổi owner, các side effect đó cần được ràng buộc với policy tạo mới.

### 3.4. Resource nhận nhiều mục tiêu

Khi request là `DELETE /documents` với 100 ID, “resource” không phải một ID mẫu rồi coi tất cả hợp lệ. Có hai hợp đồng thường gặp:

- **All-or-nothing:** kiểm tra **mọi item** và không xóa bất kỳ item nào nếu một item không hợp lệ hoặc không có quyền.
- **Partial processing:** chỉ xử lý item có quyền, ghi rõ kết quả theo item mà không tiết lộ thông tin trái quyền.

Nếu cần bảo mật thống kê, không trả danh sách ID cấm, metadata hoặc số đếm nhạy cảm theo cách làm lộ dữ liệu.

### 3.5. Checklist cho resource

- [ ] Mọi tài nguyên nhạy cảm có type, ID, owner/tenant/scope định nghĩa rõ?
- [ ] ID từ path/query/body được resolve từ nguồn tin cậy và đối chiếu quan hệ parent–child?
- [ ] Tenant boundary được áp ở truy vấn dữ liệu và kiểm tra service, không chỉ tại UI?
- [ ] List/search/count/export/download/batch có resource model và bộ lọc quyền tương ứng?
- [ ] Create, delete, transfer ownership, share, role assignment có định nghĩa resource đích rõ?
- [ ] Policy ABAC có nguồn tin cậy cho status/classification/owner và quy tắc khi thuộc tính thiếu?
- [ ] Quyền trên resource cha có kế thừa sang con hay không được ghi thành hợp đồng và test?

## 4. Action: Đặt tên hành động theo nghiệp vụ, không theo cảm giác

**Action** thể hiện việc chủ thể muốn làm. Nên dùng từ vựng **ổn định, có tên rõ, nhất quán giữa API–service–policy–audit**, ví dụ `document:read`, `document:update_metadata`, `document:delete`, `report:export`, `role_assignment:grant`.

### 4.1. Danh mục action mẫu

| Resource type | Action | Ý nghĩa | Cần phân quyền khác nhau? |
| --- | --- | --- | --- |
| `document` | `document:read` | Xem nội dung hợp lệ | Khác read metadata |
| `document` | `document:list` | Liệt kê tài liệu trong scope | Kết quả phải lọc đúng |
| `document` | `document:create` | Tạo dưới project/tenant | Kiểm tra quyền trên parent |
| `document` | `document:update_metadata` | Đổi title/description | Không đồng nghĩa được chuyển owner |
| `document` | `document:transfer_ownership` | Đổi owner | Rủi ro tăng quyền gián tiếp |
| `document` | `document:delete` | Xóa tài liệu | Rủi ro cao, có thể cần approval |
| `document` | `document:share_external` | Chia sẻ ngoài tổ chức | Ràng buộc classification/domain |
| `report` | `report:read` | Xem báo cáo | Khác quyền tải raw |
| `report` | `report:export` | Xuất file có thể chứa dữ liệu nhạy cảm | Có masking, audit, hạn chế scope |
| `role_assignment` | `role_assignment:grant` | Cấp role cụ thể, scope cụ thể | Kiểm tra actor–target–role–scope |
| `role_assignment` | `role_assignment:revoke` | Thu hồi role | Không luôn tương đương grant |
| `policy` | `policy:edit` | Soạn/sửa draft | Khác quyền kích hoạt |
| `policy` | `policy:activate` | Phát hành policy mới | Review, integrity, SoD |
| `audit_event` | `audit:query` | Điều tra event trong phạm vi cấp | Không cho xóa/sửa |
| `tenant` | `tenant:manage_members` | Quản lý thành viên tenant | Không phải platform admin |

Phân biệt thêm **read metadata** với **read sensitive value** (ví dụ quản lý secret), hoặc `invoice:approve` với `invoice:update` nếu approval có quy tắc tách nhiệm vụ. Một role được phép `document:update_metadata` không tự được phép `document:delete`.

### 4.2. Ánh xạ endpoint → action phải là hợp đồng có thể kiểm tra

| Entry point | Action được kiểm tra | Resource | PEP/owner |
| --- | --- | --- | --- |
| `GET /documents/{id}` | `document:read` | Document ID thực | Document service |
| `PATCH /documents/{id}` (title) | `document:update_metadata` | Document ID thực | Document service |
| `PATCH /documents/{id}` (ownerId) | `document:transfer_ownership` | Document ID + target owner | Document service |
| `POST /projects/{id}/documents` | `document:create` | Parent project + proposed document | Project/document service |
| `DELETE /documents/{id}` | `document:delete` | Document ID thực | Document service |
| `POST /exports` | `report:export` | Mọi report/item + tenant | Export API **và** worker |
| `GET /exports/{jobId}/download` | `report:download` | Export artifact/job owner/scope | Download service |
| `POST /role-assignments` | `role_assignment:grant` | Role, target, tenant/scope | Authorization admin service |
| `POST /policies/{id}/activate` | `policy:activate` | Policy + revision/scope | Policy control plane |
| `GET /audit-events` | `audit:query` | Tập event theo tenant/scope | Audit service |

**HTTP method không đủ để suy ra action.** `POST` có thể là create, approve, transfer, export hoặc grant privilege. `GET` cũng có thể gọi endpoint tạo signed download URL, làm lộ dữ liệu ngoài scope. Một endpoint nhận nhiều loại thao tác trong body phải ánh xạ action theo **lệnh thực sự được thực thi** và kiểm tra quyền tương ứng.

### 4.3. Action chưa biết hoặc không được định nghĩa

Nếu route, operation hoặc message type không map được sang action đã đăng ký, an toàn mặc định là **không thực hiện**. Tuyệt đối không fallback action lạ sang `read` hoặc `generic_write` chỉ để request đi qua middleware.

```ts
// Ví dụ minh họa bảng đăng ký action có chủ đích.
const actions = {
  READ_DOCUMENT: "document:read",
  UPDATE_DOCUMENT_METADATA: "document:update_metadata",
  TRANSFER_DOCUMENT_OWNER: "document:transfer_ownership",
  GRANT_ROLE: "role_assignment:grant"
} as const;

type Action = typeof actions[keyof typeof actions];

function mapOperationToAction(operation: string): Action {
  switch (operation) {
    case "readDocument": return actions.READ_DOCUMENT;
    case "updateDocumentMetadata": return actions.UPDATE_DOCUMENT_METADATA;
    case "transferDocumentOwner": return actions.TRANSFER_DOCUMENT_OWNER;
    case "grantRole": return actions.GRANT_ROLE;
    default: throw new Forbidden("Unknown protected operation");
  }
}
```

Kiểu TypeScript chỉ hỗ trợ lúc build. Request JSON nhận từ mạng vẫn cần kiểm tra runtime; một action không nằm trong allowlist phải bị từ chối dù có giá trị string hợp lệ.

### 4.4. Checklist cho action

- [ ] Có danh mục action duy nhất (hoặc cơ chế registry có version) và owner của từng action?
- [ ] Mỗi endpoint/GraphQL mutation/job command có mapping chính xác, bao gồm trường hợp cập nhật nhiều loại field?
- [ ] Đã tách create/read/list/update/delete/export/share/grant/revoke/approve/activate theo mức rủi ro?
- [ ] Action mới chưa được cấu hình policy không tự có quyền?
- [ ] Không có action `*` cấp rộng không kiểm soát hoặc generic action thay thế cho nghiệp vụ nhạy cảm?
- [ ] Audit dùng cùng taxonomy action với authorization để điều tra được?

## 5. Context: Đủ dữ kiện để policy quyết định đúng

Ba thành phần `subject/resource/action` có thể giống nhau, nhưng kết quả khác khi **ngữ cảnh** thay đổi. Ví dụ editor được sửa `draft` nhưng không được sửa `locked`; admin có thể được phép khi MFA mới xác minh, nhưng bị yêu cầu step-up nếu phiên quá cũ.

| Context attribute | Ví dụ | Nguồn tin cậy |
| --- | --- | --- |
| `selected_tenant` | `t_red` | Request lựa chọn, **sau khi** server xác minh membership |
| `request_time` | UTC theo server | Trusted server clock |
| `session_assurance` | `mfa_recent` | Session/IdP claim đã xác thực với freshness |
| `resource_status` | `draft`, `locked` | DB resource authoritative |
| `classification` | `internal`, `restricted` | Data catalog/DB đáng tin |
| `delegation_scope` | `report:export` cho job cụ thể | Grant/capability đã phát hành và xác minh |
| `policy_revision` | `v17` | Policy control plane/PDP có integrity và freshness |
| `risk_context` | Thiết bị được quản lý, yêu cầu step-up | Nguồn risk engine được bảo vệ |

**Bẫy:** header `X-MFA: yes` hoặc body `{"isTenantAdmin":true}` không phải chứng cứ tin cậy. Thông tin user cung cấp có thể là một thuộc tính đầu vào nghiệp vụ, nhưng không được phép tự nâng mức assurance hay role.

Một attribute bắt buộc không sẵn có phải tạo `Indeterminate`/lỗi hoặc quyết định từ chối phù hợp — **không** lấy mặc định an toàn giả như `classification="public"`.

## 6. Hợp đồng dữ liệu chuẩn cho yêu cầu quyết định

Để tránh mỗi service tự suy diễn định nghĩa, có thể chuẩn hóa một `AuthorizationRequest` ở service boundary.

```json
{
  "request_id": "req_814",
  "subject": {
    "type": "user",
    "id": "u_42",
    "issuer": "trusted-idp",
    "tenant_id": "t_red",
    "authz_revision": 38
  },
  "action": "document:update_metadata",
  "resource": {
    "type": "document",
    "id": "doc_7",
    "tenant_id": "t_red",
    "project_id": "p_alpha",
    "owner_id": "u_23",
    "status": "draft",
    "classification": "internal",
    "authz_revision": 12
  },
  "context": {
    "selected_tenant_id": "t_red",
    "session_assurance": "mfa_recent",
    "request_time": "2026-11-28T08:00:00Z",
    "requested_fields": ["title"]
  }
}
```

Các ID và thuộc tính trong ví dụ chỉ minh họa. **Không gửi JSON này nguyên vẹn từ browser rồi tin rằng mọi trường đã đúng**. Service phải tự tạo từ credential đã xác thực, thông tin resource authoritative và context đã kiểm chứng.

### 6.1. Response có kiểu và nghĩa vụ bắt buộc

```json
{
  "decision_id": "dec_19",
  "effect": "Permit",
  "policy_revision": "v17",
  "reason_code": "PROJECT_EDITOR_DRAFT",
  "obligations": [
    {"kind": "audit_before_commit", "event_type": "document.updated"}
  ]
}
```

Những hợp đồng quan trọng:

1. `effect` chỉ dùng giá trị đã định; response lạ, null hoặc lỗi parser **không** biến thành `Permit`.
2. `decision_id`, policy revision và request binding giúp giải trình; `Permit` dành cho request A không được tái sử dụng tùy ý cho resource B.
3. Nghĩa vụ bắt buộc như masking/audit/MFA cần handler tương thích và không thể bị bỏ qua khi `effect=Permit`.
4. Caching decision phải xét subject, action, resource, tenant/context, revision và cam kết thu hồi; không cache `ALLOW` chung cho user/tenant khác.
5. Schema versioning cần quy định tương thích ngược; client/worker cũ không được bỏ qua field bảo mật mới rồi cho phép.

### 6.2. Tài liệu hóa nguồn của từng trường

Một phần của checklist production là lập **field provenance table**:

| Field | Nguồn | Có thể do client cung cấp? | Khi thiếu/không hợp lệ |
| --- | --- | --- | --- |
| `subject.id` | Verified identity context | Không | `401` hoặc lỗi xác thực |
| `subject.roles` | Role store/cache có revision | Không | Không Permit |
| `action` | Service operation registry | Không được quyết định tùy ý bởi client | Chặn unknown operation |
| `resource.id` | ID yêu cầu, sau đó resolve trên server | Có thể chỉ là tham chiếu | `404`/`403` theo chính sách |
| `resource.tenant_id` | Authoritative resource store | Không tin body | Chặn cross-tenant |
| `resource.owner_id` | Authoritative store | Dữ liệu muốn sửa phải qua action khác | Chặn nếu không xác minh được |
| `context.selected_tenant` | Lựa chọn từ client **được server validate** | Có thể đề xuất | Chặn nếu không là member được cấp |
| `context.mfa` | Trusted session/IdP | Không tin header tự khai | Step-up/deny |
| `context.policy_revision` | Trusted PDP/control plane | Không | Lỗi hoặc dùng revision đủ mới |

## 7. Kiến trúc enforcement: Từng lớp biết trách nhiệm của mình

```mermaid
flowchart LR
    C[Client] --> A[Authn middleware]
    A --> API[API / PEP]
    API --> R[Resource resolver]
    R --> PDP[Policy Decision Point]
    PDP --> PIP[(Role, ACL, ABAC facts)]
    PDP --> API
    API --> S[Domain service]
    S --> DB[(Tenant-scoped DB)]
    S --> AUD[(Audit / outbox)]
```

**Phân công thực thi:**

- Authn middleware xác minh identity; không coi có token là đủ quyền.
- API/PEP xác định operation và buộc chạy authorization trước side effect.
- Resource resolver lấy đối tượng từ DB trong tenant/scope đáng tin, không cho dùng thuộc tính quyền do client tự khai.
- PDP kết hợp policy RBAC/ABAC/ACL có ngữ nghĩa rõ và trả effect/obligations.
- Domain service kiểm tra các bất biến nghiệp vụ, áp dụng nghĩa vụ, bảo đảm state không đổi giữa check và commit khi có yêu cầu.
- Repository lọc tenant/scope và hỗ trợ transaction/version guard; tránh bypass từ job nội bộ.
- Audit ghi request/decision/outcome đúng sự thật, bảo vệ log khỏi sửa/xóa trái phép.

### 7.1. Ví dụ TypeScript cho cập nhật metadata

Đoạn mã sau là **pseudocode** cho cách gắn subject, action và resource ở server. Các hàm/kiểu được đặt tên minh họa, cần thay bằng implementation cụ thể:

```ts
type TrustedPrincipal = {
  id: string;
  activeTenantId: string;
  identityIssuer: string;
  sessionAssurance: string;
};

type AuthzInput = {
  subject: { type: "user"; id: string; tenantId: string };
  action: "document:update_metadata";
  resource: {
    type: "document";
    id: string;
    tenantId: string;
    projectId: string;
    ownerId: string;
    status: string;
    authzRevision: number;
  };
  context: { sessionAssurance: string; requestedFields: string[] };
};

async function updateDocumentMetadata(
  principal: TrustedPrincipal,
  documentId: string,
  patch: { title?: string; description?: string }
): Promise<void> {
  // principal do middleware xác thực tạo; tenant đã được xác minh.
  const doc = await documents.findInTenant({
    id: documentId,
    tenantId: principal.activeTenantId
  });
  if (!doc) throw new NotFound();

  // Field ownerId/tenantId/status không nằm trong action này.
  const requestedFields = validateMetadataPatch(patch);
  const input: AuthzInput = {
    subject: {
      type: "user",
      id: principal.id,
      tenantId: principal.activeTenantId
    },
    action: "document:update_metadata",
    resource: {
      type: "document",
      id: doc.id,
      tenantId: doc.tenantId,
      projectId: doc.projectId,
      ownerId: doc.ownerId,
      status: doc.status,
      authzRevision: doc.authzRevision
    },
    context: {
      sessionAssurance: principal.sessionAssurance,
      requestedFields
    }
  };

  let decision: AuthzDecision;
  try {
    decision = await authorization.evaluate(input);
  } catch {
    // PDP lỗi, thiếu facts hoặc trả response invalid không phải Permit.
    throw new AuthorizationUnavailable();
  }
  if (decision.effect === "Indeterminate") {
    throw new AuthorizationUnavailable();
  }
  if (decision.effect !== "Permit") throw new Forbidden();

  await obligations.requireSatisfiedBeforeCommit(
    decision.obligations, input
  );
  await database.transaction(async (tx) => {
    const current = await tx.documents.requireForUpdate(
      doc.id, principal.activeTenantId
    );
    await authzConsistency.requireStillValid(input, decision, current, tx);
    await tx.documents.updateMetadata(current.id, patch);
    await tx.audit.append({
      eventType: "document.metadata_updated",
      actorId: principal.id,
      tenantId: current.tenantId,
      documentId: current.id,
      action: input.action,
      decisionId: decision.decisionId
    });
  });
}
```

**Điểm cần kiểm chứng trong triển khai thật:**

- Hàm `validateMetadataPatch` chỉ cho phép trường thuộc `document:update_metadata`; nếu thay `ownerId` phải đi qua action riêng.
- `requireForUpdate` và `authzConsistency.requireStillValid` phải bảo đảm điều kiện quyền/thu hồi theo consistency contract; locking resource không tự bảo vệ được việc role/policy của subject thay đổi bên ngoài transaction.
- Nếu audit là obligation bắt buộc trước commit, event phải được lưu bền vững tương thích với transaction hoặc qua cơ chế outbox được thiết kế đúng; không coi `console.log` là audit.
- Khi API có tenant-switching, `principal.activeTenantId` phải là kết quả của bước kiểm tra membership, không chỉ trường từ token hay URL.
- Không phải mọi endpoint đều cần gọi PDP từ cùng một lớp; quan trọng là **không có đường thực thi được bảo vệ nào bỏ qua enforcement**.

### 7.2. Cẩn trọng với owner transfer và role grant

Một endpoint cập nhật thành viên:

```ts
// Sai: action quá rộng, không xét role được cấp.
await authorize(actor, "member:update", targetUserId);
await roleAssignments.grant(targetUserId, requestedRole);

// Khái niệm đúng:
await authorize(actor, "role_assignment:grant", {
  targetUserId,
  requestedRole,
  tenantId: authoritativeTenantId,
  scopeType,
  scopeId
});
```

Để tránh leo thang quyền, policy phải xét **actor có quyền cấp chính role đó tại scope đó hay không**, có được self-grant không, có vi phạm separation of duties hay không, và có đòi approval bổ sung không. Kiểm tra `tenant_admin` chỉ bằng tên role không đủ.

## 8. Production traceability: Mỗi action phải có điểm kiểm tra và bằng chứng

Checklist production không nên dừng ở tài liệu định nghĩa. Mỗi action cần liên hệ tới đường gọi, nơi thực thi, test và audit.

Ví dụ **bảng trách nhiệm**:

| Action | Resource resolver | Enforcement | Negative test tối thiểu | Audit |
| --- | --- | --- | --- | --- |
| `document:read` | Document trong tenant | Document service/PEP | User ở project khác | Decision + read outcome theo policy |
| `document:update_metadata` | Document + status | PEP + transaction | Viewer hoặc locked document | Update attempt/commit |
| `document:transfer_ownership` | Document + current/new owner | Service chuyên biệt | Editor tự chuyển owner ngoài quyền | Owner change actor/target |
| `report:export` | Reports từng item | API + worker | Batch có 1 report trái quyền | Job + item decisions + file outcome |
| `report:download` | Job/file + tenant/owner | Download PEP | User khác tải URL/artifact | Download decision/outcome |
| `role_assignment:grant` | Role/target/scope/tenant | Authz admin service | Self-grant owner | Grant attempt/result |
| `policy:activate` | Policy + revision/impact | Policy control plane | Tenant admin sửa platform guardrail | Approval, revision, digest |
| `audit:query` | Log partition/tenant | Audit service + data filter | Tenant A đọc log B | Query denied/allowed metadata |

Các cột nên bổ sung **owner**, mức độ rủi ro, policy revision, đường code/endpoint liên quan và trạng thái kiểm thử thực tế trong artifact nội bộ của dự án. Đội phát triển không được đánh dấu “đã định nghĩa” nếu chỉ có tên action trong policy nhưng không có enforcement tương ứng.

### 8.1. Mô hình coverage

Một yêu cầu production hữu ích:

```text
ProtectedOperation {
  operation_id
  entry_points[]
  action
  resource_type
  authoritative_resource_resolver
  trusted_subject_source
  context_sources[]
  policy_owner
  enforcement_owner
  test_ids[]
  audit_event_types[]
}
```

**Gate:** không release nếu có protected operation chưa có mapping `subject–action–resource` hoặc không chứng minh được đường từ chối ngăn side effect. Với route đọc dữ liệu không yêu cầu đăng nhập (nội dung công khai), cũng cần **quyết định public access được khai báo rõ** và test, thay vì xem thiếu guard là mặc định public.

### 8.2. API, GraphQL, queue và scheduled jobs

Cùng một thao tác có thể đi qua nhiều entry point:

```text
HTTP DELETE /documents/doc_8
GraphQL mutation { deleteDocument(id: "doc_8") }
Queue message: DeleteDocument { id: "doc_8" }
Scheduled retention cleanup for doc_8
```

Các đường có thể có **chủ thể và mục đích khác nhau**. Một scheduled cleanup được cấp service policy hẹp, còn request người dùng cần quyền `document:delete` trên object cụ thể. Cả hai vẫn phải có action, resource và context được xác định — không mặc nhiên dùng “backend internal” làm lý do bỏ qua kiểm tra.

## 9. Kiểm thử điều kiện subject–resource–action trước production

### 9.1. Ma trận positive và negative

| ID | Subject | Action | Resource/context | Kỳ vọng |
| --- | --- | --- | --- | --- |
| P01 | Viewer `p_alpha` | `document:read` | `doc_a` thuộc `p_alpha` | Permit nếu không có guardrail khác |
| N01 | Viewer `p_alpha` | `document:update_metadata` | Cùng tài liệu | Deny |
| N02 | Editor `p_alpha` | `document:read` | `doc_b` thuộc `p_beta` | Deny nếu không có grant |
| N03 | Tenant admin `t_red` | `document:read` | `doc_c` thuộc `t_blue` | Deny |
| N04 | Editor `p_alpha` | `document:update_metadata` | `doc_locked` | Deny nếu policy chỉ cho draft |
| N05 | Project admin | `role_assignment:grant` | Target là mình, role `tenant_owner` | Deny |
| N06 | User có session | Unknown action | Resource bất kỳ | Không Permit |
| N07 | User có quyền | `document:delete` | Resource ID bị thay bằng ID khác | Không xóa resource khác |
| N08 | Analyst | `report:export` | Batch trộn report ngoài quyền | Không xuất item cấm |
| N09 | Export worker | `report:download` | File của user khác | Deny khi không có grant |
| N10 | Auditor `t_red` | `audit:query` | Event thuộc `t_blue` | Deny |
| N11 | User hợp lệ | `document:read` | Resource thuộc tính bảo mật thiếu | Không Permit |
| N12 | User hợp lệ | `document:update_metadata` | PDP timeout/invalid response | Không action |
| N13 | User có Permit | `report:export` | Masking/audit obligation lỗi | Không công bố file nhạy cảm |
| N14 | User bị revoke | `document:update_metadata` | `ALLOW` cache cũ | Không vượt cam kết revoke |

Các kỳ vọng phụ thuộc policy cụ thể; nếu sản phẩm cho phép cross-project/tenant bằng một delegation tường minh, phải test cả điều kiện của delegation, không biến ngoại lệ thành quyền phổ thông.

### 9.2. Unit test decision và integration test side effect

Ví dụ pseudo-test TypeScript:

```ts
test("role được cấp ở project A không dùng cho project B", async () => {
  const { alice, docA, docB, api, db } =
    await fixtures.editorInProjectAOnly();

  const ok = await api.updateDocument(alice, docA.id, { title: "Allowed" });
  expect(ok.status).toBe(200);

  const before = await db.documents.get(docB.id);
  const denied = await api.updateDocument(alice, docB.id, { title: "Wrong" });

  expect([403, 404]).toContain(denied.status);
  expect(await db.documents.get(docB.id)).toEqual(before);
});

test("unknown action không được dùng fallback allow", async () => {
  const actor = fixtures.authenticatedUser();
  await expect(
    policyGateway.authorizeOperation(actor, "unknown:new_operation", "doc_7")
  ).rejects.toThrow();
});

test("worker không dùng service role vượt delegation", async () => {
  const { user, job, worker, storage } =
    await fixtures.exportJobWithUnauthorizedItem();
  await worker.run(job.id);

  expect(await storage.exportContainsUnauthorizedItem(job.id)).toBe(false);
  expect(await fixtures.wasActorContextBound(job.id, user.id)).toBe(true);
});
```

Các helper là mã giả minh họa, không đại diện cho một framework. Trong test thật cần setup actor, membership, tenant, project, resource và policy rõ ràng, kiểm tra **body/file trả về, trạng thái DB và audit**, không chỉ HTTP status. Mock PDP đơn thuần không chứng minh API đã gắn đúng `subject`, `resource`, `action` trong production.

### 9.3. Fault injection và test nguồn dữ kiện

Cần thử khi:

- Authenticated principal không có tenant membership tương ứng.
- User ID trùng cục bộ giữa hai identity issuer hoặc tenant.
- Resource `tenantId`, `ownerId` hoặc `classification` thiếu/khác với body.
- Role/ACL thay đổi trong khoảng giữa authorize và commit (TOCTOU).
- PDP/PIP lỗi, response `Indeterminate`, `NotApplicable` hoặc sai schema.
- Cache key không chứa action, tenant, resource revision hoặc context quan trọng.
- Queue message bị thay tenant/actor/role hoặc replay.
- Endpoint mới có operation chưa đăng ký action.
- Policy trả `Permit` cùng obligation chưa có handler tương thích.

Kiểm thử phải xác nhận không có đường `catch => Permit` hoặc “Không biết action thì dùng quyền read” và không có side effect bị cấm.

## 10. Audit: Ghi đúng thành phần nào đã được đánh giá

Một sự kiện phân quyền có thể ghi:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req_814",
  "occurred_at": "2026-11-28T08:00:00Z",
  "subject_ref": "user:u_42",
  "tenant_id": "t_red",
  "action": "document:update_metadata",
  "resource_type": "document",
  "resource_ref": "doc_7",
  "decision": "Deny",
  "reason_code": "RESOURCE_LOCKED",
  "policy_revision": "v17",
  "decision_id": "dec_19",
  "enforcement_outcome": "blocked",
  "source_service": "document-api"
}
```

Event cần đủ để đối chiếu **ai – làm gì – với tài nguyên nào – ở tenant/scope nào – theo policy nào – có thực hiện không**. Tuy nhiên:

- Không log raw access/refresh token, cookie, password, private key hoặc dữ liệu cá nhân không cần thiết.
- `Permit` chỉ là quyết định; `queued`, `executed`, `failed` và `rolled_back` là các trạng thái thực thi khác nhau.
- Có thể ghi resource reference đã giảm thiểu hoặc pseudonymized ID theo chính sách bảo mật.
- Audit log cũng phải phân quyền đọc theo tenant, bảo vệ khỏi sửa/xóa hoặc chỉnh retention trái phép.
- Tín hiệu cảnh báo gồm Deny lặp trên nhiều ID, role grant bất thường, truy cập chéo tenant, hành động không có decision và bất đồng giữa PDP và PEP.

Một hệ thống có log rất đẹp nhưng tiếp tục xử lý `Deny` **vẫn không đạt production checklist**.

## 11. Quản lý lifecycle và thay đổi schema sau khi phát hành

Subject, resource và action contract cần ổn định nhưng vẫn có thể thay đổi có kiểm soát. Khi thêm action `document:share_external`:

1. Cập nhật action registry, owner, tài liệu quyền và kiểu request/response.
2. Xác định resource cùng parent/tenant/owner, thuộc tính ABAC và nguồn thẩm quyền.
3. Định nghĩa subject được phép, role/scope, MFA và obligations.
4. Thêm positive/negative tests (bao gồm tenant, project, classification và đường share/downstream).
5. Chạy differential test policy `base` so với `candidate`, đặc biệt `Deny → Permit`.
6. Bảo vệ workflow phê duyệt policy mở quyền và test expectation.
7. Build artifact có revision/digest; CD chỉ triển khai bản đã test/phê duyệt.
8. Audit activation, kiểm tra runtime revision và có rollback tới bản **được phép**.

**Không** sửa action string ở code mà để policy cũ không biết action, rồi viết fallback “action chưa biết → permit”. Nếu triển khai rolling upgrade, cần thiết kế khả năng tương thích và cơ chế từ chối có kiểm soát đối với action mới cho đến khi cả policy và PEP hỗ trợ.

### 11.1. Ownership và quyết định go/no-go

Một phiếu rà soát production nên ghi:

| Hạng mục | Owner thường gặp | Bằng chứng đạt |
| --- | --- | --- |
| Subject contract | IAM/AuthN team | Mapping principal/issuer, scope, trusted source |
| Resource model | Domain/data owner | Schema, tenant/parent relation, resolver và test |
| Action catalog | API/domain owner | Registry, route/service/job mapping và version |
| Policy decision | Security/policy owner | Matrix, combining/guardrail, regression diff |
| Enforcement | Service owner | PEP integration tests, side effect negative tests |
| Worker/delegation | Platform/worker owner | Actor+service identity binding, delegated scope tests |
| Audit | Security/operations owner | Event schema, integrity, alert và quyền đọc log |
| Release | CI/CD/release owner | Required checks, artifact digest, rollback plan |

Một hạng mục không đạt cần có **owner, rủi ro, kế hoạch khắc phục và quyết định release có thẩm quyền**, không được đánh dấu “đã xong” chỉ vì không xảy ra lỗi trong thử nghiệm thủ công.

## 12. Tình huống thực hành: Kiểm tra hợp đồng trước go-live

Ứng dụng giả định có:

```text
t_red: p_alpha, p_beta
t_blue: p_gamma

u_viewer: project_viewer trên t_red/p_alpha
u_editor: project_editor trên t_red/p_alpha
u_mgr: được cấp project_viewer cho người khác tại p_alpha

doc_1: t_red/p_alpha, status=draft, owner=u_editor
doc_2: t_red/p_beta,  status=draft, owner khác
doc_3: t_blue/p_gamma, status=restricted

Endpoints:
GET    /documents/{id}
PATCH  /documents/{id}
POST   /exports
POST   /role-assignments
```

Code review phát hiện bốn đoạn sau:

```ts
// 1. Đọc doc theo ID nhưng chỉ kiểm tra user đã login.
if (session.userId) return db.documents.findById(documentId);

// 2. Patch bất kỳ field nào nếu có project_editor.
if (roles.includes("project_editor")) return db.documents.patch(id, body);

// 3. Export worker tin tenant và actor từ queue body.
await exportAll(message.documentIds, message.tenantId, serviceCredential);

// 4. Cấp role bằng quyền member:invite.
await authorize(actor, "member:invite", projectId);
await grants.add(targetUserId, roleId, tenantId);
```

### Câu hỏi

1. Với mỗi đoạn, xác định **subject, action, resource, context** còn thiếu hoặc chưa đáng tin.
2. Đề xuất action taxonomy thích hợp, kể cả `document:transfer_ownership` và `role_assignment:grant`.
3. Thiết kế một negative test cho vượt project, một cho vượt tenant, một cho self-grant, một cho worker confused deputy.
4. Liệt kê bằng chứng cần có để release owner xác nhận mục checklist này đã đạt.

### Gợi ý đáp án

**Đoạn 1:** Có session không đủ quyền `document:read`. Phải resolve document có tenant, project, owner rồi kiểm tra ACL/RBAC/ABAC. Test `u_viewer` đọc `doc_2` hoặc `doc_3` phải không lộ nội dung.

**Đoạn 2:** Role `project_editor` thiếu scope và action quá rộng. Cần `document:update_metadata` cho title/description, action riêng cho owner transfer/delete/share; kiểm tra resource thuộc `p_alpha` và `status=draft`. Test sửa `doc_2`/locked bị chặn, DB không đổi.

**Đoạn 3:** Worker cần cả actor gốc và workload identity, job/grant có scope đã được server xác minh; không tin tenant/ID do message tự khai. Test trộn `doc_1` và `doc_3` trong export, xác nhận file không chứa dữ liệu tenant khác.

**Đoạn 4:** `member:invite` không chứng minh có quyền cấp role cụ thể. Kiểm tra `role_assignment:grant` trên role đích, target, scope và tenant, cùng self-grant/approval. Test `u_mgr` tự cấp `tenant_owner` phải Deny và không thêm assignment.

**Bằng chứng go-live:** action registry; subject/tenant/role provenance; resource resolver/schema; traceability endpoint→PEP; ma trận test và kết quả chạy; policy diff/approval; audit contract; owner ký nhận. Nếu một đường batch, worker hoặc admin API vẫn bỏ kiểm tra, mục này **chưa hoàn thành**.

## 13. Checklist production tổng hợp

Sử dụng checklist cuối bài như một **gate kiểm tra**, không chỉ là danh sách khuyến nghị:

### Subject

- [ ] Có định nghĩa subject type, ID namespace/issuer, trusted source, session và tenant membership.
- [ ] Tách authenticated identity khỏi authorized permission; role có scope/tenant rõ.
- [ ] Với service-to-service/worker, có actor gốc, executing principal và delegation đáng tin.
- [ ] Không lấy `isAdmin`, `roles`, `subjectId` từ body/header client làm sự thật về quyền.

### Resource

- [ ] Có resource type và ID canonical, parent/owner/tenant authoritative, classification/status khi cần.
- [ ] Create/list/search/count/export/batch/download có resource model và filter quyền đúng.
- [ ] Không dùng ID khó đoán, kiểm tra UI hoặc gateway login thay thế object authorization.
- [ ] Có chiến lược consistency khi resource/ACL/role thay đổi giữa check và commit.

### Action

- [ ] Mỗi protected operation có action registry và owner; tên không mơ hồ.
- [ ] Tách read/update/delete/export/share/grant/revoke/approve/activate phù hợp mức rủi ro.
- [ ] Endpoint/GraphQL/job/service được ánh xạ đúng action, không có unknown-action fallback Permit.
- [ ] Action cấp quyền quản trị xét role đích, target, scope và quy tắc tự cấp.

### Enforcement và test

- [ ] PEP dùng subject/action/resource/context tin cậy và chỉ tiếp tục khi có `Permit` hợp lệ.
- [ ] `Deny`, `NotApplicable` cuối, `Indeterminate`, lỗi PDP/PIP và missing facts không gây side effect.
- [ ] Obligations như MFA, masking, audit, approval được thực thi, không chỉ ghi ra từ PDP.
- [ ] Positive/negative tests bao phủ khác project, khác tenant, resource khác, worker, revoke, cache stale và batch.
- [ ] Integration tests kiểm tra DB, response body, file xuất và audit, không chỉ status code.

### Vận hành

- [ ] Audit ghi actor, action, resource, tenant, policy revision, effect và outcome có khả năng đối chiếu.
- [ ] Có owner và versioning cho subject/resource/action contract, change review và regression CI.
- [ ] Có release gate, bản policy đã test, monitoring, incident response và rollback có kiểm soát.
- [ ] Bất kỳ ngoại lệ production nào đều có tài liệu chấp nhận rủi ro và người phê duyệt có thẩm quyền.

## 14. Ghi nhớ

Trước production, **“đã định nghĩa subject resource action”** có nghĩa là mỗi luồng nhạy cảm đều trả lời được **ai đang hành động, hành động chính xác là gì, tác động lên đối tượng nào và trong tenant/scope/ngữ cảnh nào** — với dữ liệu đáng tin, hợp đồng nhất quán và điểm thực thi không thể bị bỏ qua. RBAC, ABAC và ACL chỉ đưa ra quyết định đúng khi các thành phần đầu vào này được xác định đúng. Chứng cứ hoàn thành không chỉ là bảng thuật ngữ: cần **action catalog, resource resolver, identity provenance, mapping endpoint→PEP, ma trận kiểm thử âm tính, audit và xác nhận chủ sở hữu**. Nếu một đường xử lý phải suy đoán chủ thể, tài nguyên hoặc hành động, hoặc biến một kết quả không chắc chắn thành `Permit`, hệ thống **chưa đạt checklist phân quyền production**.
