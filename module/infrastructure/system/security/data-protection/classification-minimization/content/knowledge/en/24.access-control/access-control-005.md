# Context-aware access: kiểm soát truy cập theo ngữ cảnh và nhu cầu dữ liệu thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **context-aware access** (kiểm soát truy cập theo ngữ cảnh), phân biệt với xác thực đơn thuần, RBAC tĩnh, least privilege và zero trust.
2. Mô hình hóa quyết định truy cập từ **chủ thể, tài nguyên, thao tác, mục đích, quan hệ nghiệp vụ, nhãn dữ liệu, thời gian, trạng thái phiên, thiết bị và tín hiệu rủi ro**.
3. Xác định **nguồn thuộc tính đáng tin cậy, độ mới, chất lượng, tính toàn vẹn và quyền truy cập** của từng context signal.
4. Thiết kế chính sách **allow, deny, step-up, limit, mask, shorten session, require approval** theo độ nhạy và tác vụ; không coi tín hiệu ngữ cảnh là đặc quyền tự cấp.
5. Kết hợp **RBAC, ABAC, ReBAC, purpose-based access, risk-adaptive access** để giảm trường và bản ghi có thể xem hoặc xuất.
6. Phân rã kiến trúc **Policy Enforcement Point (PEP), Policy Decision Point (PDP), Policy Information Point (PIP) và quản trị chính sách**, kết hợp enforcement tại API, service và database.
7. Thiết kế hạn chế cho **session/token, thiết bị, địa điểm/thời điểm, truy cập từ service account, đối tác, BI/export, log và AI tools**, đồng thời tránh thu quá nhiều dữ liệu ngữ cảnh.
8. Xử lý **context bị thiếu, stale cache, TOCTOU, concurrent assignment change, policy outage, revocation và đường bypass**.
9. Viết ví dụ **Java/Spring Boot-style pseudocode, SQL, YAML, Mermaid, Gherkin và negative tests** có thể chuyển thành bộ kiểm tra kỹ thuật.
10. Đánh giá độ đúng, tính riêng tư, khả năng sử dụng và bằng chứng vận hành của kiểm soát theo ngữ cảnh.

> **Nguyên tắc:** Context-aware access không phải việc thu thập càng nhiều vị trí, dấu vân tay thiết bị hoặc dữ liệu hành vi càng tốt. Đó là **dùng đúng tín hiệu cần thiết, đáng tin cậy và còn hiệu lực để quyết định đúng quyền**, trên đúng bản ghi, trường, thao tác, mục đích và khoảng thời gian. Chính các tín hiệu ngữ cảnh cũng là dữ liệu cần phân loại, giới hạn quyền và retention.

Bài thuộc chương **Access control** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm tới xác định mục đích/phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời.

## 1. Context-aware access là gì?

**Context-aware access** là cách kiểm soát truy cập trong đó quyết định có cho phép một thao tác không được tính từ vai trò cố định duy nhất, mà xét thêm **những thuộc tính liên quan đến yêu cầu và trạng thái hiện tại**.

Một nhân viên hỗ trợ có role SUPPORT_AGENT nhưng vẫn cần trả lời:

- Người này có đang được phân công ticket đó không?
- Ticket có còn hoạt động hay đã chuyển nhóm?
- Hành động là đọc summary, đọc contact hay tải toàn bộ attachment?
- Dữ liệu thuộc tenant, mức nhạy cảm và mục đích nào?
- Phiên đăng nhập có đáp ứng yêu cầu xác thực cho hành động đó không?
- Có đang dùng thiết bị/đường truy cập được chấp nhận cho dữ liệu đó không?
- Quyền tạm thời có hết hạn chưa?
- Có thông tin mới khiến phải yêu cầu approval hoặc từ chối không?

### 1.1. Ví dụ đối chiếu

**RBAC tĩnh đơn giản:**

~~~text
IF actor.role == SUPPORT_AGENT:
    ALLOW READ_TICKET
~~~

Quy tắc này chưa giới hạn **ticket nào, trường nào, mục đích nào và khi nào**.

**Context-aware access có scope:**

~~~text
ALLOW READ_ASSIGNED_TICKET_SUMMARY
IF actor is authenticated
AND actor.role includes SUPPORT_AGENT
AND ticket.tenant_id == actor.authorized_tenant
AND assignmentRegistry.isActive(actor.id, ticket.id)
AND ticket.status in approvedSupportStates
AND purpose == RESOLVE_ASSIGNED_SUPPORT_CASE
AND session.assurance meets action requirement
AND accessGrant is not revoked or expired
THEN return only approved summary fields
~~~

Đây là **policy minh họa**. Trong hệ thống thật, các thuộc tính phải lấy từ **nguồn tin cậy phía server**, và các điều kiện phải được data owner, security owner và các bên liên quan đánh giá trước khi triển khai.

### 1.2. Hai chiều của quyết định

Context-aware access quyết định cả:

1. **Được làm gì?** Đọc, sửa, xuất, chia sẻ, duyệt quyền, khôi phục hay xóa.
2. **Được tiếp xúc bao nhiêu dữ liệu?** Field set, record scope, volume, granularity, purpose, recipients và thời hạn.

Một actor có thể được phép xem trạng thái đơn nhưng không được xem địa chỉ, hoặc được xem địa chỉ sau khi xác minh thêm và chỉ trong nhiệm vụ đang giao.

### 1.3. Context thay đổi theo thời gian

Quyền đang hợp lệ lúc 09:00 có thể không còn hợp lệ lúc 09:05 nếu ticket được chuyển, token hết hạn, thiết bị bị đánh giá không còn đáp ứng điều kiện hoặc permission bị thu hồi. Vì vậy một quyết định hợp lệ **không phải giấy phép vô thời hạn**.

## 2. Phân biệt với RBAC, ABAC, ReBAC và zero trust

| Khái niệm | Đầu vào điển hình | Giới hạn nếu đứng riêng |
|---|---|---|
| **Authentication** | Danh tính được xác minh | Không xác định tài nguyên và thao tác được phép |
| **RBAC** | Vai trò và permission | Có thể bỏ qua assignment, tenant hoặc trạng thái hiện tại |
| **ABAC** | Thuộc tính chủ thể/tài nguyên/hành động/môi trường | Phụ thuộc chất lượng và tính mới của thuộc tính |
| **ReBAC** | Quan hệ như owns, assigned_to, member_of | Quan hệ có thể cũ, bị đổi hoặc không đủ xác định field |
| **Purpose-based access** | Mục đích được phê duyệt | Purpose tự khai không phải bằng chứng được phép |
| **Risk-adaptive access** | Assurance, thiết bị, tín hiệu bất thường | Risk score không thay quyền nghiệp vụ |
| **Context-aware access** | Kết hợp thuộc tính liên quan lúc quyết định | Cần giới hạn, nguồn tin cậy, enforcement và test |
| **Least privilege** | Nguyên tắc giới hạn quyền | Cần cơ chế triển khai như các mô hình trên |
| **Zero trust** | Xác minh liên tục, không tin chỉ vì vị trí mạng | Không tự định nghĩa dữ liệu nào cần thiết |

Context-aware access thường được triển khai bằng **RBAC + ABAC + ReBAC + policy theo mục đích + tín hiệu assurance**. Không cần chọn một mô hình làm giải pháp duy nhất.

### 2.1. Một vị trí mạng không phải đủ

“Đến từ VPN công ty” hoặc “service nằm trong VPC” không chứng minh actor cần raw dữ liệu. Dù mạng đáng tin theo một mức nhất định, vẫn phải kiểm tra resource/record/purpose.

### 2.2. MFA không phải authorization

Một actor vừa dùng MFA vẫn không được xem hồ sơ của người khác nếu không có nhiệm vụ. **Step-up** chỉ nâng assurance cho một hành động đã có cơ sở quyền phù hợp; không chuyển một yêu cầu trái scope thành hợp lệ.

### 2.3. Tín hiệu rủi ro không thay data minimization

Một phiên có rủi ro thấp vẫn nên chỉ nhận dữ liệu cần. Rủi ro thấp không phải căn cứ để trả toàn bộ CustomerEntity.

## 3. Mô hình dữ liệu của một yêu cầu truy cập

Một quyết định có thể được mô tả bằng tuple:

~~~text
request = {
  subject,
  action,
  resource,
  requested_fields,
  requested_record_scope,
  purpose,
  session_context,
  environment_context,
  risk_context,
  policy_version,
  evaluated_at
}
~~~

### 3.1. Các nhóm context

| Nhóm | Ví dụ | Câu hỏi cần đặt |
|---|---|---|
| **Subject** | User/service ID, role, team | Danh tính đã xác minh như thế nào? |
| **Resource** | Asset, field, nhãn dữ liệu, owner | Dữ liệu nhạy cảm đến mức nào? |
| **Action** | VIEW_MASKED, READ_RAW, EXPORT | Mức tác động của thao tác? |
| **Relationship** | Owner, assignment, partner | Quan hệ còn hiệu lực không? |
| **Purpose** | Giao hàng, hỗ trợ, đối chiếu | Có cần dữ liệu cho workflow này? |
| **Tenant/scope** | Tenant, account, case | Có đúng dữ liệu thuộc phạm vi? |
| **Session** | Auth time, MFA assurance, expiry | Phiên có đáp ứng thao tác? |
| **Device** | Managed/trusted posture khi phù hợp | Bằng chứng lấy từ đâu, còn mới không? |
| **Network** | Access path, gateway context | Tín hiệu có thể bị spoof không? |
| **Temporal** | Thời gian, ca trực, grant TTL | Đây là điều kiện cần hay heuristic? |
| **Risk** | Anomaly, sign-in event, policy flags | Có bằng chứng cụ thể hay chỉ điểm ước lượng? |
| **Recipient** | Internal view, vendor, public export | Đích nhận và giữ dữ liệu thế nào? |
| **Volume** | One record/bulk export | Có phải thao tác nhạy cảm hơn? |

### 3.2. Context có thể có mức tin cậy khác nhau

Không nên đánh đồng:

- Định danh actor được xác thực từ security context.
- Partner ID do caller tự gửi trong query parameter.
- Assignment lấy từ hệ thống quản lý giao hàng.
- Timezone do browser gửi.
- Device trust được xác minh từ hệ quản trị thiết bị, nếu có.
- IP header có thể bị giả mạo nếu không được proxy tin cậy xử lý.

Policy engine phải biết **nguồn, tính toàn vẹn và độ mới** của thuộc tính, không chỉ có giá trị.

### 3.3. Thiếu context không có nghĩa tự cho phép

~~~text
IF assignment_registry unavailable
THEN do not assume partner is assigned to every order
~~~

Hành vi có thể là DENY, yêu cầu đánh giá lại, hoặc cho phép **một chế độ giảm chức năng chỉ chứa dữ liệu tối thiểu** nếu đã được phê duyệt cho tình huống lỗi. Không tự fail-open trên dữ liệu nhạy cảm.

## 4. Context, classification và purpose phải đi cùng nhau

Một yêu cầu xem dữ liệu không thể được đánh giá chỉ dựa trên actor và mạng.

### 4.1. Ví dụ classification

Đối với Order Platform:

~~~text
order_id           : BUSINESS_REFERENCE
product_group      : OPERATIONAL
customer_email     : PERSONAL_CONTACT
shipping_address   : PERSONAL_LOCATION
payment_reference  : FINANCIAL_REFERENCE
support_note       : UNSTRUCTURED_POTENTIALLY_SENSITIVE
~~~

Nhãn là ví dụ, cần review thực tế. Một field có thể mang nhiều category; nhãn chưa được đánh giá không được tự hạ xuống PUBLIC.

### 4.2. Mục đích quyết định sự cần thiết

| Field | PHYSICAL_DELIVERY | SUPPORT_TICKET | OPERATIONS_REPORT |
|---|---|---|---|
| order_status | Có thể cần | Có thể cần | Aggregate nếu phù hợp |
| shipping_address | Theo đơn đang giao | Chỉ khi case cần | Không raw |
| customer_email | Không mặc định | Có thể masked/conditional | Không raw |
| payment_reference | Không cần | Chỉ case thanh toán liên quan | Không raw |
| support_note | Không mặc định | Theo case và review | Không raw |
| product_group | Tùy vận hành | Có thể cần | Count theo nhóm |

Ngay cả khi actor có role cho phép đọc dữ liệu nhạy cảm, **field không cần cho purpose vẫn không nên được xuất**.

### 4.3. Context-aware không tạo quyền mục đích mới

Một service có thể gửi:

~~~json
{
  "purpose": "AUDIT",
  "order_id": "DEMO_ORDER",
  "include_all_fields": true
}
~~~

Các giá trị đó không phải chứng cứ rằng mục đích được phép. Backend phải ràng buộc purpose với **định danh workload, workflow, approved operations và data owner decision**.

### 4.4. Dữ liệu được giữ hợp lệ nhưng bị hạn chế truy cập

Legal hold hoặc retention có thể yêu cầu một field còn tồn tại, nhưng actor không được dùng field đó cho marketing/AI hay export vì purpose giữ không đồng nghĩa purpose sử dụng.

## 5. Kiến trúc thực thi: PEP, PDP, PIP và quản trị policy

~~~mermaid
flowchart TD
    U["User / Workload"] --> G["Gateway / Auth"]
    G --> E["PEP: authorize at API/service"]
    E --> D["PDP: evaluate policy"]
    D --> I["PIP: identity, assignment, device, session"]
    D --> C["Catalog: labels + purpose + owner"]
    D --> R["Risk/assurance signals"]
    D --> P["Approved policy registry"]
    D --> X{"Decision"}
    X -- "DENY" --> N["Reject safely + audit"]
    X -- "STEP_UP" --> S["Fresh assurance then reevaluate"]
    X -- "ALLOW_WITH_LIMITS" --> A["Scoped query + field projection"]
    A --> DB[("Source DB / approved view")]
    A --> O["Minimal response / event / export"]
    O --> L["Safe audit + retention"]
~~~

### 5.1. PEP — Policy Enforcement Point

PEP chặn hoặc biến đổi thao tác tại:

- API gateway hoặc BFF.
- Controller/method security.
- Domain service và query adapter.
- Database view/RLS.
- Event publisher/subscription.
- Report/export worker.
- Storage download proxy.
- Tool gateway cho AI/automation.

**Ẩn nút UI không phải PEP đáng tin cậy** nếu API vẫn trả raw.

### 5.2. PDP — Policy Decision Point

PDP đánh giá actor, resource, action, purpose, context và policy version để trả quyết định. Có thể tập trung hoặc nhúng trong service; mô hình tổ chức không quan trọng bằng **tính nhất quán và kiểm thử**.

### 5.3. PIP — Policy Information Point

PIP cung cấp thuộc tính đáng tin:

- Identity provider/session.
- Assignment registry.
- Resource metadata/classification.
- Tenant membership.
- Policy/permission registry.
- Device management/attestation nếu cần.
- Risk signal đã được phê duyệt.

PIP không phải mọi dữ liệu caller gửi. Context không xác minh là **input cần kiểm tra**, không phải truth.

### 5.4. Policy Administration

Quản lý version, approval, change history, owner và rollout. Người có quyền chỉnh policy không tự có quyền **tự duyệt và sử dụng quyền raw** nếu yêu cầu tách nhiệm vụ.

### 5.5. Obligations bên cạnh allow/deny

PDP có thể trả:

~~~json
{
  "decision": "ALLOW_WITH_LIMITS",
  "allowed_actions": ["READ_DELIVERY_SUMMARY"],
  "field_allowlist": ["orderId", "status", "deliveryZone"],
  "record_scope": "ASSIGNED_ACTIVE_ORDERS",
  "max_result_count": 1,
  "expires_at": "2026-12-01T12:00:00Z",
  "audit_reason_code": "ASSIGNED_DELIVERY_PURPOSE"
}
~~~

Đây là output minh họa, **không phải giấy phép sử dụng nếu PEP không thực thi**. PEP phải áp projection, record scope, thời hạn và các giới hạn khác, không chỉ đọc decision=ALLOW.

## 6. Thiết kế decision states rõ ràng

Một chính sách chỉ có boolean allow/deny có thể khó biểu diễn bước xác thực thêm hoặc trả kết quả giảm chi tiết.

### 6.1. Những trạng thái hữu ích

| Decision | Ý nghĩa | PEP phải làm |
|---|---|---|
| DENY | Không có quyền | Chặn, không lộ dữ liệu |
| ALLOW | Hợp lệ trong scope đã đánh giá | Thực thi scope và field projection |
| ALLOW_MASKED | Chỉ được xem biểu diễn che | Không gửi raw rồi mới che ở client |
| ALLOW_DERIVED | Chỉ được nhận giá trị suy ra | Tính toán trong boundary thích hợp |
| ALLOW_WITH_LIMITS | Scope theo bản ghi/số lượng/thời gian | Enforce tất cả giới hạn |
| STEP_UP_REQUIRED | Cần assurance mới | Chưa trả raw trước khi xác minh |
| APPROVAL_REQUIRED | Cần review có thẩm quyền | Giữ yêu cầu chờ, không cấp ngay |
| INDETERMINATE | Không đủ dữ kiện/nguồn lỗi | Safe fallback theo policy, audit |
| NOT_APPLICABLE | Rule không áp dụng | Tiếp tục policy evaluation, không tự ALLOW |

### 6.2. Nguyên tắc kết hợp rules

Nếu một rule cho phép xem summary và một rule cấm raw address, không được chọn quyết định permissive nhất để cho xem mọi field. Cần một **combining algorithm** xác định và được test.

### 6.3. Tránh allow-by-absence

Không có rule cụ thể cho field mới nên tạo yêu cầu review hoặc deny theo policy; **không mặc định field mới đi theo role rộng**.

### 6.4. Các điều kiện cấm và obligations

Một rule **READ_OWN_ORDER_SUMMARY** có thể đồng thời đi với:

- Không được EXPORT_RAW.
- Không được lấy đơn thuộc tenant khác.
- Không trả số điện thoại.
- Giới hạn attachment preview.
- Không lưu request body trong log.
- Token chỉ có hiệu lực trong session và time window phù hợp.

Nếu PEP không thực thi obligations, một quyết định PDP đúng vẫn có thể gây lộ dữ liệu.

## 7. Context chủ thể: identity, role, team và quyền tạm

### 7.1. Identity là điều kiện đầu tiên

Cần xác minh actor là ai hoặc workload nào. Không chỉ dùng user ID trong HTTP header do client tự đặt; dùng security context và các thành phần xác thực tin cậy.

### 7.2. Role chỉ là một thuộc tính

Role SUPPORT_AGENT giúp xác định nhóm tác vụ, nhưng không xác nhận:

- Ticket đang được phân công.
- Trường nào cần cho case.
- Quyền export.
- Grant đã hết hạn.
- Tenant/customer đúng.

### 7.3. Team membership và group nesting

Một user có thể thừa kế quyền qua nhiều nhóm; effective permission cần được review. Khi chuyển nhóm, **quyền cũ phải được xét thu hồi** để tránh privilege creep.

### 7.4. JIT grant

~~~text
ALLOW DOWNLOAD_CASE_EVIDENCE
ONLY IF:
  caseReviewer is assigned
  approval is current
  grant is not revoked
  grant has not expired
  artifact is in case scope
  session assurance meets operation requirement
~~~

Cần nhớ **download** tạo bản sao, có thể cần quyền khác với xem trên viewer.

### 7.5. Tài khoản đặc quyền

Một admin có thể vận hành hệ thống nhưng không mặc định được đọc nội dung cá nhân. Tách **quyền quản lý hạ tầng/policy** khỏi **quyền truy cập raw data** nếu có thể.

## 8. Context tài nguyên: sensitivity, ownership và trạng thái

Một ticket hoặc order có thể đổi trạng thái nhiều lần.

### 8.1. Ví dụ resource context

~~~json
{
  "resource_ref": "DEMO_ORDER_001",
  "tenant_ref": "DEMO_TENANT_A",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL_LOCATION"],
  "business_state": "IN_DELIVERY",
  "assigned_partner_ref": "DEMO_PARTNER_A",
  "policy_version": "ORDER_ACCESS_V2"
}
~~~

Metadata là ví dụ, có thể đã nhạy cảm nếu tiết lộ tên case/ID người liên quan; không tự đưa nguyên resource context vào client.

### 8.2. Ownership không chỉ là so sánh ID từ request

Nếu client tự gửi:

~~~json
{
  "order_id": "DEMO_ORDER_001",
  "owner_id": "DEMO_CUSTOMER_A"
}
~~~

thì owner_id đó không đủ cấp quyền. Backend phải **lấy quan hệ sở hữu từ nguồn tin cậy** hoặc token/claim đã được xác thực và gắn đúng tài nguyên.

### 8.3. Trạng thái nghiệp vụ thay đổi scope

Partner chỉ cần destination khi đơn đang giao. Sau khi giao xong, có thể chỉ được đọc receipt/summary nếu purpose còn hiệu lực; không mặc định đọc địa chỉ mãi.

### 8.4. Field-level sensitivity

Một OrderEntity có thể chứa cả public product category và personal address. Đánh giá duy nhất ở mức record có thể trả **quá nhiều field**. Policy nên tạo **field projection** theo purpose.

### 8.5. Dữ liệu giữ dưới legal hold

Đối với record HELD, policy có thể cho phép một case reviewer xem evidence đúng scope, trong khi một support agent thông thường không có quyền raw; giữ dữ liệu không tạo quyền sử dụng mới.

## 9. Quan hệ nghiệp vụ và record scope

### 9.1. ReBAC trong context-aware access

Quan hệ có thể là:

~~~text
customer_A --owns--> order_001
partner_A --assigned_to--> shipment_001
agent_B --handles--> ticket_077
auditor_C --approved_for--> case_456
~~~

Quan hệ phải có owner, hiệu lực, nguồn và cách thu hồi.

### 9.2. Nguy cơ BOLA/IDOR

Một endpoint:

~~~text
GET /orders/{orderId}/shipping-address
~~~

nếu chỉ kiểm tra role DELIVERY_PARTNER, người gọi có thể thay orderId để xem đơn khác. Context-aware policy phải kiểm tra **assignment của đúng resource tại thời điểm quyết định**.

### 9.3. Quan hệ chỉ tồn tại trong khoảng thời gian

~~~text
assignment(active_from, active_until, status)
~~~

Không nên để **ever_assigned=true** trở thành quyền đọc vĩnh viễn.

### 9.4. Quan hệ có thể bị thay đổi đồng thời

Khi ticket chuyển agent A → B, A có thể đang thực hiện request. Cần xác định **điểm kiểm tra nhất quán** (transaction, version, revalidation trước xuất raw hoặc cơ chế khác) để tránh race.

### 9.5. Tenant isolation

Cả actor lẫn resource đều phải gắn tenant theo nguồn tin cậy. Bất kỳ quy tắc chia sẻ liên tenant nào cần mục đích và approval riêng, không tự suy từ vai trò admin hoặc reporting.

## 10. Session assurance và xác thực thích ứng

### 10.1. Session không phải một điều kiện nhị phân duy nhất

Một request có thể có:

- Thời điểm xác thực gần nhất.
- Phương thức/phân loại assurance đã xác minh.
- Loại token.
- Thời hạn và trạng thái revoke.
- Mức đảm bảo thêm cho thao tác nhạy cảm.
- Session binding hoặc ràng buộc được hệ thống hỗ trợ.

Các thuộc tính này giúp quyết định liệu một thao tác **đã được phép theo nghiệp vụ** có cần step-up trước khi chạy hay không.

### 10.2. Ví dụ step-up

Một support agent được phân công ticket và có thể xem trạng thái bình thường. Khi yêu cầu **DOWNLOAD_RAW_ATTACHMENT**, policy có thể yêu cầu một phiên xác thực đủ mới hoặc bước xác minh bổ sung.

~~~text
IF actor has case permission
AND action == DOWNLOAD_RAW_ATTACHMENT
AND session assurance is insufficient:
    STEP_UP_REQUIRED
ELSE:
    evaluate remaining data and purpose policy
~~~

### 10.3. Step-up không bypass authorization

Sau bước xác minh, **phải đánh giá lại toàn bộ policy**, kể cả assignment, tenant và resource. Step-up thành công không tự cho phép tải attachment của ticket khác.

### 10.4. Auth freshness phải được định nghĩa

“Fresh login” phải có nghĩa cụ thể: nguồn thời điểm, clock tolerance, token constraints và thời hạn theo policy đã duyệt. Không đặt một số phút phổ quát như chuẩn pháp lý hay bảo mật cho mọi hệ thống.

### 10.5. Session fixation và reuse

Không để kết quả step-up của một principal hoặc một resource bị dùng cho actor khác, session khác hoặc thao tác ngoài scope. Liên kết đúng identity/session/action tùy yêu cầu bảo mật.

## 11. Device posture: dùng tín hiệu có kiểm chứng

Device context có thể hữu ích cho thao tác raw nhạy cảm:

- Thiết bị được quản lý nếu chính sách yêu cầu.
- Trạng thái bảo mật được xác thực.
- Chứng chỉ/attestation còn hiệu lực.
- Dấu hiệu nguy cơ ở endpoint theo hệ thống giám sát.
- Chính sách môi trường được áp.

### 11.1. Không tin chuỗi do browser tự nói

~~~json
{
  "managed_device": true
}
~~~

tự nó không phải chứng cứ thiết bị được quản lý. Cần phương án xác thực từ **nguồn posture tin cậy** nếu dùng tín hiệu này trong quyết định.

### 11.2. Freshness của posture

Một thiết bị được đánh giá đạt hôm qua có thể bị thay đổi hôm nay. Policy cần xác định **độ mới chấp nhận được và hành vi khi posture service lỗi** theo thao tác/rủi ro.

### 11.3. Không ép thu dữ liệu thiết bị không cần

Tạo fingerprint nhiều thuộc tính phần cứng/trình duyệt có thể tạo dữ liệu theo dõi người dùng. Nếu có tín hiệu ít chi tiết hơn đáp ứng kiểm soát, ưu tiên tín hiệu đó.

### 11.4. Fallback có thể giảm dữ liệu

Nếu một actor có quyền nghiệp vụ nhưng thiết bị chưa đáp ứng điều kiện xem raw, hệ thống có thể:

- Chỉ cho xem summary/aggregate đã duyệt.
- Yêu cầu dùng môi trường được quản lý.
- Yêu cầu step-up hoặc approval.
- Từ chối raw export.

Không mặc định chuyển sang raw allow để tránh bất tiện.

## 12. Thời gian, địa điểm và mạng: chọn tín hiệu có trách nhiệm

### 12.1. Thời gian

Giờ/ca trực có thể là **ngữ cảnh bổ sung** cho nhiệm vụ, nhưng không nên là điều kiện cấp quyền duy nhất. Một yêu cầu làm ngoài giờ có thể hợp lệ trong sự cố, cần cơ chế exception có thẩm quyền.

### 12.2. Vị trí địa lý

Một số workflow có thể cần xem vùng truy cập để đánh giá rủi ro. Tuy nhiên:

- IP geolocation có thể sai hoặc ở mức rất thô.
- VPN, roaming và mạng di động làm vị trí thay đổi.
- Vị trí chính xác có thể là dữ liệu cá nhân nhạy cảm.
- Phán đoán bất thường dựa trên vị trí có thể sai đối với người di chuyển.

Không dùng địa chỉ IP hoặc tọa độ do client gửi như bằng chứng tuyệt đối về nơi có mặt.

### 12.3. Giảm dữ liệu vị trí

Nếu policy chỉ cần phân biệt **truy cập qua gateway doanh nghiệp** với một đường ngoài, không cần lưu GPS liên tục hoặc lịch sử hành trình người dùng.

### 12.4. Network trust

Một header X-Forwarded-For chỉ đáng dùng trong phạm vi xử lý đúng bởi proxy tin cậy, có cấu hình chặn spoofing và trust chain. Không dùng các HTTP header client tự gửi để cấp quyền nhạy cảm.

### 12.5. Tránh điều kiện mơ hồ

~~~text
ALLOW if request comes from "safe location"
~~~

không có nguồn, độ chính xác hay nghĩa định lượng, sẽ khó kiểm thử và audit. Hãy diễn đạt tiêu chí cụ thể, có owner và phương án khi tín hiệu thiếu hoặc sai.

## 13. Risk-adaptive authorization: từ tín hiệu tới hành động

**Risk-adaptive access** là một cách dùng ngữ cảnh rủi ro để quyết định yêu cầu assurance hoặc hạn chế tương ứng.

### 13.1. Risk score không phải chân lý

Điểm rủi ro có thể xuất phát từ model/heuristic và có false positive hoặc bị khai thác. Cần:

- Xác định tín hiệu nào được phép dùng.
- Đánh giá độ tin cậy và quyền riêng tư của tín hiệu.
- Ghi model/rule version khi phù hợp.
- Giám sát sai lệch, ngăn chặn oan và khả năng lạm dụng.
- Hạn chế các quyết định tự động không phù hợp cho tác vụ có tác động cao.

### 13.2. Ví dụ mapping

| Access context | Hành động có thể xem xét |
|---|---|
| Quyền nghiệp vụ hợp lệ, dữ liệu ít nhạy cảm | Cho xem projection tối thiểu |
| Quyền hợp lệ, thao tác tải raw nhạy cảm | Step-up/approval theo policy |
| Quan hệ assignment đã kết thúc | DENY bất kể risk score |
| Rủi ro phiên tăng khi đang export | Reevaluate, pause, revoke hoặc giảm scope |
| Tín hiệu thiết bị không còn mới | Recheck hoặc yêu cầu môi trường được duyệt |
| Risk engine tạm lỗi | Safe fallback theo rủi ro và policy |
| Actor thuộc tenant khác | DENY trừ khi có quy tắc chia sẻ đã duyệt |

### 13.3. Không trộn xác thực và quyền nghiệp vụ

Một user có quyền thấp, risk score thấp, thiết bị managed và MFA tốt vẫn **không** được đọc dữ liệu thuộc tenant khác.

### 13.4. Giải thích quyết định

Có thể trả reason codes an toàn:

~~~text
OUT_OF_RECORD_SCOPE
ASSURANCE_TOO_LOW
TEMPORARY_GRANT_EXPIRED
UNAPPROVED_PURPOSE
DEVICE_POSTURE_UNAVAILABLE
POLICY_VERSION_MISMATCH
~~~

Không tiết lộ thông tin chi tiết về data subject hoặc cơ chế phát hiện rủi ro khiến kẻ tấn công dễ lách.

## 14. Context và action: VIEW khác EXPORT

### 14.1. Mức tác động khác nhau

| Action | Tác động | Context nên kiểm tra |
|---|---|---|
| VIEW_SUMMARY | Xem dữ liệu tối thiểu | Ownership/assignment/purpose |
| VIEW_MASKED_CONTACT | Xem một phần | Field need và nhiệm vụ |
| READ_RAW_CONTACT | Xem bản rõ | Justification, assurance, scope |
| UPDATE_DELIVERY_STATUS | Thay đổi nghiệp vụ | Assignment, state transition, role |
| BULK_EXPORT | Tạo bản sao lớn | Approval, purpose, volume, recipient |
| SHARE_WITH_PARTNER | Bên thứ ba nhận | Contract, partner assignment, retention |
| RESTORE_BACKUP | Có thể tái phơi dữ liệu | Privileged role, isolated environment, lifecycle |
| CHANGE_ACCESS_POLICY | Mở rộng quyền | Separation of duties, audit |
| DELETE_DATA | Hủy dữ liệu | Retention/hold checks và authority |

### 14.2. Chia export thành permission riêng

Một agent có thể xem từng đơn được giao, nhưng không nên tự có **EXPORT_ALL_ORDERS**. Các thao tác bulk có risk context riêng, không phải SELECT nhiều lần vô hạn.

### 14.3. Khối lượng cũng là ngữ cảnh

Một API cho phép truy vấn một record nhưng có thể bị lặp hàng nghìn lần. Khi phù hợp, xét **request volume, query pattern và khả năng enumeration**, nhưng tránh lưu raw ID hoặc lịch sử hành vi quá mức cần.

### 14.4. Rate limit không thay authorization

Rate limit giảm tốc độ lạm dụng nhưng một lần đọc sai record vẫn là lỗi truy cập. Cần cả **record/field checks** và giới hạn tần suất phù hợp.

## 15. Context-aware response: ít field hơn thay vì chỉ DENY toàn bộ

### 15.1. Cho phép có giới hạn

Cùng một order nhưng ba actor có thể nhận:

**Khách xem đơn của mình:**

~~~json
{
  "orderId": "DEMO_ORDER_001",
  "status": "IN_DELIVERY",
  "productGroup": "DEMO_CATEGORY"
}
~~~

**Partner đang được giao:**

~~~json
{
  "orderId": "DEMO_ORDER_001",
  "destination": "FAKE_DESTINATION_FOR_ASSIGNED_PARTNER",
  "contactChannel": "APPROVED_CONTACT_ROUTE"
}
~~~

**Reporting workload:**

~~~json
{
  "reportPeriod": "DEMO_WEEK",
  "deliveredOrderCount": 120
}
~~~

Mỗi projection được xác định bởi **mục đích, subject, action và resource scope**, không phải chọn field theo ý caller.

### 15.2. Omit so với mask

Nếu reporting không cần email, hãy **omit field**. Nếu support chỉ cần xác nhận một phần email, policy có thể cho masked representation. Không gửi raw tới trình duyệt rồi mới che UI.

### 15.3. Derived-only access

Một hệ thống chỉ cần biết **đơn đủ điều kiện giao không** có thể nhận boolean theo record đã được phép, thay vì toàn bộ địa chỉ. Nhưng boolean vẫn có thể tiết lộ thông tin; cần record-level authorization và chống enumeration.

### 15.4. Aggregates cũng cần disclosure review

Một tổng số theo vùng/tuần có thể lộ hành vi của nhóm quá nhỏ. Truy vấn chồng lấn và phép trừ giữa các báo cáo cũng cần policy khi có rủi ro.

### 15.5. PEP phải thực thi projection ở server

Một decision ALLOW_WITH_LIMITS vô nghĩa nếu controller tiếp tục serialize OrderEntity. Contract tests phải phát hiện các field mới tự xuất.

## 16. Context của các request bất đồng bộ

Một API có thể đưa tác vụ vào queue, nhưng quyền có thể thay đổi trước khi worker xử lý.

### 16.1. Không sao chép full context vô hạn

Một event không cần đính toàn bộ access token, device fingerprint, request body hoặc bảng quyền. Thay vào đó có thể dùng:

- Job/actor reference đã được kiểm chứng.
- Approved purpose/operation ID.
- Scope version.
- Expiration.
- Tham chiếu policy/approval.
- Minimal record identifier.

Đồng thời bảo vệ các metadata này vì chúng có thể vẫn nhạy cảm.

### 16.2. Reevaluate tại lúc thực thi

~~~text
T1: Agent A được giao ticket và yêu cầu export.
T2: Ticket được chuyển cho Agent B.
T3: Export worker thực sự chạy.
~~~

Nếu job không có approval ngoại lệ phù hợp và vẫn kiểm tra assignment tại T1, có thể xuất dữ liệu cho A dù A đã mất quyền. Cần xác định **authorization thời điểm tạo job và thời điểm thực thi/cấp link**, cùng điều kiện nào phải tiếp tục hợp lệ.

### 16.3. Tránh token sống quá lâu trong queue

Một token đã hết hạn không nên được tái sử dụng vì worker cần chạy trễ. Dùng workload identity và delegation có scope/TTL cụ thể, kiểm tra quyền khi cần.

### 16.4. Event recipient cũng có scope

Một consumer REPORTING không nên nhận full CustomerEntity chỉ vì đang nội bộ. Event schema và subscription permission là enforcement points.

## 17. Service-to-service, partner và quyền workload

### 17.1. Workload là một subject

Notification Service, Retention Worker, Export Job và AI Tool đều có identity/purpose/scope. **Internal service** không đồng nghĩa **trusted for all data**.

### 17.2. Các quyền minh họa

| Workload | Purpose | Permission hẹp |
|---|---|---|
| Notification | Gửi thông báo đơn được phép | Channel/contact reference cần thiết |
| Delivery | Giao đúng assignment | Destination cho active shipment |
| Reporting | Báo cáo vận hành | Approved aggregate view |
| Retention | Quản lý vòng đời | Scoped lifecycle action, không tự export |
| Backup | Sao lưu/restore vận hành | Privileged operation tách khỏi READ_RAW |
| CI runner | Build/test | Repo/job scope, không mặc định secret production |
| Partner adapter | Tác vụ hợp đồng | Partner assignment và hạn truy cập |
| AI tool gateway | Hỗ trợ ticket | Retrieval/tool scope theo actor và case |

### 17.3. Mutual authentication không thay authorization

Một service được xác thực qua mTLS hoặc workload identity vẫn cần permission theo data asset, field/record và purpose.

### 17.4. Đối tác có contract và assignment

Partner A chỉ cần dữ liệu của những đơn đang được giao cho A. Bên nhận không được tự khai partner_id để mở quyền. **Đã gửi dữ liệu sang đối tác** còn kéo theo retention, onward sharing và thu hồi bản sao theo điều kiện liên quan.

### 17.5. CI/CD và admin contexts

Một CI job chạy từ untrusted pull request không nên có quyền deploy production hoặc dùng secret nhạy cảm. Cần đánh giá source trust, job identity, environment, approval và expiry.

### 17.6. Workload identity bị revoke

Khi token/role của một service bị thu hồi, cần đánh giá cache, session và downstream jobs. Không coi rotate credential xong là các bản export cũ đã biến mất.

## 18. Policy-as-code: định nghĩa rule và nguồn context

Một policy quản trị tốt phải chỉ rõ **nguồn tín hiệu được tin cậy, thao tác được phép, giới hạn đầu ra, thời hạn và người chịu trách nhiệm**.

### 18.1. YAML minh họa

~~~yaml
policy_id: ORDER_CONTEXT_ACCESS_V1
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: order_data_owner
approval_state: NEEDS_REVIEW
resource:
  asset_id: commerce.orders
  classification: CONFIDENTIAL
action: READ_DELIVERY_DESTINATION
purpose_id: PHYSICAL_DELIVERY
subject:
  required_role: DELIVERY_PARTNER
  identity_source: VERIFIED_WORKLOAD_OR_USER_SESSION
relationship:
  type: ACTIVE_ASSIGNMENT
  source: FULFILLMENT_ASSIGNMENT_REGISTRY
  tenant_match_required: true
resource_state:
  allowed: [DISPATCHED, IN_DELIVERY]
context_requirements:
  session:
    minimum_assurance: POLICY_DEFINED
    allow_expired_grant: false
  device:
    applicable: WHEN_REQUIRED_FOR_RAW_ACCESS
    source: APPROVED_POSTURE_SERVICE
  risk:
    source: APPROVED_RISK_SIGNALS
    may_require_step_up: true
  freshness:
    assignment: REVALIDATE_AT_ACCESS
    session: POLICY_DEFINED
output_obligations:
  record_scope: ASSIGNED_ACTIVE_ORDER
  field_allowlist:
    - orderId
    - approvedDeliveryDestination
    - necessaryContactChannel
  bulk_export: DENIED
  log_raw_payload: false
error_policy:
  missing_assignment_source: DENY_AND_ALERT
  unknown_field_label: REVIEW_REQUIRED
  risk_service_unavailable: SAFE_FALLBACK_PER_ACTION
lifecycle:
  grant_revocation_check: true
  recipient_retention_policy_ref: RET_DELIVERY_TASK_V1
review_triggers:
  - NEW_FIELD
  - NEW_PURPOSE
  - NEW_RECIPIENT
  - DEVICE_POLICY_CHANGE
  - ASSIGNMENT_SCHEMA_CHANGE
  - SESSION_POLICY_CHANGE
  - RISK_MODEL_CHANGE
  - RETENTION_CHANGE
~~~

Đây là **schema ví dụ**, chưa phải cấu hình được một policy engine bất kỳ thực thi tự động. **NEEDS_REVIEW** nghĩa là chưa có phê duyệt cuối; các giá trị POLICY_DEFINED phải được thay bằng tiêu chí xác định cụ thể theo policy.

### 18.2. Chính sách cần hơn một điều kiện allow

Cần biểu diễn cả:

- Action và field **bị cấm**.
- Record scope, field projection, query/volume limit.
- Độ mới của context và session assurance.
- Quyết định khi nguồn PIP/PDP bị lỗi.
- Purpose, recipient, onward sharing, retention.
- Người duyệt, version, audit và review triggers.

### 18.3. Policy drift

Định nghĩa ở YAML có thể khác quyền thực ở IAM, API, database, broker hoặc BI. Khi thay đổi role và schema, cần **version check, integration tests và effective grant review**, không chỉ kiểm tra cú pháp policy.

## 19. Java/Spring Boot: thực thi tại service

Các ví dụ sau là **pseudocode Java/Spring Boot-style** nhằm minh họa cấu trúc. Chúng chưa có đủ repository implementation, dependency injection, transaction, exception handler hay cấu hình Spring Security để chạy production.

### 19.1. DTO theo tác vụ

~~~java
record DeliveryDestinationResponse(
    String orderId,
    String destination,
    String contactChannel
) {}

record ContextAccessRequest(
    String resourceId,
    String action,
    String approvedPurposeId
) {}
~~~

DTO không chứa toàn bộ OrderEntity, tránh tự trả field mới ngoài mục đích.

### 19.2. Không tin actor từ request body

~~~java
// Pseudocode: actor lấy từ security context đã xác thực.
@GetMapping("/delivery/orders/{orderId}/destination")
public DeliveryDestinationResponse destination(
        @PathVariable String orderId) {
    AuthenticatedActor actor =
        authenticatedActorResolver.requireCurrentActor();
    return deliveryService.readDestination(actor, orderId);
}
~~~

Không lấy partner_id hoặc tenant_id do client tự khai làm bằng chứng quyền.

### 19.3. Kiểm tra context và projection

~~~java
public DeliveryDestinationResponse readDestination(
        AuthenticatedActor actor,
        String orderId) {

    OrderMetadata metadata = orderRepository.findTrustedMetadata(orderId)
        .orElseThrow(NotFoundException::new);

    AccessContext context = contextBuilder.fromTrustedSources(
        actor,
        metadata,
        "READ_DELIVERY_DESTINATION",
        "PHYSICAL_DELIVERY"
    );

    AccessDecision decision = policyDecisionPoint.evaluate(context);

    if (decision.type() == DecisionType.STEP_UP_REQUIRED) {
        throw new StepUpRequiredException();
    }

    if (!decision.allows("READ_DELIVERY_DESTINATION")) {
        throw new AccessDeniedException("Not authorized");
    }

    // Revalidate assignment/status using suitable consistency controls.
    var data = orderRepository.readAssignedDeliveryProjection(
        actor.verifiedPartnerId(),
        orderId,
        decision.verifiedScope()
    ).orElseThrow(NotFoundException::new);

    return deliveryMapper.applyApprovedProjection(data, decision);
}
~~~

### 19.4. Tránh tải raw trước authorization

Nếu controller load cả OrderEntity rồi ghi debug, data có thể lọt vào log trước khi bị từ chối. Nên lấy **metadata cần cho quyết định**, sau đó query **projection đúng field và record scope**; cần test cả đường success/error.

### 19.5. Step-up cần reevaluate

Sau khi user hoàn tất step-up, phải kiểm tra lại **assignment, tenant, purpose, expiry và resource state**; không dùng quyết định cũ để bypass thay đổi.

### 19.6. Error cũng phải giảm dữ liệu

Không trả raw email, address, token hoặc danh sách ticket trong error response. Có thể dùng mã lỗi và trace reference an toàn. Việc dùng HTTP 403/404 cần nhất quán để tránh tiết lộ sự tồn tại của object ngoài scope nếu đây là rủi ro.

## 20. Database: record, column, view và quyền trực tiếp

### 20.1. Scoped query

~~~sql
-- PostgreSQL-like SQL minh họa.
SELECT
    o.order_id,
    o.shipping_address,
    o.necessary_contact_channel
FROM orders o
JOIN active_delivery_assignments a
  ON a.order_id = o.order_id
WHERE o.order_id = :requested_order_id
  AND o.tenant_id = :verified_tenant_id
  AND a.partner_id = :verified_partner_id
  AND a.status = 'ACTIVE'
  AND o.order_status IN ('DISPATCHED', 'IN_DELIVERY');
~~~

Các tham số đã xác minh phải đến từ server-side trusted identity/context. Query chỉ là một lớp enforcement; session assurance và purpose vẫn cần kiểm tra.

### 20.2. Row-Level Security

RLS có thể tăng khả năng hạn chế rows theo tenant/actor, nhưng phải kiểm tra:

- Role owner/admin nào bypass RLS?
- Session attributes có thể bị client ghi đè không?
- Connection pool có reset context giữa request không?
- UPDATE/DELETE/INSERT có được áp đúng?
- View, function hoặc alternate account có bypass không?
- Quyền field/column đã được giới hạn chưa?

**RLS không tự xử lý purpose limitation hoặc output projection.**

### 20.3. View aggregate cho BI

~~~sql
CREATE VIEW order_reporting_summary AS
SELECT product_group, order_status, COUNT(*) AS order_count
FROM orders
GROUP BY product_group, order_status;
~~~

Reporting role có thể chỉ được SELECT view được duyệt, không phải mọi raw field. Vẫn cần kiểm tra **tenant isolation, nhóm nhỏ và khả năng suy luận** trước khi xuất.

### 20.4. Database direct access là đường vòng

API có thể bảo vệ đúng nhưng notebook/BI service account có SELECT raw table vẫn có thể bypass. Cần review effective grants và mọi đường export.

### 20.5. Tính nhất quán

Assignment có thể đổi ngay sau khi service check. Có thể dùng **conditional query, row lock, transaction snapshot hoặc version check** tùy consistency model. Không khẳng định check ở đầu request bảo đảm dữ liệu đúng ở cuối.

## 21. TOCTOU: context đổi giữa kiểm tra và sử dụng

**Time-of-check to time-of-use (TOCTOU)** là khi dữ kiện tạo quyết định ALLOW không còn đúng tại lúc thao tác thực thi.

### 21.1. Ví dụ

~~~text
T1: Partner A được giao order_1.
T2: PDP trả ALLOW.
T3: Order_1 chuyển sang Partner B.
T4: Export worker gửi địa chỉ cho Partner A.
~~~

Nếu policy yêu cầu assignment còn hiệu lực khi phát dữ liệu, luồng này có vấn đề.

### 21.2. Hướng phòng ngừa

- Conditional query gắn assignment hiện hành.
- Optimistic version check hoặc lock.
- Short-lived scoped grant cộng revalidation.
- Worker đánh giá lại quyền lúc chạy.
- Kiểm tra lại trước download hoặc stream segment nhạy cảm.
- Job cancellation/revocation.
- Transactional outbox hoặc sự đồng bộ state phù hợp.

Không thể tạo một transaction chung cho mọi DB, broker, vendor và browser. Hãy nêu **consistency model và residual risk**.

### 21.3. Streaming và WebSocket

Một stream được phép lúc bắt đầu có thể hết quyền giữa phiên. Xem nhu cầu **re-evaluation theo mốc/sự kiện**, lifetime ngắn và dừng phát raw theo chính sách.

### 21.4. Export và download link

Phê duyệt job lúc yêu cầu khác với quyền lúc job chạy và file được tải. Signed URL dài hạn hoặc file được cache có thể khiến revoke khó thực thi. Cần binding tới đúng actor/action/scope và expiry phù hợp.

## 22. Authorization cache và revocation

### 22.1. Các dữ kiện dễ stale

- Role/team membership.
- Assignment/ownership.
- Session assurance và expiry.
- Device posture.
- Risk score.
- Resource classification.
- Purpose/policy version.
- Tenant relationship.

### 22.2. Cache key và invalidation

Cần tính đến:

~~~text
subject
resource / record scope
action
purpose
policy version
relevant session/context version
~~~

Một cache chỉ theo user_id có thể dùng ALLOW của order_A cho order_B. Tuy nhiên thêm field vào key chưa đủ nếu assignment đổi; cần **invalidation, TTL hoặc cache bypass** theo mức rủi ro.

### 22.3. Response cache

Một PDP đã deny đúng vẫn có thể bị bypass nếu CDN/API cache trả response raw của actor khác. Kiểm soát cache theo identity/tenant và loại dữ liệu; tránh cache raw ở nơi không kiểm soát được access.

### 22.4. Revocation lag

Phải xác định và kiểm chứng mô hình thu hồi: revoke tại IAM, token, PDP cache, DB session, async job và download link. Không hứa thu hồi tức thời mọi nơi nếu hệ thống không bảo đảm.

### 22.5. Test

~~~text
GIVEN actor can read resource_A at T1
WHEN assignment is revoked at T2
THEN access stops allowing according to documented revocation semantics
AND old response/cache does not expose data outside scope
~~~

## 23. Tín hiệu thiếu, outage và safe fallback

### 23.1. Những lỗi có thể gặp

- Assignment registry timeout.
- Device posture unavailable.
- Risk source trả UNKNOWN.
- Policy store thiếu version.
- Session/token verifier lỗi.
- Resource chưa có data label.
- Network header không qua trusted proxy.

### 23.2. Không tự fail-open

| Tình huống | Hướng xử lý xem xét |
|---|---|
| Không xác minh actor | DENY |
| Không xác minh ownership/assignment | DENY/defer |
| Field nhạy cảm chưa có policy | DENY/review |
| Risk service lỗi với raw export | Step-up/defer/deny theo policy |
| Device posture bắt buộc nhưng thiếu | Không cấp raw |
| Approved aggregate có thể phục vụ an toàn | Degraded read-only nếu được duyệt |
| Policy store lỗi | Cached approved policy có hạn và scope rõ, hoặc deny |

### 23.3. Break-glass khác lỗi dịch vụ

Quyền khẩn cấp cần quy trình riêng với **identity, reason, scope, expiry, monitoring, post-review**, không tự bật mỗi khi risk/PDP timeout.

### 23.4. Không để outage kéo dài vô hạn một quyền

Cached allow trong chế độ giảm chức năng phải có thời hạn và giới hạn rõ. Unknown không đồng nghĩa allow mãi mãi hoặc “giữ mọi context” mãi mãi.

### 23.5. Error an toàn

Không ghi toàn bộ PDP input/token/fingerprint vào logs để debug outage. Dùng metadata, reason code, trace reference và audit có giới hạn.

## 24. Bảo vệ chính các context signals

### 24.1. Những thuộc tính có thể nhạy cảm

- Vị trí, IP, lịch sử di chuyển.
- Device serial, fingerprint, inventory ứng dụng.
- Sign-in patterns, hành vi tương tác.
- Quan hệ actor–customer/ticket.
- Case assignments.
- Risk scores hoặc security alerts.

### 24.2. Bảng necessity của context

| Kiểm soát | Signal có thể đủ | Không mặc định cần |
|---|---|---|
| Xác thực actor | Verified identity/session | GPS history |
| Kiểm tra partner | Assignment từ service đáng tin | Full customer profile |
| Step-up | Auth time/assurance level | Audio/video liên tục |
| Managed device | Verified posture status | Full personal device inventory |
| Access gateway | Trusted route context | Toàn lịch sử vị trí |
| Abuse monitoring | Safe event metadata | Raw request body |

### 24.3. Purpose và retention riêng

Context signals là một tập dữ liệu cần có **purpose, classification, owner, người đọc, bên nhận, retention và cleanup**. Không tự giữ mãi chỉ vì gọi là “security telemetry”.

### 24.4. Giảm độ chi tiết

Nếu chỉ cần device posture pass/fail từ một nguồn có thể xác minh, không cần lưu serial và danh sách app. Nếu chỉ cần truy cập qua gateway tin cậy, không cần thu tọa độ người dùng.

### 24.5. Độ chính xác và công bằng

GeoIP, risk score, loại thiết bị hoặc giờ hoạt động có false positives và có thể tác động bất cân xứng tới người dùng. Thiết kế cần **khả năng giải thích, review và xử lý ngoại lệ hợp lệ**.

### 24.6. Tránh dùng bảo mật làm lý do theo dõi quá mức

Giảm việc thu hành vi hoặc thiết bị không cần là một phần của chính **data minimization**; context-aware access không chỉ làm tăng số lượng tín hiệu thu thập.

## 25. Logging, audit và monitoring

### 25.1. Audit metadata phù hợp

~~~json
{
  "event_type": "ACCESS_DECISION",
  "actor_reference": "DEMO_ACTOR",
  "resource_reference": "DEMO_ORDER",
  "action": "READ_DELIVERY_DESTINATION",
  "purpose_id": "PHYSICAL_DELIVERY",
  "policy_version": "ORDER_CONTEXT_ACCESS_V1",
  "decision": "DENY",
  "reason_code": "OUT_OF_ASSIGNMENT",
  "occurred_at": "2026-01-01T10:00:00Z"
}
~~~

Không cần ghi raw address, token, MFA code, cookie, device fingerprint hoặc request body.

### 25.2. Đừng log toàn bộ PDP input

PDP có thể có context nhạy cảm; log debug nguyên input dễ tạo bản sao PII. Dùng **audit allowlist**, access scope và retention riêng.

### 25.3. Audit cũng cần authorization

Một security auditor có thể cần metadata theo case/time, không mặc định toàn bộ hồ sơ khách. Event reference cũng có thể liên kết tới cá nhân.

### 25.4. Decision và enforcement outcome

Nếu PDP DENY nhưng cached file vẫn được tải, audit quyết định chưa đủ. Khi có thể, đối chiếu **decision reference, enforcement result và data egress**, không cần raw payload.

### 25.5. Metrics cần ngữ cảnh

Deny tăng có thể do lỗi client, policy drift, user đổi assignment hoặc lạm dụng; không tự kết luận deny cao là bảo mật tốt hay là có nhiều attacker.

## 26. Sharing, BI và quyền người nhận

### 26.1. Recipient là context

Cùng một báo cáo có thể gửi Operations BI, Partner A/B, vendor và public dashboard, nhưng **purpose, record scope, allowed dimensions, export và retention** khác nhau.

### 26.2. Bulk export tách khỏi view

Một actor được xem dashboard không tự được CSV raw hay share link công khai. Kiểm tra approval, volume, exact output contract, recipient và download permissions riêng.

### 26.3. Tính aggregate tại nguồn

Nếu chỉ cần count theo tuần, không xuất email/địa chỉ sang BI. Tuy nhiên aggregate nhóm nhỏ hoặc truy vấn chồng lấn vẫn có thể tiết lộ thông tin; cần disclosure review.

### 26.4. Download links

Signed URLs hoặc file tạm cần giới hạn actor/scope/time và quyền download theo kiến trúc. Một link dài hạn khó thu hồi sau role change.

### 26.5. Bản sao downstream

Revoke API không tự xóa CSV, BI extract, notebook artifact hoặc bản vendor. Phải có retention/deletion và quy trình thu hồi/xử lý riêng theo bản sao.
## 27. Retention, legal hold, backup và môi trường test

### 27.1. Access restriction không thay deletion

Một record bị hạn chế quyền vẫn có thể tồn tại ở DB, log, cache, backup và file xuất. Retention quyết định **khi nào còn căn cứ giữ**, còn context-aware access quyết định **ai được dùng phần nào**.

### 27.2. Held data không tự cho phép raw access

Legal hold có thể yêu cầu bảo toàn chứng cứ cụ thể nhưng không cho phép mọi support agent, BI service hoặc AI tool đọc lại raw evidence. Reviewer phải có case scope, quyền và purpose đúng.

### 27.3. Restore cần áp context hiện hành

Backup có thể chứa trạng thái quyền, assignment hoặc dữ liệu đã bị xóa. Khi restore cần đối soát:

- Effective access policy/role.
- Deletion/restriction ledger.
- Active holds và case scope.
- Tenant/assignment state.
- Field classification và retention.

Không mở quyền dữ liệu chỉ vì snapshot cũ từng được tạo hợp lệ.

### 27.4. Non-production

Developer cần thử nghiệm, nhưng không mặc định có quyền production PII. Dùng **synthetic fixtures** khi có thể. Nếu ngoại lệ dùng production-derived data được duyệt, phải giới hạn trường, bản ghi, môi trường, người nhận và thời hạn, đồng thời có cleanup.

### 27.5. Các đường vòng của quyền

API có thể lọc đúng raw address nhưng một nhân viên lại tải qua APM, object storage hay backup. Cần phân quyền và data minimization cho **mọi nơi dữ liệu được nhân bản hoặc quan sát**.

## 28. AI, RAG và tool authorization theo ngữ cảnh

### 28.1. Prompt không phải policy engine

Một system prompt yêu cầu “chỉ xem ticket của người dùng” không thay kiểm tra ở **retriever, vector store, tool gateway và domain service**.

### 28.2. Retrieval scope

~~~text
GIVEN actor belongs to tenant_A
AND document_B belongs to tenant_B
WHEN retrieval executes
THEN document_B is excluded from retrieved context
AND no tool call can bypass that boundary
~~~

Không chỉ kiểm tra generated answer. Nếu raw document_B được đưa vào prompt nhưng model không nhắc lại, dữ liệu vẫn đã đi qua một boundary không được phép.

### 28.3. Prompt minimization

Support assistant chỉ cần trạng thái ticket nên context builder không mặc định gửi shipping_address, payment_reference và toàn bộ support notes.

### 28.4. Adaptive tool rights

Một AI agent có thể được dùng **READ_TICKET_SUMMARY**, nhưng **EXPORT_CASE_DATA** hoặc **SEND_EMAIL_TO_CUSTOMER** cần quyền/approval riêng theo actor, resource và purpose.

### 28.5. Provider là recipient

Nếu gửi data tới AI provider ngoài, cần review dữ liệu nào, mục đích, hợp đồng/cấu hình, retention và onward sharing. Không suy diễn provider cụ thể luôn lưu hoặc luôn xóa dữ liệu nếu chưa xác minh cấu hình.

### 28.6. Audit an toàn

Không log raw prompt có PII để giải thích một tool bị deny. Dùng action, purpose, resource reference, policy version và reason code thích hợp.

## 29. Threat model cho context-aware access

| Threat | Điểm yếu | Kiểm soát gợi ý |
|---|---|---|
| Header spoofing | Tin client-provided role/IP | Trusted identity và proxy |
| BOLA/IDOR | Chỉ kiểm tra role | Ownership/assignment per object |
| Cross-tenant leak | Thiếu tenant trong query | Scoped query/RLS và test |
| Attribute tampering | Client tự khai posture/purpose | Verified PIP source |
| Stale permission | Cache ALLOW quá lâu | Invalidation/revalidation |
| TOCTOU | Assignment đổi trước lúc xuất | Transaction/version check |
| PDP outage fail-open | UNKNOWN trở thành ALLOW | Safe fallback |
| Overbroad admin | Admin được READ_RAW | Tách quyền quản trị và dữ liệu |
| Bulk enumeration | Lặp READ_ONE hàng loạt | Record checks và volume controls |
| UI-only masking | API vẫn trả raw | Server projection |
| Shared service account | Quyền workload lẫn nhau | Identity riêng, scope ngắn |
| Decision/enforcement gap | PEP bỏ qua obligations | Integration assertions |
| Audit data leak | Log full context | Audit allowlist/redaction |
| Privacy over-collection | Risk engine thu GPS liên tục | Context necessity review |
| AI tool bypass | Prompt được coi là quyền | Tool-side policy |
| Restore/replay old state | Rights/deletion bị đảo | Lifecycle reconciliation |

### 29.1. Năm câu hỏi khi threat-model

1. Có cách **giả mạo hoặc làm stale** tín hiệu context không?
2. Có actor có role đúng nhưng **record/field/purpose sai** không?
3. PDP có thể ra quyết định đúng mà **PEP không áp đủ obligations** không?
4. Có bản sao hay signed link tồn tại sau khi **revocation** không?
5. Bản thân context signals có bị thu thập, lưu hoặc chia sẻ **quá mức** không?

### 29.2. Context-aware không thay security cơ bản

MFA, mTLS hoặc risk score không sửa được SQL query thiếu tenant filter và API serialize full entity. Cần ưu tiên sửa **identity, authorization, data minimization và enforcement**.

## 30. Bộ kiểm thử Context-aware access

Các test sau là **đặc tả**, chưa phải kết quả chạy trên hệ thống thật. Dùng synthetic records và test principals; không dùng dữ liệu cá nhân production để tạo điều kiện rủi ro.

### 30.1. Đúng role, sai assignment

~~~text
GIVEN partner_A has DELIVERY_PARTNER role
AND order_B is assigned only to partner_B
WHEN partner_A requests order_B destination
THEN access is denied
AND no raw destination appears in response or logs
~~~

### 30.2. Assignment đổi sau check

~~~text
GIVEN partner_A is assigned order_A at T1
WHEN order_A is reassigned before sensitive bytes are released
THEN the required context is revalidated
AND partner_A does not receive data outside current scope
~~~

### 30.3. Sai tenant

~~~text
GIVEN support_agent belongs to tenant_A
WHEN it requests tenant_B resources
THEN access is denied across GET, SEARCH, EXPORT and DOWNLOAD
~~~

### 30.4. Step-up không thay quyền

~~~text
GIVEN actor is not assigned ticket_B
WHEN actor completes strong authentication
THEN access to ticket_B remains denied
~~~

### 30.5. Step-up đúng workflow

~~~text
GIVEN actor has approved case permission
AND raw evidence download requires recent assurance
WHEN session assurance is insufficient
THEN step-up is required
AND no raw evidence is emitted before successful reevaluation
~~~

### 30.6. Device signal giả

~~~text
GIVEN caller sends managed_device=true as client JSON
WHEN no trusted posture verification exists
THEN it does not gain privileged raw access
~~~

### 30.7. IP/header giả

~~~text
GIVEN client injects an untrusted forwarded IP header
WHEN network trust policy evaluates access
THEN the header cannot grant privileged access
~~~

### 30.8. PIP không sẵn sàng

~~~text
GIVEN assignment registry is unavailable
WHEN partner requests a raw shipping_address
THEN policy-defined safe fallback is applied
AND raw address is not disclosed
~~~

### 30.9. Policy version drift

~~~text
GIVEN policy v2 removes raw contact permission
WHEN one service still loads policy v1
THEN deployment/runtime checks detect the mismatch
AND old permission is not silently treated as current
~~~

### 30.10. Thêm field mới

~~~text
GIVEN orders adds recipient_personal_note
WHEN partner calls the existing API
THEN this field is absent until an independent approval
~~~

### 30.11. JIT hết hạn

~~~text
GIVEN JIT privilege expires at time T
WHEN the actor accesses raw data at or after T
THEN privileged action is denied
AND stale authorization cache does not allow it
~~~

### 30.12. Wrong action

~~~text
GIVEN actor has VIEW_MASKED_CONTACT only
WHEN actor requests EXPORT_RAW_CONTACT
THEN export is denied
~~~

### 30.13. Cache isolation

~~~text
GIVEN tenant_A previously receives a cached response
WHEN tenant_B requests an unrelated resource
THEN no cache key collision leaks tenant_A data
~~~

### 30.14. Stream dài

~~~text
GIVEN a stream starts under valid permission
WHEN access is revoked during the stream
THEN further restricted events stop according to the
     documented revocation model
~~~

### 30.15. Async job sau khi thu hồi

~~~text
GIVEN an export job was requested before assignment changed
WHEN the job runs or the file is downloaded after revocation
THEN required context is revalidated at the right boundary
~~~

### 30.16. Risk service lỗi

~~~text
GIVEN bulk export depends on approved risk signals
WHEN the risk service becomes unavailable
THEN safe fallback is used
AND actor cannot force ALLOW by omitting risk fields
~~~

### 30.17. Logging privacy

~~~text
GIVEN synthetic context contains FAKE_PRIVACY_MARKER_ADDRESS_A
WHEN allow, deny, timeout and error paths execute
THEN raw marker is absent from unauthorized logs and traces
~~~

### 30.18. Purpose và recipient không khớp

~~~text
GIVEN reporting workload is approved for aggregate counts
WHEN it asks for customer_email under marketing purpose
THEN access is denied
~~~

### 30.19. AI tool isolation

~~~text
GIVEN tenant_A assistant queries a ticket
WHEN retrieval/tool execution runs
THEN tenant_B documents and unapproved raw fields are excluded
     before model input is assembled
~~~

### 30.20. Context minimization

~~~text
GIVEN device policy only requires verified managed-device status
WHEN access decision executes
THEN unnecessary full device inventory and GPS history
     are not collected or retained
~~~

### 30.21. Database bypass

~~~text
GIVEN reporting_db_role can only select from approved aggregate view
WHEN it directly selects orders.customer_email
THEN access is denied
~~~

### 30.22. Restore/replay

~~~text
GIVEN old snapshot contains now-restricted data
WHEN restoring or replaying old events
THEN current authorization and deletion rules are reconciled
AND old permissions do not reopen restricted data
~~~

### 30.23. Luồng hợp lệ vẫn chạy

~~~text
GIVEN partner_A is assigned order_A
AND its purpose, session and scope satisfy policy
WHEN it requests the approved delivery projection
THEN only necessary fields are returned
AND the legitimate task remains available
~~~

### 30.24. Lưu ý về coverage

Một test DENY tại controller không chứng minh database, GraphQL endpoint, batch export, broker hay object storage đều đã được bảo vệ. Phải có **ma trận điểm thực thi và đường dữ liệu** theo phạm vi.

## 31. Metrics, observability và evidence

| Metric | Câu hỏi cần trả lời |
|---|---|
| Policy decision coverage | API/export/DB path nào có PEP? |
| Field projection compliance | Có field ngoài allowlist không? |
| BOLA/cross-tenant findings | Có truy cập sai record/tenant không? |
| Context source freshness | Signal có đủ mới không? |
| PDP/PIP error rate | Decision pipeline có ổn định không? |
| Step-up completion/failure | Control có gây từ chối nhầm không? |
| False-deny/false-allow findings | Policy sai trong trường hợp nào? |
| Revocation propagation lag | Quyền mất bao lâu để thu hồi? |
| Decision cache age | ALLOW có tồn tại sau thay đổi không? |
| Bulk export count/volume | Có hành động lớn ngoài nhiệm vụ? |
| Policy drift | Service nào chạy version cũ? |
| Unreviewed context signals | Signal nào chưa có purpose/retention? |
| Audit raw field exposure | Log có raw context thừa không? |
| AI/tool scope violations | Retrieval/tool có vượt quyền? |
| Partner review coverage | Quyền partner được review tới đâu? |
| Accessibility/false positives | Những actor hợp lệ bị cản không thích đáng? |

### 31.1. Evidence minh họa

~~~json
{
  "test_id": "CONTEXT_ASSIGNED_ORDER",
  "policy_version": "ORDER_CONTEXT_ACCESS_V1",
  "result": "PASS",
  "enforcement_points": ["api_service", "scoped_query"],
  "fixture_type": "SYNTHETIC",
  "raw_sensitive_data_in_evidence": false
}
~~~

**PASS chỉ có ý nghĩa ở điểm thực đã quan sát**, không chứng minh mọi dataflow đều không rò.

### 31.2. Không dùng metrics để thu thập quá mức

Dùng reason codes, aggregate counts và policy IDs khi có thể; không lưu toàn raw GPS, device fingerprint, request body chỉ để xây dashboard an ninh.

### 31.3. Decision và outcome

Cần theo dõi cả **quyết định** và **việc thực thi**. Nếu PDP DENY nhưng cached file vẫn tải được, metric decision alone có thể không phát hiện.

## 32. Case study: Order Platform

### 32.1. Bối cảnh

Hệ thống gồm Customer Web/Mobile, Order Service, Orders DB, Delivery API, Support Portal, Finance Adapter, BI, Log/APM, Backup/Test và AI Support Assistant.

~~~text
order_id
tenant_id
customer_id
product_group
order_status
customer_email
recipient_phone
shipping_address
payment_reference
support_note
assignment_id
completed_at
~~~

### 32.2. Thiết kế ban đầu

- Mọi support agent xem mọi ticket vì role SUPPORT_AGENT.
- Partner có scope orders.read và gửi order_id tùy ý.
- Controller serialize toàn OrderEntity.
- BI có SELECT * trên orders.
- HTTP filter ghi raw body vào APM.
- Export job chạy sau khi assignment hết hiệu lực.
- Policy service timeout thì code ALLOW.

### 32.3. Các nguy cơ

1. BOLA/IDOR do thiếu kiểm tra assignment.
2. Raw PII lộ do full entity serialization.
3. Cross-tenant data access.
4. Quyền cũ được dùng trong async job.
5. Fail-open khi context bị thiếu.
6. BI, APM và backup thành đường vòng raw access.
7. Security telemetry thu quá nhiều vị trí/hành vi.
8. PDP policy không được PEP áp nhất quán.

### 32.4. Thiết kế mục tiêu

| Subject | Action | Context và output |
|---|---|---|
| Customer | READ_OWN_ORDER_SUMMARY | Ownership, tenant, DTO summary |
| Delivery Partner | READ_ASSIGNED_DESTINATION | Active assignment, state, purpose, projection |
| Support Agent | READ_ASSIGNED_TICKET | Ticket assignment, field scope |
| Finance Operator | READ_PAYMENT_REFERENCE | Transaction scope, financial purpose, assurance |
| Reporting Workload | READ_APPROVED_AGGREGATE | Approved view, không raw contacts |
| SRE | VIEW_OPERATIONAL_METADATA | Health/metrics, không mặc định PII |
| Retention Worker | APPLY_LIFECYCLE_ACTION | Approved policy/holds, scope/version |
| AI Support Tool | SUMMARIZE_ASSIGNED_CASE | Retrieval/tool scope, minimal context |
| Backup Operator | CONTROLLED_RESTORE | Privileged flow, reconcile current rights |

### 32.5. Luồng partner

~~~mermaid
flowchart TD
    A["Partner requests destination"] --> B["Verify identity/session"]
    B --> C["Resolve tenant + active assignment"]
    C --> D["Fetch metadata + purpose policy"]
    D --> E{"Context and assurance valid?"}
    E -- "Không" --> F["DENY / safe challenge"]
    E -- "Có" --> G["Scoped DB query"]
    G --> H["Server field projection"]
    H --> I["Minimal response + safe audit"]
~~~

### 32.6. Khi thay assignment

Tại T1 Partner A giao order_123, T2 chuyển cho Partner B. Sau T2, A không được tiếp tục xem raw destination chỉ vì token chưa hết hạn. Cần revalidate theo consistency model.

### 32.7. Khi thêm field

Field mới **delivery_personal_note** không tự đi vào partner response hoặc BI. Cần data owner review category/necessity, rồi cập nhật policy/contract nếu thật sự cần.

### 32.8. Khi report cần thêm chiều nhóm

BI chỉ cần count theo tuần, nhưng một báo cáo nhóm theo vùng nhỏ có thể tiết lộ membership. Context-aware policy cần cả recipient scope và **disclosure review**.

### 32.9. Triển khai theo giai đoạn

1. Inventory actor, asset, API, event, DB, log, downstream recipients.
2. Classify/label field và purpose–necessity mapping.
3. Define permission theo action, assignment, state, session, source trust.
4. Separate DTOs, scoped queries và aggregate views.
5. Implement PEP/PDP/PIP theo quy mô phù hợp.
6. Handle cache invalidation, TOCTOU, async job và outage.
7. Review service grants, BI/export, partner và AI tool.
8. Test allow/deny, wrong tenant, field, device, expiry, log và restore.
9. Monitor drift, revoke stale access và kiểm tra egress.
10. Re-review khi schema, purpose, risk signal hoặc recipient thay đổi.

### 32.10. Đừng chỉ thêm risk engine

Nếu ứng dụng vẫn BOLA và SELECT *, việc thêm MFA/device signal không khắc phục được lỗi gốc. **Record/field/purpose minimization phải được giải quyết cùng enforcement.**

## 33. Sai lầm thường gặp

| Sai lầm | Hậu quả | Khắc phục |
|---|---|---|
| Có role là đủ | Không kiểm tra assignment/tenant | ReBAC/record context |
| MFA xong được đọc mọi record | Assurance không phải quyền | Recheck scope |
| Risk thấp được export raw | Purpose vẫn có thể sai | Necessity và permission |
| Tin VPN/VPC | Workload có thể bị lộ | Verified identity và per-resource |
| Client gửi managed_device=true | Signal giả | Trusted posture |
| IP là vị trí chắc chắn | GeoIP sai/VPN | Dùng signal có giới hạn |
| Thu mọi GPS vì security | Context bị thu thập thừa | Signal minimization |
| ALLOW rồi trả full entity | Field ngoài mục đích | Server projection |
| UI che thì an toàn | API vẫn raw | Wire-level check |
| JWT orders.read cho mọi đơn | BOLA | Per-record checks |
| Chỉ check lúc tạo async job | Quyền thay đổi | Reevaluate lúc chạy/tải |
| Cache ALLOW vô hạn | Stale rights | TTL/invalidation |
| Check assignment trước query là atomic | TOCTOU | Conditional query/version |
| Policy lỗi thì ALLOW | Fail-open | Safe fallback |
| Unknown field thành PUBLIC | Schema mới lộ PII | Deny/review |
| PDP cho limits, PEP bỏ qua | Enforcement gap | Contract/integration tests |
| BI chỉ SELECT là quyền hẹp | SELECT bảng raw vẫn lộ | View/projection |
| Một lần device posture đủ mãi | Context thay đổi | Freshness/recheck |
| Step-up dùng cho mọi action | Nâng scope sai | Bind action/session |
| Log toàn context | Tạo bản sao nhạy cảm | Audit allowlist |
| Admin luôn READ_RAW | Quyền quá rộng | Separation of duties |
| Partner API key được xem mọi đơn | Sai assignment | Scope theo task |
| AI prompt là authorization | Tool có thể bypass | Tool-side policy |
| Restore cũ cho dùng ngay | Stale rights/resurrection | Reconcile lifecycle |
| Deny rate cao là tốt | Có thể false positive | Theo dõi ngữ cảnh |
| Chỉ test happy path | Không phát hiện bypass | Negative tests |
| YAML policy đã đủ | Runtime có thể khác | Effective enforcement QA |

## 34. Bài tập thực hành: Context-aware access cho Order Platform

**Tình huống:** Order Platform xử lý customer, support, delivery partner, BI và AI tool. Hiện backend chỉ kiểm tra role, còn response serialize nguyên entity.

### 34.1. Yêu cầu

1. Lập inventory actor, resource, field, classification, purpose, action.
2. Nêu tối thiểu tám context attributes cùng **trusted source, freshness và retention**.
3. Thiết kế policy READ_ASSIGNED_DELIVERY_DESTINATION cho đúng tenant/assignment/state.
4. Tạo policy DOWNLOAD_CASE_EVIDENCE với step-up/approval phù hợp.
5. Giải thích vì sao step-up không cấp quyền với ticket khác.
6. Quy định hành vi khi assignment PIP/PDP không khả dụng.
7. Thiết kế scoped SQL query và DTO chỉ trả các field cần.
8. Viết response contract khác nhau cho customer, partner và BI.
9. Mô tả race giữa check và assignment change, cơ chế chống TOCTOU.
10. Thiết kế revoke/cache expiry tests.
11. Đề xuất giảm thu GPS/device fingerprint không cần.
12. Thiết kế audit không log raw signals.
13. Viết negative tests cho BOLA, tenant, field, action, time, device spoof, async export.
14. Xử lý retention/legal hold, backup restore và AI tool scope.
15. Đề xuất metrics và evidence nghiệm thu.

### 34.2. Hướng policy

~~~text
ALLOW READ_DELIVERY_DESTINATION
IF:
    actor is a verified delivery partner
    actor and order belong to permitted tenant scope
    active assignment exists for requested order
    order is in delivery stage requiring destination
    purpose is approved PHYSICAL_DELIVERY workflow
    session assurance meets action requirement
    grants are current and not revoked

RETURN:
    approved destination and necessary contact channel only

NEVER:
    return payment_reference, customer history, support_note
    automatically grant bulk export
    trust caller-provided assignment, device or purpose
~~~

### 34.3. Gherkin mẫu

~~~gherkin
Feature: Context-aware delivery access

  Scenario: Role without assignment is insufficient
    Given partner A has DELIVERY_PARTNER role
    And order B belongs to partner B
    When partner A requests order B destination
    Then access is denied
    And raw address is absent

  Scenario: Step-up does not bypass resource permission
    Given agent A is not assigned ticket B
    When agent A successfully completes step-up
    And requests ticket B evidence
    Then access is denied

  Scenario: Assignment change revokes destination access
    Given order A was assigned to partner A
    When order A is reassigned to partner B
    Then partner A cannot read order A destination

  Scenario: Missing assignment context is not an allow
    Given assignment registry is unavailable
    When partner A requests a raw destination
    Then approved safe fallback is applied
    And no raw address is disclosed
~~~

### 34.4. Bằng chứng nghiệm thu

- Purpose–field–actor–operation matrix và reviewed policy.
- PIP source/freshness register, classification và owner.
- PEP enforcement map, DB grants và output contracts.
- Results của allow/deny tests và TOCTOU/revocation checks.
- Marker-based log/payload tests với synthetic data.
- Export/downstream copy và retention mapping.
- Risk/context minimization review.
- Residual risk về outage, signal quality và user impact.

Một bài làm hoàn chỉnh phải có **bằng chứng quyền theo record/field thực sự được enforce**, không chỉ risk score hoặc sơ đồ.

## 35. Checklist triển khai Context-aware access

- [ ] Đã xác định assets, data categories, classification, purpose và owner.
- [ ] Mọi user/workload có identity đáng tin.
- [ ] Các action như VIEW, READ_RAW, EXPORT, SHARE, DELETE, RESTORE và GRANT được phân biệt.
- [ ] Policy kiểm tra tenant, ownership/assignment và record scope.
- [ ] Field projection được áp ở server, không chỉ frontend.
- [ ] Purpose được gắn với workflow, không tin chuỗi tự khai.
- [ ] Mỗi context signal có source, quality, freshness, owner.
- [ ] Context UNKNOWN/unreviewed không tự cho quyền.
- [ ] Role, relationship, session, risk được kết hợp rõ.
- [ ] Step-up không bypass scope; policy được đánh giá lại.
- [ ] Device posture được xác thực khi cần, không tin JSON boolean.
- [ ] Không thu GPS/fingerprint/lịch sử hành vi ngoài nhu cầu.
- [ ] IP/network chỉ là tín hiệu có giới hạn, không chứng minh tuyệt đối.
- [ ] Có đánh giá false positive và cách xử lý actor hợp lệ.
- [ ] PDP trả obligations, PEP áp đủ field/record/action/time.
- [ ] PEP được đặt đúng ở API/service/DB/event/export/tool.
- [ ] Scoped SQL/RLS/view được kiểm tra cả quyền bypass.
- [ ] Cache có key scope, TTL, policy version, invalidation.
- [ ] Có TOCTOU và assignment change tests.
- [ ] Streaming, async job, download link có revalidation phù hợp.
- [ ] JIT/privileged actions có expiry và audit.
- [ ] Outage fallback không fail-open trên dữ liệu nhạy cảm.
- [ ] Unknown field/purpose/classification dẫn tới deny/review.
- [ ] Partner/recipient và onward sharing được kiểm soát.
- [ ] AI retrieval/tool scope được enforce server-side.
- [ ] Audit dùng metadata cần thiết, không raw context signals.
- [ ] Context signals có classification, purpose và retention riêng.
- [ ] Bulk export không thừa kế quyền xem đơn lẻ.
- [ ] Aggregates có disclosure review khi cần.
- [ ] Backup/restore/replay áp quyền và deletion hiện hành.
- [ ] Non-production ưu tiên synthetic, không dùng raw production mặc định.
- [ ] Negative tests gồm wrong record/tenant/action/field/time/device.
- [ ] Positive tests xác nhận task hợp lệ vẫn hoạt động.
- [ ] Có drift/error/revocation/egress monitoring.
- [ ] Schema/purpose/recipient/risk model change kích hoạt re-review.
- [ ] Effective policy được kiểm chứng bằng runtime evidence, không chỉ YAML.

**Ghi nhớ:** **Context-aware access** dùng **đúng tín hiệu ngữ cảnh còn hiệu lực, đáng tin cậy** để giới hạn quyền theo actor, record, field, action, purpose, time và recipient. Muốn áp dụng đúng cần kết hợp **server-side enforcement, policy theo necessity, step-up thích hợp, chống stale/TOCTOU, revocation và negative tests**. Quan trọng không kém, **chính các tín hiệu vị trí, thiết bị, session và risk phải được tối thiểu hóa, phân loại và quản lý retention**, để cơ chế bảo vệ không biến thành nguồn thu thập dữ liệu quá mức.
