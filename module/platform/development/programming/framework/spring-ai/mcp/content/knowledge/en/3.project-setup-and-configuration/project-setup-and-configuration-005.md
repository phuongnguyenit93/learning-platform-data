# Tổ chức cấu hình `spring.ai.mcp.server` và `spring.ai.mcp.client`

## Mục tiêu và bối cảnh

Khi tích hợp **Model Context Protocol (MCP)** bằng Spring AI, ứng dụng có thể **công bố công cụ, tài nguyên và prompt** cho hệ thống khác hoặc **kết nối đến MCP Server** để đưa các khả năng đó vào `ChatClient`. Hai trách nhiệm tương ứng với hai nhánh cấu hình **`spring.ai.mcp.server.*`** và **`spring.ai.mcp.client.*`** trong Spring Boot.

Bài học thuộc chương **Chuẩn bị môi trường và cấu hình dự án** của module **SPRING_AI_MCP**. Sau bài này, bạn có thể:

1. Giải thích vai trò và phạm vi của hai nhánh cấu hình MCP.
2. Chọn đúng starter, `SYNC`/`ASYNC`, transport **STDIO** hoặc **Streamable HTTP**.
3. Cấu hình server công bố tools/resources/prompts và client kết nối nhiều server.
4. Sử dụng profile, biến môi trường và secret bên ngoài source control.
5. Gắn MCP tools vào `ChatClient`, phân quyền theo request và gỡ lỗi handshake, discovery, tool calling.

> **Ràng buộc phiên bản:** Tên starter và tên property của Spring AI MCP thay đổi qua các nhánh phát hành, đặc biệt khi MCP chuyển từ HTTP+SSE sang Streamable HTTP. Những ví dụ dưới đây minh họa kiểu cấu hình của họ starter `spring-ai-starter-mcp-*`. Phải đối chiếu BOM Spring AI, phiên bản Spring Boot, MCP Java SDK và tài liệu của **phiên bản thực tế** trước khi chạy. Chỗ nào phụ thuộc phiên bản đều được ghi rõ; không xem ví dụ minh họa là cam kết hỗ trợ của mọi bản Spring AI.

## 1. Hai vai trò và ranh giới cấu hình

**MCP Server** cung cấp endpoint hoặc STDIO process; khai báo định danh, transport và khả năng phục vụ `tools/list`, `tools/call`, `resources/list`, `prompts/list`... tùy tính năng được triển khai. **MCP Client** kết nối và khởi tạo phiên, khám phá khả năng và đưa công cụ vào ứng dụng AI. **ChatClient** thuộc lớp tương tác mô hình, không phải một MCP transport.

~~~mermaid
flowchart LR
    U["Người dùng"] --> A["support-assistant\nChatClient"]
    A --> C["MCP Client\nspring.ai.mcp.client"]
    C <-->|"MCP qua HTTP"| S["orders-service\nspring.ai.mcp.server"]
    S --> T["get_order_status"]
    T --> P["Policy và nghiệp vụ"]
    P --> D[("Orders DB")]
~~~

Ví dụ xuyên suốt: tiến trình **`orders-service`** (cổng minh họa 8090) công bố công cụ đọc trạng thái đơn hàng; **`support-assistant`** (cổng minh họa 8080) gọi công cụ qua MCP để trả lời câu hỏi.

| Thành phần | Khóa cấu hình chính | Chịu trách nhiệm |
| --- | --- | --- |
| `orders-service` | `spring.ai.mcp.server.*` | Công bố server, đăng ký tool và kiểm quyền thực thi |
| `support-assistant` | `spring.ai.mcp.client.*` | Khai báo kết nối và lấy công cụ từ MCP Server |
| ChatClient của assistant | Cấu hình model + tool callbacks | Cho model chọn công cụ và tổng hợp câu trả lời |
| Registry/discovery tùy chọn | Hợp đồng riêng của hệ thống | Cung cấp endpoint và metadata server để client chọn |

Hai nhóm property có thể cùng tồn tại trong một ứng dụng, nhưng việc gộp vai trò chỉ nên làm khi cần thiết. Tách hai tiến trình giúp quan sát rõ đường đi quyền truy cập và lỗi transport.

## 2. Chọn dependency đúng vai trò

Với hệ sinh thái starter Spring AI gần đây, bảng định hướng thường gặp:

| Nhu cầu | Artifact thường gặp | Khi sử dụng |
| --- | --- | --- |
| MCP Server STDIO | `spring-ai-starter-mcp-server` | Tiến trình cục bộ giao tiếp qua stdin/stdout |
| MCP Server HTTP/Spring MVC | `spring-ai-starter-mcp-server-webmvc` | Dịch vụ web theo Servlet stack |
| MCP Server HTTP/WebFlux | `spring-ai-starter-mcp-server-webflux` | Dịch vụ web theo Reactive stack |
| MCP Client | `spring-ai-starter-mcp-client` | Ứng dụng Spring Boot tiêu thụ MCP |
| MCP Client dùng WebFlux | `spring-ai-starter-mcp-client-webflux` | Khi stack vận hành cần WebFlux |
| Mô hình ngôn ngữ | Ví dụ `spring-ai-starter-model-openai` | Chỉ với ứng dụng cần gọi model/ChatClient |

Trong `pom.xml` nên nhập Spring AI BOM để các module Spring AI nhất quán:

~~~xml
<properties>
    <!-- Thay bằng phiên bản đã xác nhận tương thích Spring Boot. -->
    <spring-ai.version>VERSION_DA_CHON</spring-ai.version>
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
~~~

`VERSION_DA_CHON` là placeholder cần thay bằng bản phát hành hợp lệ, không phải tên version có thật. Chọn phiên bản dựa trên tài liệu phù hợp với Spring Boot hiện tại.

Dependency cho `orders-service` dùng Spring MVC:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

Dependency cho `support-assistant` gồm MCP Client và model provider:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

MCP Server công bố tools thông thường không cần model key. MCP Client cũng không nhất thiết cần ChatClient nếu nó chỉ tự gọi MCP. Chỉ thêm starter model khi ứng dụng cần tương tác LLM.

## 3. Tổ chức `spring.ai.mcp.server`

Nhánh **`spring.ai.mcp.server`** mô tả **MCP Server mà tiến trình đang công bố**, không phải các server bên ngoài mà nó muốn gọi.

| Thuộc tính/nhóm | Chức năng | Cần lưu ý |
| --- | --- | --- |
| `enabled` | Bật/tắt auto-configuration MCP Server | Phụ thuộc starter có mặt |
| `name` | Định danh server trong handshake | Không dùng làm địa chỉ endpoint |
| `version` | Version phần mềm server | Khác `protocolVersion` của MCP |
| `type` | Kiểu thực thi, thường `SYNC` hoặc `ASYNC` | Khớp callbacks và runtime thực tế |
| `protocol` | Transport HTTP được starter hỗ trợ, chẳng hạn `STREAMABLE` | Không phải mọi phiên bản đều có enum/property này |
| `capabilities` | Nhóm tool, resource, prompt được công bố | Không tự động đăng ký công cụ nghiệp vụ |
| Endpoint-specific properties | Đường dẫn HTTP/SSE hoặc STDIO setting | Kiểm tra key và mặc định của đúng starter |

Ví dụ **`orders-service/src/main/resources/application.yml`** cho starter MCP Server WebMVC hỗ trợ Streamable HTTP:

~~~yaml
server:
  port: 8090

spring:
  application:
    name: orders-service
  ai:
    mcp:
      server:
        enabled: true
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
          resource: false
          prompt: false
~~~

Đây là cấu hình mẫu, cần xác nhận `protocol` và các key `capabilities` được bản starter đang chạy hỗ trợ. Một property không được binder nhận có thể bị bỏ qua mà không làm Spring Boot dừng ngay; hãy kiểm tra thực sự qua MCP handshake và catalog.

### 3.1. `SYNC` và `ASYNC` khác nhau ở đâu?

- `SYNC`: phù hợp các tool callback đồng bộ, như truy vấn đơn hàng qua service thông thường.
- `ASYNC`: dành cho execution model mà Spring AI starter/MCP SDK tương ứng hỗ trợ bất đồng bộ.
- Đổi giá trị từ `SYNC` sang `ASYNC` **không tự biến** JDBC/HTTP blocking thành non-blocking. Nếu dùng WebFlux, cần xử lý tác vụ blocking ở tầng ứng dụng.

### 3.2. Capabilities không đồng nghĩa với tool registration

Bật `capabilities.tool: true` cho biết server hỗ trợ nhóm tools; để `tools/list` trả công cụ thật, cần đăng ký tool callback/provider. Ví dụ phương thức `@Tool` trong Spring AI:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Đọc trạng thái một đơn hàng được phép xem")
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {
        return orderService.getVisibleStatusForCurrentActor(orderId);
    }
}

@Configuration
class ToolConfiguration {
    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
~~~

**`OrderService` là thành phần nghiệp vụ phải tự viết**, trong đó xác định principal của request, kiểm scope/tenant và chỉ trả trạng thái của đơn được phép xem. Không lấy danh tính từ tham số do model tự sinh hoặc tin rằng việc ẩn tool khỏi client đã đủ bảo vệ.

Khi bổ sung **resources** hoặc **prompts**, bật capability tương ứng **và** đăng ký provider/handler phù hợp với MCP SDK. Không nên gộp tất cả vào một tool nếu mục tiêu thực sự là phục vụ resource URI hoặc prompt template.

## 4. Tổ chức `spring.ai.mcp.client`

Nhánh **`spring.ai.mcp.client`** mô tả MCP Client mà ứng dụng dùng **để kết nối tới các server khác**.

| Thuộc tính/nhóm | Vai trò | Nguy cơ cấu hình sai |
| --- | --- | --- |
| `enabled` | Bật auto-configuration client | Sai profile hoặc không có starter |
| `name`, `version` | Thông tin định danh phần mềm client | Dùng nhầm làm phiên bản giao thức |
| `type` | Client đồng bộ hoặc bất đồng bộ | Không khớp API/stack dự án |
| `request-timeout` | Giới hạn thời gian chờ nếu bản starter hỗ trợ | Để quá ngắn hoặc vô hạn |
| `streamable-http.connections` | Map các kết nối HTTP | Nhầm base URL với endpoint MCP |
| `stdio.connections` / `stdio.servers-configuration` | Khai báo tiến trình con | Sai executable, đường dẫn, stdout |
| `toolcallback.enabled` | Cầu nối callbacks MCP, nếu bản starter có key này | Model không thấy tools dù MCP Client đã kết nối |

Ví dụ **`support-assistant/src/main/resources/application.yml`**:

~~~yaml
server:
  port: 8080

spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant-mcp-client
        version: 1.0.0
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
~~~

`orders` chỉ là **tên cấu hình kết nối**, không bắt buộc trùng `orders-mcp` mà server công bố. Đường dẫn `url` có thể được starter hiểu là **base URL** hoặc URL endpoint đầy đủ tùy bản và transport. Không kết luận rằng MCP hoạt động vì HTTP root path trả 200; phải kiểm tra được `initialize` và `tools/list` tại endpoint tương thích (ví dụ `/mcp` trong nhiều triển khai Streamable HTTP).

### 4.1. Client kết nối nhiều server

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL:http://localhost:8090}
            catalog:
              url: ${MCP_CATALOG_URL:http://localhost:8091}
~~~

Nên dùng connection ID ổn định: `orders`, `catalog`, `billing`. Kiểm tra **tên tool trùng nhau** khi gộp callback từ nhiều server. Hai server cùng công bố `search` có thể làm model hoặc adapter không biết nên gọi tool nào; chọn tên rõ như `search_orders` và `search_catalog`, hoặc dùng cơ chế namespace được bản SDK hỗ trợ.

Client có thể khởi tạo kết nối ở startup hoặc khi cần sử dụng, tùy cơ chế auto-configuration. Vì thế, phải kiểm thử hành vi khi một MCP Server không sẵn sàng: ứng dụng có fail fast hay chạy trong chế độ thiếu một nhóm tool?

### 4.2. Những bước mà cấu hình client thực sự kích hoạt

~~~mermaid
sequenceDiagram
    participant A as support-assistant
    participant C as MCP Client
    participant S as orders-mcp
    participant P as Policy

    A->>C: Nạp connection orders
    C->>S: initialize(version, client capabilities)
    S-->>C: serverInfo + server capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: tool descriptions + inputSchema
    A->>C: Gọi get_order_status(orderId)
    C->>S: tools/call
    S->>P: Kiểm quyền actor và orderId
    P-->>S: ALLOW / DENY
    S-->>C: Kết quả / lỗi
~~~

Kết quả `initialize.capabilities` cho biết phía server **hỗ trợ nhóm chức năng** nào; `tools/list` cho biết **công cụ cụ thể**; kiểm quyền **mỗi request `tools/call`** là bước riêng. Quyền thực thi không được suy ra từ cấu hình `capabilities.tool: true`.

## 5. Chọn transport và cấu hình theo mô hình triển khai

### 5.1. Streamable HTTP

Phù hợp khi MCP Server là dịch vụ chạy độc lập, có nhiều ứng dụng cần kết nối. Server HTTP dùng starter WebMVC/WebFlux, client cấu hình `streamable-http.connections`, đồng thời cần:

- Endpoint/URL đúng đường dẫn MCP và đúng phiên bản transport.
- TLS, xác thực token, phân quyền, session handling và giới hạn kết nối.
- Timeout và chiến lược retry phù hợp; tool tạo tác dụng phụ cần idempotency.
- Cấu hình proxy/gateway không phá luồng streaming hoặc session của SDK.

**HTTP+SSE** ở những bản MCP cũ và **Streamable HTTP** không mặc nhiên hoán đổi cho nhau. Nếu có server SSE cũ, hãy dùng đúng adapter/starter hỗ trợ SSE của phiên bản tương ứng hoặc nâng cấp cả hai phía có kiểm soát.

### 5.2. STDIO

STDIO phù hợp khi MCP Server chạy như **tiến trình con** trên cùng máy. Server thường không cần HTTP port. Ví dụ cấu hình kiểu STDIO (kiểm tra key ở bản bạn sử dụng):

~~~yaml
spring:
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        name: local-orders-mcp
        version: 1.0.0
        type: SYNC
        stdio: true
~~~

Phía client một số starter chấp nhận đường dẫn tới cấu hình server processes:

~~~yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          servers-configuration: classpath:mcp-servers.json
~~~

Nội dung ví dụ của file cấu hình STDIO được nhắc đến (đây là **mẫu để người học tự tạo trong dự án**, không phải file cần tạo khi viết bài):

~~~json
{
  "mcpServers": {
    "local-orders": {
      "command": "java",
      "args": ["-jar", "/opt/mcp/local-orders-server.jar"]
    }
  }
}
~~~

Một số bản starter hỗ trợ khai báo trực tiếp `stdio.connections` thay vì `servers-configuration`. Chọn **một** cách mà phiên bản hiện tại thực sự hỗ trợ.

**Quan trọng:** STDIO sử dụng **stdout để truyền JSON-RPC**. Không in banner, `System.out.println`, log application hoặc stacktrace tùy ý ra stdout. Chuyển log sang stderr hoặc hệ thống logging khác, đồng thời đảm bảo command, arguments, đường dẫn file, env và quyền chạy tiến trình đúng.

| Tiêu chí | STDIO | Streamable HTTP |
| --- | --- | --- |
| Nơi chạy server | Tiến trình con trên máy client | Dịch vụ HTTP độc lập |
| Cấu hình kết nối | Command, arguments, env/working directory | URL, endpoint, HTTP transport/auth |
| Bảo mật | Quyền OS/process, giới hạn filesystem | TLS, token, session, network policy |
| Vận hành | Quản lý lifecycle child process, stdout sạch | Health/readiness, networking, timeout, gateway |
| Tình huống phù hợp | Tool local, dev tooling, sandbox | Microservice, hệ thống multi-user |

Không cấu hình `server.port` rồi kỳ vọng nó quyết định địa chỉ của STDIO server; STDIO không dùng HTTP port.

## 6. Cấu hình theo môi trường bằng profile

Một dự án có thể có cấu trúc:

~~~text
orders-service/
  pom.xml
  src/main/resources/
    application.yml
    application-local.yml
    application-prod.yml

support-assistant/
  pom.xml
  src/main/resources/
    application.yml
    application-local.yml
    application-prod.yml
~~~

Tách các nhóm thông tin:

- **Dùng chung:** tên ứng dụng, vai trò, loại client/server, tên connection, timeout mặc định.
- **Thay theo môi trường:** URL, port, mức logging, profile, transport khi hạ tầng thực sự khác nhau.
- **Nhạy cảm:** model API key, bearer token, client secret, credentials. Lấy từ secret manager/biến môi trường, không commit giá trị thật.

Ví dụ `application.yml` ở assistant giữ key chung và bắt buộc biến môi trường:

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: support-assistant
        type: SYNC
        request-timeout: 30s
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL}
~~~

`application-local.yml` ghi đè endpoint cho local:

~~~yaml
spring:
  config:
    activate:
      on-profile: local
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: http://localhost:8090
~~~

`application-prod.yml` lấy địa chỉ thật từ môi trường:

~~~yaml
spring:
  config:
    activate:
      on-profile: prod
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_URL}
~~~

Khi kích hoạt profile `local`, property trong profile có thể ghi đè URL theo quy tắc precedence của Spring Boot. Nếu hệ thống CI/CD dùng biến môi trường để override, cần nắm rõ nguồn cấu hình nào có thứ tự ưu tiên cao hơn. Tránh dùng fallback `localhost` ở production vì ứng dụng có thể kết nối sai đích khi cấu hình bị thiếu.

### 6.1. Bảo vệ secrets và request context

Ví dụ model provider key lấy từ env (đây là key của model, **không tự động là token MCP**):

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

MCP HTTP authorization có thể cần transport request customizer, header provider, OAuth integration hoặc gateway, tùy phiên bản SDK. **Không tự sáng tạo property YAML `authorization`** nếu tài liệu starter không nêu. Test request thực tế để chắc token đến đúng server. Với nhiều user, tránh dùng một service token quyền cao và tưởng mọi tool call đã được kiểm quyền theo từng user.

Nếu endpoint MCP được phát hiện từ registry, phải kiểm chứng nguồn, hostname/scheme và allowlist trước khi gắn bearer token; đây là chỗ dễ mắc lỗi SSRF hoặc gửi token tới server giả.

## 7. Tích hợp MCP tools với `ChatClient`

Khi Spring AI MCP Client starter của bản đang dùng đã expose `ToolCallbackProvider`, một cấu hình cơ bản:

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
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
                .defaultSystem("""
                    Bạn hỗ trợ tra cứu đơn hàng.
                    Chỉ dùng công cụ khi cần.
                    Khi công cụ trả lỗi, không tự đoán dữ liệu.
                    """)
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
~~~

Ví dụ này giả định ứng dụng có **một provider MCP phù hợp**. Khi có nhiều `ToolCallbackProvider`, phải dùng qualifier hoặc phương án tổng hợp phù hợp để tránh ambiguity lúc tạo Spring bean. Một số bản thư viện cung cấp API adapter/callback provider riêng; phải kiểm tra tên lớp thực tế. Nếu tool list có thể thay đổi, cũng cần cơ chế refresh theo notification/support của phiên bản đó.

Đường đi của yêu cầu:

~~~text
Người dùng hỏi "Đơn ORD-1001 đang ở đâu?"
    -> ChatClient gửi yêu cầu đến model
    -> Model chọn get_order_status(orderId="ORD-1001")
    -> MCP ToolCallback gửi tools/call
    -> MCP Server xác thực actor và kiểm quyền đơn ORD-1001
    -> Service trả trạng thái hoặc lỗi bị từ chối
    -> ChatClient tạo câu trả lời từ kết quả
~~~

**ChatClient không phải lớp phân quyền.** Client có thể lọc callback theo người dùng để giảm nguy cơ lộ công cụ, nhưng một caller vẫn có thể gọi raw `tools/call`; phía server phải tự từ chối khi thiếu quyền.

## 8. Khởi động, version negotiation và quan sát

Có ba nhóm version khác nhau:

| Nhóm | Ví dụ | Vì sao cần tách |
| --- | --- | --- |
| Spring Boot và Spring AI | BOM của Spring AI/Spring Boot | Chi phối starter, auto-configuration, property binding |
| MCP Java SDK | Dependency gián tiếp theo bản Spring AI | Chi phối API, transport, lifecycle |
| MCP protocol | `protocolVersion` trong `initialize` | Chi phối method và wire-level contract |

`spring.ai.mcp.server.version`/`spring.ai.mcp.client.version` mô tả phiên bản **phần mềm**, không tự đặt `protocolVersion`. MCP Client và Server phải thống nhất phiên bản giao thức mà hai bên hỗ trợ, sau đó mới liệt kê tools/resources/prompts tùy capabilities.

Với hai tiến trình HTTP, trình tự kiểm tra thực hành:

1. Chạy `orders-service`, xác nhận MCP endpoint thực sự lắng nghe đúng transport.
2. Chạy `support-assistant` với URL đúng, secrets và profile phù hợp.
3. Kiểm chứng `initialize` thành công, thông tin server và `protocolVersion`.
4. Kiểm chứng `tools/list` trả `get_order_status` với `inputSchema` hợp lệ.
5. Gọi từ `ChatClient` và xác nhận có request `tools/call` trên server.
6. Kiểm tra trường hợp user khác tenant và user thiếu scope: server từ chối ngay ở lời gọi.

Nếu MCP Server ngừng hoạt động lúc startup, ứng dụng có thể fail fast hoặc thiếu tool tùy bản starter. Hãy quyết định rõ liệu server là **phụ thuộc bắt buộc** hay **phụ thuộc tùy chọn**: đối với phụ thuộc bắt buộc, readiness phải phản ánh kết nối MCP; đối với phụ thuộc tùy chọn, cần cách báo chế độ suy giảm chức năng và retry/backoff có giới hạn.

## 9. Bảng lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/sửa |
| --- | --- | --- |
| Không có MCP Server bean | Thiếu starter, `enabled` sai hoặc property không được bind | Kiểm tra dependency, startup logs, cấu hình effective |
| Không tạo MCP Client connection | Nhầm `client.*`, profile chưa bật hoặc env không có | Kiểm tra map `connections` và URL thực tế |
| HTTP 404 khi gọi MCP | Nhầm port/endpoint hoặc transport | Kiểm tra endpoint MCP thay vì HTTP `/` |
| HTTP 401 hoặc 403 | Token thiếu, hết hạn, sai scope | Kiểm tra auth flow; không tắt kiểm quyền để vượt lỗi |
| `-32601 Method not found` | Method không được server/phiên bản hỗ trợ | Đối chiếu `protocolVersion`, capabilities và method |
| `tools/list` trả rỗng | Không đăng ký tool callback, capability tắt, danh sách được lọc | Kiểm tra bean/provider và policy |
| Model không gọi tool | Không gắn callback, tool description/schema kém hoặc model thiếu tool calling | Kiểm tra cấu hình `ChatClient` và request model |
| Model gọi nhưng tool báo lỗi | Arguments sai hoặc bị từ chối nghiệp vụ | Kiểm tra `inputSchema`, validation, quyền trên tài nguyên |
| STDIO báo parse JSON sai | Log/banner làm nhiễu stdout hoặc command sai | Chuyển log ra stderr; kiểm tra child process |
| Tool có tên trùng | Nhiều server công bố cùng tên | Dùng tên nghiệp vụ rõ hoặc namespace được SDK hỗ trợ |
| Gọi tool quá lâu | Timeout, mạng, proxy/session hoặc dịch vụ xử lý chậm | Đo latency, điều chỉnh timeout và retry an toàn |
| User thấy dữ liệu sai tenant | Server chỉ kiểm scope mà thiếu resource authorization | Chặn truy cập chéo tenant tại tool/service |

**Phân biệt ba lớp lỗi:** HTTP/transport error, JSON-RPC error và tool result lỗi nghiệp vụ. Một tool có thể trả `isError: true` bên trong MCP result; điều này khác với HTTP 401/403 xảy ra trước khi tool được thực thi. Tránh tự retry một tool có tác dụng phụ khi không biết nó đã chạy thành công hay chưa.

## 10. Bộ kiểm thử cấu hình tối thiểu

Chuẩn bị hai account: `reader` có `orders:read` ở tenant A và `approver` có thêm `refund:approve`. Chuẩn bị đơn thuộc tenant A và B. Các phép thử đáng thực hiện:

1. **Handshake:** client/server đồng ý `protocolVersion` và công bố capabilities dự kiến.
2. **Discovery tools:** `tools/list` trả schema tên `get_order_status`, có `orderId` bắt buộc.
3. **Request hợp lệ:** `reader` xem đơn tenant A nhận kết quả đúng.
4. **Request vượt tenant:** cùng user sửa `orderId` thành đơn tenant B; server từ chối.
5. **Request vượt quyền:** gọi trực tiếp `tools/call` cho công cụ bị ẩn hoặc không được cấp quyền; server vẫn chặn.
6. **Thay đổi quyền:** thu hồi scope sau lúc `tools/list`, tiếp tục gọi trên cùng kết nối; lời gọi mới bị từ chối.
7. **Lỗi kết nối:** dừng server, sai URL, sai transport, sai token; lỗi được ghi nhận rõ ràng và không treo.
8. **Thay đổi catalog:** nếu server hỗ trợ `listChanged`, xác minh client refresh tool description/schema.
9. **STDIO nếu dùng:** stdout sạch, tiến trình khởi chạy thành công, tắt tiến trình con được xử lý.
10. **Nhiều server:** không xảy ra xung đột tên tool ngoài ý muốn.

Kiểm thử qua transport thật giúp phát hiện lỗi propagation của principal, cấu hình URL, lifecycle và callback mà unit test chỉ gọi service trực tiếp không nhận ra.

## 11. Bài thực hành tổng hợp

**Yêu cầu:** Tạo một `orders-service` MCP Server và một `support-assistant` MCP Client. Server công bố tool `get_order_status(orderId)`; assistant dùng `ChatClient` trả lời “Đơn ORD-1001 hiện đang ở trạng thái nào?”.

Các bước:

1. Khóa Spring AI BOM phù hợp với Spring Boot; chọn starter MCP Server WebMVC và starter MCP Client + model cho assistant.
2. Khai báo `spring.ai.mcp.server` trong `orders-service`, dùng Streamable HTTP, đăng ký `@Tool` và `ToolCallbackProvider`.
3. Khai báo `spring.ai.mcp.client` trong `support-assistant`, đặt connection `orders`, timeout và URL lấy qua biến môi trường/profile.
4. Gắn tool callbacks của MCP vào `ChatClient`; kiểm tra `initialize`, `tools/list`, `tools/call` lần lượt.
5. Thêm kiểm tra user, scope và tenant trong nghiệp vụ; thử truy cập đơn trái quyền và xác minh server từ chối.
6. Cố tình sai URL, transport, token rồi xác định lỗi ở lớp nào. Không bỏ kiểm quyền để làm test qua.
7. Nếu cần mở rộng, tạo server thứ hai hoặc chuyển sang STDIO cục bộ, kiểm tra trường hợp trùng tên tool và stdout bị nhiễu.

**Tiêu chí hoàn thành:** Server công bố chính xác tool và schema, client kết nối đúng transport, ChatClient sử dụng được tool; cấu hình local/prod tách rõ; secrets nằm ngoài source control; lỗi cấu hình được chẩn đoán; mọi lời gọi trái quyền bị server từ chối.

## 12. Ghi nhớ

- **`spring.ai.mcp.server`** dùng để **công bố MCP Server**; **`spring.ai.mcp.client`** dùng để **kết nối MCP Server**. Hai nhánh không thay thế cho nhau.
- **Starter, transport và property phải cùng phiên bản Spring AI**. Đừng suy ra endpoint chỉ từ `server.port`.
- Capabilities được công bố, catalog của `tools/list` và **quyền thực thi theo request** là ba khái niệm riêng.
- Với **STDIO**, giữ stdout sạch; với **Streamable HTTP**, xử lý đầy đủ URL, TLS, token, session, timeout.
- Dùng **profile, biến môi trường và secret manager** để quản lý cấu hình nhiều môi trường.
- `ChatClient` có thể gọi tool qua MCP callbacks nhưng **server phải kiểm quyền cho mỗi `tools/call`**.

**Tài liệu tham khảo để đối chiếu phiên bản:** Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Specification — https://modelcontextprotocol.io/specification. Đọc phần transport, auto-configuration, authentication và protocol lifecycle của bản dự án thực sự sử dụng.
