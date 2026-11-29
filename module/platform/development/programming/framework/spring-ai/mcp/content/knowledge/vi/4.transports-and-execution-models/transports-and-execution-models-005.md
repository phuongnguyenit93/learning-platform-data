# Chọn server stateful hoặc stateless theo hỗ trợ của SDK

## 1. Đặt bài toán trong kiến trúc Spring AI MCP

Trong module **SPRING_AI_MCP**, ứng dụng AI dùng Model Context Protocol (MCP) để truy cập **tools**, **resources** và **prompts** thông qua một hợp đồng thống nhất. Khi xây dựng MCP Server bằng Spring AI, ngoài việc chọn **STDIO**, **Streamable HTTP** và web stack **Spring MVC/WebFlux**, ta còn phải quyết định Server có cần **duy trì trạng thái của phiên MCP (stateful)** hay có thể **xử lý các yêu cầu độc lập (stateless)**.

Ví dụ, cùng một dịch vụ đơn hàng có thể triển khai theo hai cách:

- Chatbot gọi `orders.lookup` để đọc trạng thái một đơn hàng. Mỗi lần gọi có thể xác thực và truy vấn dữ liệu độc lập; cách xử lý **stateless** thường là ứng viên phù hợp.
- Trợ lý theo dõi một tác vụ kéo dài và cần nhận thông báo thay đổi resource, duy trì các yêu cầu đang chờ hoặc liên hệ thông điệp với từng Client đang kết nối. Một mô hình **stateful** có thể cần thiết, tùy tính năng và transport mà SDK thực sự hỗ trợ.

Quyết định này không chỉ là một tùy chọn hiệu năng. Nó tác động đến **hợp đồng phiên, hành vi giao thức, khả năng server gửi thông báo, mở rộng nhiều instance, phục hồi lỗi và bảo mật**. Phải kiểm tra tính năng của **phiên bản MCP SDK/Spring AI đang sử dụng** trước khi quyết định, bởi không phải tổ hợp Server starter, transport và capability nào cũng hỗ trợ cả hai chế độ.

Sau bài học, bạn sẽ biết:

1. Phân biệt stateful/stateless ở tầng MCP với trạng thái hội thoại và dữ liệu nghiệp vụ.
2. Nhận ra ý nghĩa của phiên, `Mcp-Session-Id`, `initialize` và vòng đời kết nối.
3. Chọn mô hình phù hợp với STDIO hoặc HTTP và nhu cầu sử dụng tools/resources/prompts.
4. Đánh giá khả năng của Spring AI SDK, viết cấu hình minh họa và kiểm thử những trường hợp lỗi quan trọng.

## 2. Stateful và stateless thực sự chỉ đến điều gì?

### 2.1. Stateful MCP Server

Một MCP Server **stateful** giữ thông tin liên quan tới một Client/phiên giữa các trao đổi giao thức. Thông tin đó có thể gồm định danh phiên, kết nối đang hoạt động, khả năng đã thương lượng, đăng ký theo dõi resource, thông báo đang chờ hoặc dữ liệu tạm cần thiết cho một tính năng.

Ví dụ: Client A và Client B cùng theo dõi tài nguyên, nhưng mỗi Client đăng ký tập URI khác nhau. Server phải có cách xác định thông báo nên gửi cho Client nào. Đây là trường hợp có **trạng thái liên quan tới phiên hoặc đăng ký**, không chỉ truy vấn database độc lập.

Không phải Server stateful nào cũng giữ **lịch sử chat**. Trong một hệ thống dùng Spring AI `ChatClient`, lịch sử hội thoại thường do **Host** quản lý. MCP Server chỉ biết những gì Client truyền qua các thông điệp MCP và những gì Server cần lưu cho chức năng của chính nó.

### 2.2. Stateless MCP Server

Một MCP Server **stateless** không dựa vào trạng thái phiên MCP được lưu giữa các yêu cầu để xử lý một lời gọi mới. Mỗi lời gọi có đủ ngữ cảnh cần thiết từ thông điệp, danh tính đã xác thực và các nguồn dữ liệu dùng chung.

Ví dụ: `orders.lookup({ "orderId": "DH-2048" })` có thể kiểm tra token, kiểm tra quyền và đọc đơn hàng từ database cho từng request. Khi request kết thúc, không cần giữ một đối tượng phiên MCP riêng trong RAM để xử lý request tiếp theo.

**Stateless không có nghĩa là không có dữ liệu lưu trữ.** Dịch vụ vẫn có thể sử dụng database, cache phân tán, hàng đợi hoặc lưu audit log. Điểm khác biệt là kết quả của một request không bắt buộc phụ thuộc vào **trạng thái phiên giao thức được giữ trên đúng instance trước đó**.

### 2.3. Ba lớp trạng thái phải tách riêng

| Lớp trạng thái | Ví dụ | Thuộc trách nhiệm chính của ai? |
| --- | --- | --- |
| **Trạng thái hội thoại AI** | Lịch sử chat, system prompt, lựa chọn model. | Host/ứng dụng dùng `ChatClient`. |
| **Trạng thái phiên giao thức MCP** | Session ID, subscriptions, thông báo gắn với Client, yêu cầu đang xử lý. | MCP Server và MCP Client/SDK. |
| **Trạng thái nghiệp vụ** | Đơn hàng, tài khoản, lịch sử thanh toán, tiến trình xử lý job. | Service nghiệp vụ và nơi lưu trữ dữ liệu. |

Giữ database nghiệp vụ **không tự biến** MCP Server thành stateful ở tầng giao thức. Ngược lại, bật phiên MCP **không tự làm** các thao tác nghiệp vụ trở thành an toàn, nhất quán hay có thể retry.

## 3. Chọn transport trước khi đánh giá trạng thái phiên

MCP định nghĩa các thông điệp và phương thức như `initialize`, `tools/list`, `tools/call`, `resources/read` và `prompts/get`; transport quyết định cách những thông điệp đó đi giữa Client và Server.

| Transport / stack | Đặc điểm vòng đời | Liên hệ với stateful/stateless |
| --- | --- | --- |
| **STDIO** | Host thường khởi chạy một tiến trình Server và trao đổi qua stdin/stdout. | Có kết nối/tiến trình sống suốt phiên; nhiều trạng thái gắn với tiến trình. Khái niệm HTTP stateless không áp dụng nguyên dạng. |
| **Streamable HTTP** | Client trao đổi với endpoint HTTP; response có thể là JSON hoặc luồng SSE tùy nội dung và giao thức. | Có thể triển khai sessionful hoặc stateless **khi phiên bản giao thức và SDK hỗ trợ**. |
| **HTTP + SSE đời cũ** | Dùng kết nối SSE và endpoint gửi thông điệp riêng theo mô hình cũ. | Thường gắn với kết nối/phiên; không suy ra nó có chế độ stateless tương tự Streamable HTTP. |
| **WebMVC / WebFlux** | Lần lượt là web stack Servlet hoặc reactive của Spring Boot. | Là lựa chọn runtime HTTP, **không phải tên gọi thay cho stateful/stateless**. |

Vì thế, hai ứng dụng đều dùng `spring-ai-starter-mcp-server-webmvc` chưa chắc có cùng cách quản lý phiên. Tương tự, đổi từ WebMVC sang WebFlux không mặc nhiên biến một Server stateful thành stateless.

**Đặc biệt lưu ý:** một Server có thể không tạo session ID trên HTTP mà vẫn phải triển khai đúng trình tự thông điệp MCP. Stateless không phải là bỏ qua `initialize`, JSON-RPC hay kiểm tra capability.

## 4. Vòng đời Server stateful trên Streamable HTTP

### 4.1. Session ID và tính liên tục

Trong các phiên bản Streamable HTTP có hỗ trợ quản lý phiên, Server **có thể** tạo một session ID khi xử lý `initialize` và trả nó qua HTTP header `Mcp-Session-Id`. Nếu Server cấp session ID, Client cần gửi lại giá trị đó trên các request tiếp theo của phiên, theo hợp đồng phiên bản tương ứng.

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant S as MCP Server stateful
    participant B as Business Service
    C->>S: POST /mcp initialize
    S-->>C: initialize result + Mcp-Session-Id
    C->>S: Thông báo initialized (kèm session ID)
    C->>S: POST tools/list (kèm session ID)
    S-->>C: Danh sách tools
    C->>S: POST tools/call (kèm session ID)
    S->>B: Xác thực và gọi nghiệp vụ
    B-->>S: Kết quả
    S-->>C: Kết quả tool
    Note over C,S: Phiên có thể bị đóng / hết hạn
```

Ví dụ **minh họa**, không cố định endpoint hay định dạng phản hồi cho mọi bản Spring AI:

```http
POST /mcp HTTP/1.1
Host: mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"orders-host","version":"1.0"}}}
```

Một Server stateful **có thể** trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: s_opaque_example

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"orders-server","version":"1.0"}}}
```

Sau khi hoàn tất khởi tạo, một request tiếp theo của Client có thể mang các header:

```http
POST /mcp HTTP/1.1
Host: mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: s_opaque_example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

Các ví dụ HTTP này chỉ thể hiện luồng request/response cơ bản. Tùy phiên bản và transport, response có thể dùng **SSE** thay vì body JSON trực tiếp; các thông báo JSON-RPC không có `id` cũng có quy tắc HTTP response khác request bình thường. Client SDK phải chịu trách nhiệm gửi header và xử lý định dạng hợp lệ.

### 4.2. Session ID không phải credential

`Mcp-Session-Id` định danh phiên giao thức, **không thay thế token xác thực hoặc cơ chế phân quyền**. Server không nên coi việc biết session ID là bằng chứng đủ quyền gọi tool hay đọc resource.

Với HTTP Server, cần bảo vệ session ID khỏi bị đoán hoặc rò rỉ, ràng buộc nó với cơ chế xác thực khi phù hợp, kiểm tra quyền trên từng công cụ, và tránh ghi lộ session ID/token vào log. Với môi trường có reverse proxy, xác nhận các header liên quan đến MCP được chuyển tiếp nguyên vẹn.

### 4.3. Kết thúc và hết hạn phiên

Nếu Server quản lý session, cần xác định chính sách vòng đời:

- Phiên được tạo khi nào và có thời gian hết hạn ra sao?
- Khi Client ngắt kết nối hoặc hết hạn, Server giải phóng subscriptions/buffers/tài nguyên nào?
- SDK có hỗ trợ đóng phiên chủ động bằng HTTP `DELETE` hay chỉ tự hết hạn?
- Nếu session không còn hợp lệ, Client nhận lỗi gì và tái khởi tạo như thế nào?
- Nếu có nhiều instance Server, request dùng cùng session ID phải tới đúng nơi giữ trạng thái bằng cách nào?

Theo hợp đồng Streamable HTTP hỗ trợ session, khi Server từ chối một session ID không còn tồn tại, `404 Not Found` có thể báo phiên không hợp lệ; Client cần thiết lập phiên mới theo quy tắc giao thức. Không nên tự động phát lại các thao tác ghi đã thực thi chỉ vì phiên trước bị mất.

## 5. Vòng đời Server stateless trên Streamable HTTP

### 5.1. Không giữ trạng thái phiên giữa các request

Khi SDK và transport hỗ trợ chế độ stateless, Server có thể xử lý từng request mà **không cấp hoặc không cần tra cứu session ID bền vững**. Một request `tools/call` sẽ được phân tích, kiểm tra quyền, gọi service và trả kết quả mà không phụ thuộc vào dữ liệu phiên nằm trong RAM của một instance cụ thể.

```mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Server A
    participant B as MCP Server B
    participant DB as Shared Database
    C->>LB: initialize theo hợp đồng MCP
    LB->>A: Chuyển request
    A-->>C: Version và capabilities
    C->>LB: tools/list
    LB->>B: Chuyển request khác
    B-->>C: Danh sách công cụ
    C->>LB: tools/call
    LB->>A: Chuyển request
    A->>DB: Xác thực quyền và truy vấn
    DB-->>A: Kết quả
    A-->>C: Kết quả tool
```

Sơ đồ này **chỉ đúng** nếu phiên bản MCP và triển khai SDK cho phép phục vụ các request theo cách đó. Không nên tự cấu hình load balancer phân tán request giữa các replica của Server stateful rồi cho rằng nó đã thành stateless.

### 5.2. Điểm mạnh

- Dễ scale ngang nếu mỗi instance có cùng tập tool, cùng cách cấu hình và truy cập dữ liệu dùng chung.
- Ít phải duy trì state phiên trên RAM của từng instance; phù hợp các request đọc/ghi ngắn, độc lập.
- Một instance khởi động lại không nhất thiết khiến các yêu cầu *mới* phụ thuộc vào session cũ. Các request đang chạy vẫn có thể thất bại.
- Thuận tiện cho các hệ thống API stateless đã có sẵn lớp xác thực, database và observability.

### 5.3. Giới hạn thường gặp

Một số khả năng MCP cần tương quan yêu cầu với Client hoặc giữ đường gửi thông báo dài hạn, chẳng hạn subscriptions, notification chủ động, tiến trình kéo dài hoặc một số tương tác server-to-client. **Không được mặc định** rằng SDK stateless hỗ trợ đầy đủ chúng.

Mức hỗ trợ có thể phụ thuộc đồng thời vào:

1. **Phiên bản giao thức MCP** đã thương lượng.
2. **Transport provider** mà SDK triển khai.
3. **Chế độ stateful/stateless** có thực sự được SDK hỗ trợ hay không.
4. **Loại capability** (tools, resources, prompts, subscription, progress, sampling, elicitation...).
5. **Đặc tính runtime** và cách Server giữ, định tuyến hoặc từ chối yêu cầu liên quan tới Client.

Không có kết luận chung rằng “stateless thì hoàn toàn không dùng được resources/prompts” — nhiều thao tác đọc có thể độc lập. Cũng không có kết luận chung rằng “stateless hỗ trợ mọi thông báo” — cần kiểm tra đúng release và tính năng.

## 6. Bảng so sánh để chọn mô hình

| Tiêu chí | Stateful | Stateless |
| --- | --- | --- |
| Trạng thái phiên giữa các request | Có thể lưu trên Server/SDK theo Client. | Không phụ thuộc state phiên giữ trên instance. |
| `Mcp-Session-Id` trên Streamable HTTP | Có thể được cấp và yêu cầu gửi lại khi SDK/phiên bản hỗ trợ. | Thường không dùng phiên Server được cấp; cần kiểm tra triển khai thực tế. |
| Tool tra cứu độc lập | Dùng được. | Dùng được, thường phù hợp. |
| Resource subscription/notification dài hạn | Dễ biểu diễn hơn khi SDK có hỗ trợ. | Có thể bị hạn chế hoặc cần cơ chế ngoài; phải kiểm tra SDK. |
| Scale nhiều replica | Cần session affinity hoặc cơ chế chia sẻ/định tuyến state thích hợp. | Phù hợp hơn cho phân phối request nếu mọi instance cùng contract. |
| Mất instance | Phiên nằm trong instance có thể mất, trừ khi có cơ chế phục hồi. | Request đang chạy có thể lỗi; request mới thường xử lý độc lập. |
| Theo dõi tiến trình dài | Có thể duy trì quan hệ với phiên; phải quản lý tài nguyên. | Nên thiết kế job ID và trạng thái nghiệp vụ bền vững nếu cần tra cứu về sau. |
| Dọn tài nguyên | Cần kiểm soát TTL, đóng phiên, giới hạn subscription/buffer. | Thường ít tài nguyên phiên, vẫn cần timeout và dọn tài nguyên theo request. |
| Phân quyền | Bắt buộc ở transport và tool/service. | Bắt buộc ở transport và tool/service. |
| Độ khó vận hành | Cao hơn khi có nhiều phiên sống lâu hoặc nhiều replica. | Đơn giản hơn cho request độc lập, nhưng tính năng có thể hạn chế. |

**Lựa chọn nhanh:** nếu hệ thống chỉ cung cấp các tools ngắn, độc lập và SDK hỗ trợ stateless, hãy đánh giá stateless trước. Nếu bắt buộc có trạng thái phiên, subscriptions hoặc tính năng mà SDK chỉ hỗ trợ stateful, hãy chọn stateful và thiết kế vòng đời session rõ ràng.

## 7. Kiểm tra hỗ trợ của Spring AI SDK trước khi cấu hình

### 7.1. Không suy tính năng từ tên starter

Spring AI có các starter MCP Server cho triển khai local và HTTP, ví dụ trong họ Spring AI 1.x:

- `spring-ai-starter-mcp-server`: thường dùng cho Server STDIO.
- `spring-ai-starter-mcp-server-webmvc`: cung cấp HTTP Server trên Spring MVC.
- `spring-ai-starter-mcp-server-webflux`: cung cấp HTTP Server trên Spring WebFlux.

**Tên starter chỉ gợi ý vai trò và runtime**, không xác nhận Server cụ thể hỗ trợ stateless. Ngoài starter, cần xem MCP Java SDK và các transport implementation mà release Spring AI sử dụng. Một số release hỗ trợ cấu hình `stateless`; một số release không có chế độ này hoặc có giới hạn về tính năng.

Khi chuẩn bị triển khai, hãy xác nhận từ tài liệu/release tương ứng:

| Cần xác minh | Câu hỏi cụ thể |
| --- | --- |
| Phiên bản Spring AI / MCP SDK | Starter đang kéo về SDK phiên bản nào, có tương thích với Spring Boot hiện tại? |
| Transport | SDK có hỗ trợ Streamable HTTP, SSE cũ, STDIO theo mô hình cần dùng không? |
| Mô hình server | Có chế độ stateful/stateless chính thức không? Bật bằng property hay qua builder/transport provider? |
| Web stack | Tùy chọn có khả dụng trên WebMVC, WebFlux, hay chỉ một trong hai? |
| Khả năng MCP | Tools, resources, prompts, notifications, subscriptions và các tính năng server-to-client hoạt động ra sao ở mỗi chế độ? |
| Client interoperability | Client thực tế có hỗ trợ cách Server khởi tạo phiên và xử lý các thông điệp HTTP không? |
| Triển khai nhiều replica | SDK có hỗ trợ chia sẻ state, session affinity hoặc cần tự triển khai? |
| Kiểu xử lý | Phương thức SYNC/ASYNC có tương thích với tool callbacks và runtime đã chọn không? |

Không nên viết cấu hình dùng một property chưa được release đang dùng công bố rồi tin rằng vì ứng dụng khởi động thành công thì property đó đã được áp dụng.

### 7.2. Ví dụ cấu hình Server HTTP

Một cấu hình định hướng cho **Server HTTP** có thể bắt đầu như sau:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        protocol: STREAMABLE
        type: SYNC
```

Đây là **ví dụ cho các release hỗ trợ các tên property và giá trị tương ứng**; hãy kiểm tra reference của phiên bản đang dùng. Tùy mục tiêu, chọn WebMVC hoặc WebFlux starter phù hợp.

Nếu release có **property bật stateless**, khi đó mới thêm cấu hình được tài liệu chỉ định. Ví dụ mang tính minh họa:

```yaml
spring:
  ai:
    mcp:
      server:
        protocol: STREAMABLE
        # Chỉ bật khi release đang dùng có tài liệu xác nhận:
        # stateless: true
```

Dòng `stateless: true` được **để ở dạng comment có chủ ý** vì không thể khẳng định khóa này được tất cả các release hiểu giống nhau. Khi SDK không hỗ trợ chế độ này, không thể “tự tạo stateless” chỉ bằng việc tắt lưu session ở controller hoặc load balancer.

**`type: SYNC` không có nghĩa là stateless.** SYNC/ASYNC mô tả mô hình thực thi hoặc API callback mà SDK cung cấp; stateful/stateless mô tả khả năng giữ state liên quan đến phiên. Hai trục độc lập và cần kiểm chứng riêng.

### 7.3. Tool nghiệp vụ có thể giữ nguyên giữa hai mô hình

Ví dụ minh họa ở phía MCP Server:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderService service) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new OrderTools(service))
                .build();
    }

    static final class OrderTools {
        private final OrderService service;

        OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Tra cứu trạng thái đơn hàng được phép xem")
        public OrderStatus lookupOrder(String orderId) {
            return service.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

`OrderService`, `OrderStatus` và cơ chế xác định người gọi là thành phần giả định của ứng dụng, không được cung cấp sẵn trong ví dụ. Đây là đoạn minh họa cách tổ chức tool; để biên dịch và chạy cần bổ sung service, cấu hình bean, dependency và cấu hình bảo mật tương ứng với release.

Cùng một `lookupOrder` có thể phục vụ Server stateful hoặc stateless nếu SDK hỗ trợ, bởi **quy tắc nghiệp vụ và phân quyền không phụ thuộc vào việc có lưu session MCP hay không**. Với HTTP, đảm bảo danh tính từ request được truyền vào đúng lớp nghiệp vụ; không giả định ThreadLocal của ứng dụng blocking sẽ tự hoạt động trong mọi pipeline reactive hoặc callback chạy bất đồng bộ.

## 8. Ba kịch bản lựa chọn thực tế

### Kịch bản A — Tra cứu danh mục trên nhiều replica

Một hệ thống thương mại cung cấp `catalog.search`, `inventory.check` và `orders.lookup`. Các request đều độc lập, backend đọc dữ liệu từ database, Host chỉ cần gọi tool rồi lấy kết quả.

**Lựa chọn đề xuất:** đánh giá **Streamable HTTP stateless** nếu Spring AI/MCP SDK đang dùng hỗ trợ, đặc biệt khi hệ thống chạy sau load balancer với nhiều instance.

Lý do: không có nhu cầu giữ subscriptions theo từng Client; các request có thể được xử lý bởi các replica khác nhau. Cần giữ schema tool đồng nhất, kiểm tra quyền trên từng request và cấu hình timeout hợp lý. Stateless không thay thế việc định nghĩa hành động ghi có an toàn khi retry hay không.

### Kịch bản B — Theo dõi thay đổi tài liệu theo phiên

Một trợ lý cần đăng ký theo dõi nhiều resource và nhận thông báo khi tài liệu thay đổi, trong khi mỗi người dùng có tập tài liệu được quyền xem khác nhau.

**Lựa chọn đề xuất:** ưu tiên **stateful** nếu phiên bản SDK hỗ trợ cơ chế subscription/notification cần thiết trên transport đã chọn. Thiết kế lưu subscription theo phiên và quyền, giải phóng khi hết hạn, và xác định cách định tuyến thông báo khi có nhiều replica.

Nếu SDK không hỗ trợ subscription theo đúng tổ hợp transport/mode mong muốn, cần thay đổi yêu cầu hoặc thiết kế giải pháp khác thay vì công bố capability mà Server không thực thi được.

### Kịch bản C — Tạo tác vụ xuất báo cáo kéo dài

Tool `reports.startExport` tạo một job có thể mất nhiều phút; người dùng sau đó hỏi trạng thái job.

Một thiết kế tốt có thể dùng **stateless tool calls** cho `startExport` và `getExportStatus`, đồng thời lưu job ID/trạng thái trong database hoặc queue. Trong khi đó, nếu muốn đẩy progress trực tiếp về Client qua tương tác liên tục hoặc notification gắn với phiên, có thể cần **stateful** hay cơ chế streaming khác được SDK hỗ trợ.

**Bài học:** yêu cầu có tiến trình nghiệp vụ kéo dài không tự động bắt buộc một phiên MCP stateful; cần phân biệt trạng thái job bền vững với session giao thức.

## 9. Triển khai nhiều instance và lỗi phiên

### 9.1. Stateful sau load balancer

```mermaid
flowchart LR
    C[MCP Client] --> LB[Load Balancer]
    LB --> A[Replica A<br/>Session S nằm trong RAM]
    LB --> B[Replica B<br/>Không có Session S]
    A --> DB[(Dữ liệu nghiệp vụ)]
    B --> DB
```

Nếu request `initialize` tới replica A và nhận session S, nhưng request kế tiếp bị chuyển đến B, B có thể không biết session này. Cùng dùng chung database nghiệp vụ **chưa chắc** giải quyết được vấn đề, vì state phiên có thể nằm trong bộ nhớ hoặc transport provider.

Các hướng thiết kế cần đánh giá:

- **Session affinity/sticky routing:** đưa request của một phiên về cùng replica. Dễ triển khai hơn trong một số môi trường nhưng khi replica chết phiên vẫn có thể mất.
- **State/session routing hoặc store dùng chung:** chỉ khả thi nếu SDK/transport cho phép chia sẻ hoặc phục hồi trạng thái tương ứng; không tự cho rằng chỉ cần Redis là giải quyết mọi SSE stream và callback.
- **Stateless mode thật sự:** khi chức năng cho phép và SDK hỗ trợ, thiết kế mỗi request độc lập để giảm phụ thuộc vào replica.
- **Giới hạn vòng đời:** timeout, TTL, cleanup và giới hạn session để tránh leak tài nguyên.

### 9.2. Những lỗi cần xử lý minh bạch

| Lỗi quan sát được | Diễn giải có thể xảy ra | Hành động của Client/Host |
| --- | --- | --- |
| Session ID không tồn tại/hết hạn; Server trả 404 theo hợp đồng phiên | Phiên Server không còn hiệu lực hoặc request tới replica không có state. | Tái khởi tạo phiên hợp lệ; phân biệt thao tác chưa chạy với thao tác có thể đã chạy. |
| Server từ chối request thiếu session ID | Client không giữ header hoặc middleware/proxy loại bỏ. | Kiểm tra header, SDK, transport và reverse proxy. |
| Server trả 401/403 | Thiếu hoặc không đủ quyền xác thực. | Sửa credential/ủy quyền; không coi session ID là token đăng nhập. |
| Mất kết nối khi đang stream | Transport/proxy timeout, replica khởi động lại, mạng lỗi. | Báo trạng thái và nối lại theo cơ chế của phiên bản; không tự khẳng định job đã hoàn thành. |
| Request không được hỗ trợ ở chế độ stateless | SDK/transport không cung cấp chức năng cần state. | Chọn stateful hoặc điều chỉnh thiết kế capability. |
| `tools/call` trả `isError: true` | Tool thực thi thất bại ở mức nghiệp vụ. | Xử lý lỗi tool riêng, tránh nhầm với lỗi handshake/session. |
| Sau retry xuất hiện hai đơn hàng | Hành động ghi không có idempotency. | Thiết kế idempotency key/transaction và chính sách retry phù hợp. |

Tùy đặc tả và SDK, việc chấm dứt phiên bằng HTTP `DELETE` có thể được hỗ trợ hoặc không. Nếu Server không cho phép kết thúc chủ động, ứng dụng cần chính sách hết hạn và dọn dẹp phù hợp. Không nên tự suy luận rằng `DELETE /mcp` luôn hoạt động trên mọi MCP Server.

## 10. Bảo mật stateful và stateless

MCP chuẩn hóa hợp đồng gọi công cụ, nhưng không tự xác thực người dùng hay phân quyền đối tượng nghiệp vụ. Cả hai mô hình đều phải tuân thủ các nguyên tắc sau:

1. **Xác thực mỗi request cần thiết:** trên HTTP dùng cơ chế auth phù hợp; không dựa vào nội dung prompt hoặc session ID như căn cước của caller.
2. **Phân quyền ngay trong tool/service:** `orders.lookup("DH-2048")` phải kiểm tra người dùng có quyền xem đơn hàng, kể cả khi schema hoàn toàn hợp lệ.
3. **Giới hạn Client và Origin đáng tin cậy:** Server HTTP nội bộ/cục bộ phải cấu hình host binding, kiểm tra Origin và phòng các kiểu truy cập ngoài ý muốn phù hợp với hướng dẫn bảo mật của transport/phiên bản.
4. **Bảo vệ trạng thái phiên:** nếu Server stateful cấp session ID, cần sinh ID khó đoán, có thời hạn phù hợp và tránh rò rỉ qua log/URL/analytics.
5. **Không để tool output điều khiển chính sách:** resource hoặc kết quả tool có thể chứa prompt injection; Host phải coi chúng là dữ liệu không đáng tin.
6. **Kiểm soát tác dụng phụ:** thao tác ghi/xóa yêu cầu validation, giới hạn quyền, xác nhận hành động khi cần và idempotency; stateless không bảo đảm tự động an toàn khi retry.
7. **Giới hạn tài nguyên:** timeout, giới hạn kết nối, số session, kích thước request/response, subscription và streaming cần được kiểm soát.

Không lưu token/API key trực tiếp trong mã nguồn hay tài liệu log. Nếu dùng WebFlux, cần bảo đảm thông tin security context đi đúng qua các tác vụ bất đồng bộ.

## 11. Ma trận kiểm thử hỗ trợ SDK và hành vi runtime

Nên kiểm tra bằng MCP Client hoặc test harness tương thích với **đúng phiên bản giao thức** và transport đang dùng; không cần gọi model ở mọi ca kiểm thử. Quan trọng là quan sát hành vi thực tế của `initialize`, `tools/list`, `tools/call` và session.

| Ca kiểm thử | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Khởi tạo stateful | Gửi `initialize` tới Server HTTP được cấu hình stateful. | Response có đúng version/capabilities và session header nếu SDK dùng cơ chế này. |
| Gọi tiếp cùng phiên | Gửi `tools/list` và `tools/call` với session ID đã cấp. | Server nhận diện đúng phiên, phản hồi hợp lệ. |
| Thiếu hoặc sai session ID | Bỏ hoặc đổi `Mcp-Session-Id` trong các request yêu cầu phiên. | Server từ chối đúng theo hợp đồng, không dùng nhầm phiên người khác. |
| Đóng hoặc hết hạn phiên | Đóng phiên theo tính năng hỗ trợ hoặc chờ TTL test. | Session được giải phóng; request tiếp theo được xử lý theo quy tắc phiên. |
| Khởi tạo stateless | Gửi `initialize` vào mode stateless của SDK. | Giao thức vẫn hợp lệ, không lệ thuộc phiên lưu trong một replica. |
| Phân phối sang replica khác | Gửi các request qua LB tới nhiều replica độc lập. | Stateless xử lý nhất quán; stateful có routing/state thích hợp. |
| Client yêu cầu capability không hỗ trợ | Kiểm tra khả năng và thử chức năng không công bố. | Hành vi từ chối rõ ràng, không tuyên bố tính năng hoạt động. |
| Subscription/notification | Đăng ký theo dõi resource nếu cả SDK, mode và Server hỗ trợ. | Thông báo đúng Client/URI, cleanup sau đóng phiên. |
| Token hết hạn/thiếu quyền | Gọi tool đọc dữ liệu không thuộc caller. | Từ chối ở lớp xác thực/ủy quyền và không lộ dữ liệu. |
| Timeout giữa thao tác ghi | Ngắt kết nối sau khi gửi lệnh nhưng trước khi có phản hồi. | Client/Host không retry mù; kiểm tra trạng thái và idempotency. |
| Restart replica | Khởi động lại instance đang giữ state. | Mất phiên hoặc phục hồi đúng thiết kế; lỗi được hiển thị rõ. |

### Quan sát tối thiểu khi chạy thử

Ghi các thông tin không nhạy cảm như: tên Server, transport, phiên bản MCP đã thương lượng, chế độ server mong muốn, chế độ Server thực tế, số session đang hoạt động, method `tools/list`/`tools/call`, độ trễ, timeout, lỗi 4xx/5xx và lỗi nghiệp vụ. Có thể dùng correlation ID để truy dấu một request qua Host, MCP Client, Server và backend. Che token, session ID và dữ liệu người dùng trong log.

**Điều kiện đạt:** thực nghiệm xác nhận SDK hoạt động đúng với tổ hợp **Spring AI version + MCP SDK version + server starter + transport + state mode + capability** đã chọn. Chỉ thấy thuộc tính `stateless` trong YAML là chưa đủ bằng chứng.

## 12. Cây quyết định lựa chọn

```mermaid
flowchart TD
    A[MCP Server sẽ chạy theo transport nào?] --> B{STDIO hay HTTP?}
    B -->|STDIO| C[Theo vòng đời tiến trình STDIO và API SDK]
    B -->|HTTP| D{SDK/release có hỗ trợ stateless?}
    D -->|Không / chưa xác minh| E[Chọn mode SDK hỗ trợ hoặc nâng cấp có kiểm soát]
    D -->|Có| F{Cần session/subscription/notification dài hạn?}
    F -->|Không, request độc lập| G[Ưu tiên đánh giá stateless]
    F -->|Có| H[Đánh giá stateful và khả năng tương ứng]
    G --> I[Kiểm thử handshake, tools, quyền và LB]
    H --> J[Kiểm thử vòng đời session, replica, TTL và bảo mật]
    E --> K[Đối chiếu tài liệu đúng phiên bản và chạy thử]
    C --> K
```

Đây là quy trình ra quyết định, không phải luật cứng về mọi SDK. Nếu yêu cầu chính là streaming trong **một request** đơn lẻ, cần xác minh SDK hỗ trợ luồng đó ở chế độ nào trước khi kết luận bắt buộc stateful. Nếu phải giữ dữ liệu nghiệp vụ lâu dài, hãy đặt dữ liệu ấy trong storage phù hợp thay vì phụ thuộc vào session MCP.

## 13. Bài tập tình huống

**Tình huống 1.** Nhóm xây dựng MCP Server tra cứu tỉ giá đã xác thực; mỗi lần gọi tool chỉ đọc dữ liệu từ API bên ngoài. Dự án cần scale nhiều instance trên Kubernetes. SDK hiện tại hỗ trợ stateless Streamable HTTP, không cần subscriptions.

- Bạn chọn chế độ nào, và vì sao?
- Nếu request thứ hai đến replica khác, điều gì phải nhất quán giữa hai replica?
- Nếu API bên ngoài lỗi, kết quả tool cần được báo ra sao?

**Tình huống 2.** Server tài liệu cho phép Client subscribe các URI và gửi thông báo khi tài liệu đổi. SDK chỉ hỗ trợ subscription trong stateful mode.

- Có thể bật stateless chỉ để scale mà vẫn công bố subscription không?
- Cần quản lý session, định tuyến thông báo và cleanup như thế nào?
- Session ID có thay thế cơ chế kiểm tra quyền xem tài liệu không?

**Tình huống 3.** Một job tạo hóa đơn có thể mất 30 giây. HTTP Client timeout sau 10 giây nhưng Server có thể đã hoàn tất job.

- Stateful hay stateless có tự giải quyết vấn đề này không?
- Có nên tự động gọi lại `invoices.create` ngay không?
- Có thể thiết kế job ID, khóa idempotency và công cụ đọc trạng thái như thế nào?

**Định hướng đáp án:** (1) stateless hợp lý nếu SDK hỗ trợ; các replica phải cùng schema/quyền/dữ liệu nguồn; lỗi backend cần được biểu diễn rõ; (2) phải dùng mode có hỗ trợ subscription hoặc thay yêu cầu, quản lý vòng đời session và phân quyền độc lập; (3) không, đây là vấn đề thực thi nghiệp vụ và retry; cần idempotency/truy vấn trạng thái trước khi quyết định thực hiện lại.

## 14. Ghi nhớ

**Stateful/stateless là quyết định về trạng thái phiên MCP và khả năng của transport/SDK, không phải sự hiện diện hay vắng mặt của database.** Với Spring AI, hãy xác minh chính xác starter, phiên bản MCP SDK, chế độ Server và những capabilities được hỗ trợ trước khi cấu hình. Stateful thích hợp khi Server cần duy trì trạng thái và tương tác theo phiên; stateless phù hợp các yêu cầu độc lập và thường thuận tiện khi scale ngang. Dù chọn cách nào, phải kiểm tra đủ `initialize`, hợp đồng tool, bảo mật, vòng đời lỗi và khả năng tương thích với `ChatClient` ở phía Host.
