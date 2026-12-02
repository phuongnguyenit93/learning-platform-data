# Cấu hình Streamable HTTP Server với WebMVC

> **Chương:** Triển khai MCP Server qua HTTP  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Tạo một MCP Server chạy Spring Boot WebMVC, công bố tool qua **Streamable HTTP**, kết nối từ MCP Client và `ChatClient`, đồng thời thiết kế endpoint, transport, xác thực và kiểm thử lỗi. Ví dụ tập trung vào một dịch vụ tra cứu trạng thái đơn hàng chỉ đọc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của Spring AI MCP Server, Spring MVC và Streamable HTTP trong đường đi từ mô hình đến nghiệp vụ.
2. Chọn starter WebMVC, dependency và cấu hình `spring.ai.mcp.server.*` phù hợp với phiên bản Spring AI đang dùng.
3. Công bố một Java tool với `@Tool` và `ToolCallbackProvider`, chạy server HTTP và kiểm tra bằng MCP Client.
4. Phân biệt Streamable HTTP với transport SSE cũ, stdio và các chế độ giao thức legacy/modern.
5. Đọc được vòng đời MCP, yêu cầu `initialize` trong legacy, cách dùng HTTP headers và ý nghĩa của `tools/list`, `tools/call`.
6. Xử lý bảo mật, quyền truy cập, request timeout, lỗi protocol, quản lý kết nối và triển khai sau reverse proxy.
7. Thiết kế bộ kiểm thử từ tool Java đến tương tác MCP thực tế và tích hợp `ChatClient`.

## 1. Cần một MCP Server HTTP để làm gì?

Giả sử ứng dụng trợ lý nội bộ nhận câu hỏi:

> “Kiểm tra trạng thái đơn DH-42 và cho biết đơn đang ở giai đoạn nào.”

Mô hình ngôn ngữ không biết dữ liệu đơn hàng mới nhất. Thay vì gắn trực tiếp một REST client riêng vào từng chatbot, nhóm triển khai **MCP Server** công bố tool `get_order_status` để nhiều host AI có thể khám phá và gọi theo hợp đồng MCP.

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng trợ lý<br/>Spring AI ChatClient"]
    H --> M["Mô hình ngôn ngữ"]
    M -->|"Đề nghị gọi tool"| H
    H --> C["MCP Client"]
    C <-->|"JSON-RPC / Streamable HTTP"| S["Spring Boot WebMVC<br/>MCP Server"]
    S --> T["ToolCallbackProvider"]
    T --> B["OrderService / REST / DB"]
    B --> T
    T --> S
    S --> C
    C --> H
    H -->|"Kết quả tool cho mô hình"| M
    M --> H
    H --> U
```

**Spring AI MCP Server** chịu trách nhiệm công bố và thực thi các khả năng MCP. **Spring WebMVC** cung cấp hạ tầng HTTP trên Servlet stack. **Streamable HTTP** xác định cách thông điệp MCP được trao đổi qua HTTP, bao gồm request/response JSON-RPC và phản hồi dạng stream ở những tình huống cần thiết.

Các vai trò khác nhau:

- **Tool**: hành động có tên, mô tả và schema đầu vào, ví dụ `get_order_status(orderId)`.
- **Resource**: nội dung có thể đọc qua URI, chẳng hạn `orders://policies/returns`.
- **Prompt**: mẫu prompt có tên và tham số do server công bố.
- **MCP Client**: kết nối, khám phá và yêu cầu những khả năng mà server cung cấp.
- **`ChatClient`**: API của ứng dụng Spring AI để phối hợp mô hình; một tool provider/adapter chuyển các tool MCP thành callback mà runtime có thể gọi.

MCP Server **có thể sử dụng REST API** để tra cứu đơn hàng ở phía sau; MCP và REST không loại trừ nhau. REST API vẫn có thể phục vụ web/mobile, trong khi MCP công bố hợp đồng tiện cho các ứng dụng AI.

## 2. Vì sao chọn WebMVC và Streamable HTTP?

Có nhiều cách chạy một MCP Server trong hệ sinh thái Spring AI. Chọn theo vị trí triển khai, kiểu I/O và client cần phục vụ.

| Phương án | Mô hình vận hành | Phù hợp khi | Điểm cần kiểm tra |
|---|---|---|---|
| **WebMVC + Streamable HTTP** | Spring Boot Servlet server, endpoint HTTP | Dịch vụ chạy độc lập, backend Java/JPA hoặc hạ tầng Spring MVC sẵn có | Starter WebMVC, endpoint, protocol, session, TLS và quyền |
| **WebFlux + Streamable HTTP** | Reactive HTTP stack | Nhiều request I/O đồng thời, backend và xử lý reactive | Không đưa thao tác blocking vào event loop |
| **stdio** | Client giao tiếp với tiến trình qua stdin/stdout | Tool cục bộ hoặc môi trường IDE | Process lifecycle, quyền OS, stdout chỉ dành cho MCP |
| **HTTP + SSE legacy** | Kênh sự kiện và endpoint gửi thông điệp kiểu cũ | Tương thích với client/server chưa chuyển sang Streamable HTTP | Khác endpoint và mô hình request của Streamable HTTP |

WebMVC là lựa chọn phù hợp khi ứng dụng đã dùng Spring MVC và các công cụ nghiệp vụ có kiểu lập trình tuần tự. HTTP transport giúp triển khai MCP Server như một dịch vụ riêng và cho phép kết nối qua mạng, nhưng cũng đòi hỏi cấu hình bảo mật, ingress và timeout có trách nhiệm.

**Đừng nhầm “Streamable HTTP” với “trả text/event-stream trong mọi response”.** Tùy method và đặc tả/transport revision, server có thể phản hồi một JSON object, một HTTP stream hoặc trạng thái HTTP thích hợp. MCP Client phải xử lý hợp đồng transport, không phân tích mọi response như một REST JSON thông thường.

## 3. Kiểm tra phiên bản trước khi cấu hình

Spring AI, MCP Java SDK và đặc tả MCP có **ba hệ phiên bản riêng**. Khi triển khai WebMVC Server, cần ghi lại:

| Trục | Kiểm tra gì? | Tại sao? |
|---|---|---|
| Spring Boot | Bản tương thích với Spring AI release và Java runtime | Xác định WebMVC, auto-configuration và Servlet stack |
| Spring AI | BOM, starter `spring-ai-starter-mcp-server-webmvc`, thuộc tính server | Tên starter, bean và cấu hình có thể thay đổi giữa releases |
| MCP Java SDK | Bản được BOM giải quyết thực tế | Quyết định API, serialization, transport và khả năng |
| MCP protocol revision | Legacy hay modern, danh sách revisions hai đầu hiểu | Tránh kết nối sai handshake và message format |
| Transport | Streamable HTTP, SSE legacy, stateless variant | Chọn đúng endpoint và lifecycle |
| Khả năng MCP | Tools, resources, prompts và tính năng phụ trợ | Không phải server nào cũng công bố mọi loại |

Trong các dòng Spring AI có lựa chọn `spring.ai.mcp.server.protocol`, có thể gặp các giá trị như `SSE`, `STREAMABLE`, `STATELESS` hoặc `MODERN`. **Chúng không đồng nghĩa**:

- `STREAMABLE` thường chỉ Streamable HTTP theo **hợp đồng legacy** với quy tắc vòng đời và session tương ứng.
- `STATELESS` trong một số starter chỉ cơ chế HTTP không duy trì session của **dòng legacy**; không tự đồng nghĩa protocol modern.
- `MODERN` chỉ hợp đồng MCP mới ở những phiên bản Spring AI/SDK có hỗ trợ; thông điệp và lifecycle của nó có khác biệt quan trọng so với legacy.
- `SSE` là transport HTTP/SSE của các triển khai đời trước; không thay thế bằng cách đơn thuần đổi tên endpoint.

Bài thực hành dưới đây dùng **`protocol: STREAMABLE` theo hướng legacy**. Khi triển khai modern, phải đổi cấu hình và quy trình kiểm thử theo tài liệu của đúng release, không tái sử dụng nguyên lệnh handshake legacy.

## 4. Cấu trúc dự án MCP Server với WebMVC

Ví dụ sử dụng Spring Boot, Java và Maven. Cấu trúc minh họa:

```text
orders-mcp-server/
  pom.xml
  src/main/java/com/example/ordersmcp/
    OrdersMcpServerApplication.java
    OrderStatus.java
    OrderTools.java
    McpToolsConfiguration.java
  src/main/resources/
    application.yml
    application-dev.yml
    application-prod.yml
  src/test/java/com/example/ordersmcp/
    OrderToolsTest.java
```

Đây là sơ đồ tổ chức gợi ý, không phải tệp được tạo bởi bài học. Các package, dependency và version cần thống nhất theo dự án.

### 4.1. Khai báo dependency

Trong `pom.xml`, sử dụng Spring AI BOM cùng starter HTTP WebMVC:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

`spring-ai.version` là property do dự án quản lý và phải được đặt thành **một phiên bản Spring AI đã chọn cụ thể**. Cấu hình Spring Boot parent/BOM, Java, Maven plugin và repository phù hợp cũng cần có trong `pom.xml` hoàn chỉnh. Không tự thêm một phiên bản MCP Java SDK lệch khỏi BOM nếu chưa kiểm tra tương thích binary.

Starter MCP Server WebMVC khác **MCP Client starter**. Phía server không cần SDK model để công bố một Java tool, trừ khi chính server còn thực hiện tác vụ AI nội bộ. Ứng dụng tiêu thụ có thể dùng starter MCP Client ở một dịch vụ khác.

### 4.2. Main application

```java
package com.example.ordersmcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersMcpServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersMcpServerApplication.class, args);
    }
}
```

Nếu không có lý do riêng, giữ cấu hình HTTP trong `application*.yml` và nghiệp vụ trong `@Service`; không hard-code endpoint hoặc token vào lớp ứng dụng chính.

## 5. Cấu hình Spring AI MCP Server bằng YAML

### 5.1. Server dùng Streamable HTTP trong môi trường dev

```yaml
# src/main/resources/application-dev.yml
server:
  port: 8081

spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

Ý nghĩa:

- `server.port` là cổng của Spring Boot WebMVC, ở đây `8081`.
- `name` và `version` là metadata danh tính/phần mềm MCP Server; **không phải** protocol revision.
- `type: SYNC` chọn API phía server theo starter có hỗ trợ lựa chọn sync/async.
- `protocol: STREAMABLE` chọn chế độ Streamable HTTP **legacy** trong phiên bản hỗ trợ.
- `streamable-http.mcp-endpoint: /mcp` là ví dụ cấu hình đường dẫn endpoint; **kiểm tra đúng tên property theo release đã khóa**.

Thông thường endpoint hoàn chỉnh trong môi trường dev là `http://localhost:8081/mcp`, nếu server áp dụng chính xác path trong cấu hình và không có `server.servlet.context-path` hoặc rewrite ở gateway.

Chỉ đặt các property được starter của dự án thật hỗ trợ. Khi một property không còn hợp lệ hoặc đã đổi tên giữa releases, có trường hợp Spring Boot vẫn khởi động nhưng giữ giá trị mặc định; vì vậy cần **kiểm tra endpoint thực tế và phản hồi MCP** chứ không kết luận từ log “Started” đơn thuần.

### 5.2. Cấu hình chung và profile triển khai

Một hệ thống có thể đặt metadata server ở `application.yml`, còn endpoint/network theo profile:

```yaml
# application.yml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
```

```yaml
# application-dev.yml
server:
  port: 8081

logging:
  level:
    org.springframework.ai.mcp: DEBUG
```

```yaml
# application-prod.yml
server:
  port: ${SERVER_PORT:8080}

logging:
  level:
    root: INFO
```

Bật bằng `SPRING_PROFILES_ACTIVE=dev` hoặc `SPRING_PROFILES_ACTIVE=prod` trong môi trường phù hợp. Không bật đồng thời những profile môi trường xung đột. Ở production, nên dùng TLS tại ứng dụng hoặc reverse proxy, xác thực người gọi và giới hạn truy cập.

**Lưu ý:** Với cấu hình `protocol: MODERN` ở những bản mới, tính chất handshake và trường metadata giao thức có thể khác; không giữ nguyên toàn bộ testcase legacy trong mục 8 bên dưới.

## 6. Công bố tool thực tế bằng `@Tool`

MCP Server cần một năng lực cụ thể để client khám phá. Ta xây tool **đọc trạng thái đơn hàng** bằng dữ liệu giả, giúp thực hành mà không chạm dữ liệu thật.

### 6.1. Kiểu kết quả

```java
package com.example.ordersmcp;

// Ví dụ dữ liệu thuần, có thể đặt thành file OrderStatus.java.
public record OrderStatus(
        String orderId,
        String status,
        String updatedAt
) {}
```

### 6.2. Java service định nghĩa công cụ

```java
package com.example.ordersmcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class OrderTools {

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng giả lập theo mã đơn; chỉ đọc."
    )
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Mã đơn hàng, ví dụ DH-42") String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-[0-9]{1,8}")) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }

        if ("DH-42".equals(orderId)) {
            return new OrderStatus(
                "DH-42", "IN_TRANSIT", "2026-11-28T08:00:00Z"
            );
        }

        return new OrderStatus(orderId, "NOT_FOUND", null);
    }
}
```

Đây là mock nghiệp vụ để học. `NOT_FOUND` không có nghĩa mọi ứng dụng được quyền tiết lộ sự tồn tại của mã đơn khác. Trong sản phẩm thật, server/backend phải xác thực danh tính và kiểm tra quyền xem từng đơn hàng trước khi trả dữ liệu.

Chú ý:

- `@Tool` mô tả công cụ ở tầng Spring AI; `@ToolParam` mô tả đầu vào cho schema.
- Tên tool nên ổn định và phân biệt với các tool khác, nhất là khi một MCP Client kết nối nhiều server.
- Mô tả giúp mô hình chọn tool nhưng **không phải cơ chế authorization**.
- Validation ở đây chỉ minh họa định dạng; backend cần kiểm tra quy tắc nghiệp vụ và quyền.
- Exception từ code có thể được SDK chuyển thành kết quả tool báo lỗi hoặc lỗi khác tùy đường xử lý; không giả định nó trở thành HTTP 400 giống REST controller.

### 6.3. Đăng ký tool để MCP Server công bố

```java
package com.example.ordersmcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Trong các dòng Spring AI hỗ trợ cơ chế này, MCP Server starter có thể sử dụng `ToolCallbackProvider` được đăng ký trong Spring context để công bố `@Tool` dưới dạng MCP tools. Khả năng tự thu thập provider/annotation phụ thuộc phiên bản starter và cấu hình, nên kiểm chứng bằng `tools/list`.

**Điểm phân biệt:** Một method có `@Tool` chưa bảo đảm MCP Server đã công bố nó. Cần đăng ký callback/provider và xác minh server nhận được đúng schema. Ngược lại, một `ToolCallback` chạy trong cùng ứng dụng `ChatClient` không tự tạo ra một MCP Server HTTP.

## 7. Vòng đời HTTP của MCP Server

MCP dùng thông điệp **JSON-RPC 2.0**. HTTP chỉ là lớp vận chuyển; không phải mỗi tool tương ứng một REST endpoint như `GET /orders/{id}`.

Ở Streamable HTTP legacy, một client thường:

1. Gửi `initialize` để thương lượng protocol revision và capabilities.
2. Đọc phản hồi server; sử dụng protocol revision mà hai phía hỗ trợ.
3. Gửi `notifications/initialized` theo trình tự handshake.
4. Gọi `tools/list` để lấy tên, mô tả và schema các tool đang có.
5. Gọi `tools/call` với tên và đối số của tool.
6. Nhận kết quả tool hoặc tín hiệu lỗi; tiếp tục request khác hoặc đóng kết nối theo quy tắc transport/session.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant W as WebMVC /mcp
    participant T as OrderTools
    C->>W: POST initialize
    W-->>C: protocolVersion + capabilities + serverInfo
    C->>W: notifications/initialized
    C->>W: POST tools/list
    W-->>C: get_order_status + inputSchema
    C->>W: POST tools/call(orderId=DH-42)
    W->>T: getOrderStatus("DH-42")
    T-->>W: OrderStatus
    W-->>C: CallToolResult
```

### 7.1. Header và phương thức HTTP

Với Streamable HTTP legacy, client cần tôn trọng quy định transport:

| Thành phần | Vai trò | Ghi chú |
|---|---|---|
| `POST /mcp` | Gửi yêu cầu/thông báo JSON-RPC | Endpoint ví dụ, có thể thay đổi theo config |
| `Content-Type: application/json` | Xác định request body | Bắt buộc khi gửi JSON |
| `Accept: application/json, text/event-stream` | Client sẵn sàng nhận JSON hoặc event stream | Đúng định dạng của transport có thể được SDK thêm tự động |
| `MCP-Protocol-Version` | Truyền protocol revision trong những trường hợp đặc tả yêu cầu | Không nhầm với `server.version` |
| `Mcp-Session-Id` | Định danh session nếu server khởi tạo/cấp session | Cần gửi lại trên request tương ứng khi transport yêu cầu |
| `GET /mcp` | Có thể dùng để mở stream khi server hỗ trợ | Không phải mọi server đều cho phép GET |
| `DELETE /mcp` | Có thể dùng kết thúc session khi server hỗ trợ | Không áp dụng máy móc cho mọi mode/SDK |

Phản hồi có thể là JSON thông thường hoặc event stream, tùy method, loại thông điệp và server. Chẳng hạn, một notification có thể nhận một HTTP status xác nhận mà không có JSON-RPC result body; không ép mọi HTTP response thành một `CallToolResult`.

### 7.2. Vì sao không kiểm tra bằng `curl GET /mcp` rồi kết luận server hỏng?

Một MCP Server chỉ xử lý một số HTTP method, header và lifecycle cụ thể. `GET /mcp` có thể trả `405 Method Not Allowed` khi GET streaming không được bật. `POST /mcp` thiếu `Accept`, content type hoặc session phù hợp có thể bị từ chối ngay cả khi server hoạt động đúng.

**Điều kiện xác nhận MCP Server hoạt động:** một MCP Client đúng revision/transport hoàn tất kết nối, `tools/list` trả về tool mong đợi và `tools/call` trả đúng dữ liệu.

### 7.3. Minh họa request khởi tạo legacy

Một yêu cầu JSON-RPC khởi tạo có dạng:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "orders-lab-client",
      "version": "1.0.0"
    }
  }
}
```

`2025-06-18` chỉ là **một protocol revision minh họa**. Server/SDK có thể hỗ trợ revision khác. Nếu thử từ terminal trong môi trường dev, có thể gửi:

```bash
curl -i -X POST http://localhost:8081/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"orders-lab-client","version":"1.0.0"}}}'
```

Lệnh này minh họa **thông điệp đầu tiên**, không phải một MCP Client hoàn chỉnh. Nó có thể nhận JSON hoặc SSE, có thể được server cấp session header và còn cần gửi `notifications/initialized`, sử dụng protocol revision phù hợp trước khi gọi tool. Trên PowerShell, dùng `curl.exe` nếu muốn cú pháp của curl, tránh alias `curl` trong Windows PowerShell đời cũ.

Để thực hành chắc chắn, ưu tiên một MCP Inspector hoặc MCP Client SDK hỗ trợ đúng revision; nó sẽ tự quản lý handshake, session và headers.

## 8. Tích hợp MCP Client với server WebMVC

MCP Server WebMVC không biết mô hình hay `ChatClient` của ứng dụng tiêu thụ; nó chỉ nhận yêu cầu MCP từ client được cấp quyền. Một ứng dụng Spring AI phía ngoài cần MCP Client starter/adapter tương thích.

Ví dụ cấu hình client Streamable HTTP (kiểm tra prefix/endpoint theo bản Spring AI đang dùng):

```yaml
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

Với nhiều phiên bản starter, `url` là base URL và endpoint mặc định là `/mcp`; một số phiên bản lại có thuộc tính endpoint riêng hoặc quy tắc ghép URL khác. Vì vậy, **xem request thực tế và docs của version**, tránh ghép `/mcp/mcp`. Nếu server sử dụng legacy thì MCP Client cũng phải nói legacy, không đơn thuần bật `MODERN`.

Phía `ChatClient`, các tool tìm thấy từ MCP Client cần được đưa vào runtime Spring AI. Một ví dụ định hướng wiring:

```java
// Ví dụ khái niệm: kiểu provider cụ thể tùy phiên bản Spring AI.
@Bean
ChatClient assistant(ChatClient.Builder builder,
                     ToolCallbackProvider mcpToolProvider) {
    return builder
            .defaultToolCallbacks(mcpToolProvider)
            .build();
}
```

MCP Client khởi tạo kết nối và thực hiện `tools/list`; provider tạo ra các callbacks từ tools đã khám phá. Khi mô hình phát yêu cầu `get_order_status`, `ChatClient` có thể gọi callback để chuyển thành `tools/call` tới server WebMVC.

**Kết nối TCP/HTTP thành công chưa đủ:** xác nhận tên tool được đưa vào model, mô hình thực sự phát tool call và result đi lại được. Với resources/prompts, việc client đọc được chúng không đồng nghĩa chúng tự động được gắn thành tool callbacks.

## 9. Công bố resources và prompts qua HTTP

Một MCP Server có thể công bố:

| Loại khả năng | Ví dụ | Phương thức client thường cần |
|---|---|---|
| Tools | `get_order_status`, `estimate_delivery` | `tools/list`, `tools/call` |
| Resources | `orders://policies/returns` | `resources/list`, `resources/read` |
| Prompts | `explain_delivery_issue` | `prompts/list`, `prompts/get` |

Cách đăng ký resource/prompt thường dùng các API cung cấp tính năng MCP Server tương ứng hoặc starter adapters, khác với việc chỉ gắn `@Tool` vào một phương thức Java. Các lớp như resource specifications, prompt specifications và callback providers thay đổi theo MCP Java SDK và Spring AI release; hãy dùng ví dụ chính thức của **đúng phiên bản** thay vì suy rằng mọi resource/prompt được đăng ký như Java tool.

Đối với resource có URI, cần kiểm tra quyền theo người gọi và ngữ cảnh; không để một URI có thể đoán được dẫn tới dữ liệu đơn hàng riêng tư. Prompt template lấy từ MCP Server cũng là nội dung bên ngoài; ứng dụng host cần quyết định cách sử dụng, kiểm soát các chỉ thị và tránh đưa dữ liệu nhạy cảm vào prompt mà không có quyền.

**Một bước thực hành phù hợp sau khi tool hoạt động:** bổ sung một resource chính sách đổi trả chỉ đọc, rồi thử `resources/list` và `resources/read` riêng. Không coi việc `tools/list` thành công là bằng chứng server đã hỗ trợ resources/prompts.

## 10. Bảo vệ Streamable HTTP Server trước khi công bố ra mạng

HTTP MCP Server là một bề mặt thực thi công cụ, có thể truy cập dữ liệu hoặc gọi backend. Cấu hình một endpoint `/mcp` là chưa đủ để server an toàn.

### 10.1. HTTPS, xác thực và phân quyền

Ở production:

- Dùng HTTPS ở ingress/gateway hoặc trực tiếp tại ứng dụng, xác thực chứng chỉ và bảo vệ kết nối đến server.
- Kiểm tra token/identity theo cơ chế hạ tầng và phiên bản MCP được hỗ trợ, chẳng hạn OAuth2 access token. Không đặt token trong URL hoặc log.
- Áp dụng quyền **ở từng tool và từng bản ghi**; một người dùng có quyền xem trạng thái đơn của chính mình không mặc nhiên được xem mọi đơn.
- Giới hạn phạm vi của service account khi MCP Server gọi REST API/DB nội bộ.
- Không coi việc server đã công bố `get_order_status` hoặc client đã thấy tool là bằng chứng được phép thực thi.
- Với tool có side effect, thêm xác nhận tác vụ, idempotency, giới hạn số lượt gọi và audit.

Các HTTP status `401` và `403` thường phản ánh lớp bảo mật/vận hành; một yêu cầu đã xác thực nhưng vi phạm chính sách nghiệp vụ cũng có thể được biểu diễn thành tool error theo thiết kế server. Đừng trộn lẫn hai lớp lỗi khi xây client.

### 10.2. Origin validation, CORS và CSRF

Streamable HTTP Server nên xác minh các request từ nguồn được phép theo hướng dẫn bảo mật của MCP transport, nhất là khi có endpoint chạy ở máy cục bộ nhằm tránh nguy cơ DNS rebinding hoặc các trang web lạm dụng server local.

- Xác thực `Origin` khi có và thiết lập danh sách origin hợp lệ theo môi trường.
- Thiết lập CORS theo đúng ứng dụng browser cần truy cập; CORS không thay thế xác thực và quyền.
- Với Spring Security, cấu hình CSRF tùy mô hình xác thực (cookie/browser hay bearer token trên request không dùng cookie). Không tắt toàn bộ bảo vệ CSRF chỉ để “cho MCP chạy”.
- Không tự động đặt `Access-Control-Allow-Origin: *` trên endpoint có dữ liệu/tài nguyên nhạy cảm.
- Cân nhắc `Host` header, proxy forwarding và quy tắc ingress để tránh đi vòng kiểm tra origin.

WebMVC starter có thể cung cấp một số hành vi transport, nhưng **bảo mật deployment vẫn là trách nhiệm ứng dụng/hạ tầng**. Kiểm tra từng endpoint thực tế sau khi tích hợp Spring Security và reverse proxy.

### 10.3. Giới hạn tải và dữ liệu đầu vào/đầu ra

- Giới hạn request body, số tham số và kích thước response để tránh tool gửi nội dung quá lớn vào context mô hình.
- Áp dụng validation cả ở tool callback và backend; không tin mọi đối số do mô hình tạo.
- Hạn chế số request đồng thời, kích thước thread/connection pool và hàng đợi khi server có nhiều client.
- Đặt timeout cho REST/JDBC phía sau, deadline của MCP call và cơ chế báo lỗi rõ khi backend không sẵn sàng.
- Lọc dữ liệu nhạy cảm trong log, trace và kết quả trả cho mô hình.
- Coi văn bản đến từ resource/backend là **dữ liệu không tin cậy về mặt chỉ thị** để giảm nguy cơ prompt injection ở phía host.

## 11. Chọn chế độ stateful/stateless và vận hành sau proxy

WebMVC Server có thể được đặt sau reverse proxy hoặc load balancer. Cần phân biệt:

| Cấu hình hoặc khái niệm | Điều cần lưu ý |
|---|---|
| **Legacy Streamable HTTP có session** | Server có thể cấp `Mcp-Session-Id`; client gửi lại theo transport. Nếu state nằm trong instance, proxy phải bảo đảm routing/session phù hợp. |
| **Legacy stateless transport** | Không duy trì session theo biến thể được SDK hỗ trợ. Đây vẫn có thể là **legacy protocol**, không tự thành modern. |
| **MCP modern** | Thế hệ giao thức khác với metadata/lifecycle riêng; không đổi tự động từ legacy bằng cách bỏ session. |
| **WebMVC Servlet threads** | Request blocking phía backend giữ thread; cần giới hạn tài nguyên và đo tải. |
| **HTTP streaming** | Proxy/gateway phải hỗ trợ luồng phù hợp và timeout đủ cho cách response của server; buffering có thể ảnh hưởng stream. |

Không chỉ tăng replica rồi kỳ vọng mọi phiên legacy stateful hoạt động: phiên, kết nối, notifications và event streams cần được xử lý đúng theo đặc tả, bản SDK và triển khai cụ thể. Nếu muốn stateless, chọn đúng cấu hình và xác nhận client/server cùng hiểu semantics.

Tương tự, nếu Spring MVC xử lý nghiệp vụ bằng các lời gọi HTTP/JDBC blocking, một số request chậm có thể chiếm worker threads. Chuyển transport sang Streamable HTTP không tự biến handler thành async. Để xử lý nhiều request đồng thời, cân nhắc tuning Servlet thread pool, backend pool và offload/bulkhead có giới hạn.

## 12. Quan sát, lỗi và khôi phục

Một hệ thống có thể khởi động và trả `200 OK` cho health nhưng vẫn lỗi MCP. Cần chẩn đoán theo từng lớp:

| Triệu chứng | Lớp nghi ngờ | Kiểm tra đầu tiên |
|---|---|---|
| `Connection refused` | Server chưa chạy, cổng/firewall, service discovery | Kiểm tra process, cổng, DNS/route |
| `404` trên `/mcp` | Sai endpoint/context path/proxy rewrite | Xem route được cấu hình và URL request thực |
| `405` khi dùng GET | Method không được hỗ trợ/GET stream không bật | Thử MCP Client đúng transport thay vì coi GET là health |
| `400`/`406`/`415` | Header, JSON body, Accept, protocol/session | So request với yêu cầu transport và phiên bản |
| `401`/`403` | Authentication/authorization | Kiểm tra token, audience, scope, quyền tool |
| Khởi tạo thất bại | Client/server không hiểu chung protocol revision | Log `initialize` và thông tin phiên bản được thương lượng |
| `tools/list` trả rỗng | Tool chưa được đăng ký hoặc bị lọc | Xem bean `ToolCallbackProvider`, cấu hình capabilities |
| `tools/call` báo không tìm thấy tool | Tên tool sai hoặc danh sách đã thay đổi | Đối chiếu tên thật từ `tools/list` |
| Tool lỗi tham số | Schema/validation | Kiểm tra `orderId` và dữ liệu JSON theo inputSchema |
| Timeout khi gọi tool | Backend chậm, pool cạn, proxy timeout | Đo từng chặng MCP, Java handler, REST/DB |
| Client đọc sai response | Cố parse event stream như JSON hoặc không quản lý session | Kiểm tra SDK/transport compatibility |
| Chatbot không gọi tool | Tool callback chưa gắn vào `ChatClient` hoặc model không chọn | So `tools/list` với tool definitions runtime |

**Phân biệt ba lớp lỗi:**

1. **HTTP layer:** không tới được endpoint, sai method/header, không đủ quyền kết nối.
2. **MCP/JSON-RPC layer:** request không hợp lệ, method không tồn tại, revision/session không tương thích.
3. **Tool/business layer:** `get_order_status` chạy nhưng validation, backend hoặc quyền đối với đơn hàng thất bại.

Một lời gọi JSON-RPC hợp lệ có thể mang thông tin lỗi ở `CallToolResult`; không coi HTTP 200 là đảm bảo nghiệp vụ thành công. Ngược lại, lỗi HTTP 401 xảy ra trước khi server chạy business handler, nên không thể sửa bằng cách đổi schema tool.

### Quan sát production

Ghi metrics/traces cho: số request MCP, request lỗi theo method, thời gian xử lý `tools/call`, thời gian backend, số request in-flight, thread pool saturation, response size, xác thực từ chối và retry/timeout. Dùng correlation ID xuyên `ChatClient`, MCP Client, MCP Server và backend khi kiến trúc cho phép. Không log nguyên bearer token, tham số đơn hàng nhạy cảm hoặc nội dung resource có dữ liệu riêng tư.

## 13. Kiểm thử từ nhỏ đến end-to-end

### 13.1. Test logic tool trước

Ví dụ unit test cho logic định dạng:

```java
@Test
void rejectsInvalidOrderId() {
    OrderTools tools = new OrderTools();

    assertThrows(
        IllegalArgumentException.class,
        () -> tools.getOrderStatus("DROP TABLE")
    );
}
```

Đoạn test này cần JUnit và các import phù hợp. Nó kiểm tra Java method, **không kiểm tra MCP protocol, tool schema hay HTTP transport**.

### 13.2. Test MCP Client ↔ WebMVC Server

Dùng MCP Inspector hoặc một MCP Client SDK thật chạy trên môi trường test và thực hiện:

1. Kết nối tới endpoint và hoàn tất handshake phù hợp revision.
2. Liệt kê tools; xác nhận có `get_order_status` với tham số `orderId`.
3. Gọi `get_order_status({"orderId":"DH-42"})`; xác nhận kết quả `IN_TRANSIT`.
4. Gọi mã đơn không hợp lệ; xác nhận server từ chối hoặc trả tool error rõ ràng.
5. Gọi tên tool không tồn tại; xác nhận lỗi từ protocol/tool routing.
6. Không gửi token hoặc gửi token thiếu scope ở môi trường bật auth; xác nhận từ chối.
7. Thử backend trả lỗi, trả chậm, dừng kết nối; xác nhận timeout và không bịa dữ liệu.

Nếu dùng integration test tự động, khởi chạy Spring Boot server test trên cổng động và tiêm endpoint vào MCP Client. Đừng để CI gọi nhầm server production bằng URL hard-code. Với legacy session, dùng đúng một SDK client quản lý `initialize`, `notifications/initialized`, header phiên và shutdown.

### 13.3. Test qua `ChatClient`

Sau khi MCP Client khám phá được tool, đăng ký tool callbacks với `ChatClient` và thử prompt:

> “Hãy kiểm tra trạng thái đơn DH-42 bằng công cụ được cung cấp.”

Kiểm tra log/tracing cho thấy model **thực sự** phát tool call và adapter gửi `tools/call`. Đừng đánh dấu PASS chỉ vì mô hình trả lời “đang giao hàng” từ dữ liệu nó tự suy luận hoặc nhớ từ ngữ cảnh.

Để kiểm thử lặp lại, dùng fake ChatModel có thể tạo tool call xác định. Kiểm tra thêm trường hợp server không phản hồi; chatbot nên trả thông tin “không tra cứu được hiện tại” thay vì bịa trạng thái.

### 13.4. Kiểm thử tải và luồng

WebMVC chạy trên Servlet worker pool; khi tăng đồng thời, đo p95/p99 của `tools/call`, lượng thread chờ REST/DB, timeout upstream và proxy buffering nếu dùng stream. Với tool đọc, có thể kiểm tra rate limit và số request in-flight. Với tool ghi, phải đánh giá cả idempotency và trạng thái sau cancellation.

## 14. Bài thực hành tổng hợp

**Yêu cầu:** Tạo một Spring Boot MCP Server dùng WebMVC và Streamable HTTP, công bố `get_order_status` qua dữ liệu giả. Kết nối bằng một MCP Client SDK và đưa tool vào `ChatClient` của ứng dụng trợ lý.

**Các bước cần đạt:**

1. Tạo dự án Spring Boot/Java với `spring-ai-starter-mcp-server-webmvc` và BOM phù hợp.
2. Tạo `OrdersMcpServerApplication`, `OrderStatus`, `OrderTools` và `McpToolsConfiguration`.
3. Bật cấu hình `type: SYNC`, `protocol: STREAMABLE`, endpoint `/mcp`, port `8081` theo Spring AI release đã chọn.
4. Khởi động ứng dụng; xác minh cổng, đường dẫn thực và log cấu hình không có lỗi.
5. Dùng MCP Client có thể nói đúng legacy Streamable HTTP, hoàn tất `initialize` và `tools/list`.
6. Gọi tool với `DH-42`; kiểm tra kết quả có mã đơn, trạng thái và thời điểm cập nhật.
7. Thử input sai, tên tool sai, backend không sẵn sàng và request timeout.
8. Kết nối từ một ứng dụng Spring AI có `ChatClient` và provider phù hợp; xác minh vòng model → tool → model.
9. Bật bảo mật tại môi trường test, thử token hợp lệ/không hợp lệ, origin và quyền tài nguyên.
10. Đưa server sau gateway giả lập, quan sát endpoint, headers/session và stream trước khi triển khai thật.

**Đầu ra mong đợi của bài thực hành** là ba bằng chứng độc lập: (a) tool Java trả kết quả đúng; (b) MCP Client liệt kê và gọi tool đúng qua HTTP; (c) `ChatClient` đưa được lời gọi tool qua MCP và phản hồi kết quả đúng ngữ cảnh. Đây là ba lớp khác nhau, cần kiểm tra riêng.

## 15. Các lỗi thiết kế thường gặp

**“Thêm REST controller `POST /mcp` là đã có MCP Server.”** MCP cần các thông điệp, lifecycle, discovery và schema đúng protocol. Dùng starter/SDK sẽ giúp đảm bảo hợp đồng thay vì tự chế REST endpoint chỉ trả JSON.

**“Đã có `@Tool` thì công cụ tự xuất hiện với mọi MCP Client.”** Cần đăng ký provider/adapter, bật MCP Server đúng transport và kiểm chứng `tools/list`.

**“Streamable HTTP bắt buộc phải giữ một SSE connection liên tục.”** Không phải mọi request đều phản hồi SSE. Cần áp dụng chính xác các dạng response/method mà transport và revision cho phép.

**“HTTP endpoint luôn nằm ở `/mcp`.”** Đây là giá trị ví dụ/thường gặp, có thể đổi theo property, context path hoặc gateway. Phải kiểm tra URL sau cùng.

**“MCP Server tự xử lý authentication và authorization cho mọi tool.”** Giao thức và starter không thay thế security filter, xác thực backend và kiểm tra quyền đối với dữ liệu thật.

**“Chuyển `protocol: STREAMABLE` thành `MODERN` chỉ là đổi transport.”** Modern là thế hệ protocol khác; cần kiểm tra revision, request metadata, session và khả năng Java SDK/host.

**“WebMVC có HTTP streaming nên tool tự non-blocking.”** Nếu backend dùng JDBC/REST client blocking, lời gọi vẫn chiếm thread. Giới hạn tải và kiểm tra thời gian xử lý.

**“HTTP 200 chứng minh tool thành công.”** Phải xem JSON-RPC result và trạng thái lỗi của tool, cùng việc `ChatClient` thực sự sử dụng kết quả.

## 16. Checklist trước khi triển khai

- [ ] Spring Boot, Spring AI BOM, MCP Java SDK và protocol revision đã được đối chiếu.
- [ ] Dùng đúng starter `spring-ai-starter-mcp-server-webmvc`; không nhầm client/server.
- [ ] `protocol: STREAMABLE` được server/client hỗ trợ, không bị nhầm với `SSE`, `STATELESS` hoặc `MODERN`.
- [ ] MCP endpoint, context path, port và gateway route khớp URL thực.
- [ ] `@Tool` được đăng ký qua `ToolCallbackProvider` và xuất hiện trong `tools/list`.
- [ ] Kiểm tra thành công `initialize`, `tools/call`, validation và lỗi nghiệp vụ.
- [ ] Với resources/prompts, kiểm chứng riêng `resources/read` và `prompts/get` nếu có sử dụng.
- [ ] HTTPS, xác thực, authorization, origin/CORS/CSRF và giới hạn truy cập được cấu hình phù hợp.
- [ ] Server/backend giới hạn timeout, số request đồng thời, kích thước input/output và tác dụng phụ.
- [ ] Nếu transport giữ session, proxy/replica xử lý session theo đúng thiết kế.
- [ ] `ChatClient` được cấp tool callbacks phù hợp, không công bố tool ngoài quyền user.
- [ ] Test có ca sai input, sai method, không đủ quyền, backend lỗi, timeout và transport disconnect.
- [ ] Log/traces hỗ trợ tìm lỗi theo tầng, không chứa token hay dữ liệu nhạy cảm.

## Kết luận

Spring AI WebMVC MCP Server cho phép công bố khả năng Java qua một HTTP endpoint thống nhất. Để triển khai thành công, cần kết hợp **starter/phiên bản đúng**, **Streamable HTTP cùng protocol revision tương thích**, **đăng ký ToolCallbackProvider**, **MCP Client có thể thực hiện discovery và gọi tool**, đồng thời **bảo vệ HTTP endpoint và quyền nghiệp vụ**. Khi kết nối tiếp vào `ChatClient`, hãy kiểm tra toàn bộ đường từ yêu cầu của mô hình tới tool và trở lại câu trả lời.

### Tài liệu tham khảo

- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html).
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html).
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html).
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/).
- [MCP Specification — Transports](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports).
- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools).
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/).

Khi dùng tài liệu tham khảo, chọn **đúng phiên bản Spring AI và MCP protocol của dự án**, vì tên thuộc tính server, phiên bản giao thức và khả năng transport có thể thay đổi giữa các release.
