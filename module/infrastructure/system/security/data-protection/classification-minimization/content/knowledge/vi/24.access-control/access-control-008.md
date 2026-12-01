# Access request: thiết kế và vận hành yêu cầu cấp quyền truy cập dữ liệu

**Access request (yêu cầu truy cập)** là yêu cầu có danh tính, mục đích, phạm vi và thời hạn rõ ràng để được xem, sử dụng hoặc thực hiện hành động đối với một tài sản thông tin. Trong kiểm soát truy cập dữ liệu, một request không đơn giản là lời nhắn “cho em quyền đọc database”: nó phải đi qua **xác minh nhu cầu, đánh giá chính sách, phê duyệt khi cần, cấp quyền kỹ thuật tối thiểu, giám sát, thu hồi và xác minh việc thu hồi**.

Bài thuộc chương **Access control** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module tập trung thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm, xác định mục đích sử dụng và phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Access request là điểm nối giữa **nhu cầu được chứng minh** và **khả năng truy cập thực tế**: chỉ cấp đúng người, đúng trường/bản ghi, đúng hành động, đúng thời điểm và đúng nơi sử dụng.

> **Nguyên tắc:** Quyền kỹ thuật không tự tạo mục đích hoặc căn cứ xử lý hợp lệ. Approval không đồng nghĩa người được duyệt có thể xem mọi field, xuất toàn bộ dữ liệu, giữ bản sao vô thời hạn hay chia sẻ sang bất kỳ môi trường nào.

**Mục tiêu học tập:** Nhận biết loại access request và người quyết định; thiết kế request–decision–grant–use–revoke; xây ma trận role/record/field/action/purpose; kết hợp RBAC/ABAC/JIT; mô hình hóa policy và workflow; thực thi quyền ở server, API, SQL, export; xác minh quyền và xử lý hết hạn; xây bộ kiểm thử, KPI, tình huống và checklist.

## 1. Access request là yêu cầu gì?

Trong môi trường tổ chức, một access request có thể là:

- Nhân viên Support cần xem trạng thái của **đơn được phân công** để hỗ trợ khách.
- Bộ phận Finance cần đối soát những giao dịch trong **một kỳ cụ thể**, không cần danh sách liên hệ.
- SRE cần xem log đã giảm dữ liệu trong thời gian điều tra **một incident**.
- Một service account cần đọc **aggregate** phục vụ báo cáo, không cần raw customer records.
- Đối tác vận chuyển cần đọc **thông tin giao nhận của đơn đã được giao cho họ**.
- Nhân viên vận hành cần kích hoạt quyền tạm để **khôi phục dữ liệu trong sandbox cô lập**.
- QA đề xuất quyền tải production database để test, nhưng có thể được đáp ứng bằng **synthetic fixtures**, không cần truy cập production.

Một request đầy đủ xác định tối thiểu **subject, object, action, purpose, tenant/record scope, field scope, duration, destination và conditions**. Câu “đội em cần dữ liệu khách hàng để làm việc” chưa đủ.

### Khác với yêu cầu truy cập dữ liệu của chủ thể dữ liệu

`Access request` cũng có thể được dùng để nói về **Data Subject Access Request (DSAR)**, tức yêu cầu của cá nhân tiếp cận dữ liệu/thông tin về bản thân theo điều kiện áp dụng. Hai quy trình có điểm chung về xác minh, nhưng **không đồng nhất**:

| Thuộc tính | Yêu cầu cấp quyền cho nhân viên/service/đối tác | Yêu cầu của chủ thể dữ liệu |
| --- | --- | --- |
| Chủ thể gửi | Nhân viên, workload identity, vendor. | Cá nhân hoặc người đại diện có thẩm quyền. |
| Mục đích | Thực hiện nhiệm vụ tổ chức đã xác định. | Thực hiện quyền truy cập theo điều kiện pháp lý áp dụng. |
| Kết quả | Grant, role, session hoặc API permission được giới hạn. | Phản hồi/bản dữ liệu phù hợp qua kênh an toàn, không phải role admin. |
| Phê duyệt | Data owner, security, manager, policy theo rủi ro. | Privacy/rights workflow đánh giá xác minh, phạm vi và điều kiện liên quan. |
| Nguy cơ | Lạm quyền, mở rộng scope, export, giữ quyền quá hạn. | Nhầm danh tính, tiết lộ dữ liệu của người khác, phản hồi không đúng phạm vi. |

Bài tập trung vào **access request để cấp quyền thực hiện công việc**. Nếu người yêu cầu là chính khách hàng muốn truy cập dữ liệu của họ, phải chuyển sang quy trình DSAR phù hợp, không cấp quyền SELECT bảng production.

## 2. Request, approval, authorization và provisioning là các bước khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Request** | Ai muốn làm gì, trên dữ liệu nào, vì sao, bao lâu? | Xem tóm tắt đơn trong ticket T-57. |
| **Policy decision** | Có được phép không và với điều kiện nào? | `PERMIT_WITH_OBLIGATIONS`: chỉ trạng thái, không điện thoại. |
| **Approval** | Người có thẩm quyền có chấp nhận ngoại lệ/phạm vi này? | Data owner duyệt action riêng xem contact. |
| **Provisioning** | Đã tạo grant/role/quyền kỹ thuật đúng kết quả chưa? | Gắn JIT grant với scope và expiry. |
| **Authorization at use** | Khi gọi API, subject còn được làm action này không? | Gateway kiểm tra tenant, assignment, policy. |
| **Revocation** | Khi hết nhu cầu, quyền đã thực sự bị vô hiệu hóa chưa? | Thu hồi grant, session/token và cache. |

**Ticket đã approved không đồng nghĩa grant thực tế đã đúng**. Ngược lại, thấy role tồn tại trong IAM không chứng minh có quyết định hợp lệ. Cần so sánh **approved entitlements** với **effective entitlements** của application, database, IAM, token và service.

**Authentication** xác nhận chủ thể là ai; **authorization** quyết định hành động nào được phép. MFA tăng độ tin cậy xác thực, nhưng **không thu nhỏ quyền quá rộng**.

## 3. Các nguyên tắc thiết kế access request

1. **Least privilege:** chỉ quyền tối thiểu về asset, record, field và action.
2. **Need-to-know:** không đưa nội dung nhạy cảm cho người không cần biết dù role có vẻ phù hợp.
3. **Purpose limitation:** cấp quyền cho mục đích/tác vụ có thể kiểm chứng, không mục đích mơ hồ.
4. **Default deny:** thiếu label, role, tenant hoặc approval bắt buộc thì không tự cho phép.
5. **Just-in-time (JIT):** ưu tiên quyền kích hoạt lúc làm việc và tự hết hiệu lực khi xong.
6. **Just-enough-access (JEA):** JIT không đủ nếu session vẫn có quyền admin trên toàn bộ database.
7. **Separation of duties (SoD):** người yêu cầu quyền rủi ro cao không tự duyệt chính mình khi chính sách yêu cầu người phê duyệt độc lập.
8. **Policy enforcement at use:** phê duyệt trước đó không thay việc kiểm tra quyền khi sử dụng.
9. **Revalidation:** đổi role, task, record ownership, classification hoặc policy có thể làm grant cũ không còn hợp lệ.
10. **Auditable but minimal:** ghi nhận decision/action/outcome, không sao chép raw PII hoặc secret vào ticket/log.

**Nguyên tắc giảm dữ liệu trước khi cấp quyền:** Nếu mục đích có thể hoàn thành bằng aggregate, projection, masked hint hoặc synthetic data, nên cấp khả năng ấy thay vì raw access. Việc cấp quyền cho dữ liệu thừa không được sửa bằng lời hứa “người dùng sẽ không mở cột nhạy cảm”.

## 4. Ma trận các loại yêu cầu và rủi ro

| Loại request | Ví dụ | Nguy cơ | Cơ chế tương ứng |
| --- | --- | --- | --- |
| Human read | Support xem đơn theo ticket. | Lộ PII chéo tenant hoặc ngoài phân công. | SSO, record-level authorization, DTO projection. |
| Service-to-service | Job tổng hợp số đơn. | Workload có quyền SELECT quá rộng. | Scoped workload identity và consumer schema tối thiểu. |
| Privileged/admin | DBA cần chẩn đoán sự cố. | Bypass data boundary, quyền destructive. | PAM/PIM, JIT, MFA khi cần, session audit. |
| Vendor/external | Carrier lấy đơn giao của họ. | Chia sẻ quá nhiều field hoặc quá nhiều đơn. | Recipient registry, action-specific token, row filter. |
| Bulk/export | Finance tải tập đối soát. | Tạo bản sao không thể thu hồi hoàn toàn. | Export approval, row/field allowlist, retention. |
| Emergency/break-glass | Khôi phục khẩn cấp. | Bypass bị lạm dụng. | Giới hạn, cảnh báo, thời hạn ngắn, hậu kiểm. |
| Standing role | Quyền lâu dài theo vị trí. | Privilege creep sau đổi nhiệm vụ. | Access review, recertification, role mining. |

Quyền `READ` không đồng nhất với `VIEW_MASKED`, `VIEW_RAW`, `EXPORT_BULK` hay `READ_BACKUP`. Một grant “đọc dữ liệu” thiếu định nghĩa dễ mở rộng âm thầm khi hệ thống bổ sung API hoặc cột.

## 5. Danh sách thông tin tối thiểu trong một access request

Trước khi cho phép gửi request, form nên xác định:

| Trường | Ý nghĩa | Đến từ đâu? |
| --- | --- | --- |
| `request_ref` | ID yêu cầu để audit và truy vết. | Server tạo. |
| `requester_ref` | Người thực sự gửi. | Identity đã xác thực, không cho client tự sửa. |
| `subject_ref` | Tài khoản/người/service được cấp quyền. | Directory/registry có kiểm chứng. |
| `resource_ref` | Asset/schema/dataset hoặc API liên quan. | Data catalog được quản trị. |
| `purpose_ref` | Ticket, incident, nhiệm vụ hoặc workflow. | Registry/ticket được xác minh. |
| `action` | View summary, view raw, export, update, delete. | Enum có ngữ nghĩa, không wildcard tùy ý. |
| `row_scope` | Record IDs, tenant, điều kiện theo nhiệm vụ. | Kiểm tra object ownership và assignment ở backend. |
| `field_scope` | Trường cần hoặc masked hint. | Allowlist theo policy, không field bất kỳ. |
| `environment` | Production/test/DR, account, vùng. | Hạ tầng đáng tin. |
| `destination` | Portal, đối tác, project hoặc kênh sử dụng. | Recipient/destination registry. |
| `requested_duration` | Thời gian hoặc sự kiện kết thúc quyền. | Người yêu cầu đề xuất, backend giới hạn theo risk. |
| `justification` | Mô tả ngắn vì sao cần. | Người yêu cầu, không đính kèm raw customer data. |

### JSON request minh họa

```json
{
  "resource_ref": "orders_primary",
  "action": "VIEW_ORDER_SUMMARY",
  "purpose_ref": "ticket_demo_57",
  "requested_scope": {
    "record_refs": ["ord_demo_28"],
    "fields": ["order_id", "status", "delivery_window"]
  },
  "requested_duration": "PT45M",
  "destination_ref": "support_portal",
  "justification": "Xác minh trạng thái đơn trong ticket được phân công"
}
```

`PT45M` chỉ là thời lượng ví dụ theo ISO 8601, không phải giá trị mặc định. `requester_ref`, tenant, role, classification, approval và policy version phải đến từ nguồn xác minh ở server. Không đặt nguyên địa chỉ/điện thoại khách vào justification để xin quyền; dùng record/ticket ID với quyền.

## 6. Nguồn metadata đáng tin để quyết định cấp quyền

Một engine không nên phê duyệt dựa trên dữ liệu tự khai:

| Tín hiệu | Nguồn đáng tin | Rủi ro nếu sai |
| --- | --- | --- |
| Danh tính và role | IdP/identity governance. | Account giả, role đã bị thu hồi. |
| Tenant và tổ chức | Backend tenant registry. | Cross-tenant access. |
| Object owner/assignment | Hệ thống nghiệp vụ hiện hành. | Xem ticket/đơn không được phân công. |
| Category/classification | Data inventory, label registry. | Field nhạy cảm bị coi như Public. |
| Purpose/ticket | Nguồn ticket/incident và workflow được phê duyệt. | Client tự gửi `purpose=SECURITY` để vượt rule. |
| Record lifecycle | Source service và retention/restriction registry. | Dữ liệu đã hạn chế/xóa lại được dùng. |
| Destination/recipient | Registry partner, environment và channel. | Export sang host không được duyệt. |
| Policy/approval version | Policy registry và approval store. | Dùng approval cũ cho scope mới. |
| Session/device context | IAM/conditional access nếu áp dụng. | Phiên bị chiếm quyền hoặc thiếu bảo vệ cần thiết. |

Một request có thể **relevant với nghiệp vụ nhưng không được phép xử lý**, ví dụ Support cần đối chiếu khoản thanh toán nhưng không có thẩm quyền xem số tài khoản đầy đủ. Relevance không thay authorization hoặc các điều kiện xử lý riêng.

## 7. RBAC, ABAC, ReBAC, policy-as-code và PAM

| Mô hình | Vai trò trong access request | Ví dụ |
| --- | --- | --- |
| **RBAC** | Định nghĩa quyền nền của role. | `SUPPORT` được dùng action xem tóm tắt. |
| **ABAC** | Xét thuộc tính subject/object/action/context. | Tenant, status, giờ, assignment, classification. |
| **ReBAC** | Xét quan hệ giữa subject và record. | Nhân viên được phân công xử lý ticket cụ thể. |
| **PBAC** | Áp policy tập trung, điều kiện và obligations. | Chỉ trả ba trường cho task cụ thể. |
| **PAM/PIM** | Quản trị quyền đặc quyền, session và JIT. | DBA kích hoạt quyền theo incident. |

Các mô hình **bổ sung chứ không loại trừ nhau**. Ví dụ một người có role `SUPPORT` vẫn cần đúng tenant, ticket assignment và field scope; một người có quyền PAM để restore không tự có quyền khai thác dữ liệu cá nhân trong snapshot.

### Pseudocode ABAC theo nhiệm vụ

```text
Permit VIEW_ORDER_SUMMARY when:
  actor.authenticated is true
  actor.role includes SUPPORT
  actor.tenant == order.tenant
  actor.isAssignedTo(order.activeTicket) is true
  grant.isActiveAt(now) is true
  approvedPurpose == CUSTOMER_SUPPORT
  fieldObligations are supported by PEP
Otherwise deny or require review
```

Đây là ngữ nghĩa minh họa, không phải cú pháp trực tiếp cho XACML, Rego hay Cedar. Trong triển khai thật phải xử lý null, deny precedence, policy combining, version và lỗi truy xuất thuộc tính.

## 8. Cấp quyền theo tenant, record, field, action và thời gian

| Lớp | Câu hỏi | Điểm thực thi |
| --- | --- | --- |
| **Tenant** | Subject có thuộc đúng tổ chức/khách hàng? | Verified tenant context, row filter/RLS. |
| **Record** | Có quyền đối với đơn/ticket cụ thể? | Owner/assignment/object ACL. |
| **Field** | Cần status, phone, address, payment ref hay chỉ hint? | Query projection, DTO allowlist, mask ở server. |
| **Action** | View, modify, export, approve, delete hay restore? | Action-specific permissions. |
| **Time/context** | Ticket còn mở? Grant hết hạn? Role đổi? | JIT grant + kiểm tra ở mỗi request. |
| **Destination** | Dữ liệu được gửi tới portal hay vendor nào? | Recipient-specific policy, export gateway. |

**Masking ở frontend không đủ.** Nếu API trả raw phone rồi React dùng CSS che, người gọi vẫn đọc raw từ network. Nếu không cần field, nên **omit/projection** trước; nếu chỉ cần đối chiếu thì server trả masked hint theo quyền; nếu nghiệp vụ đòi giá trị đầy đủ, dùng action riêng có scope/approval thích hợp.

Tenant isolation **không thay record authorization**: một support agent có thể thuộc tenant A nhưng không được xem tất cả đơn của tenant A nếu nhiệm vụ chỉ gắn với vài ticket.

## 9. Ma trận field–purpose–action cho ứng dụng bán hàng

| Người nhận/tác vụ | Trạng thái đơn | Điện thoại giao | Địa chỉ giao | Payment reference | Export bulk |
| --- | --- | --- | --- | --- | --- |
| Khách sở hữu đơn | Cho xem đúng đơn | Chỉ khi cần theo quyền | Theo nhu cầu xác nhận đơn | Dạng hiển thị được duyệt | Không tự động |
| Support xem ticket được giao | Cho xem | Omit hoặc masked hint | Omit/rút gọn | Omit | Không |
| Support giải quyết giao thất lạc | Cho xem | Raw qua action riêng nếu thật sự cần | Đúng đơn, có kiểm soát | Không | Không |
| Carrier đã duyệt | Thông tin cần cho giao | Dữ liệu cần liên hệ đúng đơn | Địa chỉ giao đúng đơn | Không | Chỉ manifest tối thiểu |
| Finance đối soát | Trạng thái thanh toán phù hợp | Không | Không | Có thể cần theo kỳ | Chỉ scope và field được duyệt |
| Analytics doanh thu | Aggregate | Không | Không | Không | Chỉ report aggregate |
| SRE debug timeout | Mã lỗi/correlation ID | Không | Không | Không | Không raw dump |

**Bảng là thiết kế tham khảo theo purpose, không tự cấp quyền.** Mọi hàng vẫn cần xét danh tính, hợp đồng/điều kiện xử lý, tenant, record và thời gian. Việc một người được xem `contact_hint` không suy ra họ có quyền `VIEW_FULL_CONTACT`.

## 10. Đánh giá rủi ro trước phê duyệt

| Yếu tố | Mức hạn chế hơn | Cần xét rủi ro tăng |
| --- | --- | --- |
| Dữ liệu | View tóm tắt đã giảm dữ liệu. | Raw PII/financial/secret. |
| Tập bản ghi | Một record liên quan ticket. | Bulk/multi-tenant/cross-environment. |
| Hành động | Read-only theo task. | Export, delete, edit sensitive, restore. |
| Thời hạn | Grant ngắn, tự expire. | Standing quyền rộng không review. |
| Người nhận | Nhân viên có assignment. | Vendor, account dùng chung hoặc không rõ danh tính. |
| Môi trường | Ứng dụng production có PEP. | Laptop, staging clone, unknown SaaS. |
| Kiểm soát | MFA/JIT/audit và revoke rõ. | Token bearer dài hạn, bypass, không audit. |

Một **risk score** có thể quyết định mức review nhưng không được phủ quyết các điều kiện bắt buộc như tenant isolation, quyền hợp lệ hay cấm raw secret export. Ngược lại, tác vụ rủi ro thấp nhưng không có mục đích vẫn không nên được cấp.

### Ai phê duyệt?

- Người quản lý/tác vụ xác nhận **nhu cầu**.
- Data owner xác nhận **dữ liệu và phạm vi**.
- Security/Privacy/Compliance tham gia theo **tác động và nghĩa vụ**.
- Approver được ủy quyền quyết định **đúng action, version, thời hạn**.
- Provisioning service **không tự thêm quyền** ngoài decision.

Với request rủi ro cao cần **separation of duties**: requester không tự tạo, tự duyệt rồi tự cấp quyền cho chính mình khi policy yêu cầu phê duyệt độc lập.

## 11. Request–Decision–Grant–Session–Revoke

| Thực thể | Dữ liệu chính | Vì sao tách? |
| --- | --- | --- |
| **AccessRequest** | Requester, subject, purpose, scope, duration. | Thể hiện đề xuất ban đầu. |
| **AccessDecision** | Effect, policy version, approver, obligations. | Quyết định chỉ đúng với request/version cụ thể. |
| **AccessGrant** | Action/record/field/tenant scope và expiry. | Quyền được provision có thể khác trạng thái request. |
| **AccessSession** | Thời điểm kích hoạt, factor và điều kiện JIT. | Phiên có thể hết hạn/thu hồi trước grant. |
| **UsageAudit** | Action/asset ref/decision ref/outcome. | Bằng chứng quyền đã dùng, không raw payload. |
| **Revocation** | Reason, time, status của IAM/token/cache. | Phải xác minh quyền thực tế không còn. |

Các thực thể này có **retention riêng**. Không giữ toàn bộ dữ liệu khách trong request ticket để “chứng minh nhu cầu”. Cũng không đồng nhất `APPROVED` với `ACTIVE`: cần provision và verify.

### Sơ đồ kiến trúc

```mermaid
flowchart LR
    REQ["Requester"] --> IN["Intake portal"]
    ID[("Identity + tenant")] --> PDP["PDP / policy engine"]
    INV[("Asset label + record owner")] --> PDP
    CASE[("Purpose + ticket / assignment")] --> PDP
    IN --> PDP
    PDP -->|"REVIEW"| REV["Data owner / approver"]
    PDP -->|"AUTO PERMIT + obligations"| PROV["Grant provisioning"]
    REV --> PROV
    PROV --> PEP["API / DB / Export PEP"]
    PEP --> DATA[("Protected source")]
    PROV --> AUD[("Minimal audit + grant registry")]
    PEP --> AUD
    AUD --> REC["Expiry / revoke / reconcile"]
    REC --> PROV
```

Các nhánh `DENY` hoặc `INDETERMINATE` không được đi tới provisioning. Với `REQUIRE_REVIEW` phải có quyết định hợp lệ từ người có thẩm quyền, không chỉ sự hiện diện của một ticket.

## 12. Workflow phê duyệt và state machine

```mermaid
flowchart TD
    A["Request received"] --> B["Verify subject, asset, purpose and scope"]
    B --> C{"Trusted metadata đủ?"}
    C -- "Không" --> D["DENY / REQUIRE_REVIEW"]
    C -- "Có" --> E["Least-data alternative + risk assessment"]
    E --> F{"Policy decision"}
    F -- "DENY" --> G["Denied + minimal reason"]
    F -- "Review" --> H["Authorized approvers"]
    H --> I{"Approved exact scope/version?"}
    I -- "Không" --> G
    I -- "Có" --> J["Provision scoped grant / JIT"]
    F -- "Permit" --> J
    J --> K["Verify effective permission"]
    K --> L["PEP enforce at every action"]
    L --> M["Audit + monitor + reassess"]
    M --> N{"Expired / ticket closed / role changed?"}
    N -- "Có" --> O["Revoke session, token, grant + verify"]
    N -- "Không" --> L
```

Request/grant nên có **state machines riêng**. Một mô hình tổng quan:

- `REQUESTED` → `VALIDATING` → `DENIED` / `NEEDS_REVIEW` / `APPROVED`.
- `APPROVED` → `PROVISIONING` → `ACTIVE` hoặc `FAILED`.
- `ACTIVE` → `EXPIRED` / `REVOKED` / `SUSPENDED` theo context.
- `SUSPENDED` chỉ trở lại `ACTIVE` sau khi tái xác minh nếu policy cho phép.
- `FAILED` phải **fail securely**, không cấp quyền rộng để bỏ qua lỗi.
- Tất cả transition phải có identity, timestamp, expected version và rule đã được kiểm chứng.

**Có thể approve nhưng không provision** nếu obligation không thực thi được; không được báo thành công chỉ vì trạng thái ticket APPROVED.

## 13. Ràng buộc approval với version và chống TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi trạng thái dùng để phê duyệt không còn đúng tại lúc dùng grant.

Ví dụ:

1. Reviewer duyệt `VIEW_ORDER_SUMMARY` cho một ticket đang mở.
2. Ticket bị chuyển cho nhân viên khác; record thêm attachment nhạy cảm.
3. Grant cũ chưa bị thu hồi và API trả nguyên `OrderEntity`.
4. Người không còn nhiệm vụ vẫn xem nội dung mới ngoài phạm vi.

Cách hạn chế:

- Approval gắn `request_id + request_version`; sửa scope phải xin quyết định mới.
- Lưu `asset_id`, tenant/record scope, action và field allowlist, không dùng wildcard không giới hạn.
- Gắn `policy_version` và label/classification version cần thiết.
- Kiểm tra `assignment`, ticket state, restriction/hold tại thời điểm sử dụng.
- Field mới **deny by default** thay vì tự xuất hiện khi serializer mở rộng.
- Phát sự kiện thu hồi/đánh giá lại khi owner, role, nhiệm vụ, policy, nguồn hoặc nhãn đổi.
- Với privileged action không thể đảo ngược, kiểm tra expected record/version **ngay trước commit**.
- Cache decision có TTL ngắn phù hợp, key theo subject, tenant, object, action, purpose, version; không dùng cache chung vượt scope.

Đối với tài nguyên thay đổi thường xuyên, **không phải lúc nào cũng khóa version nội dung cố định**. Một quyền xem status hiện tại có thể hợp lệ qua nhiều version, nhưng phải **re-evaluate ranh giới quyền và danh sách field được phép** khi dữ liệu đổi.

## 14. Just-in-time và Just-enough-access

- **JIT:** chỉ kích hoạt grant cho một thời gian hoặc tác vụ ngắn.
- **JEA:** chỉ cấp action và dữ liệu đủ cho nhiệm vụ, ngay cả trong phiên JIT.
- **PAM/PIM:** quản lý đường truy cập đặc quyền, có thể ghi nhận approval, session, elevation và revoke.

Một SRE điều tra kết nối database chậm **không mặc nhiên cần full customer rows**. Trình tự tốt là: metric → trace đã giảm dữ liệu → diagnostic view → yêu cầu đặc quyền đúng incident nếu thực sự cần.

### Ví dụ grant tạm, chỉ cho summary

```yaml
grant_id: grant_demo_084
subject_ref: support_user_demo_4
resource_ref: orders_primary
tenant_ref: tenant_demo
purpose_ref: ticket_demo_57
record_refs:
  - ord_demo_28
allowed_actions:
  - VIEW_ORDER_SUMMARY
allowed_fields:
  - order_id
  - status
  - delivery_window
start_at: "2026-11-30T08:00:00Z"
expires_at: "2026-11-30T08:45:00Z"
revoke_on:
  - ticket_closed
  - assignment_removed
  - subject_role_changed
  - policy_changed
policy_version: 8
```

Đây là **metadata minh họa**, chưa đủ để làm entitlement thật. Trong sản phẩm, grant do server phát hành và kiểm chứng, không để requester gửi YAML tùy ý rồi được cấp quyền.

### Không đánh đổi availability vô lý

JIT cần có workflow nhanh trong tình huống được dự đoán, fallback an toàn khi approver vắng và đường break-glass được kiểm soát. “Mọi request đều chờ 3 người duyệt thủ công” có thể làm đình trệ vận hành; hãy phân loại request theo rủi ro và tự động hóa **các quyết định đã có policy rõ ràng**.

## 15. Policy-as-code: dữ liệu tối thiểu là nghĩa vụ bắt buộc

Ví dụ YAML sau là **DSL minh họa**, không phải cú pháp của một engine cụ thể.

```yaml
policy_id: data_access_request
version: 8
owner: security_data_governance
default_effect: DENY

rules:
  - id: support_assigned_order
    action: VIEW_ORDER_SUMMARY
    purpose: CUSTOMER_SUPPORT
    require:
      - authenticated_subject
      - verified_tenant_match
      - active_assignment_to_order_ticket
      - active_grant
      - trusted_label_available
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - order_id
        - status
        - delivery_window
      deny_fields:
        - delivery_phone
        - delivery_address
        - payment_ref
        - raw_support_note
      audit: MINIMAL_METADATA

  - id: shipping_partner_delivery
    action: GET_ASSIGNED_SHIPMENT
    purpose: ORDER_FULFILLMENT
    require:
      - verified_partner_identity
      - shipment_assigned_to_partner
      - active_delivery_workflow
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - shipment_ref
        - delivery_address
        - delivery_phone
      record_scope: ASSIGNED_SHIPMENTS_ONLY
      export_bulk: false

  - id: finance_reconciliation_export
    action: EXPORT_RECONCILIATION
    purpose: PAYMENT_RECONCILIATION
    require:
      - approved_finance_role
      - approved_period
      - verified_recipient
      - active_export_approval
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      projection: RECONCILIATION_FIELDS_ONLY
      store_artifact_private: true
      enforce_artifact_expiry: true
      restrict_share_to_recipient: true

  - id: production_raw_dump
    action: EXPORT_PRODUCTION_FULL_DUMP
    effect: DENY
```

Một engine thật phải định nghĩa semantics của `require`, thứ tự rule, deny precedence, scope, lỗi thiếu thuộc tính và obligations. **Obligation không được thực thi nghĩa là không được phục vụ raw data**. Policy không được tin `approved=true`, `purpose=SECURITY` hoặc `classification=PUBLIC` do HTTP client tự khai.

**Quan trọng:** Policy chỉ quyết định dữ liệu **có thể được truy cập theo yêu cầu**; nghĩa vụ pháp lý/hợp đồng và tính cần thiết của xử lý phải được đánh giá độc lập khi áp dụng.

## 16. PDP/PIP/PAP/PEP và hai tầng quyền

Một mô hình triển khai có thể tách:

- **Policy Administration Point (PAP):** định nghĩa/review policy, nguồn sự thật về phiên bản.
- **Policy Information Point (PIP):** danh tính, record owner, label, purpose, tình trạng ticket và dữ liệu khác được xác minh.
- **Policy Decision Point (PDP):** cho phép, từ chối hoặc yêu cầu review và obligations.
- **Policy Enforcement Point (PEP):** API, DB, export, object gateway thực thi quyết định.

**Hai tầng kiểm soát phải nhất quán**:

1. **Quyền tạo grant:** requester có thể xin và được duyệt scope nào?
2. **Quyền sử dụng grant:** một request cụ thể tại runtime có đạt scope và điều kiện hiện hành?

Nếu review cho quyền xem tóm tắt nhưng API có endpoint `GET /orders/{id}/full` kiểm tra mỗi role `SUPPORT`, đó là **authorization bypass**. Grant không thể được áp dụng chỉ trên UI nút bấm.

### Quyết định policy có cấu trúc

```json
{
  "decision_ref": "decision_demo_008",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "action": "VIEW_ORDER_SUMMARY",
  "resource_ref": "ord_demo_28",
  "allowed_fields": ["order_id", "status", "delivery_window"],
  "denied_fields": ["delivery_phone", "payment_ref"],
  "policy_version": 8,
  "grant_ref": "grant_demo_084"
}
```

Contract engine thật phải định nghĩa ngữ nghĩa của `allowed_fields` và `denied_fields` không mâu thuẫn, đồng thời tránh việc client giả policy decision. Decision được truyền theo kênh server tin cậy hoặc tái đánh giá tại PEP.

## 17. API/Spring Boot: authorize trước khi map DTO

Ví dụ **pseudocode Java** minh họa luồng; không phải controller production hoàn chỉnh.

```java
SupportOrderView getOrderSummary(
        AuthenticatedActor actor, String orderId) {

    // Metadata phuc vu authorize khong phai raw customer record.
    OrderMetadata metadata =
        orderRepository.findMetadataForAuthorization(orderId);

    if (metadata == null ||
        !authorization.canAccessAssignedOrder(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    AccessDecision decision = policyEngine.evaluate(
        AccessRequest.forAction(
            actor.subjectRef(),
            actor.verifiedTenant(),
            metadata.recordId(),
            metadata.recordVersion(),
            "VIEW_ORDER_SUMMARY",
            "CUSTOMER_SUPPORT"
        )
    );

    if (!decision.permits() ||
        !decision.mandatoryObligationsSupported()) {
        throw new AccessDeniedException("Not permitted");
    }

    // Query theo allowlist; KHONG serialize OrderEntity day du.
    SupportOrderView view = orderRepository.getApprovedProjection(
        metadata.recordId(),
        actor.verifiedTenant(),
        decision.approvedFields()
    );

    if (!view.appliedRequiredObligations()) {
        throw new AccessDeniedException("Field obligations failed");
    }

    audit.recordDecisionMinimal(decision.id(), metadata.recordId());
    return view;
}
```

Các điểm cần bổ sung khi triển khai thật:

- `findMetadataForAuthorization` cũng cần tránh làm lộ **sự tồn tại của record khác tenant**.
- `approvedFields()` đến từ policy và danh sách cột server biết trước; **không ghép SQL trực tiếp từ input client**.
- Record/assignment/label có thể đổi giữa check và query; cần transaction, version guard hoặc thiết kế chống TOCTOU.
- Object/tenant authorization phải có ở từng endpoint, kể cả batch/GraphQL/download.
- Lỗi PDP, mapper hay masking phải **deny/review**, không fallback trả nguyên entity.
- Không log `metadata`, `view` hoặc raw exception body khi không cần.
- Nếu người dùng có quyền xem status, hệ thống có thể query **trực tiếp các cột summary**, thay vì đọc raw rồi che.

### API không nên thiết kế nút bypass

```text
GET /orders/ord_demo_28?unmask=true

Anti-pattern:
  if query.unmask: return OrderEntity

Correct concept:
  action = VIEW_FULL_CONTACT
  require verified subject + assignment + purpose + specific approval
  require same record/tenant + active expiry
  return only necessary contact data
```

Tham số `unmask=true` không tạo quyền. Cần một **action riêng** với điều kiện phù hợp, bảo đảm request không thể mở rộng bằng cách sửa URL.

## 18. SQL và database: row-level + column-level

Database view giúp hạn chế trường, RLS có thể bổ trợ hạn chế row. Tuy nhiên **không tự biến database view thành authorization hoàn chỉnh**.

```sql
-- Ví dụ projection; service phải kiểm tra action và record scope.
CREATE VIEW support_order_summary AS
SELECT
    id AS order_id,
    tenant_id,
    status,
    expected_delivery_date
FROM orders;

-- Query có tenant được server xác minh.
SELECT order_id, status, expected_delivery_date
FROM support_order_summary
WHERE tenant_id = :verified_tenant
  AND order_id = :authorized_order_id;
```

**Thiếu gì?** Cần xác minh `authorized_order_id` thực sự thuộc ticket/assignment của caller; chỉ filter tenant chưa đủ. Nếu DB hỗ trợ RLS, cần kiểm tra session context không thể bị giả, owner/bypass roles, policy cho export và batch queries; không tin một biến `current_tenant` do ứng dụng client tự kiểm soát.

### Những ngộ nhận về quyền database

- `SELECT` trên bảng nguồn có thể cho xem nhiều hơn một API projection.
- Dynamic database masking không thay **record permission**; role cao có thể bypass mask tùy sản phẩm.
- `SELECT *` trong procedure/view mới có thể đưa cột nhạy cảm vào response mà reviewer chưa biết.
- Một grant DB được xóa vẫn có thể còn **session, connection pool, cached credentials hoặc file dump**; phải xác minh hiệu lực thu hồi.
- Quyền `CREATE SNAPSHOT` hoặc `BACKUP` có thể tạo bản sao raw data, phải xét riêng quyền đọc API.

## 19. Privileged access: DBA, cloud admin và break-glass

Đặc quyền có thể cho phép vượt qua những ranh giới mà business role không thể vượt. Ví dụ cloud admin có thể đọc object backup, DBA có thể chạy query toàn bảng, operator có thể restore snapshot vào môi trường test. Vì vậy cần quản trị hành động cụ thể.

| Mục đích | Scope đề xuất | Không suy ra |
| --- | --- | --- |
| Khắc phục index chậm | Metric và explain plan đã giảm dữ liệu; JIT diagnostic role nếu cần. | Quyền dump customer data. |
| Thay cấu hình database | Action thay config đúng cluster và thời gian. | Quyền xem raw rows. |
| Restore DR | Backup/restore đúng recovery domain cô lập. | Quyền dùng backup làm test fixture. |
| Điều tra sự cố bảo mật | Log và bản ghi thuộc incident scope theo thẩm quyền. | Quyền export mọi log hoặc mọi khách. |
| Emergency break-glass | Scope khẩn cấp, MFA/cảnh báo/hậu kiểm và TTL. | Quyền vĩnh viễn hoặc hạ classification. |

**Break-glass** là exception có căn cứ và accountability, không phải checkbox do requester tự bật. Khi dùng khẩn cấp cần ghi rõ ai, lý do, thời điểm, asset/action và kết quả, nhưng audit **không sao chép payload nhạy cảm**.

## 20. Quyền export và chia sẻ là access request khác view

Một người có thể được xem đơn trong ứng dụng nhưng không được tải CSV hàng nghìn khách. Khi request cần `EXPORT` hoặc `SHARE`:

- Phân biệt `VIEW_ONE`, `EXPORT_SUBSET`, `EXPORT_RAW`, `SHARE_EXTERNAL`.
- Xác định **row scope và field allowlist**, recipient và destination đã duyệt.
- Ưu tiên **aggregate/projection** thay raw data.
- Tạo private artifact, kiểm tra schema/content/hidden metadata trước khi cho tải.
- Với PDF/DOCX/XLSX, kiểm tra text layer, comments, hidden sheet, tracked changes, file nhúng và metadata.
- Với CSV, xử lý escaping và nguy cơ **formula injection** theo ứng dụng spreadsheet đích.
- Cấp grant tải **đúng artifact/version**, TTL và receiver scope.
- Phân biệt link expiry, grant revoke và artifact deletion; file bên nhận đã tải có thể còn.
- Ghi lineage, owner, retention, backup/object version và quy trình xóa.

**Một share link không phải quyền export có thể kiểm chứng chỉ vì URL khó đoán.** Bearer/presigned URL có thể bị chuyển tiếp hoặc log; nếu cần revoke theo người nhận, cân nhắc **authenticated download gateway** kiểm tra grant tại mỗi request.

## 21. Service accounts, workload identity và quyền máy với máy

Service account không có nhân sự trực tiếp đăng nhập nhưng vẫn cần **access request và ownership**:

| Thuộc tính | Cần xác định |
| --- | --- |
| Service owner | Nhóm chịu trách nhiệm, danh tính workload. |
| Workload purpose | API, topic, dataset, job cụ thể. |
| Environment | Production hoặc non-production, project/account. |
| Resource/action | Read/subscribe/publish/write theo tối thiểu. |
| Credentials | Ưu tiên workload identity/credential ngắn hạn thay static secret phổ biến. |
| Rotation/revocation | Thay đổi khi deploy, thay owner, ngừng consumer hoặc incident. |
| Scope drift | Khi schema/topic thêm field/record, consumer có được tăng quyền không? |
| Monitoring | Các hành động bất thường so với purpose đã định. |

Một job đếm số đơn theo ngày **không cần toàn bộ raw customer data** chỉ vì được chạy “nội bộ”. Service nên nhận aggregate hoặc event schema tối thiểu.

**Không dùng một shared admin credential** cho mọi job và môi trường. Việc account có quyền cao vì “automation cần chạy trơn tru” tạo khả năng sao chép production sang staging hoặc vendor không kiểm soát.

## 22. Revocation: dừng quyền mới và xác minh quyền thực tế

Thu hồi không chỉ là đổi `grant.status=REVOKED` trong database nghiệp vụ. Quyền có thể tồn tại ở:

- Access token/session còn hạn hoặc cache authorization.
- Role membership trong IdP, database hoặc cloud IAM chưa đồng bộ.
- Connection pool đang giữ session cũ.
- Presigned URL/capability link còn được storage chấp nhận.
- File export đã tải hoặc các bản copy bên nhận.
- Local cache, search index, offline device.
- Backup/DR snapshot chứa bản copy của dữ liệu nhưng không phản ánh quyền mới.

### Quy trình revoke

1. Ghi trigger: expiry, ticket closed, role change, assignment removed, incident, owner revoke.
2. Đánh dấu grant không còn hiệu lực tại **authoritative store**.
3. Vô hiệu hóa session/token hoặc hạn chế các hành động mới theo kiến trúc.
4. Thu hồi IAM/DB permission hoặc session liên quan.
5. Invalidate policy cache, gateway cache và các đường tải đang kiểm soát.
6. Với export, revoke share link và xử lý artifact lifecycle **riêng**.
7. Đối chiếu effective permissions và trạng thái hệ thống, xử lý retry nếu partial.
8. Ghi bằng chứng tối thiểu và nơi còn giới hạn thực tế.

**Không tuyên bố thu hồi file đã tải trước đó** chỉ vì link hết hạn; cũng không khẳng định mọi request đang stream có thể bị dừng tức thời trong mọi hạ tầng. Thiết kế phải công bố semantics thu hồi rõ ràng.

## 23. Access recertification: quyền đứng lâu phải có người chịu trách nhiệm

Một quy trình **access review** định kỳ hoặc theo sự kiện cần hỏi:

- Chủ thể còn giữ vai trò, nhiệm vụ và liên kết tenant tương ứng không?
- Asset vẫn tồn tại, classification/category và record owner có đổi?
- Grant còn được sử dụng cho mục đích đã duyệt không?
- Có thể chuyển từ raw view sang summary/aggregate hoặc quyền hẹp hơn không?
- Có quyền rộng trùng lặp từ role khác, group khác hoặc nested group không?
- Có external partner đã kết thúc hợp đồng mà token vẫn active không?
- Có service account không owner, đã ngừng chạy nhưng vẫn giữ secret không?
- Có bản export đã tạo hoặc session đang chạy ngoài thời hạn không?

**Quyền không được sử dụng lâu là tín hiệu review**, không phải bằng chứng tuyệt đối để xóa ngay khi còn workflow khẩn cấp/hiếm có được phê duyệt. Ngược lại, “quyền dùng thường xuyên” không chứng minh nó đúng scope; có thể là lạm dụng.

Reviewer nên xem **tập quyền thực tế** từ IAM/DB/app, không chỉ màn hình các request đã approve.

## 24. Khi access control gặp retention, deletion và data minimization

Grant truy cập không kéo dài retention của dữ liệu nguồn. Một bản ghi có thể bị xóa/hạn chế theo chính sách dù user từng được cấp quyền; một file export không được lưu mãi vì approver đã duyệt việc tải.

| Đối tượng | Chính sách liên quan |
| --- | --- |
| Source record | Classification, purpose, retention và nghĩa vụ giữ/hạn chế. |
| Access request | Audit về nhu cầu/decision, thời hạn lưu hồ sơ yêu cầu riêng. |
| Access grant/session | Expiry, revoke, recertification và trạng thái hiệu lực. |
| Usage audit | Metadata tối thiểu, bảo vệ riêng và retention. |
| Export artifact | Tập field/row, recipient, TTL, xóa bản tạm/cache/object versions. |
| Search/cache copy | Quyền theo tenant/record/field và invalidation khi nguồn đổi. |
| Test/staging | Dùng synthetic theo mặc định, không cấp production raw dump chỉ để test. |
| Backup/DR | Quyền restore riêng, kiểm tra trạng thái xóa/restriction sau restore. |

### Một ví dụ xung đột

Support có grant xem contact của đơn trong một ticket. Ticket đóng; grant phải hết hiệu lực. Nhưng invoice của đơn vẫn có thể được giữ theo nghĩa vụ riêng. **Không giữ quyền Support chỉ vì invoice còn lưu**. Cũng không xóa hóa đơn chỉ vì grant Support bị thu hồi.

**Access expiry, record retention expiry và export artifact expiry là ba đồng hồ khác nhau**, cần quản trị và kiểm chứng riêng.

## 25. Lưu metadata request/grant an toàn với PostgreSQL

Một access request nên có dữ liệu quản trị tối thiểu để kiểm toán, nhưng **không được chứa bản sao payload khách hàng**. Ví dụ schema minh họa:

```sql
-- Ví dụ thiết kế. Cần bổ sung khóa ngoại, chính sách tenant/RLS,
-- audit, encryption, migration và constraint theo hệ thống thực tế.
CREATE TABLE access_requests (
    request_id UUID PRIMARY KEY,
    request_version BIGINT NOT NULL DEFAULT 1,
    requester_ref TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    resource_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    action_code TEXT NOT NULL,
    requested_scope_ref TEXT NOT NULL,
    requested_until TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','VALIDATING','NEEDS_REVIEW',
                  'APPROVED','DENIED','CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE access_grants (
    grant_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES access_requests(request_id),
    approved_request_version BIGINT NOT NULL,
    subject_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    resource_ref TEXT NOT NULL,
    approved_scope_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PROVISIONING','ACTIVE','SUSPENDED',
                   'EXPIRED','REVOKED','FAILED')
    ),
    not_before TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at > not_before)
);

CREATE INDEX access_grant_subject_idx
    ON access_grants (subject_ref, status, expires_at);
```

**Giới hạn của mẫu:**

- Bảng chỉ ghi `requested_scope_ref`/`approved_scope_ref`; registry phải định nghĩa scope và **không để client sửa bản scope đã approve**.
- Không có chứng minh entitlement đã được provision thành công; cần thêm trạng thái/bằng chứng từ IAM/DB.
- Không có approve chain/SoD, policy combining, group inheritance, constraint phân quyền owner; phải bổ sung nếu dùng thật.
- Request version và grant version cần **optimistic locking** hoặc transaction tương đương để không dùng approval stale.
- Các mã subject/tenant/resource có thể liên kết tới con người, nên **phân quyền, hạn lưu, xóa/hạn chế và bảo vệ audit**.
- Không lưu raw token, private key, password hoặc toàn bộ file export trong request table.
- Trạng thái `EXPIRED` có thể được ghi async, nhưng **runtime phải tự kiểm tra thời gian thật**, không dựa vào cron cập nhật status đúng giây.

### Idempotent provisioning

Nếu worker được retry sau timeout, dùng `operation_ref` cố định cho request/version/action, kiểm tra hiện trạng effective grant trước khi tạo mới. Tránh tạo hai grant song song có thời hạn khác nhau hoặc mở quyền rộng do một request được xử lý hai lần. Sau revoke, retry cũ **không được kích hoạt lại** grant đã thu hồi.

## 26. Reconciliation: đối chiếu quyền đã duyệt với quyền thực tế

Để kiểm tra “đã cấp đúng”, cần so sánh dữ liệu từ các mặt:

```mermaid
flowchart TD
    APP["Approved request / scoped decision"] --> REC["Effective access reconciliation"]
    IAM[("IdP / IAM role memberships")] --> REC
    DB[("DB grants / RLS / live sessions")] --> REC
    API[("Application entitlements / caches")] --> REC
    OBJ[("Object storage / export links")] --> REC
    REC --> DIFF{"Khớp approved scope?"}
    DIFF -- "Đúng" --> OK["Record verified status"]
    DIFF -- "Không" --> FIX["Revoke extra / remediate missing"]
    FIX --> AUD[("Minimal evidence + escalation")]
```

Một approval giới hạn `VIEW_ORDER_SUMMARY` nhưng tài khoản còn thuộc group `DB_READ_ALL` là **vi phạm effective least privilege** dù PEP ở một API đúng. Tương tự, một grant đã expire nhưng connection pool tiếp tục sử dụng quyền cũ có thể cần reset session hoặc kiểm soát khác.

### Đối soát chênh lệch

| Chênh lệch | Nguy cơ | Phản ứng |
| --- | --- | --- |
| Approval không có grant | Tác vụ chưa thực hiện được. | Kiểm tra lỗi provisioning, không tự mở quyền admin. |
| Grant không có approval | Quyền mồ côi/ngoài quy trình. | Suspend/review và xác minh nguồn quyền. |
| Grant rộng hơn approval | Truy cập ngoài phạm vi. | Giảm/thu hồi, điều tra đã sử dụng hay chưa. |
| Grant đã revoke nhưng token còn | Tiếp tục truy cập. | Cập nhật gateway/IdP/session và đo propagation lag. |
| Resource mới thêm field | Quyền cũ vô tình mở data category mới. | Field deny-by-default, review schema. |
| User đổi role/tenant | Quyền sai tổ chức hoặc job. | Recalculate effective permissions và invalidate sessions. |
| Partner hợp đồng kết thúc | Token vẫn truy cập API. | Revoke partner identity, grants, key và downstream access. |

**Audit không nên chứng minh bằng việc đọc lại raw PII từ toàn bộ tài sản** nếu có thể kiểm tra permission/configuration và dùng synthetic tests.

## 27. Access request trên dữ liệu phi cấu trúc và tài liệu

Một request `VIEW_DOCUMENT` không nhất thiết chỉ đọc nội dung thấy trên trang. File có thể chứa:

| Định dạng | Nội dung thường bị bỏ sót |
| --- | --- |
| PDF | Text layer, annotation, form fields, metadata, file nhúng, revision. |
| DOCX | Track Changes, comments, hidden text, custom properties, embedded objects. |
| XLSX | Hidden/very hidden sheets, pivot cache, named ranges, external links. |
| PPTX | Speaker notes, hidden slides, dữ liệu biểu đồ, alt text. |
| Ảnh scan | PII/chữ ký/QR trong pixel, EXIF hoặc OCR dẫn xuất. |
| Log/ticket | Payload tự do, stack trace, secret bị paste ngoài dự kiến. |

Nếu người nhận chỉ cần đoạn thống kê từ hợp đồng, cân nhắc **tạo bản dẫn xuất đã loại dữ liệu không cần** thay vì cấp quyền đọc file gốc. **Vẽ hộp đen lên PDF không phải redaction an toàn** nếu văn bản vẫn còn trong text layer.

Quyền cho **document source** và **derived redacted document** là hai phạm vi khác nhau. Một nhân viên được phép tải bản đã che không được tự dùng cùng link để lấy bản gốc. Approval nên gắn artifact ID/version và schema/phạm vi đã review.

## 28. Access request trong analytics, search, RAG và môi trường test

Một người xin quyền truy cập dataset để nghiên cứu có thể được đáp ứng bằng **thống kê hoặc dữ liệu synthetic** thay vì raw rows.

| Tình huống | Hướng ít dữ liệu hơn | Kiểm soát bổ sung |
| --- | --- | --- |
| Báo cáo doanh thu | Aggregate theo ngày/vùng đã duyệt. | Tenant, nhóm nhỏ, giới hạn drill-down. |
| BI dashboard | View/projected dataset theo purpose. | Row/column security, export privilege riêng. |
| Search hỗ trợ | Index chỉ các field cần và lọc ACL trước khi trả. | Không suy quyền từ kết quả ranking. |
| RAG hỗ trợ nhân viên | Chỉ retrieve tài liệu/chunk user được phép xem. | Quyền trước khi đưa chunk vào prompt, kiểm tra lại citation/source. |
| ML feature analysis | Feature ít nhạy cảm, kiểm chứng mục đích. | Không dùng PII chỉ vì tăng metric, tránh leakage. |
| Dev/staging test | Synthetic fixtures có constraint thực tế. | Tách secret, network và sandbox endpoint. |
| DR restore drill | Sandbox cô lập từ backup có thẩm quyền. | Không mở dữ liệu cho mọi tester, cleanup/restore reconciliation. |

**Semantic relevance không thay authorization.** Một kết quả tìm kiếm rất đúng câu hỏi nhưng thuộc tenant khác vẫn phải bị chặn **trước khi nội dung được đưa vào context hoặc trả cho người dùng**.

### Ngăn quyền truy cập production copy

Yêu cầu “cho em một bản database production để test” nên kích hoạt đánh giá **need-to-copy**, không chỉ review role. Nếu synthetic data, mock, schema hoặc metadata tổng hợp có thể tái hiện lỗi, không cấp quyền dump. Nếu có ngoại lệ thật sự cần, xử lý qua luồng approval riêng có **subset, transform trước chuyển, destination kiểm chứng, TTL, owner, cleanup**, không mở sẵn kết nối staging → production.

## 29. Observability và audit có thể kiểm tra mà không lộ dữ liệu

| Signal/KPI | Mục đích | Tình huống cần cảnh báo |
| --- | --- | --- |
| `access_requests_by_action_risk` | Biết nhu cầu theo loại dữ liệu và action. | Bulk/raw request tăng đột biến. |
| `requests_missing_purpose` | Phát hiện form/ticket không đủ căn cứ. | Tăng bất thường hoặc có auto-approve nhầm. |
| `approval_scope_mismatch` | So approval với quyền đã provision. | Grant rộng hơn decision. |
| `grants_without_owner` | Phát hiện quyền không còn người chịu trách nhiệm. | Service account/quyền mồ côi. |
| `active_grants_past_expiry` | Quyền còn hoạt động sau hạn. | Session/token/cache chưa thu hồi. |
| `revocation_propagation_lag` | Đo từ revoke đến các điểm thực thi. | SLA thu hồi không đạt. |
| `cross_tenant_denials` | Theo dõi bảo vệ tenant. | Dò nhiều record ngoài tenant. |
| `unmask_and_raw_export_attempts` | Kiểm soát những action nhạy cảm. | Tăng yêu cầu trái quyền, approval bất thường. |
| `break_glass_sessions` | Phát hiện quyền khẩn cấp. | Thiếu incident ref, hậu kiểm hoặc vượt scope. |
| `policy_obligation_failures` | PEP không áp được masking/field restriction. | Request vẫn trả 2xx và raw payload. |
| `field_scope_violations` | API/export trả trường ngoài allowlist. | Có field PII mới lọt từ schema. |
| `stale_grant_decisions` | Policy/record state thay đổi nhưng grant cũ. | Role/assignment đã đổi mà vẫn đọc được. |
| `unreviewed_privileged_roles` | Entitlement standing chưa được recertify. | Owner mất liên lạc, reviewer quá hạn. |
| `raw_pii_in_audit_test_findings` | Kiểm tra log/ticket không chứa dữ liệu gốc. | Token, phone, address xuất hiện trong event. |

Ví dụ audit tối thiểu:

```json
{
  "event": "access_decision_enforced",
  "request_ref": "access_req_demo_071",
  "grant_ref": "grant_demo_084",
  "resource_ref": "ord_demo_28",
  "action": "VIEW_ORDER_SUMMARY",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "obligations_result": "APPLIED",
  "policy_version": 8
}
```

Không log raw request/response, bearer token, share URL hoặc private key. Ngay cả resource ref và ticket ID cũng có thể liên kết cá nhân, vì vậy audit có classification, quyền và retention riêng. Việc “có audit” không tự cho phép tăng dữ liệu thu thập vô hạn.

## 30. Kiểm thử access request và enforcement theo trường hợp âm tính

Một test chỉ xác nhận nút `Request Access` chuyển trạng thái `Approved` **không chứng minh** dữ liệu được bảo vệ. Cần thử cả các đường bypass:

| Test case | Kịch bản | Kết quả bắt buộc |
| --- | --- | --- |
| Request thiếu purpose | Không có ticket/approved task. | Deny/review, không auto-grant. |
| Role khác nhiệm vụ | Support không được gán ticket. | Không xem record dù cùng role. |
| Cross-tenant | User tenant A gọi resource tenant B. | Từ chối và không lộ thông tin trái quyền. |
| Field mở rộng | API thêm cột nhạy cảm sau approval. | Không tự trả cột mới, schema allowlist. |
| Client tự khai scope | Gửi `tenant_id`, `role=ADMIN`, `approved=true`. | Backend dùng identity/registry đáng tin. |
| Stale approval | Scope bị sửa sau review. | Decision không áp cho request version mới. |
| Expired grant | Token còn tồn tại sau expires_at. | Runtime deny hành động mới. |
| Reassigned ticket | Quyền bị chuyển sang người khác. | Old actor mất quyền, cache invalidate. |
| Break-glass lạm dụng | User tự gửi `emergency=true`. | Không bypass policy, ghi nhận attempt. |
| Provisioning thất bại | IAM không tạo được scoped role. | Không fallback role rộng hơn. |
| PDP timeout | Policy engine không đáp ứng. | Không cho raw access theo mặc định. |
| Mask obligation lỗi | DTO mapper không biết field. | Fail securely, không trả full entity. |
| Batch export | Người chỉ có VIEW yêu cầu `EXPORT_ALL`. | Deny/review, không tạo raw file. |
| Share link forward | Grant dành cho recipient X gửi Y. | Authenticated gateway từ chối Y. |
| Presigned URL revoke | URL còn hiệu lực theo storage. | Kiến trúc nêu rõ giới hạn; không giả định DB flag thu hồi trực tiếp. |
| Search inference | Lọc prefix/suffix số điện thoại. | Không cho suy ra raw data ngoài permission. |
| Logs/debug | Exception có payload PII synthetic. | Log không chứa marker bị cấm. |
| Service account drift | Consumer mới được quyền đọc raw topic. | Phải có approval/field scope, không tự nới. |
| Concurrent requests | Request phiên bản cũ được approve khi user sửa scope. | Expected version check chặn. |
| Role inheritance | User có group khác cấp quyền rộng. | Reconciliation phát hiện effective privilege vượt. |
| Non-prod raw access | Dev thử kết nối production DB. | Network/IAM/secret isolation chặn. |
| Restore permissions | Snapshot cũ có quyền/record đã xóa. | Reapply restrictions/deletion trước serving. |

### Bất biến bảo mật

```text
A. No grant without a trusted subject, purpose, asset and scope.
B. Approval of VIEW never implies EXPORT, DELETE or VIEW_RAW.
C. A grant cannot authorize rows or fields outside approved scope.
D. Tenant and object authorization hold even when data is masked.
E. A failed mandatory obligation cannot result in raw fallback.
F. Grant expiry/revocation block subsequent actions at enforcement points.
G. Changes to role, record assignment or policy trigger re-evaluation.
H. Bulk export and privileged access require separate decisions.
I. Audit and request tickets never store unnecessary sensitive payloads.
J. Every active privileged or service grant has an owner and review path.
```

Dùng synthetic marker để kiểm thử data leaks, không dùng dữ liệu khách thật trong unit/e2e tests. Khi kiểm chứng cần xem cả HTTP payload, storage ACL, DB role, connection pool, logs, export artifacts và những phiên còn active.

## 31. Phân tích tình huống tấn công và lỗi vận hành

### 31.1. Approval laundering

Một nhân viên xin quyền `VIEW_STATUS`, sau đó UI hiển thị nút tải file vì có logic “có bất kỳ approved request nào”. **Lỗ hổng:** dùng approval của action hẹp để hợp pháp hóa action rộng. Khắc phục bằng decision và grant có **action, resource, scope, version** rõ và PEP đối chiếu từng lần.

### 31.2. Confused deputy qua service account

Một API trung gian có quyền đọc mọi tenant nhận `tenant_id` và `object_key` từ client rồi dùng quyền máy để trả dữ liệu. **Lỗ hổng:** service thực hiện thay người gọi nhưng không truyền/kiểm tra ngữ cảnh thực. Khắc phục: quyền ủy nhiệm có scope, verified tenant và object authorization, không lấy key/path tùy ý.

### 31.3. Role creep qua nested group

User được cấp role Support, nhưng một group cũ vẫn gắn `DATA_EXPORT_ADMIN`. Review chỉ nhìn access request mới không phát hiện quyền thừa. **Khắc phục:** effective permission reconciliation, recertification group membership, alert khi SoD conflict.

### 31.4. Shadow copies sau export

Grant chỉ 30 phút nhưng trong thời gian đó người dùng tải CSV 500.000 bản ghi, lưu vào laptop và chat nhóm. Thu hồi grant **không thu hồi được file đã copy**. Khắc phục: không cấp bulk export nếu không cần; giới hạn trường/row, destination, audit, retention và quy trình xử lý bản nhận.

### 31.5. Approval stale sau đổi classification

Asset bổ sung trường `government_id`, nhưng policy cũ vẫn auto-permit vì tài sản từng là Internal. **Khắc phục:** label/schema version, deny-by-default cho field mới, policy drift detection, kiểm thử khi migration.

### 31.6. Break-glass quá thường xuyên

Nhân viên dùng emergency elevation hàng ngày để khỏi đợi approval. **Khắc phục:** alert và hậu kiểm, phân tích nhu cầu hợp lệ thành role/JIT policy rõ, đồng thời chặn việc dùng break-glass làm đường thường xuyên.

## 32. Case study: kiểm soát yêu cầu truy cập trong hệ thống bán hàng đa tenant

**Bối cảnh giả định:** Nền tảng bán hàng có ba tenant, mỗi tenant có `orders`, `payments`, `support_tickets`, `shipments`, báo cáo analytics và backup. Nhân viên Support dùng một ứng dụng nội bộ; Finance tải file đối soát; carrier gọi API giao hàng; SRE quản lý quan sát hệ thống. Hiện trạng:

- Mọi nhân viên Support có role `SUPPORT` đều gọi được `GET /orders/{id}` trả nguyên entity.
- Portal cấp quyền theo tên role, không có record assignment hoặc requested duration.
- Finance có một role cũ `EXPORT_ALL_CUSTOMERS` để tiện làm báo cáo tháng.
- Backend trả raw phone rồi React dùng CSS che.
- Service account analytics subscribe topic chứa cả địa chỉ/điện thoại và payment ref.
- External vendor đôi khi được gửi presigned URL của CSV, link được chia sẻ lại.
- Staging từng dùng DB clone production; QA xin tiếp tục quyền đọc dữ liệu thật.
- Role của nhân viên nghỉ việc có thể vẫn còn trong database connection pool và IdP group một thời gian.
- Log gắn user email, request payload và link grant khi có lỗi.

**Nhiệm vụ của người học:**

1. Định nghĩa **bốn action tách biệt** cho Support summary, Support contact exception, Finance reconciliation export và carrier delivery.
2. Đề xuất ma trận **field/row/tenant/action** tương ứng, tránh `READ_ALL`.
3. Thiết kế request schema để người yêu cầu **không cần đưa raw PII vào justification**.
4. Xác định các trường từ identity, asset label, ticket assignment và recipient registry phải do **server xác minh**.
5. Viết workflow `REQUESTED → REVIEW/APPROVED → PROVISIONING → ACTIVE → REVOKED` và điều kiện chuyển.
6. Quy định tình huống nào tự phê duyệt theo policy, tình huống nào cần data owner/SoD hoặc JIT.
7. Thiết kế query/DTO chỉ phục vụ status và contact hint khi có nhu cầu; không raw trong network nếu chưa đủ quyền.
8. Thiết kế report Finance dùng **projection đúng kỳ**, không cấp bulk customer dump.
9. Đề xuất cách ngăn staging truy cập production và cách dùng synthetic fixtures cho QA.
10. Liệt kê các điểm cần revoke: application grants, IAM/DB roles, tokens, sessions, cache, export artifacts và partner access.
11. Viết tám negative tests bao gồm cross-tenant, stale approval, role inheritance, client tự khai purpose, PEP failure và link forward.
12. Đặt ít nhất năm KPI phản ánh cả minimization và khả năng thu hồi.

### Gợi ý đáp án

| Use case | Phạm vi phù hợp | Điều không được tự mở |
| --- | --- | --- |
| Support summary | `order_id`, `status`, delivery window theo ticket/tenant. | Raw contact, payment details, export. |
| Support contact exception | Đúng record, ticket xác minh, action riêng, TTL ngắn. | Các đơn cùng tenant không thuộc ticket. |
| Finance reconciliation | Invoice/payment ref, amount, currency, status, period. | Địa chỉ, điện thoại, full customer dataset. |
| Carrier delivery | Assigned shipments, contact/address cần giao theo contract. | Payment data và các shipment không được phân công. |
| Analytics | Aggregate hoặc event schema đã giảm field. | Raw customer profile trên topic chung. |
| SRE incident | Metrics, request ref, errors, diagnostic JIT khi cần. | Standing raw access hoặc toàn bộ backup. |
| QA | Synthetic test dataset, sandbox secrets và network tách. | Production dump để “test cho nhanh”. |

**Thiết kế quyền:** RBAC định nghĩa chức năng cơ bản; ABAC/ReBAC kiểm tra assignment, tenant, record, action và purpose. PDP trả obligations; PEP ở API/DB/export bắt buộc thi hành. Grant tồn tại theo task; revoke khi ticket đóng, role đổi, recipient bị thu hồi hoặc expiry tới.

**Thiết kế kiểm thử:** Không chỉ test role GET 200, mà kiểm tra response không có raw field, cross-tenant bị từ chối, export không tạo file raw, user sửa `unmask=true` vô hiệu, replay approval cũ bị chặn và session sau revoke không thực hiện action mới.

**Thiết kế observability:** Theo dõi grant vượt approval, quyền orphan, TTL violations, copy/export ngoài scope, policy obligation failures và audit leak, nhưng không lưu PII để tạo metric.

**Tiêu chí đạt:** Mỗi grant có chủ thể, mục đích, phạm vi, thời hạn, điểm enforcement và kết quả thu hồi **có thể kiểm chứng**, không chỉ một dòng “approved” trong ticket.

## 33. Bài tập mở rộng và câu hỏi tự kiểm tra

### Bài tập A — giảm request quá rộng

Một nhân viên xin `SELECT` mọi bảng `orders`, `payments` và `customers` để xác định 12 giao dịch bị hoàn tiền hai lần. Hãy đề xuất ba lựa chọn theo thứ tự ít dữ liệu nhất, nêu role, hành động, thời hạn và field phù hợp. **Gợi ý:** report diagnostic/aggregate → query có filter và masked references → ngoại lệ JIT chỉ đúng record khi có bằng chứng cần thiết, không raw dump.

### Bài tập B — hiệu lực thu hồi

Một grant hết hạn lúc 10:00, nhưng JWT hoặc presigned URL còn có khả năng được dùng cho tới 11:00. Hệ thống có đáp ứng yêu cầu “đúng 10:00 không cấp hành động mới” không? **Gợi ý:** phụ thuộc điểm kiểm soát thực tế; cần kiểm tra online grant state hoặc rút ngắn token/capability lifetime và thiết kế revoke semantics rõ. Không mặc định sửa DB flag chặn object storage đã ký URL.

### Bài tập C — policy conflict

Một user có `SUPPORT` cho summary, nhưng đồng thời có group `REPORT_EXPORT` do công việc trước đây. Hãy xác định effective permissions, xung đột SoD và hành động recertify. **Gợi ý:** quyết định phải theo action và asset/record; group inheritance không được hợp pháp hóa export thừa.

### Câu hỏi nhanh

1. Vì sao access request không đồng nghĩa authorization runtime?
2. Vì sao role `SUPPORT` không đủ bảo vệ row-level access?
3. JIT và JEA giải quyết hai vấn đề nào khác nhau?
4. Khi nào nên omit field thay vì masking?
5. Vì sao đổi record classification có thể làm approval cũ bị stale?
6. Làm gì khi obligation bắt buộc không được áp dụng?
7. Link hết hạn có đồng nghĩa đã xóa file mà người nhận tải không?
8. Vì sao một sự kiện break-glass phải được hậu kiểm?
9. DSAR của cá nhân khác access request nội bộ ở điểm nào?
10. Vì sao need-to-know không tự tạo lawful basis?

### Tóm tắt câu trả lời

Runtime vẫn phải kiểm tra role, tenant, record, field, purpose, thời điểm và scope hiện hành; JIT hạn chế thời gian còn JEA hạn chế quyền. Không cần field thì omit; obligation fail thì không trả raw. Approval bị ràng buộc với scope/version, không được mở rộng nhờ schema mới. Một file đã tải có vòng đời ngoài grant. Break-glass phải có giới hạn và accountability. DSAR là luồng thực hiện quyền cá nhân, không phải cấp role nội bộ; mục đích nghiệp vụ và điều kiện xử lý luôn là các cổng độc lập.

## 34. Checklist triển khai Access request

- [ ] Có phân biệt **internal/service access request** với **data-subject access request**.
- [ ] Mỗi request có subject, asset, action, purpose, tenant/record/field scope, duration, destination.
- [ ] Requester/subject được xác minh qua identity đáng tin; không tin role, tenant, label hoặc approval do client tự khai.
- [ ] Đã đánh giá phương án **không cần raw data**, dùng projection, masked hint, aggregate hoặc synthetic trước.
- [ ] Quyền `VIEW` không tự kéo theo `EXPORT`, `DELETE`, `RESTORE` hay `VIEW_RAW`.
- [ ] Có policy theo **tenant, record assignment, action, field, purpose và thời gian**.
- [ ] Classification/category, owner, retention/restriction và label version đến từ registry đáng tin.
- [ ] Có ma trận field–purpose–action và người chịu trách nhiệm cập nhật khi schema/use case đổi.
- [ ] Request được review theo rủi ro; high-privilege có SoD/approval phù hợp.
- [ ] Phân biệt `REQUESTED`, `APPROVED`, `PROVISIONING`, `ACTIVE`, `EXPIRED`, `REVOKED` và `FAILED`.
- [ ] Grant ràng buộc đúng request/version, scope, policy version và điều kiện hết hạn.
- [ ] Ưu tiên JIT/JEA cho truy cập nhạy cảm/privileged, không có standing admin quyền rộng ngoài nhu cầu.
- [ ] PEP ở **API, DB, event, export và object access** thực thi obligations; không chỉ ẩn UI.
- [ ] Runtime chặn hoặc yêu cầu review khi PDP, label, policy hoặc masking bị lỗi.
- [ ] Có object/tenant authorization mỗi lần dùng, kể cả batch, GraphQL, download và search.
- [ ] Dữ liệu phi cấu trúc/file share đã được review hidden content, metadata và attachment.
- [ ] Bulk export có field/row allowlist, recipient, private artifact, expiry và retention riêng.
- [ ] Service account có owner, purpose, workload identity, scope, rotate/revoke và kiểm tra privilege drift.
- [ ] Non-production không có quyền đọc production mặc định; dùng synthetic dataset và sandbox credentials.
- [ ] Có cơ chế thu hồi role, grant, session, token, policy cache, partner access và link theo khả năng thực tế.
- [ ] Reconciliation so **approved permissions** với **effective permissions**, bao gồm quyền kế thừa.
- [ ] Access review định kỳ/theo sự kiện; quyền orphan/đổi nhiệm vụ được xử lý.
- [ ] Log/request ticket không chứa raw PII, secret, bearer link hoặc payload của nguồn.
- [ ] Retention source, grant, audit, export và backup không bị đánh đồng.
- [ ] Restore từ snapshot cũ áp lại trạng thái xóa, nhãn, quyền và restrictions trước phục vụ.
- [ ] Có negative tests cho cross-tenant, stale approval, obligation failure, bypass, expired grant và role creep.
- [ ] Đo KPI về excess access, overdue revoke, scope mismatch, JIT/break-glass và audit leaks.
- [ ] Khi xảy ra grant vượt scope, có quy trình hạn chế truy cập, điều tra hành động đã dùng, thu hồi và khắc phục.
- [ ] Kết quả được ghi trung thực: cấp đúng, chưa cấp, đã thu hồi, còn session hoặc bản copy ngoài hệ thống.

## 35. Tổng kết

**Access request** là một quy trình **chứng minh nhu cầu và giới hạn quyền**, không phải đơn đăng ký để cấp role tùy ý. Nó phải nối **người yêu cầu, loại tài sản, nhãn nhạy cảm, mục đích, action, record/field scope, thời gian và nơi nhận** với quyết định có thẩm quyền, grant kỹ thuật và kiểm soát tại mọi điểm truy cập.

Trong module **phân loại và tối thiểu hóa dữ liệu**, access request bảo đảm dữ liệu đã được thu thập/lưu giữ có căn cứ **không tự bị mở cho người hay dịch vụ không cần nó**. Least privilege, need-to-know, JIT/JEA, RBAC kết hợp ABAC/ReBAC, server-side projection, policy obligations, approval có scope/version, audit tối thiểu và thu hồi có đối soát là các phần của cùng một hệ thống.

**Tiêu chí cuối không phải số request được approve nhanh nhất**, mà là khả năng chứng minh rằng **đúng người hoặc workload chỉ thực hiện đúng hành động trên đúng dữ liệu, với độ chi tiết và thời hạn cần thiết, không mở rộng quyền qua API, export, bản sao hoặc phiên đã hết hiệu lực**.



