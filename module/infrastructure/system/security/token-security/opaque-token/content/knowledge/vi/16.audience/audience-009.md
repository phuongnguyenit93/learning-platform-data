# Chính sách audience

## 1. Chính sách audience giải quyết vấn đề gì?

Trong OAuth 2.0, **access token** là credential mà một **OAuth client** dùng để truy cập **Resource Server (RS)**. **Authorization Server (AS)** quyết định có phát hành token hay không, token có những quyền nào và token được dùng tại đâu. **Audience** là tập bên nhận/tài nguyên mà token được phát hành hướng đến.

Một **chính sách audience** (*audience policy*) là tập quy tắc mà AS và RS áp dụng để trả lời:

1. **Client nào** được yêu cầu token cho **Resource Server nào**?
2. Với resource đó, **scope nào** và **grant nào** được cấp?
3. Token được cấp có thể phục vụ **một hay nhiều audience**, trong **issuer/tenant** nào?
4. Khi RS nhận token, điều kiện nào chứng minh nó **đúng audience**, chưa hết hạn, chưa bị thu hồi và có quyền thực hiện request?

Giả sử hệ thống thương mại có ba API:

~~~text
Orders API:    https://api.example.com/orders
Payments API:  https://api.example.com/payments
Reports API:   https://api.example.com/reports
~~~

Client `shop-web` xin opaque access token để đọc đơn hàng tại Orders API. Một token được AS cấp với audience **Orders** không mặc nhiên sử dụng được tại **Payments**, dù token đang `active: true` và hai API cùng tin một AS.

**Nguyên tắc:** *Token được cấp cho API nào thì chỉ API thuộc audience đã được phép mới được sử dụng token đó.* Audience giới hạn **nơi sử dụng**, scope giới hạn **nhóm thao tác**, còn kiểm tra quyền nghiệp vụ giới hạn **dữ liệu cụ thể**.

Bài thuộc chương **Audience** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung giải thích cách thiết kế và thực thi chính sách audience cho **opaque access token**, từ token issuance qua OAuth 2.0, Resource Indicators, introspection, cache, thu hồi và khả năng chịu lỗi; đồng thời đối chiếu với JWT access token.

## 2. Audience khác scope, issuer và client ở điểm nào?

Một phản hồi introspection minh họa:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

| Thuộc tính | Trả lời câu hỏi | Có thể thay thế audience không? |
| --- | --- | --- |
| `aud` | Token này được phát hành **cho Resource Server nào**? | Chính là ràng buộc bên nhận |
| `scope` | Token được làm **những thao tác nào**? | **Không**; `orders.read` không chứng minh token được cấp cho Orders API |
| `iss` | **Authorization Server nào** phát hành token? | **Không**; một AS có thể phục vụ nhiều RS |
| `client_id` | **Ứng dụng nào** đã được cấp token? | **Không**; cùng client có thể xin token cho nhiều API |
| `sub` | Chủ thể của quyền truy cập theo grant/hợp đồng? | **Không**; user/service identity không là audience |
| `active` | Token còn hoạt động **theo AS**? | **Không** nếu AS không có chính sách `active` ràng buộc với RS caller |
| `exp` | Token hết hạn lúc nào? | **Không**; token còn hạn vẫn có thể sai audience |

Với grant `client_credentials`, một token thường đại diện cho **dịch vụ** chứ không phải người dùng cuối. Không mặc định `sub` có user ID, và không dùng `client_id` của ứng dụng để suy ra audience.

**Hợp đồng audience không nhất thiết là một URL HTTP có thể truy cập.** Nó có thể là một URI hoặc định danh ổn định do tổ chức đăng ký. Quan trọng là AS và RS thống nhất **giá trị canonical, phạm vi ý nghĩa và quy tắc so khớp**.

## 3. Nguy cơ khi không có chính sách audience

### 3.1. Token substitution: token đúng nhưng đưa sai nơi

Client có token `T-orders` cho Orders API. Kẻ tấn công lấy được token hoặc client cấu hình sai rồi gửi đến Payments API.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant P as Payments API
    participant AS as Authorization Server
    C->>P: Bearer T-orders (dành cho Orders)
    P->>AS: Introspection T-orders
    AS-->>P: active=true, aud=Orders, scope=orders.read
    alt Payments kiểm tra audience đúng
        P-->>C: 401 invalid_token / từ chối token
    else Payments chỉ kiểm tra active
        P-->>C: Có nguy cơ chấp nhận token sai API
    end
~~~

Đường đi không an toàn tạo **token substitution** hoặc **confused deputy**: Resource Server cho một token đang hoạt động quyền ở sai ngữ cảnh.

### 3.2. Cùng scope string không có nghĩa cùng audience

Orders API và Reports API có thể cùng dùng tên scope `read`. Token `read` dành cho Orders không được dùng cho Reports chỉ vì chuỗi scope trùng nhau. Khi tên scope chung được tái sử dụng, việc ràng buộc audience càng quan trọng.

### 3.3. Mở rộng phạm vi khi token bị lộ

Một Bearer token hoạt động nếu bị đánh cắp có thể bị kẻ khác sử dụng tại các RS mà token được cấp. **Giới hạn audience** giảm nơi token có giá trị; nó không ngăn việc sử dụng trái phép **tại chính RS hợp lệ**. Vì vậy còn cần bảo vệ credential, scope tối thiểu, TTL phù hợp, thu hồi và sender-constrained token nếu áp dụng.

## 4. Thiết kế định danh audience trong tổ chức

Chính sách tốt bắt đầu từ **danh mục Resource Server và audience identifier** được quản trị, không từ chuỗi client tự đặt:

~~~yaml
# Minh họa Client Registry / Resource Registry nội bộ, không phải schema chuẩn
resources:
  orders:
    audience: https://api.example.com/orders
    scopes:
      - orders.read
      - orders.write
  payments:
    audience: https://api.example.com/payments
    scopes:
      - payments.read
      - payments.charge
  reports:
    audience: https://api.example.com/reports
    scopes:
      - reports.read
~~~

Nên xác định:

- **Một identifier rõ nghĩa cho mỗi RS hoặc nhóm tài nguyên có cùng ranh giới tin cậy.**
- **Đúng issuer/tenant** mà audience có hiệu lực; không xem chuỗi audience giống nhau ở hai AS là bằng chứng tương đương.
- **Scope hợp lệ cho audience**, tránh cấp `payments.charge` trong token chỉ hướng đến Orders.
- **Client/grant được dùng audience đó** và quy tắc người dùng đồng ý nếu grant liên quan.
- **Chính sách token nhiều audience**, default audience, thời hạn và chế độ Bearer/sender-constrained.
- **Cách chuyển đổi/migration** khi đổi host, đường dẫn hoặc cấu trúc API mà không vô tình mở rộng quyền.

### 4.1. Không dùng so khớp gần đúng

Ví dụ:

~~~text
expected = "https://api.example.com/orders"
actual   = "https://api.example.com/orders-admin"

actual.startsWith(expected)   # không phải điều kiện bảo mật
actual == expected            # false
~~~

Không tự coi hai audience là tương đương chỉ vì:

1. Cùng domain hoặc cùng IP/load balancer.
2. Chuỗi có tiền tố `https://api.example.com`.
3. Khác một dấu `/`, chữ hoa/chữ thường hoặc đường dẫn mà chưa có mapping canonical.
4. Nằm dưới cùng một API gateway.
5. Client gửi `X-Audience`, `X-Resource` hoặc tham số tự khai báo trong request.

Nếu cần alias do thay đổi hostname, hãy cấu hình **danh sách identifier được chấp nhận có giới hạn, thời hạn và chủ sở hữu rõ ràng**, thay vì cho phép wildcard rộng. Audience không nên được biểu diễn bằng biểu thức khớp mọi API.

## 5. Chính sách audience lúc phát hành access token

**Authorization Server** phải quyết định audience từ những nguồn đáng tin:

| Nguồn | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| **Client Registry** | `shop-web` được phép dùng Orders, không được dùng Payments Charge | Client và grant có quyền xin audience không? |
| **Resource Registry** | Orders audience ↔ `orders.read`/`orders.write` | Audience có hợp lệ, scope có thuộc resource không? |
| **Grant / consent** | Người dùng đồng ý đọc đơn hàng | Consent có bao phủ quyền ở resource này không? |
| **Tenant / issuer** | Tenant A chỉ gọi API thuộc tenant A | Có vượt ranh giới tenant hoặc trust domain không? |
| **Risk policy** | Quyền thanh toán cần caller/độ bảo đảm cao hơn | Có cần hạn chế TTL, scope hoặc yêu cầu xác thực mạnh hơn? |
| **Yêu cầu client** | `resource=https://api.example.com/orders` | Đây chỉ là **yêu cầu**, không phải sự cho phép |

Một quy tắc tổng quát:

~~~text
allowed = (
    client_active
    AND grant_allowed_for_client
    AND requested_resource_registered
    AND resource_allowed_for_client_and_tenant
    AND requested_scopes_permitted_for_resource
    AND consent_or_grant_policy_satisfied
    AND additional_security_policy_satisfied
)

if not allowed:
    reject_token_request()
else:
    issue_token_with(approved_audience, approved_scope, expiry, grant_binding)
~~~

AS có thể từ chối hoặc chỉ cấp một tập quyền hẹp hơn theo hợp đồng OAuth. **Không lấy mọi scope/audience client nêu rồi sao chép nguyên vào Token Store** nếu chưa có quyết định cấp phép.

### 5.1. Resource Indicators theo RFC 8707

RFC 8707 định nghĩa tham số `resource` để client cho biết **tài nguyên đích mong muốn**, khi AS hỗ trợ. Ví dụ một confidential client xin token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.com%2Forders
~~~

AS cần kiểm tra URI resource, đăng ký client, grant, scope và quyền theo tenant. RFC 8707 có lỗi `invalid_target` cho resource indicator không hợp lệ/không được chấp nhận theo chuẩn và ngữ cảnh endpoint. Một AS không hỗ trợ extension có thể xử lý khác theo hợp đồng của nó; không giả định mọi sản phẩm đều hỗ trợ `resource`.

**Không dùng `resource` như URL AS sẽ tự động fetch.** Client có thể cung cấp dữ liệu không tin cậy; resource registry/allowlist phải ngăn lạm dụng URL tùy ý và bảo đảm nó không trở thành đường SSRF hoặc cách lách chính sách API.

### 5.2. Nếu client không gửi resource?

Một số AS có resource/audience **mặc định theo client/grant**, số khác yêu cầu resource được chỉ rõ. Chính sách phải nêu:

- Client nào có audience mặc định, audience đó là gì.
- Có cho phép dùng nhiều audience mặc định không; nếu có, lý do và phạm vi.
- Request thiếu resource được gán audience duy nhất hay **bị từ chối**.
- Có ngăn audience rộng kiểu “mọi API cùng issuer” hay không.

**Không có quy tắc OAuth nói rằng không gửi `resource` thì token được dùng tại mọi RS.** Không nên cấp token mặc định quá rộng vì muốn đơn giản hóa tích hợp.

## 6. Authorization Code + PKCE, Client Credentials và refresh

Mỗi grant có nguồn quyền khác nhau, nên chính sách audience cũng cần xét đúng ngữ cảnh.

### 6.1. Authorization Code + PKCE

Client xin quyền truy cập **với sự tham gia của người dùng**:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token Store
    C->>AS: /authorize: scope + resource + PKCE
    AS->>U: Xác thực và consent theo chính sách
    U-->>AS: Chấp thuận quyền đã chọn
    AS->>AS: Ràng buộc code với client, redirect_uri, PKCE, grant
    C->>AS: /token: code + code_verifier (+ client auth nếu confidential)
    AS->>AS: Xác minh code, client, grant, resource, scope
    AS->>S: Lưu token gắn approved audience / scope / exp
    AS-->>C: Opaque access token
~~~

Khi một client được phép xin Orders nhưng **không** được xin Payments, việc user đăng nhập hoặc đồng ý một scope không cho phép vượt ranh giới resource đã đăng ký. AS phải ràng buộc grant vào audience/resource theo chính sách; không nhận một yêu cầu đổi code làm thay đổi audience ngoài phạm vi đã được phê duyệt.

PKCE bảo vệ authorization code; **PKCE không thay thế audience validation**. Với confidential client, AS còn yêu cầu client authentication khi cấu hình.

### 6.2. Client Credentials

Trong luồng dịch vụ gọi dịch vụ, AS xác thực confidential client và kiểm tra **resource/scope được đăng ký cho client đó**:

~~~text
client_id = nightly-report-worker
grant_type = client_credentials
requested resource = https://api.example.com/reports
requested scope = reports.read
~~~

AS có thể cấp token Reports cho service này nhưng từ chối `payments.charge`. **Danh tính client đã được xác thực không đồng nghĩa được cấp audience bất kỳ.**

### 6.3. Refresh Token

Một refresh token gắn với grant/client đã được cấp quyền trước đó. Khi client làm mới:

- AS kiểm tra trạng thái refresh token, ràng buộc client, rotation/replay và chính sách hiện tại.
- Scope yêu cầu khi refresh **không được mở rộng vượt phạm vi được cấp ban đầu** theo RFC 6749.
- Audience/resource mới **không được tự mở rộng vượt giới hạn grant**; khi cần quyền tới API mới phải tuân chính sách cấp quyền tương ứng.
- Access token mới có thể có TTL và audience cụ thể theo quyết định AS; không tự sao chép audience cũ nếu grant/chính sách đã bị thu hẹp.

Nếu muốn gọi một API khác, ưu tiên **xin token mới đúng audience** qua grant/consent phù hợp thay vì “sửa audience” của token đã phát hành.

## 7. Chính sách một audience hay nhiều audience?

OAuth không cấm một token có nhiều audience khi hệ thống thật sự cần và AS/RS hỗ trợ. Nhưng **mỗi audience bổ sung làm tăng số nơi token có giá trị**.

| Thiết kế | Ưu điểm | Rủi ro / điều kiện |
| --- | --- | --- |
| **Mỗi access token có một audience** | Phạm vi nhỏ, giảm token substitution, cache và kiểm soát scope rõ | Client có thể cần nhiều token cho nhiều RS |
| **Token có nhiều audience** | Giảm số lần xin token trong một số workflow | Token lộ ảnh hưởng nhiều RS; scope có thể chồng chéo; khó thu hồi theo API |
| **Audience nhóm API có ranh giới tin cậy chung** | Thuận tiện khi một nhóm dịch vụ thực sự chia sẻ chính sách | Cần chứng minh cùng mô hình quyền; không chọn nhóm chỉ vì cùng gateway/domain |
| **Token exchange/delegation có kiểm soát** | Đổi token hướng tới downstream RS theo chính sách | Cần grant/delegation rõ, tránh cho token downstream quyền quá rộng |

Ví dụ token nhiều audience:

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

Orders API và Reports API phải **độc lập kiểm tra audience, scope và quyền nghiệp vụ**. Việc `aud` có tên Reports không đồng nghĩa token có mọi quyền Reports. Scope không là ACL trên từng bản ghi.

**Khuyến nghị thiết kế:** chọn **token riêng theo audience** làm mặc định cho các API có trust boundary và dữ liệu khác nhau. Chỉ cấp nhiều audience khi có use case rõ, review bảo mật, chính sách được ghi nhận và kiểm thử cả truy cập chéo.

## 8. Opaque token lưu audience ở đâu?

Với **opaque reference token**, chuỗi token thường là handle ngẫu nhiên khó đoán. AS quản lý trạng thái token nội bộ:

~~~text
token = BASE64URL(CSPRNG(32 bytes))
token_lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[token_lookup_key] = {
    issuer: "https://auth.example.com/realms/commerce",
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-104",
    audiences: ["https://api.example.com/orders"],
    granted_scopes: ["orders.read"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

Đây là **mã giả mô hình dữ liệu**, không phải schema hoặc format được RFC 6749 bắt buộc. CSPRNG giúp token có entropy cao; HMAC làm chỉ mục có thể giảm lưu raw Bearer token. AS phải bảo vệ khóa tra cứu, quyền đọc Token Store, metadata và quy trình rotation.

**Các bất biến quan trọng:**

1. Audience trong Token Store là **audience đã được AS phê duyệt**, không phải bản sao vô điều kiện của request.
2. Granted scope chỉ thuộc phạm vi resource mà token được cấp.
3. Khi AS truy vấn token, audience phải liên kết với **đúng issuer, client/grant và trạng thái token**.
4. Token bị hết hạn/thu hồi không được hợp lệ chỉ vì `aud` vẫn đúng.
5. Client/RS không có quyền chỉnh audience trong bản ghi bằng cách sửa token text.

Nếu AS chuyển sang database khác hoặc đổi format handle, **RS vẫn kiểm tra audience qua hợp đồng xác minh tin cậy**. Format opaque nội bộ không phải căn cứ chính sách.

## 9. Introspection theo RFC 7662 và metadata audience

RS nhận opaque access token rồi hỏi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Credential trong ví dụ là của RS được AS cho phép introspect**, không phải secret của browser/client phát sinh yêu cầu gốc. `token_type_hint` là gợi ý tùy chọn, không chứng minh audience hoặc hiệu lực token.

AS có thể trả:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com/realms/commerce",
  "aud": ["https://api.example.com/orders"],
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

Trong **RFC 7662**:

- `active` là Boolean **bắt buộc** khi introspection thành công.
- `aud` là **chuỗi hoặc danh sách chuỗi**, và là trường **tùy chọn** theo RFC.
- `iss`, `scope`, `client_id`, `sub`, `exp` cũng là metadata tùy chọn.
- Nếu RS cần `aud`, hợp đồng AS–RS phải yêu cầu trả trường này **hoặc** bảo đảm audience bằng cơ chế caller-bound được định nghĩa rõ.
- `scope` khi có là chuỗi các scope cách nhau bằng dấu cách, không mặc định mảng JSON.

AS có thể trả `{"active": false}` cho token không tồn tại, đã hết hạn, đã bị thu hồi hoặc trường hợp không được phép tiết lộ trạng thái. **HTTP 200 với `active: false` vẫn là token bị từ chối**.

Một timeout, TLS error, HTTP 5xx hay lỗi credential introspection của RS là **lỗi xác minh/hạ tầng**, không phải token `active:true`.

### 9.1. AS phân quyền caller introspection

AS cần xác thực và phân quyền **Resource Server đang hỏi**; introspection không nên là dịch vụ cho bất kỳ caller nào tra token rồi biết subject, scope và audience.

Có hai mô hình được thiết kế:

1. **Metadata-aware:** AS trả `active:true` và danh sách `aud` cho RS được phép tra cứu; RS phải tự so expected audience.
2. **Audience-aware theo caller:** AS suy ra audience từ danh tính RS đã xác thực; với token không thuộc audience này, AS **có thể** trả `active:false` hoặc không tiết lộ metadata theo chính sách.

**Điểm chính xác của chuẩn:** RFC 7662 **không bắt buộc** AS luôn trả `active:false` nếu token không dành cho caller. Audience-aware filtering là **chính sách triển khai**, không được mặc định khi tích hợp một AS bất kỳ.

Thiết kế phòng thủ nhiều lớp có thể dùng **cả hai**: AS phân vùng metadata theo RS caller, RS vẫn đối chiếu audience từ kết quả được tin cậy.

## 10. RS kiểm tra audience trước khi chấp nhận token

Trong Orders API, expected audience phải đến từ **cấu hình tin cậy**:

~~~text
trusted_issuer    = "https://auth.example.com/realms/commerce"
expected_audience = "https://api.example.com/orders"
required_scope    = "orders.read"
~~~

Quy trình:

~~~mermaid
flowchart TD
    R[HTTP Request với opaque Bearer token] --> I{Introspection tin cậy hoặc cache còn hạn?}
    I -->|Không xác minh được| UNAVAILABLE[Lỗi hạ tầng; fail closed]
    I -->|Có| A{active là Boolean true?}
    A -->|Không| E401[401 invalid_token]
    A -->|Có| X{Issuer và audience đúng policy?}
    X -->|Không| E401
    X -->|Có| T{Thời hạn / sender constraint hợp lệ?}
    T -->|Không| E401
    T -->|Có| S{Có scope endpoint yêu cầu?}
    S -->|Không| E403[403 insufficient_scope]
    S -->|Có| B{Quyền nghiệp vụ trên dữ liệu?}
    B -->|Không| E403
    B -->|Có| OK[Xử lý request]
~~~

### 10.1. Chuẩn hóa đúng kiểu `aud`

Mã giả:

~~~text
function normalize_audience(aud):
    if aud is nonempty string:
        return set_of(aud)
    if aud is nonempty array and every element is nonempty string:
        return set_of(aud)
    return INVALID

audiences = normalize_audience(introspection.aud)
if audiences == INVALID:
    reject_invalid_token()
if expected_audience not in audiences:
    reject_invalid_token()
~~~

**So khớp đúng identifier**, không dùng substring, wildcard vô điều kiện hay prefix hostname. Nếu API hỗ trợ nhiều expected audience, danh sách đó phải được quản trị và giới hạn theo endpoint/tenant; không lấy bất kỳ chuỗi nào client tự gửi.

### 10.2. Mã giả toàn bộ token acceptance policy

~~~text
function authenticate_at_orders_api(bearer, request):
    if bearer is absent_or_malformed:
        return 401

    result = introspect_trusted_as_or_use_valid_context_cache(bearer)
    if result is network_or_protocol_failure:
        return 503  # fail closed, không tạo Authentication

    if result.active is not Boolean true:
        return 401
    if not trusted_issuer_or_equivalent_endpoint_binding(result):
        return 401
    if not expected_audience_or_verified_caller_binding(result):
        return 401
    if expired_or_not_yet_valid_or_sender_constraint_failed(result, request):
        return 401

    caller = map_verified_user_or_client_identity(result)
    granted = parse_exact_scope_tokens(result.scope)
    if "orders.read" not in granted:
        return 403
    if not business_acl_allows(caller, request.order_id):
        return 403

    return allow_request()
~~~

**Không đồng nhất lỗi thiếu scope với sai audience.** Token hợp lệ nhưng thiếu scope thường là **403**; token không dành cho RS là token không được chấp nhận tại RS đó, thường là **401** theo Bearer token handling.

## 11. Nếu introspection không trả `aud`?

Đây là tình huống bình thường về mặt **định dạng RFC 7662**, vì `aud` là trường tùy chọn:

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "shop-web",
  "exp": 1893456000
}
~~~

RS **không được** suy ra `aud=Orders` chỉ vì có `orders.read`. Có các lựa chọn:

- **Ưu tiên:** thỏa thuận để AS trả `aud`, RS kiểm tra exact match.
- **Hợp đồng audience-aware theo RS caller:** AS xác thực `orders-rs` và **chỉ trả `active:true` cho token thuộc Orders**. RS có thể dựa trên ràng buộc này **nếu AS cam kết, cấu hình được kiểm soát và có test cross-audience**.
- **Không có bảo đảm:** RS **không chấp nhận token** và báo lỗi tích hợp, thay vì tự parse chuỗi opaque hay lấy `resource` từ request chưa tin cậy.

Tương tự, `iss` cũng tùy chọn theo RFC 7662. Nếu AS đã được chọn qua endpoint tin cậy **và** có bảo đảm chỉ introspect token của issuer tương ứng, policy có thể dùng ràng buộc nguồn theo endpoint; nếu hợp đồng đòi `iss`, RS phải so nó với issuer đã cấu hình. **Không tự suy issuer từ token opaque**.

Trong một hệ thống sản xuất, hợp đồng AS–RS nên ghi rõ:

| Điều kiện | Bảo đảm AS | Nghĩa vụ RS |
| --- | --- | --- |
| Token state | Trả `active` Boolean có nghĩa được định nghĩa rõ | Chỉ chấp nhận `true` |
| Audience | Trả `aud` hoặc ràng buộc caller với audience đã đăng ký | So khớp hoặc xác minh bảo đảm caller-bound |
| Issuer | Nguồn phát hành/endpoint đúng tenant | Chỉ tin endpoint/issuer được phép |
| Scope | Trả granted scope cần thiết cho authorization | Không tạo quyền từ requested scope của client |
| Expiry | AS xử lý hết hạn; trả `exp` nếu policy cần | Không cache quá hạn và kiểm tra metadata thời gian |
| Revocation | Thay đổi trạng thái theo chính sách | Chấp hành TTL và mục tiêu độ trễ thu hồi |
| Failure | Phân biệt token inactive với lỗi hạ tầng | Không fail open |

## 12. Resource Server trong Spring Security

Spring Security có thể xử lý opaque token bằng `OpaqueTokenIntrospector`. Ví dụ Spring Boot cấu hình introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Credential RS phải được lưu tại backend, lấy từ secret manager/cấu hình runtime an toàn. Ví dụ trên giả định AS hỗ trợ Basic; nếu AS dùng mTLS hoặc JWT client authentication, cần cấu hình introspector/HTTP client thích hợp.

### 12.1. Bảo vệ endpoint bằng scope

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Spring Security thường ánh xạ scope từ introspection thành authorities có tiền tố `SCOPE_`. **Nhưng cấu hình kiểm tra scope không tự bảo đảm kiểm tra audience/issuer theo policy của ứng dụng**; cần thêm validation bắt buộc khi introspect.

### 12.2. Kiểm tra audience trước Authentication

Một wrapper logic quanh `OpaqueTokenIntrospector` có thể:

~~~text
function validating_introspector(raw_token):
    principal = trusted_delegate_introspector.introspect(raw_token)
    attrs = principal.attributes

    require trusted_issuer_binding(attrs["iss"], trusted_endpoint)
    require exact_audience_match(attrs["aud"], EXPECTED_ORDERS_AUDIENCE)
    require time_and_sender_policy_pass(attrs)

    return principal  # Chỉ map scope đã được AS xác minh thành authorities
~~~

Đây là **pseudocode**, không phải mã Java biên dịch sẵn. Nếu contract AS dùng audience-aware caller binding thay vì trả `aud`, lớp wrapper phải kiểm tra đúng bảo đảm đó. Các validation này cần chạy **trước khi Authentication được chấp nhận** trên mọi protected route.

RS vẫn phải kiểm tra quyền trên từng đơn hàng/tenant ở tầng nghiệp vụ, tránh Broken Object Level Authorization (BOLA/IDOR).

## 13. Chính sách audience khi có nhiều tenant và issuer

Một công ty có thể dùng nhiều issuer:

~~~text
Commerce tenant:
  trusted issuer: https://auth.example.com/realms/commerce
  Orders aud:     https://api.example.com/commerce/orders

Partner tenant:
  trusted issuer: https://partners.example.com/oauth
  Orders aud:     https://api.example.com/partners/orders
~~~

**Không nên** nhận một chuỗi opaque token rồi gửi nó đến **mọi AS** để hỏi “ai chấp nhận token này?”. Cách thử lần lượt làm lộ Bearer token sang AS không liên quan, tăng tải và có thể tạo nhầm lẫn trust boundary.

Policy cần:

1. Xác định **tenant/route/trust context** từ nguồn đáng tin cậy (host/route đã được quản trị và có chính sách mapping).
2. Chọn **issuer/introspection endpoint** tương ứng qua cấu hình đáng tin cậy.
3. Gọi introspection bằng credential RS thích hợp với issuer/tenant đó.
4. Kiểm tra audience dành cho route/tenant hiện tại, scope và quyền nghiệp vụ.
5. Giữ cache và audit **tách biệt issuer + audience + RS caller**.

Không để header `X-Issuer` hoặc `X-Tenant` từ Internet tự ý chọn endpoint introspection nếu chưa có cơ chế xác thực nguồn và ràng buộc route tương ứng.

### 13.1. Scope và audience trong hệ thống multi-tenant

Hai tenant có thể cùng dùng `orders.read` nhưng tài nguyên khác nhau. **Scope giống nhau không làm audience hoặc chủ sở hữu dữ liệu trở thành giống nhau**. RS còn phải giới hạn truy vấn DB theo tenant/subject đã được xác minh.

## 14. Gateway, service mesh và token chuyển tiếp xuống downstream

Trong kiến trúc microservice:

~~~text
Browser --> API Gateway --> Orders Service --> Payments Service
~~~

Một lỗi phổ biến là chuyển nguyên token của browser từ Orders sang Payments chỉ vì cả hai đều tin cùng AS.

### 14.1. Token forwarding không tạo audience mới

Token được cấp với `aud=Orders` **không nên được Payments chấp nhận**. Nếu Orders cần gọi Payments thay mặt người dùng hoặc chính dịch vụ:

- Xin **token riêng có audience Payments**, với grant/quyền phù hợp.
- Hoặc dùng **token exchange/delegation** có kiểm soát nếu AS hỗ trợ (ví dụ RFC 8693).
- Gắn scope tối thiểu và chủ thể/actor theo hợp đồng delegation nếu dùng.
- Payments kiểm tra token **dành cho chính mình**, không tin mỗi việc request đi qua Orders.

**RFC 8693 token exchange không tự cho phép tăng quyền hay mở audience:** AS phải xác thực caller, kiểm tra subject token/actor token, consent, grant và chính sách resource đích.

### 14.2. Gateway đã xác thực token thì backend có cần kiểm tra?

Nếu gateway thực hiện introspection và downstream dựa vào kết quả gateway, cần một **ranh giới tin cậy và hợp đồng truyền danh tính** được bảo vệ:

- Đảm bảo downstream chỉ nhận assertion/context xác thực từ gateway đáng tin, không từ client giả mạo header.
- Ràng buộc audience/route cho đúng backend, không cho gateway kiểm tra Orders rồi tự động cho token qua Payments.
- Áp dụng mutual authentication giữa gateway và service, chống header injection và phân quyền hop-to-hop.
- Thống nhất ai chịu trách nhiệm revocation, cache, scope và quyền nghiệp vụ.

Không mặc định header `X-Authenticated-User` hoặc `X-Scopes` là tin cậy chỉ vì có gateway trong sơ đồ. Nếu dịch vụ backend nhận trực tiếp request từ mạng khác, đường đi đó cũng phải thực thi chính sách.

## 15. Audience không thay thế bảo vệ Bearer token

Token đúng audience vẫn có thể bị kẻ khác dùng tại API đó nếu nó là **Bearer token** bị lộ.

| Bảo vệ | Giải quyết điều gì? | Không giải quyết điều gì? |
| --- | --- | --- |
| **Audience binding** | Chặn dùng token tại RS ngoài đối tượng được cấp | Không tự ngăn kẻ đánh cắp dùng token ở RS hợp lệ |
| **Scope tối thiểu** | Hạn chế nhóm thao tác | Không thay ACL trên từng bản ghi |
| **TTL ngắn** | Giới hạn thời gian token có giá trị | Không hoàn tác truy cập xảy ra trước khi hết hạn |
| **Revocation + introspection** | Cho phép AS ngừng chấp nhận token trước hạn | Còn chịu độ trễ cache/replication |
| **mTLS-bound access token** | Ràng buộc token với chứng chỉ theo RFC 8705 khi áp dụng | Không bỏ qua audience/scope |
| **DPoP-bound access token** | Chứng minh sở hữu khóa theo RFC 9449 khi áp dụng | Không tự xác định API đích được cấp quyền |

Nếu dùng sender-constrained token, RS phải xác minh proof/chứng chỉ và ràng buộc với token theo chuẩn. Client authentication tại token endpoint và sender-constraining khi **sử dụng token** là hai vấn đề riêng.

## 16. Caching introspection phải gắn với audience

RS có thể cache kết quả introspection để giảm độ trễ. Tuy nhiên, **kết quả có thể phụ thuộc danh tính RS caller** nếu AS có audience-aware filtering.

### 16.1. Không dùng cache global chỉ theo token

Ví dụ sai:

~~~text
global_cache[token] = {
    "active": true,
    "scope": "orders.read"
}

# Payments API đọc cache được tạo cho Orders API:
use_global_cache(token)  # nguy cơ dùng sai audience nếu không có kiểm tra
~~~

Thiết kế phù hợp hơn:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_id,
    expected_audience_id,
    HMAC_SHA256(local_cache_key, bearer_token)
)
cache_value = validated_introspection_response
~~~

HMAC cho key là **lựa chọn bảo vệ cache**, không phải yêu cầu bắt buộc của RFC. Mục tiêu là tránh raw Bearer token lộ qua log/cache key và không trộn các quyết định từ issuer, RS hoặc audience khác nhau.

### 16.2. TTL và cửa sổ thu hồi

Giả sử:

~~~text
max_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp provided:
    ttl = max(0, min(20, exp - now - 2))
else:
    ttl = policy_defined_short_ttl_or_zero
~~~

Nếu token chỉ còn **9 giây** tới hạn, TTL tối đa trong ví dụ là **7 giây**. Các con số này **không phải** giá trị mà OAuth bắt buộc.

Nguyên tắc:

1. Không cache tích cực quá `exp` hoặc quá TTL do chính sách RS/AS cho phép.
2. Không dùng cache của audience/issuer/RS khác.
3. Token revoked tại AS có thể vẫn được chấp nhận trong cửa sổ cache đang còn hạn; phải đặt và đo **SLO thu hồi**.
4. Cache `active:false`, nếu áp dụng, cần TTL ngắn, tránh từ chối nhầm do replication lag.
5. **Không cache timeout/5xx như token inactive.** Lỗi hạ tầng khác kết quả `active:false` đáng tin.
6. Khi AS lỗi, không kéo dài cache đã hết hạn hay suy token hợp lệ từ prefix/format.

Token có audience đúng cũng không có quyền vô hạn: cache token state không thay ACL và trạng thái nghiệp vụ tại thời điểm thao tác.

## 17. Lỗi, tính sẵn sàng và fail closed

| Tình huống | Phân loại | Hành vi RS thường phù hợp |
| --- | --- | --- |
| Không có bearer token | Thiếu credential | HTTP 401, Bearer challenge |
| Introspection `active:false` | Token bị từ chối | HTTP 401, `invalid_token` nếu phù hợp |
| `active:true` nhưng wrong audience | Token không dành cho RS | HTTP 401, `invalid_token` |
| `active:true` nhưng wrong issuer | Sai trust domain | Từ chối token |
| Audience thiếu mà policy yêu cầu; không có bảo đảm caller-bound | Chưa đạt chính sách xác minh | Không chấp nhận; ghi lỗi tích hợp |
| Token được chấp nhận nhưng thiếu required scope | Thiếu quyền endpoint | HTTP 403, `insufficient_scope` |
| Có scope nhưng không được phép truy cập bản ghi | Thiếu quyền nghiệp vụ | HTTP 403 hoặc 404 theo chính sách |
| AS trả 401 vì credential introspection của RS sai | Lỗi cấu hình caller RS | Không tự coi token invalid; xử lý lỗi hạ tầng |
| AS timeout/5xx và cache không còn hợp lệ | Không thể xác minh | **Fail closed**; có thể HTTP 503 |
| AS timeout, cache đúng issuer/audience còn TTL | Có trạng thái đã xác minh trong thời hạn | Có thể dùng theo policy, vẫn kiểm tra ACL |

Ví dụ challenge cho token không hợp lệ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ token hợp lệ nhưng thiếu quyền:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.read"
~~~

Khi AS không sẵn sàng, RS không nên **fail open** để tăng tỷ lệ HTTP 200. Cần timeout, retry có giới hạn, connection pooling, circuit breaker, HA/replication có kiểm soát và monitoring latency p95/p99, tỉ lệ `active:false`, wrong audience, cache hit và độ trễ thu hồi.

**Không đưa Bearer token, secret hoặc toàn bộ metadata introspection nhạy cảm vào log**. Dùng request ID, mã lỗi và thống kê không lộ credential để điều tra.

## 18. Thay đổi audience policy và migration an toàn

Audience policy là **hợp đồng bảo mật** giữa AS, client và RS. Khi tách Orders API thành hai dịch vụ hoặc đổi identifier audience:

1. Định nghĩa **audience mới** trong Resource Registry và quyền tương ứng.
2. Cập nhật AS/Client Registry để chỉ những client/grant cần thiết xin được audience mới.
3. Triển khai RS kiểm tra audience mới; nếu cần alias tạm thời, giới hạn **thời gian/endpoint/tenant** được phép.
4. Phát hành token mới với audience đúng; không mở rộng audience trên mọi token cũ chỉ vì tương thích.
5. Theo dõi token còn hạn, introspection, cache, sai audience và độ trễ thu hồi.
6. Gỡ alias/đường kiểm tra cũ sau cửa sổ tương thích đã xác minh.

**Cần tránh:** đổi RS từ `expected_audience=Orders` sang chấp nhận `Orders OR Payments OR *` mà không review quyền. Một thay đổi cấu hình nhỏ có thể cho phép token chéo dịch vụ ở nhiều endpoint.

Trong kiến trúc có nhiều phiên bản API, hãy kiểm tra **audience có đại diện một ranh giới tin cậy chung thật sự không**. Hai phiên bản HTTP của cùng một API có thể chia sẻ audience nếu cùng chính sách; hai dịch vụ khác quyền không nên chia sẻ audience chỉ vì tên tương tự.

## 19. Case study: Orders, Payments và Reports

### Bối cảnh

- AS: `https://auth.example.com/realms/commerce`.
- Audience Orders: `https://api.example.com/orders`.
- Audience Payments: `https://api.example.com/payments`.
- Audience Reports: `https://api.example.com/reports`.
- `shop-web`: Authorization Code + PKCE, xin Orders `orders.read`/`orders.write`.
- `settlement-worker`: Client Credentials, xin Payments `payments.charge`.
- `nightly-report-worker`: Client Credentials, xin Reports `reports.read`.

### Tình huống A — Token đúng audience

`shop-web` nhận opaque token `T1` với `aud=Orders` và `scope=orders.read`. Orders API introspect, nhận `active:true`, issuer/audience đúng, chưa hết hạn. API kiểm tra thêm quyền người dùng đối với đơn 123 rồi mới trả dữ liệu.

### Tình huống B — Gửi token Orders sang Payments

`T1` được gửi tới Payments API. AS có thể trả `active:false` cho `payments-rs` theo chính sách audience-aware, **hoặc** trả `active:true` kèm `aud=Orders`. Trong cả hai trường hợp, Payments API **phải từ chối** token không dành cho mình.

### Tình huống C — Xin resource ngoài đăng ký

`nightly-report-worker` gửi `resource=Payments` và `scope=payments.charge`. AS xác thực service thành công nhưng policy chỉ cho Reports; AS **từ chối** yêu cầu (theo ngữ cảnh RFC 8707 có thể dùng `invalid_target` cho resource không được phép, và lỗi scope tương ứng khi scope sai). **Client authentication không tạo quyền truy cập mọi audience**.

### Tình huống D — Orders cần gọi Payments

Orders không chuyển `T1` nguyên dạng cho Payments rồi yêu cầu Payments bỏ kiểm tra audience. Thay vào đó, Orders dùng grant/token exchange/delegation đã được AS cho phép để lấy **token riêng cho Payments**, chỉ có scope cần thiết. Payments kiểm tra token đúng audience và quyền nghiệp vụ thanh toán.

### Tình huống E — Token bị thu hồi

AS thu hồi `T1`. Introspection mới trả `active:false`; Orders API cache kết quả cũ `active:true` có thể tạm còn hợp lệ theo TTL. Đội vận hành cần đo cửa sổ này và bảo đảm nó nằm trong SLO revocation đã chấp thuận.

### Tình huống F — AS không sẵn sàng

Payments API không introspect được token mới và không có cache hợp lệ. API **fail closed**; không sử dụng audience prefix hoặc `client_id` tự khai báo để bỏ qua xác minh. Phản hồi lỗi hạ tầng phải đủ rõ để vận hành mà không lộ thông tin token.

## 20. Ma trận kiểm thử audience policy

| Test | Đầu vào / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Cấp đúng audience | Client/grant/resource/scope được cho phép | AS cấp token với audience được phê duyệt |
| Yêu cầu audience chưa đăng ký | `resource` không hợp lệ/không được phép | AS từ chối theo hợp đồng, có thể `invalid_target` |
| Client Credentials xin Payments ngoài quyền | Credential đúng, resource sai | Không cấp token Payments |
| Authorization Code dùng resource khác grant | Cố đổi audience khi đổi code | AS không cấp quyền ngoài grant/code binding |
| Refresh token xin API mới ngoài grant | Resource/scope vượt quyền gốc | AS từ chối hoặc yêu cầu grant mới theo policy |
| Token Orders gửi tới Orders | `active:true`, aud Orders | Qua lớp audience, tiếp tục scope/ACL |
| Token Orders gửi tới Payments | `active:true`, aud Orders | Payments từ chối |
| AS audience-aware trả `active:false` cho wrong RS | Response âm | RS từ chối, không coi HTTP 200 là hợp lệ |
| Token active nhưng không có `aud` | RS yêu cầu `aud`, không có caller-bound guarantee | RS không chấp nhận |
| Token active không có `aud` nhưng AS cam kết caller-bound | Policy đã tài liệu hóa và test | Chỉ chấp nhận theo ràng buộc được xác minh |
| `aud` là chuỗi | Đúng identifier | RS kiểm tra chính xác |
| `aud` là mảng | Chứa audience mong đợi | RS membership exact, vẫn kiểm tra scope |
| `aud` là object/number/null | Metadata sai kiểu | RS không tự ép thành audience hợp lệ |
| `aud` là URL cùng prefix nhưng khác path | Orders Admin thay Orders | RS từ chối |
| Token nhiều audience | Orders + Reports hợp lệ | Mỗi RS kiểm tra riêng audience/scope/ACL |
| Token đúng aud nhưng sai issuer | Khác tenant/trust domain | RS từ chối |
| Token đúng aud/iss nhưng thiếu scope | Không có required scope | RS từ chối thao tác, thường 403 |
| Token đúng aud/scope nhưng sai owner | Không có ACL | RS từ chối nghiệp vụ |
| Token đã hết hạn | `exp` trong quá khứ | RS không chấp nhận |
| Token bị thu hồi | Introspection `active:false` | RS từ chối |
| RS introspection caller không được phép | Sai/mất credential | AS không tiết lộ metadata; RS không cấp quyền |
| Cache Orders được Payments đọc | Khác audience/caller | Không cho dùng chung quyết định |
| Cache hết hạn khi AS timeout | Không có xác minh còn tươi | Fail closed |
| Cache đúng context còn TTL | AS timeout, token chưa `exp` | Có thể dùng theo policy, tiếp tục ACL |
| Gateway nhận token Orders rồi gửi Payments | Downstream audience sai | Payments từ chối token forwarding |
| Token mới sau migration | Audience mới đã đăng ký, client được phép | Token mới dùng ở RS mới đúng policy |
| Alias audience hết thời hạn | Request dùng audience cũ ngoài cửa sổ | Không chấp nhận |
| Lộ Bearer token | Kẻ dùng tại RS hợp lệ | Audience không thay bảo vệ token; test revocation/monitoring |

Những test cần ưu tiên nhất là **`active:true` nhưng sai audience**, **thiếu `aud`**, **cache chéo audience**, **resource không được phép**, **token forwarding sai RS** và **AS outage**. Đây là các lỗi dễ bị bỏ sót nếu chỉ kiểm tra token còn hoạt động.

## 21. Checklist chính sách audience cho production

1. **Định danh:** Mỗi Resource Server có identifier canonical, chủ sở hữu và ranh giới tin cậy rõ ràng chưa?
2. **So khớp:** Có exact matching hoặc alias được quản trị, không dùng prefix/wildcard vô điều kiện?
3. **Client Registry:** Có danh sách audience và scope được phép theo client/grant/tenant không?
4. **Issuance:** AS có ràng buộc audience ngay lúc cấp, không sao chép yêu cầu `resource` chưa kiểm tra?
5. **Default resource:** Khi thiếu `resource`, có chính sách mặc định hẹp hoặc từ chối được định nghĩa rõ?
6. **Multi-audience:** Có review và lý do cho token nhiều audience, ưu tiên token riêng theo resource khi rủi ro khác nhau?
7. **Consent/refresh:** Có ngăn client nâng audience/scope vượt grant đã được phê duyệt?
8. **Introspection:** AS có xác thực/ủy quyền RS caller và trả `aud` hoặc bảo đảm audience-aware đã được kiểm thử?
9. **RS acceptance:** RS có xác minh `active`, issuer, audience, thời hạn/sender constraint và scope trước Authentication?
10. **Authorization nghiệp vụ:** RS có kiểm tra quyền đối với tài nguyên cụ thể sau kiểm tra token?
11. **Multi-tenant:** Có chọn issuer/AS qua ngữ cảnh tin cậy, tránh fan-out token tới AS khác?
12. **Downstream:** Có cơ chế token riêng/token exchange thay vì forwarding token sai audience?
13. **Caching:** Cache key có tách issuer/RS/audience, TTL không vượt `exp`, không dùng cache hết hạn?
14. **Revocation:** Có đo thời gian AS thu hồi đến khi mọi RS ngừng chấp nhận token?
15. **Fail closed:** Khi AS timeout/5xx hoặc metadata không đạt hợp đồng, RS không tự cấp quyền?
16. **Bảo vệ credential:** Có HTTPS, secret manager, không ghi raw token hoặc introspection metadata nhạy cảm vào log?
17. **Migration:** Khi đổi audience identifier, có kế hoạch tương thích có giới hạn và kiểm thử token cũ/mới?
18. **Kiểm thử:** Có đầy đủ wrong-audience, wrong-issuer, missing-aud, multi-aud, wrong-resource, cache-cross-RS và outage?

**Kết luận:** *Chính sách audience* bắt đầu ở **Authorization Server** khi cấp opaque access token cho một resource đã được phê duyệt, tiếp tục ở **token introspection** khi trạng thái và metadata được xác minh, và kết thúc ở **Resource Server** khi token được chấp nhận **chỉ cho đúng API đích**. Một token có `active:true` hoặc có scope trông phù hợp **không đủ** nếu sai audience. Cùng với scope tối thiểu, thời hạn, thu hồi, caching và fail closed, audience policy giúp giữ ranh giới truy cập giữa các API và giảm tác hại của token bị lộ hoặc sử dụng sai ngữ cảnh.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò OAuth, client, token issuance, grant và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền Bearer token, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): metadata `active`/`aud`, bảo vệ introspection và caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tham số `resource` và lỗi `invalid_target`.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): trao đổi token/delegation cho downstream resource theo chính sách.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định nghĩa claim `aud` và `iss` để đối chiếu với introspection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): giới hạn JWT access token theo issuer/audience.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token bằng chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token bằng DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cách RS tích hợp introspection và authorities.
