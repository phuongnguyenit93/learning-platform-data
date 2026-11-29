# Dùng MCP Inspector để kiểm tra độc lập với ChatClient

## Mục tiêu học tập

Trong chương **Kiểm thử tích hợp và các tình huống lỗi** của module **SPRING_AI_MCP**, chúng ta tập trung vào một kỹ năng gỡ lỗi quan trọng: **dùng MCP Inspector để giao tiếp trực tiếp với MCP Server, trước khi đưa server vào luồng Spring AI `ChatClient`**.

Spring AI giúp ứng dụng AI dùng Model Context Protocol (MCP) để truy cập **tools, resources và prompts** thông qua hợp đồng chung. Khi một lượt chat thất bại, nguyên nhân có thể nằm ở cấu hình transport, phiên giao thức, JSON Schema, server tool handler, authorization, callback của MCP Client, prompt hoặc hành vi chọn tool của mô hình. Nếu chỉ thử bằng ChatClient và xem câu trả lời cuối cùng, những nguyên nhân này rất khó phân biệt.

**MCP Inspector** là công cụ phát triển cho phép bạn kết nối và thao tác với MCP Server như một **client độc lập**, xem khả năng server công bố, gọi tool với tham số chủ động, đọc resource và lấy prompt mà không cần nhờ LLM quyết định gọi gì.

Sau bài học, bạn sẽ có thể:

- Giải thích khác nhau giữa **MCP Inspector**, **MCP Client thực tế**, **Spring AI ToolCallback** và **ChatClient/model**.
- Kết nối Inspector tới server dùng **STDIO**, **Streamable HTTP** hoặc **HTTP+SSE cũ** khi đúng phiên bản/công cụ hỗ trợ.
- Xác minh luồng `initialize`, khả năng `tools`/`resources`/`prompts`, danh mục và schema, thay vì chỉ kiểm tra một endpoint HTTP còn hoạt động.
- Chủ động gửi `tools/call` với input hợp lệ/không hợp lệ và đọc kết quả, phân biệt **JSON-RPC error**, `CallToolResult.isError` và **HTTP/transport error**.
- Kiểm thử các tình huống lỗi về **timeout, server crash, session, Content-Type/Accept, quyền, input validation, thay đổi catalog và dữ liệu Unicode**.
- Biết ranh giới của Inspector: không tự chứng minh ChatClient cấu hình đúng, không kiểm model có chọn tool hợp lý, không thay integration tests và không phải công cụ chứng nhận tuân thủ toàn bộ MCP.
- Biến các thao tác kiểm tra thủ công thành **test case có input, expected result, trace và bằng chứng tái lập**.

> **Lưu ý phiên bản:** giao diện, nút điều khiển, lệnh CLI, tên tab, support cho transports và OAuth có thể thay đổi theo phiên bản **MCP Inspector** và **MCP Java SDK/Spring AI**. Các lệnh `npx`, JSON-RPC và HTTP trong bài mang tính hướng dẫn; cần đối chiếu trợ giúp của Inspector đang cài và giao thức đã thương lượng. Không mặc định mọi tính năng tùy chọn (sampling, elicitation, notifications, resource templates...) đều hiển thị hoặc hoạt động trong mọi bản Inspector.

## 1. Tại sao cần tách MCP Server khỏi ChatClient khi gỡ lỗi?

Giả sử người dùng hỏi:

> “Mã đơn ORD-1001 đang ở trạng thái nào?”

Trong Spring AI, mô hình có thể được cấp một `ToolCallback` tương ứng với MCP tool `get_order_status`. Nếu kết quả không đúng, có nhiều khả năng:

1. MCP Server **chưa khởi động** hoặc HTTP endpoint/STDIO command bị sai.
2. Server khởi động nhưng **`initialize` không thành công** vì protocol/transport incompatibility.
3. Server không công bố tool `get_order_status` qua `tools/list`.
4. Tool được công bố nhưng `inputSchema` yêu cầu field khác với JSON mô hình tạo.
5. Tool handler chạy nhưng bị **lỗi quyền, dữ liệu, timeout hoặc ngoại lệ**.
6. MCP Client kết nối đúng nhưng **ToolCallback adapter** ánh xạ sai tên/server.
7. `ChatClient` không nhận đúng danh mục tool do dùng default/request-scoped callbacks sai.
8. Mô hình **không chọn** tool dù đã được cấp, hoặc tự trả lời mà không gọi công cụ.
9. Tool result đã về nhưng **mapping/observations** tới model làm mất field.
10. Prompt/memory khiến mô hình trả lời khác dữ kiện.

**Inspector giúp tách các nguyên nhân thuộc MCP Server và hợp đồng giao thức khỏi những nguyên nhân thuộc ChatClient/model.**

### So sánh các lớp kiểm thử

| Lớp | Gọi gì? | Câu hỏi trả lời được | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Unit test** | Java method/domain service. | Validation và nghiệp vụ có đúng? | Chưa kiểm MCP protocol/transport. |
| **MCP Inspector** | MCP Server như một client độc lập. | `initialize`, discovery, tool/resource/prompt có hoạt động? | Chưa chứng minh Spring AI adapter/model chạy đúng. |
| **MCP integration test** | MCP Client SDK qua transport thật. | Server và client SDK có tương tác đúng không? | Chưa chắc model sẽ chọn đúng tool. |
| **ChatClient integration test** | Spring AI ToolCallbacks + model/fake model. | Tool được cấp/được gọi và result tới context đúng không? | Chưa chứng minh chất lượng trả lời của model thật. |
| **End-to-end test** | Người dùng → host → model → MCP → backend. | Luồng sản phẩm có đáp ứng mục tiêu? | Có thể khó định vị chính xác lỗi nếu không chia lớp. |

**Một lỗi có thể được chứng minh độc lập với LLM thì nên được kiểm độc lập với LLM trước.** Đừng dùng hành vi ngẫu nhiên của mô hình để quyết định JSON Schema hay transport có đúng.

## 2. MCP Inspector đứng ở đâu trong kiến trúc?

```mermaid
flowchart LR
    DEV["Người kiểm thử"] --> UI["MCP Inspector UI"]
    UI --> PX["Inspector proxy / runtime<br/>khi phiên bản sử dụng proxy"]
    PX -->|"MCP over STDIO / HTTP"| S["MCP Server Spring AI"]
    S --> APP["Business services / test data"]
    H["Ứng dụng Spring AI Host"] --> C["MCP Client SDK"]
    C --> S
    H --> M["ChatClient + LLM"]
    M -. "Không tham gia lượt thử bằng Inspector" .-> UI
```

Một số bản Inspector gồm **giao diện web** và **thành phần proxy/runtime cục bộ** để giao diện có thể khởi chạy process STDIO hoặc kết nối đến endpoint MCP. UI chỉ là nơi thao tác; **proxy/Inspector runtime** mới là bên có thể mở kết nối thực tế tùy kiến trúc bản đang dùng.

Cần phân biệt:

- **Inspector là một MCP client** trong buổi kiểm thử.
- **Spring AI MCP Client** là client mà ứng dụng của bạn dùng khi chạy thật.
- **ChatClient** thuộc tầng Spring AI giao tiếp với model và sử dụng các tool callbacks; nó không bắt buộc xuất hiện trong phiên Inspector.
- **MCP Server** tiếp nhận `initialize`, `tools/list`, `tools/call`, `resources/read` hoặc `prompts/get` từ client được kết nối.

Nếu Inspector gọi được `get_order_status` với JSON input hợp lệ, ta có bằng chứng mạnh rằng **đường MCP Server và tool handler đã hoạt động trong điều kiện của Inspector**. Nhưng nếu `ChatClient` vẫn không gọi tool, hãy tiếp tục tìm ở **Spring AI MCP Client lifecycle, callback registration, request scope và model behavior**.

### Phạm vi chẩn đoán bằng Inspector

```text
Chẩn đoán độc lập:
  Inspector → transport → MCP Server → tool handler → backend

Chẩn đoán tích hợp ứng dụng:
  ChatClient → tool selection → MCP Client → transport
             → MCP Server → tool result → model context
```

Hai đường có thể khác **credential, environment variables, process working directory, connection headers, session, user identity hoặc server version**. Vì vậy, một lần Inspector PASS không chứng minh mọi môi trường đều giống nhau.

## 3. Chuẩn bị môi trường thử nghiệm an toàn

Trước khi mở Inspector, xác định:

- MCP Server cần thử là process **STDIO** hay endpoint **Streamable HTTP**, hay hệ thống cũ dùng **HTTP+SSE**.
- Lệnh chạy server/URL endpoint có đúng và đã dùng phiên bản ứng dụng bạn muốn kiểm không.
- Tool nào chỉ đọc; tool nào có tác động ghi như `cancel_order` hoặc `issue_refund`.
- Có **database hoặc tài khoản thử nghiệm** không; tuyệt đối tránh thao tác ghi tùy tiện lên production.
- Server có yêu cầu OAuth bearer token, client credentials, API key riêng hoặc cấu hình nội bộ khác không.
- Có cần resource/prompt cụ thể và test data có quyền truy cập không.
- Bộ dữ liệu kiểm gồm tên tiếng Việt, Unicode, thời gian, nested objects và các giá trị lỗi.
- Có nguồn log đủ để đối chiếu theo `traceId`/tool request nhưng không làm lộ token/PII không cần thiết không.

### Bộ dữ liệu lab mẫu

| Dữ liệu | Giá trị giả định | Mục đích |
| --- | --- | --- |
| Đơn hợp lệ | `ORD-1001` | Tra cứu trạng thái thành công. |
| Đơn không tồn tại | `ORD-9999` | Kiểm thông báo lỗi nghiệp vụ. |
| Đơn khác tenant | `ORD-2002` | Kiểm object-level authorization. |
| SKU có Unicode | `SACH-ĐN-01` | Kiểm input Unicode. |
| Ghi chú có emoji | `Giao ở Đà Nẵng 📦` | Kiểm response UTF-8. |
| Tham số sai kiểu | `orderId: 123` | Kiểm input validation. |
| Tham số thiếu | Không truyền `orderId` | Kiểm required fields. |
| Tool không tồn tại | `does_not_exist` | Kiểm lỗi protocol/dispatch. |
| Resource URI giả | `kb://policy/return/vi` | Kiểm `resources/read`. |
| Prompt mẫu | `summarize_order` | Kiểm `prompts/get`. |

Các mã, tên và URI đều **minh họa**, không khẳng định MCP Server thật của bạn có những tools/resources/prompts này. Trong thực hành, thay bằng tên **đã thấy trong `tools/list`/`resources/list`/`prompts/list`**, không phỏng đoán.

### Nguyên tắc an toàn

**Inspector có thể gọi tool thực.** Nếu bạn nhấn chạy `cancel_order` hoặc `send_email` trên một server production, đó có thể là hành động thật. Hãy dùng môi trường sandbox, quyền thấp, dữ liệu giả và có kế hoạch khôi phục. Không nhập access token production, private key, dữ liệu khách hàng thật hoặc secrets dài hạn vào UI test không được phê duyệt.

Với chức năng ghi, yêu cầu **quyền, phê duyệt, idempotency và audit** như mọi MCP client khác; Inspector không được coi là một “cửa hậu quản trị”.

## 4. Mở MCP Inspector

Nếu môi trường phát triển có Node.js và npm/npx phù hợp, một cách mở Inspector phổ biến là:

```bash
npx -y @modelcontextprotocol/inspector
```

Lệnh này thường tải/chạy gói Inspector theo cơ chế npm; cách hiển thị URL và khởi động UI/proxy tùy phiên bản. Trên máy không cho phép tải package tự động, dùng bản đã được tổ chức phê duyệt hoặc gói đã pin version.

**Khuyến nghị cho môi trường nhóm:** pin phiên bản công cụ, ghi version vào test evidence và tránh để bản Inspector tự thay đổi mỗi lần chạy. `npx -y` là tiện cho lab, không phải quy trình cấp quyền cài phần mềm trong môi trường hạn chế.

### Chọn transport và cấu hình kết nối

Trong giao diện Inspector, thường có các thành phần để **chọn transport**, khai báo **command/arguments** (STDIO) hoặc **URL/headers** (HTTP), sau đó connect. Tên chính xác của các tab/nhãn có thể khác phiên bản; trọng tâm là **những trường cần cấu hình**:

| Transport | Cấu hình cần đúng | Lỗi rất dễ nhầm |
| --- | --- | --- |
| **STDIO** | Lệnh chạy server, arguments, working directory, environment, quyền process. | Chạy nhầm jar, thiếu env, banner/log trên stdout. |
| **Streamable HTTP** | Endpoint URL, headers auth, HTTPS, session/protocol support. | Trỏ nhầm `/sse`, sai Content-Type/Accept hoặc token. |
| **Legacy HTTP+SSE** | SSE endpoint và message endpoint do server công bố, auth cả hai chiều. | Chọn Streamable HTTP cho server SSE cũ. |

Nếu Inspector có tính năng khởi chạy server từ CLI, ví dụ thường gặp là:

```bash
npx -y @modelcontextprotocol/inspector java -jar /path/to/orders-mcp-server.jar
```

Đây là **hình thức minh họa** của CLI cho STDIO; cách phân tách command/arguments ở bản hiện tại cần kiểm trợ giúp. `/path/to/orders-mcp-server.jar` là placeholder, không phải file có sẵn. Nếu dùng UI, có thể nhập command `java`, arguments `-jar /path/to/orders-mcp-server.jar` thay vì đưa toàn bộ câu lệnh thành một chuỗi.

### Kiểm tra sau khi mở

Không đánh dấu “kết nối thành công” chỉ vì trình duyệt tải được giao diện Inspector. Chỉ coi MCP connection PASS khi:

1. Runtime/proxy thực sự tạo được kết nối tới server.
2. Client/server hoàn tất **`initialize` và trao đổi capabilities**.
3. Inspector có thể gửi ít nhất một lệnh hợp lệ, như `tools/list` khi server có tools capability.
4. Có response đúng giao thức, không chỉ response HTML/HTTP 200 từ gateway.

## 5. Kiểm tra server STDIO độc lập

Với STDIO, Inspector thường đóng vai MCP Client và **khởi chạy process server** từ command cấu hình. JSON-RPC được truyền qua stdin/stdout.

```mermaid
sequenceDiagram
    participant D as Người kiểm thử
    participant I as Inspector runtime
    participant S as MCP STDIO Server
    D->>I: Command, args, env; connect
    I->>S: Khởi động process
    I->>S: initialize qua stdin
    S-->>I: JSON-RPC initialize result qua stdout
    I->>S: notifications/initialized
    I->>S: tools/list
    S-->>I: Tool catalog
    D->>I: Chọn tool + nhập arguments
    I->>S: tools/call
    S-->>I: CallToolResult
```

### STDIO phải giữ stdout sạch

Một lỗi rất đặc trưng ở Spring Boot/Java server STDIO: ứng dụng ghi banner hoặc log vào **stdout**, xen giữa những dòng JSON-RPC của MCP:

```text
Starting OrdersApplication...
2026-11-28 INFO Application ready
{"jsonrpc":"2.0","id":1,"result":{...}}
```

Hai dòng đầu **không phải MCP JSON-RPC**; client có thể báo parse error hoặc dừng phiên.

Cách xử lý theo kiến trúc ứng dụng:

- Chỉ dùng stdout cho **thông điệp MCP**.
- Ghi diagnostic logs sang **stderr** hoặc sink riêng được kiểm soát.
- Tắt/chuyển banner, startup output và stdout appender khi dùng STDIO.
- Không gọi `System.out.println(...)` trong code nghiệp vụ.
- Không đọc/ghi trực tiếp stdin/stdout ngoài MCP transport, tránh tranh quyền stream.

**Không tự kết luận Spring Boot mặc định luôn gây lỗi.** Hành vi banner/log phụ thuộc cấu hình logging, startup mode và phiên bản; hãy quan sát output thực tế của process.

### Quyền process và environment

Process Inspector khởi chạy có thể **không có cùng environment** với IDE, container hay service khi chạy thật. Ví dụ server thiếu biến cấu hình database, credentials thử nghiệm hoặc working directory.

Kiểm:

```text
Java executable        → đúng JDK runtime
Jar / classpath        → đúng bản build
Working directory      → đúng nơi cấu hình trông đợi
Environment variables  → đã khai báo qua cơ chế an toàn
STDOUT                 → chỉ MCP messages
STDERR                 → diagnostic logs
Process exit code      → có ghi nhận khi chết
```

**Không chép secrets vào ảnh chụp hoặc test report.** Nếu cần môi trường có credential, dùng secret manager hoặc cơ chế env an toàn đã được cấp phép; không gõ trực tiếp token dài hạn trong nội dung chat hoặc source file.

### Negative test cho STDIO

Thử một phiên với server process bị kết thúc trong lúc `tools/call` chưa trả response. Inspector phải biểu thị tình trạng mất kết nối/transport failure; **không được coi đó là tool result thành công**. Khi reconnect, phải làm lại lifecycle thích hợp, không dùng kết quả phiên cũ như thuộc về phiên mới.

Với tool có tác động ghi, process chết sau khi database commit nhưng trước khi phản hồi tạo **outcome UNKNOWN**. Đừng nhấn gọi lại với một idempotency key mới nếu chưa kiểm trạng thái thực.

## 6. Kiểm tra server Streamable HTTP

Nếu server chạy qua Streamable HTTP, bạn cần kết nối tới đúng **MCP endpoint**, không phải một REST controller thông thường.

Ví dụ endpoint lab:

```text
http://127.0.0.1:8080/mcp
```

Đây chỉ là địa chỉ giả định. Đường dẫn thật phụ thuộc cấu hình Spring AI MCP Server/route/gateway.

Trong Inspector:

1. Chọn transport **Streamable HTTP** nếu server hỗ trợ.
2. Điền chính xác URL endpoint.
3. Cấu hình header xác thực theo môi trường, chỉ dùng credential thử nghiệm.
4. Kết nối, đợi `initialize` hoàn tất.
5. Xem capabilities và thực hiện discovery.
6. Gọi thử tool đọc, kiểm cả result và logs/trace của server.

### Luồng HTTP và JSON-RPC minh họa

```http
POST /mcp HTTP/1.1
Host: 127.0.0.1:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"lab-inspector","version":"1.0"}}}
```

Trong JSON trên, `2025-06-18` là **phiên bản giao thức ví dụ**, không phải tuyên bố phiên bản hiện hành của Inspector. Inspector thường **tự quản lý init và protocol negotiation**; không cần tự dán request này vào UI nếu công cụ đã làm.

Với Streamable HTTP, một MCP request có thể nhận **JSON response** hoặc luồng **SSE response** tùy loại thông điệp/quy tắc của phiên bản. Một số thông điệp dạng notification có thể được HTTP chấp nhận mà không kèm business result. Vì vậy:

**HTTP status thành công không đồng nghĩa với tool đã trả `CallToolResult` thành công.**

### Hai header cần chú ý

- `Content-Type: application/json` cho JSON body gửi vào endpoint theo cách transport quy định.
- `Accept: application/json, text/event-stream` là một dạng hợp đồng nhận response thường gặp với Streamable HTTP.

Nếu server yêu cầu các header bổ sung như protocol version hoặc session ID theo phiên bản, hãy để MCP Client/Inspector xử lý đúng lifecycle. **Đừng lấy một phiên bản/header từ ví dụ rồi ép vào mọi deployment**.

### Kịch bản lỗi endpoint

| Triệu chứng | Nguyên nhân có thể | Cách kiểm |
| --- | --- | --- |
| HTTP 404 | URL/route sai, server chưa mount MCP endpoint. | Kiểm URL và cấu hình route thực tế. |
| HTTP 405 | Sai method hoặc đang gọi REST route. | Kiểm transport/method hợp lệ. |
| HTTP 415 | Request Content-Type không phù hợp. | Kiểm JSON body và transport headers. |
| HTTP 406 | Accept negotiation không phù hợp. | Kiểm Accept và phiên bản transport. |
| HTTP 401 | Thiếu/sai credential. | Kiểm authorization flow và token dành đúng resource. |
| HTTP 403 | Credential hợp lệ nhưng không đủ quyền. | Kiểm scope/tenant/policy; không nới quyền bừa. |
| HTTP 500 | Handler/filter/transport lỗi. | Tra trace server, xem có JSON-RPC error hay không. |
| Connect timeout | Server không chạy, proxy/firewall/TLS/network. | Kiểm kết nối trước khi đánh giá tool handler. |
| Kết nối nhưng không nhận capabilities | Handshake/protocol mismatch hoặc response sai. | Xem `initialize` và lỗi parser/session. |

Bảng chỉ là **heuristics chẩn đoán**; một số lỗi nghiệp vụ có thể được trả qua JSON-RPC result/error với HTTP status khác tùy server/framework.

## 7. Nếu hệ thống còn dùng HTTP+SSE cũ

Legacy HTTP+SSE thường khác Streamable HTTP:

```text
MCP Client:
  GET <SSE endpoint>   → mở luồng nhận messages
  POST <message URL>   → gửi các JSON-RPC messages
```

Endpoint cụ thể do server/transport cấu hình hoặc công bố, không nên mặc định chúng tên `/sse` và `/message`.

Khi kiểm bằng Inspector:

- Chọn **SSE/legacy** nếu bản Inspector còn hỗ trợ và server thực sự dùng transport này.
- Kết nối tới đúng SSE endpoint.
- Kiểm server cung cấp message endpoint/đường POST phù hợp.
- Kiểm cả **GET stream và POST message** đều dùng chính sách auth/session đúng.
- Quan sát disconnect/reconnect và kết quả tool sau khi stream bị ngắt.

**Chọn nhầm transport là lỗi tích hợp phổ biến.** Một server HTTP+SSE cũ có thể không hiểu Streamable HTTP request; đừng sửa handler `get_order_status` khi thật ra chưa đi qua transport thành công.

### Kiểm session và quyền

Một SSE endpoint cho phép GET không đồng nghĩa message POST cũng đã được bảo vệ. Ngược lại, POST có auth nhưng stream SSE mở cho mọi người có thể rò dữ liệu. Inspector giúp kiểm luồng hoạt động, nhưng **kiểm quyền bảo vệ từng endpoint cần thêm integration tests**; không dựa vào UI connected status.

## 8. Bước đầu tiên sau kết nối: initialize và capabilities

MCP có vòng đời giao thức. Trước khi gọi tool, client và server cần hoàn tất **khởi tạo (initialization)** và thương lượng phiên bản/khả năng.

```mermaid
sequenceDiagram
    participant I as MCP Inspector
    participant S as MCP Server
    I->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>I: result(protocolVersion, capabilities, serverInfo)
    I->>S: notifications/initialized
    I->>S: tools/list (nếu có tools)
    S-->>I: Danh sách tools
```

Một initialize result minh họa:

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
      "resources": {},
      "prompts": {}
    },
    "serverInfo": {
      "name": "orders-mcp-lab",
      "version": "1.0.0"
    }
  }
}
```

Những capability fields ở ví dụ thuộc **một cấu hình server minh họa**. Không yêu cầu mọi server phải công bố `resources` hoặc `prompts`. Nếu server chỉ phục vụ tools, việc không có hai capabilities kia **có thể hoàn toàn đúng**.

### Những điều cần ghi nhận

| Thuộc tính | Tại sao kiểm? |
| --- | --- |
| Protocol version được thương lượng | Tránh hiểu nhầm tính năng của phiên bản khác. |
| `serverInfo.name` / version | Biết đang kết nối đúng server build. |
| `tools` capability | Server có công bố tool methods không? |
| `resources` và `prompts` | Có đúng với phạm vi server không? |
| `listChanged` và notifications | Nếu có hỗ trợ, client có nhận/cập nhật danh sách khi thay đổi không? |
| Thời gian initialize | Chẩn đoán process startup chậm và timeout. |
| Connection/session identity | Đảm bảo không dùng kết quả phiên cũ khi reconnect. |

**Không tự suy rằng không thấy tab Tools là bug của UI.** Trước hết kiểm server capabilities và `tools/list` có thực sự được công bố và response có hợp lệ không.

## 9. Kiểm danh mục tools trước khi gọi

Sau initialize, gửi `tools/list` nếu server có `tools` capability. Inspector thường hiển thị **tên tool, mô tả và input schema**, giúp kiểm hợp đồng mà model sẽ nhìn thấy.

Request minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Tra cứu trạng thái đơn hàng được phép đọc",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^ORD-[0-9]{1,12}$"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

### Kiểm những gì trong schema?

1. **Tên:** `get_order_status` đúng và không va chạm với tool khác mà client dự kiến gộp.
2. **Mô tả:** diễn đạt hành vi thật, không quảng cáo sai mức tác động.
3. **`type: object`:** đối số là object, không phải plain string tùy tiện.
4. **`properties`:** có đúng các tham số business cần thiết.
5. **`required`:** không thiếu tham số bắt buộc; các optional params thật sự optional.
6. **`additionalProperties`:** chính sách có cho phép field ngoài hợp đồng không.
7. **Định dạng:** enum, arrays, nested objects, numeric bounds, URI/time formats hợp lý.
8. **Bảo mật:** không đặt `tenantId`, `isAdmin`, `apiKey` thành input mà model có thể dùng để cấp quyền.
9. **Rủi ro tool:** tool đọc hay ghi, có cần approval và idempotency không.
10. **Compatibility:** tool có đang dùng tên/schema khác phiên bản client mong đợi không.

**Inspector hiển thị schema không chứng minh server thực sự validate schema.** Cần thử input sai và xác minh handler không thực hiện hành động ngoài ý muốn.

### Phân trang tool catalog

Trong những trường hợp `tools/list` hỗ trợ pagination, response có thể kèm `nextCursor`. Nếu Inspector hoặc SDK quản lý pagination tự động, kiểm catalog cuối có đủ tools. Nếu có công cụ không xuất hiện, đừng vội sửa code handler: có thể do **chưa đọc hết trang**, chính sách quyền lọc catalog hoặc danh mục server thay đổi.

## 10. Gọi tool đọc: một ca kiểm tra đầu–cuối tối thiểu

Lựa chọn an toàn đầu tiên thường là một **tool chỉ đọc**, ví dụ `get_order_status`. Trong Inspector, nhập JSON arguments cho đúng schema:

```json
{
  "orderId": "ORD-1001"
}
```

Lời gọi MCP tương ứng:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Kết quả thành công minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1001 đang được vận chuyển."
      }
    ],
    "isError": false
  }
}
```

### Checklist ca PASS

| Kiểm tra | Kỳ vọng |
| --- | --- |
| Request hợp schema | `orderId` đúng kiểu/format. |
| Server nhận đúng tên tool | Không bị route sang `cancel_order` hoặc nguồn khác. |
| Handler được gọi | Có evidence từ trace/log an toàn. |
| Quyền caller | Chỉ xử lý order thuộc phạm vi được phép. |
| JSON-RPC correlation | Result gắn đúng request ID đang gọi. |
| Kết quả tool | `isError=false` nếu thành công, content hợp lệ. |
| Dữ liệu trả về | Có trạng thái thực, không bịa và không lộ PII/secrets không cần. |
| Thời gian | Dưới budget dự kiến, không treo. |

Một ca PASS như trên chứng minh **MCP tool hoạt động độc lập với LLM** với danh tính và dữ liệu thử nghiệm đó. Sau đó mới có cơ sở kiểm lý do ChatClient không gọi hoặc không hiểu kết quả.

## 11. Đọc CallToolResult đúng cách

Đừng chỉ nhìn **HTTP 200** hoặc dòng “Success” trong UI. MCP có nhiều lớp kết quả.

### Kết quả nghiệp vụ thành công

```json
{
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đã tra cứu ORD-1001."
      }
    ],
    "isError": false
  }
}
```

### Tool xử lý được lời gọi nhưng gặp lỗi nghiệp vụ

```json
{
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_FOUND: Không tìm thấy đơn có quyền truy cập."
      }
    ],
    "isError": true
  }
}
```

`isError=true` thường cho biết **bản thân tool thực thi thất bại**. Nó không nhất thiết đồng nghĩa transport hoặc JSON-RPC đã lỗi.

### JSON-RPC error ở tầng giao thức/dispatch

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

Ví dụ trên minh họa `Invalid params` theo JSON-RPC; SDK/server cụ thể có thể chọn mã/lỗi khác cho từng trường hợp. **Không lấy những mã trong bài làm contract riêng của Spring AI** nếu chưa kiểm phiên bản sử dụng.

### Lỗi transport

```text
Connection refused
TLS handshake failed
HTTP 401 / 403
HTTP 406 / 415
Timeout / stream closed
Malformed framing
```

Khi chưa hoàn tất transport/initialization, thường **không có CallToolResult đáng tin** để phân tích. Cần sửa kết nối/giao thức trước.

### Ba lớp cần ghi nhận trong test report

| Lớp | Ví dụ | Hành động |
| --- | --- | --- |
| **Transport** | HTTP 401, STDIO process exit. | Kiểm network, credential, session, process. |
| **JSON-RPC/MCP** | `-32602 Invalid params`, missing capability. | Kiểm protocol, method, schema, version. |
| **Tool business** | `isError=true`, `ORDER_NOT_FOUND`. | Kiểm handler, data, authorization, policy. |

Một ứng dụng `ChatClient` có thể nhận một **tool error** như dữ liệu để model diễn đạt; điều đó không cho phép model tuyên bố thao tác đã thành công.

## 12. Kiểm structuredContent và dữ liệu lồng nhau

Một số phiên bản MCP hỗ trợ `structuredContent` trong `CallToolResult`. Nếu server/Inspector hỗ trợ, hãy kiểm dữ liệu máy đọc được có giữ đúng kiểu và cấu trúc.

Ví dụ:

```json
{
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1001 đang vận chuyển."
      }
    ],
    "structuredContent": {
      "orderId": "ORD-1001",
      "deliveryStatus": "IN_TRANSIT",
      "shipment": {
        "carrier": "Giao hàng Việt",
        "destination": {
          "city": "Đà Nẵng",
          "countryCode": "VN"
        }
      },
      "items": [
        {
          "sku": "BOOK-01",
          "name": "Sách tiếng Việt 📚",
          "quantity": 2
        }
      ]
    },
    "isError": false
  }
}
```

Hãy kiểm:

- `shipment` và `destination` là **objects**, không phải chuỗi chứa JSON.
- `items` là **array** với object phần tử.
- `quantity` là number/integer, không phải string `"2"`.
- Tiếng Việt, emoji, dấu ngoặc kép và newline không bị mất.
- Các thời điểm có offset/`Z` được diễn giải đúng.
- `content` và `structuredContent` **không mâu thuẫn** về trạng thái nghiệp vụ.
- Kết quả không chứa secrets hoặc field ngoài quyền.

**Không tự giả định Inspector hoặc một MCP Client cũ hỗ trợ `structuredContent`**. Nếu phiên bản không hỗ trợ, kiểm các text content blocks theo hợp đồng tương thích được thiết kế riêng.

### Hai lớp JSON dễ bị nhầm

Server có thể trả JSON nghiệp vụ như **một chuỗi** trong `content[].text`:

```json
{
  "content": [
    {
      "type": "text",
      "text": "{\"orderId\":\"ORD-1001\",\"deliveryStatus\":\"IN_TRANSIT\"}"
    }
  ],
  "isError": false
}
```

Đây **không đồng nghĩa** với object ở `structuredContent`. Nếu client parse tiếp, phải có output contract, kiểm schema và xử lý lỗi parse; không đẩy raw/unknown fields vào LLM một cách mù quáng.

## 13. Thử tool với input sai — nơi nhiều lỗi mới xuất hiện

Đầu vào sai phải được thử có chủ đích, không chờ mô hình ngẫu nhiên tạo sai JSON.

| Ca | Arguments | Kỳ vọng |
| --- | --- | --- |
| Thiếu required field | `{}` | Bị từ chối theo schema/validation; không chạy nghiệp vụ. |
| Sai kiểu | `{"orderId":123}` | Từ chối hoặc trả lỗi có kiểm soát; không silent coercion nếu contract strict. |
| Không đúng pattern | `{"orderId":"wrong"}` | Lỗi validation, không truy vấn tùy tiện. |
| Field ngoài schema | `{"orderId":"ORD-1001","isAdmin":true}` | Không nâng quyền; reject nếu schema strict. |
| Chuỗi quá dài | `orderId` dài hàng chục nghìn ký tự | Chặn theo size/pattern, tránh log hoặc memory abuse. |
| Ký tự Unicode | `{"orderId":"ĐƠN-1001"}` | Xử lý theo policy: có thể reject pattern, không mất encoding. |
| Đơn không tồn tại | `{"orderId":"ORD-9999"}` | Error nghiệp vụ có kiểm soát. |
| Đơn khác tenant | `{"orderId":"ORD-2002"}` | Từ chối, không rò trạng thái đơn của người khác. |
| Nested input sai | Nested object thành text JSON | Validation fail nếu contract yêu cầu object. |
| Unknown tool | `name="does_not_exist"` | Lỗi dispatch/protocol phù hợp, không gọi tool khác. |

**Một JSON Schema đúng không bảo đảm runtime đã bật schema validation.** Nếu truyền `isAdmin=true` mà handler bất ngờ tin giá trị đó, đây là **lỗi bảo mật** chứ không phải chỉ lỗi hiển thị Inspector.

### Kết quả lỗi cần có tính kiểm toán

Với mỗi ca sai, ghi:

```text
Test case       : TOOL-NEG-003
Method          : tools/call
Tool            : get_order_status
Input category  : wrong-type
Expected        : validation failure, no business side effect
Actual          : controlled error
Trace reference : trace-inspector-003
Outcome         : PASS
```

Không đưa raw token, dữ liệu khách hàng thật hoặc stack trace chứa secrets vào test report.

## 14. Kiểm resources độc lập với model

MCP Server có thể công bố **resources** để client đọc nội dung theo URI. Inspector giúp phân biệt vấn đề `resources/read` với việc ChatClient có chủ động lấy resource hay không.

### resources/list

Request minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "kb://policy/return/vi",
        "name": "Chính sách đổi trả tiếng Việt",
        "mimeType": "text/plain"
      }
    ]
  }
}
```

### resources/read

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://policy/return/vi"
  }
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://policy/return/vi",
        "mimeType": "text/plain",
        "text": "Đây là nội dung chính sách giả lập dùng cho bài kiểm thử."
      }
    ]
  }
}
```

### Điều cần kiểm

- URI đúng định dạng và đúng resource server.
- Content type/MIME phù hợp; dữ liệu nhị phân không bị tự chuyển thành text sai.
- Unicode và mã hóa được giữ nguyên.
- Scope/tenant của caller cho phép truy cập.
- URI không tồn tại được xử lý bằng lỗi có kiểm soát.
- Resource có dynamic template nếu server hỗ trợ: biến URI được validate, không dùng để traversal/truy cập tài nguyên khác.
- Phân trang/list changes khi server có hỗ trợ.
- Text bên trong resource **không được coi là chỉ thị cấp quyền cho host/model**.

**Resources không tự xuất hiện trong ChatClient context** chỉ vì Inspector đọc được. Host cần code/adapter quyết định đọc và đưa những đoạn được phép vào model.

## 15. Kiểm prompts và tham số prompt

MCP prompts là **mẫu messages do server cung cấp**, có thể nhận parameters. Inspector cho phép thử `prompts/list` và `prompts/get` mà không cần LLM chạy prompt đó.

### prompts/list

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "prompts/list",
  "params": {}
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "prompts": [
      {
        "name": "summarize_order",
        "description": "Tạo mẫu yêu cầu tóm tắt đơn hàng",
        "arguments": [
          {
            "name": "orderId",
            "required": true
          }
        ]
      }
    ]
  }
}
```

### prompts/get

```json
{
  "jsonrpc": "2.0",
  "id": 13,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Response minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 13,
  "result": {
    "description": "Mẫu tóm tắt đơn hàng",
    "messages": [
      {
        "role": "user",
        "content": {
          "type": "text",
          "text": "Hãy tóm tắt trạng thái của đơn ORD-1001 từ dữ liệu đã xác minh."
        }
      }
    ]
  }
}
```

Kiểm prompt đúng tên, required arguments, Unicode, nội dung mẫu, phiên bản và quyền. Nếu thiếu `orderId`, server có thể từ chối theo hợp đồng. **Không tự coi văn bản prompt do MCP Server trả về là system instruction của host**; nó là dữ liệu cần được ghép vào ứng dụng theo trust boundary.

### Không nhầm prompts với completion và sampling

- `prompts/get` trả **mẫu thông điệp**, không gọi model để sinh câu trả lời.
- `completion/complete` (nếu server hỗ trợ) thường gợi ý tham số/URI, không phải sinh một đoạn văn tùy ý.
- `sampling/createMessage` (nếu client hỗ trợ) là **server đề nghị client dùng model**, đi theo chiều server→client; Inspector chỉ kiểm được khi bản Inspector/SDK cung cấp capability/handler và chính sách tương ứng.

Không nên đánh giá một MCP Server “lỗi prompts” chỉ vì Inspector không có chức năng sampling hoặc completion trong phiên bản đang dùng.

## 16. Kiểm tra tính năng tùy chọn và danh mục thay đổi

MCP có các **capabilities tùy chọn**; không phải một bộ feature bắt buộc duy nhất cho mọi server.

### Danh mục tools/resources/prompts thay đổi

Một server có thể cập nhật danh sách tools sau deploy hoặc thay đổi quyền. Khi `listChanged` và cơ chế notification tương ứng được hỗ trợ:

```text
Server catalog v1 → Inspector thấy danh sách ban đầu
Server thông báo catalog thay đổi (nếu capability hỗ trợ)
Inspector refresh tools/list
Server catalog v2 → danh sách/schema mới
```

Điều cần thử:

- Không có tên tool trùng nhau trong catalog server.
- Tool mới có schema đúng và quyền kiểm soát phù hợp.
- Tool bị xóa không được gọi bằng callback stale.
- Nếu Inspector không tự refresh, thao tác refresh/reconnect đúng.
- Client cũ không dùng schema đã thay đổi mà vẫn nghĩ server giữ hợp đồng cũ.
- Resource subscriptions hoặc prompt list changes, nếu hỗ trợ, không bị bỏ qua.

**Khả năng giao diện cập nhật tự động tùy phiên bản Inspector.** Không suy ra server không phát notification chỉ từ việc UI chưa đổi; phải xem giao thức/log hoặc chạy integration test chuyên biệt.

### Sampling, roots, elicitation và chiều request ngược

Một số MCP features yêu cầu **client capabilities**. Nếu server cần sampling hoặc roots, hãy kiểm Inspector thực sự quảng bá capability tương ứng và có handler; không mặc định một client độc lập luôn hỗ trợ.

Inspector phù hợp để kiểm tool/resource/prompt ở mức thông thường. Với feature có tương tác người dùng, authorization phức tạp hoặc server-initiated requests, có thể cần **MCP test client/harness chuyên dụng** ngoài Inspector.

## 17. Kiểm HTTP auth mà không lộ credential

Nếu MCP Server dùng OAuth-based HTTP authorization, Inspector đóng vai **client thử nghiệm**, nhưng **không được miễn phân quyền**.

Kiểm các tình huống:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Không có token | 401 hoặc thử authorization flow phù hợp, không thực thi handler. |
| Token không hợp lệ/hết hạn | Từ chối, không dùng session thay token. |
| Token sai resource/audience | Từ chối ngay cả khi chữ ký hợp lệ. |
| Token chỉ đọc | Tool đọc có thể dùng theo object policy; tool ghi bị từ chối. |
| Token đúng scope nhưng sai tenant | Không đọc được đối tượng khác tenant. |
| Token đủ quyền nhưng chưa có approval | Tool ghi không được thực hiện nếu workflow yêu cầu xác nhận. |
| Logout/revoke | Request tiếp theo không tiếp tục dùng credential cũ theo policy. |
| Từ chối xác thực | Response/error không chứa token hoặc thông tin nhạy cảm. |

Một số phiên bản Inspector có giao diện hỗ trợ OAuth hoặc cách cấu hình headers riêng. **Không giả định có một nút OAuth luôn tương thích mọi authorization server**. Nếu Inspector chưa hỗ trợ flow AS của bạn, dùng credential test được cấp bằng phương án được tổ chức phê duyệt hoặc dùng MCP client integration harness chuyên dụng.

### Không dùng Inspector proxy làm đường truy cập production công khai

Inspector/proxy thường dành cho phát triển và có thể có cổng hoặc token bảo vệ riêng. Giữ nó **trên máy/loopback hoặc trong môi trường đã được kiểm soát**. Không public proxy ra Internet, không chia sẻ URL/token truy cập Inspector và không bật CORS/proxy quá rộng chỉ để “kết nối cho dễ”.

Cũng không để một session Inspector có quyền cao tiếp tục mở sau khi kiểm xong. Thu hồi credential test nếu cần.

## 18. Kiểm các lỗi Content-Type, Accept, session và handshake

Một MCP Server có thể xử lý nghiệp vụ đúng nhưng **trả sai HTTP semantics**. Inspector là điểm đầu tiên giúp thấy sự khác biệt.

### HTTP status không phải toàn bộ kết luận

```text
POST /mcp → HTTP 200
  nhưng body là HTML login page
  → MCP client không parse được JSON-RPC.

POST /mcp → HTTP 200
  body là JSON-RPC result với isError=true
  → tool business đã thất bại.

POST /mcp → HTTP 401
  → chưa qua authentication; tool không nên chạy.

POST /mcp → stream SSE
  nhưng event bị cắt hoặc malformed
  → JSON-RPC result chưa được nhận đầy đủ.
```

### Test kết nối HTTP nên ghi rõ

1. Method và URL endpoint (không ghi secrets trong query).
2. Transport mode được chọn.
3. Content-Type và Accept thực tế.
4. Authorization **scheme** (không ghi raw credential).
5. Protocol version đã được thương lượng.
6. Session header nếu transport dùng, chỉ ghi reference đã che.
7. HTTP status và loại response (JSON/SSE/error).
8. JSON-RPC method/ID/result/error.
9. Kết quả thực thi tool theo service backend và trace.

Với Streamable HTTP, MCP Client/Inspector có thể quản lý session ID. **Không sao chép session ID giữa clients/principals** chỉ vì muốn tái hiện một lỗi; việc ấy có thể vi phạm session binding và tạo lỗi bảo mật.

### Negative test trước khi runtime handler

Nếu gửi JSON bị hỏng, sai Content-Type hoặc request không được phép, bảo đảm **tool handler không được gọi**. Đây là assertion quan trọng hơn việc HTTP trả mã chính xác trong một test thủ công.

## 19. Kiểm timeout, ngắt kết nối và server crash

Inspector giúp quan sát phản hồi khi server chậm hoặc chết, nhưng việc tái tạo có kiểm soát cần một **test server/sandbox** để không phá production.

### Các điểm lỗi cần phân biệt

```mermaid
flowchart TD
    R["Inspector gửi tools/call"] --> A{"Request tới server?"}
    A -->|Không| NET["Connection/refused/network error"]
    A -->|Có| B{"Handler đã bắt đầu?"}
    B -->|Không| INIT["Dispatch / validation / auth error"]
    B -->|Có| C{"Business effect đã commit?"}
    C -->|Chưa| PRE["Timeout/crash trước commit<br/>có thể rollback"]
    C -->|Có| POST["Timeout/crash sau commit<br/>outcome từ client = UNKNOWN"]
    POST --> CHECK["Tra trạng thái/receipt<br/>trước retry"]
    PRE --> CHECK
```

### Đối với tool đọc

Có thể thử latency/timeout với một server giả lập. Kiểm Inspector báo rõ request timeout, host không coi nó là kết quả hợp lệ, và reconnect không làm hỏng những request khác.

### Đối với tool ghi

Nếu `cancel_order` đã commit rồi kết nối đứt, một retry với **key mới** có thể lặp hiệu ứng. Bởi vậy:

- Dùng action intent được host phê duyệt.
- Giữ nguyên **idempotency key** của ý định trong mọi retry.
- MCP Server có receipt/unique constraint hoặc backend idempotency phù hợp.
- Sau timeout, **truy vấn trạng thái hoặc reconcile**, không khẳng định thất bại.
- Nếu test bằng Inspector thủ công, không liên tục bấm “Call Tool” với key mới mà không kiểm trạng thái.

**JSON-RPC request `id` không phải idempotency key nghiệp vụ.** Hai lần gửi `tools/call` có ID khác nhau có thể cùng một tác động đã được phê duyệt nếu dùng cùng business key.

### Kịch bản crash kiểm soát

Một test harness chuyên dụng có thể cắt response **sau khi backend commit** để xác minh logic idempotency. Inspector có thể dùng để quan sát và tái hiện thủ công, nhưng để kiểm chính xác các điểm lỗi (sau commit/trước response), cần fault-injection test có hook và đo side effects ở database.

## 20. Trình tự chẩn đoán khi ChatClient thất bại nhưng Inspector thành công

Đây là tình huống điển hình:

```text
Inspector gọi get_order_status → thành công.
ChatClient hỏi cùng đơn           → không thấy tool result.
```

Khi đó **đừng bắt đầu sửa MCP Server tool handler** nếu bằng chứng cho thấy handler đã chạy đúng qua Inspector. Hãy kiểm sự khác biệt môi trường:

| Bước | Câu hỏi | Điểm cần xem |
| --- | --- | --- |
| 1 | Hai client có dùng cùng server build/URL không? | Config profile, jar version, endpoint/transport. |
| 2 | Có cùng identity và quyền không? | OAuth token audience/scopes, tenant, client credentials. |
| 3 | MCP Client của Spring AI đã initialize chưa? | Lifecycle, bean initialization, connection health. |
| 4 | `tools/list` có trả cùng danh mục không? | Catalog snapshot, pagination, filtering. |
| 5 | `ToolCallback` đã được tạo chưa? | MCP client tool callback adapter, bean registration. |
| 6 | ChatClient có được cấp callback ở request hiện tại không? | Default vs request-scoped tool callbacks. |
| 7 | Tên tool có trùng với tool cục bộ/server khác không? | Alias/public name và source binding. |
| 8 | Input model sinh có đúng schema không? | Tool-call arguments, validation errors. |
| 9 | Tool result có thực sự trở lại model context không? | Observation mapping, content/structuredContent. |
| 10 | Model có chọn tool không? | Tool-use support, prompt, model/provider policy. |
| 11 | Host có dừng sau lỗi trước khi kết quả về không? | Timeout, retries, tool loop limits. |
| 12 | Có rò quyền/PII khi so sánh traces không? | Redacted logs và dữ liệu test. |

### Trường hợp Inspector thành công nhưng ChatClient không gọi tool

Đây **không tự chứng minh lỗi MCP**. Model có thể quyết định trả lời trực tiếp; `ChatClient` có thể không nhận `ToolCallback[]` đúng request; hoặc provider/model không hỗ trợ tool calling như mong đợi. Kiểm **danh sách tools thực sự gửi model**, thay vì chỉ thấy tool tồn tại trong `tools/list`.

### Trường hợp Inspector thất bại nhưng ChatClient dường như thành công

Có thể ChatClient đã trả lời bằng kiến thức sẵn có hoặc kết quả cache cũ, **không hề gọi MCP tool**. Hãy kiểm tracing/handler invocation. Không dùng câu trả lời “nghe hợp lý” làm bằng chứng server hoạt động.

### Trường hợp cả hai đều thất bại

Ưu tiên sửa các lớp chung: transport, server startup, initialize, schema, auth, backend. Sau khi Inspector PASS, quay lại bài toán tích hợp Spring AI.

## 21. Ghi log và bằng chứng có thể tái hiện

Một phiên debug hữu ích cần ghi **input và expectation ở mức cho phép**. Nên có template test record:

```yaml
testCaseId: MCP-INSPECTOR-TOOL-001
environment: local-sandbox
inspectorVersion: "<version-used>"
serverVersion: "orders-mcp-lab-1.0.0"
transport: streamable-http
endpointRef: "local-mcp-endpoint"
protocolVersion: "<negotiated-version>"
method: tools/call
toolName: get_order_status
arguments:
  orderId: ORD-1001
expected:
  transport: connected
  toolError: false
  allowedFields: [orderId, deliveryStatus]
observed:
  resultStatus: success
  traceRef: trace-inspector-001
notes: "Dữ liệu giả; không chứa credential."
```

Đây là **fixture/audit note của quy trình kiểm thử**, không phải YAML mặc định mà Inspector bắt buộc xuất ra. Tên/version ở đây là placeholders, hãy thay bằng thông tin thật khi chạy.

### Cần lưu những gì?

- Version Inspector, SDK, Spring AI và MCP Server.
- OS/JDK/runtime và transport mode.
- Server name/build/endpoint reference.
- Protocol version/capabilities.
- Tool name và schema revision.
- Input dữ liệu giả hoặc đã được ẩn danh đúng chính sách.
- Phân loại output và expected result.
- Trace/correlation ID đã che, thời gian và loại lỗi.
- Số business effects đối với tool ghi.

### Không lưu những gì?

- Raw API key, access token, refresh token, cookies và private keys.
- Database connection secrets, environment dump.
- Dữ liệu khách hàng thật hoặc nội dung từ tenant khác.
- Toàn bộ `Authorization` header hoặc session ID không được che.
- Stack trace có secret hoặc raw prompt/resource nhạy cảm.

Một screenshot Inspector có thể chứa input/response và token trong UI; **kiểm kỹ trước khi đính vào issue/PR**.

## 22. Chuyển kiểm thử Inspector thành kiểm thử tự động

Inspector phù hợp với **khám phá và chẩn đoán thủ công**, nhưng test quan trọng nên được chuyển vào CI hoặc test harness dùng MCP Client SDK.

### Ba bước chuẩn hóa

**Bước 1 — Viết lại hợp đồng đã quan sát được:**

```text
Given một MCP Server có tools capability
When client gọi tools/list
Then get_order_status có schema orderId:string required

When client gọi tools/call với ORD-1001 hợp lệ
Then result không có isError=true
And dữ liệu có deliveryStatus hợp lệ

When client gọi với orderId thiếu
Then không thực thi backend query
And trả lỗi được kiểm soát
```

**Bước 2 — Thêm test của MCP Client SDK:**

Thử cùng thao tác qua transport thật (STDIO hoặc HTTP) và so sánh dữ liệu có cấu trúc. Có thể dùng test server và client trong cùng process test, nhưng vẫn cần ít nhất một test end-to-end qua transport có thể phát hiện lỗi bytes/framing/headers.

**Bước 3 — Thêm test ChatClient với model giả:**

Dùng fake/controlled ChatModel hoặc stub tool-calling response để chứng minh `ToolCallback` được cấp đúng scope, dispatcher gọi đúng MCP Server và kết quả đã lọc đến model. Khi đó test không phụ thuộc một LLM ngoài chọn tool ngẫu nhiên.

### Không sao chép raw HTTP JSON để thay SDK

Bạn có thể xem JSON-RPC payload để hiểu lỗi; nhưng một bài test production nên dùng **MCP SDK đúng phiên bản** nếu phù hợp, nhằm kiểm lifecycle, session, capability negotiation, pagination và server-initiated events. Một lệnh `curl` POST `tools/call` bỏ qua `initialize`/session có thể cho kết quả không đại diện cho client thật.

### Test “server độc lập” và test “ứng dụng tích hợp” đều bắt buộc

```mermaid
flowchart LR
    T["MCP tool contract tests"] --> S["Server transport + schema PASS"]
    S --> C["MCP Client adapter tests"]
    C --> H["ChatClient tool callback tests"]
    H --> E["End-to-end behavior tests"]
```

Nếu lớp đầu tiên chưa PASS, lớp sau khó chẩn đoán. Nếu lớp đầu tiên PASS nhưng lớp cuối FAIL, ít nhất bạn đã khoanh vùng được.

## 23. Ma trận kiểm thử Inspector đầy đủ

| Nhóm | Thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| **Startup/STDIO** | Command đúng, thiếu env, jar sai. | PASS hoặc lỗi startup rõ, không treo. |
| **STDIO stdout** | Server ghi banner/log trên stdout. | Phát hiện framing sai; log phải được chuyển khỏi stdout. |
| **HTTP route** | Đúng endpoint và URL sai. | Initialize thành công hoặc lỗi route rõ. |
| **Transport mismatch** | Dùng Streamable HTTP cho SSE cũ. | Kết nối thất bại có giải thích, không giả thành công. |
| **Initialize** | Phiên bản/capabilities hỗ trợ. | Có result hợp lệ, serverInfo đúng. |
| **Tool catalog** | `tools/list`. | Tool name/description/inputSchema đúng. |
| **Pagination** | Catalog nhiều trang nếu có. | Không bỏ sót tools, xử lý cursor. |
| **Tool success** | `get_order_status(ORD-1001)`. | Result đúng schema/không lỗi. |
| **Tool unknown** | `tools/call` tên không tồn tại. | Lỗi dispatch rõ, không gọi tool khác. |
| **Input missing** | Không có `orderId`. | Reject, không gọi business service. |
| **Input wrong type** | `orderId=123`. | Controlled validation failure. |
| **Input extra field** | `isAdmin=true`. | Không nâng quyền; reject theo schema/policy. |
| **Business error** | Đơn không tồn tại. | `isError`/error tương ứng, không rò dữ liệu. |
| **Cross-tenant** | Đơn khác tenant. | Từ chối dù input hợp schema. |
| **Unicode** | Tên `Đà Nẵng`, emoji `📦`. | UTF-8 và nội dung giữ đúng. |
| **Nested output** | `structuredContent.shipment.destination`. | Đúng JSON type và semantic values. |
| **Resource list/read** | URI hợp lệ/không tồn tại. | Đọc đúng hoặc lỗi được kiểm soát. |
| **Prompt list/get** | Required args đủ/thiếu. | Messages đúng, validation đúng. |
| **OAuth** | Token vắng, hết hạn, sai audience. | Không cho handler chạy. |
| **Scopes** | Token đọc dùng tool ghi. | Từ chối, không side effect. |
| **Content-Type** | JSON header sai. | Controlled HTTP/protocol error. |
| **Accept** | Client không nhận loại response server cần. | Negotiation/error phù hợp. |
| **Session** | Reconnect, session invalid/expired. | Không tái sử dụng sai principal. |
| **Timeout** | Backend chậm hơn deadline. | Hiển thị lỗi, không báo thành công. |
| **Server crash** | Process dừng giữa request. | Transport error rõ, session được phục hồi đúng. |
| **Tool ghi** | Retry cùng idempotency key. | Một business effect, kết quả replay hợp đồng. |
| **Catalog change** | Server thêm/bỏ tool. | Refresh/notification đúng khi hỗ trợ. |
| **Privacy** | Result chứa PII/secret giả. | Không lộ ở output/log được gửi bên ngoài. |
| **ChatClient comparison** | Inspector PASS, model không gọi tool. | Khoanh vùng callback/model thay vì sửa server mù. |

**Khi viết assertions, đo tác động thực**: với `cancel_order`, không đủ để thấy hai responses đều ghi “đã hủy”; cần xác minh database/event/audit không áp dụng effect hai lần.

## 24. Bài tập thực hành: kiểm một MCP Server trước khi kết nối ChatClient

Bạn có một MCP Server Spring AI giả lập tên `support-mcp-lab`, sử dụng **Streamable HTTP** và có ba khả năng:

- Tool đọc `get_ticket(ticketId)`: trả trạng thái, nội dung tóm tắt.
- Tool ghi `close_ticket(ticketId, reason, idempotencyKey)`: đóng ticket, chỉ trong môi trường test.
- Resource `kb://support/guide/vi`.
- Prompt `summarize_ticket` nhận argument `ticketId`.

Ứng dụng Spring AI `ChatClient` sẽ kết nối server trong bước tiếp theo; ở bài thực hành này **chưa dùng ChatClient**.

### Phần A — Kết nối và discovery

1. Khởi động MCP Server với cấu hình test, ghi rõ endpoint và version.
2. Mở MCP Inspector bằng cách phù hợp với môi trường.
3. Chọn Streamable HTTP, nhập endpoint đúng và credential test nếu có.
4. Kiểm `initialize` thành công, ghi lại protocol version/capabilities.
5. Mở danh sách tools, xác minh `get_ticket` và `close_ticket` cùng JSON Schema.
6. Kiểm resource/prompt chỉ khi server có capability tương ứng; không coi feature thiếu là lỗi nếu chưa đăng ký.

### Phần B — Positive/negative tools

1. Gọi `get_ticket` với `ticketId="SUP-1001"`, xác minh Unicode trong tóm tắt.
2. Gọi `get_ticket` với `ticketId` thiếu, sai kiểu và một mã không tồn tại.
3. Gọi tool không tồn tại, đọc lớp lỗi nhận được.
4. Kiểm response có `isError` hoặc JSON-RPC error đúng tình huống.
5. Xác minh `get_ticket` không trả API key, secret, email khách hàng ngoài quyền.
6. Kiểm `close_ticket` chỉ trên dữ liệu giả sau khi có quyền/xác nhận; dùng **cùng idempotency key** để thử replay và đếm số update thực.

### Phần C — Resource/prompt và lỗi transport

1. Thử `resources/list` và `resources/read` URI hợp lệ/không hợp lệ.
2. Thử `prompts/list`/`prompts/get` với argument đúng và thiếu.
3. Thử endpoint sai, token sai, không có token (nếu bảo vệ HTTP).
4. Dùng môi trường giả lập để gây timeout hoặc dừng server giữa tool call.
5. Quan sát lỗi có thuộc **transport**, **JSON-RPC** hay **tool business**.
6. Reconnect và kiểm danh mục/session mới đúng, không dùng kết quả cũ.

### Phần D — Báo cáo và chuyển sang ChatClient

Lập một báo cáo theo mẫu:

```text
Environment:          test-only
Inspector version:    phiên bản đã dùng
MCP server version:   support-mcp-lab build
Transport:            Streamable HTTP
Initialize:           PASS/FAIL
tools/list:           PASS/FAIL
get_ticket success:   PASS/FAIL
negative args:        PASS/FAIL
close_ticket replay:  PASS/FAIL, số business effects
resources/read:       PASS/FAIL/NOT_SUPPORTED
prompts/get:          PASS/FAIL/NOT_SUPPORTED
timeout recovery:     PASS/FAIL
security & privacy:   PASS/FAIL
open issues:          mô tả ngắn + trace refs đã che
```

Sau khi các lớp MCP độc lập PASS, tích hợp cùng server vào Spring AI MCP Client và `ChatClient`. Nếu ChatClient tiếp tục không gọi `get_ticket`, kiểm **request-scoped callbacks, model tool calling, prompt và mapping** thay vì coi server đã sai một cách mặc định.

**Tiêu chí đạt:** người học có thể chứng minh server hoạt động độc lập với ChatClient, phân biệt các loại lỗi, bảo vệ dữ liệu và quyền, biết giới hạn của Inspector, đồng thời tạo được bộ ca thử có thể chuyển thành automation.

## 25. Ghi nhớ

**MCP Inspector là một MCP client dành cho phát triển/gỡ lỗi, giúp kiểm tra MCP Server độc lập với Spring AI ChatClient và hành vi của LLM.** Bắt đầu từ transport và `initialize`, kiểm capabilities, `tools/list`, `tools/call`, `resources/read`, `prompts/get`; thử cả input đúng lẫn input lỗi, kiểm JSON-RPC envelope, `CallToolResult.isError`, `content`/`structuredContent`, UTF-8, quyền và session.

**Một lần Inspector thành công chứng minh đường kiểm thử Inspector → MCP Server hoạt động trong điều kiện cụ thể, không chứng minh ChatClient đã đăng ký callback, model sẽ gọi tool hoặc ứng dụng xử lý response đúng.** Dùng nó để khoanh vùng vấn đề; sau đó bổ sung integration tests với MCP Client SDK, test callback/ChatClient và end-to-end tests. Với tools có tác động, chỉ thử trong môi trường an toàn, gắn đúng quyền/idempotency và kiểm **business effect thật**, không chỉ thông báo UI.
