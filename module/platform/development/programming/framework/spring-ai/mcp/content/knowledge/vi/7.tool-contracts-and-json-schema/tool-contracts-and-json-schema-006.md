# Thiết kế nội dung kết quả văn bản, dữ liệu có cấu trúc và resource link

## 1. Bài toán: một công cụ, nhiều cách trả kết quả

Trong module **SPRING_AI_MCP**, Model Context Protocol (MCP) giúp ứng dụng AI truy cập **công cụ (tools)**, **tài nguyên (resources)** và **mẫu lời nhắc (prompts)** thông qua hợp đồng giao thức thống nhất. Spring AI có thể công bố tool ở MCP Server hoặc chuyển tool từ MCP Client thành `ToolCallback` để một `ChatClient` sử dụng trong hội thoại.

Tuy nhiên, thiết kế tool tốt không dừng ở việc đặt tên và xác định tham số. **Kết quả trả về** cũng phải được thiết kế để Client, Host và mô hình AI dùng đúng mục đích. Cùng một yêu cầu “Đơn hàng DH-2048 hiện thế nào?” có thể cần ba loại kết quả khác nhau:

- **Văn bản (`text`)**: mô tả ngắn cho người dùng, ví dụ “Đơn hàng đang giao, cập nhật lúc 15:30”.
- **Dữ liệu có cấu trúc (`structuredContent`)**: các trường xác định như `orderId`, `status`, `updatedAt`, thích hợp cho kiểm tra schema, xử lý nghiệp vụ và hiển thị giao diện.
- **Liên kết tài nguyên (`resource_link`)**: URI trỏ tới hóa đơn hoặc báo cáo lớn có thể được truy cập qua luồng đọc tài nguyên phù hợp, tránh nhồi toàn bộ dữ liệu vào kết quả tool.

Ví dụ, ChatClient cần một mô tả dễ hiểu, còn hệ thống theo dõi vận chuyển cần mã trạng thái ổn định để quyết định có gửi thông báo hay không. Nếu Server chỉ trả câu văn mơ hồ, ứng dụng buộc phải “đoán” trường dữ liệu. Nếu Server nhét cả file PDF dài vào một chuỗi, mô hình có thể tốn rất nhiều token và Host khó kiểm soát phạm vi dữ liệu.

Bài thuộc phần **Thiết kế hợp đồng công cụ và JSON Schema** này hướng dẫn chọn kiểu nội dung kết quả, khai báo `outputSchema`, xử lý liên kết tài nguyên, phân biệt lỗi tool với lỗi giao thức và kiểm thử hợp đồng khi tích hợp Spring AI.

## 2. Hiểu chính xác ba tầng của một kết quả MCP

Trong luồng gọi tool thông thường:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant M as AI model
    participant C as MCP Client
    participant S as MCP Server
    participant D as Dịch vụ đơn hàng
    U->>H: Trạng thái DH-2048 và hóa đơn?
    H->>M: Câu hỏi + mô tả tools được phép
    M-->>H: Đề xuất gọi orders.lookup
    H->>C: ToolCallback với arguments
    C->>S: JSON-RPC tools/call
    S->>D: Kiểm tra quyền và tra cứu
    D-->>S: Trạng thái + URI hóa đơn
    S-->>C: CallToolResult
    Note over S,C: content[text, resource_link] + structuredContent
    C-->>H: Kết quả tool được ánh xạ
    H->>M: Ngữ cảnh kết quả phù hợp
    M-->>H: Câu trả lời
    H-->>U: Trạng thái và chỉ dẫn truy cập hóa đơn
```

Tại phía MCP Server, một **kết quả của `tools/call`** thường có dạng `CallToolResult`. Cần tách rõ:

| Tầng | Thành phần | Chức năng |
| --- | --- | --- |
| **Vỏ giao thức** | JSON-RPC `jsonrpc`, `id`, `result` hoặc `error`. | Ghép phản hồi với yêu cầu và báo lỗi ở mức phương thức/giao thức. |
| **Nội dung của kết quả tool** | `result.content` là mảng các khối nội dung. | Chứa văn bản, liên kết tài nguyên và các dạng nội dung khác mà MCP hỗ trợ. |
| **Dữ liệu kết quả có cấu trúc** | `result.structuredContent` khi phiên bản/SDK hỗ trợ. | Chứa **đối tượng JSON** máy có thể xử lý trực tiếp, có thể được ràng buộc bởi `outputSchema`. |
| **Trạng thái thực thi tool** | `result.isError` nếu có. | Cho biết công cụ đã gặp lỗi thực thi mà Host/model cần nhận biết. |

**Không đồng nhất `content` và `structuredContent`.** `content` là **mảng khối nội dung** có các `type` khác nhau; `structuredContent` là **đối tượng JSON ở cấp kết quả**. Một Server có thể cung cấp cả hai, nhưng Client cũ và Client mới có thể khai thác chúng khác nhau.

Ngoài `text`, giao thức còn có thể mang **image**, **audio** hoặc **embedded resource** tùy phiên bản và khả năng SDK. Bài này tập trung ba lựa chọn đáp ứng nhu cầu phổ biến nhất của tool doanh nghiệp: văn bản, dữ liệu có cấu trúc và resource link.

## 3. Dữ liệu đầu vào và đầu ra là hai hợp đồng riêng

Khi Server công bố tool qua `tools/list`, tool thường có `name`, `description`, `inputSchema`; các phiên bản MCP hỗ trợ structured output còn có thể công bố `outputSchema`.

- **`inputSchema`** kiểm tra **arguments Client gửi vào** `tools/call`.
- **`outputSchema`** mô tả **đối tượng kết quả có cấu trúc** Server công bố sau khi thực thi.
- **`content`** mang các khối nội dung giúp Client/Host/model đọc được phần kết quả phù hợp; một `outputSchema` không có nghĩa mọi khối text phải tự khớp schema đó.
- **`isError`** phân biệt lỗi thực thi của tool với kết quả thành công; hợp đồng lỗi cần được thiết kế riêng.

Ví dụ tool tra cứu đơn hàng có tham số bắt buộc `orderId` và đầu ra là trạng thái, thời điểm cập nhật, cờ có hóa đơn:

```json
{
  "name": "orders.lookup",
  "description": "Tra cứu đơn hàng mà người gọi được phép xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Mã đơn hàng"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string"
      },
      "status": {
        "type": "string",
        "enum": ["PENDING", "IN_TRANSIT", "DELIVERED", "CANCELLED"]
      },
      "updatedAt": {
        "type": "string",
        "format": "date-time"
      },
      "hasInvoice": {
        "type": "boolean"
      }
    },
    "required": ["orderId", "status", "updatedAt", "hasInvoice"],
    "additionalProperties": false
  }
}
```

Đây là **phần tử tool minh họa** trong danh sách `tools/list`, không phải toàn bộ phản hồi JSON-RPC. `outputSchema` cần được SDK Server công bố theo phiên bản MCP có hỗ trợ nó. Nếu dự án dùng phiên bản cũ, phải kiểm tra khả năng này trước khi dựa vào nó.

**JSON Schema xác nhận hình dạng, không chứng minh dữ liệu đúng sự thật.** Ví dụ `updatedAt` đúng định dạng thời gian vẫn có thể chứa giá trị không tương ứng với đơn hàng; `orderId` hợp lệ vẫn có thể thuộc người dùng khác. Server phải xác thực, phân quyền và kiểm tra quy tắc nghiệp vụ độc lập.

## 4. Kết quả văn bản: khi nào `type: "text"` là phù hợp?

Một khối văn bản MCP thường được biểu diễn như sau:

```json
{
  "type": "text",
  "text": "Đơn hàng DH-2048 đang được giao. Cập nhật lúc 15:30."
}
```

Nó có thể xuất hiện bên trong `result.content` của một phản hồi `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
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

Văn bản phù hợp khi:

1. Kết quả chủ yếu để **model đọc, tóm tắt hoặc diễn đạt** cho người dùng.
2. Nội dung ngắn, không đòi hỏi hệ thống khác phải parse từng trường.
3. Thông tin vốn là văn bản, chẳng hạn đoạn giải thích, tóm tắt hoặc lưu ý.
4. Cần tương thích với một số MCP Client chỉ hiển thị phần `content`.

Nhưng văn bản sẽ trở thành hợp đồng yếu khi công cụ trả về các giá trị máy cần phân biệt. Ví dụ `"Đang giao"`, `"On the way"` và `"IN_TRANSIT"` có thể cùng chỉ một trạng thái nhưng không bảo đảm logic tự động hoạt động ổn định. Trong trường hợp đó, hãy bổ sung **structuredContent** với enum mã trạng thái rõ ràng.

### 4.1. Viết văn bản có ích cho người đọc

Một khối text tốt nên nêu ngắn gọn kết quả quan trọng, đơn vị, múi giờ khi cần và các hạn chế đáng chú ý. Tránh các chuỗi quá dài, dữ liệu nhị phân được nhúng, log debug, stack trace và thông tin nhạy cảm.

Ví dụ kém:

```text
OK DH-2048 1 1732800000 0
```

Ví dụ dễ hiểu hơn:

```text
Đơn hàng DH-2048 hiện đang giao (IN_TRANSIT), cập nhật
2026-11-28T08:30:00Z. Có hóa đơn để xem sau khi được cấp quyền.
```

Tuy vậy, nếu cần dùng dữ liệu cho chương trình, **đừng parse câu văn này để lấy trạng thái**; hãy dùng `structuredContent` khi được hỗ trợ.

## 5. `structuredContent`: đầu ra cho ứng dụng xử lý bằng máy

Khi phiên bản MCP hỗ trợ, `structuredContent` cho phép kết quả tool chứa **đối tượng JSON** nhất quán với `outputSchema` đã công bố.

Ví dụ phần kết quả của lời gọi tra cứu:

```json
{
  "structuredContent": {
    "orderId": "DH-2048",
    "status": "IN_TRANSIT",
    "updatedAt": "2026-11-28T08:30:00Z",
    "hasInvoice": true
  },
  "isError": false
}
```

Các trường này mang ý nghĩa nghiệp vụ cụ thể: `status` có tập giá trị kiểm soát; `updatedAt` dùng định dạng thời gian có múi giờ; `hasInvoice` là boolean, không phải chuỗi `"true"`.

Ưu điểm:

- UI có thể hiển thị trạng thái theo mã mà không cần mô hình AI tự suy diễn.
- Ứng dụng có thể kiểm tra `outputSchema` để phát hiện Server trả dữ liệu sai hợp đồng.
- Backend có thể viết quy tắc rõ ràng, ví dụ `status === "DELIVERED"`.
- Khi nhiều Client sử dụng cùng Server, schema giúp kiểm soát khả năng tương thích.

**Giới hạn:** `structuredContent` chỉ giải quyết hình dạng dữ liệu. Nó không tự đảm bảo chống truy cập trái phép, làm sạch prompt injection, tính đúng của nội dung hoặc khả năng thực hiện lại công cụ.

### 5.1. Kết hợp `structuredContent` với `content` để tương thích

Để tương thích với Client chỉ hiểu `content`, đối với các tool trả structured output, đặc tả MCP khuyến nghị **cũng trả bản JSON được serialize trong khối `TextContent`**.

Một `CallToolResult` thành công có thể vừa có dữ liệu cấu trúc, vừa có văn bản tương ứng:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\",\"hasInvoice\":true}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z",
      "hasInvoice": true
    },
    "isError": false
  }
}
```

Ở ví dụ này, **`content[0].text` là một chuỗi chứa JSON**, còn **`structuredContent` là đối tượng JSON thật**. Hai giá trị cần nhất quán. Nếu bản text nói `DELIVERED` còn structuredContent nói `IN_TRANSIT`, Host không thể biết giá trị nào đáng tin; đây là **lỗi hợp đồng** cần sửa tại Server.

Không cần phải nhét toàn bộ `resource_link` hoặc nội dung tài liệu vào chuỗi JSON đó. Nếu ứng dụng cũng trả resource link, hãy phân tách metadata liên kết và nội dung dữ liệu máy theo hợp đồng rõ ràng.

### 5.2. Những điều cần cẩn trọng khi khai báo `outputSchema`

| Thành phần schema | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| `type` | `object`, `string`, `number`, `boolean`, `array` | Loại JSON có được giữ nhất quán khi serialize không? |
| `required` | `["orderId", "status"]` | Nếu thiếu trường, Client có phải từ chối kết quả không? |
| `enum` | `["PENDING", "IN_TRANSIT"]` | Giá trị có ổn định qua các phiên bản không? |
| `format` | `date-time` | Dữ liệu dùng UTC/offset nào và validator thực tế có kiểm tra format không? |
| `additionalProperties` | `false` | Thêm một trường mới có làm hỏng Client cũ không? |
| `items` | Schema một phần tử của mảng | Danh sách nhiều phần tử có cùng cấu trúc không? |
| `minimum`, `maximum` | Giới hạn số lượng, tiền tệ | Có dùng đúng đơn vị và kiểu dữ liệu không? |
| `description` | Diễn giải ý nghĩa trường | Tên trường có đủ rõ cho người sử dụng hợp đồng không? |

Nếu Server khai báo `additionalProperties: false`, việc thêm trường vào `structuredContent` có thể gây lỗi validation cho Client tuân thủ schema cũ. Nếu muốn phát triển hợp đồng linh hoạt, cần có chính sách versioning và thử nghiệm với các Client thực tế.

Một số validator JSON Schema xem `format` là thông tin bổ sung trừ khi chế độ kiểm tra format được bật. Vì vậy Server vẫn cần tự đảm bảo định dạng thời gian, đơn vị đo và các ràng buộc nghiệp vụ.

## 6. Resource link: chỉ dẫn tới dữ liệu cần đọc riêng

### 6.1. Resource link là một loại `content`

Một **resource link** cho biết có tài nguyên liên quan tới kết quả tool, thường có `uri`, `name`, metadata `description` hoặc `mimeType` tùy phiên bản MCP.

Ví dụ:

```json
{
  "type": "resource_link",
  "uri": "docs://orders/DH-2048/invoice",
  "name": "Hóa đơn DH-2048",
  "description": "Hóa đơn của đơn hàng cần kiểm tra quyền trước khi đọc",
  "mimeType": "application/pdf"
}
```

Link này có thể được đặt như một phần tử của `result.content`, bên cạnh một khối text. **Nó không phải nội dung PDF** và cũng không phải URL tải xuống được mọi ứng dụng tự động hiểu. URI có thể sử dụng một scheme do Server quy định; Client cần biết cách truy cập tài nguyên thông qua cơ chế được hỗ trợ và **không được tự lấy URI bất kỳ rồi gửi HTTP request ngoài ý muốn**.

### 6.2. Resource link khác embedded resource

| Cách trả dữ liệu | Dạng kết quả | Khi phù hợp | Trade-off |
| --- | --- | --- | --- |
| **TextContent** | `{"type":"text","text":"..."}` | Tóm tắt, giải thích, thông tin ngắn. | Không có schema máy rõ ràng nếu chỉ là văn bản. |
| **Structured content** | `result.structuredContent = { ... }` | Trạng thái, số liệu, dữ liệu phải xử lý chính xác. | Cần hỗ trợ phiên bản/SDK và duy trì schema. |
| **Resource link** | `{"type":"resource_link","uri":"...","name":"..."}` | Tài liệu hoặc dữ liệu lớn, người dùng có thể mở khi cần. | Phải quản lý cách phân giải URI, quyền đọc và lỗi liên kết. |
| **Embedded resource** | `{"type":"resource","resource":{"uri":"...","text":"...","mimeType":"..."}}` hoặc dạng `blob` theo giao thức. | Nội dung tài nguyên cần cung cấp ngay trong kết quả. | Tăng kích thước response và lượng dữ liệu Host phải xử lý. |

**Resource link và embedded resource không đồng nhất.** Embedded resource mang nội dung tài nguyên bên trong response; resource link chỉ mang metadata để Client có thể truy xuất hoặc trình bày đường dẫn hợp lệ theo cách ứng dụng thiết kế.

Đối với các link được trả về từ tool, **không nên giả định chúng luôn xuất hiện trong `resources/list`**. Nếu Server có hỗ trợ `resources/read` cho URI tương ứng, Client có thể gọi phương thức đó theo hợp đồng; nếu không, cần một cơ chế truy xuất đã được công bố và cho phép. Không tự suy ra rằng mọi URI đều có thể đọc bằng `resources/read` hoặc bằng HTTP.

### 6.3. Khi nào nên chuyển từ text/blob sang resource link?

- Kết quả là file PDF, bảng dữ liệu lớn, báo cáo nhiều trang hoặc nguồn có thể tải khi người dùng cần.
- Mô hình chỉ cần **metadata hoặc tóm tắt**, chưa cần đọc toàn bộ nội dung.
- Tài nguyên cần quyền kiểm tra riêng khi truy cập, có chính sách hết hạn hoặc phạm vi theo tenant.
- Có nhu cầu cache, phân trang, quản lý phiên bản tài nguyên hoặc tải theo yêu cầu.

Ví dụ, thay vì trả toàn bộ 50 MB PDF dưới dạng base64 trong `content`, Server có thể trả `resource_link` và một mô tả rõ ràng. Tuy nhiên, Client phải có đường đọc được phép và có thể cần hiển thị thông báo “Không thể mở hóa đơn” khi quyền đã thay đổi hoặc tài nguyên hết hạn.

## 7. Thiết kế một kết quả tổng hợp: text + structuredContent + link

Giả sử tool `orders.lookup` trả trạng thái và tham chiếu đến hóa đơn. Hợp đồng thành công có thể được thiết kế như sau:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-2048\",\"status\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:30:00Z\",\"hasInvoice\":true}"
      },
      {
        "type": "resource_link",
        "uri": "docs://orders/DH-2048/invoice",
        "name": "Hóa đơn DH-2048",
        "mimeType": "application/pdf",
        "description": "Tài liệu hóa đơn, cần có quyền truy cập riêng"
      }
    ],
    "structuredContent": {
      "orderId": "DH-2048",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:30:00Z",
      "hasInvoice": true
    },
    "isError": false
  }
}
```

Đây là JSON-RPC **minh họa cấu trúc kết quả**, chưa phải phản hồi thực tế từ một Spring AI SDK cụ thể. Những yếu tố cần nhất quán:

1. `structuredContent` hợp lệ với `outputSchema` mà Server đã công bố.
2. Bản JSON trong `TextContent` tương thích với giá trị cấu trúc, hỗ trợ các Client chưa đọc `structuredContent`.
3. `resource_link.uri` có định dạng và ý nghĩa rõ, không bị dùng làm access token.
4. `hasInvoice: true` nghĩa là tài nguyên liên quan **có tồn tại theo ngữ nghĩa nghiệp vụ**, không có nghĩa mọi người dùng đều được đọc nó.
5. Server chỉ công bố link nếu chính sách cho phép tiết lộ sự tồn tại của tài liệu; đọc nội dung phải kiểm tra quyền một lần nữa.

### 7.1. Hai đối tượng không nên nhập nhằng

`structuredContent` chứa các giá trị để ứng dụng xử lý, ví dụ **mã trạng thái**. `resource_link` mô tả một tài nguyên có thể được truy cập; nó có thể thuộc content nhưng **không phải** thành phần bắt buộc của output schema. Nếu Host muốn hiển thị một nút “Xem hóa đơn”, hãy chỉ tạo khi nhận đúng link hợp lệ và đã xử lý chính sách truy cập.

### 7.2. Thiết kế khi có nhiều tài liệu

Một lần gọi tool có thể trả nhiều `resource_link` trong `content`. Mỗi link cần tên phân biệt, MIME type và mô tả đủ để người dùng chọn. Nếu danh sách hàng trăm tài liệu, nên xem xét tool phân trang hoặc resource discovery phù hợp thay vì trả một `content` khổng lồ.

Nếu tài nguyên có version, hãy xác định một URI ổn định, một URI theo version hoặc metadata revision rõ ràng. Không nên âm thầm thay nội dung hóa đơn của một link trong khi Client đang hiển thị dữ liệu cũ mà không có quy tắc cache/refresh.

## 8. Làm việc với Spring AI: từ `@Tool` đến MCP result

### 8.1. Trả kiểu dữ liệu Java rõ ràng

Trong Spring AI MCP Server, một công cụ có thể được khai báo bằng `@Tool` và đăng ký qua `ToolCallbackProvider`. Ví dụ Java:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    @Bean
    OrderTools orderTools(OrderService service) {
        return new OrderTools(service);
    }

    record OrderLookupResult(
            String orderId,
            String status,
            String updatedAt,
            boolean hasInvoice) {
    }

    static class OrderTools {
        private final OrderService service;

        OrderTools(OrderService service) {
            this.service = service;
        }

        @Tool(description = "Tra cứu trạng thái đơn hàng người gọi được phép xem")
        public OrderLookupResult lookup(String orderId) {
            return service.lookupVisibleOrder(orderId);
        }
    }
}
```

Đây là ví dụ tổ chức mã, chưa phải ứng dụng hoàn chỉnh: `OrderService` giả định có sẵn và trả `OrderLookupResult` sau khi kiểm tra quyền người gọi. Trong mã Java thực tế, cần điều chỉnh visibility, types và cách lấy identity cho phiên bản Spring AI và runtime đang dùng.

Việc trả `record` hoặc một DTO giúp ứng dụng **kiểm soát cấu trúc dữ liệu ở tầng Java**, nhưng **không bảo đảm** mọi release Spring AI sẽ tự xuất `outputSchema` hoặc đặt DTO vào `structuredContent`. Cách serialize và ánh xạ ToolCallback sang MCP `CallToolResult` phụ thuộc **phiên bản Spring AI/MCP Java SDK**.

Để trả chính xác dạng `structuredContent` và `resource_link` như ví dụ JSON phía trên, cần dùng khả năng xây dựng tool result hoặc MCP Server SDK **được release đó hỗ trợ**. Hãy kiểm tra API `CallToolResult`, kiểu content resource link và tùy chọn structured output của phiên bản thực tế, thay vì tự coi một chuỗi `"resource_link"` là MCP resource link.

### 8.2. Công bố schema và ánh xạ kiểu

Với DTO Java, nên định nghĩa rõ:

| Kiểu nghiệp vụ | JSON mong muốn | Ghi chú |
| --- | --- | --- |
| `String orderId` | `"orderId": "DH-2048"` | Có validation cho mã đơn. |
| `String status` hoặc enum | `"status": "IN_TRANSIT"` | Nếu enum, khai báo tập mã ổn định. |
| `Instant updatedAt` hoặc chuỗi UTC chuẩn | `"updatedAt": "2026-11-28T08:30:00Z"` | Kiểm tra định dạng sau serialize. |
| `boolean hasInvoice` | `"hasInvoice": true` | Không biến thành `"true"`. |
| URI tham chiếu tài nguyên | `content[].type = "resource_link"` | Kiểm tra cách SDK ánh xạ và quyền truy cập. |

Nếu Server sử dụng DTO để trả response và có `outputSchema`, hãy kiểm thử **JSON sau khi serialize**, không chỉ Java type compile được. Một tính năng JSON Schema như `format: date-time` không tự kiểm tra ngữ nghĩa thời gian trong tất cả validator.

### 8.3. Host `ChatClient` có nhìn thấy mọi phần không?

`ChatClient` của Spring AI giao tiếp với mô hình. Khi kết nối MCP Client, các tool đã khám phá có thể được chuyển thành `ToolCallback` và đưa vào vòng tool calling. Tuy nhiên:

- Cách ánh xạ `content`, `structuredContent` và các khối `resource_link` sang kết quả `ToolCallback` **có thể khác theo phiên bản**.
- Không mặc định model sẽ nhận JSON gốc hoặc đầy đủ metadata link nếu adapter chỉ trích xuất văn bản.
- Nếu Host cần kiểm soát việc hiển thị tài liệu hoặc kiểm tra schema, nên giữ một lớp xử lý kết quả có kiểu rõ ràng ở ứng dụng.
- Nếu Client/adapter không hỗ trợ một content type mới, Host phải xử lý hoặc hiển thị thông báo phù hợp; không được âm thầm coi nội dung là đã đọc thành công.

Một sơ đồ xử lý ở Host:

```mermaid
flowchart TD
    A[MCP Client nhận CallToolResult] --> B{Có isError true?}
    B -->|Có| C[Xử lý lỗi tool có kiểm soát]
    B -->|Không| D{structuredContent được hỗ trợ?}
    D -->|Có| E[Kiểm tra outputSchema và xử lý DTO]
    D -->|Không| F[Đọc content text theo chính sách tương thích]
    E --> G[Kiểm tra resource_link riêng]
    F --> G
    G --> H[Chỉ hiển thị/truy cập link đã cho phép]
    H --> I[Đưa thông tin phù hợp vào ChatClient]
```

Mô hình trên là **logic ứng dụng khuyến nghị**, không phải flow nội bộ cố định của mọi Spring AI starter.

## 9. Thiết kế lỗi tool và lỗi JSON-RPC đúng tầng

Một lời gọi tool có thể thất bại vì lý do giao thức hoặc vì logic nghiệp vụ:

| Lỗi | Nơi xảy ra | Cách biểu diễn phù hợp |
| --- | --- | --- |
| JSON-RPC sai cấu trúc, method không tồn tại | Tầng MCP/giao thức. | Trả JSON-RPC `error` theo hợp đồng. |
| Tên tool không tồn tại / request không hợp lệ | MCP Server/cơ chế dispatch. | Trả lỗi phù hợp với hợp đồng giao thức của SDK. |
| Tool được gọi đúng nhưng backend không thể tra cứu | Thực thi tool. | `CallToolResult` có `isError: true` khi được hỗ trợ. |
| Thiếu quyền đọc đơn hàng | Auth/authorization. | Chặn ở lớp transport hoặc nghiệp vụ; tránh tiết lộ dữ liệu. |
| Link hóa đơn không còn tồn tại khi đọc | Lớp đọc resource. | Trả lỗi đọc resource phù hợp; không tự báo công cụ đã tải thành công. |
| Tool trả JSON không khớp `outputSchema` | Hợp đồng kết quả. | Coi là vi phạm contract, sửa Server và xử lý lỗi ở Client. |

Ví dụ kết quả tool bị lỗi vì backend tạm thời không khả dụng:

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể tra cứu trạng thái đơn hàng lúc này. Vui lòng thử lại sau."
      }
    ],
    "isError": true
  }
}
```

**Không nên** trả `isError: false` rồi nhúng thông điệp thất bại mơ hồ trong một trường `status`; Client có thể tưởng kết quả là thành công. Cũng không nên trả `structuredContent` có những trường thành công giả khi thao tác thực chất không hoàn tất.

Đối với lỗi nhạy cảm, ví dụ đơn hàng thuộc người khác, Server nên dùng thông báo không làm lộ dữ liệu hoặc sự tồn tại của đơn hàng trái phép. Mức chi tiết log nội bộ và thông điệp trả cho Client phải được kiểm soát tách biệt.

### 9.1. Kết quả từng phần và thao tác có tác dụng phụ

Nếu tool tạo một báo cáo rồi thất bại khi tạo link, có thể đã tồn tại một job thực sự ở backend. Hợp đồng cần phân biệt `PENDING`, `FAILED`, `COMPLETED` và ID job trong dữ liệu có cấu trúc, hoặc dùng một tool kiểm tra trạng thái riêng. Đừng retry thao tác tạo dữ liệu nếu chưa biết lần trước có thành công hay không. Sử dụng **idempotency key** và kiểm tra trạng thái khi cần.

## 10. An toàn dữ liệu và quyền truy cập khi trả resource link

Tool output là **dữ liệu từ bên ngoài Host** ngay cả khi Server thuộc cùng hệ thống. Lớp giao thức không tự bảo đảm văn bản vô hại hay URI có thể truy cập an toàn.

1. **Phân quyền trước khi trả nội dung:** chỉ đưa những trường và link người gọi được phép biết; tránh tiết lộ mã đơn hàng hoặc đường dẫn nội bộ của tenant khác.
2. **Phân quyền lại khi đọc tài nguyên:** quyền có thể hết hạn giữa `tools/call` và `resources/read`; không dựa duy nhất vào việc Client đang giữ URI.
3. **URI không phải credential:** tránh nhúng Bearer token, API key hoặc session ID vào query string hay đường dẫn link.
4. **Chặn URI nguy hiểm:** Host không tự mở mọi scheme tùy ý như `file:`, `http:` tới IP nội bộ hoặc URI có thể khai thác SSRF. Đặt allowlist, route và chính sách do ứng dụng kiểm soát.
5. **Giới hạn payload:** kiểm soát số lượng link, kích thước khối text, số trường và mức độ chi tiết để tránh tiêu hao token, băng thông hoặc bộ nhớ.
6. **Coi text như dữ liệu không đáng tin:** nội dung từ tài liệu có thể chứa prompt injection; `ChatClient` không nên biến nó thành system instruction.
7. **Che dữ liệu nhạy cảm trong log:** không log hóa đơn, thông tin khách hàng, token hoặc toàn bộ structuredContent khi không cần thiết.
8. **Kiểm tra MIME type thực tế:** giá trị `mimeType` là metadata, không nên là cơ sở duy nhất để kết luận file an toàn hoặc đúng định dạng.

Ví dụ, nếu resource link trỏ tới tài liệu mà người dùng không có quyền xem, Host phải xử lý việc bị từ chối. **Không hiển thị đường link nội bộ như một bảo đảm rằng tài liệu sẽ mở được**.

## 11. Khả năng tương thích và quản lý thay đổi hợp đồng

### 11.1. Giữ ổn định các trường có ý nghĩa nghiệp vụ

Giả sử phiên bản đầu trả:

```json
{
  "orderId": "DH-2048",
  "status": "IN_TRANSIT"
}
```

Sau một lần nâng cấp, Server thêm `deliveryWindow`. Việc thay đổi này có thể **phá vỡ Client cũ** nếu `outputSchema` trước đó đặt `additionalProperties: false` và Client validate nghiêm ngặt. Tương tự, đổi `status` từ chuỗi `"IN_TRANSIT"` sang object `{"code":"IN_TRANSIT"}` là thay đổi không tương thích nếu không có cơ chế versioning.

Khi sửa hợp đồng, cần xem xét đồng thời:

- Thêm/bớt trường bắt buộc, kiểu JSON, enum và định dạng thời gian.
- Thay đổi tên tool, tên field hoặc ý nghĩa của field.
- Thay đổi `outputSchema` có khiến Client cũ từ chối `structuredContent` không.
- Thay đổi content type khiến Client cũ không biết hiển thị `resource_link`.
- Thay đổi URI scheme, chính sách đọc resource và quyền truy cập.
- Thay đổi phiên bản MCP/SDK có hỗ trợ structured result, output schema hoặc loại content mới không.

Với thay đổi lớn, nên cân nhắc tool mới như `orders.lookup_v2`, hợp đồng versioned hoặc cơ chế thương lượng khả năng rõ ràng. Không “lặng lẽ” trả hình dạng khác rồi để model đoán.

### 11.2. Tương thích với Client chỉ đọc text

Khi sử dụng structured output, nên cung cấp bản serialized JSON trong `TextContent` nếu hợp đồng phiên bản khuyến nghị để hỗ trợ các Client chưa khai thác `structuredContent`. Khi Client cũ chỉ đọc văn bản:

1. Nó vẫn có thể nhận được nội dung có ích.
2. Nhưng ứng dụng không nên giả định một đoạn text có thể thay thế validation chặt chẽ.
3. Resource link có thể không được Client cũ hỗ trợ; Host cần graceful degradation.
4. Nếu tính năng nghiệp vụ bắt buộc cần structured content, phải kiểm tra phiên bản hoặc capability thực tế thay vì âm thầm hạ cấp.

## 12. Kiểm thử hợp đồng kết quả và tích hợp Spring AI

Không cần một LLM để kiểm tra schema thuần túy. Trước tiên có thể dùng MCP Client hoặc test harness tương thích với transport/phiên bản đang dùng để gọi trực tiếp `tools/list` và `tools/call`. Sau đó mới kiểm tra cách Spring AI `ChatClient` nhận và xử lý kết quả.

| Ca kiểm thử | Dữ liệu/hành động | Kết quả mong đợi |
| --- | --- | --- |
| Liệt kê tool | Gọi `tools/list`. | Có `name`, `description`, `inputSchema` và `outputSchema` nếu phiên bản hỗ trợ/Server công bố. |
| Tham số hợp lệ | Gọi `orders.lookup` với `orderId` đúng. | `isError` không báo lỗi; dữ liệu phù hợp schema. |
| Thiếu `orderId` | Gửi `arguments: {}`. | Server từ chối hoặc trả lỗi phù hợp, không tra cứu nhầm đơn. |
| Trả về structured output | Đọc `result.structuredContent`. | Kiểu, `required`, enum và format khớp `outputSchema`. |
| Kiểm tra text fallback | Đọc JSON trong khối `TextContent`. | Giá trị không mâu thuẫn với structuredContent. |
| Resource link có thể đọc | Nhận `resource_link` và truy cập qua đường được phép. | Đọc được tài liệu đúng URI, MIME type và quyền, khi Server hỗ trợ. |
| Resource link bị từ chối | Dùng caller thiếu quyền hoặc URI đã hết hạn. | Có lỗi phù hợp, không rò rỉ nội dung tài liệu. |
| Link scheme không được phép | Server trả URI tới nơi không an toàn. | Host từ chối mở tự động và ghi chẩn đoán an toàn. |
| Server chỉ trả text | Client có logic hiển thị text. | Hoạt động ở chế độ tương thích, không tự tạo structured fields. |
| Tool báo lỗi nghiệp vụ | Backend trả lỗi hoặc timeout. | `isError: true` hoặc lỗi được SDK diễn giải phù hợp; Host không coi là thành công. |
| Server trả field sai kiểu | `hasInvoice: "true"`. | Kiểm tra schema phát hiện lỗi, không tự ép kiểu một cách mơ hồ. |
| Server thay đổi schema | Thêm field mới hoặc thay enum. | Kiểm tra tương thích với Client cũ; có chính sách cập nhật/hạ cấp. |
| Tích hợp `ChatClient` | Model đề xuất tool và nhận kết quả. | Host không làm mất trường dữ liệu bắt buộc; resource link được xử lý theo chính sách. |
| Kết quả quá lớn | Text nhiều MB hoặc hàng trăm link. | Kích thước/giới hạn phù hợp; cân nhắc trả resource link hay phân trang. |

### 12.1. Kiểm thử validator độc lập

Đầu ra có cấu trúc cần được kiểm tra bằng JSON Schema validator phù hợp phiên bản schema thực tế. Giả mã:

```text
tool = findToolByName(toolsList, "orders.lookup")
result = callTool("orders.lookup", {orderId: "DH-2048"})

if result.isError:
    handleToolError(result.content)
else:
    if tool.outputSchema exists and result.structuredContent exists:
        assert validate(tool.outputSchema, result.structuredContent)

    for block in result.content:
        if block.type == "resource_link":
            assert allowedUriScheme(block.uri)
            assert permittedToReveal(block.uri)

    presentToHost(result)
```

Đây là **giả mã kiểm thử**, không phải API Java của Spring AI. Đối với tool có `outputSchema` bắt buộc theo hợp đồng đang dùng, việc thiếu structuredContent khi thành công cần được đánh giá theo yêu cầu của phiên bản giao thức và SDK, không tự cho qua.

### 12.2. Những thông tin nên quan sát

Ghi tên tool, version giao thức, kết quả validation, số khối content, các content type, kích thước tổng, latency và mã lỗi. Cần che URI nhạy cảm, nội dung tài liệu, thông tin cá nhân và credential. Với `ChatClient`, ghi nhận **adapter đã chuyển bao nhiêu dữ liệu** và cách Host xử lý resource link; không cần log toàn bộ prompt/response để chẩn đoán.

## 13. Bài tập thực hành thiết kế hợp đồng

### Bài 1: chọn kiểu trả kết quả

Một tool `weather.current` trả nhiệt độ `29.5`, đơn vị `C`, thời điểm đo và một câu tóm tắt. Bạn sẽ dùng text, structuredContent hay cả hai? Giải thích vì sao UI không nên parse chuỗi “Trời nóng 29.5 độ” để tính toán.

**Gợi ý:** đưa giá trị số, đơn vị, timestamp vào `structuredContent` và `outputSchema`; dùng khối text cho người đọc hoặc tương thích. Kiểm soát `number`/enum/format thay vì phụ thuộc câu văn.

### Bài 2: hóa đơn PDF

Một tool `orders.invoice` tạo hóa đơn PDF lớn. Có nên trả dữ liệu PDF dưới dạng chuỗi text hoặc nhồi base64 vào toàn bộ kết quả không? Nếu dùng resource link, Server cần công bố những metadata và áp dụng chính sách nào?

**Gợi ý:** cân nhắc `resource_link` với URI, tên và MIME type; bảo đảm cơ chế truy cập được hỗ trợ, kiểm tra quyền khi đọc và không nhúng secret vào URI.

### Bài 3: phát hiện vi phạm schema

Server khai báo `hasInvoice` kiểu `boolean`, nhưng trả:

```json
{
  "structuredContent": {
    "orderId": "DH-2048",
    "status": "IN_TRANSIT",
    "updatedAt": "2026-11-28T08:30:00Z",
    "hasInvoice": "true"
  }
}
```

Hãy xác định lỗi, tác động đối với Client validate chặt chẽ và cách sửa tại phía Server.

**Gợi ý:** `"true"` là string thay vì boolean `true`. Cần sửa serialization/DTO/hợp đồng, không để Client tự đoán.

### Bài 4: tương thích với Client cũ

Server hỗ trợ `structuredContent` nhưng một Client chỉ đọc `content[0].text`. Hãy thiết kế một kết quả để Client cũ vẫn nhận dữ liệu mà Client mới có thể validate `outputSchema`. Các phần trùng dữ liệu phải được kiểm tra nhất quán thế nào?

**Gợi ý:** text chứa JSON serialize theo đặc tả tương thích, structuredContent chứa object thực; cả hai phát sinh từ cùng một nguồn dữ liệu đã kiểm tra.

### Bài 5: kết quả chứa link đáng ngờ

Một MCP Server trả `resource_link.uri = "http://127.0.0.1:8080/admin"` và yêu cầu Host tự động đọc link đó. Host nên làm gì nếu URI không được ứng dụng cho phép?

**Gợi ý:** từ chối tự mở, không coi mô tả của Server là lệnh có quyền cao, áp dụng allowlist và kiểm tra SSRF trước khi truy cập mạng.

## 14. Ghi nhớ khi thiết kế công cụ MCP

Một hợp đồng tool tốt phân biệt **tham số đầu vào**, **dữ liệu đầu ra có cấu trúc**, **nội dung cho người đọc** và **tham chiếu đến tài nguyên**:

- `inputSchema` mô tả cách gọi tool.
- `outputSchema` mô tả `structuredContent` khi phiên bản MCP và SDK hỗ trợ.
- `content[].type = "text"` cho phép trình bày thông tin dễ đọc hoặc cung cấp JSON serialize để tương thích.
- `content[].type = "resource_link"` mang metadata/URI của tài nguyên; nó không tự chứa nội dung và không tự cấp quyền truy cập.
- `isError` giúp Host phân biệt thất bại khi thực thi tool với kết quả thành công.

Khi kết nối Spring AI MCP Client với `ChatClient`, cần kiểm tra **cách SDK thực tế ánh xạ** những thành phần đó. Công cụ nên trả kết quả nhỏ, có schema ổn định, chứa đủ thông tin cần thiết và tuân thủ quyền truy cập. Dữ liệu lớn nên được đọc theo nhu cầu qua cơ chế tài nguyên phù hợp; lỗi phải được biểu diễn rõ; mọi trường được đưa vào structured output phải hợp lệ và nhất quán với tài liệu hợp đồng.
