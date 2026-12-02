# Orphan resource — Phát hiện và xử lý tài nguyên mất chủ sở hữu

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền luôn xét **principal, action, resource và context**. Ở chương **Ownership**, owner có thể tham gia quyết định RBAC/ABAC hoặc quan hệ cấp quyền theo đối tượng. Tuy nhiên, user có thể rời tenant, bị khóa, bị xóa, chuyển công tác hoặc mất quyền; khi đó resource vẫn có thể tồn tại nhưng không còn owner đủ điều kiện theo chính sách.

Bài **Orphan resource** giúp người học:

1. Phân biệt **không có owner**, **owner không còn hợp lệ**, **thiếu đầu mối chịu trách nhiệm**, với resource vốn **không cần owner cá nhân**.
2. Nhận diện nguyên nhân orphan ở user/group/service principal/tenant và trong quá trình chuyển quyền, nhập dữ liệu hoặc đồng bộ bất đồng bộ.
3. Thiết kế kiểm tra quyền theo chủ thể–hành động–tài nguyên–ngữ cảnh mà **không tự tạo ALLOW** khi owner vắng mặt.
4. Xây dựng cách phát hiện, cách ly, phục hồi/chuyển chủ có thẩm quyền và xử lý cuối vòng đời.
5. Áp dụng SQL, TypeScript, transaction, kiểm toán và test để tránh **dangling owner**, **last-owner removal**, race/TOCTOU và quyền sai tenant.
6. Phân tích multi-owner, group owner, service owner, retention/legal hold, grant độc lập và cache/replica cũ.

## 1. Orphan resource là gì?

Trong bảo mật và phân quyền, **orphan resource** là tài nguyên không còn chủ sở hữu hoặc đầu mối chịu trách nhiệm **hợp lệ theo mô hình ownership bắt buộc của hệ thống**.

Ví dụ project **project-17** ở tenant **north** bắt buộc có một owner là user còn active trong tenant:

~~~text
Trước:
  project:project-17
      ownerUserId = usr-81

  user:usr-81
      active = true
      membership(tenant:north) = active

Sau offboarding:
  project:project-17
      ownerUserId = usr-81       (tham chiếu cũ còn đó)
  user:usr-81
      membership(tenant:north) = revoked

Câu hỏi:
  Owner hiện còn hợp lệ không?
  Ai được tiếp quản và bằng quyền nào?
  Resource và dữ liệu sẽ được bảo vệ ra sao trong lúc chờ phục hồi?
~~~

**Owner ID còn trong database không chứng minh owner đang hợp lệ.** Ngược lại, **ownerUserId=null** không tự chứng minh resource có lỗi nếu loại tài nguyên được thiết kế là **tenant-owned** hoặc **system-owned** và không bắt buộc owner cá nhân.

### 1.1. Các trường hợp dễ nhầm

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Unassigned** | Resource yêu cầu owner nhưng chưa được gán | Ứng viên orphan |
| **Dangling reference** | ownerId trỏ tới principal đã bị hard-delete | Lỗi toàn vẹn và khả năng orphan |
| **Owner ineligible** | User còn tồn tại nhưng mất tenant membership bắt buộc | Có thể orphan theo policy |
| **Owner suspended** | User bị khóa tạm thời | Có thể cần recovery; không luôn coi là owner đã mất |
| **Owner group empty** | Group owner không còn thành viên đủ điều kiện | Cần xét định nghĩa trách nhiệm; không mặc nhiên orphan |
| **Owner khác còn hiệu lực** | Một trong hai đồng owner nghỉ việc | Không orphan nếu vẫn đáp ứng số owner tối thiểu |
| **Ownerless by design** | Cấu hình chung do tenant quản lý | Không phải lỗi khi policy cho phép |
| **Mất một grant** | User mất role editor nhưng vẫn có owner hợp lệ | Chưa chắc là orphan |
| **Không ai truy cập được** | Policy DENY hoặc hệ thống lỗi dù owner còn tồn tại | Vấn đề khả dụng/authorization, không nhất thiết owner bị mất |
| **Storage orphan** | Blob không còn document tham chiếu | Khác orphan ownership, dù cần xử lý vòng đời riêng |

**Orphan là một kết luận theo resource type và policy**, không đơn thuần là phép kiểm tra SQL **owner_id IS NULL**.

### 1.2. Owner khác creator, admin và custodian

- **Creator/createdBy:** ai đã tạo tài nguyên, thường là metadata lịch sử.
- **Owner:** chủ thể được gán quan hệ trách nhiệm hoặc một tập quyền theo chính sách.
- **Administrator:** role quản trị trong scope, không tự sở hữu mọi tài nguyên.
- **Custodian/steward:** đầu mối vận hành, phục hồi hoặc tuân thủ; có thể không được đọc nội dung.
- **Tenant owner:** tổ chức/phạm vi sở hữu dữ liệu; không đồng nghĩa toàn bộ user của tenant có quyền.
- **Service principal:** danh tính workload tạo hoặc quản lý tài nguyên theo phạm vi được cấp, không mặc định là owner người dùng.

**Không mặc định gán owner bằng creator, người sửa gần nhất, user đang gọi API hoặc admin đầu tiên tìm thấy.** Những phương án đó có thể tạo quyền ngoài ý muốn.

## 2. Nguyên nhân tạo orphan resource

| Nguyên nhân | Tình huống | Hậu quả |
| --- | --- | --- |
| Offboarding | User cuối cùng sở hữu workspace rời tenant | Thiếu đầu mối quản trị |
| Hard-delete principal | Bản ghi tài nguyên còn ID đã xóa | Dangling owner reference |
| Account deactivation | Principal bị khóa nhưng relation chưa cập nhật | Policy owner-derived dễ dùng dữ liệu cũ |
| Membership revoked | Owner vẫn active nhưng không còn thuộc tenant nguồn | Nguy cơ vượt tenant |
| Group deleted | Folder có owner là group đã giải thể | Không còn relation owner hợp lệ |
| Empty owner group | Group vẫn tồn tại, không còn thành viên quản lý | Có thể không có người chịu trách nhiệm |
| Service principal retired | Integration/job owner bị vô hiệu | Resource kỹ thuật vẫn tồn tại |
| Transfer không nguyên tử | Xóa owner cũ rồi thêm owner mới gặp lỗi | Khoảng trống quyền sở hữu |
| Hai request đồng thời | Hai owner cùng xóa mình sau khi kiểm tra còn owner khác | Mất owner cuối |
| Import/migration | Resource mang owner ID không mapping được | Orphan phát hiện muộn |
| Tenant merge/split | Principal chuyển tenant khác | Scope của quan hệ bị sai |
| Policy đổi | Mới yêu cầu owner bắt buộc/loại owner khác | Một số resource trở thành orphan theo rule mới |
| Async propagation trễ | DB đổi nhưng graph/authorization cache vẫn cũ | Quyền cũ tiếp tục hoặc owner mới chưa có hiệu lực |
| Partial create | Resource commit nhưng ownership insert thất bại | Resource sống nhưng chưa được gán owner |

### 2.1. Có thể có nhiều ý nghĩa của ownership

~~~text
resource: financial-report-17
    tenantOwner = north
    businessOwner = department:finance
    custodian = service:storage
    approvalOwner = user:usr-81
~~~

Nếu **approvalOwner** rời tổ chức, báo cáo có thể trở thành orphan đối với **quy trình phê duyệt**, nhưng vẫn có tenant owner và technical custodian hợp lệ.

Nên mô hình hóa **loại ownership và quyền đi kèm** thay vì đặt một field owner duy nhất rồi suy “owner có mọi quyền”.

## 3. Mô hình dữ liệu ownership

### 3.1. Một owner trực tiếp

~~~text
documents(
  id,
  tenant_id,
  owner_user_id,
  lifecycle_status,
  version
)
~~~

Ưu điểm: đơn giản. Hạn chế:

- **owner_user_id** có thể null hoặc dangling nếu schema cho phép;
- foreign key tới users **không bảo đảm active membership đúng tenant**;
- không diễn đạt được đồng owner, owner group hoặc trách nhiệm thay thế;
- cập nhật owner vẫn cần authorization và kiểm tra successor.

### 3.2. Nhiều owner qua bảng quan hệ

~~~text
resource_owners(
  resource_id,
  tenant_id,
  subject_type,    # user / group / service
  subject_id,
  active,
  expires_at,
  granted_by,
  version
)
~~~

Tài nguyên có thể yêu cầu một hoặc nhiều owner hợp lệ. **Đếm số row active là chưa đủ** nếu principal đã bị khóa, membership mất, group bị xóa hoặc grant hết hạn.

### 3.3. Ownership ở cấp tổ chức

Một resource có thể luôn thuộc tenant theo chính sách, không yêu cầu owner cá nhân. Khi đó **ownerUserId=null** là trạng thái bình thường. Tuy nhiên, quyền quản lý/đọc/xóa vẫn phải được cấp qua role/permission **đúng scope**, không tự mở quyền cho mọi user trong tenant.

### 3.4. Bất biến của loại resource

Giả sử project active bắt buộc có ít nhất một owner đủ điều kiện:

~~~text
project.ownerRequired == true

INVARIANT:
  owner subject type được hỗ trợ;
  owner hiện active và được quyền ở đúng tenant;
  owner relation chưa revoke/expired;
  số owner hợp lệ >= 1 khi project active;
  ngoại lệ transfer_pending có workflow và hạn xử lý rõ.
~~~

Đây là bất biến nghiệp vụ cần được kiểm tra **ở thời điểm thay đổi dữ liệu** hoặc bằng cơ chế đồng bộ nhất quán. Nếu hệ thống hỗ trợ giai đoạn transition, phải định nghĩa trạng thái và thời hạn; không để một ngoại lệ chờ chuyển giao tồn tại vô hạn.

## 4. Ownership không phải đường cấp quyền vô điều kiện

Một rule **không an toàn**:

~~~text
PERMIT document.read IF principal.id == resource.ownerUserId
~~~

Nếu usr-81 đã rời tenant north nhưng userId vẫn tồn tại, rule trên có thể tiếp tục cho phép đọc tài liệu north, bỏ qua tenant membership, trạng thái tài khoản và revoke.

Một rule minh họa chặt hơn:

~~~text
PERMIT document.read IF
  principal.active == true
  AND resource.tenantId được server xác minh
  AND principal có tenant membership/ủy quyền còn hiệu lực
  AND owner relationship còn hợp lệ với resource này
  AND owner relation được phép cấp action document.read
  AND không có DENY/ABAC condition ngăn truy cập
~~~

**Không được suy owner có toàn quyền.** Một owner có thể quản lý chia sẻ nhưng vẫn không được xóa tài liệu đang legal hold, xuất dữ liệu restricted hoặc chuyển tenant không được phê duyệt.

### 4.1. Khi owner mất hiệu lực

- Không coi resource là **public** chỉ vì owner null.
- Không cấp quyền cho user đang thực hiện request.
- Không tự chuyển owner sang creator/admin mặc định.
- Có thể tiếp tục cho phép grant **độc lập** như viewer/reader nếu policy rõ ràng và đáp ứng điều kiện.
- Có thể chặn update/delete/share trong trạng thái quarantine.
- Cho phép **recovery** theo một permission riêng, giới hạn vào đúng tenant/resource.
- Không xóa dữ liệu chỉ vì orphan; cần xét retention, legal hold và nghĩa vụ nghiệp vụ.

**Fail closed nghĩa là không thực hiện action được bảo vệ khi thiếu PERMIT đáng tin**, không phải xóa resource hoặc chặn mọi thao tác kiểm kê/phục hồi có thẩm quyền.

## 5. Phân loại tình trạng orphan

| Trạng thái | Điều đã được xác minh | Hành động hợp lý |
| --- | --- | --- |
| **healthy** | Owner còn đủ điều kiện | Xét policy bình thường |
| **unassigned** | Không có owner nhưng resource yêu cầu owner | Đưa vào assignment/recovery |
| **dangling_owner** | Owner ID không resolve được | Không dùng grant owner, kiểm tra dữ liệu |
| **owner_inactive** | Owner suspended/deactivated | Xét lifecycle policy, phục hồi nếu cần |
| **owner_outside_tenant** | Membership yêu cầu không còn | Không cấp quyền qua owner cũ |
| **empty_owner_group** | Group không có người chịu trách nhiệm | Kiểm tra yêu cầu ownership; có thể cần custodian |
| **transfer_pending** | Đang chờ người nhận và approval | Quy tắc tạm thời, hạn xử lý |
| **quarantined** | Đã phát hiện rủi ro cần cách ly | Chỉ action khôi phục có thẩm quyền |
| **recovered** | Có owner mới, đã kiểm chứng | Re-evaluate permission, invalidation |
| **unknown** | PIP/relationship service lỗi | INDETERMINATE, không coi là healthy |

**Known missing** khác **unknown**: đã truy vấn và xác định không có owner khác với không thể truy vấn vì timeout. Không biến unknown thành **owner = currentUser** hoặc gán một owner phỏng đoán.

## 6. Owner mất khi offboarding hoặc tenant đổi

Một quy trình offboarding nên kiểm kê tài nguyên thuộc ownership của user trước khi tháo membership/role, trừ tình huống khẩn cấp buộc khóa credential ngay.

~~~mermaid
flowchart TD
    A["Offboarding principal"] --> B["Kiểm kê resource/ownership"]
    B --> C["Kiểm tra tenant, legal hold, loại chủ thể"]
    C --> D{"Còn owner hợp lệ khác?"}
    D -->|"Có"| E["Xác minh invariant còn thỏa"]
    D -->|"Không"| F["Tạo workflow transfer/recovery"]
    F --> G{"Đã nhận và phê duyệt?"}
    G -->|"Có"| H["Commit owner mới atomically"]
    G -->|"Chưa"| I["Quarantine hoặc giữ quản lý hạn chế"]
    E --> J["Revoke membership/credential/grant"]
    H --> J
    I --> J
    J --> K["Invalidate authorization cache/index"]
    K --> L["Audit, reconcile, đóng quy trình"]
~~~

Nếu principal bị xâm nhập, **khóa quyền đăng nhập ngay** quan trọng hơn giữ user hoạt động chỉ để chuyển owner. Có thể khóa trước và chuyển các resource sang trạng thái recovery có kiểm soát.

### 6.1. Tenant đóng, hợp nhất hoặc chia tách

Tenant shutdown, merge hoặc split phải có quy trình về export, legal hold, deletion, retention và chuyển quyền. Không tự chuyển tài nguyên sang tenant khác vì owner user đã đổi tenant. Cần **mapping có thẩm quyền**, scope và phê duyệt; trùng tên group hoặc userId không đủ tạo quan hệ hợp lệ.

## 7. Liên hệ với RBAC, ABAC, ACL và ReBAC

| Mô hình | Owner vắng mặt tác động thế nào? | Điều phải kiểm tra |
| --- | --- | --- |
| **RBAC** | User từng owner vẫn có role ở tenant khác | Role binding đúng tenant/scope, không tái dùng role toàn cục |
| **ABAC** | Điều kiện ownerId == principal.id có thể dựa owner cũ | Principal active, membership, owner relation có thẩm quyền |
| **ACL** | Có thể còn viewer độc lập với owner | Không tự promote viewer thành owner |
| **ReBAC** | Owner là group/chuỗi quan hệ; group mất member | Tập owner hiệu lực và rule inheritance |
| **Field-level** | Recovery admin được phép đổi owner nhưng không được đọc salary/secret | Tách permission recovery khỏi content-read |
| **Service principal** | Workload owner bị retire | Recovery và credential rotation có phạm vi |
| **Delegation** | Job được queue trước khi owner mất quyền | Quyền hiện hành hoặc delegated grant có hạn |
| **Tenant** | Owner user chuyển sang tenant khác | Tenant thực và cross-tenant policy, không suy quyền |

Không gán orphan cho **người chỉnh sửa cuối** hoặc **người có quyền đọc rộng**. Một viewer có thể được xem nhưng không được transfer ownership.

### 7.1. Quyền recovery tách biệt

Ví dụ permission có thể gồm:

~~~text
resource.owner.inspect_metadata
resource.owner.recover
resource.owner.transfer
resource.owner.quarantine
resource.owner.release_quarantine
resource.owner.audit
~~~

**resource.owner.recover** không tự cấp **resource.read_content**, **credential.export** hoặc quyền xóa dữ liệu. Có thể chuyển ownership bằng metadata và approval mà không xem nội dung nhạy cảm.

## 8. Quy trình phục hồi an toàn

### 8.1. Các lựa chọn

| Biện pháp | Trường hợp dùng | Điều kiện |
| --- | --- | --- |
| **Reassign owner** | Có người/nhóm kế nhiệm | Actor có recover/transfer, successor hợp lệ, audit |
| **Co-owner / multi-owner** | Cần continuity | Cardinality, role và trách nhiệm được định nghĩa |
| **Tenant custodian** | Cần giữ resource chưa có owner cá nhân | Custodian chỉ có quyền quản lý phù hợp |
| **Quarantine** | Owner không đáng tin, dữ liệu nhạy cảm | Chặn action nguy hiểm, lối ra có phê duyệt |
| **Archive** | Resource hết dùng nhưng cần lưu | Retention, truy cập archive, legal hold |
| **Delete** | Resource thật sự được phép hủy | Kiểm tra retention/hold, xác nhận thẩm quyền |
| **Investigation** | Không xác định được owner vì PIP lỗi | Không tự gán lại theo suy đoán |

### 8.2. Transfer có kiểm soát

~~~mermaid
sequenceDiagram
    participant M as Authorized manager
    participant E as Recovery API / PEP
    participant P as PDP
    participant S as Resource + ownership store
    participant A as Audit
    participant C as Cache / Search

    M->>E: POST recovery request
    E->>S: Load resource, tenant, owner state, version
    S-->>E: Trusted metadata
    E->>P: authorize owner.recover
    P-->>E: PERMIT / DENY / INDETERMINATE
    alt PERMIT + approved successor
        E->>S: Conditional ownership transfer
        S-->>E: committed or conflict
        E->>A: old/new owner, actor, outcome
        E->>C: invalidate/reconcile revisions
    else no valid authorization
        E->>A: blocked and reason
    end
    E-->>M: Actual result
~~~

Một **PERMIT cho transfer** không chứng minh transfer đã commit. Nếu DB trả conflict, audit cần ghi conflict; nếu cache chưa đồng bộ, không nói ownership đã có hiệu lực ở mọi điểm thực thi.

### 8.3. Break glass không phải bypass tùy ý

Nếu tài nguyên không còn owner hợp lệ, tổ chức có thể có cơ chế **emergency recovery** do nhóm được ủy quyền dùng. Nó vẫn phải:

- Có permission đúng tenant và resource type.
- Có lý do, phê duyệt hoặc cơ chế khẩn cấp đã được định nghĩa.
- Bảo vệ xác thực, giới hạn thời gian, trách nhiệm giải trình và audit độc lập.
- Hạn chế truy cập nội dung nếu chỉ cần đổi owner.
- Có rà soát hậu kiểm.

**Break glass là một đường chính sách riêng có kiểm soát**, không phải tùy tiện bỏ qua authorization.

## 9. SQL phát hiện orphan candidate bằng dữ liệu có thẩm quyền

Để quan sát, giả sử ứng dụng có **một owner là user** cho mỗi document và owner bắt buộc khi document active.

~~~text
documents(
  id, tenant_id, owner_user_id,
  owner_required, lifecycle_status, version
)

tenant_users(
  tenant_id, user_id, status
)
~~~

Bảng **tenant_users** biểu diễn membership của user trong tenant. **Status = active** là điều kiện eligibility trong ví dụ. Một sản phẩm có thể cho phép owner đang tạm ngưng vẫn được giữ trách nhiệm; khi đó cần thay đổi định nghĩa, không sao chép quy tắc active này nguyên xi.

~~~sql
SELECT
    d.id,
    d.tenant_id,
    d.owner_user_id,
    d.version,
    CASE
      WHEN d.owner_user_id IS NULL
        THEN 'unassigned'
      WHEN m.user_id IS NULL
        THEN 'owner_membership_missing'
      WHEN m.status <> 'active'
        THEN 'owner_ineligible'
      ELSE 'healthy'
    END AS ownership_state
FROM documents AS d
LEFT JOIN tenant_users AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = d.owner_user_id
WHERE d.owner_required = TRUE
  AND d.lifecycle_status = 'active'
  AND (
    d.owner_user_id IS NULL
    OR m.user_id IS NULL
    OR m.status <> 'active'
  )
ORDER BY d.tenant_id, d.id;
~~~

**Ý nghĩa:** Query này trả danh sách **ứng viên cần kiểm tra hoặc phục hồi** theo định nghĩa chỉ hỗ trợ owner là user active. Nó **không tự cấp quyền**, không sửa owner, cũng không thể khẳng định tài nguyên chắc chắn orphan nếu còn các loại owner khác hoặc workflow đặc biệt.

### 9.1. Những giới hạn của query

- Nếu group/service principal hoặc đồng owner được hỗ trợ, cần kiểm tra **tập các owner hợp lệ**, không chỉ owner_user_id.
- Membership missing khác user global record missing. Query này không phân biệt chúng.
- Nếu tenant đang offboarding, pending transfer hoặc archived, quy tắc ownerRequired có thể khác.
- Status có thể thay đổi đồng thời; một lần scan chỉ phản ánh snapshot tương ứng, không chứng minh quyền tại thời điểm mutation.
- Không cần và không nên log dữ liệu nội dung tài liệu khi kiểm kê orphan.
- Nếu PIP timeout, query không chạy hoặc kết quả thiếu, phải báo **scan incomplete**, không coi danh sách trống là không có orphan.

### 9.2. Kiểm tra đa owner

Với bảng **resource_owners**, một phép đo tốt cần hỏi:

~~~text
eligibleOwnerCount(resource) =
  số principal distinct
  có relationship owner còn hiệu lực,
  đúng tenant/resource,
  đúng subject type,
  principal/group/service đủ điều kiện theo policy,
  không expired/revoked.
~~~

Bất biến: **eligibleOwnerCount >= minRequiredOwners** khi resource active.

Đếm row bằng COUNT(*) không đủ: một group owner có thể bị xóa, hai tuple có thể trỏ cùng principal, hoặc một principal user đã bị vô hiệu hóa. Với group owner, phải quy định nhóm rỗng có được xem là owner hợp lệ hay không theo mục đích nghiệp vụ. Việc nhóm rỗng có thể vẫn là một đối tượng sở hữu có nghĩa về pháp lý/quản trị; không tự tuyên bố orphan khi policy chưa định nghĩa.

## 10. Cập nhật owner an toàn: atomicity, concurrency và last-owner rule

Một kiểu lỗi race:

~~~text
Ban đầu: owners = {An, Bình}

Request A: An muốn xóa mình; thấy Bình vẫn là owner -> OK.
Request B: Bình muốn xóa mình; thấy An vẫn là owner -> OK.

Cả hai commit:
  owners = {}
  => resource mất owner cuối
~~~

Nếu ứng dụng yêu cầu luôn có ít nhất một owner, **kiểm tra COUNT ở application trước hai transaction riêng không đủ**. Cần xử lý đồng thời ở điểm commit, ví dụ khóa row resource chung, dùng transaction isolation thích hợp hoặc ràng buộc dữ liệu đã được thiết kế.

### 10.1. Quy tắc không thể xóa owner cuối

Tại API thay đổi owner:

1. Xác thực actor và permission **resource.owner.transfer/manage**.
2. Xác minh resource ID, tenant thực, owner set và status từ server.
3. Kiểm tra successor/owner còn lại có đủ điều kiện trong tenant.
4. Kiểm tra version, quan hệ owner và số lượng owner tối thiểu **trong phạm vi transaction nhất quán**.
5. Ghi thay đổi và audit/outbox cùng transaction khi có thể.
6. Commit rồi mới phản hồi thành công; nếu conflict, yêu cầu tải lại trạng thái.
7. Invalidate/đối soát permission cache, search index, group graph và token liên quan.

Một phương án là **gắn mọi transaction thay ownership của một resource với khóa của row resource** để hai request không thể cùng vượt bất biến last-owner. Không chỉ đặt một unique constraint; uniqueness ngăn duplicate owner, nhưng **không ngăn zero owner**.

### 10.2. Ví dụ PostgreSQL chuyển owner đơn

Giả sử chỉ có **một owner user**, owner mới bắt buộc active trong đúng tenant. Đây là ví dụ về **mutation có kiểm soát**, không phải cơ chế authorization đầy đủ:

~~~sql
BEGIN;

-- Bước 1: server đã xác thực actor và kiểm tra quyền recover/transfer;
-- với yêu cầu chống revoke đồng thời, cần kiểm tra trạng thái quyền
-- trong domain giao dịch/đồng bộ phù hợp, không chỉ tin PERMIT cũ.

-- $1: resource_id
-- $2: tenant_id thực đã xác minh
-- $3: expected_owner_user_id (có thể NULL)
-- $4: proposed_new_owner_user_id đã validate
-- $5: expected_resource_version

SELECT id, owner_user_id, version
FROM documents
WHERE id = $1 AND tenant_id = $2
FOR UPDATE;

-- Ứng dụng phải kiểm tra row tồn tại và version/expected owner khớp.
-- Nếu không, ROLLBACK.

SELECT user_id
FROM tenant_users
WHERE tenant_id = $2
  AND user_id = $4
  AND status = 'active'
FOR SHARE;

-- Nếu successor không hợp lệ: ROLLBACK.

UPDATE documents
SET owner_user_id = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND owner_user_id IS NOT DISTINCT FROM $3
  AND version = $5
RETURNING id, tenant_id, owner_user_id, version;

-- Phải kiểm tra UPDATE trả đúng 1 dòng.
-- Nếu 0 dòng: ROLLBACK, không ghi thành công.

INSERT INTO audit_outbox (
    event_id, event_type, resource_id, tenant_id,
    created_at
) VALUES (
    gen_random_uuid(), 'document_owner_transferred',
    $1, $2, CURRENT_TIMESTAMP
);

-- Ví dụ tối giản: production còn cần actor, old/new owner,
-- approval, requestId, revision, policyVersion, reason, schemaVersion.
COMMIT;
~~~

**Những điều cần bổ sung trước khi dùng:**

- Không tự tin rằng việc **SELECT ... FOR SHARE** trên membership luôn ngăn mọi thay đổi status theo cách mong muốn; transaction và thao tác offboarding phải có giao thức khóa/phiên bản nhất quán.
- Nếu actor có PERMIT dựa trên role/relationship ở database khác, transaction trên documents **không tự giải quyết TOCTOU của grant đó**.
- Nếu owner hiện tại bị hard-delete và owner ID không còn, vẫn cần đánh giá workflow recovery; **expectedOwner** từ client không phải bằng chứng về quyền.
- Đối với nhiều owner hoặc group owner, phải dùng một thuật toán và schema khác; câu lệnh chỉ phù hợp model một owner user.
- Outbox insert phải **ở cùng transaction**; báo success chỉ khi commit thành công và định nghĩa rõ trạng thái event delivery.
- Không tự xóa legal hold hoặc bỏ qua retention khi thay owner.

### 10.3. Foreign key và unique constraint

Có thể bảo vệ một số bất biến tại database:

~~~sql
-- Ví dụ cấu trúc minh họa, không phải migration hoàn chỉnh.
-- Yêu cầu tenant_users có khóa UNIQUE(tenant_id, user_id).
ALTER TABLE documents
ADD CONSTRAINT owner_same_tenant_ref
FOREIGN KEY (tenant_id, owner_user_id)
REFERENCES tenant_users (tenant_id, user_id);
~~~

Foreign key hỗ trợ chặn reference không tồn tại hoặc khác tenant. Nhưng:

- Nếu owner_user_id cho phép NULL, FK thường **không buộc có owner**.
- FK không chứng minh **status='active'**.
- FK không chứng minh chủ thể có permission làm owner hay quan hệ còn hạn.
- Hard-delete membership có thể bị FK chặn; cần thiết kế offboarding/soft delete hợp lý.
- Với bảng nhiều owner, bảo đảm **ít nhất một owner hợp lệ** cần chiến lược nghiệp vụ và transaction, không chỉ foreign key.

Dùng FK là **một lớp toàn vẹn**, không thay thế authorization server-side.

## 11. TypeScript: đánh giá trạng thái owner từ bằng chứng đáng tin

Ví dụ code sau tách:

- **Owner state**: phân loại thông tin về owner.
- **Authorization decision**: xét action cụ thể, gồm grant độc lập và recovery permission.
- **Enforcement**: PEP chỉ thực thi khi có PERMIT gắn đúng request.

Các trường owner/resource được giả định lấy từ repository/PIP do server kiểm soát.

### 11.1. Mô hình dữ liệu

~~~typescript
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type OwnerState =
  | "healthy"
  | "unassigned"
  | "dangling"
  | "inactive"
  | "outside_tenant"
  | "unknown";

type Evidence<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Resource = {
  id: string;
  tenantId: string;
  type: "document";
  ownerRequired: boolean;
  ownerUserId: string | null;
  lifecycle: "active" | "quarantined" | "archived";
  legalHold: boolean;
  version: number;
};

type OwnerRecord = {
  id: string;
  active: boolean;
  tenantMembershipActive: boolean;
};

type Context = {
  approvedRecovery: boolean;
  mfaVerified: boolean;
};

type AuthorizationEvidence = {
  // Những giá trị này phải do PDP/server adapter tạo.
  directReadGrant: Evidence<boolean>;
  ownerReadAllowedByPolicy: Evidence<boolean>;
  recoveryGrant: Evidence<boolean>;
};

type Input = {
  principal: Principal;
  resource: Resource;
  owner: Evidence<OwnerRecord | null>;
  authz: AuthorizationEvidence;
  context: Context;
};
~~~

### 11.2. Phân loại orphan

~~~typescript
function classifyOwner(input: Input): OwnerState {
  const { resource, owner } = input;

  if (!resource.ownerRequired) {
    // Tài nguyên không yêu cầu owner cá nhân.
    // Trạng thái healthy chỉ có nghĩa không có vi phạm invariant này.
    return "healthy";
  }

  if (resource.ownerUserId === null) return "unassigned";
  if (owner.kind === "unavailable") return "unknown";

  const record = owner.value;
  if (record === null || record.id !== resource.ownerUserId) {
    return "dangling";
  }
  if (!record.active) return "inactive";
  if (!record.tenantMembershipActive) return "outside_tenant";
  return "healthy";
}
~~~

**Hàm không phân biệt tạm suspend và offboarding vĩnh viễn**. Đó là lựa chọn giản lược. Chính sách thực tế có thể giữ status riêng và không xem resource là orphan trong khoảng thời gian tạm khóa.

### 11.3. Không dùng owner state làm lối cấp quyền

~~~typescript
function knownTrue(value: Evidence<boolean>): boolean {
  return value.kind === "known" && value.value === true;
}

function authorize(
  input: Input,
  action: "document.read" | "document.recover_owner"
): Decision {
  const { principal, resource, authz, context } = input;

  if (!principal.active) return "DENY";
  if (resource.lifecycle === "archived") return "DENY";

  // Không dùng tenant tự khai từ client.
  if (principal.activeTenantId !== resource.tenantId) return "DENY";

  const ownerState = classifyOwner(input);
  if (ownerState === "unknown") return "INDETERMINATE";

  if (action === "document.recover_owner") {
    // Recovery chỉ dành cho tài nguyên đã xác định cần khôi phục;
    // chuyển chủ thông thường phải dùng permission/workflow transfer riêng.
    if (ownerState === "healthy") return "DENY";
    // Permission recovery độc lập với owner; cần approval + MFA.
    if (authz.recoveryGrant.kind === "unavailable") {
      return "INDETERMINATE";
    }
    if (!knownTrue(authz.recoveryGrant)) return "DENY";
    if (!context.approvedRecovery || !context.mfaVerified) {
      return "DENY";
    }
    // Ngoài ví dụ cần validate successor và transaction.
    return "PERMIT";
  }

  // Document read không tự đồng nghĩa owner recovery.
  if (resource.lifecycle === "quarantined") return "DENY";

  if (
    authz.directReadGrant.kind === "unavailable" ||
    authz.ownerReadAllowedByPolicy.kind === "unavailable"
  ) return "INDETERMINATE";

  // Một grant độc lập có thể cho phép đọc dù resource orphan,
  // nếu policy của ứng dụng cho phép và không có DENY khác.
  if (knownTrue(authz.directReadGrant)) return "PERMIT";

  if (
    ownerState === "healthy" &&
    resource.ownerUserId === principal.id &&
    knownTrue(authz.ownerReadAllowedByPolicy)
  ) {
    return "PERMIT";
  }

  return "NOT_APPLICABLE";
}
~~~

**Các điều kiện của ví dụ:**

1. Principal, tenant, resource và owner đều phải từ nguồn tin cậy. **ownerUserId** trong JSON từ client không được dùng làm metadata thật.
2. Recovery grant là một quyền riêng **trên đúng resource/tenant**, không phải cờ boolean do client tạo. Hàm minh họa chỉ thể hiện ngữ nghĩa, chưa chứng minh grant đó hợp lệ.
3. Chính sách thực tế có thể yêu cầu **DENY tường minh, legal hold, classification, role binding, field-level permissions hoặc context khác** ngay cả khi directReadGrant=true. Chúng phải được PDP/adapter kết hợp trước khi tạo bằng chứng PERMIT.
4. **resource.ownerRequired=false** được phân loại healthy chỉ cho kiểm tra bất biến owner bắt buộc; nó **không tạo owner grant** vì ownerUserId vẫn được kiểm tra khi authorize read.
5. Hàm minh họa không tự xử lý workflow approval storage, quota, thời điểm grant hết hạn, account disabled khác hoặc transfer race.
6. **Unknown owner state** dẫn tới INDETERMINATE; với thao tác cần owner mà nguồn dữ liệu không có, PEP phải fail closed.
7. Nếu recovery phải hoạt động ngay cả khi owner lookup lỗi, cần một **policy và nguồn dữ liệu recovery độc lập có thẩm quyền**, không được sửa ví dụ thành “owner unknown thì auto PERMIT”. Cơ chế đó vẫn cần giới hạn scope, approvals và audit.
8. Với tài liệu archived/quarantined, phải định nghĩa rõ action nào còn được thực hiện. Bài ví dụ cho phép recovery ở quarantined, nhưng không ở archived.
9. Trạng thái **legalHold** không cho phép xóa; ví dụ không có action delete. Nếu thêm action xóa, phải áp dụng legalHold ở đường thực thi.
10. Không áp dụng trực tiếp cho multi-owner/group/service owner; cần thuật toán eligibility tương ứng.

### 11.4. PEP và transaction là hai trách nhiệm riêng

~~~typescript
type RecoveryRequest = {
  resourceId: string;
  nextOwnerUserId: string;
  expectedVersion: number;
};

interface RecoveryServices {
  loadTrustedInput(
    actor: Principal,
    resourceId: string
  ): Promise<Input>;

  isEligibleSuccessor(
    newOwnerId: string,
    tenantId: string
  ): Promise<boolean>;

  transferOwnerAtomically(
    actorId: string,
    resourceId: string,
    tenantId: string,
    nextOwnerId: string,
    expectedVersion: number
  ): Promise<"committed" | "conflict">;
}

async function recoverOwner(
  actor: Principal,
  req: RecoveryRequest,
  services: RecoveryServices
): Promise<"committed" | "conflict" | "denied"> {
  const input = await services.loadTrustedInput(actor, req.resourceId);
  if (input.principal.id !== actor.id ||
      input.resource.id !== req.resourceId) {
    return "denied";
  }

  if (authorize(input, "document.recover_owner") !== "PERMIT") {
    return "denied";
  }

  if (!await services.isEligibleSuccessor(
    req.nextOwnerUserId, input.resource.tenantId
  )) {
    return "denied";
  }

  return services.transferOwnerAtomically(
    actor.id,
    input.resource.id,
    input.resource.tenantId,
    req.nextOwnerUserId,
    req.expectedVersion
  );
}
~~~

**Đây là contract minh họa.** Quan trọng nhất là implementation của **transferOwnerAtomically** phải kiểm tra lại invariants/version/approval cần thiết **ở điểm commit**, tránh TOCTOU. Một lần kiểm tra **isEligibleSuccessor** trước transaction không đủ nếu membership của successor có thể thay đổi ngay sau đó.

API phải validate request payload và quyền actor; transaction phải không cho sửa tenant/resource ID từ client. Cần ghi audit rằng **committed** chỉ khi transaction thành công.

## 12. PEP, PDP, PIP và PAP khi resource orphan

| Thành phần | Vai trò |
| --- | --- |
| **PEP** | Chặn mọi action không có PERMIT hợp lệ; áp dụng trạng thái quarantine/recovery |
| **PDP** | Xét role, grant, owner relation, scope, DENY, ABAC và permission recover riêng |
| **PIP** | Trả owner/tenant/resource metadata, membership, status, graph và version từ nguồn tin cậy |
| **PAP** | Quản lý policy eligibility owner, quyền transfer, approval, break-glass và thời hạn |
| **Resource store** | Bảo vệ ràng buộc owner/resource, trạng thái lifecycle, version và transaction |
| **Audit/outbox** | Ghi thay đổi, phân biệt quyết định authorization với commit và lan truyền |
| **Reconciler** | Phát hiện/đối soát orphan candidates và tình trạng khôi phục |

**Không coi owner=null là reason để tắt authorization middleware.** Ngay cả endpoint chỉ dùng để sửa owner cũng là hành động nhạy cảm có permission riêng.

### 12.1. Một request orphan không có nghĩa mọi request phải chặn

Ví dụ document đang orphan nhưng có viewer ACL hợp lệ:

~~~text
principal usr-reader:
  document.read qua ACL còn active -> có thể PERMIT theo policy
  document.owner.transfer         -> DENY

principal usr-recovery:
  document.owner.recover ở tenant north -> có thể PERMIT với approval
  document.read_content                -> có thể DENY theo field/data policy
~~~

Phân quyền theo **action và object**, không phải một cờ **isOrphan** cấp quyền cho tất cả.

## 13. Cache, index, token và quyền còn sót

Sau khi owner bị disable/revoke:

- **PDP cache** có thể còn owner-derived PERMIT.
- **Search index** có thể còn owner ID hoặc ACL cũ, khiến tài liệu xuất hiện sai phạm vi.
- **JWT/claim** có thể chứa owner/grant ở thời điểm đăng nhập, nhưng nay đã cũ.
- **Saved export/signed URL** có thể còn hiệu lực theo TTL.
- **Background job** có thể chạy thay user đã mất quyền.
- **Webhook/notification** có thể gửi metadata về owner cũ cho người nhận ngoài phạm vi.

Một key cache đơn giản:

~~~text
cache["doc-81"] = PERMIT
~~~

là không an toàn vì bỏ principal, action, tenant, version và context. Cần ràng buộc theo những thuộc tính ảnh hưởng tới quyết định, ví dụ:

~~~text
principalId, action, resourceId, tenantId,
ownerRelationVersion, membershipVersion,
policyVersion, resourceVersion, authzEpoch,
relevantContext, delegatedScope
~~~

**Cache key đúng vẫn cần invalidation hoặc revalidation**. Khi quyền bị thu hồi, những kết quả cũ phải hết hiệu lực theo cam kết độ trễ mà hệ thống công bố.

### 13.1. Thu hồi owner grant không đồng nghĩa thu hồi toàn bộ quyền

Sau transfer, owner cũ có thể vẫn là viewer qua group hoặc ACL trực tiếp. Nếu chính sách yêu cầu không còn truy cập gì, phải thu hồi **mọi đường cấp quyền hiệu lực** liên quan, không chỉ cập nhật owner_id.

Ngược lại, owner mới không tự nhận mọi action nếu owner relation trong mô hình chỉ tạo một số permission nhất định.

### 13.2. Job và service principal

Một job backup/export có thể được queue khi owner cũ còn hợp lệ. Trước lúc chạy, owner bị thu hồi hoặc tenant bị đóng. Worker có service principal quyền kỹ thuật rộng không được mặc nhiên thay thế quyền hiệu lực của user.

Cần chọn một trong các mô hình được định nghĩa rõ:

- **Reauthorize at execution:** kiểm tra lại quyền người khởi tạo và trạng thái resource hiện tại trước khi thực thi.
- **Delegated authorization:** sử dụng ủy quyền đã chốt có scope, expiry và cơ chế revoke thích hợp.
- **System lifecycle job:** action vận hành độc lập có permission system riêng, không tự xuất dữ liệu cho user ngoài quyền.

Một job kỹ thuật có thể tiếp tục lưu trữ để bảo đảm retention nhưng không được dùng lý do đó để gửi dữ liệu nhạy cảm tới người đã rời tenant.

## 14. Phát hiện orphan và đối soát định kỳ

Không phải orphan nào cũng xuất hiện trực tiếp trong request. Một số tài nguyên ít được truy cập, ownership graph cập nhật chậm hoặc migration từ hệ thống cũ có thể để sót resource nhiều tháng.

Một **reconciler** có thể:

1. Lấy danh sách tài nguyên thuộc loại **ownerRequired**.
2. Đọc owner/relationship từ nguồn có thẩm quyền, phân biệt **không có owner** và **không truy vấn được owner**.
3. Kiểm tra từng chủ thể theo tenant, status, loại owner, relation, thời hạn và điều kiện eligibility.
4. Đếm số owner hợp lệ theo policy.
5. Phân loại healthy, candidate_orphan, unknown, pending_transfer, quarantined.
6. Đối chiếu các owner grants có hiệu lực khác, resource lifecycle, legal hold và trạng thái tenant.
7. Sinh **finding** có request/run ID, phiên bản dữ liệu và mức rủi ro; tránh tự động sửa khi chưa có đủ thẩm quyền.
8. Gửi vào workflow recovery được phê duyệt hoặc cách ly theo rule.
9. Reconcile lần nữa sau chuyển giao; đóng finding chỉ khi bất biến mới được kiểm chứng.

~~~mermaid
flowchart TD
    A["Reconciler chạy theo lịch/sự kiện"] --> B["Đọc resource + owner source"]
    B --> C{"Dữ liệu đầy đủ, tin cậy?"}
    C -->|"Không"| U["UNKNOWN: retry + alert"]
    C -->|"Có"| D["Đánh giá owner eligibility"]
    D --> E{"Đủ owner hợp lệ?"}
    E -->|"Có"| H["HEALTHY hoặc trạng thái đúng lifecycle"]
    E -->|"Không"| F["Candidate orphan + risk classification"]
    F --> G{"Được phép tự sửa theo policy?"}
    G -->|"Không"| I["Approval / quarantine / review"]
    G -->|"Có"| J["Recovery workflow scoped"]
    I --> K["Audit + theo dõi SLA"]
    J --> K
    K --> L["Đọc lại sau commit, xác minh invariant"]
~~~

**Không chạy remediation bằng tài khoản database toàn quyền rồi bỏ qua permission model.** Worker kiểm kê có thể có quyền **inspect metadata** rộng hơn user thường, nhưng bước **transfer/delete/quarantine** phải là hành động riêng được xác thực, giới hạn và audit.

### 14.1. Idempotency và duplicate findings

Một event owner.revoke có thể được giao nhiều lần. Không tạo nhiều owner mới mỗi lần retry; dùng **eventId**, resourceId, expectedVersion, idempotency key hoặc unique constraint phù hợp. Phân biệt:

- **Finding detected:** có dấu hiệu orphan.
- **Recovery requested:** workflow đã mở.
- **Recovery approved:** được duyệt.
- **Transfer committed:** database đã lưu owner mới.
- **Authorization propagation verified:** đường quyền mới/cũ đã cập nhật theo SLA.
- **Finding resolved:** đã kiểm tra invariant thực tế.

Một response **202 Accepted** khi tạo recovery job **không phải owner đã được phục hồi**.

## 15. Kiểm toán ownership và quyền riêng tư

Audit phải hỗ trợ trả lời:

- Ai là actor? User/service nào? Có effective principal được đại diện không?
- Resource nào, thuộc tenant nào, có legal hold hay retention nào liên quan?
- Owner trước và sau là ai/loại chủ thể nào, theo version nào?
- Hành động là **assign, transfer, recover, revoke, quarantine hay delete**?
- Principal có quyền hành động đó theo policy nào và approval nào?
- Transaction có commit không? Các hệ thống cache/PDP/search đã đồng bộ đến đâu?
- Vì sao resource được coi là orphan hoặc unknown?

Ví dụ:

~~~json
{
  "eventId": "audit-own-917",
  "requestId": "req-282",
  "occurredAt": "2026-11-28T10:40:00Z",
  "actorPrincipalId": "usr-recovery-admin",
  "action": "document.recover_owner",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "oldOwnerReference": "user:usr-deactivated",
  "newOwnerReference": "user:usr-successor",
  "ownershipStateBefore": "owner_inactive",
  "ownershipStateAfter": "healthy",
  "policyVersion": "ownership-policy-v8",
  "approvalReference": "approval-29",
  "authorizationDecision": "PERMIT",
  "enforcementOutcome": "allowed",
  "executionOutcome": "committed",
  "resourceVersionAfter": 31,
  "propagationStatus": "pending"
}
~~~

Đây là metadata minh họa, không phải hợp đồng log chung. Nếu transaction chưa commit, **không được log outcome committed**. Nếu cache chưa xác minh, **propagationStatus=pending** là thông tin trung thực hơn “completed globally”.

**Không ghi dữ liệu nhạy cảm của resource** (nội dung tài liệu, salary, token, API key, private key) chỉ để giải thích ownership. Audit có thể tiết lộ sơ đồ quản trị và danh tính user/group, vì vậy quyền xem audit phải có tenant isolation và retention hợp lý.

### 15.1. Metrics quan trọng

| Metric | Theo dõi |
| --- | --- |
| **orphan_candidates_total** | Số resource có dấu hiệu mất owner theo loại/tenant |
| **orphan_unknown_total** | Không đánh giá được do source lỗi/snapshot thiếu |
| **orphan_age_seconds** | Thời gian từ khi phát hiện đến lúc phục hồi |
| **ownership_transfer_conflicts_total** | Tranh chấp version/race khi chuyển owner |
| **owner_last_removal_denied_total** | Số lần chặn xóa owner cuối |
| **orphan_recovery_requests_total** | Workflow recovery đã mở |
| **orphan_recovery_committed_total** | Transfer/recovery đã commit thực |
| **owner_ineligible_total** | Owner không đáp ứng policy eligibility |
| **ownership_policy_errors_total** | PDP/PIP không đánh giá được quyền |
| **owner_revocation_propagation_lag_seconds** | Độ trễ thay đổi ownership đến điểm thực thi |
| **orphaned_sensitive_resources_total** | Resource nhạy cảm đang chờ quản lý |
| **quarantined_resource_age_seconds** | Thời gian resource bị cách ly |

Không gắn từng resourceId, userId hoặc tên tài liệu vào labels metrics thông thường vì có thể gây cardinality cao và lộ metadata. Chi tiết thuộc audit/incident store có kiểm soát.

### 15.2. Alert không tự là kết luận lỗi

Tăng số lượng owner_inactive có thể do offboarding hàng loạt, chính sách mới, migration hoặc một lỗi dữ liệu. Cần đối chiếu **version, tenant, loại resource, thời điểm event và dữ liệu PIP**. Tránh tự động gán owner cho bất kỳ user nào chỉ để giảm số cảnh báo trên dashboard.

## 16. Ma trận kiểm thử orphan resource

Thiết lập ứng dụng giả định:

- Tenant **north** và **south**.
- Document **doc-81** ở north yêu cầu một owner user active của north.
- User **An** là owner hiện hành của doc-81; **Bình** là viewer; **Chi** là recovery admin được cấp quyền recovery trong north.
- **doc-99** thuộc south.
- Các quyền object-level đọc và quyền recovery được kiểm tra độc lập.
- Có tính năng soft delete, workflow phê duyệt, cache PDP, search index, async job và audit.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Owner An active, membership north hợp lệ | Owner state healthy |
| owner_user_id=null trên resource bắt buộc owner | Orphan candidate: unassigned |
| owner_user_id trỏ tới record không tồn tại | Dangling candidate; không dùng owner grant |
| Owner An bị disabled | Owner-derived action không tự PERMIT; trạng thái theo policy |
| Owner còn account nhưng rời tenant north | Không dùng quyền owner trong north; recovery phù hợp |
| Owner tạm suspended và policy giữ owner responsibility | Không tự gán lại khi chưa hết quy trình |
| Resource ownerless by design | Không coi là orphan chỉ vì null |
| Có hai owner, một người rời tenant | Không orphan nếu còn đủ owner hợp lệ |
| Có hai row owner cùng một principal | Không coi là hai owner độc lập nếu yêu cầu distinct owners |
| Owner là group còn tồn tại nhưng không có thành viên | Xử lý đúng định nghĩa empty group và trách nhiệm |
| Owner là service đã retire | Cần kiểm tra lifecycle/reassignment, không tái dùng credential cũ |
| User An có owner ID nhưng membership north đã revoke | Không ALLOW chỉ vì ownerUserId khớp |
| Viewer Bình đọc doc-81 khi owner mất | Có thể đọc nếu ACL viewer độc lập và policy cho phép |
| Viewer Bình cố transfer owner sang chính mình | DENY |
| Chi recover doc-81 thật sự orphan, đủ approval + MFA | Có thể PERMIT, transaction mới quyết định committed |
| Chi recover document còn owner healthy | DENY theo permission recovery riêng; transfer bình thường dùng workflow khác |
| Chi recover doc-99 thuộc south | DENY |
| Client tự gửi ownerId=currentUser trong payload | Không tự tạo owner grant |
| Client sửa tenantId trong URL hoặc body | Server dùng tenant thật, không vượt tenant |
| Client thêm isOwner=true trong request | Không làm PDP cấp quyền |
| PIP timeout khi kiểm tra owner | INDETERMINATE/fail closed |
| Reconciler nhận snapshot incomplete | Unknown/retry, không tự kết luận có hay không orphan |
| Recovery chọn successor không thuộc tenant | Không commit |
| Successor bị disabled trước khi commit | Transaction/quy trình nhất quán chặn transfer |
| Hai owner đồng thời tự xóa | Bất biến không có zero-owner phải được bảo vệ |
| Hai recovery request cùng expectedVersion | Một commit phù hợp, request xung đột phải xử lý lại |
| Transfer commit nhưng outbox insert lỗi | Rollback theo transaction; không báo committed |
| Transfer commit nhưng event tới search bị trễ | Theo dõi pending/invalidation và SLA |
| Policy thay ownerRequired từ false sang true | Phân loại lại và mở review, không tự cấp owner |
| Resource đang legal hold, user yêu cầu delete vì orphan | DENY khi không có quyền/vi phạm legal hold |
| Có một admin global nhưng không có tenant recovery scope | Không mặc định cho recovery |
| Break glass được kích hoạt không có lý do/audit | Test phải phát hiện và từ chối theo policy |
| Owner bị revoke nhưng direct viewer grant vẫn tồn tại | Effective permissions được xét độc lập |
| Owner được chuyển nhưng token cũ còn owner grant | Không dùng PERMIT cũ ngoài SLA |
| Signed download URL tồn tại sau revoke | Kiểm thử TTL/revocation theo hợp đồng |
| Worker export chạy sau offboarding | Tuân theo policy reauthorization/delegation |
| REST API chính chặn nhưng GraphQL vẫn trả raw owner data | Integration test phát hiện đường bypass |
| Audit ghi owner transfer committed khi DB rollback | Test phát hiện audit sai outcome |
| Search/index vẫn hiển thị tài nguyên restricted sau owner transfer | Kiểm tra sync, projection, tenant và ACL |
| Tenant north bị đóng nhưng dữ liệu còn hold | Không xóa/chuyển tenant trái retention/approval |
| Recovery admin chỉ có inspect metadata | Không được tự xem nội dung nhạy cảm |
| Resource đang archived | Không dùng luồng active recovery khi policy yêu cầu khác |
| Schema migration làm dangling reference | Phát hiện và đối soát, không tự mở quyền |
| Reconciler chạy lại cùng event | Idempotent, không tạo nhiều lần chuyển owner |

**Các test phải chạy ở API/server và kho dữ liệu**, không chỉ kiểm tra nút “Change owner” bị ẩn trong giao diện. Ngoài response HTTP, cần xác minh **owner set, dữ liệu không đổi khi DENY, audit, cache, trạng thái workflow và độ mới permission**.

### 16.1. Kiểm thử bất biến last-owner

Giả sử một project cần ít nhất một owner hợp lệ:

~~~text
Initial:
  owners = {An, Bình}
  minRequiredOwners = 1

Concurrent:
  request A removes An
  request B removes Bình

Required:
  tại mọi trạng thái committed, eligibleOwnerCount >= 1
  hoặc resource được đưa qua một workflow trạng thái đặc biệt
  đã được định nghĩa và bảo vệ nhất quán.
~~~

Không chấp nhận kết quả **owners={}** trên resource active nếu policy cấm. Cần kiểm thử với concurrency thực, không chỉ chạy hai case tuần tự.

### 16.2. Kiểm thử source và status

Đảm bảo khác biệt giữa:

- **không có owner** xác nhận bởi PIP;
- **không có kết quả** vì PIP timeout;
- **owner record tồn tại** nhưng account inactive;
- **owner còn hiệu lực** nhưng không có quyền thực hiện action cụ thể;
- **owner khác đã tiếp quản**, nhưng cache chưa cập nhật.

Không được biến các trạng thái này thành cùng một boolean thuận lợi cho ALLOW hoặc auto-reassign.

## 17. Bài tập tình huống: Workspace mất owner sau offboarding

**Bối cảnh:** SaaS có hai tenant **atlas** và **nova**. Tenant atlas có workspace **workspace-payroll** chứa báo cáo lương và các tích hợp chạy theo lịch.

- **An** là owner duy nhất của workspace-payroll.
- **Bình** là viewer một số báo cáo, không có quyền share hoặc thay owner.
- **Chi** là tenant recovery manager của atlas, có permission **workspace.owner.recover** nhưng không được đọc nội dung salary.
- **Dũng** là admin một project khác ở atlas, không có recovery permission với workspace-payroll.
- **svc-payroll** là service principal chạy xuất báo cáo theo lịch và được ủy quyền một số action.
- An chuyển sang tenant nova; tài khoản vẫn tồn tại nhưng membership ở atlas bị revoke.
- Workspace có ownerUserId của An; search index và PDP cache chưa nhận thay đổi.
- Một job export của An đã được queue trước khi membership bị revoke.
- Workspace có legal hold và một signed download URL còn hạn.
- Chi muốn chuyển ownership sang **Em**, người thuộc atlas nhưng chưa được phê duyệt làm owner.
- Có endpoint **PATCH /workspace-payroll** cho phép client gửi **ownerUserId**.

**Câu hỏi:**

1. Workspace-payroll có phải orphan candidate không dù ownerUserId vẫn có giá trị?
2. Vì sao không được dùng ownerUserId=An để tiếp tục cấp quyền ở atlas?
3. Bình có thể tiếp tục đọc những báo cáo đã có ACL viewer không? Có thể đổi owner không?
4. Vì sao Dũng không tự có quyền recovery dù mang role admin ở project khác?
5. Chi có được đọc salary khi xử lý recovery không?
6. Nếu Em chưa được phê duyệt, có được chuyển owner ngay không?
7. Có thể dùng **ownerUserId** từ PATCH body như bằng chứng caller có quyền thay owner không?
8. Signed URL và job export cần được xử lý như thế nào sau khi An rời atlas?
9. Legal hold ảnh hưởng thế nào đến phương án xóa workspace?
10. Nếu hai recovery request đồng thời cố chuyển owner sang người khác, cần bảo vệ gì?
11. Vì sao việc gán owner cho “người sửa gần nhất” không phải phương án an toàn?
12. Nếu owner lookup service lỗi, reconciler có nên gán owner mặc định không?
13. Cần audit và theo dõi các mốc nào để kết luận recovery đã hoàn tất?
14. Nếu Em trở thành owner nhưng grant viewer của Bình vẫn còn, quyền của Bình có tự mất không?

**Gợi ý lời giải:**

1. **Có**, theo mô hình owner bắt buộc còn membership atlas, An đã mất điều kiện đó; đây là ứng viên orphan dù ID tồn tại.
2. Owner equality không đủ; cần principal active, membership/grant đúng tenant và policy hiện hành.
3. **Có thể đọc** theo grant viewer độc lập nếu không có DENY và policy cho phép. **Không** được đổi owner chỉ vì có read.
4. Admin ở một project không đồng nghĩa recovery permission trên workspace thuộc scope khác.
5. **Không mặc định**; permission recover/inspect metadata khác salary.read.
6. **Không** nếu approval là điều kiện bắt buộc; cần successor eligibility và phê duyệt.
7. **Không**; body là input đề nghị thay đổi. Actor/tenant/resource/permission phải được server xác minh.
8. Kiểm tra lại quyền khi job chạy hoặc delegated scope đúng model; signed URL có TTL/revocation riêng, không tự biến mất khi owner relation đổi.
9. **Không được xóa** khi legal hold vẫn có hiệu lực theo policy; orphan không phải lý do bỏ retention.
10. Dùng transaction, version, locking/conditional write và audit; chỉ commit khi successor còn hợp lệ.
11. Người sửa gần nhất có thể là viewer/service, thuộc tenant khác hoặc không được phê duyệt; tự gán tạo quyền leo thang.
12. **Không.** Unknown từ PIP timeout phải retry/fail closed, không biến thành unassigned đã xác nhận.
13. Ghi finding, approval, decision, owner trước/sau, commit, graph/cache propagation, invariant readback, timestamp và requestId.
14. **Không tự mất**; ACL viewer có thể tiếp tục hợp lệ. Nếu mục tiêu offboarding là chặn hoàn toàn, phải kiểm tra và thu hồi mọi đường grant liên quan theo policy.

## 18. Checklist triển khai

- [ ] Mỗi loại resource có định nghĩa rõ ownerRequired, loại owner hỗ trợ và số lượng owner tối thiểu.
- [ ] Phân biệt owner với creator, tenant owner, admin, custodian và service principal.
- [ ] Không kết luận orphan chỉ từ ownerId=null; kiểm tra resource type, lifecycle và policy.
- [ ] Xác minh owner ID, tenant, principal status, membership, relationship, expiry từ nguồn có thẩm quyền.
- [ ] Phân biệt known missing với PIP unavailable và xử lý unknown theo fail closed.
- [ ] Owner equality không tạo permission nếu principal/action/tenant/context không thỏa.
- [ ] Không tự gán owner cho currentUser, lastEditor, creator hoặc admin không được ủy quyền.
- [ ] Quyền recover/transfer/quarantine tách khỏi read/export/delete và kiểm soát theo scope.
- [ ] Có workflow approval, successor validation, MFA/break-glass nếu policy yêu cầu.
- [ ] Transfer và last-owner removal bảo vệ bất biến trong transaction/locking/version.
- [ ] Có quy trình offboarding, tenant merge/split, group/service principal lifecycle.
- [ ] Orphan không tự hủy legal hold, retention hoặc nghĩa vụ quản lý dữ liệu.
- [ ] Xử lý quyền độc lập từ RBAC, ACL, ABAC, ReBAC, group và delegation.
- [ ] Cache, token, search, signed URL, worker được theo dõi khi ownership/revoke thay đổi.
- [ ] Reconciler có trạng thái, retry, idempotency, SLA và không tự sửa khi dữ liệu không rõ.
- [ ] Audit phân biệt authorization, commit, event propagation và recovery verified.
- [ ] Test cross-tenant, concurrent last-owner, TOCTOU, owner ineligible, recovery bypass và batch/job.
- [ ] Hệ thống có đường giải quyết orphan với quyền tối thiểu, không dựa vào super-admin mặc định.

## Ghi nhớ

**Orphan resource không đơn giản là một row có ownerId null; nó là tài nguyên không còn owner hoặc người chịu trách nhiệm đủ điều kiện theo chính sách ownership của loại tài nguyên đó.** Chủ sở hữu có thể mất hiệu lực khi user rời tenant, group bị giải thể, service principal bị thu hồi hoặc quá trình transfer gặp lỗi. Hệ thống phải kiểm tra **principal, action, resource, context**, tenant thực, hiệu lực của owner relationship và các grant độc lập. **Không có owner hợp lệ không tạo ra ALLOW mới**: cần deny by default/fail closed cho action không có bằng chứng quyền, đồng thời duy trì recovery/quarantine có phê duyệt, transaction bảo vệ last-owner, audit và kiểm thử. Không tự gán owner cho bất kỳ ai chỉ để xóa cảnh báo; mục tiêu là **phục hồi trách nhiệm quản trị mà không leo thang đặc quyền hoặc làm mất dữ liệu**.




