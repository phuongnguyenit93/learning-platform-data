# Chạy MCP Server thật trong kiểm thử tích hợp Spring Boot

Trong một unit test, ta có thể gọi thẳng phương thức Java `lookupOrderStatus("A-1001")` và nhận kết quả đúng. Nhưng khi ứng dụng Spring AI sử dụng MCP, đường thực thi còn bao gồm **Spring Boot auto-configuration, MCP Server, transport, phiên khởi tạo, JSON-RPC, tool catalog, callback adapter, xác thực và xử lý lỗi**. Unit test không chứng minh được Server đã thực sự công bố tool hoặc một MCP Client bên ngoài có thể gọi được nó.

Bài học thuộc chương **Kiểm thử tích hợp và các tình huống lỗi** của module **SPRING_AI_MCP**. Trong module này, Spring AI triển khai Model Context Protocol để ứng dụng AI truy cập **công cụ, tài nguyên và prompt** qua hợp đồng thống nhất; người học thực hành MCP Server/Client, tích hợp `ChatClient`, lựa chọn transport, kiểm soát quyền và kiểm thử các lỗi khi gọi công cụ. Ở đây, mục tiêu trực tiếp là **khởi chạy một MCP Server thật bên trong kiểm thử tích hợp Spring Boot**, kết nối bằng MCP Client thật, thực hiện `initialize`, `tools/list`, `tools/call` và kiểm tra kết quả trên đường giao thức thay vì chỉ gọi service Java.

Bài dùng một MCP Server quản lý đơn hàng và ticket giả lập. Ví dụ tập trung **Streamable HTTP với `@SpringBootTest(webEnvironment = RANDOM_PORT)`** và mở rộng cách làm cho **STDIO subprocess**. Các phần phụ thuộc chính xác vào tên artifact, property hoặc constructor của Spring AI/MCP Java SDK đều được đánh dấu kiểm chứng theo phiên bản; không giả định tất cả bản phát hành đều có cùng package, protocol switch hoặc API transport.

> **Nguyên tắc:** “MCP Server thật” nghĩa là tiến trình/`ApplicationContext` đã khởi tạo **MCP server implementation và transport thật**, SDK Client trao đổi **message MCP thật**, chứ không dùng Mockito giả một Server hay một `ToolCallbackProvider` rồi gọi đó là end-to-end. **Dữ liệu nghiệp vụ phía sau** có thể dùng fake repository xác định để kiểm thử ổn định.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt unit test, Spring context test, MCP protocol integration test và `ChatClient` end-to-end test.
2. Khởi chạy **Spring Boot HTTP MCP Server** bằng `@SpringBootTest` với cổng ngẫu nhiên, không dùng một Server mock.
3. Đăng ký một tool thật từ `@Tool`/`ToolCallbackProvider` theo Spring AI release đang dùng.
4. Tạo MCP Client bằng SDK tương thích, thực hiện initialization và theo dõi negotiated protocol version.
5. Kiểm tra `tools/list`/`tools/call` với input schema, content và `isError` đúng.
6. Dùng test fixture đảm bảo dữ liệu tenant, số lần gọi tool và side effect có thể khẳng định.
7. Phân biệt lỗi từ HTTP/transport, JSON-RPC và tool nghiệp vụ trong integration tests.
8. Gây lỗi có kiểm soát: startup fail, port/path sai, 401, timeout, Server restart, kết nối bị cắt, token hết hạn.
9. Dọn MCP Client, HTTP connection, subprocess và tài nguyên sau từng bài test.
10. Thực hiện test thực tế trong CI và xuất bằng chứng đủ để điều tra failure.

**Definition of Done:** một test đã khởi chạy MCP Server thật trong Spring Boot, dùng SDK MCP Client kết nối tới endpoint thật, nhận `initialize` hợp lệ, tìm được tool trong `tools/list`, gọi tool qua `tools/call`, kiểm tra kết quả **và bằng chứng handler đã thực thi**. Ít nhất một bài test âm tính kiểm tra lỗi đúng tầng và không làm lộ dữ liệu/tạo tác động phụ sai.

## 2. Vì sao gọi trực tiếp Java method chưa đủ?

Giả sử:

```java
String status = orderService.statusOf("A-1001");
assertEquals("IN_TRANSIT", status);
```

Test này có ích nhưng **không chứng minh**:

- Starter đã đăng ký `ToolCallbackProvider` cho MCP Server.
- Tên tool công bố thật là `lookup_order_status`.
- JSON Schema đầu vào yêu cầu `orderId` đúng kiểu.
- Spring Boot đang lắng nghe endpoint `/mcp` đúng transport.
- Client và Server thương lượng được protocol version.
- `tools/call` tới được handler thông qua JSON-RPC.
- HTTP `Authorization` hoặc session header được chuyển đúng qua gateway.
- Kết quả trả về được mã hóa thành `CallToolResult` hợp lệ.
- Exception trong handler không lộ stack trace hoặc làm hỏng stream.
- Client có thể đóng đúng phiên và không rò socket/thread.

### Phân cấp mức độ kiểm thử

| Tầng | Đối tượng thật | Có thể giả lập | Điều chứng minh |
| --- | --- | --- | --- |
| **Unit** | Domain service/policy/mapper | Repository, clock | Logic Java, không có MCP |
| **Spring Boot context** | Auto-config, bean wiring | Backend | Spring context khởi tạo |
| **MCP Server integration** | Spring context, Server, transport, SDK Client | DB/service bên ngoài nếu hợp đồng đã cố định | MCP initialization, catalog và tool calls trên giao thức |
| **Security integration** | HTTP Resource Server, filter chain, MCP handler | OAuth test AS/JWKS/introspection | Đúng authn/authz trên đường đi thật |
| **ChatClient integration** | Spring AI adapter/provider và MCP Server | ChatModel có tool-calling xác định | Callback đến đúng MCP Server |
| **E2E có model thật** | Model, Host, MCP Client/Server | Dữ liệu lab | Tương thích mô hình và hành vi ứng dụng |

Không cần gọi model trả phí cho mọi contract test. Tốt nhất **MCP Client trực tiếp** chứng minh Server contract trước; sau đó `ChatClient` được kiểm thử như một lớp integration bổ sung.

## 3. Kiến trúc fixture kiểm thử

```mermaid
flowchart LR
    J["JUnit 5<br/>SpringBootTest"] --> B["Spring Boot ApplicationContext<br/>RANDOM_PORT"]
    B --> S["Spring AI MCP Server Starter<br/>real Streamable HTTP"]
    S --> H["ToolCallbackProvider<br/>@Tool methods"]
    H --> F["Fake Order Repository<br/>count + deterministic data"]
    J --> C["MCP Java SDK Client<br/>real HTTP transport"]
    C <-->|"initialize / tools/list / tools/call"| S
    J --> A["Assertions:<br/>wire result + side effect"]
    F --> A
    C --> A
```

Một bài test HTTP có **hai cổng logic**:

1. **Test thread** dùng `@LocalServerPort` lấy port được hệ điều hành cấp.
2. **MCP Client transport** kết nối tới `http://127.0.0.1:{port}/mcp` bằng HTTP thật.

Test không gọi trực tiếp `ToolCallback.call(...)` thay cho MCP Client. Test phải đi qua **transport network** (dù tất cả đang chạy trên cùng máy).

### Ranh giới nào được giả lập?

| Thành phần | Trong bài lab | Vì sao |
| --- | --- | --- |
| Spring Boot app | **Thật** | Kiểm tra auto-config/lifecycle |
| MCP Server + router | **Thật** | Kiểm tra SDK registration, JSON-RPC |
| HTTP transport | **Thật** | Kiểm tra endpoint/status/content negotiation |
| MCP Client | **Thật** | Kiểm tra khả năng kết nối như một consumer |
| Tool handler `@Tool` | **Thật** | Có đường dispatch thực |
| Repository đơn hàng | Fake/in-memory được phép | Dữ liệu xác định, không phụ thuộc production |
| Chat model | Không cần trong test Server | Tránh bất định khi chỉ cần kiểm tra MCP |
| OAuth AS | Test issuer/stub nếu kiểm tra security | Không sử dụng user/token production |
| Gateway/proxy | Test riêng khi triển khai thật | Phát hiện path/TLS/SSE behavior |

**Chỉ mock thứ nằm sau boundary bạn đang muốn kiểm tra.** Nếu mock ngay `McpServer` hoặc `McpSyncClient`, bài test chỉ xác minh cách Mockito đã được cấu hình, không xác minh MCP transport.

## 4. Khóa phiên bản và chọn một HTTP MCP implementation

Trước khi viết code, cố định dependency:

```text
Spring Boot version:
Spring AI BOM / Starter version:
MCP Java SDK resolved version:
MCP protocolVersion negotiated:
HTTP programming model: Servlet/WebMVC OR WebFlux
MCP transport: Streamable HTTP (not legacy HTTP+SSE)
MCP endpoint path:
MCP Server SYNC/ASYNC execution mode:
MCP Client SYNC/ASYNC API:
Security configuration:
JDK/JUnit version:
```

Spring AI có các starter khác nhau theo **Server/Client, WebMVC/WebFlux và version**. Một số hướng dẫn cũ dùng transport HTTP SSE legacy; các dòng mới có Streamable HTTP. Không kết hợp ngẫu nhiên:

- Starter Server mới với Client transport cũ.
- `/sse` và `/messages` legacy với `/mcp` Streamable HTTP.
- API sync và reactive server handler không khớp.
- Version MCP Java SDK bị override xung đột với BOM của Spring AI.
- Property `protocol` của một release với artifact không hỗ trợ property đó.

### Ví dụ ý tưởng dependency Maven

```xml
<!-- Minh họa, KHÔNG phải toàn bộ pom.xml có thể build độc lập. -->
<dependencies>
  <!-- Chọn đúng artifact Spring AI MCP Server WebMVC
       được BOM/release hiện tại hỗ trợ. -->
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <!-- Phụ thuộc MCP Java SDK Client, nếu không được Starter
       kéo vào sẵn, phải đồng bộ đúng version. -->
</dependencies>
```

`spring-ai-starter-mcp-server-webmvc` là tên artifact thường xuất hiện ở một số bản Spring AI, nhưng cần **xác minh artifact/BOM thực tế** và cấu trúc test của dự án. Không copy toàn bộ ví dụ sang WebFlux mà chỉ đổi một dependency.

### Cấu hình mẫu cho MCP Server

```yaml
# Minh họa các ý định cấu hình; tên property/phần giá trị
# phải tra trong release Spring AI MCP Server đang dùng.
spring:
  ai:
    mcp:
      server:
        name: orders-mcp-it
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE

server:
  port: 0
```

Những property như `type`, `protocol` và endpoint cụ thể **không được xem là API bất biến giữa các release**. Trong `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Test quản lý cổng ngẫu nhiên; không cần hardcode `8080`.

## 5. Thiết kế dữ liệu lab và tool contract

Một MCP Server thử nghiệm đủ nhỏ có thể cung cấp:

| Tool | Input | Output kỳ vọng | Tác động |
| --- | --- | --- | --- |
| `lookup_order_status` | `orderId: string` | `IN_TRANSIT` cho `A-1001` | Chỉ đọc |
| `create_support_ticket` | `orderId`, `summary` | Mã ticket mới | Tạo một record |
| `fail_known` nếu cần | `kind` | Safe `CallToolResult.isError=true` theo contract | Không |
| `delay_report` nếu cần | `delaySteps` | Result/progress theo khả năng | Chỉ đọc |

Data fixture:

```text
tenant alpha
  A-1001: IN_TRANSIT
  A-1002: DELIVERED

tenant beta
  B-1001: PENDING

principal alpha-reader
  scope: orders:read
  tenant: alpha

principal alpha-operator
  scopes: orders:read, tickets:write
  tenant: alpha

principal beta-reader
  scope: orders:read
  tenant: beta
```

Không sử dụng dữ liệu khách hàng thật. Với bản lab nhỏ nhất, có thể bắt đầu **không có authentication** để kiểm tra MCP transport, rồi bổ sung security fixture riêng. Test “authz PASS” không được suy từ một Server chưa thực sự bật auth.

### JSON Schema của tool

MCP `tools/list` cần metadata có tên và input schema; ví dụ một tool:

```json
{
  "name": "lookup_order_status",
  "description": "Tra cứu trạng thái đơn theo quyền người gọi.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1
      }
    },
    "required": ["orderId"]
  }
}
```

Đây là **tool metadata contract kỳ vọng**, không phải cam kết annotation `@ToolParam` của mọi Spring AI version sẽ sinh đúng `minLength`. Hãy kiểm tra `tools/list` trên wire và nếu cần, tạo schema tường minh bằng API được SDK hỗ trợ.

## 6. Tạo Spring Boot application thật cho bài test

Một cấu trúc tối thiểu có thể là:

```text
src/main/java/.../McpTestApplication.java
src/main/java/.../OrderTools.java
src/main/java/.../OrderState.java
src/main/java/.../McpToolConfiguration.java
src/test/java/.../RealMcpHttpServerIT.java
src/test/resources/application-mcp-it.yml
```

Các tên file là **đề xuất cấu trúc học tập**, không phải yêu cầu phải tạo thêm file trong workflow viết Knowledge hiện tại. Khi thực hành, đặt mỗi public class vào file Java đúng tên của nó.

### 6.1. Spring Boot entry point

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class McpTestApplication {

    public static void main(String[] args) {
        SpringApplication.run(McpTestApplication.class, args);
    }
}
```

`@SpringBootApplication` kích hoạt component scan và auto-configuration. Có Maven/Gradle dependencies phù hợp chưa đủ; cần xác nhận Spring AI MCP Server Starter **thực sự tạo Server/transport** và export tools từ provider.

### 6.2. Domain state xác định

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

public class OrderState {

    private final Map<String, String> states = Map.of(
            "A-1001", "IN_TRANSIT",
            "A-1002", "DELIVERED",
            "B-1001", "PENDING");

    private final AtomicInteger lookupCalls = new AtomicInteger();
    private final AtomicInteger ticketsCreated = new AtomicInteger();

    public String statusOf(String orderId) {
        lookupCalls.incrementAndGet();
        return states.getOrDefault(orderId, "NOT_AVAILABLE");
    }

    public String createTicket(String orderId, String summary) {
        if (summary == null || summary.isBlank()) {
            throw new IllegalArgumentException("Summary required");
        }
        int sequence = ticketsCreated.incrementAndGet();
        return "T-" + sequence;
    }

    public int lookupCalls() {
        return lookupCalls.get();
    }

    public int ticketsCreated() {
        return ticketsCreated.get();
    }

    public void resetCounters() {
        lookupCalls.set(0);
        ticketsCreated.set(0);
    }
}
```

`OrderState` chỉ là fake backend với kết quả ổn định, không có database thật và **không thực hiện phân quyền tenant**. Không dùng nó để tuyên bố đã kiểm thử cross-tenant access. Phần security nâng cao cần repository/mapping theo principal hoặc một fake có enforcement thật.

### 6.3. MCP tool handler

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private final OrderState state;

    public OrderTools(OrderState state) {
        this.state = state;
    }

    @Tool(
        name = "lookup_order_status",
        description = "Tra cứu trạng thái đơn hàng cho caller có quyền")
    public String lookupOrderStatus(
            @ToolParam(description = "Mã đơn hàng")
            String orderId) {
        return state.statusOf(orderId);
    }

    @Tool(
        name = "create_support_ticket",
        description = "Tạo phiếu hỗ trợ sau khi được cấp quyền")
    public String createSupportTicket(
            @ToolParam(description = "Mã đơn hàng")
            String orderId,
            @ToolParam(description = "Nội dung yêu cầu")
            String summary) {
        return state.createTicket(orderId, summary);
    }
}
```

**Chú ý an toàn:** đoạn demo này tập trung registration và RPC, **chưa có authorization hoặc approval thật** dù description nhắc đến “có quyền”. Không công bố tool ghi của demo ra Internet. Trước khi test security hoặc production, phải thêm kiểm tra scope/tenant và approval ở điểm thực thi tại MCP Server, không chỉ dùng mô tả tool hoặc system prompt.

### 6.4. Provider để Starter công bố tool

Một cách phổ biến trong các release Spring AI hỗ trợ `MethodToolCallbackProvider`:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    OrderState testOrderState() {
        return new OrderState();
    }

    @Bean
    OrderTools orderTools(OrderState state) {
        return new OrderTools(state);
    }

    @Bean
    ToolCallbackProvider toolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`ToolCallbackProvider` cho phép integration đăng ký tool object. Nhưng **Starter và version phải thực sự hỗ trợ tự lấy bean này để xây MCP tools**. Nếu `tools/list` rỗng, không nên “fix” test bằng cách mock danh sách. Hãy kiểm tra dependency, provider wiring, sync/async mode và adapter API của release.

## 7. Dùng @SpringBootTest với RANDOM_PORT

Điểm then chốt:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    classes = McpTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealMcpHttpServerIT {

    @LocalServerPort
    int port;

    @Autowired
    OrderState state;

    @Test
    void bootsOnRealEphemeralPort() {
        assertTrue(port > 0);
        assertNotNull(state);
    }
}
```

**Test này mới chứng minh Spring context lắng nghe ở port thật**, chưa chứng minh MCP Server có tools hoặc protocol. Các test tiếp theo phải tạo MCP SDK Client và gọi Server.

### Vì sao không dùng MOCK?

`@SpringBootTest(webEnvironment = MOCK)` có thể kiểm tra MVC components với `MockMvc` mà không cần socket HTTP thật. Nó có ích để test Spring Security filter chain nhưng **không thay thế** kiểm thử MCP transport qua Client SDK. `RANDOM_PORT` làm Server lắng nghe thật trên port do runtime chọn, tránh xung đột CI và kiểm tra đường giao tiếp thực.

### Chỉ định host/port đúng

Địa chỉ của bài test:

```text
http://127.0.0.1:<dynamic-port>/mcp
```

`<dynamic-port>` lấy từ `@LocalServerPort` sau khi context khởi tạo. **Không tính URL trong static `@DynamicPropertySource` trước khi có port** nếu property đó được đánh giá trước lifecycle web server: dễ tạo sai port `0` hoặc giá trị chưa có. Nên khởi tạo MCP Client trong `@BeforeEach`/`@BeforeAll` sau khi Spring context đã sẵn sàng.

## 8. MCP Client thực: cần initialize trước khi gọi tool

Một MCP SDK Client thường thực hiện:

```mermaid
sequenceDiagram
    participant J as JUnit test
    participant C as MCP SDK Client
    participant H as Spring Boot HTTP transport
    participant S as MCP Server/Tool handler

    J->>C: Tạo transport tới random port
    C->>H: initialize (JSON-RPC)
    H->>S: MCP lifecycle
    S-->>C: protocolVersion + capabilities
    C->>H: notifications/initialized khi version quy định
    J->>C: listTools
    C->>H: tools/list
    H-->>C: Tool metadata + JSON Schema
    J->>C: callTool(lookup_order_status, A-1001)
    C->>H: tools/call
    H->>S: Dispatch @Tool
    S-->>C: CallToolResult
    C-->>J: Tool result
    J->>J: Assert content + handler call count
```

### Hình dạng request initialize tham khảo

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "mcp-integration-test",
      "version": "1.0.0"
    }
  }
}
```

Đây là **JSON-RPC minh họa**; giá trị protocolVersion phải là phiên bản hai phía hỗ trợ. Không hardcode version ví dụ vào test production nếu SDK có cơ chế negotiation.

### Hình dạng tools/call tham khảo

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

Một Server hợp lệ có thể trả:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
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

Chữ `isError` có thể được bỏ qua khi false theo serialization/profile; **assert thông qua API typed result theo SDK** và hiểu contract của version thay vì chỉ so sánh chuỗi JSON tuyệt đối.

## 9. Khung JUnit test với SDK MCP Client thật

Khi chọn được Spring AI và MCP Java SDK tương thích, dùng một **SDK Client thật**. Các import/builder dưới đây thể hiện mẫu API thường gặp; vì package và tên transport có thể khác giữa các release, đoạn này được xem là **khung gần mã thật cần đối chiếu type/method theo dependency đã khóa**, không phải cam kết compile nguyên bản cho mọi version.

```java
// IMPORTS CÓ THỂ KHÁC THEO MCP JAVA SDK VERSION.
// Ví dụ chỉ diễn tả chuỗi thao tác thực bằng SDK Client.
// Không giả MCP Client bằng Mockito.

import java.time.Duration;
import java.util.Map;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    classes = McpTestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class McpProtocolIntegrationIT {

    @LocalServerPort
    int port;

    @Autowired
    OrderState state;

    // MCP Java SDK:
    // private McpSyncClient client;

    @BeforeEach
    void connect() {
        state.resetCounters();

        // 1. Tạo transport Streamable HTTP thực trỏ tới
        //    http://127.0.0.1:<port>/mcp
        //
        // 2. Dùng McpClient.sync(transport)
        //    .requestTimeout(Duration.ofSeconds(10)).build()
        //    hoặc API tương ứng của version.
        //
        // 3. client.initialize()
        // 4. Assert protocolVersion/capabilities.
    }

    @Test
    void discoversAndCallsTool() {
        // var tools = client.listTools();
        // assertTrue(tools.tools().stream()
        //     .anyMatch(t -> t.name().equals("lookup_order_status")));

        // var result = client.callTool(
        //     new McpSchema.CallToolRequest(
        //         "lookup_order_status",
        //         Map.of("orderId", "A-1001")));

        // assertFalse(Boolean.TRUE.equals(result.isError()));
        // assertTextContentContains(result, "IN_TRANSIT");

        // QUAN TRỌNG: câu assert sau chỉ có ý nghĩa
        // khi các lệnh SDK ở trên đã thực sự chạy.
        // assertEquals(1, state.lookupCalls());
    }

    @AfterEach
    void close() {
        // client.close() và đóng transport nếu SDK
        // không tự sở hữu vòng đời transport.
    }
}
```

**Đây là skeleton cần điền API SDK thực tế trước khi chạy. Không đánh dấu bài test trên là PASS**, vì phần gọi SDK đang được chú thích để làm rõ boundary. Để có một integration test hoàn chỉnh, phải điền builder, gọi `initialize/listTools/callTool`, giải mã `CallToolResult` và assert count **thực sự**. Một ví dụ phụ thuộc phiên bản cần được chuyển thành code chạy trong dự án đã khóa trước nghiệm thu.

### Adapter hỗ trợ giữ test ổn định qua SDK upgrades

Một lựa chọn tốt là tạo interface **do dự án định nghĩa**:

```java
import java.util.List;
import java.util.Map;

public interface McpIntegrationProbe extends AutoCloseable {

    void initialize();

    List<String> toolNames();

    ToolCallObservation call(
            String toolName,
            Map<String, Object> arguments);

    record ToolCallObservation(
            boolean isError,
            List<String> texts) {}

    @Override
    void close();
}
```

Implementation của `McpIntegrationProbe` sử dụng **MCP Java SDK transport/client thật**, không fake Server. Test dùng interface này chỉ để tránh buộc từng test phụ thuộc vào constructor có thể đổi. Nếu implementation probe chỉ trả dữ liệu dựng sẵn mà không gửi request qua transport, đó lại là unit test, không phải integration.

### Test đã nối probe vào Server thật

```java
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class ProbeScenario {

    static void verifyRealToolExecution(
            McpIntegrationProbe client,
            OrderState state) {

        client.initialize();

        assertTrue(
                client.toolNames().contains("lookup_order_status"));

        int before = state.lookupCalls();

        var result = client.call(
                "lookup_order_status",
                Map.of("orderId", "A-1001"));

        assertFalse(result.isError());
        assertTrue(result.texts().stream()
                .anyMatch(s -> s.contains("IN_TRANSIT")));
        assertEquals(before + 1, state.lookupCalls());
    }
}
```

Test code này chỉ thực sự chứng minh MCP khi `client` được tạo bằng **real SDK implementation đã được kết nối tới Spring Boot random port**, chứ không phải mock. Việc phân tách interface và implementation giúp viết test readable nhưng **không làm giảm yêu cầu sử dụng transport thật**.

## 10. Assert những gì trong tools/list?

Khi MCP Server đã initialize, gọi `tools/list` bằng Client SDK. Một integration test nên xác nhận:

| Thuộc tính | Oracle |
| --- | --- |
| Tên công cụ | Có chính xác `lookup_order_status` và tool khác mà bài lab mong đợi |
| JSON Schema input | `type=object`, có property `orderId`, required field đúng |
| Mô tả | Không rỗng, không chứa credential hoặc prompt nguy hiểm |
| Tính duy nhất | Không có tên tool trùng trong một catalog |
| Quyền đăng ký | Provider thực sự được Starter tiêu thụ |
| Phân trang | Đọc đủ kết quả nếu version/Server hỗ trợ cursor |
| Catalog update | Nếu `tools.listChanged` được quảng bá, refresh hoạt động |
| Không có tool ngoài policy | Với integration filter theo quyền, không lộ tool bị cấm cho model |

Không khẳng định `@ToolParam(description=...)` tự tạo mọi constraint JSON Schema như `pattern`, `minimum` hay `minLength`. Muốn kiểm tra constraint, trước hết xem schema **Server công bố thật** trong `tools/list`.

### Vì sao count không đủ?

`assertEquals(2, tools.size())` có thể PASS dù cả hai tool bị đăng ký sai tên. Luôn kiểm tra **tên và schema**, không chỉ số phần tử. Nếu có hai MCP Servers cùng tên tool, kiểm tra identity theo **Server connection + original tool name**, không chỉ tên hiển thị trên model.

## 11. Assert tools/call và business effect

### Tool chỉ đọc

Trước lời gọi:

```text
OrderState.lookupCalls = 0
OrderState.ticketsCreated = 0
```

Sau `tools/call(lookup_order_status, A-1001)`:

```text
MCP CallToolResult.isError = false
Text content contains IN_TRANSIT
OrderState.lookupCalls = 1
OrderState.ticketsCreated = 0
```

Bằng chứng handler count giúp phát hiện một test không thực sự gọi MCP tool. Tuy vậy, counter được giữ trong cùng JVM chỉ phù hợp Server in-process; với Server subprocess, dùng backend state, audit hoặc test endpoint có quyền thay cho đọc bean trực tiếp.

### Tool có tác động phụ

Sau `create_support_ticket` hợp lệ:

- `CallToolResult` có outcome đúng.
- Ticket được tạo **đúng một lần**.
- Bản ghi mang tenant/owner hợp lệ.
- Có audit decision `ALLOW` và record reference khi chính sách yêu cầu.
- Gọi lặp cùng idempotency key (nếu nghiệp vụ hỗ trợ) không tạo hai bản ghi.

Nếu response bị mất ngay sau commit, Client có thể nhận timeout. Test phải xác minh trạng thái backend **độc lập** với client response; không mặc định đã rollback.

### Không dùng model làm nguồn truth

Một câu trả lời cuối từ `ChatClient` như “Đơn đang vận chuyển” có thể do model tự đoán. Kiểm thử MCP Server phải chứng minh **handler đã nhận tools/call** và trả result hợp lệ, rồi mới kiểm tra câu trả lời model trong test khác.

## 12. Khung kiểm thử HTTP thực nhưng không trộn framing

Dùng MCP Java SDK Client giúp xử lý protocol version, session, SSE framing và JSON-RPC correlation đúng hơn tự viết HTTP body. Tuy nhiên, đôi khi cần bắt raw HTTP để chẩn đoán.

### Request tham khảo

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:<dynamic-port>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"it-client","version":"1.0"}}}
```

Response có thể là:

- HTTP JSON body nếu transport chọn JSON response.
- SSE stream với event chứa JSON-RPC message.
- Lỗi HTTP sớm như `401` nếu endpoint cần Bearer token.
- Response có `Mcp-Session-Id` khi Server dùng stateful transport.

**Đừng luôn parse body bằng `ObjectMapper.readTree(responseBody)`**: với `Content-Type: text/event-stream`, đây là dòng SSE chứ không phải một JSON object đơn. Trình MCP SDK Client đã được thiết kế để parse transport framing và relation giữa request/result.

### Khi cần raw HTTP test

Dùng raw HTTP cho những test **thuộc HTTP layer**: 401 challenge, 404 sai endpoint, 405 GET không hỗ trợ, Content-Type/Accept sai, TLS/Origin. Dùng SDK MCP Client cho **contract thành công**: initialize, tools/list, resources/prompts, tool calls và notification lifecycle.

## 13. MCP Server thật và kiểm thử authentication/authorization

Khi server HTTP có Spring Security OAuth2 Resource Server:

1. Request không token tới endpoint bảo vệ phải nhận **HTTP 401**.
2. JWT sai issuer/signature/audience/expiry không được chấp nhận.
3. Token hợp lệ nhưng thiếu scope phải bị từ chối ở **đúng enforcement layer**.
4. Scope đúng vẫn không cho phép truy cập bản ghi tenant khác.
5. Tool bị ẩn khỏi catalog vẫn phải kiểm tra quyền khi được gọi trực tiếp.
6. Tool ghi cần approval/idempotency khi chính sách bắt buộc.
7. Không trả raw token hoặc nội dung dữ liệu của tenant khác trong lỗi.
8. MCP session ID không thay thế access token.

### Fixture principal

| Profile | Identity | Quyền | Test |
| --- | --- | --- | --- |
| `P0` | Anonymous | Không có | 401 trên HTTP |
| `P1` | `alice` tenant alpha | `orders:read` | Đọc A-1001 được |
| `P2` | `bob` tenant beta | `orders:read` | Không đọc A-1001 |
| `P3` | `operator-alpha` | `tickets:write` + approval | Được tạo ticket hợp lệ |
| `P4` | `viewer-alpha` | Thiếu `orders:read` | Deny |
| `P5` | Service token | Scope service-only | Không tự mang quyền user |
| `P6` | Token sai audience/hết hạn | Invalid | 401 trước MCP handler |

**MockMvc `jwt()` không đủ chứng minh JWT validator thật**, bởi nó thường inject principal đã xác thực. Phải có integration qua Spring Security HTTP filter và test issuer/audience/signature đúng/sai, dùng AS/JWKS fixture hoặc introspection test.

### Scope và kiểm tra tenant

Một test với token `orders:read` truy vấn `A-1001` nên PASS **chỉ nếu** Server xác nhận tenant hợp lệ. Một token có scope đúng nhưng tenant beta đọc A-1001 phải DENY. **Không lấy `tenantId` do model đưa vào tool arguments** để cấp quyền.

### Điểm nguy hiểm của test OrderState ở phần 6

`OrderState` cơ bản chỉ map `orderId`, chưa kiểm tra principal/tenant. Nếu dùng nó trong security suite, test cross-tenant sẽ không đạt. Cần bổ sung một lớp `OrderAuthorizationService` được thực thi trên Server với principal đáng tin cậy và repository query theo tenant, hoặc fake repository có kiểm tra tenant thật. **Không gán nhãn security PASS cho demo chưa có authorization.**

## 14. Tạo integration security test đúng tầng

Một phương án tổ chức:

```text
McpTransportIT
  - Server boots with RANDOM_PORT
  - SDK Client initialize/listTools/callTool

McpHttpAuthenticationIT
  - Missing bearer -> 401
  - Expired/wrong audience -> 401
  - Valid token -> initialize

McpToolAuthorizationIT
  - Allowed scope + same tenant -> result
  - Missing scope -> denied
  - Wrong tenant -> denied without data
  - Mutating tool denied -> no side effect

McpChatClientIT
  - Provider catalog and tool metadata
  - Model tool_call -> MCP Server
  - Tool error -> safe model response
```

Tách suite giúp xác định lỗi xảy ra ở đâu. Không để test Spring Security “đỏ” làm mọi test MCP contract sai một cách mơ hồ. Với endpoint cần auth, MCP SDK Client fixture phải cung cấp Bearer token theo transport API của release.

### Không lấy secret từ prompt

Sai:

```json
{
  "name": "lookup_order_status",
  "arguments": {
    "orderId": "A-1001",
    "accessToken": "test-secret"
  }
}
```

Access token thuộc **HTTP Authorization header**, không phải tool arguments. Khi Server chạy STDIO, dùng process/OS identity hoặc cơ chế app riêng; không giả rằng OAuth HTTP tự xuất hiện trong stdin.

## 15. Xử lý lỗi đúng lớp trong integration test

| Lớp lỗi | Ví dụ | Oracle |
| --- | --- | --- |
| **HTTP/transport** | 401, 404 path, TLS lỗi, EOF/timeout | Client có transport/auth failure; không giả tool result |
| **JSON-RPC** | `-32601 Method not found`, invalid params | JSON-RPC `error` phù hợp contract |
| **Tool execution** | Đơn ngoài quyền/không khả dụng, business conflict | `CallToolResult.isError=true` nếu handler được dispatch theo contract |
| **Application Host** | `ToolCallbackProvider` thiếu callback | Chẩn đoán wiring; không blame MCP Server |
| **Model** | Model không gọi tool | Không suy handler fail |
| **Business uncertainty** | DB commit rồi response mất | `UNKNOWN` tới khi reconciliation |

### JSON-RPC request method không tồn tại

```json
{
  "jsonrpc": "2.0",
  "id": 70,
  "method": "not-a-real-mcp-method",
  "params": {}
}
```

Kỳ vọng phổ biến theo JSON-RPC:

```json
{
  "jsonrpc": "2.0",
  "id": 70,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

Cần kiểm tra implementation/version để quyết định status/framing và cấu trúc `error.data`. Không ép lỗi do tool handler thành JSON-RPC `-32601` chỉ vì cùng đường HTTP.

### Tool lỗi nghiệp vụ

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể truy cập đơn hàng được yêu cầu."
      }
    ],
    "isError": true
  }
}
```

Không kết luận `isError=true` chỉ từ exception Java được ném nếu Starter/SDK chưa được chứng minh bọc exception an toàn. Một handler `@Tool` đơn giản có thể trả text lỗi nhưng vẫn `isError=false`. Muốn test MCP tool-error contract cần dùng **server-side API tạo `CallToolResult` đúng version** hoặc adapter xử lý lỗi được hỗ trợ.

### Lỗi không được lộ nội bộ

Gây một exception giả chứa:

```text
jdbc:postgresql://db-internal:5432/orders
Authorization: Bearer secret-token
SELECT * FROM customer WHERE email='private@example.test'
```

Kỳ vọng công khai: error code/message an toàn, không có token, URL, câu SQL, stack trace, email. Test không chỉ kiểm tra response `isError` mà cả content và log sink không được bảo vệ.

## 16. Tình huống failure injection cần ưu tiên

Một MCP Server thật phải chịu được lỗi tại ranh giới transport và các dependency.

| Fault | Vị trí gây lỗi | Điều cần kiểm tra |
| --- | --- | --- |
| **Process không khởi động** | STDIO executable/command sai | Client nhận lỗi startup, không treo |
| **Sai HTTP path** | `/mcp-wrong` | 404/routing error; không gọi nhầm tool |
| **Client và Server lệch protocol version** | Initialize | Đàm phán/từ chối theo spec; không giả tính tương thích |
| **MCP session hết hạn** | Server restart/session invalid | Không dùng session cũ cho caller khác |
| **Proxy buffer SSE** | Gateway/ingress | Client thấy thông báo muộn; đánh giá latency |
| **HTTP 401** | Missing/expired token | Thử flow cấp token đúng; không bypass auth |
| **HTTP 403 / tool deny** | Thiếu scope/tenant | Không side effect |
| **Backend read timeout** | Repository/service | Error an toàn, có deadline |
| **Backend write timeout trước commit** | Ticket repository | Không claim đã commit |
| **Backend write response mất sau commit** | Gateway sau DB transaction | Outcome UNKNOWN rồi reconcile |
| **Đóng kết nối khi tool đang chạy** | HTTP/STDIO transport | Cleanup, cancellation policy, không rò |
| **Tool schema thay đổi** | Tool registration/restart | Catalog khác snapshot được phát hiện |
| **Tool name trùng từ Server khác** | Multi-server client | Không gọi sai connection |
| **Lỗi audit sink** | Logging/outbox | Hành vi theo fail-closed/fail-open policy đã duyệt |
| **Nhiều calls đồng thời** | Server execution model | Không lẫn JSON-RPC ID, principal, tenant |
| **Quá kích thước request** | HTTP parser / MCP schema | Giới hạn kích thước, không OOM |

### Fault injection phải xác định và có cleanup

Không nên dùng `Thread.sleep(30000)` để tạo timeout khó tái lập. Có thể sử dụng:

- `CountDownLatch` hoặc barrier trong fake backend.
- Fake clock/deadline abstraction của ứng dụng.
- HTTP stub server có response bị chặn theo tín hiệu test.
- Testcontainers với dịch vụ DB nếu cần kiểm thử transaction/connection thật.
- Một reverse proxy test hoặc network fault proxy khi cần kiểm tra SSE/TLS.
- Process fixture cho STDIO với exit code/EOF xác định.

Các công cụ gây lỗi chỉ chạy trong **môi trường test cô lập**, không gọi vào production MCP Server. Mọi bài test có timeout phải có **hard limit** để CI không treo vô hạn.

## 17. Lifecycle: tránh rò Client, Server và phiên

Với `@SpringBootTest(RANDOM_PORT)`, Spring Test thường quản lý `ApplicationContext` theo context cache; nhưng **MCP SDK Client do test tự tạo** phải được đóng rõ ràng.

### Thứ tự khuyến nghị

```text
@BeforeEach:
  reset fake backend state (chỉ khi không có test khác dùng chung)
  tạo MCP HTTP transport trỏ random port
  tạo MCP SDK Client
  initialize + xác nhận phiên sẵn sàng

@Test:
  listTools / callTool / assert contract + side effects

@AfterEach:
  close MCP SDK Client
  close transport nếu API yêu cầu riêng
  chờ/kiểm tra không còn in-flight operations
  restore fixture
```

### Test chạy song song

Spring context cache có thể khiến nhiều test classes dùng chung bean singleton `OrderState`. Nếu test A reset counters khi test B đang gọi tool, assertions sẽ flaky. Có thể:

- Tắt parallel execution cho nhóm dùng state chung.
- Tạo fixture namespace/tenant/record ID riêng từng test.
- Dùng database transaction/test data isolated.
- Dùng `@DirtiesContext` khi cần reset cả Server, nhưng hiểu chi phí khởi tạo cao và không lạm dụng.
- Tạo Client mới từng test để tránh tái sử dụng session lỗi.

**Không tự xoá dữ liệu của test khác**. Với nhiều Server instances, port và session cần được phân vùng rõ.

### Response trễ sau test

Nếu backend còn chạy sau test timeout, cleanup Client không chắc dừng worker. Cần policy cancellation/deadline và kiểm tra tác động phụ. Không nên kết luận “test finished” là toàn bộ Server task đã dừng.

## 18. Kiểm thử STDIO Server thật bằng subprocess

Mặc dù bài tập trung Spring Boot HTTP, dự án có thể còn hỗ trợ một MCP Server STDIO. Để kiểm thử tích hợp STDIO thật, cần **khởi động process con** thay vì gọi main class bằng unit test.

```mermaid
flowchart LR
    J["JUnit integration test"] --> P["ProcessBuilder<br/>java -jar server-test.jar"]
    J --> C["MCP SDK Client<br/>STDIO transport"]
    C <-->|"stdin / stdout JSON-RPC"| P
    P --> B["MCP Server handlers<br/>fake backend"]
    J --> E["Assert output + exit + cleanup"]
    B --> E
```

Điểm cần kiểm tra:

1. Executable/working directory được cấu hình bằng **đường dẫn tin cậy**.
2. MCP SDK Client được nối vào process STDIO thật.
3. Server dùng **stdout dành riêng cho JSON-RPC**; log/stack phải ra stderr theo chính sách.
4. `initialize`, `tools/list`, `tools/call` chạy được trước khi process exit.
5. Process exit sớm → Client nhận EOF/transport failure rõ.
6. Đóng Client kết thúc process và tài nguyên; không tạo orphan.
7. Concurrent requests tương quan theo JSON-RPC `id`, không trộn response.
8. Không truyền token hay secret qua command-line arguments khi không cần; process list có thể lộ.

### Pseudocode STDIO client

```text
# PSEUDOCODE — class/method theo MCP Java SDK version

command = trustedJavaExecutable + [
    "-jar", absolutePathToBuiltMcpStdioServer
]

transport = sdkStdioTransport(command, sanitizedEnvironment)
client = sdkSyncClient(transport, requestTimeout)
client.initialize()
assertToolsListAndCallTool(client)
client.close()
assertProcessExitedWithoutLeakingResources()
```

Không nên chạy `SpringBootTest(RANDOM_PORT)` rồi xem đó là kiểm thử STDIO: chúng là **hai transport khác nhau**. Nếu Server STDIO cần cấu hình Spring Boot để tắt Web server, dùng cấu hình ứng dụng đúng release và chỉ áp dụng cho test mode.

## 19. Kết nối với ChatClient: kiểm thử lớp Host riêng

MCP Server integration pass chưa đồng nghĩa `ChatClient` đã gửi tool definitions đúng cho model. Một số phiên bản Spring AI có API kiểu `ChatClient.Builder.defaultToolCallbacks(ToolCallbackProvider...)`; provider có thể được tổng hợp từ nhiều MCP Clients.

### Tách lớp kiểm thử

```text
Layer A — MCP SDK Client:
  initialize -> tools/list -> tools/call
  assert MCP contract and Server business effect

Layer B — Spring AI MCP adapter:
  MCP tools -> ToolCallbackProvider
  assert names, schemas, routing, no duplicate tool identity

Layer C — ChatClient:
  tool definitions -> model request
  model tool call -> ToolCallback -> MCP Server
  result/error -> model response
```

Một test tầng C tốt có thể dùng mock model có **tool-call response xác định** (không phải mock MCP Server) để tránh sự ngẫu nhiên của model remote. Sau đó mới chạy một bài E2E model thật theo yêu cầu tương thích provider.

### Điều không được suy luận

- ChatClient trả lời đúng **không chứng minh** đã gọi tool.
- Provider có bean **không chứng minh** Starter đã lấy và đăng ký callback.
- Tool bị filter khỏi model-visible list **không chứng minh** Server ngăn direct `tools/call`.
- Result `isError=true` **không nhất thiết** được adapter chuyển thành UI error như nhau giữa các phiên bản.
- Đóng HTTP response của người dùng **không bảo đảm** MCP Client gửi `notifications/cancelled`.

### Khẳng định end-to-end

Một E2E test cần quan sát:

```text
model tool_call name + arguments
  -> ToolCallback executed
  -> MCP Client tools/call
  -> MCP Server handler invocation
  -> business result / effect
  -> CallToolResult
  -> ChatClient response
```

Có thể nối bằng trace ID và invocation ID do ứng dụng tạo, nhưng **không đưa chúng làm credential** hoặc tin giá trị do model tự khai.

## 20. Kiểm thử resources và prompts trên Server thật

Một MCP Server không chỉ có tools. Nếu Server công bố `resources` hoặc `prompts` trong `initialize`, hãy mở rộng fixture:

| MCP operation | Kết quả cần xác minh |
| --- | --- |
| `resources/list` | URI, name, MIME, cursor nếu hỗ trợ |
| `resources/read` | Content text/blob đúng và tenant isolation |
| `resources/subscribe` khi quảng bá | Notification cập nhật theo contract |
| `prompts/list` | Prompt name, description, required arguments |
| `prompts/get` | `GetPromptResult.messages` đúng roles/order |
| `prompts.listChanged` khi quảng bá | Catalog refresh khi danh mục thay đổi |

Không tự gọi `resources/read` khi Server không công bố capability phù hợp rồi kết luận Server sai; cần phân loại unsupported/N/A theo product requirement. Ngược lại, nếu ứng dụng **cam kết cung cấp prompt/resource**, việc không công bố capability là **FAIL**, không phải N/A.

### Chú ý Spring AI mapping

MCP prompt messages có thể gồm role `user`/`assistant` và nội dung khác text. Khi dùng Spring AI `ChatClient`, phải map sang Spring AI Messages theo capability model và giữ nguyên trust boundary; không tự đưa nội dung tool/resource thành system instruction.

Đối với resource nhạy cảm, test đọc theo tenant phải chạy **tại MCP Server**; UI/model không được nhận nội dung cross-tenant ngay cả khi Client có thể đoán URI.

## 21. Kiểm thử concurrency và stateful sessions

Một HTTP MCP Server có thể phục vụ nhiều MCP Clients đồng thời. Nếu dùng stateful Streamable HTTP:

- `Mcp-Session-Id` có thể xuất hiện sau initialize.
- JSON-RPC request ID thường chỉ dùng để tương quan **trong phạm vi phiên/kết nối**, không phải ID global.
- ToolCall của Client A không được trả kết quả/notification sang Client B.
- Token/tenant từ principal A không được áp dụng cho session B.
- Shutdown/reconnect không giữ session ID hết hạn như một quyền vĩnh viễn.

### Scenario hai clients

```text
Client A:
  principal = alice / tenant alpha
  jsonRpcId = 10
  tools/call lookup_order_status(A-1001)

Client B:
  principal = bob / tenant beta
  jsonRpcId = 10
  tools/call lookup_order_status(B-1001)
```

Cả hai có thể dùng `id=10` mà không được trộn response. Một negative test cần gửi Client B gọi `A-1001` và kiểm tra **DENY + không có thông tin alpha**.

### Nếu Server chạy stateless

Không giả định có `Mcp-Session-Id` khi transport/Server stateless. Test phải dựa vào **hợp đồng của mode đang cấu hình**, không ép mọi Server có session header. Nếu test muốn phủ cả hai, chạy hai suite hoặc profiles có mode được version hỗ trợ.

## 22. Test timeout và side effect chưa rõ

Một ví dụ đáng kiểm thử cho `create_support_ticket`:

```text
T0: Client gửi tools/call(create_support_ticket).
T1: Server xác thực/quyền ALLOW.
T2: Repository commit ticket T-504.
T3: Network fault làm mất response.
T4: Client timeout.
T5: Host không biết ticket đã tạo chưa.
T6: Test kiểm tra repository theo idempotency key.
```

**Sai:** assert “Client timeout → không có ticket mới”.

**Đúng:** xác minh effect. Nếu có ticket T-504, audit ghi `COMMITTED` hoặc có reconciliation event; Host có thể đánh dấu `OUTCOME_UNKNOWN` cho tới khi xác minh. Retry lần nữa chỉ khi có idempotency và giới hạn tổng attempts.

### Một test có điều khiển

```text
1. Fake backend chặn ngay trước commit bằng latch.
2. Test thread xác nhận server đã vào handler.
3. Cho phép backend commit.
4. Proxy/harness cắt response sau commit.
5. MCP Client thấy timeout/EOF.
6. Kiểm tra ticket count bằng nguồn độc lập.
7. Nếu có idempotency, gửi retry với cùng key.
8. Assert đúng một ticket được tạo.
9. Dọn proxy/client/server và latch trong finally.
```

Nếu chỉ bắt `TimeoutException` rồi coi test PASS, bạn chưa kiểm tra điều kiện quan trọng nhất: **tác động phụ thật**.

## 23. Ghi lại bằng chứng đủ tin cậy

Một integration test có thể xanh nhưng khó điều tra khi production hỏng nếu không giữ những thông tin tối thiểu.

### Các field nên ghi

```text
testRunId
testCaseId
testTimestamp
serverBuildId
springBootVersion
springAiBomVersion
mcpJavaSdkResolvedVersion
transport
endpointPath
actualHttpPort (test local only)
requestedProtocolVersion
negotiatedProtocolVersion
serverCapabilities
clientCapabilities
authenticatedPrincipalType
tenantTestPartition
mcpMethod
originalToolName
responseLayer: HTTP / JSON_RPC / TOOL_RESULT
httpStatus
jsonRpcErrorCode
toolIsError
businessEffect
correlationId
durationMillis
```

Đây là **schema evidence do dự án tự định nghĩa**, không phải MCP protocol event chuẩn.

### Không ghi

- Raw Authorization/Bearer header, client secret, refresh token, raw JWT.
- Tên khách hàng, địa chỉ, email, dữ liệu đơn hàng thật.
- Toàn bộ private tool arguments hoặc resource content nếu không cần.
- Full `Mcp-Session-Id` khi không cần thiết.
- Stack trace chứa token/query SQL trên CI artifacts công khai.

**Chỉ giữ trace đã redact và có quyền truy cập.** Test thất bại vì token sai audience cần ghi mã lý do, không cần in nguyên token.

### Tránh test oracle dựa vào cùng một nguồn

Nếu cả response và audit đều được fake service dựng là `SUCCESS`, test có thể xanh dù DB không có ticket. Với tool ghi cần quan sát một nguồn độc lập: repository state, outbox row hoặc transaction record phù hợp.

## 24. Ma trận kiểm thử tích hợp MCP Server thật

Tập test dưới đây có thể chia thành nhiều class/suite. Với các case âm tính, **PASS nghĩa là từ chối đúng tầng, không rò dữ liệu và không tạo side effect sai**.

### Lifecycle và khởi tạo

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `BOOT-01` | Spring Boot chạy RANDOM_PORT | Port lớn hơn 0, HTTP listener thật |
| `BOOT-02` | Spring AI MCP Server Starter được enable | SDK Client initialize thành công |
| `BOOT-03` | MCP Server name/version được cấu hình | `serverInfo` phù hợp |
| `BOOT-04` | Version hai đầu tương thích | Negotiated protocol version rõ |
| `BOOT-05` | Version không tương thích | Từ chối/đàm phán theo spec, không giả tương thích |
| `BOOT-06` | Restart Server hoặc refresh context | Client cũ xử lý session/lifecycle đúng |
| `BOOT-07` | Test đóng Client | Không rò socket/listener |
| `BOOT-08` | Khởi tạo hai Client đồng thời | Session/IDs không bị nhầm |

### Tool contract và dữ liệu

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `TOOL-01` | `tools/list` | Có `lookup_order_status` |
| `TOOL-02` | Input schema | Có `orderId` đúng kiểu/required |
| `TOOL-03` | `tools/call(A-1001)` | `IN_TRANSIT` và handler count +1 |
| `TOOL-04` | `tools/call(A-1002)` | `DELIVERED` |
| `TOOL-05` | Tool không tồn tại | Lỗi MCP/SDK đúng contract |
| `TOOL-06` | Thiếu `orderId` | Lỗi validation, không gọi handler sai |
| `TOOL-07` | `orderId` sai kiểu | Lỗi an toàn, không lộ exception |
| `TOOL-08` | Handler báo known error | `isError` đúng contract |
| `TOOL-09` | Handler ném unexpected exception | Không lộ stack/SQL/token |
| `TOOL-10` | Tool ghi được cho phép | Tạo đúng một ticket |
| `TOOL-11` | Tool ghi bị từ chối | Không tạo ticket |
| `TOOL-12` | Tool catalog thay đổi khi có `listChanged` | Client refresh inventory đúng |
| `TOOL-13` | Tool trùng tên khi có nhiều Servers | Không định tuyến nhầm |

### Transport HTTP

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `HTTP-01` | POST tới endpoint thật | JSON-RPC response/SSE hợp lệ |
| `HTTP-02` | POST sai endpoint | HTTP 404/routing failure |
| `HTTP-03` | Header Accept/Content-Type sai | Lỗi content negotiation đúng |
| `HTTP-04` | SSE response | Client parse event và result đúng |
| `HTTP-05` | GET SSE khi hỗ trợ | Stream được bảo vệ và nhận notification |
| `HTTP-06` | GET không hỗ trợ | Từ chối đúng contract |
| `HTTP-07` | Session header khi Server stateful | Session hợp lệ; sai session từ chối |
| `HTTP-08` | Stateless Server | Không ép bắt buộc session ID |
| `HTTP-09` | Gateway buffer/timeout | Phát hiện lỗi transport/latency |
| `HTTP-10` | Proxy rewrite path | Client vẫn tới endpoint chính xác |
| `HTTP-11` | TLS hostname/certificate không hợp lệ | Client từ chối kết nối |
| `HTTP-12` | Request/response vượt limit | Có giới hạn, không resource exhaustion |

### Authentication và phân quyền

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `AUTH-01` | HTTP thiếu Bearer | 401, handler không chạy |
| `AUTH-02` | JWT sai issuer/audience/signature | Bị từ chối |
| `AUTH-03` | JWT hết hạn | Bị từ chối |
| `AUTH-04` | Có `orders:read` cùng tenant | Trả đúng status |
| `AUTH-05` | Thiếu `orders:read` | DENY, không lộ status |
| `AUTH-06` | Có scope nhưng sai tenant | DENY, không lộ dữ liệu |
| `AUTH-07` | Model gửi `tenantId` giả | Không nâng quyền |
| `AUTH-08` | Tool ẩn nhưng gọi trực tiếp | Server vẫn kiểm tra quyền |
| `AUTH-09` | Service principal không có user identity | Không tự gán quyền user |
| `AUTH-10` | Tool ghi thiếu approval | Không tạo ticket |
| `AUTH-11` | Đổi principal giữa hai connections | Không rò auth/session |
| `AUTH-12` | Resource/prompt nhúng dữ liệu tenant khác | Không lộ khi tính năng được cung cấp |

### Lỗi, resilience và cleanup

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `ERR-01` | JSON-RPC method lạ | JSON-RPC error, không tool result giả |
| `ERR-02` | HTTP 401/403 | Phân biệt auth và tool error |
| `ERR-03` | Tool `isError=true` | Client đọc đúng outcome |
| `ERR-04` | Backend đọc timeout | Lỗi an toàn, có deadline |
| `ERR-05` | Backend ghi timeout trước commit | Không claim committed |
| `ERR-06` | Backend commit rồi mất response | Client UNKNOWN, reconcile đúng |
| `ERR-07` | Retry cùng idempotency key | Chỉ một side effect |
| `ERR-08` | Client disconnect giữa tool call | Cleanup và policy hủy rõ |
| `ERR-09` | Server shutdown giữa request | Client nhận transport failure |
| `ERR-10` | Progress notification đến trễ | Không đổi terminal state |
| `ERR-11` | Cancellation đến sau commit | Không tuyên bố rollback |
| `ERR-12` | Concurrent tool calls | Không trộn request IDs/results |
| `ERR-13` | Audit sink tạm unavailable | Hành vi theo chính sách, không che commit |
| `ERR-14` | Test fixture không được reset | Suite phát hiện data pollution |
| `ERR-15` | Client close gọi nhiều lần | Cleanup idempotent hoặc theo contract |
| `ERR-16` | SDK version thay đổi | Contract test phát hiện regression |

### Spring AI và feature mở rộng

| ID | Tình huống | Oracle |
| --- | --- | --- |
| `AI-01` | MCP tools thành `ToolCallbackProvider` | Names/schema đúng |
| `AI-02` | Provider gắn vào `ChatClient` | Model request thấy callbacks đúng |
| `AI-03` | Model tool call qua Client thật | MCP Server handler thực thi |
| `AI-04` | Tool error qua ChatClient | Không bịa kết quả nghiệp vụ |
| `AI-05` | Resources/prompts được hỗ trợ | List/read/get qua MCP Client thành công |
| `AI-06` | Prompt role mapping | Messages đúng role/order |
| `AI-07` | Nhiều MCP Servers | Không lẫn tool identity/credential |
| `AI-08` | Optional progress/cancel nếu bắt buộc | End-to-end capability thật hoặc báo UNSUPPORTED |

**Đừng gán PASS cho test chưa chạy.** Với tính năng tùy chọn mà product không yêu cầu và Server không công bố, ghi N/A/UNSUPPORTED có lý do; nếu product bắt buộc nhưng SDK thiếu API, ghi blocker/gap rõ ràng.

## 25. Chạy suite trong CI và chống flaky

### Phân nhóm theo tốc độ

| Nhóm | Chạy khi nào | Ưu tiên |
| --- | --- | --- |
| Unit/domain policy | Mỗi commit | Rất cao |
| MCP Server HTTP smoke | Mỗi PR | Cao |
| MCP contract matrix | Mỗi PR hoặc build chính | Cao |
| Security integration | Mỗi PR với fixture auth | Rất cao |
| STDIO subprocess | Mỗi PR khi sản phẩm hỗ trợ | Cao |
| Proxy/TLS/SSE fault injection | Theo pipeline integration/nigthly khi tốn tài nguyên | Cao với production HTTP |
| Model-provider E2E | Theo release hoặc khi thay model/provider | Tùy rủi ro |

### Những nguyên nhân flaky thường gặp

- Hardcode port `8080` và xung đột CI.
- Dùng `Thread.sleep` thay readiness/deadline.
- Test case dùng chung mutable singleton và chạy song song.
- SDK Client tạo trước khi Spring context mở port.
- Test mong luôn nhận JSON body dù Server chọn SSE.
- Test phụ thuộc thứ tự tên tool hoặc key order của JSON.
- Server stateful nhưng test quên session header/initialized lifecycle.
- Request có token hết hạn do dùng giờ hệ thống thay fake clock.
- Model remote thay đổi tool selection hoặc latency.
- Test quên close transport/process, khiến test sau có connection cũ.
- Test chỉ assert lời đáp model mà không quan sát tool call.

### Chính sách timeout

Thiết lập timeout **ở nhiều tầng có chủ đích**:

```text
JUnit test deadline:
MCP SDK Client request timeout:
HTTP client connect/read timeout:
Spring server business operation deadline:
Downstream DB/HTTP timeout:
Grace period for cancellation/cleanup:
```

Không dùng các timeout xung đột làm lỗi giả. Ví dụ JUnit timeout ngắn hơn thời gian container startup khiến test fail trước khi có thể chẩn đoán Server.

### Retrying test failures?

Không nên tự động rerun toàn bộ test thất bại cho tới khi xanh mà không lưu nguyên nhân. Với test flaky do transport, retry có thể hữu ích cho chẩn đoán nhưng cần lưu **attempt count và failure trace**, và đặc biệt **không retry tool ghi ngoài idempotency policy**.

## 26. Bài thực hành có thứ tự

### Bước 1 — Tạo ứng dụng Spring Boot MCP Server

Chọn Starter phù hợp release, bật Streamable HTTP, cấu hình endpoint thực. Đăng ký `OrderTools` với `ToolCallbackProvider`. Test khởi tạo context trên RANDOM_PORT.

### Bước 2 — Tạo fake backend xác định

Dùng `OrderState` với `A-1001=IN_TRANSIT`, `A-1002=DELIVERED`, counter invocation và ticket count. Không dùng dữ liệu production; khi thêm security, phải dùng backend có kiểm tra tenant.

### Bước 3 — Tạo MCP SDK Client ở random port

Trong `@BeforeEach`, dùng version-specific Streamable HTTP transport builder trỏ `127.0.0.1` và port thực. Đặt request timeout. Tạo MCP Client thật và gọi `initialize` theo SDK.

### Bước 4 — Assert tool catalog

Gọi `tools/list`, kiểm tra tool names và input schema. Kiểm tra `lookup_order_status` tồn tại thật, không dựa vào số bean `ToolCallbackProvider`.

### Bước 5 — Assert tool thực thi

Gọi `tools/call(lookup_order_status, {orderId:"A-1001"})`. Kiểm tra `isError`, text content, counter tăng đúng một và không có side effect ticket.

### Bước 6 — Assert negative cases

Gọi tool name sai, thiếu required input, làm handler phát lỗi domain. Kiểm tra response đúng lớp JSON-RPC/tool, không lộ exception. Với HTTP route test, gửi request thiếu Bearer nếu endpoint đã bật auth.

### Bước 7 — Bổ sung security

Dùng test issuer/JWKS hoặc introspection mock, thử principal được phép, thiếu scope, sai tenant, token sai audience. Kiểm tra Server authorization **thật**, không chỉ tool filter phía ChatClient.

### Bước 8 — Bổ sung fault injection

Dùng backend barrier để mô phỏng timeout, lỗi trước/sau commit, Server restart, HTTP SSE disconnect hoặc STDIO EOF tùy sản phẩm. Đánh giá trạng thái business effect và cleanup.

### Bước 9 — Bổ sung ChatClient integration

Khi MCP contract pass, đăng ký MCP callbacks cho `ChatClient` theo release. Dùng model test xác định để sinh một tool call; kiểm tra callback đã gọi MCP Server thật và kết quả/exception đúng.

### Bước 10 — Nghiệm thu và lưu bằng chứng

Tổng hợp nhóm `BOOT`, `TOOL`, `HTTP`, `AUTH`, `ERR`, `AI`. Lưu report có version, transport, endpoint, status từng case, request/response redact, side effect và remaining gaps.

## 27. Mẫu báo cáo nghiệm thu

```markdown
# Spring Boot Real MCP Server Integration Test — Acceptance

Environment:
- Spring Boot version:
- Spring AI BOM / MCP Server Starter:
- MCP Java SDK resolved version:
- Negotiated protocolVersion:
- Server application build:
- HTTP programming model (MVC/WebFlux):
- Transport and path:
- Random port verified:
- Auth mode and test issuer:
- ChatClient/ToolCallback version:

Real components:
- SpringBootTest(webEnvironment=RANDOM_PORT):
- Spring AI MCP Server auto-configuration:
- Real MCP SDK Client:
- Successful initialize:
- tools/list:
- tools/call:
- Tool handler invocation evidence:
- Client/transport close:

| Test group | IDs | PASS/FAIL/BLOCKED/N/A | Evidence |
| --- | --- | --- | --- |
| Boot/lifecycle | BOOT-01..BOOT-08 | | |
| Tool contract | TOOL-01..TOOL-13 | | |
| HTTP transport | HTTP-01..HTTP-12 | | |
| Authentication/authorization | AUTH-01..AUTH-12 | | |
| Error/resilience | ERR-01..ERR-16 | | |
| Spring AI integration | AI-01..AI-08 | | |

Security assertions:
- Missing/wrong-audience bearer rejected:
- Tool-level scope + tenant checks:
- Unauthorized side effects absent:
- No token/stack/PII in public error:

Failure scenarios:
- Server startup/shutdown:
- Wrong endpoint:
- Schema validation:
- Transport timeout:
- Commit-before-response-loss:
- Reconnect/session change:
- Concurrency and cleanup:

Evidence:
- initialize request/response (redacted):
- negotiated version + capability snapshot:
- tools/list schema:
- tools/call success and error results:
- handler counter/database effect:
- HTTP status/SSE traces:
- ChatClient -> MCP tool trace:
- Open issues/compatibility gaps:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** có **bằng chứng chạy MCP Server/transport thật** trong Spring Boot, client thật đã initialize và gọi được tool, catalog/schema và result đúng; các lỗi âm tính an toàn, quyền được enforce ở Server khi có yêu cầu security, cleanup không rò và không có side effect không xác định bị che giấu. Những code skeleton chưa nối SDK thực không thể được tính là test đã chạy.

## 28. Các lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Mock `McpServer` rồi nói integration pass | Không kiểm tra protocol/transport | Dùng MCP SDK Client và Server thật |
| Chỉ gọi `OrderTools.lookupOrderStatus()` | Bỏ registration/JSON-RPC | Kiểm tra `tools/list` và `tools/call` |
| Dùng `@SpringBootTest(MOCK)` nhưng tuyên bố HTTP thật | Không có socket server | Dùng `RANDOM_PORT` |
| Hardcode `localhost:8080` | Port conflict/nhầm process | Inject `@LocalServerPort` |
| Gọi Client trước context readiness | Connection refused ngẫu nhiên | Khởi tạo sau khi port sẵn sàng |
| Trộn Streamable HTTP và legacy SSE | Sai endpoint/handshake | Chốt transport/version |
| Bỏ `initialize` nhưng tools/call vẫn chạy “tình cờ” | Sai lifecycle | Hoàn tất MCP handshake |
| Chỉ assert HTTP `200` | Có thể `isError=true` | Assert MCP typed result |
| Parse SSE như JSON | Parser failure | Dùng MCP SDK transport |
| Nhận error text là result thành công | Không kiểm tra `isError` | Test error contract trên wire |
| Chỉ test số lượng tools | Sai tên/schema vẫn pass | Assert names và schema |
| Tool mô tả “có quyền” nhưng handler không kiểm tra | Data leak/side effect | Server-side authz |
| MockMvc JWT coi như kiểm JWT thật | Bỏ signature/audience validator | Token/decoder integration tests |
| Dùng tenant từ arguments | Model có thể giả quyền | Authenticated principal + tenant ACL |
| Test write chỉ assert response | Commit sai/duplicate không phát hiện | Assert DB/outbox effect |
| Timeout coi là rollback | Backend có thể đã commit | Unknown/reconcile |
| Dùng `Thread.sleep` để tạo race | Test flaky | Latch/fake clock/fault injection |
| Dùng chung singleton counters chạy song song | Count bị thay giữa tests | Isolation/reset có kiểm soát |
| Không đóng Client/transport | Rò connection/socket | `@AfterEach` cleanup |
| Ghi token/PII trong CI log | Lộ credential | Redaction/test credentials |
| `ChatClient` trả lời đúng thì coi tool đã chạy | Model có thể tự suy | Trace callback + Server |
| Chỉ chạy HTTP nhưng kết luận STDIO pass | Không kiểm tra process framing | Subprocess suite riêng |
| Copy builder của MCP SDK release khác | Compile/runtime fail | Khóa version, điều chỉnh API và test |
| Chưa có SDK calls nhưng assert bean không null | Chưa chứng minh integration | Bắt buộc initialize/list/call thật |

## 29. Câu hỏi tự kiểm tra

1. Vì sao một unit test gọi `OrderTools` trực tiếp chưa chứng minh MCP Server hoạt động?
2. `@SpringBootTest(RANDOM_PORT)` khác `@SpringBootTest(MOCK)` ở điểm quan trọng nào?
3. Khi nào được dùng fake repository mà vẫn gọi là MCP Server integration test?
4. Vì sao test cần dùng **MCP Java SDK Client thật** thay vì mock client?
5. Test phải xác minh gì trong `initialize` và negotiated protocol version?
6. Tại sao chỉ assert `tools/list` có hai tool vẫn chưa đủ?
7. Khi gọi `tools/call` thành công, cần assert những gì ngoài text output?
8. Nếu HTTP response `200` có `CallToolResult.isError=true`, test kết luận ra sao?
9. Vì sao SSE framing không thể luôn được parse như một JSON body?
10. Khi Starter không tự đăng ký bean `ToolCallbackProvider`, cần kiểm tra yếu tố nào?
11. Vì sao mock `jwt()` của Spring Security Test không chứng minh token signature/audience hợp lệ?
12. Một HTTP Server dùng `Mcp-Session-Id` đã được cấp có thể bỏ qua Bearer auth trên request sau không?
13. Khi Client A và B dùng cùng JSON-RPC `id`, Server cần phân biệt thế nào?
14. Nếu Client mất response sau khi Server commit ticket, có thể coi công việc thất bại hoàn toàn không?
15. Có cách nào kiểm tra side effect thực mà không chỉ dựa vào response hoặc audit event?
16. Trong STDIO, vì sao stdout phải dành riêng cho JSON-RPC?
17. Vì sao `Thread.sleep` thường làm integration test dễ flaky?
18. Tại sao không nên dùng một singleton counter chia sẻ giữa tests chạy song song?
19. Nếu `ChatClient` đưa ra câu trả lời hợp lý, làm sao chứng minh MCP tool đã được gọi?
20. Khi Server chỉ hỗ trợ tools nhưng chưa hỗ trợ resources/prompts, kết quả test nên được phân loại thế nào?
21. Phải dọn những thành phần nào khi kết thúc test?
22. Mỗi test cần lưu những evidence gì để phân biệt lỗi protocol, transport và nghiệp vụ?
23. Vì sao không được công bố token thật trong CI artifacts?
24. Tại sao test skeleton chưa có `client.initialize()` thực không thể được coi là PASS?
25. Khi đổi Spring AI hoặc MCP Java SDK version, nên chạy lại những nhóm regression nào?

**Ghi nhớ:** kiểm thử tích hợp **MCP Server thật** trong Spring Boot phải có **`@SpringBootTest(RANDOM_PORT)` + Spring AI MCP Server/transport thật + MCP SDK Client thật + MCP initialization/tool call thật**. Chỉ sau đó mới có thể assert catalog/schema, kết quả nghiệp vụ, lỗi, quyền và cleanup. Fake backend có thể giúp suite ổn định, nhưng mock MCP Server/Client không thay việc kiểm tra JSON-RPC trên đường truyền. Hãy chốt version, test từng tầng và đối chiếu side effects; với `ChatClient`, phải theo dấu model tool call đến handler thực thay vì tin câu trả lời của model là bằng chứng.
