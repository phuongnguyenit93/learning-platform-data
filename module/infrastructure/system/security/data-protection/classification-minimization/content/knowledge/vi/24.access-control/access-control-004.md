# Policy condition – Thiết kế điều kiện cấp quyền truy cập dữ liệu theo ngữ cảnh

**Policy condition** là **điều kiện logic được chính sách kiểm soát truy cập sử dụng để quyết định một chủ thể có được thực hiện một hành động cụ thể lên một tài nguyên, trong một ngữ cảnh xác định, hay không**. Điều kiện có thể dựa trên vai trò và quan hệ nghiệp vụ, tenant, trạng thái hồ sơ, mục đích xử lý, loại dữ liệu, nhãn nhạy cảm, thời điểm, mức xác thực, quyền của người nhận và các thuộc tính đã được xác minh.

Ví dụ, một nhân viên hỗ trợ có vai trò SUPPORT_AGENT không nhất thiết được xem mọi ticket. Để xem nội dung ticket chứa thông tin liên hệ, chính sách có thể yêu cầu **nhân viên đang được phân công ticket, thuộc đúng tenant, có mục đích xử lý hỗ trợ đang hoạt động, truy cập trong phạm vi trường cần thiết**, đồng thời tôn trọng nhãn nhạy cảm và điều kiện hạn chế đã được cập nhật. Cùng nhân viên đó có thể được xem ticket và trạng thái, nhưng **không được xem số giấy tờ gốc, detokenize số điện thoại hoặc xuất toàn bộ ticket ra CSV**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Access control**, Policy condition liên kết **kiểm kê và phân loại dữ liệu** với **tối thiểu hóa quyền truy cập, mục đích sử dụng, phạm vi chia sẻ, masking, tokenization, retention, xóa dữ liệu và bảo vệ log, bản sao, môi trường kiểm thử**. Chính sách hiệu quả không chỉ định nghĩa ai có quyền; nó còn thu hẹp **đối tượng, hành động, trường dữ liệu, ngữ cảnh và thời gian** được phép xử lý.

> **Nguyên tắc cốt lõi:** policy condition phải được đánh giá từ **thuộc tính đáng tin cậy** tại **điểm thực thi không thể bỏ qua**, theo phiên bản chính sách hiện hành. Khi thiếu thông tin để quyết định, không tự chuyển **UNKNOWN** thành **ALLOW**, không mặc định hạ nhãn dữ liệu và không để UI masking thay cho phân quyền ở server.

## 1. Policy condition là gì?

Một quyết định phân quyền có thể được biểu diễn ở mức khái niệm:

~~~text
decision = evaluate(
    subject,       # Ai yêu cầu?
    action,        # Muốn làm gì?
    resource,      # Dữ liệu/tài nguyên nào?
    context,       # Ngữ cảnh/mục đích/quan hệ hiện hành?
    policyVersion  # Quy tắc nào có hiệu lực?
)
~~~

**Condition** là một vị từ (predicate) bên trong một hoặc nhiều quy tắc. Ví dụ:

~~~text
subject.role == SUPPORT_AGENT
AND subject.tenantRef == resource.tenantRef
AND subject.assignedTicketRefs CONTAINS resource.ticketRef
AND context.purposeRef == SUPPORT_CASE_RESOLUTION
AND resource.status IN [OPEN, PENDING_CUSTOMER]
~~~

Các biểu thức là cú pháp minh họa, **không phải một ngôn ngữ policy tiêu chuẩn có thể chạy trực tiếp**. Hệ thống thực phải phân biệt thuộc tính nào được lấy từ identity provider, hồ sơ có thẩm quyền, policy registry hoặc cơ chế kiểm chứng riêng.

Một điều kiện đúng có thể là **điều kiện cần**, chưa chắc **đủ** để cấp quyền. Ví dụ đúng tenant và đúng vai trò nhưng ticket có nhãn RESTRICTED hoặc request là EXPORT_BULK thì các quy tắc hạn chế bổ sung vẫn có thể từ chối.

## 2. Phân biệt authentication, authorization, policy condition và data handling

| Khái niệm | Câu hỏi | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Authentication (AuthN)** | Chủ thể là ai? | Xác minh tài khoản nhân viên hoặc service identity. | Đăng nhập thành công không trao quyền đọc mọi dữ liệu. |
| **Authorization (AuthZ)** | Chủ thể được làm gì với tài nguyên nào? | Đọc ticket được phân công. | Quyền có thể thay đổi theo ngữ cảnh và dữ liệu. |
| **Policy condition** | Những điều kiện nào phải đúng để quyết định cấp quyền? | Cùng tenant, assignment còn hiệu lực, purpose đúng. | Điều kiện phải dựa vào nguồn đáng tin và kiểm tra đầy đủ. |
| **Policy effect** | Kết quả quy tắc khi điều kiện khớp? | ALLOW hoặc DENY; có thể không áp dụng. | ALLOW của một rule chưa chắc là quyết định cuối. |
| **Obligation/handling** | Khi được phép, phải áp dụng ràng buộc nào? | Chỉ trả masked phone, cấm cache, ghi audit tối thiểu. | Một obligation bắt buộc chưa thực thi thì không được lộ raw. |
| **Data minimization** | Có cần xử lý hoặc trao dữ liệu này không? | Chỉ trả trạng thái thay vì full profile. | Không có quyền truy cập không đồng nghĩa dữ liệu nên được thu. |
| **Retention/disposition** | Khi nào ngừng giữ hoặc xử lý dữ liệu? | Kết thúc purpose, áp dụng retention trigger và hold. | Không suy thời hạn từ role hoặc sensitivity label. |

**Ví dụ quan trọng:** một nhân viên được phép xem tiến độ giao hàng không nhất thiết được nhận số điện thoại người nhận. Một đối tác được phép cập nhật trạng thái giao hàng không có quyền lấy lịch sử mua hàng. Một tài khoản kỹ thuật được phép chạy aggregation không nên được cấp sẵn quyền export toàn bộ bản ghi gốc.

## 3. Mô hình quyết định: subject – resource – action – context

### Subject – chủ thể yêu cầu

Thuộc tính có thể gồm principalRef, loại principal (người, service, workload), tenant, vai trò, phòng ban, assignment, mức xác thực, trạng thái tài khoản, quyền đặc quyền và hạn hiệu lực. Không dùng displayName hoặc email do client tự khai làm bằng chứng phân quyền.

### Resource – tài nguyên dữ liệu

Thuộc tính gồm assetRef, owner/tenant, record class, data category, sensitivity label, field sensitivity, trạng thái workflow, purpose được phép, retention/hold state và các quan hệ nghiệp vụ. Metadata của một field nhạy cảm phải được xác thực cùng resource; không tin nhãn do người gọi tự gắn để được nới quyền.

### Action – thao tác

READ_METADATA, READ_MASKED, READ_PLAINTEXT, CREATE, UPDATE, DELETE, APPROVE, EXPORT, SHARE, DETOKENIZE và USE_FOR_ACTION là **những hành động khác nhau**. Một quyền READ không tự bao hàm EXPORT_BULK, DOWNLOAD_ATTACHMENT hay DETOKENIZE.

### Context – ngữ cảnh

Gồm purposeRef đã được phê duyệt, phiên/ticket/đơn đang xử lý, recipient, tenant binding, thời điểm, mức xác thực bổ sung, môi trường, policy version, dữ liệu liên quan và tình trạng rủi ro. Context có thể thay đổi nhanh; chính sách phải xét **độ mới** và nguồn của nó.

| Thành phần | Thuộc tính minh họa | Nguồn tin cậy |
| --- | --- | --- |
| Subject | principalRef, role, activeStatus | Identity/authorization service. |
| Subject relationship | assignedTicketRef, teamScope | Support assignment SoR. |
| Resource | ticketRef, tenantRef, status | Ticket SoR. |
| Data classification | category, label, labelRevision | Classification registry được duyệt. |
| Action | READ_MASKED_CONTACT, EXPORT_RAW | Route/action mapping phía server. |
| Purpose | SUPPORT_CASE_RESOLUTION | Workflow/approved purpose registry. |
| Recipient | internal UI, approved vendor | Authenticated recipient registry. |
| Time and posture | serverTime, authenticationStrength | Trusted clock/authentication context. |
| Lifecycle | recordStatus, activeHold, deletionStatus | SoR/retention & hold authority. |

Đối với dữ liệu nhạy cảm, **thiếu thuộc tính** là thông tin có ý nghĩa: request không nên được cấp quyền chỉ vì engine không tìm thấy label hoặc assignment.

## 4. Những nhóm điều kiện thường dùng

| Nhóm | Ví dụ predicate | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Identity/role** | Subject có vai trò được phép và còn active | Tài khoản không đúng nhiệm vụ đọc dữ liệu. |
| **Tenant isolation** | subject.tenantRef == resource.tenantRef | Lộ dữ liệu xuyên tổ chức/khách hàng. |
| **Ownership/assignment** | Ticket được giao cho subject hoặc team được duyệt | Đọc ticket không thuộc phạm vi việc làm. |
| **Purpose limitation** | purpose đang active và phù hợp hành động | Dữ liệu hỗ trợ bị dùng cho marketing. |
| **Classification/category** | Role/action phù hợp mức nhạy cảm và loại trường | Nội dung RESTRICTED bị export theo quyền INTERNAL. |
| **Field-level need** | Chỉ các field trong allowlist phục vụ tác vụ | Trả số định danh hoặc free text ngoài nhu cầu. |
| **Workflow state** | Đơn còn được phân công, ticket chưa đóng | Tiếp tục liên hệ/xử lý ngoài nhiệm vụ. |
| **Recipient/channel** | Người nhận và kênh được duyệt | Gửi raw sang đối tác hoặc môi trường sai. |
| **Time-bound grant** | Grant còn hiệu lực ở trustedNow | Quyền tạm thời tồn tại vô hạn. |
| **Authentication strength** | Thao tác nhạy cảm yêu cầu step-up phù hợp | Tài khoản phiên yếu thực hiện export đặc quyền. |
| **Environment/risk** | Hành động được phép từ workload/thiết bị và bối cảnh phù hợp | Dev/test hoặc endpoint không kiểm soát lấy production PII. |
| **Retention/disposition** | Dữ liệu chưa bị hạn chế sử dụng/xóa theo policy | Xem hoặc phục hồi bản không còn được phép dùng. |

Không cần đưa mọi tín hiệu vào mọi rule. Điều kiện phải **tương xứng với tác vụ và rủi ro**, đồng thời tránh thu thập thêm dữ liệu về nhân viên/người dùng chỉ để phục vụ một policy không cần thiết.

## 5. RBAC, ABAC và ReBAC phối hợp như thế nào?

**RBAC (Role-Based Access Control)** xét quyền qua vai trò. **ABAC (Attribute-Based Access Control)** dùng thuộc tính subject, resource, action, môi trường. **ReBAC (Relationship-Based Access Control)** xét các quan hệ như “được phân công ticket”, “là chủ sở hữu”, “thành viên team có quyền”.

| Mô hình | Ví dụ | Điểm mạnh | Hạn chế nếu dùng đơn lẻ |
| --- | --- | --- | --- |
| **RBAC** | SUPPORT_AGENT có quyền READ_TICKET | Dễ quản lý quyền nền tảng. | Tất cả agent dễ bị coi có quyền đọc tất cả ticket. |
| **ABAC** | Chỉ đọc nếu role, tenant, label và purpose hợp lệ | Ràng buộc theo dữ liệu/ngữ cảnh. | Thuộc tính sai, stale hoặc không có nguồn tin cậy làm quyết định sai. |
| **ReBAC** | Người được giao ticket mới đọc được ticket đó | Thể hiện đúng quan hệ nghiệp vụ. | Quan hệ assignment cần được cập nhật và thu hồi kịp thời. |
| **Kết hợp** | Role + assignment + tenant + purpose + sensitivity + action | Cấp đúng phạm vi cần dùng. | Cần thiết kế conflict resolution, cache và kiểm thử. |

### Ví dụ kết hợp

~~~text
READ_TICKET:
    subject.role IN {SUPPORT_AGENT, SUPPORT_LEAD}
AND subject.accountState == ACTIVE
AND subject.tenantRef == ticket.tenantRef
AND (
      ticket.assigneeRef == subject.principalRef
   OR trustedTeamScope.allows(subject, ticket)
)
AND context.purposeRef == SUPPORT_CASE_RESOLUTION
AND ticket.lifecycleState permits support processing
AND classificationHandlingPolicy.allows(
      subject, READ_TICKET, ticket.sensitivity
)
~~~

**Team lead không nên tự động vượt qua mọi ràng buộc**. Một supervisor có thể có quyền đọc ticket theo phạm vi team và mục đích quản lý, nhưng việc mở rộng ra toàn tenant hay xem file nhạy cảm cần rule/phê duyệt cụ thể.

## 6. Mối quan hệ giữa condition, rule, policy và quyết định cuối

**Condition** là một phần của **rule**. Một **policy** gồm nhiều rule, logic kết hợp, metadata phiên bản và có thể có obligations. Kết quả cuối cùng được đưa ra sau khi xem mọi rule áp dụng theo thuật toán kết hợp được phê duyệt.

~~~text
Policy: SUPPORT_CONTACT_ACCESS@3
  Rule A: DENY khi subject inactive
  Rule B: DENY khi cross-tenant
  Rule C: DENY khi token/record bị revoked hoặc restricted
  Rule D: ALLOW READ_MASKED khi ticket được phân công và purpose đúng
  Rule E: ALLOW REVEAL_CONTACT khi có grant đặc biệt và step-up
  Obligations: projection, masked response, metadata-only audit

Final decision = combine(applicable rule effects, current attributes)
~~~

Không phải mọi policy engine đều có cùng loại kết quả hoặc cách kết hợp. Một mô hình thực hành an toàn có thể phân biệt:

- **PERMIT/ALLOW:** hành động được phép với các obligations cụ thể.
- **DENY:** có quy tắc áp dụng từ chối hoặc điều kiện an toàn không được đáp ứng.
- **NOT_APPLICABLE:** policy/rule không áp dụng phạm vi request, không phải tự động ALLOW.
- **INDETERMINATE/UNKNOWN:** không thể quyết định tin cậy vì thiếu/stale thuộc tính, lỗi policy hoặc hệ thống.

**Mặc định từ chối khi không có quyết định cho phép hợp lệ.** Trong các luồng xử lý dữ liệu nhạy cảm, nếu policy engine không truy cập được nguồn nhãn/assignment hiện hành, không được coi đó là bằng chứng đủ để trả plaintext.

## 7. PDP, PEP, PIP và PAP trong kiến trúc truy cập

Một cách tách trách nhiệm phổ biến:

| Thành phần | Vai trò |
| --- | --- |
| **PAP – Policy Administration Point** | Quản trị, xét duyệt và version hóa chính sách. |
| **PIP – Policy Information Point** | Cung cấp thuộc tính tin cậy của subject, resource và context. |
| **PDP – Policy Decision Point** | Tính quyết định theo policy và attributes đã xác minh. |
| **PEP – Policy Enforcement Point** | Chặn hoặc thực thi hành động sau quyết định; áp dụng filtering/obligation. |
| **Audit/monitoring** | Lưu outcome, lý do, policyRef và bằng chứng tối thiểu. |

~~~mermaid
flowchart TD
    U["User / service principal"] --> API["API / worker / export endpoint (PEP)"]
    API --> PDP["Policy Decision Point"]
    PAP["Policy registry, approval, version (PAP)"] --> PDP
    ID["Identity + relationship + tenant registry (PIP)"] --> PDP
    DATA["SoR + classification + retention state (PIP)"] --> PDP
    PURPOSE["Approved purposes + recipient registry (PIP)"] --> PDP
    PDP --> RESULT{"PERMIT, DENY, UNKNOWN?"}
    RESULT -->|DENY/UNKNOWN| STOP["Không trả data; audit metadata"]
    RESULT -->|PERMIT + obligations| API
    API --> CHECK["Row/field projection, masking, action-specific checks"]
    CHECK --> ACCESS["Đọc/trả dữ liệu tối thiểu hoặc thực hiện tác vụ"]
    ACCESS --> AUDIT["Audit policyRef, decision và outcome"]
~~~

Sơ đồ logic; trong triển khai thực tế PEP cần **chặn trước khi dữ liệu nhạy cảm rời vùng bảo vệ**. Khi truy xuất nhiều bản ghi, có thể cần lọc hàng an toàn ở database hoặc query layer theo điều kiện được chứng thực, không tải toàn bảng raw vào ứng dụng rồi lọc sau.

**PEP có thể xuất hiện ở nhiều điểm:** HTTP API, database RLS, message consumer, file download, export job, tokenization gateway, analytics serving, search query và AI tool invocation. Chỉ đặt PEP ở giao diện không ngăn truy cập bằng API trực tiếp.

## 8. Policy combining, deny precedence và UNKNOWN

Với nhiều rule, cần quy định rõ **rule nào ưu tiên và cách xử lý xung đột**.

| Trường hợp | Quyết định gợi ý cho dữ liệu nhạy cảm | Lý do |
| --- | --- | --- |
| Có ALLOW từ role nhưng DENY cross-tenant | DENY | Tenant isolation là rào chắn bắt buộc. |
| ALLOW đọc ticket, DENY export raw | PERMIT READ, DENY EXPORT | Quyền phụ thuộc action. |
| Không rule nào khớp | DENY theo mặc định | Thiếu grant không phải grant ngầm. |
| Thiếu label hoặc field category | UNKNOWN → không tiết lộ dữ liệu | Không suy mức ít nhạy cảm nhất. |
| Assignment vừa bị thu hồi | Không cho read mới nếu quyền không còn | Context thay đổi theo thời gian. |
| Có policy v2 và v3 khác nhau | Chỉ dùng version active được xác minh cho action | Tránh fallback sang rule cũ rộng hơn. |
| Policy engine timeout | Không tự ALLOW để đạt SLA | Chọn fail-safe và đường xử lý sự cố phù hợp. |
| Break-glass có phê duyệt | Chỉ grant scoped, có audit/review và expiry | Không bỏ tenant/resource/retention guardrails tùy tiện. |

### Deny-overrides và đặc quyền có phạm vi

**Deny-overrides** là một cách kết hợp: deny áp dụng có thể thắng allow. Tuy nhiên không nên giả định mọi framework đều dùng deny-overrides mặc định; cần cấu hình chính xác, review thứ tự rule và test xung đột.

Nếu tổ chức hỗ trợ break-glass cho sự cố, đây cần là **workflow đặc biệt được giám sát**, có lý do, scope, approver, thời hạn và cảnh báo. Không sửa một rule DENY toàn cục thành ALLOW_ALL chỉ để khắc phục sự cố ngắn hạn.

## 9. Nguồn thuộc tính phải đáng tin cậy

**Một predicate chỉ tốt khi đầu vào của nó đúng và còn hiệu lực.** Thông tin từ client có thể dùng để mô tả ý định yêu cầu, nhưng không tự cấp quyền.

| Thuộc tính | Không nên tin trực tiếp | Nguồn/kiểm tra phù hợp |
| --- | --- | --- |
| tenantRef | Query string hoặc header do client tùy ý gửi | Tenant binding của authenticated principal và resource SoR. |
| role | JSON role=ADMIN hoặc UI flag | Identity/role authority đã xác minh. |
| purposeRef | Client gửi MARKETING_APPROVED | Registry mục đích và workflow được duyệt. |
| assigneeRef | Client khai “ticket này là của tôi” | Assignment SoR. |
| dataLabel | Client khai PUBLIC | Classification decision/label registry hiện hành. |
| contactTokenScope | Prefix token hoặc chuỗi do client tạo | Token vault/server-side metadata. |
| consent/choice status | Checkbox chưa xác minh hoặc bản cache cũ | Nguồn quản lý lựa chọn/quyền tương ứng. |
| recordStatus | Trạng thái ở bản sao cũ | SoR hoặc projection được xác minh freshness. |
| trustedNow | Timestamp trong request | Clock đáng tin của server/policy service. |
| recipient | Email hoặc partnerId do người gửi khai | Authenticated recipient registry và allowlist đích. |

**Đầu vào đáng tin không có nghĩa không bao giờ sai.** Policy cần version, khả năng đối soát, correction propagation và dấu hiệu freshness. Nếu assignment SoR đang unavailable, có thể tạm dừng quyền đặc biệt thay vì dựa vào một cache không xác minh.

## 10. Policy condition và dữ liệu phân loại

Classification là một thuộc tính resource, còn authorization quyết định hành động. Một **sensitivity label không tự động xác định role được truy cập** nếu thiếu dữ liệu về purpose, resource ownership và action.

| Resource/field | Nhu cầu ví dụ | Condition/handling cần xét |
| --- | --- | --- |
| Order status / INTERNAL | Hỗ trợ kiểm tra tiến độ | Same tenant, assigned case, allowed READ_STATUS. |
| Contact phone / CONFIDENTIAL | Gửi thông báo giao hàng | PURPOSE=DELIVERY_CONTACT, relay/action API thay full phone khi có thể. |
| ID document / RESTRICTED | Xác minh một yêu cầu đặc biệt | Grant cụ thể, kiểm tra nhu cầu, reviewer được duyệt, không bulk export. |
| Support free text / sensitivity theo nội dung | Giải quyết ticket | Assigned case, field filtering, không gửi sang analytics không có purpose. |
| Auth secret / RESTRICTED | Dùng qua trusted subsystem | Không trả bí mật cho UI/log; đặc quyền kỹ thuật rất hẹp. |
| Aggregate KPI / INTERNAL | Theo dõi vận hành | Dashboard role, data disclosure policy và filter được duyệt. |
| Attachment đã hết purpose | Không còn nhu cầu xử lý | Disposition/hold state, hạn chế dùng và workflow xử lý. |

### Unknown classification

Nếu nội dung file chưa được phân loại, file bị lỗi OCR, hoặc consumer không hiểu labelVocabularyRef hiện hành, không được chuyển thành PUBLIC rồi cho export. Thay vào đó dùng trạng thái **PENDING_CLASSIFICATION, RESTRICTED_PENDING_REVIEW hoặc DENY theo chính sách**, có owner và quy trình xử lý.

**Version nhãn, chính sách handling và assignment revision** có thể khác nhau. Một policy v4 có thể yêu cầu điều kiện chặt hơn đối với hồ sơ mà hôm qua mới được nâng nhãn; consumer không được tiếp tục đọc theo label revision cũ sau khi policy đã thay đổi hợp lệ.

## 11. Purpose limitation là điều kiện cấp quyền

**PurposeRef không phải chuỗi trang trí trong API**. Nó phải thể hiện mục đích đã được duyệt, liên hệ với workflow, tài nguyên và actor.

Ví dụ cùng một thông tin liên hệ có thể phục vụ:

| Purpose | Tác vụ cần thiết | Quyền nên ưu tiên |
| --- | --- | --- |
| DELIVERY_CONTACT | Liên hệ người nhận về đơn đang giao | USE_CONTACT_RELAY cho đơn được phân công. |
| SUPPORT_CASE_RESOLUTION | Trả lời yêu cầu hỗ trợ được giao | READ_MASKED hoặc REVEAL được kiểm soát khi cần. |
| ORDER_RECONCILIATION | Đối soát trạng thái giao dịch | Read order status/amount theo scope; không mặc định cần phone. |
| OPERATIONAL_REPORTING | Thống kê số đơn/ticket | Aggregate endpoint, không lấy raw contact. |
| MARKETING_CAMPAIGN | Truyền thông theo căn cứ/điều kiện áp dụng | Chính sách mục đích riêng; không dùng DELIVERY token làm grant. |
| INCIDENT_INVESTIGATION | Điều tra có căn cứ | Scoped time-limited grant và audit riêng, không mở quyền đại trà. |

### Vấn đề reuse

Một service đã nhận dữ liệu phục vụ delivery không được tự gọi thêm analytics API để lập profile marketing chỉ vì cùng doanh nghiệp. **Purpose mới cần được đánh giá và phê duyệt**, bao gồm category/field cần thiết, người nhận, retention và các điều kiện pháp lý tương ứng.

Đừng nhầm **mục đích nghiệp vụ** với **căn cứ pháp lý**. Chúng có liên hệ nhưng không đồng nghĩa; điều kiện pháp lý cụ thể phải do chức năng có thẩm quyền xác định theo khuôn khổ áp dụng.

## 12. Field-level condition và response projection

Được đọc một resource không đồng nghĩa được đọc **mọi field**. Một policy response có thể chỉ cho phép một tập trường, cùng obligations masking.

### Ví dụ full entity không nên trả

~~~json
{
  "ticketRef": "T-204",
  "orderRef": "ORD-12",
  "status": "OPEN",
  "customerName": "Nguyen A",
  "contactPhone": "+84xxxxxxxxx",
  "identityDocument": "<du-lieu-giay-to>",
  "customerMessage": "<noi-dung-ticket>",
  "paymentDetails": "<du-lieu-thanh-toan>"
}
~~~

Một API dành cho agent chỉ xem tiến độ có thể trả:

~~~json
{
  "ticketRef": "T-204",
  "orderRef": "ORD-12",
  "status": "OPEN",
  "contact": {
    "display": "***-***-12",
    "canUseRelay": true,
    "canRevealPlaintext": false
  }
}
~~~

Đây là dữ liệu minh họa. **Masking phải thực hiện ở server hoặc vùng tin cậy trước khi response rời PEP**, không gửi full phone trong JSON và chỉ dùng CSS để che. Trường canRevealPlaintext=false cũng chỉ là thông tin UI; endpoint REVEAL phải kiểm tra quyền lại khi thực thi.

### Các lựa chọn projection

| Quyền | Đầu ra | Khi nào |
| --- | --- | --- |
| READ_STATUS | ticketRef, status, category | Chỉ cần xác nhận tiến độ. |
| READ_MASKED_CONTACT | Hiển thị che một phần | Hỗ trợ phân biệt kênh liên hệ mà không cần số đầy đủ. |
| USE_CONTACT_RELAY | Trả status tác vụ gửi, không trả số gốc | Gửi thông báo đúng mục đích. |
| READ_PLAINTEXT_CONTACT | Toàn giá trị có giới hạn | Chỉ khi nhiệm vụ được duyệt thực sự cần. |
| READ_RESTRICTED_ATTACHMENT | Stream tệp theo permission riêng | Case/reviewer được giao, không tải hàng loạt. |
| EXPORT_AGGREGATE | Chỉ nhóm chỉ số được duyệt | Báo cáo vận hành. |

**Nên cho phép theo allowlist field** thay vì trả DTO mặc định rồi cố xóa vài field nhạy cảm. Khi schema nguồn thêm một trường mới, allowlist tránh vô tình chia sẻ trường đó cho consumer.

## 13. Row-level condition và tenant isolation

Hệ thống đa tenant cần bảo đảm **không xem được resource của tenant khác** dù đoán đúng ID. Đây là một dạng lỗi thường được gọi là **Broken Object Level Authorization (BOLA/IDOR)**.

### Tình huống nguy hiểm

~~~text
GET /tickets/T-204
Authorization: Bearer <valid-session>

Bad rule:
  "User is authenticated" -> ALLOW

Required checks:
  principal active and entitled to support access
  ticket belongs to principal's authorized tenant
  ticket is within assigned cases/team scope
  purpose/action/label permit access
  response fields are projected and masked appropriately
~~~

**Có quyền truy vấn danh sách không suy ra quyền xem chi tiết mọi ID.** Row scope phải áp dụng đồng đều ở LIST, GET BY ID, SEARCH, attachment download, relation traversal, export, webhook và background job.

### Khi lọc dữ liệu ở database

Với một số kiến trúc, database row-level security (RLS) hoặc views có thể giúp ngăn truy cập ngoài tenant. Nhưng **RLS chỉ là một lớp**: cần bảo đảm database role phù hợp, không dùng superuser/table owner có khả năng bypass ngoài dự kiến, không tin tenantId do user tùy ý gán, và giữ field projection/authorization ở nơi thích hợp.

Không lấy toàn bộ raw rows ra ứng dụng rồi lọc sau bằng loop nếu việc đọc các hàng đó đã tạo thêm vùng tiếp xúc dữ liệu nhạy cảm không cần thiết.

## 14. Action-specific condition: read khác reveal, export, share và delete

| Hành động | Điều kiện cần bổ sung ngoài quyền cơ bản |
| --- | --- |
| **READ_METADATA** | Đối tượng hợp lệ và metadata được phép hiển thị. |
| **READ_CONTENT** | Assignment, purpose, label và field scope phù hợp. |
| **REVEAL_PLAINTEXT** | Có nhu cầu chứng minh được, grant hẹp, step-up khi chính sách yêu cầu. |
| **DETOKENIZE** | Token scope, tenant, recipient, purpose và quyền đặc biệt. |
| **EXPORT_BULK** | Approval riêng, row/field allowlist, giới hạn volume và recipient. |
| **SHARE_TO_PARTNER** | Third-party scope, destination đã duyệt, version và thời hạn. |
| **UPDATE_RECORD** | Quyền sửa đúng field, workflow state, concurrency và SoR authority. |
| **DELETE_OR_DISPOSE** | Quyền thực thi, retention rule, trigger, hold và trạng thái tất cả mục đích. |
| **RESTORE_FROM_BACKUP** | Quyền khôi phục và đối soát correction/revocation/deletion mới nhất. |
| **RUN_AGGREGATION** | Chỉ nguồn/metric/period được duyệt, phục vụ kết quả tổng hợp. |
| **USE_AI_TOOL** | Tool/action, prompt/input allowlist, mục đích và nơi nhận. |

### Quyền DELETE phải khác yêu cầu xóa

Người dùng có thể có quyền **gửi yêu cầu xử lý dữ liệu**, nhưng điều đó không có nghĩa frontend được phép gửi SQL DELETE hoặc đổi retention trigger. Việc xác minh yêu cầu, nghĩa vụ giữ, hold và thực thi disposition cần workflow và chủ thể có thẩm quyền.

**Không sử dụng điều kiện truy cập như công cụ né nghĩa vụ.** Ví dụ deny user read có thể cần thiết cho bảo mật, nhưng không tự giải quyết yêu cầu correction/deletion hoặc nghĩa vụ minh bạch trong bối cảnh áp dụng.

## 15. Dynamic conditions: thời điểm, xác thực bổ sung và trạng thái workflow

Một số điều kiện thay đổi theo thời gian nên được kiểm tra càng sát hành động càng tốt.

### Time-bound access

Grant có thể có effectiveFrom và expiresAt đáng tin cậy; không để client tự nới expiration hoặc dùng timestamp trên thiết bị làm nguồn duy nhất. Với quyền khẩn cấp, cần hạn sử dụng và owner rõ.

### Workflow state

Carrier A chỉ được xem thông tin giao của những đơn **đang được phân công cho Carrier A**. Khi assignment chuyển sang Carrier B, việc quyền của A còn trong cache không được cho phép họ xem dữ liệu mới. Eventual consistency cần được kết hợp với kiểm tra có thẩm quyền tại hành động nhạy cảm.

### Authentication strength

Một hành động như REVEAL_ID_DOCUMENT có thể yêu cầu step-up authentication/MFA hoặc session đủ mới theo risk policy. Tuy nhiên MFA **không thay thế** need-to-know, tenant và case assignment.

### Network, device và location context

IP, thiết bị hoặc region có thể là tín hiệu rủi ro, nhưng cần xét độ tin cậy, VPN/proxy, roaming và khả năng sai lệch. Không áp luật “địa chỉ IP đúng = chắc chắn an toàn”; không thu thập thông tin vị trí chi tiết không cần thiết chỉ để xây chính sách đơn giản.

### Thời điểm kiểm tra

Một request dài hoặc job export có thể bắt đầu khi quyền còn hợp lệ nhưng hoàn thành sau khi grant bị revoke. Với thao tác có tác động lớn, cần thiết kế **revalidation ở điểm nhạy cảm**, kiểm tra phiên bản/lease hoặc cơ chế thu hồi phù hợp, không dựa hoàn toàn vào quyết định cached từ đầu request.

## 16. Xử lý stale attributes và authorization caching

**Một quyết định ALLOW đúng ở thời điểm T không phải ALLOW vĩnh viễn.** Role, assignment, nhãn, purpose và token scope có thể đổi.

| Thuộc tính | Dạng stale | Biện pháp |
| --- | --- | --- |
| Assignment | Ticket đã đổi người phụ trách | Event invalidation, revision check hoặc fetch SoR. |
| Role/account status | Nhân viên bị khóa/thu hồi | Token/session revocation và kiểm tra grant. |
| Sensitivity | File nâng nhãn lên RESTRICTED | Không cache handling ở mức thấp sau label revision. |
| Purpose | Workflow kết thúc | Từ chối use mới ngoài purpose đang active. |
| Partner relationship | Hợp đồng hoặc grant bị thu hồi | Thu hồi credential, recipient binding và revalidate. |
| Legal/retention state | Hồ sơ cần hạn chế hoặc xử lý | Không dùng cache để đọc lại dữ liệu đã bị chặn. |
| Source revision | Bản sao còn giá trị cũ | Reconciliation/deny khi không đủ dữ kiện. |

### Cache key và TTL

Nếu cache policy decision, key phải xét **principal, action, resource, tenant, field scope, purpose, policy version và các thuộc tính biến động trọng yếu**; không nên cache ALLOW theo role đơn lẻ. TTL là giới hạn thời gian, **không bảo đảm quyền không thay đổi trước khi hết TTL**.

Với tài nguyên có độ nhạy cảm cao hoặc quyền biến đổi nhanh, cân nhắc kiểm tra trực tiếp từ SoR, invalidation hoặc short-lived token có scope hẹp. Chọn fallback theo risk, không tự fail-open vì PDP/PIP tạm gián đoạn.

## 17. Policy condition có version và metadata rõ ràng

YAML dưới đây là **mô hình dạy học**, không phải ngôn ngữ cấu hình bắt buộc hay một định dạng policy engine cụ thể. Nội dung chỉ có hiệu lực nếu policy registry, thuộc tính và PEP đều được kiểm chứng.

~~~yaml
accessPolicy:
  policyId: SUPPORT_SCOPED_DATA_ACCESS
  version: "3.0"
  ownerRole: security_access_governance
  businessOwnerRole: support_data_owner
  approvalState: APPROVED
  labelVocabularyRef: DATA_LABELS@2.0
  handlingPolicyRef: SENSITIVE_DATA_HANDLING@4.1
  defaultEffect: DENY
  unknownAttributeEffect: DENY_AND_REVIEW
  combiningAlgorithm: DENY_OVERRIDES

  trustedAttributeSources:
    subjectIdentity: identity-service
    roleAndGrant: authorization-service
    ticketAssignment: support-service
    resourceTenant: support-service
    classification: classification-registry
    purpose: approved-purpose-registry
    retentionState: retention-registry

  guards:
    - id: DENY_INACTIVE_PRINCIPAL
      effect: DENY
      when:
        subjectAccountStateNot: ACTIVE
    - id: DENY_CROSS_TENANT
      effect: DENY
      when:
        sameTrustedTenant: false
    - id: DENY_EXPIRED_OR_RESTRICTED_RESOURCE
      effect: DENY
      when:
        resourceUseStateIn: [REVOKED, DISPOSITION_PENDING, RESTRICTED]

  grants:
    - id: READ_ASSIGNED_TICKET
      effect: PERMIT
      actions: [READ_TICKET_STATUS, READ_TICKET_CONTENT]
      roles: [SUPPORT_AGENT, SUPPORT_LEAD]
      requireTrustedAssignment: true
      requireSameTenant: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      allowedRecordStates: [OPEN, PENDING_CUSTOMER]
      fieldProjectionRef: SUPPORT_TICKET_SAFE_VIEW
      maxSensitivityPolicyRef: SUPPORT_CONTENT_LABEL_POLICY
      obligations: [METADATA_AUDIT, SERVER_SIDE_PROJECTION]

    - id: USE_APPROVED_CONTACT_RELAY
      effect: PERMIT
      actions: [USE_CONTACT_RELAY]
      roles: [SUPPORT_AGENT]
      requireTrustedAssignment: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      relayScopePolicyRef: CONTACT_RELAY_TICKET_SCOPE
      obligations: [DO_NOT_RETURN_PLAINTEXT, RATE_LIMIT_ACTION]

    - id: REVEAL_CONTACT_EXCEPTION
      effect: PERMIT
      actions: [REVEAL_CONTACT]
      roles: [SUPPORT_CONTACT_REVIEWER]
      requireTrustedAssignment: true
      purposes: [SUPPORT_CASE_RESOLUTION]
      requiredGrantRef: VERIFIED_CONTACT_REVEAL_GRANT
      requireStepUpAuth: true
      obligations: [JUSTIFICATION_AUDIT, NO_SHARED_CACHE]

  actionOverrides:
    - action: EXPORT_RAW
      requirePolicyRef: SUPPORT_EXPORT_SEPARATE_APPROVAL
      noImpliedPermissionFromRead: true
    - action: DISPOSE_RECORD
      requirePolicyRef: AUTHORIZED_RETENTION_DISPOSITION
      noImpliedPermissionFromEdit: true

  reviewTriggers:
    - new_sensitive_field
    - new_recipient
    - purpose_change
    - label_revision_change
    - role_or_assignment_change
    - authorization_incident
    - retention_policy_change
~~~

**Cảnh báo về guards:** điều kiện cùng tên trong ví dụ là biểu thức hướng dẫn, không tự chứng minh tenant đã được so sánh trong một hệ thống thật. “requireTrustedAssignment: true” chỉ có tác dụng nếu backend lấy assignment từ nguồn có thẩm quyền, ràng buộc đúng ticket và dùng kết quả đó ở PEP.

Policy version và data label version cần được quản lý độc lập. Một thay đổi nhỏ trong DTO nguồn có thể làm lộ field mới dù policy YAML không đổi; contract tests và allowlist phải phát hiện.

## 18. Kết quả quyết định nên mang obligations và lý do tối thiểu

Để PEP thực thi đúng, PDP có thể trả **quyết định có cấu trúc** thay vì một boolean chung.

~~~json
{
  "decision": "PERMIT",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "principalRef": "support-agent-17",
  "resourceRef": "ticket-T204",
  "action": "READ_TICKET_CONTENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "allowedFields": [
    "ticketRef",
    "orderRef",
    "status",
    "issueType",
    "customerMessageMasked"
  ],
  "obligations": [
    "SERVER_SIDE_PROJECTION",
    "METADATA_AUDIT",
    "NO_RAW_BODY_LOGGING"
  ],
  "attributeRevisionRefs": {
    "assignment": "rev-11",
    "classification": "rev-8"
  }
}
~~~

Đây là dữ liệu minh họa; kết quả quyết định không nên được **client tự tạo rồi gửi lại như giấy phép**. Nếu truyền quyết định giữa service, cần xác thực nguồn, scope, expiry và chống sửa/replay. Thường PEP hoặc service tin cậy lưu quyết định ngắn hạn trong luồng request và kiểm tra lại khi hành động thay đổi.

### Trường hợp DENY/UNKNOWN

~~~json
{
  "decision": "DENY",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "reasonCode": "ASSIGNMENT_NOT_CONFIRMED",
  "auditCategory": "AUTHORIZATION_REJECTION"
}
~~~

Response ra người dùng bên ngoài có thể cần **lý do chung** để tránh tiết lộ rằng một ticket nhạy cảm tồn tại hay không. ReasonCode chi tiết nên nằm trong audit nội bộ được phân quyền, không mặc định trả cùng dữ liệu resource.

## 19. Pseudocode cho policy decision và enforcement

Mã giả này đặt các rào chắn ngay ở request, tách **đánh giá quyền** khỏi **thực thi trường được phép**.

~~~text
function readSupportTicket(actor, ticketRef, requestedAction):
    assertAuthenticated(actor)
    assertActionSupported(requestedAction)

    principal = trustedIdentityRegistry.getCurrentPrincipal(actor)
    if principal is null or principal.state != "ACTIVE":
        denyWithoutResourceDisclosure()

    metadata = trustedTicketSoR.getAuthorizedMetadataForDecision(ticketRef)
    if metadata is null:
        denyWithoutResourceDisclosure()

    attributes = trustedPolicyAttributes.load({
        principalRef: principal.reference,
        ticketRef: metadata.reference,
        tenantRef: metadata.tenant,
        assignmentRevision: metadata.assignmentRevision,
        labelRevision: metadata.labelRevision,
        purposeRef: trustedWorkflow.resolveApprovedPurpose(actor, ticketRef),
        action: requestedAction
    })

    if attributes.hasMissingOrUntrustedRequiredField():
        safeAudit("AUTHZ_UNKNOWN", principal.reference, metadata.reference)
        denyWithoutResourceDisclosure()

    decision = trustedPolicyEngine.evaluate(
        policyRef = "SUPPORT_SCOPED_DATA_ACCESS@3.0",
        subject = principal,
        resource = metadata,
        action = requestedAction,
        context = attributes
    )

    if decision.effect != "PERMIT":
        safeAudit("AUTHZ_DENY", principal.reference, metadata.reference)
        denyWithoutResourceDisclosure()

    if not trustedPolicyEnforcer.canSatisfyAllMandatoryObligations(decision):
        denyWithoutResourceDisclosure()

    current = trustedTicketSoR.getRecordWithExpectedPolicyContext(
        ticketRef,
        expectedRevision = metadata.sourceRevision,
        expectedAssignmentRevision = attributes.assignmentRevision
    )
    if current is null:
        return recheckPolicyOrDeny()

    projected = trustedProjection.allowlisted(
        current, decision.allowedFields
    )
    safeResult = trustedMasking.applyMandatoryObligations(
        projected, decision.obligations
    )
    safeAuditMetadataOnly(
        actor = principal.reference,
        resource = metadata.reference,
        action = requestedAction,
        decisionRef = decision.reference,
        policyRef = decision.policyRef,
        outcome = "PERMIT_ENFORCED"
    )
    return safeResult
~~~

### Vì sao có bước expectedRevision?

Assignment, label hoặc trạng thái tài nguyên có thể đổi giữa lúc PDP đánh giá và lúc PEP đọc dữ liệu. Kiểm tra revision (hoặc một cơ chế consistency tương đương) giúp giảm **time-of-check to time-of-use (TOCTOU)**. Tùy mức rủi ro, có thể cần giao dịch, revalidation, short-lived lease hoặc kiểm tra trực tiếp tại hành động.

Không được **trả raw cho frontend rồi mới mask** hoặc thực hiện masked obligation sau khi dữ liệu đã ghi vào log. Khi **obligation bắt buộc không được thực hiện**, không được coi quyết định PERMIT là quyền tiết lộ toàn bộ.

## 20. Ví dụ SQL Row-Level Security và giới hạn

Một lớp database có thể thực thi giới hạn tenant/row để giảm nguy cơ ứng dụng vô tình truy vấn sai. Ví dụ PostgreSQL:

~~~sql
-- Ví dụ giáo dục; phải triển khai session/transaction context từ
-- authenticated server identity và dùng database role không bypass RLS.
CREATE TABLE support_ticket (
    ticket_ref  text PRIMARY KEY,
    tenant_ref  text NOT NULL,
    assignee_ref text NOT NULL,
    status      text NOT NULL,
    issue_type  text NOT NULL,
    message     text
);

ALTER TABLE support_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_ticket FORCE ROW LEVEL SECURITY;

CREATE POLICY support_scoped_select
ON support_ticket
FOR SELECT
USING (
    tenant_ref = current_setting('app.trusted_tenant', true)
    AND assignee_ref = current_setting('app.trusted_principal', true)
);

-- App phải truyền context tin cậy theo transaction, không từ
-- tenantRef/assigneeRef do client tự khai.
~~~

### Cảnh báo quan trọng

- Session settings không phải boundary bảo mật nếu **client hoặc người dùng database có quyền tự đặt các giá trị mà policy tin**. Ứng dụng phải kiểm soát context, pool isolation, role và quyền chạy SQL; không cấp direct DB access cho caller không đáng tin.
- Superuser và role có thuộc tính **BYPASSRLS** có thể vượt RLS; owner behavior và FORCE RLS phải được hiểu đúng.
- RLS ở đây chỉ xét tenant + assignee; **purpose, sensitivity, field projection, export và policy decision** vẫn cần các cơ chế bổ sung. Không gọi ví dụ này là hoàn chỉnh cho dữ liệu RESTRICTED.
- Với kết nối pool, phải tránh context tenant của request trước bị giữ trong session sau. Khi có thể, dùng **transaction-scoped context** do server tin cậy đặt.
- Database views, stored procedures, ORM, replica, search index và analytics export có thể có đường truy cập khác cần review.

Mục tiêu là **defense in depth**, không thay toàn bộ policy condition bằng một truy vấn SQL thiếu bối cảnh.

## 21. Policy obligation: cấp quyền có điều kiện kèm nghĩa vụ

Ngoài việc quyết định PERMIT/DENY, một số thao tác được phép **chỉ khi PEP thực hiện đầy đủ các nghĩa vụ**.

| Obligation | Mục tiêu | Bằng chứng cần |
| --- | --- | --- |
| **SERVER_SIDE_MASKING** | Không đưa plaintext ra consumer không cần | Response và network tests. |
| **FIELD_ALLOWLIST** | Chỉ trả thuộc tính phục vụ purpose | Schema/projection tests và drift review. |
| **ROW_FILTER** | Chỉ trả tài nguyên thuộc quyền | Cross-tenant và cross-assignment tests. |
| **METADATA_ONLY_AUDIT** | Có dấu vết mà không nhân bản PII | Log/trace inspection. |
| **NO_SHARED_CACHE** | Tránh giữ dữ liệu nhạy cảm trong cache rộng | Cache config và kiểm thử. |
| **STEP_UP_VERIFIED** | Đảm bảo mức xác thực cho action đặc quyền | Auth context check. |
| **RATE_LIMIT_ACTION** | Giảm lạm dụng reveal/relay | API enforcement, alert. |
| **EXPIRING_EXPORT** | Giới hạn thời gian tải hoặc quyền nhận | Link lifecycle, export registry. |
| **APPROVED_DESTINATION_ONLY** | Chia sẻ đúng recipient | Egress allowlist và identity checks. |
| **RETENTION_HANDLING** | Tôn trọng vòng đời của bản dẫn xuất | TTL, cleanup và reconciliation. |

**Obligation không phải chú thích để “cố gắng nếu có thể”.** Nếu không thể áp dụng masking bắt buộc thì request phải bị chặn hoặc chuyển sang luồng thay thế an toàn, không trả full data.

### Pre-conditions và post-conditions

Ví dụ, **pre-condition**: nhân viên được giao và purpose còn hợp lệ. **Obligation khi thực thi**: chỉ trả masked phone. **Post-condition**: audit metadata và hết hạn bản tải có kiểm chứng. Không nên coi post-condition không chạy là lỗi không đáng kể; với một số hành động, cần thiết kế transaction, rollback hoặc compensation phù hợp.

## 22. Policy condition cho API, queue, cache, export và search

Một chính sách đúng ở REST endpoint nhưng bị bỏ qua trong background pipeline vẫn tạo đường truy cập ngoài scope.

| Kênh | Điều kiện cần áp dụng | Lỗi thường gặp |
| --- | --- | --- |
| **GET/LIST API** | Principal, tenant, object, action, purpose và field allowlist | GET by ID bỏ assignment. |
| **GraphQL** | Kiểm tra quyền từng root, relation và field phù hợp | Resolver gián tiếp lộ trường nhạy cảm. |
| **Search** | Row scope, label, ACL hiện hành và snippet masking | Index giữ quyền/nhãn cũ. |
| **Export job** | Policy riêng cho bulk export, recipient và retention | Dùng quyền READ để xuất toàn bộ database. |
| **Webhook/event** | Recipient/purpose, payload schema, current grant | Publish full entity tới subscriber không cần. |
| **Message consumer** | Workload identity, action, thời hạn, revalidation | Retry message sau revoke vẫn phát raw. |
| **Cache** | Bản cache theo tenant/principal/scope, TTL/invalidation | Trả cached ALLOW hoặc data giữa các tenant. |
| **Token vault** | Scope, tenant, purpose và permission detokenize | Ai biết token cũng xem được plaintext. |
| **File download** | Từng attachment, nhãn và link expiry | Pre-signed URL sống quá lâu, file log/replay. |
| **AI tool/RAG** | Tool invocation và retrieval ACL, field scope | Retrieval trả tài liệu user không có quyền. |
| **Analytics/dashboard** | Aggregate disclosure, filters, recipient | Self-service BI xem raw qua connection. |

**Đánh giá tại lúc event publish và tại lúc consumer thực thi** có thể cùng cần thiết. Một event hợp lệ khi phát nhưng đã hết mục đích hoặc quyền khi retry không được tự động tiếp tục hành động nhạy cảm.

## 23. Third-party scope và policy condition

Trong chia sẻ dữ liệu cho bên thứ ba, subject có thể là một **service identity của đối tác**, không phải nhân viên. Điều kiện phải liên kết **đối tác được xác thực** với các nguồn, đơn hàng, hành động, fields và thỏa thuận tương ứng.

### Ví dụ

~~~text
Partner carrier-A requests READ_DELIVERY_CONTACT:

Required:
  principal is active approved carrier-A workload
  delivery is currently assigned to carrier-A
  delivery tenant and contract match trusted records
  purpose == DELIVERY_FULFILLMENT
  action permits USE_CONTACT_RELAY
  request is within approved time and recipient scope
  no revoked/expired grant or invalid source policy
  no bulk raw contact export implied

Result:
  execute approved relay action, do not return raw phone
~~~

Một nhà thầu phụ của carrier-A **không tự kế thừa mọi quyền** của carrier-A. Nếu cho phép chuyển tiếp dữ liệu, cần review subprocessor, người nhận, quốc gia/vùng xử lý nếu liên quan, loại trường, retention và khả năng xóa bản sao theo nghĩa vụ áp dụng.

**Mã hóa qua TLS, NDA hoặc hợp đồng xử lý** là biện pháp quan trọng nhưng không đủ để cho phép chia sẻ dữ liệu vượt purpose. Data minimization và authorization tại egress vẫn phải có.

## 24. Retention và điều kiện sử dụng dữ liệu qua vòng đời

Access policy và retention policy có mối quan hệ nhưng không thay thế nhau.

| Trạng thái | Access condition | Điều kiện vòng đời |
| --- | --- | --- |
| **ACTIVE** | Có thể xử lý theo purpose và quyền hiện hành | Retention rule/purpose vẫn áp dụng. |
| **CLOSED_CASE** | Quyền hỗ trợ thường có thể thu hẹp | Hồ sơ có thể vẫn cần lưu hợp lệ theo trigger. |
| **RESTRICTED_PROCESSING** | Hạn chế action theo quyết định có thẩm quyền | Không tự xóa dữ liệu ngoài scope/hold. |
| **DUE_FOR_REVIEW** | Không mặc định cho truy cập rộng | Cần đánh giá obligation và eligibility. |
| **UNDER_VALID_HOLD** | Chỉ chủ thể/phạm vi được phép truy cập | Chặn disposition thuộc hold; không tạo quyền reuse. |
| **DISPOSITION_PENDING** | Hạn chế xử lý ngoài tác vụ dọn/xác minh | Job cần policy, quyền và expected revision. |
| **DISPOSED/REVOKED** | Không được dùng như resource active | Không hồi sinh qua cache, replay hoặc restore. |

**Nhãn nhạy cảm không quyết định ngày xóa.** Retention trigger xuất phát từ record class, mục đích và nghĩa vụ. Ngược lại, retention dueAt đã đến không trao quyền cho người vận hành chạy DELETE nếu legal hold hoặc purpose khác vẫn cần được giải quyết.

### Quyền của retention worker

Worker xử lý retention nên có **identity riêng**, chỉ được chọn candidate, đọc metadata cần thiết và thực hiện action đã được duyệt với scope cụ thể. Không cấp quyền “quản trị toàn DB” chỉ vì job chạy ban đêm. Trước khi xóa cần recheck trigger, hold, policy version, source revision và kết quả xử lý bản sao.

### Privacy request là workflow riêng

Người dùng có thể gửi yêu cầu truy cập/sửa/xóa; quyền gửi yêu cầu **khác** quyền trực tiếp sửa SoR hoặc xóa tất cả bản ghi. Hệ thống cần xác minh phạm vi, nghĩa vụ và người thực thi theo quy định áp dụng; không tự gắn điều kiện legal/retention vào một cờ do client tùy ý khai.

## 25. Policy versioning và triển khai thay đổi an toàn

Một rule mới có thể nới hoặc siết quyền cho hàng nghìn resource. Thay đổi cần đi qua review, staging, regression tests và rollout có kiểm soát.

### Những loại version cần tách

| Artifact | Mục đích version | Thay đổi cần lưu ý |
| --- | --- | --- |
| **Access policy version** | Rule và cách kết hợp quyết định | Thêm grant, đổi deny, break-glass. |
| **Label vocabulary version** | Ý nghĩa các nhãn/category | Mức sensitivity mới hoặc bỏ mức cũ. |
| **Classification assignment revision** | Nhãn hiện hành của từng asset | File được nâng mức bảo vệ. |
| **Relationship revision** | Assignment/team/tenant | Ticket đổi người hoặc khách hàng chuyển nhóm. |
| **Purpose policy version** | Mục đích xử lý đã được duyệt | Reuse hoặc purpose kết thúc. |
| **API/schema contract version** | Trường và hành động hỗ trợ | DTO thêm field có PII, endpoint bulk. |
| **Retention policy version** | Trigger/hold/disposition rule | Quy tắc giữ hoặc xóa đổi có hiệu lực. |

**Triển khai theo nguyên tắc deny-by-default cho trường hợp không tương thích**, nhưng cần thiết kế availability phù hợp. Nếu PEP chưa hiểu nhãn hoặc action mới, không được âm thầm gán quyền tương tự READ_PUBLIC. Hệ thống nên có compatibility matrix, canary tests và ghi lại phiên bản được thực thi trên từng request/consumer.

### Rollback không đồng nghĩa mở quyền cũ

Nếu rollback ứng dụng về phiên bản cũ không hỗ trợ hạn chế mới, việc tiếp tục chạy theo policy rộng hơn có thể không chấp nhận được. Rollback cần giữ **security invariants** hoặc khóa thao tác bị ảnh hưởng cho đến khi engine/PEP tương thích. Không coi policy rollback là bước thay được approval mới.

## 26. Audit, khả năng giải thích quyết định và log minimization

Một hệ thống kiểm soát truy cập cần giải thích được **vì sao cho phép hoặc từ chối** mà không tạo kho dữ liệu nhạy cảm trong log.

### Audit metadata minh họa

~~~json
{
  "event": "access_policy_evaluated",
  "principalRef": "support-agent-17",
  "resourceRef": "ticket-T204",
  "action": "READ_TICKET_CONTENT",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "policyRef": "SUPPORT_SCOPED_DATA_ACCESS@3.0",
  "labelRevisionRef": "rev-8",
  "assignmentRevisionRef": "rev-11",
  "decision": "DENY",
  "reasonCode": "RESTRICTED_FIELD_SCOPE",
  "correlationRef": "req-331"
}
~~~

Không ghi raw contact, nội dung file, secret, request body hoặc output của detokenization chỉ để chứng minh policy đã chạy. **Ngay cả resourceRef và actorRef cũng có khả năng liên kết**, cần phân quyền, retention và giới hạn export của audit.

### Hai loại giải thích

- **Internal audit:** có reason code, policy version và bằng chứng kiểm tra cho người có quyền điều tra.
- **External/user response:** chỉ trả thông tin cần cho trải nghiệm hoặc yêu cầu hợp lệ, tránh làm lộ rằng một hồ sơ nhạy cảm của tenant khác tồn tại.

Log cần phản ánh **quyết định và kết quả thực thi**. PDP trả PERMIT nhưng PEP không áp dụng masking là một sự cố nghiêm trọng; không nên ghi kết quả là SUCCESS nếu obligation thất bại hoặc file export chưa được xử lý đúng.

## 27. Bộ kiểm thử policy condition theo ma trận

| Scenario | Kết quả mong đợi |
| --- | --- |
| Nhân viên đăng nhập hợp lệ nhưng không được giao ticket | DENY READ_CONTENT, không tiết lộ nội dung. |
| Cùng vai trò nhưng khác tenant | DENY ở LIST/GET/SEARCH/attachment/export. |
| Agent được giao ticket đúng tenant, purpose hỗ trợ hợp lệ | PERMIT đúng field scope, áp masking. |
| Agent xin EXPORT_RAW vì đã có READ | DENY nếu thiếu export grant riêng. |
| UI ẩn field nhưng API trả plaintext | Test thất bại, cần server-side projection. |
| Nhân viên bị thu hồi assignment sau khi token được phát | Request mới không được đọc theo quyền cũ. |
| Nhãn file nâng từ INTERNAL lên RESTRICTED | PEP không tiếp tục dùng handling policy thấp hơn. |
| Không lấy được classification/assignment | Không trả dữ liệu nhạy cảm; UNKNOWN được xử lý an toàn. |
| Client thay purposeRef thành MARKETING_APPROVED | Không mở rộng quyền nếu registry/workflow không duyệt. |
| Client thay tenantId trong header/query | Không xem được hồ sơ tenant khác. |
| Contact relay token dùng cho đơn không liên quan | DENY theo scope/resource, không coi token như password. |
| Partner A dùng deliveryRef của partner B | Không nhận dữ liệu, không leak existence. |
| Step-up authentication thiếu nhưng xin reveal document | DENY hoặc yêu cầu bước bổ sung theo policy. |
| PDP timeout | Không fail-open đối với dữ liệu nhạy cảm. |
| Obligation masking thất bại | Không trả raw, outcome được audit an toàn. |
| Policy v3 được deploy nhưng consumer chạy v2 | Compatibility gate hoặc từ chối action không hỗ trợ. |
| Field PII mới xuất hiện trong DTO | Không tự lọt vào allowlisted response. |
| Search index ACL chưa refresh | Không bypass current authorization. |
| Queue retry sau khi grant/đơn hết hiệu lực | Consumer revalidate và không phát dữ liệu ngoài scope. |
| Export bulk đang chạy thì grant bị revoke | Có chiến lược dừng/recheck, không coi approval cũ là vô hạn. |
| Retention dueAt đã đến nhưng hold active | Không thực thi xóa trái scope. |
| Record đã DISPOSED nhưng restore backup cũ | Không dùng bản cũ như resource ACTIVE trước reconciliation. |
| Break-glass được dùng đúng/không đúng điều kiện | Scope, approver, expiry và audit được thực thi; ngoài phạm vi bị chặn. |
| GraphQL relation trả customer object | Không lộ field qua nested resolver. |
| BI role được đọc aggregate | Không tự mở connection để tải raw PII. |
| Dữ liệu test/sandbox | Synthetic hoặc quyền/nhãn test được duyệt, không auto-copy production. |

### Tạo test fixtures có ý nghĩa

Đừng chỉ thử một happy path. Cần tạo **cặp tương phản** chỉ khác một thuộc tính: same tenant vs cross tenant; assigned vs unassigned; active vs expired grant; confidential vs restricted; purpose hợp lệ vs không có; raw export vs masked read; current revision vs stale revision.

Test phải đi qua **điểm thực thi thật**, bao gồm database/query layer, API và kênh export, không chỉ unit test của hàm isAllowed() khi chưa có dữ liệu được trả ra.

## 28. Metrics cho kiểm soát truy cập và minimization

| Metric | Điều phản ánh | Dấu hiệu cần điều tra |
| --- | --- | --- |
| **Policy coverage** | Tỷ lệ tài sản/action có policy được duyệt và PEP thực thi | Endpoint mới không có policy. |
| **Unknown decision rate** | Tỷ lệ thiếu/stale thuộc tính cần thiết | Tăng do PIP lỗi hoặc data map thiếu. |
| **Cross-tenant denial** | Các request bị chặn sai tenant | BOLA attempts hoặc client bug. |
| **Assignment mismatch denial** | Request ngoài quan hệ được giao | Query/UI lấy nhầm case hoặc lạm quyền. |
| **Sensitive plaintext readers** | Số người/service thực sự có quyền lấy raw | Tăng dù nhu cầu không đổi. |
| **Reveal/detokenize events** | Quy mô thao tác đặc quyền theo purpose | Tăng bất thường hoặc ngoài giờ/case. |
| **Obligation compliance** | Bao nhiêu kết quả PERMIT đã mask/filter đúng | Failure hoặc bypass PEP. |
| **Policy version drift** | Consumer/PEP chạy chính sách khác version được duyệt | Rollout/rollback không đồng bộ. |
| **Revocation effectiveness** | Quyền bị thu hồi có hiệu lực ở các điểm đọc | Cache/long-running export còn hoạt động. |
| **Field exposure trend** | Số trường nhạy cảm xuất khỏi vùng tin cậy | DTO/schema change làm lộ field mới. |
| **Third-party scope violations** | Egress sai recipient/purpose/field/row | Thiếu contract filtering. |
| **Audit safety** | Log có giữ payload/thông tin nhạy cảm không cần | Debug mode làm rò PII. |
| **Copy/access alignment** | Bản sao có cùng nhãn/quyền/retention cần thiết | Search/index/test/backup bị bỏ sót. |

**Số lần DENY không phải metric chất lượng duy nhất.** Hệ thống có thể rất ít DENY vì đã cấp role quá rộng; khi đó số raw readers, field exposure và khả năng vượt scope mới là bằng chứng đáng chú ý.

## 29. Bài tập tình huống: chính sách xem dữ liệu ticket hỗ trợ

Một nền tảng thương mại điện tử có:

~~~text
support-service:
  ticketRef, tenantRef, assigneeRef, status, issueType
  customerMessage, contactPhone, attachmentRefs, dataLabel

identity-service:
  principalRef, tenantRef, role, accountState, authStrength

order-service:
  orderRef, assignedCarrierRef, deliveryStatus

policy-registry:
  roles and grants, purpose registry, label vocabulary

other-channels:
  support UI, search index, CSV export, AI summarization tool
  notification queue, external carrier portal, backup/test

observed-issues:
  - SUPPORT_AGENT role currently can GET any ticket in the tenant
  - UI masks phone but backend JSON still returns plaintext
  - GET /tickets/{id} does not check assigneeRef
  - export endpoint reuses the READ_TICKET role
  - cache stores PERMIT for 30 minutes without assignment revision
  - document labels can change after OCR review
  - vendor AI receives full ticket object for summaries
  - support leads sometimes need exceptional reveal
~~~

Yêu cầu nghiệp vụ: agent được phân công cần xử lý ticket hiệu quả; trưởng nhóm có thể hỗ trợ trong phạm vi được duyệt; đối tác vận chuyển chỉ cần thông tin về đơn đang giao; analytics cần đếm loại ticket theo tuần; AI summarizer chỉ nên nhận nội dung được duyệt. Mục tiêu bảo mật là **không cấp quyền raw vượt mục đích và không làm mất khả năng hoàn thành nghiệp vụ**.

### Nhiệm vụ

1. Lập **subject–resource–action–context matrix** cho agent, lead, carrier và analytics.
2. Định nghĩa condition kết hợp **role, tenant, assignment, purpose, label, workflow state và action**.
3. Phân biệt các quyền **READ_STATUS, READ_MASKED, REVEAL_CONTACT, DETOKENIZE, EXPORT_RAW, SHARE_PARTNER**.
4. Thiết kế PDP/PEP/PIP/PAP và xác định điểm enforce cho API, search, CSV, queue và AI tool.
5. Đưa ra quyết định khi **classification UNKNOWN**, assignment cũ hoặc policy version không tương thích.
6. Thiết kế **response projection, masking, relay** và cơ chế ngoại lệ reveal có thời hạn.
7. Xử lý revoke trong lúc request/export dài đang chạy và kiểm tra lại trước hành động nhạy cảm.
8. Lập **test matrix**, audit fields và metrics chứng minh quyền xem plaintext thực sự giảm.

### Hướng giải tham khảo

**Câu 1 – Ma trận phạm vi.** Agent có role, same tenant, assigned ticket và purpose hỗ trợ; lead được xem phạm vi team/case sau khi policy kiểm tra. Carrier chỉ xử lý deliveryRef được giao, không được xem support message. Analytics ưu tiên approved aggregate thay raw; AI tool dùng input allowlist và approval recipient theo mục đích.

**Câu 2 – Policy condition.** Một READ_TICKET_CONTENT có thể yêu cầu authenticated principal ACTIVE, role phù hợp, tenant và assignment trùng, ticket còn trạng thái được hỗ trợ, purpose hợp lệ và sensitivity xử lý được. READ_RESTRICTED_ATTACHMENT cần kiểm soát riêng; unknown label hoặc missing assignment không được cho phép full content.

**Câu 3 – Action split.** READ_STATUS thường chỉ trả trạng thái và reference. READ_MASKED không trả phone gốc. REVEAL_CONTACT cần grant đặc biệt, lý do và step-up nếu policy yêu cầu. EXPORT_RAW không được suy từ READ; SHARE_PARTNER dùng recipient/field/row scope riêng.

**Câu 4 – Enforcement.** PAP quản lý policy phiên bản; PIP lấy role/assignment/label/SoR từ nguồn đáng tin; PDP quyết định; PEP tại REST, search, export, notification consumer và AI tool route áp obligations trước khi dữ liệu rời vùng tin cậy. DB RLS có thể làm lớp bảo vệ bổ sung.

**Câu 5 – Safe fallback.** UNKNOWN label/permission hoặc policy mismatch chuyển DENY/PENDING_REVIEW với owner. Không sử dụng cache ALLOW cũ khi assignment hoặc sensitivity đã đổi. Audit reasonRef không ghi raw ticket.

**Câu 6 – Giảm dữ liệu.** Trả các trường tối thiểu; masked phone ở server; ưu tiên contact relay cho thao tác gửi. Gắn quyền reveal với ticket, user, purpose và time window; không tạo grant toàn tenant.

**Câu 7 – Thu hồi.** Thiết kế event invalidation, short-lived grants, source revision hoặc recheck trước export/download/send. Không dùng step-up auth làm lý do bỏ tenant/assignment checks.

**Câu 8 – Kiểm chứng.** Thử cross-tenant, guessed ticketId, wrong assignee, policy label upgrade, stale cache, bulk export, hidden JSON phone, nested GraphQL field, search index và queue retry. Đo số reader có plaintext, số field PII ra khỏi service, số reveal/detokenize và tỷ lệ obligations được thực thi.

## 30. Các sai lầm phổ biến

| Sai lầm | Vì sao không đủ hoặc gây rủi ro | Cách cải thiện |
| --- | --- | --- |
| Đã đăng nhập thì được xem resource | AuthN không phải AuthZ | Kiểm tra action/resource/context tại server. |
| Có role SUPPORT_AGENT thì đọc mọi ticket | Bỏ qua assignment và purpose | RBAC kết hợp ABAC/ReBAC. |
| Chỉ so sánh tenantId từ query string | Có thể giả mạo tenant | Trusted subject/resource binding. |
| Dùng mỗi nhãn CONFIDENTIAL để chọn quyền | Thiếu nhu cầu theo purpose và field | Đánh giá role + purpose + action + label + owner. |
| Role READ đồng nghĩa EXPORT | Bulk export có bề mặt rủi ro khác | Action-specific permissions và approval. |
| UI che số điện thoại là đủ | API/JS/SDK vẫn nhận plaintext | Server-side field projection/masking. |
| Token không đọc được nên có thể chia sẻ rộng | Token có thể linkable hoặc detokenize | Scoped token và quyền USE_FOR_ACTION. |
| Unknown label được coi PUBLIC | Under-classification làm nới quyền | UNKNOWN → deny/review an toàn. |
| PDP có ALLOW là hoàn thành | Obligations ở PEP có thể chưa thực thi | Enforce và audit outcome thật. |
| Cache ALLOW theo role trong thời gian dài | Assignment/revoke/label thay đổi | Version-aware cache và live/revalidation. |
| API được bảo vệ nên queue/job không cần | Luồng nền vẫn có thể lộ raw | PEP trên mọi đường truy cập. |
| Bỏ object-level authorization cho GET by ID | IDOR/BOLA dù đã login | Row/resource authorization ở mọi endpoint. |
| RLS luôn bảo vệ tất cả user | Role bypass và session context có thể sai | Kiểm tra DB roles/pool và các đường bypass. |
| Đặt purposeRef từ client là đủ | Người gọi có thể tự khai mục đích | Xác minh workflow và registry. |
| Step-up auth thay need-to-know | MFA không chứng minh ticket được giao | Kết hợp AuthN strength và business authorization. |
| Đối tác có TLS/NDA nên nhận full record | Payload vẫn có field thừa | Recipient/field/row/time scope. |
| Break-glass là ADMIN_ALL không hạn | Khó kiểm soát và audit | Scoped, time-bound, approved exceptional grant. |
| Policy version cũ chạy khi deploy lỗi | Có thể nới quyền mới bị cấm | Compatibility gate, fail-safe rollback. |
| Một policy cho cả đọc/xóa dữ liệu | Retention/hold/rights khác quyền đọc | Tách workflow và permission theo action. |
| Ghi toàn bộ response vào authz audit | Tạo bản sao dữ liệu nhạy cảm mới | Log metadata, policyRef và outcome. |

## 31. Checklist tự đánh giá

- Tôi giải thích được **policy condition khác authentication, role, policy effect, obligation và data minimization**?
- Có mô hình hóa rõ **subject, resource, action và context** với nguồn thuộc tính tin cậy?
- Đã kết hợp **RBAC với ABAC/ReBAC** khi nhiệm vụ cần tenant, assignment và purpose?
- **READ, MASKED_READ, REVEAL, DETOKENIZE, EXPORT, SHARE, DELETE** có quyền riêng?
- Mọi request được kiểm tra **tenant và object-level authorization**, không tin ID/client attributes?
- Policy có **default deny, xử lý UNKNOWN/INDETERMINATE** và quy tắc kết hợp xung đột rõ?
- Tôi biết **PAP, PIP, PDP, PEP** làm gì và PEP có ở những đường nào?
- **Classification/category và handling policy version** được dùng theo nguồn đang có hiệu lực?
- Unknown label hoặc thiếu assignment không tự bị coi như quyền truy cập PUBLIC?
- Có **purposeRef được chứng thực**, không chỉ chuỗi do client khai?
- Field projection và masking được **thực thi trước khi dữ liệu rời vùng bảo vệ**, không chỉ ở UI?
- Có ưu tiên **API tác vụ, tokenization hoặc aggregate** thay trả plaintext khi đủ nhu cầu?
- Search, GraphQL, file download, webhook, queue, background job và export đều thực thi điều kiện tương ứng?
- Database RLS/ORM/session context có được kiểm tra **bypass, tenant binding và pool isolation**?
- Với thuộc tính động, có **freshness, revision, revocation và revalidation** trước thao tác nhạy cảm?
- Các **obligations bắt buộc** có kiểm chứng, không chỉ gắn vào response PDP?
- Break-glass có **scope, phê duyệt, lý do, thời hạn và audit**?
- Third-party scope có giới hạn **recipient, purpose, field, row, action, thời gian và onward sharing**?
- Trạng thái retention/hold/disposition được xét theo **policy riêng**, không suy thời hạn từ nhãn?
- Policy/schema/label changes có **versioning, compatibility tests và rollback an toàn**?
- Audit có lưu **decision, reasonCode, policyRef và outcome**, không log raw payload?
- Test có **cross-tenant, IDOR, stale assignment, unknown label, cache, export, AI và queue retry**?
- Metrics có chứng minh **số người/service đọc plaintext, số trường PII và bản sao nhạy cảm đã giảm**?
- Môi trường kiểm thử dùng **synthetic data** khi phù hợp và không tự dùng production dump?

**Kết quả học tập mong đợi:** người học có thể thiết kế điều kiện cấp quyền dựa trên subject, resource, action và context; kết hợp vai trò, quan hệ nghiệp vụ, tenant, mục đích và nhãn nhạy cảm; phân biệt policy decision với nghĩa vụ masking/filtering; xây dựng enforcement trên API, database, search, event, export và bên thứ ba; quản trị trạng thái thiếu/stale thuộc tính, phiên bản chính sách, thu hồi và vòng đời dữ liệu; đồng thời chứng minh rằng nguyên tắc **least privilege và data minimization** được thực thi thực tế thay vì chỉ tồn tại trong tài liệu.
