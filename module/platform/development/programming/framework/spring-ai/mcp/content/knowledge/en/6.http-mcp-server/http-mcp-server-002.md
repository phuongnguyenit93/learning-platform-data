# Cấu hình Streamable HTTP Server với WebFlux

Trong chương **Triển khai MCP Server qua HTTP** của module **SPRING_AI_MCP**, chúng ta xây dựng một **MCP Server sử dụng Spring WebFlux và Streamable HTTP**. Server sẽ công bố một công cụ tra cứu đơn hàng, nhận các yêu cầu MCP qua endpoint HTTP, trao đổi thông điệp JSON-RPC với MCP Client và chuẩn bị các biện pháp bảo mật, theo dõi, kiểm thử trước khi vận hành.

Spring AI triển khai **Model Context Protocol (MCP)** để ứng dụng AI truy cập **tools**, **resources** và **prompts** qua một hợp đồng thống nhất. Việc cấu hình server là một nửa của tích hợp: MCP Client sẽ kết nối tới server, còn `ChatClient` ở ứng dụng chủ quản có thể sử dụng tool callback để chuyển lời gọi do mô hình đề xuất tới MCP Server. **Streamable HTTP** quyết định đường truyền MCP; nó không thay thế API của nhà cung cấp mô hình AI và không tự cấp quyền truy cập tài nguyên nghiệp vụ.

> **Phạm vi phiên bản:** Ví dụ dùng cách đặt dependency và property quen thuộc của **Spring AI 1.x** kết hợp MCP Java SDK tương ứng. Tên artifact, giá trị thuộc tính `protocol`, endpoint mặc định và API cấu hình có thể khác giữa các bản phát hành. Khi dùng mã trong dự án, phải kiểm tra đúng BOM, release notes và starter đang cài. Các URL, mã đơn hàng và thông tin xác thực trong bài đều là dữ liệu minh họa.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Giải thích luồng thông điệp **Streamable HTTP** và lý do chọn **WebFlux** cho MCP Server qua mạng.
2. Chọn dependency phù hợp, tạo Spring Boot WebFlux application, cấu hình tên server, phiên bản, transport và endpoint.
3. Đăng ký `@Tool` thông qua `ToolCallbackProvider` để server công bố `tools/list` và xử lý `tools/call`.
4. Phân biệt **tool callback đồng bộ**, **WebFlux reactive HTTP** và các tác vụ bất đồng bộ trong backend.
5. Kiểm tra `initialize`, `notifications/initialized`, `tools/list` và `tools/call` theo giao thức MCP.
6. Kết nối Spring AI MCP Client tới HTTP endpoint, sau đó đưa tool callbacks đã được phép vào `ChatClient`.
7. Xác định cách xử lý session, streaming, TLS, xác thực, phân quyền, timeout và lỗi giao tiếp.
8. Thiết kế kiểm thử để bảo đảm server hoạt động khi kết nối bị ngắt, tham số sai hoặc tool thất bại.

## 2. Kiến trúc MCP Server WebFlux

Streamable HTTP dùng **HTTP làm transport cho thông điệp MCP**. MCP Client gửi JSON-RPC tới một MCP endpoint; server có thể phản hồi một JSON response hoặc **luồng Server-Sent Events (SSE)** khi phù hợp với phiên bản giao thức và cách triển khai. Khả năng nhận request, trả response và quản lý luồng thuộc transport; việc tool làm gì thuộc logic nghiệp vụ.

```mermaid
flowchart LR
    U[Người dùng] --> H[Ứng dụng host / ChatClient]
    H --> M[ChatModel]
    H --> C[Spring AI MCP Client]
    C -->|HTTPS: Streamable HTTP| W[Spring WebFlux MCP Server]
    W --> P[MCP Protocol Handler]
    P --> T[ToolCallbackProvider]
    T --> B[OrderTools]
    B --> D[(Dữ liệu đơn hàng)]
```

Ba tầng cần phân biệt:

- **Spring WebFlux:** web server và chuỗi xử lý HTTP/reactive. Nó cung cấp khả năng tiếp nhận request, phản hồi và streaming, thường trên nền Reactor Netty.
- **Spring AI MCP Server starter + MCP Java SDK:** ánh xạ endpoint vào vòng đời MCP, khởi tạo phiên, phân tích JSON-RPC, công bố capability và chuyển lời gọi tới tool/resource/prompt handler.
- **Dịch vụ nghiệp vụ:** kiểm tra tham số, quyền, truy cập dữ liệu và trả kết quả cho công cụ.

Khi MCP Client kết nối, nó thường thực hiện `initialize`, hoàn tất khởi tạo rồi khám phá capability như `tools/list`. Sau đó host mới quyết định công cụ nào được cung cấp cho mô hình. WebFlux không tự động khiến mọi resource và prompt được đưa vào cửa sổ ngữ cảnh của `ChatClient`.

### 2.1. Streamable HTTP khác HTTP+SSE kiểu cũ

| Tiêu chí | Streamable HTTP | HTTP+SSE cũ |
|---|---|---|
| Giao tiếp MCP chính | Client gửi thông điệp JSON-RPC bằng HTTP, thường `POST` tới một MCP endpoint | Có đường kết nối SSE và đường gửi message riêng theo transport cũ |
| Phản hồi | Có thể là `application/json` hoặc `text/event-stream` tùy trường hợp | Dựa vào cơ chế SSE/HTTP của transport cũ |
| Session và streaming | Phụ thuộc phiên bản MCP và kiểu server | Phụ thuộc implementation cũ |
| Triển khai mới | Thường là lựa chọn nên đánh giá trước | Dùng khi cần tương thích server/client cũ |

Không coi Streamable HTTP là “một REST endpoint cho từng tool”. `tools/call` là **phương thức MCP** bên trong JSON-RPC gửi tới MCP endpoint chung. Cũng không đồng nhất Streamable HTTP với HTTP+SSE chỉ vì cả hai có thể sử dụng SSE.

## 3. Chuẩn bị môi trường và dependency

Để xây dựng server minh họa, cần:

- Java và phiên bản Spring Boot phù hợp với phiên bản Spring AI đã chọn.
- Một dự án Spring Boot có dependency **MCP Server WebFlux starter**, không dùng nhầm MCP Client starter cho vai trò server.
- Khả năng truy cập HTTP endpoint từ một MCP Client tương thích.
- Một lớp nghiệp vụ cung cấp tool; ví dụ dùng dữ liệu cố định để không phải kết nối database thật.
- Cấu hình bảo mật phù hợp khi có người dùng từ xa.

### 3.1. Maven

Phần quan trọng của `pom.xml`:

```xml
<properties>
    <!-- Thay bằng bản Spring AI đã kiểm thử cùng Spring Boot. -->
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
</properties>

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
        <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
    </dependency>
</dependencies>
```

Đoạn này chỉ trích **phần dependency liên quan**, chưa phải toàn bộ POM khởi tạo dự án. Trong dòng Spring AI sử dụng artifact trên, starter chịu trách nhiệm tích hợp MCP Server với WebFlux; các dependency WebFlux cần thiết thường được starter quản lý. Nếu dự án chọn một bản phát hành khác, hãy đối chiếu artifact và các dependency được hỗ trợ trong bản đó.

**Không cần thêm một model provider chỉ để chạy MCP Server.** Công cụ `lookup_order` có thể nhận request và truy vấn database mà không hề gọi LLM. Model provider thuộc ứng dụng **host**, nơi `ChatClient` quyết định gọi công cụ.

### 3.2. Cấu trúc mã nguồn minh họa

```text
orders-mcp-server/
├── pom.xml
└── src/
    └── main/
        ├── java/example/mcp/
        │   ├── OrdersMcpServerApplication.java
        │   ├── OrderTools.java
        │   └── McpToolsConfiguration.java
        └── resources/
            └── application.yml
```

Đây là cấu trúc của **ứng dụng server độc lập**. Một ứng dụng khác có thể dùng MCP Client starter để kết nối đến server này.

## 4. Cấu hình Streamable HTTP endpoint

### 4.1. application.yml

Cấu hình minh họa cho một dòng Spring AI có hỗ trợ các thuộc tính `server.protocol` và `server.streamable-http.mcp-endpoint`:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: ${MCP_SERVER_PORT:8080}
```

Giải thích ý nghĩa các mục:

| Thuộc tính | Ý nghĩa |
|---|---|
| `spring.ai.mcp.server.name` | Tên server gửi cho client trong metadata khởi tạo |
| `spring.ai.mcp.server.version` | Phiên bản ứng dụng server, **không phải** phiên bản giao thức MCP |
| `spring.ai.mcp.server.type` | Kiểu đăng ký/thực thi server đồng bộ hoặc bất đồng bộ theo starter/SDK |
| `spring.ai.mcp.server.protocol` | Chọn biến thể protocol/transport nếu bản starter hỗ trợ `STREAMABLE` |
| `spring.ai.mcp.server.streamable-http.mcp-endpoint` | Đường dẫn MCP endpoint, ví dụ `/mcp` |
| `server.port` | Cổng HTTP của ứng dụng Spring Boot |

**Quan trọng:** khóa cấu hình chính xác có thể thay đổi theo phiên bản. Trước khi kết luận endpoint là `/mcp`, cần xác nhận Spring Boot đã thực sự ánh xạ handler bằng cấu hình của bản starter đang dùng. Nếu bản starter hỗ trợ chế độ **stateless** riêng, đó là một lựa chọn về quản lý trạng thái; không tự giả định `STATELESS` và `STREAMABLE` là một giá trị dùng thay thế nhau ở mọi phiên bản.

Không đặt `stdio: true` trong ứng dụng được triển khai như HTTP server chỉ vì muốn có MCP. `stdio` là một transport khác, có ràng buộc đặc biệt đối với stdout và cách khởi chạy.

### 4.2. Tách cấu hình theo môi trường

Trong phát triển cục bộ, dùng port `8080` và địa chỉ loopback. Với môi trường mạng, dùng ingress hoặc API gateway, HTTPS và secret injection; tránh hardcode thông tin xác thực vào `application.yml`.

Ví dụ một số biến:

```text
MCP_SERVER_PORT=8080
MCP_PUBLIC_BASE_URL=https://mcp.example.internal
MCP_AUTH_ISSUER=https://identity.example.internal/realms/commerce
```

`MCP_PUBLIC_BASE_URL` và `MCP_AUTH_ISSUER` trong bảng là **biến do ứng dụng/hạ tầng tự đặt**, không mặc nhiên là property được Spring AI MCP starter nhận trực tiếp. Nếu sử dụng chúng, cần ánh xạ vào cấu hình gateway/Spring Security thực tế.

Đừng coi `server.port` là đủ để công khai dịch vụ an toàn. Cấu hình địa chỉ bind, firewall, load balancer và TLS cần phù hợp với mạng triển khai.

## 5. Tạo ứng dụng Spring Boot

Tạo lớp khởi động:

```java
package example.mcp;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersMcpServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrdersMcpServerApplication.class, args);
    }
}
```

Lớp này khởi động Spring context. Starter WebFlux và MCP Server phải hiện diện với cấu hình phù hợp để MCP endpoint được đăng ký. Chỉ có `@SpringBootApplication` chưa tạo ra capability nào; cần đăng ký tool/resource/prompt.

### 5.1. Viết tool tra cứu đơn hàng

Tạo `OrderTools.java`:

```java
package example.mcp;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    @Tool(
        name = "lookup_order",
        description = "Tra cứu trạng thái đơn hàng theo mã; không thay đổi dữ liệu"
    )
    public String lookupOrder(
        @ToolParam(
            description = "Mã đơn hàng có dạng DH-1001"
        ) String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-\\d{4}")) {
            throw new IllegalArgumentException("Mã đơn hàng không hợp lệ");
        }

        if (!"DH-1001".equals(orderId)) {
            return "{\"orderId\":\"" + orderId
                    + "\",\"status\":\"NOT_FOUND\"}";
        }

        return """
            {
              "orderId": "DH-1001",
              "status": "DELIVERED",
              "deliveredAt": "2026-11-10"
            }
            """;
    }
}
```

Phương thức được đánh dấu `@Tool` có tên và mô tả rõ, giúp client/model hiểu cách sử dụng. `@ToolParam` cung cấp metadata cho tham số. **Phần kiểm tra `orderId` phải nằm trong server**, không chỉ dựa vào mô tả tool hoặc JSON Schema ở phía model.

Đoạn code trả chuỗi JSON cho dễ theo dõi. Trong dự án thực, có thể trả DTO/record và dữ liệu có cấu trúc nếu bản Spring AI/MCP SDK đang dùng hỗ trợ; đồng thời kiểm soát việc tuần tự hóa và dữ liệu nhạy cảm. Với dữ liệu thật, phải kiểm tra **quyền của người dùng trên từng đơn hàng**, bởi biết được mã đơn không có nghĩa được đọc đơn đó.

### 5.2. Đăng ký ToolCallbackProvider

Tạo `McpToolsConfiguration.java`:

```java
package example.mcp;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbackProvider(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(orderTools)
            .build();
    }
}
```

Bean `ToolCallbackProvider` giúp starter có thể khám phá tool từ các phương thức `@Tool` và công bố chúng qua MCP Server. Đây là bước khác với việc khai báo `@Component`: bản thân một bean Java chưa chắc được đưa vào danh mục MCP nếu thiếu cơ chế đăng ký callback đúng phiên bản.

**Điều kiện thử thành công:** khi client gọi `tools/list`, danh mục có tool `lookup_order` với `inputSchema` phù hợp, và khi gọi `tools/call` với `orderId=DH-1001`, handler trả trạng thái `DELIVERED`.

### 5.3. Nếu server cần resources hoặc prompts

Một MCP Server có thể công bố thêm:

- Resource `policy://returns/v1` để client đọc chính sách bằng `resources/read`.
- Prompt `reply_about_return` để client lấy mẫu phản hồi qua `prompts/get`.

Các capability này cần được đăng ký riêng qua API cung cấp resource/prompt của MCP Java SDK hoặc cơ chế Spring AI tương ứng trong phiên bản dùng. **`@Tool` và `ToolCallbackProvider` chỉ giải quyết tools**; không tự tạo resource hay prompt.

Trong bước thực hành của bài này, ta chỉ cần một tool để xác minh transport HTTP. Sau đó có thể mở rộng sang resources và prompts mà không thay đổi nguyên tắc Streamable HTTP.

## 6. Hiểu WebFlux reactive và mô hình thực thi

**WebFlux** có thể tiếp nhận HTTP request và cung cấp luồng phản hồi theo mô hình reactive. Tuy nhiên, **MCP Server dùng WebFlux không có nghĩa mọi tool đều non-blocking**.

Cần phân biệt:

1. **Transport reactive:** HTTP server có thể xử lý nhiều kết nối và streaming mà không cần một thread bị khóa cho từng kết nối đang chờ I/O.
2. **Tool callback đồng bộ:** ví dụ `lookupOrder(String)` trả `String`; logic này chạy theo cơ chế callback sync mà starter/SDK hỗ trợ.
3. **Tool xử lý I/O blocking:** ví dụ gọi JDBC đồng bộ hoặc HTTP client đồng bộ bên trong callback. Nếu chạy trên event loop, thao tác chặn có thể làm giảm throughput nghiêm trọng.
4. **Tool bất đồng bộ:** một số SDK/starter cho phép đăng ký handler reactive/async; cách đăng ký cụ thể phụ thuộc phiên bản.

Nếu tool thật cần gọi một API chậm, hãy chọn cơ chế phù hợp với kiểu callback và runtime. Với các thao tác blocking, cân nhắc tách khỏi event-loop bằng executor/scheduler được giới hạn tài nguyên hoặc dùng driver/client reactive nếu phù hợp. **Không tự ý trộn `SYNC`, `ASYNC` và `Mono` chỉ vì dùng WebFlux.**

### 6.1. Tài nguyên dùng chung và backpressure

MCP Server có thể phải phục vụ nhiều MCP Client cùng lúc. Một handler truy vấn database cần:

- Timeout và giới hạn số kết nối.
- Giới hạn concurrency theo tool/user/tenant.
- Kích thước request/response tối đa hợp lý.
- Khả năng hủy/giảm tải khi client ngắt kết nối.
- Chính sách retry riêng cho thao tác chỉ đọc và thao tác có tác dụng phụ.

Reactive transport hỗ trợ xử lý luồng hiệu quả nhưng **không tự giới hạn CPU, số truy vấn database hoặc số lần gọi API bên ngoài**. Việc scale an toàn đòi hỏi đo tải và giới hạn nghiệp vụ.

## 7. Kiểm tra giao thức Streamable HTTP

### 7.1. Khởi tạo kết nối

MCP sử dụng **JSON-RPC 2.0**. Trước khi gọi tool, client cần thương lượng phiên bản và capability qua `initialize`, rồi gửi `notifications/initialized` khi phù hợp.

Minh họa một request HTTP thấp tầng bằng cURL; ví dụ giả định server đang lắng nghe tại `http://localhost:8080/mcp` và hỗ trợ phiên bản `2025-06-18`:

```bash
curl -i -N \
  -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
      "protocolVersion": "2025-06-18",
      "capabilities": {},
      "clientInfo": {
        "name": "manual-smoke-test",
        "version": "1.0.0"
      }
    }
  }'
```

Response thành công chứa `protocolVersion`, `capabilities` và `serverInfo`. Tùy chế độ transport và phiên bản, server có thể gửi kết quả bằng **JSON** hoặc **SSE**; không ép mọi response thành JSON thuần nếu header là `text/event-stream`.

Với server dùng session, response khởi tạo có thể cung cấp header như `Mcp-Session-Id`. Client phải giữ và gửi lại ID theo yêu cầu của server. Với chế độ stateless, có thể không có header này. **Không bịa ID phiên** và không dùng ID của một phiên khác.

### 7.2. Hoàn tất khởi tạo và gửi phiên bản

Client tiếp theo gửi thông báo `notifications/initialized`, không có `id`:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Trong Streamable HTTP, request tiếp theo có thể cần các header:

```text
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-06-18
Mcp-Session-Id: <giá trị thực từ response initialize, nếu có>
```

Tên và yêu cầu header phụ thuộc phiên bản giao thức đã thương lượng. Trong các triển khai Streamable HTTP hiện đại, client phải dùng header phiên bản thích hợp sau initialize và session ID khi server yêu cầu. **Không dùng đồng thời nhiều phiên bản tùy ý**; hai phía cần thống nhất một phiên bản MCP hỗ trợ.

Một notification hợp lệ có thể được server xác nhận bằng mã HTTP không chứa JSON-RPC result, ví dụ `202 Accepted`. Điều đó khác với một JSON-RPC request có `id` và phải nhận kết quả hoặc lỗi.

### 7.3. Liệt kê công cụ

Sau handshake, MCP Client có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order",
        "description": "Tra cứu trạng thái đơn hàng theo mã; không thay đổi dữ liệu",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Đây là ví dụ **rút gọn**: schema thực tế do `ToolCallbackProvider`/SDK tạo có thể có thêm metadata. Nếu server trả `nextCursor`, client phải tiếp tục `tools/list` với `params.cursor` cho đến khi hết trang. Không được dừng chỉ vì response đầu tiên đã chứa `lookup_order`.

### 7.4. Gọi tool

Client gửi tiếp:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    }
  }
}
```

Một kết quả thành công có thể chứa:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-1001\",\"status\":\"DELIVERED\",\"deliveredAt\":\"2026-11-10\"}"
      }
    ],
    "isError": false
  }
}
```

Đây là hình dạng phản hồi minh họa. Một số SDK/phiên bản MCP hỗ trợ `structuredContent` hoặc kiểu nội dung khác; client phải parse theo **schema thực nhận được**, không mặc định mọi tool đều trả chuỗi JSON.

### 7.5. Cách thực hiện smoke test đáng tin cậy

Dùng **MCP Inspector hoặc MCP Java SDK Client** tương thích sẽ đơn giản hơn việc ghép thủ công hàng loạt request cURL, vì client xử lý handshake, phiên bản, session và streaming. Nếu kiểm tra bằng cURL, phải tự chuyển tiếp các header phiên/session hợp lệ và phân biệt response JSON với SSE.

Trình tự kiểm tra hợp lý:

1. Khởi động server, xác nhận process chạy và route HTTP đã sẵn sàng.
2. Gửi `initialize`; kiểm tra metadata server và capability.
3. Gửi `notifications/initialized` theo quy trình tương thích.
4. Gửi `tools/list`, xác nhận `lookup_order` xuất hiện và schema có `orderId`.
5. Gửi `tools/call` với mã đúng, sai định dạng và mã không tồn tại.
6. Tắt server hoặc gây timeout có kiểm soát, xác nhận client báo lỗi rõ ràng.

Chỉ nhìn thấy HTTP `200 OK` chưa đủ chứng minh toàn bộ MCP flow hoạt động; cần kiểm tra cả **JSON-RPC result**, nội dung tool và hành vi lỗi.

## 8. Kết nối từ Spring AI MCP Client

Ở ứng dụng **host** (một ứng dụng Spring Boot khác), dùng MCP Client starter tương thích với Spring AI/MCP Server. Ví dụ cấu hình một client đồng bộ kết nối Streamable HTTP:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders-http:
              url: ${ORDERS_MCP_URL:http://localhost:8080/mcp}
```

Trong môi trường production, cấp `ORDERS_MCP_URL` từ cấu hình ngoài mã nguồn, ưu tiên `https://` và cơ chế xác thực phù hợp. Với server được bảo vệ bởi token/OAuth, client phải đính kèm credential thông qua cơ chế transport/security mà **phiên bản SDK đang dùng** hỗ trợ. Không coi API key của model provider là access token của MCP Server.

### 8.1. Đưa tool vào ChatClient

Nếu tích hợp MCP Client cung cấp `ToolCallbackProvider` chứa các tool đã khám phá, host có thể đăng ký chúng:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
    ) {
        return builder
            .defaultSystem(
                "Chỉ dùng dữ liệu công cụ đã xác minh; "
                + "nếu tool lỗi, hãy nêu rõ không đủ dữ kiện."
            )
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

Ví dụ giả định ứng dụng đã có bean `ChatClient.Builder` từ model provider và **đúng một provider phù hợp**, hoặc đã chọn provider bằng qualifier. Đoạn này chỉ minh họa vị trí tích hợp; bean có thể được tạo khác tùy cấu hình Spring AI.

Một lượt sử dụng có thể diễn ra như sau:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Host as Host Spring AI
    participant Model as ChatModel
    participant Client as MCP Client
    participant Server as WebFlux MCP Server

    User->>Host: Hỏi trạng thái DH-1001
    Host->>Model: Prompt + tool definitions được phép
    Model-->>Host: Gọi lookup_order(DH-1001)
    Host->>Client: Tool callback
    Client->>Server: HTTP tools/call
    Server-->>Client: JSON-RPC result / SSE response
    Client-->>Host: Kết quả tool
    Host->>Model: Tool result
    Model-->>Host: Câu trả lời
    Host-->>User: Trạng thái đơn hàng đã xác minh
```

**Nhớ rằng:** `ChatClient` chỉ định cách ứng dụng dùng tool callback. **Resources** (`resources/read`) và **prompts** (`prompts/get`) cần quy trình chọn/lấy nội dung riêng ở host; không tự có mặt chỉ vì đã bật transport HTTP.

## 9. Bảo mật MCP Server HTTP

Một MCP Server qua HTTP có thể được nhiều ứng dụng truy cập; bảo mật phải được thiết kế ngay từ khi triển khai, không chỉ lúc công khai Internet.

### 9.1. Những ranh giới bắt buộc

| Điểm kiểm soát | Cần làm gì? |
|---|---|
| Endpoint mạng | Dùng HTTPS tại gateway/server ở môi trường nhạy cảm; giới hạn truy cập mạng, hostname và nguồn gọi |
| Xác thực | Xác nhận danh tính MCP Client theo cơ chế tương thích, ví dụ OAuth/JWT hoặc danh tính service khi hệ thống hỗ trợ |
| Phân quyền | Kiểm tra user/tenant và quyền nghiệp vụ tại **mỗi** `tools/call` hoặc `resources/read` |
| Origin | Kiểm tra header `Origin` khi áp dụng để chống tấn công liên quan DNS rebinding; CORS không thay cho xác thực |
| Session | Ràng buộc session với ngữ cảnh phù hợp, không nhầm session ID với quyền truy cập |
| Dữ liệu đầu vào | Giới hạn kích thước JSON, xác minh schema, kiểm soát URI/tham số tool |
| Dữ liệu đầu ra | Ẩn dữ liệu nhạy cảm và không trả token/secret cho mô hình |
| Giới hạn tải | Rate limit, concurrency, timeout và giới hạn tài nguyên trên mỗi user/tenant |

**Spring AI MCP starter không tự thay thế Spring Security và quy tắc phân quyền nghiệp vụ.** Nếu dùng Spring Security WebFlux, cần cấu hình bộ lọc reactive phù hợp, ví dụ `SecurityWebFilterChain` và xác thực resource server theo kiến trúc. Việc cấu hình quyền truy cập cần bao phủ đúng MCP endpoint, bao gồm các HTTP method được transport hỗ trợ.

### 9.2. Lưu ý về xác thực và Reactor context

MCP Server có thể xử lý nhiều client đồng thời. Một bean `@Tool` singleton không tự biết **người dùng cuối nào** đã gọi tool; request có thể đi qua gateway hoặc MCP Client đại diện cho một host. Nếu tool cần đọc dữ liệu theo user/tenant:

1. Xác thực request ở lớp HTTP/transport.
2. Có cơ chế ánh xạ danh tính và phạm vi quyền tới lúc thực thi tool.
3. Kiểm tra quyền trên đối tượng nghiệp vụ ở backend.
4. Không tin `orderId`, `tenantId` hoặc tên user do mô hình điền như bằng chứng được phép truy cập.
5. Kiểm thử context propagation khi dùng code reactive/asynchronous; tránh dựa vào biến toàn cục hoặc `ThreadLocal` mà không có cơ chế truyền context đúng.

Ví dụ `lookup_order` trong bài chỉ sử dụng dữ liệu giả để minh họa. Trong production, không thể thay thế kiểm tra quyền đơn hàng bằng kiểm tra đúng định dạng `DH-1001`.

### 9.3. Cảnh giác với logging, prompt injection và tool có tác dụng phụ

Mô tả tool, nội dung resource và kết quả MCP vẫn có thể chứa **dữ liệu không đáng tin cậy**. Host không được nâng nội dung này thành system instruction. Ở server, phải kiểm soát quyền và validation ngay cả khi model được giới thiệu là “chỉ gọi tool hợp lệ”.

Với tool thay đổi dữ liệu như `cancel_order`, `issue_refund` hoặc `create_payment`, cần cơ chế xác nhận, phân quyền và **idempotency**. Khi mạng timeout, client có thể không biết server đã hoàn tất thao tác hay chưa; retry vô điều kiện có thể thực thi lặp.

Không ghi nguyên văn `Authorization`, access token, session ID, thông tin cá nhân hoặc toàn bộ tool response nhạy cảm vào log production. Chỉ lưu thông tin quan sát đủ để chẩn đoán lỗi và tra cứu theo quyền.

## 10. Session, SSE và hạ tầng reverse proxy

Streamable HTTP không có nghĩa mọi lần gọi luôn giữ một TCP connection riêng từ đầu đến cuối. Cần hiểu **session giao thức** và **kết nối truyền thông** là hai khái niệm khác nhau.

### 10.1. Session stateful và stateless

- Với server quản lý phiên, giai đoạn `initialize` có thể tạo session ID; client gửi lại trong các request tiếp theo, và server có thể yêu cầu kết thúc phiên qua giao thức.
- Với server stateless được triển khai và hỗ trợ đúng cách, có thể không có session ID cần lưu ở client.
- Khi load balancer phân phối request tới nhiều replica, server stateful cần cơ chế chia sẻ/truy cập trạng thái hoặc điều phối phù hợp.
- Nếu phiên hết hạn hoặc server restart, client cần thực hiện khởi tạo lại theo hướng dẫn giao thức và làm mới thông tin capability/tool nếu cần.

**Không tự thêm header session** khi server không cấp; không tái sử dụng session ID giữa người dùng/tenant hoặc qua phiên mới.

### 10.2. SSE streaming và proxy

Nếu server phản hồi bằng `text/event-stream`, proxy phải cho phép streaming và tránh buffer response cho tới khi request kết thúc. Cần kiểm tra:

- Idle/read timeout của gateway và load balancer.
- Kết nối bị cắt khi handler chạy lâu.
- Khả năng phục hồi/hủy request khi client ngắt kết nối.
- Mã trạng thái và content type thực tế.
- HTTP connection pool, keep-alive và giới hạn số kết nối.
- Cơ chế resumption nếu cả server, client và phiên bản giao thức thực sự hỗ trợ.

Không mặc định rằng mọi request MCP đều tạo stream dài, hoặc mọi client đều có hỗ trợ resumption. Việc lựa chọn streaming, xử lý notification và quản lý session phụ thuộc protocol version và SDK thực tế.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `404 Not Found` tại `/mcp` | Sai endpoint, khác property/version, gateway rewrite path | Xem route MCP đã được đăng ký, URL thực tế, ingress |
| `405 Method Not Allowed` | Gửi sai HTTP method đối với endpoint/transport | Kiểm tra HTTP method được phiên bản MCP hỗ trợ |
| `400 Bad Request` | JSON-RPC/header/phiên bản/request thiếu hoặc sai | Kiểm tra `Content-Type`, `Accept`, JSON schema, headers |
| `401 Unauthorized` | Credential thiếu, hết hạn hoặc không hợp lệ | Kiểm tra lớp xác thực và token injection |
| `403 Forbidden` | Không đủ quyền hoặc bị chính sách Origin/security từ chối | Kiểm tra user/tenant, Origin và log bảo mật đã ẩn secret |
| `406 Not Acceptable` hoặc lỗi media type | `Accept` không phù hợp, proxy sửa header | Đảm bảo client chấp nhận kiểu response mà transport dùng |
| `tools/list` rỗng | Chưa có `ToolCallbackProvider`, tool không được đăng ký, sai quyền | Kiểm tra bean, starter và capability |
| Tool schema khác dự kiến | Metadata annotation, SDK/version hoặc converter khác | Kiểm tra `inputSchema` thực được công bố |
| Tool trả lỗi dữ liệu | `orderId` sai hoặc backend thất bại | Phân biệt lỗi JSON-RPC và `isError` của kết quả tool |
| SSE dừng bất ngờ | Proxy buffer/timeout, mạng bị ngắt, server lỗi | Đo stream, timeout, kết nối và log phân tán |
| Request chậm khi tải cao | Handler blocking chạy sai context, pool cạn | Profile event loop, database pool, concurrency |
| Lỗi sau khi scale replicas | Session state không được xử lý nhất quán | Kiểm tra session ID, load balancer và state store |
| `ChatClient` không gọi tool | Model không hỗ trợ tool calling hoặc host chưa gắn callback | Kiểm tra model provider, đăng ký callback, prompt |

Đừng diễn giải lỗi từ tầng HTTP như thể luôn là lỗi của `@Tool`; trước tiên xác định liệu request đã tới MCP handler, đã đi qua handshake và đã chuyển vào logic nghiệp vụ hay chưa.

## 12. Quan sát, hiệu năng và vận hành

Nên thu thập chỉ số tại **ba tầng**:

1. **HTTP transport:** số request, mã HTTP, thời gian xử lý, thời gian tồn tại stream, timeout và lỗi ngắt kết nối.
2. **MCP protocol:** thời gian `initialize`, số công cụ được liệt kê, số lượt `tools/call`, tỷ lệ lỗi JSON-RPC/session và thay đổi capability.
3. **Tool nghiệp vụ:** latency mỗi tool, timeout gọi backend, lỗi validation, lỗi quyền, giới hạn concurrency và tỷ lệ kết quả thất bại.

Sử dụng correlation ID/trace ID khi các tầng hỗ trợ để nối một request từ host tới server và backend. Tuy nhiên, **không ghi dữ liệu bí mật hoặc toàn bộ nội dung công cụ** chỉ để thuận tiện quan sát.

### 12.1. Cold start và warm request

Trong phép đo thực tế, hãy tách:

- Thời gian server khởi động và sẵn sàng nhận HTTP.
- Thời gian MCP Client khởi tạo phiên và gọi `tools/list`.
- Thời gian `tools/call` ở trạng thái kết nối đã được sử dụng.
- Thời gian tool thật gọi database hoặc API.
- Thời gian model xử lý trước và sau tool call (thuộc host, không thuộc WebFlux server).

Đo p50, p95 và p99 để thấy request chậm do mạng, pool, backend hoặc streaming. WebFlux có thể giúp xử lý nhiều kết nối nhưng không tự giảm thời gian truy vấn nghiệp vụ. Với tool blocking, cần đánh giá thread pool và tài nguyên thay vì chỉ tăng số request đồng thời.

### 12.2. Readiness và liveness

Với deployment production, cần phân biệt:

- **Liveness:** tiến trình/server còn chạy.
- **Readiness:** ứng dụng đủ sẵn sàng nhận request và các phụ thuộc thiết yếu theo chính sách.
- **MCP protocol health:** client có thể hoàn tất `initialize`, khám phá capability và gọi một tool thử nghiệm an toàn khi cần.

Một HTTP health check trả `200` chưa bảo đảm tool nghiệp vụ hoạt động. Có thể tích hợp Spring Boot Actuator theo chính sách vận hành, nhưng **không công khai toàn bộ Actuator endpoints cho mọi người dùng**.

## 13. Kiểm thử MCP Server WebFlux

Một bộ kiểm thử tối thiểu nên dùng MCP Client tương thích để tương tác thật với endpoint HTTP, ngoài unit test logic `OrderTools`.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| W01 | Khởi động với WebFlux starter và cấu hình Streamable HTTP | Endpoint MCP thực được đăng ký |
| W02 | `initialize` với phiên bản hỗ trợ | Trả đúng `serverInfo` và capability |
| W03 | `notifications/initialized` sau handshake | Server chấp nhận, không yêu cầu result như request có ID |
| W04 | `tools/list` | Có `lookup_order` và schema `orderId` |
| W05 | `tools/call` với `DH-1001` | Trả trạng thái `DELIVERED` |
| W06 | `tools/call` thiếu `orderId` | Trả lỗi/failed result theo contract, không làm sập server |
| W07 | `tools/call` với mã không có | Trả `NOT_FOUND` như thiết kế |
| W08 | Request không có credential khi endpoint bảo vệ | Bị từ chối, không lộ thông tin nhạy cảm |
| W09 | Tenant không có quyền truy cập đơn hàng | Backend từ chối dù tool xuất hiện trong catalog |
| W10 | Server stateful mất hoặc hết hạn session | Client xử lý lỗi và khởi tạo lại có kiểm soát |
| W11 | Proxy ngắt SSE stream giữa chừng | Client nhận lỗi/gián đoạn, không báo tool thành công giả |
| W12 | 50–100 client giả lập cùng truy cập | Có giới hạn tải và số liệu p95, không làm nghẽn event loop |
| W13 | Server trả danh mục tool nhiều trang | Client duyệt đúng `nextCursor` cho đến hết |
| W14 | Tool có tác dụng phụ timeout sau khi đã xử lý | Không retry gây trùng thao tác |

**Kiểm thử bằng WebTestClient** có ích để xác minh các HTTP route/status/header của WebFlux, nhưng một bài kiểm thử MCP đầu cuối nên có **MCP Java SDK Client hoặc MCP Inspector** để xác nhận luồng giao thức, session và khả năng gọi tool thật.

### 13.1. Các bước thực hành tự kiểm

1. Tạo dự án server với `spring-ai-starter-mcp-server-webflux` và cấu hình `protocol: STREAMABLE` theo phiên bản đang sử dụng.
2. Viết `OrderTools` và bean `ToolCallbackProvider`.
3. Khởi động ứng dụng, kiểm tra server đã lắng nghe trên cổng và đường dẫn mong muốn.
4. Kết nối một MCP Client tương thích, hoàn tất khởi tạo và đọc `tools/list`.
5. Gọi `lookup_order` với `DH-1001`, sau đó thử mã sai định dạng và mã không tồn tại.
6. Đặt server sau reverse proxy trong môi trường thử; kiểm tra `Content-Type`, `Accept`, SSE, timeout và session nếu sử dụng.
7. Thêm bảo vệ endpoint phù hợp, kiểm tra credential và phân quyền trước khi mở cho host khác truy cập.
8. Cấu hình một ứng dụng Spring AI MCP Client và kiểm tra `ChatClient` gọi đúng tool đã được cấp phép.
9. Mô phỏng lỗi mạng, tool timeout hoặc server restart, đảm bảo host trả thông tin trung thực và có giới hạn retry.

## 14. Bài tập tình huống

**Tình huống:** Một công ty có ba trợ lý AI chạy ở các dịch vụ Spring Boot khác nhau. Cả ba cần dùng công cụ `lookup_order` qua MCP Server riêng. MCP Server dùng WebFlux, triển khai nhiều replica, và API gateway terminate TLS. Sau khi tăng lên bốn replica, một số MCP Client báo session không còn hợp lệ; đồng thời truy vấn đơn hàng của một tenant khác đôi khi trả về dữ liệu.

**Yêu cầu phân tích:**

- Vì sao **lỗi session** có thể xuất hiện khi request tới các replica khác nhau? Đề xuất cách vận hành stateful hoặc stateless phù hợp với SDK/server.
- Cần đặt **xác thực và phân quyền** ở tầng nào? Làm thế nào để tool xác định đúng principal/tenant thay vì tin vào tham số do mô hình gửi?
- Điều gì xảy ra khi có một tool gọi JDBC blocking ngay trên event loop WebFlux? Đề xuất cách xử lý và đo ảnh hưởng.
- Khi một client timeout sau khi đã gọi tool có tác dụng phụ, cần làm gì trước khi retry?
- Cần đo những chỉ số nào để phân biệt lỗi gateway, lỗi giao thức MCP và lỗi truy vấn backend?

**Tiêu chí hoàn thành:** lời giải nêu đúng ranh giới HTTP transport/MCP protocol/tool handler; xử lý được vấn đề phiên, xác thực và quyền; không cho mô hình vượt quyền dữ liệu; có cách kiểm thử thực tế sau thay đổi triển khai.

## 15. Các nguyên tắc cần ghi nhớ

- Dùng **Spring AI MCP Server WebFlux starter** và cấu hình **Streamable HTTP** tương thích với phiên bản Spring AI/MCP Java SDK thực tế.
- MCP Client thường giao tiếp với một endpoint như `/mcp` bằng thông điệp **JSON-RPC**; **`tools/list` và `tools/call` là phương thức MCP**, không phải các REST route độc lập.
- Đăng ký `@Tool` thông qua `ToolCallbackProvider` để xuất công cụ; resource và prompt cần cơ chế đăng ký riêng.
- **WebFlux reactive transport** không tự làm backend/tool handler trở thành non-blocking. Tool blocking cần được quản lý thread và tài nguyên đúng cách.
- Cần kiểm tra **handshake, protocol version, headers, session và JSON/SSE response** bằng MCP Client tương thích.
- Production phải có **TLS, xác thực, phân quyền tool theo user/tenant, giới hạn tải và quan sát lỗi**; transport không tự cấp quyền.
- Đo và kiểm thử ngắt kết nối, timeout, callback lỗi, danh mục nhiều trang và nguy cơ gọi lặp trước khi đưa server vào hệ thống nhiều người dùng.

**Câu hỏi tự kiểm tra:** Một MCP Server WebFlux trả `HTTP 200` khi client gọi endpoint, nhưng `ChatClient` không tìm thấy công cụ `lookup_order`. Cần kiểm tra gì? **Trả lời:** xác nhận MCP handshake thành công, capability `tools` được công bố, bean `ToolCallbackProvider` đã đăng ký, `tools/list` trả đủ các trang, MCP Client dùng đúng transport/version và host đã đưa tool callback thích hợp vào `ChatClient`. HTTP 200 đơn lẻ chưa chứng minh quá trình khám phá công cụ hoàn chỉnh.
