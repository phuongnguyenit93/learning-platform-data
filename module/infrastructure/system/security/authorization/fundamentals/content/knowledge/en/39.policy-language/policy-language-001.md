# Rule và condition: Viết quy tắc và điều kiện trong policy language

## 1. Rule và condition giải quyết vấn đề gì?

Trong hệ thống phân quyền, việc một người dùng đã đăng nhập không đồng nghĩa người đó được phép thực hiện mọi hành động. Mỗi quyết định cần xét **chủ thể (subject)**, **hành động (action)**, **tài nguyên (resource)** và **ngữ cảnh (context)**.

Ví dụ, An thuộc tenant Acme, giữ role `EDITOR` và muốn sửa tài liệu `doc-41`. Chính sách có thể yêu cầu tài liệu nằm trong tenant Acme, An còn membership, tài liệu đang là bản nháp, An là chủ sở hữu hoặc có ACL sửa và tài khoản An không bị khóa. Chỉ kiểm tra role `EDITOR` là không đủ.

Một mô hình tổng quát:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY | ERROR
~~~

**Policy language** là cách diễn đạt các quyết định này bằng cấu trúc có thể đọc, kiểm tra, đánh phiên bản và thực thi nhất quán. Hai khái niệm trung tâm:

- **Rule (quy tắc):** mô tả khi nào một trường hợp được cho phép hoặc từ chối, thường có phạm vi áp dụng, hiệu lực (`allow` hoặc `deny`) và một điều kiện.
- **Condition (điều kiện):** biểu thức logic dựa trên dữ liệu của subject, action, resource và context, xác định rule có phù hợp tình huống hiện tại hay không.

Bài học thuộc chương **Policy language** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, kết nối RBAC, ABAC, quyền cấp đối tượng, tenant, thực thi quyền tại server, quản lý policy, kiểm toán và kiểm thử các lỗ hổng truy cập.

**Mục tiêu học tập:** Phân biệt policy/rule/condition; sử dụng toán tử logic và so sánh an toàn; phối hợp RBAC, ABAC, ACL, tenant; hiểu `default deny` và cơ chế kết hợp nhiều rule; xử lý thuộc tính thiếu và lỗi PDP; thiết kế policy có version, audit và bộ kiểm thử.

## 2. Policy, rule, target, effect và condition

Một **policy** là tập hợp các rule có chung phạm vi và ngữ nghĩa. Mỗi rule thường gồm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Policy ID | Định danh bộ chính sách | `document-access` |
| Rule ID | Định danh quy tắc để test và audit | `ALLOW_READ_SHARED` |
| Target | Loại tài nguyên và hành động cần áp dụng | `document.read` trên `document` |
| Effect | Kết luận nếu rule phù hợp và condition đúng | `allow` hoặc `deny` |
| Condition | Biểu thức kiểm tra dữ kiện đáng tin cậy | Cùng tenant và có quyền đọc |
| Combining algorithm | Cách kết hợp kết quả của các rule | `deny-overrides` |
| Default | Kết quả khi không có rule cho phép | `deny` |
| Metadata | Version, owner, ticket và thời điểm có hiệu lực | `v12`, `SEC-42` |

Mô hình đánh giá một rule:

~~~text
Nếu target không phù hợp:
  NOT_APPLICABLE

Nếu target phù hợp và condition = TRUE:
  Trả effect của rule (ALLOW hoặc DENY)

Nếu target phù hợp và condition = FALSE:
  NOT_APPLICABLE

Nếu dữ kiện bắt buộc thiếu, sai kiểu hoặc PDP/PIP bị lỗi:
  ERROR / INDETERMINATE
~~~

Lưu ý, một rule `allow` không phù hợp **không tự tạo DENY cuối cùng** nếu policy còn các rule khác có thể cho phép. Quyết định cuối phải dựa vào cơ chế kết hợp và default. Đồng thời, một engine cụ thể có thể dùng những trạng thái chi tiết hơn; cần đặc tả ngữ nghĩa trước khi sử dụng.

## 3. Rule khác permission, role và condition

**Permission** mô tả khả năng như `document.read` hoặc `payment.approve`. **Role** gom những permission, ví dụ `VIEWER` hoặc `FINANCE_APPROVER`. **Rule** là cấu trúc quyết định có áp dụng permission vào tình huống cụ thể hay không. **Condition** chỉ là phần biểu thức bên trong rule.

Ví dụ cùng một permission `document.read`:

~~~text
RBAC:
  "document.read" in subject.effective_permissions

ABAC:
  subject.clearance_rank >= document.classification_rank

ACL cấp đối tượng:
  subject.id in document.acl.reader_ids

Tenant:
  activeMembership(subject, document.tenant_id)

Rule tổng hợp:
  allowRead =
      activeMembership
      AND sameTenant
      AND clearanceSufficient
      AND (
          roleAllows("document.read")
          OR subject.id == document.owner_id
          OR hasObjectGrant("read")
      )
~~~

Rule tổng hợp trên **chủ ý** cho owner hoặc grant ACL quyền đọc ngay cả khi role không cho phép. Nếu chính sách nghiệp vụ yêu cầu role permission là điều kiện bắt buộc, phải đặt nó **ngoài nhóm OR**:

~~~text
allowRead =
    activeMembership
    AND sameTenant
    AND roleAllows("document.read")
    AND (
        isOwner
        OR document.visibility == "TENANT"
        OR hasObjectGrant("read")
    )
~~~

Chỉ thay vị trí ngoặc có thể mở hoặc thu hẹp quyền đáng kể. Cần review rule như một phần logic bảo mật, không chỉ một chuỗi cấu hình.

## 4. Subject, action, resource và context là dữ kiện chính sách

| Nhóm dữ kiện | Ví dụ | Nguồn có thẩm quyền |
| --- | --- | --- |
| Subject | `id`, `roles`, `groups`, `clearance_rank`, `account_state` | Auth service, directory, IAM, PIP |
| Action | `document.read`, `document.update`, `role.grant` | Tên action do server/handler định nghĩa |
| Resource | `id`, `tenant_id`, `owner_id`, `state`, `classification`, `acl` | Database/repository của đối tượng |
| Context | `verified_tenant`, `request_time`, `device_trust`, `session_assurance` | Ngữ cảnh do server xác minh |

Không tin `userId`, `isOwner`, `isAdmin`, `role`, `tenantId` hoặc `approvalLimit` do client tự gửi. Server có thể nhận những giá trị này như **ý định** của request, nhưng phải đối chiếu với nguồn quyền trước khi đưa vào PDP.

~~~text
Request JSON:
  tenantId: "tenant-beta"
  role: "ADMIN"
  isOwner: true

PDP facts đáng tin cậy:
  subject.id         = lấy từ phiên/token đã xác minh
  subject.roles      = lấy từ membership/role mapping hiện hành
  resource.tenant_id = lấy từ resource repository
  resource.owner_id  = lấy từ resource repository
  action             = lấy từ endpoint/service thực thi
~~~

Nếu một thuộc tính cần được tra cứu từ PIP nhưng PIP đang lỗi, không được xem dữ liệu client cung cấp là fallback tin cậy. Một policy engine phải biết nguồn dữ kiện và mức độ mới cần thiết của từng condition.

## 5. Toán tử logic: AND, OR, NOT

Những toán tử phổ biến:

| Biểu thức | Ngữ nghĩa | Ví dụ |
| --- | --- | --- |
| `AND` hoặc `all` | Tất cả điều kiện đúng | Membership active **và** cùng tenant |
| `OR` hoặc `any` | Ít nhất một điều kiện đúng | Owner **hoặc** được chia sẻ qua ACL |
| `NOT` | Phủ định một điều kiện | Không ở trạng thái blocked |
| `eq` / `ne` | Bằng / khác nhau theo kiểu | Tenant của subject bằng tenant resource |
| `in` / `contains` | Phần tử nằm trong tập hợp | Permission nằm trong tập permissions |
| `gte` / `lte` | So sánh thứ tự | Clearance đủ cao; số tiền trong hạn mức |
| `before` / `after` | So sánh thời gian | Grant còn hạn |

Lỗi về thứ tự ưu tiên:

~~~text
allow = isOwner OR isEditor AND sameTenant
~~~

Thông thường biểu thức này được hiểu là:

~~~text
allow = isOwner OR (isEditor AND sameTenant)
~~~

Nếu `isOwner` đúng trên object của tenant Beta, người dùng Acme có thể được cấp quyền vượt tenant. Ý định chính xác phải là:

~~~text
allow = sameTenant AND (isOwner OR isEditor)
~~~

**Nguyên tắc:** đặt điều kiện bắt buộc như cùng tenant, membership active, account active và mức phân loại bên ngoài những nhánh `OR` có thể bypass chúng.

### Phủ định và dữ kiện thiếu

Một rule như `NOT subject.isSuspended` dễ sai nếu `isSuspended` không có hoặc null, đặc biệt khi engine coi missing như false. Ưu tiên viết:

~~~text
subject.account_state == "ACTIVE"
AND subject.membership_state == "ACTIVE"
~~~

và coi dữ liệu bắt buộc thiếu/sai kiểu là lỗi đánh giá, thay vì mặc định nó sẽ được cho phép.

## 6. So sánh phải tuân theo kiểu dữ liệu

Một policy language không thể xem mọi dữ liệu là chuỗi:

- `"100" > "20"` có thể cho kết quả ngược khi so lexicographic.
- Thứ tự chữ cái `HIGH` và `MEDIUM` không phải thứ tự mức nhạy cảm.
- `"ADMIN"` xuất hiện như substring trong `"NOT_ADMIN"` không chứng minh có role ADMIN.
- `null`, chuỗi rỗng, mảng rỗng và field không tồn tại không đồng nghĩa.
- So sánh số tiền khác đơn vị tiền tệ hoặc khác đơn vị nhỏ nhất có thể tạo quyết định sai.
- Timestamp lấy từ client không có cùng mức tin cậy với thời gian phía server.

Ví dụ với hạn mức:

~~~text
payment.amount_minor_units = 25000000
payment.currency = "VND"
approver.limit_minor_units = 50000000
approver.limit_currency = "VND"

allow =
    payment.amount_minor_units > 0
    AND payment.currency == approver.limit_currency
    AND payment.amount_minor_units <= approver.limit_minor_units
~~~

Nên biểu diễn tiền bằng số nguyên theo đơn vị nhỏ nhất thích hợp và quy định cách chuyển đổi tiền tệ nếu cần. Mức độ phân loại có thể dùng rank số được ánh xạ rõ, ví dụ PUBLIC=0, INTERNAL=1, CONFIDENTIAL=2, RESTRICTED=3. Không so sánh trực tiếp string label.

Một DSL tốt có type checker, schema validator, quy định giá trị mặc định và cách xử lý các toán tử được hỗ trợ. Không cho thực thi biểu thức hoặc code tùy ý từ client trong condition.

## 7. Ví dụ DSL: rule và condition cho tài liệu

Đoạn YAML sau là **DSL minh họa riêng cho bài học**, không phải cú pháp chuẩn của OPA, Cedar hoặc ngôn ngữ policy cụ thể. Theo quy ước, chuỗi có tiền tố `$` tham chiếu vào dữ kiện đã được server xác minh. Chuỗi không có tiền tố là literal. Engine chỉ cho phép các toán tử đã đăng ký và kiểm tra kiểu.

~~~yaml
policy_id: document-access
version: v12
scope: tenant
combining: deny-overrides
default: deny

rules:
  - id: DENY_CROSS_TENANT
    effect: deny
    target:
      resource_types: [document]
      actions: [document.read, document.update]
    when:
      ne: ["$subject.active_tenant_id", "$resource.tenant_id"]

  - id: DENY_INACTIVE_ACCOUNT
    effect: deny
    target:
      resource_types: [document]
      actions: [document.read, document.update]
    when:
      ne: ["$subject.account_state", ACTIVE]

  - id: ALLOW_DOCUMENT_READ
    effect: allow
    target:
      resource_types: [document]
      actions: [document.read]
    when:
      all:
        - eq: ["$subject.active_tenant_id", "$resource.tenant_id"]
        - eq: ["$subject.membership_state", ACTIVE]
        - eq: ["$subject.account_state", ACTIVE]
        - gte: ["$subject.clearance_rank", "$resource.classification_rank"]
        - any:
            - contains: ["$subject.effective_permissions", document.read]
            - eq: ["$resource.owner_id", "$subject.id"]
            - contains: ["$resource.acl_reader_ids", "$subject.id"]

  - id: ALLOW_UPDATE_DRAFT
    effect: allow
    target:
      resource_types: [document]
      actions: [document.update]
    when:
      all:
        - eq: ["$subject.active_tenant_id", "$resource.tenant_id"]
        - eq: ["$subject.membership_state", ACTIVE]
        - eq: ["$subject.account_state", ACTIVE]
        - contains: ["$subject.effective_permissions", document.update]
        - eq: ["$resource.state", DRAFT]
        - any:
            - eq: ["$resource.owner_id", "$subject.id"]
            - contains: ["$resource.acl_editor_ids", "$subject.id"]
~~~

Cách hiểu:

1. Rule `DENY_CROSS_TENANT` chặn rõ ràng các request sai tenant.
2. Rule `DENY_INACTIVE_ACCOUNT` chặn tài khoản không ở trạng thái ACTIVE.
3. Đọc tài liệu yêu cầu cùng tenant, membership hợp lệ, account active và clearance đủ; quyền đọc có thể đến từ role permission, owner hoặc ACL.
4. Sửa tài liệu yêu cầu permission `document.update`, bản nháp và owner/ACL editor.
5. Không rule nào cho phép thì áp dụng `default: deny`.
6. Nếu deny rule và allow rule cùng phù hợp thì `deny-overrides` chọn DENY.

Trong production, **điều kiện tenant phải dựa vào active membership được kiểm chứng**, không chỉ so hai chuỗi tenant. Hệ thống có nhiều tenant cho một user cần xác minh tenant hiện hành thực sự thuộc danh sách membership còn hiệu lực.

Nếu nghiệp vụ bắt buộc có `document.read` theo role, hãy chuyển điều kiện permission ra ngoài nhóm `any`, và chỉ dùng `any` cho owner/ACL/visibility. Việc ownership tự cấp quyền hay không là một phần của hợp đồng phân quyền cần được chấp thuận.

## 8. Điều kiện với nhiều rule: cách kết hợp kết quả

Khi các rule cùng áp dụng, kết quả cuối phụ thuộc thuật toán:

| Chiến lược | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| Deny-overrides | Explicit DENY thắng ALLOW | Cần tránh rule deny quá rộng |
| Permit-overrides | Một ALLOW có thể thắng DENY theo engine | Có nguy cơ mở quyền ngoài ý định |
| First-applicable | Kết quả của rule đầu tiên phù hợp | Thứ tự rule thành yếu tố bảo mật |
| Only-one-applicable | Chỉ một rule được phù hợp | Nhiều rule match có thể là lỗi |
| Custom | Logic nghiệp vụ riêng | Phải đặc tả chính xác và test đầy đủ |

Trong ví dụ trên:

~~~text
if explicit_DENY_matches:
    return DENY
else if at_least_one_ALLOW_matches:
    return ALLOW
else:
    return DENY
~~~

Cách diễn đạt này giả định các condition đều đã được đánh giá đầy đủ. Với lỗi/thuộc tính không xác định, cần ngữ nghĩa bổ sung, không mặc định rằng một ALLOW khác được phép bỏ qua lỗi xác minh một deny condition.

Ví dụ:

~~~text
Rule A: ALLOW khi role=EDITOR và document.state=DRAFT
Rule B: DENY khi document.locked=true

Tình huống A và B cùng đúng:
  deny-overrides      -> DENY
  first-applicable A -> ALLOW (nguy hiểm nếu chưa chủ ý)
~~~

Vì vậy, **thứ tự rule** không nên âm thầm quyết định quyền nếu đặc tả của hệ thống mong muốn deny-overrides.

## 9. Missing attribute, lỗi kiểu và indeterminate

Condition cần có ít nhất ba trạng thái phân biệt:

- **TRUE:** biểu thức đã được đánh giá hợp lệ và đúng.
- **FALSE:** biểu thức đã được đánh giá hợp lệ và sai.
- **ERROR/INDETERMINATE:** giá trị cần thiết không có, sai kiểu, PIP timeout hoặc engine không đánh giá được.

Giả sử rule yêu cầu `subject.clearance_rank >= resource.classification_rank`. Nếu resource chưa có classification vì dữ liệu migration lỗi, không được giả sử classification=0 rồi cấp quyền.

Một thuật toán bảo thủ có thể là:

~~~text
evaluate(policy, trustedInput):
    if required facts missing or invalid:
        return ERROR

    foundAllow = false
    for rule in applicableTargets(policy.rules):
        result = evaluateCondition(rule.when, trustedInput)

        if result == ERROR:
            return ERROR

        if result == TRUE and rule.effect == DENY:
            return DENY

        if result == TRUE and rule.effect == ALLOW:
            foundAllow = true

    return ALLOW if foundAllow else DENY
~~~

Đây là **ngữ nghĩa minh họa cho một DSL đơn giản**. Các engine thực tế có thể có nhiều trạng thái indeterminate hoặc cách kết hợp khác. Trong mọi trường hợp, PEP không thực thi hành động khi kết quả là DENY hoặc ERROR; đây là nguyên tắc `fail closed`.

Lỗi policy service không nhất thiết phải được trả HTTP 403. Nếu hệ thống không thể đưa ra quyết định vì PDP hoặc PIP gặp lỗi, phản hồi 503/5xx chung phù hợp và ghi audit về sự cố thường rõ hơn việc giả thành policy DENY.

## 10. Tenant phải là ranh giới của mọi allow rule

Role `TENANT_ADMIN` trong Acme không tự động cấp quyền trên tài nguyên Beta hoặc policy toàn hệ thống. Điều kiện tenant phải được thực thi trên **mọi nhánh có thể ALLOW**, hoặc qua một guard bắt buộc trước khi đánh giá các rule khác.

Bất biến nên có:

~~~text
ALLOW request IMPLIES:
    authenticated(subject)
    AND activeMembership(subject, resource.tenant_id)
    AND resource.tenant_id == verifiedActiveTenant(request)
    AND authorizedFor(subject, action, resource, context)
~~~

Tránh dùng một flag `isAdmin` chung cho global admin, tenant admin và project admin. Thay vào đó, định nghĩa scope và action cụ thể như `tenant.user.manage` trên tenant Acme so với `platform.policy.publish` trên chính sách toàn hệ thống.

Nếu cần truy cập xuyên tenant để hỗ trợ khẩn cấp, hãy dùng policy chuyên biệt có phạm vi, hạn dùng, người phê duyệt, xác thực tăng cường và audit. Không chữa một lỗi tenant bằng cách cấp wildcard `tenant=*` không có kiểm soát.

## 11. Điều kiện ABAC và quyền cấp đối tượng trong giao dịch nhạy cảm

Hành động `payment.approve` có thể cần kiểm tra nhiều loại quyền đồng thời:

~~~text
canApprovePayment(subject, payment, context) =
    authenticated(subject)
    AND subject.account_state == ACTIVE
    AND activeMembership(subject, payment.tenant_id)
    AND "payment.approve" in subject.effective_permissions
    AND payment.approver_group_id in subject.group_ids
    AND subject.id != payment.created_by
    AND payment.state == PENDING_APPROVAL
    AND payment.amount_minor_units > 0
    AND payment.amount_minor_units <= subject.approval_limit_minor_units
    AND payment.currency == subject.approval_currency
    AND context.session_assurance >= payment.required_assurance
~~~

Giải thích:

- RBAC kiểm tra permission approve.
- ABAC xét hạn mức, trạng thái payment và mức bảo đảm của session.
- Group/object permission giới hạn payment mà approver được duyệt.
- Tenant tránh vượt phạm vi tổ chức.
- Maker-checker ngăn người tạo tự phê duyệt.

Xác thực tăng cường (step-up/MFA) **không tự cấp quyền**. Hoàn tất MFA chỉ thỏa một điều kiện; role, tenant, hạn mức và trạng thái vẫn phải được kiểm tra.

Với giao dịch quan trọng, approval cần gắn với phiên bản/digest của nội dung; quyền phải được đánh giá tại thời điểm thích hợp trước khi commit. Một quyết định ALLOW lúc khởi tạo không bảo đảm payment vẫn hợp lệ sau khi bị sửa.

## 12. Rule trên collection, search và resource đang được tạo

Không phải action nào cũng có object sẵn:

| Action | Resource cần kiểm tra | Cạm bẫy |
| --- | --- | --- |
| `document.create` | Tenant đích, folder/project cha, classification dự kiến | Tin owner/tenant do client tự khai |
| `document.list` | Collection và từng item được trả | Chỉ kiểm tra quyền list nhưng không lọc item |
| `document.search` | Collection, hit, snippet, facet/count | Tổng số kết quả làm lộ tài liệu bị cấm |
| `document.export` | Tập document, job và phạm vi xuất | Có quyền export collection nhưng không có quyền từng record |
| `role.assign` | Role được cấp, target user, tenant | Tenant admin tự cấp global privilege |
| `document.delete` | Object hiện tại cùng trạng thái và ACL | Quyết định cache stale sau khi ACL đổi |

Ví dụ tìm kiếm:

~~~text
canSearchCollection(subject, collection) = ...
canReadDocument(subject, document) = ...

visibleHits =
    search(collection)
    FILTER hit WHERE canReadDocument(subject, hit)

visibleTotal = count(visibleHits)
~~~

Trong production nên kết hợp **security pre-filter** theo tenant và visibility với kiểm tra bổ sung theo object khi cần, đồng thời chỉ tính count/facet/ranking trên kết quả được phép. Không để query phía client vượt bộ lọc tenant bắt buộc.

Với tạo mới, owner chưa có trong database; chính sách phải xét quyền tạo trong parent/scope rồi server gán owner và tenant theo quy tắc, không coi `ownerId` do client gửi là bằng chứng sở hữu.

## 13. PEP, PDP, PIP và điểm thực thi rule

Policy language chỉ an toàn nếu mọi hành động được kiểm soát ở phía server:

- **PEP (Policy Enforcement Point):** chặn hoặc cho phép action tại API/service/repository.
- **PDP (Policy Decision Point):** đánh giá rule/condition trên input đáng tin cậy.
- **PIP (Policy Information Point):** cung cấp role, membership, ACL, thuộc tính resource, phiên bản policy.
- **Policy administration:** nơi người có thẩm quyền đề xuất, kiểm thử, duyệt và publish policy.

~~~mermaid
flowchart TD
  A[Request đến server] --> B[Authentication và context]
  B --> C[Resolve tenant và resource]
  C --> D[PIP lấy role ACL attributes]
  D --> E[PDP chọn rule theo target và condition]
  E --> F{Decision}
  F -- ALLOW --> G[PEP thực thi]
  F -- DENY --> H[PEP từ chối]
  F -- ERROR --> I[PEP fail closed]
  G --> J[Audit kết quả]
  H --> J
  I --> J
~~~

Không để client gửi một kết quả `authorized=true` và server tin theo. Việc UI ẩn nút Delete cũng không thay thế kiểm tra `document.delete`. Nếu gateway đã kiểm tra quyền nhưng một job nền hoặc internal service có đường gọi bypass, vẫn có thể xảy ra lỗ hổng.

Một quyết định `document.read = ALLOW` không thể dùng làm quyền `document.export` hoặc `document.delete`. Cache decision cũng cần key theo action, resource và context.

## 14. Condition có thể trả thêm nghĩa vụ thực thi

Một số engine cho phép quyết định kèm **obligation** (nghĩa vụ bắt buộc) hoặc **advice** (gợi ý), ví dụ:

~~~text
decision: ALLOW
obligations:
  redact_fields: ["salary", "national_id"]
  audit_level: "HIGH"
~~~

Nếu một obligation bắt buộc phải che trường dữ liệu, PEP không được bỏ qua rồi trả nguyên object. Cần chỉ định rõ ai thực thi, bước nào trong pipeline, cách xử lý nếu không thể thực hiện và cách audit kết quả. Nếu engine không hỗ trợ obligations, nên dùng chính sách field-level access riêng hoặc bước hậu xử lý có contract rõ ràng.

Không nên dùng ALLOW đi kèm “lọc cho an toàn” nếu việc lọc đó chỉ là ý định mà không có code kiểm chứng thực thi.

## 15. Các lỗi rule và condition phổ biến

| Lỗi | Ví dụ | Tác hại |
| --- | --- | --- |
| OR vượt ranh giới tenant | `isOwner OR (hasRole AND sameTenant)` | Owner có thể truy cập tenant khác |
| Thiếu `default deny` | Không có rule match thì allow | Mở quyền với action mới chưa khai báo |
| Rule wildcard quá rộng | `action=*`, `resource=*` | Cho phép thao tác không được review |
| Role chung không có scope | `isAdmin` áp dụng mọi tenant | Vượt quyền tenant/global |
| Thuộc tính không tin cậy | `role` lấy từ request body | Client tự khai role |
| Logic phủ định sai | `NOT isSuspended` khi field thiếu | Missing value có thể thành allow |
| So sánh chuỗi thay vì số | `"100" > "20"` | Sai hạn mức |
| So role bằng substring | `contains("ADMIN")` | Nhầm `NOT_ADMIN` thành admin |
| Sai combining algorithm | Allow ở rule đầu thắng deny phía sau | Vượt rule chặn |
| Điều kiện không có type check | Clearance null, role list sai kiểu | Kết quả không dự đoán được |
| Chỉ kiểm tra ở UI | Ẩn nút Delete | Gọi API trực tiếp vẫn xóa được |
| Dùng ALLOW cũ sau khi quyền đổi | Cache không invalidated | Tiếp tục quyền đã thu hồi |

Đặc biệt, permission theo action nên dùng hằng số/enum có kiểm soát. Đừng viết rule một lần `admin=true` rồi áp dụng cho mọi yêu cầu, nhất là `role.grant`, `payment.approve`, `policy.publish` hoặc `audit.delete`.

## 16. Caching condition và phiên bản policy

Các điều kiện RBAC/ABAC/ACL có thể thay đổi trong khi cache còn hiệu lực:

- User bị thu hồi role hoặc rời tenant.
- Role definition đổi mapping permission.
- ACL, owner hoặc classification của resource đổi.
- Payment trạng thái nháp chuyển sang locked/cancelled.
- Policy version được cập nhật.
- Session assurance, risk score hoặc hạn step-up hết hiệu lực.

Một cache key logic nên bao phủ:

~~~text
fingerprint(
  verified_tenant,
  subject_id,
  action,
  resource_type,
  resource_id,
  membership_revision,
  role_definition_revision,
  policy_revision,
  resource_authz_revision,
  context_fingerprint
)
~~~

Nếu không thể biết revision của một dependency quan trọng, cân nhắc không cache quyết định đó. TTL là biện pháp quản lý thời gian sống nhưng **không đảm bảo thu hồi quyền tức thời**. Với hành động nhạy cảm, kiểm tra lại quyền tại commit theo chính sách nhất quán đã đặt ra.

Không nhúng token, email, ID nhạy cảm hoặc nội dung tài liệu vào raw cache key/metrics khi không cần thiết. Dùng fingerprint an toàn và hạn chế quyền truy cập kho cache.

## 17. Policy version, review và kiểm toán

Vì rule là code bảo mật, mọi thay đổi có tác động quyền cần được kiểm soát:

1. Tạo đề xuất với `policy_id`, `base_version`, lý do và người đề xuất.
2. Parse và validate syntax/schema/type, action và resource types có tồn tại.
3. Chạy unit test của predicate, decision test, integration test và impact analysis.
4. Phê duyệt độc lập cho rule nhạy cảm hoặc mở rộng quyền.
5. Tạo snapshot/bundle bất biến với digest, đánh version rõ.
6. Publish, rollout và xác nhận version đang chạy ở từng PDP/PEP.
7. Ghi audit cho thay đổi, approver, diff, scope tenant và thời điểm hiệu lực.
8. Khi rollback, tạo version và audit event mới; không xóa dấu vết version cũ.

Một log quyết định có cấu trúc:

~~~json
{
  "request_id": "req-811",
  "subject_ref": "subject-pseudo-17",
  "action": "document.update",
  "resource_ref": "document-pseudo-41",
  "tenant_ref": "tenant-acme",
  "policy_id": "document-access",
  "policy_version": "v12",
  "decision": "DENY",
  "reason_code": "DOCUMENT_NOT_EDITABLE",
  "outcome": "blocked"
}
~~~

`reason_code` chỉ nên đi vào log nội bộ được phân quyền. API có thể trả lỗi 403 chung, hoặc 404 khi cần che giấu sự tồn tại của tài nguyên. Không trả biểu thức policy bí mật, danh sách ACL hoặc token cho client.

Policy đã được approve chưa chắc đã được kích hoạt trên mọi node. Decision log cần ghi phiên bản **thực sự dùng tại thời điểm đánh giá** để điều tra chính xác.

## 18. Thiết kế DSL có khả năng kiểm thử và bảo trì

Một policy language dùng trong production nên có:

- **Grammar/schema cố định:** từ vựng rõ, phiên bản hợp đồng và thông báo lỗi phân tích cú pháp có ích.
- **Type checking:** enum, number, timestamp, money, set, ID, null/missing được xử lý tường minh.
- **Nguồn thuộc tính:** chỉ nhận input do PEP/PIP kiểm chứng, không tự chạy query hoặc code client cung cấp.
- **Tính xác định:** cùng snapshot input và policy version phải cho cùng quyết định; dữ kiện động được đưa vào context.
- **Giới hạn chi phí:** giới hạn độ sâu biểu thức, số phần tử list, regex, thời gian PIP và bước tính.
- **Rule ID và mô tả:** đủ để kiểm toán, review và liên kết test.
- **Lint/analyzer:** phát hiện rule không bao giờ áp dụng, trùng lặp, mâu thuẫn, wildcard nguy hiểm, thiếu tenant.
- **Kiểm thử hồi quy:** cùng tập request mẫu, so kết quả policy cũ và mới trước publish.
- **Cơ chế rollout:** canary/shadow evaluation có kiểm soát, theo dõi version và rollback.
- **Audit và monitoring:** đếm ALLOW/DENY/ERROR theo action và resource type, không lộ dữ liệu bí mật.

Một DSL quá linh hoạt có thể khó chứng minh an toàn. Ưu tiên toán tử giới hạn, input có schema và các điều kiện được kiểm thử hơn là cho policy thực thi code tùy ý.

## 19. Ma trận kiểm thử rule và condition

Tạo fixture hai tenant Acme/Beta, user viewer/editor, owner, tài liệu cùng tenant và tenant khác, ACL reader/editor, classification cao/thấp, trạng thái DRAFT/LOCKED và role bị thu hồi.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Viewer đọc tài liệu cùng tenant, đủ quyền và clearance | ALLOW |
| Editor Acme đọc tài liệu Beta | DENY |
| Owner ở tenant khác | DENY, ownership không vượt tenant |
| Account SUSPENDED nhưng có role ADMIN | DENY |
| Không rule nào phù hợp | DENY mặc định |
| Permission thiếu, không phải owner, không có ACL | DENY |
| Role không cho đọc nhưng ACL cho và policy hỗ trợ ACL độc lập | ALLOW nếu các guard khác đúng |
| Classification cao hơn clearance | DENY |
| Editor sửa DRAFT và có ACL editor | ALLOW |
| Editor sửa LOCKED | DENY |
| Allow rule và explicit deny cùng match | DENY trong deny-overrides |
| `clearance_rank` thiếu hoặc sai kiểu | ERROR, không thực thi |
| PIP timeout khi lấy membership | ERROR, fail closed |
| Token client tự gửi role ADMIN hoặc tenant Beta | Không thay đổi nguồn tin cậy |
| `NOT_ADMIN` được kiểm tra bằng phép set membership chuẩn | Không bị nhận nhầm ADMIN |
| Hạn mức nhập dạng chuỗi | Bị validation từ chối |
| Role bị thu hồi nhưng cache ALLOW chưa xóa | Không được dùng quyết định stale vượt yêu cầu |
| Payment approver cũng là người tạo | DENY theo maker-checker |
| Admin tenant Acme sửa global policy | DENY |
| Worker/export API bỏ qua PEP | Integration test phát hiện bypass |

Bất biến mẫu:

~~~text
assert ALLOW implies authenticated(subject)
assert ALLOW implies activeMembership(subject, resource.tenant_id)
assert ALLOW implies actionAuthorizedOnSpecificResource
assert ALLOW implies allMandatoryConditionsSatisfied
assert DENY_or_ERROR implies noSensitiveBusinessSideEffect
assert explicitDenyOverridesAllow_whenConfigured
assert missingRequiredAttribute_neverBecomesAllow
assert tenantAdmin_doesNotImply_globalAdmin
~~~

Đừng chỉ kiểm thử parser. Cần **unit test** cho predicate, **policy decision test** cho combining, **integration test** qua API thật và **concurrency test** khi resource/role thay đổi giữa lúc kiểm tra và commit.

## 20. Bài tập thực hành và checklist

**Bài tập:** Thiết kế policy cho `GET /documents/{id}` và `PATCH /documents/{id}`. Mỗi document có `tenant_id`, `owner_id`, `state`, `classification_rank`, `acl_readers` và `acl_editors`. User có role, membership tenant và clearance. Cho phép đọc nếu policy cấp quyền từ role/owner/ACL phù hợp; chỉ cho sửa khi có `document.update`, document là DRAFT và user là owner hoặc editor được cấp ACL.

Hãy thực hiện:

1. Định nghĩa target, effect, condition cho các rule đọc, sửa và explicit deny.
2. Áp dụng `default deny` và `deny-overrides`, viết rõ ngữ nghĩa với dữ kiện thiếu.
3. Đảm bảo tenant/membership/account active là guard không thể bypass qua OR.
4. Tạo schema kiểu cho permission list, ID, classification rank và document state.
5. Viết evaluator trả ALLOW/DENY/ERROR và PEP không thực thi khi kết quả khác ALLOW.
6. Chạy test cross-tenant, account suspended, ACL thiếu, owner tenant khác, classification, deny/allow xung đột và PIP timeout.
7. Thêm policy version, audit record và phương án invalidation cache khi role/ACL thay đổi.

**Checklist trước khi triển khai:**

- Rule có target chính xác theo action/resource/scope không?
- Có ranh giới tenant và membership trong mọi đường có thể ALLOW không?
- Phân biệt role, permission, ownership, ACL và thuộc tính ABAC đúng cách chưa?
- AND/OR/NOT có ngoặc hoặc cây biểu thức rõ ràng, không phụ thuộc trực giác?
- Field thiếu, null, sai kiểu, PIP/PDP timeout có fail closed?
- Hạn mức, thời gian, enum, membership set được so sánh đúng kiểu?
- Default deny và combining algorithm được định nghĩa bằng contract và test?
- Cache có đủ revision để tránh dùng kết quả khi role/ACL/policy thay đổi?
- Mọi endpoint, worker, export và service thực thi quyền tại server?
- Có version, review, audit, kiểm thử vượt tenant và rollback không?

**Ghi nhớ:** **Rule** mô tả trường hợp cho phép hoặc từ chối, còn **condition** quyết định khi nào trường hợp đó đúng trên dữ kiện có thẩm quyền. Một policy an toàn cần target đúng, toán tử logic chặt chẽ, kết hợp rule có đặc tả, mặc định từ chối, fail closed khi không đánh giá được và thực thi nhất quán tại server. RBAC, ABAC, ACL và tenant phải được kết nối trong quyết định theo subject–action–resource–context, đồng thời được kiểm thử, đánh phiên bản và kiểm toán.
