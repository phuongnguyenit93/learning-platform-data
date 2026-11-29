# Kết nối tới server Streamable HTTP với endpoint phù hợp

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng AI truy cập công cụ, tài nguyên và prompt thông qua **Model Context Protocol (MCP)**. Một MCP Client có thể tìm thấy tool của Server rồi cấp những tool thích hợp cho `ChatClient`; nhưng điều đó chỉ xảy ra khi Client kết nối đúng **transport**, đúng **endpoint**, hoàn tất `initialize` và duy trì phiên theo hợp đồng.

Bài này thuộc chương **Xây dựng MCP Client và quản lý vòng đời**. Trọng tâm là kết nối từ MCP Client tới **MCP Server qua Streamable HTTP**, tránh nhầm URL trang web/health check với MCP endpoint, tránh kết nối nhầm HTTP+SSE legacy và xử lý chính xác xác thực, session, luồng SSE tùy chọn, timeout, reconnect và đóng Client.

> **Quy ước phiên bản:** ví dụ giao thức dùng `protocolVersion: "2025-03-26"` để minh họa Streamable HTTP. Khi thực hành, phải chọn phiên bản MCP mà MCP Java SDK và Server **cùng hỗ trợ**; các header bắt buộc, cách quản lý session và API của Spring AI Starter có thể khác theo phiên bản. Các đường dẫn như `/mcp` và cổng `8080` dưới đây là **giả định của bài lab**, không phải giá trị mặc định của mọi Starter.

## 1. Mục tiêu cần đạt

Sau bài học, người học có thể:

1. Xác định **địa chỉ đầy đủ của MCP endpoint** từ cấu hình Server/gateway, không suy ra chỉ từ hostname hoặc port.
2. Phân biệt **Streamable HTTP** với **HTTP+SSE đời cũ** và tránh dùng sai kiểu MCP Client.
3. Thực hiện hoặc quan sát handshake `initialize`, `notifications/initialized` và kiểm tra `capabilities`.
4. Hiểu cách Client gửi JSON-RPC qua HTTP POST, nhận response JSON hoặc SSE, và xử lý GET SSE khi Server hỗ trợ.
5. Sử dụng session ID, protocol version và xác thực đúng theo **phiên đã được thương lượng**.
6. Kết nối MCP Client với Spring AI `ChatClient`, xác minh tool đã được chuyển qua adapter và thực sự được gọi.
7. Chẩn đoán lỗi endpoint, sai path, reverse proxy, TLS, HTTP status, session hết hạn, lỗi giao thức và lỗi tool nghiệp vụ.
8. Đóng kết nối, làm sạch tài nguyên và thử kết nối lại mà không tạo tác động phụ trùng.

Ví dụ xuyên suốt là một MCP Server nghiệp vụ giả lập `orders-mcp` công bố `lookup_order_status`, resource chính sách giao hàng và prompt `delivery_update`. Mọi mã đơn, máy chủ, token và response minh họa đều là **dữ liệu kiểm thử**.

## 2. Xác định đúng loại endpoint trước khi cấu hình Client

### 2.1. Đừng nhầm base URL với MCP endpoint

Giả sử ứng dụng Spring Boot MCP Server đang nghe trên `localhost:8080`. Có nhiều URL cùng thuộc Server nhưng phục vụ mục đích khác nhau:

| Địa chỉ | Vai trò giả định | Có nên dùng làm MCP endpoint? |
| --- | --- | --- |
| `http://localhost:8080` | Origin/base URL của ứng dụng | **Chưa chắc**; không có thông tin path MCP |
| `http://localhost:8080/actuator/health` | Health check HTTP | **Không**; không xử lý JSON-RPC MCP |
| `http://localhost:8080/api/orders` | REST API nghiệp vụ | **Không**; không phải MCP transport |
| `http://localhost:8080/sse` | Endpoint SSE của transport MCP legacy, nếu được cấu hình | **Không dùng** cho Streamable HTTP Client |
| `http://localhost:8080/messages` | Endpoint gửi message của legacy, nếu có | **Không dùng** cho Streamable HTTP Client |
| `http://localhost:8080/mcp` | **Giả sử** Server đã đăng ký Streamable HTTP MCP endpoint tại đây | **Có**, sau khi xác minh cấu hình thật |

**Endpoint phù hợp là URL mà Server/transport thực sự đăng ký để nhận MCP messages.** Không phải cứ một URL trả HTTP `200` là MCP Client có thể `initialize` thành công.

Khi tài liệu một thư viện nói “server URL”, cần xác định nó chờ **base URL** hay **full MCP URL**. Một API transport có thể nhận base URL và một tùy chọn path `/mcp` riêng; API khác nhận cả URL đầy đủ. Nếu truyền `http://localhost:8080/mcp` cho constructor vốn tự nối thêm `/mcp`, request có thể đi sai thành `/mcp/mcp`.

### 2.2. Điểm cần kiểm tra trong môi trường triển khai

```mermaid
flowchart LR
    C["MCP Client<br/>Spring AI / Java SDK"] -->|POST /mcp| G["Gateway / Ingress<br/>TLS, auth, prefix"]
    G -->|Chuyển đúng path| S["MCP Server<br/>Streamable HTTP handler"]
    S --> T["Tools · Resources · Prompts"]
    C -.->|Sai /sse, /actuator/health| X["Không phải endpoint MCP"]
```

Trước khi cấu hình Client, thu thập bảy thông tin:

1. **Scheme:** `http` cho lab cục bộ hoặc `https` ở môi trường được bảo vệ phù hợp.
2. **Host:** DNS/IP mà **Client thực sự truy cập được**, không chỉ host dùng trong log Server.
3. **Port:** cổng public của gateway hoặc cổng Server trực tiếp.
4. **Path MCP:** đường dẫn do server transport công bố/cấu hình, ví dụ `/mcp`.
5. **Base path của reverse proxy:** gateway có thêm `/ai-tools` hoặc strip prefix hay không.
6. **Authentication:** Bearer token, mTLS hoặc chính sách hiện hành; Client phải có quyền vào endpoint và quyền gọi tool.
7. **Phiên bản:** Starter/SDK và phiên bản MCP giao thức được hỗ trợ.

Đối với Docker, `localhost` **bên trong container Client** trỏ tới chính container đó, không nhất thiết trỏ tới container MCP Server hoặc host. Trong Kubernetes, dùng service DNS hoặc route phù hợp. Một Server bind vào `127.0.0.1` chỉ được truy cập từ namespace mạng tương ứng; đổi URL Client không tự làm Server sẵn sàng trên mạng.

### 2.3. Ví dụ path sau reverse proxy

Giả sử Server nội bộ nhận `POST /mcp` tại `http://orders-mcp:8080/mcp` và gateway công bố:

```text
https://gateway.example.internal/ai-tools/orders/mcp
```

Đây mới là URL Client bên ngoài cần sử dụng **nếu gateway đã route/strip prefix chính xác**. Đừng ghép đường dẫn theo phỏng đoán:

```text
Client public URL:     /ai-tools/orders/mcp
Gateway route:        /ai-tools/orders/*  -> orders-mcp:8080/*
Upstream MCP URL:     /mcp
```

Nếu gateway **không strip prefix**, upstream có thể nhận `/ai-tools/orders/mcp` và trả `404`. Nếu SDK tự thêm `/mcp`, kết quả có thể thành `/ai-tools/orders/mcp/mcp`. Hãy quan sát request path **thực sự đến Server** trước khi sửa cấu hình.

## 3. Streamable HTTP khác HTTP+SSE legacy thế nào?

Cả hai transport cùng dùng HTTP và có thể dùng Server-Sent Events (SSE), nhưng **đường đi message khác nhau**.

| Đặc điểm | HTTP+SSE legacy | Streamable HTTP |
| --- | --- | --- |
| Điểm khởi đầu phổ biến | Client mở GET tới endpoint SSE | Client gửi POST `initialize` tới MCP endpoint |
| Chỗ Client gửi JSON-RPC | Endpoint gửi message riêng, được thông báo trên SSE trong mô hình legacy | **POST tới MCP endpoint** |
| Chỗ Server trả JSON-RPC response | Qua SSE legacy đã mở | HTTP JSON response hoặc SSE response khi phù hợp |
| GET SSE | Phần quan trọng của mô hình legacy | Có thể được hỗ trợ, **không mặc định bắt buộc** |
| Session | Theo cách phiên bản và legacy transport quản lý | Có thể có `Mcp-Session-Id` theo version/Server |
| Khả năng dùng với Client khác transport | Không tự tương thích | Không tự tương thích |

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant L as Server HTTP+SSE legacy
    participant N as Server Streamable HTTP
    rect rgb(245,245,245)
    Note over C,L: Legacy
    C->>L: GET /sse
    L-->>C: SSE endpoint: /messages?... 
    C->>L: POST /messages (tools/list)
    L-->>C: Kết quả qua luồng SSE
    end
    rect rgb(235,245,255)
    Note over C,N: Streamable HTTP
    C->>N: POST /mcp (initialize)
    N-->>C: JSON hoặc SSE response
    C->>N: POST /mcp (tools/list)
    N-->>C: JSON hoặc SSE response
    end
```

Nếu Client chỉ hỗ trợ HTTP+SSE và Server chỉ mở Streamable HTTP, **đổi chuỗi URL đơn thuần không đủ**. Phải chọn đúng transport implementation, dùng SDK tương thích hoặc đưa Server qua adapter được kiểm thử.

## 4. Trình tự kết nối MCP Client qua Streamable HTTP

Một phiên kết nối đủ điều kiện để gọi tool gồm các bước: **khởi tạo transport → initialize → initialized notification → khám phá capability/tool → gọi nghiệp vụ**.

```mermaid
sequenceDiagram
    participant App as Spring AI Host
    participant Client as MCP Client
    participant HTTP as HTTP MCP Transport
    participant Server as MCP Server
    App->>Client: Tạo client từ endpoint/auth đã xác minh
    Client->>HTTP: initialize
    HTTP->>Server: POST /mcp (JSON-RPC initialize)
    Server-->>HTTP: result: protocolVersion + capabilities
    HTTP-->>Client: initialize result + session metadata nếu có
    Client->>HTTP: notifications/initialized
    HTTP->>Server: POST /mcp (notification)
    Client->>HTTP: tools/list
    HTTP->>Server: POST /mcp
    Server-->>HTTP: Danh sách tools
    HTTP-->>Client: Tool metadata
    Client-->>App: Cung cấp tools cho host
    App->>Client: tools/call
    Client->>HTTP: POST /mcp
    HTTP->>Server: Thực thi tool theo quyền
    Server-->>HTTP: JSON-RPC result
    HTTP-->>Client: CallToolResult
    Client-->>App: Kết quả
```

### Bước 1 — Gửi initialize

Ví dụ raw HTTP request đến MCP endpoint giả định:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "orders-client-lab",
      "version": "1.0.0"
    }
  }
}
```

Điểm quan trọng:

- `Content-Type: application/json` mô tả body JSON-RPC gửi bằng POST.
- `Accept: application/json, text/event-stream` cho phép Client nhận response theo các định dạng được transport cho phép.
- `protocolVersion` phải là phiên bản Client hỗ trợ; Server phản hồi phiên bản giao thức được sử dụng theo quy tắc thương lượng.
- `clientInfo` cho biết tên/phiên bản ứng dụng Client; không phải thông tin xác thực.
- Nếu Server yêu cầu auth, bổ sung header hợp lệ do tầng host cung cấp; không nhúng token thật vào tài liệu, log hoặc prompt.

### Bước 2 — Đọc initialize result và capability

Response minh họa khi Server trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: lab-session-opaque-123

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {},
      "resources": {},
      "prompts": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

Đây là **ví dụ**, không phải transcript đã thực thi. `Mcp-Session-Id` là header **tùy việc Server cấp session**; không phải mọi response initialize đều có header này.

Client cần ghi lại:

1. `protocolVersion` được Server trả và được Client chấp nhận.
2. `capabilities` thực tế: có tools/resources/prompts hay chỉ một tập con.
3. Session ID nếu được cấp, giữ riêng với ngữ cảnh auth và không công bố công khai.
4. Endpoint và transport đã kết nối thành công.

Nếu Server trả phiên bản Client **không hỗ trợ**, Client không nên đoán rằng mọi phương thức vẫn tương thích. Cần xử lý theo quy tắc negotiation của phiên bản giao thức hoặc dừng với lỗi có chẩn đoán.

### Bước 3 — Gửi `notifications/initialized`

Sau khi initialize hoàn tất, Client gửi thông báo:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Đây là JSON-RPC **notification không có `id`**. Nó không được xử lý như một request phải có JSON-RPC response. Khi gửi qua Streamable HTTP, Server có thể chỉ xác nhận HTTP theo hợp đồng transport.

Nếu Server đã cấp session ID thì những yêu cầu tiếp theo phải mang header session phù hợp. Khi phiên bản yêu cầu header `MCP-Protocol-Version`, Client gửi **giá trị đã thương lượng**, không lấy một hằng số tùy tiện từ ví dụ.

### Bước 4 — Kiểm tra `tools/list` trước khi tích hợp LLM

Ví dụ request:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: lab-session-opaque-123
MCP-Protocol-Version: 2025-03-26

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

**Lưu ý:** những header session/protocol trong mẫu là minh họa cho trường hợp phiên và phiên bản có dùng chúng. Không gửi một session ID tự bịa, không thêm header mà Server/phiên bản không hiểu; hãy để transport của MCP Java SDK tạo và quản lý header theo đặc tả.

Ví dụ response nghiệp vụ:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Tra cứu trạng thái đơn hàng trong phạm vi được phép",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string", "minLength": 1}
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Nếu `tools/list` được phân trang trong phiên bản/implementation đang dùng, Client cần lấy đủ trang thay vì coi trang đầu là danh mục đầy đủ. Nếu Server chỉ công bố `tools`, đừng tự gọi `resources/list` hoặc `prompts/list` rồi đánh dấu Server lỗi vì không triển khai capability không bắt buộc.

### Bước 5 — Gọi một tool thực tế

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

Một `CallToolResult` hợp lệ có thể chứa:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

Đây mới là bằng chứng Server đã xử lý lời gọi MCP qua endpoint đang kiểm tra. **`initialize` thành công chưa chứng minh tool handler hoạt động**, còn việc model trả đúng trạng thái chưa chứng minh nó đã gọi MCP.

## 5. Session ID, protocol header và vòng đời HTTP

Với Streamable HTTP, cần phân biệt ba phạm trù:

| Thành phần | Công dụng | Không có nghĩa là |
| --- | --- | --- |
| **HTTP connection** | Một request/response hoặc luồng SSE cụ thể | Toàn bộ vòng đời MCP Client |
| **MCP session** | Ngữ cảnh phiên nếu Server quản lý session | Danh tính người dùng hoặc quyền truy cập |
| **MCP protocol version** | Hợp đồng method, message và capability đã thỏa thuận | Version của Spring AI/MCP Java SDK hoặc URL endpoint |

### 5.1. Session ID có thể có hoặc không

Tùy phiên bản và chế độ Server, response initialize có thể cung cấp header `Mcp-Session-Id`. Trong trường hợp đó, Client cần giữ và gửi lại header này trên các request tiếp theo theo quy tắc phiên của Server. Không **tự tạo** session ID hoặc dùng ID từ phiên trước sau khi Server đã vô hiệu hóa nó.

Nếu Server không cấp session, đừng tự suy ra một Session ID từ cookie, IP hoặc tên Client. Hãy áp dụng đúng chế độ stateless/stateful mà phiên bản transport và Server đã triển khai.

### 5.2. Session hết hạn là gì?

Khi Server báo session không hợp lệ/hết hạn theo quy tắc của transport, Client cần **tái khởi tạo** thay vì gửi lại request với ID cũ vô hạn. Một số phiên bản dùng HTTP `404` để báo session không còn được Server nhận biết; tuy nhiên **mọi HTTP 404 đều phải được điều tra theo ngữ cảnh**:

- `404` vì route `/mcp` chưa được đăng ký là lỗi endpoint.
- `404` khi route tồn tại nhưng session ID không hợp lệ là lỗi phiên.
- `404` do gateway rewrite sai path cũng là lỗi định tuyến, không phải session.

Cần xem log route/handler và header có thể chia sẻ an toàn để phân loại.

### 5.3. Dùng đúng `MCP-Protocol-Version`

Một số phiên bản Streamable HTTP quy định Client mang header `MCP-Protocol-Version` ở các request sau initialize. Nội dung header phải phản ánh phiên bản đã thương lượng, không phải phiên bản Spring Boot hoặc version số của API ứng dụng.

Không nên đặt header này vào một filter tùy biến với giá trị hardcode trong khi MCP Java SDK đã tự quản lý. Cách an toàn là để SDK triển khai yêu cầu của version, chỉ thêm cơ chế kiểm tra/quan sát không tiết lộ thông tin nhạy cảm.

### 5.4. Kết thúc phiên

Khi ứng dụng không còn cần MCP Client:

1. Ngừng phát tool calls mới.
2. Chờ hoặc hủy các request in-flight theo deadline và bản chất nghiệp vụ.
3. Sử dụng API đóng MCP Client/transport của phiên bản SDK đang dùng.
4. Nếu session và Server hỗ trợ phương thức kết thúc phiên HTTP phù hợp, để SDK làm theo contract; một số Server có thể không hỗ trợ yêu cầu DELETE để kết thúc session.
5. Đóng connection pool, thread và tài nguyên do **ứng dụng tự sở hữu** nếu không được SDK/Spring tự quản lý.

**Đóng một kết nối TCP hoặc SSE stream không tự đồng nghĩa MCP session trên Server đã bị xóa.** Ngược lại, session hết hạn không đồng nghĩa toàn bộ ứng dụng Server bị tắt.

## 6. Nhận JSON hay SSE: đừng tự giả định một dạng response

Một Streamable HTTP Server có thể trả MCP request bằng HTTP JSON response hoặc SSE response phù hợp phiên bản/transport. Dù cùng gọi `tools/call`, hai triển khai Server có thể chọn đường phản hồi khác nhau.

### JSON response

```text
POST /mcp
  Content-Type: application/json
  Accept: application/json, text/event-stream
<- HTTP 200 application/json
<- {"jsonrpc":"2.0","id":3,"result":{...}}
```

### SSE response

```text
POST /mcp
  Content-Type: application/json
  Accept: application/json, text/event-stream
<- HTTP 200 text/event-stream
<- event: message
<- data: {"jsonrpc":"2.0","id":3,"result":{...}}
```

Với SSE, Client phải **parse từng event** và giải mã JSON-RPC message trong `data`; không parse toàn bộ `text/event-stream` thành một JSON document. Một response có thể chứa các message theo contract của phiên bản, và Client cần tương quan `id` đúng.

### GET SSE có thể không được hỗ trợ

Trong Streamable HTTP, Client có thể dùng GET đến MCP endpoint để nhận message server-initiated khi Server và phiên bản hỗ trợ. Nhưng Server **có thể không cung cấp luồng GET SSE**, hoặc chỉ cho phép những loại tương tác nhất định. Nếu GET bị từ chối theo contract (ví dụ `405 Method Not Allowed`), không được kết luận `tools/call` qua POST cũng thất bại.

Đối với notification, subscription, sampling hoặc những khả năng cần message từ Server đến Client ngoài response một lần, phải kiểm tra:

- Server đã công bố capability tương ứng chưa?
- Client có hỗ trợ loại message và transport stream cần thiết chưa?
- Proxy có cắt kết nối hay buffer SSE không?
- Session/lifecycle có cho phép Server gửi message ở thời điểm đó không?
- Tính năng có ràng buộc phải gắn với một request liên quan theo protocol version không?

**Không biến SSE thành cơ chế “Server tự do gửi mọi request bất kỳ”** nếu phiên bản giao thức áp đặt điều kiện tương quan hoặc ràng buộc vòng đời.

## 7. Cấu hình Spring AI MCP Client: đúng version và đúng URL

Spring AI có các họ MCP Client Starter khác nhau, chẳng hạn `spring-ai-starter-mcp-client` và `spring-ai-starter-mcp-client-webflux` tùy phiên bản và cách sử dụng. Client Starter giúp tạo kết nối với MCP Java SDK; cấu hình transport và thuộc tính connection có thể khác giữa các dòng phát hành.

### 7.1. Lựa chọn dependency phù hợp

| Mục đích | Thành phần thường gặp | Điều phải đối chiếu |
| --- | --- | --- |
| Kết nối MCP Client tới Server qua HTTP | Spring AI MCP Client Starter + MCP Java SDK transport thích hợp | Dòng Starter đã chọn có **Streamable HTTP** không? |
| Ứng dụng Client reactive hoặc cần WebFlux transport | `spring-ai-starter-mcp-client-webflux` khi version hỗ trợ | HTTP client, lifecycle stream, timeout |
| Ứng dụng Spring AI sử dụng tool của MCP | MCP Client integration / `ToolCallbackProvider` tương ứng | Tool được khám phá và cấp cho `ChatClient` thật không? |
| App tự điều khiển MCP Client | MCP Java SDK Client và transport Streamable HTTP | Kiểu Sync/Async, endpoint constructor, initialize, close APIs |
| Server HTTP đích | Spring AI MCP Server WebMVC/WebFlux Starter hoặc SDK | Server bật đúng transport, không phải chỉ bật SSE legacy |

Không suy luận rằng tên `webflux` hoặc `webmvc` thay đổi khả năng `tools`/`resources`/`prompts` ở tầng giao thức; chúng mô tả cách ứng dụng xử lý HTTP và lập trình reactive/servlet. Các capability phải được xác minh trong `initialize` và qua method thực tế.

### 7.2. Phiếu cấu hình endpoint trung lập với phiên bản

Để tránh nhầm thuộc tính của các bản Starter, trước hết ghi thông tin kết nối **theo mô hình của ứng dụng**:

```yaml
# MẪU THÔNG TIN KẾT NỐI CHO LAB, KHÔNG PHẢI
# property tree mặc định của Spring AI Starter
lab:
  mcp:
    server-id: orders
    transport: streamable-http
    full-endpoint: http://localhost:8080/mcp
    protocol-version-policy: negotiated
    connect-timeout: 3s
    request-timeout: 10s
    authentication: local-test-only
```

Những field `lab.*` **chỉ mô tả cấu hình mà ứng dụng tự định nghĩa**, không được Spring AI tự đọc. Khi triển khai:

1. Chốt phiên bản Spring Boot, Spring AI BOM, MCP Java SDK.
2. Chọn starter có hỗ trợ transport cần dùng.
3. Mở reference cấu hình **đúng phiên bản** để xác định tên nhóm property cho Streamable HTTP, định nghĩa `connections`, kiểu URL và timeout.
4. Truyền đúng **base URL hoặc full endpoint** theo contract của starter/constructor đã chọn, không nối path hai lần.
5. Bảo vệ credential bằng secret management; không đặt giá trị thật trong YAML commit.
6. Khởi động Client, quan sát `initialize` và gọi `tools/list` trực tiếp để xác minh.

Một số phiên bản Spring AI dùng nhóm cấu hình liên quan `spring.ai.mcp.client` và kết nối transport riêng. Không sao chép cấu hình `sse.connections` rồi chỉ đổi hostname sang `/mcp` và mặc định đây là Streamable HTTP: transport implementation cũng phải thay đúng.

### 7.3. Mã tích hợp ở cấp ý tưởng

Nếu dự án không dựa hoàn toàn vào auto-configuration, có thể dựng MCP Client bằng API của MCP Java SDK. Vòng đời logic:

```text
endpoint = verifiedFullMcpEndpoint()
transport = createStreamableHttpTransportForSdkVersion(
    endpoint,
    authenticatedHttpClient,
    requestTimeout
)
client = createMcpClientForSdkVersion(transport)
try:
    init = client.initialize()
    requireCompatibleProtocolVersion(init.protocolVersion)
    verifyServerCapabilities(init.capabilities)
    tools = client.listTools()
    assert tools includes "lookup_order_status"

    // Sau đó mới tạo tool adapter / gọi nghiệp vụ.
    callResult = client.callTool(
        name="lookup_order_status",
        arguments={"orderId":"A-1001"}
    )
    handleMcpToolResult(callResult)
finally:
    client.closeUsingSdkLifecycle()
```

Đây là **pseudocode**, không phải tên class/method Java chắc chắn hợp lệ cho mọi phiên bản SDK. Đặc biệt, thứ tự tạo/đóng transport, auto-initialize và khả năng sync/async phụ thuộc SDK. Hãy tránh tự tạo thêm vòng `initialize` nếu Starter đã quản lý việc này; gửi initialize lặp không đúng lifecycle có thể gây lỗi phiên.

### 7.4. Không nhầm client-only config với Server config

Một Client cần URL mà nó gọi được, trong khi Server cần endpoint và network bind:

| Phía | Cấu hình quan trọng | Sai lầm phổ biến |
| --- | --- | --- |
| MCP Server | Bật Streamable HTTP, xác định path thực tế, HTTP server port/bind, auth | Chỉ bật web app mà chưa có MCP handler |
| MCP Client | Chọn Streamable HTTP transport, đúng URL/base path, timeout, auth | Dùng `/sse` hoặc thêm `/mcp` hai lần |
| Gateway | Route/rewrite path, TLS, body limits, SSE/proxy settings | Strip prefix sai, buffer stream không phù hợp |
| Spring AI Host | Ánh xạ tool callbacks; quy tắc AI và quyền | Giả định model tự nhận tool mà không đăng ký |
| MCP Java SDK | Session, initialize, JSON-RPC, lifecycle | Tự quản lý header/session trái với SDK |

## 8. Từ MCP Client tới `ChatClient`

Một MCP Client kết nối thành công là **điều kiện cần**, chưa đủ để `ChatClient` gọi tool. Có hai kiểm tra tách biệt:

1. **MCP layer:** Client `initialize`, `tools/list` và `tools/call` tới đúng Server, nhận dữ liệu thật.
2. **AI layer:** Ứng dụng cung cấp callback thích hợp cho mô hình; mô hình phát tool call; adapter gửi qua MCP; kết quả đi lại vào lần suy luận.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as ChatClient
    participant Model as Chat Model
    participant Adapter as MCP Tool Callback
    participant C as MCP Client
    participant S as MCP Server
    U->>H: Đơn A-1001 đang ở đâu?
    H->>Model: Prompt + tool metadata
    Model-->>H: Tool call lookup_order_status
    H->>Adapter: Thực hiện tool
    Adapter->>C: tools/call
    C->>S: POST /mcp
    S-->>C: IN_TRANSIT
    C-->>Adapter: MCP tool result
    Adapter-->>H: Tool response
    H->>Model: Kết quả thực tế
    Model-->>H: Diễn giải dữ liệu
    H-->>U: Trạng thái IN_TRANSIT
```

Một ví dụ minh họa về câu trả lời có thể là: “Đơn A-1001 đang được vận chuyển (`IN_TRANSIT`).” Bằng chứng cần là **trace của tool callback và `tools/call`** tới MCP endpoint; nếu chỉ kiểm tra câu chữ, một LLM vẫn có thể tự tạo trạng thái mà không gọi tool.

Resources và prompts cần đường sử dụng riêng: ứng dụng đọc `resources/read` hoặc `prompts/get` qua MCP Client khi capability cho phép rồi sử dụng nội dung theo quyền và ngữ cảnh. Không mặc định chúng được biến thành tool callbacks.

### Công cụ ghi có tác động phụ

Khi mở công cụ `create_support_ticket`, Host cần kiểm soát xác nhận của người dùng, `tickets:write` và idempotency. Nếu HTTP timeout sau khi Server đã tạo ticket, **không tự retry với ID mới**. Transport mới không xóa rủi ro thực thi trùng nghiệp vụ.

## 9. Xác thực, phân quyền và an toàn kết nối HTTP

Đặt đúng endpoint mà bỏ qua auth có thể khiến Client gặp `401/403` hoặc tệ hơn là công bố một MCP Server nhạy cảm ra mạng ngoài ý muốn.

### 9.1. Xác thực đường HTTP

Tùy kiến trúc, Server/gateway có thể yêu cầu Bearer token, mTLS, session auth hoặc giải pháp danh tính tương thích. Khi dùng token trong lab:

```http
POST /mcp HTTP/1.1
Host: orders.example.internal
Authorization: Bearer <token-do-host-cap>
Content-Type: application/json
Accept: application/json, text/event-stream
```

`<token-do-host-cap>` là placeholder. Không lưu token vào mô tả tool, prompt, output log, URL query hoặc file học tập công khai. Các HTTP request khác nhau trong cùng phiên phải tuân thủ chính sách auth của Server; **`Mcp-Session-Id` không phải bằng chứng người dùng đã được xác thực**.

### 9.2. Quyền nghiệp vụ ở MCP Server

Ngay cả khi Client đã initialize:

- `lookup_order_status` phải kiểm tra scope `orders:read` và tenant của principal.
- `create_support_ticket` cần scope `tickets:write`, xác nhận và idempotency.
- `resources/read` phải kiểm tra quyền truy cập URI; không chỉ dựa vào `resources/list` đã lọc.
- `prompts/get` có thể chứa nội dung riêng theo nhóm người dùng và cần kiểm soát tương tự.
- Tenant phải lấy từ ngữ cảnh xác thực tin cậy, **không** từ `tenantId` do LLM gửi như argument.

### 9.3. Bảo vệ endpoint khỏi truy cập ngoài ý muốn

Đối với MCP HTTP chạy trên máy người dùng hoặc mạng nội bộ, cần xem xét kiểm tra `Origin` theo đặc tả/transport và chính sách Server để chống các kiểu truy cập chéo không mong muốn, bao gồm DNS rebinding. Không coi CORS là cơ chế xác thực. Trong production qua mạng, dùng TLS, allowlist, least privilege, rate limiting và giám sát.

Một reverse proxy có thể mang danh tính đến Server; nhưng chỉ tin các header do proxy **được xác thực và kiểm soát** thiết lập. Không chấp nhận một header `X-Tenant-Id` bất kỳ từ Internet làm căn cứ cấp quyền.

## 10. Xử lý timeout, reconnect và shutdown của MCP Client

MCP Client có vòng đời dài hơn một HTTP POST. Một ứng dụng Spring Boot có thể giữ MCP Client được quản lý bởi Spring context, hoặc tạo Client cho một tác vụ. Trong cả hai trường hợp phải phân biệt **ngắt mạng**, **hết phiên**, **retry**, **khởi tạo lại** và **đóng ứng dụng**.

### 10.1. Timeouts nên tách theo tầng

| Timeout | Điều cần kiểm soát | Ví dụ hệ quả |
| --- | --- | --- |
| Kết nối TCP/TLS | Thời gian tạo connection | DNS/TLS/network không truy cập được |
| HTTP request | Thời gian chờ response | Tool đang chạy chậm |
| Stream/idle | Thời gian không có SSE event/bytes | Proxy ngắt SSE |
| MCP operation | Deadline của `tools/call` theo nghiệp vụ | Tool đã nhận nhưng chưa có kết quả |
| Shutdown | Thời gian chờ in-flight/close | JVM còn thread hoặc connection |
| Backend | Deadline gọi DB/HTTP trong tool Server | Tool có thể đã thực hiện một phần |

Trong lab có thể chọn connect timeout 3 giây, tool request 10 giây và shutdown 5 giây. Đây là **giá trị ứng dụng tự chọn**, không phải mặc định của Spring AI. Ngân sách phải được phối hợp; không để timeout bên ngoài ngắn hơn đáng kể thời gian backend cần commit mà không có cơ chế trạng thái/idempotency.

### 10.2. Retry không được che lỗi hợp đồng

| Trạng thái | Hướng xử lý |
| --- | --- |
| DNS/TCP/TLS không kết nối | Retry hạn chế nếu là lỗi tạm thời, log đúng endpoint |
| HTTP 401/403 | Kiểm tra credential/scope, **không retry vô hạn** |
| HTTP 404 do path sai | Sửa endpoint; retry cùng URL không giải quyết |
| Session hết hạn | Tạo phiên mới theo quy tắc SDK/Server |
| JSON-RPC `-32601` | Kiểm tra method/capability/version; không retry như lỗi mạng |
| JSON-RPC `-32602` | Sửa arguments/schema |
| `tools/call` trả `isError=true` | Xử lý theo mã nghiệp vụ, không coi là transport failure |
| Timeout sau tool chỉ đọc | Có thể retry có giới hạn theo policy |
| Timeout sau tool ghi | Kiểm tra trạng thái và idempotency trước mọi retry |

Không dùng `HttpClient` retry tự động cho **mọi POST** đến MCP endpoint. Với JSON-RPC request có tác động phụ, một lần retry do proxy hoặc SDK có thể gửi lại lời gọi mà backend đã thực hiện.

### 10.3. Reconnect và làm mới metadata

Khi transport bị gián đoạn:

1. Đánh dấu phiên/callback hiện tại không đáng tin cậy nếu session không còn hợp lệ.
2. Đóng hoặc dọn connection hỏng theo SDK.
3. Thiết lập transport/phiên mới theo chính sách reconnect có backoff và giới hạn.
4. `initialize` và kiểm tra capability/version khi cần.
5. Lấy lại `tools/list` và những resource/prompt đang phụ thuộc; subscription/notification cũ không được mặc định còn hiệu lực.
6. Cập nhật phần tool callbacks được `ChatClient` sử dụng theo cơ chế của ứng dụng/Starter.
7. Chỉ gọi lại những thao tác có thể thực hiện an toàn sau khi kiểm tra trạng thái.

Nếu phiên bản SDK tự xử lý reconnect, không tạo hai vòng reconnect độc lập cạnh tranh nhau. Hãy kiểm thử hành vi thực của Client Starter trước khi xây retry ở tầng ứng dụng.

### 10.4. Đóng Client đúng chủ sở hữu

Nếu Client là bean do Starter/Spring quản lý, ưu tiên để vòng đời bean/SDK đóng connection pool, SSE subscriber và session. Nếu ứng dụng tự tạo MCP Client thì phải đóng đúng theo API tương ứng. Tránh gọi `System.exit` để “đóng HTTP Client”, và đừng dùng một Client đã đóng cho lượt chat tiếp theo.

Dữ liệu đã cache và các ToolCallback đang tham chiếu Client cũng cần chính sách invalidation sau khi đóng hoặc reconnect, tránh gọi vào phiên cũ.

## 11. Chẩn đoán sai endpoint theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm chứng |
| --- | --- | --- |
| `Connection refused` | Sai host/port, Server chưa nghe, bind chỉ ở loopback | Kiểm tra nơi Server bind và từ môi trường mạng Client |
| `UnknownHostException` | DNS/service name sai hoặc namespace không phù hợp | Xác minh DNS từ container/pod Client |
| TLS handshake lỗi | Sai scheme, certificate, hostname hoặc trust store | Xác minh endpoint HTTPS và chuỗi trust |
| HTTP 404 tại `POST /mcp` | Route chưa đăng ký hoặc proxy rewrite sai | So sánh full path public và upstream |
| Request gửi `POST /mcp/mcp` | SDK tự append path thêm một lần | Phân biệt base URL và endpoint property |
| HTTP 405 tại `POST` | Route không nhận POST, Client vào endpoint khác | Kiểm tra transport Server và method |
| HTTP 405 tại GET `/mcp` | Server có thể không hỗ trợ luồng GET SSE | Kiểm tra POST `initialize`; GET không luôn bắt buộc |
| HTTP 401 | Credential thiếu/hết hạn | Kiểm tra cơ chế auth của gateway/Server |
| HTTP 403 | Quyền route/role/scope không đủ | Kiểm tra principal/tenant, không đổi thành anonymous |
| HTTP 406/415 | `Accept` hoặc `Content-Type` không hợp đồng | Kiểm tra header JSON/SSE theo phiên bản |
| HTTP 400 | JSON-RPC, protocol header hoặc request HTTP không hợp lệ | Xem response chi tiết và log Server an toàn |
| HTTP 404 khi gửi session cũ | Session có thể bị xóa/hết hạn | Phân biệt với path sai; reinitialize theo hợp đồng |
| `tools/list` rỗng | Server chưa công bố tool hoặc quyền/metadata sai | Xác minh `capabilities`, handler và principal |
| Stream nhận không đủ event | Proxy buffering, timeout, SSE parser sai | Kiểm tra streaming end-to-end và listener |
| Tool trả `result.isError=true` | Tool nghiệp vụ thất bại | Đọc mã lỗi nghiệp vụ và trace handler |
| `ChatClient` không dùng tool | Chưa gắn callback, model không dùng tool hoặc quyền/tool metadata | Ghi trace tool invocation và kết quả |

**Đặc biệt:** nếu truy cập `http://localhost:8080/mcp` trong trình duyệt và thấy 405/không có trang HTML, điều đó không đủ để xác định endpoint sai. Browser thường gửi GET, còn đường MCP request chủ yếu dùng POST. Ngược lại, việc GET trả 200 HTML của ứng dụng cũng không chứng minh đó là endpoint MCP.

### Sơ đồ chẩn đoán ngắn

```mermaid
flowchart TD
    A["Client không gọi được tool"] --> B{"POST initialize tới đúng<br/>MCP endpoint?"}
    B -->|Không| C["Kiểm tra scheme, host, port,<br/>path, proxy, transport"]
    B -->|Có| D{"Initialize thành công?"}
    D -->|Không| E["Kiểm tra auth, headers,<br/>JSON-RPC, version, session"]
    D -->|Có| F{"tools/list có tool cần dùng?"}
    F -->|Không| G["Kiểm tra capability,<br/>registration, quyền"]
    F -->|Có| H{"tools/call trực tiếp thành công?"}
    H -->|Không| I["Phân loại protocol,<br/>tool error, auth và backend"]
    H -->|Có| J["Kiểm tra adapter + ChatClient<br/>có thật sự gọi tool"]
```

## 12. Bài thực hành kết nối tới MCP Server giả lập

Mục tiêu: Client kết nối đến `http://localhost:8080/mcp`, đọc danh sách tool và gọi `lookup_order_status("A-1001")`. Giả định Server đã thực sự mở endpoint này bằng **Streamable HTTP**, không phải legacy SSE.

### Chuẩn bị

- JDK, Spring Boot, Spring AI/MCP Java SDK tương thích theo môi trường.
- Một MCP Server giả lập công bố ít nhất `lookup_order_status`.
- Client có thể tới đúng host/port/path từ môi trường chạy.
- Nếu dùng TLS/auth, đã có chứng thực kiểm thử hợp lệ; không dùng khóa sản xuất.
- Có logging ở Client/Server cho request correlation, không log token.

### Bài kiểm tra HTTP trực tiếp bằng curl

Lệnh minh họa dưới đây dùng POSIX shell và endpoint lab không yêu cầu auth. Nếu Server trả session ID, cần lấy từ header initialize và đưa vào các request sau theo contract; **không chạy nguyên xi các lệnh tiếp theo với session ID placeholder**.

```bash
curl -i -N -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"lab-probe","version":"1.0.0"}}}'
```

Đọc response: có thể là `application/json` hoặc `text/event-stream`. Nếu có `Mcp-Session-Id`, hãy giữ giá trị thực nhận được. Sau khi initialize, gửi `notifications/initialized` với đúng metadata phiên và tiếp tục gọi `tools/list`.

Ví dụ request body cho hai thao tác tiếp theo:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

```json
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

`curl` chỉ giúp kiểm tra HTTP transport thô; một MCP Java SDK Client phù hợp sẽ quản lý framing, session, header, thông báo initialized và stream an toàn hơn việc tự ghép thủ công.

### Kiểm tra ChatClient sau khi MCP đã hoạt động

Hỏi: “Đơn A-1001 đang ở trạng thái gì?”. Kỳ vọng:

- MCP Client đã initialize và biết tool `lookup_order_status`.
- Adapter đã đưa tool đó cho `ChatClient`.
- Model yêu cầu gọi `lookup_order_status` với `orderId=A-1001`.
- Có `tools/call` tới đúng HTTP endpoint và kết quả từ Server.
- Câu trả lời bám sát dữ liệu Server, không tự bịa.

Câu trả lời đúng mà **không có tool invocation trace** chưa đạt yêu cầu của bài thực hành.

## 13. Ma trận kiểm thử endpoint, giao thức và lifecycle

Các test nên được thực hiện với Client/Server phiên bản đã khóa, ghi transport, endpoint và principal. Với test lỗi cố ý, PASS nghĩa là **bị từ chối và phân loại đúng**, không phải HTTP request luôn thành công.

| Test ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `URL-01` | Dùng full MCP endpoint đúng | POST `initialize` tới đúng path và thành công |
| `URL-02` | Dùng base URL thiếu path MCP | Lỗi rõ; xác định đúng path cần cấu hình |
| `URL-03` | Dùng `/mcp/mcp` do nối path hai lần | Phát hiện route sai, sửa base/full URL |
| `URL-04` | Nhầm `/sse` legacy | Client báo không tương thích transport/endpoint |
| `URL-05` | Gateway có prefix và rewrite | Public endpoint tới đúng MCP handler upstream |
| `URL-06` | Client ở container dùng `localhost` sai | Xác định DNS/service host phù hợp |
| `INIT-01` | Gửi `initialize` hợp lệ | Có `protocolVersion`/`capabilities`/`serverInfo` |
| `INIT-02` | Client/Server không chung protocol version | Lỗi tương thích được chẩn đoán, không dùng sai method |
| `INIT-03` | Gửi `notifications/initialized` | Hoàn tất lifecycle theo contract |
| `SESS-01` | Server cấp `Mcp-Session-Id` | Client gửi lại header đúng trong các request tiếp theo |
| `SESS-02` | Server không cấp session | Client không tự tạo ID |
| `SESS-03` | Session hết hạn/hủy | Client phân biệt session và sai path; reinitialize phù hợp |
| `HTTP-01` | Response JSON | Client parse đúng JSON-RPC result |
| `HTTP-02` | Response SSE | Client parse được JSON-RPC message trong event |
| `HTTP-03` | GET SSE bị từ chối | POST MCP vẫn hoạt động nếu GET không được yêu cầu |
| `HTTP-04` | Sai `Content-Type`/`Accept` | Có lỗi header rõ; không lẫn lỗi nghiệp vụ |
| `AUTH-01` | Không có token nếu Server yêu cầu | HTTP auth từ chối; không rò dữ liệu |
| `AUTH-02` | Token đúng nhưng thiếu quyền tool | Tool/Server từ chối theo scope |
| `AUTH-03` | Tenant `alpha` hỏi đơn của `beta` | Không lộ dữ liệu ngoài tenant |
| `TOOL-01` | Gọi `tools/list` | Danh sách/schema tool đúng |
| `TOOL-02` | Gọi `tools/call` với `A-1001` | Nhận result đúng từ handler |
| `TOOL-03` | Gọi method không tồn tại | Nhận JSON-RPC error thích hợp, không crash |
| `TOOL-04` | Handler trả `isError=true` | Phân loại tool error riêng khỏi HTTP failure |
| `LIFE-01` | Đóng MCP Client đúng vòng đời | Không rò session/connection/thread do Client sở hữu |
| `LIFE-02` | Proxy/Server ngắt khi tool chỉ đọc | Deadline và reconnect có giới hạn |
| `LIFE-03` | Server restart hoặc session invalid | Client khởi tạo lại và refresh tool metadata |
| `LIFE-04` | Timeout sau tool ghi | Idempotency/trạng thái được kiểm tra trước retry |
| `CHAT-01` | ChatClient dùng tool sau kết nối | Trace có tool callback và HTTP MCP request |
| `CAP-01` | Server công bố resources/prompts | Client đọc qua đúng API và phân quyền |
| `COMP-01` | Nâng Starter/MCP Java SDK | Endpoint, session, tool integration vẫn đạt test |

Nếu một capability không được Server công bố hoặc dự án không yêu cầu, đánh dấu **N/A** kèm lý do. Ngược lại, nếu bài thực hành yêu cầu kết nối HTTP tới tools và Client không thể `initialize`, thì dù ChatClient trả lời được câu hỏi đơn hàng cũng là **FAIL**.

### Những dữ kiện cần thu trong log

```text
connection_id
client_sdk_version
server_sdk_version
transport = streamable_http
public_endpoint (không gồm token)
upstream_route
negotiated_protocol_version
session_issued = true/false (không log ID nhạy cảm)
initialize_outcome
tools_list_count
tool_call_name
http_status
jsonrpc_error_code
tool_result_is_error
request_latency_ms
reconnect_attempt
```

Không đưa access token, cookie, nội dung JSON chứa dữ liệu cá nhân hoặc session ID nhạy cảm vào log. Nếu cần correlation, dùng ID chuyên dụng đã được chuẩn hóa.

## 14. Definition of Done và bàn giao thực hành

Một kết nối MCP Client tới Streamable HTTP Server được xem là **hoàn thành** khi các điều kiện sau đều có bằng chứng:

| Nhóm | Điều kiện bắt buộc | Bằng chứng |
| --- | --- | --- |
| Endpoint | Scheme, host, port, path, gateway route đúng | HTTP request path tới handler MCP |
| Transport | Client thực sự dùng Streamable HTTP, không phải legacy SSE | Initialize bằng POST tới endpoint phù hợp |
| Protocol | Phiên bản được thương lượng và capability đã xác nhận | Initialize result |
| Session | Header/phiên được quản lý đúng nếu Server sử dụng | Request tiếp theo thành công; test expiry |
| Auth | Kết nối và lời gọi bị kiểm soát theo principal/tenant | 401/403 và quyền tool/resource |
| Tools | `tools/list`/`tools/call` qua MCP hoạt động | Transcript hoặc trace trực tiếp |
| Response modes | JSON và SSE theo những chế độ Server thật sự cung cấp | Kết quả parse đúng |
| Lifecycle | Timeout, reconnect, close có giới hạn và cleanup | Test ngắt kết nối/đóng |
| Spring AI | `ChatClient` dùng tool callback từ MCP | Trace model tool call và Server invocation |
| Failure handling | Không nhầm HTTP, JSON-RPC và tool errors | Test lỗi có phân loại |

Phiếu báo cáo có thể dùng:

```markdown
# Streamable HTTP MCP Client — Connection Report

Client application:
Client Spring Boot version:
Spring AI version:
MCP Java SDK version:
Server version:
Transport: Streamable HTTP
Public MCP endpoint:
Server upstream MCP endpoint:
Protocol version negotiated:
Capabilities:
Session enabled:
Authentication:
Timeout policy:

| Test group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| URL/route | URL-01..URL-06 | | |
| Initialize | INIT-01..INIT-03 | | |
| Session | SESS-01..SESS-03 | | |
| HTTP response modes | HTTP-01..HTTP-04 | | |
| Authorization | AUTH-01..AUTH-03 | | |
| Tools | TOOL-01..TOOL-04 | | |
| Lifecycle | LIFE-01..LIFE-04 | | |
| ChatClient | CHAT-01 | | |
| Capabilities | CAP-01 | | |
| Compatibility | COMP-01 | | |

Remaining issues:
Rollback/reconnect strategy:
Decision: COMPLETED / NEEDS_WORK
```

**Quy tắc chốt bài:** chỉ đánh dấu COMPLETED khi **đúng endpoint**, **đúng transport**, **handshake hợp lệ**, **tool được gọi thật**, **quyền được thực thi** và **lifecycle được kiểm thử**. Việc một URL HTTP hoạt động hoặc một câu trả lời của model nghe hợp lý không đủ để xác nhận kết nối MCP thành công.

## 15. Câu hỏi tự kiểm tra

1. Sự khác nhau giữa **base URL** và **full MCP endpoint** là gì? Vì sao có thể xuất hiện `/mcp/mcp`?
2. Vì sao `GET /mcp` trong trình duyệt không phải phép thử kết nối Streamable HTTP đầy đủ?
3. Client dùng transport HTTP+SSE cũ có thể tự kết nối Streamable HTTP Server chỉ bằng cách đổi URL không?
4. Những giá trị nào phải lấy từ `initialize` trước khi gọi `tools/list`?
5. Khi nào phải gửi `Mcp-Session-Id` và vì sao session ID không thay thế xác thực?
6. Làm thế nào phân biệt HTTP `404` do path sai với `404` do session hết hạn?
7. Vì sao Client phải chấp nhận được JSON hoặc SSE response theo contract thay vì chỉ parse một dạng?
8. GET SSE có bắt buộc để `tools/call` hoạt động qua Streamable HTTP không?
9. Tại sao Spring AI `ChatClient` có thể trả lời đúng dù MCP Client chưa hoạt động?
10. Khi tool ghi dữ liệu bị timeout, làm thế nào để tránh thực thi trùng?
11. Khi một Client HTTP bị reconnect, metadata tools/resources/prompts và subscriptions cần được xử lý như thế nào?
12. Một lần kiểm thử đạt cần có những bằng chứng gì ngoài HTTP status `200`?

**Ghi nhớ:** kết nối Spring AI MCP Client tới Streamable HTTP Server bắt đầu bằng **URL endpoint thực tế** và **đúng transport implementation**, rồi mới tới `initialize`, capability, session, công cụ và tích hợp `ChatClient`. Đừng suy ra path từ tên framework, đừng trộn legacy `/sse` với Streamable HTTP `/mcp`, và đừng coi session ID là quyền truy cập. Hãy kiểm tra trực tiếp `tools/list`/`tools/call`, quản lý HTTP JSON/SSE theo phiên bản và thử lỗi/reconnect để chứng minh kết nối hoạt động tin cậy.
