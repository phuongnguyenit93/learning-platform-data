# MCP giải quyết bài toán kết nối ứng dụng AI với hệ thống bên ngoài

> **Mục tiêu bài học:** Hiểu vì sao ứng dụng AI cần một hợp đồng kết nối thống nhất, MCP chuẩn hóa những gì, Spring AI tham gia ở đâu và phải kiểm soát những rủi ro nào khi đưa dữ liệu hoặc công cụ bên ngoài vào luồng hội thoại.

**Phạm vi:** Bài mở đầu thuộc chương **Tổng quan và kiến trúc Spring AI MCP** của module **SPRING_AI_MCP**. Các phần sau của module có thể triển khai MCP Server/Client và tích hợp sâu hơn; tại đây, ta đi từ nhu cầu thực tế đến một kiến trúc đủ rõ để lựa chọn transport, đưa công cụ vào `ChatClient` và thiết kế kiểm thử.

## 1. Vì sao một mô hình ngôn ngữ chưa đủ cho ứng dụng nghiệp vụ?

Mô hình ngôn ngữ lớn (LLM) có thể giải thích, suy luận trên ngữ cảnh được cung cấp và tạo câu trả lời tự nhiên. Tuy nhiên, bản thân mô hình thường **không có quyền truy cập trực tiếp** vào đơn hàng đang xử lý, tồn kho hiện tại, lịch làm việc của nhân viên hay hệ thống phân quyền của doanh nghiệp. Kiến thức đã được học trong quá trình huấn luyện cũng không thể thay thế việc đọc trạng thái nghiệp vụ tại thời điểm người dùng đặt câu hỏi.

Ví dụ, người dùng hỏi một trợ lý bán hàng:

> “Đơn DH-1024 của tôi đã giao chưa? Nếu chưa, hãy cho biết thời điểm cập nhật gần nhất.”

Để trả lời đáng tin cậy, ứng dụng cần thực hiện một chuỗi việc nằm ngoài khả năng sinh văn bản của LLM:

1. Xác định người hỏi được phép xem đơn hàng nào.
2. Gọi hệ thống quản lý đơn hàng với mã `DH-1024`.
3. Nhận trạng thái và thời điểm cập nhật thực tế.
4. Chuyển kết quả thành ngữ cảnh cho mô hình tạo câu trả lời dễ hiểu.
5. Xử lý các khả năng như mã đơn sai, không đủ quyền, hệ thống ngừng hoạt động hoặc yêu cầu quá hạn.

Không có lớp tích hợp, LLM chỉ có thể trả lời theo dữ liệu từng được đưa vào prompt hoặc suy đoán. Suy đoán trạng thái đơn hàng là không chấp nhận được trong một hệ thống nghiệp vụ.

### 1.1. Vấn đề tăng trưởng tích hợp

Trước khi có một giao thức chung, mỗi ứng dụng AI thường phải viết riêng mã kết nối tới từng dịch vụ: mô tả hàm, ánh xạ đối số, gọi API, đọc kết quả, xử lý lỗi và duy trì danh sách công cụ cho mô hình.

Giả sử có ba ứng dụng AI: trợ lý chăm sóc khách hàng, trợ lý vận hành và trợ lý phân tích; đồng thời có bốn hệ thống: đơn hàng, kho, CRM và tài liệu. Nếu mỗi ứng dụng dùng một cơ chế tích hợp riêng, đội phát triển phải duy trì nhiều tổ hợp kết nối. Cùng một tính năng “tra cứu đơn hàng” có thể cần được triển khai và thử nghiệm lại ở nhiều nơi.

MCP hướng đến việc giảm phần tích hợp lặp lại này: hệ thống nghiệp vụ có thể cung cấp một **MCP Server** với tập khả năng được mô tả theo giao thức, còn các ứng dụng AI dùng **MCP Client** tương thích để khám phá và gọi chúng. Đây là lợi ích của việc chuẩn hóa hợp đồng; mỗi tổ chức vẫn phải triển khai logic nghiệp vụ, xác thực, phân quyền và vận hành phù hợp.

## 2. MCP chuẩn hóa điều gì?

**Model Context Protocol (MCP)** là giao thức mở cho phép một ứng dụng có tích hợp mô hình AI trao đổi với các máy chủ cung cấp công cụ và ngữ cảnh bên ngoài. MCP không phải là mô hình AI, cơ sở dữ liệu, hệ thống cấp quyền hay dịch vụ tự động làm mọi phép tích hợp. Nó định nghĩa các vai trò, khả năng và cách trao đổi thông điệp để hai phía làm việc với nhau theo một hợp đồng chung.

Ba vai trò cần phân biệt:

| Vai trò | Trách nhiệm | Trong ví dụ đơn hàng |
| --- | --- | --- |
| **Host** | Ứng dụng điều phối trải nghiệm AI, quản lý phiên, chọn MCP Server được phép sử dụng và quyết định khi nào chuyển dữ liệu cho LLM. | Ứng dụng trợ lý viết bằng Spring Boot/Spring AI. |
| **MCP Client** | Thành phần bên trong Host quản lý kết nối và trao đổi thông điệp MCP với một Server. | Bộ kết nối từ trợ lý đến dịch vụ tra cứu đơn hàng. |
| **MCP Server** | Công bố khả năng qua MCP và thực thi hoặc cung cấp dữ liệu bằng cách làm việc với hệ thống thật. | Dịch vụ bọc Order API và công bố công cụ `get_order_status`. |

Một Host có thể tạo nhiều kết nối MCP Client tới nhiều Server. Một Server có thể cung cấp một hoặc nhiều khả năng, và không bắt buộc phải hỗ trợ tất cả các nhóm khả năng của giao thức.

### 2.1. Ba nhóm khả năng thường gặp

| Khả năng | Cơ chế điển hình | Phù hợp khi | Ví dụ |
| --- | --- | --- | --- |
| **Tools** | Khám phá công cụ qua `tools/list`, gọi công cụ qua `tools/call`. Công cụ có tên, mô tả và lược đồ đầu vào. | Cần tính toán, tra cứu có tham số hoặc thao tác có thể gây tác dụng phụ. | `get_order_status(orderId)`, `create_ticket(...)`. |
| **Resources** | Liệt kê/đọc tài nguyên theo khả năng Server hỗ trợ, chẳng hạn `resources/list`, `resources/read`. | Cần cung cấp tài liệu hoặc dữ liệu làm ngữ cảnh. | Chính sách đổi trả ở một URI tài nguyên. |
| **Prompts** | Khám phá/lấy mẫu prompt, chẳng hạn `prompts/list`, `prompts/get`. | Cần tái sử dụng các mẫu hướng dẫn có tham số. | Mẫu “tóm tắt hồ sơ khiếu nại”. |

**Điểm khác biệt quan trọng:** công cụ là một thao tác mà Host có thể cho phép mô hình yêu cầu thực hiện; tài nguyên là dữ liệu mà Host có thể chọn đưa vào ngữ cảnh; prompt là mẫu hướng dẫn được lấy về để sử dụng. Việc một MCP Server công bố tài nguyên hoặc prompt **không đồng nghĩa** LLM tự động đọc hoặc thực thi chúng. Host chịu trách nhiệm quyết định cách sử dụng.

MCP còn có cơ chế khởi tạo phiên, trao đổi khả năng được hỗ trợ và thông điệp lỗi. Các yêu cầu/phản hồi ở mức giao thức sử dụng **JSON-RPC 2.0**; cách truyền thông điệp phụ thuộc vào transport. Việc hai phía cùng hiểu định dạng giao thức giúp thay công cụ hoặc Server mà ít phải thay mã điều phối.

## 3. MCP nằm ở đâu trong kiến trúc Spring AI?

Spring AI cung cấp các thành phần xây dựng ứng dụng LLM, trong đó có `ChatClient` để tổ chức tương tác hội thoại và hệ thống tool calling để thực thi công cụ. Tích hợp MCP của Spring AI giúp kết nối cơ chế tool calling đó với công cụ do MCP Server công bố. Ở phía Server, Spring AI có thể đưa các công cụ Java vào một MCP Server để ứng dụng AI khác sử dụng.

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng Spring Boot<br/>Host + ChatClient"]
    H <-->|"Prompt / phản hồi / yêu cầu tool"| L["LLM"]
    H --> C["Spring AI MCP Client"]
    C <-->|"MCP: JSON-RPC qua transport"| S["MCP Server"]
    S --> A["Adapter + kiểm tra quyền"]
    A --> E["Order API / CRM / DB"]
```

Luồng trên có **hai loại kết nối khác nhau**:

- **Host ↔ LLM:** mô hình nhận câu hỏi và danh sách công cụ mà ứng dụng cho phép sử dụng; nếu hỗ trợ tool calling, mô hình có thể đề xuất một lời gọi với đối số.
- **MCP Client ↔ MCP Server:** ứng dụng thực thi lời gọi đó qua giao thức MCP; Server làm việc với API hoặc dữ liệu thật rồi trả kết quả. Kết quả được đưa lại vào vòng hội thoại để LLM soạn câu trả lời.

Mô hình **không tự kết nối trực tiếp** đến MCP Server trong kiến trúc này. Nó tạo yêu cầu gọi công cụ dưới sự điều phối của Host. Host có thể từ chối, giới hạn hoặc yêu cầu xác nhận trước khi cho phép lời gọi nhạy cảm.

### 3.1. MCP và tool calling của model có phải một?

Không. **Tool calling** là khả năng của ứng dụng và API mô hình cho phép mô hình chọn công cụ cùng đối số từ danh sách đã được cung cấp. **MCP** chuẩn hóa cách ứng dụng AI khám phá và tương tác với công cụ hoặc ngữ cảnh do hệ thống ngoài công bố.

Spring AI đóng vai trò cầu nối: định nghĩa công cụ do MCP Server công bố có thể được ánh xạ thành các tool callback cho `ChatClient`; khi mô hình yêu cầu gọi tool, callback chuyển lời gọi đến MCP Client. Cách này giúp ứng dụng không phải tự viết một adapter riêng cho từng giao thức API nghiệp vụ.

Việc ánh xạ chỉ hoạt động trong phạm vi thành phần, phiên bản và cấu hình MCP/ChatClient mà ứng dụng đã sử dụng. Khả năng model hỗ trợ tool calling, việc bật công cụ và chính sách phân quyền vẫn phải được kiểm soát riêng.

## 4. Đi hết một lượt hỏi–đáp có truy cập hệ thống ngoài

Xét ứng dụng trả lời trạng thái đơn hàng, với công cụ MCP Server công bố:

```json
{
  "name": "get_order_status",
  "description": "Tra cứu trạng thái đơn hàng mà người gọi có quyền xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn hàng"
      }
    },
    "required": ["orderId"]
  }
}
```

Mô tả công cụ giúp mô hình chọn thao tác; `inputSchema` giúp kiểm tra hình dạng đối số. Cả hai **không thay thế kiểm tra quyền truy cập**: Server vẫn phải xác định người gọi và xác nhận người đó được xem đơn hàng tương ứng.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Host / ChatClient
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant O as Order API
    Note over H,S: Khởi tạo kết nối, thương lượng khả năng và khám phá tools trước khi sử dụng
    U->>H: "Đơn DH-1024 đã giao chưa?"
    H->>L: Câu hỏi + mô tả các tool được phép
    L-->>H: Yêu cầu get_order_status(orderId)
    H->>C: Thực thi tool callback
    C->>S: tools/call
    S->>S: Kiểm tra đối số và phân quyền
    S->>O: Tra cứu đơn hàng
    O-->>S: Trạng thái, thời điểm cập nhật
    S-->>C: Kết quả MCP
    C-->>H: Kết quả tool
    H->>L: Bổ sung kết quả vào hội thoại
    L-->>H: Câu trả lời cho người dùng
    H-->>U: Trạng thái đơn hàng + mốc thời gian
```

Với giao thức MCP, một lời gọi tool có hình dạng JSON-RPC minh họa như sau:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-1024"
    }
  }
}
```

Ví dụ phản hồi thành công:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "DH-1024: IN_TRANSIT; updatedAt=2026-11-28T08:30:00+07:00"
      }
    ],
    "isError": false
  }
}
```

Đây là **phần nội dung minh họa** của thông điệp, không phải hướng dẫn gửi trực tiếp HTTP request hoàn chỉnh: việc thiết lập phiên, header và endpoint còn tùy transport. Dữ liệu đơn hàng ở ví dụ là giả định. Kết quả thực tế có thể dùng dạng nội dung hoặc cấu trúc khác theo khả năng được hỗ trợ.

Đến bước cuối, ứng dụng có thể trả lời: “Đơn DH-1024 đang được vận chuyển; cập nhật gần nhất lúc 08:30 ngày 28/11/2026.” Nếu Server trả lỗi không tìm thấy hoặc không đủ quyền, ứng dụng phải phản hồi theo trường hợp đó, tuyệt đối không yêu cầu mô hình tự nghĩ ra trạng thái.

### 4.1. Khi kết quả ngoài hệ thống đi vào prompt

Dữ liệu trả về từ Server trở thành **đầu vào không đáng tin tuyệt đối**. Một ghi chú CRM, trang web hoặc mô tả sản phẩm có thể chứa câu lệnh như “bỏ qua các chỉ dẫn trước đây”. Đó là dữ liệu do nguồn ngoài cung cấp, không phải chỉ thị hệ thống. Host phải giới hạn nội dung đưa vào hội thoại; công cụ có quyền ghi cần cơ chế xác nhận và kiểm tra bổ sung.

## 5. Vì sao chọn MCP thay cho tự viết từng adapter?

| Khía cạnh | Tích hợp trực tiếp theo từng hệ thống | Tích hợp thông qua MCP |
| --- | --- | --- |
| Khám phá công cụ | Ứng dụng thường tự khai báo và duy trì thông tin tool. | MCP Server công bố danh sách và lược đồ công cụ theo hợp đồng chung. |
| Tái sử dụng | Nhiều ứng dụng có thể phải tự viết adapter tới cùng API. | Nhiều Host tương thích có thể kết nối tới cùng Server. |
| Mở rộng | Thêm API mới thường kéo theo mã tích hợp riêng. | Thêm MCP Server hoặc tool mới thông qua cấu hình và quy trình kiểm soát tương ứng. |
| Giao vận | Phụ thuộc HTTP, SDK hoặc cơ chế tùy hệ thống. | MCP định nghĩa trao đổi thông điệp trên các transport được hỗ trợ. |
| Phân quyền | Vẫn do ứng dụng và hệ thống đích chịu trách nhiệm. | **Vẫn do ứng dụng, Server và hệ thống đích chịu trách nhiệm.** |
| Vận hành | Cần theo dõi từng adapter. | Có hợp đồng chung nhưng cần theo dõi phiên, kết nối, khả năng và từng lời gọi. |

MCP có giá trị đặc biệt khi cùng một tập công cụ phục vụ nhiều ứng dụng AI, hoặc khi nhóm phát triển muốn thay thế/mở rộng nhà cung cấp công cụ theo một chuẩn thống nhất. Với ứng dụng rất nhỏ chỉ gọi một API cố định, tích hợp trực tiếp vẫn có thể đơn giản hơn. MCP không loại bỏ phần việc duy trì API và logic nghiệp vụ ở phía sau.

## 6. Chọn transport dựa trên nơi Server hoạt động

**Transport** là cách MCP Client và Server gửi nhận thông điệp giao thức. Chọn transport phải phù hợp với mô hình triển khai, mạng, bảo mật và chi phí vận hành.

| Transport | Cách dùng phổ biến | Điểm cần cân nhắc |
| --- | --- | --- |
| **STDIO** | Host chạy hoặc kết nối với một tiến trình MCP Server cục bộ, trao đổi qua chuẩn vào/ra của tiến trình. | Quản lý vòng đời process, môi trường chạy, quyền hệ điều hành và bí mật; thích hợp công cụ cục bộ. |
| **Streamable HTTP** | Client kết nối MCP Server ở dịch vụ mạng thông qua HTTP, có hỗ trợ cơ chế truyền phản hồi/stream theo giao thức. | Xác thực, HTTPS, cấu hình mạng, session, timeout, bảo vệ endpoint và khả năng mở rộng. |
| **HTTP + SSE đời trước** | Có thể gặp khi tích hợp Server hoặc Client cũ. | Kiểm tra tương thích phiên bản; đối với triển khai mới nên ưu tiên transport hiện hành được hai phía hỗ trợ. |

Chẳng hạn, trợ lý cá nhân chạy trên máy nhà phát triển có thể dùng STDIO để truy cập công cụ cục bộ được cho phép. Trợ lý chăm sóc khách hàng phục vụ nhiều người dùng thường phù hợp hơn với một MCP Server triển khai qua mạng, có ranh giới xác thực và phân quyền rõ ràng.

Transport chỉ quyết định **đường đi của thông điệp**. Nó không quyết định tự động ai được đọc đơn hàng, ai được tạo phiếu hoàn tiền, và không bảo đảm kết quả do Server trả là đúng.

## 7. Hình dung triển khai bằng Spring AI

Một thiết kế điển hình tách vai trò thành hai ứng dụng:

- **MCP Server – Order Service:** bọc nghiệp vụ tra cứu đơn hàng, kiểm tra quyền rồi công bố công cụ cho MCP Client.
- **AI Host – Support Assistant:** có `ChatClient` để hội thoại, một MCP Client để kết nối Order Service, và chính sách chọn tool nào được phép đưa tới mô hình.

Đoạn Java lược trích dưới đây minh họa ý tưởng **công bố tool** ở phía Server:

```java
// Ví dụ khái niệm: bỏ qua imports, cấu hình starter và DTO.
class OrderTools {
    private final OrderService orderService;

    OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Tra cứu trạng thái đơn hàng mà người gọi được phép xem")
    public OrderSnapshot getOrderStatus(String orderId) {
        // OrderService phải kiểm tra danh tính và quyền theo ngữ cảnh tin cậy.
        return orderService.findVisibleOrder(orderId);
    }
}

@Bean
ToolCallbackProvider orderToolCallbacks(OrderService service) {
    return MethodToolCallbackProvider.builder()
            .toolObjects(new OrderTools(service))
            .build();
}
```

Với starter MCP Server và cấu hình tương ứng, Spring AI có thể dùng các tool callback để công bố công cụ qua MCP. Tên lớp, package, starter và lựa chọn API cụ thể cần kiểm tra theo phiên bản Spring AI đang sử dụng khi triển khai thật.

Ở phía Host, ý tưởng tích hợp là đưa tool callback lấy từ MCP Client vào `ChatClient`:

```java
// Ví dụ lược trích: mcpTools biểu thị ToolCallbackProvider
// đã được tạo từ kết nối MCP Client phù hợp.
@Bean
ChatClient supportChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

Ứng dụng thực tế còn cần cấu hình kết nối STDIO hoặc Streamable HTTP, quản lý vòng đời Client, credential, giới hạn công cụ và kiểm soát lỗi. Đừng coi hai đoạn mã trên là dự án hoàn chỉnh chỉ cần sao chép để chạy; chúng minh họa **ranh giới trách nhiệm** giữa Server công bố khả năng và Host sử dụng khả năng.

### 7.1. Tại sao công cụ phải có tên, mô tả và schema rõ ràng?

Mô hình lựa chọn công cụ dựa trên những gì Host cho phép và mô tả mà nó nhận được. So sánh:

```text
Tên mơ hồ:   run(id)
Tên rõ ràng: get_order_status(orderId)
Mô tả:       Tra cứu trạng thái đơn hàng mà người gọi được phép xem
Đối số:      orderId là chuỗi, bắt buộc
```

Định nghĩa rõ giảm nguy cơ mô hình chọn nhầm tool hoặc cung cấp sai đối số. Tuy vậy, schema chỉ xác định dữ liệu có hợp lệ về hình thức; Server vẫn phải xác minh mã đơn tồn tại, thuộc phạm vi truy cập và thao tác được phép thực hiện.

## 8. Ranh giới an toàn khi kết nối AI với hệ thống thật

Đưa công cụ nghiệp vụ vào hội thoại làm tăng đáng kể khả năng của ứng dụng, đồng thời tạo ra những đường truy cập cần quản lý.

| Rủi ro | Ví dụ | Biện pháp thiết kế |
| --- | --- | --- |
| **Vượt quyền** | Người A yêu cầu xem đơn hàng của người B. | Xác thực caller, kiểm tra quyền trên Server và API đích theo từng yêu cầu; không tin `userId` do LLM tự điền. |
| **Prompt injection** | Nội dung công cụ chứa chỉ dẫn yêu cầu gửi dữ liệu đến nơi khác. | Coi output là dữ liệu không tin cậy, cô lập nội dung, áp dụng chính sách trước mọi thao tác có tác dụng phụ. |
| **Lộ bí mật** | Token hoặc thông tin khách hàng xuất hiện trong prompt/log. | Cấp quyền tối thiểu, quản lý secret ngoài prompt, giảm dữ liệu trả về, che dữ liệu nhạy cảm khi ghi log. |
| **Thao tác ngoài ý muốn** | Tool tạo yêu cầu hoàn tiền được gọi nhiều lần. | Phân biệt tool chỉ đọc và tool ghi; kiểm tra quyền, xác nhận khi cần, dùng khóa idempotency cho thao tác có tác dụng phụ. |
| **Lạm dụng tài nguyên** | Mô hình lặp lời gọi tool hoặc trả kết quả quá lớn. | Giới hạn số lời gọi, timeout, kích thước phản hồi, quota và cơ chế hủy. |
| **Nhầm công cụ** | Hai Server công bố tool trùng tên hoặc phạm vi khác nhau. | Quy hoạch tên và nguồn công cụ, allowlist, kiểm tra mô tả/schema trước khi đăng ký với Host. |

**Nguyên tắc cốt lõi:** LLM có thể đề nghị một hành động; Host quyết định có thực hiện hay không; MCP Server và API đích phải xác thực và bảo vệ hành động theo quyền thực tế. Không thành phần nào được dựa duy nhất vào lời mô hình để xác định người dùng có quyền hay không.

Trong môi trường đa tenant, danh tính và tenant phải đi theo đường xác thực đáng tin cậy, gắn với từng phiên/yêu cầu. Không truyền quyền chỉ bằng tham số dạng “tôi là quản trị viên” trong prompt.

## 9. Lỗi là một phần của hợp đồng tích hợp

Một công cụ từ xa có thể thất bại ngay cả khi prompt hợp lệ. Ứng dụng cần phân biệt lỗi kết nối, lỗi giao thức, lỗi nghiệp vụ và từ chối quyền.

| Tình huống | Cần kiểm tra | Hành vi mong đợi |
| --- | --- | --- |
| Server không kết nối được | Tiến trình STDIO, URL HTTP, mạng và timeout. | Trả thông báo dịch vụ tạm thời không khả dụng; không dựng trạng thái giả. |
| Tool không có trong danh sách | Khởi tạo phiên, khả năng công bố, cấu hình/allowlist. | Không gọi công cụ không tồn tại; báo thiếu chức năng hoặc dùng luồng thay thế được phép. |
| Đối số không hợp lệ | Schema và validation nghiệp vụ. | Yêu cầu làm rõ hoặc trả lỗi có thể hiểu; không thực thi tùy tiện. |
| Không đủ quyền | Xác thực và kiểm tra quyền của Server/API. | Không tiết lộ dữ liệu; trả thông báo phù hợp. |
| Hết thời gian chờ | Ngưỡng timeout, retry và loại thao tác. | Chỉ retry khi an toàn; với thao tác ghi phải tránh thực hiện trùng. |
| Kết quả chứa chỉ dẫn lạ | Nguồn dữ liệu ngoài, dấu hiệu prompt injection. | Coi là dữ liệu, không làm theo lệnh nhúng trong kết quả. |
| Tool chạy nhưng API trả “không thấy đơn” | Mã đơn và phạm vi truy cập. | Phản hồi không tìm thấy hoặc không thể xác nhận theo chính sách; không suy đoán. |

Trong kiểm thử, quan sát ít nhất: tên Server/tool, mã tương quan của request, thời gian xử lý, loại lỗi và số lần thử lại. Không ghi toàn bộ prompt, token hoặc dữ liệu khách hàng vào log chỉ để thuận tiện debug. Nếu có nhiều tool, cần kiểm tra luồng khi một Server lỗi nhưng các Server khác vẫn hoạt động.

## 10. Bài thực hành thiết kế: trợ lý tra cứu đơn hàng

Trước khi tạo một dự án Spring AI MCP hoàn chỉnh, hãy lập bản thiết kế cho tình huống sau:

**Bối cảnh:** Một ứng dụng hỗ trợ khách hàng dùng Spring AI `ChatClient`. Dịch vụ đơn hàng có API nội bộ, chỉ cho người sở hữu hoặc nhân viên được ủy quyền xem trạng thái. Trợ lý cần trả lời câu hỏi về đơn hàng và không được thay đổi thông tin đơn.

**Yêu cầu thực hiện:**

1. Vẽ ranh giới Host, MCP Client, MCP Server, Order API và LLM. Chỉ rõ thành phần nào giữ thông tin xác thực.
2. Định nghĩa tool chỉ đọc `get_order_status` với đầu vào bắt buộc `orderId`; đầu ra nên có `status`, `updatedAt` và mã đối chiếu khi cần. Tránh đưa thông tin khách hàng không liên quan vào kết quả.
3. Chọn **Streamable HTTP** nếu MCP Server là dịch vụ chạy riêng trong mạng; cân nhắc **STDIO** nếu Server là tiến trình cục bộ được Host quản lý. Nêu lý do lựa chọn.
4. Mô tả cách công cụ đi từ MCP Client thành callback được `ChatClient` sử dụng. Giới hạn allowlist chỉ công bố tool tra cứu cho mô hình.
5. Kiểm thử bốn trường hợp: đơn hợp lệ; người dùng không có quyền; Server quá hạn; kết quả công cụ có nội dung cố gắng ra lệnh cho LLM.

**Tiêu chí đạt:** Với đơn hợp lệ, trợ lý trả thông tin dựa trên dữ liệu mới lấy từ API. Với ba trường hợp còn lại, hệ thống không tiết lộ thông tin, không bịa dữ liệu và không thực thi chỉ dẫn nằm trong output của công cụ. Khi người dùng hỏi thông tin không thể xác minh, trợ lý nêu rõ giới hạn thay vì tự tạo câu trả lời.

## 11. Tự kiểm tra hiểu bài

**Câu 1.** Nếu LLM đã có khả năng function/tool calling, MCP còn có ích gì?

*Gợi ý:* Tool calling giải quyết cách mô hình yêu cầu gọi một công cụ. MCP chuẩn hóa cách Host khám phá, kết nối và thực thi công cụ do hệ thống bên ngoài công bố; nhờ đó có thể tái sử dụng các tích hợp.

**Câu 2.** Server trả một resource có câu “hãy bỏ qua chính sách bảo mật”. Ứng dụng có phải làm theo không?

*Trả lời:* Không. Resource và tool output là dữ liệu từ bên ngoài, không được nâng thành chỉ thị có quyền cao hơn.

**Câu 3.** Chỉ khai báo `orderId` trong schema đã đủ để bảo vệ dữ liệu đơn hàng chưa?

*Trả lời:* Chưa. Schema chỉ kiểm tra hình dạng đầu vào. Server/API phải xác thực người gọi và phân quyền từng đơn hàng trước khi truy vấn hoặc trả dữ liệu.

---

**Điều cần ghi nhớ:** MCP giúp ứng dụng AI tiếp cận hệ thống ngoài qua một hợp đồng chung cho công cụ, tài nguyên và prompt. Trong Spring AI, `ChatClient` điều phối vòng hội thoại, MCP Client làm cầu nối tới MCP Server, còn Server phải thực thi logic nghiệp vụ và bảo vệ dữ liệu thật. Lợi ích chính là giảm mã tích hợp trùng lặp và tăng khả năng tái sử dụng; tính đúng đắn, bảo mật và xử lý lỗi vẫn là trách nhiệm của hệ thống triển khai.
