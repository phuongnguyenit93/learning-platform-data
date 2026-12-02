# Streamable HTTP với yêu cầu HTTP và luồng SSE tùy chọn

## 1. Streamable HTTP nằm ở đâu trong Spring AI MCP?

Trong ứng dụng Spring Boot có tích hợp **Spring AI MCP**, một MCP Client có thể cần gọi các công cụ của MCP Server từ xa: tra cứu đơn hàng, truy xuất tài nguyên tri thức hoặc lấy mẫu prompt. Khi client và server chạy ở các tiến trình hoặc máy khác nhau, chúng cần một **transport** để chuyển các thông điệp Model Context Protocol (MCP). **Streamable HTTP** là transport dựa trên HTTP, trong đó client gửi thông điệp bằng yêu cầu HTTP và server có thể phản hồi bằng một đối tượng JSON hoặc bằng luồng **Server-Sent Events (SSE)**.

Ý tưởng quan trọng nhất: **SSE là tùy chọn trong Streamable HTTP**. Một tool call có thể hoàn thành qua cặp HTTP POST → phản hồi JSON thông thường. Khi cần chuyển nhiều thông điệp theo thời gian, server có thể dùng phản hồi SSE trên chính yêu cầu POST; tùy khả năng được triển khai, client còn có thể mở một yêu cầu GET để nhận sự kiện chủ động từ server.

Bài học thuộc chương **Lựa chọn transport và mô hình thực thi**, tập trung vào cách Streamable HTTP làm việc trong hệ sinh thái `SPRING_AI_MCP`: tạo MCP Server/Client, dùng tool với `ChatClient`, kiểm soát truy cập, lựa chọn luồng xử lý đồng bộ hoặc bất đồng bộ và thử các trường hợp lỗi. Sau bài học, bạn có thể:

- Giải thích vai trò của HTTP POST, phản hồi JSON, phản hồi SSE và HTTP GET trong một kết nối MCP.
- Phân biệt Streamable HTTP với transport `stdio` và HTTP+SSE kiểu cũ.
- Nhận biết vòng đời initialize, session, capability discovery và tool invocation.
- Phác thảo cấu hình MCP Server/Client Spring AI sử dụng Streamable HTTP.
- Xây dựng chiến lược timeout, xác thực, retry, quan sát và xử lý ngắt luồng.

## 2. Cấu trúc luồng thông điệp

### 2.1. HTTP là đường vào chính; SSE dùng khi cần streaming

Trong Streamable HTTP, MCP Server cung cấp một **endpoint MCP** để nhận yêu cầu. Client gửi thông điệp JSON-RPC bằng HTTP POST đến endpoint đó. Tùy loại thông điệp và quyết định của server, server có thể trả một JSON-RPC response trong phản hồi HTTP hoặc trả phản hồi `text/event-stream`, trong đó từng SSE event chứa một thông điệp JSON-RPC.

```mermaid
flowchart TD
    C[MCP Client trong Spring Boot] -->|HTTP POST /mcp<br/>JSON-RPC| S[MCP Server]
    S --> D{Loại thông điệp và<br/>cách phản hồi}
    D -->|JSON-RPC request| J[HTTP 200 + application/json<br/>một JSON-RPC response]
    D -->|JSON-RPC request cần streaming| E[HTTP 200 + text/event-stream<br/>các SSE event]
    D -->|Notification/response client gửi| A[HTTP 202 Accepted<br/>không có body]
    C -.->|GET /mcp nếu server hỗ trợ| G[SSE stream từ server]
    G -.-> C
    J --> C
    E --> C
    A --> C
```

| Tình huống | Yêu cầu từ client | Phản hồi hợp lệ thường gặp | Khi nào sử dụng |
|---|---|---|---|
| Khởi tạo, liệt kê tool, gọi tool | `POST` với một JSON-RPC request | `application/json` hoặc `text/event-stream` | Mọi thao tác cần JSON-RPC response |
| Gửi notification hoặc JSON-RPC response từ client | `POST` với thông điệp tương ứng | `202 Accepted`, không có body | Thông báo đã khởi tạo, hoặc đáp lại request của server |
| Nhận thông điệp server chủ động gửi | `GET` với `Accept: text/event-stream` | SSE hoặc `405 Method Not Allowed` nếu không hỗ trợ | Chỉ khi cần và server cung cấp GET stream |
| Kết thúc session do server cấp | `DELETE` kèm session ID, nếu triển khai hỗ trợ | Thành công hoặc `405` khi server không cho kết thúc chủ động | Quản lý vòng đời session, không phải mọi server đều yêu cầu |

**Không được đồng nhất SSE với “mọi kết quả trả về đều stream”.** Một MCP Server chỉ xử lý các tool ngắn, không cần đẩy sự kiện chủ động, vẫn có thể hỗ trợ Streamable HTTP qua POST và phản hồi JSON. Ngược lại, khi dùng SSE, **client vẫn gửi request mới bằng HTTP POST**; SSE là chiều server → client của một phản hồi/luồng đã mở, không phải kênh gửi hai chiều như WebSocket.

### 2.2. Một endpoint, hai phương thức chủ đạo

Với endpoint minh họa `http://localhost:8081/mcp`:

```http
POST /mcp HTTP/1.1
Host: localhost:8081
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

Một server có thể đáp ứng ngay:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}
```

Hoặc server có thể mở phản hồi streaming:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream

data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progress":50,"total":100}}

data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

Đây là **minh họa cơ chế vận chuyển**, không phải log được đảm bảo từ Spring AI. Server chỉ phát những notification mà protocol và ngữ cảnh yêu cầu thực tế cho phép; `notifications/progress` chẳng hạn phải có ngữ cảnh theo dõi tiến độ phù hợp. Các ví dụ phản hồi có thể khác tùy SDK, phiên bản protocol và cách cấu hình server.

HTTP GET tùy chọn không mang JSON-RPC request trong body. Nếu server hỗ trợ, client có thể dùng GET để giữ một luồng nhận thông điệp do server chủ động gửi. Nếu server không hỗ trợ luồng GET, `405 Method Not Allowed` là kết quả bình thường theo transport, không nhất thiết là lỗi của MCP Server.

### 2.3. Phân biệt Streamable HTTP với các transport khác

| Đặc điểm | `stdio` | HTTP+SSE đời trước | Streamable HTTP |
|---|---|---|---|
| Môi trường điển hình | Server là tiến trình con trên cùng máy | Kết nối HTTP cũ với kênh SSE riêng | Dịch vụ HTTP nội bộ, cloud, container, microservice |
| Client → server | Dòng stdin | HTTP POST qua endpoint gửi thông điệp riêng | HTTP POST đến MCP endpoint |
| Server → client | Dòng stdout | SSE trên endpoint nhận sự kiện riêng | JSON hoặc SSE trên POST; GET SSE nếu hỗ trợ |
| Quản lý kết nối | Vòng đời tiến trình | Kênh SSE dài hạn và endpoint gửi | HTTP request/response, session tùy server, SSE khi cần |
| Lưu ý | Không in log thường ra stdout | Chủ yếu phục vụ hệ thống cũ | Cần thống nhất endpoint, header, session, timeout, hỗ trợ SSE |

**Điểm khác biệt cốt lõi:** Streamable HTTP không bắt buộc duy trì một kết nối SSE để gửi mọi thông điệp. Nó thống nhất cơ chế gửi request qua POST và để server quyết định phản hồi JSON hoặc SSE.

## 3. Vòng đời một kết nối MCP qua Streamable HTTP

### 3.1. Initialize và thông báo initialized

Trước khi gọi tools, client và server thực hiện thủ tục khởi tạo MCP. Client gửi JSON-RPC `initialize` chứa phiên bản protocol đề xuất, capability của client và thông tin client. Server trả về phiên bản protocol được chọn, capability và thông tin server. Sau đó client gửi `notifications/initialized` để báo hoàn tất giai đoạn khởi tạo.

```mermaid
sequenceDiagram
    autonumber
    participant C as Spring AI MCP Client
    participant S as Spring AI MCP Server
    participant B as OrderService
    C->>S: POST /mcp initialize (JSON-RPC)
    S-->>C: 200 JSON hoặc SSE, capabilities, session header nếu có
    C->>S: POST /mcp notifications/initialized
    S-->>C: 202 Accepted
    C->>S: POST /mcp tools/list, id=2
    S-->>C: 200 JSON hoặc SSE: danh sách tools
    opt Client cần luồng GET và server hỗ trợ
        C->>S: GET /mcp, Accept: text/event-stream
        S-->>C: Các SSE notification/request theo capability
    end
    C->>S: POST /mcp tools/call, id=3
    S->>B: Kiểm tra quyền và tra cứu đơn
    B-->>S: Kết quả nghiệp vụ
    S-->>C: JSON hoặc SSE: JSON-RPC response id=3
```

Ví dụ payload initialize để quan sát bằng client MCP hoặc lệnh thử HTTP:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": { "name": "support-assistant", "version": "1.0.0" }
  }
}
```

`2025-03-26` là **ví dụ về phiên bản protocol**, không phải yêu cầu cố định cho mọi bản Spring AI. Trên ứng dụng thật, SDK client/server sẽ chọn và thương lượng phiên bản theo mức hỗ trợ của chúng. Không tự thay `protocolVersion` chỉ để né lỗi mà chưa kiểm tra SDK tương ứng.

### 3.2. Session ID và protocol version trên HTTP header

Streamable HTTP có thể vận hành theo cách **stateful** hoặc **stateless** ở tầng vận chuyển:

- Server **có thể** phát `Mcp-Session-Id` trong HTTP response của yêu cầu initialize. Khi đó, client gửi lại header này trên các request tiếp theo trong session để server xác định ngữ cảnh.
- Nếu server **không** cấp session ID, client không được tự tạo một ID rồi giả định server hiểu nó.
- Với các request sau khởi tạo, client cần gửi `MCP-Protocol-Version` theo phiên bản đã thương lượng và các header mà server yêu cầu.
- Session ID không thay thế danh tính hoặc token xác thực. Mỗi request vẫn phải đáp ứng chính sách xác thực/phân quyền của server.
- Với server yêu cầu session ID, header thiếu có thể dẫn tới lỗi request; session không tồn tại hoặc hết hạn thường trả `404 Not Found`, và client cần khởi tạo session mới theo quy tắc tương ứng.

Ví dụ các header sau khi đã khởi tạo:

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: <session-id-do-server-cap>
MCP-Protocol-Version: 2025-03-26
Authorization: Bearer <access-token>
```

Các giá trị trong dấu ngoặc nhọn góc là placeholder minh họa. Nếu server không sử dụng session, bỏ header session; nếu server được thiết kế cho môi trường cục bộ không có authentication, cách bảo vệ kết nối phải được đánh giá riêng. Tuyệt đối không dùng một `Mcp-Session-Id` chung cho các người dùng khác nhau như một cơ chế thay thế phân quyền.

### 3.3. Ba loại định danh thường bị nhầm

| Dữ liệu | Mục đích | Tồn tại ở đâu? |
|---|---|---|
| JSON-RPC `id` | Ghép JSON-RPC response với request tương ứng | Trong body thông điệp; ví dụ `id: 3` |
| `Mcp-Session-Id` | Liên kết các HTTP request thuộc một session do server quản lý | HTTP header; nếu server cấp |
| SSE `id` | Đánh dấu event để hỗ trợ khôi phục luồng khi server có cơ chế resumption | Dòng `id:` trong SSE; tùy hỗ trợ |

Không dùng SSE event ID để thay thế JSON-RPC `id`, cũng không dùng session ID làm khóa idempotency cho giao dịch nghiệp vụ.

## 4. HTTP response thường và luồng SSE trong chi tiết

### 4.1. POST trả một response JSON

Đây là đường đi phổ biến cho tool đọc dữ liệu hoàn thành nhanh:

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"getOrderStatus","arguments":{"orderId":"A123"}}}
```

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      { "type": "text", "text": "{\"orderId\":\"A123\",\"status\":\"IN_TRANSIT\"}" }
    ],
    "isError": false
  }
}
```

Mẫu trên chỉ minh họa cấu trúc JSON-RPC và một kết quả tool dạng text. Trong thực tế, Spring AI có thể ánh xạ kết quả đối tượng Java thành định dạng nội dung và metadata theo SDK. Khi kết quả tool trả về `isError: true`, đó là **lỗi ở cấp thực thi tool**; còn lỗi JSON-RPC do method/params không hợp lệ thường xuất hiện dưới trường `error` của JSON-RPC response. Cần phân biệt hai loại để hiển thị thông báo và quyết định retry.

### 4.2. POST trả SSE stream

Khi một request cần trao đổi nhiều thông điệp trong thời gian xử lý, server có thể chọn `text/event-stream` cho **phản hồi của chính yêu cầu POST**. Trong trường hợp này:

1. Client vẫn gửi một JSON-RPC request bằng POST.
2. Server giữ phản hồi HTTP mở và phát các SSE event, mỗi event chứa một JSON-RPC message.
3. Client đọc theo từng event, xử lý thông điệp đúng loại và tương quan `id`.
4. Khi nhận được JSON-RPC response tương ứng hoặc luồng kết thúc theo quy tắc, client hoàn tất xử lý request.

Ví dụ khung SSE:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: order-call-3-1
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"p3","progress":1,"total":2}}

id: order-call-3-2
data: {"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"IN_TRANSIT"}],"isError":false}}

```

Đây là ví dụ mang tính giải thích. Để gửi progress thực tế, request phải có `progressToken` phù hợp và server phải hỗ trợ luồng cập nhật đó. SSE event có thể không mang trường `id:` nếu server không triển khai resumption. Một event stream có thể có heartbeat/comment để giữ kết nối; client phải đọc đúng định dạng SSE, không tách JSON bằng cách đếm từng dòng HTTP tùy tiện.

**SSE không có nghĩa phản hồi LLM theo token.** Streaming của MCP là cách vận chuyển **thông điệp JSON-RPC** giữa client/server. `ChatClient` có thể tự stream token cho giao diện người dùng theo cơ chế của model provider; đó là một luồng khác, ở tầng ứng dụng AI.

### 4.3. GET SSE là luồng tùy chọn

Khi server hỗ trợ gửi request/notification chủ động, client có thể mở:

```http
GET /mcp HTTP/1.1
Accept: text/event-stream
Mcp-Session-Id: <session-id-neu-co>
MCP-Protocol-Version: 2025-03-26
```

Server có thể trả `200 OK` với `Content-Type: text/event-stream` rồi truyền các thông điệp JSON-RPC hợp lệ từ server. Nếu server không hỗ trợ GET stream, `405 Method Not Allowed` được xem là tình huống bình thường; các yêu cầu `tools/list` hoặc `tools/call` vẫn có thể hoạt động hoàn toàn qua POST.

**Không suy luận rằng mọi SSE stream nhận được có quyền trả lời bất kỳ POST request nào.** Client phải ghép đúng thông điệp với request và stream của nó. Đặc biệt, không được trộn nội dung từ session/người dùng này sang stream của session/người dùng khác.

### 4.4. Ngắt kết nối, resume và retry

HTTP streaming có thể bị gián đoạn do mất mạng, proxy đóng kết nối, client timeout hoặc server khởi động lại. SSE cho phép gắn **event ID** và dùng `Last-Event-ID` khi kết nối lại, nhưng **resume chỉ hoạt động nếu server triển khai khả năng lưu/khôi phục các sự kiện thích hợp**; bản thân việc có SSE không bảo đảm replay được.

Chiến lược xử lý:

- Khi luồng bị cắt, kiểm tra đã nhận JSON-RPC response tương ứng hay chưa.
- Nếu server hỗ trợ resumption, dùng cách nối lại và `Last-Event-ID` theo hành vi của SDK/server; không tự ghép sự kiện từ nhiều session.
- Nếu session đã hết hạn, khởi tạo session mới trước khi tiếp tục.
- Với tool chỉ đọc, có thể retry có giới hạn nếu nghiệp vụ cho phép.
- Với tool ghi như `refundOrder`, `createTicket` hoặc `deployRelease`, **không tự gửi lại mù quáng** sau timeout. Request trước đó có thể đã thực thi. Cần truy vấn trạng thái giao dịch hoặc dùng **idempotency key do nghiệp vụ quản lý**.

Một `504 Gateway Timeout` hoặc lỗi mạng là thông tin về **đường truyền hoặc thời gian chờ**, không phải bằng chứng nghiệp vụ chưa hoàn tất.

## 5. Tích hợp Streamable HTTP trong Spring AI

### 5.1. Mô hình triển khai

Giả sử có hai ứng dụng Spring Boot:

- `orders-mcp-server`: chạy HTTP, công bố tool `getOrderStatus(orderId)` thông qua dịch vụ nghiệp vụ.
- `support-assistant`: dùng MCP Client kết nối server, đưa tool phù hợp vào `ChatClient` để LLM có thể yêu cầu tra cứu đơn.

```mermaid
flowchart LR
    U[Người dùng] --> A[Spring Boot<br/>support-assistant]
    A <--> M[LLM]
    A --> C[Spring AI MCP Client]
    C <-->|HTTP POST + JSON<br/>hoặc SSE| S[Spring AI MCP Server<br/>orders-mcp-server]
    S --> O[OrderService]
    O --> DB[(Order DB)]
    C -.->|GET SSE tùy chọn| S
```

HTTP stream và cách xử lý bean bất đồng bộ là hai quyết định liên quan nhưng khác nhau. **`SYNC`/`ASYNC`** trong cách cấu hình Spring AI MCP biểu thị mô hình thực thi/API tương ứng của starter; nó không có nghĩa `SYNC` bắt buộc trả JSON hoặc `ASYNC` bắt buộc trả SSE. Một server đồng bộ vẫn có thể phản hồi HTTP, trong khi streaming được quyết định bởi protocol, SDK, khả năng server và ngữ cảnh thông điệp.

### 5.2. Khai báo phụ thuộc theo đúng phiên bản Spring AI

Các artifact thường gặp trong nhánh Spring AI hỗ trợ starter MCP là:

| Ứng dụng | Artifact tham khảo | Vai trò |
|---|---|---|
| Server HTTP Spring MVC | `org.springframework.ai:spring-ai-starter-mcp-server-webmvc` | Cung cấp MCP Server trên web stack Servlet |
| Server HTTP Spring WebFlux | `org.springframework.ai:spring-ai-starter-mcp-server-webflux` | Cung cấp MCP Server trên web stack reactive |
| Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Kết nối MCP Server từ ứng dụng Spring |
| ChatClient | Model starter tương ứng nhà cung cấp LLM | Gọi mô hình, cho phép chọn tool |

Import cùng phiên bản `spring-ai-bom` trong dependency management của toàn dự án. **Tên artifact và property thay đổi giữa các nhánh phát hành**; cần đối chiếu tài liệu MCP của đúng phiên bản Spring AI đã khóa, thay vì ghép các mẫu cấu hình của nhiều phiên bản.

### 5.3. Cấu hình server Spring AI minh họa

Đối với starter có hỗ trợ lựa chọn protocol `STREAMABLE`, cấu hình dạng sau thể hiện ý định chọn Streamable HTTP:

```yaml
# orders-mcp-server/application.yml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

**Điều kiện áp dụng:** đây là ví dụ cấu hình theo nhánh Spring AI có thuộc tính `spring.ai.mcp.server.protocol` hỗ trợ `STREAMABLE`. Nếu bản bạn đang dùng không có giá trị đó hoặc đặt endpoint khác, hãy dùng cấu hình được tài liệu của **chính bản đó** công bố. Một vài nhánh yêu cầu chọn starter chuyên biệt hoặc cấu hình endpoint bổ sung; không nên suy ra `/mcp` luôn là URL mặc định.

Đăng ký tool nghiệp vụ với Spring AI:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderStatus(String orderId, String status) {}

class OrderTools {
    private final OrderQueryService service;

    OrderTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Tra cứu trạng thái đơn hàng mà người dùng có quyền xem")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return service.findAuthorizedOrder(orderId);
    }
}

@Configuration
class McpToolsConfiguration {
    @Bean
    OrderTools orderTools(OrderQueryService service) {
        return new OrderTools(service);
    }

    @Bean
    ToolCallbackProvider toolCallbackProvider(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`OrderQueryService` là service nghiệp vụ **tự triển khai**, không phải API có sẵn của Spring AI. Trong thực tế cần xác thực người gọi qua HTTP và đảm bảo chính sách quyền/tenant đi xuyên suốt đến `findAuthorizedOrder`. Mô hình có thể chọn mã đơn hàng, nhưng không được quyết định ai có quyền xem đơn đó.

### 5.4. Cấu hình client Spring AI minh họa

Ở ứng dụng trợ lý, khai báo kết nối đến server bằng cấu hình được nhánh starter sử dụng:

```yaml
# support-assistant/application.yml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

`url` ở ví dụ này là **địa chỉ server**, và endpoint MCP thực tế cần khớp cấu hình của cả client/server. Tùy phiên bản starter, cấu hình có thể có thêm property chỉ định path như `/mcp` và các tùy chọn timeout, header, xác thực. Xác minh endpoint hiệu lực và tên property trên reference docs trước khi chạy; một HTTP 404 do sai path không chứng minh transport không được hỗ trợ.

Khi đã có provider tool của MCP Client, có thể nối với `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SupportAssistantConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
                .defaultSystem("Hỏi công cụ khi cần dữ liệu đơn hàng. "
                        + "Không suy đoán trạng thái nếu công cụ lỗi hoặc không có quyền.")
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

Nếu ứng dụng có **nhiều `ToolCallbackProvider`**, phải chọn provider MCP thích hợp bằng cách cấu hình rõ bean/qualifier. Tài nguyên (`resources`) và mẫu prompt (`prompts`) được MCP Server công bố là khả năng riêng; `defaultToolCallbacks` không tự động đưa toàn bộ resource/prompt vào cuộc hội thoại.

**Lưu ý cấu hình:** ví dụ Java tập trung vào sơ đồ tích hợp, chưa bao gồm dependency của LLM, credential, Spring Security và ánh xạ danh tính người dùng tới MCP Server. Các phần đó cần được thiết kế theo ứng dụng thật. Client/server nên dùng các starter, SDK và transport được tài liệu của nhánh Spring AI xác nhận tương thích.

## 6. Dùng HTTP và SSE hiệu quả trong ứng dụng thực tế

### 6.1. Khi nào cần SSE?

| Trường hợp | Phản hồi HTTP JSON | SSE trong Streamable HTTP |
|---|---|---|
| Tra cứu đơn hàng nhanh | Đơn giản, đủ dùng | Thường không cần |
| Tool tổng hợp báo cáo mất nhiều thời gian | Có thể dùng nếu thời gian chờ cho phép | Có ích nếu protocol và server cung cấp thông điệp tiến độ hợp lệ |
| Server chủ động thông báo thay đổi khả năng/ngữ cảnh | Không giải quyết được thông báo đến client khi không có request | GET stream có thể phù hợp, nếu server và client cùng hỗ trợ |
| Hạ tầng có proxy đóng kết nối lâu | Dễ vận hành hơn trong request ngắn | Cần kiểm tra buffering, timeout, heartbeat và reconnect |
| Client chỉ cần gọi tools theo yêu cầu người dùng | Có thể là lựa chọn ưu tiên | Không bắt buộc mở GET stream |

Một ví dụ: công cụ `getOrderStatus` trả kết quả sau vài chục mili giây thường phù hợp với JSON. Công cụ `buildComplianceReport` chạy nhiều bước có thể hưởng lợi từ thông báo tiến độ qua SSE, nhưng ứng dụng cần phân biệt **tiến độ vận chuyển** với **trạng thái hoàn thành nghiệp vụ** và chỉ kết luận hoàn thành sau khi nhận kết quả cuối được xác minh.

### 6.2. Timeout, connection pooling và khả năng mở rộng

Streamable HTTP sử dụng hạ tầng HTTP quen thuộc nhưng có các nhu cầu vận hành riêng:

- **Timeout:** tách thời gian kết nối, thời gian chờ phản hồi JSON và thời gian giữ một SSE stream dài. Không áp timeout ngắn giống REST lên mọi stream nếu client cần nhận sự kiện lâu.
- **Proxy/load balancer:** kiểm tra khả năng truyền streaming, thời gian chờ không hoạt động và buffering. Buffering có thể khiến server phát SSE đúng lúc nhưng client nhận dồn sau nhiều giây.
- **Concurrency và backpressure:** giới hạn số request/tool đang chạy và số stream mở; tránh giữ vô hạn tiến trình, thread hoặc connection vì client chậm.
- **Session và nhiều replica:** nếu server lưu session trong bộ nhớ, load balancer phải định tuyến thích hợp hoặc server cần cơ chế session dùng chung. Với thiết kế stateless, vẫn phải đảm bảo quyền và khả năng tìm ngữ cảnh một cách rõ ràng.
- **Giám sát:** theo dõi thời gian khởi tạo session, mã lỗi HTTP, số stream bị đóng, số tool call thất bại và độ trễ của từng tool.

Không thay việc kiểm soát số tool call bằng việc chỉ tăng timeout. Nếu mô hình lặp đi lặp lại một tool tốn kém, cần giới hạn ngân sách gọi tool và đưa lỗi rõ ràng về ứng dụng.

### 6.3. Bảo mật endpoint MCP

Vì MCP Server có thể tiếp cận tài nguyên và hành động nghiệp vụ, hãy xem endpoint Streamable HTTP như một API cần bảo vệ đầy đủ:

1. **HTTPS/TLS:** sử dụng TLS cho kết nối từ xa để bảo vệ thông điệp và token trên đường truyền.
2. **Xác thực từng request:** xác thực cả POST và GET SSE khi được hỗ trợ. `Mcp-Session-Id` chỉ là session identifier, không phải quyền truy cập.
3. **Phân quyền theo tool và dữ liệu:** `getOrderStatus(A123)` chỉ được đọc đơn mà người dùng thực sự có quyền xem; tool thay đổi trạng thái cần quyền và xác nhận riêng.
4. **Kiểm tra `Origin`:** với server HTTP, xác minh Origin hợp lệ để giảm rủi ro DNS rebinding và truy cập không mong muốn từ trình duyệt. Dùng cấu hình CORS có kiểm soát nếu có client trình duyệt; không mở wildcard cho môi trường nhạy cảm.
5. **Giới hạn truy cập cục bộ:** nếu server phục vụ công cụ chỉ dành cho máy phát triển, bind vào loopback thay vì công khai tất cả network interfaces, trừ khi có chủ đích và bảo vệ phù hợp.
6. **Giới hạn đầu vào và log:** ràng buộc kích thước request, số lần gọi, schema tham số; không ghi access token, thông tin người dùng nhạy cảm hoặc toàn bộ kết quả công cụ vào log mặc định.

Nội dung lấy từ tool/resource là **dữ liệu bên ngoài**, có thể chứa prompt injection. Dù truyền bằng SSE hay JSON, ứng dụng không được biến nội dung đó thành chỉ thị hệ thống hoặc cho phép nó vượt qua phân quyền.

## 7. Thực hành kiểm tra bằng HTTP và Spring AI

### 7.1. Chuẩn bị

Giả sử đã chạy MCP Server HTTP trên `localhost:8081` và xác nhận endpoint thực tế là `/mcp`. Ví dụ lệnh dưới đây theo cú pháp `curl` trên Bash; trên Windows nên dùng `curl.exe` và điều chỉnh cách trích dẫn JSON cho shell. Nếu server yêu cầu xác thực, bổ sung `Authorization` phù hợp; nếu session được cấp thì sử dụng chính giá trị đó.

Các bước raw HTTP nhằm **hiểu transport**, không thay thế một MCP Client SDK. Khi phát triển, ưu tiên dùng client MCP tương thích hoặc công cụ kiểm tra MCP để tự xử lý initialize, session, parsing SSE và capability discovery.

**Bước 1 — Initialize:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl-check","version":"1.0"}}}'
```

Ghi nhận protocol version server chấp nhận, capability, `Content-Type` của phản hồi và `Mcp-Session-Id` nếu có. Phản hồi có thể là JSON hoặc SSE. Nếu server không hỗ trợ version được đề xuất, xem phiên bản SDK/client thay vì tự bỏ qua handshake.

**Bước 2 — Thông báo initialized:**

```bash
curl -i -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-neu-server-cap>' \
  --data '{"jsonrpc":"2.0","method":"notifications/initialized"}'
```

**Lưu ý:** thay `MCP-Protocol-Version` bằng phiên bản đã thương lượng; **xóa hẳn dòng header `Mcp-Session-Id`** nếu server không cấp session. Đối với notification, server thường trả HTTP `202 Accepted` không có body.

**Bước 3 — Liệt kê tools:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-neu-server-cap>' \
  --data '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
```

**Bước 4 — Gọi tool:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-neu-server-cap>' \
  --data '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"getOrderStatus","arguments":{"orderId":"A123"}}}'
```

Các ví dụ trên giả định server đã đăng ký `getOrderStatus`. Không dùng chúng để kết luận server bị lỗi nếu tool không tồn tại trong danh sách công bố. Kết quả JSON và SSE đều cần được client giải mã theo JSON-RPC, kiểm tra tương quan `id=3` và phân biệt response thành công với lỗi nghiệp vụ.

**Bước 5 — Kiểm tra GET SSE nếu cần:**

```bash
curl -i -N 'http://localhost:8081/mcp' \
  -H 'Accept: text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-neu-server-cap>'
```

Nếu server trả `405`, ghi nhận GET stream không được hỗ trợ và vẫn tiếp tục dùng POST. Nếu nhận SSE, quan sát việc dữ liệu đến từng event và cách server xử lý đóng kết nối. Đừng mặc định sẽ có notification ngay khi mở GET; khi không có sự kiện, kết nối có thể vẫn đang hoạt động bình thường.

### 7.2. Bộ tình huống lỗi cần kiểm thử

| Tình huống | Cách thử | Kết quả cần quan sát | Quy tắc xử lý |
|---|---|---|---|
| POST hợp lệ trả JSON | Gọi tool chỉ đọc hoàn thành nhanh | HTTP 200, `application/json`, JSON-RPC `id` đúng | Trả kết quả thực tế cho ứng dụng |
| POST hợp lệ trả SSE | Server hỗ trợ và chọn chế độ stream | HTTP 200, `text/event-stream`, nhiều event hợp lệ | Parse SSE đúng, nhận response cuối |
| GET SSE không hỗ trợ | Gửi GET khi server chỉ hỗ trợ POST | `405 Method Not Allowed` | Không coi đó là lỗi của `tools/call` |
| Sai `Accept`/`Content-Type` | Gửi header không phù hợp | Server từ chối hoặc không thể xử lý | Sửa giao thức request, không sửa business logic |
| Session hết hạn | Dùng `Mcp-Session-Id` cũ | Có thể nhận `404` | Reinitialize, cập nhật session đúng |
| Thiếu xác thực | Bỏ token ở server có bảo vệ | `401`/`403` tùy tình huống | Không nhờ LLM tự tạo token hoặc bỏ kiểm tra quyền |
| Sai endpoint/transport | POST đến path cũ, nhầm SSE đời trước | `404`, `405` hoặc lỗi handshake | Đối chiếu starter và URL thực sự |
| Mất kết nối giữa SSE | Ngắt mạng hoặc proxy khi stream đang mở | Luồng kết thúc trước khi có response cuối | Khôi phục theo hỗ trợ SDK/server; kiểm tra trạng thái trước retry |
| Tool bị từ chối | Gọi đơn hàng không thuộc người dùng | Lỗi quyền từ backend | Không tiết lộ dữ liệu, không coi là “đơn không tồn tại” nếu chính sách cấm |
| Tool ghi hoàn tất nhưng mất response | Ngắt kết nối sau khi server xử lý giao dịch | Client thiếu xác nhận dù server có thể đã ghi | Tra cứu trạng thái hoặc idempotency; không retry mù quáng |

### 7.3. Bài tập đối chiếu trên `ChatClient`

Trong `support-assistant`, đặt câu hỏi: “Đơn A123 hiện đang ở đâu?”. Theo dõi một trace từ yêu cầu người dùng đến `ChatClient`, MCP Client, HTTP POST, MCP Server, `OrderService` và quay về. Xác minh:

1. `tools/list` khám phá đúng `getOrderStatus` với schema `orderId`.
2. Lời gọi `tools/call` mang đúng JSON-RPC request ID và được phục vụ qua transport cấu hình.
3. Với dữ liệu hợp lệ, câu trả lời mô hình chỉ sử dụng trạng thái được tool trả về.
4. Khi timeout hoặc không có quyền, mô hình nói rõ không xác minh được dữ liệu, không tự tạo trạng thái đơn.
5. Khi bật SSE, dữ liệu được nhận theo từng event nhưng **quy tắc nghiệp vụ, phân quyền và cấu trúc tool** vẫn giống phản hồi JSON.

Nếu có nhiều MCP Server, cần kiểm tra nhận diện session và định tuyến theo **từng kết nối**. Không dùng session ID của server A để gửi vào server B, cũng không lấy thông báo từ server này làm bằng chứng kết quả tool của server kia.

## 8. Những nhầm lẫn thường gặp

- **“Streamable HTTP luôn mở SSE.”** Sai: POST có thể trả một JSON response; GET SSE là tùy chọn.
- **“SSE thay cho HTTP POST.”** Sai: client gửi JSON-RPC request qua POST; SSE chỉ vận chuyển chiều server → client.
- **“SSE nghĩa là mô hình trả token trực tiếp.”** Sai: transport MCP vận chuyển JSON-RPC; streaming token của LLM là một cơ chế khác.
- **“Bật `ASYNC` sẽ tự động sinh SSE.”** Sai: execution model của starter và lựa chọn phản hồi transport là hai vấn đề khác nhau.
- **“Có `Mcp-Session-Id` thì khỏi cần token.”** Sai: session ID không phải cơ chế xác thực hoặc phân quyền.
- **“Mạng ngắt thì tool chưa chạy.”** Sai: server có thể đã thực hiện thao tác; luôn đối soát trước khi retry tool ghi.
- **“GET trả 405 nghĩa là Streamable HTTP hỏng.”** Sai: một server có thể không hỗ trợ GET stream mà vẫn xử lý POST hợp lệ.
- **“Streamable HTTP và HTTP+SSE đời trước là cùng cấu hình.”** Sai: mô hình endpoint và cách trao đổi thông điệp khác nhau; cần chọn đúng transport theo SDK.

## 9. Checklist thiết kế trước khi đưa vào môi trường thật

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Spring AI Client và Server có cùng transport được hỗ trợ không? | Tài liệu phiên bản starter, kết quả initialize và discovery thành công |
| HTTP endpoint và method đã đúng? | POST nhận JSON-RPC, GET SSE nếu cần và được hỗ trợ |
| Có cần session hay stateless? | Chính sách cấp/hết hạn session, phân phối request qua replica |
| Trường hợp nào cần SSE? | Yêu cầu server push hoặc tiến độ, giới hạn số kết nối và timeout |
| Stream bị cắt thì xử lý ra sao? | Kế hoạch resumption/reconnect, giới hạn retry, đối soát giao dịch |
| Quyền truy cập được áp dụng ở đâu? | Authentication HTTP, authorization theo user/tool/data, audit |
| Kết quả được quan sát thế nào? | Trace request, JSON-RPC ID, tool name, HTTP status, latency, lỗi |
| `ChatClient` xử lý lỗi như thế nào? | Không bịa kết quả tool; phân biệt lỗi kết nối với lỗi nghiệp vụ |

Streamable HTTP phù hợp khi các thành phần Spring AI MCP giao tiếp từ xa qua HTTP và muốn linh hoạt giữa **phản hồi JSON đơn** với **SSE khi cần truyền nhiều thông điệp**. Cơ chế này giúp ứng dụng sử dụng tools, resources và prompts qua hợp đồng MCP thống nhất, nhưng vẫn cần thiết kế rõ cách quản lý session, ranh giới bảo mật, vòng đời request và hành vi khi mất kết nối. Chỉ sau khi kiểm chứng cả POST, tùy chọn GET SSE và luồng tool thực tế mới có thể kết luận tích hợp hoạt động đúng.
