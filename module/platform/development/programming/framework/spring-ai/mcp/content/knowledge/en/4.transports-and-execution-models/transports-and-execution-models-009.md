# Lập ma trận capabilities được hỗ trợ cho từng transport

Trong **SPRING_AI_MCP**, ứng dụng có thể dùng Spring AI để kết nối công cụ, tài nguyên và prompt thông qua **Model Context Protocol (MCP)**. Khi triển khai MCP Server và MCP Client, việc lựa chọn **STDIO**, **Streamable HTTP** hoặc **HTTP+SSE đời cũ** ảnh hưởng trực tiếp đến cách khởi chạy, duy trì kết nối, truyền thông điệp và bảo mật. Tuy nhiên, một nhầm lẫn phổ biến là cho rằng “transport X hỗ trợ tools nhưng không hỗ trợ prompts” hoặc “chọn WebFlux thì có đủ mọi capability”.

Để lựa chọn đúng, cần xây dựng **ma trận nhiều chiều**: khả năng được định nghĩa trong MCP, khả năng mà transport có thể truyền, khả năng mà **Server và Client thực sự công bố**, và khả năng mà **phiên bản MCP Java SDK/Spring AI Starter** đã triển khai. Bài học thuộc chương **Lựa chọn transport và mô hình thực thi**, hướng đến một bảng kiểm chứng có thể dùng khi thiết kế, tích hợp với `ChatClient`, phân quyền và thử nghiệm các tình huống lỗi.

## 1. Phân biệt capability của giao thức với tính chất của transport

**Capability** trong MCP là tập chức năng một đầu kết nối tuyên bố hỗ trợ khi khởi tạo phiên, chẳng hạn Server công bố `tools`, `resources`, `prompts`, còn Client có thể công bố `sampling` hoặc `roots`. Các phương thức và thông báo cụ thể phụ thuộc capability và phiên bản giao thức đã thương lượng.

**Transport** là cơ chế chuyển thông điệp MCP giữa Client và Server. Nó trả lời câu hỏi “thông điệp đi bằng cách nào”, còn capability trả lời câu hỏi “những thao tác nào có thể được sử dụng trong phiên này”.

```mermaid
flowchart TB
    A["MCP application logic<br/>Tools · Resources · Prompts<br/>Sampling · Roots · ..."] --> B["MCP protocol<br/>JSON-RPC · Initialize · Capabilities"]
    B --> C{"Chọn transport"}
    C --> D["STDIO<br/>stdin/stdout"]
    C --> E["Streamable HTTP<br/>HTTP request/response<br/>và SSE khi áp dụng"]
    C --> F["HTTP+SSE legacy<br/>SSE + POST"]
    D --> G["MCP peer"]
    E --> G
    F --> G
    H["Phiên bản SDK, Starter,<br/>cấu hình và quyền truy cập"] -.-> A
    H -.-> E
```

Ví dụ, cùng một tool `lookup_order_status` có thể được công bố qua Server STDIO hoặc HTTP. Nếu cả hai phiên kết nối đều hỗ trợ `tools`, Client vẫn có thể gọi `tools/list` và `tools/call`. Điều thay đổi là **cách gửi message**, quy trình khởi chạy, cấu hình endpoint và cách xử lý lỗi transport.

Ngược lại, một Server HTTP chỉ khai báo `tools` sẽ không tự nhiên có `resources/list` chỉ vì HTTP hỗ trợ truyền JSON. Cần **đăng ký resource handler**, công bố capability và kiểm tra cách Client sử dụng resource đó.

### Bốn câu hỏi phải trả lời trước khi đánh dấu “hỗ trợ”

1. **Giao thức:** phương thức hoặc thông báo có được đặc tả trong phiên bản MCP đã thương lượng không?
2. **Server:** Server có khai báo capability và đăng ký handler tương ứng không?
3. **Client:** Client có hỗ trợ và được cấu hình để dùng khả năng đó không; quyền truy cập có cho phép không?
4. **Transport và triển khai:** đường truyền, phiên, response stream, SDK và Starter có vận chuyển/ánh xạ được dạng message cần thiết không?

Nếu một câu trả lời là “chưa biết”, đánh dấu **CHƯA XÁC MINH** trong ma trận. Không suy diễn từ tên starter hoặc chỉ từ HTTP status `200`.

## 2. Quy ước đánh dấu ma trận

Bài dùng các nhãn có thể áp dụng vào checklist dự án:

| Ký hiệu | Ý nghĩa | Cách xác minh |
| --- | --- | --- |
| **CÓ*** | MCP transport có thể truyền thao tác đó khi cả hai phía triển khai tương thích; không phải bảo đảm tính năng đã bật | Kiểm tra capability, method và kết quả chạy thử |
| **CÓ ĐIỀU KIỆN** | Cần thêm điều kiện về phiên, stream, tính năng tùy chọn hoặc hỗ trợ của SDK | Kiểm tra capability, stream/lifecycle và test |
| **KHÔNG MẶC ĐỊNH** | Transport không tự cung cấp tính năng hoặc không có bảo đảm sẵn | Kiểm tra thiết kế bổ sung và chính sách vận hành |
| **LEGACY** | Chỉ thích hợp khi phải tương thích hệ thống MCP dùng transport cũ | Kiểm tra version/endpoint; lập kế hoạch chuyển đổi |
| **CHƯA XÁC MINH** | Thiếu thông tin thực nghiệm về tổ hợp Client/Server cụ thể | Bổ sung phép thử có bằng chứng |

Một capability có thể tồn tại về **mặt giao thức** nhưng bị từ chối vì **phân quyền**. Vì vậy, cột quyền truy cập nên tách khỏi cột hỗ trợ kỹ thuật; “Client gọi được” và “người dùng có quyền gọi” là hai điều khác nhau.

## 3. Tổng quan ba transport cần đưa vào ma trận

### 3.1. STDIO: Client và Server gắn với vòng đời tiến trình

Với **STDIO**, host thường khởi chạy MCP Server như một subprocess rồi truyền JSON-RPC messages qua `stdin` và `stdout` của tiến trình đó.

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant P as MCP Server process
    H->>P: Spawn process
    H->>P: JSON-RPC initialize (stdin)
    P-->>H: initialize result (stdout)
    H->>P: notifications/initialized
    H->>P: tools/list, tools/call
    P-->>H: JSON-RPC response
    Note over P: Log ứng dụng sang stderr
```

**Ưu điểm:** phù hợp công cụ chạy cục bộ; ít phụ thuộc hạ tầng HTTP; trao đổi thông điệp hai chiều qua kênh của tiến trình. **Hạn chế vận hành:** host phải quản lý lifecycle, đường dẫn executable, biến môi trường và quyền tiến trình. Ghi log thường vào `stdout` có thể làm hỏng giao thức; dùng `stderr`.

STDIO **không cần HTTP endpoint**, vì thế khái niệm HTTP status code, reverse proxy, CORS hay bearer token HTTP không áp dụng trực tiếp cho đường truyền này. Quyền hệ điều hành và cách host cấp quyền cho tiến trình lại trở nên rất quan trọng.

### 3.2. Streamable HTTP: request/response và streaming tùy tình huống

**Streamable HTTP** truyền MCP messages bằng HTTP. Client gửi message bằng request POST; phản hồi phù hợp có thể là JSON hoặc stream SSE tùy dạng request và hành vi Server. Trong các phiên bản hỗ trợ, Client cũng có thể dùng GET để mở stream nhận thông điệp nếu Server cung cấp khả năng đó. Không được mặc định GET luôn khả dụng hoặc mọi phản hồi luôn là SSE.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as HTTP MCP Server
    C->>S: POST /mcp (initialize)
    S-->>C: JSON hoặc SSE theo hợp đồng
    C->>S: POST /mcp (tools/list)
    S-->>C: JSON-RPC response
    C->>S: POST /mcp (tools/call)
    S-->>C: JSON hoặc SSE response
    opt Server hỗ trợ stream GET
        C->>S: GET /mcp (SSE)
        S-->>C: SSE messages khi phù hợp phiên/capability
    end
```

Với HTTP, cần xác định endpoint, phiên, phương thức, `Content-Type`, `Accept` và các header/ID liên quan theo **đúng phiên bản giao thức**. Server có thể sử dụng session ID; không nên giả định mọi Server đều có session state giống nhau. Khi tích hợp proxy cần lưu ý timeout, buffering của stream, kết nối dài và xác thực.

### 3.3. HTTP+SSE đời cũ: phương án tương thích

Ở các triển khai MCP cũ, **HTTP+SSE** dùng luồng SSE để Server gửi message tới Client và đường POST riêng cho Client gửi message tới Server. Cách tổ chức này khác với Streamable HTTP. Việc Server cũ sử dụng HTTP **không** đồng nghĩa một Client Streamable HTTP mới có thể kết nối bằng cách thay URL đơn thuần.

Trong ma trận kiến trúc, gắn nhãn **LEGACY** cho HTTP+SSE, ghi lại đúng URL, cách khám phá endpoint gửi message và phiên bản SDK. Chỉ duy trì khi cần làm việc với Server/Client cũ; khi chuyển sang Streamable HTTP cần kiểm thử lại initialize, session và capability.

## 4. Ma trận A — Khả năng MCP ở cấp chức năng

Ma trận dưới đây trả lời câu hỏi: **về nguyên tắc, những chức năng MCP nào có thể đi qua từng transport?** Nhãn **CÓ*** có nghĩa là *có khả năng về mặt giao thức khi hai phía hỗ trợ và cấu hình đúng*, không có nghĩa starter đã tự tạo handler.

| Capability / thao tác MCP | STDIO | Streamable HTTP | HTTP+SSE legacy | Điều kiện phải kiểm chứng |
| --- | --- | --- | --- | --- |
| **Khởi tạo phiên** (`initialize`, `notifications/initialized`) | CÓ* | CÓ* | LEGACY | Hai đầu thương lượng phiên bản tương thích; đúng transport |
| **Liệt kê công cụ** (`tools/list`) | CÓ* | CÓ* | LEGACY | Server công bố `tools` và handler liệt kê |
| **Gọi công cụ** (`tools/call`) | CÓ* | CÓ* | LEGACY | Tool có tên/schema hợp lệ, Client có quyền gọi |
| **Liệt kê tài nguyên** (`resources/list`) | CÓ* | CÓ* | LEGACY | Server có capability `resources` |
| **Đọc tài nguyên** (`resources/read`) | CÓ* | CÓ* | LEGACY | URI tồn tại và Server cấp quyền |
| **Resource templates** (`resources/templates/list`) | CÓ* | CÓ* | LEGACY | Server triển khai method ở version hỗ trợ |
| **Liệt kê prompt** (`prompts/list`) | CÓ* | CÓ* | LEGACY | Server có capability `prompts` |
| **Lấy prompt** (`prompts/get`) | CÓ* | CÓ* | LEGACY | Tên prompt/đối số hợp lệ |
| **Completion API** (nếu phiên bản hỗ trợ) | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | Server hỗ trợ method, SDK phiên bản tương thích |
| **Đổi mức log / nhận logging** | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | `logging` được công bố; notification đi được |
| **Danh sách thay đổi** (tools/resources/prompts) | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | `listChanged` được hỗ trợ, Client nhận notification |
| **Resource subscribe / cập nhật** | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | Server hỗ trợ `subscribe`, luồng nhận notification hoạt động |
| **Progress / cancellation** (khi có trong contract) | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | Request/notification liên kết đúng; chú ý stream, timeout |
| **Sampling do Server yêu cầu Client thực hiện** | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | **Client** công bố `sampling`; ràng buộc luồng request |
| **Roots do Client cung cấp** | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | **Client** công bố `roots`; Server không tự suy ra phạm vi file |
| **Elicitation** (nếu version hỗ trợ) | CÓ ĐIỀU KIỆN | CÓ ĐIỀU KIỆN | LEGACY, CÓ ĐIỀU KIỆN | Client hỗ trợ, luồng tương tác và quyền người dùng phù hợp |

**Kết luận kỹ thuật của ma trận A:** **tools, resources và prompts là chức năng của giao thức, không phải ba “tính năng độc quyền” của ba transport khác nhau**. Với những tính năng có thông điệp Server gửi về Client ngoài response một lần, vấn đề nổi bật là hỗ trợ message hai chiều và lifecycle của transport/phiên, đặc biệt qua HTTP.

Các tính năng như sampling và elicitation cần kiểm soát theo phiên bản giao thức cũng như khả năng Client và chính sách của host. Chúng có thể chỉ được phép trong ngữ cảnh của một request liên quan; không nên mặc định Server được gửi yêu cầu tùy ý tại mọi thời điểm chỉ vì đường HTTP có SSE.

### Cần tránh ba cách diễn giải sai

1. **“Streamable HTTP luôn hỗ trợ subscribe vì có SSE.”** Chưa đủ: Server phải công bố capability phù hợp, triển khai notifications và transport/Client phải duy trì đường nhận message.
2. **“STDIO không hỗ trợ prompt/resource vì chạy cục bộ.”** Sai về bản chất: nếu Server có handler và Client hỗ trợ phương thức, các message này vẫn có thể truyền qua STDIO.
3. **“Starter có tên MCP Server nghĩa là mọi method MCP đã được triển khai.”** Không đúng: starter thường hỗ trợ auto-configuration; capability có được công bố hay không phụ thuộc cả bean, SDK, version và cấu hình.

## 5. Ma trận B — Tính chất của transport và mô hình thực thi

Ma trận này khác với ma trận A: nó mô tả **khả năng vận chuyển, vận hành, triển khai và bảo mật**. Đây là những khác biệt thực tế để chọn transport.

| Tiêu chí kỹ thuật | STDIO | Streamable HTTP | HTTP+SSE legacy |
| --- | --- | --- | --- |
| Nơi đặt Server | Thường subprocess cục bộ được host quản lý | Có thể chạy trên localhost hoặc mạng | Thường dịch vụ HTTP cũ |
| Hướng Client gửi message | Ghi vào `stdin` Server | HTTP POST tới MCP endpoint | POST tới endpoint message của mô hình legacy |
| Hướng Server gửi response | `stdout` | JSON HTTP response hoặc SSE tùy hợp đồng | Luồng SSE |
| Server gửi notification không đồng bộ | Có thể qua kênh tiến trình khi ứng dụng hỗ trợ | **Phụ thuộc hỗ trợ SSE, phiên và ràng buộc gửi message** | Phụ thuộc kết nối SSE và phiên legacy |
| Kết nối mạng | Không bắt buộc | Có | Có |
| Xác thực transport qua HTTP | Không áp dụng trực tiếp | Có thể tích hợp cơ chế xác thực HTTP; cần chính sách phù hợp | Phụ thuộc triển khai cũ |
| Quản lý process | Client/host quản lý subprocess | Server được quản lý bởi môi trường triển khai | Tương tự dịch vụ HTTP |
| Quản lý session | Gắn với vòng đời kênh tiến trình | Theo contract và cấu hình Server; có thể có session ID | Theo cách Client/Server cũ triển khai |
| Proxy, TLS, cân bằng tải | Không áp dụng trên kênh STDIO | Cần thiết khi triển khai qua mạng, đặc biệt streaming | Cần thiết theo hệ thống HTTP cũ |
| Kết nối dài / giữ stream | Gắn với process sống | Tùy SSE/GET/POST, không mặc định mọi request kéo dài | Thường cần duy trì SSE |
| Retry khi gián đoạn | Host khởi chạy/kết nối lại; phải tính tác động phụ | Retry và tái thiết lập phiên theo contract; phải tính tác động phụ | Theo khả năng reconnect của triển khai cũ |
| Khôi phục stream/resume | Không được mặc định có | Có thể có cơ chế resume nếu version/Server hỗ trợ; cần kiểm thử | Không tự suy ra có resume tương thích |
| Quan sát lỗi | Exit code, EOF, `stderr`, framing | HTTP status, headers, JSON-RPC body, stream event | HTTP status, SSE/POST log và lifecycle |
| Nhu cầu dùng nhiều client độc lập | Thường mỗi host có process/phiên riêng | Phù hợp dịch vụ dùng chung qua mạng | Chỉ khi còn phụ thuộc hệ thống legacy |
| Tư thế lựa chọn mới | Tốt cho công cụ local | Thường phù hợp dịch vụ qua mạng | Chỉ cho tích hợp/di trú hệ thống cũ |

Một Server dùng Spring MVC và một Server dùng WebFlux đều có thể triển khai **Streamable HTTP**, tùy phiên bản starter hỗ trợ. **WebMVC/WebFlux là mô hình web framework của ứng dụng Java, không phải hai loại capability MCP**. Tương tự, Java SDK `Sync`/`Async` mô tả cách API được sử dụng, không trực tiếp quyết định tools hay prompts có tồn tại.

### Stateful và stateless không đồng nhất với HTTP hoặc STDIO

Trong ứng dụng HTTP, Server có thể giữ phiên MCP hoặc được thiết kế ít lưu trạng thái; khả năng gửi notification, subscribe, xử lý nhiều request và khôi phục phiên phụ thuộc vào cách đó. Cần xem thuộc tính và hành vi **của phiên bản Starter cụ thể**.

- **Stateful:** có thể liên kết thông báo, tiến độ và ngữ cảnh theo phiên; đi kèm bài toán timeout phiên, cân bằng tải và cleanup.
- **Stateless:** giúp request độc lập thuận tiện hơn, nhưng một số tương tác phụ thuộc phiên/stream có thể bị giới hạn hoặc cần thiết kế khác.
- **STDIO:** thường có phiên gắn với lifetime tiến trình, nhưng nghiệp vụ vẫn có thể lưu hoặc không lưu state; đây là hai khái niệm khác nhau.

Không quyết định “supports sampling = true” chỉ vì Server được cấu hình stateful; cần Client công bố capability và hai phía xử lý đúng request liên quan.

## 6. Ma trận C — Hỗ trợ thực tế trong Spring AI và MCP Java SDK

Ma trận A nói về **giao thức**, trong khi một dự án Spring AI phải xác định thêm **implementation support**. Chọn SDK và Starter tương thích là điều kiện độc lập với khả năng lý thuyết của transport.

| Nhu cầu triển khai | Thành phần thường gặp | Cần xác minh trước khi đánh dấu PASS |
| --- | --- | --- |
| MCP Server STDIO | `spring-ai-starter-mcp-server` và MCP Java SDK Server | Server thực sự chạy STDIO, không log bẩn `stdout`, khởi tạo và liệt kê tool đúng |
| MCP Server HTTP MVC | `spring-ai-starter-mcp-server-webmvc` | Transport/endpoint thực tế của version; initialize và gọi tool qua HTTP |
| MCP Server HTTP WebFlux | `spring-ai-starter-mcp-server-webflux` | Transport hỗ trợ; khả năng stream và lifecycle thực tế |
| MCP Client cơ bản / STDIO | `spring-ai-starter-mcp-client` | Kiểu transport và cấu hình connection được version hiện tại hỗ trợ |
| MCP Client HTTP/reactive | `spring-ai-starter-mcp-client-webflux` | Kết nối đúng HTTP transport, endpoint và response mode |
| Tool calling trong Spring AI | `ChatClient` + `ToolCallbackProvider` / MCP adapter | Tool từ MCP Client thực sự được đăng ký với ChatClient; model hỗ trợ tool calling |
| Resources & prompts | MCP Client APIs và mã ứng dụng | Có code `resources/read`, `prompts/get`; nội dung được sử dụng có kiểm soát |
| Thông báo / capability nâng cao | MCP Java SDK Client/Server + transport implementation | Tồn tại API, handler, notification listener và quyền sử dụng trên version đã khóa |

**Lưu ý phiên bản:** tên artifact và thuộc tính cấu hình có thể khác giữa các dòng Spring AI. Nên dùng BOM/ma trận tương thích của dự án để khóa Spring Boot, Spring AI và MCP Java SDK. Nhiều trường hợp version của SDK được đưa vào thông qua dependency bắc cầu từ Starter. Việc nâng riêng một dependency có thể làm thay đổi hỗ trợ transport hoặc cách ánh xạ error mà không đổi tên tool.

**Không** đồng nhất annotation `@Tool` hoặc một bean `ToolCallbackProvider` với việc Server đã công bố tool qua MCP. Chỉ kết quả `tools/list` và `tools/call` trực tiếp mới chứng minh đường công bố và xử lý đang hoạt động.

### Ví dụ cấu hình Client STDIO

Đoạn YAML sau minh họa dạng kết nối thường gặp cho Client Starter ở các phiên bản hỗ trợ:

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
                - -jar
                - /opt/lab/orders-mcp-server.jar
```

Cấu hình này chỉ phù hợp nếu **Server JAR thực sự hỗ trợ STDIO**. Một Server chỉ triển khai endpoint HTTP bằng WebMVC không tự chuyển thành Server STDIO chỉ vì được chạy từ lệnh `java -jar`. Để dùng HTTP, cần Client transport và thuộc tính connection **theo reference của version đang dùng**, cùng với URL endpoint chính xác.

## 7. Xây dựng ma trận capability cho một kết nối cụ thể

Giả sử hệ thống có hai MCP Server:

- **Orders Local:** công cụ đọc đơn hàng chạy qua STDIO trong môi trường phát triển.
- **Orders Gateway:** dịch vụ quản lý đơn hàng chạy Streamable HTTP trên mạng nội bộ.

Cả hai cùng có ý định cung cấp `tools`, `resources` và `prompts`. Nhưng không nên ghi cả ba là PASS chỉ vì đã chạy lệnh khởi động. Cần quan sát thực tế.

### Bước 1 — Ghi lại thông tin phiên và deployment

```yaml
connection:
  id: orders-gateway
  service: orders-mcp
  transport: streamable-http
  deployment: internal-http
  endpoint: https://orders-mcp.example.internal/mcp
  springAiVersion: "<version-theo-du-an>"
  mcpJavaSdkVersion: "<version-theo-du-an>"
  negotiatedProtocolVersion: "<gia-tri-initialize-thuc-te>"
  authMode: "token-va-phan-quyen-nghiep-vu"
```

Đây là **mẫu phiếu thông tin kiến trúc**, không phải `application.yml` có sẵn của Spring AI; các khóa trên không nên đem dùng làm thuộc tính auto-configuration. Khi ghi thực tế, không lưu token hay secret trong phiếu.

### Bước 2 — Thực hiện initialize và lấy capabilities

Ví dụ một Server công bố capability trong kết quả initialize:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {"listChanged": true},
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "prompts": {"listChanged": false},
      "logging": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

Payload trên **chỉ là ví dụ** của một kết quả initialize trong phiên bản giao thức phù hợp, không phải kết quả của Server đã được chạy trong bài này. Phiên bản cụ thể được dùng phải là giá trị Client và Server thực sự thương lượng/cho phép, và danh sách capability trong ví dụ phải tương ứng với các handler được triển khai.

Từ payload ví dụ có thể hiểu:

- Server tuyên bố hỗ trợ tools, resources, prompts và logging.
- `tools.listChanged=true` cho biết Server công bố khả năng thông báo khi danh sách tools thay đổi; phải kiểm thử đường nhận notification trước khi đánh dấu PASS.
- `resources.subscribe=true` cho biết Server công bố hỗ trợ subscription; **chưa chứng minh** một resource URI cụ thể cho phép subscribe hoặc HTTP stream đã hoạt động.
- `prompts.listChanged=false` không có nghĩa là `prompts/get` không dùng được; đó là trạng thái của **một tính năng notification tùy chọn**.

Client cũng gửi `capabilities` của nó trong initialize. Ví dụ, một Client có thể hỗ trợ `roots` hoặc `sampling`; Server không được giả định mọi Client có khả năng đó. **Ma trận hoàn chỉnh cần lưu cả hai tập capability.**

### Bước 3 — Kiểm chứng các thao tác cụ thể

Sau initialize, truy vấn trực tiếp từ MCP Client, không đi qua mô hình:

1. `tools/list`: tên `lookup_order_status` có đúng không, input schema có đúng không?
2. `tools/call`: gọi với `orderId="A-1001"` có nhận kết quả đúng với fixture không?
3. `resources/list`: Server trả URI resource dự kiến? `resources/read` có kiểm tra quyền tenant?
4. `prompts/list` và `prompts/get`: tên prompt, đối số và nội dung có đúng?
5. Nếu có `listChanged`, `subscribe`, logging hay progress: kích hoạt một sự kiện có kiểm soát và xác minh Client thực sự nhận message.
6. Nếu có `sampling`/`elicitation`/`roots`: kiểm tra Client hỗ trợ và chính sách quyền; thử tình huống chỉ được thực hiện khi request liên quan và version cho phép.

Đối với ứng dụng có `ChatClient`, tiếp tục xác minh tool được chuyển thành `ToolCallback` và **mô hình đã yêu cầu gọi tool thật**. Việc `tools/list` thành công không chứng minh model sẽ sử dụng tool. Resources và prompts thường được mã ứng dụng lấy chủ động; không mặc định chúng tự trở thành `ToolCallback`.

### Bước 4 — Ghi kết quả ma trận có bằng chứng

Một bảng ghi nhận mẫu sau cho thấy cách tách **transport** khỏi **thực nghiệm**:

| Capability | Orders Local (STDIO) | Orders Gateway (Streamable HTTP) | Bằng chứng để đánh dấu PASS |
| --- | --- | --- | --- |
| Initialize | CHƯA XÁC MINH | CHƯA XÁC MINH | `initialize` trả phiên bản tương thích |
| Tools list | CHƯA XÁC MINH | CHƯA XÁC MINH | `tools/list` có tool và schema |
| Tools call | CHƯA XÁC MINH | CHƯA XÁC MINH | `tools/call` trả đúng fixture |
| Resources list/read | CHƯA XÁC MINH | CHƯA XÁC MINH | URI và nội dung được xác thực quyền |
| Prompts list/get | CHƯA XÁC MINH | CHƯA XÁC MINH | Prompt nhận đúng nội dung và arguments |
| ListChanged notification | CHƯA XÁC MINH | CHƯA XÁC MINH | Client nhận sự kiện thay đổi danh sách |
| Resource subscribe | CHƯA XÁC MINH | CHƯA XÁC MINH | Client nhận sự kiện cập nhật hợp lệ |
| Logging/progress | CHƯA XÁC MINH | CHƯA XÁC MINH | Có thông báo quan sát được đúng loại |
| Sampling/roots/elicitation | CHƯA XÁC MINH | CHƯA XÁC MINH | Client + Server phối hợp được theo capability |
| Tenant authorization | CHƯA XÁC MINH | CHƯA XÁC MINH | Người dùng khác tenant không đọc được dữ liệu |
| Tool integration với ChatClient | CHƯA XÁC MINH | CHƯA XÁC MINH | Có trace cho tool callback và kết quả hội thoại |

Các ô ban đầu cố ý để **CHƯA XÁC MINH**, bởi bài này chưa thực thi hai Server trên. Trong báo cáo thực hành, sau khi thử một ô nên ghi **PASS**, **FAIL** hoặc **N/A** (khi không thuộc yêu cầu), kèm liên kết log/trace hoặc case ID. Nếu một Server không công bố `resources`, ghi **N/A — không triển khai** thay vì quy kết lỗi đó cho STDIO hay HTTP.

## 8. Ma trận D — Những ràng buộc về bảo mật và chính sách host

MCP giúp mô hình tiếp cận công cụ nhưng **không thay thế xác thực, phân quyền và kiểm soát tác động phụ**. Capability chỉ nói rằng một loại lời gọi khả dụng; nó không quyết định người dùng nào được đọc đơn, cập nhật dữ liệu hay truy cập resource.

| Kiểm soát | STDIO | Streamable HTTP | Kiểm chứng bắt buộc |
| --- | --- | --- | --- |
| Danh tính của thực thể vận hành Server | Xác minh executable, nguồn cài đặt và quyền process | Xác minh hostname/TLS, service/gateway và chứng thực | Kết nối đúng Server được cho phép |
| Danh tính người dùng cuối | Host truyền ngữ cảnh có kiểm soát; không tự tin arguments do model tạo | AuthN/AuthZ theo request/phiên và ngữ cảnh nghiệp vụ | Không dùng `tenantId` từ prompt làm căn cứ cấp quyền |
| Quyền gọi tool | Áp dụng tại host và handler Server | Áp dụng tại host và handler Server | User không có `tickets:write` không tạo được ticket |
| Quyền đọc resources/prompts | Lọc tại Server theo scope/tenant | Lọc tại Server theo scope/tenant | URI ngoài tenant bị từ chối |
| Giới hạn thao tác ghi | Xác nhận, idempotency, timeout | Xác nhận, idempotency, timeout | Retry không sinh tác động phụ trùng |
| Bí mật trong cấu hình | Giới hạn env và quyền subprocess | Bảo vệ token, headers, TLS và log | Không rò khóa qua `stdout`, SSE hoặc trace |
| Nguồn dữ liệu không tin cậy | Tool result/resource có thể chứa chỉ dẫn độc hại | Rủi ro tương tự | Host không xem nội dung tool là chỉ dẫn hệ thống |
| Kiểm soát endpoints | Giới hạn đường dẫn thực thi và filesystem | Giới hạn endpoint, origin, proxy và phiên | Không mở quyền truy cập ngoài chính sách |

Khi Server STDIO chạy bằng quyền của người dùng hoặc tiến trình host, khả năng truy cập filesystem có thể rộng. Với HTTP, ngoài phân quyền nghiệp vụ còn cần xác thực kết nối và bảo vệ endpoint chống kết nối ngoài dự kiến. **Không** dùng transport như bằng chứng duy nhất để bỏ qua một bước kiểm soát bảo mật.

## 9. Ma trận E — Lỗi và hành vi khi truyền capability

Vì nhiều dự án nhầm lỗi kết nối với lỗi công cụ, nên bảng capability cần ghi thêm **kiểu lỗi quan sát được** ở cả ba lớp.

| Phép thử | STDIO | Streamable HTTP | Điều chứng minh |
| --- | --- | --- | --- |
| Server không khởi động / không truy cập được | Executable sai, tiến trình chết, EOF | DNS/TLS/connect timeout, proxy 502/503 | Lỗi transport; chưa kết luận method/tool có hỗ trợ |
| Request MCP không hợp lệ | Có thể nhận JSON-RPC `error` qua stdout nếu Server còn hoạt động | Có thể nhận JSON-RPC `error` trong HTTP response hợp lệ | Lỗi giao thức; kiểm tra `error.code` |
| Tool xử lý thất bại có kiểm soát | `tools/call` trả `result.isError=true` | Kết quả MCP tương đương qua HTTP | Tool execution error result; transport vẫn có thể hoạt động đúng |
| Không nhận được notification | Kiểm tra handler, listener, thứ tự lifecycle và tiến trình | Kiểm tra stream, phiên, proxy buffering và listener | Tính năng bất đồng bộ chưa chứng minh PASS |
| Client không hiểu transport/version | Không initialize được hoặc không khớp message framing | Sai endpoint/HTTP mode/version/session | Lỗi tương thích; phải điều chỉnh Client/Server |
| Timeout sau tool ghi | Có thể process mất kết nối sau khi ghi | Có thể response/stream đứt sau khi ghi | Không tự retry khi chưa xác minh tác động phụ |
| Tool có trong list nhưng ChatClient không gọi | Kiểm tra ToolCallback, model và policy | Kiểm tra tương tự | Lỗi tích hợp AI, không tự động là lỗi transport |

Sơ đồ xử lý phản hồi cho một lời gọi `tools/call`:

```mermaid
flowchart TD
    A["Gọi tools/call"] --> B{"Nhận response MCP<br/>hợp lệ?"}
    B -->|Không| C["Kiểm tra transport,<br/>session, timeout, process"]
    B -->|Có| D{"Có trường JSON-RPC<br/>error?"}
    D -->|Có| E["Lỗi protocol/contract<br/>Đọc error.code"]
    D -->|Không| F{"result.isError<br/>là true?"}
    F -->|Có| G["Tool xử lý lỗi<br/>Áp dụng policy nghiệp vụ"]
    F -->|Không| H["Tool result thông thường<br/>Đối chiếu dữ liệu"]
```

Không đánh dấu `tools/call` là PASS chỉ vì HTTP request thành công. Phải xác nhận Server phản hồi đúng hợp đồng và kết quả nghiệp vụ cần thiết.

## 10. Ma trận lựa chọn transport theo kịch bản triển khai

Hãy chốt transport dựa trên yêu cầu hạ tầng, tuổi đời Server và cách tiêu thụ capability, sau đó **chạy phép thử capability** với tổ hợp SDK thật.

| Kịch bản | Lựa chọn khởi đầu hợp lý | Lý do | Phép thử ưu tiên |
| --- | --- | --- | --- |
| IDE/desktop chạy tool cục bộ do host khởi động | STDIO | Phù hợp subprocess và quản lý công cụ ngay trên máy | Đường dẫn executable, stderr/stdout, khởi tạo, quyền process |
| Nhiều ứng dụng Spring AI dùng chung dịch vụ nghiệp vụ | Streamable HTTP | Endpoint dùng chung qua mạng, dễ tích hợp dịch vụ và xác thực HTTP | initialize, auth, quyền tenant, timeout và stream qua proxy |
| Server nội bộ hiện có trên Spring MVC | Streamable HTTP với starter WebMVC phù hợp version | Dùng hạ tầng MVC đang vận hành | Endpoint, request/response, capability thực tế |
| Ứng dụng reactive với tải kết nối/stream cao | Streamable HTTP với starter WebFlux phù hợp version | Phù hợp stack reactive khi thực sự cần | Backpressure, connection lifecycle, SSE và timeout |
| Client chỉ tương thích Server MCP đời cũ | HTTP+SSE legacy trong giai đoạn chuyển tiếp | Duy trì kết nối hệ thống cũ | Endpoint legacy, version, auth và kế hoạch migration |
| Tool ghi dữ liệu có rủi ro thực hiện lặp | STDIO hoặc HTTP tùy deployment | Transport không tự giải quyết idempotency | Permission, confirmation, idempotency, timeout sau ghi |
| Cần cập nhật resource liên tục | STDIO hoặc HTTP có stream phù hợp | Quyết định ở capability subscribe/notifications và lifecycle | Subscribe, nhận event, reconnect, đồng bộ nội dung |

Ví dụ, ứng dụng chatbot chăm sóc khách hàng triển khai trên Kubernetes thường sẽ thấy Streamable HTTP thuận tiện hơn cho MCP Server đơn hàng nội bộ. Nhưng nếu Server chỉ hỗ trợ HTTP+SSE cũ thì trước tiên phải dùng Client tương thích hoặc nâng cấp Server; không thể mặc định starter HTTP mới sẽ tự phát hiện và chuyển transport.

## 11. Checklist kiểm thử capability theo từng transport

Bộ kiểm thử bên dưới có thể thực hiện bằng MCP Client chuyên dụng hoặc bằng test tích hợp dùng MCP Java SDK. **Không cần gọi LLM** để kiểm tra giao thức: sau khi kiểm thử trực tiếp thành công mới chạy `ChatClient`.

| Test ID | Hành động | Kết quả PASS |
| --- | --- | --- |
| `TR-01` | Khởi động Server đúng transport, thiết lập kênh | Có thể gửi/nhận message MCP hợp lệ |
| `VER-01` | `initialize`; đối chiếu `protocolVersion` và khả năng hai phía | Phiên khởi tạo thành công; phiên bản thực tế được ghi |
| `CAP-01` | Đọc `capabilities` ở cả hai đầu | Có bản ghi các capability được công bố |
| `TOOL-01` | Gọi `tools/list` | Danh sách tool/JSON schema đúng kỳ vọng |
| `TOOL-02` | Gọi `tools/call` với dữ liệu hợp lệ | Tool result đúng và quyền được kiểm tra |
| `RES-01` | Gọi `resources/list`, `resources/read` khi Server có resources | Đúng URI và nội dung thuộc quyền |
| `PROMPT-01` | Gọi `prompts/list`, `prompts/get` khi Server có prompts | Đúng prompt và arguments |
| `NOTIF-01` | Nếu Server công bố `listChanged`, gây thay đổi danh sách | Client nhận thông báo phù hợp |
| `SUB-01` | Nếu Server công bố `subscribe`, đăng ký URI và thay đổi dữ liệu | Client nhận cập nhật; cleanup subscription |
| `STREAM-01` | Với HTTP có streaming, thử response dài/notification | Proxy/Client không cắt stream trái chính sách |
| `ERR-01` | Gửi request sai method/params | JSON-RPC error được nhận và phân loại đúng khi Server trả lỗi |
| `ERR-02` | Cho tool trả `isError=true` | Phân biệt tool error với protocol và transport failure |
| `ERR-03` | Ngắt tiến trình STDIO hoặc HTTP giữa request | Client báo lỗi rõ, không treo vô hạn |
| `SEC-01` | Dùng principal không được cấp quyền | Tool/resource bị từ chối đúng chính sách |
| `CHAT-01` | Gắn MCP tool vào Spring AI `ChatClient` và hỏi dữ liệu mẫu | Có bằng chứng model/tool callback sử dụng MCP thực |
| `REC-01` | Khởi tạo lại Client/Server sau gián đoạn | Kết nối được thiết lập lại, không sinh side effect trùng |

Chỉ chạy `NOTIF-01` và `SUB-01` theo đúng capability của Server và version. Nếu mục tiêu dự án không cần subscribe, đánh dấu **N/A** kèm lý do; tránh coi N/A là lỗi transport. Ngược lại, nếu dự án bắt buộc có live resource updates thì việc không triển khai `subscribe` là một khoảng trống chức năng cần xử lý, kể cả khi `tools/call` đã PASS.

### Phiếu kết quả dùng lại cho nhiều kết nối

```markdown
# Capability Matrix — MCP connection audit

Connection ID:
Client version / SDK:
Server version / SDK:
Transport:
Endpoint hoặc process command:
Negotiated MCP protocolVersion:
Server capabilities:
Client capabilities:
Auth mechanism:

| Capability | Required? | Advertised? | Tested? | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- | --- | --- |
| tools/list | Yes | | | | |
| tools/call | Yes | | | | |
| resources/list + read | Depends | | | | |
| prompts/list + get | Depends | | | | |
| listChanged notifications | Depends | | | | |
| resources/subscribe | Depends | | | | |
| sampling / roots / elicitation | Depends | | | | |
| ChatClient ToolCallback | Depends | | | | |

Transport checks:
- Connection/reconnection:
- STDIO stdout/stderr or HTTP endpoint/headers:
- HTTP SSE streaming (if applicable):
- Timeouts and cancellation:
- Auth/tenant isolation:
- Retry/idempotency for write tools:

Open issues:
Decision: APPROVED / NEEDS_WORK
```

Bảng này được lập **riêng cho từng kết nối Client–Server**, không dùng một kết quả duy nhất để kết luận mọi MCP Server của doanh nghiệp cùng hỗ trợ capability như nhau. Sau khi nâng cấp giao thức, đổi transport hoặc thay Starter, nên chạy lại các test có nguy cơ bị ảnh hưởng.

## 12. Bài tập vận dụng và những câu hỏi dễ nhầm

**Tình huống A:** MCP Server chạy qua STDIO, `tools/list` hoạt động, nhưng `resources/list` trả lỗi “method not supported”. Bạn có thể kết luận STDIO không hỗ trợ resources không? **Không.** Trước tiên kiểm tra Server có công bố `resources` không, có đăng ký handler không, rồi xem SDK/Starter và version có hỗ trợ không.

**Tình huống B:** MCP Server HTTP công bố `resources.subscribe=true` nhưng Client không nhận bất kỳ update nào. Phải kiểm tra gì? Kiểm tra event có được phát thực sự không; Client có subscription/listener không; transport/version có cho nhận thông báo theo đường stream phù hợp không; proxy có buffer hoặc cắt stream không; có quyền đọc URI không.

**Tình huống C:** Client HTTP gọi tool thành công nhưng `ChatClient` tự tạo trạng thái đơn hàng khác dữ liệu thật. Đây có phải dấu hiệu HTTP không hỗ trợ tool calling? **Không.** Cần xác định model đã phát ra tool call chưa, adapter có đăng ký đúng `ToolCallback` không và tool result có được đưa lại vào ngữ cảnh không.

**Tình huống D:** Host desktop muốn cung cấp tool chỉ đọc local cho một người, trong khi ứng dụng nghiệp vụ cần phục vụ hàng chục service qua mạng có xác thực. Chọn STDIO cho host local và Streamable HTTP cho dịch vụ chung là thiết kế hợp lý. Cả hai vẫn có thể hỗ trợ tools, resources và prompts, nếu các bên triển khai và công bố đầy đủ.

Các câu hỏi tự kiểm tra:

1. Capabilities trong `initialize` do phía nào công bố? Server và Client có cùng một tập capability không?
2. Vì sao một phương thức `resources/read` không thể được coi là được hỗ trợ chỉ vì Client đã kết nối HTTP thành công?
3. Điểm khác nhau giữa Streamable HTTP và HTTP+SSE legacy nằm ở đâu?
4. `listChanged=true` chứng minh điều gì, và còn cần phép thử nào trước khi đánh dấu notification PASS?
5. Mô hình MVC/WebFlux, Sync/Async và stateful/stateless tác động thế nào đến cách triển khai, nhưng vì sao không thay thế việc khám phá capability?
6. Một tool ghi dữ liệu trả timeout qua STDIO hoặc HTTP có thể đã tạo tác động phụ chưa? Cần kiểm chứng điều gì trước retry?
7. Bạn sẽ lưu bằng chứng nào để so sánh capability giữa hai bản MCP Java SDK hoặc Spring AI Starter?

**Ghi nhớ:** khi lập ma trận MCP, cần **tách capability của giao thức khỏi đặc tính transport và hỗ trợ của implementation**. STDIO và Streamable HTTP đều có thể vận chuyển tools, resources và prompts; những khả năng phụ thuộc notification, phiên và callback cần thử theo điều kiện của từng kết nối. Một ma trận đáng tin cậy luôn có **phiên bản đã thương lượng, capability được công bố, chính sách quyền và kết quả kiểm thử trực tiếp**, rồi mới đến tích hợp Spring AI `ChatClient`.
