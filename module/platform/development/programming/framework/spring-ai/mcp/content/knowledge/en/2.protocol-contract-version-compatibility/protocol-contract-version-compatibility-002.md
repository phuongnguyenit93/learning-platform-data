# Khám phá server và thương lượng capabilities theo phiên bản giao thức

## 1. Bài toán: kết nối được chưa có nghĩa là sử dụng được

Trong kiến trúc **Spring AI MCP** (Model Context Protocol), một ứng dụng AI có thể truy cập **tools**, **resources** và **prompts** từ nhiều MCP Server thông qua hợp đồng giao thức thống nhất. Tuy nhiên, Host không nên giả định rằng mọi Server đều hỗ trợ cùng một bộ phương thức, transport hay phiên bản giao thức.

Ví dụ, chatbot chăm sóc khách hàng cần tra cứu đơn hàng từ một MCP Server và đọc tài liệu hỗ trợ từ một Server khác. Cả hai đều kết nối thành công, nhưng Server đơn hàng có thể chỉ công bố `tools`, còn Server tài liệu công bố `resources` và `prompts`. Thậm chí hai Server có thể triển khai các phiên bản MCP khác nhau. Nếu Host gọi `resources/read` chỉ vì đã kết nối thành công, yêu cầu có thể thất bại ngay ở tầng giao thức.

Bài học thuộc phần **Hợp đồng giao thức và tương thích phiên bản** này tập trung vào bốn câu hỏi:

1. Host tìm, cấu hình và tạo kết nối đến MCP Server như thế nào?
2. MCP Client và Server chọn phiên bản giao thức cho phiên làm việc như thế nào?
3. Có những `capabilities` nào, và làm sao xác định chính xác phương thức được hỗ trợ?
4. Spring AI chuyển thông tin khám phá đó thành công cụ cho `ChatClient`, đồng thời xử lý trường hợp phiên bản hoặc tính năng không tương thích ra sao?

**Nguyên tắc xuyên suốt:** phải xác minh **phiên bản giao thức đã thống nhất**, **capabilities đã công bố** và **quyền của người gọi** trước khi sử dụng một chức năng. Ba thông tin này có ý nghĩa khác nhau và không thay thế được nhau.

## 2. Hai lớp “khám phá Server” cần phân biệt

Từ “discovery” trong một hệ thống MCP có thể chỉ hai hoạt động:

| Lớp khám phá | Câu hỏi | Ví dụ | Ai chịu trách nhiệm? |
| --- | --- | --- | --- |
| **Tìm điểm kết nối (server discovery)** | Server nào tồn tại, chạy ở đâu và dùng transport nào? | Cấu hình command khởi chạy Server cục bộ qua `stdio`; cấu hình URL của Server từ xa qua Streamable HTTP. | Host hoặc hệ thống quản trị tích hợp. |
| **Khám phá khả năng (capability discovery)** | Sau khi kết nối, Server hỗ trợ những gì? | `initialize` trả `capabilities.tools`; Client gọi `tools/list` để lấy danh sách công cụ. | MCP Client và MCP Server. |

MCP chuẩn hóa **trao đổi thông điệp trong một phiên**; không nên suy ra rằng mọi triển khai MCP đều tự có cơ chế tìm kiếm tất cả Server trên mạng. Nguồn danh sách Server có thể là cấu hình ứng dụng, lựa chọn được quản trị cho phép, registry riêng hoặc danh sách do người dùng thiết lập. Nguồn đó chỉ giúp **chọn endpoint**; nó không thay thế bước `initialize` và khám phá khả năng thực tế.

Sơ đồ sau thể hiện luồng từ cấu hình đến sử dụng công cụ:

```mermaid
flowchart TD
    A[Host chọn cấu hình Server] --> B{Transport?}
    B -->|stdio| C[Khởi chạy tiến trình cục bộ]
    B -->|Streamable HTTP| D[Kết nối endpoint từ xa]
    C --> E[MCP Client gửi initialize]
    D --> E
    E --> F[MCP Server trả protocolVersion và capabilities]
    F --> G{Phiên bản phản hồi có được Client hỗ trợ?}
    G -->|Không| X[Dừng phiên / báo lỗi tương thích]
    G -->|Có| H[Client gửi notifications/initialized]
    H --> I[Đọc danh sách tools, resources, prompts được hỗ trợ]
    I --> J[Host đăng ký khả năng được phép sử dụng]
    J --> K[ChatClient / ứng dụng gọi chức năng phù hợp]
```

Việc kết nối với một Server không đồng nghĩa tự động tin tưởng mọi nội dung hoặc hành động mà Server công bố. Host vẫn phải áp dụng chính sách chọn Server, chọn tool và quản lý dữ liệu.

## 3. Vòng đời khởi tạo và thương lượng phiên bản

### 3.1. `initialize` là hợp đồng đầu tiên

Sau khi thiết lập transport, MCP Client gửi yêu cầu JSON-RPC `initialize`. Các trường quan trọng gồm:

- `protocolVersion`: phiên bản MCP mà Client đề xuất sử dụng;
- `capabilities`: các khả năng **phía Client** cung cấp cho Server;
- `clientInfo`: tên và phiên bản phần mềm Client, dùng để nhận diện triển khai.

Ví dụ minh họa với **phiên bản `2025-06-18`**; đây là một giá trị phiên bản cụ thể dùng trong ví dụ, không phải khẳng định đây luôn là phiên bản MCP mới nhất:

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
      "name": "spring-ai-orders-host",
      "version": "1.0.0"
    }
  }
}
```

Server trả về một `initialize` response có **phiên bản giao thức được chọn**, **capabilities của Server** và **serverInfo**:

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
        "subscribe": true,
        "listChanged": true
      },
      "prompts": {
        "listChanged": false
      }
    },
    "serverInfo": {
      "name": "orders-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

Sau khi tiếp nhận phản hồi hợp lệ và xác nhận phiên bản có thể sử dụng, Client gửi thông báo hoàn tất khởi tạo:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Lúc này phiên MCP mới sẵn sàng cho các thao tác thông thường, chẳng hạn `tools/list` và `tools/call` nếu Server đã công bố khả năng `tools`.

### 3.2. Điều gì thực sự được “thương lượng”?

MCP sử dụng trường `protocolVersion` để đi đến phiên bản giao thức của phiên làm việc:

1. Client gửi phiên bản giao thức mà nó hỗ trợ và đề xuất.
2. Nếu Server hỗ trợ phiên bản đó, Server có thể phản hồi cùng phiên bản.
3. Nếu Server không hỗ trợ phiên bản đề xuất, Server có thể phản hồi một phiên bản mà Server hỗ trợ.
4. **Client phải kiểm tra** phiên bản Server trả về. Nếu Client không hỗ trợ, phải kết thúc kết nối theo hợp đồng giao thức; không tiếp tục trao đổi như thể tương thích.

Ví dụ: Client chỉ hỗ trợ `2025-06-18`, nhưng Server chọn `2025-03-26`. Nếu Client không thực sự có khả năng xử lý `2025-03-26`, ứng dụng phải báo lỗi tương thích. Không được gắn nhãn “đã thương lượng thành công” chỉ vì Server có gửi response.

Một Client hỗ trợ nhiều phiên bản có thể chấp nhận phiên bản phản hồi nằm trong tập nó thực sự triển khai. Nếu muốn thử lại sau lỗi tương thích, cần khởi tạo kết nối/phiên hợp lệ theo quy tắc của phiên bản và transport được hỗ trợ; **không âm thầm đổi phiên bản của một phiên đang hoạt động**.

### 3.3. Ba loại phiên bản rất dễ nhầm

| Trường / phiên bản | Có ý nghĩa gì? | Tác động khi kiểm tra tương thích |
| --- | --- | --- |
| `protocolVersion` | Phiên bản hợp đồng MCP của phiên giao tiếp. | Quyết định quy tắc thông điệp, phương thức và tính năng tương ứng. |
| `clientInfo.version` / `serverInfo.version` | Phiên bản phần mềm của Client và Server. | Dùng cho nhận diện và chẩn đoán; không dùng thay cho `protocolVersion`. |
| Phiên bản **Spring AI**, MCP SDK và starter | Phiên bản thư viện chạy bên trong ứng dụng Java. | Quyết định các phiên bản giao thức, transport, capabilities và API mà ứng dụng có thể triển khai. |

Chẳng hạn Server báo `serverInfo.version: "2.3.0"` **không có nghĩa** nó sử dụng “MCP 2.3.0”. Khi điều tra sự cố, cần ghi riêng cả ba lớp thông tin.

## 4. Capabilities: lời công bố hỗ trợ, chưa phải danh sách đối tượng

`capabilities` xuất hiện ở **cả request lẫn response** của `initialize`. Hai bên công bố những khả năng mình cung cấp cho phía còn lại; không phải mọi loại capability đều xuất hiện ở cả hai phía.

### 4.1. Những capability thường gặp ở Server

| Capability phía Server | Chức năng chính | Ví dụ phương thức hoặc thông báo |
| --- | --- | --- |
| `tools` | Công bố những công cụ có thể được gọi. | `tools/list`, `tools/call`, `notifications/tools/list_changed`. |
| `resources` | Cung cấp tài nguyên có địa chỉ URI, có thể hỗ trợ subscribe. | `resources/list`, `resources/templates/list`, `resources/read`, `resources/subscribe`, các thông báo cập nhật. |
| `prompts` | Cung cấp mẫu prompt có thể tham số hóa. | `prompts/list`, `prompts/get`, `notifications/prompts/list_changed`. |
| `logging` | Cung cấp luồng thông báo log theo cơ chế MCP khi được hỗ trợ. | `logging/setLevel` và thông báo log theo phiên bản phù hợp. |
| Tính năng mở rộng / thử nghiệm | Cung cấp chức năng do triển khai và phiên bản cụ thể xác định. | Chỉ sử dụng khi hai phía hỗ trợ đúng hợp đồng liên quan. |

Với `tools`, `resources`, `prompts`, trường `listChanged` cho biết Server có thể phát **thông báo danh sách thay đổi** tương ứng. Riêng `resources.subscribe` thể hiện khả năng đăng ký theo dõi thay đổi của một resource, khác với theo dõi thay đổi **danh sách** các resource.

Một Server khai báo `"tools": {}` vẫn có thể hỗ trợ tools: đối tượng rỗng nghĩa là không bật thêm tùy chọn phụ, **không phải** danh sách tools trống. Cần gọi `tools/list` để xem các công cụ cụ thể.

### 4.2. Những capability thường gặp ở Client

| Capability phía Client | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `roots` | Cho phép Server biết các phạm vi gốc mà Client công bố, chẳng hạn những thư mục làm việc được chia sẻ. | Không mặc nhiên cho Server quyền truy cập mọi file của Host. |
| `sampling` | Trong những phiên bản hỗ trợ, Server có thể yêu cầu Client hỗ trợ một lượt tạo phản hồi từ model. | Host phải kiểm soát model, quyền và chính sách xử lý yêu cầu. |
| `elicitation` | Trong những phiên bản hỗ trợ, Server có thể yêu cầu Client thu thập thêm đầu vào từ người dùng. | Cần đối chiếu chính xác phiên bản và cách xử lý tương tác. |
| Tính năng mở rộng | Khả năng bổ sung do Client công bố. | Không mặc định tương thích giữa hai triển khai. |

**Capability không phải quyền truy cập:** một Server có `tools` không có nghĩa tất cả người dùng được gọi tất cả tools. Xác thực, phân quyền theo đối tượng, chính sách chấp thuận thao tác và giới hạn tần suất phải được xử lý độc lập.

### 4.3. Phiên bản quyết định cách diễn giải capability

Sự hiện diện của một khóa JSON chưa đủ để khẳng định hai phía hiểu giống nhau. Khi giao thức tiến hóa, một capability có thể được bổ sung, thay đổi hình dạng hoặc chỉ áp dụng ở những phiên bản nhất định.

Thay vì viết logic “nếu thấy khóa `sampling` thì luôn gọi được mọi tính năng sampling”, hãy xác định:

`Tính năng sử dụng được = phiên bản giao thức được cả hai phía hỗ trợ + capability thích hợp được công bố + triển khai thực sự hỗ trợ + chính sách cho phép`.

Cần đối chiếu đặc tả **đúng phiên bản giao thức đã thương lượng**, cùng tài liệu thư viện Spring AI/MCP SDK đang dùng. Không suy diễn rằng một tính năng của phiên bản mới sẽ hoạt động tương đương trên Server cũ.

## 5. Khám phá danh sách sau khi khởi tạo

Sau `notifications/initialized`, Client có thể bắt đầu gọi các phương thức liệt kê phù hợp với capability được công bố.

### 5.1. Khám phá tools và schema

Yêu cầu liệt kê tool:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Ví dụ phản hồi rút gọn:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Tra cứu trạng thái đơn hàng trong phạm vi người gọi được phép xem",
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
```

Client sử dụng `name`, `description` và `inputSchema` để biểu diễn tool cho Host. Với Spring AI, các tool MCP có thể được đưa vào **ToolCallback** để `ChatClient` cung cấp cho model trong vòng tool calling.

Danh sách tool là **metadata công khai ở mức giao thức**; Server vẫn phải kiểm tra quyền khi nhận yêu cầu thực thi:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "orders.lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

Một JSON Schema hợp lệ không chứng minh người dùng có quyền xem `DH-2048`. Server và lớp nghiệp vụ phải kiểm tra danh tính, phạm vi và quyền trên từng đơn hàng.

### 5.2. Khám phá resources và prompts

Nếu Server công bố `resources`, Client có thể gọi `resources/list` để lấy danh sách các resource cụ thể, dùng `resources/templates/list` để lấy mẫu URI có tham số nếu được hỗ trợ, rồi `resources/read` cho URI được phép.

Nếu Server công bố `prompts`, Client có thể gọi `prompts/list` và sau đó `prompts/get` với các đối số phù hợp để lấy nội dung prompt.

Ví dụ vai trò trong một chatbot:

| Bước | Nội dung | Vai trò ứng dụng |
| --- | --- | --- |
| `tools/list` | Danh sách công cụ tra cứu, tạo ticket. | Host chọn tool nào được đưa cho model. |
| `resources/list` | Danh sách URI tài liệu chính sách, hướng dẫn. | Host chọn tài nguyên đưa vào ngữ cảnh sau khi kiểm tra quyền. |
| `prompts/list` | Các mẫu tóm tắt đơn hàng hoặc viết phản hồi. | Host chọn mẫu phù hợp với luồng hội thoại. |

Không nên tự động đưa mọi resource hoặc prompt vào context chỉ vì Server công bố chúng: làm vậy có thể khiến dữ liệu bị lộ không cần thiết hoặc làm tăng chi phí token.

### 5.3. Pagination và danh sách thay đổi

Một Server có thể có hàng trăm tools hoặc resources. Những phương thức liệt kê có thể phân trang bằng **cursor**. Client cần tiếp tục truy vấn khi response có `nextCursor`, đồng thời xử lý lỗi hoặc giới hạn hợp lý để tránh lặp vô hạn.

Ví dụ phản hồi liệt kê rút gọn:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "tools": [
      {
        "name": "orders.lookup",
        "description": "Tra cứu đơn hàng",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": { "type": "string" }
          }
        }
      }
    ],
    "nextCursor": "page-2"
  }
}
```

Client lấy trang tiếp theo bằng tham số `cursor`:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/list",
  "params": {
    "cursor": "page-2"
  }
}
```

Khi có `"tools": {"listChanged": true}`, Server có thể thông báo danh sách tool đã đổi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
```

Thông báo này **không phải** danh sách mới: Client cần liệt kê lại và Host cần xem xét cập nhật tập `ToolCallback` tương ứng. Việc Spring AI starter có tự đồng bộ danh sách động vào một `ChatClient` đã được tạo hay không tùy phiên bản và cách ứng dụng tích hợp. Nếu Server **không** công bố `listChanged`, Host không nên dựa vào thông báo đó; có thể áp dụng chính sách làm mới khi khởi tạo lại hoặc tại điểm được kiểm soát.

Đối với resources và prompts, logic tương tự áp dụng cho `notifications/resources/list_changed` và `notifications/prompts/list_changed` khi các tính năng được hỗ trợ.

## 6. Spring AI ứng dụng các bước khám phá ra sao?

Trong hệ thống dùng Spring AI MCP, thường có hai lớp riêng:

- **MCP Client** (do MCP SDK/starter quản lý) kết nối Server, thực hiện `initialize`, khám phá metadata và gửi các yêu cầu MCP.
- **Spring AI `ChatClient`** làm việc với model. Cầu nối `ToolCallback` cho phép model sử dụng tool lấy từ MCP Server.

Một cấu hình **minh họa** cho MCP Server chạy cục bộ qua `stdio` có thể có dạng sau trong ứng dụng Host:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

Cấu hình này biểu diễn ý tưởng **chọn một MCP Server được phép kết nối rồi để client starter khởi tạo phiên**. Tên starter, property, cách khởi tạo client, hỗ trợ transport và xử lý danh sách động phụ thuộc phiên bản Spring AI thực tế. Khi triển khai cần kiểm tra tài liệu đúng release, bảo đảm file JAR tồn tại và Server thực sự chạy MCP qua `stdio`. Chương trình Server không nên in log tùy ý ra stdout vì đây là kênh dữ liệu giao thức.

Một đoạn Java ở phía Host thể hiện cách đưa các `ToolCallback` đã được cung cấp vào `ChatClient`:

```java
// Ví dụ minh họa API Spring AI có hỗ trợ ToolCallbackProvider.
// Cách tạo bean và chọn provider phụ thuộc phiên bản starter.
@Bean
ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpToolCallbacks) {

    return builder
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
}
```

Ở đây `ToolCallbackProvider` là cầu nối đến những tool đã được MCP Client khám phá và ánh xạ. Bản thân `ChatClient` không trực tiếp gửi thông điệp `initialize` hay `tools/list`; đó là việc của lớp MCP Client. Nếu ứng dụng có nhiều `ToolCallbackProvider`, cần chọn đúng provider mong muốn theo cách cấu hình bean của ứng dụng.

Đối với transport từ xa, Host thường cấu hình endpoint Streamable HTTP cùng cơ chế xác thực, timeout và chính sách kết nối phù hợp. Chuyển từ `stdio` sang HTTP không loại bỏ yêu cầu thương lượng phiên bản và kiểm tra capabilities. Những phiên bản MCP có thể quy định thêm header hoặc quản lý phiên ở tầng HTTP; phải dùng đúng cơ chế của phiên bản đã triển khai.

### 6.1. Nếu có nhiều Server?

Một Host có thể kết nối song song đến Server đơn hàng và Server tài liệu:

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant O as MCP Client: Orders
    participant SO as Orders Server
    participant K as MCP Client: Knowledge
    participant SK as Knowledge Server
    H->>O: Mở kết nối
    O->>SO: initialize
    SO-->>O: version + tools
    O-->>H: Đã khám phá orders.lookup
    H->>K: Mở kết nối
    K->>SK: initialize
    SK-->>K: version + resources, prompts
    K-->>H: Đã khám phá tài nguyên và mẫu prompt
    H->>H: Chọn khả năng hợp lệ theo từng Server
```

**Tính tương thích phải được xét trên từng kết nối/phiên Server.** Không có cơ sở để lấy capabilities hay protocolVersion của Server A rồi áp dụng cho Server B. Nếu Server B không kết nối được, ứng dụng có thể vẫn sử dụng Server A theo thiết kế; cần báo rõ chức năng nào tạm thời không khả dụng.

## 7. Ma trận tương thích: quyết định gọi hay từ chối

Ví dụ một Host có MCP Client hỗ trợ `2025-06-18` và `2025-03-26`. Các trường hợp dưới đây là tình huống thiết kế minh họa, không phải tuyên bố rằng mọi feature đều khác nhau giữa hai phiên bản đó:

| Tình huống sau kết nối | Điều cần kiểm tra | Hành vi phù hợp |
| --- | --- | --- |
| Server chọn phiên bản nằm trong tập Client hỗ trợ | Cách diễn giải hợp đồng phiên bản đó. | Hoàn tất khởi tạo và chỉ dùng tính năng tương thích. |
| Server chọn phiên bản Client không hỗ trợ | `protocolVersion` phản hồi. | Ngắt kết nối hoặc báo lỗi rõ ràng; không giả định tương thích. |
| Phiên bản hợp lệ, Server không công bố `tools` | `capabilities.tools` không có. | Không đăng ký hoặc gọi tool theo giả định. |
| Server công bố `tools: {}` | Khả năng tools có, nhưng chưa biết danh sách. | Gọi `tools/list`, xử lý phân trang; chưa suy ra có tool nào cụ thể. |
| Server có `tools`, không có `resources` | Capabilities của chính Server đó. | Dùng tools khi được phép; không gọi `resources/read` như chức năng chắc chắn tồn tại. |
| Server công bố `listChanged: true` | Khả năng nhận thông báo danh sách thay đổi. | Lắng nghe thông báo và liệt kê lại khi cần. |
| Server không công bố `listChanged` | Không có bảo đảm gửi thông báo cập nhật. | Có chính sách refresh ở thời điểm phù hợp. |
| `tools/list` có tên tool nhưng caller thiếu quyền | Xác thực và ủy quyền ở Server. | Từ chối `tools/call` theo quyền, không tiết lộ dữ liệu. |
| Có tên tool nhưng schema thay đổi sau refresh | Schema mới và compatibility với lời gọi hiện tại. | Cập nhật ánh xạ callback, kiểm tra đầu vào trước khi gọi. |

Một quy tắc kiểm tra trong Host có thể diễn đạt bằng giả mã:

```text
connect(server)
init = initialize(clientSupportedVersion, clientCapabilities)

if init.protocolVersion not in versionsSupportedByClient:
    closeConnection()
    report("Unsupported MCP protocol version")
    stop

sendInitializedNotification()

if init.serverCapabilities supports tools:
    tools = collectEveryPage("tools/list")
    allowedTools = filterByHostPolicy(tools)
    registerToolCallbacks(allowedTools)

if init.serverCapabilities supports resources:
    resources = collectEveryPage("resources/list")
    exposeOnlyApprovedResources(resources)

if init.serverCapabilities supports prompts:
    prompts = collectEveryPage("prompts/list")
    exposeOnlyApprovedPrompts(prompts)
```

Đây là logic khái niệm, **không phải API Java chạy trực tiếp**. Ngoài phần kiểm tra capability, ứng dụng thực còn phải xử lý lỗi, vòng đời phiên, timeout, xác thực và làm mới metadata.

## 8. Kiểm thử việc khám phá và thương lượng

Để kiểm chứng tính tương thích, nên sử dụng các MCP Server thử nghiệm có khả năng trả response được kiểm soát. Không cần model hoạt động hoàn chỉnh để kiểm tra riêng giai đoạn `initialize` và `tools/list`.

| Ca kiểm thử | Dữ liệu đầu vào hoặc phản hồi giả lập | Kết quả mong đợi |
| --- | --- | --- |
| Khởi tạo thành công | Server phản hồi `protocolVersion` được hỗ trợ. | Client gửi `notifications/initialized`, thực hiện khám phá theo capability. |
| Phiên bản không hỗ trợ | Server chọn phiên bản không nằm trong tập hỗ trợ. | Dừng phiên, báo phiên bản nhận được và tập hỗ trợ; không gọi tool. |
| Không công bố tools | `capabilities` thiếu `tools`. | Host không cung cấp MCP tools từ Server đó cho model. |
| Tools rỗng | Có `capabilities.tools`, `tools/list` trả `tools: []`. | Kết nối hợp lệ, danh sách tool rỗng; không báo lỗi nhầm. |
| Kết quả nhiều trang | Trang 1 có `nextCursor`, trang 2 kết thúc. | Tập hợp đầy đủ công cụ, không bỏ sót và không lặp vô hạn. |
| Danh sách tool đổi | Server công bố `listChanged`, sau đó gửi thông báo. | Client tải lại danh sách; Host cập nhật theo cơ chế của phiên bản tích hợp. |
| Schema không hợp lệ hoặc arguments sai | `tools/call` không khớp schema. | Từ chối có kiểm soát; không thực thi hành động sai. |
| Thiếu quyền nghiệp vụ | Caller yêu cầu đơn hàng không thuộc phạm vi cho phép. | Server chặn, Host không trả dữ liệu của người khác. |
| Server lỗi hoặc ngắt kết nối | Timeout, HTTP lỗi hoặc tiến trình `stdio` thoát. | Host báo trạng thái tích hợp, không tự dựng kết quả thành công. |
| Server cũ dùng transport khác | Client chỉ cấu hình transport không tương thích. | Báo lỗi ở giai đoạn kết nối; điều chỉnh cấu hình/phiên bản theo tài liệu. |

Khi điều tra lỗi, cần quan sát ít nhất: **tên kết nối Server, transport, protocolVersion đề xuất, protocolVersion nhận được, capabilities công bố, phương thức đang gọi, mã lỗi và thời điểm lỗi**. Thông tin xác thực và dữ liệu nhạy cảm phải được che khỏi log.

Phân biệt ba nhóm lỗi thường gặp:

- **Lỗi transport/khởi tạo:** không mở được tiến trình/endpoint, timeout hoặc không hoàn tất handshake.
- **Lỗi hợp đồng:** phiên bản không hỗ trợ, phương thức chưa được công bố, schema không tương thích, `method not found`.
- **Lỗi nghiệp vụ/quyền:** lời gọi đến đúng tool nhưng tham số không hợp lệ, thiếu quyền hoặc dịch vụ đích gặp sự cố. Với `tools/call`, lỗi thực thi tool có thể được biểu diễn trong kết quả có `isError: true`, thay vì luôn là lỗi JSON-RPC.

Không tự động retry các thao tác ghi khi chưa biết chúng đã thực thi hay chưa. Nếu Server cung cấp hành động có tác dụng phụ, Host cần chính sách xác nhận và idempotency phù hợp.

## 9. Bài tập tình huống

Một ứng dụng Spring AI kết nối hai MCP Server. Server **Catalog** trả `protocolVersion: "2025-06-18"` và `capabilities: {"tools": {"listChanged": true}}`. Server **Docs** trả cùng phiên bản với `capabilities: {"resources": {}, "prompts": {}}`. Cả hai kết nối qua Streamable HTTP.

Hãy lần lượt giải quyết các yêu cầu:

1. Host cần làm gì sau khi hai Server trả `initialize` thành công?
2. Có được gọi `resources/read` trên Catalog chỉ vì Docs hỗ trợ resources không?
3. `"tools": {"listChanged": true}` đã đủ để biết Catalog có công cụ `catalog.search` chưa?
4. Nếu Catalog phát `notifications/tools/list_changed`, Host cần làm gì tiếp theo?
5. Nếu Docs gửi phiên bản mà Client không hỗ trợ, Host có nên tiếp tục dùng Catalog không?
6. Nếu `catalog.search` có trong `tools/list`, người dùng có được mặc nhiên truy vấn mọi sản phẩm nội bộ không?

**Gợi ý lời giải:** (1) xác minh phiên bản được hỗ trợ, gửi `notifications/initialized`, liệt kê các đối tượng phù hợp; (2) không, capability gắn với từng Server; (3) chưa, phải gọi `tools/list`; (4) liệt kê lại rồi làm mới callback/metadata theo chính sách; (5) có thể tiếp tục dùng Catalog nếu ứng dụng thiết kế các kết nối độc lập và Catalog vẫn hợp lệ; (6) không, quyền phải được kiểm tra khi thực thi.

## 10. Ghi nhớ

Một luồng khám phá MCP chuẩn đi từ **chọn Server và transport → kết nối → `initialize` → kiểm tra `protocolVersion` → `notifications/initialized` → đọc `capabilities` → liệt kê tools/resources/prompts → áp dụng chính sách Host → sử dụng khả năng**. Trong Spring AI, MCP Client và SDK thực hiện phần giao thức; lớp tích hợp `ToolCallback` giúp `ChatClient` sử dụng công cụ. Thiết kế an toàn và tương thích cần kiểm tra riêng **phiên bản giao thức**, **khả năng mỗi Server**, **danh sách/schema thực tế** và **quyền người dùng** — kể cả khi mọi thành phần cùng được gọi là “MCP”.
