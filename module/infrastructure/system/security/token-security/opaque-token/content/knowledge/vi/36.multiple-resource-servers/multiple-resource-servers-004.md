# Audience riêng từng API

## 1. Vấn đề: một token hợp lệ không nhất thiết hợp lệ với mọi API

Trong một hệ thống microservices, cùng một **Authorization Server (AS)** có thể cấp opaque access token cho nhiều **Resource Server (RS)**: Orders API, Payments API, Inventory API hoặc Reports API. Mọi RS có thể xác minh token bằng **OAuth 2.0 Token Introspection** theo RFC 7662, nhưng **mỗi RS cần biết token có được cấp để gọi chính mình hay không**.

Giả sử một client nhận token `T_orders` để đọc đơn hàng:

~~~text
Token: T_orders
Issuer: https://auth.example.com
Audience: https://api.example.com/orders
Scope: orders.read
Subject: user-42
State at AS: active
~~~

Client dùng token đó:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer T_orders
~~~

Orders RS kiểm token và cho phép nếu đủ audience, scope và quyền sở hữu order.

Nhưng nếu `T_orders` được gửi tới Payments:

~~~http
POST /api/payments/charge HTTP/1.1
Host: api.example.com
Authorization: Bearer T_orders
Content-Type: application/json

{"orderId":"123","amount":100000}
~~~

thì **Payments phải từ chối token dành cho Orders**, kể cả khi AS xác nhận token vẫn `active:true`. Nếu Payments chỉ kiểm trạng thái active, hoặc chỉ kiểm một tên scope trùng giữa hai API, hệ thống có thể mắc lỗi **token replay giữa resource servers**, còn gọi là một dạng **cross-resource token misuse / confused deputy**.

**Audience riêng từng API** nghĩa là mỗi API xác định một **resource identifier** được phê duyệt và chỉ chấp nhận những access tokens có audience phù hợp với identifier đó. Đây là kiểm soát quan trọng khi dùng opaque token, và vẫn cần thiết với JWT access token.

Trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, bài thuộc chương **Nhiều resource server**; trọng tâm là thiết kế audience, khác biệt với scope/JWT, cách AS phát token phù hợp, cách RS kiểm introspection, caching/revocation, khả năng chịu lỗi và Spring Security implementation.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích tại sao một token active vẫn có thể bị Orders, Payments hoặc Inventory từ chối.
2. Phân biệt `aud`, `iss`, `client_id`, `sub`, `scope` và tham số OAuth `resource`.
3. Thiết kế resource indicators **ổn định, duy nhất, có quản lý vòng đời** cho từng API.
4. Hiểu cách AS **cấp token theo tài nguyên** và giới hạn scope/audience theo RFC 8707.
5. Kiểm tra `aud` tại RS với introspection response (RFC 7662) bằng exact matching, không dùng prefix/substring.
6. Cấu hình Spring Boot Resource Server và custom `OpaqueTokenIntrospector` để kiểm expected audience.
7. Xử lý API gateway, service-to-service calls, RFC 8693 token exchange và multi-audience tokens.
8. Phân vùng positive introspection cache theo issuer/RS caller/audience và kiểm expiry/revocation.
9. Tạo test matrix phát hiện cross-API token reuse, BOLA/tenant leakage và fail-open.

## 2. Kiến trúc một AS, nhiều Resource Servers

~~~mermaid
flowchart TD
    U["OAuth Client: shop-web"] -->|"Authorization Code + PKCE"| AS["Commerce Authorization Server"]
    AS -->|"T_orders: aud=Orders"| U
    AS -->|"T_payments: aud=Payments (nếu được cấp)"| U
    U -->|"Bearer T_orders"| O["Orders Resource Server"]
    U -->|"Bearer T_payments"| P["Payments Resource Server"]
    U -. "Bearer T_orders (phải bị từ chối)" .-> P
    O -->|"authenticated introspection"| AS
    P -->|"authenticated introspection"| AS
    O --> OD[("Orders DB")]
    P --> PD[("Payments DB")]
~~~

Hai API dùng chung AS **không có nghĩa** dùng chung mọi access token. AS là một **issuer** nhưng có thể cấp tokens với **audiences khác nhau**.

### 2.1. Bảng policy mẫu

| Resource Server | Resource identifier / expected audience | Scopes được API này hiểu |
| --- | --- | --- |
| Orders API | `https://api.example.com/orders` | `orders.read`, `orders.write` |
| Payments API | `https://api.example.com/payments` | `payments.read`, `payments.charge` |
| Inventory API | `https://api.example.com/inventory` | `inventory.read`, `inventory.adjust` |
| Reports API | `https://api.example.com/reports` | `reports.read`, `reports.export` |

Các URI là **ví dụ thiết kế**, không có máy chủ thật. URI audience là **định danh tài nguyên**, không nhất thiết là endpoint HTTP mà client gửi request tới tại mọi môi trường.

### 2.2. Một request được phép khi nào?

Một chính sách khái niệm:

\[
\text{Allow}(request,token) =
\text{Active}
\land \text{TrustedIssuer}
\land \text{CorrectAudience}
\land \text{ValidTime}
\land \text{RequiredScope}
\land \text{SenderBindingIfRequired}
\land \text{BusinessACL}
\]

Trong đó:

- **Active:** AS xác nhận token còn hiệu lực theo context introspection.
- **TrustedIssuer:** metadata đến từ AS đáng tin.
- **CorrectAudience:** token được cấp cho **API đang nhận request**, không phải một API bất kỳ.
- **ValidTime:** các giới hạn expiry/not-before được áp dụng.
- **RequiredScope:** token có quyền hành động API tương ứng.
- **SenderBinding:** nếu dùng DPoP/mTLS, request chứng minh nắm khóa/chứng chỉ gắn token.
- **BusinessACL:** người dùng/service thật sự có quyền thao tác bản ghi/tenant cụ thể.

Điều kiện audience **không thay thế** bất cứ điều kiện nào khác. Nó giải quyết riêng câu hỏi: *“Token này được phép trình cho tài nguyên nào?”*

## 3. Từ vựng OAuth 2.0: audience không phải scope, client hay issuer

Những thông tin sau thường xuất hiện cùng nhau trong introspection response nhưng có chức năng khác nhau:

| Thuộc tính | Trả lời câu hỏi | Ví dụ | Có thay `aud` được không? |
| --- | --- | --- | --- |
| `iss` | AS nào phát token? | `https://auth.example.com` | **Không**: một issuer phục vụ nhiều API |
| `aud` | Token dành cho resource nào? | `https://api.example.com/orders` | Chính là audience |
| `scope` | Token được AS cấp quyền làm gì? | `orders.read` | **Không**: scope phải có ngữ nghĩa trong resource context |
| `client_id` | OAuth client nào được cấp token? | `shop-web` | **Không**: cùng client có thể dùng nhiều APIs |
| `sub` | Chủ thể token là ai? | `user-42` | **Không**: cùng user có thể có nhiều resource tokens |
| `exp` | Token hết hạn lúc nào? | Unix epoch seconds | **Không**: còn hạn không có nghĩa đúng API |
| `active` | AS đánh giá token có active không? | `true` | **Không**: active có thể chỉ là kiểm trạng thái |
| OAuth `resource` | Client yêu cầu token dành cho tài nguyên nào? | `https://api.example.com/orders` | Có thể dùng để **yêu cầu** audience khi AS hỗ trợ RFC 8707 |

### 3.1. Scope không chứa audience một cách tự động

Giả sử hai APIs đều dùng tên scope chung `read`:

~~~text
Orders token:   aud=Orders,   scope=read
Payments token: aud=Payments, scope=read
~~~

Nếu Payments kiểm mỗi `scope=read` thì Orders token có thể vượt qua. Đặt scopes có namespace, ví dụ `orders.read` và `payments.read`, giúp rõ nghĩa nhưng **vẫn cần audience check**. Scopes có thể được đặt nhầm hoặc tái sử dụng qua hệ thống.

### 3.2. Client ID của token không phải RS introspection caller

~~~text
OAuth client được cấp access token: shop-web
Orders RS xác thực với introspection endpoint: orders-rs-introspection
Payments RS xác thực với introspection endpoint: payments-rs-introspection
~~~

Trong introspection response, `client_id=shop-web` thường chỉ client được cấp token; nó không chứng minh token có audience Orders hay Payments. Introspection credential là danh tính của **RS đang hỏi AS**, có thể được dùng để AS áp chính sách caller-specific.

### 3.3. Subject/tenant cũng không định nghĩa audience

`sub=user-42` có thể sở hữu dữ liệu ở Orders nhưng không được phép sử dụng Payments. Nếu hệ thống có nhiều issuers/tenants, hai AS có thể cùng dùng `sub=user-42` mà không phải cùng một danh tính. Identity nên được hiểu trong **issuer/tenant context**, không biến `sub` thành resource authorization.

## 4. Audience khác địa chỉ URL mà client gọi

Một public API gateway có thể nhận tất cả requests ở một host:

~~~text
https://api.example.com/api/orders/123
https://api.example.com/api/payments/charge
https://api.example.com/api/inventory/items
~~~

Nhưng mỗi backend Resource Server vẫn có **audience riêng**:

~~~text
Orders    -> https://api.example.com/orders
Payments  -> https://api.example.com/payments
Inventory -> https://api.example.com/inventory
~~~

Audience không cần trùng tuyệt đối URL HTTP đang được gọi; điều quan trọng là **định danh ổn định mà AS và RS thỏa thuận**. Ví dụ có thể dùng URN:

~~~text
urn:example:api:orders
urn:example:api:payments
urn:example:api:inventory
~~~

Tuy nhiên, khi dùng RFC 8707 `resource` indicator, phải theo các ràng buộc cú pháp/đăng ký mà AS hỗ trợ: tài liệu RFC 8707 quy định resource identifier dưới dạng **absolute URI**, và cách đối chiếu với audience phải được AS/RS thỏa thuận. Không tự coi một URL path ngẫu nhiên là audience chỉ vì nó có cùng tên.

### 4.1. Những yêu cầu thiết kế định danh audience tốt

- **Duy nhất:** Orders không trùng Payments hoặc Reports.
- **Ổn định:** không đổi theo mỗi pod, port, node hoặc đường routing nội bộ.
- **Có chủ sở hữu:** gắn với service/domain/team và registry chính thức.
- **Có hợp đồng:** AS biết phát token cho resource đó; RS biết expected value.
- **Có vòng đời:** khi rename/split/merge API, có kế hoạch migration/revocation.
- **Không suy từ request:** RS không lấy expected audience từ `Host`/`X-Forwarded-Host`/path do caller tự khai.
- **Không phụ thuộc nhầm environment:** token staging không tự vào production API nếu chính sách yêu cầu cách ly.

### 4.2. So sánh sai chuỗi

Các phép kiểm nguy hiểm:

~~~text
aud.startsWith("https://api.example.com/orders")
aud.contains("orders")
aud.endsWith("payments")
~~~

Chúng có thể cho qua:

~~~text
https://api.example.com/orders-admin
https://api.example.com/orders.evil.example
urn:evil:orders
~~~

**Kiểm expected audience theo giá trị chính xác đã cấu hình.** Đừng chuẩn hóa URI tùy tiện (decode/re-encode, lowercase path, thêm/bớt slash) trong RS nếu AS contract quy định một string cụ thể. Thay đổi string canonicalization không thống nhất giữa các services có thể tạo bypass.

### 4.3. Audience thường thuộc resource logical, không phải replica

~~~text
Orders pod #1
Orders pod #2
Orders pod #3
    -> cùng expectedAudience = urn:example:api:orders
~~~

Replica, availability zone hoặc regional deployment của **cùng một API** có thể chia sẻ audience, nếu AS trust/issuer/tenant policy giống nhau. Không cần mint token mới theo mỗi pod. Ngược lại, hai APIs có dữ liệu và quyền rất khác nhau **không nên dùng cùng audience** chỉ vì đều chạy trên Kubernetes.

## 5. Opaque và JWT: audience policy giống mục đích, khác cách xác minh

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Client nhìn token | Chuỗi không có cấu trúc có thể đọc | Serialized JWT gồm header/payload/signature |
| RS lấy audience | Thường qua AS introspection / token store đáng tin | Qua claim `aud` sau signature/issuer validation |
| RS biết token active? | AS/token state quyết định theo contract | Chữ ký hợp lệ/claims chưa chứng minh token không bị revoke |
| RS validate audience | Dựa trên verified metadata và AS–RS policy | Validate `aud` trong JWT bằng verifier |
| Multi-resource risk | Sai nếu chỉ kiểm `active` | Sai nếu chỉ kiểm chữ ký |
| Revocation | AS có thể trả `active:false` | Cần cơ chế bổ sung để revoke trước `exp` khi offline verify |
| Cache | Positive introspection cache có freshness trade-off | Cache JWKS/keys hoặc decisions, không đồng nghĩa cache introspection |

**Quan trọng:** JWT payload có thể được đọc mà không cần xác minh, nhưng đọc được không đồng nghĩa đáng tin. Với opaque token, **không đoán audience từ prefix, độ dài hoặc regex của chuỗi token**.

### 5.1. Trường hợp JWT vẫn dùng introspection

RFC 7662 không bắt buộc chỉ nhận opaque tokens; một AS có thể introspect cả JWT. Khi RS chọn **introspection-based validation**, nó vẫn cần policy audience đúng. Khi RS vừa offline-verify JWT vừa introspect, phải xác định nguồn quyết định authoritative và cách hợp nhất states; không chấp nhận token chỉ vì một trong hai đường kiểm tra nói đúng.

### 5.2. Vì sao tách audience hạn chế token theft blast radius?

Nếu một kẻ tấn công chiếm `T_orders`, giới hạn audience khiến token đó **không tự dùng được** ở Payments hoặc Inventory. Không triệt tiêu nguy cơ bị sử dụng trái phép tại Orders, nhưng giảm **phạm vi tài nguyên** có thể bị truy cập.

Ngược lại, một access token cấp cho tất cả APIs có thể biến một sự cố rò Bearer token thành sự cố nhiều dịch vụ. Đây là lý do các hướng dẫn bảo mật OAuth hiện đại khuyến nghị **resource/audience restriction**.

## 6. AS cấp token dành riêng cho từng API như thế nào?

**Resource Indicators for OAuth 2.0 (RFC 8707)** định nghĩa tham số `resource` để client chỉ rõ tài nguyên mà access token sẽ được dùng. AS dùng thông tin này cùng client registration, grant, scopes và policy để **quyết định cấp token giới hạn tài nguyên**.

Ví dụ một browser client muốn token cho Orders:

~~~http
GET /authorize?response_type=code
    &client_id=shop-web
    &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
    &scope=orders.read
    &resource=https%3A%2F%2Fapi.example.com%2Forders
    &state=<random-state>
    &code_challenge=<pkce-challenge>
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

Các dòng được xuống hàng cho dễ đọc; request URL thực tế phải được **URL-encode đúng và gửi trên một dòng**. `state`/PKCE values là các giá trị ngẫu nhiên minh họa. Quy trình OAuth authorization code/PKCE phải đáp ứng toàn bộ yêu cầu bảo mật của client; tham số `resource` không thay PKCE, redirect URI verification hoặc consent.

Sau khi nhận authorization code, client đổi code lấy access token:

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=<authorization-code>
&redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
&client_id=shop-web
&code_verifier=<pkce-verifier>
&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

Body cũng được xuống dòng minh họa; mã hóa thực tế là một form body. Cách AS xử lý `resource` ở authorization endpoint, token endpoint và liên kết với authorization grant phải theo RFC 8707 và **implementation của AS cụ thể**. Không phải mọi AS deployment đều hỗ trợ RFC 8707 tự động.

### 6.1. Token response có thể vẫn opaque

~~~json
{
  "access_token": "ot_illustrative_orders_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Token response không bắt buộc chứa `aud` dưới dạng một claim tự mô tả. Với opaque token, AS lưu metadata audience/token state phía server. Khi Orders RS introspect:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "client_id": "shop-web",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Các timestamps/token values là ví dụ; ứng dụng thật phải so `exp` với đồng hồ UTC hiện tại. Một response introspection có thể có claims/kiểu khác theo AS contract.

### 6.2. Client cần Payments thì xin token khác

Nếu nghiệp vụ cần gọi Payments:

~~~text
Resource indicator = https://api.example.com/payments
Scopes requested   = payments.read
AS checks whether shop-web/user-42 has grant for Payments
If allowed:
    T_payments (aud=Payments)
Else:
    access denied / OAuth error according to policy
~~~

Không chuyển `T_orders` sang Payments rồi mong Payments “nhận vì cùng issuer”. **Client phải có token audience phù hợp**, và AS phải kiểm quyền client/user đối với resource được yêu cầu.

### 6.3. RFC 8707 không có nghĩa AS luôn phát token đúng y nguyên URI

`resource` là thông tin **client yêu cầu**. AS có quyền áp chính sách và xác định audience thực tế trong token. Do đó cần contract:

~~~text
Requested resource:
    https://api.example.com/orders

Issued token audience:
    https://api.example.com/orders

RS expected audience:
    https://api.example.com/orders
~~~

Đây là mapping ví dụ 1:1. AS có thể dùng canonical resource identifiers khác hoặc cấp nhiều audiences theo cấu hình, nhưng RS **không được đoán** mapping từ request URI. Quản lý mapping bằng một registry/AS configuration có version.

### 6.4. Một request có nhiều `resource`?

RFC 8707 có thể cho phép client gửi nhiều resource indicators, tùy grant và AS policy. Nhưng:

- AS có thể **từ chối** nếu không hỗ trợ/không cho phép multi-resource token.
- Không tự gộp scopes/roles để phát một token quyền hợp của mọi APIs.
- Nên cân nhắc tách tokens khi APIs có data classification hoặc revocation risk khác nhau.
- Resource indicators phải được kiểm cú pháp và policy; không chấp nhận client gửi bất kỳ URI nào rồi tự ký nhận.

Nếu AS không thể xác định token hợp lệ cho requested resource, OAuth error như `invalid_target` có thể được sử dụng theo RFC 8707. Không tự suy ra mọi `invalid_target` nghĩa user chưa đăng nhập; đó có thể là policy/resource request issue.

## 7. Đăng ký resources và scopes ở AS theo least privilege

AS nên có cấu hình định nghĩa **Resource Server registrations** hoặc equivalent API audience policies:

~~~yaml
# MÔ HÌNH MINH HỌA - không phải chuẩn file cấu hình của một AS cụ thể.
resources:
  orders:
    resource_identifier: https://api.example.com/orders
    allowed_scopes:
      - orders.read
      - orders.write
    introspection_callers:
      - orders-rs-introspection

  payments:
    resource_identifier: https://api.example.com/payments
    allowed_scopes:
      - payments.read
      - payments.charge
    introspection_callers:
      - payments-rs-introspection

  inventory:
    resource_identifier: https://api.example.com/inventory
    allowed_scopes:
      - inventory.read
      - inventory.adjust
    introspection_callers:
      - inventory-rs-introspection
~~~

**Không dùng YAML trên như file cấu hình thực của Keycloak/Spring Authorization Server/IdentityServer** khi chưa chuyển sang schema chính thức của sản phẩm tương ứng. Đây là mô hình chính sách nhằm hiểu ranh giới tài nguyên.

### 7.1. AS kiểm ba mối quan hệ

Trước khi cấp token cho resource, AS cần xác minh theo chính sách:

1. **Client → resource:** `shop-web` có được yêu cầu Orders token không?
2. **Grant/subject → scope:** người dùng hoặc workload có được cấp `orders.write` không?
3. **Scope → resource:** scope này có phù hợp với Orders chứ không phải Payments không?

Không nên cho một client chỉ được đăng ký Orders tự xin `resource=Payments` rồi nhận token có quyền charge chỉ vì nó từng được cấp một scope tên `write`.

### 7.2. Quản lý default resource

Nếu client không gửi `resource`, AS có thể có default audience theo registration/policy. Tuy nhiên default rộng như `aud=["Orders","Payments","Inventory"]` là rủi ro. Hãy xác định default một cách rõ ràng và **test** client không khai resource.

Không dựa vào ý tưởng “nếu không chỉ định thì AS sẽ hiểu API hiện tại” khi AS không biết request cuối cùng tới RS nào.

### 7.3. Phân quyền introspection caller

AS có thể cho Orders RS chỉ introspect tokens liên quan Orders, hoặc trả `active:false` nếu token không dành cho caller đó. Khi đó AS hỗ trợ một tầng **caller-aware authorization**. Tuy vậy RS vẫn cần hợp đồng rõ:

- Introspection caller credential thuộc đúng RS.
- Response `active:true` có nghĩa token dùng được tại resource tương ứng, không chỉ còn active tại issuer.
- Audience có được trả rõ không và AS có lọc theo caller/tenant không.
- Khi đổi AS version/policy, contract này có được kiểm thử không.

**Không chấp nhận token sai audience chỉ vì cùng AS đã nhận Basic authentication của RS.** Caller authentication và token audience là hai quyết định liên quan nhưng riêng biệt.

## 8. RFC 7662: `active:true` không phải một câu “allow mọi API”

Introspection request gồm token và authentication của RS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=ot_illustrative_orders_token&token_type_hint=access_token
~~~

AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shop-web",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

Theo RFC 7662, `active` là Boolean bắt buộc. Các trường như `aud`, `iss`, `exp` và `scope` là **tùy chọn trong chuẩn phản hồi**, nhưng **có thể bắt buộc theo hợp đồng ứng dụng**. Nếu RS muốn kiểm audience từ response mà AS không trả `aud`, phải giải quyết bằng AS–RS contract thay vì tự đặt `aud=Orders`.

### 8.1. Bốn response thường bị nhầm

| AS response | Có nghĩa gì? | Orders/Payments cần làm gì? |
| --- | --- | --- |
| HTTP 200, `active:true`, `aud=Orders` | Token active và metadata gắn Orders | Orders tiếp tục scope/ACL; Payments từ chối |
| HTTP 200, `active:false` | AS không xác nhận token active cho caller/context | Không tạo principal |
| AS HTTP 401 với `invalid_client` | RS introspection credential không được chấp nhận | Fail closed, sửa caller auth; không kết luận token revoked |
| AS HTTP 5xx/timeout | Không thể xác minh mới | Fail closed, policy cache còn hạn nếu có |

**HTTP status 200 của introspection endpoint không đồng nghĩa token hợp lệ**; phải đọc chính xác `active`. Và `active:true` không tự bỏ qua audience validation.

### 8.2. AS có thể che giấu token cho RS caller khác

Ví dụ token Orders T1:

~~~text
Introspect as orders-rs:
    active=true
    aud=Orders

Introspect as payments-rs:
    active=false
~~~

Một AS có thể làm vậy để hạn chế cross-resource introspection metadata, phù hợp mục tiêu bảo vệ privacy theo RFC 7662. Tuy nhiên không được mặc định mọi AS có caller-aware semantics giống nhau; phải kiểm chứng trên implementation và cấu hình.

### 8.3. Nếu AS không trả `aud`

Có hai hướng hợp lệ về mặt thiết kế:

1. **Ràng buộc explicit:** yêu cầu `aud` được trả theo hợp đồng, RS so expected audience và từ chối nếu thiếu.
2. **Caller-bound contract:** AS được cấu hình và kiểm thử bảo đảm `active:true` **chỉ** cho tokens mà RS caller được phép dùng, dù không trả `aud`; RS dựa vào bảo đảm đó cùng mTLS/client auth/audit.

Không chọn hướng 2 chỉ dựa trên một test token duy nhất hoặc một lời hứa không có documentation. Nếu không có bằng chứng và token-level policy yêu cầu `aud`, nên fail closed.

### 8.4. Token sai audience nên trả 401 hay 403?

Nếu token **không hợp lệ cho RS nhận request** do sai audience, thông thường xử lý như **token authentication failure**, trả Bearer `invalid_token` / HTTP 401. Nếu token đúng audience, active và xác thực thành công nhưng **thiếu scope**, dùng authorization denial / HTTP 403 `insufficient_scope` theo RFC 6750 khi phù hợp.

Không trả nguyên metadata audience/token details ra lỗi công khai chỉ để debug.

### 8.5. Introspection cache phải phân vùng theo RS

Nếu Orders cached:

~~~text
T1 -> active=true, aud=Orders, scope=orders.read
~~~

Payments không được lấy cache entry của Orders để khỏi introspect. AS có thể cho response khác nhau theo caller. Cache key nên chứa trusted issuer/RS caller/expected audience/policy version, ngoài token fingerprint. Cache không “biến” một token Orders thành token dùng tại Payments.

## 9. Bốn lớp kiểm tra để RS không nhận nhầm token

~~~mermaid
flowchart TD
    IN["Incoming Bearer token"] --> SRC["Trusted AS introspection"]
    SRC --> ACT{"active = Boolean true?"}
    ACT -->|"Không"| DENY["401 / no principal"]
    ACT -->|"Có"| IS{"iss == trusted issuer?"}
    IS -->|"Không"| DENY
    IS -->|"Có"| AUD{"aud includes exact expected API?"}
    AUD -->|"Không"| DENY
    AUD -->|"Có"| T{"now before exp; nbf OK?"}
    T -->|"Không"| DENY
    T -->|"Có"| SC{"scope/authority đủ?"}
    SC -->|"Không"| NOAUTH["403 insufficient_scope"]
    SC -->|"Có"| ACL{"Tenant/record/business ACL?"}
    ACL -->|"Không"| NOAUTH
    ACL -->|"Có"| ALLOW["Allow action"]
~~~

### 9.1. Exact audience membership

Pseudocode:

~~~text
expectedAudience = TRUSTED_CONFIG["orders.expected_aud"]
audiences = parse_verified_aud_claim(claims)

if expectedAudience not in audiences:
    reject_invalid_token()
~~~

Với array, kiểm **một phần tử bằng chính xác expected value**. Không dùng `String.contains` trên serialized JSON hoặc so substring trên một URI.

### 9.2. Issuer chỉ được xác định từ trusted config

Một RS có thể được triển khai trong nhiều environments:

~~~text
production issuer: https://auth.example.com
staging issuer:    https://auth.staging.example.com
~~~

Không tự nhận staging token ở production vì domain/path gần giống nhau. Nếu nhiều issuers được tin cậy, phải chọn AS theo một cơ chế config/issuer routing an toàn, không mở introspection URL từ raw token hoặc `X-Issuer` header.

### 9.3. Scope vẫn được kiểm ở route/action

Một token Orders có:

~~~text
aud=Orders
scope=orders.read
~~~

không tự được `orders.write`. Tương tự token đúng audience có scope `orders.write` không tự được phép refund nếu RS đòi `orders.refund` hoặc policy đặc biệt.

### 9.4. Subject/tenant authorization cần dữ liệu domain

Một token đúng audience Orders không có nghĩa user được đọc **bất kỳ order ID**. `OrderService` cần xác minh object ownership/tenant permission, thường bằng truy vấn DB hoặc policy engine tại business layer. Đây là kiểm soát khác với OAuth audience và scope.

## 10. Spring Security: custom `OpaqueTokenIntrospector` kiểm audience

Trong Spring Security Servlet Resource Server, `BearerTokenAuthenticationFilter` lấy Bearer token và kích hoạt AuthenticationManager. Với opaque token, authentication provider gọi `OpaqueTokenIntrospector`, nhận `OAuth2AuthenticatedPrincipal` rồi tạo `Authentication` có authorities. Chỉ sau đó authorization rules mới đánh giá scope và route.

**Điểm mở rộng phù hợp:** xây decorator cho `OpaqueTokenIntrospector` **đã xác minh token**. Decorator kiểm `iss`, `aud`, `exp/nbf` rồi trả nguyên principal nếu đạt. Không tự tạo `Authentication` từ header/opaque token string.

### 10.1. Chính sách của ví dụ

Orders RS:

~~~text
trusted issuer = https://auth.example.com
expected audience = https://api.example.com/orders
delegate = remote AS introspection backed implementation
required exp claim = present, parsed to Instant
nbf = optional, but if present must not be future
scope = retained from delegate; checked at authorization stage
~~~

Payments RS cấu hình **một expected audience khác**, mặc dù có thể gọi cùng AS:

~~~text
trusted issuer = https://auth.example.com
expected audience = https://api.example.com/payments
~~~

Đây là strict contract để minh họa; không phải RFC 7662 bắt buộc AS trả đủ ba trường `iss/aud/exp`. Nếu AS không có chúng, cần bổ sung AS–RS contract hoặc caller-bound policy trước khi triển khai code.

### 10.2. Implementation Java 17+

~~~java
package example.security;

import java.net.URI;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

/**
 * Strict issuer, audience and time checks for one Resource Server.
 * The delegate is responsible for trusted AS introspection and active=true.
 */
public final class ResourceAudienceIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String trustedIssuer;
    private final String expectedAudience;
    private final Clock clock;

    public ResourceAudienceIntrospector(
            OpaqueTokenIntrospector delegate,
            String trustedIssuer,
            String expectedAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate);
        this.trustedIssuer = requireNonBlank(trustedIssuer);
        this.expectedAudience = requireNonBlank(expectedAudience);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Never swallow AS HTTP 401/5xx/timeout or invalid-token exceptions.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Map<String, Object> claims = principal.getAttributes();
        checkIssuer(claims.get("iss"));
        checkAudience(claims.get("aud"));
        checkTime(claims.get("exp"), claims.get("nbf"));

        // Preserve verified name, attributes and SCOPE_* authorities.
        return principal;
    }

    private void checkIssuer(Object value) {
        String issuer =
            (value instanceof URI uri) ? uri.toString()
            : (value instanceof String text ? text : null);

        if (!trustedIssuer.equals(issuer)) {
            throw invalidToken();
        }
    }

    private void checkAudience(Object value) {
        if (value instanceof String single) {
            if (expectedAudience.equals(single)) return;
            throw invalidToken();
        }

        if (value instanceof Collection<?> audiences) {
            boolean correctShape =
                audiences.stream().allMatch(String.class::isInstance);
            if (correctShape && audiences.contains(expectedAudience)) return;
        }

        throw invalidToken();
    }

    private void checkTime(Object expiration, Object notBefore) {
        Instant now = clock.instant();

        // Contract: Spring delegate normalized NumericDate to Instant.
        if (!(expiration instanceof Instant exp)
                || !now.isBefore(exp)) {
            throw invalidToken();
        }

        if (notBefore != null) {
            if (!(notBefore instanceof Instant nbf)
                    || now.isBefore(nbf)) {
                throw invalidToken();
            }
        }
    }

    private static String requireNonBlank(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing trusted configuration");
        }
        return value;
    }

    private static BadOpaqueTokenException invalidToken() {
        // No raw token, no subject, no introspection response in messages.
        return new BadOpaqueTokenException("Resource token policy failed");
    }
}
~~~

**Điều kiện tiên quyết:** `delegate.introspect(token)` phải thực hiện **authenticated introspection với trusted AS**, kiểm `active` và không trả principal cho inactive token. Nếu tự viết delegate giả luôn trả principal, wrapper **không thể tự suy ra token active**.

### 10.3. Tại sao không dùng `principal.getAttribute("aud").toString().contains(...)`?

Nhiều implementation chuẩn hóa `aud` thành `Collection<String>`; một số có `String`. Chuyển bừa toàn bộ list thành String rồi gọi `contains` có thể chấp nhận audience giống prefix/substr:

~~~text
expected: https://api.example.com/orders
actual:   https://api.example.com/orders-admin
~~~

Một field JSON sai kiểu (number/object/mixed array) cũng phải bị **từ chối theo contract**, không phải chuyển thành string “để tiếp tục xử lý”.

### 10.4. Lý do chỉ trả principal, không tạo authorities mới

Mục tiêu ở đây là **audience verification**, không phải role mapping. Khi principal đúng audience, giữ nguyên:

~~~text
principal.getAuthorities():
  SCOPE_orders.read
  SCOPE_orders.write  (nếu AS cấp)
~~~

Endpoint tiếp tục dùng `hasAuthority("SCOPE_orders.read")` hoặc `hasAuthority("SCOPE_orders.write")`. Không thêm `ROLE_ADMIN` hay `SCOPE_payments.charge` chỉ vì expected audience đúng.

### 10.5. `exp` và type conversion

RFC 7662 mô tả NumericDate theo **Unix seconds**. Một delegate có thể chuẩn hóa `exp` thành `Instant` như ví dụ; một custom delegate khác có thể trả Number. Cần xác định **contract runtime** của implementation/version đang dùng và viết converter strict riêng nếu cần.

Không làm:

~~~java
Instant.ofEpochMilli((Long) principal.getAttribute("exp"));
~~~

vì NumericDate thường là seconds, không phải milliseconds; conversion sai có thể từ chối token hợp lệ hoặc kéo dài thời hạn không đúng. Đồng thời không nới `now >= exp` để “chữa đồng hồ lệch” mà không có policy leeway được phê duyệt.

## 11. Cấu hình mỗi Resource Server qua Spring Boot

Trong ứng dụng **Orders RS**, dùng environment-specific configuration:

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    expected-audience: https://api.example.com/orders

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Trong ứng dụng **Payments RS**:

~~~yaml
app:
  security:
    issuer: https://auth.example.com
    expected-audience: https://api.example.com/payments

spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: payments-rs-introspection
          client-secret: ${PAYMENTS_RS_INTROSPECTION_SECRET}
~~~

Đây là **hai cấu hình cho hai services riêng**, không phải hai đoạn YAML đặt chung trong một app để kích hoạt hai RS callers. `app.security.*` là properties minh họa **phải được bind/use bằng code riêng**, không phải validator audience mặc định của Spring.

### 11.1. Wiring custom introspector

Ví dụ Orders (Payments đổi audience/client credentials):

~~~java
import java.time.Clock;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class AudienceSecurityConfiguration {

    @Bean
    Clock tokenValidationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
                String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
                String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
                String rsSecret,
            @Value("${app.security.issuer}") String trustedIssuer,
            @Value("${app.security.expected-audience}") String audience,
            Clock tokenValidationClock) {

        OpaqueTokenIntrospector remote = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(rsClientId)
            .clientSecret(rsSecret)
            .build();

        return new ResourceAudienceIntrospector(
            remote, trustedIssuer, audience, tokenValidationClock);
    }
}
~~~

Builder API ví dụ áp dụng **các Spring Security versions hỗ trợ** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)`. Với version khác, implementation/constructor có thể khác; cần đối chiếu tài liệu phiên bản. Dùng TLS và credential management an toàn cho AS caller, không hardcode secret production.

### 11.2. Authentication rồi mới authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/orders/**")
            .sessionManagement(s ->
                s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            // Chỉ minh họa cho API thuần Bearer header, không dùng cookie auth.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(o -> o.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Lưu ý:** routes, CSRF/session, CORS, error handling và fallback chain phải theo mô hình thật; một SecurityFilterChain có `securityMatcher("/api/orders/**")` **không bảo vệ các routes khác** nếu không có chain nào match. Hãy có fallback policy fail-closed. Không disable CSRF cho web UI dùng session/cookie chỉ vì API khác dùng Bearer.

### 11.3. Bean introspector có thực sự được sử dụng?

Bean `OpaqueTokenIntrospector` thường được Boot dùng để thay auto-configured introspector, nhưng các `SecurityFilterChain`/DSL cũng có thể override instance riêng. **Integration test phải chứng minh Orders chain gọi đúng expected-audience validator**, chứ không chỉ bean tồn tại trong ApplicationContext.

### 11.4. Đừng lấy audience từ `Host` header

Anti-pattern:

~~~java
String expectedAudience = "https://" + request.getHeader("Host");
~~~

Client hoặc reverse proxy có thể thao túng Host/Forwarded headers nếu trust boundary cấu hình sai. `expectedAudience` phải là giá trị **cố định từ trusted application config** (hoặc được lựa chọn từ danh sách đáng tin bằng routing rules đã kiểm soát).

## 12. Hợp đồng AS–RS cần ghi rõ gì?

Một tài liệu hợp đồng mẫu:

| Trường/điều kiện | Orders | Payments |
| --- | --- | --- |
| Trusted AS issuer | `https://auth.example.com` | Cùng issuer nếu policy cho phép |
| Expected audience | `https://api.example.com/orders` | `https://api.example.com/payments` |
| Introspection caller | `orders-rs-introspection` | `payments-rs-introspection` |
| Token state | `active:Boolean` | `active:Boolean` |
| Expiry | `exp` required theo contract | `exp` required |
| Scopes | `orders.read/write` | `payments.read/charge` |
| Token type | Opaque access token | Opaque access token |
| Cache policy | Short positive TTL nếu được duyệt | No-cache/very-short tùy risk |
| Sender constraint | Theo endpoint policy | Có thể bắt buộc mTLS/DPoP |
| Failure policy | Fail closed | Fail closed |
| Audit | Không ghi raw token | Không ghi raw token |

### 12.1. Ai chịu trách nhiệm gì?

- **AS team:** resource registration, mint token đúng audience, caller authentication/authorization, introspection response contract, expiry/revocation.
- **RS team:** expected audience từ trusted config, validate metadata, enforce scope/tenant ACL, cache boundaries, error handling.
- **Client team:** xin token đúng resource, không gửi Orders token tới Payments, giữ Bearer credential an toàn, refresh theo grant.
- **Gateway/platform:** route đúng service, không leak Authorization header, truyền internal identity theo contract và không làm mất DPoP/mTLS request proof.
- **Security/SRE:** policy review, cross-RS tests, credential rotation, AS HA/revocation SLO và incident response.

### 12.2. Migration audience không chỉ là “đổi chuỗi”

Nếu Orders đổi identifier:

~~~text
old: https://api.example.com/orders
new: urn:example:commerce:orders
~~~

AS, clients, RS validator, token issuance, cache keys, gateway/BFF và audit phải đồng bộ. Nếu tạm **chấp nhận cả old/new audience**, phải có lịch sunset và giảm quyền rõ ràng; không mở token cũ vô thời hạn hoặc chấp nhận wildcard thiếu kiểm soát.

### 12.3. Phân biệt RFC và extension của AS

RFC 7662 cho phép metadata optional. Một AS có thể trả `resource_id`, `tenant_id`, `permissions` hay custom `token_type`; RS chỉ dùng khi AS–RS contract có provenance/schema/version và semantics rõ. Không gắn mọi custom field vào Spring authorities chỉ vì JSON đến từ AS.

## 13. API Gateway: đường đi chung không có nghĩa audience chung

Một gateway thường cung cấp hostname cho nhiều APIs:

~~~mermaid
flowchart LR
    CLIENT["OAuth client"] --> GW["Gateway: api.example.com"]
    GW -->|"path /api/orders/**"| O["Orders RS"]
    GW -->|"path /api/payments/**"| P["Payments RS"]
    GW -->|"path /api/inventory/**"| I["Inventory RS"]
    O -. "Validate aud=Orders" .-> AS["AS introspection"]
    P -. "Validate aud=Payments" .-> AS
    I -. "Validate aud=Inventory" .-> AS
~~~

**Gateway route prefix** quyết định đích HTTP. **Audience** quyết định token được dùng ở resource nào. Hai ánh xạ có liên quan nhưng không phải cùng một kiểm tra.

### 13.1. Gateway chỉ forward Bearer token

Với transparent gateway:

~~~text
Client --T_orders--> Gateway --T_orders--> Orders
~~~

Orders phải tự xác minh `T_orders`, hoặc phải có trust contract rõ về gateway authentication. Gateway không được forward `T_orders` tới Payments khi routing sai hoặc client cố gọi `/api/payments/**` bằng Orders token.

Nếu gateway introspect token, hãy coi nó là **Resource Server / policy enforcement point** với scope và audience theo thiết kế, không lấy flag `gatewayAuthenticated=true` từ một header do client tự khai.

### 13.2. “Gateway đã check rồi” là giả định dễ nguy hiểm

Một downstream service bỏ qua audience vì:

~~~text
Gateway always validates tokens.
~~~

có thể bị khai thác nếu:

- Internal service có đường gọi trực tiếp từ mạng khác.
- Một route mới trên gateway thiếu policy.
- Header `X-User`/`X-Roles` bị client giả mạo.
- Gateway chỉ kiểm token active, không kiểm audience.
- Gateway route rewrite nhầm Orders sang Payments.
- Job/service-to-service caller bypass gateway.

Có thể dùng **gateway-issued trusted identity assertion** để tránh downstream introspection, nhưng assertion phải được ký/chứng thực, giới hạn audience/hạn sử dụng, có mTLS/network isolation và được verification tại từng service; **không coi header plain-text là proof**.

### 13.3. Gateway chọn expected audience theo route

Một policy mẫu:

~~~yaml
# PSEUDOCONFIG - không phải cấu hình gateway product cụ thể.
routes:
  - path: /api/orders/**
    backend: orders-service
    expected_audience: https://api.example.com/orders
  - path: /api/payments/**
    backend: payments-service
    expected_audience: https://api.example.com/payments
~~~

Nếu gateway enforce audience, nó phải chọn expected audience từ **route registry tin cậy**, không lấy từ token do caller trình hoặc header `X-Expected-Audience`. Backend RS vẫn cần bảo vệ các đường truy cập của mình theo threat model.

### 13.4. CORS và audience là hai lớp khác nhau

Browser origin `https://shop.example.com` có thể được phép gọi cả Orders và Payments. CORS chỉ nói browser có thể đọc response cross-origin theo origin policy; nó **không** chứng minh access token có audience hợp lệ. Một `curl` client không bị browser CORS hạn chế, nhưng RS vẫn phải kiểm token/audience/authorization.

## 14. Service-to-service: tại sao không forward nguyên token?

Xem luồng:

~~~text
shop-web --T_orders--> Orders
Orders --???--> Payments (để trừ tiền)
~~~

Token `T_orders` được cấp cho Orders, nên **không tự được phép** gửi sang Payments. Nếu Orders chuyển nguyên token cho Payments:

1. Payments có thể từ chối, khiến integration hỏng (đúng chính sách).
2. Payments bị cấu hình sai, chấp nhận token active của Orders và tạo **cross-resource privilege escalation**.

### 14.1. Hai trường hợp service-to-service khác nhau

| Nghiệp vụ | Chủ thể được ủy quyền | Cách token phù hợp |
| --- | --- | --- |
| Orders đồng bộ kho Inventory như một workload | Orders service | Client Credentials token cho Inventory với scope hẹp |
| Orders gọi Payments thay user mua hàng | User + Orders service, tùy policy | On-behalf-of / token exchange nếu AS và API hỗ trợ |
| Batch job kiểm kê gọi Inventory | Batch workload | Client Credentials của job với aud=Inventory |
| Web client gọi Payments trực tiếp | User/client | Token riêng aud=Payments nếu AS cho phép |

Không dùng user token audience Orders làm **token service identity** khi gọi downstream. Không tự giả lập “on behalf of user” bằng header `X-User-ID` nếu Payments chưa có trust contract.

### 14.2. Client Credentials cho downstream

Nếu Orders thực hiện tác vụ kỹ thuật độc lập user, có thể xin:

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-client-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.com%2Finventory&scope=inventory.adjust
~~~

AS phải kiểm workload client được cấp scope `inventory.adjust` và resource Inventory. Token trả về dành Inventory; Inventory kiểm đúng audience. Không vô tình dùng credential của **Orders RS introspection caller** để thay client identity workload; hai registrations có mục đích/quyền khác nhau.

### 14.3. Truyền identity khi downstream cần user context

Nếu Payments phải biết user-42 có quyền charge hay không, một service-only token có thể chưa đủ. Cần mô hình:

- Token on-behalf-of từ AS với subject/actor delegation đáng tin.
- Gateway/service assertion được ký và giới hạn audience.
- Application-level transaction intent đã xác thực và authorization tại Payments.

**Không chọn chỉ dựa trên tiện lợi.** Nếu token exchange không hỗ trợ, thiết kế cơ chế ủy quyền phù hợp thay vì hạ cấp audience check.

### 14.4. Không có “internal network = trusted audience”

Kubernetes namespace, service mesh hay private VPC giảm một số rủi ro mạng nhưng không khiến Orders token tự trở thành token Payments. Zero-trust service-to-service phải kiểm workload identity, audience, scopes/permissions và request context theo risk.

## 15. Token Exchange (RFC 8693): chuyển token sang audience mới qua AS

**OAuth 2.0 Token Exchange (RFC 8693)** định nghĩa cơ chế AS có thể phát token mới dựa trên một token đầu vào và yêu cầu delegation/impersonation có kiểm soát.

Một luồng được AS cho phép:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shop-web
    participant O as Orders RS
    participant AS as AS with Token Exchange
    participant P as Payments RS
    C->>O: T_orders (aud=Orders)
    O->>O: Verify T_orders for Orders
    O->>AS: Token exchange (subject_token=T_orders, audience=Payments)
    AS->>AS: Check client delegation/subject/scope policy
    AS-->>O: T_payments (aud=Payments, reduced scopes)
    O->>P: Bearer T_payments
    P->>AS: Introspect as Payments caller
    AS-->>P: active=true, aud=Payments, permitted scope
    P-->>O: Authorized result
~~~

### 15.1. HTTP token exchange minh họa

~~~http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-service-exchange-credential>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=ot_illustrative_orders_token
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
&audience=https%3A%2F%2Fapi.example.com%2Fpayments
&scope=payments.charge
~~~

Form xuống dòng để minh họa; request thật phải mã hóa đúng. `audience` trong token exchange là một tham số RFC 8693, còn `resource` là một tham số RFC 8707; AS có thể hỗ trợ một hoặc cả hai và cần contract cụ thể.

### 15.2. Exchange không có quyền “biến gì cũng thành Payments”

AS phải quyết định:

- Orders service có được yêu cầu exchange cho Payments không?
- T_orders subject/client/grant có quyền để làm việc này không?
- Requested scope `payments.charge` có vượt grant ban đầu hoặc policy không?
- Token mới có lifetime/binding/actor semantics gì?
- Event, audit, revoke của token gốc có ảnh hưởng token exchanged không?

**Exchange không phải phép sửa `aud` bằng cách đổi JSON**. Không hợp thức hóa cross-audience request bằng cách tự tạo opaque string hoặc chép metadata tại RS.

### 15.3. Subject và actor cần được hiểu riêng

Một token exchange có thể mang semantics:

~~~text
sub: user-42
actor/client: orders-service
aud: Payments
scope: payments.charge
~~~

Profile thực tế có thể dùng `act` hoặc metadata tùy AS. Payments phải biết đang chấp nhận **delegated authority** cho workload nào, tenant nào và transaction nào. Không tự đồng nhất actor với user hoặc làm mất audit chain.

### 15.4. Không phải AS nào cũng hỗ trợ token exchange

Nếu AS trả `unsupported_grant_type`, `invalid_target` hoặc `invalid_scope`, cần giải quyết registration/policy. **Không fallback bằng cách forward Orders token tới Payments**.

### 15.5. Bảo vệ token mới

- Không log raw access token.
- Không đặt token trong URL.
- Không gửi sang service khác ngoài audience.
- Lưu trong memory/secret storage có hạn.
- Giới hạn TTL/scope và xử lý revoke theo policy.
- Không cache exchange result vô hạn theo subject; key phải gắn delegation context và lifetime.

## 16. Multi-audience token: khi nào một token có nhiều `aud`?

Một access token có thể có danh sách nhiều audiences nếu AS profile cho phép:

~~~json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ],
  "scope": "orders.read reports.read"
}
~~~

Đây **không mặc nhiên là token không hợp lệ**: Orders kiểm audience Orders, Reports kiểm audience Reports. Nhưng xét rủi ro:

- Lộ token ở một RS có thể được dùng ở RS thứ hai.
- Scope kết hợp có thể bị hiểu nhầm do các APIs đặt tên giống nhau.
- Revocation/incident có thể ảnh hưởng nhiều APIs.
- Cache positive state phải phân vùng theo **RS caller/context** dù token cùng text.
- Token delegation qua nhiều resources dễ làm quyền actor/client thiếu minh bạch.

### 16.1. Kiểm audience membership không phải cho phép mọi scope

~~~text
Token aud = [Orders, Reports]
Token scope = [orders.read, reports.read]

At Orders:
  aud includes Orders -> PASS
  require SCOPE_orders.read -> PASS
  require SCOPE_orders.delete -> FAIL

At Reports:
  aud includes Reports -> PASS
  require SCOPE_reports.read -> PASS
  require SCOPE_reports.export -> FAIL
~~~

Không map một scope tùy tiện như `read` thành quyền đọc mọi resource. Audience là **ranh giới tài nguyên**, scope là **quyền hành động** trong ranh giới đó.

### 16.2. Khi nào cân nhắc multi-audience?

Chỉ khi có:

1. Nhu cầu nghiệp vụ rõ, không thể giải quyết hợp lý bằng tokens riêng.
2. AS policy giới hạn từng resource và scope.
3. Risk assessment chấp nhận token theft blast radius.
4. Introspection caller authorization không rò metadata ngoài phạm vi.
5. Revoke/expiry/invalidation có SLO phù hợp cho **tất cả audiences**.
6. RS kiểm audience và authorization độc lập.

Nếu hai APIs xử lý payment và user PII nhạy cảm, **ưu tiên token audience riêng** thay vì gộp chỉ để giảm số lần xin token.

### 16.3. “aud=*” và wildcard tự chế

Một token có:

~~~json
{"active": true, "aud": ["*"]}
~~~

không nên được RS coi là hợp lệ cho mọi tài nguyên trừ khi một profile được review rất kỹ định nghĩa như vậy; đối với audience riêng từng API, **từ chối wildcard** và kiểm exact identifiers. Không tự dùng pattern `api.example.com/**` thay resource registration.

### 16.4. Các resource identifiers không phải regex

Nếu AS trả:

~~~text
aud=["urn:example:api:orders.*"]
~~~

RS không tự diễn giải regex. Audience phải được xác minh theo semantics được thỏa thuận, thường là **chuỗi identifier chính xác**, không parser từ client.

## 17. Tenant, issuer và environment không được trộn với audience

### 17.1. Một audience có thể phục vụ nhiều tenants

Orders multi-tenant:

~~~text
aud=Orders
sub=user-42
tenant_id=tenant-A
scope=orders.read
~~~

Audience nói token dành cho Orders; **không nói** user có thể đọc mọi order của tenant-A hay tenant-B. Tenant binding/record ACL phải được kiểm tại business layer. Nếu `tenant_id` do AS cấp, cần schema/provenance đáng tin; không lấy `X-Tenant-ID` client khai làm quyền.

### 17.2. Cùng subject ở nhiều issuers

~~~text
Issuer A: sub=user-42, aud=Orders
Issuer B: sub=user-42, aud=Orders
~~~

Đó có thể là hai người khác nhau. Không cache identity/roles chỉ theo `sub` hoặc `aud`. Context phải gồm trusted issuer/realm/tenant hoặc một mapping identity được quản lý.

### 17.3. Một service có nhiều issuers

Nếu Orders thực sự chấp nhận tokens từ Commerce AS và Partner AS, cần:

- Danh sách issuers được tin cậy, cố định.
- Phương thức chọn AS/validator đáng tin, không follow arbitrary URI do client đưa.
- Audience mapping theo issuer nếu identifiers khác.
- Scope/role normalization có allowlist.
- Cache partition theo issuer/RS caller/policy.
- Negative tests token unknown/issuer confusion.

Với opaque token, **không thể đọc issuer đáng tin từ token string** để tự tạo introspection URL. Nếu cần multi-issuer routing, dùng trusted token routing registry, dedicated endpoints hoặc cơ chế được AS/RS thiết kế rõ.

### 17.4. Production và staging

Một token staging có `aud=Orders` nhưng issuer staging khác; production RS phải từ chối theo trusted issuer policy. Nếu cùng issuer được dùng cho cả hai environments, AS cần resource identifiers, client registrations, keys/secrets và network boundaries đủ tách biệt để tránh replay.

### 17.5. Split/merge API domains

Khi Orders API được tách thành Orders-Read và Orders-Write RS:

~~~text
old: urn:example:api:orders
new: urn:example:api:orders-read
new: urn:example:api:orders-write
~~~

Không tự cấp access token cũ cho cả hai new audiences. Cần migration policy, AS resource registration, issuance changes, client acquisition logic, token lifetime và sunset plan.

## 18. Audience và sender-constrained tokens: hai lớp bảo vệ khác nhau

Một token audience Orders nhưng bị đánh cắp vẫn có thể bị dùng ở Orders nếu là **Bearer token thuần**. Audience giới hạn **đích**, không chứng minh **người gửi đang giữ khóa**.

### 18.1. DPoP

Với DPoP (RFC 9449), AS có thể trả metadata:

~~~json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "thumbprint-of-client-public-key"}
}
~~~

Orders phải xác minh request DPoP proof: signature, key binding, method, effective URI, thời gian, replay/nonces theo profile. Chỉ đọc `cnf.jkt` và `aud` trong introspection response **chưa chứng minh DPoP proof của request**.

### 18.2. mTLS-bound token

Với RFC 8705, metadata `cnf.x5t#S256` có thể ràng buộc token với client certificate. RS cần so verified peer certificate thumbprint và bảo đảm TLS termination/proxy trust path. Audience Orders đúng nhưng cert mismatch vẫn phải bị từ chối.

### 18.3. Proof mỗi request, kể cả cache HIT

Một RS có thể cache positive introspection result trong hard TTL, nhưng **không được cache “client từng chứng minh DPoP/mTLS đúng” để bỏ qua proof trên request sau**. Audience check + sender constraint + ACL là những điều kiện độc lập.

### 18.4. Gateway termination

Nếu gateway terminate TLS/DPoP rồi gửi request đến backend, backend phải có **trusted assertion/proof propagation** được kiểm chứng; không tin một header `X-Cert-Thumbprint` do internet client có thể đặt. Với DPoP, URI/method có thể bị proxy rewrite; cần canonical request target được triển khai theo RFC/profile tin cậy.

## 19. Introspection caching khi có nhiều Resource Servers

Cache giúp tránh gọi AS cho mọi request, nhưng dễ làm **audience isolation bị phá** nếu cache key và value không đúng context.

### 19.1. Sai lầm: cache chỉ theo token text

~~~text
SharedCache[SHA256(T1)] = {
    active: true,
    aud: ["Orders"],
    scope: ["orders.read"]
}

Orders cache HIT   -> looks fine
Payments cache HIT -> mistakenly reuses Orders decision
~~~

Nếu Payments chỉ kiểm `active:true` mà không kiểm audience, token Orders có thể được dùng sai. Ngay cả khi Payments kiểm audience sau lookup, việc **trả metadata caller-specific cho service khác** đã tạo privacy concern.

### 19.2. Cache key theo trusted resource context

~~~text
key = (
    trusted_issuer_id,
    authenticated_rs_introspection_caller_id,
    expected_audience,
    trusted_tenant_partition_if_needed,
    token_validation_policy_version,
    HMAC_SHA256(cache_fingerprint_key, raw_token)
)
~~~

Các trường key **không được lấy trực tiếp từ request/header tự khai**. Caller ID của RS khác `client_id` trong token. HMAC keyed fingerprint tránh lộ raw Bearer token trong cache key/logging; HMAC key không phải AS client secret.

### 19.3. Cache đúng thứ tự validators

~~~text
BearerTokenAuthenticationFilter
   -> CachingIntrospector(
        AudienceAndIssuerValidatingIntrospector(
          Remote AS Introspection
        ))
   -> cached verified principal with aud/issuer/exp policy
   -> AuthorizationFilter
   -> Business ACL
~~~

**Trên cache HIT, entry phải đã qua toàn bộ token-level policy của đúng RS**. Khi policy validator đổi, cần version/invalidate entries.

### 19.4. Hard TTL không vượt `exp`

RFC 7662 quy định khi response có `exp`, **không cache quá thời điểm đó**.

\[
TTL = \max\big(0,\ \min(TTL_{\rm policy},\ exp-now-\delta)\big)
\]

Trong đó `δ` là clock/latency safety margin. Ví dụ:

~~~text
max_positive_TTL = 15s
exp-now = 8s
margin = 2s

effective_TTL = 6s
~~~

**Không dùng sliding TTL** để token sống lâu hơn khi request liên tục. Nếu AS–RS contract không có `exp` nhưng RS cần expiry, không tự cache `active:true` vô hạn.

### 19.5. Revocation propagation

~~~text
10:00:00 Orders cache: T1 active=true, aud=Orders, TTL 15s.
10:00:05 AS revoke T1.
10:00:06 AS fresh introspection -> active=false.
10:00:10 Orders cache may still return old active=true.
10:00:15 Orders cache expires, fresh introspection -> inactive.
~~~

**AS đã revoke** khác với **mọi RS đã ngừng nhận token**. Nhiều pods/regions có expiration/invalidation khác nhau, AS replicas có replication lag. Với Payments charge/refund, dùng no-cache/TTL rất ngắn, event invalidation hoặc fresh checks theo SLO.

### 19.6. Cache shared giữa Orders và Payments?

Có thể sử dụng **cùng một Redis cluster** làm hạ tầng, nhưng:

- Redis ACL/namespaces giới hạn RS nào được đọc/ghi.
- Keys/value phân vùng theo audience/caller/issuer.
- Orders không đọc metadata Payments nếu không có quyền.
- Cached principals không dùng ngoài context đã xác minh.
- Invalidation khi revoke/token policy đổi phải tới đúng consumers.
- Cache value có hạn, không chứa raw token hoặc PII thừa.

**Hạ tầng cache dùng chung không có nghĩa trust decision dùng chung**.

### 19.7. AS lỗi không được cache thành inactive

AS HTTP 401/403 (RS caller credentials/authorization), AS 429/5xx hoặc timeout **không phải** response `active:false` hợp lệ. Không negative-cache các errors này như revoked token và không tự cho phép request vì AS outage.

## 20. High availability, fail closed và sự cố nhiều API

Khi mọi Resource Servers gọi một AS, sự cố AS có thể ảnh hưởng nhiều APIs. Audience isolation vẫn phải được giữ trong degraded mode.

### 20.1. Ma trận tình huống

| Điều kiện | Orders | Payments |
| --- | --- | --- |
| AS up, token đúng aud | Verify token, scope/ACL | Verify token, scope/ACL |
| AS up, Orders token gọi Payments | Không liên quan | **Reject wrong audience** |
| AS down, token mới chưa cache | Fail closed | Fail closed |
| AS down, cached positive chưa hết hạn | Có thể dùng theo policy | Có thể policy no-cache từ chối |
| AS down, cached positive quá hard TTL | Fail closed | Fail closed |
| AS HTTP 401 do caller secret sai | Integration failure | Kiểm credentials riêng |
| AS trả `active:false` | Invalid token | Invalid token |
| Token đúng aud nhưng thiếu scope | 403 authorization | 403 authorization |

### 20.2. Client errors không cần tiết lộ token metadata

Sai audience:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
Cache-Control: no-store
~~~

Thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments.charge"
Cache-Control: no-store
~~~

AS unavailable và không có cache hợp lệ:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
~~~

**503 là error contract minh họa**, không phải Spring Security luôn tự map AS timeout thành 503. Cần cấu hình và integration test exception translation cụ thể. Không trả metadata audience/token details trong lỗi công khai khi không cần.

### 20.3. Rotate introspection credentials riêng mỗi RS

~~~text
Orders RS caller: orders-rs-introspection
Payments RS caller: payments-rs-introspection
~~~

Đừng dùng một static Basic secret chung mọi RS chỉ để đơn giản hóa; nếu credential lộ ở Orders, attacker có thể hỏi introspection của Payments (tùy AS policy). Dùng caller identity riêng, least privilege, secret/cert rotation và audit.

### 20.4. Rate limiting và load shedding

Attacker gửi random tokens tới nhiều APIs có thể tạo introspection storm. Cần per-RS rate limits, AS caller quotas, bounded concurrency và retries. Cache negative theo từng fake token ít giúp nếu tokens không lặp. Khi overload, fail closed với error category đúng; không bỏ audience check để giảm latency.

### 20.5. Sự cố AS replication

Nếu AS region A biết revoke nhưng B chưa biết, một RS có thể nhận `active:true` từ B sau khi token bị revoke. Resource Server cache đúng audience vẫn có thể giữ stale state. **Issuer + audience không thay thế AS token state consistency**. Kiểm thử revocation SLO qua AS replicas/RS regions.

### 20.6. Quyền thay đổi theo user/tenant

User mất `payments.charge` hoặc membership tenant sau khi token được cấp. Nếu AS trả scope/role snapshot cũ, RS vẫn có thể thấy token active/correct audience. Cần refresh/revoke hoặc live ACL check, không xem audience là bằng chứng quyền tài chính hiện tại.

## 21. Observability: đo đúng lỗi audience và phân loại nguyên nhân

Với nhiều Resource Servers, logs/metrics phải giúp tìm vì sao token bị từ chối **mà không lộ raw access token**.

### 21.1. Structured log minh họa

~~~json
{
  "event": "oauth.resource_token_validation",
  "resource_server": "payments-api",
  "trusted_issuer_id": "commerce-as",
  "expected_audience_id": "payments",
  "result": "rejected",
  "reason_code": "AUDIENCE_MISMATCH",
  "request_id": "req-71"
}
~~~

Log có thể chứa resource identifier/issuer ID được phê duyệt nhưng **không ghi** token text, Basic secret, toàn bộ introspection response hoặc user PII khi không cần.

### 21.2. Không log nguyên credentials/metadata

~~~text
Authorization: Bearer ot_live_secret
Authorization: Basic base64(realClientId:realSecret)
POST /introspect body=token=ot_live_secret
principal.getAttributes() -> all subjects/roles/tenant IDs
DPoP proof JWT
~~~

AS response có thể chứa `sub`, username, email, roles, tenant và client ID. Cần IAM/retention/redaction riêng cho security audit, không dump vào application logs/APM.

### 21.3. Metrics gợi ý

| Metric | Mục đích |
| --- | --- |
| `resource_token_validation_total{rs,result}` | Accepted/rejected theo RS |
| `audience_mismatch_total{rs}` | Phát hiện cross-API token misuse |
| `issuer_mismatch_total{rs}` | Sai issuer/environment |
| `introspection_result_total{rs,result}` | Active/inactive không trộn lỗi AS |
| `introspection_upstream_status_total{rs,status}` | AS 401/403/429/5xx |
| `introspection_latency_seconds{rs}` | Đo AS p95/p99 |
| `introspection_cache_hit_ratio{rs}` | Cache context và staleness |
| `cross_resource_replay_attempts_total{rs}` | Token sai resource (đã sanitize) |
| `resource_token_exchange_total{target,result}` | Theo dõi token exchange |
| `revocation_visibility_lag_seconds{rs}` | Propagation sau revoke |

Đây là **tên metrics gợi ý**, không phải tất cả được Spring tự sinh. Labels dùng categories/service IDs, không dùng raw token, subject, email hoặc token fingerprints từng request.

### 21.4. Triệu chứng và chỗ cần điều tra

| Symptom | Kiểm tra |
| --- | --- |
| Payments 401 khi dùng Orders token | Đúng: audience mismatch |
| Payments 403 dù `aud=Payments` | Thiếu scope hoặc ACL |
| Mọi RS 401 sau deploy | AS caller credentials, endpoint, truststore, clock, validator |
| Chỉ Orders 401 sau credential rotation | Orders introspection caller khác Payments |
| Gateway 200 nhưng backend 401 | Gateway/RS trust contract và audience |
| Token exchange fail | AS delegation policy, requested scope/audience, grant support |
| Revoke rồi vẫn 200 | Cache TTL/invalidation/AS replication |

### 21.5. Không sửa 401 bằng cách tắt audience validator

Một developer thấy Orders token gọi Payments bị 401 rồi thay:

~~~text
if (active) allow; // bỏ aud check
~~~

Điều này che triệu chứng bằng cách phá kiểm soát bảo mật. Hướng đúng: **xin/exchange token có Payments audience** hoặc sửa AS/RS resource registration nếu cấu hình nhầm, sau đó thêm regression test.

## 22. Unit và integration tests cho audience validator

Một test tốt phải xác minh **đúng audience ở từng RS**, không chỉ token active.

### 22.1. Unit test bằng delegate giả

Ví dụ JUnit 5, Java 17+ với class `ResourceAudienceIntrospector` từ phần 10:

~~~java
package example.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class ResourceAudienceIntrospectorTest {
    private static final String ISS = "https://auth.example.com";
    private static final String ORDERS = "https://api.example.com/orders";
    private static final String PAYMENTS = "https://api.example.com/payments";
    private static final Instant NOW =
        Instant.parse("2030-01-01T12:00:00Z");

    private final Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);

    private Map<String, Object> claims(Object audience) {
        Map<String, Object> claims = new HashMap<>();
        claims.put("iss", ISS);
        claims.put("aud", audience);
        claims.put("exp", NOW.plusSeconds(60));
        claims.put("sub", "user-42");
        return claims;
    }

    private ResourceAudienceIntrospector wrap(
            String expectedAudience, Map<String, Object> attrs) {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                attrs,
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
        return new ResourceAudienceIntrospector(
            delegate, ISS, expectedAudience, clock);
    }

    @Test
    void acceptsOrdersAudienceAsSingleString() {
        var principal = wrap(ORDERS, claims(ORDERS))
            .introspect("synthetic-T1");
        assertNotNull(principal);
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders.read".equals(a.getAuthority())));
    }

    @Test
    void acceptsOrdersWhenArrayContainsExactAudience() {
        assertNotNull(
            wrap(ORDERS, claims(List.of(ORDERS, PAYMENTS)))
                .introspect("synthetic-T2"));
    }

    @Test
    void rejectsOrdersTokenAtPayments() {
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(PAYMENTS, claims(List.of(ORDERS)))
                .introspect("synthetic-T1"));
    }

    @Test
    void rejectsAudienceSubstringCollision() {
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS,
                claims("https://api.example.com/orders-admin"))
                .introspect("synthetic-T3"));
    }

    @Test
    void rejectsMissingAudience() {
        var attrs = claims(ORDERS);
        attrs.remove("aud");
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS, attrs).introspect("synthetic-T4"));
    }

    @Test
    void rejectsExpiredToken() {
        var attrs = claims(ORDERS);
        attrs.put("exp", NOW);
        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(ORDERS, attrs).introspect("synthetic-T5"));
    }

    @Test
    void preservesOriginalScopeAuthority() {
        var principal = wrap(ORDERS, claims(ORDERS))
            .introspect("synthetic-T6");
        assertEquals("user-42", principal.getName());
        assertTrue(principal.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders.read".equals(a.getAuthority())));
    }
}
~~~

**Giới hạn:** fake delegate luôn trả principal, không hỏi AS thật/kiểm `active`. Test chỉ chứng minh wrapper token-level policy. Để chạy cần JUnit 5 và Spring Security dependencies tương thích với code.

### 22.2. Integration test thực sự với mock AS

~~~text
Given:
  Mock AS authenticates orders-rs-introspection-test.
  Orders RS points to mock introspection URI.
  T_ORDERS  -> HTTP 200, active=true, aud=Orders, scope=orders.read.
  T_PAY     -> HTTP 200, active=true, aud=Payments, scope=payments.read.
  T_REVOKED -> HTTP 200, active=false.

When:
  GET /api/orders/123 with Bearer T_ORDERS.
Then:
  audience validation PASS, authorization proceeds to business ACL.

When:
  GET /api/orders/123 with Bearer T_PAY.
Then:
  HTTP 401 invalid_token; controller not executed.

When:
  GET /api/orders/123 with Bearer T_REVOKED.
Then:
  HTTP 401 invalid_token; no trusted Authentication.
~~~

Integration test phải chứng minh **custom bean thực sự được SecurityFilterChain sử dụng**. Chỉ kiểm `getBean(ResourceAudienceIntrospector.class)` chưa chứng minh HTTP request đi qua validator.

### 22.3. Test 401 khác 403

~~~text
T_ORDERS_READ:
  active=true, aud=Orders, scope=orders.read

GET /api/orders/123 with T_ORDERS_READ   -> ACL checks
POST /api/orders/123 with T_ORDERS_READ  -> 403 insufficient_scope
GET /api/payments/123 with T_ORDERS_READ -> 401 wrong audience
~~~

Business GET có thể 404/403 nếu order không thuộc user; test authentication/authorization có thể dùng mock controller/service để cô lập.

### 22.4. Test AS caller-scoped introspection

~~~text
Orders caller introspects T_ORDERS:
    active=true, aud=Orders

Payments caller introspects T_ORDERS:
    active=false
~~~

Test này chứng minh **AS caller policy**. Vẫn cần test RS không bypass `aud` khi AS trả active=true với aud sai, nếu explicit-aud contract được chọn.

### 22.5. Test token issuance từ client

~~~text
shop-web asks resource=Orders scope=orders.read
    -> AS issues Orders token.

shop-web asks resource=Payments scope=payments.charge
    -> AS applies client/user permission policy.

shop-web asks resource=unknown resource URI
    -> AS denies, not mint wildcard audience token.

shop-web omits resource
    -> AS default audience is explicit and reviewed.
~~~

Client acquisition không thay RS validation; cần test cả **issuance** và **acceptance**.

### 22.6. Test gateway routing

Nếu gateway route `/api/orders/**` sang Orders:

- Gateway không đổi expected audience theo header client tự đặt.
- Trực tiếp gọi backend Orders vẫn được bảo vệ.
- Payments không chấp nhận Orders token dù đi qua gateway.
- DPoP/mTLS-bound proofs được xác minh qua proxy trust contract.
- Không để `Authorization` header trong access logs/proxy tracing.

### 22.7. Test service-to-service/token exchange

~~~text
Given:
  T_orders valid for Orders, not Payments.

When:
  Orders forwards T_orders directly to Payments.
Then:
  Payments rejects.

When:
  Orders exchanges T_orders at AS for T_payments,
  and AS delegation policy allows it.
Then:
  T_payments has Payments audience and narrow scope.
  Payments accepts only after own validation/ACL.

When:
  AS denies exchange.
Then:
  Orders must not fall back to forwarding T_orders.
~~~

### 22.8. Test metadata được chuẩn hóa

Spring `OpaqueTokenIntrospector` có thể trả `aud` dưới dạng String/Collection và `exp` dưới dạng Instant tùy delegate. Test **đúng runtime types**. Nếu AS/formatter đổi schema, validator phải fail closed/alert, không tự nhận Number/object thành audience.

## 23. Case study: thương mại điện tử có bốn Resource Servers

### 23.1. Bối cảnh

Một hệ thống gồm:

- **Commerce AS** xác thực OAuth clients và quản lý opaque access token state.
- **Orders** đọc/tạo đơn hàng, audience `urn:example:api:orders`.
- **Payments** xem/thực hiện charge, audience `urn:example:api:payments`.
- **Inventory** đọc/điều chỉnh tồn kho, audience `urn:example:api:inventory`.
- **Reports** đọc/xuất báo cáo, audience `urn:example:api:reports`.
- **Gateway** route requests nhưng không biến Orders token thành token Payments.
- **shop-web** là OAuth client, **orders-service** là backend workload.

Đây là hệ thống giả lập. Token IDs/subjects/timestamps là giá trị minh họa; nếu copy vào test thời điểm khác phải tạo expiry hợp lệ.

### A. User đọc Orders bằng token dành Orders

Client xin:

~~~text
resource = urn:example:api:orders
scope = orders.read
~~~

AS phát `T_orders`. Orders introspection response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["urn:example:api:orders"],
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Orders kiểm active/issuer/aud/time/scope, sau đó ACL kiểm user-42 được đọc order 123. **Đúng audience không bỏ qua ACL**.

### B. User dùng `T_orders` để gọi Payments

~~~http
POST /api/payments/charge HTTP/1.1
Authorization: Bearer T_orders
~~~

Payments expected audience là `urn:example:api:payments`. Nếu AS trả active=true aud=Orders, Payments phải **401 invalid_token** hoặc token-level reject tương ứng. Không báo “thiếu scope” như nguyên nhân duy nhất nếu resource binding đã sai.

### C. AS caller-aware trả inactive cho Payments

~~~text
Orders caller introspects T_orders:
  active=true, aud=Orders

Payments caller introspects T_orders:
  active=false
~~~

AS bảo vệ metadata cross-resource. Payments không cần biết token thuộc Orders hay user nào; nó chỉ cần **không tạo Authentication**. Không dump raw response vào logs để suy lý do inactive.

### D. Payments token đúng audience nhưng thiếu `payments.charge`

~~~json
{
  "active": true,
  "aud": ["urn:example:api:payments"],
  "scope": "payments.read"
}
~~~

Giả định các claims issuer/time khác hợp lệ. Token là candidate hợp lệ cho Payments, nhưng route POST charge đòi `SCOPE_payments.charge`. Theo rule phù hợp, trả **403 insufficient_scope**, không cần revoke toàn token.

### E. Multi-audience token có Orders và Reports

~~~json
{
  "active": true,
  "aud": [
    "urn:example:api:orders",
    "urn:example:api:reports"
  ],
  "scope": "orders.read reports.read"
}
~~~

Orders có thể chấp nhận nếu AS policy cho phép và đủ scope; Reports cũng vậy. Payments từ chối. **Không chuyển aud array thành wildcard**; không vì có Reports mà được phép `reports.export`.

### F. Client gửi resource indicator tùy tiện

Client chỉ được đăng ký Orders nhưng gửi:

~~~text
resource = urn:example:api:payments
scope = payments.charge
~~~

AS kiểm client/resource/grant policy, không phát token charge chỉ vì request có URI hợp lệ. Nếu bị từ chối, **không fallback phát token all-audience** để tránh lỗi client.

### G. Orders gọi Inventory như service workload

Orders xử lý đơn hàng, cần trừ tồn kho. Không forward user `T_orders` sang Inventory.

Hướng phù hợp:

~~~text
orders-service obtains client-credentials token:
  aud = Inventory
  scope = inventory.adjust

Inventory introspects/validates token:
  client_id=orders-service
  aud=Inventory
  scope=inventory.adjust

Inventory performs domain inventory check.
~~~

Đây là quyền của workload, không tự biến workload thành user-42 hay cấp thêm quyền tài chính.

### H. Orders gọi Payments thay mặt user

Nếu chính sách đòi user context, Orders có thể xin token exchange:

~~~text
subject_token = T_orders
audience = Payments
scope = payments.charge
~~~

AS kiểm delegation/client/user policy rồi cấp `T_payments` hoặc từ chối. Orders chỉ gửi token được AS cấp cho Payments; **không sửa `aud` trong opaque token bằng code**.

### I. Gateway route nhầm Payments tới Orders

Client gửi `T_payments` vào `/api/payments/charge` nhưng gateway route nhầm sang Orders. Nếu Orders tự kiểm aud, nó sẽ từ chối `T_payments`, giảm route confusion. Nếu Orders chỉ tin `X-Authenticated: true` từ gateway, lỗi có thể nghiêm trọng.

### J. Shared Redis cache không partition audience

Orders cache `T_orders→active:true`, Payments lookup cùng key `hash(T_orders)` rồi dùng cached principal. Đây là lỗi cross-RS cache isolation. Sửa key theo issuer/RS caller/audience/policy và bảo vệ Redis access. **Không dựa vào token text trùng để chia sẻ decisions**.

### K. AS revoke nhưng Orders cache positive còn hạn

AS revoke `T_orders` nhưng Orders cache entry còn 15 giây. Token có thể được chấp nhận trong cửa sổ stale theo policy. Cần hard TTL/invalidation/revocation SLO; endpoint xuất dữ liệu nhạy cảm có thể yêu cầu fresh checks.

### L. Clock skew và milliseconds

AS trả `exp=1893456000` theo NumericDate seconds; một RS hiểu nhầm là milliseconds, RS khác hiểu là seconds. Hai APIs có kết quả khác nhau về expiry dù issuer/audience đúng.

**Chỉ dùng parser theo AS contract** và clocks UTC tin cậy, test `now>=exp`, missing/overflow/wrong-type. Audience validation không chữa time validation.

### M. Issuer staging trùng audience production

Token staging:

~~~text
iss = https://auth.staging.example.com
aud = urn:example:api:orders
~~~

Production Orders nếu chỉ check aud sẽ nhận nhầm. Phải kết hợp trusted issuer + audience và environment/tenant policy.

### N. Roles tenant-A bị dùng ở tenant-B

User-42 có `ROLE_ORDER_MANAGER` trong tenant-A. Token aud=Orders đúng. Request tới order tenant-B không được phép chỉ vì principal có role Manager. RS phải kiểm verified identity và tenant/object ACL.

### O. Raw `Host` header điều khiển expected audience

Anti-pattern:

~~~text
expectedAudience = "https://" + request.Host + "/orders"
~~~

Attacker thay `Host`/forwarded headers; expected audience không còn được quản lý bằng config. Dùng trusted expected audience và proxy forwarding policy.

### P. DPoP token bị coi là Bearer thuần

AS trả `cnf.jkt` cho token aud=Orders, nhưng RS cache active=true và bỏ DPoP proof. Attacker có token text nhưng không có khóa vẫn được chấp nhận.

**Audience và sender binding độc lập**: mỗi request phải được chứng minh đúng key/proof, không dùng cache positive để bỏ proof.

### Q. Credential introspection của Payments hết hạn

AS trả HTTP 401 cho `payments-rs-introspection`. Payments **không kết luận mọi Payments tokens revoked**. Fail closed, phân loại lỗi tích hợp, alert rotation và không lấy Orders caller credentials làm fallback để hỏi AS.

### R. Đổi định danh API không có migration plan

AS đổi `aud=urn:example:api:orders:v2`, RS vẫn expected `urn:example:api:orders`; tokens mới bị 401. Một team “sửa” bằng wildcard `orders*` khiến unrelated tokens lọt.

Cần migration theo version, allowlist chính xác có sunset date, AS/client rollout đồng bộ và regression tests.

### 23.2. Tổng kết case study

| Tình huống | Nguyên tắc bảo vệ |
| --- | --- |
| Token active nhưng sai API | Audience verification tại RS |
| Đúng API nhưng thiếu action | Exact scope/permission |
| AS callers khác nhau | Caller-specific introspection/metadata privacy |
| Service-to-service | Xin/exchange token audience downstream |
| Token nhiều audiences | AS policy và từng RS kiểm riêng |
| Gateway nhầm route | Backend verification, trusted assertions |
| Shared cache | Trust context partitioning |
| Revocation | Hard TTL, invalidation, AS consistency |
| Tenant/issuer crossing | Trusted issuer/tenant/object authorization |
| Sender-constrained token | Proof/mTLS validation mỗi request |
| Config/secret rotation | Tách AS caller identities, fail closed |

## 24. Ma trận kiểm thử audience riêng từng API

| Test | Đầu vào / trường hợp | Kỳ vọng |
| --- | --- | --- |
| Orders token ở Orders | `aud=Orders`, active/scope/ACL hợp lệ | Cho phép action tương ứng |
| Orders token ở Payments | `aud=Orders`, expected Payments | Từ chối, không tạo Authentication |
| Payments token ở Orders | `aud=Payments`, expected Orders | Từ chối |
| Inventory token ở Reports | `aud=Inventory`, expected Reports | Từ chối |
| Không có access token | Protected Orders API | 401, không gọi controller |
| Unknown opaque token | AS `active:false` | 401, không đọc claims |
| Revoked token | AS `active:false` | 401, không tạo principal |
| HTTP 200 inactive | `{"active":false}` | Không coi transport 200 là valid |
| Malformed `active` | `{"active":"true"}` | Strict validator phát hiện sai Boolean |
| Malformed JSON | AS trả HTML/invalid JSON | Fail closed |
| AS HTTP 401 | RS caller secret sai | Fail closed, phân loại caller-auth error |
| AS HTTP 403 | RS caller thiếu permission introspect | Fail closed |
| AS HTTP 429 | Upstream rate limit | Bounded backoff, không cấp quyền |
| AS HTTP 5xx | Dependency outage | Fail closed, không tạo principal |
| AS timeout | Không có positive cache còn hạn | Fail closed, report availability |
| AS TLS hostname mismatch | Untrusted endpoint/cert | Không tắt TLS verification |
| Redirect introspection sang host lạ | 302 cross-origin | Không gửi Bearer/Basic credentials sang origin lạ |
| Issuer đúng | `iss=trusted` | Tiếp tục kiểm audience |
| Issuer sai | `iss=attacker AS` | Từ chối |
| Issuer prefix collision | `https://auth.example.com.evil` | Từ chối |
| Issuer staging | `iss=staging`, aud=Orders | Production từ chối |
| Missing issuer | Contract yêu cầu `iss` | Từ chối |
| Audience đúng String | `aud="Orders"` theo config | Chấp nhận nếu các rule khác đạt |
| Audience đúng Collection | `aud=["Orders"]` | Chấp nhận |
| Multi-aud gồm Orders | `aud=["Orders","Reports"]` | Orders có thể chấp nhận nếu AS policy cho phép |
| Multi-aud không có Orders | `aud=["Reports","Inventory"]` | Orders từ chối |
| Audience thiếu | Không có `aud` | Từ chối theo explicit-aud contract |
| Audience null | `"aud":null` | Từ chối |
| Audience Number | `"aud":42` | Từ chối, không ép kiểu |
| Mixed aud array | `["Orders",123]` | Từ chối theo strict schema |
| Empty aud array | `[]` | Từ chối |
| Audience substring | `OrdersAdmin` khi expected Orders | Từ chối |
| URL prefix collision | `/orders-admin` | Từ chối |
| Wildcard audience | `aud=["*"]` | Không nhận wildcard như Orders |
| Audience URI normalization mismatch | Trailing slash/case khác | Theo exact canonical AS–RS contract |
| Multi-issuer same sub | `sub=user-42` ở AS A/B | Identity không gộp tùy tiện |
| Different tenant same aud | User role A request tenant B | Business ACL từ chối |
| Matching audience, no scope | Token thiếu `orders.read` | 403 route |
| Matching audience, wrong scope | Token `payments.read` tại Orders | Không có Orders authority |
| Scope substring | `orders.readonly` | Không match `orders.read` |
| Matching aud, wrong resource owner | User khác owner order | Deny 403/404 theo policy |
| Exp trong tương lai | `now<exp` | Tiếp tục policy checks |
| Exp đúng now | `now=exp` | Token expired, từ chối |
| Exp quá hạn | `now>exp` | Từ chối |
| Nbf tương lai | `now<nbf` | Từ chối |
| Exp milliseconds | Number 13 chữ số thay seconds | Không coi là token vô hạn |
| Exp malformed | `"exp":"not-date"` | Fail closed theo claim contract |
| Token cho Orders xin bằng resource indicator | `resource=Orders` | AS phát audience Orders khi grant hợp lệ |
| Client không được quyền Payments | Yêu cầu `resource=Payments` | AS từ chối policy |
| Unknown resource URI | `resource=unregistered` | AS từ chối, không cấp all-audience |
| Bỏ resource | AS default policy | Default hẹp, rõ, testable |
| Many resource indicators | Request Orders + Payments | AS policy kiểm, không gộp quyền tùy tiện |
| AS caller Orders hỏi Orders token | Caller-specific introspection | Đúng response contract |
| AS caller Payments hỏi Orders token | Cross-resource metadata | Inactive/limited theo AS caller policy |
| Cache key only token | Shared Orders/Payments | Test phát hiện nguy cơ cross-RS reuse |
| Cache separated by audience | Same token across RS | No cross-resource cache hit |
| Cache correct but too long | Token expired/revoked | Hard TTL/invalidation policy từ chối |
| Role policy changes | Old enriched principal cache | Invalidate/policy version |
| AS stale replica | Revoke chưa replicated | Detect lag, không lặp chấp nhận quá SLO |
| Gateway routes correctly | Orders path → Orders backend | Orders validator chạy |
| Gateway routes incorrectly | Payments path → Orders backend | Audience/route mismatch bị từ chối |
| Bypass gateway | Gọi backend trực tiếp | Backend vẫn enforce security |
| Spoofed X-Authenticated | Client gửi custom identity header | Không tin |
| Spoofed Host/X-Forwarded | Client thay hostname/audience | Expected aud không đổi |
| Service-only token | `aud=Inventory`, client=orders-service | Chỉ quyền workload được cấp |
| User Orders token forwarded | Orders → Payments với T_orders | Payments từ chối |
| Exchange approved | RFC 8693 exchange T_orders→T_payments | Token mới đúng Payments aud/scope |
| Exchange denied | AS không cấp T_payments | Không fallback chuyển T_orders |
| Token exchange over-broad scope | Request Payments admin scope | AS từ chối theo policy |
| DPoP-bound token, no proof | `cnf.jkt` nhưng request không proof | Từ chối nếu binding bắt buộc |
| DPoP proof key mismatch | Request signer khác `cnf.jkt` | Từ chối |
| mTLS-bound token cert mismatch | `cnf.x5t#S256` sai | Từ chối |
| Sender proof on cache hit | Cached active, proof sai | Từ chối |
| Credential rotation | Một RS còn secret cũ | Fail closed + alert riêng |
| AS outage | Cache miss, timeout | Không cấp quyền |
| Existing cache positive | Valid hard TTL, same context | Dùng theo policy |
| Existing cache stale | Hard TTL qua hạn | Không gia hạn quyền |
| Revocation event race | Old active response after invalidate | Không cache lại stale state |
| Logging credentials | Authorization/Basic/token form | Không ghi raw tokens |
| Error body privacy | Wrong-aud token | Không tiết lộ subject/aud/internal AS policy |
| Business side effect | POST bị 401/403 | Không charge/refund, không queue event |

### 24.1. Test ưu tiên bắt buộc

Một regression suite tối thiểu cần chứng minh:

1. **Wrong audience bị từ chối dù `active:true`**. Không chỉ test `active:false`.
2. **Đúng audience nhưng thiếu scope → authorization deny**, không tự nâng quyền.
3. **Admin/Payments không nhận Orders token** khi đi qua gateway và khi gọi backend trực tiếp.
4. **Client không được AS cấp token cho resource khác** chỉ vì gửi tham số `resource`.
5. **AS caller credentials tách riêng theo RS**, token state không bị nhầm với HTTP 401 upstream.
6. **Cache không tái sử dụng decisions giữa resources** hoặc sau expiry/revocation SLO.
7. **Token exchange phải qua AS policy**, không tự forward user token cross-audience.
8. **Business side effects không xảy ra** khi token/authority/ACL sai.

### 24.2. Không chỉ assert HTTP status

Một HTTP 401 hoặc 403 có thể được trả sau khi controller đã phát message vào queue, nếu authorization code bị đặt sai chỗ. Với Payments charge/export:

~~~text
Expected on rejected token:
  no charge created,
  no capture/refund executed,
  no payment event published,
  no sensitive data returned,
  no raw token logged.
~~~

Nên test qua HTTP/Spring Security chain và cả business side effects, không chỉ unit-test `checkAudience(...)`. Không test bằng production raw tokens hoặc credentials trong CI fixtures.

## 25. Checklist production: audience riêng cho từng API

### 25.1. AS resource registration và token issuance

1. **Resource registry:** Mỗi RS có một expected audience identifier duy nhất, ổn định và có owner?
2. **Resource indicators:** AS có hỗ trợ RFC 8707 `resource` cho client/flow liên quan, hoặc có mapping tương đương?
3. **Client grant:** AS chỉ phát token cho resources mà client/user/workload có quyền?
4. **Scope-resource binding:** AS không cấp `payments.charge` trong token dành riêng Orders do cấu hình sai?
5. **Default audience:** Khi client không gửi `resource`, default có được xác định và giới hạn?
6. **Unknown resource:** AS từ chối URI chưa đăng ký, không tự cấp wildcard audience?
7. **Multi-resource request:** AS có policy rõ về nhiều resource indicators, thay vì gộp scopes vô điều kiện?
8. **Token response:** Client biết cách lấy và lưu token riêng theo resource, không cần parse opaque string?
9. **Opaque token state:** AS lưu resource binding/audience/expiry đúng theo grant?
10. **Token revocation:** AS có cơ chế revoke và policy token family/refresh phù hợp?

### 25.2. RS authentication và audience

11. **Trusted AS:** Introspection URI/issuer từ cấu hình, kết nối TLS xác minh hostname?
12. **Introspection caller:** Mỗi RS có credentials phù hợp, least privilege và rotation riêng?
13. **No HTTP 200 confusion:** Chỉ chấp nhận token khi `active:true` thực sự?
14. **Verified metadata:** `aud/iss/exp` lấy từ AS response đã xác minh, không từ token prefix/header?
15. **Explicit-aud contract:** RS biết `aud` có bắt buộc hay dựa trên caller-bound AS policy được chứng minh?
16. **Exact equality:** Audience so đúng identifier, không substring, regex hoặc wildcard?
17. **String/collection:** Parser xử lý `aud` đúng schema, từ chối malformed types?
18. **Issuer validation:** `iss` đúng AS đáng tin; staging token không vào production?
19. **Expiry:** `now>=exp` bị từ chối; Unix seconds/Instant nhất quán?
20. **Not-before:** `nbf` nếu dùng được kiểm chính xác?
21. **Authority mapping:** Scope `orders.read` chỉ thành quyền Orders tương ứng?
22. **403 semantics:** Token đúng audience nhưng thiếu action bị từ chối theo scope/ACL?
23. **No guessed audience:** RS không tạo expectedAudience từ `Host/X-Forwarded-Host` untrusted?
24. **Provider integration:** Custom `OpaqueTokenIntrospector` thực sự được Spring SecurityFilterChain sử dụng?
25. **Fallback chain:** Các routes ngoài `/api/**` có chain/policy phù hợp, không bị bỏ trống?

### 25.3. Multi-RS architecture

26. **Gateway routes:** Path mapping/rewrites gắn đúng service; no client-controlled audience mapping?
27. **Backend validation:** Trực tiếp gọi backend vẫn phải qua token/audience checks hoặc trusted assertion contract?
28. **No plain headers:** Không tin `X-User/X-Roles/X-Authenticated` từ client như bằng chứng xác thực?
29. **Service-to-service:** Orders không forward user `T_orders` tới Payments/Inventory khi aud không khớp?
30. **Client Credentials:** Workload xin token cho đúng downstream resource và scope hẹp?
31. **Token Exchange:** Nếu dùng RFC 8693, AS kiểm subject/actor/delegation/scope/audience policy?
32. **No exchange fallback:** AS không cho phép exchange thì không gửi nguyên token khác audience?
33. **Actor audit:** Delegated user và calling workload có identity riêng?
34. **Multi-audience:** Nếu AS phát, có risk review cho blast radius/cross-RS cache?
35. **Resource separation:** Payments/refund/admin không dùng chung audience rộng chỉ vì cùng issuer?
36. **Tenant:** Verified user/tenant membership và object ACL được kiểm độc lập với aud?
37. **Environment:** Issuer/resource identifier/clients/credentials staging và prod không bị lẫn?
38. **Migration:** Rename/split/merge audience có plan AS–client–RS rollout và sunset?

### 25.4. Sender constraint, cache và revocation

39. **DPoP/mTLS:** `cnf.jkt`/`cnf.x5t#S256` được xử lý theo request-level proof/cert policy?
40. **Cache HIT proof:** Cache active không cho phép bỏ qua sender binding ở request mới?
41. **Cache context:** Cache key có trusted issuer, RS caller, expected audience và policy version?
42. **Cache privacy:** Không dùng raw token làm cache key hoặc metric label?
43. **Cache TTL:** Positive cache hard TTL không vượt `exp` theo RFC 7662?
44. **Revocation SLO:** Đo token revoked trở nên inactive qua mọi RS/regions?
45. **Invalidation:** Khi revoke/role change, events và stale load races được xử lý?
46. **No negative-error conflation:** AS 401/429/5xx/timeout không bị cache thành token `active:false`?
47. **AS HA:** AS replicas không trả state cũ quá consistency SLO?
48. **Fail closed:** Không có verified decision còn hạn thì không cấp Authentication?

### 25.5. Vận hành và kiểm thử

49. **Error classification:** Sai audience 401, thiếu scope 403, AS outage theo API contract và handlers?
50. **No secrets in logs:** Không ghi Authorization Bearer, Basic credentials hoặc raw introspection response?
51. **Metrics:** Có thống kê audience mismatches theo RS mà không lộ token/PII?
52. **Tests per API:** Unit test wrong audience dù `active:true` cho Orders, Payments, Inventory?
53. **AS issuance tests:** Client không thể xin token resource không được đăng ký/phê duyệt?
54. **Gateway tests:** Path rewrite sai/direct backend request không bypass audience?
55. **Exchange tests:** Token exchange audience/scope/actor được kiểm ở cả AS và downstream RS?
56. **Cache isolation tests:** Shared Redis không reuse Orders principal tại Payments?
57. **High-risk action tests:** Token sai audience/scope/tenant không gây charge/refund/queue side effect?
58. **Upgrade regression:** Spring Security/AS/gateway upgrade giữ nguyên validation semantics?
59. **Credential rotation:** Mỗi RS có runbook và test AS caller auth trước cache TTL hết?
60. **Owner:** Đã xác định nhóm chịu trách nhiệm audience registry, AS policy, client acquisition và RS validators?

## 26. Kết luận

**Audience riêng từng API** là một trong những biện pháp cốt lõi để ngăn opaque access token đã được cấp cho một Resource Server bị sử dụng trái phép tại Resource Server khác. Khi hệ thống có nhiều APIs dùng chung Authorization Server, **`active:true` chỉ là điều kiện cần, không phải giấy thông hành cho mọi resource**.

Những nguyên tắc quan trọng:

1. **Mỗi API có expected audience ổn định:** Orders, Payments và Inventory không tự dùng chung audience chỉ vì cùng gateway/issuer.
2. **AS cấp theo resource policy:** RFC 8707 giúp client yêu cầu token cho một resource, nhưng AS vẫn phải kiểm client/grant/scope và lựa chọn audience thực tế.
3. **RS kiểm audience đúng ngữ nghĩa:** Với opaque token, RS đọc metadata từ introspection đáng tin, so exact identifier, và từ chối token sai resource ngay cả khi `active:true`.
4. **Audience khác scope:** Đúng API chưa đủ để charge/refund; còn phải có scope/action permission và business ACL đúng tenant/bản ghi.
5. **Gateway không cấp quyền thay backend theo mặc định:** Nếu gateway là trust boundary, assertion/identity propagation phải được bảo vệ; đừng tin plain headers.
6. **Service-to-service cần token cho downstream:** Dùng Client Credentials hoặc AS-backed token exchange RFC 8693 theo policy; không forward user token sai audience rồi bỏ validator.
7. **Cache không được trộn contexts:** Positive introspection cache của Orders không tự áp cho Payments; key có issuer/caller/audience/policy và hard TTL giới hạn bởi `exp`.
8. **Revocation và sender constraint vẫn áp dụng:** Token đúng audience nhưng revoked, expired hoặc thiếu DPoP/mTLS proof vẫn phải bị từ chối.
9. **Fail closed và đo được:** AS outage không làm audience validator biến mất; cross-resource tests/metrics giúp phát hiện lỗi sớm.

Mô hình xử lý rút gọn:

~~~text
Client obtains T_resource from trusted AS
   -> Client sends T_resource to its intended API
   -> RS authenticated introspection / trusted token verification
   -> active=true AND trusted issuer
   -> aud includes exact expected resource identifier
   -> exp/nbf/sender binding verified
   -> required scope/authority verified
   -> tenant and object-level ACL verified
   -> allow or reject, sanitized audit
~~~

**Bài học thiết kế:** Luồng đáng tin không hỏi “token này có hợp lệ ở đâu đó không?”, mà hỏi **“token này được AS cấp cho chính resource đang nhận request và hành động này hay không?”**. Trả lời đúng câu hỏi đó giúp nhiều Resource Servers dùng chung AS mà vẫn giữ ranh giới quyền riêng.

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud`, introspection caller authorization, caching/freshness.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, cấp token có resource restriction và `invalid_target`.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange grant, `audience`/`resource`, delegated tokens, actor semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/client roles, scope, access tokens và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport, `invalid_token`, `insufficient_scope` challenges.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation và ý nghĩa propagation.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): issuer, audience, subject và NumericDate conventions.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): token audience validation trong OAuth JWT access tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS certificate-bound token validation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): request-level proof và sender binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): audience restriction, token theft và defense in depth.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, principal và authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, scope/role policy.
- [Spring Security — Java Configuration / Multiple SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `securityMatcher`, `requestMatchers`, fallback.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): runtime properties, credentials và environment configuration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): audience/scope không thay kiểm quyền trên object.
