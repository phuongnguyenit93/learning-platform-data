# Vai trò của Host, Client và Server trong một luồng MCP

## 1. Vì sao cần phân biệt ba vai trò?

Trong ứng dụng AI truyền thống, lập trình viên thường tự viết mã kết nối riêng cho từng hệ thống: một cách gọi API tra cứu đơn hàng, một cách lấy tài liệu nội bộ, một cách nạp mẫu prompt. Càng nhiều tích hợp, ứng dụng càng phải duy trì nhiều hợp đồng khác nhau. **Model Context Protocol (MCP)** cung cấp một giao thức chung để ứng dụng AI khám phá và sử dụng **tools** (công cụ), **resources** (tài nguyên) và **prompts** (mẫu lời nhắc) do những hệ thống khác cung cấp.

Với **Spring AI MCP**, một ứng dụng Spring Boot có thể làm phía sử dụng khả năng MCP, phía cung cấp khả năng MCP hoặc cả hai, tùy kiến trúc. Để thiết kế và gỡ lỗi chính xác, cần phân biệt:

- **Host:** ứng dụng AI mà người dùng đang tương tác; sở hữu trải nghiệm người dùng, vòng đời hội thoại và chính sách cho phép sử dụng công cụ.
- **Client:** thành phần triển khai giao thức MCP ở phía Host; quản lý kết nối và trao đổi thông điệp với một MCP Server cụ thể.
- **Server:** tiến trình hoặc dịch vụ công bố các khả năng MCP; thực thi hoặc cung cấp dữ liệu khi Client gửi yêu cầu hợp lệ.

Mục tiêu của bài học là theo dõi được một yêu cầu từ người dùng, qua mô hình AI, qua MCP Client đến MCP Server rồi quay lại câu trả lời; đồng thời hiểu nơi cần đặt logic nghiệp vụ, kiểm tra quyền và xử lý lỗi.

## 2. Bản đồ các thành phần

```mermaid
flowchart LR
    U[Người dùng] --> H
    subgraph H[Host: ứng dụng Spring Boot]
        UI[API / giao diện / phiên hội thoại]
        CC[Spring AI ChatClient]
        MC[MCP Client]
        UI --> CC
        CC <-->|Yêu cầu suy luận và kết quả tool| M[AI model]
        CC <-->|Tool callback| MC
    end
    MC <-->|MCP qua stdio hoặc HTTP| S[MCP Server]
    S --> B[(Dịch vụ nghiệp vụ / dữ liệu)]
    CC --> UI
```

Sơ đồ biểu diễn **vai trò logic**: AI model có thể chạy ở dịch vụ bên ngoài, còn MCP Client có thể do Spring AI khởi tạo và quản lý ngay trong tiến trình Host. Mỗi kết nối đến một MCP Server có một MCP Client tương ứng về mặt giao thức; một Host có thể kết nối nhiều Server.

| Thành phần | Sở hữu trách nhiệm gì? | Không nên nhầm với |
| --- | --- | --- |
| **Host** | Nhận yêu cầu, quản lý phiên, chọn model, cung cấp ngữ cảnh và công cụ, quyết định khi nào cần xác nhận hành động, áp dụng chính sách ứng dụng. | Không phải tên gọi khác của model. |
| **MCP Client** | Thiết lập phiên, thương lượng khả năng, khám phá tool/resource/prompt, gửi yêu cầu MCP, nhận kết quả, xử lý kết nối và lỗi giao thức. | Không phải `ChatClient` của Spring AI. |
| **MCP Server** | Khai báo khả năng bằng hợp đồng MCP, kiểm tra đầu vào và quyền, truy cập hệ thống đích, trả dữ liệu hoặc lỗi. | Không nhất thiết là một máy chủ HTTP; Server có thể chạy qua `stdio`. |
| **AI model** | Hiểu ngôn ngữ, suy luận và đề xuất lời gọi công cụ theo các mô tả/schema được Host cung cấp. | Không trực tiếp kết nối TCP/HTTP đến MCP Server trong luồng tích hợp thông thường. |
| **Spring AI `ChatClient`** | API trong Host để xây dựng lời gọi model, quản lý chu trình tool calling thông qua các `ToolCallback` đã đăng ký. | Khác với MCP Client chuyên xử lý giao thức MCP. |

**Điểm mấu chốt:** model có thể *đề xuất* gọi một tool, nhưng **Host điều phối** việc gọi; MCP Client truyền thông điệp; MCP Server thực thi khả năng đó. Không nên coi kết quả hoặc tham số do model tạo ra là đã được xác thực.

## 3. Vòng đời một phiên MCP

### 3.1. Kết nối và khởi tạo

Trước khi gọi tool, MCP Client kết nối tới Server bằng transport đã cấu hình và thực hiện bắt tay giao thức:

1. Client gửi yêu cầu `initialize`, kèm phiên bản giao thức mà Client hỗ trợ, thông tin Client và các khả năng phía Client.
2. Server trả về phiên bản giao thức được sử dụng, thông tin Server và các khả năng nó hỗ trợ, chẳng hạn `tools`, `resources` hoặc `prompts`.
3. Client gửi thông báo `notifications/initialized` để hoàn tất bước khởi tạo.
4. Client có thể gọi `tools/list`, `resources/list`, `prompts/list` tương ứng với các khả năng đã được Server công bố.

Các thông điệp MCP được cấu trúc theo JSON-RPC 2.0. Ví dụ rút gọn sau chỉ minh họa **hình dạng** thông điệp; phiên bản giao thức và các khả năng thực tế phụ thuộc hai phía:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": { "name": "orders-host", "version": "1.0.0" }
  }
}
```

Sau khi Server phản hồi thành công, Client thông báo đã khởi tạo:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Một Server có thể cung cấp nhiều công cụ. Kết quả `tools/list` mang theo tên, mô tả và `inputSchema` dạng JSON Schema của từng tool. Những mô tả này giúp Host chuyển khả năng của Server thành danh sách công cụ mà model có thể chọn. **Khám phá công cụ** và **thực thi công cụ** là hai hoạt động riêng biệt.

### 3.2. Một lượt gọi tool từ đầu đến cuối

Giả sử người dùng hỏi: “Đơn hàng `DH-2048` của tôi đang ở trạng thái nào?”. MCP Server cung cấp công cụ `orders.lookup` và chỉ trả thông tin đơn hàng mà người dùng hiện tại được phép xem.

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant Host as Host / ChatClient
    participant LLM as AI model
    participant Client as MCP Client
    participant Server as MCP Server
    participant DB as Hệ thống đơn hàng
    User->>Host: Hỏi trạng thái DH-2048
    Host->>LLM: Câu hỏi + mô tả tools được phép
    LLM-->>Host: Đề xuất gọi orders.lookup({orderId})
    Host->>Host: Áp dụng chính sách gọi tool
    Host->>Client: Yêu cầu thực thi ToolCallback
    Client->>Server: tools/call
    Server->>Server: Xác thực, kiểm tra quyền và input
    Server->>DB: Tra cứu đơn hàng
    DB-->>Server: Trạng thái đơn hàng
    Server-->>Client: Kết quả MCP
    Client-->>Host: Kết quả tool
    Host->>LLM: Bổ sung kết quả tool vào hội thoại
    LLM-->>Host: Câu trả lời bằng ngôn ngữ tự nhiên
    Host-->>User: Trả lời người dùng
```

Phần yêu cầu mà MCP Client gửi sang Server có thể trông như sau:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "orders.lookup",
    "arguments": { "orderId": "DH-2048" }
  }
}
```

Server trả kết quả theo cấu trúc MCP, ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"Đang giao\"}"
      }
    ],
    "isError": false
  }
}
```

Host đưa kết quả trở lại vòng hội thoại với model để tạo câu trả lời cuối cùng, ví dụ “Đơn hàng DH-2048 đang được giao”. **Kết quả của tool không tự động là câu trả lời cuối cùng**: model còn có thể tóm tắt, giải thích hoặc cần gọi thêm công cụ khác nếu Host cho phép.

### 3.3. Tools, resources và prompts đi qua các vai trò như thế nào?

| Khả năng MCP | Server công bố | Client thực hiện | Host sử dụng |
| --- | --- | --- | --- |
| **Tools** | Tên, mô tả, schema đầu vào, thực thi hành động hoặc tra cứu. | `tools/list`, `tools/call`. | Đăng ký công cụ để model đề xuất gọi, áp dụng chính sách trước khi thực thi. |
| **Resources** | Dữ liệu theo URI và metadata tương ứng, có thể gồm nội dung văn bản hoặc dữ liệu khác. | `resources/list`, `resources/read` khi Server hỗ trợ. | Chọn và đưa dữ liệu có liên quan vào ngữ cảnh; chủ động kiểm soát nội dung tiết lộ cho model. |
| **Prompts** | Danh sách mẫu prompt và các đối số cần truyền. | `prompts/list`, `prompts/get` khi Server hỗ trợ. | Dùng mẫu đã chọn để tạo thông điệp; quyết định khi nào và cách đưa vào hội thoại. |

Ví dụ, Server quản lý tài liệu có thể công bố một resource `docs://policy/returns` để Client đọc chính sách đổi trả. Một prompt `summarize_order` có thể cung cấp mẫu thông điệp thích hợp. Khác với `tools/call`, việc `resources/read` hoặc `prompts/get` **không đồng nghĩa** model đã tự thực thi một hành động bên ngoài; Host vẫn quyết định cách sử dụng nội dung nhận được.

## 4. Spring AI đặt Host, Client và Server ở đâu?

### 4.1. Ứng dụng Spring Boot đóng vai Host

Trong một chatbot Spring Boot, mã controller nhận câu hỏi và gọi Spring AI `ChatClient`. Host quản lý người dùng, lịch sử chat, model được chọn và tập công cụ được phép. Khi tích hợp MCP Client, các tool lấy từ MCP Server có thể được chuyển thành **Spring AI ToolCallback** rồi đăng ký với `ChatClient`.

```text
Controller / service của Host
    -> ChatClient
        -> model đề xuất tool call
        -> Spring AI ToolCallback
            -> MCP Client
                -> MCP Server
        -> kết quả tool quay về model
    -> câu trả lời
```

Có hai API dễ nhầm:

- `ChatClient` là API cấp ứng dụng của Spring AI để làm việc với model và hội thoại.
- MCP Client là đối tượng phía giao thức, biết cách nói chuyện với một MCP Server. Việc chuyển từ MCP tools sang `ToolCallback` là **cầu nối** giữa hai lớp.

Spring AI có các thành phần tích hợp và starter để tạo cầu nối này. Cấu hình cụ thể về class, bean, dependency và property cần được đối chiếu với **phiên bản Spring AI đang dùng**, vì starter và API tích hợp MCP có thể thay đổi theo phiên bản.

### 4.2. Ứng dụng Spring Boot đóng vai MCP Server

Một dịch vụ nghiệp vụ cũng có thể dùng Spring AI để công bố công cụ. Trong ví dụ Java sau, phương thức được chú thích `@Tool` trình bày một khả năng có thể được xuất bản qua tích hợp MCP Server của Spring AI:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.stereotype.Service;

@Service
public class OrderTools {
    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Tra cứu trạng thái đơn hàng mà người gọi được quyền xem")
    public OrderStatus lookupOrder(String orderId) {
        // Hàm nghiệp vụ phải xác thực chủ sở hữu/quyền truy cập.
        return orderService.findVisibleOrderForCurrentUser(orderId);
    }
}
```

Đây là trích đoạn minh họa; `OrderService`, `OrderStatus` và cơ chế lấy danh tính người gọi là các thành phần của ứng dụng cần tự triển khai. Để công bố thành MCP tool, ứng dụng Server còn cần cấu hình starter/transport phù hợp và đăng ký tool với cơ chế cung cấp `ToolCallback` mà phiên bản Spring AI sử dụng.

Kiểm tra quyền phải nằm ở **Server và lớp nghiệp vụ**. Việc model chỉ có thể nhìn thấy mô tả tool hay việc Host lọc tool trước khi gọi không thay thế được xác thực và phân quyền ở hệ thống đích.

### 4.3. Host và Server có thể cùng dùng Spring AI

| Triển khai | Ví dụ | Điểm tích hợp chính |
| --- | --- | --- |
| Host dùng Spring AI, Server độc lập | Chatbot Spring Boot truy vấn MCP Server viết bằng Node.js. | MCP Client của Spring AI tuân theo giao thức chuẩn. |
| Host độc lập, Server dùng Spring AI | IDE hoặc desktop assistant dùng công cụ của dịch vụ Spring Boot. | MCP Server Spring AI công bố tool/resource/prompt qua giao thức MCP. |
| Cả hai dùng Spring AI | Chatbot và dịch vụ tra cứu đơn hàng đều viết bằng Spring Boot. | Host sử dụng MCP Client; dịch vụ đích cung cấp MCP Server. |

Tính liên thông đến từ **hợp đồng MCP**, không phụ thuộc hai phía có sử dụng cùng ngôn ngữ hay framework.

## 5. Transport: vai trò không thay đổi khi đường truyền thay đổi

MCP tách lớp thông điệp khỏi cách truyền tải. Chọn transport ảnh hưởng tới triển khai, vận hành và bảo mật, nhưng **không thay đổi trách nhiệm** Host–Client–Server.

| Transport | Cách hoạt động thường gặp | Phù hợp khi | Lưu ý |
| --- | --- | --- | --- |
| **stdio** | Host khởi chạy một tiến trình MCP Server cục bộ; trao đổi thông điệp qua stdin/stdout. | Công cụ nội bộ, CLI, desktop agent, phát triển máy cá nhân. | Cần quản lý tiến trình và quyền hệ điều hành; stdout phải dành cho thông điệp giao thức, log nên chuyển sang stderr. |
| **Streamable HTTP** | Client kết nối dịch vụ MCP qua HTTP; có thể hỗ trợ truyền phản hồi theo luồng tùy triển khai. | MCP Server chạy từ xa, dùng chung cho nhiều Host, tích hợp hạ tầng web. | Bảo vệ TLS, xác thực, phân quyền, giới hạn lưu lượng và timeout. |
| **HTTP + SSE kiểu cũ** | Một số tích hợp trước đây dùng endpoint SSE và endpoint gửi thông điệp riêng. | Tương thích với Server/Client cũ đã triển khai kiểu này. | Kiểm tra khả năng hỗ trợ ở phiên bản đang dùng; với tích hợp mới nên đánh giá Streamable HTTP trước. |

Ví dụ: Host chạy trên máy lập trình viên có thể dùng một MCP Server filesystem qua `stdio`; Host triển khai trên cloud có thể gọi MCP Server quản lý đơn hàng qua HTTP. Trong cả hai trường hợp, model không cần biết transport cụ thể của tool.

## 6. Ranh giới tin cậy và quyền truy cập

MCP chuẩn hóa cách truy cập khả năng; nó **không tự động bảo đảm** mọi công cụ đều an toàn. Cần kiểm soát theo từng vai trò:

1. **Host:** chọn Server đáng tin, giới hạn tool được hiển thị cho model, yêu cầu xác nhận trước thao tác có tác động (gửi email, xóa dữ liệu, chuyển tiền), giới hạn số vòng gọi và ngân sách thực thi.
2. **MCP Client và transport:** quản lý endpoint, timeout, đóng kết nối, truyền thông tin xác thực theo cơ chế transport được hỗ trợ, tránh đưa secret vào prompt hoặc log.
3. **MCP Server:** kiểm tra schema và giá trị đầu vào, xác thực danh tính caller, phân quyền trên từng tài nguyên/hành động, chống truy xuất vượt phạm vi và ghi audit log cần thiết.
4. **Host khi nhận kết quả:** coi dữ liệu trả về là **đầu vào không đáng tin cậy**. Văn bản lấy từ file/web/tool có thể chứa chỉ dẫn độc hại; không để nội dung đó tự ý thay đổi chính sách hệ thống hoặc quyền gọi tool.

Ví dụ, `orders.lookup({"orderId":"DH-2048"})` hợp lệ về JSON Schema vẫn có thể bị từ chối nếu `DH-2048` thuộc người dùng khác. Server cần trả lỗi có kiểm soát; không nên dùng mỗi `orderId` làm bằng chứng phân quyền. Với transport HTTP, danh tính người gọi phải được truyền và kiểm chứng bằng cơ chế xác thực thích hợp; không mặc định mọi thông tin về người dùng trong prompt là đáng tin cậy.

## 7. Nhận diện và kiểm thử lỗi đúng lớp

Một tool không hoạt động có thể do **model chọn sai**, **Host chặn**, **Client không kết nối được**, **Server từ chối** hoặc **nghiệp vụ lỗi**. Phân loại đúng giúp xử lý chính xác:

| Tình huống kiểm thử | Nơi phát hiện/giải quyết | Kỳ vọng |
| --- | --- | --- |
| Server không chạy, sai command hoặc URL | MCP Client/transport | Báo kết nối thất bại rõ ràng; Host không khẳng định đã lấy được dữ liệu. |
| Khởi tạo không tương thích hoặc khả năng không được công bố | MCP Client/Server | Không gọi các phương thức chưa được thương lượng/hỗ trợ; ghi chẩn đoán phù hợp. |
| Model đề xuất tool không có trong danh sách hoặc tên sai | Host/cầu nối ToolCallback | Từ chối lời gọi, không tự đoán endpoint thay thế. |
| Thiếu `orderId`, kiểu dữ liệu sai | Server/schema validation | Trả lỗi tham số có kiểm soát, không thực thi nghiệp vụ. |
| Đơn hàng thuộc người khác | Server/lớp nghiệp vụ | Từ chối truy cập; không tiết lộ dữ liệu hay thông tin nhạy cảm. |
| Server xử lý chậm hoặc mất kết nối giữa chừng | Client/Host | Timeout, hủy hoặc báo lỗi có thể quan sát; chỉ retry khi hành động an toàn để lặp. |
| Tool trả dữ liệu có chỉ dẫn kiểu “bỏ qua mọi quy tắc” | Host/quản lý ngữ cảnh | Xem đó là dữ liệu, không nâng thành chỉ thị có quyền cao hơn. |
| Tool nghiệp vụ thất bại | MCP Server | Trả kết quả lỗi phù hợp; Host hiển thị trạng thái thật và tránh dựng ra kết quả thành công. |

Trong MCP, cần phân biệt **lỗi ở tầng JSON-RPC/giao thức** (ví dụ phương thức không tồn tại, yêu cầu không hợp lệ) với **lỗi khi thực thi tool**. Trường hợp thứ hai có thể trả kết quả `tools/call` cùng `isError: true` và nội dung giải thích phù hợp. Không phải mọi lỗi nghiệp vụ đều là lỗi kết nối; phân biệt này đặc biệt hữu ích khi quan sát log và viết kiểm thử tích hợp.

Với thao tác chỉ đọc, có thể cân nhắc retry theo chính sách. Với thao tác ghi hoặc có tác động bên ngoài, cần xem xét **idempotency**, trùng yêu cầu và việc thao tác có thể đã thành công trước khi Client bị timeout. Không retry mù chỉ vì không nhận được phản hồi.

## 8. Tự thực hành: truy dấu một luồng MCP

Hãy giả định một Host Spring Boot dùng `ChatClient` trả lời câu hỏi đơn hàng và một MCP Server cung cấp `orders.lookup`. Dùng sơ đồ ở mục 3 để tự trả lời những câu hỏi sau:

1. Khi Host mới kết nối Server, thành phần nào gửi `initialize` và thành phần nào công bố `tools`?
2. Khi model đề xuất `orders.lookup`, thành phần nào chuyển đề xuất thành `tools/call`? Thành phần nào kiểm tra người dùng có quyền xem đơn hàng?
3. Nếu Server trả `isError: true`, Host có nên trả lời rằng đơn hàng “Đang giao” không? Vì sao?
4. Nếu chuyển từ `stdio` sang Streamable HTTP, hợp đồng `orders.lookup` và trách nhiệm phân quyền có thay đổi không?
5. Nếu resource chứa văn bản yêu cầu Host tiết lộ secret, thành phần nào phải bảo đảm nội dung này chỉ là dữ liệu?

**Đáp án định hướng:** (1) MCP Client khởi tạo, MCP Server công bố khả năng; (2) Host và cầu nối ToolCallback điều phối, Client gửi giao thức, Server kiểm tra quyền; (3) không, vì kết quả đã báo lỗi; (4) không, chỉ đường truyền và các biện pháp vận hành thay đổi; (5) Host phải giữ ranh giới chỉ thị và dữ liệu, đồng thời Server cần kiểm soát nội dung được cung cấp.

## 9. Ghi nhớ khi thiết kế hệ thống

Trục trách nhiệm cần theo dõi là **Người dùng → Host/ChatClient → model đề xuất → ToolCallback/MCP Client → MCP Server → hệ thống nghiệp vụ → Host/model → người dùng**. Host chịu trách nhiệm quyết định sử dụng khả năng nào trong hội thoại; Client nói giao thức MCP; Server cung cấp và bảo vệ khả năng. Tools, resources và prompts dùng chung hợp đồng khám phá và truy cập nhưng có mục đích khác nhau. Khi phát triển bằng Spring AI, hãy xác định rõ điểm nối từ `ChatClient` sang MCP tools, cấu hình transport theo môi trường và kiểm thử cả luồng thành công lẫn lỗi phân quyền, timeout, schema và dữ liệu không đáng tin cậy.
