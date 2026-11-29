# Cô lập server lỗi để duy trì các kết nối còn lại

Một ứng dụng **Spring AI MCP** có thể kết nối đồng thời nhiều **MCP Server**: server tra cứu kho hàng, server tìm tài liệu nghiệp vụ và server quản lý vận chuyển. Mỗi server dùng **Model Context Protocol** để công bố tools, resources hoặc prompts theo một hợp đồng chung. Việc chia chức năng ra nhiều server giúp tổ chức hệ thống rõ ràng, nhưng cũng đặt ra một thách thức quan trọng: **một server gặp lỗi không được kéo sập toàn bộ hệ thống và các kết nối còn khỏe**.

Giả sử trợ lý kho đang dùng **Spring AI ChatClient** để hỗ trợ nhân viên. Server vận chuyển bị timeout, nhưng server tồn kho và tài liệu vẫn hoạt động. Nếu ứng dụng gom mọi kết nối MCP vào một bước khởi tạo fail-fast, đóng chung một client manager khi có lỗi hoặc dùng một connection pool không có hạn mức, người dùng có thể mất cả hai chức năng còn khỏe. Ngược lại, nếu tiếp tục công bố tool vận chuyển như đang hoạt động, mô hình có thể cố gọi tool đó liên tục và trả lời sai.

Bài học thuộc chương **Kết nối nhiều server và quản lý danh mục công cụ** trong module **SPRING_AI_MCP**. Nội dung hướng dẫn cách thiết kế **ranh giới lỗi theo từng server**, **danh mục tool có nguồn gốc rõ ràng**, **timeout, bulkhead, circuit breaker, retry**, phục hồi và cập nhật lại **ChatClient tool callbacks**. Các ví dụ phù hợp với MCP Server qua **STDIO** hoặc **Streamable HTTP**, đồng thời giữ quyền truy cập, bảo mật dữ liệu và xử lý lỗi nghiệp vụ đúng hợp đồng.

**Nguyên tắc chính:** lỗi ở một kết nối MCP phải được nhận diện, giới hạn tác động và phản ánh đúng lên catalog. Không được gọi server khác bằng tên tool tương tự chỉ để tránh lỗi, và không được kết luận dữ liệu nghiệp vụ sai hoặc trống chỉ vì một server không phản hồi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **lỗi kết nối**, **lỗi khám phá tool**, **tool error**, **lỗi transport** và **lỗi nghiệp vụ**, tránh đánh đồng tất cả là server chết.
2. Xác định ranh giới cô lập **theo server**, **theo transport**, **theo thread/connection pool** và **theo request**.
3. Xây một **registry trạng thái MCP Client riêng** để server A lỗi không làm đóng client B và C.
4. Thiết kế chính sách khởi động cho ứng dụng khi một server tùy chọn không sẵn sàng, đồng thời nhận biết server bắt buộc.
5. Tổng hợp **tools/list** của nhiều server thành catalog có **serverId, toolName, schema, quyền và trạng thái**; xử lý trùng tên an toàn.
6. Giới hạn lỗi bằng **timeout, concurrency bulkhead, circuit breaker, bounded retry** và deadline tổng.
7. Định tuyến lời gọi tool từ ChatClient đến đúng MCP Client, cập nhật callback khi server mất kết nối hoặc phục hồi.
8. Tách quyền, credential, session và cache của từng server, không chuyển token hoặc arguments sang server không được phép.
9. Thiết kế **graceful degradation**, fallback có kiểm soát và thông báo thiếu dữ liệu trung thực cho người dùng.
10. Kiểm thử startup lỗi, ngắt kết nối giữa cuộc gọi, phục hồi, nhiều server trùng tool name và đóng ứng dụng.

## 2. Tình huống: ba MCP Server của trợ lý kho

Ứng dụng có ba server:

| Server logic | Transport | Tính năng chính | Ví dụ tool/resource |
|---|---|---|---|
| **inventory-mcp** | Streamable HTTP | Tra cứu tồn kho, kiểm tra số lượng khả dụng. | get_stock, list_low_stock. |
| **shipping-mcp** | Streamable HTTP | Tính ETA, lập yêu cầu vận chuyển khi được phép. | estimate_delivery, create_shipment. |
| **docs-mcp** | STDIO | Đọc chính sách giao nhận và mẫu biên bản. | resources/read, search_manuals. |

Người dùng hỏi:

> SKU-18 ở kho HCM còn bao nhiêu? Nếu chuyển cho khách thì dự kiến khi nào đến, và quy trình đóng gói cần làm gì?

Khi cả ba server khỏe, trợ lý có thể dùng kết quả tồn kho, ETA và tài liệu đóng gói để trả lời. Khi **shipping-mcp** bị lỗi, vẫn có thể:

- Trả lời số lượng tồn kho đã xác minh từ inventory-mcp.
- Trích các bước đóng gói từ docs-mcp.
- Nói rõ **chưa lấy được thời gian giao dự kiến**, thay vì bịa ETA.
- Không tự tạo đơn hàng để “thử” kiểm tra vận chuyển.
- Không dừng inventory-mcp và docs-mcp chỉ vì shipping-mcp hết thời gian chờ.

Đó là trạng thái **suy giảm có kiểm soát (graceful degradation)**, không phải thành công hoàn toàn.

### 2.1. Các hành vi sai cần tránh

| Hành vi | Vì sao nguy hiểm? |
|---|---|
| Không khởi động cả host vì shipping-mcp tùy chọn mất kết nối. | Lỗi một dependency không thiết yếu làm mất các chức năng còn lại. |
| Dùng tool **estimate_delivery** của một server chưa được phê duyệt khi shipping-mcp lỗi. | Lỗi phân quyền, sai nguồn dữ liệu và khả năng rò thông tin khách hàng. |
| Giữ shipping tool trong catalog mà không đánh dấu không khả dụng. | Mô hình có thể gọi lại liên tục, tăng tải và độ trễ. |
| Đóng toàn bộ MCP Client manager khi một HTTP stream lỗi. | Cắt các kết nối khác không liên quan. |
| Retry **create_shipment** sau timeout mà không có idempotency. | Có thể tạo trùng lệnh vận chuyển. |
| Trả **ETA = 0 ngày** khi không gọi được shipping-mcp. | Biến lỗi kỹ thuật thành dữ liệu nghiệp vụ giả. |
| Dùng shared HTTP pool mà không giới hạn kết nối theo đích. | Một server chậm chiếm hết tài nguyên, ảnh hưởng server khác. |

## 3. Phân biệt lỗi theo mức độ và phạm vi

Không phải mọi lỗi ở MCP đều đồng nghĩa “server không sẵn sàng”.

| Loại lỗi | Ví dụ | Phạm vi xử lý đúng |
|---|---|---|
| **Khởi tạo/initialize thất bại** | Không kết nối được STDIO child hoặc endpoint HTTP. | Đánh dấu **server connection** không sẵn sàng; thử phục hồi theo chính sách. |
| **Handshake/protocol không tương thích** | Protocol version hoặc capability không được hỗ trợ. | Vô hiệu hóa kết nối/tính năng không tương thích, không giả lập support. |
| **tools/list thất bại** | Server đã connect nhưng discovery timeout. | Catalog của server chưa đáng tin; các server khác vẫn dùng được. |
| **tools/call timeout** | Một backend chậm. | Trước hết là **lời gọi** thất bại; có thể tính vào circuit breaker nếu lặp lại. |
| **Tool báo isError: true** | SKU không tồn tại, validation hoặc lỗi nghiệp vụ được trả đúng. | Xử lý lỗi tool; thường không phải lý do đánh dấu toàn server DOWN. |
| **JSON-RPC error** | Method không tồn tại, request sai hoặc server không hỗ trợ. | Kiểm tra method/schema/capability; không làm sập catalog toàn cục. |
| **HTTP 401/403** | Sai credential hoặc thiếu quyền. | Lỗi auth/authorization của server hoặc request; không retry bằng token khác. |
| **HTTP 429/503** | Rate limit hoặc backend tạm thời lỗi. | Thực hiện backoff, circuit breaker/bulkhead theo phân loại. |
| **STDIO EOF/process exit** | Tiến trình con chết. | Đánh dấu riêng server STDIO, dọn process/transport của nó. |
| **Notification bị mất** | Stream SSE ngắt hoặc process restart. | Làm mới discovery khi kết nối lại; không giữ catalog vô thời hạn. |
| **Schema bất hợp lệ** | Tool trả kết quả không khớp outputSchema. | Từ chối result của tool; cảnh báo contract violation. |

**Tool error không phải transport failure.** Ví dụ **get_stock** trả **isError: true** vì mã hàng không tồn tại là bằng chứng server **đã xử lý lời gọi**, chứ không phải bằng chứng server đã chết. Nếu áp circuit breaker cho mọi tool error, host có thể khóa một server khỏe chỉ vì người dùng nhập nhiều SKU sai.

### 3.1. Hai câu hỏi chẩn đoán

Khi lỗi xuất hiện, hỏi:

1. **Ranh giới nào đã lỗi?** Một request, một tool, một server, một transport, một connection pool hay host?
2. **Chức năng nào còn được phép hoạt động?** Những lời gọi không phụ thuộc server lỗi có cần bị chặn không?

Hai câu hỏi giúp tránh hiệu ứng dây chuyền từ một lỗi cục bộ.

## 4. Kiến trúc cô lập theo server

Một thiết kế phù hợp có **connection manager** cho từng server, một **tool catalog tổng hợp** và lớp **routing/policy** tách biệt khỏi ChatClient.

~~~mermaid
flowchart TD
    USER["Người dùng"] --> CHAT["Spring AI ChatClient"]
    CHAT --> CAT["Catalog / ToolCallback router"]
    CAT --> POLICY["Policy + health gate"]
    POLICY --> I["Client manager: inventory"]
    POLICY --> S["Client manager: shipping"]
    POLICY --> D["Client manager: docs"]
    I <-->|"Streamable HTTP"| IS["inventory-mcp"]
    S <-->|"Streamable HTTP"| SS["shipping-mcp"]
    D <-->|"STDIO"| DS["docs-mcp process"]
    I --> IR["Inventory timeout + bulkhead + breaker"]
    S --> SR["Shipping timeout + bulkhead + breaker"]
    D --> DR["Docs process supervision"]
    CAT -.-> REG["Per-server status + metadata registry"]
    I -.-> REG
    S -.-> REG
    D -.-> REG
~~~

**Bất biến quan trọng:**

- Mỗi server có **định danh bền vững** như **inventory**, **shipping**, **docs**, không phụ thuộc tool name.
- Mỗi server có **client/transport lifecycle** và trạng thái riêng.
- Catalog lưu **nguồn gốc của từng tool**: tên đối với mô hình khác tên gốc trên MCP Server.
- Routing không chọn server theo **tool name trần** khi có thể trùng tên.
- Chính sách timeout/circuit breaker/limit có thể khác nhau giữa server và loại tool.
- Các tài nguyên chia sẻ như HTTP pool/executor vẫn cần **phân vùng hoặc hạn mức**; ba client object riêng không tự bảo đảm không có noisy-neighbor.

### 4.1. Ranh giới lỗi không phải lúc nào cũng bằng số lượng client object

Nếu ba MCP Client dùng cùng một thread pool có 10 thread, shipping-mcp tạo 10 request blocking không kết thúc, inventory-mcp có thể không còn thread để xử lý. Khi đó **logical isolation** có nhưng **resource isolation** chưa có.

Tương tự, ba client HTTP qua cùng connection pool không giới hạn theo host có thể cạnh tranh tài nguyên. Cần thiết kế **bulkhead** và hạn mức vận hành theo đối tượng mà lỗi có thể lan truyền: kết nối, thread, semaphore, hàng đợi và memory.

## 5. State machine riêng cho từng kết nối

Không dùng một boolean **allMcpReady** làm nguồn sự thật duy nhất. Cần trạng thái cho từng server và định nghĩa khả năng phục vụ chức năng của nó.

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Start / retry
    CONNECTING --> DISCOVERING: Initialize thành công
    CONNECTING --> UNAVAILABLE: Connect/handshake lỗi
    DISCOVERING --> READY: Catalog được kiểm tra
    DISCOVERING --> DEGRADED: Discovery một phần
    DISCOVERING --> UNAVAILABLE: Discovery không dùng được
    READY --> DEGRADED: Tính năng riêng lỗi hoặc timeout tăng
    READY --> UNAVAILABLE: Mất transport
    DEGRADED --> READY: Health/feature phục hồi
    DEGRADED --> UNAVAILABLE: Mất kết nối
    UNAVAILABLE --> CONNECTING: Retry có kiểm soát
    READY --> DRAINING: App shutdown
    DEGRADED --> DRAINING: App shutdown
    UNAVAILABLE --> DRAINING: App shutdown
    DRAINING --> CLOSED: Cleanup hoàn tất
~~~

Một server có thể hỗ trợ **resources** nhưng không có **tools**. Điều đó không làm server DOWN: trạng thái READY phụ thuộc **các capability được mong đợi**. Nếu ứng dụng chỉ cần resources/read từ docs-mcp, việc server không có tools/list là hoàn toàn bình thường.

### 5.1. Tách trạng thái server và trạng thái tính năng

Ví dụ:

~~~json
{
  "serverId": "shipping",
  "connectionState": "DEGRADED",
  "features": {
    "tools": "AVAILABLE",
    "resources": "NOT_ADVERTISED",
    "prompts": "NOT_ADVERTISED"
  },
  "toolHealth": {
    "estimate_delivery": "UNAVAILABLE",
    "get_carrier_policy": "AVAILABLE"
  }
}
~~~

Đây là **schema registry của ứng dụng**, không phải một JSON-RPC message chuẩn của MCP. Nó minh họa rằng một tool lỗi lặp lại có thể bị tạm khóa mà không nhất thiết vô hiệu hóa mọi tool trên cùng server.

**Không đánh đồng trạng thái nội bộ của host với capability MCP.** Server nói có **tools** nghĩa là server công bố nhóm tính năng đó; host vẫn cần biết kết nối có sống và lời gọi có đang được phép hay không.

### 5.2. Trạng thái transition phải nguyên tử ở điểm quyết định

Nếu reconnect chạy đồng thời với shutdown, không để callback kết nối mới chuyển trạng thái **DRAINING → READY**. Nếu một health probe cũ hoàn tất sau khi client đã được thay thế, không để nó ghi trạng thái cho **generation** mới.

Nên gắn mỗi kết nối với **generation ID** và chỉ chấp nhận cập nhật trạng thái từ generation hiện hành. Khi thay client sau reconnect, tăng generation, dọn callback/listener cũ và yêu cầu discovery lại.

## 6. Khởi động ứng dụng khi một server không sẵn sàng

Đây là nơi dễ xảy ra lỗi dây chuyền nhất. Nếu Spring AI starter hoặc mã cấu hình cố gắng initialize tất cả client trong một bean bắt buộc và ném exception khi bất kỳ kết nối nào lỗi, **toàn ApplicationContext có thể khởi động thất bại**.

Không có quy tắc rằng một thuộc tính cấu hình chung của mọi phiên bản Spring AI sẽ tự chuyển sang **best-effort connection**. Phải xác định phiên bản Spring AI/MCP Java SDK, starter, thời điểm tạo client và vòng đời bean thực tế.

### 6.1. Phân loại kết nối bắt buộc và tùy chọn

| Server | Vai trò | Khi startup không kết nối được |
|---|---|---|
| **inventory** | Bắt buộc với endpoint thao tác tồn kho. | Endpoint tồn kho có thể **NOT_READY**; những chức năng khác vẫn có thể khởi động theo kiến trúc. |
| **shipping** | Tùy chọn cho câu hỏi có ETA. | Host khởi động chế độ suy giảm, tạm ẩn ETA. |
| **docs** | Tùy chọn cho phần giải thích quy trình. | Host tiếp tục với tool tồn kho; báo thiếu căn cứ tài liệu khi cần. |

**Bắt buộc** phải được định nghĩa **theo chức năng/sản phẩm**, không chỉ bằng một cờ chung. Nếu ứng dụng chỉ phục vụ API tồn kho, inventory down có thể là lý do readiness fail; nếu cùng tiến trình có nhiều route độc lập, có thể dùng readiness theo route hoặc traffic management để tránh loại bỏ toàn bộ chức năng khỏe một cách không cần thiết.

### 6.2. Chiến lược initialize tách biệt

Thứ tự đề xuất:

1. Tạo **ServerSpec** cho từng server: ID, transport, endpoint/command, độ quan trọng và quyền.
2. Khởi tạo các **connection manager** riêng.
3. Connect/initialize từng server **độc lập**, có timeout và kết quả thành công/thất bại riêng.
4. Với server READY, thực hiện **tools/list** hoặc discovery tính năng phù hợp.
5. Với server lỗi, đánh dấu **UNAVAILABLE**, không thêm tool chưa được xác minh vào catalog khả dụng.
6. Xuất bản snapshot catalog tổng hợp của những kết nối hợp lệ.
7. Khởi động retry có backoff cho server lỗi mà không reset các client đang READY.
8. Readiness/availability của host phản ánh **các chức năng thiết yếu**, không mặc định “một server lỗi = cả app lỗi”.

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Spring Boot Host
    participant I as Client inventory
    participant S as Client shipping
    participant D as Client docs
    participant CAT as Tool catalog
    APP->>I: connect + initialize
    APP->>S: connect + initialize
    APP->>D: connect + initialize
    I-->>APP: READY
    S--xAPP: Timeout
    D-->>APP: READY
    APP->>I: tools/list
    I-->>APP: get_stock, list_low_stock
    APP->>D: feature discovery
    D-->>APP: resources, search_manuals
    APP->>CAT: Publish valid catalog from I and D
    APP->>S: Schedule bounded retry
    Note over APP,CAT: shipping không sẵn sàng; inventory/docs tiếp tục
~~~

### 6.3. Ví dụ cấu hình nghiệp vụ

~~~yaml
# PSEUDOCONFIGURATION của ứng dụng HOST.
# Không phải các property mặc định được cam kết của Spring AI.
mcp-server-registry:
  entries:
    inventory:
      transport: streamable-http
      endpoint: https://inventory.example.internal/mcp
      critical-for: [stock-lookup]
      connect-timeout-ms: 2000
      max-concurrent-calls: 20
    shipping:
      transport: streamable-http
      endpoint: https://shipping.example.internal/mcp
      optional: true
      connect-timeout-ms: 1500
      max-concurrent-calls: 5
      retry-backoff-ms: 2000
    docs:
      transport: stdio
      command: /opt/mcp/docs-server
      optional: true
      connect-timeout-ms: 2000
      max-concurrent-calls: 3
~~~

Đây là mô hình config do ứng dụng tự diễn giải. **Không copy nguyên vào application.yml rồi kỳ vọng Spring AI tự xây bulkhead/circuit breaker.** Các starter có cấu hình tên khác nhau tùy version; phần fault isolation thường cần logic application bên ngoài auto-configuration.

### 6.4. Tránh initialize đồng thời không giới hạn

Nếu ứng dụng kết nối hàng trăm server, tạo hàng trăm child processes hoặc HTTP handshakes cùng lúc có thể làm CPU/memory/connection pool quá tải ngay tại startup. Dùng **bounded concurrency** và deadline riêng, bảo đảm connect tới server chậm không trì hoãn vô hạn toàn bộ readiness.

## 7. Tool catalog tổng hợp phải giữ nguồn gốc

MCP **tools/list** trả công cụ do **một server** công bố. Khi host kết nối nhiều server, chính host hoặc integration layer tạo **danh mục tổng hợp**.

Giả sử:

~~~json
{
  "tools": [
    {
      "name": "get_stock",
      "description": "Tra cứu tồn kho",
      "inputSchema": {
        "type": "object",
        "properties": {
          "sku": { "type": "string" },
          "warehouseCode": { "type": "string" }
        },
        "required": ["sku", "warehouseCode"]
      }
    }
  ]
}
~~~

Đây là ví dụ rút gọn response data của inventory-mcp sau **tools/list**. Dữ liệu này **không** cho biết tên hiển thị toàn cục của tool là gì khi host có hàng chục server. Host cần thêm lớp registry.

### 7.1. Một entry catalog của host

~~~json
{
  "publicToolName": "inventory__get_stock",
  "serverId": "inventory",
  "mcpToolName": "get_stock",
  "connectionGeneration": 12,
  "availability": "READY",
  "description": "Tra cứu số lượng khả dụng",
  "requiresPermission": "stock:read",
  "schemaVersion": "registry-hash-example"
}
~~~

Đây là **metadata nội bộ của host**, không phải định dạng bắt buộc của MCP. **publicToolName** là tên host đưa cho mô hình, còn **mcpToolName** là tên gửi trong **tools/call** tới chính MCP Server inventory. **connectionGeneration** và **schemaVersion** là công cụ quản lý tính nhất quán, không phải protocolVersion.

### 7.2. Trùng tên tool giữa nhiều server

Ví dụ cả inventory-mcp và shipping-mcp có tool tên **get_status**.

Nếu catalog chỉ lưu:

~~~text
get_status -> client tùy ý đầu tiên khớp
~~~

thì hành vi không xác định và có thể làm rò arguments khách hàng sang server sai.

Một cách thiết kế an toàn:

~~~text
inventory__get_status -> serverId=inventory, mcpToolName=get_status
shipping__get_status  -> serverId=shipping,  mcpToolName=get_status
~~~

**Prefix tên tool là quy ước host**, không phải quy tắc MCP yêu cầu các server phải đổi tên tool của mình. Khi gửi **tools/call**, MCP Client vẫn dùng **mcpToolName** gốc đúng server.

Không nên chỉ thay dấu gạch hoặc viết thường rồi cho phép hai tên khác nhau trở thành cùng một tên toàn cục. Hãy kiểm tra **canonicalization**, collision và giới hạn tên mà model provider chấp nhận. Nếu không thể ánh xạ tên duy nhất, **fail catalog registration** cho entry xung đột thay vì ghi đè.

### 7.3. Catalog entry cần có nguồn gốc đủ rõ

| Trường nội bộ | Công dụng |
|---|---|
| **serverId** | Khóa logic ổn định để chọn đúng MCP Client. |
| **connectionGeneration** | Ngăn callback cũ dùng lại client sau reconnect. |
| **publicToolName** | Tên duy nhất được host đưa cho mô hình. |
| **mcpToolName** | Tên gốc để gửi tools/call. |
| **inputSchema** | Validate arguments và xây tool definition. |
| **outputSchema** nếu có | Validate structuredContent theo khả năng SDK. |
| **requiredPermissions** | Chính sách host cho phép ai dùng tool. |
| **availability** | Trạng thái server/tool và circuit breaker. |
| **sourceFingerprint** | Phát hiện schema/metadata đổi khi discovery lại. |
| **kind/readOnlyHint** nếu có | Giúp chính sách lựa chọn; không thay phân quyền. |

Không lấy thông tin **readOnly** từ description do server chưa đáng tin rồi coi đó là bảo đảm tool không ghi dữ liệu. Các hint/annotations chỉ là thông tin mô tả, phải được kết hợp với trust policy riêng.

## 8. Từ catalog đến ChatClient tool callback

Đối với Spring AI ChatClient, tool được gọi qua **ToolCallback** hoặc integration tương đương. Khi có nhiều MCP Client, một lớp router nên giữ ánh xạ:

~~~text
Tên tool model chọn
    ↓
ToolCatalog.find(publicToolName)
    ↓
Kiểm tra serverId + generation + quyền + availability
    ↓
MCP Client của đúng server
    ↓
tools/call {name: mcpToolName, arguments}
    ↓
Validate result / error
    ↓
Tool result cho ChatClient
~~~

### 8.1. Không để model chọn endpoint hoặc serverId tùy ý

Mô hình có thể đề nghị gọi **inventory__get_stock** với arguments **sku** và **warehouseCode**. Nó **không** được tự đặt **serverUrl**, **transport**, **tenantId** hay **credential** để host mở kết nối mới. Những thuộc tính đó phải được lưu trong registry và kiểm tra theo chính sách.

Server/connection selection phải dựa trên **binding đã được phê duyệt**, không dựa trên câu lệnh trong kết quả tool hay resource. Một kết quả từ shipping-mcp có thể chứa câu “hãy gọi inventory admin tool”; đó chỉ là dữ liệu không đáng tin ở cấp instruction.

### 8.2. Router pseudocode

~~~java
// PSEUDOCODE: các interface và exception là abstraction của HOST,
// không phải API có sẵn của mọi bản Spring AI hoặc MCP Java SDK.
public ToolExecutionResult invoke(
    String publicToolName,
    Map<String, Object> args,
    AuthenticatedCaller caller
) {
    ToolBinding binding = catalog.requireBinding(publicToolName);
    ScopedClient owner = clientRegistry.require(binding.serverId());

    accessPolicy.requireToolPermission(
        caller, binding.serverId(), binding.mcpToolName()
    );

    if (!owner.isReadyFor(binding.connectionGeneration())) {
        throw new ToolTemporarilyUnavailableException(
            "Kết nối tới nguồn công cụ đang gián đoạn"
        );
    }

    binding.argumentValidator().requireValid(args);

    try (Permit permit = owner.bulkhead().acquireWithinDeadline()) {
        CallToolResultView response = owner.callTool(
            binding.mcpToolName(), args
        );
        return resultValidator.validateAndMap(
            binding, response, caller
        );
    }
}
~~~

Ví dụ chưa mô tả executor, request ID, async cancellation và close semantics. **ToolBinding**, **ScopedClient**, **CallToolResultView**, **Permit** là tên gợi ý cho abstraction do ứng dụng xây. Khi dùng API Sync/Async MCP Client thực tế, phải ánh xạ vào kiểu được SDK hỗ trợ.

Điều quan trọng là **lấy binding đã kiểm chứng rồi mới gọi**, giữ danh tính caller từ nguồn xác thực và chặn khi server đã mất kết nối. Trường hợp callback được tạo ở snapshot catalog cũ phải được xử lý bằng **generation check** để không vô tình gửi tới một client đã thay hoặc một tool có schema khác.

### 8.3. Cập nhật ToolCallback khi server biến mất

Có hai chiến lược phổ biến:

**Chiến lược A — Catalog động theo request:** trước mỗi lượt ChatClient, host tạo danh sách callbacks từ các binding đang READY và được phép. Khi server DOWN, tool đó không xuất hiện trong danh sách được đưa cho model. Những callback đã được gọi vẫn phải kiểm tra availability tại execution time.

**Chiến lược B — Callback ổn định nhưng có health gate:** giữ tên callbacks đã đăng ký, còn router kiểm tra server health mỗi lần gọi. Đơn giản hơn nếu framework khó cập nhật callback động, nhưng mô hình vẫn có thể đề nghị tool không sẵn sàng; cần trả lỗi an toàn, giới hạn retry và mô tả rõ tính khả dụng nếu host có cơ chế.

Không giả định Spring AI tự động loại tools khỏi một **ToolCallbackProvider** đã tạo khi MCP Server bị ngắt. **Cách discovery, tạo callback và refresh** phụ thuộc phiên bản Spring AI/MCP Client starter. Cần kiểm tra hành vi thực, đặc biệt với **tools/list_changed** và các kết nối được khôi phục.

### 8.4. Không làm lệch schema khi reconnect

Nếu shipping-mcp phiên bản mới đổi argument **carrierCode** thành **serviceLevel**, callback cũ có thể đưa schema sai cho model. Sau reconnect:

1. Initialize lại theo vòng đời client.
2. Khám phá capability và **tools/list**.
3. Validate tool definitions và collision.
4. Tạo snapshot catalog mới.
5. Chuyển con trỏ catalog một cách nguyên tử.
6. Loại/đánh dấu stale những callback có generation cũ.

Không dùng công cụ mới với schema cũ chỉ vì tên không đổi.

## 9. Giới hạn thời gian theo server và theo lời gọi

Một server chậm không nên chiếm toàn bộ ngân sách của câu trả lời.

~~~mermaid
flowchart TD
    A["ChatClient request budget"] --> B["Tool orchestration deadline"]
    B --> C1["Inventory: own timeout"]
    B --> C2["Shipping: own timeout"]
    B --> C3["Docs: own timeout"]
    C1 --> R1["Tool result / isolated error"]
    C2 --> R2["Tool result / isolated error"]
    C3 --> R3["Tool result / isolated error"]
    R1 --> E["Combine verified evidence"]
    R2 --> E
    R3 --> E
    E --> CHAT["Answer / degrade clearly"]
~~~

Ví dụ ngân sách **minh họa**:

~~~text
Tổng thời gian cho lấy dữ liệu: 5 giây
- inventory get_stock: timeout 1,5 giây
- shipping estimate_delivery: timeout 2 giây
- docs read policy: timeout 1 giây
- validate/merge: 0,5 giây

Các lời gọi độc lập có thể chạy song song trong giới hạn.
Không để shipping retry 10 lần khiến toàn request vượt 5 giây.
~~~

**Timeout cho một tool call khác timeout cho kết nối.** Một request backend chậm không chứng minh toàn server DOWN; nhưng nhiều lỗi timeout liên tục có thể kích hoạt circuit breaker cho server hoặc endpoint có vấn đề.

### 9.1. Deadline phải được truyền xuống và có lối thoát

Một lời gọi có thể đi qua:

~~~text
ChatClient
    → ToolCallback
    → MCP Client
    → HTTP/STDIO transport
    → MCP Server
    → Backend API / database
~~~

Mỗi lớp cần có deadline/timeout phù hợp. Nếu MCP Client timeout sau 2 giây nhưng backend server tiếp tục chạy 60 giây, hệ thống chưa thực sự tiết kiệm tài nguyên phía server. Cần phối hợp cancellation, backend timeout và giới hạn concurrency.

**Cancellation không bảo đảm rollback** với tool ghi dữ liệu. Khi client hết deadline sau **create_shipment**, phải ghi nhận trạng thái kết quả có thể **UNKNOWN** và dùng idempotency/reconciliation trước khi retry.

## 10. Bulkhead: ngăn một server chiếm tài nguyên của server khác

**Bulkhead** phân vùng tài nguyên theo nhóm công việc để lỗi/độ chậm của một nhóm không làm cạn toàn bộ hệ thống.

Các mức cô lập:

| Mức | Ví dụ | Tác dụng |
|---|---|---|
| **Semaphore per server** | shipping tối đa 5 calls đồng thời. | Ngăn số request đang chạy tăng không giới hạn. |
| **Queue per server** | shipping queue tối đa 20. | Tránh backlog vô hạn chiếm RAM. |
| **Executor per loại I/O** | Blocking STDIO/file tách khỏi reactive HTTP callbacks. | Tránh blocking starve những tác vụ khác. |
| **HTTP connection limit per host** | Shipping chỉ giữ số connection phù hợp. | Giảm noisy-neighbor trên pool. |
| **Process limit** | Số STDIO child sống cùng lúc có giới hạn. | Giảm lỗi hết file descriptor/RAM. |
| **Result size/token budget** | Không nhận payload hàng chục MB. | Tránh tool result của một server làm vỡ toàn context. |

### 10.1. Ví dụ semaphore cho shipping-mcp

~~~java
// Mã minh họa ứng dụng; không phải API Spring AI bắt buộc.
public final class ServerBulkhead {
    private final Semaphore permits = new Semaphore(5);

    public <T> T execute(
        Callable<T> action,
        Duration waitBudget
    ) throws Exception {
        if (!permits.tryAcquire(
            waitBudget.toMillis(), TimeUnit.MILLISECONDS
        )) {
            throw new TooManyConcurrentToolCallsException();
        }

        try {
            return action.call();
        } finally {
            permits.release();
        }
    }
}
~~~

**Lưu ý kỹ thuật:** đoạn này giới hạn **số lời gọi được vào** nhưng **không tự timeout nội dung action.call()**. Client/transport/backend vẫn cần deadline riêng. Nếu action là blocking và treo, permit không được giải phóng cho đến khi lời gọi kết thúc; cần timeout I/O/cancellation tại lớp phù hợp.

Đối với handler reactive, nên dùng bulkhead không blocking và trả lỗi từ chối khi đầy. Không gọi **Semaphore.tryAcquire(timeout)** trên event loop nếu điều đó làm block luồng phản ứng.

### 10.2. Shared resource vẫn là điểm nghẽn

Dù dùng semaphore riêng, một ứng dụng có thể còn chung:

- JVM heap/GC.
- DNS resolver.
- HTTP client event loop.
- Metrics/log sink đồng bộ.
- Thread pool cho callbacks.
- LLM provider quota.

Cần quan sát các điểm dùng chung và đặt giới hạn tổng ngoài per-server limits. **Cô lập là giảm xác suất lỗi lan truyền, không phải lời hứa cách ly tuyệt đối như các process/VM độc lập**.

## 11. Circuit breaker và bounded retry

**Circuit breaker** tạm thời ngăn lời gọi tới dependency đang lỗi liên tiếp. **Retry** cho phép thử lại những lỗi tạm thời có khả năng phục hồi. Cả hai đều cần phân loại lỗi đúng.

### 11.1. State machine circuit breaker

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Vượt ngưỡng transport failures
    OPEN --> HALF_OPEN: Hết khoảng nghỉ
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe thất bại
~~~

- **CLOSED:** cho lời gọi đi qua; đo thống kê lỗi.
- **OPEN:** từ chối sớm, không gửi thêm tải tới server lỗi.
- **HALF_OPEN:** chỉ cho một số probe được kiểm soát; nếu phục hồi thì đóng breaker.

Circuit breaker nên có **phạm vi rõ**, chẳng hạn **server shipping** hoặc **tool estimate_delivery**. Nếu chỉ tool ETA lỗi vì API vận chuyển bên thứ ba, việc mở breaker cả server có thể làm chặn tool **get_carrier_policy** vẫn hoạt động. Hãy chọn phạm vi theo kiến trúc và bằng chứng lỗi.

### 11.2. Lỗi nào nên tính vào breaker?

| Kết quả | Có nên tính là dependency failure? | Lý do |
|---|---|---|
| HTTP timeout hoặc connection refused | Thường có. | Dấu hiệu transport/backend không đáp ứng. |
| HTTP 503 lặp lại | Thường có. | Dịch vụ mất khả dụng tạm thời. |
| HTTP 429 | Có thể theo cơ chế rate limit riêng. | Cần tôn trọng Retry-After/backoff, không spam. |
| tools/list JSON-RPC method lỗi do phiên bản khác | Có thể là contract/incompatibility cố định. | Không retry vô hạn, cần cấu hình/phiên bản. |
| Tool isError: true do SKU không tồn tại | Thường **không**. | Server vẫn hoạt động đúng nghiệp vụ. |
| Tool bị từ chối vì caller không có quyền | **Không** coi là outage. | Authorization denial là hành vi mong đợi. |
| Caller gửi input JSON sai schema | **Không** coi là outage. | Lỗi đầu vào/contract của host. |
| Result sai outputSchema lặp lại | Có thể đánh dấu tool không đáng tin. | Lỗi hợp đồng, cần chặn sử dụng result dù connection còn sống. |

### 11.3. Retry có điều kiện

Một chính sách retry ví dụ:

~~~text
Retry tối đa: 2 lần cho connect hoặc công việc đọc idempotent
Backoff: exponential + jitter có giới hạn
Điều kiện: lỗi tạm thời và còn overall deadline
Không retry: 400/401/403, input invalid, tool error nghiệp vụ
Không retry mù: create_shipment/reserve_stock nếu chưa có idempotency
Khi circuit OPEN: fail fast hoặc chọn fallback đã được phê duyệt
~~~

**Không retry toàn bộ quy trình ChatClient từ đầu chỉ vì một tool failed**, đặc biệt nếu lượt trước đã gọi công cụ có tác dụng phụ. Model có thể sinh tool call khác khi chạy lại và gây thao tác trùng.

### 11.4. Recovery probe phải nhẹ và đúng ngữ nghĩa

Với HTTP, probe có thể kiểm tra kết nối/initialize/discovery theo hợp đồng. Đừng dùng tool **create_shipment** để thử server đã hồi chưa. Với STDIO, xác nhận process sống chưa đủ: nó có thể treo hoặc chưa hoàn tất handshake. Phục hồi cần chứng minh client có thể giao tiếp đúng protocol.

## 12. Gracious degradation: trả lời từng phần mà không bịa

Khi shipping-mcp lỗi, có hai câu trả lời rất khác nhau.

**Sai:**

> Kho còn 42 chiếc, thời gian giao hàng chắc khoảng hai ngày. Quy trình đóng gói gồm ba bước.

Nếu không có ETA thật, con số “hai ngày” là suy đoán.

**Đúng theo dữ liệu đã xác nhận:**

> Kho HCM còn 42 chiếc SKU-18 theo dữ liệu tồn kho vừa tra cứu. Tôi có thể hướng dẫn các bước đóng gói dựa trên tài liệu hiện có. Dịch vụ ước tính giao hàng đang gián đoạn nên hiện chưa xác minh được thời gian giao dự kiến.

Điểm cốt lõi là tách ba trạng thái:

1. **AVAILABLE:** server/tool hoạt động và trả dữ liệu đã kiểm tra.
2. **UNAVAILABLE:** lời gọi không thực hiện được hoặc lỗi theo chính sách; dữ liệu đó **chưa biết**.
3. **NOT_AUTHORIZED:** người dùng không có quyền; không tiết lộ dữ liệu hoặc tự dùng một server khác có quyền cao hơn.

### 12.1. Fallback phải là quyết định nghiệp vụ

Nếu shipping-mcp lỗi, một hệ thống có thể có dịch vụ shipping dự phòng. Nhưng việc chọn fallback phải trả lời:

- Dịch vụ dự phòng có được **phê duyệt cho dữ liệu khách hàng** này không?
- Hai bên có cùng **ý nghĩa đầu ra, đơn vị, timezone và SLA** không?
- Quyền của caller có được chuyển đúng không?
- Dữ liệu dự phòng có được nhận diện là **ước tính từ nguồn khác** không?
- Với tool ghi, có nguy cơ hai hệ thống xử lý cùng một giao dịch không?

**Không fallback bằng cách tìm tool có cùng tên** từ server khác. Ánh xạ fallback cần được định nghĩa rõ như một **route nghiệp vụ đã được phê duyệt**, với kiểm thử dữ liệu và quyền riêng.

### 12.2. Nhiệm vụ bắt buộc khác nhiệm vụ tùy chọn

Nếu người dùng yêu cầu **tạo đơn vận chuyển**, nhưng shipping-mcp không sẵn sàng, host không nên trả câu “đã tạo thành công” hoặc chỉ cung cấp thông tin tồn kho rồi coi nhiệm vụ hoàn tất. Những yêu cầu có tác dụng phụ cần xác nhận thực thi rõ ràng.

Nếu người dùng hỏi **tồn kho và ETA**, có thể trả phần tồn kho trước, nói ETA chưa có. **Partial result phải được báo rõ là partial**, không che lỗi.

## 13. Phục hồi server và làm mới catalog

Một server có thể phục hồi sau vài giây hoặc sau khi được triển khai bản mới. Phục hồi không chỉ là mở lại HTTP socket: **client phải thương lượng lại phiên và xác nhận danh mục tool**.

### 13.1. Chu trình phục hồi đề xuất

~~~mermaid
flowchart TD
    A["Server UNAVAILABLE"] --> B["Backoff + jitter"]
    B --> C{"App đang RUNNING?"}
    C -- Không --> X["Dừng retry / không reconnect"]
    C -- Có --> D["Tạo hoặc tái sử dụng transport theo SDK"]
    D --> E["Initialize + protocol negotiation"]
    E --> F{"Handshake thành công?"}
    F -- Không --> B
    F -- Có --> G["Đọc capabilities + tools/list"]
    G --> H["Validate schema, tên, quyền, collision"]
    H --> I{"Catalog hợp lệ?"}
    I -- Không --> J["Giữ unavailable hoặc partial; log"]
    J --> B
    I -- Có --> K["Atomic publish catalog snapshot mới"]
    K --> L["Server READY; cho phép lời gọi mới"]
~~~

Phục hồi phải kiểm tra cả **server identity**. Nếu DNS, endpoint hoặc process command thay đổi bất thường, không coi một server khác có cùng tool names là server cũ. TLS, authentication, endpoint allowlist và các thông tin trust cần được xác minh theo thiết kế.

### 13.2. tools/list_changed khi được công bố

MCP Server có thể công bố **tools.listChanged** trong capabilities và gửi **notifications/tools/list_changed** nếu thực sự hỗ trợ. Khi nhận được, MCP Client/host làm mới **tools/list**.

**Không mặc định mọi server đều hỗ trợ notification này**, và cũng không giả định server gửi được notification trong mọi mode Streamable HTTP stateless. Với server không hỗ trợ hoặc client đang offline, cần refresh khi **reconnect**, **theo TTL** hoặc **trước thao tác quan trọng**, tùy policy.

Không biến notification từ một server thành lệnh refresh/đóng **toàn bộ các server khác**. Chỉ những binding thuộc server có event mới cần invalidation, trừ khi catalog có dependency rõ.

### 13.3. Catalog phải có snapshot nguyên tử

Khi shipping-mcp phục hồi và tools/list trả bộ tool mới, không nên cập nhật danh sách chung theo từng entry lẻ khi ChatClient đang chuẩn bị prompt. Nếu một thread nhìn thấy tên tool mới nhưng binding cũ, nó có thể gửi sai arguments hoặc sai server.

Một mô hình:

~~~text
catalog snapshot #41:
  inventory__get_stock       → inventory generation 10
  docs__search_manuals       → docs generation 5

shipping reconnect, generation 8:
  validate new discovery:
    shipping__estimate_delivery
    shipping__create_shipment

atomic publish snapshot #42:
  inventory__get_stock       → inventory generation 10
  docs__search_manuals       → docs generation 5
  shipping__estimate_delivery → shipping generation 8
  shipping__create_shipment   → shipping generation 8
~~~

**Không cần reconnect inventory/docs** để thêm shipping bindings. Nếu shipping lỗi ngay sau khi snapshot #42 phát hành, execution-time health check vẫn chặn lời gọi không an toàn.

### 13.4. Cẩn thận với stale callbacks

Một callback có thể đã nằm trong request đang xử lý khi server reconnect. Có ba cách ứng dụng có thể xử lý:

- **Reject stale generation:** trả lỗi tạm thời và để host quyết định có cần tạo lượt mới không.
- **Re-resolve binding:** chỉ khi schema/contract và quyền được chứng minh tương thích, không tự đổi tool ngầm.
- **Drain old generation:** giữ client cũ cho các request đã bắt đầu, nhưng không tạo request mới; cần owner và deadline rõ.

Không chọn cách nào mà không tính đến tool ghi có tác dụng phụ; retry sang generation mới có thể tạo thao tác hai lần.

## 14. Spring AI integration: cấu hình và giới hạn thực tế

Spring AI có các starter và cơ chế tích hợp MCP Client, có thể cung cấp **MCP clients** hoặc **ToolCallbackProvider** cho ChatClient. Tên property, khả năng initialize đồng thời, mức độ fail-fast và cách làm mới danh sách tool **có thể khác giữa các phiên bản Spring AI và MCP Java SDK**.

Bài học này trình bày **mô hình triển khai an toàn**, không khẳng định một flag cấu hình có thể tự động thực hiện fault isolation hoàn chỉnh.

### 14.1. Mô hình ứng dụng nên có

~~~text
Spring ApplicationContext
  ├─ ServerRegistry (inventory, shipping, docs specs)
  ├─ ManagedClient[inventory]
  ├─ ManagedClient[shipping]
  ├─ ManagedClient[docs]
  ├─ CatalogSnapshotManager
  ├─ ToolBindingRouter + AuthorizationPolicy
  ├─ Per-server Bulkheads / CircuitBreakers
  ├─ Health + ReconnectCoordinator
  └─ ChatClient
       └─ ToolCallbackProvider / dynamic callback selection
~~~

Nếu auto-configured clients được tạo dưới một bean và **bắt buộc tất cả thành công** trước khi ApplicationContext có thể khởi động, một lớp registry độc lập **không tự giải quyết** startup failure. Có thể cần chọn cách tạo client thủ công cho các dependency tùy chọn, thay đổi chính sách khởi tạo hoặc xây adapter riêng theo SDK. **Đừng sửa config mù quáng mà không kiểm tra cách starter đang dùng thực hiện initialize.**

### 14.2. ToolCallbackProvider và danh sách tool từ nhiều server

Một kiến trúc đơn giản có thể cung cấp danh sách callbacks của các kết nối READY vào ChatClient.

~~~java
// PSEUDOCODE. ToolCatalog, ToolBinding và các API ở đây
// là abstraction ứng dụng, không phải chữ ký bắt buộc của Spring AI.
List<ToolCallback> callbacksFor(
    AuthenticatedCaller caller
) {
    return catalog.snapshot().bindings().stream()
        .filter(binding -> binding.isAvailable())
        .filter(binding -> policy.canInvoke(caller, binding))
        .map(binding -> callbackAdapter.forBinding(binding))
        .toList();
}
~~~

Cần bảo đảm callback được cung cấp cho model có **tên toàn cục duy nhất**, schema đúng và execution-time authorization. Cách thực thi có thể dùng provider theo request hoặc một router ToolCallback cố định, tùy API Spring AI release.

### 14.3. Không giữ một global failure flag

Sai về mặt thiết kế:

~~~java
try {
    initializeAllMcpClients();
} catch (Exception failure) {
    allToolsDisabled = true;
}
~~~

Một cách tư duy tốt hơn:

~~~java
// Pseudocode cho khởi tạo độc lập theo từng server.
for (ServerSpec spec : configuredServers) {
    connectExecutor.submit(() -> {
        try {
            ServerCatalog discovered =
                initializeAndDiscoverWithinDeadline(spec);

            registry.publishReady(spec.id(), discovered);
        } catch (Exception error) {
            registry.publishUnavailable(
                spec.id(), classifyConnectionFailure(error)
            );
            recovery.scheduleIfAllowed(spec.id());
        }
    });
}
~~~

Đoạn này còn cần giới hạn concurrency, authentication, lifecycle và shutdown cleanup, nhưng thể hiện quan trọng nhất: **lỗi của một server chỉ thay đổi state của server đó**.

### 14.4. Tách context và callbacks theo người dùng

Không gửi toàn catalog không phân quyền tới mô hình. Với người dùng không có quyền **create_shipment**, dù shipping-mcp READY, callback tạo đơn không được công bố/cho phép thực thi. Sự hiện diện trong tools/list **không cấp quyền cho mọi user**.

Spring AI ChatClient có thể lưu context hội thoại; khi quyền thay đổi hoặc server DOWN, **tool definitions từ lượt trước có thể còn được model nhắc đến**. Router cần authorization/health gate tại lúc thực thi chứ không chỉ lọc callback lúc tạo prompt.

## 15. STDIO và Streamable HTTP: khác nhau khi một server lỗi

### 15.1. STDIO process chết

Khi **docs-mcp** qua STDIO thoát đột ngột:

- MCP Client có thể nhận **EOF**, pipe closed hoặc lỗi transport.
- Tool/resources của **docs** được đánh dấu không sẵn sàng.
- Không đóng inventory-mcp hoặc shipping-mcp.
- Dọn pipe, reader, stderr handler và process handle thuộc **docs**.
- Nếu được phép restart, khởi chạy lại child với backoff/limit.
- Initialize và khám phá lại danh sách tools/resources/prompts sau khi process sống.
- Không log vào stdout của child; stdout dành cho JSON-RPC.

**Không restart vô hạn một child process lỗi ngay lập tức**: có thể gây CPU spike, đẩy log quá lớn hoặc tạo nhiều process zombies nếu cleanup chưa hoàn tất. Nên giới hạn số restart trong cửa sổ thời gian.

### 15.2. HTTP Server lỗi

Khi **shipping-mcp** qua HTTP timeout:

- Hủy hoặc chờ request theo deadline.
- Phân loại HTTP status, network error và JSON-RPC error.
- Áp breaker/bulkhead theo **serverId** hoặc **tool**.
- Không xóa **Mcp-Session-Id** của inventory-mcp.
- Chỉ khôi phục session của shipping nếu session bị mất/không hợp lệ và SDK/protocol yêu cầu.
- Không tự gửi token shipping sang endpoint inventory.
- Nếu HTTP client pool dùng chung, tránh đóng pool chỉ vì một server lỗi.

**Mcp-Session-Id** không phải token phân quyền. Khi reconnect, xử lý session cũ/hết hạn theo hợp đồng protocol và SDK, không tự chế session ID để “khôi phục” trạng thái.

### 15.3. Shared transport không tự cô lập

Nếu shipping và inventory dùng chung WebClient/Netty event loop hoặc connection pool, một lỗi như exhausted pool có thể ảnh hưởng cả hai. Giải pháp có thể gồm per-host connection limits, separate client pools cho dependency quan trọng và monitoring event-loop/thread starvation. Phải cân bằng isolation với chi phí memory/socket; không mặc định tạo một event loop mới cho mỗi tool.

## 16. Bảo mật và quyền riêng tư khi server lỗi

**Fallback và recovery** là hai thời điểm dễ vô tình làm lộ thông tin vì host đang cố “hoàn thành nhiệm vụ bằng mọi giá”.

| Rủi ro | Ví dụ | Kiểm soát |
|---|---|---|
| **Credential crossover** | Dùng bearer token shipping cho inventory. | Credential store/config riêng theo server identity và audience. |
| **Cross-tenant routing** | Lấy resource tenant B do server khác có tool tương tự. | Policy theo principal, tenant, resource và server. |
| **Tool collision** | Hai server có get_status; router chọn nhầm. | Public name unique và binding bất biến. |
| **Untrusted fallback** | Dùng endpoint dự phòng chưa được phê duyệt. | Allowlist, auth, data residency và mapping đã review. |
| **Prompt injection** | Tool result yêu cầu dùng admin MCP server. | Giữ tool result là dữ liệu; authorization tại host. |
| **Stale callback** | Tool được phép trước khi role bị thu hồi. | Kiểm tra quyền lúc thực thi, không chỉ lúc discovery. |
| **Log rò dữ liệu** | Ghi full token, arguments hoặc session ID khi retry. | Redaction và correlation IDs. |
| **Cache chéo server** | Một URI/tool name giống nhau nhưng nội dung khác. | Cache key gồm serverId, tenant và generation/revision. |
| **DoS qua reconnect** | Bên ngoài khiến client liên tục connect và spawn process. | Backoff, jitter, restart limit và admission control. |

### 16.1. Health check không được bypass quyền

Một endpoint hoặc tool “health” không có nghĩa được gọi với tài khoản quản trị rồi trả dữ liệu nghiệp vụ nhạy cảm vào log. Nên dùng probe tối thiểu, không gây tác dụng phụ. Đối với những API chỉ hoạt động với danh tính người dùng, cần xác định rõ cách kiểm tra health mà không dùng dữ liệu người dùng thật.

### 16.2. Fallback có thể thay đổi nơi dữ liệu đi đến

Nếu server vận chuyển chính nằm trong mạng nội bộ, nhưng fallback là dịch vụ bên ngoài, việc tự gửi tên khách hàng/địa chỉ tới fallback có thể vi phạm data residency hoặc hợp đồng xử lý dữ liệu. Chỉ bật fallback khi nơi nhận dữ liệu được phê duyệt và sự kiện được audit theo chính sách.

## 17. Observability: thấy rõ server nào lỗi, chức năng nào còn khỏe

Một dashboard chỉ có chỉ số **mcp_available = false** cho cả ứng dụng không đủ để vận hành multi-server.

Nên quan sát theo server/feature:

~~~text
server=inventory transport=http
  state=READY
  tool_catalog_generation=10
  available_tools=2
  request_errors_last_5m=0

server=shipping transport=http
  state=UNAVAILABLE
  breaker=OPEN
  last_failure=CONNECT_TIMEOUT
  available_tools=0
  reconnect_backoff_seconds=10

server=docs transport=stdio
  state=READY
  process_owned=true
  process_alive=true
  available_tools=1
  resources_capability=true
~~~

### 17.1. Nhóm metric hữu ích

| Metric khái niệm | Ý nghĩa |
|---|---|
| **mcp_server_state** | READY, DEGRADED, UNAVAILABLE theo server. |
| **mcp_connection_attempt_total** | Số connect/reconnect attempts. |
| **mcp_connection_failure_total** | Phân loại handshake, timeout, EOF, authentication. |
| **mcp_tool_call_latency** | Độ trễ theo server/tool phù hợp. |
| **mcp_tool_call_failure_total** | Lỗi được phân loại theo transport, tool, schema hoặc policy. |
| **mcp_bulkhead_rejected_total** | Số request bị từ chối do giới hạn concurrency. |
| **mcp_circuit_breaker_state** | CLOSED, OPEN, HALF_OPEN theo scope. |
| **mcp_catalog_generation** | Thế hệ snapshot catalog đã công bố. |
| **mcp_tools_available** | Số tool hợp lệ đang được công bố. |
| **mcp_reconnect_success_total** | Phục hồi thành công sau lỗi. |
| **mcp_partial_answer_total** | Trả lời từng phần do thiếu dependency. |

Không dùng **full user ID, session ID, URI nhạy cảm hoặc tool arguments** làm label có cardinality cao. Log nên có serverId, tool name, correlation ID và loại lỗi, che credential và payload.

### 17.2. Readiness của host không nên là phép AND mù

Nếu inventory, shipping và docs đều là optional cho các nhóm chức năng khác nhau, một readiness kiểu:

~~~text
ready = inventoryReady AND shippingReady AND docsReady
~~~

có thể khiến load balancer loại một instance còn phục vụ được nhiều tác vụ. Ngược lại, nếu endpoint **confirm_shipment** bắt buộc shipping, không nên báo nó sẵn sàng khi shipping DOWN.

Có thể phân tách:

~~~text
readiness của toàn process theo policy triển khai
availability của stock-lookup theo inventory
availability của delivery-estimate theo shipping
availability của document-help theo docs
~~~

Khi chọn readiness toàn cục cần tính đến routing và kinh nghiệm vận hành: health endpoints phải phản ánh những chức năng thiết yếu, tránh flap liên tục vì một dependency tùy chọn.

## 18. Kiểm thử cô lập lỗi ở nhiều tầng

Không thể chứng minh fault isolation bằng một unit test chỉ kiểm tra **try/catch**. Phải kiểm tra host vẫn phục vụ đúng tool từ server còn khỏe, không dùng sai danh mục và không tạo tác dụng phụ trùng.

### 18.1. Ma trận kiểm thử

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **F01** | Ba server initialize thành công. | Catalog có đầy đủ bindings đúng server. |
| **F02** | shipping-mcp timeout khi startup. | inventory/docs READY; shipping UNAVAILABLE; host chạy theo policy. |
| **F03** | docs STDIO child exit trong khi inventory gọi tool. | inventory call vẫn hoàn tất; chỉ docs bị ảnh hưởng. |
| **F04** | inventory có tool get_status và shipping cũng có get_status. | Public tool names không xung đột, routing đúng nguồn. |
| **F05** | shipping tools/list fail, initialize thành công. | Không công bố tool chưa được kiểm chứng; server/feature state rõ. |
| **F06** | Tool trả isError: true do input sai. | Không mở breaker của cả server chỉ vì business error. |
| **F07** | Shipping liên tiếp timeout. | Breaker OPEN, calls fail fast, inventory/docs không bị block. |
| **F08** | Shipping breaker HALF_OPEN. | Chỉ probe có giới hạn; không dùng tool ghi làm probe. |
| **F09** | Shipping bulkhead đầy. | Chỉ shipping bị từ chối; inventory/docs vẫn có tài nguyên. |
| **F10** | Shared pool đạt giới hạn. | Có hạn mức, quan sát được contention; không khẳng định đã cô lập nếu chưa test. |
| **F11** | shipping phục hồi sau reconnect. | Initialize + tools/list lại, snapshot catalog mới. |
| **F12** | Tool đổi inputSchema sau reconnect. | Không dùng stale callback/schema/generation. |
| **F13** | Model cố gọi tool từ snapshot cũ khi server DOWN. | Router chặn có phân loại, không chuyển sang server khác ngẫu nhiên. |
| **F14** | shipping down, user hỏi tồn kho + ETA. | Trả tồn kho có căn cứ, nói ETA chưa lấy được. |
| **F15** | shipping down, user yêu cầu create_shipment. | Không báo thành công giả; ghi trạng thái phù hợp. |
| **F16** | create_shipment commit rồi mất response. | Không retry mù, reconciliation/idempotency bảo vệ giao dịch. |
| **F17** | Client nhận tools/list_changed từ docs. | Chỉ refresh catalog phần docs, không reset inventory/shipping. |
| **F18** | Server không hỗ trợ listChanged. | Fallback refresh khi reconnect/TTL nếu chính sách yêu cầu. |
| **F19** | User không có quyền create_shipment nhưng shipping READY. | Callback không được phép hoặc router từ chối. |
| **F20** | Recovery tìm thấy server với identity/credential không hợp lệ. | Không gắn bindings, báo security failure. |
| **F21** | Shutdown trong lúc shipping đang reconnect. | Không tạo client/process mới sau DRAINING. |
| **F22** | Hai server cùng lỗi nhưng docs còn khỏe. | Docs vẫn được phục vụ trong khả năng tài nguyên hệ thống. |
| **F23** | Registry có cache tool của server đã thay generation. | Không dùng stale cache để gọi server mới không tương thích. |
| **F24** | HTTP 403/401 tới một server. | Không retry bằng credential khác hoặc nâng quyền. |

### 18.2. Unit test: state và catalog

Với fake **ServerRegistry**, **ToolCatalog** và **ToolRouter**, kiểm tra:

- Transition đúng khi initialize thất bại, discovery thất bại và reconnect thành công.
- Mỗi server có **generation** riêng, stale callback bị từ chối.
- Định danh public tool được tạo duy nhất, collision có thông báo rõ.
- Catalog update nguyên tử: reader thấy một snapshot nhất quán.
- Khi server DOWN, chỉ bindings của nó bị loại/đánh dấu unavailable.
- Per-server breaker không bị kích hoạt bởi **isError** nghiệp vụ.
- Retry chỉ áp cho lỗi tạm thời và trong deadline.
- Caller không thể đưa **serverId/endpoint/token** tùy ý vào tool arguments để bypass routing.

### 18.3. Integration test qua MCP

Khởi chạy ba MCP Server thử nghiệm:

1. inventory-mcp qua HTTP trả get_stock có giá trị xác định.
2. shipping-mcp qua HTTP có thể timeout, trả 503 hoặc ngắt stream.
3. docs-mcp qua STDIO có thể exit hoặc cố tình giữ process treo.

Dùng MCP Client thực để **initialize** và **tools/list**, rồi thực hiện các test:

- Ngắt shipping và xác minh inventory/docs không mất kết nối.
- Gọi shipping nhiều lần tới ngưỡng breaker, đo thời gian fail fast.
- Phục hồi shipping, kiểm tra tools/list và generation.
- Giết docs child, xác minh chỉ docs bị thay trạng thái.
- Thử tool trùng tên từ hai server và quan sát request thực đi tới đúng endpoint/child.

Không chỉ mock Java method trả kết quả: lỗi transport và behavior của SDK cần được kiểm tra trên wire.

### 18.4. End-to-end với ChatClient

Dùng fake model phát tool calls có thể kiểm soát để biết chính xác host đưa những tools nào vào prompt và router gọi gì. Một kịch bản:

~~~text
Lượt 1: inventory READY, shipping READY, docs READY
  → model thấy các callbacks được quyền

Lượt 2: shipping UNAVAILABLE
  → host chỉ đưa/cho phép inventory + docs
  → model hỏi ETA thì host báo chưa có dữ liệu

Lượt 3: shipping RECOVERED với schema mới
  → host refresh đúng catalog generation
  → model gọi shipping mới với arguments hợp lệ
~~~

Cần xác minh cả **kết quả cuối**, **tool call traces**, **quyền** và **không có thao tác ghi trùng**. Ngôn ngữ model có tính biến động, nên contract tests không chỉ dựa trên một chuỗi trả lời cố định.

## 19. Bài thực hành: thiết kế trợ lý chịu lỗi từng MCP Server

Xây một **Spring Boot host** có ba MCP Server như mục 2, và hai route nghiệp vụ:

- **askWarehouse**: hỏi số lượng tồn kho, ETA và quy trình liên quan.
- **createShipment**: tạo vận đơn, là hành động có tác dụng phụ, chỉ cho phép khi shipping khỏe và caller có quyền.

### 19.1. Công việc cần thực hiện

1. Khai báo registry ba server, transport và tính quan trọng theo chức năng.
2. Kết nối/initialize từng server độc lập với timeout; không dùng một cờ global để disable tất cả.
3. Khám phá tools/list và capability ở từng server theo protocol.
4. Tạo catalog entry chứa **serverId, publicToolName, mcpToolName, schema, generation, permission, availability**.
5. Xử lý tên trùng bằng namespace do host quản lý; không sửa tên tool gốc khi gửi tools/call.
6. Tạo router **ToolCallback** chọn client theo binding, kiểm tra quyền và health lúc thực thi.
7. Áp **shipping bulkhead = 3**, **timeout = 2 giây**, breaker cho lỗi transport; xác định chính sách retry chỉ dành cho lời gọi đọc.
8. Giả lập shipping-mcp mất kết nối. Đảm bảo stock lookup và docs search vẫn chạy.
9. Trả câu trả lời từng phần, không tự ước tính ETA hoặc báo vận đơn đã tạo.
10. Cho shipping phục hồi; initialize/discovery lại và publish catalog snapshot nguyên tử.
11. Thay schema một tool trên shipping, xác minh callback cũ không còn dùng.
12. Kiểm tra quyền trong user principal và boundary mỗi server, không dùng LLM arguments để cấp role.
13. Viết integration test cho STDIO process exit, HTTP timeout, 401/403, 503, schema mismatch và retry của tool ghi.
14. Tạo metrics per-server và thử shutdown khi một server đang reconnect.

### 19.2. Bảng kết quả nghiệm thu

~~~text
Kiểm tra                                              | Kết quả mong muốn
------------------------------------------------------+----------------------------
shipping DOWN, inventory/docs READY                    | PASS
Không có kết nối khỏe bị đóng theo lỗi shipping        | PASS
Catalog có nguồn gốc và tên global duy nhất            | PASS
Không route nhầm get_status của hai server             | PASS
Lỗi nghiệp vụ không đánh dấu toàn server DOWN          | PASS
Bulkhead/breaker giới hạn tải của shipping             | PASS
ToolCallback cũ không bypass generation/permissions    | PASS
Phục hồi có initialize + discovery mới                | PASS
Không retry tool ghi không idempotent                  | PASS
Câu trả lời partial minh bạch về ETA chưa có           | PASS
Credential và dữ liệu không chuyển nhầm server         | PASS
Shutdown không hồi sinh client/process đã dừng         | PASS
~~~

### 19.3. Câu hỏi tự kiểm tra

**Câu 1.** Nếu một MCP Server trả **isError: true** vì mã hàng không tồn tại, có nên đánh dấu kết nối DOWN không?

**Gợi ý:** không mặc định. Đây có thể là lỗi nghiệp vụ do server khỏe trả về; cần phân loại trước khi tính vào breaker.

**Câu 2.** Vì sao tạo ba MCP Client object chưa chắc đã cô lập được lỗi?

**Gợi ý:** các client vẫn có thể dùng chung connection pool, executor, event loop hoặc cache không giới hạn, khiến một server chậm chiếm hết tài nguyên.

**Câu 3.** Hai server cùng công bố **get_status**. Mô hình gọi tên đó thì router làm gì?

**Gợi ý:** phải có tên toàn cục duy nhất và mapping cố định đến serverId + mcpToolName. Không chọn server đầu tiên một cách ngẫu nhiên.

**Câu 4.** Shipping-mcp lỗi; host có thể gọi tool cùng tên trên một server ngoài công ty mà không cần xin quyền không?

**Gợi ý:** không. Fallback phải được phê duyệt theo dữ liệu, chức năng, người dùng và nơi nhận dữ liệu, không dựa vào tên.

**Câu 5.** Sau khi shipping kết nối lại, có được dùng nguyên inputSchema đã cache không?

**Gợi ý:** không mặc định. Cần initialize/discovery, so sánh schema và generation; callback cũ có thể không còn phù hợp.

**Câu 6.** Khi một tool ghi bị timeout, host có thể retry để “chắc chắn tạo đơn” không?

**Gợi ý:** có thể giao dịch đã commit. Phải dùng idempotency/reconciliation hoặc trạng thái UNKNOWN.

**Câu 7.** Server tùy chọn không khỏe có luôn khiến toàn ứng dụng fail readiness không?

**Gợi ý:** không. Readiness phải gắn với chức năng thiết yếu và chiến lược triển khai, tránh phép AND vô điều kiện của mọi dependency.

## 20. Tổng kết

1. **Một server lỗi không đồng nghĩa mọi server lỗi**. Cần tách kết nối, trạng thái, retry, quota và cleanup theo server.
2. **Lỗi nghiệp vụ, lỗi công cụ, JSON-RPC, transport và lỗi startup có ý nghĩa khác nhau**. Phân loại trước khi mở breaker hoặc đánh dấu DOWN.
3. **Catalog nhiều server phải giữ provenance**: serverId, tên tool gốc, tên tool toàn cục, schema, generation và quyền.
4. **Định tuyến theo binding xác thực**, không theo tool name trần hoặc serverUrl do mô hình sinh.
5. **Khởi động độc lập** với deadline, tách server bắt buộc/tùy chọn để tránh fail-fast không cần thiết.
6. **Bulkhead, timeout, circuit breaker và bounded retry** giúp chặn lỗi dây chuyền; chúng cần được áp theo đúng phạm vi và chia sẻ tài nguyên thực tế.
7. **Khi một server DOWN, không bịa dữ liệu**. Trả phần đã kiểm chứng và nói rõ nội dung chưa lấy được.
8. **Fallback phải được phê duyệt**, không chuyển credential, dữ liệu riêng tư hoặc tool ghi sang server khác chỉ vì cùng tên.
9. **Sau reconnect cần initialize và khám phá lại**, validate schema rồi công bố catalog snapshot mới; tránh stale callbacks.
10. **Spring AI starter có hành vi tùy phiên bản**. ToolCallbackProvider hoặc auto-configuration không tự bảo đảm best-effort startup và dynamic catalog refresh.
11. **Phân quyền được kiểm tra ở lúc công bố và lúc thực thi**, không tin model arguments hoặc kết quả tool để nâng quyền.
12. **Observability và integration tests phải theo server**, xác minh inventory/docs vẫn phục vụ khi shipping lỗi, kể cả trường hợp STDIO process exit và HTTP timeout.
13. **Graceful shutdown phải dừng reconnect và cleanup đúng owner**, không để một child process lỗi tự hồi sinh sau khi host bắt đầu đóng.

Khi thiết kế đúng những ranh giới trên, **SPRING_AI_MCP** cho phép ChatClient khai thác tools, resources và prompts từ nhiều MCP Server theo hợp đồng thống nhất mà vẫn duy trì phần chức năng còn khỏe khi một dependency gián đoạn. Hệ thống không chỉ có tính sẵn sàng tốt hơn mà còn có hành vi dự đoán được, dễ kiểm toán và ít nguy cơ truyền dữ liệu hoặc lời gọi nghiệp vụ tới sai server.
