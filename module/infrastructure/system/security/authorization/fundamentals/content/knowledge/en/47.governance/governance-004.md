# Access review: rà soát và xác nhận lại quyền truy cập

**Access review** (rà soát quyền truy cập, còn gọi là *access recertification* trong nhiều chương trình quản trị) là quá trình xem xét quyền mà một chủ thể đang có, xác định quyền nào còn cần thiết và hợp lệ, rồi **giữ, điều chỉnh hoặc thu hồi** theo quyết định có trách nhiệm và bằng chứng kiểm chứng. Access review giúp ngăn việc quyền được tích lũy theo thời gian khi người dùng đổi vị trí, dự án kết thúc, tài nguyên thay đổi chủ sở hữu hoặc service account không còn được sử dụng.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, một quyết định cấp quyền phụ thuộc **subject – action – resource – context**. Vì vậy, rà soát chỉ nhìn vào tên role là chưa đủ. Cần hiểu quyền **hiệu lực** (effective access) sau khi xét RBAC, ABAC, group lồng nhau, quyền cấp trực tiếp cho đối tượng, chính sách deny, tình trạng phiên, quan hệ tenant và điều kiện ngữ cảnh. Access review thuộc **Governance**: nó tạo quy trình quản lý ai phải giải trình và sửa các quyền; việc cho phép hay từ chối request thực tế vẫn phải được thực thi ở server.

Ví dụ, `user-42` từng là `editor` của `tenant-a` và có quyền xuất báo cáo. Sau khi chuyển sang nhóm hỗ trợ khách hàng, người này chỉ cần quyền `report:read` với một tập báo cáo được duyệt. Nếu role `editor` cũ chưa thu hồi, tài khoản vẫn có thể sửa tài liệu hoặc xuất dữ liệu theo quyền cũ. Một access review có hiệu quả phải nhận diện grant đó, xác nhận lý do giữ hoặc thu hồi, thực thi thay đổi và chứng minh rằng endpoint sau đó **từ chối** các hành động không còn được phép.

## 1. Phân biệt access review với những hoạt động liên quan

| Hoạt động | Câu hỏi chính | Kết quả |
| --- | --- | --- |
| **Authentication** | Ai đang gửi request? Credential/session có hợp lệ? | Principal đã xác thực hoặc từ chối xác thực |
| **Authorization** | Principal có được làm hành động này trên tài nguyên này, trong tenant/ngữ cảnh này? | Allow/Deny tại thời điểm request |
| **Access request/approval** | Có nên cấp một quyền mới cho chủ thể? | Quyết định phê duyệt và grant phù hợp |
| **Access review/recertification** | Các quyền **đang tồn tại** có còn cần, đúng và chấp nhận được? | Keep/Modify/Revoke, remediation và bằng chứng |
| **Audit** | Ai đã làm gì, lúc nào, dựa trên bằng chứng nào? | Bản ghi có thể truy vết để kiểm tra |
| **Access monitoring** | Có dấu hiệu sử dụng quyền bất thường hoặc vi phạm policy không? | Alert, điều tra, incident hoặc review ngoài lịch |

Access review không thay thế authorization runtime. Một reviewer có thể xác nhận “người này được đọc báo cáo”, nhưng backend vẫn phải xác thực phiên, kiểm `tenant_id`, action `report:read`, trạng thái báo cáo, ACL và điều kiện ABAC trên mỗi request. Ngược lại, một policy runtime đúng nhưng không có access review có thể tiếp tục cho phép những quyền từng hợp lệ nhưng nay không còn cần thiết.

Access review cũng không đồng nghĩa với “mọi quyền đều phải hết hạn theo một mốc cố định”. Tần suất review, quyền cần rà soát và cơ chế hết hạn phụ thuộc mức rủi ro, yêu cầu nội bộ và độ nhạy của tài nguyên.

## 2. Mục tiêu quản trị và các nguyên tắc

Một đợt access review nên chứng minh được:

1. **Đúng chủ thể:** Principal là ai, còn hoạt động không, thuộc tổ chức/tenant nào, có owner chịu trách nhiệm không?
2. **Đúng hành động:** Quyền cho phép `read`, `update`, `approve`, `export`, `delete` hay quản lý quyền? Có hành động nào rộng hơn nhu cầu?
3. **Đúng tài nguyên:** Phạm vi là hệ thống, database, tài liệu, bucket, hàng đợi, hàng dữ liệu hay môi trường nào?
4. **Đúng tenant và ngữ cảnh:** Grant chỉ có hiệu lực trong tenant được phép? Có điều kiện MFA, mạng, thời gian, owner hoặc trạng thái tài nguyên?
5. **Còn cần thiết:** Có lý do nghiệp vụ, thời gian cần, cấp trên/data owner xác nhận và không có giải pháp ít quyền hơn?
6. **Thực sự được xử lý:** Quyền không cần đã bị thu hồi hoặc thu hẹp và sự thay đổi đã được kiểm tra ở nguồn hiệu lực.
7. **Có bằng chứng:** Có thể truy vết ai review, dựa trên snapshot/version nào, khi nào ra quyết định và kết quả đã được xác minh chưa?

Các nguyên tắc xuyên suốt:

- **Least privilege:** Chỉ giữ quyền cần thiết cho nhiệm vụ; không giữ quyền dự phòng vì “có thể sẽ cần”.
- **Default deny:** Quyền không được xác minh rõ ràng không tự biến thành Allow.
- **Need-to-know và tenant isolation:** Quyền của tenant A không suy ra quyền với tenant B.
- **Separation of duties (SoD):** Người đề nghị hoặc hưởng quyền nhạy cảm không nên tự xác nhận quyền của mình khi policy yêu cầu đánh giá độc lập.
- **Ownership rõ ràng:** Mọi quyền nhạy cảm, account máy và exception cần người chịu trách nhiệm.
- **Hiệu lực thực tế:** Quyết định review phải được áp dụng và kiểm tra; chỉ ghi “Revoke” trên bảng theo dõi không làm quyền biến mất.
- **Bằng chứng phù hợp:** Không lưu credential, access token, secret hoặc dữ liệu cá nhân không cần thiết vào hồ sơ review.

## 3. Phạm vi quyền cần rà soát

Trong ứng dụng nhiều tenant, quyền có thể đến từ nhiều nơi cùng lúc:

| Nguồn quyền | Ví dụ | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Role gán trực tiếp | `user-42` có role `tenant-admin` trong `tenant-a` | Role cũ tiếp tục có hiệu lực sau khi đổi việc |
| Membership tenant | `user-42` thuộc `tenant-a` và `tenant-b` | Quyền ở tenant đã rời khỏi vẫn còn |
| Group/role inheritance | Group `finance-leads` kế thừa nhóm quyền `invoice:approve` | Reviewer không thấy quyền gián tiếp |
| Object ACL/ownership | User được chia sẻ riêng `report-99` | Không thể phát hiện bằng danh sách role |
| ABAC attributes | `department=finance`, `clearance=restricted`, tags | Thuộc tính lỗi thời làm policy tiếp tục Allow |
| Delegation/JIT | Quyền admin tạm thời có hạn | Grant không hết hạn hoặc được gia hạn không kiểm soát |
| API/service identity | Service account, workload role, bot, token máy | Không có owner và tồn tại sau khi ứng dụng dừng |
| Cloud/IAM | IAM role, bucket policy, KMS key policy, federation trust | Resource access ngoài phạm vi ứng dụng |
| Emergency/break-glass | Account khẩn cấp được quyền cao | Quyền tồn tại lâu dài mà không giám sát độc lập |
| External/cross-org sharing | Contractor, đối tác, khách hàng ngoài | Hợp đồng kết thúc nhưng account vẫn active |

Access review chỉ dựa trên giao diện “Danh sách người dùng và role” sẽ bỏ sót những grant gián tiếp. Cần có inventory hoặc báo cáo **effective entitlements** từ các nguồn cấp quyền có thẩm quyền; đồng thời ghi rõ những nguồn chưa thu thập được.

### 3.1. Grant và quyền hiệu lực không phải một

Một grant có thể mang nghĩa:

~~~text
subject=user-42
role=editor
tenant=tenant-a
source=group:project-x-editors
~~~

Nhưng quyền hiệu lực còn phụ thuộc policy:

~~~text
role(editor) -> {document:read, document:update}
resource.tenant_id == tenant-a
document.status != locked
session.mfa_level >= required_level (nếu policy yêu cầu)
~~~

Reviewer cần biết “`user-42` có thể cập nhật những loại tài liệu nào, trong tenant nào, bởi grant nào?”, không chỉ thấy chuỗi `editor`.

Ngược lại, một grant có thể đang tồn tại nhưng **bị explicit Deny chặn** hoặc chỉ áp dụng trong điều kiện không xảy ra. Vẫn cần review grant, vì một lần sửa policy sau này có thể làm quyền tiềm ẩn trở nên hiệu lực. Nên hiển thị cả grant nguồn, quyền suy ra, điều kiện, và hiệu lực tại thời điểm snapshot; tránh tuyên bố một tập quyền là toàn bộ quyền có thể phát sinh trong mọi ngữ cảnh.

### 3.2. Ví dụ đồ thị nguồn quyền

~~~mermaid
flowchart TD
    A["user-42"] --> B["Membership tenant-a"]
    B --> C["Group project-editors"]
    C --> D["Role editor"]
    D --> E["Action document:update"]
    E --> F["Policy: chỉ resource tenant-a<br/>và tài liệu chưa khóa"]
    A --> G["ACL trực tiếp: report-99:read"]
    A --> H["Temporary grant: report:export<br/>hết hạn ngày đã định"]
    F --> I["Effective access<br/>phụ thuộc resource/context"]
    G --> I
    H --> I
~~~

Một reviewer phù hợp cần thấy được cả `role editor`, ACL riêng và quyền tạm thời. Nếu chỉ thu hồi membership group nhưng giữ ACL trực tiếp, người dùng có thể vẫn đọc `report-99`. Nếu chỉ xóa ACL trong app nhưng cloud role phát signed URL dài hạn, đường truy cập trực tiếp có thể tiếp tục dùng được trong thời hạn của URL.

## 4. Thu thập dữ liệu và tạo snapshot review

Mỗi campaign nên có **scope và thời điểm chụp dữ liệu** rõ ràng, ví dụ:

~~~yaml
review:
  id: "access-review-2026-q4"
  scope:
    applications: ["document-service", "report-service"]
    tenants: ["tenant-a", "tenant-b"]
    included_access:
      - privileged_roles
      - direct_object_grants
      - tenant_memberships
      - service_accounts
  snapshot_at: "2026-11-28T00:00:00Z"
  policy_version: "policy-v12"
  action_registry_version: "actions-v7"
  owner: "access-governance-team"
  due_date: "2026-12-15"
~~~

Đây là YAML mô tả ý tưởng, không phải schema bắt buộc của một công cụ cụ thể.

Các trường có ích cho mỗi mục review:

| Trường | Ý nghĩa |
| --- | --- |
| `review_item_id` | Định danh ổn định của mục review |
| `subject_id`, `subject_type` | Người dùng, workload, bot hoặc external principal |
| `subject_status` | Active, disabled, departed, unknown |
| `tenant_id` | Phạm vi tenant; không lấy từ client không xác minh |
| `grant_source` | Role assignment, membership, group, ACL, policy, delegation |
| `action_scope` | Quyền như `report:export`, `document:update` hoặc nhóm action |
| `resource_scope` | Tài nguyên, nhãn dữ liệu, project, môi trường |
| `constraints` | ABAC conditions, expiration, MFA, owner/approval |
| `policy_version` / `snapshot_at` | Cơ sở diễn giải quyền tại thời điểm review |
| `last_used_at` (nếu có) | Tín hiệu hỗ trợ, cần hiểu độ phủ của nguồn audit |
| `reviewer` / `business_justification` | Người chịu trách nhiệm và lý do nghiệp vụ |
| `decision` / `remediation_status` | Keep, Modify, Revoke, Investigate và trạng thái xử lý |

**Chỉ số “last used” không phải bằng chứng đủ để giữ quyền.** Quyền được dùng gần đây vẫn có thể là truy cập không đúng nhiệm vụ; quyền ít dùng có thể cần cho quy trình ứng phó sự cố. Audit cũng có thể không bao phủ mọi API, batch job hoặc đường truy cập data-plane. Sử dụng lịch sử hoạt động như một tín hiệu bổ sung cùng nhu cầu nghiệp vụ và rủi ro.

### 4.1. Độ mới và thay đổi đồng thời

Snapshot mô tả quyền tại một thời điểm. Trong lúc reviewer trả lời, người dùng có thể được cấp thêm role, chuyển tenant hoặc mất tư cách thành viên. Cần quy định:

- Tại thời điểm review, item phản ánh grant version nào?
- Nếu grant đã bị xóa trước khi reviewer xử lý, trạng thái được đồng bộ thế nào?
- Nếu grant mới xuất hiện sau snapshot, sẽ được review ngoài lịch hay vào campaign tiếp theo?
- Khi ra quyết định Revoke, hệ thống có kiểm đúng grant ID/version để tránh xóa nhầm grant khác vừa được cấp?
- Khi phát hiện quyền nghiêm trọng không hợp lệ, có cần thu hồi ngay thay vì đợi campaign kết thúc?

Với quyền nhạy cảm, reviewer không được tin một bản trích xuất đã cũ mà không đối chiếu nguồn hiệu lực trước khi thực thi.

## 5. Ai phải review quyền?

Một campaign chỉ có giá trị nếu người xác nhận **hiểu cả chủ thể lẫn tài nguyên**. Các vai trò thường gặp:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Access governance owner** | Xác định scope, tiêu chí, tần suất, deadline, escalation và bằng chứng |
| **Line manager** | Xác nhận người dùng còn làm nhiệm vụ tương ứng hay không |
| **Resource/data owner** | Xác nhận người đó còn cần thao tác trên dữ liệu/tài nguyên cụ thể |
| **Tenant owner/admin được ủy quyền** | Xác nhận membership và scope của tenant mình |
| **Security/IAM reviewer** | Rà quyền đặc biệt, SoD, trust/cross-account và exception |
| **System owner** | Bảo đảm nguồn quyền, cách thực thi và khả năng thu hồi đúng |
| **Remediation operator/automation** | Gỡ hoặc thay đổi grant ở nguồn, ghi kết quả và kiểm chứng |

Không phải campaign nào cũng cần tất cả vai trò cho từng item. Có thể dùng manager review đối với quyền thông thường và data owner + security review đối với quyền export hoặc admin nhạy cảm. Quan trọng là quyền phê duyệt **được ủy quyền rõ ràng theo tenant và tài nguyên**, có cơ chế thay thế reviewer vắng mặt và tránh tự chứng nhận quyền của bản thân.

Nếu reviewer thiếu hiểu biết về hành động mà role bao gồm, giao diện cần cung cấp **permission expansion** và ví dụ hành vi thực tế. Hỏi “Giữ role `analyst`?” mà không giải thích role cho phép `report:export` dễ dẫn tới xác nhận sai.

## 6. Quy trình một access review campaign

~~~mermaid
flowchart TD
    A["Lập kế hoạch: scope, risk,<br/>owners, deadline"] --> B["Inventory + snapshot<br/>grant và effective access"]
    B --> C["Gán reviewer<br/>và giải thích quyền"]
    C --> D{"Reviewer quyết định"}
    D -->|Keep| E["Lưu lý do, owner,<br/>hạn review tiếp"]
    D -->|Modify / Revoke| F["Tạo remediation có owner/SLA"]
    D -->|Investigate| G["Làm rõ nguồn và mục đích quyền"]
    G --> D
    F --> H["Thực thi ở nguồn quyền"]
    H --> I{"Kiểm chứng effective access<br/>đã thay đổi?"}
    I -->|Không| J["Escalate / xử lý lỗi"]
    J --> H
    I -->|Có| K["Lưu evidence và hoàn tất item"]
    E --> K
    K --> L["Đối soát toàn campaign<br/>và báo cáo residual risk"]
~~~

### Bước 1: Xác định scope, tần suất và ưu tiên rủi ro

Bắt đầu từ những quyền mà việc lạm dụng có tác động lớn: tenant admin, export dữ liệu nhạy cảm, thay đổi role, cấp quyền sản xuất, break-glass, external principal và service identity không rõ owner.

Lịch review có thể theo chu kỳ và theo sự kiện. Ví dụ tổ chức có thể chọn quyền admin review thường xuyên hơn quyền xem thông thường, nhưng **không có tần suất chung đúng cho mọi hệ thống**. Các kỳ review và SLA phải được quyết định theo phân loại dữ liệu, hậu quả truy cập sai và yêu cầu chính sách áp dụng.

### Bước 2: Inventory và chuẩn hóa quyền

Lấy grant từ nguồn thực tế: role assignments, membership, group hierarchy, ACL, policy, cloud IAM, danh sách API keys/service accounts và exception. Chuẩn hóa principal ID, tenant, action/resource scope, owner, expiration và source.

Nên loại bỏ các bản ghi trùng **trong giao diện** nhưng vẫn giữ provenance: một người có quyền `document:read` qua hai role khác nhau. Nếu chỉ xóa một role, quyền có thể tiếp tục hiệu lực qua đường thứ hai.

### Bước 3: Cấp thông tin để reviewer quyết định

Mỗi item cần câu hỏi cụ thể: “Người dùng này có tiếp tục cần `report:export` trên bộ báo cáo tài chính tenant A trong công việc hiện tại không?” Hiển thị reason cho grant, owner, mức nhạy cảm và lần dùng gần nhất (nếu có và biết giới hạn).

Reviewer nên chọn quyết định có cấu trúc: **Keep, Modify, Revoke, Investigate**. Đối với quyền nhạy cảm, Keep cần lý do và thời hạn; với Modify phải chỉ rõ quyền/phạm vi mới. Không dùng “không phản hồi” làm bằng chứng quyền vẫn hợp lệ.

### Bước 4: Thực thi remediation

Review decision phải tạo công việc thay đổi thực tế trên nguồn quyền: gỡ membership, thu hẹp role/action, loại ACL, chỉnh ABAC attribute, vô hiệu hóa token, thay credential hoặc xóa trust khi hợp lệ. Xác định ai được quyền thực hiện để hạn chế reviewer trực tiếp sửa dữ liệu production tùy ý.

Đối với thay đổi có tác động rộng hoặc quyền phục vụ khẩn cấp, cần đánh giá phụ thuộc và có quy trình phối hợp; tuy vậy, quyền đã xác định gây nguy cơ truy cập trái phép phải được thu hồi theo playbook bảo mật, không chờ đến cuối campaign.

### Bước 5: Kiểm chứng quyền đã thay đổi

Không chỉ dựa vào lời xác nhận ticket “Done”. Hãy đọc lại nguồn quyền hoặc thực hiện authorization test trong môi trường/phạm vi thích hợp để xác nhận:

- Grant cần thu hồi thật sự không còn hoặc đã bị thu hẹp.
- Không còn grant khác cấp cùng quyền ngoài ý muốn.
- Runtime PDP/PEP, membership cache và policy bundle phản ánh thay đổi.
- Session, credential, signed URL hoặc token có thời hạn còn quyền truy cập theo chính sách thu hồi đã định.
- Quyền hợp lệ khác vẫn hoạt động; không vô tình từ chối toàn bộ tenant.

### Bước 6: Đóng campaign và xử lý tồn đọng

Campaign chỉ nên coi là hoàn tất khi item đã được quyết định, hành động cần thực thi được kiểm chứng hoặc ngoại lệ chưa giải quyết được công bố rõ với owner và hạn. Các item overdue, không rõ owner và remediation thất bại cần escalation.

## 7. Ma trận review thực tế cho hệ thống nhiều tenant

Giả sử một nền tảng quản lý tài liệu có ba tenant và các quyền `document:read`, `document:update`, `document:delete`, `report:export`, `membership:assign-role`. Các bản ghi sau là dữ liệu giả định:

| Principal / phạm vi | Quyền hiện tại | Tín hiệu | Quyết định gợi ý | Hành động kiểm chứng |
| --- | --- | --- | --- | --- |
| `user-42` / `tenant-a` | `editor`: read/update | Đã chuyển từ biên tập sang hỗ trợ | Modify | Gỡ role editor, cấp viewer nếu được duyệt; test update phải Deny |
| `user-42` / `tenant-b` | ACL đọc `report-99` | Dự án đã kết thúc | Revoke | Xóa ACL đúng report/tenant; test read phải Deny nếu không có grant khác |
| `user-68` / `tenant-a` | `report:export` | Nhiệm vụ phân tích vẫn còn, tài liệu nhạy cảm | Keep có điều kiện | Data owner xác nhận scope và ngày review tiếp theo |
| `svc-export` / production | Đọc nhiều bucket, account máy không có owner | Không rõ workload còn chạy | Investigate, ưu tiên cao | Xác định owner, dependency, thu hẹp IAM hoặc disable có kiểm soát |
| `emergency-admin` / production | Quyền admin khẩn cấp | Có lần dùng không có ticket | Investigate và đánh giá sự cố | Rà activity, hạn phiên, credential, người phê duyệt |
| `external-reviewer` / `tenant-c` | `document:read` | Hợp đồng đã hết hạn | Revoke | Disable membership, kiểm access token/session và lịch sử chia sẻ |

Đây là **gợi ý xử lý**, không thay thế quyết định của owner có trách nhiệm. Nếu thiếu bối cảnh, chọn Investigate với deadline và escalation rõ ràng; không tự cấp quyền mới.

Một item review nên chứa đủ granularity. “Giữ quyền editor của `user-42`” không nói rõ editor ở tenant nào, tài nguyên nào, có role inheritance, ACL hay điều kiện ABAC nào. Với hệ thống có hàng triệu bản ghi, có thể review theo nhóm grant có semantics đồng nhất, nhưng phải định nghĩa tiêu chí và phát hiện ngoại lệ cấp đối tượng.

## 8. Rà soát quyền theo RBAC, ABAC và cấp đối tượng

### 8.1. RBAC và role hierarchy

Role thường ánh xạ đến nhiều action:

~~~text
viewer  -> document:read, document:list
editor  -> viewer + document:create, document:update
manager -> editor + document:approve, report:export
admin   -> manager + membership:assign-role, policy:update
~~~

Nếu một người có role `manager`, reviewer phải thấy cả quyền kế thừa, không chỉ tên role. Khi nhóm quyền `editor` được bổ sung action mới, **những người đã có role editor cũng có thể nhận quyền mới** mà không có grant riêng. Vì vậy thay đổi role definition/action group là sự kiện cần đánh giá tác động và có thể kích hoạt review.

Một reviewer có thể chấp thuận quyền `document:update` nhưng không chấp thuận `report:export`. Khi đó cần tách role hoặc cấp quyền hẹp; giữ nguyên role manager rộng chỉ vì hệ thống khó tùy biến là một quyết định rủi ro cần được ghi nhận và cải thiện thiết kế.

### 8.2. ABAC và nguồn thuộc tính

ABAC có thể phụ thuộc `department`, `clearance`, `resource.classification`, `owner_id`, `time_window` hoặc `mfa_level`.

Trong access review, cần hỏi ai sở hữu và cập nhật các attribute này. Nếu user đổi phòng ban nhưng `department=finance` vẫn còn, người đó có thể tiếp tục khớp policy truy cập báo cáo tài chính dù không có role riêng. Review grant mà bỏ qua attribute nguồn sẽ không phát hiện được.

Một số điều kiện như giờ làm, rủi ro thiết bị hoặc MFA thay đổi theo request; không nên tuyên bố một principal “luôn có quyền” chỉ vì policy tại thời điểm review có một đường Allow. Nên ghi rõ **điều kiện để quyền có hiệu lực**.

### 8.3. Quyền cấp đối tượng và tenant

Cùng role `editor` nhưng người dùng có thể sửa `document-7` và không được sửa `document-8` vì owner, ACL hoặc trạng thái khóa khác nhau. Khi review, phải thể hiện quyền cấp đối tượng trực tiếp và phạm vi của role để không bỏ sót grant có tính ngoại lệ.

Người dùng là admin `tenant-a` **không** đương nhiên là admin `tenant-b`. Các quyền có phạm vi tenant phải được review theo từng tenant; một reviewer của tenant A không được tự chứng nhận quyền ở tenant B nếu không được ủy quyền.

## 9. Joiner – Mover – Leaver và review theo sự kiện

Access review định kỳ không nên là cơ chế duy nhất để xử lý quyền sai. Vòng đời danh tính cần được kết nối với các sự kiện:

| Sự kiện | Kiểm tra hoặc thao tác cần làm |
| --- | --- |
| **Joiner** (nhân sự/tài khoản mới) | Cấp quyền tối thiểu theo chức năng, owner, tenant, thời hạn; giữ evidence phê duyệt |
| **Mover** (chuyển nhóm/vai trò) | Xem lại toàn bộ quyền cũ và mới; không chỉ cộng thêm role |
| **Leaver** (nghỉ việc/kết thúc hợp đồng) | Vô hiệu hóa danh tính và thu hồi phiên/credential, delegation, ACL và shared access theo SLA |
| **Đổi tenant/project** | Rà membership và resource access ở cả tenant cũ và mới |
| **Policy/role definition đổi** | Xác định principal được mở rộng quyền gián tiếp qua role/action group |
| **Đổi owner hoặc classification của resource** | Kiểm tra ACL, ABAC và quyền export/share liên quan |
| **Phát hiện hành vi bất thường** | Kích hoạt review hoặc incident response theo mức độ |
| **Quyền JIT đến hạn** | Thu hồi tự động; kiểm hiệu lực, không coi hết hạn trên UI là đủ |
| **Service bị ngừng vận hành** | Thu hồi role, access key, secret, trust và quyền truy cập tài nguyên |

Quyền phát sinh trong một campaign có thể cần review bổ sung theo sự kiện. Nếu doanh nghiệp phát hiện account của người đã nghỉ vẫn active, cần xử lý ngay theo playbook, không đợi kỳ review hàng quý.

## 10. Separation of duties và quyền xung đột

Có những quyền riêng lẻ có thể hợp lý nhưng **kết hợp lại tạo rủi ro**. Đây là vấn đề *toxic permission combinations*.

| Kết hợp quyền | Rủi ro | Biện pháp |
| --- | --- | --- |
| `invoice:create` + `invoice:approve` cho cùng giao dịch | Tự tạo và tự duyệt hóa đơn | Tách người thực hiện, điều kiện `creator != approver` |
| `policy:update` + `audit:delete` | Thay đổi quyền và che giấu dấu vết | Tách trách nhiệm, lưu audit bất biến |
| `membership:assign-role` + quyền tự cấp role admin | Tự nâng quyền | Cấm self-assignment, approval độc lập |
| `report:export` + quyền chia sẻ public rộng | Phát tán dữ liệu nhạy cảm | Policy xuất và chia sẻ riêng, data owner review |
| Quyền deploy production + thay đổi guardrail IAM không review | Mở quyền hạ tầng qua pipeline | Protected environments, review độc lập, scope deployment identity |

SoD cần được đánh giá theo **effective permissions và ngữ cảnh thực tế**, không chỉ sự tồn tại của hai chuỗi action. Ví dụ người có thể tạo hóa đơn ở tenant A và duyệt hóa đơn ở tenant B không nhất thiết vi phạm quy tắc cấm tự duyệt *cùng giao dịch*, nhưng policy phải xét tenant và transaction phù hợp.

Một quyền break-glass có thể được ngoại lệ SoD cho tình huống khẩn cấp; ngoại lệ cần owner, điều kiện sử dụng, hạn, giám sát và review sau sử dụng. Không biến ngoại lệ thành quyền lâu dài không kiểm soát.

## 11. Hệ thống hỗ trợ review: automation và kiểm chứng

Automation rất hữu ích cho thu thập grant, phân công reviewer, gửi nhắc hạn, tạo ticket và thực thi revoke. Tuy nhiên, các bước nhạy cảm phải có kiểm soát phù hợp:

1. **Import từ nguồn có thẩm quyền:** Không lấy role từ claim chưa xác minh hoặc CSV tự gửi làm sự thật duy nhất.
2. **Gắn provenance và version:** Biết mỗi quyền đến từ bảng/role/group/policy nào.
3. **Định tuyến reviewer:** Theo owner của tenant, dữ liệu hoặc hệ thống, có xử lý khi owner rời tổ chức.
4. **Không tự động Keep khi quá hạn:** Overdue phải escalation; quyền rủi ro cao có thể cần hạn chế tạm thời theo chính sách đã định.
5. **Tách quyết định và thực thi:** Reviewer chọn Keep/Modify/Revoke; service có quyền hẹp mới thực hiện thay đổi.
6. **Áp dụng idempotent và kiểm version:** Thu hồi đúng grant đã review, không xóa nhầm grant mới được cấp sau snapshot.
7. **Readback sau thay đổi:** Kiểm lại effective permissions từ nguồn/quyết định runtime, nhất là khi cache hoặc group inheritance tồn tại.
8. **Log bằng chứng:** Có decision ID, reviewer, thời gian, reason và ticket/remediation ID.

Ví dụ dữ liệu một quyết định:

~~~json
{
  "review_id": "access-review-2026-q4",
  "item_id": "item-204",
  "subject_id": "user-42",
  "tenant_id": "tenant-a",
  "grant_id": "membership-role-318",
  "grant_version": 7,
  "current_role": "editor",
  "decision": "modify",
  "target_role": "viewer",
  "reason": "Chuyển sang nhóm hỗ trợ; không còn nhiệm vụ cập nhật",
  "reviewer_id": "tenant-a-data-owner",
  "decided_at": "2026-11-28T10:30:00Z",
  "remediation_status": "pending"
}
~~~

Dữ liệu chỉ minh họa; review record **không tự thay đổi quyền** cho đến khi remediation được thực hiện.

### 11.1. Pseudocode thực thi một quyết định Revoke an toàn

~~~ts
type ReviewDecision = {
  itemId: string;
  tenantId: string;
  grantId: string;
  expectedGrantVersion: number;
  action: "revoke";
};

async function applyRevocation(decision: ReviewDecision) {
  // Verify: decision được phê duyệt bởi reviewer có thẩm quyền,
  // đúng tenant và đúng grant snapshot.
  await reviewWorkflow.assertApproved(decision.itemId);

  // Repository thao tác trong transaction và giới hạn theo
  // grant ID + tenant ID + version để chống xóa nhầm grant mới.
  const removed = await grants.deleteIfVersionMatches({
    id: decision.grantId,
    tenantId: decision.tenantId,
    expectedVersion: decision.expectedGrantVersion,
  });

  if (!removed) {
    await reviewWorkflow.markNeedsReconciliation(decision.itemId);
    return; // Không đánh dấu đã hoàn thành khi dữ liệu thay đổi.
  }

  // Invalidation/distribution theo cơ chế hệ thống.
  await authorizationCache.invalidateGrant(decision.grantId);

  // Xác minh sau thay đổi: phải kiểm effective access tại nguồn
  // và cách PDP/PEP ra quyết định; grant khác có thể còn cấp quyền.
  const evidence = await authorizationVerifier.verify(decision);
  if (!evidence.passed) {
    await reviewWorkflow.markRemediationIncomplete(
      decision.itemId,
      evidence
    );
    return;
  }

  await reviewWorkflow.markVerified(decision.itemId, evidence);
}
~~~

Các interface trên là giả mã minh họa, chưa có cơ chế transaction cho hệ thống cụ thể. Trong triển khai, việc xóa grant, tạo outbox event/invalidation và ghi audit có thể cần transaction hoặc cơ chế phục hồi nhất quán. Nếu cache invalidation lỗi, không được báo thành công khi policy yêu cầu revoke tức thì. Khi quyền đến từ nhiều đường, verifier không được chỉ kiểm “grant ID đã mất”; phải xác định **quyền mục tiêu thực sự không còn hiệu lực**, hoặc chuyển item sang trạng thái cần xử lý tiếp.

## 12. Audit evidence và bảo vệ dữ liệu review

Một bộ bằng chứng có thể gồm:

- **Scope và baseline:** Campaign ID, thời điểm snapshot, hệ thống/tenant, nguồn grant, policy/action registry version.
- **Nguồn quyền và giải thích:** Principal, role/ACL/group, effective permissions, resource scope, các điều kiện.
- **Quyết định:** Reviewer có thẩm quyền, thời điểm, Keep/Modify/Revoke, lý do, expiration/exception.
- **Remediation:** Grant ID, thao tác đã thực hiện, operator/automation, ticket, thời gian.
- **Verification:** Trạng thái grant sau thay đổi, kết quả test phù hợp, cache/policy propagation và người xác nhận.
- **Tồn đọng và ngoại lệ:** Item overdue, unresolved, owner, mức rủi ro, hạn hoàn thành và kế hoạch xử lý.
- **Báo cáo tổng hợp:** Tổng mục, quyết định, tỉ lệ đã xử lý và các phát hiện ưu tiên.

Cần lưu bằng chứng có kiểm soát truy cập, retention phù hợp và cơ chế chống sửa đổi trái phép. Tránh xuất danh sách quyền nhạy cảm ra spreadsheet chia sẻ công khai. Không ghi mật khẩu, private key, access token, signed URL hoặc secret trong evidence; ghi ID tham chiếu và metadata an toàn.

**Access review có dữ liệu cá nhân** (nhân sự, account, lịch sử truy cập). Chỉ thu thập những trường cần cho quyết định, phân quyền người xem, hạn chế chia sẻ liên tenant và có quy trình xóa/lưu trữ phù hợp chính sách tổ chức.

## 13. Đo lường hiệu quả chương trình

Không nên chỉ báo cáo “100% người đã nhấn Approve”. Những metric sau phản ánh chất lượng hơn:

| Chỉ số | Cách hiểu | Giới hạn |
| --- | --- | --- |
| **Review coverage** | Phần grant/principal rủi ro trong scope đã được đưa vào campaign | Scope sai khiến coverage nhìn cao nhưng bỏ sót hệ thống |
| **Decision completion rate** | Phần item đã có quyết định hợp lệ từ reviewer được ủy quyền | Không chứng minh remediation đã thực thi |
| **Remediation completion rate** | Phần item Modify/Revoke đã thực thi và kiểm chứng | Ticket đóng chưa chắc effective access đã mất |
| **Time to revoke** | Từ lúc quyết định thu hồi/trigger tới khi quyền thực sự không còn hiệu lực | Phải tính cache/token và đường truy cập còn tồn tại |
| **Overdue critical access** | Số item quyền cao quá hạn chưa xử lý | Quan trọng hơn số overdue quyền thấp |
| **Orphan account rate** | Service/user account không có owner, hoặc người đã rời tổ chức | Phụ thuộc chất lượng inventory |
| **Privilege reduction** | Số grant/admin privileges được thu hẹp hoặc thu hồi | Không phải cứ thu hồi càng nhiều càng tốt |
| **Reviewer quality** | Tỷ lệ quyết định có lý do, đúng owner và được xác minh | Cần kiểm tra mẫu; tránh duyệt hàng loạt |
| **SoD conflicts** | Số xung đột quyền còn mở và tuổi tồn đọng | Phải xét ngữ cảnh giao dịch, tenant |

Một ví dụ metric:

~~~text
Review scope: 1.000 grant cần rà soát
Reviewer decisions hoàn tất: 920  -> completion 92%
Quyết định Modify/Revoke: 140
Đã thực thi và xác minh: 105        -> remediation completion 75%
Modify/Revoke chưa kiểm chứng: 35   -> remediation outstanding 25%
~~~

Báo cáo “920 grant đã review” mà không nêu **35 quyết định thu hồi chưa thực thi** có thể tạo cảm giác sai về mức rủi ro còn lại. Nên phân loại theo tenant, hệ thống, loại principal, độ nhạy và tuổi quá hạn để ưu tiên.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Chỉ rà tên role, bỏ ACL/group/service identity | Không nhìn được effective access | Thu thập đầy đủ nguồn grant và giải thích quyền |
| Một manager duyệt mọi quyền của mọi tenant | Người duyệt không hiểu tài nguyên hoặc không có thẩm quyền | Định tuyến đúng data/tenant/system owner |
| Auto-Keep khi reviewer im lặng | Quyền không rõ vẫn tồn tại vô hạn | Escalation, deadline và exception có owner |
| Dựa duy nhất vào `last_used_at` | Audit thiếu hoặc truy cập gần đây có thể không hợp lệ | Kết hợp nhu cầu nghiệp vụ, mức rủi ro và evidence |
| Đánh dấu Revoke nhưng không chạy thay đổi | Quyền vẫn có hiệu lực | Remediation workflow + readback |
| Xóa một grant mà không kiểm inheritance | Quyền còn từ nguồn khác | Kiểm effective permissions sau thay đổi |
| Chỉ review quyền người dùng | Bỏ sót bot/service account và cloud IAM | Review cả human và non-human principals |
| Bỏ qua role definitions/ABAC attribute | Quyền mở rộng khi policy/tag thay đổi | Trigger review trên policy/attribute changes |
| Không tính phiên/cache/token | Grant đã xóa nhưng request còn Allow | Có revocation semantics và propagation checks |
| Dùng sheet evidence không kiểm soát | Lộ sơ đồ quyền và dữ liệu cá nhân | Kho lưu kiểm soát truy cập và retention |
| Reviewer tự xác nhận admin access của mình | SoD thất bại | Review độc lập khi policy yêu cầu |
| Đặt hoàn tất campaign dù còn lỗi nghiêm trọng | Rủi ro tồn đọng bị che giấu | Báo cáo residual risk, owner, deadline và escalation |

## 15. Bài tập tình huống: reviewer xác nhận nhầm quyền

Một nền tảng đa tenant có các dữ liệu sau:

~~~text
user-42:
  membership tenant-a:
    group: finance-editors
    role: editor
  membership tenant-b:
    role: viewer
  direct_grants:
    - tenant: tenant-b
      resource: report-99
      action: report:export
  attributes:
    department: finance

role editor:
  actions: [document:read, document:update]

policy report export:
  allow if
    principal.department == finance
    and active_membership(principal, report.tenant)
    and direct_grant(report:export, report)
~~~

`user-42` vừa chuyển sang bộ phận hỗ trợ khách hàng. Manager review và chỉ thấy role `editor` ở tenant A, nên chọn Revoke role đó. Quyết định được ghi “Done”. Trong thực tế, `department` vẫn là `finance`, ACL `report:export` ở tenant B vẫn tồn tại, và một session cũ chưa được xử lý theo chính sách thu hồi.

**Câu hỏi:**

1. Việc thu hồi role `editor` ở tenant A đã đủ để loại bỏ mọi quyền không phù hợp chưa?
2. Vì sao cần kiểm `department`, direct grant và membership tenant B?
3. Ai nên xác nhận quyền `report:export` của tenant B?
4. Thế nào là bằng chứng remediation đã thực sự hoàn tất?
5. Nếu người dùng có nhiều grant dẫn tới cùng action, cần kiểm điều gì?

### Gợi ý giải đáp

1. Chưa. Quyền xuất báo cáo tenant B đến từ ACL trực tiếp và điều kiện ABAC; role editor tenant A không quyết định toàn bộ quyền đó.
2. `department=finance` tiếp tục thỏa ABAC; membership tenant B và direct grant tạo đường Allow khác. Cần cập nhật thuộc tính theo nguồn nhân sự đáng tin và thu hồi ACL không còn mục đích.
3. Resource/data owner hoặc tenant owner được ủy quyền của **tenant B**, kết hợp reviewer phù hợp cho dữ liệu nhạy cảm. Manager có thể xác nhận vai trò công việc nhưng không tự quyết quyền trên dữ liệu tenant khác nếu thiếu thẩm quyền.
4. Grant đúng ID/tenant đã bị thu hồi, các attribute liên quan được cập nhật, policy evaluation/runtime từ chối hành động không còn được phép, cache/session xử lý theo yêu cầu revoke và có audit evidence.
5. Phải xét **toàn bộ đường cấp quyền**: group, inherited roles, ACL, delegation, policy ABAC và credential/capability còn hiệu lực. Không kết luận Deny chỉ vì một dòng grant đã bị xóa.

## 16. Checklist access review trước khi đóng campaign

- [ ] Inventory bao phủ human, external, service/bot và break-glass accounts?
- [ ] Mỗi principal có owner, trạng thái, tenant và provenance rõ ràng?
- [ ] Đã xét role hierarchy, group, ACL, ABAC, object scope, IAM và inherited grants?
- [ ] Reviewer hiểu quyền hiệu lực, có thẩm quyền với resource/tenant và không tự chứng nhận trái SoD?
- [ ] Mỗi Keep/Modify/Revoke có lý do, phạm vi và thời hạn phù hợp?
- [ ] Quyền cao, cross-tenant, external access và account không owner được ưu tiên?
- [ ] Các item Modify/Revoke đã được thực thi ở nguồn, không chỉ đóng ticket?
- [ ] Readback xác nhận effective permissions, cache/revocation và các đường truy cập khác?
- [ ] Quyết định thiếu dữ liệu, quá hạn và remediation thất bại có owner/SLA/escalation?
- [ ] Audit evidence chứa snapshot, policy version, reviewer, quyết định và xác minh, không chứa secret?
- [ ] Quyền mới trong thời gian campaign hoặc sau sự kiện JML được quản lý?
- [ ] Báo cáo có tỉ lệ remediation hoàn tất và residual risk, ngoài decision completion?

**Kết luận thực hành:** Access review hữu ích khi nó nối được **quyền đang tồn tại → người có trách nhiệm đánh giá → quyết định có lý do → thay đổi ở nguồn quyền → kiểm chứng hiệu lực tại server → bằng chứng kiểm toán**. Rà soát phải giữ đúng ranh giới **chủ thể – hành động – tài nguyên – tenant – ngữ cảnh**; chỉ khi quyền không cần thiết đã thực sự bị thu hồi, chương trình governance mới làm giảm rủi ro truy cập trái phép.
