# Thông điệp JSON-RPC: request, response, notification và request ID

> **Chương:** Hợp đồng giao thức và tương thích phiên bản  
> **Phạm vi:** Spring AI MCP — hiểu hợp đồng trao đổi thông điệp giữa MCP Client và MCP Server, trước khi triển khai công cụ trong ứng dụng AI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc một thông điệp MCP và phân biệt **request**, **response** và **notification** dựa trên các trường JSON-RPC.
2. Ghép request với response bằng `id`, kể cả khi nhiều lệnh chạy đồng thời hoặc trả kết quả không theo thứ tự gửi.
3. Phân biệt **lỗi giao thức JSON-RPC** với **lỗi khi công cụ MCP thực thi**.
4. Giải thích cách chuỗi `initialize` → `notifications/initialized` → `tools/list` → `tools/call` xuất hiện khi Spring AI kết nối MCP.
5. Xác định các lỗi thường gặp khi đổi phiên bản giao thức, chọn transport hoặc xây dựng cơ chế theo dõi lời gọi công cụ.

## 1. JSON-RPC nằm ở đâu trong MCP?

**Model Context Protocol (MCP)** quy định cách một ứng dụng AI trao đổi với những hệ thống cung cấp **tools** (công cụ), **resources** (tài nguyên) và **prompts** (mẫu prompt). **JSON-RPC 2.0** là lớp bao thông điệp: nó mô tả bên nào yêu cầu thao tác, bên nào trả lời, thông điệp nào chỉ mang tính thông báo và cách liên kết hai đầu trao đổi.

Trong một ứng dụng Spring AI, `ChatClient` có thể sử dụng các công cụ do một MCP Server công bố thông qua MCP Client. Dưới lớp tích hợp Java là các thông điệp JSON-RPC có cấu trúc thống nhất. Việc nắm cấu trúc này giúp phân tích log, kiểm tra tương thích và xác định lỗi trước khi truy vào mã nguồn ứng dụng.

JSON-RPC trả lời câu hỏi **“gửi yêu cầu và nhận kết quả như thế nào?”**. MCP bổ sung ý nghĩa cho các method như `initialize`, `tools/list`, `tools/call` và các khả năng cần được thương lượng. Không thể coi mọi method JSON-RPC tùy ý là một thao tác MCP hợp lệ.

### Ba loại thông điệp

| Loại | Trường nhận diện | Có cần trả lời? | Ví dụ MCP |
| --- | --- | --- | --- |
| **Request** | Có `jsonrpc`, `method` và `id` | Có: response mang cùng `id` | `tools/list`, `tools/call` |
| **Response** | Có `jsonrpc`, `id` và **một trong hai** `result` / `error` | Chính là câu trả lời; không gửi response cho response | Kết quả của `tools/call` |
| **Notification** | Có `jsonrpc` và `method`, **không có `id`** | Không | `notifications/initialized`, `notifications/tools/list_changed` |

Điểm phân biệt cốt lõi là **sự có mặt của `id`**, không phải tên method hoặc việc thông điệp đi từ client sang server. MCP có thể trao đổi theo hai hướng tùy khả năng đã thương lượng và quy tắc của từng method.

## 2. Request: yêu cầu bên kia thực hiện một thao tác

Một request có hình dạng cơ bản:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/list",
  "params": {}
}
~~~

Ý nghĩa các trường:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `jsonrpc` | Xác định phiên bản chuẩn bao thông điệp | Giá trị là chuỗi `"2.0"`; **không phải** phiên bản MCP |
| `id` | Khóa tương quan để ghép với response | Dùng chuỗi hoặc số nguyên; request MCP thông thường không được dùng `null` và cần ID không trùng trong cùng phiên |
| `method` | Tên thao tác MCP | Là chuỗi, ví dụ `tools/list`; phải được hỗ trợ trong trạng thái/khả năng hiện tại |
| `params` | Đối số của thao tác | Thường là đối tượng JSON và có thể được lược bỏ khi không cần |

Ví dụ request gọi một công cụ:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

`method` là thao tác của **giao thức MCP**, còn `params.name` là tên **công cụ do MCP Server công bố**. Nhầm hai trường này có thể khiến ứng dụng gửi method không tồn tại hoặc bỏ qua bước tra cứu công cụ.

## 3. Response: thành công hoặc lỗi giao thức

Mỗi request hợp lệ có một response tương ứng, với **đúng `id` của request**. Response thành công mang trường `result`:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn DH-108 đang được giao."
      }
    ],
    "isError": false
  }
}
~~~

Nếu xử lý request thất bại ở tầng JSON-RPC/MCP, response mang trường `error`:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "reason": "Thiếu đối số orderId"
    }
  }
}
~~~

**Quy tắc cần nhớ:**

- Response phải có **`result` hoặc `error`**, không có cả hai cùng lúc.
- Response không có `method` vì method đã được xác định ở request.
- `error.code` là mã lỗi số, `error.message` là thông điệp; `error.data` là chi tiết tùy chọn, không nên mặc định mọi server đều gửi.
- `id` trong response dùng để đối chiếu request. Trường hợp không thể xác định ID do bản tin JSON bị lỗi có thể dẫn đến phản hồi lỗi với `id: null`; đó không phải ID hợp lệ để tự tạo request MCP.

Các mã lỗi JSON-RPC 2.0 thường gặp:

| Mã | Tên | Tình huống tiêu biểu |
| ---: | --- | --- |
| `-32700` | Parse error | Dữ liệu nhận vào không phải JSON hợp lệ |
| `-32600` | Invalid Request | Hình dạng đối tượng request không hợp lệ |
| `-32601` | Method not found | Method không được hỗ trợ |
| `-32602` | Invalid params | Đối số không phù hợp với method/schema |
| `-32603` | Internal error | Lỗi nội bộ khi xử lý request |

Đây là các mã ở **lớp giao thức**. Một công cụ đã được gọi hợp lệ nhưng thất bại trong nghiệp vụ (ví dụ không tìm thấy đơn hàng, dịch vụ phụ trợ trả lỗi) có thể trả một **`result` với `isError: true`**:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-203",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không tìm thấy đơn hàng DH-999."
      }
    ],
    "isError": true
  }
}
~~~

Trong trường hợp này, JSON-RPC đã hoàn tất request; **công cụ** mới là phần báo lỗi. Sự phân biệt này rất quan trọng khi quyết định ghi log, thử lại lời gọi hay trả thông báo cho mô hình AI. Không tự động coi mọi `isError: true` là lỗi kết nối hoặc lỗi JSON-RPC.

## 4. Notification: thông báo một chiều

Notification sử dụng `method` giống request nhưng **không có trường `id`**:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

Trong vòng đời MCP, client gửi `notifications/initialized` sau khi xử lý phản hồi `initialize` để cho biết quá trình khởi tạo đã hoàn tất. Một ví dụ khác là server thông báo danh sách công cụ đã thay đổi:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

Thông báo thay đổi danh sách công cụ chỉ có ý nghĩa khi server đã công bố khả năng hỗ trợ thông báo đó và client xử lý phù hợp. Khi nhận thông báo, client thường gọi lại `tools/list` nếu cần làm mới dữ liệu công cụ.

**Không gửi response cho notification.** Bên phát thông báo cũng không được đứng chờ response dựa trên một ID không tồn tại. Nếu nghiệp vụ cần kết quả xác nhận, hãy dùng method request/response được giao thức quy định thay vì thêm `id` tùy tiện vào notification.

## 5. Request ID: ghép đúng câu trả lời khi xử lý đồng thời

Giả sử MCP Client gửi hai yêu cầu liên tiếp:

~~~json
{"jsonrpc":"2.0","id":31,"method":"tools/list"}
{"jsonrpc":"2.0","id":32,"method":"resources/list"}
~~~

Server có thể hoàn tất `resources/list` trước `tools/list`:

~~~json
{"jsonrpc":"2.0","id":32,"result":{"resources":[]}}
{"jsonrpc":"2.0","id":31,"result":{"tools":[]}}
~~~

Client phải dựa vào **`id` để khớp kết quả**, không dựa vào vị trí của response trong luồng dữ liệu.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: request id=31, tools/list
    C->>S: request id=32, resources/list
    S-->>C: response id=32, result
    S-->>C: response id=31, result
    Note over C: Ghép response theo id, không theo thứ tự
~~~

Một cơ chế quản lý ID tốt cần:

- Sinh ID duy nhất trong phạm vi phiên làm việc theo yêu cầu phiên bản MCP áp dụng, kể cả khi có nhiều request đang chờ.
- Lưu tương quan `id → lời gọi đang chờ` cùng thời điểm bắt đầu, method và timeout.
- Gỡ trạng thái chờ khi nhận response hoặc khi request bị hủy/hết hạn; không nhầm response đến muộn với yêu cầu mới.
- Theo dõi từng hướng gửi request khi cả client và server đều có quyền khởi tạo request; không áp đặt thứ tự response.

Một số hệ thống chọn ID số tăng dần, số khác dùng chuỗi không trùng; **kiểu ID trả về phải đúng kiểu và giá trị đã gửi**. Không ép chuỗi `"31"` và số `31` thành cùng một khóa.

## 6. Ví dụ trọn luồng: từ bắt tay đến gọi công cụ

Các bản tin sau là ví dụ minh họa; tên công cụ và phiên bản trong ví dụ không phải yêu cầu cố định cho mọi hệ thống. Hai bên phải hỗ trợ phiên bản MCP tương thích.

**Bước 1 — Client gửi request khởi tạo:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-demo-client",
      "version": "1.0.0"
    }
  }
}
~~~

Lưu ý **`params.protocolVersion` là phiên bản MCP**, độc lập với `jsonrpc: "2.0"`. Client và server phải xử lý thương lượng phiên bản theo đặc tả MCP mà chúng hỗ trợ, thay vì giả định hai bên luôn dùng cùng một bản.

**Bước 2 — Server trả response có cùng ID:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp-server",
      "version": "1.0.0"
    }
  }
}
~~~

Server công bố khả năng cung cấp tools và có thể phát thông báo khi danh sách thay đổi.

**Bước 3 — Client thông báo đã khởi tạo:**

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

Đây là **notification**, nên không có response cho riêng bản tin này.

**Bước 4 — Client yêu cầu danh sách công cụ:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list"
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Tra cứu trạng thái đơn hàng theo mã.",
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
    ]
  }
}
~~~

`inputSchema` là hợp đồng đối số của công cụ. Khi dùng Spring AI, metadata tương ứng giúp ứng dụng biết tên công cụ, ý nghĩa và cách truyền tham số.

**Bước 5 — Client gọi công cụ và nhận kết quả:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn DH-108 đang được giao."
      }
    ],
    "isError": false
  }
}
~~~

**Bước 6 — Server báo thay đổi công cụ (nếu có):**

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

Client có thể gửi request `tools/list` mới với **ID mới** để lấy danh sách đã cập nhật. Không được coi notification này là bản sao của response `id: 2`.

## 7. Liên hệ với Spring AI và các transport MCP

Trong Spring AI, một phương thức Java được công bố làm công cụ bằng cơ chế phù hợp (chẳng hạn annotation `@Tool` kết hợp cấu hình MCP Server) sẽ được biểu diễn trong metadata trả về từ `tools/list`. Khi một lời gọi công cụ đi qua MCP Client, giao thức gửi `tools/call` cùng `arguments`; kết quả được đưa trở lại luồng xử lý của `ChatClient` qua lớp tích hợp tool callback.

~~~text
Người dùng → ChatClient → MCP Client → JSON-RPC tools/call → MCP Server
                                            ↓                     ↓
                                       id, arguments         Công cụ Java
                                            ↑                     ↓
Mô hình ← ChatClient ← MCP Client ← JSON-RPC response ← Kết quả công cụ
~~~

Cần phân biệt hai lớp phiên bản:

- **JSON-RPC 2.0** xác định hình dạng request, response, notification và ID.
- **Phiên bản MCP** xác định những method, capability, schema và quy tắc vận hành mà hai bên hỗ trợ. Việc trao đổi `initialize` cho biết phiên bản MCP dùng trong phiên.

Cùng một hợp đồng thông điệp được chuyên chở qua các **transport** khác nhau. Với **stdio**, mỗi thông điệp JSON-RPC được gửi theo dạng dữ liệu dòng; ghi log tùy tiện vào `stdout` của server có thể làm hỏng luồng giao thức, vì vậy log ứng dụng nên đi ra `stderr`. Với **Streamable HTTP**, request được trao đổi qua HTTP và thông điệp có thể được phân phối qua cơ chế streaming như SSE theo đặc tả transport áp dụng. Không suy ra “không có response” chỉ vì chưa thấy một dòng JSON ngay sau request: cần xem loại thông điệp, ID, vòng đời và cơ chế truyền tải.

Khi cấu hình Spring AI MCP Client/Server, cần chọn các phiên bản thư viện tương thích, transport thích hợp và khả năng hỗ trợ thực tế của hai đầu. Tên starter, thuộc tính cấu hình và API Java có thể thay đổi theo bản Spring AI; hợp đồng JSON-RPC trong ví dụ là căn cứ để quan sát hành vi ở mức giao thức.

## 8. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Gửi `tools/call` nhưng không nhận kết quả | Request có `id` không? Kết nối và timeout còn hoạt động không? | Gửi request hợp lệ có ID; kiểm tra transport và log tương quan |
| Nhận response nhưng hiển thị kết quả cho sai thao tác | Response `id` có được ghép với đúng request không? | Ghép theo ID, không theo thứ tự nhận |
| Server trả `-32601` | `method` có đúng và được hỗ trợ không? | Kiểm tra tên method, trạng thái khởi tạo và capability |
| Server trả `-32602` | `params`/`arguments` có khớp schema không? | Đối chiếu `inputSchema` từ `tools/list` |
| Response có `result.isError: true` | Công cụ báo lỗi nghiệp vụ gì? | Xử lý như lỗi thực thi công cụ; xem `content` để chẩn đoán |
| Client không thấy công cụ mới | Server có hỗ trợ `listChanged` và đã gửi notification? | Xử lý notification rồi yêu cầu `tools/list` lại |
| Hai bên hiểu method khác nhau | Phiên bản MCP đã thương lượng là gì? | Kiểm tra `initialize`, capability và tương thích thư viện |
| Server stdio không phân tích được thông điệp | Có log hoặc banner lẫn vào `stdout` không? | Để `stdout` dành riêng cho giao thức; đưa log ra `stderr` |

Khi ghi log để chẩn đoán, nên giữ `method`, `id`, thời gian gửi/nhận, loại lỗi và tên công cụ, đồng thời che token, thông tin đăng nhập và dữ liệu nhạy cảm trong `params` hoặc `content`.

## 9. Tự kiểm tra

**Tình huống A.** Bạn nhận bản tin `{"jsonrpc":"2.0","method":"notifications/tools/list_changed"}`. Có nên đợi response mang ID không?

**Đáp án:** Không. Đây là notification vì không có `id`; client có thể chủ động gọi `tools/list` bằng một request mới nếu cần cập nhật.

**Tình huống B.** Client gửi request `id: 7` và `id: 8`, server trả response `id: 8` trước. Có phải giao thức bị lỗi?

**Đáp án:** Không. Xử lý song song có thể đảo thứ tự hoàn tất; dùng `id` để ghép response chính xác.

**Tình huống C.** `tools/call` trả response có `result.isError: true`. Có nên ghi nhận đây là `-32603 Internal error`?

**Đáp án:** Không được suy ra như vậy. `isError` báo lỗi tại tầng thực thi công cụ; `-32603` chỉ có ý nghĩa nếu response chứa đối tượng `error` với `code` tương ứng.

**Tình huống D.** Hai bên đều dùng `"jsonrpc":"2.0"` nhưng vẫn không gọi được tool. Vì sao?

**Đáp án:** Cùng dùng JSON-RPC 2.0 chưa bảo đảm tương thích MCP. Cần kiểm tra phiên bản MCP được thương lượng khi `initialize`, khả năng server công bố, schema đối số, vòng đời khởi tạo và transport.

## Ghi nhớ

Request có `id` và mong đợi response; response dùng chính `id` để tương quan và mang `result` **hoặc** `error`; notification không có `id` và không có response. Trong Spring AI MCP, ba loại thông điệp này là nền tảng để tìm công cụ, gọi công cụ, xử lý lỗi và duy trì hợp đồng giữa MCP Client với MCP Server qua các phiên bản và transport.
