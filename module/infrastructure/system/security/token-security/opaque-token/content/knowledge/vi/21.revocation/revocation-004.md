# Thu hồi token bởi admin trong hệ thống OAuth 2.0

## 1. “Thu hồi bởi admin” là gì?

**Thu hồi token bởi quản trị viên** (*admin-initiated token revocation*) là việc một chủ thể có quyền quản trị yêu cầu **Authorization Server (AS)** chấm dứt hiệu lực của một hoặc nhiều token, refresh-token family, authorization grant hoặc phiên theo chính sách. Hành động này có thể diễn ra **trước thời điểm token hết hạn tự nhiên**.

Ví dụ: đội an ninh phát hiện laptop của người dùng `user-42` có thể bị chiếm quyền. Người dùng vẫn có **opaque access token** với thời hạn còn 10 phút và một **refresh token** có khả năng xin access token mới trong nhiều ngày. Quản trị viên cần chặn việc tiếp tục truy cập từ thiết bị này, nhưng không nhất thiết vô hiệu hóa mọi phiên của người dùng ở thiết bị khác.

Một yêu cầu “thu hồi token” chỉ hoàn thành về mặt bảo mật khi các thành phần liên quan thực sự **ngừng chấp nhận bằng chứng truy cập đã bị thu hồi**. Điều đó có thể đòi hỏi:

- Kiểm tra người thực hiện có **quyền admin thích hợp** trên đúng tenant/đối tượng hay không.
- Chọn **phạm vi tác động chính xác** để không vô hiệu hóa quá ít hoặc quá nhiều token.
- Ghi trạng thái vào **nguồn dữ liệu có thẩm quyền** và xử lý cạnh tranh với thao tác refresh/issuance.
- Phát sự kiện invalidation tới cache ở AS và Resource Server (RS) khi kiến trúc cần.
- Kiểm tra kết quả introspection, thời hạn cache, replication lag và khả năng thực thi SLO.
- Ghi **audit trail** nhưng không làm lộ raw access token, refresh token hoặc thông tin nhạy cảm.

Bài học thuộc chương **Revocation** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là opaque access token trong OAuth 2.0, cách RS dùng introspection để xác minh hiệu lực, và tác động của thu hồi đối với **scope, audience, expiration, caching, reliability và token lifecycle**.

> **Nguyên tắc cốt lõi:** Quản trị viên có thể có quyền *ra lệnh thu hồi*, nhưng **“admin đã bấm Revoke” không đồng nghĩa “mọi RS đã từ chối token ngay lập tức”**. Cần phân biệt trạng thái đã ghi nhận ở AS, trạng thái đã lan truyền và hiệu lực thực tế tại từng API.

## 2. Khác biệt giữa thu hồi bởi admin và các trường hợp khác

| Hành động | Ai khởi xướng? | Mục đích thường gặp | Ranh giới bảo mật |
|---|---|---|---|
| **Access token tự hết hạn** | Đồng hồ và policy AS/RS | Giới hạn lifetime theo `exp`. | Không nhất thiết có lệnh thu hồi. |
| **Client revocation** | OAuth Client được xác thực | Logout, chấm dứt grant/token mà Client được phép quản lý. | RFC 7009 quy định giao diện token revocation cho Client. |
| **User-initiated logout** | Người dùng hoặc Client thay mặt người dùng | Kết thúc phiên hoặc hủy ủy quyền. | Cần xác định phiên/thiết bị nào; xóa local token chưa đủ. |
| **Admin-initiated revocation** | Admin/đội bảo mật được ủy quyền | Xử lý sự cố, nhân sự nghỉ việc, thu hồi đặc quyền hoặc buộc reauthentication. | Phải kiểm quyền quản trị, tenant, scope tác động, audit và approval. |
| **Client disablement** | AS admin hoặc hệ thống policy | Không cho Client tiếp tục xin token. | Có thể không tự vô hiệu hóa mọi access token đã phát. |
| **Grant/session revocation** | Admin, user hoặc policy | Thu hồi ủy quyền/phiên nền tảng của nhiều token. | Cần kiểm khả năng cascade và thời điểm RS nhận biết. |

**RFC 7009** mô tả **token revocation endpoint** cho Client. Nó **không định nghĩa một API quản trị chuẩn cho phép admin tùy ý thu hồi token của mọi Client, mọi tenant**. Chức năng admin thường là **API nội bộ/management API do sản phẩm thiết kế hoặc cung cấp**, có mô hình xác thực và quyền riêng.

### 2.1. Thu hồi không phải “xóa chuỗi khỏi màn hình”

Nếu Client xóa access token khỏi trình duyệt, một bản sao đã bị đánh cắp vẫn có thể được dùng. Nếu admin xóa một row mà cache còn coi token active, hệ thống chưa chắc chặn được các request tiếp theo.

Thu hồi đúng nghĩa phải làm **quyết định xác minh token** thay đổi theo chính sách. Với opaque token, introspection mới của AS thường có thể trả `active=false`; với JWT xác minh offline, việc thu hồi trước `exp` đòi nguồn trạng thái hoặc cơ chế bổ sung.

### 2.2. Thu hồi không đồng nghĩa thay đổi scope

Thu hồi một token có `scope=tasks:read` làm token đó không còn được chấp nhận. Nó **không tự động thay đổi** scope registry, Client registration hoặc quyền lâu dài của người dùng.

Nếu mục tiêu là ngăn người dùng tiếp tục xin token có quyền `tasks:delete`, ngoài revoke token đang tồn tại có thể cần **sửa grant/policy/role/consent** để AS không cấp lại quyền bị cấm.

## 3. Những tình huống admin cần thu hồi

### 3.1. Sự cố bảo mật khẩn cấp

- Phát hiện refresh token hoặc thiết bị chứa token có nguy cơ bị lộ.
- Có dấu hiệu Client secret/private key bị đánh cắp và phải chặn token liên quan.
- Người dùng bị chiếm tài khoản, attacker có thể tiếp tục refresh token.
- Một integration có hành vi bất thường, cần chấm dứt quyền truy cập ngay.

**Ưu tiên:** chặn token/grant đúng phạm vi bị ảnh hưởng, giữ bằng chứng điều tra, giảm thời gian phát hiện thu hồi tại RS. Có thể cần thực hiện nhiều thay đổi đồng thời: revoke family, disable Client credential, thu hồi grant và kiểm permissions.

### 3.2. Vận hành và vòng đời tài khoản

- Nhân viên rời công ty, admin phải thu hồi các phiên của người đó.
- Người dùng mất điện thoại; chỉ thu hồi refresh-token family của thiết bị.
- Đối tác kết thúc hợp đồng; thu hồi Client/grant và token thuộc integration.
- Chuyển tenant/workspace; chấm dứt quyền theo tenant cũ.
- Reset quyền nhạy cảm; buộc người dùng xác thực lại bằng cơ chế mạnh hơn.

Không nên gom mọi tình huống thành “revoke all” nếu phạm vi thu hồi có thể nhỏ hơn. Ngược lại, khi tài khoản đã bị chiếm, chỉ thu hồi một access token có thể không đủ vì attacker còn refresh token hoặc Client credential.

### 3.3. Tuân thủ và kiểm toán

Một số nghiệp vụ cần admin ghi rõ **ai, lúc nào, lý do gì, phạm vi token nào và kết quả lan truyền ra sao**. Dữ liệu audit cần có độ tin cậy và khả năng truy vết, nhưng tránh ghi giá trị bearer token hoặc thông tin không cần thiết.

## 4. Phạm vi thu hồi: chọn đúng “blast radius”

Thu hồi không nhất thiết là một hành động duy nhất. Cần xác định **đối tượng** của lệnh và **hệ quả lan truyền**.

| Phạm vi | Lệnh minh họa | Điều gì nên bị chặn? | Điều có thể vẫn còn hợp lệ |
|---|---|---|---|
| **Một access token** | `revoke access_token_id=at-42` | Chỉ access token đó. | Refresh token và access token khác nếu policy không cascade. |
| **Một refresh token** | `revoke refresh_token_id=rt-7` | Không được đổi chính refresh token đó. | Access token đã phát nếu không có cascade. |
| **Một refresh-token family** | `revoke family_id=fam-mobile-A` | Token hiện tại và token kế nhiệm trong family/phiên đó. | Family khác của cùng người dùng. |
| **Một authorization grant** | `revoke grant_id=grant-17` | Quyền phát token dựa trên grant này; token liên quan theo policy. | Grant khác, nếu có. |
| **Một session/thiết bị** | `revoke session_id=session-phone-1` | Token/grant gắn với phiên đó. | Session của thiết bị khác. |
| **Một Client** | `disable client_id=integration-X` | Chặn issuance/refresh theo Client, có thể cascade token đã cấp. | Client khác của cùng tenant. |
| **Một user trong tenant** | `revoke subject=user-42, tenant=T` | Các phiên/grant được xác định trong tenant T. | Phiên của user đó ở tenant khác nếu policy tách biệt. |
| **Một tenant/realm** | `revoke tenant=T` | Tập token/grant thuộc tenant theo policy emergency. | Tenant khác, trừ khi dùng chung thông tin bị compromise. |

**Câu hỏi trước khi thực hiện:** “Admin đang muốn chặn **token hiện tại**, **khả năng tạo token mới**, hay **cả hai**?” Nếu chỉ chặn access token hiện có nhưng refresh token vẫn dùng được, Client có thể xin access token mới và tiếp tục truy cập.

### 4.1. Thu hồi một token so với cả phiên

Người dùng mất điện thoại:

```text
user-42
  browser-family-A      -> còn tin cậy
  mobile-family-B       -> thiết bị mất
  tablet-family-C       -> còn tin cậy
```

Nếu thiết kế có family/session binding rõ, admin nên có quyền thu hồi **mobile-family-B** mà không vô tình đăng xuất Browser A và Tablet C. Nhưng nếu không thể xác minh token nào thuộc điện thoại bị mất, một hành động rộng hơn có thể cần được phê duyệt dựa trên phân tích rủi ro.

### 4.2. Thu hồi toàn bộ theo Client cần cân nhắc hệ thống phụ thuộc

Nếu `billing-worker` bị disable, mọi job lấy token mới có thể ngừng chạy. Admin cần nhìn trước **Client ID, owner, grant types, audience, số lượng phiên đang hoạt động và mức độ ảnh hưởng**. Không được biến một thao tác vô hiệu hóa integration thành sự cố hàng loạt ngoài dự kiến.

## 5. Authorization Server và Resource Server phối hợp ra sao?

Sơ đồ dưới đây minh họa một lệnh thu hồi family do admin khởi xướng:

```mermaid
sequenceDiagram
    autonumber
    actor A as Security Admin
    participant UI as Admin Console
    participant API as Admin Management API
    participant P as Authz / Approval Policy
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    participant E as Revocation Event Stream
    participant RS as Resource Server
    A->>UI: Chọn family và lý do thu hồi
    UI->>API: Request có admin authentication và idempotency key
    API->>P: Kiểm actor, tenant, target, scope, approval
    P-->>API: PERMIT hoặc DENY
    API->>AS: Yêu cầu thu hồi đã được ủy quyền
    AS->>DB: Atomic commit revoked state / epoch
    DB-->>AS: Commit thành công
    AS->>E: Publish durable invalidation qua outbox
    AS-->>API: Operation ID và trạng thái committed
    API-->>UI: Thu hồi đã ghi nhận, đang xác nhận lan truyền
    E-->>RS: Invalidate cache nếu tích hợp có hỗ trợ
    RS->>AS: Introspection tiếp theo khi không có cache hợp lệ
    AS-->>RS: active=false
    RS->>RS: Từ chối token theo policy
```

Sơ đồ mô tả **kiến trúc gợi ý**, không phải mọi OAuth server bắt buộc có event stream hay admin API theo cú pháp này. Dù triển khai khác nhau, các tính chất sau vẫn cần rõ:

1. Admin **được xác thực và được ủy quyền** trên đúng target.
2. Trạng thái thu hồi có **điểm commit có thẩm quyền**.
3. Mọi đường phát token/refresh và introspection phải tôn trọng trạng thái đó.
4. Cache và replica có **giới hạn độ cũ**; có cơ chế đo/giám sát.
5. Audit có thể chỉ ra thao tác được yêu cầu, được phê duyệt, đã commit và đã đạt mức hiệu lực nào.

## 6. Admin authentication và authorization: quyền lực cần giới hạn

Lệnh thu hồi ảnh hưởng tới tính sẵn sàng của tài khoản và integration. Một endpoint được bảo vệ chỉ bằng “đăng nhập là admin” chưa đủ.

### 6.1. Xác thực quản trị viên

Các biện pháp có thể gồm:

- SSO doanh nghiệp với xác thực mạnh/MFA theo chính sách.
- **Step-up authentication** trước thao tác khẩn cấp hoặc thu hồi hàng loạt.
- Session admin có thời hạn và ràng buộc thiết bị/ngữ cảnh khi có thể.
- Chống CSRF cho admin console dùng cookie phiên; chống XSS và session fixation.
- Service-to-service authentication cho management API, qua mTLS, private-key JWT hoặc cơ chế tin cậy phù hợp.
- Không truyền credential admin vào query string hoặc log.

**Không dùng một access token chỉ có `tasks:read` để gọi admin revocation API**. API quản trị cần audience/scope và chính sách riêng theo mức đặc quyền.

### 6.2. Phân quyền theo vai trò và thuộc tính

Có thể thiết kế:

| Vai trò/quyền | Phạm vi được phép |
|---|---|
| Helpdesk | Thu hồi một session của người dùng thuộc tenant mình, trong phạm vi cho phép. |
| Tenant security admin | Thu hồi nhiều session/grant thuộc tenant mình quản lý. |
| Client owner | Quản lý token/grant của Client do mình phụ trách theo policy. |
| Global security admin | Xử lý sự cố đa tenant, có kiểm soát đặc biệt và audit. |
| Automation service | Thu hồi theo rule/risk engine đã được phê duyệt, có rate limit và khóa scope. |

Đây là **mô hình gợi ý**, không phải role chuẩn của OAuth. Quyền nên diễn đạt cụ thể: `tokens:revoke:own-tenant` khác `tokens:revoke:any-tenant`. Scope của token admin chỉ là **một lớp kiểm tra**; management API vẫn phải xác minh target thực sự nằm trong tenant và phạm vi actor được phép.

### 6.3. Phòng IDOR/BOLA ở management API

Ví dụ admin tenant A gửi:

```http
POST /admin/v1/revocations HTTP/1.1
Host: auth-admin.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "target": {
    "type": "refresh_family",
    "id": "family-tenant-B-17"
  },
  "reason": "lost_device"
}
```

API **không được chỉ kiểm admin có `tokens:revoke` rồi thực thi**. Phải tra target từ nguồn tin cậy, kiểm `target.tenant_id` và quyền actor trên tenant B; nếu không đạt phải từ chối. Tên family ID hay UUID dài không phải cơ chế authorization.

### 6.4. Ngăn privilege escalation và thao tác tự khóa hệ thống

- Không cho admin cấp cho mình quyền revoke toàn bộ hệ thống chỉ bằng sửa request body.
- Với thu hồi lớn, có thể yêu cầu **dual control / four-eyes approval**: người đề xuất khác người phê duyệt.
- Có quy trình **break-glass** được quản lý riêng cho sự cố khẩn, với lý do, thời hạn, cảnh báo và audit bắt buộc.
- Bảo vệ tài khoản/Client vận hành tối quan trọng bằng policy chuyên biệt thay vì dựa vào một trang admin UI chung.
- Kiểm tra actor và quyền **tại thời điểm thực thi**, không chỉ khi tạo một job thu hồi sẽ chạy nhiều giờ sau.

## 7. Chọn target an toàn mà không lộ bearer token

Admin console nên hiển thị **định danh quản trị** và metadata được phép, thay vì buộc người quản trị dán raw access token.

Ví dụ một danh sách session được phép xem:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `session_id` | `sess-phone-42` | Target có thể quản lý. |
| `subject_id` | `user-42` | Đối tượng, được kiểm quyền hiển thị. |
| `client_id` | `tasks-mobile` | Xác định ứng dụng đang dùng grant. |
| `tenant_id` | `tenant-A` | Ngăn thao tác xuyên tenant. |
| `issued_at / last_used_at` | Timestamp UTC | Đánh giá session và rủi ro. |
| `status` | `active`, `revoked`, `expired` | Hiển thị trạng thái tin cậy. |
| `token_family_id` | `fam-mobile-42` | Thu hồi cả chuỗi refresh thay vì từng token. |
| `device_label` | `Phone of user-42` | Chỉ là nhãn hỗ trợ, không phải bằng chứng danh tính thiết bị. |

**Không nên** đưa access token, refresh token, token digest có thể dùng để tra cứu rộng, client secret hoặc raw introspection response vào giao diện admin.

### 7.1. Admin chọn đối tượng bằng định danh nào?

Một định danh như `family_id` hoặc `session_id` có thể là khóa tham chiếu server-side. API cần tra record và xác minh:

- Issuer/realm có đúng không?
- Tenant có nằm trong phạm vi quyền actor không?
- Record đó thuộc đúng user/Client theo thông tin đáng tin không?
- Có ràng buộc nào ngăn thu hồi (ví dụ yêu cầu approval, action scope) không?
- Bản ghi có còn hoạt động hay đã hết hạn/thu hồi? Cần idempotent response thế nào?

Không dựa duy nhất vào chuỗi `user_id` hoặc `tenant_id` từ form mà chưa đối chiếu nguồn có thẩm quyền.

### 7.2. Tra cứu theo raw token khi thực sự cần

Trong một số tình huống điều tra, hệ thống có thể chỉ biết chuỗi token từ nguồn cảnh báo. Nếu management API hỗ trợ tra cứu theo token, cần bảo vệ đường truyền, hạn chế quyền, không log, digest/HMAC phía AS, kiểm độ dài và retention. Có thể ưu tiên **lookup nội bộ một lần** rồi chuyển sang định danh `token_id`, tránh raw token lan qua ticket, chat hoặc dashboard.

## 8. Thiết kế API thu hồi quản trị: ví dụ tùy biến

**Không có RFC yêu cầu một đường dẫn `/admin/v1/revocations`.** Đây là ví dụ thiết kế management API, tách biệt với `/oauth2/revoke` theo RFC 7009.

### 8.1. Request thu hồi một refresh-token family

```http
POST /admin/v1/revocations HTTP/1.1
Host: auth-admin.example.com
Authorization: Bearer <privileged-admin-token>
Idempotency-Key: revoke-family-req-8X
Content-Type: application/json

{
  "target": {
    "type": "refresh_family",
    "id": "fam-mobile-42"
  },
  "reason_code": "LOST_DEVICE",
  "ticket_id": "SEC-4281",
  "expected_tenant_id": "tenant-A"
}
```

Các trường và endpoint trên là **hợp đồng nội bộ minh họa**. `expected_tenant_id` do Client gửi chỉ là một **điều kiện kiểm tra**; nguồn xác định tenant thật vẫn là record target và quyền admin.

### 8.2. Response cần phản ánh điều đã thật sự xảy ra

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "revop-2026-0042",
  "state": "COMMITTED_PROPAGATING",
  "target_type": "refresh_family",
  "committed_at": "2026-12-05T03:00:00Z"
}
```

Response này nghĩa là **AS đã ghi nhận trạng thái có thẩm quyền và đang/đợi lan truyền**, nếu hệ thống định nghĩa như vậy; nó **không chứng minh tất cả RS đã ngừng chấp nhận token**. Không nên đặt tên state là `EVERYWHERE_REVOKED` khi hệ thống chưa đo/đạt điều kiện đó.

Nếu thao tác đã áp dụng đồng bộ và không có bước bất đồng bộ, API có thể trả `200 OK` với trạng thái hoàn thành theo hợp đồng. Điều quan trọng là **trạng thái trả về không được hứa nhiều hơn mức đã kiểm chứng**.

### 8.3. Một state machine quản trị có thể sử dụng

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Không được ủy quyền
    REQUESTED --> PENDING_APPROVAL: Cần phê duyệt
    PENDING_APPROVAL --> DENIED: Không được phê duyệt / hết hạn
    PENDING_APPROVAL --> APPROVED: Phê duyệt hợp lệ
    REQUESTED --> APPROVED: Không yêu cầu duyệt thêm
    APPROVED --> COMMITTING: Bắt đầu giao dịch
    COMMITTING --> COMMITTED: Trạng thái nguồn đã ghi bền vững
    COMMITTING --> FAILED: Không commit được
    COMMITTED --> PROPAGATING: Phát invalidation
    PROPAGATING --> EFFECTIVE: Đạt tiêu chí hiệu lực được đo
    PROPAGATING --> DEGRADED: Một số vùng/RS chưa xác nhận
    DEGRADED --> EFFECTIVE: Phục hồi và xác nhận
```

Đây là mô hình cho **operation tracking**, không phải state bắt buộc của OAuth. `COMMITTED` khác `EFFECTIVE`; `EFFECTIVE` cần được định nghĩa bằng tiêu chí kiểm chứng (ví dụ mọi RS quan trọng đã nhận epoch hoặc kiểm thử xác minh đã chuyển sang inactive trong SLO).

### 8.4. Idempotency và retry

Với thao tác admin có ảnh hưởng lớn, request có thể bị gửi lại do mất response. Nên hỗ trợ:

- `Idempotency-Key` có phạm vi actor/tenant/operation hợp lý.
- Cùng request key + payload chỉ tạo **một tác động logic**.
- Key giống nhau với payload khác bị từ chối theo hợp đồng.
- Retry không tạo thêm approval, audit hoặc revoke nhầm target khác.
- Một target đã revoked có thể được trả trạng thái “đã thu hồi” thay vì coi là lỗi cần hồi sinh.

Đừng dùng idempotency key do caller tự gửi làm nguồn thẩm quyền: API phải ràng buộc key với actor, target, operation và khoảng thời gian lưu hợp lý.

### 8.5. Preview/dry-run khi thao tác rộng

Trước `revoke all sessions for tenant`, UI có thể yêu cầu endpoint preview:

```json
{
  "target": {
    "type": "tenant",
    "id": "tenant-A"
  },
  "estimated_active_families": 1240,
  "estimated_affected_clients": 17,
  "requires_approval": true,
  "preview_version": "policy-snapshot-42"
}
```

Số liệu là **ước tính**, không phải bảo đảm mọi bản ghi không đổi trước khi commit. Khi thực thi, cần **kiểm lại quyền, tập target và điều kiện về phiên bản/snapshot** để tránh TOCTOU. Không coi một preview cũ là giấy phép thu hồi phạm vi lớn hơn.

## 9. RFC 7009 và API admin có quan hệ ra sao?

### 9.1. Revocation endpoint cho OAuth Client

RFC 7009 định nghĩa yêu cầu revocation điển hình:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_refresh_example&token_type_hint=refresh_token
```

Những điểm quan trọng:

- Bên gọi phải được AS **xác thực/ủy quyền theo yêu cầu của endpoint và loại Client**.
- `token_type_hint` là **gợi ý**, không phải bằng chứng sở hữu token hay quyền revoke.
- AS phải kiểm bên gọi có được phép thao tác với token/grant đó không; Client A không có quyền tự động thu hồi token Client B.
- Response thành công thường **HTTP 200**, kể cả khi token đã không hợp lệ/không được nhận diện, nhằm hạn chế token-existence oracle.
- RFC 7009 mô tả quan hệ revocation giữa access token và refresh token; tác động cụ thể tới token liên quan phụ thuộc khả năng hỗ trợ và policy của AS.

### 9.2. Vì sao admin API nên tách?

Admin có thể cần revoke theo `subject_id`, `family_id`, `client_id` hoặc `tenant_id`, không nhất thiết đang cầm giá trị token. Management API có thể:

- Xác thực người quản trị và kiểm tenant/role/approval.
- Ghi reason code, ticket, correlation ID, affected scope.
- Hỗ trợ preview, batch job, idempotency và trạng thái lan truyền.
- Hạn chế việc quản trị viên phải biết **raw refresh token**.
- Có audit và bảo vệ hoạt động đặc quyền độc lập.

**Không được “lách” RFC 7009** bằng cách tạo một OAuth Client có credential dùng chung cho mọi admin rồi cho nó revoke token của mọi tenant mà không qua policy. Nếu AS hỗ trợ một privileged revocation capability thì quyền đó vẫn phải được kiểm soát và audit.

### 9.3. Không lẫn ý nghĩa HTTP response

HTTP `200` từ revocation endpoint chuẩn **không chứng minh RS đã cập nhật cache**. HTTP `202` của admin management API cũng không tự cho biết sự kiện đã lan truyền. Bảo đảm end-to-end cần mô hình trạng thái và quan sát riêng.

## 10. Ghi trạng thái thu hồi ở nguồn có thẩm quyền

Admin click là sự kiện giao diện; **source of truth** mới quyết định token được chấp nhận hay không.

### 10.1. Mô hình nội bộ gợi ý

```yaml
# Schema nội bộ minh họa, KHÔNG phải YAML RFC 7009.
tokenFamily:
  family_id: fam-mobile-42
  issuer_id: auth-main
  tenant_id: tenant-A
  client_id: tasks-mobile
  subject_id: user-42
  grant_id: grant-91
  current_generation: 7
  current_refresh_token_digest: hmac-demo
  absolute_expires_at: 1893456000
  revoked_at: null
  revocation_version: 11

revocationOperation:
  operation_id: revop-2026-0042
  actor_id: security-admin-8
  reason_code: LOST_DEVICE
  target_family_id: fam-mobile-42
  approval_id: approval-500
  committed_at: null
  state: REQUESTED
```

Nếu admin revoke family, AS có thể cập nhật `revoked_at` và tăng `revocation_version` trong cùng transaction với audit/outbox. Những tên field này tùy triển khai.

**Không lưu raw access token và refresh token trong audit operation.** Nếu cần định danh một token, dùng internal token ID hoặc digest có khóa, phân quyền truy xuất.

### 10.2. Một commit phải có tính chất gì?

1. **Atomicity:** không có trạng thái chỉ revoke một nửa các object có quan hệ bắt buộc nếu policy yêu cầu thu hồi cả family/grant.
2. **Durability:** AS không được xác nhận commit thành công nếu trạng thái có thể biến mất khi node crash theo bảo đảm đã công bố.
3. **Ordering:** một event “active trước revoke” không thể ghi đè state “revoked” mới.
4. **Auditability:** actor, scope, reason và kết quả commit gắn với operation ID.
5. **Recoverability:** sau failover/restore phải giữ hiệu lực revoke và consumed/rotation state.

Không phải mọi storage đều hỗ trợ distributed transaction toàn cục. Có thể chọn **aggregate revocation marker** (family/grant epoch) thay vì cập nhật từng token, nhưng mọi đường xác minh phải đọc marker đó.

### 10.3. Transactional outbox

Một kiến trúc phổ biến là ghi **revocation state + outbox event** trong cùng transaction DB, rồi worker phát sự kiện tới cache consumers:

```text
BEGIN TRANSACTION
  assert admin operation đã được ủy quyền và approval còn hợp lệ
  update token_family
     set revoked_at = now,
         revocation_version = old_version + 1
   where family_id = target
  insert audit_event(...)
  insert outbox_event(type="TOKEN_FAMILY_REVOKED", version=...)
COMMIT

Background dispatcher:
  publish outbox event
  retry until acknowledged according to delivery policy
  consumers apply idempotently, never regress version
```

Đây là **pseudocode kiến trúc**; event dispatcher không phải một tác vụ mà người đọc bắt buộc phải chạy thủ công. Trong bài học, cần hiểu **commit state** và **phát sự kiện** có thể thất bại ở hai thời điểm khác nhau. Outbox giảm nguy cơ “DB đã revoke nhưng event biến mất”, nhưng không bảo đảm mọi RS xử lý ngay tức thì.

## 11. Thu hồi theo token, family, grant hay epoch?

Có nhiều cách biểu diễn trạng thái thu hồi.

### 11.1. Per-token revocation

AS đánh dấu `revoked_at` trên từng token record. Introspection mới có thể đọc record và trả `active=false`.

**Phù hợp khi:** cần revoke chọn lọc một access token hoặc một refresh token.  
**Đánh đổi:** tác động hàng triệu token có thể tốn chi phí cập nhật lớn; cần xử lý cache từng token.

### 11.2. Refresh-token family revocation

AS đánh dấu family bị revoked. Khi refresh, AS kiểm family status; nếu có các access token liên kết và policy yêu cầu cascade, introspection của access token cũng phải tra family/grant state.

**Phù hợp khi:** mất một thiết bị, phát hiện reuse hoặc cần buộc reauthentication cho một phiên.  
**Đánh đổi:** cần mapping token → family đáng tin, xử lý cache và các request đang chạy.

### 11.3. Grant revocation

AS vô hiệu hóa toàn bộ authorization grant hoặc consent. Mọi token đã phát trên grant có thể bị ảnh hưởng theo policy; không được cho Client cấp lại bằng refresh token cũ.

**Phù hợp khi:** user rút quyền của integration, admin chấm dứt ủy quyền hoặc tài khoản bị xâm phạm.  
**Đánh đổi:** phải áp dụng nhất quán lên access/refresh tokens và quản lý grant version.

### 11.4. Subject/Client/tenant revocation epoch

Một cơ chế tối ưu cho thu hồi hàng loạt là lưu **epoch/version** theo subject, Client hoặc tenant:

```text
subject_revocation_epoch[user-42, tenant-A] = 18
token.issued_subject_epoch = 17

if token.issued_subject_epoch < current_subject_revocation_epoch:
    token inactive under this policy
```

Đây là **mô hình nội bộ**, không phải claim chuẩn bắt buộc trong opaque token. Ưu điểm: không cần ghi lại hàng nghìn row để chặn toàn bộ token trước epoch. Nhược điểm: mọi đường xác minh phải đọc epoch tin cậy; nếu cache epoch cũ, token vẫn có thể được chấp nhận.

### 11.5. Không xóa record sớm khiến trạng thái khó chứng minh

Nếu token store dùng record cho lookup, việc xóa record có thể khiến introspection trả inactive khi không tìm thấy, nhưng **backup restore, stale replica hoặc cache cũ** có thể hồi sinh token.

Tombstone, revocation log hoặc epoch cần tồn tại đủ lâu để bảo toàn kết luận revoked trong thời gian token lẽ ra còn hiệu lực và qua cửa sổ phục hồi theo policy. Việc dọn vật lý/retention là công việc riêng.

## 12. Thu hồi refresh token và access token: cascade phải được định nghĩa

### 12.1. Chỉ thu hồi refresh token

Khi một refresh token không còn hợp lệ, Client không được dùng nó để xin token mới. **Access token đã phát trước đó có thể vẫn còn hiệu lực** đến `exp` nếu AS không áp dụng cascade.

Đây là lý do admin không nên kết luận “đã cắt mọi quyền API” chỉ vì refresh token bị thu hồi.

### 12.2. Thu hồi cả family/grant và access token liên quan

Nếu mục tiêu là ngăn thiết bị bị mất gọi API ngay, AS có thể cần:

- Revoke **current refresh token và cả family**.
- Vô hiệu **access token còn sống** gắn với family/grant.
- Invalidate cache tại AS và RS hoặc bảo đảm TTL đủ ngắn theo SLO.
- Kiểm xác minh ở từng RS audience bị ảnh hưởng.

**RFC 7009** có hướng dẫn liên quan khi revoke refresh token và access token thuộc cùng grant; tác động chính xác phụ thuộc AS hỗ trợ revocation các token liên quan. **Admin management API phải nêu rõ policy cascade của riêng nó** thay vì để người quản trị tự đoán.

### 12.3. Nếu chỉ revoke access token

Refresh token chưa bị chặn có thể xin access token mới. Do đó cách này thích hợp với **một token cụ thể bị lộ** khi có đủ bằng chứng refresh token và grant vẫn tin cậy; nếu không, cần cân nhắc phạm vi rộng hơn.

### 12.4. Scope/audience không tự được sửa khi revoke

Token `aud=tasks-api` bị revoke không có nghĩa token của Billing API thuộc grant khác cũng bị revoke, trừ khi có policy cascade. Admin cần nhìn rõ **resource scopes/audiences** và quan hệ grant trước khi thao tác.

## 13. Introspection của opaque token sau admin revocation

### 13.1. Khi token còn hoạt động

RS gọi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_7p_demo&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-mobile",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS tiếp tục kiểm issuer/nguồn AS, audience, thời hạn, scope và quyền trên đối tượng. **`active=true` không phải permission toàn cục**.

### 13.2. Sau khi AS xác định token bị thu hồi

Introspection mới phải phản ánh trạng thái theo hợp đồng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

`active=false` là **Boolean**; AS thường không công bố lý do chi tiết. Không được suy từ response này rằng token chắc chắn đã bị admin revoke — cũng có thể token hết hạn, không tồn tại hoặc AS ẩn metadata vì policy.

### 13.3. Phân biệt token đã bị thu hồi với lỗi introspection

| Tình huống | Ý nghĩa | Hành vi RS |
|---|---|---|
| HTTP 200, `{"active":false}` | AS không chấp nhận token. | Từ chối, thường `401 invalid_token`. |
| HTTP 200, `{"active":true}`, metadata đúng | Có bằng chứng trạng thái để tiếp tục xét quyền. | Kiểm audience/scope/expiry/object policy. |
| HTTP 401 từ AS do credential RS sai | RS không xác thực được tại introspection endpoint. | Không kết luận token inactive; fail closed nếu không có cache hợp lệ. |
| HTTP 5xx/timeout/TLS lỗi | AS không cung cấp kết luận tin cậy. | Fail closed, lỗi dịch vụ phù hợp. |
| HTTP 200 nhưng `active` sai kiểu | Response sai schema. | Fail closed; báo lỗi hợp đồng/tích hợp. |

Admin revocation thành công ở AS **không tạo ngoại lệ** cho RS khi introspection đang outage: RS vẫn phải dùng bằng chứng còn hiệu lực theo policy hoặc từ chối request.

### 13.4. Không tiết lộ lý do admin revoke qua API thông thường

Nếu Client gửi token đã thu hồi và nhận `401 invalid_token`, RS không nên trả “admin Alice đã thu hồi vì nghi ngờ lộ thiết bị” cho bên gọi API. Chi tiết này thuộc audit và thông báo bảo mật được phân quyền, không phải metadata bearer công khai.

## 14. JWT access token: thu hồi trước `exp` cần cơ chế bổ sung

Với **JWT access token** được RS xác minh chữ ký/claims cục bộ, AS không thể thay đổi nội dung JWT đã phát. Nếu không có online status check, blocklist, epoch hoặc cơ chế kiểm chứng bổ sung, token có thể tiếp tục được chấp nhận đến expiration.

| Yếu tố | Opaque + introspection | JWT verification offline |
|---|---|---|
| Nguồn trạng thái mới | AS introspection có thể đọc revoke state cập nhật. | Token JWT đã ký vẫn giữ claims cũ. |
| Thu hồi trước expiry | Có thể nhìn thấy ở introspection mới; cache gây trễ. | Cần cơ chế status bổ sung, hạn ngắn, epoch, blocklist hoặc thay đổi trust policy. |
| Kiểm issuer/audience/scope | Bắt buộc theo hợp đồng. | Bắt buộc sau xác minh chữ ký/profile. |
| Admin revoke grant | AS cần chặn refresh và token liên quan theo policy. | Access JWT đã phát có thể vẫn hợp lệ offline nếu RS không kiểm grant state. |

**Không coi “thu hồi khóa ký JWT” là giải pháp phổ quát để revoke một token đơn lẻ.** Xoay hoặc loại bỏ khóa có thể ảnh hưởng tới **rất nhiều token khác** và có cửa sổ cache JWKS/replication; cần kế hoạch riêng cho compromise của khóa ký.

Đối với JWT theo RFC 9068, RS vẫn phải kiểm chữ ký, issuer, audience, thời hạn, token type và các điều kiện bảo mật tương ứng. Một lệnh admin revoke không làm phép xác minh chữ ký tự động thất bại.

## 15. Hai tầng cache ảnh hưởng thời điểm thu hồi có hiệu lực

Với opaque token, có thể tồn tại **AS token-store cache** và **RS introspection cache**.

```text
Client --opaque access token--> RS
                                   |
                    RS introspection cache (L1)
                                   |
                              cache miss
                                   |
                                   v
                    AS introspection endpoint
                                   |
                    AS token-store cache (L2)
                                   |
                            authoritative DB
```

### 15.1. Timeline minh họa

Giả sử:

```text
10:00:00 AS cache thấy token active=true, TTL 15 giây.
10:00:01 RS introspect và cache active=true, TTL 10 giây.
10:00:05 Admin revoke token, DB commit revoked=true.
10:00:11 RS cache hết hạn, gọi AS.
10:00:11 AS cache vẫn giữ active=true nếu chưa invalidated.
10:00:11 RS lại cache kết quả active=true thêm tối đa 10 giây.
10:00:15 AS cache cũ hết hạn và thấy revocation khi đọc lại.
10:00:21 RS cache mới hết, introspect thấy active=false.
```

Mốc giờ chỉ minh họa **staleness có thể lan qua nhiều lớp**, không phải công thức cứng rằng độ trễ luôn là 15+10 giây.

Nếu sản phẩm cam kết RS chặn token trong **tối đa 5 giây**, chỉ đặt AS TTL 15 giây + RS TTL 10 giây **không đủ** nếu thiếu invalidation/bounded check mạnh hơn.

### 15.2. Các cách giảm độ trễ

- TTL dương tại AS và RS bị chặn theo `exp` và SLO thu hồi.
- Event invalidation tới mọi RS quan trọng khi architecture cho phép.
- Revocation epoch/version hoặc tombstone giúp từ chối bản ghi cũ.
- Online recheck cho hành động nhạy cảm nếu yêu cầu thu hồi gần tức thì.
- Đo thực tế trên mọi node/region thay vì chỉ đo cache eviction một nơi.
- Không dùng stale-on-error tự động để tiếp tục chấp nhận `active=true` sau deadline của cache.

### 15.3. Cache metadata, không cache quyền vô hạn

RS không nên cache `token → allowed=true` dùng chung cho mọi endpoint. Mỗi request vẫn phải kiểm **expected audience của API**, scope thao tác và quyền dữ liệu/tenant trên ngữ cảnh đã xác minh.

Khi admin revoke một **grant** hoặc thay đổi permission của user, cache permission tại RS cũng có thể cần invalidation theo policy riêng, không chỉ cache token.

## 16. Race condition giữa revoke, issuance, refresh và read

### 16.1. Refresh đang diễn ra khi admin revoke

```text
T0 Client gửi RT-A để refresh.
T1 AS Node A đọc family còn active.
T2 Admin revoke family F và commit revoked=true.
T3 AS Node A vẫn cố phát RT-B từ dữ liệu đã đọc ở T1.
```

Nếu không kiểm state/version tại commit, RT-B có thể được phát **sau khi family đã bị thu hồi**. Đây là lỗ hổng nghiêm trọng.

**Giải pháp:** transaction/CAS/serializable transition hoặc một cơ chế consistency tương đương giữa **refresh rotation** và **admin revoke**, bảo đảm không tạo một token kế nhiệm hợp lệ vượt revocation boundary.

### 16.2. Cache read cũ ghi đè tombstone mới

```text
T0 AS cache miss, đọc DB active v=7.
T1 Admin revoke, DB ghi revoked v=8.
T2 AS phát invalidation, cache xóa active.
T3 Read T0 hoàn tất và ghi lại active v=7 vào cache.
```

Chỉ `DEL` cache key không ngăn được race. Có thể dùng:

- Monotonic `revocation_version` với compare-and-set.
- Tombstone có version cao hơn và TTL giữ đủ lâu.
- Epoch/grant generation được đọc từ nguồn tin cậy.
- Durable invalidation event, consumers idempotent, không apply event cũ làm lùi state.
- Bounded TTL và authoritative check cho các trường hợp rủi ro cao.

**Lưu ý:** chỉ **ghi field version** trong JSON không tự bảo đảm được an toàn nếu một stale writer vẫn có quyền overwrite marker mới. Phải thiết kế thứ tự update/cơ chế CAS tương ứng.

### 16.3. Admin revoke hàng loạt khi có token được phát mới

Nếu admin muốn vô hiệu hóa **mọi phiên hiện tại của user** nhưng user có thể tiếp tục đăng nhập trong lúc job duyệt hàng triệu token, cần xác định một **snapshot/epoch boundary**.

Ví dụ:

```text
revoke all tokens issued before subject_epoch=18
new authorization after verified reauthentication -> epoch=18

or

disable subject from obtaining new tokens until incident resolved
```

Cách chọn phụ thuộc policy. Không được chỉ duyệt một danh sách token chụp lúc ban đầu rồi tuyên bố “mọi phiên đã bị thu hồi” nếu việc phát token tiếp tục tạo record mới ngoài tập được chụp.

### 16.4. Request đã được cho phép trước revoke

Một request có thể đã được RS xác minh và bắt đầu xử lý **trước** commit revoke. Thu hồi không tự động hủy mọi transaction đang chạy.

Với thao tác nhạy cảm như chuyển tiền, phê duyệt quyền hoặc thay đổi dữ liệu lớn, RS có thể cần **recheck quyền và trạng thái gần thời điểm commit** hoặc dùng authorization lease/transaction policy đặc thù. Tránh đưa ra bảo đảm “admin revoke sẽ rollback mọi hành động đã bắt đầu”.

## 17. SLO thu hồi và cách xác định thao tác đã có hiệu lực

Cần định nghĩa các mốc:

| Mốc | Ý nghĩa |
|---|---|
| **Request accepted** | Management API đã xác nhận yêu cầu của admin. |
| **Authorized/approved** | Actor và approval policy đã cho phép thao tác. |
| **Committed** | Nguồn trạng thái có thẩm quyền đã ghi revoke/epoch. |
| **Cache invalidated** | Các cache theo kiến trúc đã xóa/cập nhật entry liên quan. |
| **AS introspection inactive** | AS trả `active=false` khi RS introspect theo đường xác minh phù hợp. |
| **RS rejection observed** | API thực tế ngừng chấp nhận token bị ảnh hưởng. |
| **SLO met** | Đạt tiêu chí end-to-end đã công bố trong thời hạn đo. |

### 17.1. Không lấy một HTTP response làm bằng chứng toàn hệ thống

AS có thể trả `200` sau commit, nhưng RS ở region khác vẫn còn cache trong vài giây. Hệ thống quản trị nên trình bày chính xác:

- **COMMITTED:** trạng thái authoritative đã đổi.
- **PROPAGATING:** đang/đợi đồng bộ tới các lớp xác minh.
- **EFFECTIVE:** tiêu chí kiểm chứng được xác nhận.
- **DEGRADED:** có vùng/RS chưa xác nhận trong thời hạn chính sách.

Nếu sản phẩm không có cơ chế biết từng RS đã từ chối, **không nên hiển thị “revoked everywhere”**. Có thể thông báo mức bảo đảm giới hạn: “đã thu hồi tại AS; hiệu lực tại RS tùy thời hạn cache, tối đa theo SLO đã công bố”.

### 17.2. Đo SLO thế nào?

Một SLO minh họa:

```text
P99 thời gian:
  từ AS authoritative commit revocation
  đến tất cả RS quan trọng thuộc một nhóm audience
  bắt đầu từ chối token bị thu hồi
  <= 5 giây theo môi trường đo kiểm
```

Số `5 giây` chỉ là **mục tiêu giả định**, không phải chuẩn OAuth. Cách đo phải định nghĩa vùng, nhóm RS, số request probe, tập token kiểm thử và trường hợp network partition.

**Không đo bằng cách gửi raw token thật vào hệ thống giám sát không được bảo vệ.** Có thể dùng synthetic tokens chỉ dành cho kiểm thử hoặc các tín hiệu epoch/acknowledgement phù hợp.

## 18. Nhiều tenant, issuer và multi-region

### 18.1. Không vượt ranh giới tenant

Một admin tenant A chỉ được thu hồi token thuộc tenant A, trừ khi vai trò và approval cho phép rộng hơn. Token metadata phải được tra từ nguồn tin cậy, không xác định tenant chỉ bằng `X-Tenant-ID` trong request.

Nếu cùng user ID tồn tại ở nhiều tenant, cần cặp `(issuer, tenant, subject)` hoặc định danh ổn định tương đương, không thu hồi mọi token vì tên người dùng trùng nhau.

### 18.2. Phân vùng theo issuer

Nếu tổ chức tin nhiều Authorization Server, một lệnh admin cần định rõ AS/realm nào có thẩm quyền đối với target. Không suy issuer từ chuỗi opaque hoặc một URL do Client tự cung cấp.

### 18.3. Multi-region consistency

AS có thể chạy nhiều region và dùng replica. Sau revoke ở region A, region B có thể đọc state cũ nếu replication trễ.

Các biện pháp cần cân nhắc:

- Leader/owner partition cho mỗi family/grant; ghi revoke và refresh qua cùng nguồn nhất quán.
- Revocation version/epoch có thứ tự, không để replay cũ làm giảm version.
- Durable outbox/event stream và consumers có thể replay/idempotent.
- Fencing token/lease cho node cũ khi failover.
- Fail closed khi không thể chứng minh state cần cho hành động nhạy cảm.
- Kiểm thử network partition, failover và backup restore.

Một **backup trước revoke** có thể khiến token từng revoked xuất hiện active sau restore. Cần giữ revocation log/epoch hoặc chặn các token có state không thể chứng minh, không coi restore DB cũ là khôi phục an toàn.

## 19. Thu hồi theo lô: vận hành an toàn và tránh DoS do admin

Thu hồi hàng nghìn hoặc hàng triệu token có thể ảnh hưởng availability. Bản thân management API là mục tiêu hấp dẫn để kẻ tấn công lạm dụng quyền admin.

### 19.1. Preview → approve → execute → verify

Một quy trình phù hợp:

1. **Preview** phạm vi: tenant, số family, Client, audience, integration quan trọng và thời gian tồn tại token.
2. **Authorize/approve** actor, lý do, incident ID và quy tắc dual-control nếu bắt buộc.
3. **Execute** bằng operation ID và idempotency; dùng snapshot/epoch để khóa ý nghĩa “tất cả trước thời điểm X”.
4. **Persist** trạng thái có thẩm quyền, audit và outbox; không chỉ phát sự kiện rồi hy vọng.
5. **Propagate** invalidation có retry, rate limiting và thứ tự.
6. **Verify** introspection/RS behavior, ghi số lượng đã xử lý và các partition chưa đạt.
7. **Close incident** khi đã biết tác động và xử lý các trường hợp chưa hoàn tất.

### 19.2. Định nghĩa partial failure rõ

Nếu revoke 10.000 family và 300 record không cập nhật được, operation **không được báo thành công toàn bộ**. Trạng thái có thể là `PARTIALLY_COMMITTED` kèm số lượng, partition thất bại và phương án retry.

Không để retry một phần mở rộng scope ngoài snapshot ban đầu. Cần lưu target set/version hoặc bộ lọc đã được phê duyệt với điều kiện ổn định.

### 19.3. Emergency mass revoke

Khi phát hiện signing key hoặc AS credential bị compromise, có thể cần hành động rộng hơn per-token revoke. Đây là quyết định incident response có độ ảnh hưởng cao, thường đòi phối hợp security, vận hành, chủ sở hữu Client và quy trình bảo vệ tính sẵn sàng.

Không mặc định “rotate toàn bộ khóa” là thao tác đầu tiên trong mọi sự cố; phân tích loại token, tập khóa, JWKS cache, khả năng xác minh, Client dependency và khôi phục trước.

## 20. Error handling và phản hồi an toàn cho admin

Management API tùy biến có thể sử dụng mã HTTP theo hợp đồng nội bộ:

| Trường hợp | HTTP gợi ý | Lưu ý |
|---|---|---|
| Chưa xác thực admin | `401 Unauthorized` | Không tiết lộ target có tồn tại không. |
| Admin đã xác thực nhưng thiếu quyền trên target | `403 Forbidden` hoặc `404` nếu policy tránh tiết lộ | Chống IDOR/BOLA. |
| Payload sai schema/target type | `400 Bad Request` | Không thực thi. |
| Yêu cầu cần approval chưa có | `409 Conflict` hoặc trạng thái nghiệp vụ phù hợp | Không tự bỏ approval. |
| Idempotency key dùng lại với payload khác | `409 Conflict` | Không lặp tác động sai. |
| Operation được nhận nhưng đang xử lý | `202 Accepted` | Phải có operation ID và trạng thái rõ. |
| Revoke đã commit theo hợp đồng đồng bộ | `200 OK` hoặc `204 No Content` | Không suy tự động rằng mọi RS đã cập nhật. |
| Authoritative store unavailable | `503 Service Unavailable` | Không trả success khi chưa commit. |
| Một số partition thất bại | `202` cùng trạng thái partial hoặc lỗi batch theo contract | Không báo hoàn thành toàn bộ. |

### 20.1. Phân biệt với lỗi OAuth ở Client/RS

- **`invalid_client`:** OAuth Client không xác thực được với AS token/revocation endpoint.
- **`invalid_grant`:** refresh token/grant hết hạn, đã dùng, đã revoke hoặc không hợp lệ.
- **`invalid_token`:** RS từ chối access token khi gọi API.
- **`insufficient_scope`:** token hợp lệ cho RS nhưng thiếu quyền thao tác.
- **Lỗi management API:** liên quan actor admin, target authorization, approval, commit và propagation.

Một lỗi admin `403` **không có nghĩa token đang bị thu hồi**. API chỉ nên xác nhận “committed” sau khi sự thay đổi có thẩm quyền thực sự xảy ra.

### 20.2. Không tiết lộ target existence

Nếu một admin không có quyền tenant B thử ID của family B, response không nên cung cấp danh sách Client/subject hay metadata tenant B. Có thể dùng `404` chung theo policy để giảm suy đoán sự tồn tại.

## 21. Lỗi không thể xác minh sau khi admin thu hồi

Một trường hợp khó: admin đã revoke thành công nhưng AS introspection gặp outage hoặc RS credential sai.

RS cần phân biệt:

```text
REJECTED:
  Token đã được AS đánh giá inactive hoặc không đáp ứng policy.

INDETERMINATE:
  Không có response introspection đáng tin do timeout/TLS/HTTP/schema lỗi.

VERIFIED:
  AS hoặc cache còn hiệu lực theo policy cung cấp metadata đủ tin cậy.
```

Nếu RS không có cache hợp lệ và introspection thất bại, **không được cho request qua**. Nhưng cũng không nên nói với Client rằng “token bị admin revoke” khi chưa có bằng chứng trạng thái.

### 21.1. Khi RS còn cache `active=true`

Nếu cache vẫn còn hạn **theo chính sách đã chấp thuận**, RS có thể sử dụng metadata cũ trong một cửa sổ mà hệ thống đã chấp nhận. Với tác vụ khẩn cấp, có thể cần **bypass/flush cache hoặc nâng mức consistency** để giảm rủi ro, miễn không tạo đường fail-open.

Nếu cache đã hết hạn, không tự kéo dài `active=true` vô thời hạn khi AS outage. Chính sách stale-on-error cho dữ liệu xác minh token là một quyết định bảo mật rủi ro cao, **không nên mặc định bật**.

### 21.2. Khi chính management API bị outage

Nếu admin không thể gửi lệnh revoke vì hệ quản trị lỗi, không được tuyên bố token đã thu hồi. Cần quy trình break-glass có kiểm soát hoặc API/hạ tầng dự phòng đã được chuẩn bị, không truy cập trực tiếp DB sửa tay tùy tiện và bỏ audit.

Nếu break-glass buộc phải thực hiện cập nhật khẩn, phải bảo đảm vẫn có **authorization, consistency, audit và rollback/recovery plan**.

## 22. Audit trail và bằng chứng cho quyết định quản trị

Thu hồi token do admin là hành động đặc quyền; audit phải trả lời:

| Thuộc tính | Ý nghĩa |
|---|---|
| `operation_id` | Định danh duy nhất của lệnh. |
| `actor_id` / `actor_type` | Người quản trị hoặc automation service đã thực hiện. |
| `auth_context` | Phương thức xác thực/step-up tại thời điểm thao tác, theo mức cần ghi. |
| `authorized_scope` | Quyền quản trị đã được dùng để ra quyết định. |
| `tenant_id` / `issuer_id` | Miền tin cậy tác động. |
| `target_type` / `target_id` | Token/family/grant/Client/session được thu hồi. |
| `reason_code` / `ticket_id` | Lý do và hồ sơ nghiệp vụ/sự cố. |
| `approval_id` | Phê duyệt bổ sung nếu cần. |
| `requested_at` / `committed_at` | Phân biệt lúc yêu cầu và lúc trạng thái nguồn đổi. |
| `version_before` / `version_after` | Giúp phát hiện race và kiểm tra thứ tự. |
| `propagation_status` | Các vùng/RS đã xác nhận đến đâu. |
| `result_code` | Thất bại, thành công, partial hoặc degraded. |

Một event audit minh họa:

```json
{
  "operation_id": "revop-2026-0042",
  "actor_id": "security-admin-8",
  "actor_type": "human",
  "target_type": "refresh_family",
  "target_id": "fam-mobile-42",
  "tenant_id": "tenant-A",
  "reason_code": "LOST_DEVICE",
  "ticket_id": "SEC-4281",
  "approval_id": "approval-500",
  "result": "COMMITTED_PROPAGATING",
  "committed_at": "2026-12-05T03:00:00Z",
  "revocation_version": 12
}
```

**Không log:** raw access token, refresh token, HTTP `Authorization`, Client secret, private key, đầy đủ introspection JSON hay chứng cứ người dùng không cần thiết. Nếu audit cần liên kết token, dùng ID nội bộ hoặc digest có khóa, có phân quyền và thời hạn lưu phù hợp.

### 22.1. Audit chống sửa và quyền xem

- Bảo vệ integrity, hạn chế xóa/sửa audit tùy tiện.
- Quyền xem audit tách với quyền thực hiện revoke khi hợp lý.
- Có retention và cơ chế xóa dữ liệu theo quy định tổ chức/pháp lý.
- Không dùng audit log như kho lưu token có thể replay.
- Có cảnh báo khi admin thực hiện thao tác nhiều hơn bình thường hoặc ngoài khung quyền.

## 23. Runbook thu hồi bởi admin khi phát hiện sự cố

Một quy trình vận hành cụ thể:

### Bước 1 — Xác nhận nguyên nhân và phạm vi

Xác định token/thiết bị/Client/grant nào có nguy cơ bị lộ; phân biệt compromise của **access token**, **refresh token**, **Client credential** hay **AS signing key**. Ghi incident ID và mức rủi ro.

### Bước 2 — Chọn target tối thiểu đủ để chặn

Nếu một mobile device bị mất, có thể chọn một family. Nếu credential của cả Client bị lộ, cần xem xét disable Client/rotate credential và revoke grants/token của Client. Nếu toàn bộ tài khoản bị chiếm, có thể cần revoke mọi session/refresh family của subject.

### Bước 3 — Kiểm admin authorization và approval

Đảm bảo actor có quyền trên đúng tenant/issuer và target. Với thao tác lớn, thực hiện step-up/dual approval hoặc break-glass theo quy trình khẩn đã được phê duyệt.

### Bước 4 — Preview tác động

Liệt kê số family/session/grant bị ảnh hưởng, Client quan trọng, audience, và kiểm xem revoke một phần có để lại khả năng refresh/issuance từ grant khác không.

### Bước 5 — Thực thi idempotent

Gửi request management API với operation ID/idempotency key, lý do và phạm vi rõ. Chỉ chấp nhận kết luận `COMMITTED` sau khi authoritative state thực sự ghi thành công.

### Bước 6 — Kiểm propagation và RS behavior

Đo thời gian AS trả `active=false` cho access token liên quan, kiểm invalidation cache, trạng thái của RS ở các audience và region khác nhau. Nếu không có khả năng đo mọi RS, ghi rõ giới hạn bảo đảm và SLO được thiết kế.

### Bước 7 — Chặn khả năng tái phát

Nếu đối tượng đã bị chiếm vẫn có thể xin token mới, cần sửa grant/policy, reset credentials, khóa Client/session, yêu cầu reauthentication hoặc áp policy khác. **Revoke token cũ mà vẫn cấp token mới cùng quyền** có thể không giải quyết sự cố.

### Bước 8 — Thông báo và đóng sự cố

Gửi thông báo cho người bị ảnh hưởng và chủ hệ thống theo kênh phù hợp, không tiết lộ credential. Lưu audit, kiểm hệ thống hồi phục, phân tích nguyên nhân và cập nhật biện pháp phòng ngừa.

## 24. Case study: mất điện thoại của người dùng

### 24.1. Bối cảnh

Giả sử hệ thống có:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Mobile Client: `tasks-mobile` dùng Authorization Code + PKCE.
- Opaque access token TTL 5 phút; refresh-token family có thời hạn riêng.
- RS gọi introspection qua TLS, cache kết quả dương tối đa 10 giây.
- Người dùng `user-42` có `family-mobile-A` và `family-web-B`.

### 24.2. Admin chọn phạm vi

Người dùng báo mất điện thoại lúc 10:00. Security admin xem danh sách session, xác minh family của thiết bị và ra lệnh thu hồi **`family-mobile-A`** với `reason_code=LOST_DEVICE`.

Management API kiểm admin có quyền trong tenant, commit `revoked_at` của family và áp dụng **policy cascade** lên access token còn sống thuộc family này.

### 24.3. Trạng thái tại AS

Sau commit, AS ngăn mọi refresh dùng token thuộc `family-mobile-A`. Introspection mới với access token còn liên kết và thuộc policy cascade phải trả `active=false`.

Không nên tự động thu hồi `family-web-B` nếu bằng chứng chỉ liên quan thiết bị mất và policy cho phép giữ phiên web.

### 24.4. Tác động tại RS

RS Tasks có thể còn cache `active=true` từ trước lúc revoke. Độ trễ thực tế phụ thuộc TTL và invalidation. Nếu rủi ro cao, AS/RS có thể áp một cơ chế invalidation khẩn đã triển khai trước.

**Không hứa người dùng rằng lệnh admin lập tức xóa được token khỏi điện thoại bị mất**: hệ thống chỉ có thể bảo đảm server-side token bị từ chối theo policy và SLO.

### 24.5. Nếu người dùng có token Billing ở family khác

Không được dựa vào `sub=user-42` rồi suy tất cả token có cùng subject phải revoke, trừ khi scope tác động được chọn là toàn bộ account/tenant. Audience và grant/family binding giúp giới hạn blast radius.

### 24.6. Kiểm tra thành công

- Refresh token family mobile bị từ chối tại token endpoint.
- Access token mobile thuộc cascade bị AS introspection trả inactive.
- Tasks/Billing RS liên quan từ chối token đó trong thời hạn mục tiêu.
- Family web vẫn hoạt động nếu nằm ngoài phạm vi.
- Audit ghi actor, approval, target, commit, propagation và kết quả kiểm chứng.

## 25. Case study: lộ Client credential của integration

### 25.1. Bối cảnh

Client `partner-export-worker` sử dụng `client_credentials` để xin access token cho Reports API. Một Client secret có thể đã lộ trong pipeline log.

**Chỉ revoke một access token hiện tại không đủ**, vì ai có secret vẫn có thể gọi token endpoint để lấy token mới.

### 25.2. Phương án xử lý

1. Xác định Client ID và môi trường/tenant liên quan.
2. Tạm **disable Client** hoặc chặn grant type/tài nguyên theo incident policy.
3. Revoke các access token còn sống được cấp cho Client nếu yêu cầu ngăn truy cập nhanh.
4. Rotate credential/khóa và loại bỏ secret bị lộ khỏi pipeline/log; đánh giá nơi đã dùng.
5. Kiểm access token đã cấp cho Client có đúng audience và scope, không mở quyền thừa.
6. Chỉ cho Client hoạt động lại sau khi xác minh credential mới và mô hình phát token an toàn.
7. Đo RS rejection và audit.

**Client Credentials thường không cần refresh token.** Vì vậy không nên tập trung “revoke refresh token” trong một tình huống mà integration có thể xin access token trực tiếp bằng Client credential.

### 25.3. Tác động tới hệ thống

Disable integration có thể làm các job export thất bại; đây là tác động vận hành có thể chấp nhận trong incident nhưng cần thông báo và khôi phục có kiểm soát. Không khôi phục credential đã compromise chỉ để giảm lỗi 5xx.

## 26. Case study: admin thu hồi toàn bộ phiên của một nhân viên

Khi nhân viên rời tổ chức, HR/security có thể yêu cầu:

```text
target_type = subject_in_tenant
issuer     = auth-main
tenant     = company-A
subject    = employee-42
scope      = all_existing_sessions_and_refresh_families
reason     = OFFBOARDING
```

Điểm cần lưu ý:

- Admin phải xác minh quan hệ giữa nhân sự, subject IDs và tenant, tránh nhầm người trùng tên/email.
- Phải **chặn cấp token mới** bằng việc disable account/thu hồi membership/grant theo policy, không chỉ xóa token cũ.
- Nếu user có Client Credentials riêng hoặc automation token, kiểm owner và phạm vi liên quan.
- Nếu cùng user có quyền ở tenant khác ngoài phạm vi offboarding, không vô hiệu hóa trái phép ngoài mục tiêu.
- Cần xử lý token còn active ở RS cache, session cookie và các hệ thống liên quan khác theo hợp đồng riêng.
- Audit cần liên kết ticket offboarding nhưng không hiển thị thông tin nhân sự nhạy cảm không cần thiết.

Không dùng một câu lệnh “delete tokens where email=…” để thực hiện thu hồi hàng loạt. Email có thể đổi, không duy nhất trên mọi issuer và không chứng minh token thuộc đúng principal.

## 27. Ma trận kiểm thử thu hồi bởi admin

Bộ kiểm thử phải đo **quyền admin, trạng thái AS và hành vi RS**, không chỉ HTTP success từ management API.

| Kịch bản | Điều kiện | Kỳ vọng |
|---|---|---|
| Admin hợp lệ thu hồi một access token | Actor được phép trên target. | Commit revoked; introspection mới inactive theo policy. |
| Actor chưa xác thực | Không có admin credential. | Không có tác động, `401` quản trị. |
| Actor thiếu quyền | Admin helpdesk thử revoke global tenant. | Không có tác động, `403`/`404` theo policy. |
| Cross-tenant IDOR | Admin tenant A gửi family của B. | Từ chối; không lộ metadata tenant B. |
| Target ID không tồn tại | Management request trỏ ID lạ. | Idempotent/không tiết lộ existence theo contract, không ảnh hưởng target khác. |
| Token đã revoked | Admin gửi lại cùng lệnh. | Không hồi sinh token; response idempotent theo contract. |
| Idempotency key trùng | Cùng actor, target, payload. | Không commit/audit trùng ảnh hưởng. |
| Idempotency key reuse với payload mới | Cùng key, target khác. | Từ chối conflict. |
| Thu hồi một family | Có family mobile và web riêng. | Mobile bị chặn; web không ảnh hưởng nếu ngoài scope. |
| Chỉ revoke access token | Refresh token vẫn active theo policy. | Có thể xin access token mới; test cảnh báo nếu incident cần chặn refresh. |
| Revoke refresh và cascade access | Grant/family policy cascade được bật. | Access token liên quan inactive theo SLO. |
| Disable Client Credentials Client | Client secret đúng nhưng Client disabled. | Không cấp token mới; token cũ xử lý theo cascade policy. |
| Preview mass revoke | Ước lượng 1.000 session. | Hiển thị phạm vi chính xác theo snapshot, không thay đổi state. |
| Mass revoke thiếu approval | Policy yêu cầu two-person control. | Không thực thi. |
| Approval hết hạn/đã bị rút | Job đến lúc thực thi. | Recheck và từ chối. |
| Job xử lý một phần | Một partition DB không cập nhật. | Báo partial/degraded, không tuyên bố thành công toàn bộ. |
| Revoke vs refresh race | Refresh đọc state cũ trước commit revoke. | Không cấp successor hợp lệ vượt boundary. |
| Read vs invalidation race | Stale read cố ghi active sau revoke. | Version/tombstone/CAS ngăn hồi sinh. |
| AS L1 cache còn entry | Node khác chưa nhận invalidation. | Không accept ngoài SLO. |
| RS introspection cache còn active | Admin commit revoked. | Độ trễ chặn tại API được đo và giới hạn theo policy. |
| Opaque token active=false | Introspection HTTP 200. | RS `401 invalid_token`, không suy nguyên nhân chi tiết. |
| AS introspection timeout | Không có cache hợp lệ. | RS fail closed, lỗi dịch vụ phù hợp. |
| RS credential sai | AS introspection HTTP 401. | RS không kết luận token revoked; fail closed. |
| JWT offline | Admin revoke token khi JWT chưa hết `exp`. | Chặn sớm chỉ khi có online status/epoch/blocklist phù hợp. |
| Multi-issuer | Target thuộc issuer A. | Issuer B không bị tác động ngoài policy. |
| Backup restore | Khôi phục snapshot trước revoke. | Revocation history/epoch ngăn token sống lại. |
| Phát token mới trong mass revoke | Đồng thời có login mới. | Snapshot/epoch policy chặn đúng nhóm token trước boundary. |
| Admin credential bị compromise | Attacker có session admin. | Step-up, rate limit, approval, audit giảm blast radius. |
| Audit confidentiality | Xem log vận hành. | Không lộ raw access/refresh token hoặc Client secret. |
| End-to-end SLO | Đo AS commit → RS reject nhiều region. | Đạt mục tiêu hoặc báo degraded minh bạch. |

### 27.1. Cần test trên mọi đường đọc

Test một AS node sau revoke là chưa đủ. Cần gửi introspection tới các node/load-balancer route, kiểm cache AS/RS, nhiều tenant và multi-region. Nếu có gateway xác minh token rồi truyền context cho backend, kiểm cả gateway và service không chấp nhận verified header do Client giả mạo.

### 27.2. Test trạng thái không thể xác minh

Trong khi admin đang thu hồi, mô phỏng AS 5xx/timeout, cache Redis lỗi, database failover và event loss. Hệ thống phải **fail closed** khi không có bằng chứng còn hiệu lực, không tự coi token active do operation đang chạy.

## 28. Các lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| “Admin bấm Revoke là xong.” | RS vẫn có thể chấp nhận cache cũ. | Phân biệt committed/propagating/effective và đo SLO. |
| Chỉ revoke một access token khi refresh token bị lộ. | Attacker xin access token mới. | Thu hồi family/grant và thay đổi quyền liên quan theo risk scope. |
| Chỉ revoke refresh token nhưng tuyên bố mọi access token đã mất hiệu lực. | Access token cũ có thể còn sống. | Làm rõ cascade và kiểm RS thực tế. |
| Chỉ kiểm admin có role mà không kiểm tenant target. | IDOR/BOLA, revoke xuyên tenant. | Object-level authorization và issuer/tenant binding. |
| Admin API yêu cầu dán raw refresh token. | Credential xuất hiện trong UI/ticket/log. | Dùng target ID nội bộ và lookup được phân quyền. |
| Dùng `/oauth2/revoke` như API admin “revoke bất kỳ token”. | Mở rộng quyền quá mức cho OAuth Client. | Management API riêng, RBAC/ABAC, approval và audit. |
| Chỉ `DEL` Redis khi revoke. | Stale read ghi active lại. | Version/tombstone/CAS và durable invalidation. |
| Cache `token → allowed=true`. | Bỏ qua audience/scope/resource policy. | Cache metadata tin cậy; kiểm quyền mỗi request. |
| Thu hồi hàng loạt không preview/approval. | Đăng xuất hàng loạt, gián đoạn dịch vụ. | Preview, blast-radius check, dual approval. |
| Không ngăn issuance mới. | Client bị compromise tiếp tục xin token. | Disable Client/grant hoặc thay policy cùng revocation. |
| JWT offline được cho là “đã revoke” ngay. | Token ký hợp lệ vẫn được RS chấp nhận tới `exp`. | Status check/blocklist/epoch/TTL ngắn theo SLO. |
| Log raw token trong audit. | Lộ bearer credential. | Token ID/digest, log redaction và phân quyền. |
| Restore DB snapshot cũ. | Token từng revoked sống lại. | Revocation log/epoch/recovery verification. |
| AS lỗi thì RS fail open. | Request có thể đi qua khi không xác minh được. | Fail closed, cache chỉ khi còn hợp lệ theo policy. |

## 29. Câu hỏi tự kiểm tra

**1.** Admin thu hồi access token, nhưng refresh token của cùng grant vẫn hợp lệ. Rủi ro là gì?  
**Trả lời:** Client hoặc attacker có thể xin access token mới. Nếu mục tiêu là chấm dứt phiên/quyền, cần đánh giá thu hồi refresh family/grant và chặn issuance liên quan.

**2.** Admin có role `tenant-admin` của tenant A gửi lệnh revoke family thuộc tenant B. Chỉ kiểm role có đủ không?  
**Trả lời:** Không. Management API phải kiểm actor được ủy quyền trên **target cụ thể** và issuer/tenant tương ứng, chống IDOR/BOLA.

**3.** RFC 7009 có định nghĩa API thu hồi toàn bộ token của user theo `subject_id` cho mọi admin không?  
**Trả lời:** Không. RFC 7009 quy định token revocation endpoint cho Client theo quyền được phép; admin management API là hợp đồng riêng do AS/sản phẩm thiết kế.

**4.** AS đã commit revoked trong database, nhưng RS vẫn cache `active=true`. Có thể nói thu hồi có hiệu lực ở mọi API chưa?  
**Trả lời:** Chưa. Phải xét TTL/invalidation và đo khi các RS thực sự từ chối theo tiêu chí/SLO.

**5.** AS introspection trả HTTP 200 với `{"active":false}`. Có thể kết luận chắc do admin revoke không?  
**Trả lời:** Không. Response này không nêu nguyên nhân; có thể do expiration, unknown token, revocation hoặc policy hạn chế tiết lộ.

**6.** Admin revoke trong lúc một refresh request đã đọc family active. Làm thế nào tránh phát RT mới sau revoke?  
**Trả lời:** Dùng atomic state transition/transaction/CAS hoặc consistency tương đương, kiểm revocation/version tại commit và ngăn state cũ ghi đè.

**7.** JWT access token đã ký, `exp` còn 30 phút; AS admin revoke grant. RS chỉ xác minh chữ ký offline thì có chặn JWT ngay không?  
**Trả lời:** Không tự động. Cần status check, blocklist/epoch hoặc cơ chế khác; nếu không JWT có thể còn được chấp nhận tới expiration.

**8.** Admin management API trả HTTP 202. Kết luận đã chặn toàn bộ RS chưa?  
**Trả lời:** Không. `202` có thể chỉ xác nhận request được nhận; cần trạng thái committed và kiểm propagation/effective theo contract.

**9.** Khi revoke toàn bộ user, hệ thống tiếp tục cho user đăng nhập và phát token mới trong lúc job đang chạy. Chỉ duyệt snapshot các token cũ có đủ không?  
**Trả lời:** Không nếu mục tiêu là chặn toàn bộ khả năng truy cập. Cần epoch/snapshot boundary và có thể disable grant/account/issuance cho tới khi policy cho phép cấp mới.

**10.** Vì sao không nên log raw refresh token trong ticket thu hồi?  
**Trả lời:** Refresh token là credential có thể bị dùng lại để xin access token; log/ticket mở rộng bề mặt rò rỉ. Nên dùng định danh nội bộ, digest và audit được phân quyền.

**11.** AS introspection outage khi RS không có cache hợp lệ. RS nên xử lý thế nào?  
**Trả lời:** Fail closed và báo lỗi dịch vụ phù hợp; không kết luận token hợp lệ hoặc bị admin revoke khi chưa xác minh.

**12.** Sau restore backup, token đã revoke trở lại active. Cần biện pháp gì?  
**Trả lời:** Phục hồi revocation log/tombstone/epoch và trạng thái phiên/refresh consumed, hoặc từ chối những token không chứng minh được trạng thái hợp lệ.

## 30. Tài liệu tham khảo và ranh giới tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò AS/RS/Client, access token, refresh token, grant, scope và Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint dành cho Client, `token_type_hint`, cách phản hồi và quan hệ access/refresh token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection authorization, metadata scope/audience/expiration và ranh giới tiết lộ.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope` và phản hồi của Resource Server.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): giảm rủi ro token bị lộ, refresh token rotation/sender constraint và thực hành bảo mật OAuth.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token và kiểm xác minh chữ ký/claims tại Resource Server.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): hạn chế access token theo resource/audience.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation và phát token cho downstream; không dùng token sai audience khi lệnh revoke đang có hiệu lực.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication và token sender binding bằng mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens; chặn reuse của chuỗi token bị lộ khi không có khóa tương ứng.

**Ghi nhớ:** **Thu hồi bởi admin** là một hành động quản trị đặc quyền nhằm chấm dứt hiệu lực của token/refresh family/grant/session/Client **đúng phạm vi**. Hệ thống phải xác thực và ủy quyền admin trên target, ghi trạng thái có thẩm quyền, chống race với refresh/issuance, audit an toàn và theo dõi cache/replication tới khi đạt mức hiệu lực có thể kiểm chứng. Với **opaque access token**, RS thường biết trạng thái mới qua **introspection** nhưng vẫn có cửa sổ cache; với **JWT offline**, cần cơ chế kiểm trạng thái bổ sung để revoke sớm. Không có bằng chứng xác minh còn đáng tin thì **fail closed**; sau khi token đã được chấp nhận, RS vẫn kiểm **audience, scope, thời hạn và quyền nghiệp vụ** ở từng request.
