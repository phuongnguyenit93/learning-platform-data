# Role explosion và permission granularity

## 1. Vì sao càng nhiều role chưa chắc hệ thống càng an toàn?

Trong một hệ thống nhỏ, **Role-Based Access Control (RBAC)** thường dễ hiểu: người dùng thuộc nhóm **Viewer**, **Editor** hoặc **Administrator**; mỗi role được gắn với tập hành động. Khi sản phẩm phát triển thành SaaS nhiều tenant, nhiều loại tài nguyên, nhóm vận hành và quy trình phê duyệt, team thường tạo thêm role để đáp ứng từng ngoại lệ:

- Viewer của tenant A và Viewer của tenant B;
- Editor được sửa đơn hàng nhưng không xem địa chỉ;
- Finance Approver được duyệt hoàn tiền dưới một hạn mức;
- Support ở khu vực X được xem ticket nhưng không export;
- Temporary Admin chỉ cho một dự án, chỉ trong giờ làm việc;
- Analyst được dùng dữ liệu đã ẩn PII, trừ một số báo cáo nhạy cảm.

Nếu **mỗi tổ hợp điều kiện** trở thành một tên role riêng, danh mục role phình lên, khó hiểu, khó review và khó thu hồi. Đây là **role explosion**. Nếu cố “sửa” bằng cách chỉ giữ vài role rộng như **Member** và **Admin**, hệ thống có nguy cơ **coarse-grained authorization**: người có quyền sửa ghi chú lại được đổi người sở hữu tài khoản; người được xem một dataset lại đọc toàn bộ dữ liệu nhiều tenant.

**Permission granularity (độ hạt của quyền)** là mức chi tiết mà chính sách có thể phân biệt **chủ thể, hành động, tài nguyên, thuộc tính, phạm vi, ngữ cảnh và tác động**. Granularity quá thô dẫn tới **overpermission**; quá mịn nhưng thiếu mô hình, chủ sở hữu và tooling sẽ gây **permission explosion**, chính sách khó vận hành và lỗi default.

Ví dụ: một người có thể **xem tình trạng đơn 101** nhưng không được **xem địa chỉ giao hàng**; có thể **sửa ghi chú** nhưng không được **hoàn tiền**; có thể thao tác với tenant A mà không có quyền trên tenant B. Thay vì tạo role độc lập cho mọi tổ hợp, kiến trúc cần phân biệt **role cho trách nhiệm ổn định**, **permission cho hành động rõ nghĩa** và **scope/condition cho tài nguyên, tenant, thời hạn, trạng thái và mục đích**.

Bài **“Role explosion và permission granularity”** thuộc chương **Authorization design** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Bài hỗ trợ mục tiêu vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi bảo vệ hệ thống**; đồng thời thực hành **xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai**.

Sau bài học, bạn có thể:

1. Phân tích nguyên nhân **role explosion**, **role proliferation**, **role hierarchy drift** và **permission explosion** mà không mặc định “nhiều role” là lỗi.
2. Thiết kế permission theo **resource type + action + scope + condition**, phân biệt role nghiệp vụ với nguồn thẩm quyền trên từng tài nguyên.
3. Lựa chọn và phối hợp **RBAC, ABAC, ReBAC**, grants theo resource, delegation, JIT và SoD có căn cứ thay vì dùng một mô hình cho mọi bài toán.
4. Kiểm soát các mức quyền **endpoint, action, resource instance, field, row, dataset, tenant, environment và transaction**.
5. Chống **BOLA/IDOR, confused deputy, wildcard grants, cross-tenant disclosure, stale membership và policy bypass**.
6. Xây dựng policy contract, PEP/PDP, ma trận kiểm thử, quy trình migration và ADR đo được khả năng vận hành.

### Nguyên tắc xuyên suốt

**Role mô tả trách nhiệm; permission mô tả hành động; scope quyết định hành động đó áp dụng tới đâu; condition quyết định khi nào được phép.** Không để tên role thay thế câu hỏi *“chủ thể này được thực hiện đúng hành động này trên đúng tài nguyên này, trong ngữ cảnh này hay không?”*

## 2. Bốn khái niệm không nên trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ | Sai lầm khi gộp |
| --- | --- | --- | --- |
| **Role** | Tập quyền/thẩm quyền thường gắn với một trách nhiệm nghiệp vụ | OrderSupport, RefundApprover | Role Viewer tự động được xem mọi object mọi tenant |
| **Permission** | Khả năng thực hiện một **action** cụ thể trên loại tài nguyên | orders.read, orders.note.update, refunds.approve | Một permission **orders.manage** gồm cả đọc, xóa, export, duyệt tiền |
| **Scope** | Tập tài nguyên hoặc miền mà permission áp dụng | tenant=A, project=P, order được phân công | Permission có hiệu lực toàn hệ nếu thiếu scope |
| **Condition** | Điều kiện phải đúng tại thời điểm thực thi | amount trong hạn mức, user là owner, MFA còn đạt mức yêu cầu | Cứ có role là bỏ kiểm tra trạng thái hoặc approval |

Một **grant** là sự gắn kết permission/role với principal và phạm vi:

~~~text
Grant(subject, role_or_permission, resource_scope, conditions, validity)

Decision(
  authenticated_subject,
  action,
  verified_resource,
  current_context
) -> Permit | Deny | Indeterminate | NotApplicable
~~~

Đây là mô hình khái niệm. Không có yêu cầu mọi engine phải trả đúng bốn kết quả trên, nhưng **chỉ một Permit hợp lệ, đúng scope và đáp ứng nghĩa vụ bắt buộc** mới được cho side effect. **NotApplicable**, dữ liệu thiếu hay timeout không được mặc nhiên biến thành Permit.

### Ví dụ tránh role tùy biến cho từng order

~~~text
Role: SupportAgent
Permissions: orders.summary.read, orders.note.update

Grant:
  subject: user-17
  role: SupportAgent
  scope: tenant-A
  condition: assigned_to(subject, resource)

Được:
  sửa ghi chú của order 101 thuộc A do user-17 phụ trách.

Không tự được:
  đổi owner order 101;
  đọc full PII của order 102 chưa được phân công;
  export mọi đơn thuộc tenant B;
  thực hiện refund ở Payment Provider.
~~~

Không nên tạo role **SupportA_Order101_Read_Note_9AM** chỉ để biểu diễn kết hợp tenant, resource, action và thời gian. Thay vào đó, tách **role ổn định** khỏi **relationship hoặc condition biến động** mà hệ thống có thể kiểm tra đáng tin.

## 3. Role explosion hình thành như thế nào?

Giả sử một sản phẩm có:

- 5 nhóm trách nhiệm;
- 6 khu vực hoặc đơn vị vận hành;
- 4 nhóm dữ liệu;
- 3 mức xử lý tiền;
- 4 trạng thái đối tượng.

Nếu team tạo một role cho **mỗi tổ hợp**, số tổ hợp lý thuyết là:

\[
N = 5 \times 6 \times 4 \times 3 \times 4 = 1440
\]

Con số này **chỉ minh họa không gian kết hợp**, không phải dự báo số role thực tế. Nhiều tổ hợp không có giá trị; nhiều nhu cầu chồng chéo. Nhưng nó cho thấy lý do kiến trúc dùng tên role để biểu diễn mọi thuộc tính sẽ khó tăng trưởng.

### Ba biến thể thường gặp

1. **Role proliferation:** thêm role cho mỗi yêu cầu đặc biệt, không có quy tắc đặt tên hay quản lý vòng đời.
2. **Role overlap:** nhiều role có tập permission gần giống nhau; reviewer không biết khác nhau ở điểm nào.
3. **Role hierarchy drift:** role thừa kế những quyền không còn phù hợp khi role cha thay đổi, khiến người dùng có quyền ngoài dự kiến.

### Những tín hiệu đo được

| Dấu hiệu | Ví dụ | Vì sao đáng quan tâm |
| --- | --- | --- |
| Role có tên gắn ID tài nguyên | ReportViewer_2578, OrderEditor_101 | Có thể đang mô hình hóa relationship bằng role |
| Role đặt theo tên nhân viên | AliceSpecialAccess | Khó chuyển owner, hết hạn hoặc chứng nhận |
| Role chỉ khác một tenant | FinanceA, FinanceB, FinanceC... | Tenant nên là scope của grant |
| Cùng permission được copy giữa hàng trăm role | 500 role đều có orders.read | Chính sách lặp, dễ drift |
| Permission quá rộng để giảm role | all.manage, admin:* | Least privilege bị phá |
| Role cha bị bổ sung một quyền nhạy cảm | Manager được thêm export.pii | Tất cả child roles có thể vô tình nhận quyền |
| User có nhiều role chồng lấn | Viewer+Editor+Support+Admin | Khó chứng minh quyền hiệu lực và SoD |
| Ngoại lệ không có hạn | TemporaryRole giữ nhiều năm | Quyền tích tụ, khó thu hồi |

**Không nên dùng số role làm chỉ số duy nhất.** Một nền tảng có nhiều sản phẩm độc lập và nhiều tenant có thể cần số role lớn một cách hợp lý. Vấn đề là **role có ý nghĩa rõ không, permission được review được không, quyền thực tế có tối thiểu và thay đổi có kiểm soát không**.

## 4. Permission granularity: chọn đúng đơn vị quyền

Granularity có thể đi từ thô tới mịn:

| Mức | Ví dụ | Rủi ro nếu dừng ở mức đó |
| --- | --- | --- |
| Ứng dụng | can_use_orders_app | Không phân biệt xem, sửa, hoàn tiền, export |
| API/route | POST /orders/* | Endpoint chứa nhiều hành động khác nhau; route khác bypass |
| Resource type + action | orders.update | Người được cập nhật ghi chú có thể đổi owner/amount |
| Resource instance | orders.note.update trên order-101 | Chưa kiểm tra field, state, purpose |
| Field/operation | orders.shipping_note.update | Còn phải kiểm tra tenant, owner, constraints |
| Data projection | customers.summary.read | Chưa tự đảm bảo đúng nhóm hàng/dataset |
| Scope/tenant/relationship | resource thuộc tenant A và assigned_to(U) | Có thể sai khi assignment đổi hoặc query BOLA |
| Contextual/transactional | refunds.approve nếu amount ≤ threshold và approval độc lập | Cần nguồn trạng thái/approval đáng tin, guard lúc thực thi |

**Hạt mịn không có nghĩa mỗi cột database cần một permission riêng.** Quyền quá nhỏ có thể biến API công khai thành hàng nghìn policy khó bảo trì. Hãy nhóm theo **hành động nghiệp vụ ổn định và hậu quả bảo mật tương tự nhau**, rồi bổ sung field allowlist/scope/conditions tại điểm cần thiết.

### Phân biệt ba nhóm thao tác trên Order

~~~text
orders.summary.read
  -> order id, state, customer name được phép hiển thị

orders.pii.read
  -> địa chỉ/phone/email theo purpose và assignment

orders.note.update
  -> chỉ sửa ghi chú, không đổi amount/owner/tenant

orders.owner.reassign
  -> workflow chuyển assignment riêng

orders.refund.request
  -> đề nghị hoàn tiền, chưa phải quyền thực thi

refunds.approve
  -> duyệt đúng transaction, có SoD/threshold

refunds.execute
  -> executor được quyền phát lệnh provider theo approved command

orders.export
  -> projection, scope, recipient/destination được kiểm tra riêng
~~~

Một permission là một **lời hứa về hậu quả được phép**, không chỉ tên method. Nếu cùng permission **orders.update** được dùng cho note, owner, trạng thái thanh toán và soft-delete, việc review action trở nên mơ hồ.

## 5. RBAC: điểm mạnh, giới hạn và mẫu role catalog

RBAC phù hợp cho **trách nhiệm tương đối ổn định**: CustomerSupport, BillingReviewer, DataAnalyst, PlatformOperator. Role giúp nhân sự quản lý quyền theo công việc, giảm số grants trực tiếp đến từng user và hỗ trợ access review.

~~~yaml
# Schema minh họa, không phải cấu hình thực thi của policy engine.
role_catalog:
  SupportAgent:
    permissions:
      - orders.summary.read
      - orders.note.update
      - tickets.read
    grant_scope_required: tenant

  RefundReviewer:
    permissions:
      - refunds.review
      - refunds.approve
    grant_scope_required: tenant
    extra_conditions:
      - approval_is_independent_of_requester

  ReportingAnalyst:
    permissions:
      - reports.summary.create
      - reports.summary.download
    grant_scope_required: dataset

  PlatformOperator:
    permissions:
      - service.restart
      - deployment.status.read
    grant_scope_required: environment
~~~

Role catalog giúp mô tả **tập chức năng chính**, nhưng **không thể thay** việc kiểm tra tenant/row/field/resource. Mỗi grant phải gắn scope và một nguồn phê duyệt phù hợp.

### Khi RBAC là đủ

- Bộ phận có trách nhiệm rõ, ít ngoại lệ.
- Tài nguyên có phạm vi đơn giản như một environment hoặc collection ít thay đổi.
- Permission hẹp, không đòi condition theo owner/amount/state.
- Grant/role được cấp, thu hồi và audit dễ dàng.

### Khi RBAC thuần gặp khó

- Mỗi dự án có hàng nghìn object và membership biến động.
- Quyền phụ thuộc relationship như owner, assignee, parent folder hoặc team.
- Condition theo thời gian, nhạy cảm dữ liệu, giá trị giao dịch, bước phê duyệt.
- Một người là Viewer ở A nhưng Approver ở B.
- Permission đổi theo lifecycle resource: Draft, Paid, Refunded, Archived.

**Không cần loại bỏ RBAC khi gặp ngoại lệ.** Một kiến trúc hybrid có thể giữ role cho nhiệm vụ chung và dùng scope/attributes/relations ở lớp policy; bỏ role hoàn toàn đôi khi làm assignment và access review khó hơn.

## 6. ABAC và ReBAC giải quyết những chiều nào?

**Attribute-Based Access Control (ABAC)** ra quyết định dựa trên thuộc tính chủ thể, tài nguyên, hành động và môi trường. **Relationship-Based Access Control (ReBAC)** ra quyết định dựa trên quan hệ được lưu, ví dụ user là owner, member, viewer hoặc assignee của object/project/tenant.

### ABAC: policy theo thuộc tính có nguồn đáng tin

~~~text
Permit orders.pii.read nếu:
  principal được xác thực;
  principal có role SupportAgent trong tenant của order;
  order được assignment cho principal;
  purpose thuộc approved support workflow;
  order không thuộc khu vực dữ liệu bị giới hạn đặc biệt;
  policy/identity/resource state đều còn hiệu lực.
~~~

Ưu điểm: tránh tạo role cho mọi tổ hợp purpose/region/state. Rủi ro: **attribute spoofing**, thiếu thuộc tính, ngữ nghĩa khác nhau giữa nguồn, condition quá phức tạp và cache Permission sai thời điểm.

### ReBAC: quan hệ trên object thay vì role theo object

~~~text
Project P:
  owner: user-10
  editor: team-8
  viewer: user-17

Document D:
  parent: project-P
  private_override: true

Policy:
  Đọc D nếu có viewer/editor/owner relationship được phép
  theo inheritance rule và không bị private override chặn.
~~~

Ưu điểm: mô hình tự nhiên cho project/document/folder/shared resource. Rủi ro: **graph traversal/inheritance** tạo quyền ngoài dự kiến, vòng quan hệ, group drift, thiếu giới hạn depth và stale relation cache.

### RBAC + ABAC + ReBAC có thể phối hợp

~~~mermaid
flowchart LR
    S[Verified subject identity] --> PEP[Business Service / PEP]
    R[Resource attributes and state] --> PEP
    PEP --> PDP[Authorization PDP]
    ROLE[Role catalog: responsibility] --> PDP
    ATTR[Trusted attribute registry] --> PDP
    REL[Relationship store] --> PDP
    RULE[Versioned policy and obligations] --> PDP
    PDP -->|Permit/Deny/Indeterminate| PEP
    PEP -->|Guarded side effect| DB[(Protected resource)]
~~~

Trong sơ đồ, **PEP là nơi chặn side effect**; các nguồn role/attribute/relation phải được kiểm tra nguồn gốc, thời hạn và quyền sửa. Một claim như **is_owner=true** đến từ browser không tự trở thành relationship đáng tin chỉ vì được gửi vào PDP.

## 7. Scope theo tenant: một role dùng lại được nhưng quyền không lan sang tổ chức khác

Trong SaaS đa tenant, **role thường có thể tái sử dụng về mặt định nghĩa**, còn **grant phải ràng buộc với tenant hoặc phạm vi tài nguyên cụ thể**.

~~~text
Subject user-17:
  tenant A -> SupportAgent -> orders.summary.read, orders.note.update
  tenant B -> BillingViewer -> invoices.summary.read

Không có:
  tenant A -> BillingViewer
  tenant B -> SupportAgent
  global -> AllTenantAdmin
~~~

Không tạo hai định nghĩa role riêng **SupportAgentTenantA** và **SupportAgentTenantB** nếu permission semantics thực sự giống nhau. Nhưng cũng không cho phép một user có role SupportAgent trong A gọi cùng permission ở B bằng cách đổi header tenant.

### Quyền hiệu lực theo grant có scope

~~~text
EffectiveGrant =
  verified_subject_id
  + role_or_permission
  + trusted_tenant_and_resource_scope
  + valid_conditions
  + grant_version_and_expiry

Permit(action, resource) nếu:
  subject được xác thực;
  resource thuộc một scope đã cấp;
  có permission cho action cụ thể;
  policy và điều kiện nghiệp vụ hiện hành thỏa mãn;
  mọi nghĩa vụ bắt buộc đã đạt.
~~~

Trong hệ thực, **tenant của resource** phải được lấy từ protected DB/registry hoặc nguồn đáng tin, không chỉ từ query string hoặc **X-Tenant-Id** do client đặt. Một resource ID có thể trùng giữa các tenant. Nếu API chỉ biết ID mà không ràng buộc tenant, việc có role đúng ở A **không ngăn** đọc hàng của B.

### Một bảng grants có ý nghĩa hơn role theo tenant

~~~sql
-- Schema giản lược để hiểu cấu trúc, không phải đầy đủ production DDL.
CREATE TABLE role_grants (
    grant_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    role_key TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);

-- Truy vấn minh họa quyền hiệu lực tại một thời điểm.
SELECT role_key
FROM role_grants
WHERE subject_id = :verified_subject_id
  AND tenant_id = :trusted_resource_tenant
  AND valid_from <= :now
  AND (valid_until IS NULL OR valid_until > :now)
  AND revoked_at IS NULL;
~~~

**Grant record không đủ cho authorization.** Phải kiểm tra permission được ánh xạ từ role, resource scope, action, relationship/condition và workflow. SQL cần parameter binding, indexes, constraints, chính sách thay đổi quyền và DB grants. Nếu role mapping được cache, phải kiểm soát version/invalidation.

### Các trường hợp nhiều tenant cần làm rõ

| Tình huống | Điều kiện cần có |
| --- | --- |
| User thuộc A và B | Chọn tenant của resource theo nguồn đáng tin; không union mọi grant thành global quyền |
| Shared project giữa A và B | Relationship/grant chia sẻ có scope và owner, không lặng lẽ cấp membership toàn tenant |
| Support nhân viên công ty phục vụ tenant | Delegated support session/ticket/purpose/time bound, audit |
| Platform super-admin | Quyền riêng, JIT/step-up/approval, không dùng trong request nghiệp vụ bình thường |
| Tenant bị offboard | Membership, sessions, keys, jobs và links theo A hết hiệu lực; membership B hợp lệ còn được giữ |
| Resource đổi tenant/owner | Reevaluate/grant state/version, không tái dùng Permit cũ |

**Tenant-scoped RBAC là baseline, không bảo đảm tự động row-level isolation.** Nếu một workload dùng DB role có SELECT mọi tenant, phải kết hợp resource PEP, truy vấn theo scope và DB grants/RLS khi threat model yêu cầu.

## 8. Định nghĩa permission theo “động từ nghiệp vụ và hậu quả”

Một quyền tốt cần trả lời **có thể gây tác động gì**. Không nên chỉ dựa vào HTTP method hay tên function, vì một route có thể:

- GET report nhưng đồng thời tạo một bản sao export mới;
- POST approve thay đổi trạng thái tài chính;
- PATCH order chứa cả ghi chú, owner, địa chỉ và amount;
- DELETE resource nhưng thực chất tạo một job xóa bất đồng bộ;
- GET search tiết lộ sự tồn tại của record, count hoặc highlight.

### Phân tách những thao tác dễ bị gộp

| Domain | Permission nhỏ đủ nghĩa | Không gộp với |
| --- | --- | --- |
| Orders | orders.summary.read | orders.pii.read, orders.export |
| Orders | orders.note.update | orders.owner.reassign, orders.amount.modify |
| Orders | orders.state.cancel | orders.refund.execute |
| Refunds | refunds.request | refunds.approve, refunds.execute |
| Customers | customers.contact.read | customers.full_profile.export |
| Reports | reports.summary.create | reports.raw_pii.export |
| Files | files.read | files.share, files.delete, files.download_link.issue |
| Identity | accounts.invite | accounts.role.grant, accounts.impersonate |
| Operations | services.restart | policies.update, secrets.decrypt |
| Keys | kms.sign | kms.decrypt, kms.grant.modify |

Granularity nên được điều chỉnh theo **mức độ khác nhau về rủi ro, nguồn phê duyệt và nghĩa vụ**, không phải chỉ theo số endpoint. Nếu hai thao tác cần người duyệt và dữ liệu giống nhau, có thể chia sẻ một permission; nếu một hành động có thể xuất dữ liệu nhạy cảm mà hành động kia không thể, cần cân nhắc tách.

### Phân loại quyền theo tính chất bảo mật

1. **Read/view:** có thể tiết lộ PII hoặc metadata; không mặc định vô hại vì “không ghi”.
2. **Write/update:** cần xem **field-level** và state transitions.
3. **Export/share:** tạo bản sao hoặc khả năng tải lại; cần recipient, projection, TTL và destination.
4. **Approve/execute:** tách nhiệm vụ, bind payload/version/amount; kiểm soát side effect.
5. **Manage grants/policy:** có thể thay chính cơ chế phân quyền, cần control-plane protection.
6. **Impersonate/delegate:** trao quyền thay người dùng, phải có scope, rationale, expiry và audit riêng.

### Permission namespace ổn định

~~~yaml
permission_catalog:
  orders.summary.read:
    resource_type: order
    risk: low_to_medium
    required_scope: tenant_and_assignment
  orders.pii.read:
    resource_type: order
    risk: high
    required_scope: tenant_assignment_and_purpose
  orders.note.update:
    resource_type: order
    risk: medium
    mutable_fields:
      - shipping_note
      - support_note
  refunds.execute:
    resource_type: refund_transaction
    risk: high
    required_context:
      - approved_transaction
      - amount
      - currency
      - order_state
    obligations:
      - idempotency
      - audit
~~~

Đây là schema **mang tính mô tả**, không tự được thực thi bởi PDP. Hệ thống cần catalog owner, changelog, type checking, test và đường triển khai policy cụ thể. Permission mới **mặc định không được cấp** cho role cũ nếu chưa được review.

## 9. Field-level và projection-level authorization

Một người có thể được phép mở **Order Detail** mà không được xem **payment instrument metadata, customer phone hoặc thông tin y tế đặc thù**. Nếu API dùng một quyền **orders.read** để trả mọi field, mức hạt còn quá thô.

### Tách tài nguyên, projection và action

~~~text
GET /orders/101?projection=summary
  Permission: orders.summary.read
  Fields: id, state, total, created_at

GET /orders/101?projection=contact
  Permission: orders.contact.read
  Fields: contact name, masked phone, approved address fields

GET /orders/101/export
  Permission: orders.export
  Context: tenant, approved fields, recipients, purpose, row limit

PATCH /orders/101/shipping-note
  Permission: orders.note.update
  Mutable fields: shipping_note
~~~

**Không tin projection do caller tự chọn** nếu nó có thể chuyển từ summary sang raw PII. Server phải ánh xạ từ tên projection được phép tới field allowlist đã quản lý. Ngay cả khi caller xin summary, response cần kiểm soát nested objects, optional fields, serializer, lỗi và logs.

### Anti-pattern: authorize đọc rồi trả raw ORM entity

~~~python
# SAI: một quyền read chung làm lộ mọi field của entity.
def get_order(actor, order_id):
    order = repository.find(order_id)
    if has_role(actor, "Viewer"):
        return serialize_all_fields(order)
    return forbidden()
~~~

**Hướng cải thiện:**

~~~python
# Pseudocode: policy, repository và response mapper cần thực thi thật.
def get_order_summary(verified_actor, order_id):
    order = repository.find_in_tenant_scope(
        order_id, verified_actor.trusted_tenant_scope
    )
    if order is None:
        return not_found_without_cross_tenant_details()

    if not authorization.permit(
        subject=verified_actor,
        action="orders.summary.read",
        resource=order,
    ):
        return deny_without_data()

    return {
        "id": order.id,
        "state": order.state,
        "total": order.total,
        "created_at": order.created_at,
    }
~~~

**Lưu ý:** dữ liệu được load trước khi kiểm tra quyền phải không rò qua logs, cache hoặc exception. DB query phải có scope/grants phù hợp. Với danh sách, search, count, autocomplete và batch, **permission phải áp vào từng resource hoặc queryset được chứng minh tương đương**, không chỉ endpoint ngoài.

### Quyền sửa field khác với quyền xem field

Ví dụ user được **xem customer address** để giao hàng nhưng không được **sửa owner_id, tenant_id, is_admin, payment_status**. Không map mọi field JSON vào domain entity; dùng command cụ thể cho field/transition được phép. Phần field-level permission không nhất thiết là hàng nghìn quyền riêng lẻ nếu các trường có **cùng sensitivity, cùng người phê duyệt và cùng workflow**.

## 10. Resource instance và relationship: role không tạo quyền với mọi object

Role **ProjectEditor** trong tenant A không đồng nghĩa được sửa mọi document của A. Người dùng có thể:

- Có role ProjectEditor nhưng chỉ được gán vào project P.
- Được sở hữu document D nhưng document đã chuyển owner.
- Có quyền Viewer qua parent folder, trừ tài liệu đánh dấu private.
- Là thành viên nhóm Team X trong một khoảng thời gian, nhóm sau đó bị đổi.

### Mô hình ReBAC có owner và scope

~~~text
tenant-A / project-P:
  owner: user-10
  editor: team-support-A
  viewer: user-17

project-P / document-D:
  inherits: viewer
  private: true
  explicit_viewer: user-10

Kết quả:
  user-17 có quyền xem project-P;
  user-17 không tự có quyền đọc document-D nếu private chặn inheritance;
  user-10 có quyền document-D theo explicit relation.
~~~

**Rule chặn inheritance phải rõ**: explicit deny, private override, graph traversal depth và conflict resolution cần được định nghĩa, không để mỗi service tự đoán. Relationship dữ liệu là tài sản cần bảo vệ: một user không được sửa **document.owner** hoặc **project.member** chỉ vì họ có quyền đọc.

### Phân biệt quyền sửa relationship với quyền sử dụng relationship

| Action | Quyền cần riêng | Lý do |
| --- | --- | --- |
| Đọc nội dung document | documents.read | Không cấp quyền mời thành viên |
| Thêm một viewer | documents.share | Có thể mở rộng tập người đọc |
| Chuyển owner | documents.owner.transfer | Thay đổi nguồn thẩm quyền lâu dài |
| Gỡ quyền người khác | documents.permissions.revoke | Có thể khóa chủ dữ liệu hoặc tạo sự cố |
| Bật public link | documents.public_link.issue | Tạo đường truy cập không dựa account trực tiếp |
| Xuất toàn project | projects.export | Tạo bản sao qua nhiều documents |

### Các câu hỏi ReBAC cần review

1. **Ai** được thêm/xóa relation, và có quyền trên subject/object nào?
2. Group membership kế thừa ra sao, group lồng nhau có vòng hoặc depth rất lớn không?
3. Khi parent/private flag đổi, cache decision được invalidated thế nào?
4. Khi owner bị offboard, quyền được chuyển cho ai?
5. Một document ở tenant B có được tham chiếu làm child của project A không?
6. Nếu service có quyền đọc graph toàn hệ, IAM/PEP ở đâu giới hạn việc tiết lộ?

Không nên thay “role explosion” bằng một **relationship graph không thể kiểm chứng**. ReBAC cần data model, ownership, search/query authorization và test quyền gián tiếp.

## 11. Trách nhiệm nghiệp vụ, SoD và cấp quyền tạm thời

Một trường hợp đặc biệt của granularity là phân biệt **đề xuất, phê duyệt và thực thi**. Ví dụ role **BillingStaff** quá rộng có thể vừa tạo refund vừa phê duyệt và gửi tiền.

### Chia quyền theo bước và theo giao dịch

~~~text
refunds.request:
  User tạo yêu cầu hoàn tiền một order hợp lệ.

refunds.approve:
  Approver đủ thẩm quyền duyệt đúng order, amount, currency
  và không phải requester nếu policy yêu cầu SoD.

refunds.execute:
  Workload thực thi approved transaction, ràng buộc
  payload, trạng thái, idempotency và authority còn hạn.
~~~

Tách ba quyền không nhất thiết tạo ba vai trò cho **mỗi mức tiền và mỗi tenant**. Có thể dùng:

- **Role** RefundRequester, RefundApprover và PaymentExecutor (workload).
- **Scope** tenant, bộ phận hoặc giao dịch.
- **Condition** amount threshold, independent approver, transaction version, expiry.
- **Obligation** MFA step-up, dual approval, audit, idempotency.

### Static và dynamic SoD

| Kiểu | Ví dụ | Điều kiện kiểm chứng |
| --- | --- | --- |
| **Static separation of duties** | Một user không được đồng thời có role yêu cầu và duyệt loại giao dịch rủi ro cao | Kiểm tra khi cấp role và khi role hierarchy đổi |
| **Dynamic separation of duties** | Cùng người có thể giữ hai role hợp lệ nhưng không vừa đề xuất vừa duyệt **một giao dịch** | Kiểm tra actor/requester/approval cụ thể tại thời điểm hành động |
| **Four-eyes approval** | Hai người độc lập cần chấp thuận thay policy | Approval có integrity, role và version, không tự duyệt |
| **JIT/JEA access** | Operator chỉ cần production restart trong thời hạn ngắn | Grant có scope/TTL, nguồn phê duyệt và revoke evidence |

**SoD là điều kiện chính sách thực sự**, không chỉ là hai nhãn role trong UI. Khi một người có thể sửa approver list, impersonate user hoặc tự thay workflow, SoD có thể bị vượt qua ở control plane.

### Delegation và quyền thay mặt

Khi Support truy cập tài khoản khách để hỗ trợ, cần phân biệt **workload identity**, **human subject** và **delegated authority**. Delegated session chỉ được phép trong purpose/ticket/resource và thời hạn rõ. Không nên cung cấp quyền **impersonate_any_user** cho mọi SupportAgent chỉ vì role catalog đơn giản.

## 12. Role hierarchy: inheritance có thể phình quyền hơn là giảm role

Role hierarchy cho phép cấp quyền chung một lần. Ví dụ:

~~~text
SupportReader:
  orders.summary.read

SupportEditor inherits SupportReader:
  orders.note.update

SupportLead inherits SupportEditor:
  ticket.assignment.manage

DataPrivacyReviewer:
  orders.pii.read (separate role, approval required)
~~~

Cách này có thể giảm trùng lặp. Nhưng nếu thêm **orders.pii.read** vào SupportReader, cả SupportEditor và SupportLead có thể nhận quyền nhạy cảm ngoài ý muốn.

### Những bất biến cần giữ với hierarchy

- **Không có vòng kế thừa** hoặc giải thuật quyền không xử lý vòng.
- Permission được cấp/thu hồi ở role cha có **impact analysis** tới tất cả role con, user và tenants.
- **Explicit deny hoặc exclusion** có ngữ nghĩa được định nghĩa; không tùy tiện gộp rồi đoán quyền.
- Role cấp qua parent không tự vượt **tenant/resource scope** của grant gốc.
- Chức năng admin/PII/export/approve không được “vô tình đi theo” một role cha dùng phổ biến.
- Khi role con bị thay, **effective permissions** phải được tính/kiểm chứng, không chỉ xem direct assignments.

### Vai trò nhóm và vai trò giao dịch

**Không lạm dụng hierarchy cho những thuộc tính có vòng đời ngắn**. Nếu user được giao xử lý order 101 trong một giờ, tốt hơn lưu **assignment relation** hoặc scope grant có hạn thay vì tạo role **SupportTemp101** và cho kế thừa cả SupportLead.

### Policy conflict nên được quyết định có chủ đích

Ví dụ user có role **ReportsViewer** nhưng resource đánh dấu **restricted**. Có ba cách diễn giải thường gặp:

1. **Global allow nếu có bất kỳ role nào Permit** (nguy hiểm nếu bỏ rule restricted).
2. **Deny-overrides** cho các restriction có ưu tiên rõ.
3. **Condition/obligation**: role cấp khả năng chung, resource policy phải xét classification, tenant và purpose.

Không có một quy tắc conflict đúng cho mọi policy engine. Thiết kế phải định nghĩa **combinator, policy ordering, default, NotApplicable/Indeterminate và nghĩa vụ**; test chứng minh rằng một rule mới không tự “ghi đè” ràng buộc cũ.

## 13. Contract authorization: đánh giá đúng subject–action–resource–context

Một phương thức **isAdmin(user)** không cho biết user được quyền gì trên resource nào. Một facade có kiểu **canDoAnything(user)** càng dễ ẩn quyền. Thiết kế tốt tách identity, policy input và side effect bằng một contract có thể kiểm chứng:

~~~yaml
# Ví dụ khái niệm, không được coi là policy runtime mặc định.
authorization_request:
  subject:
    verified_principal_ref: user-17
    tenant_membership_ref: membership-A-17
  action: orders.note.update
  resource:
    type: order
    id: order-101
    tenant_ref: tenant-A
    assignment_version: 31
  context:
    purpose: customer_support
    client_channel: web
    requested_fields:
      - shipping_note
    policy_version: current

authorization_response:
  decision: Permit
  obligations:
    - audit
  valid_for:
    action: orders.note.update
    resource_id: order-101
    resource_version: 45
~~~

**Các trường trong YAML chỉ minh họa.** Caller không được tự điền **verified_principal_ref**, role, tenant hay assignment_version rồi bắt server tin. Server phải lấy từ **verified identity**, **tenant registry**, **protected resource store** và các nguồn authority khác. Giá trị **decision=Permit** không phải bằng chứng nếu YAML được user gửi; chỉ kết quả từ PDP có trust boundary thích hợp và PEP có thể cưỡng chế mới được sử dụng.

### Bốn mức phải kiểm chứng

1. **Authentication:** subject/workload thực sự là ai; token/issuer/audience/session còn hợp lệ không?
2. **Policy decision:** subject có permission hành động không, grant có scope/conditions còn hiệu lực không?
3. **Business-state guard:** resource còn thuộc scope không, trạng thái/amount/version có thay đổi không?
4. **Enforcement:** không có side effect trên data store/provider khi thiếu Permit hoặc nghĩa vụ bắt buộc.

Một permission tốt có thể là **orders.note.update**, nhưng **action/resource policy** vẫn phải kiểm tra order được phân công cho actor, thuộc tenant đúng và chỉ update các field được cho phép. Không thể thay cả bốn mức bằng một role kiểm tra ở Gateway.

## 14. PEP, PDP và complete mediation trong hệ nhiều đường vào

**Policy Decision Point (PDP)** tính quyết định; **Policy Enforcement Point (PEP)** chặn tác động. Nếu PDP trả Deny nhưng ứng dụng bỏ qua kết quả, role catalog dù tinh vi cũng vô nghĩa.

~~~mermaid
flowchart LR
    USER[Browser / API caller] --> G[Gateway: authentication]
    G --> S[Orders Service / PEP]
    INT[Internal service] --> S
    S --> PDP[Policy Decision Point]
    PDP --> CAT[Role / Permission catalog]
    PDP --> ATTR[Trusted attributes / relations]
    PDP -->|Decision + obligations| S
    S -->|Authorized scoped operation| DB[(Orders DB)]
    S -->|Approved job| Q[(Queue)]
    Q --> W[Worker / Execution PEP]
    W --> PDP
    W -->|Constrained access| DB
    W --> PAY[Payment / Export adapter]
    ADMIN[Admin / CI] -->|Separate authorization path| CAT
~~~

**Gateway authentication không bảo vệ tự động những đường sau**:

- Internal endpoint gọi Orders Service trực tiếp.
- Worker thực thi job từ queue mà không qua controller.
- Data migration, batch, admin CLI, cron, debug endpoint.
- Raw SQL hoặc storage SDK truy cập tài sản ngoài service.
- API phiên bản cũ chỉ kiểm tra role chung.
- Signed URL cho tải file sau khi API đã tạo.

Mỗi đường thực hiện **protected action** phải có PEP/guard thích hợp; ở DB/KMS/storage cần role/grant độc lập để giảm hậu quả nếu service logic sai.

### Non-bypassability và role explosion

Một hệ thống có 2.000 role chi tiết nhưng một endpoint **/internal/export-all** không áp policy vẫn dễ bị lộ dữ liệu. Ngược lại, một danh mục role nhỏ cộng **resource PEP, workload IAM và field projection** thực thi đúng thường có thể kiểm soát tốt hơn nhiều.

### Fail secure khi policy không xác định được

| PDP/PEP outcome | Hành vi với protected action |
| --- | --- |
| Permit hợp lệ, đúng resource/action và obligations hoàn thành | Cho phép chính hành động được kiểm tra |
| Deny | Không thực thi |
| NotApplicable / không có policy | Không tự coi là Permit |
| Indeterminate / attribute thiếu | Không thực thi; lỗi/khắc phục theo contract |
| PDP timeout/lỗi | Không fallback global admin hoặc allow-all |
| Cached Permit hết hạn/sai scope | Không sử dụng; xác minh lại theo policy |
| Resource đổi owner/tenant/version | Không áp quyết định cũ cho đối tượng mới |

**Deny không nhất thiết trả HTTP 403 trong mọi trường hợp.** Có thể trả 401, 403, 404, 409, 503 tùy lý do và chính sách tránh tiết lộ tài nguyên; điều cốt lõi là **không có dữ liệu/side effect trái quyền**.

## 15. Pseudocode triển khai RBAC + scope + field guard

Mẫu sai khi hệ thống chỉ kiểm tra role tên chung:

~~~python
# SAI: permission quá thô, không xem action/tenant/resource/field.
def patch_order(actor, order_id, payload):
    if actor.role in {"Editor", "Admin"}:
        order = db.find(order_id)
        for field, value in payload.items():
            setattr(order, field, value)
        db.commit()
        return order
    return forbidden()
~~~

Người dùng có role Editor có thể gửi **owner_id, tenant_id, payment_status, approved** nếu ORM cho phép mapping; một người ở A có thể sửa đơn B nếu ID không có scope.

### Hướng thiết kế

~~~python
# Pseudocode: identity, policy, DB và exception thực tế cần triển khai riêng.
ALLOWED_NOTE_FIELDS = {"shipping_note", "support_note"}


def update_order_note(request, order_id, payload):
    actor = identity.verify(request)
    if actor is None:
        return unauthenticated()

    if set(payload.keys()) - ALLOWED_NOTE_FIELDS:
        return reject_unsupported_fields()

    notes = validate_note_content(payload)
    if notes is None:
        return invalid_request()

    with unit_of_work.transaction() as tx:
        order = tx.orders.find_for_update_in_verified_tenant(
            order_id, actor.tenant_scope
        )
        if order is None:
            return not_found_or_denied()

        try:
            decision = policy.evaluate(
                subject=actor,
                action="orders.note.update",
                resource=order,
                context={
                    "tenant": order.tenant_id,
                    "assignment": order.assignee_id,
                    "fields": tuple(notes.keys()),
                },
            )
        except (TimeoutError, ConnectionError, ValueError):
            return unavailable_without_side_effect()

        if not valid_permit_and_obligations(decision, order, notes):
            return deny_without_side_effect()

        order.update_approved_note_fields(notes)
        tx.commit()
        return success_with_scoped_projection(order)
~~~

Đây là **ví dụ định hướng**, không phải code production. PEP phải xét source/expiry của actor và role; **find_for_update_in_verified_tenant** cần dùng trusted tenant scope; transaction cần rollback nếu lỗi; field mapping không được có setters khác; DB role cần đủ hẹp. Nếu authorization phụ thuộc trạng thái ngoài DB (như role bị thu hồi), row lock **không tự khóa** trạng thái ở PDP/IdP.

### Chặn ở executor chứ không chỉ ở API

Với refund bất đồng bộ, cần các vai trò khác nhau:

~~~text
User requester:
  action = refunds.request
  resource = order-101, tenant-A

Human approver:
  action = refunds.approve
  scope = tenant-A, amount threshold, SoD, approval expiry

Refund Worker:
  action = refunds.execute
  authority = approved transaction id and bound payload
  credential = narrowly scoped payment adapter identity
~~~

Worker không được tự coi trường **approved=true** trong queue là permission. Nó phải xác minh **job provenance, approval, transaction scope/version, authority hiện hành và idempotency**, kể cả khi Orders API trước đó đã kiểm tra role.

## 16. Role/permission policy data: ai được cấp, sửa, thu hồi?

Một lỗi thường bị bỏ qua: team định nghĩa role rất hạt mịn nhưng cho phép **một người sửa role catalog, tự cấp membership và tự duyệt access request**. Đó là đường nâng quyền ở control plane.

### Những dữ liệu policy cần bảo vệ

| Tài sản | Quyền đọc | Quyền sửa/duyệt | Rủi ro nếu sai |
| --- | --- | --- | --- |
| Permission catalog | Reviewer, developers theo nhiệm vụ | Policy owner/security approval | Thêm action nguy hiểm vào permission phổ biến |
| Role definitions | IAM/app owners, auditor | Role owner, review workflow | “Viewer” vô tình nhận export/admin quyền |
| Role hierarchy | IAM/policy owner | Change review và impact analysis | Quyền nhạy cảm kế thừa xuống hàng loạt |
| User/tenant grants | Tenant/application owner đúng scope | Authorized grant admin, approver | Self-grant/cross-tenant privilege escalation |
| Relationship graph | App/data owner đúng scope | Resource owner/share approver | Tự gắn owner của resource nhạy cảm |
| Attributes | Attribute authority tương ứng | Nguồn được tin (HR/tenant registry/DB) | Caller tự khai clearance/region/tenant |
| PDP configuration | Platform/security | Change-controlled deploy | Default allow hoặc policy conflict bất ngờ |
| PEP runtime config | App/platform owners | CI/deployment approval | Tắt middleware trên route legacy |
| Audit | Security/auditor có quyền | Chính sách immutable/tamper-evident phù hợp | Che dấu self-approval hoặc privilege grant |

### Quy tắc “quyền sửa quyền” phải tách

**accounts.role.assign** có thể nguy hiểm hơn nhiều quyền đọc business data. Với role quản trị, hạn chế người có thể:

- Tạo một role mới.
- Thêm permission vào role đã dùng rộng.
- Gán role cho chính mình.
- Thêm chính mình làm owner/approver.
- Thay policy override hoặc emergency path.
- Sửa/xóa log chứng minh hành động cấp quyền.

**Administrative permission cũng cần action/resource/scope/condition**, ví dụ chỉ cho tenant admin A gán role SupportAgent đã được duyệt trong A, không cho gán GlobalSystemAdmin hoặc cấp membership ở B.

### Quyền mặc định sau thêm permission

Khi sản phẩm thêm **reports.raw_data.export**, quyền mới **không được tự rơi vào role Viewer cũ** chỉ vì mapping wildcard **reports.\***. Permission catalog nên có **review owner, versioning, backward compatibility và release test** để không vô tình mở rộng quyền.

## 17. Cấp quyền theo thời gian: JIT, expiry, cache và thu hồi

Role explosion một phần bắt nguồn từ những quyền ngoại lệ: **AdminForToday**, **TemporaryAnalyst**, **SupportForCustomerX**. Nếu ngoại lệ là tạm thời, thường có thể quản lý bằng **scoped grant có thời hạn** thay vì tạo role vĩnh viễn.

~~~yaml
grant:
  id: grant-742
  subject_ref: operator-17
  permission: service.restart
  resource_scope:
    environment: production
    service: payments-api
  purpose_ref: incident-203
  approved_by: oncall-lead-4
  valid_from: "2026-12-03T09:00:00Z"
  expires_at: "2026-12-03T09:30:00Z"
  max_uses: 3
  status: active
~~~

Grant trên chỉ là **ví dụ record**, chưa đủ đảm bảo có PEP kiểm tra hết hạn/số lần dùng. Nếu **max_uses** cần enforcement khi có concurrency, phải có counter/transaction phù hợp; nếu operator có quyền tự sửa clock/grant store thì các điều kiện có thể bị vượt.

### Những vòng đời cần quản lý

1. **Request/approval:** ai xin, ai duyệt và vì sao.
2. **Grant effective:** role/permission có thực sự được cấp tại PEP/IAM không?
3. **Usage:** sử dụng trong action/resource/cửa sổ nào.
4. **Expiry/revocation:** khi hết hạn hoặc người dùng chuyển vai trò, làm sao chặn session/token cũ?
5. **Reconciliation:** so sánh policy mong muốn và effective grants ở application, DB, KMS, cloud.
6. **Review/cleanup:** ai chịu trách nhiệm dormant/temporary grants không còn lý do.

### Cache authorization và role changes

Nếu API cache quyết định **user-17 can read order-101** trong một giờ, rồi user bị thu hồi role trong phút đầu, kết quả cache có thể còn cho phép tới TTL nếu không có invalidation hoặc recheck.

Một cache key authorization cần ràng buộc **subject, action, resource, tenant, các thuộc tính context chi phối kết quả, policy/grant version, validity**. Tùy thiết kế, có thể dùng **capability ngắn hạn** hoặc **permission lookup trực tuyến** cho thao tác rủi ro cao. Không tuyên bố revoke tức thời nếu runtime vẫn dùng bearer token/Permit đã cấp không có revalidation.

### Vai trò nào nên là standing, vai trò nào nên là JIT?

| Loại quyền | Gợi ý cách cấp |
| --- | --- |
| Xem summary của đơn được phân công | Role nghiệp vụ + relationship/tenant check |
| Approve refund vượt hạn mức | Role với condition/transaction approval, có review |
| Export toàn bộ PII | Scoped grant/JIT và approval/purpose, projection control |
| Production emergency restart | JIT grant theo incident/service/expiry |
| Modify IAM/KMS policy | Privileged workflow, SoD và logging mạnh |
| Worker đọc dataset theo job | Workload role hẹp + execution authority theo job |

Các gợi ý không thay thế threat model của tổ chức. Điều cần kiểm tra là **thời gian quyền tồn tại có tương xứng với nhu cầu**, khả năng thu hồi và phạm vi hậu quả nếu principal bị chiếm.

## 18. Khi mô hình quá mịn tạo thêm vấn đề

**Permission explosion** là mặt trái nếu team tạo một permission cho từng button, field, row và version mà không có mô hình nhóm/ngữ nghĩa ổn định.

### Các phản tác dụng

- **Policy khó review:** hàng nghìn permission không có mô tả hậu quả rõ.
- **Quy tắc mâu thuẫn:** role cho phép update, resource policy deny, field policy allow, app tự chọn precedence.
- **Grant drift:** một action mới không được đưa vào mọi role hoặc vô tình được đưa vào role phổ biến.
- **Hiệu năng:** n+1 PDP lookups trên danh sách lớn, graph traversal đắt.
- **Khả dụng:** policy service lỗi khiến protected operations phụ thuộc mạng quá nhiều.
- **UX:** hàng nghìn checkbox quyền khiến tenant admin không hiểu họ đang cấp gì.
- **Schema coupling:** permission gắn thẳng tên cột DB làm migration khó khăn.
- **Audit khó đọc:** không liên kết được action kỹ thuật với nghiệp vụ hoặc người chủ tài sản.

### Cách chọn mức hạt vừa đủ

1. **Bắt đầu từ business action và dữ liệu bị ảnh hưởng**, không từ từng endpoint.
2. **Tách permission** khi hai hành động khác nhau về người duyệt, tác động, độ nhạy hoặc điều kiện.
3. **Gom permission** khi chúng luôn được cấp cùng nhau, cùng owner/risk và không tạo quyền quá mức.
4. **Dùng resource scope hoặc relationship** thay vì role theo từng object/project/tenant.
5. **Dùng attribute conditions** cho amount, state, purpose và thời hạn.
6. **Dùng projection/field allowlists** thay vì một permission riêng cho mọi cột không có ý nghĩa nghiệp vụ.
7. **Tách control-plane capabilities** khỏi quyền sử dụng data plane.
8. **Kiểm thử và đo quyền hiệu lực**; đơn giản hóa tên role không được làm thay đổi Permit/Deny trái dự kiến.

### Heuristic khi quyết định có tách permission không

| Câu hỏi | Nếu câu trả lời là Có |
| --- | --- |
| Hai hành động có hậu quả bảo mật khác nhau? | Nên tách hoặc thêm nghĩa vụ policy rõ |
| Có nhóm người được phép A nhưng không được B? | Nên có permission khác hoặc scope/condition riêng |
| A và B dùng nguồn thẩm quyền/approval khác nhau? | Không nên gộp mù |
| Chỉ khác tenant/project ID? | Thường dùng scoped grant, không tạo role khác |
| Chỉ khác amount/state/time? | Dùng condition với nguồn thuộc tính đáng tin |
| Chỉ khác một field PII và trách nhiệm truy cập? | Dùng projection/field-level action phù hợp |
| Permission chỉ biểu diễn một UI button không có side effect riêng? | Cân nhắc không tạo quyền mới |

## 19. Role engineering: phát hiện role trùng, chuẩn hóa và giảm ngoại lệ

**Role engineering** là quá trình xác định bộ role phục vụ nghiệp vụ dựa trên trách nhiệm, permission, tài nguyên và kiểm soát rủi ro. Có thể kết hợp:

- **Top-down:** phỏng vấn business/data owners, xác định trách nhiệm, phân công nhiệm vụ, SoD và các hành động cần được phê duyệt.
- **Bottom-up:** phân tích grants hiện có, cách sử dụng thực tế, danh mục resource và mẫu quyền để phát hiện nhóm lặp.
- **Hybrid:** dùng dữ liệu để đề xuất role nhưng để policy owner và người chịu trách nhiệm nghiệp vụ **phê duyệt ý nghĩa và hậu quả**.

**Role mining tự động** chỉ là công cụ gợi ý. Việc user đã sử dụng một quyền nhiều lần **không chứng minh họ nên tiếp tục có quyền đó**; dữ liệu quyền hiện tại có thể chứa overpermission, tài khoản bị chiếm, ngoại lệ cũ hoặc thiếu logging.

### Quy trình chuẩn hóa role catalog

1. **Thu thập effective grants:** không chỉ direct group membership; gồm thừa kế, nested groups, policy conditions, tenant-scoped roles, IAM, DB/KMS và delegated permissions.
2. **Xác định permission catalog:** đặt tên theo hành động nghiệp vụ, tài nguyên và hậu quả.
3. **Phân loại vai trò:** baseline, nghiệp vụ, tài nguyên hẹp, privileged, JIT, workload, legacy.
4. **Phân tích sự trùng lặp:** các role có gần như cùng permission và cùng approval owner có thể hợp nhất.
5. **Tách thuộc tính biến động khỏi tên role:** tenant, project ID, assignment, amount, expiry, purpose.
6. **Phân tích impact:** ai sẽ **được thêm** hoặc **bị mất** quyền nếu đổi mapping; ưu tiên review mọi permission nhạy cảm.
7. **Thiết kế role/permission mới:** owner, description, scope, action, expiry, grant conditions, SoD và test cases.
8. **Chạy song song chính sách cũ–mới** trong môi trường kiểm soát; phát hiện thay đổi decision trước cutover.
9. **Migrating từng phạm vi:** không bật allow-all hoặc cấp tạm admin để xử lý compatibility.
10. **Retire legacy roles và grants:** có thời hạn, deprecation, revoke, audit và hướng dẫn xử lý exception.

### Ví dụ phân rã role phình to

Giả sử tồn tại 12 role:

~~~text
Support_A_Read
Support_B_Read
Support_C_Read
Support_A_Note
Support_B_Note
Support_C_Note
Support_A_PII
Support_B_PII
Support_C_PII
Support_A_TempManager
Support_B_TempManager
Support_C_TempManager
~~~

Nếu các vai trò có cùng bản chất qua tenant, có thể xem xét:

~~~text
Role definitions:
  SupportReader -> orders.summary.read
  SupportEditor -> orders.summary.read, orders.note.update
  PrivacyReviewer -> orders.pii.read

Scoped grants:
  user-1: SupportEditor @ tenant A, condition assigned_to
  user-2: SupportReader @ tenant B
  user-3: PrivacyReviewer @ tenant C, expiry/approval

Temporary delegated access:
  incident-scoped grant @ tenant A, 30-minute expiry, no admin wildcard
~~~

**Không đơn thuần đếm 12→3 và coi là thành công.** Nếu role mới **SupportEditor** tự cấp orders.note.update cho người trước đây chỉ có read, đó là privilege expansion. Cần so sánh **effective permissions theo principal–action–resource–context** trước và sau, đồng thời kiểm chứng rằng ngoại lệ cũ không được giữ ngoài thời hạn.

### Đánh giá role quá rộng hoặc quá hẹp

| Role | Vấn đề | Phương án xem xét |
| --- | --- | --- |
| GlobalAdmin | Quyền mọi tenant và control plane | Scope/privileged workflow, JIT/SoD |
| TenantViewer_123 | Tenant nằm trong tên role | Viewer role chung + tenant grant |
| Order101Reader | Resource instance nằm trong tên role | Relationship/resource grant |
| AllSupportAllPII | Gộp xem ticket và full PII | Role Support + permission/projection riêng |
| TemporaryProdFixer | Quyền tạm biến thành standing | JIT grant có TTL và owner |
| ReadBillingAndApproveRefund | Hai nhiệm vụ có rủi ro/SoD khác | Quyền request/approve/execute riêng |
| Many tiny button roles | Catalog khó vận hành | Gom action cùng hậu quả/approval |

## 20. Migration an toàn: giảm role không được thay đổi quyết định ngoài dự kiến

Chuyển từ hệ thống **if role == Admin** hoặc nhiều role hardcoded sang PDP/hybrid RBAC không chỉ là sửa tên quyền. Đây là thay đổi **security-critical** có thể làm tăng quyền âm thầm.

### Bước 1 — Ghi baseline quyết định

Tạo test matrix gồm:

~~~text
subject, action, resource_type, resource_id,
tenant, relationship, resource_state,
context, current_policy_version,
old_decision, new_expected_decision, approval_owner
~~~

Lưu ý dữ liệu baseline có thể chứa **permission đang quá rộng**. Do đó **old_decision=Permit** không tự là tiêu chuẩn đúng. Data owner/security phải quyết định **Permit nào cần giữ**, **Permit nào cần thu hồi** và **Deny nào cần giữ hoặc điều chỉnh**. Test matrix nên có cả synthetic principals, resource states và unauthorized paths.

### Bước 2 — Quy tắc thay đổi permission rõ ràng

Ví dụ:

| Thay đổi | Mục tiêu | Cổng kiểm tra |
| --- | --- | --- |
| Tách orders.read thành summary/PII | Hạn chế data exposure | Viewer cũ không tự nhận PII khi migration |
| Thay role theo tenant bằng scoped grants | Giảm số role | Không mở rộng tenant scope hoặc union membership |
| Thay role theo object bằng relationship store | Hỗ trợ project/document | Ownership và inheritance tương đương theo policy đã duyệt |
| Tách refunds.manage | SoD request/approve/execute | Không ai tự duyệt giao dịch của mình trái policy |
| Đổi admin wildcard sang JIT | Giảm standing privilege | Các đường vận hành hợp lệ có runbook và emergency access riêng |
| Thêm policy ở worker | Chặn async bypass | Queue events cũ, replay, job đang chạy không bỏ guard |

### Bước 3 — Shadow evaluation có giới hạn

~~~text
Request arrives
  -> Enforce CURRENT policy ở PEP
  -> Evaluate NEW policy ở shadow mode (chỉ ghi outcome)
  -> Compare results using safe metadata
  -> Classify diffs: intended tightening / intended expansion /
                    suspicious expansion / regression / unknown
  -> Review by policy/resource owner
  -> Deploy staged enforcement after approval
~~~

**Shadow result không được tạo side effect** và không được tự mở quyền vì policy mới trả Permit. Tránh ghi PII/token vào logs so sánh; sử dụng principal/resource references có ACL và correlation ID. Policy mới có thể cần thêm attribute; nếu attribute không có ở dữ liệu lịch sử, ghi **Unknown** thay vì tự mặc định Permit.

### Bước 4 — Cutover không có cửa sổ bypass

- Đảm bảo **mọi API/worker/cron/legacy path** dùng enforcement phù hợp.
- Không cho “nếu policy mới lỗi thì quay về role=Admin” trừ một cơ chế recovery riêng đã review, không tự nới quyền.
- Có **versioned policy deployment, canary/rollback** nhưng rollback không được mang lại lỗi nghiêm trọng đã biết mà không có risk decision.
- Sau cutover, kiểm tra **effective grants**, revoke role cũ và invalidation cache/session theo policy.
- Theo dõi Deny spikes, legitimate traffic regression và permission expansion; không “sửa nhanh” bằng wildcard grants.

### Policy versioning và compatibility

Nếu permission cũ tên **orders.manage** được dùng bởi client cũ, có thể cần **mapping migration** tạm:

~~~text
Legacy permission: orders.manage
New actions:
  orders.summary.read
  orders.note.update
  orders.owner.reassign
  orders.export

Không tự ánh xạ orders.manage -> tất cả new actions.
Mapping phải dựa vào scope/hậu quả đã được chấp thuận.
~~~

Mỗi hành động mới cần quyết định ai được cấp. Nếu không biết ý nghĩa role cũ, ưu tiên **chặn hành động nhạy cảm chưa được review** và thiết kế lộ trình điều chỉnh, không giả định backward compatibility đồng nghĩa full privilege.

## 21. Chỉ số chất lượng mô hình quyền và rủi ro tồn dư

Đo role explosion phải dựa cả trên **độ phức tạp** lẫn **đặc quyền thực tế**.

| Chỉ số | Cách tính/quan sát | Giới hạn |
| --- | --- | --- |
| Tổng role definitions | Số role có nghĩa vụ quản trị và phiên bản riêng | Nhiều role có thể cần thiết ở hệ nhiều domain |
| Role duplication ratio | Tỷ lệ role có permission set tương tự trong cùng ngữ cảnh | Set giống nhưng approval owner/risk khác vẫn có thể cần tách |
| Scoped-grant adoption | Tỷ lệ quyền biến động biểu diễn bằng scope/grant thay vì tên role | Scope không đúng nguồn vẫn là lỗi |
| Direct-user exceptions | Số grants cá nhân ngoài role catalog | Có thể hợp lệ nếu JIT và owner/expiry rõ |
| Standing privileged grants | Quyền nhạy cảm không có TTL/justification | Không bao phủ grant gián tiếp hoặc workflow tạo admin |
| Stale grants/expired roles | Grants còn hiệu lực sau khi hết nhu cầu | Phải đo tại PEP/IAM, không chỉ database catalog |
| Effective permission expansion | Số tổ hợp principal/action/resource mới Permit ngoài mục tiêu phê duyệt | Phụ thuộc phạm vi test/inventory |
| Policy decision coverage | Các đường tới tài sản có PEP và case test | 100% đường đã biết không chứng minh không có shadow path |
| Cross-tenant denial correctness | Unauthorized requests bị chặn ở resource đích | Test hữu hạn, cần kiểm tra cache/search/exports |
| Legitimate Permit success | Hành động hợp lệ vẫn chạy đúng | Không đánh đổi availability hoàn toàn để giảm role |
| Change-review latency | Thời gian cấp/sửa/revoke quyền đúng | Tăng kiểm soát có thể tạo quy trình quá nặng |
| Policy evaluation latency | PEP/PDP/cache impact theo critical flows | Tối ưu không được làm mất scope hoặc fail secure |

### Không dùng metric làm mục tiêu thay cho an toàn

~~~text
Bad objective:
  Giảm số role từ 500 xuống 10 bằng cách cho mọi Viewer đọc mọi dữ liệu.

Better objective:
  Giảm duplicated role definitions và standing exceptions
  TRONG KHI vẫn giữ/tăng đúng scope, giảm overpermission,
  không xuất hiện unintended Permit cho hành động nhạy cảm,
  và luồng hợp lệ còn dùng được.
~~~

Một chỉ số **Role duplication** nên xem xét **permission semantics và điều kiện**, không chỉ tên permission. Hai role có cùng direct permissions nhưng khác **resource scope, approval owner hoặc SoD** chưa chắc nên hợp nhất.

## 22. Quy trình design review permission granularity

Khi đề xuất thêm role, action hoặc điều kiện, tổ chức có thể dùng các bước:

1. **Định nghĩa tác vụ người dùng:** ai cần làm gì, trên resource nào, mục đích nào và hậu quả gì?
2. **Phân loại tài sản:** dữ liệu, tiền, quyền quản trị, export, key và blast radius.
3. **Liệt kê subject classes:** user, service, worker, admin, tenant member, external partner.
4. **Kiểm kê trust boundaries:** API, Gateway, service, DB, queue, search, file, control plane.
5. **Chọn granularity action:** đủ tách hậu quả/approval nhưng không tạo một permission vô nghĩa cho mọi UI widget.
6. **Chọn scope và relation:** tenant, project, owner, assignment, resource, dataset, environment; kiểm tra nguồn sự thật.
7. **Chọn điều kiện:** state/amount/purpose/time/risk, nghĩa vụ MFA/SoD/audit.
8. **Rà soát role catalog:** permission mới có thuộc trách nhiệm cũ không, có tạo wildcard/hierarchy expansion không?
9. **Định nghĩa policy conflict/default:** xử lý Deny/NotApplicable/Indeterminate, inheritance/override.
10. **Đặt PEP gần side effect:** không chỉ hide UI hoặc kiểm tra ở Gateway.
11. **Kiểm tra triển khai:** DB/IAM/KMS roles, query filters, field projection, async worker authority, cache scope.
12. **Lập test matrix:** Permit, Deny, edge cases, role/tenant changes, race/failure, direct/legacy paths.
13. **Ghi owner/ADR:** ai cấp, ai review, retention của grant, migration, performance và rollback.

### Câu hỏi cần trả lời khi một role mới được đề xuất

| Câu hỏi | Cách diễn giải |
| --- | --- |
| Nó khác role hiện tại ở hành động hay chỉ scope? | Nếu chỉ scope, dùng scoped grant thay vì role mới |
| Nó chỉ tồn tại cho một order/project? | Cân nhắc ReBAC hoặc resource grant |
| Nó tồn tại tới khi hoàn thành incident? | JIT/expiry, không permanent role |
| Nó tách người được xem PII khỏi người xem summary? | Permission/projection riêng theo sensitivity |
| Nó có quyền thay role/policy? | Áp privileged governance/SoD |
| Quyền mới có chạm external provider/KMS không? | Cần executor PEP và workload grants hẹp |
| Role này được cấp qua một role cha? | Review effective permissions và impact kế thừa |
| Policy engine không khả dụng thì sao? | Fail secure cho protected action |

### Invariants kỹ thuật để nghiệm thu

| Mã | Bất biến | Điểm kiểm chứng |
| --- | --- | --- |
| A01 | Chỉ principal xác minh được mới có authority | IdP/session/workload authn |
| A02 | Một permission không tự mở rộng sang action khác | Action-specific PEP |
| A03 | Tenant grant không được dùng để truy cập tenant khác | Resource tenant lookup và data layer |
| A04 | Role không thay thế resource ownership/relationship checks | Business PEP/relationship store |
| A05 | Field không thuộc projection/update allowlist không được xuất/sửa | Serializer, repository, data API |
| A06 | Approval/JIT/SoD có scope và thời hạn, không tự nâng quyền | Approval store/control plane |
| A07 | Không có side effect khi Deny, thiếu thuộc tính, lỗi PDP | API, DB, provider, storage |
| A08 | Cache/session cũ không được cấp quyền ngoài cửa sổ thu hồi đã định | Token/authorization cache tests |
| A09 | Worker và đường direct/legacy không bypass PEP | Async executor và runtime inventory |
| A10 | Role hierarchy/wildcard changes không tạo Permit nhạy cảm ngoài phê duyệt | Effective policy diff |
| A11 | Quyền admin sửa policy không tự cấp hoặc tự duyệt trái quy tắc | Role management/audit |
| A12 | Luồng Permit hợp lệ còn hoạt động, độ trễ trong ngưỡng chấp nhận | End-to-end positive tests |

## 23. Ma trận kiểm thử role explosion và permission granularity

Các bài kiểm thử bên dưới dùng **dữ liệu giả, principal thử nghiệm, tenant A/B/C** và các nguồn quyền có cấu hình giống runtime trong môi trường được cấp phép. Không chạy những ca cố ý bypass hoặc thao tác quyền thật trên production ngoài quy trình kiểm thử được ủy quyền.

| Mã | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| P01 | User A có role SupportReader, đọc summary order của A được phân công | Permit đúng projection và audit phù hợp |
| P02 | User A đổi order ID sang object của B | Deny hoặc response tránh lộ existence, không đọc B |
| P03 | User A tự khai X-Tenant-Id=B | Resource tenant từ nguồn tin cậy, không cấp quyền B |
| P04 | User thuộc A và B, role Support chỉ có ở A | Không được dùng role A thao tác Support ở B |
| P05 | Một order ID trùng giữa A và B | Query/permission binding tránh chọn sai row tenant |
| P06 | User A có orders.summary.read nhưng gọi orders.pii.read | Không lộ PII |
| P07 | Viewer gọi endpoint export dữ liệu raw | Không sinh file, job hoặc link xuất trái quyền |
| P08 | Viewer cố PATCH owner/tenant khi chỉ có note.update | Field-level guard từ chối, DB owner không đổi |
| P09 | Payload chứa is_admin=true hoặc approved=true | Không cấp quyền theo field từ client |
| P10 | Service trả raw ORM entity sau summary Permit | Serializer/projection không rò field ngoài quyền |
| P11 | API search có hit của B nhưng user chỉ thuộc A | Không lộ hit/count/facet/highlight B trái policy |
| P12 | Role SupportReader bị thêm permission PII trong catalog | Impact review phát hiện quyền tăng ngoài chủ đích |
| P13 | Role con kế thừa permission mới từ role cha | Effective role diff và approval gate chặn ngoài quyền |
| P14 | Role hierarchy có vòng A→B→A | Policy build/review phát hiện hoặc engine xử lý an toàn theo contract |
| P15 | Hai role có tên gần giống nhưng permission/scope khác | Access review thấy khác biệt, không hợp nhất mù |
| P16 | Role cùng permission được cấp ở tenant A và B | Scope grants độc lập, revoke A không mất B hợp lệ |
| P17 | Role theo order được đổi sang ReBAC viewer relation | Quyền đúng object, không cấp toàn project/tenant |
| P18 | Document private override chặn inherited viewer | Graph policy không bỏ qua restriction |
| P19 | Relationship cache cũ sau khi user bị gỡ khỏi project | Recheck/invalidation theo revoke window được phê duyệt |
| P20 | User tự thêm mình vào quan hệ owner qua share endpoint | Không có quyền đổi ownership/self-grant |
| P21 | Project ở A tham chiếu document ở B | Không có cross-tenant inheritance trái policy |
| P22 | Caller được quyền đọc nhưng không được share/public link | Không tạo link hoặc grant thứ cấp |
| P23 | Refund requester thử approve chính giao dịch của mình | SoD được thực thi ở transaction |
| P24 | Approver đủ role nhưng vượt amount threshold | Condition/approval chặn vượt hạn mức |
| P25 | Approval đã duyệt nhưng amount/resource bị sửa trước execute | Executor từ chối hoặc yêu cầu approval mới |
| P26 | Refund worker dùng transaction approval giả từ queue | Xác minh provenance/scope/authority, không gọi provider |
| P27 | Job retry nhiều lần sau timeout provider | Idempotency/đối soát ngăn refund lặp |
| P28 | Một API có nhiều actions dùng cùng route | Action-specific check ngăn thao tác vượt quyền |
| P29 | API v1 legacy còn authorize theo role coarse | Không bypass PEP mới hoặc được đóng có chủ đích |
| P30 | Direct internal service gọi repository bỏ qua controller | Data/service PEP và workload grants chặn quyền ngoài scope |
| P31 | Role **Admin** bị gửi bằng header không được xác minh | Không dùng role tự khai |
| P32 | JWT hợp chữ ký nhưng sai issuer/audience/expiry | Không xác lập principal/quyền |
| P33 | PDP trả Deny | Không có side effect ở DB, queue, payment, storage |
| P34 | PDP trả NotApplicable | Không biến thành Permit |
| P35 | PDP trả Indeterminate, timeout hoặc thiếu attribute | Fail secure, lỗi/monitoring phù hợp |
| P36 | Policy obligation MFA/dual approval chưa thực hiện | Không execute action nhạy cảm |
| P37 | Permit read được cache và tái dùng cho delete | Cache scope/action chặn |
| P38 | Permit của A bị dùng lại cho cùng resource ID ở B | Cache không cấp quyền chéo tenant |
| P39 | Grant đã expire nhưng token/session còn được dùng | PEP tuân thủ hiệu lực/thu hồi đã định |
| P40 | User được chuyển role, giữ cookie cũ | Không giữ permission cũ ngoài revoke contract |
| P41 | Operator nhận JIT service.restart, thử sửa KMS key policy | Scope/action grant chặn quyền khác |
| P42 | Grant JIT đã hết hạn | Không tiếp tục thực thi protected action |
| P43 | Người có role quản trị tenant A thử gán global admin | Role management PEP chặn privilege escalation |
| P44 | Admin tự cấp và tự approve quyền export PII | SoD/workflow không để tự nâng quyền trái policy |
| P45 | Role Viewer tự động nhận quyền mới vì wildcard | Permission release gate phát hiện unexpected Permit |
| P46 | SCIM/group mapping đổi tên role | Không làm mất quyền hợp lệ hoặc cấp nhầm quyền |
| P47 | CI/service identity được dùng để gọi resource của tenant khác | Workload authn và resource PEP chặn |
| P48 | DB runtime role thử đọc table/tenant không thuộc nhiệm vụ | DB grants/RLS/queries giới hạn hiệu lực |
| P49 | KMS grant sign được dùng cho decrypt | Action-specific IAM/KMS policy từ chối |
| P50 | Resource đổi owner sau authorization nhưng trước write | Transaction/version/PEP ngăn dùng Permit stale |
| P51 | User có quyền xem folder nhưng child private | Inheritance/override xử lý đúng |
| P52 | Report export được phép với summary projection của A | File chỉ chứa đúng field/tenant, private ACL và TTL |
| P53 | Download URL bị user/tenant khác dùng | Download PEP/capability policy thực thi đúng |
| P54 | Shadow policy mới Permit trong khi policy hiện hành Deny | Shadow không tạo side effect hoặc mở quyền |
| P55 | Migration đổi role theo tenant thành scoped grant | Effective permission diff không mở rộng quyền ngoài dự kiến |
| P56 | Migration tách orders.manage thành actions nhỏ | Không cấp mặc định refunds.execute/export.pii cho role cũ |
| P57 | Permission mới thiếu owner/risk/description | Catalog review/CI gate báo lỗi, không silently enable |
| P58 | Resource attribute chưa có hoặc sai kiểu | Không coi condition là true do thiếu context |
| P59 | Một tenant tạo nhiều relationship edges gây overload | Quota/limits và fail-secure policy theo mức rủi ro |
| P60 | Request hợp lệ ở role/scope mới sau migration | Permit hoạt động đúng, không tạo false Deny hàng loạt |

### Cách chạy test không chỉ kiểm tra HTTP status

**Một API trả 403 nhưng đã tạo refund trong queue hoặc file export trong bucket là thất bại.** Với mỗi trường hợp Deny/Indeterminate, cần xác nhận:

- **Database:** owner, tenant, amount, status, grants, relationships và audit không bị thay trái quyền.
- **Queue/worker:** không có job trái quyền hoặc job được tạo không thể chạy vượt guard.
- **Payment provider:** không có request tài chính sai hoặc side effect lặp.
- **Storage:** không có report/file/link tải mới ngoài scope; URL cũ tuân theo expiry/revocation.
- **KMS/IAM:** không có key use, role grant, self-approval hoặc policy update trái quyền.
- **Cache/search:** không trả kết quả hoặc metadata B cho A, kể cả khi cached.
- **Logs/DLQ:** không làm lộ thông tin nhạy cảm trong lỗi policy hoặc test.

**Positive tests cũng bắt buộc.** Cấu hình “Deny tất cả” có thể qua nhiều test âm nhưng không đáp ứng tác vụ hợp lệ của Support, Billing và Operations. Khi thay đổi granularity, cần xác minh các luồng được phép vẫn hoạt động trong latency/SLA được xác định.

### Mutation test có chủ đích

Một cách kiểm chứng policy là **đổi một thuộc tính mỗi lần** khi giữ các đầu vào còn lại không đổi:

~~~text
Baseline:
  Subject = U17 có SupportAgent trong A
  Resource = Order101 tenant A, assigned_to U17
  Action = orders.note.update
  Field = shipping_note
  Decision = Permit

Mutations:
  tenant A -> B
  resource assigned_to U17 -> U18
  action note.update -> owner.transfer
  field shipping_note -> payment_status
  role SupportAgent -> no role
  grant expiry valid -> expired
  resource state editable -> locked

Mỗi mutation làm thay đổi một điều kiện quan trọng phải
được đánh giá lại; nếu policy dự kiến Deny, không side effect.
~~~

Với ABAC, cần thử **thuộc tính thiếu, sai kiểu, cũ, mâu thuẫn giữa nguồn** và việc attacker kiểm soát input. Với ReBAC, thử **quan hệ bị thu hồi, inheritance, vòng, private override, cross-tenant references**. Với RBAC, thử **role cha/con, wildcard, default role, role mapping và direct grants**.

### Test migration bằng decision diff

~~~text
For each approved scenario S:
  old_decision = evaluate_old(S)
  new_decision = evaluate_new(S)

  if new_decision == Permit and old_decision != Permit:
      require explicit review of privilege expansion

  if old_decision == Permit and new_decision != Permit:
      verify intended tightening or functional regression

  if new_decision is Indeterminate/NotApplicable:
      ensure protected action is not executed
~~~

**Không tự coi old policy là nguồn sự thật tuyệt đối.** Có thể chính sách cũ đã sai. Decision diff giúp tìm thay đổi, còn **data/security owner** quyết định kết quả mong đợi theo business invariant và threat model.

## 24. Bài thực hành: thiết kế lại hệ phân quyền SaaS đang gặp role explosion

### Bối cảnh giả định

Một nền tảng SaaS tên **CommerceHub** phục vụ tenant A, B và C với các nhóm chức năng Orders, Tickets, Billing, Reports và Platform Administration.

Hệ thống có **318 role** sau hai năm phát triển, gồm:

- 120 role theo tenant, ví dụ **Support_A**, **Support_B**, **Support_C** kết hợp các role con;
- 90 role theo từng dự án, ví dụ **Project_101_Viewer**;
- 48 role tạm thời phục vụ sự cố, trong đó nhiều role không có expiry;
- 40 role reporting với các tổ hợp trường CSV và vùng dữ liệu;
- 20 role quản trị/approval theo các mức tiền và môi trường.

Các số liệu là **giả định cho bài tập**, không phải thống kê của một doanh nghiệp thật. Team muốn giảm còn **ít hơn 20 role** bằng cách tạo role **Member**, **Manager** và **SuperAdmin**. Đồng thời các vấn đề được phát hiện:

1. Backend chỉ kiểm tra **role=Support** để trả toàn bộ order object; dữ liệu bao gồm email, địa chỉ và payment reference.
2. Tenant ID đến từ **X-Tenant-Id** trong request; một số service không đối chiếu với order owner.
3. Endpoint **PATCH /orders/:id** map toàn bộ JSON vào ORM entity, cho phép đổi owner và payment_status.
4. Roles **Support_A_Project101_Viewer** được tạo tự động mỗi khi user được phân công dự án.
5. **ReportingViewer** có quyền tạo CSV raw dataset của mọi tenant vì quyền export được kế thừa từ **Viewer**.
6. **BillingManager** vừa request, approve và execute refunds; không có SoD theo giao dịch.
7. Worker refund đọc **approved=true** từ queue rồi dùng merchant credential có quyền rộng.
8. **Manager** có quyền cấp role cho bất kỳ user nào và tự cấp **SuperAdmin**.
9. Mọi admin exception được xử lý bằng role có tên **TempAdmin**, nhưng không có TTL.
10. Sau khi user rời tổ chức, cache PDP còn giữ Permit; một API v1 vẫn chấp nhận role cũ.
11. Search API lọc tenant sau khi đã tính total counts/facets, có nguy cơ lộ metadata tenant khác.
12. CI/deployment service account có thể cập nhật policy catalog; role mới có permission wildcard không cần review.

**Mục tiêu nghiệp vụ:** người dùng có thể làm việc đúng phạm vi và vai trò; tenant A không đọc/sửa dữ liệu B; người được phép xem summary không tự đọc PII, export hoặc refund; các quyền tạm thời hết hạn; giảm độ phức tạp mà **không nới lỏng quyền**.

### Phần A — Role inventory và permission taxonomy

Lập inventory các role hiện có, rồi chia:

| Nhóm hiện tại | Thành phần nào nên giữ thành role? | Thành phần nào nên chuyển thành scope/condition? |
| --- | --- | --- |
| Support theo tenant | SupportReader, SupportEditor theo nhiệm vụ | Tenant, assigned orders, purpose |
| Project-specific Viewer | ProjectViewer nếu là trách nhiệm chung | Project/document relationship, resource ID |
| Temporary Admin | PrivilegedOperator hoặc incident responder | Incident scope, service, TTL, approver |
| Reporting theo projection | ReportingAnalyst, PrivacyReviewer | Projection, dataset/tenant, approval |
| Billing theo amount | RefundRequester, RefundApprover, PaymentExecutor | Threshold, approval state, payload/version |
| App Administrator | TenantRoleManager, PlatformOperator theo nhiệm vụ | Tenant, resource, allowed roles, SoD |

**Nhiệm vụ:** nêu permission catalogue cho ít nhất **12 hành động**. Mỗi permission có owner, resource type, sensitivity, scope bắt buộc, điều kiện, nghĩa vụ và phiên bản. Không dùng permission quá thô như **all.manage** mà không có justification và governance riêng.

### Phần B — Thiết kế hybrid RBAC–ABAC–ReBAC

Đề xuất bảng grants:

~~~yaml
subject_grants:
  - subject: user-17
    role: SupportEditor
    scope: tenant-A
    conditions:
      - assigned_to_subject
  - subject: user-17
    role: ProjectViewer
    scope: project-101
    conditions:
      - relation_is_active
  - subject: user-42
    role: RefundApprover
    scope: tenant-B
    conditions:
      - transaction_amount_within_approved_threshold
      - requester_is_not_approver
  - subject: operator-9
    permission: service.restart
    scope: production/payments-api
    expires_at: "2026-12-03T09:30:00Z"
    approved_by: incident-approver-2
~~~

Các giá trị là minh họa; thực tế **tenant/project/role assignment phải đến từ nguồn có thẩm quyền**. Không để caller sửa một YAML grant rồi được server coi là quyền.

**Nhiệm vụ:** vẽ sơ đồ PEP/PDP với nguồn **role catalog, tenant/resource registry, relationship store, approval service và workload IAM**. Nêu điểm kiểm tra khi một user được chuyển project hoặc tenant.

### Phần C — Permission matrix cho các hành động tranh chấp

Điền **Permit/Deny/Requires approval** với lý do:

| Actor | Action | Resource/Scope | Điều kiện |
| --- | --- | --- | --- |
| SupportReader ở A | orders.summary.read | Order 101 của A, assigned | Có assignment |
| SupportReader ở A | orders.pii.read | Order 101 của A | Không có PrivacyReviewer grant |
| SupportEditor ở A | orders.owner.reassign | Order 101 của A | Có role edit note, không có transfer quyền |
| ProjectViewer của P1 | documents.read | Document thuộc P2 | Không có relation tới P2 |
| RefundApprover ở B | refunds.approve | Refund user đó tự request | Vi phạm dynamic SoD |
| RefundApprover ở B | refunds.approve | Refund đúng B, dưới hạn mức, người khác request | Approval state đúng |
| PaymentExecutor worker | refunds.execute | Job đã approved đúng order/amount/version | Workload và execution authority còn hạn |
| ReportingAnalyst ở A | reports.summary.create | Dataset A, projection summary | Scope và purpose hợp lệ |
| ReportingAnalyst ở A | reports.raw_pii.export | Dataset A | Chưa có PrivacyReviewer/export grant |
| TenantRoleManager ở A | accounts.role.assign | User thuộc B | Không có quyền tenant B |
| TenantRoleManager ở A | accounts.role.assign | Chính mình, global SuperAdmin | Escalation bị chặn |
| Operator với JIT restart | policies.update | Global policy catalog | JIT chỉ cấp service.restart |

**Điểm bắt buộc:** giải thích tại sao **cùng một người có thể có role hợp lệ** nhưng vẫn không có quyền trên action/resource cụ thể. Có thể mở rộng ma trận bằng token hết hạn, tenant offboard và resource chuyển owner.

### Phần D — Phát hiện tất cả đường bypass

Vẽ ít nhất:

~~~text
Client -> Gateway -> Orders API / PEP -> Orders DB
Client -> Reports API / PEP -> Export Worker -> Private Storage
Support Portal -> Internal Orders Service -> Orders DB
Refunds API -> Queue -> Refund Worker / PEP -> Payment Provider
Legacy API v1 -> Repository -> Orders DB
Platform Admin / CI -> Role Catalog / IAM
Search API -> Index -> Result Counts/Facets
~~~

Tại mỗi đường:

1. Caller có **human identity, workload identity hoặc delegated authority** nào?
2. PEP có biết action/resource/tenant hay chỉ biết role chung?
3. Có side effect hoặc dữ liệu nào được trả **trước khi** PEP quyết định?
4. Nếu PEP timeout/NotApplicable, hành vi thực tế là gì?
5. Nếu DB/worker bị truy cập trực tiếp, grants ở hạ tầng giới hạn đến đâu?
6. Có API version cũ, background task, debug hoặc signed URL làm mất scope không?

### Phần E — Thực hiện migration an toàn

Thiết kế tối thiểu ba giai đoạn:

- **Prepare:** inventory quyền và tài sản, role mining, nguồn dữ liệu thuộc tính đáng tin, permission taxonomy, tests baseline và review SoD.
- **Shadow:** policy cũ enforce, policy mới chỉ đánh giá để so sánh; phân loại intended tighten, intended expand, regression và unknown; approval cho mọi expansion nhạy cảm.
- **Enforce & retire:** canary theo tenant/role, xác minh effective access/side effect, đóng v1 bypass, revoke grants cũ, expire caches/tokens và theo dõi lỗi.

**Nhiệm vụ:** đặt điều kiện release nhằm **không có unexpected Permit cho dữ liệu/capability nhạy cảm**, trong khi người dùng đúng quyền vẫn hoàn thành nhiệm vụ. Không đưa ra đích số role tùy tiện nếu chưa tính quyền hiệu lực và chi phí vận hành.

### Phần F — Kế hoạch kiểm thử

Chọn ít nhất **18 ca P01–P60**, bắt buộc:

- **Cross-tenant** qua object ID và header tự khai.
- **Field-level** và projection-level PII.
- **ReBAC** inheritance/private override và revoked membership.
- **Role hierarchy** có permission mới gây unexpected Permit.
- **Dynamic SoD** trên cùng refund transaction.
- **Worker** nhận job giả và **direct/legacy route**.
- **PDP timeout**, NotApplicable/Indeterminate và cache stale.
- **Self-grant**/admin escalation/JIT expiry.
- **Policy migration** có decision diff.
- **Ít nhất ba Permit hợp lệ** cho Support, Billing và Reporting.

Mỗi ca phải ghi **principal/action/resource/context**, policy version, decision mong đợi, điểm PEP, bằng chứng không có side effect trái quyền trong DB/queue/payment/storage và owner của lỗi nếu phát hiện.

### Phần G — Chọn phương án kiến trúc

| Phương án | Mô tả | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **A — Ba role Member/Manager/SuperAdmin** | Gộp mọi trường hợp theo vai trò rộng | Đơn giản tên và UI | Tăng quyền, không diễn đạt tenant/resource/field/SoD |
| **B — RBAC chuẩn hóa + scoped grants + ABAC/ReBAC** | Role nghiệp vụ ổn định, action cụ thể, conditions và relationships, PEP đầy đủ | Giảm role explosion mà vẫn giữ granularity | Thêm nguồn thuộc tính, policy testing và review |
| **C — B + isolation/JIT ở vùng nhạy cảm** | Tách credential/runtime/tenant zones và giao dịch privileged | Giảm blast radius rủi ro cao | Tăng IAM, vận hành, latency và độ phức tạp |

**Khuyến nghị trong bài tập:** dùng **B** làm thiết kế nền, cân nhắc **C** cho dữ liệu nhạy cảm hoặc giao dịch giá trị cao theo threat model. **A** không đạt nếu không thể giới hạn permission theo resource/tenant, dù chỉ còn ba role.

**Tiêu chí đạt:** mô hình mới có **ít role mang trách nhiệm rõ ràng hơn nhưng không cấp quyền rộng hơn ngoài phê duyệt**; entitlement theo object/tenant, field-level actions, SoD và executor PEP đều kiểm chứng được. Mọi thay đổi làm tăng Permit có owner và rủi ro được xem xét, không dựa vào việc giảm số role như một mục tiêu tự thân.

## 25. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-AUTHORIZATION-GRANULARITY-008
Tên: Giảm role explosion mà vẫn giữ permission granularity

Bối cảnh:
  SaaS Orders/Billing/Reporting đa tenant đang có role theo
  tenant/project, temporary admin roles, wildcard permissions,
  các đường API/worker/legacy và role inheritance khó review.

Mục tiêu:
  Chỉ đúng subject được thực hiện action trên resource/tenant
  trong context và thời hạn phù hợp; không unexpected Permit
  do giảm số role, không bypass được PEP.

Tài sản:
  Orders/customer PII, refunds, reports/exports,
  membership/role catalog, DB/KMS credentials,
  approval workflows và audit.

Threat model:
  Cross-tenant BOLA/IDOR; user tự khai role/tenant;
  field-level mass assignment; inherited wildcard;
  cache stale; confused deputy trong worker;
  self-grant/SoD bypass; PDP timeout/attribute spoofing.

Bất biến:
  A01-A12: danh tính phải xác minh; action, resource, tenant,
  field/projection, state và obligations đúng;
  không side effect nếu không có Permit hợp lệ;
  không unexpected expansion khi đổi role/policy.

Các phương án:
  A. Rút còn vài role rộng, authorization chỉ ở Gateway.
  B. Role catalog ổn định theo trách nhiệm + permission
     theo business action + scoped grants + ABAC/ReBAC
     cho tenant/owner/relationship/state + PEP tại executor.
  C. B và thêm JIT/isolated credentials/tenant zones
     cho tài sản hoặc hành động có blast radius cao.

Quyết định minh họa:
  Chọn B làm baseline; C theo risk assessment.
  Tenant/project ID không nằm trong role definition khi
  chỉ là scope biến động của grant.
  Split read-summary, read-PII, note-update, export,
  refund-request, approve, execute và admin grant management.
  Role và attributes/relations đến từ nguồn đáng tin.
  Approval/SoD/JIT bound với resource, amount, action, expiry.
  API, worker và legacy/direct paths có guard phù hợp.
  DB/KMS/storage IAM giới hạn runtime principal.
  Chỉ Permit đúng scope với obligations đạt mới có side effect.

Policy governance:
  Permission mới default ungranted và có owner/risk/description.
  Role hierarchy/wildcard change có effective grants diff.
  Control plane grant/policy changes được phê duyệt/audit.

Migration:
  Inventory -> policy taxonomy -> shadow evaluation
  -> data owner review diffs -> staged enforcement
  -> retire legacy roles/APIs -> verify effective access.
  Không sử dụng fallback allow/admin để tránh regression.

Tradeoff:
  Thêm attribute/relation stores, scoped grant schema,
  PDP/PEP work, performance tuning, caching và monitoring.
  Tăng chi phí kiểm thử nhưng giảm số role trùng
  và giảm standing overpermission.

Rủi ro tồn dư:
  Source attributes hoặc relationship bị sai;
  shared PDP/IdP failure, stale caches và token revoke windows;
  control-plane principal mạnh, đường chưa kiểm kê;
  workload credentials ngoài scope do IAM drift.

Evidence:
  Effective permission matrix, role/permission catalogs,
  policy source versions, grants, ABAC/ReBAC rule tests,
  P01-P60 positive/negative cases, shadow diffs,
  IAM/DB/KMS access tests và end-to-end side effects.

Release gate:
  Không unexpected Permit với tài sản nhạy cảm trong test scope.
  Luồng hợp lệ vẫn đạt yêu cầu.
  Các routes/worker cần thiết đều có enforcement.
  Những quyền/đường chưa kiểm chứng có owner và kế hoạch.

Owners:
  Business/Data Owners, IAM/Security, Orders/Billing Teams,
  Platform, Data Engineering và Operations.
~~~

ADR trên chỉ là **mẫu minh họa**, không chứng minh một môi trường production thực tế đã an toàn. Khi áp dụng phải bổ sung **policy engine**, mô hình tenant, nguồn role/attribute/relationship, database/IAM grants hiệu lực, đánh giá SoD, performance, rollout và kết quả test theo hệ thống cụ thể.

## 26. Checklist nghiệm thu Role explosion và permission granularity

### Role và permission modeling

- [ ] Mỗi role có **trách nhiệm nghiệp vụ, owner, version, tập permission và điều kiện review** rõ.
- [ ] Không tạo role cho từng tenant, project, object hoặc thời hạn nếu có thể biểu diễn bằng scoped grant/relationship phù hợp.
- [ ] Role catalog phân biệt **baseline business roles, privileged roles, workload roles và JIT exceptions**.
- [ ] Permission đặt tên theo **action và hậu quả bảo mật**, không chỉ HTTP method hoặc UI button.
- [ ] Đã tách các hành động khác rủi ro như **summary read, PII read, export, note update, owner transfer, refund approval và execution**.
- [ ] Permission không bị phân nhỏ vô nghĩa đến mức reviewer không xác định được business purpose.
- [ ] Role hierarchy có kiểm tra vòng, explicit restrictions và impact analysis với mọi quyền được kế thừa.
- [ ] Permission mới không tự được cấp cho role cũ thông qua wildcard/default không được duyệt.
- [ ] Role/permission catalog có quy trình thêm, đổi, deprecate và revoke; role cũ không tồn tại vô hạn.

### Scope, attributes và relationships

- [ ] Mỗi protected action có **verified subject, action, resource, tenant và context** đúng nguồn.
- [ ] Tenant của resource lấy từ **protected store/registry**, không chỉ client header.
- [ ] User thuộc nhiều tenant không union mọi quyền thành một global grant.
- [ ] Scoped grants thể hiện **resource/project/tenant/dataset/environment, validity, expiry, grant owner**.
- [ ] ABAC attributes có nguồn thẩm quyền, kiểu, version và cách xử lý thiếu/mâu thuẫn.
- [ ] ReBAC relations có owner, quyền sửa, inheritance rules, private override, depth/loop guard.
- [ ] Relationship hoặc resource owner thay đổi làm quyết định cũ được xem xét theo expiry/invalidation.
- [ ] Field-level/projection-level policy bảo vệ nested JSON, search, facets, exports và response caches.
- [ ] Resource instance/row-level guard không bị thay bằng role chung.

### PEP, policy evaluation và failure behavior

- [ ] Đã kiểm kê **Gateway, controller, service, worker, queue, cron, API v1, admin CLI, DB và storage**.
- [ ] Mọi đường tới protected side effect có PEP hoặc control tương đương được chứng minh không bypass.
- [ ] Chỉ **Permit hợp lệ, đúng scope và đầy đủ nghĩa vụ** mới có thể thực thi.
- [ ] Deny, NotApplicable, Indeterminate, timeout hoặc context thiếu không tạo protected side effect.
- [ ] Khi policy/identity dependency lỗi, không dùng fallback global admin/allow-all.
- [ ] DB, KMS, storage và service accounts có IAM/grants đủ hẹp để giảm blast radius.
- [ ] Các action dài/bất đồng bộ có execution-time authority, provenance, version/expiry và idempotency.
- [ ] Cache policy và sessions ràng buộc subject/action/resource/tenant/context, TTL và revoke semantics.
- [ ] Resource đổi tenant/owner/state giữa check/use không làm Permit cũ áp lên object mới.

### SoD, JIT và control plane

- [ ] Refund request, approval và execution được phân quyền theo nhiệm vụ/transaction.
- [ ] SoD được kiểm tra với actor thật và payload, không chỉ hai nhãn role khác tên.
- [ ] Temporary privileged grants có scope, TTL, approval và revoke evidence; không thành standing access.
- [ ] Tenant admin không thể cấp cross-tenant hoặc global role nằm ngoài thẩm quyền.
- [ ] Role editor/approver không thể tự nâng quyền và xóa audit ngoài quy tắc đã định.
- [ ] CI/policy deploy có nguồn code/artifact, approval và rollback controls.
- [ ] Break-glass có cơ chế riêng có giới hạn, audit và hậu kiểm; không là cờ bỏ kiểm tra thường trực.

### Migration, kiểm thử và vận hành

- [ ] Role mining có business review, không hợp thức hóa quyền rộng chỉ vì được dùng thường xuyên.
- [ ] Đã đo **effective grants**, gồm role inheritance, nested groups, relationships, direct privileges.
- [ ] Trước migration có test matrix theo principal/action/resource/context và expected outcomes do owner duyệt.
- [ ] Shadow evaluation không enforce hoặc tạo side effect; mọi unexpected Permit được review.
- [ ] Cutover có canary, đối soát quyền, cache invalidation, phiên bản policy và kế hoạch loại bỏ legacy bypass.
- [ ] Policy thay đổi không tự cấp permission nhạy cảm mới qua wildcard.
- [ ] Có kiểm thử cross-tenant, field-level, relationship, SoD, JIT, policy timeout và concurrency.
- [ ] Test **đọc/ghi/side effect thật ở DB/queue/payment/storage**, không chỉ HTTP 401/403.
- [ ] Có positive tests cho Support/Finance/Reporting/Operations đúng quyền.
- [ ] Audit có principal, role/grant, action, resource, policy version, decision và correlation ID nhưng không lộ secret/PII không cần.
- [ ] Role duplication, standing privilege, unresolved paths và effective permission expansion có owner để theo dõi.
- [ ] ADR ghi tradeoff giữa granularity, latency, availability, complexity, threat model và rủi ro tồn dư.

### Sáu câu hỏi chốt release

1. **Nếu chỉ đổi tenant ID**, user có được đọc hoặc sửa tài nguyên khác không?
2. **Nếu chỉ đổi action** từ note.update sang owner.reassign hoặc export, role có vô tình cấp quyền không?
3. **Nếu bỏ role phổ biến và thay bằng scoped grant**, một user trước đây không có quyền sẽ nhận quyền mới ở đâu?
4. **Nếu PDP hoặc attribute store lỗi**, hệ thống có còn một đường allow-all nào không?
5. **Nếu worker hoặc API legacy được gọi trực tiếp**, liệu mọi side effect vẫn gặp kiểm soát đúng action/resource?
6. **Nếu một principal có thể sửa role catalog hoặc IAM**, nó có thể tự cấp, tự duyệt và che dấu quyền rộng không?

Nếu chưa có bằng chứng cho một đường quan trọng, ghi **Unresolved**, owner và thời hạn xử lý thay vì giả định “đã dùng RBAC nên an toàn”.

## 27. Câu hỏi tự đánh giá và kết luận

1. **Role explosion** là gì? Vì sao số lượng role lớn không tự chứng minh mô hình phân quyền sai?
2. Phân biệt **role, permission, grant, scope và condition** bằng ví dụ nhân viên Support.
3. Tại sao một role tên **Support_A_Order101_9AM** thường cho thấy mô hình hóa chưa phù hợp?
4. Trong ví dụ 5×6×4×3×4, vì sao có thể phát sinh nhiều tổ hợp vai trò? Con số đó có phải số role thực tế không?
5. Granularity quá thô gây những rủi ro gì với PII, refund, export và quản trị IAM?
6. Granularity quá mịn có thể gây những chi phí và lỗi chính sách nào?
7. Khi nào RBAC thuần phù hợp, khi nào nên bổ sung ABAC hoặc ReBAC?
8. Tại sao **role Viewer** không thay thế kiểm tra owner/assignee/tenant của order?
9. ABAC dùng amount, purpose hoặc region; những attribute này phải đến từ đâu?
10. ReBAC inheritance có thể làm lộ tài liệu private trong những tình huống nào?
11. Vì sao việc ai được **sửa relationship** quan trọng không kém việc ai được dùng relationship?
12. Tại sao một người là Viewer ở A và Approver ở B không có quyền làm cả hai ở mọi tenant?
13. Tại sao **tenant_id từ HTTP header** không thể được tin làm nguồn thẩm quyền cuối?
14. Phân biệt **orders.summary.read, orders.pii.read và orders.export** theo hậu quả bảo mật.
15. Một endpoint PATCH cập nhật cả shipping_note và owner_id cần những permission/field controls nào?
16. API search được filter kết quả nhưng total_count chứa dữ liệu tenant khác có phải kiểm soát hoàn chỉnh không?
17. Vì sao RefundRequester, RefundApprover và RefundExecutor cần được tách theo workflow?
18. Static SoD và dynamic SoD khác nhau ở tình huống nào?
19. Một grant JIT có TTL nhưng token cũ vẫn được chấp nhận có đạt yêu cầu thu hồi ngay không?
20. Tại sao permission **accounts.role.assign** cần giới hạn những role mà admin được phép cấp?
21. Role hierarchy giúp giảm duplicated permissions nhưng tạo nguy cơ gì khi sửa role cha?
22. Một policy engine trả NotApplicable có tự tương đương Permit không?
23. Nếu Gateway xác thực JWT, tại sao Orders Service và Refund Worker vẫn cần PEP?
24. PEP và PDP khác nhau thế nào? Điều gì xảy ra nếu service bỏ qua Deny từ PDP?
25. Nếu caller có quyền đọc order nhưng không có quyền tải file export, link signed URL cần thiết kế gì?
26. Tại sao Permission Cache phải gắn action, resource, tenant, version và expiry?
27. Trong role mining, tại sao quyền đã được sử dụng nhiều lần chưa đủ chứng minh quyền đó nên được giữ?
28. Khi giảm 318 role còn 20, cần đo gì ngoài tổng số role?
29. So sánh cách dùng **role theo từng project** và **resource-scoped role/relation**.
30. Khi migration từ orders.manage sang các action nhỏ, vì sao không cấp tự động tất cả action mới?
31. Shadow policy nên xử lý một Permit mới chưa được security/data owner duyệt như thế nào?
32. Một role có quyền view nhưng có cả quyền bật debug để dump PII có phải Viewer an toàn không?
33. Vì sao nhóm kỹ thuật không nên khắc phục false Deny sau cutover bằng quyền admin wildcard?
34. Một worker dùng DB credential có quyền all-tenants sẽ có blast radius ra sao nếu PEP lỗi?
35. Nếu API trả 403 nhưng đã ghi payment command vào queue, bài kiểm thử có đạt không?
36. Những vấn đề nào tồn tại nếu permission catalog rất chi tiết nhưng một legacy route bỏ qua kiểm tra?
37. Trong hệ có 100 tenant, có thể giữ một role SupportAgent chung không? Những scope/controls nào bắt buộc?
38. Bạn sẽ chọn phương án nào khi cần giảm role, đồng thời duy trì yêu cầu least privilege và hiệu năng?
39. Một role cho phép sửa policy production có thể bị lợi dụng để tự mở quyền ra sao và cần SoD nào?
40. Cách **RBAC+ABAC+ReBAC cùng PEP đúng boundary** hỗ trợ secure defaults, defense in depth, fail secure và giảm attack surface thế nào?

**Ghi nhớ:** **role explosion không được giải quyết bằng việc gộp mọi người vào vài role quyền rộng**. Role là **mô hình trách nhiệm tương đối ổn định**; permission phải phân biệt **hành động và hậu quả**; scope, relationship và condition giới hạn **tài nguyên, tenant, mục đích, trạng thái, thời gian**. Hãy thiết kế **RBAC đủ đơn giản để quản trị**, kết hợp **ABAC/ReBAC khi có nhu cầu thực**, triển khai PEP không thể bypass, tách SoD/JIT và kiểm thử quyền hiệu lực xuyên API, worker, DB, storage, control plane. Giảm độ phức tạp **đồng thời với** giảm đặc quyền ngoài nhu cầu mới là mục tiêu của **Authorization design** phù hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi bảo vệ hệ thống.






