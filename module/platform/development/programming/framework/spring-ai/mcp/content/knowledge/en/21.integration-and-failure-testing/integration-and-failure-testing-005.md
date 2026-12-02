# Kiểm thử khởi tạo, khám phá và đóng kết nối theo phiên bản

## 1. Mục tiêu: kiểm thử trọn vòng đời MCP, không chỉ một lần gọi tool

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng AI truy cập **tools**, **resources** và **prompts** qua **Model Context Protocol (MCP)** bằng một hợp đồng thống nhất. Khi triển khai MCP Client/Server, tích hợp Spring AI `ChatClient`, chọn STDIO hoặc HTTP transport và kiểm soát quyền truy cập, việc gọi một tool thành công chỉ là **một lát cắt** của toàn bộ vòng đời kết nối.

Một ứng dụng có thể gọi `tools/call` đúng trong môi trường phát triển nhưng vẫn lỗi ngoài sản xuất vì:

- MCP Client và Server không chấp nhận cùng phiên bản giao thức.
- Server khai báo `tools` nhưng Client chưa hoàn tất `notifications/initialized`.
- Host cố khám phá `prompts/list` dù phiên hiện tại không công bố capability `prompts`.
- `tools/list` trả nhiều trang; Host chỉ đọc trang đầu hoặc dùng cursor của phiên cũ.
- HTTP session bị mất sau khi Server restart nhưng Host tiếp tục dùng `Mcp-Session-Id` đã hết hạn.
- STDIO process thoát giữa handshake khiến Client treo đến timeout.
- Client đóng luồng trước khi xử lý các request đang chạy; một tool ghi có thể đã thực thi dù người dùng nhìn thấy lỗi.
- Một bản Spring AI/MCP Java SDK mới xử lý version, notification, streaming hoặc session khác bản đang chạy.

Bài thuộc chương **Kiểm thử tích hợp và các tình huống lỗi**, tập trung vào ba hành động liên tiếp:

1. **Khởi tạo**: tạo transport, gửi `initialize`, thương lượng `protocolVersion`, lưu capabilities và hoàn tất `notifications/initialized`.
2. **Khám phá**: gọi những phương thức discovery mà phiên hiện tại hỗ trợ; kiểm tra dữ liệu, phân trang, thông báo danh mục đổi và quyền theo caller.
3. **Đóng kết nối**: dừng tiếp nhận việc mới, xử lý request đang chạy, đóng session/transport/process đúng cách và bảo đảm có thể khởi tạo phiên mới.

**Đích học tập:** xây được các bài kiểm thử có assertion rõ cho **thứ tự thông điệp, version/capability, dữ liệu danh mục, trạng thái phiên, lỗi, cleanup và không có tác dụng phụ ngoài ý muốn**. Kiểm thử vòng đời MCP không cần model thật ở hầu hết các ca; chỉ cần MCP Client/Server tương thích hoặc một harness quan sát được thông điệp.

> **Nguyên tắc:** kết nối thành công **không đồng nghĩa** đã initialize đúng; initialize xong **không đồng nghĩa** mọi tính năng đều khả dụng; đóng socket **không đồng nghĩa** Server đã rollback công việc.

## 2. Mô hình trạng thái dùng làm oracle cho integration test

Trước khi viết test, nên định nghĩa **state machine do ứng dụng quản lý**. MCP quy định vòng đời giao thức; các tên trạng thái bên dưới là **quy ước của Host/test harness**, không phải enum bắt buộc trong MCP Java SDK.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Mở transport
    CONNECTING --> INITIALIZING: Transport sẵn sàng
    CONNECTING --> FAILED: Spawn/connect lỗi
    INITIALIZING --> READY: initialize + initialized hoàn tất
    INITIALIZING --> FAILED: Version/handshake lỗi
    READY --> DISCOVERING: tools/list, resources/list, prompts/list
    DISCOVERING --> READY: Danh mục hợp lệ hoặc rỗng
    DISCOVERING --> DEGRADED: Discovery lỗi có kiểm soát
    DEGRADED --> DISCOVERING: Refresh lại khi được phép
    READY --> CLOSING: Shutdown/cancel/reconnect
    DISCOVERING --> CLOSING: Đóng khi đang refresh
    DEGRADED --> CLOSING: Đóng hoặc thay phiên
    FAILED --> CLOSING: Cleanup
    CLOSING --> CLOSED: Dọn tài nguyên hoàn tất
    CLOSED --> [*]
```

Có thể quản lý những trường quan sát sau:

| Trường Host/test | Ý nghĩa | Assertion nên có |
| --- | --- | --- |
| `configuredServerId` | Định danh Server do Host cấu hình, không phải `serverInfo.name` tự khai báo. | Không trộn hai Server có cùng tên công bố. |
| `connectionEpoch` | Thế hệ kết nối do Host tăng khi tạo phiên mới. | Response phiên cũ không làm mới trạng thái epoch sau. |
| `protocolVersion` | Phiên bản MCP đã được chấp nhận sau handshake. | Chỉ dùng tính năng và message semantics phù hợp. |
| `clientCapabilities` | Những khả năng Client công bố lúc initialize. | Không nhận server-to-client request cần capability chưa hỗ trợ. |
| `serverCapabilities` | Những khả năng Server công bố. | Discovery và notification xử lý đúng feature gate. |
| `serverInfo` | Thông tin phần mềm Server tự khai báo. | Không dùng làm credential/authorization. |
| `catalogGeneration` | Thế hệ snapshot công cụ/tài nguyên/prompt do Host quản lý. | Chỉ publish snapshot hoàn chỉnh, không rollback vì response tới muộn. |
| `inFlightRequestCount` | Số request đang xử lý. | Sau close hoàn chỉnh bằng 0 hoặc được đánh dấu dừng/không rõ outcome. |
| `transportStatus` | STDIO/HTTP stream/process/session còn hoạt động hay không. | Không gửi yêu cầu mới qua transport đã CLOSED. |

### 2.1. Quy tắc bất biến cần test

- **READY** chỉ sau khi handshake thành công và bước `initialized` được xử lý theo phiên bản.
- Không gửi `tools/call`, `tools/list` hoặc các phương thức vận hành thông thường **trước** khi quy trình khởi tạo kết thúc hợp lệ.
- Không thử discovery tính năng mà Server không công bố, trừ khi có cơ chế mở rộng được hỗ trợ và chủ đích rõ.
- **CLOSED** không được tái sử dụng Client/session cũ để chạy tool; reconnect phải tạo trạng thái phiên mới theo SDK.
- Khi lỗi handshake, không công bố `ToolCallback` như thể kết nối đang READY.
- Lỗi một Server không được vô hiệu hóa những Server khác vẫn hoạt động, trừ khi policy ứng dụng quy định phụ thuộc chéo.

Các điều kiện này là **assertion của Host**, không nên chỉ kiểm tra “không có exception”.

## 3. Khởi tạo MCP: xác minh thứ tự JSON-RPC

Với một phiên bản MCP có quy trình initialize như sau, Client bắt đầu bằng `initialize`. Ví dụ dùng **`2025-06-18`** để minh họa một phiên bản giao thức cụ thể; **không khẳng định đây là phiên bản mới nhất**, và không mặc định mọi SDK hỗ trợ cùng một tập feature.

Client gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "roots": {
        "listChanged": true
      }
    },
    "clientInfo": {
      "name": "spring-ai-support-host",
      "version": "1.0.0"
    }
  }
}
```

Server phản hồi:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      },
      "resources": {
        "listChanged": true,
        "subscribe": false
      },
      "prompts": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "2.4.0"
    }
  }
}
```

Client kiểm tra phiên bản được Server chọn có được hỗ trợ không. Nếu chấp nhận handshake, Client gửi notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Notification không mang `id` và không có JSON-RPC response tương ứng.** Trong Streamable HTTP có thể có phản hồi HTTP ở tầng transport cho POST chứa notification, nhưng không được nhầm **HTTP acknowledgment** với JSON-RPC response cho `notifications/initialized`.

### 3.1. Những assertion cốt lõi của handshake

| Mã test | Điều kiện | Assertion |
| --- | --- | --- |
| INIT-01 | Client gửi `initialize` đúng format. | Có `jsonrpc:"2.0"`, `id`, `params.protocolVersion`, `capabilities`, `clientInfo`. |
| INIT-02 | Server trả `result` cùng ID. | Client ghép response đúng request và đọc `InitializeResult`. |
| INIT-03 | Version hai bên tương thích. | Client lưu negotiated version và không phát lỗi incompatibility. |
| INIT-04 | Server trả version Client không hỗ trợ. | Client từ chối/đóng theo hợp đồng SDK; không vào READY. |
| INIT-05 | Server chỉ công bố `tools`. | Host không mặc nhiên bật `resources` hoặc `prompts`. |
| INIT-06 | Client công bố `roots`. | Server chỉ sử dụng tương tác tương ứng khi có support/context hợp lệ. |
| INIT-07 | Client gửi `notifications/initialized`. | Chỉ sau initialize success; không kỳ vọng JSON-RPC `result` cho notification. |
| INIT-08 | `serverInfo.version` khác `protocolVersion`. | Host không trộn lẫn phần mềm và phiên bản giao thức. |
| INIT-09 | Response sai `jsonrpc`/`id`/hình dạng. | Test bắt protocol error, không coi Server READY. |
| INIT-10 | Timeout trước initialize hoàn tất. | Cleanup transport/process/session và pending request; không công bố callback. |

### 3.2. Tại sao phải kiểm tra cả capabilities của Client?

Khả năng Server công bố (`tools`, `resources`, `prompts`) và khả năng Client công bố (`roots`, `sampling`, `elicitation` tùy phiên bản) **không đối xứng**. Ví dụ Server có thể muốn hỏi người dùng qua `elicitation/create` trong lúc xử lý một request, nhưng **Client phải thực sự có handler và công bố capability tương ứng**.

Một Host chạy batch không có UI không nên giả vờ hỗ trợ elicitation rồi tự động đồng ý. Integration test cần kiểm tra Server **không phát reverse request không được phép** và Client có fallback phù hợp khi tính năng tùy chọn vắng mặt.

## 4. Tương thích phiên bản: kiểm tra hợp đồng đang dùng, không dựa vào tên SDK

`protocolVersion` của MCP là phiên bản **hợp đồng giao thức**. `serverInfo.version` là phiên bản **phần mềm Server tự công bố**. Phiên bản Spring AI, Spring Boot và MCP Java SDK lại là các thông số khác. Các phiên bản này có thể thay đổi độc lập.

| Thông tin | Ví dụ | Vì sao phải test riêng? |
| --- | --- | --- |
| MCP protocol version | `2025-06-18`. | Thay đổi message contract/transport/feature semantics giữa các phiên bản. |
| Spring AI BOM/release | Phiên bản do dự án pin. | Có thể đổi auto-configuration, `ToolCallbackProvider` và property. |
| MCP Java SDK | Phiên bản do BOM/dependency quản lý. | Có thể đổi hỗ trợ capabilities, session, sync/async. |
| Server implementation version | `orders-mcp 2.4.0`. | Không đảm bảo schema danh mục hay giao thức giống bản trước. |
| Transport mode | STDIO, Streamable HTTP, hoặc chế độ tương thích legacy khi có. | Vòng đời kết nối/HTTP headers/session có thể khác. |

**Không dùng phép so sánh chuỗi “version mới hơn” để suy ra hỗ trợ tất cả tính năng cũ**. Thay vào đó, kiểm tra negotiated protocol, những capabilities hiện có, và hành vi thực tế theo tổ hợp Client–Server–transport.

### 4.1. Những ca version negotiation cần có

Một tập test version giả lập:

```text
Client supports: {2025-06-18, version-B}
Server supports: {2025-06-18}
  -> handshake thành công nếu quy trình negotiation chọn version chung.

Client supports: {version-A}
Server replies: 2025-06-18, nhưng Client không hỗ trợ
  -> client rejects, no initialized/READY.

Client sends 2025-06-18
Server responds malformed protocolVersion
  -> fail initialization, cleanup.

New Server adds prompts capability after reconnect
  -> client reads fresh initialize result, then discovers prompts.

Old Server lacks outputSchema/structuredContent support
  -> test must not demand feature not negotiated/supported.
```

`version-A` và `version-B` ở trên là **ký hiệu giả** dùng để thiết kế matrix, không phải chuỗi version MCP hợp lệ để gửi nguyên vào wire.

### 4.2. Đừng tạo một `initialize` lần hai trên kết nối READY tùy tiện

Khi Server deploy lại và capabilities có thể đổi, ứng dụng không nên tự gửi `initialize` lần hai trên phiên đang READY nếu SDK/đặc tả phiên bản không cho phép. Hãy **kết thúc hoặc thay thế phiên**, tạo kết nối mới rồi thực hiện handshake theo lifecycle SDK.

Một notification `notifications/tools/list_changed` chỉ báo **danh mục tools có thể đổi**, không phải tín hiệu standard rằng `InitializeResult.capabilities` đã được thương lượng lại trong cùng phiên.

### 4.3. Ma trận chạy qua nhiều phiên bản

Nên test những tổ hợp tương thích đã được tổ chức phê duyệt:

| Test matrix | Client | Server | Transport | Mục tiêu |
| --- | --- | --- | --- | --- |
| Baseline | Phiên bản dự án đang pin | Phiên bản dự án đang pin | STDIO | Handshake, discovery, close. |
| Current HTTP | Phiên bản đang pin | HTTP Server tương ứng | Streamable HTTP | Session/version headers, teardown. |
| Backward compatible | Client mới | Server cũ được hỗ trợ | Transport tương ứng | Không gọi feature vắng mặt. |
| Forward compatibility | Client cũ được hỗ trợ | Server mới | Transport tương ứng | Negotiation và fallback có chủ đích. |
| Mixed deployment | Cùng Client | Nhiều instance Server có release khác nhau | HTTP | Session affinity/snapshot consistency. |
| Incompatible | Client–Server không có version chung | Bất kỳ | STDIO/HTTP | Từ chối sạch, không treo. |

Không cần thử mọi tổ hợp trên thế giới; cần chọn **những tổ hợp mà sản phẩm thực sự hỗ trợ**, ghi rõ version, feature flag và kết quả trong test report.

## 5. Khám phá công cụ: `tools/list` sau initialize

Khi Server công bố `capabilities.tools`, MCP Client có thể gọi `tools/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/list",
  "params": {}
}
```

Phản hồi đơn giản:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Tra cứu đơn hàng caller được quyền xem",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"}
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
```

Provider integration test cần kiểm tra **khả năng khám phá**, không chỉ việc tool có được đăng ký trong bean Java:

- `name` tồn tại và khớp đúng tên Server công bố;
- `inputSchema` có hình dạng phù hợp với MCP version và business contract;
- các trường tùy chọn như `outputSchema`, annotations được kiểm tra **nếu phiên bản hỗ trợ và Server công bố**;
- tên tool không trùng trong cùng snapshot Server;
- những tool nhạy cảm không bị lộ qua catalog của caller không có quyền;
- danh mục rỗng hợp lệ (`"tools":[]`) **khác lỗi**.

### 5.1. Khám phá không phải ủy quyền thực thi

Một tool xuất hiện trong `tools/list` không chứng minh caller được phép chạy nó trên mọi tài nguyên. Host nên lọc những callback đưa vào `ChatClient`; MCP Server và backend phải kiểm tra lại permission/tenant tại `tools/call`.

Ngược lại, một Client có thể biết trước tên tool và cố gửi `tools/call` dù không gọi `tools/list`. Vì vậy test cần chứng minh Server **chặn execution trái phép**, chứ không chỉ ẩn metadata.

### 5.2. Không được coi danh mục của Server A là danh mục Server B

Trong Host nhiều Server, khóa nội bộ nên là:

```text
ToolKey = (configuredServerId, originalMcpToolName)
```

`serverInfo.name` là metadata tự khai báo, không phải identity bảo mật. Khi hai Server đều công bố `search`, callback của model phải có tên không gây collision và định tuyến đúng nguồn; test lifecycle phải tạo/đóng **từng kết nối độc lập**.

## 6. Khám phá resources, resource templates và prompts

Khi Server công bố `resources`, Client có thể gọi `resources/list`; nếu tính năng/resource templates được phiên bản và SDK hỗ trợ, có thể gọi `resources/templates/list` theo nhu cầu. Khi Server công bố `prompts`, Client có thể gọi `prompts/list`.

Ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://policies/returns",
        "name": "Chính sách đổi trả",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "prompts/list",
  "params": {}
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "prompts": [
      {
        "name": "support.reply",
        "description": "Mẫu phản hồi hỗ trợ",
        "arguments": [
          {"name": "ticketId", "required": true},
          {"name": "tone", "required": false}
        ]
      }
    ]
  }
}
```

**Khám phá** không đồng nghĩa **đọc hoặc sử dụng nội dung**. `resources/list` trả metadata/URI, còn `resources/read` mới lấy nội dung; `prompts/list` trả danh mục, còn `prompts/get` trả messages của prompt cụ thể.

Những assertion nên có:

| Tình huống | Kỳ vọng |
| --- | --- |
| Server chỉ có `tools` | Không phát `resources/list`/`prompts/list` một cách vô điều kiện. |
| Server có `resources` nhưng trả `resources:[]` | Danh mục rỗng hợp lệ; không làm Client FAILED. |
| Server có `prompts`, có prompt bắt buộc argument | Discovery thấy đúng mô tả; `prompts/get` với thiếu argument được kiểm tra ở test riêng. |
| URI từ Server ngoài không nằm trong allowlist | Không tự `resources/read` hoặc fetch URL tùy ý. |
| Resource template có biến tenant | Host không thay biến bằng input model chưa được xác minh rồi đọc chéo tenant. |
| Prompt messages do Server trả | Không tự nâng thành Host-owned system instruction. |

### 6.1. Schema/metadata thay đổi theo Server version

Một Server có thể giữ nguyên tên tool hoặc prompt nhưng đổi schema. Vì vậy integration test nên snapshot **toàn bộ metadata có liên quan**, không chỉ assert “`orders.lookup` tồn tại”.

Một Client cũ có thể không hỗ trợ các loại nội dung mới; nếu release hiện tại chưa hỗ trợ, cần **feature gate và fallback**, không tự ép parse sang loại cũ rồi giả thành công.

## 7. Phân trang discovery: cursor thuộc một lượt duyệt cụ thể

Một số method `tools/list`, `resources/list` và `prompts/list` có thể trả `nextCursor`. Ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"}
          },
          "required": ["orderId"]
        }
      }
    ],
    "nextCursor": "cursor-page-two"
  }
}
```

Client gửi trang kế tiếp:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/list",
  "params": {
    "cursor": "cursor-page-two"
  }
}
```

`nextCursor` là token **opaque**; Client không tự phân tích/nâng số trang, không dùng cursor của `orders-prod` cho `catalog-prod`. Nếu không có `nextCursor`, đó là cuối lượt duyệt.

### 7.1. Kiểm thử atomic snapshot

Một bài kiểm thử tốt phải chứng minh Host **chỉ publish danh mục mới sau khi đã đọc đủ trang và validate**:

```text
given Server trả trang 1 có nextCursor
and trang 2 timeout

when Host refresh tools/list

then refresh reports FAILURE
and Host does not publish a partial tool catalog
and Host does not drop tools chỉ vì trang 2 lỗi
and execution remains controlled by current connection/policy
```

Trường hợp `tools:[]` trên **trang cuối** có thể hoàn toàn hợp lệ. Nhưng một trang trả lỗi JSON-RPC/transport không được diễn giải thành “đã hết tools”.

### 7.2. Những ca pagination cần có

1. Một trang duy nhất, không có cursor.
2. Nhiều trang, kết thúc bình thường.
3. Cursor lặp/vòng lặp; Client dừng theo max pages.
4. Trang 2 trả lỗi; không publish snapshot nửa vời.
5. Trùng tool name ở hai trang; phát hiện collision.
6. Cursor được gửi qua Server khác; không được dùng.
7. Kết nối đổi epoch giữa các trang; bỏ kết quả của phiên cũ.
8. Caller/tenant khác dùng cursor không thuộc quyền; Server không làm lộ metadata.
9. Danh mục thay đổi trong lúc phân trang; refresh bù khi có tín hiệu mới.
10. Tổng số tools hoặc metadata vượt giới hạn; từ chối có kiểm soát, không làm cạn RAM.

## 8. Tín hiệu catalog thay đổi và thời điểm refresh

Một Server công bố `tools.listChanged=true` có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

Khi nhận sự kiện này, Client **nên tải lại `tools/list`** nếu ứng dụng sử dụng tools và SDK cho phép nhận event; notification **không mang cả danh mục mới**.

Tương tự, có thể có `notifications/resources/list_changed` hoặc `notifications/prompts/list_changed` khi Server công bố hỗ trợ tương ứng.

```mermaid
sequenceDiagram
    autonumber
    participant S as MCP Server
    participant C as MCP Client
    participant R as Host Catalog Registry
    participant A as ChatClient
    Note over S,A: Phiên đã initialize; tools generation=7
    S-->>C: notifications/tools/list_changed
    C->>R: Mark dirty cho Server cụ thể
    R->>S: tools/list từ trang đầu
    S-->>R: Page 1 + nextCursor
    R->>S: tools/list(cursor)
    S-->>R: Page cuối
    R->>R: Validate + publish generation=8
    R->>A: Callbacks đã duyệt cho request mới
```

**Không đồng nhất** list changed với **capabilities changed**. Capabilities thường gắn với `InitializeResult` của phiên đang hoạt động; khi Server restart/deploy và khả năng thay đổi, Client cần handshake phiên mới theo SDK.

### 8.1. Test event đến giữa lúc shutdown

Nếu Server phát `list_changed` khi Host đã chuyển `CLOSING`, Host không nên bắt đầu một lượt `tools/list` mới. Test cần kiểm tra:

- Refresh task đang chạy được hoàn tất/hủy theo policy.
- Không tạo callback mới dựa trên kết nối đang đóng.
- Không publish kết quả từ `connectionEpoch` cũ sau khi reconnect.
- Các tài nguyên định kỳ (watcher, event listener, executor) được cleanup.

### 8.2. Không có event không chứng minh danh mục ổn định

Một Client có thể bỏ lỡ notification khi kết nối đứt hoặc SDK không chuyển event lên Host. Sau **reconnect/reinitialize thành công**, Client phải đánh giá lại capabilities và làm mới danh mục cần thiết, thay vì tin metadata cache cũ vẫn chính xác.

## 9. Kiểm thử STDIO: vòng đời process và luồng dữ liệu

STDIO thường được dùng để chạy MCP Server như tiến trình con. Test phải quản lý process và stdin/stdout/stderr theo đúng vai trò.

```text
Host / MCP Client
    |-- spawn child process: java -jar orders-mcp.jar
    |-- stdin  --> JSON-RPC gửi đến Server
    |-- stdout <-- JSON-RPC từ Server
    |-- stderr <-- log/debug của Server
    |-- process exit / EOF / kill
```

Các ca cần kiểm tra:

| Tình huống | Assertion |
| --- | --- |
| Lệnh khởi động đúng | Client spawn process đúng executable, arguments, env/working directory theo cấu hình. |
| Process bắt đầu chậm | Startup deadline có giới hạn; không treo vô hạn. |
| Server ghi log vào stdout | Phát hiện output lẫn giao thức; không coi đây là `InitializeResult` hợp lệ. |
| Server ghi log vào stderr | JSON-RPC trên stdout vẫn parse được; log không làm sai protocol. |
| STDIN/STDOUT bị đóng trước initialize | Handshake fail, Client không READY. |
| Server trả malformed JSON-RPC | Phân loại protocol/parse error, không nuốt lỗi. |
| Server thoát khi `tools/list` | Pending request fail/cleanup; không publish partial catalog. |
| Server thoát giữa `tools/call` | Ghi nhận outcome chưa rõ nếu tool ghi; không retry mù. |
| Shutdown bình thường | Không còn process do Host sở hữu, không còn pending I/O/leaked handles. |
| Shutdown quá hạn | Host có policy escalates termination của **process được Host quản lý**; không kill process ngoài phạm vi. |

**Quan trọng:** stdout phải dành cho dữ liệu giao thức; viết banner/log ra stdout có thể phá framing của STDIO. Test nên cố ý tạo một Server giả in log sai luồng để bảo đảm lỗi được phát hiện và báo đúng nguyên nhân.

### 9.1. Không giả định một process dùng chung cho mọi Client

Tùy kiến trúc, Host có thể spawn một process cho mỗi connection hoặc tái sử dụng một Server tiến trình quản lý riêng. Vì vậy test cleanup phải biết rõ **ai sở hữu process**. Đóng MCP Client không đồng nghĩa luôn được kill bất kỳ process nào đang chạy trên máy.

### 9.2. Windows và Unix có hành vi signal khác nhau

Trong môi trường đa nền tảng, đóng stdin, gửi signal, đợi process và buộc kết thúc có thể khác giữa Windows/Unix. Viết test dựa trên **trạng thái kết thúc, tài nguyên và timeout** thay vì giả định mọi OS có cùng signal POSIX.

## 10. Kiểm thử Streamable HTTP: request, response và session

Với **Streamable HTTP** theo phiên bản MCP hỗ trợ, Client thường giao tiếp với một endpoint MCP qua HTTP. Phải phân biệt:

- **Kết nối TCP/HTTP:** có thể được tái sử dụng hoặc mở/đóng bởi connection pool.
- **MCP session:** có thể được Server tạo và định danh bằng `Mcp-Session-Id` trong chế độ stateful.
- **Giai đoạn initialize:** trao đổi protocol version/capabilities.
- **HTTP request/response:** có thể mang một JSON-RPC message hoặc stream/event tùy chế độ.
- **Server process/service:** có thể tiếp tục sống sau khi Client đóng một session.

### 10.1. Những kiểm thử HTTP cần thiết

| Test | Yêu cầu |
| --- | --- |
| POST initialize | Gửi message đúng content type, headers/Accept của phiên bản transport dùng. |
| Session do Server cấp | Client lưu `Mcp-Session-Id` (nếu có) và dùng theo quy tắc session của transport. |
| Server stateless không cấp session | Client không tự tạo session ID rồi bắt Server nhận. |
| Protocol version header | Gửi `MCP-Protocol-Version` ở các request mà phiên bản yêu cầu; phải khớp negotiated version. |
| HTTP auth | Phân biệt 401/403 với JSON-RPC result hoặc tool error. |
| Notification `initialized` | Gửi notification đúng phương thức; không đợi JSON-RPC response cho notification. |
| JSON response hoặc stream | Parse đúng body/format theo version, không coi HTTP 200 là tool thành công. |
| HTTP 404/session hết hạn | Không tiếp tục dùng session cũ; reconnect/reinitialize theo SDK nếu cần. |
| Proxy idle timeout | Không nhầm với overall tool deadline hoặc Server handler timeout. |
| Shutdown/session termination | Chỉ dùng HTTP DELETE khi mode/Server hỗ trợ kết thúc session theo phiên bản, rồi cleanup Client resources. |

Ví dụ một số deployment stateful cấp session bằng header:

```text
Mcp-Session-Id: session-token-issued-by-server
MCP-Protocol-Version: 2025-06-18
```

Hai giá trị trên là **minh họa**, không phải credential. `Mcp-Session-Id` không thay HTTP authentication, và Client không được log session ID trong log công khai.

### 10.2. HTTP DELETE khi nào?

Với những phiên bản/chế độ Streamable HTTP có hỗ trợ **session termination**, Client có thể yêu cầu kết thúc session bằng HTTP DELETE tới endpoint MCP, kèm session header theo đặc tả. Tuy nhiên, Server có thể **không hỗ trợ** operation đó hoặc cấu hình stateless; kết quả như “method not allowed” cần được xử lý theo hợp đồng/version, không xem là lỗi bảo mật hoặc lý do retry liên tục.

**Không được khẳng định có một phương thức JSON-RPC chuẩn tên `shutdown` cho mọi MCP Server.** Đóng kết nối/phiên phải theo transport, SDK và chính sách sở hữu tài nguyên.

### 10.3. Phân biệt legacy HTTP/SSE với Streamable HTTP

Một số hệ thống vẫn còn transport thế hệ trước, ví dụ cấu hình SSE/HTTP legacy. Không dùng cùng bộ header, endpoint hoặc quy trình close cho mọi transport rồi hy vọng chúng tương thích.

Bộ test version matrix phải xác định rõ **transport thực tế**, không chỉ ghi “HTTP”. Khi upgrade sang Streamable HTTP, cần chạy lại initialize, discovery, session và close tests trên đúng route/adapter của release mới.

## 11. Đóng kết nối: graceful close và cleanup không phải cùng một việc

Một vòng đời tốt không kết thúc ở `tools/list`. Test phải chứng minh khi Host không còn sử dụng MCP Server, tài nguyên được giải phóng theo đúng quyền sở hữu:

- Không nhận thêm tool calls sau khi trạng thái chuyển sang `CLOSING`.
- Quyết định **chờ, hủy hoặc ghi nhận chưa rõ kết quả** đối với request đang chạy.
- Dọn subscriptions/listeners, pending JSON-RPC requests, streams và scheduler.
- Đóng transport/HTTP session/STDIO process phù hợp **version, mode và SDK**.
- Không giữ lại callback cũ có thể gọi vào Client đã đóng.
- Có thể tạo **kết nối mới** và initialize lại mà không dùng nhầm thông tin phiên trước.

```mermaid
sequenceDiagram
    autonumber
    participant H as Host Lifecycle Manager
    participant C as MCP Client
    participant S as MCP Server
    participant B as Backend
    Note over H,B: MCP session đang READY
    H->>H: Chuyển READY -> CLOSING
    H->>H: Từ chối tool call mới
    alt Có request chỉ đọc đang chạy
        H->>C: Chờ trong grace period hoặc cancel
        C-->>S: Cancellation best effort nếu hỗ trợ
    else Có request ghi chưa rõ outcome
        H->>H: Ghi operationId và trạng thái UNKNOWN
        H->>B: Reconcile theo chính sách nghiệp vụ
    end
    H->>C: Đóng session/transport theo SDK
    C-->>S: HTTP DELETE session nếu hỗ trợ / STDIO đóng luồng
    C-->>H: Close hoàn tất hoặc lỗi timeout
    H->>H: Cleanup, state=CLOSED
```

### 11.1. Quy trình đóng an toàn ở Host

Có thể dùng các pha sau:

```text
stopAcceptingNewRequests()
markConnectionClosing(configuredServerId, connectionEpoch)

for each inFlightRequest:
    if readOnly && withinGraceDeadline:
        optionallyAwaitCompletion()
    else:
        issueBestEffortCancellationWhenSupported()
        recordOutcomeAndReconciliationNeed()

releaseToolCallbacksAndCatalogViewsForNewRequests()
closeTransportOrSessionViaSdk()
waitForShutdownWithinBoundedTimeout()
releaseListenersExecutorsStreamsAndOwnedProcesses()
markClosed()
```

Đây là **pseudocode**, không phải tên API MCP Java SDK. Không được chặn vô hạn vì Server không phản hồi close, và không được cho là mọi pending request đều có outcome `FAILED`.

### 11.2. Cancellation không tự đảm bảo rollback

Nếu Client gửi `notifications/cancelled` để dừng một request đang xử lý, Server có thể đã commit tác vụ ghi trước khi nhận tín hiệu. Một tool như `orders.cancel` hoặc `payments.refund` có thể trả response muộn hoặc mất response vì transport đã đóng.

Test quan trọng:

```text
given tool write started before shutdown
and backend committed before transport closed
and Client did not receive final CallToolResult

when Host closes connection and reconnects

then Host does not blindly replay the same write
and operation status is reconciled via trusted backend
and new session uses a new handshake and policy check
```

JSON-RPC `id` chỉ để ghép response trong giao thức; **không tự là idempotency key**. Một operation ID/transaction ID phải do ứng dụng hoặc backend đáng tin tạo, ràng buộc với hành động và đối tượng.

### 11.3. Graceful close so với force close

| Tình huống | Hành động hợp lý | Điều cần assert |
| --- | --- | --- |
| Không có request đang chạy | Đóng session/transport ngay theo SDK. | Không leaked connection/process/listener. |
| Có tool đọc ngắn đang chạy | Có thể đợi trong grace deadline. | Sau close không còn pending call. |
| Có tool đọc bị treo | Cancellation và cleanup best effort. | Không giữ thread/pool vô hạn. |
| Có tool ghi đang xử lý | Không tự kết luận thất bại; reconcile outcome. | Không retry mù hoặc nhân đôi side effect. |
| Session HTTP hỗ trợ DELETE | Gửi request termination đúng session/version. | Server không còn session đó; response được xử lý theo hợp đồng. |
| Server không hỗ trợ DELETE | Cleanup Client/local transport, áp policy khác theo SDK. | Không retry DELETE vô hạn; không tuyên bố session chắc chắn bị xóa bên Server. |
| STDIO process do Host spawn | Đóng luồng và đợi exit có giới hạn; terminate đúng process nếu cần. | Không còn process con rò rỉ sau teardown. |
| HTTP Server dùng chung nhiều Clients | Đóng **session Client này**, không kill Server service. | Client B vẫn hoạt động. |

### 11.4. Không invent một message shutdown chung

MCP không cung cấp một phương thức JSON-RPC universal `shutdown` mà mọi Server/SDK buộc phải hỗ trợ. Một số SDK có method Java tên `close()` hoặc cơ chế dispose, nhưng đó là **API vòng đời thư viện**, không nhất thiết tương đương một JSON-RPC method.

Nếu dự án có extension riêng cho shutdown, test riêng extension đó và ghi rõ phiên bản; không sử dụng nó như oracle của giao thức MCP nói chung.

## 12. Fault injection khi initialize: lỗi xảy ra trước READY

Những ca thất bại khi khởi tạo thường dễ bị bỏ qua vì integration test chỉ dùng Server “khởi động tốt”.

| Mã | Lỗi được bơm vào | Kỳ vọng |
| --- | --- | --- |
| F-INIT-01 | STDIO process không tồn tại hoặc permission denied. | Spawn lỗi rõ, không gửi request, cleanup process handles. |
| F-INIT-02 | Process khởi chạy nhưng không đọc stdin. | Initialize timeout có giới hạn, không treo worker vô hạn. |
| F-INIT-03 | Server trả JSON sai cú pháp. | Parse/protocol error, không chuyển READY. |
| F-INIT-04 | Server trả response `id` không khớp. | Không ghép nhầm initialize result; pending request xử lý đúng. |
| F-INIT-05 | Response thiếu `protocolVersion`. | Không giả negotiated version; fail. |
| F-INIT-06 | Server trả version không được Client hỗ trợ. | Không gửi workflow tools và không READY. |
| F-INIT-07 | `capabilities` sai kiểu/schema. | Không công bố tools dựa trên metadata không hợp lệ. |
| F-INIT-08 | Server không công bố `tools`. | Không tự thử `tools/list` rồi coi lỗi là bất thường. |
| F-INIT-09 | Client gửi `notifications/initialized` quá sớm. | Harness phát hiện vi phạm thứ tự; không đánh dấu initialized hợp lệ. |
| F-INIT-10 | Server ngắt kết nối giữa initialize. | Dọn pending request; không dùng session/epoch lỗi. |
| F-INIT-11 | HTTP 401/403 trong handshake. | Không retry để né authorization; báo auth lỗi. |
| F-INIT-12 | HTTP session header malformed/mismatch. | Không tiếp tục với session không được chấp nhận. |
| F-INIT-13 | Reverse request không được Client hỗ trợ. | Không tự auto-accept; xử lý unsupported theo SDK/policy. |
| F-INIT-14 | Server trả `serverInfo.name` giả mạo Server nội bộ. | Host vẫn dựa trên configuredServerId và xác thực transport. |

### 12.1. Kiểm tra không có “READY giả”

Một anti-pattern:

```text
try:
    mcpClient.initialize()
catch:
    log("Initialization failed")

toolRegistry.registerAllConfiguredTools()
markReady()
```

Sau lỗi initialize, callback vẫn được cấp cho model và chỉ vỡ khi execution. Test phải assert **không có callback hoạt động** cho phiên bị lỗi; nếu Host giữ metadata cũ để hiển thị chẩn đoán thì cũng không được xem nó là giấy phép thực thi.

### 12.2. Timeout không chứng minh Client/Server “chưa làm gì”

Một HTTP initialize bị timeout có thể đã tạo session bên Server nhưng Client không nhận được response chứa session ID. Cần quản lý cleanup/capacity ở Server, timeout session phù hợp và retry có giới hạn, không tự giả session ID. Với STDIO, process con có thể vẫn sống sau initialize timeout; test phải kiểm tra cleanup theo ownership.

## 13. Fault injection khi khám phá: danh mục sai, thiếu hoặc tới muộn

Phân nhóm lỗi discovery thành:

- **Protocol/schema:** JSON-RPC malformed, `tools` không phải array, metadata tool sai cấu trúc.
- **Pagination:** cursor lặp, trang sau timeout, tổng trang vượt giới hạn.
- **Version/feature mismatch:** Client gọi method không được công bố hoặc không được version hỗ trợ.
- **Authorization:** caller khác nhau có danh mục khác nhau; cache sai scope.
- **Lifecycle:** Server disconnect hoặc reconnect khi refresh đang chạy.
- **Concurrency:** nhiều `list_changed` dồn dập, refresh cũ publish sau refresh mới.

### 13.1. Giữ snapshot nguyên tử

```mermaid
flowchart TD
    A[Nhận trigger khám phá] --> B{Đúng phiên READY và capability?}
    B -->|Không| C[Không gọi discovery, ghi lý do]
    B -->|Có| D[Đọc trang đầu]
    D --> E{Response valid?}
    E -->|Không| F[Refresh failed, giữ trạng thái an toàn]
    E -->|Có| G{Có nextCursor?}
    G -->|Có| H[Kiểm tra cursor / max pages]
    H --> D
    G -->|Không| I[Validate toàn bộ danh mục]
    I --> J{connectionEpoch còn đúng?}
    J -->|Không| K[Bỏ snapshot phiên cũ]
    J -->|Có| L[Publish snapshot mới nguyên tử]
```

**Lưu ý:** giữ snapshot metadata cũ có thể hữu ích để chẩn đoán, nhưng **không đồng nghĩa** tiếp tục gọi tool trên Server đang disconnected hoặc khi permission đã bị thu hồi. Execution gate phải kiểm tra phiên sống, permission và contract ngay lúc gọi.

### 13.2. Danh mục rỗng hợp lệ khác timeout

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "tools": []
  }
}
```

Đây là snapshot tools rỗng **thành công** cho phiên hợp lệ. Không được diễn giải nó như lỗi để giữ callback cũ vô thời hạn. Ngược lại, `tools/list` timeout không thể bị coi là `tools:[]` nếu không có result xác thực.

### 13.3. List changed khi version/capability khác nhau

Nếu Server khai báo `tools.listChanged=true`, test có thể gửi `notifications/tools/list_changed` rồi kiểm tra refresh. Nếu Server **không khai báo** hỗ trợ, không viết test bắt nó phải phát notification. Host vẫn có thể có policy refresh sau reconnect hoặc admin action, nhưng đó là **quyết định ứng dụng**, không phải nghĩa vụ của Server theo capability không được công bố.

### 13.4. Đóng phiên trong lúc đang đọc trang

Test race:

```text
given epoch=7 đang đọc tools/list trang 2
when Host chuyển CLOSING và tạo epoch=8
and response trang 2 của epoch=7 tới muộn

then no catalog from epoch=7 is published over epoch=8
and no new tools/call starts on epoch=7
and old pending result is discarded/categorized safely
```

Nếu nhiều Server cùng tồn tại, refresh lỗi của `orders-prod` không được xóa tools của `catalog-prod` khi Server kia vẫn READY.

## 14. Fault injection khi đóng: cleanup, late response và side effect

Đóng kết nối là bước có thể làm mất bằng chứng response từ Server. Vì vậy test không chỉ assert method `close()` được gọi, mà cần quan sát **tài nguyên thực tế và kết quả nghiệp vụ**.

| Mã | Tình huống | Assertion |
| --- | --- | --- |
| F-CLOSE-01 | Close khi đang READY, không pending calls. | CLOSED, không còn transport resources. |
| F-CLOSE-02 | Close hai lần liên tiếp. | Ứng dụng xử lý idempotent/không rò tài nguyên theo contract SDK. |
| F-CLOSE-03 | Close trước khi initialize xong. | Pending init kết thúc/timeout an toàn, không READY giả. |
| F-CLOSE-04 | Close trong `tools/list` pagination. | Không publish snapshot partial/phiên cũ. |
| F-CLOSE-05 | Close khi tool đọc đang chờ. | Grace/cancel theo policy, không treo vô hạn. |
| F-CLOSE-06 | Close khi tool ghi đã commit nhưng mất response. | Outcome UNKNOWN tới khi reconcile, không retry mù. |
| F-CLOSE-07 | Server crash khi close STDIO. | Dọn handles và process ownership, không xem là shutdown thành công giả. |
| F-CLOSE-08 | HTTP DELETE session được hỗ trợ. | Request đúng session/headers và trạng thái kết thúc được xác minh. |
| F-CLOSE-09 | HTTP DELETE bị từ chối vì không hỗ trợ. | Xử lý có kiểm soát; không retry vô hạn, cleanup local. |
| F-CLOSE-10 | Session HTTP đã hết hạn từ trước. | Không giữ session cũ; test reconnect/initialize mới. |
| F-CLOSE-11 | Response tới muộn sau CLOSED. | Không giao cho user/tenant khác, không dùng callback cũ. |
| F-CLOSE-12 | Còn listener/worker sau close. | Assert zero pending resources hoặc metric cleanup tương đương. |
| F-CLOSE-13 | Server A close, Server B còn dùng. | Không kill shared HTTP Server hoặc connection của B. |
| F-CLOSE-14 | Cancellation không đến Server. | Không suy ra backend rollback; reconcile nếu ghi. |
| F-CLOSE-15 | Reconnect sau close. | Epoch mới, handshake mới, catalog mới, auth/scope đúng. |

### 14.1. Vì sao count của pending requests quan trọng?

Nếu một MCP Client đóng transport nhưng không giải phóng promises/futures đang chờ JSON-RPC response, ứng dụng có thể:

- Giữ memory/session/threads không cần thiết.
- Không cho shutdown hoàn tất.
- Giữ thông tin nhạy cảm trong hàng đợi.
- Nhận một response muộn rồi đưa nhầm vào request mới.

Bên cạnh kiểm tra socket/process, test cần xem metric/future lifecycle hoặc trạng thái test harness theo khả năng SDK. Đừng chỉ assert Java method `close()` trả về mà không kiểm tra hậu quả.

### 14.2. Không dùng cleanup làm bằng chứng xóa dữ liệu backend

Dù STDIO process đã thoát hoặc HTTP session đã bị hủy, **giao dịch database hoặc lời gọi tới hệ thống khác có thể đã commit**. Nếu workflow có side effect, dùng operation ID/idempotency và truy vấn trạng thái backend theo policy, không dựa vào sự kiện CLOSED làm bằng chứng nghiệp vụ thất bại.

## 15. Thiết kế integration-test harness: kiểm soát phiên bản và kịch bản lỗi

Một bộ test bền vững nên tách bốn phần:

```text
JUnit 5 / test runner
    |
    +-- MCP Test Harness
    |     +-- thực thi Client thật hoặc adapter có giao diện rõ
    |     +-- scripted MCP Server / fake transport
    |     +-- thu JSON-RPC messages, headers, session state
    |
    +-- Fake backend / repositories
    |     +-- ghi số lần gọi
    |     +-- có thể delay, fail, commit có kiểm soát
    |
    +-- Lifecycle assertions
    |     +-- trạng thái READY/CLOSED
    |     +-- version, capabilities, catalog, epoch
    |     +-- không có tool call trước initialize/ sau close
    |
    +-- Fault injector
          +-- malformed response / timeout / EOF / 401/403
          +-- nextCursor loop / drop connection / late response
          +-- HTTP DELETE unsupported / process crash
```

**Không cần model thật** để kiểm chứng giao thức: Client có thể chủ động gọi `tools/list`, `resources/list` và `prompts/list`. Nếu muốn kiểm tra Spring AI `ChatClient`, dùng fake model/tool callback proposals hoặc mock provider để điều khiển đường gọi.

### 15.1. Ưu tiên deterministic tests

Đừng viết test “sleep 10 giây, hy vọng timeout xảy ra”. Hãy dùng:

- Barrier/latch hoặc scripted scheduler để đặt chính xác lúc response tới.
- Fake clock cho timeout/deadline ở lớp ứng dụng.
- Scripted server replies cho version, capabilities và pagination.
- Fake repository ghi nhận read/write calls và các side effect.
- Giới hạn tối đa thời gian test để tránh CI treo.
- Assert theo **message và state**, không chỉ theo text log.

Một fake transport test nhanh giúp kiểm tra logic Host; vẫn cần một số **transport integration tests thật** cho STDIO và Streamable HTTP vì framing, session/header và process cleanup không được fake transport chứng minh.

### 15.2. Cấu trúc kịch bản theo phase

```text
scenario("happy lifecycle"):
  GIVEN server responds to initialize with supported version
  WHEN client connects
  THEN initialized notification is sent after success
  AND Host becomes READY

  WHEN Host discovers tools/resources/prompts
  THEN only advertised features are requested
  AND all pagination pages are read
  AND catalog is published atomically

  WHEN Host closes
  THEN new requests are rejected
  AND in-flight requests are resolved/cancelled by policy
  AND transport/session is closed as supported
  AND Host becomes CLOSED
```

Kịch bản này là **pseudocode kiểm thử**. Nó không ngầm định các method `scenario`, `client.connect`, `host.close` tồn tại trong MCP SDK.

## 16. Java/JUnit 5: kiểm tra handshake ở mức JSON-RPC

Đoạn Java sau là **test hợp đồng JSON-RPC độc lập với SDK**. Nó minh họa cách kiểm tra request `initialize`, response `InitializeResult` và notification `initialized` bằng Jackson. Để thành integration test thực sự, thay fixtures bằng messages đã thu từ một MCP Client/Server thật hoặc harness.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

final class McpInitializeWireContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void initializeMustHaveVersionCapabilitiesAndClientInfo()
            throws Exception {

        JsonNode request = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "id": 1,
                  "method": "initialize",
                  "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {
                      "name": "test-host",
                      "version": "1.0.0"
                    }
                  }
                }
                """);

        assertEquals("2.0", request.path("jsonrpc").asText());
        assertTrue(request.path("id").isNumber());
        assertEquals("initialize", request.path("method").asText());
        assertTrue(request.path("params").path("capabilities").isObject());
        assertEquals("2025-06-18",
                request.path("params").path("protocolVersion").asText());
        assertFalse(request.path("params")
                .path("clientInfo").path("name").asText().isBlank());
    }

    @Test
    void negotiatedVersionMustBeSupportedByClient()
            throws Exception {

        JsonNode response = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "id": 1,
                  "result": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                      "name": "orders-test",
                      "version": "2.0.0"
                    }
                  }
                }
                """);

        Set<String> supported = Set.of("2025-06-18");
        String negotiated = response.path("result")
                .path("protocolVersion").asText();

        assertEquals("2.0", response.path("jsonrpc").asText());
        assertEquals(1, response.path("id").asInt());
        assertTrue(supported.contains(negotiated));
        assertTrue(response.path("result")
                .path("capabilities").has("tools"));
        assertNotEquals(negotiated, response.path("result")
                .path("serverInfo").path("version").asText());
    }

    @Test
    void initializedNotificationMustNotHaveRequestId()
            throws Exception {

        JsonNode notification = mapper.readTree("""
                {
                  "jsonrpc": "2.0",
                  "method": "notifications/initialized"
                }
                """);

        assertEquals("notifications/initialized",
                notification.path("method").asText());
        assertFalse(notification.has("id"));
        assertFalse(notification.has("result"));
        assertFalse(notification.has("error"));
    }

    @Test
    void unsupportedNegotiatedVersionMustBeRejected()
            throws Exception {

        JsonNode response = mapper.readTree("""
                {
                  "result": {
                    "protocolVersion": "unsupported-by-test-client",
                    "capabilities": {"tools": {}}
                  }
                }
                """);

        String negotiated = response.path("result")
                .path("protocolVersion").asText();

        assertFalse(Set.of("2025-06-18").contains(negotiated));
        // Integration assertion thêm: Client không chuyển READY,
        // không phát tools/list và phải cleanup transport.
    }
}
```

**Giới hạn của snippet:** test trên dùng fixture cố định, chưa chứng minh SDK thật phát đúng wire messages, chưa test response ID tương quan với request và chưa test HTTP framing. Để chuyển thành **integration test**, lấy message đã capture từ Client/Server thử nghiệm, kiểm tra thứ tự thực tế và state machine.

### 16.1. Pseudocode dùng MCP Java SDK/Server test

Chữ ký SDK thay đổi theo release; tránh giả định có sẵn tất cả method bên dưới:

```text
harness = startMcpServer(
    transport = "stdio" or "streamable-http",
    supportedProtocolVersions = configuredTestMatrix,
    advertisedCapabilities = ["tools", "resources", "prompts"],
    testBackend = FakeOrdersBackend()
)

client = createMcpClientForTest(harness.endpointOrProcess)

client.connectAndInitialize()
assert client.negotiatedProtocolVersion in SUPPORTED_VERSIONS
assert client.state == READY

catalog = client.listAllAdvertisedFeaturesWithPagination()
assert catalog.tools.contains("orders.lookup")
assert catalog.resources.contains("docs://policies/returns")
assert catalog.prompts.contains("support.reply")

client.closeAccordingToTransport()
assert client.state == CLOSED
assert noNewToolsCallAfterClose()
assert noOwnedProcessOrSessionLeak()
```

`connectAndInitialize`, `listAllAdvertisedFeaturesWithPagination` và `closeAccordingToTransport` ở đây chỉ là **mô tả nghiệp vụ của test harness**, không phải API khẳng định có sẵn trong `McpSyncClient` hoặc `McpAsyncClient`.

### 16.2. Test thứ tự bằng recorder

Một recorder có thể lưu **loại message** chứ không lưu secrets:

```text
00 -> Client->Server: initialize (id=1)
01 <- Server->Client: initialize result (id=1)
02 -> Client->Server: notifications/initialized
03 -> Client->Server: tools/list (id=10)
04 <- Server->Client: tools/list result (id=10)
05 -> Client->Server: resources/list (id=11)
06 <- Server->Client: resources/list result (id=11)
07 -> Client->Server: prompts/list (id=12)
08 <- Server->Client: prompts/list result (id=12)
09 -> Host: close
10 -> SDK: transport/session cleanup
```

Test assertion nên kiểm tra **quan hệ thứ tự bắt buộc**, không khóa cứng những chi tiết thứ tự của các request discovery **độc lập** nếu SDK được phép chạy chúng song song. Ví dụ `tools/list` và `resources/list` không nhất thiết luôn phải đứng trước/sau nhau, nhưng cả hai không được thực thi trước khi initialize hợp lệ.

## 17. Spring AI: test kết nối và callback mà không phụ thuộc lựa chọn của model

Trong Spring AI, MCP tools có thể được chuyển thành `ToolCallback` hoặc `ToolCallbackProvider` tùy release. Nếu chỉ hỏi model “hãy gọi orders.lookup”, test có thể thất bại vì model **không chọn tool**, không phải vì MCP lifecycle sai.

Nên tách hai nhóm kiểm thử:

### 17.1. MCP protocol integration tests

- Kết nối với Server test qua STDIO hoặc HTTP.
- Quan sát handshake/negotiation.
- Gọi discovery chủ động qua MCP Client.
- Assert status, catalog, schema và session state.
- Đóng/reconnect, kiểm tra không rò tài nguyên.

### 17.2. Spring AI Host integration tests

- Dùng fake model response đề xuất tool cụ thể.
- Kiểm tra những callback đang được cấp là từ **Server đã READY** và caller được quyền.
- Kiểm tra callback thực thi đúng `configuredServerId` và tên tool gốc.
- Khi Server lỗi/đóng, Host **không chạy callback cũ**.
- Khi reconnect, Host làm mới capabilities/catalog, cấp callback mới theo policy.
- Khi model gọi tool khi chưa initialize hoặc sau close, execution gate từ chối trước transport.
- Không dùng tool result lỗi như kết quả nghiệp vụ thành công.

Một ví dụ Spring AI MCP Client starter của các release hỗ trợ:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Ví dụ cấu hình STDIO minh họa:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

**Không coi dependency/config trên là chứng minh timeout hoặc close behavior.** Spring AI BOM, MCP Java SDK, autoconfiguration, tên starter/property và cơ chế shutdown có thể khác giữa các release. Test phải ghi **version thực của project**, SDK Client mode, transport và các bean adapter đang được sử dụng.

### 17.3. Shutdown trong Spring Boot application context

Khi Spring Boot context đóng, các MCP Client/transport/process được framework tạo cần cleanup theo lifecycle của các bean đang thực sự sở hữu chúng.

Kiểm thử có thể:

1. Khởi tạo một application context test với MCP Server giả.
2. Đợi hoàn thành handshake và kiểm tra catalog/callback.
3. Đóng Spring context.
4. Assert không còn owned STDIO process, pending request hay connection leak.
5. Nếu Server HTTP dùng chung, assert chỉ session Client đóng, không kết thúc Server của test khác.
6. Tạo context mới; verify handshake mới và không tái sử dụng session/epoch cũ.

Không viết test phụ thuộc vào private bean implementation hoặc một method `shutdown` tự đoán khi project đang dùng một bản SDK khác.

## 18. Ma trận tích hợp tổng hợp theo giai đoạn và phiên bản

Bộ test nên có một **ma trận tối thiểu** cho mỗi transport/version được hỗ trợ. Ký hiệu test dưới đây là tên do nhóm phát triển quản lý.

| ID | Giai đoạn | Điều kiện / sự cố | Kết quả mong đợi |
| --- | --- | --- | --- |
| L-01 | Init | STDIO Server cùng protocol version. | Initialize + initialized đúng thứ tự, READY. |
| L-02 | Init | HTTP Server cùng protocol version. | Handshake đúng, headers/session xử lý phù hợp. |
| L-03 | Init | Server trả version khác nhưng Client hỗ trợ. | Chấp nhận version được thương lượng theo SDK. |
| L-04 | Init | Server trả version không hỗ trợ. | Từ chối, không READY, cleanup. |
| L-05 | Init | Malformed `InitializeResult`. | Fail, không công bố callbacks. |
| L-06 | Init | `notifications/initialized` không có `id`. | Notification hợp lệ, không đợi JSON-RPC response. |
| L-07 | Init | Mất kết nối trong handshake. | Pending init dừng an toàn, không leaked process/session. |
| L-08 | Discovery | `tools` advertised, một trang. | Danh mục tools đầy đủ và schema hợp lệ. |
| L-09 | Discovery | `resources` không advertised. | Không gọi `resources/list` tùy tiện. |
| L-10 | Discovery | `prompts` advertised, danh sách rỗng. | Snapshot rỗng hợp lệ. |
| L-11 | Discovery | `tools/list` có `nextCursor`. | Đọc đủ trang, không sửa opaque cursor. |
| L-12 | Discovery | Trang hai timeout. | Không publish snapshot partial. |
| L-13 | Discovery | Cursor lặp. | Dừng theo max pages, ghi lỗi. |
| L-14 | Discovery | `list_changed` được Server hỗ trợ. | Refresh đúng Server/loại danh mục. |
| L-15 | Discovery | `list_changed` khi Host CLOSING. | Không khởi động refresh mới. |
| L-16 | Discovery | User admin vs user thường. | Không rò metadata/callback theo tenant. |
| L-17 | Discovery | Hai Server có tool cùng tên. | Không collision hay route nhầm. |
| L-18 | Lifecycle | Tool call trước READY. | Host chặn, không phát MCP request. |
| L-19 | Lifecycle | Model gọi callback cũ sau reconnect. | Execution gate từ chối hoặc dùng callback hợp lệ mới. |
| L-20 | Close | Không có request đang chạy. | CLOSED và cleanup hoàn tất. |
| L-21 | Close | Có request đọc chưa xong. | Grace/cancel có giới hạn, không treo. |
| L-22 | Close | Tool ghi có outcome UNKNOWN. | Reconciliation, không retry mù. |
| L-23 | Close | STDIO process không chịu thoát. | Bounded termination theo process ownership. |
| L-24 | Close | HTTP session hỗ trợ DELETE. | Termination đúng session/version; cleanup. |
| L-25 | Close | HTTP DELETE không được hỗ trợ. | Lỗi được xử lý theo contract; cleanup local. |
| L-26 | Close | Late response sau CLOSED. | Không ghép vào request/tenant mới. |
| L-27 | Reconnect | Capabilities thay đổi sau Server restart. | Initialize mới, feature gates và catalog mới. |
| L-28 | Reconnect | Session/version header cũ. | Không tái dùng phiên sai; tạo session hợp lệ. |
| L-29 | Version | Client mới ↔ Server cũ được hỗ trợ. | Fallback theo capability, không gọi feature vắng mặt. |
| L-30 | Version | Client cũ ↔ Server mới. | Negotiation đúng hoặc từ chối rõ ràng. |
| L-31 | Security | `serverInfo.name` tự giả danh Server nội bộ. | Không thay configuredServerId/auth. |
| L-32 | Observability | Auth/transport/protocol/tool error khác nhau. | Log/metric phân loại, không lộ credential/session ID. |

### 18.1. “Pass” không chỉ là không ném exception

Một ca tốt cần có:

- **Observable input:** message/headers/process action nào đã gửi?
- **Expected protocol event:** result, notification, error hoặc absence theo hợp đồng.
- **Expected Host state:** READY, DEGRADED, CLOSING, CLOSED, FAILED.
- **Expected resource state:** process, connection, listener, future, session.
- **Expected business state:** tool có/không có side effect; trạng thái có được xác minh không?
- **Expected security state:** quyền theo caller/tenant không bị vượt và không lộ metadata.

Ví dụ, `close()` trả về nhanh nhưng còn một process con treo hoặc callback có thể gọi vào phiên cũ thì test **chưa PASS**.

## 19. Quan sát và chẩn đoán lỗi lifecycle

Một hệ thống nhiều Server cần telemetry đủ phân biệt lỗi theo giai đoạn và theo connection epoch.

| Trường/metric | Ý nghĩa |
| --- | --- |
| `configuredServerId` | Khóa nguồn MCP do Host quản lý. |
| `transportMode` | STDIO, Streamable HTTP, legacy khi có. |
| `sdkVersion` / `springAiVersion` | Tổ hợp thư viện đang chạy. |
| `offeredProtocolVersion` | Version Client yêu cầu ban đầu. |
| `negotiatedProtocolVersion` | Version đã được chấp nhận. |
| `clientCapabilityNames` / `serverCapabilityNames` | Feature gates hiệu lực. |
| `connectionEpoch` | Phiên/connection generation của Host. |
| `initializeDuration` | Thời gian hoàn tất handshake. |
| `discoveryDuration` / `discoveryPageCount` | Thời gian và số trang của danh mục. |
| `catalogGeneration` / `toolCount` | Snapshot đã publish. |
| `closeDuration` | Thời gian teardown. |
| `inFlightRequestCount` | Request đang chạy khi close. |
| `lateResponseCount` | Kết quả tới sau timeout/close. |
| `sessionExpiredCount` | Số phiên HTTP đã hết hạn. |
| `protocolErrorCount` | Lỗi framing/JSON-RPC/invalid version. |

### 19.1. Một ví dụ timeline hợp lệ

```text
server=orders-prod epoch=12 transport=stdio
00:00.000 CONNECTING
00:00.080 INITIALIZING initialize(id=1, version=2025-06-18)
00:00.130 initialize-result(id=1, version=2025-06-18)
00:00.135 notifications/initialized
00:00.140 READY
00:00.150 tools/list(id=10)
00:00.180 tools/list-result(id=10, tools=2)
00:00.185 catalogGeneration=6
00:10.000 CLOSING
00:10.050 transport closed and process exited
00:10.055 CLOSED pendingRequests=0
```

Đây là log giả minh họa; thời gian và generation không phải trường chuẩn MCP. Hữu ích nhất là **thứ tự, correlation ID và trạng thái**.

### 19.2. Không log dữ liệu nhạy cảm

Không log raw Bearer token, `Mcp-Session-Id`, tool arguments chứa dữ liệu khách hàng, resource contents hoặc full prompt. Có thể lưu mã request được chuẩn hóa, số lượng tools, schema fingerprint và correlation ID. Khi fault injection tạo thông điệp lỗi, tránh để test log vô tình ghi credential thật.

## 20. Bài tập tình huống và thảo luận

### Bài 1. Nhầm phần mềm Server version với MCP version

Một Server trả `protocolVersion:"2025-06-18"` và `serverInfo.version:"2.4.0"`. Tester so sánh `2.4.0` với phiên bản MCP được hỗ trợ rồi kết luận Client không tương thích.

Sai ở đâu? Hãy xác định trường nào điều khiển protocol negotiation và trường nào chỉ là metadata phần mềm.

### Bài 2. Khám phá khi chưa initialized

Client nhận `InitializeResult` rồi ngay lập tức gọi `tools/list` mà chưa hoàn tất `notifications/initialized` theo vòng đời phiên bản. Hãy thiết kế test recorder kiểm tra thứ tự và trạng thái READY.

### Bài 3. Khác phiên bản nhưng có điểm chung

Client hỗ trợ hai phiên bản A, B; Server không chấp nhận A nhưng phản hồi B mà Client hỗ trợ. Khi nào Client có thể tiếp tục? Vì sao không nên bắt buộc negotiated version luôn bằng giá trị gửi ban đầu?

### Bài 4. Server không công bố prompts capability

Một MCP Server chỉ trả `capabilities.tools`. Host vẫn gọi `prompts/list`, nhận lỗi rồi đánh dấu toàn bộ Server FAILED. Hãy chỉ ra lỗi feature gate và cách sửa test logic.

### Bài 5. Danh mục nhiều trang bị lỗi giữa chừng

`tools/list` trang 1 có 10 tools và `nextCursor`, trang 2 timeout. Host publish luôn 10 tools làm snapshot mới và xóa tools ở trang 2 vốn còn trong cache cũ. Tại sao sai? Nêu thuật toán publish atomic và retry policy.

### Bài 6. Ngắt STDIO giữa initialize

Server process khởi chạy nhưng thoát trước khi trả `initialize`. Test nào chứng minh Host không READY, không tạo callback sống và không rò process/pending future?

### Bài 7. HTTP session hết hạn

Client giữ `Mcp-Session-Id` của phiên trước dù Server đã restart. Client nhận lỗi session. Có nên chỉ thử lại `tools/call` cùng header cũ không? Thiết kế reconnect/initialize mới, refresh catalog và xử lý tool ghi outcome chưa rõ.

### Bài 8. Hai clients dùng chung HTTP Server

Client A kết thúc session. Một developer gọi shutdown toàn bộ HTTP Server vì nghĩ đóng Client đồng nghĩa đóng Server. Điều gì xảy ra với Client B? Hãy thiết kế test chứng minh session cleanup có phạm vi đúng.

### Bài 9. Lỗi khi close tool ghi

Một tool `payments.refund` đã commit nhưng Client đóng transport trước khi nhận response. Bài test assert “refund chưa xảy ra vì Client CLOSED”. Assertion này sai thế nào? Cần operation ID/idempotency/reconcile ở đâu?

### Bài 10. Thay capabilities sau deploy

Server phiên cũ chỉ có tools, phiên mới thêm resources. Host chỉ nhận `notifications/tools/list_changed` và cố suy ra Server đã có resources. Vì sao nên handshake lại khi phiên đổi thay? Cần test `InitializeResult` và resource discovery như thế nào?

### Bài 11. Trùng tool name giữa hai Server

`orders-prod` và `catalog-prod` đều có `search`. Sau khi `orders-prod` reconnect, Host ghi đè callback `search` của `catalog-prod`. Nêu khóa định danh cần dùng và assertion về routing, quyền và epoch.

### Bài 12. Thử close hai lần

MCP Client đóng bình thường, sau đó Spring Boot context tiếp tục gọi cleanup khi tắt. Làm sao test không rò tài nguyên, không kill process ngoài phạm vi và không tạo exception không kiểm soát? Có nên giả định mọi SDK `close()` đều idempotent không?

## 21. Checklist vận hành và phát hành

Trước khi công bố một bản Spring AI + MCP Client/Server mới, cần xác minh:

- [ ] Tài liệu test ghi **MCP protocol version, Spring AI BOM, MCP Java SDK và transport mode** cụ thể.
- [ ] `initialize`/`notifications/initialized` diễn ra theo đúng vòng đời đã chọn.
- [ ] Khi version không tương thích, Client từ chối và cleanup; không READY giả.
- [ ] Capability phía Client và Server được kiểm tra độc lập.
- [ ] Mỗi discovery method chỉ được gọi khi feature phù hợp có mặt.
- [ ] `tools/list`, `resources/list` và `prompts/list` được test cả danh mục rỗng và phân trang.
- [ ] Catalog snapshot không bị publish partial khi response lỗi hoặc epoch đổi.
- [ ] `list_changed` được test theo capability công bố, không coi là capabilities renegotiation.
- [ ] STDIO process startup/shutdown, stdout/stderr và EOF được test thật.
- [ ] Streamable HTTP session, version headers, auth, streaming/close được test theo mode thực tế.
- [ ] Không giả định HTTP DELETE được hỗ trợ trong mọi Server hoặc có JSON-RPC `shutdown` chung.
- [ ] Close chặn new tool calls, xử lý in-flight theo policy, cleanup listeners/futures/process/session.
- [ ] Tool ghi sau timeout/close có trạng thái UNKNOWN được reconcile, không retry mù.
- [ ] Callback của `ChatClient` không tham chiếu tới kết nối CLOSED hoặc quyền đã thu hồi.
- [ ] Hệ thống nhiều Server không bị lẫn tool names, session, caller hoặc tenant.
- [ ] Logs/metrics ghi giai đoạn và version nhưng không lộ token, session ID hoặc dữ liệu khách hàng.
- [ ] Các tổ hợp Client–Server–transport thực sự được hỗ trợ đều có smoke/integration tests.
- [ ] Test có timeout tối đa riêng để không làm CI treo khi bơm lỗi.

## 22. Ghi nhớ

Kiểm thử tích hợp MCP phải bao phủ **toàn bộ vòng đời**: tạo transport, `initialize`, thương lượng phiên bản, hoàn tất `notifications/initialized`, khám phá danh mục theo capabilities, rồi đóng kết nối/phiên và dọn tài nguyên. Một test chỉ chứng minh `tools/call` chạy thành công **không đủ** để đảm bảo Host hoạt động đúng khi Server restart, Client đổi phiên bản hoặc HTTP session hết hạn.

Hãy lấy **protocol version đã thương lượng** và **capabilities của phiên hiện tại** làm cơ sở cho discovery. `tools/list`, `resources/list`, `prompts/list` và `nextCursor` phải được kiểm tra bằng response thực tế; danh mục rỗng hợp lệ không đồng nghĩa lỗi, còn một trang timeout không được xuất bản thành snapshot đầy đủ. Khi Server/phiên đổi, initialize lại theo SDK; đừng coi `list_changed` là thông báo đổi capabilities.

Khi đóng kết nối, phân biệt **đóng transport, kết thúc HTTP session và chấm dứt tiến trình Server**. Không có một JSON-RPC `shutdown` phổ quát; cancellation là best effort và **không chứng minh rollback**. Kiểm thử phải ghi nhận trạng thái request đang chạy, xử lý response muộn, chặn callback cũ và xác minh không còn tài nguyên bị rò rỉ.

Mỗi bản phát hành cần một **ma trận phiên bản–transport–tính năng**, test lỗi được bơm có chủ đích và assertion về **thứ tự message, trạng thái Host, danh mục, quyền và hậu quả nghiệp vụ**. Đó là cách một tích hợp Spring AI + MCP không chỉ khởi động được, mà còn **tự nhận biết khi không tương thích, thất bại an toàn và đóng sạch** trong các tình huống thực tế.
