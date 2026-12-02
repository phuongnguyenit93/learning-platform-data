# Phân biệt SSE trong Streamable HTTP với transport HTTP SSE cũ

> **Mục tiêu bài học:** Phân biệt được hai cách MCP sử dụng Server-Sent Events (SSE), đọc đúng luồng thông điệp trên mạng, lựa chọn transport tương thích cho MCP Client/Server trong Spring AI và chẩn đoán những lỗi phổ biến khi chuyển từ HTTP+SSE đời trước sang Streamable HTTP.

**Ngữ cảnh:** Bài thuộc chương **Lựa chọn transport và mô hình thực thi** của module **SPRING_AI_MCP**. Trong module này, ứng dụng Spring AI dùng MCP để khám phá và gọi **tools**, đọc **resources**, lấy **prompts** và tích hợp công cụ với `ChatClient`. Chủ đề hôm nay chỉ bàn về **cách vận chuyển thông điệp MCP qua HTTP**: cùng nhìn thấy chữ “SSE” trong tài liệu nhưng hai kiểu kết nối có hợp đồng rất khác nhau.

## 1. Hai khái niệm dễ bị gọi chung là “MCP SSE”

**Server-Sent Events (SSE)** là cơ chế truyền sự kiện dạng văn bản qua một phản hồi HTTP có `Content-Type: text/event-stream`. Một sự kiện có thể chứa tên, dữ liệu và ID, chẳng hạn:

```text
event: message
id: evt-42
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

Trong ví dụ, chuỗi `data` là một thông điệp JSON-RPC được nhúng vào sự kiện SSE. SSE là **cách mã hóa và truyền các sự kiện trong một luồng HTTP**; nó không quy định tên method MCP, phân quyền hay dữ liệu của công cụ.

MCP có hai thiết kế HTTP đáng phân biệt:

1. **Transport HTTP+SSE đời trước (legacy HTTP SSE):** Client mở **một luồng SSE riêng** từ Server; Server gửi một sự kiện `endpoint` để chỉ URL mà Client phải dùng cho những lần POST tiếp theo. Các thông điệp trả về Server → Client đi qua luồng SSE riêng đó.
2. **Streamable HTTP:** Client gửi thông điệp MCP tới **một MCP endpoint** bằng HTTP POST; Server có thể trả response JSON trực tiếp hoặc trả một luồng SSE **ngay trong response của POST**. Client cũng có thể mở **GET SSE tùy chọn** đến cùng endpoint nếu Server hỗ trợ.

Điểm mấu chốt: **“Có SSE” không đủ để nhận diện transport.** Phải xem SSE mở bằng request nào, thông điệp gửi đi qua đâu và Server có yêu cầu event `endpoint` đời trước không.

Trong lịch sử đặc tả MCP, Streamable HTTP được giới thiệu để thay mô hình HTTP+SSE cũ từ mốc đặc tả **2025-03-26**. Các hệ thống vẫn có thể duy trì transport cũ để tương thích; không được giả định mọi phiên bản Spring AI/MCP SDK đều hỗ trợ cả hai cách theo cùng cấu hình.

## 2. Kiến thức nền: HTTP, SSE và JSON-RPC là ba lớp khác nhau

| Lớp | Nhiệm vụ | Dấu hiệu quan sát |
| --- | --- | --- |
| **HTTP** | Chuyển request/response, method, URL, header và status code. | `GET /mcp`, `POST /mcp`, `200`, `202`, `405`. |
| **SSE** | Biểu diễn chuỗi event trong body của một phản hồi HTTP. | `Content-Type: text/event-stream`, các dòng `event:`, `id:`, `data:`. |
| **MCP / JSON-RPC** | Định nghĩa request, response, notification và method của giao thức. | `initialize`, `tools/list`, `tools/call`, `notifications/initialized`. |

Một request MCP có `id` và cần response JSON-RPC mang cùng `id`. Một notification MCP **không có `id`** và không được chờ response JSON-RPC. Bên cạnh đó, sự kiện SSE có thể có **event ID riêng** để hỗ trợ nối lại luồng. Hai loại ID này không có cùng chức năng.

Ví dụ thông điệp MCP độc lập với transport:

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/list",
  "params": {}
}
```

Thông điệp trên có thể được chuyển bằng body HTTP POST ở cả hai kiểu transport. Sự khác biệt nằm ở **cách tìm endpoint** và **nơi nhận response**.

## 3. HTTP+SSE đời trước: một kênh nhận, một endpoint gửi

### 3.1. Luồng kết nối

Trong transport HTTP+SSE cũ, Client thường thực hiện:

1. Gửi HTTP GET tới địa chỉ SSE do cấu hình cung cấp, ví dụ `GET /sse`, kèm `Accept: text/event-stream`.
2. Server duy trì response SSE và gửi event có tên **`endpoint`**. Dữ liệu event chứa URL mà Client sử dụng để **POST thông điệp JSON-RPC**.
3. Client gửi request/notification MCP bằng POST tới URL được công bố, ví dụ `/messages?sessionId=...`.
4. Server gửi thông điệp JSON-RPC trả về dưới dạng event **`message` trên luồng SSE GET đang mở**.
5. Nếu luồng nhận bị đứt, Client cần xử lý kết nối lại và cơ chế session cụ thể của Server/SDK.

Hai endpoint trong ví dụ là **đường dẫn minh họa**, không phải tên đường dẫn cố định của mọi MCP Server đời trước.

```mermaid
sequenceDiagram
    participant C as MCP Client (legacy)
    participant S as MCP Server (legacy)
    C->>S: GET /sse, Accept: text/event-stream
    S-->>C: HTTP 200 + SSE stream được giữ mở
    S-->>C: event: endpoint; data: /messages?sessionId=...
    C->>S: POST /messages?... (tools/list, id=5)
    S-->>C: HTTP POST: xác nhận nhận thông điệp
    S-->>C: SSE GET stream: event: message; response id=5
```

**Đặc trưng nhận diện:** response JSON-RPC của một lời gọi POST thường xuất hiện trên **kênh SSE đã mở bằng GET**, thay vì buộc phải nằm trong body của chính HTTP POST đó. Client phải quản lý cả hai kênh.

### 3.2. Ví dụ khung thông điệp cũ

Client mở kết nối:

```http
GET /sse HTTP/1.1
Host: legacy.example.test
Accept: text/event-stream
```

Server trả luồng SSE; event đầu cung cấp URL gửi:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: endpoint
data: /messages?sessionId=sample-session

```

Client sau đó POST `tools/list`:

```http
POST /messages?sessionId=sample-session HTTP/1.1
Host: legacy.example.test
Content-Type: application/json

{"jsonrpc":"2.0","id":5,"method":"tools/list","params":{}}
```

Response của `tools/list` đi trên luồng SSE GET:

```text
event: message
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

Đây là **minh họa luồng logic**. Mã HTTP xác nhận POST, cách quản lý session, xác thực và các header phụ thuộc vào triển khai legacy cụ thể. Không coi endpoint `/messages` hay query `sessionId` là quy tắc áp dụng cho Streamable HTTP.

### 3.3. Vì sao có hai kênh?

SSE là một luồng **một chiều từ Server đến Client** trên một HTTP response. Với thiết kế cũ, MCP dùng luồng SSE GET làm kênh nhận dài hạn; chiều Client → Server dùng các POST riêng. Cách này cho phép Server gửi thông điệp bất đồng bộ, nhưng đòi hỏi Client gắn đúng các POST với sự kiện trả về trên một kênh khác.

Một ứng dụng có thể sử dụng lâu dài và ổn định với transport cũ. Vấn đề của người phát triển không phải là “SSE cũ không chạy được”, mà là **nó không có cùng hợp đồng kết nối** với Streamable HTTP.

## 4. Streamable HTTP: POST là con đường chính, SSE là một kiểu phản hồi

Trong Streamable HTTP, MCP Client làm việc với **một endpoint MCP** do Server công bố, ví dụ `https://mcp.example.test/mcp`.

### 4.1. Quy tắc cơ bản của POST

Một Client dùng Streamable HTTP gửi từng thông điệp JSON-RPC bằng **HTTP POST** tới endpoint MCP với `Content-Type: application/json`. Theo hợp đồng transport tương ứng, request gửi `Accept` cho cả `application/json` và `text/event-stream` để Client chấp nhận cả hai kiểu phản hồi.

Với POST chứa **JSON-RPC request**, Server có thể trả:

- **`Content-Type: application/json`:** body là JSON-RPC response thông thường.
- **`Content-Type: text/event-stream`:** body là một luồng SSE mà trong đó Server có thể gửi những thông điệp MCP được phép và cuối cùng cung cấp response thích hợp cho request đó.

Với POST chỉ chứa **notification hoặc response JSON-RPC**, khi Server nhận hợp lệ, nhánh giao thức thường hoàn tất bằng **HTTP 202 Accepted, không có body**. Client không chờ một response JSON-RPC cho notification `notifications/initialized`.

```mermaid
flowchart TD
    C["Client POST /mcp với JSON-RPC"] --> K{"Loại thông điệp?"}
    K -->|"Request có id"| R{"Server chọn kiểu body"}
    R -->|"application/json"| J["Một JSON-RPC response"]
    R -->|"text/event-stream"| E["SSE trên response của POST"]
    K -->|"Notification hoặc JSON-RPC response"| A["HTTP 202 nếu được chấp nhận, không có body"]
    E --> X["Event data chứa thông điệp JSON-RPC"]
```

Như vậy, **Client Streamable HTTP không thể mặc định mọi POST đều trả JSON**, nhưng cũng không thể mặc định mọi POST đều mở SSE. Cả hai dạng đều thuộc cùng transport.

### 4.2. Khởi tạo bằng POST

Ví dụ khung giao thức khi bắt đầu phiên:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"support-assistant","version":"1.0.0"}}}
```

Trong ví dụ, `2025-06-18` chỉ là **mốc giao thức minh họa**, không phải tuyên bố về bản mới nhất. Server có thể phản hồi JSON thông thường:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: opaque-session-example

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"order-mcp","version":"1.0.0"}}}
```

**Lưu ý:** Header `Mcp-Session-Id` chỉ xuất hiện nếu Server triển khai quản lý phiên theo cơ chế transport hỗ trợ. Đây không phải giá trị bắt buộc trong mọi phiên hoặc một dạng chứng thực quyền truy cập.

Sau response `initialize` thành công, Client gửi notification riêng:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","method":"notifications/initialized"}
```

Nếu được chấp nhận theo luồng notification, phản hồi HTTP điển hình là:

```http
HTTP/1.1 202 Accepted
Content-Length: 0
```

Không nên gọi `tools/list` hoặc `tools/call` trước khi Client hoàn tất bước khởi tạo theo phiên bản MCP đang sử dụng.

### 4.3. Một POST request có thể nhận JSON

Ví dụ:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","id":5,"method":"tools/list","params":{}}
```

Server chọn response JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":5,"result":{"tools":[]}}
```

Không có event SSE nào trong lượt xử lý này, nhưng kết nối **vẫn là Streamable HTTP**.

### 4.4. Một POST request cũng có thể nhận SSE

Client gửi cùng `tools/list` như trên. Server có thể chọn response SSE:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

Client phải đọc khung SSE, lấy dữ liệu JSON-RPC và đối chiếu response có `id: 5` với request đang chờ. Một luồng POST phức tạp có thể truyền thêm thông báo hoặc yêu cầu hợp lệ từ Server theo quy tắc MCP, vì vậy logic client phải phân biệt loại message thay vì giả định event đầu tiên luôn là kết quả cuối.

**Khác với legacy HTTP+SSE:** response SSE ở đây thuộc **HTTP response của POST /mcp** tương ứng. Client không cần đợi một event `endpoint` để tìm URL POST khác.

### 4.5. GET SSE trong Streamable HTTP là tùy chọn

Streamable HTTP còn cho phép MCP Client dùng **HTTP GET đến cùng endpoint** để mở một luồng SSE nhận thông điệp từ Server khi Server hỗ trợ khả năng này. Ví dụ:

```http
GET /mcp HTTP/1.1
Host: mcp.example.test
Accept: text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18
```

Nếu Server hỗ trợ, nó có thể trả `200 OK` với `text/event-stream`. Nếu Server không cung cấp luồng GET SSE, **`405 Method Not Allowed` là một kết quả hợp lệ theo hợp đồng**, không đủ để kết luận Server Streamable HTTP bị hỏng.

Luồng GET này dành cho những thông điệp Server có thể chủ động gửi theo giao thức (và một số trường hợp tiếp tục luồng được phép). **Không được tự ý dùng GET SSE để trả response của một POST bất kỳ** chỉ vì thấy cả hai cùng là SSE; việc tương quan request và stream phải theo quy định transport.

### 4.6. Sơ đồ Streamable HTTP

```mermaid
sequenceDiagram
    participant C as MCP Client (Streamable)
    participant S as MCP Server (/mcp)
    C->>S: POST /mcp initialize id=1
    S-->>C: JSON response id=1 + khả năng + session nếu có
    C->>S: POST /mcp notifications/initialized
    S-->>C: 202 Accepted (không JSON-RPC response)
    C->>S: POST /mcp tools/list id=5
    alt Server trả application/json
        S-->>C: HTTP JSON-RPC response id=5
    else Server trả text/event-stream
        S-->>C: SSE trên chính response POST, có message id=5
    end
    opt Client muốn nghe sự kiện chủ động và Server hỗ trợ GET
        C->>S: GET /mcp Accept: text/event-stream
        S-->>C: SSE stream
    end
```

## 5. Bảng đối chiếu hợp đồng hai transport

| Tiêu chí | HTTP+SSE đời trước | Streamable HTTP |
| --- | --- | --- |
| Cách bắt đầu | **GET SSE** đến địa chỉ được cấu hình. | **POST JSON-RPC**, thường bắt đầu bằng `initialize`. |
| URL gửi thông điệp | Nhận qua event **`endpoint`** trên SSE. | Dùng **MCP endpoint** đã cấu hình; không cần `endpoint` event. |
| Kênh Client → Server | HTTP POST đến endpoint message riêng. | HTTP POST đến cùng MCP endpoint. |
| Kênh Server → Client | Luồng SSE GET được giữ mở. | Response JSON hoặc SSE của POST; có thể có GET SSE tùy chọn. |
| Response JSON-RPC cho POST request | Thường đến qua luồng SSE GET riêng. | Đến qua **response của POST**, bằng JSON hoặc các SSE event. |
| Có thể không dùng SSE cho một lời gọi? | Cơ chế nhận phản hồi dựa vào SSE. | Có: Server có thể trả `application/json`. |
| Nếu GET trả 405 | Không mở được kênh SSE thiết yếu của cơ chế cũ. | Có thể hoàn toàn bình thường nếu Server không cung cấp GET SSE. |
| Endpoint ví dụ | `GET /sse` và `POST /messages`. | `POST /mcp`; `GET /mcp` nếu hỗ trợ. |
| Tư duy Client | Quản lý kênh SSE chung và đường POST do Server cung cấp. | Quản lý từng request/response HTTP, stream tùy chọn và session nếu có. |
| Trạng thái sử dụng mới | Duy trì cho các hệ thống tương thích legacy. | Lựa chọn nên cân nhắc trước cho tích hợp mới khi các bên cùng hỗ trợ. |

**Không có phép chuyển đổi tự động chỉ bằng cách thay tên `SSE` thành `Streamable HTTP` trong cấu hình.** Client cần thực hiện đúng trình tự kết nối, HTTP method, header, cách parse response và quản lý phiên của transport tương ứng.

## 6. Ba loại ID không được lẫn với nhau

Khi xem log HTTP/SSE, ít nhất có ba loại định danh có thể xuất hiện:

| Định danh | Ví dụ | Vai trò |
| --- | --- | --- |
| **JSON-RPC `id`** | `5` trong `tools/list`. | Ghép request MCP với response MCP tương ứng. |
| **SSE event `id:`** | `evt-42`. | Định danh sự kiện trong một luồng, có thể phục vụ resume nếu được hỗ trợ. |
| **`Mcp-Session-Id`** | `opaque-session-example`. | Nhận diện phiên HTTP do Server quản lý nếu được cấp. |

Ví dụ:

```text
Mcp-Session-Id: opaque-session-example

event: message
id: evt-42
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

Ở đây:

- `opaque-session-example` thuộc **phiên** MCP.
- `evt-42` thuộc **luồng sự kiện SSE**.
- `5` thuộc **lời gọi JSON-RPC**.

Tăng `JSON-RPC id` không có nghĩa SSE event ID tăng tương ứng. Và sử dụng `Last-Event-ID` không thể thay cho `Mcp-Session-Id`.

### 6.1. Khi mạng bị ngắt giữa chừng

Nếu một SSE stream bị đứt, cần tách ba trường hợp:

1. **GET SSE chỉ dùng để nghe sự kiện** bị đứt: có thể cần mở lại GET theo chính sách Client/Server mà không tự động giả định phiên MCP đã chết.
2. **SSE response của một POST request** bị đứt trước kết quả cuối: Client có thể không biết yêu cầu đã xử lý đến đâu; việc gọi lại tùy thuộc hỗ trợ resume và tính an toàn của operation.
3. **Session hết hạn hoặc Server khởi động lại:** phải dùng quy trình tạo phiên mới và `initialize` lại theo quy tắc transport.

Một số triển khai Streamable HTTP có thể dùng **SSE event ID** và `Last-Event-ID` để nối lại luồng sự kiện theo quy định đặc tả. Đây là **tính năng có điều kiện**, không được mặc định Server nào cũng hỗ trợ hoặc đảm bảo phát lại mọi response. Khi Server không phát event ID hoặc không lưu sự kiện cần thiết, Client phải xử lý kết nối gián đoạn như một tình huống có khả năng mất dữ liệu.

**Đặc biệt với tool ghi:** nếu Client mất kết nối sau khi gửi `create_refund`, không thể kết luận thao tác chưa chạy. Phải dùng idempotency key, đối soát trạng thái hoặc cơ chế nghiệp vụ tương đương trước khi retry. Việc mở lại SSE không tự giải quyết nguy cơ thực hiện trùng lặp.

## 7. Một SSE stream không đồng nghĩa một phiên MCP

Trong Streamable HTTP, một phiên logic có thể đi qua nhiều HTTP request và nhiều connection ở mức TCP. Một Server **có thể** quản lý phiên stateful và trả `Mcp-Session-Id` sau `initialize`; nếu đã cấp, Client cần gửi lại header đúng theo yêu cầu của transport. Một Server khác có thể chọn mô hình không duy trì session tương đương, tùy khả năng SDK và kiến trúc triển khai.

Ví dụ thứ tự quan trọng khi có session:

```text
1. POST /mcp initialize
   -> 200 OK + protocolVersion + Mcp-Session-Id (nếu Server cấp)

2. POST /mcp notifications/initialized
   -> sử dụng session ID đã cấp và header giao thức phù hợp

3. POST /mcp tools/list
   -> JSON response hoặc POST SSE response

4. [Tùy chọn] GET /mcp
   -> lắng nghe SSE từ Server nếu Server hỗ trợ
```

Một GET SSE chấm dứt không nhất thiết chấm dứt phiên. Một POST hoàn tất không nhất thiết chấm dứt phiên. Ngược lại, khi Server báo session không còn hợp lệ, Client không được tiếp tục dùng trạng thái sẵn sàng và danh sách tool như thể Server vẫn giữ cùng phiên.

Header `MCP-Protocol-Version` và cơ chế hủy/đóng session có yêu cầu phụ thuộc mốc đặc tả và SDK thực thi. Khi cấu hình Spring AI, cần so sánh **phiên bản MCP hỗ trợ bởi Client, Server và transport**, không dựa duy nhất vào version của Spring Boot hay tên endpoint.

## 8. Tại sao SSE và streaming kết quả mô hình là hai việc khác nhau?

Trong ứng dụng Spring AI có `ChatClient`, chữ “streaming” còn xuất hiện ở API mô hình: LLM có thể phát token hoặc phần nội dung câu trả lời từng đợt. Luồng đó **không đồng nhất** với luồng SSE ở MCP.

```mermaid
flowchart LR
    U["Người dùng"] <-->|"HTTP của ứng dụng<br/>có thể stream câu trả lời"| H["AI Host + ChatClient"]
    H <-->|"API model<br/>token streaming nếu bật"| L["LLM"]
    H <-->|"MCP Client / Streamable HTTP<br/>JSON hoặc SSE"| S["MCP Server"]
    S --> D["Tools / Resources / Prompts"]
```

Ví dụ:

- Model có thể trả token từng phần cho giao diện nhưng một lời gọi MCP `tools/list` dùng **JSON response thông thường**.
- Model có thể không bật token streaming nhưng MCP `tools/call` trả qua **SSE response của POST**.
- Ứng dụng có thể dùng SSE từ Host đến trình duyệt và **SSE khác** giữa MCP Client với Server. Hai luồng ở hai ranh giới hoàn toàn độc lập.

Do đó, khi người dùng báo “stream bị ngắt”, cần hỏi rõ stream **UI**, **LLM** hay **MCP HTTP** nào đang lỗi. Mỗi luồng có timeout, ID và điều kiện resume khác nhau.

## 9. Lựa chọn trong Spring AI: transport cần khớp ở cả hai phía

Spring AI và MCP Java SDK có khả năng tích hợp MCP Server/Client. Trong một ứng dụng AI, **MCP Client** thường nằm trong Host Spring Boot, còn **MCP Server** công bố tool, resource hoặc prompt. Để tích hợp `ChatClient`, MCP Client phải hoàn thành handshake, khám phá công cụ và đưa các công cụ được cho phép tới tool calling.

### 9.1. Quy trình cấu hình hợp lý

1. Xác định phiên bản Spring AI và MCP Java SDK thực tế của hai ứng dụng.
2. Xác nhận mỗi bên hỗ trợ transport nào: `STDIO`, **HTTP+SSE legacy**, **Streamable HTTP**, hoặc nhiều loại.
3. Chọn transport chung theo tài liệu của **chính phiên bản đó**, và kiểm tra starter/client factory/thuộc tính cấu hình tương ứng.
4. Cấu hình đúng endpoint. Với legacy, Client cần URL **SSE GET ban đầu**; với Streamable HTTP, Client cần URL **MCP endpoint cho POST**.
5. Thiết lập HTTPS, xác thực, timeout và các header cần thiết; kiểm thử `initialize` và lời gọi `tools/list`.
6. Chỉ đăng ký tool callback hợp lệ và được cho phép với `ChatClient`; phần nghiệp vụ ở Server chịu trách nhiệm kiểm tra quyền.

Không nên sử dụng tên thuộc tính YAML của một bản Spring AI để suy luận cấu hình của bản khác. Một số bản/starter chia riêng cấu hình `sse` và `streamable-http`; tên trường, default endpoint và mức hỗ trợ thay đổi theo phiên bản. Việc chọn đúng lớp transport trong cấu hình là quan trọng hơn việc “Server có bật SSE”.

### 9.2. Sơ đồ lựa chọn triển khai

```mermaid
flowchart TD
    Q["Ứng dụng AI cần dùng MCP qua mạng"] --> T{"Client và Server<br/>đều hỗ trợ Streamable HTTP?"}
    T -->|"Có"| N["Chọn Streamable HTTP<br/>cùng endpoint MCP"]
    T -->|"Không"| R{"Có cùng hỗ trợ<br/>legacy HTTP+SSE?"}
    R -->|"Có"| O["Dùng HTTP+SSE tạm thời<br/>và có kế hoạch chuyển đổi"]
    R -->|"Không"| X["Dừng tích hợp<br/>nâng cấp một phía hoặc chọn transport chung"]
    N --> V["Kiểm tra initialize + tools/list<br/>JSON và SSE POST"]
    O --> W["Kiểm tra GET SSE + endpoint event<br/>và POST message"]
```

### 9.3. Hai ví dụ cấu hình khái niệm

Ví dụ dạng khái niệm để định hình cấu trúc:

```yaml
# Minh họa ý định — không phải application.yml có thể copy chạy
mcpConnection:
  name: order-server
  transport: streamable-http
  endpoint: https://mcp.example.test/mcp
  requestTimeout: configured-by-application
```

Khi làm việc với một MCP Server legacy:

```yaml
# Minh họa ý định — chọn starter và thuộc tính thật theo bản Spring AI
mcpConnection:
  name: old-order-server
  transport: legacy-http-sse
  initialSseEndpoint: https://old.example.test/sse
  messageEndpoint: discovered-from-endpoint-event
```

Các key `mcpConnection`, `transport` và `initialSseEndpoint` ở đây là **mô hình hóa**, không phải cấu hình Spring AI chính thức. Cấu hình thực tế phải dùng namespace, starter và API phù hợp bản đang dùng, đồng thời không viết URL POST legacy cố định khi Server công bố URL bằng event.

### 9.4. Tác động tới `ChatClient`

`ChatClient` không nên quan tâm chi tiết event SSE đi qua GET hay POST. Tầng tích hợp MCP chuyển các công cụ của Server thành callback mà Host có thể cho model sử dụng; SDK transport xử lý HTTP, parsing SSE và liên kết JSON-RPC.

Với Server chỉ công bố `tools`, một luồng điển hình:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Host / ChatClient
    participant M as LLM
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Khởi tạo kết nối theo transport đã chọn
    C->>S: initialize
    S-->>C: protocolVersion + capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Danh sách tool
    H->>M: Câu hỏi + tool được phép
    M-->>H: Yêu cầu get_order_status
    H->>C: Gọi callback
    C->>S: tools/call (qua transport đã cấu hình)
    S-->>C: Kết quả hoặc lỗi MCP
    C-->>H: Kết quả tool
    H->>M: Dữ liệu tool đã được xử lý
    M-->>H: Nội dung trả lời
    H-->>U: Phản hồi cho người dùng
```

MCP không cấp quyền nghiệp vụ chỉ vì handshake thành công. Server vẫn phải xác thực caller và kiểm tra quyền đọc/ghi dữ liệu; Host cần allowlist tool phù hợp, đặc biệt với công cụ có tác dụng phụ.

## 10. Tương thích ngược và kế hoạch chuyển đổi legacy → Streamable HTTP

Một tình huống phổ biến là hệ thống đang dùng Client legacy mở `GET /sse`, trong khi đội backend thay MCP Server bằng ứng dụng mới chỉ phục vụ `POST /mcp`. Khi đó **Client cũ không thể tự suy ra endpoint POST của Streamable HTTP** chỉ từ việc nhận 200 hoặc kết nối được đến Server.

Một kế hoạch nâng cấp an toàn nên có các bước:

1. **Kiểm kê:** ghi phiên bản MCP SDK, Spring AI, starter và URL của mọi Client/Server. Tách rõ client nào dùng transport legacy và client nào dùng Streamable HTTP.
2. **Chuẩn bị Server:** bổ sung endpoint Streamable HTTP theo SDK hỗ trợ; nếu còn Client cũ, có thể duy trì endpoint legacy riêng trong giai đoạn chuyển tiếp.
3. **Kiểm thử contract mới:** gửi `initialize` bằng POST, kiểm tra response JSON hoặc SSE, notification `initialized`, `tools/list`, `tools/call` và GET SSE tùy chọn.
4. **Chuyển từng Client:** cấu hình lại transport và endpoint; quan sát thông điệp thay vì chỉ nhìn HTTP status 200.
5. **Kiểm tra vận hành:** đánh giá proxy, load balancer, xác thực, session, timeout, stream buffering và phục hồi khi ngắt mạng.
6. **Gỡ legacy khi đủ điều kiện:** chỉ ngừng endpoint SSE cũ sau khi xác nhận không còn Client phụ thuộc, có số liệu kiểm tra và kế hoạch rollback.

**Cùng một Server có thể phục vụ cả hai transport** nếu framework và cấu hình triển khai hỗ trợ, nhưng đó là **hai hợp đồng khác nhau**. Không thể giả định mọi request GET SSE đều thuộc legacy hoặc mọi event SSE đều thuộc Streamable HTTP khi dùng chung tên miền. Phân biệt bằng endpoint, method, request/response pattern và cấu hình Client.

### 10.1. Hai lớp tương thích riêng

Chuyển transport không có nghĩa thay đổi semantic của tất cả tools. Ví dụ `get_order_status(orderId)` vẫn có thể dùng cùng nghiệp vụ, nhưng phải kiểm tra:

| Lớp | Cần kiểm tra khi chuyển đổi |
| --- | --- |
| **Transport** | Method/endpoint, HTTP header, body JSON hoặc SSE, session và resume. |
| **MCP protocol** | Phiên bản handshake, capabilities, schema và tên method. |
| **Ứng dụng AI** | Tool callback có được đăng ký, tên tool có trùng không, quyền nào được cho phép. |
| **Nghiệp vụ** | Actor đã xác thực, validation, timeout, tránh thực thi lại thao tác ghi. |

Một lần `tools/list` thành công là dấu hiệu quan trọng nhưng chưa phải toàn bộ kiểm chứng: cần chạy thực tế `tools/call` và ít nhất một tình huống lỗi.

## 11. Cách đọc log và chẩn đoán lỗi nhầm transport

| Hiện tượng | Gợi ý nguyên nhân | Kiểm tra ưu tiên |
| --- | --- | --- |
| Client chờ mãi event `endpoint` khi Server có `POST /mcp`. | Client dùng legacy HTTP+SSE, Server chỉ dùng Streamable HTTP. | Xem request đầu là `GET /sse` hay `POST /mcp`; xác nhận loại Client. |
| Client Streamable POST tới `/sse` và nhận `404`/`405`. | Nhầm endpoint hoặc Server chỉ có legacy SSE. | Kiểm tra endpoint MCP đúng trên Server, method và HTTP logs. |
| POST `tools/list` trả `text/event-stream` khiến Client báo JSON parse error. | Client chỉ parse JSON HTTP, không parse SSE response. | `Accept` và SDK transport; hỗ trợ JSON **và** SSE trong Streamable HTTP. |
| GET `/mcp` trả `405` nhưng POST hoạt động. | Server không triển khai GET SSE tùy chọn. | Không coi GET 405 là mất toàn bộ transport; thử POST `initialize`/`tools/list`. |
| POST notification `initialized` trả `202`, Client chờ JSON. | Client nhầm notification với request. | Xem method và sự hiện diện của `id`; notification không có JSON-RPC response. |
| SSE kết nối ban đầu thành công nhưng POST báo 401/403. | Chỉ một phía của hai kênh được xác thực; thiếu credential cho POST. | Kiểm tra auth trên **mọi request**, principal và chính sách Server. |
| Hoạt động nội bộ, hỏng qua proxy. | Proxy buffering, idle timeout, cắt connection hoặc sửa header. | Kiểm tra `Content-Type`, flush SSE, keepalive, timeout và reverse proxy. |
| Một Server restart làm Client gọi tool thất bại. | Session cũ không còn hợp lệ. | Phân loại lỗi session; khởi tạo lại đúng vòng đời. |
| Tool ghi bị thực thi hai lần sau reconnect. | Retry mù request khi chưa biết kết quả lần trước. | Idempotency key, đối soát, chính sách retry cho thao tác có tác dụng phụ. |
| Thấy SSE nhưng công cụ không hiện trong `ChatClient`. | MCP Client chưa khởi tạo, capabilities thiếu tools, sai phiên bản hoặc thiếu mapping callback. | Trace `initialize` → `initialized` → `tools/list` và cấu hình allowlist. |

### 11.1. Ví dụ log so sánh nhanh

**Legacy HTTP+SSE:**

```text
GET  /sse                         -> 200 text/event-stream
SSE  event: endpoint              -> data: /messages?sessionId=...
POST /messages?sessionId=...      -> JSON-RPC initialize
SSE  event: message               -> JSON-RPC initialize response
```

**Streamable HTTP:**

```text
POST /mcp                         -> JSON-RPC initialize
HTTP 200 application/json         -> initialize response
POST /mcp                         -> notifications/initialized
HTTP 202                          -> no response body
POST /mcp                         -> tools/list
HTTP 200 text/event-stream        -> response encoded as SSE
```

Chỉ cần ghi method, path, `Content-Type` và vị trí response JSON-RPC đã có thể phát hiện nhiều lỗi cấu hình transport. Nên bổ sung request correlation ID và thời gian xử lý, nhưng phải che token, dữ liệu riêng tư và session ID nhạy cảm.

## 12. Vận hành SSE ổn định và an toàn

### 12.1. Streaming qua hạ tầng mạng

SSE response có thể tồn tại lâu hơn response JSON thông thường. Khi triển khai qua proxy/load balancer, cần:

- Bảo đảm proxy **không gom toàn bộ response SSE vào buffer** rồi đợi kết thúc mới chuyển cho Client.
- Xem xét idle timeout của proxy, load balancer, client và server; có thể cần heartbeat/keepalive theo thiết kế transport.
- Kiểm tra thao tác hủy request, client disconnect và giới hạn số stream kết nối cùng lúc.
- Đo số stream mở, thời lượng request, số lần ngắt kết nối và lỗi parse event.
- Nếu Server giữ state theo session, lập kế hoạch phân phối session hoặc chia sẻ state phù hợp khi scale nhiều instance.

Trong Streamable HTTP, **không nên dùng cùng một timeout cho tất cả request**: lời gọi JSON ngắn, một SSE stream dài và thao tác nghiệp vụ chậm có đặc tính khác nhau. Dù vậy, luôn cần giới hạn tài nguyên hợp lý để tránh stream treo vô hạn.

### 12.2. Xác thực và bảo vệ endpoint

MCP Server có thể công bố những công cụ rất nhạy cảm. Với HTTP, cần bảo vệ theo lớp:

1. Sử dụng HTTPS khi trao đổi thông tin hoặc credential qua mạng.
2. Kiểm tra xác thực/quyền cho từng request liên quan, bao gồm **GET SSE và POST**, thay vì chỉ bảo vệ lúc mở kết nối đầu tiên.
3. Xác minh `Origin` và giới hạn truy cập phù hợp để giảm rủi ro truy cập chéo nguồn hoặc DNS rebinding, đặc biệt với Server chạy trên máy cục bộ.
4. Không coi `Mcp-Session-Id`, SSE event ID hay JSON-RPC `id` là bằng chứng danh tính.
5. Chỉ cho Host dùng các tools được phép; kiểm tra phân quyền thực tế ở Server và hệ thống nghiệp vụ.
6. Coi dữ liệu trả về từ tool/resource là **đầu vào không đáng tin**, không nâng các chuỗi trong đó thành chỉ dẫn hệ thống cho model.

Việc Server trả `200 OK` và mở SSE chỉ nói rằng transport đang hoạt động. Nó không chứng minh Client có quyền tạo hoàn tiền, đọc tài liệu mật hoặc gọi mọi tool.

## 13. Bài thực hành: phân loại request và kiểm tra tương thích

**Bối cảnh:** Một trợ lý chăm sóc khách hàng dùng Spring AI `ChatClient` và MCP Client để tra cứu đơn hàng. Có hai MCP Server:

- **Server A:** Legacy HTTP+SSE, Client cần `GET /sse`, nhận event `endpoint` rồi POST tới URL đó.
- **Server B:** Streamable HTTP, Client gửi `POST /mcp` và nhận response JSON hoặc SSE; Server không hỗ trợ GET SSE.

### 13.1. Nhiệm vụ

1. Vẽ hai sơ đồ trình tự từ khởi tạo đến `tools/list`. Đánh dấu **URL nào do Client cấu hình** và **URL nào do legacy Server công bố**.
2. Viết một request `initialize` Streamable HTTP với `Accept: application/json, text/event-stream`, và mô tả hai kiểu response hợp lệ cho một **JSON-RPC request**.
3. Cho biết Server B trả `405` khi Client gọi `GET /mcp` có đủ để nói Server lỗi hay không; nêu phép thử thay thế.
4. Giải thích vì sao `POST /mcp` nhận `202 Accepted` sau `notifications/initialized` có thể hoàn toàn hợp lệ.
5. Mô tả phản ứng của Host nếu `tools/call` bị ngắt SSE giữa chừng. Phân biệt tool **chỉ đọc** với tool **ghi**.
6. Thiết kế phép thử để bắt lỗi Client nhầm SSE event `id` với JSON-RPC `id`.
7. Lập danh sách các thông số phải xác nhận khi chuyển Client từ Server A sang Server B: Spring AI/MCP SDK version, transport, endpoint, auth, session, proxy, timeout và tool callback.

### 13.2. Tiêu chí hoàn thành

| Điều cần chứng minh | Kết quả đạt |
| --- | --- |
| Nhận diện transport | Dựa vào pattern GET/POST và cách trả response, không dựa duy nhất vào chữ SSE. |
| Hiểu Streamable HTTP | Biết POST có thể trả JSON hoặc SSE, GET SSE là tùy chọn. |
| Hiểu legacy | Biết cần kênh SSE GET và event `endpoint` để lấy POST URL. |
| Nắm vòng đời | `initialize` response → `notifications/initialized` → lời gọi nghiệp vụ. |
| Phục hồi lỗi | Không lặp tool ghi vô điều kiện; không sinh câu trả lời giả khi mất dữ liệu nguồn. |
| Kiểm soát quyền | Không dùng session ID hoặc tool arguments làm bằng chứng xác thực. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Server trả SSE trong response của `POST /mcp`. Đây có phải HTTP+SSE legacy không?

**Trả lời:** Không. SSE nằm trong response của POST tới MCP endpoint là một trường hợp của **Streamable HTTP**. Legacy có kênh SSE GET riêng và URL POST được công bố bằng event `endpoint`.

**Câu 2.** Một Server Streamable HTTP trả `application/json` cho `tools/list` thì có thiếu “streaming” không?

**Trả lời:** Không. Streamable HTTP cho phép response JSON trực tiếp hoặc SSE theo yêu cầu và cách xử lý của Server. Tên transport không bắt buộc mọi response đều phát từng event.

**Câu 3.** `GET /mcp` trả `405 Method Not Allowed` có nghĩa là `POST /mcp` không thể gọi MCP?

**Trả lời:** Không. GET SSE là khả năng tùy chọn trong Streamable HTTP. Cần kiểm tra POST `initialize` và các request MCP thích hợp.

**Câu 4.** Event `id: evt-42` có dùng để ghép response với `tools/list` mang `id: 5` được không?

**Trả lời:** Không. Ghép request/response phải dựa trên **JSON-RPC ID** trong `data`. SSE event ID là định danh phục vụ luồng sự kiện và có thể hỗ trợ nối lại luồng.

**Câu 5.** Một MCP Server cũ có endpoint `/sse` có thể tương thích với Client Streamable HTTP chỉ bằng cách đổi URL thành `/sse` không?

**Trả lời:** Không chắc và thường không. Phải có endpoint hỗ trợ đúng hành vi POST/GET của Streamable HTTP và một Client tương thích. Việc đổi chuỗi URL không tạo ra hợp đồng transport còn thiếu.

**Câu 6.** Tại sao không retry vô điều kiện `tools/call` sau khi mất SSE?

**Trả lời:** Vì tool có thể đã thực hiện thành công trên Server trước khi response bị ngắt. Với thao tác ghi, retry mù có thể làm thay đổi dữ liệu hai lần. Cần cơ chế idempotency hoặc đối soát trước khi thử lại.

---

**Ghi nhớ:** **HTTP+SSE đời trước** dùng SSE GET như kênh nhận riêng và event `endpoint` để chỉ URL POST. **Streamable HTTP** gửi thông điệp qua POST tới một MCP endpoint; mỗi POST request có thể nhận JSON hoặc SSE, còn GET SSE ở cùng endpoint là tùy chọn. Khi triển khai với Spring AI, phải chọn đúng transport ở cả MCP Client và MCP Server, xác minh vòng đời và quyền truy cập, đồng thời kiểm thử đầy đủ cả response JSON lẫn SSE và các trường hợp ngắt kết nối.
