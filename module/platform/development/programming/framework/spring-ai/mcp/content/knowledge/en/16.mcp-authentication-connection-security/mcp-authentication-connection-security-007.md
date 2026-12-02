# Đánh giá API key nội bộ và giới hạn so với chuẩn ủy quyền MCP

## Mục tiêu học tập

Trong chương **Xác thực và bảo vệ kết nối MCP** của module **SPRING_AI_MCP**, bài này tập trung vào một quyết định kiến trúc thường gặp: **có nên dùng API key nội bộ để bảo vệ một MCP Server không, và cơ chế đó còn thiếu những gì so với luồng ủy quyền HTTP theo MCP?**

Sau bài, bạn có thể:

- Phân biệt **xác thực một kết nối**, **ủy quyền một MCP client**, **ủy quyền người dùng cuối** và **kiểm quyền trên từng thao tác/dữ liệu**.
- Giải thích khi nào **API key nội bộ** có thể là biện pháp tạm thời trong một môi trường tin cậy và vì sao nó không tự đáp ứng hợp đồng ủy quyền OAuth của MCP.
- Mô tả các thành phần quan trọng của ủy quyền MCP qua HTTP: **OAuth-based authorization**, **Protected Resource Metadata**, **Authorization Server Metadata**, **Bearer token**, **scope**, **audience/resource** và vòng đời token.
- Xây ranh giới trách nhiệm giữa **Spring AI MCP Client**, **MCP Server**, **authorization server**, **API gateway/Spring Security** và **service nghiệp vụ**.
- Nhận biết rủi ro **token passthrough, khóa dùng chung, thiếu danh tính người dùng, token sai audience, lộ key qua URL/log, gọi tool sai tenant**.
- Thiết kế kiểm soát kết nối phù hợp **Streamable HTTP**, **HTTP+SSE cũ** và **STDIO**, không áp nhầm OAuth HTTP lên mọi transport.
- Lập kế hoạch bảo vệ môi trường nội bộ, chuyển đổi từ API key sang ủy quyền chuẩn và kiểm thử các trường hợp lỗi/không đủ quyền.

Ví dụ xuyên suốt là một **MCP Server đơn hàng** công bố `get_order_status` và `cancel_order` cho ứng dụng Spring AI `ChatClient`. Trong môi trường thử nghiệm ban đầu, host gửi header `X-API-Key`. Khi mở rộng sang nhiều ứng dụng, nhiều người dùng và dữ liệu nhiều tenant, doanh nghiệp cần một mô hình ủy quyền đầy đủ.

> **Lưu ý phiên bản:** MCP có các phiên bản đặc tả khác nhau và yêu cầu ủy quyền HTTP đã phát triển theo thời gian. Bài nêu các nguyên tắc và thành phần thường thấy trong cơ chế ủy quyền MCP dựa trên OAuth. Khi triển khai, phải đối chiếu phiên bản MCP đang thương lượng, đặc tả ủy quyền tương ứng, tài liệu của authorization server và API Spring AI/MCP Java SDK thật sự đang dùng. Ví dụ URL, scopes, token và cấu hình Java là **minh họa**, không tự nhận là cấu hình hoạt động trên mọi phiên bản hay một hệ thống cụ thể.

## 1. Vấn đề thực tế: một API key dùng chung cho cả tổ chức

Giả sử ứng dụng hỗ trợ đơn hàng kết nối tới MCP Server qua HTTPS:

```text
Spring AI ChatClient / MCP Client
    → HTTPS POST /mcp
    → MCP Server orders
    → OrderService / database
```

Ở giai đoạn đầu, hai nhóm phát triển thống nhất bí mật dùng chung:

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
X-API-Key: <internal-secret>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
```

Nếu gateway chấp nhận khóa này, host gọi được `tools/list` và sau đó `tools/call`. Mô hình này có thể **xác thực ứng dụng sở hữu khóa**, nhưng chưa đủ để biết:

- Người dùng cuối của `ChatClient` là ai?
- Caller được xem đơn hàng thuộc tenant nào?
- Caller có quyền chỉ đọc hay cả hủy đơn?
- Credential có dành riêng cho MCP Server đơn hàng hay dùng chung với API khác?
- Khi khóa bị lộ, thu hồi một client bằng cách nào mà không làm gián đoạn các client còn lại?
- Một ứng dụng khác có thể dùng cùng khóa để gọi `cancel_order` dù chỉ được cấp quyền tra cứu không?

**API key hợp lệ không đồng nghĩa với yêu cầu nghiệp vụ được phép.** Hơn nữa, một header `X-API-Key` do hai bên tự thỏa thuận là **một cơ chế riêng**, không tự biến hệ thống thành MCP HTTP Authorization tuân theo OAuth.

### Bốn câu hỏi bảo mật cần trả lời riêng

| Tầng | Câu hỏi | Ví dụ với MCP Server đơn hàng |
| --- | --- | --- |
| **Xác thực (authentication)** | Ai/ứng dụng nào đang gọi? | Credential đến từ host được đăng ký hoặc token hợp lệ. |
| **Ủy quyền client (client authorization)** | Client nào được phép dùng những khả năng nào? | Client chỉ đọc đơn hàng, không được hủy đơn. |
| **Danh tính/ủy quyền người dùng cuối** | Người dùng nào đã cho phép client truy cập dữ liệu nào? | Nhân viên hỗ trợ có quyền đọc đơn thuộc khu vực được giao. |
| **Ủy quyền nghiệp vụ (object-level authorization)** | Chính đơn hàng này có thuộc phạm vi caller được xem/sửa không? | `ORD-1001` thuộc tenant của caller và chưa bị hạn chế thao tác. |

Tầng cuối cùng luôn cần kiểm tra trong **service nghiệp vụ**, ngay cả khi token, session hoặc API key đã được chấp nhận ở gateway.

## 2. API key nội bộ là gì và chứng minh được điều gì?

Một **API key** thường là một chuỗi bí mật có entropy cao, được cấp cho một ứng dụng hoặc dịch vụ. Client gửi khóa qua header; server/gateway đối chiếu với danh sách key còn hiệu lực hoặc bản ghi hash tương ứng để xác định **định danh client** và chính sách đi kèm.

Một cách triển khai riêng có thể dùng:

```http
X-API-Key: <random-high-entropy-secret>
```

Hoặc một hệ thống cũ có thể đặt khóa trong header khác. **Tên header không phải yếu tố quyết định mức an toàn**: các vấn đề chính nằm ở vòng đời key, danh tính được đại diện, phạm vi quyền và nơi thực thi authorization.

### Điều API key có thể làm tốt

- Xác định một **service/client nội bộ** khi mỗi client sở hữu một khóa riêng.
- Làm tầng kiểm soát truy cập đơn giản cho một endpoint trong **mạng đã được bảo vệ**.
- Hỗ trợ vô hiệu hóa một khóa cụ thể nếu registry lưu `keyId`/owner và có cơ chế revoke.
- Hỗ trợ quota/rate limit theo client nếu gateway gắn metadata với key.
- Phù hợp tạm thời cho một mô hình **service-to-service**, có ít bên gọi, quyền cố định và không yêu cầu OAuth delegation.

### Điều API key không tự cung cấp

| Nhu cầu | API key đơn giản | Điều cần thêm |
| --- | --- | --- |
| Phân biệt từng người dùng cuối | Thường **không**, nhất là key dùng chung. | Xác thực caller, delegated identity hoặc policy server được xác minh. |
| Giới hạn quyền theo tài nguyên/tác vụ | Không có sẵn trong một chuỗi key. | Registry scopes/roles và object-level authorization. |
| Vòng đời credential ngắn | Key thường sống dài. | Hạn dùng, rotation, revoke và phát hiện lộ lọt. |
| Người dùng chấp thuận một ứng dụng thứ ba | Không có luồng consent chuẩn. | Authorization flow phù hợp như OAuth. |
| Khám phá authorization server chuẩn | Không. | Metadata/discovery theo hợp đồng MCP HTTP authorization. |
| Ràng buộc token vào resource server | Không mặc định. | Audience/resource validation hoặc chính sách tương đương được kiểm chứng. |
| Tương tác với MCP Client bên ngoài | Chỉ khi client biết quy ước riêng. | Cơ chế ủy quyền HTTP tương thích MCP/OAuth. |
| Nhận diện chính xác thao tác bị cấp quyền | Không tự suy được từ key. | Per-tool và per-object authorization ở MCP Server. |

**Một API key riêng cho từng client, có scope, hết hạn và rotation có thể an toàn hơn nhiều so với key dùng chung.** Tuy nhiên, dù đã thêm các biện pháp ấy, nó vẫn là **giao thức riêng** nếu không hiện thực luồng OAuth/metadata mà client MCP tiêu chuẩn trông đợi.

## 3. API key nội bộ khác “chuẩn ủy quyền MCP” ở chỗ nào?

MCP truyền các thông điệp JSON-RPC qua transport. Với **HTTP transport**, phần ủy quyền theo đặc tả MCP hiện đại dựa trên các cơ chế của **OAuth 2.x/OAuth 2.1** và các chuẩn metadata liên quan.

Các thành phần khái niệm:

- **MCP Client**: ứng dụng muốn truy cập MCP Server; có thể đại diện cho người dùng hoặc một service.
- **MCP Server**: thường đóng vai trò **OAuth protected resource / resource server** đối với HTTP.
- **Authorization Server (AS)**: bên xác thực và cấp access token; có thể là nhà cung cấp danh tính độc lập với MCP Server.
- **Resource owner / principal**: bên có quyền cho phép truy cập, tùy loại grant và ứng dụng.
- **Access token**: credential truy cập resource server, có hiệu lực và phạm vi cụ thể.
- **Scope**: một thành phần diễn đạt quyền được cấp; **không thay object-level policy**.
- **Resource indicator / audience**: giúp ràng buộc token với resource server dự kiến, tránh dùng token cấp cho API khác.

### Không phải mọi MCP transport đều áp một yêu cầu OAuth giống nhau

| Transport/kịch bản | Cách bảo vệ chính | Điều cần tránh |
| --- | --- | --- |
| **Streamable HTTP** qua mạng | TLS, OAuth-based HTTP authorization khi triển khai theo chuẩn, kiểm token và quyền nghiệp vụ. | Chỉ tin `sessionId` hoặc API key dùng chung cho mọi người. |
| **HTTP+SSE cũ** | Bảo vệ cả GET SSE và POST message, phiên/credential đồng nhất; xem tương thích phiên bản. | Xác thực GET nhưng bỏ kiểm POST, hoặc ngược lại. |
| **STDIO** với process cục bộ | Quyền tiến trình, sandbox, môi trường chạy, filesystem và cách cấp secret. | Coi process STDIO tự biết identity của user cuối hoặc tự hỗ trợ HTTP OAuth. |
| **Service nội bộ có API key riêng** | Secret management, mTLS/TLS, allowlist, scopes nội bộ, rotate, audit. | Gọi đó là OAuth/MCP authorization tiêu chuẩn khi chưa hỗ trợ metadata/token flow. |

**Điểm cân bằng:** MCP không buộc mọi ứng dụng cục bộ phải chạy OAuth qua STDIO. Ngược lại, **khả năng gọi HTTP MCP bằng header tự chế không chứng minh đã đáp ứng hợp đồng ủy quyền chuẩn cho các client cần tương tác OAuth**.

### Tách xác thực kết nối khỏi cấp quyền thực thi

Giả sử MCP Client gửi bearer token hợp lệ và MCP Server công bố:

```json
{
  "name": "cancel_order",
  "description": "Hủy đơn hàng theo điều kiện nghiệp vụ",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

Token hợp lệ chỉ là **điều kiện cần**. Service còn phải kiểm `order:cancel` (hoặc quyền tương đương), quyền đối với `ORD-1001`, trạng thái đơn và quy tắc xác nhận. **`tools/list` không phải danh sách thao tác mà caller mặc nhiên được phép thực hiện**; server/host có thể lọc để giảm bề mặt, nhưng kiểm quyền tại thực thi vẫn bắt buộc.

## 4. Các vai trò trong luồng ủy quyền HTTP MCP

```mermaid
flowchart LR
    U["Người dùng / service principal"] --> H["Host / Spring AI MCP Client"]
    H -->|"Khám phá resource + AS metadata"| M["MCP protected resource"]
    H -->|"Authorization request / token request"| A["Authorization Server"]
    A -->|"Access token cho MCP resource"| H
    H -->|"HTTPS Authorization: Bearer"| M
    M --> V["Token validation<br/>issuer, audience, expiry, scopes"]
    V --> S["MCP tools/resources/prompts"]
    S --> B["Service kiểm quyền theo tenant và object"]
```

Trong mô hình thường gặp:

1. MCP Client tìm thông tin **protected resource** mà nó muốn gọi.
2. Client xác định **authorization server** phù hợp từ metadata, theo quy tắc bảo mật và phiên bản giao thức.
3. Client dùng một OAuth flow phù hợp để nhận access token; ví dụ **Authorization Code + PKCE** khi có người dùng tương tác.
4. Token được cấp **cho đúng protected resource**, với scopes/phạm vi được cho phép.
5. Client gửi token qua header **`Authorization: Bearer ...`** khi gọi MCP HTTP endpoint.
6. MCP Server/resource server **tự kiểm token** và ánh xạ sang principal/quyền của request.
7. Handler `tools/call`, `resources/read` hoặc `prompts/get` kiểm quyền nghiệp vụ trước khi truy cập dữ liệu/hành động.

**Không phải request nào cũng cần mở lại trang đăng nhập.** Client có thể quản lý token trong thời hạn cho phép, và refresh/reauthorize theo cơ chế được hỗ trợ. Ngược lại, **thời hạn sống của MCP HTTP session không được đồng nhất với thời hạn sống của access token**: một session còn tồn tại không làm token đã hết hạn tiếp tục hợp lệ.

### OAuth là framework ủy quyền, không chỉ định mọi hệ thống phải có user consent UI

Trong một số dịch vụ máy–máy, có thể sử dụng **grant phù hợp cho service identity** nếu authorization server và chính sách triển khai hỗ trợ. Khi có người dùng cuối và bên thứ ba cần thay mặt họ truy cập dữ liệu, luồng tương tác và ủy quyền người dùng là quan trọng.

Không nên mô tả “OAuth = lúc nào cũng phải mở trình duyệt” hoặc “OAuth tự bảo vệ mọi hàng dữ liệu”. **Grant, consent, client authentication, token audience và object-level authorization là những phần khác nhau** cần thiết kế theo use case.

## 5. Protected Resource Metadata: server công bố nơi cần xin quyền

Một khác biệt lớn giữa API key tự chế và ủy quyền chuẩn là **khả năng khám phá (discovery)**. Thay vì yêu cầu người tích hợp chép tay một `X-API-Key`, MCP HTTP authorization có thể sử dụng **OAuth Protected Resource Metadata** theo **RFC 9728**, để client biết resource đang được bảo vệ và những authorization servers được công bố.

Ví dụ minh họa phản hồi metadata (URL và paths tùy server):

```http
GET /.well-known/oauth-protected-resource HTTP/1.1
Host: mcp.orders.example
Accept: application/json
```

```json
{
  "resource": "https://mcp.orders.example/mcp",
  "authorization_servers": [
    "https://id.example"
  ],
  "scopes_supported": [
    "mcp.tools.read",
    "mcp.tools.write"
  ]
}
```

Các trường quan trọng:

| Trường | Vai trò |
| --- | --- |
| `resource` | Định danh protected resource mà client muốn sử dụng. |
| `authorization_servers` | Danh sách AS có thể cấp token phù hợp resource. |
| `scopes_supported` | Gợi ý các scopes resource hỗ trợ, nếu được công bố. |

**Không suy rằng đường `/.well-known/oauth-protected-resource` duy nhất đúng cho mọi deployment.** RFC 9728 và các quy tắc của phiên bản MCP có thể yêu cầu biến thể well-known path theo resource URI; gateway và reverse proxy cần cấu hình chính xác. Quan trọng hơn là client có thể khám phá metadata hợp lệ mà **không gửi credential tới địa chỉ tùy ý từ nguồn không đáng tin**.

### WWW-Authenticate khi chưa đủ credential

Một request chưa có token tới resource được bảo vệ có thể nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://mcp.orders.example/.well-known/oauth-protected-resource"
```

Ví dụ nhằm diễn tả cách resource server hướng dẫn client khám phá metadata. Các tham số `WWW-Authenticate` khác như `error`, `scope` và cách thông báo thiếu quyền phụ thuộc chuẩn/phiên bản và tình huống.

**Phân biệt status:**

- `401 Unauthorized` thường thể hiện credential không có, không hợp lệ hoặc hết hạn.
- `403 Forbidden` thường thể hiện danh tính đã xác thực nhưng thiếu quyền theo policy.
- Lỗi JSON-RPC của `tools/call` có thể phản ánh validation hoặc nghiệp vụ **sau khi HTTP authentication đã vượt qua**.

Một API key sai không tự được “sửa” bằng gọi metadata OAuth trừ khi server đã thực sự triển khai luồng đó.

### Authorization Server Metadata

Sau khi xác định AS được tin cậy, client có thể khám phá metadata của AS (ví dụ theo **RFC 8414** hoặc khả năng khám phá tương ứng của nhà cung cấp danh tính):

```json
{
  "issuer": "https://id.example",
  "authorization_endpoint": "https://id.example/oauth2/authorize",
  "token_endpoint": "https://id.example/oauth2/token",
  "code_challenge_methods_supported": ["S256"]
}
```

Metadata này giúp client xác định các endpoints và khả năng hỗ trợ. **Không tùy tiện lấy `authorization_endpoint` từ một URL được người dùng hoặc model gợi ý rồi gửi thông tin đăng nhập**; cần kiểm issuer, HTTPS và chính sách trust/registration của ứng dụng.

## 6. Authorization Code + PKCE và token dùng đúng resource

Với một host có người dùng tương tác, luồng **Authorization Code + PKCE** là cách thường gặp để client nhận token mà không phải đưa password của người dùng cho MCP Server.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Spring AI Host / MCP Client
    participant R as MCP Resource Server
    participant A as Authorization Server
    C->>R: HTTP request chưa có token
    R-->>C: 401 + WWW-Authenticate / metadata
    C->>R: GET protected resource metadata
    R-->>C: resource + authorization_servers
    C->>A: Khám phá AS metadata / client registration
    A-->>C: Endpoints và chính sách
    C->>U: Yêu cầu đăng nhập/cho phép nếu cần
    U->>A: Xác thực và phê duyệt
    C->>A: Authorization request + PKCE + resource
    A-->>C: Authorization code qua redirect đã đăng ký
    C->>A: Token request + code verifier + resource
    A-->>C: Access token (phạm vi/audience đã cấp)
    C->>R: Authorization: Bearer <token>
    R->>R: Validate token + scopes + object policy
    R-->>C: MCP response hoặc lỗi đúng lớp
```

Sơ đồ mô tả luồng khái niệm; các bước redirect và trình tự trao đổi thực tế tuân OAuth cùng phiên bản MCP đang dùng. Không phải mọi AS hỗ trợ mọi phương thức đăng ký client; phải kiểm cơ chế **client registration** được phiên bản và AS hỗ trợ, có thể là client cấu hình trước hoặc cơ chế đăng ký động phù hợp.

### Resource Indicators và audience

Một nội dung quan trọng của bảo mật OAuth cho MCP là **không dùng access token được cấp cho tài nguyên A để gọi tài nguyên B**.

Ví dụ:

```text
Resource A: https://mcp.orders.example/mcp
Resource B: https://mcp.billing.example/mcp
```

Một access token dành cho resource A **không được coi hợp lệ** tại B chỉ vì cùng AS ký token hoặc cả hai ở trong cùng tổ chức.

Ở những phiên bản MCP ủy quyền HTTP liên quan, client sử dụng **resource indicator** theo **RFC 8707** khi xin quyền/token để chỉ rõ resource server dự định. Resource server phải kiểm **audience/đích sử dụng** của token theo loại token và AS đang triển khai.

Nếu token là JWT, kiểm tra không chỉ chữ ký và hết hạn mà còn cả **issuer**, **audience**, claims bắt buộc và scopes. Nếu là opaque access token, có thể cần cơ chế introspection tin cậy; **không mặc định mọi access token đều là JWT**.

### PKCE giải quyết vấn đề nào, không giải quyết vấn đề nào?

**PKCE** giúp giảm rủi ro authorization code bị đánh cắp rồi đổi thành token bởi một bên khác, đặc biệt với public clients. Nó **không**:

- Thay thế HTTPS.
- Thay thế kiểm redirect URI và issuer.
- Chứng minh caller được xem mọi đơn hàng.
- Cho phép client đưa token dành cho resource A tới B.
- Thay thế kiểm người dùng/tenant khi thực thi tool.

Mọi lớp bảo vệ phải giữ đúng trách nhiệm.

## 7. Gọi MCP Server với Bearer token và phân biệt header tự chế

Sau khi client nhận access token hợp lệ cho protected resource, lời gọi MCP HTTP có thể mang header:

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <opaque-or-jwt-access-token>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-1001"}}}
```

Trong ví dụ này:

- `Authorization: Bearer` là cách gửi token của OAuth Bearer token theo hợp đồng HTTP authorization.
- `Accept` phù hợp với một MCP endpoint sử dụng Streamable HTTP có thể trả JSON hoặc SSE.
- `orderId` là **đầu vào nghiệp vụ**, không phải principal có thể tin cậy.
- MCP Server vẫn cần kiểm rằng caller được đọc chính `ORD-1001`.

### “Bearer” không làm một chuỗi trở thành OAuth token

Một tổ chức có thể dùng:

```http
Authorization: Bearer <static-api-key>
```

Về hình thức, header này giống cách chuyển bearer token. **Nhưng nếu giá trị chỉ là API key tĩnh được đối chiếu theo quy ước riêng**, không có AS, token issuance, resource binding, metadata và mô hình OAuth tương thích, thì đó vẫn là **API key nội bộ**, không tự động thành luồng OAuth được MCP client tiêu chuẩn hỗ trợ.

Ngược lại, OAuth access token có thể là chuỗi **opaque**, không cần giải mã thành JWT ở client; điều làm nó thuộc hệ thống OAuth là **cách cấp, phạm vi, xác minh và quản lý vòng đời**, không phải việc chuỗi trông giống ba phần Base64.

### Không chuyển token qua query string

Tránh:

```text
https://mcp.orders.example/mcp?api_key=secret-value
https://mcp.orders.example/mcp?access_token=secret-value
```

Query string dễ lọt vào access logs, lịch sử trình duyệt, reverse proxy và telemetry. Với HTTP MCP, truyền credential qua **header được thiết kế phù hợp**, bảo đảm TLS và che log. Hãy chú ý cả URL của message endpoint trong legacy SSE; `sessionId` cũng có thể cần được che trong log.

## 8. Khi nào API key nội bộ có thể chấp nhận được?

API key không mặc nhiên là “sai”. Nó có thể hữu dụng trong **môi trường đóng** khi:

- Chỉ có vài ứng dụng nội bộ đã được kiểm soát chặt.
- Các callers là **service identities** cố định, không cần ủy quyền thay từng người dùng.
- Mạng nội bộ và transport có **TLS/mTLS** hoặc các lớp kiểm soát tương đương.
- Mỗi ứng dụng có **key riêng**, không chia sẻ toàn tổ chức.
- Key được lưu trong secret manager, cấp bởi quy trình chính thức, có **rotation/revoke**.
- Server gắn key với phạm vi, quota và **policy nghiệp vụ** rõ ràng.
- Đối tác/client đều biết đây là **giao thức xác thực riêng**, không hứa tự tương thích OAuth MCP.

### Ba mức trưởng thành

| Mức | Mô hình | Rủi ro chính | Đánh giá |
| --- | --- | --- | --- |
| **A — Key dùng chung** | Một key cho mọi host, quyền đầy đủ. | Không truy vết được caller; lộ một key ảnh hưởng tất cả; khó thu hồi. | Chỉ nên coi là demo/lab hoặc trạng thái cần thay thế. |
| **B — Key theo ứng dụng** | Mỗi client một key, scopes/quota, rotate, TLS và audit. | Vẫn thiếu ủy quyền người dùng chuẩn, discovery/OAuth interoperability. | Có thể phù hợp tích hợp nội bộ đóng với rủi ro được chấp nhận. |
| **C — OAuth-based HTTP authorization** | AS cấp token theo client/principal, resource/scopes; server validate. | Cấu hình và vận hành phức tạp hơn; vẫn cần per-object policy. | Phù hợp khi mở rộng đa client, đa tenant hoặc tích hợp MCP tiêu chuẩn. |

**Mức C không miễn trừ kiểm tra nghiệp vụ.** Một token có scope `mcp.tools.read` vẫn không chứng minh được caller được đọc đơn hàng của mọi khách hàng.

### Điều tối thiểu phải làm nếu chưa bỏ API key

- **Phát hành key ngẫu nhiên đủ entropy**, không dùng tên project, password hoặc chuỗi đoán được.
- **Tách key theo client** và môi trường (dev/test/prod); không dùng chung.
- **Lưu key trong secret manager**, đưa vào process qua cơ chế an toàn; không commit vào Git/YAML mẫu.
- **Che key** trong logs, traces, lỗi, screenshots và crash reports.
- **Xác định owner, scope, ngày hết hạn, thời điểm dùng cuối**, thu hồi/rotate có quy trình.
- **Áp TLS**, hạn chế nguồn mạng, rate limit và phát hiện bất thường.
- **Chặn theo thao tác**: key đọc không được gọi `cancel_order`.
- **Chặn theo đối tượng**: kiểm tenant/order ownership trong service.
- **Bảo vệ từng endpoint HTTP** của MCP transport, kể cả GET SSE và POST message nếu dùng legacy.
- **Không coi key là user identity** trong ứng dụng ChatClient phục vụ nhiều người dùng.

Một key mạnh về độ dài vẫn không giải quyết được việc nó đang đại diện cho **quá nhiều quyền**.

## 9. Thiết kế bảo vệ HTTP trong Spring Boot/Spring Security

Nếu MCP Server chạy trong Spring Boot, Spring Security có thể đóng vai trò **resource-server authentication filter** trước khi thông điệp JSON-RPC được chuyển tới MCP handler.

### 9.1. Hình mẫu JWT resource server

Ví dụ cho **Servlet stack**, không phải code cấu hình toàn dự án:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpHttpSecurity(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(withDefaults()))
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            // Ví dụ cho API chỉ dùng Authorization header;
            // CSRF phải được thiết kế theo kiến trúc xác thực thực tế.
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
```

**Những gì ví dụ thực hiện:** yêu cầu bearer authentication đối với các đường `/mcp` của filter chain này; dùng JWT resource-server support và không sử dụng HTTP session để duy trì identity.

**Những gì ví dụ CHƯA thực hiện:**

1. Chưa cấu hình `JwtDecoder`, issuer discovery hoặc key trust theo AS thực tế.
2. Chưa thiết lập validator cho **audience/resource** phù hợp; **không mặc định Spring Security sẽ kiểm đúng audience của MCP Server chỉ vì chữ ký JWT hợp lệ**.
3. Chưa định nghĩa ánh xạ scope → quyền tool/resource.
4. Chưa kiểm tenant, order ownership hoặc điều kiện hủy đơn.
5. Chưa công bố OAuth Protected Resource Metadata và phản hồi `WWW-Authenticate` theo đặc tả.
6. Chưa xử lý đường ủy quyền/registration của MCP Client.
7. Chưa tính tới **Spring WebFlux**; WebFlux dùng `SecurityWebFilterChain`/`ServerHttpSecurity` chứ không phải `HttpSecurity`.
8. Chưa bảo vệ các endpoint HTTP khác nếu server triển khai route khác `/mcp`.
9. Chưa phản ánh các trường hợp cookie/session-based auth hoặc web browser; khi dùng cookie, thiết kế CSRF phải được xem xét nghiêm túc thay vì tắt tùy tiện.

**Cảnh báo về CSRF:** `csrf.disable()` trong ví dụ chỉ nằm trong filter chain dành cho endpoint MCP xác thực bằng Authorization header theo giả định. Không sao chép cấu hình này để tắt CSRF toàn ứng dụng web có cookie/session. Với một ứng dụng nhiều security chains, cần kiểm thứ tự chain và coverage để tránh để lộ endpoint.

### 9.2. Validate issuer, audience, scopes và thời hạn

Một access token chỉ được chấp nhận khi resource server xác minh đầy đủ điều kiện tương ứng với loại token:

```text
TLS connection established
  → bearer token present
  → token valid (signature/introspection, expiry, not-before)
  → issuer trusted
  → audience/resource == this MCP protected resource
  → scopes/authorities sufficient for operation
  → principal and tenant derived from validated security context
  → object-level permission checked by service
  → execute tool / read resource
```

Nếu backend chấp nhận **opaque token**, dùng cơ chế kiểm chứng/introspection được AS hỗ trợ, không cố parse theo cú pháp JWT. Nếu dùng JWT, cấu hình validator **issuer**, **audience** và claims liên quan theo AS thực tế; không chỉ xem phần payload tự decode mà chưa kiểm chữ ký.

### 9.3. Scope tại HTTP path không đủ cho MCP tools

Một MCP HTTP endpoint có thể nhận **nhiều phương thức MCP cùng qua `POST /mcp`**. Ví dụ hai tool:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "cancel_order",
    "arguments": { "orderId": "ORD-1001" }
  }
}
```

**Cả hai đều vào cùng HTTP route**. Vì vậy, chỉ viết `requestMatchers("/mcp").hasAuthority("SCOPE_mcp.tools.read")` không thể phân biệt thao tác đọc với thao tác hủy. Phải kiểm scope/quyền **trong dispatcher/handler hoặc service** dựa trên tool name thực tế, hành động và đối tượng dữ liệu.

Quy tắc ánh xạ minh họa:

| MCP method/tool | Scope tối thiểu | Kiểm nghiệp vụ bắt buộc |
| --- | --- | --- |
| `tools/list` | Có thể công bố theo quyền của caller. | Không đưa tools nhạy cảm cho principal ngoài phạm vi. |
| `tools/call(get_order_status)` | `mcp.tools.read`. | Caller được đọc `orderId` và tenant liên quan. |
| `tools/call(cancel_order)` | `mcp.tools.write` + quyền hủy. | Quyền hủy đúng đơn, trạng thái cho phép, xác nhận và idempotency. |
| `resources/read` cho chính sách nội bộ | `mcp.resources.read` hoặc policy tương đương. | URI đúng phạm vi, tài liệu đã được phép công bố. |
| `prompts/get` cho prompt đặc quyền | `mcp.prompts.read` hoặc policy tương đương. | Prompt trong allowlist của caller và data access nếu handler đọc dữ liệu. |

Tên scopes trên là **do ứng dụng minh họa định nghĩa**, không phải danh sách scopes bắt buộc của MCP.

## 10. Ví dụ Java: quyền tool và quyền đối tượng độc lập transport

Thay vì cố đọc header `Authorization` trong từng method `@Tool`, nên dùng **identity được hạ tầng bảo mật xác minh** rồi truyền nó đến service nghiệp vụ bằng một cơ chế an toàn theo request context.

### Port quyền nghiệp vụ

```java
package com.example.orders.security;

import java.util.Set;

public record VerifiedCaller(
        String subject,
        String tenantId,
        String clientId,
        Set<String> grantedScopes) {}

public interface OrderAccessRepository {
    boolean belongsToTenant(String orderId, String tenantId);
    boolean canCancel(String orderId);
}

public final class OrderToolAuthorization {

    private final OrderAccessRepository orders;

    public OrderToolAuthorization(OrderAccessRepository orders) {
        this.orders = orders;
    }

    public void requireRead(
            VerifiedCaller caller, String orderId) {

        requireIdentity(caller);
        requireOrderId(orderId);

        if (!caller.grantedScopes().contains("mcp.tools.read")
                || !orders.belongsToTenant(
                    orderId, caller.tenantId())) {
            throw new SecurityException(
                "Order is not accessible");
        }
    }

    public void requireCancel(
            VerifiedCaller caller, String orderId) {

        requireIdentity(caller);
        requireOrderId(orderId);

        if (!caller.grantedScopes().contains("mcp.tools.write")
                || !orders.belongsToTenant(
                    orderId, caller.tenantId())
                || !orders.canCancel(orderId)) {
            throw new SecurityException(
                "Order cancellation not permitted");
        }
    }

    private static void requireIdentity(VerifiedCaller caller) {
        if (caller == null
                || caller.subject() == null
                || caller.subject().isBlank()
                || caller.tenantId() == null
                || caller.tenantId().isBlank()
                || caller.grantedScopes() == null) {
            throw new SecurityException("Missing verified identity");
        }
    }

    private static void requireOrderId(String orderId) {
        if (orderId == null
                || !orderId.matches("ORD-[0-9]{1,12}")) {
            throw new IllegalArgumentException("Invalid orderId");
        }
    }
}
```

`VerifiedCaller` là **kiểu ứng dụng minh họa**, không phải class do Spring Security hoặc MCP Java SDK cung cấp. Nó phải được dựng từ **security context đã được chứng thực**, không từ trường `tenantId`/`clientId` mà model gửi trong `tools/call.arguments`.

### Vì sao vẫn cần kiểm mỗi lần thực thi?

Giả sử key/token cho phép gọi `get_order_status`, nhưng client gửi `orderId=ORD-9999` thuộc tenant khác. Regex và scope đều có thể hợp lệ, còn `orders.belongsToTenant` vẫn phải trả `false`. Điều kiện này mới ngăn truy cập chéo tenant.

Một mô hình tốt có thể tránh gọi sai tool trong phần lớn trường hợp, nhưng **không được dùng hành vi của mô hình làm cơ chế phân quyền**. Server phải kiểm ở tầng code ngay cả khi host chỉ công bố tool đọc.

### Đối với tool có tác động ghi

`cancel_order` còn cần:

- Kiểm quyền thao tác theo role và đối tượng.
- Kiểm trạng thái đơn cho phép hủy.
- Quy trình xác nhận của người dùng/nghiệp vụ nếu yêu cầu.
- Idempotency key/transaction hoặc API kiểm trạng thái để tránh hủy lặp.
- Audit actor, operation, outcome và thời điểm thực hiện.

Một bearer token có scope ghi **không tự thay thế bước xác nhận hành động**. Và nếu HTTP/SSE bị ngắt sau khi backend commit, client không nên retry mù tool ghi.

## 11. API key ở gateway: bảo vệ thế nào và không đánh lừa client

Nếu doanh nghiệp chưa chuyển được sang OAuth, có thể dùng API gateway kiểm `X-API-Key` trước khi chuyển tiếp MCP HTTP requests.

### Quy trình nội bộ đúng hơn một chuỗi if

```text
Request tới HTTPS /mcp
  → Gateway yêu cầu key trong header
  → Tìm keyId / kiểm hash bí mật theo chính sách
  → Kiểm key còn hiệu lực, owner và môi trường
  → Áp rate limit và nguồn mạng được phép
  → Gán service identity / scopes nội bộ tin cậy
  → MCP Server xác minh trusted gateway boundary
  → Handler kiểm quyền tool theo scopes
  → Service kiểm tenant và đối tượng
  → Trả MCP result hoặc lỗi phù hợp
```

**Không tin một header `X-Tenant-Id` do client tự gửi** nếu gateway chỉ kiểm API key nhưng không xác minh tenant. Nếu gateway truyền identity sang backend qua header nội bộ, cần bảo vệ đường truyền proxy→server (mTLS hoặc mạng được kiểm soát), xóa header giả mạo từ client và xác minh nguồn gateway. Một header có tên `X-Authenticated-User` vẫn là text nếu có thể được gửi trực tiếp từ bên ngoài.

### Những việc không nên làm

```text
# Sai: key nằm trong URL, dễ lộ qua log.
POST /mcp?apiKey=MY_STATIC_SECRET

# Sai: dùng chung key với quyền đọc và hủy đơn cho mọi host.
X-API-Key: COMPANY_WIDE_ADMIN_KEY

# Sai: tin tenant từ đối số do model tự tạo.
tools/call cancel_order {"orderId":"ORD-1001","tenantId":"finance"}

# Sai: gửi key tới bất kỳ URL nào do tool/resource/server đưa ra.
Authorization: Bearer <company-secret>  → unknown-host
```

Đây là **mẫu phản ví dụ**, không dùng các chuỗi giả định làm secret thật. Nếu key từng lộ trong repo, log hoặc URL, cần **thu hồi/rotate** thay vì chỉ xóa dòng log.

### Token passthrough là một rủi ro khác

Một ứng dụng có thể nhận access token từ người dùng dành cho **ứng dụng host**, rồi chuyển nguyên token đó cho MCP Server hoặc cho downstream API. Đây là **token passthrough** thiếu kiểm soát.

Tại sao nguy hiểm?

- Token có thể có **audience dành cho host**, không phải MCP Server.
- MCP Server có thể vô tình dùng token để gọi tài nguyên khác ngoài phạm vi thiết kế.
- Khó phân định bên nào chịu trách nhiệm về quyền và việc token được trao cho ai.
- Có thể vượt qua mô hình consent/ủy quyền của tài nguyên đích.

Nguyên tắc: **không coi “có bearer token” là có thể gửi token đó tới mọi nơi**. Nếu phải gọi downstream API khác, dùng token được cấp/trao đổi đúng audience và scopes, theo cơ chế được AS cho phép. MCP Server phải **từ chối token không dành cho mình**, không chuyển tiếp bừa token nhận được sang dịch vụ thứ ba.

## 12. STDIO, legacy SSE và Streamable HTTP có ranh giới khác nhau

### 12.1. STDIO giữa local client và server process

Một MCP Server chạy STDIO thường được host khởi chạy như process con; hai bên trao đổi JSON-RPC qua stdin/stdout. “Ai được chạy server?” phụ thuộc tài khoản hệ điều hành, executable đã duyệt, cấu hình môi trường và sandbox.

Các biện pháp:

- Chỉ chạy executable đã kiểm duyệt, không lấy command tùy ý từ LLM.
- Giới hạn quyền filesystem và network của process.
- Chỉ cấp secrets cần thiết, phạm vi ngắn, không chép mọi biến môi trường.
- Tránh log hoặc banner trên stdout làm hỏng MCP framing; dùng stderr cho log theo chính sách.
- Kiểm đường truy cập local resources, tools ghi dữ liệu và user/tenant context.
- Không mặc định process biết **người dùng cuối** đang trò chuyện nếu host phục vụ nhiều users.

**OAuth HTTP authorization không phải cơ chế bắt buộc cho pipe STDIO cục bộ.** Nhưng một STDIO server vẫn có thể tự gọi remote APIs; các API bên ngoài đó lại cần credential và policy tương ứng.

### 12.2. Legacy HTTP+SSE

Trong transport SSE cũ, client thường mở `GET /sse` để nhận event `endpoint` và POST JSON-RPC đến message URL được server công bố. Bảo vệ cần áp dụng cho **cả GET và POST**, giữ cùng security principal/session, tránh một stream của user A được dùng với POST của user B.

Một lỗi phổ biến:

```text
GET /sse              → đã xác thực
POST /message?...     → bị cấu hình permitAll()
```

Khi đó có thể xuất hiện đường gửi JSON-RPC không được kiểm quyền. Ngược lại, chỉ bảo vệ POST mà mở SSE tùy ý cũng có thể lộ nội dung server→client.

Không đồng nhất session ID của SSE với credential; URL message endpoint/session ID không có quyền thay thế OAuth token hoặc identity được xác thực.

### 12.3. Streamable HTTP

Với Streamable HTTP, client gửi các MCP messages qua endpoint HTTP được cấu hình, chẳng hạn `POST /mcp`; response có thể là JSON hoặc SSE tùy loại thông điệp và phiên bản. Kết nối có thể dùng **`Mcp-Session-Id`** và những header liên quan.

**Session ID không phải access token.** Việc một request có session header hợp lệ không có nghĩa nó đủ quyền gọi tool đọc/ghi hoặc đọc tài liệu. Cần xác thực **mỗi request HTTP** theo cách đã thiết kế, đồng thời kiểm session binding với principal thích hợp và chống sử dụng chéo phiên.

Cần có TLS, bảo vệ Origin/DNS rebinding phù hợp môi trường, giới hạn request body và xử lý CORS/CSRF khi browser tham gia. CORS **không phải authorization**; header Origin cũng không thay token validation.

## 13. Chọn API key hay OAuth: ma trận quyết định

| Tiêu chí | API key nội bộ có kiểm soát | Ủy quyền HTTP dựa trên OAuth theo MCP |
| --- | --- | --- |
| Nhóm client | Ít service nội bộ, đăng ký cố định. | Nhiều ứng dụng/host, có thể có client bên thứ ba. |
| Identity | Thường là **ứng dụng/service**, có thể key theo client. | Client identity và, khi phù hợp, user/resource owner hoặc workload identity. |
| Credential | Chuỗi bí mật riêng do tổ chức phát hành. | Access token được AS cấp theo grant và phạm vi phù hợp. |
| Discovery | Thỏa thuận riêng về header/key issuer. | Metadata về protected resource và AS theo chuẩn liên quan. |
| Token/Key lifecycle | Phải tự xây rotate/revoke/expiry. | Hệ thống OAuth/AS cung cấp cơ chế vòng đời token và chính sách cấp quyền. |
| Phân quyền theo resource | Phải tự thiết kế; key có thể quá rộng. | Scope/resource binding hỗ trợ; vẫn cần object-level checks. |
| Tương tác với MCP clients chuẩn | Cần client hỗ trợ extension riêng. | Hướng đến interoperability theo phiên bản MCP authorization tương ứng. |
| Multi-tenant và user consent | Khó nếu dùng key chung. | Hỗ trợ mô hình ủy quyền rõ hơn tùy flow và identity provider. |
| Công sức triển khai | Bắt đầu nhanh nhưng chi phí vận hành key tăng dần. | Cần AS, metadata, token validation, client onboarding và kiểm thử. |
| Rủi ro lộ credential | Key tĩnh sống lâu, có thể lan rộng. | Token có thời hạn/scope; vẫn phải chống lộ và token passthrough. |
| Per-tool và per-order auth | **Bắt buộc** ở server. | **Cũng bắt buộc** ở server. |

### Khi nào nên ưu tiên chuyển đổi?

Nên đánh giá triển khai OAuth-based MCP authorization khi xuất hiện ít nhất một điều kiện:

- Có nhiều host hoặc khách hàng dùng MCP Server, cần onboarding/thu hồi riêng.
- Có luồng nhân viên/người dùng cuối mà hành động phải gắn với danh tính cá nhân.
- Có tools tác động ghi hoặc dữ liệu tài chính/nhân sự/khách hàng.
- Cần cấp quyền **theo scope/resource**, thời hạn và quy trình consent rõ ràng.
- Muốn MCP Client của các nhà phát triển khác kết nối bằng cơ chế tiêu chuẩn.
- API key hiện được dùng chung, khó audit và khó rotate không gián đoạn.
- Kiểm toán an ninh yêu cầu audience validation, least privilege và phân tách AS/resource server.

Không nên **đổi sang OAuth chỉ vì tên tiêu chuẩn** rồi vẫn cấp một token toàn quyền cho mọi user, không kiểm audience hoặc bỏ qua object-level policy. Chất lượng thiết kế và vận hành quyết định mức an toàn.

## 14. Lộ trình chuyển từ API key riêng sang ủy quyền MCP chuẩn

Một cuộc chuyển đổi an toàn nên thực hiện theo từng chặng, tránh vừa đổi transport vừa đổi giao thức bảo mật rồi không biết lỗi nằm ở đâu.

```mermaid
flowchart TD
    A["Kiểm kê API keys, clients, scopes,<br/>endpoints và tool permissions"] --> B["Thiết kế resource URI / AS /<br/>scope và audience policy"]
    B --> C["Cấu hình AS và protected resource metadata"]
    C --> D["MCP Server kiểm OAuth token +<br/>per-tool / per-object authorization"]
    D --> E["MCP Client hỗ trợ discovery,<br/>onboarding và token lifecycle"]
    E --> F["Integration tests: valid/invalid<br/>token, scope, tenant, revoke"]
    F --> G["Triển khai song song có phạm vi,<br/>theo dõi và chuyển từng client"]
    G --> H["Thu hồi API keys cũ,<br/>xóa compatibility path"]
```

### Chặng 1 — Kiểm kê và thu hẹp nguy cơ hiện tại

Liệt kê từng API key, client owner, server URL, scopes hiện có, nơi lưu bí mật, lần sử dụng, môi trường và quy trình thu hồi. Nếu đang dùng key chung, **ưu tiên phân tách key theo client** để giảm tác động khi một credential bị lộ, ngay cả trước khi hệ thống OAuth hoàn tất.

### Chặng 2 — Định nghĩa phạm vi quyền

Ví dụ:

```text
Protected resource:
  https://mcp.orders.example/mcp

Scopes do ứng dụng định nghĩa:
  mcp.tools.read
  mcp.tools.write
  mcp.resources.read

Object policy:
  orderId phải thuộc tenant/principal
  cancel_order cần thêm quyền hủy và kiểm trạng thái
```

Scope đơn giản có thể áp cho nhiều tools; hệ thống cần cấu trúc chi tiết hơn nếu quyền mỗi tool khác nhau. Không trộn tên tool, scope và tên môi trường một cách tùy tiện; duy trì registry quyền nhất quán và kiểm toán được.

### Chặng 3 — Thiết lập authorization server và resource metadata

Chọn AS hỗ trợ flow phù hợp, kiểm yêu cầu PKCE, client registration, discovery, token lifetime và cách biểu diễn resource/audience theo đặc tả MCP đang dùng. MCP Server phải công bố protected resource metadata và kiểm issuer/audience/scopes đúng.

### Chặng 4 — Tích hợp Spring AI MCP Client

Đảm bảo SDK/starter đang dùng hỗ trợ luồng authorization cần thiết. Nếu SDK không có cơ chế OAuth phù hợp, cần nâng cấp hoặc dùng adapter tin cậy và test đầy đủ; không tự gửi `X-API-Key` rồi gán nhãn OAuth.

Client cần:

- Lưu/luân chuyển token bằng cơ chế an toàn.
- Không đưa access token vào query string hoặc prompt của mô hình.
- Không chuyển token giữa MCP Servers khác audience.
- Xử lý 401/403 và reauthorization theo policy.
- Giữ session/transport lifecycle tách biệt token lifetime.

### Chặng 5 — Chuyển đổi từng client, không giữ cửa hậu lâu dài

Trong thời gian chuyển tiếp, có thể phải hỗ trợ API key và OAuth song song. Khi đó:

- Tách rõ **security schemes** và policy của từng client.
- Không để API key legacy trở thành đường **bypass scopes** của OAuth.
- Theo dõi clients còn dùng key cũ để có kế hoạch thu hồi.
- Kiểm các tool nhạy cảm qua cả hai đường xác thực.
- Ghi thời hạn ngừng cơ chế key cũ theo quyết định vận hành.

Không dùng `permitAll()` tạm thời cho `/mcp` để “tránh lỗi khi cutover” vì có thể mở toàn bộ JSON-RPC endpoint.

## 15. Lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| MCP Client chuẩn yêu cầu đăng nhập nhưng server chỉ biết `X-API-Key`. | Server chưa hỗ trợ OAuth metadata/authorization flow cần thiết. | Xác định đây là private extension và cần adapter hay nâng cấp server. |
| Token ký hợp lệ nhưng nhận 401. | Sai issuer, audience, hết hạn, khóa ký hoặc resource. | Kiểm validation và intended resource, không nới kiểm issuer/audience. |
| Token đúng nhưng `cancel_order` bị 403. | Thiếu scope/role hoặc không đủ quyền trên đơn. | Phân biệt scope policy với object-level authorization. |
| `tools/list` thành công nhưng `tools/call` bị từ chối. | Catalog công bố rộng hơn quyền thực thi hoặc input không đúng. | Kiểm per-tool policy, JSON Schema và principal. |
| Một user đọc được đơn tenant khác. | Service tin `tenantId` trong arguments hoặc chỉ kiểm scope. | Lấy tenant từ identity đáng tin và kiểm ownership. |
| Client chuyển token của server A tới server B. | Token passthrough và thiếu audience binding. | Kiểm resource indicator, aud và client token cache key. |
| Key bị lộ trong log. | Credential đặt trong query/URL hoặc log mọi headers. | Thu hồi key, che log, đổi cách truyền và rotation. |
| Spring Boot báo 401 cho mọi token JWT. | Chưa cấu hình issuer/JWK/decoder hoặc filter chain sai. | Kiểm security configuration, JWT validator và endpoint match. |
| WebFlux server không áp cấu hình Servlet. | Dùng `SecurityFilterChain` thay vì `SecurityWebFilterChain`. | Chọn đúng stack Spring. |
| POST `/mcp` được bảo vệ, GET SSE lại mở. | Rule bảo mật chỉ match một HTTP method/route. | Audit toàn bộ transport endpoints. |
| Cấu hình CSRF khiến POST JSON bị 403. | Dùng security setup dành cho cookie web trên bearer API. | Thiết kế CSRF theo auth thực tế, không vô hiệu hóa toàn site bừa bãi. |
| Session còn nhưng token đã hết hạn. | Coi MCP session là authentication credential. | Validate token mỗi request và kiểm session binding. |
| Reverse proxy thêm `X-Authenticated-User` rồi backend tin vô điều kiện. | Header từ client có thể giả mạo hoặc trust boundary hở. | Strip user headers, xác thực gateway/mTLS và trusted principal mapping. |
| 401 bị frontend tự retry liên tục. | Sai grant/token hoặc client không xử lý authorization. | Giới hạn retry, phân biệt reauthorize và lỗi cấu hình. |
| Client đổi API key khi thấy lỗi 403. | Hiểu thiếu quyền nghiệp vụ thành sai credential. | Kiểm audit tool operation, scope, tenant và đối tượng. |

### Không “sửa lỗi” bằng cách nới toàn bộ quyền

Khi gặp 401/403, đôi lúc nhóm phát triển đổi:

```text
authenticated() → permitAll()
requiredScope   → mọi scope
audience check  → bỏ
tenant check    → bỏ
```

Đây là cách che giấu lỗi nhưng phá ranh giới bảo mật. Hướng đúng là xác định **lỗi lớp nào**: credential, AS discovery, token validation, scope, request session, tool input hay object policy.

## 16. Ma trận kiểm thử API key và OAuth HTTP

Cần kiểm thử cả **khả năng kết nối MCP** lẫn **bảo mật của thao tác**. Một request `initialize` thành công không đủ chứng minh `cancel_order` an toàn.

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu credential | POST `/mcp` không có token/key. | Trả 401 phù hợp cơ chế đang bảo vệ; không dispatch tool. |
| API key sai | `X-API-Key` không tồn tại hoặc đã revoke. | Từ chối, không log raw key. |
| API key client A | Key chỉ có quyền đọc. | `get_order_status` được phép theo object; `cancel_order` bị từ chối. |
| API key bị thu hồi | Key từng hợp lệ nhưng bị revoke. | Không tiếp tục dùng được, kể cả session còn tồn tại. |
| Bearer token hợp lệ | Đúng issuer, audience, expiry và scopes. | Vượt xác thực HTTP, vẫn phải kiểm quyền nghiệp vụ. |
| Token hết hạn | `exp` trước thời điểm hiện tại. | Từ chối; không lấy session ID làm ngoại lệ. |
| Token issuer sai | Token từ AS không tin cậy. | Từ chối dù format là JWT. |
| Token audience sai | Token dành cho billing được gửi orders MCP. | Từ chối; ngăn token passthrough. |
| Token scope thiếu | Caller chỉ có `mcp.tools.read`, gọi tool ghi. | 403/lỗi quyền thích hợp; không thay đổi trạng thái đơn. |
| Token signature sai | JWT bị sửa hoặc ký bằng key lạ. | Từ chối trước khi handler thực thi. |
| Opaque token không hợp lệ | AS introspection xác nhận inactive. | Từ chối; không parse opaque token như JWT. |
| Metadata discovery | Client tìm protected resource metadata. | Có resource, AS hợp lệ, URL HTTPS đáng tin. |
| AS discovery | Metadata issuer/endpoints. | Issuer nhất quán, endpoints được kiểm theo policy. |
| Resource indicator | Client xin token cho resource A. | Token dùng tại A, không dùng được tại B. |
| Đọc đơn khác tenant | Token đọc hợp lệ nhưng `orderId` thuộc tenant khác. | Từ chối tại service, không lộ thông tin tồn tại nếu policy yêu cầu. |
| Trùng session/identity | Sử dụng session của user A với token user B. | Không ghép chéo phiên, kiểm liên kết principal. |
| Legacy SSE GET và POST | Một endpoint thiếu credential. | Cả hai chiều bảo vệ đúng; không có lối bypass. |
| Header spoofing | Client gửi `X-Authenticated-User: admin`. | Không tin nếu gateway chưa xác thực/ghi đè theo boundary an toàn. |
| Browser Origin không hợp lệ | Request từ origin trái policy. | Chặn khi phù hợp; không coi CORS là authorization. |
| Tool input lỗi | `orderId` sai schema hoặc ngoài format. | Validation error, không tới database ghi dữ liệu. |
| Tool ghi sau mất kết nối | Đã commit nhưng response bị mất. | Không retry mù; kiểm idempotency/trạng thái. |
| Audit và rotate | Key/token thay đổi hoặc bị từ chối. | Có trace/source/status, không chứa secrets/PII không cần thiết. |

### Given/When/Then tích hợp

```text
Given: MCP Server orders được cấu hình như OAuth protected resource
And:   MCP Client đã tìm được protected resource / AS metadata

When:  client dùng access token đúng issuer, audience và scope đọc
And:   gửi tools/call get_order_status(orderId=ORD-1001)
Then:  server xác thực bearer token
And:   service kiểm quyền trên ORD-1001 theo tenant/principal
And:   nếu hợp lệ, chỉ trả dữ liệu được phép đọc

When:  client dùng token dành cho MCP Server billing
Then:  orders server từ chối vì token sai audience
And:   không thực thi get_order_status

When:  caller chỉ có scope đọc gọi cancel_order
Then:  server từ chối trước khi thay đổi đơn hàng

When:  một API key legacy đã bị revoke còn nằm trong client config
Then:  gateway từ chối request và không cấp quyền qua session cũ

When:  client không đủ quyền đọc ORD-1001
Then:  không có dữ liệu đơn hàng bị lộ
And:   ChatClient không tự bịa rằng đã tra cứu thành công
```

Nên thực hiện **unit test** validator và service policy, **HTTP integration test** cho Spring Security/gateway, và **MCP client test** cho `initialize`, `tools/list`, `tools/call` qua đúng transport. Khi có LLM, test hành vi mô hình là bổ sung, **không thay thế kiểm thử quyền ở server**.

## 17. Bài tập thực hành: nâng cấp MCP Server đơn hàng

Một đội phát triển đang vận hành:

```text
Spring AI Host A     ┐
Spring AI Host B     ├── HTTPS /mcp → orders MCP Server
Support Web App      ┘             → OrderService
          X-API-Key: COMPANY_SHARED_KEY
```

MCP Server cung cấp các tools:

- `get_order_status(orderId)`: chỉ đọc.
- `list_order_items(orderId)`: chỉ đọc, có thể chứa dữ liệu riêng tư.
- `cancel_order(orderId)`: ghi dữ liệu, cần quyền/điều kiện.
- `approve_refund(orderId, amount)`: tác động tài chính, cần quyền cao và xác nhận riêng.

**Yêu cầu bài làm:**

1. Chỉ ra ít nhất **năm rủi ro** khi dùng một key chung, nhất là khi phục vụ nhiều người dùng và nhiều tenant.
2. Đề xuất phương án giảm thiểu ngay cả khi chưa có OAuth: key riêng từng client, rotation, audit, quota, TLS, giới hạn nguồn và policy theo tool.
3. Vẽ kiến trúc có **MCP Client, protected resource, authorization server, OrderService**, không đặt trách nhiệm token issuance vào `@Tool`.
4. Mô tả flow discovery/authorization của một client OAuth có người dùng, gồm protected resource metadata, AS metadata, PKCE và token dành cho resource.
5. Tạo mẫu request `tools/call` với `Authorization: Bearer <token>`; nêu vì sao token của `billing` không được phép gọi `orders`.
6. Thiết kế hai scopes đọc/ghi và thêm quyền nghiệp vụ theo tenant/đơn; giải thích vì sao `approve_refund` cần hơn một scope chung.
7. Phác thảo cấu hình Spring Security resource server và vị trí thực hiện **audience validator** cùng **per-object checks**.
8. Lập chiến lược chuyển đổi từng host không để API key cũ đi vòng scope mới.
9. Viết ít nhất **tám integration tests**: thiếu token, token hết hạn, audience sai, scope thiếu, tenant khác, key revoke, route SSE phụ chưa bảo vệ và thao tác ghi retry.
10. Giải thích cách host tiếp tục giới hạn `ChatClient` chỉ nhìn thấy những tools đã được phê duyệt, dù MCP Server vẫn kiểm quyền khi thực thi.

**Tiêu chí đạt:** phân biệt được API key private extension với OAuth-based MCP HTTP authorization, bảo vệ đúng transport, không token passthrough, kiểm token đúng issuer/audience/scope, per-tool và per-object policy hoạt động và có lộ trình thu hồi khóa dùng chung.

## Ghi nhớ

**API key nội bộ có thể xác thực một service trong hệ thống đóng nếu được quản lý cẩn thận, nhưng tự nó không phải hợp đồng ủy quyền HTTP dựa trên OAuth của MCP.** Khi mở rộng nhiều MCP Clients, người dùng, tenant hoặc tool có tác động ghi, cần xem xét **protected resource metadata, authorization server discovery, token issuance, PKCE/grant phù hợp, resource indicator/audience và scopes**, đồng thời bảo vệ HTTP transport bằng TLS và token validation đúng. Dù dùng API key hay OAuth, **MCP Server/service vẫn phải kiểm quyền từng tool và từng đối tượng**; tên tool, request arguments, session ID hoặc mô hình AI không thể thay thế principal đã xác thực. Không dùng token cho sai resource, không lộ key trong URL/log, không nới quyền để che lỗi tích hợp và không retry mù thao tác ghi.
