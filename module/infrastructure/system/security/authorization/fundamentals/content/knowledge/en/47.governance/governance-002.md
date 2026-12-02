# Permission owner: Người chịu trách nhiệm đối với quyền truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **permission owner** là ai, trách nhiệm của họ và vì sao “sở hữu quyền” không đồng nghĩa “có quyền sử dụng tài nguyên”.
2. Phân biệt permission owner với **resource/data owner**, role owner, policy owner, tenant administrator, người phê duyệt và đơn vị vận hành hệ thống IAM.
3. Xây dựng danh mục permission có owner rõ ràng, phạm vi theo **subject, action, resource, context**, mức rủi ro và vòng đời.
4. Thiết kế quy trình đề xuất, cấp, sửa, thu hồi và rà soát quyền có **phân tách trách nhiệm**, kiểm soát đặc quyền và lưu dấu vết.
5. Kiểm tra quyền tại server bằng RBAC, ABAC, ACL và tenant scope mà không nhầm việc phê duyệt quản trị với quyết định authorization thời gian chạy.
6. Định nghĩa cách chuyển giao owner, xử lý quyền không còn người chịu trách nhiệm, trường hợp khẩn cấp và kiểm thử governance.

## 1. Permission owner là gì?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, authentication xác minh **chủ thể là ai**; authorization kiểm tra chủ thể (`subject`) có thể thực hiện hành động (`action`) trên tài nguyên (`resource`) trong ngữ cảnh (`context`) nào. Ví dụ một người dùng đã đăng nhập vẫn không được phép đọc hóa đơn của tenant khác nếu thiếu grant, ACL hoặc điều kiện ABAC phù hợp.

**Permission owner** là **người hoặc vai trò chịu trách nhiệm về ý nghĩa nghiệp vụ, mức nhạy cảm, phạm vi cấp và vòng đời của một quyền** trong mô hình quản trị truy cập. Owner cần bảo đảm rằng quyền có định nghĩa rõ ràng, được cấp cho đúng đối tượng theo quy trình, được rà soát, thu hồi khi không còn cần và không âm thầm mở rộng.

Ví dụ:

- Permission: `invoice.export` — cho phép xuất dữ liệu hóa đơn trong một tenant theo điều kiện quy định.
- Permission owner: người phụ trách nghiệp vụ Billing, hiểu ai có nhu cầu xuất hóa đơn và dữ liệu nào nhạy cảm.
- Technical owner: nhóm xây dựng Billing API và thực thi PEP/PDP.
- Data/resource owner: người chịu trách nhiệm đối với bộ dữ liệu hóa đơn hoặc tài nguyên cụ thể.
- IAM/platform: nhóm vận hành cấp/thu hồi grant, giữ tính toàn vẹn của danh mục và audit.

**Một permission owner không tự động được `invoice.export`**, không tự động được xem mọi hóa đơn và không được bỏ qua kiểm tra tenant/resource. Trách nhiệm quản trị **khác với quyền truy cập ở runtime**.

### Vì sao cần một người chịu trách nhiệm?

Khi tổ chức có hàng trăm role, hàng nghìn permission và nhiều tenant, quyền “vô chủ” có thể dẫn tới:

- Không ai quyết định một permission mới có thực sự cần thiết không.
- Các role kế thừa quyền rất rộng nhưng không có người xét lại.
- Grant cấp tạm không được thu hồi vì không có ai theo dõi hạn sử dụng.
- Người vận hành IAM cấp quyền dựa vào yêu cầu “tôi cần admin” nhưng không có người xác nhận mục đích nghiệp vụ.
- Một thay đổi policy mở quyền xuất dữ liệu của tenant khác mà không được review ý nghĩa.
- Sau khi người tạo permission rời nhóm, không ai nhận trách nhiệm giải quyết lỗi hoặc chứng nhận lại quyền.

Permission ownership giúp đặt trách nhiệm ở đúng nơi, nhưng **không thay thế policy, enforcement hay audit**. Owner ký duyệt một yêu cầu không làm cho mọi request sau đó tự động hợp lệ: PEP vẫn phải kiểm tra subject, action, resource và context theo quyền hiện hành.

## 2. Phân biệt các loại owner và người phê duyệt

Từ “owner” có nhiều nghĩa dễ gây nhầm. Trong governance, phải định nghĩa chính xác mỗi vai trò:

| Vai trò | Chịu trách nhiệm chính | Không nên tự suy ra |
|---|---|---|
| **Permission owner** | Định nghĩa ý nghĩa, mục đích, phạm vi, rủi ro và vòng đời permission | Có quyền thực thi permission đó |
| **Role owner** | Quản lý tập permission gộp trong role và đối tượng nên nhận role | Được toàn quyền sửa mọi permission thuộc role |
| **Policy owner** | Chịu trách nhiệm quy tắc/phiên bản policy và tác động khi thay đổi | Có quyền triển khai không cần phê duyệt hoặc vượt guardrail |
| **Resource owner** | Chịu trách nhiệm một object/tài nguyên cụ thể và các quyền chia sẻ được ủy quyền | Được phép cấp mọi role cấp tenant |
| **Data owner** | Chịu trách nhiệm phân loại, sử dụng và bảo vệ tập dữ liệu | Mặc nhiên có quyền đọc toàn bộ dữ liệu nhạy cảm |
| **Tenant administrator** | Quản lý quyền trong tenant theo scope được cấp | Được tác động tenant khác hoặc thay policy toàn cục |
| **Grant approver** | Xem xét yêu cầu cấp quyền cụ thể theo tiêu chí được ủy quyền | Được tự cấp quyền cho mình nếu policy cấm |
| **IAM operator** | Thực hiện cấp/thu hồi kỹ thuật, duy trì dữ liệu grant và audit | Có thẩm quyền tự quyết mọi nhu cầu nghiệp vụ |
| **Security reviewer** | Đánh giá rủi ro, kiểm soát đặc quyền, separation of duties | Thay thế trách nhiệm nghiệp vụ của owner |
| **Application/technical owner** | Bảo đảm API, PDP/PEP, cache và policy được thực thi đúng | Tự mở rộng quyền mà không review nghiệp vụ |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ **nếu chính sách cho phép**, nhưng các thao tác nhạy cảm có thể cần phê duyệt độc lập. Quan trọng hơn chức danh là **quyền quyết định nào đã được giao, ở phạm vi nào và bằng chứng ủy quyền nằm ở đâu**.

### Hai khái niệm phải tách bạch

**Permission ownership (quản trị):** “Ai chịu trách nhiệm quyết định điều kiện và quy trình cấp quyền `invoice.export`?”

**Resource ownership (thuộc tính phân quyền):** “Ai là owner của hóa đơn `invoice-42` và ownership có tạo ra quyền `invoice.read` theo policy hiện hành hay không?”

Trong ABAC, `resource.owner_id == subject.id` có thể là điều kiện ALLOW. Điều này **không** nói rằng `subject.id` là **permission owner** của `invoice.read`. Trong cùng hệ thống, permission owner có thể thuộc đội Billing trong khi owner của từng hóa đơn là người dùng khác nhau.

## 3. Xác định permission theo hành động và phạm vi

Một permission chỉ có tên như `admin` hoặc `manage_all` rất khó review. Để phân quyền hiệu quả, cần đặc tả:

- **Action:** `invoice.read`, `invoice.export`, `document.share`, `tenant.role.assign`, `policy.publish`.
- **Resource type:** hóa đơn, tài liệu, membership, grant, policy bundle, tenant.
- **Scope:** global, organization, tenant, project, object; có quyền trực tiếp hay phải xét điều kiện?
- **Subject eligibility:** người dùng, nhóm/role, service account hoặc workflow nào có thể được xem xét cấp?
- **Context:** trạng thái resource, giờ, classification, approval, thời hạn grant, session risk và môi trường.
- **Sensitivity:** đọc dữ liệu phổ thông, xuất dữ liệu hàng loạt, cấp quyền quản trị, thay đổi policy, hành động không thể đảo ngược.
- **Dependencies:** policy global DENY, ACL/ABAC, approval, điều kiện chủ thể và nghĩa vụ audit.

Ví dụ:

| Permission ID | Resource/action | Scope | Mức nhạy cảm | Owner nghiệp vụ |
|---|---|---|---|---|
| `invoice.read` | Đọc nội dung hóa đơn | Cùng tenant và đối tượng được cấp | Trung bình/cao tùy dữ liệu | Billing |
| `invoice.export` | Xuất dữ liệu hóa đơn | Cùng tenant, hạn chế classification | Cao | Billing + Data owner liên quan |
| `document.share` | Gán ACL trên tài liệu | Đúng object, target và quyền ủy quyền | Cao | Collaboration |
| `tenant.role.assign` | Gán role trong tenant | Tenant và target role được ủy quyền | Rất cao | IAM/tenant governance |
| `policy.publish` | Kích hoạt policy version | Policy/environment được phê duyệt | Rất cao | Security policy governance |

Phân loại “trung bình/cao/rất cao” là **ví dụ**, phải theo risk framework của tổ chức. Một quyền đọc cũng có thể rất nhạy cảm khi dữ liệu là thông tin sức khỏe hoặc bí mật thương mại.

## 4. Permission catalog: danh mục có owner và metadata

Để tránh phân quyền theo truyền miệng, nên có **permission catalog** quản lý bằng quy trình có kiểm soát. Catalog không nhất thiết là một database riêng; có thể là policy-as-code, registry IAM hoặc hệ thống quản trị với metadata truy vết được.

Ví dụ manifest **minh họa**, không phải schema chuẩn của sản phẩm nào:

```yaml
permission_id: billing.invoice.export
display_name: Export invoices
description: "Xuất hóa đơn được phép trong tenant hiện hành"
action: invoice.export
resource_type: invoice
scope: tenant_and_object
risk_level: high
business_owner_role: billing-permission-owner
technical_owner_team: billing-platform
security_reviewer_role: security-authorization-reviewer
data_owner_domain: customer-billing
grant_eligibility:
  subject_types: [human_user, approved_service_account]
  allowed_tenant_scope: membership_required
approval_policy:
  business_approval: required
  independent_security_approval: for_privileged_or_bulk_export
  requester_cannot_self_approve: true
  ttl_required: true
runtime_requirements:
  server_side_pep: required
  object_authorization: required
  tenant_boundary: enforced
  missing_attributes: deny
audit:
  decisions: required
  grants_and_revocations: required
lifecycle:
  status: active
  review_frequency: "risk_based"
  next_owner_review: "2027-02-15"
  schema_revision: 3
```

Metadata của owner nên là **định danh ổn định của vai trò/nhóm**, có thể ánh xạ tới người đang chịu trách nhiệm qua hệ thống nhân sự/IAM. Không hardcode một email cá nhân vào hàng nghìn policy rồi để quyền vô chủ khi người đó chuyển nhóm. Việc chuyển từ owner role tới người thực tế vẫn phải có bằng chứng.

### Các trường tối thiểu nên quản lý

| Trường | Tại sao quan trọng |
|---|---|
| `permission_id` và version | Không đổi nghĩa permission âm thầm khi hệ thống đang dùng |
| Mô tả action/resource/scope | Cho reviewer hiểu năng lực thực sự |
| Business owner và technical owner | Xác định người chịu trách nhiệm nghiệp vụ và triển khai |
| Data owner / approver mapping | Đúng thẩm quyền với dữ liệu nhạy cảm |
| Risk/sensitivity | Xác định luồng phê duyệt, thời hạn, chu kỳ review |
| Eligibility/SoD rules | Ngăn cấp quyền cho principal không phù hợp hoặc xung đột nhiệm vụ |
| Grant TTL và revocation requirements | Giảm quyền tồn tại quá nhu cầu |
| PEP/policy references | Biết endpoint, worker nào phải kiểm quyền |
| Audit/test evidence | Chứng minh kiểm soát thực thi chứ không chỉ tồn tại trên giấy |
| Lifecycle status và next review | Phát hiện permission deprecated, orphan, quá hạn |

Catalog phải có **source of truth**, quyền sửa và log thay đổi. Một thay đổi owner hay scope rủi ro không được coi chỉ là chỉnh tài liệu: nó có thể đổi người có quyền phê duyệt và do đó làm đổi **đường cấp quyền**.

### Chủ sở hữu permission không nhất thiết là người duyệt từng grant

Owner thường chịu trách nhiệm **định nghĩa ai đủ điều kiện và ai được phép phê duyệt**. Trong tổ chức lớn, việc duyệt từng grant có thể được ủy quyền cho quản lý trực tiếp, data owner, tenant admin hoặc workflow tự động thỏa quy tắc. Phải ghi rõ:

- Loại grant nào cần người duyệt nào và có cần hai lớp phê duyệt không.
- Phạm vi ủy quyền của người duyệt (tenant, resource, role, mức rủi ro).
- Tình huống bắt buộc owner tham gia và tình huống có thể ủy quyền.
- Quy trình xử lý khi approver vắng mặt hoặc owner chưa được xác nhận.

**Không** áp dụng một quy tắc “chỉ permission owner được cấp quyền” cho mọi mô hình. Ngược lại, không được bỏ qua owner và data owner trong những thay đổi nhạy cảm nếu policy bắt buộc họ phê duyệt.

## 5. Ma trận RACI và phân tách trách nhiệm

**RACI** giúp làm rõ ai **thực hiện (Responsible)**, ai **chịu trách nhiệm cuối (Accountable)**, ai được **tham vấn (Consulted)** và ai cần được **thông báo (Informed)**. Bảng sau là mẫu điều chỉnh theo tổ chức, **không phải chuẩn bắt buộc**:

| Hoạt động | Permission owner | IAM/Platform | Security | Data/tenant owner | Application owner |
|---|---|---|---|---|---|
| Định nghĩa ý nghĩa permission | A/R | C | C | C | C |
| Thiết lập policy và PEP | A/C | C | C | C | R |
| Đặt mức rủi ro và SoD | A | C | R/C | C | I |
| Duyệt grant thường theo scope | A hoặc C tùy ủy quyền | R thực thi | I | R/A nếu được chỉ định | I |
| Duyệt grant đặc quyền | A/C | R thực thi | C hoặc approver độc lập | C/A theo chính sách | I |
| Revoke/hết hạn tự động | A về quy tắc | R vận hành | C | I | I |
| Rà soát định kỳ/recertification | A | R lập bằng chứng | C | R/C | C |
| Xử lý lỗi enforcement | C | C | C | I | A/R |
| Owner handover/deprecation | A cho bàn giao | R cập nhật registry | C | C | C |

Một hoạt động nên có chủ thể **accountable được xác định**, dù quy trình approval có thể cần nhiều chữ ký. RACI không thay thế policy runtime hay chứng minh grant hợp lệ: quyền quyết định của người duyệt phải được kiểm tại thời điểm phê duyệt và thực thi.

### Separation of duties (SoD)

**Phân tách trách nhiệm** là kiểm soát tránh một principal tự hoàn tất toàn bộ chuỗi nhạy cảm mà không có kiểm tra độc lập, ví dụ:

```text
Requester tạo yêu cầu cấp role admin
  -> Approver độc lập kiểm lý do và scope
  -> IAM service xác nhận policy, cấp grant
  -> PEP/API kiểm quyền hiện hành khi admin thực hiện action
  -> Audit + review sau cấp
```

Nếu owner chính là người yêu cầu quyền cho mình, quy trình không được tự coi việc họ là owner là đủ để phê duyệt. SoD có thể áp dụng bằng **tài khoản/role độc lập**, không chỉ hai lần bấm nút trên cùng tài khoản.

Một số hệ thống có quy tắc **toxic permission combinations**, ví dụ cùng principal vừa được `payment.create` vừa `payment.approve` hoặc `user.role.assign` kết hợp `policy.publish` ngoài thẩm quyền. Owner cần phối hợp với Security/Compliance để định nghĩa cách phát hiện và xử lý xung đột, kể cả quyền suy ra qua role kế thừa, nhóm hoặc grant trực tiếp.

## 6. Luồng cấp quyền có owner và approval

```mermaid
flowchart TD
  A["Người dùng yêu cầu permission + resource + tenant + lý do"] --> B["Kiểm permission catalog: owner, eligibility, risk"]
  B --> C{"Permission active và scope hợp lệ?"}
  C -->|Không| X["Từ chối / yêu cầu làm rõ"]
  C -->|Có| D["Kiểm SoD và grant hiện có"]
  D --> E["Routing tới approver được ủy quyền"]
  E --> F{"Approval hợp lệ, chưa hết hạn?"}
  F -->|Không| X
  F -->|Có| G["IAM thực thi grant đúng scope/TTL"]
  G --> H["Audit + permission version + invalidate cache"]
  H --> I["PEP kiểm tra quyền tại server khi sử dụng"]
```

Một grant request nên chứa:

- **Principal mục tiêu**: user, group hoặc service account có định danh xác minh được.
- **Permission cụ thể**: ID và version/semantics, không chỉ “cho full access”.
- **Resource/tenant scope**: tổ chức, project, object hoặc hành động cụ thể.
- **Mục đích nghiệp vụ**: ticket, nhiệm vụ, thời gian cần thiết.
- **Thời hạn**: `valid_from`, `valid_until` hoặc cơ chế đánh giá lại khi sự kiện xảy ra.
- **Nguồn yêu cầu và người duyệt**: liên kết tới owner/approver mapping có hiệu lực.
- **Điều kiện bổ sung**: classification, SoD, MFA/step-up nếu policy yêu cầu, phê duyệt data owner.

Approval phải **gắn với nội dung được duyệt**. Nếu sau khi được duyệt một yêu cầu `invoice.read` bị sửa thành `invoice.export` hoặc chuyển từ tenant A sang B, approval cũ không còn phù hợp. Cần kiểm tính toàn vẹn của approval intent tại lúc commit.

### Từ approve tới cấp quyền không phải một bước “ghi tùy ý”

Giả sử hệ thống cấp grant từ một ticket đã duyệt. Ở lúc commit, IAM phải xác minh **lại**:

1. Yêu cầu đúng permission/version đã duyệt.
2. Approver vẫn có thẩm quyền trong scope liên quan và approval chưa bị thu hồi.
3. Target còn đủ điều kiện: active membership, quan hệ với tenant và điều kiện SoD.
4. Grant có TTL, giới hạn resource và được ghi atomically/idempotently.
5. Có audit phản ánh ai duyệt, dịch vụ nào thực thi và trạng thái grant cuối.

Không coi một chuỗi `approved=true` do client gửi là bằng chứng; approval phải đến từ hệ thống có thẩm quyền và được xác minh bằng quy trình hoặc chữ ký phù hợp.

## 7. Vòng đời permission: từ tạo mới đến loại bỏ

Owner không chỉ tham gia khi cấp grant. Một permission cần được quản trị xuyên vòng đời:

| Trạng thái | Ý nghĩa | Trách nhiệm của owner |
|---|---|---|
| **Proposed** | Quyền mới được đề xuất nhưng chưa triển khai | Xác nhận nhu cầu, phạm vi, rủi ro và tác động |
| **Reviewed** | Ý nghĩa và policy được xem xét | Thống nhất eligibility, SoD, approver, thời hạn và PEP |
| **Active** | Permission có thể được cấp và thực thi theo policy | Theo dõi sử dụng, grant phát sinh, trường hợp ngoại lệ |
| **Restricted** | Tạm hạn chế cấp mới hoặc dùng do rủi ro | Chỉ rõ action nào bị khóa, điều kiện phục hồi |
| **Deprecated** | Không cấp mới, chuẩn bị thay thế | Xác định các role/grant/consumer còn phụ thuộc |
| **Retired** | Không còn sử dụng hoặc cấp mới | Xác nhận PEP, role, dữ liệu grant, audit và migration phù hợp |

**Không tự coi một permission đã "deprecated" là mọi grant cũ lập tức bị thu hồi.** Cần kế hoạch migration, phân tích tác động, thời điểm hiệu lực và cách chặn ở PDP/PEP. Ngược lại, không được để permission không còn owner tiếp tục cấp đặc quyền vô thời hạn.

### 7.1. Tạo permission mới

Ví dụ nhóm Billing muốn thêm `invoice.bulkExport`. Trước khi phát hành:

1. Owner nêu business case: ai cần xuất hàng loạt, giới hạn dữ liệu, tenant và classification nào.
2. Data owner và Security đánh giá khả năng lộ dữ liệu, luật nội bộ về dữ liệu nhạy cảm và SoD.
3. Application owner định nghĩa PEP ở HTTP API, worker, job và đường export; không chỉ ẩn/hiện nút.
4. IAM xác định role/grant mapping, owner của permission, approval routing và TTL.
5. Pipeline kiểm thử ALLOW/DENY, BOLA/cross-tenant, missing attributes, deny-overrides và revoked grants.
6. Phát hành version policy có kiểm soát, audit và theo dõi các grant mới.

Permission mới phải có owner trước khi được **cấp lần đầu**. Những rule tạm thời hoặc thử nghiệm cũng cần người chịu trách nhiệm và ngày hết hạn.

### 7.2. Sửa nghĩa permission

Thay đổi `invoice.read` từ “đọc hóa đơn được giao” thành “đọc mọi hóa đơn trong tenant” là **mở rộng quyền**, ngay cả khi `permission_id` giữ nguyên. Người đang có grant cũ có thể được hưởng quyền mới mà không hề nộp yêu cầu. Đây là rủi ro **permission semantic drift**.

Khi thay đổi semantics, owner và người duyệt cần so:

- Chủ thể nào đã được cấp quyền trước thay đổi?
- Tài nguyên/hành động nào mới được ALLOW hoặc DENY?
- Tenant, object ACL, ABAC và explicit deny có bị ảnh hưởng?
- Có cần tạo **permission mới với ID khác** thay vì sửa ngữ nghĩa của ID cũ?
- Có cần tái phê duyệt grants cũ, giảm scope hoặc chặn trong giai đoạn chuyển đổi?
- Làm cách nào để kiểm phiên bản policy trên mọi replica và cache?

Thay đổi mở rộng đặc quyền nên được review nghiêm ngặt như cấp grant mới. “Chỉ đổi tên hoặc tái cấu trúc” không phải bằng chứng rằng quyết định authorization sẽ giữ nguyên.

### 7.3. Thu hồi và quyền hết hạn

Các sự kiện thường cần giảm hoặc thu hồi quyền:

- User nghỉ việc, chuyển nhóm, rời tenant hoặc mất vai trò nghiệp vụ.
- Dự án kết thúc, ticket đóng, kết thúc hợp đồng hoặc hết hạn yêu cầu.
- ACL/owner của tài nguyên thay đổi hoặc resource chuyển tenant.
- Phát hiện grant trái policy, nguy cơ xâm phạm, tài khoản bị khóa.
- Owner review không còn xác nhận nhu cầu hoặc phát hiện role quá rộng.

**Grant removal** và **token/session revocation** không đồng nghĩa. Một role được gỡ khỏi IAM nhưng JWT còn claim cũ hoặc decision cache vẫn giữ `ALLOW` có thể tạo stale authorization. Owner cần định nghĩa **hiệu lực thu hồi mong muốn**, còn IAM/platform và application owner chịu trách nhiệm cơ chế cập nhật policy, session và cache.

Một mô hình theo dõi:

```text
grant_id = g-107
subject = user-41
permission = invoice.export
scope = tenant-a
granted_at = t0
expires_at = t_exp
revoke_committed_at = t_commit
revocation_effective_by = t_effective
```

Nếu quyền hết hạn ở `t_exp`, không được tiếp tục dùng cached `ALLOW` sau thời điểm đó chỉ vì cache TTL dài hơn. Nếu hệ thống có mức trễ thu hồi cho phép, nó phải được cam kết và đo theo rủi ro, đặc biệt với quyền quản trị và export dữ liệu.

## 8. Rà soát định kỳ và recertification

**Access review/recertification** là quá trình người có thẩm quyền xác nhận các grant đang tồn tại vẫn cần thiết, đúng scope và đúng người. Đây không chỉ là gửi danh sách role cho owner rồi yêu cầu bấm “Approve all”.

### Một review cần dữ liệu gì?

| Dữ liệu | Câu hỏi |
|---|---|
| Principal và employment/service status | Subject còn hợp lệ và còn thực hiện nhiệm vụ liên quan không? |
| Permission ID, phiên bản, mô tả | Reviewer có hiểu đúng năng lực mà grant đang cấp? |
| Role/group/direct ACL path | Quyền đến từ đâu và có bị cấp gián tiếp không? |
| Tenant/resource scope | Grant có quá rộng, sai tenant hoặc không còn tài nguyên? |
| Business justification và ticket | Nhu cầu còn tồn tại hay đã hết? |
| Grant source/approver | Grant đã qua quy trình đúng hay là ngoại lệ thủ công? |
| Thời hạn và last-used signal | Grant có còn cần thiết không? Last-used có đáng tin và đủ dữ liệu không? |
| Risk và SoD conflicts | Grant có xung đột với nhiệm vụ khác hoặc tạo quyền tự phê duyệt? |
| Policy/PEP coverage | Quyền đã được thực thi nhất quán ở API/worker chưa? |

**Last used** là tín hiệu hỗ trợ, không phải bằng chứng duy nhất để thu hồi: một quyền khẩn cấp có thể hiếm khi dùng nhưng vẫn cần theo quy định; ngược lại, quyền thường xuyên được dùng không có nghĩa nó hợp lệ. Owner phải kết hợp mục đích nghiệp vụ, điều kiện cấp và rủi ro.

### Quy trình review mẫu

1. IAM tạo snapshot grants và effective permissions theo scope tại một thời điểm xác định.
2. Xác định reviewer đúng thẩm quyền: permission owner, resource/data owner, tenant admin hoặc delegated approver tùy policy.
3. Trình bày ý nghĩa permission, tác động, đối tượng, ngày cấp, người duyệt, TTL và SoD conflicts.
4. Reviewer quyết định `KEEP`, `REVOKE`, `REDUCE_SCOPE`, `REQUEST_EVIDENCE` hoặc `ESCALATE`, kèm lý do.
5. IAM thực thi thay đổi và lưu kết quả. **Một quyết định REVOKE không đồng nghĩa grant đã thật sự bị thu hồi** nếu job thực thi thất bại.
6. Kiểm tra trạng thái grant, cache/token theo hợp đồng và xác nhận quyền không còn tại PEP.
7. Lưu snapshot, decision, reviewer, ngày, evidence và kết quả thực thi cho kiểm toán.

### Tần suất review

Chu kỳ được thiết kế **theo mức rủi ro và yêu cầu tổ chức**, không có con số chung cho mọi permission. Ví dụ nội bộ có thể yêu cầu privilege admin được xem lại thường xuyên hơn quyền đọc thông thường; grant tạm cần tự hết hạn và có thể phải review ngay khi gia hạn. Nên dùng cả **event-driven review** khi user chuyển nhóm, dữ liệu đổi classification, policy thay đổi nghĩa, permission owner chuyển giao hoặc có sự cố.

**Rủi ro “rubber-stamping”:** nếu hệ thống tự hiển thị tất cả dòng đã được chọn `KEEP` và reviewer chỉ nhấn một nút, bằng chứng review có thể kém giá trị. Cần thiết kế UI có mô tả quyền dễ hiểu, highlight thay đổi bất thường và bắt buộc giải trình cho các grant nhạy cảm.

## 9. Permission owner trong RBAC, ABAC, ACL và multi-tenant

### RBAC: role owner không thay permission owner

Một role `billing.manager` có thể gồm `invoice.read`, `invoice.export` và `invoice.approve`. Role owner quản trị **gói quyền**, nhưng mỗi permission có thể có business/data owner hoặc điều kiện khác nhau.

Nếu role owner thêm `invoice.export` vào role đã được cấp cho hàng trăm user, đó là **mở rộng quyền hiệu lực** của toàn bộ thành viên. Cần review bởi owner của permission export và những đơn vị theo approval policy, không chỉ duyệt trong nhóm phát triển Role UI.

### ABAC: owner của policy khác owner của thuộc tính

Ví dụ rule `invoice.export` yêu cầu `subject.department == "finance"` và `resource.classification != "restricted"`. Permission owner xác nhận mục đích xuất dữ liệu; người quản lý danh tính chịu trách nhiệm độ tin cậy của `department`; data owner quản lý classification; policy/technical owner bảo đảm engine/PEP đánh giá đúng.

Nếu `department` lấy từ request body do user gửi, **có owner và approval đầy đủ vẫn không sửa được lỗ hổng**. Dữ kiện subject và resource phải được lấy từ nguồn có thẩm quyền.

### ACL theo đối tượng: quyền chia sẻ cần phạm vi rõ

Resource owner có thể được quyền chia sẻ `doc-17` cho đồng nghiệp, nhưng không được cấp role `tenant_admin` chỉ vì sở hữu tài liệu. Permission `document.share` cần định nghĩa target subject, scope, loại role có thể ủy quyền, thời hạn chia sẻ và quy tắc chặn tài liệu nhạy cảm.

### Multi-tenant: owner không vượt ranh giới tenant

Giả sử permission `invoice.export` tồn tại toàn hệ thống nhưng grant có scope tenant A. Permission owner có thể thuộc bộ phận Billing toàn công ty; điều đó **không tự cấp quyền xuất hóa đơn tenant B** cho chính owner hoặc bất kỳ user nào.

Một mô hình có thể kết hợp:

- **Global permission owner:** chịu trách nhiệm định nghĩa hành động và guardrail không vượt quá được.
- **Tenant delegated approver:** xét yêu cầu quyền trong tenant họ quản lý, chỉ với role/action được ủy quyền.
- **Resource/data owner:** xác nhận ngoại lệ trên dữ liệu cụ thể hoặc classification nhạy cảm.
- **Central security:** kiểm SoD, quyền xuyên tenant và các exception đặc quyền.

Người duyệt ở tenant A không được phê duyệt grant cho tenant B trừ khi có **ủy quyền đa tenant rõ ràng**. Phản hồi `ALLOW` từ PDP trên object A không thể tái sử dụng cho object B chỉ vì cùng role hoặc cùng action.

## 10. Chuyển giao owner, quyền mồ côi và tình huống khẩn cấp

### 10.1. Owner rời nhóm hoặc quyền không còn ai nhận

Một permission trở thành **orphan permission** khi catalog không còn owner hợp lệ, owner không thể liên hệ hoặc vai trò quản trị đã bị xóa mà không có người thay thế. Cần quy trình:

1. Phát hiện owner mapping không còn active qua đồng bộ danh tính/tổ chức.
2. Đánh dấu trạng thái thiếu owner và phân loại rủi ro của permission.
3. Ngừng cấp **grant mới có rủi ro** cho tới khi có owner/approver thay thế hợp lệ; có chính sách riêng cho tình huống cấp thiết.
4. Chỉ định owner mới bởi người có thẩm quyền, không để người muốn được cấp quyền tự sửa catalog để trở thành owner.
5. Bàn giao mô tả permission, role/grants hiện hữu, exception, SoD, policy, test, sự cố và vòng review.
6. Yêu cầu owner mới xác nhận acceptance, kiểm các grant nhạy cảm rồi cập nhật catalog/audit.

**Không tự động thu hồi mọi grant ngay khi owner rời nhóm** nếu điều đó làm gián đoạn nghiệp vụ hoặc chưa phù hợp chính sách. Tuy nhiên phải tạm chặn đường **mở rộng quyền mới** không có thẩm quyền và khẩn trương xác minh các grants rủi ro cao.

### 10.2. Owner bàn giao không thay đổi semantics permission

Một thay đổi `business_owner_role` từ nhóm A sang nhóm B **không được mặc nhiên** mở rộng tập approver có quyền cấp grant quá khứ hoặc thay điều kiện RBAC/ABAC ở runtime. Review phải đánh giá:

- Ai có thẩm quyền chỉ định owner mới?
- Grant requests đang chờ duyệt cần chuyển tuyến thế nào?
- Approval trước đó còn hợp lệ khi owner/approval policy thay đổi không?
- Permission và role có còn đúng nhu cầu nghiệp vụ của đơn vị nhận bàn giao?
- Có cần phiên bản metadata và thông báo đến IAM/Security/tenant owners không?

### 10.3. Break-glass

Trong sự cố, có thể cần quyền khẩn cấp như `policy.rollback` hoặc `tenant.admin.recovery`. Đây phải là quy trình **được định nghĩa trước**, không đơn giản cho phép mọi thứ khi owner vắng mặt:

- Danh tính break-glass được quản lý, xác thực mạnh và giới hạn scope/thời gian.
- Lý do sự cố, người chịu trách nhiệm, điều kiện kích hoạt và approval/out-of-band check theo chính sách.
- Audit độc lập, cảnh báo khi sử dụng, review hậu sự cố và thu hồi chắc chắn.
- Không để credential khẩn cấp dùng lâu dài làm đường vượt chính sách thường ngày.

Permission owner cần xác định **ai có trách nhiệm hậu kiểm và ai được phép kích hoạt ngoại lệ**; không có nghĩa họ tự động nắm secret break-glass hoặc được dùng quyền đó bất kỳ lúc nào.

## 11. Thiết kế thực thi: approval không phải đặc quyền tự động

Governance cần được thực thi tại server. Không tin client gửi các trường `isPermissionOwner=true`, `approved=true`, `approverId` hoặc `tenantId` để suy ra quyền. Ứng dụng phải xác minh danh tính, nguồn catalog, phân quyền của người duyệt và trạng thái request từ nguồn có thẩm quyền.

### 11.1. Hai quyết định phải được kiểm riêng

**Quyết định A — Có được duyệt/cấp grant?**

```text
subject:  người duyệt đã xác thực / IAM workload được ủy quyền
action:   permission.grant.approve / permission.grant.commit
resource: permission ID, target subject, tenant/resource scope, TTL
context:  owner/approver mapping, ticket, SoD, risk, approval status
```

**Quyết định B — Grant đã có hiệu lực, request runtime có được ALLOW?**

```text
subject:  người sử dụng grant và session hiện hành
action:   invoice.export
resource: invoice ID + tenant + classification + trạng thái
context:  permission/grant hiện hành, policy revision, ACL, time
```

Quyết định A có thể là ALLOW vì approver được duyệt một grant, nhưng không có nghĩa requester được phép truy cập mọi resource ngay lập tức. Quyết định B vẫn phải kiểm thêm tenant, object-level permission, ABAC, explicit deny và thời điểm grant có hiệu lực.

### 11.2. Pseudo-TypeScript cho grant workflow

Đoạn mã dưới đây mô tả **logic kiểm soát**, không phải SDK/ORM có sẵn. Các adapter `catalog`, `identity`, `policy`, `workflow`, `grants` và `audit` cần được hiện thực theo dự án; triển khai thật cần xử lý transaction/distributed consistency.

```ts
type GrantIntent = {
  requestId: string;
  targetSubjectId: string;
  permissionId: string;
  tenantId: string;
  resourceScope: string;
  validUntil: string;
};

async function approveGrant(
  authenticatedApproverId: string,
  requestId: string
) {
  // Lấy yêu cầu và identity từ server; không tin approverId do client gửi.
  const approver = await identity.requireActive(authenticatedApproverId);
  const request = await workflow.requirePending(requestId);
  const permission = await catalog.requireActive(
    request.permissionId
  );

  // Kiểm quyết định trên đúng permission, principal đích và tenant.
  const approval = await policy.evaluate({
    subject: approver,
    action: "permission.grant.approve",
    resource: {
      permissionId: permission.id,
      permissionVersion: permission.version,
      targetSubjectId: request.targetSubjectId,
      tenantId: request.tenantId,
      resourceScope: request.resourceScope,
      requestedUntil: request.validUntil
    },
    context: {
      requesterId: request.requesterId,
      approverMappingVersion: permission.approverMappingVersion,
      risk: permission.risk,
      requestStatus: request.status
    }
  });

  // Policy phải bao gồm scope, eligibility, SoD, self-approval,
  // người duyệt độc lập và tính hiệu lực của owner mapping.
  if (approval.effect !== "ALLOW") {
    throw new ForbiddenError();
  }

  // Có concurrency check: không approve intent đã bị thay đổi.
  await workflow.recordApprovalIfUnchanged({
    requestId: request.id,
    expectedRequestVersion: request.version,
    expectedPermissionVersion: permission.version,
    approverId: approver.id,
    decisionId: approval.id
  });
}

async function commitApprovedGrant(
  trustedIamWorkloadId: string,
  intent: GrantIntent
) {
  // Thực tế: transaction hoặc cơ chế atomic/idempotent tương đương.
  return grants.transaction(async tx => {
    const pending = await tx.requests.lock(intent.requestId);
    const permission = await tx.catalog.requireActive(
      pending.permissionId
    );
    const target = await tx.identities.requireActiveInTenant(
      pending.targetSubjectId, pending.tenantId
    );

    // Đối chiếu toàn bộ nội dung approval: subject, action,
    // resource/tenant scope, TTL, version và yêu cầu SoD.
    await tx.approvals.requireValidForIntent({
      request: pending,
      permission,
      target
    });

    const decision = await policy.evaluate({
      subject: { workloadId: trustedIamWorkloadId },
      action: "permission.grant.commit",
      resource: { request: pending, permission, target },
      context: { stage: "commit" }
    });
    if (decision.effect !== "ALLOW") throw new ForbiddenError();

    const grant = await tx.grants.createOnce({
      idempotencyKey: pending.id,
      subjectId: target.id,
      permissionId: permission.id,
      tenantId: pending.tenantId,
      scope: pending.resourceScope,
      validUntil: pending.validUntil
    });

    await tx.audit.append({
      action: "permission.grant.commit",
      requestId: pending.id,
      grantId: grant.id,
      actorWorkloadId: trustedIamWorkloadId,
      permissionVersion: permission.version,
      tenantId: pending.tenantId
    });
    return grant;
  });
}
```

**Các điểm triển khai cần kiểm kỹ:**

- `request.permissionId`, `scope` và `validUntil` đến từ bản ghi request đáng tin, không được sửa sau phê duyệt mà vẫn giữ approval cũ.
- Kiểm owner/approver mapping phải xét **version**; nếu quyền approve bị thu hồi trong lúc request chờ, quy trình phải xác định approval trước đó còn hiệu lực hay cần xét lại.
- Ràng buộc SoD và eligibility phải kiểm ở thời điểm quyết định và **trước commit**, bao gồm quyền có sẵn qua group, role kế thừa và grant trực tiếp.
- `recordApprovalIfUnchanged` và `createOnce` là hợp đồng thiết kế: thực tế cần kiểm version và tính nguyên tử phù hợp, xử lý request bị cạnh tranh, retry và grant trùng.
- Nếu `policy.evaluate` là lời gọi tới dịch vụ ngoài database transaction, phải có cách bảo đảm quyết định vẫn hợp lệ tại điểm commit: version/fencing, transaction-compatible input hoặc kiểm tra lại theo hợp đồng.
- Audit nên ghi **ai duyệt, ai yêu cầu, ai được cấp và hệ thống nào commit**. Chỉ log “permission granted” không đủ để chứng minh approver hợp lệ.
- Khi commit thành công cần phát sự kiện cập nhật/invalidation quyền tin cậy để PDP/PEP áp dụng; event có thể phát qua transactional outbox theo thiết kế, không phát một lần rồi giả định mọi replica đã nhận.

### 11.3. Guardrail chung không được do owner tự vượt

Trong mô hình policy có điều kiện DENY toàn cục (chẳng hạn tài khoản bị khóa, tenant bị đình chỉ, không cho xuất dữ liệu restricted), permission owner hoặc tenant approver không thể tự “cho phép bỏ qua” chỉ bằng cách tạo một grant. Đường runtime phải thực thi quy tắc kết hợp được định nghĩa; `ALLOW` từ RBAC không được bỏ qua explicit DENY có ưu tiên cao hơn.

Nếu có một ngoại lệ thực sự cần thiết, nó phải được **mô hình hóa thành chính sách riêng**, scope, người phê duyệt, TTL và audit cụ thể; không yêu cầu ứng dụng kiểm tra `if (isOwner) return true`.

## 12. Audit, chỉ số governance và bằng chứng

### Bằng chứng vòng đời

| Loại event | Dữ kiện cần ghi |
|---|---|
| `permission.created` | Permission ID, scope, version, owner mapping, người đề xuất/review |
| `permission.changed` | Trường nào thay, ngữ nghĩa trước/sau, reviewers, policy revision |
| `permission.owner.assigned` | Owner cũ/mới, người phê duyệt bàn giao, thời gian |
| `grant.requested` | Target, permission, tenant/resource scope, lý do, TTL |
| `grant.approved` / `rejected` | Reviewer ID, thẩm quyền, decision, request version |
| `grant.committed` | Grant ID, actor/workload, scope cuối, thời điểm hiệu lực |
| `grant.revoked` / `expired` | Lý do, người thực hiện, commit/effective time |
| `review.decision` | Reviewer, snapshot/version, KEEP/REVOKE/REDUCE_SCOPE, rationale |
| `policy.deployed` | Policy revision/digest, reviewer, mốc hiệu lực, affected PEP |
| `authorization.decision` | Subject/action/resource/context tối thiểu, policy/grant version, enforcement result |

**Không ghi bearer token, refresh token, session secret hoặc dữ liệu khách hàng không cần thiết.** Với dữ liệu nhạy cảm, dùng reference/pseudonymous identifier và giới hạn quyền đọc event; retention tuân thủ chính sách tổ chức.

### Một vài metric hữu ích

- **Permission ownership coverage:** tỷ lệ permission active có owner hợp lệ, nhận trách nhiệm rõ và không quá hạn review.
- **Orphan permissions:** số permission không có owner hoặc approver mapping còn hợp lệ.
- **High-risk grant aging:** số grant nhạy cảm không TTL, quá hạn hoặc chưa được recertify.
- **Approval mismatch:** số yêu cầu bị chặn vì self-approval, approver sai scope hoặc intent đã đổi.
- **Review completion and effectiveness:** số quyết định review đã **được thực thi và xác minh**, không chỉ số checkbox đã hoàn tất.
- **Unauthorized usage after revoke:** quyết định ALLOW sau mốc hiệu lực đã cam kết.
- **Semantic changes awaiting review:** quyền mở rộng mà owner/data owner chưa xác nhận.
- **Tenant boundary incidents:** grant hoặc decision có dấu hiệu chéo tenant ngoài scope cho phép.

Không xem metric có giá trị đẹp là bằng chứng đủ. Ví dụ **100% permission có tên owner** không chứng minh người đó thực sự đang active, có thẩm quyền hoặc đã review grants. Cần kiểm tra bằng chứng để tránh “owner trên giấy”.

### Phân biệt trách nhiệm và kết quả thực thi

Owner có thể approve một lệnh revoke, IAM service commit revoke, nhưng decision cache ở API vẫn ALLOW cũ. Audit governance phải liên kết:

```text
request -> approval -> grant/revoke commit
       -> propagation/version -> PDP decision
       -> PEP enforcement -> side effect (nếu có)
```

Không ghi rằng quyền “đã thu hồi hoàn toàn” chỉ vì workflow chuyển sang trạng thái `DONE`. Đối với quyền nhạy cảm, cần có bằng chứng runtime sau mốc hiệu lực, như negative test từ token cũ và phiên bản policy/grant đang được dùng tại PEP.

## 13. Kiểm thử quy trình permission ownership

Các phép thử quản trị quyền cần xác nhận cả **quyết định cấp/duyệt**, **trạng thái lưu trữ cuối cùng** và **authorization runtime**. Không chỉ kiểm giao diện đã khóa nút khi một người không có thẩm quyền.

| Mã | Kịch bản | Kỳ vọng và bằng chứng |
|---|---|---|
| PO-01 | Đề xuất permission mới không có owner | Không kích hoạt/cấp mới cho đến khi có owner theo quy trình |
| PO-02 | Permission có owner hợp lệ và đủ reviewer | Được đưa vào catalog với version, audit và scope |
| PO-03 | Member yêu cầu `invoice.export` trong tenant mình, chưa approval | Grant chưa được tạo |
| PO-04 | Người không có quyền duyệt cố approve grant nhạy cảm | DENY; approval record không được ghi là hợp lệ |
| PO-05 | Người yêu cầu tự approve grant admin của mình | DENY nếu policy yêu cầu độc lập; không có grant |
| PO-06 | Owner nghiệp vụ không có runtime grant thử xuất invoice | DENY; ownership không tự cấp quyền sử dụng |
| PO-07 | Tenant approver A duyệt grant trong tenant B | DENY nếu không có ủy quyền chéo tenant |
| PO-08 | Owner hoặc reviewer sửa `permission_id` sau approval | Approval cũ không còn hợp lệ; không commit grant mới |
| PO-09 | Đổi `resourceScope` từ một object thành toàn tenant sau approval | Bị chặn hoặc bắt buộc duyệt lại |
| PO-10 | Grant TTL vượt giới hạn permission | Không commit hoặc giới hạn theo quy tắc đã duyệt |
| PO-11 | Target đã rời tenant trước khi commit | Không tạo grant cho membership không còn hợp lệ |
| PO-12 | Một user có hai quyền xung đột theo SoD | Bị chặn/cần xử lý xung đột theo policy |
| PO-13 | Role owner thêm permission nhạy cảm vào role có sẵn | Change gate yêu cầu owner/approval phù hợp; kiểm effective grants |
| PO-14 | Permission owner rời tổ chức | Phát hiện orphan, chặn mở rộng grant nhạy cảm cho đến khi có thẩm quyền thay thế |
| PO-15 | Chuyển owner cho người mới không có ủy quyền | DENY; catalog/approver mapping không đổi |
| PO-16 | Owner review quyết định REVOKE nhưng IAM job lỗi | Không đánh dấu đã thu hồi hiệu lực; có cảnh báo và retry phù hợp |
| PO-17 | Grant đã revoke nhưng token/cache cũ còn ALLOW | Sau mốc hiệu lực, mọi PEP DENY; không có side effect |
| PO-18 | Grant object A nhưng API truy cập object B | DENY nếu ACL/policy không cho phép |
| PO-19 | Grant trong tenant A dùng để thao tác tenant B | DENY; không thay đổi dữ liệu tenant B |
| PO-20 | Approver có thẩm quyền cấp quyền thông thường trong đúng tenant | ALLOW quy trình; grant chính xác scope/TTL; audit đầy đủ |
| PO-21 | Permission active bị đổi nghĩa mở rộng quyền mà không review | Pipeline hoặc governance gate chặn release |
| PO-22 | Policy toàn cục explicit DENY nhưng grant/role cho phép | Runtime DENY theo combining algorithm |
| PO-23 | Quyền khẩn cấp được kích hoạt đúng quy trình | Chỉ cấp scope/TTL theo break-glass, có audit và hậu kiểm |
| PO-24 | API cho DENY nhưng service vẫn commit grant/ACL | FAIL: side effect trái policy phải bị phát hiện |

**Lưu ý:** Mã lỗi HTTP phụ thuộc hợp đồng. `401` là vấn đề xác thực; `403` là không có quyền; `404` có thể được dùng để che sự tồn tại của tài nguyên. Trong các ca governance, tiêu chí chính là **không ghi grant trái phép và không cho phép hành động runtime**; test chính thức nên assert mã lỗi cụ thể của từng API.

### Ví dụ test TypeScript/Vitest

Đoạn mã là **mẫu ý tưởng**, sử dụng các adapter `fixture`, `grantApi`, `grantDb`, `runtimeApi` và `audit` do dự án hiện thực:

```ts
import { expect, it } from "vitest";

it("permission owner không tự nhận quyền sử dụng tài nguyên", async () => {
  const { owner, invoice } =
    await fixture.permissionOwnerWithoutExportGrant("tenant-a");

  const response = await runtimeApi.exportInvoice({
    actor: owner,
    invoiceId: invoice.id
  });

  expect([403, 404]).toContain(response.status);
  expect(await fixture.exportArtifactExists(response.requestId)).toBe(false);
});

it("không cho phép tự phê duyệt quyền quản trị", async () => {
  const { requester, tenant, grantRequest } =
    await fixture.pendingAdminGrantRequestedBySelf();
  const before = await grantDb.rolesOf(requester.id, tenant.id);

  const approval = await grantApi.approveGrant({
    actor: requester,
    requestId: grantRequest.id
  });
  expect(approval.status).toBe(403);

  const after = await grantDb.rolesOf(requester.id, tenant.id);
  expect(after).toEqual(before);
  expect(await grantDb.activeGrantFor(grantRequest.id)).toBeNull();
});

it("approval của tenant A không được dùng để cấp quyền tenant B", async () => {
  const { approverA, requestForB } =
    await fixture.crossTenantApprovalAttempt();

  const response = await grantApi.approveGrant({
    actor: approverA,
    requestId: requestForB.id
  });

  expect(response.status).toBe(403);
  expect(await grantDb.activeGrantFor(requestForB.id)).toBeNull();
  expect(await audit.approvalPermitted(requestForB.id)).toBe(false);
});

it("grant hợp lệ chỉ có scope và thời hạn đã duyệt", async () => {
  const { approver, request, approvedScope, approvedUntil } =
    await fixture.validReviewedExportRequest();

  const result = await grantApi.approveAndCommit({
    actor: approver,
    requestId: request.id
  });

  expect(result.status).toBe(200);
  const grant = await grantDb.byRequest(request.id);
  expect(grant.permissionId).toBe(request.permissionId);
  expect(grant.tenantId).toBe(request.tenantId);
  expect(grant.scope).toBe(approvedScope);
  expect(grant.validUntil).toBe(approvedUntil);
});
```

Nếu policy có cơ chế cho requester cũng là approver đối với các permission **không nhạy cảm**, test PO-05 chỉ áp dụng khi SoD được yêu cầu; đừng hardcode một quy tắc không tồn tại vào mọi permission. Tương tự, test PO-20 cần fixture có owner/approver mapping và các điều kiện ABAC thật, không đơn giản dùng role `admin` rồi bỏ qua scope.

### Kiểm thử sau revocation và recertification

Một ca quan trọng:

```text
Given:  user-9 có invoice.export trong tenant-a; cached ALLOW đã được tạo.
When:   owner review quyết định REVOKE; IAM commit; mốc t_effective tới.
Then:   mọi API và export worker phải từ chối invoice.export với user-9.
And:    không tạo export job, file hoặc signed URL trái phép.
And:    audit nối được review decision, grant revoke và kết quả PEP.
Control:user có grant hợp lệ khác vẫn xuất được hóa đơn trong scope của mình.
```

Không tự xóa cache trong test trước lần kiểm tra sau revoke nếu mục tiêu là phát hiện **lỗi invalidation**. Với hệ thống phân tán, thử nhiều replica/worker, kể cả trường hợp event đến trễ hoặc request cũ ghi cached ALLOW sau lần invalidate.

## 14. Threat modeling cho permission governance

Permission owner và approval là một phần của **đường tăng quyền**, vì ai sửa metadata của permission hoặc người duyệt có thể tạo khả năng cấp đặc quyền cho người khác.

| Đường lạm dụng giả định | Điều kiện gây rủi ro | Điểm chặn nên xác minh |
|---|---|---|
| User tự trở thành permission owner | API catalog cho sửa owner mapping mà thiếu kiểm quyền | Quyền `permission.owner.assign`, phê duyệt độc lập, audit |
| Owner tự cấp admin cho mình | Chủ thể có thể vừa đề xuất vừa approve/commit | SoD, kiểm requester ≠ independent approver khi bắt buộc |
| Tenant approver A cấp grant cho B | Scope tenant không được kiểm tại server | Kiểm membership, delegated approval scope, resource tenant |
| Role owner thêm quyền nhạy cảm vào role phổ biến | Semantic drift không được review | Owner permission + security/data approval, differential tests |
| Grant được duyệt bị đổi scope trước commit | Approval gắn request ID nhưng không gắn intent/version | Immutable request/approval binding, CAS/version |
| Quyền mồ côi được auto-approve | Workflow tự cấp khi thiếu owner | Không mở quyền nhạy cảm, controlled fallback có thẩm quyền |
| Revoke đã duyệt nhưng cache còn ALLOW | Thiếu propagation/version binding | Reconciliation, invalidation, negative test ở PEP |
| User dùng identity của service có quyền cấp grant | Service cho phép thao tác theo body do client gửi | Trust boundary, workload identity, scope và audit |
| Bỏ audit hoặc sửa log review | Không thể tái dựng quyết định cấp quyền | Append-only/audit integrity, phân quyền xem/sửa |

**Mô hình hóa theo chuỗi:** user không được gọi `policy.publish` nhưng có thể tự đổi owner của permission, sau đó phê duyệt `role.assign.admin`, rồi dùng role mới để xuất dữ liệu. Từng bước cần một policy check riêng; không kết luận đường đi khả thi nếu chưa xác minh các cạnh. Đặt **điểm chặn ở server** giúp ngăn việc bỏ qua UI bằng API trực tiếp.

## 15. Tình huống thực hành: Permission owner của quyền xuất dữ liệu

### Bối cảnh

Một SaaS có tenant `alpha` và `beta`. Quyền `report.export` cho phép xuất báo cáo khách hàng thuộc tenant được cấp, với điều kiện classification của báo cáo cho phép và approval còn hạn. Có các vai trò:

- `minh` là **permission owner** của `report.export` ở phạm vi sản phẩm.
- `hoa` là tenant admin của `alpha`, được ủy quyền duyệt grant `report.export` trong tenant mình cho những role thông thường.
- `an` là user `alpha`, đang yêu cầu quyền xuất báo cáo trong 7 ngày.
- `binh` thuộc tenant `beta` và không có quan hệ với `alpha`.
- `report-worker` là service account có thể đọc dữ liệu của nhiều tenant để tạo export, nhưng phải thực thi quyền của initiator.

Hệ thống có hai rủi ro: (1) API approval cho phép client gửi `approverId`, `tenantId` và `approved=true`; (2) sau khi owner review thu hồi quyền export, worker tiếp tục dùng cached `ALLOW` của grant cũ trong 15 phút.

### Câu hỏi

1. Ai chịu trách nhiệm **định nghĩa permission**, ai có thể **duyệt grant cụ thể**, ai **thực thi grant** và ai **kiểm tra quyền runtime**?
2. Minh có tự động được `report.export` vì là permission owner không? Hoa có thể duyệt grant cho Binh trong tenant `beta` không?
3. Hãy đề xuất luồng cấp quyền 7 ngày cho An, gồm các kiểm tra tối thiểu theo subject/action/resource/context.
4. Khi An chuyển công việc vào ngày thứ 3, owner review yêu cầu revoke, nhưng worker vẫn nhận cached ALLOW, cần những hành động nào?
5. Đề xuất ít nhất năm test để chứng minh sửa được hai rủi ro trên.

### Gợi ý giải quyết

**Câu 1:** Minh chịu trách nhiệm ý nghĩa, scope, rủi ro, review và approval policy của `report.export`. Hoa được approve grant **trong tenant alpha** nếu policy delegation, điều kiện grant và SoD cho phép. IAM/service quản lý commit và thu hồi; API cùng report-worker phải kiểm runtime entitlement và điều kiện tài nguyên.

**Câu 2:** Không. Ownership là trách nhiệm quản trị, không phải grant runtime. Hoa không được duyệt cấp quyền cho Binh ở `beta` nếu không có ủy quyền phù hợp. Nếu Binh có nhiệm vụ support xuyên tenant, cần một exception riêng, giới hạn rõ tenant/resource/TTL và người phê duyệt theo chính sách.

**Câu 3:** An yêu cầu `report.export` với `target=An`, `scope=tenant alpha`, TTL 7 ngày, lý do và báo cáo cần xử lý. Server xác minh An còn active trong alpha, catalog có owner/approval policy, Hoa là delegated approver đúng phạm vi, approval không tự duyệt và không đổi intent. IAM commit grant có hạn, audit đầy đủ; worker vẫn kiểm report thuộc alpha, classification và session/quyền hiện hành trước khi xuất file.

**Câu 4:** Phân biệt quyết định review `REVOKE` với việc **grant thực sự được revoke**. IAM phải commit, phát event/version đúng, vô hiệu stale ALLOW, ngăn worker tiếp tục dựa vào cached decision cũ quá mốc hiệu lực. Đối soát export đã tạo trong khoảng sự cố và xác nhận không có file trái phép. Owner cùng technical owner theo dõi việc sửa, thử lại trên mọi replica/worker.

**Câu 5:** Test owner không có grant bị DENY runtime; Hoa approve tenant beta bị chặn; client giả `approved=true` không tạo grant; đổi scope/TTL sau approval bắt buộc duyệt lại; revoked grant không còn ALLOW ở worker sau mốc hiệu lực; user An có grant hợp lệ trong alpha vẫn xuất report được; report classified restricted không được xuất nếu policy cấm.

## 16. Checklist cho Permission owner

1. **Có định danh owner:** mỗi permission active có business owner và technical owner hợp lệ; không để tên cá nhân nghỉ việc thành ownership mồ côi.
2. **Có ý nghĩa rõ:** action, resource, scope, eligibility, risk và điều kiện context được ghi trong catalog có version.
3. **Tách vai trò:** permission owner, role owner, resource/data owner, approver, IAM operator và PEP không bị đánh đồng.
4. **Approval có thẩm quyền:** người duyệt đúng permission, tenant, target, TTL và không vi phạm SoD; intent không đổi sau duyệt.
5. **Least privilege:** grant cụ thể, thời hạn phù hợp, không cấp toàn tenant khi chỉ cần một object; điều kiện ABAC/ACL được bảo vệ.
6. **Đúng multi-tenant:** owner hoặc approver ở tenant A không tự quyết cho tenant B; nguồn tenant/resource lấy từ server.
7. **Runtime vẫn kiểm quyền:** API, service và worker thực thi theo subject/action/resource/context; ownership không tạo ALLOW tự động.
8. **Có vòng đời:** tạo, mở rộng/ngừng cấp, thu hồi, review và deprecate/retire theo quy trình đã duyệt.
9. **Có handover:** owner vắng mặt hoặc chuyển công tác không để đường cấp quyền vô chủ hay auto-approve nhạy cảm.
10. **Audit có bằng chứng:** liên kết request, người duyệt, grant, policy version, revoke và enforcement outcome; không log token/secret.
11. **Kiểm thử cả DENY lẫn ALLOW:** quyền không đủ không tạo grant/side effect; grant hợp lệ vẫn hoạt động đúng phạm vi.
12. **Có đo lường:** owner coverage, orphan permission, grant quá hạn, approval mismatch, SoD conflict và stale ALLOW sau revoke.

**Ghi nhớ:** **Permission owner chịu trách nhiệm về ý nghĩa và vòng đời của quyền, không phải chủ thể mặc nhiên được sử dụng quyền đó.** Quản trị hiệu quả cần owner rõ, người phê duyệt đúng thẩm quyền, grant ít đặc quyền và có hạn, khả năng thu hồi được chứng minh. Dù quy trình duyệt hoàn hảo, server vẫn phải thực thi authorization chính xác cho từng subject, action, resource, context và ranh giới tenant.
