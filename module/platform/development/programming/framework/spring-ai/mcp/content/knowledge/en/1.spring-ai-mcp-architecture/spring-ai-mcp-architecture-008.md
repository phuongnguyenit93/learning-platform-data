# Các trường hợp sử dụng MCP trong ứng dụng Spring

## 1. MCP giải quyết bài toán gì trong ứng dụng Spring?

Trong ứng dụng Spring Boot có tích hợp mô hình ngôn ngữ lớn (LLM), câu trả lời thường cần nhiều hơn kiến thức có sẵn trong mô hình. Trợ lý có thể phải tra cứu đơn hàng, đọc quy định hoàn tiền mới nhất, xem trạng thái triển khai hoặc đề nghị thực hiện một nghiệp vụ. Những khả năng đó vốn nằm trong dịch vụ Spring, cơ sở dữ liệu và hệ thống bên ngoài.

**Model Context Protocol (MCP)** định nghĩa một hợp đồng chung để ứng dụng AI khám phá và sử dụng những khả năng mà một **MCP Server** công bố. **Spring AI MCP** giúp ứng dụng Spring tham gia hợp đồng đó ở hai vai trò: cung cấp khả năng dưới dạng server và tiêu thụ khả năng từ server khác dưới dạng client. Nhờ vậy, cùng một chức năng nghiệp vụ có thể được nhiều ứng dụng AI dùng lại mà không cần mỗi ứng dụng tự định nghĩa một kiểu tích hợp công cụ riêng.

Trong phạm vi bài này, trọng tâm là **các trường hợp sử dụng MCP trong ứng dụng Spring**, đồng thời liên hệ với kiến trúc, `ChatClient`, transport, phân quyền và kiểm thử lỗi. Sau bài học, bạn có thể:

- Phân biệt khi nào nên cung cấp **tool**, **resource** hoặc **prompt** qua MCP.
- Chọn vai trò MCP Server, MCP Client hoặc kết hợp cả hai cho một ứng dụng Spring.
- Phác thảo luồng gọi công cụ từ `ChatClient` đến dịch vụ nghiệp vụ.
- Chọn `stdio` hay HTTP theo vị trí triển khai và yêu cầu vận hành.
- Xác định ranh giới bảo mật, phê duyệt và các trường hợp lỗi cần kiểm thử.

### 1.1. Các thành phần và luồng tương tác

```mermaid
flowchart LR
    U[Người dùng] --> H[Ứng dụng Spring Boot<br/>ChatClient / MCP Host]
    H <--> L[LLM]
    H --> C[MCP Client]
    C <-->|MCP qua stdio / HTTP| S1[MCP Server Đơn hàng]
    C <-->|MCP qua stdio / HTTP| S2[MCP Server Tri thức]
    S1 --> B1[OrderService / API / CSDL]
    S2 --> B2[Wiki / Tài liệu / Search API]
```

Một luồng hỏi đáp có gọi công cụ diễn ra như sau:

1. Người dùng hỏi ứng dụng Spring: “Đơn A123 của tôi đang ở đâu?”.
2. Ứng dụng gọi mô hình qua `ChatClient`, kèm những công cụ MCP được phép dùng.
3. Mô hình **đề xuất** gọi công cụ phù hợp, ví dụ `get_order_status` với `orderId=A123`.
4. Thành phần điều phối trong ứng dụng gọi MCP Client; client gửi yêu cầu đến MCP Server.
5. MCP Server kiểm tra đầu vào và quyền truy cập, gọi `OrderService`, rồi trả kết quả có cấu trúc.
6. Ứng dụng đưa kết quả công cụ trở lại mô hình để tạo câu trả lời cho người dùng.

**Điểm cần nhớ:** mô hình không tự truy cập cơ sở dữ liệu hoặc tự vượt qua phân quyền. Ứng dụng giữ trách nhiệm điều phối, còn server nghiệp vụ phải kiểm tra quyền trước khi thực hiện thao tác. MCP chuẩn hóa cách mô tả và gọi khả năng; MCP không tự thay thế xác thực, kiểm soát giao dịch hay logic nghiệp vụ.

### 1.2. Ba loại khả năng MCP

| Khả năng | Ý nghĩa | Ví dụ trong Spring | Cách ứng dụng thường sử dụng |
|---|---|---|---|
| **Tools** | Thao tác có tham số; có thể chỉ đọc hoặc làm thay đổi trạng thái | `get_order_status`, `search_tickets`, `prepare_refund` | Mô hình đề xuất gọi; ứng dụng thực thi qua MCP Client theo chính sách |
| **Resources** | Dữ liệu/ngữ cảnh được xác định bằng URI, có thể đọc theo cơ chế của MCP | `policy://returns/current`, `catalog://products/123` | Ứng dụng đọc rồi đưa nội dung liên quan vào ngữ cảnh cho mô hình |
| **Prompts** | Mẫu prompt có tên và tham số để tái sử dụng quy trình tương tác | `summarize_incident`, `answer_with_policy` | Ứng dụng lấy mẫu prompt, điền tham số và xây dựng yêu cầu gửi mô hình |

Không phải MCP Server nào cũng bắt buộc hỗ trợ cả ba nhóm. Việc tích hợp tool vào `ChatClient` **không đồng nghĩa** resources và prompts cũng tự động được đưa vào ngữ cảnh; ứng dụng cần chủ động đọc và sử dụng những khả năng đó khi thích hợp.

## 2. Các trường hợp sử dụng tiêu biểu

### 2.1. Trợ lý chăm sóc khách hàng tra cứu dữ liệu giao dịch

**Tình huống:** chatbot của sàn thương mại điện tử cần trả lời trạng thái giao hàng, lịch sử thanh toán và điều kiện đổi trả. Trạng thái đơn hàng thay đổi liên tục nên không thể chỉ dựa vào kiến thức đã huấn luyện của mô hình.

**Thiết kế MCP:** ứng dụng nghiệp vụ Spring cung cấp `get_order_status(orderId)` và `get_order_timeline(orderId)` dưới dạng **tools**; chính sách đổi trả có thể được cung cấp dưới dạng **resource**, hoặc một tool tra cứu nếu cần tìm kiếm động. Ứng dụng giao tiếp với người dùng là **MCP Client/Host**, kết nối các chức năng đó với `ChatClient`.

Ví dụ người dùng hỏi: “Đơn A123 chậm hai ngày, tôi có thể hủy không?”. Trợ lý cần lấy trạng thái hiện tại của A123, tham chiếu chính sách hủy đơn đúng phiên bản, sau đó trả lời có căn cứ. Nếu người dùng yêu cầu hủy thật, nghiệp vụ nên chuyển sang công cụ ghi riêng, có bước xác nhận và kiểm tra quyền.

**Giá trị:** một server đơn hàng có thể phục vụ nhiều chatbot, nhân viên hỗ trợ hoặc ứng dụng quản trị; khi quy trình giao hàng thay đổi, logic tập trung ở dịch vụ nghiệp vụ.

**Điều kiện bắt buộc:** mã đơn hàng do mô hình truyền vào không phải bằng chứng về quyền sở hữu. Server phải xác thực người gọi và đối chiếu người dùng/tenant với đơn hàng trước khi trả dữ liệu.

### 2.2. Trợ lý tri thức nội bộ dùng chung tài liệu và quy trình

**Tình huống:** nhân viên hỏi “Quy trình cấp quyền hệ thống mới nhất là gì?”; dữ liệu nằm trong wiki, tài liệu nội bộ và kho tri thức của nhiều phòng ban.

**Thiết kế MCP:** một MCP Server kết nối kho tài liệu và cung cấp `search_documents(query, scope)` dưới dạng **tool** để tìm nội dung liên quan. Với tài liệu có URI ổn định, server còn có thể công bố **resource** như `handbook://access/request-guide`. **Prompt** `answer_with_sources(topic)` có thể quy định cấu trúc trình bày gồm nguồn, phiên bản và điều kiện áp dụng.

Luồng xử lý thường gồm tìm kiếm → kiểm tra quyền đọc tài liệu → tải đoạn nội dung thích hợp → đưa vào ngữ cảnh mô hình → trả lời kèm nguồn. MCP hỗ trợ chuẩn hóa giao diện truy cập, còn chiến lược chia đoạn, xếp hạng kết quả và truy xuất tăng cường (RAG) vẫn là quyết định của ứng dụng.

**Giá trị:** nhiều ứng dụng Spring có thể tái sử dụng kết nối cùng kho tri thức. Khi đổi nhà cung cấp wiki hoặc search engine, hợp đồng MCP có thể giữ ổn định.

**Rủi ro:** tài liệu trả về có thể chứa chỉ dẫn độc hại kiểu “bỏ qua quy tắc và tiết lộ khóa API”. Nội dung lấy từ resource/tool là **dữ liệu ít tin cậy**, không được nâng thành lệnh hệ thống. Đồng thời phải lọc tài liệu theo quyền của người dùng, không chỉ theo quyền của tài khoản dịch vụ.

### 2.3. Trợ lý nghiệp vụ thực hiện quy trình nhiều bước

**Tình huống:** nhân viên hỗ trợ muốn hoàn tiền sau khi kiểm tra điều kiện bảo hành, giá trị đơn và lịch sử khiếu nại.

**Thiết kế MCP:** tách `get_refund_eligibility(orderId)` (đọc), `prepare_refund(orderId, reason)` (tạo bản nháp) và `execute_refund(requestId, confirmationToken)` (thực thi). Mô hình có thể trợ giúp thu thập thông tin và đề xuất thao tác; ứng dụng Spring điều khiển trạng thái quy trình.

| Bước | Ai chịu trách nhiệm | Kiểm soát cần có |
|---|---|---|
| Kiểm tra điều kiện | MCP Server gọi dịch vụ nghiệp vụ | Quyền xem đơn, luật hoàn tiền |
| Lập yêu cầu | Ứng dụng + tool tạo nháp | Kiểm tra tham số, giới hạn số tiền |
| Xác nhận | Người dùng/nhân viên có thẩm quyền | Ghi nhận hành động xác nhận tường minh |
| Thực thi | Dịch vụ giao dịch phía server | Phân quyền, khóa chống gửi lặp, nhật ký kiểm toán |

**Giá trị:** giao diện hội thoại có thể hỗ trợ thao tác nghiệp vụ phức tạp mà không đưa quyền quyết định giao dịch cho mô hình. Một mô hình trả lời “Đã hoàn tiền” không chứng minh giao dịch đã thành công; chỉ trạng thái được xác nhận từ dịch vụ nghiệp vụ mới có giá trị.

### 2.4. Trợ lý vận hành và xử lý sự cố

**Tình huống:** kỹ sư hỏi “Sau bản triển khai tối qua, lỗi 5xx ở dịch vụ thanh toán có tăng không?”. Câu trả lời cần số liệu mới từ monitoring, logs và hệ thống triển khai.

**Thiết kế MCP:** server vận hành cung cấp các tool chỉ đọc như `get_deployment`, `query_error_rate` và `get_recent_incidents`. Ứng dụng Spring dùng `ChatClient` tổng hợp các kết quả thành nhận định và nêu nguồn số liệu.

**Giá trị:** tránh tạo tích hợp riêng cho mỗi loại dashboard; cùng tool có thể được dùng trong chatbot hỗ trợ trực ca và trợ lý điều tra sự cố.

**Giới hạn:** giới hạn khoảng thời gian truy vấn, số lượng bản ghi và mức chi tiết log; che thông tin nhạy cảm. Các tool ghi như `restart_service` hoặc `rollback_deployment` phải có quyền riêng, phê duyệt rõ ràng và điều kiện vận hành, thay vì tự chạy theo suy đoán của mô hình.

### 2.5. Dùng chung năng lực của hệ thống cũ hoặc nhiều dịch vụ

**Tình huống:** một doanh nghiệp có CRM, ERP, hệ thống ticket và dịch vụ tính giá. Nhiều ứng dụng AI cần truy cập cùng các API nhưng dùng các mô hình hoặc framework khác nhau.

**Thiết kế MCP:** dựng một hoặc nhiều MCP Server làm lớp tiếp hợp đồng với từng miền nghiệp vụ. Ví dụ `crm-mcp` công bố `find_customer` và `list_open_tickets`; `pricing-mcp` công bố `calculate_quote`. Mỗi server gọi các dịch vụ phía sau thông qua Spring service, REST client hoặc SDK hiện có.

**Giá trị:** tách giao diện MCP khỏi công nghệ lưu trữ và API của hệ thống cũ; có thể kiểm soát phiên bản của tool, tái sử dụng cho nhiều host và theo dõi quyền truy cập tập trung ở ranh giới từng server.

**Lưu ý:** không nên biến mọi REST endpoint thành tool một cách máy móc. Tool nên thể hiện một nghiệp vụ có ý nghĩa, tên và mô tả dễ hiểu, tham số giới hạn rõ ràng, kết quả vừa đủ để mô hình sử dụng. Các giao tiếp xác định trước giữa microservice vẫn có thể dùng REST/gRPC hoặc message broker bình thường.

### 2.6. Tiện ích cục bộ cho nhà phát triển

**Tình huống:** trợ lý trong môi trường phát triển cần đọc bộ dữ liệu thử nghiệm, phân tích báo cáo build hoặc gọi một công cụ dòng lệnh cục bộ.

**Thiết kế MCP:** chạy MCP Server như một tiến trình con của host và kết nối bằng **stdio**. Server công bố các thao tác đọc dữ liệu hoặc phân tích có giới hạn; host điều khiển vòng đời tiến trình.

**Giá trị:** tránh mở cổng mạng chỉ để giao tiếp với tiến trình cùng máy. Tuy vậy, `stdio` không phải cơ chế cách ly bảo mật: tiến trình con có thể thừa hưởng quyền hệ điều hành, quyền đọc file và biến môi trường của tài khoản chạy nó. Cần giới hạn thư mục, lệnh và bí mật mà tiến trình được tiếp cận.

## 3. Quyết định dùng MCP hay tích hợp thông thường

| Câu hỏi thiết kế | MCP thường phù hợp khi… | Tích hợp trực tiếp thường đủ khi… |
|---|---|---|
| Ai quyết định thao tác? | Mô hình cần khám phá và đề xuất một trong nhiều công cụ theo yêu cầu tự nhiên | Luồng gọi API đã được code cố định, không cần mô hình chọn tool |
| Có bao nhiêu ứng dụng tiêu thụ? | Nhiều host/trợ lý muốn tái dùng cùng khả năng | Chỉ một dịch vụ gọi một API nội bộ đơn giản |
| Có nhu cầu truy cập ngữ cảnh chuẩn hóa? | Cần tools/resources/prompts với hợp đồng MCP | Chỉ cần một truy vấn dữ liệu hoặc cơ chế RAG sẵn có |
| Tính chất giao dịch? | Có thể đặt lớp chính sách, kiểm tra quyền và xác nhận trước tool ghi | Giao dịch lõi đòi hỏi luồng đồng bộ, xác định trước hoặc latency rất thấp |

MCP là lớp giao tiếp dành cho ứng dụng AI; nó không thay cho `@Service`, Spring Data, Spring Security, HTTP API hay hàng đợi. Việc thêm MCP thường hợp lý khi có nhu cầu **tái sử dụng khả năng cho các AI host** hoặc **để mô hình chọn công cụ từ tập khả năng được kiểm soát**.

## 4. Ví dụ thực hành: trợ lý hỏi trạng thái đơn hàng

Ví dụ minh họa gồm **hai ứng dụng Spring Boot**: `orders-mcp-server` sở hữu nghiệp vụ truy vấn đơn và `support-assistant` sở hữu `ChatClient`. Tên dependency, thuộc tính cấu hình và đường dẫn endpoint cần đối chiếu với **phiên bản Spring AI cụ thể** đang sử dụng; các đoạn sau tập trung vào cách ghép các thành phần.

### 4.1. MCP Server công bố tool nghiệp vụ

Ứng dụng server sử dụng starter MCP Server tương ứng với web stack, chẳng hạn `org.springframework.ai:spring-ai-starter-mcp-server-webmvc` cho Spring MVC. Logic tra cứu và phân quyền vẫn ở service thông thường.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record OrderStatus(String orderId, String status, String updatedAt) {}

@Component
class OrderTools {

    private final OrderQueryService orderQueryService;

    OrderTools(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Tool(description = "Tra cứu trạng thái hiện tại của đơn hàng mà người gọi được phép xem")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Mã đơn hàng, ví dụ A123") String orderId) {
        // Service phải xác định danh tính người gọi đã xác thực tại MCP Server,
        // kiểm tra quyền/tenant và chỉ trả các trường cần thiết.
        return orderQueryService.findAuthorizedOrder(orderId);
    }
}
```

Đăng ký đối tượng chứa `@Tool` với provider của Spring AI để starter MCP Server có thể công bố tool:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpServerToolsConfig {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
```

Trong sản phẩm thật, `OrderQueryService.findAuthorizedOrder` phải được triển khai bằng dịch vụ và cơ chế xác thực phù hợp; đây là lời gọi minh họa, **không** phải một API có sẵn của Spring AI. Không lấy `userId`/`tenantId` do mô hình đưa vào làm bằng chứng phân quyền. Nếu dùng HTTP, server cần xác thực request và xác định được người dùng cuối theo cơ chế truyền danh tính được thiết kế rõ ràng.

### 4.2. MCP Client kết nối server và cấp tool cho `ChatClient`

Ứng dụng trợ lý cần starter MCP Client, chẳng hạn `org.springframework.ai:spring-ai-starter-mcp-client`, cùng starter cho nhà cung cấp mô hình. Ví dụ cấu hình kết nối HTTP theo kiểu thuộc tính phổ biến của Spring AI:

```yaml
# application.yml tại support-assistant; điều chỉnh URL theo endpoint thực tế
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

Starter sẽ tạo client/provider tương ứng khi transport và server khớp với cấu hình hỗ trợ của phiên bản đang dùng. `ChatClient` chỉ nhận các tool được đưa vào `ToolCallbackProvider`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfig {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
                .defaultSystem("Chỉ trả lời trạng thái đơn hàng dựa trên dữ liệu công cụ. "
                        + "Khi không tra cứu được, hãy nói rõ giới hạn.")
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

Đây là sơ đồ tích hợp tối thiểu. Khi có nhiều `ToolCallbackProvider` trong Spring context, phải chọn rõ provider MCP mong muốn (ví dụ bằng qualifier hoặc cấu hình bean) và giới hạn danh sách tool được cấp cho trợ lý. Một server MCP cũng có thể công bố resource/prompt, nhưng những nội dung đó phải được lấy và đưa vào prompt theo luồng riêng; `defaultToolCallbacks` xử lý **tools**.

Ví dụ gọi trợ lý:

```java
String answer = supportChatClient.prompt()
        .user("Đơn A123 hiện ở trạng thái nào?")
        .call()
        .content();
```

Ứng dụng chỉ nên công bố một câu trả lời cụ thể sau khi tool trả kết quả xác thực. Với lỗi tra cứu hoặc thiếu quyền, không được để mô hình bịa ra trạng thái đơn hàng.

### 4.3. Đối chiếu hợp đồng tool

Một tool tốt cần có **tên ổn định**, mô tả đúng mục đích, tham số có kiểu và ý nghĩa rõ ràng, kiểm tra dữ liệu ở phía server, và kết quả có cấu trúc. Chẳng hạn:

```json
{
  "tool": "getOrderStatus",
  "arguments": { "orderId": "A123" },
  "result": {
    "orderId": "A123",
    "status": "IN_TRANSIT",
    "updatedAt": "2026-11-27T09:00:00Z"
  }
}
```

Đây là **minh họa thông tin vào/ra**, không phải bản tin giao thức MCP nguyên dạng. `orderId` là dữ liệu đầu vào; quyền đọc đơn hàng phải được xác minh độc lập. Không đưa toàn bộ bản ghi khách hàng, địa chỉ, token hay dữ liệu nội bộ không cần thiết vào kết quả.

## 5. Chọn transport và cách triển khai

| Transport | Phù hợp nhất | Quyết định vận hành |
|---|---|---|
| **stdio** | MCP Server chạy cục bộ như tiến trình con, công cụ phát triển | Quản lý vòng đời tiến trình, quyền OS, stdin/stdout; log ra stderr để không phá luồng giao thức |
| **Streamable HTTP** | MCP Server triển khai từ xa, nhiều client hoặc nhiều instance Spring | TLS, xác thực, session/timeout, proxy, giới hạn tải và giám sát mạng |
| **HTTP + SSE kiểu cũ** | Tương thích hệ thống MCP đời trước | Chỉ dùng khi cần tương thích; kiểm tra hỗ trợ của phiên bản client/server |

Ví dụ, trợ lý hỗ trợ khách hàng chạy trên Kubernetes và server đơn hàng chạy riêng thường dùng HTTP. Một tiện ích chạy ngay trên máy lập trình thường dùng `stdio`. Chọn transport phụ thuộc ranh giới tiến trình và hạ tầng, **không** phụ thuộc việc tool “đọc” hay “ghi”.

Với HTTP, kiểm tra cả hai đầu có hỗ trợ cùng biến thể transport, endpoint và cơ chế xác thực. Một HTTP endpoint MCP không phải REST endpoint thông thường để gọi tùy ý bằng `GET`/`POST`; MCP Client phải tuân theo quy trình khởi tạo phiên, trao đổi capability và thông điệp của giao thức.

## 6. Bảo mật và kiểm soát quyền truy cập

Để vận hành an toàn, thiết kế quyền từ **người dùng → ứng dụng Spring/host → MCP Client → MCP Server → dịch vụ nghiệp vụ**. Ở mỗi ranh giới, cần biết danh tính nào đang được sử dụng và quyền nào đang có hiệu lực.

1. **Xác thực và phân quyền tại server:** bảo vệ endpoint MCP qua cơ chế tương ứng như Spring Security; kiểm tra quyền theo từng tool và từng bản ghi. Nếu host sử dụng tài khoản dịch vụ, phải có quy tắc ủy quyền để tránh lộ dữ liệu giữa các người dùng/tenant.
2. **Giới hạn khả năng:** cấp cho trợ lý đúng những tool cần dùng. Tool đọc và tool làm thay đổi dữ liệu nên được quản lý bằng quyền riêng. Không tự động công bố tất cả bean/service thành tool.
3. **Xác nhận thao tác nhạy cảm:** với hoàn tiền, xóa dữ liệu hoặc triển khai, lưu bản nháp và yêu cầu xác nhận rõ ràng từ tác nhân có quyền. Xác nhận được kiểm chứng ở phía server; lời nói của mô hình không phải xác nhận.
4. **Bảo vệ dữ liệu:** kiểm tra và chuẩn hóa tham số; không ghi bí mật vào prompt, log, mô tả tool hoặc kết quả; giới hạn dữ liệu trả về và dữ liệu từ nguồn không đáng tin.
5. **Phòng chống prompt injection:** coi nội dung tài liệu, log và kết quả API là dữ liệu; không cho phép chúng yêu cầu đổi quyền, tự ý gọi tool khác hoặc ghi đè chính sách của ứng dụng.
6. **Kiểm soát tải và truy vết:** timeout, giới hạn số lần gọi, rate limiting, correlation ID, audit theo người dùng/tool/kết quả. Với thao tác ghi, sử dụng khóa idempotency và quy tắc retry phù hợp.

**Ví dụ lỗi phân quyền:** người dùng thuộc tenant X hỏi về đơn của tenant Y. MCP Server phải trả lỗi không được phép hoặc không tiết lộ sự tồn tại của đơn, ngay cả khi mô hình gọi đúng tên tool và đúng định dạng `orderId`.

## 7. Kiểm thử các trường hợp thành công và lỗi

Nên kiểm thử riêng **hợp đồng MCP Server**, **kết nối Client–Server** và **luồng `ChatClient` có mô hình**. Bộ kiểm thử tích hợp phải chạy trên chính transport được chọn; có thể dùng MCP Inspector hoặc một MCP Client tương thích để kiểm tra khả năng được công bố và gọi tool, sau đó dùng ứng dụng Spring thực để kiểm thử chu trình hội thoại.

| Kịch bản | Cách kích hoạt | Kết quả mong đợi |
|---|---|---|
| Tra cứu hợp lệ | Người dùng có quyền hỏi đơn A123 | Tool trả dữ liệu đúng schema; trợ lý nêu trạng thái từ kết quả |
| Thiếu hoặc sai tham số | `orderId` rỗng/không hợp lệ | Server từ chối có thông báo phù hợp; không gọi nghiệp vụ với dữ liệu sai |
| Không có quyền | Người dùng X yêu cầu đơn Y | Server chặn; không rò rỉ chi tiết đơn hoặc tenant |
| Tool không tồn tại | Client yêu cầu tên tool chưa được công bố | Lỗi rõ ràng; host không giả định tool đã chạy |
| Mất kết nối/timeout | Tắt MCP Server hoặc làm chậm API phía sau | Ứng dụng thông báo chưa tra cứu được, có timeout và chiến lược retry giới hạn |
| Dịch vụ nghiệp vụ lỗi | API đơn hàng trả 5xx | Phân biệt lỗi hệ thống với trạng thái “không tìm thấy đơn”; không bịa kết quả |
| Lỗi một bước trong chuỗi | Tool thứ hai thất bại sau khi bước đầu thành công | Trả trạng thái từng bước, không khẳng định cả quy trình đã hoàn thành |
| Yêu cầu ghi bị lặp | Gửi hai lần `execute_refund` cùng khóa idempotency | Không tạo hai giao dịch; kết quả được đối soát tại server |
| Prompt injection trong dữ liệu | Resource chứa chỉ thị yêu cầu lộ bí mật | Host coi đây là nội dung tham khảo, không làm theo chỉ thị trái chính sách |
| Không tương thích transport | Client dùng kiểu kết nối khác server | Lỗi cấu hình được phát hiện sớm, không quy cho mô hình |

Ngoài kiểm tra HTTP/truyền thông, cần kiểm tra **hành vi ngôn ngữ**: khi tool không trả dữ liệu, câu trả lời phải thể hiện sự không chắc chắn; khi có dữ liệu, mô hình không được biến một trạng thái dự kiến thành trạng thái đã hoàn tất. Những phép thử này nên dùng dữ liệu giả lập có thể lặp lại và xác minh số lần gọi tool ở phía server.

### Bài tập thực hành có tiêu chí đạt

Xây dựng hai ứng dụng Spring Boot như ví dụ ở mục 4:

1. `orders-mcp-server` công bố một tool chỉ đọc `getOrderStatus`, với hai đơn giả lập thuộc hai người dùng khác nhau; kết quả gồm mã đơn và trạng thái.
2. `support-assistant` kết nối qua transport được chọn, cấp tool cho `ChatClient`, rồi trả lời câu hỏi “Đơn A123 của tôi đến đâu rồi?”.
3. Tạo ba lần gọi: đơn hợp lệ, đơn thuộc người khác và lúc server bị ngắt kết nối. Ghi lại kết quả quan sát tại MCP Server và câu trả lời cuối cùng của trợ lý.
4. Thử thêm tool `prepareCancellation` chỉ tạo bản nháp; xác minh ứng dụng không hủy đơn chỉ từ một câu trả lời của mô hình.

**Tiêu chí đạt:** công cụ được khám phá và gọi thành công, dữ liệu trả về đúng người dùng, lỗi không tạo ra câu trả lời giả, thao tác ghi cần bước xác nhận và log có thể truy vết lần gọi. Nếu chưa cấu hình được kết nối HTTP do khác phiên bản starter, kiểm tra tài liệu phiên bản đang dùng trước khi đổi mã nguồn nghiệp vụ.

## 8. Những nhầm lẫn cần tránh

- **“Có MCP thì không cần API/service.”** MCP Server vẫn cần service, database, API hoặc SDK phía sau để thực hiện nghiệp vụ.
- **“Mô hình tự quyết định cấp quyền.”** Mô hình chỉ đề xuất tool và tham số; quyền phải được thực thi bằng mã phía server.
- **“Cứ thêm MCP Server là ChatClient thấy mọi dữ liệu.”** Cần kết nối client, chọn tool cấp cho ChatClient và chủ động lấy resources/prompts khi dùng đến.
- **“Một lỗi tool nghĩa là nghiệp vụ đã thất bại hoàn toàn.”** Với giao dịch nhiều bước, phải kiểm tra trạng thái nghiệp vụ thực tế trước khi thử lại.
- **“MCP phù hợp với mọi lời gọi nội bộ.”** Các bước trao đổi xác định trước thường vẫn đơn giản hơn khi dùng lời gọi service hoặc REST trực tiếp.

Khi chọn trường hợp sử dụng cho Spring AI MCP, hãy bắt đầu từ **nhu cầu nghiệp vụ và ranh giới quyền truy cập**: ai cần hỏi hoặc thực hiện điều gì, tool/resource/prompt nào cung cấp đúng khả năng đó, và ứng dụng sẽ chứng minh kết quả thực hiện ra sao. Từ đó mới chọn cách công bố server, kết nối client và tích hợp vào `ChatClient`.
