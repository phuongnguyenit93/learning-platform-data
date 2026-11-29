# So sánh STDIO, Streamable HTTP và HTTP SSE cũ

Trong **Spring AI MCP** (**Model Context Protocol**), ứng dụng AI có thể dùng **MCP Client** để truy cập công cụ, tài nguyên và prompt từ **MCP Server** qua một hợp đồng thống nhất. Tuy nhiên, hợp đồng MCP không tự quyết định hai tiến trình sẽ truyền thông điệp bằng cách nào. Đó là trách nhiệm của **transport**.

Bài học thuộc chương **Lựa chọn transport và mô hình thực thi**, so sánh ba cách kết nối thường gặp:

- **STDIO**: truyền JSON-RPC qua các luồng chuẩn của tiến trình con.
- **Streamable HTTP**: transport HTTP hiện đại, dùng HTTP POST để gửi thông điệp và có thể dùng Server-Sent Events (SSE) để truyền nhiều thông điệp trên một luồng phản hồi.
- **HTTP+SSE cũ** (legacy HTTP SSE): cơ chế lịch sử với kết nối SSE riêng và endpoint HTTP POST riêng để client gửi thông điệp.

Mục tiêu là chọn đúng transport khi xây dựng MCP Server/Client bằng Spring AI, tích hợp với **ChatClient**, đồng thời hiểu hệ quả đối với vòng đời tiến trình, session, xác thực, phân quyền, độ trễ, kiểm thử lỗi và khả năng nâng cấp phiên bản.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **giao thức MCP** với **transport MCP** và với **streaming phản hồi của mô hình AI**.
2. Mô tả luồng khởi tạo, gửi yêu cầu và nhận kết quả của STDIO, Streamable HTTP và HTTP+SSE cũ.
3. Đọc bảng trade-off để chọn transport cho ứng dụng desktop, dịch vụ Spring Boot và hệ thống triển khai từ xa.
4. Hiểu các yêu cầu về **process lifecycle**, **HTTP session**, **SSE stream**, **authentication**, **authorization**, **timeout** và **reconnect**.
5. Giải thích vì sao kết nối tới một endpoint HTTP không đồng nghĩa server hỗ trợ đồng thời Streamable HTTP và HTTP+SSE cũ.
6. Lập kế hoạch chuyển từ HTTP+SSE cũ sang Streamable HTTP mà không làm đứt luồng gọi tool.
7. Thiết kế kiểm thử tích hợp và xử lý sự cố theo từng lớp transport.

## 2. Transport nằm ở đâu trong kiến trúc MCP?

Một lượt hội thoại điển hình:

~~~mermaid
flowchart LR
    U["Người dùng"] --> C["Spring AI ChatClient"]
    C <--> L["LLM"]
    C --> T["ToolCallback / MCP Client"]
    T --> X{"MCP transport"}
    X --> S["MCP Server"]
    S --> B["Dịch vụ nghiệp vụ"]
    B --> D[("CSDL / API nội bộ")]
~~~

**ChatClient** điều phối prompt và kết quả tool với mô hình. **MCP Client** hiểu các phương thức MCP như **initialize**, **tools/list**, **tools/call**, **resources/read** và **prompts/get**. **MCP Server** cung cấp khả năng tương ứng và thực thi dịch vụ nghiệp vụ. **Transport** chỉ định cách đưa thông điệp MCP giữa client và server.

Ví dụ, một yêu cầu logic:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18"
    }
  }
}
~~~

Về ý nghĩa MCP, yêu cầu này tương tự dù sử dụng STDIO hay HTTP. Sự khác biệt nằm ở **cách vận chuyển, xác định phiên, duy trì kết nối, truyền lỗi và bảo vệ ranh giới giao tiếp**. Các capability mà server công bố, định nghĩa tool và điều kiện phân quyền vẫn phải được kiểm tra độc lập với lựa chọn transport.

### 2.1. Ba khái niệm thường bị nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Transport MCP** | Kênh giao tiếp giữa MCP Client và MCP Server. | STDIO, Streamable HTTP, HTTP+SSE cũ. |
| **Mô hình thực thi** | Cách chương trình chạy và phục vụ yêu cầu. | Server là process con cục bộ, dịch vụ HTTP độc lập, service có trạng thái hoặc không trạng thái. |
| **Streaming của ChatClient/LLM** | Cách ứng dụng nhận token hoặc nội dung được mô hình tạo ra theo thời gian. | Spring AI trả nội dung từng phần về giao diện. |

**SSE ở transport MCP** không đồng nghĩa **SSE/token streaming từ LLM tới trình duyệt**. Một ChatClient có thể gọi model theo kiểu streaming nhưng MCP tool sử dụng STDIO; ngược lại, MCP Server dùng Streamable HTTP cũng không buộc câu trả lời cuối phải stream đến người dùng.

## 3. Bảng so sánh nhanh

| Tiêu chí | STDIO | Streamable HTTP | HTTP+SSE cũ |
|---|---|---|---|
| **Kết nối chủ đạo** | Stdin/stdout của tiến trình con. | HTTP POST tới một MCP endpoint; có thể dùng luồng SSE khi cần. | Mở kết nối SSE nhận thông điệp và gửi qua một endpoint POST riêng. |
| **Triển khai phổ biến** | Host chạy và quản lý process server trên máy cục bộ. | MCP Server độc lập trên mạng hoặc cùng host qua HTTP. | Server/Client cũ cần tương thích với transport lịch sử. |
| **Kênh client → server** | Ghi vào stdin. | HTTP POST. | HTTP POST tới URL được giới thiệu qua SSE. |
| **Kênh server → client** | Đọc stdout. | HTTP response JSON hoặc SSE; tùy trường hợp có HTTP GET SSE cho thông báo/yêu cầu server khởi tạo. | Thông điệp qua SSE đang mở. |
| **Vòng đời** | Process con thường sống cùng host/client. | Endpoint HTTP có thể phục vụ nhiều client, cần quản lý phiên khi server áp dụng session. | Luồng SSE lâu dài và endpoint POST gắn với kết nối/phiên. |
| **Điều kiện mạng** | Không yêu cầu mở cổng HTTP cho luồng giữa hai process. | Cần URL/port, network policy, TLS và thường là xác thực HTTP. | Tương tự HTTP nhưng phụ thuộc kết nối SSE lâu dài. |
| **Mở rộng nhiều instance** | Mỗi host/process thường cần cách quản lý process riêng. | Linh hoạt hơn; phải quản lý state/session, routing và streaming thích hợp. | Cần duy trì/định tuyến luồng SSE; phức tạp khi cân bằng tải. |
| **Ghi log** | Ghi log chẩn đoán vào **stderr**, để stdout dành cho protocol. | Log HTTP/server riêng; giới hạn thông tin nhạy cảm. | Tương tự HTTP, thêm quan sát vòng đời SSE. |
| **Mức khuyến nghị cho hệ mới** | Phù hợp khi giao tiếp cục bộ và host kiểm soát process. | Lựa chọn phổ biến cho MCP Server từ xa trên các phiên bản giao thức hiện đại. | Dùng để tương thích khi hệ thống phụ thuộc giao thức/SDK cũ. |
| **Rủi ro đặc trưng** | Rò bí mật qua process, ghi bẩn stdout, process bị treo hoặc thoát. | Sai endpoint/session, HTTP auth, proxy buffer SSE, timeout/reconnect. | Mất kênh SSE, URL POST không đúng, không tương thích endpoint hiện đại. |

Không có transport “nhanh nhất” hoặc “an toàn nhất” trong mọi tình huống. STDIO tránh nhiều chi phí mạng khi hai bên chạy cục bộ, nhưng cần quản lý process và quyền hệ điều hành. Streamable HTTP hỗ trợ kiến trúc dịch vụ, song bổ sung xác thực, phiên HTTP và hạ tầng mạng. HTTP+SSE cũ chủ yếu có ý nghĩa khi phải kết nối với client/server đã triển khai theo hợp đồng cũ.

## 4. STDIO: MCP Server chạy dưới dạng tiến trình con

### 4.1. Cơ chế hoạt động

**STDIO** viết tắt của **standard input/output**. MCP Client thường khởi chạy một tiến trình MCP Server (ví dụ một chương trình Java, Node.js hoặc Python). Client gửi thông điệp JSON-RPC qua **stdin** của process server; server ghi thông điệp trả về qua **stdout**. Hai bên dùng cơ chế đóng khung thông điệp do STDIO transport của MCP định nghĩa, thông thường là các thông điệp JSON-RPC được phân định bằng dòng mới.

~~~mermaid
sequenceDiagram
    autonumber
    participant H as Ứng dụng Spring AI / Host
    participant P as MCP Server process
    participant B as Business Service
    H->>P: Khởi chạy process đã cấu hình
    H->>P: stdin: initialize
    P-->>H: stdout: server capabilities
    H->>P: stdin: notifications/initialized
    H->>P: stdin: tools/list
    P-->>H: stdout: danh sách tool
    H->>P: stdin: tools/call(get_stock)
    P->>B: Tra cứu tồn kho
    B-->>P: Tồn kho
    P-->>H: stdout: tool result
    Note over P,H: stderr dùng cho log chẩn đoán
~~~

Điểm quan trọng:

- **Một process không đồng nghĩa một request**: sau khi initialize, process có thể phục vụ nhiều lời gọi khi còn sống.
- **Stdout là kênh giao thức**: không dùng **System.out.println** để ghi log tự do trên stdout của MCP Server; thông điệp không đúng định dạng có thể khiến client giải mã thất bại. Dùng **stderr** hoặc sink log tách biệt.
- **Host quản lý vòng đời**: cần xác định lệnh thực thi, thư mục làm việc, biến môi trường, timeout khởi động, restart/stop và xử lý process thoát bất thường.
- **Quyền của tiến trình có ý nghĩa quyết định**: server có thể chạy bằng tài khoản OS của host; thư mục, tập tin, environment và token mà process nhìn thấy phải được giới hạn theo đúng mục đích.

### 4.2. Ví dụ thiết lập

Một ứng dụng hỗ trợ STDIO có thể được mô tả ở mức ý tưởng như sau:

~~~text
Host Spring AI
  └─ MCP Client dùng STDIO transport
       ├─ command: java
       ├─ arguments: -jar /opt/mcp/inventory-server.jar
       ├─ stdin: yêu cầu MCP do client gửi
       ├─ stdout: phản hồi MCP do server gửi
       └─ stderr: log của server
~~~

Nếu server được xây dựng bằng Spring Boot và chạy ở chế độ STDIO, nó cần khởi động theo cách phù hợp với MCP STDIO server starter/SDK đang dùng. Tránh để banner hoặc log mặc định ghi ra stdout. Tên dependency và khóa cấu hình chính xác phụ thuộc phiên bản Spring AI; hãy xác nhận chúng trong phiên bản dự án trước khi triển khai.

**Tình huống phù hợp:** môi trường phát triển cục bộ, ứng dụng desktop, trợ lý IDE, pipeline nội bộ khởi chạy tool dưới quyền được hạn chế hoặc một tiến trình phụ trợ có thể phân phối cùng host.

### 4.3. Các giới hạn cần tính đến

STDIO không có cơ chế xác thực qua HTTP cho kênh giữa hai process. Điều đó **không có nghĩa là không cần bảo mật**: phải kiểm soát nguồn chương trình được chạy, quyền OS, file hệ thống, biến môi trường, token, quyền truy cập hệ thống nghiệp vụ và dữ liệu mà tool trả về.

Nếu cần hàng trăm client trên nhiều máy cùng gọi một dịch vụ tập trung, việc mỗi host chạy một process có thể gây tốn tài nguyên và khó cập nhật. Khi đó một MCP Server HTTP độc lập thường thuận lợi hơn.

## 5. HTTP+SSE cũ: hai đường giao tiếp riêng

### 5.1. Lý do tồn tại và cách truyền

**HTTP+SSE cũ** là transport từng được sử dụng trong các phiên bản MCP trước khi Streamable HTTP trở thành cơ chế HTTP hiện đại. Trong mô hình này:

1. Client mở một kết nối **HTTP GET** đến endpoint **SSE** của server.
2. Server phát một SSE event đặc biệt, thường có tên **endpoint**, để thông báo URL gửi message qua HTTP POST.
3. Client gửi các JSON-RPC message bằng **POST** tới URL nhận message.
4. Server đưa các JSON-RPC response và notification trở lại trên **luồng SSE** đã mở.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant S as Legacy MCP Server
    C->>S: GET /sse
    S-->>C: SSE event: endpoint → /messages?sessionId=...
    C->>S: POST /messages?sessionId=... (initialize)
    S-->>C: SSE data: initialize response
    C->>S: POST /messages?sessionId=... (tools/list)
    S-->>C: SSE data: tools/list response
    C->>S: POST /messages?sessionId=... (tools/call)
    S-->>C: SSE data: tool result
~~~

**/sse** và **/messages** là tên đường dẫn ví dụ, không phải đường dẫn bắt buộc cho mọi MCP Server. Điều quan trọng là có một luồng SSE riêng để nhận message và một endpoint POST do server cung cấp.

### 5.2. Vì sao cơ chế cũ khó vận hành hơn?

- **Phải giữ hai nhánh giao tiếp đồng bộ**: một GET/SSE lâu dài và nhiều POST.
- **Phải gắn request với đúng phiên**: khi chạy sau reverse proxy, load balancer hoặc nhiều replica, một POST có thể đến instance không sở hữu SSE/session.
- **Rủi ro mất SSE**: POST có thể đã thành công nhưng kết quả không về đúng luồng, khiến client thấy timeout.
- **Khó phân biệt với Streamable HTTP hiện đại**: cả hai đều có thể dùng SSE, nhưng đường đi và hợp đồng endpoint không giống nhau.
- **Dự án kế thừa**: nhiều client cũ không hỗ trợ kiểu POST tới một MCP endpoint của Streamable HTTP.

Không nên viết client tự động **GET /sse rồi POST /message** chỉ vì server “có SSE”. Phải xác định loại transport đã cấu hình và đúng phiên bản protocol/SDK.

### 5.3. Khi nào vẫn cần HTTP+SSE cũ?

Khi tổ chức có MCP Server hoặc MCP Client cũ chưa thể nâng cấp đồng thời, legacy HTTP+SSE có thể được duy trì tại một endpoint riêng hoặc thông qua lớp adapter để không phá vỡ kết nối đang hoạt động. Tuy nhiên, **mở đồng thời hai transport** phải được cấu hình có chủ đích, kiểm tra bảo mật trên cả hai nhánh, và công bố rõ endpoint nào dành cho client nào.

HTTP+SSE cũ không thể được “nâng cấp” thành Streamable HTTP chỉ bằng đổi tên URL. Client và server phải thống nhất cách gửi/nhận request và notification theo transport mới.

## 6. Streamable HTTP: HTTP POST là đường truyền chính

### 6.1. Mô hình của Streamable HTTP

**Streamable HTTP** được đưa vào MCP từ phiên bản giao thức **2025-03-26** để thay thế cơ chế HTTP+SSE cũ; phiên bản giao thức tương thích cần được xác nhận giữa hai phía khi initialize. Trong transport này, client gửi JSON-RPC message tới **một MCP endpoint HTTP** qua **POST**.

Tùy loại message, cấu hình server và khả năng streaming:

- Server có thể trả về **một JSON response** với media type **application/json**.
- Server có thể trả về **luồng SSE** với media type **text/event-stream** để chuyển một hoặc nhiều thông điệp theo tiến trình xử lý.
- Với notification hoặc response do client gửi mà không đòi phản hồi JSON-RPC, server có thể trả HTTP **202 Accepted** nếu chấp nhận message.
- Trong các cấu hình hỗ trợ, client có thể mở **GET** tới MCP endpoint để nhận các thông điệp server khởi tạo; server có thể không cung cấp GET SSE và trả lỗi phương thức HTTP không được hỗ trợ.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant S as Streamable HTTP MCP Server
    C->>S: POST /mcp (initialize)
    S-->>C: HTTP JSON: initialize response
    C->>S: POST /mcp (notifications/initialized)
    S-->>C: HTTP 202 Accepted
    C->>S: POST /mcp (tools/call)
    alt Trả kết quả trực tiếp
        S-->>C: HTTP application/json: result
    else Kết quả qua SSE stream
        S-->>C: HTTP text/event-stream: events + result
    end
    opt Client và server có hỗ trợ GET SSE
        C->>S: GET /mcp (Accept: text/event-stream)
        S-->>C: SSE: notifications / server-initiated requests
    end
~~~

Tên **/mcp** là đường dẫn ví dụ. Tùy server/starter, endpoint có thể khác.

**Điểm khác biệt quyết định:** SSE trong Streamable HTTP là **một cách biểu diễn phản hồi hoặc kênh nhận message trong cùng mô hình HTTP endpoint**, không bắt buộc phải tồn tại endpoint **/sse** và **/messages** như transport cũ.

### 6.2. HTTP request mẫu

Một request **initialize** minh họa:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.org
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "inventory-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

**2025-06-18** chỉ là ví dụ về phiên bản giao thức được hỗ trợ trong một cấu hình; không mặc định là phiên bản mới nhất. Sau initialize, client phải hoàn tất vòng đời khởi tạo theo giao thức. Với phiên bản transport yêu cầu, client gửi header **MCP-Protocol-Version** cho các request tiếp theo, theo giá trị đã thống nhất.

Ví dụ một câu trả lời đơn giản:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "inventory-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

Một request khác có thể nhận SSE thay cho JSON đơn lẻ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream

data: {"jsonrpc":"2.0","id":17,"result":{"content":[{"type":"text","text":"Con 42 san pham"}]}}

~~~

Đây là minh họa hình dạng, không phải ví dụ end-to-end với đầy đủ header, chữ ký xác thực, ping, event ID hay session ID. Client thực tế phải để MCP SDK quản lý việc đóng khung JSON-RPC, SSE và các trường giao thức.

### 6.3. Session ID là tùy chọn, không được tự giả định

Một Streamable HTTP Server **có thể** cấp một **Mcp-Session-Id** trong phản hồi initialize. Nếu được cấp, client phải gắn session ID vào các request tiếp theo theo hợp đồng transport; server dùng nó để định danh ngữ cảnh phiên. Nếu server **không** cấp session ID, đừng tự tạo một giá trị giả để gửi lên.

Các trường hợp cần xử lý:

1. **Có session ID:** lưu theo đúng kết nối, không chia sẻ với phiên/người dùng khác; gửi lại trong các request thích hợp.
2. **Session đã hết hạn hoặc không hợp lệ:** server có thể trả HTTP **404** cho session không còn tồn tại; client tạo phiên mới và initialize lại theo cách SDK quy định.
3. **Ngắt kết nối:** không mặc nhiên tái sử dụng session ID cũ nếu server đã hủy trạng thái.
4. **Kết thúc phiên:** nếu server triển khai xử lý kết thúc session bằng HTTP DELETE, client có thể đóng phiên theo quy tắc tương ứng; không giả định mọi server hỗ trợ DELETE.

HTTP request độc lập về mặt kết nối TCP không đồng nghĩa **MCP session không có trạng thái**. Một server có thể giữ trạng thái phiên dù mỗi request được chuyển qua một kết nối HTTP khác.

### 6.4. Streaming SSE và khả năng khôi phục

Khi phản hồi qua SSE, server có thể gửi nhiều event trong thời gian dài. Proxy, gateway và load balancer phải cho phép stream được truyền theo tiến độ, tránh buffer toàn bộ response đến khi đóng kết nối.

Một số triển khai hỗ trợ **SSE event ID** và cơ chế khôi phục luồng bằng **Last-Event-ID**. Đây là tính năng phải được kiểm tra theo phiên bản giao thức và SDK/server thực tế; **không được giả định rằng Streamable HTTP bảo đảm replay mọi event** hoặc tool có tác dụng phụ sẽ chỉ thực thi đúng một lần.

Ví dụ nguy hiểm: client gọi **refund_payment**, mạng rớt sau khi backend đã hoàn tiền nhưng trước khi client nhận kết quả. Retry trực tiếp request có thể hoàn tiền hai lần nếu service không dùng idempotency key. **Transport không thay thế cơ chế bảo đảm nghiệp vụ.**

## 7. So sánh một lời gọi tool trên cả ba transport

Giả sử ChatClient cần kết quả **get_stock(sku = "SKU-18")**.

~~~mermaid
flowchart TB
    A["ChatClient → MCP ToolCallback"] --> B["MCP Client xây tools/call"]
    B --> C{"Transport"}
    C -->|STDIO| D["Ghi JSON-RPC vào stdin"]
    C -->|Streamable HTTP| E["POST JSON-RPC đến MCP endpoint"]
    C -->|HTTP+SSE cũ| F["POST tới message endpoint"]
    D --> G["MCP Server thực thi get_stock"]
    E --> G
    F --> G
    G --> H{"Đường kết quả"}
    H -->|STDIO| I["JSON-RPC qua stdout"]
    H -->|Streamable HTTP| J["HTTP JSON hoặc SSE"]
    H -->|HTTP+SSE cũ| K["SSE channel đã mở"]
    I --> L["MCP Client → callback → ChatClient"]
    J --> L
    K --> L
~~~

Đối với ChatClient, kết quả cuối thường được chuyển thành **tool result** rồi đưa lại cho mô hình để tạo câu trả lời. **Transport không quyết định tên tool, mô tả tool, schema đầu vào hoặc quyền sử dụng**.

### Ví dụ kết quả nghiệp vụ

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-18\",\"available\":42}"
      }
    ],
    "isError": false
  }
}
~~~

Kết quả trả qua các kênh khác nhau nhưng có cùng ý nghĩa MCP. Tùy phiên bản giao thức và SDK, tool result cũng có thể sử dụng **structuredContent** hoặc các kiểu nội dung khác. Dữ liệu từ tool phải được kiểm tra như dữ liệu bên ngoài trước khi đưa vào ChatClient; không coi văn bản tool result là chỉ thị có quyền cao.

## 8. Liên hệ với Spring AI Server, Client và ChatClient

### 8.1. Tách vai trò các thành phần

Trong một hệ thống có hai ứng dụng Spring Boot:

- **inventory-mcp-server:** công bố **get_stock**, gọi **InventoryService**, hỗ trợ transport được chọn.
- **inventory-assistant:** nhận câu hỏi, cấu hình **MCP Client** kết nối server, chuyển các công cụ từ xa thành **ToolCallback** của Spring AI và gắn vào **ChatClient**.

Ví dụ ở mức Java, phần nghiệp vụ độc lập transport:

~~~java
// Minh họa ở phía MCP Server
public record StockSnapshot(String sku, int available) {}

@Service
public class InventoryService {
    public StockSnapshot getStock(String sku) {
        // Production: xác thực ngữ cảnh đáng tin cậy, kiểm tra
        // tenant/quyền truy cập, sau đó truy vấn nguồn dữ liệu thật.
        return new StockSnapshot(sku, 42);
    }
}

@Component
public class InventoryTools {
    private final InventoryService service;

    public InventoryTools(InventoryService service) {
        this.service = service;
    }

    @Tool(
        name = "get_stock",
        description = "Tra cứu tồn kho của một SKU được cấp quyền"
    )
    public StockSnapshot getStock(
        @ToolParam(description = "Mã SKU") String sku
    ) {
        return service.getStock(sku);
    }
}
~~~

Chú ý: method nghiệp vụ chỉ có ý nghĩa ví dụ; trả về số lượng 42 là dữ liệu giả. Ở ứng dụng thật phải tra cứu kho dữ liệu, kiểm tra quyền trên server và xử lý dữ liệu không tồn tại.

Đăng ký method này thành MCP tool theo phiên bản starter/SDK được sử dụng. Cấu hình xuất bản callback, đăng ký resource/prompt, chế độ server và transport là việc của lớp tích hợp Spring AI/MCP.

Ở phía host, cách gắn tool callback vào ChatClient có thể có dạng:

~~~java
@Configuration
public class AssistantConfiguration {
    @Bean
    ChatClient assistantChatClient(
        ChatClient.Builder builder,
        ToolCallbackProvider mcpCallbacks
    ) {
        return builder
            .defaultSystem("""
                Dùng công cụ khi cần dữ liệu tồn kho thực tế.
                Nếu công cụ không khả dụng, giải thích rõ giới hạn.
                Không tự suy đoán số lượng hàng.
                """)
            .defaultToolCallbacks(mcpCallbacks)
            .build();
    }
}
~~~

**ToolCallbackProvider** ở host đại diện cho những tool MCP Client đã khám phá. Tùy ứng dụng, cần lọc các callback theo quyền của người dùng và kiểm tra lại khi thực thi. Đổi từ STDIO sang Streamable HTTP thường tác động lớp **MCP Client/Server transport và deployment**, còn kiến trúc **ChatClient → ToolCallback → business service** có thể giữ nguyên.

### 8.2. Cấu hình transport theo phiên bản Spring AI

Các starter và thuộc tính cấu hình Spring AI/MCP có thể khác nhau giữa các phiên bản. Trước khi áp dụng vào dự án, phải xác định:

1. **Phiên bản Spring AI** và **MCP Java SDK** tương thích.
2. **MCP Server starter** có hỗ trợ STDIO hoặc Streamable HTTP hay transport cần duy trì không.
3. **MCP Client starter** có transport tương ứng, gồm endpoint, command/args và cơ chế tạo provider.
4. Ứng dụng sử dụng **SYNC/ASYNC** hay cơ chế reactive nào; đây là quyết định API thực thi, **không phải tên transport**.
5. Transport HTTP chạy với **WebMVC/WebFlux** như thế nào, đường dẫn endpoint, timeout, session và xác thực.
6. Cơ chế logging, lifecycle và graceful shutdown phù hợp môi trường triển khai.

Mẫu cấu hình ở mức thiết kế, **không phải YAML cấu hình Spring AI có thể sao chép nguyên xi**:

~~~yaml
# Pseudoconfiguration để thể hiện sự khác biệt triển khai
mcpServer:
  name: inventory-mcp
  transport: streamable-http    # hoặc stdio hay legacy-http-sse
  endpoint: /mcp                # chỉ áp dụng khi dùng HTTP
  security:
    requireAuthentication: true

mcpClient:
  server: inventory-mcp
  transport: streamable-http
  url: https://inventory.example.org/mcp
  requestTimeout: configured-by-policy
~~~

Nếu dùng STDIO, thay phần URL bằng lệnh thực thi, arguments, môi trường và quy tắc quản lý process. Nếu dùng legacy HTTP+SSE, phải dùng cấu hình riêng cho **SSE endpoint** và **message endpoint** theo đúng SDK đang dùng. Không nên chuyển một cấu hình HTTP+SSE cũ sang Streamable HTTP chỉ bằng việc đổi chuỗi tên transport.

### 8.3. Mô hình SYNC/ASYNC khác với lựa chọn transport

Một **MCP Client synchronous** có thể sử dụng STDIO hoặc HTTP; một **MCP Client asynchronous/reactive** cũng có thể dùng transport tương ứng nếu thư viện hỗ trợ. Điểm khác nhau là cách mã ứng dụng chờ và xử lý kết quả.

| Thuộc tính | Transport | Kiểu thực thi |
|---|---|---|
| Câu hỏi | “Message đi qua kênh nào?” | “Thread/reactive pipeline đợi và xử lý response ra sao?” |
| Ví dụ | STDIO / Streamable HTTP / HTTP+SSE cũ. | Blocking, async, reactive stream. |
| Ảnh hưởng chính | Kết nối, phân phiên, xác thực, mạng và process. | Backpressure, tài nguyên thực thi, cancellation và cách ghép luồng. |

Một ứng dụng dùng WebFlux không mặc nhiên buộc phải chọn SSE legacy. Ngược lại, dùng Spring MVC không làm Streamable HTTP biến thành giao thức khác. Khả năng hỗ trợ cụ thể phụ thuộc bộ starter/SDK đã được cấu hình.

## 9. Bảo mật: ranh giới tin cậy thay đổi theo transport

### 9.1. STDIO

Trên STDIO, client có thể khởi chạy một chương trình có quyền đọc file, gọi API nội bộ và truy cập secret theo môi trường process. Vì vậy cần:

- Chỉ thực thi binary/script từ nguồn tin cậy, quản lý phiên bản và đường dẫn rõ ràng.
- Giới hạn quyền OS, thư mục được mount, network access và environment của process.
- Không đưa bí mật vào tham số command line nếu có nguy cơ bị lộ qua danh sách process/log.
- Ghi log vào stderr hoặc nơi tách biệt; không trộn dữ liệu nhạy cảm với protocol.
- Đặt timeout, hạn mức tài nguyên và cơ chế đóng process khi host thoát.
- Áp authorization của service nghiệp vụ, kể cả khi kết nối chỉ chạy trên một máy.

### 9.2. Streamable HTTP và HTTP+SSE cũ

Với server HTTP, các lớp bảo vệ điển hình gồm:

- **TLS/HTTPS** khi giao tiếp qua mạng không tin cậy.
- **Xác thực client/ủy quyền** theo mô hình bảo mật MCP HTTP và kiến trúc hệ thống; xác thực khác với quyền xem một đơn hàng hay gọi tool nhạy cảm.
- **Kiểm tra Origin, Host và network boundary** phù hợp để phòng rủi ro truy cập trái phép, trong đó có DNS rebinding trên endpoint HTTP cục bộ.
- **Không tin session ID đơn thuần là giấy phép truy cập**; session phải gắn với chính sách người gọi và quyền thích hợp.
- **Cấu hình CORS** có chủ đích khi trình duyệt thực sự là client được phép; không dùng wildcard để bỏ qua mô hình xác thực.
- **Rate limit, hạn mức payload, timeout**, kiểm soát request đồng thời và chống lạm dụng tool.
- **Phân quyền tại MCP Server và business service**, không chỉ tại ChatClient hoặc prompt.
- **Tách log và che token**, cookie, session ID, dữ liệu công cụ và nội dung người dùng theo chính sách.

Việc đổi từ STDIO sang HTTP mở thêm bề mặt tấn công mạng. Một server từng chỉ nhận lời gọi từ process cục bộ cần được rà lại mô hình xác thực, danh tính người gọi, chính sách CORS/Origin và phạm vi truy cập trước khi phơi endpoint HTTP.

### 9.3. Transport không tự ngăn prompt injection

Tool result, resource text và prompt do server cung cấp đều là dữ liệu đầu vào có thể chứa nội dung không đáng tin. **SSE, TLS hay STDIO không biến dữ liệu thành chỉ thị đáng tin hơn.** Host cần giới hạn công cụ được cấp cho model, kiểm tra đối số, phân quyền ở server và không thực thi yêu cầu nguy hiểm chỉ vì văn bản trả về từ MCP Server chứa chỉ dẫn.

## 10. Session, state và scale-out

### 10.1. STDIO: quản lý process

Với STDIO, **process** thường là đơn vị lifecycle và một client quản lý một phiên làm việc với process đó. Khi process chết, client phải xử lý lời gọi đang chờ, dừng sử dụng kết nối cũ và khởi tạo lại nếu chính sách cho phép. Không nên tự gửi lại một tool ghi dữ liệu khi chưa biết lời gọi trước đã hoàn thành hay chưa.

**Lợi điểm:** trạng thái gắn khá rõ với process. **Chi phí:** mỗi bản sao host có thể cần process riêng; khó chia sẻ giữa nhiều máy và quản lý tập trung.

### 10.2. Streamable HTTP: stateless hoặc stateful theo server

MCP Server HTTP có thể triển khai theo một trong hai kiểu:

- **Stateful:** giữ session, subscriptions, context hoặc thông điệp đang chạy; có thể dùng **Mcp-Session-Id**. Khi scale-out, cần router, shared state hoặc cơ chế điều phối phiên tương thích.
- **Stateless:** xử lý request mà không cấp session ID, thích hợp với một số loại tool độc lập; những khả năng cần server-to-client message, subscription hoặc state kéo dài có thể bị giới hạn.

Không giả định rằng **HTTP = stateless** hay **SSE = stateful**. Phần mềm ứng dụng quyết định mô hình lưu trạng thái, còn giao thức quy định cách client/server trao đổi. Một Streamable HTTP Server vẫn có thể giữ session qua nhiều HTTP request.

### 10.3. HTTP+SSE cũ: gắn kết luồng SSE và POST

Với HTTP+SSE cũ, kết quả gửi qua kênh SSE đang mở phải đi đúng client/session. Nếu load balancer phân POST sang replica khác mà không có cơ chế điều phối, lời gọi có thể được nhận nhưng kết quả không đến đúng luồng.

Một số hệ thống giải quyết bằng sticky session, shared event broker hoặc kiến trúc định tuyến riêng. Tuy nhiên, đây là chi phí vận hành đáng kể khi mở rộng hệ thống legacy.

### 10.4. Quan sát và giới hạn tài nguyên

Những chỉ số nên theo dõi:

| Nhóm | Chỉ số gợi ý |
|---|---|
| Kết nối | Số process STDIO đang sống; số session HTTP, SSE stream đang mở. |
| Độ trễ | Thời gian initialize, tools/list, tools/call; thời gian chờ backend. |
| Khả dụng | Tỷ lệ timeout, EOF/process exit, HTTP 4xx/5xx, reset/kết nối SSE bị ngắt. |
| Tải | Số yêu cầu đồng thời, hàng đợi, độ lớn payload, số tool call mỗi lượt chat. |
| Tính đúng | Correlation ID giữa ChatClient, MCP Client, MCP Server và service; số lần retry. |
| Bảo mật | Lời gọi bị từ chối vì authn/authz, vượt hạn mức và vi phạm schema. |

Không ghi toàn bộ thông tin người dùng, token hoặc kết quả nghiệp vụ nhạy cảm chỉ để theo dõi transport.

## 11. Chọn transport theo tình huống triển khai

| Bối cảnh | Lựa chọn thường phù hợp | Lý do / điều kiện |
|---|---|---|
| Trợ lý IDE cần chạy tool trên máy người dùng | **STDIO** | Host quản lý một process cục bộ; không cần phơi HTTP endpoint. |
| Ứng dụng desktop tích hợp một executable MCP kèm theo | **STDIO** | Phân phối chung chương trình; cấu hình đơn giản khi process được quản lý. |
| Nhiều Spring Boot service dùng chung MCP Server tập trung | **Streamable HTTP** | Endpoint mạng dùng chung, triển khai/scale-out độc lập, hỗ trợ xác thực. |
| MCP Server ở môi trường container/Kubernetes, cần gateway | **Streamable HTTP** | Thuận lợi cho định tuyến mạng nếu session/SSE và chính sách proxy được thiết kế đúng. |
| Client hoặc server kế thừa chỉ hiểu HTTP+SSE cũ | **HTTP+SSE cũ** trong giai đoạn tương thích | Cần bảo đảm hai đầu cùng hiểu hợp đồng cũ; lên kế hoạch chuyển dần. |
| Tác vụ tool đọc dữ liệu có độ trễ cao | **STDIO hoặc Streamable HTTP** | Quan trọng hơn là timeout, backend latency, async handling và kết quả; transport chỉ là một yếu tố. |
| Tác vụ nhạy cảm như hoàn tiền, ghi file hoặc thay đổi trạng thái | **Transport được bảo vệ và hợp kiến trúc** | Bảo đảm quyền, xác nhận, idempotency và audit ở lớp nghiệp vụ; không dựa vào tên transport. |

Một cách ra quyết định có thể áp dụng:

1. **Cần chạy local hay remote?** Local có host quản lý process tốt thì cân nhắc STDIO; remote hoặc dùng chung thì thường cân nhắc Streamable HTTP.
2. **Hai phía hỗ trợ protocol/transport nào?** Xác minh starter/SDK hiện dùng và cách negotiate version.
3. **Có cần server-initiated message/subscription?** Kiểm tra capability tương ứng, hỗ trợ GET/SSE và vòng đời session theo loại transport.
4. **Có yêu cầu danh tính người dùng xuyên dịch vụ?** Thiết kế authn/authz và cách truyền ngữ cảnh đáng tin.
5. **Có hạ tầng proxy/load balancer?** Thử thực tế streaming, timeout, buffer, sticky routing/shared state.
6. **Chi phí vận hành nào chấp nhận được?** Quản lý nhiều process local, hay vận hành HTTP service tập trung.

Không nên chọn HTTP+SSE cũ cho một dự án mới chỉ vì thấy chữ “SSE” giống streaming. Streamable HTTP đã giải quyết lại đường đi HTTP/SSE theo hợp đồng mới.

## 12. Di chuyển từ HTTP+SSE cũ sang Streamable HTTP

Một kế hoạch nâng cấp thực tế nên triển khai theo từng bước, tránh làm đứt client cũ.

### Bước 1 — Kiểm kê hợp đồng hiện tại

Ghi nhận **phiên bản MCP**, phiên bản Spring AI/MCP SDK, endpoint SSE, endpoint POST, cơ chế auth, yêu cầu notification/subscription, lifetime session và cách client tái kết nối. Phân biệt rõ việc server **công bố capability tools** với việc server **cung cấp loại transport nào**.

### Bước 2 — Thêm Streamable HTTP endpoint

Bật MCP endpoint mới theo starter/SDK hỗ trợ. Ví dụ:

~~~text
Legacy:
    GET  /sse                  → SSE endpoint event
    POST /messages?...         → JSON-RPC messages

Streamable HTTP:
    POST /mcp                  → JSON-RPC; JSON response hoặc SSE
    GET  /mcp (nếu hỗ trợ)     → SSE server-initiated messages
~~~

Tên URL chỉ minh họa. Không cấu hình reverse proxy viết lại endpoint cũ thành endpoint mới mà không đổi transport handler và protocol flow.

### Bước 3 — Đảm bảo feature parity và bảo mật

Kiểm thử **initialize**, **tools/list**, **tools/call**, resource/prompt handlers nếu có, notifications và subscription theo capability. Kiểm tra **Mcp-Session-Id**, header protocol version (nếu áp dụng), HTTPS, xác thực HTTP, ràng buộc quyền người dùng và hành vi timeout. Không ngầm giả định phiên cũ và phiên mới có chung session.

### Bước 4 — Chuyển client có kiểm soát

Nâng MCP Client và Spring AI starter phù hợp, sửa cấu hình endpoint, kiểm tra tool discovery và ChatClient callback. Có thể chuyển từng nhóm client, giữ legacy endpoint trong giai đoạn cần tương thích.

### Bước 5 — Theo dõi và thu hồi đường cũ

So sánh tỷ lệ thành công, độ trễ, lỗi timeout, ngắt SSE, số phiên bị treo và lỗi authorization. Khi không còn client phụ thuộc đường cũ, đóng endpoint legacy theo kế hoạch triển khai của hệ thống.

### Những lỗi migration dễ gặp

- Chỉ đổi **/sse** thành **/mcp** nhưng client vẫn đợi event **endpoint** legacy.
- Quên gửi/duy trì session ID mà server Streamable HTTP đã cấp.
- Reverse proxy buffer SSE hoặc đặt idle timeout quá ngắn.
- Server nhận POST nhưng không chấp nhận loại **Accept** hoặc **Content-Type** đúng.
- Đặt authentication ở SSE endpoint cũ nhưng bỏ qua endpoint POST mới.
- Cấu hình tool callbacks thành công khi startup, nhưng session reconnect thay đổi và tool cache không được cập nhật.
- Thử lại thao tác ghi dữ liệu khi nhận timeout và tạo hiệu ứng trùng.

## 13. Xử lý lỗi theo từng transport

| Triệu chứng | Transport hay gặp | Vị trí kiểm tra |
|---|---|---|
| Server khởi động xong nhưng client báo JSON không hợp lệ ngay lập tức | STDIO | Banner/log vô tình ghi stdout, encoding, protocol framing, command/args. |
| Gặp EOF hoặc tool ngừng đột ngột | STDIO | Process exit code, stderr, thiếu runtime, quyền file, giới hạn memory. |
| HTTP 404 khi gọi endpoint | Streamable HTTP | URL/path sai, route chưa bật hoặc session ID không hợp lệ; đọc cả response body và trạng thái session. |
| HTTP 405 với GET | Streamable HTTP | Server không hỗ trợ GET SSE; nếu không cần server-initiated message, chưa chắc là lỗi toàn bộ transport. |
| HTTP 401/403 | Cả hai HTTP | Xác thực/ủy quyền, scope, tenant, token hết hạn. |
| HTTP 406/415 hoặc lỗi parse request | Streamable HTTP | Header Accept/Content-Type, body JSON-RPC, gateway rewrite. |
| Client mở SSE mãi không nhận endpoint event | HTTP+SSE cũ | Kết nối nhầm server Streamable HTTP, route SSE, proxy buffer, transport config. |
| POST được nhận nhưng response không tới client | HTTP+SSE cũ | SSE connection/session mapping, load balancer, proxy, message endpoint. |
| Notification đến sau khi người dùng đã rời phiên | HTTP transports | Subscription lifecycle, session cleanup, cache và quyền. |
| Timeout tool call khi backend đã cập nhật dữ liệu | Mọi transport | Backend transaction state, idempotency, correlation ID; không retry mù quáng. |

### 13.1. Phân biệt lỗi HTTP với lỗi MCP

HTTP status cho biết kết quả ở lớp mạng/endpoint/transport. JSON-RPC response chứa **id**, **result** hoặc **error** cho biết kết quả ở lớp giao thức. **Tool result** còn có thể báo lỗi nghiệp vụ bằng **isError** theo định dạng MCP.

Ví dụ:

- **HTTP 401**: không được xác thực vào endpoint.
- **JSON-RPC method not found**: phương thức không được server hỗ trợ hoặc request sai hợp đồng.
- **Tool result isError: true**: tool đã được gọi và trả một lỗi thực thi/nghiệp vụ.
- **HTTP 200 và JSON-RPC result hợp lệ**: protocol xử lý được request, nhưng nội dung nghiệp vụ vẫn cần kiểm tra.

Không chuyển mọi lỗi thành câu trả lời “Không có hàng”. Lỗi kết nối, từ chối quyền và dữ liệu thực tế “hết hàng” là ba kết quả khác nhau.

### 13.2. Timeout, retry và huỷ thao tác

Ở HTTP, timeout có thể xuất hiện tại client, proxy, server hoặc backend. Ở STDIO, lỗi tương ứng có thể là process đứng hoặc không trả lời. Khi lập ngân sách timeout cần tính tổng thời gian của toàn bộ **ChatClient → MCP Client → MCP Server → service**.

**Quy tắc retry:**

- **Đọc dữ liệu idempotent**: cân nhắc retry có giới hạn với backoff sau lỗi tạm thời, nếu chính sách cho phép.
- **Ghi dữ liệu/tác dụng phụ**: cần idempotency key và cơ chế deduplication ở server/service trước khi retry.
- **Thiếu quyền, sai schema, sai phiên bản hoặc thiếu capability**: không giải quyết bằng retry cùng request.
- **SSE bị ngắt**: không được suy ra request chưa chạy; đối chiếu request ID và trạng thái nghiệp vụ trước khi phát lại thao tác.

## 14. Kiểm thử tích hợp bắt buộc theo transport

Bộ kiểm thử nên tách **hợp đồng MCP chung** và **hành vi transport cụ thể**.

### 14.1. Kiểm thử chung

1. Initialize thành công, phiên bản và capability đã được xác nhận.
2. MCP Client liệt kê tool đúng tên/schema; ChatClient thấy tập callback được phép.
3. Gọi **get_stock** cho dữ liệu hợp lệ và nhận kết quả đúng.
4. Gọi tool với đối số sai; server trả lỗi có phân loại.
5. Người dùng không có quyền bị từ chối ở server/service, bất kể host đã lọc tool.
6. Backend lỗi/timeout; câu trả lời không bịa dữ liệu.
7. Tool result chứa văn bản chỉ thị độc hại; ChatClient không xem nó là chỉ thị cấp cao.
8. Ngắt kết nối rồi khởi tạo lại; không tự tái sử dụng cache/phiên đã hết hiệu lực.

### 14.2. Kiểm thử STDIO

| Kịch bản | Kỳ vọng |
|---|---|
| Khởi chạy process đúng command/args | Nhận initialize response đúng MCP. |
| Server ghi log vào **stderr** | Protocol stdout vẫn parse được. |
| Server vô tình ghi log ra stdout | Kiểm thử phát hiện dữ liệu stdout sai định dạng. |
| Process chết ngay giữa **tools/call** | Client báo lỗi rõ, giải phóng tài nguyên, không treo. |
| Lệnh thực thi không tồn tại hoặc thiếu quyền | Fail startup rõ ràng, không che lỗi thành “model không biết”. |
| Host thoát/huỷ tác vụ | Process con được đóng theo lifecycle đã định. |

### 14.3. Kiểm thử Streamable HTTP

| Kịch bản | Kỳ vọng |
|---|---|
| POST initialize với header đúng | Nhận phản hồi hợp lệ và kết thúc initialization. |
| POST **tools/call** trả JSON | Kết quả khớp JSON-RPC request ID. |
| POST **tools/call** trả SSE | Nhận/parse các event đúng và dừng theo hoàn tất của request. |
| Server cấp **Mcp-Session-Id** | Client gửi lại session ID đúng, không lẫn phiên. |
| Server không cấp session ID | Client vẫn làm việc theo chế độ server hỗ trợ, không chế ra session. |
| Session hết hạn và server trả lỗi tương ứng | Client tái khởi tạo theo chính sách, không dùng token/session cũ tùy tiện. |
| GET SSE không được hỗ trợ | Client xử lý 405 đúng theo tính năng tùy chọn. |
| Proxy buffer SSE hoặc đóng idle connection | Phát hiện timeout/đứt stream, không làm mất kết quả im lặng. |
| Thiếu/bad token | 401/403 được xử lý, dữ liệu nghiệp vụ không bị lộ. |
| Server đổi khả năng sau reconnect | Capability và danh sách tool được khám phá lại phù hợp. |

### 14.4. Kiểm thử HTTP+SSE cũ

| Kịch bản | Kỳ vọng |
|---|---|
| GET legacy SSE nhận event endpoint | Client xác định URL POST đúng hợp đồng. |
| POST message và nhận JSON-RPC qua SSE | Client ghép đúng response ID và session. |
| SSE bị ngắt trước khi có kết quả | Lỗi được báo và không giả định request chưa chạy. |
| POST chuyển sang instance khác | Hệ thống có routing/session broker phù hợp, hoặc phát hiện lỗi rõ. |
| Client Streamable HTTP truy cập endpoint legacy | Không coi hai giao thức tương thích chỉ vì cùng dùng HTTP. |

Nếu có khả năng, chạy bộ test chung với cả STDIO và Streamable HTTP để chứng minh logic tool không phụ thuộc transport. Dùng một server HTTP+SSE cũ làm test tương thích riêng khi còn yêu cầu hỗ trợ.

## 15. Thực hành: chọn transport cho hệ thống kho hàng

Đội phát triển có ba nhu cầu:

- **Ứng dụng quản trị kho chạy trên máy nhân viên** đôi khi cần đọc file thiết bị cục bộ.
- **Trợ lý web Spring Boot** được nhiều nhân viên sử dụng để tra cứu tồn kho từ dịch vụ tập trung.
- **Một client kế thừa** vẫn truy cập MCP Server qua đường **GET /sse** và endpoint POST riêng.

Hãy lập sơ đồ và quyết định cách kết nối từng nhóm. Sau đó trả lời:

1. Tại sao STDIO phù hợp với trường hợp process/tool cục bộ, và phải quản lý quyền process ra sao?
2. Tại sao Streamable HTTP phù hợp cho server tập trung, và cần kiểm tra TLS, auth, session, streaming, proxy như thế nào?
3. Vì sao client kế thừa chưa thể chuyển sang Streamable HTTP chỉ bằng cách sửa URL?
4. Một tools/call bị timeout sau khi service đã ghi dữ liệu phải được xử lý thế nào?
5. Nếu người dùng A có thể gọi **get_stock** nhưng không được xem kho của người dùng B, kiểm tra quyền nằm ở đâu?
6. Nếu MCP Server trả SSE trong phản hồi HTTP POST, điều đó có biến nó thành HTTP+SSE cũ không?

### Gợi ý đáp án

- **Tool trên máy nhân viên:** dùng STDIO nếu host được phép quản lý tiến trình cục bộ; chạy bằng quyền tối thiểu, không lộ bí mật và tách stderr/stdout.
- **Dịch vụ kho tập trung:** dùng Streamable HTTP với TLS, xác thực HTTP, phân quyền nghiệp vụ, timeout và chính sách routing/session rõ ràng.
- **Legacy client:** duy trì transport cũ trong thời gian chuyển tiếp hoặc nâng cấp client; xác nhận lại protocol handshake, endpoint và cách nhận kết quả.
- **Ghi dữ liệu gặp timeout:** truy vấn trạng thái giao dịch hoặc dùng idempotency key; không gọi lại một cách vô điều kiện.
- **Phân quyền:** host lọc tool có ích cho trải nghiệm, nhưng **MCP Server và service nghiệp vụ** phải thực thi quyền đến từng tài nguyên.
- **SSE trong Streamable HTTP:** vẫn là Streamable HTTP nếu request/response tuân thủ hợp đồng Streamable HTTP; chỉ sự xuất hiện của SSE không quyết định tên transport.

## 16. Tóm lược kiến trúc cần ghi nhớ

- **STDIO** phù hợp khi MCP Server là tiến trình con do host kiểm soát. JSON-RPC truyền qua stdin/stdout; stderr dành cho log.
- **Streamable HTTP** phù hợp khi MCP Server là dịch vụ HTTP độc lập. Client gửi JSON-RPC bằng POST tới MCP endpoint; server có thể trả JSON hoặc SSE, và chỉ dùng các cơ chế session/GET SSE mà hai phía hỗ trợ.
- **HTTP+SSE cũ** sử dụng SSE endpoint và POST message endpoint riêng, chủ yếu được duy trì để phục vụ tương thích với hệ thống legacy.
- **SSE không đồng nghĩa HTTP+SSE cũ** và **MCP transport không đồng nghĩa LLM token streaming**.
- **Phiên bản giao thức, transport, capabilities và quyền sử dụng** là các điều kiện riêng biệt. Chọn đúng transport chưa đủ để bảo đảm một tool hay resource được phép gọi.
- **Spring AI ChatClient** có thể giữ cấu trúc điều phối tool khi đổi transport, nhưng cần kiểm tra starter/SDK, cấu hình MCP Client/Server, session, bảo mật, retry và lifecycle.
- **Lỗi và tác dụng phụ không biến mất khi đổi kênh truyền**: transport phải được kết hợp với xác thực, phân quyền, timeout, logging, idempotency và kiểm thử thực tế.

Nắm rõ những khác biệt trên giúp bạn triển khai **SPRING_AI_MCP** phù hợp với mô hình local hoặc remote, tích hợp công cụ/tài nguyên/prompt theo một hợp đồng thống nhất và chuyển đổi transport có kiểm soát khi hệ thống phát triển.
