# Khởi tạo client và đọc thông tin server cùng capabilities

## 1. Vì sao MCP Client cần khởi tạo trước khi gọi công cụ?

Trong module **SPRING_AI_MCP**, Spring AI cho phép ứng dụng AI tương tác với **tools**, **resources** và **prompts** thông qua **Model Context Protocol (MCP)**. Khi xây dựng MCP Server, ta công bố những khả năng mà Server cung cấp; khi xây dựng **MCP Client**, nhiệm vụ đầu tiên không phải gọi ngay `tools/call`, mà là **thiết lập kết nối, khởi tạo giao thức và đọc hợp đồng Server đã công bố**.

Ví dụ, một Host Spring Boot dùng `ChatClient` muốn kết nối tới hai MCP Server:

- **Orders Server**: cung cấp tool `orders.lookup`, `orders.cancel` để tra cứu và xử lý đơn hàng.
- **Knowledge Server**: cung cấp resources và prompts để đọc chính sách và chuẩn bị mẫu trả lời khách hàng.

Trước khi Host hiển thị hoặc đưa một tool vào model, MCP Client cần trả lời được những câu hỏi:

1. Transport giữa Client và Server đã hoạt động chưa?
2. Client và Server đã chọn **phiên bản MCP tương thích** chưa?
3. Server tự giới thiệu tên và phiên bản ứng dụng nào?
4. Server công bố các nhóm **capabilities** nào: tools, resources, prompts, completions hay tính năng khác?
5. Những capability nào yêu cầu điều kiện bổ sung, ví dụ subscription hoặc thông báo danh sách thay đổi?
6. Khi kết nối hỏng, Host sẽ thông báo, khôi phục hoặc đóng Client như thế nào?

Một lời gọi tới method mà Server không hỗ trợ có thể thất bại dù TCP/HTTP vẫn hoạt động. Ngược lại, chỉ nhìn thấy `capabilities.tools` chưa có nghĩa đã có công cụ phù hợp để gọi: **capability là lời công bố tính năng, còn danh sách cụ thể phải được khám phá sau khi khởi tạo**.

Bài học thuộc phần **Xây dựng MCP Client và quản lý vòng đời** này tập trung vào `initialize`, `notifications/initialized`, `serverInfo`, `capabilities`, cách sử dụng chúng ở phía Spring AI và những kiểm thử tối thiểu trước khi tích hợp `ChatClient`.

## 2. MCP Host, MCP Client và MCP Server là ba vai trò khác nhau

```mermaid
flowchart LR
    U[Người dùng] --> H[Host Spring Boot / ChatClient]
    H --> C1[MCP Client - Orders]
    H --> C2[MCP Client - Knowledge]
    C1 --> T1[STDIO hoặc HTTP transport]
    C2 --> T2[STDIO hoặc HTTP transport]
    T1 --> S1[Orders MCP Server]
    T2 --> S2[Knowledge MCP Server]
    S1 --> B1[(Order Service)]
    S2 --> B2[(Knowledge Repository)]
```

| Vai trò | Làm gì? | Điều không nên nhầm |
| --- | --- | --- |
| **Host** | Ứng dụng điều phối người dùng, model, quyền gọi công cụ và ngữ cảnh hội thoại. | Host không nhất thiết là MCP Server. |
| **MCP Client** | Quản lý một kết nối/phiên MCP, khởi tạo, khám phá khả năng và gửi các phương thức MCP. | MCP Client không phải `ChatClient` giao tiếp trực tiếp với model. |
| **MCP Server** | Công bố tools/resources/prompts và xử lý các yêu cầu MCP tương ứng. | Server không tự được cấp quyền truy cập mọi dữ liệu của Host. |
| **Transport** | Vận chuyển thông điệp JSON-RPC qua STDIO hoặc HTTP. | Transport không quyết định tự động danh sách capabilities. |

Trong một Host có nhiều MCP Server, thông thường tồn tại **một quan hệ Client–Server riêng cho từng kết nối**. Không nên trộn `serverInfo`, phiên bản giao thức hoặc kết quả khám phá của Server A với Server B. Cũng không được cho rằng mọi Server dùng cùng phiên bản MCP hoặc hỗ trợ cùng loại tool.

### 2.1. Phân biệt MCP Client với Spring AI `ChatClient`

Spring AI `ChatClient` là API thuận tiện cho việc gọi model và điều phối tool calling. MCP Client làm việc với **giao thức MCP**. Một số starter Spring AI có thể tự động cấu hình MCP Clients và cung cấp các tool đã khám phá dưới dạng `ToolCallback` để sử dụng trong `ChatClient`; tên bean và cách liên kết phụ thuộc release.

Luồng đúng về mặt ý tưởng:

```text
Người dùng
    -> ChatClient / model
        -> MCP ToolCallback được Host cho phép
            -> MCP Client đã initialize
                -> tools/call tới MCP Server
                    -> Backend nghiệp vụ
```

**`ChatClient` không thực hiện thay bước kiểm tra quyền của MCP Server**. Server vẫn phải xác thực người gọi, kiểm tra arguments và áp dụng quy tắc nghiệp vụ ngay tại nơi xử lý tool.

## 3. Vòng đời khởi tạo: transport trước, handshake sau

Khởi tạo một MCP Client không chỉ là tạo đối tượng Java. Về mặt giao thức, cần có một transport hoạt động và một lần **khởi tạo MCP** thành công.

Các giai đoạn điển hình:

1. **Cấu hình transport**: chọn lệnh khởi chạy STDIO hoặc HTTP URL, credential, timeout và cách xử lý luồng.
2. **Kết nối**: với STDIO có thể là spawn process và nối stdin/stdout; với HTTP là chuẩn bị HTTP transport và endpoint.
3. **Gửi `initialize`**: Client đề xuất phiên bản giao thức, công bố khả năng của chính Client và thông tin nhận diện Client.
4. **Đọc `InitializeResult`**: Server trả phiên bản MCP được chọn, `serverInfo`, `capabilities` và metadata tùy chọn.
5. **Kiểm tra tương thích**: chỉ tiếp tục nếu phiên bản Server chọn được Client thực sự hỗ trợ và hợp đồng transport hợp lệ.
6. **Gửi `notifications/initialized`**: đánh dấu phía Client đã hoàn tất quá trình khởi tạo theo trình tự MCP.
7. **Khám phá chức năng**: chỉ gọi `tools/list`, `resources/list`, `prompts/list`... khi Server công bố khả năng tương ứng.
8. **Sử dụng trong ứng dụng**: cung cấp các chức năng đã xác minh cho Host/`ChatClient`, giám sát lỗi và đóng kết nối đúng vòng đời.

```mermaid
sequenceDiagram
    autonumber
    participant H as Spring AI Host
    participant C as MCP Client
    participant T as Transport
    participant S as MCP Server
    H->>C: Tạo Client theo cấu hình
    C->>T: Mở STDIO hoặc HTTP transport
    T-->>C: Sẵn sàng trao đổi
    C->>S: initialize (protocolVersion + clientInfo + capabilities)
    S-->>C: InitializeResult (version + serverInfo + capabilities)
    C->>C: Kiểm tra version và metadata
    alt Tương thích
        C->>S: notifications/initialized
        C-->>H: READY, metadata/capabilities
        H->>C: Yêu cầu tools/list nếu có tools
        C->>S: tools/list
        S-->>C: Danh sách tools thực tế
    else Không tương thích
        C-->>H: Khởi tạo thất bại
        C->>T: Đóng / cleanup theo SDK
    end
```

**Gọi `initialize` nhiều lần trên cùng một kết nối không phải cách làm mới danh sách tool.** Khi Server hỗ trợ thông báo thay đổi danh sách, Client nên áp dụng cơ chế thông báo/refresh phù hợp. Nếu cần tạo phiên mới sau lỗi, hãy dùng API kết nối hoặc tái khởi tạo mà MCP SDK hỗ trợ, không tự phát lại các thông điệp trái trạng thái.

## 4. Đọc và hiểu yêu cầu JSON-RPC `initialize`

Một yêu cầu minh họa:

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

Đây là **ví dụ cho một phiên bản MCP cụ thể**, không khẳng định `2025-06-18` là phiên bản mới nhất. Client thật phải dùng phiên bản và bộ trường mà SDK đang sử dụng hỗ trợ.

Các trường chính:

| Trường | Ý nghĩa | Cần chú ý |
| --- | --- | --- |
| `jsonrpc` | Giá trị `"2.0"` nhận diện giao thức đóng gói JSON-RPC. | **Không phải** phiên bản MCP. |
| `id` | Ghép phản hồi với request đã gửi. | Phản hồi `initialize` dùng lại cùng ID. |
| `method` | `initialize`. | Phân biệt với `notifications/initialized` là một notification. |
| `params.protocolVersion` | Phiên bản MCP Client đề xuất. | Cần kiểm tra phiên bản Server trả về. |
| `params.capabilities` | Những khả năng **Client** có thể cung cấp. | Không phải capabilities của Server. |
| `params.clientInfo` | Tên và phiên bản **ứng dụng Client**. | Không phải tên/phiên bản của model hay Server. |

Trong ví dụ, `roots.listChanged` là khả năng của **Client**, có ý nghĩa khi Client cung cấp danh sách roots cho Server theo giao thức/SDK. Nếu ứng dụng không thực hiện roots, **không nên quảng bá khả năng này chỉ vì ví dụ có nó**. Một Client tối giản có thể dùng `capabilities: {}` khi không hỗ trợ các tính năng Client-side đặc biệt.

### 4.1. Client capabilities không giống Server capabilities

Đây là lỗi suy luận thường gặp: nhìn thấy `capabilities` trong request `initialize` rồi cho rằng Server đã có `tools` hoặc `resources`. Thực tế:

- `initialize.params.capabilities` mô tả phía **Client**.
- `initialize.result.capabilities` mô tả phía **Server**.
- Các tính năng server-to-client như sampling, elicitation hoặc roots đòi hỏi **Client** có triển khai tương ứng và phải được kiểm tra khả năng của đúng phiên bản.
- Một Server không được mặc định Client có thể xử lý mọi yêu cầu tương tác ngược chỉ vì Host có một LLM.

Không gửi `sampling` hoặc `elicitation` vào request chỉ để “bật đủ tính năng” nếu Host không có handler, quy trình đồng ý của người dùng hoặc cơ chế bảo mật phù hợp.

## 5. Đọc `InitializeResult`: serverInfo và capabilities

Một phản hồi Server điển hình:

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
      },
      "completions": {}
    },
    "serverInfo": {
      "name": "orders-knowledge-server",
      "version": "2.3.0"
    },
    "instructions": "Chỉ sử dụng dữ liệu mà người gọi có quyền truy cập."
  }
}
```

Các trường `serverInfo` và `capabilities` là trọng tâm của bài. `instructions` có thể xuất hiện tùy phiên bản và cấu hình, nhưng **không phải chỉ thị hệ thống có quyền cao hơn chính sách Host**. Một MCP Server bên ngoài không được dùng nội dung `instructions` để yêu cầu Host bỏ qua xác thực, gửi secret hay tự bật tool.

### 5.1. `serverInfo.name` và `serverInfo.version`

| Giá trị | Giải thích | Ứng dụng thường dùng |
| --- | --- | --- |
| `serverInfo.name` | Tên mà ứng dụng MCP Server tự công bố. | Logging, chẩn đoán, hiển thị nguồn tool. |
| `serverInfo.version` | Phiên bản phần mềm/ứng dụng Server. | Theo dõi release, quan sát thay đổi. |
| `result.protocolVersion` | Phiên bản **MCP** đã chọn trong handshake. | Xác minh Client có thể tiếp tục theo giao thức. |
| Endpoint hoặc cấu hình kết nối | Địa chỉ/lệnh Host đã cấu hình để tới Server. | Xác định đích mà Host **tin cậy và cho phép** sử dụng. |

**Không dùng tên tự công bố làm bằng chứng danh tính an toàn.** Bất kỳ Server nào bạn kết nối tới đều có thể tự trả `serverInfo.name: "trusted-orders"`. Danh tính của kết nối phải dựa vào endpoint được quản lý, TLS, token, trust policy hoặc quyền chạy tiến trình STDIO. `serverInfo` chỉ là metadata mà Server tự giới thiệu.

`serverInfo.version` cũng không thay thế cơ chế quản lý tương thích SDK. Một Server ứng dụng `2.3.0` vẫn có thể dùng một protocol version MCP khác với Client; **hai loại version này độc lập**.

### 5.2. Bảng diễn giải Server capabilities

| Capability | Server tuyên bố điều gì? | Bước kiểm tra tiếp theo |
| --- | --- | --- |
| `tools` | Hỗ trợ nhóm phương thức công cụ. | Gọi `tools/list` để khám phá tên, mô tả, `inputSchema`; sau đó mới `tools/call`. |
| `tools.listChanged` | Có thể thông báo danh sách công cụ đã thay đổi. | Lắng nghe `notifications/tools/list_changed` khi SDK hỗ trợ và refresh. |
| `resources` | Có khả năng cung cấp MCP resources. | Gọi `resources/list`, `resources/templates/list` khi hỗ trợ; đọc URI bằng `resources/read`. |
| `resources.subscribe` | Có thể hỗ trợ đăng ký theo dõi thay đổi resource. | Chỉ dùng `resources/subscribe` nếu chế độ transport/SDK và quyền cho phép. |
| `resources.listChanged` | Có thể thông báo danh sách resources thay đổi. | Refresh danh mục khi nhận `notifications/resources/list_changed`. |
| `prompts` | Có thể công bố prompt templates. | Gọi `prompts/list`, sau đó `prompts/get` với tham số hợp lệ. |
| `prompts.listChanged` | Có thể thông báo danh mục prompts thay đổi. | Refresh danh sách prompts theo thông báo/SDK. |
| `completions` | Có thể gợi ý giá trị tham số khi phiên bản hỗ trợ. | Dùng `completion/complete` theo ref và argument hợp lệ. |
| `logging` | Có thể hỗ trợ các tính năng logging theo giao thức. | Kiểm tra phương thức, mức log và cơ chế thông báo mà SDK hỗ trợ. |
| `experimental` | Khai báo khả năng mở rộng thử nghiệm theo namespace. | Chỉ sử dụng khi Client hiểu hợp đồng mở rộng cụ thể. |

Các capability **không phải là quyền truy cập**. Server công bố `tools` không có nghĩa mọi người đều được gọi `orders.cancel`. Server vẫn phải kiểm tra quyền trên từng lời gọi, còn Host chỉ đưa những công cụ đã được cho phép vào ngữ cảnh model.

**Không có capability cũng là thông tin hữu ích.** Nếu Server không công bố `prompts`, Host có thể ẩn chức năng “Chọn MCP Prompt” mà không cần liên tục gọi `prompts/list` rồi chờ lỗi.

### 5.3. `listChanged` không có nghĩa “danh sách thay đổi ngay”

Ví dụ `tools: {"listChanged": true}` chỉ nói rằng Server **có hỗ trợ cơ chế thông báo** khi danh sách công cụ thay đổi, không có nghĩa danh sách đã thay đổi tại thời điểm `initialize`. Client vẫn cần gọi `tools/list` để lấy danh mục ban đầu.

Tương tự, `resources.subscribe: true` không tự tạo subscription cho mọi resource. Client phải gửi yêu cầu đăng ký phù hợp (khi transport/SDK hỗ trợ), quản lý thời gian sống và có quyền đọc URI tương ứng.

## 6. Thương lượng protocol version: chấp nhận hay dừng?

Vì MCP có các bản đặc tả theo ngày, Client và Server có thể hỗ trợ các tập phiên bản khác nhau. Client đề xuất một phiên bản trong request; Server chọn phiên bản trong response. **Client phải xác minh có thể hoạt động đúng với phiên bản được trả về**.

Ví dụ quyết định:

| Client đề xuất | Server phản hồi | Phiên bản Client thật sự hỗ trợ | Kết quả |
| --- | --- | --- | --- |
| `2025-06-18` | `2025-06-18` | `2025-06-18`, `2025-03-26` | Có thể tiếp tục. |
| `2025-06-18` | `2025-03-26` | `2025-06-18`, `2025-03-26` | Có thể tiếp tục với hợp đồng `2025-03-26`. |
| `2025-06-18` | `2025-03-26` | Chỉ `2025-06-18` | Không tương thích: dừng khởi tạo. |
| `2025-06-18` | `unknown-version` | Không hỗ trợ phiên bản đó | Dừng, báo lỗi hợp đồng. |
| Không phản hồi / thông điệp hỏng | — | Bất kỳ | Lỗi transport/handshake, chưa vào trạng thái sẵn sàng. |

Với **Streamable HTTP**, những phiên bản đặc tả có yêu cầu header `MCP-Protocol-Version` ở request sau khởi tạo thì Client SDK phải gửi **phiên bản đã thương lượng**. Nếu Server cấp `Mcp-Session-Id`, Client cũng cần quản lý header session theo hợp đồng. Không tự lấy `serverInfo.version` làm `MCP-Protocol-Version`.

Với **STDIO**, không có HTTP header; các bước tương thích diễn ra qua thông điệp JSON-RPC trên stdin/stdout. Transport khác nhau nhưng ý nghĩa của `initialize`, `serverInfo` và `capabilities` vẫn thuộc hợp đồng MCP.

Không nên “sửa” một mismatch bằng cách hard-code một chuỗi version chưa được SDK hỗ trợ; hãy xác minh phiên bản Spring AI, MCP Java SDK, transport và Server thật.

## 7. Hoàn tất bằng `notifications/initialized`

Sau khi kiểm tra `InitializeResult`, Client gửi một **notification**:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Notification không có trường `id`, vì nó không phải request cần ghép phản hồi JSON-RPC thông thường.

Điểm cần nhớ:

- Không gửi notification này **trước** khi Client đã chấp nhận `InitializeResult`.
- Không tự thêm `id` như một request bình thường.
- Không coi việc nhận `InitializeResult` là đã có ngay danh sách tool/resource.
- Trên Streamable HTTP, notification có quy tắc HTTP response riêng; ví dụ Server có thể phản hồi `202 Accepted` body rỗng theo phiên bản.
- Nếu SDK đã thực hiện handshake tự động, **không phát thêm một `notifications/initialized` thủ công** không có lý do.

Một Host có thể coi MCP Client **READY** sau khi SDK hoàn tất handshake thành công. Nếu Server có policy riêng yêu cầu xác thực ở request tiếp theo, trạng thái READY không thay thế việc kiểm tra quyền.

## 8. Spring AI MCP Client: cấu hình STDIO và HTTP

### 8.1. Chọn starter phù hợp

Trong các release Spring AI có tổ chức MCP Client starter như nhóm 1.x:

```xml
<!-- MCP Client cho những transport/release phù hợp, ví dụ STDIO -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Đối với ứng dụng HTTP/reactive, có các release cung cấp:

```xml
<!-- Kiểm tra transport mà release này hỗ trợ -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client-webflux</artifactId>
</dependency>
```

Phải dùng BOM Spring AI tương thích Spring Boot và xác minh **phiên bản MCP Java SDK thực tế**. Tên starter chỉ gợi ý cấu hình runtime, **không tự chứng minh mọi transport (Streamable HTTP, SSE đời cũ, STDIO) và tính năng đều sẵn có**.

### 8.2. Ví dụ Host kết nối STDIO Server

Một mẫu cấu hình `application.yml` cho Client trong những release hỗ trợ nhóm property STDIO tương ứng:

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

Với STDIO, Host khởi chạy tiến trình Server theo executable và danh sách arguments riêng. Cần cấp biến môi trường, CWD và quyền chạy theo nhu cầu, giữ **stdout của Server chỉ dành cho MCP** và chuyển log sang stderr. Một banner hoặc `System.out.println` xuất hiện trên stdout có thể khiến quá trình `initialize` thất bại trước khi đọc `serverInfo`.

Đường dẫn trên là ví dụ, không phải đường dẫn có sẵn ở mọi máy. Không đặt `command: "java -jar ..."` như một lệnh shell tùy ý nếu SDK mong đợi executable riêng và `args` riêng.

### 8.3. Ví dụ cấu hình HTTP

Một số release Spring AI hỗ trợ khai báo kết nối Streamable HTTP theo nhóm property dành riêng cho transport; ví dụ **cấu hình minh họa cần đối chiếu tài liệu release**:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            knowledge:
              url: "https://mcp.example.internal/mcp"
```

Tên chính xác của property, cách cấp auth/header, timeout, web stack và URL endpoint có thể khác theo release. **Không tự đoán rằng chỉ cần YAML này là mọi phiên bản Spring AI đều khởi chạy được**. Khi SDK chỉ hỗ trợ SSE đời cũ, phải dùng cấu hình transport tương ứng hoặc nâng cấp có kiểm soát, không giả vờ dùng Streamable HTTP.

Với HTTP, cần kiểm tra HTTPS, chứng chỉ, auth, header, chuyển tiếp qua reverse proxy và session ID nếu Server cấp. Một HTTP `200 OK` tại endpoint không tự chứng minh MCP handshake đã hoàn tất.

### 8.4. SYNC/ASYNC khác với stateful/stateless

Spring AI và MCP Java SDK có thể có chế độ **sync** hoặc **async** để biểu diễn cách Client gọi API, bên cạnh chế độ **stateful/stateless** của Server/HTTP transport.

| Trục | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Transport | STDIO hoặc Streamable HTTP | Đường vận chuyển JSON-RPC. |
| Client execution | Sync/async | Cách API Client chờ/nhận kết quả. |
| Server session | Stateful/stateless | Có duy trì trạng thái phiên trên Server hay không. |
| Protocol version | `2025-06-18` | Tập quy tắc MCP hai phía đã thương lượng. |
| Capabilities | tools/resources/prompts/... | Nhóm chức năng Server đã công bố. |

Đổi Client từ sync sang async **không tự biến Server thành stateless**, không tự cấp các capability chưa có, và không thay quy tắc handshake.

## 9. Đọc serverInfo và capabilities trong ứng dụng Java

### 9.1. Ưu tiên API SDK theo phiên bản

Khi dùng Spring AI starter, Client có thể được tạo và khởi tạo qua cơ chế autoconfiguration. Khi dùng MCP Java SDK trực tiếp, thường có các bước tạo transport, xây dựng Client, gọi `initialize()` (hoặc API bất đồng bộ tương ứng), rồi đọc metadata/capabilities thông qua **đối tượng kết quả khởi tạo hoặc accessor được release hỗ trợ**.

Các API cụ thể như `getServerInfo()`, `getServerCapabilities()`, `getInitializeResult()` hay cách truy cập chúng **có thể khác nhau theo phiên bản**. Thay vì tự cam kết một signature Java không chắc đúng, dưới đây là thuật toán độc lập với thư viện:

```text
transport = createTransport(config)
client = createMcpClient(transport, clientName, clientCapabilities)

try:
    initialized = client.initialize()

    protocolVersion = initialized.protocolVersion
    serverInfo = initialized.serverInfo
    capabilities = initialized.capabilities

    if not supportedProtocolVersion(protocolVersion):
        failConnection("UNSUPPORTED_MCP_VERSION")

    if serverInfo is invalid or capabilities is invalid:
        failConnection("INVALID_SERVER_INITIALIZATION")

    markReady(client)

    if capabilities.tools exists:
        availableTools = client.listTools()

    if capabilities.resources exists:
        availableResources = client.listResources()

    if capabilities.prompts exists:
        availablePrompts = client.listPrompts()

    useOnlyApprovedFeatures(
        serverInfo, protocolVersion, capabilities,
        availableTools, availableResources, availablePrompts
    )
finally:
    closeClientWhenNoLongerNeeded(client)
```

**Đây là pseudocode**, không phải code copy-paste dùng cho mọi bản Spring AI. Nếu SDK đã khởi tạo Client bên trong bean Spring, không nên gọi `initialize()` lần nữa một cách mù quáng. Hãy dùng metadata API của **Client đã ở trạng thái READY** và quản lý vòng đời theo Spring context.

### 9.2. DTO nội bộ để Host xử lý metadata có kiểu

Thay vì rải các đoạn kiểm tra `capabilities` vào nhiều controller, Host có thể tạo một snapshot bất biến của metadata sau khi Client khởi tạo thành công:

```java
import java.util.Set;

public record McpServerSnapshot(
        String configuredServerId,
        String reportedServerName,
        String reportedServerVersion,
        String negotiatedProtocolVersion,
        Set<String> supportedCapabilityNames) {

    public boolean supports(String capability) {
        return supportedCapabilityNames.contains(capability);
    }
}
```

Đây là **DTO Java của ứng dụng**, không phải kiểu do Spring AI/MCP SDK cung cấp. Adapter phải lấy dữ liệu từ kết quả khởi tạo thực tế, kiểm tra null/hợp lệ và chỉ tạo snapshot khi handshake hoàn tất.

Nếu Host có nhiều MCP Servers, `configuredServerId` nên là định danh do Host quản lý (ví dụ khóa cấu hình `orders` hoặc `knowledge`), còn `reportedServerName` là metadata Server **tự công bố**. Không dùng `reportedServerName` như khóa duy nhất hoặc căn cước tin cậy.

### 9.3. Quy tắc dựng danh mục khả năng

```text
onServerInitialized(snapshot):
    showConnectionStatus("READY")

    if snapshot.supports("tools"):
        enableToolDiscovery()

    if snapshot.supports("resources"):
        enableResourceDiscovery()

    if snapshot.supports("prompts"):
        enablePromptDiscovery()

    if snapshot.supports("completions"):
        enableArgumentSuggestions()

    doNotInferPermissionsFromCapabilities()
```

**Capability presence khác với capability value.** Ví dụ sự hiện diện của `resources` cho phép khám phá resource, còn `resources.subscribe = true` mới là một cờ cho phép dùng subscription theo phiên bản đã thương lượng. Do đó, một snapshot chỉ có tập tên capability là thuận tiện cho UI thô; với những tính năng con như `listChanged` hoặc `subscribe`, adapter cần lưu và kiểm tra **các trường chi tiết** chứ không chỉ một boolean chung.

### 9.4. Cẩn trọng với `instructions` của Server

Một số phiên bản MCP cho phép Server gửi `instructions` trong kết quả khởi tạo để hướng dẫn cách sử dụng. Host có thể đọc và hiển thị chúng, nhưng cần xem đây là **nội dung do Server cung cấp**. Không cho phép một MCP Server bên ngoài đặt ra chính sách toàn cục, yêu cầu đọc secret, bỏ qua xác thực hay tự thực thi tool chỉ dựa vào chuỗi `instructions`.

## 10. Khám phá cụ thể sau khi đã biết capabilities

### 10.1. Tools

Nếu Server trả `capabilities.tools`, MCP Client có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "tools/list",
  "params": {}
}
```

Một response có thể có `tools` và `nextCursor` nếu phân trang. Mỗi tool thường có `name`, `description` và `inputSchema`; các phiên bản có thể có `outputSchema` hoặc metadata bổ sung.

**Không suy luận số lượng tool từ capabilities:** `tools: {}` có thể đi cùng danh sách `tools: []`. Client nên xử lý danh sách rỗng mà không coi đó là lỗi khởi tạo.

Khi kết nối nhiều Server, hai Server có thể công bố tool cùng tên. Host cần chiến lược **namespace/định danh nguồn**, không chỉ ghép mọi tool vào cùng một map theo tên rồi ghi đè tool khác.

### 10.2. Resources

Nếu Server trả `capabilities.resources`, Client có thể khám phá `resources/list` và các resource templates khi được SDK hỗ trợ:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/list",
  "params": {}
}
```

Danh mục chỉ chứa **metadata URI**, không có nghĩa nội dung đã được đưa vào `ChatClient`. Client đọc bằng `resources/read` khi có quyền và cần thiết, có thể nhận text hoặc blob tùy MIME type.

Nếu phản hồi có `nextCursor`, Client tiếp tục phân trang theo cursor opaque, không tự suy luận offset. **Capability resources không tự cấp quyền đọc mọi URI**.

### 10.3. Prompts

Nếu Server công bố `capabilities.prompts`, Client có thể lấy danh mục bằng:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "prompts/list",
  "params": {}
}
```

Sau đó Client/Host chọn một prompt và gọi `prompts/get` với name/arguments phù hợp. Không tự chạy một prompt mới được khám phá như **system instruction** có quyền cao; Host phải áp dụng chính sách tin cậy và ngữ cảnh của ứng dụng.

### 10.4. Completions và các capability không bắt buộc

Nếu Server hỗ trợ `completions`, Client có thể dùng `completion/complete` để gợi ý giá trị argument. Gợi ý này **không thay thế validation** ở `prompts/get` hoặc `resources/read`.

Nếu Server không có `logging`, `completions` hoặc `resources.subscribe`, Host nên **ẩn chức năng hoặc dùng fallback được thiết kế**, thay vì thử gọi rồi tự khẳng định Server có lỗi.

## 11. Vòng đời Client trong Spring Boot

Một MCP Client dài hạn thường gắn với **vòng đời ứng dụng hoặc một nhóm phiên/kết nối do Host quản lý**. Không phải cứ người dùng gõ một câu là phải khởi chạy lại toàn bộ MCP Server STDIO hay thương lượng phiên bản mới.

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONNECTING: tạo transport
    CONNECTING --> INITIALIZING: kết nối có thể trao đổi
    CONNECTING --> FAILED: không spawn / không kết nối
    INITIALIZING --> READY: initialize hợp lệ + initialized
    INITIALIZING --> FAILED: mismatch / timeout / JSON-RPC lỗi
    READY --> READY: list, call, read
    READY --> DEGRADED: đứt kết nối / backend lỗi
    DEGRADED --> CONNECTING: chính sách reconnect có kiểm soát
    DEGRADED --> CLOSED: quyết định dừng
    FAILED --> CLOSED: dọn tài nguyên
    READY --> CLOSED: Host shutdown
    CLOSED --> [*]
```

Đây là **state machine logic của ứng dụng**, không phải tên các enum trạng thái có sẵn trong mọi MCP SDK. Một số SDK quản lý reconnect và cleanup bên trong transport; cần xem rõ semantics của release đang sử dụng.

### 11.1. Startup và sẵn sàng sử dụng

Khi Host khởi động, có hai chiến lược:

- **Eager initialization:** tạo và initialize những MCP Clients bắt buộc trong giai đoạn startup. Nếu Server quan trọng không sẵn sàng, ứng dụng có thể báo lỗi khởi động hoặc giảm readiness.
- **Lazy initialization:** chỉ kết nối khi người dùng/luồng công việc cần. Giảm chi phí startup nhưng request đầu tiên có thể chậm hoặc thất bại tại runtime.

Nếu Host có nhiều MCP Servers, nên xác định **server nào bắt buộc** và **server nào tùy chọn**. Việc một MCP Server không khởi tạo được không nhất thiết phải làm sập toàn bộ ứng dụng, nhưng không được hiển thị tính năng tool của Server đó như đang hoạt động.

### 11.2. Timeout và hủy kết nối

Cần đặt giới hạn hợp lý cho:

- Thời gian spawn/connect transport.
- Thời gian chờ `initialize`.
- Thời gian lấy `tools/list`, `resources/list`, `prompts/list`.
- Thời gian `tools/call` (có thể khác với discovery).
- Thời gian dừng hoặc cleanup process/HTTP transport.

Không tự dùng một timeout quá ngắn cho mọi tool, nhưng cũng không cho Client chờ vô hạn. Khi kết nối mất trong một tool ghi dữ liệu, cần kiểm tra **trạng thái nghiệp vụ và idempotency** trước khi retry.

### 11.3. Dọn tài nguyên khi shutdown

Với **STDIO**, SDK/Host cần đóng luồng và dừng tiến trình con đúng cách. Với **HTTP**, cần đóng những stream/kết nối/phiên đang quản lý, thực hiện session termination khi phiên bản/Server hỗ trợ và hủy subscriptions.

Nếu dùng bean do Spring AI autoconfigure, ưu tiên để **Spring context và SDK xử lý lifecycle**. Nếu tự tạo Client, cần có cơ chế close/dispose rõ ràng, tránh hai lớp cùng đóng một Client đang dùng hoặc để process con tồn tại sau khi Host đã dừng.

## 12. Quản lý lỗi khi khởi tạo và khám phá

| Triệu chứng | Tầng lỗi | Cần kiểm tra |
| --- | --- | --- |
| Không chạy được `java` hoặc JAR | Spawn/STDIO process. | `command`, `args`, PATH, quyền, JDK, CWD. |
| `initialize` trả dữ liệu không phải JSON-RPC | STDIO output bị trộn. | Banner, `System.out.println`, log stdout; phải chuyển diagnostic sang stderr. |
| Không tới được HTTP endpoint | HTTP/network. | URL, DNS, TLS, proxy, authentication, timeout. |
| HTTP 401/403 | Auth/authorization. | Token, scope, quyền; session ID không phải credential. |
| Server trả protocolVersion chưa được Client hỗ trợ | Tương thích giao thức. | Phiên bản MCP SDK, tập version Client hỗ trợ, chính sách fallback. |
| `InitializeResult` thiếu thông tin bắt buộc | Protocol/SDK. | Kiểm tra response và phần mềm Server; không đánh dấu READY. |
| `notifications/initialized` thất bại | Trình tự giao thức/transport. | SDK Client, phiên bản giao thức, HTTP response semantics. |
| `serverInfo.name` khác mong đợi | Khác cấu hình hoặc Server tự nhận diện. | Xác minh endpoint/process **đã tin cậy**; không dựa tên để xác thực. |
| Có `capabilities.tools` nhưng `tools/list` rỗng | Danh sách tool thực tế trống hoặc theo quyền. | Không coi capability là danh sách tool. |
| Không thấy `resources` hoặc `prompts` | Server không công bố khả năng hoặc SDK chưa đăng ký. | Cấu hình Server, phiên bản SDK, capability advertisement. |
| `tools/list` trả method not found | Server không triển khai/đăng ký đúng hoặc mismatch. | Capability, initialization, tên method, transport. |
| HTTP Server cấp session ID nhưng request sau trả 404 | Phiên hết hạn hoặc request tới replica không có state. | `Mcp-Session-Id`, session affinity/store, TTL, SDK. |
| Header `MCP-Protocol-Version` không hợp lệ | Phiên bản header không khớp hợp đồng. | Version đã thương lượng và gateway. |
| Reconnect rồi tool ghi bị chạy hai lần | Retry không kiểm soát. | Cơ chế idempotency và trạng thái nghiệp vụ. |

Khi lỗi thuộc **kết nối hoặc giao thức**, Client có thể chưa nhận được `CallToolResult`. Khi tool đã được gọi và thất bại ở tầng nghiệp vụ, Server có thể trả `CallToolResult` với `isError: true`. Hai loại lỗi không được trộn làm một, nếu không Host sẽ retry hoặc báo trạng thái sai.

### 12.1. Reconnect không phải cứ gọi lại mọi method

Sau khi mất HTTP session hoặc tiến trình STDIO, Client có thể cần **tạo kết nối mới và `initialize` lại** theo SDK. Khi làm vậy:

1. Bỏ trạng thái READY cũ và cập nhật trạng thái kết nối.
2. Lấy lại `serverInfo`, protocol version và capabilities.
3. Làm mới các danh sách tool/resource/prompt đã cache, vì Server có thể đã nâng cấp.
4. Khôi phục subscription chỉ khi SDK và chính sách cho phép.
5. **Không tự phát lại lời gọi ghi chưa rõ kết quả**, ví dụ đặt hàng hoặc gửi email.

Nếu Server không thể kết nối lại, Host nên hiển thị tính năng liên quan là tạm không sẵn sàng thay vì đưa tools cũ cho model mà không có thực thi tương ứng.

## 13. Bảo mật khi đọc Server metadata

Một MCP Server có thể tự khai báo những khả năng và hướng dẫn của nó, nhưng Host phải quyết định **độ tin cậy và quyền sử dụng**. Các nguyên tắc quan trọng:

1. **Xác minh đích kết nối:** với HTTP kiểm tra TLS, hostname, auth và cấu hình proxy; với STDIO chỉ chạy executable đã được quản trị cho phép.
2. **Không tin `serverInfo.name` như identity:** Server tự chọn tên; dùng định danh do Host quản lý và cơ chế xác thực transport.
3. **Không nâng quyền từ capabilities:** capability `tools` không có nghĩa mọi công cụ được phép gọi; mỗi tool/service cần kiểm tra quyền.
4. **Kiểm soát `instructions` từ Server:** coi là nội dung do nguồn ngoài cung cấp, không phải chỉ thị hệ thống có quyền cao hơn chính sách Host.
5. **Giới hạn tool được đưa vào model:** chỉ công bố những công cụ phù hợp với người dùng, nhiệm vụ và môi trường; tránh tool nguy hiểm nếu không có xác nhận/ủy quyền.
6. **Bảo vệ token, session và log:** không đưa `Authorization`, session ID, credential hoặc dữ liệu người dùng vào thông điệp chẩn đoán công khai.
7. **Coi tool/resource output là dữ liệu không đáng tin:** đề phòng prompt injection, SQL/command injection và URI không được phép khi Host xử lý kết quả.
8. **Quản lý nhiều Server cẩn thận:** Server tự công bố tool trùng tên với Server nội bộ không được phép “chiếm” routing hoặc policy của tool cũ.
9. **Kiểm tra phiên bản thật:** chỉ bật tính năng Client đã triển khai được, không tự phát sinh handler sampling/elicitation giả khi Server yêu cầu.

Kết nối MCP đúng giao thức **không tương đương** một liên kết đáng tin cậy về bảo mật.

## 14. Ma trận kiểm thử khởi tạo và capabilities

Nên thử bằng MCP Client/test harness trên **đúng phiên bản Spring AI/MCP SDK và transport dự kiến** trước khi tích hợp model. Có thể kiểm thử phần lớn handshake và metadata mà không cần gọi LLM.

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| STDIO startup | Spawn Server bằng `command`/`args` thực tế. | Process chạy, stdout chỉ chứa MCP, stderr chứa log. |
| HTTP endpoint | Kết nối tới đúng MCP URL. | TLS/auth/transport thành công; chưa coi HTTP 200 là READY. |
| Initialize hợp lệ | Gửi `initialize` với version Client hỗ trợ. | Server trả `InitializeResult` đúng hình dạng. |
| Kiểm tra version | Server chọn version nằm trong tập Client hỗ trợ. | Client chấp nhận và tiếp tục. |
| Version mismatch | Server chọn version Client không triển khai. | Khởi tạo thất bại; không gọi `tools/list`. |
| Initialized notification | Gửi sau response hợp lệ. | Hoàn tất trình tự MCP; không có JSON-RPC `id` trên notification. |
| Server info | Đọc `serverInfo.name/version`. | Giá trị được hiển thị như metadata, không dùng để chứng thực. |
| Không có tools | `capabilities` không có `tools`. | Host không tự công bố công cụ từ Server. |
| Tools có nhưng list rỗng | `tools: {}`, `tools/list => []`. | Danh sách rỗng hợp lệ; không tự tạo tool. |
| Có resources | `capabilities.resources` tồn tại. | Client gọi danh mục/đọc URI được phép khi cần. |
| Có prompts | `capabilities.prompts` tồn tại. | Client khám phá `prompts/list` trước khi `prompts/get`. |
| Chỉ có tools, không completions | Không có `completions`. | Host không gọi `completion/complete`. |
| Capability cờ con | `resources.subscribe: false`. | Không đăng ký subscription. |
| Nhiều Server trùng tên | Hai Server công bố cùng `serverInfo.name`. | Host phân biệt theo configuredServerId và trust policy. |
| Mất session HTTP | Server báo session không còn tồn tại. | Client khởi tạo phiên mới theo SDK, làm mới metadata. |
| Server restart với capability mới | Sau reconnect `tools` xuất hiện/biến mất. | Host cập nhật danh sách khả dụng; không dùng cache cũ mù quáng. |
| Tool bị từ chối | Caller không có quyền dùng tool đã công bố. | Không có dữ liệu trái phép; capability không làm vượt quyền. |
| Mất phản hồi khi ghi | Ngắt transport sau thao tác có tác dụng phụ. | Không tự retry gây nhân đôi, có kiểm tra idempotency. |
| Shutdown | Đóng Host sau nhiều lượt gọi. | Client, process/stream/session được cleanup đúng thiết kế. |

### 14.1. Quan sát tối thiểu

Các trường log/metric không nhạy cảm có thể gồm `configuredServerId`, trạng thái vòng đời (CONNECTING/INITIALIZING/READY/FAILED), tên Server đã khai báo, protocol version đã thương lượng, **tập capability**, thời gian khởi tạo, số tool/resource/prompt, số lỗi khởi tạo và correlation ID.

Tránh in thẳng **token, `Mcp-Session-Id`, prompt nội bộ, resource content hoặc thông tin cá nhân**. Khi ghi metadata theo môi trường nhiều tenant, cần áp dụng chính sách phân quyền và giảm thông tin hiển thị.

## 15. Bài tập thực hành

### Bài 1. Client nhận capability nhưng chưa có tool

Server trả:

```json
{
  "protocolVersion": "2025-06-18",
  "capabilities": { "tools": {} },
  "serverInfo": {
    "name": "sample-server",
    "version": "1.0"
  }
}
```

Có được khẳng định Server đang có ít nhất một tool không? Client phải gọi method nào tiếp theo trước khi Host cho model nhìn thấy danh sách công cụ?

**Định hướng:** chưa thể khẳng định; cần hoàn tất `notifications/initialized`, sau đó gọi `tools/list` và kiểm tra danh mục thực tế.

### Bài 2. Phiên bản Server khác phiên bản Client đề xuất

Client đề xuất `2025-06-18`, Server chọn `2025-03-26`. Client hiện chỉ hỗ trợ `2025-06-18`.

Server đã trả HTTP 200, vậy Client có được coi là READY không? Tại sao không nên tự set `MCP-Protocol-Version: 2025-06-18` để “ép” Server đồng ý?

**Định hướng:** không; Client phải chấp nhận version được chọn bằng khả năng triển khai thực tế. Header sai không làm SDK tự có tính năng của phiên bản khác.

### Bài 3. Hai Server cùng tên

Một Host có hai kết nối:

```text
configuredServerId: orders-local
configuredServerId: orders-remote
```

Cả hai trả `serverInfo.name: "orders-server"`. Thiết kế key để lưu metadata và tool routing an toàn. Có nên chỉ dựa trên tên Server tự công bố không?

**Định hướng:** dùng identity/khóa cấu hình Host kiểm soát và trust policy; tên Server tự công bố chỉ để hiển thị và chẩn đoán.

### Bài 4. Server công bố prompts nhưng không có completions

Host hiển thị form chọn `support.reply`, cần nhập `ticketId`. Server trả `capabilities.prompts` nhưng không có `completions`.

Host có nên gọi `completion/complete` để lấy gợi ý không? Làm sao lấy prompt đúng và kiểm tra required arguments?

**Định hướng:** không nên gọi tính năng không được công bố. Dùng `prompts/list`, form nhập tham số và `prompts/get`; Server vẫn phải validate.

### Bài 5. Kết nối mất sau thao tác ghi

Host gọi `orders.create`; HTTP timeout, rồi Client reconnect thành công và `serverInfo.version` tăng từ `1.0` lên `1.1`. Host có nên tự gọi lại `orders.create` không? Thông tin nào phải được khám phá lại?

**Định hướng:** không retry mù thao tác ghi; kiểm tra idempotency/trạng thái giao dịch. Sau reconnect, đọc lại protocol version, serverInfo, capabilities và danh sách tool liên quan.

## 16. Tóm tắt kiến thức cần nhớ

MCP Client cần **kết nối transport, gửi `initialize`, kiểm tra phiên bản MCP và `InitializeResult`, hoàn tất `notifications/initialized` rồi mới sử dụng các khả năng của Server**. `serverInfo` mô tả tên/phiên bản **ứng dụng Server**, còn `capabilities` nói nhóm chức năng Server công bố. Chúng **không phải** danh sách tool cụ thể, quyền truy cập hay bằng chứng danh tính đáng tin.

Với Spring AI, nên dùng starter và MCP Java SDK tương thích transport/version, đọc metadata qua API được release thực sự hỗ trợ, rồi mới đưa những `ToolCallback` phù hợp vào `ChatClient`. Khi mất kết nối, quản lý vòng đời Client rõ ràng, làm mới metadata/capabilities sau khi reconnect, đóng tài nguyên khi shutdown và không retry mù thao tác có tác dụng phụ. Kiểm thử handshake và danh sách capability độc lập với LLM sẽ giúp chẩn đoán lỗi nhanh và xây dựng Host an toàn hơn.
