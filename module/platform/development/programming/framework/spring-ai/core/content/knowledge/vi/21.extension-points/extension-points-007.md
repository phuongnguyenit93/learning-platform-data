# MCP và quan hệ với công cụ, mô hình, ứng dụng

Model Context Protocol (MCP) là một giao thức mở chuẩn hóa cách ứng dụng kết nối với các nguồn ngữ cảnh và công cụ bên ngoài. Trong một hệ thống Spring AI, MCP giúp ứng dụng kết nối đến các MCP server để khám phá và sử dụng công cụ, tài nguyên hoặc prompt do những hệ thống đó cung cấp. Spring AI có thể chuyển các MCP tool thành `ToolCallback` để `ChatClient` đưa chúng vào vòng đời tool calling của mô hình.

MCP không phải mô hình ngôn ngữ, cũng không phải một agent tự quyết định mục tiêu. MCP quy định cách các thành phần trao đổi thông điệp và khả năng. Ứng dụng vẫn điều phối lời gọi model, quyết định công cụ nào được cung cấp, xác thực quyền thực thi và kiểm tra kết quả trước khi sử dụng.

## 1. MCP giải quyết vấn đề gì?

Nếu mỗi ứng dụng tích hợp trực tiếp với từng hệ thống bên ngoài, đội phát triển phải viết và duy trì nhiều adapter riêng. Ví dụ, ứng dụng hỗ trợ khách hàng có thể cần kết nối CRM, kho tài liệu, hệ thống đơn hàng và lịch làm việc. Mỗi API có cách xác thực, mô tả tham số và định dạng response khác nhau.

MCP cung cấp một giao thức chung để client khám phá và gọi những khả năng do server công bố. Một MCP server có thể đóng gói tích hợp với một hệ thống, còn nhiều MCP host khác nhau có thể sử dụng server đó qua giao thức tương thích.

MCP giúp chuẩn hóa giao tiếp và mô tả khả năng. Nó không tự giải quyết mọi vấn đề tích hợp: xác thực người dùng, phân quyền nghiệp vụ, giới hạn dữ liệu, độ tin cậy của kết quả và giám sát vẫn thuộc trách nhiệm của ứng dụng cùng hệ thống triển khai.

## 2. Ba vai trò: Host, Client và Server

Trong kiến trúc MCP, cần phân biệt ba vai trò:

| Vai trò | Trách nhiệm | Ví dụ trong hệ thống Spring AI |
| --- | --- | --- |
| MCP Host | Ứng dụng chứa trải nghiệm người dùng và điều phối các kết nối MCP | Ứng dụng Spring Boot có `ChatClient`, logic nghiệp vụ và một hoặc nhiều MCP client |
| MCP Client | Duy trì kết nối với một MCP server, trao đổi thông điệp và gọi khả năng được công bố | MCP client đồng bộ hoặc bất đồng bộ được tích hợp trong ứng dụng |
| MCP Server | Công bố tools, resources, prompts hoặc khả năng khác qua giao thức MCP | Dịch vụ bọc CRM, dữ liệu đơn hàng, kho tài liệu hoặc hệ thống nội bộ |

Một host có thể quản lý nhiều MCP client; mỗi client thường kết nối đến một server. Server có thể chạy trong tiến trình riêng qua `stdio` hoặc là dịch vụ từ xa qua HTTP transport được phiên bản giao thức hỗ trợ.

Điểm quan trọng: model thường không kết nối trực tiếp đến MCP server. Host/client lấy mô tả tool từ MCP server, chuyển chúng thành định nghĩa công cụ mà model/provider hiểu, rồi điều phối việc thực thi. Model đề xuất tool call; ứng dụng kiểm tra và quyết định có thực hiện hay không.

## 3. Sơ đồ quan hệ giữa ứng dụng, MCP và model

```mermaid
flowchart TD
    U[Người dùng] --> A[Ứng dụng Spring Boot / MCP Host]
    A --> C[ChatClient và ChatModel]
    A --> MC[MCP Client]
    MC <-->|MCP protocol| S1[MCP Server: CRM]
    MC <-->|MCP protocol| S2[MCP Server: tài liệu]
    C <-->|API của model provider| M[LLM]
    M -->|Đề xuất tool call| C
    C -->|ToolCallback| MC
    MC -->|Kết quả MCP| C
    C -->|Tool result và prompt tiếp theo| M
    C --> A
    A --> U
```

Ứng dụng nằm ở trung tâm điều phối. MCP server không cần biết model cụ thể nào đang được sử dụng. Model cũng không cần biết chi tiết giao thức MCP nếu host đã chuyển tool thành định dạng tool calling của provider.

## 4. Các khả năng chính MCP có thể công bố

MCP định nghĩa nhiều loại khả năng. Ba nhóm thường gặp nhất là tools, resources và prompts:

| Khả năng | Mục đích | Ai thường quyết định sử dụng? |
| --- | --- | --- |
| Tools | Thực hiện hành động hoặc truy vấn có tham số, ví dụ tra cứu đơn hàng hay tạo ticket | Model có thể đề xuất gọi; host thực thi qua client sau khi áp dụng chính sách |
| Resources | Cung cấp dữ liệu theo URI, ví dụ tài liệu, bản ghi hoặc nội dung tham khảo | Ứng dụng/host thường chọn và đọc resource để đưa ngữ cảnh vào luồng xử lý |
| Prompts | Cung cấp mẫu prompt hoặc quy trình hướng dẫn có tham số | Ứng dụng hoặc người dùng chọn prompt phù hợp |

MCP còn có các khả năng tùy chọn như sampling, roots hoặc elicitation tùy phiên bản giao thức và cách client/server triển khai. Không phải server nào cũng hỗ trợ tất cả khả năng; client cần thương lượng capability khi khởi tạo và chỉ sử dụng những tính năng đã được hỗ trợ.

### Tools

Tool là một thao tác có tên, mô tả và schema đầu vào. Ví dụ `lookup_order` có thể nhận `orderId` rồi trả trạng thái đơn hàng. MCP server công bố mô tả và schema; client có thể liệt kê tools và gọi một tool theo tên cùng arguments.

Tool thường được dùng trong tool calling của LLM. Tuy nhiên, tool có thể được gọi trực tiếp bởi logic ứng dụng mà không cần model quyết định. Trong cả hai trường hợp, backend phải xác thực tham số và quyền truy cập.

### Resources

Resource biểu diễn dữ liệu mà client có thể đọc qua URI. Ví dụ `company://policies/refunds` có thể đại diện tài liệu chính sách hoàn tiền. Resource không tự động trở thành một tool mà model được phép gọi. Ứng dụng có thể đọc resource, kiểm tra quyền, chọn phần liên quan rồi đưa nội dung vào `Prompt` như context.

### Prompts

Prompt do MCP server cung cấp là mẫu nội dung có thể nhận tham số. Ứng dụng có thể khám phá danh sách prompt, yêu cầu một prompt cụ thể và dùng kết quả trong luồng hội thoại. Prompt MCP không tự thay thế system instruction do ứng dụng kiểm soát; cần review nội dung trước khi dùng, đặc biệt khi server nằm ngoài ranh giới tin cậy.

## 5. Giao thức và vòng đời kết nối

MCP sử dụng thông điệp dựa trên JSON-RPC 2.0. Request có phương thức và tham số; response mang kết quả hoặc lỗi; notification là thông điệp không yêu cầu response tương ứng.

Một vòng đời client/server thường gồm:

1. **Kết nối transport:** client mở kết nối bằng transport đã cấu hình.
2. **Initialize:** hai bên trao đổi phiên bản giao thức, thông tin client/server và capability.
3. **Initialized:** client thông báo hoàn tất khởi tạo theo quy trình của giao thức.
4. **Khám phá:** client liệt kê tools, resources, prompts hoặc các capability liên quan.
5. **Sử dụng:** client đọc resource, lấy prompt hoặc gọi tool.
6. **Kết thúc:** client đóng session/transport và giải phóng tài nguyên theo vòng đời ứng dụng.

Hai loại transport thường gặp:

- **stdio:** client khởi chạy hoặc kết nối với tiến trình server qua standard input/output. Thường phù hợp với server cục bộ hoặc tiến trình con được quản lý cùng ứng dụng.
- **Streamable HTTP:** client giao tiếp với server từ xa qua HTTP theo transport MCP hỗ trợ streaming. Các phiên bản cũ có thể dùng HTTP+SSE; cần chọn transport tương thích với cả client và server.

Không nên giả định mọi MCP server đều có thể dùng cùng một cấu hình transport. Endpoint, xác thực, session, timeout và cách đóng kết nối cần được cấu hình theo server cùng phiên bản SDK.

## 6. Spring AI kết nối với MCP như thế nào?

Spring AI tích hợp MCP Java SDK và cung cấp các thành phần client/server cùng cơ chế chuyển MCP tools sang abstraction tool của Spring AI.

Ở phía client, các kiểu đồng bộ và bất đồng bộ thường được biểu diễn bởi `McpSyncClient` và `McpAsyncClient`. Với luồng tool calling, `SyncMcpToolCallbackProvider` hoặc `AsyncMcpToolCallbackProvider` có thể cung cấp các MCP tool dưới dạng `ToolCallbackProvider` để `ChatClient` sử dụng.

Kiến trúc tích hợp có thể chia thành các lớp:

- **MCP transport/client:** quản lý kết nối, initialize, khám phá và gọi MCP server.
- **Tool callback provider:** chuyển mô tả và thao tác MCP tool thành callback tương thích Spring AI.
- **ChatClient/ChatModel:** đưa tool definition đến model và xử lý tool call theo giao thức của provider AI.
- **Business service:** áp dụng quyền, quy tắc nghiệp vụ và xác thực kết quả.

Tên starter, package, cấu hình và API có thể thay đổi theo phiên bản Spring AI. Hãy dùng BOM đồng bộ và tham khảo tài liệu của đúng phiên bản đang cài, thay vì trộn ví dụ giữa các phiên bản.

## 7. Dùng MCP tool trong ChatClient

Giả sử ứng dụng đã cấu hình MCP client để kết nối đến một server đơn hàng và có `McpSyncClient` bean. Có thể tạo provider cho các tool được server công bố:

```java
import io.modelcontextprotocol.client.McpSyncClient;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.mcp.SyncMcpToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderMcpTools(McpSyncClient orderMcpClient) {
        return new SyncMcpToolCallbackProvider(orderMcpClient);
    }

    @Bean
    ChatClient orderAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider orderMcpTools) {
        return builder
                .defaultToolCallbacks(orderMcpTools)
                .build();
    }
}
```

Đây là mẫu wiring cho một MCP sync client; package và constructor chính xác cần đối chiếu với phiên bản Spring AI/MCP SDK của dự án. Starter MCP client có thể tự cấu hình client từ transport properties và có thể cung cấp tool callback provider tự động tùy phiên bản/cấu hình. Tránh đăng ký cùng một provider thủ công nếu auto-configuration đã tạo bean tương ứng, vì model có thể nhìn thấy tool trùng tên.

Sau khi tool callback được đăng ký, service có thể gọi:

```java
String answer = orderAssistant.prompt()
        .system("Bạn hỗ trợ tra cứu đơn hàng. Chỉ dùng thông tin được trả về từ công cụ.")
        .user("Kiểm tra trạng thái đơn hàng ORD-1042 của tôi.")
        .call()
        .content();
```

Model có thể chọn tool phù hợp dựa trên mô tả và schema. Spring AI phối hợp callback để gửi lời gọi qua MCP client, nhận kết quả và đưa tool result trở lại luồng hội thoại. Nếu model không yêu cầu tool, ứng dụng vẫn nhận câu trả lời theo response thông thường.

Không nên xem việc tool xuất hiện trong danh sách là bằng chứng người dùng được phép gọi nó. Nếu tool truy cập dữ liệu theo người dùng, callback hoặc service phía MCP server phải xác định principal đáng tin cậy và kiểm tra quyền ở mỗi lần gọi.

## 8. Vòng đời một lần tool call qua MCP

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Spring Boot Host
    participant L as LLM qua ChatModel
    participant C as MCP Client / ToolCallback
    participant S as MCP Server
    U->>A: Hỏi trạng thái đơn hàng
    A->>L: Prompt + tool definitions
    L-->>A: Tool call lookup_order(arguments)
    A->>C: Thực thi callback
    C->>S: tools/call
    S-->>C: Tool result
    C-->>A: Kết quả callback
    A->>L: Tool result trong lượt tiếp theo
    L-->>A: Câu trả lời cuối
    A-->>U: Nội dung đã kiểm tra
```

Quá trình có thể gồm nhiều vòng tool call. Một lần gọi model có thể đề xuất nhiều công cụ hoặc tiếp tục yêu cầu công cụ sau khi nhận kết quả trước. Ứng dụng cần giới hạn số vòng, thời gian tổng và ngân sách để tránh vòng lặp không kết thúc.

## 9. Công bố công cụ Spring AI qua MCP Server

MCP cũng có thể được dùng theo chiều ngược lại: ứng dụng Spring Boot cung cấp khả năng của mình cho MCP host khác. Spring AI có thể dùng `ToolCallbackProvider` để đăng ký các phương thức Java làm tool; MCP server starter có thể công bố các tool callback này qua MCP.

Ví dụ khai báo service có tool:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Tra cứu trạng thái một đơn hàng mà người gọi được phép xem")
    OrderStatus lookupOrder(
            @ToolParam(description = "Mã đơn hàng cần tra cứu") String orderId) {
        return orderService.getAuthorizedOrderStatus(orderId);
    }
}
```

Đăng ký các phương thức đó thành callback:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderToolConfiguration {

    @Bean
    ToolCallbackProvider orderTools(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
```

Khi dùng MCP server starter tương thích, callback provider có thể được server adapter đăng ký và công bố như MCP tools. Cấu hình server, transport, capability và cách đăng ký có thể khác theo loại starter WebMVC/WebFlux hoặc phiên bản SDK. Kiểm tra hướng dẫn của phiên bản dự án trước khi triển khai.

Trong ví dụ, `getAuthorizedOrderStatus` phải thực hiện authorization thực sự. Chú thích `@Tool` chỉ mô tả tool và schema; nó không tự thêm quyền truy cập hoặc xác thực người gọi.

## 10. MCP Tools, Spring AI Tools và API thông thường

Các khái niệm liên quan nhưng không đồng nhất:

| Thành phần | Vai trò |
| --- | --- |
| Spring AI `@Tool` / `ToolCallback` | Cách ứng dụng Spring AI mô tả và thực thi hàm có thể được model gọi |
| MCP tool | Công cụ được MCP server công bố theo schema và protocol MCP |
| MCP client | Thành phần khám phá/gọi MCP server qua transport và thông điệp MCP |
| REST/gRPC API | Giao diện dịch vụ thông thường, không tự trở thành MCP chỉ vì có endpoint HTTP |
| LLM function/tool calling | Cơ chế model đề xuất gọi một tool bằng định dạng mà provider hỗ trợ |

Spring AI đóng vai trò cầu nối giữa tool calling của model và MCP tool. `ToolCallback` là abstraction nội bộ của Spring AI; MCP định nghĩa giao thức trao đổi giữa client và server. Một ứng dụng có thể dùng tool callback không liên quan MCP, hoặc kết nối MCP server rồi chuyển tool của server thành callback.

## 11. Resources và Prompts trong ứng dụng Spring AI

Không phải mọi capability MCP đều được dùng như tool callback. Với resources, ứng dụng có thể:

1. Liệt kê resource mà server công bố.
2. Chọn URI dựa trên use case và quyền của người dùng.
3. Đọc nội dung qua MCP client.
4. Kiểm tra nguồn, độ mới, loại dữ liệu và quyền truy cập.
5. Chỉ đưa phần cần thiết vào system/user context theo đúng ranh giới tin cậy.

Với prompts, ứng dụng có thể liệt kê và lấy prompt template từ server, truyền arguments rồi sử dụng kết quả để xây dựng `Prompt` hoặc message cho `ChatClient`. Prompt đến từ server ngoài cần được review và không được tự động ghi đè system instruction do ứng dụng kiểm soát.

Việc đọc resource hoặc lấy prompt có thể cần các API MCP client trực tiếp. Không nên giả định đăng ký `ToolCallbackProvider` sẽ tự động biến toàn bộ resources và prompts thành tools mà model có thể gọi.

## 12. Bảo mật MCP và ranh giới tin cậy

MCP mở rộng khả năng truy cập hệ thống, do đó kết nối và tool cần được quản lý như một ranh giới bảo mật:

- **Xác thực server:** chỉ kết nối đến server đã được cấu hình và tin cậy; xác minh endpoint, certificate và danh tính server khi transport yêu cầu.
- **Xác thực client:** dùng cơ chế credential phù hợp với transport, ví dụ token hoặc OAuth theo cấu hình server; không nhúng secret trong source code.
- **Least privilege:** chỉ công bố và cho phép những tool cần thiết; giới hạn tài nguyên hoặc thư mục mà server được truy cập.
- **Authorization theo người dùng:** truyền danh tính/tenant theo cơ chế an toàn và kiểm tra quyền ở mỗi thao tác; không tin `userId` do model tự tạo.
- **Schema validation:** xác thực arguments, kiểu, độ dài, miền giá trị và các tham số bắt buộc.
- **Human approval:** yêu cầu xác nhận cho thao tác có tác động như xóa dữ liệu, gửi thông báo, thanh toán hoặc thay đổi quyền.
- **Tool output:** coi kết quả từ MCP server là dữ liệu cần kiểm tra; lọc thông tin nhạy cảm và phòng prompt injection trước khi đưa vào model.
- **Transport:** bảo vệ đường truyền từ xa bằng TLS và cấu hình xác thực phù hợp; với `stdio`, kiểm soát executable, arguments, environment và quyền tiến trình.

Không cấp cho MCP server quyền rộng hơn nhu cầu thực tế. Một tool mang tên `search_files` không nên được phép đọc toàn bộ máy chủ nếu use case chỉ cần một thư mục dữ liệu được giới hạn.

## 13. Độ tin cậy, timeout và lỗi

MCP server có thể không khả dụng, phản hồi chậm, thay đổi schema hoặc trả lỗi từ hệ thống phía sau. Host cần:

- Đặt timeout cho kết nối, initialize, liệt kê capability và từng tool call.
- Giới hạn số lần retry; chỉ retry lỗi tạm thời và đánh giá tính idempotent của thao tác.
- Giới hạn số tool call và số vòng hội thoại trong một request.
- Có circuit breaker hoặc bulkhead khi một server ảnh hưởng đến nhiều request.
- Xử lý trường hợp server khởi động lại, session hết hạn hoặc capability thay đổi.
- Phân biệt lỗi transport, lỗi protocol, lỗi tool và lỗi nghiệp vụ từ hệ thống đích.
- Không trả stack trace, token hoặc chi tiết hạ tầng trong câu trả lời cho người dùng.

Với tool có tác động, timeout không có nghĩa thao tác chắc chắn chưa xảy ra. Trước khi retry, cần kiểm tra trạng thái hoặc dùng idempotency key để tránh thực hiện hai lần.

## 14. Quan sát và quản lý phiên bản

Để điều tra một lần gọi qua nhiều lớp, nên ghi nhận metadata có cấu trúc:

- Correlation ID và trace/span ID của request nghiệp vụ.
- MCP server name, phiên bản, transport và trạng thái kết nối.
- Tool name, phiên bản schema hoặc capability đã khám phá.
- Thời gian từng tool call, trạng thái, timeout và số lần retry.
- Model/provider, response ID và số vòng tool calling nếu có.
- Quyết định authorization, human approval và kết quả validation.

Không log access token, API key, toàn bộ arguments nhạy cảm hoặc resource content theo mặc định. Những ID có cardinality cao nên nằm trong log/trace thay vì metric label.

Schema tool là hợp đồng giữa server và client. Khi thay tên tool, kiểu tham số hoặc ý nghĩa kết quả, cần xem đó là thay đổi tương thích. Nên version hóa server, mô tả thay đổi, kiểm tra client tương thích và triển khai theo lộ trình có thể rollback.

## 15. Kiểm thử tích hợp MCP

Nên kiểm thử cả giao thức, tool callback và hành vi nghiệp vụ:

1. Client khởi tạo thành công và thương lượng phiên bản/capability tương thích.
2. Client khám phá đúng tools, resources và prompts được server công bố.
3. Schema tool được ánh xạ đúng sang `ToolCallback`.
4. Tool call có arguments hợp lệ được chuyển đến đúng server và trả kết quả đúng.
5. Arguments sai kiểu, thiếu trường hoặc vượt giới hạn bị từ chối.
6. Người dùng không có quyền không thể đọc resource hoặc thực thi tool.
7. Tool output chứa dữ liệu nhạy cảm hoặc prompt injection được lọc và xử lý đúng.
8. Server timeout, ngắt kết nối, trả lỗi protocol hoặc thay schema được xử lý an toàn.
9. Tool có tác động không bị thực thi lặp khi retry.
10. Model không gọi tool ngoài danh sách được cấp cho request.

Có thể dùng MCP server giả lập hoặc test server cục bộ để kiểm tra giao thức mà không phụ thuộc dịch vụ production. Integration test với server thật cần dùng credential giới hạn quyền và dữ liệu thử nghiệm.

## 16. Tự kiểm tra

1. MCP Host, MCP Client và MCP Server khác nhau ở vai trò nào?
2. Vì sao MCP không phải model hoặc agent?
3. Tools, resources và prompts có mục đích khác nhau như thế nào?
4. Model đề xuất tool call thì thành phần nào thực sự thực thi thao tác MCP?
5. Spring AI dùng `ToolCallbackProvider` để kết nối MCP tools với `ChatClient` như thế nào?
6. Vì sao resource và prompt MCP không tự động trở thành tool cho model?
7. Những kiểm tra nào cần thực hiện trước khi một MCP tool được phép thay đổi dữ liệu?
8. Cần xử lý ra sao khi MCP server timeout trong lúc tool có thể đã thực thi?

MCP tạo ra một giao ước chung giữa ứng dụng và các dịch vụ cung cấp ngữ cảnh/công cụ. Trong Spring AI, MCP client kết nối server, tool callback provider đưa MCP tools vào `ChatClient`, còn model chỉ đề xuất hành động dựa trên tool definition. Ứng dụng Spring Boot vẫn là nơi điều phối, xác thực quyền, kiểm tra dữ liệu và quyết định kết quả nào được phép sử dụng.
