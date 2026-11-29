# Vòng đời `initialize` và `initialized` trong các phiên bản có phiên kết nối

> **Mục tiêu bài học:** Giải thích được vì sao MCP cần bước khởi tạo, thứ tự và ý nghĩa của `initialize`/`notifications/initialized`, cách hai phía quyết định có tương thích phiên bản hay không, và cách kiểm tra một MCP Client/Server của Spring AI khi kết nối chưa sẵn sàng.

**Vị trí trong chương:** *Hợp đồng giao thức và tương thích phiên bản* của module **SPRING_AI_MCP**. Trong toàn bộ module, Spring AI giúp ứng dụng AI dùng công cụ, tài nguyên và prompt qua hợp đồng Model Context Protocol (MCP). Bài này đi sâu vào **thời điểm hợp đồng đó bắt đầu có hiệu lực**, trước khi một `ChatClient` có thể gọi công cụ từ MCP Server.

## 1. Một kết nối đến Server chưa có nghĩa là đã sẵn sàng gọi công cụ

Giả sử một ứng dụng Spring Boot sử dụng Spring AI để xây dựng trợ lý hỗ trợ khách hàng. Ứng dụng có thể kết nối đến MCP Server công bố các khả năng sau:

- Tool `get_order_status` để tra cứu trạng thái đơn hàng.
- Resource chứa chính sách đổi trả.
- Prompt mẫu để tóm tắt một yêu cầu hỗ trợ.

Kết nối TCP/HTTP được mở thành công, hoặc tiến trình MCP Server qua STDIO vừa khởi chạy, mới chỉ chứng tỏ **đường truyền tồn tại**. Client chưa chắc đã biết Server sử dụng phiên bản giao thức nào, công bố nhóm khả năng nào, hay đã chấp nhận bắt đầu trao đổi nghiệp vụ chưa.

Trong các phiên bản MCP tổ chức tương tác theo vòng đời khởi tạo, Client và Server tiến hành một **handshake ở mức giao thức**:

1. MCP Client gửi request `initialize` kèm phiên bản giao thức đề xuất, khả năng phía Client và thông tin nhận diện phần mềm.
2. MCP Server trả response cho `initialize` với phiên bản được chọn, khả năng phía Server và thông tin Server.
3. Client đánh giá kết quả, chỉ tiếp tục nếu phiên bản có thể sử dụng.
4. Client phát notification `notifications/initialized` để thông báo hoàn tất giai đoạn khởi tạo.
5. Hai phía bắt đầu trao đổi thông điệp nghiệp vụ theo tập khả năng đã thương lượng.

Hai tên rất giống nhau nhưng khác bản chất:

| Thành phần | Loại thông điệp JSON-RPC | Ai gửi? | Ý nghĩa |
| --- | --- | --- | --- |
| `initialize` | **Request**, có `id` | Client → Server | Đề nghị bắt đầu phiên làm việc; gửi version, capabilities, clientInfo. |
| Response của `initialize` | **Response**, cùng `id` | Server → Client | Thông báo protocolVersion, capabilities, serverInfo hoặc lỗi. |
| `notifications/initialized` | **Notification**, **không có `id`** | Client → Server | Client đã xử lý kết quả khởi tạo và sẵn sàng tiếp tục. |

`initialized` **không phải** response của `initialize`. Đây là notification riêng, gửi sau response thành công. Notification không có response tương ứng và Client không được coi việc chờ một “phản hồi initialized” là một phần của luồng bình thường.

## 2. Vòng đời ở mức thông điệp

MCP dùng **JSON-RPC 2.0** cho các request, response và notification. Tùy transport, các thông điệp này được truyền qua STDIO hoặc HTTP; hình dạng JSON dưới đây thể hiện **payload giao thức**, chưa bao gồm HTTP header, endpoint hay xử lý stream.

### 2.1. Bước A — Client gửi `initialize`

Một request minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-support-assistant",
      "version": "1.0.0"
    }
  }
}
```

Trong ví dụ, `2025-06-18` là **mốc phiên bản giao thức dùng để minh họa**, không phải lời khẳng định đây là phiên bản mới nhất tại thời điểm đọc. Dùng mốc nào trong dự án thật phải dựa trên khả năng của SDK, Spring AI và MCP Server được triển khai.

Các trường chính:

| Trường | Tác dụng | Lưu ý |
| --- | --- | --- |
| `jsonrpc` | Xác định thông điệp JSON-RPC 2.0. | Giá trị `"2.0"` trong ví dụ. |
| `id` | Liên kết response với request. | Đây là request nên có `id`; không nhầm với ID phiên kết nối HTTP. |
| `method` | Xác định thao tác khởi tạo. | Giá trị `"initialize"`. |
| `protocolVersion` | Phiên bản MCP Client đề xuất. | Không đồng nghĩa phiên bản thư viện Spring AI hoặc phiên bản model. |
| `capabilities` | Những nhóm khả năng Client có thể hỗ trợ. | Ví dụ có thể gồm khả năng liên quan roots, sampling hoặc nhóm mở rộng tùy phiên bản. |
| `clientInfo` | Tên và phiên bản phần mềm Client. | Phục vụ nhận diện/tương thích; không phải chứng thực danh tính. |

`capabilities: {}` được dùng để giữ ví dụ đơn giản. Nó không có nghĩa mọi MCP Client trong thực tế đều không hỗ trợ tính năng nào; Client cần công bố đúng những khả năng nó triển khai theo phiên bản được chọn.

### 2.2. Bước B — Server phản hồi `initialize`

Nếu Server đồng ý với phiên bản đề xuất và hỗ trợ công cụ, response có thể là:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "order-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

**Phân biệt ba lớp phiên bản:**

- `protocolVersion: "2025-06-18"` là mốc của **hợp đồng MCP** đang trao đổi.
- `serverInfo.version: "2.3.0"` là phiên bản **ứng dụng Server** do nhà phát triển đặt.
- Spring AI và MCP SDK có **phiên bản thư viện riêng**, quyết định bộ giao thức và chức năng mà mã đang chạy thực sự hỗ trợ.

Không thể lấy `serverInfo.version` để kết luận hai phía tương thích MCP. Tương tự, không nên so sánh version của các thư viện như thể chúng là chuỗi `protocolVersion`.

Ở ví dụ trên, Server công bố nhóm `tools` và khả năng gửi thông báo khi danh sách công cụ thay đổi. Điều đó **chưa có nghĩa** Server cũng hỗ trợ `resources` hoặc `prompts`. Host cần kiểm tra khả năng trước khi dùng các thao tác tương ứng.

### 2.3. Bước C — Client gửi `notifications/initialized`

Sau khi xác nhận response `initialize` hợp lệ và phiên bản sử dụng được, Client phát notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

Notification này **không có `id`**, vì thế không yêu cầu response. Đây là tín hiệu chuyển giai đoạn từ khởi tạo sang vận hành bình thường.

Một số SDK có thể tạo notification với phần `params` phù hợp với phiên bản đang triển khai. Điều quan trọng đối với bài học là **thứ tự**, **tên method** và sự phân biệt request–notification.

### 2.4. Bước D — Trao đổi nghiệp vụ

Sau giai đoạn khởi tạo, Client có thể khám phá công cụ theo khả năng Server đã công bố:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Server có thể trả danh sách công cụ; Host lựa chọn những công cụ được phép hiển thị cho LLM, rồi một yêu cầu tool calling từ `ChatClient` mới có thể được chuyển thành `tools/call`. Nếu Server không công bố `tools`, không được giả định `tools/list` sẽ luôn hoạt động.

### 2.5. Sơ đồ thứ tự

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant B as API nghiệp vụ
    H->>C: Tạo/cấu hình Client
    C->>S: initialize (request, id=1)
    S-->>C: initialize response (version + capabilities)
    C->>C: Kiểm tra phiên bản và khả năng
    alt Tương thích
        C->>S: notifications/initialized (không id)
        C->>S: tools/list (request, id=2)
        S-->>C: Danh sách tool
        H->>C: Gọi tool đã được phép
        C->>S: tools/call
        S->>B: Kiểm tra quyền và thực thi
        B-->>S: Kết quả
        S-->>C: Tool result
        C-->>H: Dữ liệu để trả cho LLM
    else Không tương thích
        C->>C: Đánh dấu lỗi khởi tạo
        Note over C,S: Không gọi tools/list hoặc tools/call
    end
```

## 3. Thương lượng phiên bản: Server không “nâng cấp hộ” Client

Trường `protocolVersion` trong request là đề xuất từ Client. Nếu Server hỗ trợ phiên bản ấy, nó thường chọn đúng phiên bản đó. Khi Server không hỗ trợ phiên bản được đề xuất, Server có thể trả một phiên bản mà nó hỗ trợ theo quy tắc của phiên bản giao thức liên quan.

Client phải kiểm tra **phiên bản Server trả lại**. Việc Server chọn được một phiên bản nào đó không chứng minh rằng Client hiểu phiên bản đó.

Ví dụ:

| Client đề xuất | Server trả về | Client thực sự hỗ trợ | Kết quả |
| --- | --- | --- | --- |
| `2025-06-18` | `2025-06-18` | `2025-06-18` | Có thể tiếp tục sau khi xác nhận capabilities. |
| `2025-06-18` | `2025-03-26` | Cả hai mốc | Có thể tiếp tục **nếu** SDK thực sự triển khai mốc Server chọn. |
| `2025-06-18` | `2025-03-26` | Chỉ `2025-06-18` | Phải dừng luồng khởi tạo, xử lý như không tương thích. |
| `2025-06-18` | Giá trị không hợp lệ hoặc thiếu | Bất kỳ | Báo lỗi handshake; không mở luồng công cụ. |

Các mốc trong bảng chỉ để mô phỏng khả năng tương thích; mỗi bản MCP SDK cần được kiểm tra theo tài liệu và kiểm thử của phiên bản đang dùng.

**Không có cơ chế mặc định đảm bảo tìm được phiên bản chung** nếu phía Client và Server không hỗ trợ cùng hợp đồng. Request `initialize` không phải một bảng toàn bộ các phiên bản mà Client hỗ trợ để Server tự chọn tùy ý; phía Client phải tự xác định kết quả trả về có nằm trong tập nó triển khai hay không.

Ví dụ phản hồi Server chọn phiên bản khác:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "legacy-order-server",
      "version": "1.8.0"
    }
  }
}
```

Một ứng dụng chỉ được kiểm thử với MCP `2025-06-18` phải coi kết quả trên là không tương thích. Chấp nhận chuỗi phiên bản chỉ vì nó có vẻ “cũ hơn” không chứng minh các thông điệp và transport sẽ tương thích.

**Phải tách hai câu hỏi:**

1. **Có cùng hợp đồng giao thức không?** Kiểm tra `protocolVersion` cùng hành vi mà SDK triển khai.
2. **Có hỗ trợ thao tác muốn dùng không?** Kiểm tra `capabilities` và danh sách tool/resource/prompt thực tế sau khi khởi tạo.

Kể cả hai phía khớp `protocolVersion`, một Server chỉ công bố `tools` vẫn không tự nhiên có các API `resources` hoặc `prompts`.

## 4. Máy trạng thái của MCP Client

Nên hình dung vòng đời như một máy trạng thái, thay vì một lệnh “connect()” duy nhất:

```mermaid
stateDiagram-v2
    [*] --> TransportReady: Mở transport
    TransportReady --> InitializePending: Gửi initialize
    InitializePending --> Negotiated: Response hợp lệ + version hỗ trợ
    InitializePending --> Failed: Lỗi / timeout / version không hỗ trợ
    Negotiated --> Ready: Gửi notifications/initialized
    Negotiated --> Failed: Không thể hoàn tất khởi tạo
    Ready --> Ready: tools/list, tools/call, resources, prompts...
    Ready --> Closed: Đóng phiên / Server kết thúc
    Ready --> Failed: Phiên mất hiệu lực / lỗi nghiêm trọng
    Failed --> TransportReady: Khởi tạo phiên mới khi phù hợp
    Closed --> [*]
```

Các trạng thái `TransportReady`, `InitializePending`, `Negotiated`, `Ready` là **tên tự đặt để lý giải**, không phải enum bắt buộc của MCP SDK.

Từ đây có các bất biến thiết kế:

- Không cho phép logic nghiệp vụ sử dụng tools/resources/prompts khi Client đang chờ response `initialize`.
- Không phát `notifications/initialized` trước khi xử lý một response `initialize` thành công.
- Không coi notification như request cần phản hồi theo `id`.
- Không công bố danh sách tool cho `ChatClient` khi quá trình khởi tạo thất bại hoặc Server không công bố khả năng liên quan.
- Khi phiên không còn hợp lệ, đánh dấu kết nối không sẵn sàng và thực hiện quy trình phục hồi phù hợp transport; không mặc nhiên tái sử dụng trạng thái `Ready` cũ.

Giao thức có thể có ngoại lệ được định nghĩa cho những thông điệp điều khiển nhất định trong giai đoạn khởi tạo (chẳng hạn ping tùy phiên bản). Ngoại lệ đó không biến `tools/call` thành một thao tác hợp lệ trước khi hoàn tất khởi tạo.

## 5. Phiên MCP khác kết nối mạng như thế nào?

Từ “session” thường dễ bị dùng lẫn cho ba thứ:

| Khái niệm | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Kết nối transport** | Kênh chuyển thông điệp. | Tiến trình STDIO; một request/response HTTP. |
| **Phiên làm việc MCP** | Ngữ cảnh logic của tương tác sau khi khởi tạo, có thể được duy trì giữa nhiều thông điệp. | Server ghi nhận một phiên Client đã `initialize` thành công. |
| **Phiên người dùng ứng dụng** | Danh tính, tenant và quyền của người dùng cuối. | Người đăng nhập được phép xem một tập đơn hàng. |

Ba khái niệm **không thay thế nhau**. Một MCP Client “đã khởi tạo” không đồng nghĩa người dùng của trợ lý có quyền truy cập mọi công cụ; chính sách ứng dụng và hệ thống nguồn vẫn phải kiểm tra quyền.

### 5.1. Với STDIO

Host thường khởi chạy MCP Server như một tiến trình con và trao đổi JSON-RPC qua stdin/stdout. Trong cách triển khai có trạng thái, vòng đời giao thức thường gắn với tiến trình Server đó.

- Mở process thành công chưa đủ; Client cần hoàn tất handshake.
- Khi process dừng, phiên tương ứng không thể tiếp tục trên đường truyền cũ.
- Khởi động process Server mới thường cần thực hiện lại `initialize` và `notifications/initialized`.
- Đừng ghi log tự do ra **stdout** nếu kênh đó dành cho thông điệp MCP; log không thuộc giao thức có thể làm hỏng việc phân tích thông điệp. Dùng luồng log được thiết kế riêng, thường là stderr.

### 5.2. Với Streamable HTTP

Mỗi HTTP request hoặc luồng phản hồi **không nhất thiết** là một phiên MCP mới. Trong các phiên bản transport hỗ trợ session, Server **có thể** cấp định danh phiên, thường qua header `Mcp-Session-Id` trong phản hồi khởi tạo. Client cần giữ và gửi lại định danh theo quy định của phiên bản transport đó.

Ở những phiên bản có yêu cầu về header phiên bản trong HTTP, Client cũng phải gửi `MCP-Protocol-Version` với giá trị giao thức đã thương lượng ở các request liên quan. Không coi tên header hay yêu cầu chi tiết của mọi bản transport là giống hệt nhau: cần đối chiếu specification/SDK đúng phiên bản triển khai.

Một kết nối HTTP bị ngắt chưa chắc làm phiên MCP hết hạn. Ngược lại, một response báo phiên không còn hợp lệ có nghĩa Client không được giả định Server nhớ danh sách khả năng hoặc trạng thái khởi tạo cũ.

Ví dụ **minh họa** một phiên HTTP có session ID:

```text
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
... payload initialize ...

HTTP/1.1 200 OK
Mcp-Session-Id: <opaque-session-id>
... payload initialize response ...

POST /mcp HTTP/1.1
Mcp-Session-Id: <opaque-session-id>
MCP-Protocol-Version: 2025-06-18
... payload các thông điệp tiếp theo ...
```

Đây là **phác họa luồng header**. Nó không mô tả đầy đủ các kiểu nội dung, xác thực, quy tắc POST/GET, stream hay đóng session của mọi phiên bản Streamable HTTP. Không copy thành request production mà thiếu kiểm tra contract transport hiện dùng.

Session ID là dữ liệu phiên có thể có giá trị bảo mật; không phát tán tùy tiện vào prompt, URL công khai hoặc log. Đặc biệt, session ID **không phải** chứng nhận người dùng cuối có quyền thực hiện nghiệp vụ.

### 5.3. Server stateless và Server có lưu phiên

Không phải Server HTTP nào cũng giữ trạng thái giống nhau. Có Server duy trì session qua nhiều request; có cách triển khai stateless hoặc proxy làm việc theo giới hạn của phiên bản giao thức và transport. Vì thế, hãy đặt câu hỏi:

1. Server có cấp hoặc yêu cầu session ID không?
2. Một lần `initialize` có hiệu lực trong phạm vi nào?
3. Khi phiên hết hạn, lỗi nào báo cho Client biết phải khởi tạo lại?
4. Sau ngắt mạng, có cơ chế tiếp tục phiên hay cần bắt đầu phiên mới?
5. Trạng thái đã xác thực và định danh tenant được truyền qua đâu?

Không lấy việc một TCP connection tồn tại hoặc một HTTP request thành công làm bằng chứng cho các câu hỏi trên.

## 6. Trách nhiệm của Spring AI trong vòng đời này

Trong ứng dụng dùng Spring AI, có thể phân chia như sau:

```mermaid
flowchart TB
    U["Người dùng"] --> H["Spring Boot Host"]
    H --> CH["ChatClient / Tool Calling"]
    CH --> CP["Các tool callback được cho phép"]
    CP --> MC["Spring AI MCP Client integration"]
    MC --> SDK["MCP SDK: initialize, initialized, capabilities, transport"]
    SDK <-->|"STDIO hoặc HTTP"| SV["MCP Server"]
    SV --> P["Kiểm tra quyền + nghiệp vụ"]
```

Ứng dụng thường dùng starter/integration MCP Client của Spring AI để quản lý việc tạo kết nối và đăng ký công cụ. **Bước khởi tạo giao thức thường được SDK/integration xử lý**, không phải mỗi lần `ChatClient` tạo prompt thì lập trình viên gửi thủ công hai thông điệp JSON-RPC.

Trong thực tế, phần code của ứng dụng nên quan tâm đến bốn vấn đề:

1. **Kết nối:** Chọn đúng transport và endpoint/process, giới hạn timeout và thiết lập xác thực phù hợp.
2. **Tương thích:** Bảo đảm Spring AI, MCP SDK và Server có phiên bản giao thức/transport tương thích; ghi lại phiên bản đã thương lượng trong log kỹ thuật có kiểm soát.
3. **Sẵn sàng:** Chỉ đưa những tool của MCP Server đã được khởi tạo và kiểm tra khả năng vào cấu hình tool callback cho `ChatClient`.
4. **Thất bại:** Có hành vi khi Server mất kết nối, timeout hoặc không hỗ trợ giao thức: không chuyển lời gọi đến kết nối chưa sẵn sàng và không yêu cầu LLM tự bịa dữ liệu nghiệp vụ.

### 6.1. Mã giả cho cổng trạng thái sẵn sàng

Đây là **pseudocode**, diễn tả chính sách ứng dụng; các tên API không phải cam kết về một phiên bản Spring AI/MCP SDK cụ thể:

```java
McpConnection connection = connect(configuredTransport);

InitializeResult result = connection.initialize(
    supportedProtocolVersion,
    clientCapabilities,
    clientInfo
);

if (!supportedVersions.contains(result.protocolVersion())) {
    connection.close();
    throw new IncompatibleMcpVersionException(result.protocolVersion());
}

connection.sendInitializedNotification();

if (result.capabilities().supportsTools()) {
    ToolCallbacks callbacks = connection.discoverAllowedTools();
    chatClient.registerTools(callbacks);
}
```

Pseudocode mô tả thứ tự logic. Với SDK hiện đại, một hàm `initialize()` có thể **đã bao gồm** gửi notification và tạo trạng thái sẵn sàng; khi đó **không gửi notification trùng lần nữa**. Cần xem API cụ thể và để integration xử lý handshake đúng một lần theo vòng đời Client.

Chẳng hạn, nếu `ChatClient` đã được dựng ở thời điểm ứng dụng khởi động nhưng MCP Server chưa sẵn sàng, Host có thể:

- Chưa cung cấp callback của Server đó cho model.
- Chặn lời gọi tới Server và trả thông báo “dịch vụ hiện không khả dụng”.
- Chờ cơ chế phục hồi trạng thái của integration rồi mới đăng ký lại các callback hợp lệ.

Giải pháp cụ thể phụ thuộc chế độ đăng ký tools và cách lifecycle bean của phiên bản Spring AI đang chạy.

## 7. Lỗi thường gặp khi `initialize` hoặc `initialized`

| Tình huống | Dấu hiệu quan sát | Nguyên nhân có thể | Hành vi nên có |
| --- | --- | --- | --- |
| Không nhận response `initialize` | Timeout, không có `id` response tương ứng. | Server chưa chạy, endpoint sai, transport không khớp, process lỗi. | Giới hạn timeout, kết thúc kết nối lỗi và báo nguyên nhân kỹ thuật. |
| Response trả version không hỗ trợ | `protocolVersion` khác tập Client triển khai. | Lệch phiên bản hoặc cấu hình. | Dừng handshake; không thực hiện `tools/list`. |
| Response sai cấu trúc | Thiếu field bắt buộc, JSON-RPC error hoặc `id` sai. | Lỗi triển khai hay proxy can thiệp. | Kiểm tra contract; không đánh dấu `Ready`. |
| Quên `notifications/initialized` | Server có thể chưa chuyển sang giai đoạn vận hành. | Quản lý lifecycle sai hoặc tích hợp SDK chưa hoàn chỉnh. | Kiểm tra trace và API SDK; không gửi trùng nếu SDK tự xử lý. |
| Gửi notification trước response | Thông điệp sai thứ tự. | Client chạy đồng thời không kiểm soát. | Tuân thủ trình tự state machine. |
| Gọi `tools/list` trước khi sẵn sàng | Lỗi giao thức hoặc kết quả không ổn định. | Race condition khi khởi tạo tool callbacks. | Chặn lệnh nghiệp vụ đến khi handshake xong. |
| Session HTTP không còn hợp lệ | HTTP báo lỗi phiên hoặc Server không nhận session ID. | Phiên hết hạn, Server restart, session thiếu/sai. | Thiết lập phiên mới và khởi tạo lại theo quy tắc transport. |
| Khởi tạo lại vô hạn | CPU/log tăng, ứng dụng liên tục reconnect. | Retry không có giới hạn hoặc thiếu phân biệt lỗi cố định. | Backoff có giới hạn; lỗi không tương thích version thường không nên retry mù. |

**Lưu ý khi xử lý lỗi:** JSON-RPC error của một request, lỗi HTTP của transport và lỗi nghiệp vụ từ `tools/call` là những cấp độ khác nhau. Phân loại đúng giúp quyết định có khởi tạo lại phiên, thử lại request hay thông báo lỗi nghiệp vụ.

## 8. Quan sát và kiểm thử handshake

Một phép thử khởi tạo tốt cần xác minh **thứ tự thông điệp lẫn điều kiện sẵn sàng**, không chỉ kiểm tra port đang mở.

### 8.1. Bảng kiểm thử tối thiểu

| Trường hợp | Thiết lập | Điều mong đợi |
| --- | --- | --- |
| **Happy path** | Client và Server cùng hỗ trợ phiên bản đề xuất. | Một `initialize` request, response khớp `id`, notification `initialized` sau response, sau đó mới `tools/list`. |
| **Version fallback hợp lệ** | Server trả mốc khác mà Client có triển khai. | Client tiếp tục bằng mốc đã chọn, rồi mới thông báo `initialized`. |
| **Version mismatch** | Server trả mốc Client không hỗ trợ. | Client không gửi `initialized` hoặc lời gọi nghiệp vụ; báo không tương thích. |
| **Response không hợp lệ** | Thiếu `protocolVersion` hoặc response không khớp `id`. | Handshake thất bại, không đăng ký tool. |
| **Server chậm** | Trì hoãn response `initialize` quá timeout. | Client không treo vô hạn, đóng hoặc phục hồi theo chính sách. |
| **Thông điệp sai thứ tự** | Client thử `tools/call` trước khởi tạo. | Bị chặn tại Client hoặc từ chối theo contract Server, không phát sinh thay đổi nghiệp vụ. |
| **Mất phiên HTTP** | Phiên được cấp trước đó bị Server coi là hết hạn. | Client ngừng dùng session cũ và thực hiện quy trình tạo phiên mới đúng transport. |
| **Chỉ hỗ trợ tools** | Server công bố `tools` nhưng không công bố `resources`/`prompts`. | Không tự gọi thao tác từ nhóm khả năng không có. |

Có thể dùng **MCP Server giả lập** trả có kiểm soát các payload `initialize`, lỗi và độ trễ để kiểm thử trạng thái Client. Với Spring AI, kiểm thử tích hợp nên xác nhận lúc nào tool callback xuất hiện đối với `ChatClient` và hành vi khi MCP Server tạm mất kết nối.

### 8.2. Những gì cần ghi log

Ghi dấu mốc và mã tương quan phục vụ truy vết:

```text
client=order-mcp
transport=streamable-http
event=initialize_sent
request_id=1
proposed_protocol_version=2025-06-18

client=order-mcp
event=initialize_accepted
negotiated_protocol_version=2025-06-18
server_capabilities=tools

client=order-mcp
event=initialized_sent
state=ready
```

Đây là log minh họa, không phải log chuẩn được SDK tự động phát ra. Nên ghi thêm thời gian xử lý, kết quả thất bại, tên endpoint ở mức phù hợp và ID tương quan. **Không đưa access token, session ID nhạy cảm, nội dung đơn hàng hoặc toàn bộ prompt vào log.**

### 8.3. Một phép kiểm thử bằng lời

Hãy chứng minh rằng trong phiên có thứ tự:

```text
initialize -> initialize response -> notifications/initialized -> tools/list
```

phần mềm chỉ đưa `get_order_status` vào danh sách tool cho mô hình sau khi biết Server công bố `tools` và Server hoàn tất bước khởi tạo. Nếu đổi response thành:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "unsupported-by-client",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "order-mcp-server",
      "version": "2.3.0"
    }
  }
}
```

thì quan sát đúng phải là: Client **từ chối**, không gửi `notifications/initialized` và không gọi `tools/list` hay `tools/call`. Giá trị `unsupported-by-client` là dữ liệu thử lỗi, không phải phiên bản MCP có thật.

## 9. Tình huống thực hành cho hệ thống Spring AI

**Bối cảnh:** Một nhóm có `support-assistant` viết bằng Spring Boot/Spring AI và hai MCP Server:

- `catalog-mcp` cung cấp `tools` để kiểm tra sản phẩm.
- `policy-mcp` cung cấp `resources` cho quy định đổi trả.

Trong môi trường phát triển, cả hai Server kết nối được. Khi triển khai lên staging, `catalog-mcp` trả phiên bản MCP mà MCP Client hiện tại không hỗ trợ; `policy-mcp` vẫn khởi tạo thành công.

**Yêu cầu thực hành:**

1. Vẽ sơ đồ trình tự `initialize`, response, `notifications/initialized`, rồi `tools/list` hoặc `resources/list` tương ứng.
2. Xác định nơi kiểm tra `protocolVersion` và nơi kiểm tra `capabilities`; trình bày tại sao hai phép kiểm tra đều cần.
3. Thiết kế hành vi `ChatClient` khi `catalog-mcp` lỗi: không dùng công cụ sản phẩm từ phiên hỏng, vẫn có thể dùng nguồn chính sách nếu Host cho phép và kết nối còn lại hoạt động.
4. Phác thảo cách thông báo cho người dùng khi họ hỏi tồn kho mà không có công cụ tra cứu sẵn sàng: nêu rõ không xác minh được dữ liệu mới nhất, không tự tạo số lượng tồn kho.
5. Viết bảng kiểm thử bao gồm mismatch, timeout, khởi tạo thành công và mất session HTTP.

**Tiêu chí hoàn thành:** Người học mô tả đúng thứ tự của ba thông điệp khởi tạo; phân biệt giao thức/transport/phiên ứng dụng; hiểu điều kiện để tiếp tục sau khi Server trả phiên bản khác; không để tool callback chưa sẵn sàng hoặc không đủ quyền được dùng trong hội thoại.

## 10. Câu hỏi tự kiểm tra

**1. Vì sao đã mở được HTTP connection mà vẫn cần `initialize`?**

Vì HTTP chỉ cung cấp đường truyền. `initialize` giúp hai phía trao đổi phiên bản giao thức và khả năng trước khi xử lý các thao tác MCP.

**2. Có nên đợi response JSON-RPC của `notifications/initialized`?**

Không. Đó là notification nên không có `id` và không yêu cầu response.

**3. Server trả `protocolVersion` khác request có phải luôn là lỗi?**

Không nhất thiết. Client chỉ được tiếp tục nếu **thực sự hỗ trợ** phiên bản Server trả và các điều kiện hợp đồng liên quan; nếu không, phải dừng khởi tạo.

**4. Một Server có `tools` trong capabilities có đồng thời cung cấp `prompts` không?**

Không có đảm bảo. Phải kiểm tra từng nhóm khả năng được công bố và hành vi thực tế.

**5. Khi Streamable HTTP dùng nhiều HTTP request, có phải gửi `initialize` cho mỗi request?**

Không mặc định. Đơn vị phiên MCP và cách duy trì session tùy phiên bản và triển khai transport; cần theo đúng quy tắc quản lý session của Server.

**6. `initialized` có chứng minh người dùng có quyền gọi `create_refund` không?**

Không. Handshake ở mức giao thức không thay thế xác thực, phân quyền và xác nhận thao tác nghiệp vụ.

---

**Ghi nhớ:** Trong các phiên bản MCP có vòng đời khởi tạo phiên kết nối, `initialize` là **request thương lượng giao thức/khả năng**, response của nó xác định điều kiện tương thích, còn `notifications/initialized` là **notification chuyển sang trạng thái sẵn sàng**. Ứng dụng Spring AI phải tôn trọng thứ tự này thông qua SDK/integration, kiểm soát khả năng đưa vào `ChatClient`, và khởi tạo lại đúng lúc khi phiên thực sự không còn hợp lệ.
