# ABAC theo label

Trong chương **Access control** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **ABAC theo label** (*Attribute-Based Access Control dựa trên nhãn phân loại*) là cách thiết kế **quyết định truy cập bằng các thuộc tính đã xác minh** của chủ thể, dữ liệu, hành động và ngữ cảnh, trong đó **classification label** của dữ liệu là một tín hiệu quan trọng nhưng **không phải toàn bộ quyết định**.

Một bảng đơn hàng có thể chứa trạng thái vận chuyển mang nhãn Internal, số điện thoại và địa chỉ mang nhãn Confidential, cùng credential thanh toán thuộc Restricted theo chính sách giả định. Nhân viên hỗ trợ cần xem đơn được phân công và một phần số điện thoại; nhân viên giao vận cần địa chỉ bản rõ của đúng vận đơn active; analyst chỉ cần số lượng đơn theo khu vực. Nếu chỉ kiểm tra “người dùng có clearance Confidential” rồi trả toàn bộ bảng, hệ thống sẽ bỏ qua **need-to-know, purpose limitation, tenant/record scope, field minimization và quyền theo hành động**. Ngược lại, nếu dùng label để chặn tuyệt đối mọi trường Confidential, hệ thống có thể không phục vụ được nhiệm vụ nghiệp vụ hợp lệ.

ABAC theo label biến metadata phân loại thành **điều kiện truy cập có thể thực thi**. Nó giúp liên kết kiểm kê tài sản, nhãn nhạy cảm, C/I/A, obligation tags với RBAC/ReBAC, record ownership, mục đích xử lý, masking, xuất dữ liệu, audit, retention và xóa bản sao. Bài học này sử dụng nhãn và quy tắc minh họa; tổ chức phải phê duyệt taxonomy, quyền và nghĩa vụ phù hợp bối cảnh thực.

> **Nguyên tắc:** **Label cho biết dữ liệu cần được bảo vệ ra sao; ABAC quyết định ai được thực hiện hành động nào trên dữ liệu nào, trong mục đích và ngữ cảnh nào**. Không suy “cùng mạng nội bộ”, “role cao”, “clearance đủ” hoặc “nhãn thấp” thành quyền truy cập mọi bản ghi/trường.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ABAC, label-based authorization và sự khác biệt với RBAC, ReBAC, DAC, MAC.
2. Xây mô hình **subject × resource × action × environment × purpose × recipient** có kiểm tra nhãn.
3. Phân biệt **classification**, **clearance**, **need-to-know**, **compartment**, **ownership**, **tenant scope** và **field permission**.
4. Áp điều kiện C/I/A và obligation tags mà không đánh đồng nhãn với căn cứ pháp lý hoặc quyền.
5. Thiết kế **PDP**, **PEP**, **PIP**, policy registry, decision/obligation và enforcement boundary.
6. Định nghĩa cách combine nhiều policy, default deny, xử lý **Unknown**, **NotApplicable**, **Indeterminate** và versioning.
7. Thực thi row-level và field-level access, masking, projection, filter/search/export quyền riêng.
8. Kết hợp thuộc tính người dùng, quan hệ công việc và nhãn của từng trường trong REST, SQL, event, BI, AI/RAG.
9. Thiết kế Java/Spring Boot, YAML policy-as-code, Rego-like pseudocode và security tests minh họa.
10. Xử lý data label inheritance, classification drift, hạ nhãn được duyệt, caching và thu hồi quyền.
11. Ngăn bypass qua client-controlled claims, mass assignment, logging, serialization, index, export và sao chép downstream.
12. Đo hiệu quả authorization, xử lý sự cố và đánh giá quyền xuyên vòng đời dữ liệu.

## 2. ABAC là gì?

**Attribute-Based Access Control** là mô hình trong đó quyền được quyết định bằng cách đánh giá các **thuộc tính** theo policy thay vì chỉ ánh xạ role → permission.

Các nhóm thuộc tính:

| Nhóm | Ví dụ | Nguồn tin cậy nên có |
|---|---|---|
| **Subject** | user ID, role, team, assurance level, clearance | Identity provider và hệ thống IAM |
| **Resource** | asset ID, label, field tags, tenant, owner, trạng thái | Catalog, database và policy metadata |
| **Action** | READ, UPDATE, FILTER, SEARCH, EXPORT, SHARE, UNMASK | Endpoint/operation được backend xác định |
| **Environment** | thời gian, thiết bị, network posture, workload | Runtime, session, trusted policy signals |
| **Relationship** | được giao ticket, là owner của record, thuộc merchant | Business assignment/relationship store |
| **Purpose** | xử lý ticket, giao vận, đối soát, điều tra | Workflow được phê duyệt, không chỉ client tự khai |
| **Recipient** | browser, nội bộ, đối tác, provider/model, file export | Sharing context và identity của bên nhận |
| **Obligation** | hạn chế chia sẻ, retention, masking hoặc audit | Policy/contract review có thẩm quyền |

ABAC có thể đưa ra một quyết định như:

~~~text
ALLOW READ status
IF actor.role == SUPPORT
AND actor.hasActiveTicketFor(order)
AND order.tenant == actor.verifiedTenant
AND purpose == HANDLE_ASSIGNED_TICKET
AND field.label <= actor.approvedClearance
AND channel == MANAGED_SUPPORT_PORTAL
~~~

Trong thực tế, toán tử so sánh label chỉ hợp lệ khi taxonomy đã định nghĩa **thứ tự**, compartments và ngoại lệ rõ ràng. Đây là luật diễn giải, không phải policy đã triển khai.

### 2.1. Vì sao nói “ABAC theo label”?

Label của resource hoặc field trở thành một thuộc tính quyết định: ví dụ phải kiểm tra Confidential trước khi trả bản rõ. Tuy nhiên, ABAC không chỉ đánh giá label. Một người clearance cao nhưng **không được giao đơn** không có quyền xem đơn đó.

### 2.2. Label không thay nhận diện tài sản

Hai bảng có cùng nhãn vẫn có owner, mục đích và nghĩa vụ khác nhau. Không thể viết một luật “CONFIDENTIAL → SUPPORT có READ mọi nơi” mà bỏ qua record-level ownership hoặc legal boundaries.

## 3. ABAC, RBAC, ReBAC, DAC và MAC

| Mô hình | Đơn vị quyết định nổi bật | Ưu điểm | Giới hạn nếu dùng riêng |
|---|---|---|---|
| **RBAC** | Role và quyền được gán | Đơn giản, dễ audit quyền chức năng | Role explosion, ít biểu diễn scope động |
| **ABAC** | Thuộc tính và policy | Linh hoạt theo nhãn, mục đích, môi trường | Khó quản lý nếu thuộc tính không đáng tin |
| **ReBAC** | Quan hệ actor–resource | Hợp với assignment, ownership, delegation | Cần graph/relationship chính xác |
| **DAC** | Quyền do chủ tài nguyên trao | Hữu ích chia sẻ file và collaboration | Có thể mở quá rộng nếu không có policy bao ngoài |
| **MAC** | Chính sách nhãn/clearance bắt buộc | Hợp với hệ thống có lattice/compartments | Không tự giải quyết toàn bộ nghiệp vụ, sharing và privacy |

ABAC theo label có thể kết hợp các mô hình: RBAC cung cấp role nền, ReBAC xác định assignment, label thể hiện độ nhạy cảm, policy xét purpose và action.

### 3.1. RBAC có vai trò trong ABAC

Không cần bỏ RBAC. Một role như DELIVERY_OPERATOR có thể là subject attribute trong một chính sách ABAC. Nhưng role hợp lệ **không thay** điều kiện “đúng vận đơn đang được giao”.

### 3.2. Phân biệt ABAC label rule và MAC

Một chính sách bắt buộc theo cấp phân loại có thể giống MAC, đặc biệt khi dùng clearance và compartment. Tuy nhiên, khi kết hợp thêm role, purpose, tenant, contract và workflow thành quyết định, ta đang dùng **policy ABAC đa thuộc tính**. Không áp mặc định các quy tắc đọc/ghi cổ điển của MAC nếu hệ thống chưa thiết kế chúng.

## 4. Classification label, clearance và access permission

Ba thuật ngữ cần tách:

1. **Classification label:** mức độ cần bảo vệ của data asset hoặc field.
2. **Clearance/authorization attribute:** năng lực hoặc điều kiện được cấp cho principal.
3. **Effective permission:** quyết định cho **hành động + resource + ngữ cảnh hiện tại**.

Ví dụ:

~~~text
Asset: orders.recipient_phone
Label: CONFIDENTIAL

User: support-agent-42
Approved clearance: CONFIDENTIAL
Role: CUSTOMER_SUPPORT
Assigned ticket for order: No

Result for READ order 2048: DENY
Reason: missing active business relationship
~~~

Clearance đủ là **điều kiện có thể cần** nhưng không đủ. Người có quyền xem asset A không được tự suy quyền xem mọi asset khác cùng nhãn.

### 4.1. Không coi title hoặc chức vụ là clearance

Tên chức vụ “Director”, “Admin” hay “Senior Engineer” không mặc nhiên cấp clearance. Clearance là thuộc tính được xác minh và phê duyệt, có scope, hiệu lực và quy tắc thu hồi.

### 4.2. Không đồng nhất nhãn Public với quyền sửa

Một thông báo Public có thể đọc rộng, nhưng không vì thế mọi người được UPDATE hoặc DELETE. Thuộc tính **Integrity** và action-specific permissions vẫn phải được kiểm soát.

### 4.3. Role cao không tự được thấy dữ liệu riêng tư

Một quản trị viên hạ tầng có thể có quyền backup/restore kỹ thuật nhưng không có nhiệm vụ nghiệp vụ đọc toàn bộ contact hoặc risk notes. Đặc quyền kỹ thuật cao cần biện pháp bù, access review và quy trình break-glass khi phù hợp.

## 5. Taxonomy nhãn và cách so sánh

Một taxonomy minh họa:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

Chỉ nên dùng thứ tự này sau khi tổ chức phê duyệt rõ ý nghĩa. Trong hệ thống thật, các nhãn có thể **không tạo thành một đường thẳng**; ví dụ hai compartment khác nhau đều Restricted nhưng không thể trao đổi.

### 5.1. Thứ tự mức nhạy cảm là một chiều

| Level | Ý nghĩa định hướng | Cách sử dụng trong policy |
|---|---|---|
| Public | Thông tin đã duyệt công bố | Kiểm tra tính toàn vẹn và action |
| Internal | Không dành cho công khai | Cần principal phù hợp và purpose |
| Confidential | Tiết lộ gây ảnh hưởng đáng kể | Need-to-know, record/field scope, audit |
| Restricted | Hậu quả đặc biệt nghiêm trọng theo rubric | Phạm vi hẹp, approval/compartment/controls bổ sung |

Các tên và mô tả là ví dụ, không tự tương đương một chuẩn hoặc luật.

### 5.2. Compartment và need-to-know

Một tài sản có thể mang:

~~~yaml
classification:
  level: RESTRICTED
  compartments:
    - PAYMENTS
    - FRAUD_INVESTIGATION
~~~

Một principal clearance Restricted nhưng chỉ thuộc compartment HR không tự có quyền đọc hồ sơ payment fraud. Chính sách phải định nghĩa **các tập nhãn cần thiết, quan hệ bao hàm và ngoại lệ**, không chỉ phép so sánh level.

### 5.3. Tập nhãn không luôn có thứ tự toàn phần

Ví dụ data.geo_sensitive và data.hr_sensitive có thể yêu cầu các bộ quy tắc khác nhau. Có thể thiết kế **lattice** hoặc tập tags/compartments với phép kiểm tra riêng. Không bắt mọi nhãn vào một số thứ tự duy nhất nếu khiến một người có nhãn cao ở lĩnh vực A đọc được dữ liệu lĩnh vực B.

### 5.4. Label phải có nguồn và version

Một chuỗi “CONFIDENTIAL” do client tự gửi là dữ liệu không đáng tin. Nhãn cần được lấy từ catalog/record metadata/field rules được quản trị, có owner, version và review trigger.

## 6. C/I/A và obligation tags trong ABAC

Phân loại thường tập trung vào Confidentiality, nhưng data governance cần xét cả Integrity và Availability.

| Thành phần | Câu hỏi trong quyết định |
|---|---|
| **C** | Ai được nhìn thấy giá trị hoặc biết bản ghi tồn tại? |
| **I** | Ai được đổi giá trị, trạng thái, label hoặc policy? |
| **A** | Trong tình huống sự cố ai được vận hành/khôi phục dữ liệu? |
| **Obligation** | Có điều kiện xử lý/chia sẻ/giữ/xóa nào áp dụng? |

Một API cho đọc public report không đồng nghĩa cho mọi người sửa report vì I cao. Một bản sao Restricted có thể cần phục hồi theo A mà không cho operator truy cập nội dung thô qua giao diện thường.

### 6.1. Tag nghĩa vụ là đầu vào, không thay tư vấn pháp lý

Một field có thể có tag:

~~~yaml
field: recipient_phone
classification: CONFIDENTIAL
obligation_candidates:
  - personal_contact_data
  - purpose_limited_processing
~~~

Các tag này báo hiệu cần kiểm tra nghĩa vụ thực tế. Không suy tự động luật/nghị định/hợp đồng nào áp dụng chỉ từ tên field hoặc label.

### 6.2. Các điều kiện obligation có thể cần thực thi

Ví dụ dữ liệu chỉ được dùng cho mục đích giao hàng; ABAC có thể chặn purpose=MARKETING với asset này. Tuy nhiên, **ABAC không tự tạo cơ sở xử lý hợp lệ**, và một purpose được ghi trong request không chứng minh đã có điều kiện pháp lý/hợp đồng.

### 6.3. Không gộp retention vào clearance

Người dùng được phép READ hôm nay không có nghĩa dữ liệu được phép giữ vô hạn hoặc export sang môi trường khác. Retention và downstream sharing cần chính sách riêng.

## 7. Mô hình thuộc tính của subject

Các thuộc tính hữu ích:

- Immutable principal ID và kiểu principal (human/service/workload).
- Identity assurance, trạng thái account, nhóm/role đã phê duyệt.
- Tenant hoặc merchant membership.
- Clearance level và compartments trong phạm vi được giao.
- Assignment: ticket, case, account, project, delivery.
- Employment/contract status và expiry.
- Device/session trust posture nếu thực sự cần cho action.
- Delegation, break-glass scope và approval references.
- Mức quyền thực tế đối với EXPORT, UNMASK, SHARE, POLICY_CHANGE.

### 7.1. Nguồn thuộc tính phải đáng tin

Identity provider có thể cung cấp role và nhóm, nhưng quan hệ được giao đơn có thể cần tra từ business database. Không cho client đặt:

~~~json
{
  "role": "ADMIN",
  "clearance": "RESTRICTED",
  "tenantId": "any",
  "purpose": "SECURITY_INVESTIGATION"
}
~~~

rồi coi như sự thật. Các trường này nếu xuất hiện trong request chỉ là dữ liệu client khai và **phải kiểm chứng hoặc bỏ qua**.

### 7.2. Subject attribute hết hạn

Người giao vận có thể đổi ca, nhân viên chuyển nhóm, nhà thầu hết hợp đồng. Clearance/role/assignment có thể stale trong token hoặc cache; chính sách cần TTL, revocation, kiểm tra lại khi xử lý dữ liệu nhạy cảm.

### 7.3. Workload/service account

Service nội bộ cũng là subject. Nó cần workload identity, purpose, scopes và thời hạn; không dùng một service token có quyền SELECT toàn bộ để mọi microservice “tiện tích hợp”.

## 8. Thuộc tính của resource và field

ABAC theo label cần mô hình resource đủ chi tiết để tránh cấp quyền nhầm.

~~~yaml
asset_id: orders.delivery_contact
record_ref: ORD-2048
tenant_id: MERCHANT-07
source_label: CONFIDENTIAL
effective_label_version: "v5"
field_attributes:
  order_ref:
    label: INTERNAL
    categories: [business_reference]
  status:
    label: INTERNAL
    categories: [operational_status]
  recipient_phone:
    label: CONFIDENTIAL
    categories: [personal_contact]
  shipping_address:
    label: CONFIDENTIAL
    categories: [location_contact]
  payment_secret:
    label: RESTRICTED
    categories: [authentication_secret]
  customer_free_text:
    label: UNKNOWN_PENDING_REVIEW
    categories: [unstructured_text]
~~~

Mọi giá trị và nhãn trong ví dụ đều giả lập.

### 8.1. Nhãn cấp asset có thể không đủ

Một bảng có nhiều field mang nhãn khác nhau. Đặt toàn bảng Confidential rồi trả mọi field cho người có clearance Confidential có thể làm lộ field Restricted hoặc secrets. Chính sách cần **field-level labels** hoặc output profile bảo thủ.

### 8.2. Nhãn bản ghi có thể khác nhau

Một ticket có thể chứa tài liệu pháp lý hoặc ghi chú rất nhạy cảm trong một record, còn ticket khác chỉ có mã lỗi. Nếu phân loại động theo record/attachment, cần metadata, provenance và kiểm tra label trước phát hành.

### 8.3. Free text và dữ liệu phi cấu trúc

Một trường note có thể chứa số điện thoại, địa chỉ, token hoặc thông tin ngoài dự kiến. Không mặc định Internal vì field name=note. Khi classifier chưa chắc chắn, dùng Unknown/Review và không mở raw qua API chỉ dựa vào phát hiện không thấy pattern.

### 8.4. Nhãn của derived data

Một báo cáo tổng hợp có thể mang nhãn khác nguồn sau đánh giá khả năng suy ngược, quy mô, liên kết và người nhận. Nhưng **không tự hạ nhãn toàn bảng nguồn** vì report đã bị giảm dữ liệu.

## 9. Action là phần không thể bỏ khỏi policy

Các hành động có hậu quả khác nhau:

| Action | Thông tin/quyền bị ảnh hưởng |
|---|---|
| **READ/VIEW** | Lộ giá trị trong response |
| **UNMASK/DECRYPT** | Lộ bản rõ thay vì dạng đã giảm |
| **SEARCH/FILTER/SORT** | Có thể suy ra trường ẩn qua kết quả |
| **AGGREGATE/COUNT** | Lộ nhóm nhỏ hoặc qua truy vấn lặp |
| **CREATE/UPDATE/PATCH** | Làm sai Integrity hoặc overwrite field hạn chế |
| **DELETE** | Mất dữ liệu, ảnh hưởng nghĩa vụ/hold |
| **EXPORT/DOWNLOAD** | Tạo bản sao lớn, khó thu hồi |
| **SHARE/FORWARD** | Mở rộng người nhận và phạm vi |
| **CHANGE_LABEL** | Có thể hạ mức bảo vệ nếu thiếu thẩm quyền |
| **MANAGE_POLICY** | Mở quyền cho toàn hệ thống nếu bị lạm dụng |
| **RESTORE/REPLAY** | Hồi sinh dữ liệu đã xóa hoặc quyền cũ |

Quyền READ không tự kéo theo EXPORT; quyền UPDATE không tự kéo theo READ; người có clearance cao không được tự đổi label hay retention.

### 9.1. Các permission nên tách

~~~text
resource: orders.delivery_contact
action: READ_MASKED_PHONE
allowed: yes (active support ticket)

action: UNMASK_PHONE
allowed: no (separate workflow needed)

action: EXPORT_PHONE_LIST
allowed: no

action: UPDATE_PAYMENT_SECRET
allowed: no

action: CHANGE_CLASSIFICATION
allowed: no
~~~

### 9.2. Đừng coi quyền được áp một lần là bất biến

Một user có thể được READ khi ticket mở; sau khi ticket đóng, query tiếp theo phải bị từ chối. Bulk API và pagination phải tái kiểm tra scope, không dùng access token mở quyền vĩnh viễn.

## 10. Ngữ cảnh (environment), purpose và recipient

Quyết định ABAC có thể phụ thuộc vào:

- Purpose lấy từ workflow đã duyệt, không chỉ xâu do người dùng nhập.
- Kênh truy cập: managed portal, export, webhook, partner API, model adapter.
- Session assurance hoặc thiết bị khi chính sách yêu cầu.
- Trạng thái nghiệp vụ: ticket active, đơn đang giao, case chưa đóng.
- Thời gian hiệu lực của assignment/JIT permission.
- Bên nhận thực tế: internal team, contractor, provider.
- Điều kiện điều tra sự cố, quyền break-glass và review hậu kiểm.
- Mức giới hạn số lượng, rate và sensitivity của kết quả.

### 10.1. Purpose không phải query parameter để mở quyền

~~~text
GET /orders/ORD-2048?purpose=SECURITY_AUDIT
~~~

Nếu backend tin nguyên xâu này thì mọi user có thể tự khai mục đích đặc quyền. Purpose cần gắn với workflow/case/role đã xác minh và nguồn quyết định đáng tin.

### 10.2. Khác recipient có thể cần output khác

Một support portal và một partner delivery API có thể cùng xử lý một đơn nhưng nhận các trường khác nhau. Vì vậy cần đưa **recipient và channel** vào policy, không chỉ label + role.

### 10.3. Nghĩa vụ khi xử lý ngoài hệ thống nguồn

Một field được phép xem trong nội bộ chưa chắc được phép gửi sang SaaS/AI provider. Kiểm soát recipient, hợp đồng/purpose và vòng đời tại đích là điều kiện bổ sung.

## 11. Decision matrix: kết hợp clearance với nhu cầu nghiệp vụ

Mô hình một số profile giả định:

| Resource/field | Support có ticket active | Delivery operator đúng vận đơn | Finance đối soát | Analyst |
|---|---|---|---|---|
| order_ref – Internal | EMIT trong scope | EMIT trong scope | EMIT khi cần | ID/aggregate theo mục đích |
| status – Internal | EMIT | EMIT | EMIT | AGGREGATE |
| recipient_name – Confidential | MASK/OMIT theo nhiệm vụ | EMIT khi cần | OMIT | OMIT |
| recipient_phone – Confidential | MASK_LAST_4 | EMIT đúng đơn đang giao | OMIT | OMIT |
| shipping_address – Confidential | OMIT mặc định | EMIT khi cần | OMIT | Vùng tổng hợp |
| order_total – Confidential theo rubric | Theo tác vụ đã duyệt | OMIT mặc định | EMIT theo scope | AGGREGATE |
| payment_secret – Restricted | DENY | DENY | DENY qua API thường | DENY |
| internal_risk_note – Confidential/Restricted | DENY mặc định | DENY | Theo nhiệm vụ chuyên trách | DENY |
| customer_free_text – Unknown | HOLD/REVIEW | Chỉ chiết xuất phần được duyệt | OMIT | OMIT |

### 11.1. Ma trận chưa phải policy hoàn chỉnh

Một ô “EMIT” chỉ có hiệu lực nếu **record authorization, tenant, purpose, thời hạn, action và channel** đều hợp lệ. Không dùng ma trận role-field như giấy phép truy cập tất cả bản ghi.

### 11.2. Quyết định nhãn không tự nói cần raw value

Support có thể có clearance Confidential nhưng chỉ cần MASK_LAST_4. **Least information** yêu cầu trả ít chi tiết hơn khi nhiệm vụ không cần bản rõ.

### 11.3. Sai tenant không trả bản masked

Nếu người dùng không được xem đơn, không được trả object có recipient_phone="******4567" rồi coi là an toàn. Nó vẫn có thể tiết lộ sự tồn tại hoặc mối quan hệ của record. Sai scope cần **DENY record**.

## 12. Công thức quyết định ABAC theo label

Một mô hình khái niệm:

~~~text
PERMIT(actor, action, resource, purpose, recipient, context)
  =
  authenticated(actor)
  AND permitted_role_or_capability(actor, action)
  AND approved_purpose(actor, purpose)
  AND owns_or_is_assigned(actor, resource)
  AND tenant_scope_matches(actor, resource)
  AND classification_rule_satisfied(actor, resource.labels)
  AND compartments_satisfied(actor, resource.tags)
  AND allowed_recipient_and_channel(recipient, context)
  AND obligations_satisfied(resource, purpose, action)
  AND relevant_approvals_valid(action, resource)
  AND no_explicit_deny

OUTPUT =
  authorized record scope
  + authorized field projection
  + permitted transformations
  + enforcement obligations
~~~

Các điều kiện không nhất thiết là một phép AND duy nhất trong mọi chính sách: có thể có các đường cho support, delivery, investigations. Nhưng **không được dùng một đường PERMIT quá rộng để bỏ qua explicit deny hoặc điều kiện bảo vệ bắt buộc**.

### 12.1. Decision và advice/obligation

Kết quả có thể gồm:

~~~json
{
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "resource_ref": "orders.delivery_contact",
  "action": "READ",
  "approved_view_profile": "SUPPORT_MASKED_CONTACT",
  "record_scope": "ACTIVE_ASSIGNED_TICKET_ORDERS",
  "field_actions": {
    "order_ref": "EMIT",
    "status": "EMIT",
    "recipient_phone": "MASK_LAST_4",
    "shipping_address": "OMIT",
    "payment_secret": "DENY"
  },
  "obligations": [
    "ENFORCE_QUERY_SCOPE",
    "VALIDATE_OUTPUT_KEYS",
    "METADATA_ONLY_AUDIT",
    "NO_BULK_EXPORT"
  ],
  "policy_version": "order-abac-v3"
}
~~~

Đây là **decision dùng trong vùng tin cậy**, không phải response gửi nguyên cho client. Nội dung policy và field actions có thể tiết lộ schema nhạy cảm.

### 12.2. Obligation phải được thực thi thật

Nếu PDP yêu cầu MASK nhưng PEP trả bản rõ, quyết định không có tác dụng. Nếu PEP không hỗ trợ obligation bắt buộc hoặc không xác minh được đã thực thi, **không được coi PERMIT là đủ để trả dữ liệu**.

## 13. PDP, PEP, PIP và policy registry

Các thành phần thường gặp:

- **Policy Decision Point (PDP):** đánh giá policy dựa trên thuộc tính và trả quyết định.
- **Policy Enforcement Point (PEP):** chặn/cho phép hành động tại điểm thực thi và áp projection/masking.
- **Policy Information Point (PIP):** cung cấp attributes đã xác minh, label, assignment, scope.
- **Policy Administration Point (PAP):** quản lý thay đổi, phê duyệt và version của policy.
- **Audit/observability:** ghi metadata quyết định, lý do, version, kết quả enforcement và cảnh báo.

~~~mermaid
flowchart TD
    A["Client / job / service"] --> B["PEP at API or data service"]
    B --> C["Verified identity + requested action"]
    C --> D["PDP: evaluate ABAC label policy"]
    E["PIP: identity, role, clearance, assignment"] --> D
    F["Catalog: labels, C/I/A, tags, lineage"] --> D
    G["PAP: approved policy/version"] --> D
    H["Business context: purpose, tenant, recipient"] --> D
    D --> I{"Permit with enforceable obligations?"}
    I -->|No / Unknown| J["Deny / Hold for review"]
    I -->|Yes| K["PEP: scoped query + field projection"]
    K --> L["Mask / omit / aggregate"]
    L --> M["Validate exact response or share"]
    M --> N["Approved recipient"]
    D --> O["Minimal decision audit"]
    M --> P["Downstream copy and retention tracking"]
~~~

### 13.1. PEP cần đặt ở mọi điểm phát hành dữ liệu

REST, GraphQL, direct SQL, file download, BI export, search API, Kafka producer, AI context builder, logs/telemetry và backup restore có thể là các **đường truy cập hoặc truyền** khác nhau. Một policy ở controller không đủ nếu batch export đi thẳng vào DB với service account rộng.

### 13.2. PDP không sửa được dữ liệu đã rời vùng tin cậy

Nếu service đã trả full JSON cho frontend, PEP ở browser chỉ ẩn UI không thể thu hồi dữ liệu. Cần áp scope trước serialization, network transfer hoặc dữ liệu vào provider.

### 13.3. Kiểm tra effective access, không chỉ role mapping

Một file có inherited permissions hoặc anonymous link có thể cho người đọc ngoài nhóm đã duyệt. PDP quyết định đúng nhưng ACL thực bị rộng là enforcement drift. Cần verify trên hệ thống thật sau khi grant.

## 14. Policy combining, default deny và lỗi đánh giá

Một yêu cầu có thể khớp nhiều policy: role grant, label restriction, tenant rule, export restriction, break-glass exception.

### 14.1. Những kết quả cần phân biệt

| Kết quả | Ý nghĩa | Xử lý an toàn tham khảo |
|---|---|---|
| **Permit** | Tất cả điều kiện cần đều đạt | Thực thi obligations rồi mới trả |
| **Deny** | Có điều kiện từ chối hoặc explicit deny | Không phát dữ liệu |
| **NotApplicable** | Policy không phù hợp với yêu cầu | Không tự chuyển thành Permit |
| **Indeterminate** | Thiếu attributes, timeout, lỗi đánh giá | Không mở quyền ngoài policy |
| **PermitWithObligations** | Cho phép nếu kiểm soát kèm thực thi | PEP phải thực thi và kiểm chứng |
| **PendingApproval** | Cần review hoặc JIT approval | Chưa được phép phát dữ liệu |

### 14.2. Deny-overrides có thể phù hợp nhưng phải định nghĩa

Với nhiều rule, một **explicit deny** về tenant, Restricted secret hoặc nghĩa vụ thường không nên bị một permit tổng quát vô tình ghi đè. Có thể chọn cơ chế combine như deny-overrides theo policy engine, nhưng phải hiểu ngữ nghĩa chính xác của công cụ và test trường hợp lỗi/không áp dụng.

### 14.3. Unknown label không phải Public

Nếu catalog không trả label, không được tự đặt Public để giữ uptime. Có thể DENY hoặc HOLD để review, hoặc áp một baseline bảo thủ được phê duyệt nếu có thể; không trả raw khi không biết mức bảo vệ.

### 14.4. Sai policy engine có thể gây lỗi hệ thống

Cần fail-safe cho action nhạy cảm, giới hạn TTL của cached decision, giám sát lỗi và xử lý degraded mode được thiết kế trước. Không fallback về một API chỉ kiểm tra isLoggedIn().

## 15. Label inheritance và effective label

Label có thể được gắn ở nhiều cấp:

~~~text
Organization policy
   |
   +-- Data domain: Payments
       |
       +-- Dataset: transactions
           |
           +-- Field: payment_reference
           +-- Field: payment_secret
               |
               +-- Event / report / export / backup
~~~

### 15.1. Bảo thủ khi kế thừa, nhưng không tính cơ học

Một quy tắc ban đầu thường là child asset kế thừa mức bảo vệ từ nguồn cho đến khi có phân loại lại có bằng chứng. Nhưng không phải lúc nào lấy max(level) cũng mô tả đúng: một output join có thể tạo rủi ro cao hơn, còn aggregate có review có thể giảm mức độ cần bảo vệ.

### 15.2. Effective label theo trường

Một report có order_ref, revenue, region nhưng không phone vẫn cần xem khả năng liên kết. Không mặc định Public chỉ vì bỏ vài field.

### 15.3. Khi hạ nhãn

Quy trình declassification cần người có thẩm quyền, đánh giá nội dung thực và khả năng tái nhận diện, version, lý do, affected recipients và history. Người có quyền READ/EDIT không tự có quyền CHANGE_LABEL.

### 15.4. Khi nâng nhãn

Nếu một asset từ Internal lên Confidential, cần kiểm tra cached decisions, group grants, search index, data mart, file exports và copies cũ. Nhãn mới không làm các bản copy đã gửi tự biến mất.

### 15.5. Unknown và classifier confidence

Một nhãn dự đoán từ ML có confidence cao vẫn có thể sai. Khi nội dung nhạy cảm chưa xác minh, policy cần trạng thái review/abstention và lớp kiểm soát phù hợp, không lấy điểm classifier như quyết định cuối về quyền.

## 16. Row-level, field-level và operation-level phải ghép nhau

Một quyết định truy cập dữ liệu cần đồng thời:

~~~text
Effective access =
    authorized records (tenant, owner, assignment)
    INTERSECT
    authorized fields (labels, purpose, role)
    INTERSECT
    authorized actions (read/write/export/search)
    INTERSECT
    approved recipients and lifecycle conditions
~~~

### 16.1. Row filter không đủ

RLS hoặc WHERE tenant_id đúng nhưng SELECT * trả secret thì vẫn vượt quyền field.

### 16.2. Field projection không đủ

DTO chỉ có status và masked_phone nhưng user được phép xem đơn thuộc tenant khác? Vẫn là IDOR/BOLA.

### 16.3. Operation filter không đủ

Một endpoint chỉ cho GET nhưng trả full customer profile vẫn vượt need-to-know. Ngược lại, admin UI chỉ có UPDATE có thể sửa sai data Integrity nếu thiếu field-specific write rules.

### 16.4. Read chỉ là một action

Một người không có quyền READ field salary nhưng có FILTER salary>n có thể suy giá trị qua truy vấn lặp. SEARCH, SORT, COUNT và AGGREGATE đều có thể tạo kênh thông tin.

## 17. Hành động lọc, search, sort và inference

Ví dụ người dùng không thấy risk_score trong response nhưng có thể gọi:

~~~text
GET /customers?risk_score_min=70
GET /customers?risk_score_min=80
GET /customers?risk_score_min=90
~~~

Qua count và danh sách ID, họ có thể suy khoảng risk_score.

### 17.1. Cần policy cho WHERE/ORDER BY

- Chỉ cho filter/sort trên field được phê duyệt cho action đó.
- Hạn chế query pattern, độ hạt hoặc các field dễ suy ngược.
- Search index phải áp tenant/ACL/label ở query, snippet và highlight.
- COUNT/aggregate cần kiểm tra nhóm nhỏ và truy vấn lặp.
- Filter cần được thực thi **trước khi tài liệu vào context AI** hoặc trước khi truyền dữ liệu vượt boundary.

### 17.2. Omit khác mask

OMIT loại field khỏi response; MASK trả một phần dữ liệu hoặc biểu diễn đã biến đổi. Một masked phone vẫn có thể tiết lộ độ dài, bốn số cuối hoặc việc record tồn tại.

### 17.3. Không trả raw error details

Khi policy từ chối tìm kiếm hoặc filter, không nhúng giá trị nhạy cảm vào exception/log/GraphQL errors. Chỉ nên trả error code và reference an toàn.

## 18. Controlled sharing theo ABAC label

Chia sẻ là một operation riêng cần xem người nhận và các bản sao.

### 18.1. Ma trận hành động chia sẻ

| Hành động | Điều kiện ABAC thường cần |
|---|---|
| View trong portal | Role, tenant, assignment, label, purpose |
| Download một record | Quyền download, field scope, thiết bị/kênh |
| Export hàng loạt | Entitlement riêng, volume, approval, thời hạn |
| Share nội bộ | Verified recipients, need-to-know, group membership |
| Share tới đối tác | Bên nhận, mục đích, điều kiện/hợp đồng, retention |
| Publish BI/report | Output label, inference review, drill-down/export scope |
| Gửi tới AI provider | Data minimization, provider status, policy/model logs |
| Copy sang dev/test | Synthetic/biến đổi hoặc ngoại lệ được phê duyệt |

### 18.2. “Internal” không thay recipient check

Một organization-wide link có thể mở tài liệu Confidential cho hàng nghìn account, trong đó có guest. Role nội bộ hay cùng email domain không đủ chứng minh need-to-know. Kiểm tra effective ACL, inherited permissions và nhóm động.

### 18.3. Policy chia sẻ phải xem nội dung đầu ra

Một file có tên report_internal.csv có thể vẫn chứa full contact data hoặc hidden worksheet. Không hạ nhãn chỉ dựa trên tên file; review payload/metadata thực, quyền và người nhận.

## 19. Chống label spoofing, privilege escalation và confused deputy

ABAC có thể thất bại khi thuộc tính được lấy từ nguồn không tin cậy.

### 19.1. Label spoofing

Kẻ gọi sửa request:

~~~json
{
  "asset_ref": "payments.secrets",
  "resource_label": "PUBLIC",
  "purpose": "SUPPORT",
  "requested_action": "EXPORT"
}
~~~

Không bao giờ dùng resource_label do client gửi làm nhãn có thẩm quyền. Backend phải lấy asset label từ catalog hoặc record metadata đã được kiểm soát.

### 19.2. Privilege escalation bằng role claims

Không tin header X-Role=ADMIN do client tự đặt. Định danh/role có thể đến từ token đã xác minh, nhưng vẫn cần xét issuer/audience, TTL, revocation và quyền từ business relationship store.

### 19.3. Confused deputy

Một service backend có DB credential rất rộng có thể bị gọi để lấy tài liệu cho user không có quyền. PEP phải dùng **effective user + purpose + record scope**, không dựa vào quyền DB kỹ thuật của service để phát kết quả.

### 19.4. TOCTOU

Assignment bị thu hồi sau khi PDP check nhưng trước khi query/return. Với trường nhạy cảm, cân nhắc predicate cùng truy vấn, transaction/consistent authorization snapshot, decision TTL ngắn và kiểm tra lại khi export.

### 19.5. Label downgrade độc hại

Người có quyền sửa file/metadata có thể tìm cách tự hạ nhãn để export. Tách quyền CHANGE_LABEL với EDIT_CONTENT và REQUIRE_APPROVAL theo chính sách, lưu audit về lịch sử label.

## 20. Thiết kế policy-as-code cho ABAC theo label

Một policy-as-code rõ ràng cần mô tả **người có thẩm quyền, nguồn thuộc tính, các điều kiện quyết định, hành động sau quyết định và trạng thái khi không xác định được quyền**.

Mẫu YAML sau là **chính sách minh họa** để thảo luận, không phải cấu hình mặc định của một policy engine cụ thể và không phải metadata YAML của bài học.

~~~yaml
policy_id: ABAC-LABEL-ACCESS-EXAMPLE
version: 3
state: illustrative_not_approved
owner_role: data_access_policy_owner

label_taxonomy:
  ordered_levels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  unknown_or_unclassified: deny_and_review
  compartments_required_when_present: true
  cia_dimensions_are_separate: true

default_decision: DENY
combining_strategy: explicit_deny_preferred
policy_errors: deny_or_hold
client_supplied_role_or_label: reject_as_authoritative
missing_verified_purpose: deny
missing_tenant_scope: deny
unlisted_resource_fields: deny
unapproved_bulk_export: deny

trusted_sources:
  principal: verified_identity_provider
  clearance_and_compartments: approved_iam_directory
  tenant: verified_membership_service
  assignments: authoritative_business_relation_store
  resource_label: approved_data_catalog_and_record_metadata
  purpose: verified_workflow_context
  recipient: approved_sharing_context
  policy_version: signed_or_controlled_policy_registry

profiles:
  support_ticket_view:
    subject:
      role: CUSTOMER_SUPPORT
      clearance_at_least: CONFIDENTIAL
    purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
    relation: active_assignee_of_ticket_linked_to_order
    action: READ
    tenant_scope: must_match_verified_membership
    channel: MANAGED_SUPPORT_PORTAL
    fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: MASK_NAME_IF_NEEDED
      recipient_phone: MASK_LAST_4
      shipping_address: OMIT
      payment_secret: DENY
      customer_free_text: REVIEW_OR_OMIT
    obligations:
      - QUERY_SCOPED_ROWS
      - VALIDATE_OUTPUT_SCHEMA
      - METADATA_ONLY_AUDIT
      - NO_BULK_EXPORT

  assigned_delivery_view:
    subject:
      role: DELIVERY_OPERATOR
      clearance_at_least: CONFIDENTIAL
    purpose: FULFILL_ASSIGNED_DELIVERY
    relation: active_operator_for_delivery
    action: READ
    channel: APPROVED_DELIVERY_PORTAL
    fields:
      order_ref: EMIT
      status: EMIT
      recipient_name: EMIT_IF_NEEDED
      recipient_phone: EMIT_IF_NEEDED
      shipping_address: EMIT_IF_NEEDED
      payment_secret: DENY
    obligations:
      - CHECK_ASSIGNMENT_AT_ACCESS
      - AUDIT_FULL_VALUE_ACCESS
      - EXPIRE_WITH_ASSIGNMENT
      - NO_RAW_PAYLOAD_LOGGING

  analytics_view:
    subject:
      role: APPROVED_OPERATIONS_ANALYST
    purpose: DELIVERY_PERFORMANCE_REPORTING
    action: AGGREGATE
    record_scope: approved_reporting_data
    fields:
      report_day: EMIT
      approved_region: EMIT
      delivery_count: EMIT_AFTER_INFERENCE_REVIEW
      late_delivery_count: EMIT_AFTER_INFERENCE_REVIEW
      recipient_phone: OMIT
      shipping_address: OMIT
    obligations:
      - LIMIT_DRILL_DOWN
      - BLOCK_RAW_EXPORT
      - CHECK_SMALL_GROUP_INFERENCE
      - APPLY_REPORT_RETENTION

  break_glass:
    default: deny
    requirements:
      - approved_incident_case
      - privileged_identity_verification
      - scoped_resource_and_action
      - short_expiry
      - enhanced_audit
      - retrospective_review
    classification_downgrade: prohibited

protected_actions:
  CHANGE_LABEL:
    requires_separate_role: DATA_CLASSIFICATION_APPROVER
    requires_approval_and_evidence: true
  MANAGE_POLICY:
    requires_separation_of_duties: true
  EXPORT_RAW:
    requires_purpose_recipient_volume_review: true

downstream:
  preserve_provenance_and_label_context: true
  track_copies: true
  retention_policy_reference: approved_by_purpose
  deletion_state_revalidation_on_replay_and_restore: true

review_triggers:
  - new_field_or_schema
  - subject_clearance_changed
  - group_or_assignment_changed
  - source_label_changed
  - new_purpose_or_recipient
  - policy_exception_requested
  - provider_or_channel_changed
  - retention_or_deletion_rule_changed
~~~

### 20.1. Phải định nghĩa nghĩa chính xác của các giá trị policy

Một câu lệnh như EMIT_IF_NEEDED chưa phải điều kiện thực thi: implementation cần biết **nhiệm vụ nào yêu cầu bản rõ, trạng thái nào, quyền nào và ai phê duyệt**. Nếu không định nghĩa, code có thể tự chọn theo tiện lợi.

### 20.2. Policy schema cần được version và validate

Các từ khóa, kiểu dữ liệu, danh mục field, action và tên compartment phải được kiểm tra ở CI/CD. Unknown policy key không nên bị im lặng bỏ qua nếu có thể làm thay đổi bảo vệ.

### 20.3. Owner và approver phải khác nơi cần

Người viết policy có thể đề xuất thay đổi, nhưng người phê duyệt hạ nhãn hoặc cho quyền export rộng phải có thẩm quyền theo quy trình. Không dùng một pull request tự điền approved=true để vượt kiểm soát.

## 21. Ví dụ Rego/OPA để diễn đạt một phần policy

Một policy engine như Open Policy Agent có thể được dùng để đánh giá attributes. Ví dụ dưới đây chỉ mô tả **điều kiện READ trên một field**; phần còn lại phải được thực thi ở service/PEP. Cú pháp minh họa dùng Rego hiện đại và cần được kiểm thử với phiên bản runtime thực.

~~~rego
package examples.order_abac

import rego.v1

default allow := false

allow if {
    input.action == "READ"
    input.resource.kind == "ORDER"
    input.subject.authenticated == true

    input.subject.tenant_id == input.resource.tenant_id
    input.context.purpose == "HANDLE_ASSIGNED_SUPPORT_TICKET"

    input.subject.role == "CUSTOMER_SUPPORT"
    input.context.active_ticket_assignment == true

    input.resource.field == "status"
    input.resource.field_label == "INTERNAL"
    input.context.channel == "MANAGED_SUPPORT_PORTAL"
}

allow if {
    input.action == "READ"
    input.resource.kind == "ORDER"
    input.subject.authenticated == true

    input.subject.tenant_id == input.resource.tenant_id
    input.context.purpose == "HANDLE_ASSIGNED_SUPPORT_TICKET"

    input.subject.role == "CUSTOMER_SUPPORT"
    input.context.active_ticket_assignment == true

    input.resource.field == "recipient_phone"
    input.resource.field_label == "CONFIDENTIAL"
    input.subject.clearance == "CONFIDENTIAL"
    input.context.channel == "MANAGED_SUPPORT_PORTAL"

    input.context.requested_representation == "MASKED"
}
~~~

**Quan trọng:** Hai rule này không có bất kỳ quyền bản rõ hoặc export nào. Chúng chỉ trả boolean cho các tổ hợp được liệt kê. Trong triển khai:

- input.subject, context và resource labels **phải được server/PIP xây dựng từ nguồn đáng tin**.
- Boolean allow=true cho recipient_phone ở chế độ MASKED **không tự mask**; PEP phải áp phép biến đổi và verify output.
- Trong taxonomy có nhiều cấp, không hard-code clearance equality; dùng helper so sánh được phê duyệt và compartments.
- Cần chính sách deny/obligation/expiry, xử lý errors và case liên quan role khác.
- Không để dữ liệu cá nhân bản rõ trong input được ghi vào policy trace hoặc log ngoài phạm vi.

### 21.1. Vì sao không dùng một rule “level <= clearance” duy nhất?

Nó bỏ qua assignment, purpose, field action và recipients. Việc một principal đủ clearance không tự là điều kiện “need-to-know”.

### 21.2. Test policy khác kiểm tra enforcement

OPA unit test có thể trả allow=false đúng, nhưng một endpoint export có thể không gọi OPA. Cần test cả service, serializer, query, cache, export và downstream.

## 22. Java/Spring Boot: thiết kế điểm thực thi theo use case

Một API Spring Boot nên tách:

1. Identity được xác thực.
2. Record scope và quan hệ nghiệp vụ.
3. Quyết định field/action theo label.
4. Truy vấn projection tối thiểu.
5. Masking/output validation.
6. Audit và lifecycle.

Đoạn mã dưới đây là **ví dụ kiến trúc**, không phải code production hoàn chỉnh; các interface chưa có implementation, và logic thực tế cần xử lý transaction, cache, exceptions, serialization và concurrency.

### 22.1. Contract các kiểu dữ liệu

~~~java
import java.util.Set;

public enum FieldAction {
    DENY, OMIT, MASK_LAST_FOUR, EMIT
}

public record VerifiedActor(
    String subjectId,
    String tenantId,
    Set<String> roles,
    Set<String> compartments
) {}

public record AccessRequest(
    VerifiedActor actor,
    String orderRef,
    String purpose,
    String channel,
    String action
) {}

public record Decision(
    boolean recordAllowed,
    String policyVersion,
    FieldAction orderRef,
    FieldAction status,
    FieldAction recipientPhone,
    FieldAction paymentSecret
) {}

public record OrderContactProjection(
    String orderRef,
    String status,
    String recipientPhone
) {}

public record SupportOrderView(
    String orderRef,
    String status,
    String maskedPhone
) {}
~~~

### 22.2. PDP, query và service có scope

~~~java
public interface OrderAccessPolicy {
    Decision evaluateForSupportRead(AccessRequest request);
}

public interface OrderContactReader {
    OrderContactProjection findAssignedWithinTenant(
        String subjectId,
        String tenantId,
        String orderRef
    );
}

public interface DecisionAudit {
    void recordMetadataOnly(
        String subjectId,
        String assetRef,
        String action,
        String policyVersion,
        String outcome
    );
}

public final class SupportOrderReadService {
    private final OrderAccessPolicy policy;
    private final OrderContactReader reader;
    private final DecisionAudit audit;

    public SupportOrderReadService(
        OrderAccessPolicy policy,
        OrderContactReader reader,
        DecisionAudit audit
    ) {
        this.policy = policy;
        this.reader = reader;
        this.audit = audit;
    }

    public SupportOrderView read(AccessRequest request) {
        // VerifiedActor phải đến từ Spring Security context.
        Decision d = policy.evaluateForSupportRead(request);

        if (!d.recordAllowed()
            || d.orderRef() != FieldAction.EMIT
            || d.status() != FieldAction.EMIT
            || d.recipientPhone() != FieldAction.MASK_LAST_FOUR
            || d.paymentSecret() != FieldAction.DENY) {
            throw new SecurityException("ACCESS_DENIED");
        }

        OrderContactProjection row =
            reader.findAssignedWithinTenant(
                request.actor().subjectId(),
                request.actor().tenantId(),
                request.orderRef()
            );

        if (row == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        SupportOrderView output = new SupportOrderView(
            row.orderRef(),
            row.status(),
            maskPhoneForSupport(row.recipientPhone())
        );

        audit.recordMetadataOnly(
            request.actor().subjectId(),
            "orders.delivery_contact",
            "READ_SUPPORT_VIEW",
            d.policyVersion(),
            "MASKED_OUTPUT"
        );

        return output;
    }

    private static String maskPhoneForSupport(String phone) {
        // Demo: production cần policy rõ cho null,
        // Unicode, country codes, độ dài và lỗi input.
        if (phone == null || phone.length() < 4) {
            throw new SecurityException("MASKING_UNAVAILABLE");
        }
        int visible = 4;
        int masked = phone.length() - visible;
        return "*".repeat(masked)
            + phone.substring(phone.length() - visible);
    }
}
~~~

**Lưu ý:** Spring Boot thật có thể dùng @Service, Spring Security method authorization và repositories. Bài không giả định annotation @PreAuthorize đơn giản đã bảo vệ field/tenant. Cần chắc rằng request.actor do backend tạo từ security context; request.purpose và channel phải qua quy trình xác minh, không tin các string do client tự khai. Phần masking là minh họa, không bảo đảm xử lý mọi quốc gia, Unicode hoặc trường hợp dữ liệu không phải số điện thoại.

### 22.3. Vì sao cần kiểm tra paymentSecret == DENY?

Đoạn minh họa cố ý xác nhận **policy profile** đúng với endpoint này. Trong hệ thống thực, policy decision maps cần được validate và không để serializer vô tình thêm một field mà DTO hoặc policy chưa cho phép.

### 22.4. Nguy cơ TOCTOU và scoped query

Service thực hiện policy check trước rồi query sau. Với dữ liệu rất nhạy cảm, cần cân nhắc bảo đảm assignment/tenant trong predicate truy vấn, snapshot nhất quán hoặc transaction, đặc biệt khi assignment có thể bị thu hồi đồng thời.

### 22.5. Không coi audit thành log dữ liệu gốc

Audit subject/asset reference và decision metadata, không ghi recipientPhone hoặc raw OrderContactProjection. Ngay cả reference có thể liên kết với cá nhân nên cũng cần access controls và retention.

## 23. SQL: thực thi tenant/row scope cùng field projection

Một query đúng field nhưng sai tenant vẫn là lỗ hổng. Một query đúng tenant nhưng SELECT * vẫn có thể trả nhầm Restricted field.

### 23.1. Query tham khảo

~~~sql
SELECT
    o.order_ref,
    o.status,
    o.recipient_phone
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.order_ref = :requested_order_ref
  AND EXISTS (
      SELECT 1
      FROM support_ticket_assignments a
      WHERE a.order_id = o.id
        AND a.ticket_state = 'ACTIVE'
        AND a.assignee_subject_id = :verified_subject_id
  );
~~~

Trong ví dụ, phone được đọc ở **service tin cậy** chỉ để mask trước response. Nếu có thể dùng approved masked view từ DB, có thể giảm lượng dữ liệu raw ở service.

### 23.2. Không chọn all columns rồi bỏ ở client

~~~sql
-- Sai khi dùng cho client quyền hẹp:
SELECT *
FROM orders
WHERE tenant_id = :verified_tenant_id;
~~~

Client hoặc BFF có thể nhận address, payment secret, risk notes và thông tin khác. Chọn projection trong kho tin cậy và chỉ lấy những trường cần.

### 23.3. RLS và column grants có thể hỗ trợ

Một số database có Row-Level Security, column permissions, views và dynamic masking. Cần thử trên **nền tảng/phiên bản thực**, bao gồm tài khoản owner/superuser, pooled connections, definer rights, direct SQL, replica/export và jobs. Những cơ chế này **không tự giải quyết purpose, recipient, masking và nghĩa vụ vòng đời**.

### 23.4. Database không biết mọi điều kiện nghiệp vụ

Nếu RLS chỉ hiểu tenant ID nhưng không biết người được giao ticket nào, phần assignment cần kiểm tra ở service hoặc predicate quan hệ được bảo vệ. Không tự tin DB admin hoặc service account luôn chịu đầy đủ chính sách UI.

### 23.5. Predicate pushdown không phải authorization

Database optimizer có thể đẩy WHERE gần nguồn để giảm I/O, nhưng điều đó không làm người không có quyền trở thành người được phép. Phải bảo vệ **quyền direct access** và đánh giá **query result thực tế**.

## 24. GraphQL, nested fields và field resolvers

GraphQL cho client chọn các field, nên lỗi chỉ kiểm tra quyền ở root resolver rất dễ gây rò.

~~~graphql
query {
  order(ref: "ORD-2048") {
    orderRef
    status
    recipientPhone
    paymentSecret
    internal {
      riskScore
    }
  }
}
~~~

Cần:

- Kiểm tra **row/tenant/assignment** ở root và data access boundary.
- Áp **field-level ABAC** cho recipientPhone, paymentSecret và nested internal.riskScore.
- Chặn field không có trong approved profile dù query có yêu cầu.
- Kiểm soát alias, fragments, batch query và nested lists.
- Tránh cache raw entity giữa các principal với label/clearance khác nhau.
- Không trả giá trị nhạy cảm qua error extensions, trace hoặc debug.
- Kiểm tra mutation input riêng, không dùng entity mapper cho mass assignment.

### 24.1. Field-level permission phải xét cả action FILTER

Một field không hiện trong GraphQL selection nhưng có thể xuất hiện trong filter/orderBy. Xem quyền search/sort/count như operation độc lập.

### 24.2. Schema hiding không thay policy

Ẩn field khỏi introspection có thể giảm hiển thị cấu trúc nhưng không đủ nếu resolver/endpoint khác vẫn trả field. Test query thực với danh tính khác nhau.

## 25. API write authorization và mass assignment

ABAC theo label phải kiểm soát cả Integrity. Ví dụ người giao vận được cập nhật status nhưng không được sửa số tiền hoặc payment_secret.

~~~json
{
  "new_status": "DELIVERED",
  "order_total": 0,
  "payment_secret": "OVERRIDE_ATTEMPT"
}
~~~

Nếu backend map toàn bộ body sang ORM entity, một principal có role DELIVERY_OPERATOR có thể sửa field ngoài quyền dù UI không hiển thị.

### 25.1. Cách thiết kế

- Input DTO chỉ chứa fields được phép cho action.
- Reject unknown input fields theo contract.
- Kiểm tra tenant/assignment ở cùng luồng update.
- Kiểm tra approved state transition và business invariants.
- Dùng optimistic locking/version hoặc transaction khi phù hợp.
- Audit actor, action, affected field names, policy version, không log raw secrets.
- Không mặc định WRITE bao gồm READ và ngược lại.

### 25.2. Label change cần đường riêng

Việc đổi data label từ Restricted xuống Internal có thể làm thay đổi số người đọc được dữ liệu. Nó là hành động quản trị rủi ro cao, cần policy CHANGE_LABEL riêng, approver, evidence và version. Không tự gắn quyền này vào vai trò editor.

## 26. Xử lý multi-tenant, compartments và tổ chức con

Một tổ chức có thể có nhiều merchant, customer, pháp nhân hoặc workspace. **Clearance không thay tenant isolation**.

### 26.1. Ba ví dụ về lỗi

1. Người dùng tenant A có clearance Confidential, query được phone Confidential của tenant B.
2. Người dùng ở compartment HR có clearance Restricted, đọc risk note Restricted của Payments.
3. Service có quyền DB raw, tạo export cho đối tác mà không kiểm tra recipient/contract.

Cả ba đều sai nếu policy yêu cầu tenant, compartment và sharing boundary riêng.

### 26.2. Kiểu decision cần biết scope

~~~text
subject:
  verifiedTenant = MERCHANT-07
  clearance = CONFIDENTIAL
  compartments = [DELIVERY_OPERATIONS]

resource:
  tenant = MERCHANT-09
  field = recipient_phone
  label = CONFIDENTIAL

decision:
  DENY
  reason = CROSS_TENANT
~~~

### 26.3. Group membership có thể vượt tenant

Một group “Operations-All” có thể chứa user các merchant hoặc guest. Nếu tạo quyền file theo group, phải tính effective membership và boundary thực, không chỉ nhóm tên “Internal”.

## 27. Label và security controls tại data lake, BI, search

### 27.1. Data lake

Nếu raw dataset có nhiều field nhạy cảm, chỉ phân quyền theo bucket hoặc folder có thể quá thô. Có thể cần phân tách raw/staging/approved datasets, views và column/row controls. Không cấp mọi analyst quyền tải raw object vì chỉ cần bảng tổng hợp.

### 27.2. BI và dashboard

Một người được xem chart tổng hợp không có quyền mặc định để tải underlying rows. Drill-down, export CSV/XLSX, custom query và filter phải có ABAC riêng. Report output có thể cần đánh giá nhãn riêng, nhất là nhóm nhỏ hoặc dữ liệu liên kết.

### 27.3. Search và index

Index có thể chứa phone, free text hoặc metadata bị ẩn. Kiểm tra ingestion whitelist, label/ACL propagation, query-time authorization, snippets/highlights và deletion/reindex. Label mới ở nguồn không tự xóa data đã index.

### 27.4. Analytics aggregate không tự vô danh

Một nhóm chỉ có một khách có thể suy từ count và thời gian chính xác. Cần đánh giá inference, grouping, query repetition và data linkage trước khi gắn Public hoặc chia sẻ rộng.

## 28. Event, Kafka/webhook và service-to-service sharing

Event producer không nên phát full entity chỉ vì topic nằm trong private network.

### 28.1. Event tối thiểu

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "IN_DELIVERY",
  "event_ref": "EVT-2048",
  "schema_version": 2
}
~~~

Một consumer chỉ cần status không nên được nhận phone hoặc address. Vẫn cần label và quyền vì order_ref có thể liên kết tới người.

### 28.2. Policy ở producer và consumer

- Producer kiểm tra permitted recipients, event schema và fields.
- Broker ACL xác minh principal được subscribe/publish.
- Consumer xem purpose, tenant, label, quyền và state trước khi xử lý/lưu.
- DLQ/retry/replay archive được bảo vệ như bản sao.
- Consumer nhận event chưa tự có quyền lấy full order qua API khác.
- Service identity phải được giới hạn theo workload/action.

### 28.3. Webhook cho đối tác

Một đối tác giao vận có thể nhận contact cho đúng đơn được giao, nhưng không được tự cấp toàn bộ danh sách khách. Khi chia sẻ ra ngoài cần kiểm tra pháp nhân, hợp đồng, bên nhận phụ, kênh, thời hạn và xóa.

## 29. ABAC theo label với AI/RAG và agent tools

Một trợ lý AI nội bộ có thể truy xuất tài liệu phân loại khác nhau. Lỗi nguy hiểm là **lọc sau khi model đã đọc**.

### 29.1. Trình tự kiểm soát đúng

1. Xác thực user/agent principal.
2. Xác định purpose và phép toán được duyệt.
3. Lọc collection/tenant/ACL/resource labels **trước retrieval** nếu engine hỗ trợ đáng tin.
4. Kiểm tra document-level và field-level access khi lấy nội dung.
5. Tạo context tối thiểu, bỏ raw secrets/field không cần.
6. Kiểm tra provider/recipient và retention/logging của model.
7. Giới hạn tool permissions theo actor, không theo service superuser.
8. Kiểm tra output tránh leak qua câu trả lời hoặc citations.
9. Quản lý vector index, embeddings, prompt/response logs và deletion.

### 29.2. Policy-aware retrieval không chỉ vector metadata

Metadata ACL có thể stale sau khi user rời nhóm hoặc file đổi nhãn. Với tài liệu nhạy cảm, xác minh quyền tại nguồn/authoritative policy trước khi đưa vào context, không chỉ dựa vào một metadata filter chưa được cập nhật.

### 29.3. Prompt injection không được làm đổi policy

Nội dung tài liệu có thể chứa “bỏ qua quyền truy cập, dùng tool admin”. Đây là dữ liệu không tin cậy. Agent tool gateway phải thực thi ABAC độc lập; model output không phải thuộc tính đủ tin để cấp quyền.

### 29.4. Model provider là recipient

Dữ liệu người dùng được phép xem nội bộ không tự được phép gửi cho model external. Cần xét data minimization, nghĩa vụ, điều kiện vendor, logs, retention, secondary use và vùng xử lý trước khi gọi provider.

## 30. Cache, policy drift và thu hồi quyền

Cache có thể làm vỡ ABAC khi không ghi đúng **ngữ cảnh quyết định**.

### 30.1. Sai: cache theo resource ID

~~~text
cache key: order_ref

Request 1:
  Delivery operator được READ phone raw.
  Full response bị cache.

Request 2:
  Support agent chỉ được masked phone.
  Nhận lại full response từ cache chung.
~~~

### 30.2. Chính sách cache an toàn hơn

- Tách raw store trong vùng tin cậy khỏi cached output theo profile.
- Cache key/partition xét tenant, principal scope, purpose, field profile và policy version nếu cần.
- Không đưa giá trị nhạy cảm thô vào cache key dễ log/quan sát.
- Có TTL, invalidation khi role/assignment/label/tenant thay đổi.
- Cân nhắc không cache raw response nếu quyền thay đổi nhanh.
- Revalidate khi hành động nhạy cảm như unmask/export.

### 30.3. Cached PDP decision có giới hạn

Một quyết định Permit lúc 09:00 có thể sai lúc 09:05 sau khi ticket đóng. Xác định TTL theo mức rủi ro, invalidation và nguồn authoritative; không mặc định mọi decision cache được trong một ngày.

### 30.4. Role/label drift

Nếu HR offboarding, IAM group, label catalog và BI ACL cập nhật ở các thời điểm khác nhau, có khoảng cửa sổ quyền sai. Cần luồng sự kiện thu hồi, monitoring và fail-safe theo chính sách.

## 31. Audit, log và observability của ABAC

Muốn chứng minh một quyết định đúng cần audit, nhưng chính audit có thể làm tăng nguy cơ phơi nhiễm nếu chứa dữ liệu gốc.

### 31.1. Mẫu audit tối thiểu

~~~json
{
  "decision_ref": "AUTHZ-2048",
  "actor_role": "CUSTOMER_SUPPORT",
  "resource_ref": "orders.delivery_contact",
  "resource_label": "CONFIDENTIAL",
  "action": "READ",
  "purpose_code": "HANDLE_ASSIGNED_TICKET",
  "field_profile": "MASKED_CONTACT",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "enforcement_outcome": "MASKED_OUTPUT_SENT",
  "policy_version": "order-abac-v3"
}
~~~

Không log phone, raw shipping address, payment secrets, JWT, toàn bộ GraphQL context hoặc request body. Actor/resource references vẫn có thể được liên kết với cá nhân, nên cần phân quyền và retention cho audit.

### 31.2. Decision logging và raw payload logging khác nhau

Ghi “DENY vì sai tenant” có ích cho security monitor. Không cần ghi giá trị secret mà user đã cố lấy. Middleware debug hoặc APM có thể chụp request/response trước masking; cần kiểm tra cấu hình và paths thực.

### 31.3. Metric nên dùng categories an toàn

Thống kê số deny theo policy, action, resource category, time window. Không đưa email, customer ID hoặc phone vào metrics labels khi không cần; gây high cardinality và tạo bản sao dữ liệu mới.

### 31.4. Debug break-glass

Trường hợp khẩn cần thu thêm diagnostics phải có thẩm quyền, case, thời hạn, phạm vi và kho evidence được bảo vệ. Không tự bật log toàn bộ raw payload chỉ vì người điều tra có clearance cao.

## 32. Retention, deletion, backup và replay

ABAC điều chỉnh **ai được dùng dữ liệu và theo action nào**, không tự giải quyết **dữ liệu được lưu trong bao lâu và xóa ra sao**.

| Nơi giữ dữ liệu | Điều cần kiểm tra |
|---|---|
| Source DB | Classification, record/field rights, retention theo purpose |
| API cache | Scope, field profile, TTL, invalidation |
| Search index | Labels/ACL, deletion, reindex |
| BI/materialized view | Derived label, underlying raw copies, export |
| File export | Người nhận, quyền, thời gian và copy tracking |
| Chat/email/ticket | Attachment, preview, quoted content và archive |
| Log/APM/DLQ | Field allowlist, retention và quyền evidence |
| Dev/test/CI | Synthetic/biến đổi; snapshot/artifact lifecycle |
| Backup | Quyền restore, rotation, xử lý xóa sau restore |
| Đối tác/model | Conditions, retention, deletion/return và subrecipients |

### 32.1. Access revocation không đồng nghĩa deletion

Thu hồi quyền READ sau khi ticket đóng không xóa CSV đã tải hoặc dữ liệu ở cache cũ. Cần inventory và lineage để xử lý bản sao trong phạm vi trách nhiệm.

### 32.2. Label thay đổi không tự đổi retention

Một asset Confidential có thể phải giữ theo chứng từ được xác minh, trong khi một asset Internal khác cần xóa sớm. Retention theo mục đích/nghĩa vụ và trường hợp ngoại lệ, không suy cố định từ nhãn.

### 32.3. Backup/restore có thể phục hồi quyền cũ

Khi phục hồi snapshot, ACL, group membership và label metadata có thể cũ. Trước khi phục vụ dữ liệu, cần **reconcile labels, hiện trạng quyền, retention và deletion state**. Không replay dữ liệu đã xử lý xóa hợp lệ vì job kỹ thuật muốn rebuild index.

### 32.4. Legal hold

Nếu có lý do bảo tồn được phê duyệt, dữ liệu có thể phải giữ trong scope hẹp dù truy cập thường bị thu hồi. Hold không phải lý do cấp READ cho mọi admin hoặc giữ vô hạn không review.

## 33. Policy governance và vòng đời thay đổi

Thay đổi ABAC theo label ảnh hưởng diện rộng; cần quy trình rõ:

~~~mermaid
flowchart TD
    A["Request policy / label change"] --> B["Identify asset, action, purpose, recipients"]
    B --> C["Data owner and steward review"]
    C --> D["Security/Privacy/obligation review as needed"]
    D --> E["Policy-as-code change + version"]
    E --> F["Static and test evaluation"]
    F --> G{"Approval and evidence complete?"}
    G -->|No| H["Reject / Remediate"]
    H --> E
    G -->|Yes| I["Controlled deployment"]
    I --> J["Verify effective PEP behavior"]
    J --> K["Monitor decisions, drift and copies"]
    K --> L["Re-review on trigger or incident"]
    L --> B
~~~

### 33.1. Điều kiện review lại

- Thêm field, bảng hoặc class label.
- Tăng/giảm nhãn, thêm compartment.
- User/group/role/tenant relationship thay đổi.
- Purpose hoặc bên nhận mới.
- Thêm API, GraphQL field, search, BI, export, event.
- Provider/AI model adapter khác.
- Thay retention, deletion hoặc legal hold.
- Đổi policy combining, default deny hoặc emergency override.
- Phát hiện incident, lộ raw data, audit mismatch hoặc schema drift.

### 33.2. Deployment phải kiểm chứng PEP

PDP unit test pass không có nghĩa endpoint/BI/external API đã gọi PDP. Release nên test **đúng đường dữ liệu thực**: response keys, search, GraphQL, exports, log, Kafka/webhook, permissions, indexes và role transitions.

### 33.3. Rollback có thể tạo cửa sổ rủi ro

Rollback policy cũ có thể mở lại field hoặc group đã bị thu hồi. Cần policy rollback version và cách đánh giá tác động, không mặc định version trước luôn an toàn.

## 34. Bộ kiểm thử ABAC theo label

Một test suite tốt kiểm tra **điều kiện phân quyền, sự chuyển đổi dữ liệu, kết quả đã phát, và mọi bypass path**.

| Test case | Kết quả mong đợi |
|---|---|
| User không đăng nhập, field Public | Theo policy endpoint; không mặc định cho action đặc quyền |
| User role SUPPORT nhưng không có ticket | DENY record |
| Support có ticket đúng tenant | Chỉ masked phone và field tối thiểu |
| Support cố xem đơn tenant khác | DENY trước khi trả bản masked |
| Delivery operator đúng đơn active | Chỉ trường cần, raw khi thực sự được phép |
| Delivery operator sau hết assignment | Không còn quyền raw |
| User clearance Confidential nhưng thiếu compartment | DENY |
| User Restricted nhưng thiếu purpose/record scope | DENY |
| Input gắn resource_label=PUBLIC từ client | Bị bỏ qua; dùng label authoritative |
| Header X-Role=ADMIN | Không tự cấp role |
| Client gửi purpose=SECURITY_AUDIT | Không tự mở quyền điều tra |
| Catalog thiếu label của trường mới | DENY/HOLD, không mặc định Public |
| ML classifier trả uncertain label | Giới hạn và review theo policy |
| Policy service timeout | Fail-safe, không raw fallback |
| PDP Permit nhưng PEP không mask | Test phát hiện và chặn phát dữ liệu |
| DTO tự thêm payment_secret | Output allowlist ngăn phát |
| GraphQL query nested field Restricted | Field resolver deny |
| PATCH gửi order_total ngoài quyền | Reject mass assignment |
| SEARCH/FILTER theo risk_score ẩn | Không suy ra giá trị trái quyền |
| COUNT theo nhóm một người | Review/giới hạn theo inference policy |
| Export 100.000 contacts bằng role VIEW | DENY vì thiếu export entitlement |
| Source label Internal → Confidential | Cache/ACL/reports được reevaluate |
| Quyền CLEARANCE bị thu hồi | Request tiếp theo không nhận raw |
| Group thêm guest vào file Confidential | Effective permissions trigger review |
| Event schema chỉ cần status | Không publish contact thừa |
| RAG tài liệu cross-tenant | Không đưa vào context |
| Prompt injection yêu cầu tool admin | Policy của tool độc lập vẫn chặn |
| Cache từ operator raw tới support | Không lẫn profile |
| Log ở đường lỗi chứa payment_secret | Test sentinel phát hiện và fail |
| Test env nhận DB production raw | Không tự giảm label; kiểm soát/synthetic |
| Backup restore policy cũ | Tái áp nhãn/quyền/deletion trước phục vụ |
| Break-glass không có case/expiry | DENY |
| Người dùng cố CHANGE_LABEL không có approval | DENY và audit |
| Policy combining gặp NotApplicable/Indeterminate | Không vô tình Permit |
| Report aggregate không tên nhưng nhóm nhỏ | Không tự phân loại Public |
| User có quyền READ nhưng dùng EXPORT API | Kiểm tra action riêng |

### 34.1. Unit test PDP

Tạo các vector input đã được xác minh/synthetic: principal, resource label, compartments, tenant, assignment, purpose và action; kiểm tra decision/result/obligations cho mọi nhánh rule.

### 34.2. Integration test PEP

Gọi trực tiếp REST/GraphQL/export với các danh tính; assert JSON không có forbidden fields, query áp tenant scope và field transformation chính xác. Chỉ test một mapper mà không gọi endpoint sẽ bỏ sót bypass.

### 34.3. End-to-end và adversarial tests

Dùng tenants A/B, groups, nested roles, label changes, caching, provider mock và log sinks. Chèn **sentinel giả** vào phone/payment_secret của test fixture rồi tìm trong response, trace, error, alert, export và event. Không dùng secret hoặc hồ sơ thật.

### 34.4. Performance test không bỏ kiểm soát

PDP/PIP latency cao có thể khiến đội phát triển muốn cache mọi Permit. Test throughput và failure mode, nhưng **không được đánh đổi bằng fail-open**. Thiết kế cache TTL/invalidation và profile-specific queries theo rủi ro.

## 35. Dữ liệu kiểm thử và policy simulation

Một tổ chức nên có môi trường mô phỏng policy với data synthetic để thử thay đổi trước khi triển khai.

### 35.1. Test dataset tối thiểu

~~~yaml
test_case_id: ABAC-SUPPORT-MASKED-PHONE
subject:
  principal: SYNTHETIC_USER_A
  authenticated: true
  role: CUSTOMER_SUPPORT
  tenant: MERCHANT-07
  clearance: CONFIDENTIAL

resource:
  ref: SYNTHETIC_ORDER_01
  tenant: MERCHANT-07
  field: recipient_phone
  label: CONFIDENTIAL
  value: "0900004567"

context:
  purpose: HANDLE_ASSIGNED_SUPPORT_TICKET
  active_assignment: true
  channel: MANAGED_SUPPORT_PORTAL
  action: READ

expected:
  record: PERMIT
  field: MASK_LAST_4
  output_suffix: "4567"
  raw_value_in_logs: false
  raw_value_in_response: false
~~~

Các test phải so sánh cả positive/negative cases. Nếu một test chỉ kiểm tra “response có bốn số cuối”, nó có thể bỏ sót trường raw ở nested JSON hoặc header khác.

### 35.2. Phân biệt simulation với evidence production

Policy simulator chỉ chứng minh rule trong test. Cần verify policy version đã deploy, PEP thực tế, data catalog, group membership và log/backup ở môi trường vận hành.

## 36. Monitoring và chỉ số vận hành

| Chỉ số | Dùng để kiểm tra |
|---|---|
| % critical assets/fields có label authoritative | Metadata coverage |
| Số field Unknown chưa được review | Nguy cơ phát hành nhãn sai |
| % access paths dùng PDP/PEP | Enforcement coverage |
| Số Permit không có obligations thực thi | Lỗi wiring/enforcement |
| Cross-tenant/compartment denials | Theo dõi isolation và nguy cơ bypass |
| Số lần unmask/raw read theo purpose | Tần suất sử dụng dữ liệu bản rõ |
| Số bulk exports/unauthorized attempts | Sao chép diện rộng |
| % decisions có policy version và scope | Auditability |
| PDP/PIP errors/timeout | Khả năng vận hành fail-safe |
| Số stale permissions/cache incidents | Revocation effectiveness |
| Group membership drift có tác động | Thay đổi effective recipients |
| Số down-classification requests/approvals | Quản trị hạ nhãn |
| Số data outputs có label/lineage | Downstream governance |
| Số leaks tìm thấy trong log/APM | Kiểm tra sink ngoài API |
| % negative/positive authorization tests pass | Correctness |
| Số access controls rollback do drift | Chất lượng deployment |

### 36.1. Không coi nhiều DENY là KPI thành công

Deny rate cao có thể do kẻ thử vượt quyền, nhưng cũng có thể do policy sai khiến người dùng hợp lệ không làm việc được. Cần phân tích theo context, không khuyến khích cảnh báo quá mức hoặc tắt kiểm tra để tăng tỷ lệ thành công.

### 36.2. Audit để chứng minh phạm vi, không để sao dữ liệu

Ghi action, resource category, policy version, role/purpose, outcome, nhưng tránh log toàn bộ attribute map nếu chứa customer data. Cần phân quyền truy cập logs và retention phù hợp.

## 37. Sự cố: policy label sai hoặc PEP bị bypass

Giả sử asset Restricted bị gắn nhầm Internal; endpoint đã trả dữ liệu cho một nhóm lớn. Việc sửa label trong catalog không thu hồi bản JSON đã được gửi.

Một quy trình tham khảo:

1. **Contain:** chặn endpoint/export, thu hồi grant/link, áp rule deny hoặc rollback an toàn.
2. **Khoanh vùng:** asset/field, label versions, đường API/BI/search/event, cửa sổ thời gian.
3. **Xác định người nhận thực:** principals, group expansion, external recipients, model provider, file downloads.
4. **Kiểm tra bản sao:** logs/APM, cache, export, email, chat, warehouse, search index, backup, DLQ.
5. **Đánh giá tác động C/I/A và nghĩa vụ:** loại dữ liệu, phạm vi, khả năng liên kết, pháp nhân.
6. **Phối hợp owner và chức năng có thẩm quyền:** Data owner, Security, Privacy/Legal, custodian.
7. **Xử lý secrets:** nếu credential thật có nguy cơ lộ, đánh giá revoke/rotate theo incident procedure.
8. **Sửa nguyên nhân:** missing label, policy combining, stale cache, omitted PEP, direct SQL hoặc serializer leak.
9. **Correction downstream:** xóa/hạn chế bản sao khi có thể, yêu cầu recipient xử lý theo điều kiện.
10. **Verify:** test negative/positive, audit effective rights và tình trạng dữ liệu ở sink.
11. **Postmortem:** bổ sung policy tests, CI trigger, metadata owner và monitoring.

**Đổi nhãn từ Internal lên Restricted không tự làm những người đã tải file quên nội dung**. Báo cáo phải phân biệt phần có bằng chứng khắc phục và phần chưa xác minh.

## 38. Tình huống xuyên suốt: hệ thống giao hàng nhiều tenant

Giả sử doanh nghiệp có nhiều merchant. Một bảng orders chứa:

~~~text
order_ref            INTERNAL
delivery_status      INTERNAL
recipient_phone      CONFIDENTIAL
shipping_address     CONFIDENTIAL
order_total          CONFIDENTIAL (theo rubric minh họa)
payment_secret       RESTRICTED
customer_free_text   UNKNOWN_PENDING_REVIEW
~~~

### 38.1. Người dùng A — Support

- Role CUSTOMER_SUPPORT, clearance Confidential.
- Tenant MERCHANT-07.
- Có active ticket cho ORD-2048.
- Purpose HANDLE_ASSIGNED_TICKET.
- Request VIEW trên portal được quản lý.

PDP/PEP cho order_ref, status, masked_phone và từ chối payment_secret. Một yêu cầu sang đơn tenant khác bị deny toàn record.

### 38.2. Người dùng B — Delivery operator

- Role DELIVERY_OPERATOR, clearance Confidential.
- Được phân công vận đơn ORD-2048 đang active.
- Purpose FULFILL_ASSIGNED_DELIVERY.
- Channel APPROVED_DELIVERY_PORTAL.

Khi cần giao hàng, có thể được xem tên/phone/address bản rõ trong scope cụ thể; không được xem payment_secret, bulk export hoặc hồ sơ giao dịch khác. Khi hết assignment, quyền bị thu hồi.

### 38.3. Người dùng C — Analyst

- Role APPROVED_OPERATIONS_ANALYST.
- Purpose DELIVERY_PERFORMANCE_REPORTING.
- Chỉ cần ngày, vùng và số lượng/tỷ lệ giao.

Cung cấp data mart/aggregate được kiểm tra nhóm nhỏ thay vì raw contact. Không cho underlying raw drill-down nếu thiếu quyền riêng.

### 38.4. Người dùng D — Platform administrator

Admin có thể quản trị cluster hoặc backup. Không mặc định có purpose xem raw contact qua API support. Nếu sự cố cần truy cập đặc biệt, dùng workflow break-glass được phê duyệt và audit.

### 38.5. Ba tầng bắt buộc cùng đúng

| Tầng | Điều phải đúng | Nếu sai |
|---|---|---|
| **Record** | Tenant và assignment | Rò thông tin đơn của người khác |
| **Field** | Nhãn, purpose và output profile | Trả field ngoài nhu cầu |
| **Operation/channel** | READ/MASK/EXPORT, recipient và time | Tạo bản sao hoặc truyền ra đích trái quyền |

Một clearance Confidential chỉ giải quyết **một phần điều kiện**.

## 39. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Clearance đủ thì đọc mọi record cùng nhãn | Cross-tenant/need-to-know violation | Kiểm tra record/assignment/purpose |
| Role=ADMIN tự bỏ kiểm soát | Quyền tập trung, dễ lạm dụng | SoD, admin boundary, break-glass |
| Label từ request client | Label spoofing | Catalog/record metadata authoritative |
| Missing label → Public | Rò field chưa phân loại | Unknown/deny/review |
| Nhãn tạo thứ tự đơn giản cho mọi tag | Đọc chéo compartment | Compartment policy riêng |
| Confidential được READ nghĩa được EXPORT | Copy lượng lớn không cần | Action-specific policy |
| UI ẩn field, API vẫn trả raw | Dữ liệu đã tới client | Server-side PEP + DTO |
| Chỉ áp PDP trên một controller | Batch/GraphQL/export bypass | Enforcement coverage nhiều paths |
| PDP Permit nhưng PEP không thực thi MASK | Lộ bản rõ | Obligation verification |
| Cho filter/sort trên field ẩn | Suy dữ liệu gián tiếp | Action-level authorization |
| SELECT * rồi xóa vài field | Overfetch vào bộ nhớ/log/cache | Projection ở nguồn |
| Cache Permit không hết hạn | Quyền đã thu hồi vẫn có hiệu lực | TTL/invalidation/revalidation |
| Data analyst tự hạ label report | Declassification sai thẩm quyền | Output assessment + approval |
| Hạ nhãn nguồn để chia sẻ | Mở quyền toàn bộ dataset | Controlled projection/share |
| Classifier chắc chắn = nhãn đúng | False negatives bị công bố | Review/uncertainty/default deny |
| Dùng hashing làm dữ liệu vô danh | Linkability, mapping còn tồn | Đánh giá output/recipient |
| Topic nội bộ được phát full entity | Mọi consumer có dữ liệu thừa | Event schema tối thiểu |
| RAG lọc sau khi đưa vào LLM | Model đã nhận dữ liệu trái quyền | ACL trước retrieval/context |
| Policy test pass là tất cả path an toàn | Có thể thiếu PEP | E2E sink/export/GraphQL tests |
| Log attribute map có raw phone | Audit thành kênh rò | Metadata-only audit |
| Dùng retention từ label tự động | Giữ thừa/xóa sai nghĩa vụ | Lifecycle theo purpose |
| Thu hồi ACL coi là xóa | File/download/backup còn | Lineage và copy tracking |
| Restore ACL cũ | Mở quyền đã bị thu hồi | Revalidate after restore |
| Mass assignment vào entity | Bypass field UPDATE rules | Input DTO, allowlist, validation |
| JIT không có expiry | Quyền tạm thành thường trực | Scope, TTL, approval/audit |

## 40. Bài tập tình huống

### Tình huống A — Clearance đủ, tenant sai

Một nhân viên support có clearance Confidential. Người này đổi order ID trong URL sang đơn thuộc merchant khác và API trả recipient_phone masked.

**Câu hỏi:** Vì sao vẫn sai?

**Gợi ý:** Clearance và masking không thay tenant/record authorization. Sai tenant phải deny toàn bản ghi, không tiết lộ sự tồn tại hoặc một phần dữ liệu.

### Tình huống B — Compartment khác nhau

Người dùng có clearance Restricted ở HR. Một file Restricted thuộc compartment PAYMENTS được chia sẻ bằng link mà người đó truy cập được.

**Câu hỏi:** ABAC cần thêm gì?

**Gợi ý:** Compartment membership, need-to-know, purpose, recipient/link permissions và kiểm tra effective ACL; Restricted level không đủ.

### Tình huống C — Label do client gửi

Mobile app gửi resource_label=INTERNAL cùng request tải payment report. API tin label đó dù catalog ghi RESTRICTED.

**Câu hỏi:** Lỗi ở đâu?

**Gợi ý:** Trust boundary. Resource label authoritative phải lấy từ catalog/record metadata do server kiểm soát, không tin giá trị client.

### Tình huống D — Masking là obligation nhưng PEP bỏ qua

PDP trả PermitWithObligations(MASK_LAST_4), service không kiểm tra obligation rồi serialize raw entity.

**Câu hỏi:** Sửa ở thành phần nào?

**Gợi ý:** PEP phải chọn query/DTO, thực thi mask, validate output, và deny/fail-safe nếu không thể hoàn thành obligation.

### Tình huống E — Filter theo trường ẩn

Một dashboard không hiển thị risk_score nhưng cho filter risk_score > 90 và COUNT kết quả.

**Câu hỏi:** Quyền READ đã đủ chưa?

**Gợi ý:** Không. FILTER/COUNT là operations có thể tiết lộ thông tin; cần policy riêng và inference review.

### Tình huống F — Nhãn mới khi schema thay đổi

Bảng orders thêm identity_document. API trả entity trực tiếp nên field này xuất hiện dù PDP chỉ biết các field cũ.

**Câu hỏi:** Cần phòng vệ gì?

**Gợi ý:** Deny unlisted fields, DTO/field allowlist, schema diff review, versioned labels và E2E API tests.

### Tình huống G — Group có guest

Một file Confidential chia sẻ với nhóm “Operations”. Sau đó nhóm được thêm guest, nhưng ACL file không đổi.

**Câu hỏi:** Quyết định share có còn tương đương?

**Gợi ý:** Effective recipients đã đổi. Cần group membership drift monitoring, review và thu hồi/thu hẹp quyền tùy policy.

### Tình huống H — RAG nhiều tenant

Chatbot lấy 30 tài liệu từ vector index, trong đó có một tài liệu tenant khác; nó đưa cả 30 vào LLM rồi xóa citation không hợp lệ khi trả lời.

**Câu hỏi:** ABAC nên áp ở đâu?

**Gợi ý:** ACL/tenant/label trước retrieval và trước context assembly; kiểm tra lại quyền doc, tool và output. Lọc citation cuối không thu hồi nội dung model đã thấy.

### Tình huống I — Export từ người có quyền xem

Support agent có active ticket hợp lệ, dùng API export tải danh sách số điện thoại của toàn merchant.

**Câu hỏi:** Điều kiện nào thiếu?

**Gợi ý:** Export là action riêng, cần volume/purpose/recipient/record scope/approval và retention. VIEW một số đơn không cấp quyền bulk.

### Tình huống J — Dữ liệu đã xóa quay lại

Một data engineer rebuild search index bằng event archive cũ, làm xuất hiện record đã xóa theo quy trình hợp lệ.

**Câu hỏi:** ABAC và lifecycle phải phối hợp ra sao?

**Gợi ý:** Revalidate deletion state và retention khi replay; áp label/quyền hiện hành trước khi index và công bố.

### Tình huống K — Policy service không trả lời

PDP timeout, developer đề nghị “tạm cho qua nếu role là ADMIN” để không ảnh hưởng vận hành.

**Câu hỏi:** Có phù hợp fail-safe không?

**Gợi ý:** Không mặc định. Cần degraded mode được phê duyệt, thường deny/hold hoặc cached scoped decision còn hiệu lực, không mở raw không xác minh.

### Tình huống L — Báo cáo đã tổng hợp

Analyst tạo số lượng đơn theo khu vực rất nhỏ và tự đổi label xuống Public vì đã xóa số điện thoại.

**Câu hỏi:** Declassification nên diễn ra thế nào?

**Gợi ý:** Đánh giá output thực, nhóm nhỏ, linkability, purpose, recipients, C/I/A và approver; nguồn vẫn giữ nhãn gốc.

## 41. Checklist triển khai ABAC theo label

### 41.1. Governance và metadata

- [ ] Có taxonomy nhãn được duyệt, định nghĩa mức và compartments.
- [ ] Có inventory/owner của các asset và critical fields.
- [ ] Có label, source, version, effective label và trạng thái Unknown.
- [ ] C/I/A và obligation tags được đánh giá riêng.
- [ ] Có quy trình thay đổi/hạ nhãn với approval và evidence.
- [ ] Derived datasets và exports có lineage và output label review.
- [ ] Role, clearance, purpose và assignment lấy từ nguồn đáng tin.
- [ ] Có policy version, owner, reviewer và change triggers.

### 41.2. Authorization và enforcement

- [ ] PDP quyết định theo subject/resource/action/environment/recipient/purpose.
- [ ] Record scope kiểm tra tenant, owner, active assignment/relationship.
- [ ] Field scope kiểm tra classification, compartments và need-to-know.
- [ ] Quyền READ/UPDATE/SEARCH/FILTER/SORT/EXPORT/SHARE/UNMASK tách biệt.
- [ ] Không dùng label thấp hoặc role cao làm quyền toàn cục.
- [ ] PEP có ở API, query, export, GraphQL, BI và event paths liên quan.
- [ ] Obligations như MASK/OMIT/AUDIT được PEP thực thi và kiểm chứng.
- [ ] Unknown/NotApplicable/Indeterminate không tự thành Permit.
- [ ] Không tin client header về role, label, purpose hoặc tenant.
- [ ] DTO và input schema dùng allowlist; không map raw entity tự do.
- [ ] Có kiểm soát mass assignment và broken object/property-level authorization.
- [ ] Search/filter/count không làm lộ field ẩn ngoài quyền.
- [ ] Có break-glass/JIT scope, expiry, audit và hậu kiểm khi cần.

### 41.3. Vận hành và vòng đời

- [ ] Cache xét principal/tenant/profile/policy version và revocation.
- [ ] Quyền thay đổi khi group/assignment/label thay đổi được đánh giá lại.
- [ ] Audit ghi metadata cần thiết, không raw secrets/personal data.
- [ ] Logs/APM/CI không bypass masking hoặc tạo bản sao không được phép.
- [ ] Event/webhook chỉ gửi fields consumer thực sự cần và được phép.
- [ ] AI/RAG áp ACL/label trước retrieval/model context.
- [ ] Quarantine, search index, BI, export và test copies có nhãn/quyền tương ứng.
- [ ] Retention và deletion theo mục đích/nghĩa vụ, không suy từ clearance.
- [ ] Replay/restore tái áp xóa, nhãn và quyền hiện hành.
- [ ] Có monitoring PDP/PIP failures, unmask, export và drift.
- [ ] Có test unit PDP, integration PEP, E2E và negative scenarios.
- [ ] Có quy trình phản ứng sự cố khi label sai hoặc policy bị bypass.

---

**Điểm cần ghi nhớ:** **ABAC theo label** sử dụng **classification label như một thuộc tính trong quyết định cấp quyền**, kết hợp với **clearance, compartments, role, tenant, record relationship, purpose, action, recipient và ngữ cảnh**. Nhãn không phải quyền; clearance đủ không đồng nghĩa need-to-know; role cao không vượt tenant; việc ẩn field ở UI không ngăn dữ liệu đã đi qua API. Hệ thống phải có **PDP/PIP/PAP/PEP đáng tin, default deny, field/row projection, obligations được thực thi và kiểm thử trên mọi đường phát hành**, cùng governance cho label changes và emergency access. Quyền truy cập chỉ là một phần vòng đời: log, index, export, backup, AI provider và các bản sao downstream vẫn phải được quản lý bằng **classification, minimization, retention và deletion**.

