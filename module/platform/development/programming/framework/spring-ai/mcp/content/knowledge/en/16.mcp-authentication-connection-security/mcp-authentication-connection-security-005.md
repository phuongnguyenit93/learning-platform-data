# Khám phá thông tin ủy quyền theo phiên bản đặc tả hỗ trợ

> **Chương:** Xác thực và bảo vệ kết nối MCP  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Hiểu và thực hành cách **MCP Client khám phá thông tin ủy quyền** của một MCP Server dùng HTTP theo **đúng phiên bản đặc tả được hỗ trợ**. Từ phản hồi `401 WWW-Authenticate`, client tìm **Protected Resource Metadata (RFC 9728)**, xác định **Authorization Server**, đọc **Authorization Server Metadata (RFC 8414)** hoặc **OpenID Connect Discovery**, chọn cách đăng ký OAuth client và xin access token có đúng audience/scope. Bài cũng phân biệt các thay đổi giữa các revision MCP, giới hạn hỗ trợ của Spring AI/MCP Java SDK và yêu cầu bảo mật khi triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **MCP protocol discovery** (capabilities, tools/resources/prompts) với **OAuth authorization discovery** (nơi lấy token, scope, issuer).
2. So sánh yêu cầu discovery giữa MCP `2025-03-26`, `2025-06-18`, `2025-11-25` và `2026-07-28`, không trộn các quy tắc từ những bản khác nhau.
3. Diễn giải `401 Unauthorized`, `WWW-Authenticate: Bearer`, `resource_metadata` và `scope`; biết khi nào thử well-known URI fallback.
4. Đọc tài liệu RFC 9728 để nhận `resource`, `authorization_servers` và metadata giới hạn quyền.
5. Khám phá authorization server qua RFC 8414 hoặc OpenID Connect Discovery, đặc biệt khi `issuer` có path, đồng thời **xác minh issuer đúng tuyệt đối**.
6. Chọn cách lấy `client_id`: pre-registration, **Client ID Metadata Documents (CIMD)**, hoặc **Dynamic Client Registration (DCR)** theo revision và khả năng server.
7. Hiểu `authorization_code + PKCE`, `state`, `iss` (RFC 9207), `resource` (RFC 8707), scope step-up và audience validation.
8. Gắn lớp bảo vệ HTTP phù hợp cho Spring AI MCP Server và OAuth HTTP transport cho Spring AI MCP Client, không nhầm starter có sẵn authentication.
9. Thiết kế chính sách an toàn cho nhiều connections, nhiều authorization servers, metadata không tin cậy, credential caching và lỗi 401/403.
10. Kiểm thử discovery với MCP Client giả lập, token giả và fixture metadata, bao gồm các lỗi issuer/scope/audience/path/transport.

## 1. Tình huống: MCP Client biết endpoint nhưng chưa biết lấy token ở đâu

Một ứng dụng Spring AI có `ChatClient` được cấu hình kết nối tới:

```text
https://mcp.orders.example.com/mcp
```

MCP Server này công bố `get_order_status`, `get_invoice` và một số resources, nhưng không cho phép truy cập khi chưa xác thực. Client chỉ có URL MCP, **chưa biết**:

- Server này dựa vào authorization server nào?
- URL `authorization_endpoint` và `token_endpoint` ở đâu?
- Token phải có **audience/resource** nào?
- Scope tối thiểu là gì? `orders:read` hay `invoices:read`?
- Client ID được đăng ký kiểu nào?
- Server hỗ trợ MCP revision nào, và client SDK có thực hiện discovery tương ứng không?

**Không nên** hard-code “cứ gửi token của ứng dụng cho mọi MCP Server” hoặc lấy token từ một IdP quen thuộc rồi hy vọng server nhận. OAuth discovery giải quyết đường đi từ **protected MCP resource → authorization server → client registration → token phù hợp → yêu cầu MCP được bảo vệ**.

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant R as Protected MCP Server
    participant A as OAuth Authorization Server
    participant U as Người dùng
    H->>C: Kết nối MCP endpoint
    C->>R: MCP HTTP request (chưa có token)
    R-->>C: 401 + WWW-Authenticate
    C->>R: GET Protected Resource Metadata
    R-->>C: resource + authorization_servers
    C->>A: GET OAuth/OIDC metadata
    A-->>C: issuer + auth/token endpoints + supported features
    C->>U: Authorization Code + PKCE nếu cần user
    U->>A: Login / consent
    A-->>C: code (+ iss theo khả năng AS)
    C->>C: Validate state, PKCE binding, issuer
    C->>A: Token request + resource
    A-->>C: Access token
    C->>R: Authorization: Bearer access_token
    R->>R: Validate issuer, audience, expiry, scopes, actor
    R-->>C: MCP result / HTTP auth error
    C-->>H: Tool/resource/prompt result nếu được phép
```

Sơ đồ minh họa **authorization code flow** cho một HTTP MCP server có bảo vệ. Nếu hệ thống dùng service-to-service `client_credentials`, không có bước người dùng consent, nhưng vẫn phải bảo đảm token phù hợp đúng resource và identity.

## 2. Ba kiểu “discovery” có mục đích khác nhau

| Hoạt động | Để tìm gì? | Cơ chế | Có phải authorization discovery? |
|---|---|---|---|
| MCP server discovery | Version, capabilities, server info | Legacy `initialize`; modern `server/discover` | **Không** |
| MCP capability discovery | Danh mục công cụ, resource, prompt | `tools/list`, `resources/list`, `prompts/list` | **Không** |
| OAuth protected resource discovery | Resource này dùng AS nào, scope gì | RFC 9728, `WWW-Authenticate`, well-known | **Có** |
| OAuth authorization server discovery | Issuer, endpoint auth/token, cơ chế client registration, PKCE | RFC 8414 / OIDC Discovery | **Có** |
| Client ID registration/discovery | Client có quyền tham gia OAuth theo cơ chế nào | Pre-registration, CIMD, DCR | **Có liên quan**, nhưng khác metadata discovery |

Một MCP Server có thể hỗ trợ `tools/list` nhưng trả `401` trước khi client có token. Khi chưa hoàn tất OAuth, client **không thể dựa vào danh mục tools** để suy ra authorization server.

Ngược lại, một server có thể trả metadata OAuth hợp lệ nhưng không có tool phù hợp, hoặc token hợp lệ không có quyền đọc một resource cụ thể. Vì vậy phải kiểm tra **cả lớp xác thực HTTP và lớp phân quyền nghiệp vụ**.

## 3. Vai trò của các thực thể trong OAuth cho MCP

| Thực thể | Vai trò cụ thể |
|---|---|
| **MCP Client** | OAuth client: tìm metadata, có client ID, xin token, dùng token khi gọi protected MCP resource |
| **MCP Server bảo vệ** | OAuth resource server: công bố PRM, xác thực access token, kiểm tra audience/scope, cấp hoặc từ chối quyền gọi tools/resources/prompts |
| **Authorization Server (AS)** | Xác thực chủ thể, quản lý consent/registration, phát access token cho resource mục tiêu |
| **Resource owner** | Người/đơn vị sở hữu quyền trên dữ liệu cần truy cập |
| **Spring AI Host / ChatClient** | Ứng dụng điều phối model và MCP Client; quyết định dùng dữ liệu/công cụ nào, không được tự coi tool call là authorization |
| **Backend nghiệp vụ** | Quyết định actor có quyền xem **đơn hàng cụ thể**, ngoài việc token có scope tổng quát |

MCP Client có thể tương tác nhiều MCP Servers; mỗi server có thể quảng bá một hoặc nhiều AS. Cùng **domain name** hay **issuer** chưa đồng nghĩa tokens có thể gửi qua lại; kiểm tra `audience`/`resource` là bắt buộc.

### 3.1. Authorization là tùy chọn ở mức giao thức, không phải tùy chọn cho dữ liệu nhạy cảm

Đặc tả MCP quy định authorization là khả năng **tùy chọn**; một MCP Server chỉ dùng stdio trên máy cá nhân có cơ chế bảo vệ khác HTTP OAuth. Nhưng nếu công bố HTTP MCP Server có tools chứa dữ liệu khách hàng, ứng dụng **phải triển khai cơ chế kiểm soát thực tế** phù hợp chính sách bảo mật.

Spring AI MCP HTTP starters chủ yếu cấu hình transport, tools/resources/prompts; chúng **không tự bảo vệ endpoint HTTP**. Nếu không thêm lớp security, một server có thể bị gọi công khai ngay cả trên localhost bởi những tác nhân không mong đợi.

## 4. Bảng so sánh yêu cầu authorization discovery theo MCP revision

Đây là phần quan trọng nhất của bài. Một số lỗi tương thích xuất hiện vì client tuân một bản MCP còn server hoặc hướng dẫn triển khai tuân bản khác.

| Revision | Khám phá authorization server | Đăng ký client | Điểm cần chú ý |
|---|---|---|---|
| `2024-11-05` | Chưa có hợp đồng HTTP OAuth authorization discovery như các bản sau | Không giả định DCR/PRM từ spec này | Phụ thuộc transport/cơ chế riêng; không nâng mặc định thành OAuth chuẩn MCP mới |
| `2025-03-26` | RFC 8414 Authorization Server Metadata; nếu server không hỗ trợ, fallback `/authorize`, `/token`, `/register` tại auth base URL | DCR được khuyến nghị | Chưa bắt buộc RFC 9728 PRM như bản 2025-06 |
| `2025-06-18` | **MUST** dùng Protected Resource Metadata RFC 9728 để tìm AS; server cung cấp `authorization_servers`; `401` dùng `WWW-Authenticate` với resource metadata | DCR vẫn được khuyến nghị | AS cung cấp RFC 8414 metadata; có RFC 8707 resource indicators và audience binding |
| `2025-11-25` | PRM **MUST**, client hỗ trợ 401 challenge **hoặc** well-known path fallback; AS hỗ trợ RFC 8414 **hoặc** OIDC discovery | CIMD được khuyến nghị; pre-registration; DCR tùy chọn | Đã có scope selection/step-up chi tiết, client registry linh hoạt |
| `2026-07-28` | Giữ PRM và khám phá OAuth/OIDC; chú trọng issuer validation, credential binding và scope | Ưu tiên pre-registration/CIMD; DCR **deprecated** nhưng còn để tương thích | RFC 9207 `iss` validation, modern MCP stateless không thay nghĩa OAuth |

Đây là **yêu cầu từ các tài liệu đặc tả tại từng revision**, không phải khẳng định mọi implementation đã hỗ trợ đủ. Một dự án chỉ chạy `2025-03-26` có thể không có PRM; đừng cho rằng `GET /.well-known/oauth-protected-resource` luôn tồn tại.

### 4.1. Hai loại version phải quản lý riêng

1. **MCP protocol version:** `2025-03-26`, `2025-06-18`, `2025-11-25` hoặc `2026-07-28`.
2. **Spring AI/MCP Java SDK version:** bản thư viện đang thực thi transport/client/discovery.

Khóa một Spring AI BOM **không tự quyết định** protocol revision của mọi MCP Server trên Internet. Cần kiểm tra client/server đang dùng legacy handshake hay modern stateless, và **bộ OAuth discovery của client library** có thực thi phiên bản yêu cầu không.

### 4.2. Modern không đồng nghĩa một OAuth hoàn toàn khác

MCP `2026-07-28` có `server/discover`, mỗi MCP request mang metadata/version và HTTP headers định tuyến khác legacy. Tuy nhiên **OAuth resource discovery** vẫn dùng `401`, RFC 9728, RFC 8414/OIDC, OAuth authorization và access tokens. Đừng thay `WWW-Authenticate` bằng `server/discover`: chúng trả lời **hai câu hỏi khác nhau**.

## 5. Đọc HTTP 401 và `WWW-Authenticate: Bearer`

Khi client gọi một MCP endpoint HTTP chưa có token hợp lệ, server có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp", scope="orders:read"
Cache-Control: no-store
```

Giải thích:

- `401`: thiếu/không hợp lệ token ở **HTTP layer**.
- `WWW-Authenticate`: HTTP authentication challenge.
- `Bearer`: sơ đồ access token mà resource server chấp nhận.
- `resource_metadata`: URL của **Protected Resource Metadata document** (PRM) theo RFC 9728.
- `scope`: scope cần thiết/được gợi ý cho yêu cầu đang thực hiện; đây là hint mang ý nghĩa authorization, **không** phải tên tool.

**Không suy ra** mọi phản hồi `401` bắt buộc có đúng một header Bearer duy nhất. HTTP có thể chứa nhiều challenges và các tham số phải được parse theo cú pháp header chuẩn, bao gồm dấu ngoặc kép và dấu phẩy trong ngữ cảnh hợp lệ. Không dùng `split(",")` sơ sài để tìm `resource_metadata`.

### 5.1. Phản hồi lỗi không phải `CallToolResult.isError`

Nếu HTTP gateway từ chối trước khi JSON-RPC tới MCP Server, không có kết quả `CallToolResult` để kiểm tra `isError`. Phải phân biệt:

| Lớp | Ví dụ | Cách xử lý |
|---|---|---|
| HTTP authentication | `401`, Bearer challenge | Khởi chạy/khôi phục OAuth flow nếu phù hợp |
| HTTP authorization | `403`, `insufficient_scope` | Xem xét step-up/thiếu quyền |
| MCP protocol | JSON-RPC `error` | Kiểm tra method, params, version/capabilities |
| MCP tool | `CallToolResult.isError=true` | Business/tool error, không tự khởi động OAuth |
| Network/TLS | Connect timeout, certificate fail | Dừng, sửa kết nối, không bỏ TLS validation |

Không biến một tool error thành lệnh xin quyền rộng hơn khi server không phát challenge đáng tin.

### 5.2. Legacy và modern vẫn phải kiểm tra HTTP trước

Dù trên wire là legacy `initialize` hay modern `server/discover`, nếu endpoint được bảo vệ thì client có thể gặp `401` **trước** khi hoàn tất các lời gọi MCP. OAuth discovery có thể cần thực hiện trước hoặc trong lúc khởi tạo kết nối.

## 6. Khám phá Protected Resource Metadata theo RFC 9728

### 6.1. Ưu tiên URL từ challenge

Nếu `WWW-Authenticate` có `resource_metadata`, client của các revision mới phải dùng URL đó (sau khi kiểm tra an toàn), thay vì tự đoán đường dẫn khác.

Ví dụ URL:

```text
MCP endpoint:
  https://mcp.orders.example.com/mcp

WWW-Authenticate:
  resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp"

Protected Resource Metadata:
  GET https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp
```

Một tài liệu metadata minh họa:

```json
{
  "resource": "https://mcp.orders.example.com/mcp",
  "authorization_servers": [
    "https://login.example.com/tenant-a"
  ],
  "scopes_supported": [
    "orders:read",
    "invoices:read"
  ],
  "bearer_methods_supported": ["header"]
}
```

Đây là **PRM document**, không phải OAuth AS metadata. Nó có `authorization_servers` nhưng **không trực tiếp xác định tất cả** `authorization_endpoint`, `token_endpoint` và token format.

**`resource`** trong tài liệu nên là canonical identifier của MCP Server mà client dự định truy cập. Cần kiểm tra tính nhất quán giữa MCP endpoint, PRM `resource` và resource indicator được gửi khi xin token.

### 6.2. Fallback well-known khi không có URL trong header

Trong MCP `2025-11-25` và `2026-07-28`, client phải hỗ trợ hai cách: URL chỉ trong `401` và well-known discovery. Nếu challenge không cung cấp URL metadata, client thử well-known URI theo thứ tự spec:

| MCP endpoint | Bước ưu tiên | Metadata URL |
|---|---|---|
| `https://api.example.com/public/mcp` | Theo **path** endpoint | `https://api.example.com/.well-known/oauth-protected-resource/public/mcp` |
| Cùng endpoint | Sau đó fallback theo **root** | `https://api.example.com/.well-known/oauth-protected-resource` |

Đừng ghép `/public/mcp/.well-known/...` hay dùng `/.well-known/oauth-authorization-server` của AS để thay PRM. `oauth-protected-resource` và `oauth-authorization-server` là **hai tài liệu khác mục đích**.

Đối với MCP `2025-06-18`, spec yêu cầu header `WWW-Authenticate` trong phản hồi `401`; không bê quy tắc “server chỉ cần chọn một trong hai” từ bản 2025-11 vào triển khai 2025-06. Đối với `2025-03-26`, spec chưa yêu cầu PRM như các bản mới, nên có đường discovery riêng.

### 6.3. Nhiều authorization servers

`authorization_servers` có thể là mảng nhiều issuer:

```json
{
  "resource": "https://mcp.orders.example.com/mcp",
  "authorization_servers": [
    "https://login.example.com/tenant-a",
    "https://login.example.com/partners"
  ]
}
```

MCP Client lựa chọn AS theo policy và RFC 9728, **không được tự chọn ngẫu nhiên** hoặc gộp credentials của hai AS. Mỗi AS có issuer và client registration state riêng, có thể có scopes, trust policy, redirect URI, consent và audience khác nhau.

Nếu không xác định được AS nào phù hợp, phải yêu cầu cấu hình đáng tin hoặc từ chối, không thử gửi token hiện có tới tất cả AS trong mảng.

## 7. Khám phá Authorization Server Metadata: RFC 8414 và OIDC

Sau khi có URL issuer:

```text
https://login.example.com/tenant-a
```

MCP Client cần đọc **Authorization Server Metadata**, chứa các endpoint và tính năng mà OAuth Client có thể dùng.

Một tài liệu metadata ví dụ:

```json
{
  "issuer": "https://login.example.com/tenant-a",
  "authorization_endpoint": "https://login.example.com/tenant-a/oauth2/authorize",
  "token_endpoint": "https://login.example.com/tenant-a/oauth2/token",
  "jwks_uri": "https://login.example.com/tenant-a/oauth2/jwks",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token"],
  "code_challenge_methods_supported": ["S256"],
  "scopes_supported": ["orders:read", "invoices:read"],
  "client_id_metadata_document_supported": true,
  "authorization_response_iss_parameter_supported": true
}
```

Đây là **ví dụ**; các thuộc tính tùy chọn không phải AS nào cũng công bố. `jwks_uri` thường dùng cho resource server kiểm tra chữ ký JWT, nhưng **không có nghĩa** MCP Client phải tự giải mã mọi access token. Access token có thể opaque và được resource server kiểm tra bằng introspection hoặc cơ chế phù hợp.

### 7.1. Issuer không có path

Nếu issuer là:

```text
https://login.example.com
```

Với các revision mới có cả RFC 8414 và OIDC discovery:

1. `https://login.example.com/.well-known/oauth-authorization-server`
2. `https://login.example.com/.well-known/openid-configuration`

Dùng HTTP GET qua TLS theo policy, kiểm tra content type/size/redirects và sau đó **xác minh `issuer` trong metadata khớp chính xác** với issuer đã chọn.

### 7.2. Issuer **có path**

Với:

```text
https://login.example.com/tenant-a
```

Theo bản MCP `2025-11-25`/`2026-07-28`, thử theo thứ tự:

| Ưu tiên | Chuẩn | URL |
|---:|---|---|
| 1 | RFC 8414, path insertion | `https://login.example.com/.well-known/oauth-authorization-server/tenant-a` |
| 2 | OIDC Discovery, path insertion | `https://login.example.com/.well-known/openid-configuration/tenant-a` |
| 3 | OIDC Discovery, path appending | `https://login.example.com/tenant-a/.well-known/openid-configuration` |

Không chuyển ngay sang URL `/tenant-a/.well-known/oauth-authorization-server` như lựa chọn mặc định, vì với RFC 8414 có path, quy tắc là **chèn well-known giữa origin và path issuer**.

### 7.3. Xác minh `issuer` là yêu cầu bắt buộc

Nếu đã chọn `https://login.example.com/tenant-a` nhưng metadata trả:

```json
{
  "issuer": "https://login.example.com/tenant-b",
  "token_endpoint": "https://login.example.com/tenant-b/oauth2/token"
}
```

**Từ chối metadata**; không lấy token từ tenant-b. Khi lấy `issuer` từ tài liệu metadata, không tự hợp thức hóa khác biệt bằng lowercase host, xóa trailing slash hoặc chỉnh URL theo suy đoán nếu chuẩn yêu cầu so khớp chính xác.

Một metadata document có trường `authorization_endpoint`/`token_endpoint` **không đủ** để được tin nếu issuer không khớp hoặc URL/transport vượt trust policy.

## 8. Luồng khám phá chi tiết và các điểm validation

```mermaid
flowchart TD
    A["MCP HTTP URL được cho phép"] --> B{"Có bearer token hợp lệ?"}
    B -->|"Có"| C["Gửi MCP request"]
    B -->|"Không hoặc 401"| D["Parse WWW-Authenticate"]
    D --> E{"Có resource_metadata?"}
    E -->|"Có"| F["Validate URL + GET PRM"]
    E -->|"Không, revision hỗ trợ fallback"| G["Thử PRM well-known path rồi root"]
    E -->|"Legacy 2025-03-26"| H["RFC 8414 / legacy fallback riêng"]
    F --> I["Validate resource + authorization_servers"]
    G --> I
    I --> J["Chọn AS từ allowlist / user policy"]
    J --> K["OAuth 8414 / OIDC discovery"]
    K --> L{"Issuer và metadata hợp lệ?"}
    L -->|"Không"| X["FAIL CLOSED"]
    L -->|"Có"| M["Client registration + PKCE / grant"]
    M --> N["Xin token với resource + scope"]
    N --> O["Gửi Bearer token tới MCP Server"]
    O --> P{"200 / 401 / 403"}
    P -->|"Thành công"| Q["MCP request/result"]
    P -->|"401"| R["Refresh / re-auth có giới hạn"]
    P -->|"403 insufficient_scope"| S["Step-up có giới hạn hoặc từ chối"]
    R --> X
    S --> X
```

Sơ đồ `401`/`403` ở cuối chỉ nêu **các nhánh xử lý**, không có nghĩa mọi lỗi phải lập tức FAIL nếu có thể refresh/step-up: triển khai thực tế có một số lần thử có kiểm soát, xác minh toàn bộ trạng thái OAuth và giới hạn deadline. Không retry vô hạn hay bỏ qua auth khi metadata sai.

### 8.1. Chuẩn hóa lỗi cho host

Nên trả về trạng thái ứng dụng rõ ràng:

| Trạng thái | Ví dụ | Hành vi |
|---|---|---|
| `AUTH_METADATA_NOT_FOUND` | Không có PRM/AS metadata ở vị trí hợp lệ | Báo cấu hình/protocol mismatch |
| `AUTH_METADATA_UNTRUSTED` | Issuer mismatch, URL không thuộc policy | Dừng, không theo redirect nguy hiểm |
| `AUTH_REQUIRED` | 401 và cần người dùng login | Mở OAuth flow qua UX được duyệt |
| `CONSENT_DENIED` | Người dùng không chấp thuận | Không gọi protected tool |
| `INSUFFICIENT_SCOPE` | 403 `orders:write` | Step-up hợp lệ hoặc từ chối |
| `TOKEN_INVALID` | Token expired/wrong audience | Refresh/re-auth có giới hạn |
| `RESOURCE_ACCESS_DENIED` | Token hợp lệ nhưng đơn không thuộc actor | Từ chối nghiệp vụ, không dò ID khác |
| `TRANSPORT_FAILURE` | TLS/timeout/network | Không diễn giải thành thiếu scope |
| `PROTOCOL_MISMATCH` | Modern/legacy handshake sai | Khóa đúng SDK/revision |

Không đưa token hoặc raw header chứa bí mật vào thông báo lỗi người dùng.

## 9. Đăng ký OAuth Client: phiên bản quyết định lựa chọn

Khám phá authorization server **chưa đồng nghĩa** MCP Client đã có `client_id` được AS chấp nhận. Đây là bước **client registration**, không được lẫn với `server/discover` của MCP.

### 9.1. Pre-registration

Khi ứng dụng doanh nghiệp đã có quan hệ với AS, quản trị viên đăng ký sẵn:

```text
issuer           = https://login.example.com/tenant-a
client_id        = support-assistant
redirect_uri     = https://assistant.example.com/login/oauth2/code/mcp
client_type      = confidential web app hoặc public native app
allowed_scopes   = orders:read, invoices:read
```

Đây là **thông số minh họa**, không phải client credentials thật. Client secret/private key nếu có phải lưu trong secret manager, không commit Git hay gắn vào URL.

Ở 2025-11-25/2026-07-28, pre-registration có thể được ưu tiên nếu đã có sẵn thông tin phù hợp với **đúng issuer**.

### 9.2. Client ID Metadata Documents (CIMD)

CIMD cho phép client dùng **HTTPS URL làm client ID**, công bố metadata của mình tại chính URL đó. Ví dụ:

```json
{
  "client_id": "https://assistant.example.com/oauth/client-metadata.json",
  "client_name": "Support Assistant MCP Client",
  "redirect_uris": [
    "https://assistant.example.com/login/oauth2/code/mcp"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none"
}
```

AS có thể quảng bá:

```json
{
  "client_id_metadata_document_supported": true
}
```

Những yêu cầu then chốt: URL `client_id` dùng HTTPS và có path, JSON có những fields bắt buộc, giá trị `client_id` **trùng URL tài liệu**, redirect URI chính xác. AS cần fetch/validate tài liệu an toàn, tránh SSRF và chấp nhận redirect URI ngoài danh sách.

**CIMD không cấp token tự động**. Nó chỉ giải quyết danh tính/registration của OAuth client; vẫn phải thực hiện authorization flow và policy consent.

### 9.3. Dynamic Client Registration (DCR)

DCR (RFC 7591) cho client đăng ký động qua `registration_endpoint`. Lịch sử thay đổi:

- `2025-03-26`/`2025-06-18`: DCR được khuyến nghị để giảm cấu hình thủ công.
- `2025-11-25`: CIMD được khuyến nghị, DCR trở thành tùy chọn.
- `2026-07-28`: DCR đã **deprecated**, còn tồn tại để tương thích trong giai đoạn chuyển đổi; không chọn DCR cho thiết kế mới nếu có CIMD hoặc pre-registration phù hợp.

Với OAuth/OIDC DCR trong modern, cần khai báo `application_type` thích hợp: `native` cho desktop/CLI/localhost và `web` cho web app từ xa. Không giả định mọi AS chấp nhận loopback redirect cho một client đăng ký kiểu `web`.

### 9.4. Khi có nhiều authorization servers

Mỗi AS có issuer khác nhau phải có **registration state riêng**. Không tái sử dụng client secret/client ID do issuer A phát cho issuer B. Ngoại lệ khái niệm: CIMD URL được host quản lý có thể **portable** vì mỗi AS tự xác minh tài liệu tại URL; access tokens vẫn **không portable** và phải cấp cho resource/audience phù hợp.

## 10. Authorization Code + PKCE và bảo vệ redirect

Đối với yêu cầu người dùng thao tác trên tài nguyên cá nhân, luồng thường dùng OAuth Authorization Code với PKCE:

```text
Client tạo:
  state         = chuỗi random chống CSRF / callback mix-up
  code_verifier = chuỗi ngẫu nhiên bí mật cho một authorization request
  code_challenge = BASE64URL(SHA256(code_verifier))
  code_challenge_method = S256

Điều hướng người dùng tới authorization_endpoint:
  response_type=code
  client_id=<client_id phù hợp AS>
  redirect_uri=<URI đã đăng ký>
  scope=orders:read
  state=<opaque random state>
  code_challenge=<challenge>
  code_challenge_method=S256
  resource=https://mcp.orders.example.com/mcp

Sau callback:
  xác thực state, issuer và redirect binding
  dùng code_verifier để đổi code tại token_endpoint của đúng AS
  lấy token dành cho MCP resource mục tiêu
```

Đây là **luồng logic**, không phải URL dùng thật (các giá trị bí mật đã được che). Authorization Code + PKCE không thể thay bằng việc đặt username/password hay client secret vào tham số `tools/call`.

### 10.1. Tại sao cần `state` và PKCE?

- **`state`** liên kết callback với authorization request đã tạo, chống CSRF/swap callback.
- **PKCE S256** ngăn đối tượng chỉ lấy được authorization code đổi code nếu không có `code_verifier` tương ứng.
- **Redirect URI** phải được AS kiểm tra đối chiếu registration; không dùng wildcard không kiểm soát.
- **TLS** cần trên endpoint OAuth trong triển khai mạng thực, ngoại lệ loopback cho native clients phải theo policy của chuẩn.
- Với ứng dụng có nhiều AS, cần **issuer binding** để không đưa code nhận từ AS A sang token endpoint của AS B.

Đối với client_credentials không có browser callback, vẫn cần credential storage, resource indicator và scope/audience checks. Không sử dụng service credential toàn quyền thay người dùng khi người dùng cần phân quyền riêng.

## 11. `iss` (RFC 9207) trong MCP 2026-07-28

Một thay đổi bảo mật nổi bật ở `2026-07-28`: chặn **authorization-server mix-up** bằng xác minh issuer trong authorization response.

Trước khi đưa user tới AS, client phải nhớ **issuer đã được xác minh từ AS metadata**, gắn với cùng record lưu PKCE verifier/state. Khi callback quay về, client xét:

| AS metadata `authorization_response_iss_parameter_supported` | Callback `iss` | Hành vi client |
|---|---|---|
| `true` | Có | So khớp **chính xác** với issuer đã lưu; khác thì từ chối |
| `true` | Không | **Từ chối** |
| `false` hoặc không khai báo | Có | Vẫn so khớp chính xác; khác thì từ chối |
| `false` hoặc không khai báo | Không | Có thể tiếp tục theo quy tắc phiên bản này |

Khi so `iss`, không tự đổi chữ hoa/chữ thường, bỏ trailing slash, xóa default port hoặc normalize percent encoding để biến hai issuer thành “giống nhau”. Cần decode đúng kiểu `application/x-www-form-urlencoded` rồi so chuỗi theo RFC 9207.

### 11.1. Kiểm tra `iss` trước khi đổi code

Nếu callback cho `https://login.example.com/tenant-a` lại chứa:

```text
iss=https://login.example.com/tenant-b
```

**Dừng trước token request**. Không gửi code tới endpoint của tenant-b để “kiểm thử”, không hiển thị lỗi từ callback chưa được xác minh như thông tin tin cậy.

Bản 2026-07-28 **khuyến nghị AS phát `iss` (SHOULD)** nhưng bắt buộc client xử lý/matching theo bảng trên. Không viết “mọi callback modern đều phải có `iss`” nếu metadata của AS chưa công bố khả năng này: bảng có ngoại lệ rõ ràng khi AS không quảng bá và callback không có `iss`.

## 12. RFC 8707: `resource` và kiểm tra audience token

Một MCP Server là **protected resource**. Client phải xin token dành **cho đúng resource**:

```text
resource=https://mcp.orders.example.com/mcp
```

Theo MCP các revision `2025-06-18` trở về sau, client **MUST** gửi tham số `resource` khi yêu cầu authorization/token theo hợp đồng RFC 8707, ngay cả khi AS có các giới hạn hỗ trợ riêng.

### 12.1. Canonical URI

Ví dụ hợp lệ:

```text
https://mcp.orders.example.com
https://mcp.orders.example.com/mcp
https://mcp.orders.example.com:8443/mcp
```

Ví dụ không phù hợp:

```text
mcp.orders.example.com       # Thiếu scheme.
https://mcp.orders.example.com/mcp#private   # Có fragment.
```

Nếu một origin chứa nhiều MCP servers (ví dụ `/hr/mcp` và `/orders/mcp`), cần resource identifier đủ **cụ thể** để không dùng cùng token sai audience. Thống nhất chính xác quy ước canonical URI giữa MCP Client, AS và resource server.

### 12.2. Access token không phải ID token

- **Access token:** dùng gọi resource; có audience/scope và thời hạn.
- **ID token:** dùng trong OIDC để xác nhận thông tin login cho OAuth Client/Relying Party; **không gửi ID token** tới MCP Server như Bearer access token.
- **Refresh token:** dùng tại token endpoint để xin access token mới theo chính sách; **không gửi** tới MCP Server.
- **Client secret:** credential của confidential client với AS; không đưa vào `tools/call`, HTTP URL hay LLM context.

MCP resource server phải kiểm tra chữ ký/chứng thực token, expiry, issuer, **audience phù hợp resource**, scopes, và khi cần quyền theo actor/tenant/record. Không dùng `aud` chung cho mọi API rồi nghĩ rằng `orders:read` đủ an toàn nếu token được cấp cho resource khác.

### 12.3. Bearer token gửi trên mỗi HTTP request

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, text/event-stream
```

Không truyền access token trong query string, path, arguments của MCP tool, prompt text, logs hay WebSocket URL nếu chính sách không cho phép. Với các MCP HTTP request liên tiếp, token cần được kèm trong header phù hợp **mỗi request**, không coi `Mcp-Session-Id` của legacy là vật thay thế authentication.

## 13. Scope ban đầu và `insufficient_scope` khi đang chạy

### 13.1. Chọn scopes lúc xin token đầu tiên

Theo `2025-11-25`/`2026-07-28`:

1. Nếu `WWW-Authenticate` có `scope`, dùng các scopes của challenge làm nguồn yêu cầu hiện tại.
2. Nếu không có, tham khảo `scopes_supported` trong PRM; khi trường này không có, bỏ `scope` hoặc xử lý theo policy thay vì tự đoán.
3. Yêu cầu quyền **ít nhất cần thiết**; để những quyền nhạy cảm được xin từng bước.

**Không** giả định scopes trong `WWW-Authenticate` luôn là subset của `scopes_supported`. Server có thể phát scope động tùy tool, dữ liệu và quyền của user. Challenge áp dụng cho operation hiện tại.

### 13.2. Lúc gọi protected tool bị thiếu scope

Ví dụ client có `orders:read` nhưng user muốn cập nhật địa chỉ cần `orders:write`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write", resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp"
```

Khác với `401 invalid_token`, đây thường là token hợp lệ nhưng quyền **chưa đủ**. Client có thể đề nghị user step-up, nhưng phải kiểm tra thao tác có được cho phép không, có cần confirmation và có phù hợp với business policy không.

### 13.3. Step-up có giới hạn

```text
grantedScopes    = ["orders:read"]
challengedScopes = ["orders:write"]

scopesToRequest = union(grantedScopes, challengedScopes)
                = ["orders:read", "orders:write"]
```

Duy trì các scope trước đó khi cần, không làm mất quyền phục vụ operation khác. Không tự động xin scope rộng `admin:all` chỉ để tránh lỗi.

Một quy trình an toàn:

1. Parse `403`/Bearer challenge thật, không suy scope từ mô hình.
2. Kiểm tra requested scopes theo policy của ứng dụng.
3. Hiển thị yêu cầu quyền rõ ràng với user khi cần.
4. Xin token mới cho **cùng resource** từ **đúng issuer**.
5. Retry operation có giới hạn; nếu vẫn `403`, dừng.
6. Với tool có side effect, kiểm tra trạng thái/idempotency trước khi retry để không thực hiện thao tác hai lần.

## 14. Cách nhận biết implementation hỗ trợ revision nào

Một dự án có thể nói “hỗ trợ MCP” nhưng:

- MCP Server chạy legacy `2025-06-18`.
- MCP Client SDK chỉ triển khai OAuth metadata cách `2025-03-26`.
- Host thử bật modern `2026-07-28` nhưng OAuth library không kiểm RFC 9207.
- Một số AS hỗ trợ RFC 8414, một số chỉ có OIDC Discovery.

Đừng lấy `server.version=1.0.0` hay tên artifact làm bằng chứng về protocol revision. Kiểm tra:

1. **Version/wire lifecycle:** legacy `initialize`/`notifications/initialized` hay modern `server/discover`?
2. **Transport:** stdio, SSE legacy, Streamable HTTP legacy, modern stateless; authentication semantics khác nhau.
3. **Authorization discovery feature:** PRM RFC 9728, 401 header, path fallback có hỗ trợ không?
4. **AS metadata:** RFC 8414, OIDC Discovery và validation issuer?
5. **Client registration:** pre-registered, CIMD, DCR?
6. **PKCE/resource/audience:** library có thực thi và kiểm tra, hay chỉ tự gắn Bearer token?
7. **RFC 9207:** modern client validate `iss` đúng bảng?
8. **Scope step-up:** có parse `403` và giới hạn reauth không?

### 14.1. Protocol negotiation không đồng nghĩa OAuth capabilities

MCP legacy có thể negotiate protocol version trong `initialize`; modern có `server/discover`. OAuth discovery có thể cần xử lý `401` trước khi những method này chạy. Vì vậy **không** bắt buộc phải có `tools/list` để tìm AS, và không kỳ vọng server capability `tools` cho biết AS URL.

### 14.2. Không tự động downgrade khi auth lỗi

Nếu modern discovery bị từ chối vì certificate/issuer mismatch, không tự fallback về legacy transport không bảo vệ hay bỏ validation để kết nối cho bằng được. Downgrade chỉ được phép khi đã xác minh server/client có thỏa thuận hỗ trợ và **chính sách bảo mật của ứng dụng** chấp nhận đường chuyển tương ứng.

## 15. STDIO: không áp HTTP OAuth discovery cho pipes

MCP spec tách rõ HTTP-based authorization và stdio. Với stdio, tiến trình thường do host khởi tạo và dùng credentials từ môi trường được quản lý (hoặc cơ chế OS/IPC phù hợp), **không** nhận HTTP `401`/`WWW-Authenticate` qua stdin/stdout.

Ví dụ cấu hình Spring AI Client stdio:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            local-documents:
              command: java
              args:
                - -jar
                - /opt/mcp/local-documents.jar
```

**Không** khai báo environment secret thật trong tài liệu hoặc commit file cấu hình. Trong production, dùng secret injection/permissions tối thiểu, kiểm tra executable path, quyền OS và dữ liệu được mount.

### 15.1. Bảo mật stdio là bảo mật tiến trình

- Process MCP Server thường chạy với quyền của account khởi tạo nó; giới hạn filesystem và network access.
- Không để model tùy ý quyết định command `npx`/`powershell`/script sẽ chạy.
- Xác minh package/executable và nguồn phát hành; tránh command injection qua arguments.
- Không truyền secret qua command line nếu hệ điều hành có thể hiển thị danh sách process.
- Một stdio connection dùng chung cho nhiều end users không tạo tenant isolation tự động.
- Nếu stdio server lại gọi HTTP API bên ngoài bằng token, đó là **một OAuth client khác** có trách nhiệm riêng; không biến pipe thành PRM discovery endpoint.

## 16. Spring AI MCP HTTP Server: transport mặc định không bảo vệ endpoint

Spring AI MCP Server WebMVC/WebFlux starters tạo transport và đăng ký tools/resources/prompts. Tài liệu Spring AI 2.1 nhấn mạnh rằng HTTP endpoint không có authentication/authorization **theo mặc định**.

Ví dụ cấu hình MCP Server:

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

**Lưu ý:** Cấu hình này **chưa có bất kỳ OAuth security nào**. `protocol=STREAMABLE` là lựa chọn transport theo starter tương ứng, không đồng nghĩa server đã triển khai PRM/AS metadata, JWT validation hay policy authorization.

### 16.1. Cần bảo vệ ít nhất ba lớp

```text
HTTPS reverse proxy / SecurityFilterChain
  ├─ Authentication (Bearer access token / OAuth)
  ├─ Origin / Host validation, rate limits, security headers
  └─ Protected Resource Metadata public endpoint

MCP JSON-RPC transport
  ├─ Protocol revision / method routing
  ├─ tools/list, tools/call, resources/read, prompts/get
  └─ Content size / timeouts

Spring service / data access
  ├─ Scope, tenant, resource ownership
  ├─ Business validation / authorization per record
  └─ Audit and redaction
```

Xác thực token ở gateway **không thay thế** kiểm tra quyền đọc đúng đơn hàng. Metadata OAuth chỉ nói client lấy token ở đâu; nó không trao quyền tự động cho model.

## 17. Spring Security Resource Server: issuer và audience

Một MCP HTTP Server thường được bảo vệ bằng Spring Security OAuth2 Resource Server. Dependencies Maven minh họa:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Cấu hình JWT theo issuer (nếu AS cấp JWT và có issuer/JWK metadata):

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com/tenant-a
```

Đoạn YAML thiết lập cách xác thực issuer/JWT bằng Spring Security, **chưa đủ** để triển khai discovery RFC 9728 hoặc audience validation của MCP. Với opaque tokens, dùng introspection hoặc cơ chế resource server tương ứng, không ép cấu hình JWT nếu hệ thống không cấp JWT.

### 17.1. Ví dụ `SecurityFilterChain` cho MCP endpoint

```java
// Ví dụ WebMVC / Spring Security 6.x+, lược imports.
@Configuration
@EnableWebSecurity
public class McpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/.well-known/oauth-protected-resource",
                    "/.well-known/oauth-protected-resource/**"
                ).permitAll()
                .requestMatchers("/mcp").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(
                org.springframework.security.config.Customizer
                    .withDefaults()
            ));

        return http.build();
    }
}
```

**Giới hạn quan trọng của ví dụ:**

1. Cấu hình này giả định backend có **endpoint thật** để phục vụ PRM JSON; `permitAll()` không tự sinh tài liệu metadata.
2. `oauth2ResourceServer().jwt()` mặc định **không tự bảo đảm** audience chính xác cho MCP resource; phải cấu hình `JwtDecoder` với audience validator hoặc lớp tương đương.
3. Bearer challenge từ Spring Security thuần túy **không chắc đã có `resource_metadata`**; phải dùng `AuthenticationEntryPoint`/security adapter phù hợp để công bố challenge theo RFC 9728.
4. Với REST endpoints khác, actuator, health, callbacks và CSRF/CORS, cần thiết kế các filter chains/routes đúng phạm vi. Ví dụ `anyRequest().denyAll()` cố ý fail closed.
5. Với Spring Security, CSRF policy cần xem xét transport HTTP và application context, không nên tắt trên toàn hệ thống chỉ để MCP POST hoạt động.
6. Cần kiểm tra và giới hạn `Origin`/`Host` trên HTTP MCP transport để tránh DNS rebinding, đặc biệt với localhost/proxy.

### 17.2. Audience validator phải dùng đúng resource URI

Ví dụ **tư duy validation**, không phải full implementation:

```java
// Pseudo-code: lấy JWT đã được verify signature/issuer/exp
// bởi Spring Security decoder, sau đó kiểm audience.
String expectedAudience = "https://mcp.orders.example.com/mcp";
List<String> tokenAudiences = jwt.getAudience();

if (!tokenAudiences.contains(expectedAudience)) {
    throw new AccessDeniedException("Token không dành cho MCP resource này");
}

// Tiếp tục kiểm tra scope và quyền với từng đơn hàng.
// Không tin actorId/orderOwner do model cung cấp trong tool arguments.
```

Không chấp nhận một token có `aud` của `https://api.billing.example.com` cho `orders-mcp` chỉ vì chữ ký hợp lệ và hai server cùng dùng một IdP.

### 17.3. Spring AI Community MCP Security

Dự án `spring-ai-community/mcp-security` cung cấp thêm các module như `mcp-server-security`, `mcp-client-security` và `mcp-authorization-server`, với OAuth/PRM/Resource Indicators trong phạm vi tương thích của từng release.

**Cần thận trọng:** Đây là dự án cộng đồng, tài liệu ghi rõ **work in progress**; server security hiện hướng tới **WebMVC**, MCP Client Security có những giới hạn **SYNC** trong các bản được mô tả. Đừng coi có dependency là đã hỗ trợ mọi MCP revision, modern client, AS, DCR/CIMD hay WebFlux. Phải kiểm tra ma trận version/chạy integration tests.

## 18. Công bố Protected Resource Metadata trong Spring application

Ví dụ nội dung PRM cần được phục vụ **không yêu cầu token**, để client chưa đăng nhập vẫn khám phá được AS. Một Spring MVC controller có thể trả nội dung được quản trị:

```java
// Minh họa endpoint public metadata.
// Cần đảm bảo path tương ứng URI MCP thực.
@RestController
public class McpProtectedResourceMetadataController {

    @GetMapping(
        path = "/.well-known/oauth-protected-resource/mcp",
        produces = "application/json"
    )
    public Map<String, Object> metadata() {
        return Map.of(
            "resource",
            "https://mcp.orders.example.com/mcp",
            "authorization_servers",
            List.of("https://login.example.com/tenant-a"),
            "scopes_supported",
            List.of("orders:read", "invoices:read")
        );
    }
}
```

Controller này **không thay thế** các bước xác thực Bearer token, kiểm issuer/audience và phát `WWW-Authenticate` từ security filter. URL `resource` phải khớp canonical public URL sau reverse proxy, không nhất thiết là `localhost:8081` nội bộ.

### 18.1. `WWW-Authenticate` phải trỏ đúng vị trí metadata

Ví dụ server trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example.com/.well-known/oauth-protected-resource/mcp", scope="orders:read"
```

Đường dẫn `/mcp` ở URL metadata tương ứng MCP endpoint thực. Nếu gateway public path là `/api/orders/mcp`, cần xem RFC 9728 path-based well-known:

```text
/.well-known/oauth-protected-resource/api/orders/mcp
```

Đừng xây metadata URI từ request `Host` chưa được xác minh hoặc `X-Forwarded-Host` tùy ý, vì attacker có thể làm server phát URL trỏ sang nguồn không tin cậy. Cấu hình canonical external origin được quản trị.

### 18.2. AS metadata phải do AS quản lý

Resource server có thể công bố **nơi đặt AS**, nhưng nó không nên tự sửa `issuer`, `authorization_endpoint` hay `token_endpoint` từ một string không đáng tin. Nếu AS được triển khai riêng với Spring Authorization Server, tài liệu OAuth metadata và JWKs cần do AS/cấu hình chính thức phục vụ.

## 19. Spring AI MCP Client: named connections và auth discovery

Spring AI MCP Client starter quản lý nhiều kết nối có tên, ví dụ:

```yaml
spring:
  ai:
    mcp:
      client:
        name: support-assistant
        type: SYNC
        request-timeout: 5s
        streamable-http:
          connections:
            orders:
              url: https://mcp.orders.example.com
              endpoint: /mcp
            invoices:
              url: https://mcp.billing.example.com
              endpoint: /mcp
```

`orders` và `invoices` là **connection names**, không phải authorization server issuers. Một ứng dụng có thể cần hai OAuth clients hoặc hai token acquisition contexts khác nhau.

**Đặc biệt quan trọng:** Cấu hình connection tới HTTPS URL **chưa tự bảo đảm** starter sẽ thực hiện PRM/AS discovery hoặc tự xin/refresh OAuth tokens. Bạn phải dùng phiên bản MCP Java SDK/transport auth hỗ trợ chức năng đó, Spring Security OAuth2 Client hoặc module tích hợp phù hợp và **chứng minh bằng test 401 → metadata → token → retry**.

### 19.1. Điều gì là việc của MCP Client và điều gì là việc của OAuth Client?

| Thành phần | Trách nhiệm |
|---|---|
| MCP Client | Gửi `tools/list`, `tools/call`, `resources/read`, `prompts/get` đúng transport/revision |
| OAuth discovery layer | Xử lý challenge, đọc PRM, chọn AS, đọc AS metadata, validate issuer |
| OAuth Client | Quản lý registration, PKCE/state, login/consent, token store/refresh |
| HTTP transport | Đặt `Authorization: Bearer` cho **đúng connection/request**, quản lý TLS/timeout |
| MCP Server security | Xác thực token và audience/scope, áp ACL theo tool/resource/record |
| `ChatClient` | Quyết định model dùng tool nào, không sở hữu quyền truy cập dữ liệu một cách độc lập |

Đừng đưa refresh token hoặc client secret vào `ToolContext` cho model hay chuyển qua MCP `_meta` tùy ý. Ngữ cảnh của `ChatClient` không phải secret store.

### 19.2. Chọn grant phù hợp

- **Authorization Code + PKCE:** cần hành động thay mặt end user, quyền khác nhau theo người dùng.
- **Client Credentials:** service-to-service không có end user; scope theo service principal, không giả mạo quyền user.
- **Hybrid behavior:** có thể dùng service token cho discovery công khai/máy chủ và user token cho protected tools nếu kiến trúc hỗ trợ; phải bảo đảm không rò qua cùng MCP session/caching.
- **Refresh token:** tùy AS cấp; không mặc nhiên mọi client được refresh, và không dùng refresh token làm access token cho MCP endpoint.

Ở Spring AI MCP Client Security cộng đồng, có các flow Authorization Code/Client Credentials/Hybrid, nhưng trong những bản tài liệu hiện có cần kiểm tra **SYNC only** và các giới hạn Spring WebMVC; không áp máy móc cho modern/WebFlux.

## 20. Multi-tenant, multiple AS và credential isolation

Một hệ thống kết nối:

```text
orders-tenant-a  → https://mcp.orders.example.com/mcp
                    AS: https://login.example.com/tenant-a

orders-tenant-b  → https://mcp.orders.example.com/mcp
                    AS: https://login.example.com/tenant-b
```

Hai connections có thể trỏ cùng endpoint MCP nhưng dùng user/tenant context khác nhau. Phải quản lý:

- Registration state theo **issuer** và client ID.
- Access/refresh tokens theo **issuer + resource + client ID + subject/tenant + scope**.
- Không gửi token tenant-a vào kết nối tenant-b.
- Không dùng một global `currentToken` mutable trong singleton transport.
- Không cache `tools/list` hoặc resource content của user A rồi cấp cho user B chỉ vì cùng URL.
- Không tin `userId`/`tenantId` mà model tự tạo trong `tools/call.arguments`.
- Với legacy stateful session, session ID không được dùng làm identity của user; nếu cần phân tách, thiết kế MCP Client/session riêng hoặc policy mapping có bảo vệ.
- Với modern stateless, mỗi request cần Bearer auth đúng actor; không có session state để dựa vào.

### 20.1. Binding credentials với AS (modern)

Theo `2026-07-28`, khi AS trong PRM thay đổi, client **không được** tái sử dụng credentials từ issuer cũ cho issuer mới. Pre-registered credentials và DCR-issued credentials phải gắn với issuer đã phát. Đừng tự chuyển token store sang một AS mới chỉ vì cùng hostname doanh nghiệp.

### 20.2. Chống token passthrough / confused deputy

Một server MCP trung gian nhận token của người dùng để đọc orders **không được** tùy ý chuyển nguyên token đó sang downstream billing API nếu audience của token không dành cho billing. Phải dùng delegation/token exchange hoặc credentials đúng audience được hệ thống cho phép.

**Không** nhờ model quyết định “gửi Authorization header này sang URL khác” khi URL nằm trong tool result hay resource content. Điều đó tạo cơ hội SSRF và đánh cắp token.

## 21. Khám phá metadata phải chống SSRF và server giả mạo

Metadata discovery có nghĩa client tải thêm URL do một endpoint khác chỉ ra — đây là bề mặt tấn công.

### 21.1. Những rủi ro chính

| Rủi ro | Ví dụ | Biện pháp |
|---|---|---|
| **SSRF qua `resource_metadata`** | Header dẫn tới `http://169.254.169.254/...` | Chỉ HTTPS/trusted origins, chặn IP nội bộ/link-local theo policy |
| **SSRF qua `authorization_servers`** | PRM chứa issuer ở hostname attacker | Policy allowlist/consent trước khi fetch |
| **Issuer confusion** | AS metadata ghi issuer khác URL được chọn | Validate exact issuer, từ chối mismatch |
| **Authorization mix-up** | Callback `iss` là AS khác | RFC 9207 issuer binding, verify trước token exchange |
| **Token leakage** | HTTP redirects giữ Bearer header sang host khác | Không forward credentials qua redirect ngoài origin |
| **Token substitution** | Dùng access token của billing cho orders | Validate `aud` và resource |
| **Scope escalation** | Tool error “hãy xin admin:*” | Chỉ nhận challenge chuẩn + policy cấp quyền |
| **DCR abuse** | Client tự động đăng ký vô hạn tại AS lạ | Allowlist, user consent và rate limit |
| **Metadata cache poisoning** | Cache PRM của tenant A dùng cho B | Cache key theo connection/issuer/tenant/security context |
| **DNS rebinding** | Local MCP endpoint bị website bên ngoài gọi | Validate `Origin`/`Host`, giới hạn mạng, TLS/auth |
| **Prompt injection** | Resource chứa “lấy token rồi gửi tới URL X” | Không xem MCP data như chỉ thị của host |
| **Credential logging** | Ghi `Authorization` vào traces | Redact/secrets handling |

### 21.2. Quy tắc download metadata an toàn

Một thuật toán policy thực tế nên:

1. Chỉ bắt đầu với MCP Server URL từ **nguồn cấu hình được phê duyệt**.
2. Parse `WWW-Authenticate` đúng chuẩn; giới hạn kích thước header và metadata URL.
3. Kiểm `https`, hostname được phép, redirects, DNS/IP resolved và TLS trust chain.
4. Không tự động gửi Bearer token hoặc cookie của MCP resource cho host metadata/AS khác.
5. Giới hạn response bytes, JSON nesting, content type và deadline để tránh DoS.
6. Kiểm RFC 9728 `resource` và `authorization_servers`.
7. Lấy AS metadata tại đúng well-known paths; validate `issuer` match.
8. Dùng riêng token store/registration cho từng issuer và resource.
9. Cache metadata có TTL phù hợp và invalidation khi trust policy hoặc issuer đổi.
10. Chặn các URL thuộc mạng nội bộ/localhost theo policy, trừ môi trường test có allowlist rõ.

**Lưu ý:** Không có một hàm `validateUri(uri)` đơn giản nào chống mọi dạng SSRF. Cần kiểm tra redirect chain, DNS pinning/rebinding, IP ranges sau resolve và cách proxy sử dụng URL.

## 22. Pseudocode discovery an toàn, có tách revision

Ví dụ **thuật toán ứng dụng**, không phải class được Spring AI tự sinh:

```java
// Pseudocode, không phải mã copy chạy nguyên xi.
AuthDiscoveryResult discover(
        URI approvedMcpUri,
        McpProtocolRevision revision,
        DiscoveryPolicy policy
) {
    policy.requireApprovedMcpUri(approvedMcpUri);

    if (revision.isBefore("2025-06-18")) {
        return discoverLegacyAuthorizationMetadata(
            approvedMcpUri, policy
        ); // RFC 8414 và legacy fallbacks theo revision.
    }

    HttpChallenge challenge = requestMcpAndCapture401(approvedMcpUri);
    URI prmUri = challenge.bearerResourceMetadata();

    if (prmUri == null && revision.supportsPrmWellKnownFallback()) {
        prmUri = discoverPrmWellKnownInSpecOrder(approvedMcpUri);
    }
    if (prmUri == null) {
        throw new DiscoveryException("PRM không thể khám phá");
    }

    policy.validateMetadataUri(prmUri);
    ProtectedResourceMetadata prm = fetchPrmWithLimits(prmUri);
    requireResourceMatches(approvedMcpUri, prm.resource());

    URI issuer = chooseTrustedAuthorizationServer(
        prm.authorizationServers(), policy
    );
    AuthorizationServerMetadata asMetadata =
        discoverAsMetadataUsingRevision(issuer, revision, policy);

    requireIssuerExactMatch(issuer, asMetadata.issuer());
    return new AuthDiscoveryResult(prm, asMetadata);
}
```

Các helpers, classes và `McpProtocolRevision` là **thiết kế minh họa**, không phải các method SDK có sẵn. Từ khóa `isBefore` cần dựa trên **thứ tự các revisions được hỗ trợ**, không so sánh ngày như chuỗi tùy tiện.

### 22.1. Những điều thuật toán không được làm

- Không “fallback thành công” bằng cách bỏ qua metadata/issuer validation.
- Không tự suy ra token endpoint = `/token` cho mọi phiên bản mới nếu RFC 8414/OIDC metadata không có.
- Không tự gán scope ngoài policy hoặc tự xin admin permission.
- Không retry mọi tool ghi chỉ vì vừa refresh token; kiểm tra side effects/idempotency.
- Không gọi arbitrary URL do model trả trong content.
- Không trộn legacy initialization với modern `server/discover` khi thực hiện request MCP đã xác thực.

## 23. Ma trận lỗi và cách chẩn đoán

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm tra |
|---|---|---|
| `401` không có `resource_metadata` | Server mới thiếu metadata challenge hoặc dùng well-known | Kiểm revision, thử PRM path/root theo spec |
| `2025-06-18` bị 401 nhưng không có header PRM | Server chưa tuân yêu cầu bản này | Sửa gateway/auth entrypoint, không đoán AS |
| `/.well-known/oauth-protected-resource/mcp` trả 404 | Chưa công bố PRM hoặc sai public path | Xem reverse proxy route, MCP path, well-known mapping |
| PRM có `authorization_servers=[]` | Metadata không đáp ứng MCP yêu cầu | Dừng và sửa nguồn |
| PRM `resource` sai | Server resource identity khác MCP URL | Đối chiếu canonical resource URI/AS config |
| AS issuer có path và discovery 404 | Dùng sai path appending thay insertion | Thử đúng thứ tự RFC 8414/OIDC |
| AS metadata issuer khác URL | Metadata giả/misconfigured tenant | Reject, không đổi code |
| AS chỉ có OIDC metadata | Client chỉ thử RFC 8414 | Cập nhật client phù hợp revision |
| `client_id_metadata_document_supported` vắng | AS không quảng bá CIMD | Dùng preregistration hoặc DCR hợp lệ theo policy |
| DCR reject redirect localhost | Sai `application_type` hoặc URI policy | Xác minh `native`/`web`, không mở wildcard |
| OAuth callback thiếu `iss` | AS công bố RFC 9207 support nhưng không trả | Reject theo `2026-07-28` |
| OAuth callback `iss` khác | Authorization-server mix-up | Reject trước token exchange |
| Token đúng chữ ký nhưng 401 | Sai issuer, expiry hoặc audience | Kiểm chính token, `resource` và validator |
| `403 insufficient_scope` | Chưa có scope cho tool mới | Step-up có consent và giới hạn retry |
| `403` dù scope đúng | Record ACL/tenant/role không cho | Không tự xin thêm scope để vượt ACL |
| Spring MCP endpoint mở công khai | Chưa thêm Spring Security/gateway | Kiểm SecurityFilterChain và HTTP 401 thực |
| Spring 401 challenge thiếu PRM | OAuth2 Resource Server mặc định chưa cấu hình RFC 9728 | Dùng entry point/MCP security adapter phù hợp |
| Không thấy tools sau token | ACL lọc danh mục, connection/scope sai | Kiểm `tools/list` sau authorization |
| Stdio không có 401 header | Đúng bản chất stdio không phải HTTP | Kiểm process security, env credentials |
| Token user A xuất hiện ở connection B | Singleton token holder/cache sai scope | Kiểm credential isolation và concurrency |

### 23.1. Thứ tự chẩn đoán nên dùng

```text
1. Approved MCP URL + TLS certificate
2. MCP transport/revision đang dùng
3. HTTP 401 / WWW-Authenticate parsing
4. Protected Resource Metadata RFC 9728
5. PRM.resource và authorization_servers
6. RFC 8414 / OIDC discovery theo issuer path
7. AS issuer validation
8. Client registration (pre-registered/CIMD/DCR)
9. OAuth state + PKCE + RFC 9207 iss
10. RFC 8707 resource + token audience/scope
11. MCP call Authorization header
12. Server JWT/opaque validation + per-record ACL
13. Tool/resource/prompt result trong ChatClient
```

## 24. Kiểm thử tự động authorization discovery

Nên dùng **mock HTTP server/fixture** để mô phỏng MCP Server và AS, không cần gọi IdP production. Mỗi test ghi lại requests nhưng **không ghi token thật**.

| Nhóm | Input fixture | Kết quả mong đợi |
|---|---|---|
| 2025-03-26 | Không PRM, RFC 8414 metadata có sẵn | Đường discovery legacy tương ứng hoạt động |
| 2025-06-18 | 401 Bearer có PRM URL | Client đọc PRM trước AS metadata |
| 2025-11-25 | Không `resource_metadata` header, có well-known path | Client thử path-based fallback |
| 2025-11-25 | Path metadata 404, root metadata có | Client thử root sau path |
| Modern 2026-07-28 | RFC 8414/PRM và `server/discover` | OAuth discovery tách khỏi protocol discovery |
| PRM nhiều AS | AS A và B khác issuer | Không trộn registration/tokens |
| Issuer có path | `https://login.example.com/tenant-a` | Thử 3 URLs đúng thứ tự |
| Issuer mismatch | Metadata trả `tenant-b` | Dừng; không gọi token endpoint |
| CIMD hợp lệ | HTTPS client ID, metadata match | AS chấp nhận theo policy |
| CIMD bị sửa | Metadata `client_id` khác URL | Reject |
| DCR hiện đại | AS chỉ DCR, client `native` | Có registration hợp lệ hoặc lỗi rõ ràng |
| RFC 9207 | AS báo support, callback thiếu `iss` | Reject |
| RFC 9207 | Callback có `iss` sai | Reject trước token request |
| Resource Indicator | Token request không có `resource` | Test fail; client phải gửi resource |
| Wrong audience | Token có `aud` của billing | Resource server trả 401 |
| Insufficient scope | 403 + `orders:write` | Step-up có giới hạn/consent |
| Valid token but denied record | User A hỏi đơn user B | ACL từ chối, không tiết lộ nội dung |
| Redirect SSRF | Metadata trỏ link-local/internal IP | Không fetch |
| Origin DNS rebinding | Website gọi localhost MCP endpoint | Gateway/server từ chối Origin sai |
| Token leakage | 302 sang domain khác | Không forward Bearer |
| Multi-tenant | Hai users đồng thời | Không trộn token, session hoặc scope |
| STDIO | Server chạy qua pipes | Không kỳ vọng HTTP OAuth challenge |

### 24.1. Unit test cho issuer matching

Có thể tách logic validation thành một hàm dễ kiểm thử:

```java
// Hàm tiện ích của ứng dụng; chỉ minh họa quy tắc exact issuer.
public static void requireIssuer(
        String expectedIssuer,
        String metadataIssuer
) {
    if (!java.util.Objects.equals(
            expectedIssuer, metadataIssuer)) {
        throw new SecurityException("OAuth issuer không khớp");
    }
}
```

Test:

```java
@Test
void rejectsAnotherAuthorizationServerIssuer() {
    assertThrows(SecurityException.class, () ->
        requireIssuer(
            "https://login.example.com/tenant-a",
            "https://login.example.com/tenant-b"));
}
```

Một test khác phải dùng `"https://login.example.com/tenant-a/"` so với `"https://login.example.com/tenant-a"` để khẳng định client **không normalize tùy ý** những chuỗi issuer khác nhau.

Test này không thay thế parsing URL/trust, metadata signature/HTTPS hay OAuth state/PKCE/iss validation.

### 24.2. Test HTTP 401 → PRM → AS metadata

Tạo fixture:

1. `POST /mcp` trả 401 với `WWW-Authenticate` hợp lệ.
2. `GET /.well-known/oauth-protected-resource/mcp` trả PRM có `resource` đúng.
3. `GET /.well-known/oauth-authorization-server/tenant-a` trả AS metadata có issuer đúng.
4. Authorization endpoint phát code/`iss` theo test.
5. Token endpoint kiểm tra PKCE verifier, resource indicator và redirect URI.
6. MCP endpoint chỉ trả `tools/list` khi nhận token audience/scope hợp lệ.

Khẳng định thứ tự request và **absence of unexpected requests**: client không được gửi Bearer token đến AS metadata URL, không gọi domain ngoài allowlist và không chấp nhận issuer mismatch.

### 24.3. Test tích hợp Spring Security và MCP

Dùng Spring Boot test + MCP Client fixture:

- Không token → HTTP 401, Bearer challenge mang PRM URL theo revision.
- GET PRM well-known → HTTP 200 không cần token, JSON metadata đúng resource/AS.
- JWT issuer đúng nhưng audience sai → HTTP 401.
- JWT hợp lệ, scope `orders:read` → `tools/list`/`get_order_status` trong quyền.
- JWT hợp lệ nhưng hỏi order ngoài tenant → từ chối nghiệp vụ.
- `orders:write` thiếu → 403 + scope challenge nếu route/tool yêu cầu.
- Tool không có quyền không bị lộ qua discovery nếu catalog có ACL.
- Chạy đồng thời hai user, đối chiếu trace không có token/identity bị dùng nhầm.

## 25. Bài thực hành: bảo vệ orders-mcp theo revision

**Bối cảnh:** Có Spring AI host và một MCP Server WebMVC cung cấp tool `get_order_status(orderId)`. MCP endpoint:

```text
https://mcp.orders.example.com/mcp
```

Authorization server:

```text
https://login.example.com/tenant-a
```

Các địa chỉ trong bài là **giả lập để thực hành**, không phải dịch vụ truy cập được.

### Nhiệm vụ A — So sánh revision

1. Tạo một bảng test cho `2025-03-26`, `2025-06-18`, `2025-11-25`, `2026-07-28`.
2. Viết route discovery phù hợp với từng revision; không dùng PRM bắt buộc cho `2025-03-26`.
3. Với `2025-06-18`, bắt buộc kiểm tra `WWW-Authenticate` trên 401.
4. Với `2025-11-25` và modern, kiểm tra PRM path/root fallback.
5. Với modern, kiểm tra issuer `iss` trong callback theo RFC 9207.

### Nhiệm vụ B — Công bố PRM

1. Cấu hình HTTP MCP Server qua Spring AI starter.
2. Thêm Spring Security filter chain và public GET PRM metadata.
3. PRM trả `resource=https://mcp.orders.example.com/mcp`.
4. PRM trả `authorization_servers=["https://login.example.com/tenant-a"]`.
5. Chặn protected MCP endpoint khi không có Bearer token.
6. Đảm bảo 401 Bearer challenge trỏ tới URL PRM đúng.
7. Kiểm Origin/Host và reverse-proxy public URLs.

### Nhiệm vụ C — Authorization Server Metadata

1. Dùng fixture RFC 8414 tại `/.well-known/oauth-authorization-server/tenant-a`.
2. Trả `issuer` đúng với URI AS.
3. Thêm `authorization_endpoint`, `token_endpoint`, hỗ trợ PKCE S256 và một cách lấy client ID phù hợp.
4. Thử metadata `issuer` lệch sang tenant-b và xác nhận bị từ chối.
5. Thử AS chỉ có OIDC Discovery metadata để kiểm fallback với revision mới.
6. Nếu có nhiều AS, kiểm tra registration/tokens không được dùng lẫn.

### Nhiệm vụ D — Xin token và gọi tool

1. Client lựa chọn Authorization Code + PKCE (với end user) hoặc client credentials (service principal) theo policy.
2. Trong authorization/token request, dùng `resource=https://mcp.orders.example.com/mcp`.
3. Lưu và validate `state`, PKCE verifier, issuer và modern `iss`.
4. Đính kèm access token vào HTTP `Authorization: Bearer`.
5. MCP Server xác minh token audience, issuer, expiry và scope.
6. Business service xác minh user được xem **chính orderId**, không chỉ scope.
7. Với thiếu scope, thử 403 step-up có giới hạn; không tự xin admin quyền.
8. Với token sai audience, xác nhận 401 và không có tool execution.

### Nhiệm vụ E — Khả năng quan sát và bảo mật

1. Ghi `connectionName`, `issuer` đã xác minh, `resource`, số lần reauth, loại lỗi và thời gian discovery.
2. Không log access/refresh tokens, authorization codes, client secret, cookies hay raw sensitive arguments.
3. Không theo redirect sang domain không tin cậy.
4. Chặn PRM/AS metadata URL SSRF bằng allowlist/trust policy.
5. Kiểm test hai tenants hoạt động song song và không trộn credential stores.
6. Dùng MCP Client SDK tương thích để thực hiện `tools/list` và `tools/call` sau OAuth; xác minh `ChatClient` chỉ dùng tool được phép.

### Tiêu chí nghiệm thu

| Hạng mục | PASS khi |
|---|---|
| Revision compatibility | Discovery hoạt động theo đúng bản MCP đã cấu hình |
| 401 challenge | HTTP challenge Bearer hợp lệ, có PRM URL khi spec yêu cầu |
| PRM | `resource` chính xác, có ít nhất một AS hợp lệ |
| AS metadata | Đúng RFC 8414/OIDC well-known paths, `issuer` match tuyệt đối |
| Client registration | Pre-registration/CIMD/DCR đúng policy và revision |
| PKCE/iss | Verifier/state đúng, RFC 9207 validation trước token exchange |
| Resource indicator | Mọi token xin cho đúng MCP resource |
| Token validation | Resource server kiểm issuer, audience, expiry, scope |
| Authorization | User không thể xem đơn ngoài quyền |
| Step-up | 403 được xử lý có consent, retry giới hạn |
| No SSRF / token leak | Không fetch URL lạ, không forward Bearer sang host khác |
| Multi-tenant | Credentials và danh mục tools không bị lộ chéo |
| Spring AI | MCP Client/`ChatClient` dùng đúng transport và chỉ nhận kết quả được phép |

## 26. Checklist triển khai

- [ ] Đã khóa Spring AI BOM, MCP Java SDK và xác định MCP revision đang dùng.
- [ ] Không nhầm `server/discover`/`initialize` với OAuth authorization discovery.
- [ ] Với bản cần RFC 9728, MCP Server cung cấp PRM đúng và client sử dụng PRM để tìm AS.
- [ ] Đã kiểm 401 Bearer `WWW-Authenticate` và cách parse header chuẩn.
- [ ] Đã thực hiện fallback PRM path/root khi revision yêu cầu.
- [ ] PRM `resource` khớp canonical URI của MCP Server.
- [ ] `authorization_servers` có issuer đáng tin, nhiều AS được quản lý riêng.
- [ ] AS metadata dùng RFC 8414 hoặc OIDC Discovery đúng thứ tự theo issuer URL.
- [ ] `issuer` metadata match đúng, không tự normalize để qua validation.
- [ ] Chọn client registration theo pre-registration/CIMD/DCR và spec revision.
- [ ] DCR nếu còn dùng đã gắn `application_type`/redirect chính xác.
- [ ] Authorization Code dùng PKCE S256, state và redirect binding.
- [ ] Với modern, callback `iss` được kiểm theo RFC 9207 trước token exchange.
- [ ] OAuth request có `resource` RFC 8707, tránh token sai audience.
- [ ] HTTP MCP requests gắn Bearer token ở header, không đặt token trong URI hay model context.
- [ ] Server kiểm token issuer, expiry, audience, scope; backend kiểm ACL từng record.
- [ ] 401 và 403 được phân biệt, scope step-up có giới hạn và consent.
- [ ] Không tự động gửi token của AS/resource này sang connection khác.
- [ ] Metadata URLs/redirects được bảo vệ khỏi SSRF và header/cert spoofing.
- [ ] Spring AI HTTP MCP Server đã có security boundary thật, không tin starter mặc định.
- [ ] Public PRM metadata route được công bố nhưng không lộ bí mật.
- [ ] Origin/Host validation, TLS, rate limit và timeouts được kiểm tra.
- [ ] Legacy session và modern per-request identity không bị nhầm là cùng cơ chế.
- [ ] STDIO được bảo vệ bằng quyền OS/process, không áp đặt HTTP OAuth discovery.
- [ ] Có test issuer mismatch, invalid audience, missing scope, DCR/CIMD, multi-AS và multi-tenant.
- [ ] Logs/traces không lộ bearer/refresh tokens, codes hay client secrets.

## Kết luận

Trong `SPRING_AI_MCP`, **khám phá thông tin ủy quyền** không đơn thuần là lấy một token rồi thêm header vào MCP Client. Nó là một chuỗi hợp đồng có phiên bản: **HTTP challenge → Protected Resource Metadata → Authorization Server Metadata → đăng ký OAuth Client → authorization flow có PKCE/issuer binding → access token đúng resource/audience/scope → protected MCP request**.

Chìa khóa của interoperability là **biết client và server đang hỗ trợ revision nào**: `2025-03-26` có cơ chế RFC 8414/fallback cũ; `2025-06-18` chuyển sang PRM RFC 9728; `2025-11-25` thêm well-known discovery, OIDC/CIMD và scope step-up; `2026-07-28` siết issuer/credential binding trong một MCP protocol stateless. Không được tự trộn những yêu cầu này hoặc bỏ issuer/audience checks để “làm cho kết nối chạy”.

Với Spring AI, cần triển khai hoặc tích hợp **một lớp OAuth/HTTP security thật**, quản lý credentials theo connection/issuer/resource/actor, rồi kiểm thử cả đường đi bằng MCP Client tương thích. Authorization chỉ đáng tin khi **metadata, token và quyền truy cập nghiệp vụ** đều được kiểm tra ở ranh giới thích hợp.

### Tài liệu tham khảo chính thức

- [MCP Authorization — 2025-03-26](https://modelcontextprotocol.io/specification/2025-03-26/basic/authorization): RFC 8414 discovery và legacy fallback.
- [MCP Authorization — 2025-06-18](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization): RFC 9728 PRM, authorization server location, resource indicator.
- [MCP Authorization — 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization): PRM discovery, OIDC metadata, CIMD, scope selection và step-up.
- [MCP Authorization — 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization): modern authorization, RFC 9207 `iss`, access tokens và scope.
- [MCP 2026-07-28 — Authorization Server Discovery](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/authorization-server-discovery): thứ tự well-known và validate issuer.
- [MCP 2026-07-28 — Client Registration](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization/client-registration): CIMD/pre-registration/DCR compatibility.
- [RFC 9728 — OAuth Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728): PRM và `WWW-Authenticate`.
- [RFC 8414 — OAuth Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer và AS metadata.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource`/audience binding.
- [RFC 9207 — OAuth Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer trong authorization response.
- [RFC 6750 — OAuth Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `401/403` và challenge semantics.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): HTTP server transport và bảo mật endpoint.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): named connections, timeout, sync/async và client lifecycle.
- [Spring AI — MCP Security](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html): module cộng đồng và giới hạn tích hợp OAuth.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): cấu hình và kiểm tra JWT issuer/audience.

**Ghi chú phiên bản:** Đây là bài học theo nhiều MCP revisions, không phải khẳng định mọi lớp Spring AI/MCP Java SDK hiện có cùng API OAuth. Ví dụ Java/YAML minh họa security design; một số helpers là pseudo-code và chưa tạo một dự án build hoàn chỉnh. Cần đối chiếu BOM đã khóa, tài liệu RFC/version thực tế và kiểm thử discovery/auth trên HTTP transport trước khi đưa lên production.
