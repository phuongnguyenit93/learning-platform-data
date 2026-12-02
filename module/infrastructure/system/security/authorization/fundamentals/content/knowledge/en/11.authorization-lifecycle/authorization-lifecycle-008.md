# Thay đổi policy trong authorization lifecycle

Một công ty có quy định: **Manager được duyệt hóa đơn pending của tenant mình**. Sau kiểm toán, đội an ninh phát hiện Manager có thể duyệt hóa đơn do chính mình tạo. Công ty bổ sung nguyên tắc **separation of duties (phân tách nhiệm vụ)**: người tạo không được tự duyệt. Đội phát triển sửa một quy tắc rồi đưa lên production, nhưng một số API vẫn dùng phiên bản cũ, một worker đang chạy theo quyết định được cache và một tenant khác có thể cấu hình rule cho phép rộng hơn. Việc “sửa policy” vì thế không chỉ là thay một dòng điều kiện.

**Thay đổi policy** là hoạt động quản lý, kiểm chứng và đưa một **phiên bản mới của quy tắc phân quyền** vào sử dụng, đồng thời đảm bảo các yêu cầu hợp lệ tiếp tục được xử lý theo phạm vi mong muốn và các yêu cầu không được phép không được thực thi. Trong vòng đời authorization, thay đổi policy liên quan cả **quy tắc**, **quyết định Permit/Deny**, **dữ liệu thuộc tính**, **điểm thực thi**, **hiệu lực theo thời gian**, **kiểm toán** và **thu hồi quyền**.

Bài thuộc chương **Authorization lifecycle** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chủ đề được trình bày theo mô hình **subject (chủ thể) – action (hành động) – resource (tài nguyên) – context (ngữ cảnh)** và áp dụng cho RBAC, ABAC, quyền cấp đối tượng, tenant và dịch vụ chạy ở server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi định nghĩa policy** với thay đổi **role assignment, membership, owner hoặc quan hệ chia sẻ**; giải thích vì sao cả hai đều có thể thay đổi quyền hiệu lực.
2. Mô tả vòng đời thay đổi policy: đề xuất, phân tích tác động, soạn thảo, kiểm thử, review/phê duyệt, phát hành, kích hoạt, quan sát và thu hồi/điều chỉnh.
3. Thiết kế policy có phạm vi subject, action, resource, context, tenant và thứ tự kết hợp Permit/Deny rõ ràng.
4. Đọc **decision diff** giữa hai phiên bản, nhận diện thay đổi **Deny → Permit** và **Permit → Deny** cùng rủi ro tương ứng.
5. Giải thích vai trò của PAP, PDP, PIP và PEP trong quản trị, phân phối và thực thi một policy mới.
6. Lựa chọn cách phát hành an toàn khi các PDP chạy đa instance, có cache quyết định và nguồn thuộc tính thay đổi.
7. Viết các ca kiểm thử về RBAC, ABAC, owner, tenant, collection, tính nhất quán và lỗi hệ thống.
8. Thiết kế audit, rollback hoặc roll-forward khi phát hiện policy tạo truy cập ngoài dự kiến hoặc chặn nhầm nghiệp vụ.

## 2. Thay đổi policy nghĩa là thay đổi điều gì?

**Policy** mô tả khi nào hệ thống cho phép hoặc từ chối một **hành động** trên một **tài nguyên** của một **chủ thể**, có xét các thuộc tính và ngữ cảnh. Nó có thể được lưu bằng mã nguồn, DSL, file cấu hình, bảng policy hay hệ thống chuyên dụng.

Một ví dụ policy duyệt hóa đơn ở thời điểm ban đầu:

> Permit invoice:approve nếu subject có permission invoice:approve:tenant, invoice thuộc cùng tenant và trạng thái là pending.

Phiên bản kế tiếp bổ sung:

> Deny invoice:approve nếu invoice.createdBy trùng subject.userId, kể cả khi subject có permission duyệt.

Cùng một request, hai phiên bản có thể cho hai kết quả khác nhau:

| Request | Policy v12 | Policy v13 | Giải thích |
|---|---|---|---|
| Manager T-ALPHA duyệt hóa đơn pending do đồng nghiệp tạo | Permit | Permit | Hành vi hợp lệ được giữ |
| Manager T-ALPHA tự duyệt hóa đơn pending | Permit | Deny | Quy tắc phân tách nhiệm vụ mới |
| Manager T-ALPHA duyệt hóa đơn T-BETA | Deny | Deny | Ranh giới tenant không đổi |
| User thiếu quyền approve | Deny | Deny | Không có grant |
| Manager duyệt hóa đơn đã paid | Deny | Deny | Điều kiện trạng thái giữ nguyên |

**Đích của thay đổi** không đơn giản là làm cho test mới PASS. Đích là thay đúng tập các quyết định có chủ ý, không mở thêm quyền ngoài phạm vi và không chặn thêm hoạt động hợp lệ mà chưa được chấp thuận.

### 2.1. Phân biệt policy definition và policy data

Hai loại thay đổi đều ảnh hưởng authorization nhưng có vòng đời khác nhau.

| Loại thay đổi | Ví dụ | Nguồn thay đổi thường gặp | Có cần xuất bản policy mới? |
|---|---|---|---|
| **Định nghĩa policy** | Cấm tự duyệt hóa đơn; thêm điều kiện status=pending | PAP, Policy-as-Code, cấu hình rule | Thường có |
| **Role/permission assignment** | Gán role Approver cho U-17 trong T-ALPHA | IAM, công cụ quản trị role | Không nhất thiết |
| **Tenant membership** | U-17 rời tenant T-ALPHA | Danh bạ tổ chức, membership store | Không nhất thiết |
| **Object ownership** | Chuyển owner của Document D-101 | Ứng dụng nghiệp vụ | Không nhất thiết |
| **Quan hệ chia sẻ** | Thu hồi quyền đọc D-101 của U-29 | Bảng ACL/relationship store | Không nhất thiết |
| **Thuộc tính ABAC** | Resource chuyển từ draft sang approved | Database nghiệp vụ, PIP | Không nhất thiết |
| **Hành động API mới** | Thêm invoice:export | Đội sản phẩm và policy owner | Cần rà soát/cập nhật phạm vi rule |

Thay đổi **policy definition** có thể diễn ra ít hơn nhưng ảnh hưởng trên diện rộng. Thay đổi **policy data** có thể diễn ra liên tục qua hoạt động nghiệp vụ. Cả hai cần kiểm soát, audit và khả năng **thu hồi quyền hiệu lực** đúng thời gian cam kết.

Ví dụ, thay đổi quan hệ chia sẻ không đòi hỏi phát hành v14 nếu policy hiện hành vốn đã nói “người được chia sẻ thì được đọc”. Nhưng một cached Permit từ trước khi thu hồi chia sẻ vẫn có thể gây lộ dữ liệu nếu không được làm mới.

### 2.2. Authentication không thay thế việc thay đổi policy

Một token còn hạn hoặc một phiên đăng nhập hợp lệ giúp xác định danh tính, **không khóa chặt quyền của user mãi tới khi token hết hạn**. Nếu policy v13 vừa cấm tự duyệt, việc user đang giữ token phát từ thời v12 không phải lý do để tiếp tục cho phép.

Cơ chế kiểm tra quyền có thể lấy permission tại thời điểm request, dùng claim đã ký có thời hạn hoặc dùng cache; mỗi lựa chọn phải có quy tắc hiệu lực và thu hồi rõ ràng. Policy mới phải được xét theo **cách hệ thống thực sự lấy dữ liệu quyền**, không chỉ sửa cấu hình.

## 3. Những lý do khiến policy cần thay đổi

| Nguồn yêu cầu | Ví dụ | Rủi ro nếu sửa vội |
|---|---|---|
| **Nghiệp vụ mới** | Thêm quyền project:archive cho Project Manager | Cấp nhầm cho mọi tenant hoặc mọi dự án |
| **Rủi ro bảo mật** | Cấm user đọc tài liệu confidential không có clearance | Một đường API khác vẫn cho đọc |
| **Sự cố truy cập** | Phát hiện IDOR/BOLA khi đổi documentId | Chỉ vá một endpoint, quên list/export |
| **Quy định nội bộ** | Phân tách người tạo và người duyệt hóa đơn | Rule cấm áp dụng nhầm cả quyền đọc |
| **Tái tổ chức** | Thay role/nhóm và quyền quản lý dự án | Role cũ còn hiệu lực hoặc mất quyền cần thiết |
| **Multi-tenant** | Thêm tenant mới với giới hạn dữ liệu riêng | Quyền tenant-admin bị diễn giải là global-admin |
| **Tối ưu vận hành** | Tách quyền read và export | Worker export vẫn dùng credential toàn quyền |
| **Sửa lỗi policy** | Thay một điều kiện ABAC so sánh sai | Decision diff ngoài ý muốn |

Không phải yêu cầu nào cũng là “thêm Permit”. Có thể cần bổ sung **explicit Deny**, thu hẹp action, thay điều kiện owner hoặc tách permission quá rộng thành các permission chuyên biệt.

Mỗi yêu cầu nên được mô tả thành **hành vi mong muốn quan sát được**. Ví dụ:

> Manager thuộc đúng tenant, có quyền invoice:approve, chỉ được duyệt hóa đơn pending do người khác tạo; mọi trường hợp khác bị từ chối, không phát sinh UPDATE.

Mô tả này dễ kiểm thử hơn câu “siết chặt quyền Manager”.

## 4. Kiến trúc tham gia vòng đời thay đổi policy

Để thay đổi có thể kiểm soát, cần tách **đường quản trị policy** khỏi **đường xử lý request**.

| Thành phần | Trách nhiệm | Điểm cần chú ý khi đổi policy |
|---|---|---|
| **PAP (Policy Administration Point)** | Soạn, review, phê duyệt, phiên bản hóa và phát hành policy | Bản đã duyệt phải gắn với đúng nội dung/hàm băm |
| **Policy store / distribution** | Lưu artifact bất biến và trạng thái active của các policy | Phân phối an toàn, không dùng artifact lỗi |
| **PDP (Policy Decision Point)** | Đánh giá policy cho subject/action/resource/context | Nạp đúng phiên bản, xử lý lỗi và cách kết hợp rule |
| **PIP (Policy Information Point)** | Cung cấp role, tenant membership, owner, trạng thái và thuộc tính | Giá trị mới, nguồn tin cậy, thời gian hiệu lực |
| **PEP (Policy Enforcement Point)** | Kiểm tra và thực thi Permit/Deny tại API/service/worker | Không bỏ qua kiểm tra tại các đường truy cập |
| **Audit/monitoring** | Truy vết ai thay gì và quyết định runtime nào dùng version nào | Phát hiện policy drift, mở quyền hoặc từ chối nhầm |

~~~mermaid
flowchart TD
    A["Yêu cầu thay đổi"] --> B["PAP: draft + review + test"]
    B --> C["Artifact policy bất biến v13"]
    C --> D["Publish/activate có kiểm soát"]
    D --> E["PDP tải và xác minh v13"]
    F["PIP: role, owner, tenant, status"] --> E
    G["Request đã được AuthN"] --> H["PEP tại API/worker"]
    H -->|"subject/action/resource/context"| E
    E -->|"Permit/Deny/Indeterminate"| H
    H --> I{"Permit hợp lệ?"}
    I -- "Có" --> J["Thực thi đúng hành động"]
    I -- "Không" --> K["Chặn; ghi audit phù hợp"]
~~~

PAP không nhất thiết được gọi trên mỗi request. Nhiều hệ thống dùng PDP nhúng trong service hoặc sidecar để đánh giá policy đã nạp. Vì thế, **PAP báo publish thành công không đồng nghĩa tất cả PDP/PEP đang dùng policy mới**.

### 4.1. PEP là nơi ranh giới bảo mật được thực thi

Giao diện ẩn nút “Duyệt” có thể phù hợp trải nghiệm nhưng không bảo vệ API. Quy tắc mới phải được dùng tại endpoint ghi dữ liệu, service xử lý, mutation GraphQL, worker job và bất kỳ đường truy cập nào có thể làm thay đổi invoice.

Một policy Deny đúng nhưng PEP vẫn chạy UPDATE hoặc enqueue job trước khi hỏi PDP là lỗi nghiêm trọng. Kiểm thử phải quan sát **tác dụng phụ thực tế**, không chỉ thông báo từ UI.

### 4.2. PIP và policy có thể cập nhật ở nhịp khác nhau

Policy v13 có thể được tải đầy đủ nhưng PIP vẫn trả **createdBy** hoặc membership từ cache lỗi thời. Khi đó, quyết định vẫn có thể sai. Vòng đời thay đổi cần làm rõ yêu cầu đồng bộ và tính mới của từng thuộc tính ảnh hưởng quyền.

## 5. Chuẩn bị một change request có thể kiểm chứng

Một yêu cầu thay đổi policy nên có tối thiểu những thông tin sau:

| Trường | Nội dung cần ghi | Ví dụ |
|---|---|---|
| **Change ID / owner** | Định danh thay đổi và nhóm chịu trách nhiệm | AUTHZ-427 / Billing Security |
| **Business intent** | Mục tiêu và lý do | Không tự duyệt hóa đơn |
| **Subject scope** | User, workload, role hoặc thuộc tính chịu ảnh hưởng | Approver trong tenant |
| **Action scope** | Hành động cụ thể | invoice:approve |
| **Resource scope** | Loại object, instance hoặc collection | Invoice thuộc tenant hiện hành |
| **Context** | Trạng thái, tenant, môi trường, thời gian | pending, production |
| **Before → after** | Thay đổi Permit/Deny dự kiến | Tự duyệt chuyển Permit → Deny |
| **Guardrails** | Ranh giới không được nới lỏng | Không cross-tenant; không duyệt paid |
| **Risk/impact** | Công việc bị ảnh hưởng và khả năng rollback | Job đang chờ, API duyệt |
| **Acceptance tests** | Các case chứng minh đúng hành vi | Ma trận ở phần kiểm thử |
| **Approval/deployment** | Reviewer, thời điểm, cách phát hành | Review bảo mật + canary |

Yêu cầu “cho team A nhiều quyền hơn” chưa đủ. Cần chỉ rõ quyền trên **resource nào, trong tenant nào, với action nào**, ai duyệt và tình huống nào vẫn phải Deny.

### 5.1. Phân tích quyền hiệu lực trước khi sửa

Cần kiểm tra liệu quyền mong muốn được kiểm soát bằng:

- RBAC: role gán permission nào?
- ABAC: thuộc tính subject, resource và context nào được kiểm?
- Quan hệ: owner, project membership hay ACL nào cho Permit?
- Tenant boundary: rule cấm và ranh giới nào luôn bắt buộc?
- Policy combining: explicit Deny có thắng Permit hay không?
- PEP: endpoint nào đang dùng rule, endpoint nào chưa dùng?
- Cache: kết quả quyết định, permission hoặc policy bundle sống bao lâu?

Nếu lỗi thực chất là **gán nhầm role**, sửa policy để chặn mọi Manager có thể gây gián đoạn không cần thiết. Hãy xác định đúng lớp cần thay đổi trước khi phát hành.

## 6. Vòng đời thay đổi policy an toàn

Một quy trình có thể mô tả thành các bước sau; các tổ chức có thể gộp bước nhưng không nên bỏ qua các kiểm soát quan trọng.

| Giai đoạn | Hoạt động | Tiêu chí hoàn tất |
|---|---|---|
| **1. Đề xuất** | Thu thập mục tiêu, phạm vi, người chịu trách nhiệm và rủi ro | Change request kiểm chứng được |
| **2. Phân tích ảnh hưởng** | Xác định rule hiện tại, resource/action, tenant và các điểm truy cập | Có bảng trước–sau |
| **3. Draft** | Tạo phiên bản policy mới; không sửa artifact đã phát hành | Version/hash mới, target rõ |
| **4. Kiểm tra tĩnh** | Validate schema, cú pháp, kiểu dữ liệu, tham chiếu role/action | Không có lỗi cấu trúc |
| **5. Kiểm thử quyết định** | Unit, negative, boundary, property, differential tests | Các case kỳ vọng đều đạt |
| **6. Review/phê duyệt** | Reviewer độc lập xem diff và rủi ro mở/thu quyền | Approval gắn đúng artifact |
| **7. Publish** | Đóng gói bất biến và phân phối đến môi trường đã duyệt | Artifact được xác minh |
| **8. Activate/rollout** | Chuyển phiên bản active, canary hoặc triển khai theo kế hoạch | PDP/PEP dùng đúng version |
| **9. Observe** | Theo dõi deny rate, errors, policy version và nghiệp vụ | Không có sai lệch ngoài dự kiến |
| **10. Adjust/rollback/retire** | Sửa phiên bản, roll-forward hoặc quay lại an toàn | Có audit và test hồi quy |

~~~mermaid
flowchart LR
    R["Change request"] --> D["Draft v13"]
    D --> T["Static + policy tests"]
    T --> G{"Review pass?"}
    G -- "Không" --> D
    G -- "Có" --> P["Artifact bất biến"]
    P --> C["Shadow/canary"]
    C --> H{"Tác động như dự kiến?"}
    H -- "Không" --> X["Dừng, phân tích, sửa/rollback an toàn"]
    H -- "Có" --> F["Rollout"]
    F --> O["Giám sát + audit"]
~~~

### 6.1. Policy-as-Code

Nếu lưu policy dưới dạng file có kiểm soát phiên bản, một pull request nên kèm:

- Bản diff của rule/combining algorithm và target.
- Lý do, phạm vi, owner và ảnh hưởng nghiệp vụ.
- Test các trường hợp Permit/Deny/NotApplicable/Indeterminate.
- Test tenant/object và các thuộc tính thiếu.
- Kết quả so sánh policy hiện hành với policy đề xuất.
- Review và approval của người có thẩm quyền.

**Merge code không đồng nghĩa kích hoạt policy ở production.** Phải có bước phát hành artifact đã duyệt và xác nhận phiên bản được các PDP sử dụng.

### 6.2. Phân tách nhiệm vụ

Một tác giả không nên mặc nhiên có thể tự soạn, phê duyệt và publish chính sách cho phép chính họ có quyền cao. Các quyền quản trị PAP như **policy:draft**, **policy:test**, **policy:approve**, **policy:publish**, **policy:rollback** cần được kiểm soát theo môi trường, tenant và policy set.

Pipeline/runner publish nên có **workload identity** riêng và quyền tối thiểu. Một publisher cho staging không được mặc nhiên kích hoạt policy production.

## 7. Ví dụ policy v12 → v13: bổ sung Deny tự duyệt

Mẫu YAML bên dưới là **ngôn ngữ minh họa để giảng giải ngữ nghĩa**, không phải file cấu hình hợp lệ của một policy engine cụ thể. Khi dùng thực tế, cần lựa chọn DSL/engine, kiểm tra schema, kiểu dữ liệu và quy tắc xử lý thuộc tính thiếu.

### 7.1. Phiên bản hiện hành v12

~~~yaml
policyId: invoice-approval
version: v12
target:
  resourceType: Invoice
  action: invoice:approve
combining: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.activeTenantId != resource.tenantId

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: permit-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.activeTenantId == resource.tenantId
      - resource.status == pending
~~~

### 7.2. Phiên bản đề xuất v13

Giữ toàn bộ rule v12, bổ sung một **explicit Deny** có phạm vi riêng cho hành động duyệt.

~~~yaml
policyId: invoice-approval
version: v13
target:
  resourceType: Invoice
  action: invoice:approve
combining: deny-overrides
defaultDecision: Deny
rules:
  - id: deny-cross-tenant
    effect: Deny
    when:
      - subject.activeTenantId != resource.tenantId

  - id: deny-not-pending
    effect: Deny
    when:
      - resource.status != pending

  - id: deny-self-approval
    effect: Deny
    when:
      - subject.userId == resource.createdBy

  - id: permit-approver
    effect: Permit
    when:
      - subject.permissions contains invoice:approve:tenant
      - subject.activeTenantId == resource.tenantId
      - resource.status == pending
~~~

**Điểm cần lưu ý:** Điều kiện **subject.userId == resource.createdBy** phải lấy giá trị từ principal đã được xác thực và bản ghi invoice đáng tin cậy. Không cho client tự gửi createdBy để qua rule.

Nếu rule áp dụng ở mức policy set gồm nhiều action, hãy có **target rõ** để deny-self-approval không vô tình chặn invoice:read, invoice:list hoặc các hành động khác. Ở ví dụ trên, target giới hạn action **invoice:approve**.

### 7.3. Các trường hợp không được biến thành Permit

- Role Manager trong T-ALPHA không được duyệt invoice thuộc T-BETA.
- Approver không được duyệt invoice đã paid.
- Workload export dùng credential hợp lệ không tự có quyền approve.
- User không có invoice:approve:tenant không được approve dù là owner.
- User đã rời tenant hoặc bị khóa không được dùng quyền cũ từ cache.
- Không đọc được createdBy hoặc tenantId thì không tự coi điều kiện cấm là false để cấp Permit.

**Deny by default** nghĩa là không có Permit hợp lệ thì không thực thi; một rule cấm tường minh có thể được ưu tiên theo thuật toán kết hợp đã chọn.

## 8. Phân tích decision diff trước khi phát hành

Thay đổi policy cần được đánh giá bằng **kết quả quyết định**, không chỉ bằng diff text. Một điều kiện bị chuyển từ AND sang OR có thể mở rộng quyền hàng nghìn resource dù chỉ sửa một ký tự.

### 8.1. Ma trận quyết định minh họa

| # | Subject / resource / context | v12 | v13 | Có chủ đích? |
|---|---|---|---|---|
| 1 | Approver cùng tenant, pending, người khác tạo | Permit | Permit | Giữ nguyên |
| 2 | Approver cùng tenant, pending, tự tạo | Permit | Deny | **Có: mục tiêu thay đổi** |
| 3 | Approver của T-ALPHA, invoice T-BETA | Deny | Deny | Guardrail |
| 4 | Approver cùng tenant, invoice paid | Deny | Deny | Guardrail |
| 5 | User cùng tenant thiếu permission approve | Deny | Deny | Guardrail |
| 6 | User disabled dù còn role Approver | Deny theo chính sách nền | Deny theo chính sách nền | Guardrail |
| 7 | Không biết createdBy do PIP lỗi, các điều kiện khác hợp lệ | Permit theo v12 (chưa dùng createdBy) | Indeterminate, PEP không thực thi | Thuộc tính mới là bắt buộc ở v13 |

**Decision diff** có thể chia thành:

- **Permit → Deny:** Quyền bị thu hẹp. Cần xem mục tiêu bảo mật và ảnh hưởng user/job hợp lệ.
- **Deny → Permit:** Quyền mở rộng. Phải kiểm tra kỹ xem có truy cập mới trên tenant, object hoặc dữ liệu nhạy cảm ngoài dự kiến không.
- **Không đổi:** Vẫn cần kiểm chứng các guardrail quan trọng và endpoint liên quan.
- **Indeterminate hoặc lỗi:** Cần phân biệt lỗi đánh giá với Deny có chủ đích; không bỏ qua vì “an toàn hơn”.

### 8.2. Simulation không thay thế integration test

Chạy hàng nghìn bộ input giả lập giúp phát hiện khác biệt quyết định, nhưng không chứng minh PEP thực thi đúng. Cần thêm kiểm thử API để bảo đảm:

- Không có dữ liệu được trả trước kiểm tra quyền.
- Không có UPDATE hoặc enqueue job sau Deny.
- API list/search/export không mở rộng quyền so với chi tiết.
- Tenant từ request không ghi đè tenant đã được server xác minh.
- Tác vụ đồng thời không dùng nhầm quyết định trên resource cũ.

### 8.3. Kiểm thử thuộc tính thiếu

Một rule deny-self-approval có thể bị vô hiệu nếu createdBy bị NULL và engine diễn giải so sánh là false. Hãy đặc tả rõ hành vi khi thiếu thuộc tính bắt buộc: **Indeterminate hoặc Deny tương đương**, PEP không thực thi. Không dùng một giá trị mặc định bịa ra để tạo Permit.

## 9. Ví dụ TypeScript: biểu diễn policy và kiểm thử khác biệt

Đoạn mã sau minh họa **hàm quyết định thuần túy** và một bảng test đơn giản, không phụ thuộc framework. Nó cố ý tách **đánh giá policy** khỏi **API thực thi** để có thể kiểm thử rule trước khi phát hành.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";

type Subject = {
  id: string;
  activeTenantId: string;
  enabled: boolean;
  permissions: ReadonlySet<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string | null;
  status: "pending" | "approved" | "paid";
};

type Decision = {
  effect: Effect;
  reason: string;
  version: "v12" | "v13";
};

function decideApprove(
  subject: Subject,
  resource: Invoice,
  version: "v12" | "v13"
): Decision {
  const outcome = (effect: Effect, reason: string): Decision => ({
    effect, reason, version
  });

  // Thiếu thuộc tính bắt buộc thì không thể tạo Permit.
  if (!subject.id || !subject.activeTenantId ||
      !resource.id || !resource.tenantId) {
    return outcome("Indeterminate", "MISSING_REQUIRED_ATTRIBUTE");
  }
  if (!subject.enabled) {
    return outcome("Deny", "SUBJECT_DISABLED");
  }
  if (subject.activeTenantId !== resource.tenantId) {
    return outcome("Deny", "TENANT_MISMATCH");
  }
  if (resource.status !== "pending") {
    return outcome("Deny", "INVOICE_NOT_PENDING");
  }
  if (!subject.permissions.has("invoice:approve:tenant")) {
    return outcome("Deny", "NO_APPROVE_PERMISSION");
  }

  // Quy tắc thay đổi ở v13.
  if (version === "v13") {
    if (!resource.createdBy) {
      return outcome("Indeterminate", "CREATOR_UNKNOWN");
    }
    if (subject.id === resource.createdBy) {
      return outcome("Deny", "SELF_APPROVAL_FORBIDDEN");
    }
  }

  return outcome("Permit", "APPROVAL_ALLOWED");
}

const approver: Subject = {
  id: "U-17",
  activeTenantId: "T-ALPHA",
  enabled: true,
  permissions: new Set(["invoice:approve:tenant"]),
};

const invoice: Invoice = {
  id: "I-500",
  tenantId: "T-ALPHA",
  createdBy: "U-17",
  status: "pending",
};

const before = decideApprove(approver, invoice, "v12");
const after = decideApprove(approver, invoice, "v13");

console.assert(before.effect === "Permit");
console.assert(after.effect === "Deny");
console.assert(after.reason === "SELF_APPROVAL_FORBIDDEN");
~~~

**Giới hạn của ví dụ:** v12/v13 trong đoạn mã chỉ minh họa tác động của một rule. Sản phẩm thực có thể dùng policy engine, PAP, PDP, PIP và kết hợp nhiều policy. Hàm trên giả định membership đã được xác minh và **Invoice** đến từ nguồn tin cậy; không dùng request body của client làm dữ liệu policy.

Đối với thuộc tính thuộc diện bắt buộc trong cả hai phiên bản, hãy kiểm tra đầy đủ ở cả v12 và v13. Đặc biệt, v12 không được hiểu là cho phép khi thiếu tenant, role, trạng thái hoặc một điều kiện đã tồn tại trong policy thực.

### 9.1. Kết nối hàm quyết định với PEP

API phải thực thi chính sách ở server trên **từng request** hoặc theo hợp đồng cache an toàn. Ví dụ flow:

~~~text
POST /api/invoices/I-500/approve
  1. AuthN: lấy principal đã xác thực.
  2. AuthZ: kiểm tra quyền gọi action invoice:approve.
  3. Resource lookup: lấy I-500 trong tenant đã xác minh.
  4. PDP: quyết định trên subject/action/I-500/context.
  5. Chỉ khi Permit hợp lệ: cập nhật status có điều kiện.
  6. Audit: principal, resource, tenant, action, effect, policyVersion.
~~~

Dùng **UPDATE có điều kiện hoặc transaction** để xử lý tình huống invoice chuyển từ pending sang paid, hoặc owner/status thay đổi ngay sau lúc kiểm tra. Khi quyền role/membership bị thu hồi trong lúc xử lý, hệ thống cần chính sách hiệu lực và cơ chế kiểm tra lại phù hợp. Kiểm tra version của invoice không thay thế kiểm tra việc thu hồi membership.

## 10. Bảo vệ việc phê duyệt và phát hành policy

Policy mới có khả năng **cấp hoặc thu hồi quyền của nhiều người**, nên bản thân thao tác thay policy là hành động đặc quyền.

### 10.1. Quyền quản trị PAP cần giới hạn

| Action | Người thực hiện điển hình | Giới hạn cần kiểm tra |
|---|---|---|
| **policy:read** | Analyst, reviewer được chỉ định | Chỉ đọc phạm vi được phép |
| **policy:draft** | Policy author | Chỉ sửa bản nháp thuộc nhóm/tenant của mình |
| **policy:test** | Author hoặc CI runner | Không đọc dữ liệu production trái phép |
| **policy:approve** | Reviewer có thẩm quyền | Gắn approval với hash/artifact cụ thể |
| **policy:publish** | Publisher/CI workload | Chỉ version đã duyệt và môi trường cho phép |
| **policy:activate** | Release controller | Chuyển active pointer có kiểm soát |
| **policy:rollback** | Người vận hành được ủy quyền | Chỉ phiên bản đã xác minh, có kiểm tra rủi ro |
| **policy:global-guardrails** | Security/platform owner | Không cho tenant admin tự thay |

**Tenant admin T-ALPHA không được sửa policy toàn hệ thống để đọc resource của T-BETA.** Phạm vi của quyền sửa policy cũng là subject/action/resource/context và phải được thực thi ở backend PAP, không chỉ ở UI.

### 10.2. Bản phát hành bất biến

Một artifact đã review cần có định danh không nhập nhằng:

~~~json
{
  "policyId": "invoice-approval",
  "version": "v13",
  "scope": "production",
  "contentHash": "sha256:<digest>",
  "approvedBy": "security-reviewer-2",
  "approvalRef": "AUTHZ-427",
  "state": "approved",
  "createdFromVersion": "v12"
}
~~~

Đây là dữ liệu mẫu; contentHash chỉ là placeholder. Thực tế phải tính hash từ **đúng byte nội dung được publish**, không tin hash do client tự gửi. Bản approved không nên bị sửa tại chỗ: thay đổi tiếp tạo v14.

### 10.3. Activate có kiểm soát đồng thời

Khi hai publisher cùng triển khai, dùng **compare-and-set** hoặc transaction để tránh một yêu cầu dựa trên trạng thái cũ ghi đè phiên bản mới. Nếu publish cần gửi sự kiện cho PDP, có thể cập nhật active pointer và ghi outbox trong cùng transaction.

~~~ts
type Activation = {
  policyId: string;
  expectedActiveVersion: string;
  nextVersion: string;
  environment: string;
};

async function activateApprovedPolicy(
  actorId: string,
  request: Activation
): Promise<boolean> {
  const release = await policyStore.getApprovedRelease(
    request.policyId,
    request.nextVersion
  );

  // Quyền actor, phạm vi môi trường, hash và approval
  // phải được xác minh trước; đây chỉ là flow minh họa.
  if (!release || !release.integrityVerified) return false;

  return policyStore.transaction(async (tx) => {
    const changed = await tx.compareAndSwapActiveVersion({
      policyId: request.policyId,
      environment: request.environment,
      expectedVersion: request.expectedActiveVersion,
      nextVersion: request.nextVersion,
    });
    if (!changed) return false;

    await tx.insertOutboxEvent({
      type: "POLICY_ACTIVATION",
      policyId: request.policyId,
      version: request.nextVersion,
      environment: request.environment,
      actorId,
    });
    return true;
  });
}
~~~

**Không dùng trực tiếp đoạn này như hệ thống publish hoàn chỉnh.** Phải có authentication, authorization của actor, chống sửa artifact sau approval, validation phạm vi môi trường, xử lý lỗi/transaction thực sự và audit. Outbox đảm bảo cập nhật trạng thái và ghi sự kiện trong một commit; **không đảm bảo tất cả PDP đã nạp ngay phiên bản mới**.

## 11. Rollout: từ active version đến quyết định thực tế

Khi policy v13 được kích hoạt, các PDP có thể cập nhật ở thời điểm khác nhau. Cần phân biệt:

- **Approved version:** artifact được review.
- **Desired/active version:** version PAP yêu cầu hệ thống dùng.
- **Loaded version:** version đang ở từng PDP instance.
- **Evaluated version:** version đã tham gia quyết định của một request.
- **Cached decision version:** version tạo quyết định được tái sử dụng nếu có cache.

~~~mermaid
flowchart LR
    A["PAP: active v13"] --> B["Distributor"]
    B --> P1["PDP-1 loaded v13"]
    B --> P2["PDP-2 loaded v12"]
    P1 --> E1["PEP quyết định theo v13"]
    P2 --> E2["Nguy cơ Permit cũ theo v12"]
    P2 --> M["Version drift alert / cô lập"]
~~~

Đây là **policy drift**: hệ thống cùng xử lý một loại request nhưng có thể cho kết quả khác nhau. Với rule mới nhằm chặn lỗ hổng nghiêm trọng, không nên cho phép một PDP cũ tiếp tục xử lý request nhạy cảm vô thời hạn.

### 11.1. Shadow mode

Cho v13 đánh giá song song trên tập request mẫu hoặc bản ghi đã được xử lý an toàn, nhưng **không cho kết quả shadow thay thế policy đang active**. Mục đích là quan sát những request thay đổi quyết định, đặc biệt **Deny → Permit** bất thường.

Dữ liệu dùng trong shadow phải được bảo vệ; không gửi token, PII hoặc nội dung resource nhạy cảm đến môi trường thử nghiệm không được phép.

### 11.2. Canary rollout

Chỉ một tỷ lệ nhỏ PEP/PDP hoặc một môi trường/tenant thử nghiệm dùng phiên bản mới, theo cấu hình đã phê duyệt. Theo dõi quyết định, lỗi policy, độ trễ và nghiệp vụ.

**Thận trọng với thay đổi chặn lỗ hổng nghiêm trọng:** Canary có thể không phù hợp nếu phần lớn traffic vẫn bị lộ bởi v12. Có thể cần chặn khẩn cấp tại gateway/PEP hoặc rollout ưu tiên theo kế hoạch đáp ứng yêu cầu bảo mật. Phương pháp rollout phải dựa trên **mức độ rủi ro của quyền được mở hoặc bị thu hồi**.

### 11.3. Kiểm tra nhận phiên bản

Các PDP nên báo loadedVersion, trạng thái xác minh artifact và thời điểm tải. PEP hoặc hạ tầng có thể yêu cầu **minimum policy version** đối với action nhạy cảm. Nếu PDP không đáp ứng, PEP không thực hiện action và ghi lỗi phù hợp.

Một response **Permit** từ PDP có version cũ hơn mức tối thiểu không phải Permit được chấp nhận cho request đó.

## 12. Cache, token, thuộc tính và hiệu lực thu hồi quyền

Một thay đổi policy không tự xóa những kết quả cũ đã được cache.

| Thành phần cache | Nguy cơ | Kiểm soát phù hợp |
|---|---|---|
| **Policy bundle tại PDP** | PDP đánh giá v12 sau khi PAP yêu cầu v13 | Version tracking, refresh, minimum version, TTL |
| **Permit decision tại PEP** | User tiếp tục được phép sau khi rule đổi sang Deny | Cache key và invalidation theo version/scope |
| **Role/permission cache** | Quyền đã thu hồi vẫn hiện diện | TTL, event thu hồi hoặc kiểm tra nguồn mới |
| **Tenant membership** | User bị xóa khỏi tenant nhưng còn quyền | Không tin claim/cache cũ quá thời hạn cho phép |
| **Owner/ACL cache** | User đã mất quan hệ vẫn xem object | Invalidation khi object/relationship đổi |
| **Resource status** | Tài liệu đã approved vẫn được sửa | Kiểm tra trạng thái hiện hành, điều kiện cập nhật |
| **Search/export/report cache** | Dữ liệu đã được cho phép từ policy cũ còn phục vụ | Scope theo principal/tenant và làm mới dữ liệu dẫn xuất |

### 12.1. Cache key phải đầy đủ

Nếu dùng cache quyết định quyền, khóa cache cần xét **principal, action, resource, tenant, các thuộc tính quan trọng và policyVersion**. Ví dụ, cached Permit của U-17 trên D-101 không được dùng cho U-29 hoặc cho action document:delete nếu nó chỉ áp dụng với document:read.

Ngay cả cache key đầy đủ cũng không đảm bảo an toàn nếu membership hoặc policy mới có hiệu lực mà cache chưa bị invalidated. Với quyền nhạy cảm, có thể **không cache Permit** hoặc sử dụng TTL rất ngắn, version check và cơ chế revoke chủ động.

### 12.2. Độ trễ thu hồi phải được quy định

Một hệ thống cần nêu rõ thời hạn tối đa để thay đổi quyền có hiệu lực đối với:

- Thay đổi global Deny.
- Thu hồi vai trò admin.
- Xóa membership tenant.
- Thu hồi chia sẻ object.
- Vô hiệu hóa workload identity.
- Tắt policy hoặc endpoint có lỗ hổng.

Không có một con số chung an toàn cho mọi ứng dụng. Nếu không đáp ứng được mục tiêu thu hồi, cần tạm **chặn action nhạy cảm** hoặc dùng cơ chế bảo vệ ở PEP/DB phù hợp, thay vì tuyên bố thay đổi đã có hiệu lực tức thì.

### 12.3. JWT và thời hạn không phải quyền cuối cùng

JWT đã xác minh có thể mang scope/role, nhưng principal vẫn phải được xét theo policy đang áp dụng và ranh giới tài nguyên. Nếu policy thay đổi để cấm tự duyệt, user giữ token cũ không được tự bỏ qua rule mới. Phân biệt **token còn hiệu lực để xác thực** với **authorization Permit tại thời điểm request**.

## 13. RBAC, ABAC, resource, tenant: thay policy mà không mở nhầm quyền

Thay đổi càng rộng càng cần kiểm tra nhiều chiều.

### 13.1. RBAC: role và permission có phạm vi

Ví dụ đổi role **ProjectEditor** từ **document:read** thành thêm **document:export**. Cần hỏi:

- Quyền export chỉ trong project/tenant hay toàn hệ thống?
- Export có chứa trường nhạy cảm mà document:read không cho xem?
- Worker nào tạo file và permission của worker có tương thích không?
- Permission này có tự lan sang role kế thừa không?

Một grant ở mức role có thể tác động hàng nghìn resource; phải kiểm thử ít nhất hai tenant và nhiều object owner.

### 13.2. ABAC: điều kiện theo thuộc tính

Ví dụ policy mới thêm **classification <= clearance**. Cần xác định kiểu so sánh và thứ tự các cấp classification, nguồn dữ liệu clearance, hành vi khi thiếu thuộc tính và cache. Không diễn giải giá trị NULL là “public” nếu điều đó mở quyền.

### 13.3. Quyền cấp đối tượng

Policy “owner có quyền sửa” có thể bị thay bằng “owner hoặc collaborator có quyền sửa”. Chỉ nên Permit khi collaborator relationship đã được xác minh, đúng object/tenant và action. Không tin collaboratorId do request body tự cung cấp.

### 13.4. Tenant và global guardrails

Tenant Admin T-ALPHA có thể được phép bổ sung rule cho nhân viên của họ, nhưng không được xóa global Deny chống truy cập T-BETA. Policy combining phải đảm bảo ranh giới này; không để một rule Permit ở tenant thắng global Deny chỉ vì đứng trước trong danh sách.

### 13.5. List, search, export, bulk và background jobs

Policy mới có thể làm thay đổi quyền đọc một item, trong khi API list vẫn dùng query lọc theo policy cũ. Các trường hợp cần kiểm tra:

- API chi tiết có cùng ngữ nghĩa quyền với collection khi cùng mức dữ liệu?
- COUNT, filter, facet và autocomplete có tiết lộ resource bị cấm không?
- Export có áp dụng cùng phạm vi hoặc phạm vi chặt hơn?
- Bulk update có kiểm tra từng resource và xử lý atomic/partial nhất quán không?
- Worker chạy job cũ xử lý theo chính sách hiệu lực nào?

Mỗi đường truy cập phải có PEP hoặc biện pháp tương đương. Không chỉ sửa một endpoint rồi coi policy đã được áp dụng toàn hệ thống.

## 14. Fail-safe khi phát hành hoặc đánh giá policy gặp lỗi

Thay policy có thể gây lỗi nạp policy, lỗi kiểu dữ liệu, PIP unavailable hoặc PDP timeout. Hãy phân biệt:

| Kết quả | Ý nghĩa | Hành vi PEP |
|---|---|---|
| **Permit** | Quyết định hợp lệ với đúng version/scope | Có thể thực thi nếu các điều kiện khác còn đúng |
| **Deny** | Policy chủ động từ chối | Không thực thi, thường 403 |
| **NotApplicable** | Rule không áp dụng hoặc không có grant | Tiếp tục gộp rule; không có Permit cuối thì từ chối |
| **Indeterminate** | Không đánh giá được vì dữ liệu/policy lỗi | Không thực thi, ghi lỗi |
| **PDP unavailable** | Không có quyết định đáng tin trước deadline | Không thực thi, thường lỗi tạm thời như 503 |
| **Policy version lỗi thời** | PDP dùng bản không đáp ứng yêu cầu hiệu lực | Không chấp nhận Permit cho action yêu cầu version mới |

**Fail closed** nghĩa là không thực thi hành động nếu thiếu Permit đáng tin cậy. Nó không yêu cầu báo mọi lỗi là “user không có quyền”. Dùng 403 cho Deny và 503/500 phù hợp cho sự cố đánh giá giúp vận hành phát hiện vấn đề, đồng thời không làm lộ tài nguyên.

### 14.1. Last-known-good policy có giới hạn

Khi policy mới bị lỗi, hệ thống có thể giữ một bản policy cũ đã xác minh theo quy trình **last-known-good**, nhưng chỉ nếu phù hợp với hợp đồng về version, TTL, mức rủi ro và thu hồi quyền. Nếu bản cũ còn cho phép thao tác vừa được cấm vì lỗ hổng nghiêm trọng, không thể mặc nhiên tiếp tục dùng cho action nhạy cảm.

**Rollback không đồng nghĩa an toàn tuyệt đối**. Quay lại v12 để sửa lỗi v13 có thể đưa quyền tự duyệt trở lại. Đôi khi nên tạo **v14 roll-forward** giữ rule cấm quan trọng và sửa phần gây từ chối nhầm.

### 14.2. Quyền và trạng thái có thể đổi trong lúc xử lý

PDP có thể Permit lúc hóa đơn đang pending; ngay sau đó hóa đơn chuyển paid. API phải kiểm tra điều kiện khi cập nhật bằng transaction hoặc UPDATE có điều kiện, tránh TOCTOU. Tương tự, quyền membership và owner có thể đổi; cần cơ chế đánh giá lại theo yêu cầu rủi ro.

## 15. Audit và giám sát sau thay đổi

Có hai nhóm sự kiện cần theo dõi riêng:

### 15.1. Audit thay đổi policy

Một bản ghi thay đổi nên có:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| changeId | AUTHZ-427 | Yêu cầu thay đổi |
| policyId | invoice-approval | Chính sách chịu tác động |
| oldVersion/newVersion | v12/v13 | Phiên bản trước và sau |
| contentHash | sha256:... | Nội dung được kiểm tra |
| author/reviewer/publisher | U-11/U-22/publisher-svc | Ai soạn, duyệt, phát hành |
| targetScope | production | Môi trường, tenant, policy set |
| decisionDiff | self-approval: Permit → Deny | Tác động được dự kiến |
| approvalTime/activationTime | Thời điểm chuẩn hóa | Truy vết trình tự |
| rolloutResult | active/partial/rolled-back | Trạng thái thực tế |

Không tin **approvedBy** do client tự điền. Hệ thống quản trị cần lưu actor từ principal đã xác thực và approval gắn đúng artifact/hash.

### 15.2. Audit quyết định tại runtime

~~~json
{
  "principalId": "U-17",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-500",
  "tenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "SELF_APPROVAL_FORBIDDEN",
  "policyId": "invoice-approval",
  "policyVersion": "v13",
  "requestId": "req-88f3"
}
~~~

Audit runtime nên chỉ rõ **phiên bản thực tế được đánh giá**, không tự ghi activeVersion từ PAP nếu PDP chưa nạp. Nếu có fallback/cached decision, ghi nguồn quyết định và tính hợp lệ; không ghi access token hoặc nội dung nhạy cảm không cần thiết.

### 15.3. Metric hữu ích

- Tỷ lệ Permit/Deny/Indeterminate theo action và policy.
- Chênh lệch quyết định v12/v13 trong shadow evaluation.
- Số PDP dùng version cũ, thời gian propagation và lỗi nạp artifact.
- Tỷ lệ 403/503, timeout PDP và lỗi PIP.
- Tỷ lệ job xuất/duyệt bị chặn hoặc backlog tăng sau rollout.
- Số quyền admin hoặc quan hệ chia sẻ bị thu hồi vẫn tạo cached Permit.
- Tác động tới các tenant khác nhau, trong giới hạn dữ liệu quan sát được phép.

Số Deny tăng sau v13 có thể **đúng mục tiêu** vì chặn tự duyệt; cần đối chiếu với loại action, reasonCode và tập use case thay vì tự coi là lỗi. Ngược lại, Deny mới với yêu cầu đọc tài liệu công khai có thể là dấu hiệu target bị áp dụng quá rộng.

## 16. Ma trận kiểm thử vòng đời thay đổi policy

Giả định policy hóa đơn v12 → v13 như phần 7. Có tenant **T-ALPHA** và **T-BETA**, hai Manager **U-17** và **U-29**, các Invoice pending/paid, hai PDP replica và API/worker sử dụng policy.

| # | Tình huống kiểm thử | Kỳ vọng |
|---|---|---|
| 1 | User không xác thực gọi API duyệt | Không thực thi; phản hồi xác thực phù hợp |
| 2 | Manager cùng tenant duyệt hóa đơn pending do đồng nghiệp tạo | Permit ở v12 và v13 |
| 3 | Manager tự duyệt hóa đơn pending | Permit ở v12; Deny ở v13 theo change |
| 4 | Manager T-ALPHA duyệt hóa đơn T-BETA | Deny cả hai phiên bản |
| 5 | User không có invoice:approve:tenant | Deny cả hai phiên bản |
| 6 | Manager duyệt hóa đơn paid | Deny cả hai phiên bản |
| 7 | Principal bị disabled nhưng còn permission | Không được Permit theo guardrail |
| 8 | Thiếu resource.createdBy khi đánh giá v13 | Không tự Permit; lỗi/Indeterminate hoặc Deny tương đương |
| 9 | Policy v13 có cú pháp sai | Không publish artifact lỗi |
| 10 | Action typo invoice:aproove trong rule | Schema/lint/test phát hiện |
| 11 | Rule self-approval áp dụng nhầm invoice:read | Test phát hiện Deny ngoài phạm vi |
| 12 | Global Deny và tenant Permit cùng khớp | Global guardrail không bị vượt |
| 13 | Tenant admin T-ALPHA cố sửa policy T-BETA | Từ chối |
| 14 | Author tự approve khi policy yêu cầu reviewer khác | Từ chối |
| 15 | Publisher staging kích hoạt policy production | Từ chối |
| 16 | Artifact nội dung thay sau approval | Integrity/hash check thất bại |
| 17 | Hai activation cạnh tranh | Compare-and-set/transaction không ghi đè âm thầm |
| 18 | PDP-1 nạp v13, PDP-2 còn v12 | Drift được phát hiện, xử lý theo mức rủi ro |
| 19 | PDP nạp artifact thiếu hash/chữ ký hợp lệ | Không dùng artifact |
| 20 | PEP nhận Permit v12 khi action yêu cầu tối thiểu v13 | Không thực thi |
| 21 | Cached Permit v12 trên yêu cầu tự duyệt | Không dùng sau khi v13 phải có hiệu lực |
| 22 | User bị xóa membership tenant | Không có Permit dựa trên membership cũ ngoài hợp đồng |
| 23 | Document/Invoice đổi owner hoặc status khi đang xử lý | Không cập nhật nhờ kiểm tra hiện hành |
| 24 | PIP không trả creatorId khi v13 yêu cầu | Không mở quyền, ghi lỗi |
| 25 | PDP timeout trong rollout | Fail closed; không side effect |
| 26 | GET list/export vẫn dùng phạm vi cũ | Integration test phát hiện chênh lệch |
| 27 | GraphQL mutation bỏ qua policy | E2E test phát hiện đường bypass |
| 28 | Worker xử lý job tạo trước v13 | Theo chính sách hiệu lực job được thiết kế, không tự dùng quyền lỗi thời |
| 29 | API trả 403 nhưng DB đã duyệt invoice | Test thất bại, phải không có tác dụng phụ |
| 30 | Canary trả Deny bất thường cho use case hợp lệ | Theo dõi/điều tra trước rollout rộng |
| 31 | Rollback v13 → v12 có thể mở lại tự duyệt | Review rủi ro, không tự rollback không kiểm tra |
| 32 | Audit của một Deny sau rollout | policyVersion thực dùng = v13, reason đúng |
| 33 | Audit của publish | Có actor, approval, hash, old/new version, scope |
| 34 | Policy v14 sửa một lỗi v13 nhưng giữ deny-self-approval | Regression test bảo toàn guardrail |

Kiểm thử không chỉ so sánh kết quả **Permit/Deny** ở policy engine. Cần xác minh **HTTP status, payload, trạng thái database, hàng trong collection, file export, queue/job, cache và audit**. Với mọi tình huống không có Permit hợp lệ, số lần gọi thao tác nhạy cảm phải bằng **0**, trừ khi chính sách quy định một workflow tách biệt và đã được cấp quyền riêng.

### 16.1. Bộ test theo dữ liệu đầu vào

~~~text
case                                  v12       v13       accepted change
same-tenant, other creator, pending   Permit    Permit    no
same-tenant, self creator, pending    Permit    Deny      yes
cross-tenant, pending                 Deny      Deny      no
same-tenant, paid                     Deny      Deny      no
no approval permission                Deny      Deny      no
creator unknown in v13                policy-defined error; never auto-Permit
~~~

Nên chạy cùng một bộ fixture trên hai phiên bản, thu thập **decision diff**, rồi phân loại mọi khác biệt thành **được phê duyệt** hoặc **bất thường cần điều tra**.

## 17. Bài tập tình huống

Một SaaS đang dùng policy v20:

> Tenant Admin được export mọi tài liệu của tenant mình.

Một khách hàng yêu cầu chỉ export tài liệu phân loại **internal**; tài liệu **confidential** cần có thêm permission **document:export:confidential**. Đội phát triển tạo v21 nhưng gặp các vấn đề:

- API chi tiết đã dùng v21, endpoint export vẫn gọi policy v20.
- Worker có cached Permit theo tenant từ v20 trong 60 phút.
- PIP chưa cung cấp classification cho một số tài liệu cũ.
- Tenant admin có giao diện tạo rule Permit, có thể bỏ qua điều kiện classification.
- Một PDP replica ở vùng khác chưa nhận v21.

**Câu hỏi:**

1. Phần nào là thay đổi policy definition, phần nào là dữ liệu thuộc tính?
2. Điều kiện nào bắt buộc phải có để v21 không làm lộ confidential?
3. Tại sao endpoint detail và export phải có kiểm thử riêng?
4. Phải xử lý tài liệu thiếu classification thế nào?
5. Những điểm nào cần được invalidated hoặc theo dõi khi rollout?
6. Nếu v21 gây lỗi export hợp lệ, có nên tự rollback về v20 không?

**Gợi ý đáp án:**

1. Rule phân loại/export là policy definition; classification trên từng document là thuộc tính resource do nguồn dữ liệu/PIP quản lý.
2. Ràng buộc cùng tenant, có quyền export, classification hợp lệ, và confidential chỉ được xuất khi có permission tương ứng; global guardrail không cho tenant policy ghi đè.
3. Export là action khác, có thể trả nhiều item/cột và chạy qua worker; việc bảo vệ detail không đảm bảo bảo vệ export.
4. Không tự xem NULL là internal; xử lý dữ liệu thiếu theo policy rõ ràng và **không cấp Permit cho confidential khi không thể xác minh điều kiện**.
5. Làm mới bundle, cached Permit, role/tenant membership, scope job, theo dõi PDP loadedVersion và audit theo policyVersion.
6. Không tự rollback về v20 nếu v20 cho phép xuất confidential quá rộng. Có thể roll-forward phiên bản sửa lỗi, giữ rule bảo vệ và tạm chặn phần chưa thể đánh giá.

## 18. Checklist khi thay đổi policy

- [ ] Yêu cầu thay đổi mô tả hành vi cụ thể và chủ sở hữu được chỉ định.
- [ ] Phân biệt policy definition, role assignment, membership, owner/ACL và thuộc tính ABAC.
- [ ] Có phạm vi subject, action, resource, tenant, context, môi trường rõ.
- [ ] Bảo vệ default deny và các global guardrail không được tenant override.
- [ ] Quy tắc kết hợp Permit/Deny/NotApplicable/Indeterminate đã được đặc tả.
- [ ] Policy mới tạo version và artifact bất biến; approval gắn đúng hash nội dung.
- [ ] Người viết, reviewer, publisher có quyền PAP tối thiểu và có phân tách nhiệm vụ.
- [ ] Static checks, semantic tests, negative tests và decision diff đã chạy.
- [ ] Các thay đổi Deny → Permit được review rõ ràng, không mở phạm vi ngoài dự kiến.
- [ ] Các thay đổi Permit → Deny có đánh giá ảnh hưởng nghiệp vụ và job đang chạy.
- [ ] REST/GraphQL, list/count/search/export/bulk và worker được kiểm thử phù hợp.
- [ ] Shadow/canary/rollout có kế hoạch theo mức độ rủi ro của policy.
- [ ] PDP xác minh artifact; active/loaded/evaluated version được theo dõi.
- [ ] Cache decision, permission, membership và dữ liệu dẫn xuất có cơ chế invalidation.
- [ ] Có yêu cầu về thời gian thu hồi và xử lý stale Permit cho action nhạy cảm.
- [ ] Khi PDP/PIP lỗi hoặc version cũ, PEP không chấp nhận Permit không đáng tin.
- [ ] API không đọc/trả dữ liệu nhạy cảm hoặc gây side effect trước Permit cuối cùng.
- [ ] Có audit về thay đổi policy và audit về quyết định runtime.
- [ ] Có runbook rollback/roll-forward không tái mở lỗ hổng cũ.
- [ ] Sau phát hành kiểm tra lại các ca bảo mật và theo dõi metric bất thường.

## Ghi nhớ

**Thay đổi policy là quản lý một biến đổi có chủ đích của tập quyết định authorization**, không chỉ sửa cấu hình. Cần xác định đúng **subject – action – resource – context**, phân biệt thay rule với thay dữ liệu quyền, review **decision diff**, kiểm thử Permit/Deny ở cả policy engine và điểm thực thi, phát hành có phiên bản và theo dõi các PDP đã nhận phiên bản nào. Với RBAC, ABAC, quyền cấp đối tượng và tenant, mọi lần thay đổi đều phải giữ ranh giới an toàn, có khả năng thu hồi quyền, kiểm toán và xử lý fail closed khi chưa có Permit hợp lệ.
