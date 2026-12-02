# Vị trí của Spring AI, MCP Java SDK và Spring Boot Starters

Trong một ứng dụng Java có sử dụng mô hình ngôn ngữ lớn (LLM), câu hỏi “làm thế nào để AI gọi được hệ thống nghiệp vụ?” thực chất liên quan đến nhiều lớp khác nhau. **Spring AI** giúp ứng dụng làm việc với mô hình và công cụ theo mô hình lập trình Spring; **Model Context Protocol (MCP)** quy định cách một ứng dụng AI trao đổi với hệ thống cung cấp công cụ, tài nguyên và prompt; **MCP Java SDK** hiện thực giao thức đó ở cấp Java; **Spring Boot Starters** cấu hình và kết nối các thành phần để ứng dụng Spring Boot triển khai nhanh hơn.

Bài học thuộc chương *Tổng quan và kiến trúc Spring AI MCP*, tập trung xác định ranh giới trách nhiệm của từng lớp, cách chúng phối hợp khi tạo MCP Server và Client, và hệ quả của lựa chọn này với transport, phân quyền và kiểm thử. Hiểu đúng các lớp giúp tránh nhầm lẫn giữa một phương thức Java có gắn `@Tool`, một công cụ được công bố qua MCP, và việc LLM thực sự được phép gọi công cụ đó.

## 1. Bức tranh tổng thể: từ ChatClient đến hệ thống nghiệp vụ

Xét ứng dụng hỗ trợ khách hàng cần trả lời câu hỏi “Đơn DH-42 đã được giao chưa?”. Mô hình ngôn ngữ không trực tiếp truy vấn cơ sở dữ liệu đơn hàng. Ứng dụng có thể cho mô hình sử dụng một công cụ tra cứu do hệ thống đơn hàng công bố qua MCP.

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng AI Spring Boot<br/>ChatClient + ChatModel"]
    H <--> LLM["Mô hình ngôn ngữ"]
    H --> A["Bộ thích ứng MCP của Spring AI<br/>ToolCallback"]
    A --> C["MCP Java SDK<br/>Client"]
    C <-->|"MCP qua transport<br/>STDIO hoặc HTTP"| S["MCP Java SDK<br/>Server"]
    S --> B["MCP Server Spring Boot<br/>Spring Boot Starter"]
    B --> T["Công cụ nghiệp vụ<br/>OrderService"]
    B --> R["Resource / Prompt<br/>nếu được công bố"]
```

Sơ đồ biểu diễn các **vai trò logic**, không bắt buộc mỗi ô là một tiến trình độc lập. MCP Server có thể là một tiến trình Java chạy cục bộ qua STDIO hoặc một dịch vụ riêng truy cập qua HTTP. Spring AI MCP tích hợp vào ứng dụng ở phía Client hoặc Server; Spring Boot Starters giúp tạo và nối những đối tượng tương ứng bằng cơ chế tự cấu hình của Spring Boot.

Đường đi cơ bản gồm hai giai đoạn:

1. **Khởi tạo và khám phá:** MCP Client thiết lập kết nối với MCP Server, thực hiện bắt tay (`initialize`), trao đổi khả năng hỗ trợ, rồi truy vấn danh sách công cụ nếu cần (`tools/list`). Tương tự, Client có thể khám phá resources và prompts khi Server hỗ trợ các khả năng đó.
2. **Gọi công cụ khi có yêu cầu:** ChatClient gửi ngữ cảnh cho mô hình. Khi mô hình đề xuất sử dụng một công cụ, bộ thực thi của Spring AI chuyển lời gọi qua MCP Client; MCP Server kiểm tra yêu cầu, gọi dịch vụ nghiệp vụ và trả kết quả. Ứng dụng có thể đưa kết quả trở lại mô hình để tạo câu trả lời.

**Điểm mấu chốt:** mô hình đưa ra đề xuất sử dụng công cụ dựa trên thông tin mô tả và ngữ cảnh; **ứng dụng và MCP Server** mới là các thành phần phải quyết định công cụ nào được phép chạy, với tham số nào và dưới quyền của ai.

## 2. Mỗi thành phần chịu trách nhiệm gì?

| Thành phần | Trách nhiệm chính | Ví dụ trong hệ thống đơn hàng |
| --- | --- | --- |
| **Spring AI** | Cung cấp `ChatClient`, `ChatModel`, khái niệm tool calling, `ToolCallback` và các tích hợp ứng dụng AI | Gửi câu hỏi cho mô hình, đưa kết quả gọi tool vào hội thoại |
| **MCP (giao thức)** | Định nghĩa hợp đồng trao đổi giữa Client và Server, các capability và thao tác tools/resources/prompts | Quy ước Client có thể liệt kê công cụ và gọi `tools/call` |
| **MCP Java SDK** | Cài đặt giao thức MCP cho Java: Client/Server, phiên giao tiếp, thông điệp, transport, xử lý request/response | Gửi yêu cầu MCP, nhận kết quả và lỗi từ Server |
| **Tích hợp Spring AI MCP** | Kết nối khái niệm tool của Spring AI với MCP và hỗ trợ khai báo khả năng MCP từ ứng dụng Spring AI | Chuyển tool công bố bởi MCP Server thành `ToolCallback` để dùng với ChatClient |
| **Spring Boot Starters** | Đưa các dependency cần thiết vào ứng dụng và tự cấu hình Client/Server, transport, lifecycle, bean tích hợp theo cấu hình | Khởi tạo MCP Server hoặc các MCP Client connection từ `application.yml` |
| **Mã nghiệp vụ** | Truy cập dữ liệu, áp dụng quy tắc, xác thực/phân quyền, bảo đảm tác động phụ đúng đắn | `OrderService` chỉ trả dữ liệu đơn hàng người gọi được phép xem |

### Spring AI: lớp điều phối ở phía ứng dụng AI

Spring AI cho phép viết ứng dụng xoay quanh `ChatClient` và mô hình mà không phải tự xử lý toàn bộ giao tiếp riêng của từng nhà cung cấp mô hình. Khái niệm `ToolCallback` cung cấp một giao diện thống nhất để ứng dụng công bố khả năng gọi hàm cho mô hình. Các công cụ đó có thể được triển khai ngay trong tiến trình ứng dụng hoặc do MCP Server từ xa cung cấp.

Spring AI có thể hoạt động **không dùng MCP** khi các tool hoàn toàn nội bộ. MCP trở nên hữu ích khi công cụ cần được chia sẻ giữa nhiều ứng dụng AI, khi muốn tách quyền sở hữu nghiệp vụ khỏi vòng đời ứng dụng chat, hoặc khi Client và Server cần phối hợp qua một hợp đồng chung.

### MCP Java SDK: lớp giao thức

MCP Java SDK triển khai giao thức MCP trong hệ sinh thái Java. SDK cung cấp các thành phần Client/Server, kiểu dữ liệu và cơ chế xử lý thông điệp, đồng thời triển khai transport tương ứng. Với SDK, một chương trình Java thuần vẫn có thể xây dựng MCP Server hoặc Client mà không cần Spring Boot hay `ChatClient`.

SDK không quyết định mô hình nào sẽ được gọi, không viết logic tra cứu đơn hàng và không tự cấp quyền xem dữ liệu. Trách nhiệm đó thuộc ứng dụng host và các dịch vụ phía Server.

### Spring AI MCP: lớp kết nối giữa hai thế giới

Spring AI sử dụng các thành phần tích hợp MCP để biến công cụ phát hiện qua Client thành những callback có thể cung cấp cho ChatClient. Theo hướng ngược lại, các tool nghiệp vụ khai báo theo cơ chế Spring AI có thể được đưa vào MCP Server để Client bên ngoài nhìn thấy qua giao thức.

Sự chuyển đổi này liên quan đến **tên công cụ, mô tả, JSON schema của tham số và định dạng kết quả**. Nó không đồng nghĩa với việc mọi method Java hay mọi Spring bean đều tự động trở thành công cụ công khai.

### Spring Boot Starters: lớp lắp ráp và vận hành

Starter là tập dependency đi cùng auto-configuration: tạo Client/Server và transport bean phù hợp, nhận cấu hình từ môi trường, quản lý lifecycle và phối hợp với Spring container. Starter giúp rút bớt mã khởi tạo SDK nhưng các đối tượng MCP ở tầng dưới vẫn thực hiện giao thức.

Phân biệt ba thao tác thường bị gộp thành một:

- **Khai báo method nghiệp vụ:** lập trình viên định nghĩa chức năng của một công cụ.
- **Công bố thành MCP tool:** MCP Server đăng ký tên, mô tả và schema, rồi xử lý lời gọi của Client.
- **Cho ChatClient sử dụng:** phía ứng dụng AI kết nối MCP Server và đưa callback thích hợp vào luồng tool calling.

Có thể hoàn thành thao tác đầu mà chưa hoàn thành hai thao tác sau.

## 3. MCP Server và MCP Client nằm ở đâu?

**MCP Server** là bên cung cấp capability. Server sở hữu hoặc đại diện cho công cụ, resource và prompt, đồng thời quyết định cách đáp ứng các yêu cầu. Ví dụ, một MCP Server của bộ phận đơn hàng có thể công bố tool `lookup_order_status` và resource `orders-policy://shipping`.

**MCP Client** là thành phần duy trì phiên MCP với một Server cụ thể. Một ứng dụng AI đóng vai trò **host** có thể tạo nhiều Client, mỗi Client kết nối đến một Server khác nhau: đơn hàng, kho, vận chuyển. Cần phân biệt host (ứng dụng điều phối người dùng và mô hình) với MCP Client (đầu mối giao thức đối với một Server).

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Host as Spring AI / ChatClient
    participant Model as LLM
    participant Client as MCP Java Client
    participant Server as MCP Java Server
    participant Service as OrderService

    Note over Client,Server: Kết nối, initialize và khám phá capability
    Client->>Server: tools/list
    Server-->>Client: Tên, mô tả, input schema
    User->>Host: "Đơn DH-42 đang ở đâu?"
    Host->>Model: Câu hỏi + công cụ khả dụng
    Model-->>Host: Yêu cầu lookup_order_status("DH-42")
    Host->>Client: ToolCallback gọi công cụ
    Client->>Server: tools/call + tham số
    Server->>Service: Tra cứu và kiểm tra quyền
    Service-->>Server: Trạng thái đơn hàng
    Server-->>Client: Kết quả hoặc lỗi có cấu trúc
    Client-->>Host: Kết quả tool
    Host->>Model: Kết quả phục vụ trả lời
    Model-->>Host: Câu trả lời
    Host-->>User: Thông tin trạng thái
```

Trong thực tế, khám phá tool có thể được thực hiện và làm mới theo lifecycle của Client, không nhất thiết trước từng câu hỏi. Phiên bản giao thức và khả năng Server công bố quyết định những phương thức nào có thể sử dụng.

### Ba loại capability chính

| Capability MCP | Chức năng | Khi sử dụng |
| --- | --- | --- |
| **Tools** | Công bố thao tác có tên, mô tả, schema đầu vào và kết quả. Client gọi qua `tools/call` | Tra cứu đơn, tính cước, lập phiếu hỗ trợ; đặc biệt lưu ý với thao tác ghi |
| **Resources** | Cung cấp nội dung được định danh bằng URI; Client chủ động đọc theo khả năng Server hỗ trợ | Tài liệu chính sách, metadata nghiệp vụ, tập dữ liệu tham chiếu |
| **Prompts** | Cung cấp mẫu prompt có thể nhận đối số; Client truy xuất để sử dụng trong luồng hội thoại | Mẫu phân tích sự cố, hướng dẫn kiểm tra đơn hàng |

Cả ba capability đều đi qua MCP nhưng **không có cùng cơ chế sử dụng trong ChatClient**. Tool có thể được chuyển thành `ToolCallback` để mô hình yêu cầu gọi; resource và prompt thường cần mã ứng dụng chủ động khám phá, đọc/chọn và đưa vào ngữ cảnh phù hợp. Chỉ kết nối MCP Server không bảo đảm mọi resource và prompt của Server sẽ tự xuất hiện trong lời nhắc gửi cho mô hình.

## 4. Chọn dependency và transport theo vai trò

Các tên artifact sau minh họa họ starter phổ biến của Spring AI; cần chọn phiên bản Spring AI, Spring Boot và MCP Java SDK **tương thích trong cùng dòng phát hành**, ưu tiên BOM và tài liệu của phiên bản dự án đang dùng.

| Thành phần cần xây dựng | Starter thường dùng | Trường hợp phù hợp |
| --- | --- | --- |
| MCP Server dùng **STDIO** | `spring-ai-starter-mcp-server` | Tiến trình công cụ được host chạy cục bộ |
| MCP Server chạy **Spring MVC** | `spring-ai-starter-mcp-server-webmvc` | Công bố endpoint MCP HTTP trong ứng dụng Spring MVC |
| MCP Server chạy **Spring WebFlux** | `spring-ai-starter-mcp-server-webflux` | Công bố endpoint MCP HTTP trong ứng dụng reactive |
| MCP Client cơ bản | `spring-ai-starter-mcp-client` | Kết nối và quản lý MCP Client trong Spring Boot, thường dùng cấu hình STDIO |
| MCP Client với WebFlux transport | `spring-ai-starter-mcp-client-webflux` | Ứng dụng cần kết nối MCP Server qua transport HTTP/reactive tương ứng |

**STDIO** trao đổi thông điệp qua luồng chuẩn của tiến trình. Host thường khởi chạy Server như một subprocess, thích hợp cho công cụ cục bộ, môi trường phát triển hoặc ứng dụng desktop. Không nên ghi log tùy ý ra `stdout` của một MCP Server STDIO vì có thể làm hỏng luồng thông điệp giao thức; sử dụng `stderr` hoặc hệ thống ghi log phù hợp.

**Streamable HTTP** phù hợp với Server triển khai qua mạng, cần tích hợp reverse proxy, bảo mật kênh truyền và hạ tầng vận hành HTTP. **HTTP+SSE** xuất hiện ở các triển khai MCP trước đây và vẫn cần lưu ý khi tích hợp hệ thống cũ; cách cấu hình và mức hỗ trợ phụ thuộc phiên bản SDK/Starter. Hai đầu kết nối phải thống nhất transport và endpoint. Việc dùng WebMVC hay WebFlux quyết định cách ứng dụng Spring tiếp nhận request, còn định dạng thông điệp MCP được SDK và transport xử lý.

| Tiêu chí | STDIO | HTTP (ưu tiên Streamable HTTP khi được hỗ trợ) |
| --- | --- | --- |
| Vị trí Server | Thường là subprocess cục bộ | Dịch vụ cục bộ hoặc qua mạng |
| Quản lý tiến trình | Host khởi chạy, giám sát và kết thúc | Hệ thống triển khai và vận hành dịch vụ |
| Xác thực | Chủ yếu dựa trên quyền tiến trình và môi trường chạy; vẫn phải kiểm soát quyền nghiệp vụ | Cần thiết kế xác thực, phân quyền, bảo vệ endpoint và truyền danh tính |
| Khả năng chia sẻ | Thuận tiện cho một host cục bộ | Phù hợp khi nhiều host cần truy cập chung |
| Lỗi đặc trưng | Sai executable, biến môi trường, subprocess chết, log làm nhiễu stdout | Sai URL/transport, lỗi mạng, timeout, 401/403, proxy cắt kết nối |

Đối với hệ thống nội bộ đã có `OrderService` chạy trên Spring MVC, việc đặt MCP Server cùng dịch vụ hoặc đặt trước nó một adapter MVC thường dễ vận hành. Đối với tiện ích phát triển chạy trên máy cá nhân, STDIO thường có ít cấu hình mạng hơn. Lựa chọn cuối cùng còn phụ thuộc topology triển khai, bảo mật và version thực tế.

## 5. Ví dụ tối giản: công bố tool bằng Spring Boot

Giả sử xây dựng một MCP Server cho ứng dụng tra cứu trạng thái đơn hàng. Ví dụ tập trung vào ranh giới giữa method Java, Spring AI tool và MCP Server; dữ liệu trả về chỉ là dữ liệu minh họa.

### Bước 1 — Thêm starter phía Server

Với dự án Spring Boot MVC và Maven, dependency MCP có thể khai báo như sau; phiên bản được quản lý bởi BOM tương ứng của dự án:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

Ngoài dependency trên, ứng dụng cần các dependency Spring Boot và Web liên quan theo phiên bản đã chọn. Việc chọn MVC, WebFlux hay STDIO starter phải phù hợp transport mong muốn.

### Bước 2 — Viết chức năng nghiệp vụ và khai báo tool

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    @Tool(description = "Tra cứu trạng thái giao hàng theo mã đơn hàng")
    public OrderStatus lookupOrderStatus(
            @ToolParam(description = "Mã đơn hàng, ví dụ DH-42") String orderId) {

        // Dữ liệu giả lập cho bài học.
        // Hệ thống thật phải kiểm tra quyền trước khi đọc đơn hàng.
        String status = "DH-42".equals(orderId) ? "ĐANG_GIAO" : "KHÔNG_TÌM_THẤY";
        return new OrderStatus(orderId, status);
    }

    public record OrderStatus(String orderId, String status) {}
}
```

`@Tool` cung cấp mô tả cho lớp Spring AI tool calling. `@ToolParam` diễn giải ý nghĩa đầu vào để tạo thông tin công cụ rõ ràng hơn. Mã nghiệp vụ thật nên nằm trong service riêng, đồng thời kiểm tra dữ liệu đầu vào, người gọi và quyền truy cập tại Server.

### Bước 3 — Đăng ký công cụ với Spring

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools())
                .build();
    }
}
```

`MethodToolCallbackProvider` là một cách đưa method có khai báo `@Tool` vào hệ thống callback của Spring AI. Khi MCP Server auto-configuration của starter phiên bản đang dùng thu nhận các callback này, Server có thể công bố chúng dưới dạng MCP tools. Cần kiểm tra mô tả và schema thực tế qua `tools/list`; việc có bean chưa đủ để chứng minh bên ngoài đã nhìn thấy công cụ.

Cấu hình nhận diện Server có thể bắt đầu từ:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
```

`SYNC` mô tả kiểu xử lý phía Server trong các phiên bản hỗ trợ thuộc tính này; nó không thay thế cấu hình transport. Với HTTP, cần chọn đúng giao thức/endpoint mà phiên bản Starter hỗ trợ và cấu hình bảo mật trước khi mở cho Client khác kết nối. Tên property cụ thể cho chế độ HTTP có thể thay đổi theo dòng phiên bản Spring AI/MCP, nên đối chiếu reference của dependency được khóa trong dự án.

### Bước 4 — Tạo một MCP Client kết nối Server

Ví dụ sau mô tả trường hợp **Server chạy như subprocess STDIO**. Dự án Client dùng starter `spring-ai-starter-mcp-client` và có thể cấu hình một kết nối:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
```

Ứng dụng phía Client phải có Java trên `PATH` và file JAR ở đúng vị trí. Với ví dụ STDIO này, Server cần được đóng gói/chạy theo cấu hình STDIO, thường sử dụng starter Server tương ứng; một Server WebMVC chỉ mở HTTP endpoint không tự trở thành STDIO Server khi chạy dưới lệnh trên. Khi triển khai HTTP thay cho STDIO, dùng starter và thuộc tính connection tương ứng với transport được Server công bố.

Nếu ứng dụng Client cũng dùng Spring AI `ChatClient`, cấu trúc nối tool vào chat có dạng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder,
                                 ToolCallbackProvider mcpTools) {
        return builder
                .defaultToolCallbacks(mcpTools)
                .build();
    }
}
```

Đoạn cấu hình này giả định MCP Client starter cung cấp bean `ToolCallbackProvider` chứa các tool đã phát hiện và ứng dụng đã cấu hình một `ChatModel`. Nếu ứng dụng có nhiều `ToolCallbackProvider`, phải chọn đúng bean MCP hoặc kết hợp callback một cách tường minh. Với SDK thuần, ứng dụng cũng có thể tạo `McpSyncClient`/`McpAsyncClient` và bộ thích ứng callback theo API của phiên bản đang sử dụng.

**Lưu ý tính thực thi:** các đoạn code minh họa hai kiểu triển khai độc lập (Server WebMVC và Client STDIO). Để chạy end-to-end cần thống nhất **một** transport ở cả hai phía: hoặc dùng Server STDIO phù hợp YAML Client ở trên, hoặc đổi Client sang kết nối HTTP phù hợp Server WebMVC. Chọn phiên bản dependency và cấu hình model trước khi thực thi. Điều này giúp phân biệt bài toán đăng ký tool với bài toán kết nối mạng.

## 6. Tool, resource và prompt đi qua lớp nào?

MCP Server có thể công bố cùng lúc nhiều capability nhưng Spring AI hỗ trợ chúng theo các đường tiêu thụ khác nhau.

**Với tool:** chương trình Server đăng ký tool handler; SDK diễn đạt nó thành mô tả và schema trong `tools/list`; MCP Client nhận metadata, lớp tích hợp Spring AI chuyển thành callback; ChatClient có thể cho mô hình gọi callback đó. Đây là tuyến tích hợp trực tiếp nhất cho kịch bản hỏi đáp gắn với hành động nghiệp vụ.

**Với resource:** Server công bố URI và nội dung hoặc danh mục resource; Client phát hiện và đọc bằng API MCP tương ứng. Ứng dụng quyết định thời điểm nào nên lấy resource, có được đưa nội dung đó vào prompt hay index tìm kiếm hay không, và cần lọc quyền truy cập thế nào. Resource không tự động trở thành “bộ nhớ” của mô hình.

**Với prompt:** Server công bố tên prompt, mô tả và những đối số được chấp nhận. Client có thể lấy mẫu prompt, sau đó ứng dụng lựa chọn nơi gắn vào luồng tương tác với mô hình. Prompt do Server cung cấp là dữ liệu đầu vào cần xem xét nguồn gốc và mức độ tin cậy, đặc biệt nếu Server nằm ngoài ranh giới bảo mật của ứng dụng.

Ví dụ thiết kế cho nghiệp vụ đơn hàng:

| Nhu cầu | MCP capability | Cách Client sử dụng |
| --- | --- | --- |
| “Kiểm tra DH-42 đã giao chưa?” | Tool `lookup_order_status` | Cho mô hình gọi khi được phép, trả kết quả thực tế |
| “Xem chính sách thời gian giao hàng” | Resource `orders-policy://shipping` | Ứng dụng đọc nội dung có quyền truy cập rồi đưa vào ngữ cảnh |
| “Tạo dàn ý phản hồi khi giao hàng trễ” | Prompt `late_delivery_reply` | Client lấy template, điền đối số đã xác thực rồi đưa vào quy trình tạo phản hồi |

Phân loại này giúp chọn đúng mức trừu tượng: công việc có tham số và kết quả thực thi phù hợp tool; tài liệu cần tra cứu phù hợp resource; khuôn mẫu tương tác phù hợp prompt.

## 7. Ranh giới phân quyền và độ tin cậy

MCP tạo hợp đồng truy cập thống nhất nhưng không tự bảo đảm ứng dụng đủ an toàn. Khi công bố công cụ, cần xem việc gọi tool tương đương một API nghiệp vụ thực sự.

1. **Xác thực và phân quyền tại Server:** các tool đọc hay sửa đơn hàng phải xác định người dùng/tenant và đối chiếu quyền trên tài nguyên. Việc mô hình có nhìn thấy tên tool không đồng nghĩa với được quyền thực thi tool.
2. **Giới hạn công cụ phía host:** chỉ đưa vào `ChatClient` những tool cần cho luồng hiện tại, tránh trao cho mô hình khả năng ghi/xóa không cần thiết. Với thao tác tác động lớn, có thể yêu cầu xác nhận của người dùng trước khi thực thi.
3. **Kiểm tra tham số:** xác thực định dạng mã đơn hàng, độ dài chuỗi, dữ liệu enum và giới hạn số lượng; không tin rằng JSON schema hay mô hình đã chặn mọi đầu vào sai.
4. **Giữ bí mật đúng tầng:** credential truy cập dịch vụ, token và khóa API phải được quản lý ở nơi phù hợp, không đưa vào tool description, resource công khai hoặc log. Khi gọi HTTP, xác thực transport và danh tính người dùng nghiệp vụ có thể là hai vấn đề riêng.
5. **Giảm tác động của dữ liệu không tin cậy:** mô tả tool, tài nguyên và nội dung trả về từ một MCP Server bên ngoài có thể chứa chỉ dẫn gây nhiễu cho mô hình. Host cần phân biệt dữ liệu nghiệp vụ với chỉ dẫn điều khiển ứng dụng.
6. **Giới hạn thời gian và tác động phụ:** đặt timeout, giới hạn số lần gọi và kích thước phản hồi. Các tool ghi dữ liệu nên hỗ trợ idempotency hoặc cơ chế phát hiện lặp để tránh thực hiện hai lần khi Client thử lại.

Một Server STDIO chạy cùng máy host vẫn có thể được thừa hưởng quyền đọc file hay biến môi trường của tiến trình được khởi chạy. Vì vậy, kiểm soát nguồn executable, tham số khởi chạy và quyền hệ điều hành cũng là một phần của thiết kế MCP.

## 8. Đọc lỗi theo đúng lớp để sửa nhanh

| Triệu chứng | Lớp cần kiểm tra | Cách kiểm tra hữu ích |
| --- | --- | --- |
| Client không kết nối được | Transport / MCP Java SDK / Starter | Xác minh command, đường dẫn, URL, cổng, loại transport và log lúc initialize |
| Kết nối được nhưng không thấy tool | Đăng ký Server / khám phá Client / Spring AI adapter | Thử `tools/list`, xem tool callback đã được đưa vào Server và ChatClient chưa |
| Mô hình không gọi tool dù thấy tool | ChatClient / mô hình / mô tả tool | Kiểm tra danh sách callback, mô hình hỗ trợ tool calling, mô tả và ngữ cảnh |
| `tools/call` báo tham số sai | Schema / handler nghiệp vụ | Kiểm tra tên tham số, kiểu dữ liệu, trường bắt buộc và validation phía Server |
| Tool chạy nhưng trả 401/403 | Xác thực/ủy quyền | Kiểm tra token, principal, tenant và chính sách truy cập ở cả gateway lẫn Server |
| Timeout hoặc mất kết nối khi gọi | Transport / backend | Kiểm tra deadline, proxy, subprocess, thời gian xử lý nghiệp vụ và retry |
| Kết quả đúng từ Server nhưng câu trả lời sai | ChatClient / mô hình | Kiểm tra nội dung kết quả đã được đưa lại vào ngữ cảnh và giới hạn output |
| STDIO thất bại ngẫu nhiên sau khi log | Kênh truyền STDIO | Bảo đảm Server không ghi log thường vào `stdout` |

Ví dụ, lỗi “tool không tồn tại” trước hết nên được kiểm tra bằng việc khám phá danh sách tools trực tiếp qua Client. Nếu Server không công bố tool, sửa ở phía đăng ký Server; nếu Server công bố nhưng ChatClient không nhìn thấy, sửa ở lớp thích ứng và cấu hình callback. Cách chẩn đoán theo lớp giúp tránh sửa prompt khi nguyên nhân nằm ở transport hoặc bean registration.

### Ma trận kiểm thử tối thiểu

- **Bắt tay:** Client khởi tạo phiên thành công, phát hiện capability mà Server thực sự công bố.
- **Khám phá:** `tools/list` có đúng tên, mô tả, schema; resource/prompt chỉ xuất hiện khi đã đăng ký.
- **Đường thành công:** gọi tool với dữ liệu hợp lệ trả đúng kết quả và ChatClient diễn giải được kết quả.
- **Đầu vào sai:** thiếu tham số, sai kiểu, mã không tồn tại được xử lý ổn định, không rò stack trace hoặc dữ liệu nhạy cảm.
- **Quyền truy cập:** người dùng/tenant không có quyền không xem hoặc sửa được dữ liệu ngoài phạm vi.
- **Sự cố:** khi Server chết, request timeout, backend trả lỗi hoặc transport bị ngắt, ứng dụng có phản hồi và log đủ để truy vết.
- **Tác động phụ:** kiểm tra gọi lặp, retry và xác nhận trước các thao tác ghi/xóa.

## 9. Bài tập tự kiểm tra kiến trúc

Giả sử hệ thống có ba ứng dụng AI cùng cần truy cập thông tin vận chuyển. Đội vận hành muốn quản lý logic vận chuyển tại một nơi, triển khai qua mạng nội bộ và kiểm soát quyền theo từng tài khoản. Một thiết kế hợp lý là để hệ thống vận chuyển cung cấp MCP Server chạy HTTP, mỗi ứng dụng AI tạo MCP Client riêng và dùng Spring AI adapter khi cần tool calling trong `ChatClient`. Logic phân quyền vẫn phải nằm ở dịch vụ vận chuyển/MCP Server; ứng dụng host đồng thời giới hạn tool được phép sử dụng trong từng chức năng.

Hãy tự trả lời các câu hỏi sau và đối chiếu với những lớp đã học:

1. Nếu thay nhà cung cấp LLM, phần nào của đường đi MCP thường được giữ nguyên, và phần nào cần kiểm tra khả năng tool calling?
2. Nếu `tools/list` có tool nhưng `ChatClient` không gọi được, bạn sẽ kiểm tra những thành phần nào theo thứ tự?
3. Vì sao chỉ thêm `@Tool` vào method chưa đủ để ứng dụng AI từ xa sử dụng được nó?
4. Khi chuyển Server từ STDIO sang HTTP, những vấn đề mới về transport, danh tính, mạng và vận hành phát sinh ở đâu?
5. Một tài liệu chính sách và một thao tác hoàn tiền khác nhau thế nào về MCP capability và yêu cầu quyền truy cập?

**Ghi nhớ:** Spring AI điều phối tương tác với mô hình và tool trong ứng dụng; MCP xác lập giao thức trao đổi; MCP Java SDK triển khai Client/Server và vận chuyển thông điệp; Spring Boot Starters giúp khởi tạo và cấu hình các thành phần này; dịch vụ nghiệp vụ chịu trách nhiệm dữ liệu, quyền truy cập và tác động thực tế. Thiết kế tốt là thiết kế có thể chỉ ra rõ **ai đề xuất gọi tool, ai thực thi, ai cấp quyền và lỗi được xử lý ở lớp nào**.
