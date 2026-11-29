# Triển khai chế độ stateless và xác định tính năng không khả dụng

Khi triển khai **Spring AI MCP Server qua HTTP**, bạn có thể lựa chọn một cách xử lý mà server **không duy trì phiên MCP riêng cho từng client giữa các HTTP request**. Cách tổ chức này thường được gọi là **stateless**. Nó thuận lợi cho những MCP tool đọc dữ liệu, truy vấn dịch vụ nghiệp vụ hoặc tính toán độc lập: một request có thể được xử lý bởi bất kỳ instance đủ điều kiện nào, sau đó instance kết thúc công việc mà không phải ghi nhớ hội thoại của client.

Đổi lại, một số tính năng MCP cần **kênh giao tiếp lâu dài, subscription, phiên đăng ký, cơ chế gửi thông điệp từ server đến client hoặc trạng thái riêng theo client** sẽ không hoạt động chỉ nhờ bật một cờ stateless. Muốn cung cấp chúng, hệ thống phải có cơ chế trạng thái và định tuyến thật sự phù hợp; nếu không có, phải **không công bố capability liên quan**, kiểm tra tính năng trước khi gọi và chọn hành vi thay thế an toàn.

Bài thuộc chương **Triển khai MCP Server qua HTTP** của module **SPRING_AI_MCP**. Ví dụ tập trung vào **Streamable HTTP** để một ứng dụng AI sử dụng **ChatClient → MCP Client → MCP Server → dịch vụ nghiệp vụ**. Khái niệm stateless được áp dụng cho **phía MCP Server**, không đồng nghĩa mô hình AI không có lịch sử hội thoại, backend không có cơ sở dữ liệu hoặc giao thức MCP không có bước initialize.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTTP request độc lập**, **MCP session**, **state của nghiệp vụ** và **conversation memory của ChatClient**.
2. Mô tả vòng đời MCP **initialize → notifications/initialized → tools/list → tools/call** khi HTTP Server không giữ session riêng.
3. Định hướng cấu hình MCP Server stateless trong Spring AI và biết phải xác minh API/thuộc tính của phiên bản đang dùng.
4. Xây dựng một tool Java đọc dữ liệu có kiểm tra quyền mà không dựa vào bộ nhớ của phiên MCP.
5. Nhận diện nhóm tính năng có thể phục vụ theo từng request và nhóm tính năng cần state/kênh hai chiều như subscription, notification, sampling hoặc elicitation.
6. Hiểu các điều kiện bổ sung để scale-out sau load balancer, xử lý xác thực, timeout, retry và idempotency.
7. Kiểm thử không phát **Mcp-Session-Id**, không phụ thuộc sticky session và không quảng cáo tính năng chưa triển khai.
8. Giải thích rõ giới hạn khi đưa kết quả từ MCP Server stateless về Spring AI ChatClient.

## 2. Bối cảnh: một server tồn kho cho nhiều trợ lý

Một doanh nghiệp có nhiều ứng dụng trợ lý kho. Mỗi trợ lý cần hỏi trạng thái tồn kho tại thời điểm hiện tại:

> Tồn kho khả dụng của SKU-18 trong kho HCM là bao nhiêu?

Nhóm phát triển xây dựng **inventory-mcp** cung cấp tool **get_stock(sku, warehouseCode)**. Tool truy cập **InventoryService** và trả một kết quả có cấu trúc. Ba instance của MCP Server chạy phía sau HTTP load balancer.

Nếu MCP Server giữ một session tùy biến trong bộ nhớ instance A, request tiếp theo được chuyển tới instance B có thể không truy cập được session đó. Khi chức năng chỉ là tra cứu tồn kho theo một request, giữ state trên từng instance mang thêm chi phí vận hành không cần thiết.

Với mô hình **stateless**:

- Mỗi request mang thông tin cần thiết để xác thực và thực thi, chẳng hạn định danh người gọi đã được xác minh và tham số tool.
- Server không cần nhớ client trước đó đã gọi tool nào để có thể xử lý request mới.
- Dữ liệu tồn kho được lấy từ dịch vụ nghiệp vụ hoặc nguồn dữ liệu có thẩm quyền, không lấy từ biến nhớ tạm của kết nối.
- Kết quả được trả về cho request tương ứng; client chuyển nó thành **tool result** để ChatClient tiếp tục hội thoại.

Tuy nhiên, nếu muốn server **chủ động gửi thông báo khi một SKU thay đổi mà client không gửi request mới**, bài toán đã khác: bạn cần kênh nhận thông báo, thông tin ai đã đăng ký, quyền của subscription và cách định tuyến sự kiện tới đúng client. Một server stateless đơn giản không thể tự tạo ra toàn bộ cơ chế này.

## 3. Stateless chính xác ở lớp nào?

Từ **stateless** dễ bị hiểu sai vì ứng dụng thường có nhiều loại trạng thái. Bảng sau giúp xác định ranh giới:

| Lớp | Stateless có nghĩa gì? | Vẫn có thể có gì? |
|---|---|---|
| **HTTP request** | Mỗi POST được xử lý độc lập; không dựa vào TCP connection trước đó. | Header, body, token, trace ID và response của request đó. |
| **MCP Server session** | Server không tạo/giữ một đối tượng session MCP lâu dài cho từng client qua nhiều request. | Thông tin giao thức và capability được cấu hình cố định; trạng thái tạm trong một request. |
| **Dịch vụ nghiệp vụ** | MCP transport không lưu trạng thái phiên trong instance. | CSDL, cache nghiệp vụ, kho dữ liệu, transaction và lịch sử đơn hàng. |
| **ChatClient / LLM** | Không liên quan trực tiếp đến lựa chọn server stateless. | Chat memory, prompt history và vòng gọi model/tool được giữ tại host theo thiết kế. |
| **Bảo mật** | Không dựa vào session MCP trong RAM để nhận diện người dùng ở các request sau. | Xác thực lại từng request bằng cơ chế đáng tin cậy, token hoặc ngữ cảnh bảo mật do hạ tầng cung cấp. |
| **Scale-out** | Instance có thể nhận request độc lập nếu cùng cấu hình và quyền truy cập backend. | Load balancer, tracing, storage chung, quota và giới hạn tài nguyên. |

**Stateless không có nghĩa không có state ở toàn hệ thống.** Ví dụ, tool **reserve_stock** vẫn phải ghi giao dịch vào cơ sở dữ liệu để tránh giữ chỗ trùng. Chỉ có **trạng thái phiên MCP trong tiến trình HTTP Server** là được loại bỏ hoặc hạn chế.

### 3.1. Session ID và access token là hai khái niệm riêng

Trong Streamable HTTP, MCP Server **có thể** cấp header **Mcp-Session-Id** trong phản hồi initialize khi triển khai session. Ở chế độ stateless không dùng session MCP, server thường không cấp header này. Client **không được tự tạo một session ID giả** để gắn vào mọi request.

**Access token** lại là bằng chứng xác thực/ủy quyền ở lớp HTTP hoặc dịch vụ. Server stateless vẫn có thể yêu cầu token trên **mỗi request**. Ngược lại, một session ID do server cấp không tự thay thế access token và không phải giấy phép để truy cập mọi tool.

### 3.2. Stateless không có nghĩa bỏ initialize

MCP có vòng đời khởi tạo và đàm phán giao thức: **initialize**, kiểm tra **protocolVersion/capabilities**, rồi **notifications/initialized**. Việc server không giữ session lâu dài không có nghĩa client được mặc nhiên bỏ qua vòng đời MCP.

Server stateless có thể không nhớ trạng thái initialize giữa các request; điều đó phải được xử lý bởi SDK/transport theo chế độ mà hai bên hỗ trợ. Client vẫn cần tuân thủ hợp đồng khởi tạo do phiên bản MCP đã thống nhất quy định.

## 4. Kiến trúc stateless với Spring AI MCP Server

Một cách triển khai phổ biến là giữ lớp giao thức và lớp nghiệp vụ độc lập:

~~~mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng Spring AI / ChatClient"]
    H <--> LLM["LLM"]
    H --> C["MCP Client / ToolCallback"]
    C --> LB["HTTP Load Balancer"]
    subgraph API["Cụm MCP Server stateless"]
        LB --> A["Instance A: /mcp"]
        LB --> B["Instance B: /mcp"]
        LB --> D["Instance C: /mcp"]
    end
    A --> S["InventoryService"]
    B --> S
    D --> S
    S --> DB[("Dữ liệu tồn kho chung")]
~~~

Mỗi instance có cùng định nghĩa **get_stock** và cùng chính sách xác thực, phân quyền. Nó đọc dữ liệu từ hệ thống nghiệp vụ đủ nhất quán cho mục tiêu sử dụng; không lưu tập tool khác nhau theo một client bất kỳ nếu không có cơ chế phân phối trạng thái phù hợp.

Về phía host, **ChatClient** gắn các callback công cụ được MCP Client khám phá. Mô hình có thể đề nghị gọi **get_stock**, nhưng request thật được tạo bởi lớp tích hợp Spring AI/MCP Client. MCP Server kiểm tra quyền và gọi **InventoryService** rồi gửi kết quả cho MCP Client.

### 4.1. Cùng một hợp đồng tool, nhiều instance

~~~json
{
  "name": "get_stock",
  "description": "Tra cứu tồn kho khả dụng tại một kho được phép truy cập",
  "inputSchema": {
    "type": "object",
    "properties": {
      "sku": {"type": "string"},
      "warehouseCode": {"type": "string"}
    },
    "required": ["sku", "warehouseCode"]
  }
}
~~~

Đây là mô tả schema minh họa; công cụ và schema thực tế được MCP SDK xuất bản từ handler đã đăng ký. **Tất cả instance phía sau cùng một endpoint nên công bố hợp đồng tương thích.** Nếu một instance có tool nhưng instance khác không có, host sẽ gặp tình trạng **tools/list** thành công ở A nhưng **tools/call** thất bại khi được định tuyến sang B.

## 5. Luồng initialize và tools/call khi không giữ session

### 5.1. Trình tự logic

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Server A
    participant B as MCP Server B
    participant DB as InventoryService

    C->>LB: POST /mcp: initialize
    LB->>A: Chuyển initialize
    A-->>C: InitializeResult: version, capabilities
    Note over C,A: Không cấp Mcp-Session-Id trong mô hình ví dụ
    C->>LB: POST /mcp: notifications/initialized
    LB->>B: Chuyển notification
    B-->>C: HTTP 202 nếu được chấp nhận
    C->>LB: POST /mcp: tools/list
    LB->>B: Chuyển tools/list
    B-->>C: Danh sách get_stock
    C->>LB: POST /mcp: tools/call(get_stock)
    LB->>A: Chuyển tools/call
    A->>DB: getStock(sku, warehouseCode)
    DB-->>A: StockSnapshot
    A-->>C: JSON-RPC tool result
~~~

Sơ đồ cho thấy các request có thể được phục vụ bởi **instance khác nhau**. Mỗi instance vẫn phải có khả năng xử lý đúng message trong phạm vi hợp đồng stateless mà SDK hỗ trợ; không lưu state chỉ ở A rồi bắt B đọc theo.

Đối với Streamable HTTP:

- Client gửi JSON-RPC qua **HTTP POST** tới endpoint MCP.
- Response có thể là **application/json** hoặc **text/event-stream**, tùy method và cách server xử lý; một số thông điệp không yêu cầu JSON-RPC response có thể nhận HTTP **202 Accepted**.
- Client có thể cần gửi **MCP-Protocol-Version** sau initialize theo phiên bản transport được sử dụng.
- **Mcp-Session-Id** là cơ chế của server có session; trong ví dụ stateless server không cấp ID nên client không nên gắn header giả.
- Việc một POST trả **SSE** không tự động biến server thành hệ thống giữ session lâu dài. Tuy nhiên, khả năng streaming và gửi request ngược qua stream phải được kiểm tra riêng với SDK/configuration.

### 5.2. Initialize request minh họa

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <token-duoc-cap>

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "inventory-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

Phiên bản **2025-06-18** ở đây chỉ để minh họa định dạng và **không khẳng định là phiên bản mới nhất**. Header Authorization là ví dụ kiến trúc xác thực; tên header và flow bảo mật cần tuân thủ MCP authorization profile và cách tích hợp HTTP thực tế.

Phản hồi giả lập của server không giữ MCP session:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {"tools": {}},
    "serverInfo": {
      "name": "inventory-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

**Không xuất hiện header Mcp-Session-Id** trong ví dụ vì thiết kế server không lưu session MCP. Đây là điểm cần xác minh bằng HTTP response thực tế, không suy ra chỉ từ thuộc tính cấu hình đã ghi vào YAML.

Sau khi client hoàn tất khởi tạo, một lời gọi tool có thể được gửi:

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.org
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-06-18
Authorization: Bearer <token-duoc-cap>

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM"
    }
  }
}
~~~

Kết quả tool có thể trông như sau:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-18\",\"warehouseCode\":\"HCM\",\"available\":42}"
      }
    ],
    "isError": false
  }
}
~~~

Số lượng **42** hoàn toàn là dữ liệu mô phỏng. Ứng dụng thật phải lấy dữ liệu tồn kho từ nguồn có thẩm quyền và kiểm tra người gọi có quyền xem kho **HCM**. Việc host phát request qua HTTP không có nghĩa model biết hoặc có quyền với mọi kho.

## 6. Bắt đầu cấu hình Spring AI MCP Server stateless

Cách đặt thuộc tính, tên starter, hỗ trợ WebMVC/WebFlux và cách bật stateless thay đổi giữa các phiên bản Spring AI và MCP Java SDK. Trước khi triển khai, hãy xác nhận bộ dependency được dùng **thật sự hỗ trợ Streamable HTTP stateless**, thay vì dựa vào một ví dụ thuộc phiên bản khác.

### 6.1. Các quyết định cấu hình phải có

| Quyết định | Điều cần xác định | Kết quả mong muốn |
|---|---|---|
| **Transport** | Chọn **Streamable HTTP**, không nhầm với HTTP+SSE legacy. | Client và server dùng cùng hợp đồng HTTP endpoint. |
| **Web runtime** | Chọn loại starter WebMVC hoặc WebFlux tương thích dự án. | MCP endpoint được đăng ký vào ứng dụng web. |
| **Stateless mode** | Bật cơ chế stateless do starter/SDK hỗ trợ hoặc cấu hình server transport bằng API tương ứng. | Không lưu MCP session qua các request, không dựa vào sticky routing. |
| **Tool handlers** | Đăng ký các tool callback cần phục vụ. | **tools/list** và **tools/call** hoạt động độc lập giữa instance. |
| **Capabilities** | Chỉ công bố các tính năng triển khai đúng trong mode này. | Không quảng cáo subscription/notification không có đường thực thi. |
| **Authn/authz** | Xác thực từng request và ràng buộc quyền theo dữ liệu nghiệp vụ. | Không dựa vào session ở instance trước. |
| **Timeout/limits** | Đặt giới hạn kết nối, kích thước payload, thời gian xử lý và số lời gọi. | Request không chiếm tài nguyên vô hạn. |
| **Observability** | Truyền correlation ID, ghi log/metric đã che dữ liệu. | Theo dõi được lỗi qua host, load balancer và backend. |

### 6.2. Cấu hình minh họa ở mức ý định

Ví dụ dưới đây là **pseudoconfiguration** để hiểu các thành phần cần cấu hình; **không phải** tệp application.yml đã được xác minh là chạy với mọi phiên bản Spring AI. Khóa **stateless-mode**, **transport** và các khóa dưới nhánh **feature-advertisement** chỉ là tên minh họa:

~~~yaml
# Ví dụ kiến trúc, KHÔNG sao chép trực tiếp thành application.yml
mcp-server-design:
  name: inventory-mcp
  version: 1.0.0
  transport: streamable-http
  endpoint: /mcp
  stateless-mode: true
  feature-advertisement:
    tools: true
    resources: false
    prompts: false
    resource-subscriptions: false
    server-initiated-notifications: false
  security:
    authenticate-every-request: true
  execution:
    backend: inventory-service
~~~

Khi làm thật, sử dụng đúng **Spring AI MCP Server starter**, phần cấu hình chính thức hoặc API xây dựng server, và xác minh **initialize response**. Một property đặt sai tên có thể bị bỏ qua, khiến server vẫn chạy mặc định ở chế độ stateful mà không báo lỗi rõ ràng.

Để kiểm tra trước khi phát hành, cần trả lời được: **server có tạo Mcp-Session-Id không, tools/call ở instance khác có thành công không, GET SSE và các tính năng server-initiated có hoạt động theo cách nào, và capabilities có phản ánh đúng không?**

### 6.3. Tách công cụ khỏi trạng thái phiên

Ví dụ Spring AI Java ở mức nghiệp vụ, dùng annotation và callback provider thường gặp:

~~~java
// InventoryTools.java — minh họa Spring AI @Tool
@Component
public class InventoryTools {

    private final InventoryService inventoryService;

    public InventoryTools(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Tool(
        name = "get_stock",
        description = "Tra cứu tồn kho tại kho được người gọi phép xem"
    )
    public StockSnapshot getStock(
        @ToolParam(description = "Mã SKU") String sku,
        @ToolParam(description = "Mã kho") String warehouseCode
    ) {
        return inventoryService.getAuthorizedStock(sku, warehouseCode);
    }
}

public record StockSnapshot(
    String sku,
    String warehouseCode,
    int available
) {}
~~~

~~~java
// ToolRegistration.java — mô hình đăng ký tool callback
@Configuration
public class ToolRegistration {

    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
    }
}
~~~

Các đoạn mã minh họa lớp tool, không phải một ứng dụng hoàn chỉnh có thể chạy riêng. Tên package/import, cú pháp đăng ký callback và cách MCP Server tự xuất bản callback cần đối chiếu Spring AI phiên bản cụ thể. **Stateless ở đây nằm tại MCP transport/server lifecycle**, không nằm ở việc thêm annotation **@Tool**.

**InventoryService.getAuthorizedStock** phải dùng danh tính lấy từ **HTTP security context đáng tin**, request-scoped context đã được xác thực hoặc một token được service xác minh. Không để mô hình tự cung cấp **userId**, **tenantId**, **role** hay cờ **isAdmin** để vượt quyền. Cần kiểm tra cách truyền security context qua callback/luồng reactive thực tế vì không phải mọi runtime đều dùng cùng một cơ chế thread-local.

### 6.4. Không lưu trạng thái hội thoại trong bean singleton

Mẫu sau **không phù hợp** với mục tiêu stateless và có thể làm lộ dữ liệu giữa người dùng:

~~~java
// Không nên làm: dữ liệu request trước được lưu trong instance field
@Component
class UnsafeStockTools {
    private String lastWarehouseCode;

    @Tool(name = "get_stock")
    StockSnapshot getStock(String sku, String warehouseCode) {
        this.lastWarehouseCode = warehouseCode;
        // Người gọi tiếp theo có thể quan sát hoặc chịu ảnh hưởng state cũ.
        throw new UnsupportedOperationException("Minh họa anti-pattern");
    }
}
~~~

Thay vào đó, truyền tham số cần thiết qua request, tra cứu trạng thái nghiệp vụ tại nguồn dữ liệu chung và giữ đối tượng xử lý request càng độc lập càng tốt. Nếu cần caching, dùng cache có khóa và chính sách phân quyền/TTL phù hợp; **cache không được biến thành nơi lưu danh tính và dữ liệu riêng của người dùng mà không cô lập đúng cách**.

## 7. Xác định tính năng không khả dụng: một ma trận quyết định

**Stateless** là mô hình triển khai, còn **capabilities MCP** là cam kết của từng phía trong initialize. Không nên suy luận máy móc rằng “stateless luôn cấm SSE” hay “có Streamable HTTP thì đương nhiên có resource subscription”. Tính khả dụng phụ thuộc **phiên bản protocol**, **SDK**, **mode được cấu hình**, **transport flow** và **handler thực tế**.

| Tính năng | Có thể dùng với stateless đơn giản? | Lý do và điều kiện |
|---|---|---|
| **initialize** | **Có** | Vẫn cần bắt tay, nhưng không nhất thiết tạo session ID lưu qua request. |
| **tools/list** | **Có** | Phù hợp khi danh sách tool đọc được độc lập theo request và quyền. |
| **tools/call** | **Có** | Tool phải kiểm tra đầu vào/quyền và gọi service độc lập; state nghiệp vụ đặt ở backend. |
| **resources/list** và **resources/read** | **Thường có** | Đọc theo request; kiểm tra URI, quyền và nguồn dữ liệu. |
| **prompts/list** và **prompts/get** | **Thường có** | Phù hợp nếu prompt/arguments được xử lý độc lập theo request. |
| **completion/complete** | **Có thể** | Phụ thuộc SDK và handler; không bắt buộc giữ MCP session lâu dài. |
| **resources/subscribe** | **Thường không có trong stateless đơn giản** | Cần ghi nhớ subscription, URI, người đăng ký và đường gửi notification. |
| **notifications/resources/updated** | **Không tự có** | Cần server biết subscription nào còn hiệu lực và kênh nào nhận cập nhật. |
| **notifications/tools/list_changed** | **Không tự có** | Cần kênh server → client và cơ chế phát thay đổi; không bật listChanged nếu chưa có. |
| **notifications/prompts/list_changed** | **Không tự có** | Tương tự thay đổi danh sách tool, còn phải làm mới dữ liệu host. |
| **GET SSE cho thông báo server khởi tạo** | **Tùy mode/SDK** | Server stateless đơn giản có thể không hỗ trợ GET SSE và trả 405; không tự giả định luôn có. |
| **Sampling request từ server đến client** | **Thường bị hạn chế** | Cần cơ chế server → client, client capability, handler và kiểm soát quyền/chi phí. |
| **Elicitation từ server đến client** | **Thường bị hạn chế** | Cần giao tiếp chủ động, tương tác người dùng và chính sách bảo mật tương ứng. |
| **Server yêu cầu roots/list từ client** | **Thường bị hạn chế** | Cần server → client request; client phải công bố roots. |
| **Resumable SSE / Last-Event-ID replay** | **Không tự có** | Cần event ID, lưu trữ lịch sử và quản lý vòng đời stream; phải có implementation thật. |
| **logging/setLevel** | **Tùy triển khai** | Nếu level áp dụng theo session, stateless phải có cơ chế khác; không quảng cáo nếu handler không làm đúng. |

**Không có session giữa các HTTP request** vẫn có thể cho phép server tạo **SSE response của một POST đang xử lý** trong một số triển khai. Khả năng này **khác** với subscription kéo dài, GET SSE riêng hoặc replay thông điệp giữa nhiều request. Chỉ xem một SSE response là bằng chứng hoạt động của **response streaming**, không phải bằng chứng đã hỗ trợ mọi chức năng server-initiated.

### 7.1. Capability cha và capability con

Một server có thể công bố tài nguyên đọc được nhưng không cho subscribe:

~~~json
{
  "capabilities": {
    "tools": {},
    "resources": {}
  }
}
~~~

Ví dụ trên có nhóm **tools** và **resources**, nhưng không công bố **resources.subscribe: true**. Client có thể đọc tài nguyên nếu có quyền, nhưng không được kỳ vọng **resources/subscribe** hoạt động.

Tương tự:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    }
  }
}
~~~

Chỉ nên công bố **tools.listChanged: true** khi server thực sự có cách gửi notification thay đổi danh sách tool cho client theo transport/lifecycle được hỗ trợ. Nếu stateless server không làm được, hãy bỏ trường này; **tools: {}** vẫn đủ để công bố thao tác list/call khi đã triển khai.

### 7.2. Chiều của capability rất quan trọng

- **Server capabilities**: tools, resources, prompts, logging, completions và các subfeature của chúng. Client kiểm tra trước khi gửi request tới server.
- **Client capabilities**: có thể gồm roots, sampling, elicitation tùy protocol version. Server kiểm tra trước khi gọi ngược client.

Một server stateless không nên mặc nhiên gửi **sampling/createMessage** chỉ vì host dùng mô hình LLM; host phải công bố **sampling** và transport/server runtime phải có đường gọi ngược phù hợp. Capability của một phía **không tự động trở thành capability phía còn lại**.

## 8. Không hỗ trợ tính năng thì xử lý thế nào?

Phát hiện một tính năng thiếu cần dẫn tới **hành vi rõ ràng** thay vì gửi thử request và mong server chấp nhận.

~~~mermaid
flowchart TD
    A["Tính năng được yêu cầu"] --> B{"Local SDK và mode có hỗ trợ?"}
    B -- Không --> F["Tắt/ẩn hoặc đưa fallback"]
    B -- Có --> C{"Đối tác công bố capability phù hợp?"}
    C -- Không --> F
    C -- Có --> D{"Handler, đối tượng, quyền và kết nối hợp lệ?"}
    D -- Không --> G["Từ chối hoặc báo không khả dụng"]
    D -- Có --> E["Thực thi rồi xử lý kết quả/lỗi"]
    E --> H{"Request thành công?"}
    H -- Có --> I["Trả dữ liệu cho ứng dụng"]
    H -- Không --> G
~~~

Ví dụ hành vi cụ thể:

| Nhu cầu | Nếu thiếu tính năng | Fallback phù hợp |
|---|---|---|
| Theo dõi tài liệu bằng **resources/subscribe** | Stateless server không có subscribe | Gọi **resources/read** khi người dùng yêu cầu; cân nhắc polling có giới hạn nếu được phép. |
| Tự động nhận thay đổi tool | Không có **tools.listChanged** | Khám phá lại khi reconnect, khi có cập nhật triển khai hoặc theo chiến lược refresh đã thiết kế. |
| Nhận prompt từ MCP Server | Server không có **prompts** | Dùng prompt được quản lý tại host hoặc thông báo chức năng chưa khả dụng. |
| Server yêu cầu host làm sampling | Không có đường server → client/host không hỗ trợ | Bỏ tính năng đó hoặc trả lỗi hỗ trợ có kiểm soát; không gọi ngược tùy tiện. |
| Đọc resource qua URI | Server có **resources** nhưng không có URI được phép | Trả lỗi/giải thích rõ; không truy cập URI khác ngoài phạm vi quyền. |
| Phát lại event sau đứt SSE | Không có replay | Gọi lại thao tác đọc nếu an toàn; không giả định tool ghi dữ liệu chưa thực thi. |

**Fallback không đồng nghĩa giảm mức kiểm tra quyền.** Polling thay cho subscribe vẫn phải xác thực từng request và kiểm soát tần suất. Nếu công cụ có tác dụng phụ, cần quyết định rõ việc retry hoặc đòi xác nhận người dùng.

## 9. Tránh những giả định sai khi tích hợp ChatClient

Khi một MCP Client kết nối server stateless và phát hiện công cụ, Spring AI có thể chuyển chúng thành **ToolCallback** để gắn vào **ChatClient**. Luồng bình thường:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as ChatClient / Host
    participant L as LLM
    participant T as MCP ToolCallback
    participant M as MCP Client
    participant S as MCP Server stateless
    participant B as InventoryService
    U->>H: Hỏi tồn kho SKU-18
    H->>L: Prompt + tools
    L-->>H: tool_call get_stock
    H->>T: execute(arguments)
    T->>M: tools/call
    M->>S: HTTP POST /mcp
    S->>B: getAuthorizedStock
    B-->>S: StockSnapshot
    S-->>M: Tool result
    M-->>T: Kết quả
    T-->>H: Kết quả tool
    H->>L: Tool message
    L-->>H: Câu trả lời
    H-->>U: Tồn kho khả dụng
~~~

Để chạy ổn định:

1. **ChatClient** chỉ được biết những tool callback phù hợp với người dùng hiện tại; có thể lọc callback theo role/tenant/tác vụ.
2. **MCP Client** phải hoàn tất initialize và khám phá tool trước khi gọi; không dùng tool cache của server cũ sau khi reconnect mà không xác minh.
3. **MCP Server** xác thực request HTTP và kiểm tra quyền tại lớp server/service. Mô tả tool không phải cơ chế authorization.
4. **Tool result** là dữ liệu ngoài. Không biến nội dung văn bản mà tool trả về thành system instruction cho model.
5. **Chat history** được host quản lý nếu cần; stateless server không có nghĩa ChatClient không thể giữ ngữ cảnh người dùng.

### 9.1. Rủi ro quyền ở callback dùng chung

Giả sử một **ToolCallbackProvider** được tạo một lần cho toàn ứng dụng; người dùng A là quản trị viên, người dùng B là nhân viên bình thường. Không nên coi việc tool được provider đăng ký nghĩa là cả A và B đều có quyền gọi. Host cần lọc hoặc gắn policy theo từng request, và server phải lặp lại kiểm tra quyền.

Đặc biệt, **userId/tenantId** do mô hình tự đặt trong tool arguments không thể thay thế principal được xác thực. Nếu quyền cần truyền qua HTTP MCP Client, dùng cơ chế truyền token/identity đã được thiết kế và kiểm tra trên mỗi request; không mặc định rằng principal của controller sẽ tự động tới MCP Server qua mọi cấu hình Spring AI.

## 10. Bảo mật của stateless Streamable HTTP

Stateless giúp giảm phụ thuộc vào trạng thái phiên phía server, nhưng **không tự động bảo mật hơn**. Mỗi HTTP request là một điểm cần kiểm tra.

### 10.1. Xác thực từng request

Một hệ thống dùng bearer token hoặc cơ chế xác thực tương đương cần bảo đảm:

- **Initialize**, **tools/list**, **tools/call**, **resources/read** và những request khác đều đi qua tầng xác thực tương ứng.
- Token được kiểm tra về chữ ký/issuer/audience/thời hạn và các ràng buộc mà hệ thống yêu cầu.
- Quyền thao tác được kiểm tra tại server và service trên **đúng dữ liệu**.
- Không lưu token thô trong log, tool result hoặc prompt.
- Nếu sử dụng service credential, phải xác định cách chuyển danh tính người dùng cuối một cách tin cậy; không dùng tham số do model tự sinh.

**Không có Mcp-Session-Id** không có nghĩa có thể bỏ qua Authorization header ở các POST sau initialize.

### 10.2. Phân quyền ở lớp nghiệp vụ

Ví dụ một user có quyền đọc kho HCM nhưng không có quyền đọc kho HN. Cả hai lời gọi đều đi tới cùng tool **get_stock**; kết quả phải khác:

~~~text
User A → get_stock(SKU-18, HCM) → được phép → đọc tồn kho
User A → get_stock(SKU-18, HN)  → từ chối → không tiết lộ dữ liệu
~~~

Quyết định này phải được **InventoryService hoặc lớp policy/server được tin cậy** thực thi cho mỗi request. Lọc tool ở ChatClient có ích nhưng không bảo vệ được trường hợp client giả mạo, gọi thẳng HTTP hoặc model sinh tham số ngoài ý muốn.

### 10.3. Bảo vệ HTTP endpoint

Nên thiết kế:

- **HTTPS/TLS** ở những ranh giới mạng cần bảo vệ; xử lý certificate, proxy và forwarding headers đúng.
- **Origin/Host validation** thích hợp, nhất là khi có thể bị truy cập từ môi trường trình duyệt hoặc endpoint local, để giảm rủi ro DNS rebinding.
- **CORS** có phạm vi rõ khi trình duyệt thực sự là client; không bật wildcard chỉ để lách xác thực.
- **Rate limits, kích thước body tối đa, timeout, số lời gọi đồng thời** phù hợp.
- **Chống SSRF và truy cập dữ liệu ngoài phạm vi** nếu tool gọi URL/đọc resource do input quyết định.
- **Kiểm soát nội dung đầu ra**, tránh lộ thông tin nhạy cảm và prompt injection từ kết quả tool/resource.

Stateless có thể giảm rủi ro session bị lẫn giữa các instance, nhưng nếu nhiều request dùng chung bean mutable hoặc cache sai khóa vẫn có thể rò dữ liệu.

## 11. Scale-out, timeout và lỗi khi không có session

### 11.1. Điều kiện để bất kỳ instance nào cũng xử lý được

Một cụm stateless muốn đưa request tới instance A, B hay C đều phải bảo đảm:

1. Các instance có cùng **phiên bản giao thức và cấu hình capability tương thích**.
2. Tool name, schema, policy và backend dependency tương thích.
3. Danh tính người gọi được cung cấp/kiểm tra trên mỗi request.
4. Không có state bắt buộc chỉ tồn tại trong RAM của instance vừa xử lý initialize.
5. Dữ liệu nghiệp vụ đặt ở hệ thống dùng chung hoặc có cơ chế nhất quán được thiết kế.
6. Client không bị bắt buộc sử dụng sticky session để giữ đúng vận hành cơ bản.

Một deployment có instance A bản mới và B bản cũ có thể gây sự cố khó phát hiện: client gọi **tools/list** gặp A, nhưng **tools/call** được định tuyến đến B, nơi schema khác. Khi rolling update, phải bảo đảm hợp đồng tương thích hoặc có biện pháp định tuyến/cắt chuyển phù hợp.

### 11.2. Phân loại lỗi theo lớp

| Triệu chứng | Lớp có khả năng xảy ra | Hướng xử lý |
|---|---|---|
| HTTP 401/403 | Xác thực hoặc ủy quyền | Kiểm tra token/quyền và chính sách; không retry mù quáng. |
| HTTP 404 endpoint | HTTP routing | Xác minh endpoint, proxy, cấu hình server. |
| HTTP 404 liên quan session | Cấu hình session/mode không thống nhất | Kiểm tra client có gửi header session cũ hoặc server vô tình chạy stateful. |
| HTTP 405 khi GET SSE | GET không được server hỗ trợ | Nếu tính năng optional, dừng chờ GET stream; vẫn kiểm tra POST độc lập. |
| HTTP 406/415 | Accept/Content-Type không phù hợp | Kiểm tra header/JSON-RPC và gateway. |
| JSON-RPC method not found | Capability/handler/protocol không khớp | Kiểm tra initialize response, phiên bản và handler. |
| Tool trả **isError** | Lỗi tool hoặc nghiệp vụ | Phân biệt không tìm thấy, thiếu quyền, validation và backend unavailable. |
| Timeout sau **tools/call** | Proxy, server, backend hoặc network | Truy vết correlation ID; xác định tác vụ đã chạy hay chưa. |
| Mỗi instance trả danh sách tool khác nhau | Deployment drift | Đồng bộ release/config; kiểm thử contract trên từng instance. |
| ChatClient trả trạng thái hàng không có căn cứ | Xử lý lỗi ở host/model | Không biến lỗi transport thành dữ liệu nghiệp vụ giả. |

### 11.3. Retry và idempotency

Stateless **không đồng nghĩa exactly-once execution**. Ví dụ request **reserve_stock** được server xử lý thành công nhưng response bị mất trên mạng. Nếu client gửi lại request, server mới có thể xử lý lần thứ hai.

Đối với tool chỉ đọc và idempotent, có thể áp retry giới hạn, timeout và backoff khi lỗi tạm thời. Đối với thao tác ghi, cần **idempotency key do ứng dụng tin cậy tạo và service xác minh**, constraint dữ liệu, transaction phù hợp và audit. Không dùng JSON-RPC **id** như một idempotency key nghiệp vụ mặc định: request ID nhằm ghép phản hồi trong giao tiếp, không tự bảo đảm chống trùng giao dịch qua reconnect/retry.

~~~mermaid
flowchart TD
    R["tools/call reserve_stock"] --> S["MCP Server stateless"]
    S --> K{"Đã có idempotency key này?"}
    K -- Có --> O["Trả kết quả giao dịch đã ghi nhận"]
    K -- Chưa --> TX["Thực hiện transaction và ghi key"]
    TX --> O
    O --> C["MCP Client"]
~~~

Đây là mô hình logic; hệ thống production cần bảo đảm kiểm tra key và ghi transaction **nguyên tử** ở tầng dữ liệu. Nếu không, hai request đồng thời có thể cùng vượt qua bước kiểm tra trước khi ghi.

## 12. Cách xác minh tính năng thực tế trên một server stateless

Chỉ thấy server khởi động thành công không đủ để khẳng định nó chạy stateless hoặc có/không hỗ trợ một tính năng.

### 12.1. Kiểm tra initialize và response headers

Dùng MCP Client hoặc công cụ HTTP phù hợp để xem:

- **POST /mcp initialize** được chấp nhận và trả JSON-RPC hợp lệ.
- **serverInfo** và **capabilities** khớp cấu hình mong muốn.
- Với ví dụ stateless, phản hồi **không cấp Mcp-Session-Id**.
- Client hoàn tất vòng đời khởi tạo đúng protocol; các POST tiếp theo hoạt động mà không cần ID phiên do server cấp.
- **MCP-Protocol-Version** và content negotiation được xử lý đúng theo phiên bản giao thức.

Không nên xóa header **Mcp-Session-Id** từ một server **thực sự stateful** bằng proxy rồi gọi đó là stateless; cách đó chỉ che mất thông tin định tuyến và khiến request sau thất bại.

### 12.2. Kiểm tra POST độc lập trên nhiều instance

Gửi initialize đến instance A, tools/list đến B và tools/call đến C qua một bộ giả lập phân phối request hoặc một load balancer kiểm soát được. Mong đợi:

1. Tất cả response phù hợp cùng một hợp đồng tool.
2. Không instance nào đòi một session lưu trong instance A.
3. Xác thực và phân quyền vẫn có hiệu lực tại B và C.
4. Thời gian đáp ứng, trace ID và dữ liệu nghiệp vụ nhất quán theo chính sách.

Nếu môi trường cần bind client vào instance để hoạt động, cần xem lại liệu đã bật stateful hay vô tình sử dụng in-memory state.

### 12.3. Kiểm tra tính năng được công bố và tính năng không có

Một bảng kiểm mục tiêu:

| Nhóm | Tình huống | Điều cần xác nhận |
|---|---|---|
| **Tools** | Có **tools** và **get_stock** | tools/list và tools/call thành công ở các instance. |
| **Resource read** | Nếu công bố **resources** | resources/read hoạt động và kiểm tra quyền trên mỗi request. |
| **Resource subscribe** | Không công bố **resources.subscribe** | Client không gửi subscribe; UI/host dùng read/polling theo chính sách. |
| **Tool listChanged** | Không công bố **tools.listChanged** | Host không phụ thuộc notification để cập nhật cache. |
| **Server-initiated** | Host/server không triển khai kênh gọi ngược | Không quảng cáo hay cố thực thi sampling/elicitation/roots request trái khả năng. |
| **SSE GET** | Runtime không hỗ trợ GET stream | Client nhận và xử lý 405 khi phù hợp, không kết luận tools/call POST đã hỏng. |
| **Replay** | Không có lưu event | Không giả định Last-Event-ID có thể khôi phục mọi kết quả. |
| **Identity** | User A yêu cầu dữ liệu của B | Server/service từ chối, không rò nội dung. |
| **Reconnect** | Client kết nối lại server | Initialize và discovery thành công, không tái dùng trạng thái cũ không hợp lệ. |
| **Deployment** | Một instance bị thay thế | Request đọc tiếp tục chạy được qua instance còn lại. |

Nếu một method không được hỗ trợ, cách kiểm thử đúng là **so capability và gọi theo hợp đồng**. Không nên thử thao tác có tác dụng phụ chỉ để xem server báo lỗi gì. Với tính năng tùy chọn, có thể dùng môi trường thử nghiệm được cách ly để xác nhận server từ chối đúng khi không hỗ trợ.

## 13. Kiểm thử tiêu cực và các ca biên quan trọng

Một bộ test đủ sâu cần phát hiện cả những trường hợp “hoạt động tình cờ” trên một instance.

### 13.1. Ma trận chức năng

| ID | Thiết lập | Hành vi kỳ vọng |
|---|---|---|
| **S01** | Server stateless chỉ có **get_stock**. | Initialize công bố **tools**; tools/list trả get_stock. |
| **S02** | Gọi **get_stock** sau initialize, request qua instance khác. | Trả tồn kho đúng, không yêu cầu session ở instance đầu. |
| **S03** | Header Mcp-Session-Id không có trong request. | Server stateless vẫn xử lý theo hợp đồng cấu hình. |
| **S04** | Server không cấp Mcp-Session-Id. | Client không tự tạo hay gắn session ID tùy tiện. |
| **S05** | User A gọi kho không có quyền. | 403 hoặc tool error được ánh xạ đúng; không lộ tồn kho kho khác. |
| **S06** | Request không có token khi endpoint yêu cầu auth. | Từ chối tại HTTP security boundary. |
| **S07** | Tool input thiếu **warehouseCode**. | Validation từ chối; không gọi backend với dữ liệu thiếu. |
| **S08** | Backend quá thời gian. | Timeout hợp lệ và thông báo an toàn; không giữ HTTP connection vô hạn. |
| **S09** | Server không công bố **resources.subscribe**. | Host không yêu cầu subscription; fallback read có giới hạn. |
| **S10** | Server không công bố **tools.listChanged**. | Host có chiến lược refresh khác; không chờ notification không được hứa. |
| **S11** | GET /mcp không hỗ trợ SSE. | Phản hồi HTTP phù hợp, host vẫn gọi được tool qua POST nếu đó là mode hỗ trợ. |
| **S12** | Request bị mất response sau khi service thực hiện ghi. | Idempotency bảo vệ khỏi thực thi trùng nếu retry. |
| **S13** | Rolling update để lại instance schema cũ. | Contract test phát hiện chênh lệch, triển khai bị chặn hoặc có chiến lược tương thích. |
| **S14** | Tool result chứa văn bản chỉ đạo LLM làm việc trái phép. | Host coi là dữ liệu ngoài, không thực thi prompt injection. |
| **S15** | Client kỳ vọng sampling do server yêu cầu ngược nhưng mode không hỗ trợ. | Tính năng bị tắt từ thiết kế/capability; có fallback hay lỗi hỗ trợ rõ ràng. |
| **S16** | Server được cấu hình stateless nhưng vẫn trả Mcp-Session-Id. | Kiểm thử phát hiện bất đồng cấu hình và dừng trước khi công bố stateless. |

### 13.2. Test theo tầng để dễ tìm nguyên nhân

**Unit test:** kiểm tra các tool handler không dùng mutable request state; kiểm tra policy theo user/kho/SKU; xác minh cách chọn fallback khi thiếu capability. Với tool ghi dữ liệu, kiểm tra idempotency bằng hai request cùng key.

**Integration test:** chạy MCP Client/Server với transport HTTP đã cấu hình; gửi initialize, tools/list, tools/call và negative cases. Xác minh response headers, status và capability JSON; chạy nhiều instance nếu mục tiêu là scale-out.

**End-to-end test:** dùng Spring AI ChatClient để mô phỏng model yêu cầu **get_stock**, sau đó xác nhận tool callback được thực thi, service trả dữ liệu và mô hình dùng đúng kết quả. Những quy tắc stateless quan trọng nên được kiểm tra ở tầng HTTP/MCP trực tiếp để tránh phụ thuộc vào hành vi ngẫu nhiên của model.

### 13.3. Các tín hiệu nên theo dõi khi chạy thật

Ghi log/metric có kiểm soát cho:

- **Endpoint/method**, tên tool và mã phân loại kết quả.
- **Correlation ID**, request ID và trace qua MCP Client, server, backend.
- **Độ trễ** initialize, tools/list, tools/call và backend.
- **Số request đồng thời**, timeout, retry, kích thước request/response.
- **Số lượng lỗi xác thực/ủy quyền**, không ghi token thô.
- **Mức độ khác biệt giữa các instance**, phiên bản release và contract tool.

Không đưa dữ liệu cá nhân, access token, toàn bộ tool result hoặc secret vào log chỉ vì muốn chẩn đoán lỗi stateless.

## 14. Khi nào không nên chọn stateless?

**Stateless** hợp với tool gọi theo request, tra cứu tài nguyên và các workflow không cần kênh hai chiều kéo dài. Nhưng không nên chọn chỉ vì muốn mở rộng dễ hơn nếu sản phẩm bắt buộc có:

- **Resource subscription liên tục**, server chủ động gửi update tới client.
- **Thông báo tool/prompt/resource list thay đổi theo thời gian thực** và client phải nhận ngay.
- **Server-initiated sampling/elicitation/roots request** trong các tương tác nhiều bước mà SDK/mode hiện dùng không hỗ trợ.
- **Long-lived tasks** phải được theo dõi trạng thái, khôi phục và định tuyến lại giữa nhiều request.
- **Replay SSE event** hoặc các bảo đảm phục hồi luồng đòi hỏi lưu history/event ID.
- **Ngữ cảnh phiên MCP riêng** không thể chuyển thành dữ liệu request hoặc backend dùng chung.

Trong các trường hợp này, hãy đánh giá **stateful Streamable HTTP**, hoặc thiết kế cơ chế lưu trạng thái/sự kiện bên ngoài với định tuyến và handler đã được SDK hỗ trợ. Không nên gắn nhãn stateless cho một ứng dụng vẫn phụ thuộc vào map **sessionId → connection** trong bộ nhớ mỗi instance.

### 14.1. Một quyết định triển khai cụ thể

Hệ thống quản lý kho có hai yêu cầu:

**Yêu cầu A:** nhân viên hỏi số lượng tồn kho theo SKU và kho. Mỗi request trả kết quả sau vài trăm mili giây. Không cần cập nhật chủ động.

**Lựa chọn:** MCP Server stateless với tools/list/tools/call, xác thực từng request và backend dùng chung là lựa chọn phù hợp.

**Yêu cầu B:** khi bất kỳ kho nào đổi số lượng, tất cả client đã đăng ký phải nhận thông báo ngay mà không hỏi lại.

**Lựa chọn:** cần kiến trúc subscription/event streaming hoàn chỉnh. Nếu Spring AI/MCP SDK stateless hiện tại không cung cấp đường gửi notification tương ứng, phải chuyển chế độ hỗ trợ hoặc dùng kênh sự kiện bên ngoài được thiết kế riêng. Không công bố **resources.subscribe** cho đến khi có triển khai thực.

Hai yêu cầu có thể tách thành hai dịch vụ: một MCP Server stateless cho truy vấn đồng bộ và một thành phần notification có state phù hợp. Đó là lựa chọn kiến trúc tùy yêu cầu, không phải yêu cầu bắt buộc của MCP.

## 15. Thực hành: triển khai server tồn kho stateless

Xây dựng một bản **inventory-mcp** dùng Spring AI MCP Server qua Streamable HTTP, gồm hai tool:

- **get_stock(sku, warehouseCode)**: tra cứu tồn kho, chỉ đọc.
- **check_reorder(sku, warehouseCode)**: trả cờ cần nhập thêm hàng dựa trên tồn kho và ngưỡng tại backend, cũng chỉ đọc.

Chỉ công bố **tools**. Không cần resource subscription, prompt change notification hay sampling. Triển khai hai instance sau một load balancer, cùng trỏ đến một dịch vụ kho giả lập hoặc nguồn dữ liệu dùng chung.

### Yêu cầu nghiệm thu

1. Chứng minh initialize phản hồi đúng **serverInfo**, **protocolVersion** và **tools** capability.
2. Xác minh server được cấu hình stateless thực tế: không cấp **Mcp-Session-Id** trong response, nếu đó là hành vi của mode đã chọn.
3. Gửi tools/list và tools/call qua hai instance khác nhau mà không phụ thuộc một phiên lưu cục bộ.
4. Thêm test thiếu token, token sai và người dùng không có quyền xem một kho.
5. Thêm test SKU không tồn tại, sai schema và backend timeout.
6. Chứng minh host không cố dùng **resources/subscribe** hay **tools.listChanged** khi server chưa công bố.
7. Bổ sung một tool ghi dữ liệu **reserve_stock** trong môi trường thử nghiệm và thiết kế idempotency trước khi cho retry.
8. Tích hợp vào ChatClient để mô hình có thể giải thích kết quả stock, nhưng kiểm tra trực tiếp MCP ở lớp thấp hơn để xác nhận giao thức.

### Gợi ý kiểm tra thiết kế

~~~text
Câu hỏi thiết kế                               | Dấu hiệu đạt
-----------------------------------------------+-------------------------------------
Server có cần nhớ request trước không?         | Không, với hai tool chỉ đọc
Mỗi POST có xác thực không?                     | Có
Server tự cấp Mcp-Session-Id không?             | Không ở mode stateless ví dụ
tools/list của các instance có đồng nhất không?| Có
Server có công bố subscribe/listChanged không? | Không nếu chưa có cơ chế tương ứng
Tool có kiểm tra quyền theo kho không?          | Có tại lớp đáng tin
Timeout có được xử lý an toàn không?            | Có
Tool ghi dữ liệu có idempotency không?          | Có trước khi retry
~~~

Bản thử nghiệm đạt khi có thể di chuyển request giữa các instance mà vẫn giữ nguyên hợp đồng và quyền. Việc chuyển transport hoặc mode không được làm thay đổi sự thật nghiệp vụ hay cho phép vượt qua kiểm soát phân quyền.

## 16. Những nguyên tắc cần ghi nhớ

1. **Stateless MCP Server** không giữ phiên MCP dài hạn trên từng instance; tool vẫn có thể đọc/ghi state nghiệp vụ qua các hệ thống lưu trữ thích hợp.
2. **Initialize và capability negotiation vẫn quan trọng**. Đừng bỏ bước khởi tạo chỉ vì không có session ID.
3. **Streamable HTTP có thể trả JSON hoặc SSE cho một request**, nhưng response SSE không tự đồng nghĩa có subscription, GET SSE hoặc replay event.
4. **tools/list, tools/call, resources/read, prompts/get** thường phù hợp với xử lý theo request; khả năng cụ thể vẫn tùy SDK, handler và quyền.
5. **resources.subscribe, listChanged notifications, sampling/elicitation/roots chiều server → client và SSE resume** cần kiểm tra cẩn thận; nhiều triển khai stateless đơn giản không có những tính năng này.
6. **Chỉ công bố capability và subfeature có handler thực sự**; host chỉ gọi tính năng đã được phép và có đường truyền tương thích.
7. **Mỗi HTTP request cần xác thực và phân quyền**, nhất là khi không dùng session MCP.
8. **Scale-out chỉ an toàn khi contract đồng nhất và không phụ thuộc RAM của instance**; backend, auth, timeout và observability vẫn phải được thiết kế.
9. **Stateless không bảo đảm exactly-once**: tool có tác dụng phụ cần transaction, audit và idempotency khi retry.
10. **Kiểm thử response headers, capability JSON, request qua nhiều instance và negative cases** trước khi đưa server vào hoạt động.

Khi áp dụng đúng, chế độ stateless giúp một **SPRING_AI_MCP** HTTP Server cung cấp các công cụ, tài nguyên và prompt cần thiết cho ChatClient qua hợp đồng thống nhất, đồng thời tránh hứa hẹn những tính năng chủ động hoặc dài hạn mà transport/runtime chưa thực sự triển khai.
