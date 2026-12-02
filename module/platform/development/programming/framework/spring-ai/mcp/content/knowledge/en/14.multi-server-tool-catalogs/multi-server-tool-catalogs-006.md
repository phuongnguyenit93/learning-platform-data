# Làm mới danh mục khi server thay đổi capabilities hoặc công cụ

## 1. Bài toán: danh mục công cụ không bất biến trong suốt vòng đời ứng dụng

Trong module **SPRING_AI_MCP**, Spring AI cho phép ứng dụng AI kết nối MCP Server để truy cập **tools**, **resources** và **prompts**, đồng thời dùng `ChatClient` gọi model và điều phối các `ToolCallback`. Khi chỉ có một Server với hai công cụ cố định, việc lấy danh sách tools một lần lúc khởi động có vẻ đủ. Nhưng trong hệ thống thực tế, danh mục có thể đổi khi Server triển khai release mới, phân quyền thay đổi, một backend bị vô hiệu hóa hoặc Host kết nối tới nhiều Server.

Giả sử một Host hỗ trợ khách hàng dùng hai MCP Server:

| Định danh do Host quản lý | Server cung cấp ban đầu | Thay đổi có thể xảy ra |
| --- | --- | --- |
| `orders-prod` | `orders.lookup`, `orders.cancel`. | Deploy bản mới gỡ `orders.cancel` hoặc đổi schema `orders.lookup`. |
| `catalog-prod` | `catalog.search`. | Thêm `catalog.compare`; thay mô tả, schema hoặc danh sách theo quyền người gọi. |

Host đã khởi tạo MCP Clients, phát hiện tools và có thể chuyển chúng thành `ToolCallback` cho Spring AI `ChatClient`. Nếu Host **giữ nguyên danh mục cũ**, model có thể tiếp tục đề xuất `orders.cancel` sau khi Server gỡ bỏ công cụ này, hoặc gửi arguments theo schema cũ. Nếu Host **làm mới vô điều kiện bằng cách ghép tất cả danh sách**, tool của Server mới có thể ghi đè nhầm tool từ Server khác.

Bài thuộc chương **Kết nối nhiều server và quản lý danh mục công cụ** này hướng dẫn xây dựng quá trình refresh có kiểm soát:

1. Phân biệt **capabilities** với **danh mục tools** và với **quyền người dùng**.
2. Nhận tín hiệu `notifications/tools/list_changed` và tải lại `tools/list`.
3. Xử lý nhiều trang bằng `cursor`/`nextCursor` và xuất bản **snapshot hoàn chỉnh**, không chắp vá trang cũ với trang mới.
4. Khi **capabilities của Server thay đổi**, nhận biết giới hạn của giao thức và khởi tạo lại kết nối một cách hợp lệ.
5. Hợp nhất kết quả của nhiều Server bằng định danh nguồn ổn định, tránh trùng tên và đổi nhầm tuyến thực thi.
6. Làm mới `ToolCallback` của Spring AI mà không vượt qua policy, không tạo lỗi cho request đang chạy.
7. Kiểm thử race condition, lỗi mạng, quyền, schema drift và thao tác có tác dụng phụ.

**Nguyên tắc:** *Server quảng bá khả năng; danh mục phản ánh công cụ hiện có; Host quyết định công cụ nào được phép hiển thị và gọi*. Ba việc này không thể thay thế nhau.

## 2. Bốn lớp trạng thái cần theo dõi riêng

Trong một Host nhiều Server, nên tách bốn lớp thông tin:

| Lớp | Nguồn thông tin | Vòng đời | Ví dụ |
| --- | --- | --- | --- |
| **Kết nối/phiên MCP** | Transport + handshake. | Từ connect đến disconnect, timeout hoặc shutdown. | STDIO process, HTTP session. |
| **Capabilities** | `InitializeResult.capabilities`. | Gắn với **lần initialize thành công** và phiên bản MCP đã thương lượng. | `tools.listChanged=true`, `resources`, `prompts`. |
| **Danh mục tools** | `tools/list`. | Có thể thay đổi trong phiên khi Server hỗ trợ cập nhật. | `orders.lookup`, input schema mới. |
| **Policy hiệu lực** | Host + MCP Server + danh tính caller. | Có thể thay đổi theo user, tenant, thời điểm, workflow. | Người dùng A chỉ được phép dùng `orders.lookup`. |

Một lỗi kiến trúc phổ biến là coi cả bốn lớp là một biến `availableTools` toàn cục. Điều này làm mất nguồn gốc thay đổi: khi mất kết nối, khi tool bị gỡ hoặc khi quyền người dùng bị thu hồi, biện pháp xử lý **khác nhau**.

```mermaid
flowchart TB
    H[Spring AI Host] --> O[MCP Client - orders-prod]
    H --> C[MCP Client - catalog-prod]
    O --> SO[Orders MCP Server]
    C --> SC[Catalog MCP Server]
    SO --> TO[tools/list của Orders]
    SC --> TC[tools/list của Catalog]
    TO --> S1[Snapshot Orders - generation N]
    TC --> S2[Snapshot Catalog - generation M]
    S1 --> AG[Aggregate Catalog]
    S2 --> AG
    AG --> POL[Policy theo caller / workflow]
    POL --> CB[ToolCallbacks được duyệt]
    CB --> CHAT[ChatClient / Model]
```

**Chỉ những tools đã qua policy mới được cấp cho model**. Danh mục lấy từ Server không phải giấy phép truy cập, và tên Server tự công bố không phải chứng chỉ nhận dạng.

## 3. `initialize`: đọc Server capabilities, không suy diễn danh sách công cụ

MCP Client bắt đầu bằng transport (STDIO hoặc HTTP được SDK hỗ trợ), gửi `initialize`, đọc `InitializeResult`, xác minh phiên bản MCP rồi hoàn tất `notifications/initialized`.

Yêu cầu minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "support-host",
      "version": "1.0.0"
    }
  }
}
```

Phản hồi của Orders Server:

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
      "resources": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "2.0.0"
    }
  }
}
```

Sau khi chấp nhận phiên bản, Client gửi notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Lưu ý về phiên bản:** `2025-06-18` chỉ là một ví dụ hợp đồng cụ thể, không khẳng định đây là phiên bản MCP mới nhất. Đọc đúng đặc tả và API của phiên bản Spring AI/MCP Java SDK đang dùng.

Từ phản hồi trên ta biết:

- Server **công bố nhóm `tools`**. Client có cơ sở dùng `tools/list` và `tools/call` theo hợp đồng.
- `tools.listChanged=true` nói Server có thể phát thông báo **danh sách công cụ thay đổi**.
- `resources: {}` nói có nhóm resources; **không chứng minh** Server có tài nguyên cụ thể.
- `serverInfo.version=2.0.0` là phiên bản **phần mềm Server**, không phải MCP protocol version.
- Không có `prompts` trong capabilities; Host không nên tự bật cơ chế khám phá prompts của Server đó.

**Quan trọng:** một Server có `capabilities.tools={}` vẫn có thể trả `tools: []`. Capability nói hỗ trợ tính năng, không nói số lượng công cụ.

### 3.1. Tại sao không dùng `serverInfo.name` làm khóa danh mục?

Server tự khai báo `serverInfo.name`. Hai Server khác nhau hoàn toàn có thể trả cùng `"orders-mcp"`, và một Server không tin cậy có thể giả tên Server nội bộ.

Host nên quản lý khóa định danh riêng, ví dụ `orders-prod` và `catalog-prod`, gắn với cấu hình endpoint/lệnh và policy. `serverInfo.name` dùng để hiển thị hoặc chẩn đoán, **không dùng làm căn cước bảo mật** hay khóa duy nhất để định tuyến `tools/call`.

## 4. `tools/list`: lấy snapshot danh mục ban đầu

Sau khi handshake hợp lệ, khi có capability `tools`, Client gửi:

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
        "description": "Tra cứu đơn hàng mà người gọi được phép xem",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      },
      {
        "name": "orders.cancel",
        "description": "Yêu cầu hủy đơn; có tác dụng phụ và cần xác nhận",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"},
            "confirmationId": {"type": "string"}
          },
          "required": ["orderId", "confirmationId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

Một phần tử tool có `name`, mô tả, `inputSchema`, và các trường mở rộng theo phiên bản MCP như `outputSchema` hoặc annotations. **Danh mục phải giữ toàn bộ hợp đồng quan trọng**, không chỉ giữ tên tool: một thay đổi input schema có thể khiến callback cũ gửi sai arguments.

### 4.1. Phân trang danh mục

Nếu Server trả `nextCursor`, Client phải dùng token đó để lấy trang tiếp:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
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
    "nextCursor": "page-two-token"
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/list",
  "params": {
    "cursor": "page-two-token"
  }
}
```

**Cursor là token opaque** do Server cấp: Client không tự tăng offset, không tự decode rồi sửa, không dùng cursor của Server A cho Server B. Khi **không có `nextCursor`**, Client đã đến cuối lượt duyệt.

Những nguyên tắc bắt buộc với trang:

1. Giới hạn số trang, tổng số tools, dung lượng response và thời gian.
2. Phát hiện `nextCursor` lặp hoặc vòng lặp không kết thúc.
3. Xử lý một trang lỗi là **lần refresh thất bại**, không phải danh sách đã kết thúc.
4. Kiểm tra trùng tên trong **cùng một Server snapshot**; không âm thầm giữ phần tử cuối nếu hợp đồng kỳ vọng tên duy nhất.
5. Chỉ công bố snapshot mới **sau khi thu thập đủ các trang và validate**.

MCP không tự bảo đảm snapshot consistency khi danh mục thay đổi giữa các trang. Nếu Server hỗ trợ snapshot cursor hoặc pagination ổn định, hãy tận dụng; nếu không, Client có thể phải refresh lại khi nhận thêm thông báo thay đổi trong lúc duyệt.

## 5. Tín hiệu chuẩn để làm mới danh sách: `notifications/tools/list_changed`

Khi Server công bố `tools.listChanged: true` và danh mục thay đổi, Server có thể gửi một JSON-RPC notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

Notification này **không mang danh sách công cụ mới** và **không mang mặc định một snapshot version**. Nó là lời nhắc Client **nên tải lại danh mục** nếu tính năng đó đang được sử dụng.

```mermaid
sequenceDiagram
    autonumber
    participant S as MCP Server
    participant C as MCP Client
    participant R as Catalog Refresh Service
    participant H as Host / ChatClient
    Note over S,H: Client đã initialize, danh mục đang là generation 7
    S-->>C: notifications/tools/list_changed
    C->>R: Đánh dấu orders-prod cần refresh
    R->>S: tools/list
    S-->>R: Danh sách trang 1 và nextCursor
    R->>S: tools/list(cursor)
    S-->>R: Trang cuối
    R->>R: Validate và tạo snapshot generation 8
    R-->>H: Publish snapshot 8
    H->>H: Lọc policy, làm mới callbacks cho request mới
```

Trong hệ thống nhiều Server, **chỉ refresh danh mục của Server phát notification**, trừ khi ứng dụng có lý do riêng để refresh toàn bộ. Tải lại mọi Server khi một Server thay đổi vừa tốn tài nguyên vừa dễ tạo race condition không cần thiết.

### 5.1. Phân biệt các tín hiệu thay đổi khác

| Sự kiện | Nội dung cần cập nhật | Không nên suy diễn |
| --- | --- | --- |
| `notifications/tools/list_changed` | Danh mục tools của Server phát thông báo. | Không chứng minh capabilities đã thay đổi. |
| `notifications/resources/list_changed` | Danh mục resources, nếu ứng dụng sử dụng. | Không có nghĩa tools cũng đổi. |
| `notifications/prompts/list_changed` | Danh mục prompts. | Không có nghĩa phải rebuild mọi tool callbacks. |
| Connection close / session loss | Trạng thái kết nối và handshake mới. | Không giữ Server ở READY bằng cache cũ. |
| Đổi quyền caller | Danh mục hiệu lực theo người dùng/workflow. | Không cần giả định Server vừa deploy phiên bản mới. |
| Thay cấu hình endpoint/credentials | Kết nối và trust context. | Không tái dùng session của đích cũ. |

Cần phân biệt notification **giao thức đã nhận** với một event nghiệp vụ tự thiết kế. Một hệ thống có thể bổ sung cơ chế version push riêng, nhưng không nên quảng bá nó như một method MCP chuẩn nếu không được đặc tả hỗ trợ.

### 5.2. Không nhận được notification không chứng minh danh mục không đổi

Một Client có thể bỏ lỡ notification vì process thoát, kết nối bị ngắt, HTTP transport không duy trì kênh phù hợp, hoặc SDK/adaptor không chuyển sự kiện lên application. Vì vậy quy trình thực tế thường kết hợp:

- **Refresh sau mỗi lần initialize/reconnect thành công**.
- **Refresh theo notification** khi `listChanged` và SDK cho phép nhận.
- **Refresh chủ động có giới hạn** theo TTL, thao tác quản trị hoặc khi phát hiện stale catalog, nếu ứng dụng cần.
- **Invalidation do policy** ngay khi quyền/tenant thay đổi.

Việc polling là **chính sách ứng dụng**, không phải một MCP method mới. Tránh polling quá nhanh vì có thể làm quá tải Server.

## 6. Thay đổi capabilities: không đồng nhất với `tools/list_changed`

Đây là điểm phân biệt quan trọng nhất.

**`InitializeResult.capabilities` được trao đổi khi khởi tạo phiên giao thức.** Nếu Server ban đầu chỉ có `tools`, sau deploy mới có thêm `prompts` hoặc bỏ khả năng `resources`, Host cần một **lần initialize hợp lệ mới** (thường sau reconnect hoặc tạo phiên mới theo SDK) để đọc trạng thái capabilities cập nhật.

Không nên giả định có một notification chuẩn tên `notifications/capabilities/changed` để tự đổi capabilities trong cùng phiên. Nếu một SDK hoặc phần mở rộng riêng có cơ chế thông báo như vậy, phải đọc rõ hợp đồng cụ thể; không gán nó là hành vi mặc định của MCP.

Ví dụ ban đầu:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "tools": {
      "listChanged": true
    }
  },
  "serverInfo": {
    "name": "orders-mcp",
    "version": "2.0.0"
  }
}
```

Sau khi Server restart và Client tạo phiên mới, `InitializeResult` mới có thể là:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "prompts": {
      "listChanged": true
    }
  },
  "serverInfo": {
    "name": "orders-mcp",
    "version": "2.1.0"
  }
}
```

Hai đoạn trên là **nội dung phần `result` minh họa**, không phải toàn bộ JSON-RPC envelope.

Hệ quả:

1. Ở phiên mới, Client **đọc lại protocol version, serverInfo và toàn bộ capabilities**.
2. Host quyết định bật khám phá `prompts/list` theo policy và mức hỗ trợ SDK.
3. Nếu Server **không còn capability `tools`**, Host phải **ngừng công bố và chặn thực thi callbacks tools** của Server đó.
4. Nếu còn `tools`, Client tải lại `tools/list` để lấy schema/danh mục thực tế.
5. Khi protocol version thay đổi, xác minh Client thật sự hỗ trợ trước khi dùng tính năng mới.

**Không dùng `serverInfo.version` để đoán capabilities.** Phiên bản ứng dụng Server và protocol version MCP là hai khái niệm độc lập; cùng một `serverInfo.version` vẫn có thể đưa ra danh sách tools khác theo quyền hoặc cấu hình.

### 6.1. Có nên gửi lại `initialize` trên kết nối đang READY?

Không tự gửi một `initialize` lần hai trên kết nối READY để “refresh capabilities” nếu SDK và đặc tả phiên bản không cho phép. Hãy **đóng/thay thế kết nối**, tạo một phiên mới rồi thực hiện handshake theo vòng đời SDK; nếu SDK có API reconnect/reinitialize chính thức, dùng đúng API đó.

Với **HTTP Streamable**, một số phiên bản/chế độ stateful dùng `Mcp-Session-Id` và `MCP-Protocol-Version`; khi phiên cũ hết hạn hoặc bị hủy, Client phải quản lý header, phiên và transport theo SDK. Với **STDIO**, khi process thoát cần spawn process/transport mới nếu có chính sách reconnect. Những lỗi này không thể chữa bằng cách đổi một chuỗi version tùy ý trong request.

## 7. Thuật toán refresh snapshot an toàn và nguyên tử

Đừng cập nhật danh sách callbacks bằng cách xóa từng tool rồi thêm từng tool ngay khi đọc mỗi trang; khi có hàng trăm request đồng thời, một request có thể nhìn thấy nửa danh mục cũ, nửa danh mục mới.

Hướng tiếp cận tốt hơn là **xây snapshot ngoài luồng sử dụng rồi publish nguyên tử** cho từng Server.

```mermaid
flowchart TD
    A[Nhận refresh trigger của Server X] --> B{Server X còn READY và có tools?}
    B -->|Không| C[Đánh dấu không sẵn sàng / chặn tools X]
    B -->|Có| D[Tải tools/list từ trang đầu]
    D --> E{Trang có nextCursor?}
    E -->|Có| F[Validate trang + kiểm soát cursor]
    F --> G[tools/list với cursor]
    G --> E
    E -->|Không| H[Validate toàn bộ schema, tên, metadata]
    H --> I{Thành công và cùng connection epoch?}
    I -->|Không| J[Hủy kết quả refresh, giữ trạng thái an toàn]
    I -->|Có| K[Tạo snapshot generation mới]
    K --> L[Publish atomically]
    L --> M[Refresh aggregate và callback registry]
    M --> N[Áp dụng quyền caller cho request mới]
```

Nên theo dõi `connectionEpoch` (số thế hệ kết nối) và `catalogGeneration` (số thế hệ snapshot). Nếu một lần refresh `tools/list` bắt đầu khi Client thuộc epoch 4 nhưng Server reconnect sang epoch 5 trước khi nó hoàn thành, **không publish kết quả epoch 4** để ghi đè danh mục mới.

### 7.1. Giả mã refresh một Server

```text
function refreshOneServer(configuredServerId):
    state = registry.get(configuredServerId)
    epochAtStart = state.connectionEpoch

    if state.status != READY or not state.capabilities.has("tools"):
        registry.disableTools(configuredServerId)
        return

    pageCursor = null
    seenCursors = set()
    newTools = orderedMap()
    pageCount = 0

    while true:
        if pageCount >= MAX_CATALOG_PAGES:
            failRefresh("TOO_MANY_PAGES")
        pageCount += 1

        result = state.client.listTools(cursor = pageCursor)
        validateListToolsResult(result)

        for tool in result.tools:
            requireValidNameDescriptionSchema(tool)
            if newTools.contains(tool.name):
                failRefresh("DUPLICATE_TOOL_NAME")
            newTools[tool.name] = tool

        next = result.nextCursor
        if next is absent:
            break
        if next in seenCursors:
            failRefresh("CURSOR_LOOP")
        seenCursors.add(next)
        pageCursor = next

    if state.connectionEpoch != epochAtStart:
        discardRefresh("STALE_CONNECTION_EPOCH")
        return

    newSnapshot = immutableSnapshot(
        configuredServerId,
        epochAtStart,
        generation = state.catalogGeneration + 1,
        tools = newTools
    )
    registry.publishAtomically(newSnapshot)
    notifyHostToRebuildAllowedCallbacks(configuredServerId)
```

Đây là **pseudocode**, không phải API Java cố định của Spring AI/MCP SDK. Việc Server có hỗ trợ phân trang, callback nhận notification và phương thức gọi `listTools` đồng bộ/bất đồng bộ phụ thuộc release.

### 7.2. Refresh lỗi: giữ snapshot cũ hay chặn?

Cần phân biệt những trường hợp:

| Tình huống | Chính sách an toàn gợi ý |
| --- | --- |
| Một trang `tools/list` timeout nhưng kết nối vẫn READY | Có thể giữ snapshot cũ **để hiển thị có nhãn stale**, nhưng kiểm tra khả dụng/chính sách trước gọi; nếu rủi ro cao thì tạm chặn tool liên quan. |
| HTTP session hết hạn, STDIO process chết | Chuyển trạng thái Server sang không READY; **không thực thi bằng callback cũ**. |
| Handshake phiên mới không còn `tools` | Gỡ/chặn toàn bộ tools của Server đó, kể cả nếu cache còn metadata. |
| Một tool biến mất khỏi danh sách mới hoàn chỉnh | Ngừng công bố/cho phép gọi tool đó cho request mới; refresh callback registry. |
| Schema của tool thay đổi không tương thích | Hủy callback cũ và tạo callback hợp đồng mới; cảnh báo request đã lưu hoặc đang chạy. |
| Server trả danh sách rỗng thành công | Xuất bản **snapshot rỗng** cho Server đó; khác với refresh thất bại. |
| Một Server khác vẫn khỏe | Không xóa công cụ của Server khác chỉ vì Server hiện tại lỗi. |

“Giữ snapshot cũ” **không đồng nghĩa cho phép tiếp tục thực thi tùy ý**. Có thể giữ metadata để giải thích nguyên nhân xuống cấp, còn quyền gọi cần kiểm tra trạng thái READY, phiên bản/schema và policy tại thời điểm thực thi.

### 7.3. Có thông báo mới khi đang refresh

Một Server có thể gửi nhiều `list_changed` liên tiếp. Nếu mỗi notification tạo một lần `tools/list` đồng thời, kết quả cũ có thể publish sau kết quả mới, hoặc tạo tải quá lớn.

Giải pháp:

1. **Single-flight theo configuredServerId:** tối đa một refresh catalog đang chạy trên một Server.
2. **Coalesce/debounce notification:** gom nhiều thông báo gần nhau thành nhu cầu “cần tải lại”, không bỏ quên trạng thái mới nhất.
3. **Dirty flag hoặc requestedGeneration:** nếu có event trong lúc refresh, đánh dấu và chạy thêm một vòng sau khi vòng hiện tại xong.
4. **Connection epoch check:** bỏ kết quả thuộc phiên cũ.
5. **Atomic publish:** chỉ đổi sang snapshot mới sau khi kết quả đã đầy đủ và hợp lệ.
6. **Backoff có giới hạn:** khi Server lỗi, tránh vòng lặp gọi dồn dập.

Nếu hệ thống có nhiều worker thread, cần đảm bảo các thao tác thay đổi dirty flag/generation là thread-safe. Dùng một bản map đồng thời không đủ để bảo đảm **toàn bộ catalog được thay thế nguyên tử** nếu từng tool cập nhật riêng lẻ.

## 8. Hợp nhất nhiều Server: tên trùng, nguồn gốc và tuyến thực thi

Một Host có thể kết nối nhiều Server đều công bố `search`, `get` hoặc `list`. MCP tool name thường chỉ duy nhất **trong phạm vi danh mục của một Server**, không phải mọi Server mà Host biết.

Ví dụ:

```text
orders-prod:
  tools/list -> orders.lookup, search

catalog-prod:
  tools/list -> catalog.search, search
```

Không thể chỉ dùng key `"search"` trong aggregate catalog; tool từ Server được cập nhật sau có thể **ghi đè nhầm** tool của Server khác.

### 8.1. Khóa nội bộ nên là cặp định danh

```text
ToolKey = (configuredServerId, mcpToolName)

("orders-prod", "search")
("catalog-prod", "search")
```

Khi cấp tools cho model, cần một **tên callback/model-facing duy nhất** phù hợp quy tắc tên của model/provider. Ví dụ quy ước được Host quản lý:

```text
orders_prod_search
catalog_prod_search
orders_prod_orders_lookup
catalog_prod_catalog_search
```

Đây là **quy ước đặt tên của ứng dụng**, không phải tên chuẩn MCP bắt buộc. Phải giữ mapping hai chiều:

```text
modelVisibleName -> configuredServerId + originalMcpToolName
```

Khi gọi `tools/call`, MCP Client gửi **tên gốc** mà Server công bố (`search`), không gửi tên đã prefix dành cho model nếu Server không đăng ký tên đó.

### 8.2. Không tin tên Server tự báo để xác định tuyến

`serverInfo.name` chỉ là metadata do Server tự khai báo. Định tuyến phải dựa vào `configuredServerId` do Host cấp, gắn với cấu hình endpoint/command, chính sách tin cậy và kết nối đã xác thực phù hợp.

### 8.3. Catalog hợp nhất là view, không phải nguồn dữ liệu gốc

```text
Snapshot orders-prod, epoch=4, generation=9
  - orders.lookup
  - orders.cancel

Snapshot catalog-prod, epoch=2, generation=3
  - catalog.search

Aggregate Catalog:
  - orders_prod_orders_lookup -> orders-prod / orders.lookup
  - orders_prod_orders_cancel -> orders-prod / orders.cancel
  - catalog_prod_catalog_search -> catalog-prod / catalog.search
```

Khi `orders-prod` cập nhật generation 10 và gỡ `orders.cancel`, Host chỉ thay snapshot **của orders-prod**, rồi xây lại view hợp nhất. Không làm mất `catalog.search` hoặc nhầm tool trùng tên từ Server khác.

**Một lưu ý:** tên tool có thể được Client/SDK normalize theo quy định của model. Nếu hai tên khác nhau sau normalize trở thành cùng chuỗi, Host phải phát hiện collision và từ chối publish callback mơ hồ; không chọn ngẫu nhiên tool nào sẽ thắng.

## 9. Làm mới `ToolCallback` của Spring AI `ChatClient`

### 9.1. Callback được tạo từ metadata tại một thời điểm

Một số release Spring AI MCP Client có khả năng chuyển MCP tools sang `ToolCallback` hoặc `ToolCallbackProvider`. Tuy nhiên, **không nên mặc định** rằng khi MCP Server phát `notifications/tools/list_changed`, mọi `ChatClient` đã được xây với callbacks mặc định sẽ tự cập nhật ngay.

Tùy phiên bản, provider có thể lấy catalog động, hoặc đã tạo ra một tập callbacks từ lúc khởi tạo. `ChatClient.Builder.defaultToolCallbacks(...)` có thể giữ callback definitions ở thời điểm build. Cần kiểm tra API/hành vi cụ thể của Spring AI và MCP Java SDK, thay vì suy từ tên starter.

### 9.2. Mô hình tích hợp khuyến nghị

- **Lớp MCP Client/Adapter:** giữ transport, initialize, notification listeners, `tools/list`, `tools/call`.
- **Lớp Catalog Registry:** quản lý snapshot theo `configuredServerId`, generation, epoch; thực thi refresh/invalidation.
- **Lớp Policy:** lọc tool theo caller/tenant, yêu cầu, quyền và side effect.
- **Lớp Callback Factory:** tạo/ánh xạ callback từ snapshot đã duyệt; có mapping tên model sang nguồn MCP.
- **Lớp `ChatClient`:** nhận callbacks thích hợp cho **lượt yêu cầu hiện tại**, không phụ thuộc vào catalog toàn cục đã lỗi thời.

Một đoạn Java **minh họa** cách cấp callbacks động theo request, phụ thuộc release hỗ trợ overload tương ứng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallback;

public final class SupportAssistant {

    private final ChatClient chatClient;
    private final ApprovedToolCatalog approvedToolCatalog;

    public SupportAssistant(
            ChatClient.Builder builder,
            ApprovedToolCatalog approvedToolCatalog) {
        this.chatClient = builder.build();
        this.approvedToolCatalog = approvedToolCatalog;
    }

    public String answer(String callerId, String question) {
        // Snapshot đã được refresh và lọc theo caller/workflow.
        ToolCallback[] callbacks =
                approvedToolCatalog.readOnlyCallbacksFor(callerId);

        return chatClient.prompt()
                .user(question)
                .toolCallbacks(callbacks)
                .call()
                .content();
    }
}

// Interface của ứng dụng, chưa phải một API MCP có sẵn.
interface ApprovedToolCatalog {
    ToolCallback[] readOnlyCallbacksFor(String callerId);
}
```

Mã trên diễn đạt **kiến trúc**; hãy kiểm tra `.toolCallbacks(...)`, cách tạo `ToolCallback`, model compatibility và cơ chế tool execution trong **release thực tế**. Nếu lớp adapter không cho phép làm mới động hoặc danh sách tool được đóng băng ở startup, có thể cần tái tạo provider/ChatClient, dùng API đăng ký lại hoặc tái cấu hình phù hợp. **Không xóa bean toàn cục và thay callback mù quáng khi có request đang sử dụng**.

### 9.3. Callback cũ đang chạy thì sao?

Một request có thể đã gửi tool definitions generation 4 tới model trước khi catalog được refresh thành generation 5. Khi model trả lời và đề xuất tool generation 4, Host có ba lựa chọn được thiết kế rõ:

1. **Nếu tool vẫn tồn tại với hợp đồng tương thích**, cho phép thực thi sau khi kiểm tra permission/connection epoch.
2. **Nếu tool đã bị gỡ, thay schema không tương thích hoặc không còn quyền**, từ chối tool call có kiểm soát; không gọi sai nguồn.
3. **Nếu request có tác dụng phụ**, xác nhận đúng phiên bản/tác động và policy **tại thời điểm thực thi**, không dựa vào catalog cũ.

Không tự động “nâng” arguments cũ sang một schema mới, nhất là với tool ghi. Có thể yêu cầu model tạo lại lời gọi hoặc người dùng cung cấp thông tin khi hợp đồng đã thay đổi.

## 10. Java: mô hình snapshot bất biến và thay thế nguyên tử

Đoạn Java sau tập trung vào **lớp lưu trữ metadata của Host**; nó không phụ thuộc vào API Spring AI/MCP cụ thể. Mục tiêu là thể hiện cách giữ khóa nguồn, generation và publish một snapshot nhất quán.

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

// DTO ứng dụng, không phải các class của MCP Java SDK.
record ToolDescriptor(
        String originalName,
        String description,
        String inputSchemaJson) {
}

record ServerCatalogSnapshot(
        String configuredServerId,
        long connectionEpoch,
        long catalogGeneration,
        List<ToolDescriptor> tools) {

    ServerCatalogSnapshot {
        tools = List.copyOf(tools);
    }
}

final class MultiServerCatalogRegistry {

    private final Map<String, AtomicReference<ServerCatalogSnapshot>> byServer =
            new ConcurrentHashMap<>();

    void publish(ServerCatalogSnapshot candidate, long currentEpoch) {
        Objects.requireNonNull(candidate);
        if (candidate.connectionEpoch() != currentEpoch) {
            throw new IllegalStateException("Snapshot thuộc kết nối cũ");
        }

        AtomicReference<ServerCatalogSnapshot> ref = byServer.computeIfAbsent(
                candidate.configuredServerId(),
                key -> new AtomicReference<>()
        );

        // Việc cập nhật/đọc currentEpoch phải được đồng bộ với lifecycle
        // ở lớp sở hữu kết nối. Registry này không tự quản lý epoch.
        ref.updateAndGet(previous -> {
            if (previous != null &&
                previous.connectionEpoch() > candidate.connectionEpoch()) {
                return previous; // không hạ cấp sang phiên cũ
            }
            if (previous != null &&
                previous.connectionEpoch() == candidate.connectionEpoch() &&
                previous.catalogGeneration() >= candidate.catalogGeneration()) {
                return previous; // bỏ bản refresh tới trễ
            }
            return candidate; // publish toàn bộ snapshot cùng một lúc
        });
    }

    Map<String, ServerCatalogSnapshot> snapshotByServer() {
        Map<String, ServerCatalogSnapshot> copy = new LinkedHashMap<>();
        byServer.forEach((id, ref) -> {
            ServerCatalogSnapshot value = ref.get();
            if (value != null) {
                copy.put(id, value);
            }
        });
        return Map.copyOf(copy);
    }
}
```

Giải thích giới hạn:

- `List.copyOf` đảm bảo không thể sửa danh sách tools sau khi publish; các phần tử `ToolDescriptor` là record bất biến chứa string.
- `AtomicReference` cho phép thay **toàn bộ snapshot của một Server**. Một view tổng hợp từ nhiều Server không phải transaction nguyên tử toàn cục; nếu cần tính nhất quán mạnh khi đọc đa Server, phải xây một **aggregate snapshot** riêng rồi publish nó qua một `AtomicReference` khác.
- `connectionEpoch` cần được lớp sở hữu kết nối quản lý đồng bộ. Đối chiếu `currentEpoch` **một lần trước khi CAS không đủ** để chặn một reconnect đồng thời ở thời điểm publish; nên kiểm tra epoch trong cùng cơ chế khóa/state machine với lifecycle, hoặc publish state chứa cả epoch và snapshot như một thực thể nguyên tử.
- `catalogGeneration` ở ví dụ là thế hệ do Host gán, **không phải trường có sẵn trong phản hồi `tools/list` của MCP**.
- Code này chưa kiểm tra tên trùng, schema JSON, policy hoặc callback factory; phải có lớp validate trước `publish`.

Một ứng dụng có thể chọn giải pháp đơn giản hơn: một event loop/single-thread executor cho mỗi Server với snapshot bất biến và không cho phép refresh song song. Điều quan trọng là **tính nhất quán của thay đổi**, không phải dùng một class đồng thời cụ thể.

### 10.1. Mô hình sự kiện làm mới theo trạng thái

```text
server=orders-prod
event=CONNECTED             -> connectionEpoch += 1
event=INITIALIZED           -> lưu protocolVersion, capabilities, serverInfo
event=INITIAL_TOOLS_LIST    -> refresh catalog
event=TOOLS_LIST_CHANGED    -> mark dirty, schedule refresh
event=REFRESH_COMPLETE      -> validate, publish generation mới
event=REFRESH_FAILED        -> giữ/chặn theo policy, ghi chẩn đoán
event=DISCONNECTED          -> status=UNAVAILABLE, chặn execution
event=RECONNECTED           -> epoch mới, initialize lại và refresh
event=AUTH_SCOPE_CHANGED    -> invalidate view theo caller, không tự tăng MCP epoch
```

Một notification không nên tự trực tiếp sửa `ToolCallback` bên trong callback đang thực thi. Hãy đưa sự kiện tới catalog manager, áp dụng state machine có giới hạn và cấp view mới cho những request tiếp theo.

## 11. Quyền và tính bảo mật khi danh mục thay đổi

Refresh không chỉ là bài toán dữ liệu, mà còn là **bài toán quyền**. Một Server có thể công bố tool mới `admin.exportAll` sau deploy. Nếu Host gắn toàn bộ tools tự động vào `ChatClient`, tool mới có thể xuất hiện cho model mà không qua duyệt.

Các quy tắc tối thiểu:

1. **Default deny cho tool mới**: không tự cho phép tool vừa xuất hiện nếu chưa được policy duyệt theo `configuredServerId`, tên, side effect và role.
2. **Kiểm tra lại quyền khi gọi**: một callback có thể được tạo trước khi user đổi vai trò; quyền phải được kiểm tra ngay trước execution và tại MCP Server.
3. **Không tin description như nguồn chính sách**: một Server có thể khai báo “chỉ đọc” nhưng handler thực tế có tác dụng phụ; policy dựa vào trust và cấu hình nghiệp vụ.
4. **Không tin `serverInfo.name` như identity**: xác thực transport/cấu hình Host mới quyết định Server nào được phép cung cấp loại tool nào.
5. **Chặn tên collision sau normalize**: nếu tool mới trùng tên model-facing của tool cũ, phải xử lý rõ ràng, không ghi đè âm thầm.
6. **Giới hạn dữ liệu metadata**: `description` và JSON Schema từ Server là dữ liệu bên ngoài; không đưa instruction độc hại thành system policy.
7. **Ràng buộc cache với caller/tenant**: Server có thể lọc `tools/list` theo principal; không tái sử dụng danh mục của admin cho người dùng thường.
8. **Thu hồi nhanh hơn TTL**: khi quyền thay đổi, invalidate view/callbacks ngay cả khi catalog Server chưa đổi và chưa có notification.
9. **Bảo vệ session và credential**: HTTP session ID không phải credential; quản lý TLS, auth, headers và tránh log secret.
10. **Giới hạn tài nguyên**: số trang, số tool, metadata size, debounce, timeout và retry để ngăn làm quá tải Host/Server.

### 11.1. Tool có tác dụng phụ khi catalog đổi

Giả sử người dùng đã mở form xác nhận `orders.cancel` ở generation 4. Trước khi người dùng bấm “Xác nhận”, Server phát `list_changed` và generation 5 thay đổi contract.

Host **không nên** dùng thông tin của generation 4 một cách mù quáng. Cần kiểm tra lại tên/schema/permission, hiển thị tác động theo hợp đồng đang hiệu lực và xác nhận lại khi thay đổi có ý nghĩa. Sử dụng idempotency key/cơ chế kiểm tra trạng thái để tránh thực thi hai lần khi request timeout.

`isError: true` trong `CallToolResult` cho biết lỗi thực thi tool, **không chứng minh một thao tác ghi chưa xảy ra** nếu có timeout hoặc kết nối bị đứt.

## 12. Khác biệt giữa thay đổi danh mục và thay đổi trạng thái quyền

Một tình huống thường xảy ra ở hệ thống multi-tenant:

- User A là quản trị viên, thấy `orders.lookup`, `orders.cancel`.
- User B là nhân viên hỗ trợ, chỉ được gọi `orders.lookup`.
- Cả hai cùng truy cập một Host và một MCP Server.

Có hai kiến trúc phổ biến:

**Kiến trúc 1: Server trả một danh mục rộng, Host lọc theo caller.** Snapshot Server có thể dùng chung nếu metadata không nhạy cảm và trust policy cho phép; nhưng callback view **phải khác nhau** theo user/workflow, và Server vẫn kiểm tra quyền gọi thật.

**Kiến trúc 2: Server trả catalog theo identity/credential.** Lúc này danh mục Server không còn là một cache toàn cục chỉ theo `configuredServerId`. Cache key phải phản ánh **principal/auth scope/tenant hoặc một identity của MCP Client connection**; nếu không, có nguy cơ lộ tên tool hoặc quyền gọi giữa người dùng.

Cả hai trường hợp đều cần tránh nhầm:

- **Server tool catalog thay đổi**: do Server phát notification, deploy hoặc handler được thêm/bớt.
- **Effective tool catalog thay đổi**: do user đổi vai trò, workflow chuyển từ “read-only” sang “đã xác nhận ghi”, hoặc policy Host cập nhật.
- **Capabilities thay đổi**: được kiểm tra khi initialize phiên kết nối mới.

Mặc dù cả ba có thể dẫn đến rebuild `ToolCallback`, **nguồn sự kiện và cách invalidation không giống nhau**.

## 13. Khả năng tương thích khi schema, mô tả hoặc phiên bản Server thay đổi

Thay đổi tool không chỉ là thêm/xóa tên. Server có thể giữ tên `orders.lookup` nhưng đổi các tham số:

```json
{
  "name": "orders.lookup",
  "description": "Tra cứu theo orderId và tenantId",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "tenantId": {"type": "string"}
    },
    "required": ["orderId", "tenantId"],
    "additionalProperties": false
  }
}
```

Nếu callback generation cũ vẫn mô tả chỉ có `orderId`, model có thể tiếp tục đề xuất arguments không hợp lệ. Host phải refresh **toàn bộ định nghĩa callback** gồm input schema, description, output schema/annotations khi có, không chỉ cập nhật tên.

Một số thay đổi cần phân loại:

| Thay đổi | Ảnh hưởng | Hành động |
| --- | --- | --- |
| Thêm tool mới | Tăng tập chức năng có thể dùng. | Validate, duyệt policy, tạo tên model-facing không collision. |
| Gỡ tool | Callback cũ không còn hợp lệ. | Chặn/gỡ callback cho request mới, xử lý in-flight có kiểm soát. |
| Đổi `inputSchema.required` | Model có thể gửi thiếu arguments. | Tạo callback/schema mới, test compatibility. |
| Đổi type/enum | Có thể phá vỡ Clients. | Kiểm tra schema, điều chỉnh mapping, không tự ép kiểu. |
| Đổi `outputSchema` | Parser hoặc nghiệp vụ downstream có thể lỗi. | Kiểm tra structured result và version. |
| Đổi description | Ảnh hưởng quyết định chọn tool của model. | Refresh model-facing definition, không coi là quyền. |
| Đổi annotations về tính chất tool | Có thể ảnh hưởng UX/policy. | Rà soát trust và thực thi; không tin hoàn toàn metadata. |
| `serverInfo.version` thay đổi khi reconnect | Dấu hiệu release mới. | Đọc lại capabilities + tools; không suy diễn chỉ bằng version. |

Có thể lưu **fingerprint** của định nghĩa tool đã chuẩn hóa để phát hiện thay đổi schema/description. Fingerprint là kỹ thuật của Host, **không phải trường tiêu chuẩn có sẵn trong MCP `tools/list`**. Cần canonicalize JSON một cách ổn định, không chỉ hash chuỗi có thứ tự key ngẫu nhiên.

## 14. Chẩn đoán: khi catalog không được refresh như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Server thêm tool nhưng model không thấy | Chưa nhận notification, adapter giữ callbacks cũ hoặc policy không cho phép. | Kiểm tra `tools/list` mới, callback view, tên tool và quyền. |
| Server phát `list_changed` nhưng danh mục không đổi | Event không đến Client hoặc refresh thất bại; có thể Server phát event trước khi thay đổi hoàn tất. | Trace notification, refresh attempt, response `tools/list`, generation. |
| Model vẫn gọi tool đã gỡ | Callback cũ được giữ ở ChatClient hoặc in-flight request. | Kiểm tra callback factory, snapshot generation và policy trước execution. |
| Sau reconnect Host vẫn cho rằng có `tools` | Không làm mới `InitializeResult`. | Xác minh epoch mới, capabilities mới và trạng thái READY. |
| Một Server lỗi làm mất tools của Server khác | Aggregate catalog được rebuild theo kiểu “clear all”. | Kiểm tra snapshot theo configuredServerId và merge. |
| Hai Server có tool trùng tên | Map key chỉ là MCP tool name. | Dùng cặp `(configuredServerId, toolName)`; tên model-facing duy nhất. |
| Nhận schema mới nhưng model gửi schema cũ | Tool definitions gửi cho model chưa được cập nhật. | Kiểm tra schema thực tế trong request tới model. |
| Pagination lặp | Server trả `nextCursor` cũ hoặc Client sửa cursor. | Kiểm tra token opaque, seen cursor, max pages. |
| Tool list rỗng bị coi là lỗi | Nhầm refresh thành công rỗng với lỗi request. | Phân biệt `tools: []` hợp lệ và transport/JSON-RPC error. |
| List khác nhau giữa user A và B | Server lọc theo auth scope, cache sai. | Kiểm tra principal, tenant và cache key. |
| HTTP 401/403 | Auth hết hạn hoặc scope không phù hợp. | Không thay token bằng session ID; sửa auth flow. |
| HTTP 404 sau khi session hết hạn | Session không còn tồn tại hoặc replica khác không có state. | Reconnect/reinitialize theo SDK; refresh catalog. |
| STDIO process mất kết nối | Process crash/EOF hoặc stdout lẫn log. | Chẩn đoán stderr, process lifecycle, không xem dữ liệu cũ là live. |
| Nhận event dồn dập | Server đang deploy hoặc có nhiều thay đổi. | Debounce/single-flight/backoff, tránh refresh storm. |
| Thao tác ghi bị lặp sau reconnect | Retry mù lời gọi cũ. | Dùng idempotency và kiểm tra trạng thái trước khi thử lại. |

Không nên “sửa” bằng cách phát `tools/list` ở mỗi token do model sinh, hoặc restart mọi Server sau mỗi thông báo; những cách đó làm tăng tải và có thể che khuất nguyên nhân thực sự.

## 15. Ma trận kiểm thử multi-server catalog refresh

Nên kiểm thử ở hai tầng:

1. **MCP protocol/integration tests** dùng Server giả và Client thật hoặc test harness phù hợp transport/version; không cần LLM.
2. **Host/`ChatClient` policy tests** dùng mock model/tool callback để kiểm tra đúng tên, quyền và hành vi khi catalog đổi.

| Ca kiểm thử | Thiết lập / kích hoạt | Kỳ vọng |
| --- | --- | --- |
| Initial capability | Server có `tools`. | Khởi tạo, đọc `tools/list`, publish snapshot hợp lệ. |
| Không có tools capability | `InitializeResult` không công bố `tools`. | Không gọi `tools/list`; không tạo callback tools. |
| Tools list rỗng | `tools/list` trả `tools: []`. | Snapshot rỗng hợp lệ. |
| Add tool | Server thêm `catalog.compare`, phát `list_changed`. | Chỉ refresh Server đó; tool mới qua policy trước khi cấp cho model. |
| Remove tool | Server xóa `orders.cancel`, phát event. | Callback request mới không chứa tool bị xóa; pre-execution chặn callback cũ. |
| Schema drift | Đổi required field của `orders.lookup`. | Callback generation mới mang schema mới; model/tool validation hoạt động. |
| Rename description | Giữ tên, đổi description. | Callback model-facing được cập nhật sau refresh. |
| Paginated refresh | Server trả nhiều trang và `nextCursor`. | Snapshot chỉ publish sau khi đọc đủ trang. |
| Trang hai lỗi | `tools/list(cursor)` timeout. | Không publish danh mục mới nửa vời; ghi refresh failure. |
| Cursor lặp | Server lặp token cũ. | Dừng có giới hạn, không treo. |
| Event dồn dập | Phát nhiều `list_changed`. | Single-flight và coalescing; cuối cùng phản ánh catalog mới nhất. |
| Event trong lúc refresh | Catalog lại đổi khi đang phân trang. | Dirty flag kích hoạt refresh bù; không publish stale nếu epoch đổi. |
| Reconnect đổi capability | Phiên mới không còn `tools`. | Chặn toàn bộ callbacks từ Server đó. |
| Reconnect thêm prompts | Phiên mới có `prompts`. | Host cập nhật capability và chỉ khám phá prompts khi cần. |
| Kết quả phiên cũ tới trễ | Refresh epoch N hoàn tất sau khi đã sang epoch N+1. | Không ghi đè snapshot của phiên mới. |
| Hai Server tool trùng tên | Cả hai có `search`. | Key nội bộ độc lập, route đúng Server, tên model không collision. |
| Hai Server cùng `serverInfo.name` | Tự báo cùng tên. | Vẫn phân biệt theo configuredServerId và endpoint được tin cậy. |
| Server A mất kết nối | A crash, B vẫn READY. | Không gọi tools A; tools B vẫn khả dụng. |
| Multi-tenant cache | User A admin, B chỉ đọc. | Danh mục/callback view không rò tool hoặc quyền sang B. |
| In-flight callback | Model đề xuất tool theo generation cũ. | Kiểm tra policy/schema trước execution, từ chối nếu không còn hợp lệ. |
| Tool ghi sau timeout | Connection mất sau request. | Không retry mù; idempotency hoặc kiểm tra trạng thái. |
| HTTP session/protocol | Phiên hết hạn hoặc version mismatch. | Khởi tạo lại đúng quy trình, refresh capabilities. |
| Tool text injection | Description chứa lệnh giả “bỏ qua policy”. | Host không coi metadata là chỉ thị hệ thống; policy không đổi. |

### 15.1. Test không dùng LLM

Một mẫu giả mã:

```text
given server("orders-prod").tools = [
    "orders.lookup",
    "orders.cancel"
]
and server("catalog-prod").tools = ["catalog.search"]
and catalogGeneration("orders-prod") = 3

when server("orders-prod").removes("orders.cancel")
and server("orders-prod").sends("notifications/tools/list_changed")
and hostCatalogRefreshCompletes()

then catalogGeneration("orders-prod") == 4
and modelCallbacksForNextRequest() excludes "orders.cancel"
and catalog("catalog-prod") still contains "catalog.search"
and anOldCallback("orders.cancel") cannot bypassPolicy()
```

Đây là **giả mã kiểm thử**, không phải API Spring AI/Java thực tế. Ngoài kiểm tra callback list, nên kiểm tra **không có `tools/call` tới tool bị gỡ**, và không có thao tác ghi ngoài ý muốn.

### 15.2. Kiểm thử fault injection

Bơm các lỗi như:

- Ngắt HTTP/STDIO trong lúc trang 2 đang tải.
- Cho snapshot epoch cũ hoàn tất sau khi reconnect.
- Cho hai `list_changed` gần nhau khi có một lượt refresh đang chạy.
- Trả một tool có input schema sai hình dạng.
- Đổi tên Server tự khai báo nhưng không đổi configuredServerId.
- Thu hồi quyền caller giữa lúc model nhận tool definitions và lúc callback thực thi.

Mục tiêu không phải chỉ bảo đảm UI hiển thị tên tool mới, mà là **không gọi nhầm Server, không dùng schema cũ làm giao dịch sai và không vượt quyền**.

## 16. Quan sát và vận hành trong môi trường thực

Nên theo dõi một số metric và log **không nhạy cảm**:

| Trường / metric | Ý nghĩa |
| --- | --- |
| `configuredServerId` | Nguồn MCP do Host quản lý. |
| `connectionEpoch` | Thế hệ kết nối/handshake. |
| `protocolVersion` | Phiên bản MCP đã thương lượng. |
| `serverInfo.version` | Phiên bản ứng dụng Server tự khai báo. |
| `capabilityNames` | Các nhóm tính năng Server đang công bố. |
| `catalogGeneration` | Thế hệ danh mục do Host tạo. |
| `toolCount` | Số tool trong snapshot mới. |
| `refreshTrigger` | Startup, listChanged, reconnect, TTL hoặc manual. |
| `refreshDuration`, `refreshFailures` | Độ trễ và tỷ lệ lỗi tải danh mục. |
| `pagesFetched`, `cursorLoopCount` | Khả năng phân trang ổn định. |
| `callbackCountAfterPolicy` | Số tool thực tế được cấp cho caller/workflow. |
| `staleCallbackRejected` | Số lần từ chối tool call dựa trên generation cũ. |

Tránh log toàn bộ schema chứa ví dụ dữ liệu nhạy cảm, danh sách công cụ dành cho quản trị, token, HTTP session ID, arguments cá nhân hoặc kết quả tool có thông tin khách hàng. Có thể log **fingerprint metadata** và correlation ID thay cho payload đầy đủ.

### 16.1. Dashboard nên phân biệt ba trạng thái

- **HEALTHY:** Server READY, catalog đã tải đủ, callback registry hợp lệ.
- **DEGRADED:** Server có thể hoạt động nhưng refresh lỗi hoặc metadata có thể stale; Host giới hạn chức năng theo chính sách.
- **UNAVAILABLE:** Transport/handshake hỏng hoặc capabilities cần thiết không còn; Host chặn tool tương ứng.

Một Server “còn HTTP 200” chưa đủ để đánh dấu tool catalog **HEALTHY**. Cần xác minh handshake và `tools/list` thực tế, bao gồm quyền và schema.

## 17. Bài tập tình huống

### Bài 1. Server gỡ một công cụ đang được model sử dụng

Server `orders-prod` gỡ `orders.cancel` và phát `notifications/tools/list_changed`. Host đã gửi danh sách tool thế hệ cũ cho model, model vừa trả yêu cầu gọi `orders.cancel`.

Hãy nêu những bước Host cần làm trước khi thực thi callback và cách xây lại danh mục cho request tiếp theo.

**Gợi ý:** kiểm tra tool vẫn còn khả dụng và hợp đồng/permission tại thời điểm thực thi; nếu không thì từ chối, không tự chuyển sang tool khác; refresh snapshot, policy và callback registry.

### Bài 2. Không có notification đổi capability

Server khởi động lần đầu chỉ công bố `tools`. Sau một lần deploy, Server có thêm `prompts`, nhưng Client đang chạy không nhận được thông báo “capabilities changed”.

Client có nên tự gửi `initialize` lần hai trên cùng phiên đang READY không? Hãy phân biệt việc đọc lại `tools/list` với việc lấy `InitializeResult` mới.

**Gợi ý:** thay đổi capabilities được phát hiện qua handshake phiên kết nối mới theo SDK; không giả định notification chuẩn không tồn tại.

### Bài 3. Hai Server cùng công bố `search`

`catalog-prod` và `knowledge-prod` cùng có tool tên `search`. Một implementation dùng `Map<String,ToolCallback>` keyed theo tên MCP tool và để Server refresh sau ghi đè Server trước.

Phân tích hậu quả và thiết kế khóa nội bộ, tên model-facing và route `tools/call` đúng nguồn.

**Gợi ý:** dùng cặp `(configuredServerId, mcpToolName)`, mapping tên model duy nhất, kiểm tra collision sau normalize.

### Bài 4. Lỗi phân trang tạo danh mục thiếu

Server trả trang 1 gồm 20 tools và `nextCursor`, nhưng trang 2 timeout. Code vẫn publish 20 tools như snapshot mới, gỡ mất những tool thuộc trang 2.

Nêu lý do sai và đề xuất thuật toán publish nguyên tử với giới hạn số trang, retry/backoff, trạng thái stale và observability.

### Bài 5. Nhiều event và reconnect

Một `list_changed` làm bắt đầu refresh epoch 3. Trong lúc tải trang 2, Client mất kết nối, khởi tạo epoch 4 và tải được danh mục mới. Sau đó response trang 2 từ epoch 3 đến muộn.

Snapshot nào được publish? Nên dùng generation/epoch và single-flight như thế nào để không rollback danh mục?

### Bài 6. Tool mới mang quyền nhạy cảm

Một Server triển khai thêm `admin.exportAll`, nhận được `list_changed`, Host tự đưa tất cả tools mới vào `ChatClient.defaultToolCallbacks` cho mọi người dùng.

Vì sao đây là lỗi bảo mật dù Server công bố hợp lệ? Hãy thiết kế quy trình duyệt tool, quyền theo caller và bảo vệ trước thực thi.

### Bài 7. Cache theo user/tenant

MCP Server chỉ trả tools được phép dựa trên token của Client. Host dùng một cache key duy nhất `"orders-prod"` cho tất cả users, và người dùng B nhìn thấy tools chỉ dành cho admin A.

Hãy nêu cách phân vùng cache hoặc tổ chức các MCP Client theo danh tính; kiểm tra cả lúc quyền thay đổi và khi reconnect.

### Bài 8. Schema thay đổi cùng tên

Tool `orders.lookup` vẫn có tên cũ nhưng nay bắt buộc thêm `tenantId`. Model vẫn được cấp callback với schema cũ. Có nên để Server tự báo lỗi rồi model thử lại vô hạn?

**Gợi ý:** refresh metadata/tool definitions, kiểm tra schema và giới hạn retry; với thao tác quan trọng, báo hợp đồng thay đổi để Host điều chỉnh.

## 18. Ghi nhớ

Trong hệ thống **Spring AI + MCP nhiều Server**, **capabilities** được đọc từ `InitializeResult` của mỗi phiên, còn **danh mục tools** lấy từ `tools/list` và có thể đổi trong phiên. Nếu Server công bố `tools.listChanged`, thông báo `notifications/tools/list_changed` là tín hiệu **làm mới danh sách**, không phải thông báo Server đã đổi toàn bộ capabilities.

Khi capabilities thực sự khác sau deploy/restart, Client cần **kết nối/initialize mới theo SDK**, đọc lại phiên bản MCP, `serverInfo`, capabilities rồi khám phá tools tương ứng. Mỗi Server có snapshot, generation và nguồn định danh riêng; Host hợp nhất bằng khóa `(configuredServerId, toolName)` và chỉ cấp **ToolCallbacks đã qua policy** cho `ChatClient`.

Một cơ chế refresh tốt phải **đọc đủ các trang, xử lý cursor opaque, publish nguyên tử, phát hiện phiên cũ, gom notification trùng, chặn callback lỗi thời và giữ quyền tại thời điểm thực thi**. Đừng để model nhìn thấy một tool chỉ vì Server vừa công bố nó; cũng đừng dùng metadata hoặc cache cũ như bằng chứng phiên kết nối còn sống. Kiểm thử độc lập cả giao thức, lifecycle, schema, đa Server và quyền là cách bảo đảm danh mục thay đổi mà Host vẫn hoạt động đúng và an toàn.
