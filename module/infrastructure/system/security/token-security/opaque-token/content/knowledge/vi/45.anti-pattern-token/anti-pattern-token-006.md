# Anti-pattern: Không giới hạn scope cho opaque access token

Một lỗi thiết kế OAuth 2.0 nguy hiểm là cấp access token với **scope quá rộng, không có allowlist hoặc gần như không giới hạn**. Ví dụ, mọi client đều có thể xin `*`, `admin`, `orders.write`, `billing.refund` và `users.read`; Authorization Server (AS) cấp tất cả chỉ vì client gửi yêu cầu; Resource Server (RS) chỉ cần thấy token `active:true` là cho phép mọi route. Khi token bị lộ, bị replay hoặc client bị xâm nhập, kẻ tấn công có thể thực hiện nhiều hành động vượt xa nhu cầu ban đầu.

Với opaque access token, AS giữ trạng thái token và RS thường xác minh bằng **RFC 7662 Token Introspection**. Token opaque giúp RS hỏi AS về trạng thái và metadata hiện tại, nhưng **không tự động làm scope hẹp**. Nếu AS cấp quyền rộng, introspection trả `active:true` cùng scope rộng, cache giữ metadata đó và RS ánh xạ mọi scope thành authority, hệ thống vẫn overprivileged. Cần thiết kế quyền từ khâu cấp token, ràng buộc đúng resource/audience, kiểm tra scope tại RS và tiếp tục kiểm tra tenant/object trong domain.

Bài thuộc chương **Anti-pattern token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, cách RS xác minh bằng introspection và quản lý scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi. Chủ đề trực tiếp là **“Không giới hạn scope”**. Bài tập trung vào cách nhận diện và loại bỏ quyền quá rộng trong token opaque, từ AS issuance policy tới Spring Security authorization và vận hành production. Không có SPECIAL_NOTE bổ sung.

> **Nguyên tắc:** Một token chỉ nên mang tập quyền nhỏ nhất cần cho **client, actor, grant, resource và thao tác cụ thể** trong thời gian cần thiết. `active:true` chỉ xác nhận trạng thái token theo AS; nó không có nghĩa token được phép gọi mọi endpoint.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện anti-pattern `scope=*`, `scope=admin`, `all`, wildcard hoặc cấp mọi scope cho mọi client.
2. Giải thích vì sao token opaque vẫn có thể overprivileged dù AS introspection hoạt động đúng.
3. Phân biệt **scope**, **audience/resource**, **role**, **tenant**, **object ownership** và **sender binding**.
4. Thiết kế allowlist scope theo client/grant/resource/actor và chính sách least privilege.
5. Hiểu vai trò của requested scope, granted scope và scope thực tế AS trả về.
6. Ánh xạ scope thành Spring Security authorities mà không tự mở rộng quyền.
7. Kết hợp scope authorization với method, tenant và object-level authorization.
8. Kiểm thử việc cấp quyền, introspection, cache, revoke, token exchange và failure handling.
9. Phát hiện scope drift qua metrics/audit logs và xử lý incident khi token quá rộng đã được cấp.

## 2. Anti-pattern là gì?

**Không giới hạn scope** là tình trạng một hoặc nhiều lớp không giới hạn được tập quyền mà access token có thể đại diện. Nó thường xuất hiện dưới các dạng:

- AS chấp nhận mọi scope client yêu cầu mà không kiểm tra registration, grant, user consent hoặc resource.
- Client được phép xin wildcard như `*`, `admin`, `all` hoặc chuỗi quyền có ý nghĩa “mọi thao tác”.
- Một scope tổng quát như `api.access` hoặc `service.full_access` bao trùm hàng chục thao tác nhạy cảm.
- Một client chỉ cần đọc dữ liệu nhưng được cấp cả write, delete, approve, refund và user administration.
- Token dành cho một API lại được chấp nhận tại nhiều API vì không kiểm audience/resource.
- RS kiểm `active:true` nhưng bỏ qua scope hoặc ánh xạ mọi token thành role quản trị.
- RS dùng scope của token như bằng chứng đủ để truy cập mọi object trong tenant.
- Scope được thêm dần theo thời gian, nhưng không có owner, expiry, review hoặc quy trình thu hồi.

### Ví dụ nguy hiểm

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credential>

grant_type=client_credentials&
scope=*
```

Nếu AS cấp token với quyền `*` mà không có policy giới hạn, một client service có thể nhận quyền vượt xa nhiệm vụ. Cùng vấn đề xảy ra khi AS tự động cấp `admin` hoặc `api.full_access` cho tất cả client.

**Lưu ý:** OAuth 2.0 không định nghĩa ý nghĩa chuẩn của các tên scope như `read`, `write`, `admin` hoặc `*`. Chúng là giá trị do hệ thống định nghĩa. Vì vậy, việc một chuỗi scope có dấu `*` không tự nó chứng minh wildcard semantics; anti-pattern nằm ở **policy thực tế cho phép quyền vô hạn hoặc quyền bao trùm**. Nên cấm các giá trị wildcard/broad scope theo registry và contract của tổ chức.

## 3. Vì sao scope không giới hạn nguy hiểm?

### 3.1. Blast radius tăng khi token bị lộ

Bearer access token có thể được sử dụng bởi bên sở hữu token. Nếu token có `orders.read` nhưng bị lộ, phạm vi thiệt hại có thể chỉ là dữ liệu Orders mà client được phép đọc. Nếu token có `*`, `admin` hoặc quyền trên nhiều resource, attacker có thể đọc, sửa, xóa hoặc phê duyệt nhiều loại dữ liệu.

### 3.2. Confused deputy giữa client và resource

Một client có thể được tin cậy để gọi Orders nhưng không được phép gọi Billing. Nếu AS phát token quá rộng hoặc RS không kiểm audience/resource, service có thể vô tình dùng quyền của mình để thực hiện hành động tại resource khác. Đây là dạng **confused deputy**: component có quyền lớn bị dụ thực hiện thao tác ngoài mục đích ban đầu.

### 3.3. Lỗi ở một service có thể lan sang service khác

Một token dùng chung cho gateway, Orders, Billing và Inventory làm ranh giới giữa các resource mờ đi. Khi một service bị compromise, attacker có thể tái sử dụng cùng credential ở các API khác nếu các API đó chấp nhận scope/audience quá rộng.

### 3.4. Khó thu hồi và khó điều tra

Scope rộng thường được dùng trong nhiều luồng. Khi cần thu hẹp quyền, operator phải xác định client nào phụ thuộc vào quyền đó, token nào đã được cấp, service nào cache introspection metadata và hành động nào đã xảy ra. Một thay đổi nhỏ có thể ảnh hưởng lớn, khiến đội vận hành ngại thu hồi quyền.

### 3.5. Authorization trở nên khó hiểu

Một authority `SCOPE_admin` có thể được kiểm ở nhiều controller/service mà không rõ endpoint nào thực sự cần quyền gì. Policy khó review, test matrix phình to và các ngoại lệ dần trở thành quyền mặc định.

## 4. Cơ chế scope trong OAuth 2.0

RFC 6749 `3.3` định nghĩa tham số `scope` để chỉ phạm vi access được yêu cầu. Scope được biểu diễn bằng một hoặc nhiều giá trị phân tách bởi dấu cách; ý nghĩa từng giá trị do AS và resource ecosystem định nghĩa. Scope values phân biệt chữ hoa/chữ thường.

Một request có thể gửi:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.write
```

AS có thể cấp toàn bộ hoặc một tập con theo policy. Nếu scope được cấp khác với scope client yêu cầu, response token cần thể hiện scope thực tế theo quy định OAuth 2.0. Client phải sử dụng **granted scope**, không giả định rằng request scope đã được chấp thuận toàn bộ.

### Requested scope và granted scope

| Khái niệm | Ý nghĩa | Ai quyết định? |
| --- | --- | --- |
| Requested scope | Client yêu cầu những quyền nào | Client đề xuất |
| Allowed scope | Client/grant/resource được phép xin những quyền nào | AS policy |
| Granted scope | AS thực sự cấp quyền nào cho token | AS quyết định |
| Effective permission | Quyền request được phép sau khi kiểm scope + resource + domain policy | RS/domain |

**Không được coi requested scope là granted scope.** Client gửi `scope=orders.read orders.write` không có nghĩa AS phải cấp cả hai. Tương tự, RS không được lấy query parameter/header `scope` do client gửi để tạo authority.

### Scope không có hierarchy mặc định

Đừng mặc định `orders.write` bao hàm `orders.read`, hoặc `admin` bao hàm mọi scope, trừ khi hệ thống có quy tắc rõ ràng và được review. Scope là chuỗi định danh quyền theo contract; hierarchy/implication phải được thiết kế, kiểm thử và audit.

## 5. Scope khác audience, role và object authorization

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Scope** | Token được phép thực hiện loại thao tác nào? | `orders.read`, `orders.refund` |
| **Audience/resource** | Token được phát hành cho API/resource nào? | `orders-api` |
| **Issuer** | AS nào đã phát hành token? | `https://auth.example.test` |
| **Client identity** | Ứng dụng nào xin token? | `orders-batch-worker` |
| **Subject/actor** | Token đại diện ai/thành phần nào? | user hoặc service principal |
| **Role** | Chủ thể có vai trò nghiệp vụ nào? | `ORDER_MANAGER` |
| **Tenant** | Chủ thể đang hoạt động trong tổ chức nào? | `tenant-42` |
| **Object policy** | Chủ thể có quyền trên object cụ thể không? | order 123 thuộc tenant 42 |
| **Sender binding** | Token có bị ràng buộc với key/certificate nào? | DPoP hoặc mTLS |

Một token có `orders.read` và `aud=orders-api` vẫn không tự cho phép đọc mọi order. RS còn phải kiểm subject/actor, tenant, owner và policy của object.

**Scope không thay thế audience.** `orders.read` tại Billing không tự trở thành quyền hợp lệ. **Audience không thay thế scope.** Token gửi đúng Orders API nhưng thiếu `orders.refund` vẫn không được refund.

## 6. Nguyên tắc least privilege cho access token

Một token nên được giới hạn theo ít nhất năm chiều:

1. **Client:** chỉ cấp quyền mà client registration cho phép.
2. **Grant/actor:** phân biệt client credentials với delegated user grant; không tự nâng quyền service thành quyền user.
3. **Resource/audience:** chỉ nhắm tới API cần gọi.
4. **Operation/scope:** chỉ cấp thao tác cần thiết.
5. **Lifetime:** thời hạn phù hợp với nhiệm vụ và revocation SLO.

Với hệ thống đa tenant hoặc object nhạy cảm, thêm **tenant/object policy** ở RS. Với sender-constrained token, thêm binding proof theo request.

### Công thức policy tham khảo

Một mô hình khái niệm hữu ích:

```text
granted_scopes =
    requested_scopes
    ∩ client_allowed_scopes
    ∩ grant_or_consent_scopes
    ∩ resource_allowed_scopes
    ∩ current_security_policy
```

Đây là **mô hình thiết kế**, không phải biểu thức bắt buộc trong RFC. AS có thể áp dụng thêm điều kiện theo risk, authentication strength, tenant, device, time, transaction amount hoặc policy engine. Nếu tập giao rỗng, AS từ chối hoặc cấp token không có quyền truy cập protected operation theo contract; không tự thêm quyền mặc định rộng.

## 7. Ví dụ scope registry rõ ràng

Một registry tốt mô tả scope theo resource, hành động, owner, sensitivity và client eligibility:

| Scope | Ý nghĩa | Sensitivity | Ví dụ client phù hợp |
| --- | --- | --- | --- |
| `orders.read` | Đọc order được phép | Medium | Order dashboard |
| `orders.create` | Tạo order | Medium | Checkout service |
| `orders.update` | Sửa trường cho phép | Medium | Order operations |
| `orders.cancel` | Hủy order | High | Customer support workflow |
| `orders.refund` | Tạo refund | Critical | Refund service được duyệt |
| `billing.invoice.read` | Đọc invoice | High | Billing portal |
| `billing.payment.capture` | Capture payment | Critical | Payment processor |
| `inventory.stock.read` | Đọc stock | Low/Medium | Catalog service |
| `inventory.stock.adjust` | Điều chỉnh stock | High | Warehouse system |

### Registry cần có metadata

- Tên canonical, case-sensitive.
- Mô tả hành động cụ thể và resource owner.
- Client types/grants được phép xin.
- Audience/resource tương ứng.
- Sensitivity/risk tier.
- Có cần user consent/step-up authentication không.
- Có cần transaction limits hoặc approval không.
- Ngày tạo, owner, version, deprecation date.
- Các service/route dùng scope và test references.

**Không dùng tên `admin`, `all`, `full_access`, `api.access` làm scope tổng quát** nếu chúng mở ra nhiều hành động không liên quan. Nếu một thao tác thực sự là quyền quản trị, đặt tên theo resource và hành động, ví dụ `orders.policy.manage`, và giới hạn client/actor/approval.

## 8. Wildcard và broad scopes

Wildcard/broad scopes nguy hiểm vì chúng làm scope contract khó dự đoán:

| Giá trị | Vấn đề |
| --- | --- |
| `*` | Có thể đại diện mọi quyền nếu AS/RS tự định nghĩa như vậy |
| `orders.*` | Có thể bao gồm cả thao tác nhạy cảm được thêm trong tương lai |
| `admin` | Mơ hồ: admin của resource nào, làm được gì? |
| `all` | Không xác định resource/action boundary |
| `api.full_access` | Dễ mở rộng ngoài nhu cầu client ban đầu |
| `read` | Quá chung nếu dùng chung nhiều resource |
| `user` | Không rõ là đọc profile, sửa email, reset credential hay quản trị user |

**Rủi ro đặc biệt của wildcard theo thời gian:** Hôm nay `orders.*` có thể bao gồm `read/create/update`; sáu tháng sau team thêm `orders.refund` và wildcard vô tình cấp thêm quyền refund cho tất cả client đã được cấp token. Một token cũ hoặc cache metadata cũ có thể mang phạm vi rộng hơn dự kiến khi policy được diễn giải động.

**Khuyến nghị:** Không cấp wildcard cho access token của application/API thông thường. Nếu có nhu cầu vận hành đặc biệt, tạo scope riêng theo thao tác quản trị, client riêng, audience riêng, approval, audit và lifetime ngắn; tránh wildcard động.

## 9. Giới hạn scope ở Authorization Server

**AS là nơi đầu tiên phải ngăn overprivilege.** RS có thể từ chối scope quá rộng, nhưng nếu AS cấp token sai cho nhiều client, mọi resource server phải tự chống lại một policy issuance bị lỗi.

AS nên xác định:

1. Client đã đăng ký được phép dùng grant type nào.
2. Với từng grant, client được yêu cầu những scope nào.
3. Scope nào cần user consent, administrator approval hoặc step-up authentication.
4. Scope được phép cho resource/audience nào.
5. Scope nào bị cấm cho client credentials hoặc delegated user flow.
6. Scope nào bị deprecated/revoked và thời điểm ngừng cấp.
7. Tập quyền thực tế sau khi áp dụng policy, không chỉ tập client yêu cầu.

### Quy tắc issuance

| Điều kiện | Hành vi AS |
| --- | --- |
| Client yêu cầu scope nằm trong allowlist và grant hợp lệ | Có thể cấp theo policy |
| Client yêu cầu một phần scope không được phép | Từ chối phần đó hoặc toàn request theo contract; response phải thể hiện granted scope |
| Client yêu cầu wildcard/broad scope bị cấm | Reject; audit policy violation |
| Scope không tồn tại trong registry | Reject; không tự tạo scope |
| Scope không phù hợp resource/audience | Reject hoặc không cấp quyền đó |
| Scope cần consent nhưng chưa có consent | Không cấp scope đó |
| Scope cần step-up nhưng auth context không đạt | Yêu cầu xác thực mạnh hơn hoặc từ chối |
| Client credentials xin user-only permission | Reject; không giả lập user |
| Scope đã retired | Không cấp mới; xử lý token cũ theo migration/revocation plan |

**Không được “fix” bằng cách bỏ qua scope không nhận diện rồi cấp phần còn lại quá rộng.** Policy phải deterministic và có audit trail.

## 10. Client credentials: quyền service không phải quyền quản trị mặc định

Với `client_credentials`, token đại diện cho **client/service principal**. Nó không đại diện một user đã consent và không nên tự nhận quyền user-level chỉ vì client là backend.

| Client | Nhu cầu | Scope phù hợp |
| --- | --- | --- |
| `orders-report-worker` | Đọc report order | `orders.read` hoặc scope report riêng |
| `orders-reconciliation` | Đối soát trạng thái | `orders.reconcile.read` |
| `refund-executor` | Thực thi refund đã được duyệt | `orders.refund.execute` giới hạn theo workflow |
| `billing-notifier` | Đọc trạng thái invoice | `billing.invoice.read` |

Một client không nên nhận `orders.*`, `billing.*`, `users.*` chỉ vì các service cùng nằm trong một backend cluster.

### Client credentials có thể cần quyền mạnh, nhưng phải giới hạn

Một service thật sự cần `billing.payment.capture` có thể được cấp quyền đó nếu:

- Client registration dành riêng cho service đó.
- Scope nằm trong allowlist được owner của Billing phê duyệt.
- Audience là Billing/payment resource.
- Secret/key/certificate có rotation và access controls.
- Transaction-level limit/approval vẫn được kiểm ở Billing.
- Token lifetime ngắn và audit ghi rõ actor/client.
- Quyền được review định kỳ và có quy trình revoke.

**Không cấp `admin` chỉ để tránh thêm một scope vào registry.** Quyền cụ thể giúp review và revoke một client mà không ảnh hưởng mọi service khác.

## 11. Delegated user grant: không cấp nhiều hơn quyền user và consent

Trong authorization code flow, client có thể yêu cầu scope cho user. AS cần xem xét:

- Client có được đăng ký xin scope đó không?
- User có quyền hoặc consent cho scope đó không?
- Authentication context có đạt yêu cầu sensitivity không?
- Resource/audience có đúng ứng dụng đích không?
- Có policy hạn chế theo tenant, relationship hoặc transaction không?

Một mô hình policy thường dùng:

```text
effective_grant =
    client_registration
    ∩ user_or_admin_consent
    ∩ subject_entitlements
    ∩ resource_policy
    ∩ authentication_context
```

Đây là cách mô tả logic, không phải phép tính OAuth bắt buộc. Với hành động nhạy cảm, consent không nhất thiết thay thế step-up hoặc transaction approval. User có thể đồng ý đọc invoice nhưng không có quyền thay đổi tài khoản ngân hàng nhận tiền.

**Không biến scope thành “mọi quyền user từng có”.** Client chỉ nên xin quyền cần cho use case hiện tại; AS có thể cấp subset và phải thể hiện kết quả.

## 12. Client không được tự nâng quyền bằng request parameters

Các dữ liệu sau đều do client gửi và **không tự chứng minh quyền**:

- `scope`
- `resource`
- `audience` nếu hệ thống dùng custom parameter
- `tenant_id`
- `role`
- `is_admin`
- `X-User-Id`, `X-Tenant-Id`, `X-Scopes`

AS phải xác minh client registration, subject, grant, tenant relationship, resource indicator và policy trước khi phát token. RS lấy expected audience từ **trusted server configuration**, không từ header/query của request.

### Request scope injection

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.refund%20users.admin
```

Client có thể gửi bất cứ chuỗi nào. AS phải quyết định phần nào được cấp. Không được dùng đoạn code kiểu:

```java
// ANTI-PATTERN: biến input client thành authority của token.
Set<String> granted = new HashSet<>(request.getParameterValues("scope"));
return issueToken(granted);
```

Đoạn code trên bỏ qua client allowlist, grant policy, resource binding và approval.

## 13. Resource Indicators và audience binding

RFC 8707 định nghĩa Resource Indicators để client chỉ định resource mà access token dự định sử dụng. Resource indicator giúp AS xác định **token target**, nhưng không có nghĩa client được quyền chọn resource tùy ý.

Ví dụ request minh họa:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
resource=https%3A%2F%2Fapi.example.test%2Forders&
scope=orders.read
```

AS cần xác minh:

- Client có được xin token cho Orders resource không?
- Scope `orders.read` có được phép trên Orders không?
- Có policy cấm client đó truy cập Billing/Inventory không?
- Token introspection trả audience/resource metadata theo contract nào?
- RS có so audience với expected resource ID của chính nó không?

**Không dùng scope làm thay audience.** `orders.read` không đủ để chứng minh token chỉ dành cho Orders. **Không dùng audience làm thay scope.** `aud=orders-api` không tự cho phép mọi thao tác trong Orders.

## 14. Token Exchange: cấp quyền downstream theo delegation cụ thể

Nếu Orders nhận token dành cho Orders nhưng cần gọi Billing, không forward token sai audience. Dùng **RFC 8693 Token Exchange** khi AS hỗ trợ và policy cho phép:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <orders-service-credential>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=T_ORDERS&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fapi.example.test%2Fbilling&
scope=billing.invoice.read
```

AS phải kiểm tra subject token, actor/client, quyền exchange, target resource và scope được phép. Token mới chỉ nên chứa quyền cần cho Billing. Billing vẫn xác minh token và kiểm domain authorization.

**Không fallback sang original token** nếu exchange bị deny hoặc AS unavailable. Không giả định revoke original tự động revoke mọi derived token; lifecycle cần được AS policy định nghĩa và kiểm thử.

## 15. Scope không phải transaction approval

Một scope như `orders.refund` có thể cho phép client khởi tạo refund flow, nhưng không nhất thiết cho phép refund bất kỳ số tiền nào, bất kỳ order nào, bất kỳ lúc nào.

Với thao tác rủi ro cao, kết hợp:

- Scope cho loại thao tác.
- Audience cho resource.
- Subject/client/actor policy.
- Object ownership/tenant.
- Transaction amount/currency/limit.
- Dual approval hoặc workflow state.
- Step-up authentication hoặc proof-of-possession.
- Audit event và idempotency.

**Scope rộng không thể thay thế business policy.** Một token có `billing.payment.capture` không nên được hiểu là phê duyệt vô hạn mọi khoản thanh toán.

## 16. Opaque token không tự giải quyết overprivilege

Opaque token có một lợi thế: RS có thể hỏi AS về trạng thái token qua introspection thay vì phải tự giải mã access token. AS có thể thu hồi token, trả `active:false`, và quản lý metadata tập trung. Nhưng:

- Nếu AS cấp `scope=*`, introspection sẽ xác nhận token active cùng quyền quá rộng.
- Nếu RS chỉ kiểm `active:true`, nó bỏ qua giới hạn operation.
- Nếu RS cache principal quá lâu, scope đã bị thu hẹp/revoke có thể còn được sử dụng trong cache window.
- Nếu shared cache không tách issuer/caller/resource, metadata của token có thể bị dùng sai RS.
- Nếu AS trả metadata khác theo caller, cache projection phải gắn đúng caller context.

**Opaque là định dạng/kiểu token; least privilege là chính sách cấp quyền.** Hai khái niệm độc lập.

### So sánh opaque và JWT trong bối cảnh scope

| Câu hỏi | Opaque access token | JWT access token |
| --- | --- | --- |
| Scope ở đâu? | AS giữ metadata; RS lấy qua introspection | Thường nằm trong claims được ký |
| Ai xác minh? | AS introspection + RS policy | RS signature/claims validation + policy |
| Thu hồi sớm | Có thể kiểm trạng thái hiện tại qua AS; cache ảnh hưởng freshness | Thường cần denylist/version/introspection hoặc lifetime ngắn |
| Scope quá rộng có nguy hiểm? | Có | Có |
| Token format có đảm bảo least privilege? | Không | Không |
| RS phải kiểm audience/scope? | Có | Có |

## 17. Introspection: `active:true` không phải quyền truy cập toàn API

RFC 7662 mô tả response introspection có trường `active` và các metadata tùy chọn như `scope`, `client_id`, `username`, `sub`, `aud`, `iss`, `exp`, `iat`, `nbf`, `cnf` tùy AS/profile. Response thực tế phụ thuộc AS contract và caller authorization.

Ví dụ response minh họa:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-report-worker",
  "sub": "service:orders-report-worker",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1790000000
}
```

RS phải kiểm:

1. AS endpoint và issuer là trusted.
2. `active` đúng Boolean và bằng `true`.
3. Audience/resource bao gồm đúng RS theo contract.
4. Expiration/validity window còn hợp lệ.
5. Scope chứa đúng authority cho operation hiện tại.
6. Client/subject/actor/tenant policy phù hợp.
7. Sender binding/proof nếu token bị ràng buộc.
8. Object-level authorization ở domain.

**Không được viết logic `if (active) permitAll()`**. Introspection là bước token authentication, không thay thế authorization.

## 18. Không cấp scope không xác định hoặc tự sinh authority

Một registry nên có danh sách scope canonical. Nếu AS trả scope không nhận diện:

- Không tự biến chuỗi lạ thành role/authority.
- Không dùng prefix `admin` hoặc wildcard mapping để mở quyền.
- Ghi metric/audit reason enum như `unknown_scope`.
- Từ chối token hoặc bỏ qua quyền lạ theo contract đã định nghĩa; không để quyền lạ được dùng.
- Điều tra drift giữa AS registry và RS deployment.

**Policy nên fail closed đối với quyền không nhận diện.** Nếu một RS nhận scope mới trước khi được cập nhật, scope mới không được tự cấp quyền chỉ vì nó có trong introspection response.

## 19. Scope design: nhỏ, cụ thể, ổn định và có owner

Một scope tốt mô tả **một nhóm thao tác có cùng ranh giới bảo mật**. Tránh tạo một scope cho mỗi field nhỏ tới mức không thể quản lý, nhưng cũng không gom các thao tác có mức rủi ro rất khác nhau vào một quyền tổng quát.

### Cách đặt tên

Mẫu tham khảo:

```text
<resource>.<domain-or-object>.<action>

orders.read
orders.create
orders.cancel
orders.refund.request
orders.refund.approve
billing.invoice.read
billing.payment.capture
inventory.stock.adjust
users.profile.read
users.credential.reset
```

Đây là convention nội bộ, không phải grammar bắt buộc của OAuth. Chọn naming scheme nhất quán và case-sensitive; đừng để hai resource hiểu cùng một tên scope theo hai nghĩa khác nhau.

### Chia scope theo rủi ro

| Risk tier | Đặc điểm | Kiểm soát gợi ý |
| --- | --- | --- |
| Low | Đọc dữ liệu ít nhạy cảm | Read scope hẹp, audience đúng |
| Medium | Tạo/sửa dữ liệu thông thường | Scope riêng, tenant/object checks |
| High | Hủy, thay đổi quyền, dữ liệu nhạy cảm | Scope riêng, audit, consent/step-up tùy luồng |
| Critical | Refund, capture payment, reset credential, policy administration | Client allowlist chặt, audience riêng, approval, transaction limits, audit và lifetime ngắn |

**Không để scope của tier thấp ngầm bao hàm tier cao.** `orders.read` không tự cấp `orders.refund`; `users.profile.read` không tự cấp `users.credential.reset`.

## 20. Scope versioning và deprecation

Scope là một contract giữa AS, client và RS. Khi thay đổi semantics:

1. Tạo scope mới thay vì âm thầm đổi nghĩa scope cũ.
2. Ghi owner, mục đích, resource và client allowlist.
3. Deploy RS nhận diện scope mới nhưng mặc định chưa có client được cấp.
4. Cập nhật AS policy/registration để chỉ client được duyệt xin scope mới.
5. Chạy positive/negative tests.
6. Migrate client theo lịch; theo dõi usage bằng metric bounded.
7. Ngừng cấp scope cũ, xử lý token cũ theo expiry/revoke plan.
8. Xóa mapping cũ sau khi không còn token hợp lệ hoặc consumer.

**Không tái sử dụng tên scope đã retire cho một quyền mới.** Một token cũ hoặc cached authority có thể bị diễn giải sai nếu cùng string đổi ý nghĩa.

## 21. Spring Security: map scope thành authority một cách tường minh

Với Spring Security Resource Server opaque token, introspector mặc định có thể map các scope trong metadata thành authorities có prefix `SCOPE_`. Vì vậy, endpoint có thể yêu cầu authority cụ thể:

```java
@Bean
SecurityFilterChain api(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/refund")
                .hasAuthority("SCOPE_orders.refund.request")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.create")
            .requestMatchers("/internal/policy/**")
                .hasAuthority("SCOPE_orders.policy.manage")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

**Điểm quan trọng:**

- `authenticated()` chỉ yêu cầu có Authentication; nó không tự yêu cầu một scope cụ thể.
- `hasRole("ADMIN")` kiểm authority theo prefix `ROLE_`; nó không tương đương `SCOPE_admin`.
- `hasAuthority("SCOPE_orders.refund.request")` là kiểm tra exact authority.
- `anyRequest().denyAll()` giúp route mới không vô tình được mở chỉ vì đã authenticated.
- Phải xác minh custom introspector/audience guard thực sự được sử dụng trong chain này.

Nếu hệ thống có custom authority converter, kiểm tra nó không tạo role rộng từ `client_id`, `sub`, `username`, header hoặc scope prefix chưa được duyệt.

## 22. Method security và domain authorization

Request matcher bảo vệ HTTP route, nhưng business service có thể được gọi từ scheduler, message listener hoặc một service khác. Method security có thể bảo vệ thêm:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

@Service
class OrderRefundService {
    @PreAuthorize("hasAuthority('SCOPE_orders.refund.request')")
    public Refund requestRefund(long orderId, Money amount) {
        // Domain checks vẫn phải được thực hiện bên dưới.
        return refundWorkflow.request(orderId, amount);
    }
}
```

Scope gate không thay thế kiểm tra domain:

```java
public Refund requestRefund(
        Actor actor, long orderId, Money amount) {
    Order order = orderRepository.requireById(orderId);

    authorization.requireCanAccessOrder(actor, order);
    authorization.requireCanRequestRefund(actor, order);
    refundPolicy.requireWithinLimit(actor, order, amount);
    workflow.requireRefundable(order);

    return refundRepository.createPending(order, actor, amount);
}
```

Trong ví dụ, `Actor` phải được dựng từ trusted authenticated principal/authorization context. Không lấy actor hoặc tenant tùy ý từ request body rồi tin nó.

**Scope cho phép bắt đầu một loại thao tác; domain policy quyết định thao tác đó có hợp lệ với object/transaction cụ thể hay không.**

## 23. Anti-pattern trong Spring: chỉ kiểm authenticated()

Ví dụ cấu hình quá rộng:

```java
// ANTI-PATTERN: token có bất kỳ scope nào cũng vào mọi route.
http.authorizeHttpRequests(auth -> auth
    .anyRequest().authenticated());
```

Nếu API chỉ cần authentication cho một số route, cấu hình trên có thể là hợp lệ theo contract riêng. Nhưng với API yêu cầu permission cụ thể, nó không giới hạn scope và dễ làm route mới được mở tự động.

Một pattern rõ ràng hơn:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .requestMatchers("/api/refunds/**")
        .hasAuthority("SCOPE_orders.refund.request")
    .anyRequest().denyAll());
```

Trong thực tế, phân biệt HTTP methods và operation scopes; không cấp quyền đọc chỉ vì route nằm trong `/api/orders/**` nếu route đó có cả update/delete.

## 24. Anti-pattern trong code: scope wildcard thành quyền quản trị

Không viết logic kiểu:

```java
// ANTI-PATTERN: wildcard được nâng thành mọi authority.
if (scopes.contains("*") || scopes.contains("admin")) {
    authorities.addAll(ALL_APPLICATION_AUTHORITIES);
}
```

Vì:

- Scope string do AS cấp có thể bị cấu hình quá rộng.
- `ALL_APPLICATION_AUTHORITIES` thay đổi khi app thêm endpoint.
- Token cũ có thể tự nhận quyền mới mà không có lần cấp token/consent mới.
- Cache giữ principal cũ có thể kéo dài tác động.
- Không thể review client nào thực sự cần quyền cụ thể nào.

**Nếu cần một quyền quản trị, định nghĩa authority riêng và giới hạn rõ.** Không tạo shortcut `* -> all roles`.

## 25. Ví dụ Java: policy cấp scope theo allowlist và intersection

Đoạn code sau là **minh họa logic phía AS/policy service**, không phải implementation OAuth server hoàn chỉnh:

```java
import java.util.HashSet;
import java.util.Set;

public final class ScopeGrantPolicy {
    private static final Set<String> KNOWN = Set.of(
        "orders.read",
        "orders.create",
        "orders.cancel",
        "orders.refund.request",
        "billing.invoice.read"
    );

    private static final Set<String> FORBIDDEN_BROAD = Set.of(
        "*", "all", "admin", "api.full_access"
    );

    public Set<String> grant(
            Set<String> requested,
            Set<String> clientAllowed,
            Set<String> subjectOrConsentAllowed,
            Set<String> resourceAllowed) {

        if (requested == null || requested.isEmpty()) {
            throw new IllegalArgumentException("Explicit scope required");
        }
        if (requested.stream().anyMatch(FORBIDDEN_BROAD::contains)) {
            throw new IllegalArgumentException("Broad scope is forbidden");
        }
        if (!KNOWN.containsAll(requested)) {
            throw new IllegalArgumentException("Unknown scope requested");
        }

        Set<String> granted = new HashSet<>(requested);
        granted.retainAll(clientAllowed);
        granted.retainAll(subjectOrConsentAllowed);
        granted.retainAll(resourceAllowed);

        if (granted.isEmpty()) {
            throw new IllegalArgumentException("No permitted scope");
        }
        return Set.copyOf(granted);
    }
}
```

### Unit tests cho issuance policy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ScopeGrantPolicyTest {
    private final ScopeGrantPolicy policy = new ScopeGrantPolicy();

    @Test
    void grantsOnlyIntersectionOfAllPolicySets() {
        Set<String> granted = policy.grant(
            Set.of("orders.read", "orders.create"),
            Set.of("orders.read", "orders.create"),
            Set.of("orders.read"),
            Set.of("orders.read", "orders.create"));

        assertEquals(Set.of("orders.read"), granted);
    }

    @Test
    void rejectsWildcardEvenWhenClientRequestsIt() {
        assertThrows(IllegalArgumentException.class, () ->
            policy.grant(
                Set.of("*"),
                Set.of("*"),
                Set.of("*"),
                Set.of("*")));
    }

    @Test
    void rejectsUnknownScopeInsteadOfCreatingAuthority() {
        assertThrows(IllegalArgumentException.class, () ->
            policy.grant(
                Set.of("orders.superuser"),
                Set.of("orders.superuser"),
                Set.of("orders.superuser"),
                Set.of("orders.superuser")));
    }
}
```

### Giới hạn của ví dụ

- `KNOWN` và allowlists phải đến từ cấu hình/registry được quản lý; không hard-code danh sách production vào một class rồi quên review.
- Policy cần nhận diện grant type, client, subject/actor, target resource, tenant và risk context.
- Với `client_credentials`, `subjectOrConsentAllowed` nên là service entitlements/client policy, không phải quyền user giả.
- Nếu contract cho phép AS cấp subset, response token phải thể hiện **granted scope** thực tế.
- Không trả token nếu policy evaluation lỗi hoặc registry không khả dụng; không fallback sang tất cả scope.
- Code không xử lý consent UI, step-up, transaction approval, persistence, audit, token signing/opaque handle creation hoặc concurrency.

## 26. Spring Security: test authority chính xác

Một test authorization đơn giản có thể kiểm tra scope authority:

```java
@Test
void ordersReadAuthorityCanReadOrders() throws Exception {
    mvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isOk());
}

@Test
void ordersReadAuthorityCannotRequestRefund() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}
```

**Đây là authorization test với Authentication giả.** Nó không chứng minh AS cấp scope đúng, opaque introspection hoạt động, audience được kiểm hay cache/revocation đúng. Những phần đó cần test raw Bearer qua filter chain thật và AS stub.

## 27. Scope trong opaque introspection cache

Nếu RS cache introspection result, cache có thể giữ cả **scope/authorities**. Scope quá rộng do AS cấp có thể được reuse cho nhiều request trong TTL.

Kiểm soát cache:

- Cache key gồm HMAC fingerprint của token và trusted context như issuer, RS introspection caller, expected resource, policy/authority mapping version.
- Không dùng `sub` hoặc `client_id` làm key duy nhất.
- Positive entry có absolute deadline, không vượt `exp`, maximum TTL và revocation freshness budget.
- Hit không reset TTL; không dùng stale positive vô hạn khi AS unavailable.
- Scope/authority projection immutable, schema-versioned và validate khi đọc.
- Khi thu hẹp scope hoặc đổi policy, có invalidation/namespace migration và regression tests.
- Không cache AS timeout, HTTP 401 caller-auth hoặc malformed response thành `active:false`.

**Cache không được làm rộng quyền hơn AS verdict.** Nếu cache metadata chứa scope `*` hoặc scope không nhận diện, RS phải reject theo policy; không vì cache hit mà bỏ qua scope validation.

## 28. Scope thay đổi và revocation

Nếu một client đã được cấp scope quá rộng, việc sửa allowlist **chỉ ngăn lần cấp token tiếp theo**. Token hiện tại có thể còn hiệu lực cho đến expiry hoặc revoke. Cần đánh giá:

1. Token nào đã được cấp với scope broad?
2. AS có thể revoke theo token/client/grant/session không?
3. RS cache giữ positive metadata trong bao lâu?
4. Cache invalidation có tới mọi pods/regions không?
5. Token exchange có tạo derived tokens cần revoke riêng không?
6. Có request in-flight đang thực hiện mutation không?
7. Có audit trail để xác định resource đã bị truy cập không?

**Giảm scope không tự động làm token đã cấp hẹp lại.** Với opaque token, AS có thể thay đổi state/metadata nếu implementation hỗ trợ, nhưng RS cache vẫn ảnh hưởng thời điểm áp dụng. Thiết kế phải dựa trên contract và đo revoke/permission-change freshness thực tế.

### Permission-change freshness

Tách hai loại thời gian:

- **Revocation freshness:** từ khi token bị revoke đến khi RS cuối cùng từ chối token.
- **Scope-change freshness:** từ khi AS policy/grant bị thu hẹp đến khi RS không còn sử dụng scope cũ.

Hai mốc có thể khác nhau. Nếu AS chỉ áp policy lúc phát hành, cần revoke token cũ hoặc chờ expiry. Nếu AS trả metadata động qua introspection, cache TTL/invalidation vẫn quyết định thời gian hội tụ.

## 29. Kiểm thử AS: yêu cầu rộng không được trở thành granted scope rộng

Test issuance cần xác minh **cả token response lẫn AS state**. Một test chỉ kiểm HTTP 200 có thể bỏ sót việc AS cấp quá nhiều quyền.

| Request | Client policy | Kết quả mong đợi |
| --- | --- | --- |
| `orders.read` | Chỉ được đọc Orders | Cấp `orders.read` |
| `orders.read orders.refund.request` | Chỉ được đọc Orders | Chỉ cấp subset nếu AS contract cho phép; response nêu granted scope |
| `*` | Wildcard bị cấm | Reject |
| `orders.superuser` | Scope không tồn tại | Reject |
| `billing.payment.capture` | Client không có Billing entitlement | Không cấp |
| `orders.refund.request` | Consent/approval chưa có | Không cấp |
| `orders.read` với resource Billing | Scope/resource mismatch | Reject hoặc không cấp quyền |
| Scope đã retired | Client cũ vẫn yêu cầu | Không cấp mới; audit migration |

**Đừng chỉ kiểm scope trong request.** Đọc response, sau đó introspect token vừa cấp bằng test client phù hợp và xác minh metadata `scope` đúng tập được duyệt. Khi AS lưu token state, kiểm record state bằng test API/fixture phù hợp; không dump token handle hoặc secret.

## 30. MockMvc: kiểm route yêu cầu authority tối thiểu

Ví dụ authorization test:

```java
@Test
void readScopeDoesNotAuthorizeRefund() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden());
}

@Test
void refundScopeCanReachRefundPolicy() throws Exception {
    mvc.perform(post("/api/orders/42/refund")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.refund.request"))))
        .andExpect(status().isOk());
}
```

Test thứ hai chỉ có thể trả 200 khi **các domain conditions** trong fixture hợp lệ. Nếu object không thuộc tenant hoặc workflow chưa cho refund, request vẫn phải bị từ chối dù authority đúng.

**Giới hạn:** `opaqueToken()` tạo Authentication giả. Nó hữu ích để test method/route authorization, nhưng không chứng minh AS issuance policy, raw token introspection, audience guard, cache, revocation hoặc actual bearer filter chain. Cần integration tests riêng với synthetic token và AS stub.

## 31. Integration test: raw Bearer token có scope rộng bị từ chối

Spring Security mặc định không biết wildcard scope của riêng tổ chức có ý nghĩa gì. Nếu hệ thống định nghĩa wildcard/broad scopes là forbidden, cần một policy guard sau AS introspection và trước khi principal được dùng để authorize request.

Ví dụ wrapper cho **Orders RS**:

```java
import java.util.Arrays;
import java.util.Set;
import java.util.stream.Collectors;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.core.OAuth2AuthenticatedPrincipal;

public final class OrdersScopeGuard implements OpaqueTokenIntrospector {
    private static final Set<String> ALLOWED = Set.of(
        "orders.read",
        "orders.create",
        "orders.refund.request"
    );
    private static final Set<String> BROAD = Set.of(
        "*", "all", "admin", "api.full_access"
    );

    private final OpaqueTokenIntrospector delegate;

    public OrdersScopeGuard(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);
        String rawScope = principal.getAttribute("scope");

        if (rawScope == null) {
            // No authority is granted here; protected routes still require scope.
            return principal;
        }
        if (rawScope.isBlank()) {
            return principal;
        }

        Set<String> scopes = Arrays.stream(rawScope.trim().split("\\s+"))
            .collect(Collectors.toUnmodifiableSet());

        if (scopes.stream().anyMatch(BROAD::contains)
                || !ALLOWED.containsAll(scopes)) {
            throw new BadOpaqueTokenException(
                "Token contains unsupported Orders scope");
        }
        return principal;
    }
}
```

**Lưu ý:** wrapper này chỉ minh họa scope registry của Orders. Gắn nó vào chain bằng cấu hình introspector tường minh, ví dụ `oauth2.opaqueToken(opaque -> opaque.introspector(ordersScopeGuard))`, hoặc bean wiring tương đương đã được xác minh. Audience guard phải được thực hiện bằng expected resource trusted config; AS delegate phải xác minh active state. Nếu AS trả scope dưới kiểu dữ liệu khác theo contract, parser phải xử lý schema đó một cách tường minh. Không lấy allowlist từ request.

Một test cần gửi raw Bearer token qua filter chain thực và cho AS stub trả metadata scope rộng. Mục tiêu là xác minh RS guard từ chối token trước khi authority được sử dụng:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BroadScopeOpaqueTokenIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired WireMockServer authorizationServer;

    @Test
    void wildcardScopeIsRejectedByResourceServerPolicy() throws Exception {
        authorizationServer.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_SYNTHETIC_BROAD"))
            .willReturn(okJson(
                "{\"active\":true,\"aud\":\"orders-api\","
              + "\"scope\":\"* orders.read orders.refund.request\","
              + "\"client_id\":\"unapproved-client\"}")));

        mvc.perform(post("/api/orders/42/refund")
                .header("Authorization", "Bearer T_SYNTHETIC_BROAD"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Đây là integration-test fragment**, cần WireMock setup, đúng custom introspector, expected audience config và endpoint fixture. Policy có thể từ chối toàn token khi gặp scope broad/unknown; nếu contract chọn bỏ qua scope lạ, phải bảo đảm quyền wildcard không tạo authority và route refund vẫn 403. Không dùng production token/secret.

### Test matrix cho RS

- Token `active:true`, audience đúng, chỉ `orders.read`: GET được; POST refund bị 403.
- Token `active:true`, audience đúng, `orders.refund.request`: chỉ đi qua refund gate; domain policy vẫn kiểm object/approval.
- Token chứa `*` hoặc `admin`: reject theo strict token policy hoặc không tạo broad authority; không được cấp toàn bộ roles.
- Token có scope lạ: không tạo authority.
- Token `active:false`: 401.
- Token audience Billing: Orders reject.
- AS caller HTTP 401: dependency/credential error; không biến thành `active:false`.
- AS timeout: fail closed; không cấp default authority.

## 32. Kiểm thử property và regression cho scope

Một vài invariant nên được kiểm bằng property-based tests hoặc test data sinh tự động:

1. Granted scope luôn là subset của requested scope.
2. Granted scope luôn là subset của client allowlist.
3. Granted scope luôn là subset của subject/consent entitlement.
4. Granted scope luôn là subset của resource allowlist.
5. Wildcard/broad scope bị cấm không bao giờ tạo authority.
6. Unknown scope không bao giờ tạo role.
7. Thêm một scope vào registry không tự mở quyền cho client không được cấp.
8. Đổi scope mapping version làm cache projection cũ không còn được sử dụng.
9. Một scope không tự suy ra scope khác nếu không có implication rule rõ ràng.
10. Scope đúng không bỏ qua audience, tenant, object và sender-binding checks.

**Regression test quan trọng:** khi team thêm `orders.refund.approve`, client chỉ có `orders.*` (nếu legacy wildcard tồn tại) không được tự nhận quyền mới sau deploy trừ khi có explicit policy/approval. Đây là cách bắt wildcard expansion theo thời gian.

## 33. Default scope và token không có scope

Một client không gửi tham số scope không có nghĩa AS phải cấp mọi quyền. RFC 6749 cho phép AS áp dụng default scope theo policy khi client không chỉ định scope; do đó **default scope cũng phải hẹp và có chủ đích**.

### Anti-pattern default

- Không truyền scope thì AS cấp `api.full_access`.
- Mọi client mới tự động nhận `admin`.
- RS thấy introspection không có `scope` thì cho phép mọi endpoint.
- Scope parsing lỗi thì fallback sang `SCOPE_admin`.
- Client không biết scope nào cần nên xin scope rộng nhất.

### Policy đúng

| Tình huống | Hành vi nên có |
| --- | --- |
| Client không gửi scope | AS áp dụng default scope hẹp được duyệt hoặc yêu cầu scope tường minh |
| Default scope không phù hợp resource | Không cấp quyền protected operation |
| Introspection response không có scope | RS xử lý theo contract của AS; không suy ra mọi quyền |
| Scope metadata sai type/parse error | Reject theo strict contract |
| API endpoint cần scope nhưng token không có authority | 403 |
| Public endpoint không cần token | Cấu hình permit riêng, không dùng scope mặc định rộng |

**Token không có scope có thể hợp lệ trong một hệ thống dùng authorization model khác**, nhưng RS phải có policy rõ ràng. Không được suy luận “không thấy scope” nghĩa là “mọi scope”.

## 34. Scope trong hệ thống nhiều tenant

Một scope như `orders.read` chỉ mô tả loại thao tác. Nó không xác định **tenant nào** hoặc **order nào** được truy cập.

Ví dụ:

- Token có `orders.read`, `aud=orders-api`, subject là service hỗ trợ khách hàng.
- Request truyền `tenant_id=tenant-99`.
- Subject chỉ được phép hỗ trợ `tenant-42`.

RS không được tin `tenant_id` do client gửi chỉ vì scope đúng. Tenant phải được lấy từ authenticated context và relationship/entitlement đã xác minh, sau đó áp vào truy vấn dữ liệu.

```java
public Order readOrder(AuthenticatedActor actor, long orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(NotFoundException::new);

    if (!tenantAccess.canAccess(actor, order.tenantId())) {
        throw new AccessDeniedException("Tenant access denied");
    }
    if (!orderPolicy.canRead(actor, order)) {
        throw new AccessDeniedException("Order access denied");
    }
    return order;
}
```

Đây là fragment minh họa; `AuthenticatedActor` phải xuất phát từ trusted security context. Trong truy vấn dữ liệu nhạy cảm, có thể đưa tenant constraint trực tiếp vào database query để giảm nguy cơ truy xuất nhầm rồi mới kiểm.

## 35. Observability: phát hiện scope drift và quyền bất thường

Không nên ghi raw token hoặc toàn bộ scope/principal vào logs. Dùng metric có nhãn hữu hạn và audit event có kiểm soát.

### Metric gợi ý

| Metric | Ý nghĩa | Label an toàn |
| --- | --- | --- |
| `oauth_scope_issuance_total` | Số lần cấp token theo scope class | client class, resource, scope ID đã registry |
| `oauth_scope_issuance_denied_total` | Request scope bị từ chối | reason enum, client class |
| `oauth_scope_unknown_total` | Scope không có trong registry | resource, issuer ID |
| `oauth_scope_broad_request_total` | Request chứa wildcard/broad scope | client class, grant type |
| `oauth_scope_authorization_denied_total` | RS từ chối do thiếu scope | resource, route template, required scope ID |
| `oauth_audience_denied_total` | Token không đúng audience | resource, reason enum |
| `oauth_introspection_dependency_errors_total` | Lỗi gọi AS | AS cluster, error class |
| `oauth_scope_cache_stale_total` | Cache projection hết hạn/sai policy version | resource, cache tier |

**Không dùng raw token, token fingerprint, `sub`, email, tenant ID hoặc arbitrary scope string làm metric label.** Với scope registry, dùng một ID/enum bounded; scope mới chưa đăng ký chỉ ghi `unknown`.

### PromQL ví dụ

```promql
sum by (resource, scope_id) (
  rate(oauth_scope_issuance_total[5m])
)
```

```promql
sum by (resource, reason) (
  rate(oauth_scope_issuance_denied_total[5m])
)
```

```promql
sum by (resource) (
  rate(oauth_scope_broad_request_total[5m])
)
```

```promql
sum by (resource, route) (
  rate(oauth_scope_authorization_denied_total[5m])
)
```

Các metric names trên là **contract minh họa**; cần map sang tên thực tế của Micrometer/Prometheus. Không kết luận từ tỷ lệ khi traffic quá thấp; dashboard phải hiển thị sample count/no-data.

### Audit event

Một audit event issuance có thể ghi:

- Event type: `access_token_issued` hoặc `scope_request_denied`.
- Client registration ID (trusted, bounded) và grant type.
- Resource/audience ID.
- Scope registry IDs được yêu cầu/cấp/từ chối.
- Policy version và reason enum.
- Subject reference đã pseudonymize theo audit policy.
- Timestamp/correlation ID.

Không ghi access token, opaque handle, Authorization header, client secret, private key hoặc introspection form body.

## 36. Incident response: phát hiện token đã cấp scope quá rộng

Khi xác nhận AS đã cấp token với scope vượt policy:

### Bước 1 — Contain issuance

- Tạm dừng cấp scope broad cho client/grant bị ảnh hưởng.
- Disable wildcard/default broad mapping ở AS policy.
- Không mở rộng allowlist để làm request tiếp tục chạy.
- Ghi policy version, client class và khoảng thời gian bị ảnh hưởng.

### Bước 2 — Xác định token đã phát hành

- Truy vấn AS token store/audit theo client, grant, resource và thời gian.
- Xác định scope thực tế, expiry, trạng thái và derived tokens nếu có.
- Không export raw opaque handles vào file chia sẻ hoặc ticket.
- Xác định RS/cache regions có thể giữ metadata cũ.

### Bước 3 — Thu hồi hoặc thu hẹp

- Revoke token/grant/session theo khả năng AS và incident policy.
- Nếu AS hỗ trợ cập nhật token metadata, kiểm contract và cache behavior trước khi dựa vào nó.
- Invalidate cached positive projections theo issuer/caller/resource/policy namespace.
- Xử lý derived/exchanged tokens theo lifecycle riêng.
- Không coi thay đổi allowlist là đã thu hồi token cũ.

### Bước 4 — Bảo vệ RS

- Triển khai exact scope allowlist/deny broad scopes.
- Kiểm audience, issuer, expiry và client/actor policy.
- Xác minh unknown/broad scopes không tạo authorities.
- Bảo đảm route/method/object checks vẫn hoạt động.
- Nếu policy hoặc cache integrity chưa đáng tin, fail closed theo kế hoạch.

### Bước 5 — Đánh giá impact

- Audit các operation nhạy cảm trong cửa sổ phát hành sai.
- Xác định data/resource bị truy cập hoặc thay đổi theo logs được phép.
- Kiểm DB/outbox/payment/audit trails và service-to-service calls.
- Phân loại sự cố theo security incident process.

### Bước 6 — Khôi phục và phòng ngừa tái diễn

- Chạy issuance tests và raw Bearer RS probes.
- Đo scope-change/revocation freshness trên mọi region.
- Thêm regression test cho client/grant/resource bị ảnh hưởng.
- Review scope registry, client registration, default scopes và wildcard policy.
- Gán owner và ngày review cho mọi scope nhạy cảm.

**Nếu không biết token nào đã nhận quyền rộng, giả định phạm vi ảnh hưởng có thể lớn hơn một client đơn lẻ cho đến khi audit chứng minh ngược lại.**

## 37. Catalog các anti-pattern scope thường gặp

| Anti-pattern | Vì sao xuất hiện | Rủi ro | Hướng sửa |
| --- | --- | --- | --- |
| Cấp `*` cho mọi client | Dễ tích hợp | Mọi client có thể có quyền mới trong tương lai | Exact allowlist theo client/resource |
| `admin` dùng chung | Ít scope phải quản lý | Mơ hồ và quyền quản trị quá rộng | Scope theo thao tác, owner và approval |
| Default scope `full_access` | Client không biết scope | Token mới tự có quyền lớn | Default tối thiểu hoặc yêu cầu explicit scope |
| Requested = granted | Code AS đơn giản | Client tự đề xuất quyền của mình | Policy intersection tại AS |
| Scope không registry | Team tự thêm string | Drift, typo và authority không rõ nghĩa | Registry, owner, review |
| Scope prefix tự thành role | Mapping tiện lợi | Scope lạ có thể thành quyền | Exact mapping, unknown fail closed |
| Chỉ kiểm `authenticated()` | Route dễ cấu hình | Không kiểm permission cụ thể | Authority theo operation |
| Scope thay audience | Ít claims cần kiểm | Token dùng sai API | Audience/resource guard riêng |
| Scope thay tenant | Ít domain code | Cross-tenant data access | Trusted tenant/object checks |
| Token dùng chung nhiều API | Giảm token acquisition | Blast radius và confused deputy | Resource-specific tokens/exchange |
| Không review scope | Feature tăng theo thời gian | Quyền cũ không bao giờ bị gỡ | Owner, expiry, access review |
| Sửa allowlist nhưng không revoke token cũ | Tưởng policy đổi tức thì | Existing tokens vẫn rộng | Revoke/expire/cache invalidation |
| Cache scope không version | Dễ reuse | Policy cũ sống sau deploy | Policy version + absolute TTL |
| AS outage thành `active:false` | Đơn giản hóa lỗi | Token state bị hiểu sai | Tách invalid và unavailable |
| Broad scope cho service account | Backend được tin mặc định | Compromise một service ảnh hưởng nhiều resource | Per-service client, least privilege |
| Scope read bao hàm write | Hierarchy tự phát | Quyền tăng ngầm | Exact semantics, explicit implication |

**Dấu hiệu cảnh báo trong review:** wildcard, `permitAll`, `authenticated()` trên mọi route, `ALL_AUTHORITIES`, role mapping từ request/header, default `full_access`, không có expected audience, hoặc test chỉ có positive case.

## 38. Lộ trình chuyển đổi từ broad scope sang least privilege

Không nên xóa một scope tổng quát ngay lập tức nếu nhiều client đang phụ thuộc. Migrate theo bước có thể đo:

### Giai đoạn A — Discover

- Liệt kê client registrations, grant types, requested/granted scopes và resource targets.
- Đo scope usage theo client class/resource/route với labels bounded.
- Xác định scope nào thực sự được sử dụng, scope nào chỉ được cấp nhưng không dùng.
- Tìm `*`, `admin`, `all`, `full_access`, default broad scope và custom wildcard mapping.
- Xác định token lifetime, refresh behavior, cache TTL và revoke capability.

### Giai đoạn B — Define

- Tạo scope registry với owner, description, resource, action, risk và client eligibility.
- Xác định mapping từ broad scope cũ sang tập scope mới.
- Tách quyền read/write/approve/refund/admin.
- Xác định audience/resource cho từng token.
- Xác định policy cho client credentials và delegated user grant.
- Chọn deadline deprecation và cách xử lý token cũ.

### Giai đoạn C — Observe-only

- Deploy RS nhận diện scope mới nhưng không tự cấp authority cho scope chưa đăng ký.
- Chạy shadow evaluation để ghi nhận request nào sẽ bị deny nếu broad scope bị bỏ.
- Không ghi raw token/PII; dùng client/resource/route/reason IDs.
- So sánh shadow decision với business authorization hiện tại.

### Giai đoạn D — Migrate clients

- Cập nhật từng client xin đúng scope nhỏ nhất.
- Cấp audience/resource riêng cho API đích.
- Chạy positive/negative integration tests.
- Theo dõi 403 và client error budget; xử lý đúng client thiếu quyền, không nới policy toàn cục.
- Với service-to-service, dùng token exchange khi cần audience downstream khác.

### Giai đoạn E — Enforce

- AS ngừng cấp broad scope cho client đã migrate.
- RS reject broad/unknown scopes theo policy.
- Revoke token cũ hoặc chờ expiry theo kế hoạch được duyệt.
- Invalidate cache projections cũ.
- Kiểm tra tất cả RS/regions và no-side-effect cases.

### Giai đoạn F — Remove

- Xóa scope cũ khỏi client registrations, AS defaults và RS mapping.
- Gỡ compatibility code sau khi không còn consumer/token hợp lệ.
- Xóa dashboard shadow-only, giữ alert và audit controls cần thiết.
- Gán owner/review date cho scope registry.

**Không để giai đoạn observe-only kéo dài vô thời hạn.** Đặt owner, deadline, success criteria và escalation nếu client không migrate.

## 39. Case study: một reporting worker được cấp quyền toàn hệ thống

Một hệ thống có Orders, Billing và Inventory. Worker `orders-report-worker` chỉ cần đọc trạng thái order để tạo báo cáo. Để tích hợp nhanh, AS cấp `api.full_access` và token có audience chung `platform-api`. RS kiểm `active:true` và `authenticated()`; cache positive introspection trong vài phút.

### Trước khi sửa

| Thành phần | Hành vi |
| --- | --- |
| Client | Xin một scope tổng quát |
| AS | Cấp scope rộng vì client registration cho phép |
| Token | Có audience chung nhiều API |
| Orders | Chấp nhận token active |
| Billing | Cũng chấp nhận token active |
| Inventory | Cũng chấp nhận token active |
| Cache | Giữ principal/authorities theo TTL |
| Incident | Lộ credential worker có thể dẫn tới truy cập nhiều resource |

### Sau khi sửa

| Thành phần | Hành vi mới |
| --- | --- |
| Client registration | Chỉ được xin `orders.read` |
| AS policy | Exact allowlist và grant-specific rules |
| Resource | Token chỉ dành cho `orders-api` |
| Orders RS | Kiểm active, audience, expiry và `SCOPE_orders.read` |
| Billing/Inventory | Reject token sai audience |
| Domain | Chỉ đọc order thuộc tenant/relationship được phép |
| Cache | Key tách issuer/caller/resource/policy; absolute TTL |
| Review | Scope owner và expiry/review date |

### Kết quả kỳ vọng

- Worker tiếp tục tạo báo cáo order cần thiết.
- Token không dùng được ở Billing/Inventory.
- Không có quyền create/cancel/refund/admin nếu không được cấp.
- Nếu credential worker bị lộ, blast radius giảm đáng kể.
- Khi worker không còn cần đọc Orders, AS có thể revoke client/grant/token theo lifecycle đã thiết kế.

**Không kết luận migration thành công chỉ vì report job chạy được.** Phải kiểm cross-resource negative tests, scope denial và tenant/object authorization.

## 40. Ma trận 50 ca kiểm thử anti-pattern scope

Mỗi case cần synthetic client/token, expected AS grant, RS decision và side-effect assertion. Các test issuance chạy với AS test instance/stub; không gửi scope thử nghiệm tới production AS nếu chưa được phê duyệt.

| ID | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **SCP-01** | Client xin scope nằm trong allowlist | Chỉ cấp scope được duyệt |
| **SCP-02** | Client xin scope ngoài allowlist | Reject hoặc cấp subset theo contract |
| **SCP-03** | Client xin wildcard | Reject; không tạo token full access |
| **SCP-04** | Client xin broad scope all | Reject nếu broad scope bị cấm |
| **SCP-05** | Client xin admin | Chỉ cấp nếu là quyền quản trị riêng được duyệt |
| **SCP-06** | Client xin api.full_access | Reject theo policy |
| **SCP-07** | Client xin scope không tồn tại | Reject; không tự tạo authority |
| **SCP-08** | Client xin scope sai case | So khớp đúng registry case-sensitive |
| **SCP-09** | Client xin scope có whitespace/duplicate | Normalize/validate theo contract, không mở thêm quyền |
| **SCP-10** | Requested scope có cả allowed và forbidden | Granted scope không vượt allowlist |
| **SCP-11** | Client không gửi scope | Chỉ default hẹp hoặc yêu cầu explicit scope |
| **SCP-12** | Default scope config trống | Không fallback sang full access |
| **SCP-13** | Default scope bị đổi sang broad | Config/release gate fail |
| **SCP-14** | Client credentials xin user-only scope | Reject |
| **SCP-15** | Delegated grant thiếu consent | Không cấp scope cần consent |
| **SCP-16** | Scope cần step-up nhưng auth context yếu | Yêu cầu step-up hoặc reject |
| **SCP-17** | Client không được xin Billing resource | AS từ chối resource |
| **SCP-18** | Resource đúng nhưng scope không hợp resource | Không cấp scope mismatch |
| **SCP-19** | Token Orders được gửi tới Billing | Billing reject wrong audience |
| **SCP-20** | Scope write không có implication rule | Không tự suy ra read nếu policy không định nghĩa |
| **SCP-21** | Scope orders.read gọi GET | Cho phép nếu audience/domain policy đúng |
| **SCP-22** | Scope orders.read gọi POST create | 403 |
| **SCP-23** | Scope orders.read gọi refund | 403 |
| **SCP-24** | Scope refund request gọi read endpoint | Chỉ cho phép nếu read scope riêng được cấp |
| **SCP-25** | Scope refund request nhưng object không refundable | Domain reject |
| **SCP-26** | Scope đúng, tenant sai | 403/404 theo contract |
| **SCP-27** | Scope đúng, subject không có relationship với object | Reject |
| **SCP-28** | Token không có scope | Protected route deny |
| **SCP-29** | Introspection thiếu scope metadata | Theo AS contract; không coi là all scopes |
| **SCP-30** | Introspection scope sai type | Reject theo strict schema |
| **SCP-31** | Introspection active false | 401 invalid token |
| **SCP-32** | Introspection active true + wildcard | Broad-scope guard reject/không cấp authority |
| **SCP-33** | Introspection có scope unknown | Không tạo authority |
| **SCP-34** | AS HTTP 401 do RS credential sai | Dependency error, không đánh dấu user token inactive |
| **SCP-35** | AS timeout/5xx | Fail closed, không cấp default authority |
| **SCP-36** | Spring authenticated trên route cần scope | Test phải phát hiện quyền quá rộng |
| **SCP-37** | Spring hasRole nhầm với SCOPE authority | Test mapping đúng prefix |
| **SCP-38** | Route mới chưa có rule | Deny by default |
| **SCP-39** | Method security bị bypass qua scheduler/message | Service authorization vẫn được kiểm theo context |
| **SCP-40** | Wildcard bị map thành ALL_AUTHORITIES | Regression fail |
| **SCP-41** | Unknown scope bị map thành role từ prefix | Regression fail |
| **SCP-42** | Scope string lấy từ request header | Không tạo Authentication/authority từ header |
| **SCP-43** | Cache hit chứa broad scope | Broad guard vẫn reject |
| **SCP-44** | Cache key chỉ dùng subject | Isolation test fail |
| **SCP-45** | Cache projection cũ sau policy version change | Không reuse authority cũ |
| **SCP-46** | Positive cache TTL vượt expiry/revoke budget | Regression fail |
| **SCP-47** | AS outage bị cache thành active true/false | Regression fail |
| **SCP-48** | Scope bị thu hẹp nhưng token cũ còn active | Revoke/expiry/invalidation theo contract |
| **SCP-49** | Original token bị revoke, exchanged token còn tồn tại | Derived-token lifecycle được kiểm riêng |
| **SCP-50** | Denied mutation request | Không DB/outbox/payment/queue side effect |

**Ưu tiên release gate:** SCP-01..20 (AS issuance), SCP-21..42 (RS authorization), SCP-43..49 (cache/lifecycle), SCP-50 (business side effects). Một release không được promote nếu bất kỳ broad-scope token nào được chấp nhận vượt policy.

## 41. Checklist review scope trước khi phát hành

- [ ] Mỗi scope có tên canonical, mô tả hành động, owner và resource.
- [ ] Scope registry phân biệt quyền read/create/update/delete/approve/refund/admin.
- [ ] Không có wildcard hoặc broad scope mặc định cho application/API client.
- [ ] Client registration có allowlist riêng theo grant type và resource.
- [ ] Requested scope không được coi là granted scope.
- [ ] AS tính granted scope theo client, grant/consent, resource và policy.
- [ ] Unknown scope bị reject hoặc không tạo authority theo contract.
- [ ] Default scope hẹp và được review; thiếu scope không có nghĩa full access.
- [ ] Client credentials không được cấp user permission mặc định.
- [ ] Delegated grant kiểm consent, subject entitlement và authentication context.
- [ ] Resource indicator/audience được xác minh bằng trusted configuration.
- [ ] Scope không thay audience, tenant, object ownership hoặc transaction approval.
- [ ] Scope hierarchy/implication chỉ tồn tại khi có rule explicit, test và owner.
- [ ] Spring routes kiểm authority cụ thể, không chỉ authenticated.
- [ ] Role và scope authorities được dùng đúng semantics/prefix.
- [ ] Route mới deny by default.
- [ ] Method/domain authorization bảo vệ cả scheduler/message/internal callers.
- [ ] Wildcard không được map thành ALL_AUTHORITIES hoặc admin role.
- [ ] Custom introspector/broad-scope guard được gắn trong actual filter chain.
- [ ] AS active false, AS caller-auth error và AS outage được phân biệt.
- [ ] Cache key tách issuer/caller/resource/policy và token fingerprint HMAC.
- [ ] Cached scope projection có schema/policy version, absolute TTL và expiry.
- [ ] Cache hit không bỏ qua broad/unknown scope guard.
- [ ] Thu hẹp allowlist đi kèm token revoke/expiry/cache invalidation plan.
- [ ] Derived/exchanged tokens có lifecycle riêng.
- [ ] Cross-RS negative tests và tenant/object tests pass.
- [ ] Denied requests không tạo business side effects.
- [ ] Metrics/audit labels bounded, không ghi raw token/PII/secret.
- [ ] Scope registry có review cadence, deprecation dates và client owners.

## 42. Câu hỏi tự kiểm tra

1. Anti-pattern “không giới hạn scope” là gì?
2. Vì sao một token opaque vẫn có thể overprivileged dù introspection hoạt động đúng?
3. Scope wildcard có semantics chuẩn trong OAuth 2.0 không, hay do hệ thống tự định nghĩa?
4. Requested scope khác granted scope thế nào?
5. Nếu client xin 5 scope nhưng policy chỉ cho phép 2, AS nên thể hiện kết quả ra sao?
6. Vì sao không nên cấp admin cho mọi client credentials?
7. Client credentials token đại diện ai?
8. Vì sao consent không luôn thay thế step-up hoặc transaction approval?
9. Scope khác audience ở điểm nào?
10. Vì sao orders.read không cho phép gọi Billing?
11. Scope có tự xác định tenant/object owner không?
12. Vì sao authenticated không đủ cho endpoint cần permission cụ thể?
13. Role authority khác scope authority thế nào?
14. Vì sao unknown scope không được tự tạo role?
15. Vì sao wildcard động nguy hiểm khi team thêm scope mới trong tương lai?
16. Default scope có thể gây overprivilege như thế nào?
17. Introspection response không có scope có nghĩa gì?
18. active:true có đủ để cho phép request không?
19. Khi nào dùng RFC 8707 Resource Indicators?
20. Khi nào RFC 8693 Token Exchange phù hợp?
21. Có thể giả định revoke original token tự revoke mọi exchanged token không?
22. Vì sao scope refund không thay thế kiểm tra amount và workflow state?
23. Vì sao token đã cấp rộng không tự hẹp lại khi AS allowlist thay đổi?
24. Cache introspection có thể kéo dài quyền rộng bằng cách nào?
25. Cache key cần tách những context nào?
26. Vì sao cache hit vẫn phải kiểm scope/audience/policy?
27. Làm sao test AS issuance không cấp scope ngoài allowlist?
28. Vì sao opaqueToken helper không chứng minh introspection hoạt động?
29. Làm sao test raw Bearer token qua filter chain thật?
30. Vì sao cần no-side-effect assertion cho denied mutation?
31. Scope versioning nên được triển khai theo thứ tự nào?
32. Làm sao migrate client đang dùng broad scope mà không gây outage?
33. Metric nào phát hiện scope drift?
34. Vì sao không dùng raw token hoặc subject làm metric label?
35. Khi phát hiện broad scope đã được cấp, thứ tự containment/assessment/revocation nên ra sao?
36. Vì sao cần đo scope-change freshness riêng với revocation freshness?

## 43. Ghi nhớ và tài liệu tham khảo

**Không giới hạn scope là lỗi ở ranh giới cấp quyền.** AS không được cấp mọi scope chỉ vì client yêu cầu; RS không được coi active true là quyền truy cập toàn API; cache không được giữ authority rộng quá thời hạn; scope không thay audience, tenant/object authorization hoặc transaction approval. Dùng scope registry có owner, exact allowlists theo client/grant/resource, granted-scope intersection, authority checks theo operation, deny-by-default, absolute cache TTL, revocation plan và regression tests. **Least privilege phải được thực thi từ AS issuance đến từng RS/domain operation.**

**Tài liệu tiêu chuẩn và kỹ thuật tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, đặc biệt `3.3` scope và token endpoint: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Authorization*: https://docs.spring.io/spring-security/reference/servlet/authorization/index.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Boot — *Actuator Metrics*: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- Micrometer — *Meters and Registries*: https://docs.micrometer.io/micrometer/reference/concepts/registry.html
- Prometheus — *Query Functions*: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — *Semantic Conventions for HTTP*: https://opentelemetry.io/docs/specs/semconv/http/
- JUnit 5 — *User Guide*: https://docs.junit.org/current/user-guide/

