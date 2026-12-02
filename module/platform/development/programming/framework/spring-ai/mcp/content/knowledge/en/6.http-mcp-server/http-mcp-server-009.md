# Chuyển đổi từ transport HTTP SSE cũ và kiểm tra tương thích

Trong module **SPRING_AI_MCP**, Spring AI kết nối ứng dụng AI với **MCP Server** để dùng tools, resources và prompts thông qua hợp đồng Model Context Protocol (MCP). Khi triển khai MCP Server qua HTTP, một bài toán thường gặp là hệ thống đã sử dụng **HTTP+SSE (legacy)**, còn Client hoặc Spring AI/MCP Java SDK được nâng cấp lại hỗ trợ **Streamable HTTP**. Hai transport cùng sử dụng HTTP và có thể dùng Server-Sent Events (SSE), nhưng **không có cùng cơ chế endpoint, truyền request/response và quản lý session**.

Bài học thuộc chương **Triển khai MCP Server qua HTTP**. Mục tiêu là hiểu rõ sự khác biệt, lập phương án di trú có thể quay lui, kiểm tra tương thích Client–Server và xác nhận rằng các tính năng nghiệp vụ tiếp tục hoạt động qua `ChatClient` sau khi thay transport. Các ví dụ dùng một MCP Server giả lập cung cấp tool `lookup_order_status`, resource chính sách giao hàng và prompt trả lời khách hàng.

> **Phạm vi phiên bản:** MCP có các phiên bản giao thức và cách triển khai được cập nhật theo thời gian. HTTP+SSE là transport của các triển khai MCP đời trước; Streamable HTTP được giới thiệu trong đặc tả MCP ngày **2025-03-26**. Khi triển khai thực tế, hãy cố định phiên bản Spring Boot, Spring AI, MCP Java SDK và `protocolVersion` hai phía có thể dùng; đối chiếu reference đúng bản đã chọn. Không lấy một property, đường dẫn hoặc khả năng tương thích của bản này áp cho mọi bản khác.

## 1. Phân biệt transport với khả năng MCP

Transport trả lời câu hỏi **thông điệp MCP được chuyển thế nào**. Capability trả lời câu hỏi **Server hoặc Client hỗ trợ loại yêu cầu nào**. Thay HTTP+SSE bằng Streamable HTTP không tự thay đổi hợp đồng nghiệp vụ của `lookup_order_status` hoặc cấp thêm quyền cho LLM.

```mermaid
flowchart TD
    H["Ứng dụng AI<br/>Spring AI ChatClient"] --> A["MCP Client / ToolCallback adapter"]
    A --> T{"HTTP transport"}
    T --> O["HTTP+SSE legacy<br/>GET SSE + POST message endpoint"]
    T --> N["Streamable HTTP<br/>Một MCP endpoint<br/>POST, GET tùy hỗ trợ"]
    O --> S["MCP Server<br/>tools · resources · prompts"]
    N --> S
    S --> B["OrderService / PolicyResource / Prompt"]
```

Ví dụ hai triển khai có thể cùng công bố:

| Capability | Method MCP | Kết quả cần giữ khi di trú |
| --- | --- | --- |
| Liệt kê tools | `tools/list` | Có `lookup_order_status` và schema đúng |
| Gọi tool | `tools/call` | `orderId=A-1001` trả đúng trạng thái; kiểm soát quyền theo tenant |
| Liệt kê/đọc resource | `resources/list`, `resources/read` | URI và nội dung chính sách không thay đổi ngoài dự kiến |
| Liệt kê/lấy prompt | `prompts/list`, `prompts/get` | Prompt và schema đối số nhất quán |
| Thông báo thay đổi, progress | Các notification tương ứng khi capability hỗ trợ | Client nhận được đúng loại message nếu chức năng này được triển khai |

Một Client kết nối được nhưng không phát hiện tools có thể do **Server không công bố capability**, cấu hình đăng ký bean, phân quyền hoặc sai session. Không thể kết luận transport không hỗ trợ tools chỉ từ việc `tools/list` trả rỗng.

## 2. HTTP+SSE cũ vận hành thế nào?

Với **HTTP+SSE legacy**, Client thường thiết lập **một kết nối GET lâu dài** đến endpoint SSE của Server. Server trả sự kiện `endpoint` chứa URI mà Client cần dùng để **POST** những thông điệp từ Client về Server. Các phản hồi JSON-RPC và thông báo từ Server tới Client được gửi qua luồng SSE đã mở.

```mermaid
sequenceDiagram
    participant C as Legacy MCP Client
    participant S as HTTP+SSE MCP Server
    C->>S: GET /sse
    S-->>C: HTTP 200 text/event-stream
    S-->>C: event: endpoint; data: /messages?sessionId=...
    C->>S: POST /messages?sessionId=... (initialize)
    S-->>C: HTTP acknowledgment
    S-->>C: SSE event: message (initialize result)
    C->>S: POST /messages?sessionId=... (tools/list)
    S-->>C: SSE event: message (tools/list result)
    C->>S: POST /messages?sessionId=... (tools/call)
    S-->>C: SSE event: message (tools/call result)
```

Ví dụ dạng message qua luồng SSE cũ (endpoint chỉ để minh họa):

```text
event: endpoint
data: /messages?sessionId=demo-123

event: message
data: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"orders","version":"1.0.0"}}}
```

Đây là hai sự kiện ở **các thời điểm khác nhau** trên cùng luồng SSE; không phải một phản hồi JSON cố định. URI truyền trong sự kiện `endpoint` là thông tin được Server cũ đưa ra, không nhất thiết trùng `/messages` và không nên hardcode khi dùng Legacy Client.

### Hạn chế thực tế của mô hình cũ

- Client phải duy trì luồng SSE nhận phản hồi và biết nơi POST, tức có **hai đường giao tiếp HTTP** cho một phiên.
- Proxy, idle timeout, kết nối SSE bị cắt hoặc cấu hình buffering có thể khiến Client không nhận response dù request POST đã đến Server.
- Cơ chế endpoint được công bố qua SSE phải được Client hiểu; Client chỉ hỗ trợ Streamable HTTP thường **không thể thay URL** là dùng ngay được.
- Phiên, reconnect và cơ chế xác thực phụ thuộc phiên bản giao thức/SDK và chính Server legacy. Không nên mặc định session của HTTP+SSE giống session Streamable HTTP.

HTTP+SSE cũ vẫn có thể chạy đúng tools, resources, prompts. Vấn đề chuyển đổi nằm ở **giao thức vận chuyển và vòng đời HTTP**, không phải việc SSE không chứa được JSON-RPC.

## 3. Streamable HTTP thay đổi luồng thông điệp ra sao?

Trong **Streamable HTTP**, Server cung cấp một **MCP endpoint** cho việc trao đổi thông điệp HTTP. Client gửi các JSON-RPC request, notification và response được phép qua **HTTP POST** tới endpoint này. Khi Client gửi **request**, Server có thể phản hồi một thông điệp JSON-RPC dạng JSON hoặc một luồng `text/event-stream` tùy hợp đồng/triển khai. Với notification hoặc response từ Client, Server có thể chấp nhận mà không tạo JSON-RPC response tương ứng.

Khi phiên bản/Server hỗ trợ, **GET tới MCP endpoint** có thể mở luồng SSE để Server gửi thông điệp đến Client; Server cũng có thể từ chối GET phù hợp hợp đồng. **GET không bắt buộc** trong mọi mô hình sử dụng Streamable HTTP. Đừng áp dụng quy tắc “cứ dùng Streamable HTTP là luôn có một GET SSE nền”.

```mermaid
sequenceDiagram
    participant C as Streamable HTTP MCP Client
    participant S as Streamable HTTP MCP Server
    C->>S: POST /mcp (initialize)
    S-->>C: HTTP + JSON-RPC result (hoặc SSE response)
    C->>S: POST /mcp (notifications/initialized)
    S-->>C: HTTP 202/no JSON-RPC response khi phù hợp
    C->>S: POST /mcp (tools/list)
    S-->>C: JSON-RPC result
    C->>S: POST /mcp (tools/call)
    S-->>C: JSON-RPC result hoặc SSE stream
    opt Server hỗ trợ GET SSE
        C->>S: GET /mcp (Accept: text/event-stream)
        S-->>C: SSE stream khi phù hợp phiên và chính sách
    end
```

**Lưu ý về sơ đồ:** `/mcp` là URL minh họa. Đường dẫn, HTTP method khả dụng, hỗ trợ streaming và session phải được lấy từ cấu hình Server/SDK cụ thể. Các dòng `HTTP 202` chỉ mô tả một trường hợp chấp nhận message không cần JSON-RPC response theo quy tắc transport tương ứng.

### Bảng đối chiếu giao tiếp HTTP

| Đặc điểm | HTTP+SSE legacy | Streamable HTTP |
| --- | --- | --- |
| Điểm Client bắt đầu | Thường mở GET SSE | Thường gửi POST `initialize` |
| Cách Client tìm địa chỉ POST | Nhận `endpoint` event qua SSE | Dùng MCP endpoint đã cấu hình |
| Client gửi request JSON-RPC | POST vào message endpoint riêng | POST vào MCP endpoint |
| Server gửi response cho request | Thường qua SSE đang mở | JSON HTTP response hoặc SSE response tùy hợp đồng |
| Server gửi notification | SSE đang mở | Phụ thuộc stream, lifecycle, capability và version |
| GET SSE | Cần cho mô hình giao tiếp cũ | Tùy chọn, Server có thể không hỗ trợ |
| Quản lý session | Theo cơ chế của triển khai legacy | Có thể dùng `Mcp-Session-Id` khi Server hỗ trợ/chọn cấp session |
| Nhận diện phiên bản giao thức | `initialize` và convention của phiên bản cũ | `initialize`; một số phiên bản còn yêu cầu header `MCP-Protocol-Version` |
| Tương thích Client | Cần Client hỗ trợ transport legacy | Cần Client hỗ trợ Streamable HTTP |

**Điểm dễ nhầm:** HTTP response có `200` không chứng minh công cụ thực thi thành công. JSON-RPC có thể chứa `error`, hoặc `tools/call` trả `result.isError=true`. Cần phân loại lỗi ở đúng tầng.

## 4. Từ HTTP+SSE sang Streamable HTTP không chỉ là đổi URL

Một yêu cầu di trú từ:

```text
GET  https://old.example.internal/sse
POST https://old.example.internal/messages?sessionId=...
```

sang:

```text
POST https://new.example.internal/mcp
GET  https://new.example.internal/mcp   (chỉ khi Server hỗ trợ SSE GET)
```

đòi hỏi thay đổi các thành phần sau:

1. **HTTP Client transport:** cách Client gửi message, nhận response JSON hoặc stream SSE, tương quan JSON-RPC `id` và theo dõi kết nối.
2. **HTTP Server transport:** endpoint nhận POST, xử lý `Content-Type`/`Accept`, phản hồi request/notification và quản lý SSE tương ứng.
3. **Khởi tạo và phiên:** `initialize`, `protocolVersion`, capability, header session khi có, thông báo initialized và kết thúc phiên.
4. **SDK và Starter:** Spring AI/MCP Java SDK phải có đúng transport implementation và cách auto-configuration hỗ trợ cho version được chọn.
5. **Hạ tầng:** gateway, proxy, ingress, TLS, timeout, giới hạn request, streaming, authentication, metrics và log.
6. **Kiểm thử nghiệp vụ:** công cụ, resource, prompt, tenant isolation, schema, error và idempotency phải tiếp tục hoạt động.

Không nên thực hiện di trú theo cách thay toàn bộ Spring AI version, transport, tool schema, chính sách quyền và model trong cùng một lần phát hành: khi lỗi xảy ra sẽ rất khó xác định lớp chịu trách nhiệm. Hãy ghi snapshot hợp đồng trước khi đổi transport và chỉ đổi từng nhóm thay đổi có thể kiểm chứng.

## 5. Ma trận tương thích Client–Server trước khi triển khai

**Transport phải tương ứng ở hai phía.** Bảng sau mang tính thiết kế; hỗ trợ thực tế còn tùy phiên bản SDK và cấu hình từng ứng dụng.

| MCP Client | Server HTTP+SSE cũ | Server Streamable HTTP | Server hỗ trợ cả hai |
| --- | --- | --- | --- |
| **Chỉ hỗ trợ legacy HTTP+SSE** | Có thể tương thích khi phiên bản, auth và endpoint phù hợp | **Không tương thích trực tiếp theo transport** | Dùng legacy endpoint nếu Server vẫn công bố |
| **Chỉ hỗ trợ Streamable HTTP** | **Không tương thích trực tiếp theo transport** | Có thể tương thích khi phiên bản và capability phù hợp | Dùng Streamable HTTP endpoint |
| **Hỗ trợ cả hai transport** | Dùng adapter legacy | Dùng Streamable HTTP | Chọn transport theo cấu hình/chính sách, không đoán ngầm |
| **Spring AI MCP Client Starter** | Cần xác minh Client version có legacy transport và cấu hình tương ứng | Cần xác minh Streamable HTTP được hỗ trợ trong version | Kiểm thử từng connection; không kết luận từ tên artifact |

Một kết nối cần hai lớp tương thích:

- **Transport compatibility:** Client và Server đồng ý cách mở kết nối, URL, method HTTP, content type, stream và session.
- **Protocol compatibility:** hai đầu thương lượng phiên bản MCP hợp lệ, hiểu method/capability và schema dùng trong phiên.

Nếu transport không tương thích, có thể không tới bước `initialize`. Nếu transport hoạt động nhưng `initialize` bị từ chối hoặc capability không phù hợp, nguyên nhân ở **contract/protocol**. Nếu `initialize` và `tools/list` thành công nhưng một tool lỗi, cần đọc thêm **tool result** và log nghiệp vụ.

### Trạng thái thực tế cần ghi lại

Mỗi cặp Client–Server cần một phiếu riêng:

```yaml
# Phiếu kiểm kê tùy biến cho dự án (không phải Spring AI application.yml)
connectionId: orders-gateway
client:
  springAiVersion: "<version>"
  mcpJavaSdkVersion: "<version>"
  transportsSupported: ["streamable-http"]
server:
  springBootVersion: "<version>"
  springAiVersion: "<version>"
  mcpJavaSdkVersion: "<version>"
  transportsEnabled: ["http-sse-legacy", "streamable-http"]
  endpoints:
    legacySse: "/sse"
    legacyMessage: "<endpoint-do-Server-cong-bo>"
    streamableHttp: "/mcp"
negotiatedProtocolVersion: "<gia-tri-initialize-thuc-te>"
capabilitiesVerified: ["tools", "resources", "prompts"]
authModel: "<co-che-duoc-kiem-thu>"
```

Đây là dữ liệu ghi nhận phục vụ di trú; các khóa trên **không** tự động được Spring Boot Starter đọc. Không lưu token thực, cookie hoặc session ID nhạy cảm trong file kiểm kê.

## 6. Kiểm kê Spring AI Starter và MCP Java SDK

Spring AI tích hợp với **MCP Java SDK** để thực thi MCP Server/Client và đưa tool có thể gọi vào `ChatClient`. Spring Boot Starter giúp lắp ráp SDK và bean theo cấu hình.

Những họ starter phổ biến bao gồm:

| Vai trò | Artifact thường gặp | Cần xác minh |
| --- | --- | --- |
| MCP Server HTTP với Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Transport HTTP nào được version đó hỗ trợ; endpoint, session, synchronous/reactive mode |
| MCP Server HTTP với WebFlux | `spring-ai-starter-mcp-server-webflux` | Hỗ trợ Streamable HTTP, SSE, lifecycle và backpressure của version đó |
| MCP Client cơ bản | `spring-ai-starter-mcp-client` | Danh sách transport Client và cấu hình connection chính xác |
| MCP Client WebFlux | `spring-ai-starter-mcp-client-webflux` | Transport HTTP và hỗ trợ streaming ở bản đang sử dụng |
| Tool integration | `ToolCallbackProvider`/MCP adapters, `ChatClient` | Callback phát hiện từ Server đã được đưa cho `ChatClient` chưa |

**Tên starter không cho biết đầy đủ transport được bật.** Một phiên bản có thể có cấu hình để chọn HTTP+SSE hay Streamable HTTP; phiên bản khác có thể dùng property/giá trị mặc định khác. Hãy đối chiếu tài liệu cấu hình **đúng dependency version**, kiểm tra dependency tree trong dự án khi thực hành (ngoài phạm vi bài viết), và xác nhận hành vi bằng HTTP request thực tế.

### Ví dụ cấu hình Server và code tool không phụ thuộc transport

Một Spring Boot Server có thể khai báo logic nghiệp vụ bằng Spring AI tool callback:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Tra cứu trạng thái đơn hàng trong phạm vi được cấp quyền")
    public String lookupOrderStatus(
            @ToolParam(description = "Mã đơn hàng, ví dụ A-1001")
            String orderId) {

        // Minh họa: trong ứng dụng thật lấy principal đáng tin cậy
        // từ ngữ cảnh request, validate và gọi OrderService.
        if ("A-1001".equals(orderId)) {
            return "IN_TRANSIT";
        }
        return "NOT_FOUND";
    }
}
```

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

Cùng một tool logic có thể được MCP Server công bố qua transport khác nhau. Tuy nhiên, **bean không bảo đảm đã được công bố**: phải kiểm tra `tools/list` và `tools/call` từ đúng endpoint của phiên bản Starter.

Một số property định danh Server trong các dòng Spring AI dùng dạng:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
```

Đoạn cấu hình này **chưa chọn transport**. Để chạy WebMVC/WebFlux Streamable HTTP, cần dependency, cấu hình transport/endpoint và cơ chế bảo mật phù hợp tài liệu của phiên bản được chọn. Không đưa các property tự suy đoán như `spring.ai.mcp.server.transport: streamable` vào production khi chưa đối chiếu reference.

### Tại sao cần test trực tiếp trước ChatClient?

`ChatClient` có thể trả một câu trả lời bằng suy luận của mô hình dù MCP Client chưa hoạt động. Vì vậy, theo thứ tự nên kiểm tra:

1. HTTP endpoint và handshake MCP.
2. `tools/list` và `tools/call` với input đã biết.
3. `resources/list`/`resources/read` và `prompts/list`/`prompts/get` khi Server hỗ trợ.
4. Lỗi auth, schema, timeout, stream.
5. Cuối cùng mới xác nhận model thực sự yêu cầu tool qua `ChatClient`.

## 7. Kiểm tra Streamable HTTP bằng request minh họa

Giả sử MCP endpoint thử nghiệm là `https://localhost:8443/mcp`. Các lệnh dưới đây minh họa **hình dạng thông điệp**, không phải bộ lệnh chắc chắn chạy với mọi Server: URL, TLS, header bắt buộc, định dạng response và session thay đổi theo version/cấu hình.

### Bước 1 — Gửi initialize

```http
POST /mcp HTTP/1.1
Host: localhost:8443
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <test-token>

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "migration-checker",
      "version": "1.0.0"
    }
  }
}
```

Server trả `initialize` result chứa `protocolVersion`, `capabilities` và `serverInfo`. Tùy cấu hình, Server có thể cấp session ID qua header `Mcp-Session-Id`. Đây là **ví dụ handshake theo một phiên bản cụ thể**; khi chạy thật phải dùng phiên bản Client hỗ trợ và giá trị Server thương lượng.

### Bước 2 — Xử lý session và protocol header theo version

Trong Streamable HTTP, nếu Server cấp `Mcp-Session-Id`, Client cần mang session ID đó trên những request tiếp theo theo hợp đồng version đang dùng. Một số phiên bản còn quy định `MCP-Protocol-Version` ở HTTP header sau initialize; hãy dùng phiên bản **đã thương lượng**, không hardcode theo tài liệu ví dụ.

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: <session-id-server-cap>
MCP-Protocol-Version: 2025-03-26

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

**Lưu ý:** chỉ gửi `Mcp-Session-Id` khi có session đã được Server cấp. Cách yêu cầu/kiểm tra `MCP-Protocol-Version` phụ thuộc spec version và implementation. Không dùng chuỗi `<session-id-server-cap>` làm giá trị thật. Nếu Server từ chối session không hợp lệ hoặc hết hạn, Client phải xử lý tái khởi tạo theo hợp đồng thay vì tự tái sử dụng ID cũ vô hạn.

### Bước 3 — Gọi công cụ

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

Phản hồi thành công có thể là JSON-RPC result:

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

Nếu Server gửi phản hồi bằng SSE, Client phải **đọc các event và tái lập message JSON-RPC** tương ứng, không coi toàn bộ SSE stream là một chuỗi JSON duy nhất. Với `Accept: application/json, text/event-stream`, Server có thể chọn dạng hợp lệ phù hợp request và transport.

### Bước 4 — Phân biệt ba lớp lỗi

| Quan sát | Lớp lỗi | Hướng xử lý |
| --- | --- | --- |
| Không kết nối, TLS failure, HTTP 502 không có response MCP | Transport/hạ tầng | Kiểm tra ingress, port, certificate, upstream, timeout |
| JSON-RPC response có `error.code=-32601` | Giao thức/method không được hỗ trợ | Kiểm tra version, capability, đúng method |
| JSON-RPC response có `error.code=-32602` | Lỗi parameters/contract | Đối chiếu schema và phiên bản |
| JSON-RPC `result.isError=true` | Tool đã trả kết quả lỗi có kiểm soát | Xem xử lý nghiệp vụ, cân nhắc retry theo tính chất tool |
| HTTP 401/403 trước khi xử lý MCP | Xác thực/ủy quyền HTTP | Kiểm tra danh tính, scope, policy, token |
| HTTP 404 khi mang session ID đã hết hiệu lực | Session/transport có thể bị vô hiệu | Xác minh response theo spec/version, tạo phiên mới khi phù hợp |
| SSE không có event hoặc bị cắt | Streaming/lifecycle | Kiểm tra proxy buffering, idle timeout, session và listener |

**Quan trọng:** mất response sau một tool ghi dữ liệu **không chứng minh thao tác chưa xảy ra**. Trước khi retry phải xác minh trạng thái hoặc sử dụng idempotency key.

## 8. Lộ trình chuyển đổi có thể kiểm soát và quay lui

Một quá trình di trú nên chia thành những cổng kiểm tra rõ ràng, với dữ liệu và hành vi của Server cũ làm baseline.

```mermaid
flowchart TD
    A["1. Kiểm kê Client/Server,<br/>version, endpoint, capability"] --> B["2. Ghi baseline legacy<br/>tools/resources/prompts, auth, lỗi"]
    B --> C["3. Dựng Streamable HTTP<br/>ở endpoint riêng"]
    C --> D["4. Test hợp đồng trực tiếp<br/>qua MCP Client phù hợp"]
    D --> E{"Tất cả điều kiện bắt buộc<br/>PASS?"}
    E -->|Không| F["Sửa hoặc quay về legacy;<br/>giữ route đang hoạt động"]
    F --> D
    E -->|Có| G["5. Chuyển nhóm Client thí điểm"]
    G --> H["6. Quan sát và tăng tỷ lệ dùng mới"]
    H --> I{"Client legacy<br/>còn phụ thuộc?"}
    I -->|Có| J["Duy trì endpoint cũ<br/>có thời hạn và kiểm soát"]
    I -->|Không| K["7. Ngừng endpoint cũ<br/>sau kiểm tra cuối"]
```

### Giai đoạn 1 — Kiểm kê phụ thuộc

Thu thập **bằng chứng đang chạy** cho từng Client:

- Spring AI version, MCP Java SDK version và `protocolVersion` được thương lượng.
- Kiểu transport: legacy HTTP+SSE, Streamable HTTP hay SDK hỗ trợ cả hai.
- URL GET SSE cũ, message endpoint được công bố; hoặc MCP endpoint mới.
- Phương thức xác thực, session, timeout, proxy, quyền truy cập và tenant.
- Tập tools/resources/prompts, schema arguments, cấu trúc content, notification và error.

Định nghĩa các Client cũ chưa thể nâng ngay, ví dụ ứng dụng desktop cài sẵn SDK legacy. Với nhóm này phải giữ endpoint tương thích trong thời gian chuyển tiếp hoặc cung cấp phiên bản Client mới.

### Giai đoạn 2 — Chụp baseline giao thức

Dùng một MCP Client thật trên HTTP+SSE để lưu kết quả:

| Phép đo baseline | Ví dụ kỳ vọng |
| --- | --- |
| `initialize` | Thành công và có phiên bản giao thức rõ |
| `tools/list` | Có `lookup_order_status` đúng schema |
| `tools/call` cho `A-1001` | `IN_TRANSIT` |
| `resources/read` chính sách | Nội dung cố định được cấp quyền |
| `prompts/get` | Template và arguments đúng |
| Không có quyền tenant | Không lộ dữ liệu ngoài phạm vi |
| Input sai | Bị từ chối với kiểu lỗi quan sát được |
| Tool backend lỗi | Result lỗi hoặc cách ánh xạ lỗi được ghi nhận |
| Mất kết nối SSE | Client và Server ghi nhận lỗi, tài nguyên được dọn |

Chụp cả **thời gian đáp ứng, session lifecycle và pattern reconnect**. Baseline là cơ sở để chứng minh di trú đã giữ hành vi, không chỉ chứng minh Server mới khởi động.

### Giai đoạn 3 — Dựng Streamable HTTP song song

Nếu phiên bản SDK/Starter cho phép, duy trì legacy route và mở **endpoint Streamable HTTP riêng** để Client thí điểm. Đây là lựa chọn vận hành của dự án, **không phải** bảo đảm một Starter tự đồng thời phục vụ hai transport.

Các phương án triển khai:

1. **Một tiến trình hỗ trợ hai transport:** chỉ áp dụng khi SDK/Starter của phiên bản thực sự cho phép cấu hình như vậy và đã test session, bean, security.
2. **Hai adapter HTTP trước cùng business service:** có thể tách ứng dụng/instance; tool handlers cần dùng cùng logic nghiệp vụ để tránh lệch hợp đồng.
3. **Nâng cả Client và Server trong một phạm vi riêng:** dùng khi không cần duy trì Client cũ; vẫn cần rollback và khả năng khởi động lại.

Đừng cho hai Server thử nghiệm cùng thực hiện thao tác ghi lên dữ liệu sản xuất trong khi chưa xác minh idempotency và quyền. Trong môi trường lab nên dùng fixture, tài khoản kiểm thử và backend cô lập.

### Giai đoạn 4 — Kiểm thử trực tiếp và tích hợp ChatClient

Trước tiên gọi `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get` trực tiếp. Sau đó xác minh ứng dụng Spring AI đã gắn tool callback từ MCP Client vào `ChatClient` và model thật sự chọn tool, nhận tool result, trả đúng dữ liệu.

Resource và prompt không mặc định trở thành `ToolCallback`; ứng dụng phải chủ động sử dụng đúng API MCP và chèn kết quả vào luồng xử lý khi cần.

### Giai đoạn 5 — Chuyển Client và giám sát

Ưu tiên chuyển một Client thí điểm, rồi mở dần theo nhóm. Theo dõi:

- Tỷ lệ `initialize` thành công theo transport/version.
- Tỷ lệ `tools/call` thành công, JSON-RPC error, tool `isError`, timeout.
- HTTP 401/403/404/5xx, session bị hết hạn, reconnect và SSE disconnect.
- Thời gian phản hồi, số session/stream đồng thời, số tác vụ còn chạy.
- Số Client còn gọi legacy endpoint và ngày chốt ngừng hỗ trợ.

Nếu phát hiện lỗi giao thức hoặc quyền, chuyển Client thí điểm về **endpoint legacy đã xác minh** và phân tích; không đổi ngược dữ liệu ghi một cách tùy tiện.

### Giai đoạn 6 — Ngừng transport cũ

Chỉ tắt legacy route khi:

- Không còn Client được hỗ trợ đang kết nối qua legacy endpoint.
- Khả năng, bảo mật và thao tác ghi đã PASS trên Streamable HTTP.
- Có kế hoạch xử lý phiên đang chạy và thông báo thời điểm ngừng.
- Gateway/monitoring đã cập nhật URL và metrics, không có route phụ bị bỏ quên.
- Có bước xác nhận cuối cùng rằng Client mới không phụ thuộc SSE endpoint cũ.

Với phiên legacy đang hoạt động, việc xóa endpoint đột ngột có thể cắt session và làm trạng thái thao tác ghi **không xác định**. Nên áp dụng draining và chính sách retry/idempotency phù hợp.

## 9. Kiểm soát bảo mật khi mở endpoint HTTP mới

Thay transport không loại bỏ trách nhiệm xác thực và phân quyền của MCP Server. Khi thêm endpoint HTTP mới, cần kiểm tra cả **bảo mật vận chuyển** và **quyền nghiệp vụ**.

### 9.1. Xác thực ở lớp HTTP và quyền tại tool

Ví dụ `lookup_order_status` cho đơn hàng tenant `alpha`:

- Gateway/Server xác thực request và xác định người gọi.
- Tool handler lấy principal/tenant từ **ngữ cảnh đã xác thực**, không lấy từ prompt hoặc đối số do LLM đề xuất.
- Server kiểm tra mã đơn thuộc tenant đó và chỉ trả trường được cấp quyền.
- Khi Client chuyển từ legacy sang Streamable HTTP, cùng yêu cầu của tenant khác phải tiếp tục bị từ chối.

Ở Streamable HTTP, có thể có nhiều POST trong một phiên. Không dựa **chỉ** vào Session ID như bằng chứng danh tính; phải áp dụng xác thực và quyền theo chính sách HTTP/MCP của hệ thống, kể cả khi request mang session ID hợp lệ.

### 9.2. Chống truy cập ngoài dự kiến và DNS rebinding

Nếu endpoint HTTP chạy trên máy người dùng hoặc mạng nội bộ, cần giới hạn địa chỉ bind, kiểm tra `Origin` theo yêu cầu của transport và chính sách sản phẩm, xác thực đúng nguồn truy cập, chặn những host/origin không được phép. Không dùng cấu hình mở toàn bộ CORS như cơ chế thay thế xác thực. Bảo đảm không vô tình công bố endpoint nội bộ ra Internet qua ingress hoặc reverse proxy.

Khi triển khai production qua mạng, dùng TLS đúng chuẩn, bảo vệ token và quản lý credential theo vòng đời. Hạn chế log đầy đủ header `Authorization`, cookie, URL chứa secret, arguments nhạy cảm hoặc nội dung resource riêng tư.

### 9.3. SSE, proxy và timeout

Với luồng SSE (legacy hoặc khi Streamable HTTP sử dụng SSE):

- Cấu hình proxy để không buffer các event khiến Client nhận chậm, đồng thời tôn trọng giới hạn môi trường.
- Thiết lập idle timeout phù hợp với thời lượng stream và cơ chế reconnect/keepalive được triển khai.
- Giới hạn số stream/session đồng thời tránh cạn kết nối, thread và memory.
- Kiểm tra gateway không biến `text/event-stream` thành `application/json` hoặc cắt response giữa các event.
- Ghi correlation ID và thời điểm mở/đóng stream để đối chiếu request với response.

**Không mặc định** một Server Streamable HTTP nhất thiết mở SSE GET. Nếu GET trả từ chối theo đúng contract của Server, điều đó không đồng nghĩa `tools/call` qua POST bị hỏng.

### 9.4. Tác động phụ và retry

Trong lúc chuyển transport, các lỗi 502, connection reset, SSE disconnect hoặc session expired có thể xuất hiện. Nếu tool tạo phiếu hỗ trợ đã ghi dữ liệu nhưng response mất, **Client không biết chắc thao tác đã commit hay chưa**. Dùng `requestId`/idempotency key và API tra cứu trạng thái trước khi retry. Không giao quyết định thử lại vô hạn cho mô hình trong `ChatClient`.

## 10. Ma trận kiểm thử tương thích trước cutover

Dùng cùng fixture dữ liệu cho Server legacy và Streamable HTTP, rồi chạy với **Client đúng transport**. Các case dưới đây xác nhận giao thức, capability, nghiệp vụ và hạ tầng.

| Test ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `MIG-01` | Kết nối Client legacy → Server legacy | `initialize` thành công, SSE nhận `endpoint` event như mong đợi |
| `MIG-02` | Client mới → Streamable HTTP endpoint | `initialize` thành công, có `protocolVersion` tương thích |
| `MIG-03` | Client Streamable HTTP thử nhầm legacy endpoint | Không silently thành công sai contract; có lỗi chẩn đoán rõ |
| `MIG-04` | Client legacy thử nhầm Streamable HTTP endpoint | Có lỗi chẩn đoán đúng transport, không treo vô hạn |
| `MIG-05` | Kiểm tra session được cấp sau initialize | Client gửi lại session ID khi cần; xử lý expiry hợp lệ |
| `MIG-06` | Server không hỗ trợ GET SSE trên Streamable HTTP | Client vẫn dùng POST đúng hợp đồng nếu tính năng GET không bắt buộc |
| `MIG-07` | Server trả response dạng `application/json` | Client đọc đúng JSON-RPC `id`, `result`/`error` |
| `MIG-08` | Server trả SSE response khi phù hợp | Client parse event, không gộp stream thành JSON sai |
| `MIG-09` | So sánh `tools/list` hai transport | Tên, mô tả, input schema nhất quán theo baseline |
| `MIG-10` | `tools/call` với `A-1001` | Dữ liệu từ tool đúng, có log invocation thực |
| `MIG-11` | Gọi resource và prompt | `resources/read`/`prompts/get` đúng capability và quyền |
| `MIG-12` | User tenant khác gọi tool/resource | Không lộ dữ liệu ngoài tenant |
| `MIG-13` | Gửi arguments sai schema | Bị validation từ chối, không tạo tác động phụ |
| `MIG-14` | Gọi method MCP không hỗ trợ | JSON-RPC error đúng loại, không nhầm tool result lỗi |
| `MIG-15` | Backend tool lỗi có kiểm soát | Phân biệt `result.isError=true` với protocol/HTTP error |
| `MIG-16` | Ngắt HTTP hoặc SSE giữa request | Timeout/reconnect có deadline; không treo |
| `MIG-17` | Tool ghi xong rồi response mất | Retry cùng idempotency key không tạo tác động phụ trùng |
| `MIG-18` | Kiểm tra 401/403/404/5xx từ gateway | Client phân loại HTTP/auth/session/availability đúng |
| `MIG-19` | Dùng `ChatClient` với MCP tool | Có tool callback invocation, câu trả lời khớp fixture |
| `MIG-20` | Quay lại legacy endpoint sau khi thí điểm lỗi | Client legacy vẫn hoạt động, không mất dữ liệu |
| `MIG-21` | Kiểm tra proxy streaming và thời lượng kết nối | Không buffer/cắt stream ngoài chính sách |
| `MIG-22` | Tắt legacy endpoint sau khi hoàn thành di trú | Không còn Client hợp lệ phụ thuộc legacy; log/monitoring cập nhật |

Với những khả năng không được Server công bố (ví dụ resources hoặc prompts), ghi rõ **N/A — không triển khai** thay vì cho là lỗi của HTTP. Nếu dự án yêu cầu capability đó, N/A có nghĩa là **chưa đáp ứng yêu cầu dự án**. Đối với các case kiểm tra lỗi cố ý, PASS là **hệ thống từ chối và ghi nhận đúng**, không phải request trả kết quả thành công.

### Bộ bằng chứng tối thiểu

Mỗi test cần ít nhất:

1. Cặp Client/Server, version, transport, endpoint đã chạy.
2. Phương thức MCP, request ID hoặc correlation ID và input đã loại dữ liệu nhạy cảm.
3. HTTP status/header quan trọng khi có; JSON-RPC `result` hoặc `error`; trạng thái `isError` nếu là tool.
4. Kết quả quyền và tác động phụ khi liên quan; log backend để đối chiếu.
5. Đánh giá PASS/FAIL và cách khôi phục nếu FAIL.

Không lấy một ảnh chụp ChatClient “trả lời đúng” làm bằng chứng duy nhất của việc đã nâng transport thành công.

## 11. Xử lý sự cố thường gặp sau khi chuyển

| Triệu chứng | Nguyên nhân cần kiểm tra | Bước xử lý |
| --- | --- | --- |
| GET `/sse` trả 404 sau nâng cấp | Client vẫn dùng endpoint legacy đã bỏ | Chuyển Client sang Streamable HTTP hoặc duy trì legacy endpoint có thời hạn |
| POST `/mcp` trả 404/405 | Sai URL/method; hoặc phiên/Server không nhận dạng request | Xem route/version, session ID và log Server; đừng mặc định mọi 404 giống nhau |
| Client báo thiếu SSE `endpoint` event | Client legacy đang trỏ sang Streamable HTTP | Chọn đúng adapter/transport ở Client |
| `initialize` thất bại dù HTTP kết nối được | Không tương thích protocol version hoặc JSON-RPC shape | So sánh `protocolVersion`, capability và message schema |
| POST trả 200 nhưng tool không chạy | Client chưa gọi đúng MCP method/tool hoặc đọc response sai | Đối chiếu `tools/list`, `tools/call` và trace handler |
| GET SSE bị từ chối ở Server mới | Streamable HTTP endpoint có thể không hỗ trợ GET | Xác nhận contract; ưu tiên POST cho request hợp lệ |
| SSE bị ngắt khi đi qua ingress | Proxy idle timeout/buffering, heartbeat hoặc capacity | Kiểm tra gateway, event delivery, reconnect |
| HTTP 401/403 khi Client cũ vẫn hoạt động | Token, scope hoặc chính sách endpoint mới khác | So sánh auth ở cả hai route và tenant context |
| HTTP 404 sau khi session hết hạn | Session ID không hợp lệ/hết hạn | Tái khởi tạo theo protocol/version và không gửi lại session cũ vô hạn |
| `tools/list` thiếu tool mới | Bean registration/auto-config hoặc quyền | Kiểm tra MCP Server registration và capability |
| Tool trả nội dung khác dù JSON-RPC hợp lệ | Business schema/data hoặc mapper đổi cùng đợt nâng cấp | So sánh fixture và snapshot legacy, sửa layer nghiệp vụ |
| Resource/prompt không xuất hiện trong ChatClient | Ứng dụng chưa chủ động lấy resource/prompt | Dùng Client API phù hợp; không coi resource/prompt là tool |
| Lỗi sau upgrade SDK nhưng không rõ lớp | Transport, giao thức hoặc tool mapping đều có thể ảnh hưởng | Ghi wire metadata, JSON-RPC error, phiên bản dependency và correlation |

### Tình huống phân tích

Ứng dụng mới gửi `POST /mcp` và nhận HTTP 200 chứa:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Kho đang bảo trì"
      }
    ],
    "isError": true
  }
}
```

Đây là một **tool error result**, không chứng minh transport mới thất bại. Ngược lại, nếu Client POST vào `/messages` cũ rồi đợi JSON-RPC response ngay trong HTTP body, trong khi Server gửi response qua SSE legacy, Client có thể báo timeout vì **đọc sai mô hình phản hồi**. Bởi vậy phân loại lỗi theo **HTTP + JSON-RPC + tool result** là bước không thể bỏ qua khi chuyển đổi.

## 12. Tiêu chí hoàn thành và phiếu bàn giao di trú

Một quá trình chuyển đổi từ HTTP+SSE cũ sang Streamable HTTP chỉ nên được đánh dấu hoàn thành khi:

- Client và Server mới sử dụng cùng transport, có `initialize` thành công và ghi nhận phiên bản MCP được thương lượng.
- Kết quả `tools/list`, `tools/call`, resources và prompts thuộc phạm vi yêu cầu không suy giảm so với baseline.
- Quyền theo principal/tenant, xác thực HTTP, kiểm soát origin và bí mật được giữ đúng.
- Session, POST response, SSE khi được hỗ trợ, proxy và reconnect đã qua kiểm thử.
- Lỗi protocol, transport và tool được phân loại đúng; tool ghi có idempotency và phương án xử lý trạng thái chưa xác định.
- Spring AI `ChatClient` có bằng chứng gọi tool qua MCP mới, không chỉ trả lời bằng mô hình.
- Client legacy được xử lý theo kế hoạch chuyển đổi; có phương án rollback trước khi tắt endpoint cũ.
- Monitoring và log ghi nhận được tình trạng sau cutover, không còn client phụ thuộc route đã ngừng.

Mẫu ghi nhận:

```markdown
# HTTP MCP Transport Migration — Acceptance Report

System / environment:
Spring Boot version:
Spring AI version:
MCP Java SDK version:
Legacy transport / URL:
Streamable HTTP endpoint:
Negotiated MCP protocolVersion:
Authentication model:
Session model:
Proxy / ingress:

| Test case | Legacy baseline | New transport | PASS/FAIL | Evidence |
| --- | --- | --- | --- | --- |
| MIG-01..MIG-08 | | | | |
| MIG-09..MIG-15 | | | | |
| MIG-16..MIG-19 | | | | |
| MIG-20..MIG-22 | | | | |

Capability differences:
Tool/schema differences:
Resource/prompt differences:
Authorization differences:
Known Client compatibility issues:
Rollback route and owner:
Legacy deprecation date:
Decision: APPROVED / BLOCKED
```

Báo cáo rút gọn trong ví dụ chỉ để minh họa cách nhóm kết quả; khi nghiệm thu thật phải lưu bằng chứng **cho từng test ID bắt buộc**, đặc biệt test thao tác ghi, phân quyền và session. Thời điểm ngừng legacy phải do đội vận hành xác nhận dựa trên danh sách Client đang sử dụng.

## 13. Câu hỏi tự kiểm tra

1. Vì sao việc cả hai transport đều dùng SSE không khiến một HTTP+SSE Client legacy tự tương thích với Streamable HTTP Server?
2. Legacy Server dùng sự kiện `endpoint` để giải quyết điều gì? Streamable HTTP xử lý yêu cầu đó bằng cách nào?
3. Khi một Streamable HTTP Server từ chối GET SSE, liệu `tools/call` qua POST bắt buộc phải lỗi không? Vì sao?
4. Nếu Client nhận HTTP 200 nhưng JSON-RPC result có `isError=true`, bạn phân loại và xử lý thế nào?
5. `Mcp-Session-Id` có thay thế quyền người dùng không? Tại sao phải xác thực ở endpoint mới?
6. Những tính năng nào cần kiểm chứng trực tiếp trước khi tích hợp vào `ChatClient`?
7. Vì sao phải giữ baseline tool schema và lỗi nghiệp vụ khi nâng transport?
8. Nếu Client bị timeout sau khi tạo ticket, yếu tố nào quyết định an toàn của retry?
9. Bạn sẽ giữ legacy endpoint song song trong trường hợp nào, và khi nào có thể dừng nó?
10. Bạn cần những bằng chứng nào để khẳng định quá trình di trú thành công với Spring AI MCP?

**Ghi nhớ:** chuyển từ **HTTP+SSE legacy** sang **Streamable HTTP** là thay đổi cơ chế giao tiếp Client–Server, bao gồm endpoint, request/response, session và streaming. Muốn chuyển đổi an toàn phải xác minh cả **tương thích transport**, **phiên bản/capabilities MCP**, **hành vi tool/resource/prompt**, **quyền truy cập** và **các tình huống lỗi**. Thử giao thức trực tiếp trước, kiểm chứng Spring AI `ChatClient` sau, rồi mới kết thúc hỗ trợ legacy khi không còn Client phụ thuộc.
