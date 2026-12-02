# Support impersonation: hỗ trợ người dùng mà không đánh mất ranh giới phân quyền

Khách hàng Lan ở tenant `T1` báo rằng không thể xem tài liệu `DOC-42` trong ứng dụng SaaS. Bình, nhân viên hỗ trợ của nhà cung cấp, cần tái hiện giao diện và lỗi theo quyền của Lan. Nếu Bình đăng nhập bằng mật khẩu của Lan, thay `session.userId` thành ID của Lan hoặc sử dụng một token có toàn bộ quyền của khách hàng, hệ thống có thể không còn biết **ai thực sự đang hành động**. Bình cũng có nguy cơ nhìn thấy dữ liệu ngoài ticket hỗ trợ hoặc thực hiện các thao tác mà Lan vốn có quyền nhưng nhân viên hỗ trợ **không được phép thực hiện**.

**Support impersonation** là cơ chế cho phép một **actor hỗ trợ thực sự** tương tác với ứng dụng theo **góc nhìn hoặc một phần ngữ cảnh quyền của người dùng được đại diện**, thông qua một phiên hỗ trợ có phạm vi và kiểm toán riêng. Nó có thể giúp chẩn đoán lỗi, nhưng phải bảo toàn hai danh tính: **người thực hiện (real actor)** và **người được đại diện (represented subject)**.

Trong bài này, cơ chế được thiết kế theo nguyên tắc **ủy quyền giảm phạm vi**: một yêu cầu chỉ được thực hiện nếu vừa nằm trong **các quyền mà người dùng được đại diện có trên tài nguyên**, vừa nằm trong **các action/tenant/resource được cấp cho phiên hỗ trợ**, đồng thời thỏa các điều kiện về thời hạn, ticket, xác thực, phê duyệt và policy. Có quyền dùng công cụ impersonation **không phải** giấy phép để bỏ qua authorization của tenant.

Bài **Support impersonation** thuộc chương **Impersonation** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung áp dụng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, kết hợp RBAC, ABAC, quyền theo đối tượng/tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **impersonation**, **delegation**, **support access**, **account switching** và **authentication session** thông thường.
2. Mô hình hóa **real actor**, **represented subject**, **tenant**, **resource**, **support grant**, **session** và **action** như các thực thể khác nhau.
3. Thiết kế impersonation với **ticket/căn cứ, consent hoặc approval theo policy, MFA, scope, thời hạn, giới hạn thao tác và thu hồi**.
4. Giải thích vì sao **quyền hiệu lực là giao của các điều kiện bắt buộc**, không phải hợp tùy ý giữa quyền support và quyền khách hàng.
5. Triển khai policy tại server với TypeScript, SQL và PEP; ngăn lỗi **cross-tenant, privilege escalation, confused deputy, BOLA/IDOR và mass assignment**.
6. Thiết kế audit truy vết được actor thật, giới hạn tài nguyên dẫn xuất, và kiểm thử trường hợp bị thu hồi hoặc sử dụng sai.

## 2. Impersonation là gì và không phải là gì?

Trong hỗ trợ kỹ thuật, impersonation có thể được triển khai theo những mức khác nhau:

| Cơ chế | Mục đích | Điểm khác biệt bảo mật |
| --- | --- | --- |
| **View as user** | Xem giao diện/kết quả theo khả năng của user | Thường chỉ đọc, có thể mô phỏng mà không tạo session acting-as |
| **Support impersonation** | Thực hiện một tập thao tác theo ngữ cảnh user để xử lý ticket | Luôn giữ actor hỗ trợ thật, ticket, scope, expiry và audit |
| **Delegation thông thường** | Chủ thể A trao quyền cụ thể cho B theo policy | B sử dụng grant delegation, không nhất thiết mở giao diện dưới danh tính A |
| **Đổi tài khoản (account switching)** | Cùng người đăng nhập bằng tài khoản khác mà mình sở hữu | Không đại diện người khác; mỗi account được xác thực riêng |
| **Đăng nhập thực bằng mật khẩu của user** | Truy cập như thể actor chính là user | Không phù hợp với hỗ trợ an toàn: mất khả năng truy vết và tăng rủi ro lộ credential |
| **Break-glass** | Ứng cứu khẩn cấp theo chính sách đặc biệt | Cần quản lý, giám sát và giải trình riêng; không phải support impersonation mặc định |

Một hệ thống có thể chỉ cần **view-as read-only** để tái hiện lỗi giao diện. Nếu không cần thao tác thay khách hàng, **không cấp quyền ghi**. Chỉ nên cung cấp các chức năng acting-as khi có lý do nghiệp vụ rõ và các kiểm soát tương ứng.

### 2.1. Ba câu hỏi không được nhập làm một

```text
1. Authentication:
   Ai thực sự đăng nhập và điều khiển phiên hỗ trợ?
   -> actor = support_user/Bình

2. Representation:
   Bình đang xem/đại diện quyền của ai?
   -> representedSubject = tenant_user/Lan

3. Authorization:
   Bình được thực hiện action X trên resource R của T1
   trong support session này không?
   -> kiểm tra cả quyền của Lan, grant của Bình và policy.
```

**Không được** thay danh tính Bình bằng Lan trong mọi log, hay cho rằng vì Lan có `document:delete` thì Bình cũng được xóa tài liệu khi đang impersonate.

### 2.2. Mô hình hai danh tính

```mermaid
flowchart LR
    A[Bình - real actor] --> S[Support session có grant]
    S --> R[Lan - represented subject]
    R --> U[Quyền user trên DOC-42]
    S --> G[Giới hạn hỗ trợ: T1 + DOC-42 + read]
    U --> P[PDP]
    G --> P
    P --> E{Cả hai quyền và context đạt?}
    E -->|Có| V[View-as đọc dữ liệu đã lọc]
    E -->|Không| D[DENY và audit]
```

Khi xem log hoặc lịch sử dữ liệu, phải nói rõ **Bình thực hiện thông qua phiên support đại diện cho Lan**. Không ghi một thao tác hỗ trợ thành hành động tự nguyện của Lan.

## 3. Support impersonation và các ranh giới quyền

### 3.1. User có quyền không có nghĩa support được phép dùng quyền ấy

Giả sử Lan có các permission trong `T1`:

```text
document:read    DOC-42
document:update  DOC-42
document:export  DOC-42
member:invite    T1
```

Bình chỉ được grant hỗ trợ để **đọc DOC-42**. Khi impersonate, Bình chỉ có thể đọc đúng tài liệu đó (và có thể chỉ các trường dữ liệu không nhạy cảm), mặc dù Lan có quyền cập nhật, export và mời thành viên.

Một cách diễn đạt:

```text
EffectiveImpersonationPermission =
    TargetUserPermission(subject=Lan, action, resource, context)
    AND SupportActorPermission(actor=Bình, impersonate)
    AND ScopedSupportGrant(actor, representedUser=Lan, tenant, resource, action)
    AND SessionAndApprovalAndContextValid
    AND NOT MandatoryDeny
```

**Đây là giao logic của các điều kiện**, không phải phép trừ quyền theo role mà hệ thống có thể bỏ qua khi gặp lỗi. Một kết quả `ALLOW` của target-user PDP không đủ nếu support grant không khớp, và support grant hợp lệ không thể cấp cho Lan một quyền mà Lan không có.

### 3.2. User role khác support role

| Chủ thể | Role hoặc quan hệ | Ý nghĩa |
| --- | --- | --- |
| **Lan** | `editor` tại `T1`, owner `DOC-42` | Quyền thật của Lan trên tài nguyên |
| **Bình** | `support_operator` của nền tảng | Có thể xin quyền truy cập công cụ hỗ trợ |
| **Grant hỗ trợ** | `VIEW DOC-42 AS Lan`, hết hạn sau 15 phút | Giới hạn cụ thể của một phiên hỗ trợ |
| **Tenant** | `T1` | Ranh giới dữ liệu, không tự được suy ra từ URL |
| **Resource** | `DOC-42` | Đối tượng cụ thể được phép xem |

Support operator không cần được âm thầm thêm vào mọi membership tenant. Thay vào đó, sản phẩm có thể dùng một **nhánh authorization hỗ trợ riêng**. Nếu tổ chức thực sự yêu cầu guest membership, phải thiết kế rõ, kiểm tra expiry và không ngầm mở rộng quyền nền tảng.

### 3.3. Không dùng `OR` để mở rộng quyền

```ts
// SAI: support role tự vượt mọi kiểm tra của người dùng/tài nguyên.
if (actor.isSupport || targetCanReadDocument) return "ALLOW";

// SAI: gán subject thành user Lan rồi bỏ danh tính Bình.
req.user = representedUser;
await documents.update(req.params.id, req.body);

// Đúng về ý tưởng: PEP cần cả actor, represented subject và grant.
// authorizeImpersonation({ actor, represented, session, grant,
//                          action, resource, context })
```

Quyền giao nhau cũng không loại bỏ **deny bắt buộc**: nếu tài liệu bị `archived`, nằm ngoài tenant, có classification `restricted` hoặc thuộc một phạm vi pháp lý không được hỗ trợ, không được cho phép chỉ vì cả hai chủ thể đều có một role hợp lệ.

## 4. Vòng đời một phiên support impersonation

Một luồng được kiểm soát có thể gồm:

1. **Có căn cứ/ticket**: khách hàng báo lỗi, yêu cầu hỗ trợ hoặc quy trình xử lý hợp lệ; không tự nhập một `ticketId` giả rồi coi như có approval.
2. **Xác minh actor**: Bình đăng nhập bằng danh tính hỗ trợ riêng, tài khoản active, có permission `support:impersonation-request` và MFA mới.
3. **Xác định represented subject**: Lan được tìm từ nguồn IAM của tenant `T1`, account active, không phải ID do client tự chứng minh.
4. **Consent/approval theo policy**: tùy sản phẩm, có thể cần sự đồng ý của khách hàng, phê duyệt độc lập của quản trị viên, căn cứ hợp đồng hoặc các điều kiện phù hợp. **Không tự giả định consent là không cần.**
5. **Chọn scope tối thiểu**: `T1`, `DOC-42`, `document:read`, thời gian 15 phút, lý do, ticket và có thể chỉ cho truy cập những field không nhạy cảm.
6. **Tạo support session riêng**: gắn immutable real actor, represented user, grant ID, scope, createdAt/expiry và trạng thái active; không phát credential đăng nhập bình thường của Lan.
7. **Thực thi từng request**: PEP đánh giá role hỗ trợ, quyền hiện hành của Lan, grant, tenant, tài nguyên, action và điều kiện ABAC.
8. **Kết thúc/thu hồi**: khi ticket đóng, actor/target/grant bị thu hồi, hết hạn hoặc khách hàng dừng phiên; cập nhật session/token/cache/worker theo hợp đồng.
9. **Audit và hậu kiểm**: ghi lý do, người phê duyệt, thời gian, các tài nguyên đã truy cập và quyết định thật. Người có thẩm quyền có thể kiểm tra lịch sử hỗ trợ.

```mermaid
flowchart TD
    T[Ticket có căn cứ] --> A[Actor support xác thực + MFA]
    A --> B[Kiểm tra represented user và tenant]
    B --> C[Consent / approval theo policy]
    C --> D[Grant có scope, action, expiry]
    D --> S[Support session dual identity]
    S --> Q[Request tới PEP]
    Q --> P{User permission AND support grant AND context?}
    P -->|Có| E[Chỉ thực thi action được phép]
    P -->|Không hoặc lỗi| X[DENY]
    E --> L[Audit actor thật và represented user]
    D --> R[Thu hồi hoặc hết hạn]
    R --> X
```

### 4.1. Session hỗ trợ phải khác session của người dùng

Không nên trao cho Bình mật khẩu, refresh token hoặc session cookie của Lan. Một support session nên có:

- **Session ID riêng**, entropy đủ, được ràng buộc với actor đã xác thực và cơ chế bảo vệ cookie/token thích hợp.
- **Actor ID bất biến:** ai thực sự mở phiên support. Không cho đổi `actorId` trong request hoặc qua lựa chọn user trên UI.
- **Represented user/tenant ID có scope:** không tự chuyển từ Lan sang An hoặc từ `T1` sang `T2` bằng cách thay path.
- **Grant ID và expiry:** mỗi request phải liên kết đến grant có hiệu lực, không chỉ tin claim quyền từ lúc tạo phiên.
- **Assurance context:** MFA, trạng thái thiết bị/risk nếu policy yêu cầu; các tín hiệu do server/IdP xác minh.
- **Revocation và version:** cho phép dừng phiên trước hạn, xử lý nhiều phiên đồng thời và mất quyền actor.

Khi tạo session hoặc thay đổi trạng thái nhạy cảm, cần bảo vệ chống **session fixation, replay, CSRF/XSS, token leakage** và không đưa bearer token hỗ trợ vào URL hoặc log.

### 4.2. Điều kiện consent và approval

Consent của khách hàng và approval của tổ chức có ý nghĩa khác nhau. Consent cho biết người dùng/chủ dữ liệu đồng ý theo quy trình; approval xác nhận một actor có thẩm quyền cho phép truy cập hỗ trợ theo policy. Tùy bối cảnh và hợp đồng, có thể yêu cầu cả hai, một trong hai hoặc luồng ứng cứu riêng.

Nếu người tạo ticket đồng thời tự phê duyệt quyền hỗ trợ cho chính mình, rủi ro cao hơn. Có thể áp **Separation of Duties**: người đề xuất không được là người duyệt, các trường hợp nhạy cảm cần hai bên xác nhận, và đối tượng được hỗ trợ thuộc tenant được quản trị đúng phạm vi.

**Lưu ý:** Sự tồn tại của ticket không chứng minh tự động ticket đã được người có thẩm quyền duyệt, chưa đóng và cho phép đúng action. Trạng thái ticket/consent phải được PIP kiểm tra như dữ liệu policy hiện hành.

### 4.3. Trạng thái và giới hạn thời gian

```text
REQUESTED -> APPROVED -> ACTIVE -> REVOKED
                       |        -> EXPIRED
                       +-> DENIED/CANCELLED

Support session chỉ thực thi khi:
state = ACTIVE
AND notBefore <= serverNow < expiresAt
AND ticket/approval/consent còn hiệu lực theo policy
AND actor và target vẫn được phép
```

Lưu timestamp UTC hoặc instant có offset rõ. Mốc `expiresAt` **không được tính là còn hiệu lực**. Nếu mã kiểm tra mốc thời gian chạy ở nhiều dịch vụ, phải có cơ chế nhất quán và giới hạn sai lệch đồng hồ; khi không xác minh được thời gian, chặn action nhạy cảm.

Gia hạn là **thay đổi quyền** và phải qua kiểm tra/approval mới phù hợp. Không cho Bình tự kéo dài support session bằng cách sửa `expiresAt` trong body hoặc refresh token vô thời hạn.

## 5. Những operation nên bị cấm hoặc giới hạn đặc biệt

Một support session thường nên **read-only by default**, rồi mới cân nhắc mở từng action cụ thể với lý do/phê duyệt mạnh hơn.

| Operation | Chính sách support minh họa | Lý do |
| --- | --- | --- |
| `document:read` trên DOC-42 | Có thể cho phép sau kiểm tra đầy đủ | Chẩn đoán lỗi hiển thị hoặc quyền đọc |
| `document:comment` | Chỉ khi grant ghi riêng được duyệt, lưu tác giả thật | Tạo nội dung thay mặt user có thể gây nhầm attribution |
| `document:update` | **DENY** trong luồng view-as cơ bản | Thay đổi dữ liệu khách hàng |
| `document:export` | **DENY** nếu không có policy export riêng | Tạo bản sao khó thu hồi, rủi ro lộ dữ liệu |
| `member:assign-role` | **DENY** | Tự nâng quyền hoặc thay đổi membership tenant |
| `security-settings:update` | **DENY** | Có thể tắt kiểm soát bảo mật của khách hàng |
| `billing:payout-change` | **DENY** | Có rủi ro chuyển tiền hoặc thay đổi tài khoản |
| `credential:reset`, `mfa:disable` | **DENY** trong impersonation | Có thể chiếm quyền tài khoản |
| `api-key:create`, `token:mint` | **DENY** | Tạo credential tồn tại sau phiên hỗ trợ |
| `support:impersonate-another` | **DENY** theo mặc định | Không cho chuyển/nối chuỗi impersonation |

Một số sản phẩm có thể cho phép support cập nhật thông tin đơn giản hoặc thao tác chẩn đoán có side effect. Khi đó phải **định nghĩa một action hỗ trợ riêng**, hạn chế field/resource, yêu cầu approval phù hợp và lưu rõ actor thực. Không dùng một permission `impersonate:anything`.

### 5.1. Quyền đọc từng field vẫn quan trọng

Ngay cả `document:read` được permit, không nên trả nguyên entity từ database gồm secret, access token, thông tin ngân hàng, dữ liệu `restricted` hoặc các trường chỉ dùng nội bộ. Serializer/read-field policy phải xét cả quyền đọc của Lan **và giới hạn hỗ trợ của Bình**, vì quyền đọc object không tự cấp quyền mọi property.

### 5.2. Tài nguyên dẫn xuất phải có chính sách riêng

Một file export, ảnh xem trước, signed URL, search snippet, cache entry hoặc log tracing có thể chứa dữ liệu ngoài scope. Phải kiểm tra entitlement khi truy xuất artifact; không mặc định URL được phát trong phiên support tiếp tục sử dụng được sau khi grant hết hạn hoặc bị thu hồi. Ưu tiên không tạo download/clipboard hàng loạt trong view-as nếu không thực sự cần.

## 6. Tenant isolation và chống confused deputy

Giả sử Bình đang đại diện Lan tại `T1` và có grant chỉ cho `DOC-42`. Bình không được đổi URL thành:

```http
GET /support/tenants/T2/users/lan/documents/DOC-42
Cookie: support_session=<redacted>
```

Ngay cả khi ID document ở hai tenant trùng nhau, PEP phải tải tài nguyên trong **tenant đúng**, xác định user Lan thuộc tenant ấy hay không và so sánh scope của grant. Một `support_session` hợp lệ ở `T1` không chứng minh quyền ở `T2`.

### 6.1. Confused deputy

Một service hỗ trợ có credential database toàn cục là **đại diện có đặc quyền kỹ thuật**. Nếu service cho client tự chọn `representedUserId`/`tenantId` rồi dùng credential mạnh để lấy dữ liệu mà không kiểm tra grant và target permission, nó trở thành **confused deputy**: service mạnh bị dùng để làm điều người gọi yếu không được phép.

Để phòng ngừa:

1. **Không tin request body/header** về `actorId`, `isSupport`, `isAdmin`, `approved`, `tenantMembership` hoặc `targetCanRead`.
2. **Dùng actor thực từ authentication**; represented subject và grant từ phiên/kho cấp quyền đã xác minh.
3. **Chọn action cố định tại server** theo route/service method; không chấp nhận action `document:read` từ client để thay cho endpoint `document:export`.
4. **Tải tài nguyên trong phạm vi tenant** của grant, kiểm tra object-level và field-level.
5. **Không dùng quyền kỹ thuật của service account làm permission nghiệp vụ của support user**.
6. **Re-evaluate trong worker** nếu công việc chạy sau khi grant hết hạn/thu hồi; không tin biến `authorized=true` trong queue.

### 6.2. Không tự chuyển từ represented user thành platform superuser

Một số chính sách cho platform admin xử lý tenant metadata hoặc hỗ trợ qua grant riêng. Không lấy role `platform_admin` làm ngoại lệ `OR` để bypass quyền của Lan. Tính năng impersonation phải giữ ranh giới **actor – represented subject – grant – tenant – resource** ngay cả khi actor có quyền vận hành nền tảng khác.

### 6.3. Cần phân biệt trình diễn UI và thao tác backend

Banner “Bạn đang hỗ trợ Lan” giúp nhân viên nhận biết, nhưng không phải lớp bảo mật. Trình duyệt có thể gọi HTTP trực tiếp qua DevTools hoặc client tự viết. Mọi endpoint, GraphQL resolver, RPC, download và worker phải kiểm tra session impersonation ở **server**; nếu endpoint không hỗ trợ impersonation, **từ chối**, không rơi về quyền bình thường của một trong hai chủ thể.

## 7. Mô hình dữ liệu cho support impersonation

Một phiên support cần được liên kết với **căn cứ được phê duyệt**, không chỉ gắn hai user ID. Ví dụ schema PostgreSQL sau tách bảng grant và session để một grant có thể bị thu hồi và mọi phiên liên quan không còn được thực thi.

### 7.1. Grant có ranh giới tenant, target, resource và thời hạn

```sql
CREATE TABLE support_impersonation_grants (
  id VARCHAR(64) PRIMARY KEY,
  actor_id VARCHAR(64) NOT NULL,
  represented_user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  resource_type VARCHAR(32) NOT NULL,
  resource_id VARCHAR(64) NOT NULL,
  permitted_action VARCHAR(128) NOT NULL,
  ticket_id VARCHAR(64) NOT NULL,
  approved_by VARCHAR(64) NOT NULL,
  consent_ref VARCHAR(64) NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  grant_version BIGINT NOT NULL DEFAULT 1,
  policy_version VARCHAR(64) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  revoked_at TIMESTAMPTZ NULL,
  CHECK (actor_id <> represented_user_id),
  CHECK (actor_id <> approved_by),
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (grant_version > 0)
);

CREATE TABLE support_impersonation_sessions (
  id VARCHAR(64) PRIMARY KEY,
  grant_id VARCHAR(64) NOT NULL
    REFERENCES support_impersonation_grants(id),
  actor_id VARCHAR(64) NOT NULL,
  represented_user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  session_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at)
);

CREATE INDEX support_impersonation_by_actor
  ON support_impersonation_grants(actor_id, tenant_id, state, expires_at);
```

**Schema này chỉ minh họa.** Ràng buộc `actor_id <> approved_by` thể hiện yêu cầu tách người cấp/duyệt của policy ví dụ, **không chứng minh approver có thẩm quyền**. Cần thêm foreign key phù hợp, xác minh target tenant membership, tính toàn vẹn ticket/consent, định nghĩa người được cấp grant và quản lý nhiều action nếu sản phẩm hỗ trợ. Một grant chỉ dành cho **một action trên một resource**, nhằm giảm nguy cơ wildcard trong bài.

Không cho phép session có `expires_at` vượt expiry grant, cũng không để `not_before` trước grant. Các bất biến liên bảng này cần được kiểm soát bởi transaction/service hoặc cơ chế ràng buộc mạnh được thiết kế. Không chỉ dựa vào `CHECK` của một row.

### 7.2. Đọc session và grant phải kiểm tra thời gian thực

```sql
-- Tìm support session hợp lệ gắn với grant cho actor đã xác thực.
SELECT s.id AS session_id,
       s.actor_id,
       s.represented_user_id,
       s.tenant_id,
       s.session_version,
       g.id AS grant_id,
       g.permitted_action,
       g.resource_type,
       g.resource_id,
       g.grant_version
FROM support_impersonation_sessions AS s
JOIN support_impersonation_grants AS g
  ON g.id = s.grant_id
WHERE s.id = :verified_support_session_id
  AND s.actor_id = :authenticated_actor_id
  AND s.represented_user_id = g.represented_user_id
  AND s.tenant_id = g.tenant_id
  AND g.actor_id = s.actor_id
  AND s.state = 'ACTIVE'
  AND g.state = 'ACTIVE'
  AND s.not_before <= clock_timestamp()
  AND clock_timestamp() < s.expires_at
  AND g.not_before <= clock_timestamp()
  AND clock_timestamp() < g.expires_at;
```

Truy vấn này chỉ chứng minh các điều kiện **session/grant ở snapshot đang đọc**, không tự chứng minh actor role, quyền target, ticket còn hiệu lực, consent, resource status hoặc action của request. Nó cũng không tự bảo đảm cả các phép `clock_timestamp()` được gọi tại **một instant y hệt**; production nên lấy một mốc thời gian nhất quán tại decision point rồi xác định rõ semantics commit.

### 7.3. Thu hồi grant và vô hiệu phiên phụ thuộc

```sql
-- Lệnh minh họa: thực hiện sau khi đã xác minh actor có
-- quyền thu hồi grant trong tenant, không tin grant ID tự khai.
UPDATE support_impersonation_grants
SET state = 'REVOKED',
    revoked_at = CURRENT_TIMESTAMP,
    grant_version = grant_version + 1
WHERE id = :grant_id
  AND state = 'ACTIVE'
  AND grant_version = :expected_grant_version;
```

Kiểm tra số row thay đổi. Không cho phép `POST /impersonation/sessions` hoặc refresh token tạo phiên mới từ grant revoked. Các session vẫn có `state=ACTIVE` trong bảng cũng **không được phép** qua PDP vì grant không còn active. Có thể cập nhật session con hoặc revoke version để làm sạch, nhưng chính sách fail-closed không được phụ thuộc vào việc job dọn dữ liệu đã chạy xong.

**Bảo vệ race/TOCTOU:** Khi target bị vô hiệu hóa, membership đổi hoặc tài liệu bị chuyển tenant, quyền đọc phải phản ánh các thay đổi ấy dù bảng support grant không đổi. Mỗi phép kiểm tra phải dùng nguồn thuộc tính có độ tươi phù hợp, và thao tác có side effect cần kiểm tra điều kiện khi commit.

## 8. TypeScript: policy xem tài liệu qua support impersonation

Mã sau dùng một chính sách **view-as read-only** cho `document:read`, nhằm minh họa nguyên tắc **AND** giữa support grant và quyền đọc thực của người được đại diện. Những action không hỗ trợ phải **DENY**, không để chúng rơi về quyền của Lan.

### 8.1. Kiểu dữ liệu và nguồn tin cậy

```ts
type Action =
  | "document:read"
  | "document:update"
  | "document:export"
  | "member:assign-role"
  | "security-settings:update";

type VerifiedActor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  supportRoleActive: boolean;
  verifiedMfaAtMs: number | null;
}>;

type RepresentedUser = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  version: number;
}>;

type SupportGrant = Readonly<{
  id: string;
  actorId: string;
  representedUserId: string;
  tenantId: string;
  resourceId: string;
  permittedAction: "document:read";
  approvedBy: string;
  state: "ACTIVE" | "REVOKED";
  notBeforeMs: number;
  expiresAtMs: number;
  grantVersion: number;
}>;

type SupportSession = Readonly<{
  id: string;
  grantId: string;
  actorId: string;
  representedUserId: string;
  tenantId: string;
  state: "ACTIVE" | "REVOKED";
  notBeforeMs: number;
  expiresAtMs: number;
}>;

type AuthorizationContext = Readonly<{
  nowMs: number;                    // Đồng hồ server.
  ticketApprovedNow: boolean;        // PIP xác minh ticket/căn cứ.
  consentRequirementMet: boolean;   // PIP xử lý consent theo policy.
  targetCanReadObjectNow: boolean;   // PDP tenant/object/read-field đáng tin cậy.
  resourceRestrictedByPolicy: boolean;
}>;

type Decision =
  | { effect: "PERMIT"; basis: "scoped-support-view" }
  | { effect: "DENY"; reason: string };

function validInterval(start: number, end: number, now: number): boolean {
  return Number.isFinite(start) && Number.isFinite(end) &&
    Number.isFinite(now) && start < end &&
    start <= now && now < end;
}

function freshMfa(at: number | null, now: number): boolean {
  return at !== null && Number.isFinite(at) && Number.isFinite(now) &&
    at <= now && now - at <= 5 * 60_000;
}
```

**Điều kiện quan trọng:** `targetCanReadObjectNow` phải do tenant PDP **tính từ quyền hiện hành của Lan trên document thật**, không phải boolean từ client, session UI hoặc user profile chưa kiểm chứng. Trong hệ thống thật nên chuyển nó thành một kết quả PDP có version/policy/reason đáng tin cậy. `ticketApprovedNow` và `consentRequirementMet` cũng là kết quả được xác minh theo grant, tenant và phạm vi cụ thể.

### 8.2. Hàm quyết định: không có đường bỏ qua scope

```ts
function authorizeSupportImpersonation(
  actor: VerifiedActor | null,
  represented: RepresentedUser | null,
  session: SupportSession | null,
  grant: SupportGrant | null,
  action: Action,
  resource: Document,
  context: AuthorizationContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!actor?.authenticated || !actor.active || !actor.supportRoleActive) {
    return deny("INVALID_OR_UNAUTHORIZED_SUPPORT_ACTOR");
  }
  if (!represented?.active || !Number.isFinite(now)) {
    return deny("INVALID_REPRESENTED_USER_OR_CLOCK");
  }
  if (actor.id === represented.id) return deny("SELF_IMPERSONATION_NOT_SUPPORTED");

  // Policy minh họa chỉ cho phép xem, không cho phép update/export/admin.
  if (action !== "document:read") return deny("ACTION_NOT_SUPPORTED_IN_VIEW_AS");
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (resource.classification !== "standard" ||
      context.resourceRestrictedByPolicy) {
    return deny("SENSITIVE_RESOURCE_NOT_ALLOWED");
  }
  if (!represented.activeTenantIds.includes(resource.tenantId)) {
    return deny("REPRESENTED_USER_OUTSIDE_TENANT");
  }

  // Session và grant phải trùng đúng real actor, represented user, tenant.
  if (!session || !grant ||
      session.state !== "ACTIVE" || grant.state !== "ACTIVE" ||
      !session.id || !grant.id ||
      session.grantId !== grant.id ||
      session.actorId !== actor.id || grant.actorId !== actor.id ||
      session.representedUserId !== represented.id ||
      grant.representedUserId !== represented.id ||
      session.tenantId !== resource.tenantId ||
      grant.tenantId !== resource.tenantId ||
      grant.resourceId !== resource.id ||
      grant.permittedAction !== "document:read" ||
      !grant.approvedBy || grant.approvedBy === actor.id ||
      !Number.isSafeInteger(grant.grantVersion) || grant.grantVersion < 1) {
    return deny("SUPPORT_SCOPE_OR_GRANT_INVALID");
  }
  if (!validInterval(session.notBeforeMs, session.expiresAtMs, now) ||
      !validInterval(grant.notBeforeMs, grant.expiresAtMs, now) ||
      session.notBeforeMs < grant.notBeforeMs ||
      session.expiresAtMs > grant.expiresAtMs) {
    return deny("SUPPORT_SESSION_OR_GRANT_EXPIRED");
  }
  if (!context.ticketApprovedNow || !context.consentRequirementMet) {
    return deny("SUPPORT_BASIS_NOT_VALID");
  }
  if (!freshMfa(actor.verifiedMfaAtMs, now)) {
    return deny("FRESH_MFA_REQUIRED");
  }

  // Quyền hỗ trợ KHÔNG được cấp thêm quyền cho người được đại diện.
  if (!context.targetCanReadObjectNow) {
    return deny("REPRESENTED_USER_CANNOT_READ_OBJECT");
  }

  return { effect: "PERMIT", basis: "scoped-support-view" };
}
```

**Đọc quyết định từ trên xuống:** actor phải có quyền dùng công cụ, represented user active và thuộc tenant, action được allowlist, resource an toàn; **sau đó** session/grant phải khớp cả hai danh tính, tenant, document và thời hạn; ticket/consent/MFA đạt; **cuối cùng** chính Lan phải có quyền đọc object. Không có một nhánh `actor.isSupport || targetCanRead`.

**Mã chỉ minh họa logic policy**, không xác minh mật mã token/cookie, bảo đảm tính toàn vẹn của đối tượng từ database, tính đúng của phê duyệt, hay giải quyết hoàn chỉnh mọi TOCTOU. Một triển khai production phải validate schema/runtime, kiểm tra phiên bản policy/grant, kiểm soát revocation và nối policy tenant/read-field thật. Các permission hỗ trợ nhiều action cần một decision function/constraint riêng, **không tự mở rộng type union rồi cho phép mọi action**.

### 8.3. Thử các quyết định theo scope

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const actor: VerifiedActor = {
  id: "usr_binh", authenticated: true, active: true,
  supportRoleActive: true, verifiedMfaAtMs: now - 60_000,
};
const represented: RepresentedUser = {
  id: "usr_lan", active: true, activeTenantIds: ["T1"],
};
const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", version: 7,
};
const grant: SupportGrant = {
  id: "SG-42", actorId: "usr_binh",
  representedUserId: "usr_lan", tenantId: "T1",
  resourceId: "DOC-42", permittedAction: "document:read",
  approvedBy: "admin_an", state: "ACTIVE",
  notBeforeMs: now - 60_000, expiresAtMs: now + 14 * 60_000,
  grantVersion: 2,
};
const session: SupportSession = {
  id: "SS-11", grantId: "SG-42",
  actorId: "usr_binh", representedUserId: "usr_lan",
  tenantId: "T1", state: "ACTIVE",
  notBeforeMs: now - 30_000, expiresAtMs: now + 10 * 60_000,
};
const ctx: AuthorizationContext = {
  nowMs: now, ticketApprovedNow: true, consentRequirementMet: true,
  targetCanReadObjectNow: true, resourceRestrictedByPolicy: false,
};

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc, ctx
);
// PERMIT khi mọi điều kiện thật sự được xác minh từ server.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:export", doc, ctx
);
// DENY: ACTION_NOT_SUPPORTED_IN_VIEW_AS.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read",
  { ...doc, tenantId: "T2" }, ctx
);
// DENY: REPRESENTED_USER_OUTSIDE_TENANT.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read",
  { ...doc, id: "DOC-99" }, ctx
);
// DENY: SUPPORT_SCOPE_OR_GRANT_INVALID.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc,
  { ...ctx, targetCanReadObjectNow: false }
);
// DENY: REPRESENTED_USER_CANNOT_READ_OBJECT.

authorizeSupportImpersonation(
  actor, represented, { ...session, state: "REVOKED" },
  grant, "document:read", doc, ctx
);
// DENY: SUPPORT_SCOPE_OR_GRANT_INVALID.

authorizeSupportImpersonation(
  actor, represented, session, grant, "document:read", doc,
  { ...ctx, nowMs: session.expiresAtMs }
);
// DENY: SUPPORT_SESSION_OR_GRANT_EXPIRED.
```

Các ví dụ thay đổi snapshot dữ liệu **cho từng request**. Trong ứng dụng thật, khi quyền Lan bị gỡ hoặc phiên bị thu hồi, PIP/PDP phải phát hiện theo độ tươi đã cam kết; không tái sử dụng `targetCanReadObjectNow=true` lưu từ lúc tạo session.

## 9. PEP và API: bắt đầu, sử dụng, kết thúc phiên hỗ trợ

**Policy Enforcement Point (PEP)** phải có tại server cho cả khâu **tạo phiên support** và **mỗi action bên trong phiên**. **PDP** đánh giá chính sách, **PIP** cung cấp thuộc tính của actor, target, grant, ticket và object; **PAP** quản lý policy version, action allowlist, approval rule và thời hạn. Quyết định `PERMIT` cần được thực thi theo nghĩa vụ đã định: lọc field, ghi audit, bảo toàn attribution và giới hạn tài nguyên.

### 9.1. Khởi tạo support session

Ví dụ route:

```http
POST /platform/support/impersonation-sessions HTTP/1.1
Content-Type: application/json

{
  "approvedGrantId": "SG-42"
}
```

Client chỉ gửi **ID grant muốn sử dụng**, không tự khai quyền, approver, actor, tenant hay represented user. Server:

1. Xác thực real actor, trạng thái tài khoản, role hỗ trợ và MFA.
2. Tải approved grant theo ID, kiểm tra **grant.actorId** trùng actor, state/time/version và ticket/consent hiện hành.
3. Xác minh represented user ở tenant, scope/action và policy phân loại tài nguyên.
4. Tạo session **riêng**, không vượt expiry grant, ràng buộc actor và target, có expiry ngắn.
5. Ghi sự kiện bắt đầu phiên, trả tham chiếu session bảo mật qua kênh phù hợp; không phát token đăng nhập thực của target.

Một mã phản hồi thành công tạo session **không phải PERMIT vĩnh viễn** cho các request tiếp theo. Mỗi lần đọc tài nguyên vẫn phải qua PDP.

### 9.2. Endpoint đọc document trong phiên support

```ts
// Pseudocode: framework và các service cần do sản phẩm triển khai.
app.get("/platform/support/sessions/:sessionId/documents/:docId",
  requireAuthenticatedSupportActor, async (req, res) => {
    try {
      // Authentication vẫn trả về BÌNH, không bao giờ ghi đè thành LAN.
      const actor = await identity.loadVerifiedSupportActor(req.auth);
      const supportSession = await supportSessions.currentForActor(
        req.params.sessionId, actor?.id
      );
      if (!supportSession) return res.sendStatus(404);

      const grant = await supportGrants.currentById(
        supportSession.grantId
      );
      const represented = await directory.currentRepresentedUser(
        supportSession.representedUserId,
        supportSession.tenantId
      );
      const doc = await documents.findWithinTenant(
        supportSession.tenantId, req.params.docId
      );
      if (!doc) return res.sendStatus(404);

      // Target PDP phải trả lời quyền LAN trên chính DOC-42.
      const entitlement = await tenantPolicy.canReadDocumentNow({
        subject: represented,
        tenantId: doc.tenantId,
        resource: doc,
        action: "document:read",
      });
      const basis = await supportBasis.verifyCurrent({
        grant, supportSession, represented, resource: doc,
      });
      const decision = authorizeSupportImpersonation(
        actor, represented, supportSession, grant,
        "document:read", doc, {
          nowMs: Date.now(),
          ticketApprovedNow: basis.ticketApproved,
          consentRequirementMet: basis.consentSatisfied,
          targetCanReadObjectNow: entitlement.effect === "PERMIT",
          resourceRestrictedByPolicy: basis.resourceRestricted,
        }
      );
      await audit.recordSupportAuthorization({
        realActorId: actor?.id,
        representedUserId: represented?.id,
        supportSessionId: supportSession.id,
        grantId: grant?.id,
        tenantId: doc.tenantId,
        resourceId: doc.id,
        action: "document:read",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Lọc field theo cả target read-field policy và support data policy.
      return res.json(
        serializeSupportReadableFields(doc, represented, actor)
      );
    } catch (error) {
      reportSupportAuthorizationFailure(error);
      return res.sendStatus(503); // Không trả document khi PIP/PDP lỗi.
    }
  });
```

**Đây là pseudocode tích hợp**, không phải ứng dụng sẵn chạy. `tenantPolicy.canReadDocumentNow()` phải kiểm tra RBAC/ABAC/ACL hiện hành, owner/object, trạng thái và tenant; `supportBasis.verifyCurrent()` phải kiểm tra ticket/consent gắn đúng grant và phiên. Nếu không thể tải/kiểm chứng một thành phần, không có permit. Trong production, cần thêm kiểm tra tính nguyên vẹn của session credential, chống CSRF khi dùng cookie, input validation, giới hạn request, đánh giá revoke/consistency và đọc dữ liệu qua lớp có scope.

### 9.3. Kết thúc phiên support

Route `POST /platform/support/sessions/:id/stop` có thể cho **real actor đang sở hữu phiên** hoặc admin có quyền revoke rõ được dừng phiên. Việc dừng phải là update nguyên tử theo state/version, hủy hoặc vô hiệu session token/cookie, ngăn refresh, ghi audit và thông báo theo chính sách.

Nếu Bình đang mở nhiều tab hoặc nhiều session, việc dừng một phiên không tự dừng tất cả phiên khác; phải có khả năng **revoke grant cha** khi yêu cầu kết thúc toàn bộ quyền dựa trên ticket. Một request gửi tới endpoint có ID session của người khác phải bị chặn, không được chỉ dựa vào ID đoán được.

### 9.4. Worker/GraphQL/download không được đi vòng PEP

Nếu cùng tài liệu còn có endpoint `GET /documents/:id/download`, GraphQL `document(id)` hoặc worker render preview, chúng phải hiểu **impersonation context** và áp permission phù hợp. Không cho frontend gọi đường tenant API thường với token support và tự đổi subject. Với job bất đồng bộ, chỉ lưu actor, represented user, grant, operation và scope đã được kiểm chứng; worker phải **tái đánh giá tại thời điểm chạy** hoặc dùng execution lease được thiết kế riêng.

## 10. Audit và minh bạch đối với người dùng

Support impersonation làm tăng rủi ro **khó quy trách nhiệm**: các hành động có thể trông giống như do khách hàng tự thực hiện. Vì vậy audit phải giữ danh tính real actor bất biến và thể hiện rõ khi nào thao tác được thực hiện dưới một ngữ cảnh support.

### 10.1. Một sự kiện audit minh họa

```json
{
  "event": "support_impersonation.authorization_decision",
  "requestId": "req_9204",
  "realActorId": "usr_binh",
  "representedUserId": "usr_lan",
  "supportSessionId": "SS-11",
  "supportGrantId": "SG-42",
  "targetTenantId": "T1",
  "targetResourceId": "DOC-42",
  "action": "document:read",
  "ticketId": "SUP-2042",
  "policyVersion": "support-impersonation-v5",
  "decision": "PERMIT",
  "enforcement": "READ_FILTERED_FIELDS"
}
```

Không ghi raw support cookie, access token, mật khẩu, MFA code, session secret, nội dung document hoặc dữ liệu cá nhân không cần thiết vào log. Giới hạn quyền đọc log, retention và chống sửa/xóa trái phép; liên kết các sự kiện **start, read, deny, stop, expire, revoke** bằng session/grant/request ID.

### 10.2. Attribution đúng trong lịch sử nghiệp vụ

Nếu một action ghi được cho phép trong một chính sách support khác, lịch sử dữ liệu nên thể hiện cả **actor thật** và **người được đại diện**, ví dụ “Bình (Support) cập nhật với quyền đại diện Lan”, thay vì chỉ ghi “Lan cập nhật”. Điều này giúp người xem không nhầm hành động hỗ trợ với hành động tự nguyện của khách hàng.

Nếu hệ thống chỉ lưu một cột `updatedById`, cần mở rộng mô hình audit/actor context thay vì lén ghi đè bằng represented user ID. Với việc đọc dữ liệu, cần audit truy cập nhưng không cần tạo bản ghi chỉnh sửa giả.

### 10.3. Minh bạch trong giao diện

Khi support impersonation đang hoạt động, nên hiển thị banner nổi bật: “Bạn đang xem dưới ngữ cảnh Lan / T1 — phiên hỗ trợ có thời hạn”, action được phép, lý do và nút **Kết thúc hỗ trợ**. Các nút không được phép có thể bị ẩn để giảm nhầm lẫn, **nhưng backend vẫn phải chặn**.

Tùy thỏa thuận và chính sách riêng tư, người dùng hoặc quản trị tenant có thể được thông báo khi phiên bắt đầu/kết thúc, xem lịch sử hỗ trợ hoặc chủ động yêu cầu dừng. Một số quy trình có thể cần trì hoãn thông báo theo căn cứ hợp lệ; điều đó phải được quy định, không để nhân viên hỗ trợ tùy ý vô hiệu hóa dấu vết.

## 11. Thu hồi, cache và thời điểm đánh giá

### 11.1. Điều gì làm phiên hỗ trợ mất quyền?

Một support grant chưa tới expiry vẫn có thể bị chặn khi:

- Real actor bị khóa hoặc mất role `support_operator`.
- Represented user bị vô hiệu hóa, rời tenant hoặc mất permission trên resource.
- Ticket đóng, consent/approval bị thu hồi, hoặc điều kiện hỗ trợ khác không còn đáp ứng.
- Document bị xóa, chuyển tenant, đổi classification, ACL hoặc trạng thái.
- Support session/grant bị revoke, hết hạn hoặc chính sách giới hạn thay đổi.
- MFA của actor hết độ mới, thiết bị không còn tin cậy hoặc risk context không đạt.

Không dùng một cờ `isImpersonating=true` lưu trong browser để quyết định quyền. Khi thiếu chứng cứ hiện hành cần thiết, **fail closed**.

### 11.2. Decision cache phải chứa phạm vi impersonation

Một cache chỉ có key `subjectId+resourceId` có thể dùng nhầm permit của Lan trong phiên bình thường cho Bình trong phiên impersonation, hoặc ngược lại. Cache key/invalidation phải xem xét **realActorId, representedUserId, supportSession/grant/version, tenant, resource, action, policy version, target entitlement, context và thời hạn**.

Không nhất thiết đưa toàn bộ trường thô vào key; trọng tâm là mọi biến khiến quyết định thay đổi phải được phản ánh qua version, TTL hoặc invalidation. `PERMIT` không được cache vượt thời hạn ngắn nhất của session, grant, ticket/approval, MFA, target permission và resource policy có liên quan.

### 11.3. Quyền bị thu hồi giữa lúc request chạy

Giả sử Bình yêu cầu đọc lúc 09:14:59, support session hết hạn lúc 09:15:00, nhưng DB query và trả dữ liệu hoàn tất sau đó. Chính sách phải xác định **mốc thời gian** đủ tin cậy cho read và thời điểm phát dữ liệu. Đối với thao tác ghi nhạy cảm, cần kiểm tra tại **commit** hoặc dùng transaction/version/authorization fence.

Đặc biệt không được enqueue export khi còn grant rồi để worker chạy một giờ sau dựa trên một permit cũ. Với thao tác chỉ đọc, vẫn phải bảo vệ việc fetch/stream nhiều dữ liệu kéo dài; policy có thể giới hạn vòng đời stream, sử dụng session lease ngắn hoặc kiểm tra định kỳ.

### 11.4. Đồng thời nhiều phiên và thay đổi target

Nếu Bình đang impersonate Lan, còn An được cấp một support grant khác để impersonate cùng Lan, mỗi phiên phải được gắn **actor/grant riêng**. Thu hồi grant của Bình không tự thu hồi của An, trừ khi policy yêu cầu dừng hỗ trợ toàn diện; cần audit chính xác từng trường hợp.

Nếu Lan đổi role trong lúc hai phiên còn mở, PEP cả hai phiên phải **đánh giá lại quyền Lan**. Không cho phép một phiên giữ `ALLOW` vì target permission đã được snapshot lúc bắt đầu.

## 12. Những lỗ hổng thường gặp và cách phòng chống

| Thiết kế sai | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Support nhập mật khẩu/OTP của khách hàng | Lộ credential, không biết actor thật | Phiên support dual identity, không biết credential khách hàng |
| Chỉ lưu `effectiveUserId=Lan` | Audit cho rằng Lan đã làm mọi việc | Lưu real actor và represented user riêng |
| `if (isSupport) return ALLOW` | Đọc/sửa mọi tenant | Permission + grant scoped + target policy |
| Chấp nhận `representedUserId` do client gửi | Chuyển sang user khác bằng đổi ID | Ràng buộc vào grant/session server |
| Grant `tenantId=T1` dùng ở `T2` | Cross-tenant leak | So sánh tenant của grant, target, resource |
| Target có read thì support có export | Lộ bản sao dữ liệu | Action allowlist, export policy riêng |
| Impersonation được đổi MFA/role/password | Chiếm quyền tài khoản | Deny list bắt buộc và separate admin workflows |
| Lời mời support chưa được phê duyệt đã ACTIVE | Truy cập thiếu căn cứ | Ticket, consent/approval và trạng thái được PIP kiểm chứng |
| Session còn hạn nhưng grant bị revoke | Tiếp tục truy cập trái quyền | Kiểm tra grant state/version trên request |
| Cache không phân biệt real actor/target | Permission leak giữa sessions | Scope/key/invalidation theo impersonation |
| GraphQL không kiểm tra ngữ cảnh support | Vượt PEP REST | Shared policy và integration tests mọi entry point |
| File preview/signed URL có TTL dài | Dữ liệu sống sau khi support dừng | Artifact authorization và revoke/TTL riêng |
| Audit sau khi lộ dữ liệu, lỗi thì báo chặn | Đã leak dù phản hồi lỗi | Bảo đảm audit obligation trước release khi bắt buộc |
| Chức năng switch user chỉ ở UI | Client gọi thẳng API bypass | PEP server kiểm tra trên từng action |

## 13. Ma trận kiểm thử Support impersonation

Kiểm thử cả **PDP logic** và **HTTP/API thật**. Với request `DENY`, phải xác minh **không có dữ liệu ngoài phạm vi được trả ra, không có thay đổi database và không phát hành artifact trái quyền**.

| Ca kiểm thử | Context | Kết quả mong đợi |
| --- | --- | --- |
| Bắt đầu phiên hợp lệ | Bình có role, MFA mới, grant/approval đúng | Tạo support session riêng, có audit |
| Không có ticket hợp lệ | Grant tự khai hoặc ticket đã đóng | **DENY**, không tạo session |
| Chưa đủ consent theo policy | Ticket có nhưng consent yêu cầu còn thiếu | **DENY** |
| Actor không còn support role | Grant/session vẫn active | **DENY** |
| Actor inactive | Tài khoản hỗ trợ bị khóa | **DENY** |
| MFA actor quá cũ | Grant đúng nhưng MFA hết độ mới | **DENY/STEP-UP**; không trả dữ liệu |
| Giả actor từ body/header | Client khai ID support khác | Không thay principal server |
| Giả target từ request | Đổi Lan sang An trong path/body | **DENY**, session vẫn gắn Lan |
| Đọc đúng document | Lan có read DOC-42, grant cho Bình đúng scope | **PERMIT**, chỉ field hỗ trợ được đọc |
| Lan mất quyền đọc | Target permission đã bị thu hồi | **DENY** dù grant Bình chưa hết hạn |
| Lan rời tenant | Represented membership T1 inactive | **DENY** |
| Cross-tenant | Support grant T1, resource thật thuộc T2 | **DENY** |
| Document khác cùng tenant | Grant DOC-42, request DOC-99 | **DENY** |
| Sai action | Grant read, request update | **DENY** |
| Export trái quyền | Lan có export nhưng support chỉ được read | **DENY** |
| Gán role trong impersonation | Bình gọi `member:assign-role` | **DENY** |
| Reset mật khẩu/MFA | Bình gọi API bảo mật như Lan | **DENY** |
| Resource restricted | DOC-42 tăng classification | **DENY** theo policy ví dụ |
| Resource archived | Document đã archived | **DENY** theo policy ví dụ |
| Session chưa tới giờ | `now < session.notBefore` | **DENY** |
| Session đúng lúc hết hạn | `now = session.expiresAt` | **DENY** |
| Grant hết hạn trước session | Grant expiry đến sớm hơn | **DENY**, không dùng session thay grant |
| Session bị revoke | State REVOKED, cookie còn tồn tại | **DENY** |
| Grant bị revoke | Session còn ACTIVE nhưng grant REVOKED | **DENY** |
| Approval bị thu hồi | Grant vẫn ACTIVE trong database | **DENY** khi approval là điều kiện bắt buộc |
| Session/grant không khớp actor | Session Bình nhưng grant của người khác | **DENY** |
| Session/grant không khớp target | Session Lan, grant An | **DENY** |
| Tự impersonate | Actor trùng represented user trong policy ví dụ | **DENY** |
| Hết quyền khi đổi role | Lan hoặc Bình bị gỡ role trong lúc phiên sống | Phản ánh quyền mới theo revocation contract |
| Cached permit giữa users | Cache từ Lan/Bình tái dùng cho An | Không rò rỉ kết quả |
| GraphQL bypass | Resolver không kiểm tra support context | Integration test phát hiện/chặn |
| Bulk nhiều object | Một danh sách gồm DOC-42 và DOC-99 | Không trả DOC-99 |
| Signed URL sau revoke | Artifact từ phiên support còn tồn tại | Áp policy revoke/TTL, không tự dùng permit cũ |
| Background job chạy muộn | Grant đã hết hạn khi worker thực thi | Không chạy trái scope/hạn |
| Concurrent stop/read | Session dừng giữa lúc query/stream | Thực thi theo consistency contract, không leak trái policy |
| PIP/PDP lỗi | Không tải được target entitlement hoặc ticket | **Fail closed** |
| Audit bắt buộc lỗi | Không bảo đảm log trước khi đọc dữ liệu | Không tiết lộ dữ liệu trái obligation |
| Impersonation lồng nhau | Bình đang support rồi xin impersonate An | **DENY** nếu policy không cho phép |
| Chuyển session sang T2 | Đổi path/session context từ T1 sang T2 | **DENY**, cần grant mới được phê duyệt |
| Xác minh attribution | Một thao tác hỗ trợ được ghi log | Cả real actor và represented subject hiện diện |

Các phép thử nên dùng **đồng hồ giả lập** tại `notBefore/expiresAt`, thay đổi role và grant trong khi session mở, kiểm tra event/audit, xem response thực, truy vấn DB sau khi request bị chặn, và gọi API trực tiếp không qua giao diện. Thêm test luồng IdP, cookie/CSRF, rate limit, cache, GraphQL, download, worker nếu sản phẩm có các đường đó.

### Bài tập tình huống

Tenant `T1` có Lan và document private `DOC-42`. Lan là owner nên có `document:read` và `document:update`. Bình là support operator, vừa làm MFA, có ticket `SUP-2042` được phê duyệt và support grant `SG-42` chỉ cho **view-as read DOC-42** trong 15 phút. Tất cả điều kiện consent/context khác đang đạt.

**Câu hỏi:** (1) Bình có thể đọc DOC-42 qua phiên support không? (2) Có thể sửa DOC-42 vì Lan là owner không? (3) Có thể đọc DOC-99 cùng T1 không? (4) Có thể tiếp tục đọc DOC-42 khi Lan bị gỡ quyền hoặc grant bị thu hồi? (5) Có thể lấy refresh token của Lan để không phải xin approval lại không? (6) Log và lịch sử truy cập cần ghi ai?

**Đáp án:** (1) **Có thể PERMIT** nếu PDP và read-field policy đều đạt. (2) **DENY** vì support grant chỉ cho read; owner privilege của Lan không mở rộng grant. (3) **DENY** vì document khác. (4) **DENY** sau khi thay đổi quyền có hiệu lực theo chính sách thu hồi; session còn hạn không giữ permit cũ. (5) **Không**, support không được nhận credential đăng nhập của Lan. (6) **Bình là real actor**, Lan là represented user, kèm tenant/resource, ticket/grant, policy version, thời điểm và kết quả thực tế.

## 14. Ghi nhớ

- **Support impersonation là một cơ chế hỗ trợ có kiểm soát, không phải đăng nhập thật bằng tài khoản khách hàng.** Luôn giữ hai danh tính: real actor và represented user.
- **Quyền hiệu lực phải thỏa cả quyền của target và quyền hỗ trợ có scope**, cộng với session/ticket/approval/consent/MFA/tenant/resource/context. Không dùng `OR` hoặc role platform làm bypass.
- **Read-only by default**; các action như role assignment, security settings, đổi mật khẩu, MFA, token, export, payout phải bị cấm hoặc có policy/quy trình riêng mạnh hơn.
- **Session impersonation có thời hạn, có thể revoke và không được dùng token của khách hàng**. Khi target mất quyền, actor mất role hoặc grant hết hạn, PEP phải chặn theo hợp đồng revocation.
- **API, GraphQL, worker, search, cache, preview và signed URL** đều phải giữ ranh giới tenant/object và field-level; dữ liệu dẫn xuất không tự được miễn kiểm soát.
- **Audit phải thể hiện ai thực sự hành động** và vì sao. Kiểm thử các trường hợp sai actor/target/tenant/action, thu hồi, cache stale, TOCTOU và side effect thật; khi không xác minh được quyền, **deny by default/fail closed**.
