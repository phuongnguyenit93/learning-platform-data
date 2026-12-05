# Các resource server tham gia trong hệ thống OAuth 2.0 sử dụng opaque access token

## Mục tiêu học tập

Sau bài **“Các resource server tham gia”** thuộc chương **“Nhiều resource server”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bạn có thể:

- Chỉ ra chính xác **Authorization Server (AS)**, **OAuth Client**, **Resource Server (RS)**, API Gateway, Backend-for-Frontend (BFF) và các microservice trong cùng một kiến trúc nhiều API.
- Phân biệt **vai trò Resource Server** khi một dịch vụ **nhận access token** với **vai trò OAuth Client** khi chính dịch vụ đó **gọi API downstream**.
- Liệt kê từng RS tham gia, **tài nguyên/API mà nó bảo vệ**, identifier/resource indicator, **audience**, **scope**, quyền dữ liệu và ranh giới tin cậy.
- Hiểu token được AS phát cho **một RS**, **nhiều RS**, hay được đổi qua **OAuth 2.0 Token Exchange**; phân tích lợi ích, giới hạn và rủi ro replay/cross-resource substitution.
- Mô tả cách mỗi RS xác minh opaque access token qua **RFC 7662 introspection**, vì sao `active:true` chưa thay thế audience/scope/object authorization.
- Thiết kế **introspection caller credentials**, phân tách RS identities, issuer, tenant, caches, revocation và SLO cho nhiều RS.
- Hiểu vai trò của gateway/mesh trong xác thực tập trung, ủy quyền downstream và phòng tránh backend bypass/forged identity headers.
- Áp dụng Spring Security Resource Server cho `orders-api`, `payments-api` và các service khác với audience/scope policy riêng.
- Xây dựng sơ đồ luồng, bảng trách nhiệm, ma trận kiểm thử và checklist onboarding một RS mới.
- Nhận diện các lỗi như **“cùng AS nên token nào cũng dùng được”**, chuyển tiếp Bearer token sai audience, chia sẻ cache lẫn caller và fail-open khi AS unavailable.

> **Phạm vi:** Bài xét **OAuth 2.0 opaque access token**, thường được RS xác minh qua **Token Introspection RFC 7662**, và cách quản lý **scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi** trong kiến trúc nhiều Resource Server. Các API, endpoint và token dưới đây chỉ là giả lập. RFC 7662 không bắt buộc mọi AS trả `aud`; việc yêu cầu audience là một **policy giữa AS và RS**. Cấu hình Spring Security là ví dụ cho Servlet stack; khi triển khai cần đối chiếu phiên bản và AS contract.

## 1. “Các resource server tham gia” nghĩa là gì?

Một **Resource Server** trong OAuth 2.0 là máy chủ lưu trữ hoặc cung cấp **protected resources** và xử lý request có **access token** do Client trình. Nó phải quyết định request có được phép truy cập đúng tài nguyên hay không, dựa trên bằng chứng từ AS và chính sách của nó.

Trong hệ thống monolith, có thể chỉ có một RS phục vụ nhiều route. Trong hệ thống phân tán, một OAuth Client có thể gọi nhiều API:

- `orders-api`: đọc, tạo, hủy đơn hàng.
- `payments-api`: xem trạng thái giao dịch, tạo hoàn tiền.
- `inventory-api`: kiểm tra và giữ hàng tồn.
- `shipping-api`: tạo lệnh vận chuyển.
- `profile-api`: đọc thông tin hồ sơ.

**Mỗi API có thể là một Resource Server riêng** nếu tự nhận và xác minh access token để bảo vệ tài nguyên của mình. Tuy nhiên, **một microservice không tự động là RS chỉ vì nó tồn tại**. Ví dụ, `email-worker` chỉ nhận thông điệp từ message queue, không cung cấp OAuth-protected HTTP resource trong luồng này; nó cần một mô hình authentication/authorization khác cho message consumers.

### 1.1. Danh sách thành phần mẫu

| Thành phần | Vai trò OAuth theo ngữ cảnh | Trách nhiệm |
|---|---|---|
| **Authorization Server** | AS | Xác thực/ủy quyền theo OAuth, phát access token, quản lý trạng thái và introspection. |
| **shopping-web** | OAuth Client | Xin access token với grant/resource phù hợp, gọi API. |
| **mobile-app** | Public OAuth Client | Dùng Authorization Code + PKCE (theo profile), không giữ confidential secret như backend. |
| **orders-api** | **Resource Server** | Bảo vệ đơn hàng, scope `orders:read`, `orders:write`. |
| **payments-api** | **Resource Server** | Bảo vệ thanh toán, scope `payments:read`, `payments:refund`. |
| **inventory-api** | **Resource Server** | Bảo vệ quản lý tồn kho, scope `inventory:read`, `inventory:reserve`. |
| **api-gateway** | Edge proxy; *có thể* làm token validation/enforcement | Route request và có thể xác minh token; không tự thay toàn bộ authorization của backend. |
| **orders-api gọi inventory-api** | orders-api đồng thời là **OAuth Client** | Lấy/chuyển tiếp token **được inventory-api chấp nhận** theo trust contract. |
| **message broker** | Không mặc nhiên là OAuth RS trong HTTP flow | Xác thực producer/consumer và quyền topic bằng chính sách riêng. |

### 1.2. Câu hỏi quyết định một service là RS

Đối với từng thành phần, hỏi:

1. Service **cung cấp tài nguyên được bảo vệ** cho Client hay service khác không?
2. Request tới service có trình **OAuth access token** không?
3. Service có **xác minh token hoặc bằng chứng ủy quyền tin cậy** không?
4. Service có **policy audience, scope, subject/client, tenant và object** riêng không?
5. Nếu service chỉ nhận trusted identity context từ gateway, **ai đã xác minh token và bảo vệ tính toàn vẹn của context?**

Nếu một backend chỉ tin proxy headers trong một kiến trúc pre-authentication được bảo vệ, hãy gọi đúng mô hình đó; **không giả định nó tự làm RFC 7662 introspection**.

### 1.3. Định danh nghiệp vụ khác identifier bảo mật

`orders-api` là tên service dễ đọc. Trong AS registration và resource indicator, có thể dùng URI như:

~~~text
https://api.example.test/orders
https://api.example.test/payments
https://api.example.test/inventory
~~~

Audience value có thể là URI hoặc một identifier theo hợp đồng AS–RS. **Không có quy tắc bắt buộc audience luôn bằng service name hoặc luôn bằng hostname**. Quan trọng là định danh **ổn định, không mơ hồ, được AS phát và RS so khớp chính xác**.

## 2. Kiến trúc tổng quan nhiều Resource Server

Giả sử một hệ thống bán hàng dùng một AS và ba RS chính.

~~~mermaid
flowchart LR
    U["Người dùng"] --> W["shopping-web OAuth Client"]
    W -->|"Authorization Code + PKCE"| AS["Authorization Server"]
    AS -->|"Opaque access token"| W
    W -->|"Bearer token O"| G["API Gateway"]
    G --> O["orders-api RS"]
    G --> P["payments-api RS"]
    G --> I["inventory-api RS"]
    O -->|"RFC 7662 introspection"| AS
    P -->|"RFC 7662 introspection"| AS
    I -->|"RFC 7662 introspection"| AS
    O --> DB1[("Orders DB")]
    P --> DB2[("Payments DB")]
    I --> DB3[("Inventory DB")]
~~~

Mũi tên `G → P` và `G → I` thể hiện các **đường route có thể tồn tại**, không có nghĩa token O được phép gọi cả ba. Từng route/RS chỉ nhận token hợp đồng cho phép.

### 2.1. Không có “một lần xác minh, được dùng cho mọi API” mặc định

Một Bearer token do AS phát có thể:

- Chỉ dành cho `orders-api`.
- Chỉ dành cho `payments-api`.
- Được cấp cho **nhiều audiences**, nếu AS và từng RS cùng chấp nhận thiết kế đó.
- Được **đổi (token exchange)** khi orders-api cần gọi inventory-api.
- Có scope hẹp cho mỗi service và subject/client identity phù hợp.

**AS chung là nguồn tin cậy chung, không phải quyền truy cập chung.** Audience/scope xác định đích và hành động; domain authorization xác định quyền trên từng object.

### 2.2. Trường hợp AS dùng token storage tập trung

AS có thể lưu opaque handle trong database/token store:

~~~text
opaque_token_digest -> {
    issuer: auth-prod,
    client_id: shopping-web,
    subject: user-42,
    audience: ["orders-api"],
    scopes: ["orders:read"],
    issued_at: ...,
    expires_at: ...,
    revoked_at: null
}
~~~

Dữ liệu trên là **mô hình logic**; không khẳng định RFC quy định schema database. RS không tự đọc token store nếu kiến trúc dùng introspection; RS gọi AS theo **RFC 7662** để nhận metadata được AS cho phép lộ cho caller.

### 2.3. Phân tách control plane và data plane

- **Control plane:** AS đăng ký Client, định nghĩa resource identifiers, scope catalog, token policy, issue/revoke, introspection client authorization.
- **Data plane:** gateway và RS thực thi request, xác minh token/bằng chứng, thực thi scope và object authorization.
- **Operations/security plane:** TLS, certificate/secret rotation, cache, telemetry, incident response, revocation SLO.

Nhầm ba lớp này thường gây lỗi: chẳng hạn muốn giảm latency mà **tắt kiểm tra tại RS**, hoặc cho gateway tự thêm `X-Role: admin` không bảo vệ.

## 3. Resource Server, Authorization Server và OAuth Client

### 3.1. AS phát token, không tự là Resource Server của mọi API

Authorization Server cung cấp các endpoint OAuth như token endpoint, introspection và revocation. Nó có thể đồng thời cung cấp API riêng và đóng vai RS trong ngữ cảnh khác, nhưng **vai trò AS không đồng nghĩa AS là orders-api hoặc payments-api**.

Đối với opaque token:

~~~text
Client --> AS: xin access token
AS --> Client: opaque token
Client --> orders-api: Authorization: Bearer <token>
orders-api --> AS: POST introspection
AS --> orders-api: active/scope/aud/exp...
orders-api: quyết định route và quyền order
~~~

### 3.2. Một service có thể đồng thời mang hai vai trò

`orders-api` khi nhận request từ shopping-web là **RS**. Nhưng khi `orders-api` gọi `inventory-api`, nó là **OAuth Client của inventory-api**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as shopping-web
    participant O as orders-api RS & OAuth Client
    participant AS as Authorization Server
    participant I as inventory-api RS

    W->>O: Bearer tokenO (aud=orders-api)
    O->>AS: Introspect tokenO với orders-rs credential
    AS-->>O: active=true, aud=orders-api, scope=orders:read
    O->>O: Kiểm tra route + subject + order quyền
    O->>AS: Xin/đổi tokenI cho inventory-api theo policy
    AS-->>O: tokenI (aud=inventory-api, scope=inventory:read)
    O->>I: Bearer tokenI
    I->>AS: Introspect tokenI với inventory-rs credential
    AS-->>I: active=true, aud=inventory-api, scope=inventory:read
    I->>I: Kiểm tra resource/object policy
    I-->>O: Kết quả tồn kho có quyền truy cập
    O-->>W: Đơn hàng + trạng thái nghiệp vụ
~~~

**Quan trọng:** Bước `O → AS xin/đổi tokenI` không phải hành vi tự động của OAuth/Spring Security. Nó yêu cầu một **grant hoặc token exchange được AS hỗ trợ và Client registration phù hợp**. Nếu đơn giản chuyển tiếp tokenO cho inventory-api khi `aud=orders-api`, inventory-api phải từ chối.

### 3.3. Client ID không phải Resource Server audience

Các định danh thường khác nhau:

| Định danh | Ví dụ | Ý nghĩa |
|---|---|---|
| OAuth Client ID | `shopping-web` | Ai đã xin token. |
| RS caller client ID | `orders-rs` | Ai được phép gọi introspection endpoint. |
| Audience | `orders-api` | API/resource mà token được phát cho. |
| Subject | `user-42` | Chủ thể mà token đề cập theo grant. |
| Scope | `orders:read` | Quyền hành động được cấp trong token. |
| Issuer | `https://auth.example.test` | AS nguồn tin cậy theo đăng ký. |
| Tenant | `tenant-a` | Ngữ cảnh phân vùng khách hàng theo ứng dụng. |

Không nhầm `client_id=shopping-web` với bằng chứng token dành cho `orders-api`; không nhầm `orders-rs` với Client đã xin access token.

## 4. Danh mục Resource Server tham gia: tài sản cần quản lý

Một thiết kế nhiều RS nên có **resource inventory** trước khi viết code.

### 4.1. Ví dụ inventory

| RS | Resource identifier được AS hiểu | Audience kỳ vọng (ví dụ) | Scope chính | Độ nhạy dữ liệu |
|---|---|---|---|---|
| **orders-api** | `https://api.example.test/orders` | `orders-api` | `orders:read`, `orders:write`, `orders:cancel` | Đơn hàng, địa chỉ giao hàng. |
| **payments-api** | `https://api.example.test/payments` | `payments-api` | `payments:read`, `payments:charge`, `payments:refund` | Thanh toán, giao dịch. |
| **inventory-api** | `https://api.example.test/inventory` | `inventory-api` | `inventory:read`, `inventory:reserve` | Tồn kho, đặt giữ hàng. |
| **shipping-api** | `https://api.example.test/shipping` | `shipping-api` | `shipping:read`, `shipping:create` | Vận chuyển, địa chỉ. |
| **profile-api** | `https://api.example.test/profile` | `profile-api` | `profile:read`, `profile:update` | Hồ sơ cá nhân. |

Các URI và scope là minh họa, **không phải registry thật**. Khi triển khai, phải xác định:

- Owner và bảo mật dữ liệu của RS.
- AS issuer/tenant/môi trường mà RS tin.
- Token format accepted: opaque introspection hay profile khác.
- Expected audience/resource indicator và allowed scopes.
- Cách xác thực RS khi introspect: `client_secret_basic`, mTLS, `private_key_jwt`...
- Token lifetime/clock skew/cache TTL/revocation policy.
- Các Client được cấp token và grant types cho RS đó.
- Network path gateway ↔ RS và khả năng direct backend access.
- Rate limit, error contract, SLO và owner của incident.

### 4.2. Tại sao cần inventory?

Không có inventory, một API mới có thể:

- Chỉ thêm `scope=read` quá chung và vô tình nhận token từ API khác.
- Dùng chung confidential introspection credential với nhiều RS ngoài ý muốn.
- Dùng `authenticated()` mà không kiểm tra `aud`.
- Chia sẻ positive introspection cache giữa các RS có caller policy khác.
- Trỏ AS staging hoặc issuer không đúng môi trường.
- Tin tưởng `X-User` từ gateway mà không kiểm tra header spoofing.

Inventory là **hợp đồng bảo mật** và nền cho test, observability, onboarding.

### 4.3. Tách resource identifier và URL vận hành

Một RS có thể có nhiều hostname/replicas:

~~~text
Public route:
  https://api.example.test/orders

Internal service:
  http://orders-api.svc.cluster.local

Expected audience:
  orders-api
~~~

Cùng một protected resource có thể chạy trên nhiều instances và nội bộ có URL khác. **Không tự suy audience từ `Host` hoặc `X-Forwarded-Host` không tin cậy**. Audience nên lấy từ cấu hình policy/AS registration, không từ giá trị do Client điều khiển.

## 5. Audience: ranh giới giữa các Resource Server

### 5.1. Vì sao active không đủ?

Một token có thể được AS xác nhận active nhưng dành cho RS khác:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**orders-api phải từ chối** token trên ngay cả khi có `orders:read`. Đây là trường hợp **cross-resource token substitution**: token hợp lệ về trạng thái nhưng không hợp lệ với tài nguyên đang được gọi.

### 5.2. Định dạng audience trong introspection

Theo metadata đã thỏa thuận với AS, `aud` có thể được biểu diễn dưới dạng:

~~~json
{"aud": "orders-api"}
~~~

hoặc:

~~~json
{"aud": ["orders-api"]}
~~~

Một multi-audience response có thể là:

~~~json
{"aud": ["orders-api", "inventory-api"]}
~~~

**RFC 7662 không bắt buộc `aud` có mặt trong mọi response.** Nếu ứng dụng yêu cầu audience để chống token substitution mà AS không cung cấp, cần thỏa thuận AS trả field này hoặc có một **bằng chứng binding tài nguyên đáng tin tương đương**. Không mặc định `active:true` là có audience “mọi API”.

### 5.3. Kiểm tra exact match

Logic đúng:

~~~text
expectedAudience = serverPolicy.requiredAudience

if aud is String:
    accepted = aud == expectedAudience
else if aud is List of Strings:
    accepted = expectedAudience in aud
else:
    accepted = false

if not accepted:
    reject token for this Resource Server
~~~

Đây là mã giả. Khi hiện thực cần kiểm tra kiểu dữ liệu, list không hợp lệ và bảo đảm issuer/AS trust. **Không dùng `contains` trên chuỗi**: `orders-api-staging` chứa `orders-api` nhưng không phải cùng audience.

### 5.4. Scope không thay audience

Giả sử token có `scope=orders:read`, nhưng `aud=payments-api`. Đó vẫn **không phải** token cho orders-api. Ngược lại, `aud=orders-api` nhưng chỉ có `payments:read` cũng không đủ quyền đọc đơn hàng.

Quy tắc:

~~~text
allow =
    active
    AND trustedIssuerAndTokenType
    AND audienceMatchesThisRS
    AND requiredScopeGranted
    AND subjectClientTenantObjectPolicyAllows
    AND senderConstraintSatisfiedIfRequired
~~~

### 5.5. Audience chéo môi trường và multi-tenant

Token của staging không được tự dùng ở production vì:

- Có thể sử dụng **issuer khác**.
- Có thể trùng tên audience nhưng không cùng trust boundary.
- Có thể có `client_id` hoặc tenant labels giống nhau.
- Có thể được AS trả active trong môi trường sai nếu RS nhầm issuer.

Policy nên ràng buộc **trusted issuer + expected audience + environment/tenant context**. Không lấy issuer tùy ý từ request, từ opaque token string hoặc từ `X-Issuer` do Client gửi.

## 6. Resource Indicators (RFC 8707): Client xin token cho API nào?

**RFC 8707 — Resource Indicators for OAuth 2.0** đưa vào tham số `resource` để Client có thể chỉ định protected resource mà nó muốn truy cập. AS dùng tín hiệu này theo policy khi phát access token.

### 6.1. Ví dụ xin token cho orders-api

Một request token endpoint mang tính minh họa (giả định Client đã có authorization/grant hợp lệ):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<CODE_GIA_LAP>&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

**Lưu ý:** Đây chỉ là **các field quan trọng được trích ra** để giải thích `resource`. Authorization Code + PKCE flow thực tế còn có các điều kiện bắt buộc như `code_verifier` khi dùng PKCE; không dùng request rút gọn trên làm mẫu production đầy đủ.

AS có thể phát một **opaque token O** dành cho resource orders theo registry. RS sau đó introspect để nhận audience được AS xác định:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

`resource` trong request và `aud` trong response **không nhất thiết là cùng chuỗi**; AS định nghĩa mapping từ resource indicator tới token audience. **RS kiểm tra audience theo hợp đồng**, không đơn thuần chép `resource` từ Client.

### 6.2. Có thể xin nhiều resources không?

RFC 8707 cho phép mô tả resource indicators và AS có thể xử lý yêu cầu theo policy. Nếu một access token được cấp cho **nhiều tài nguyên**, mọi RS liên quan phải có chính sách chấp nhận rõ.

Rủi ro của token multi-audience:

- Token lộ ở một API có thể bị sử dụng lại ở các API khác trong audience set.
- Phạm vi quyền/lifetime thường khó giữ hẹp.
- Lộ token ở gateway, logs hoặc một service gây blast radius lớn hơn.
- Dễ nhầm scope với nguồn resource cụ thể.

**Ưu tiên token có audience hẹp theo nhu cầu** khi khả thi. Multi-audience là một quyết định thiết kế, không phải feature tự động có ở mọi AS.

### 6.3. Access token không được dùng rộng tùy ý

Nếu Client ban đầu xin token cho orders-api, rồi muốn gọi payments-api, không nên “đổi URL API” và tiếp tục gửi token orders. Cần **xin token mới đúng resource** qua grant phù hợp, hoặc dùng token exchange/delegation nếu AS hỗ trợ.

### 6.4. Token endpoint và introspection endpoint khác nhau

- **Token endpoint:** Client xin access token theo grant.
- **Introspection endpoint:** RS hỏi trạng thái token đã phát.
- **Revocation endpoint:** Client/authorized caller đề nghị AS revoke token theo policy.

Không dùng RFC 7662 introspection để “xin audience mới”. Nó không được thiết kế để biến một token orders thành token payments.

## 7. Scope và quyền của từng RS

Scope thể hiện **quyền được cấp** mà API có thể sử dụng khi authorization. Tên scope thường nên rõ ràng theo domain để tránh nhầm lẫn.

### 7.1. Catalog scope minh họa

| Resource Server | Scope | Ý nghĩa |
|---|---|---|
| orders-api | `orders:read` | Đọc thông tin đơn hàng được phép. |
| orders-api | `orders:cancel` | Yêu cầu hủy đơn khi trạng thái và chủ thể cho phép. |
| payments-api | `payments:read` | Xem trạng thái thanh toán được phép. |
| payments-api | `payments:refund` | Yêu cầu hoàn tiền trong policy nghiệp vụ. |
| inventory-api | `inventory:read` | Đọc tồn kho được phép. |
| inventory-api | `inventory:reserve` | Giữ hàng theo kho/quyền được cấp. |
| profile-api | `profile:update` | Cập nhật hồ sơ của subject được phép. |

Đây là catalog ví dụ, không phải scope tiêu chuẩn của OAuth. AS quyết định scope được cấp dựa trên Client registration, consent, grant, resource và policy.

### 7.2. Scope theo route không thay object policy

Token có `orders:read` vẫn **không** cho user-42 đọc order-123 thuộc user-99/tenant-b nếu quyền dữ liệu không cho phép.

Một kiểm tra đầy đủ thường ở hai tầng:

1. Spring Security route: `hasAuthority("SCOPE_orders:read")`.
2. Domain service: kiểm tra **subject, tenant, order owner, trạng thái order và tác vụ**.

Không coi `orders:read` là quyền đọc toàn bộ dữ liệu của mọi tenant.

### 7.3. Cùng tên scope ở hai RS dễ gây confusion

Nếu cả orders-api và payments-api dùng scope chung `read`, thì một policy sai chỉ check `SCOPE_read` có thể làm nhầm nguồn quyền. **Audience check** vẫn phải là ranh giới chính; việc dùng namespace domain-specific như `orders:read` giúp giảm lỗi cấu hình và dễ audit.

### 7.4. Scope rộng quá mức

Một token có:

~~~text
aud = ["orders-api", "payments-api", "inventory-api"]
scope = "orders:read payments:refund inventory:reserve"
~~~

tạo bề mặt rủi ro lớn. Nếu Client chỉ cần đọc một order, cấp cả refund/reserve làm tăng blast radius khi token lộ. Áp dụng **least privilege**, TTL phù hợp và yêu cầu audience/permission riêng cho thao tác nhạy cảm.

## 8. Không chuyển tiếp Bearer token sai audience

Giả sử shopping-web gọi orders-api bằng Token O:

~~~text
Token O:
    active=true
    aud=["orders-api"]
    scope="orders:read"
~~~

Orders-api cần gọi inventory-api để tra hàng. Hai cách không đúng:

~~~http
GET /api/inventory/sku-1 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <TOKEN_O_DANH_CHO_ORDERS>
~~~

hoặc:

~~~text
inventory-api:
    cùng AS và token active=true -> allow
~~~

**inventory-api phải từ chối**, vì Token O không có audience inventory-api.

### 8.1. Ba chiến lược hợp lệ cần phân biệt

| Chiến lược | Điều kiện | Lưu ý bảo mật |
|---|---|---|
| **Xin token khác cho inventory** | Orders-api có OAuth Client registration/grant phù hợp. | Token I có audience/scopes/expiry hẹp. |
| **Token Exchange RFC 8693** | AS hỗ trợ và cho phép exchange/delegation. | Ràng buộc subject/actor, requested resource, scope và audience. |
| **Chuyển tiếp token vốn hợp lệ cho inventory** | Token ban đầu đã được AS cấp cho inventory (có thể multi-audience) và policy cho phép. | Không tự suy audience; blast radius và propagation cần được đánh giá. |

Không có quy tắc chung rằng mọi service-to-service call phải dùng token exchange. Thiết kế tùy theo **user delegation**, workload identity, AS capabilities và yêu cầu theo dõi actor.

### 8.2. Nguy cơ confused deputy

Một Client không có quyền gọi payments-api có thể lợi dụng orders-api — service có quyền cao hơn — để yêu cầu orders-api thực hiện một tác vụ payments không được phép.

Phòng ngừa:

- Orders-api kiểm tra **quyền của caller** đối với action trước khi gọi downstream.
- Token downstream chỉ chứa quyền cần cho request cụ thể.
- Có actor/subject/delegation semantics khi dùng on-behalf-of.
- Payments-api kiểm tra token đúng audience và scope **của payments**, rồi áp dụng business policy.
- Không để một endpoint chung `POST /proxy` gọi mọi downstream tùy ý với service credential mạnh.

### 8.3. Caller identity và user identity không giống nhau

Khi orders-api gọi inventory-api, có thể cần phân biệt:

~~~text
subject = user-42          // Người dùng mà request đang phục vụ.
actor = orders-api         // Dịch vụ thực hiện cuộc gọi downstream.
client = orders-service    // OAuth Client xin token.
aud = inventory-api
scope = inventory:read
~~~

Cách biểu diễn chính xác `subject`/`actor` phụ thuộc token profile và AS contract. **Không tự gán user-42 vào header `X-User` rồi coi đó là bằng chứng delegated authorization**.


## 9. Resource Server đồng thời là OAuth Client: lời gọi downstream

Khi orders-api nhận request từ shopping-web, nó là **Resource Server**. Khi orders-api cần gọi inventory-api, nó đồng thời đóng vai **OAuth Client** của inventory-api. Hai vai trò dùng **hai ngữ cảnh và chính sách token khác nhau**.

### 9.1. Token gốc không mặc nhiên dùng được downstream

~~~text
shopping-web -> orders-api:
  Token O: aud=["orders-api"], scope="orders:read"

orders-api -> inventory-api:
  Token I: aud=["inventory-api"], scope="inventory:read"
~~~

Nếu orders-api chuyển tiếp Token O như Bearer sang inventory-api khi token đó chỉ có audience orders-api, inventory-api **phải từ chối**. Dùng cùng Authorization Server và cùng người dùng không thay đổi audience.

### 9.2. Ba cách cấp credential downstream

| Cách | Điều kiện | Bảo vệ cần có |
|---|---|---|
| Xin token mới với Client Credentials | Orders-service được AS đăng ký làm confidential Client để gọi inventory. | Token đại diện workload, không tự có quyền user; scope/aud hẹp. |
| Token Exchange theo RFC 8693 | AS hỗ trợ grant và cho phép subject/actor delegation. | Giới hạn resource/scope và policy subject/actor, audit. |
| Forward token multi-audience | Token đã được AS cấp cho cả orders và inventory, và cả hai RS cho phép. | Blast radius lớn hơn, phải đánh giá replay và quyền. |

Không có quy tắc mọi lời gọi service-to-service đều phải dùng token exchange. Lựa chọn phụ thuộc yêu cầu **on-behalf-of user**, workload permissions và AS capabilities.

### 9.3. Ví dụ Token Exchange có resource riêng

Khi AS hỗ trợ RFC 8693 và RFC 8707, một HTTP request minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_SERVICE_OAUTH_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<TOKEN_O>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.test%2Finventory&scope=inventory%3Aread
~~~

Các trường cần hiểu:

- **subject_token:** Token đại diện subject/ủy quyền được trình cho AS.
- **subject_token_type:** Loại token đầu vào.
- **requested_token_type:** Loại token yêu cầu.
- **resource:** Protected resource mong muốn.
- **scope:** Quyền đề nghị; AS không bắt buộc cấp quyền vượt policy.
- **Client authentication:** Orders-service phải được phép thực hiện exchange.

AS có thể phản hồi:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_I>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "inventory:read"
}
~~~

Khi inventory-api introspect token I, metadata có thể mang audience inventory-api, subject và client/actor theo AS contract. **Không tự giả định mọi AS có sẵn RFC 8693 hoặc cùng actor metadata.** Thời gian 180 giây chỉ minh họa.

### 9.4. Confused deputy

Giả sử một Client chỉ có quyền đọc đơn hàng nhưng lợi dụng orders-api để yêu cầu hoàn tiền ở payments-api bằng **service token quyền cao**. Nếu orders-api không kiểm tra quyền caller đối với hành động đó, nó có thể trở thành **confused deputy**.

Phòng vệ nhiều lớp:

1. Orders-api kiểm tra subject/client có quyền yêu cầu action.
2. Token downstream chỉ có resource/scope cần thiết.
3. AS kiểm tra delegation/actor policy.
4. Payments-api kiểm tra audience và scope của chính nó.
5. Payments-api tiếp tục kiểm tra quyền trên payment object, tenant và trạng thái giao dịch.
6. Không có arbitrary proxy endpoint cho phép gọi mọi backend bằng credential mạnh.

### 9.5. Revoke token gốc và token đã exchange

Revoke Token O **không mặc nhiên** làm mọi Token I đã exchange bị revoke. Quan hệ thu hồi token cha–con phụ thuộc grant/session linkage và AS policy. Nếu sản phẩm cần hủy mọi downstream permissions sau logout, cần thiết kế và kiểm thử **revoke propagation**.

## 10. Mỗi Resource Server có một ngữ cảnh introspection riêng

### 10.1. Cùng RFC 7662 endpoint, khác caller identities

Orders-api gọi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_O>&token_type_hint=access_token
~~~

Payments-api gọi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <PAYMENTS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_P>&token_type_hint=access_token
~~~

**Credentials này xác thực Resource Server khi truy vấn introspection**, khác credential Client đã xin token. Trong một triển khai có thể dùng Basic, mTLS hoặc phương thức khác theo AS registration.

### 10.2. AS có thể trả metadata theo quyền caller

Ví dụ Token O có audience orders-api. Orders-rs được AS cho phép introspect:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

Payments-rs có thể nhận response `active:false` hoặc metadata khác tùy AS caller authorization. **Không giả định tất cả introspection callers nhận response giống nhau**. Nếu AS trả `active:true` cho payments-rs nhưng audience chỉ orders-api, payments-api vẫn phải từ chối.

### 10.3. AS introspection caller authorization

Định danh riêng có lợi ích:

| RS caller | Quyền introspection minh họa | Vận hành |
|---|---|---|
| orders-rs | Metadata tokens được phép dùng với orders-api. | Credential/rotation riêng. |
| payments-rs | Metadata phù hợp payments-api, có thể policy chặt hơn. | Tách quyền và audit. |
| inventory-rs | Metadata token dành cho inventory. | Rate-limit và caller identity riêng. |

Việc AS giới hạn theo audience/caller là **một thiết kế cụ thể**, không phải mặc định mọi AS đều hỗ trợ. **RS luôn phải tự enforce expected audience, route scope và quyền object** theo contract.

### 10.4. Ba nhóm kết quả phải phân biệt

| HTTP/Introspection outcome | Ý nghĩa |
|---|---|
| HTTP 200, Boolean `active:true` | Token được AS xác nhận active với caller; tiếp tục kiểm tra RS policy. |
| HTTP 200, Boolean `active:false` | Token inactive theo AS/caller; từ chối. |
| HTTP 401/403 caller, 429/5xx, timeout hoặc malformed JSON | **Không xác minh được** trạng thái mới; fail closed. |

HTTP 401 của AS do orders-rs credential sai **không chứng minh** Token O của user đã bị revoke. Không chuyển mọi lỗi dependency thành `invalid_token` gây refresh storm.

### 10.5. Không nhầm Client ID, subject và RS caller

~~~text
client_id=shopping-web      // OAuth Client đã xin token.
sub=user-42                 // Subject theo grant.
aud=orders-api              // Protected resource mục tiêu.
caller_id=orders-rs          // Identity dùng để introspect token.
issuer=auth-production       // AS nguồn tin cậy.
~~~

Trong hệ thống nhiều RS, giữ các định danh tách bạch là cách ngăn lỗi **identity confusion**. Không lấy `client_id` để thay audience hoặc gán `ROLE_ADMIN` từ một user-facing subject string.

## 11. Cache introspection và revocation khi nhiều RS tham gia

### 11.1. Mỗi RS có thể thấy token ở thời điểm khác nhau

Khi AS cấp một token cho nhiều audiences và các RS cache introspection metadata, mỗi RS có thể có **độ mới dữ liệu khác nhau**.

~~~text
10:00:00  orders-api introspect Token M -> active=true; cache 30s.
10:00:04  inventory-api introspect Token M -> active=true; cache 20s.
10:00:10  AS revoke Token M.
10:00:25  inventory-api cần introspect lại -> active=false.
10:00:30  orders-api cần introspect lại -> active=false.
~~~

Timeline chỉ minh họa; AS replica lag, invalidation events, request in-flight và sự cố mạng có thể làm độ trễ khác. **Revoke tại AS không đồng nghĩa mọi RS đã dừng nhận token trong cùng mili-giây.**

### 11.2. TTL bị giới hạn bởi thời hạn token

\[
TTL_{effective}=\max(0,\min(TTL_{approved},exp-now))
\]

Nếu `exp` không có (RFC 7662 cho phép metadata tùy chọn), positive cache vẫn cần TTL hữu hạn theo policy. Cache hit vẫn phải kiểm tra:

- Trusted issuer và **RS caller** tương ứng.
- Expected audience của RS này.
- Scope cho route hiện tại.
- Token type/expiry/sender binding khi được yêu cầu.
- Subject/tenant/object access hiện hành.

Không kéo dài cached `active:true` sau `exp` hoặc quá TTL chỉ vì AS đang down.

### 11.3. Cache namespace theo trust boundary

Một cache key khái niệm:

~~~text
namespace = {
    trustedIssuerId,
    resourceServerId,
    introspectionCallerId,
    tenantContext,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(cacheSecret, encode(namespace, rawOpaqueToken))
value = {trustedMetadata, checkedAt, expiresAt}
~~~

AS có thể trả **metadata khác theo caller**, vì vậy không dùng entry của orders-rs để cấp quyền tại payments-rs nếu caller policy khác. HMAC secret cần quản lý an toàn, và không đưa raw token vào key hiển thị trong logs/APM/metric labels.

### 11.4. Negative cache

Kết quả `active:false` hợp lệ có thể được cache ngắn theo AS policy. Nhưng:

- Không lưu HTTP 401 caller, 429/5xx, timeout hay TLS errors thành `active:false`.
- Negative TTL quá dài có thể từ chối token mới khi AS replica bị trễ.
- Negative entries cũng cần caller/issuer/tenant namespace.

### 11.5. Revocation token gốc và token đã exchange

~~~text
Token O (aud=orders-api)
    |
    +-- AS exchange --> Token I (aud=inventory-api)
~~~

Nếu Token O bị revoke, Token I có tự bị revoke hay không phụ thuộc **AS grant linkage và token exchange policy**. Không suy tự động. Với luồng on-behalf-of, cần xác định:

1. Token I có được ràng buộc với grant/user session của O không?
2. Khi logout/revoke, AS đánh dấu inactive những token nào?
3. Invalidation events đến đúng RS caches không?
4. Nếu AS không sẵn sàng, RS xử lý cache miss như thế nào?
5. SLO đo từ revoke commit đến **tất cả RS cần thiết** từ chối token?

### 11.6. AS outage ở hệ thống nhiều RS

| Điều kiện | orders-api | payments-api | inventory-api |
|---|---|---|---|
| AS down, Token O chỉ dành orders, orders cache còn TTL | Có thể dùng cached metadata rồi check policy. | Vẫn từ chối sai aud; không dùng cache orders. | Vẫn từ chối sai aud. |
| AS down, token mới chưa từng introspect | Fail closed. | Fail closed. | Fail closed. |
| AS down, cache hết hạn | Fail closed. | Fail closed. | Fail closed. |
| AS caller credential của payments-rs bị revoke | Không tự ảnh hưởng token state orders. | Không introspect được, fail closed nếu không có evidence còn hạn. | Không suy token inactive. |

**Không chuyển Request đến RS khác chỉ vì RS đó đang có cache token**. Khả năng phục vụ và quyền tài nguyên là hai vấn đề khác nhau.

## 12. API Gateway, Service Mesh và backend: ai xác thực?

### 12.1. Gateway có thể là điểm enforcement chung

Một gateway có thể introspect token trước khi route:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer access token"| G["Gateway: optional token validation"]
    G --> O["orders-api"]
    G --> P["payments-api"]
    G --> I["inventory-api"]
    G -->|"RFC 7662"| AS["Authorization Server"]
~~~

Có hai kiến trúc thường gặp:

| Kiến trúc | Backend xác minh bằng cách nào? | Rủi ro |
|---|---|---|
| **Each RS validates Bearer** | Backend nhận token và tự introspect/validate theo expected aud. | Tốn thêm HTTP calls nhưng trust boundary cụ thể. |
| **Gateway pre-authentication** | Gateway validate và chuyển **trusted internal assertion** cho backend. | Forged headers, stale claims, gateway bypass nếu kênh không bảo vệ. |

Không có quy tắc gateway bắt buộc phải là RS hoặc RS bắt buộc introspect lại sau gateway. Quyết định phải được **vẽ rõ**, có kiểm chứng trust boundary, audience và authorization ở backend.

### 12.2. `X-User` và `X-Scope` do Client gửi không đáng tin

~~~http
GET /api/payments/789 HTTP/1.1
Host: api.example.test
X-User: admin
X-Scope: payments:refund
X-Audience: payments-api
~~~

Attacker có thể gửi các headers này. Nếu backend tin trực tiếp, nó có thể tạo authentication bypass. Kiến trúc pre-authentication cần:

- Strip identity headers từ inbound Client tại trusted ingress.
- Chỉ tạo assertion sau khi gateway đã xác minh token và policy.
- Bảo đảm integrity qua mTLS, signed assertion hoặc kênh đã được xác thực.
- Chặn backend direct access không đi qua trusted path.
- Ràng buộc assertion đúng audience/backend, thời hạn và subject/actor.
- Domain service vẫn kiểm tra quyền object/tenant.

### 12.3. mTLS workload không tự là user delegation

Service mesh có thể xác minh `orders-service` qua mTLS. Điều đó chứng minh workload/network identity nhưng **không chứng minh user-42 có quyền hoàn tiền**.

Một downstream request có thể cần cả:

~~~text
Workload identity: orders-service (mTLS)
OAuth token: sub=user-42, aud=payments-api, scope=payments:read
Domain policy: user-42 được xem payment-789?
~~~

Không thay OAuth audience/scope bằng việc gọi từ “mạng nội bộ tin cậy”.

### 12.4. Multiple Authorization headers

Nếu gateway thêm một header Authorization trong khi Client đã gửi Bearer, các HTTP stacks có thể xử lý duplicate headers khác nhau:

~~~http
Authorization: Bearer <TOKEN_O>
Authorization: Basic <PROXY_CREDENTIAL>
~~~

Nên có **một hợp đồng header rõ**, phát hiện và reject ambiguity trước khi các tầng parse theo cách khác nhau. Không tự chọn “header có Bearer gần cuối” hoặc strip scheme rồi thử introspect tất cả.

### 12.5. Direct backend bypass

Một URL nội bộ như `http://orders-api.svc.cluster.local` có thể bỏ qua gateway. Nếu backend không tự xác thực mà tin headers chưa bảo vệ, đây là cửa vào nghiêm trọng.

Cần network policy, service identity và authentication checks (hoặc trusted assertion validation) cho đường trực tiếp. Test từ environment có khả năng gọi backend mà không qua gateway để bảo đảm không thể giả quyền.

## 13. Resource Server registrations và luồng quản trị

Một RS mới không chỉ là một route mới trong API Gateway. Nó là **một tài nguyên bảo mật** cần owner/AS policy/credentials/tests.

### 13.1. Checklist registration với Authorization Server

1. Định danh RS và resource URI theo RFC 8707 nếu AS hỗ trợ.
2. Xác định expected audience và cách AS phát `aud` trong introspection metadata.
3. Định nghĩa scope catalog theo endpoint/action.
4. Xác định OAuth Clients được quyền xin token cho RS; grant types/consent.
5. Đăng ký introspection caller credentials cho RS.
6. Giới hạn caller được introspect loại token/resource nào theo AS capability.
7. Xác định token lifetime, revocation semantics, sender binding (DPoP/mTLS) nếu có.
8. Phân tách issuer/tenants/environments; không dùng staging secrets ở production.
9. Quyết định cache TTL/negative cache/invalidation và security SLO.
10. Xây dựng acceptance tests với Token O của RS khác và token đúng RS.

### 13.2. Ma trận cấp quyền Client–Resource

| OAuth Client | orders-api | payments-api | inventory-api |
|---|---|---|---|
| shopping-web | `orders:read`, quyền user tương ứng. | Không mặc định; chỉ khi được AS cấp theo flow/consent. | Không mặc định. |
| mobile-app | `orders:read` nếu AS cấp. | `payments:read` nếu AS cấp. | Không mặc định. |
| orders-service workload | Có thể gọi API của chính mình theo contract riêng. | Không tự được `payments:refund`. | `inventory:read` theo Client Credentials/exchange policy. |
| finance-worker | Không mặc định. | `payments:read`/refund theo least privilege và nghiệp vụ. | Không mặc định. |

Bảng là **ví dụ thiết kế**, không phải ACL thực tế. AS không nên cho tất cả Clients xin mọi resource/scope chỉ vì chúng cùng tenant.

### 13.3. Phân tách production và staging

Production RS phải chấp nhận **trusted production AS issuer** và expected audiences đã được cấu hình. Dù AS staging cũng trả `active:true` cho token staging, production RS không được lấy kết quả đó làm bằng chứng nếu issuer/tenant trust không cho phép.

Với opaque token, **không đoán issuer từ hình dạng token string**. Chọn AS đáng tin dựa trên server config, route hoặc trusted tenant context, không theo `X-Issuer` tự khai.

### 13.4. Bản đồ ownership

- **Identity/AS team:** resource registration, Client grants, token issuance/revocation, introspection endpoint/caller policy.
- **RS/API team:** expected audience, scope/route/object rules, caching và error handling.
- **Gateway/platform:** routing, mTLS, header hygiene, backend reachability và observability.
- **Security:** threat model, incident response, token/secret leakage và revocation SLO.
- **SRE:** AS high availability, retry/breaker capacity và regional failure recovery.

Mỗi RS cần một owner rõ để ứng phó khi sai audience, introspection caller 401 hoặc cache stale.

## 14. Spring Security Resource Server: cấu hình riêng cho từng API

### 14.1. Hai ứng dụng, hai expected audiences

Một dự án Spring Boot Servlet có thể cấu hình **orders-api**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
security:
  expected-audience: orders-api
~~~

Ứng dụng **payments-api**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: payments-rs
          client-secret: ${PAYMENTS_RS_INTROSPECTION_SECRET}
security:
  expected-audience: payments-api
~~~

Cùng AS URI nhưng **introspection callers khác nhau**. `security.expected-audience` là **custom property**: Spring Boot **không tự thực thi** kiểm tra audience chỉ vì property tồn tại. Secret phải được inject từ secret manager; không lưu plaintext trong repository, trace hoặc image.

### 14.2. AudienceCheckingIntrospector dùng chung giữa các RS

Có thể dùng một decorator của `OpaqueTokenIntrospector` để xử lý issuer/audience policy sau khi implementation chuẩn đã xác minh opaque token.

~~~java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException(
                "Expected resource server audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean accepted = false;

        if (aud instanceof String) {
            accepted = expectedAudience.equals(aud);
        } else if (aud instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) aud;
            accepted = !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        }

        if (!accepted) {
            throw new BadOpaqueTokenException(
                "Token audience is not accepted by this resource server");
        }
        return principal;
    }
}
~~~

**Điểm quan trọng:**

- Decorator chỉ dùng `aud` từ **principal đã được introspector tin cậy tạo ra**, không từ Client header.
- So sánh **exact string**, không dùng `contains` trên một chuỗi audience.
- Audience thiếu/sai kiểu bị từ chối theo policy minh họa.
- Trong production cần xác minh issuer/AS trust, token type, expiry, sender-binding profile, scope và tenant context.
- Mỗi ứng dụng inject expected audience từ **server-side config** riêng.
- `BadOpaqueTokenException` phải đi đúng authentication failure path; kiểm thử response 401 theo version.

### 14.3. Không gây bean dependency cycle

Một lỗi wiring thường gặp là:

~~~java
// ANTIPATTERN: Bean kiểu này dễ tự inject chính nó.
@Bean
OpaqueTokenIntrospector introspector(OpaqueTokenIntrospector delegate) {
    return new AudienceCheckingIntrospector(delegate, "orders-api");
}
~~~

Nếu Spring chỉ thấy cùng một bean `OpaqueTokenIntrospector` đang được tạo, cấu hình có thể tạo **circular dependency** hoặc bean ambiguity.

Mẫu wiring an toàn về nguyên tắc:

~~~text
trustedDelegate = framework-provided RFC7662 introspector
                configured with URI + RS caller credentials

audienceChecked = new AudienceCheckingIntrospector(
    trustedDelegate, expectedAudience)

SecurityFilterChain uses audienceChecked.
~~~

Cần dựng delegate bằng implementation/constructor/builder **đúng Spring Security version**. Có thể dùng `@Qualifier` khi có nhiều introspector beans; **không phụ thuộc vào tên bean tự suy**. Đừng tự gọi RestClient HTTP lại chỉ để thực thi audience check nếu decorator đáp ứng yêu cầu.

### 14.4. SecurityFilterChain orders-api

**Vị trí trong pipeline:** Ở Spring Security Servlet Resource Server, `BearerTokenAuthenticationFilter` phối hợp với `BearerTokenResolver` để lấy credential từ `Authorization: Bearer ...`; `OpaqueTokenIntrospector` sau đó xác minh opaque token qua AS. Các RS có thể dùng cùng loại filter/framework nhưng phải có **expected audience, scope, caller credential và domain policy riêng**. Bộ lọc chỉ nhận Bearer header không thể tự chứng minh token thuộc orders-api; vẫn cần audience check.


~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector audienceChecked) throws Exception {

    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders:cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(audienceChecked)));

    return http.build();
}
~~~

Đây là **đoạn cấu hình minh họa cho ứng dụng orders-api**, không cần copy vào payments-api rồi chỉ sửa URL. Payments-api phải có **own scopes, policy, audience và credentials**.

Lưu ý `csrf.disable()` chỉ phù hợp với API thuần Bearer **không dựa vào cookie/session được browser tự gửi**. Với BFF/hybrid app cần threat model CSRF riêng.

### 14.5. SecurityFilterChain payments-api theo domain riêng

Bảng chính sách minh họa:

| Route | Required authority | Domain authorization |
|---|---|---|
| `GET /api/payments/{id}` | `SCOPE_payments:read` | Subject/client được phép xem payment ID. |
| `POST /api/payments/{id}/refund` | `SCOPE_payments:refund` | Quyền refund, trạng thái transaction, hạn mức và audit. |
| `GET /api/orders/{id}` tại payments-api | Không thuộc API | `denyAll` hoặc route không tồn tại. |

**Không để payments-api dùng `SCOPE_orders:read` thay vì `SCOPE_payments:read`**, hoặc để `anyRequest().authenticated()` mở route không có policy.

### 14.6. Outbound client của orders-api không phải inbound RS config

Khi orders-api gọi inventory-api, nó cần OAuth Client registration và HTTP client hỗ trợ token acquisition/exchange nếu AS cho phép. **Đừng dùng RS introspection secret làm Bearer access token downstream**. RS secret chỉ xác thực orders-rs khi gọi AS introspection.

### 14.7. Servlet và Reactive

Code ở đây minh họa Servlet `OpaqueTokenIntrospector`. Với Spring WebFlux, dùng `ReactiveOpaqueTokenIntrospector` và reactive security configuration tương ứng. Không chạy blocking introspection trên Reactor event loop; resilience/timeout/cache vẫn cần thiết nhưng implementation khác.

## 15. Những tình huống kiến trúc nhiều RS

### 15.1. Một Client gọi hai API độc lập

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api RS
    participant P as payments-api RS

    C->>AS: Xin access token cho orders resource
    AS-->>C: Token O (aud orders-api)
    C->>O: Bearer Token O
    O->>AS: Introspect với orders-rs credential
    AS-->>O: active=true aud orders-api
    O-->>C: Order data (sau policy)

    C->>AS: Xin access token cho payments resource
    AS-->>C: Token P (aud payments-api)
    C->>P: Bearer Token P
    P->>AS: Introspect với payments-rs credential
    AS-->>P: active=true aud payments-api
    P-->>C: Payment data (sau policy)
~~~

AS có thể dùng resource indicators/scope để phát token hẹp. Dù cùng subject, Token O và P có thể có lifetime, scope và revocation state khác nhau.

### 15.2. Client chuyển Token P sang orders-api

Request:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_P_DANH_CHO_PAYMENTS>
~~~

AS có thể trả `active:true` vì Token P còn hạn. Orders-api phải từ chối vì `aud=payments-api`. Nếu implementation chỉ check active và `authenticated()`, đây là cross-resource substitution.

### 15.3. Payment action gọi inventory-api

Một nghiệp vụ refund có thể kéo theo cập nhật kho. Payments-api khi gọi inventory-api cần một **token inventory audience** theo service-client/delegation policy. Inventory-api không nhận Token P chỉ vì request khởi đầu từ payments-api.

### 15.4. Truy cập API nhờ token multi-audience

AS có thể cấp:

~~~json
{
  "active": true,
  "aud": ["orders-api", "inventory-api"],
  "scope": "orders:read inventory:read",
  "sub": "user-42"
}
~~~

Hai RS có thể nhận cùng token nếu policy cho phép. Nhưng tổ chức phải cân nhắc:

- Token lộ ở một service có thể replay ở service còn lại.
- Scope cần được hạn chế cho từng resource.
- Token expiry và revocation tác động nhiều RS.
- Cache/introspection caller không được trộn.
- Logging/telemetry ở bất kỳ service nào cũng có thể phơi nhiễm credential cho nhiều API.

### 15.5. API Gateway chỉ xác thực rồi backend bỏ quyền object

Nếu gateway xác minh Token O và gắn `X-User=user-42`, backend vẫn phải kiểm tra **order ID thuộc quyền user-42**. Nếu backend tự tin header không ký từ một đường direct access, attacker có thể giả subject.

### 15.6. AS token store gặp lỗi

Một RS có cached metadata còn TTL, RS khác cache miss. RS có cache có thể tiếp tục trong ràng buộc đã phê duyệt; RS cache miss phải **fail closed**. Không nhờ gateway lấy một principal cũ của RS khác để cấp quyền khi AS down.

## 16. Ma trận kiểm thử nhiều Resource Server

Ma trận dưới đây là **các điều kiện bảo mật cần chứng minh**, không khẳng định tất cả lỗi đều được Spring Security xử lý sẵn khi chưa cấu hình.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **M01** | Token O active, aud=orders-api, scope=orders:read tới orders. | Qua token/aud/scope, còn object policy. |
| **M02** | Token O tới payments-api. | Payments từ chối wrong audience. |
| **M03** | Token P active, aud=payments-api tới orders-api. | Orders từ chối. |
| **M04** | Token O `active:false`. | RS từ chối token. |
| **M05** | Token O active, thiếu `aud` trong AS response. | Reject nếu audience là required contract. |
| **M06** | `aud=orders-api-staging` tới production orders. | Không prefix-match. |
| **M07** | `aud=["orders-api","inventory-api"]`. | Mỗi RS chỉ nhận nếu AS/RS policy cho phép, scope riêng. |
| **M08** | `aud` dạng integer/object. | Reject metadata sai hợp đồng. |
| **M09** | Token có scope orders:read nhưng aud payments. | Orders vẫn từ chối. |
| **M10** | Token đúng aud orders nhưng scope payments:read. | Không cấp orders:read. |
| **M11** | Token đúng aud, scope orders:read:any. | Không substring-match orders:read. |
| **M12** | Token đúng aud/scope nhưng object khác tenant. | Domain policy deny 403/404. |
| **M13** | Token hết hạn dù AS cache active trước đó. | RS từ chối sau exp. |
| **M14** | Token revoked khi RS positive cache còn TTL. | Đo revocation SLO/invalidation, không kéo dài quá TTL. |
| **M15** | AS down và cache miss. | Fail closed, không fake principal. |
| **M16** | AS down và cached token đã expired. | Fail closed, không stale-if-error mặc định. |
| **M17** | AS HTTP 401 caller credential sai. | Dependency error, không tự coi user token inactive. |
| **M18** | AS HTTP 429/500/503. | Bounded retry nếu phù hợp, fail closed. |
| **M19** | AS trả `active:"true"` string. | Reject schema, không ép thành Boolean true. |
| **M20** | Client xin resource=orders nhưng token aud=payments. | RS check AS metadata, không tin requested resource. |
| **M21** | Client xin scope payments:refund không được đăng ký. | AS không cấp vượt grant/resource policy. |
| **M22** | Client dùng Token O gửi inventory không có aud inventory. | Inventory từ chối. |
| **M23** | Orders dùng Client Credentials xin Token I inventory. | Inventory chấp nhận chỉ khi correct aud/scope/workload policy. |
| **M24** | Token Exchange từ Token O sang Token I theo policy. | AS validate subject/actor, resource, scope; inventory validate Token I. |
| **M25** | AS không hỗ trợ RFC 8693. | Không đoán grant tự có; flow phải được thiết kế khác. |
| **M26** | Token Exchange xin scope cao hơn được phép. | AS deny theo policy. |
| **M27** | User thiếu quyền nhưng orders-service có token mạnh. | Chặn confused deputy. |
| **M28** | Revoke Token O nhưng Token I vẫn active theo AS policy. | Thực hiện/kiểm thử descendant revocation contract, không suy tự động. |
| **M29** | Refresh token được gửi đến inventory như Bearer API token. | Không chấp nhận. |
| **M30** | Orders dùng credential introspection RS làm downstream Bearer. | Không chấp nhận; credentials khác mục đích. |
| **M31** | Orders-rs hỏi introspect Token P. | Không suy active cho orders; caller policy và aud check. |
| **M32** | Payments-rs cache dùng metadata orders-rs. | Chặn cross-caller cache contamination. |
| **M33** | Token issuer staging tới production. | Reject theo issuer/environment policy. |
| **M34** | Client tự gửi `X-Issuer` để chọn AS. | Không dùng URL/issuer không tin. |
| **M35** | Client tự gửi `X-Audience` thành orders-api. | Không thay expected audience. |
| **M36** | Client tự gửi `X-User=admin` qua gateway. | Strip/spoof protection, backend không tin header tự khai. |
| **M37** | Backend bị gọi trực tiếp bỏ qua gateway. | Không bypass authentication/policy. |
| **M38** | Gateway có token validation nhưng backend bỏ object policy. | Test phát hiện unauthorized object access. |
| **M39** | Service mesh mTLS nhưng không có delegated user token. | Không tự cấp user-specific permissions. |
| **M40** | DPoP-bound token được gửi không có proof. | Từ chối theo sender-binding profile. |
| **M41** | mTLS-bound token dùng sai certificate. | Từ chối binding. |
| **M42** | Multi-audience token bị rò trong orders logs. | Incident đánh giá khả năng replay tại mọi RS audience. |
| **M43** | AS revoke Token M ở 2 RS caches thời điểm khác. | Đo max revocation propagation lag. |
| **M44** | One RS changes policy version, cache cũ còn. | Revalidate/invalidate đúng policy. |
| **M45** | RS Secret rotate chỉ ở một pod. | Pod lỗi introspection fail closed; phân loại AS caller 401. |
| **M46** | Gateway thêm Authorization header thứ hai. | Reject ambiguous header handling. |
| **M47** | Một RS trỏ nhầm AS token endpoint. | Không nhận schema khác introspection. |
| **M48** | Public health route khi AS down. | Public policy hoạt động, protected routes vẫn deny thiếu evidence. |
| **M49** | Service cập nhật scope catalog nhưng AS chưa cấp. | Không tự map scope mới thành quyền. |
| **M50** | RS mới được thêm nhưng token cũ không có audience mới. | RS mới từ chối, không tự chấp nhận cùng AS. |
| **M51** | JWT access token được gửi vào opaque-only RS. | Xử lý theo token contract, không tự chọn decoder bằng dấu chấm. |
| **M52** | Token opaque case bị proxy lowercase. | Token khác đi; regression test phát hiện. |
| **M53** | Introspection cache key chứa raw token trong metrics. | Redaction/security test phát hiện. |
| **M54** | Resource identifier có nhiều URLs/aliases. | AS–RS mapping rõ, không suy audience từ Host giả. |
| **M55** | Token multi-audience có scope payments:refund và orders:read. | Mỗi RS enforce audience+scope+domain, đánh giá blast radius. |
| **M56** | orders-service gọi inventory bằng user-delegated token không có actor policy. | AS/RS từ chối nếu delegation contract yêu cầu actor. |
| **M57** | AS failover sang replica chưa nhận revoke. | Consistency test đo lag và không chấp nhận quá SLO. |
| **M58** | HTTP Basic caller secret của payments-rs bị lộ. | Rotate/revoke caller credential, đánh giá AS logs và tokens liên quan. |
| **M59** | MockMvc `opaqueToken()` pass nhưng AS URI sai. | AS-stub HTTP integration riêng phát hiện. |
| **M60** | Spring Security bean decorator chưa được filter chain dùng. | Integration test phát hiện wrong-audience token được qua. |


## 17. Kiểm thử end-to-end các Resource Server

### 17.1. Bốn lớp test

| Tầng | Điều cần chứng minh | Điều chưa chứng minh |
|---|---|---|
| **Unit policy** | Audience exact match, scope mapping, token type, tenant/object policy. | HTTP AS và gateway thực. |
| **AS stub / introspector integration** | RFC 7662 POST, RS caller credentials, active/false/errors/schema. | Route và filter chain có dùng đúng introspector chưa. |
| **Spring Security filter integration** | Bearer extraction, audience decorator, 401/403, no Basic bypass. | Reverse proxy production parse headers ra sao. |
| **Multi-service staging e2e** | Client → gateway → orders → inventory và Token O/I. | Không thay security threat model/production monitoring. |

Một test orders-api trả 200 **không chứng minh** payments-api sẽ từ chối token orders.

### 17.2. AS stub hỗ trợ nhiều RS callers

~~~text
Token O: active=true, aud=["orders-api"], scope="orders:read"
Token P: active=true, aud=["payments-api"], scope="payments:read"
Token I: active=true, aud=["inventory-api"], scope="inventory:read"
Token X: active=false

Introspection caller identities:
  orders-rs, payments-rs, inventory-rs
~~~

Test AS stub nên phân biệt credentials của các RS callers và có biến thể response `active:true` nhưng **sai audience**, để chứng minh chính RS có audience validator độc lập với AS.

### 17.3. Kịch bản quan trọng

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test client
    participant O as orders-api
    participant P as payments-api
    participant I as inventory-api
    participant AS as AS stub

    T->>O: Bearer Token O
    O->>AS: Introspect Token O as orders-rs
    AS-->>O: active=true aud=orders-api
    O-->>T: Order response nếu domain policy đạt

    T->>P: Bearer Token O
    P->>AS: Introspect Token O as payments-rs
    AS-->>P: active=true aud=orders-api (test variant)
    P-->>T: Reject wrong audience

    T->>I: Bearer Token I
    I->>AS: Introspect Token I as inventory-rs
    AS-->>I: active=true aud=inventory-api
    I-->>T: Inventory response nếu domain policy đạt
~~~

**AS không bắt buộc trả cùng metadata cho mọi caller**; trong test có chủ đích cho `active:true` để xác minh RS không chỉ dựa vào trạng thái token.

### 17.4. MockMvc helper không phải HTTP introspection test

Trong Spring Security Test, helper `opaqueToken()` có thể tạo Authentication giả:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

Helper hữu ích để kiểm tra route policy, nhưng có thể **không trích Bearer header và không gọi AS qua HTTP**. Phải có integration test thật gửi `Authorization: Bearer <TEST_TOKEN>` qua filter chain với AS stub để chứng minh introspection caller, audience decorator và HTTP exception handling hoạt động.

### 17.5. Token Exchange integration tests

Kịch bản thành công:

1. Token O chỉ dành cho orders-api; inventory-api từ chối Token O.
2. Orders-service có Client registration được AS cho phép exchange.
3. AS phát Token I cho inventory-api, scope inventory:read.
4. Inventory-api introspect Token I và kiểm tra warehouse/tenant policy.
5. Token I không bị trả cho frontend hoặc ghi vào logs.
6. Token O bị revoke: kiểm thử descendant token revocation theo AS contract.

Kịch bản lỗi: exchange bị AS từ chối do scope/resource không được phép, hoặc AS không hỗ trợ RFC 8693. **Không tự fallback chuyển tiếp Token O** để “tiếp tục hoạt động”.

### 17.6. Multi-audience tests

Nếu Token M có audience orders + inventory:

- Orders-api chấp nhận chỉ khi đủ `orders:read`.
- Inventory-api chấp nhận chỉ khi đủ `inventory:read`.
- Payments-api từ chối vì sai audience.
- Mỗi RS vẫn kiểm tra quyền object/tenant.
- Sau revoke, đo propagation lag của **tất cả RS nhận Token M**.
- Cache của orders-rs không được tự chia sẻ làm bằng chứng cho inventory-rs.

### 17.7. Error handling tests

| Trạng thái | Kỳ vọng |
|---|---|
| Không có Bearer trên protected route | Thường 401 Bearer challenge. |
| Basic gửi tới Bearer-only route | Không coi Basic là Bearer; 401 nếu Basic disabled. |
| Bearer malformed | Không cấp quyền, parser/entry point xử lý. |
| AS trả active:false | 401 invalid_token. |
| Token active đúng audience, thiếu scope | 403 insufficient_scope. |
| AS HTTP 401 caller, 429/5xx, timeout | Fail closed, không kết luận token inactive; có thể 503 theo API contract. |

### 17.8. Assertions quan trọng

Không chỉ assert status cuối cùng; kiểm tra số lần AS stub nhận POST, caller Basic/mTLS identity, token form, absence of domain service calls khi deny, audience exact match, cache TTL, revoke lag và không lộ credentials trong tracing.

## 18. Case study: shopping-web gọi orders-api và payments-api

### 18.1. Bối cảnh

Website hiển thị đơn hàng và tình trạng thanh toán. Orders-api cần `aud=orders-api`, `orders:read`; Payments-api cần `aud=payments-api`, `payments:read`.

### 18.2. Luồng đúng

~~~text
shopping-web:
  Xin Token O cho orders-api.
  Xin Token P cho payments-api.

GET /api/orders/123:
  Authorization: Bearer TokenO

GET /api/payments/789:
  Authorization: Bearer TokenP
~~~

Cả hai RS introspect bằng caller identities riêng, kiểm tra đúng aud/scope và domain object policy.

### 18.3. Lỗi interceptor dùng token cuối cùng

Một frontend HTTP interceptor lưu token vừa được cấp vào biến global và gắn Token P cho **mọi API**:

~~~text
Shared accessToken variable now holds Token P.

GET /api/orders/123:
    Authorization: Bearer TokenP
~~~

Nếu orders-api chỉ check `active:true`, token sai audience có thể bị chấp nhận. Nếu validator đúng, orders-api từ chối. Frontend cần quản lý token **theo resource/issuer/subject context**, không gửi cùng một Bearer credential tới mọi hostname.

### 18.4. Kết luận

**Cùng user và cùng AS không phải lý do tái sử dụng token giữa các RS.** Audience, scope, expiry, token type và resource policy vẫn được đánh giá riêng.

## 19. Case study: orders-service gọi inventory-api thay mặt người dùng

### 19.1. Đầu vào

User-42 gọi orders-api để xem Order 123 cùng tình trạng tồn kho. Token O của frontend:

~~~text
active=true
aud=["orders-api"]
scope="orders:read"
sub="user-42"
~~~

Orders-api đã xác minh Token O và quyền trên Order 123. Nó cần gọi inventory-api, nơi yêu cầu `aud=inventory-api`, `inventory:read`.

### 19.2. Luồng an toàn

1. Orders-api introspect Token O bằng credentials `orders-rs`.
2. Orders-api kiểm tra audience orders, scope orders:read và user/tenant/order policy.
3. Orders-service xin Token I theo Client Credentials hoặc Token Exchange được AS cho phép.
4. AS cấp Token I với audience inventory và phạm vi quyền cần thiết.
5. Orders-service gửi Token I qua kênh bảo mật đến inventory-api.
6. Inventory-api introspect Token I bằng credentials `inventory-rs`.
7. Inventory-api kiểm tra audience/scope, sender proof nếu được yêu cầu và quyền warehouse/SKU.
8. Inventory-api trả dữ liệu cần thiết; orders-api không trả Token I về frontend.

### 19.3. Lỗi confused deputy

Orders-service có quyền `inventory:reserve` do chạy một nghiệp vụ khác. Nếu user chỉ có quyền đọc đơn nhưng API cho phép họ kích hoạt reserve qua orders-service mà không kiểm tra action, user có thể gián tiếp sử dụng quyền service.

Phòng ngừa bằng policy ở **orders-api trước outbound call** và **inventory-api sau inbound call**, đồng thời giới hạn token downstream.

### 19.4. Thiếu actor identity

Một service token kiểu Client Credentials biểu diễn workload `orders-service`, không tự biểu diễn user-42. Nếu inventory-api cần quyền theo user, phải có delegation/on-behalf-of contract đáng tin. **Không tự gửi `X-User: user-42` rồi coi là proof**.

### 19.5. Revoke propagation

Khi user bị thu hồi quyền, kiểm tra domain authorization ở orders-api; nếu Token I đã exchange, cần biết AS ràng buộc revocation cha–con ra sao. Nếu token I tồn tại lâu hơn quyền người dùng mà AS không invalidate, phải có policy bổ sung để ngăn stale delegated rights.

## 20. Case study: onboarding returns-api làm Resource Server mới

### 20.1. Resource registration

Một team bổ sung `returns-api` để quản lý yêu cầu trả hàng.

| Trường | Giá trị mẫu |
|---|---|
| RS identity | `returns-api` |
| Resource indicator | `https://api.example.test/returns` |
| Expected audience | `returns-api` |
| Scope | `returns:read`, `returns:create`, `returns:approve` |
| Introspection caller | `returns-rs`, credential riêng |
| Trusted AS | Production issuer đã đăng ký |
| Object authorization | Tenant, order owner, return eligibility, approver permissions |
| Downstream calls | Xin/đổi token đúng audience orders/payments nếu cần |
| Cache/revocation | TTL, invalidation, security SLO theo độ nhạy |
| Owners | Returns API, Identity, SRE, Security |

### 20.2. Các lỗi dễ xảy ra khi copy config

- Sao chép YAML orders-api nhưng giữ `expected-audience=orders-api`.
- Dùng chung RS caller secret `orders-rs` mà không có phê duyệt.
- Nhầm `SCOPE_orders:read` với `SCOPE_returns:read`.
- Dùng chung introspection cache namespace.
- Gateway route returns nhưng backend thiếu xác minh khi bị gọi trực tiếp.
- Dùng `anyRequest().authenticated()` mà không có policy từng action.
- Gọi payments-api bằng token returns-api sai audience.
- AS chưa đăng ký returns resource nhưng RS lại tự chấp nhận mọi token cùng issuer.

### 20.3. Những test phải PASS trước go-live

1. Token returns đúng audience/scope và quyền object được phép.
2. Token orders-api bị returns-api từ chối dù `active:true`.
3. Token payments-api bị returns-api từ chối.
4. `returns:read` không tự cho phép `returns:approve`.
5. User thuộc tenant khác không xem/sửa return object.
6. AS caller `returns-rs` credential sai dẫn đến fail closed, không fake principal.
7. Token hết hạn, revoke và cache stale bị từ chối theo SLO.
8. AS outage khi cache miss/expired được xử lý an toàn.
9. Gateway + backend direct-access không có spoofed identity bypass.
10. Outbound orders/payments token được phát cho đúng audience/downstream.
11. Không log raw token/RS secret/metadata cá nhân.
12. Secret rotation/region failover và deployment rollback không nới policy.

### 20.4. Điều kiện chấp nhận

**Returns-api là RS mới chỉ khi có hợp đồng với AS, audience policy, scope catalog, domain permissions, introspection caller credentials, integration tests và ownership rõ**. Một health endpoint trả 200 không chứng minh resource protection đã đúng.

## 21. Incident runbook khi hệ thống nhiều RS lỗi quyền

### 21.1. Chẩn đoán từ triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Hướng điều tra |
|---|---|---|
| Orders-api nhận nhầm Token P của payments-api | Thiếu audience validator, scope dùng chung quá rộng. | Kiểm tra active/aud/scope và bean/filter chain. |
| Token O gửi inventory-api bị 401 | Token sai audience, chưa exchange, hoặc AS policy. | Kiểm tra resource indicator và downstream token issuance. |
| AS trả active:false chỉ ở payments-rs | Caller authorization khác hoặc token không dành payments. | So introspection caller, issuer/aud policy, không đoán revoked. |
| Payments-rs HTTP 401 từ AS sau deploy | RS caller credential cũ/sai registration. | So version secrets giữa pods/regions. |
| Token revoked vẫn được một RS nhận | RS cache stale, AS replica lag/invalidation lỗi. | Đo revocation lag từng RS. |
| Backend trả 200 khi gọi trực tiếp | Gateway bypass, trusted identity headers spoofed. | Kiểm tra service mesh/network/auth context. |
| Scope có ở token nhưng API trả 403 | Scope mapper/policy sai hoặc object access denied. | Kiểm tra route authority và domain logic. |
| AS outage gây nhiều 503 nhưng một API còn 200 | API còn trusted cache hoặc route public; cũng có thể fail open. | Xác minh cache TTL/exp/policy, không mặc định 200 là đúng. |
| Token O bị log ở orders và replay ở inventory | Token multi-audience hoặc audience validation lỗi. | Điều tra audiences, revoke token, rà soát logs. |
| Client refresh vô hạn khi một RS AS caller lỗi | Lỗi dependency bị dịch thành invalid_token. | Sửa error mapping và Client retry budget. |

### 21.2. Quy trình 14 bước

1. **Khoanh vùng:** RS nào, route/method nào, môi trường/tenant/region nào.
2. **Xác định token type/issuer** theo trusted AS config, không in raw token.
3. **Kiểm tra đúng AS introspection endpoint** và RS caller identity.
4. **Phân biệt** active:false, wrong audience, missing scope, AS HTTP 401 caller và network errors.
5. **So expected audience** của RS với metadata đã được AS xác minh.
6. **Kiểm tra resource indicators** mà Client dùng khi xin token.
7. **Kiểm tra downstream token** nếu lỗi xảy ra giữa hai services.
8. **Kiểm tra token exchange** grant/actor/scope nếu hệ thống dùng.
9. **Kiểm tra SecurityFilterChain/bean** thực tế và matcher order.
10. **Kiểm tra gateway/mesh** header integrity, mTLS và direct backend access.
11. **Kiểm tra caches** theo issuer/caller/tenant/policy, TTL và exp.
12. **Kiểm tra revocation propagation** giữa AS replicas và nhiều RS instances.
13. **Canary với token test** đúng audience, sai audience, thiếu scope, inactive và AS outage.
14. **Hậu kiểm và remediation:** owner, regression tests, credential exposure, telemetry redaction và SLO.

### 21.3. Nếu một opaque token bị lộ

- Token bị lộ ở RS nào? Token có audiences nào?
- Token còn active/TTL bao lâu? Có bị replay sang RS khác không?
- AS có thể revoke token kịp thời không?
- Các RS caches còn positive entries không? Invalidation SLO là gì?
- Logs, traces, APM, queues và backups nào chứa bản sao?
- RS caller secret có bị lộ cùng raw token trong introspection logs không?
- Có cần rotate caller credentials riêng không?
- Có bằng chứng wrong-audience acceptance hay chỉ khả năng replay tại đúng audience?

Không paste raw token vào incident ticket/chat; dùng correlation ID và access-controlled evidence.

### 21.4. Không “sửa nhanh” bằng cách nới audience

Nếu token inventory bị orders-api từ chối do sai audience, **không tự tắt audience check** hoặc đổi `anyRequest().permitAll()` để đạt HTTP 200. Sửa đúng là Client xin token cho orders, hoặc AS thay resource indicator/issue policy sau security review.

### 21.5. Sự cố đa vùng

Khi AS failover sang region khác, đảm bảo:

- Cùng issuer và token state authority hoặc federation đã được phê duyệt.
- Revocation events/replica consistency đạt SLO.
- RS caller credentials tồn tại đúng region.
- Không thử token của issuer A tại issuer B tùy tiện.
- TLS/hostname verification và egress allowlist vẫn nguyên.
- Không đột ngột chấp nhận token staging tại production.


## 22. Checklist thiết kế hệ thống nhiều Resource Server

### 22.1. Nhận diện và inventory

- [ ] Danh sách mọi RS thực sự nhận OAuth access token được quản lý tập trung.
- [ ] Mỗi RS có owner, API routes, resource classification và threat model.
- [ ] Resource identifier/resource indicator được AS đăng ký rõ nếu hỗ trợ RFC 8707.
- [ ] Expected audience xác định cụ thể cho từng RS, không suy từ Client headers.
- [ ] Cùng issuer không tự nghĩa là được dùng chung token giữa mọi RS.
- [ ] Scope catalog theo domain/action, tránh `read` hoặc `admin` quá chung.
- [ ] OAuth Client IDs, RS introspection caller identities và user subjects được phân biệt.
- [ ] AS production/staging/tenant trust boundaries được phân tách.

### 22.2. Token issuance, audience và scope

- [ ] AS chỉ cấp token cho resource/scope mà Client được phép.
- [ ] Token hẹp audience được ưu tiên khi có thể để giảm blast radius.
- [ ] Multi-audience token cần quyết định security review rõ ràng.
- [ ] Mọi RS xác minh `active` đúng Boolean theo RFC 7662.
- [ ] Audience của token phải exact-match expected audience hoặc có binding đáng tin tương đương.
- [ ] Missing/malformed audience không tự được hiểu là “mọi tài nguyên”.
- [ ] Scope được map exact theo route, không match substring.
- [ ] Token type, `exp`, `nbf`, issuer được xử lý theo AS contract.
- [ ] Sender proof DPoP/mTLS được kiểm tra khi token được ràng buộc.
- [ ] Subject/client/tenant/object authorization được thực thi ở domain layer.
- [ ] Refresh token không bị nhận làm access token API.

### 22.3. Service-to-service và delegation

- [ ] Khi một RS gọi downstream, nó được xác định rõ là OAuth Client ở hop mới.
- [ ] Downstream token có audience của downstream RS, không tự forward token inbound sai audience.
- [ ] Nếu dùng Client Credentials, workload token không tự có quyền của user.
- [ ] Nếu dùng Token Exchange, AS thực sự hỗ trợ RFC 8693 và Client registration/grant policy.
- [ ] Subject/actor/delegation semantics được xác nhận theo AS profile.
- [ ] Requested scope/resource không vượt quyền chủ thể/Client.
- [ ] Confused deputy được phòng bằng kiểm tra quyền trước và sau downstream call.
- [ ] Revocation giữa token gốc và token exchange descendants có hợp đồng/test rõ.
- [ ] Outbound token không bị trả về frontend hoặc ghi vào HTTP logs.

### 22.4. Introspection và caller authentication

- [ ] RFC 7662 endpoint là URI tin cậy, HTTPS và TLS/hostname validation.
- [ ] Không chọn introspection URI từ `X-Issuer`, `X-Introspection-URL` hoặc opaque token string.
- [ ] Mỗi RS có introspection caller registration/credential theo least privilege nếu AS hỗ trợ.
- [ ] RS caller credentials được bảo vệ bằng secret manager/mTLS keys và xoay độc lập.
- [ ] HTTP 200 `active:false` khác AS HTTP 401 caller, 429/5xx, timeout.
- [ ] Khi AS unverifiable và cache miss/expired, RS **fail closed**.
- [ ] HTTP 401 invalid_token khác 403 insufficient_scope và lỗi dependency theo API contract.
- [ ] Không gửi raw token hoặc caller secret sang AS issuer không được phép.
- [ ] Không log full introspection response chứa PII.

### 22.5. Gateway, mesh và backend

- [ ] Quyết định rõ gateway có validate Bearer hay từng backend tự validate.
- [ ] Nếu gateway pre-auth, downstream context được bảo vệ integrity và đúng audience.
- [ ] Client-supplied `X-User`, `X-Scope`, `X-Audience` được strip ở ingress.
- [ ] Backend không thể bị gọi trực tiếp để bypass trusted gateway.
- [ ] Service mesh mTLS được phân biệt với OAuth user delegation.
- [ ] Duplicate Authorization headers có policy reject/parse nhất quán.
- [ ] Không có SecurityFilterChain khác vô tình nhận Basic/session ở route Bearer-only.
- [ ] Gateway token cache không làm revoke SLO vượt mức đã duyệt.

### 22.6. Cache, expiry và revocation

- [ ] Positive cache chỉ chứa metadata từ AS trusted introspection.
- [ ] TTL hữu hạn, không vượt token exp.
- [ ] Cache key không lộ raw Bearer token; dùng HMAC/context namespace nếu phù hợp.
- [ ] Cache isolation theo issuer, RS caller, tenant và policy version.
- [ ] Cache hit vẫn thực thi audience/scope/object authorization.
- [ ] Negative cache chỉ lưu kết quả `active:false` hợp lệ trong TTL riêng.
- [ ] AS timeout/HTTP 401 caller không bị biến thành negative cache.
- [ ] Không dùng expired cached active khi AS down.
- [ ] Revoke propagation SLO đo qua AS replicas và mọi RS caches liên quan.
- [ ] Nếu token exchange, lineage/revoke semantics được kiểm thử thay vì suy đoán.

### 22.7. Resilience và security operations

- [ ] Introspection HTTP có connect/read/overall deadline và pool limits.
- [ ] Retry có bounded attempts/backoff/jitter; không retry active:false.
- [ ] Circuit breaker không mở do token inactive hợp lệ.
- [ ] Bulkhead/single-flight không trộn metadata giữa token/callers.
- [ ] AS HA/failover giữ đúng issuer, caller policy và token-store consistency.
- [ ] Monitoring phân loại inactive, dependency error, wrong audience, insufficient scope.
- [ ] Không dùng raw token, RS secret, user email hoặc subject làm metric label.
- [ ] Có runbook khi AS caller credential rotate, AS outage và token leak.
- [ ] Incident được đánh giá trên mọi RS thuộc audience của token bị lộ.

### 22.8. Acceptance tests

- [ ] Token O → orders PASS theo chính sách, Token O → payments DENY.
- [ ] Token P → payments PASS theo chính sách, Token P → orders DENY.
- [ ] Token I → inventory PASS theo chính sách.
- [ ] Token O không được inventory chấp nhận nếu thiếu inventory audience.
- [ ] Token đa audience được test riêng từng resource và scope.
- [ ] Token đã revoke/expired hoặc wrong tenant/object bị từ chối.
- [ ] AS 401 caller/timeout/5xx không tạo principal giả.
- [ ] AS stub xác minh từng RS caller credential và endpoint.
- [ ] MockMvc policy test và HTTP integration test được tách rõ.
- [ ] Direct backend/gateway spoofing tests đều PASS.
- [ ] DPoP/mTLS proof được test khi profile yêu cầu.
- [ ] Cache/revoke/secret rotation và AS HA được test với failure injection.
- [ ] Không có credentials trong trace, log, exception và test reports.

## 23. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Một Authorization Server nghĩa là một Resource Server.” | Một AS có thể cấp token cho nhiều RS độc lập. |
| “Mọi microservice đều là OAuth RS.” | Chỉ service thực thi protected resource theo OAuth mới mang vai trò RS ở flow này. |
| “API Gateway tự động là RS.” | Gateway có thể validate token, chỉ route hoặc làm pre-auth; phải xác định kiến trúc. |
| “orders-api luôn chỉ là RS.” | Khi orders-api gọi inventory, nó còn là OAuth Client ở hop downstream. |
| “Cùng AS nên token nào cũng gọi được mọi API.” | AS trust chung không thay audience/scope của từng RS. |
| “AS `active:true` đủ để cho phép mọi request.” | RS vẫn phải kiểm tra aud/scope/expiry/sender binding/object. |
| “Scope orders:read chứng minh token dành cho orders-api.” | Scope là quyền hành động; audience là đích tài nguyên. |
| “Không có aud nghĩa token dùng được mọi RS.” | Thiếu audience cần reject hoặc có bằng chứng resource binding tin cậy tương đương. |
| “Audience phải đúng bằng hostname public.” | Audience là identifier theo AS–RS contract; có thể khác hostname. |
| “Resource indicator và aud luôn cùng một chuỗi.” | AS mapping có thể khác; RS kiểm tra aud đã được AS phát. |
| “RFC 8707 được mọi AS hỗ trợ.” | Client/AS phải hỗ trợ; không tự giả định. |
| “Mỗi OAuth Client chỉ có thể xin token cho một RS suốt đời.” | Client có thể xin token cho các resources được AS policy cho phép. |
| “Một token multi-audience luôn tốt hơn nhiều token hẹp.” | Multi-audience làm tăng replay blast radius và rủi ro cache/policy. |
| “RS gọi downstream thì cứ forward token hiện tại.” | Token inbound có thể không có audience downstream. |
| “Token Exchange luôn có ở mọi AS.” | RFC 8693 là protocol, AS cần triển khai và cho phép grant. |
| “Exchange tự cấp mọi requested scope.” | AS phải áp dụng subject/actor/Client/resource permissions. |
| “Revoke Token O tự revoke mọi Token I.” | Token lineage/revocation semantics phụ thuộc AS policy. |
| “Client Credentials đại diện người dùng hiện tại.” | Thường đại diện workload/Client; user delegation là hợp đồng khác. |
| “Client ID, RS caller ID và audience là một.” | Ba định danh có mục đích riêng. |
| “AS trả metadata giống nhau cho mọi introspection caller.” | AS có thể giới hạn theo caller; không tự chia sẻ cache. |
| “AS HTTP 401 caller chứng minh token user inactive.” | Đây là lỗi xác thực RS với AS, không phải kết luận token state. |
| “RS cache có active:true thì chẳng cần kiểm tra lại quyền.” | Cache TTL, exp, audience và domain policy vẫn áp dụng. |
| “Một RS còn cache có thể bảo lãnh token cho RS khác.” | Cache phải gắn với caller/issuer/RS resource context. |
| “Revoke tại AS có hiệu lực ngay mọi RS.” | Replica/RS caches và requests đang chạy tạo propagation lag. |
| “Gateway xác thực user thì backend có thể tin mọi `X-User`.” | Header do Client tự gửi dễ spoof; cần trusted assertion/channel. |
| “Service mesh mTLS thay OAuth audience/scope.” | mTLS workload identity không tự là delegated user authorization. |
| “Token opaque không giải mã được nên không cần bảo vệ logs.” | Opaque Bearer token bị lộ vẫn có thể replay. |
| “JWT có ba dấu chấm nên RS nên tự chọn JWT decoder.” | Token validation mode theo AS–RS contract, không suy từ hình dạng string. |
| “Nếu API trả 200 nghĩa policy đúng.” | Có thể trả 200 do bỏ audience/object checks; cần regression tests. |
| “Đưa returns-api vào gateway là đủ để thành RS.” | Cần AS registration, caller credential, audiences, scopes và authorization tests. |
| “Bật `permitAll` khi AS down cải thiện resilience.” | Đó là fail-open security bypass. |
| “MockMvc `opaqueToken()` đã test introspection HTTP.” | Helper có thể inject principal giả, cần AS-stub integration riêng. |
| “Có thể gửi token thử vào mọi AS khi issuer không rõ.” | Cross-issuer probing có thể làm lộ token và phá trust boundary. |

## 24. Câu hỏi tự kiểm tra

1. Trong một hệ thống gồm shopping-web, AS, gateway, orders-api và payments-api, thành phần nào là OAuth Client, AS, RS?
2. Một microservice chỉ xử lý messages từ queue có mặc nhiên là OAuth Resource Server không?
3. Vì sao cùng Authorization Server không nghĩa mọi token được dùng cho mọi API?
4. Tại sao mỗi RS cần inventory gồm owner, audience, scopes, token policy và introspection caller?
5. `client_id`, `sub`, `aud`, `scope`, issuer và RS caller identity khác nhau thế nào?
6. Token O có active=true, aud=orders-api; payments-api cần làm gì?
7. Nếu Token O có scope payments:read nhưng aud=orders-api, payments-api được phép nhận không?
8. Audience exact match khác substring match như thế nào?
9. Khi AS không trả `aud`, RS nên xử lý ra sao nếu audience là điều kiện bắt buộc?
10. Resource indicator theo RFC 8707 giúp Client làm rõ điều gì?
11. Resource URI và audience string có bắt buộc giống nhau hoàn toàn không?
12. Một Client có thể xin token cho hai resources theo những hợp đồng nào?
13. Khi nào multi-audience token phù hợp và rủi ro blast radius của nó là gì?
14. Vì sao scope dùng tên `orders:read` và `payments:read` giúp giảm nhầm lẫn?
15. Scope `orders:read` có đủ cho user xem order thuộc tenant khác không?
16. Khi orders-api gọi inventory-api, orders-api đang có thêm vai trò OAuth nào?
17. Vì sao orders-api không nên forward Token O nếu inventory-api không nằm trong audience?
18. Nêu ba chiến lược cấp token downstream và điều kiện của từng chiến lược.
19. Token Exchange theo RFC 8693 có những trường chủ yếu nào?
20. Vì sao không mặc định mọi AS hỗ trợ Token Exchange?
21. `subject_token` và token được cấp sau exchange có cùng audience không?
22. Phân biệt workload Client Credentials token với token đại diện delegated user.
23. Confused deputy trong luồng orders→payments có thể xuất hiện thế nào?
24. Cần kiểm tra quyền ở upstream và downstream để phòng confused deputy ra sao?
25. Tại sao không nên tin `X-Actor` hoặc `X-User` do Client tự gửi?
26. Token gốc bị revoke có chắc token exchange descendant bị revoke không?
27. Vì sao `orders-rs` introspection credential khác OAuth Client credential của shopping-web?
28. AS có thể trả `active:false` cho một caller nhưng `active:true` cho caller khác không? Điều gì phụ thuộc AS policy?
29. Nếu AS trả `active:true` cho payments-rs về token aud=orders-api, payments-api cần làm gì?
30. Vì sao không cache metadata của orders-rs để cấp quyền ở payments-rs?
31. TTL positive cache phải được giới hạn theo exp thế nào?
32. Khi AS revoke token trong lúc nhiều RS caches còn hạn, end-to-end revocation SLO nên đo ra sao?
33. Nếu AS HTTP 401 vì RS secret sai, có nên yêu cầu mọi Client refresh token không?
34. AS timeout nhưng một RS có cache còn TTL: được phục vụ yêu cầu nào và không được phục vụ yêu cầu nào?
35. Nếu AS down mà cache miss, vì sao RS không thể permitAll?
36. Gateway xác minh token rồi chuyển trusted identity context; cần các bảo vệ gì cho backend?
37. Direct backend access có thể bypass gateway protection thế nào?
38. Service mesh mTLS có tự cấp user scope payments:refund không?
39. Vì sao duplicate Authorization headers giữa proxy và backend là rủi ro?
40. Spring Security `OpaqueTokenIntrospector` tham gia bước nào của Bearer pipeline?
41. Vì sao property `security.expected-audience` tự khai không đồng nghĩa Spring tự enforce aud?
42. AudienceCheckingIntrospector nên dùng exact match cho String/List thế nào?
43. Vì sao tự khai báo `OpaqueTokenIntrospector` bean bằng cách inject cùng type có nguy cơ circular dependency?
44. Với một API payments, vì sao route `authenticated()` đơn thuần có thể chưa đủ?
45. MockMvc `opaqueToken()` và AS-stub integration chứng minh các thứ khác nhau ra sao?
46. Thiết kế kịch bản test chứng minh Token O không được payments-api chấp nhận ngay cả khi active=true.
47. Với một token multi-audience, hãy đề xuất kiểm thử scope và revocation trên từng RS.
48. Khi một RS mới returns-api được onboard, những đăng ký và regression tests nào là bắt buộc?
49. Nếu raw multi-audience token bị lộ ở orders-api logs, đội ứng phó phải kiểm tra những RS nào?
50. Hãy thiết kế ma trận Client–Resource–Scope tối thiểu để triển khai hệ thống đa API bảo đảm least privilege.

**Ghi nhớ:** Trong OAuth 2.0, **một Authorization Server có thể phát opaque access token cho nhiều Resource Server**. Các RS tham gia là những **tài nguyên/API độc lập** có audience, scope, dữ liệu, permissions, introspection caller identity và chính sách cache/revocation riêng. Một token **active** chưa tự dùng được tại mọi RS; mỗi API phải xác minh **đúng audience, scope, expiry, sender binding và quyền subject/tenant/object**. Khi một RS gọi downstream, nó đồng thời là **OAuth Client** và phải dùng token phù hợp với downstream qua grant, token exchange hoặc multi-audience policy được phê duyệt — **không tùy tiện forward token sai audience**. Gateway, mesh, caching và AS HA là các lớp bảo vệ/vận hành bổ sung, không thay ranh giới authorization của mỗi RS.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security/OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
