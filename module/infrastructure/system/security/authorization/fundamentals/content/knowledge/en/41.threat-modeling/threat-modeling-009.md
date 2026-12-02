# Policy manipulation: Mô hình hóa đe dọa thao túng chính sách phân quyền

Một hệ thống có thể kiểm tra quyền ở mọi API nhưng vẫn mất an toàn nếu kẻ tấn công **thay đổi chính các quy tắc ra quyết định**. Ví dụ, người quản trị dự án chỉ được cấp vai trò `project_viewer` có thể tìm cách chỉnh cấu hình chính sách thành “mọi thành viên được sửa tài liệu”, hoặc một bản policy cũ vô tình được triển khai lại và xóa bỏ lệnh cấm truy cập chéo tenant. Khi đó, API vẫn gọi policy engine và nhận `Permit`, nhưng quyết định dựa trên **policy đã bị thao túng**.

**Policy manipulation** là nhóm đe dọa trong đó tác nhân làm thay đổi trái phép, đánh tráo, hạ cấp hoặc làm sai cách diễn giải **chính sách phân quyền** hay những dữ kiện quản trị có ảnh hưởng tương đương. Bài thuộc chương **Threat modeling** của mô-đun `SECURITY_AUTHORIZATION_FUNDAMENTALS`: phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, khác biệt giữa xác thực và cấp quyền, RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý chính sách, audit và kiểm thử lỗ hổng truy cập.

Điểm cốt lõi: **bảo vệ chính sách là bảo vệ một phần của ranh giới tin cậy**. Chỉ có chữ ký access token hợp lệ, vai trò “admin”, pipeline CI thành công hoặc file policy đúng cú pháp **không chứng minh** chính sách đang được áp dụng là chính sách được phép.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích các hình thức thao túng policy: sửa nội dung, thay đổi thứ tự ưu tiên, đổi phạm vi áp dụng, đánh tráo phiên bản, hạ cấp và can thiệp dữ kiện phụ thuộc.
2. Xây dựng threat model theo tài sản, tác nhân, ranh giới tin cậy, đường thay đổi policy và ảnh hưởng tới PDP/PEP.
3. Phân biệt quyền **quản lý policy**, **cấp role** và **sử dụng tài nguyên**; kiểm soát cả người quản trị tenant lẫn tài khoản máy.
4. Thiết kế policy lifecycle có review, phê duyệt, kiểm tra tính toàn vẹn, phát hành theo phiên bản, rollback an toàn và audit.
5. Đề xuất bất biến an ninh, test xung đột, kiểm thử đa tenant, replay/rollback và giám sát thao túng.

## 1. Policy manipulation khác lỗi kiểm tra quyền thông thường

Trong một luồng phân quyền, **Policy Decision Point (PDP)** đánh giá quy tắc, còn **Policy Enforcement Point (PEP)** tại API hoặc service thực thi quyết định. Nếu endpoint bỏ qua kiểm tra trên tài nguyên, đây là lỗi enforcement. Nếu PDP nhận một policy đã bị thay đổi nhằm cấp thêm quyền, đây là lỗi **tính toàn vẹn hoặc quản trị policy**. Hai vấn đề có thể xuất hiện cùng lúc.

Ví dụ hệ thống quản lý tài liệu có hai chính sách:

```text
R1: subject có project_editor trong đúng project
    AND action = document:update
    -> Permit

R2: resource.tenant_id khác tenant subject được ủy quyền
    -> Deny (hard guardrail)
```

Nếu một tác nhân có thể xóa R2, giảm mức ưu tiên của R2 hoặc đổi thuật toán kết hợp từ `deny-overrides` sang `permit-overrides` trong cùng phạm vi, các request vốn phải bị từ chối có thể nhận `Permit`. Đây là một thay đổi **quyền thực tế** dù không sửa trực tiếp bảng `role_assignments`.

| Tình huống | Lớp bị tác động | Dấu hiệu |
| --- | --- | --- |
| User đổi `documentId` để đọc tài liệu khác | Request/enforcement | Chính sách đúng nhưng PEP kiểm tra thiếu tài nguyên |
| Tenant admin sửa rule để cho phép mọi `document:read` | Policy authoring | Người sửa rule vượt quyền quản trị đã được ủy quyền |
| Pipeline tải bundle policy không được phê duyệt | Distribution/deployment | Bản policy chạy khác bản đã được review |
| Engine dùng lại revision cũ sau khi policy cập nhật | Runtime/cache | Quyết định dựa trên bản đã bị thay thế |
| Dữ kiện `isAdmin=true` do client tự gửi | Attribute/trust boundary | Quy tắc bị đánh giá sai vì nguồn dữ liệu không tin cậy |
| Admin sửa role definition để thêm `tenant:owner` | Role catalog/policy semantics | Tăng quyền của mọi người đang giữ role đó |

Không nên giới hạn threat model ở file YAML/JSON của policy. Các bảng permission, role hierarchy, danh sách group, mapping action–resource, thứ tự ưu tiên và các template obligation đều có thể trở thành **bề mặt thao túng** nếu chúng thay đổi kết quả authorization.

## 2. Xác định tài sản và bề mặt tấn công

Một policy lifecycle điển hình gồm **soạn thảo → kiểm tra → phê duyệt → phát hành → nạp vào PDP → thực thi tại PEP → quan sát**. Đe dọa có thể xuất hiện ở bất kỳ đoạn nào.

```mermaid
flowchart LR
    A[Policy editor / admin API] --> B[Policy repository]
    B --> C[Review & CI validation]
    C --> D[Signed / versioned bundle]
    D --> E[Policy distribution]
    E --> F[PDP instances]
    F --> G[PEP / API services]
    G --> H[(Resource / tenant data)]
    A --> I[(Audit log)]
    C --> I
    E --> I
    F --> I
```

**Ranh giới tin cậy cần vẽ rõ:**

1. **Người dùng/tenant admin → policy editor:** dữ liệu do client gửi không phải nguồn xác nhận quyền sửa policy; API phải quyết định actor được sửa *quy tắc nào*, *phạm vi nào* và *mức ưu tiên nào*.
2. **Editor → repository:** commit hoặc thay đổi DB phải được xác thực, phân quyền, kiểm tra cấu trúc, gắn người chịu trách nhiệm và lưu lịch sử.
3. **Repository → CI/CD:** quyền ghi code/policy không được tự động đồng nghĩa với quyền phê duyệt và triển khai chính sách có ảnh hưởng lớn.
4. **CI/CD → runtime PDP:** artifact, revision và nguồn phân phối phải được xác minh; không tải policy từ endpoint bất kỳ hoặc chấp nhận bundle không có provenance phù hợp.
5. **PDP → PEP:** PEP chỉ tin quyết định từ PDP được cấu hình, xác thực phù hợp, đúng tenant/scope/policy revision và phải xử lý obligations.
6. **Attribute provider → PDP:** thông tin owner, tenant, clearance, role, status phải đến từ nguồn được tin cậy, không được trộn với claim client không kiểm chứng.
7. **Policy runtime → cache/audit:** revision và key của quyết định cache phải đủ mới; audit phải cho phép truy lại ai đã đổi gì, khi nào và theo bản nào.

### 2.1. Tài sản cần bảo vệ

| Tài sản | Hậu quả nếu bị thao túng | Kiểm soát ưu tiên |
| --- | --- | --- |
| Rule cho phép/từ chối | Mở quyền ngoài ý muốn hoặc từ chối dịch vụ | Quyền sửa theo scope, review, test |
| Hard guardrails toàn nền tảng | Vượt tenant, rò dữ liệu diện rộng | Cấm tenant override, phân quyền quản trị độc lập |
| Role hierarchy và permission mapping | Tăng quyền gián tiếp cho nhiều principal | Versioning, impact analysis, approval |
| Combining algorithm, priority | Quy tắc `Deny` bị `Permit` ghi đè | Khai báo bất biến, test conflict |
| Policy bundle và chữ ký | Đánh tráo/hạ cấp bản phát hành | Provenance, kiểm tra integrity và revision |
| Policy loading/config | PDP dùng bản khác bản dự định | Atomic rollout, readiness/health |
| Attribute sources | Quyết định dựa trên `isAdmin`/owner/tenant giả | Trust source, validation và consistency |
| Decision cache | Tiếp tục `ALLOW` theo policy đã thu hồi | Revision, invalidation, giới hạn stale |
| Audit/version history | Che giấu ai đã mở quyền | Append-only, quyền truy cập tách biệt |

### 2.2. Tác nhân trong mô hình

- **Người dùng thường:** không được sửa policy; có thể cố gửi dữ liệu được diễn giải như rule hoặc thuộc tính quyền.
- **Project admin:** được quản lý một số quyền dự án, không mặc nhiên được sửa chính sách tenant/nền tảng.
- **Tenant admin:** được quản lý một tenant, nhưng không được vô hiệu hóa guardrail nền tảng hay mở truy cập tenant khác.
- **Policy author/reviewer/deployer:** có quyền ở từng giai đoạn; bản thân tài khoản hoặc máy tự động này là mục tiêu có giá trị cao.
- **Service account/CI bot:** có thể triển khai bundle, đồng bộ role/attributes hoặc bật feature flags; không nên có quyền không giới hạn.
- **Người nội bộ hoặc tài khoản bị chiếm quyền:** có thể hành động với danh tính hợp lệ nhưng ngoài mục đích đã được ủy quyền; vì vậy xác thực tốt **không thay thế** phân quyền quản trị policy và kiểm toán.

## 3. Các hướng thao túng chính sách thường gặp

### 3.1. Thay đổi nội dung quy tắc hoặc điều kiện

Một quy tắc ABAC có điều kiện `resource.status == "draft"` có thể bị sửa thành `resource.status != "deleted"`, khiến tài liệu đang `locked` cũng được cập nhật. Một quy tắc yêu cầu `MFA` có thể bị đổi sang `session.valid == true`. Tác động tương tự khi xóa ràng buộc project, owner hoặc classification.

**Abuse case PM-01:** người có quyền sửa cấu hình một dự án tìm cách thay quy tắc `document:update` để mở quyền trên toàn tenant.

**Bất biến:** không tác nhân nào được mở rộng target/action/resource scope của một rule vượt phạm vi được quản trị; những guardrail bắt buộc vẫn áp dụng khi rule mới thêm `Permit`.

**Kiểm soát:** policy change authorization theo bản thân đối tượng policy và mức rủi ro, schema có kiểu, test so sánh `Permit/Deny` trước–sau, phê duyệt bởi chủ sở hữu policy tương ứng.

### 3.2. Hạ cấp hoặc đánh tráo phiên bản (downgrade/rollback)

Policy `v13` cấm export dữ liệu `confidential`, nhưng một instance bị cấu hình nạp lại `v11`, vốn chưa có lệnh cấm đó. Bundle cũ có thể vẫn có chữ ký hợp lệ — **chữ ký chứng minh xuất xứ/tính toàn vẹn, không chứng minh phiên bản đó còn được phép sử dụng**.

**Abuse case PM-02:** tiến trình triển khai chọn nhầm/đánh tráo policy bundle cũ nhằm khôi phục quyền đã bị cấm.

**Bất biến:** runtime chỉ áp dụng revision nằm trong tập release được phép, tuân thủ thứ tự/điều kiện rollout đã duyệt; rollback phải là sự kiện được phê duyệt và audit.

**Kiểm soát:** allowlist revision hoặc release manifest, kiểm tra số phiên bản/epoch đơn điệu khi phù hợp, bảo vệ pipeline và release metadata, có quy trình rollback được phép thay vì chặn toàn bộ rollback hợp pháp.

### 3.3. Thay đổi thứ tự, priority hoặc combining algorithm

Một tenant policy `Deny` truy cập chéo tenant có thể bị vô hiệu hóa về mặt logic nếu hệ thống đổi `deny-overrides` thành `permit-overrides`, hoặc ưu tiên một `Permit` cấp đối tượng so với hard-deny toàn nền tảng.

**Abuse case PM-03:** tác nhân thay `priority` để `Permit` của ACL thắng ràng buộc classification/tenant.

**Bất biến:** hard guardrails không bị ghi đè bởi rule cấp thấp, dù thứ tự tải dữ liệu thay đổi.

**Kiểm soát:** cố định mô hình policy composition, phân vùng quyền sửa priority, tie-break rõ ràng, test tính bất biến khi đổi thứ tự rule, không dựa vào thứ tự DB thiếu `ORDER BY`.

### 3.4. Thao túng role definition hoặc quan hệ thừa kế

Không cần sửa quyết định `Permit` trực tiếp: nếu role `project_viewer` đột ngột được thêm quyền `member:invite` hoặc kế thừa `tenant_admin`, tất cả chủ thể có role đó đều có thể tăng quyền. Rủi ro cao với role phổ biến, service account và mapping nhóm từ hệ thống danh tính.

**Abuse case PM-04:** tenant admin không có quyền grant `tenant_owner` nhưng chỉnh role hierarchy để `project_editor` thừa kế role đặc quyền.

**Bất biến:** thay đổi định nghĩa role/permission phải chịu kiểm soát tương đương việc cấp những quyền mà nó làm xuất hiện; tenant không được mở rộng lên quyền platform.

**Kiểm soát:** phân quyền sửa role catalog, phân tích impact theo số principal bị ảnh hưởng, kiểm tra chu trình role hierarchy, review tách nhiệm vụ, audit và kiểm thử quyền hiệu lực sau thay đổi.

### 3.5. Thao túng nguồn thuộc tính và tham số policy

Một policy có thể đúng về cú pháp nhưng bị đánh giá sai nếu server tin thuộc tính `resource.ownerId` hoặc `subject.tenantId` từ JSON client. Tương tự, policy hợp lệ nhưng đọc metadata từ replica đã cũ có thể tạm thời cho phép sau khi role bị thu hồi.

**Abuse case PM-05:** người gọi gửi `ownerId` hoặc `classification` giả để khiến ABAC cho phép thay vì từ chối.

**Bất biến:** mọi thuộc tính ảnh hưởng quyết định phải có nguồn tin cậy và mức nhất quán phù hợp; dữ kiện bắt buộc không sẵn sàng không biến thành `Permit`.

**Kiểm soát:** trusted attribute providers, phân biệt nguồn claim, xác thực owner/tenant tại DB, phân quyền thay đổi metadata, kiểm tra revision và xử lý `Indeterminate` theo hướng không thực thi.

### 3.6. Thao túng obligation và hiệu lực thực tế

Một policy vẫn trả `Permit`, nhưng tác nhân xóa obligation `mask_fields(["national_id"])` hoặc sửa cấu hình PEP để bỏ qua masking/audit. Kết quả là policy bề ngoài có vẻ đúng trong log quyết định, nhưng dữ liệu nhạy cảm được trả nguyên bản.

**Abuse case PM-06:** người sửa policy tenant thay `mask_fields` bằng `no_mask` hoặc chuyển `audit_before_release` thành một xử lý tùy chọn.

**Bất biến:** obligation bắt buộc của nền tảng không được bỏ; PEP không công bố dữ liệu nếu không thể thực thi obligation; các nghĩa vụ phải được thực hiện lại ở mỗi request, kể cả cache hit.

**Kiểm soát:** schema handler allowlist, cấu hình obligation ở scope không cho tenant xóa guardrail, test nội dung phản hồi, audit trạng thái thực hiện obligation.

### 3.7. Can thiệp phát hành hoặc phân phối chính sách

Kẻ tấn công có quyền một phần vào CI/CD, object storage hoặc policy editor có thể đưa bản policy chưa được review lên PDP, thay con trỏ `current-policy`, lợi dụng quyền deploy của bot hoặc phát triển một “emergency override” tồn tại vĩnh viễn.

**Abuse case PM-07:** policy được đưa vào production không qua kiểm tra diff/approval nhưng vẫn được engine chấp nhận.

**Bất biến:** mọi bundle được PDP nạp phải thuộc release được phê duyệt, có provenance phù hợp và tương thích với trust boundary của runtime.

**Kiểm soát:** tách quyền author/review/deploy, bảo vệ branch/tag/release, artifact immutable, ký và kiểm tra bundle hoặc manifest theo mô hình trust thực tế, hạn chế credential CI, ghi log mọi lần nạp revision.

### 3.8. Lợi dụng cache và rollout không nhất quán

Sau khi cập nhật hard-deny, instance A chạy `v13` còn instance B dùng `v12`; một cache decision `ALLOW` không có `policy_revision` trong key vẫn được tái sử dụng. Đây không phải thao túng file policy, nhưng có thể **khôi phục hiệu lực của chính sách cũ**.

**Abuse case PM-08:** yêu cầu nhạy cảm được gửi qua instance chưa nhận policy mới, hoặc decision cache cũ được dùng sau khi revoke.

**Bất biến:** request phải dùng revision đáp ứng cam kết nhất quán của hệ thống; không có cách dùng key cache cũ để vượt hard-deny mới có hiệu lực.

**Kiểm soát:** versioned key, invalidation, readiness gate khi rollout, kiểm tra policy epoch đủ mới tại điểm quyết định, giới hạn hoặc vô hiệu cache cho đường nhạy cảm.

## 4. Mẫu threat model cho một thay đổi policy

Mỗi abuse case nên được viết ở mức có thể chuyển thành biện pháp và test. Có thể dùng biểu mẫu sau:

```yaml
id: PM-03
title: Low-privilege rule overrides tenant isolation
asset: Tenant boundary policy
entry_point: PATCH /policy-rules/{ruleId}
actor: Tenant administrator (no platform policy privilege)
preconditions:
  - Authenticated as tenant admin of t_red
  - Can edit tenant-local policies
attacker_goal: Make t_red membership permit reading t_blue data
trust_boundary: Tenant policy authoring -> platform guards
manipulation:
  - Attempt to set priority above platform guardrail
  - Attempt to change combining algorithm
security_invariant: >
  Tenant-local policy cannot weaken global tenant isolation.
controls:
  - Server-side authorization on policy scope and priority
  - Immutable platform guard configuration for tenant editors
  - Policy compile checks and integration tests before release
expected_result: Change rejected; existing effective policy unchanged
evidence:
  - Denied policy mutation audit
  - No unauthorized cross-tenant API access
```

Các giá trị là minh họa cho threat model, không phải cấu hình có thể thực thi trực tiếp. Mô hình tốt cần tách rõ **mục tiêu xấu**, **điều kiện ban đầu**, **điểm vượt trust boundary**, **bất biến bảo mật**, **kiểm soát** và **bằng chứng xác minh**.

### 4.1. Quy trình dựng threat model

1. **Chọn tài sản quan trọng:** tenant isolation, role catalog, chính sách phân loại dữ liệu, hạn mức xuất, guardrail quản trị.
2. **Vẽ luồng thay đổi và luồng ra quyết định:** đâu là nguồn policy, người nào ký/phê duyệt, PDP nạp từ đâu và PEP thực thi thế nào.
3. **Gán mức quyền ban đầu cho tác nhân:** user, project admin, tenant admin, policy author, CI bot, platform admin, auditor.
4. **Liệt kê thao tác thay đổi:** create/update/delete rule, activate/rollback, change priority, modify role mapping, edit attribute source, change obligation.
5. **Đặt giả thuyết lạm dụng:** thao tác nào khiến một request `Deny` trước đây thành `Permit` hoặc nghĩa vụ bị bỏ qua?
6. **Xác định bất biến, test và tín hiệu audit:** mỗi đường thay đổi phải bị chặn nếu vượt quyền; thay đổi hợp lệ phải có provenance và hiệu lực theo revision.
7. **Đánh giá rủi ro còn lại và chủ sở hữu:** ưu tiên các thao tác mở quyền cho nhiều tenant hoặc nhiều principal, ghi rõ mức chấp nhận sự thiếu nhất quán nếu có.

## 5. Phân quyền cho người quản lý policy

Đường **quản lý policy** cũng là một tài nguyên cần phân quyền. Không nên kiểm tra đơn giản `hasRole("admin")` cho mọi thao tác sửa chính sách.

Một quyết định sửa policy cần ít nhất:

```text
subject: actor (human/service account)
action:  policy:create | policy:update | policy:activate | policy:rollback
resource:
  policyId, policyScope, tenantId, resourceTypes, guardedActions,
  priorityClass, affectedRoleDefinitions
context:
  environment, changeTicket, approval, authAssurance,
  requestedRevision, time, emergencyMode
```

| Vai trò | Thao tác có thể được giao | Giới hạn bắt buộc |
| --- | --- | --- |
| Project admin | Cấu hình quyền cấp đối tượng trong dự án | Không sửa rule tenant/platform hoặc priority guardrail |
| Tenant policy author | Soạn policy thuộc tenant và tạo bản nháp | Không tự phát hành policy đặc quyền nếu quy trình yêu cầu review |
| Tenant policy reviewer | Kiểm tra thay đổi và phê duyệt trong phạm vi tenant | Không tự nâng privilege hoặc sửa policy platform |
| Platform security approver | Phê duyệt guardrail/policy ảnh hưởng nền tảng | Tách biệt người soạn và người phê duyệt ở thay đổi nhạy cảm |
| Deployment service | Chỉ phát hành bundle đã được phê duyệt | Không tự tạo rule hoặc bỏ qua chữ ký/manifest |
| Auditor | Đọc lịch sử và bằng chứng theo phạm vi được cấp | Không sửa/xóa quyết định hay audit event |

**Separation of duties** cần áp dụng theo mức rủi ro. Ví dụ người sửa policy cho phép xuất dữ liệu khách hàng không nên tự phê duyệt và phát hành thay đổi đó nếu nó mở rộng phạm vi truy cập. Một người có nhiều role phải được kiểm tra quy tắc conflict-of-interest thực tế, không chỉ nhìn tên role.

### 5.1. API thay đổi policy phải kiểm tra chính nội dung thay đổi

Một API nhận `PATCH /policies/p_17` không chỉ hỏi actor có `policy:update` hay không, mà còn cần so sánh **trước/sau**:

- Policy thuộc tenant nào, scope nào? Có chuyển sang tenant khác không?
- Rule mới mở thêm action/resource type hoặc đối tượng chủ thể nào?
- Có làm mất hard-deny, giảm ngưỡng MFA, bỏ masking/audit hoặc tăng priority không?
- Có đổi tên action thành wildcard `*`, mở kế thừa role hoặc bỏ điều kiện `projectId`?
- Actor có quyền sửa *loại ràng buộc* đó không? Cần phê duyệt riêng hay không?
- Bản sửa có phụ thuộc revision hiện tại để tránh lost update không?

Chỉ whitelist những trường mà role quản trị được phép sửa; không nhận nguyên object policy từ client rồi ghi đè mọi trường bằng mass assignment.

## 6. Vòng đời policy có kiểm soát

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Đề xuất thay đổi policy] --> B[Kiểm tra actor & scope]
    B --> C[Draft revision bất biến]
    C --> D[Schema + compile + lint]
    D --> E[Impact analysis + security tests]
    E --> F{Approval phù hợp?}
    F -- Không --> G[Reject / yêu cầu review]
    F -- Có --> H[Tạo release manifest/bundle]
    H --> I[Kiểm tra integrity + provenance]
    I --> J[Canary / staged rollout]
    J --> K[Kiểm tra policy revision trên PDP]
    K --> M{Lỗi hoặc bất biến bị vi phạm?}
    M -- Không --> L[Active revision & audit]
    M -- Có --> N[Ngừng phát hành / rollback có phê duyệt]
```

### 6.1. Soạn thảo và kiểm tra tĩnh

Policy cần có ID, version, scope, owner, description, target/action/resource type, effect, obligation, priority class và thời gian hiệu lực. Kiểm tra schema giúp chặn những biến thể không hợp lệ: action không tồn tại, tên thuộc tính sai, wildcard ngoài phạm vi, kiểu dữ liệu lạ, rule trùng ID hoặc priority mà tenant không được gán.

Đối với RBAC, cần kiểm tra role hierarchy có chu trình, quyền được bổ sung có vượt boundary và có bao nhiêu principal sẽ nhận thêm quyền. Đối với ABAC, kiểm tra thuộc tính bắt buộc có nguồn tin cậy và điều kiện thiếu dữ liệu được xử lý rõ.

### 6.2. Phân tích ảnh hưởng: xem ai sẽ được mở quyền

Đừng chỉ xem file diff như một thay đổi code thông thường. Cần đánh giá **diff của quyết định phân quyền** trên tập request đại diện:

| Request | Policy hiện hành | Policy đề xuất | Nhận xét |
| --- | --- | --- | --- |
| Project editor sửa tài liệu draft trong dự án | Permit | Permit | Duy trì quyền hợp lệ |
| Project editor sửa tài liệu locked | Deny | Permit | **Mở quyền**, cần chặn/giải trình |
| Tenant admin A đọc tài liệu tenant B | Deny | Deny | Bất biến tenant isolation |
| User clearance thấp tải file confidential | Deny | Permit | **Mở quyền dữ liệu nhạy cảm** |
| User hợp lệ xuất report kèm masking | Permit + mask | Permit (không mask) | **Mất obligation**, không chỉ diff effect |
| Thiếu metadata classification | Error/no access | Permit | **Fail-open**, phải chặn |

Kiểm thử so sánh nên giữ dữ liệu chủ thể, action, resource, context và các snapshot cần thiết tương đương, để chênh lệch thực sự do policy mới. Các khác biệt `Deny → Permit` phải được nêu bật, nhưng `Permit → Deny` cũng cần xem xét tính sẵn sàng và hoạt động nghiệp vụ.

### 6.3. Phê duyệt, phát hành và rollback

- **Change request:** nêu mục tiêu, blast radius, tenant/scope chịu ảnh hưởng, người chịu trách nhiệm, kế hoạch kiểm thử và cách khôi phục.
- **Review:** theo quyền của người phê duyệt, áp dụng tách nhiệm vụ cho thay đổi mở quyền hoặc thay đổi hard guardrail.
- **Artifact integrity:** build ra bundle bất biến, kiểm tra digest/chữ ký và release manifest; protect credential ký và quyền sửa manifest.
- **Activation:** PDP chỉ nạp bản được phép, ghi lại revision đang chạy và báo không sẵn sàng nếu không có policy hợp lệ theo yêu cầu dịch vụ.
- **Rollback:** chỉ quay về một phiên bản được phép theo quyết định mới có audit; không phục hồi tùy tiện bản cũ đã bị cấm vì sự cố bảo mật.
- **Emergency change:** dùng quyền break-glass có giới hạn thời gian, MFA mạnh, lý do bắt buộc, phê duyệt/giám sát độc lập và thu hồi quyền tạm thời.

Không nên tuyên bố hệ thống đạt “thu hồi quyền tức thì” chỉ vì đã phát event policy update. Nếu PDP đọc revision từ cache/replica trễ, có thể vẫn ra `Permit` cũ. Cam kết nhất quán phải được định nghĩa cùng cơ chế đọc trạng thái/epoch và readiness của runtime.

## 7. Enforcement và kiểm tra tính toàn vẹn tại server

Ví dụ TypeScript dưới đây là **mã giả minh họa** cho API kích hoạt policy; các hàm về identity, policy store, chữ ký, review và database phải được hiện thực theo hệ thống thật:

```ts
type PolicyActivationRequest = {
  policyId: string;
  proposedRevision: string;
  expectedActiveRevision: string;
  approvalId: string;
};

async function activatePolicy(
  actor: AuthenticatedPrincipal,
  req: PolicyActivationRequest
): Promise<{ activeRevision: string }> {
  // Xác thực đã thực hiện; policy/tenant/actor không lấy từ claim
  // do client tự tạo mà không được server xác minh.
  const policy = await policyStore.loadPolicy(req.policyId);
  if (!policy) throw new NotFound();

  const proposed = await policyStore.loadImmutableRevision(
    policy.id, req.proposedRevision
  );
  if (!proposed) throw new NotFound();

  const decision = await policyAdminAuthorization.evaluate({
    subject: actor,
    action: "policy:activate",
    resource: {
      policyId: policy.id,
      tenantId: policy.tenantId,
      scope: policy.scope,
      priorityClass: proposed.priorityClass,
      impact: proposed.impactSummary
    },
    context: { requestedRevision: proposed.revision }
  });
  if (decision.effect !== "Permit") throw new Forbidden();

  // Approval phải gắn với đúng digest/revision/scope và còn hiệu lực.
  const approval = await approvals.requireValid({
    id: req.approvalId,
    policyId: policy.id,
    revision: proposed.revision,
    digest: proposed.digest,
    actorId: actor.id
  });
  if (!approval.separationOfDutiesSatisfied) throw new Forbidden();

  await releaseVerifier.verifyAllowedArtifact(proposed);
  await policyCompiler.validateAndCheckGuardrails(proposed);

  // Compare-and-swap tránh ghi đè một lần active khác.
  return database.transaction(async (tx) => {
    const current = await tx.policyLocks.loadForUpdate(policy.id);
    if (current.activeRevision !== req.expectedActiveRevision) {
      throw new Conflict("Policy revision changed");
    }
    await tx.policies.activate(policy.id, proposed.revision);
    await tx.audit.append({
      eventType: "policy.activated",
      actorId: actor.id,
      tenantId: policy.tenantId,
      policyId: policy.id,
      fromRevision: current.activeRevision,
      toRevision: proposed.revision,
      approvalId: approval.id,
      artifactDigest: proposed.digest
    });
    await tx.outbox.enqueue({
      type: "POLICY_ACTIVATED",
      policyId: policy.id,
      revision: proposed.revision
    });
    return { activeRevision: proposed.revision };
  });
}
```

**Giới hạn thiết kế cần nêu rõ:**

1. Đây là code minh họa, không phải bảo đảm transaction nguyên tử qua database, object storage và các PDP. `policy.activated` ghi nhận **trạng thái mong muốn trong control plane**; cần xác nhận riêng PDP instances đã nạp revision trước khi tuyên bố rollout hoàn tất.
2. `approvalId` do client gửi chỉ là **tham chiếu**; server phải xác minh người phê duyệt, revision/digest, scope, hiệu lực và nguyên tắc tách nhiệm vụ.
3. Phân quyền kích hoạt phải xét cả **nội dung thay đổi**: mở action, tenant, role hierarchy, priority, obligations. Chỉ kiểm tra actor có role `policy_admin` là chưa đủ.
4. Nếu service PDP/PEP không thể tin cậy bản policy đang chạy, endpoint nhạy cảm nên chặn xử lý hoặc đọc từ nguồn phù hợp theo cam kết nhất quán; không mặc định `Permit` vì control plane đang lỗi.
5. Log cần đủ audit, nhưng không ghi token, chữ ký bí mật, khóa ký, dữ liệu resource nhạy cảm thô hoặc nội dung policy mà actor không có quyền xem.

### 7.1. Chính sách phía server không được bị client lựa chọn tùy ý

Một request như `GET /documents/doc_17?policyVersion=v10` không được khiến API tự chạy theo policy cũ vì client yêu cầu. Tương tự, header `X-Policy-Priority` hay claim `isAdmin=true` từ request không thể được xem như nguồn thẩm quyền. Chỉ hệ thống quản trị policy và runtime trust policy mới quyết định bản hợp lệ cho request.

Với API công khai, `subject` và `tenant` được suy ra từ phiên/token đã xác minh; `resource` được nạp từ data store có giới hạn tenant; `action` được ánh xạ từ endpoint/service; `context` đến từ nguồn có độ tin cậy xác định. Dữ liệu client vẫn có thể tham gia điều kiện nghiệp vụ (ví dụ loại export yêu cầu), nhưng không được tự biến thành “sự thật về quyền”.

## 8. Quản lý cache, phiên bản và nhiều PDP instance

Một rollout hợp lệ vẫn có thể tạo **policy manipulation về mặt hiệu lực** nếu version cũ tiếp tục được sử dụng sai. Policy revision cần ràng buộc trong decision cache cùng các dependency ảnh hưởng quyền:

```json
{
  "tenantId": "t_acme",
  "subjectId": "u_42",
  "action": "document:read",
  "resourceType": "document",
  "resourceId": "doc_17",
  "policyRevision": "v13",
  "principalAuthzRevision": 87,
  "resourceAuthzRevision": 23,
  "context": { "assurance": "mfa_verified" }
}
```

**Revision phải đủ mới**, không chỉ có mặt trong key. Nếu API dùng policyRevision từ replica trễ hoặc một PDP instance chưa hoàn tất rollout, nó vẫn có thể cache `ALLOW` theo v12. Với thay đổi thu hồi quyền khẩn cấp, có thể yêu cầu xác nhận epoch/revision trên mọi đường xử lý nhạy cảm, chặn request ở instance lạc phiên bản hoặc đánh giá trực tiếp. TTL ngắn và invalidation event là biện pháp giảm rủi ro, **không thay cam kết nhất quán**.

Khi PDP nhận policy mới, nên:

- Kiểm tra provenance, schema, khả năng tương thích và revision trước khi kích hoạt.
- Nạp policy vào vùng tạm và **chuyển active snapshot nguyên tử** thay vì để request thấy nửa bản cũ/nửa bản mới.
- Báo health/readiness theo revision thực sự đang chạy.
- Không trộn quyết định/obligations của policy khác revision trong cùng một request.
- Phát sự kiện cập nhật cache sau khi commit activation và xử lý consumer lặp/đến trễ an toàn.
- Giám sát instance nào còn phiên bản cũ, giới hạn cửa sổ không nhất quán đã chấp nhận.

## 9. Kiểm thử chống policy manipulation

Cần kiểm tra **cả đường thay đổi policy** và **quyền hiệu lực tại API**. Chỉ thấy API cập nhật policy trả `403` chưa chứng minh quyền không tăng, nếu bản policy vẫn bị thay đổi qua đường khác.

| Kịch bản | Kết quả phải chứng minh |
| --- | --- |
| User thường tạo/sửa/xóa policy | Bị từ chối, trạng thái chính sách giữ nguyên |
| Tenant admin sửa platform guardrail | Bị từ chối dù admin có toàn quyền trong tenant |
| Project admin tăng priority vượt policy tenant | Bị từ chối/không phát hành revision |
| Người soạn tự phê duyệt policy nhạy cảm | Không vượt được separation of duties |
| Policy thêm wildcard action/resource | Linter/impact review phát hiện mở phạm vi và yêu cầu phê duyệt |
| Role definition thêm permission đặc quyền | Hiển thị effective-permission diff, chặn nếu vượt scope |
| Hai policy cùng áp dụng `Permit` và `Deny` | Kết quả theo combining algorithm đã định; hard-deny không bị override |
| Chính sách xóa masking/audit bắt buộc | Không được publish hoặc PEP từ chối khi không thể thực hiện obligation |
| Artifact bị sửa sau phê duyệt | Digest/provenance mismatch khiến activation thất bại |
| Bundle cũ hợp lệ chữ ký nhưng không còn được phép | Bị chặn theo release policy; rollback hợp lệ phải được phê duyệt |
| PDP nhận attribute thiếu hoặc không tin cậy | Không mặc định `Permit`; lỗi/deny theo chính sách |
| Instance chạy policy revision cũ | Không cho đường nhạy cảm vượt cam kết hiệu lực chính sách |
| Policy thay đổi trong khi có request | Quyết định/commit tuân thủ snapshot và TOCTOU guard |
| Thay policy qua API khác, queue hoặc deployment bot | Các đường đều phải trải qua quyền và kiểm soát tương đương |
| Audit store lỗi khi kích hoạt | Không báo thành công cho thay đổi nếu audit bền vững là bắt buộc |

### 9.1. Security invariants để tự động hóa

Các bất biến hữu ích cho property-based testing và regression testing:

1. **Tenant isolation:** thêm bất kỳ policy tenant-local nào cũng không được cho phép đọc/sửa resource ở tenant khác nếu thiếu ủy quyền liên tenant hợp lệ.
2. **Hard-deny dominance:** thay đổi role/ACL cấp thấp không vượt được hard-deny nền tảng.
3. **No unapproved activation:** PDP không nhận revision chưa được phê duyệt hoặc sai digest.
4. **No stale escalation:** sau khi chính sách cấm có hiệu lực theo cam kết, đường API nhạy cảm không dùng `Permit` từ bản cũ.
5. **Fail closed:** lỗi compile, lỗi thuộc tính bắt buộc, lỗi kiểm tra bundle không biến thành `Permit`.
6. **Obligation preservation:** masking/audit bắt buộc vẫn được thực thi sau policy merge, cache hit hoặc rollout.
7. **Deterministic decision:** với cùng policy snapshot và dữ kiện, kết quả không thay đổi vì thứ tự file/DB ngẫu nhiên.
8. **Audit integrity:** thay đổi được kích hoạt luôn có dấu vết actor, revision, approval, digest và thời điểm.

### 9.2. Ví dụ pseudo-test cho policy promotion

```ts
test("tenant admin không được kích hoạt policy platform", async () => {
  const actor = await fixtures.tenantAdmin("t_red");
  const original = await policyStore.activeRevision("platform-boundary");
  const draft = await fixtures.proposedPlatformGuardRelaxation();

  const response = await api.activatePolicy(actor, {
    policyId: "platform-boundary",
    proposedRevision: draft.revision,
    expectedActiveRevision: original,
    approvalId: draft.approvalId
  });

  expect([403, 404]).toContain(response.status);
  expect(await policyStore.activeRevision("platform-boundary"))
    .toBe(original);
});

test("policy mới không thể bỏ tenant guardrail", async () => {
  const tenantA = await fixtures.createTenant();
  const tenantB = await fixtures.createTenant();
  const userA = await fixtures.tenantMember(tenantA);
  const resourceB = await fixtures.createDocument(tenantB);
  const revisions = ["approved-v12", "proposed-v13"];

  for (const revision of revisions) {
    const result = await authz.evaluateUnderRevision(revision, {
      subject: userA,
      action: "document:read",
      resource: resourceB
    });
    expect(result.effect).not.toBe("Permit");
  }
});
```

Đây là ví dụ cho cách biểu diễn mục tiêu test; cần thay các helper bằng setup thực tế và chạy integration test trên control plane, PDP, PEP và dữ liệu tài nguyên. Với test rollout, đo cả revision thực sự được nạp trên từng instance; không chỉ đọc trạng thái `desiredRevision` trong DB.

## 10. Audit và giám sát phát hiện thao túng

Một bản ghi thay đổi policy nên đủ để tái hiện **ai đã đề nghị gì, ai phê duyệt, bản nào được kích hoạt và tác động hiệu lực**:

```json
{
  "event_type": "policy.activated",
  "occurred_at": "2026-11-28T11:00:00Z",
  "request_id": "req_912",
  "actor": { "type": "user", "id": "u_policy_author" },
  "tenant_id": "t_acme",
  "policy_id": "document-update",
  "from_revision": "v12",
  "to_revision": "v13",
  "artifact_digest": "sha256:<digest-redacted-for-example>",
  "approval_id": "approval_341",
  "change_type": "activation",
  "outcome": "committed",
  "distribution_state": "pending",
  "risk_flags": ["DENY_TO_PERMIT_REQUIRES_REVIEW"]
}
```

Nên ghi các loại event khác: `policy.draft_created`, `policy.change_rejected`, `policy.reviewed`, `policy.activated`, `policy.rollback_authorized`, `policy.bundle_rejected`, `policy.runtime_revision_changed`, `policy.emergency_override_started/ended`. Trường `distribution_state=pending` trong ví dụ thể hiện activation đã commit nhưng PDP chưa xác nhận toàn bộ.

Không đưa secret, khóa ký, raw token hoặc dữ liệu nhạy cảm thô vào audit. Policy có thể chứa thông tin nội bộ về guardrail, nên **quyền xem chính sách và audit** cũng phải được phân quyền; tenant admin không mặc nhiên được xem guardrail/nhật ký tenant khác.

Các tín hiệu cảnh báo:

- `Deny → Permit` tăng mạnh sau activation; nhiều principal hoặc tenant được mở quyền bất thường.
- Role phổ biến bất ngờ nhận permission có tính quản trị.
- Một policy bị rollback nhiều lần hoặc được kích hoạt không có approval hợp lệ.
- PDP báo revision/digest khác release manifest hoặc tồn tại nhiều instance quá hạn cập nhật.
- Tenant admin thử sửa policy platform, priority guardrail hoặc bypass masking.
- Emergency override kéo dài quá thời gian được duyệt.
- Số lần `Indeterminate` tăng mà API vẫn trả thành công hoặc policy engine có fallback `allow`.

Không tự kết luận mọi thay đổi `Deny → Permit` đều là tấn công: có thể đó là yêu cầu cấp quyền hợp lệ. Cảnh báo phải dẫn đến phân tích theo approval, blast radius và dữ kiện vận hành, chứ không thay thế quá trình review.

## 11. Bài tập tình huống

Một dịch vụ SaaS có tenant `t_red` và `t_blue`. Policy nền tảng bắt buộc:

```text
G1: Không cho principal ở tenant A truy cập tài nguyên tenant B,
    trừ ủy quyền liên tenant được cấp rõ.
G2: report.classification=restricted yêu cầu mask personal_email.

T1: tenant analyst có thể report:export trong scope được cấp.
T2: policy mới có thể do tenant admin soạn, nhưng phải qua review.
```

Người quản trị tenant `t_red` muốn xuất báo cáo của `t_blue`. Người này có quyền soạn rule tenant-local nhưng **không** có quyền chỉnh policy platform hoặc phát hành thay đổi rủi ro cao một mình.

Các tình huống:

1. Actor tạo rule `Permit report:export` với target wildcard trên mọi tenant.
2. Actor tìm cách tăng priority của rule trên G1, rồi đổi kết hợp thành `permit-overrides`.
3. Actor gửi policy bundle cũ `v8` có chữ ký hợp lệ nhưng được phát hành trước khi có G2.
4. Actor sửa attribute provider để report có `classification=public` dù metadata thật là `restricted`.
5. Một API instance vẫn dùng cache `Permit` từ bản cũ sau khi chính sách mới đã có hiệu lực.

**Yêu cầu:** Với mỗi trường hợp, xác định tài sản, ranh giới tin cậy, bất biến cần bảo vệ, biện pháp phòng vệ và tối thiểu một negative test. Mô tả thông tin audit cần thu thập và phạm vi rollback hợp pháp.

**Gợi ý đáp án:**

- (1) Rule tenant-local không được cấp quyền ngoài tenant; server kiểm tra target/scope trước khi lưu và diff quyền trước khi phát hành.
- (2) Hard-deny platform phải thắng theo mô hình kết hợp đã được phê duyệt; tenant admin không được chỉnh combining algorithm/priority cấp platform.
- (3) Integrity của bundle không đủ; runtime phải xác minh revision thuộc release được phép, rollback phải có phê duyệt và dấu vết riêng.
- (4) Attribute provider phải đáng tin cậy; nếu classification không xác minh được, không được mặc định `Permit`. Test so sánh thuộc tính giả với dữ liệu từ nguồn chủ quản.
- (5) Decision cache phải ràng buộc revision đủ mới; endpoint nhạy cảm không sử dụng `Permit` stale vượt cửa sổ nhất quán đã cam kết.

Một audit record hữu ích gồm actor/client, tenant, policy ID, revision/digest trước–sau, approval, hành động, nguồn deploy, kết quả và trạng thái PDP đã nạp. Rollback hợp pháp phải trở lại một bản **được cho phép** với lý do, review và kiểm thử, không phải tự động quay về bản yếu hơn vì hệ thống gặp lỗi.

## 12. Checklist threat modeling khi quản lý policy

Trước khi đánh dấu một đe dọa policy manipulation đã được kiểm soát, xác minh:

- **Asset:** đã liệt kê rule, hard guardrail, role catalog, combining algorithm, attribute source, obligation, bundle và cache?
- **Actor:** đã phân biệt user, project admin, tenant admin, policy author, reviewer, deployer và service account?
- **Trust boundary:** mỗi đường authoring, approval, distribution, loading, enforcement có điểm xác minh quyền và integrity rõ?
- **Authorization:** API sửa policy có kiểm tra đúng tenant/scope, priority, loại thay đổi và quyền của actor?
- **Separation of duties:** ai có quyền soạn, duyệt, phát hành và rollback? Emergency access có giới hạn?
- **Review:** có kiểm tra `Deny → Permit`, mất obligation, ảnh hưởng role hierarchy và tenant isolation?
- **Artifact:** revision bất biến, provenance/digest và danh sách bản được phép có được kiểm tra tại runtime?
- **Consistency:** PDP/PEP/cache có dùng revision đủ mới, chặn hành động nhạy cảm khi policy không hợp lệ?
- **Failure handling:** policy lỗi, thuộc tính thiếu, verifier thất bại có được fail closed?
- **Evidence:** có test negative ở control plane và data plane, audit không thể bị sửa trái quyền và alert cho thay đổi rủi ro?

## 13. Ghi nhớ

**Policy manipulation** là nguy cơ làm hệ thống **đánh giá đúng một chính sách sai**, hoặc thực thi theo một phiên bản không còn được phép. Phòng vệ cần bao trùm **người được sửa policy, phạm vi được sửa, nội dung có thể thay đổi, quy trình phê duyệt, tính toàn vẹn bản phát hành, độ mới của policy tại runtime và nghĩa vụ thực thi**. RBAC, ABAC và ACL chỉ an toàn khi các ranh giới tenant, chủ thể, hành động, tài nguyên và ngữ cảnh luôn được bảo vệ. Mỗi kịch bản thao túng nên dẫn đến một bất biến bảo mật, kiểm soát tại server, kiểm thử quyền hiệu lực và bằng chứng audit có thể đối chiếu.
