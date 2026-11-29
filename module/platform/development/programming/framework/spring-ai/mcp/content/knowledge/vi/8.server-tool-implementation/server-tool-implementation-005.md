# Trả CallToolResult và biểu diễn lỗi thực thi bằng isError

## 1. Vì sao phải thiết kế cách trả kết quả và lỗi của MCP tool?

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng AI làm việc với **tools**, **resources** và **prompts** qua hợp đồng **Model Context Protocol (MCP)**. Khi triển khai MCP Server, một phương thức nghiệp vụ có thể được công bố thành tool để Host sử dụng qua MCP Client và tích hợp vào Spring AI `ChatClient`.

Tuy nhiên, việc Server nhận được lời gọi `tools/call` chỉ là nửa đầu công việc. Nửa còn lại là **trả kết quả đúng cấu trúc** và cho Client biết kết quả đó có thực sự thành công không.

Giả sử Host hỏi Server: “Kiểm tra trạng thái đơn hàng `DH-2048`”. Có ít nhất ba tình huống:

1. **Tra cứu thành công:** backend trả trạng thái `IN_TRANSIT`; Server trả `CallToolResult` thành công, chứa dữ liệu để Host tiếp tục hội thoại.
2. **Tool đã được thực thi nhưng gặp lỗi:** backend timeout hoặc từ chối quyền xem đơn hàng; Server trả một `CallToolResult` có `isError: true` cùng thông tin lỗi phù hợp.
3. **Yêu cầu chưa được xử lý như một lời gọi tool hợp lệ:** thông điệp JSON-RPC không hợp lệ, phương thức giao thức không tồn tại hoặc lỗi ở tầng kết nối; Server/transport trả lỗi tương ứng của tầng đó.

Nếu Server trả “Không thể tra cứu” nhưng vẫn đánh dấu thành công, model có thể hiểu sai rằng đã nhận một kết quả nghiệp vụ hợp lệ. Nếu Server biến mọi lỗi nghiệp vụ thành lỗi JSON-RPC chung, Host khó đưa thông tin hữu ích trở lại cho model để giải thích hoặc sửa tham số.

Bài thuộc phần **Hiện thực và đăng ký công cụ phía server** này hướng dẫn thiết kế `CallToolResult`, biểu diễn lỗi thực thi qua `isError`, tổ chức mã Spring AI và kiểm thử cả đường đi thành công lẫn thất bại.

## 2. Một lượt gọi tool đi qua những lớp nào?

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant M as AI model
    participant C as MCP Client
    participant S as MCP Server
    participant B as Dịch vụ nghiệp vụ
    U->>H: Hỏi trạng thái DH-2048
    H->>M: Câu hỏi + mô tả các tools
    M-->>H: Đề xuất gọi orders.lookup
    H->>C: ToolCallback với arguments
    C->>S: JSON-RPC tools/call
    S->>S: Xác thực và kiểm tra đầu vào
    S->>B: Tra cứu đơn hàng
    alt Thành công
        B-->>S: Dữ liệu đơn hàng
        S-->>C: CallToolResult, isError=false
    else Lỗi khi thực thi
        B-->>S: Timeout / bị từ chối
        S-->>C: CallToolResult, isError=true
    end
    C-->>H: Kết quả tool
    H->>M: Đưa thông tin phù hợp vào hội thoại
    M-->>H: Câu trả lời dựa trên kết quả
    H-->>U: Phản hồi người dùng
```

Các vai trò cần phân biệt:

| Thành phần | Trách nhiệm |
| --- | --- |
| **MCP Server** | Công bố tool, kiểm tra quyền, gọi nghiệp vụ, xây dựng `CallToolResult` và phản ánh chính xác thành công/thất bại. |
| **MCP Client** | Gửi `tools/call`, nhận JSON-RPC và đọc `CallToolResult`, xử lý lỗi transport/protocol. |
| **Host** | Điều phối tool mà model được phép sử dụng, áp dụng chính sách retry/xác nhận, quyết định dữ liệu nào được đưa lại cho model hoặc UI. |
| **Spring AI `ChatClient`** | Làm việc với model và vòng gọi `ToolCallback`; bản thân nó không phải MCP Client ở tầng giao thức. |
| **Backend nghiệp vụ** | Truy cập dữ liệu, xác thực quyền đối tượng, đảm bảo tính nhất quán và tính đúng của thao tác. |

**Model chỉ đề xuất lời gọi tool**. Server không được giả định tham số từ model đã đúng, cũng không được lấy nội dung văn bản do model sinh làm bằng chứng cho danh tính hoặc quyền người dùng.

## 3. Hình dạng của `CallToolResult`

MCP sử dụng JSON-RPC 2.0 cho các phương thức như `tools/list` và `tools/call`. Kết quả tool nằm trong trường `result` của phản hồi JSON-RPC.

Ví dụ lời gọi:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "orders.lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

Một phản hồi thành công tối giản:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn hàng DH-2048 đang được giao."
      }
    ],
    "isError": false
  }
}
```

Trong `CallToolResult`:

- **`content`**: danh sách các khối nội dung kết quả. Loại phổ biến là `{"type":"text","text":"..."}`; những phiên bản MCP phù hợp còn hỗ trợ các dạng khác như ảnh, âm thanh hoặc tài nguyên.
- **`isError`**: cho biết **quá trình thực thi tool có thất bại hay không**. Khi `true`, Host nên xử lý như kết quả lỗi. Trong những phiên bản mà trường này tùy chọn, vắng mặt thường mang ngữ nghĩa không báo lỗi; khi thiết kế ví dụ và kiểm thử nên biểu diễn rõ `true` hoặc `false` nếu API hỗ trợ.
- **`structuredContent`**: tùy chọn ở các phiên bản hỗ trợ kết quả có cấu trúc; chứa đối tượng JSON có thể được ràng buộc bởi `outputSchema` của tool.
- Các trường mở rộng hoặc metadata bổ sung phụ thuộc **phiên bản MCP/SDK** đã thương lượng; không tự thêm trường tùy ý rồi mong mọi Client hiểu.

`CallToolResult` là **dữ liệu kết quả của một lời gọi tool**. Nó khác với mô tả tool trả về từ `tools/list`: mô tả tool định nghĩa tên, tham số và schema, còn `CallToolResult` nói điều gì thực sự xảy ra khi gọi.

### 3.1. Kết quả có cấu trúc

Với một tool tra cứu đơn hàng, Server có thể trả `structuredContent` kèm text để Client xử lý theo hai cách:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z"
    },
    "isError": false
  }
}
```

`content[0].text` ở đây là **chuỗi chứa JSON được serialize**, còn `structuredContent` là **object JSON**. Hai giá trị phải nhất quán; không nên để text nói `DELIVERED` trong khi structuredContent ghi `IN_TRANSIT`.

Khi phiên bản MCP công bố `outputSchema`, ứng dụng cần bảo đảm `structuredContent` đúng schema đó. Cách Spring AI ánh xạ một DTO Java sang `structuredContent` hay `content` phụ thuộc phiên bản Spring AI/MCP SDK; **việc trả DTO không tự bảo đảm mọi phiên bản có structured output**.

## 4. Lỗi thực thi: trả `isError: true` như thế nào?

Một lỗi thực thi xảy ra khi **Server đã nhận đúng lời gọi một tool có tồn tại**, nhưng tool không tạo được kết quả nghiệp vụ thành công. Ví dụ:

- Dịch vụ đơn hàng đang timeout.
- Dữ liệu đầu vào không đáp ứng quy tắc nghiệp vụ.
- Người gọi không đủ quyền để xem tài nguyên.
- Không thể ghi dữ liệu do xung đột trạng thái.
- Công cụ chạy được nhưng hệ thống bên ngoài từ chối thao tác.

Ở những trường hợp có thể biểu diễn dưới dạng kết quả công cụ, Server trả một `CallToolResult` với **`isError: true`** và ít nhất một khối nội dung giúp Host hiểu lỗi theo cách an toàn.

Ví dụ backend timeout:

```json
{
  "jsonrpc": "2.0",
  "id": 43,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_SERVICE_TIMEOUT: Chưa thể tra cứu đơn hàng. Vui lòng thử lại sau."
      }
    ],
    "isError": true
  }
}
```

Ở đây JSON-RPC **vẫn có trường `result`** vì lời gọi công cụ được xử lý và trả **kết quả lỗi của công cụ**. Điều quan trọng không phải HTTP status hay việc có chữ “ERROR” trong text, mà là **cờ `isError: true`**.

### 4.1. Vì sao không trả text báo lỗi với `isError: false`?

Phản ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 43,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "LỖI: Không truy cập được database"
      }
    ],
    "isError": false
  }
}
```

Đây là một hợp đồng gây hiểu nhầm: về mặt metadata, công cụ được đánh dấu thành công, trong khi nội dung lại nói thất bại. Client nào chỉ dựa vào `isError` có thể xử lý kết quả sai; model có thể tóm tắt lỗi như dữ liệu thông thường.

Quy tắc thiết kế: **nếu nghiệp vụ không tạo được kết quả thành công, hãy phản ánh đúng trạng thái**, thay vì chèn từ “lỗi” vào một chuỗi rồi trả như thành công.

### 4.2. Nội dung lỗi cần có gì?

Một nội dung lỗi đủ hữu ích nên có:

| Thành phần | Ví dụ | Lợi ích |
| --- | --- | --- |
| **Mã lỗi ổn định** | `ORDER_SERVICE_TIMEOUT` | Host phân loại mà không phải dò câu chữ. |
| **Thông điệp an toàn** | “Không thể tra cứu lúc này.” | Người dùng hiểu tình trạng mà không lộ hệ thống nội bộ. |
| **Khả năng thử lại** | `retryable: true` theo hợp đồng ứng dụng. | Host quyết định chính sách retry có điều kiện. |
| **Ngữ cảnh không nhạy cảm** | `correlationId` | Hỗ trợ theo dõi log mà không tiết lộ secret. |
| **Chỉ dẫn khắc phục phù hợp** | “Kiểm tra mã đơn hàng.” | Model/Host biết nên yêu cầu thông tin nào. |

MCP **không áp đặt** rằng các mã như `ORDER_SERVICE_TIMEOUT`, trường `retryable` hay `correlationId` có sẵn ở cấp cao nhất của `CallToolResult`. Đây là quy ước **nghiệp vụ của ứng dụng**: có thể biểu diễn trong khối text JSON, hoặc trong cấu trúc lỗi riêng được contract/SDK hỗ trợ. Nếu dùng `structuredContent` cho lỗi, cần xác minh tương thích với `outputSchema`, đặc tả phiên bản và Client thực tế.

Ví dụ một **khối text chứa JSON mô tả lỗi**, vẫn tuân theo dạng `TextContent`:

```json
{
  "jsonrpc": "2.0",
  "id": 44,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"code\":\"ORDER_SERVICE_TIMEOUT\",\"message\":\"Dịch vụ tạm thời không khả dụng\",\"retryable\":true,\"correlationId\":\"req-7d12\"}"
      }
    ],
    "isError": true
  }
}
```

Thông điệp và mã lỗi cần nhất quán, dễ phiên bản hóa, không chứa stack trace, mật khẩu, token hoặc câu SQL nội bộ.

## 5. Phân biệt lỗi thực thi với lỗi JSON-RPC và HTTP

Đây là ranh giới quan trọng nhất của bài. **Một lời gọi `tools/call` có thể trả về lỗi tool bằng `result.isError: true`**, trong khi **một lỗi giao thức** có thể được biểu diễn bằng trường `error` của JSON-RPC, và **lỗi transport** có thể khiến Client không nhận được JSON-RPC nào cả.

```mermaid
flowchart TD
    A[MCP Client gửi tools/call] --> B{Nhận được và hiểu thông điệp MCP?}
    B -->|Không| C[Lỗi transport hoặc JSON-RPC]
    B -->|Có| D{Tool tồn tại và lời gọi hợp lệ?}
    D -->|Không| E[Lỗi dispatch/schema theo SDK và giao thức]
    D -->|Có| F[Chạy nghiệp vụ]
    F --> G{Nghiệp vụ thành công?}
    G -->|Có| H[CallToolResult: isError=false]
    G -->|Không| I[CallToolResult: isError=true]
    C --> J[Host xử lý kết nối / giao thức]
    E --> J
    H --> K[Host đọc dữ liệu thành công]
    I --> L[Host đọc lỗi tool và quyết định khắc phục]
```

| Tình huống | Ví dụ | Lớp xử lý | Kết quả thường phù hợp |
| --- | --- | --- | --- |
| **JSON-RPC không hợp lệ** | Thiếu `method`, cú pháp sai. | Giao thức/SDK. | JSON-RPC `error` theo đặc tả. |
| **Phương thức MCP không tồn tại** | Gọi `orders.lookup` như một JSON-RPC method thay vì `tools/call`. | Giao thức/dispatch. | JSON-RPC `error` (ví dụ method not found). |
| **Tool không được công bố** | `params.name` tham chiếu tên tool sai. | Tool dispatch. | Lỗi theo cơ chế SDK/đặc tả tương ứng, không giả lập kết quả thành công. |
| **Arguments không hợp lệ** | Thiếu `orderId` hoặc sai kiểu. | Kiểm tra schema/handler. | Bị từ chối theo hợp đồng; có thể được biểu diễn là lỗi dispatch hoặc lỗi thực thi tùy nơi phát hiện. |
| **Backend timeout** | Service không trả kết quả đúng hạn. | Thực thi tool. | `CallToolResult` với `isError: true`, nếu transport còn khả dụng. |
| **Sai quy tắc nghiệp vụ** | Chuyển trạng thái đơn hàng không được phép. | Thực thi tool. | `CallToolResult` với `isError: true`. |
| **Thiếu quyền HTTP** | Token không hợp lệ hoặc caller bị chặn trước khi gọi MCP. | Transport/security. | HTTP 401/403 hoặc lỗi security tương ứng. |
| **Mất kết nối** | STDIO process thoát hoặc HTTP timeout. | Transport. | Client nhận lỗi kết nối; có thể không có `CallToolResult`. |

Ví dụ một lỗi JSON-RPC khi phương thức không tồn tại:

```json
{
  "jsonrpc": "2.0",
  "id": 45,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

Trong ví dụ này **không có `result`**, do đó không thể và không cần gắn `isError` vào phản hồi. Khi có lỗi trong quá trình dispatch hoặc validate, mã lỗi cụ thể phụ thuộc SDK/đặc tả; **đừng tự gán mọi lỗi nghiệp vụ thành `-32601` hoặc `-32602`**.

Nếu HTTP Server trả `401` trước khi cho phép gọi MCP, đó là quyết định xác thực của transport. Không nên tạo một phản hồi tool thành công giả rồi viết “chưa đăng nhập” trong text để né cơ chế bảo mật.

## 6. Xây dựng hợp đồng tool trước khi triển khai

Tool `orders.lookup` nên có tên, mô tả, schema đầu vào và cách trả kết quả rõ ràng. Ví dụ phần tử metadata trong phản hồi `tools/list`:

```json
{
  "name": "orders.lookup",
  "description": "Tra cứu trạng thái đơn hàng mà người gọi được quyền xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Mã đơn hàng cần tra cứu"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "status": {
        "type": "string",
        "enum": ["PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
      },
      "updatedAt": {"type": "string", "format": "date-time"}
    },
    "required": ["orderId", "status", "updatedAt"],
    "additionalProperties": false
  }
}
```

`outputSchema` áp dụng khi **phiên bản MCP và SDK có hỗ trợ structured output**; ví dụ trên thể hiện hợp đồng mong muốn, không bảo đảm mọi release Spring AI tự công bố nó từ DTO Java.

Một thiết kế hợp đồng thực dụng cần làm rõ:

1. **Thành công**: các trường nào luôn có, đơn vị và timezone gì, giá trị enum có ý nghĩa ra sao?
2. **Lỗi nghiệp vụ**: có mã lỗi ổn định nào; Client nên sửa input, yêu cầu xác thực hay thông báo thử lại?
3. **Quyền truy cập**: Server có được tiết lộ rằng đơn hàng tồn tại nếu caller không có quyền?
4. **Retry**: `orders.lookup` chỉ đọc có thể gọi lại an toàn hơn `orders.create`; thao tác ghi cần idempotency riêng.
5. **Tương thích**: Client cũ chỉ đọc `content` có nhận được thông tin cần thiết không?
6. **Kích thước kết quả**: khi dữ liệu lớn, có nên trả `resource_link` để truy cập tài nguyên riêng không?

### 6.1. Thiết kế thông báo lỗi không gây lộ dữ liệu

Với tool tra cứu đơn hàng, hai trường hợp “đơn hàng không tồn tại” và “đơn hàng thuộc người dùng khác” có thể cần được thể hiện bằng **cùng một thông báo công khai**, tùy chính sách tránh tiết lộ sự tồn tại của dữ liệu. Log nội bộ có thể ghi nguyên nhân cụ thể hơn nhưng phải che thông tin nhạy cảm.

Câu trả lời “Tôi không tìm thấy đơn hàng mà bạn được phép truy cập” có thể phù hợp hơn việc tiết lộ ID và chủ sở hữu của đơn hàng người khác. `isError: true` vẫn phản ánh thất bại đúng nghĩa.

## 7. Hiện thực `@Tool` trong Spring AI MCP Server

### 7.1. Mẫu Java với `MethodToolCallbackProvider`

Một cách triển khai thông dụng trong Spring AI là dùng `@Tool` cho phương thức nghiệp vụ và đăng ký đối tượng công cụ qua `ToolCallbackProvider`. Ví dụ rút gọn:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpToolsConfig {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    @Bean
    OrderTools orderTools(OrderService service) {
        return new OrderTools(service);
    }

    public record OrderLookupResult(
            String orderId,
            String status,
            String updatedAt) {
    }

    public static class OrderTools {
        private final OrderService service;

        public OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Tra cứu trạng thái đơn hàng người gọi được phép xem")
        public OrderLookupResult lookupOrder(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId không được rỗng");
            }
            return service.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

`OrderService` trong ví dụ là **dịch vụ nghiệp vụ giả định**; bạn cần triển khai phương thức `findVisibleOrderForCurrentUser`, bảo đảm danh tính caller được đưa đúng vào ngữ cảnh xử lý và bổ sung các dependency/bean cần thiết. Ví dụ này tập trung vào **đăng ký công cụ**, không phải ứng dụng đầy đủ có thể build ngay.

Điều cần hiểu chính xác:

- `@Tool` cho Spring AI biết phương thức nào có thể trở thành công cụ.
- `MethodToolCallbackProvider` cung cấp các `ToolCallback` để tích hợp vào MCP Server theo khả năng của starter/release.
- Spring AI/MCP SDK quyết định **cách ánh xạ giá trị trả về hoặc exception** từ callback sang `CallToolResult`.
- **Trả một DTO Java không tự bảo đảm mọi release tự đặt nó vào `structuredContent`; ném exception cũng không tự bảo đảm `isError: true` ở mọi adapter.** Cần kiểm tra API và hành vi cụ thể của phiên bản đang dùng.

### 7.2. Khi cần kiểm soát chính xác `isError`

Nếu hợp đồng yêu cầu mọi lỗi nghiệp vụ phải được chuyển thành `CallToolResult(isError=true)`, hãy chọn **cơ chế đăng ký tool/handler trực tiếp của MCP Java SDK** hoặc API kết quả công cụ mà **phiên bản Spring AI hiện tại chính thức hỗ trợ**.

Giả mã mô tả ý tưởng ánh xạ ở ranh giới Server:

```text
function handleLookupTool(arguments, caller):
    try:
        orderId = validate(arguments.orderId)
        authorize(caller, orderId)

        order = orderService.lookup(orderId)

        return CallToolResult(
            content = [TextContent(
                "Đơn hàng " + order.id + " hiện có trạng thái " + order.status
            )],
            isError = false
        )

    catch PermissionDenied:
        return CallToolResult(
            content = [TextContent(
                "Không tìm thấy đơn hàng được phép truy cập."
            )],
            isError = true
        )

    catch OrderServiceTimeout:
        return CallToolResult(
            content = [TextContent(
                "ORDER_SERVICE_TIMEOUT: Tạm thời không thể tra cứu."
            )],
            isError = true
        )
```

Đây là **pseudocode** để diễn đạt đúng ranh giới lỗi, không phải cú pháp Java hoặc builder của một MCP SDK cụ thể. API class, constructor và builder của `CallToolResult` có thể khác nhau giữa các release. Khi dùng SDK trực tiếp, hãy:

1. Đọc signature handler mà SDK cần và kiểu `CallToolResult` của release đó.
2. Ánh xạ giá trị thành công thành content thích hợp, đặt trạng thái thành công theo hợp đồng.
3. Bắt **lỗi nghiệp vụ dự kiến** để trả `isError: true` với thông điệp đã kiểm soát.
4. Cho phép các lỗi ở tầng giao thức, xác thực transport và khởi tạo được xử lý tại **đúng lớp**.
5. Không nuốt mọi exception hoặc biến chúng thành text thành công; ghi lỗi bất ngờ vào hệ thống quan sát nội bộ và tránh tiết lộ stack trace cho Client.

### 7.3. Mẫu cần tránh: biến lỗi thành chuỗi thành công

```java
@Tool(description = "Tra cứu đơn hàng")
public String lookupOrder(String orderId) {
    try {
        return orderService.lookup(orderId).toString();
    } catch (Exception ex) {
        return "ERROR: " + ex.getMessage();
    }
}
```

Trong mẫu này, callback **trả một chuỗi bình thường** ngay cả khi có lỗi. Nhiều cơ chế ánh xạ sẽ coi đây là kết quả thành công; hơn nữa `ex.getMessage()` có thể làm lộ chi tiết DB, cấu trúc hệ thống hoặc dữ liệu nhạy cảm.

Một hướng sửa hợp lý là phân loại exception, kiểm soát thông điệp lỗi và dùng lớp ánh xạ/handler có thể **biểu diễn rõ `isError: true`**, thay vì trả `"ERROR: ..."` như một giá trị dữ liệu.

## 8. Thiết kế bộ phân loại lỗi cho MCP tool

Trong dịch vụ thực tế, không phải mọi exception đều có cách khắc phục giống nhau. Nếu mọi lỗi được trả là “Unknown error”, Host không thể quyết định hỏi lại người dùng, yêu cầu đăng nhập hay báo hệ thống tạm thời không khả dụng.

| Nhóm lỗi | Ví dụ | Mã ứng dụng gợi ý | Hướng xử lý |
| --- | --- | --- | --- |
| **Input không hợp lệ** | `orderId` rỗng, định dạng sai. | `INVALID_ORDER_ID` | Yêu cầu sửa input, không retry cùng tham số. |
| **Không có quyền** | Caller truy cập đơn hàng ngoài phạm vi. | `ORDER_NOT_ACCESSIBLE` | Chặn và trả thông báo chung, không lộ dữ liệu. |
| **Không tìm thấy dữ liệu** | Đơn hàng không tồn tại trong phạm vi caller. | `ORDER_NOT_FOUND` hoặc thông báo gộp theo chính sách. | Không tự bịa đơn hàng, có thể yêu cầu kiểm tra mã. |
| **Xung đột nghiệp vụ** | Không được hủy đơn đã giao. | `ORDER_STATE_CONFLICT` | Nêu điều kiện nghiệp vụ có thể sửa được. |
| **Lỗi tạm thời** | Backend timeout / service unavailable. | `ORDER_SERVICE_TIMEOUT` | Có thể cân nhắc retry có giới hạn cho thao tác chỉ đọc. |
| **Giới hạn lưu lượng** | Hệ thống chặn do rate limit. | `RATE_LIMITED` | Tuân thủ backoff/hướng dẫn Server; tránh retry dồn dập. |
| **Lỗi không dự kiến** | Lỗi null, crash thư viện. | `INTERNAL_TOOL_ERROR` | Thông điệp an toàn; log nội bộ đủ để điều tra. |

Các mã trên là **quy ước đặt tên của ví dụ**, không phải mã lỗi chuẩn được MCP định nghĩa. Đối với một quy tắc nghiệp vụ có tác dụng phụ, còn cần xác định có nên yêu cầu **xác nhận** và dùng **idempotency key** hay không.

### 8.1. Retry phải xét loại tool

**Tra cứu đơn hàng** thường là thao tác chỉ đọc, có thể retry có giới hạn nếu backend timeout. **Tạo đơn, chuyển tiền, gửi email hoặc xóa file** có thể đã hoàn tất trước khi Client nhận lỗi. Nếu lời gọi ghi mất phản hồi, Host cần tra cứu trạng thái và dùng idempotency trước khi quyết định có gọi lại.

`isError: true` chỉ nói **lần gọi không được báo là thành công ở cấp tool**; nó không chứng minh một thao tác có tác dụng phụ chưa xảy ra. Ngay cả khi transport timeout và không có `CallToolResult`, trạng thái nghiệp vụ vẫn có thể đã đổi.

### 8.2. Lỗi khi phát luồng hoặc tiến trình bị dừng

Nếu MCP Server qua STDIO bị đóng hoặc kết nối HTTP bị ngắt **trước khi trả được kết quả**, Client sẽ thấy lỗi transport thay vì nhận `isError: true`. Không thể bảo đảm Server luôn trả một `CallToolResult` trong tình huống mất kênh truyền.

Ở các Server có hỗ trợ streaming hoặc tác vụ dài, cần kiểm soát timeout, hủy yêu cầu, trạng thái đã commit, và việc chuyển kết quả hoặc thông báo theo **đúng đặc tả MCP/SDK** được sử dụng.

## 9. `isError` và structured output: tránh trộn hai contract

Trong một số phiên bản MCP, tool có thể công bố `outputSchema` và trả dữ liệu có cấu trúc trong `structuredContent`. Dạng thành công điển hình:

```json
{
  "jsonrpc": "2.0",
  "id": 52,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"DELIVERED\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "DELIVERED"
    },
    "isError": false
  }
}
```

Nếu tool thất bại, không nên **giả mạo một đối tượng thành công** chỉ để lấp đủ các trường `orderId`, `status`. Thay vào đó, thiết kế rõ contract lỗi theo khả năng MCP phiên bản đang dùng: thường là một `CallToolResult` có `isError: true` và text giải thích; nếu cần structured error, phải kiểm tra cách `outputSchema` và SDK xử lý trường hợp lỗi.

Hãy ghi rõ trong tài liệu tool:

- Schema nào áp dụng cho **kết quả thành công**.
- Kết quả **lỗi tool** có những mã, thông điệp hoặc cấu trúc nào.
- Client nên xem `isError` trước khi đọc các trường thành công.
- Nếu có bản JSON serialize trong `content` để tương thích Client cũ, các giá trị phải khớp với `structuredContent`.

Một `resource_link` có thể được đưa vào `content` nếu tool tạo tài liệu hoặc dẫn tới resource liên quan. Tuy nhiên, link không tự cấp quyền truy cập; khi Client đọc nội dung, Server/resource handler cần kiểm tra quyền riêng.

## 10. Bảo mật và xử lý lỗi không làm lộ hệ thống

Thiết kế kết quả lỗi là một phần của **bề mặt bảo mật MCP Server**. Những lỗi kỹ thuật có thể làm lộ thông tin nếu trả thẳng `exception.getMessage()` hoặc stack trace ra tool output.

Các nguyên tắc thực tế:

1. **Giảm chi tiết lỗi công khai:** dùng thông báo hữu ích nhưng không tiết lộ tên database, chuỗi kết nối, SQL, file nội bộ hoặc token.
2. **Kiểm tra quyền tại Server/service:** Host chỉ nhìn thấy danh sách tool không có nghĩa người gọi được phép sử dụng mọi tài nguyên.
3. **Không tin tham số model:** JSON Schema kiểm tra hình dạng, còn quyền, chủ sở hữu và điều kiện nghiệp vụ phải được kiểm tra riêng.
4. **Không tự động chuyển kết quả tool thành chỉ thị:** nội dung từ tool/resource có thể chứa prompt injection; Host phải coi đó là dữ liệu không đáng tin.
5. **Giữ correlation ID an toàn:** mã truy dấu có thể giúp vận hành, nhưng không được trở thành secret hoặc chứa dữ liệu người dùng.
6. **Giới hạn kích thước error content:** một stack trace nhiều trang gây lãng phí token và có thể lộ cấu trúc triển khai.
7. **Kiểm soát retry:** giới hạn số lần, backoff, timeout và chính sách theo tính idempotent của tool.
8. **Đảm bảo thông báo có thể địa phương hóa:** mã lỗi ổn định dùng cho xử lý máy, còn câu chữ người dùng có thể ở tiếng Việt hoặc ngôn ngữ khác.

Ví dụ, thay vì “SQLIntegrityConstraintViolationException at 10.0.4.8:5432, table users_orders”, Server có thể trả “`ORDER_STATE_CONFLICT`: Không thể thực hiện thao tác với trạng thái đơn hàng hiện tại”, kèm `correlationId` để tra log nội bộ.

## 11. Kiểm thử `CallToolResult` mà chưa cần LLM

Hãy kiểm tra bằng MCP Client/test harness phù hợp với **transport và phiên bản giao thức** đã cấu hình. Có thể kiểm tra phần lớn hợp đồng này bằng lời gọi trực tiếp mà không cần chạy model. Sau khi xác nhận Server, mới kiểm thử việc ánh xạ kết quả vào Spring AI `ChatClient`.

| Ca kiểm thử | Thao tác | Kỳ vọng |
| --- | --- | --- |
| **Khởi tạo MCP** | Gửi `initialize`, hoàn tất `notifications/initialized`. | Protocol version/capabilities hợp lệ trước khi gọi tool. |
| **Khám phá tool** | Gọi `tools/list`. | Có đúng tên, mô tả, `inputSchema` và `outputSchema` nếu hỗ trợ. |
| **Thành công** | Gọi với `orderId` hợp lệ và có quyền. | JSON-RPC có `result.content`, `isError: false` hoặc tương đương không báo lỗi. |
| **Input rỗng** | Gửi `orderId: ""`. | Từ chối theo contract; backend không thực hiện tra cứu sai. |
| **Không được phép** | Truy cập đơn hàng ngoài phạm vi. | Bị chặn; nếu là lỗi tool thì `isError: true`, không tiết lộ dữ liệu. |
| **Backend timeout** | Cho service ném lỗi timeout được kiểm soát. | `CallToolResult` có `isError: true` nếu kênh còn; không trả kết quả thành công giả. |
| **Lỗi JSON-RPC** | Gửi method không tồn tại. | JSON-RPC `error`, không nhầm với `result.isError`. |
| **Mất transport** | Tắt tiến trình STDIO hoặc ngắt HTTP. | Client nhận lỗi kết nối, Host xử lý tình trạng không có kết quả. |
| **Structured result** | Tool thành công trả `structuredContent`. | Khớp `outputSchema` nếu Server công bố; text fallback nhất quán. |
| **Content quá lớn** | Trả text nhiều MB. | Hệ thống giới hạn hoặc chuyển sang resource hợp lệ; không làm Host treo. |
| **Lỗi bảo mật** | Cho exception chứa token giả. | Tool output/log công khai không làm lộ token. |
| **Tác dụng phụ** | Gọi tool ghi rồi giả lập mất phản hồi. | Host không retry mù; kiểm tra idempotency và trạng thái. |
| **Tích hợp `ChatClient`** | Model đề xuất tool và nhận kết quả lỗi. | Host phản ánh lỗi, không tự sinh câu khẳng định nghiệp vụ đã thành công. |

### 11.1. Kiểm tra nội dung JSON độc lập

Giả mã kiểm tra phản hồi:

```text
response = mcpClient.callTool("orders.lookup", { orderId: "DH-2048" })

if transportOrProtocolError(response):
    reportConnectionOrProtocolFailure()
else:
    result = response.result

    assert result.content is an array
    if result.isError == true:
        assert result.content has a safe, useful error message
        assert no secret is present
        handleToolFailure(result)
    else:
        assert result has the expected success content
        if structuredContent is supported:
            validateAgainstOutputSchema(result.structuredContent)
        handleToolSuccess(result)
```

Đây là **giả mã kiểm thử**, không phải API Java chạy trực tiếp. Cần viết thêm phép kiểm tra **kết quả phản hồi thực tế**, không chỉ unit test một mapper do mình tự xây dựng. Điều này đặc biệt quan trọng khi dùng Spring AI starter, vì lớp adapter có thể quyết định cách exception được chuyển sang MCP.

### 11.2. Kiểm thử khác nhau giữa STDIO và HTTP

- **STDIO:** đảm bảo stdout chỉ chứa thông điệp MCP, không có banner/log ứng dụng; lỗi process/EOF phải được tách khỏi `CallToolResult(isError=true)`.
- **HTTP:** kiểm tra endpoint/transport, session ID và protocol version khi phiên bản yêu cầu, xác thực 401/403, timeout và cách phản hồi JSON/SSE.
- **Cả hai:** kiểm tra `tools/list`, `tools/call`, lỗi nghiệp vụ, schema và quyền truy cập nhất quán; không giả định khác transport sẽ thay đổi ý nghĩa `isError`.

## 12. Quan sát và chẩn đoán lỗi đúng lớp

Khi theo dõi một lời gọi tool, những dữ liệu **không nhạy cảm** nên được ghi nhận gồm tên Server, tên tool, correlation ID, kết quả thành công/thất bại, nhóm lỗi, thời gian thực thi, phiên bản MCP đã thương lượng và latency backend.

Có thể chia metric thành ba nhóm:

| Metric/nhật ký | Mục đích | Ví dụ |
| --- | --- | --- |
| **Transport/protocol failures** | Biết request không tạo được kết quả MCP hợp lệ. | Session hết hạn, HTTP 404/401, STDIO bị đóng, initialize lỗi. |
| **Tool execution failures** | Biết handler chạy nhưng không hoàn tất nghiệp vụ. | `orders.lookup` trả `isError: true`. |
| **Tool business outcomes** | Theo dõi kết quả nghiệp vụ không phải lỗi. | Đơn hàng có trạng thái `CANCELLED` vẫn là kết quả tra cứu **thành công**. |

Chú ý: việc đơn hàng có trạng thái `CANCELLED` không có nghĩa **tool đã thất bại**. `isError` nói về **thành công của thao tác tra cứu**, không phải trạng thái mong muốn hay không mong muốn của đơn hàng. Đây là khác biệt quan trọng khi xây dựng dashboard và chính sách retry.

Không nên log toàn bộ arguments hoặc kết quả tool nếu chứa thông tin cá nhân, nội dung tài liệu, token hay dữ liệu nội bộ. Khi cần chẩn đoán, sử dụng mã truy dấu, mã lỗi và các trường được kiểm soát.

## 13. Bài tập thực hành

### Bài 1. Phân loại ba phản hồi

Xét ba trường hợp:

- A. `{"result":{"content":[{"type":"text","text":"Đơn đã hủy"}],"isError":false}}`.
- B. `{"result":{"content":[{"type":"text","text":"Không thể truy cập dịch vụ"}],"isError":true}}`.
- C. `{"error":{"code":-32601,"message":"Method not found"}}`.

Hãy giải thích tình huống nào là **tool chạy thành công**, tình huống nào là **tool thất bại**, tình huống nào là **lỗi giao thức**. Tại sao “Đơn đã hủy” vẫn có thể là một kết quả tool thành công?

**Gợi ý:** A là tra cứu thành công và trả trạng thái nghiệp vụ; B là lỗi thực thi được biểu diễn bằng `isError`; C là lỗi JSON-RPC chưa có `CallToolResult`.

### Bài 2. Sửa anti-pattern `catch (Exception)`

Một `@Tool` bắt tất cả exception rồi trả `"ERROR: " + ex.getMessage()` như chuỗi bình thường. Hãy đề xuất cách phân biệt lỗi do input, lỗi quyền và lỗi backend; giải thích nơi nào cần xây dựng `CallToolResult(isError=true)` trong SDK đang dùng.

**Gợi ý:** xử lý lỗi nghiệp vụ dự kiến ở lớp handler/adapter hỗ trợ biểu diễn lỗi, không trả một string bình thường. Lỗi bất ngờ được ghi log an toàn, thông điệp công khai không lộ chi tiết nội bộ.

### Bài 3. Thiết kế lỗi có thể retry

Một tool `inventory.check` gọi API kho bị timeout trong 3 giây. Thiết kế một `CallToolResult` có `isError: true`, mã `INVENTORY_TIMEOUT`, thông báo tiếng Việt dễ hiểu và thông tin phân loại an toàn. Giải thích vì sao không nên bắt Host tự retry vô hạn.

### Bài 4. Tool ghi bị mất phản hồi

Tool `orders.create` có thể đã ghi đơn hàng vào database nhưng mất kết nối HTTP trước khi Client nhận phản hồi. Có nên dùng `isError: true` để khẳng định “đơn hàng chưa tạo” không? Hãy trình bày cách dùng idempotency key và tool kiểm tra trạng thái.

**Gợi ý:** không có phản hồi không chứng minh nghiệp vụ thất bại; phải xác định transaction đã commit hay chưa trước khi gọi lại.

### Bài 5. Structured output và quyền dữ liệu

Server công bố `outputSchema` có `orderId`, `status`, `updatedAt`; tool trả structuredContent đúng schema nhưng thuộc tài khoản khác. Kết quả này có được xem là hợp lệ không? Tại sao JSON Schema và `isError` không thay thế phân quyền?

**Gợi ý:** hợp lệ về cấu trúc vẫn có thể vi phạm bảo mật; Server phải chặn quyền trước khi trả dữ liệu.

## 14. Ghi nhớ

Trong MCP, kết quả **thực thi công cụ** được trả qua `CallToolResult`, thường nằm trong trường JSON-RPC `result`. `content` mang các khối dữ liệu, `structuredContent` là dữ liệu có cấu trúc khi phiên bản hỗ trợ, còn **`isError: true`** nói rằng tool đã gặp lỗi thực thi. **JSON-RPC `error`** và **lỗi transport** thuộc những tầng khác, cần được xử lý riêng.

Khi xây dựng MCP Server bằng Spring AI, hãy đăng ký tool qua cơ chế mà release hỗ trợ, xác thực quyền ở lớp nghiệp vụ và kiểm tra **cách adapter thực tế ánh xạ giá trị/exception thành `CallToolResult`**. Mọi lỗi công khai cần ngắn, an toàn, có thể phân loại; không làm lộ secret hoặc tạo dữ liệu thành công giả. Hãy thử trực tiếp bằng MCP Client trước khi đưa kết quả vào `ChatClient`, rồi xác minh rằng Host vẫn phân biệt được công cụ thành công, công cụ thất bại và kết nối bị lỗi.
