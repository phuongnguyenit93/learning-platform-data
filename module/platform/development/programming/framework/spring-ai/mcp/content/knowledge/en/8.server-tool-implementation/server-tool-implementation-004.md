# Đăng ký tool bằng API lập trình của MCP Java SDK

## Mục tiêu bài học

Trong chương **Hiện thực và đăng ký công cụ phía server** của **SPRING_AI_MCP**, chúng ta tìm hiểu cách công bố công cụ bằng **API lập trình của MCP Java SDK**, tức tạo metadata, JSON Schema và handler bằng mã Java rồi đăng ký trực tiếp với MCP Server. Cách này phù hợp khi cần chủ động quản lý danh mục tool, đóng gói handler tùy biến hoặc kết nối một dịch vụ có sẵn với Model Context Protocol (MCP).

Sau bài, bạn có thể:

- Phân biệt việc **đăng ký tool trực tiếp với MCP Java SDK** và cách khai báo `@Tool`/`ToolCallbackProvider` của Spring AI.
- Giải thích vai trò của **`McpSchema.Tool`**, **`inputSchema`**, **tool specification**, **call handler**, **`McpServer`** và **transport provider**.
- Phác thảo một **MCP Server đồng bộ** có tool đọc tồn kho, với đầu vào được mô tả bằng JSON Schema và kết quả theo hợp đồng MCP.
- Nhận biết khi nào chọn **sync/async handler**, cách sử dụng kết quả công cụ và cơ chế báo lỗi.
- Thiết kế chiến lược đăng ký khi khởi tạo hoặc quản lý danh mục công cụ trong quá trình chạy, có xét capabilities và tương thích client cũ.
- Kiểm thử toàn bộ đường đi **`initialize` → `tools/list` → `tools/call`** qua MCP Client, bên cạnh việc thử trực tiếp logic Java.

Bài học tập trung vào **lớp đăng ký tool phía server**, nhưng vẫn đặt trong hệ thống Spring AI sử dụng **MCP Client, `ChatClient`, resources, prompts, transport STDIO/HTTP và kiểm soát quyền truy cập**. MCP Java SDK có nhiều dòng phát hành; **tên lớp, constructor, builder, hình dạng request handler và API cập nhật tool có thể thay đổi**. Vì vậy, các đoạn code gọi trực tiếp SDK dưới đây được trình bày theo **mẫu API minh họa** và phải đối chiếu với phiên bản dependency trong dự án trước khi build. Những quy tắc về hợp đồng tool và trách nhiệm kiểm tra vẫn áp dụng độc lập với phiên bản.

## 1. Vì sao cần API lập trình khi Spring AI đã có `@Tool`?

Cách thường gặp trong Spring AI là viết một phương thức Java:

```java
@Tool(name = "lookup_stock", description = "Tra cứu tồn kho theo SKU")
public StockView lookupStock(String sku) {
    return inventory.lookupVisibleSku(sku);
}
```

Sau đó tạo `MethodToolCallbackProvider` và để Spring AI MCP Server starter công bố callback. Đây là lựa chọn tiện lợi khi tool gắn trực tiếp với method nghiệp vụ.

**API lập trình của MCP Java SDK** giải quyết một bài toán khác: bạn muốn **tự tạo định nghĩa công cụ và handler rồi đưa chúng vào server** mà không yêu cầu mỗi tool xuất phát từ một Java method có annotation. Những nhu cầu thực tế gồm:

- Tạo danh mục tools từ cấu hình nghiệp vụ hoặc plugin được cho phép.
- Kiểm soát chính xác tên tool, mô tả, input schema và cách đóng gói kết quả.
- Tích hợp nhiều nguồn dữ liệu dưới một giao diện MCP ổn định.
- Dùng MCP SDK trực tiếp, không phụ thuộc vào cơ chế quét annotation của Spring AI.
- Xây server có logic đăng ký hoặc thay đổi danh mục công cụ theo chính sách vận hành.

| Tiêu chí | Spring AI `@Tool` / callback provider | MCP Java SDK programmatic |
| --- | --- | --- |
| Nguồn hợp đồng | Annotation và kiểu Java; SDK sinh schema theo khả năng hỗ trợ. | Metadata và JSON Schema được mô tả tường minh bằng Java API. |
| Nơi chứa handler | Phương thức Java được đánh dấu `@Tool`. | Hàm callback/handler nằm trong tool specification. |
| Đăng ký | `ToolCallbackProvider` và tích hợp MCP Server starter. | Truyền tool specifications cho MCP Server builder hoặc API đăng ký của server. |
| Độ kiểm soát schema | Thuận tiện nhưng phụ thuộc schema generator/annotation. | Có thể kiểm soát schema chi tiết hơn nếu API phiên bản hỗ trợ. |
| Chi phí triển khai | Ít code. | Nhiều code và trách nhiệm vòng đời/validation hơn. |
| Phù hợp | Tool nghiệp vụ cố định trong ứng dụng Spring. | Tool tạo động, adapter, catalog, yêu cầu giao thức tùy biến. |

Hai cách có thể hướng tới cùng một hợp đồng MCP. **MCP Client không cần biết tool được xây từ annotation hay từ Java SDK**; client chỉ quan tâm server công bố metadata gì trong `tools/list` và xử lý `tools/call` như thế nào.

Cần tránh **đăng ký trùng tên tool** khi kết hợp callback Spring AI với tool do MCP SDK đăng ký trực tiếp. Nếu startup code đã tạo một MCP Server riêng, không mặc định bật thêm starter tự tạo server thứ hai trên cùng transport/endpoint.

## 2. Các thành phần trong đăng ký tool của MCP Java SDK

Luồng kiến trúc:

```mermaid
flowchart LR
    A["Thông tin nghiệp vụ<br/>tên tool, mô tả"] --> T["McpSchema.Tool<br/>inputSchema"]
    V["Validation + nghiệp vụ"] --> H["Call handler"]
    T --> S["Tool specification"]
    H --> S
    S --> B["McpServer builder<br/>serverInfo, capabilities"]
    P["Transport provider<br/>STDIO / HTTP"] --> B
    B --> RUN["McpSyncServer / McpAsyncServer"]
    C["MCP Client / ChatClient"] <-->|"MCP JSON-RPC"| RUN
```

Các khái niệm chính:

| Thành phần | Nhiệm vụ | Điểm cần kiểm tra |
| --- | --- | --- |
| **`McpSchema.Tool`** | Mô tả công cụ được xuất bản: tên, mô tả, schema đầu vào và metadata được phiên bản hỗ trợ. | Tên ổn định, mô tả đủ rõ, schema khớp handler. |
| **`inputSchema`** | JSON Schema mô tả object đối số trong `tools/call`. | `type`, `properties`, `required`, enum, array, giới hạn kiểu/dữ liệu. |
| **`SyncToolSpecification` / `AsyncToolSpecification`** | Gắn metadata của tool với handler thực thi. | Loại handler phù hợp kiểu server, lỗi trả về an toàn. |
| **Call handler** | Nhận đối số và ngữ cảnh trao đổi từ MCP SDK rồi gọi service nghiệp vụ. | Validate, xác thực, phân quyền, giới hạn tác động, thời gian. |
| **`McpServer.sync(...)` / `McpServer.async(...)`** | Xây một MCP Server đồng bộ hoặc bất đồng bộ trên transport được cấp. | Capabilities đúng, vòng đời khởi tạo/đóng rõ ràng. |
| **Transport provider** | Giao tiếp MCP qua STDIO hoặc HTTP. | Framing JSON-RPC, headers/session với HTTP, stdout sạch với STDIO. |
| **`CallToolResult`** | Trả nội dung tool hoặc dấu hiệu lỗi thực thi theo hợp đồng MCP. | Không lộ dữ liệu nhạy cảm, phân biệt lỗi nghiệp vụ với lỗi giao thức. |

Một **tool specification** là sự kết hợp của hai thứ cần đi cùng nhau:

1. **Hợp đồng công bố:** “Tên tool là gì, dùng để làm gì, đối số hợp lệ trông ra sao?”
2. **Cơ chế thực thi:** “Khi client gọi đúng tool này, server làm gì với đối số và trả lại gì?”

Nếu công bố schema yêu cầu `sku` là chuỗi nhưng handler lại đọc `productId`, việc đăng ký có thể vẫn thành công; lỗi chỉ xuất hiện khi gọi thực tế. Vì vậy, cần kiểm thử cả **schema công bố** lẫn **handler chạy**.

## 3. Thiết kế hợp đồng tool trước khi viết Java

Ví dụ xuyên suốt là công cụ **`lookup_stock`**, tra cứu số lượng tồn kho có thể xem của một sản phẩm. Một yêu cầu có thể chứa:

- `sku`: mã sản phẩm, bắt buộc, dạng `"BOOK-01"`.
- `warehouse`: mã kho, tùy chọn, chỉ chấp nhận `"HCM"` hoặc `"HAN"`.
- `includeReserved`: tùy chọn, giá trị boolean; mặc định nghiệp vụ là `false`.

### Đầu vào JSON Schema

```json
{
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "pattern": "^[A-Z0-9-]{3,32}$",
      "description": "Mã sản phẩm, ví dụ BOOK-01"
    },
    "warehouse": {
      "type": "string",
      "enum": ["HCM", "HAN"],
      "description": "Kho muốn tra cứu; bỏ trống để tổng hợp kho được phép xem"
    },
    "includeReserved": {
      "type": "boolean",
      "description": "Có tính hàng đang giữ chỗ hay không; mặc định false"
    }
  },
  "required": ["sku"],
  "additionalProperties": false
}
```

Các payload hợp lệ theo schema:

```json
{"sku":"BOOK-01"}
```

```json
{"sku":"BOOK-01","warehouse":"HCM","includeReserved":true}
```

Các payload không hợp lệ:

```json
{"warehouse":"HCM"}
```

```json
{"sku":"BOOK-01","warehouse":"DANANG"}
```

```json
{"sku":"BOOK-01","includeReserved":"true"}
```

Bảng ý nghĩa:

| Đối số | Quy tắc | Lỗi cần tránh |
| --- | --- | --- |
| `sku` | Chuỗi bắt buộc, kiểm tra định dạng và độ dài. | Để chuỗi rỗng, dấu cách hoặc SKU quá dài qua service. |
| `warehouse` | Chuỗi enum tùy chọn. | Tự biến một giá trị kho không biết thành quyền xem tất cả kho. |
| `includeReserved` | Boolean tùy chọn. | Coi chuỗi `"true"` là boolean hoặc suy ra quyền riêng từ tham số. |
| Trường ngoài schema | `additionalProperties: false`. | Nhận một `userId` giả mạo rồi dùng làm danh tính truy cập. |

**Lưu ý:** từ `required` chỉ xác định trường có được phép vắng mặt hay không. Nó **không** có nghĩa giá trị `null` được chấp nhận. Ví dụ `warehouse` có `type: "string"`; khi đã gửi `"warehouse": null` thì request không phù hợp schema này, dù trường tùy chọn. Giá trị mặc định cũng cần do handler/service thực hiện, không được trông chờ mọi bộ validator tự điền.

### Hợp đồng kết quả

Giả sử server trả dữ liệu đã được phép công bố:

```json
{
  "sku": "BOOK-01",
  "warehouse": "HCM",
  "available": 12,
  "reservedIncluded": false
}
```

Trong MCP, tool result có thể được biểu diễn bằng **`content`** (chẳng hạn văn bản) và, ở các phiên bản hỗ trợ, dữ liệu **`structuredContent`**. Phải kiểm tra kiểu kết quả thực tế mà SDK/server công bố. Nếu host cần parse dữ liệu bằng máy, nên có hợp đồng đầu ra ổn định và test riêng; đừng dựa vào việc LLM đọc một câu văn tùy ý rồi đoán các trường.

## 4. Lắp ghép Java SDK: metadata, handler và server

Các API dưới đây giới thiệu **trình tự xây dựng** mà lập trình viên cần thực hiện. MCP Java SDK phát hành qua nhiều dòng và có thay đổi giữa constructor, builder, cách nhận đối số handler và phần JSON Schema. Vì vậy, mã ghi rõ **mẫu minh họa cấp API**; khi đưa vào codebase, tra phương thức/constructor đúng của **bản `io.modelcontextprotocol` được pin trong dự án**. Mục tiêu là hiểu trách nhiệm của các đối tượng, không khẳng định một đoạn mã duy nhất biên dịch ở mọi phiên bản.

### 4.1. Mô tả tool bằng `McpSchema.Tool`

Các namespace API MCP Java SDK thường gặp:

```java
import io.modelcontextprotocol.server.McpServer;
import io.modelcontextprotocol.server.McpServerFeatures;
import io.modelcontextprotocol.server.McpSyncServer;
import io.modelcontextprotocol.spec.McpSchema;
```

Với API builder trong các dòng SDK có hỗ trợ, ý tưởng xây metadata là:

```java
// MẪU API: tên phương thức có thể thay đổi theo MCP Java SDK version.
McpSchema.Tool tool = McpSchema.Tool.builder()
        .name("lookup_stock")
        .description("Tra cứu tồn kho mà người gọi được quyền xem")
        .inputSchema(
            // JsonSchema được khởi tạo từ properties + required
            // theo API của phiên bản SDK đang dùng.
            stockInputSchema
        )
        .build();
```

Ở đây `stockInputSchema` biểu thị đối tượng schema Java được xây từ JSON Schema ở mục trước. Một số phiên bản SDK sử dụng `McpSchema.JsonSchema` với builder/constructor, phiên bản khác có phương thức chuyển từ map hoặc cấu trúc schema khác. **Không nhầm một `Map<String,Object>` JSON thô với kiểu đối tượng `JsonSchema` mà API builder cụ thể yêu cầu.**

Trong triển khai thực tế, cần xác định:

- API tương ứng để tạo `McpSchema.Tool`.
- Kiểu input schema mà builder/constructor nhận.
- Keyword JSON Schema nào được serialize đúng; đặc biệt `pattern`, `enum` và `additionalProperties`.
- Cách metadata của `annotations` hoặc `outputSchema` (nếu có) được phiên bản MCP xử lý.

Sau khi tạo server, `tools/list` mới là nguồn kiểm chứng chính xác schema mà client nhìn thấy.

### 4.2. Viết logic nghiệp vụ tách khỏi MCP

Để handler dễ kiểm thử và không phụ thuộc cách SDK giao đối số, tách logic vào lớp Java độc lập. Ví dụ:

```java
import java.util.Map;
import java.util.Set;

public final class StockQuery {

    private static final Set<String> WAREHOUSES = Set.of("HCM", "HAN");

    private final InventoryService inventory;

    public StockQuery(InventoryService inventory) {
        this.inventory = inventory;
    }

    public StockResult lookup(Map<String, Object> args, Caller caller) {
        Object rawSku = args.get("sku");
        if (!(rawSku instanceof String sku)
                || !sku.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("sku không hợp lệ");
        }

        Object rawWarehouse = args.get("warehouse");
        String warehouse = null;
        if (rawWarehouse != null) {
            if (!(rawWarehouse instanceof String wh)
                    || !WAREHOUSES.contains(wh)) {
                throw new IllegalArgumentException("warehouse không hợp lệ");
            }
            warehouse = (String) rawWarehouse;
        }

        Object rawReserved = args.get("includeReserved");
        boolean includeReserved = false;
        if (rawReserved != null) {
            if (!(rawReserved instanceof Boolean flag)) {
                throw new IllegalArgumentException(
                    "includeReserved phải là boolean");
            }
            includeReserved = (Boolean) rawReserved;
        }

        if (!args.keySet().stream().allMatch(
                Set.of("sku", "warehouse", "includeReserved")::contains)) {
            throw new IllegalArgumentException("Có trường ngoài hợp đồng");
        }

        // Quan trọng: principal phải do hạ tầng xác thực cung cấp.
        return inventory.findVisibleTo(
                caller, sku, warehouse, includeReserved);
    }
}
```

Các kiểu `InventoryService`, `StockResult` và `Caller` là **kiểu nghiệp vụ do ứng dụng tự định nghĩa**. `Caller` không được khởi tạo từ `args.get("userId")`, nội dung prompt hoặc dữ liệu do mô hình gửi. Nó phải đến từ danh tính được xác thực, hoặc từ một tài khoản dịch vụ đã bị giới hạn quyền phù hợp với kiến trúc.

Mẫu trên cho thấy kiểm tra đối số vẫn thực hiện ở server, kể cả khi metadata tool có schema. Nếu muốn **phân biệt trường vắng mặt và trường có `null`**, phải dùng `containsKey(...)`: với `Map#get`, cả hai trường hợp đều có thể trả `null`. Ví dụ đang dùng `null` như không gửi đối số cho mục đích giải thích, nhưng schema mục 3 **không cho phép null**; thực tế nên từ chối `null` tường minh nếu cần tuân thủ nghiêm hợp đồng.

### 4.3. Tạo tool specification và call handler

Đây là chỗ MCP Java SDK nối `McpSchema.Tool` với hàm xử lý. Mẫu API đồng bộ:

```java
// MẪU API: biểu diễn vai trò, điều chỉnh signature theo SDK version.
McpServerFeatures.SyncToolSpecification lookupSpec =
    McpServerFeatures.SyncToolSpecification.builder()
        .tool(tool)
        .callHandler((exchange, request) -> {

            // Phiên bản SDK quyết định handler nhận CallToolRequest
            // hay map arguments trực tiếp.
            Map<String, Object> args = readArguments(request);

            Caller caller = resolveTrustedCaller(exchange);
            StockResult result = stockQuery.lookup(args, caller);

            // Phải dùng factory/builder CallToolResult đúng SDK version.
            return textToolResult(result.toPublicJson());
        })
        .build();
```

Các hàm `readArguments(...)`, `resolveTrustedCaller(...)` và `textToolResult(...)` trong mẫu trên là **adapter giả định**, không phải hàm tiêu chuẩn của SDK. Bạn cần hiện thực chúng bằng API của phiên bản đang dùng và chính sách bảo mật của ứng dụng. Ví dụ `textToolResult` nên tạo `McpSchema.CallToolResult` chứa `McpSchema.TextContent` hoặc dạng structured result được hỗ trợ. Không đưa trực tiếp `StockResult` tùy ý vào handler nếu chữ ký yêu cầu `CallToolResult`.

Trong một số SDK đời trước, callback nhận đối số dưới dạng `Map<String,Object>` trực tiếp; các SDK khác có tham số request chứa `arguments()`. Hãy dùng đúng chữ ký của `SyncToolSpecification` tại nơi build. **Khác biệt chữ ký API không thay đổi hợp đồng JSON-RPC `tools/call` mà client gửi.**

### 4.4. Xây server và công bố tool

Mẫu lắp ghép:

```java
// MẪU API: transportProvider và lookupSpec được tạo ở bước trước.
McpSyncServer server = McpServer.sync(transportProvider)
        .serverInfo("stock-mcp-server", "1.0.0")
        .capabilities(
            McpSchema.ServerCapabilities.builder()
                .tools(true)
                .build()
        )
        .tools(java.util.List.of(lookupSpec))
        .build();
```

Một số SDK cung cấp `tool(lookupSpec)` hoặc `tools(List<...>)` với cách đặt tên/constructor khác. **Khai báo tools capability là phần công bố khả năng**, còn việc truyền specification là **đăng ký một tool cụ thể**. Chỉ đặt `tools(true)` mà không có `lookupSpec` không làm xuất hiện tool `lookup_stock`.

Mã trên giả định đã có `transportProvider` tương thích, ví dụ provider STDIO của MCP Java SDK. Nếu dùng HTTP, provider và cách cấu hình endpoint khác đi, còn logic `tool → handler → server` vẫn là cốt lõi.

**Quản lý vòng đời:** server cần được khởi tạo một lần cho một transport/kết nối theo thiết kế, được đóng theo API SDK khi tiến trình/ứng dụng dừng và tránh đăng ký cùng tên tool nhiều lần. Khi dùng trong Spring Boot, có thể đặt lifecycle này vào bean được quản lý bởi Spring, nhưng phải quyết định rõ server do **starter** hay do **builder viết tay** tạo, để không trùng endpoint hoặc transport.

### 4.5. Phân biệt metadata và handler bằng một phép thử

Nếu bạn thay đổi:

```java
.name("lookup_stock")
```

thành `lookup_inventory`, nhưng MCP Client vẫn gọi `lookup_stock`, request có thể bị từ chối do tool không tồn tại. Đây là lỗi hợp đồng công bố.

Nếu giữ tên `lookup_stock` và đổi cách handler tính số tồn kho từ “có thể bán” sang “tất cả, gồm đã giữ”, client vẫn tìm được tool nhưng nhận dữ liệu sai ý nghĩa. Đây là lỗi **hợp đồng ngữ nghĩa**. Cả hai đều cần xét tương thích ngược.

## 5. Một lời gọi MCP từ client đi vào handler thế nào?

Sau khi transport và server sẵn sàng, MCP Client thực hiện khởi tạo và truy xuất danh sách tools. Các thông điệp JSON-RPC điển hình:

### Khám phá công cụ

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Một phần response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "lookup_stock",
        "description": "Tra cứu tồn kho mà người gọi được quyền xem",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": { "type": "string" },
            "warehouse": {
              "type": "string",
              "enum": ["HCM", "HAN"]
            },
            "includeReserved": { "type": "boolean" }
          },
          "required": ["sku"]
        }
      }
    ]
  }
}
```

Đây là response **rút gọn để nhìn luồng**, chưa chứa mọi ràng buộc của schema ở mục 3. Khi kiểm thử, cần so sánh output thực tế của `tools/list` với **schema đầy đủ**, không dựa vào ví dụ rút gọn.

### Gọi tool đã đăng ký

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "lookup_stock",
    "arguments": {
      "sku": "BOOK-01",
      "warehouse": "HCM"
    }
  }
}
```

Một dạng result hợp lệ có thể là:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"BOOK-01\",\"warehouse\":\"HCM\",\"available\":12}"
      }
    ],
    "isError": false
  }
}
```

Server có thể trả dữ liệu có cấu trúc ở kênh được phiên bản hỗ trợ. Ví dụ trên dùng text content để dễ theo dõi. Không mặc định mọi MCP Client sẽ hiểu một chuỗi JSON nằm trong `text` như một object có kiểu; nếu host cần dữ liệu có cấu trúc, hãy khai báo/kiểm thử output contract phù hợp.

### Sơ đồ thứ tự

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant H as Tool handler
    participant D as InventoryService
    C->>S: initialize và hoàn tất phiên
    C->>S: tools/list
    S-->>C: lookup_stock + inputSchema
    C->>S: tools/call(lookup_stock, arguments)
    S->>H: Dispatch handler của lookupSpec
    H->>H: Đọc đối số, kiểm tra hợp đồng
    H->>D: Tra cứu theo caller đã xác thực
    D-->>H: Dữ liệu được phép xem
    H-->>S: CallToolResult
    S-->>C: JSON-RPC tool result
```

Công cụ được công bố và thực thi tại MCP Server, **không nhất thiết có mô hình AI trong cùng tiến trình**. Nếu MCP Client được nối với Spring AI `ChatClient`, mô hình đề xuất tên tool và đối số; host quyết định lời gọi có được phép đi tiếp hay không.

## 6. Đồng bộ và bất đồng bộ trong Java SDK

MCP Java SDK thường có đường xây **sync server** và **async server**, với các tool specification tương ứng. Chọn đúng kiểu giúp hệ thống kiểm soát tác vụ chặn luồng, đồng thời và phản hồi chậm.

| Khía cạnh | Đồng bộ | Bất đồng bộ |
| --- | --- | --- |
| API khởi tạo thường gặp | `McpServer.sync(...)`, `McpSyncServer`. | `McpServer.async(...)`, `McpAsyncServer`. |
| Tool specification | `SyncToolSpecification`. | `AsyncToolSpecification`. |
| Giá trị handler | Thường trả kết quả trực tiếp. | Thường trả kiểu bất đồng bộ, ví dụ `Mono<CallToolResult>` trong dòng SDK dùng Reactor. |
| Phù hợp | Công cụ nhanh, nghiệp vụ đơn giản, đường code đồng bộ. | Nhiều request đồng thời, I/O nonblocking, streaming/điều phối bất đồng bộ theo hỗ trợ SDK. |
| Rủi ro | Handler chặn lâu làm giữ luồng và tăng độ trễ. | Chặn thread sự kiện bằng JDBC/HTTP blocking trong callback async khiến throughput kém. |

Mẫu API bất đồng bộ ở mức kiến trúc:

```java
// MẪU API, không cam kết signature cho mọi phiên bản SDK.
McpServerFeatures.AsyncToolSpecification lookupAsync =
    McpServerFeatures.AsyncToolSpecification.builder()
        .tool(tool)
        .callHandler((exchange, request) ->
            quoteOrStockService.lookupAsync(readArguments(request))
                .map(result -> textToolResult(result.toPublicJson()))
        )
        .build();

McpAsyncServer asyncServer = McpServer.async(transportProvider)
        .serverInfo("stock-mcp-server", "1.0.0")
        .capabilities(
            McpSchema.ServerCapabilities.builder().tools(true).build()
        )
        .tools(java.util.List.of(lookupAsync))
        .build();
```

`lookupAsync(...)` trong ví dụ là **dịch vụ bất đồng bộ giả định**. Hãy áp timeout, cancellation và giới hạn đồng thời theo API thật. **Không biến code đồng bộ thành nonblocking chỉ bằng cách bọc một lời gọi blocking trong `Mono.just(...)`**; nếu backend là blocking, cần chính sách thực thi phù hợp, tránh chặn luồng sự kiện.

Trong cả hai kiểu server, client vẫn thấy cùng các tên MCP như `tools/list` và `tools/call`. Sự khác biệt nằm ở mô hình thực thi server và chữ ký callback, không phải một loại giao thức MCP mới.

## 7. Đăng ký lúc khởi tạo hay thay đổi tool trong thời gian chạy?

Đăng ký cố định tại startup là lựa chọn dễ quản lý nhất: server biết trước danh mục, client khám phá một lần sau initialize, và hệ thống giữ schema ổn định.

Tuy nhiên, có những ứng dụng có danh mục tool thay đổi theo plugin hoặc chính sách. Một số bản MCP Java SDK cho phép thêm/xóa/cập nhật tool trên server sau khi khởi tạo. Khi dùng, phải kiểm tra:

1. **API thực tế:** phiên bản SDK có hỗ trợ thêm/xóa tool sau khi server chạy không, và đồng bộ/đồng thời ra sao?
2. **Capabilities:** server có công bố khả năng thông báo danh mục tools thay đổi (`listChanged`) hay không?
3. **Thông báo:** nếu server gửi `notifications/tools/list_changed`, client có xử lý và làm mới danh mục khi cần không?
4. **Tính tương thích:** tool cũ đang được host gọi có bị xóa hoặc đổi schema giữa một lời gọi không?
5. **Phân quyền:** danh mục chung công bố cho client không có nghĩa mọi người dùng được phép chạy mọi tool.

Mẫu diễn đạt **ý tưởng**:

```text
Khởi động:
  tạo tool specifications cố định
  xây MCP Server với danh mục ban đầu
  công bố khả năng thông báo thay đổi nếu SDK/transport hỗ trợ

Khi cấu hình tool thay đổi:
  xác thực thay đổi và kiểm tra xung đột tên/schema
  cập nhật danh mục bằng API của SDK đang dùng
  gửi thông báo danh mục thay đổi nếu có hỗ trợ
  client nhận thông báo → gọi tools/list lại
  giữ đường tương thích cho lời gọi tool cũ còn hiệu lực
```

Không nên tự gửi một notification `tools/list_changed` với tên/hình dạng tùy ý. Phải dùng **tên phương thức chính thức và API notification** mà phiên bản MCP SDK hỗ trợ.

**Cảnh báo nghiệp vụ:** một tool mới được đăng ký không có nghĩa phải tự đưa nó vào `ChatClient` của mọi người dùng. Host nên có danh sách được phê duyệt theo phiên và server vẫn phải kiểm tra quyền tại lúc thực thi.

## 8. Validation và xử lý lỗi trong call handler

MCP SDK có thể hỗ trợ công bố hoặc kiểm tra schema, nhưng **đừng dựa vào metadata làm lớp bảo vệ duy nhất**. Một caller có thể dùng SDK khác, cố tình gửi JSON thủ công hoặc gửi đối số đúng kiểu nhưng không được phép thực hiện hành động.

### Tầng lỗi cần tách biệt

| Tầng | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Giao thức JSON-RPC | Method không tồn tại, request không hợp lệ. | Trả lỗi MCP/JSON-RPC qua cơ chế SDK, không tự ghép JSON không đúng chuẩn. |
| Danh mục tool | Client gọi `lookup_unknown`. | Server không dispatch handler khác; trả lỗi tương ứng. |
| Schema/đối số | `sku` vắng mặt, `includeReserved` sai kiểu. | Từ chối có kiểm soát và không gọi service. |
| Phân quyền | Caller không được xem kho `HAN`. | Kiểm quyền ở server/service; tránh lộ số lượng kho. |
| Nghiệp vụ | SKU không tồn tại hoặc backend tạm không khả dụng. | Phân biệt không tìm thấy, từ chối và lỗi hệ thống. |
| Transport | STDIO bị mất tiến trình, HTTP session hết hạn, timeout. | Báo lỗi kết nối/phiên; không coi tool đã thành công. |

Đối với tool handler, SDK có thể hỗ trợ **kết quả lỗi** qua `CallToolResult.isError` hoặc một cơ chế chuyển exception thành kết quả lỗi. Hãy chọn cách theo thư viện thực tế; không trả stack trace, URL nội bộ hoặc token vào `content`.

### Cẩn thận với quyền truy cập

Lời gọi sau có **cú pháp hợp lệ** nhưng không chứng minh có quyền:

```json
{
  "name": "lookup_stock",
  "arguments": {
    "sku": "BOOK-01",
    "warehouse": "HAN",
    "includeReserved": true
  }
}
```

Ngay cả với tool chỉ đọc, `includeReserved=true` có thể khiến người dùng nhìn thông tin đặt giữ chỗ mà họ không được xem. Handler/service phải kiểm tra cả **quyền truy cập kho** và **quyền xem hàng đang giữ**. Nếu dùng một tài khoản dịch vụ, phạm vi quyền cần hạn chế rõ ràng.

Trong mô hình multi-tenant, **đối số do mô hình sinh không phải principal**. Ngữ cảnh `exchange` trong SDK có thể cung cấp thông tin phiên/metadata, nhưng không mặc định tương đương một danh tính người dùng đã được xác thực. Cần thiết kế xác thực, ủy quyền và cách truyền danh tính đáng tin cậy theo transport và stack đang sử dụng.

### Thao tác ghi phải có bảo vệ bổ sung

Khi chuyển tool từ `lookup_stock` sang `reserve_stock` hoặc `refund_payment`, cần thêm:

- Kiểm quyền thực hiện và kiểm tra tài nguyên thuộc tenant.
- Validation nghiệp vụ, hạn mức, số lượng và trạng thái hiện tại.
- Idempotency key hoặc cơ chế chống thực thi lặp khi client retry.
- Xác nhận thao tác ở host nếu nghiệp vụ có tác động đáng kể.
- Trạng thái kết quả rõ ràng: đã thực thi, từ chối, đang xử lý, thất bại hoặc chưa biết do timeout.

Một timeout xảy ra **sau khi backend đã ghi dữ liệu** không đồng nghĩa yêu cầu chưa được thực hiện. Không cho mô hình tự kết luận “thất bại nên gọi lại” mà không xác minh trạng thái.

## 9. Chọn transport cho MCP Server đăng ký bằng SDK

API đăng ký tool **độc lập về ý tưởng** với transport; khác biệt quan trọng xuất hiện ở cấu hình khởi tạo và vòng đời.

### STDIO

MCP Client thường khởi chạy chương trình Java làm process con. Transport đọc request trên `stdin` và ghi response MCP trên `stdout`. Dòng log, banner Spring Boot hoặc `System.out.println(...)` làm nhiễu stdout, phá framing JSON-RPC. Hướng cấu hình:

- Tắt banner nếu chạy qua Spring Boot.
- Đưa log vào `stderr`; không dùng stdout cho thông báo chẩn đoán.
- Cấp cho process quyền filesystem/env tối thiểu.
- Đóng server/transport khi ứng dụng dừng.
- Không kỳ vọng một process do client khác tạo sẵn sẽ tự liên kết vào pipe hiện tại.

### Streamable HTTP

MCP Client gửi JSON-RPC qua HTTP endpoint do server/transport đăng ký, ví dụ `/mcp`. Khi đó cần xử lý thêm:

- HTTP method, `Content-Type: application/json`, `Accept: application/json, text/event-stream` cho POST theo hợp đồng Streamable HTTP.
- Session, phiên bản giao thức, transport lifecycle và khả năng stream SSE.
- TLS, xác thực, authorization, kiểm tra Origin phù hợp, proxy routing và timeout.
- Kiểm soát kết nối đồng thời và giới hạn kích thước payload.

Dù dùng STDIO hay HTTP, **metadata `McpSchema.Tool` và JSON Schema của tool phải giữ hợp đồng nhất quán** để MCP Client có thể khám phá/call đúng cách.

## 10. Kết hợp MCP Java SDK trực tiếp với Spring Boot và Spring AI

Có hai mô hình triển khai chính; chọn một mô hình chủ đạo để tránh trùng trách nhiệm.

### Mô hình A: Spring Boot quản lý service, MCP SDK quản lý server

```mermaid
flowchart TD
    BOOT["Spring Boot ApplicationContext"] --> SERVICE["InventoryService / Security"]
    BOOT --> CONF["Cấu hình MCP SDK"]
    CONF --> SPEC["McpSchema.Tool + Tool Specification"]
    SERVICE --> SPEC
    SPEC --> SERVER["McpServer.sync/async(transport)"]
    SERVER --> CLIENT["MCP Client bên ngoài"]
```

Ở đây Spring Boot chủ yếu cung cấp dependency injection, cấu hình, logging và lifecycle. Code tạo `McpServer` qua SDK trực tiếp. Nếu đã tự tạo MCP Server bằng `McpServer.sync(...)`, phải kiểm soát starter tự cấu hình để không dựng một server thứ hai hoặc chồng lên cùng HTTP endpoint.

Mô hình này có lợi khi cần kiểm soát sát chương trình khởi tạo, metadata tool hoặc danh mục động. Đổi lại, đội phát triển phải quản lý lifecycle, cấu hình transport và tích hợp security cẩn thận hơn.

### Mô hình B: Spring AI MCP Server starter quản lý server

Ở mô hình này, Spring AI cung cấp các bean để công bố tool callbacks, thường qua `MethodToolCallbackProvider` và annotation `@Tool`. Đây là con đường thuận tiện cho nhiều ứng dụng Spring Boot.

Nếu cần schema tùy chỉnh, hãy kiểm tra API callback và cơ chế đăng ký được **starter đang dùng** hỗ trợ. Không nên lấy ví dụ `McpServer.sync(...)` rồi dán vào một ứng dụng đã bật auto-configuration server mà không xem xét xung đột.

### Từ server tới ChatClient

Spring AI MCP Client có thể kết nối server qua STDIO hoặc HTTP, nhận danh sách công cụ và chuyển thành callbacks cho `ChatClient`. Mô hình AI sẽ dùng metadata công bố để cân nhắc lời gọi.

Cần nhớ ba quyết định độc lập:

1. **Server công bố:** `lookup_stock` tồn tại và có schema.
2. **Host cho phép:** phiên chat có được dùng `lookup_stock` không?
3. **Server thực thi:** caller có được truy cập SKU/kho hay không?

Không có bước nào tự động thay thế bước còn lại. Đăng ký tool bằng Java SDK không bỏ qua lớp kiểm quyền nghiệp vụ.

## 11. Kiểm thử hợp đồng đăng ký tool qua MCP Client

Việc một Java builder tạo server thành công chưa chứng minh tool dùng được. Cần ít nhất một vòng tích hợp kiểm tra từ kết nối đến handler.

| Ca kiểm thử | Đầu vào/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Khởi tạo | MCP Client hoàn tất `initialize` với server. | Thương lượng phiên bản và capabilities hợp lệ. |
| Danh mục | Gọi `tools/list`. | Có đúng `lookup_stock`, mô tả đúng và schema được xuất bản. |
| Schema bắt buộc | Đọc `required`. | Có `sku`; `warehouse` và `includeReserved` không bắt buộc. |
| Enum | Đọc schema `warehouse`. | Chỉ hai giá trị `HCM`, `HAN` theo hợp đồng mục tiêu. |
| Gọi hợp lệ tối thiểu | `{"sku":"BOOK-01"}`. | Handler chạy, mặc định được áp đúng và trả kết quả. |
| Gọi hợp lệ đủ trường | Có `warehouse="HCM"`, `includeReserved=true`. | Kết quả phù hợp quyền caller và nghiệp vụ. |
| Thiếu trường | `{}`. | Không tra cứu tồn kho; lỗi đầu vào an toàn. |
| Sai kiểu | `{"sku":123}`. | Không ép kiểu âm thầm; lỗi validation. |
| Enum không biết | `{"sku":"BOOK-01","warehouse":"XYZ"}`. | Từ chối trước khi gọi backend, không tự chuyển kho. |
| Giá trị null | `{"sku":"BOOK-01","warehouse":null}`. | Tuân schema đã công bố; nếu không nullable thì từ chối. |
| Trường lạ | `{"sku":"BOOK-01","userId":"admin"}`. | Không dùng dữ liệu giả mạo; từ chối nếu schema chặn additional properties. |
| Không có quyền | Caller không được xem kho `HAN`. | Từ chối tại service dù request đúng schema. |
| Tool không tồn tại | `tools/call` với `lookup_admin`. | Không dispatch tool khác; trả lỗi theo hợp đồng. |
| Lỗi backend | InventoryService unavailable. | Lỗi thực thi an toàn, không lộ stack trace/credential. |
| Cập nhật catalog | Server bổ sung hoặc bỏ tool theo API được hỗ trợ. | Client được thông báo/làm mới khi thích hợp; tool cũ được giữ theo cam kết. |
| Mất kết nối | Chết process STDIO hoặc ngắt HTTP. | Host báo lỗi kết nối, không hiểu nhầm kết quả tool. |

### Kịch bản kiểm thử có thể chuyển thành integration test

```text
Given  MCP Server có lookupSpec được đăng ký bằng Java SDK
And    MCP Client kết nối qua transport được hỗ trợ

When   client hoàn tất initialize
And    gọi tools/list
Then   response có tool name = lookup_stock
And    inputSchema yêu cầu sku kiểu string
And    schema warehouse chỉ có HCM và HAN

When   client gọi tools/call lookup_stock với {"sku":"BOOK-01"}
Then   handler tra cứu đúng theo caller đã xác thực
And    kết quả nhận được có dạng CallToolResult hợp lệ

When   client gọi với {"sku":"BOOK-01","warehouse":"XYZ"}
Then   handler từ chối có kiểm soát

When   client gọi với kho ngoài quyền
Then   dữ liệu tồn kho không bị rò rỉ
```

Nên kiểm tra thêm một **test contract snapshot** cho `tools/list` với những thành phần public quan trọng như `name`, `inputSchema` và kiểu dữ liệu. Snapshot không được coi thay thế cho test hành vi: một schema không đổi vẫn có thể đi kèm handler thay ý nghĩa số lượng.

## 12. Bảo trì và tương thích khi nâng cấp SDK/tool

Vì MCP Java SDK và Spring AI có các dòng phiên bản riêng, cần kiểm tra hai nhóm tương thích:

**Nhóm 1 — API lập trình Java:** builder/constructor có đổi không, `SyncToolSpecification` nhận chữ ký handler nào, có khác biệt giữa `CallToolResult` cũ/mới, JSON Schema được tạo/serialize ra sao, transport provider có đổi cách khởi tạo không. Đây là tương thích khi **build và chạy ứng dụng server**.

**Nhóm 2 — hợp đồng MCP public:** tên `lookup_stock` còn không, `required`/`properties` có đổi không, có trường nào bị đổi kiểu hay đơn vị, cách báo lỗi khác đi không, client cũ có thể gửi payload cũ không. Đây là tương thích của **ứng dụng đã kết nối**.

| Thay đổi | Tác động điển hình | Cách xử lý |
| --- | --- | --- |
| Đổi builder Java nhưng schema tool public giữ nguyên | Phải sửa code server. | Kiểm thử build và integration, giữ contract snapshot. |
| Thêm `warehouse` tùy chọn | Thường tương thích nếu default giữ nghĩa cũ. | Kiểm thử client cũ chỉ gửi `sku`. |
| Đổi `sku` thành `productId` | Phá vỡ request cũ. | Tạo tool mới hoặc adapter giữ `sku`. |
| Đổi `warehouse` thành enum mới mà bỏ `HAN` | Client cũ có thể gọi giá trị không còn được chấp nhận. | Giữ đường hỗ trợ hoặc công bố version tool mới. |
| Đổi `available` từ số lượng có thể bán sang tổng hàng gồm giữ chỗ | Phá vỡ ngữ nghĩa dù JSON hợp lệ. | Đặt tên trường/contract mới và có lộ trình chuyển. |
| Xóa tool khi client đã cache danh sách | Client gọi tên cũ bị lỗi. | Thông báo thay đổi theo khả năng hỗ trợ; quản lý deprecation. |
| Đổi STDIO sang HTTP mà không hỗ trợ đường cũ | Client không thiết lập kết nối. | Lên kế hoạch chuyển transport và kiểm thử cặp client/server. |

Tài liệu hóa những ràng buộc không thể chỉ thấy từ type schema, chẳng hạn ý nghĩa `available`, tiêu chí phân quyền kho, giới hạn mỗi lần gọi và cách phân biệt lỗi “không thấy hàng” với “không được xem”. Khi cần thay đổi lớn, dùng tên tool v2 rõ ràng và lộ trình bỏ v1 có đo lường thay vì thay đổi âm thầm handler.

## 13. Bài tập thực hành

Bạn có một Spring Boot MCP Server dùng MCP Java SDK để công bố tool **`search_catalog`**. Tool nhận:

- `query`: chuỗi bắt buộc từ 2 đến 100 ký tự.
- `categories`: danh sách tùy chọn, mỗi phần tử là một enum `BOOK`, `TOY` hoặc `DEVICE`.
- `limit`: số nguyên tùy chọn từ 1 đến 20; mặc định 10.
- `includeInactive`: boolean tùy chọn, chỉ tài khoản quản trị được dùng `true`.

Hãy thực hiện trên thiết kế:

1. Viết `McpSchema.Tool` theo API đang dùng, xây `inputSchema` mô tả đầy đủ `type`, `required`, `enum`, `items`, `minimum` và `maximum`.
2. Tạo một tool specification gắn schema với handler; viết dịch vụ nghiệp vụ tách khỏi callback MCP.
3. Đăng ký tool vào một server được tạo bằng `McpServer.sync(...)` và transport STDIO hoặc Streamable HTTP.
4. Dùng MCP Client gọi `tools/list`, kiểm tra tên và schema; sau đó gọi `tools/call` với dữ liệu hợp lệ/sai kiểu/sai enum.
5. Bảo đảm `includeInactive=true` bị từ chối nếu caller không có quyền, dù schema cho phép boolean.
6. Mô tả cách thêm `search_catalog_v2` nếu trong tương lai cần đổi `categories` thành đối tượng lọc nhiều cấp; xác định ảnh hưởng tới client cũ.
7. Nếu chọn async server, nêu rõ backend có hỗ trợ nonblocking không và cách giới hạn đồng thời/timeout.

**Tiêu chí đạt:** schema được công bố đúng như định nghĩa, handler chạy với tên tool khớp, lỗi đầu vào/ủy quyền được xử lý an toàn, test thực hiện qua MCP Client thay vì chỉ gọi trực tiếp Java method.

## Ghi nhớ

**Đăng ký tool bằng API lập trình của MCP Java SDK** gồm việc tạo **`McpSchema.Tool` với `inputSchema`**, gắn metadata với **handler** trong một **tool specification**, rồi đăng ký specification trên **McpServer** sử dụng transport phù hợp. Lợi thế chính là kiểm soát tường minh hợp đồng và cách thực thi; đổi lại, bạn phải tự quản lý validation, lỗi, quyền, vòng đời và tính tương thích của API SDK. Spring AI có thể dùng MCP Server này qua MCP Client và `ChatClient` mà không cần biết handler được tạo từ annotation hay từ Java SDK. Hãy luôn kiểm tra **`initialize` → `tools/list` → `tools/call`** trên phiên bản client/server thật để xác nhận toàn bộ đường đi hoạt động.
