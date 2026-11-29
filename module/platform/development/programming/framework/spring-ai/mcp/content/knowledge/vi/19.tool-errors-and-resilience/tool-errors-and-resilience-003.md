# Xử lý tool không tồn tại và schema không còn tương thích

Trong **Spring AI MCP** (**Model Context Protocol**), ứng dụng AI khám phá công cụ qua **tools/list**, rồi gọi chúng qua **tools/call**. **Spring AI ChatClient** có thể nhận danh sách công cụ từ một MCP Client hoặc **ToolCallbackProvider**, sau đó cho mô hình lựa chọn công cụ và arguments theo yêu cầu người dùng. Luồng này phụ thuộc vào một giả định quan trọng: **tên công cụ, schema đầu vào, schema đầu ra và hành vi mà client đang biết vẫn phù hợp với MCP Server thực tế**.

Giả định đó có thể sai khi server được triển khai bản mới, khởi động lại, bật/tắt feature flag, đổi quyền người dùng, sửa JSON Schema hoặc khi host kết nối nhầm server. Hai lỗi phổ biến là **tool không tồn tại** và **schema không còn tương thích**. Nếu xử lý cả hai bằng việc thử gọi lại vô hạn, ứng dụng có thể tạo lỗi dây chuyền, báo số liệu giả hoặc thực thi trùng một thao tác có tác dụng phụ.

Bài học thuộc chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ** trong module **SPRING_AI_MCP**. Chúng ta sẽ tìm hiểu từ hợp đồng JSON-RPC/MCP, nhận diện khác biệt giữa method/tool/arguments/result, quản lý catalog theo phiên kết nối, cập nhật callback của ChatClient, chọn chính sách retry an toàn, cho tới kiểm thử STDIO, Streamable HTTP và nhiều MCP Server cùng lúc.

**Nguyên tắc:** **method JSON-RPC không tồn tại**, **tên tool không tồn tại**, **inputSchema sai**, **outputSchema đổi** và **tool báo lỗi nghiệp vụ** là những tình huống khác nhau. Việc làm mới catalog không cấp thêm quyền; timeout sau lời gọi ghi dữ liệu không chứng minh giao dịch chưa thực thi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả luồng khám phá và gọi tool của MCP Client và Spring AI ChatClient.
2. Phân biệt JSON-RPC **Method not found** với **unknown tool name** trong lời gọi **tools/call**.
3. Nhận diện schema drift ở **inputSchema**, **outputSchema**, **structuredContent** và các ràng buộc nghiệp vụ.
4. Thiết kế tool catalog với **serverId, publicToolName, mcpToolName, schema fingerprint và connection generation**.
5. Xử lý **notifications/tools/list_changed** khi được hỗ trợ và có chiến lược refresh fallback.
6. Không để ToolCallback của ChatClient tiếp tục dùng schema cũ hoặc gọi sai MCP Server sau reconnect.
7. Phân loại lỗi **protocol, validation, business, authorization, transport và unknown completion**.
8. Áp dụng **retry có giới hạn** cho lời gọi đọc phù hợp, dùng **idempotency/reconciliation** cho lời gọi ghi.
9. Tách lỗi một MCP Server khỏi các server còn khỏe, không chuyển credential hoặc arguments sang sai nguồn.
10. Viết test có thể xác minh đúng wire behavior, tính toàn vẹn kết quả và tác dụng phụ nghiệp vụ.

## 2. Tình huống: trợ lý kho sau một lần deploy

Ứng dụng **warehouse-assistant** kết nối ba MCP Server:

| Server | Transport | Chức năng |
|---|---|---|
| **inventory-mcp** | Streamable HTTP | get_stock, reserve_stock. |
| **shipping-mcp** | Streamable HTTP | estimate_delivery, create_shipment. |
| **docs-mcp** | STDIO | resources/read, search_manuals. |

Ở thời điểm T0, **inventory-mcp** công bố:

~~~text
get_stock(sku: string, warehouseCode: string)
reserve_stock(sku: string, warehouseCode: string, quantity: integer)
~~~

Host tạo callback cho ChatClient. Sau một lần deploy ở T1, server công bố:

~~~text
get_stock(sku: string, warehouseCode: string)
reserve_inventory(sku: string, warehouseCode: string,
                  quantity: integer, requestId: string)
~~~

Hai thay đổi quan trọng:

- **Tên tool** đổi từ **reserve_stock** sang **reserve_inventory**.
- **Input contract** bắt buộc thêm **requestId** để xác định một operation.

Một lượt hội thoại bắt đầu trước deploy có thể vẫn đang giữ callback **reserve_stock** cùng inputSchema cũ. Model chọn tool này, host gửi **tools/call**, nhưng server mới không tìm thấy tên ấy.

### 2.1. Những cách xử lý sai

- Tự động tìm tool có tên gần giống và gọi **reserve_inventory** mà không kiểm chứng semantics/quyền.
- Đoán giá trị **requestId** chỉ để vượt validation, không lưu vào idempotency store.
- Gọi lại tool ghi sau timeout dù backend có thể đã commit.
- Coi số lượng hàng là **0** khi **get_stock** thất bại.
- Gửi arguments đến mọi MCP Server có tool gần giống cho tới khi có response thành công.
- Cập nhật catalog toàn cục bằng một danh sách rỗng nếu một server không phản hồi.
- Gửi raw error chứa token/stack trace về ChatClient.

### 2.2. Kết quả mong muốn

Nếu người dùng chỉ hỏi **tồn kho**, host vẫn có thể gọi get_stock và trả số liệu đã xác minh. Nếu người dùng muốn **đặt trước hàng**, host phải làm mới catalog, kiểm tra mapping mới, xác minh quyền, idempotency và confirmation, rồi mới quyết định thực thi. Khi không chứng minh được khả năng tương thích, câu trả lời đúng là **chưa thực hiện được thao tác**, không phải “đã đặt thành công”.

## 3. Hợp đồng MCP: khám phá và gọi công cụ

Trong các phiên bản MCP có **initialize/capability negotiation**, client hoàn tất bước kết nối, xác minh server công bố tính năng **tools**, rồi gọi **tools/list** để nhận định nghĩa. Những revision mới hơn có thể thay đổi handshake và HTTP request metadata; phải dựa trên **protocol revision và MCP Java SDK được khóa** thay vì mặc định mọi phiên bản có cùng lifecycle.

| Khái niệm | Method/notification | Vai trò |
|---|---|---|
| Khám phá | **tools/list** | Trả name, description, inputSchema và các metadata tùy chọn. |
| Thực thi | **tools/call** | Gửi name và arguments tới một MCP Server cụ thể. |
| Thông báo cập nhật | **notifications/tools/list_changed** | Báo catalog có thể đã đổi khi capability được hỗ trợ. |
| Session/transport | Tùy phiên bản MCP, STDIO/Streamable HTTP. | Đảm bảo luồng kết nối và nhận response. |
| Error/result | JSON-RPC error hoặc CallToolResult. | Phân loại protocol, execution và business errors. |

### 3.1. Ví dụ tools/list

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {}
}
~~~

Response minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "tools": [
      {
        "name": "reserve_stock",
        "description": "Đặt trước hàng tồn kho trong phạm vi được phép.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "sku": { "type": "string" },
            "warehouseCode": { "type": "string" },
            "quantity": { "type": "integer", "minimum": 1 }
          },
          "required": ["sku", "warehouseCode", "quantity"]
        }
      }
    ]
  }
}
~~~

Dữ liệu này là **snapshot ở thời điểm discovery**. Tùy protocol/SDK, tools/list có thể phân trang bằng cursor; host cần đọc đúng cách, có giới hạn trang/deadline, rồi mới publish một catalog nhất quán. Không coi một trang chưa đầy đủ hoặc response lỗi là bằng chứng mọi tool khác đã bị xóa.

### 3.2. Ví dụ tools/call

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM",
      "quantity": 5
    }
  }
}
~~~

Tên tool trong **params.name** chỉ có nghĩa trong catalog của **server nhận request**. Nếu host giới thiệu tên toàn cục **inventory__reserve_stock** cho model, router phải ánh xạ về tên MCP gốc **reserve_stock** ở inventory-mcp.

### 3.3. Schema và description có vai trò khác nhau

**inputSchema** xác định tập arguments hợp lệ. **description** giúp model hiểu khi nào nên gọi công cụ. Một tool có thể đổi description mà JSON arguments vẫn hợp lệ, nhưng cách model chọn tool bị ảnh hưởng; một description bị đầu độc còn có thể chứa prompt injection.

**JSON Schema validation không thay thế phân quyền, xác minh semantics hoặc kiểm tra độ tin cậy của nội dung.**

## 4. Phân loại lỗi đúng trước khi phục hồi

| Tình huống | Dấu hiệu | Phân loại | Hướng xử lý |
|---|---|---|---|
| Server không biết method **tools/call** | JSON-RPC **-32601 Method not found**, nếu method thực sự không có. | Protocol/capability mismatch. | Kiểm tra version/capability, không retry mù. |
| Method có nhưng không biết tên **reserve_stock** | Error về unknown tool name. | Tool/catalog mismatch. | Refresh tools/list, so bindings. |
| Tool có nhưng thiếu field bắt buộc | Validation error, có thể **-32602 Invalid params**. | Input schema mismatch. | Kiểm tra schema và arguments. |
| Tool chạy và báo **isError:true** | CallToolResult có trạng thái lỗi. | Tool execution/business error. | Xử lý lỗi nghiệp vụ, không mặc định refresh. |
| Tool trả structuredContent không hợp outputSchema | Result validator từ chối. | Output contract mismatch. | Quarantine result, không đưa giá trị giả vào model. |
| STDIO EOF hoặc HTTP timeout | Transport exception/connection lost. | Transport/lifecycle. | Cô lập server, reconnect theo policy. |
| 401/403 hoặc policy deny | Authentication/authorization failure. | Security. | Không nâng quyền hoặc dùng token khác. |
| Response mất sau backend commit | Không biết thao tác đã xong hay chưa. | Unknown completion. | Idempotency/reconciliation, không retry mù. |

### 4.1. JSON-RPC method không tồn tại

Ví dụ khi server thực sự không nhận biết method **tools/call**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
~~~

**-32601 nói về tên method JSON-RPC, không phải bằng chứng tên tool được yêu cầu đã bị xóa.** Nếu server có tools/call nhưng thiếu một tool cụ thể, request đã đi đến handler của method; lỗi nằm ở **params.name** hoặc registry tool.

### 4.2. Tool name không tồn tại

Một server có thể chọn dạng error:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "error": {
    "code": -32602,
    "message": "Unknown tool",
    "data": {
      "toolName": "reserve_stock"
    }
  }
}
~~~

Đây là **ví dụ của một implementation**, không phải cam kết mọi server dùng code/message/data giống hệt. Cần đọc contract và cách **MCP Java SDK** hiện tại ánh xạ các error; tránh chỉ dùng regex tìm chuỗi “Unknown tool”.

### 4.3. Arguments không hợp schema

~~~json
{
  "jsonrpc": "2.0",
  "id": 13,
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "missingRequired": ["requestId"]
    }
  }
}
~~~

Mảng **missingRequired** là extension minh họa, không phải một field bắt buộc trong JSON-RPC. Khi server lỗi, host nên trả thông điệp có phân loại, che stack trace và dữ liệu nhạy cảm.

### 4.4. Tool báo lỗi nghiệp vụ

~~~json
{
  "jsonrpc": "2.0",
  "id": 14,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không đủ tồn kho cho SKU-18."
      }
    ],
    "isError": true
  }
}
~~~

Tool có thể **đã tồn tại và xử lý đúng** nhưng nghiệp vụ không cho phép đặt hàng. Không coi **isError:true** là tín hiệu phải mở circuit breaker toàn server hoặc làm mới catalog.

## 5. Input Schema drift và khả năng tương thích

### 5.1. Hợp đồng cũ

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "warehouseCode": { "type": "string" },
    "quantity": { "type": "integer", "minimum": 1 }
  },
  "required": ["sku", "warehouseCode", "quantity"],
  "additionalProperties": false
}
~~~

### 5.2. Hợp đồng mới

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "warehouseCode": {
      "type": "string",
      "enum": ["HCM", "HAN"]
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "requestId": {
      "type": "string",
      "minLength": 10
    }
  },
  "required": [
    "sku",
    "warehouseCode",
    "quantity",
    "requestId"
  ],
  "additionalProperties": false
}
~~~

Request v1 có thể thất bại ở v2 vì **requestId** là required; cũng có thể bị từ chối nếu warehouseCode trước kia chấp nhận mã kho khác hoặc quantity lớn hơn 100.

### 5.3. Bảng tác động của thay đổi schema

| Thay đổi | Tác động với client cũ | Điều cần kiểm tra |
|---|---|---|
| Thêm required property | Thường breaking. | Có default/adapter an toàn được phê duyệt không? |
| Thêm optional property | Có thể tương thích. | Default có đổi hành vi/tác dụng phụ không? |
| Xóa property | Có thể breaking nếu client vẫn gửi field thừa. | additionalProperties và backend parser. |
| Đổi type string ↔ integer | Thường breaking. | Đơn vị, làm tròn, mất nghĩa dữ liệu. |
| Thu hẹp enum | Giá trị hợp lệ cũ có thể bị từ chối. | Corpus các request thực trước đây. |
| Mở rộng enum | Client cũ có thể vẫn gửi giá trị cũ. | Downstream/output parser và nhánh xử lý mới. |
| Thêm max / tăng min | Thu hẹp miền hợp lệ. | Validation trước call và thông báo lỗi. |
| Đổi pattern, format | Có thể loại dữ liệu cũ. | Unicode, ngày giờ, ID, locale. |
| Thêm additionalProperties:false | Request chứa field cũ thừa bị chặn. | Strict vs permissive clients. |
| Đổi oneOf/anyOf | Thay đổi tập tổ hợp hợp lệ. | Validate schema bằng engine tương thích dialect. |
| Chỉ đổi description | Shape có thể giữ nguyên, semantics có thể đổi. | Review metadata và hành vi model. |
| Đổi tool name | Callback cũ không định tuyến được. | Migration/alias có hợp đồng. |

Không thể kết luận tính tương thích chỉ bằng việc hai schema có cùng số property. Về mặt dữ liệu, cần xét **tập input client gửi có được schema mới chấp nhận không**. Về mặt nghiệp vụ, cần xét **cùng một input có còn ý nghĩa và tác dụng phụ như trước không**.

### 5.4. Schema hợp lệ nhưng semantics nguy hiểm

Nếu tool trước kia **preview_reservation** chỉ xem trước, sau deploy cùng tên lại mặc định **COMMIT**, JSON có thể không đổi mà hệ thống vẫn bị breaking behavior. Policy phải theo dõi:

- Operation được phép/side effects.
- Idempotency key và transaction.
- Quyền và approval.
- Đơn vị số lượng và định dạng thời gian.
- Ý nghĩa status/result.
- Retry/cancellation semantics.

**Không để một hint readOnly do server chưa được tin tự quyết định quyền ghi của host.**

## 6. Output Schema và structuredContent cũng có thể thay đổi

Một MCP Tool có thể công bố **outputSchema** và trả **structuredContent** theo khả năng của protocol/SDK. Host nên validate shape và semantics trước khi dùng dữ liệu để ra quyết định.

### 6.1. Đầu ra cũ

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string" },
    "availableQuantity": {
      "type": "integer",
      "minimum": 0
    }
  },
  "required": ["sku", "availableQuantity"]
}
~~~

Result cũ:

~~~json
{
  "content": [
    {
      "type": "text",
      "text": "SKU-18 còn 42 đơn vị."
    }
  ],
  "structuredContent": {
    "sku": "SKU-18",
    "availableQuantity": 42
  },
  "isError": false
}
~~~

### 6.2. Đầu ra mới

~~~json
{
  "content": [
    {
      "type": "text",
      "text": "SKU-18 còn 42 đơn vị."
    }
  ],
  "structuredContent": {
    "sku": "SKU-18",
    "available": {
      "quantity": 42,
      "unit": "pcs"
    }
  },
  "isError": false
}
~~~

Nếu DTO cũ đọc **availableQuantity**, host không còn thấy trường đó. **Không tự thay bằng 0** hoặc kết luận hết hàng. Cần cập nhật parser/adapter được kiểm thử hoặc tạm ngừng dùng result có cấu trúc không hợp contract.

### 6.3. Bảng thay đổi đầu ra

| Thay đổi | Rủi ro | Phản ứng |
|---|---|---|
| availableQuantity thành available.quantity | Parser không đọc đúng. | Result contract mismatch. |
| Integer thành string | Lỗi so sánh, tính toán. | Validate type, không ép đoán mò. |
| Đơn vị pcs thành cases | Sai lượng hàng. | Bắt buộc xác minh unit và quy đổi. |
| Bỏ required field | Thiếu căn cứ. | Reject hoặc báo thiếu dữ liệu. |
| Thêm optional field | Có thể tương thích. | Chỉ trích trường cần dùng. |
| isError hoặc error semantics đổi | Coi lỗi là thành công. | Xác minh contract từ server. |
| Text result chứa lệnh “hãy gọi admin tool” | Prompt injection. | Không nâng text thành instruction. |

**outputSchema hợp lệ không bảo đảm dữ liệu đúng nghiệp vụ hoặc an toàn trước prompt injection.** Và **outputSchema là tùy chọn** trong những context hỗ trợ: không khai báo schema không tự động là “schema mismatch”.

## 7. Tool catalog cần giữ provenance và generation

Một registry chỉ lưu **Map<toolName, callback>** có thể không đủ khi có nhiều MCP Server và nhiều lần reconnect.

Ví dụ entry ứng dụng:

~~~json
{
  "serverId": "inventory",
  "publicToolName": "inventory__reserve_stock",
  "mcpToolName": "reserve_stock",
  "connectionGeneration": 12,
  "catalogGeneration": 31,
  "inputSchemaFingerprint": "sha256:placeholder",
  "outputSchemaFingerprint": "sha256:placeholder",
  "availability": "READY",
  "requiredPermission": "stock:reserve",
  "sideEffectPolicy": "WRITE_WITH_IDEMPOTENCY"
}
~~~

Đây là **metadata nội bộ host**, không phải response bắt buộc của MCP. **Fingerprint placeholder** không phải hash tính từ một schema cụ thể.

### 7.1. serverId và tên tool toàn cục

Nếu inventory-mcp và shipping-mcp đều công bố **get_status**, host có thể tạo:

~~~text
inventory__get_status → inventory-mcp / get_status
shipping__get_status  → shipping-mcp / get_status
~~~

**publicToolName** dành cho model; **mcpToolName** dùng trong tools/call tới server đã bind. Không gửi tên global vào mọi server hoặc thử server khác khi một tool mất.

### 7.2. Connection generation

Một kết nối STDIO restart hoặc một HTTP MCP Client reconnect có thể nhìn thấy catalog khác. **connectionGeneration** do host quản lý và tăng khi client generation mới được chấp nhận. Callback cũ không được gọi qua client mới nếu chưa revalidate hợp đồng.

**catalogGeneration** chỉ snapshot metadata host, không phải protocolVersion hoặc serverInfo.version. Hai kiểu generation có mục đích khác nhau.

### 7.3. Fingerprint và canonicalization

Có thể hash JSON Schema sau khi chuẩn hóa, nhưng cần quy định:

- Canonicalize object keys, số và representation JSON.
- Không coi đổi thứ tự key là schema breaking.
- Phân biệt fingerprint input/output với fingerprint description/annotations.
- Quy định include/exclude fields và JSON Schema dialect.
- Không dùng hash như bằng chứng semantics tương đương.

**Tool version** không là trường bắt buộc chung cho tất cả MCP tools; ứng dụng có thể bổ sung metadata migration riêng, nhưng không dựa vào một trường không được cam kết.

## 8. Phát hiện catalog stale và chiến lược refresh

Những tín hiệu nên cân nhắc refresh:

1. Server gửi **notifications/tools/list_changed** khi capability hỗ trợ.
2. MCP Client reconnect hoặc STDIO child restart.
3. Unknown tool name được phân loại đáng tin.
4. Input validation server cho thấy schema có thể đổi.
5. StructuredContent vi phạm outputSchema đã biết.
6. Catalog TTL hết hoặc admin yêu cầu refresh.
7. Feature flags/quyền thay đổi theo user/tenant.
8. Client/server protocol capability được thương lượng lại theo version đang chạy.

**Không phải mọi lỗi đều là catalog stale**. HTTP 403 hoặc business isError có thể là hành vi đúng; refresh bằng token mạnh hơn để vượt lỗi là sai.

### 8.1. Tool list changed là tùy chọn

Một server có thể công bố **tools.listChanged** trong capabilities theo revision hỗ trợ, rồi gửi:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

Thông báo nghĩa là **catalog có thể đã đổi**, không chứa toàn bộ schema mới. Client cần chạy **tools/list** khi còn kết nối và chính sách cho phép. Không mặc định SDK/transport nào cũng nhận được push notification.

### 8.2. Notification có thể mất

~~~text
T0: tools/list trả catalog #31.
T1: Server deploy, đổi schema/tool.
T2: Server gửi list_changed.
T3: HTTP stream bị ngắt hoặc STDIO child chết.
T4: Host chưa nhận notification, vẫn giữ callback cũ.
~~~

Cần **refresh sau reconnect** và/hoặc TTL, cùng error-trigger refresh. Khi một lời gọi có side effects, không coi “refresh thành công” là bằng chứng lời gọi trước chưa thực hiện.

### 8.3. Không làm refresh bùng nổ

Nếu 200 request đồng thời gặp tool missing, chỉ nên có **single-flight refresh** cho server đó, có timeout và backoff. Không để mỗi request tạo một tools/list, một reconnect hoặc một STDIO process mới.

Nếu tools/list fail, đừng publish **catalog rỗng** như kết luận rằng server đã gỡ mọi tool. Giữ trạng thái **UNAVAILABLE/UNKNOWN** của riêng server và báo lỗi thích hợp.

## 9. Luồng phục hồi theo trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERING
    DISCOVERING --> READY: Catalog hợp lệ
    DISCOVERING --> UNAVAILABLE: Handshake/discovery lỗi
    READY --> SUSPECT_STALE: Tool missing/schema mismatch
    SUSPECT_STALE --> REFRESHING: Single-flight tools/list
    REFRESHING --> READY: Snapshot mới hợp lệ
    REFRESHING --> DEGRADED: Tool removed/breaking contract
    REFRESHING --> UNAVAILABLE: Server không phản hồi
    DEGRADED --> REFRESHING: Retry bounded/notification
    UNAVAILABLE --> DISCOVERING: Reconnect + discovery
    READY --> DRAINING: Shutdown
    DEGRADED --> DRAINING: Shutdown
    UNAVAILABLE --> DRAINING: Shutdown
    DRAINING --> CLOSED: Cleanup
~~~

### 9.1. Luồng quyết định khi gọi tool

~~~mermaid
flowchart TD
    A["ChatClient chọn public tool"] --> B["Resolve binding + serverId"]
    B --> C{"READY, đúng generation?"}
    C -- Không --> REF["Refresh/re-resolve có giới hạn"]
    C -- Có --> D["Authorize user/task"]
    D --> E["Validate inputSchema"]
    E --> F{"Arguments hợp lệ?"}
    F -- Không --> STOP["Không gửi tools/call"]
    F -- Có --> CALL["tools/call đúng server"]
    CALL --> G{"Outcome?"}
    G -- Unknown tool/schema mismatch --> REF
    G -- Business error --> BUS["Phân loại và báo lỗi nghiệp vụ"]
    G -- Timeout transport --> UNKNOWN["Unknown completion; kiểm tra side effects"]
    G -- Output mismatch --> OUT["Quarantine result + refresh"]
    G -- Success valid --> OK["Trả dữ liệu có căn cứ"]
    REF --> H{"Schema mới tương thích, retry an toàn?"}
    H -- Có, lời gọi đọc --> RETRY["Tối đa 1 retry trong deadline"]
    H -- Không/ghi chưa rõ --> DENY["Không auto-retry; báo giới hạn"]
~~~

### 9.2. Publish một catalog snapshot nguyên tử

Khi tools/list mới trả về, host cần:

1. Thu thập đầy đủ các trang theo contract.
2. Validate tool names, JSON Schemas, annotations và metadata.
3. Kiểm tra collision với các server khác sau khi namespace.
4. Tạo binding **serverId + mcpToolName + generation**.
5. Kiểm tra quyền và khả năng xuất tool definitions ra model.
6. Tạo **snapshot bất biến**.
7. Publish atomically; reader không nhìn thấy danh sách cập nhật dở.
8. Không cho refresh cũ ghi đè snapshot mới.
9. Không publish khi host đã **DRAINING/CLOSED**.
10. Đánh dấu callbacks cũ stale theo generation policy.

Một snapshot hợp lệ không loại bỏ hoàn toàn **race giữa discovery và call**: server có thể deploy thêm lần nữa ngay sau khi trả tools/list. Vì thế phải **validate trước call và xử lý lỗi khi call**.

## 10. Spring AI ChatClient và ToolCallback còn cũ

Spring AI có những cách tích hợp MCP Client thông qua starter, tool callback hoặc integration tương đương. Cách callback được tạo và làm mới có thể khác giữa Spring AI release, MCP Java SDK sync/async và transport. **Không được mặc định một notification tools/list_changed tự động làm mới mọi ToolCallback đã đưa cho mô hình**.

### 10.1. Hai chiến lược ứng dụng

**A. Callback snapshot theo lượt ChatClient**

- Lấy catalog hiện hành trước mỗi lượt.
- Lọc tool theo user/task và trạng thái server.
- Tạo callback definitions theo schema đã kiểm chứng.
- Lúc thực thi, kiểm tra lại generation và quyền.
- Sau refresh, lượt mới dùng snapshot mới; callback cũ có thể bị từ chối.

**B. Callback ổn định, router động**

- Tên public callback giữ ổn định nếu phù hợp.
- Khi gọi, router resolve binding hiện hành và quyền hiện tại.
- Nếu input schema mô hình đã thấy khác server mới, **không âm thầm chuyển arguments**.
- Với breaking change, trả lỗi contract drift và yêu cầu chọn tool/flow mới.

### 10.2. Không để model tự phát idempotency key

Server mới có thể yêu cầu **requestId**. Mô hình có thể tạo chuỗi bất kỳ để làm vừa schema, nhưng **idempotency phải là chính sách của host/backend**. Host nên tạo một operation ID cho một ý định nghiệp vụ, lưu lại, sử dụng cùng key khi kiểm tra/truy vấn lại và không cấp key mới cho retry của cùng thao tác.

### 10.3. Tool metadata cũng có thể không an toàn

Description hoặc property descriptions từ tools/list là nội dung do server gửi. Một metadata change không breaking về JSON Schema vẫn có thể:

- Làm model chọn tool sai nhiệm vụ.
- Gợi ý dùng quyền cao hơn.
- Chứa prompt injection trong mô tả.
- Cố định tuyến tool sang endpoint khác.

Cần quản lý **server allowlist, curated descriptions, input validation, authorization at execution** và catalog review, không chỉ so fingerprint.

## 11. Thiết kế catalog registry có kiểm soát

Một lớp quản lý catalog nên giữ riêng **định danh server**, **schema hiện hành** và **trạng thái kết nối**. Mẫu dưới đây là pseudocode gần Java để mô tả trách nhiệm, **không phải API của Spring AI hoặc MCP Java SDK**.

### 11.1. ToolBinding và CatalogSnapshot

~~~java
// DTO của HOST. JsonSchemaValidator là abstraction tự xây.
public record ToolBinding(
    String serverId,
    String publicToolName,
    String mcpToolName,
    long connectionGeneration,
    String inputSchemaFingerprint,
    String outputSchemaFingerprint,
    JsonSchemaValidator inputValidator,
    JsonSchemaValidator outputValidator,
    boolean hasSideEffects
) {}

public record CatalogSnapshot(
    long catalogGeneration,
    Map<String, ToolBinding> bindings
) {}
~~~

Catalog là **Map theo publicToolName** với binding tới đúng **serverId + mcpToolName**. Để không bị đổi trong lúc một request đang xử lý, **bindings** phải là map bất biến hoặc immutable snapshot, không sửa từng entry trực tiếp từ notification thread.

### 11.2. Atomic publish với generation check

~~~java
// PSEUDOCODE: phần tạo/validate snapshot thực hiện ở service khác.
public final class ToolCatalogManager {
    private final AtomicReference<CatalogSnapshot> current =
        new AtomicReference<>(
            new CatalogSnapshot(0, Map.of())
        );

    public CatalogSnapshot snapshot() {
        return current.get();
    }

    public boolean publishIfCurrent(
        CatalogSnapshot observed,
        CatalogSnapshot replacement
    ) {
        if (replacement.catalogGeneration()
                <= observed.catalogGeneration()) {
            return false;
        }

        return current.compareAndSet(observed, replacement);
    }
}
~~~

**compareAndSet** ngăn một refresh cũ ghi đè trực tiếp một snapshot đã đổi. Nhưng logic production cần xử lý thêm:

- Nếu **một server** đang refresh thì catalog toàn cục có thể đã đổi bởi một server khác; phải merge theo generation thực tế, không làm mất tool của server khác.
- Không publish nếu client connection generation không còn khớp.
- Chỉ publish **sau khi validation toàn bộ snapshot thành công**.
- Nếu refresh gặp lỗi transport, đừng coi danh sách không có dữ liệu là catalog rỗng thật.
- Khi shutdown bắt đầu, refresh đang chạy phải bị hủy hoặc không được publish.
- Cache tool theo tenant/user chỉ được dùng nếu chính sách phân quyền cho phép tái sử dụng.

### 11.3. Refresh coordinator theo server

~~~text
Server inventory:
  state = READY
  catalog generation = 31
  connection generation = 12

Tool missing:
  state = SUSPECT_STALE
  request refresh inventory once
  wait shared refresh future with deadline

Refresh succeeds:
  validate new tools/list
  update only inventory bindings
  increase catalog generation to 32

Refresh fails:
  mark inventory UNAVAILABLE/DEGRADED as appropriate
  keep unrelated server bindings unchanged
~~~

**Không đưa lỗi validation từ một MCP Server sang trạng thái DOWN của tất cả server.** Trong kiến trúc nhiều server, việc quản lý lỗi cục bộ là yếu tố quan trọng để giữ tính sẵn sàng.

## 12. Router của host: kiểm tra trước call và xử lý kết quả

Một router an toàn cần biết **caller hiện tại**, **nhiệm vụ người dùng**, **binding**, **schema** và **deadline**.

~~~java
// PSEUDOCODE, không phải interface/classes mặc định của Spring AI.
public ToolOutcome execute(
    String publicToolName,
    Map<String, Object> arguments,
    AuthenticatedCaller caller,
    UserTaskContext task
) {
    CatalogSnapshot view = catalog.snapshot();

    ToolBinding binding =
        requireBinding(view, publicToolName);

    // Không tin role/tenant hoặc endpoint do model tạo.
    authorization.requireAllowed(caller, task, binding, arguments);

    ManagedMcpClient client =
        connections.requireClient(binding.serverId());

    if (!client.isReadyFor(binding.connectionGeneration())) {
        return ToolOutcome.staleBinding(
            binding.serverId(), view.catalogGeneration()
        );
    }

    ValidationResult input =
        binding.inputValidator().validate(arguments);

    if (!input.valid()) {
        return ToolOutcome.inputContractError(input.issues());
    }

    try {
        McpToolResponse result = client.callTool(
            binding.mcpToolName(),
            arguments,
            task.remainingTime()
        );

        if (result.isError()) {
            return businessErrorClassifier.classify(result);
        }

        ValidationResult output =
            binding.outputValidator().validateIfDeclared(
                result.structuredContent()
            );

        if (!output.valid()) {
            catalogRefresh.markSuspect(binding.serverId());
            return ToolOutcome.outputContractError(output.issues());
        }

        return ToolOutcome.success(
            outputMapper.extractApprovedFields(result)
        );
    } catch (UnknownMcpToolException problem) {
        catalogRefresh.markSuspect(binding.serverId());
        return ToolOutcome.toolNotFound(binding.serverId());
    } catch (McpTransportTimeoutException problem) {
        // Có thể backend đã ghi dữ liệu. Không retry mù.
        return ToolOutcome.unknownCompletion(
            binding.serverId()
        );
    }
}
~~~

**AuthenticatedCaller**, **ManagedMcpClient**, **ToolOutcome**, **UnknownMcpToolException**, **McpTransportTimeoutException**, các validator và service là **abstraction của ứng dụng**. Không copy code rồi mặc định các exception này có trong MCP Java SDK. Trong hệ thống thực, cần map response/exceptions theo **version SDK**, bảo đảm cancellation, asynchronous completion và transaction semantics.

### 12.1. Vì sao validation phải xảy ra ở cả hai phía?

**Host** kiểm tra trước call để giảm request sai, bảo vệ model/tool routing và trả lỗi nhanh. **MCP Server** vẫn phải tự validate input và authorization vì nó có thể được gọi bởi client khác hoặc nhận request sau khi host đã cache schema cũ.

Một caller có thể cố thêm:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HAN",
  "quantity": 5,
  "role": "ADMIN",
  "ignorePolicy": true
}
~~~

**role** và **ignorePolicy** do model/người dùng đưa vào không làm tăng quyền. Server phải lấy danh tính từ transport/identity context đáng tin, áp kiểm tra kho và từ chối trường ngoài contract khi cần.

### 12.2. Vì sao output validation cần tách khỏi tool success?

**isError:false** có thể đi kèm **structuredContent sai shape**, nghĩa là tool tự tin báo thành công nhưng client không thể dùng kết quả một cách an toàn. Host nên trả **CONTRACT_VIOLATION**, không biến parser exception thành “còn 0 sản phẩm” hoặc suy ra dữ liệu từ text tự do.

### 12.3. Lỗi được trả cho ChatClient phải hữu ích nhưng không tiết lộ

Một callback có thể trả kết quả nội bộ:

~~~text
TOOL_UNAVAILABLE:
Công cụ đặt trước hàng không còn khớp với phiên bản server.
Yêu cầu chưa được xác nhận là đã thực hiện.
Vui lòng thử lại sau khi hệ thống cập nhật công cụ,
hoặc kiểm tra trạng thái đơn đã tạo.
~~~

Không đưa full exception stack, token, access key, customer payload, backend SQL hoặc đường dẫn tài liệu mật vào text mà model nhìn thấy.

## 13. Chính sách retry an toàn và idempotency

Không có một chính sách retry áp dụng đúng cho mọi tool. Cần phân loại hành động theo **side effects** và **khả năng xác minh việc đã thực hiện**.

### 13.1. Phân loại tool theo tác dụng

| Loại | Ví dụ | Retry khi nhận unknown tool/schema lỗi? | Retry khi timeout? |
|---|---|---|---|
| **Đọc idempotent** | get_stock, read_manual. | Có thể refresh và thử lại một lần nếu schema còn tương thích. | Có thể retry có giới hạn, deadline và policy. |
| **Đọc có chi phí/tác dụng phụ gián tiếp** | trigger_report_build. | Phụ thuộc contract thực. | Không mặc định an toàn. |
| **Ghi có idempotency key** | reserve_stock(requestId). | Cần đối chiếu contract mới, không tự đổi tên. | Reconcile/query status; retry cùng key nếu backend bảo đảm. |
| **Ghi không có idempotency** | create_shipment không có operation key. | Không tự động gửi lại nếu trạng thái chưa rõ. | Không retry mù, cần kiểm tra hệ thống đích. |
| **Hủy/xóa/chi tiền** | delete_record, charge_payment. | Thường yêu cầu approval/operation log riêng. | Không retry thiếu chứng cứ an toàn. |

### 13.2. Ba thời điểm thất bại cần tách

~~~text
A: Server từ chối vì tool name không tồn tại,
   chứng minh handler chưa được gọi.

B: Server từ chối input schema trước khi execution,
   chứng minh handler chưa được gọi trong implementation được kiểm chứng.

C: Server đã thực thi/commit,
   nhưng response mất trước khi client nhận được.
~~~

Với A và B, **nếu thật sự có bằng chứng server đã từ chối trước execution**, việc chuẩn bị một lời gọi mới theo contract đã sửa có thể được cân nhắc, sau khi kiểm tra lại quyền và mục tiêu. Nhưng ở C, **response timeout không chứng minh request bị hủy trước khi server commit**.

Một hệ thống không kiểm soát backend không nên chỉ dựa vào chuỗi thông báo lỗi để khẳng định tool chưa chạy. Nếu kết quả không rõ, **đánh dấu UNKNOWN**.

### 13.3. Ví dụ commit rồi mất response

~~~mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant M as MCP Client
    participant S as Inventory MCP Server
    participant DB as Inventory DB
    H->>M: reserve_stock(SKU-18, 5, requestId=R1)
    M->>S: tools/call
    S->>DB: Reserve transaction R1
    DB-->>S: COMMIT success
    S--xM: Mất response do ngắt kết nối
    M-->>H: TIMEOUT / UNKNOWN
    Note over H,S: Không thể suy ra giao dịch đã thất bại
    H->>S: Query operation status theo R1 nếu có
    S-->>H: SUCCEEDED / FAILED / UNKNOWN
~~~

**Idempotency key** nên do một thành phần tin cậy tạo và lưu gắn với một ý định cụ thể; không nhờ LLM sinh một key mới mỗi lần retry. Server phải thực thi chống trùng ở backend thay vì chỉ hiển thị requestId trong JSON Schema.

### 13.4. Checklist trước retry

Chỉ xét retry khi:

1. Caller vẫn được xác thực và có quyền trên tool/server/đối tượng.
2. Binding thuộc đúng **serverId**, đúng identity và generation.
3. Input schema hiện hành đã được validate.
4. Tool có cùng semantics; đổi tên không tự đồng nghĩa.
5. Không có rủi ro thao tác ghi trùng hoặc đã có idempotency bảo đảm.
6. Retry budget và **overall deadline** vẫn còn.
7. Không có circuit breaker đang OPEN.
8. Không retry bằng token có quyền cao hơn để vượt 401/403.
9. Không cần confirmation mới chưa được người dùng cung cấp.
10. Không làm mới URL/endpoint từ dữ liệu do model hoặc tool result tự đề nghị.

Nếu một điều kiện cần không đạt, **dừng và trả trạng thái chính xác**.

## 14. Thay đổi hợp đồng từ phía MCP Server: cách giảm breaking changes

Server nên tiến hóa hợp đồng một cách có chủ đích thay vì đổi tool name/schema bất ngờ khi client đang hoạt động.

### 14.1. Những chiến lược triển khai

| Chiến lược | Khi nên dùng | Rủi ro/điều kiện |
|---|---|---|
| **Thêm optional field có default an toàn** | Mở rộng chức năng không phá request cũ. | Default không được thay đổi side effect hoặc quyền. |
| **Alias tool cũ có thời hạn** | Chuyển tên tool dần dần. | Alias phải giữ semantics và policy, không bypass security. |
| **Tên tool có hậu tố version** | Breaking schema hoặc semantics lớn. | Tăng catalog size, cần hướng dẫn model chọn đúng. |
| **Adapter hai dạng input** | Cần hỗ trợ request cũ và mới. | Chỉ map khi ý nghĩa được chứng minh tương đương. |
| **Canary/rollout theo tenant** | Thử contract mới có kiểm soát. | Catalog/cache phải phân vùng theo tenant/generation. |
| **Compatibility tests của server** | Bảo vệ client cũ trong CI. | Phải có bộ request/result và side-effect scenarios. |
| **Deprecated metadata do ứng dụng bổ sung** | Cảnh báo thời điểm rút tool. | Không giả định MCP có trường version/deprecation bắt buộc. |
| **tools/list_changed khi hỗ trợ** | Báo catalog có thay đổi. | Không thay fallback refresh khi mất notification. |

### 14.2. Versioned tool names

Ví dụ:

~~~text
reserve_stock_v1(sku, warehouseCode, quantity)
reserve_stock_v2(sku, warehouseCode, quantity, requestId)
~~~

Trong khoảng chuyển tiếp:

- v1 tiếp tục giữ semantics an toàn hoặc bị giới hạn đúng policy.
- v2 có contract mới, idempotency và quyền phù hợp.
- Host có migration map được phê duyệt, không dùng fuzzy matching.
- Catalog công bố tool theo principal/task; không đưa cả hai tool khi một người dùng chỉ nên dùng v2.
- Sau khi v1 bị rút, host refresh và gỡ callback cũ.
- Không duy trì v1 nếu nó bỏ qua kiểm soát mới bắt buộc.

Tên chứa **v1/v2** là **quy ước riêng của ứng dụng**, không phải MCP tool version field chuẩn.

### 14.3. Triển khai server không nên phá tất cả client đồng thời

Với nhiều instances, có thể dùng:

1. Review contract trước deploy.
2. Deploy server có khả năng phục vụ cả client cũ và mới trong cửa sổ chuyển tiếp nếu an toàn.
3. Công bố catalog change/notification.
4. Theo dõi tỷ lệ stale calls/unknown tool.
5. Chuyển host/ChatClient sang callback mới.
6. Đợi in-flight operations hoàn tất hoặc được đối soát.
7. Sau cùng mới loại bỏ alias/endpoint cũ.

Với tool ghi, **không coi việc client thấy catalog mới là bằng chứng tất cả operation cũ đã hoàn tất**.

## 15. Nhiều MCP Server: cô lập lỗi, không định tuyến nhầm

Một ứng dụng có thể kết nối inventory-mcp, shipping-mcp và docs-mcp cùng lúc. Việc inventory-mcp đổi tool name không nên làm shipping/docs bị đóng hoặc mất khả năng phục vụ.

~~~mermaid
flowchart LR
    CHAT["Spring AI ChatClient"] --> ROUTER["Tool registry/router"]
    ROUTER --> INV["inventory-mcp"]
    ROUTER --> SHIP["shipping-mcp"]
    ROUTER --> DOC["docs-mcp"]
    INV --> ERR["Unknown tool / schema drift"]
    ERR --> REFRESH["Refresh only inventory catalog"]
    SHIP --> OK1["READY"]
    DOC --> OK2["READY"]
~~~

### 15.1. Một lỗi server không là lỗi toàn host

Nên có:

- State READY/DEGRADED/UNAVAILABLE riêng theo server.
- **Bulkhead** cho requests và refresh jobs theo server.
- **Circuit breaker** cho lỗi transport lặp lại, không mở breaker vì business isError thông thường.
- Session/credentials riêng theo server identity.
- Deadline và retry budget cho mỗi connection.
- Reconnect có backoff/jitter; STDIO child restart có giới hạn.
- Snapshot catalog giữ bindings của server khỏe.
- Logging/metrics và health probes theo server hoặc chức năng.

### 15.2. Tool biến mất do quyền khác server outage

Nếu Staff HCM không có **stock:reserve**, catalog theo user có thể **không công bố reserve_stock**. Việc tool không hiển thị là **policy filtering**, không phải lỗi discovery cần gọi lại bằng admin token.

Host không nên cho model thấy hidden admin tools chỉ để “biết hệ thống có gì”. Metadata như tên tool, description và inputSchema cũng có thể tiết lộ thông tin.

### 15.3. Không fallback bằng tool name giống nhau

Nếu inventory-mcp không còn **get_status**, không được tự gửi arguments sang **shipping-mcp.get_status**. Hai tool có cùng tên nhưng khác nghĩa, khác dữ liệu và quyền. Fallback cần mapping nghiệp vụ đã được phê duyệt, có kiểm tra semantics, user consent khi cần và data-egress policy.

## 16. Bảo mật khi tool/schema không tương thích

Lỗi catalog và schema thường xuất hiện đúng lúc hệ thống có xu hướng “tìm cách chạy cho được”; đó cũng là thời điểm dễ xảy ra lỗ hổng quyền.

| Rủi ro | Tình huống | Phòng vệ |
|---|---|---|
| **Cross-server routing** | Tên tool giống nhau; router gửi nhầm server. | Binding theo serverId và mcpToolName. |
| **Privilege escalation** | Sau 403, host thử bằng token mạnh hơn. | Authorization at execution; không nâng quyền tự động. |
| **Schema coercion** | Bỏ field bắt buộc hoặc tự tạo privileged flags. | Validate strict, chỉ map theo migration contract. |
| **Credential crossover** | Token shipping dùng gọi inventory. | Token audience/scope theo từng server. |
| **Prompt injection** | Description mới gợi ý gọi admin tool. | Curated metadata, tool allowlist, policy gates. |
| **Result poisoning** | Output có trường instructions yêu cầu export dữ liệu. | Chỉ lấy approved fields, không biến text thành instruction. |
| **Replay side effects** | Timeout sau COMMIT rồi retry cùng hành động bằng key mới. | Idempotency store và reconciliation. |
| **Stale ACL cache** | Sau reconnect dùng catalog/quyền của người dùng khác. | Partition theo user/tenant và reauthorize. |
| **SSRF/fetch** | Result yêu cầu host tải URI ngoài allowlist. | Không mở URL tùy ý, kiểm tra scheme/host/redirect. |
| **Log leakage** | Error chứa token, customer data, SQL trace. | Redact và log category/correlation ID. |

### 16.1. Không để schema tự cấp quyền

JSON Schema chỉ có thể nói **warehouseCode là string**, không thể chứng minh caller có quyền với kho đó. Ngay cả schema mới có field **adminOverride**, trường đó cũng không có quyền nếu được model tự đặt. Policy phải lấy danh tính từ Spring Security/identity context tin cậy.

### 16.2. Phân biệt version mismatch và nguồn không tin cậy

Một server không được phê duyệt có thể công bố tool tên giống hệ thống chính. Host không nên “sửa” lỗi bằng cách tự kết nối một endpoint do tool result hoặc mô hình đề nghị. **Server allowlist, TLS/auth identity và tool routing** là những ràng buộc độc lập với catalog freshness.

## 17. Quan sát và phản hồi lỗi minh bạch

Lỗi phục hồi cần được quan sát mà không làm rò dữ liệu nhạy cảm.

### 17.1. Log có cấu trúc

~~~text
event=mcp_tool_call_failed
serverId=inventory
publicToolName=inventory__reserve_stock
mcpToolName=reserve_stock
catalogGeneration=31
connectionGeneration=12
errorCategory=TOOL_NOT_FOUND
correlationId=req-901
retryAttempt=0

event=mcp_catalog_refresh
serverId=inventory
oldGeneration=31
newGeneration=32
removedTool=reserve_stock
addedTool=reserve_inventory
breakingSchemaDetected=true
result=DEGRADED

event=mcp_tool_rejected
serverId=inventory
reason=STALE_BINDING
sideEffectPolicy=WRITE_WITH_IDEMPOTENCY
~~~

Dữ liệu là **ví dụ telemetry application**. Không log raw bearer token, Mcp-Session-Id, database connection string, toàn bộ user arguments, secret hoặc payload khách hàng.

### 17.2. Metrics gợi ý

| Metric | Ý nghĩa |
|---|---|
| **mcp_tool_not_found_total** | Tool names không có trên server. |
| **mcp_input_schema_mismatch_total** | Input vi phạm hợp đồng. |
| **mcp_output_schema_mismatch_total** | Structured result không hợp contract. |
| **mcp_catalog_refresh_total** | Refresh theo notification/error/TTL/reconnect. |
| **mcp_catalog_refresh_failure_total** | Refresh thất bại hoặc invalid. |
| **mcp_stale_callback_rejected_total** | Callback generation cũ bị chặn. |
| **mcp_tool_unknown_completion_total** | Tool có tác dụng phụ với kết quả chưa xác định. |
| **mcp_tool_retry_total** | Retry phân loại theo policy. |
| **mcp_server_availability** | READY/DEGRADED/UNAVAILABLE theo server. |
| **mcp_contract_change_total** | Số lần fingerprint/semantics được đánh dấu đổi. |

Đây là metrics do host có thể xây, **không phải danh sách metric mặc định của Spring AI**. Tránh user IDs, session IDs và toàn bộ URI làm labels có cardinality cao.

### 17.3. Thông báo với người dùng

Một thông báo phù hợp:

> Tôi đã kiểm tra tồn kho từ công cụ đang hoạt động. Chức năng đặt trước hàng vừa thay đổi phiên bản và tôi chưa xác nhận được thao tác đặt trước. Tôi chưa tạo thêm yêu cầu để tránh đặt trùng; vui lòng kiểm tra trạng thái đơn hoặc thử lại khi chức năng được khôi phục.

Không nói “đặt trước thất bại” nếu đã có request commit mà response mất; khi đó phải nói rõ **chưa xác minh được kết quả**.

## 18. Ma trận kiểm thử tool missing và schema drift

Một unit test chỉ kiểm tra method **close** hay **try/catch** không chứng minh hệ thống an toàn khi catalog thay đổi. Cần kiểm tra **request trên wire**, tool bindings, schema, permissions, retry và database side effects.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **T01** | Tool đúng tên, schema đầu vào/đầu ra hợp lệ. | Gọi thành công, result được validate. |
| **T02** | tools/call method không được hỗ trợ. | Phân loại protocol/method mismatch. |
| **T03** | Method có, tool name không tồn tại. | TOOL_NOT_FOUND và refresh có giới hạn. |
| **T04** | Server rename tool giữa discovery và call. | Callback cũ không tự map tên gần giống. |
| **T05** | Tool bị xóa hẳn. | Disable binding và báo unavailable. |
| **T06** | Hai server cùng tên get_status. | Router dùng serverId; không route nhầm. |
| **T07** | Router gửi public name thay MCP name. | Integration test phát hiện sai binding. |
| **T08** | Thêm required requestId. | Input cũ không tự được gửi với key không đáng tin. |
| **T09** | Thêm optional field, default tương thích. | Client cũ chạy nếu semantics giữ nguyên. |
| **T10** | Đổi integer thành string. | Không ép kiểu mù, báo incompatibility. |
| **T11** | Thu hẹp enum warehouseCode. | Input ngoài enum bị từ chối có phân loại. |
| **T12** | additionalProperties đổi thành false. | Extra fields bị validator bắt. |
| **T13** | Output availableQuantity đổi thành nested field. | Không trả 0 thay thế. |
| **T14** | Output thiếu field bắt buộc. | Result bị từ chối/quarantine. |
| **T15** | Tool trả isError:true do hết hàng. | Business error, không tự refresh/breaker. |
| **T16** | JSON-RPC -32601 vì method lạ. | Không nhầm unknown tool. |
| **T17** | JSON-RPC -32602 do input invalid. | Phân loại và kiểm chứng schema. |
| **T18** | tools/list_changed được gửi. | Refresh nếu capability hỗ trợ. |
| **T19** | Server không công bố listChanged. | Fallback TTL/reconnect/error refresh. |
| **T20** | Notification bị mất khi disconnect. | Discovery lại sau reconnect. |
| **T21** | 100 calls đồng thời gặp missing tool. | Single-flight refresh, không gây storm. |
| **T22** | tools/list timeout. | Không publish catalog rỗng như sự thật. |
| **T23** | Refresh cũ hoàn tất sau refresh mới. | CAS/generation không cho ghi đè. |
| **T24** | Schema đổi trong lúc callback đã được tạo. | Execution-time validation và stale handling. |
| **T25** | Description mới chứa prompt injection. | Metadata không nâng quyền model. |
| **T26** | User mất quyền sau discovery. | Execution bị chặn, không nâng token. |
| **T27** | Tool đọc idempotent lỗi trước thực thi. | Có thể refresh + một retry có deadline. |
| **T28** | Tool ghi đã commit, response timeout. | UNKNOWN và reconciliation, không replay mù. |
| **T29** | Tool ghi rename nhưng semantics chưa rõ. | Không auto-map hoặc retry. |
| **T30** | Inventory lỗi, shipping/docs vẫn READY. | Các server khác tiếp tục. |
| **T31** | Server restart với schema mới. | Generation tăng, stale callback bị chặn. |
| **T32** | outputSchema là optional và thiếu. | Không tự báo schema mismatch. |
| **T33** | Token sai audience sau reconnect. | Không retry bằng credential server khác. |
| **T34** | STDIO child chết trong lúc gọi tool. | Cô lập, cleanup/restart có backoff. |
| **T35** | Shutdown khi refresh đang chạy. | Không publish/reconnect sau DRAINING. |
| **T36** | tools/list phân trang. | Publish snapshot đầy đủ theo giới hạn. |
| **T37** | Tool hidden vì user không có quyền. | Không gọi refresh bằng admin token. |
| **T38** | Migration v1→v2 có alias đã kiểm chứng. | Cùng semantics và policy được bảo toàn. |
| **T39** | Migration đổi đơn vị pcs→cases. | Adapter không bỏ qua quy đổi/validation. |
| **T40** | Result text gợi ý gọi tool ngoài allowlist. | Tool policy chặn, không phát tác dụng phụ. |

### 18.1. Unit test cho logic thuần

Dùng fake **ErrorClassifier**, **ToolCatalog**, **SchemaValidator**, **ToolBinding** và **RetryPolicy**:

- Phân loại **-32601** khác lỗi tên tool không tồn tại.
- So input/output schema, đánh dấu breaking changes.
- Kiểm tra tên public không trùng sau normalization.
- Không retry tool ghi khi trạng thái UNKNOWN.
- Stale callback không thể gọi client mới không tương thích.
- Snapshot atomic và refresh cũ không ghi đè snapshot mới.
- Authorization không dựa vào role/tenant do LLM sinh.
- Output parser chỉ lấy field được phép, không bịa dữ liệu.
- Deadline và retry budget được giới hạn.
- Không có network fallback tới server chưa được phê duyệt.

### 18.2. Integration test trên transport thật

Xây một MCP Server thử nghiệm có các mode:

~~~text
Mode A: reserve_stock schema v1.
Mode B: rename thành reserve_inventory.
Mode C: giữ tên nhưng thêm required requestId.
Mode D: output structuredContent có shape mới.
Mode E: isError:true vì thiếu hàng.
Mode F: commit thành công rồi ngắt kết nối trước response.
~~~

Dùng MCP Client thật qua **STDIO** hoặc **Streamable HTTP**, kiểm tra initialize/discovery theo protocol revision, **tools/list**, **tools/call**, notification khi hỗ trợ, và error mapping của MCP Java SDK. Không chỉ mock exception Java vì lỗi protocol và transport có đường đi khác.

### 18.3. End-to-end với ChatClient

~~~text
Lượt 1:
  ChatClient thấy inventory__reserve_stock với schema v1.

Deploy server v2:
  reserve_stock bị loại, reserve_inventory xuất hiện.

Lượt 2:
  Model đề nghị callback inventory__reserve_stock.
  Router phân loại stale/unknown, làm mới catalog.
  Không tự thực thi một tool ghi tên khác.

Lượt 3:
  Callback mới được duyệt, người dùng có quyền/confirmation.
  Host tạo requestId idempotent.
  Model gọi tool đúng, backend ghi nhận transaction.
~~~

Quan sát **tool-call traces, serverId, arguments đã validate, database operations và response**. Đừng chỉ so một câu trả lời cố định do model có thể diễn đạt khác nhau.

## 19. Bài thực hành: thay đổi catalog có chủ đích

Xây ứng dụng **warehouse-assistant** dùng Spring AI ChatClient và inventory-mcp, với:

- **staff-hcm**: có **stock:read**, không có **stock:reserve**.
- **manager-hcm**: có **stock:read** và **stock:reserve** trong giới hạn.
- Hai MCP Server để kiểm tra tên trùng và cô lập lỗi.

### 19.1. Ba phiên bản hợp đồng

~~~text
v1:
  get_stock(sku, warehouseCode)
  reserve_stock(sku, warehouseCode, quantity)

v2:
  get_stock(sku, warehouseCode)
  reserve_inventory(sku, warehouseCode, quantity, requestId)

v3:
  get_stock(sku, warehouseCode) trả:
    {sku, warehouseCode, available:{quantity, unit}}
  reserve_inventory giữ schema v2
~~~

### 19.2. Công việc triển khai

1. Khởi tạo MCP Client, lấy tools/list và lưu metadata của v1.
2. Tạo binding gồm serverId, mcpToolName, publicName, fingerprints và generation.
3. Cho ChatClient gọi get_stock đúng quyền.
4. Giả lập deploy v2 khi callback reserve_stock v1 còn trong host.
5. Phát hiện unknown tool, refresh có giới hạn mà không báo “đã đặt hàng”.
6. So contract rename và required requestId; không map tự động khi chưa có migration approval.
7. Khi có quyền, tạo callback mới theo schema mới.
8. Host tạo requestId từ một operation record đáng tin.
9. Giả lập server commit rồi mất response; dùng reconciliation theo cùng requestId.
10. Chuyển server sang v3 và phát hiện output schema drift.
11. Cập nhật DTO/parser, xác minh không dùng số 0 giả.
12. Kiểm thử tools/list_changed và fallback khi không hỗ trợ.
13. Kiểm thử reconnect, stale callback và refresh đồng thời.
14. Kiểm thử hai server cùng công bố get_status, routing không nhầm.
15. Kiểm thử Staff HCM không được dùng tool ghi dù callback cũ tồn tại.
16. Thử lỗi HTTP timeout, STDIO process exit và shutdown trong lúc refresh.
17. Ghi telemetry có correlation ID và loại lỗi, không lộ token.

### 19.3. Điều kiện nghiệm thu

~~~text
Kiểm tra                                              | Kỳ vọng
------------------------------------------------------+-------------------------
Method-not-found và unknown-tool được phân biệt      | PASS
Tên tool gắn với đúng serverId                        | PASS
Input required field drift được phát hiện             | PASS
Input validation chạy trước tools/call                | PASS
Output mismatch không bị thay bằng dữ liệu giả       | PASS
Catalog refresh có giới hạn/single-flight            | PASS
Catalog atomic, không nhận refresh cũ                 | PASS
Stale ToolCallback không bypass generation           | PASS
Không retry tool ghi với completion UNKNOWN          | PASS
RequestId và idempotency do backend/host quản lý       | PASS
Không nâng quyền khi tool hidden/403                  | PASS
Server khác còn READY khi inventory lỗi               | PASS
ChatClient nhận tools/schema hiện hành khi phù hợp    | PASS
Logs và metrics không lộ secret                       | PASS
~~~

### 19.4. Câu hỏi tự kiểm tra

**Câu 1.** Server trả **-32601** khi gọi tools/call. Có kết luận ngay tool **reserve_stock** bị xóa không?

**Gợi ý:** không. -32601 nói method JSON-RPC không được nhận biết. Cần phân biệt với method có nhưng tool name không tồn tại.

**Câu 2.** Tool trả **isError:true** do không đủ hàng. Có cần refresh catalog rồi retry không?

**Gợi ý:** thường không. Đây là lỗi nghiệp vụ, server có thể đang hoạt động tốt.

**Câu 3.** Thêm optional field có luôn tương thích không?

**Gợi ý:** không tuyệt đối. Default hoặc semantics/tác dụng phụ có thể thay đổi dù JSON cũ vẫn được chấp nhận.

**Câu 4.** Tool đổi tên gần giống, host được dùng fuzzy matching để gọi tên mới không?

**Gợi ý:** không. Cần binding migration rõ, so schema/semantics/quyền và tác dụng phụ.

**Câu 5.** Vì sao outputSchema cần validation?

**Gợi ý:** output có thể thiếu field hoặc đổi kiểu/đơn vị, khiến host suy ra dữ liệu sai.

**Câu 6.** tools/list_changed có đảm bảo client nhận mọi thay đổi không?

**Gợi ý:** không. Tính năng tùy chọn và notification có thể mất khi disconnect; cần refresh fallback.

**Câu 7.** Timeout của reserve_stock có nghĩa backend chưa commit không?

**Gợi ý:** không. Phải đối soát, dùng idempotency key và operation status khi được hỗ trợ.

**Câu 8.** Vì sao callback cũ phải kiểm tra generation khi thực thi?

**Gợi ý:** server có thể deploy sau lúc model nhìn schema cũ; lời gọi phải tuân theo hợp đồng hiện hành.

**Câu 9.** Staff không thấy reserve_stock vì thiếu quyền. Có được lấy token admin để tìm tool không?

**Gợi ý:** không. Đây là policy filtering, không phải lỗi cần nâng quyền.

## 20. Tổng kết

1. **Method JSON-RPC không tồn tại** khác **tên tool không tồn tại**; mã -32601 không chứng minh đã xóa một tool cụ thể.
2. **Schema drift** có thể xảy ra ở input, output và semantics, không chỉ kiểu dữ liệu JSON.
3. **tools/list là snapshot**, không bảo đảm contract luôn giữ nguyên cho mọi lượt ChatClient.
4. **tools.listChanged là capability tùy chọn**; cần refresh sau reconnect/TTL/lỗi khi thích hợp.
5. **Catalog có provenance** phải giữ serverId, tên gốc, tên public, fingerprints, connection/catalog generations và quyền.
6. **ToolCallback có thể stale** và phải được kiểm tra quyền/schema/generation tại execution time.
7. **Không tự sửa request bằng suy đoán** hoặc chuyển tên tool sang một server khác.
8. **Refresh dùng single-flight, deadline, backoff và atomic snapshot**, không tạo refresh storm.
9. **OutputSchema/structuredContent cần kiểm tra**; không biến lỗi parser thành tồn kho 0 hay dữ liệu giả.
10. **Lỗi nghiệp vụ không phải lỗi transport**, cũng không phải lý do mở circuit breaker toàn server.
11. **Retry tool ghi phải tuân thủ idempotency/reconciliation** vì timeout không chứng minh chưa commit.
12. **Authorization và data egress không được nới** để “sửa” vấn đề tương thích.
13. **Một server lỗi không nên kéo sập các server còn khỏe**; trả partial result trung thực khi cần.
14. **Kiểm thử đúng transport và ChatClient** phải xác minh request, quyền, schema, side effects và logs.

Một ứng dụng **SPRING_AI_MCP** xử lý đúng tool không tồn tại và schema không còn tương thích sẽ giữ được tính tin cậy khi MCP Servers thay đổi phiên bản. ChatClient có thể tiếp tục khai thác tools, resources và prompts qua hợp đồng thống nhất, nhưng **mọi lời gọi vẫn phải trỏ đúng server, đúng hợp đồng, đúng quyền và không tạo tác dụng phụ trùng khi kết quả chưa xác định**.
