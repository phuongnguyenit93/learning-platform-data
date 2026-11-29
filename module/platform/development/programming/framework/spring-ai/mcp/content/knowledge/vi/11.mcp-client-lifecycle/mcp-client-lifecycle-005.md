# Inject McpSyncClient hoặc McpAsyncClient theo cấu hình thống nhất

## Bối cảnh và mục tiêu

Trong **Spring AI MCP**, một ứng dụng AI có thể kết nối nhiều **MCP Server** để khám phá và gọi **tools**, đọc **resources** hoặc lấy **prompts** qua hợp đồng thống nhất. Phía client có hai API quan trọng của MCP Java SDK: **`McpSyncClient`** (lời gọi đồng bộ) và **`McpAsyncClient`** (lời gọi bất đồng bộ). Với Spring Boot, cách triển khai dễ vận hành nhất thường là **để MCP Client starter tạo và quản lý các client**, rồi inject chúng vào tầng ứng dụng thay vì mỗi service tự tạo transport, handshake và tiến trình con.

Chương **Xây dựng MCP Client và quản lý vòng đời** giải thích kiến trúc client từ khởi tạo đến shutdown. Bài học này tập trung vào việc **inject `McpSyncClient` hoặc `McpAsyncClient` theo cấu hình thống nhất**, từ đó chuyển đổi mô hình thực thi mà không hard-code thông tin kết nối vào business logic.

Sau bài học, bạn có thể:

1. Phân biệt **SYNC/ASYNC API** với **STDIO/Streamable HTTP transport**.
2. Cấu hình kết nối trong `spring.ai.mcp.client.*` và lựa chọn `type` theo execution model.
3. Inject một hoặc nhiều `McpSyncClient`/`McpAsyncClient`, xử lý khác biệt bean registration giữa các phiên bản.
4. Gọi `tools/list`, `tools/call`, kiểm tra schema và phân loại lỗi.
5. Thiết kế initialize, readiness, timeout, reconnect và shutdown với ownership rõ.
6. Tích hợp MCP tool callbacks vào `ChatClient`, đồng thời giữ kiểm soát quyền trên server.
7. Kiểm thử lỗi cấu hình, transport, lifecycle, concurrency và lỗi tool.

> **Lưu ý phiên bản:** Spring AI, Spring Boot và MCP Java SDK phát triển độc lập. Artifact, property, constructor `CallToolRequest`, phương thức và **cách starter expose Spring beans** có thể khác giữa các phiên bản. Các ví dụ dưới đây minh họa họ cấu hình `spring.ai.mcp.client.*` và API thông dụng; trước khi áp dụng, khóa Spring AI BOM, chọn starter thích hợp và kiểm tra tài liệu/bean graph của **đúng phiên bản**. Trong một số bản, starter công bố các client riêng lẻ; bản khác có thể expose một bean `List<McpSyncClient>` hoặc `List<McpAsyncClient>`. Đừng giả định mọi kiểu injection đều hoạt động ở mọi release.

## 1. Ba quyết định độc lập: transport, API và web stack

Một nhầm lẫn phổ biến là “ASYNC đồng nghĩa WebFlux” hoặc “Streamable HTTP chỉ dành cho `McpAsyncClient`”. Đây là ba trục lựa chọn khác nhau:

| Trục | Các phương án | Quyết định điều gì? |
| --- | --- | --- |
| **Transport MCP** | STDIO, Streamable HTTP; HTTP+SSE đời cũ khi cần tương thích | JSON-RPC đi qua pipes hay kết nối mạng? |
| **MCP Client API** | `McpSyncClient`, `McpAsyncClient` | Java nhận kết quả đồng bộ hay qua mô hình async/reactive? |
| **Ứng dụng Spring** | CLI/batch, WebMVC, WebFlux | Tầng ứng dụng tiếp nhận request và chờ I/O ra sao? |

Một ứng dụng **WebMVC** có thể gọi server **Streamable HTTP** qua `McpSyncClient`. Một ứng dụng **WebFlux** có thể dùng cùng server đó qua `McpAsyncClient`. Một batch job không có HTTP server vẫn có thể dùng `McpSyncClient` qua **STDIO**.

~~~mermaid
flowchart LR
    App["Spring Boot / ChatClient"] --> Type{"MCP Client API"}
    Type --> Sync["McpSyncClient"]
    Type --> Async["McpAsyncClient"]
    Sync --> Transport{"MCP transport"}
    Async --> Transport
    Transport -->|"STDIO"| Process["MCP Server process"]
    Transport -->|"Streamable HTTP"| Http["MCP Server HTTP"]
~~~

**Quy tắc:** `spring.ai.mcp.client.type` quyết định dạng client trong các bản starter hỗ trợ property này; cấu hình `stdio` hoặc `streamable-http` xác định kênh kết nối. Đổi `type` không tự thay URL, command hoặc làm các SDK blocking trở thành non-blocking.

## 2. Spring AI MCP Client starter làm gì?

Một MCP Client có vòng đời lâu hơn một lời gọi tool. Khi ứng dụng Spring Boot khởi động, auto-configuration thường:

1. Bind cấu hình `spring.ai.mcp.client.*` từ YAML, profile và environment.
2. Đọc danh sách connections và tạo transport phù hợp cho từng connection.
3. Tạo client với kiểu `SYNC` hoặc `ASYNC` đã chọn.
4. Thực hiện hoặc điều phối **`initialize`**, thương lượng phiên bản và capabilities theo contract của starter.
5. Công bố client instance/collection cho Spring Dependency Injection (DI).
6. Quản lý việc đóng những transport/clients do starter sở hữu khi application context dừng.

~~~mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Auto as MCP Client auto-configuration
    participant Server as MCP Server
    participant Service as Service đã inject client
    Boot->>Auto: Đọc client type + connections
    Auto->>Server: initialize (theo starter/version)
    Server-->>Auto: protocolVersion + capabilities
    Auto-->>Boot: Spring beans cho MCP Client
    Boot->>Service: Dependency injection
    Service->>Server: tools/list, tools/call
    Server-->>Service: Kết quả hoặc lỗi
    Boot->>Auto: Shutdown context
    Auto->>Server: Dọn kết nối/tiến trình thuộc quyền sở hữu
~~~

**Không tự gọi `initialize()` lần thứ hai theo thói quen** nếu Spring AI starter đã khởi tạo client. Ngược lại, một bean client có mặt trong context **không bảo đảm server còn sống mãi**; HTTP session có thể hết hạn, tiến trình STDIO có thể thoát và token có thể mất quyền.

| Trạng thái | Điều đã xác minh | Điều chưa bảo đảm |
| --- | --- | --- |
| Inject client thành công | Bean wiring đúng | Transport/server hoạt động |
| `initialize` thành công | Đã thương lượng protocol/capabilities | Mọi tool luôn callable |
| `tools/list` thành công | Catalog tại thời điểm lấy | Tác vụ nghiệp vụ sẽ thành công |
| `tools/call` trả kết quả | Một lời gọi đã được xử lý | Lời gọi sau không lỗi |
| Context shutdown | Ứng dụng đang dừng | Tác vụ có side effect đã rollback |

## 3. Dependency và cấu hình chung

Trong họ Spring AI MCP Client, starter thông dụng là:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

Đây là dependency trong Maven POM đã quản lý Spring AI BOM, **không phải POM hoàn chỉnh**. Một số nhánh Spring AI còn có `spring-ai-starter-mcp-client-webflux` để hỗ trợ transport/reactive stack; lựa chọn dựa trên phiên bản, transport và môi trường ứng dụng. Không thêm cả hai starter nếu chưa hiểu các auto-configurations sẽ được kích hoạt.

### 3.1. Một điểm cấu hình cho thông số chung

`application.yml`:

~~~yaml
spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp
        version: 1.0.0
        type: SYNC
        request-timeout: 30s
~~~

Đây là bộ property minh họa thường gặp; xác nhận chúng tồn tại và có semantics tương ứng trong bản Spring AI đang dùng. `name` và `version` là metadata của client, **không phải** `protocolVersion` của MCP.

Muốn dùng API bất đồng bộ ở một deployment khác, đặt:

~~~yaml
spring:
  ai:
    mcp:
      client:
        type: ASYNC
~~~

Nên khai `type` tường minh thay vì phụ thuộc default khó kiểm soát. Trong cấu hình starter thường gặp, `type` là **lựa chọn chung** cho các connections thuộc auto-configuration đó: không đặt `type: SYNC` rồi chờ có cả `McpAsyncClient`.

### 3.2. Connection qua STDIO

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            calculator:
              command: java
              args:
                - -jar
                - /opt/mcp/calculator-mcp.jar
~~~

`calculator` là **tên kết nối logic trong cấu hình**, không phải tên tool hoặc mặc nhiên là tên bean Java. Khi tạo kết nối, client có thể khởi chạy JAR như tiến trình con; path là minh họa và phải thay bằng JAR thực đã build.

Với STDIO:

- Chỉ dùng stdout của server cho thông điệp giao thức; đẩy log và banner ra stderr hoặc tắt banner.
- Không tạo tiến trình mới cho mỗi tool call.
- Không đặt secret vào command arguments nếu tránh được; dùng environment/secret management.
- Quản lý working directory, runtime và quyền OS của child process.
- Đảm bảo shutdown dọn pipes, threads và tiến trình con theo API/starter được hỗ trợ.

### 3.3. Connection qua Streamable HTTP

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            catalog:
              url: ${MCP_CATALOG_URL}
~~~

`MCP_CATALOG_URL` là biến môi trường cần cung cấp khi chạy (ví dụ HTTPS endpoint thực tế của server). Một số phiên bản starter nhận base URL, số khác cần full endpoint hoặc có cách cấu hình path riêng; phải đối chiếu tài liệu. **Không coi URL trang chủ Spring Boot là MCP endpoint**.

Trong production, dùng TLS, auth headers qua cơ chế starter hỗ trợ, timeout, connection pool và kiểm soát phiên. Đừng nhúng bearer token vào URI. Nếu dùng SDK đời cũ hỗ trợ HTTP+SSE, không tự đổi tên cấu hình thành `streamable-http` nếu transport đó chưa có.

### 3.4. Tách lựa chọn client type khỏi cấu hình connection

Một cách tổ chức theo profile:

~~~text
application.yml              -> name, version, timeout, connections
application-mcp-sync.yml     -> spring.ai.mcp.client.type: SYNC
application-mcp-async.yml    -> spring.ai.mcp.client.type: ASYNC
~~~

Đây là **cách phân tách cấu hình đề xuất**, không phải danh sách file cần tạo cho bài này. Chạy một profile phù hợp với stack, ví dụ `spring.profiles.active=mcp-sync`. Không kích hoạt cả hai profile có cùng property trái nhau rồi suy rằng Spring tự tạo hai loại clients song song.

## 4. Inject `McpSyncClient` bằng Dependency Injection

Khi cấu hình chọn `type: SYNC` và Spring AI starter đã expose các sync client beans, service có thể inject danh sách:

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class SyncMcpToolService {

    private final List<McpSyncClient> clients;

    public SyncMcpToolService(List<McpSyncClient> clients) {
        this.clients = List.copyOf(clients);
    }

    public McpSchema.ListToolsResult listTools() {
        return requireOneClient().listTools();
    }

    public McpSchema.CallToolResult calculateBoxes(
            int itemCount, int itemsPerBox) {
        var request = new McpSchema.CallToolRequest(
                "calculate_boxes",
                Map.of("itemCount", itemCount,
                       "itemsPerBox", itemsPerBox));
        return requireOneClient().callTool(request);
    }

    private McpSyncClient requireOneClient() {
        if (clients.size() != 1) {
            throw new IllegalStateException(
                "Demo này yêu cầu đúng một MCP client");
        }
        return clients.get(0);
    }
}
~~~

Các import, chữ ký `listTools()`, `callTool()` và constructor `McpSchema.CallToolRequest` minh họa API MCP Java SDK thường gặp. **Bản SDK khác có thể dùng builder hoặc kiểu kết quả khác**; phải kiểm tra dependency thực. Ví dụ cũng giả định từng `McpSyncClient` được Spring expose theo type để tạo danh sách injection.

**Lưu ý wiring:** Nếu Spring AI starter của bạn expose một **bean dạng `List<McpSyncClient>` duy nhất**, thay vì tạo từng bean `McpSyncClient`, cần dùng chính kiểu bean/hợp đồng injection được tài liệu release mô tả. Constructor `List<McpSyncClient>` trong Spring không bảo đảm hoạt động giống nhau với cả hai cách đăng ký. Nếu không có dependency phù hợp, Spring có thể fail ngay lúc startup trước khi `requireOneClient()` được gọi.

### 4.1. Một client riêng lẻ có thể inject trực tiếp không?

~~~java
public OrderGateway(McpSyncClient client) {
    this.client = client;
}
~~~

Chỉ dùng kiểu này khi ApplicationContext có **đúng một bean `McpSyncClient`** hoặc một bean có `@Qualifier`/`@Primary` được đăng ký rõ. Nếu có nhiều client beans cùng type, Spring có thể báo `NoUniqueBeanDefinitionException`. Không suy rằng key `calculator` trong YAML chính là tên bean để viết `@Qualifier("calculator")` khi starter không bảo đảm điều đó.

### 4.2. Tại sao không tạo client cho mỗi HTTP request?

Một cách không nên làm:

~~~text
Mỗi request:
    spawn MCP Server process
    -> tạo transport
    -> initialize
    -> tools/call
    -> close
~~~

Nó làm tăng số process/connections, chi phí handshake và nguy cơ leak. Với client auto-configured, hãy để Spring quản lý instance và lifecycle ở phạm vi ứng dụng; service chỉ nhận dependency và gọi trong giới hạn concurrency hợp lý.

## 5. Inject `McpAsyncClient` trong pipeline bất đồng bộ

Khi chọn `type: ASYNC`, service có thể inject `McpAsyncClient`. Những phiên bản SDK dùng Reactor thường trả `Mono` cho lời gọi một kết quả:

~~~java
import io.modelcontextprotocol.client.McpAsyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class AsyncMcpToolService {

    private final List<McpAsyncClient> clients;

    public AsyncMcpToolService(List<McpAsyncClient> clients) {
        this.clients = List.copyOf(clients);
    }

    public Mono<McpSchema.ListToolsResult> listTools() {
        return Mono.defer(() -> requireOneClient().listTools())
                .timeout(Duration.ofSeconds(15));
    }

    public Mono<McpSchema.CallToolResult> calculateBoxes(
            int itemCount, int itemsPerBox) {
        var request = new McpSchema.CallToolRequest(
                "calculate_boxes",
                Map.of("itemCount", itemCount,
                       "itemsPerBox", itemsPerBox));

        return Mono.defer(() -> requireOneClient().callTool(request))
                .timeout(Duration.ofSeconds(30));
    }

    private McpAsyncClient requireOneClient() {
        if (clients.size() != 1) {
            throw new IllegalStateException(
                "Demo này yêu cầu đúng một MCP Async client");
        }
        return clients.get(0);
    }
}
~~~

**Giả định:** MCP Java SDK của dự án trả `Mono<McpSchema.ListToolsResult>` và `Mono<McpSchema.CallToolResult>`, và starter expose async clients cho injection. `timeout()` là một deadline ở tầng ứng dụng, bên cạnh `request-timeout`/timeout của transport. Cần thiết kế để các deadline không mâu thuẫn và thông báo trạng thái chính xác.

### 5.1. Tránh `block()` trên WebFlux event loop

~~~java
// Anti-pattern nếu đang chạy trên WebFlux event loop:
// McpSchema.CallToolResult result = asyncClient.callTool(request).block();
~~~

`block()` biến một pipeline async thành chờ đồng bộ, có thể nghẽn event loop hoặc bị Reactor từ chối ở thread không hỗ trợ blocking. Nếu phần lớn code của bạn imperative và đang dùng JDBC/SDK blocking, **SYNC client** có thể đơn giản và dễ vận hành hơn. Nếu đã chọn WebFlux/reactive end-to-end, giữ publisher xuyên suốt và tránh subscriber tự quản lý không cần thiết.

### 5.2. Không nhầm concurrency với năng lực vô hạn

`Mono` không làm tăng quota của server, pool database hay giới hạn của downstream. Khi nhiều MCP calls được thực thi đồng thời, cần bulkhead/concurrency limit, timeout, rate limiting và chiến lược retry dựa trên tính chất nghiệp vụ. `McpAsyncClient` không khiến tool CPU-bound nhanh hơn và cancellation không chứng minh side effect ở server đã rollback.

## 6. Chọn bean theo `spring.ai.mcp.client.type`

Trong một codebase chứa cả adapter SYNC và ASYNC, có thể dùng điều kiện của Spring Boot để chỉ tạo adapter phù hợp:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.McpAsyncClient;
import java.util.List;

@Configuration
class McpAdapterConfiguration {

    @Bean
    @ConditionalOnProperty(
            prefix = "spring.ai.mcp.client",
            name = "type",
            havingValue = "SYNC")
    SyncOrderAdapter syncAdapter(List<McpSyncClient> clients) {
        return new SyncOrderAdapter(clients);
    }

    @Bean
    @ConditionalOnProperty(
            prefix = "spring.ai.mcp.client",
            name = "type",
            havingValue = "ASYNC")
    AsyncOrderAdapter asyncAdapter(List<McpAsyncClient> clients) {
        return new AsyncOrderAdapter(clients);
    }
}
~~~

`SyncOrderAdapter` và `AsyncOrderAdapter` là các **class do dự án tự triển khai**; đoạn code minh họa bean selection chứ không phải ví dụ compile-ready với đầy đủ class definitions. Với cấu hình `type` rõ ràng, mỗi deployment chỉ cần adapter tương ứng; đừng để service bắt buộc inject sync adapter trong một app chỉ bật async profile.

### 6.1. Đặt một application boundary rõ ràng

Để không cho toàn bộ nghiệp vụ phụ thuộc trực tiếp MCP SDK:

~~~mermaid
flowchart TD
    Workflow["Business workflow"] --> UseCase["OrderLookup use case"]
    UseCase --> Port["Application port"]
    Port --> SyncAdapter["SyncOrderAdapter"]
    Port --> AsyncAdapter["AsyncOrderAdapter"]
    SyncAdapter --> SyncClient["McpSyncClient"]
    AsyncAdapter --> AsyncClient["McpAsyncClient"]
    Config["spring.ai.mcp.client.type"] --> SyncClient
    Config --> AsyncClient
~~~

Một interface đồng bộ và một interface async có thể cần **hai chữ ký trả kết quả khác nhau**; đừng dùng `Object` hay ép `Mono.block()` chỉ để giả vờ chúng giống nhau. Tầng điều phối nên chọn execution model chủ đạo hoặc định nghĩa adapter rõ tại boundary.

### 6.2. Nếu cần cả SYNC và ASYNC cùng lúc

`type` của auto-configuration có thể là lựa chọn chung. Nếu hệ thống thật sự cần hai kiểu, có các hướng:

- Chọn một MCP execution model chính rồi chuyển đổi có kiểm soát ở boundary.
- Dùng hai ứng dụng hoặc hai application contexts có config riêng.
- Tạo client factories bằng SDK trực tiếp cho nhánh đặc biệt; lúc này ứng dụng **tự sở hữu** initialize, transport, close và phải tránh double registration với starter.

Không suy rằng đặt hai đoạn YAML khác `type` sẽ làm starter tạo đủ cả hai loại client trong một context.

## 7. Nhiều connections: không route bằng thứ tự danh sách

Khi cấu hình có `calculator` và `catalog`, `clients.get(0)` không phải một chính sách routing an toàn. Thứ tự beans không được xem là khóa định danh business.

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            calculator:
              command: java
              args: ["-jar", "/opt/mcp/calculator-mcp.jar"]
        streamable-http:
          connections:
            catalog:
              url: ${MCP_CATALOG_URL}
~~~

**Connection key**, **serverInfo.name** và **Spring bean name** là ba giá trị có thể khác nhau. Server có thể tự công bố tên metadata; nó không bảo đảm trùng key YAML hoặc đủ làm bằng chứng định danh đáng tin.

Để route đúng:

1. Dùng connection registry/mapping có nguồn tin cậy của starter hoặc client factory theo phiên bản hỗ trợ.
2. Gắn mapping với logical ID của ứng dụng và server identity/endpoint đã cấu hình.
3. Kiểm capabilities và tên tool trước khi gọi; không tự chọn server khác nếu tool nhạy cảm không tồn tại.
4. Với nhiều servers có tool trùng tên như `search`, dùng naming/namespacing hoặc lọc catalog theo use case.
5. Cache tool metadata với khóa chứa **server identity + tool name**; tránh trộn kết quả các nguồn.

Nếu SDK/starter chỉ expose danh sách clients mà không có cách xác định mapping connection ID ổn định, **không dùng index cho production**. Cần tạo registry tường minh hoặc điều chỉnh kiến trúc để danh tính kết nối được bảo đảm.

## 8. Lifecycle: initialize, readiness, reconnect và shutdown

### 8.1. Initialize là một bước của protocol

Khi MCP Client kết nối, các bên thương lượng `protocolVersion` và `capabilities`. Request minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-assistant-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

Phiên bản `2025-06-18` là ví dụ, không phải giá trị bắt buộc của Spring AI. Client cần sử dụng phiên bản được thương lượng thực tế; một SDK đời cũ và một server đời mới có thể vẫn hoạt động nếu có tập tính năng chung. Sau response initialize, client gửi `notifications/initialized` theo lifecycle. Hãy để starter điều phối nếu starter là owner.

### 8.2. Readiness và fail-fast

Nếu MCP Server là dependency bắt buộc, readiness nên phản ánh khả năng kết nối và thực hiện method kiểm tra nhẹ với timeout. Nếu server chỉ cung cấp tính năng bổ sung, có thể phục vụ degraded mode với thông báo rõ. **Bean được inject không phải phép thử readiness**.

Tránh gọi `tools/list()` có network I/O trong mọi constructor hoặc `@PostConstruct` thiếu timeout: server chậm có thể khiến toàn ứng dụng treo khi dựng bean graph. Có thể dùng health indicator hoặc kiểm tra sau khi context ready, nhưng phải biết starter đã initialize xong.

### 8.3. Reconnect và trạng thái cũ

Mất HTTP session hoặc STDIO child process chết không có nghĩa mọi client version tự reconnect hoàn toàn. Khi có phiên kết nối mới:

- Thực hiện lại lifecycle theo SDK, không dùng session ID cũ.
- Làm mới tool/resource/prompt catalog khi cần.
- Phân biệt server đang offline với tool name không tồn tại.
- Dùng backoff/jitter và giới hạn retry; không tạo bão reconnect.
- Với tool ghi dữ liệu, xác minh outcome trước khi retry.

### 8.4. Ai đóng client?

**Nguyên tắc ownership:** component tạo và sở hữu tài nguyên thì chịu trách nhiệm đóng.

| Cách tạo client | Owner vòng đời | Cách xử lý |
| --- | --- | --- |
| MCP Client starter tạo | Spring container/starter | Inject và để starter cleanup theo contract |
| App tự gọi MCP client factory | Factory/ứng dụng | Tự initialize, close/dispose theo API phiên bản |
| Client chia sẻ giữa nhiều Spring services | Owner chung | Không đóng sau một tool call |
| STDIO transport tạo child process | Owner transport/client | Đóng pipes/process khi shutdown |

**Không đóng client auto-configured trong `finally` của từng lời gọi nghiệp vụ.** Cũng không đoán SDK luôn có `closeGracefully()` hay cùng một tên shutdown method ở mọi version; đối chiếu API đã chọn.

## 9. Timeout và retry trong lời gọi MCP

| Loại lỗi | Ví dụ | Chiến lược |
| --- | --- | --- |
| Transport startup | Lệnh `java` không tìm thấy; URL sai | Báo cấu hình/runtime, không retry vô hạn |
| Handshake | Protocol/capabilities không tương thích | Kiểm version và SDK |
| Tool input | `arguments` thiếu/sai kiểu | Validation, không retry cùng input |
| JSON-RPC error | Method `tools/list` không được hỗ trợ | Phân loại protocol, không coi là tool business error |
| Tool error | `tools/call` trả `isError: true` | Đọc result; không đánh đồng transport exception |
| Permission | Scope/tenant không hợp lệ | Từ chối, không nâng quyền tự động |
| Timeout/EOF | Server chậm hoặc mất kết nối | Đánh giá side effect trước khi retry |
| Rate limit | 429, queue đầy, quota downstream | Backoff/bulkhead và giới hạn concurrency |

### 9.1. Timeout nhiều tầng

Ví dụ deadline minh họa:

~~~text
Deadline UI/API tổng thể:      40s
Application MCP operation:     30s
MCP transport/request timeout: 25s
~~~

Không dùng các con số này như mặc định chung. Đặt deadline dựa trên SLO, p95/p99, khả năng hủy và trạng thái nghiệp vụ. Nếu client timeout, tool ghi ở server có thể đã hoàn tất nhưng response bị mất.

### 9.2. Retry theo semantics của tool

**Read-only:** có thể retry có giới hạn sau lỗi tạm thời nếu hệ thống cho phép.

**Create/update:** chỉ retry an toàn khi có idempotency key bền vững, kiểm trạng thái và quy tắc conflict.

**Refund/payment/email:** không retry mù khi kết quả không chắc chắn; cần reconciliation và audit.

**Invalid argument/forbidden:** không nên retry với cùng input.

Với `McpAsyncClient`, `retryWhen` được thêm toàn cục cho tất cả tool calls là anti-pattern nếu có side effect. Cần policy theo từng operation, không theo việc API trả `Mono`.

### 9.3. Giới hạn concurrency

Reactive stream không có nghĩa downstream vô hạn. Giới hạn in-flight calls, connection pool, queue length và token/model budget; theo dõi active requests, timeout, latency và saturation. Cancellation của một `Mono` không bảo đảm server rollback thao tác đã thực hiện.

## 10. Bảo mật khi dùng shared MCP clients

DI cung cấp dependency, **không tự cấp quyền truy cập dữ liệu**. Một Spring service được inject `McpSyncClient` không có nghĩa mọi người dùng được gọi tất cả tools qua connection đó.

Hai ranh giới cần bảo vệ:

1. **App → MCP Server:** kết nối mang service identity hoặc end-user token theo transport.
2. **User → App:** người dùng cuối có scope, role, tenant và quyền trên từng tài nguyên.

Nếu một shared client kết nối bằng service account, app/server vẫn phải có cơ chế trusted identity và kiểm quyền đúng request. Không tin tham số `tenantId`/`actorId` mà model tự đưa vào `tools/call`.

Với HTTP, cấu hình auth headers/TLS theo SDK và secret manager, không nhét bearer token vào URL. Với STDIO, xem xét quyền OS của child process, filesystem, working directory và môi trường. Với async/reactive, đảm bảo security context không bị thất lạc qua scheduler/dispatcher.

**Không cache kết quả riêng tư chỉ bằng tool name hoặc resource URI.** Trong multi-tenant, cache phải phân tách server, actor/tenant và quyền tương ứng nếu nội dung nhạy cảm.

## 11. MCP Client và ChatClient không phải một đối tượng

Trong Spring AI, có hai cách sử dụng MCP Client:

- **Direct API:** business workflow chủ động gọi `listTools()`, `callTool()`, đọc resource hoặc lấy prompt theo mục tiêu xác định.
- **Tool callback bridge:** MCP Client cung cấp tool definitions/callbacks cho `ChatClient`, để model có thể chọn tool và ứng dụng thực thi lời gọi theo điều kiện của framework.

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant Chat as ChatClient
    participant Model as LLM
    participant Bridge as MCP ToolCallbackProvider
    participant MCP as MCP Client
    participant Server as MCP Server
    User->>Chat: "Tính số thùng cho 23 món"
    Chat->>Model: Prompt + tool definitions
    Model-->>Chat: call calculate_boxes
    Chat->>Bridge: Invoke callback
    Bridge->>MCP: tools/call
    MCP->>Server: JSON-RPC request
    Server-->>MCP: CallToolResult
    MCP-->>Bridge: Tool content
    Bridge-->>Chat: Tool response
    Chat->>Model: Tool result
    Model-->>User: Câu trả lời
~~~

Một cấu hình Spring AI thường gặp khi MCP Client starter expose một `ToolCallbackProvider`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

Ví dụ giả định có **một callback provider thuộc MCP Client**. Nếu ApplicationContext chứa nhiều provider hoặc provider của server-side tools, dùng qualifier/aggregation hoặc adapter theo API thực. **`ToolCallbackProvider` không đồng nghĩa mọi resource/prompt MCP được tự đưa vào model.** Những nhóm dữ liệu đó có thể cần ứng dụng đọc và ánh xạ riêng.

Với `McpAsyncClient`, kiểm callback bridge/version có hỗ trợ async execution không; đừng tự chèn `block()` trên WebFlux event loop để ép kiểu.

## 12. Quan sát và chẩn đoán lifecycle

Một hệ thống có nhiều MCP connections cần log/metric đủ phân biệt:

- Connection ID/endpoint đã xác minh, transport và `SYNC`/`ASYNC`.
- `protocolVersion` và server capabilities khi initialize.
- MCP method `tools/list`, `tools/call`, `resources/read` hoặc `prompts/get`.
- Tên tool và outcome, nhưng không log raw payload có PII.
- Correlation ID, thời gian gọi, p50/p95/p99, in-flight calls, queue và lỗi.
- Số reconnect, lần timeout, session expired, client shutdown.
- Lỗi cấp transport, JSON-RPC, binding, permission và nghiệp vụ tách biệt.

Một `tools/call` có thể trả **JSON-RPC success nhưng `isError: true` ở kết quả tool**. Do đó “HTTP 200” hay “lời gọi method không throw exception” không đồng nghĩa tác vụ thành công về nghiệp vụ.

### 12.1. Bảng lỗi injection thường gặp

| Triệu chứng | Giả thuyết đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Không có `McpSyncClient` bean | `type: ASYNC`/starter chưa tạo bean/kết nối thiếu | Kiểm type, auto-config, bean contract |
| Không có `McpAsyncClient` bean | `type: SYNC` hoặc thiếu transport implementation | Chọn type và starter tương thích |
| `NoUniqueBeanDefinitionException` | Inject một client khi có nhiều beans | Collection/qualifier/registry đúng |
| `List<McpSyncClient>` trống | Không tạo connections hoặc expose bean kiểu khác | Kiểm binding và context |
| `java`/JAR không tìm thấy | STDIO command hoặc working directory sai | Kiểm Java runtime/đường dẫn |
| STDIO parse error | Server log/banner ra stdout | Chuyển log sang stderr |
| Connection refused | HTTP endpoint sai/server chưa chạy | Kiểm URL MCP thực |
| Initialize lỗi | Giao thức/transport không tương thích | Đối chiếu SDK và `protocolVersion` |
| `tools/list` trống | Server chưa đăng ký tools hoặc bị lọc | Kiểm server/tool provider |
| Tool gọi nhầm server | Dùng `clients.get(0)` không xác định | Routing theo server/connection ID |
| WebFlux chậm | Blocking SDK call/event loop | Async pipeline hoặc tách blocking |
| `Mono` không chạy | Không được subscribe/compose đúng | Trả publisher cho reactive boundary |
| Tool bị thực thi lặp | Retry sau timeout | Idempotency và trạng thái nghiệp vụ |
| ChatClient không thấy tools | Provider bridge thiếu/sai | Kiểm provider và model tool calling |
| Leak child process | Client tạo thủ công không close hoặc ownership sai | Quản lý vòng đời theo owner |

**Trình tự chẩn đoán:** property binding → Spring bean registration → transport → initialize → catalog → tool execution → model selection → shutdown.

## 13. Ma trận kiểm thử cần có

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| C01 | `type: SYNC` và server sẵn sàng | Inject sync client được; `tools/list` trả danh sách |
| C02 | `type: ASYNC` cùng server | Inject async client; nhận `Mono` kết quả |
| C03 | `type: ASYNC` nhưng service chỉ inject sync client | Startup fail rõ hoặc adapter bị điều kiện loại bỏ |
| C04 | Hai servers cùng tên tool | Không route bằng thứ tự, đúng server identity |
| C05 | STDIO server log stdout | Phát hiện lỗi protocol, sửa bằng stderr |
| C06 | HTTP endpoint sai | Lỗi kết nối rõ, không giả kết quả tool |
| C07 | Phiên bản MCP không phù hợp | Phân loại lỗi handshake |
| C08 | Gọi tool với arguments sai | Input/binding error, không chạy logic nguy hiểm |
| C09 | Tool trả `isError: true` | Không đếm là nghiệp vụ thành công |
| C10 | Server mất kết nối giữa lời gọi | Timeout/degraded/reconnect có giới hạn |
| C11 | Dừng Spring context | Đóng client và child process đúng owner |
| C12 | Nhiều async calls đồng thời | Có concurrency limit, không cạn downstream |
| C13 | Actor A đọc dữ liệu tenant B | Server từ chối, không rò dữ liệu |
| C14 | Token hết hạn sau initialize | Xử lý auth failure tại lời gọi tiếp |
| C15 | ChatClient đã gắn MCP callbacks | Model gọi đúng tool, lỗi được báo trung thực |
| C16 | Đổi `SYNC` sang `ASYNC` | Chỉ adapter đúng type được kích hoạt |
| C17 | Nâng Spring AI/MCP SDK | Kiểm lại bean registration và RPC contract |

### 13.1. Integration test cho bean wiring

Một test có thể kiểm rằng app cấu hình SYNC thực sự có client theo contract mong đợi:

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(properties = "spring.ai.mcp.client.type=SYNC")
class McpSyncClientWiringTest {

    @Autowired(required = false)
    List<McpSyncClient> clients;

    @Test
    void syncClientsAreConfigured() {
        assertNotNull(clients, "Không thấy MCP sync client dependency");
        assertFalse(clients.isEmpty(), "Chưa có MCP connection nào");
    }
}
~~~

Test này chỉ hợp lệ khi cấu hình test có **MCP Server giả lập/fixture thật** và starter đã expose clients theo cách trên. Nếu startup của starter initialize kết nối, server test phải khả dụng; **không chạy test với server production** hoặc tool có side effect. Nếu release expose bean `List<McpSyncClient>` theo cơ chế khác, điều chỉnh test cho đúng.

### 13.2. Sử dụng Inspector để khoanh vùng

MCP Inspector có thể thử độc lập server (`initialize` → `tools/list` → `tools/call`). Nếu Inspector thành công còn Spring AI app lỗi, tập trung vào **cấu hình client, bean wiring, transport hoặc authentication**. Nếu cả hai đều thất bại, ưu tiên kiểm server/protocol. Inspector không thay thế kiểm thử Spring DI hoặc shutdown trong ứng dụng thật.

## 14. Bài thực hành: một server, hai cách inject

**Bài toán:** MCP Server `calculator` có tool `calculate_boxes(itemCount, itemsPerBox)`. Ứng dụng `support-assistant` sẽ chạy hai biến thể SYNC và ASYNC qua cấu hình chung, sau đó tích hợp `ChatClient`.

### Bước 1. Chuẩn bị connection chung

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp
        version: 1.0.0
        request-timeout: 30s
        stdio:
          connections:
            calculator:
              command: java
              args: ["-jar", "/opt/mcp/calculator-mcp.jar"]
~~~

Thay đường dẫn JAR bằng bản demo đã build. Với HTTP có thể thay phần `stdio.connections` bằng `streamable-http.connections` theo đúng starter mà không đổi nghiệp vụ của tool.

### Bước 2. Chạy SYNC

Chọn `spring.ai.mcp.client.type: SYNC`. Inject clients theo cách starter expose, kiểm `initialize`, `tools/list` rồi gọi `calculate_boxes(23,10)`. Kết quả nghiệp vụ mong đợi **3 thùng**. Đo thời gian hoàn tất và xác minh không khởi chạy process mới cho mỗi lời gọi.

### Bước 3. Chạy ASYNC

Chọn `spring.ai.mcp.client.type: ASYNC`. Inject `McpAsyncClient`, compose `Mono<CallToolResult>` qua pipeline, kiểm kết quả cũng là **3 thùng**. Không dùng `block()` trên event loop; thử 10–50 calls đồng thời ở môi trường test rồi theo dõi concurrency/timeout.

### Bước 4. Kiểm thử lỗi và lifecycle

1. Cố tình inject sai client type khi đổi profile: app phải phát hiện dependency không phù hợp.
2. Sửa command/path JAR sai: quan sát lỗi khởi chạy.
3. Ngắt server khi đang gọi: quan sát timeout và trạng thái uncertain.
4. Gửi arguments sai: phân biệt schema/binding với transport failure.
5. Thử reconnect và shutdown: kiểm không rò child process/thread.
6. Nếu có nhiều servers, bổ sung mapping connection ID tường minh, kiểm không gọi nhầm tool.
7. Đối với tool ghi dữ liệu, kiểm idempotency trước khi cho phép retry sau timeout.

### Bước 5. Kết nối ChatClient

Gắn đúng MCP client tool callback provider vào `ChatClient`, gửi câu hỏi “23 món, mỗi thùng tối đa 10 món, cần bao nhiêu thùng?”. Kiểm model chọn `calculate_boxes`, gọi đúng server và trả 3 thùng. Khi server tắt, ứng dụng phải báo lỗi có kiểm soát, **không bịa rằng tool đã chạy thành công**.

### Bước 6. Báo cáo kết quả

| Tiêu chí | SYNC | ASYNC |
| --- | --- | --- |
| Loại dependency | `McpSyncClient` | `McpAsyncClient` |
| Model thực thi | Imperative | Reactive/async |
| Connection/transport chung | Ghi kết quả | Ghi kết quả |
| Handshake và capabilities | Ghi kết quả | Ghi kết quả |
| `tools/list` | Ghi kết quả | Ghi kết quả |
| `tools/call`(23,10) | 3 thùng | 3 thùng |
| Timeout/error behavior | Đánh giá | Đánh giá |
| Cleanup khi shutdown | Xác minh | Xác minh |
| p95 latency dưới tải mục tiêu | Đo thực tế | Đo thực tế |

**Tiêu chí hoàn thành:** Client được inject từ Spring theo cấu hình `type` và connections thống nhất; cả SYNC/ASYNC gọi được server; không tạo client mỗi request; xử lý lỗi và shutdown đúng ownership; route đúng server; `ChatClient` sử dụng tool callbacks có kiểm soát.

## 15. Ghi nhớ

- **`McpSyncClient` và `McpAsyncClient` là hai client APIs**, không phải hai transport.
- `spring.ai.mcp.client.type` chọn SYNC/ASYNC trong các bản Spring AI hỗ trợ; `stdio` và `streamable-http` mô tả kết nối tới server.
- **Inject theo bean contract của starter thực tế**, không mặc định một `McpSyncClient` hay `List<McpSyncClient>` luôn có sẵn ở mọi version.
- Không tự tạo, initialize, close client cho mỗi lời gọi; **ownership và lifecycle** thuộc starter hoặc factory đã tạo client.
- **Đã inject bean không đồng nghĩa server sẵn sàng**: cần handshake, capabilities, catalog và kiểm soát lỗi.
- Với nhiều connections, **không dùng `clients.get(0)` ở production**; route theo định danh đáng tin cậy.
- Tránh `McpSyncClient`/`block()` trên WebFlux event loop; với async, luôn giới hạn concurrency, timeout và retry.
- Callback bridge giúp `ChatClient` gọi tools, nhưng **không tự cấp quyền** hoặc tự nạp mọi resource/prompt.
- Kiểm đầy đủ **config → bean wiring → initialize → list/call → ChatClient → shutdown** và tình huống lỗi.

**Tài liệu tham khảo theo phiên bản:** Spring AI MCP Client Boot Starter — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; MCP Specification — https://modelcontextprotocol.io/specification. Hãy kiểm tra đúng phiên bản Spring AI, MCP Java SDK và starter trước khi sử dụng trực tiếp tên property hoặc API minh họa.
