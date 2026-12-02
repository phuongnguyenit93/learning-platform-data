# Định tuyến endpoint MCP và kiểm tra Content-Type cùng Accept

## Mục tiêu bài học

Trong chương **Triển khai MCP Server qua HTTP** của module **SPRING_AI_MCP**, ta sẽ làm rõ một nhóm lỗi thường xuất hiện khi chuyển từ MCP Server chạy qua STDIO sang MCP Server phục vụ qua HTTP: **client gọi đúng tool nhưng lại đi sai endpoint, sai phương thức HTTP hoặc không gửi đúng các header thương lượng nội dung**.

Học xong bài này, bạn có thể:

- Xác định **endpoint MCP**, phân biệt đường dẫn giao thức với đường dẫn REST nghiệp vụ và với endpoint SSE của transport đời cũ.
- Giải thích vai trò khác nhau của request header **`Content-Type`** và **`Accept`**, cũng như response `Content-Type` trong **Streamable HTTP**.
- Phân tích đường xử lý `POST`, `GET` và `DELETE` của một MCP endpoint mà không mặc định mọi phương thức đều bắt buộc được server hỗ trợ.
- Cấu hình một Spring AI MCP Server qua HTTP, đăng ký một tool và xác định URL mà client phải kết nối.
- Dùng `curl` kiểm tra khởi tạo phiên, gọi `tools/list`, nhận JSON hoặc luồng SSE và nhận diện các nhóm lỗi 400/401/403/404/405/406/415.
- Xác minh việc định tuyến qua reverse proxy, CORS, xác thực, session và tính liên tục của luồng phản hồi khi triển khai thực tế.

Trọng tâm bài là **hợp đồng HTTP quanh MCP Server**. Các tên starter, cấu hình và hành vi cụ thể của Spring AI có thể thay đổi theo release; phải dùng một bộ phiên bản Spring Boot, Spring AI và MCP SDK tương thích. Các thông điệp trong ví dụ minh họa cú pháp của một phiên bản giao thức MCP cụ thể, không khẳng định đây là phiên bản mới nhất.

## 1. MCP qua HTTP không phải một REST API tùy ý

**Model Context Protocol (MCP)** định nghĩa hợp đồng để ứng dụng AI khám phá và sử dụng **tools, resources và prompts**. Khi dùng **Streamable HTTP**, dữ liệu nghiệp vụ vẫn được đóng gói thành thông điệp **JSON-RPC**; HTTP là lớp vận chuyển, cung cấp URL, method, request/response headers, kết nối và có thể cung cấp luồng **Server-Sent Events (SSE)**.

Ví dụ một tool `lookup_order` là khả năng MCP. Client không tự gửi:

```http
GET /orders/ORD-1001 HTTP/1.1
```

Thay vào đó, client thường gửi một yêu cầu JSON-RPC đến **MCP endpoint**, chẳng hạn:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"lookup_order","arguments":{"orderId":"ORD-1001"}}}
```

Trong trường hợp này, **`/mcp` là một địa chỉ giao thức**, còn `tools/call` và `lookup_order` là tên phương thức MCP và tên tool nằm **trong body JSON-RPC**. Không tạo thêm URL `/mcp/tools/call` hoặc `/mcp/lookup_order` nếu framework không cung cấp các route như vậy.

### Sơ đồ điểm kết nối

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng host<br/>ChatClient"]
    H --> C["Spring AI MCP Client"]
    C -->|"HTTP POST /mcp<br/>JSON-RPC"| E["MCP endpoint"]
    C <-->|"HTTP GET /mcp nếu hỗ trợ<br/>SSE events"| E
    E --> S["Spring AI MCP Server"]
    S --> T["ToolCallbackProvider"]
    T --> B["Tool / dịch vụ nghiệp vụ"]
    S --> R["Resources / Prompts"]
    E -.-> P["Spring Security, reverse proxy,<br/>Origin, session, logging"]
```

Một endpoint Streamable HTTP có thể phục vụ nhiều loại yêu cầu MCP. **Router HTTP** chọn handler theo path, method và các điều kiện của transport; **MCP server** đọc phần JSON-RPC và quyết định xử lý `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get` hoặc thông báo khác.

### Ba ranh giới cần phân biệt

| Lớp | Thứ cần đúng | Ví dụ lỗi |
| --- | --- | --- |
| Định tuyến HTTP | Scheme, host, port, path, method và cấu hình proxy. | Client gọi `/api/mcp` nhưng server đang công bố `/mcp` → 404. |
| HTTP content negotiation | `Content-Type` của request và `Accept` của client tương thích với cách xử lý của endpoint. | `POST` với `Content-Type: text/plain` hoặc `Accept` thiếu loại phản hồi cần hỗ trợ. |
| Hợp đồng MCP | JSON-RPC hợp lệ, phiên bản giao thức, capabilities, session, tên tool và schema. | HTTP đúng nhưng `tools/call` gọi tool không tồn tại. |

Vì vậy, HTTP 200 hay 202 **không tự chứng minh** một thao tác tool nghiệp vụ đã thành công. Phải xét nội dung JSON-RPC, thông tin lỗi, trạng thái session và kết quả tool.

## 2. `Content-Type` và `Accept` làm hai việc khác nhau

Hai header này dễ bị nhầm vì đều chứa MIME type.

**`Content-Type` mô tả định dạng của dữ liệu đang gửi.** Khi client gửi JSON-RPC trong body của request `POST`, `Content-Type` của request phải chỉ rõ **`application/json`**. Khi server trả phản hồi JSON-RPC dạng JSON, response `Content-Type` tương ứng là **`application/json`**. Nếu server trả luồng SSE, response `Content-Type` tương ứng là **`text/event-stream`**.

**`Accept` mô tả định dạng phản hồi mà client có khả năng nhận.** Với một request **`POST` của Streamable HTTP**, client MCP cần quảng bá khả năng nhận **cả `application/json` và `text/event-stream`**:

```http
Accept: application/json, text/event-stream
```

Lý do: sau khi nhận một JSON-RPC request, server có thể chọn trả **một JSON response** hoặc **một SSE stream** cho response và các event liên quan. Client phải sẵn sàng xử lý hình thức mà server hợp lệ lựa chọn. Giá trị `Accept` ở trên **không ra lệnh server luôn trả SSE**; đó là danh sách media type được chấp nhận.

### Bảng tra cứu nhanh theo chiều dữ liệu

| Bối cảnh | Header | Giá trị cần quan tâm | Ý nghĩa |
| --- | --- | --- | --- |
| Client gửi JSON-RPC qua `POST` | Request `Content-Type` | `application/json` | Body là thông điệp JSON-RPC được mã hóa JSON. |
| Client gửi `POST` | Request `Accept` | `application/json, text/event-stream` | Client có thể nhận phản hồi JSON hoặc SSE. |
| Server trả một JSON-RPC response | Response `Content-Type` | `application/json` | Body phản hồi chứa một đối tượng JSON-RPC. |
| Server trả sự kiện liên tục | Response `Content-Type` | `text/event-stream` | Body là luồng sự kiện SSE; client đọc liên tục. |
| Client mở `GET` để nhận SSE nếu server hỗ trợ | Request `Accept` | `text/event-stream` | Client yêu cầu luồng SSE qua GET. |
| Client gửi `GET` không có body | Request `Content-Type` | Thường không cần | Không có JSON request body để mô tả. |
| Client gửi notification/response qua `POST` | Request `Content-Type` và `Accept` | Như POST thông thường | Server có thể trả 202 Accepted và body rỗng. |

**Không áp cùng một quy tắc cho tất cả HTTP methods.** Yêu cầu “POST phải chấp nhận JSON và SSE” khác với yêu cầu “GET phải chấp nhận SSE”. Đặc biệt, việc client thêm `Content-Type: application/json` vào **GET không có body** không giúp GET trở thành lời gọi `tools/list`.

### Một số biến thể header cần hiểu đúng

HTTP media type không phân biệt chữ hoa/thường theo quy tắc của nó; header name cũng không phân biệt chữ hoa/thường. Một response có thể có tham số như `Content-Type: application/json; charset=utf-8`. Bộ kiểm tra nên so sánh **media type** theo cách parse HTTP, không so sánh nguyên chuỗi với một giá trị cứng rồi từ chối mọi tham số hợp lệ.

Tuy vậy, khi tự dựng request kiểm thử, nên gửi chính xác những giá trị căn bản mà transport yêu cầu để dễ chẩn đoán. Đừng tự đặt `Accept: */*` làm bằng chứng rằng client đã chủ động quảng bá cả JSON và SSE theo hợp đồng Streamable HTTP.

## 3. Một endpoint Streamable HTTP xử lý những HTTP methods nào?

Khi dùng Streamable HTTP, server có một **MCP endpoint** nhận các yêu cầu qua HTTP. Đường dẫn ví dụ là `/mcp`; URL cụ thể là lựa chọn của ứng dụng và cấu hình triển khai.

| Method | Dùng cho | Request/response chính | Điểm cần nhớ |
| --- | --- | --- | --- |
| **`POST /mcp`** | Gửi JSON-RPC request, notification hoặc response từ client tới server. | Request body JSON, `Content-Type: application/json`; Accept bao gồm JSON và SSE. | Với JSON-RPC **request**, server có thể phản hồi JSON hoặc SSE. |
| **`GET /mcp`** | Mở luồng SSE do server gửi tới client **nếu server hỗ trợ**. | Client gửi `Accept: text/event-stream`; server có thể trả `text/event-stream`. | Nếu không hỗ trợ GET stream, server có thể trả **405 Method Not Allowed**; không suy ra toàn bộ server MCP bị hỏng. |
| **`DELETE /mcp`** | Yêu cầu kết thúc một phiên HTTP MCP **nếu server dùng session và hỗ trợ thao tác này**. | Thường mang `Mcp-Session-Id` khi áp dụng. | Hỗ trợ kết thúc phiên là tùy chọn; không mặc định mọi server chấp nhận DELETE. |
| **`OPTIONS /mcp`** | HTTP/CORS preflight trong môi trường browser. | Do lớp HTTP/security/proxy xử lý tùy cấu hình. | Không phải một phương thức JSON-RPC MCP; không nên gán nghiệp vụ tool cho OPTIONS. |

Đặc biệt với **POST**, cần phân biệt loại message trong body:

1. **JSON-RPC request** có `id` (ví dụ `tools/list`): server trả một phản hồi hợp lệ bằng **`application/json`** hoặc **`text/event-stream`** theo hành vi transport.
2. **JSON-RPC notification** (ví dụ `notifications/initialized`): không có `id` nên không có JSON-RPC response tương ứng; server có thể xác nhận bằng **HTTP 202 Accepted**, không kèm body.
3. **JSON-RPC response do client gửi tới server** trong những luồng có hỗ trợ: thông thường cũng được server xác nhận theo cách phù hợp, không được xem như một lời gọi tool mới.

Vì vậy, test nào **bắt mọi POST phải trả HTTP 200 và JSON body** sẽ chẩn đoán sai một server có triển khai Streamable HTTP đúng.

### Chuỗi gọi cơ bản

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant H as HTTP router / Security
    participant M as MCP Server
    participant T as Tool handler
    C->>H: POST /mcp: initialize (JSON, Accept JSON+SSE)
    H->>M: Chuyển JSON-RPC hợp lệ
    M-->>C: JSON hoặc SSE: protocolVersion, capabilities, serverInfo
    Note over C,M: Nếu server cấp Mcp-Session-Id, client lưu cho request sau
    C->>H: POST /mcp: notifications/initialized
    H->>M: Notification
    M-->>C: HTTP 202, body rỗng
    C->>H: POST /mcp: tools/list
    H->>M: MCP request
    M-->>C: JSON hoặc SSE: tools và inputSchema
    C->>H: POST /mcp: tools/call
    H->>M: tools/call(name, arguments)
    M->>T: Kiểm tra input, quyền, thực thi
    T-->>M: Tool result
    M-->>C: JSON hoặc SSE: kết quả / lỗi
```

Sơ đồ cho thấy **quy tắc luồng**, còn mã trạng thái và cách truyền session tùy cấu hình/phiên bản giao thức. Một `initialize` thành công phải được xử lý theo vòng đời phiên bản MCP hai phía đã thương lượng.

## 4. Tạo MCP Server qua HTTP với Spring AI

Để minh họa, xây một Spring Boot MCP Server công bố tool `get_shipping_status`. Công cụ đọc trạng thái một đơn hàng; với hệ thống thực tế phải kiểm tra quyền theo người dùng/tenant.

### Chọn starter

Một dòng Spring AI hỗ trợ MCP Server trên Spring Web MVC thường cung cấp starter theo hướng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Nếu dùng WebFlux, cần chọn starter MCP Server tương thích với stack phản ứng thay vì trộn cả hai cách định tuyến theo thói quen. Để build hoàn chỉnh, dự án phải quản lý đúng **phiên bản Spring Boot, Spring AI BOM** và các dependency cần thiết theo release. Đoạn XML trên chỉ là phần dependency cần thêm vào POM đã có Spring Boot.

**Phân biệt với starter STDIO:** server qua HTTP cần một web stack và endpoint HTTP; server STDIO giao tiếp bằng pipe. Việc chỉ đổi `server.stdio` từ `true` sang `false` trong một ứng dụng không có web starter không bảo đảm tạo ra endpoint Streamable HTTP.

### Cấu hình minh họa cho Streamable HTTP

Trong một số dòng Spring AI có hỗ trợ cấu hình Streamable HTTP, dạng thiết lập có thể như sau:

```yaml
server:
  port: 8080

spring:
  ai:
    mcp:
      server:
        name: shipping-mcp-server
        version: 1.0.0
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

Cấu hình nhằm diễn đạt ba lựa chọn: server dùng HTTP, transport là **Streamable HTTP**, và MCP endpoint là **`/mcp`**. **Tên thuộc tính và giá trị enum phải được xác nhận theo bản Spring AI đang sử dụng.** Một phiên bản khác có thể có mặc định hoặc lựa chọn cấu hình khác; khi áp dụng, hãy kiểm tra endpoint thực tế do starter đăng ký sau khởi động.

Không thêm `spring.main.web-application-type: none` của cấu hình STDIO vào ứng dụng HTTP này. Nếu tắt web application, server sẽ không có listener HTTP trên cổng 8080.

### Công bố tool

Ví dụ Java:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class ShippingTools {

    private final ShippingService shipping;

    public ShippingTools(ShippingService shipping) {
        this.shipping = shipping;
    }

    @Tool(
        name = "get_shipping_status",
        description = "Xem trạng thái giao hàng của đơn hàng được phép truy cập"
    )
    public ShippingView getShippingStatus(
            @ToolParam(description = "Mã đơn hàng, ví dụ ORD-1001")
            String orderId) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{4,12}")) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }

        // Bắt buộc kiểm quyền tại service theo principal đã được xác thực.
        return shipping.findVisibleToCurrentCaller(orderId);
    }
}
```

`ShippingService` và `ShippingView` là lớp nghiệp vụ giả định. Khi xây API thật, phải có cơ chế xác thực và truyền ngữ cảnh quyền đáng tin cậy tới `ShippingService`; tuyệt đối không dùng `userId` do mô hình tự viết trong prompt làm danh tính.

Đăng ký method tool với MCP Server:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ShippingToolConfig {

    @Bean
    ToolCallbackProvider shippingToolCallbacks(ShippingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Spring AI MCP Server starter có thể công bố các callbacks được cấu hình qua `tools/list`. Định tuyến HTTP và việc đăng ký tool là **hai công việc riêng**: `POST /mcp` có thể chạy mà `tools/list` vẫn rỗng nếu chưa đăng ký callback hoặc server không được cấu hình đúng.

### Không tự tạo REST controller trùng route

Nếu starter đã đăng ký MCP endpoint `/mcp`, tránh viết thêm:

```java
// Không nên tự tạo endpoint này để "thử nhận tool".
@PostMapping("/mcp")
public Object handle(@RequestBody String json) {
    return "...";
}
```

Một `@RestController` trùng path/method có thể gây **xung đột route**, hoặc tệ hơn là bắt request trước khi nó đến MCP transport handler. Một REST controller trả chuỗi JSON thường không xử lý đầy đủ initialize, phiên, notifications, streaming, MCP errors và các quy tắc header. Để thêm nghiệp vụ, hãy đăng ký **tool callbacks** hoặc resources/prompts bằng API được MCP starter hỗ trợ.

## 5. Kiểm thử header và endpoint bằng curl

Mục tiêu của `curl` ở đây là **quan sát HTTP request/response** để tìm lỗi route và media type. Một MCP Client/Inspector thực sự vẫn là công cụ nên dùng để kiểm thử toàn bộ vòng đời JSON-RPC và chức năng của server.

Các ví dụ dưới đây giả định:

- Server đang lắng nghe tại **`http://localhost:8080/mcp`**.
- Endpoint hỗ trợ **Streamable HTTP** và phiên bản giao thức minh họa **`2025-06-18`**.
- Chạy local lab không yêu cầu OAuth; khi có xác thực, phải thêm header `Authorization` hợp lệ.
- Giá trị session, protocol version và loại phản hồi phải lấy từ **phản hồi thực tế** của server. Không tự chế ID hay giả định mọi server phát session header.

### 5.1. Gửi initialize đúng media type

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl-lab","version":"1.0"}}}'
```

Giải thích tùy chọn:

- `-i` hiển thị **status line và headers phản hồi** để nhìn `Content-Type` cùng `Mcp-Session-Id` (nếu có).
- `-N` (no buffering) giúp quan sát dữ liệu SSE theo thời gian.
- `--data-binary` truyền nguyên body JSON minh họa; `Content-Type` vẫn phải được khai báo rõ.
- Request có **`Accept: application/json, text/event-stream`** vì server được phép trả JSON hoặc SSE.

Kết quả hợp lệ có thể là một phản hồi JSON-RPC với response `Content-Type: application/json`, hoặc một response theo luồng `text/event-stream`, tùy cách server triển khai và phương thức được gửi. Một JSON response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{"listChanged":true}},"serverInfo":{"name":"shipping-mcp-server","version":"1.0.0"}}}
```

Nếu server dùng stateful session, header `Mcp-Session-Id` có thể xuất hiện ở phản hồi initialize. Client phải giữ và gửi lại session ID đó ở các request tiếp theo theo quy tắc transport. Nếu **không** có session ID, không tự tạo một ID khác để thêm vào request.

**Lưu ý:** ví dụ dùng chuỗi phiên bản `2025-06-18` để minh họa cú pháp. Một server đang chạy bản khác có thể thương lượng giá trị khác hoặc từ chối phiên bản không được hỗ trợ.

### 5.2. Hoàn tất khởi tạo

Sau khi nhận initialize response, client gửi notification `notifications/initialized`. Với stateful server, dùng `Mcp-Session-Id` nhận từ bước trước; khi giao thức yêu cầu, gửi cả `MCP-Protocol-Version` đã thương lượng.

Ví dụ **không có session header**:

```bash
curl -i \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","method":"notifications/initialized"}'
```

Nếu cần session header, thêm:

```http
Mcp-Session-Id: <session-id-do-server-cap>
```

Dòng trong ngoặc nhọn là ký hiệu thay thế; phải nhập **ID thật**, không đưa nguyên dạng placeholder vào request. Đối với notification, một phản hồi **`HTTP 202 Accepted` không kèm body** là bình thường. Không yêu cầu server trả JSON có `id` cho thông báo vốn không có `id`.

### 5.3. Gọi tools/list

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

Trong hệ thống có session, hãy bổ sung `Mcp-Session-Id` từ initialize. Danh sách tools thường chứa tên `get_shipping_status`, description và `inputSchema`. Nếu nhận 200 nhưng danh sách rỗng, cần kiểm tra cấu hình callback provider hoặc quyền công bố tools, chứ không mặc định HTTP routing bị lỗi.

### 5.4. Gọi tool

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18" \
  --data-binary '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_shipping_status","arguments":{"orderId":"ORD-1001"}}}'
```

Trong môi trường production, thêm cơ chế xác thực phù hợp và session ID nếu server yêu cầu. **`Content-Type` đúng chỉ giúp truyền JSON-RPC đúng cách**; server vẫn phải kiểm tra tool tồn tại, schema đầu vào, quyền truy cập đơn hàng và lỗi nghiệp vụ.

### 5.5. Kiểm tra GET theo khả năng server

```bash
curl -i -N \
  -X GET "http://localhost:8080/mcp" \
  -H "Accept: text/event-stream" \
  -H "MCP-Protocol-Version: 2025-06-18"
```

Nếu server hỗ trợ SSE qua GET và yêu cầu session, cần cung cấp session ID thật. Khi đó response có thể giữ kết nối mở với `Content-Type: text/event-stream`. Một số server **chủ động không hỗ trợ GET streaming** và trả `405 Method Not Allowed`; đây có thể là hành vi hợp lệ của transport, không có nghĩa `POST /mcp` bị hỏng.

**Không dùng `GET /mcp?method=tools/list` để thay cho `POST` JSON-RPC.** Cách gửi truy vấn tool như vậy không thuộc hợp đồng Streamable HTTP mặc định.

## 6. Nhận phản hồi JSON hoặc SSE đúng cách

Hai cách trả kết quả của Streamable HTTP phục vụ cùng mục đích: chuyển nội dung JSON-RPC đến client. Khác biệt nằm ở **framing và vòng đời kết nối HTTP**.

### Phản hồi JSON đơn

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}
```

Client parse body thành JSON-RPC response. Nếu body là object hợp lệ nhưng `id` không khớp request, đây là lỗi ghép request/response hoặc lỗi triển khai, không phải lỗi media type.

### Phản hồi SSE stream

Một response có dạng:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: message
data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

Các dòng `event:`, `data:` và dòng trống tạo nên framing SSE. **Không parse toàn bộ body SSE bằng một lần `JSON.parse(...)`** như thể nó là object JSON thông thường. Client đọc từng sự kiện và trích JSON-RPC từ dữ liệu sự kiện theo quy định transport/SDK.

SSE còn liên quan đến proxy buffering, idle timeout, reconnect và quản lý stream. Chỉ thêm `Accept: text/event-stream` không bảo đảm server đang trả SSE: **response `Content-Type` thực tế mới cho biết cách parse**.

### Bảng chẩn đoán theo header

| Request | Kết quả thường kỳ vọng | Giải thích |
| --- | --- | --- |
| POST body JSON, Content-Type JSON, Accept JSON+SSE | Server xử lý JSON-RPC; có thể trả JSON/SSE. | Cách gọi chuẩn cho Streamable HTTP. |
| POST body JSON nhưng Content-Type text/plain | Có thể bị từ chối vì media type sai. | Đổi request Content-Type thành application/json. |
| POST Accept chỉ application/json | Client không quảng bá SSE theo hợp đồng. | Sửa Accept để bao gồm cả hai media types. |
| POST Accept chỉ text/event-stream | Client không quảng bá JSON theo hợp đồng. | Sửa Accept để bao gồm cả hai media types. |
| GET có Accept text/event-stream | SSE nếu server hỗ trợ; hoặc 405 nếu không. | Không cần JSON body hay Content-Type. |
| POST notification hợp lệ | HTTP 202 và body rỗng có thể là kết quả đúng. | Không nhầm với “server không trả nội dung vì lỗi”. |
| POST trả SSE nhưng client dùng JSON parser đơn | Lỗi parse phía client. | Chọn parser theo response Content-Type. |

`Content-Type` và `Accept` thuộc **giao thức HTTP**. Chúng không thay thế `protocolVersion`, `capabilities` hoặc schema MCP; cả hai tầng đều cần đúng.

## 7. HTTP status khác với lỗi JSON-RPC và lỗi tool

Một lỗi MCP có thể xuất hiện trong body ngay cả khi HTTP request đã được transport chấp nhận. Ngược lại, lỗi định tuyến hoặc xác thực HTTP có thể xảy ra **trước khi JSON-RPC được xử lý**.

| Biểu hiện | Nguồn lỗi khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| **404 Not Found** | Sai path, proxy rewrite sai; hoặc session được tham chiếu đã mất tùy trường hợp. | So sánh URL public và URL nội bộ; xem session ID và route thật. |
| **405 Method Not Allowed** | Dùng method không được endpoint chấp nhận, ví dụ GET streaming không hỗ trợ. | Kiểm tra method và hợp đồng transport, không suy ra mọi POST đều lỗi. |
| **400 Bad Request** | JSON sai, header/phiên thiếu hoặc không hợp lệ, nội dung request không phù hợp. | Xem body, request headers, phiên đã khởi tạo và log server. |
| **401 Unauthorized** | Chưa xác thực hoặc token không hợp lệ. | Cấu hình Spring Security/token, đúng đối tượng nhận và thời hạn. |
| **403 Forbidden** | Đã xác thực nhưng không được phép hoặc bị cơ chế bảo vệ HTTP chặn. | Kiểm tra scopes, policy, Origin/CSRF nếu có. |
| **406 Not Acceptable** | Không có kiểu response phù hợp với Accept theo chính sách xử lý. | Xem Accept và khả năng JSON/SSE của client/server. |
| **415 Unsupported Media Type** | Request Content-Type không được endpoint chấp nhận. | POST JSON-RPC phải được khai báo application/json. |
| **200 OK + JSON-RPC error** | HTTP nhận request nhưng MCP xử lý thất bại. | Đọc trường `error` với `code` và `message`. |
| **200 OK + tool result có `isError: true`** | Tool chạy nhưng báo lỗi thực thi theo hợp đồng tool. | Kiểm tra nguyên nhân nghiệp vụ, quyền và trạng thái thực thi. |
| **202 Accepted, body rỗng** | Notification/response của client được chấp nhận. | Có thể hoàn toàn đúng, không bắt buộc server trả JSON. |
| **502/503/504** | Proxy/upstream lỗi hoặc timeout. | Xem reverse proxy, server process, backend và thời hạn chờ. |

Các mã **406** và **415** là mã HTTP phổ biến cho lỗi thương lượng kiểu nội dung; **không được giả định mọi Spring AI MCP Server đều trả chính xác hai mã này**. Framework, phiên bản MCP SDK và lớp security/proxy có thể chọn mã khác. Hãy kiểm tra response thực, log và hợp đồng triển khai trước khi kết luận.

### Ví dụ lỗi JSON-RPC

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

Đây là lỗi **của tầng JSON-RPC**, khác với HTTP 404 của route `/mcp`. Một tool không có tên trong `tools/list` có thể được thông báo bằng lỗi khác theo cách MCP Server xử lý `tools/call`; đừng gán cứng mọi lỗi “không tìm thấy tool” vào `-32601`.

## 8. Reverse proxy: endpoint public và endpoint nội bộ

Trong thực tế, Spring Boot có thể lắng nghe nội bộ trên `http://shipping-service:8080/mcp` nhưng MCP Client dùng URL public `https://ai.example.com/agent/mcp`.

```mermaid
flowchart LR
    C["MCP Client<br/>https://ai.example.com/agent/mcp"]
    P["Gateway / reverse proxy<br/>TLS, auth, routing"]
    S["Spring AI MCP Server<br/>http://shipping-service:8080/mcp"]
    C -->|"POST/GET/DELETE theo hỗ trợ"| P
    P -->|"rewrite /agent/mcp → /mcp"| S
    S -->|"JSON hoặc SSE"| P
    P -->|"headers và stream nguyên vẹn"| C
```

Những lỗi triển khai thường gặp:

- **Path prefix:** proxy chuyển nguyên `/agent/mcp` tới backend chỉ đăng ký `/mcp` nên backend trả 404. Cần rewrite có chủ đích hoặc cấu hình context path/router khớp.
- **Không chuyển đúng method:** gateway chỉ cho GET, trong khi MCP client gửi POST.
- **Lọc/mất header:** gateway làm mất `Accept`, `Content-Type`, `Mcp-Session-Id` hoặc `MCP-Protocol-Version`.
- **Response Content-Type bị thay đổi:** proxy gán `application/json` cho body SSE, khiến client dùng parser sai.
- **Buffering SSE:** proxy gom dữ liệu SSE, làm client tưởng request treo hoặc timeout.
- **Idle timeout:** proxy cắt kết nối lâu khi server đang gửi stream.
- **Session không nhất quán:** các request cùng session đến instance không nhận biết session, gây lỗi 404/400 hoặc mất trạng thái.

Khi kiểm thử, hãy dùng cả **URL backend nội bộ** và **URL public** (theo chính sách mạng), so sánh HTTP status, request/response headers và thời gian nhận từng event SSE. Một request thành công ở backend nhưng thất bại ở public thường là dấu hiệu của **cấu hình proxy/security**, không nhất thiết là lỗi tool.

### CORS và Origin

Browser có thể gửi `OPTIONS` preflight khi gọi MCP endpoint bằng JavaScript. CORS do web stack/security/gateway xử lý; MCP Client chạy ở backend không nhất thiết cần cơ chế này.

**Origin validation** rất quan trọng đối với MCP Server dùng HTTP, nhất là server bind ở localhost để tránh nguy cơ **DNS rebinding**. Chỉ cho phép origin dự kiến và triển khai xác thực thích hợp. Đừng giải quyết lỗi CORS bằng cách cho mọi origin truy cập mọi tool; cấu hình CORS không thay thế quyền nghiệp vụ.

Khi có OAuth hoặc token, server phải xác thực token theo yêu cầu bảo mật của triển khai; không chuyển token tùy tiện vào prompt, mô tả tool hoặc nhật ký. Đặc biệt, tool truy xuất dữ liệu khách hàng cần kiểm quyền theo từng đối tượng/tenant tại dịch vụ nghiệp vụ.

## 9. Session và các header MCP khác có liên quan

Ngoài `Content-Type` và `Accept`, Streamable HTTP còn có các header giúp duy trì sự nhất quán của phiên.

### `Mcp-Session-Id`

Một server có thể chọn cơ chế quản lý session. Khi cấp session ID trong phản hồi initialize, client cần gửi lại ID đó ở các request tiếp theo theo hợp đồng transport. Thiếu hoặc sai session ID có thể khiến server từ chối request dù `Content-Type` và `Accept` đều đúng.

**Không giả định server nào cũng phát session ID.** Một triển khai stateless có thể không cần phiên HTTP cố định. Cách quản lý session phải được xác nhận bằng response thực tế và tài liệu của release MCP SDK.

### `MCP-Protocol-Version`

Sau khởi tạo, client dùng phiên bản MCP đã thương lượng và gửi header biểu thị phiên bản theo các quy tắc của giao thức tương ứng. Nếu client gửi giá trị không được server hỗ trợ, lỗi phát sinh ở **khả năng tương thích phiên bản**, không phải lỗi MIME type.

### `Authorization`

HTTP server từ xa cần cơ chế xác thực phù hợp. Nếu endpoint yêu cầu token, một request curl chưa có token sẽ có thể nhận 401/403 trước khi tới router MCP. Khi debug lỗi header, cần phân biệt **thiếu quyền** và **sai Content-Type/Accept**.

### Thứ tự chẩn đoán đáng tin cậy

1. URL và method có đến đúng endpoint không?
2. Có lớp proxy/security từ chối request trước MCP không?
3. POST có `Content-Type: application/json` và `Accept` bao gồm JSON + SSE không?
4. Session ID và protocol version đã đúng chưa?
5. JSON-RPC body có hợp lệ và tương thích với giai đoạn khởi tạo không?
6. Tool có được công bố, tham số có đúng schema, caller có đủ quyền không?
7. Response `Content-Type` là JSON hay SSE, client có parse đúng không?

Thứ tự này giúp tránh sửa sai: chẳng hạn khi nhận 404 từ gateway, chỉnh Java method `@Tool` sẽ không giải quyết được.

## 10. Tự xây bộ kiểm thử header và route

Một bộ kiểm thử hữu ích nên có cả **ca thành công**, **ca bị từ chối có kiểm soát**, **ca phản hồi stream** và **ca session**. Ví dụ dưới đây áp dụng cho server có endpoint `/mcp` và hỗ trợ Streamable HTTP.

| Ca kiểm thử | Request | Kết quả cần xác minh |
| --- | --- | --- |
| URL đúng | POST `/mcp` với initialize hợp lệ. | Route tồn tại; trả JSON/SSE theo hợp đồng, không phải REST handler khác. |
| URL sai | POST `/mcp/typo`. | Bị từ chối ở tầng route, không gọi tool. |
| Sai method | PUT `/mcp` với JSON-RPC. | Không thực thi tool; phản hồi method không hỗ trợ phù hợp. |
| GET có SSE | GET `/mcp` với `Accept: text/event-stream`. | SSE nếu được hỗ trợ; 405 nếu GET streaming không được triển khai. |
| POST đúng media type | JSON-RPC body, Content-Type JSON, Accept JSON+SSE. | Server xử lý đến lớp MCP; phản hồi có Content-Type hợp lệ. |
| POST sai Content-Type | Body JSON nhưng khai báo `text/plain`. | Request bị từ chối hoặc báo lỗi media type rõ ràng; không gọi tool. |
| POST Accept không đủ | Chỉ gửi `application/json`. | Phát hiện bất tương thích Accept so với hợp đồng; xem mã lỗi cụ thể của stack. |
| POST không có Accept | Không công bố JSON + SSE. | Phát hiện request không tuân hợp đồng của transport; không giả định client chuẩn. |
| Notification | POST `notifications/initialized` sau initialize. | Phản hồi 202 body rỗng là trường hợp hợp lệ. |
| Kết quả JSON | Response Content-Type `application/json`. | Client parse đúng JSON-RPC và ghép `id`. |
| Kết quả SSE | Response Content-Type `text/event-stream`. | Client đọc từng SSE event, không parse toàn stream như một JSON object. |
| Thiếu session | Với server stateful, request sau initialize thiếu ID. | Bị xử lý theo quy tắc session; không tới tool trái phép. |
| Sai phiên bản | `MCP-Protocol-Version` không tương thích. | Báo lỗi thương lượng phiên bản, không ngụy trang thành thành công. |
| Thiếu token | Gọi endpoint được bảo vệ nhưng không xác thực. | 401/403 phù hợp; không lộ dữ liệu/tool nhạy cảm. |
| Proxy rewrite | POST qua URL public có prefix. | Request đến cùng handler, headers và SSE không mất. |
| Tool unauthorized | Gọi `get_shipping_status` cho đơn ngoài quyền. | Server/service từ chối dù HTTP và JSON-RPC hợp lệ. |

### Pseudotest cho Spring AI MCP Server

```text
Given  Spring AI MCP Server đang chạy qua Streamable HTTP tại /mcp
And    tool get_shipping_status đã được đăng ký

When   client POST /mcp gửi initialize
And    Content-Type = application/json
And    Accept bao gồm application/json, text/event-stream
Then   client đọc được initialize response hợp lệ (JSON hoặc SSE)
And    lưu Mcp-Session-Id nếu server cấp

When   client hoàn tất notifications/initialized
And    POST /mcp gửi tools/list với session/protocol headers phù hợp
Then   danh sách có get_shipping_status

When   client POST /mcp gửi tools/call với orderId hợp lệ
Then   kết quả phù hợp quyền người gọi

When   client POST /mcp với Content-Type = text/plain
Then   không có tool nào được thực thi
And    lỗi được phản hồi có kiểm soát

When   client gọi URL không được định tuyến
Then   lỗi thuộc tầng HTTP route, không phải tool result
```

Đây là kịch bản kiểm thử hành vi, không phải test framework chạy trực tiếp. Kiểm thử tích hợp thực tế nên dùng MCP SDK client hoặc test harness hỗ trợ initialize/session, ngoài các lệnh curl đơn lẻ.

### Kiểm tra một HTTP response gồm những gì?

Để chẩn đoán đầy đủ, ghi lại **method, path, request Content-Type, request Accept, status, response Content-Type và loại message JSON-RPC**. Nếu có session, dùng mã tương quan thay vì log nguyên session ID. Không lưu access token hoặc dữ liệu nhạy cảm của khách hàng.

Một hệ thống giám sát có thể phân loại lỗi theo:

- `route_not_found`, `method_not_allowed`;
- `unsupported_request_media_type`, `unacceptable_response_media_type`;
- `invalid_json_rpc`, `unsupported_protocol_version`;
- `missing_session`, `unauthenticated`, `forbidden`;
- `tool_not_found`, `tool_validation_error`, `tool_execution_error`;
- `stream_timeout`, `proxy_disconnect`.

Tên phân loại trên là gợi ý vận hành; chúng không phải mã lỗi chính thức bắt buộc của MCP.

## 11. Bài tập tình huống: “Client kết nối được nhưng gọi tool thất bại”

Một nhóm phát triển có Spring AI MCP Server qua HTTP. Trong môi trường máy cá nhân, tool `get_shipping_status` hoạt động; ở môi trường có gateway, client báo lỗi. Bạn thu được bốn dấu vết:

**Dấu vết A**

```http
POST /api/mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

HTTP/1.1 404 Not Found
```

Backend thực tế đăng ký `/mcp`, gateway chưa cấu hình rewrite.

**Dấu vết B**

```http
POST /mcp HTTP/1.1
Content-Type: text/plain
Accept: application/json, text/event-stream

HTTP/1.1 415 Unsupported Media Type
```

Body là JSON-RPC nhưng client khai báo sai định dạng.

**Dấu vết C**

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json

HTTP/1.1 406 Not Acceptable
```

Client chỉ quảng bá JSON, trong khi transport yêu cầu có cả JSON và SSE; lưu ý mã HTTP chính xác phụ thuộc server.

**Dấu vết D**

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","id":10,"result":{"content":[{"type":"text","text":"Đang giao hàng"}]}}
```

Client cố `JSON.parse` toàn bộ body và báo lỗi ký tự `e` đầu dòng `event`.

**Yêu cầu:** với mỗi dấu vết, xác định **lớp chịu trách nhiệm** (routing, request media type, Accept hoặc response parser), sửa request/gateway/client theo hợp đồng Streamable HTTP và nêu ca kiểm thử hồi quy. Trả lời thêm: nếu server trả 202 body rỗng sau `notifications/initialized`, liệu đó có phải lỗi không?

**Hướng giải quyết:** A sửa mapping path tại gateway hoặc client, B khai báo Content-Type JSON, C gửi Accept JSON + SSE, D xử lý SSE theo các event và parse payload JSON-RPC bên trong. 202 rỗng sau notification là một phản hồi hợp lệ.

## Ghi nhớ

Với **Spring AI MCP Server qua Streamable HTTP**, endpoint MCP (ví dụ `/mcp`) là cửa vào cho **các thông điệp JSON-RPC**, không phải một bộ URL REST riêng cho từng tool. `POST` gửi body `application/json` và quảng bá khả năng nhận **`application/json` cùng `text/event-stream`** qua header `Accept`. Server có thể trả JSON hoặc SSE tùy message và khả năng transport; `GET` dùng để nhận SSE nếu được hỗ trợ, còn 202 body rỗng có thể là phản hồi đúng cho notification. Khi gặp lỗi, hãy lần lượt kiểm tra **route → method → headers → phiên → JSON-RPC → tool/điều kiện nghiệp vụ → response parser**, đặc biệt qua proxy và lớp xác thực.
