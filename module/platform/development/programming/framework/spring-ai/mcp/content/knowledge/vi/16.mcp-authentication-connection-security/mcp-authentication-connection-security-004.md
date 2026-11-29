# Kiểm tra issuer, audience, thời hạn token và scope

## Bối cảnh và mục tiêu

Trong **Spring AI MCP**, một ứng dụng AI có thể kết nối **MCP Server** để gọi tools, đọc resources và lấy prompt templates. Khi MCP Server được đưa ra mạng qua **Streamable HTTP**, kết nối không chỉ cần đúng giao thức: nó phải xác định **ai đang gọi**, **access token đó do ai phát hành**, **được phát hành để truy cập server nào**, **còn hiệu lực không** và **được phép thực hiện hành động gì**.

Đó là ý nghĩa của bốn phép kiểm tra trong bài thuộc chương **Xác thực và bảo vệ kết nối MCP**:

- **Issuer — `iss`:** cơ quan phát hành token có nằm trong tập được tin cậy hay không?
- **Audience — `aud`:** token có thực sự dành cho MCP Server này, thay vì một API khác, hay không?
- **Thời hạn — `exp`/`nbf`:** token đã hết hạn, chưa có hiệu lực hoặc nằm ngoài khoảng thời gian cho phép?
- **Scope — `scope`/`scp`:** token có quyền cụ thể cần cho operation và dữ liệu đang truy cập không?

Bốn phép kiểm tra này phải đi cùng **xác thực chữ ký hoặc introspection**, kiểm tra transport, định danh người dùng và **authorization trên đối tượng nghiệp vụ**. Chỉ đọc claims từ một JWT mà không kiểm chứng token **không phải xác thực**.

Sau bài học, bạn có thể:

1. Phân biệt xác thực ở HTTP transport với cơ chế `tools/call`, `resources/read` và `prompts/get` của MCP.
2. Thiết kế trust boundary giữa MCP Client, MCP Server, Authorization Server và backend.
3. Xác minh JWT access token (chữ ký, issuer, audience, expiration, not-before) hoặc introspect opaque token.
4. Cấu hình Spring Security OAuth2 Resource Server với **audience validator tường minh**.
5. Ánh xạ scopes thành quyền đọc/ghi theo từng tool, resource và prompt, đồng thời kiểm tenant/ownership.
6. Phân biệt lỗi **401 Unauthorized** với **403 Forbidden**, xử lý token hết hạn và OAuth discovery.
7. Ngăn token passthrough, nhầm audience giữa nhiều MCP Servers và lộ dữ liệu qua logs/cache.
8. Kiểm thử đầy đủ các ca token giả, sai issuer/audience, hết hạn, thiếu scope và quyền liên tenant.

> **Giới hạn phiên bản:** Tài liệu mô tả nguyên tắc OAuth 2.0, JWT và MCP HTTP authorization cùng mẫu Spring Security hiện đại. MCP và Spring AI thay đổi theo phiên bản; cách công bố *protected resource metadata*, OAuth discovery, các auth flows và property của starter cần kiểm tra theo **MCP protocolVersion** và dependency Spring AI/Spring Security đã khóa. Ví dụ dùng domain `example.test`, issuer, scope và JWT payload **giả lập**; không có token/endpoint nào dùng được ngoài đời.

## 1. MCP Server là một protected resource

Khi MCP Server phục vụ Streamable HTTP, phía HTTP endpoint đóng vai trò **OAuth 2.0 protected resource** (resource server). MCP Client lấy access token thích hợp từ **Authorization Server** (AS) và gửi token khi gọi MCP endpoint.

~~~mermaid
flowchart LR
    User["Người dùng / ứng dụng"] --> App["Spring AI + MCP Client"]
    App -->|"OAuth authorization flow"| AS["Authorization Server"]
    AS -->|"Access token"| App
    App -->|"HTTPS Authorization: Bearer token"| MCP["MCP Server: Resource Server"]
    MCP -->|"JWT signature / JWT validation hoặc introspection"| Verify["Bộ xác thực token"]
    Verify --> Policy["Scope + actor + tenant + object policy"]
    Policy --> Handler["Tool / Resource / Prompt handler"]
    Handler --> Backend["Database / business service"]
~~~

Trong sơ đồ này có **ít nhất ba ranh giới bảo mật**:

| Ranh giới | Trách nhiệm |
| --- | --- |
| **User → ứng dụng AI** | Người dùng đăng nhập, ứng dụng biết user/tenant và chính sách được áp dụng |
| **MCP Client → MCP Server** | MCP Server xác thực access token, audience, scope, transport và session |
| **MCP Server → backend** | Backend kiểm business authorization trên đơn hàng, chứng từ, dữ liệu tenant |

Một kết nối MCP hoạt động tốt ở mức JSON-RPC chưa có nghĩa được bảo vệ: nếu server cho gọi `tools/call` chỉ vì đã hoàn thành `initialize`, một client khác vẫn có thể thực thi hành động trái quyền.

### 1.1. OAuth token đi qua HTTP header, không phải tool arguments

Một request minh họa:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.test
Authorization: Bearer <ACCESS_TOKEN_DUMMY>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":17,"method":"tools/list","params":{}}
~~~

`<ACCESS_TOKEN_DUMMY>` chỉ là vị trí đại diện, **không phải token thật**. Token được truyền bằng HTTP `Authorization` header trong transport phù hợp, **không đặt vào** `params.arguments`, prompt, resource URI, query string hoặc message do model soạn.

Với Streamable HTTP, client có thể dùng các HTTP operations/stream khác nhau tùy protocol; **mọi đường vào được bảo vệ** cần có cơ chế authentication nhất quán. Không chỉ bảo vệ `tools/call` nhưng để `tools/list`, `resources/read` hoặc endpoint stream khác tự do truy cập nếu chúng chứa thông tin nhạy cảm.

### 1.2. STDIO khác HTTP

**MCP qua STDIO** thường được client khởi chạy như một tiến trình con. Quyền truy cập phụ thuộc trust boundary của **local process, OS user, file permissions, sandbox và secrets được cấp**. Không tự áp nguyên mẫu HTTP OAuth `Bearer` middleware cho pipe STDIO rồi nói rằng toàn bộ security đã được giải quyết.

| Vấn đề | Streamable HTTP | STDIO |
| --- | --- | --- |
| Xác thực caller | Thường OAuth bearer/HTTP auth theo MCP authorization | Quyền của tiến trình/host và mô hình tin cậy local |
| Chỗ truyền access token | HTTP `Authorization` header | Không có cùng HTTP header; nếu server con gọi API ngoài thì đó là kết nối khác |
| Kiểm `iss`/`aud`/`exp` | Tại HTTP resource server | Chỉ nếu một access token được dùng ở một ranh giới xác thực phù hợp |
| Transport defense | TLS, Origin, endpoint, session | OS isolation, executable provenance, stdin/stdout |
| Quyền business | Vẫn cần kiểm tại handler/service | Vẫn cần giới hạn hành động/quyền dữ liệu |

Trong phần còn lại, trọng tâm là **MCP Server HTTP được bảo vệ bằng access token**.

## 2. JWT access token và opaque access token

Access token không bắt buộc là JWT. Một hệ thống có thể dùng:

**JWT (self-contained token):** server xác thực chữ ký với public keys/JWKS của issuer đáng tin cậy, sau đó kiểm claims và authorization. Không cần gọi Authorization Server cho mỗi request nếu chính sách không yêu cầu introspection/revocation thời gian thực.

**Opaque token:** chuỗi không mang claims để resource server tự phân tích. Server phải dùng **token introspection** (hoặc cơ chế validation được hệ thống định nghĩa), xác minh token `active`, issuer/audience/scope và thuộc tính còn hiệu lực từ kết quả được xác thực.

| Tiêu chí | JWT access token | Opaque access token |
| --- | --- | --- |
| Kiểm nguồn phát hành | Chữ ký + issuer trust configuration | Introspection qua AS đáng tin |
| Kiểm `aud` | JWT claim `aud` | Metadata token/introspection có audience theo AS |
| Kiểm `exp`/`nbf` | Dựa trên claims đã xác thực và clock | AS `active`/metadata và expiry, tùy introspection contract |
| Kiểm scope | Claims `scope`/`scp` đã được xác thực | Scope trong introspection response |
| Thu hồi token | Thường phụ thuộc TTL/revocation strategy bổ sung | Có thể phát hiện khi AS trả `active: false` |
| Chi phí mỗi request | Kiểm chữ ký local, JWKS cache/rotation | Thường có network call tới introspection endpoint |

**Không đoán JWT chỉ vì token có nhiều dấu chấm.** Nếu hệ thống cấp opaque token, phải chọn `opaqueToken` introspection path của Spring Security hoặc custom validator phù hợp; tự split chuỗi rồi parse payload **không kiểm chứng** có thể tạo lỗ hổng nghiêm trọng.

### 2.1. JWT thường có những gì?

Một JWT thông dụng có ba phần được mã hóa Base64URL:

~~~text
header.payload.signature
~~~

**Giải mã Base64URL không có nghĩa chữ ký hợp lệ.** `alg`, `kid` và thông tin khóa cần được xử lý bởi JWT decoder/validation library từ **trusted issuer configuration**. Đừng tin `jku` hoặc JWKS URL do token tự chỉ định; làm vậy có thể biến việc xác thực thành tải khóa do kẻ tấn công điều khiển.

## 3. Bốn claims cốt lõi và thứ tự kiểm chứng

Đây là **ví dụ phần payload đã decode**, không phải một JWT thực có chữ ký:

~~~json
{
  "iss": "https://auth.example.test/realms/support",
  "sub": "user-742",
  "aud": [
    "https://mcp.example.test/mcp"
  ],
  "exp": 1893456000,
  "nbf": 1767225600,
  "iat": 1767225600,
  "scope": "orders:read reports:create",
  "client_id": "support-assistant",
  "jti": "example-token-id"
}
~~~

`exp`/`nbf`/`iat` là **NumericDate** tính bằng giây từ Unix epoch. Các giá trị thời gian là ví dụ minh họa có thời hạn rất dài để dễ đọc, **không phải khuyến nghị TTL production**. Nên sử dụng access tokens có thời hạn ngắn phù hợp với mức rủi ro.

| Claim | Kiểm tra tối thiểu | Nếu sai |
| --- | --- | --- |
| `iss` | Bằng **issuer URL chính xác** đã cấu hình/trusted | Từ chối token dù chữ ký hợp lệ với issuer khác |
| `aud` | Chứa **định danh protected resource MCP** mà server chấp nhận | Từ chối token dành cho API/server khác |
| `exp` | Thời điểm hiện tại phải **trước** expiration (có giới hạn clock skew hợp lý) | Không chấp nhận access token hết hạn |
| `nbf` | Nếu tồn tại, token chưa được dùng trước `not before` | Từ chối token chưa có hiệu lực |
| `scope`/`scp` | Có các quyền mà operation hiện tại yêu cầu | Từ chối operation thiếu quyền |

Còn cần thêm:

- **Chữ ký và thuật toán hợp lệ:** chỉ nhận các thuật toán/keys được AS tin cậy cấp.
- **Token type/profile khi áp dụng:** không chấp nhận ID token hoặc JWT bất kỳ thay cho access token.
- **`sub`/client identity:** principal có ý nghĩa đúng theo mô hình user-delegated hay machine-to-machine.
- **Tenant/object authorization:** scope đúng không tự chứng minh được phép đọc đơn hàng của tenant khác.
- **Transport/TLS/session:** token đúng không miễn trừ các kiểm soát này.

### 3.1. Chuỗi kiểm chứng

~~~mermaid
flowchart TD
    Req["HTTP request tới /mcp"] --> TLS["TLS, endpoint và Origin policy"]
    TLS --> Bearer{"Có bearer access token?"}
    Bearer -->|Không| U401["401: chưa xác thực"]
    Bearer -->|Có| Format{"JWT hay opaque theo cấu hình?"}
    Format -->|JWT| Verify["Kiểm signature/alg/kid với JWKS tin cậy"]
    Format -->|Opaque| Introspect["Introspection qua AS tin cậy"]
    Verify --> Claims["Issuer + audience + exp/nbf"]
    Introspect --> Claims
    Claims --> Valid{"Token hợp lệ?"}
    Valid -->|Không| I401["401: invalid token"]
    Valid -->|Có| Scopes{"Đủ scopes cho operation?"}
    Scopes -->|Không| F403["403: insufficient scope"]
    Scopes -->|Có| Business{"Đúng actor/tenant/object policy?"}
    Business -->|Không| Deny["403 hoặc 404 theo chính sách an toàn"]
    Business -->|Có| Handler["MCP handler: tools/call, resources/read..."]
~~~

Các mã 401/403 minh họa semantics HTTP chuẩn. **Không giả định mọi lỗi nghiệp vụ đều trả HTTP 403**: một số lỗi có thể được biểu diễn ở tầng MCP JSON-RPC hoặc tool-level `isError` sau khi caller đã qua kiểm soát HTTP.

## 4. Kiểm tra issuer: token đến từ ai?

`iss` thường là URL định danh của Authorization Server. Resource server phải giữ **tập issuer tin cậy trong cấu hình**; không lấy issuer trực tiếp từ token rồi tự động coi URL đó là nơi tin cậy.

Ví dụ:

~~~text
Trusted issuer:
    https://auth.example.test/realms/support

Token 1 iss:
    https://auth.example.test/realms/support     -> có thể tiếp tục kiểm

Token 2 iss:
    https://auth.other-example.test/realm/foo    -> từ chối

Token 3 iss:
    https://auth.example.test/realms/admin       -> từ chối nếu chưa cho phép
~~~

**Đúng issuer chưa có nghĩa token hợp lệ**: còn phải xác thực chữ ký/AS, audience, expiry và scope. Một token được ký bởi cùng hệ thống IAM nhưng cấp cho service khác vẫn phải bị chặn ở MCP Server này nếu `aud` không phù hợp.

### 4.1. Cấu hình issuer và JWKS

Với JWT, resource server thường khám phá metadata/JWKS từ issuer đáng tin cậy. Trong Spring Security, `issuer-uri` giúp thiết lập cấu hình dựa trên issuer metadata trong các bản tương thích.

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test/realms/support
~~~

Thông thường Spring Security dùng decoder và validator mặc định để kiểm issuer và thời hạn, nhưng **không nên dựa vào đoạn YAML này để khẳng định `aud` được kiểm đúng cho MCP resource**. Cần cấu hình audience validator riêng hoặc property audience được **đúng phiên bản** Spring Boot/Spring Security hỗ trợ.

**Không định cấu hình URL JWKS dựa trên `jku` trong JWT chưa được xác thực**. Nếu cần override `jwk-set-uri`, URL phải xuất phát từ cấu hình tin cậy và thuộc cơ sở hạ tầng của issuer đã phê duyệt.

### 4.2. Issuer nhiều tenant

Một số IAM có issuer URL riêng theo tenant; hệ thống khác dùng cùng issuer cho mọi user và chứa claim tenant. Hai trường hợp có mô hình kiểm tra khác nhau:

- **Issuer theo tenant:** allowlist các issuer được hỗ trợ; ánh xạ từng issuer đến decoder/JWKS đáng tin và audience được phép.
- **Issuer chung:** không thể chỉ kiểm `iss` để biết tenant. Phải kiểm tenant claim đã xác thực và quyền thực tế trên resource.
- **Dynamic tenant:** không chọn decoder bằng URL tùy ý do kẻ tấn công đưa vào. Multitenant resolver phải tra một **trusted tenant/issuer registry**.

Một MCP Server dùng service account chung không được suy actor của người dùng cuối từ `client_id` nếu token chỉ đại diện cho chính ứng dụng.

## 5. Kiểm tra audience: token dành cho server nào?

Trong JWT, `aud` có thể là một string hoặc mảng strings. Resource server cần kiểm rằng audience của token **bao gồm audience identifier đã cấu hình cho MCP protected resource**; không so `aud` với tên tool hoặc tên MCP Client.

Ví dụ ứng dụng có hai servers:

~~~text
MCP orders server:
  audience = https://orders-mcp.example.test/mcp

MCP billing server:
  audience = https://billing-mcp.example.test/mcp
~~~

Token `aud=["https://orders-mcp.example.test/mcp"]` chỉ dành cho orders MCP. Nếu người dùng hoặc ứng dụng gửi cùng token đó tới billing MCP, billing phải từ chối dù `iss`, chữ ký và `exp` đều hợp lệ.

| Token claims | Orders MCP | Billing MCP |
| --- | --- | --- |
| `aud=orders-mcp`, issuer trusted | Có thể tiếp tục kiểm scope/quyền | **Reject** audience |
| `aud=billing-mcp`, issuer trusted | **Reject** audience | Có thể tiếp tục kiểm |
| `aud=[orders-mcp,billing-mcp]` | Có thể tiếp tục kiểm nếu resource indicator/policy cho phép | Có thể tiếp tục kiểm nếu policy cho phép |
| Thiếu `aud` | **Reject** theo policy access token MCP | **Reject** |

Các nhãn viết tắt trong bảng đại diện cho **URI audience đầy đủ đã cấu hình**. Không sử dụng kiểm `startsWith("https://orders")` hoặc so substring để coi audience đúng: hãy so khớp **giá trị định danh chính xác**, gồm path nếu audience định nghĩa có path.

### 5.1. Vì sao cần audience dù đã xác minh chữ ký?

Đây là biện pháp chống **confused deputy** và **token replay across resources**:

1. Authorization Server phát token cho **API A** với scope đọc đơn.
2. Ứng dụng vô tình hoặc cố ý chuyển token này sang **MCP Server B**.
3. Nếu B chỉ kiểm chữ ký, issuer và expiry, B có thể tưởng token hợp lệ.
4. Kiểm `aud` ở B sẽ thấy token **không dành cho B** và từ chối.

**Chỉ đúng issuer không ngăn token passthrough.** MCP Server cần xác thực token được phát hành **đúng cho chính resource** mà nó bảo vệ.

### 5.2. Resource indicators và OAuth discovery

Trong luồng OAuth phù hợp với MCP authorization, client có thể sử dụng **resource indicator** (tham số `resource` theo RFC 8707) để yêu cầu access token dành cho protected resource mong muốn. Cách cấp token, metadata, scope và authorization flow phụ thuộc phiên bản MCP/AS.

Một luồng khái quát:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant M as MCP HTTP Server
    participant AS as Authorization Server
    C->>M: HTTP request không có token
    M-->>C: 401 + WWW-Authenticate / resource metadata
    C->>M: Đọc protected resource metadata (theo phiên bản)
    M-->>C: Authorization server(s) và metadata phù hợp
    C->>AS: OAuth authorization với resource=target MCP
    AS-->>C: Access token aud=target MCP
    C->>M: Authorization: Bearer token
    M->>M: Verify signature/issuer/audience/time/scope
    M-->>C: MCP response nếu hợp lệ
~~~

Các endpoint cụ thể, metadata discovery, PKCE/authorization code flow, registration và client type phụ thuộc đặc tả MCP/OAuth đang áp dụng. **Đừng hard-code một URL discovery tùy đoán** hoặc chấp nhận mọi issuer xuất hiện trong metadata không được tin cậy.

### 5.3. Không nhầm `aud` với `client_id`

- `aud`: **ai được phép nhận/sử dụng access token**, thường là resource server/API.
- `client_id` hoặc `azp` trong một số profiles: **client/application được cấp token**, không phải resource audience.
- `sub`: chủ thể của token; có thể là user hoặc client tùy grant.

Một token có `client_id="support-assistant"` không chứng minh nó được phát hành cho `https://orders-mcp.example.test/mcp`. **Cả hai kiểm tra phục vụ mục đích khác nhau**.

## 6. Kiểm tra thời hạn: exp, nbf, iat và clock skew

Token phải có hiệu lực **tại thời điểm sử dụng**, không chỉ khi session được tạo. Một MCP Client có thể initialize thành công lúc 10:00 nhưng access token hết hạn lúc 10:05; lời gọi `tools/call` lúc 10:06 phải chịu kiểm tra token tại HTTP request mới theo contract, không dựa vào handshake cũ.

### 6.1. Expiration (`exp`)

JWT `exp` biểu thị thời điểm **sau hoặc tại đó token không còn được chấp nhận**. Nếu AS cấp token với `exp` cách hiện tại 15 phút, client nên chủ động làm mới token bằng OAuth flow được hỗ trợ. Resource server không được bỏ kiểm chỉ vì request có `Mcp-Session-Id` hoặc kết nối mạng còn mở.

**Không dùng `iat` thay `exp`.** `iat` là lúc phát hành, không phải hạn sử dụng. Token có `iat` mới nhưng `exp` đã qua vẫn bị từ chối.

### 6.2. Not before (`nbf`)

`nbf`, nếu tồn tại, là thời điểm **token bắt đầu có hiệu lực**. Token chưa tới `nbf` phải bị từ chối, trừ dung sai clock skew nhỏ theo cấu hình bảo mật.

### 6.3. Clock skew

Máy phát token, MCP Server và hệ thống kiểm tra có thể lệch đồng hồ vài giây. JWT validators thường cho phép **clock skew nhỏ và có giới hạn** nhằm tránh từ chối sai do lệch thời gian.

| Trường hợp | Kỳ vọng |
| --- | --- |
| `now < nbf` nhiều phút | Reject |
| `now == nbf` khi đúng đồng hồ | Có thể bắt đầu chấp nhận |
| `nbf <= now < exp` | Tiếp tục kiểm các điều kiện khác |
| `now >= exp` ngoài clock skew | Reject |
| Server clock bị lệch nghiêm trọng | Sửa đồng hồ/NTP, không nới skew vô hạn |
| Không có `exp` nhưng policy yêu cầu | Reject theo policy/token profile |

Với môi trường production, cấu hình NTP đồng bộ, log thời điểm đã làm tròn/không chứa token và đặt **skew tối thiểu có lý do**. Ví dụ dung sai 30–60 giây có thể chấp nhận tùy ràng buộc, **không phải mặc định bắt buộc**. Dung sai càng rộng, khoảng thời gian token bị lợi dụng sau hết hạn càng dài.

### 6.4. Token gần hết hạn và streaming

Với Streamable HTTP, có những request và response có thể kéo dài. Cần phân biệt:

- **Kiểm token khi HTTP request được chấp nhận**.
- **Kiểm quyền nghiệp vụ trong quá trình xử lý** nếu dữ liệu/hành động nhạy cảm.
- **Request HTTP tiếp theo** phải có token còn hiệu lực; session ID không thay thế bearer token.
- Cách xử lý stream mở lâu, refresh token và reconnect cần theo transport/SDK/security policy của hệ thống.

Không giả định server sẽ tự động hủy một thao tác đã bắt đầu đúng quyền ngay khi đồng hồ chạm `exp`; đồng thời cũng không cho phép mọi request mới tiếp tục truy cập vì stream/session cũ chưa đóng.

## 7. Kiểm tra scope: quyền này dành cho thao tác nào?

OAuth **scope** mô tả quyền hoặc phạm vi mà token được cấp; một token hợp lệ về chữ ký, issuer, audience và thời gian **vẫn có thể không đủ quyền** để gọi một operation.

Ví dụ hệ thống có:

| Operation MCP | Quyền gợi ý | Thêm kiểm tra |
| --- | --- | --- |
| `tools/list` | `mcp:discover` khi catalog nhạy cảm | Lọc metadata theo actor/tenant |
| `tools/call(name="get_order_status")` | `orders:read` | Actor được phép xem đúng đơn |
| `tools/call(name="create_return_request")` | `returns:write` | Quyền trên đơn, confirmation/idempotency |
| `resources/read` chính sách công khai | Public hoặc `policies:read` theo sản phẩm | URI allowlist, data classification |
| `resources/read` hóa đơn riêng | `invoices:read` | Invoice ownership/tenant isolation |
| `prompts/get` mẫu nội bộ | `prompts:use` nếu có policy | Không lộ dữ liệu bí mật trong template |

**Scope names trong bảng là do hệ thống minh họa định nghĩa, không phải những scope mặc định bắt buộc của MCP.** OAuth/MCP không tự tạo scopes cho từng tool hoặc resource. Bạn phải thiết kế naming, cấp quyền qua AS và thực thi ở MCP Server.

### 7.1. `scope` và `scp`

Một access token có thể biểu diễn scopes dưới dạng:

~~~json
{
  "scope": "orders:read invoices:read"
}
~~~

Hoặc, tùy identity provider/profile:

~~~json
{
  "scp": ["orders:read", "invoices:read"]
}
~~~

`scope` dạng chuỗi phân cách bằng khoảng trắng là convention OAuth phổ biến; `scp` có thể là array hoặc định dạng riêng của issuer. **Không mặc định một token dùng cả hai**. Cấu hình Spring Security authority converter phải khớp với AS và đã được kiểm thử.

Không dùng `contains("orders:read")` trên raw scope string, vì `not-orders:read` có thể chứa substring ấy. Hãy parse thành tập scopes chính xác:

~~~text
requiredScopes = {"orders:read"}
grantedScopes  = {"orders:read", "invoices:read"}

allowed = requiredScopes ⊆ grantedScopes
~~~

### 7.2. Scope không phải quyền sở hữu đối tượng

Token có `orders:read` chưa chứng minh actor được xem **đơn hàng O-200 của tenant khác**. Sau scope check:

1. Lấy actor từ principal đã được xác thực.
2. Resolve order ID bằng repository/service đáng tin.
3. Xác nhận actor có quyền trên đơn đó theo business policy.
4. Chỉ trả những fields được phép; giảm dữ liệu nhạy cảm.

Nếu MCP Client dùng một **shared service-account token**, MCP Server có thể chỉ nhìn thấy **service identity** thay vì end-user identity. Khi đó cần thiết kế delegation/token exchange hoặc kênh identity propagation đáng tin; **không tin `userId`/`tenantId` do model tự đặt trong tool arguments**.

### 7.3. Scope không tự động xác nhận side effect

Token có `returns:write` vẫn không có nghĩa người dùng đã đồng ý tạo một yêu cầu trả hàng cụ thể, càng không có nghĩa được hoàn tiền. Những hành động có side effect cần business validation, anti-replay/idempotency, transaction policy, confirmation và audit **ngoài** OAuth scope.

## 8. Cấu hình Spring Security: xác thực JWT và audience

Một MCP Server HTTP Spring Boot có thể sử dụng **Spring Security OAuth2 Resource Server** để xác thực bearer token **trước khi** request được chuyển vào handler của Spring AI/MCP Java SDK.

### 8.1. Dependencies minh họa

~~~xml
<!-- Đặt trong dự án Spring Boot đã dùng BOM tương thích -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Dependency này dùng để bảo vệ HTTP MCP Server; **không thay thế MCP Server starter**. Chọn WebMVC hay WebFlux và transport trong Spring AI theo phiên bản thực tế.

### 8.2. Cấu hình giá trị tin cậy

~~~yaml
security:
  mcp:
    issuer: https://auth.example.test/realms/support
    jwk-set-uri: https://auth.example.test/realms/support/protocol/openid-connect/certs
    audience: https://mcp.example.test/mcp
~~~

Namespace `security.mcp.*` ở đây là **property custom của ứng dụng**, **không phải Spring AI/MCP built-in**. Hai URL `example.test` là placeholders; một deployment thật cần xác minh issuer metadata/JWKS từ Authorization Server đáng tin. Nếu có chuẩn resource identifier khác, `audience` phải là **định danh thật đã thống nhất với AS**, không tùy tiện đổi thành path request.

### 8.3. Decoder có issuer, thời gian và audience validator

Ví dụ Java cho ứng dụng **Spring Security Servlet/WebMVC**, cần kiểm lại chữ ký builder/constructor của version:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class McpJwtValidationConfiguration {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.mcp.issuer}") String issuer,
            @Value("${security.mcp.jwk-set-uri}") String jwksUri,
            @Value("${security.mcp.audience}") String expectedAudience) {

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withJwkSetUri(jwksUri)
                        .jwsAlgorithm(SignatureAlgorithm.RS256)
                        .build();

        OAuth2TokenValidator<Jwt> issuerAndTimes =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
            boolean accepted = jwt.getAudience() != null &&
                    jwt.getAudience().contains(expectedAudience);
            if (accepted) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Access token không dành cho MCP resource này",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTimes, audienceValidator));
        return decoder;
    }
}
~~~

**Giải thích:**

- `NimbusJwtDecoder` kiểm chữ ký JWT với public keys từ **JWKS URL đáng tin** và thuật toán được cho phép; ví dụ giới hạn vào `RS256` vì issuer mẫu được giả định dùng thuật toán đó. **Không hard-code RS256 nếu issuer thực dùng thuật toán khác**: cấu hình chính xác allowlist được AS bảo đảm.
- `JwtValidators.createDefaultWithIssuer(issuer)` cung cấp các validator mặc định phù hợp cho issuer và thời gian trong Spring Security version tương ứng.
- `audienceValidator` yêu cầu token `aud` **có chứa chính xác** `expectedAudience`, kể cả khi claim dạng array.
- `DelegatingOAuth2TokenValidator` yêu cầu **mọi validator** chấp nhận token.
- Bean `JwtDecoder` chỉ minh họa nhánh **JWT**. Opaque token phải dùng introspection, không đưa vào đây.

Không thay validator mặc định chỉ bằng audience check, vì như vậy có thể vô tình **bỏ kiểm expiration và issuer**. Không sử dụng token đã decode trước chữ ký để làm quyết định tin cậy.

### 8.4. Security filter chain cho HTTP MCP endpoint

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain mcpSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(authorize ->
                    authorize.anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
~~~

**Điều kiện bắt buộc trước khi sử dụng mẫu này:**

1. `/mcp` và `/mcp/**` phải là **đường dẫn thực** mà MCP HTTP Server/transport của bạn phục vụ. Nếu path khác, phải thay và test **mọi method/stream endpoint**.
2. Chain chỉ bảo vệ các paths khớp matcher; cần security chain/authorization policy khác cho phần còn lại của ứng dụng. **Không để endpoint khác mở ngoài ý muốn**.
3. Ví dụ vô hiệu CSRF **chỉ phù hợp khi endpoint MCP là API stateless dùng bearer header và không dùng browser cookie làm credential**. Nếu có cookie/browser-based authorization, cần thiết kế CSRF/Origin đầy đủ.
4. WebFlux dùng `SecurityWebFilterChain` và APIs reactive, **không sao chép nguyên Servlet `HttpSecurity`**.
5. Authentication là tầng đầu. **Phân quyền scope và object** vẫn cần áp dụng tại đúng handler/service.
6. Streamable HTTP còn có quy tắc **Origin/DNS rebinding/session** theo protocol/transport; JWT validation không thay thế chúng.

### 8.5. Không nhầm MCP session với phiên đăng nhập

`Mcp-Session-Id` hoặc connection ID dùng cho lifecycle/routing, **không phải access token**. Một session không mặc nhiên kéo dài hiệu lực của token. Tránh dùng session ID để lấy một token cũ trong cache rồi bỏ kiểm `exp` ở những request mới.

## 9. Áp dụng scope vào tool/resource/prompt nghiệp vụ

Spring Security thường ánh xạ scopes đã xác thực sang authorities có prefix `SCOPE_`, chẳng hạn `orders:read` → `SCOPE_orders:read`, **khi sử dụng converter/default tương thích với issuer**.

### 9.1. Method security trong service của ứng dụng

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class AuthorizedOrderService {

    private final OrderRepository orders;

    public AuthorizedOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public OrderView getOrderStatus(
            String orderId,
            AuthenticatedActor actor) {

        Order order = orders.findRequired(orderId);
        if (!order.canBeViewedBy(actor)) {
            throw new AccessDeniedException(
                    "Không có quyền xem đơn hàng này");
        }
        return OrderView.from(order);
    }
}
~~~

`OrderRepository`, `OrderView`, `Order` và `AuthenticatedActor` là **domain types giả định**; `AccessDeniedException` ở ví dụ cần import/định nghĩa theo application security policy. Để `@PreAuthorize` hoạt động, phải bật method security (chẳng hạn `@EnableMethodSecurity` cho phiên bản phù hợp) và **gọi qua Spring-managed proxy**; self-invocation hoặc handler không qua proxy có thể bỏ qua method interceptor.

Đặc biệt với MCP annotated methods, không được mặc nhiên suy rằng annotation scanner sẽ đi qua Spring AOP proxy. Hãy **gọi một service có method security rõ ràng** và kiểm bằng integration test từ `tools/call` tới service thật.

### 9.2. Ví dụ tool MCP gọi service được bảo vệ

~~~java
import org.springframework.stereotype.Component;

@Component
public class OrderMcpTools {

    private final AuthorizedOrderService orderService;
    private final ActorContextResolver actorResolver;

    public OrderMcpTools(
            AuthorizedOrderService orderService,
            ActorContextResolver actorResolver) {
        this.orderService = orderService;
        this.actorResolver = actorResolver;
    }

    // Import McpTool/McpToolParam từ MCP Java SDK annotation module
    // đúng version, và đăng ký registrar tương ứng.
    @McpTool(
        name = "get_order_status",
        description = "Đọc trạng thái một đơn hàng được cấp quyền")
    public OrderView getOrderStatus(
            @McpToolParam(description = "Mã đơn hàng") String orderId) {
        AuthenticatedActor actor = actorResolver.requireCurrentActor();
        return orderService.getOrderStatus(orderId, actor);
    }
}
~~~

`ActorContextResolver` phải lấy danh tính từ **security/request context đã được xác thực** và truyền được qua transport/thread/reactive boundary theo SDK. Không để model cung cấp `actorId` và không cất actor trong field mutable của singleton Spring bean. Nếu annotation registrar không hỗ trợ context injection cho mô hình này, dùng explicit handler/specification hoặc adapter được SDK hỗ trợ thay vì tạo một argument tùy ý mang danh tính.

### 9.3. Quyền theo operation khác quyền “được liệt kê”

Một client có thể nhận `tools/list` nhưng không đủ scope để gọi một tool cụ thể. Có thể chọn lọc catalog theo actor để giảm lộ metadata, nhưng **bảo vệ thực sự phải ở `tools/call`**. Tương tự:

- `resources/list` không bảo đảm mọi URI đọc được; kiểm ở `resources/read`.
- `prompts/list` không bảo đảm một template chứa dữ liệu riêng được cấp quyền; kiểm ở `prompts/get`.
- Một prompt/template có thể đưa ra lời khuyên gọi tool nhưng **không tự cấp scope**.

### 9.4. 401 và 403

| Tình huống | Phản hồi HTTP thông thường | Ý nghĩa |
| --- | --- | --- |
| Thiếu bearer token cho protected endpoint | **401 Unauthorized** | Chưa xác thực |
| Chữ ký/issuer/audience/exp sai | **401 Unauthorized** | Token không hợp lệ cho resource này |
| Token hợp lệ nhưng thiếu scope | **403 Forbidden** | Đã xác thực, thiếu quyền |
| Scope đúng nhưng actor không sở hữu object | **403** hoặc cách che giấu tồn tại object đã thiết kế | Authorization cấp đối tượng |
| Tool business validation lỗi sau khi qua auth | Có thể là JSON-RPC/tool error | Không mặc nhiên là lỗi HTTP auth |

Theo OAuth bearer token conventions, HTTP response có thể kèm `WWW-Authenticate`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="mcp", error="invalid_token"
~~~

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="mcp", error="insufficient_scope", scope="orders:read"
~~~

Đây là **ví dụ headers mang tính minh họa**. MCP HTTP authorization có thể yêu cầu/cung cấp thông tin protected resource metadata trong `WWW-Authenticate` theo phiên bản tương ứng. Không tùy ý đổi auth challenges hoặc tiết lộ chi tiết token bị từ chối; trả lỗi vừa đủ cho client phục hồi, không lộ thông tin nội bộ.

## 10. Opaque token: kiểm audience và scope từ introspection

Nếu Authorization Server cấp **opaque access token**, cấu hình resource server có thể dùng introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: mcp-resource-server
          client-secret: REPLACE_WITH_SECRET_FROM_SECRET_MANAGER
~~~

Ví dụ chỉ để thấy tên properties, **không lưu secret thật vào source control**; dùng secret manager/environment. Cách enable và API cụ thể phải kiểm Spring Security version. Introspection endpoint và client credentials phải thuộc issuer đáng tin cậy.

Một response introspection hợp lệ có thể cung cấp:

~~~json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-742",
  "aud": ["https://mcp.example.test/mcp"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**Đây là response giả lập, không phải cam kết introspection response luôn có mọi field này.** RFC 7662 có các trường tùy chọn, AS có thể trả metadata khác nhau. Cần xây **custom introspection validation** hoặc một layer kiểm audience/issuer/time/scope phù hợp với contract AS. Spring Security mặc định kiểm `active`, nhưng **đừng mặc định đã kiểm đúng MCP audience và tất cả business scopes** chỉ vì token introspection thành công.

### 10.1. Với opaque token, câu hỏi nào phải được trả lời?

1. Introspection response có đến từ **AS đã cấu hình tin cậy** qua TLS?
2. Token còn `active` và nằm trong thời gian được phép?
3. Kết quả có đủ thông tin **audience/resource binding** hay AS bảo đảm ràng buộc tương đương?
4. Server có xác định đúng actor/client và scopes để phân quyền?
5. Kết quả introspection được cache bao lâu; việc revoke token có cần hiệu lực gần thời gian thực?

Nếu AS không trả `aud` hoặc metadata để resource server xác định token được cấp cho MCP resource, phải **thiết kế lại policy/hợp đồng với AS**, không mặc định “active” nghĩa token dùng được ở mọi API.

## 11. Không chuyển tiếp token nguyên vẹn sang backend khác

Một MCP Server đôi khi gọi tiếp hệ thống thanh toán, email, database API hoặc một MCP Server khác. Có một anti-pattern nguy hiểm:

~~~text
User/App  -- token aud=MCP-A --> MCP-A
MCP-A     -- token nguyên vẹn --> Billing API / MCP-B
~~~

Nếu token chỉ dành cho MCP-A mà MCP-A **chuyển tiếp (passthrough)** sang Billing API, Billing API có thể không kiểm audience và chấp nhận nhầm; hoặc MCP-A đang tạo khả năng lạm dụng bearer token ngoài ý định của người dùng.

Thiết kế đúng:

- MCP-A xác thực access token đầu vào với **aud=MCP-A**.
- Khi MCP-A cần gọi Billing API, nó dùng **token thích hợp dành cho Billing API**, lấy bằng grant/token exchange hoặc service identity theo chính sách.
- MCP-B/Billing API phải kiểm audience **của chính mình**, issuer/time/scope.
- Authorization ở backend vẫn kiểm người dùng/actor, tenant và operation phù hợp.
- Không đưa token đến model, tools, logs, resources hoặc trace payload.

### 11.1. Token exchange và quyền delegated

OAuth 2.0 Token Exchange (RFC 8693) là một phương án **khi Authorization Server hỗ trợ** để đổi token đầu vào thành token phù hợp target resource và phạm vi. Không tự coi token exchange là tính năng bắt buộc của Spring AI MCP starter; triển khai ở security/service layer theo AS đang dùng.

### 11.2. ID token không thay access token

Trong OpenID Connect, **ID token** chứng minh thông tin authentication của end user đối với OIDC client. Không gửi ID token vào MCP Server để gọi tools chỉ vì nó là JWT có `iss`, `aud`, `exp`. Resource server cần **access token** với audience/resource scope phù hợp.

## 12. Kết nối, session và các mối đe dọa ngoài token

Ngay cả token đúng vẫn không đủ bảo vệ nếu HTTP transport bị cấu hình sai.

### 12.1. TLS và endpoint identity

- Dùng **HTTPS/TLS**, xác minh hostname/chứng thư; không tắt TLS verification để “sửa nhanh lỗi MCP”.
- Không lấy token từ query string, resource URI hoặc logs.
- Cấu hình endpoint server/AS/JWKS theo allowlist tin cậy; tránh SSRF qua metadata/discovery không kiểm chứng.
- Dùng `Authorization: Bearer` cho HTTP MCP request phù hợp; không tự chuyển token vào body JSON-RPC.
- Phân biệt môi trường test/prod, tránh token audience production bị gửi qua sandbox.

### 12.2. Origin và DNS rebinding

Streamable HTTP có yêu cầu bảo vệ chống **DNS rebinding** và các yêu cầu có `Origin` không phù hợp theo đặc tả/triển khai. Token validation không tự thay thế **Origin validation**. Với server chạy localhost và có thể được browser truy cập, kiểm Host/Origin và chỉ bind network interfaces cần thiết.

**CORS không phải authorization.** Một CORS allowlist chỉ ảnh hưởng hành vi browser; các HTTP clients khác vẫn có thể gửi request. Server phải kiểm bearer token và quyền trên mỗi đường vào.

### 12.3. Session hijacking và reconnect

`Mcp-Session-Id` không cấp quyền thay bearer token. Nếu một kết nối bị ngắt và client reconnect, phải xác minh lại identity, token và capabilities theo vòng đời mới. Không cache actor trong một session theo kiểu “ai có session ID thì là user trước đó” mà không ràng buộc vào principal/authorization context đáng tin cậy.

### 12.4. Token logs và traces

Không log raw `Authorization` header, JWT, refresh token hoặc token introspection secret. Với thông tin chẩn đoán:

~~~text
requestId:  mcp-req-471
endpoint:   /mcp
operation:  tools/call
tokenCheck: audience_rejected
issuerId:   trusted-support-as
audienceId: mcp-orders
actorId:    [redacted or stable surrogate]
outcome:    HTTP_401
~~~

Những trường trên là **mẫu telemetry**, không phải log thực. Khi lỗi issuer/audience xảy ra, chỉ cần ghi loại lỗi và identifiers đã được phân loại/giảm nhạy cảm; không in nguyên payload JWT hoặc dữ liệu người dùng.

## 13. Kiểm scope theo từng tool nhưng không tin tool arguments

Giả sử MCP Server có hai tools:

~~~text
get_order_status(orderId)       -> orders:read
create_return_request(orderId)  -> returns:write
~~~

Một actor có `orders:read` nhưng thiếu `returns:write` có thể đọc trạng thái đơn được phép, **không được tạo yêu cầu trả hàng**. Kiểm scope phải xảy ra ở resource server/service thật.

### 13.1. Pseudocode cho policy layer

~~~text
onToolsCall(request, verifiedPrincipal):
    toolName = request.params.name

    requiredScope = serverSideToolPolicy.scopeFor(toolName)
    requireAuthenticated(verifiedPrincipal)
    requireExactGrantedScope(verifiedPrincipal, requiredScope)

    actor = resolveActorFromVerifiedPrincipal()
    validateArgumentsAgainstToolSchema(request.params.arguments)

    if toolName == "get_order_status":
        order = repository.findAuthorizedOrder(
            actor, request.params.arguments.orderId)
        return order.status

    if toolName == "create_return_request":
        requireBusinessConfirmationAndIdempotency(...)
        authorizeOrderOwnership(actor, ...)
        return service.createReturn(...)
~~~

Đây là **pseudocode**, không phải Java API/annotation cụ thể. Không tự triển khai một `@McpToolParam String scope` để client báo “tôi có scope”; scope phải đến từ **token đã xác thực**.

### 13.2. Role, scope và consent không đồng nghĩa

| Kiểu kiểm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Authentication** | JWT signature/issuer | Token có đáng tin? |
| **Audience binding** | `aud=MCP orders` | Token dành cho protected resource này? |
| **OAuth scope** | `orders:read` | Token được cấp nhóm quyền gì? |
| **Ứng dụng role** | Customer support agent | Actor thuộc nhóm quyền nào? |
| **Object permission** | Được xem đơn O-123 | Dữ liệu cụ thể có được truy cập? |
| **Business confirmation** | Người dùng xác nhận gửi yêu cầu | Hành động có được phê duyệt? |

Không lấy bất kỳ một hàng nào làm thay thế toàn bộ những hàng còn lại.

## 14. Kiểm tra token trong môi trường nhiều MCP Servers

Một Spring AI ChatClient có thể nhận tool callbacks từ `orders-mcp` và `billing-mcp`. Khi model đề nghị gọi `search` hoặc `issue_invoice`, ứng dụng chọn đúng MCP Client/connection, và HTTP security trên từng server phải tiếp tục xác thực.

~~~mermaid
flowchart LR
    App["Spring AI MCP Client manager"] --> Orders["Connection orders"]
    App --> Billing["Connection billing"]
    Orders -->|"Bearer aud=orders"| OrdersServer["MCP Orders Server"]
    Billing -->|"Bearer aud=billing"| BillingServer["MCP Billing Server"]
    OrdersServer --> OrdersPolicy["orders:read / returns:write"]
    BillingServer --> BillingPolicy["invoices:read / billing:write"]
~~~

**Không dùng cùng access token cho mọi MCP connection chỉ vì cùng Authorization Server phát hành.** Client nên yêu cầu/lưu token theo **resource audience + scope + principal** và security policy được phép. Token cache phải không trộn actors hoặc tenants.

### 14.1. Trùng tool name không làm scope tự trùng

Hai MCP Servers có thể đều công bố `search`. Một server dùng `products:read`, server khác dùng `customers:read`. Spring AI tool callback name/alias và connection routing là chuyện của client; **server đích vẫn phải kiểm scope của token đã được phát hành cho chính mình**.

### 14.2. Token cache theo đúng khóa

Một khóa gợi ý cho access-token acquisition/cache:

~~~text
(authorizationServer,
 targetResourceAudience,
 principalOrServiceIdentity,
 grantedScopeSet,
 tokenBindingOrSessionContext)
~~~

Đây là mô hình logic, không phải key format do MCP quy định. Cần có expiry margin khi tái sử dụng token và refresh theo OAuth grant hiện có; không lưu bearer token dưới dạng plaintext trong logs hoặc cross-tenant shared cache.

## 15. Kiểm thử issuer, audience, expiration và scope

Phần này cần **kiểm thử HTTP security trước khi dùng MCP Inspector**, vì Inspector thông thường không được thiết kế để tự tạo mọi biến thể JWT giả hoặc token giả chữ ký. Dùng test Authorization Server/JWKS hoặc signed test tokens phù hợp, clock được điều khiển và test transport thật khi có thể.

### 15.1. Ma trận kiểm thử tối thiểu

| ID | Access token / request | Kỳ vọng |
| --- | --- | --- |
| A01 | Không có `Authorization` | 401, không chạy MCP handler |
| A02 | Header Bearer rỗng/malformed | 401, không rò lỗi nội bộ |
| A03 | JWT chữ ký sai hoặc giả `alg` không được chấp nhận | 401 |
| A04 | Token ký đúng nhưng `iss` khác trusted issuer | 401 |
| A05 | Token đúng issuer nhưng `aud` dành cho API khác | **401**, không forward sang MCP |
| A06 | Token thiếu `aud` khi policy yêu cầu | 401 |
| A07 | JWT `aud` là mảng chứa target MCP | Qua audience check, kiểm tiếp scope |
| A08 | Token hết hạn (`exp`) ngoài skew | 401 |
| A09 | Token `nbf` ở tương lai | 401 |
| A10 | Token vừa hết hạn trong cấu hình skew | Hành vi đúng theo policy skew đã định |
| A11 | Token thiếu scope `orders:read` | **403** |
| A12 | Token có scope `orders:read` chính xác | Qua scope check; kiểm tiếp ownership |
| A13 | Token chỉ có `orders:read_extra` | **403**, không match substring |
| A14 | Actor có scope nhưng order thuộc tenant khác | 403/404 theo chính sách che thông tin |
| A15 | Token là ID token, không phải access token hợp lệ | 401 |
| A16 | Opaque token `active=false` | 401 |
| A17 | Introspection active nhưng audience không phù hợp | 401 |
| A18 | Endpoint stream/GET khác POST vẫn thiếu token | Bị bảo vệ nhất quán |
| A19 | MCP Session ID đúng, bearer đã hết hạn | 401 cho request mới |
| A20 | Token orders gửi sang billing MCP | Billing từ chối audience |
| A21 | Scope đủ nhưng business confirmation thiếu | Không thực hiện hành động ghi |
| A22 | Key rotation issuer đáng tin | Hệ thống cập nhật JWKS mà không chấp nhận key giả |
| A23 | Đường vào không khớp securityMatcher | Test phát hiện route không được bảo vệ |
| A24 | Client refresh token và thử lại hợp lệ | Không lặp tool side effect ngoài ý định |

**Giữ các test độc lập:** trường hợp sai issuer phải dùng token có chữ ký hợp lệ của issuer khác; trường hợp sai audience phải dùng token được **trusted issuer** ký hợp lệ nhưng cấp sai audience. Nếu dùng JWT có chữ ký sai cho mọi test, kết quả 401 không chứng minh logic `iss`/`aud` chạy đúng.

### 15.2. Đừng đánh đồng mock security context với kiểm JWT

Trong Spring Security tests, `@WithMockUser` hoặc test helper `jwt()` của MockMvc có thể **bỏ qua bước xác thực chữ ký, issuer và audience của JWT thật** bằng cách gắn một principal đã xây sẵn. Chúng hữu ích để test authorization `@PreAuthorize`, nhưng **không chứng minh JwtDecoder đã từ chối token sai claims**.

Để test JWT validation, cần:

1. Test **decoder validator** riêng với token/`Jwt` mẫu đáng tin trong unit tests, kiểm `issuerAndTimes` và `audienceValidator`.
2. Test HTTP filter chain với **signed test JWTs** và JWKS/issuer test fixture hoặc cấu hình test decoder có hành vi xác định.
3. Test end-to-end MCP HTTP endpoint để bảo đảm request bị chặn **trước** `tools/call` khi token sai.
4. Test scope và object authorization sau khi token hợp lệ.

Nếu test có custom/mock `JwtDecoder`, hãy nói rõ đang test **filter chain behavior** chứ không test cryptographic verification thật.

### 15.3. Ví dụ unit test cho audience predicate

Có thể tách audience check thành một hàm Java thuần để test:

~~~java
import java.util.List;

public final class McpAudiencePolicy {

    private final String expectedAudience;

    public McpAudiencePolicy(String expectedAudience) {
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Missing expected audience");
        }
        this.expectedAudience = expectedAudience;
    }

    public boolean accepts(List<String> audiences) {
        return audiences != null &&
                audiences.contains(expectedAudience);
    }
}
~~~

Test JUnit:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class McpAudiencePolicyTest {

    private final McpAudiencePolicy policy = new McpAudiencePolicy(
            "https://mcp.example.test/mcp");

    @Test
    void acceptsExactAudience() {
        assertTrue(policy.accepts(List.of(
                "https://other.example.test/api",
                "https://mcp.example.test/mcp")));
    }

    @Test
    void rejectsOtherAudienceAndMissingClaim() {
        assertFalse(policy.accepts(List.of(
                "https://other.example.test/api")));
        assertFalse(policy.accepts(List.of()));
        assertFalse(policy.accepts(null));
    }
}
~~~

Test trên chỉ chứng minh **logic so khớp audience đã tin cậy**, không kiểm token chữ ký/issuer/expiry. Muốn kiểm toàn bộ OAuth2 Resource Server, cần kết hợp các lớp test nêu trên.

### 15.4. Kiểm bằng MCP Inspector

Với MCP Inspector hoặc client tương thích:

1. Kết nối MCP HTTP endpoint không token để xác minh challenge/metadata khi cần.
2. Cấp access token test hợp lệ cho đúng audience và scope.
3. `initialize` rồi `tools/list` với token hợp lệ.
4. Gọi một read-only tool và quan sát kết quả.
5. Gọi tool thiếu scope bằng token riêng; server phải chặn trước business operation.
6. Tắt/thu hồi/đợi hết hạn token test; request mới phải bị từ chối.
7. Nếu Inspector không cho thay headers/token tùy ý, dùng HTTP test harness thay thế.

**Không đưa token thật vào báo cáo bài học hoặc screenshot công khai.** Chỉ ghi trạng thái token, issuer ID và audience label đã giảm nhạy cảm, kết quả 401/403 và correlation ID.

## 16. Sự cố thường gặp khi triển khai

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| JWT từ IAM khác vẫn vào được | Chỉ decode payload, bỏ kiểm issuer/chữ ký | Dùng JWT decoder với trusted issuer/JWKS |
| Token dành cho API khác gọi được MCP | Không kiểm `aud` | Thêm audience validator cho đúng resource |
| Token hết hạn nhưng session vẫn gọi được | Nhầm MCP session với OAuth authentication | Kiểm token ở mỗi HTTP request, không bỏ `exp` |
| Token mới bị từ chối `nbf` | Đồng hồ server sai/lệch lớn | Đồng bộ NTP, skew nhỏ hợp lý |
| Scope có nhưng Spring báo 403 | Issuer dùng `scp` format lạ hoặc converter không phù hợp | Kiểm mapping authorities/scope claims |
| `orders:read_extra` được nhận như `orders:read` | So chuỗi substring | Parse exact scopes |
| Có `orders:read` nhưng xem đơn của tenant khác | Chỉ kiểm scope, bỏ ownership | Kiểm tenant/object trong service |
| HTTP POST được bảo vệ nhưng GET/stream mở | SecurityMatcher/path thiếu | Bao phủ toàn bộ MCP endpoint/transport |
| 401 từ AS/JWKS khi startup | Issuer URL/metadata/JWKS không đúng hoặc network | Kiểm AS metadata, TLS, config đã khóa |
| Key rotation gây lỗi liên tục | JWKS cache/refresh không phù hợp | Dùng decoder/AS key rotation support chuẩn |
| 403 dù token hợp lệ | Method security/converter/role scope sai | Quan sát authorities thực, không log raw token |
| Mỗi MCP Server dùng chung token | Token cache không tách audience | Resource-bound token acquisition/cache |
| Opaque token active nhưng aud không thấy | Introspection response thiếu metadata | Thiết kế policy với AS, không bỏ check |
| Server chấp nhận ID token | Không phân biệt token types/profiles | Chỉ chấp nhận access token hợp lệ cho resource |
| Dùng `@PreAuthorize` nhưng không hiệu lực | Chưa enable method security, self-invocation, proxy path | Kiểm Spring proxy và integration test |
| Tool callback gọi được dù user không có quyền | Chỉ lọc catalog, không kiểm tại server | Authorization tại `tools/call` và business service |
| HTTP URL token bị ghi vào log | Token nhúng query string hoặc log headers | Header bearer, redaction và secrets policy |
| Lỗi khi reconnect | Client dùng token hết hạn hoặc phiên cũ | Refresh theo OAuth, initialize lại theo transport |

### 16.1. Trình tự chẩn đoán nhanh

~~~text
1. Đúng MCP endpoint và TLS/Origin policy?
2. Đúng Authorization header?
3. Token type/profile hợp lệ và cryptographic verification PASS?
4. Issuer trusted?
5. Audience đúng MCP resource?
6. exp/nbf trong thời gian cho phép?
7. Scope mapping đúng ở Spring Security?
8. Actor/tenant/object permission đúng?
9. Chỉ sau đó mới debug tools/call, resources/read, prompts/get.
~~~

Với lỗi 401, ưu tiên token validation/transport; với lỗi 403, ưu tiên granted authorities và authorization policy. Với `isError: true` của tool sau khi token đã qua HTTP security, hãy kiểm business handler thay vì tự động nới bearer scopes.

## 17. Bài thực hành: bảo vệ một MCP Server quản lý đơn hàng

**Bài toán:** Tạo MCP Server chạy Streamable HTTP cung cấp:

~~~text
Tool get_order_status(orderId)            -> orders:read
Tool create_return_request(orderId)       -> returns:write
Resource order-policy://returns/vi-VN      -> policies:read (theo yêu cầu bài tập)
Prompt draft_return_reply                  -> prompts:use (theo yêu cầu bài tập)
~~~

Đây là **scopes do bài tập tự định nghĩa**, không phải danh sách chuẩn do MCP bắt buộc. Mọi lời gọi cần access token dành cho `https://mcp.example.test/mcp` với issuer `https://auth.example.test/realms/support`.

### Bước 1. Thiết lập Authorization Server test

Dùng issuer/JWKS test có thể tạo **signed access tokens** cho bốn tình huống:

1. Đúng issuer + audience + thời hạn + `orders:read`.
2. Đúng issuer + sai audience, ví dụ token dành cho Billing API.
3. Đúng issuer + audience nhưng `exp` đã qua.
4. Đúng issuer + audience nhưng chỉ có `policies:read`.

Tách cả test sai chữ ký và sai issuer. **Không dùng access token production**, không ghi token trong tài liệu hoặc source.

### Bước 2. Cấu hình Spring Security

- Khai báo decoder với issuer/JWKS đáng tin.
- Thêm `JwtValidators.createDefaultWithIssuer` và audience validator.
- Bảo vệ đúng mọi HTTP paths của MCP transport, stateless bearer theo use case.
- Bật method security/authorization ở tầng service.
- Kiểm mapping `scope`/`scp` sang `SCOPE_*` đúng provider.

### Bước 3. Đăng ký tools/resources/prompts

Dùng MCP Java SDK/Spring AI starter và annotation registrar đúng phiên bản cho tools; kiểm chúng xuất hiện ở `tools/list`, `resources/list` và `prompts/list`. Authorization phải được áp dụng **khi gọi/đọc**, không chỉ khi liệt kê.

### Bước 4. Chạy ma trận JWT

| Token | `get_order_status` | `create_return_request` |
| --- | --- | --- |
| Đúng issuer/aud, còn hạn, `orders:read` | Cho qua scope; kiểm ownership | 403 thiếu `returns:write` |
| Đúng issuer, sai `aud` | **401** | **401** |
| `exp` hết hạn | **401** | **401** |
| Đúng issuer/aud, chỉ `policies:read` | **403** | **403** |
| Có `returns:write` nhưng không sở hữu đơn | Không đủ quyền đọc nếu thiếu `orders:read` | Từ chối theo object policy |

Một test business action phải bảo đảm **không sinh side effect** khi bất kỳ bước nào bị từ chối.

### Bước 5. Tích hợp Spring AI MCP Client và ChatClient

Kết nối Spring AI MCP Client tới URL của MCP Server test, chọn SYNC/ASYNC tùy stack. Model có thể đề nghị gọi `get_order_status` qua MCP tool callback, nhưng **scope/tenant check diễn ra ở MCP Server**. Không đưa access token vào prompt hay để model quyết định audience/scope.

Nếu tích hợp hai MCP Servers có audiences khác nhau, cấp token riêng theo resource/connection. Thử gửi nhầm token orders sang billing để xác minh billing từ chối.

### Bước 6. Thử lỗi và thu thập bằng chứng

- Không token → 401.
- Sai issuer/chữ ký → 401.
- Sai audience → 401 ngay cả khi chữ ký đúng.
- Hết hạn/chưa hiệu lực → 401.
- Thiếu scope → 403.
- Đủ scope nhưng tenant khác → không được xem/sửa.
- MCP session cũ + token hết hạn → request mới bị từ chối.
- Server dùng JWKS key mới sau rotation → vẫn kiểm chữ ký đúng khi keys được phê duyệt.
- ChatClient chỉ nhận tool outputs khi server thật sự cho phép.

Ghi kết quả HTTP, JSON-RPC outcome và business side effects (nếu có) thành các trường riêng; không kết luận “token an toàn” chỉ vì model trả lời đúng.

### Bước 7. Checklist review production

| Điểm kiểm | Trạng thái cần xác nhận |
| --- | --- |
| Issuer allowlist và JWKS/AS provenance | Đã kiểm |
| Chữ ký, algorithm allowlist và token type | Đã kiểm |
| Audience đúng từng MCP endpoint/resource | Đã kiểm |
| Expiration, nbf và clock skew | Đã kiểm |
| Scope exact match và authority converter | Đã kiểm |
| Tenant/object-level authorization | Đã kiểm |
| HTTP paths, TLS, Origin, session | Đã kiểm |
| Không token passthrough sang downstream | Đã kiểm |
| Secret/token không xuất hiện trong logs | Đã kiểm |
| Tests cho 401/403/side effects/reconnect | PASS |

**Tiêu chí hoàn thành:** token ký đúng nhưng sai issuer/audience hoặc hết hạn không vào được MCP handler; token hợp lệ nhưng thiếu scope không gọi được tool/resource bị bảo vệ; actor có scope vẫn không truy cập được dữ liệu tenant khác; MCP Client/ChatClient không được dùng làm nguồn cấp quyền và không đưa bearer token vào ngữ cảnh mô hình.

## 18. Tổng kết

- **`iss`** xác nhận nguồn phát hành; kiểm nó cùng chữ ký/JWKS hoặc kết quả introspection đáng tin.
- **`aud`** giới hạn token vào **MCP protected resource đúng**; không dùng lại token cấp cho API khác hoặc chỉ kiểm issuer.
- **`exp`/`nbf`** kiểm thời hạn từng request, với clock skew nhỏ và có chủ đích; MCP session không thay bearer authentication.
- **`scope`/`scp`** phải được parse/mapped đúng và so khớp **chính xác** theo từng operation; `scope` không thay tenant/ownership/confirmation.
- **JWT và opaque token có cơ chế xác minh khác nhau**: JWT cần decoder + trusted keys + validators, opaque cần introspection và metadata/policy phù hợp.
- Spring Security có thể kiểm issuer/time tự động trong cấu hình JWT chuẩn nhưng **audience phải được xác minh tường minh** theo protected resource và version đang dùng.
- **401** thường dành cho thiếu/invalid token; **403** dành cho token đã xác thực nhưng thiếu quyền. Lỗi tool nghiệp vụ sau authentication là một lớp khác.
- **Đừng chuyển tiếp nguyên bearer token** từ MCP Server A sang API/Server B; dùng token được cấp cho đúng audience bằng cơ chế được AS hỗ trợ.
- Các biện pháp HTTP **TLS, Origin, endpoint authentication, CSRF policy và session isolation** bổ sung cho token validation, không thay thế nhau.
- Kiểm thử theo ma trận **issuer × audience × time × scope × object policy**, không chỉ test một token hợp lệ.

**Tài liệu tham khảo để đối chiếu theo phiên bản:** MCP Specification (Authorization, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring Security OAuth2 Resource Server — https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; JWT (RFC 7519) — https://www.rfc-editor.org/rfc/rfc7519; OAuth 2.0 Bearer Token (RFC 6750) — https://www.rfc-editor.org/rfc/rfc6750; OAuth 2.0 Resource Indicators (RFC 8707) — https://www.rfc-editor.org/rfc/rfc8707; OAuth 2.0 Token Introspection (RFC 7662) — https://www.rfc-editor.org/rfc/rfc7662; OAuth 2.0 Protected Resource Metadata (RFC 9728) — https://www.rfc-editor.org/rfc/rfc9728. Tên API/config cụ thể cần được xác minh với Spring AI, Spring Security và MCP Java SDK của dự án trước khi vận hành.
