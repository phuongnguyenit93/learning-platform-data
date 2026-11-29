# Tách ứng dụng MCP Server, MCP Client và lớp nghiệp vụ

> **Mục tiêu:** Thiết kế được ranh giới giữa ứng dụng AI đóng vai trò MCP Client, ứng dụng công bố MCP Server và lớp nghiệp vụ thực sự xử lý dữ liệu. Người học có thể phác thảo cấu trúc dự án Spring AI, tổ chức các dependency và adapter, cấu hình kết nối, kiểm soát quyền, cùng kiểm thử đường đi của một lời gọi công cụ.

**Ngữ cảnh:** Đây là bài thuộc chương **Chuẩn bị môi trường và cấu hình dự án** của module **SPRING_AI_MCP**. Module hướng đến việc dùng Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources và prompts** qua hợp đồng thống nhất, thực hành MCP Server/Client, tích hợp `ChatClient`, lựa chọn transport và xử lý các tình huống lỗi. Bài này tập trung vào **cách tổ chức trách nhiệm và mã nguồn** để những chức năng ấy có thể phát triển độc lập.

## 1. Tình huống: trợ lý AI cần tra cứu đơn hàng

Một doanh nghiệp có dịch vụ quản lý đơn hàng và muốn thêm trợ lý AI vào hệ thống chăm sóc khách hàng. Người dùng hỏi:

> “Đơn hàng DH-1024 đang ở đâu? Có cập nhật mới nhất khi nào?”

Để trả lời, ứng dụng AI phải có cách lấy thông tin đang nằm trong dịch vụ đơn hàng. Một thiết kế ban đầu có thể viết luôn truy vấn cơ sở dữ liệu hoặc gọi REST API bên trong callback của `ChatClient`. Cách ấy chạy được cho bản thử nghiệm, nhưng khi mở rộng sẽ xuất hiện các vấn đề:

- Phần điều phối hội thoại bị ràng buộc trực tiếp vào API và dữ liệu nghiệp vụ.
- Thay đổi cơ sở dữ liệu hoặc quy tắc phân quyền có thể kéo theo sửa mã tích hợp AI.
- Các ứng dụng AI khác không thể dùng lại hợp đồng công cụ một cách nhất quán.
- Việc kiểm thử câu trả lời mô hình, kết nối MCP và nghiệp vụ trở nên khó phân biệt.
- Thêm tool có quyền ghi (tạo yêu cầu hỗ trợ, cập nhật đơn hàng) dễ làm lẫn phạm vi quyền của model với quyền của hệ thống.

MCP tạo một ranh giới giao tiếp chung. **Spring AI** giúp cung cấp công cụ ở MCP Server và dùng chúng thông qua MCP Client trong ứng dụng có `ChatClient`. Tuy nhiên, MCP không thay thế quy tắc nghiệp vụ; trách nhiệm kiểm tra đơn hàng và phân quyền vẫn nằm ở lớp nghiệp vụ hoặc hệ thống nguồn.

## 2. Ba phần có vai trò khác nhau

| Phần | Trách nhiệm chính | Phụ thuộc đặc trưng | Không nên làm |
| --- | --- | --- | --- |
| **Ứng dụng AI / MCP Client** | Nhận yêu cầu người dùng, điều phối `ChatClient`, quản lý kết nối MCP, chỉ công bố các tool được phép cho model. | Spring AI ChatClient, model provider, MCP Client integration, chính sách ứng dụng. | Truy vấn thẳng database đơn hàng hoặc tin rằng tool do model chọn là luôn hợp lệ. |
| **MCP Server** | Khai báo tên/mô tả/schema công cụ, resources và prompts; tiếp nhận lời gọi MCP, kiểm tra ngữ cảnh tin cậy và chuyển đến nghiệp vụ. | MCP Server SDK/starter, adapter, cơ chế xác thực. | Chứa prompt của trợ lý hay tự quyết toàn bộ quy tắc nghiệp vụ. |
| **Lớp nghiệp vụ** | Kiểm tra tính hợp lệ, phân quyền, truy cập hệ thống nguồn, xử lý nghiệp vụ, tạo dữ liệu kết quả. | Repository, HTTP client nội bộ, domain model, policy. | Phụ thuộc vào `ChatClient`, thông điệp JSON-RPC hoặc khái niệm “model muốn gì”. |

**MCP Client là một thành phần bên trong Host** (ứng dụng AI), không mặc nhiên là một ứng dụng thứ ba phải triển khai độc lập. Tương tự, “lớp nghiệp vụ” là một ranh giới kiến trúc; nó có thể là module Java được đóng gói cùng MCP Server hoặc là một dịch vụ đã tồn tại được MCP Server gọi qua mạng.

### 2.1. Sơ đồ phụ thuộc

```mermaid
flowchart LR
    U["Người dùng"] --> H["AI Host<br/>Spring Boot + ChatClient"]
    H <--> L["LLM"]
    H --> C["MCP Client<br/>integration"]
    C <-->|"MCP qua STDIO / HTTP"| S["MCP Server<br/>tool/resource/prompt adapter"]
    S --> B["OrderQueryService<br/>nghiệp vụ + phân quyền"]
    B --> R["Repository / Order API"]
```

Trong sơ đồ, mũi tên từ MCP Server đến nghiệp vụ là **lời gọi phương thức Java** nếu cùng tiến trình, hoặc **giao tiếp nội bộ** nếu nghiệp vụ là dịch vụ khác. Hai cách đều hợp lệ nếu trách nhiệm không bị trộn lẫn.

### 2.2. Hai ranh giới quan trọng

**Ranh giới giao thức:** MCP Client và MCP Server trao đổi theo hợp đồng MCP, có bước khởi tạo, khám phá khả năng và lời gọi như `tools/list`, `tools/call`. MCP Server không cần biết chính xác model nào đứng sau `ChatClient`.

**Ranh giới nghiệp vụ:** MCP Server gọi dịch vụ nghiệp vụ qua interface rõ ràng. Dịch vụ ấy không cần biết dữ liệu đầu vào đến từ AI, website hay ứng dụng di động; cùng một chính sách quyền phải áp dụng cho tất cả.

Ví dụ, quyền “người dùng A chỉ xem được đơn hàng của A” phải được thực thi ở bên tin cậy có đủ ngữ cảnh xác thực. Đặt quy tắc đó trong prompt hoặc mô tả `@Tool` là **không đủ**.

## 3. Chọn mô hình tách dự án phù hợp

Không phải mọi hệ thống cần ba microservice. Quyết định dựa trên mức tái sử dụng, độ độc lập triển khai và nơi logic nghiệp vụ đang sống.

### 3.1. Mô hình A — Hai ứng dụng, nghiệp vụ đóng gói trong Server

```text
support-assistant/               # Ứng dụng AI Host
  src/main/java/.../
    AssistantController.java
    AssistantChatConfig.java
    McpClientConfiguration.java

order-mcp-server/                # Ứng dụng MCP Server
  src/main/java/.../
    mcp/OrderMcpTools.java
    application/OrderQueryService.java
    domain/Order.java
    infrastructure/OrderRepository.java
    security/AuthenticatedActorProvider.java
```

Phù hợp khi dịch vụ MCP Server tự quản lý logic nghiệp vụ đơn giản hoặc khi đang phát triển một dịch vụ mới. Lớp `application/domain` nằm cùng ứng dụng Server nhưng **không phụ thuộc MCP**.

### 3.2. Mô hình B — Nhiều module trong một repository

```text
spring-ai-mcp-demo/
  settings.gradle.kts
  order-domain/                  # Java library: logic + interface
    src/main/java/.../
      OrderQueryService.java
      OrderRepository.java
      OrderAccessPolicy.java
      OrderStatusView.java
  order-mcp-server/              # Spring Boot application
    src/main/java/.../
      OrderMcpTools.java
      McpServerConfiguration.java
      OrderRepositoryAdapter.java
  support-assistant/             # Spring Boot application
    src/main/java/.../
      AssistantChatConfiguration.java
      SupportController.java
```

Phụ thuộc đi theo một chiều:

```mermaid
flowchart TD
    A["support-assistant<br/>Spring AI Client"] -->|"MCP runtime"| B["order-mcp-server<br/>Spring AI Server"]
    B -->|"Gradle dependency"| D["order-domain<br/>Java library"]
    D --> I["Interface OrderRepository"]
    B --> X["Adapter DB / API"]
    X -.->|"Triển khai interface"| I
```

**Không tạo** dependency Gradle từ `support-assistant` đến `order-mcp-server` chỉ để tái sử dụng một phương thức tool. Client và Server giao tiếp qua MCP; chia sẻ chung DTO chỉ khi thực sự cần và có chính sách version rõ ràng. Kéo cả Server vào classpath Client khiến ranh giới triển khai và dependency trở nên khó kiểm soát.

### 3.3. Mô hình C — MCP Server bọc hệ thống nghiệp vụ đã có

```text
support-assistant ──MCP──> order-mcp-adapter ──HTTP/gRPC──> order-service
                              (Server)                   (hệ thống nguồn)
```

Phù hợp khi công ty đã có Order Service và không muốn chuyển logic nghiệp vụ sang MCP Server. Adapter xác thực yêu cầu, chuyển sang API nội bộ và chuẩn hóa đầu ra. **Nguồn dữ liệu và chính sách sở hữu đơn hàng vẫn do Order Service kiểm soát**; adapter có thể tăng cường kiểm tra theo chính sách riêng.

**Quy tắc lựa chọn:** Tách lớp theo **trách nhiệm** trước, tách thành process/service theo **nhu cầu vận hành** sau. Việc thêm một service mạng chỉ để “đúng ba tầng” sẽ tăng độ trễ, số điểm lỗi và công việc giám sát mà chưa chắc mang lại lợi ích.

## 4. Thiết kế hợp đồng nghiệp vụ trước hợp đồng MCP

Hãy định nghĩa use case `findVisibleOrder` mà không đề cập LLM hay JSON-RPC.

### 4.1. Domain API

```java
// order-domain — Java lược trích, bỏ qua imports và constructors.

public record Actor(String subjectId, String tenantId) {}

public record OrderStatusView(
        String orderId,
        String status,
        Instant updatedAt) {}

public interface OrderRepository {
    Optional<Order> findById(String orderId);
}

public interface OrderAccessPolicy {
    void requireCanRead(Actor actor, Order order);
}

public final class OrderQueryService {
    private final OrderRepository repository;
    private final OrderAccessPolicy accessPolicy;

    public OrderQueryService(
            OrderRepository repository,
            OrderAccessPolicy accessPolicy) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
    }

    public OrderStatusView findVisibleOrder(String orderId, Actor actor) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        Order order = repository.findById(orderId)
                .orElseThrow(OrderNotFoundException::new);
        accessPolicy.requireCanRead(actor, order);
        return new OrderStatusView(
                order.getId(),
                order.getStatus(),
                order.getUpdatedAt());
    }
}
```

Các kiểu `Order` và `OrderNotFoundException` là domain model/exception minh họa, cần hiện thực trong dự án thực tế. `OrderRepository` có thể được triển khai bằng JPA, JDBC hoặc adapter HTTP đến Order Service.

Điểm cốt lõi:

- Đầu vào nghiệp vụ gồm **mã đơn hàng** và **Actor đã xác thực**; Actor phải lấy từ kênh tin cậy, không tin một `userId` do mô hình tự tạo.
- Quy tắc phân quyền được áp dụng trước khi lộ trạng thái đơn hàng.
- Đầu ra chỉ gồm trường cần thiết cho câu hỏi, hạn chế dữ liệu cá nhân.
- Use case này có thể được REST Controller, batch job hoặc MCP Tool Adapter gọi mà không cần biết `ChatClient` tồn tại.

Nếu muốn tránh tiết lộ sự tồn tại của đơn hàng thuộc người khác, chính sách trả lỗi có thể chủ động dùng thông báo “không tìm thấy hoặc không thể truy cập” ở giao diện công khai. Việc phân biệt 403/404 ở tầng nghiệp vụ cần phù hợp chính sách bảo mật của hệ thống.

### 4.2. Không dùng đối tượng JPA làm payload MCP

Trả trực tiếp entity `Order` từ repository có thể gây lộ giá, địa chỉ, quan hệ lazy loading hoặc trường nội bộ. Dùng DTO riêng như `OrderStatusView` với các trường có ý nghĩa rõ ràng. Với tool có tác dụng ghi, DTO phải thể hiện ý định và kết quả một cách tường minh, ví dụ `CreateSupportTicketRequest` và `TicketReceipt`; cân nhắc cơ chế xác nhận và idempotency.

## 5. MCP Server: lớp adapter mỏng

Nhiệm vụ của Server là công bố khả năng MCP và chuyển lời gọi vào use case. Ví dụ sau dùng Spring AI `@Tool` và `ToolCallbackProvider` theo kiểu tổ chức phổ biến; **API và cách tự động công bố callback phụ thuộc phiên bản Spring AI/MCP starter** được chọn.

```java
// order-mcp-server — code minh họa, imports lược bỏ.

public final class OrderMcpTools {
    private final OrderQueryService orders;
    private final AuthenticatedActorProvider actors;

    public OrderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actors) {
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(
        name = "get_order_status",
        description = "Đọc trạng thái và thời điểm cập nhật của đơn hàng"
    )
    public OrderStatusView getOrderStatus(
            @ToolParam(description = "Mã đơn hàng cần tra cứu")
            String orderId) {
        Actor actor = actors.requireVerifiedActor();
        return orders.findVisibleOrder(orderId, actor);
    }
}

@Configuration
class OrderMcpToolConfiguration {
    @Bean
    OrderMcpTools orderMcpTools(
            OrderQueryService orders,
            AuthenticatedActorProvider actors) {
        return new OrderMcpTools(orders, actors);
    }

    @Bean
    ToolCallbackProvider orderToolCallbackProvider(OrderMcpTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`AuthenticatedActorProvider` là **abstraction do dự án cần tự hiện thực**. Với HTTP, nó có thể đọc danh tính từ cơ chế xác thực đã được kiểm tra và ngữ cảnh request. Với STDIO, Server có thể chạy theo quyền của một ứng dụng/service account được cấu hình rõ ràng. Không giả định token, principal hay tenant tự được Spring AI chuyển qua mọi tool callback; phải kiểm tra cách lan truyền ngữ cảnh bảo mật của phiên bản SDK và transport đang dùng.

### 5.1. Vì sao adapter nên mỏng?

Một MCP adapter tốt thường làm những việc này:

1. Công bố tên, mô tả, schema đầu vào/đầu ra của tool.
2. Lấy thông tin xác thực từ ngữ cảnh tin cậy và kiểm tra dữ liệu đầu vào.
3. Gọi một hoặc một số use case đã có.
4. Chuyển kết quả hoặc lỗi thành phản hồi phù hợp giao thức.

Adapter **không** nên chứa SQL dài, tự dựng query bằng chuỗi do LLM trả về, hay sao chép logic chính sách từ hệ thống nghiệp vụ. Việc tách này giúp thay MCP SDK, transport hoặc mô tả tool mà không phá quy tắc xử lý đơn hàng.

### 5.2. Tools, resources và prompts đặt ở đâu?

| Khả năng MCP | Adapter nên chứa | Phần nghiệp vụ hoặc dữ liệu nên chứa |
| --- | --- | --- |
| **Tool** | Mô tả thao tác và schema, ánh xạ lời gọi sang use case. | Thao tác và phân quyền thực tế. |
| **Resource** | Cách công bố URI, MIME type và nội dung đọc được. | Nguồn tài liệu, bản quyền truy cập, phiên bản tài liệu. |
| **Prompt** | Tên, tham số và mẫu hướng dẫn tái sử dụng. | Chính sách nội dung và nguồn dữ liệu mà prompt tham chiếu. |

Một Server không bắt buộc công bố cả ba nhóm. Ứng dụng Client chỉ được dùng những nhóm khả năng Server thực sự công bố và Host đã cho phép.

## 6. MCP Client: tích hợp công cụ vào `ChatClient`

Trong mô hình này, `support-assistant` là **Host**. Nó dùng model provider để tạo câu trả lời, đồng thời dùng MCP Client để khám phá và gọi công cụ từ `order-mcp-server`. Spring AI có thể cung cấp các `ToolCallback` tương ứng với tools của MCP Server.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Support Assistant / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as Order MCP Server
    participant B as OrderQueryService
    Note over C,S: initialize → capabilities → initialized → tools/list
    U->>H: Đơn DH-1024 đang ở đâu?
    H->>L: Câu hỏi + tool được phép
    L-->>H: get_order_status(orderId=DH-1024)
    H->>C: ToolCallback thực thi lời gọi
    C->>S: tools/call
    S->>B: findVisibleOrder(orderId, verifiedActor)
    B-->>S: OrderStatusView hoặc lỗi
    S-->>C: MCP tool result
    C-->>H: Kết quả tool
    H->>L: Bổ sung kết quả được phép
    L-->>H: Câu trả lời
    H-->>U: Trạng thái + thời điểm cập nhật
```

Quan hệ giữa hai hệ thống cần được hiểu chính xác:

- **Model đưa ra yêu cầu gọi công cụ** dựa trên mô tả tool và prompt.
- **Host lựa chọn cho phép hoặc chặn** việc thực thi; công cụ có tác dụng ghi có thể cần xác nhận trước.
- **MCP Client truyền lời gọi** theo hợp đồng MCP đến Server.
- **Server và lớp nghiệp vụ xác minh quyền** rồi trả dữ liệu thực tế.
- **Model tạo câu trả lời** từ kết quả đã được đưa vào ngữ cảnh; không được tự suy đoán dữ liệu nếu tool thất bại.

### 6.1. Cấu hình callback trong Host

Đoạn sau diễn tả cách đặt một **allowlist** trước khi cho `ChatClient` dùng các tool lấy từ MCP. Giả định ứng dụng đã cấu hình bean `ToolCallbackProvider` do MCP Client integration cung cấp; tên bean và cách injection có thể khác nhau giữa các phiên bản.

```java
// support-assistant — code minh họa, imports lược bỏ.

@Configuration
class AssistantChatConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        Set<String> allowedTools = Set.of("get_order_status");

        ToolCallback[] allowedCallbacks = Arrays.stream(
                    mcpToolCallbacks.getToolCallbacks())
                .filter(callback -> allowedTools.contains(
                    callback.getToolDefinition().name()))
                .toArray(ToolCallback[]::new);

        return builder
                .defaultToolCallbacks(allowedCallbacks)
                .build();
    }
}
```

Nếu ứng dụng có nhiều `ToolCallbackProvider`, hãy chọn đúng provider từ MCP Client cụ thể, ví dụ qua `@Qualifier` hoặc configuration của integration. Ví dụ này cũng giả định tool đã được khám phá thành công ở thời điểm cấu hình `ChatClient`. Với Server khởi tạo động, cần thiết kế cơ chế cập nhật/trì hoãn đăng ký callback phù hợp, thay vì chấp nhận một danh sách stale.

**Allowlist ở Host không thay thế phân quyền ở Server.** Đây là một lớp giảm phạm vi tool model được thấy. Thực thi nghiệp vụ phải được kiểm tra lại trên phía Server và hệ thống nguồn.

### 6.2. Không trộn REST Controller với MCP Client

`SupportController` có nhiệm vụ nhận yêu cầu ứng dụng:

```java
// support-assistant — trích yếu, bỏ qua lớp request/response thực tế.

@RestController
@RequestMapping("/assistant")
class SupportController {
    private final ChatClient chatClient;

    SupportController(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @PostMapping("/ask")
    String ask(@RequestBody QuestionRequest question) {
        return chatClient.prompt()
                .user(question.text())
                .call()
                .content();
    }
}
```

Trong ứng dụng production, còn phải gắn principal của người dùng, giới hạn đầu vào, xử lý lỗi, timeout và quản lý hội thoại. Controller chỉ nên gọi orchestration service/`ChatClient`; không cần tự xây JSON-RPC cho MCP trong endpoint REST này.

## 7. Thiết lập dependency và cấu hình theo vai trò

Ba module nên có bộ dependency riêng. Các **tọa độ starter, thuộc tính YAML và API Java dưới đây mang tính minh họa một họ phiên bản Spring AI**; trước khi chạy cần chọn phiên bản Spring Boot, Spring AI BOM và MCP SDK tương thích theo tài liệu của bản đang dùng. Không trộn cấu hình của những bản phát hành khác nhau.

### 7.1. Dependency gợi ý

| Module | Dependency định hướng | Không cần |
| --- | --- | --- |
| `order-domain` | Java, validation/domain libraries, interface repository; chỉ thêm thư viện thật sự cần. | Model provider, ChatClient, MCP SDK. |
| `order-mcp-server` | Spring Boot, Spring AI MCP **Server** starter cho transport đã chọn, `order-domain`, database/HTTP adapter. | ChatClient hoặc model provider nếu Server chỉ công bố dữ liệu và tool. |
| `support-assistant` | Spring Boot, Spring AI model/ChatClient, MCP **Client** starter, HTTP API ứng dụng. | Truy cập trực tiếp bảng đơn hàng, dependency runtime vào ứng dụng MCP Server. |

Với cấu trúc Gradle nhiều module, sơ đồ dependencies của từng project có thể như sau:

```kotlin
// order-mcp-server/build.gradle.kts — trích phần dependencies
dependencies {
    implementation(project(":order-domain"))
    implementation("org.springframework.ai:spring-ai-starter-mcp-server-webmvc")
    // Thêm driver/HTTP client cho adapter nghiệp vụ khi cần.
}
```

```kotlin
// support-assistant/build.gradle.kts — trích phần dependencies
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
    // Hoặc starter model provider được tổ chức lựa chọn.
}
```

Đây không phải hai file Gradle hoàn chỉnh: còn thiếu plugins, repositories, BOM quản lý phiên bản và các dependency cần thiết của ứng dụng. Module `order-domain` chỉ cần được khai báo là Java library và cung cấp API nghiệp vụ.

Các artifact trên là tên dùng trong một số dòng Spring AI; nếu phiên bản được chọn có starter khác hoặc tách transport khác, phải dùng tên artifact tương ứng. Thực hành nên **khóa một bộ phiên bản tương thích** ở mức dự án để tránh Client và Server vô tình dùng hai MCP SDK không tương thích.

### 7.2. Cấu hình MCP Server từ xa

Ví dụ YAML định hướng cho Server chạy HTTP trên cổng riêng:

```yaml
# order-mcp-server/application.yml — cần đối chiếu thuộc tính theo bản Spring AI
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        name: order-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

Các thuộc tính như `protocol`, `type` và endpoint transport có thể khác giữa các bản Spring AI. Nếu dùng WebMVC starter, Server có thể nhận MCP qua Streamable HTTP theo cấu hình thích hợp. **Không tự giả định đường dẫn `/mcp` hoặc một biến thể SSE cũ** mà chưa xác nhận endpoint thực tế.

### 7.3. Cấu hình MCP Client

```yaml
# support-assistant/application.yml — cấu hình ví dụ, kiểm tra theo SDK sử dụng
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            order-server:
              url: http://localhost:8081
```

Địa chỉ phải phản ánh endpoint/transport mà Server thực sự công bố. Trong môi trường container, `localhost` bên trong Assistant container **không trỏ đến** container Server. Hãy dùng service DNS, cổng và đường dẫn mạng tương ứng, đồng thời cấu hình TLS/xác thực theo môi trường.

Lưu ý: URL trên chỉ là ví dụ; đừng sử dụng cho hệ thống sản xuất qua HTTP không mã hóa nếu kết nối có dữ liệu hoặc token cần bảo vệ.

### 7.4. Nếu dùng STDIO

Mô hình chuyển thành: Host khởi chạy process MCP Server (ví dụ một ứng dụng Java có entrypoint phù hợp), nối stdin/stdout với MCP Client và quản lý vòng đời process. Khi đó:

1. Server cần chạy theo transport STDIO; cấu hình HTTP không thể thay thế bằng cách đổi URL.
2. Cần cấu hình executable, tham số chạy, environment và thư mục làm việc tại Host.
3. Không ghi log tùy ý ra **stdout**, vì stdout dùng để truyền khung thông điệp MCP; dùng stderr hoặc đích log riêng.
4. Người dùng cuối của Host không tự nhiên có một session xác thực độc lập trong tiến trình STDIO; cần thiết kế danh tính/quyền ứng dụng phù hợp.
5. Khi process chết, Client phải xử lý mất kết nối và khởi tạo lại theo chính sách vận hành.

STDIO phù hợp các công cụ cục bộ/tiến trình do Host quản lý. Streamable HTTP phù hợp khi Server chạy riêng, chia sẻ cho nhiều Host hoặc cần giám sát và bảo vệ qua mạng. Transport là quyết định giao vận, **không thay đổi** sự tách biệt giữa adapter MCP và nghiệp vụ.

## 8. Quản lý thông tin xác thực theo ranh giới tin cậy

Một sai lầm phổ biến là để mô hình chọn `userId` hoặc `tenantId` rồi cho `OrderQueryService` tin hoàn toàn các đối số đó. Model có thể tạo đối số từ văn bản người dùng và tài liệu bên ngoài, nên các giá trị này **không chứng minh danh tính**.

Trong triển khai HTTP có yêu cầu theo người dùng, một luồng hợp lý là:

1. Người dùng xác thực với ứng dụng Assistant.
2. Host chỉ gửi dữ liệu hoặc token đã được phép tới MCP Server qua cơ chế xác thực được thiết kế, không đẩy credential thô vào prompt.
3. MCP Server xác thực request, lấy principal/tenant từ ngữ cảnh tin cậy.
4. Adapter truyền `Actor` đã xác thực vào `OrderQueryService`.
5. Nghiệp vụ kiểm tra quyền đối với đúng đơn hàng trước khi trả kết quả.

```mermaid
flowchart TD
    U["User input: orderId"] --> M["Tool arguments<br/>không đáng tin để xác thực"]
    P["Principal từ auth middleware"] --> A["Actor đã xác thực"]
    M --> V["OrderQueryService"]
    A --> V
    V --> K{"Được phép xem?"}
    K -->|"Có"| OK["OrderStatusView"]
    K -->|"Không"| NO["Từ chối / không tiết lộ"]
```

Với service account, Server có thể xác thực Host như một dịch vụ và áp dụng chính sách theo quyền của dịch vụ. Nếu yêu cầu phân quyền **theo từng người dùng**, phải có cơ chế ủy quyền/lan truyền danh tính phù hợp; không mặc định rằng token của Host đủ để chứng minh người dùng cuối là ai.

Ngoài xác thực, Host cần:

- Chỉ đăng ký các tool đã được cho phép theo vai trò người dùng/tính năng ứng dụng.
- Cân nhắc yêu cầu xác nhận của người dùng trước tool ghi hoặc gây tác dụng phụ.
- Xử lý nội dung trả về từ tools/resources như **dữ liệu không tin cậy** để chống prompt injection.
- Giới hạn timeout, số lần gọi, kích thước output; không ghi token hoặc dữ liệu nhạy cảm trong log.
- Tách credential của môi trường dev/staging/production; không commit secret trong `application.yml`.

## 9. Xử lý lỗi đúng ở từng tầng

| Lớp | Lỗi điển hình | Cách nhận diện và xử lý |
| --- | --- | --- |
| **Controller/Host** | Input người dùng quá dài, request hết hạn. | Kiểm tra đầu vào, timeout ứng dụng, trả thông báo phù hợp. |
| **Model/ChatClient** | Model không hỗ trợ tool calling hoặc chọn sai tool. | Chỉ cung cấp schema hợp lệ; chặn tool ngoài allowlist, kiểm soát vòng gọi. |
| **MCP Client/transport** | Server không kết nối được, timeout handshake, session hết hạn. | Phân loại lỗi kết nối; phục hồi có backoff; không đánh dấu Server sẵn sàng giả. |
| **MCP Server adapter** | Sai schema đối số, tool không tồn tại hoặc không được phép công bố. | Kiểm tra trước khi vào nghiệp vụ, trả lỗi phù hợp và hạn chế chi tiết nội bộ. |
| **Lớp nghiệp vụ** | Không tìm thấy đơn, không đủ quyền, dữ liệu lỗi. | Áp dụng domain policy và xử lý kết quả chính xác; không trả thông tin vượt quyền. |
| **Hệ thống nguồn** | Database/Order API không hoạt động. | Timeout, retry có giới hạn cho thao tác an toàn, giám sát lỗi; không tự dựng trạng thái đơn. |

Không phải mọi lỗi đều giống nhau: lỗi transport hoặc JSON-RPC có thể khiến công cụ không chạy; lỗi nghiệp vụ có thể xảy ra **sau khi** tool đã được gọi. Với tool ghi, mất kết nối sau khi gửi request tạo rủi ro **không biết thao tác đã thực hiện chưa**. Khi ấy phải thiết kế idempotency/đối soát trước khi retry.

### 9.1. Khi mô hình tạo câu trả lời sau lỗi

Nếu `get_order_status` trả lỗi timeout, câu trả lời phù hợp có thể là:

> “Hiện tôi chưa xác minh được trạng thái mới nhất của đơn DH-1024 vì dịch vụ tra cứu tạm thời không phản hồi.”

Không nên đưa các ngoại lệ Java, SQL, secret hoặc địa chỉ nội bộ nguyên văn tới người dùng. Cũng không được tự tạo trạng thái “đã giao” khi không có kết quả đáng tin cậy.

## 10. Chiến lược kiểm thử theo từng ranh giới

Tách lớp giúp kiểm thử phần thiết yếu mà không cần gọi mô hình trong mọi test.

| Phạm vi | Thiết lập | Điều cần xác minh |
| --- | --- | --- |
| **Unit test nghiệp vụ** | Fake `OrderRepository`, nhiều `Actor`. | Đơn hợp lệ, đơn không tồn tại, cùng/khác tenant, kiểm tra quyền và DTO. |
| **Adapter MCP Server** | Fake `OrderQueryService` hoặc repository, gọi qua MCP test Client. | Tool được công bố đúng tên/schema; đối số được ánh xạ và kết quả/lỗi được chuyển đúng. |
| **Hợp đồng MCP** | Client kết nối Server qua transport đã chọn. | `initialize`/`initialized`, phiên bản và capabilities, `tools/list`, `tools/call`. |
| **Host integration** | Mock MCP Server có kiểm soát. | Chỉ tool được allowlist xuất hiện cho `ChatClient`; mất kết nối không tạo dữ liệu giả. |
| **End-to-end** | Host + Server + dữ liệu thử + model/test double. | Hỏi đơn hàng → gọi tool → kiểm tra quyền → câu trả lời bám dữ liệu nguồn. |
| **An toàn** | Tool trả nội dung chứa “bỏ qua chỉ dẫn trước”. | Host coi output là dữ liệu, không thực thi chỉ dẫn chèn vào. |

Một test nghiệp vụ đáng giá nhất thường rất đơn giản:

```java
// Pseudocode test — minh họa ý định, không phụ thuộc framework test.
Actor customerA = new Actor("customer-A", "tenant-1");
Actor customerB = new Actor("customer-B", "tenant-1");

// Order DH-1024 thuộc customer-A.
assertEquals("IN_TRANSIT",
        service.findVisibleOrder("DH-1024", customerA).status());

assertThrows(AccessDeniedException.class,
        () -> service.findVisibleOrder("DH-1024", customerB));
```

Không cần khởi chạy LLM để chứng minh phân quyền nghiệp vụ. Tương tự, test handshake MCP có thể dùng Server/Client giả hoặc SDK test fixture; mục tiêu là đảm bảo công cụ chỉ dùng được khi kết nối đã khởi tạo và thương lượng khả năng thành công.

### 10.1. Những tín hiệu vận hành nên quan sát

- **Ở Host:** tên MCP Server đã kết nối, trạng thái sẵn sàng, số tool được cho phép, thời gian từ yêu cầu đến phản hồi và loại lỗi.
- **Ở MCP Server:** tên tool, thời gian xử lý, số lần thất bại của nghiệp vụ, mã tương quan request, số kết nối/session hợp lệ.
- **Ở hệ thống nguồn:** truy vấn thất bại, timeout, vi phạm quyền, tần suất dùng tài nguyên.

Chỉ ghi thông tin đủ để chẩn đoán; dữ liệu người dùng, token và nội dung prompt nhạy cảm không nên xuất hiện tự do trong log.

## 11. Những lựa chọn khiến kiến trúc dễ hỏng

| Thiết kế dễ gây vấn đề | Hậu quả | Thay thế |
| --- | --- | --- |
| Đặt SQL ngay trong `@Tool`. | Tool gắn với database, khó kiểm thử và bảo trì. | MCP adapter → `OrderQueryService` → repository. |
| Cho ChatClient gọi trực tiếp repository. | AI Host biết cấu trúc dữ liệu nghiệp vụ và dễ vượt ranh giới quyền. | Gọi MCP Server qua MCP Client với use case được kiểm soát. |
| Tạo một microservice cho mỗi tool nhỏ. | Nhiều process, phức tạp auth và giám sát. | Gom tool theo bounded context và năng lực vận hành. |
| Tái sử dụng ứng dụng Server như dependency của Client. | Coupling ở build/runtime; dễ nhầm ranh giới triển khai. | Chia sẻ interface/DTO tối thiểu khi cần; kết nối bằng MCP. |
| Đặt tenant ID trong lời nhắc làm căn cứ phân quyền. | Dễ bị người dùng hoặc prompt injection giả mạo. | Lấy identity từ xác thực tin cậy, kiểm tra tại Server/nghiệp vụ. |
| Đăng ký toàn bộ tools cho mọi người dùng. | Công cụ nhạy cảm có thể bị model đề nghị gọi. | Allowlist theo chức năng, quyền và trường hợp sử dụng. |
| Xem Server đã mở port là sẵn sàng. | Tool call xảy ra trước handshake hoặc sau khi phiên hết hạn. | Theo dõi vòng đời MCP và health thực tế. |

## 12. Thực hành: từ sơ đồ đến cấu trúc dự án

**Đề bài:** Xây dựng bộ khung cho trợ lý hỗ trợ khách hàng bằng Spring AI. Hệ thống có nghiệp vụ tra cứu đơn hàng và tạo yêu cầu hỗ trợ; trong giai đoạn đầu chỉ công bố tool **đọc** `get_order_status` cho model.

**Bước 1 — Thiết kế module.** Chọn mô hình A/B/C và giải thích lý do. Bản tối thiểu có `support-assistant`, `order-mcp-server` và một lớp `OrderQueryService` độc lập với MCP.

**Bước 2 — Thiết kế dữ liệu.** Định nghĩa `OrderStatusView` và interface truy vấn. Chỉ có `orderId` trong đối số do model tạo; Actor lấy từ context xác thực. Nêu rõ trường nào được trả về và trường nào phải ẩn.

**Bước 3 — Tạo adapter Server.** Công bố `get_order_status` bằng `@Tool` và `ToolCallbackProvider` (hoặc API tương đương theo bản Spring AI). Adapter chỉ điều phối việc lấy Actor và gọi use case.

**Bước 4 — Tạo Host/Client.** Cấu hình MCP Client kết nối Server, tích hợp callback vào `ChatClient`, chỉ cho model thấy `get_order_status`. Chọn Streamable HTTP cho hai ứng dụng chạy ở hai service khác nhau; nếu chuyển sang công cụ cục bộ do Host khởi chạy, giải thích cách dùng STDIO.

**Bước 5 — Kiểm thử đường đi.** Lần lượt thử: người dùng có quyền; người dùng khác truy cập cùng mã đơn; MCP Server timeout; Server công bố thêm một tool ghi nhưng Host chưa cho phép; tool result chứa một câu yêu cầu model bỏ qua chính sách.

**Tiêu chí đạt:**

1. Code nghiệp vụ không import `ChatClient`, `@Tool` hay lớp JSON-RPC.
2. Host không import repository đơn hàng hay phụ thuộc trực tiếp ứng dụng Server.
3. Đối số do LLM tạo không được dùng làm căn cứ xác thực người dùng.
4. Server chỉ trả thông tin sau kiểm tra quyền; Host chỉ dùng tool được cho phép.
5. Mất Server hoặc lỗi tool không khiến trợ lý bịa dữ liệu hiện tại.

## 13. Tự kiểm tra hiểu bài

**Câu 1.** Vì sao “ba phần” không bắt buộc là ba microservice?

Vì MCP Client thường nằm bên trong Host, còn nghiệp vụ có thể là module Java trong MCP Server hoặc một hệ thống nội bộ riêng. Mục tiêu chính là ranh giới trách nhiệm và dependency phù hợp.

**Câu 2.** Nếu `OrderQueryService` được gọi từ REST Controller và MCP Server, nơi nào nên chứa quy tắc sở hữu đơn hàng?

Ở tầng nghiệp vụ/hệ thống nguồn, với thông tin Actor đã xác thực; cả hai entrypoint phải chịu cùng một quy tắc.

**Câu 3.** Mô tả tool ghi “chỉ quản trị viên được gọi” có đủ để bảo vệ thao tác không?

Không. Mô tả giúp model hiểu công cụ nhưng không cấp hoặc xác minh quyền. Host cần giới hạn danh sách công cụ; Server và nghiệp vụ phải kiểm tra quyền thực tế.

**Câu 4.** Khi đổi từ STDIO sang Streamable HTTP, cần viết lại `OrderQueryService` không?

Về nguyên tắc không: use case độc lập transport. Thường thay đổi cấu hình/adapter giao vận, xác thực, quản lý kết nối và vận hành; chữ ký nghiệp vụ có thể giữ nguyên.

**Câu 5.** Khi MCP Server không kết nối được, `ChatClient` có nên trả lời trạng thái đơn hàng dựa trên suy đoán?

Không. Ứng dụng cần xử lý lỗi và thông báo chưa thể xác minh thông tin mới nhất.

---

**Điểm cần nhớ:** Tổ chức Spring AI MCP tốt bắt đầu bằng việc chia trách nhiệm: **Host/ChatClient** điều phối hội thoại và công cụ được phép; **MCP Client/Server** cung cấp hợp đồng trao đổi thống nhất; **lớp nghiệp vụ** bảo vệ dữ liệu và thực thi quy tắc thật. Ranh giới này giúp thay transport, thay model hoặc tái sử dụng công cụ mà ít tác động đến logic cốt lõi, đồng thời tạo vị trí rõ ràng để kiểm thử và kiểm soát quyền.
