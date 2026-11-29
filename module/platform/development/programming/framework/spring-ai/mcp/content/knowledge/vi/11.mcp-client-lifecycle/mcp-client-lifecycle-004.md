# Kết nối HTTP SSE cũ khi hệ thống còn yêu cầu

## Mục tiêu bài học

Trong chương **Xây dựng MCP Client và quản lý vòng đời** của module **SPRING_AI_MCP**, bài này hướng dẫn cách kết nối **MCP Server sử dụng transport HTTP+SSE đời cũ** khi doanh nghiệp chưa thể nâng cấp đồng thời tất cả client và server. Mục tiêu không phải khuyến khích xây hệ thống mới dựa trên transport cũ, mà là giúp bạn **nhận diện, tích hợp, vận hành an toàn và lập kế hoạch thay thế** một kết nối đang tồn tại.

Sau bài học, bạn có thể:

- Giải thích **HTTP+SSE cũ** gồm luồng **GET SSE** từ server tới client và **HTTP POST** từ client tới server.
- Phân biệt luồng nhận sự kiện, **`endpoint` event**, URL gửi message, `sessionId` và các thông điệp JSON-RPC.
- Hiểu vì sao **SSE cũ không giống Streamable HTTP**, kể cả khi Streamable HTTP cũng có thể dùng `text/event-stream` để trả dữ liệu.
- Cấu hình một **Spring AI MCP Client** kết nối với server cũ ở mức phù hợp với phiên bản đang dùng và dùng các tools được duyệt cùng `ChatClient`.
- Quản lý vòng đời kết nối: mở stream, lấy POST endpoint, `initialize`, khám phá capabilities, gọi tool, xử lý đứt kết nối và dọn tài nguyên.
- Chẩn đoán lỗi đường dẫn, session, proxy buffering, timeout, quyền truy cập và retry một tool có tác động.
- Xây ma trận kiểm thử tương thích và kế hoạch chuyển sang **Streamable HTTP** khi hai phía sẵn sàng.

**Ngữ cảnh:** Spring AI kết nối ứng dụng AI tới **tools, resources và prompts** qua Model Context Protocol (MCP). Transport là kênh truyền những thông điệp giao thức đó; nó **không** quyết định tool nào được phép gọi hoặc người dùng có quyền đọc tài nguyên nào. Việc kết nối qua HTTP+SSE thành công không bỏ qua xác thực, phân quyền hay kiểm tra nghiệp vụ.

> **Giới hạn phiên bản:** cách đặt tên starter, property và Java transport API phụ thuộc Spring AI/MCP Java SDK. Bài cung cấp cấu hình và đoạn mã minh họa theo nhóm phiên bản có hỗ trợ legacy SSE; cần đối chiếu với release dự án. Không mặc định bản Spring AI mới nhất vẫn duy trì transport này, không giả định endpoint cũ là mặc định của Streamable HTTP và không xem ngày trong ví dụ protocol là phiên bản mới nhất.

## 1. Nhận diện đúng HTTP+SSE đời cũ

**HTTP+SSE cũ** (thường được gọi **legacy SSE transport**, đôi khi chỉ ghi tắt là **SSE**) là mô hình hai chiều bất đối xứng:

- **Server → Client:** một kết nối **HTTP GET** dài hạn được mở tới **SSE endpoint**, thường là `/sse`. Server gửi các sự kiện theo định dạng Server-Sent Events (`Content-Type: text/event-stream`).
- **Client → Server:** MCP Client gửi các thông điệp **JSON-RPC** bằng **HTTP POST** tới một **message endpoint** mà server báo cho client, thường có hình dạng `/message?sessionId=...` hoặc `/messages?sessionId=...` tùy implementation.
- **Response JSON-RPC:** thông thường được server gửi **trở lại trên luồng SSE**, chứ **không phải** nội dung JSON có `id` trong body của HTTP POST vừa thực hiện.

Đây là điểm khác biệt quan trọng: **POST chấp nhận request và SSE nhận phản hồi**, nên một client chỉ gửi POST rồi chờ JSON body có thể treo hoặc tự kết luận nhầm rằng lời gọi thất bại.

```mermaid
flowchart LR
    subgraph H["Ứng dụng host: Spring AI"]
      U["Người dùng"] --> CHAT["ChatClient"]
      CHAT --> MC["MCP Client"]
    end
    subgraph S["MCP Server đời cũ"]
      SSE["GET /sse<br/>SSE stream"]
      MSG["POST /message<br/>JSON-RPC inbox"]
      CORE["MCP Server<br/>tools/resources/prompts"]
      MSG --> CORE
      CORE --> SSE
    end
    MC -->|"1. Mở GET /sse"| SSE
    SSE -->|"2. event: endpoint<br/>data: POST URL"| MC
    MC -->|"3. POST JSON-RPC"| MSG
    SSE -->|"4. event: message<br/>data: JSON-RPC"| MC
```

### SSE là định dạng luồng, không phải tên của mọi transport có SSE

Cần phân biệt:

| Tiêu chí | HTTP+SSE **cũ** | **Streamable HTTP** |
| --- | --- | --- |
| Điểm bắt đầu | Client **GET** một SSE endpoint, thường `/sse`. | Client có thể bắt đầu bằng **POST** `initialize` tới một MCP endpoint, thường `/mcp`. |
| Địa chỉ gửi JSON-RPC | Server thông báo POST endpoint qua **`event: endpoint`**. | Các POST JSON-RPC đi tới **MCP endpoint** đã cấu hình; không phải chờ `endpoint` event. |
| Luồng server → client | Một SSE stream riêng, thường được duy trì trong phiên. | Có thể trả **JSON** hoặc **SSE** trên POST; GET SSE nếu server hỗ trợ. |
| POST response | Thường là HTTP acknowledgement, còn JSON-RPC response đi trên SSE. | POST có thể trả JSON-RPC response trong JSON body hoặc qua SSE tùy message. |
| Session | Triển khai cũ thường dùng `sessionId` trong URL message endpoint. | Server có thể sử dụng `Mcp-Session-Id` theo hợp đồng transport mới. |
| Header `Accept` | GET SSE yêu cầu `text/event-stream`; POST body JSON. | POST của Streamable HTTP cần công bố chấp nhận **`application/json` và `text/event-stream`**. |
| Hướng phát triển | Duy trì khi còn hệ thống cũ phụ thuộc. | Ưu tiên cho hệ thống mới khi phiên bản client/server hỗ trợ. |

Đừng đánh đồng **`text/event-stream`** ở HTTP response với **HTTP+SSE cũ**. Để nhận diện transport, phải nhìn **trình tự thiết lập kết nối và route nhận message**, không chỉ một MIME type.

## 2. Trình tự bắt tay đặc trưng của legacy SSE

Trong mô hình legacy SSE điển hình, client **chưa thể gửi initialize** cho tới khi biết message endpoint do server cung cấp.

### 2.1. Mở SSE stream

Client mở:

```http
GET /sse HTTP/1.1
Host: localhost:8080
Accept: text/event-stream
```

Nếu endpoint và quyền truy cập hợp lệ, server đáp:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive

event: endpoint
data: /message?sessionId=example-session-123

```

Giá trị `example-session-123` chỉ là ID minh họa. URL ở trường `data:` có thể là đường dẫn tương đối hoặc absolute URL tùy server và SDK. **Client không được tự suy từ `/sse` rằng POST endpoint luôn là `/message`.** Nó phải sử dụng endpoint được cung cấp, đồng thời **giới hạn URL đích vào nguồn server đáng tin cậy** theo chính sách bảo mật.

Một `event: endpoint` không phải phản hồi của `initialize`. Nó chỉ cung cấp địa chỉ để phía client gửi các thông điệp JSON-RPC tiếp theo.

### 2.2. Gửi initialize qua POST endpoint

Sau khi nhận endpoint và xác minh nó hợp lệ, client POST:

```http
POST /message?sessionId=example-session-123 HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"legacy-sse-lab","version":"1.0"}}}
```

Ngày `2024-11-05` ở đây là **một giá trị protocolVersion minh họa thuộc thế hệ giao thức cũ**, không phải một khuyến nghị mặc định hoặc phiên bản mới nhất. Phải dùng phiên bản mà client/server thương lượng và hỗ trợ.

POST có thể được HTTP server xác nhận bằng `202 Accepted` mà **không chứa JSON-RPC response**. Server gửi phản hồi JSON-RPC qua luồng SSE đã mở:

```text
event: message
data: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"legacy-stock-server","version":"1.0"}}}

```

Client ghép `id: 1` ở SSE event với request `id: 1` đã POST. Đây là cơ chế xử lý **phản hồi bất đồng bộ giữa hai kênh HTTP**; không thể chỉ dựa vào status của POST để kết luận initialize đã thành công.

### 2.3. Hoàn tất initialize và khám phá khả năng

Sau khi nhận response initialize hợp lệ, client gửi thông báo:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

Thông báo này được gửi bằng **POST tới message endpoint**. Khi hoàn tất vòng đời khởi tạo, client có thể gọi `tools/list`, `resources/list`, `resources/templates/list`, `prompts/list` hoặc các chức năng khác **nếu server công bố capabilities hỗ trợ**.

```mermaid
sequenceDiagram
    participant H as Host / Spring AI
    participant C as MCP Client legacy SSE
    participant E as GET /sse
    participant P as POST message endpoint
    participant S as MCP Server
    H->>C: Mở kết nối
    C->>E: GET Accept: text/event-stream
    E-->>C: event: endpoint (POST URL)
    C->>C: Kiểm URL và liên kết session
    C->>P: POST initialize (id=1)
    P->>S: Chuyển JSON-RPC
    P-->>C: HTTP 202 hoặc acknowledgement
    S-->>E: JSON-RPC initialize result
    E-->>C: event: message (id=1)
    C->>P: POST notifications/initialized
    C->>P: POST tools/list (id=2)
    S-->>E: JSON-RPC tools/list result
    E-->>C: event: message (id=2)
    H->>C: Gọi lookup_stock
    C->>P: POST tools/call (id=3)
    S-->>E: JSON-RPC tool result
    E-->>C: event: message (id=3)
    C-->>H: Tool result
```

Sơ đồ mô tả một vòng đời điển hình của legacy SSE. Các mã HTTP acknowledgement, chiến lược flush SSE và xử lý timeout cụ thể tùy server/SDK; **bất biến cần kiểm thử là kênh POST gửi JSON-RPC, kênh SSE nhận JSON-RPC từ server**.

## 3. Đọc đúng hai loại SSE events quan trọng

Server-Sent Events dùng các dòng văn bản, phân tách sự kiện bằng **dòng trống**. Trong vận hành MCP legacy SSE, hai tên event đặc biệt hữu ích.

| SSE event | Nội dung `data:` | Ý nghĩa |
| --- | --- | --- |
| **`endpoint`** | URL hoặc path dùng để POST JSON-RPC. | Client ghi nhận địa chỉ message endpoint của phiên kết nối. |
| **`message`** | Thông điệp JSON-RPC được serialize. | Client parse JSON-RPC rồi dispatch theo `id` hoặc loại notification. |

Ví dụ hai events nối tiếp:

```text
event: endpoint
data: /message?sessionId=example-session-123

event: message
data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

**Không parse toàn bộ response SSE thành một JSON object**; phải dùng SSE parser theo framing, sau đó parse JSON trong payload của `message`. Một SSE event có thể có nhiều dòng `data:` theo quy tắc SSE chung; nên dùng client/transport chuyên dụng thay vì tự tách chuỗi bằng regex đơn giản.

### Tại sao cần giữ SSE stream mở?

Luồng `GET /sse` là đường nhận phản hồi và thông báo từ server. Nếu đóng GET stream sau khi nhận endpoint event rồi chỉ tiếp tục POST, client sẽ không nhận được JSON-RPC results.

Vì vậy, vòng đời client phải quản lý **hai kênh cùng hoạt động**:

1. **Receive stream:** SSE connection và parser, cần giám sát trạng thái kết nối.
2. **Send channel:** HTTP client POST tới message endpoint, có thể gửi nhiều JSON-RPC requests cho cùng phiên.

Số lượng HTTP connection ở tầng TCP do HTTP client và server quản lý; “hai kênh” nói về **vai trò giao tiếp**, không cam kết hai socket vật lý cố định.

### Những thứ không nên suy từ `endpoint` event

- Không suy rằng POST endpoint luôn cùng path trên mọi server.
- Không lấy session ID trong URL làm bằng chứng xác thực người dùng.
- Không tự động gửi token tới một hostname khác được server không đáng tin trả về.
- Không đổi sang Streamable HTTP chỉ vì server có route `/mcp` ở nơi khác.
- Không suy rằng URL sống mãi; endpoint có thể gắn với một SSE session cụ thể.

## 4. Cấu hình Spring AI MCP Client khi phải kết nối server cũ

Spring AI hỗ trợ MCP Client để ứng dụng host kết nối MCP Server và sử dụng công cụ được công bố. Ở những dòng Spring AI còn hỗ trợ **legacy SSE**, auto-configuration có thể khai báo một kết nối dạng:

```yaml
spring:
  ai:
    mcp:
      client:
        sse:
          connections:
            legacy-stock:
              url: http://localhost:8080
```

Ý nghĩa cấu hình:

- `legacy-stock` là **tên logic** của một MCP Server mà host cần kết nối.
- `url` là địa chỉ **base server** trong cấu hình minh họa. Một số phiên bản client/transport có property riêng cho SSE endpoint hoặc mặc định mở `/sse` từ base URL; các phiên bản khác yêu cầu URL/path cụ thể.
- Starter MCP Client và transport SSE phù hợp phải có trong dependency. **Chỉ thêm YAML không bảo đảm kết nối** nếu phiên bản Spring AI/MCP SDK không còn hỗ trợ loại transport này.
- Khi áp dụng, cần kiểm tra request GET thực tế gửi tới path nào và server cũ công bố POST endpoint nào; không sửa URL theo suy đoán.

**Quan trọng:** đây là cấu hình **phía host/client**, không phải cấu hình cho MCP Server. Đừng nhầm `spring.ai.mcp.client.sse` với cấu hình server qua Streamable HTTP hoặc server STDIO.

### Dependency và tính tương thích

Một ứng dụng Spring AI cần Spring Boot và **MCP Client starter phù hợp phiên bản**. Tùy release, starter có thể mang tên nhóm `spring-ai-starter-mcp-client` và sử dụng transport bên dưới của MCP Java SDK. Không trộn một ví dụ cấu hình của Spring AI phiên bản cũ với BOM và SDK của phiên bản mới nếu chưa kiểm chứng.

Trước khi chọn dependency, xác minh:

1. Release Spring AI đang dùng **còn có auto-configuration SSE legacy** hay không.
2. Loại transport Java mà starter gọi **có hiểu event `endpoint`** hay không.
3. Server cũ dùng phiên bản MCP nào, có thực sự đáp ứng initialize không.
4. Tùy chọn path SSE, URL base, HTTP headers, HTTP client, timeout và cơ chế xác thực có thể cấu hình ở đâu.
5. Host có thể dùng chính sách restart/reconnect nào mà không tạo vòng retry vô hạn.

Nếu bản mới không còn hỗ trợ transport, cần **giữ adapter/client tương thích trong phạm vi vận hành được kiểm soát** hoặc nâng cấp server; đừng cố gửi các request Streamable HTTP tới legacy SSE endpoint và xem lỗi là do tools.

### Mẫu Java theo kiến trúc MCP Client

Một số dòng MCP Java SDK có transport HTTP SSE client chuyên dụng, thường được gọi gần với `HttpClientSseClientTransport`. Ví dụ sau chỉ trình bày **chuỗi API theo ý tưởng**; chữ ký builder, loại client và cách đóng phải được xác nhận ở phiên bản SDK thực tế.

```java
// PSEUDOCODE KIẾN TRÚC - không cam kết biên dịch với mọi SDK.
//
// var transport = HttpClientSseClientTransport.builder(baseUrl)
//         .sseEndpoint("/sse") // nếu bản SDK cho cấu hình path
//         .build();
//
// var client = McpClient.async(transport)
//         .clientInfo("spring-ai-host", "1.0")
//         .build();
//
// try {
//     var initializeResult = client.initialize().block();
//     // Kiểm tra capabilities của server sau initialize.
//     var toolsResult = client.listTools().block();
//     // Chỉ đưa các tool đã được host phê duyệt vào ChatClient.
// } finally {
//     // Đóng client và transport theo API của SDK version.
// }
```

Nếu dự án dùng **Spring AI auto-configuration**, hãy ưu tiên sử dụng lifecycle/bean do starter tạo thay vì đồng thời dựng một client SDK thứ hai cho cùng kết nối. Mục tiêu của ví dụ là phân biệt **transport chịu trách nhiệm GET/POST SSE** với **MCP Client chịu trách nhiệm initialize và các lời gọi MCP**.

## 5. Tích hợp tool của legacy server với ChatClient

Một server cũ vẫn có thể công bố `tools/list` và đáp ứng `tools/call` theo hợp đồng MCP mà phiên bản đó hỗ trợ. Spring AI MCP Client có thể chuyển công cụ tương thích thành callback cho `ChatClient`, tùy starter/SDK đang dùng.

Luồng dữ liệu:

```mermaid
flowchart LR
    U["Câu hỏi người dùng"] --> C["Spring AI ChatClient"]
    C --> MODEL["LLM đề xuất tool"]
    MODEL --> HOST["Host kiểm tool được phép"]
    HOST --> MCP["MCP Client legacy SSE"]
    MCP -->|"POST tools/call"| SRV["MCP Server cũ"]
    SRV -->|"SSE event: message"| MCP
    MCP --> HOST
    HOST --> C
```

Ví dụ host hỏi “Mã `BOOK-01` còn bao nhiêu hàng?”. Server công bố tool `lookup_stock` và input schema yêu cầu `sku`. Host có thể đưa callback đã được duyệt cho `ChatClient`:

```java
// MẪU ĐIỂM TÍCH HỢP: approvedMcpTools là các callback
// được lấy và lọc qua MCP Client starter tương thích.
ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedMcpTools)
        .build();

String answer = chatClient.prompt()
        .user("Kiểm tra tồn kho mã BOOK-01")
        .call()
        .content();
```

Đoạn trên **không tự tạo kết nối SSE** và không thể hiện cách lấy `approvedMcpTools` của từng release; nó chỉ cho thấy **điểm ghép giữa host và công cụ MCP**. Trước khi thử ChatClient, hãy dùng MCP Client/Inspector trực tiếp để xác nhận `initialize`, `tools/list` và `tools/call` đã hoạt động.

Phải phân biệt:

- **Server công bố tool:** tên, mô tả và schema xuất hiện trong `tools/list`.
- **Host cho phép tool:** người dùng/phiên chat được tiếp cận callback nào.
- **Server cho phép hành động:** kiểm quyền đối với tài nguyên, tenant và thao tác nghiệp vụ.

Một tool được server cũ công bố không đương nhiên an toàn để bật cho mọi LLM. Khi nối nguồn cũ vào hệ thống mới, cần rà soát quyền và input schema chặt hơn, không chỉ kiểm tra endpoint có phản hồi.

## 6. Quản lý vòng đời một MCP Client legacy SSE

MCP Client không chỉ tạo HTTP request một lần. Nó phải quản lý **phiên MCP và trạng thái kết nối transport** trong suốt thời gian host sử dụng công cụ.

### Các trạng thái vận hành nên theo dõi

```mermaid
stateDiagram-v2
    [*] --> Configured
    Configured --> Connecting: GET /sse
    Connecting --> EndpointKnown: nhận event endpoint
    EndpointKnown --> Initializing: POST initialize
    Initializing --> Ready: initialize result + initialized
    Ready --> Ready: tools/list, tools/call...
    Ready --> Disconnected: SSE mất / HTTP lỗi
    Connecting --> Failed: GET thất bại
    Initializing --> Failed: timeout / protocol error
    Disconnected --> Connecting: retry có giới hạn
    Failed --> Connecting: retry khi nguyên nhân phục hồi
    Ready --> Closing: ứng dụng đóng
    Disconnected --> Closing: ứng dụng đóng
    Failed --> Closing: ứng dụng đóng
    Closing --> [*]
```

Các trạng thái là **mô hình điều phối gợi ý**, không phải tên enum chính thức của MCP SDK.

### Khởi động

- Đọc cấu hình server URL, TLS, timeout, credentials và danh sách server được phép.
- Mở GET SSE stream; kiểm tra HTTP status và `Content-Type: text/event-stream`.
- Đợi `endpoint` event hợp lệ trong thời gian giới hạn; kiểm tra URL chỉ về server được tin cậy.
- Gửi `initialize` qua POST; đợi JSON-RPC response trên SSE, kiểm tra `protocolVersion` và capabilities.
- Gửi `notifications/initialized` theo vòng đời MCP đã thương lượng.
- Chỉ khi kết nối sẵn sàng, host mới quảng bá tools/resources/prompts tương thích cho các tác vụ.

**Timeout của GET SSE khác timeout đọc một response HTTP bình thường:** stream có thể sống lâu mà không kết thúc body. Nếu HTTP client áp timeout tổng thể ngắn cho toàn bộ GET stream, kết nối sẽ bị cắt dù server hoạt động bình thường. Cần cấu hình **connect timeout**, **heartbeat/idle/read timeout** và **timeout từng lời gọi** phù hợp.

### Đang phục vụ yêu cầu

Client gửi từng request JSON-RPC qua POST, ghi nhớ `id` và đợi kết quả cùng `id` xuất hiện trên SSE. Nếu nhiều request đồng thời, phải ghép phản hồi đúng, không dựa vào thứ tự kết quả về.

Phản hồi HTTP của POST chỉ cho biết **message đã được HTTP endpoint nhận ở mức nào**; nó không chứng minh handler đã hoàn tất. Một `202 Accepted` không chứa body JSON là hành vi có thể đúng.

### Đóng

Khi ứng dụng host dừng hoặc bỏ kết nối, cần:

- Dừng nhận yêu cầu MCP mới.
- Xử lý hoặc hủy những request đang chờ theo chính sách.
- Đóng MCP Client/transport đúng API SDK để giải phóng SSE stream và HTTP connections.
- Dọn callback/registry mà host gắn với phiên cũ nếu không còn hợp lệ.
- Tránh giữ token, session ID hoặc handler references của kết nối đã kết thúc.

Không tự phát một JSON-RPC method có tên `shutdown` nếu SDK/giao thức được dùng không định nghĩa phương thức đó. **Đóng transport và vòng đời server** phải theo API của SDK và hợp đồng phiên bản.

## 7. Mất kết nối, reconnect và retry an toàn

MCP Client dùng legacy SSE phụ thuộc vào **một receive stream liên tục**. Khi stream đứt, phải coi trạng thái phiên **có thể đã thay đổi**.

### Đừng giữ nguyên message endpoint một cách vô điều kiện

Nếu GET SSE mới trả:

```text
event: endpoint
data: /message?sessionId=new-session-456

```

thì URL POST cũ chứa `sessionId=example-session-123` không nhất thiết còn hợp lệ. Tùy implementation, session cũ có thể đã bị thu hồi, mất handler đăng ký hoặc không còn gắn với stream mới.

Một chiến lược bảo thủ:

1. Đánh dấu client hiện tại là **không sẵn sàng**.
2. Dừng cấp quyền gọi mới qua session cũ và ghi nhận các request đang chờ.
3. Đóng hoặc hủy kết nối lỗi theo API SDK.
4. Thử kết nối lại bằng **exponential backoff có jitter và giới hạn số lần**, tránh tạo cơn bão reconnect.
5. Nhận `endpoint` event mới và **khởi tạo MCP lại nếu session đã thay đổi**.
6. Làm mới capabilities và danh mục tool/resource/prompt cần thiết trước khi host gọi tiếp.
7. Chỉ retry lời gọi nghiệp vụ khi đã đánh giá tính **idempotent** hoặc xác minh trạng thái thực thi.

Không có một cơ chế **replay đầy đủ, bảo đảm mọi message** được hỗ trợ chung cho mọi legacy SSE server. SSE có thể có `id`/`Last-Event-ID` theo chuẩn chung, nhưng **không suy ra SDK MCP cũ và server đã hỗ trợ phục hồi yêu cầu bằng cách đó**.

### Vì sao không retry mù tool ghi dữ liệu?

Một tình huống:

- Client POST `tools/call` cho tool `reserve_stock`.
- Server đã ghi dữ liệu giữ hàng.
- SSE stream đứt trước khi JSON-RPC result tới client.
- Host nhìn thấy timeout và POST lại cùng request.

Hậu quả có thể là **giữ hàng hai lần**. Đây là vấn đề phân phối phản hồi giữa hai kênh, không phải bằng chứng thao tác chưa thực hiện.

Với tool chỉ đọc, retry giới hạn có thể phù hợp; với tool ghi, nên dùng idempotency key, transaction hoặc API truy vấn trạng thái và trả cho người dùng tình trạng “chưa xác định” khi chưa có bằng chứng. Không để LLM tự hứa thao tác đã thành công khi chưa nhận kết quả đáng tin cậy.

### Theo dõi sức khỏe kết nối

Những tín hiệu đáng đo:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Thời gian mở GET SSE và nhận `endpoint`. | Phát hiện lỗi route/transport sớm. |
| Thời gian `initialize` đến khi có result. | Phân biệt startup với thời gian tool. |
| Tỷ lệ đứt SSE và reconnect. | Độ ổn định đường receive. |
| Số request JSON-RPC đang chờ. | Phát hiện treo hoặc nghẽn kênh. |
| Thời gian POST acknowledgement. | Phát hiện lỗi gửi tới message endpoint. |
| Thời gian từ POST tới SSE result. | Độ trễ xử lý MCP nghiệp vụ. |
| Tỷ lệ 401/403/404/405/5xx. | Lỗi auth, session, route, method và upstream. |
| Lỗi ghép `id` hoặc parse SSE. | Bất nhất framing/phiên. |

Không log nguyên session URL có token, cookies, payload dữ liệu riêng tư hoặc toàn bộ `tools/call` chứa thông tin nhạy cảm. Sử dụng correlation ID và che những phần nhạy cảm.

## 8. Kiểm thử bằng curl để hiểu luồng cũ

**`curl` có ích để xem headers và SSE events, nhưng không tự thay thế một MCP Client hoàn chỉnh**. Thao tác bằng tay cần giữ một kết nối nhận sự kiện trong khi gửi POST bằng terminal khác.

### 8.1. Terminal A: mở stream

```bash
curl -i -N \
  -H "Accept: text/event-stream" \
  "http://localhost:8080/sse"
```

`-i` hiển thị headers, `-N` tắt buffering phía curl. Quan sát response `200 OK` và `Content-Type: text/event-stream`, rồi một event tương tự:

```text
event: endpoint
data: /message?sessionId=example-session-123

```

Nếu response là 404, trước hết xác minh server đang bật **legacy SSE endpoint** và URL/path đúng. Không thử đổi ngẫu nhiên sang `/mcp` rồi kết luận đã kết nối cùng transport.

### 8.2. Terminal B: POST initialize

Sử dụng **endpoint và session ID thật** nhận từ Terminal A. Ví dụ sau dùng giá trị minh họa chỉ để chỉ ra cú pháp:

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"manual-curl-client","version":"1.0"}}}'
```

Nếu Terminal B nhận HTTP 202 nhưng body rỗng, **quay lại Terminal A** để tìm `event: message` có JSON-RPC response `id:1`. 202 không đồng nghĩa initialize thành công; cần nhìn kết quả có cùng request ID trên SSE.

Tiếp theo, POST `notifications/initialized` và `tools/list` (theo khả năng server và đúng trình tự):

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","method":"notifications/initialized"}'

curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

Kết quả danh sách tools sẽ xuất hiện trong SSE stream ở Terminal A. Nếu server dùng xác thực, hãy cấp header/cookie phù hợp **cho cả GET SSE và POST message** theo policy, không chỉ một chiều.

### 8.3. POST tools/call

Giả sử `tools/list` đã trả tool `lookup_stock`:

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"lookup_stock","arguments":{"sku":"BOOK-01"}}}'
```

Khi thành công, SSE có thể phát:

```text
event: message
data: {"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"BOOK-01 còn 12 sản phẩm"}],"isError":false}}

```

Đây là response **minh họa**. Tool có thể trả kết quả cấu trúc khác hoặc lỗi theo phiên bản. Hãy đối chiếu `id=3`, chứ không xem dòng 202 của POST là output nghiệp vụ.

### 8.4. Giới hạn của thao tác thủ công

- `curl` không quản lý đầy đủ state machine của MCP Client.
- Khi lệnh GET dừng, session POST có thể mất hiệu lực.
- Tự copy session ID vào terminal có rủi ro lộ ID trong lịch sử shell/log; không làm như vậy với production secrets.
- Nếu server yêu cầu token, Origin hoặc headers khác, ví dụ không có auth phải được bổ sung phù hợp.
- Ví dụ này giả định server hỗ trợ một thế hệ protocol cũ. Đừng dùng bản protocol không tương thích để đánh giá server “hỏng”.

Đối với kiểm thử hồi quy, nên sử dụng SDK client **có hỗ trợ legacy SSE**, kiểm tra cả việc nhận endpoint event và dispatch JSON-RPC results.

## 9. Bảo mật: hai URL và một session không tự tạo quyền

Legacy SSE tách kết nối nhận và kết nối gửi. Điều đó tạo ra những điểm cần bảo vệ rõ ràng:

### Xác thực cả hai chiều

- **GET SSE** phải giới hạn những client được phép mở stream và nhận dữ liệu server gửi.
- **POST message** phải kiểm tra auth và liên kết với **đúng phiên/đúng principal**.
- Token hoặc session ID nên được xử lý như thông tin nhạy cảm; không lưu vào log truy cập dạng raw nếu có thể tránh.
- Mỗi tool phải kiểm tra quyền thao tác và phạm vi dữ liệu ở **server/service**.

Một `sessionId` trong query string chỉ là định danh phiên của transport. **Nó không thay thế xác thực**, đặc biệt nếu URL có thể xuất hiện trong proxy log, trình duyệt, hệ thống telemetry hoặc bị phát tán.

### Kiểm soát URL nhận từ endpoint event

Client nhận URL qua một thông điệp do server cung cấp. Nếu client nối một đường dẫn tùy ý rồi POST credential tới địa chỉ khác, có thể tạo rủi ro đánh cắp token hoặc gửi dữ liệu nhạy cảm ra ngoài.

Cần:

- Chỉ kết nối tới **base URL/MCP Server được cấu hình và tin cậy**.
- Khi nhận endpoint event, chỉ chấp nhận path/URL nằm trong phạm vi origin và chính sách đã định nghĩa; kiểm soát scheme, host và port.
- Không chuyển header `Authorization` sang cross-origin URL tùy ý.
- Không cho phép DNS rebinding hoặc thay đổi đích dẫn đến mạng nội bộ/metadata service ngoài danh sách cho phép.
- Dùng HTTPS khi kết nối qua mạng không tin cậy; `http://localhost` chỉ phù hợp môi trường lab hoặc mạng đã bảo vệ theo chính sách.

### CORS, Origin và reverse proxy

Với client chạy trong browser, CORS có thể cần cấu hình cho GET SSE và POST JSON, kể cả preflight. Tuy nhiên, **CORS không phải xác thực**. Server cũng cần chính sách Origin phù hợp, nhất là khi bind localhost để phòng nguy cơ DNS rebinding.

Đối với reverse proxy:

- Bảo đảm `/sse` và message endpoint được route tới **cùng hệ thống quản lý session**.
- Nếu có nhiều instance server, cần thiết kế sticky routing hoặc session registry phù hợp; nếu không, POST có thể rơi vào instance không biết session vừa được tạo ở GET.
- Giữ `Content-Type: text/event-stream` và **không buffer SSE**.
- Không tự đặt response `Content-Type: application/json` cho SSE.
- Cân nhắc idle timeout, keepalive và chính sách giới hạn số stream đồng thời.
- Kiểm tra authentication không bị mất ở GET hay POST khi gateway rewrite.

Không mở rộng quyền của MCP Server cũ chỉ để giảm lỗi client: nếu server xử lý dữ liệu nhạy cảm, cần nâng mức bảo vệ trước khi đưa vào ứng dụng host hiện đại.

## 10. Chẩn đoán lỗi từ dấu hiệu nhận được

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| GET `/sse` trả **404**. | Sai path, proxy rewrite, hoặc server chỉ hỗ trợ Streamable HTTP. | Xác minh transport và endpoint thực tế của server. |
| GET `/sse` trả **405**. | Route không hỗ trợ GET, client gọi nhầm endpoint. | Kiểm method/route, không suy rằng mọi SSE ở `/mcp` là legacy. |
| GET trả 200 nhưng `Content-Type` không phải `text/event-stream`. | Proxy đổi header, đang nhận HTML/login/REST response. | Xem response headers/body và auth redirect. |
| GET có stream nhưng không nhận `endpoint` event. | Server chưa hoàn tất bắt tay, SSE parser không đọc event, proxy buffer. | Bật `-N`, kiểm log server, timeout và proxy buffering. |
| POST gửi `/message` nhưng trả **404**. | POST path sai, session sai hoặc đã hết hạn. | Dùng URL thật từ event, xem instance/session routing. |
| POST trả **202** nhưng caller báo timeout. | Client chờ JSON trong POST thay vì đọc SSE; hoặc handler/SSE gặp lỗi. | Theo dõi SSE `message` với cùng `id`. |
| `tools/list` không có phản hồi. | Initialize chưa hoàn tất, SSE đứt, request bị gửi sai session. | Kiểm thứ tự event và trạng thái kết nối. |
| `tools/list` trả danh sách rỗng. | Server không công bố tool hoặc quyền/catalog khác kỳ vọng. | Kiểm capabilities, đăng ký tool và quyền. |
| HTTP **401/403**. | Auth thiếu/hết hạn, scope/Origin bị từ chối. | Kiểm cả GET và POST; không dùng session ID thay auth. |
| Dữ liệu SSE đến thành một cục khi server hoàn tất. | Buffering ở proxy/HTTP client. | Tắt buffering, kiểm flush và thời gian từng event. |
| Kết nối liên tục bị cắt sau một khoảng cố định. | Idle timeout hoặc keepalive/heartbeat chưa phù hợp. | So timeout của proxy/client/server. |
| Nhiều request trả kết quả lẫn nhau. | Client ghép response theo thứ tự thay vì `id`, session bị trộn. | Kiểm correlation ID, tách session theo client. |
| Reconnect thành công nhưng tool bắt đầu báo lỗi. | Client dùng POST endpoint/capabilities cũ. | Làm mới endpoint và initialize/catalog theo phiên mới. |
| Lời gọi ghi bị lặp sau mất SSE. | Retry không idempotent. | Dùng kiểm tra trạng thái/idempotency trước retry. |

**Phân tích theo lớp:** nếu GET chưa mở được SSE thì lỗi đang ở transport/HTTP. Nếu đã có `endpoint` nhưng POST không tới đúng route, lỗi ở gửi message/session. Nếu `tools/list` hoạt động nhưng `tools/call` báo tham số sai, lỗi ở hợp đồng tool. Nếu tool đúng schema nhưng bị từ chối quyền, lỗi thuộc authorization; đừng sửa transport để né chính sách.

### HTTP status không phải kết quả nghiệp vụ

Một hệ thống cũ có thể trả `202 Accepted` cho POST. Đó là **acknowledgement HTTP**, không phải kết quả của `tools/call`. Trong mọi báo cáo lỗi/telemetry, cần tách:

1. HTTP request có được nhận không?
2. JSON-RPC request có được server dispatch không?
3. SSE result có quay về với đúng `id` không?
4. Tool có thành công hay `isError`/lỗi JSON-RPC báo thất bại?
5. Hệ thống nghiệp vụ đã có tác động gì trước khi timeout?

Sự tách biệt giúp tránh vừa báo lỗi giả vừa thực thi lại thao tác đã thành công.

## 11. Ma trận kiểm thử tương thích cho HTTP+SSE cũ

Một bộ kiểm thử tốt phải kiểm tra **đường hai kênh**, **vòng đời MCP**, **tool result** và **các tình huống session/ngắt mạng**. Unit test một Java service không chứng minh transport SSE cũ hoạt động.

| Ca | Kích hoạt | Kết quả mong đợi |
| --- | --- | --- |
| Tạo SSE stream | GET `/sse` với Accept SSE. | HTTP 200, response Content-Type SSE, stream không đóng sớm. |
| Nhận endpoint event | Server phát `event: endpoint`. | Client parse và chấp nhận URL POST trong phạm vi tin cậy. |
| Sai endpoint URL | Server thử cung cấp URL khác origin. | Client từ chối hoặc áp policy, không chuyển token sang origin lạ. |
| Initialize thành công | POST initialize rồi đọc SSE. | Nhận đúng result theo `id`; capabilities/protocolVersion hợp lệ. |
| Initialize sai protocol | Client/server không hỗ trợ phiên bản. | Lỗi tương thích rõ ràng, không tuyên bố client Ready. |
| Notification initialized | POST notification sau initialize. | Server nhận thông báo, có thể trả acknowledgement HTTP rỗng. |
| Khám phá tool | POST `tools/list`. | SSE trả danh mục, schema của tool phù hợp. |
| Gọi tool đọc | `tools/call` cho `lookup_stock`. | SSE trả result theo đúng `id` và đúng quyền. |
| Gọi đồng thời | Hai request với hai `id` khác nhau. | Client ghép kết quả theo `id`, không dựa vào thứ tự. |
| Tool không có quyền | SKU/tenant ngoài quyền caller. | Bị từ chối ở service, không tiết lộ dữ liệu. |
| POST session sai | Gửi POST với ID đã hết hạn. | Báo lỗi session; không dispatch tool sang phiên khác. |
| GET stream bị cắt | Ngắt mạng/kill SSE connection. | Client đánh dấu mất kết nối, không âm thầm nhận thêm request mới. |
| Reconnect | Mở SSE mới và nhận endpoint khác. | Client làm mới session và khởi tạo lại khi cần. |
| POST đã được nhận nhưng SSE mất | Mô phỏng mất response sau tool ghi. | Không retry mù, kiểm tra trạng thái/idempotency. |
| Reverse proxy buffering | Proxy gom dữ liệu SSE. | Phát hiện bằng độ trễ giữa event server và client. |
| Đường URL cũ | Server công bố `/messages` thay vì `/message`. | Client dùng URL nhận từ event, không hardcode path. |
| Auth tại cả hai endpoint | GET/POST thiếu hoặc sai token. | Chặn phù hợp ở từng kênh; không rò phiên/dữ liệu. |
| Chuyển sang server mới | Server chỉ hỗ trợ `POST /mcp` Streamable HTTP. | Legacy SSE client báo không tương thích; không tự coi `/mcp` là `/sse`. |

### Kịch bản kiểm thử hành vi

```text
Given: Spring AI MCP Client tương thích legacy HTTP+SSE
And:   MCP Server cũ công bố GET /sse và một POST message endpoint

When:  client mở GET SSE
Then:  nhận endpoint event và ghi lại URL gửi JSON-RPC

When:  client POST initialize đến URL vừa nhận
Then:  JSON-RPC result xuất hiện trên SSE stream
And:   client hoàn tất notifications/initialized

When:  client POST tools/list
Then:  SSE event message chứa danh sách tools và schema

When:  client POST tools/call id=17
Then:  SSE event tương ứng id=17 được ghép đúng
And:   host chỉ cho phép công cụ đã được phê duyệt

When:  SSE stream ngắt trong lúc tool ghi
Then:  client không tự khẳng định thao tác thành công hay thất bại
And:   không retry mù khi chưa có cơ chế chống lặp
```

Cần chạy ít nhất một integration test thật với **MCP Client dùng transport SSE cũ**. Chỉ chạy test bằng Streamable HTTP client không đủ, vì nó không kiểm tra event `endpoint` và luồng POST/SSE tách biệt.

## 12. Khi nào tiếp tục hỗ trợ, khi nào chuyển sang Streamable HTTP?

Giữ legacy HTTP+SSE **có điều kiện** khi server bên ngoài, ứng dụng đã triển khai hoặc quy trình vận hành chưa hỗ trợ nâng cấp. Điều đó khác với việc chọn legacy SSE cho một dự án mới.

### Kế hoạch chuyển đổi có kiểm soát

```mermaid
flowchart TD
    A["Kiểm kê server/client SSE cũ"] --> B["Xác định phiên bản MCP, auth, tools, resources, prompts"]
    B --> C{"Server và client hỗ trợ Streamable HTTP?"}
    C -->|Chưa| D["Giữ adapter SSE cũ có giới hạn<br/>vá bảo mật, timeout, đo lỗi"]
    D --> B
    C -->|Rồi| E["Thử Streamable HTTP ở môi trường song song"]
    E --> F["So sánh initialize, tools/list,<br/>tools/call, resources, prompts"]
    F --> G["Chuyển từng nhóm client,<br/>quan sát kết quả và lỗi"]
    G --> H["Ngừng endpoint SSE cũ theo lộ trình"]
```

Các bước quan trọng:

1. **Kiểm kê:** xác định client nào đang gọi `GET /sse`, POST endpoint nào được công bố và phiên bản MCP/SDK nào được pin.
2. **Bảo vệ trước khi đổi:** kiểm auth/Origin, TLS, session binding, timeout và quyền tool trên hệ thống đang chạy.
3. **Tạo đường mới:** triển khai Streamable HTTP endpoint độc lập (ví dụ `/mcp`) bằng server/SDK hỗ trợ; không mặc định bật đồng thời hai transport nếu chưa cấu hình chúng.
4. **Thử tương đương hợp đồng:** so sánh `tools/list`, `inputSchema`, `tools/call`, resources/prompts và lỗi nghiệp vụ giữa hai đường, không chỉ kiểm HTTP 200.
5. **Chuyển client:** đổi cấu hình transport sang Streamable HTTP ở từng nhóm host, không dùng SSE client cũ để gọi endpoint mới.
6. **Giữ quan sát:** đo tỷ lệ phiên lỗi, độ trễ, kết quả tool, timeout và duplicate actions.
7. **Kết thúc đường cũ:** khi không còn phụ thuộc, dừng `/sse`/message endpoint theo thông báo và lộ trình vận hành.

Có thể cần **dual transport** trong một giai đoạn, nhưng hai transport không tự chia sẻ session với nhau. Dù cùng công bố một tool, mỗi client vẫn phải khởi tạo đúng transport, tuân theo endpoint và session riêng của nó.

### Dấu hiệu không nên kéo dài legacy SSE

- SDK cũ không còn được duy trì hoặc không đáp ứng các yêu cầu bảo mật.
- Proxy/infrastructure thường xuyên cắt stream mà không thể chỉnh timeout/buffering.
- Session binding không an toàn, khó phân quyền hoặc khó quan sát kết quả.
- Số kết nối SSE dài hạn vượt khả năng hạ tầng.
- Server mới chỉ hỗ trợ Streamable HTTP và việc giữ adapter cũ gây nhiều lỗi hơn.
- Tool ghi quan trọng có nguy cơ duplicate mà hệ thống cũ không cho phép khắc phục.

Khi không thể chuyển ngay, nên cô lập kết nối trong một adapter hoặc client riêng với quyền tối thiểu và có kế hoạch loại bỏ rõ ràng.

## 13. Bài tập thực hành

Bạn vận hành một Spring AI host dùng `ChatClient` để hỗ trợ tra cứu đơn hàng. Một MCP Server đối tác cũ chỉ mở `GET /events` và phát:

```text
event: endpoint
data: /rpc/messages?sessionId=legacy-789

```

Server còn hỗ trợ một tool `get_order_status` nhận `orderId`. Tuy nhiên sau khi deploy qua reverse proxy, hệ thống xuất hiện bốn hiện tượng:

1. Client luôn POST tới `/message` và nhận 404.
2. Sau khi sửa URL, POST trả 202 nhưng ứng dụng vẫn chờ JSON trong POST rồi timeout.
3. Khi giữ kết nối SSE lâu, proxy ngắt sau một thời gian không có event.
4. Một tool `mark_order_dispatched` đã chạy nhưng mất SSE result; host retry và thay đổi trạng thái lần thứ hai.

**Yêu cầu:**

- Vẽ hai kênh GET và POST của legacy transport, chỉ ra vì sao `/events` và `/rpc/messages` đều cần được proxy route đúng.
- Giải thích cách lấy POST endpoint thực từ `event: endpoint` và kiểm soát URL đích an toàn.
- Mô tả cách client nhận JSON-RPC response từ `event: message` và ghép đúng `id`.
- Đề xuất cấu hình timeout/buffering/reconnect và cách xác định session mới sau khi kết nối lại.
- Thiết kế một cơ chế idempotency hoặc bước kiểm tra trạng thái trước khi retry `mark_order_dispatched`.
- Đưa ra lộ trình thử Streamable HTTP song song, bảo đảm client và server cùng hỗ trợ, đồng thời giữ nguyên quyền và hợp đồng tool.
- Liệt kê tối thiểu năm ca kiểm thử hồi quy trước khi đưa cấu hình mới vào vận hành.

**Tiêu chí đạt:** phân biệt được transport cũ với Streamable HTTP, không hardcode POST endpoint trái với event server công bố, không xem HTTP 202 là JSON-RPC result, kiểm soát session/credential và không retry mù tool ghi.

## Ghi nhớ

**HTTP+SSE cũ của MCP có hai hướng: GET một SSE stream để nhận `endpoint` và `message` events; POST các thông điệp JSON-RPC tới message URL do server công bố.** Client phải giữ SSE stream, ghép response theo JSON-RPC `id`, hoàn tất `initialize` rồi mới sử dụng tools/resources/prompts được hỗ trợ. Với Spring AI, hãy dùng transport/starter phù hợp phiên bản, giữ quyền truy cập và vòng đời client rõ ràng; `202 Accepted` của POST không thay thế kết quả nhận trên SSE. Chỉ duy trì transport cũ khi hệ thống còn phụ thuộc, kiểm thử đầy đủ, bảo vệ cả hai endpoint và chuyển sang **Streamable HTTP** khi có đường tương thích được xác minh.
