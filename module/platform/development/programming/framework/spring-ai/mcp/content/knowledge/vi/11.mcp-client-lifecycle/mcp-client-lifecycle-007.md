# Liệt kê công cụ và gọi tools/call với arguments hợp lệ

> **Chương:** Xây dựng MCP Client và quản lý vòng đời  
> **Module:** `SPRING_AI_MCP`  
> **Bối cảnh:** Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI khám phá **tools**, **resources** và **prompts** qua hợp đồng chung. Bài học tập trung vào nhiệm vụ cụ thể của **MCP Client**: kết nối đúng server, **liệt kê các tool**, hiểu `inputSchema`, xây `arguments` hợp lệ, thực hiện `tools/call` và xử lý phản hồi/lỗi trước khi đưa kết quả vào `ChatClient`.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vòng đời MCP Client từ kết nối/khám phá capabilities đến `tools/list`, `tools/call` và đóng tài nguyên khi cần.
2. Đọc danh sách tool gồm `name`, `description`, `inputSchema`, `outputSchema` và metadata có liên quan, kể cả trường hợp phân trang.
3. Phân biệt **metadata JSON Schema** với **giá trị arguments** thực sự được gửi khi gọi tool.
4. Tạo object `arguments` đúng kiểu, đúng trường bắt buộc, đúng ràng buộc; không tự bịa ID, không ép mọi dữ liệu về string.
5. Gọi `McpSyncClient` hoặc `McpAsyncClient` trong MCP Java SDK và hiểu điểm khác với API client modern.
6. Xử lý `CallToolResult.content`, `structuredContent`, `isError`, lỗi JSON-RPC, lỗi HTTP/transport và timeout.
7. Đưa MCP tools vào `ChatClient` qua `ToolCallbackProvider`, đồng thời kiểm tra ranh giới blocking, identity và danh mục theo quyền.
8. Thiết kế kiểm thử tích hợp và kịch bản lỗi để chứng minh tool đã được tìm thấy, được gọi với arguments đúng và có kết quả đáng tin.

## 1. Bài toán: từ câu hỏi người dùng tới tool call có kiểm soát

Một trợ lý hỗ trợ khách hàng nhận câu hỏi:

> “Đơn DH-42 đang giao đến đâu?”

Mô hình không thể tự biết trạng thái đơn hàng hiện tại. Ứng dụng có một MCP Server công bố tool `get_order_delivery_status`. MCP Client cần:

1. Kết nối tới MCP Server theo **transport/protocol revision** đã cấu hình.
2. Khám phá server có công bố `tools` không.
3. Gọi `tools/list` để biết tool name, mô tả, input schema.
4. Chọn đúng tool (hoặc để mô hình đề nghị chọn), rồi tạo arguments `{"orderId":"DH-42"}`.
5. Kiểm tra arguments và quyền trước khi thực thi.
6. Gọi `tools/call`, phân biệt kết quả hợp lệ và lỗi.
7. Cung cấp dữ liệu đã xác minh cho model/`ChatClient` hoặc trả lời “không thể tra cứu” nếu thất bại.

```mermaid
flowchart TD
    U["Người dùng: DH-42 đang ở đâu?"] --> H["Spring AI Host / ChatClient"]
    H --> C["MCP Client"]
    C --> D["Discovery: tools/list"]
    D --> V{"Có tool và schema phù hợp?"}
    V -->|"Không"| N["Không gọi; hỏi làm rõ / báo thiếu khả năng"]
    V -->|"Có"| A["Tạo arguments từ dữ liệu được phép"]
    A --> G{"Đúng JSON Schema và policy?"}
    G -->|"Không"| N
    G -->|"Có"| T["tools/call"]
    T --> R{"CallToolResult hay lỗi?"}
    R -->|"Thành công"| S["Kiểm tra, làm sạch, đưa kết quả tới host"]
    R -->|"Lỗi"| E["Phân loại lỗi; không bịa trạng thái"]
    S --> H
    E --> H
```

**Nguyên tắc trung tâm:** `tools/list` nói *server công bố công cụ nào và nhận tham số có dạng gì*; `tools/call` nói *hãy thực hiện công cụ cụ thể với những giá trị này*. Thấy tên tool trong danh mục **không đồng nghĩa** user hiện tại có quyền gọi, cũng không bảo đảm arguments mà model phát ra đúng.

## 2. Các lớp trong đường đi của một lần gọi

```text
Người dùng / API request
    ↓
ChatClient / ChatModel / tool orchestrator
    ↓
Spring AI ToolCallbackProvider (adapter)
    ↓
MCP Client (sync hoặc async; legacy hoặc modern)
    ↓
MCP transport (stdio / Streamable HTTP / transport được hỗ trợ)
    ↓
MCP Server: nhận JSON-RPC tools/list, tools/call
    ↓
Tool handler → Spring service → REST/DB
    ↓
CallToolResult → ChatClient → model → người dùng
```

Cần phân biệt:

| Khái niệm | Vai trò |
|---|---|
| **`tools/list`** | Discovery danh sách tool khả dụng và metadata để lựa chọn/thực thi |
| **`tools/call`** | Yêu cầu thực thi một tool đã xác định bằng `name` và `arguments` |
| **`ToolCallbackProvider`** | Adapter ở Spring AI host để runtime thấy các tool MCP dưới dạng callbacks |
| **`ChatClient`** | Điều phối trao đổi với mô hình; không phải MCP Client |
| **MCP transport** | Cách các JSON-RPC messages đi qua process/HTTP |
| **JSON Schema** | Ràng buộc hình dạng arguments, **không phải** business authorization |
| **MCP Server** | Nơi xác thực quyền, validation, thực thi nghiệp vụ và trả kết quả |

Ứng dụng có thể gọi `tools/call` trực tiếp bằng Java mà **không có mô hình ngôn ngữ**. Ngược lại, khi dùng `ChatClient`, model có thể đề nghị tool call nhưng runtime và server vẫn là nơi quyết định thực thi có được phép hay không.

## 3. Vòng đời client: chọn revision trước khi gọi `tools/list`

MCP Java SDK hỗ trợ hai thế hệ giao thức với **API khác nhau**, không nên trộn lẫn:

| Khía cạnh | Legacy (2025-11-25 và các revision trước) | Modern (2026-07-28) |
|---|---|---|
| Khởi động | Client `initialize()`, thương lượng version/capabilities | Stateless, không làm `initialize()` handshake |
| Khám phá server | `InitializeResult` / capabilities | `server/discover` |
| Danh sách công cụ | `listTools()`, có thể dùng cursor | `listTools().list()` hoặc `tools().list()` |
| Gọi công cụ | `callTool(CallToolRequest)` | `tool(name).arguments(...).call()` |
| Package Java SDK | `io.modelcontextprotocol.client` (legacy) | `io.modelcontextprotocol.modern.client` |
| Request metadata | Theo lifecycle/transport legacy | Yêu cầu `_meta` theo revision modern |
| Session | Client duy trì protocol session | Mỗi request độc lập, không protocol session |
| Phân trang và cache | Cursor, list-change notification theo legacy | Cursor, `ttlMs`/`cacheScope`, listen/invalidation theo modern |

`server.version` là version sản phẩm server, **không phải** MCP protocol revision. `spring.ai.mcp.client.type=SYNC`/`ASYNC` lại là kiểu API thực thi, cũng không phải revision.

Ở Spring AI MCP Client starter, các kết nối HTTP có thể chỉ định `protocol: MODERN` khi dùng SDK/starter có hỗ trợ; không đặt thuộc tính này thì thường là **legacy** theo tài liệu starter tương ứng. `stdio` qua starter tiêu chuẩn thường là legacy; muốn modern qua transport khác cần cấu hình cụ thể theo SDK.

**Quy tắc:** Trước khi copy code `initialize()` hay `client.tool(...).call()`, xác định chính xác package SDK, protocol revision của server và version Spring AI BOM. Các phần tiếp theo giải thích ý nghĩa chung; ví dụ Java ghi rõ thế hệ API.

## 4. `tools/list`: yêu cầu khám phá, không chạy nghiệp vụ

Trong MCP legacy, client gửi JSON-RPC request:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Ví dụ response:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "get_order_delivery_status",
        "title": "Kiểm tra vận chuyển",
        "description": "Chỉ đọc trạng thái vận chuyển của một đơn hàng có mã orderId. Không hủy hoặc sửa đơn.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^DH-[0-9]{1,8}$",
              "description": "Mã đơn chính xác, ví dụ DH-42."
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      },
      {
        "name": "search_orders",
        "description": "Tìm các đơn được phép xem theo trạng thái và giới hạn kết quả.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "status": {
              "type": "string",
              "enum": ["PENDING", "PAID", "CANCELLED"]
            },
            "pageSize": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100,
              "default": 20
            }
          },
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Đoạn trên là **ví dụ toàn bộ JSON-RPC response legacy**. Một server có thể công bố ít hơn, nhiều hơn hoặc không có tool nào; `tools` có thể là mảng rỗng. `title` và một số metadata khác là tùy chọn. Với modern, response `tools/list` có thêm trường/cơ chế khác như `resultType` và cache hints; không dùng nguyên payload legacy để tự xây modern request.

### 4.1. Đọc những gì từ metadata?

- `name`: tên **chính xác** để gọi tool, phân biệt chữ hoa/thường và định tuyến tới server đã công bố.
- `description`: hướng dẫn lúc nào nên dùng, giới hạn, tác dụng phụ và ý nghĩa kết quả; metadata không đáng tin nếu lấy từ server không đáng tin.
- `inputSchema`: JSON Schema mô tả object arguments; đây là contract quan trọng nhất trước khi build request.
- `outputSchema` nếu có: mô tả structured result dự kiến, cho phép client kiểm tra kết quả theo schema.
- `annotations` nếu có: thông tin gợi ý hành vi như chỉ đọc, không mang tính cưỡng chế bảo mật.
- `nextCursor` ở result nếu có: cần đọc trang kế tiếp.
- `icons`, `title` nếu có: phục vụ UI, không phải điều kiện thực thi.

### 4.2. Tên tool phải được định tuyến đúng server

Trong một MCP Server, tool name cần độc nhất. Nhưng hai server khác nhau đều có thể công bố `search_orders`. Nếu host hợp nhất danh sách, nó phải có cách phân biệt **kết nối nguồn**; ví dụ prefix tool name bằng tên server hoặc dùng metadata mapping. Chỉ đổi tên hiển thị trong UI mà không đổi routing có thể gọi nhầm server.

Spring AI MCP Client starter hỗ trợ tùy chỉnh prefix/filter của tool callbacks ở các phiên bản mới. Hãy kiểm tra callbacks thực tế mà `ChatClient` nhận, nhất là khi có nhiều kết nối.

## 5. Đọc toàn bộ danh sách: cursor, cache và cập nhật

`tools/list` hỗ trợ phân trang. Nếu response `result.nextCursor` không rỗng, client cần gửi lại:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {
    "cursor": "opaque-cursor-from-previous-page"
  }
}
```

`cursor` là **opaque token** do server trả; không đoán, không lấy từ số trang tự nghĩ ra. Khi server có nhiều trang:

- Gộp danh sách tool theo đúng thứ tự/chính sách ứng dụng.
- Phát hiện cursor lặp hoặc số trang vượt ngưỡng để tránh vòng lặp vô hạn nếu server lỗi.
- Không coi trang đầu tiên là catalog đầy đủ nếu còn `nextCursor`.
- Với catalog theo quyền, không chia sẻ danh sách của user A cho user B.

### 5.1. Java SDK legacy: đọc tất cả trang

```java
// Minh họa API legacy MCP Java SDK hiện đại.
// Giả định client đã initialize hoặc được starter quản lý lifecycle.
List<McpSchema.Tool> allTools = new ArrayList<>();
String cursor = null;

do {
    McpSchema.ListToolsResult page = client.listTools(cursor);
    allTools.addAll(page.tools());
    cursor = page.nextCursor();
} while (cursor != null);

// Sau đó tìm tool phù hợp theo name và kiểm tra schema.
```

Ở một số version legacy, `client.listTools()` lấy trang đầu hoặc có variant overload; ví dụ dùng `listTools(cursor)` theo tài liệu SDK hiện đại. Khi copy vào dự án, xác nhận imports và method signatures bằng BOM đã khóa.

### 5.2. Java SDK modern: toàn bộ danh sách

```java
// MCP Java SDK modern 2026-07-28.
var result = modernClient.listTools().list();
var tools = result.tools(); // Đã đi qua danh sách các trang theo SDK.
```

Modern client có thể cache danh sách tool theo `ttlMs` và `cacheScope`. Có API `skipCache()` để làm mới khi cần, hoặc listen stream để nhận thay đổi danh mục nếu server/client hỗ trợ. Không dùng cache cũ sau khi quyền hoặc danh sách server thay đổi mà chưa kiểm tra chính sách cache.

### 5.3. Danh mục theo user và thông tin quyền

Đây là chi tiết thiết kế hệ thống nhiều người dùng:

- Legacy Spring AI starter có thể tạo **client singleton theo connection**, với một MCP session và một lần discovery khi khởi tạo. Danh sách tool có thể phản ánh identity lúc kết nối, không nhất thiết là identity từng người gọi sau này.
- Modern client của MCP Java SDK đại diện cho một caller; Spring AI starter có `client-scope=PER_REQUEST`/`SHARED`/`CUSTOM` ở các version hỗ trợ modern. `PER_REQUEST` phù hợp khi catalog khác nhau theo user.
- Một callback provider có thể cache tool definitions; kiểm tra cache theo identity và revision.
- Dù tool được thấy trong `tools/list`, **server vẫn phải kiểm tra quyền ngay khi `tools/call`**, vì quyền có thể thay đổi sau discovery.

Không đưa bearer token vào một field mutable trong singleton client/provider dùng chung giữa users. Identity đi qua request/transport context có cơ chế rõ và an toàn.

## 6. `inputSchema`: bản hợp đồng cho `arguments`

Điểm quan trọng nhất trước khi gửi `tools/call` là hiểu **`inputSchema`**. Theo MCP Tools, đây là một JSON Schema object. Không phải mô tả tự do để mô hình đoán định dạng.

Ví dụ cho tool đọc một đơn:

```json
{
  "type": "object",
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^DH-[0-9]{1,8}$"
    },
    "includeHistory": {
      "type": "boolean",
      "default": false
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

Một `arguments` hợp lệ:

```json
{
  "orderId": "DH-42",
  "includeHistory": false
}
```

Một `arguments` hợp lệ khác chỉ có `orderId` vì `includeHistory` không bắt buộc:

```json
{
  "orderId": "DH-42"
}
```

**Không hiểu lầm `default`:** JSON Schema cung cấp annotation giá trị mặc định, nhưng không bảo đảm mọi client validator tự chèn field. MCP Server cần tự xử lý default khi field vắng mặt.

### 6.1. Các keyword có tác dụng thường gặp

| Keyword | Ý nghĩa | Lỗi dễ gặp |
|---|---|---|
| `type` | Kiểu dữ liệu JSON | Gửi `"5"` thay vì số nguyên `5` |
| `properties` | Các trường được phép/được mô tả | Gửi `id` trong khi schema đòi `orderId` |
| `required` | Các trường bắt buộc ở object cấp hiện tại | Bỏ qua `orderId` và tự bịa thông tin để điền |
| `enum` | Tập giá trị cho phép | `"delivered"` trong khi chỉ chấp nhận `"DELIVERED"` |
| `pattern` | Regex chuỗi | `"42"` không khớp `^DH-[0-9]+$` |
| `minimum`/`maximum` | Miền số | `pageSize=5000` |
| `minLength`/`maxLength` | Độ dài string | Chuỗi rỗng hoặc quá dài |
| `additionalProperties` | Có cho phép field ngoài `properties` không | Chèn `userId` dù schema không cho |
| `items` | Schema của phần tử mảng | Gửi chuỗi thay vì mảng |
| `format` | Gợi ý/định dạng mở rộng như date | Tưởng mọi validator đều kiểm tra nghiêm |
| `oneOf`/`anyOf` | Ràng buộc các cấu trúc thay thế | Ghép fields không thỏa bất kỳ nhánh nào |

Theo MCP Tools revision 2025-11-25, nếu `$schema` không được khai báo, JSON Schema mặc định theo draft 2020-12; validator phải thực hiện phù hợp theo phiên bản. Một server có thể dùng draft khác khi khai báo rõ; client không nên giả định mọi provider hỗ trợ toàn bộ JSON Schema keywords như nhau.

### 6.2. `required` không đồng nghĩa chuỗi không rỗng

Schema `"required":["orderId"]` chỉ đòi field **tồn tại**. Để cấm `""`, bổ sung `minLength` hoặc `pattern`; để kiểm tra ID có tồn tại và user có quyền xem, vẫn cần business validation/authorization trên server.

### 6.3. Tool không nhận tham số

Một tool `get_server_time` có thể khai báo:

```json
{
  "type": "object",
  "additionalProperties": false
}
```

Khi gọi, dùng object rỗng `{}` hoặc cú pháp builder không đặt arguments theo đúng SDK. **Đừng gửi `"arguments":"{}"`** (string) hoặc `"arguments":[]` (array) nếu hợp đồng yêu cầu object. Giá trị vắng/`null` cho `arguments` chỉ nên được dùng khi server và revision hỗ trợ, và khi muốn không có đối số.

## 7. Phân biệt JSON types: không “string hóa” mọi arguments

MCP `tools/call` có trường `arguments` chứa **JSON object**. Mỗi property phải có kiểu phù hợp schema.

Ví dụ tool tìm kiếm:

```json
{
  "type": "object",
  "properties": {
    "status": {
      "type": "string",
      "enum": ["PENDING", "PAID", "CANCELLED"]
    },
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "includeArchived": {
      "type": "boolean"
    },
    "tags": {
      "type": "array",
      "items": {"type": "string"},
      "maxItems": 5
    }
  },
  "additionalProperties": false
}
```

Arguments hợp lệ:

```json
{
  "status": "PAID",
  "pageSize": 10,
  "includeArchived": false,
  "tags": ["vip", "online"]
}
```

Các lỗi sau **không được tự động sửa bằng suy đoán**:

```json
{
  "status": "paid",
  "pageSize": "10",
  "includeArchived": "false",
  "tags": "vip"
}
```

Ở đây `paid` không thuộc enum, `"10"` là string, `"false"` là string và `tags` không phải array. Một số serializers có thể coercion, nhưng để hợp đồng MCP vững chắc nên tạo JSON đúng schema và từ chối input không hợp lệ thay vì dựa vào coercion của backend.

Với `null`, chỉ gửi nếu schema chấp nhận `null` (ví dụ `type: ["string","null"]`). **Không** hiểu property optional đồng nghĩa giá trị `null` luôn được chấp nhận.

## 8. `tools/call`: gửi đúng tên và đúng object arguments

Ví dụ request legacy sau khi đã xác nhận có tool `get_order_delivery_status`:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

Trường `params.name` phải đúng với tên tool được **server đang kết nối** công bố, không phải nhãn do client tự hiển thị. Trường `params.arguments` được kiểm tra theo `inputSchema` của tool ấy.

Phân biệt ba kiểu lỗi:

```json
{
  "jsonrpc": "2.0",
  "id": 4,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "42"
    }
  }
}
```

`"42"` sai `pattern`, nên phía caller cần phát hiện nếu có validation client, hoặc server từ chối trước/ở business handler.

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": {
      "orderId": "DH-42",
      "customerId": "someone-else"
    }
  }
}
```

`customerId` không được phép vì `additionalProperties:false`. Dù schema cho phép một trường định danh khách hàng, **phân quyền không được dựa trên ID do model tự gửi**. Server phải dùng danh tính đã được xác thực qua transport/context.

```json
{
  "jsonrpc": "2.0",
  "id": 6,
  "method": "tools/call",
  "params": {
    "name": "get_order_delivery_status",
    "arguments": []
  }
}
```

`arguments` là mảng chứ không phải object; payload sai hợp đồng. Một lỗi cấu trúc như vậy có thể được server báo bằng JSON-RPC error.

### 8.1. Ai quyết định gọi tool?

MCP coi tools là khả năng mà model có thể yêu cầu, nhưng **không bắt buộc** phải cho model tự quyết định mọi thao tác. Các cách dùng hợp lệ:

- Ứng dụng gọi trực tiếp `McpSyncClient.callTool()` theo một workflow xác định.
- `ChatClient`/model chọn tool từ danh sách được phép, runtime gọi callback.
- UI hiển thị tool/arguments để người dùng xác nhận trước khi thực thi.
- Ứng dụng chỉ cung cấp allowlist tools theo role hoặc use case.

Đối với thao tác tạo đơn, hủy đơn, gửi email hoặc hoàn tiền, **chấp thuận của người dùng và policy** quan trọng hơn việc arguments hợp JSON Schema. Một request hoàn toàn hợp schema vẫn có thể bị từ chối do thiếu quyền hay thiếu confirmation.

## 9. MCP Java SDK legacy: list và call đồng bộ

Ví dụ sử dụng **legacy MCP Java SDK**. Transport được tạo bằng lớp phù hợp stdio/HTTP, có thể do Spring AI starter quản lý. Phần code dưới đây tập trung vào lời gọi client; các imports và builder transport phải khớp version BOM.

```java
// Legacy MCP Java SDK — pseudo-code gần chữ ký SDK 2.2.x.
// "transport" là McpClientTransport tương thích, được tạo trước.
McpSyncClient client = McpClient.sync(transport)
        .requestTimeout(Duration.ofSeconds(5))
        .build();

try {
    // Chỉ legacy mới có initialize handshake.
    McpSchema.InitializeResult init = client.initialize();

    McpSchema.ListToolsResult listed = client.listTools();
    boolean exists = listed.tools().stream()
            .anyMatch(tool -> "get_order_delivery_status"
                    .equals(tool.name()));
    if (!exists) {
        throw new IllegalStateException("Tool chưa được công bố");
    }

    McpSchema.CallToolRequest request =
            McpSchema.CallToolRequest
                    .builder("get_order_delivery_status")
                    .arguments(Map.of("orderId", "DH-42"))
                    .build();

    McpSchema.CallToolResult result = client.callTool(request);
    if (Boolean.TRUE.equals(result.isError())) {
        throw new IllegalStateException(
                "Tool thực thi lỗi: " + summarizeSafely(result));
    }

    handleToolResult(result);
} finally {
    client.closeGracefully();
}
```

Các helpers `summarizeSafely` và `handleToolResult` là logic ứng dụng, cần implement. Nếu `tools/list` có nhiều trang, đoạn `listed.tools()` chỉ từ một trang có thể chưa đủ; nên thay bằng vòng cursor ở mục 5.

**Vòng đời:** Đoạn code chủ ý tạo client thủ công và đóng sau ví dụ. Trong ứng dụng Spring Boot dùng starter, client thường là bean do Spring quản lý và được **tái sử dụng theo kết nối**. Không khởi tạo và đóng client cho từng tool call khi starter đã làm điều đó. Không gọi `initialize()` tùy tiện trên mỗi request business.

### 9.1. Tách lớp chọn tool và lớp thực thi

Một service thực tế nên có ranh giới:

```text
ToolCatalogService:
  - lấy danh sách tool
  - lọc theo allowlist và role
  - tra metadata/name/schema

ArgumentPolicy:
  - tạo arguments từ input đáng tin
  - validate JSON Schema và business constraints

ToolExecutor:
  - gọi đúng MCP Client/server
  - đặt timeout, correlationId, identity
  - phân loại CallToolResult và exceptions
```

Không cho một đoạn mã tùy ý chạy `client.callTool(new CallToolRequest(userProvidedToolName, arbitraryMap))` nếu tool name/arguments đến từ input không kiểm soát. Với hệ thống nhiều server, lưu nguồn kết nối của mỗi tool trong catalog để tránh định tuyến sai.

## 10. MCP Java SDK legacy: lời gọi bất đồng bộ

`McpAsyncClient` cung cấp Reactor `Mono`. Khi cần phối hợp I/O từ nhiều nguồn, có thể xử lý không giữ thread chờ cho từng tool.

```java
// Legacy MCP Java SDK async — minh họa Reactor chain.
// "client" đã được thiết lập và initialized theo lifecycle của SDK.
Mono<McpSchema.CallToolResult> result =
        client.listTools()
              .flatMap(list -> {
                  boolean exists = list.tools().stream()
                      .anyMatch(t -> "get_order_delivery_status"
                          .equals(t.name()));
                  if (!exists) {
                      return Mono.error(
                          new IllegalStateException("Tool không tồn tại"));
                  }

                  McpSchema.CallToolRequest request =
                      McpSchema.CallToolRequest
                          .builder("get_order_delivery_status")
                          .arguments(Map.of("orderId", "DH-42"))
                          .build();
                  return client.callTool(request);
              })
              .timeout(Duration.ofSeconds(4));
```

Giả định `listTools()` trong ví dụ trả một trang đủ dùng, và arguments đã được validation ở lớp trước đó; nếu server trả cursor, client phải phân trang.

Không gọi `.block()` trong Netty event loop; nếu một adapter `ToolCallback` cuối cùng cần giá trị ngay, có thể có **blocking boundary** ngay cả khi SDK client async. Đo thread/adapter thay vì suy ra non-blocking từ tên `McpAsyncClient`.

Với Reactor, Publisher có thể chỉ thực thi khi được subscribe. Hãy để Spring WebFlux/host quản lý subscription khi có thể; không gọi `subscribe()` tự do rồi trả về “thành công” trước lúc tool hoàn tất.

## 11. MCP Java SDK modern: request specs khác legacy

Với **MCP Java SDK modern 2026-07-28**, không dùng `client.initialize()` và không dùng `CallToolRequest` legacy. Ví dụ HTTP client modern:

```java
// MCP Java SDK modern 2026-07-28.
// Import classes từ io.modelcontextprotocol.modern.*.
HttpClientMcpTransport transport =
        HttpClientMcpTransport
            .builder("http://localhost:8081/mcp")
            .build();

McpSyncClient client = McpClient.sync(transport)
        .clientInfo(
            Implementation.builder("orders-client", "1.0.0").build())
        .build();

// listTools().list() thu toàn bộ các trang theo client SDK.
var listed = client.listTools().list();

boolean available = listed.tools().stream()
        .anyMatch(t -> "get_order_delivery_status".equals(t.name()));
if (!available) {
    throw new IllegalStateException("Không có tool được phép");
}

var result = client.tool("get_order_delivery_status")
        .arguments(Map.of("orderId", "DH-42"))
        .call();

if (Boolean.TRUE.equals(result.isError())) {
    // Tool execution failed; xử lý riêng, không tự retry.
}
```

Ở modern, một client không cần `close` như legacy; **transport có lifecycle riêng** do bên tạo quản lý và có thể được chia sẻ. Modern client rẻ để tạo, đại diện cho một caller; không dùng một client có catalog private cache cho nhiều người dùng trái policy.

Modern async tương ứng:

```java
Mono<CallToolResult> result = modernClient
        .listTools().list()
        .flatMap(listed -> {
            boolean exists = listed.tools().stream().anyMatch(
                tool -> "get_order_delivery_status".equals(tool.name()));
            if (!exists) {
                return Mono.error(
                    new IllegalArgumentException("Tool không tồn tại"));
            }
            return modernClient.tool("get_order_delivery_status")
                    .arguments(Map.of("orderId", "DH-42"))
                    .call();
        });
```

Không kết hợp class `io.modelcontextprotocol.client.McpSyncClient` legacy với method `tool(...).call()` modern; cùng tên client nhưng package khác và semantics khác.

### 11.1. Trường `resultType` trong modern

Ở modern, kết quả thành công thường có `"resultType":"complete"`; một số luồng có thể trả `"resultType":"input_required"` để yêu cầu bổ sung đầu vào, theo cơ chế nhiều lượt. Host phải quyết định cách xin input an toàn và có timeout; không tự coi `input_required` là hoàn tất rồi trả lời người dùng.

Ví dụ JSON-RPC legacy ở mục 8 **không** bao gồm `_meta` modern bắt buộc; khi dùng Java SDK modern, để client xây metadata/header theo spec thay vì tự tay tạo một JSON-RPC request thiếu trường.

## 12. Spring AI MCP Client Starter: tự quản lý kết nối và discovery

Với Spring Boot, thường không cần tạo `McpSyncClient` bằng tay. Starter tự tạo clients, quản lý kết nối, initialization nếu được bật, và cung cấp tool callbacks.

Đoạn dependency Maven:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-bom</artifactId>
      <version>${spring-ai.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
  </dependency>
</dependencies>
```

`spring-ai.version` phải được đặt thành một version cụ thể tương thích Spring Boot và MCP Java SDK. Đoạn XML là trích dependency, chưa phải `pom.xml` chạy đầy đủ. Khi cần transport WebFlux, dùng starter WebFlux tương ứng thay cho starter tiêu chuẩn, theo compatibility của release.

### 12.1. Cấu hình Spring Boot

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        name: orders-assistant-client
        version: 1.0.0
        type: SYNC
        initialized: true
        request-timeout: 5s
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
              endpoint: /mcp
```

Giải thích:

- `type: SYNC` làm starter tạo client sync cho các connections được cấu hình. Một starter instance thường không trộn SYNC/ASYNC tùy ý.
- `initialized: true` áp dụng tới **legacy** client. Với modern, không có `initialize` handshake tương ứng.
- `request-timeout` giới hạn thời gian một MCP request; **connect timeout** của transport và timeout toàn workflow có thể là những ngưỡng khác.
- `toolcallback.enabled` cho phép tích hợp tools thành callbacks Spring AI; vẫn phải **đăng ký provider cho ChatClient**.
- `url` là base URL, `endpoint` là suffix trong starter; ví dụ này ghép thành `http://localhost:8081/mcp`. Không để `url` đã chứa `/mcp` rồi thêm `endpoint=/mcp` gây path nhân đôi.
- Không đặt bearer token vào YAML rồi commit lên repository.

### 12.2. Một connection modern nếu server hỗ trợ

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders-modern:
              url: https://mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

Đây là cấu hình **theo các phiên bản Spring AI hỗ trợ MCP 2026-07-28 modern**. `PER_REQUEST` tạo client theo request khi giải quyết tools, phù hợp trường hợp danh mục tool/identity khác nhau giữa users; phải truyền xác thực per request đúng cách. Không thêm `protocol: MODERN` nếu server chỉ hỗ trợ legacy.

Với nhiều connections, đặt tên riêng `orders`, `billing`, `docs` để dễ theo dõi. Không giả định mọi server đều an toàn để dùng và không đưa toàn bộ tools từ tất cả server vào `ChatClient` khi chức năng không cần.

## 13. Đưa tools đã khám phá vào `ChatClient`

Khi `spring.ai.mcp.client.toolcallback.enabled=true`, Spring AI MCP starter có thể cung cấp `SyncMcpToolCallbackProvider` hoặc `AsyncMcpToolCallbackProvider`, tùy client type. Provider biến danh sách MCP tools thành callbacks có tên, description, JSON schema và logic gọi tới MCP Client.

Ví dụ bean wiring:

```java
// Ví dụ Spring AI host. Chọn provider theo starter/type đang dùng.
@Bean
ChatClient supportAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks
) {
    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

**Không mặc định** việc starter tạo MCP Client sẽ tự gắn tools vào mọi `ChatClient`. Cần đăng ký provider/callbacks ở đúng builder hoặc request.

### 13.1. Chọn provider thay vì chụp snapshot callback từ sớm

Nếu danh sách tools có thể thay đổi, hoặc modern client scope phụ thuộc từng user, ưu tiên truyền **`ToolCallbackProvider`** theo API mà `ChatClient` hỗ trợ, thay vì gọi `getToolCallbacks()` một lần lúc startup rồi lưu mảng không đổi. Việc chụp snapshot quá sớm có thể khiến client truy cập server, tạo session/cache dưới sai identity hoặc mất khả năng phản ánh catalog mới.

Với modern connection kiểu `PER_REQUEST`, danh sách có thể được giải quyết theo caller hiện tại; kiểm tra cách giữ security context cả lúc giải quyết tools và lúc thực thi tool callback (có thể chạy ở scheduler thread khác).

### 13.2. Model không nhất thiết gọi tool

`ChatClient` có thể gửi tool definitions tới model, nhưng model được quyền **không chọn tool** khi câu hỏi không cần truy vấn. Bài kiểm thử phải tách:

- **Tool đã được discover?** `tools/list` có trả tên đúng không?
- **Tool đã được đưa cho model?** Callbacks đã đăng ký chưa?
- **Model có đề nghị gọi tool?** Trong trace có tool request không?
- **Callback có gọi MCP?** Có `tools/call` thật và response tương ứng không?
- **Câu trả lời có dựa vào kết quả tool?** Model có bịa khi tool lỗi không?

Khi cần workflow chắc chắn gọi một tool theo quy tắc nghiệp vụ, ứng dụng có thể gọi MCP Client trực tiếp thay vì trông đợi model chọn tool ngẫu nhiên.

## 14. `CallToolResult`: thành công không chỉ là HTTP 200

Một request `tools/call` hợp lệ có thể trả một kết quả văn bản:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"orderId\":\"DH-42\",\"deliveryStatus\":\"IN_TRANSIT\",\"updatedAt\":\"2026-11-28T08:00:00Z\"}"
      }
    ],
    "structuredContent": {
      "orderId": "DH-42",
      "deliveryStatus": "IN_TRANSIT",
      "updatedAt": "2026-11-28T08:00:00Z"
    },
    "isError": false
  }
}
```

Đây là hình dạng ví dụ **legacy**; server có thể chỉ trả `content` mà không có `structuredContent`. Nếu tool có `outputSchema` và trả structured data, server phải tuân theo output schema, còn client nên kiểm tra khi dùng kết quả có cấu trúc. Không đánh đồng MCP `structuredContent` với “structured output mode” của model.

### 14.1. Những kiểu content có thể gặp

| Loại | Nội dung | Cách xử lý |
|---|---|---|
| `text` | Chuỗi plain text, Markdown hoặc JSON text | Parse có kiểm soát nếu là JSON; giới hạn độ dài |
| `image` | Base64 data và MIME type | Chỉ chuyển vào pipeline image hỗ trợ; không nối vào prompt text |
| `audio` | Base64 và media type | Xử lý bằng pipeline/audio model phù hợp |
| `resource_link` | URI trỏ tới resource | Kiểm tra quyền trước khi đọc; không tự fetch URI tùy ý |
| `resource` | Nội dung resource nhúng | Giới hạn kích thước, xác minh nguồn/format |
| `structuredContent` | JSON object có cấu trúc | Validate output schema nếu server công bố |

`content` có thể là **danh sách nhiều phần tử**, không nên lấy `content.get(0).text()` rồi giả định mọi kết quả là một chuỗi. Cần xét kiểu từng content item và lọc theo mục tiêu của ứng dụng.

### 14.2. `isError=true` là lỗi thực thi tool

Ví dụ response:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Mã orderId không hợp lệ, yêu cầu dạng DH-<số>."
      }
    ],
    "isError": true
  }
}
```

Đây là một **`CallToolResult` hợp lệ** nhưng nghiệp vụ báo lỗi. Client phải kiểm tra `isError`, không coi HTTP 200/JSON-RPC `result` nghĩa là tool thành công.

Trong nhiều trường hợp, có thể chuyển thông điệp lỗi tool đã được làm sạch trở lại model để model hỏi lại tham số. Nhưng không được đưa stack trace, token, dữ liệu nội bộ hoặc thông điệp từ server không đáng tin với vai trò chỉ thị ưu tiên cao hơn.

### 14.3. Lỗi JSON-RPC khác với tool error

Ví dụ gọi tên công cụ không tồn tại có thể trả:

```json
{
  "jsonrpc": "2.0",
  "id": 8,
  "error": {
    "code": -32602,
    "message": "Unknown tool: non_existent_tool"
  }
}
```

Lỗi `error` nằm ngoài `result`, thuộc giao thức. Khi nhận lỗi HTTP `401`/`403`, vấn đề có thể ở authentication/authorization trước khi vào tool handler. Khi timeout/connection refused, không có một `CallToolResult` hợp lệ để xem `isError`.

**Vì vậy phải phân biệt ít nhất ba lớp:**

1. **Transport/security**: DNS, TCP, TLS, HTTP status, bearer token, proxy.
2. **MCP/JSON-RPC**: method không tồn tại, request sai cấu trúc, revision/session không khớp.
3. **Tool execution**: validation, business rule, backend lỗi — biểu diễn bằng `CallToolResult.isError` khi server xử lý theo cơ chế này.

## 15. Client-side validation: bảo vệ trước khi gửi

Dù MCP Server là nơi **phải kiểm tra đầu vào và quyền**, MCP Client vẫn nên validation để tránh network round-trip vô ích và phát hiện lỗi ở host/model sớm.

Thiết kế một lớp ứng dụng:

```java
public record PlannedToolCall(
        String serverConnection,
        String toolName,
        Map<String, Object> arguments
) {}
```

Một luồng validation điển hình:

```text
PlannedToolCall
  → Chọn server connection được allowlist
  → Tìm tool name trong catalog của connection đó
  → Lấy inputSchema đang hợp lệ cho caller
  → Validate arguments là object và đúng schema
  → Kiểm tra policy: read-only? cần xác nhận? quyền?
  → Gửi MCP tools/call
  → Kiểm tra result và output schema
```

Với JSON Schema, có thể sử dụng một validator chuẩn tương thích draft mà server khai báo, thay vì tự viết chuỗi `if` cho mọi keyword. MCP Java SDK legacy hiện hỗ trợ cấu hình JSON Schema validation/caching ở các API nhất định, nhưng cơ chế và phạm vi validation có thể khác theo version. **Không dựa duy nhất vào validation của model hoặc SDK để thực thi authorization.**

### 15.1. Không tự bịa tham số thiếu

Người dùng nói: “Kiểm tra đơn hàng của tôi,” nhưng không có mã đơn. Nếu schema yêu cầu `orderId` thì:

- Hỏi mã đơn; hoặc
- Sử dụng một tool `list_customer_orders` theo quyền để xác định đơn; hoặc
- Từ chối tra cứu cho đến khi có căn cứ.

Không tự tạo `DH-42` chỉ vì đây là ví dụ trong description của tool. Tương tự, `"default"` trong JSON Schema không cho phép suy đoán một account ID hoặc ngày giao hàng không có nguồn.

### 15.2. Không chấp nhận arguments do model tạo như dữ liệu tin cậy

Model có thể sinh JSON hợp schema nhưng sai ý định người dùng, chèn email của người khác hoặc sử dụng mã đơn đoán được. MCP Server/backend phải:

- Lấy identity đã xác thực theo request/transport.
- Kiểm tra người dùng có quyền xem **chính orderId**.
- Áp dụng rate limit, anti-enumeration và validation nghiệp vụ.
- Với tool ghi, áp dụng idempotency, transaction/confirmation và audit.
- Không tin vào lời mô tả “readOnly”/`annotations` nếu nguồn server chưa được tin cậy.

## 16. Timeout, retry, cancellation và kết quả chưa xác định

`tools/call` thường đi qua một hoặc nhiều mạng và backend. Vì vậy phải định nghĩa deadline:

```text
HTTP inbound → ChatClient/ChatModel
             → ToolCallback → MCP Client → transport
             → MCP Server → backend
```

Ví dụ trong application.yml:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 5s
```

Đây là **MCP request timeout**, không đồng nghĩa connect timeout và thời gian tổng cho user request. Trong modern SDK có thể phân biệt `roundTimeout` cho một lượt trao đổi và `callTimeout` cho toàn lời gọi, nhất là khi tool yêu cầu bổ sung input. Cần đặt ngân sách đủ cho model, tool và rendering.

### 16.1. Timeout không có nghĩa backend đã rollback

Nếu tool hủy đơn được gửi đi rồi client timeout trước khi nhận response, thao tác có thể đã thành công ở server. Retry không kiểm soát có thể hủy/gửi email/thanh toán hai lần.

**Quy tắc retry:**

- Tool chỉ đọc và lỗi transport tạm thời: có thể retry có giới hạn, backoff và deadline.
- Tool có side effect: chỉ retry nếu đã có idempotency key/operation ID và cơ chế đối soát.
- JSON Schema/permission/protocol error: **không retry** với cùng request.
- Cancellation subscription: không tự đồng nhất với việc server đã dừng thực thi.

### 16.2. Những response chưa biết chắc kết quả

Với HTTP timeout hoặc connection reset, có thể không biết server đã nhận yêu cầu hay chưa. Host nên nói “chưa xác nhận được trạng thái” và có quy trình tra cứu lại thay vì báo thành công/thất bại chắc chắn.

Trong các revision hiện đại, một số kết quả có thể yêu cầu input bổ sung (`input_required`). Nếu có, host phải xử lý theo đúng lifecycle, giới hạn số vòng và kiểm tra quyền ở từng round; không tự điền dữ liệu nhạy cảm thay người dùng.

## 17. Thực hành: một MCP Client đọc schema rồi gọi tool

**Đề bài:** Một MCP Server công bố `get_order_delivery_status` và `search_orders`. Bạn xây `orders-assistant` dùng Spring AI MCP Client starter để hỏi trạng thái `DH-42`, đồng thời bảo đảm các arguments do model đề nghị không vượt schema.

### 17.1. Bước 1 — Khởi động client đúng revision/transport

Giả sử server WebMVC HTTP chạy ở `http://localhost:8081/mcp` theo **legacy Streamable HTTP**. Dùng cấu hình starter ở mục 12. Chạy ứng dụng Spring Boot, kiểm tra kết nối tới endpoint và log lỗi nếu có.

Không dùng `curl GET /mcp` như phép thử duy nhất: Streamable HTTP có yêu cầu method, header và lifecycle riêng. Dùng MCP Client SDK hoặc Inspector tương thích để khám phá, tránh parse MCP response như REST endpoint thông thường.

### 17.2. Bước 2 — Đọc danh mục tools

Gọi `tools/list`. Xác nhận:

- `get_order_delivery_status` có `inputSchema.properties.orderId`.
- `orderId` nằm trong `required`.
- `pattern` yêu cầu đúng mã `DH-*`.
- `additionalProperties=false` nên không thêm `userId` tùy tiện.
- Nếu server phân trang, client đọc hết bằng cursor.

### 17.3. Bước 3 — Lập request hợp lệ

```json
{
  "name": "get_order_delivery_status",
  "arguments": {
    "orderId": "DH-42"
  }
}
```

Đây chỉ là **`params` của `tools/call`**, không phải toàn bộ JSON-RPC request. Khi dùng MCP Java SDK, truyền map arguments thay vì tự dựng JSON-RPC envelope.

### 17.4. Bước 4 — So sánh ba request lỗi

| Request | Lỗi | Kỳ vọng |
|---|---|---|
| `{"arguments":{"orderId":"42"}}` | Sai `pattern` | Validation fail, không đọc backend |
| `{"arguments":{"id":"DH-42"}}` | Thiếu `orderId` bắt buộc | Báo thiếu field, không tự chuyển `id` bừa bãi |
| `{"arguments":{"orderId":"DH-42","userId":"admin"}}` | `additionalProperties=false` | Từ chối field lạ; không chấp nhận identity giả |

Sau đó thử một request hợp schema nhưng người dùng **không có quyền xem DH-42**. Kỳ vọng backend từ chối mà không trả dữ liệu đơn — chứng minh schema validation và authorization là hai tầng khác nhau.

### 17.5. Bước 5 — Kiểm tra kết quả

Khi server trả status `IN_TRANSIT`, host cần xác nhận:

- `isError` không phải `true`.
- `structuredContent` nếu có tuân theo `outputSchema`.
- `orderId` trong kết quả khớp yêu cầu/được quyền xem.
- `updatedAt` được xử lý thành thời điểm dữ liệu, không mặc định giờ hiện tại.
- Không có token, thông tin người khác hoặc nội dung ngoài phạm vi.

Khi tool lỗi, model phải nói “không thể xác minh hiện tại” thay vì bịa `DELIVERED`.

### 17.6. Bước 6 — Đưa vào `ChatClient`

Đăng ký MCP `ToolCallbackProvider` với `ChatClient`, thử prompt:

> “Dùng công cụ được cấp để kiểm tra trạng thái giao hàng của đơn DH-42 và trả lời ngắn gọn bằng tiếng Việt.”

Trace phải chứng minh model phát `get_order_delivery_status`, adapter gọi `tools/call` và response thực được đưa lại vào model. Chạy thêm câu hỏi “Giải thích trạng thái IN_TRANSIT nghĩa là gì” — nếu đã đủ ngữ cảnh, không nhất thiết phải thực hiện network tool call.

## 18. Chiến lược kiểm thử tự động

Một hệ thống hoàn thiện cần kiểm tra **protocol**, **schema**, **business policy** và **host integration** tách biệt.

| Nhóm test | Ca thử | Kỳ vọng |
|---|---|---|
| Discovery | Server có tool đã đăng ký | `tools/list` thấy đúng `name`/`inputSchema` |
| Discovery rỗng | Server không có tool hoặc user không có quyền | Host không bịa tool |
| Pagination | Server trả nhiều trang và `nextCursor` | Client đọc đủ, không lặp vô hạn |
| Call thành công | `orderId=DH-42` đúng | Gọi chính xác một lần, nhận status |
| Thiếu field | Không có `orderId` | Validation fail, không gọi backend |
| Sai kiểu | `pageSize="10"` thay vì number | Không coercion ngầm không có quy tắc |
| Sai enum/pattern | `status="paid"`, `orderId="42"` | Từ chối theo schema |
| Field lạ | `userId=admin` khi schema cấm | Từ chối, không dùng để phân quyền |
| Tool không tồn tại | `name=unknown_tool` | Protocol error, không gọi tool khác |
| Tool execution error | `CallToolResult.isError=true` | Không báo thành công giả |
| Transport error | Server tắt/mất mạng | Timeout/connection failure được phân loại |
| Auth | User A gọi dữ liệu user B | Server từ chối dù schema hợp lệ |
| Output | `structuredContent` sai `outputSchema` | Không đưa dữ liệu sai vào model |
| Identity concurrency | Hai users gọi cùng client/provider | Không trộn token/catalog |
| Retry | Lệnh ghi timeout sau khi server xử lý | Không gửi lại nếu thiếu idempotency |
| ChatClient | Model cần tool thật sự gọi tool | Có trace MCP `tools/call` và dữ liệu đúng |
| No-tool | Câu hỏi không cần tra cứu | Không phát tool call không cần thiết |

### 18.1. Test mẫu cho validation trước khi gọi

```java
@Test
void invalidOrderIdDoesNotReachMcp() {
    ToolExecutor executor = mock(ToolExecutor.class);
    OrderToolGateway gateway = new OrderToolGateway(executor);

    assertThrows(IllegalArgumentException.class,
        () -> gateway.getStatus("42"));

    verifyNoInteractions(executor);
}
```

`OrderToolGateway` và `ToolExecutor` là interfaces/classes của ứng dụng, cần triển khai. Test này kiểm tra lớp validation, **không chứng minh server MCP tự kiểm tra đúng schema**. Thêm integration test qua SDK với MCP Server giả hoặc fixture.

### 18.2. Test phân biệt tool error và protocol error

Ở MCP fixture, tạo hai phản hồi:

- Một `CallToolResult` có `isError=true` và message “Đơn không hợp lệ”.
- Một JSON-RPC response có trường `error` cho tool name không tồn tại.

Client phải xử lý theo **hai nhánh khác nhau**, không catch tất cả rồi coi đó là `CallToolResult.isError`. Nếu dùng fake ChatModel, kiểm tra chatbot không tiếp tục tự diễn giải dữ liệu lỗi thành trạng thái đơn hàng thật.

### 18.3. Kiểm tra ranh giới sync/async

Với WebFlux:

- Đảm bảo không chạy `McpSyncClient` hoặc lời gọi blocking trong event loop.
- Với modern tool callback providers, **giải quyết danh sách tool** có thể là blocking operation dù dùng client async; khởi đầu call trên scheduler được phép blocking nếu framework yêu cầu.
- `subscribeOn(Schedulers.boundedElastic())` có thể giúp chuyển công việc bắt buộc blocking ra khỏi event loop, nhưng vẫn phải kiểm tra giới hạn thread và propagating identity.
- Đo số tool calls in-flight và timeout dưới tải, không chỉ kiểm thử một request.

## 19. Các lỗi chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `Connection refused` | Server không chạy, sai port, firewall | Kiểm tra endpoint/transport thực, DNS và route |
| `404`/`405` ở HTTP | Sai `endpoint`, method hoặc rewrite ở proxy | Xem base URL, suffix `/mcp` và yêu cầu transport |
| `initialize` không tương thích | Client/server khác thế hệ giao thức | Xác định LEGACY/MODERN, không trộn APIs |
| `tools/list` trả rỗng | Server không công bố tools, quyền lọc hoặc callback chưa đăng ký | Kiểm tra capabilities và server registrations |
| Thiếu tool ở trang sau | Bỏ qua `nextCursor` | Đọc hết pagination |
| Tool có trên server nhưng ChatClient không thấy | Provider chưa đăng ký | Kiểm tra wiring `defaultToolCallbacks(provider)` |
| Gọi sai tên | Nhầm alias/prefix hoặc trùng tên nhiều server | Đối chiếu `tools/list` và routing |
| Missing required `orderId` | Mô hình thiếu dữ liệu, schema mơ hồ | Hỏi làm rõ, không tự bịa ID |
| JSON Schema thất bại | Sai type, enum, pattern, field lạ | Kiểm tra arguments trước call |
| `isError=true` | Tool thực thi nhưng báo lỗi | Xử lý business error, không coi HTTP 200 là thành công |
| JSON-RPC `error` | Sai method/name/request metadata | Kiểm tra protocol và request schema |
| `401`/`403` | Token, audience, scope, quyền | Xác thực và kiểm tra authorization |
| Timeout | Backend chậm/pool cạn/network | Đo timeout từng chặng, không retry bừa |
| Model trả lời mà không gọi tool | Model tự suy luận, provider chưa đăng ký hoặc prompt chưa yêu cầu | Kiểm tra trace tool call thực |
| Lộ dữ liệu chéo user | Client/catalog cache chia sẻ sai identity | Kiểm tra scope client/provider và context |
| Tool trả ảnh/PDF nhưng host coi như text | Không phân loại content type | Xử lý media đúng pipeline |

**Trình tự chẩn đoán hiệu quả:** client/transport → protocol capabilities → `tools/list`/cursor → metadata/schema → arguments → `tools/call` → result/error → tool callbacks → `ChatClient`. Sửa đúng tầng gây lỗi thay vì chỉnh prompt khi bean/provider hoặc HTTP endpoint mới là nguyên nhân.

## 20. Checklist khi triển khai `tools/list` và `tools/call`

- [ ] Client và server dùng transport, endpoint và MCP protocol revision tương thích.
- [ ] Đã xác định rõ legacy `initialize()` hoặc modern `server/discover` và API Java đúng package.
- [ ] `tools/list` trả danh mục đúng; nếu có `nextCursor` đã đọc đủ trang.
- [ ] Tool được chọn từ allowlist theo use case, identity và server connection.
- [ ] Tool name khớp danh mục thật, không nhầm alias/multiple-server prefix.
- [ ] Đã đọc `inputSchema` và tạo `arguments` là JSON object đúng kiểu.
- [ ] Các field bắt buộc, enum, regex, giới hạn số và `additionalProperties` được kiểm tra.
- [ ] Không tự bịa ID/role/token khi model thiếu tham số; biết khi nào hỏi làm rõ.
- [ ] Authorization, rate limit và kiểm tra quyền bản ghi vẫn được MCP Server/backend cưỡng chế.
- [ ] Tool có side effect cần xác nhận và idempotency, không retry theo suy đoán.
- [ ] Kiểm tra `CallToolResult.isError` và phân biệt với JSON-RPC/transport error.
- [ ] Nội dung `content`/`structuredContent` được xử lý theo loại, giới hạn và schema.
- [ ] Timeout/kết nối/retry/cancellation được cấu hình theo SLA, biết trường hợp outcome không xác định.
- [ ] `ChatClient` nhận đúng `ToolCallbackProvider`; trace chứng minh tool thật sự chạy.
- [ ] Với nhiều users, client scope/cache và credential propagation không làm lộ chéo dữ liệu.
- [ ] Có test success, missing field, sai kiểu, unknown tool, no permission, timeout, schema mismatch và no-tool request.

## Kết luận

Trong `SPRING_AI_MCP`, quy trình **liệt kê công cụ và gọi `tools/call` với arguments hợp lệ** có hai nhiệm vụ rõ ràng. `tools/list` cung cấp **tool catalog cùng JSON Schema** để host biết tool nào khả dụng; `tools/call` thực thi **đúng tên** với một **JSON object arguments** đáp ứng ràng buộc. MCP Java SDK và Spring AI MCP Client starter cung cấp API sync/async, transport và tool callbacks để ứng dụng dùng trực tiếp hoặc thông qua `ChatClient`.

Tuy nhiên, schema validation không thay authorization, catalog discovery không bảo đảm user được phép gọi, và HTTP/JSON-RPC thành công không đồng nghĩa tool nghiệp vụ thành công. Một MCP Client đáng tin phải biết **đọc hết danh sách, tạo arguments có căn cứ, kiểm tra kết quả `isError`/output schema, bảo vệ identity và xử lý timeout** mà không tự bịa dữ liệu.

### Tài liệu tham khảo

- [MCP Specification 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call`, JSON Schema và `isError`.
- [MCP Specification 2026-07-28 — Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools): modern request metadata, pagination, cache và `resultType`.
- [MCP Java SDK — Legacy Client](https://java.sdk.modelcontextprotocol.io/latest/client/): `McpSyncClient`, `McpAsyncClient`, `listTools`, `callTool` và lifecycle.
- [MCP Java SDK — Modern Client](https://java.sdk.modelcontextprotocol.io/latest/client-modern/): `listTools().list()`, `tool(name).arguments(...).call()`.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): client connections, type, callbacks, scope và protocol.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): đưa MCP tools vào `ChatClient`.
- [JSON Schema](https://json-schema.org/): ràng buộc kiểu dữ liệu và validator.

**Ghi chú phiên bản:** Các ví dụ JSON-RPC không có `_meta` là minh họa **legacy**; modern yêu cầu metadata riêng và API Java khác package. Spring AI starters, MCP Java SDK và protocol revision thay đổi theo release. Trước khi chạy ví dụ, khóa BOM/SDK, đối chiếu signatures và xác minh bằng MCP Client tương thích với server thật.
