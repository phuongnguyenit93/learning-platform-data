# Phân biệt lỗi giao thức, lỗi transport và kết quả lỗi của công cụ

Trong ứng dụng Spring AI MCP, một lời gọi công cụ có thể thất bại vì **không truyền được thông điệp**, vì **thông điệp không hợp lệ theo MCP/JSON-RPC**, hoặc vì **công cụ đã được gọi nhưng không thực hiện thành công**. Cả ba trường hợp đều có thể xuất hiện trên màn hình người dùng dưới dạng “không tra cứu được đơn hàng”, nhưng chúng có ý nghĩa kỹ thuật và cách xử lý khác nhau.

Bài học thuộc chương **Hợp đồng giao thức và tương thích phiên bản** của module **SPRING_AI_MCP**. Kiến thức này phục vụ việc triển khai MCP Server và Client bằng Spring AI và MCP Java SDK, tích hợp tool vào `ChatClient`, lựa chọn transport, kiểm soát quyền truy cập và thiết kế kiểm thử lỗi. Đặc biệt, nâng cấp MCP Java SDK hoặc Spring AI Starter có thể làm thay đổi nơi ngoại lệ xuất hiện, nên phải phân loại lỗi theo **hợp đồng quan sát được** thay vì dựa riêng vào thông báo của một thư viện.

## 1. Ba lớp thất bại trên cùng đường gọi tool

Giả sử người dùng hỏi: “Đơn DH-42 đang ở trạng thái nào?”. Ứng dụng dùng `ChatClient` kết hợp MCP Client để gọi tool `lookup_order_status` do một MCP Server công bố. Đường đi gồm nhiều lớp:

```mermaid
flowchart LR
    A["Người dùng"] --> B["Spring AI ChatClient<br/>ToolCallback"]
    B --> C["MCP Java SDK<br/>Client"]
    C <-->|"Transport:<br/>STDIO / HTTP"| D["MCP Java SDK<br/>Server"]
    D --> E["Tool handler<br/>OrderService"]
    E --> F["Cơ sở dữ liệu / API"]
    T["LỖI TRANSPORT<br/>Không truyền/nhận đúng thông điệp"] -.-> C
    P["LỖI GIAO THỨC<br/>JSON-RPC error"] -.-> D
    R["KẾT QUẢ TOOL LỖI<br/>CallToolResult.isError=true"] -.-> E
```

Ba trạng thái cần phân biệt:

| Lớp | Định nghĩa | Dấu hiệu điển hình trên giao diện MCP | Ví dụ |
| --- | --- | --- | --- |
| **Transport failure** | Client và Server không trao đổi được thông điệp MCP đầy đủ, hoặc kết nối/phiên bị lỗi ở lớp vận chuyển | Ngoại lệ kết nối, timeout, HTTP response không chứa thông điệp MCP hợp lệ, tiến trình STDIO chết | `Connection refused`, `broken pipe`, proxy trả 502 |
| **Protocol error** | Có phản hồi lỗi theo hợp đồng giao thức: JSON-RPC message có trường `error` thay vì `result`; lỗi ở mức request/method/parameter/capability | `{"jsonrpc":"2.0","id":7,"error":{...}}` | Method không được hỗ trợ, yêu cầu sai schema |
| **Tool execution error result** | Lời gọi `tools/call` được phản hồi bằng **JSON-RPC result hợp lệ**, nhưng kết quả thực thi tool có `isError: true` | `{"jsonrpc":"2.0","id":7,"result":{"content":[...],"isError":true}}` | Hệ thống đơn hàng tạm thời không xử lý được truy vấn |

**Phân biệt tối quan trọng:** `isError: true` là **trạng thái trong kết quả gọi công cụ**, không phải trường `error` ở tầng JSON-RPC. Một kết quả tool bị lỗi vẫn có thể được truyền thành công qua MCP, trong khi lỗi transport thậm chí có thể khiến Client không nhận được bất kỳ thông điệp JSON-RPC nào.

Cũng không nên đồng nhất **thông báo nghiệp vụ** với **lỗi công cụ**. Chẳng hạn “không tồn tại đơn DH-99” có thể là kết quả nghiệp vụ hợp lệ (`isError: false` hoặc không khai báo `isError`), nếu hợp đồng của tool quy định truy vấn không tìm thấy là một trạng thái thông thường.

## 2. Một lời gọi, ba kiểu kết quả trên wire

Ta sử dụng cùng một lời gọi MCP:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

Trường `id` liên kết phản hồi với request, `method` mô tả thao tác và `params` chứa tên tool cùng arguments. Tên tool, schema của `arguments` và khả năng thực thi phải được Server công bố/đăng ký. Các đoạn JSON bên dưới là minh họa hợp đồng, không yêu cầu một version cụ thể của Spring AI để hiểu.

### 2.1. Thành công: JSON-RPC result chứa kết quả hợp lệ

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-42\",\"status\":\"SHIPPING\"}"
      }
    ],
    "isError": false
  }
}
```

Phản hồi có `result` nên đây là một JSON-RPC response thành công. Bên trong, `isError: false` cho biết tool xử lý thành công theo hợp đồng do Server xây dựng. Client có thể chuyển nội dung cho Spring AI để mô hình tạo câu trả lời; mã ứng dụng vẫn cần kiểm tra tính phù hợp của dữ liệu, nhất là khi kết quả là nội dung từ nguồn bên ngoài.

### 2.2. Lỗi giao thức: JSON-RPC error

Giả sử Client truyền tham số sai dạng khiến Server từ chối request trước khi thực thi tool:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "reason": "arguments.orderId must be a string"
    }
  }
}
```

Đây là **JSON-RPC error**: thông điệp lỗi có trường `error`, trong đó `code` và `message` diễn tả vấn đề của request; `data` là phần tùy chọn. `-32602` là mã chuẩn JSON-RPC cho tham số không hợp lệ. Những trường hợp bị từ chối ở bước xác minh request thường không nên bị diễn giải như lỗi nghiệp vụ từ `OrderService`.

Lưu ý: chính xác điểm nào được xác thực ở lớp protocol và điểm nào để tool tự xác thực phụ thuộc vào cách Server đăng ký handler và cách SDK/Starter ánh xạ ngoại lệ. Ví dụ trên cố ý mô tả trường hợp **Server đã trả JSON-RPC error**; không khẳng định mọi lỗi validation của mọi triển khai phải trả đúng `-32602`.

### 2.3. Kết quả lỗi của tool: JSON-RPC result có isError

Giả sử request hợp lệ, tool đã được chọn nhưng API đơn hàng đang gặp sự cố:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể tra cứu trạng thái đơn hàng lúc này."
      }
    ],
    "isError": true
  }
}
```

Ở đây **giao thức đã chuyển kết quả thành công**, nhưng **tác vụ của tool thất bại**. Client nhận được một đối tượng kết quả gọi tool có cờ `isError`; host có thể đưa thông tin lỗi an toàn cho mô hình, yêu cầu thử lại có kiểm soát hoặc trả lời trực tiếp cho người dùng.

`isError: true` không phải JSON-RPC error code. Vì vậy, quy tắc kiểu “hễ có JSON-RPC `result` thì nghiệp vụ thành công” là sai.

### 2.4. Lỗi transport: có thể không có JSON-RPC response

Với Server triển khai qua HTTP, Client có thể gặp:

```text
POST https://mcp.example.internal/mcp
→ TCP connection timeout
→ Không nhận được JSON-RPC response có id = 7
```

Hoặc khi Server chạy qua STDIO:

```text
Host khởi chạy: java -jar orders-mcp-server.jar
→ Subprocess kết thúc trước khi trả response
→ Client nhận EOF / broken pipe
```

Đây là bằng chứng **đường vận chuyển không hoàn tất việc trao đổi**, chứ không phải bằng chứng tool chưa chạy. Nếu kết nối đứt sau khi Server đã ghi dữ liệu, Client vẫn không biết tác động phụ đã xảy ra hay chưa. Đây là lý do không được tự động thử lại mọi tool ghi dữ liệu.

## 3. Lỗi giao thức: đọc đúng JSON-RPC error và ngữ cảnh MCP

MCP dùng JSON-RPC 2.0 cho request, response và notification. Một response có `error` phản ánh request không được hoàn thành như một kết quả bình thường theo hợp đồng đó. Các mã JSON-RPC chuẩn thường gặp:

| Mã lỗi | Tên thông dụng | Ý nghĩa | Hướng xử lý |
| --- | --- | --- | --- |
| `-32700` | Parse error | Không phân tích được JSON | Kiểm tra encoder, framing và payload gốc |
| `-32600` | Invalid Request | Cấu trúc request không hợp lệ | Sửa dạng JSON-RPC, `id`, `method` hoặc trường bắt buộc |
| `-32601` | Method not found | Không nhận diện/hỗ trợ method được gọi | Kiểm tra capability, tên method, phiên bản giao thức |
| `-32602` | Invalid params | Tham số của method không hợp lệ | Đối chiếu schema và contract của API MCP |
| `-32603` | Internal error | Lỗi nội bộ ở tầng xử lý JSON-RPC | Kiểm tra log Server và SDK; không suy đoán nguyên nhân nghiệp vụ từ mã này |

Ngoài các mã chuẩn, triển khai MCP có thể dùng mã lỗi chuyên biệt; đừng tự suy ra ý nghĩa của mã không rõ bằng cách chỉ nhìn số âm. JSON-RPC error có thể được biểu diễn thành exception trong MCP Java SDK, còn Spring AI adapter có thể ghi nhận hoặc ánh xạ nó theo cơ chế xử lý lỗi của phiên bản đang dùng. **Cần xác minh payload trên wire hoặc loại lỗi thực tế, không chỉ đọc chuỗi exception cuối cùng.**

Các nguyên nhân liên quan đến hợp đồng MCP bao gồm:

- **Sai trình tự:** Client chưa khởi tạo phiên hợp lệ nhưng đã gọi method chỉ dành cho phiên sẵn sàng.
- **Không hỗ trợ method/capability:** Client gọi một phương thức mà Server hoặc phiên bản giao thức đã thương lượng không hỗ trợ.
- **Sai tham số:** tên trường, kiểu dữ liệu, schema hoặc đối số nằm ngoài hợp đồng đã công bố.
- **Khác biệt phiên bản:** Client và Server giả định hai tập capability hoặc hai dạng payload không tương thích.
- **Method/tool không tồn tại:** cần phân biệt method MCP (ví dụ `tools/call`) với tên công cụ bên trong method (ví dụ `lookup_order_status`). Mã lỗi chính xác khi tên tool không tồn tại phụ thuộc contract và cách Server thực hiện; không đồng nhất hai loại tên này.

**Quy tắc xử lý:** nếu Client gửi request sai hợp đồng, retry y nguyên thường không giúp ích. Cần sửa request, đồng bộ định nghĩa tool hoặc xác minh tương thích phiên bản. Nếu Server trả lỗi nội bộ, chỉ retry theo chính sách đã xét đến loại thao tác và khả năng tác động phụ.

## 4. Lỗi transport: STDIO, HTTP và ngoại lệ kết nối

Transport là phương tiện vận chuyển thông điệp MCP giữa Client và Server. Nó không quyết định nội dung nghiệp vụ của tool.

### 4.1. STDIO: vấn đề ở vòng đời tiến trình và kênh vào/ra

Trong mô hình STDIO, ứng dụng host thường khởi chạy MCP Server như một tiến trình con. Các tình huống phổ biến:

- Lệnh khởi chạy sai hoặc JAR không tồn tại.
- Thiếu biến môi trường khiến tiến trình không khởi động hoặc thoát sớm.
- Server ghi log, banner hoặc text tùy ý vào `stdout` làm hỏng dòng thông điệp JSON-RPC.
- Tiến trình chết hoặc bị kết thúc khi Client đang đợi phản hồi.
- Đầu đọc/ghi bị đóng, gây EOF, `broken pipe` hoặc timeout.

Với STDIO, cần để `stdout` phục vụ thông điệp giao thức và ghi log ứng dụng qua `stderr` hoặc hệ thống phù hợp. Một JSON-RPC message bị hỏng vì dữ liệu thừa có thể phát sinh **parse error** sau một sự cố nguồn gốc transport; nên ghi nhận cả lỗi biểu hiện và nguyên nhân gây hỏng luồng.

### 4.2. HTTP: phân biệt trạng thái HTTP với payload JSON-RPC

Với Streamable HTTP, cùng một request có hai tầng cần quan sát: **trạng thái/headers của HTTP** và **JSON-RPC body** khi có. Một mã HTTP riêng lẻ không đủ để kết luận mọi trường hợp là lỗi giao thức hay lỗi tool.

| Hiện tượng ở HTTP | Nhận định ban đầu | Việc cần làm |
| --- | --- | --- |
| Timeout, DNS/TLS lỗi, connection reset | Không nhận được phản hồi MCP đầy đủ; transport/network | Kiểm tra network, TLS, proxy, Server và deadline |
| HTTP 401 hoặc 403 từ gateway trước xử lý MCP | Lớp HTTP/auth từ chối truy cập | Kiểm tra token, quyền và chính sách; không sửa prompt/model |
| HTTP 404 do sai endpoint hoặc phiên HTTP không hợp lệ | Vấn đề đường dẫn/phiên ở transport HTTP | Xác minh endpoint, session header, cấu hình Client/Server |
| HTTP 502/503 không có JSON-RPC response hợp lệ | Sự cố proxy/upstream/Server availability | Quan sát gateway log và sức khỏe Server; cân nhắc retry an toàn |
| HTTP trả về JSON-RPC response hợp lệ có `error` | Có **lỗi giao thức** được biểu đạt bằng JSON-RPC | Phân loại từ `error.code`; đồng thời lưu HTTP status để truy vết |
| HTTP trả về JSON-RPC response hợp lệ có `result.isError: true` | Có **kết quả lỗi của tool** | Xử lý theo hợp đồng tool và policy nghiệp vụ |
| HTTP chấp nhận notification và không trả JSON-RPC response tương ứng | Có thể là hành vi **đúng hợp đồng** | Xác minh loại message, phiên bản và quy tắc transport; không gắn nhãn timeout vô cớ |

Phải xem **cả status, headers và body**. Ví dụ một HTTP response có status báo lỗi nhưng body vẫn chứa JSON-RPC error hợp lệ có thể mang thông tin của **hai tầng**: HTTP báo thất bại và JSON-RPC giải thích request bị từ chối. Tùy phiên bản giao thức/transport, cách Server gói response có thể khác nhau.

MCP đã trải qua những thay đổi về transport, trong đó HTTP+SSE được dùng ở nhiều hệ thống cũ và Streamable HTTP được áp dụng ở các bản sau. Khi chuyển transport, cần cập nhật cả hai đầu, đúng endpoint, header/phiên và cơ chế xác thực theo phiên bản triển khai.

### 4.3. Bẫy timeout: không biết tool đã chạy hay chưa

Giả sử tool `refund_payment` đã ghi yêu cầu hoàn tiền rồi mới mất kết nối. Client nhìn thấy timeout nhưng Server có thể đã xử lý xong. Nếu gửi lại cùng thao tác mà không có khóa idempotency hoặc kiểm tra trạng thái, người dùng có thể nhận hai lần hoàn tiền.

Với các thao tác **ghi/xóa/thanh toán**, khi xảy ra timeout hoặc đứt kết nối, nên:

1. Ghi nhận mã nghiệp vụ, request/correlation ID và dấu thời gian, tránh ghi nội dung nhạy cảm.
2. Hỏi trạng thái xử lý bằng một API/tool **chỉ đọc** nếu có thể.
3. Chỉ retry nếu có idempotency key hoặc cơ chế xác định thao tác trước chưa thành công.
4. Báo người dùng rằng trạng thái đang được xác minh khi không có đủ bằng chứng.

Ngay cả với thao tác chỉ đọc, retry nên có giới hạn số lần, exponential backoff và timeout tổng để tránh nhân tải khi Server đang quá tải.

## 5. Lỗi công cụ: phân biệt failure với dữ liệu nghiệp vụ

Khi MCP Server thực thi một tool, kết quả trả về có thể mang `isError: true`. Đây là đường truyền hữu ích cho những tình huống **tool đã được dispatch**, chẳng hạn backend nghiệp vụ tạm unavailable, xác thực dữ liệu nghiệp vụ thất bại hoặc một ngoại lệ được tool handler chuyển thành kết quả lỗi có kiểm soát.

Nhưng có ba trường hợp dễ bị hiểu sai:

1. **“Đơn hàng không tồn tại” không nhất thiết là lỗi.** Nếu tool được định nghĩa là tra cứu và trả trạng thái `NOT_FOUND` khi không có bản ghi, đây có thể là `result` thành công; host cần hiển thị đúng tình huống nghiệp vụ.
2. **Tool có `isError: true` không bảo đảm handler đã hoàn tất tác động phụ.** Nó chỉ phản ánh kết quả mà Server trả về. Lỗi có thể xảy ra sau một bước ghi dữ liệu hoặc trong giai đoạn xử lý tiếp theo.
3. **Handler ném ngoại lệ không bảo đảm Server sẽ tạo `isError: true`.** Hành vi ánh xạ exception có thể do SDK, Starter, tool adapter và cấu hình error handler quyết định. Muốn Server trả kết quả lỗi theo hợp đồng tool thì phải thiết kế, kiểm thử hành vi đó.

Ví dụ payload của một lỗi nghiệp vụ được trình bày có kiểm soát:

```json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Kho vận chưa có dữ liệu cho khu vực này. Hãy thử lại sau."
      }
    ],
    "isError": true
  }
}
```

Phần `text` phải là thông tin an toàn để đưa qua client/model; không đưa SQL stack trace, đường dẫn nội bộ, API key hay dữ liệu tenant khác vào kết quả lỗi. Trong trường hợp cần ghi log chi tiết, giữ chúng ở Server và liên kết qua correlation ID nội bộ.

### So sánh lỗi có thể sửa bằng tác nhân nào

| Tình huống | Tác nhân có thể xử lý | Có nên đưa nguyên văn cho LLM? |
| --- | --- | --- |
| Sai method hoặc schema trong JSON-RPC | Lập trình viên Client/Server; chỉnh version/configuration | Không; có thể cung cấp thông báo gọn nếu cần |
| DNS fail, timeout, subprocess chết | Lớp kết nối và vận hành | Không; chỉ cung cấp trạng thái chung |
| Tool trả `isError: true` do nghiệp vụ | Lớp nghiệp vụ, hoặc người dùng sửa dữ liệu đầu vào | Chỉ đưa thông tin đã lọc và phù hợp quyền |
| Truy vấn thành công nhưng không có dữ liệu | Ứng dụng xử lý kết quả nghiệp vụ | Có, theo cách diễn đạt rõ “không tìm thấy” |
| Gọi tool ghi dữ liệu không xác định đã thành công chưa | Lớp orchestration và dịch vụ có idempotency | Không được diễn giải chắc chắn là chưa thực hiện |

## 6. Liên hệ tương thích phiên bản và capabilities

Tên chương nhắc đến **hợp đồng giao thức và tương thích phiên bản** vì lỗi không chỉ đến từ network hay code nghiệp vụ. Một MCP Client và Server ở hai đời khác nhau có thể kết nối được nhưng không có cùng khả năng, hoặc có cùng method nhưng khác cách quy định transport, schema hay lifecycle.

Một quy trình tương thích cơ bản:

```mermaid
sequenceDiagram
    participant C as MCP Client (Java SDK)
    participant S as MCP Server (Java SDK)
    C->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>C: result(protocolVersion, capabilities, serverInfo)
    Note over C,S: Kiểm tra phiên bản được trả và capability thực sự có
    C->>S: notifications/initialized
    C->>S: tools/list (nếu Server có tools)
    S-->>C: result(tools + inputSchema)
    C->>S: tools/call(name, arguments hợp lệ)
    S-->>C: result (isError false/true) hoặc JSON-RPC error
```

Các điểm cần kiểm tra sau khi thay Spring AI Starter hoặc MCP Java SDK:

- **Phiên bản MCP được thương lượng:** `initialize` mang `protocolVersion`; Client phải xác minh phiên bản mà Server trả về có hỗ trợ được không. Nếu không tương thích, xử lý ở giai đoạn khởi tạo thay vì tiếp tục gửi method và chờ lỗi mơ hồ.
- **Capability công bố:** tools, resources, prompts và các khả năng khác chỉ được sử dụng khi phù hợp capability mà hai phía có. Không giả định một Server hỗ trợ tính năng mới chỉ vì nó dùng MCP.
- **Transport và lifecycle:** HTTP+SSE đời cũ, Streamable HTTP và STDIO có cơ chế kết nối khác nhau. Chọn đúng client transport, endpoint và quản lý session.
- **Định nghĩa tool:** tên, mô tả, trường bắt buộc, JSON Schema, kiểu content và chính sách dữ liệu đầu ra có thể thay đổi trong một đợt nâng cấp.
- **Cách SDK/adapter trình bày lỗi:** SDK có thể trả `CallToolResult`, ném ngoại lệ hoặc ghi nhận thông tin HTTP khác nhau tùy tầng; lớp tích hợp Spring AI có thể chuyển tool result thành nội dung cho `ChatClient`. Hãy kiểm thử hành vi thực tế theo phiên bản đã khóa.
- **Căn chỉnh dependency:** quản lý phiên bản Spring AI, Spring Boot và MCP Java SDK theo BOM/hướng dẫn tương thích của bản được chọn; không nâng SDK độc lập khi chưa kiểm tra phiên bản starter phụ thuộc.

Đừng gắn nhãn mọi sự cố sau nâng cấp là “lỗi protocolVersion”. Chẳng hạn, nếu `initialize` thành công nhưng sau đó `tools/list` không có tool, nguyên nhân có thể là đăng ký tool phía Server, phân quyền, capability không công bố hoặc cấu hình adapter, không nhất thiết là giao thức phiên bản.

### Ví dụ kiểm tra hợp đồng trước và sau nâng cấp

Giả sử bản cũ công bố tool nhận:

```json
{
  "name": "lookup_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"}
    },
    "required": ["orderId"]
  }
}
```

Sau nâng cấp, Server đổi `orderId` thành `orderNumber` và vẫn giữ cùng tên tool. Client cũ gọi arguments theo schema trước đây có thể nhận JSON-RPC error về tham số, hoặc một tool result lỗi nếu Server tự validation trong handler. Vấn đề ở đây là **phá vỡ hợp đồng input**, chứ không thể kết luận transport không ổn chỉ từ thông báo “call failed”.

Cần lưu snapshot/danh sách schema phát hiện từ `tools/list`, kiểm thử tên và trường bắt buộc, rồi phát hành thay đổi theo chính sách tương thích được thống nhất giữa Client và Server. Khi cần giữ tương thích ngược, có thể tiếp tục nhận trường cũ trong giai đoạn chuyển tiếp hoặc công bố công cụ phiên bản mới với tên khác.

## 7. Cây quyết định phân loại lỗi tại MCP Client

```mermaid
flowchart TD
    A["Bắt đầu: gửi MCP request"] --> B{"Nhận được JSON-RPC<br/>response hợp lệ?"}
    B -->|Không| C{"Đó có phải notification<br/>không cần response?"}
    C -->|Có| D["Kiểm tra transport đã<br/>chấp nhận theo hợp đồng"]
    C -->|Không| E["Kiểm tra transport,<br/>timeout, HTTP, phiên, framing"]
    B -->|Có| F{"Có trường error?"}
    F -->|Có| G["Lỗi JSON-RPC / MCP<br/>Đọc code, method, version"]
    F -->|Không| H{"Có result<br/>cho tools/call?"}
    H -->|Không| I["Kiểm tra dạng response,<br/>loại method và SDK"]
    H -->|Có| J{"result.isError<br/>là true?"}
    J -->|Có| K["Tool execution error result<br/>Áp dụng policy nghiệp vụ"]
    J -->|Không| L["Tool result thông thường<br/>Kiểm tra nội dung nghiệp vụ"]
```

Cây này phân loại **đối tượng phản hồi được quan sát**. Ngoại lệ do SDK ném có thể bao bọc thông tin JSON-RPC error hoặc lỗi network; cần xem loại exception và nguyên nhân gốc theo bản SDK đang dùng trước khi quyết định nó thuộc nhánh nào.

Một quy tắc phân loại tối giản có thể viết không phụ thuộc SDK:

```text
Nếu không có response hợp lệ:
    kiểm tra notification, transport, phiên và deadline
Ngược lại, nếu response.error tồn tại:
    lỗi giao thức/JSON-RPC
Ngược lại, nếu method là tools/call:
    nếu response.result.isError == true:
        kết quả thực thi tool bị lỗi
    ngược lại:
        kết quả thực thi tool bình thường
Ngược lại:
    xử lý result theo contract của method tương ứng
```

Quy tắc này hữu ích hơn việc kiểm tra xem chuỗi trả về có chứa từ “error”, bởi một tool có thể trả nội dung văn bản nhắc đến lỗi trong một báo cáo hoàn toàn hợp lệ.

## 8. Khi dùng Spring AI và MCP Java SDK, phải bắt lỗi ở đâu?

Có ba vị trí tích hợp thường gặp:

1. **MCP Server handler:** chuyển lỗi nghiệp vụ dự kiến thành kết quả có cấu trúc và `isError` khi phù hợp. Nếu muốn dùng JSON-RPC error cho lỗi contract, cần áp dụng cách tạo/ánh xạ lỗi đúng theo SDK/version. Đảm bảo phân quyền và validation không bị bỏ qua.
2. **MCP Java Client:** đọc kết quả `tools/call` khi nhận được; phân biệt `isError` với exception do request/protocol hoặc network. Lưu cause, mã lỗi và context tương ứng trong log và metric.
3. **Spring AI `ChatClient`/`ToolCallback`:** xác định liệu tool result lỗi có được chuyển cho mô hình, được xử lý bởi error handler hay tạo exception trong luồng chat. Kiểm tra callback thực tế, bởi hành vi không nhất thiết giống việc gọi trực tiếp `McpSyncClient`.

Đoạn minh họa sau sử dụng các kiểu API thông dụng của MCP Java SDK; khi tích hợp thật cần đối chiếu chữ ký và kiểu dữ liệu với phiên bản dependency đã khóa:

```java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.Map;

// Giả định client đã initialize và Server đã công bố tool.
McpSchema.CallToolResult result = client.callTool(
    new McpSchema.CallToolRequest(
        "lookup_order_status",
        Map.of("orderId", "DH-42")
    )
);

if (Boolean.TRUE.equals(result.isError())) {
    // Đây là kết quả tool lỗi, không phải JSON-RPC error response.
    System.out.println("Tool execution reported an error");
} else {
    System.out.println("Tool produced a normal result");
}
```

Trong đoạn trên, biến `client` là `McpSyncClient` đã được tạo và khởi tạo. Không thể chỉ nhìn nhánh `if` để bắt mọi loại lỗi: nếu SDK ném exception từ tầng JSON-RPC hoặc transport, execution sẽ không đến dòng xử lý `result`. Ở tầng gọi ngoài, cần bắt và phân loại các exception mà **chính phiên bản SDK đang dùng** công bố, đồng thời giữ nguyên nguyên nhân gốc để truy vết.

Trong một ứng dụng Spring Boot, một thiết kế thực dụng là đặt một **gateway riêng cho MCP Client** trước khi đưa tool vào luồng hội thoại. Gateway có thể chuẩn hóa sự kiện quan sát thành:

```java
enum CallOutcomeKind {
    SUCCESS,
    TOOL_ERROR_RESULT,
    JSON_RPC_ERROR,
    TRANSPORT_FAILURE
}

record CallObservation(
    CallOutcomeKind kind,
    String toolName,
    String correlationId,
    String safeMessage
) {}
```

`CallObservation` ở đây là **kiểu do ứng dụng định nghĩa**, không phải class có sẵn trong MCP Java SDK. Giá trị của nó là giữ riêng khái niệm lỗi, tránh gom tất cả thành `RuntimeException("Tool failed")` khiến chính sách retry và metric mất ý nghĩa.

Nếu dùng Spring AI ToolCallback adapter tự động do Starter cung cấp, có thể không trực tiếp kiểm soát mọi giai đoạn biến đổi; khi cần quan sát sâu hơn, hãy ghi log ở ranh giới MCP Client/Server, bổ sung interceptor/tracing được phiên bản đó hỗ trợ hoặc kiểm thử trực tiếp MCP Client bên ngoài `ChatClient`.

## 9. Chính sách xử lý lỗi và retry

| Kết quả quan sát | Mục tiêu xử lý | Retry |
| --- | --- | --- |
| JSON-RPC `-32601`: method không được hỗ trợ | Kiểm tra capability và phiên bản; sửa method | **Không** retry nguyên request |
| JSON-RPC `-32602`: tham số không hợp lệ | Sửa arguments theo schema, validation | **Không** retry nguyên request |
| JSON-RPC lỗi nội bộ | Lấy log/trace Server, xác minh an toàn của thao tác | Có điều kiện, không mặc định |
| Timeout/network đứt với tool chỉ đọc | Kiểm tra kết nối, giới hạn thời gian/tải | Có thể retry với backoff và ngân sách |
| Timeout/network đứt với tool ghi dữ liệu | Xác minh trạng thái và idempotency | Chỉ khi tránh được thực thi lặp |
| `result.isError: true` do dữ liệu đầu vào nghiệp vụ | Hiển thị yêu cầu sửa hoặc trạng thái hợp lệ | Chỉ retry khi input đã thay đổi |
| `result.isError: true` do backend tạm gián đoạn | Ghi nhận mã lỗi nghiệp vụ và trạng thái hệ thống | Có thể retry theo hợp đồng tool |
| `result.isError: false` nhưng dữ liệu “không tìm thấy” | Trả lời chính xác tình huống nghiệp vụ | Thường không cần retry |

Không để mô hình ngôn ngữ tự quyết định retry vô hạn. Host phải quản lý thời hạn tổng, số lần thực hiện, quyền truy cập, tác động phụ và cách xác nhận lại với người dùng. Nội dung lỗi từ một MCP Server bên ngoài là **dữ liệu không tin cậy**; không để một chuỗi báo lỗi tự ý thay đổi chỉ dẫn hệ thống hoặc mở rộng quyền gọi tool.

### Thông điệp hiển thị cho người dùng

Một ứng dụng hỗ trợ khách hàng nên tách **chi tiết kỹ thuật nội bộ** khỏi **thông điệp công khai**:

- Lỗi kết nối: “Dịch vụ tra cứu hiện chưa phản hồi. Vui lòng thử lại sau.”
- Lỗi schema/protocol: “Hệ thống đang gặp lỗi tích hợp dịch vụ tra cứu.” Ghi mã JSON-RPC và trace ở log cho kỹ sư.
- Tool trả lỗi nghiệp vụ có thể sửa: “Mã đơn hàng không hợp lệ; vui lòng kiểm tra lại.”
- Tool gọi thành công nhưng không tìm thấy đơn: “Không tìm thấy đơn hàng theo mã đã cung cấp.”

Không tiết lộ stack trace, internal URL, danh tính tài khoản khác hoặc dữ liệu nhạy cảm qua nội dung tool result và lời đáp của mô hình.

## 10. Thiết kế kiểm thử ba lớp để chẩn đoán chính xác

Một bộ kiểm thử end-to-end nên gồm **đường thành công** và ít nhất một trường hợp cho mỗi lớp lỗi. Khi triển khai Spring AI MCP, hãy khóa phiên bản dependency và chạy cùng bộ test sau mỗi nâng cấp transport, SDK hoặc Starter.

| Tình huống thử nghiệm | Cách tạo lỗi | Kỳ vọng từ MCP Client | Bằng chứng cần kiểm tra |
| --- | --- | --- | --- |
| Thành công | Dữ liệu đơn hàng hợp lệ | `CallToolResult.isError` false hoặc không bật cờ lỗi | `result.content` đúng, ChatClient diễn giải đúng |
| JSON-RPC sai tham số | Gửi `arguments` không đúng contract ở tầng Server xác thực | JSON-RPC error hoặc lỗi đã được SDK ánh xạ | Payload `error.code`; nghiệp vụ không bị gọi nếu bị chặn trước dispatch |
| Method không tồn tại | Gửi method MCP không được hỗ trợ | JSON-RPC error cho method không tìm thấy | `-32601` và request `id` tương ứng |
| Tool thực thi lỗi | Cho `OrderService` trả lỗi được handler chuyển thành `isError` | JSON-RPC `result` có `isError: true` | Không bị biến thành network error; nội dung đã lọc |
| Server STDIO thoát đột ngột | Kết thúc subprocess giữa request | Exception/EOF/timeout ở transport | Exit code, `stderr`, request chưa có response hoàn chỉnh |
| HTTP endpoint sai hoặc không xác thực | Gọi sai URL hoặc bỏ token cần thiết | HTTP error và có thể không có JSON-RPC body | Status, headers, proxy log; phân loại auth/transport đúng |
| Timeout sau khi đã ghi | Tool giả lập ghi xong rồi làm rớt kết nối | Outcome không chắc chắn; không retry mù | Một request id/idempotency key, trạng thái phía Server |
| Client/Server lệch capability | Client gọi tính năng Server không công bố | Bị chặn theo capability hoặc lỗi protocol phù hợp | `initialize`, capability và method; không gán nhầm lỗi backend |
| Notification hợp lệ | Gửi message không cần phản hồi JSON-RPC | Không chờ response theo `id` | Không tạo false positive “request timeout” |

Một cách thử riêng lớp protocol không cần LLM là kết nối trực tiếp MCP Client với Server, thực hiện `initialize`, `tools/list` và `tools/call` với payload cố ý sai. Cách thử này loại bỏ nhiễu từ quyết định gọi tool của mô hình. Sau đó mới kiểm thử tích hợp `ChatClient` để bảo đảm tool callback và nội dung lỗi được xử lý nhất quán.

### Quan sát và truy vết vận hành

Nên có thông tin tối thiểu cho mỗi lần gọi:

- **Danh tính thao tác:** MCP method, tên tool, request/correlation ID, phiên MCP khi có.
- **Thông tin tương thích:** phiên bản giao thức đã thương lượng, capability liên quan, phiên bản ứng dụng/SDK phục vụ truy vết khi nâng cấp.
- **Kết quả theo lớp:** `success`, `json_rpc_error` (kèm code), `tool_error_result` hoặc `transport_failure` (kèm loại lỗi/network status).
- **Độ trễ:** thời gian kết nối/initialize, thời gian gọi tool, deadline và số lần retry.
- **An toàn dữ liệu:** log chỉ trường cần thiết; không ghi token, bí mật hay toàn bộ nội dung resource/tool khi có dữ liệu cá nhân.

Nếu chỉ có một metric “tool_failed_total”, kỹ sư không biết nguyên nhân là network, contract hay backend. Phân loại theo lớp giúp quyết định ai phải xử lý: nhóm vận hành transport, nhóm phát triển MCP contract hay nhóm nghiệp vụ sở hữu tool.

## 11. Tình huống vận dụng

Một ứng dụng chăm sóc khách hàng mới nâng cấp Spring AI Starter và MCP Java SDK. Khi hỏi trạng thái đơn hàng, khách hàng nhận được câu “Không thể truy cập dịch vụ”, còn hệ thống ghi nhận ba log:

```text
(A) HTTP 503, không nhận được JSON-RPC response.
(B) JSON-RPC error: code=-32602, id=19, message="Invalid params".
(C) JSON-RPC result: id=21, result.isError=true,
    content="Kho đang bảo trì, không thể tra cứu vị trí".
```

Cách xác định và xử lý tương ứng:

- **(A) Transport/availability:** kiểm tra endpoint, gateway, mạng, trạng thái Server và retry có giới hạn cho tool chỉ đọc.
- **(B) Lỗi contract/protocol:** đối chiếu schema `tools/list` với `tools/call`; kiểm tra tên arguments và thay đổi khi nâng cấp; không retry payload cũ.
- **(C) Kết quả thực thi tool lỗi:** kết nối MCP đã trả một kết quả hợp lệ; xem xử lý lỗi nghiệp vụ và chỉ hiển thị nội dung an toàn, có thể thử lại theo chính sách của dịch vụ kho.

Để tự đánh giá, hãy trả lời: nếu chỉ có ngoại lệ “MCP call failed”, bạn cần quan sát thêm những bằng chứng nào trước khi phân loại? Nếu request hoàn tiền bị timeout sau khi Server ghi giao dịch, có an toàn khi tự retry không? Nếu HTTP là 200 nhưng body chứa `error`, ứng dụng sẽ nhận định thế nào?

**Điểm cần nhớ:** **Lỗi transport** nói về đường vận chuyển và trạng thái trao đổi thông điệp; **JSON-RPC error** nói về thất bại ở hợp đồng xử lý request; **tool result có `isError: true`** nói về kết quả thực thi một công cụ. Tách ba lớp này ngay từ thiết kế Server/Client, qua `ChatClient` và đến khâu quan sát vận hành sẽ giúp nâng cấp phiên bản MCP an toàn hơn và xử lý đúng khi gọi công cụ thất bại.
