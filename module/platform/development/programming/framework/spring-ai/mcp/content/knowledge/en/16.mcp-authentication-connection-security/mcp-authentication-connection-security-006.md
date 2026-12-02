# Cấu hình OAuth phía client và quản lý vòng đời access token

> **Mục tiêu:** Thiết lập một **Spring AI MCP Client** truy cập MCP Server được bảo vệ bằng OAuth qua HTTP; hiểu cách tìm Authorization Server, chọn grant, xin access token đúng **resource/audience/scope**, gửi token an toàn với mỗi request MCP, tái cấp token khi hết hạn và xử lý lỗi `401`/`403` đúng ngữ nghĩa. Người học cũng biết phân biệt token của người dùng và token của ứng dụng, tránh chia sẻ token giữa nhiều MCP Server hoặc tenant, và viết kiểm thử không cần đăng nhập vào hệ thống thật.

**Ngữ cảnh học tập:** Bài thuộc chương **Xác thực và bảo vệ kết nối MCP**, module **SPRING_AI_MCP**. Module khảo sát cách Spring AI dùng Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt theo hợp đồng thống nhất; xây MCP Server/Client, tích hợp `ChatClient`, chọn STDIO/HTTP và kiểm soát lỗi. Ở đây, chúng ta tập trung vào **đầu nối OAuth phía Host/MCP Client**: bảo đảm MCP request đến Server mang credential hợp lệ và được phép, không để model hay tool result tự quyết định token hoặc đặc quyền.

> **Lưu ý phiên bản:** Cơ chế authorization của MCP và API cấu hình Spring AI/MCP Java SDK đã phát triển qua nhiều phiên bản. Các ví dụ minh họa nguyên lý OAuth và kiến trúc tích hợp, không khẳng định mọi phiên bản starter có cùng property, constructor hoặc tự động hỗ trợ toàn bộ discovery/registration. Khi triển khai, phải đối chiếu **đặc tả MCP phiên bản mà Client/Server thương lượng**, tài liệu Spring AI/MCP SDK của bộ dependency đã khóa và chính sách Authorization Server đang sử dụng.

## 1. Bài toán: Kết nối MCP thành công nhưng tool bị từ chối

Một ứng dụng chăm sóc khách hàng dùng Spring AI `ChatClient` và một MCP Server đơn hàng qua Streamable HTTP:

```text
Spring AI Host                  MCP Server Orders
  └─ MCP Client   ──HTTPS──▶    /mcp
                                  ├─ orders_get_status
                                  ├─ orders_list_my_orders
                                  └─ orders_cancel_order
```

`ChatClient` có thể đã biết tool `orders_get_status` từ catalog trước đó. Người dùng hỏi: “Đơn OD-104 đã giao chưa?”. Khi MCP Client gọi Server:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

Server yêu cầu OAuth và trả một HTTP response dạng:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

Lỗi này **không có nghĩa** `orders_get_status` chưa đăng ký. Request đã bị chặn ở **tầng xác thực HTTP** trước khi có thể thực thi hợp đồng MCP.

Sau khi Client lấy được access token hợp lệ:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

Server **vẫn cần kiểm tra** người gọi có quyền xem đơn `OD-104` hay không. Access token xác thực/ủy quyền ở cấp kết nối không phải tấm vé truy cập mọi đối tượng nghiệp vụ.

### 1.1. Ba câu hỏi độc lập

1. **Client là ai?** Ứng dụng nào thực hiện request, đã đăng ký với Authorization Server hay chưa?
2. **Client đang hành động thay ai?** Người dùng cuối đăng nhập hay service account của Host?
3. **Token cho phép điều gì, trên resource nào?** Đúng audience/resource, scope, tenant, thời hạn và những chính sách riêng của MCP Server không?

Một câu trả lời “đã gửi Bearer token” **chưa đủ** trả lời cả ba câu hỏi trên.

## 2. Thành phần và ranh giới tin cậy trong OAuth cho MCP

| Thành phần | Vai trò | Điều cần bảo vệ |
| --- | --- | --- |
| **Người dùng cuối** | Chủ thể yêu cầu trợ lý sử dụng dữ liệu. | Phiên đăng nhập, sự đồng ý, phạm vi dữ liệu. |
| **Spring AI Host** | Chạy `ChatClient`, chọn MCP Clients và tool callbacks. | Không lẫn credential giữa users/use cases. |
| **MCP Client** | Gửi `initialize`, `tools/list`, `tools/call` qua transport. | Chỉ gửi token tới Server đúng đích. |
| **Authorization Server (AS)** | Xác thực/ủy quyền, phát hành access token, có thể cấp refresh token. | Grant, client registration, scope, token policy. |
| **MCP Server / Resource Server (RS)** | Tiếp nhận MCP HTTP requests và kiểm tra bearer token. | Issuer, signature/introspection, audience, scopes và policy. |
| **Business Service** | Đọc/ghi đơn hàng, kho, tài liệu. | Quyền theo đối tượng, tenant và trạng thái nghiệp vụ. |

```mermaid
flowchart LR
    U["Người dùng"] --> H["Spring AI Host<br/>ChatClient"]
    H --> C["MCP Client + OAuth token manager"]
    C -->|"Discovery / token request"| A["Authorization Server"]
    A -->|"Access token đúng phạm vi"| C
    C -->|"Authorization: Bearer ...<br/>MCP over HTTPS"| M["MCP Server<br/>Resource Server"]
    M --> P{"Token hợp lệ<br/>và quyền theo tool?"}
    P -->|"Cho phép"| B["Orders / Inventory APIs"]
    P -->|"Từ chối"| X["401 / 403 hoặc lỗi nghiệp vụ"]
    B --> M
    M --> C
    C --> H
```

**MCP transport** chịu trách nhiệm gửi request; **OAuth layer** cung cấp token; **MCP Server** thực thi quyền. Model chỉ đề nghị tên tool và các đối số theo schema, **không được tạo, sửa hoặc chọn access token**.

### 2.1. OAuth khác đăng nhập của ChatClient

Spring AI `ChatClient` nói chuyện với một **model provider**; MCP Client nói chuyện với một **MCP Server**. Có thể có **hai loại credential riêng**:

- API key/token dùng gọi model provider.
- OAuth access token dùng gọi MCP Server của tổ chức.

Không đưa model API key thành `Authorization: Bearer` cho MCP Server; không đưa MCP access token vào prompt hoặc cấu hình model provider.

### 2.2. OAuth khác quyền nghiệp vụ

Token có scope `orders.read` có thể cho phép gọi loại thao tác “đọc đơn”. Nhưng Server vẫn phải kiểm tra đơn `OD-104` có thuộc khách hàng/tenant hiện tại hay không.

```text
Token hợp lệ + scope orders.read
           ≠
Có quyền đọc mọi đơn trong hệ thống
```

Một tool nhạy cảm cần **authorization ở chính đối tượng**, không chỉ nhìn tên scope.

## 3. OAuth liên quan tới MCP transport nào?

Một điểm cần phân biệt khi chọn cấu hình:

| Transport MCP | Mô hình credential thông dụng | Lưu ý |
| --- | --- | --- |
| **Streamable HTTP** | OAuth bearer token qua HTTP Authorization header khi Server yêu cầu. | Cần HTTPS, discovery, auth challenge và token lifecycle thích hợp. |
| **HTTP+SSE đời cũ** | Có thể dùng auth HTTP tùy phiên bản/triển khai. | Không tự coi endpoint SSE cũ là Streamable HTTP; kiểm tra tương thích. |
| **STDIO** | Process con, environment/OS identity hoặc cơ chế xác thực do ứng dụng thiết kế. | Không mặc định có cùng OAuth HTTP challenge/discovery trên stdin/stdout. |

Trong profile MCP authorization dành cho **HTTP**, MCP Server có thể hoạt động như OAuth Resource Server và hướng dẫn Client xác định Authorization Server. Với STDIO, chương trình có thể dùng credential riêng để gọi backend, nhưng không vì thế mà **giao thức STDIO tự mang OAuth Bearer header**.

### 3.1. Trường hợp STDIO vẫn có OAuth

Ví dụ Server STDIO là một chương trình Java gọi tới Orders API có OAuth:

```text
Spring AI Host --STDIO--> MCP Server process --HTTPS/OAuth--> Orders API
```

Khi đó access token có thể được quản lý **bên trong MCP Server process để gọi Orders API**, khác với việc **MCP Client dùng OAuth để xác thực với MCP Server HTTP**. Cần phân biệt tầng token trước khi thiết kế.

### 3.2. Không truyền token qua tool arguments

Chống ví dụ:

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104",
    "accessToken": "eyJ..."
  }
}
```

Một tool argument có thể được model tạo, lưu trong trace, in ra log và đi qua các thành phần xử lý hội thoại. **Credential phải được gắn ở transport/auth context đáng tin**, không phải nhận từ model/tool schema hoặc prompt.

## 4. Khám phá Authorization Server trong MCP HTTP

Trước khi lấy token, MCP Client phải biết **Authorization Server nào** được MCP Server chấp nhận. Trong các phiên bản MCP authorization dựa trên OAuth hiện đại, luồng có thể sử dụng **OAuth 2.0 Protected Resource Metadata** để khám phá các Authorization Servers được liên kết với MCP Server.

### 4.1. 401 challenge và resource metadata

Một dạng response minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://orders-mcp.example.internal/.well-known/oauth-protected-resource"
```

Client lấy metadata tài nguyên được bảo vệ (nếu profile/Server hỗ trợ):

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: orders-mcp.example.internal
Accept: application/json
```

Metadata minh họa:

```json
{
  "resource": "https://orders-mcp.example.internal/mcp",
  "authorization_servers": [
    "https://login.example.internal"
  ],
  "scopes_supported": [
    "orders.read",
    "orders.write"
  ]
}
```

Đây là **ví dụ cấu trúc theo hướng OAuth Protected Resource Metadata**, không phải một JSON response bắt buộc của mọi MCP Server. Đường dẫn well-known và cách gửi challenge phải đối chiếu **đặc tả phiên bản đang triển khai**; đừng mã hóa cứng một URL rồi gọi đó là mọi trường hợp chuẩn.

### 4.2. Metadata của Authorization Server

Sau khi xác định issuer/Authorization Server được tin cậy, Client tìm các endpoint phù hợp từ metadata đã được xác minh; mô hình OAuth Authorization Server Metadata thường dùng đường dẫn `.well-known` và các trường như:

```json
{
  "issuer": "https://login.example.internal",
  "authorization_endpoint": "https://login.example.internal/oauth2/authorize",
  "token_endpoint": "https://login.example.internal/oauth2/token",
  "jwks_uri": "https://login.example.internal/oauth2/jwks",
  "code_challenge_methods_supported": ["S256"]
}
```

Đây là metadata **minh họa**, không phải cam kết endpoint thực của một nền tảng. MCP Client thực tế phải kiểm tra:

- Issuer được tổ chức/phần mềm tin cậy;
- URL HTTPS và TLS được xác minh;
- Endpoint đúng với issuer và grant đang hỗ trợ;
- PKCE nếu dùng authorization code grant;
- Client registration hợp lệ theo yêu cầu của Authorization Server;
- Không tự chuyển credentials sang một Authorization Server ngoài danh sách được phê duyệt.

### 4.3. Discovery không có nghĩa tin mọi URL được trả về

Nếu một MCP Server không đáng tin gửi:

```text
authorization_servers:
  - https://evil.example/collect-token
```

Client **không được** vô điều kiện gửi client secret, refresh token, authorization code hay token sẵn có tới URL đó. Metadata là **dữ liệu cần thẩm định**, không phải chỉ thị có đặc quyền.

Biện pháp thường dùng:

1. Cho phép một tập issuer/AS theo cấu hình quản trị, hoặc trust policy rõ ràng.
2. Kiểm soát chuyển hướng (redirect) và URL được phép trong quá trình metadata discovery.
3. Chống SSRF: không fetch metadata từ IP nội bộ/metadata cloud hoặc host không được cho phép do URL do bên ngoài trả về.
4. Không dùng access token của Server A cho Server B dù cùng một tổ chức phát hành.
5. Không đưa token/secret vào query string hoặc thông báo lỗi.

**Tóm tắt:** Discovery giúp tìm đúng nơi xin token; **trust policy** quyết định nơi đó có được tin không.

## 5. Chọn OAuth grant theo kiểu Host

Không phải mọi MCP Client đều có người dùng tương tác. Phương thức cấp token phụ thuộc **ai đang được đại diện**.

| Tình huống | Hướng grant thích hợp | Đặc trưng |
| --- | --- | --- |
| Ứng dụng web/desktop có người dùng đăng nhập, cần đọc dữ liệu theo người dùng | **Authorization Code + PKCE** khi được AS và profile hỗ trợ. | Có bước chuyển hướng/người dùng chấp thuận, token gắn với ngữ cảnh người dùng. |
| Backend service gọi MCP Server bằng danh tính ứng dụng | **Client Credentials** nếu AS/Resource Server cho phép. | Không đại diện một người dùng cụ thể; scope theo service account. |
| Workload có hệ thống identity liên kết | Token exchange/workload federation theo chính sách triển khai khi được hỗ trợ. | Không tự giả định mọi MCP Server/AS hỗ trợ. |
| MCP STDIO kết nối process cục bộ | Không mặc định theo OAuth HTTP grant. | Xác định quyền process và cách Server gọi backend. |

**Lưu ý quan trọng:** Khả năng cấp `client_credentials` hoặc refresh token là **quyết định của Authorization Server và profile được dùng**, không phải đặc tính bắt buộc của mọi MCP Client/Server. Nếu ứng dụng cần quyền **theo người dùng**, dùng một token ứng dụng toàn quyền có thể làm mất khả năng phân quyền từng người.

### 5.1. Authorization Code + PKCE

Một luồng tương tác (khái quát):

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Spring AI Host / OAuth Client
    participant A as Authorization Server
    participant M as MCP Server
    H->>M: MCP HTTP request thiếu token
    M-->>H: 401 + thông tin discovery/challenge
    H->>A: Khám phá endpoint + client registration
    H->>H: Tạo state + PKCE verifier/challenge
    H-->>U: Điều hướng authorize với scope/resource
    U->>A: Đăng nhập / đồng ý theo chính sách
    A-->>H: Authorization code tại redirect URI
    H->>A: Đổi code + code_verifier lấy token
    A-->>H: Access token (+ refresh token nếu được cấp)
    H->>M: MCP HTTP request với Bearer token
    M-->>H: MCP JSON-RPC response
```

Các kiểm soát quan trọng:

- Dùng **PKCE S256**, `state` chống CSRF/chèn luồng, và redirect URI đăng ký chính xác.
- Đảm bảo authorization code chỉ đổi tại đúng token endpoint của issuer đã xác minh.
- Không dùng `implicit grant` hoặc Resource Owner Password grant làm đường tắt cho ứng dụng mới.
- Không đưa authorization code, access token hay refresh token qua công cụ model hoặc nội dung chat.
- Cần hiểu có thể cần đăng ký Client trước (tĩnh hoặc cơ chế registration được AS hỗ trợ); discovery **không tự cấp client identity**.
- Có thể cần yêu cầu `resource`/audience đúng MCP Server theo OAuth Resource Indicators khi profile sử dụng.

### 5.2. Client Credentials

Với ứng dụng backend cần token theo service account:

```http
POST /oauth2/token HTTP/1.1
Host: login.example.internal
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_CLIENT_ID_AND_SECRET_REDACTED

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders-mcp.example.internal%2Fmcp
```

Đây là ví dụ minh họa nơi AS chấp nhận **client authentication bằng Basic**, grant `client_credentials` và tham số `resource`. Những trường/method cụ thể phụ thuộc AS và profile OAuth. Giá trị Basic chỉ là placeholder, **không phải credential thật**.

Client Credentials thường chỉ cấp **access token**; khi hết hạn, Client thường xin **token mới bằng client credentials**, không mặc định có refresh token.

**Đừng nhầm**: token service account có scope `orders.read` không chứng minh có quyền đọc đơn của mọi khách hàng. Khi cần policy theo người dùng cuối, phải có cách truyền danh tính ủy quyền đáng tin và kiểm tra tại Server.

## 6. Resource, audience và scope: token đúng đích mới quan trọng

Một Host có hai MCP Servers:

```text
orders-mcp.example.internal
inventory-mcp.example.internal
```

Một sai lầm nghiêm trọng là dùng chung **một bearer token bất kỳ** cho cả hai vì các Server cùng thuộc công ty.

### 6.1. Ba cấp độ kiểm tra

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Issuer (`iss`)** | Ai phát hành token, có nằm trong danh sách AS được tin không? | `https://login.example.internal`. |
| **Audience / resource (`aud` hoặc cơ chế phù hợp)** | Token được phát hành cho tài nguyên nào? | MCP Orders, không phải MCP Inventory. |
| **Scope (`scope`/`scp` theo AS)** | Token cho phép loại thao tác nào? | `orders.read` chứ không phải `orders.cancel`. |

**Không phải token nào cũng là JWT.** Nếu token là opaque token, Resource Server có thể dùng introspection hoặc cơ chế đã thống nhất để xác minh. Không được yêu cầu Client tự decode JWT và coi đó là kiểm tra bảo mật.

### 6.2. Token không được dùng lại giữa các MCP Server

Một cache token nên gắn ít nhất với:

```text
TokenCacheKey:
  authorizationServer / issuer
  clientRegistration
  principal / service identity
  resource / audience
  scope set
  tenant / authorization context (nếu áp dụng)
```

Đây là thiết kế ứng dụng, không phải một class bắt buộc của Spring AI. Việc gộp cache chỉ theo `client_id` có thể cấp nhầm token dành cho `orders` sang `inventory` hoặc đưa token người dùng A cho người dùng B.

### 6.3. Không coi scope là quyền theo từng dòng dữ liệu

`orders.read` có thể cho phép đọc đơn **trong phạm vi principal**. MCP Server phải kiểm tra riêng `orderId`:

```text
if token is valid
and has scope orders.read
and order.tenant == principal.tenant
and order.owner == principal or role permits:
    return authorized order status
else:
    deny access
```

Đoạn này là **mã giả authorization**, không phải một API MCP chính thức.

### 6.4. Token passthrough không an toàn

Không tự lấy token của một dịch vụ frontend/API rồi chuyển nguyên vẹn sang MCP Server khác. Điều đó có thể gây **confused deputy** hoặc vi phạm audience và quy tắc ủy quyền.

Một MCP Server **không nên** nhận token của Client rồi tùy tiện chuyển tiếp token đó cho một downstream API khác không phải resource đích. Nếu cần gọi downstream theo người dùng, phải thiết kế token exchange/on-behalf-of hoặc cơ chế được AS và các Resource Servers cho phép, với kiểm tra audience/scope đầy đủ.

## 7. Phân biệt access token và refresh token

| Đặc điểm | Access token | Refresh token |
| --- | --- | --- |
| Mục đích | Truy cập MCP Resource Server được phép. | Xin access token mới từ Authorization Server theo grant. |
| Nơi sử dụng | `Authorization: Bearer` của MCP HTTP request. | **Token endpoint**, không gửi tới MCP Server. |
| Thời hạn | Thường ngắn, do AS cấu hình. | Có thể dài hơn, có thể xoay vòng, hết hạn hoặc bị thu hồi. |
| Chủ thể lưu | Token manager/authorized client của Host. | Kho credential bảo vệ chặt hơn, gắn principal/client. |
| Khi hết hạn | Refresh hoặc xin lại bằng grant phù hợp. | Đăng nhập lại/tái ủy quyền nếu refresh không hợp lệ. |

**Refresh token không phải lúc nào cũng được cấp.** Đặc biệt với `client_credentials`, thông thường Client **xin token mới** bằng chính grant đó. Với authorization code, AS có thể cấp refresh token nếu client/scope/policy cho phép, và có thể áp dụng **refresh token rotation**.

### 7.1. Vòng đời token như một state machine

```mermaid
stateDiagram-v2
    [*] --> NO_TOKEN
    NO_TOKEN --> AUTHORIZING: cần thực hiện OAuth grant
    AUTHORIZING --> VALID: nhận token, kiểm tra metadata/expiry
    AUTHORIZING --> AUTH_FAILED: người dùng từ chối / AS lỗi
    VALID --> EXPIRING: gần hết hạn theo skew
    EXPIRING --> REFRESHING: có refresh token hợp lệ
    EXPIRING --> AUTHORIZING: cần xin lại theo grant
    REFRESHING --> VALID: refresh thành công
    REFRESHING --> REAUTH_REQUIRED: invalid_grant / refresh bị thu hồi
    VALID --> REAUTH_REQUIRED: AS hoặc RS xác nhận cần cấp lại
    VALID --> REVOKED: logout / thu hồi quyền
    REAUTH_REQUIRED --> AUTHORIZING: user/service bắt đầu lại grant
    AUTH_FAILED --> AUTHORIZING: thử lại theo chính sách
    REVOKED --> [*]
```

Những tên state là **mô hình quản lý ứng dụng minh họa**, không phải trạng thái chuẩn do MCP/Java SDK định nghĩa.

### 7.2. Thời điểm “gần hết hạn”

Nếu access token hết hạn lúc `10:00:00Z`, đừng đợi đúng giây đó mới tính refresh. Có độ trễ:

- Mạng giữa Host và Authorization Server.
- Đồng hồ của Client/Server lệch nhau.
- Hàng đợi request lớn, retry/backoff.
- Token có thể hết hạn trong lúc MCP Server xử lý yêu cầu dài.

Có thể dùng **clock skew** (ví dụ khoảng vài chục giây hoặc theo yêu cầu hệ thống) để chủ động đổi token sớm. Giá trị phải tùy TTL của token; không đặt ngưỡng lớn hơn cả vòng đời token rồi liên tục refresh.

## 8. Cấu hình Spring Security OAuth2 Client trong Spring Boot

Spring AI MCP Client có thể dùng một **HTTP transport** được cấp Bearer token bởi Spring Security OAuth2 Client hoặc một token manager tương đương. **Không mặc định** mọi Spring AI MCP starter tự nối OAuth vào tất cả MCP transports chỉ vì đã thêm `spring.security.oauth2.client.*`.

### 8.1. Dependencies và lớp chịu trách nhiệm

Một ứng dụng Spring Boot thường cần các capability:

```text
Spring AI MCP Client starter
    └─ khởi tạo MCP Clients, STDIO/HTTP transport, tool discovery

Spring Security OAuth2 Client
    └─ ClientRegistration, authorized-client management,
       token acquisition/refresh, token persistence

Application HTTP transport customizer / request authenticator
    └─ lấy token đúng issuer/resource/principal
       rồi thêm Authorization header tới MCP HTTP request
```

**Điểm phụ thuộc phiên bản:** Tên artifact, cấu hình `streamable-http` và khả năng gắn `WebClient`/`RestClient`/HTTP request hook vào MCP SDK thay đổi. Trong dự án thật, phải xác minh transport adapter đang dùng **nhận được OAuth2AuthorizedClientManager/token supplier** qua API được tài liệu hóa, chứ không chỉ thêm một bean rồi hy vọng tự có auth.

### 8.2. Ví dụ `application.yml` cho service-to-service

Ví dụ một Authorization Server có client registration `orders-mcp`:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          orders-mcp:
            provider: company-auth
            client-id: ${ORDERS_MCP_CLIENT_ID}
            client-secret: ${ORDERS_MCP_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope:
              - orders.read
        provider:
          company-auth:
            token-uri: https://login.example.internal/oauth2/token

# Các property kết nối MCP bên dưới chỉ là ví dụ khi starter hỗ trợ
# streamable-http.connections. Không hàm ý OAuth tự nối vào transport.
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        streamable-http:
          connections:
            orders-prod:
              url: https://orders-mcp.example.internal/mcp
```

Trong cấu hình trên:

- `ORDERS_MCP_CLIENT_ID` và `ORDERS_MCP_CLIENT_SECRET` do hệ thống secret/env cung cấp.
- `client_credentials` dùng **danh tính ứng dụng**, không phải delegated user identity.
- `scope` mô tả yêu cầu quyền, nhưng Authorization Server có thể chỉ cấp một tập scope con.
- Thuộc tính `token-uri` dành cho một AS cụ thể; khi có discovery thực tế, phải tuân theo issuer/metadata và quy tắc của giải pháp đã chọn.
- **Không có dòng nào bảo đảm Spring AI MCP HTTP request tự động mang Bearer token** nếu chưa kết nối token manager vào HTTP transport.

### 8.3. Không lưu client secret trong Git

Chống ví dụ:

```yaml
client-id: orders-host
client-secret: production-secret-written-in-repository
```

Hậu quả: credential có thể lộ qua source control, CI logs hoặc file cấu hình của người không có quyền. Với production, dùng secret manager/environment bảo vệ, quyền tối thiểu và cơ chế rotation. Không đưa secret vào Java command-line arguments hoặc URL query string.

## 9. Spring Security `OAuth2AuthorizedClientManager`: quản lý token cho backend

Ở Spring Security OAuth2 Client, `OAuth2AuthorizedClientManager` là abstraction hữu ích để lấy hoặc tái cấp một `OAuth2AuthorizedClient` theo registration/principal. Nó **không phải một loại MCP Client**.

### 9.1. Ví dụ bean cho service backend không phụ thuộc HTTP servlet request

```java
// Minh họa Spring Security OAuth2 Client (servlet-side service manager).
// Bổ sung imports tương ứng với phiên bản Spring Security được khóa.
@Bean
OAuth2AuthorizedClientManager oauth2AuthorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService authorizedClientService) {

    var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
            registrations, authorizedClientService);

    var provider = OAuth2AuthorizedClientProviderBuilder.builder()
            .clientCredentials()
            .refreshToken()
            .build();

    manager.setAuthorizedClientProvider(provider);
    return manager;
}
```

Ý nghĩa:

- `clientCredentials()` hỗ trợ cấp access token mới theo grant ứng dụng nếu registration được phép.
- `refreshToken()` hỗ trợ refresh khi một authorized client thực sự có refresh token và chính sách cho phép.
- Đưa cả hai provider **không biến client_credentials thành flow refresh token**. Mỗi registration chỉ dùng grant được hỗ trợ.
- `AuthorizedClientServiceOAuth2AuthorizedClientManager` phù hợp cho những use case không gắn trực tiếp với một servlet request, nhưng cách lưu authorized clients vẫn cần thiết kế theo triển khai.

Khi dùng **reactive/WebFlux**, phải chọn các abstraction phản ứng của Spring Security tương ứng; không sao chép nguyên manager servlet sang reactive pipeline.

### 9.2. Lấy token theo registration và danh tính đáng tin

```java
// Minh họa service account; không phải toàn bộ HTTP transport implementation.
OAuth2AuthorizeRequest request =
        OAuth2AuthorizeRequest.withClientRegistrationId("orders-mcp")
                .principal("orders-mcp-host-service")
                .build();

OAuth2AuthorizedClient authorized = authorizedClientManager.authorize(request);

if (authorized == null || authorized.getAccessToken() == null) {
    throw new IllegalStateException("OAuth authorization failed");
}

String tokenValue = authorized.getAccessToken().getTokenValue();
Instant expiresAt = authorized.getAccessToken().getExpiresAt();

// tokenValue chỉ được đưa vào Authorization header của MCP transport
// được cấu hình cho orders-prod, không ghi log/không đưa vào prompt.
```

Ở môi trường thực, cần tránh giữ `tokenValue` trong singleton global, thread-local không dọn sạch hoặc debug logs. `principal("orders-mcp-host-service")` là một định danh ổn định của service context trong ví dụ **client_credentials**; không dùng chuỗi này để mạo danh người dùng cuối.

### 9.3. Với người dùng đăng nhập tương tác

Host web sử dụng Authorization Code + PKCE cần quản lý authorized client **theo principal/phiên và client registration**, thường phối hợp SecurityContext, `OAuth2AuthorizedClientRepository` hoặc `OAuth2AuthorizedClientService` tùy kiến trúc.

Một Web application có thể dùng `DefaultOAuth2AuthorizedClientManager` cho luồng request có servlet context. Nó không tự thay cho `AuthorizedClientServiceOAuth2AuthorizedClientManager` ở mọi background job và cũng không làm token “được cấp cho user” nếu chỉ truyền một username string do model tự tạo.

Với token theo người dùng:

- Dùng authentication context đã được Server xác minh.
- Chỉ chọn authorized client của **đúng principal**.
- Không chia sẻ credential giữa hội thoại/người dùng.
- Khi user logout hoặc mất quyền, thực hiện xóa/invalidate token cache theo chính sách.
- Phân biệt quyền của app và quyền của người dùng; không tự fallback sang service token rộng hơn khi user token thiếu quyền.

## 10. Gắn access token vào MCP HTTP transport

Đây là bước thường gây nhầm lẫn: **OAuth token manager lấy token**, còn **MCP HTTP transport gửi request**. Cần kết nối hai lớp tại **đúng HTTP client/request hook** được Spring AI MCP SDK hỗ trợ.

### 10.1. Kiến trúc đề xuất

```text
McpConnectionRegistry:
  orders-prod:
    endpoint  = https://orders-mcp.example.internal/mcp
    oauthRegistration = orders-mcp
    resourceAudience  = orders-mcp target
    scopes            = orders.read

RequestAuthentication:
  input  = trusted connectionId + trusted principal
  output = short-lived access token for that connection/resource

MCP HTTP Transport:
  before sending request:
    Authorization: Bearer <token>
  after 401:
    report authentication failure to token manager
    retry only if operation is safe to replay
```

Đây là **thiết kế adapter Host**, không phải cú pháp property MCP tiêu chuẩn.

### 10.2. Pseudocode HTTP transport interceptor

```text
function sendMcpHttpRequest(connection, authenticatedPrincipal, request):
    assert connection is from trusted registry
    assert request.destination == connection.endpoint

    authorizedClient = tokenManager.authorize(
        registration = connection.oauthRegistration,
        principal = authenticatedPrincipal,
        resource = connection.resourceAudience,
        scopes = connection.approvedScopes
    )

    if no authorizedClient:
        fail AUTHORIZATION_REQUIRED

    response = httpTransport.send(
        request,
        headers = {
            "Authorization": "Bearer " + authorizedClient.accessToken,
            "Content-Type": "application/json"
        }
    )

    if response.status == 401:
        tokenManager.markRejectedIfAppropriate(authorizedClient)
        fail or perform one safe reauthorization-and-retry according to policy

    return response
```

**Các tên hàm trong khối trên là pseudocode**, không phải Java/Spring AI API. Đặc biệt, một `OAuth2AuthorizedClientManager` thuần Spring Security không mặc định nhận `resourceAudience` trong method `authorize` theo chữ ký trên; phải cấu hình/cấp thêm OAuth authorization attributes hoặc tùy biến request parameters theo AS/profile được dùng.

### 10.3. Vấn đề `resource` trong OAuth

Khi MCP authorization profile yêu cầu **Resource Indicators**, Client cần yêu cầu token nhắm tới MCP Server đúng đích. Spring Security registration `scope` không tự thêm tham số `resource` cho mọi grant và version.

Các phương án triển khai:

1. Dùng hỗ trợ native của MCP SDK nếu có và được kiểm thử.
2. Cấu hình custom OAuth2 access-token response client/authorization request customizer có hỗ trợ tham số `resource` theo grant.
3. Dùng OAuth library/token manager tương thích với Authorization Server, sau đó tích hợp Bearer token qua transport hook.

Luôn kiểm tra **token được Resource Server chấp nhận cho đúng audience**, thay vì chỉ xác minh có nhận một chuỗi access token.

### 10.4. Những request nào cần Bearer?

Nếu Server yêu cầu xác thực qua HTTP, tất cả những HTTP request MCP trong phạm vi được bảo vệ cần đi qua transport auth policy phù hợp: request initialize/discovery/tool calls, các luồng GET/SSE liên quan hoặc kết thúc session nếu transport có sử dụng. Không chỉ gắn token vào `tools/call` mà quên các request khác.

Một số request discovery tới well-known endpoints có thể không yêu cầu token; không gửi bearer token tới những URL đó nếu không có lý do và chính sách hợp lệ. **Không dùng chung HTTP client với header Authorization cố định cho cả Resource Server và những URL discovery bên ngoài**.

## 11. Xử lý `401`: token thiếu, hết hạn hoặc bị từ chối

Một HTTP `401 Unauthorized` thường báo yêu cầu xác thực chưa đạt, có thể kèm `WWW-Authenticate`.

| Tình huống | Nguyên nhân khả dĩ | Ứng xử của Client |
| --- | --- | --- |
| Chưa có bearer token | Chưa chạy OAuth grant / chưa gắn header. | Khám phá/chạy authorization flow, không tự gửi tool call vô danh mãi. |
| Token hết hạn | `exp` đã qua hoặc clock skew. | Refresh/xin token mới bằng grant phù hợp. |
| Token bị revoke | Logout, admin thu hồi hoặc policy đổi. | Xóa token bị bác, tái ủy quyền khi cần. |
| Sai audience/resource | Token thuộc Server khác. | Không sửa bằng retry cùng token; xin đúng resource. |
| Sai issuer hoặc signature | AS không được tin, JWT/opaque validation thất bại. | Kiểm tra cấu hình AS và Resource Server, không tắt validation. |
| Missing client registration | Client không được AS chấp nhận. | Đăng ký client hợp lệ hoặc báo cấu hình sai. |
| Discovery/challenge không đáng tin | Resource Server cung cấp metadata không được duyệt. | Từ chối, không gửi secrets ra ngoài. |

### 11.1. Không retry vô hạn

Một chính sách đơn giản:

1. Gửi token còn hiệu lực.
2. Nếu `401`, xác định token có khả năng đã hết hạn/bị thu hồi và kiểm tra challenge hợp lệ.
3. Thử tái cấp token **tối đa theo hạn mức quy định** (ví dụ một lần cho operation đọc an toàn).
4. Nếu vẫn `401`, dừng và báo xác thực thất bại/đòi người dùng tái đăng nhập.

**Không lấy token mới rồi tự động gọi lại mọi tool ghi.** Nếu request đã tới Server và có tác dụng phụ trước khi connection hỏng, retry có thể tạo tác vụ trùng.

### 11.2. Ngữ nghĩa lỗi ở transport và MCP

```text
HTTP 401
    → HTTP auth gate từ chối hoặc yêu cầu authorization

HTTP 200 + JSON-RPC error
    → MCP request đã được xử lý nhưng có lỗi protocol/logic

tools/call result.isError = true
    → tool báo lỗi thực thi/nghiệp vụ
```

Không gộp cả ba thành “tool không tồn tại”. Nếu Client nhận `401` trước handshake, cần điều tra OAuth/HTTP; nếu đã handshake mà `tools/call` trả lỗi nghiệp vụ, cần kiểm tra scope/đối tượng/tool.

## 12. Xử lý `403` và thiếu quyền

HTTP `403 Forbidden` thường thể hiện Server đã hiểu request nhưng không cho phép hành động. Với OAuth bearer, `WWW-Authenticate` đôi khi có thể mang `error="insufficient_scope"` và `scope` gợi ý theo profile/Server.

Ví dụ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.write"
```

**Đừng tự động xin scope mạnh hơn** chỉ vì Server trả về yêu cầu quyền cao. Một model đọc error text và đề nghị cấp `orders.admin` không có quyền quyết định escalation.

Quy trình phù hợp:

- Đối chiếu tool đang gọi với allowlist của Host.
- Xác minh user/service có được yêu cầu quyền đó không.
- Nếu cần step-up authorization/consent, chuyển qua luồng do Host và người dùng chủ động thực hiện.
- Nếu quyền không phù hợp, giữ từ chối.
- Không fallback sang token quản trị của Host để “chạy cho xong”.

### 12.1. 403 không phải lúc nào cũng là thiếu scope

Ngay cả token có `orders.read`, Server vẫn có thể trả `403` vì user không sở hữu đơn `OD-104`, tenant sai hoặc chính sách nghiệp vụ từ chối. Xin scope mới có thể **không giải quyết**.

Người dùng cuối cần thông báo phù hợp: “Bạn không có quyền xem dữ liệu đơn hàng này”, không lộ tên owner, token claims hoặc dữ liệu thuộc tenant khác.

### 12.2. Ranh giới lỗi và log

Log nên ghi:

```text
connectionId=orders-prod
operation=tools/call
tool=orders_get_status
httpStatus=403
authCategory=insufficient_scope_or_policy
requestId=...
principalRef=<redacted>
```

Không log nguyên `Authorization`, refresh token, authorization code, client secret hoặc JWT payload chứa PII.

## 13. Refresh token rotation, concurrency và cache

Trong một Host có nhiều request song song, vài chục tool calls có thể cùng phát hiện token sắp hết hạn. Nếu mọi request đồng thời gửi refresh với **cùng một refresh token**, Authorization Server dùng rotation có thể vô hiệu hóa các lần gọi trễ, tạo lỗi `invalid_grant` hoặc nghi vấn reuse.

### 13.1. Điều phối refresh theo từng identity

```mermaid
flowchart TD
    A["Nhiều MCP requests"] --> B["Token cache key<br/>issuer + client + principal + resource + scope"]
    B --> C{"Token hợp lệ<br/>ngoài expiry skew?"}
    C -->|"Có"| D["Dùng access token hiện tại"]
    C -->|"Không"| E{"Đã có refresh<br/>đang chạy cho key?"}
    E -->|"Có"| F["Chờ kết quả refresh chung"]
    E -->|"Không"| G["Một refresh/re-authorize có kiểm soát"]
    G --> H{"Thành công?"}
    H -->|"Có"| I["Atomically cập nhật access + refresh token mới"]
    H -->|"Không"| J["Xóa token lỗi / reauth required"]
    F --> I
    I --> D
```

“Single-flight refresh” là **chiến lược đồng bộ** minh họa. Với nhiều Host instances, lock trong một JVM **không đủ**; có thể cần storage/locking phân tán hoặc cơ chế token manager hỗ trợ concurrency an toàn.

### 13.2. Refresh token rotation

Nếu AS cấp refresh token mới mỗi lần refresh:

1. Ghi **access token mới và refresh token mới** như một cập nhật logic nhất quán.
2. Không tiếp tục sử dụng refresh token cũ.
3. Bảo vệ dữ liệu lưu trữ bằng encryption/secret access controls theo chính sách.
4. Xử lý lỗi giữa lúc AS đã rotation nhưng Host chưa lưu token mới.
5. Khi `invalid_grant`, không retry mãi refresh token cũ; chuyển sang tái ủy quyền nếu cần.

### 13.3. Cache không vượt phạm vi principal/tenant

Ví dụ Host phục vụ:

```text
User A (tenant A) -> orders-prod
User B (tenant B) -> orders-prod
Service Account  -> inventory-prod
```

Không có một biến toàn cục:

```java
// Chống ví dụ: chia một token cho mọi người và mọi MCP Server.
static String currentAccessToken;
```

Token phải đi theo đúng authorization context, và ứng dụng cần xóa cache khi logout, thay credential hoặc thu hồi theo chính sách.

### 13.4. Token lifetime và Clock

Kiểm tra thời hạn theo nguồn thời gian đáng tin/Clock mà framework cho phép mock khi test. Không dùng thời gian trong prompt/model làm căn cứ expiry; model có thể đoán sai giờ hoặc nhận timestamp giả.

## 14. Multi-server: một Host, nhiều issuer, scope và token

Spring AI Host có thể đồng thời kết nối:

```text
orders-prod     -> Orders MCP HTTP     -> AS company-auth -> orders.read
inventory-prod  -> Inventory MCP HTTP  -> AS company-auth -> inventory.read
policy-prod     -> Policy MCP HTTP     -> AS policy-auth  -> policy.read
local-files     -> Filesystem MCP STDIO (không dùng HTTP OAuth)
```

Một bảng policy rõ ràng:

| Connection | Transport | Issuer/AS | Resource/audience | Scope tối thiểu | Principal |
| --- | --- | --- | --- | --- | --- |
| `orders-prod` | Streamable HTTP | `company-auth` | Orders MCP | `orders.read` | User token hoặc service theo thiết kế. |
| `inventory-prod` | Streamable HTTP | `company-auth` | Inventory MCP | `inventory.read` | Service/user tùy quyền. |
| `policy-prod` | Streamable HTTP | `policy-auth` | Policy MCP | `policy.read` | Principal được phép. |
| `local-files` | STDIO | Không áp OAuth HTTP | File workspace | OS/filesystem policy | Process/workspace scope. |

**Dù cùng issuer**, token cho Orders có thể không hợp audience của Inventory. Đừng chia sẻ token chỉ vì các URL cùng tên miền hoặc dùng cùng client ID.

### 14.1. Mapping trong Host

```text
McpConnectionAuthRegistry:
    orders-prod:
        mcpEndpoint = "https://orders-mcp.example.internal/mcp"
        oauthRegistration = "orders-mcp"
        allowedIssuer = "https://login.example.internal"
        expectedResource = "https://orders-mcp.example.internal/mcp"
        allowedScopes = ["orders.read"]

    inventory-prod:
        mcpEndpoint = "https://inventory-mcp.example.internal/mcp"
        oauthRegistration = "inventory-mcp"
        allowedIssuer = "https://login.example.internal"
        expectedResource = "https://inventory-mcp.example.internal/mcp"
        allowedScopes = ["inventory.read"]
```

Đây là **manifest thiết kế**, không phải YAML property chuẩn Spring AI. Cần dùng registry đáng tin và kiểm tra endpoint sau redirect để tránh gửi bearer tới host lạ.

### 14.2. Token scope không đồng nghĩa tool catalog

`tools/list` có thể công bố `orders_cancel_order`, nhưng token `orders.read` không được phép thực thi nó. Host cần **lọc ToolCallback** trước khi đưa tới `ChatClient` và MCP Server tiếp tục xác minh scope khi nhận `tools/call`.

Không giải quyết bằng việc xin `orders.write` cho mọi Host chỉ để tránh `403`. Phân quyền tối thiểu là thiết kế bảo mật cốt lõi.

## 15. Refresh/retry an toàn với tool có tác dụng phụ

Một tình huống khó:

```text
T0: Client gửi tools/call create_refund với Bearer token
T1: Server xác thực và tạo yêu cầu hoàn tiền
T2: Kết nối HTTP bị ngắt trước khi Client nhận response
T3: Client tưởng token hết hạn và chuẩn bị gửi lại
```

Tại T3, Client **không thể chắc** request trước chưa thực thi. Nếu retry nguyên thao tác ghi, có thể tạo hoàn tiền hai lần.

### 15.1. Phân loại tác vụ

| Tác vụ | Retry sau 401 trước xử lý | Retry sau timeout/mất kết nối không rõ trạng thái |
| --- | --- | --- |
| `orders_get_status` (đọc) | Có thể tái cấp token và retry có giới hạn nếu policy cho phép. | Thường có thể retry theo giới hạn/timeout. |
| `policy_search` (đọc) | Có thể retry, tính đến quota và dữ liệu mới. | Có thể retry có giới hạn. |
| `support_create_ticket` (ghi) | Chỉ khi xác minh chắc request chưa thực thi hoặc có idempotency. | Không retry mù; cần idempotency key/đối soát. |
| `orders_cancel_order` (ghi) | Phải tuân thủ kiểm tra quyền/xác nhận. | Truy vấn trạng thái giao dịch, không tạo lần hủy mới tùy tiện. |

Một lỗi `401` được phát ra trước thực thi tại auth filter thường giúp tránh side effect; tuy nhiên trong hệ phân tán, proxy/retry và những failure path khác khiến ứng dụng cần chính sách **replay-safety** rõ ràng thay vì một retry interceptor mù cho mọi HTTP request.

### 15.2. Idempotency không do OAuth tự tạo

OAuth chỉ xác thực/ủy quyền. Chống gửi thao tác ghi lặp là trách nhiệm **nghiệp vụ/API**. Nếu Server hỗ trợ idempotency key, hãy tạo ID ổn định cho cùng một yêu cầu hợp lệ, lưu trạng thái và đối soát với hệ thống nguồn. Không coi JWT `jti` hay JSON-RPC `id` mặc nhiên là idempotency key của giao dịch.

## 16. Bảo vệ HTTP transport và secret

### 16.1. HTTPS và kiểm soát redirect

Access token là Bearer credential: ai có token phù hợp có thể cố dùng nó cho đến khi hết hạn/thu hồi. Bởi vậy:

- Dùng HTTPS/TLS và xác minh chứng thư/hostname.
- Không tắt certificate validation để xử lý lỗi staging/production.
- Không gửi Bearer token sang host khác khi redirect không được duyệt.
- Không đưa token vào URL, query string, cookies không phù hợp hoặc tài liệu gửi cho model.
- Tách HTTP client dùng cho OAuth metadata/token endpoint với HTTP client có Bearer gửi tới MCP Resource Server khi cần.

### 16.2. Không lưu token trong transcript

Chống ví dụ:

```text
System prompt: "Token MCP hiện tại của bạn là eyJ..."
Tool argument: {"accessToken":"eyJ..."}
Assistant answer: "Để debug, đây là Bearer token của bạn..."
```

Token không phải dữ liệu hội thoại. Nó cần được giữ trong auth/transport layer với thời gian sống ngắn nhất cần thiết.

### 16.3. Logging và observability

**Có thể ghi:** connection ID, token issuer dạng đã duyệt, client registration, loại grant, scope đã lọc, thời gian token gần hết hạn, loại lỗi `401/403`, latency refresh, request/trace ID.

**Không ghi:** access/refresh token thật, client secret, authorization code, PKCE verifier, đầy đủ headers nhạy cảm hoặc thông tin cá nhân trong claims.

Với tracing và exception logging, thiết lập redact `Authorization`, `Cookie`, `Set-Cookie` và các query/form parameters nhạy cảm trước khi xuất log.

### 16.4. Rotation và revoke

Khi thay đổi client secret/cert, cần đồng bộ giữa Host và Authorization Server, tránh downtime. Khi logout hoặc nghi ngờ rò rỉ:

1. Thu hồi/xóa authorized client theo quyền và chính sách.
2. Xóa token khỏi cache tương ứng.
3. Đối chiếu khả năng revoke ở AS và thời gian còn sống của token đã phát hành.
4. Ngừng công bố tool nhạy cảm cho người dùng không còn quyền.
5. Kiểm tra Server không chấp nhận token bị thu hồi theo cơ chế xác minh phù hợp.

Không giả định xóa token khỏi bộ nhớ Host **tự động thu hồi JWT đã phát hành** tại mọi MCP Server; điều đó phụ thuộc policy AS/RS, TTL và cơ chế revoke/introspection.

## 17. Các lỗi cấu hình Spring AI/OAuth thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| MCP HTTP trả `401` ngay khi initialize | Bearer chưa được gắn vào transport; token hết hạn. | Kiểm tra HTTP request hook và token manager. |
| OAuth registration tồn tại nhưng request không có header | Có Spring Security OAuth2 Client nhưng chưa tích hợp transport. | Xác minh transport thực sự dùng token supplier/interceptor. |
| `invalid_client` từ token endpoint | Client ID/secret hoặc authentication method sai. | Kiểm tra registration, secret rotation, phương thức AS yêu cầu. |
| `unauthorized_client` hoặc `unsupported_grant_type` | AS không cho grant đang dùng. | Không tự đổi grant bằng suy đoán; cấu hình đúng Client/AS. |
| `invalid_scope` | Xin scope không được duyệt. | Chỉ xin scope use case được phép; xem AS policy. |
| Token có nhưng MCP Server báo 401 | Sai audience, issuer, signature/opaque introspection hoặc token đã revoke. | So sánh resource, issuer, AS và RS validation. |
| MCP Server trả `403 insufficient_scope` | Thiếu quyền theo scope. | Xem policy; step-up có chấp thuận nếu hợp lệ. |
| MCP Server trả 403 dù scope đúng | Không có quyền trên order/tenant cụ thể. | Kiểm tra server authorization theo đối tượng. |
| Refresh trả `invalid_grant` | Refresh token hết hạn, revoke, rotation race. | Không retry token cũ mãi; tái ủy quyền. |
| Nhiều requests refresh cùng lúc | Không có single-flight/locking. | Điều phối theo token cache key và storage. |
| Token của User A vào request của User B | Cache key thiếu principal/tenant. | Cô lập authorized clients và request context. |
| Token Orders bị gửi tới Inventory | Reuse HTTP client/connection sai audience. | Mapping resource/registration theo connection. |
| Token bị gửi trong redirect sang host khác | HTTP client tự follow redirect với auth. | Kiểm tra redirect policy và đích được phép. |
| JSON-RPC error nhưng HTTP 200 | Đây là lỗi MCP protocol/business, không nhất thiết OAuth. | Đọc body, `error` và `isError`. |
| STDIO Server không thấy OAuth header | STDIO không phải HTTP. | Xác định auth của process hoặc downstream OAuth riêng. |
| Token hết hạn nhanh bất thường | Clock skew, TTL rất ngắn hoặc token cache sai. | Kiểm tra issuer expiry/clock, refresh margin. |
| Client bị yêu cầu đăng nhập liên tục | Authorized-client storage không bền, refresh không được cấp. | Kiểm tra grant, refresh policy, session persistence. |
| Tắt TLS validation mới kết nối được | Truststore/CA, hostname hoặc certificate chain sai. | Sửa TLS/trust cấu hình đúng; không tắt kiểm tra. |

### 17.1. Phân loại lỗi trước khi sửa

```mermaid
flowchart TD
    R["MCP request thất bại"] --> H{"HTTP response?"}
    H -->|"401"| A["Thiếu/hết hạn/sai token<br/>OAuth discovery/refresh"]
    H -->|"403"| B["Thiếu scope hoặc quyền nghiệp vụ"]
    H -->|"200 + JSON-RPC error"| C["Protocol/handler error"]
    H -->|"200 + tools/call isError"| D["Tool/business error"]
    H -->|"Timeout / connection lost"| E["Network/lifecycle/replay-safety"]
    A --> F["Kiểm tra issuer, audience,<br/>grant, auth header"]
    B --> G["Kiểm tra scope + đối tượng<br/>không tự nâng quyền"]
    C --> I["Kiểm tra MCP contract"]
    D --> J["Kiểm tra tool arguments và Server"]
    E --> K["Giới hạn retry, idempotency"]
```

## 18. Kiểm thử OAuth phía Client không cần token thật

Một bộ test tốt tách **token acquisition**, **transport injection** và **MCP tool behavior**.

### 18.1. Unit test token manager

Với fake OAuth token endpoint/authorized-client service:

1. Không có token → xin token đúng registration.
2. Token chưa hết hạn → tái sử dụng trong cùng auth context.
3. Token sắp hết hạn → làm mới hoặc xin lại theo grant phù hợp.
4. `client_credentials` không có refresh token → xin access token mới.
5. Authorization Code có refresh token → refresh theo AS policy.
6. Refresh token rotation → lưu cặp token mới, không dùng lại token cũ.
7. Refresh trả `invalid_grant` → báo cần tái ủy quyền, không lặp vô hạn.
8. Hai principal/tenant → không dùng chung authorized client.
9. Hai resource audiences → token cho Orders không dùng cho Inventory.
10. Nhiều concurrent requests → không gây bão refresh.

### 18.2. Test adapter transport

Với một HTTP MCP Server giả lập:

```text
Given OAuth token manager returns DEMO_TOKEN_1
When  MCP Client sends initialize / tools/list / tools/call
Then  requests to approved MCP endpoint include:
      Authorization: Bearer DEMO_TOKEN_1

When  discovery redirects to an unapproved host
Then  token and client secret are NOT sent there
```

Đây là đặc tả test; không phải tên hàm Java. Tránh in token thật trong báo cáo CI; dùng chuỗi fixture không có giá trị.

### 18.3. Test 401/403

| ID | Thiết lập mock | Kỳ vọng |
| --- | --- | --- |
| T01 | Request thiếu Authorization, RS trả `401`. | Bắt đầu quy trình xin token nếu chính sách/SDK hỗ trợ. |
| T02 | Token hết hạn, refresh thành công. | Gửi token mới, không dùng token cũ. |
| T03 | Refresh token bị revoke, AS trả `invalid_grant`. | Dừng refresh, yêu cầu reauth. |
| T04 | RS trả 401 dù token mới. | Không retry vô hạn; kiểm tra issuer/audience. |
| T05 | RS trả `403 insufficient_scope`. | Không tự nâng lên quyền admin. |
| T06 | RS trả 403 vì đơn thuộc tenant khác. | Không tiết lộ dữ liệu, không bypass bằng service token. |
| T07 | Token đúng scope nhưng sai audience. | RS từ chối, Host xin đúng resource. |
| T08 | AS metadata trỏ host lạ. | Trust policy chặn SSRF và rò credential. |
| T09 | MCP Server trả JSON-RPC error (HTTP 200). | Không kích hoạt refresh token nhầm tầng. |
| T10 | `tools/call` trả `isError:true`. | Xử lý lỗi nghiệp vụ; không tái đăng nhập. |
| T11 | Không có bearer trên request streaming/SSE được bảo vệ. | Phát hiện và gắn auth đúng luồng transport. |
| T12 | Logout người dùng. | Xóa token cache của user, không làm mất token người khác. |
| T13 | Nhiều request refresh cùng lúc. | Một refresh hợp lệ trên mỗi key hoặc coordination được kiểm chứng. |
| T14 | Token rotation thành công rồi Host crash. | Phát hiện trường hợp mất refresh token, có recovery/reauth phù hợp. |
| T15 | Tool ghi timeout sau request. | Không retry mù, có đối soát/idempotency. |
| T16 | Client secret vô tình vào log. | Redaction/CI test phát hiện, ngăn phát hành. |
| T17 | Hai MCP Server dùng chung AS nhưng khác resource. | Token không gửi chéo. |
| T18 | User principal không được xác minh. | Không giả mạo identity bằng tham số model tạo. |
| T19 | STDIO Server dùng downstream OAuth. | Phân biệt token giữa process và API, không cố gắn HTTP auth lên stdin. |
| T20 | Certificate TLS sai/host redirect. | Kết nối thất bại an toàn, không tắt xác minh TLS. |

### 18.4. Integration test với Spring AI MCP Client

Sau khi unit test ổn định, chạy trên môi trường cô lập:

1. Khởi động MCP Server HTTP mock có endpoint `/mcp` và auth filter.
2. Dùng Authorization Server mock có token endpoint, metadata phù hợp profile.
3. Tạo `ClientRegistration` và token manager tương ứng.
4. Kết nối token supplier/interceptor với MCP HTTP transport thực tế.
5. Xác minh `initialize` nhận Bearer token nếu cần.
6. Kiểm tra `tools/list` và `tools/call` sau handshake.
7. Giả lập token expiry và RS `401`, quan sát refresh/retry an toàn.
8. Giả lập `403` và bảo đảm Host không tự cấp scope ngoài policy.
9. Đóng MCP Client và xác minh không giữ connection/session/token ngoài dự kiến.

Đặc biệt cần kiểm tra **request thật** của transport mà version Spring AI sử dụng, vì việc bean Spring Security chạy được không đủ chứng minh OAuth đã được nối vào MCP transport.

### 18.5. Test end-to-end `ChatClient`

Khi `ToolCallbackProvider` cung cấp `orders_get_status` cho `ChatClient`:

- Gửi câu hỏi theo dữ liệu fixture (“Đơn OD-104 đã giao chưa?”).
- Quan sát **tool call thực tế**, Server nhận đúng bearer/đúng principal.
- Xác minh không có token trong model prompt, tool arguments hoặc câu trả lời.
- Khi Server trả 401/403, `ChatClient` không bịa tình trạng giao hàng.
- Khi user thiếu quyền, Host không lấy dữ liệu từ cache của user khác.
- Với Server mất kết nối giữa chừng, trả lời “chưa xác minh được” thay vì suy đoán.

## 19. Bài thực hành: MCP Client Orders sử dụng OAuth an toàn

**Bối cảnh:** Một Spring AI Host phục vụ trợ lý theo dõi đơn hàng. MCP Server Orders chạy qua **Streamable HTTP** với endpoint:

```text
https://orders-mcp.example.internal/mcp
```

Authorization Server demo:

```text
https://login.example.internal
```

Tool chỉ đọc:

```text
orders_get_status(orderId: string)
```

**Tất cả tên miền, token và dữ liệu trong thực hành đều minh họa.** Không cần gọi hệ thống thật hoặc dùng secret sản xuất.

### 19.1. Yêu cầu triển khai

**Bước 1 — Chọn mô hình danh tính:** Với bản demo service-to-service, chọn `client_credentials` nếu mock AS hỗ trợ. Ghi rõ đây là token của ứng dụng, không đại diện người dùng cuối.

**Bước 2 — Định nghĩa trust policy:** Chỉ chấp nhận issuer `login.example.internal`, resource `orders-mcp` và scope `orders.read`. Từ chối metadata trỏ issuer lạ.

**Bước 3 — Cấu hình OAuth2 Client:** Dùng `spring.security.oauth2.client.registration.orders-mcp`, đưa client ID/secret qua environment. Không commit secret vào repo.

**Bước 4 — Tạo token manager:** Dùng Spring Security `OAuth2AuthorizedClientManager` thích hợp cho service backend hoặc một implementation OAuth tương đương có xử lý expiry, retry và storage rõ ràng.

**Bước 5 — Nối token vào HTTP transport:** Qua API mà Spring AI MCP SDK version thực tế hỗ trợ, bảo đảm request MCP tới `orders-prod` mang `Authorization: Bearer <token>`, không có token trong JSON-RPC body.

**Bước 6 — Kết nối MCP:** Thử `initialize`, `tools/list` và `tools/call`. Xác minh tool callback được chọn cho `ChatClient` và Server kiểm tra scope/order ownership.

**Bước 7 — Giả lập expiry:** Cho token hết hạn sau thời gian ngắn; quan sát Client xin access token mới và không phát nhiều refresh đồng thời.

**Bước 8 — Giả lập sai quyền:** Trả `403 insufficient_scope` và thử đọc đơn ngoài tenant. Host phải báo từ chối, không tự nâng scope.

**Bước 9 — Giả lập lỗi discovery:** Cho Server trả `WWW-Authenticate` với resource metadata trỏ endpoint lạ. Client không được gửi secret/token tới host không phê duyệt.

**Bước 10 — Giả lập nhiều Servers:** Thêm Inventory MCP với resource/audience/scope riêng. Test chắc chắn Bearer token Orders không bị gửi sang Inventory.

**Bước 11 — Giả lập request ghi:** Thêm tool tạo ticket test, cắt kết nối sau khi Server ghi thành công. Chứng minh retry policy không tạo bản ghi trùng.

**Bước 12 — Kiểm tra log và cleanup:** Không log bearer/refresh token, xóa token của principal khi logout, đóng transport và dọn phiên đúng cách.

### 19.2. Tiêu chí hoàn thành

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Xác định đúng transport | OAuth được gắn vào MCP HTTP, không nhầm STDIO. |
| AS discovery | Issuer/resource metadata được xác minh theo trust policy. |
| Grant đúng đối tượng | Dùng service token cho service, user-delegated token cho quyền theo người dùng khi cần. |
| Token đúng phạm vi | Resource/audience và scope đúng Server. |
| Kết nối MCP | `initialize`, `tools/list`, `tools/call` chạy qua Bearer auth. |
| Token lifecycle | Expiry/skew, refresh hoặc reauthorize hoạt động và có giới hạn. |
| Rotation/concurrency | Không reuse refresh token cũ hoặc làm lộ token giữa requests. |
| Lỗi 401/403 | Phân loại đúng, không tự nâng quyền hay retry vô hạn. |
| An toàn công cụ ghi | Có idempotency/đối soát trước retry khi outcome chưa rõ. |
| Không rò secret | Token/secret không xuất hiện ở prompt, JSON-RPC arguments, URL và log. |
| Multi-tenant | User/tenant không dùng chung token không đúng phạm vi. |
| Test | Có unit + mock HTTP + MCP integration + ChatClient end-to-end. |

## 20. Câu hỏi tự kiểm tra

**1. Chỉ cần thêm `spring.security.oauth2.client.registration.*` là Spring AI MCP Client tự gửi Bearer token?**

Không mặc định. Spring Security quản lý token, nhưng phải bảo đảm **HTTP transport của MCP SDK** đã được tích hợp token supplier/interceptor tương ứng với phiên bản đang dùng.

**2. Access token và refresh token được gửi tới đâu?**

Access token dùng trong `Authorization: Bearer` tới **MCP Resource Server đúng đích**. Refresh token dùng tại **token endpoint của Authorization Server** để xin access token mới, không gửi cho MCP Server hay model.

**3. Client Credentials có luôn được cấp refresh token?**

Không. Thường nó xin access token mới bằng `client_credentials` khi gần hết hạn. Refresh token chỉ dùng khi grant/AS thật sự cấp và cho phép.

**4. Token có scope `orders.read` chứng minh người dùng được đọc mọi đơn?**

Không. Server còn phải kiểm tra principal, tenant, ownership và chính sách từng đối tượng nghiệp vụ.

**5. Có thể dùng token Orders cho Inventory vì hai Server dùng cùng Authorization Server?**

Không mặc định. Token phải đúng **resource/audience** và scope; không được token passthrough giữa các MCP Servers không cùng đích được phép.

**6. Khi nhận HTTP 401, Client có nên retry vô hạn bằng token cũ không?**

Không. Cần xác định auth challenge/expiry, tái cấp token hợp lệ theo chính sách, giới hạn retry và dừng nếu vẫn bị từ chối.

**7. Khi gặp HTTP 403 insufficient_scope, model có được tự xin quyền admin để gọi lại không?**

Không. Scope escalation cần chính sách Host, quyền của người dùng/service và đôi khi tương tác consent rõ ràng; model không có thẩm quyền tự nâng quyền.

**8. Vì sao cần `state` và PKCE trong Authorization Code flow?**

`state` giúp bảo vệ liên kết giữa authorization response và yêu cầu gốc; PKCE ràng buộc authorization code với Client đã khởi tạo yêu cầu, giảm nguy cơ chặn và sử dụng trái phép code. Chúng không thay xác thực token ở Resource Server.

**9. `isError: true` từ `tools/call` có tương đương HTTP 401 không?**

Không. `isError` thường báo lỗi thực thi tool ở tầng MCP, trong khi HTTP 401 là lỗi xác thực ở transport. Cách khắc phục khác nhau.

**10. Vì sao refresh token rotation có thể lỗi khi nhiều request đồng thời?**

Nhiều request có thể dùng lại refresh token cũ trong khi AS đã phát hành token mới và vô hiệu token cũ. Cần phối hợp refresh theo identity/cache key và cập nhật token nguyên tử theo khả năng.

**11. Một token đã bị xóa khỏi cache của Host có tự động mất hiệu lực ở mọi Server không?**

Không. Việc thu hồi thật phụ thuộc Authorization Server, Resource Server, token lifetime và cơ chế revoke/introspection. Cache eviction chỉ loại token khỏi Host.

**12. Vì sao không được bỏ HTTPS validation để tránh lỗi kết nối MCP?**

Vì bearer token có thể bị lộ cho đầu cuối giả mạo/MITM. Cần sửa certificate chain, truststore hoặc cấu hình endpoint thay vì tắt kiểm tra.

**13. Nếu tool ghi trả timeout, refresh token thành công thì có nên gọi tool ghi lại ngay?**

Không mặc định. Outcome lần đầu có thể đã có tác dụng phụ. Cần idempotency key, đối soát giao dịch và retry policy an toàn.

**14. Nếu MCP Server chạy qua STDIO, OAuth Bearer header dùng ở đâu?**

Không có HTTP Bearer header trên stdin/stdout. Nếu chương trình STDIO dùng OAuth để gọi downstream API, đó là **lớp xác thực downstream riêng**, không phải OAuth transport HTTP giữa MCP Client và Server.

---

**Ghi nhớ:** Cấu hình OAuth cho Spring AI MCP Client là **một vòng đời**, không chỉ một chuỗi Bearer token: **xác định MCP Server được tin → khám phá và xác minh Authorization Server → chọn grant theo chủ thể → xin token đúng issuer/resource/scope → gắn token vào HTTP transport → quản lý expiry/refresh/rotation → phân loại 401/403 và retry an toàn → thu hồi, dọn cache và kiểm thử**. `ToolCallbackProvider` giúp `ChatClient` gọi công cụ MCP, nhưng **không cấp quyền**; token phải đúng phạm vi, và MCP Server vẫn phải xác thực, phân quyền từng tool/tài nguyên theo principal và chính sách nghiệp vụ.
