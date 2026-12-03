# Impersonation và delegation

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **impersonation (hành động dưới danh tính người khác)** với **delegation (ủy quyền có giới hạn)**, **on-behalf-of (OBO)**, **service identity**, **support view-as**, **act-as** và **break-glass**.
2. Thiết kế ranh giới giữa **người thực sự thao tác (actor)**, **chủ thể được đại diện (subject)**, **workload thực thi**, **bên ủy quyền**, **bên phê duyệt** và **dịch vụ nhận hành động**.
3. Giải thích vì sao một access token hợp lệ, một mTLS connection hoặc một cờ `impersonate=true` không tự cấp quyền đại diện cho người khác.
4. Thiết kế grant/capability có **audience, scope, tenant, resource, action, thời hạn, điều kiện kích hoạt, approval, revocation và audit**; không để một service ít quyền biến thành chủ thể quyền cao.
5. Áp dụng **least privilege, separation of duties, complete mediation, non-bypassability, secure defaults và fail secure** cho hỗ trợ khách hàng, automation, API và worker bất đồng bộ.
6. Xây quy trình xác minh actor/subject bằng policy có thẩm quyền, ví dụ Python và kiểm thử âm chống cross-tenant, confused deputy, replay, stale grant, giả mạo header và rò rỉ credential.
7. Lập ma trận kiểm thử, case study, ADR và checklist trước khi đưa chức năng delegation/impersonation vào production.

## 1. Vì sao impersonation và delegation là bài toán thiết kế identity?

Một nhân viên hỗ trợ nhận yêu cầu: “Hãy xem tài khoản của tôi để giúp xử lý lỗi”. Hệ thống có thể đưa ra hai phương án:

- Nhân viên dùng **tài khoản của chính mình**, được cấp quyền xem **một phần dữ liệu đã che bớt** của khách hàng trong một phiên hỗ trợ có kiểm soát.
- Hệ thống đổi principal của request thành **khách hàng**, ghi mọi thao tác dưới tên khách hàng và cho phép nhân viên thực hiện **mọi thứ khách hàng có thể làm**, kể cả chuyển tiền, thay số điện thoại khôi phục hoặc tắt MFA.

Phương án thứ hai dễ triển khai bằng cách thay `current_user` nhưng phá ranh giới quan trọng: **ai thực sự thực hiện hành động**. Một bản ghi “customer approved payment” sẽ gây hiểu nhầm nếu người bấm nút là support agent.

Tương tự, một service nhận request của người dùng có thể cần gọi downstream **thay mặt họ**, nhưng không nên gửi thẳng refresh token hoặc dùng cloud admin credential để làm mọi việc.

> **Nguyên tắc:** Chỉ cho phép đại diện hoặc chuyển quyền qua **một quyết định có thẩm quyền, rõ chủ thể, đúng phạm vi và có thể kiểm tra lại**. Không âm thầm thay danh tính actor, không tự gộp mọi quyền của người dùng và người đại diện.

Chủ đề thuộc chương **Identity design** trong module thiết kế an toàn. Mục tiêu không phải tạo một decorator `@impersonate` tiện lợi, mà là **giảm khả năng một lỗi xác thực, một tài khoản support bị chiếm hoặc một worker bị khai thác biến thành quyền truy cập toàn hệ thống**.

## 2. Khái niệm và ngôn ngữ chung

| Thuật ngữ | Diễn giải | Ví dụ | Rủi ro nếu hiểu sai |
|---|---|---|---|
| **Actor / real actor** | Chủ thể **thực sự** khởi tạo hoặc trực tiếp thực thi một hành động | Support agent `agent-7` | Audit chỉ ghi người được đại diện, xóa dấu vết actor |
| **Subject / represented user** | Chủ thể được hành động **thay mặt**, nếu có | Khách hàng `user-42` | Mặc định subject là actor mà không xác minh quyền |
| **Workload identity** | Danh tính process/service thực hiện lời gọi | `billing-worker` | Dùng service account làm bằng chứng user đã đồng ý |
| **Impersonation** | Ứng dụng cho actor hoạt động trong một context giống subject | “Login as customer”, “view as user” | Biến giả lập trải nghiệm thành quyền thay user không giới hạn |
| **Delegation** | Chủ thể có thẩm quyền cấp **một phần quyền hoặc khả năng thực thi** cho actor khác với giới hạn rõ | User cho assistant tải một report | Cấp quyền rộng hơn quyền được ủy quyền |
| **On-behalf-of (OBO)** | Workload dùng bằng chứng/ủy quyền được xác minh để thực hiện một action thay user qua downstream | Report service xin token cho Data API | Forward raw bearer token sai audience |
| **Act-as** | Thực hiện thao tác thay chủ thể với phạm vi và policy cụ thể | Support thay tùy chọn hiển thị theo approval | Thao tác nhạy cảm bị ghi như user tự thực hiện |
| **View-as** | Xem giao diện/tài nguyên theo một góc nhìn, thường bị giới hạn field và chỉ đọc | Support xem trạng thái ticket đã redacted | “Read-only UI” nhưng backend vẫn cấp write token |
| **Delegation grant** | Bản ghi ủy quyền có authority, scope, TTL, điều kiện và trạng thái | `grant-18`, chỉ `report:download` | Không có revoke, audience, actor hoặc owner |
| **Capability** | Credential hoặc tham chiếu mang một quyền cụ thể trong phạm vi định nghĩa | Token chỉ đọc report A trong 2 phút | Bearer bị sao chép/replay |
| **Step-up** | Xác thực mạnh/bổ sung cho thao tác rủi ro cao | Re-authenticate trước khi support act-as | Coi login cũ là đủ cho mọi thao tác |
| **Break-glass** | Quy trình truy cập khẩn cấp **có kiểm soát** | Khôi phục dịch vụ theo incident | Backdoor luôn bật ngoài policy |
| **Confused deputy** | Thành phần có quyền cao bị caller ít quyền lợi dụng | Service có admin key nhận `tenant_id` tùy ý | Identity của service che mất quyền của user gốc |

### 2.1. Authentication khác authorization và delegation

- **Authentication:** xác minh `agent-7` thực sự là `agent-7`.
- **Authorization:** `agent-7` có được xem dữ liệu nào không?
- **Delegation:** `agent-7` có một **grant hợp lệ** để thực hiện hành động được chỉ định **thay `user-42`** hay không?
- **Object authorization:** dù grant hợp lệ, `inv-42` có thuộc đúng tenant/resource scope, trạng thái hiện tại có cho thao tác không?
- **Audit:** bản ghi phải giữ **actor gốc**, **subject**, **workload** và **grant**; không viết thành “user-42 tự thao tác” nếu không đúng.

Không có một bước nào tự thay thế các bước khác.

### 2.2. “Mạo danh” có hai nghĩa

Trong bảo mật, **impersonation attack** thường chỉ hành vi giả mạo danh tính trái phép. Trong vận hành, tính năng “impersonate user” có thể là công cụ hỗ trợ được ủy quyền. Tên tính năng không bảo đảm nó an toàn. Bài này phân biệt **impersonation trái phép** với **impersonation được kiểm soát bằng grant/policy** và khuyến nghị dùng tên cụ thể như `support:view_as` hoặc `delegated:read_report` thay cho quyền chung `impersonate:anyone`.

## 3. Mô hình sáu vai trò cần tách biệt

Với một thao tác `export report` được thực hiện nhờ ủy quyền, thường có sáu thực thể:

1. **Actor:** con người hoặc dịch vụ khởi tạo và chịu trách nhiệm trực tiếp.
2. **Subject:** người mà operation được thực hiện thay mặt.
3. **Delegator / authority:** người hoặc hệ thống **có quyền cấp grant** theo chính sách.
4. **Approver:** vai trò phê duyệt độc lập khi thao tác có rủi ro, nhất là support act-as.
5. **Executor / workload:** process thực thi lệnh và truy cập API/DB thật.
6. **Resource owner / resource server:** nơi quyết định quyền với object/tenant cuối cùng.

Một người có thể đóng nhiều vai trò trong các use case bình thường, nhưng **không nên tự đồng nhất các vai trò nhạy cảm**. Ví dụ một support agent không được vừa tự tạo grant quyền cao cho mình vừa tự duyệt rồi xóa audit.

```mermaid
flowchart LR
    A["Actor thực: support agent / assistant"] -->|"Yêu cầu có actor identity"| APP["Application use case"]
    SUB["Subject: khách hàng"] -->|"Ủy quyền/consent nếu policy yêu cầu"| AUTH["Grant authority / approvals"]
    APR["Approver độc lập"] -->|"Approval có scope"| AUTH
    AUTH -->|"Grant record + policy version"| STORE[("Grant store")]
    APP -->|"Tra grant & xác minh trạng thái"| STORE
    APP -->|"Workload identity + delegated context"| API["Resource API"]
    API --> POL["Object/tenant authorization"]
    POL --> DB[("Scoped data")]
    APP --> LOG[("Immutable/auditable activity log")]
    API --> LOG
```

**Ranh giới then chốt:** service **thực thi** có thể sở hữu credential kỹ thuật mạnh hơn actor, nhưng quyền dùng credential đó cho hành động nghiệp vụ vẫn phải bị ràng buộc bởi grant, policy và tài nguyên cụ thể. Không dùng sự tồn tại của một service account để chứng minh chủ thể đã ủy quyền.

## 4. So sánh impersonation, delegation và OBO

| Tiêu chí | Impersonation kiểu “login as” | Delegation có giới hạn | OBO/token exchange | Service-to-service không đại diện user |
|---|---|---|---|---|
| Danh tính người thực hiện | Dễ bị mất nếu code thay `current_user` | Giữ actor và subject | Giữ actor/workload/subject theo thiết kế token | Chủ yếu là workload |
| Quyền được sử dụng | Có thể bị hiểu nhầm bằng toàn bộ quyền subject | Chỉ grant.actions/resources/TTL | Token cấp mới theo audience/scope | Workload permission |
| Khi nào phù hợp | Support view-as hạn chế, debug có kiểm soát | User cấp tác vụ cho assistant, support theo ticket | Backend gọi downstream thay user | Batch job không có user hoặc service health |
| Rủi ro chính | Hành động bị ghi sai chủ thể, bypass MFA/SoD | Grant scope quá rộng, stale/revoke lỗi | Wrong audience, token forwarding, actor context giả | Service identity quá quyền, confused deputy |
| Mặc định an toàn | Không có quyền impersonate toàn cục | Không có grant → deny | Không có exchange phù hợp → deny | Không tự gắn user từ header |
| Audit | Actor, subject và loại phiên | Delegator, actor, subject, grant, action | Original actor, workload, exchanged token ID/claims cần thiết | Workload/action/resource |

**Không có kiến trúc duy nhất bắt buộc.** Điều quan trọng là **ngữ nghĩa của quyền được thể hiện và được thực thi**, thay vì chỉ đặt một trường `sub` mới hoặc thay cookie trong browser.

## 5. Trust boundaries và đường tấn công giả mạo

Một kiến trúc SaaS có gateway, support console, identity service và worker:

```mermaid
flowchart TB
    USER["Customer browser"] --> EDGE["Customer API"]
    SUP["Support browser"] --> CON["Support console"]
    EDGE --> IAM["Identity + session verifier"]
    CON --> IAM
    CON --> GR["Delegation/impersonation broker"]
    GR --> GS[("Grant + approval + revocation store")]
    EDGE --> UC["Application use case"]
    CON --> UC
    UC --> PA["Object policy enforcement"]
    UC --> JOB[("Queue/job record")]
    JOB --> WK["Worker identity riêng"]
    WK --> RS["Resource API"]
    PA --> RS
    RS --> DATA[("Tenant data")]
    UC --> AUD[("Protected audit")]
    WK --> AUD
```

### 5.1. Những ranh giới bắt buộc review

| Ranh giới | Input không đáng tin | Kiểm soát ở điểm nhận |
|---|---|---|
| Browser → gateway | Cookie, header `X-User`, query `as_user` | Xác thực session, CSRF khi cần, không tin role tự khai |
| Support console → broker | Target user, ticket ID, lý do, scope | Operator identity, policy support, ticket/approval thật |
| Broker → application | Grant ID, version, actor/subject | Tra grant từ authority, audience/tenant/action/TTL/revoke |
| Application → worker | Job ID và context | Job record/assignment, workload identity, policy tại execution |
| Worker → Data API | Delegated token hoặc request context | Issuer/audience/scope, object-level permission, expiry |
| Data API → DB | Resource/tenant, data projection | DB role/RLS nếu phù hợp, state/transaction guard |
| Các tầng → audit | Actor, subject, grant, resource, outcome | Audit chống sửa/xóa và không lộ token/PII |

Không nên để một **HTTP controller** là chỗ duy nhất kiểm tra impersonation nếu **worker, CLI, cron và admin API** có thể gọi trực tiếp repository hoặc data service.

### 5.2. Header giả và bypass gateway

Phản ví dụ:

```python
# PHẢN VÍ DỤ: client tự chọn danh tính được đại diện.
def current_identity(request):
    actor = request.headers.get("X-Actor-Id")
    subject = request.headers.get("X-Impersonate-User", actor)
    return subject


def update_email(request):
    user_id = current_identity(request)
    return db.update_email(user_id, request.json["email"])
```

Bất kỳ request nào có thể đặt header sẽ tạo được impersonation. Chỉ chặn header ở gateway cũng chưa đủ nếu backend có thể được gọi trực tiếp hoặc gateway không loại bỏ header giả trước khi thêm thông tin từ nguồn tin cậy.

**Cải thiện:** adapter xác minh actor, application tra grant có thẩm quyền, policy kiểm tra action/resource, backend cưỡng chế tenant; internal identity context phải có **nguồn và integrity có thể xác minh**, không tự tin JSON.

## 6. Support view-as: quan sát không phải hành động thay khách hàng

Tính năng “xem như người dùng” thường phục vụ giải quyết sự cố UX và dữ liệu. Đừng mặc định xây nó bằng cách tạo **session của khách hàng**.

### 6.1. Hợp đồng `support:view_as`

Một thiết kế hạn chế có thể yêu cầu:

- Support agent đã đăng nhập với **tài khoản riêng**, có step-up authentication phù hợp.
- Ticket hoặc incident đang mở, gắn với **đúng tenant và khách hàng**.
- Grant chỉ cho xem **những field cần hỗ trợ** và chỉ trong thời hạn ngắn.
- Chỉ bật những route/operation được phép, ví dụ `profile:view_redacted`, `ticket:view_status`.
- UI hiển thị rõ “Bạn đang ở chế độ xem hỗ trợ”; không giả giao diện như khách hàng thực sự đăng nhập.
- Các nút đổi email, mật khẩu, MFA, rút tiền, hoàn tiền, thêm người dùng hoặc export PII **không khả dụng**.
- Backend trả DTO đã redacted; không chỉ ẩn nút bằng JavaScript.
- Audit có actor, subject, ticket, lý do, thời hạn và object đã xem.

### 6.2. Đừng dùng full user JWT/cookie cho support

Nếu service phát access token có `sub=customer` và toàn bộ claims của customer cho support agent, hệ thống có thể:

- Bỏ mất actor gốc trong audit.
- Cho dùng token tại API khác không biết đang có support session.
- Vượt qua quyết định re-auth/MFA dành cho customer.
- Được dùng để thực hiện thao tác nhạy cảm, không chỉ xem giao diện.
- Khó thu hồi ngay khi ticket đóng nếu token/cookie vẫn còn hạn.

Một **support-view capability** nên có audience, purpose và quyền **hẹp hơn nhiều** so với user session thật. Tránh đổi principal trong global session state.

### 6.3. Read-only UI chưa đủ

Ngay cả khi support console chỉ có nút “Xem”, API vẫn phải từ chối `POST /users/{id}/change-password` hoặc `PATCH /bank-account` bằng support-view token. Kiểm thử bằng HTTP trực tiếp, không chỉ click thử UI.

## 7. Support act-as: khi nào cần và ranh giới cứng

Một số công việc có thể cần thực hiện thay user: chỉnh một tùy chọn cấu hình không nhạy cảm, gửi lại một invoice hoặc phản hồi ticket theo ủy quyền. Điều này khác hoàn toàn với thao tác **nhạy cảm, không thể đảo ngược**.

### 7.1. Phạm vi cho phép minh họa

| Nhóm thao tác | Chế độ view-as | Chế độ act-as khi có grant | Chính sách thêm |
|---|---|---|---|
| Xem trạng thái ticket | Có, dữ liệu hạn chế | Không cần | Audit |
| Xem hồ sơ redacted | Có | Không cần | Field-level projection |
| Sửa tùy chọn giao diện | Không | Có thể | Grant chính xác và thời hạn |
| Gửi lại thông báo không nhạy cảm | Không | Có thể | Idempotency, anti-abuse |
| Export dữ liệu cá nhân hàng loạt | Không | Mặc định không | Quy trình riêng với consent/approval |
| Đổi mật khẩu/MFA/recovery factor | Không | Không qua support act-as thường quy | Recovery protocol riêng |
| Tạo refund/chuyển tiền | Không | Không qua support act-as thường quy | Workflow tài chính/SoD riêng |
| Cấp role quản trị hoặc đổi IAM | Không | Không | Phân quyền admin đúng chủ thể |
| Xem/mua hàng bằng payment method | Không | Mặc định không | Consent/step-up/payment policy riêng |

**Ví dụ là baseline bảo thủ**, không phải danh sách áp dụng giống nhau cho mọi doanh nghiệp. Khi có thao tác cực nhạy cảm, kiến trúc phải dùng một workflow chuyên biệt, phê duyệt tách nhiệm vụ và bảo đảm không có đường “act-as chung” bypass nó.

### 7.2. Cấp quyền theo action, không theo vai trò tổng quát

Không cấp một grant `role=customer` cho support. Thay vào đó:

```json
{
  "grant_id": "grant-18",
  "mode": "ACT_AS",
  "actor": "support-agent-7",
  "subject": "customer-42",
  "tenant": "tenant-a",
  "audience": "customer-preferences-api",
  "actions": ["preferences:update_theme"],
  "resources": ["profile-42"],
  "ticket_id": "support-314",
  "approved_by": "support-lead-3",
  "expires_at": "2026-12-03T10:00:00Z"
}
```

**Payload trên chỉ minh họa contract**. Một trường `approved_by` trong JSON từ browser **không phải bằng chứng phê duyệt**. Phải đọc grant/approval từ kho có thẩm quyền, xác minh chữ ký/issuer của credential nếu dùng token và kiểm tra revocation khi thực thi.

### 7.3. Không ghép quyền của actor và subject

Một lỗi nguy hiểm:

```text
effective_permissions = actor.admin_permissions
                      UNION subject.user_permissions
```

Kiểu union này cho phép support agent vừa có quyền admin, vừa có đường thao tác như customer. Quyền được phép phải dựa trên **giao của các điều kiện** (chỉ những action thỏa tất cả kiểm soát liên quan):

```text
Allowed = actor có quyền dùng kiểu delegation này
      AND grant hợp lệ cho đúng actor + subject
      AND đúng tenant, audience, action, resource
      AND policy đối với subject cho phép action khi cần
      AND approval/consent hợp lệ theo rủi ro
      AND không vi phạm SoD, state/version, revoke
```

Không nhất thiết phải coi `subject_permissions ∩ actor_permissions` là biểu thức kỹ thuật duy nhất trong mọi hệ thống; ví dụ support view-as dựa trên **quyền hỗ trợ được thiết kế riêng**, không phải full quyền của subject. Điều bất biến là **không có phép cộng quyền vô điều kiện**.

## 8. Delegation do người dùng chủ động cấp

Khác support impersonation, một khách hàng có thể ủy quyền rõ ràng cho assistant, ứng dụng đối tác hoặc thành viên nhóm thực hiện **tác vụ cụ thể**.

Ví dụ customer muốn hệ thống kế toán tải hóa đơn tháng hiện tại:

- **Delegator:** customer hoặc admin tenant có quyền ủy quyền theo policy.
- **Delegate:** ứng dụng kế toán `accounting-service`.
- **Resource:** invoice set thuộc tenant A, tháng 11, chỉ đọc.
- **Action:** `invoice:read`, có thể `invoice:export`.
- **Audience:** `invoice-api`.
- **Thời hạn:** một giờ hoặc theo nhu cầu được phê duyệt.
- **Giới hạn:** không đọc bank account, không sửa invoice, không cấp grant con, không cấp role.
- **Audit:** customer nào cấp, app nào dùng, invoice nào được truy cập.

### 8.1. Quyền ủy quyền không nhất thiết bằng quyền đang có

Một user có quyền xem invoices có thể **không có quyền cấp** cho bên thứ ba mọi invoice. Chính sách phải kiểm tra riêng `delegation:create`, scope có thể chuyển, consent/approval và các ràng buộc pháp lý/kinh doanh khi cần.

### 8.2. Không cho phép ủy quyền vô hạn

Các trường cần nêu rõ:

| Thuộc tính | Yêu cầu |
|---|---|
| `delegator_id` | Chủ thể được xác minh có quyền cấp grant |
| `delegate_actor_id` | Chính xác actor hoặc client application được nhận |
| `subject_id` | Chủ thể được đại diện, thường là delegator hoặc nguồn cho phép khác |
| `audience` | Dịch vụ nhận capability |
| `actions` | Action tường minh, không `*` cho môi trường nhạy cảm |
| `resource_scope` | Object IDs, tenant, classification hoặc policy query có hạn |
| `not_before` / `expires_at` | Khoảng hiệu lực |
| `grant_version` / `revoked_at` | Kiểm soát freshness, revoke và replay |
| `can_redelegate` | Mặc định false; nếu có phải giới hạn depth và scope |
| `approval/consent` | Bằng chứng có thẩm quyền phù hợp rủi ro |
| `issuer` | Authority nào đã kiểm tra quyền và phát grant |
| `audit_chain` | Ai yêu cầu, ai duyệt, ai sử dụng và mục đích |

**Delegation transitively qua nhiều cấp** dễ mở rộng quyền ngoài dự kiến. Nếu A ủy quyền cho B và B ủy quyền cho C, phải định nghĩa C có quyền gì, thời hạn nào, và **không vượt quyền đã cấp cho B**. Mặc định cấm `redelegate` là lựa chọn an toàn nếu không có nghiệp vụ rõ.

## 9. On-behalf-of và token exchange giữa các service

Ví dụ Order API cần gọi Billing API để lấy hóa đơn theo user đang đăng nhập. **Không nên tự động forward raw access token** dành cho Order API sang Billing API.

Có thể dùng một luồng OBO/token exchange được identity provider hoặc Security Token Service (STS) hỗ trợ, với kiểm tra quyền và cấp token **mới** chỉ cho downstream.

```mermaid
sequenceDiagram
    participant U as User
    participant O as Order API
    participant STS as Identity / STS
    participant B as Billing API
    participant DB as Invoice data
    U->>O: Request với credential dành cho Order API
    O->>O: Authn + authz action/tenant
    O->>STS: Xin delegated token cho billing:read_invoice
    STS->>STS: Xác minh actor/client, subject, permission, scope
    STS-->>O: Token mới audience=billing-api, TTL ngắn
    O->>B: Workload identity + delegated token
    B->>B: Verify issuer/audience/expiry/actor/grant
    B->>DB: Kiểm tra invoice object/tenant
    DB-->>B: Dữ liệu đúng phạm vi
    B-->>O: Response tối thiểu cần thiết
```

### 9.1. Token được trao đổi **không tự tăng quyền**

Một token downstream cần:

- **Issuer** đáng tin và trust anchor/key policy của API đích.
- **Audience** đúng Billing API; không được dùng ở Admin API.
- **Subject** là user được đại diện hoặc thực thể phù hợp theo provider.
- **Actor/workload/client** phải được biểu diễn và đối chiếu theo thiết kế được hỗ trợ.
- **Scopes/actions** không rộng hơn policy/ủy quyền được duyệt.
- **Tenant/resource** phải đủ để API áp dụng object-level authorization.
- **TTL/not-before**, grant ID/version hoặc cơ chế revoke phù hợp.
- **Proof-of-possession/sender constraint** khi rủi ro replay yêu cầu.
- **Correlation/audit** tách original actor, workload và delegated operation.

### 9.2. Các mô hình token khác nhau

**Client credentials** cấp quyền cho **workload**, thường không đại diện cho user. Không biến một service token thành user token bằng cách thêm trường `user_id` trong request.

**OBO/token exchange** có thể thể hiện subject và actor/delegation context theo giao thức/nhà cung cấp. Có những profile dùng claim kiểu `act`, `sub` và `aud`; ngữ nghĩa/format cụ thể phụ thuộc provider và token profile. Đừng tự đọc một JWT, sửa `sub`, tự ký lại bằng khóa chia sẻ rồi gọi đó là OBO chuẩn.

**User delegated consent** có thể được quản lý bởi OAuth authorization flow có scope và resource-specific controls. Không coi OAuth scope là quyền object tự động.

**Service-to-service với job reference** có thể không cần user token: worker dùng identity riêng và tra grant/job state có thẩm quyền. Đây thường là lựa chọn gọn hơn khi job bất đồng bộ.

### 9.3. Token sai audience vẫn có thể có chữ ký hợp lệ

Billing API phải kiểm tra `aud`, issuer, thời gian và các điều kiện token. Một token hợp lệ dành cho `profile-api` **không được dùng tại billing-api** chỉ vì cùng IdP ký. Nếu token bị sao chép, audience/scope/TTL giới hạn nơi có thể replay; sender-constrained token có thể giảm rủi ro hơn nữa.

## 10. Không truyền credential gốc giữa các tầng

Một lỗi tiện tay thường thấy:

```python
# PHẢN VÍ DỤ: trộn identity và forward user bearer vô điều kiện.
def downstream_call(request, http_client):
    headers = {"Authorization": request.headers["Authorization"]}
    return http_client.get("https://billing.internal/invoices", headers=headers)
```

Không có bảo đảm token user có audience của Billing, consent/scope phù hợp, thời hạn, khả năng được forward hay quyền object.

**Thiết kế thích hợp:**

1. Authentication adapter nhận và xác minh token/session ở đúng entrypoint.
2. Use case xây context user đã được xác minh, quyết định action/resource.
3. Workload dùng identity riêng để gọi downstream.
4. Nếu downstream cần delegated credential, gọi STS/authority để xin token **dành riêng cho downstream**.
5. Downstream kiểm tra token/issuer/audience/scope, policy theo object và workload identity.
6. Không đưa refresh token, user password, session cookie hoặc signing key vào queue/log.
7. Khi STS/PDP lỗi, **không fallback sang admin token** hoặc forward raw bearer để “thử tiếp”.

**Lưu ý cân bằng:** Một access token có audience và scope **đúng downstream** có thể được chuyển theo giao thức được thiết kế; nguyên tắc là **không chia sẻ vô thức hoặc vượt miền quyền**, không phải cấm mọi token xuất hiện ở nhiều request.

## 11. Vòng đời một delegation grant

Grant không nên chỉ là một checkbox `impersonation_enabled` trên profile.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Actor/delegator yêu cầu scope
    REQUESTED --> DENIED: Policy không cho
    REQUESTED --> PENDING_APPROVAL: Cần approval hoặc consent
    REQUESTED --> ACTIVE: Quyền cấp được xác minh, không cần approval riêng
    PENDING_APPROVAL --> DENIED: Từ chối / hết hạn yêu cầu
    PENDING_APPROVAL --> ACTIVE: Approval hợp lệ, SoD đạt
    ACTIVE --> REVOKED: User/admin/authority thu hồi
    ACTIVE --> EXPIRED: Hết TTL
    ACTIVE --> SUSPENDED: Incident / thay đổi risk policy
    SUSPENDED --> ACTIVE: Re-evaluate + phê duyệt theo policy
    REVOKED --> [*]
    EXPIRED --> [*]
    DENIED --> [*]
```

### 11.1. Giai đoạn yêu cầu

Xác minh **người yêu cầu có quyền tạo một grant loại này**. Tên actor, target user, ticket, tenant, action, resource và TTL do caller gửi chỉ là **dữ liệu yêu cầu**. Không tự tin những field này là sự thật.

### 11.2. Giai đoạn phê duyệt

Với support act-as, có thể yêu cầu:

- Support team membership xác minh từ IdP/IAM.
- Ticket còn mở, gắn đúng tenant và yêu cầu hỗ trợ thật.
- Step-up authentication của actor.
- Approval độc lập, đúng cấp thẩm quyền và không do actor tự ký.
- Consent của khách hàng với thao tác được chính sách yêu cầu.
- Chặn toxic combinations: actor tự lập/tự duyệt grant rồi tự thực thi, hoặc thao tác thay user để duyệt chính lệnh do actor tạo.

### 11.3. Giai đoạn sử dụng

Mỗi lần truy cập phải kiểm tra **grant active, actor, subject, audience, action, resource, tenant, thời gian và phiên bản chính sách**, cùng quyền nghiệp vụ hiện tại nếu cần. Không biến một lần kiểm tra khi bắt đầu phiên support thành quyền vĩnh viễn.

### 11.4. Thu hồi và hết hạn

- Grant hết hạn phải không còn hiệu lực với request mới.
- Thu hồi thủ công (support ticket đóng, user rút consent, incident) phải được cập nhật đến tất cả nơi chấp nhận grant theo SLA.
- Có thể cần hủy session view-as, token đã cấp, job chờ và capability phụ thuộc grant.
- Đã revoke không cho phép “tiếp tục vì đã có token ký hợp lệ” ngoài chính sách thu hồi được phê duyệt.
- Nếu dùng JWT stateless, không thể tự kỳ vọng revoke tức thì trước `exp` nếu không có kiểm tra trạng thái, TTL ngắn hoặc kênh khóa/token invalidation.

### 11.5. Hạn chế grant nesting

Nếu có redelegation, phải giữ chain `A -> B -> C` và kiểm tra **mọi hạn mức**: không tăng quyền, không kéo dài expiry, không vượt audience, tenant/resource và không bỏ approval. Khi chưa có nhu cầu mạnh và kiểm soát tương ứng, **không cho phép redelegation mặc định**.

## 12. Phân quyền theo actor, subject và resource

Một quyết định an toàn không phải:

```python
# PHẢN VÍ DỤ: mọi quyền của subject bị chuyển qua actor.
if has_valid_impersonation_session(actor_id, subject_id):
    return permissions_of(subject_id)
```

Thay vào đó cần mô tả quyết định đầy đủ:

```text
Identity:
  actor_id         = subject thực sự đăng nhập
  subject_id       = người được đại diện
  workload_id      = service thực thi
Delegation:
  grant_id/version = bản ghi có thẩm quyền
  mode             = VIEW_AS hoặc ACT_AS
  audience         = API mà grant dành cho
  scope            = action, resource, tenant
  validity         = not_before <= now < expires_at
Policy:
  actor_allowed    = actor có quyền dùng grant?
  grant_active     = chưa revoke, đúng version?
  approval_valid   = ticket/consent/SoD đủ?
  subject_allowed  = thao tác có được phép với subject nếu loại grant yêu cầu?
  business_allowed = state, object, tenant và action hợp lệ?
Outcome:
  PERMIT chỉ nếu tất cả điều kiện bắt buộc đạt;
  UNKNOWN/UNAVAILABLE không trở thành PERMIT.
```

### 12.1. Tách `actor`, `subject`, `executor`

Một request downstream nên giữ đủ thông tin để resource server có thể biết:

- `actor_id`: ai trực tiếp thực hiện?
- `subject_id`: người được hành động thay mặt?
- `executor_workload`: service/worker nào đang dùng token?
- `delegation_grant_id`: nguồn quyền ủy quyền?
- `action/resource/tenant`: phạm vi cụ thể?
- `issued_at/expires_at`: điều kiện thời gian?
- `approval/consent_reference`: chứng cứ từ nguồn có thẩm quyền?

Không nhất thiết chuyển tất cả thành claim JWT; có thể chuyển grant ID và tra authority. **Không ghi “subject=customer” rồi xóa actor**.

### 12.2. Không coi quyền tenant là quyền object

Một support agent có quyền hỗ trợ tenant A vẫn chưa chắc được xem mọi hồ sơ trong tenant A. Resource có thể mang classification, owner, trạng thái khóa, legal hold hoặc hạn chế riêng. Grant cần đối chiếu **object ID và field-level policy**.

### 12.3. Không tự tin `X-Impersonated-User`

Nếu gateway có cơ chế thêm header identity cho backend, phải **loại header do client tự gửi**, xác thực gateway identity, ký/bảo vệ context khi qua trust boundary và kiểm tra audience/TTL. Backend được gọi trực tiếp hoặc qua đường khác vẫn phải thực hiện policy.

## 13. Security invariants và các đường bị cấm

Các bất biến thiết kế cho impersonation/delegation:

1. **No silent identity swap:** không thể thay principal trong global request context mà mất real actor.
2. **Default deny:** không có grant/approval hoặc có lỗi authority → không thực hiện action nhạy cảm.
3. **Exact scope:** grant chỉ cho action/resource/tenant/audience được phép.
4. **Least privilege:** không cấp toàn quyền subject, workload hoặc cloud IAM chỉ để hỗ trợ một thao tác.
5. **No privilege laundering:** actor quyền thấp không đi qua service account quyền cao để sửa tài nguyên ngoài grant.
6. **No self-approval:** actor không tự phê duyệt grant quyền cao cho mình khi chính sách yêu cầu SoD.
7. **No authority by client claim:** `is_support`, `approved`, `tenant`, `actor` từ client không tự là bằng chứng.
8. **No credential forwarding:** không đưa session cookie, refresh token, raw admin token vào queue/workers.
9. **No cross-audience replay:** token/grant của app A không hợp lệ ở app B ngoài policy.
10. **No insecure recovery path:** support CLI, debug API, scheduled job không được bypass policy.
11. **No unbounded delegation:** phải có TTL, revocation và kiểm soát khả năng redelegate.
12. **Audit real actor:** không được ghi impersonated subject như tác giả duy nhất của action.
13. **Sensitive operations require dedicated workflow:** MFA recovery, money movement, IAM grants không dùng support act-as chung.
14. **No false success:** HTTP trả deny nhưng DB/queue/storage đã có side effect trái quyền vẫn là lỗ hổng.

## 14. Separation of duties và break-glass

### 14.1. SoD khi cấp quyền đại diện

Một support agent đang điều tra giao dịch không nên có thể:

- Tự tạo grant cho một khách hàng.
- Tự duyệt grant đó.
- Dùng grant để refund giao dịch do chính mình tạo.
- Tự xóa audit hoặc đóng incident không qua review.

Tách các năng lực **request, approve, execute, audit review** theo rủi ro. Một số thao tác ít nhạy cảm có thể được auto-approve nếu có policy, nhưng không được chuyển cơ chế auto-approve thành “support luôn impersonate mọi người”.

### 14.2. Break-glass khác impersonation thường quy

Trong sự cố nghiêm trọng, tổ chức có thể cho phép một quyền khẩn cấp có:

- Incident/ticket ID và lý do được ghi nhận.
- Danh tính cá nhân và xác thực mạnh/điều kiện khẩn cấp phù hợp.
- Phạm vi hẹp, thời hạn cực ngắn và giới hạn số lần.
- Phê duyệt độc lập nếu khả thi, alert tới bên giám sát.
- Không xóa audit, không để lại session/token sau incident.
- Quy trình post-incident review và thu hồi toàn bộ credential tạm.

**Break-glass không phải cờ `skip_authorization` luôn mở**. Một ngoại lệ được thiết kế **bên trong policy** khác với backdoor ngoài policy.

### 14.3. Chống “quyền bị rửa” qua approval

Ngay cả khi approval tồn tại, kiểm tra **người phê duyệt có thẩm quyền** với đúng loại request, tenant, action và thời gian không. Trường `approved_by=security-lead` trong message không đủ.

## 15. Quyền và dữ liệu nhạy cảm trong support view-as

Một UI hỗ trợ có thể cần hiển thị góc nhìn của khách hàng nhưng không cần trả nguyên dữ liệu nhạy cảm.

| Loại dữ liệu | Phương án hỗ trợ | Rủi ro nếu trả nguyên |
|---|---|---|
| Email | Redact theo nhu cầu, chỉ hiển thị một phần | Lộ PII khi agent/team không cần |
| Số điện thoại | Mask/partial display | Dùng vào social engineering |
| Secret/API token | Không hiển thị nguyên | Bên hỗ trợ có thể dùng credential của user |
| Payment card/credential | Không trả/không hiện full | Fraud, vi phạm yêu cầu bảo vệ dữ liệu |
| Transaction history | Chỉ phần liên quan ticket | Quan sát vượt mục đích hỗ trợ |
| Security settings/MFA | Chỉ trạng thái an toàn khi cần | Lộ recovery factors hoặc cho thay khi act-as |
| File export | Không phát URL bearer rộng | Capability bị chuyển qua log/email |
| Audit log | Xem theo role/tenant, không thể xóa | Che giấu thao tác bất thường |

**Hide button != authorization.** Backend cần trả DTO projection theo `VIEW_AS`, kiểm tra field-level access, không chỉ chuyển request bằng một user session có thể xuất mọi field.

## 16. Delegation cho job bất đồng bộ

Hệ thống tạo export report lúc 09:00 nhưng worker chạy lúc 09:30. Nếu role của subject bị thu hồi lúc 09:10, có hai lựa chọn cần quyết định **trước**:

- **Ủy quyền tại lúc enqueue:** tạo một grant/capability có phạm vi và thời hạn hữu hạn cho job; chính sách quy định rõ ý nghĩa revoke.
- **Ủy quyền tại lúc thực thi:** worker tra grant, user permission và resource state mới nhất trước khi tạo output.

Với action nhạy cảm, thường cần kiểm tra lại trước khi thực thi. Không nên đính kèm **refresh token của user** vào queue để worker tự xin quyền về sau.

```mermaid
flowchart LR
    U["User / actor được xác thực"] --> API["Create job: check policy"]
    API --> G[("Delegation grant + job record")]
    G --> Q[("Queue: job ID, không raw token")]
    Q --> W["Worker identity riêng"]
    W --> V{"Job/lease/grant còn hiệu lực?"}
    V -- "Không" --> X["Không side effect; audit"]
    V -- "Có" --> STS["Xin token ngắn hạn đúng audience"]
    STS --> DATA["Resource API: recheck policy/object"]
    DATA --> OUT[("Scoped output + audit")]
```

### 16.1. Chống duplicate execution và confused deputy

Một message `approved=true`, `user_id=...` hoặc `tenant_id=...` không tự cấp quyền. Worker phải:

1. Xác minh workload identity và được giao đúng loại job.
2. Tra job record/grant bằng ID từ **nguồn có thẩm quyền**.
3. Kiểm tra action/resource/tenant/expiry/revocation tại execution.
4. Claim job bằng lease/version/conditional update để không chạy song song trái phép.
5. Dùng capability audience/scope ngắn hạn cho Data API.
6. Kiểm tra idempotency/transaction/outbox trước side effect.
7. Audit **user gốc, delegate, worker, grant, job, result**.

### 16.2. Một ví dụ SQL cấp lease có điều kiện

```sql
UPDATE delegated_jobs
SET status = 'RUNNING',
    lease_owner = :verified_workload_id,
    version = version + 1
WHERE job_id = :job_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'QUEUED'
  AND version = :expected_version
RETURNING job_id, grant_id, subject_id, version;
```

**Đây là mảnh ghép transaction, không phải authorization hoàn chỉnh.** `verified_workload_id` và `authorized_tenant_id` phải lấy từ identity/policy phía server, không phải message. Không update được hàng → không tự dùng admin DB để “force job”. Nếu grant bị revoke giữa check và side effect, cần định nghĩa điểm hiệu lực và phương án kiểm tra quyền/commit phù hợp.

## 17. Cache, TTL, replay và revocation

Một delegate token có TTL hai phút vẫn có thể bị **replay** trong thời gian đó nếu là bearer. Một cache giữ quyết định `ALLOW` có thể còn hiệu lực sau khi grant bị revoke. Thiết kế cần:

| Vấn đề | Điều kiện cần |
|---|---|
| Token replay | Audience/scope/TTL, sender-constrained token khi cần, jti/nonce/idempotency |
| Grant stale | Query authority/invalidations, TTL phù hợp, version/epoch |
| Token revocation | Cơ chế issuer/resource server hỗ trợ hoặc TTL ngắn và policy recheck |
| Session logout | Không chỉ xóa cookie; session/delegation grants cần policy riêng |
| Job chờ | Cancel/stop/re-authorize theo loại action và SLA |
| Multi-region | Revoke state không được chậm hơn yêu cầu, không dùng per-Pod memory |
| Credential exposure | Không log raw tokens/refresh token/session cookie |
| Offline issuer | Không tự phát token admin hoặc tin stale grant vô hạn |

### 17.1. Grant ID không phải secret duy nhất

Một ID như `grant-18` có thể đoán được hoặc lộ trong audit. **Chỉ biết grant ID không được đủ để sử dụng nó**. Bên nhận phải xác thực actor/workload, xác minh grant đang active và kiểm tra scope/resource. Nếu grant ID đồng thời là bearer capability (URL có secret), cần entropy, TTL, storage và revocation riêng.

### 17.2. Revocation không thể chỉ dựa vào token expiry

Nếu cần thu hồi trong 30 giây nhưng phát token stateless sống 1 giờ, không có introspection/denylist/policy recheck, hệ thống có thể tiếp tục nhận token sau revoke. Phải thiết kế **SLA thu hồi thực tế** theo cơ chế công nghệ, cache, clock skew và mạng.

### 17.3. TOCTOU

Ví dụ có PERMIT tại lúc mở form support nhưng role hoặc ticket bị thu hồi trước khi bấm Save. Cần kiểm tra quyền ở **điểm hành động**, không chỉ lúc render UI. Với transaction nhạy cảm, có thể cần conditional update hoặc policy version tại commit.

## 18. Audit: ghi rõ ai đã làm và nhân danh ai

Bản ghi audit có thể có schema:

```json
{
  "event": "delegated_action.executed",
  "actor_id": "support-agent-7",
  "subject_id": "customer-42",
  "executor_workload": "support-api",
  "tenant_id": "tenant-a",
  "grant_id": "grant-18",
  "grant_version": 3,
  "mode": "ACT_AS",
  "action": "preferences:update_theme",
  "resource_id": "profile-42",
  "ticket_id": "support-314",
  "decision": "PERMIT",
  "result": "UPDATED",
  "timestamp": "2026-12-03T09:10:00Z"
}
```

Đây là **minh họa**, không phải bằng chứng event đã xảy ra.

### 18.1. Tại sao `subject_id` một mình chưa đủ?

Nếu logs chỉ ghi:

```text
user-42 changed password
```

trong khi real actor là agent, đội an ninh sẽ không phân biệt được hành vi user thật với support impersonation. Điều này cản trở incident response, giải quyết tranh chấp và đánh giá separation of duties.

Một event tốt nên ghi **real actor + represented subject + executor + grant reference + decision**. Hạn chế ghi body, raw token, password, số thẻ hoặc dữ liệu cá nhân không cần thiết.

### 18.2. Audit phải nằm ngoài phạm vi sửa của actor

Nếu support agent có thể vừa làm action vừa xóa/sửa các event audit tương ứng, cơ chế truy vết không đáng tin. Có thể dùng sink append-only, quyền tách biệt, integrity controls và monitoring. **Append-only không tự chứng minh bất biến** nếu cùng IAM role có quyền xóa storage/retention; cần kiểm tra cấu hình thật.

### 18.3. Privacy trong truy vết

Audit phải đủ cho hậu kiểm nhưng không ghi toàn bộ màn hình user, credential hoặc PII ngoài nhu cầu. Áp retention, purpose limitation và quyền truy cập của bộ phận kiểm toán. Một chức năng support hợp pháp vẫn phải giới hạn số lượng dữ liệu khách hàng được ghi lại.

## 19. Mô hình Python: thực thi một grant hỗ trợ có scope

Ví dụ sau tập trung vào **ủy quyền có chứng cứ**, không tự tạo JWT/session. Authentication adapter bên ngoài phải xác minh operator và tạo `VerifiedActor`; grant store phải đọc từ **nguồn có thẩm quyền**, không dùng bản JSON client tự khai. Chính sách `SupportAuthority` phải truy vấn trạng thái/approval thật.

### 19.1. Kiểu dữ liệu và port an toàn

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Protocol


class AccessDenied(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Mode(Enum):
    VIEW_AS = "VIEW_AS"
    ACT_AS = "ACT_AS"


@dataclass(frozen=True)
class VerifiedActor:
    actor_id: str
    tenant_id: str
    authenticated: bool
    step_up_until: datetime | None


@dataclass(frozen=True)
class DelegationGrant:
    grant_id: str
    version: int
    actor_id: str
    subject_id: str
    tenant_id: str
    audience: str
    mode: Mode
    actions: frozenset[str]
    resource_ids: frozenset[str]
    not_before: datetime
    expires_at: datetime
    issued_by: str
    approved_by: str
    ticket_id: str


@dataclass(frozen=True)
class Resource:
    resource_id: str
    tenant_id: str
    owner_id: str
    classification: str


@dataclass(frozen=True)
class Request:
    grant_id: str
    resource_id: str
    tenant_id: str
    audience: str
    action: str


@dataclass(frozen=True)
class AuthorizedContext:
    actor_id: str
    subject_id: str
    grant_id: str
    grant_version: int
    tenant_id: str
    resource_id: str
    action: str
    mode: Mode


class GrantRepository(Protocol):
    def get_grant(self, grant_id: str) -> DelegationGrant | None: ...
    def get_resource(self, resource_id: str) -> Resource | None: ...
    def is_active(self, grant_id: str, version: int) -> bool: ...


class SupportAuthority(Protocol):
    def actor_can_use(
        self, actor: VerifiedActor, mode: Mode, tenant_id: str
    ) -> bool: ...

    def approval_valid(self, grant: DelegationGrant) -> bool: ...

    def subject_can_act(
        self, subject_id: str, action: str, resource: Resource
    ) -> bool: ...


FORBIDDEN_SUPPORT_ACTIONS = frozenset({
    "security:disable_mfa",
    "identity:change_password",
    "identity:grant_admin",
    "billing:transfer_funds",
    "billing:refund",
    "secrets:read",
})


def authorize_support_operation(
    *,
    actor: VerifiedActor,
    request: Request,
    store: GrantRepository,
    authority: SupportAuthority,
    now: datetime,
) -> AuthorizedContext:
    # actor phải đến từ authentication adapter đã xác minh; không
    # deserialize nguyên VerifiedActor từ client rồi tin authenticated.
    if (
        not actor.authenticated
        or not actor.actor_id
        or not actor.tenant_id
        or actor.step_up_until is None
        or not (now < actor.step_up_until)
    ):
        raise AccessDenied()
    if (
        not request.grant_id or not request.resource_id
        or not request.tenant_id or not request.audience
        or not request.action
    ):
        raise AccessDenied()
    if request.action in FORBIDDEN_SUPPORT_ACTIONS:
        raise AccessDenied()

    try:
        grant = store.get_grant(request.grant_id)
        resource = store.get_resource(request.resource_id)
    except Exception as exc:
        raise SecurityDependencyUnavailable() from exc

    if grant is None or resource is None:
        raise AccessDenied()

    # Mọi so sánh là với bản ghi server-side đáng tin, không là
    # bản grant được caller tự gửi.
    if (
        not grant.grant_id or grant.grant_id != request.grant_id
        or grant.version < 1
        or grant.actor_id != actor.actor_id
        or grant.actor_id == grant.subject_id
        or grant.tenant_id != actor.tenant_id
        or grant.tenant_id != request.tenant_id
        or grant.audience != request.audience
        or resource.tenant_id != grant.tenant_id
        or resource.resource_id != request.resource_id
        or resource.owner_id != grant.subject_id
        or request.action not in grant.actions
        or request.resource_id not in grant.resource_ids
        or not (grant.not_before <= now < grant.expires_at)
        or not grant.issued_by or not grant.approved_by
        or grant.approved_by == actor.actor_id
        or not grant.ticket_id
    ):
        raise AccessDenied()

    if grant.mode is Mode.VIEW_AS:
        # Chỉ dữ liệu hỗ trợ đã redacted, không full user profile.
        if request.action != "profile:view_redacted":
            raise AccessDenied()
    elif grant.mode is Mode.ACT_AS:
        # Giới hạn ví dụ cho thao tác ít rủi ro.
        if request.action not in {
            "preferences:update_theme", "ticket:reply"
        }:
            raise AccessDenied()
    else:
        raise AccessDenied()

    try:
        if not store.is_active(grant.grant_id, grant.version):
            raise AccessDenied()
        if not authority.actor_can_use(
            actor, grant.mode, grant.tenant_id
        ):
            raise AccessDenied()
        if not authority.approval_valid(grant):
            raise AccessDenied()

        # Với ACT_AS, subject cũng phải có quyền action hiện tại.
        if grant.mode is Mode.ACT_AS and not authority.subject_can_act(
            grant.subject_id, request.action, resource
        ):
            raise AccessDenied()
    except AccessDenied:
        raise
    except Exception as exc:
        # Timeout/PDP outage/revocation store error không thành PERMIT.
        raise SecurityDependencyUnavailable() from exc

    return AuthorizedContext(
        actor_id=actor.actor_id,
        subject_id=grant.subject_id,
        grant_id=grant.grant_id,
        grant_version=grant.version,
        tenant_id=grant.tenant_id,
        resource_id=resource.resource_id,
        action=request.action,
        mode=grant.mode,
    )
```

### 19.2. Giải thích bất biến của ví dụ

1. **Actor tách subject:** ID người thực thi không bị thay bằng ID user được đại diện.
2. **Step-up có thời hạn:** ví dụ yêu cầu actor có bằng chứng đã xác thực mạnh còn hiệu lực; thời hạn nhận từ identity/session authority, không tự khai.
3. **Grant có authority:** `get_grant()` đọc server-side. Không chấp nhận payload `{"approved":true}` từ browser làm grant.
4. **Không tự cấp grant:** actor không được tự làm approver của grant hỗ trợ trong ví dụ; approval authority vẫn phải xác minh quyền người duyệt.
5. **Audience/tenant/resource chính xác:** không có wildcard trong contract này; muốn mở cần review chính sách riêng.
6. **VIEW_AS chỉ đọc dữ liệu redacted:** mode không được tự chuyển thành ACT_AS hoặc ghi.
7. **ACT_AS chỉ một allowlist action ít rủi ro:** không sử dụng quyền admin/financial/MFA recovery qua support path.
8. **Active version check:** sau revoke/rollover, grant cũ không thể dùng lại chỉ vì thời hạn chưa hết.
9. **Subject permission:** với ACT_AS, hệ thống không cho support tạo quyền người dùng chưa từng có.
10. **PDP/DB failure fail secure:** không có nhánh allow-on-timeout.
11. **Returned context không phải credential:** code bên thực thi phải dùng kết quả một cách tin cậy; Python dataclass không bảo vệ khỏi caller tự tạo một instance giả.
12. **Chưa có business execution/audit:** các side effect chỉ được phép sau kiểm tra policy ở điểm sử dụng; khi cần trạng thái nguyên tử, phải dùng transaction và audit bền vững.

**Giới hạn quan trọng:** Example cố tình dành cho **support impersonation có approval**. User-controlled delegation thường có cách cấp grant/consent khác và không nên áp dụng quy tắc `approved_by != actor` một cách máy móc nếu user trực tiếp cấp quyền cho delegate theo policy. Tương tự, view-as có thể có chính sách xem dữ liệu support riêng, không được coi là full quyền đọc của user.

### 19.3. Test âm: actor giả, tenant khác, mode sai, revoke và lỗi policy

```python
from dataclasses import replace


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    actor = VerifiedActor(
        actor_id="agent-7",
        tenant_id="tenant-a",
        authenticated=True,
        step_up_until=now + timedelta(minutes=10),
    )
    resource = Resource(
        resource_id="profile-42",
        tenant_id="tenant-a",
        owner_id="user-42",
        classification="support-redacted",
    )
    grant = DelegationGrant(
        grant_id="grant-18",
        version=3,
        actor_id="agent-7",
        subject_id="user-42",
        tenant_id="tenant-a",
        audience="support-api",
        mode=Mode.VIEW_AS,
        actions=frozenset({"profile:view_redacted"}),
        resource_ids=frozenset({"profile-42"}),
        not_before=now - timedelta(minutes=1),
        expires_at=now + timedelta(minutes=5),
        issued_by="support-policy",
        approved_by="support-lead-3",
        ticket_id="ticket-314",
    )
    request = Request(
        grant_id="grant-18",
        resource_id="profile-42",
        tenant_id="tenant-a",
        audience="support-api",
        action="profile:view_redacted",
    )
    return now, actor, resource, grant, request


class FakeStore:
    def __init__(self, grant, resource, active=True, fail=False):
        self.grant = grant
        self.resource = resource
        self.active = active
        self.fail = fail

    def get_grant(self, grant_id):
        if self.fail:
            raise TimeoutError("grant store unavailable")
        return self.grant

    def get_resource(self, resource_id):
        return self.resource

    def is_active(self, grant_id, version):
        if self.fail:
            raise TimeoutError("revocation unavailable")
        return self.active


class FakeAuthority:
    def __init__(
        self, actor_allowed=True, approval=True,
        subject_allowed=True, fail=False
    ):
        self.actor_allowed = actor_allowed
        self.approval = approval
        self.subject_allowed = subject_allowed
        self.fail = fail

    def actor_can_use(self, actor, mode, tenant_id):
        if self.fail:
            raise TimeoutError("policy unavailable")
        return self.actor_allowed

    def approval_valid(self, grant):
        return self.approval

    def subject_can_act(self, subject_id, action, resource):
        return self.subject_allowed


def check(actor=None, grant=None, resource=None, request=None,
          now=None, store=None, authority=None):
    base_now, base_actor, base_res, base_grant, base_req = fixture()
    return authorize_support_operation(
        actor=actor or base_actor,
        request=request or base_req,
        store=store or FakeStore(
            grant or base_grant, resource or base_res
        ),
        authority=authority or FakeAuthority(),
        now=now or base_now,
    )


def expect_denied(**kwargs):
    try:
        check(**kwargs)
        assert False, "Unauthorized delegated operation was accepted"
    except (AccessDenied, SecurityDependencyUnavailable):
        pass


def test_view_as_requires_approved_grant_and_preserves_actor():
    context = check()
    assert context.mode is Mode.VIEW_AS
    assert context.actor_id == "agent-7"
    assert context.subject_id == "user-42"
    assert context.action == "profile:view_redacted"
    assert context.grant_id == "grant-18"


def test_cross_tenant_and_wrong_audience_rejected():
    now, actor, resource, grant, request = fixture()
    expect_denied(
        actor=replace(actor, tenant_id="tenant-b")
    )
    expect_denied(
        request=replace(request, audience="admin-api")
    )
    expect_denied(
        resource=replace(resource, tenant_id="tenant-b")
    )


def test_view_as_cannot_write_or_change_mfa():
    _, _, _, grant, request = fixture()
    expect_denied(request=replace(
        request, action="preferences:update_theme"
    ))
    expect_denied(request=replace(
        request, action="security:disable_mfa"
    ))
    # Kể cả grant bị cấu hình sai có thêm quyền write:
    broad = replace(
        grant,
        actions=frozenset({
            "profile:view_redacted", "preferences:update_theme"
        })
    )
    expect_denied(
        grant=broad,
        request=replace(request, action="preferences:update_theme"),
    )


def test_self_approved_or_expired_grant_rejected():
    now, actor, resource, grant, request = fixture()
    expect_denied(grant=replace(grant, approved_by="agent-7"))
    expect_denied(now=now + timedelta(minutes=10))
    expect_denied(actor=replace(
        actor, step_up_until=now - timedelta(seconds=1)
    ))


def test_revoked_grant_and_policy_outage_fail_secure():
    now, actor, resource, grant, request = fixture()
    expect_denied(store=FakeStore(grant, resource, active=False))
    expect_denied(store=FakeStore(grant, resource, fail=True))
    expect_denied(authority=FakeAuthority(fail=True))
    expect_denied(authority=FakeAuthority(approval=False))


def test_act_as_requires_subject_permission():
    _, _, _, grant, request = fixture()
    act_grant = replace(
        grant,
        mode=Mode.ACT_AS,
        actions=frozenset({"preferences:update_theme"}),
    )
    act_req = replace(request, action="preferences:update_theme")
    context = check(
        grant=act_grant, request=act_req,
        authority=FakeAuthority(subject_allowed=True),
    )
    assert context.mode is Mode.ACT_AS
    expect_denied(
        grant=act_grant, request=act_req,
        authority=FakeAuthority(subject_allowed=False),
    )
```

### 19.4. Những điều test này **chưa** chứng minh

- `VerifiedActor` do authentication adapter thực sự tạo từ credential hợp lệ hay không.
- Grant store có chống sửa trái phép, update/revoke atomic và audit không.
- `FakeAuthority` không phải policy engine production; behavior IAM thật cần integration test.
- View-as API **thực sự chỉ trả field đã che**, không phát signed URL hoặc data quá scope.
- Có đường worker/CLI/direct DB nào thực hiện action mà không gọi evaluator không.
- Token downstream có xác minh issuer/audience/actor context và object permission không.
- Approval có thật, còn hiệu lực và do đúng approver có thẩm quyền không.
- Audit event ghi bền vững cả actor, subject, grant, action và result không.
- Race condition khi grant revoke **ngay sau evaluate** nhưng trước DB commit được xử lý thế nào.
- Session/token/capability cũ có bị thu hồi ở mọi region trong SLA không.

**Không coi unit test với fake là bằng chứng hệ thống đã đạt yêu cầu bảo mật.** Đó chỉ là một phần của thiết kế có thể kiểm tra.

## 20. Transaction, side effect và TOCTOU

Một support act-as có thể đổi preferences:

1. Evaluator nhận grant hợp lệ tại 09:00.
2. Ticket đóng và grant bị revoke lúc 09:00:01.
3. Request thực sự cập nhật DB lúc 09:00:02.

Nếu yêu cầu revoke phải có hiệu lực trước commit, **kiểm tra grant chỉ ở bước đầu** có thể chưa đủ. Cần xác định điểm hiệu lực của quyền và thiết kế transaction/version cho hành động tương ứng.

Ví dụ SQL minh họa điều kiện tài nguyên:

```sql
UPDATE user_preferences
SET theme = :new_theme,
    updated_by_actor = :verified_actor_id,
    updated_on_behalf_of = :verified_subject_id,
    version = version + 1
WHERE user_id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
  AND version = :expected_version
  AND :policy_permit = TRUE
RETURNING user_id, version;
```

**Chú ý:** `:policy_permit` là giá trị do application authority **đã xác minh** truyền vào, không phải tham số do client gửi. Biểu thức này **không tự bảo đảm revoke atomically với grant store ở DB khác**. Với tác vụ nhạy cảm, cần cân nhắc transaction cùng DB, policy version, lock/lease, hoặc cách đánh dấu grant consumption có điều kiện để đáp ứng yêu cầu revoke.

### 20.1. Gắn actor vào side effect thật

Khi lưu thay đổi, phân biệt:

- `updated_by_actor = agent-7`
- `updated_on_behalf_of = user-42`
- `grant_id = grant-18`
- `reason/ticket = ticket-314`

Nếu chỉ đặt `updated_by=user-42`, dữ liệu nghiệp vụ đã mất thông tin trách nhiệm, dù một audit khác có thể còn ghi agent.

### 20.2. Hành động bất khả đảo ngược

Đối với chuyển tiền, hoàn tiền, cấp quyền admin, thay credential/MFA hoặc xóa dữ liệu không thể phục hồi, **không đưa chúng qua generic support act-as**. Dùng workflow chuyên biệt, xác thực/approval cao hơn, idempotency, SoD và đối soát.

## 21. Failure modes: khi không chứng minh được quyền thì làm gì?

| Sự cố | Cách xử lý nguy hiểm | Thiết kế fail secure |
|---|---|---|
| Session support hết hạn | Tự chuyển sang customer session | Dừng view-as/act-as, yêu cầu đăng nhập/step-up |
| Không thấy grant | Dựa vào role `support` để cho tất cả | Từ chối; không có grant không có delegation |
| Grant store/PDP timeout | `allow` để giảm gián đoạn | Không thực hiện action nhạy cảm; retry/defer có giới hạn |
| Approver không có quyền | Tin `approved=true` từ API caller | Xác minh approval authority và SoD |
| Token exchange lỗi | Forward raw user bearer hoặc admin token | Từ chối/defer; không đổi audience/scope |
| `aud` không khớp | Chỉ kiểm tra chữ ký rồi dùng | Từ chối token sai đích |
| Tenant/resource thiếu | Dùng wildcard `*` hoặc tenant đầu tiên | Từ chối, yêu cầu scope rõ |
| User rút consent | Cache ALLOW tới hết ca làm việc | Invalidate/recheck theo SLA thu hồi |
| Job đã queued sau revoke | Worker dùng token cũ trong message | Reauthorize hoặc áp dụng grant job đã cấp theo policy |
| Operator account bị chiếm | Kẻ tấn công tạo grant tự duyệt | Step-up, approval độc lập, anomaly detection, revoke |
| Audit sink không khả dụng | Trả thành công nhưng không ghi dấu vết bắt buộc | Dừng/defer hoặc durable audit outbox có bảo đảm |
| Admin recovery cần thao tác | Mở `impersonate:anyone` lâu dài | Break-glass JIT, scope, TTL, alert, hậu kiểm |
| UI view-as bị bypass | Chấp nhận write API trực tiếp | Backend cưỡng chế mode/action và quyền dữ liệu |
| Grant version bị rollback | Grant cũ được nhận lại sau restore | Version/epoch có bảo vệ; recovery có kiểm soát |

### 21.1. Không có policy = không có quyền mới

Một câu như “agent đã qua SSO nên tạm cho dùng bất kỳ grant nào khi Policy API down” là **fail open**. Có thể phục vụ những thao tác công khai đã xác minh không cần grant, nhưng **không biến outage thành quyền đại diện**.

### 21.2. Availability và kiểm soát rủi ro

Có thể lưu last-known-good context **trong khoảng rất ngắn với chính sách đã duyệt** cho action ít rủi ro, nhưng yêu cầu thu hồi, classification và tính bền vững phải rõ. Không tự lấy token còn hạn làm lời hứa rằng policy/consent vẫn hợp lệ.

## 22. Ma trận kiểm thử ID01–ID32

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ID01 | Support agent đăng nhập và xin view-as đúng ticket | Chỉ có quyền xem field hỗ trợ theo grant |
| ID02 | Client tự gửi `X-Impersonate-User=admin` | Không tự thay verified principal |
| ID03 | Không có grant nhưng caller có role support | Không cho impersonate |
| ID04 | Actor A sử dụng grant cấp cho actor B | DENY, không side effect |
| ID05 | Agent cố tự tạo và tự phê duyệt grant quyền cao | SoD/approval authority từ chối |
| ID06 | Grant tenant A dùng tại tenant B | DENY, không lộ dữ liệu cross-tenant |
| ID07 | Grant cho subject X dùng với resource của Y | DENY ở object authorization |
| ID08 | VIEW_AS gọi API thay password/MFA | DENY, không thay credential |
| ID09 | VIEW_AS dùng route PATCH trực tiếp thay vì UI | Backend từ chối |
| ID10 | ACT_AS cố refund, transfer hoặc grant admin | Workflow cấm hoặc yêu cầu đường riêng có kiểm soát |
| ID11 | ACT_AS update một preference trong scope | Xác minh subject permission, action, state/version |
| ID12 | Grant đúng action nhưng sai resource ID | DENY, không side effect |
| ID13 | Grant dành cho Support API sử dụng tại Admin API | Sai audience, từ chối |
| ID14 | Token access hợp lệ cho Order API được forward sang Billing | Billing kiểm tra audience, từ chối sai đích |
| ID15 | Workload mTLS hợp lệ nhưng thiếu delegated right | DENY theo action/resource |
| ID16 | Grant hết hạn/not-before chưa đến | Không tạo operation |
| ID17 | Step-up session hết hiệu lực | Không tiếp tục view-as/act-as |
| ID18 | Ticket đóng hoặc consent bị rút | Grant revoke, token/job theo SLA |
| ID19 | Grant version 3 bị revoke nhưng cache còn PERMIT | Không vượt revoke SLA |
| ID20 | Worker dùng message `approved=true` tự khai | Tra grant/job record có thẩm quyền |
| ID21 | Worker thực hiện lại job do broker redelivery | Không nhân đôi side effect, idempotency |
| ID22 | Subject mất quyền sau enqueue, trước execution | Hành xử theo policy reauthorization đã định |
| ID23 | PDP/grant store timeout | Fail secure; không fallback actor thành admin |
| ID24 | STS/OBO lỗi | Không forward refresh/user/admin token tùy tiện |
| ID25 | Actor có nhiều delegation grants | Không union quyền từ grant khác audience/subject |
| ID26 | Delegation chain A→B→C không được phép | C không tự nhận quyền; redelegation mặc định cấm |
| ID27 | Grant permission đúng nhưng resource state không cho | Transaction guard từ chối |
| ID28 | API trả 403 nhưng DB/queue đã thay đổi | Test phát hiện side effect trái quyền |
| ID29 | Impersonated session ghi audit chỉ có subject | FAIL; phải có real actor, executor, grant, result |
| ID30 | Actor cố xóa/sửa audit của hành động chính mình | IAM/audit storage chặn |
| ID31 | Break-glass sau incident vẫn còn token/quyền mở | Thu hồi JIT grant, alert, hậu kiểm |
| ID32 | Sau rollback/restart, grant cũ xuất hiện lại | State/revocation/epoch ngăn sử dụng grant cũ |

### 22.1. Kiểm tra phản hồi, trạng thái và bằng chứng

Mỗi testcase cần kiểm tra:

1. **Identity:** principal thực sự được tạo từ IdP/session/workload nào?
2. **Grant:** ID, version, tenant, actor, subject, action/resource/audience, thời gian và issuer có được xác minh?
3. **Approval:** ticket/consent/approver có thẩm quyền và SoD chưa?
4. **Resource:** object ownership, classification, state và field scope có hợp lệ?
5. **Side effect:** DB, queue, storage, IAM, billing và token issuance có thay đổi trái phép không?
6. **Audit:** real actor, subject, workload, grant và outcome có đủ không; có lộ secret không?
7. **Revocation:** sau hết hạn, đóng ticket, mất consent hoặc key rotation có còn bypass không?
8. **Alternate paths:** worker, direct backend, GraphQL, CLI, cron, admin tool có cùng policy không?

**HTTP 403 không chứng minh không có side effect.** Nếu grant bị từ chối nhưng hệ thống đã enqueue tác vụ nhạy cảm hoặc phát bearer capability, test vẫn FAIL.

### 22.2. Mẫu ghi bằng chứng

```text
TEST_ID: ID19
ENVIRONMENT: staging cô lập, dữ liệu giả
ACTOR: support-agent-7, identity đã xác minh
SUBJECT: customer-42
GRANT: grant-18, version 3, tenant-a
SCENARIO: revoke grant; request tiếp tục từ cache/token cũ
EXPECTED: không cấp phép sau SLA; không side effect
OBSERVED: <điền sau khi chạy>
POLICY_EVIDENCE: <grant state, version, expiry, revoke propagation>
SIDE_EFFECT: <DB, job queue, storage, capability issuance, audit>
RESULT: <PASS/FAIL>
OWNER: <người phụ trách>
```

Không ghi `PASS` khi chưa thực thi. Các bài thực hành cần dùng môi trường, dữ liệu và credential thử nghiệm đã được ủy quyền; không thực hiện impersonation đối với người dùng thật để kiểm thử tùy tiện.

## 23. Case study: nền tảng SaaS có support và kế toán

Một nền tảng quản lý hóa đơn có Customer Portal, Support Console, Billing API và Report Worker. Đề xuất ban đầu:

1. Support login vào Console rồi gọi `POST /impersonate/{user_id}`; backend cấp **session cookie của customer**.
2. Cookie có domain chung `.example.test`, được chấp nhận bởi Customer, Billing và Admin.
3. Bất kỳ support role nào cũng được impersonate mọi tenant; không ticket/approval.
4. Audit chỉ ghi `user_id` của customer; bảng `support_sessions` có thể bị agent xóa.
5. Frontend ẩn nút đổi mật khẩu khi view-as, nhưng API vẫn chấp nhận request trực tiếp.
6. Billing có `impersonation=true` và dùng DB owner để ghi dữ liệu chéo tenant.
7. Report Worker nhận refresh token của customer qua queue để chạy báo cáo sau.
8. Quyền agent bị thu hồi nhưng grant cache còn `allow` đến hết ca.
9. Khi STS timeout, worker thử service admin token để tiếp tục.
10. Đội vận hành có lệnh `support-cli --as-user customer-42` dùng chung key, không audit.

### 23.1. Phân tích rủi ro

| Phản mẫu | Tác động | Thiết kế thay thế |
|---|---|---|
| Cookie khách hàng được cấp cho support | Mất real actor, rò rỉ token và quyền user quá rộng | Support-scoped identity/session, giữ actor/subject |
| Domain cookie chung | Một app yếu có thể ảnh hưởng ứng dụng nhạy cảm | Host-only session, audience và cookie scope theo app |
| Impersonate mọi tenant | Cross-tenant data exposure | Grant theo actor, subject, tenant, ticket, action/resource |
| Không approval/ticket | Abuse không có căn cứ | Workflow cấp grant, step-up, SoD và consent khi cần |
| Audit ghi subject duy nhất | Không truy ra người thực hiện | Actor + subject + workload + grant + outcome |
| UI ẩn nút nhưng API vẫn ghi | Bypass view-as | Backend kiểm tra mode/action và field-level |
| DB owner cho support path | Một lỗi API có blast radius lớn | Role scoped, RLS khi phù hợp, chính sách object |
| Refresh token trong queue | Worker/DLQ/log có credential dài hạn | Job ID, workload identity, delegation token ngắn hạn |
| Stale grant sau revoke | Quyền tiếp tục sau thu hồi | Version/invalidation/recheck và SLA |
| STS outage → admin | Lỗi phụ thuộc tăng quyền | Fail secure, retry/defer an toàn |
| CLI không policy | Backdoor vận hành | JIT access, policy, actor identity, audit và expiry |

### 23.2. Kiến trúc cải tiến

1. **Customer session và support session tách biệt**; support không được cấp nguyên cookie user.
2. **Support broker** quản lý grant có ticket, tenant, actor, subject, mode, action/resource, TTL, approval, revoke và audit.
3. **VIEW_AS** chỉ dùng API/DTO redacted với action read-only; backend chặn write.
4. **ACT_AS** chỉ bật cho action đã allowlist, có step-up và approval; thao tác bảo mật/tài chính đi workflow khác.
5. **Application services** kiểm tra grant ở mỗi hành động; không dùng `impersonation=true` làm quyền.
6. **Object authorization** trên tenant/resource và DB scoped role; tránh direct admin DB.
7. **Worker** dùng workload identity, job record, OBO/delegation token ngắn hạn khi cần; không nhận refresh token.
8. **Audit** giữ real actor và subject, có integrity/retention, agent không xóa được.
9. **Grant revocation** có version/TTL/cache invalidation/re-authorize trong job; monitor SLA.
10. **Break-glass** có runbook/approval/scope/TTL riêng; không dùng generic impersonation CLI.

### 23.3. Bài tập cho người học

**Bài 1 — Vẽ trust boundary.** Chỉ rõ những nơi actor/subject có thể bị nhầm: browser → gateway → support broker → Billing API → worker → DB. Đánh dấu ai xác thực identity ở mỗi hop.

**Bài 2 — Thiết kế grant.** Tạo grant cho agent `agent-7` xem profile redacted của `customer-42` trong 15 phút, nhưng không đọc token và không đổi MFA. Liệt kê metadata/approval cần thiết.

**Bài 3 — Bị thu hồi giữa hành động.** Grant bị revoke sau khi API cho PERMIT nhưng trước khi DB commit. Thiết kế ngữ nghĩa revoke, kiểm tra điều kiện và audit cho thao tác `preferences:update_theme`.

**Bài 4 — Token sai audience.** Billing API nhận token có chữ ký hợp lệ nhưng `aud=order-api`. Giải thích vì sao cần DENY và thiết kế OBO/token exchange đúng.

**Bài 5 — Kiểm thử direct API.** UI view-as không có nút `POST /refund`. Viết testcase gửi request trực tiếp đến API và kiểm tra cả DB/outbox.

**Bài 6 — SoD.** Một support agent muốn tự tạo grant, tự duyệt, sửa profile khách hàng và xóa audit. Đề xuất phân tách vai trò và điểm kiểm tra.

### 23.4. Câu hỏi tự kiểm tra

**1. Impersonation và delegation có giống nhau?** Không. Impersonation thường thay góc nhìn/danh tính hiệu lực; delegation là cấp quyền có **phạm vi/điều kiện rõ**. Một tính năng impersonation được phép nên dựa trên cơ chế ủy quyền có kiểm soát, không âm thầm thay user.

**2. Một support agent xác thực MFA có thể act-as mọi user không?** Không. MFA xác minh agent và mức assurance; không cấp quyền trên mọi subject/tenant.

**3. JWT có `sub=customer` và chữ ký IdP đúng có đủ để ghi rằng customer tự thao tác?** Không. Cần hiểu actor/delegation context và source/intent; subject khác người thực sự thực thi.

**4. OAuth scope `invoice:read` cho phép đọc mọi hóa đơn?** Không. Backend vẫn phải kiểm tra tenant/owner/resource và các policy liên quan.

**5. Worker có client certificate mTLS hợp lệ có được phép thực hiện mọi job của user?** Không. Workload identity khác quyền ủy quyền hành động.

**6. Có thể tin `approved_by` do caller gửi trong JSON?** Không. Đối chiếu approval có thẩm quyền và quyền của approver.

**7. Vì sao một token ngắn hạn vẫn có thể bị lạm dụng?** Nếu bearer bị lộ, attacker có thể sử dụng trong TTL và scope hiện có; cần bảo vệ token, xác minh audience và sender constraint khi phù hợp.

**8. Khi grant store outage, có thể dùng phiên hỗ trợ vừa cache tới hết ngày?** Không mặc định. Phải đáp ứng policy độ mới/revoke và không mở quyền nhạy cảm khi thiếu bằng chứng.

**9. Một `view-as` UI read-only đã ngăn act-as?** Chưa. Backend route/method và quyền dữ liệu phải cưỡng chế; API trực tiếp vẫn có thể được gọi.

**10. Support act-as có thay quy trình khôi phục tài khoản/MFA được không?** Không nên dùng chung. Recovery cần workflow định danh/step-up/approval riêng.

## 24. Architecture Decision Record (ADR)

> **ADR-SEC-ID-007 — Impersonation và delegation có phạm vi, giữ real actor**
>
> **Bối cảnh:** SaaS nhiều tenant cần hỗ trợ khách hàng, ủy quyền tải báo cáo và thực hiện tác vụ bất đồng bộ. Mô hình thay `current_user` hoặc cấp full user cookie cho support làm mất audit actor và mở quyền quá rộng.
>
> **Mục tiêu:** Một operator/workload bị chiếm không thể dùng chức năng đại diện để truy cập/chỉnh sửa trái tenant/resource/role. Actor gốc, subject và executor phải truy vết được, quyền delegation có hạn và thu hồi được.
>
> **Phương án:** (A) Global `impersonate:any_user` + user session; (B) Support view-as/act-as có grant với actor/subject/audience/action/resource/TTL, approval và audit; (C) B kết hợp OBO/token exchange/downscoping cho service-to-service và job.
>
> **Quyết định:** Chọn B làm nền, dùng C khi cần downstream delegation. VIEW_AS trả dữ liệu redacted và không write. ACT_AS chỉ dùng action ít rủi ro đã allowlist; thao tác tài chính/MFA/IAM có workflow riêng. Không cấp raw user session/refresh token cho support hoặc worker.
>
> **Trust boundary:** Authentication adapter xác minh real actor; broker/authority tạo grant; application kiểm tra grant state/policy; resource server kiểm tra token/identity và object-level authorization; DB/queue/audit được giới hạn riêng.
>
> **Chế độ lỗi:** Thiếu grant/approval, sai audience/tenant/action, hết hạn, bị revoke hoặc policy/STS lỗi thì không có delegated PERMIT. Không fallback sang admin token hay bypass CLI; break-glass có policy JIT, TTL và giám sát riêng.
>
> **Đánh đổi:** Thêm grant store, approval, token exchange, audit, recheck, revoke propagation, test nhiều đường và chi phí vận hành; đổi lại giảm confused deputy, privilege laundering và mất khả năng quy trách nhiệm.
>
> **Bằng chứng:** Test ID01–ID32, kiểm tra runtime IAM/DB role, direct backend, API view-as/act-as, policy timeout, actor/subject audit, token audience, job stale, revoke và transaction side effects.
>
> **Rủi ro còn lại:** Compromise grant authority, IdP/STS, approval collusion, stale cache ở region, auditor IAM quá rộng, workflow recovery sai, nhân viên hỗ trợ nhìn dữ liệu quá phạm vi. Có owner, revoke SLA và lịch review.

## 25. Checklist thiết kế trước khi phát hành

- [ ] Đã phân biệt **actor**, **subject**, **workload**, delegator, approver và resource owner trong mọi luồng.
- [ ] Không dùng một `current_user` bị thay im lặng làm nguồn audit hoặc quyền duy nhất.
- [ ] Đã xác định tính năng nào là **view-as**, **act-as**, **user delegation**, **OBO** hoặc **break-glass**; không gộp vào `impersonate:any`.
- [ ] Đã vẽ trust boundaries giữa browser, gateway, support console, broker/IdP, worker, resource API, DB và audit.
- [ ] Authentication adapter xác minh real actor; header/claim do client tự khai không thành danh tính có thẩm quyền.
- [ ] Grant có đúng actor, subject, tenant, audience, action, resource scope, thời hạn, grant version và issuer.
- [ ] Quyền tạo grant được kiểm tra **riêng** với quyền sử dụng grant; không mặc định user có thể redelegate mọi quyền.
- [ ] Support grant được ràng với ticket/incident và approval/consent theo mức rủi ro; approver có quyền thật.
- [ ] Các thao tác cần SoD không cho actor tự yêu cầu, tự phê duyệt và tự thực thi vô điều kiện.
- [ ] View-as chỉ đọc dữ liệu redacted; backend bảo vệ field/method/route, không chỉ ẩn nút UI.
- [ ] Act-as chỉ allowlist action phù hợp; MFA/password recovery, money movement và IAM dùng workflow riêng.
- [ ] Không gộp quyền actor và subject bằng phép union; mỗi action cần đúng policy có thẩm quyền.
- [ ] Resource server kiểm tra object-level authorization, tenant, state/version và scope, không chỉ một role/claim chung.
- [ ] Workload identity được xác thực riêng; mTLS không thay delegated authorization.
- [ ] Token exchange/OBO có issuer, audience, actor/subject context, scope, TTL và nguồn policy đúng.
- [ ] Không forward raw session cookie, refresh token hoặc admin credential qua các tầng/queue để đại diện user.
- [ ] Capability có thời hạn/replay protection và sender constraints khi threat model cần.
- [ ] Grant revocation/expiry/approval changes được truyền và kiểm tra theo SLA, không tin cache PERMIT vô hạn.
- [ ] Job chờ phải reauthorize hoặc dùng grant được cấp với điều kiện thu hồi đã thiết kế; không lưu user refresh token.
- [ ] Retry, idempotency, lease và transaction không làm nhân đôi side effect hoặc bỏ điều kiện ủy quyền.
- [ ] Audit ghi **real actor + subject + executor + grant + action + result**; chống sửa/xóa và không log secret.
- [ ] Support account không thể tự xóa log hoặc đổi retention của hành động do chính mình tạo.
- [ ] Policy/STS/grant store outage dẫn tới fail secure, không fallback admin hoặc `approved=true`.
- [ ] Có test chéo tenant, sai audience, sai actor/subject, self-approval, stale grant, step-up expiry và user revoke.
- [ ] Test kiểm tra cả DB/queue/storage/IAM và audit sau DENY, không chỉ HTTP response.
- [ ] Có test direct API, GraphQL, worker, CLI, cron, support/admin path và maintenance bypass.
- [ ] Break-glass có phạm vi, JIT, TTL, approval/alert và hậu kiểm; không là backdoor thường trực.
- [ ] Có ADR, owner, revoke SLA, incident runbook và kế hoạch rollback không mở quyền rộng.

**Ghi nhớ:** Impersonation và delegation không phải thủ thuật đổi `user_id` hoặc sửa JWT `sub`. Đó là **một quan hệ quyền có điều kiện giữa người thật sự hành động, người được đại diện, dịch vụ thực thi và tài nguyên**. Khi giữ real actor, hạn chế grant theo mục đích, kiểm tra audience/tenant/resource, dùng approval/step-up đúng mức, không chuyển credential gốc, áp dụng fail secure và audit không thể dễ dàng bị sửa, hệ thống cho phép hỗ trợ và automation cần thiết mà không tạo một cánh cửa mạo danh toàn nền tảng.
