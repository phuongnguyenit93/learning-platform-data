# Username

## 1. Username là gì trong metadata của opaque token?

Trong OAuth 2.0, **access token** là credential mà client dùng để truy cập một **Resource Server (RS)**. Khi token có định dạng **opaque**, Resource Server không thể đọc trực tiếp thông tin bên trong chuỗi token; thay vào đó, nó thường gọi **token introspection** tại **Authorization Server (AS)** để xác minh hiệu lực và nhận các metadata đã được phép tiết lộ.

Một metadata có thể xuất hiện trong phản hồi đó là **`username`**.

Theo **RFC 7662 — OAuth 2.0 Token Introspection**, `username` là một trường **tùy chọn**, mang **định danh có thể đọc được bởi con người của resource owner đã ủy quyền cho token** (*human-readable identifier for the resource owner who authorized this token*).

Ví dụ, người dùng `lan.nguyen` đăng nhập vào ứng dụng bán hàng và cho phép ứng dụng xem đơn hàng của mình. AS phát hành opaque access token; khi Orders API introspect, AS có thể trả:

~~~json
{
  "active": true,
  "username": "lan.nguyen",
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

Trong ví dụ này:

- `username` là tên nhận diện người dùng mà hệ thống lựa chọn để hiển thị hoặc hỗ trợ xử lý theo hợp đồng.
- `sub` là định danh chủ thể máy có thể sử dụng để liên kết với bản ghi danh tính; nó thường phù hợp hơn làm khóa định danh bền vững **nếu AS bảo đảm tính ổn định và phạm vi duy nhất**.
- `client_id` xác định ứng dụng nhận token, **không phải** username của người dùng.
- `scope` và `aud` thể hiện quyền đã cấp và API đích; username **không tự cấp quyền truy cập**.

**Điểm cần nhớ:** `username` là **metadata bổ sung**, không phải thuộc tính bắt buộc của opaque access token và cũng không phải căn cứ duy nhất để RS kết luận token hợp lệ hoặc người dùng được phép truy cập dữ liệu.

Bài này thuộc chương **Token metadata** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là ý nghĩa, cách phát hành và sử dụng `username` trong OAuth 2.0 opaque token, kết nối với introspection, phân biệt JWT, quản lý scope/audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 2. Username xuất hiện ở đâu trong luồng OAuth 2.0?

Một luồng Authorization Code + PKCE điển hình có người dùng:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as OAuth Client
    participant AS as Authorization Server / IdP
    participant ST as Token Store
    participant RS as Orders API

    C->>AS: Authorization request + scope + PKCE
    AS->>U: Xác thực và yêu cầu ủy quyền khi cần
    U-->>AS: Xác thực/đồng ý theo chính sách
    AS->>AS: Ràng buộc grant với chủ thể đã xác thực
    AS->>ST: Lưu opaque token + subject + scope + audience + exp
    AS-->>C: access_token (opaque) + token_type
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection qua HTTPS + xác thực RS
    AS->>ST: Kiểm tra trạng thái token và grant
    AS-->>RS: active + metadata, có thể gồm username
    RS->>RS: Kiểm tra issuer/audience/scope/ACL
    RS-->>C: Kết quả hoặc từ chối
~~~

Trong luồng này, **AS/IdP** có thể biết tên tài khoản của người dùng từ quá trình xác thực. AS có thể đưa tên đó vào **bản ghi token**, tra cứu từ kho danh tính khi introspect, hoặc **không trả `username`** nếu Resource Server không có nhu cầu.

Không có yêu cầu OAuth 2.0 nào bắt buộc chuỗi opaque token phải chứa chữ của username. Một reference token có thể chỉ là chuỗi ngẫu nhiên:

~~~text
access_token = "ot_n8gE2Q4...illustrative-random-handle"
~~~

Client và RS **không được** cố tách token để suy ra tên người dùng. Metadata chỉ trở nên đáng tin khi đến từ **nguồn xác minh đã được kiểm tra** và được diễn giải theo hợp đồng AS–RS.

## 3. Phân biệt username với sub, client_id, scope, aud và iss

Các trường này có vai trò khác nhau, dù có thể cùng xuất hiện trong một phản hồi:

| Trường | Ý nghĩa | Có nên dùng làm ID tài khoản lâu dài không? | Có thể dùng để cấp quyền trực tiếp không? |
| --- | --- | --- | --- |
| **`username`** | Tên nhận diện resource owner có thể đọc được bởi con người | **Không mặc định**; có thể đổi hoặc trùng | Không, nếu chưa có cơ chế ràng buộc và chính sách riêng |
| **`sub`** | Định danh chủ thể của token | **Có thể**, khi được giới hạn theo issuer/tenant và hợp đồng định danh ổn định | Dùng làm input kiểm tra sở hữu/ACL, không tự thay scope |
| **`client_id`** | Định danh OAuth client được cấp token | Chỉ dành cho định danh ứng dụng | Không tự chứng minh người dùng có quyền |
| **`scope`** | Quyền thao tác được AS cấp cho token | Không phải user ID | RS đối chiếu với quyền endpoint yêu cầu |
| **`aud`** | Resource Server được phát hành token hướng tới | Không phải user ID | RS kiểm tra token đúng API đích |
| **`iss`** | Authorization Server phát hành token | Không phải user ID | RS xác minh đúng miền tin cậy của nguồn token |
| **`active`** | Trạng thái token theo introspection | Không phải user ID | Điều kiện đầu vào quan trọng, nhưng chưa đủ để cấp quyền |

Ví dụ: hai tenant có thể cùng có username `admin`:

~~~text
Tenant A:
  issuer = https://auth-a.example.com
  sub    = user-a42
  username = admin

Tenant B:
  issuer = https://auth-b.example.com
  sub    = user-b11
  username = admin
~~~

Nếu hệ thống lưu ACL chỉ với khóa `"admin"`, quyền của tenant A có thể bị nhầm với tenant B. Một khóa liên kết an toàn hơn có thể là **(issuer đã xác minh, subject theo phạm vi danh tính, tenant đã xác minh)**, hoặc một internal user ID được ánh xạ đáng tin cậy. Tùy kiến trúc, `sub` có thể dùng dạng pairwise hoặc có phạm vi khác; **không giả định mọi `sub` của mọi issuer là duy nhất toàn cầu**.

**Username không phải bằng chứng xác thực độc lập.** Một HTTP header tự khai báo `X-Username: admin` không có giá trị tương đương với `username` do AS trả về trên kênh tin cậy, và ngay cả username đáng tin cũng không thay thế kiểm tra audience, scope và quyền nghiệp vụ.

## 4. RFC 7662 có bắt buộc trả username không?

**Không.** RFC 7662 quy định trường `active` là Boolean trọng tâm của phản hồi introspection thành công. `username` cùng các trường `sub`, `scope`, `client_id`, `aud`, `iss` và `exp` là **metadata tùy chọn** theo chuẩn.

| Phản hồi | Hợp lệ về nguyên tắc RFC 7662? | Cách RS diễn giải |
| --- | --- | --- |
| `{"active": true, "username": "lan.nguyen"}` | Có thể | Token hoạt động; username có thể dùng theo hợp đồng, **không đủ để xác định audience/scope nếu RS cần chúng** |
| `{"active": true, "sub": "user-42"}` | Có thể | Token hoạt động; thiếu username không tự là lỗi |
| `{"active": true, "client_id": "service-a"}` | Có thể | Có thể là token dịch vụ, không tự gán một người dùng |
| `{"active": false}` | Có | Token không được chấp nhận theo phản hồi đáng tin |
| `{"active": "true", "username": "lan"}` | **Không đúng kiểu `active`** | Từ chối, không ép chuỗi thành Boolean true |
| `{"username": "lan"}` | Thiếu `active` bắt buộc | Không chấp nhận |

Nếu API yêu cầu tên để hiển thị, `username` vẫn có thể thiếu. RS có thể:

- Dùng một trường hiển thị khác đã được thỏa thuận với AS hoặc dịch vụ danh tính có phân quyền.
- Hiển thị một nhãn trung tính khi không có username.
- Trả lỗi nghiệp vụ phù hợp nếu tính năng **thực sự cần** trường này, nhưng **không** bịa username từ access token text.

Nếu tính năng phân quyền chỉ dựa trên `username`, nên thiết kế lại để dùng định danh chủ thể ổn định và quyền đã được xác minh thay vì buộc một metadata có tính hiển thị thành điều kiện bảo mật.

### Cách AS trả kết quả không hoạt động

Khi token hết hạn, bị thu hồi, không tồn tại hoặc không được phép tiết lộ trạng thái cho bên gọi, AS thường trả phản hồi tối thiểu:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 không đồng nghĩa token hợp lệ.** Trường `username` nếu có trong một phản hồi không được dùng để bỏ qua `active:false`.

## 5. Kiểu dữ liệu và ngữ nghĩa của username

Trong RFC 7662, `username` là một **JSON string**. Chuẩn **không quy định** một thuật toán bắt buộc để xác lập tính duy nhất, canonicalization, độ ổn định, chữ hoa/chữ thường hoặc khả năng sử dụng làm tên đăng nhập của trường này.

Một số chính sách ứng dụng có thể chọn:

- Tên đăng nhập như `lan.nguyen`.
- Tên hiển thị thân thiện như `Lan Nguyen`.
- Bí danh theo tenant.
- Định danh hiển thị không tiết lộ email, phù hợp nhu cầu RS.

Nhưng các lựa chọn trên **không tương đương nhau**. Một username có thể:

1. **Được đổi tên** sau khi token đã phát hành.
2. **Trùng tên** giữa các tenant, realm hoặc hệ thống định danh.
3. **Có Unicode** hoặc quy tắc so khớp riêng của kho tài khoản.
4. **Chứa thông tin cá nhân**, ví dụ khi dùng email làm username.
5. **Không có** ở token cấp theo grant không gắn với resource owner là người dùng.

**Đừng chuẩn hóa username bằng cách tùy tiện `toLowerCase()`, cắt khoảng trắng hoặc bỏ dấu** rồi dùng nó để phân quyền. Việc chuẩn hóa, nếu cần để đăng nhập hoặc so khớp danh tính, phải là quy tắc có kiểm soát tại kho danh tính/AS và gắn với ID ổn định đã xác minh.

Ví dụ hai tên hiển thị `Hòa` và `Hoa` có thể bị gộp nếu hệ thống bỏ dấu; một thao tác phân quyền trên chuỗi đã biến đổi có thể cấp quyền cho sai chủ thể.

### 5.1. Username có thể khác tên hiện tại

Giả sử AS phát hành token khi người dùng mang username `lan.nguyen`. Người dùng đổi thành `lan.tran` sau đó.

- Nếu AS **lưu snapshot username trong bản ghi token**, introspection có thể tiếp tục trả `lan.nguyen` đến khi token hết hạn hoặc bản ghi được cập nhật.
- Nếu AS **tra cứu hồ sơ người dùng hiện tại** khi introspect, nó có thể trả `lan.tran` với cùng `sub`.
- Nếu RS **cache kết quả introspection**, nó còn có thể tạm nhìn thấy giá trị cũ ngay cả khi AS đã cập nhật.

OAuth 2.0 không ép AS phải chọn một trong hai mô hình trên. Vì vậy, **username không nên là khóa duy nhất để đối chiếu quyền sở hữu dữ liệu**. Đội AS và RS phải thống nhất username là snapshot hay giá trị hiện hành nếu chức năng thực sự phụ thuộc vào độ tươi của trường.

## 6. Authorization Server xác lập username ở giai đoạn nào?

Trong một hệ thống có người dùng, AS có thể nhận kết quả xác thực từ cơ chế nội bộ hoặc một **Identity Provider (IdP)**. AS vẫn phải xác định **grant**, **scope**, **audience** và ràng buộc token theo chính sách.

~~~mermaid
flowchart TD
    U[Người dùng đăng nhập] --> ID[IdP / Hệ thống danh tính]
    ID --> V[AS xác minh thông tin danh tính tin cậy]
    V --> P[Policy và consent nếu cần]
    P --> T[Phát hành opaque access token]
    T --> ST[(Token / Grant Store)]
    ST --> I[Introspection endpoint]
    I --> R[Resource Server được phép]
    R --> A[Kiểm tra scope/audience/ACL]
~~~

Các câu hỏi AS nên quyết định trước khi đưa `username` vào metadata:

- Nguồn username có được **xác thực** và gắn với subject đúng không?
- Tên hiển thị có cần **lưu kèm token** hay có thể lấy khi RS cần qua dịch vụ danh tính?
- Resource Server nào thực sự cần trường `username`?
- Metadata có tiết lộ email, tenant, phòng ban hoặc các chi tiết nhạy cảm không?
- Nếu user đổi tên, khóa tài khoản, thu hồi consent, RS cần thấy thay đổi với độ trễ nào?

AS có thể **không cung cấp username** cho một RS nếu RS chỉ cần `sub`, `scope` và `aud` để xác minh token. Việc làm vậy giúp giảm sao chép thông tin có thể nhận diện người dùng.

### Ví dụ mô hình Token Store

~~~text
token = BASE64URL(CSPRNG(32 bytes))
index = HMAC_SHA256(as_lookup_secret, token)

TokenStore[index] = {
    client_id: "shop-web",
    subject_id: "user-42",
    username_snapshot: "lan.nguyen",    # tùy thiết kế
    granted_scopes: ["orders.read"],
    audience: ["https://api.example.com/orders"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null
}
~~~

Đây là **mã giả về lưu trữ nội bộ**, không phải schema chuẩn OAuth. Việc dùng CSPRNG để sinh reference token khó đoán và HMAC làm chỉ mục là một thiết kế có thể lựa chọn. AS cần bảo vệ khóa HMAC, Token Store và quyền truy vấn metadata.

Một thiết kế khác không lưu `username_snapshot` mà chỉ lưu `subject_id` và truy vấn username từ Identity Store khi introspect. Cách này có thể cập nhật tên nhanh hơn nhưng tạo thêm phụ thuộc vào dịch vụ danh tính và cần chính sách khi dịch vụ đó lỗi.

## 7. Introspection response: chỉ tiết lộ username cho RS cần nó

Ví dụ Orders API nhận Bearer token:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_5hJ3...random-example
~~~

RS gửi token tới AS qua **HTTPS** và xác thực bằng credential riêng:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` là gợi ý tùy chọn, không làm token hợp lệ hay chứng minh chủ thể. AS phải **xác thực và phân quyền caller introspection**, không cho client bất kỳ đọc metadata người dùng chỉ bằng cách trình một token nhặt được.

Một phản hồi tối thiểu theo nhu cầu Orders API:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

Trong phản hồi này **không có `username`**. Nếu Orders API chỉ cần ID chủ thể để kiểm tra chủ sở hữu đơn hàng, việc không gửi username giúp giảm thông tin cá nhân được sao chép vào RS và log.

Nếu một chức năng hiển thị cần username, hợp đồng AS–RS có thể cho phép trả thêm:

~~~json
{
  "active": true,
  "sub": "user-42",
  "username": "lan.nguyen",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

**Không đưa username vào phản hồi không hoạt động** hoặc trả quá nhiều metadata cho caller không có quyền. Với RFC 7662, một AS có thể từ chối truy vấn trái phép hoặc dùng `active:false` khi không được phép tiết lộ trạng thái; cách xử lý phải theo chính sách endpoint và tránh lộ thông tin về sự tồn tại của tài khoản/token.

## 8. Resource Server dùng username thế nào cho đúng?

RS nên sử dụng `username` như một **thuộc tính bổ sung của principal** nếu AS đã xác nhận và cho phép cung cấp. Các mục đích điển hình:

- Hiển thị tên tài khoản trên màn hình quản trị được phân quyền.
- Gắn nhãn thân thiện cho một sự kiện audit nội bộ, nếu mục đích và thời hạn lưu đã được xác định.
- Hỗ trợ điều tra yêu cầu người dùng khi kết hợp với **subject ID ổn định**, request ID và quyền truy cập log phù hợp.

Những việc **không nên làm**:

- Kiểm tra `username == "admin"` rồi tự cấp `ROLE_ADMIN`.
- Coi username bằng email là bằng chứng email đã được xác minh.
- Suy ra tenant từ dấu `@` hoặc prefix của username.
- Dùng username làm khóa phân quyền trên đơn hàng nếu nó có thể đổi hoặc trùng.
- Tin HTTP header `X-Username` hay payload client gửi thay metadata đã được xác minh.

### 8.1. Tách authentication khỏi authorization

Giả sử introspection trả:

~~~json
{
  "active": true,
  "username": "lan.nguyen",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com"
}
~~~

Các bước ở RS:

1. **Xác minh hiệu lực:** `active` là Boolean `true` và response đến từ AS tin cậy.
2. **Xác minh ngữ cảnh:** issuer và audience phù hợp, token chưa hết hạn và thỏa các ràng buộc được yêu cầu.
3. **Tạo principal:** ánh xạ một định danh chủ thể đáng tin cậy, ví dụ `(iss, sub)`, cộng thuộc tính hiển thị `username` nếu cần.
4. **Kiểm tra scope:** `orders.read` có được AS cấp không?
5. **Kiểm tra quyền nghiệp vụ:** người dùng này có được đọc **đơn 123** không?

Mã giả:

~~~text
result = introspect_from_trusted_as_or_valid_cache(token)

if result is verification_unavailable:
    return 503
if result.active is not Boolean true:
    return 401
if not expected_issuer_and_audience(result):
    return 401
if not valid_expiry_and_sender_constraints(result):
    return 401

caller_id = trusted_issuer_subject_key(result.iss, result.sub)
display_name = optional_string(result.username)
principal = UserPrincipal(id=caller_id, displayName=display_name)

if "orders.read" not in exact_scope_set(result.scope):
    return 403
if not order_acl_allows_read(principal.id, order_id):
    return 403

return 200
~~~

Đây là mã giả cho **user principal**. Nếu `sub` hoặc metadata danh tính ổn định là điều kiện bắt buộc của API nhưng AS không trả, RS không được tự tạo ID từ username. Một API hỗ trợ cả dịch vụ và người dùng cần có hợp đồng riêng cho **service principal**.

### 8.2. Username không thể thay thế audience và scope

Ví dụ một token đúng username `lan.nguyen` nhưng audience Payments API. Orders API **phải từ chối**. Một token đúng username, audience Orders nhưng chỉ có `orders.read` **không được** gọi endpoint `orders.write`.

Tương tự, username không chứng minh chủ thể có quyền với từng bản ghi; quyền sở hữu đơn hàng hoặc ACL phải do RS xác minh bằng định danh và dữ liệu nghiệp vụ tin cậy.

## 9. Username trong Spring Security Resource Server

Spring Security hỗ trợ nhận opaque token và dùng **`OpaqueTokenIntrospector`** để lấy principal cùng authorities từ AS. Có thể cấu hình cho ứng dụng Servlet/Spring Boot:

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

Credential introspection chỉ thuộc **backend RS**, phải lấy từ cấu hình/secret manager an toàn; không nhúng vào SPA/mobile hoặc commit vào repository. Ví dụ giả định AS hỗ trợ Basic; nếu yêu cầu mTLS hoặc phương thức khác, cần cấu hình HTTP client và introspector tương ứng.

Một cấu hình minh họa:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Thông thường, Spring Security ánh xạ scope từ introspection thành authority dạng `SCOPE_orders.read`. **Tuy nhiên, cấu hình trên không tự chứng minh rằng audience/issuer theo hợp đồng ứng dụng đã được kiểm tra**. Đội phát triển phải bảo đảm các điều kiện chấp nhận token bắt buộc được thực thi ở introspector hoặc lớp xác minh tương ứng, trước khi authentication thành công.

### 9.1. Đọc username như một thuộc tính tùy chọn

Ví dụ controller:

~~~java
@GetMapping("/api/orders/me")
public OrderSummary currentOrders(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    String username = principal.getAttribute("username");
    String subject = principal.getAttribute("sub");

    // Không dùng username làm khóa phân quyền nếu nó có thể đổi/trùng.
    return orderService.getSummaryForTrustedSubject(subject);
}
~~~

Ví dụ này giả định token đại diện **người dùng**, AS cam kết trả `sub` đáng tin cậy, và tầng `orderService` đã kiểm tra tenant/issuer, scope và quyền truy cập dữ liệu. Trong ứng dụng thực tế, nên dùng một **UserPrincipal** có internal user ID/tenant scope đã được xác minh, thay vì truyền mỗi `sub` không có ngữ cảnh.

`principal.getAttribute("username")` **có thể trả null** nếu AS không cung cấp. Không được làm ứng dụng mặc định rằng tên này luôn tồn tại. `getName()` của principal/framework có thể được ánh xạ khác nhau theo introspector hoặc phiên bản/cấu hình; nếu ứng dụng cần tên hiển thị, **đọc trường đã được hợp đồng hóa** thay vì tự suy luận `getName()` luôn bằng `username`.

### 9.2. Khi cần tùy biến principal mapping

Mã giả:

~~~text
function introspect_and_map(raw_token):
    verified = trusted_introspector.introspect(raw_token)
    require verified satisfies issuer, audience and time policy

    if caller_is_user(verified):
        stable_id = map_trusted_subject_to_internal_id(
            issuer=verified["iss"],
            subject=verified["sub"]
        )
        display_name = optional_nonempty_string(verified["username"])
        return UserPrincipal(stableId=stable_id,
                             displayName=display_name,
                             authorities=scopes_to_authorities(verified["scope"]))

    if caller_is_service(verified):
        return ServicePrincipal(clientId=verified["client_id"],
                                authorities=scopes_to_authorities(verified["scope"]))

    reject("unsupported_principal_contract")
~~~

Đây là **pseudocode**, không phải Java có thể biên dịch. `caller_is_user` hoặc `caller_is_service` phải dựa trên hợp đồng metadata đáng tin, không phỏng đoán từ việc chuỗi username có rỗng không.

Nếu AS không trả `sub` nhưng RS cần internal user ID, nên **sửa hợp đồng trả subject** hoặc sử dụng dịch vụ định danh có phân quyền; không dùng `username` làm đường tắt chỉ vì framework cho phép `getName()` trả một tên.

## 10. Trường hợp client credentials: không có username người dùng

Opaque access token không phải lúc nào cũng đại diện cho người dùng đã đăng nhập. Với grant `client_credentials`, một backend có thể tự xin token:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-backend-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

AS có thể introspect token của dịch vụ và trả:

~~~json
{
  "active": true,
  "client_id": "report-worker",
  "scope": "reports.read",
  "aud": ["https://api.example.com/reports"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

**Không có `username`**, vì không có resource owner là người dùng cuối cần biểu diễn. RS không nên tự đặt `username="report-worker"` rồi coi đó là user account. Nếu hệ thống muốn hiển thị “dịch vụ gọi API”, có thể lấy **tên client** từ Client Registry hoặc một metadata dịch vụ đã được xác minh, nhưng cần giữ ranh giới giữa *service identity* và *user identity*.

**Không dùng `client_id` thay cho `sub`** nếu dữ liệu nghiệp vụ yêu cầu chủ thể là người dùng. Một token dịch vụ có thể được phép đọc báo cáo tổng hợp nhưng không có quyền tự xưng là một người dùng để xem hồ sơ cá nhân.

## 11. Username có thể bị lộ như dữ liệu cá nhân

Opaque token thường không cho bên giữ chuỗi token đọc các claim như JWT JWS, nhưng **introspection response có thể tiết lộ username** cho RS và hệ thống vận hành.

| Nơi dữ liệu xuất hiện | Rủi ro | Biện pháp |
| --- | --- | --- |
| **AS/Identity Store** | Lưu danh tính, liên kết token với chủ thể | Quyền truy cập chặt chẽ, mã hóa và audit phù hợp |
| **Introspection response** | Trả tên người dùng cho RS không cần biết | Xác thực/phân quyền caller, tối thiểu hóa metadata |
| **RS cache** | Tên có thể bị sao chép và giữ sau khi đổi tên | TTL hữu hạn, quyền đọc cache và chính sách làm mới |
| **Application logs / APM** | Username hoặc cả Bearer token có thể lộ trong trace | Không ghi token; hạn chế hoặc thay ID hiển thị bằng mã sự kiện |
| **Error response** | Lộ “tài khoản X có tồn tại” | Lỗi chuẩn, không tiết lộ username/subject cho bên không có quyền |
| **Multi-tenant analytics** | Tên ổn định có thể giúp liên kết hoạt động giữa tenant | Phân vùng dữ liệu, ID có phạm vi phù hợp, retention rõ |

Nếu username là **địa chỉ email**, nó thường trực tiếp nhận diện một người. Nếu username là bí danh cũng có thể bị liên kết với những sự kiện khác. Cần áp dụng **nguyên tắc tối thiểu hóa dữ liệu**: RS nào không cần username thì không nhận hoặc không lưu nó.

Ví dụ không nên thực hiện:

~~~text
log("Authorization: Bearer " + token)
log("introspection_response=" + all_claims)
log("username=" + username + ", email=" + email + ", token=" + token)
~~~

Ví dụ thay thế:

~~~text
log({
    event: "orders_read_denied",
    request_id: "req-123",
    reason_code: "NOT_RESOURCE_OWNER",
    resource_server: "orders-api",
    timestamp: now
})
~~~

Nếu hoạt động audit cần gắn sự kiện với chủ thể, dùng **ID nội bộ theo phạm vi quyền**, hạn chế người xem, tránh raw Bearer token và đặt thời hạn lưu phù hợp. Không xem username là secret, nhưng cũng không mặc định nó là dữ liệu công khai.

## 12. Username, token lifetime và sự thay đổi thông tin người dùng

Metadata username có vòng đời khác token:

~~~mermaid
flowchart LR
    A[AS phát token cho user-42] --> T[(Opaque token còn hạn)]
    U[Người dùng đổi username] --> I[(Identity Store)]
    T --> R[Resource Server introspection]
    I --> Q{AS dùng snapshot hay tra tên hiện tại?}
    Q --> R
    R --> C[(RS cache metadata)]
    C --> V[Hiển thị tên theo dữ liệu đã được kiểm tra]
~~~

Hệ thống cần trả lời:

- `username` trong introspection là **snapshot tại thời điểm phát hành** hay tên **hiện tại**?
- Khi đổi tên, RS cần cập nhật trong bao lâu?
- Khi token bị thu hồi, RS có còn được dùng một kết quả cache chứa username không?
- Nếu IdP tạm lỗi, có tiếp tục trả `active:true` nhưng thiếu username không, hay endpoint cần báo lỗi theo hợp đồng?

**Token TTL không phải thời hạn đảm bảo username luôn mới.** Một access token còn hiệu lực 15 phút có thể gắn với username đã đổi từ phút thứ 2. Ngược lại, cache 30 giây có thể vẫn trả tên cũ sau khi AS đã cập nhật.

Nếu tính năng yêu cầu tên hiện tại chính xác (ví dụ hiển thị hồ sơ người dùng), có thể lấy dữ liệu đó qua **dịch vụ profile riêng**, có xác thực và phân quyền. Không biến introspection thành API hồ sơ người dùng trả mọi thông tin cá nhân cho tất cả RS.

## 13. Caching introspection khi response chứa username

Để giảm tải AS, RS có thể cache phản hồi introspection tích cực. Nhưng cache đồng thời chứa **quyết định hiệu lực token** và **metadata có thể nhận diện người dùng**.

Mã giả TTL:

~~~text
max_positive_cache_ttl = 30 seconds
clock_safety_margin = 2 seconds

if exp is provided:
    ttl = max(0, min(max_positive_cache_ttl, exp - now - clock_safety_margin))
else:
    ttl = explicitly_configured_short_ttl_or_zero

cache_key = (
    trusted_issuer,
    resource_server_id,
    expected_audience,
    HMAC_SHA256(local_cache_key, bearer_token)
)
cache_value = validated_introspection_metadata
~~~

Nếu token còn 12 giây trước `exp`, TTL tối đa theo công thức là **10 giây**. Đây là ví dụ, không phải TTL mà RFC 7662 bắt buộc.

Các yêu cầu:

1. **Không cache vượt hạn token** hoặc thời gian chính sách cho phép.
2. **Không dùng kết quả cache chéo RS/issuer/audience**, nhất là khi AS lọc metadata theo caller.
3. **Không đưa username/token vào cache key dễ xuất hiện ở log hoặc dashboard**. Nếu cần fingerprint, dùng thiết kế có khóa và vòng đời rõ ràng.
4. **Không cache lỗi timeout/5xx như `active:false`**; đó là lỗi hạ tầng, không phải kết quả xác minh âm.
5. **Không kéo dài cache hết hạn** để cho phép truy cập khi AS mất kết nối.
6. **Không xem metadata được cache là tên người dùng luôn mới**; việc cập nhật tên cần một hợp đồng riêng.

Khi token bị thu hồi ở AS, cache `active:true` tại RS có thể vẫn hợp lệ theo TTL và gây **cửa sổ chậm thu hồi**. Nếu yêu cầu thu hồi gần như tức thì, cần TTL ngắn hơn, cơ chế invalidation hoặc kiến trúc xác minh phù hợp; việc sửa `username` không tự làm token ngừng hoạt động.

## 14. Khi AS hoặc Identity Store không sẵn sàng

Một RS không được dựa vào username cũ để tạo authentication thành công khi **không còn bằng chứng token hợp lệ**.

| Trường hợp | Có kết quả xác minh tin cậy không? | Hành vi phù hợp |
| --- | --- | --- |
| `active:true` và metadata đủ điều kiện policy | Có | Tạo authentication, username tùy chọn |
| `active:true` nhưng không có username | Có thể | Nếu username không bắt buộc, tiếp tục bằng subject/client identity được xác minh |
| `active:false`, dù vẫn còn username trong dữ liệu cũ | Kết quả âm | Từ chối token, thường HTTP 401 |
| `active:true` nhưng sai `aud`/`iss` | Token không đúng ngữ cảnh RS | Từ chối token |
| AS timeout, RS có cache hợp lệ còn TTL | Có, theo chính sách cache | Có thể dùng cache, vẫn kiểm tra thời hạn/scope/ACL |
| AS timeout, RS không có cache hợp lệ | Không | **Fail closed**, có thể trả HTTP 503 |
| Identity Store lỗi nhưng token state vẫn tra được | Tùy contract AS | Có thể bỏ username nếu không bắt buộc và không làm suy giảm xác minh; nếu không đủ thông tin tin cậy, từ chối |
| AS credential introspection của RS sai | RS không được xác thực với AS | Không tự kết luận token invalid; sửa cấu hình và trả lỗi hạ tầng thích hợp |

Phải phân biệt **lỗi authentication** và **lỗi authorization**:

- **401:** không có Bearer token hợp lệ hoặc token bị từ chối (sai hạn, audience, issuer, v.v.).
- **403:** token hợp lệ nhưng scope/quyền nghiệp vụ không đủ.
- **503** (hoặc lỗi hạ tầng được ánh xạ phù hợp): chưa thể xác minh do AS lỗi, không có cache hợp lệ.

Trong các phản hồi công khai, **không đưa username của chủ thể vào mô tả lỗi** chỉ để hỗ trợ debug. Có thể dùng request ID để đội vận hành tra cứu log được phân quyền.

## 15. Opaque token và JWT: username lộ ở đâu?

Với **opaque reference token**, client thường không đọc được metadata username chỉ bằng cách nhìn chuỗi token. RS có thể nhận username qua introspection nếu AS cho phép.

Với **JWT access token có chữ ký nhưng không mã hóa** (JWS), nếu AS đưa username vào payload, **bất cứ ai giữ JWT thường có thể đọc payload sau Base64url decoding**, dù không có khóa ký. Chữ ký bảo đảm tính toàn vẹn, **không bảo vệ bí mật nội dung**.

| Khía cạnh | Opaque reference token | JWT JWS access token |
| --- | --- | --- |
| Username có đọc được từ token string không? | Thường không; metadata ở AS/Token Store | Có nếu payload chứa claim username chưa mã hóa |
| RS lấy username từ đâu? | Từ phản hồi introspection được phép hoặc dịch vụ danh tính tin cậy | Từ claim đã được **xác minh chữ ký/issuer/audience** |
| Khi người dùng đổi tên | Phụ thuộc AS trả snapshot hay dữ liệu hiện tại, và cache RS | JWT đã phát hành giữ claim cũ đến khi token được thay thế |
| Thu hồi trước hạn | AS cập nhật trạng thái; RS thấy qua introspection/TTL cache | RS xác minh offline cần cơ chế bổ sung để biết token đã thu hồi |
| Rủi ro quyền riêng tư | Introspection/Token Store/log chứa username | Bên có chuỗi JWT có thể xem username nếu được đóng gói |

**Không cần đưa username vào JWT hoặc introspection nếu RS không sử dụng.** Nếu JWT cần giữ bí mật payload, có thể cân nhắc JWE với quản lý khóa và bên giải mã phù hợp; nhưng ngay cả khi mã hóa, RS đã giải mã vẫn phải bảo vệ username và các bản sao.

JWT access token và JWT **ID token** của OpenID Connect phục vụ mục đích khác nhau. Đừng dùng access token như một API hồ sơ người dùng hoặc tự coi claim username là bằng chứng đăng nhập thay cho giao thức xác thực danh tính phù hợp.

## 16. Case study: tên người dùng đổi trong hệ thống nhiều tenant

Giả sử:

- AS: `https://auth.example.com`.
- Orders API: audience `https://api.example.com/orders`, scope `orders.read`.
- Người dùng A thuộc tenant `north` với `sub=north-42`, username `lan.nguyen`.
- Người dùng B thuộc tenant `south` với `sub=south-21`, cũng có username `lan.nguyen`.
- AS cấp opaque token cho mỗi người dùng, RS introspect và kiểm tra quyền.

### Tình huống A — Hai người trùng username

Orders API nhận hai token khác nhau đều có `username=lan.nguyen`. Nếu RS dùng username làm khóa ACL, nó có thể trả đơn hàng của người A cho người B.

Thiết kế đúng là liên kết quyền trên dữ liệu bằng **định danh ổn định trong phạm vi tenant/issuer đã xác minh**, ví dụ internal user ID được tra từ cặp `(issuer, sub)` và tenant. Username chỉ hiển thị khi cần.

### Tình huống B — Người dùng đổi tên

Người A đổi từ `lan.nguyen` sang `lan.tran`. Token cũ có thể vẫn còn hạn, và introspection có thể trả tên snapshot hoặc tên hiện tại tùy AS. Orders API tiếp tục xác định quyền bằng ID người dùng ổn định; tên hiển thị có thể được làm mới theo hợp đồng riêng mà không thay đổi chủ sở hữu đơn hàng.

### Tình huống C — Dịch vụ không có username

Backend `batch-reporting` dùng `client_credentials` với audience Reports API. AS trả `client_id`, scope và trạng thái, **không trả username**. RS tạo *service principal* thay vì bịa tài khoản người dùng `batch-reporting`.

### Tình huống D — Token bị thu hồi

AS thu hồi opaque token của người A; introspection mới trả `active:false`. Dù AS hoặc cache vẫn từng biết `username=lan.nguyen`, RS không được dùng username ấy để tiếp tục chấp nhận token đã thu hồi. Với cache còn TTL, cần tuân giới hạn độ trễ thu hồi đã cam kết.

## 17. Ma trận kiểm thử cho username metadata

| Tình huống | Introspection/đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Token người dùng hợp lệ, có username | `active:true`, đúng issuer/aud/scope, username string | RS có thể dùng username để hiển thị; phân quyền bằng ID ổn định |
| Token người dùng hợp lệ, thiếu username | `active:true`, `sub` tin cậy và đủ metadata | Không lỗi chỉ vì thiếu username nếu trường không bắt buộc theo contract |
| Token dịch vụ hợp lệ, không username | `active:true`, `client_id=report-worker` | Tạo service principal, không bịa user principal |
| HTTP 200 nhưng `active:false` | Có/không có username | Không tạo authentication thành công |
| Username trùng hai tenant | Cùng tên, khác issuer/sub/tenant | Không cấp quyền chéo |
| Username đổi sau khi phát hành token | `sub` giữ nguyên, tên hiển thị thay đổi | Quyền đối với dữ liệu không đổi nhầm |
| Username có Unicode/ký tự đặc biệt | Chuỗi hợp lệ | Hiển thị an toàn; không tự chuẩn hóa làm ACL |
| Username chứa email | Chuỗi email có PII | Áp dụng tối thiểu hóa, phân quyền metadata và bảo vệ log |
| Trường username sai kiểu | Number, object, array hoặc null | Không dùng làm string đáng tin; theo contract có thể bỏ qua hoặc từ chối |
| `X-Username: admin` do client gửi | Header không tin cậy | Không sinh authority admin |
| `username=admin`, thiếu scope admin | Metadata đúng tên, scope không cho phép | Không có quyền admin |
| Token đúng username, sai audience | `active:true`, `aud=Payments` | Orders API từ chối |
| Token đúng username, sai issuer | `iss` không đúng AS/tenant | Từ chối |
| Token đúng username và scope, nhưng đơn của người khác | ACL không cho phép | Từ chối nghiệp vụ |
| Introspection không được caller cho phép | HTTP 401/403 hoặc `active:false` theo policy | Không tiết lộ username/token metadata |
| Token vừa bị thu hồi | Introspection mới `active:false` | Không chấp nhận |
| RS cache username cũ nhưng kết quả token còn TTL | Cached metadata | Chỉ dùng theo TTL/chính sách, không coi tên là luôn mới |
| RS cache hết TTL, AS timeout | Không có xác minh còn hợp lệ | Fail closed, có thể 503 |
| Identity Store tạm lỗi nhưng token state hợp lệ | Metadata username thiếu/không cập nhật | Theo contract; không tự giả danh hoặc mở rộng quyền |
| JWT JWS chứa username | Payload chưa mã hóa | Kiểm tra rằng claim có thể bị đọc; giảm dữ liệu nhạy cảm |
| Hệ thống log nguyên introspection response | Username/subject/token có thể lộ | Log an toàn, che credential và metadata ngoài nhu cầu |

## 18. Checklist triển khai production

1. **Định nghĩa:** Có ghi rõ `username` là trường tùy chọn theo RFC 7662 và đại diện cho *resource owner* khi có không?
2. **Nguồn tin cậy:** Username có đến từ hệ thống danh tính được AS xác minh, thay vì tham số/header của client không?
3. **Không nhầm danh tính:** Có phân biệt username, `sub`, `client_id`, `iss` và `aud` không?
4. **Khóa phân quyền:** API có dùng subject/internal ID ổn định trong đúng issuer/tenant làm khóa ACL, không dựa vào username dễ đổi/trùng?
5. **Grant không có người dùng:** Client Credentials có được xử lý thành service principal khi thích hợp?
6. **Dữ liệu tối thiểu:** RS nào không cần username có thể nhận response không chứa username?
7. **Kiểu dữ liệu:** Parser có xử lý username string, trường vắng mặt và dữ liệu sai kiểu theo contract an toàn?
8. **Thay đổi tên:** Hợp đồng có nói username là snapshot hay hiện hành và khả năng stale trong cache?
9. **Token acceptance:** Trước khi dùng metadata, RS có kiểm tra `active`, nguồn AS, audience, thời hạn và ràng buộc token?
10. **Scope/ACL:** Username không tự biến thành role/scope hay quyền trên bản ghi?
11. **Introspection caller:** AS có xác thực/ủy quyền RS và tránh tiết lộ username cho caller không phù hợp?
12. **Riêng tư:** Log, metrics, traces và cache có giới hạn quyền đọc, retention và không chứa token thô?
13. **Caching:** TTL không vượt exp/chính sách, key phân tách issuer/RS/audience, không kéo dài cache hết hạn?
14. **Thu hồi:** RS ngừng chấp nhận token theo chính sách sau khi revoke; không dùng username cũ làm căn cứ cho phép?
15. **Khả dụng:** AS/IdP lỗi được phân loại đúng; RS fail closed khi thiếu bằng chứng token hợp lệ?
16. **Kiểm thử:** Có các test username thiếu/trùng/đổi/sai kiểu, token dịch vụ, sai audience/issuer, thu hồi và AS outage?

**Kết luận:** Trong kiến trúc opaque token, `username` là **metadata có thể đọc được của resource owner**, **không bắt buộc** theo RFC 7662 và **không nên dùng như định danh bất biến hoặc điều kiện phân quyền duy nhất**. Resource Server phải xác minh token và ranh giới issuer/audience/scope trước, sử dụng subject hoặc internal identity đáng tin cậy cho ACL, và chỉ dùng username như thuộc tính hiển thị khi thật sự cần. Cách thiết kế đó giảm rò rỉ thông tin, tránh nhầm tài khoản và vẫn giữ kiểm soát thu hồi/caching của opaque token.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): định nghĩa `username` và các metadata trong response, `active`, yêu cầu bảo vệ introspection.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): client, resource owner, grant, AS/RS và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): trình Bearer token, phân biệt lỗi token và thiếu scope.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): ý nghĩa subject/issuer/audience trong JWT để đối chiếu.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với Resource Server đích.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0 hiện đại.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): xử lý introspection, principal và authorities.
