# Báo tiến độ và xử lý yêu cầu hủy khi giao thức hỗ trợ

Một MCP Server có thể trả lời `lookup_order_status` trong vài chục mili giây, nhưng một tool khác như `generate_delivery_report` có thể phải đọc nhiều đơn, tổng hợp dữ liệu và xuất một báo cáo trong nhiều giây. Nếu người dùng chỉ thấy giao diện quay mãi, họ không biết công việc đang chạy, đã kẹt hay cần dừng. Ngược lại, nếu người dùng nhấn “Hủy” mà ứng dụng chỉ đóng HTTP connection, công việc ở MCP Server có thể vẫn tiếp tục, thậm chí đã tạo tác động phụ.

Trong module **SPRING_AI_MCP**, Spring AI giúp ứng dụng AI truy cập công cụ, tài nguyên và prompt qua Model Context Protocol (MCP). Bài thuộc chương **Request context và tính năng MCP tùy chọn**, tập trung vào hai khả năng **báo tiến độ (progress notifications)** và **hủy yêu cầu đang xử lý (cancellation notifications)**. Ta thiết kế request context cho một MCP tool chạy lâu, phân biệt tín hiệu giao thức với trạng thái nghiệp vụ, tích hợp MCP Client/Server theo phiên bản thực tế, xử lý timeout, quyền, reconnect và kiểm thử lỗi.

**Phạm vi và điều kiện:** thông điệp MCP minh họa ở đây dùng kiểu JSON-RPC của các phiên bản có `notifications/progress` và `notifications/cancelled`. Tên API trong MCP Java SDK, callback của Spring AI Starter và khả năng chuyển progress/cancel từ `ChatClient` phụ thuộc **phiên bản SDK, transport và cấu hình cụ thể**. Không mặc định chỉ cần bật Spring AI MCP là một tool sẽ tự báo tiến độ hoặc tự ngừng khi người dùng đóng cửa sổ chat.

## 1. Kết quả học tập

Sau khi hoàn thành, người học có thể:

1. Xác định khi nào nên báo tiến độ, khi nào nên trả kết quả một lần và khi nào nên chuyển sang mô hình tác vụ bất đồng bộ riêng.
2. Gắn `_meta.progressToken` vào request có nhu cầu theo dõi và liên hệ nó với các `notifications/progress`.
3. Phân biệt `progressToken` với **JSON-RPC request `id`**, session ID, trace ID và idempotency key.
4. Đọc đúng `progress`, `total` tùy chọn và `message`; không diễn giải mọi số tiến độ thành phần trăm.
5. Tạo và xử lý `notifications/cancelled` tham chiếu `requestId` của yêu cầu đang chạy.
6. Hiểu **cooperative cancellation**: một notification không bảo đảm rollback, không bảo đảm request chưa tạo tác động phụ và không phải một response hoàn thành.
7. Kết hợp giới hạn thời gian, propagation xuống backend, xử lý race với result cuối và chính sách retry an toàn.
8. Kiểm tra Server/Client/transport/Starter có thực sự hỗ trợ progress và cancellation ở **đúng đường thực thi đang dùng**.
9. Tích hợp trạng thái hoạt động vào ứng dụng có `ChatClient` mà không tự tuyên bố model đã hủy thành công.
10. Xây bộ kiểm thử gồm tiến độ tăng, token sai, hủy trước/sau hoàn thành, mất kết nối và tool có tác động phụ.

Ví dụ xuyên suốt sử dụng một tool `generate_delivery_report` **chỉ đọc** tạo báo cáo tình trạng giao hàng. Một tool khác, `send_delivery_notice`, **có tác động phụ** và được dùng để nhấn mạnh rằng yêu cầu hủy không tương đương hủy giao dịch.

## 2. Bài toán: một lời gọi có thể kéo dài hơn một lần trao đổi HTTP

Giả sử người dùng hỏi:

> “Tạo báo cáo tổng hợp các đơn giao trễ trong tháng này, và cho tôi biết khi nào có kết quả.”

Host dùng Spring AI `ChatClient` hoặc một lớp điều phối để gọi công cụ của MCP Server. Tool phải:

- Xác thực quyền `reports:read` và tenant đang đăng nhập.
- Truy vấn nhiều lô dữ liệu nhưng không vượt giới hạn byte/bản ghi.
- Cho phép quan sát các cột mốc đã hoàn thành nếu hai đầu hỗ trợ.
- Ngừng phần công việc **chưa thực hiện** khi người dùng yêu cầu hủy.
- Trả result cuối **chỉ một lần** hoặc kết thúc theo contract hủy/lỗi đã định nghĩa.
- Không đưa thông tin riêng tư vào message tiến độ.

Sơ đồ trạng thái ở mức ứng dụng:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: MCP tools/call được chấp nhận
    RUNNING --> RUNNING: progress notification
    RUNNING --> CANCEL_REQUESTED: Nhận hủy hợp lệ
    CANCEL_REQUESTED --> CANCELLED: Backend dừng an toàn
    CANCEL_REQUESTED --> COMPLETED: Đã hoàn thành trước khi hủy có tác dụng
    RUNNING --> COMPLETED: Kết quả cuối hợp lệ
    RUNNING --> FAILED: Lỗi không khôi phục
    RUNNING --> TIMED_OUT: Hết deadline
    CANCEL_REQUESTED --> FAILED: Lỗi trong quá trình dừng
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
    TIMED_OUT --> [*]
```

Các trạng thái `CREATED`, `RUNNING`, `CANCEL_REQUESTED`, `CANCELLED`... là **mô hình quản lý tác vụ do ứng dụng tự định nghĩa**. MCP không tự cấp một state machine đầy đủ cho mọi `tools/call`. Trong thực tế, kết quả cuối và tín hiệu hủy có thể đến gần như đồng thời, nên Host cần quyết định cách hiển thị trạng thái một cách nhất quán.

## 3. Phân biệt bốn loại tín hiệu

| Tín hiệu | Ví dụ | Ý nghĩa | Không được suy ra |
| --- | --- | --- | --- |
| **Progress notification** | `notifications/progress` | Một request đang xử lý có thông tin tiến độ | Tool đã hoàn thành hoặc phần trăm chắc chắn chính xác |
| **Cancellation notification** | `notifications/cancelled` | Một bên đề nghị bên kia dừng request đang chạy | Backend đã dừng hoặc rollback đã thành công |
| **JSON-RPC result/error** | `result` hoặc `error` với `id` | Phản hồi cuối cho request tương ứng | Progress thay được result cuối |
| **Transport interruption** | STDIO EOF, HTTP timeout, SSE disconnect | Đường truyền/phiên có sự cố | Server chưa chạy hoặc chắc chắn chưa có tác động phụ |

**Progress và cancellation là notification**, không phải các tool bình thường. Theo JSON-RPC, notification không có `id` riêng để yêu cầu bên nhận trả JSON-RPC response. Chúng không phải `tools/call` và không được tự biến thành một lượt gọi tool mới của LLM.

### Những định danh không được nhầm

| Định danh | Ai cấp/đặt? | Mục đích |
| --- | --- | --- |
| `id` trong JSON-RPC request | Bên gửi request | Liên hệ request với response cuối |
| `_meta.progressToken` | Bên gửi request muốn nhận tiến độ | Liên hệ các progress notifications với request đó |
| `requestId` trong `notifications/cancelled` | Tham chiếu `id` của request muốn hủy | Chỉ ra chính xác lời gọi cần yêu cầu dừng |
| `Mcp-Session-Id` nếu có | Transport/Server tùy phiên bản | Quản lý phiên MCP, **không** thay thế auth |
| Trace/correlation ID | Hạ tầng ứng dụng | Ghép log và đo hiệu năng |
| Idempotency key | Hợp đồng nghiệp vụ | Chống tạo tác động phụ trùng khi retry |

Không dùng một identifier thay identifier khác trừ khi hợp đồng đã cố ý thiết kế và có kiểm thử tương ứng. Đặc biệt, `progressToken` **không** phải `requestId` để gửi cancellation.

## 4. Luồng báo tiến độ: gắn token trong request

### 4.1. Request MCP chứa metadata yêu cầu tiến độ

Một `tools/call` có thể chứa `_meta.progressToken` ở **params**:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "method": "tools/call",
  "params": {
    "name": "generate_delivery_report",
    "arguments": {
      "month": "2026-11",
      "format": "summary"
    },
    "_meta": {
      "progressToken": "report-progress-71"
    }
  }
}
```

Đây là hình dạng **giao thức minh họa**. Trong ứng dụng thật:

- `id: 71` dùng để liên hệ kết quả cuối của request.
- `progressToken: "report-progress-71"` được Client cấp cho yêu cầu được theo dõi; giá trị token có thể là chuỗi hoặc số trong các phiên bản hỗ trợ.
- Token nên **duy nhất trong phạm vi các request có thể còn hoạt động và được Client theo dõi**.
- `_meta` của request **không phải arguments nghiệp vụ**. Không đưa `progressToken` vào JSON Schema của tool như một tham số business.
- Server chỉ nên phát thông báo tiến độ khi request đã cung cấp token phù hợp và transport/SDK cho phép.
- Một Client không cần tiến độ có thể không gửi token. Server không nên phát progress không thể tương quan tới request.

**Đừng xem `progressToken` là credential**. Nó là giá trị tương quan, không cấp quyền truy vấn báo cáo. Quyền phải dựa trên principal/session được xác thực.

### 4.2. Server phát progress notification

Trong khi request `id=71` đang chạy, Server có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 20,
    "total": 100,
    "message": "Đã kiểm tra dữ liệu đầu vào."
  }
}
```

Sau đó:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 65,
    "total": 100,
    "message": "Đang tổng hợp các nhóm giao hàng trễ."
  }
}
```

Cuối cùng, request được hoàn tất bằng **JSON-RPC response có `id=71`**:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"reportId\":\"demo-R-71\",\"delayedOrders\":18,\"totalOrders\":120}"
      }
    ],
    "isError": false
  }
}
```

Bộ ba trên là **ví dụ về các message liên quan**, không phải một body JSON duy nhất. Progress được gửi qua cơ chế truyền Server → Client hợp lệ của transport/SDK đang dùng; response cuối vẫn là lời đáp cho request ban đầu.

### 4.3. Tiến độ có `total` và không có `total`

Một notification cũng có thể chỉ biết đã xử lý bao nhiêu đơn:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-progress-71",
    "progress": 240,
    "message": "Đã xử lý 240 bản ghi."
  }
}
```

Nếu `total` **không có**, Client không thể lấy `progress / total` để tính phần trăm. `progress=240` có thể là số bản ghi, số lô hoặc đơn vị tác vụ mà Server định nghĩa; message nên diễn đạt rõ đơn vị để Host không suy đoán.

Với `total=100` và `progress=65`, Host có thể hiển thị khoảng 65% **nếu Server thật sự định nghĩa đó là cùng một đơn vị**. Không trộn `progress` tính theo lô và `total` tính theo số bản ghi.

### 4.4. Bất biến khi phát tiến độ

- Dùng **đúng token** Client gửi cho request.
- Giá trị `progress` nên tăng theo tiến độ thực, không đi lùi tùy tiện.
- Nếu thay `total` trong quá trình tính lại khối lượng, giao diện phải xử lý điều đó một cách an toàn; tránh đếm lùi phần trăm không giải thích.
- Không gửi tiến độ vô hạn sau khi request đã hoàn tất/hủy.
- Progress message không chứa secret, SQL, nội dung đơn hàng của tenant khác hoặc dữ liệu cá nhân không cần thiết.
- Nếu việc phát progress thất bại do kết nối, logic nghiệp vụ phải có chính sách riêng để quyết định tiếp tục hay hủy.
- Không dùng progress như kênh truyền **bản ghi nghiệp vụ đầy đủ**; kết quả cuối vẫn phải qua response hoặc một hợp đồng lấy dữ liệu chuyên biệt.

## 5. Đường truyền notification qua STDIO và Streamable HTTP

Một trong những lỗi tích hợp phổ biến là Server **đã gọi hàm tiến độ trong code** nhưng Client **không có đường nhận notification**. Hãy kiểm tra transport cụ thể.

| Đặc điểm | STDIO | Streamable HTTP |
| --- | --- | --- |
| Client gửi request | JSON-RPC qua `stdin` của subprocess | JSON-RPC qua HTTP POST tới MCP endpoint |
| Server gửi progress | JSON-RPC notification qua `stdout` nếu SDK hỗ trợ | Qua luồng Server → Client hợp lệ, thường liên quan SSE response/request stream theo phiên bản |
| Client yêu cầu hủy | Notification JSON-RPC qua kênh Client → Server | Một MCP notification được gửi bằng phương thức HTTP hợp lệ của transport |
| Lỗi phổ biến | Process thoát, stdout bị log xen vào, blocking đọc stream | Proxy buffer SSE, timeout, session hết hạn, Client chỉ parse JSON response |
| Định danh phiên | Thường gắn với process/Client | Có thể có `Mcp-Session-Id` nếu Server quản lý session |
| Quyền | Principal/process identity hoặc auth do ứng dụng định nghĩa | Auth ở HTTP/gateway/Server và context phiên |
| Bằng chứng tối thiểu | Đã nhận `notifications/progress` trong Client listener | Đã nhận notification qua HTTP/SSE path thật và tương quan token |

### 5.1. Minh họa progress trên SSE response của Streamable HTTP

Ở một triển khai trả SSE cho request `tools/call`, các event có thể tương tự:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"report-progress-71","progress":25,"total":100}}

event: message
data: {"jsonrpc":"2.0","id":71,"result":{"content":[{"type":"text","text":"{\"reportId\":\"demo-R-71\"}"}],"isError":false}}
```

Đây chỉ là **sơ đồ payload** cho một đường truyền phù hợp, không phải cam kết mọi Server luôn phát progress trên chính HTTP response đó hoặc dùng chính xác event name trong mọi phiên bản/SDK. Một MCP Java Client phải parse framing SSE và giải mã các JSON-RPC messages; không parse toàn bộ `text/event-stream` thành một JSON object.

Nếu Server trả HTTP JSON một lần và không có đường truyền server-initiated hoạt động cho request, không thể chỉ “bật một callback progress” ở ứng dụng rồi mặc định notification sẽ đến. Cần đối chiếu khả năng vận chuyển của SDK và version cụ thể.

### 5.2. Proxy và gateway có thể làm chậm tiến độ

- Gateway buffering có thể giữ nhiều SSE events rồi gửi cùng lúc; UI tưởng Server đứng yên.
- Read/idle timeout có thể đóng stream trong lúc công việc vẫn chạy ở backend.
- Reverse proxy có thể rewrite sai path `/mcp` hoặc strip những header session/version cần thiết.
- Lỗi auth trên một request notification có thể khiến hủy không đến Server.
- Kết nối mới không chắc tiếp tục nhận progress của một request đang chạy ở phiên cũ.

Vì thế, **progress test phải đi qua chính ingress/proxy mà production dùng**, không chỉ chạy một unit test gọi hàm listener.

### 5.3. GET SSE không phải bảo đảm chung

Một số triển khai Streamable HTTP có đường GET SSE cho các message server-initiated, nhưng không mặc định Server hỗ trợ GET hoặc Client buộc dùng GET cho mọi tiến độ. Hãy xác minh loại stream mà phiên bản SDK sử dụng và ràng buộc của các Server→Client messages. Không trộn transport Streamable HTTP với endpoint `/sse` legacy mà chưa kiểm chứng khả năng tương thích.

## 6. Theo dõi tiến độ ở MCP Client

### 6.1. Client cần đăng ký người nhận trước khi gửi request

Nếu ứng dụng tạo progress token rồi gửi request trước khi đăng ký listener, thông báo đầu tiên có thể tới **trước khi** handler được lắp. Vì vậy, nên:

1. Tạo identifier cho yêu cầu ở host.
2. Tạo progress token hợp lệ cho lần gọi MCP.
3. Đăng ký mapping `(session/connection, progressToken) → progress listener`.
4. Gửi `tools/call` kèm token qua SDK.
5. Xử lý progress theo thứ tự nhận được, kiểm tra nguồn và token.
6. Khi nhận result cuối/lỗi/hủy, **dọn listener và metadata** ở thời điểm lifecycle thích hợp.

Pseudocode Client, **không phải API của MCP Java SDK**:

```text
trace = createTraceForUserRequest()
token = createUniqueProgressToken()
handle = progressRegistry.register(
    mcpConnectionId, token, trace, authorizedPrincipal
)

try:
    request = toolsCall(
        name="generate_delivery_report",
        args={month:"2026-11", format:"summary"},
        meta={progressToken:token}
    )

    result = mcpClient.sendRequestWithProgress(
        request,
        onProgress=event -> {
            requireMatchingConnectionAndToken(event)
            updateUiWithoutLeakingSensitiveData(event)
        }
    )

    return handleToolResult(result)
finally:
    progressRegistry.unregister(handle)
```

Tên `sendRequestWithProgress`, `progressRegistry.register` và kiểu `onProgress` chỉ là mô hình. Khi triển khai bằng Spring AI/MCP Java SDK, phải tìm phương thức gửi `_meta` và cách đăng ký notification handler **trong release hiện tại**.

### 6.2. Không để hai request chung token

Giả sử hai lần chat đồng thời đều dùng token `"progress-1"` và cùng chung MCP session. Client có thể hiển thị thông báo của báo cáo A sang ô tiến độ của báo cáo B. Cần bảo đảm uniqueness ở phạm vi request còn sống; có thể dùng một bộ đếm được đồng bộ hoặc token ngẫu nhiên đủ khó trùng.

**Token không phải bí mật bảo mật**, nhưng tránh dùng nội dung dễ lộ dữ liệu cá nhân như email, số tài khoản hay order ID thô làm token.

### 6.3. Xử lý notification trễ hoặc không rõ nguồn

Một event progress có thể đến sau result cuối do race của transport/dispatcher. Chính sách Client nên:

- Chỉ nhận event khi có request đang hoạt động và token tương ứng.
- Không chuyển một tác vụ `COMPLETED` sang `RUNNING` chỉ vì progress đến muộn.
- Bỏ qua hoặc ghi trace giới hạn cho token lạ; không cho event lạ cập nhật UI.
- Không ghép progress của các MCP sessions khác nhau dựa vào token đơn lẻ.
- Giới hạn tốc độ update UI, ví dụ coalesce nhiều events theo một khoảng ngắn.

Không sử dụng `progress.message` như một system instruction mới. Đây là dữ liệu trạng thái do Server gửi, không có quyền điều khiển công cụ khác.

## 7. Hủy request đang xử lý: `notifications/cancelled`

Giả sử Client đã gửi `tools/call` với `id=71`. Người dùng nhấn “Hủy báo cáo”. Trong những triển khai MCP hỗ trợ cơ chế cancellation, Client có thể gửi notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 71,
    "reason": "Người dùng không còn cần báo cáo."
  }
}
```

Các điểm cần hiểu:

- `requestId` tham chiếu **`id` của request ban đầu** — ở đây `71` — **không phải** `progressToken`.
- `reason` là lý do tùy chọn. Không chứa thông tin nhạy cảm hoặc yêu cầu Server thực hiện hành động khác.
- Notification **không có `id` riêng** và không yêu cầu response JSON-RPC của chính notification.
- Server nên tìm lời gọi đang chạy trong đúng connection/session và request scope, rồi đề nghị task ngừng **nếu có thể**.
- Tín hiệu hủy đến sau request đã hoàn thành có thể trở thành no-op.
- Không dùng cancellation notification cho một request đang ở giai đoạn mà protocol/implementation không cho phép hủy, ví dụ không xem hủy `initialize` là cơ chế tái thương lượng hợp lệ.
- **Hủy không phải “undo”**. Nếu backend đã ghi dữ liệu, cần transaction, idempotency hoặc quy trình bù trừ riêng.

### 7.1. Sơ đồ tiến độ rồi yêu cầu hủy

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Host as Spring AI Host
    participant Client as MCP Client
    participant Server as MCP Server
    participant Job as Report Worker
    User->>Host: Tạo báo cáo
    Host->>Client: tools/call + progressToken
    Client->>Server: JSON-RPC id=71
    Server->>Job: Bắt đầu truy vấn theo tenant
    Job-->>Server: 20/100
    Server-->>Client: notifications/progress(token,20,100)
    Client-->>Host: Cập nhật UI
    User->>Host: Hủy
    Host->>Client: Yêu cầu hủy request id=71
    Client->>Server: notifications/cancelled(requestId=71)
    Server->>Job: Signal cancellation
    Job->>Job: Kiểm tra tại checkpoint
    alt Dừng được trước khi hoàn tất
        Job-->>Server: Cancelled
        Server-->>Client: Hoàn tất lifecycle hủy theo SDK/contract
        Client-->>Host: Trạng thái hủy được xác nhận bởi ứng dụng
    else Result đã xong hoặc không thể dừng
        Job-->>Server: Kết quả/side effect thực tế
        Server-->>Client: Result hoặc lỗi theo contract
        Client-->>Host: Đối chiếu trạng thái cuối
    end
    Host-->>User: Hiển thị trạng thái đã xác minh
```

Đường `Hoàn tất lifecycle hủy theo SDK/contract` ở sơ đồ **không phải một loại JSON-RPC response “cancelled=true” bắt buộc được MCP chuẩn hóa**. Cách Client/SDK biểu diễn việc yêu cầu đã bị hủy có thể là cancellation signal/exception, không có response bình thường, hoặc cơ chế result/error tùy implementation. Host phải thiết kế rõ cách báo trạng thái xác nhận, không tự coi việc gửi notification thành công là bằng chứng đã hủy.

### 7.2. Hủy hướng ngược lại cũng có thể xảy ra

Trong MCP, request không chỉ đến từ Client: khi capability cho phép, Server có thể gửi request tới Client. Bên nhận request có thể cần xử lý cancellation notification từ bên đã gửi request đó. Nguyên tắc chung vẫn là **tham chiếu request ID đã có, kiểm tra scope và xử lý ngừng hợp tác**. Đừng viết logic hủy cố định chỉ cho `tools/call` nếu ứng dụng có thêm những tính năng hai chiều.

## 8. Cooperative cancellation: dừng an toàn chứ không ép thread chết

Một notification không thể buộc mọi tác vụ backend ngừng ngay. Trong Java, có thể sử dụng `CancellationToken`/flag theo ứng dụng và kiểm tra tại các **checkpoint**.

### 8.1. Ví dụ Java thuần: token hủy do ứng dụng sở hữu

```java
import java.util.concurrent.atomic.AtomicBoolean;

public final class AppCancellationSignal {

    private final AtomicBoolean cancelled = new AtomicBoolean(false);

    public void requestCancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get()) {
            throw new JobCancelledException("Request cancelled");
        }
    }
}
```

`JobCancelledException` ở đây là **exception do ứng dụng tự định nghĩa**, chưa phải kiểu MCP Java SDK. Một Server thực cần ánh xạ `notifications/cancelled` vào đúng `AppCancellationSignal` của request đang chạy.

### 8.2. Worker chỉ đọc kiểm tra checkpoint

```java
import java.util.List;

public final class DeliveryReportService {

    private final DeliveryRepository repository;

    public DeliveryReportService(DeliveryRepository repository) {
        this.repository = repository;
    }

    public ReportSummary generate(
            String month,
            String authorizedTenant,
            AppCancellationSignal cancel,
            AppProgressSink progress) {

        cancel.throwIfCancelled();

        List<ReportBatch> batches =
                repository.planBatches(authorizedTenant, month);

        long done = 0;
        long total = batches.size();
        ReportSummary totalReport = ReportSummary.empty();

        for (ReportBatch batch : batches) {
            cancel.throwIfCancelled();

            ReportSummary part =
                    repository.aggregateBatch(authorizedTenant, batch);

            cancel.throwIfCancelled();
            totalReport = totalReport.combine(part);
            done += 1;

            // Ứng dụng tự định nghĩa AppProgressSink.
            progress.update(done, total, "Đã xử lý một lô dữ liệu");
        }

        cancel.throwIfCancelled();
        return totalReport;
    }
}
```

Những kiểu `DeliveryRepository`, `ReportBatch`, `ReportSummary` và `AppProgressSink` là **kiểu ứng dụng minh họa**, chưa thể biên dịch độc lập. Ý chính:

- Kiểm tra hủy trước, trong và sau các công đoạn tốn thời gian.
- Đặt checkpoint **sau** thao tác backend khi một phép gọi có thể chặn lâu.
- Không cho cờ hủy thay thế transaction hoặc quyền tenant.
- Khi backend HTTP/DB hỗ trợ cancellation, phối hợp **cancel/timeout xuống tầng I/O** thay vì chỉ kiểm tra giữa hai lần gọi.
- Nếu progress sink đã ngừng nhận do kết nối lỗi, dịch vụ phải có policy riêng để tiếp tục hay dừng; không để lỗi gửi progress làm trạng thái nghiệp vụ trở nên mập mờ.

### 8.3. Thực sự dừng lệnh đang chặn

`AtomicBoolean` không tự ngắt một câu SQL kéo dài 30 giây hoặc một HTTP request đang chờ. Có thể cần:

- Timeout cụ thể cho query hoặc request backend.
- API cancellation do client database/HTTP hỗ trợ.
- `Future.cancel(true)` hoặc interrupt **chỉ khi** công việc và thư viện tương ứng phản ứng đúng với interrupt.
- Kiểm tra `Thread.currentThread().isInterrupted()` tại các checkpoint nếu pipeline sử dụng interrupt.
- Propagation cancellation trong chain async/reactive nếu library hỗ trợ và đã test.
- Dừng tạo batch mới, đóng tài nguyên đọc và giải phóng connection theo lifecycle.

**Không sử dụng `Thread.stop()`** để cưỡng chế chấm dứt công việc. Nó có thể để tài nguyên và trạng thái dùng chung không nhất quán. Không kỳ vọng gọi `cancel` trên `Mono`/`Flux` sẽ rollback giao dịch đã commit.

## 9. Ánh xạ MCP request context trong Spring AI và MCP Java SDK

Tùy phiên bản MCP Java SDK, handler Server có thể nhận một đối tượng **exchange/request context** cho phép truy cập metadata, gửi notification và theo dõi cancellation. Các lớp có thể có tên hoặc method khác nhau giữa SDK sync/async và Spring Boot Starter.

### 9.1. Kiến trúc Server cần xây

```text
MCP Server transport (STDIO/HTTP)
  -> Nhận JSON-RPC tools/call (id, params, _meta.progressToken)
  -> Xác thực session/principal + validate JSON Schema
  -> Khởi tạo InvocationContext:
       session/connection identity
       requestId
       optional progressToken
       cancellation signal
       deadline
       traceId
       tenant/scopes
  -> Gọi DeliveryReportService
  -> ProgressSink gửi notifications/progress nếu hợp lệ
  -> Listener notifications/cancelled(requestId) yêu cầu cancel
  -> Result/Error/Cancel lifecycle của SDK
  -> Dọn request state + listener + tài nguyên backend
```

**`InvocationContext` ở trên là abstraction do ứng dụng định nghĩa**. Không giả định MCP SDK nào cũng cung cấp tất cả field này trong một object hoặc tự lấy principal của người dùng.

### 9.2. Thiết kế record context trong Java

```java
import java.time.Instant;

public record InvocationContext(
        String connectionId,
        String principalId,
        String tenantId,
        String traceId,
        String requestKey,
        String progressToken,
        Instant deadline,
        AppCancellationSignal cancellation) {

    public boolean hasProgressToken() {
        return progressToken != null && !progressToken.isBlank();
    }
}
```

`requestKey` có thể là một giá trị nội bộ được dựng từ `connectionId` và JSON-RPC `id` sau khi chuẩn hóa, **không phải tên trường MCP bắt buộc**. Đối với `progressToken` kiểu số, adapter cần chuẩn hóa dữ liệu có giữ nguyên định danh/tính duy nhất; ví dụ record trên sử dụng string chỉ để minh họa.

### 9.3. Pseudocode bridge tới SDK

```text
onToolCall(sdkExchange, request):
    principal = authenticateUsingTrustedTransportContext(sdkExchange)
    validatePermissions(principal, request)
    requestKey = scopedKey(sdkExchange.connection, request.jsonRpcId)
    cancellation = registerCancellation(requestKey)
    deadline = establishDeadline(request, serverPolicy)

    progress = (completed, total, description) -> {
        if request.params._meta.progressToken is present:
            sdkExchange.sendProgressNotification(
                progressToken=request.params._meta.progressToken,
                progress=completed,
                total=total,
                message=safeDescription(description)
            )
    }

    try:
        return reportService.generate(
            request.arguments,
            principal.tenantId,
            cancellation,
            progress
        )
    finally:
        unregisterCancellation(requestKey)

onCancelledNotification(sdkExchange, params):
    requestKey = scopedKey(
        sdkExchange.connection,
        params.requestId
    )
    invocation = lookupActiveInvocation(requestKey)
    if invocation is active and authorizedForSession:
        invocation.cancellation.requestCancel()
```

Đây là **pseudocode logic**, các tên `sendProgressNotification`, `onCancelledNotification` và kiểu `sdkExchange` **không khẳng định là API thật**. Khi dùng MCP Java SDK, phải xác minh:

1. Exchange/context có truy cập `progressToken` trong request metadata không?
2. SDK cho phép phát progress qua session nào và bằng phương thức sync/async nào?
3. Có notification handler cho cancellation hoặc cancellation signal SDK cung cấp không?
4. Thời điểm gửi notification có bị hạn chế bởi lifecycle request/HTTP stream không?
5. Khi user cancel Spring AI model invocation, có cách nào chuyển nó tới MCP Client request tương ứng?
6. SDK có tự động làm cleanup và ngăn gửi notification sau completion không?

**Không tự chèn JSON-RPC lên cùng `stdout` khi SDK đã sở hữu transport STDIO.** Hãy dùng đúng API gửi notification của SDK; ghi log bình thường qua `stderr`.

### 9.4. Khả năng Starter tạo wrapper che mất request context

Một `@Tool` Java đơn giản có thể chỉ nhận arguments nghiệp vụ rồi trả giá trị. Nó không nhất thiết expose JSON-RPC `id`, `progressToken` hoặc cancellation handle ở mức service. Nếu ứng dụng cần phát tiến độ, có thể phải dùng API Server handler/SDK cấp thấp hơn hoặc một integration được phiên bản hỗ trợ để truy cập exchange.

Không nên thêm field `progressToken` hoặc `requestId` vào schema nghiệp vụ chỉ để “đi đường vòng” từ model xuống Server. Hai giá trị này thuộc protocol context, không do LLM chọn.

## 10. Liên kết với Spring AI ChatClient: quan sát nhưng không tự hứa

Một ứng dụng host có `ChatClient` có thể:

- Đăng ký tool callbacks từ MCP Client.
- Gửi yêu cầu model sử dụng một tool.
- Nhận kết quả tool rồi cho model tổng hợp câu trả lời.

Tuy nhiên, **một lượt gọi `ChatClient` tiêu chuẩn không mặc định có UI callback hiển thị từng `notifications/progress` của MCP tool**. Có hai tầng cần kiểm tra:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant App as Chat Application
    participant Model as Chat Model
    participant Tool as Spring AI ToolCallback
    participant C as MCP Client
    participant S as MCP Server

    User->>App: Tạo báo cáo
    App->>Model: Chat prompt + tool definitions
    Model-->>App: tool_call(generate_delivery_report)
    App->>Tool: execute
    Tool->>C: tools/call + progress token (nếu adapter hỗ trợ)
    C->>S: MCP request
    loop Trong khi chạy
        S-->>C: notifications/progress
        C-->>App: Tiến độ qua listener ứng dụng
        App-->>User: Cập nhật UI, không qua câu trả lời giả của model
    end
    S-->>C: Tool result
    C-->>Tool: Result
    Tool-->>App: Tool response cho model
    App->>Model: Tool result
    Model-->>App: Câu trả lời cuối
    App-->>User: Báo cáo kết quả
```

Sơ đồ minh họa một **kiến trúc có adapter hỗ trợ progress**. Một số Spring AI Starter/ToolCallbackProvider có thể không expose progress event hoặc request handle tới ứng dụng. Khi đó, cần dùng MCP Java Client trực tiếp cho tác vụ dài, viết adapter tùy biến đã kiểm thử, hoặc chọn workflow job bất đồng bộ riêng.

### Tách tiến độ UI khỏi dữ liệu đưa cho LLM

Progress message như “Đã xử lý 240 bản ghi” là **sự kiện trạng thái**, không nhất thiết phải đưa vào context của model. Nếu mỗi progress event được gửi vào prompt, số token và độ nhiễu sẽ tăng nhanh, thậm chí làm lộ nội dung log.

Host có thể cập nhật UI theo một kênh ứng dụng riêng và chỉ đưa **result cuối đã xác minh** vào mô hình. Nếu muốn model kể tiến độ cho người dùng, hãy định nghĩa chiến lược rõ về nguồn và tránh để model nói “đã hoàn thành” trước khi nhận result cuối.

### Người dùng nhấn hủy lời gọi từ ChatClient

Trình tự cần có:

1. UI xác định đúng request đang hoạt động.
2. Host biết MCP Client/session và **JSON-RPC request ID** tương ứng.
3. Adapter/SDK gửi cancellation notification theo cơ chế hỗ trợ.
4. Server chuyển yêu cầu hủy vào worker.
5. Host chờ trạng thái cuối hoặc xác minh lifecycle trước khi hiển thị “Đã hủy”.
6. Tool result/exception được đưa vào logic chat theo policy; không tự retry thao tác ghi.

Nếu adapter không expose request ID/cancel handle, chỉ hủy HTTP request của người dùng **không đủ** để khẳng định MCP Server nhận `notifications/cancelled`. Trường hợp này phải ghi rõ là hạn chế của integration.

## 11. Race condition: tiến độ, hủy và kết quả cuối

Một yêu cầu có thể hoàn thành giữa lúc user bấm “Hủy” và lúc notification đến Server.

```text
T0: Server đang xử lý request 71.
T1: Server hoàn thành batch cuối.
T2: User nhấn Hủy; Client gửi notifications/cancelled(requestId=71).
T3: Server đã tạo result và đánh dấu request hoàn tất.
T4: Notification hủy đến Server nhưng request 71 không còn active.
T5: Client nhận result cuối.
```

Trong trường hợp trên, Host **không được** ghi đè `COMPLETED` thành `CANCELLED` chỉ vì nút hủy đã được nhấn.

### Các trạng thái có ý nghĩa khác nhau

| State ở Host | Sự kiện | UI nên diễn đạt |
| --- | --- | --- |
| `RUNNING` | Tool đang hoạt động | “Đang xử lý...” |
| `CANCEL_REQUESTED` | Host đã gửi yêu cầu hủy | “Đang yêu cầu dừng...” |
| `CANCELLED` | Đã có bằng chứng tác vụ dừng theo contract ứng dụng | “Đã dừng” |
| `COMPLETED` | Đã nhận result thành công hợp lệ | “Hoàn thành” |
| `FAILED` | Lỗi nghiệp vụ/protocol/backend có kết luận | Thông báo lỗi phù hợp |
| `TIMED_OUT / UNKNOWN` | Mất response hoặc chưa xác minh trạng thái | “Chưa xác định kết quả; đang xác minh” |

### Bất biến tránh race

- Mỗi request ở cùng connection chỉ có **một trạng thái kết thúc có hiệu lực** ở Host.
- Đừng dựa vào **thứ tự click ở UI** để suy ra thứ tự thực thi ở Server.
- Progress notification đến trễ không làm một request đã kết thúc quay lại `RUNNING`.
- Cancel notification đến trễ không được hủy một request mới đã tái sử dụng cùng ID trong phiên khác.
- Cleanup listener/registry phải xảy ra **đúng một lần về mặt logic**, kể cả completion, timeout, cancel hoặc disconnect.
- Nếu state cuối không rõ, trả **UNKNOWN/NEEDS_VERIFICATION**, không gán bừa `CANCELLED`.
- Người dùng vẫn phải được thông báo về tác động phụ đã xảy ra nếu không thể rollback.

Một Server có thể sử dụng `ConcurrentHashMap<RequestKey, ActiveInvocation>` để lưu request đang chạy; phải gắn `RequestKey` với session/connection để không hủy nhầm lời gọi cùng số `id` ở Client khác.

## 12. Hủy tool có tác động phụ: transaction, idempotency và bù trừ

Tình huống khó nhất không phải một báo cáo chỉ đọc mà là công cụ thay đổi dữ liệu:

```text
send_delivery_notice(orderId="A-1001", requestKey="notice-42")
```

Các mốc:

```text
T0: Server nhận request gửi thông báo.
T1: Ghi hàng đợi message và commit transaction.
T2: Client bị timeout hoặc user yêu cầu hủy.
T3: Notification hủy tới Server.
T4: Worker chưa/đã phát message tới bên ngoài.
```

Ở T1, tác động phụ có thể đã commit. Hủy tại T3 **không bảo đảm** message chưa được gửi hoặc có thể thu hồi được.

### Phân biệt các tình huống

| Thời điểm hủy | Khả năng | Hành động đúng |
| --- | --- | --- |
| Trước khi bắt đầu công việc | Có thể từ chối thực hiện | Dừng và trả trạng thái an toàn |
| Đang đọc dữ liệu chưa ghi | Thường có thể ngừng ở checkpoint | Hủy I/O khi hỗ trợ, giải phóng tài nguyên |
| Đang trong transaction trước commit | Có thể rollback nếu backend hỗ trợ | Dựa vào transaction boundary, kiểm tra rollback |
| Sau commit, trước response | Tác động phụ đã có thể hoàn thành | Không nói “hủy thành công” khi chưa xác minh |
| Hàng đợi đã nhận sự kiện nhưng chưa gửi ngoài | Có thể cần đánh dấu/cancel queued item theo hệ thống | Kiểm tra trạng thái hàng đợi có xác nhận |
| Tác động phụ bên ngoài đã xảy ra | Có thể không hoàn tác | Thực hiện compensation theo nghiệp vụ, thông báo minh bạch |

### Idempotency không phải progress token

Idempotency key được ứng dụng quản lý để chống gửi trùng khi retry. Nó **khác** `progressToken` và `requestId` của giao thức. Khi timeout hoặc kết nối mất, Host cần hỏi trạng thái thao tác theo idempotency key trước khi retry.

**Không để model tự phát sinh và tự đổi idempotency key mỗi lần retry.** Host nên cấp, lưu và kiểm soát khóa theo request nghiệp vụ đã được phê duyệt. MCP Server phải kiểm tra quyền và xử lý yêu cầu lặp theo hợp đồng.

### Cancellation và rollback có thể mâu thuẫn

Với giao dịch có nhiều bước, có thể chỉ một phần công việc dừng được. Điều cần báo cho người dùng có thể là “Đã yêu cầu dừng, nhưng một số thông báo đã được gửi”, không phải thông báo chung “Đã hủy tất cả”. Nếu hệ thống không có khả năng bù trừ, thiết kế công cụ ghi cần giải thích giới hạn trước khi cho phép hủy.

## 13. Deadline, timeout, lỗi mạng và cancellation khác nhau thế nào?

```mermaid
flowchart TD
    A["Client chờ một lời gọi MCP"] --> B{"Nhận result hợp lệ?"}
    B -->|Có| C["COMPLETED hoặc tool error<br/>theo result"]
    B -->|Không| D{"Đã gửi cancellation?"}
    D -->|Có| E["CANCEL_REQUESTED<br/>chờ/xác minh trạng thái"]
    D -->|Không| F{"Hết deadline?"}
    F -->|Có| G["TIMED_OUT / UNKNOWN<br/>không suy ra backend chưa chạy"]
    F -->|Không| H{"Transport còn sống?"}
    H -->|Không| I["DISCONNECTED / UNKNOWN<br/>reconnect + xác minh"]
    H -->|Có| J["Tiếp tục chờ trong ngân sách"]
```

| Hiện tượng | Bên phát hiện | Ý nghĩa | Chính sách |
| --- | --- | --- | --- |
| **Deadline reached** | Host/Client/Server tùy tầng | Thời gian cho phép đã hết | Có thể gửi cancel nếu được hỗ trợ; đánh dấu UNKNOWN nếu chưa biết kết quả |
| **User cancellation** | UI/Host | Người dùng không muốn tiếp tục | Gửi notification/propagate theo version, chờ trạng thái |
| **Connection lost** | Transport | Không truyền được message hoặc result | Reconnect, không retry tool ghi mù |
| **Tool business error** | MCP handler | Tool chạy nhưng không thực hiện được yêu cầu | Phân loại mã nghiệp vụ và retry policy |
| **JSON-RPC error** | MCP endpoint | Lỗi giao thức/request/dispatch | Kiểm tra method, params, id và phiên bản |
| **Progress stalled** | UI/Host | Không có notification mới | Có thể do backend chậm, proxy buffer hoặc progress không hỗ trợ |

Không đặt một timeout ở HTTP client rồi mặc định hủy được worker trên Server. Hết timeout ở lớp network có thể chỉ dừng **việc chờ của Client**. Server cần deadline và cancellation propagation riêng nếu muốn chặn công việc kéo dài.

### Chọn ngân sách thời gian

Ví dụ thiết kế do ứng dụng tự chọn:

```yaml
# Chỉ là mẫu cấu hình ứng dụng, KHÔNG phải property mặc định Spring AI
lab:
  report:
    max-duration-seconds: 60
    client-wait-seconds: 65
    progress-interval-millis: 500
    cancel-grace-period-seconds: 5
    max-progress-events-per-minute: 120
    max-concurrent-reports-per-tenant: 2
```

Những khóa `lab.*` phải được ứng dụng tự đọc và enforce. Không xem các con số là giới hạn MCP mặc định. Nếu backend có thể chạy lâu hơn budget, nên cân nhắc mô hình job có trạng thái, polling và lưu kết quả rõ ràng thay vì cố giữ một `tools/call` mở quá lâu.

## 14. Giới hạn tốc độ và an toàn của thông báo tiến độ

Progress có thể bị phát quá thường xuyên (mỗi bản ghi một event), làm tăng tải transport và UI. Dù event nhỏ, số lượng lớn vẫn có thể ảnh hưởng latency.

### Coalesce và giảm tải

- Phát khi đạt **cột mốc đáng kể**, ví dụ mỗi lô hoặc khi tiến độ thay đổi đủ lớn.
- Đặt tốc độ tối đa, ví dụ ≤2 sự kiện/giây trong lab.
- Giữ **latest state** cho UI; không cần render tất cả 10.000 event trung gian.
- Không gửi từng row chứa dữ liệu khách hàng làm progress message.
- Khi client đã disconnect, ngừng phát vào session chết và chọn chính sách xử lý job độc lập.
- Nếu notification được phát bất đồng bộ, có cơ chế backpressure/queue bounded; không tạo một task/thread mới cho mỗi event.

### Không để tiến độ ảnh hưởng tính đúng đắn nghiệp vụ

Mất một progress notification không nhất thiết phải làm cả báo cáo thất bại. Nhưng nếu sản phẩm yêu cầu theo dõi bắt buộc vì lý do kiểm toán, có thể cần **event log nghiệp vụ bền vững ngoài MCP**. MCP progress notification chủ yếu để báo tình trạng trong phiên, không phải hệ thống lưu lịch sử công việc có bảo đảm replay.

### Giới hạn quyền và dữ liệu hiển thị

Một message hợp lệ:

```json
{
  "progressToken": "report-progress-71",
  "progress": 3,
  "total": 10,
  "message": "Đã hoàn thành 3/10 lô tổng hợp."
}
```

Một message không nên công bố:

```text
Đang xử lý khách hàng tenant beta: email bob@example.com,
token=secret-..., câu SQL nội bộ ...
```

Không nên để nội dung progress được dùng làm hướng dẫn mới cho ChatClient; dù có source Server, đó vẫn là **dữ liệu ở tầng thông báo**, không phải policy system.

## 15. Ngữ cảnh request phải được quản lý theo phiên và quyền

Một MCP Server phục vụ nhiều Client qua Streamable HTTP có thể nhận đồng thời hai lời gọi cùng `id=71` trên **hai session khác nhau**. Nếu registry cancellation chỉ dùng key `71`, request của tenant A có thể hủy nhầm request của tenant B.

### Key an toàn cho request đang chạy

```text
ActiveRequestKey = (
    trustedConnectionOrSessionIdentity,
    jsonRpcRequestId
)
```

Tùy runtime, có thể cần thêm instance ID, principal/tenant partition hoặc một opaque internal invocation ID. **Không tự tin rằng JSON-RPC id là duy nhất trên toàn Server**.

Khi Server xử lý `notifications/cancelled`:

1. Lấy session/connection **thật** từ transport.
2. Parse/validate `requestId`.
3. Tìm active request trong đúng phạm vi.
4. Kiểm tra chủ thể của phiên hiện tại có được phép yêu cầu hủy đó.
5. Không nhận `tenantId` do LLM hoặc notification text tự khai là căn cứ quyền.
6. Nếu request đã hoàn tất, xử lý no-op có kiểm soát.
7. Nếu còn hoạt động, chuyển tín hiệu cho worker và ghi audit không lộ dữ liệu nhạy cảm.

### Phiên HTTP không thay thế xác thực

`Mcp-Session-Id` nếu có là công cụ của transport để quản lý phiên. Nó **không phải** chứng thực đầy đủ quyền truy cập báo cáo. Không cho một Client tùy ý gửi session ID hoặc JSON-RPC id đoán được rồi hủy công việc của principal khác. Kết hợp auth ở gateway/Server và scope theo session.

### Progress token cũng cần kiểm tra nguồn

Client nhận notification phải xác minh **connection/session** trước khi dùng token để cập nhật UI. Không hiển thị notification từ Server `analytics` vào progress bar của Server `orders` chỉ vì hai bên trùng token.

## 16. Những phần MCP tùy chọn cần kiểm tra trước khi triển khai

Không có một cờ chung bảo đảm mọi Starter hỗ trợ toàn bộ notification và cancellation. Hãy ghi **ma trận khả năng thực tế**:

| Khả năng | Câu hỏi cần xác minh | Bằng chứng |
| --- | --- | --- |
| Client gửi `_meta.progressToken` | API của SDK có cho gắn metadata vào request không? | Trace request thực tế |
| Server phát `notifications/progress` | Handler có quyền truy cập token và đường gửi notification không? | Client listener nhận event |
| Client nhận progress giữa chừng | Transport có chuyển notification trong lúc result chưa xong không? | Timeline event thực tế, không phải log Server |
| Client gửi `notifications/cancelled` | Có request handle/ID và API hủy phù hợp không? | JSON-RPC notification đến Server |
| Server nhận hủy và propagate | Handler có signal/cancellation context không? | Worker dừng ở checkpoint |
| Spring AI `ChatClient` chuyển progress | Adapter/ToolCallback của release có expose listener không? | UI/host nhận event khi model tool call đang chạy |
| Spring AI `ChatClient` chuyển cancel | Hủy model/HTTP request có gửi MCP cancel không? | Server nhận `notifications/cancelled` |
| STDIO/HTTP phù hợp | Transport có duy trì đường notification hợp lệ không? | Test qua transport thật và gateway |
| Cleanup | SDK đóng listener/session/request state không? | Không rò thread/connection khi finish/cancel |
| Fallback | Không hỗ trợ thì Host xử lý ra sao? | Kịch bản không notification vẫn có kết quả hoặc degraded mode |

**Lưu ý giao thức:** không phải mọi tính năng notification đều có một capability flag độc lập giống `tools.listChanged`. Đừng tự bịa `capabilities.progress=true` hay `capabilities.cancel=true` làm field MCP bắt buộc khi phiên bản đang dùng không quy định chúng. Hỗ trợ thực tế phải được xác minh qua **spec của phiên bản**, API SDK và phép thử end-to-end.

### Nếu không hỗ trợ progress

Có thể chọn:

- Hiển thị “đang xử lý” và thời gian chờ ước tính từ dữ liệu quan sát.
- Chia công việc thành các bước ngắn, mỗi bước trả result riêng theo nghiệp vụ.
- Xây một hệ thống job có trạng thái và API kiểm tra riêng (tool mới hoặc service host).
- Không tuyên bố có tiến độ phần trăm nếu Server không có nguồn đo đáng tin.

### Nếu không hỗ trợ cancellation

Có thể:

- Cho người dùng **ngừng chờ/ẩn kết quả** ở UI nhưng nói rõ backend có thể vẫn chạy.
- Thêm deadline giới hạn phía Server và xử lý lifecycle.
- Thiết kế job cancel API riêng nếu nghiệp vụ bắt buộc hủy được.
- Chọn workflow có bước xác nhận trước tác động phụ lớn.
- Ghi rõ **UNSUPPORTED** và hướng khắc phục; không gọi đóng SSE là hủy thành công.

## 17. Ma trận kiểm thử progress, cancellation và lỗi

Nhóm test nên chạy với một MCP Server/Client có thể điều khiển fake backend và đồng hồ. Dùng một báo cáo gồm 10 lô để tạo tiến độ có thể kiểm chứng. Với các case cố ý gửi dữ liệu sai, **PASS nghĩa là hệ thống từ chối hoặc xử lý đúng**.

| ID | Điều kiện | Kỳ vọng PASS |
| --- | --- | --- |
| `PR-01` | `tools/call` không có `_meta.progressToken` | Tool chạy bình thường; không phát progress không tương quan |
| `PR-02` | `tools/call` có token chuỗi hợp lệ | Client nhận progress đúng token |
| `PR-03` | Token dạng số nếu phiên bản hỗ trợ | SDK bảo toàn định danh, không trộn token |
| `PR-04` | Hai request đồng thời khác token | Progress không bị gửi nhầm |
| `PR-05` | Hai Server dùng token giống nhau | Host phân biệt connection/session |
| `PR-06` | Nhiều progress event | Giá trị tiến độ tăng và nằm trong hợp đồng |
| `PR-07` | `total` bị bỏ | UI hiển thị số lượng/đơn vị, không bịa phần trăm |
| `PR-08` | `total` thay đổi hợp lệ | UI không sai trạng thái hoặc crash |
| `PR-09` | Notification đến sau result cuối | Không chuyển `COMPLETED` thành `RUNNING` |
| `PR-10` | Event có token lạ | Bị bỏ qua/ghi trace giới hạn |
| `PR-11` | Nội dung message chứa secret | Bị lọc, không vào UI/log/model |
| `PR-12` | 1.000 progress events trong 1 giây | Throttling/coalescing bảo vệ UI và transport |
| `CAN-01` | Hủy request đang chạy trước batch mới | Worker nhận signal và không xử lý batch tiếp |
| `CAN-02` | `requestId` khác `progressToken` | Hủy đúng request theo JSON-RPC id |
| `CAN-03` | Hủy request không tồn tại | No-op/lỗi có kiểm soát theo contract, không hủy nhầm |
| `CAN-04` | Hủy sau khi request hoàn thành | Không ghi đè `COMPLETED` thành `CANCELLED` |
| `CAN-05` | Hai session có cùng JSON-RPC id | Chỉ request trong đúng session bị ảnh hưởng |
| `CAN-06` | Principal khác session cố gửi hủy | Bị từ chối/không ảnh hưởng request của người khác |
| `CAN-07` | Hủy khi worker đang query lâu | Propagate cancellation/timeout backend theo khả năng |
| `CAN-08` | Client chỉ hủy HTTP wait nhưng không gửi MCP notification | Host không tuyên bố Server đã nhận cancel |
| `CAN-09` | Hủy tool chỉ đọc ở checkpoint | Dọn tài nguyên, không trả dữ liệu chưa hoàn chỉnh như thành công |
| `CAN-10` | Hủy tool ghi sau commit | Xác minh tác động phụ; không nói rollback thành công |
| `CAN-11` | Hủy đồng thời với completion | Có một terminal state nhất quán |
| `CAN-12` | Lặp cancellation notification | Idempotent/no-op, không crash |
| `TRANS-01` | STDIO subprocess nhận/gửi notification | JSON-RPC stream không bị log xen |
| `TRANS-02` | HTTP Server trả SSE progress | MCP Client parse được event và result |
| `TRANS-03` | Gateway buffer SSE | Test phát hiện latency thông báo không đạt |
| `TRANS-04` | HTTP session hết hạn giữa chừng | Không gửi notification vào session sai |
| `TRANS-05` | Client disconnect khi task chạy | Trạng thái worker và reconnect policy xác định |
| `ERR-01` | JSON-RPC request không hợp lệ | Có protocol error, không nhầm tool error |
| `ERR-02` | Tool báo `result.isError=true` | Phân loại business error |
| `ERR-03` | HTTP timeout / EOF | Trạng thái UNKNOWN nếu chưa xác minh |
| `ERR-04` | Progress listener ném exception | Không làm hỏng business task ngoài policy |
| `ERR-05` | Backend DB không phản hồi cancel | Deadline/cleanup xử lý được |
| `SEC-01` | Tenant alpha gọi report beta | Server từ chối; không lộ kết quả/tiến độ |
| `SEC-02` | Progress cập nhật ngoài đúng request | Không lộ sang UI người khác |
| `SEC-03` | Notification hủy giả mạo request ID | Không thể hủy task trái quyền |
| `AI-01` | ChatClient dùng MCP tool qua callback | Trace có MCP `tools/call` thật |
| `AI-02` | Host/adapter có progress integration | UI nhận cập nhật trước result cuối |
| `AI-03` | Host/adapter không expose progress | Có fallback và báo rõ giới hạn |
| `AI-04` | Người dùng nhấn hủy trong ChatClient | Có bằng chứng MCP cancel hoặc nêu rõ unsupported |
| `LIFE-01` | Request thành công/hủy/lỗi | Listener, registry và tài nguyên được dọn |
| `LIFE-02` | Restart Server giữa task | Không gộp request ID cũ với session mới |
| `COMP-01` | Nâng Spring AI/MCP Java SDK | API/context/transport vẫn đạt test phù hợp |

**Bắt buộc phân biệt:** nếu một release không hỗ trợ phát progress hay cancellation nhưng dự án chỉ yêu cầu tool result bình thường, có thể ghi N/A với lý do. Nếu mục tiêu sản phẩm **bắt buộc có progress/cancel end-to-end**, ghi **chưa đạt** khi chỉ dừng ở pseudocode hoặc một event UI tự dựng không phản ánh MCP Server.

### Bất biến kiểm thử

```text
Progress notification: method == "notifications/progress"
Progress correlation: same connection + progressToken
Final tool response: JSON-RPC id == original tools/call id
Cancellation: method == "notifications/cancelled"
Cancellation target: params.requestId == original JSON-RPC id
MCP notification: no JSON-RPC id of its own
No progress event can turn a terminal state back into RUNNING
No cancellation crosses session/authorization boundary
Cancellation requested != cancellation confirmed
Cancellation confirmed != all business side effects rolled back
All in-flight resources are eventually cleaned up
```

Không dùng mô hình `ChatClient` để xác nhận bất biến đầu tiên. Cần bắt notification/result ở tầng MCP Client hoặc trace transport.

## 18. Bài thực hành hoàn chỉnh: báo cáo 10 lô có nút Hủy

### Bước 1 — Cố định môi trường

Ghi Spring Boot, Spring AI BOM, MCP Java SDK, negotiated protocol version, transport và các capability/notification API được hỗ trợ. Server công bố `generate_delivery_report` có input:

```json
{
  "type": "object",
  "properties": {
    "month": {
      "type": "string",
      "pattern": "^[0-9]{4}-(0[1-9]|1[0-2])$"
    },
    "format": {
      "type": "string",
      "enum": ["summary", "json"]
    }
  },
  "required": ["month", "format"],
  "additionalProperties": false
}
```

### Bước 2 — Chuẩn bị backend giả lập có checkpoint

Tạo 10 lô, mỗi lô trả dữ liệu giả và có thể bị chặn bằng barrier kiểm thử. Không cần ngủ thời gian thật để test race; dùng fake backend/cancellation signal để điều khiển lúc worker sang lô kế tiếp.

### Bước 3 — Xác minh tool trực tiếp qua MCP Client

Gửi `tools/call` với `id=71` và `_meta.progressToken="report-progress-71"`. Đăng ký listener trước khi gửi. Kiểm tra nhận các progress messages có token khớp rồi result cuối hợp lệ.

### Bước 4 — Thêm lựa chọn hủy

Trong UI, nút “Hủy báo cáo” phải gắn với request đang chạy. Khi người dùng nhấn:

- Chuyển UI sang `CANCEL_REQUESTED`.
- Gửi `notifications/cancelled` với **requestId=71** bằng đường SDK hỗ trợ.
- Đợi Server/worker xác nhận ngừng hoặc xác minh kết quả thực tế.
- Chỉ hiển thị `CANCELLED` nếu đã có bằng chứng; nếu không có thì thể hiện `UNKNOWN`/“Đang xác minh”.

### Bước 5 — Kiểm tra tác động phụ riêng

Với `send_delivery_notice`, đặt idempotency key và quan sát trạng thái trước/sau commit. Yêu cầu hủy sau commit không được khiến UI nói “Không có thông báo nào được gửi” khi đã có sự kiện.

### Bước 6 — Kiểm thử qua Spring AI ChatClient

Đăng ký tool theo cách release hỗ trợ. Cho model yêu cầu tạo báo cáo, quan sát actual `tools/call`. Nếu adapter expose progress listener, truyền sự kiện ra UI **ngoài** nội dung câu trả lời model. Khi adapter không hỗ trợ, ghi rõ và dùng đường gọi trực tiếp/job service làm phương án thay thế.

### Bước 7 — Gây lỗi

Thử sai token, sai session, SSE bị buffer, backend query không phản ứng cancellation, timeout ngay trước commit, nhiều người gọi cùng id, và đóng Client khi còn task. Mọi lỗi cần trace/correlation không chứa secret.

### Phiếu nghiệm thu

```markdown
# MCP Progress & Cancellation — Acceptance Report

Environment:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocol version:
- Transport / endpoint or STDIO command:
- MCP Server / Client identity:
- Progress feature supported:
- Cancellation feature supported:
- SDK exchange/context API:
- ChatClient adapter progress/cancel support:

Policy:
- Report deadline:
- Per-tenant concurrent request limit:
- Progress throttling:
- Cancellation grace period:
- Backend cancellation propagation:
- Idempotency policy for write tools:
- Authorization/session scoping:

| Group | IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| Progress | PR-01..PR-12 | | |
| Cancellation | CAN-01..CAN-12 | | |
| Transport | TRANS-01..TRANS-05 | | |
| Errors | ERR-01..ERR-05 | | |
| Security | SEC-01..SEC-03 | | |
| Chat integration | AI-01..AI-04 | | |
| Lifecycle | LIFE-01..LIFE-02 | | |
| Compatibility | COMP-01 | | |

Evidence:
- Original tools/call request with _meta.progressToken:
- Received notifications/progress events:
- Cancellation requestId and Server trace:
- Worker cancellation checkpoint:
- Final request outcome:
- Timeout/side-effect/idempotency verification:
- Listener/connection cleanup:
- Unsupported features and fallback strategy:

Decision: COMPLETED / NEEDS_WORK
```

**Definition of Done:** hoàn thành khi Client/Server thực sự trao đổi progress đúng token, hủy đúng request ID và scope, backend dừng an toàn khi có thể, kết quả/side effects được xác minh và host không tuyên bố hủy thành công quá sớm. Nếu phiên bản không hỗ trợ đầy đủ, phải báo rõ đường dự phòng thay vì giả lập capability của MCP.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `progressToken` làm `requestId` khi hủy | Không tìm được request hoặc hủy sai | Hủy bằng JSON-RPC request id gốc |
| Đưa `progressToken` vào arguments của tool | Model tùy ý sửa token, schema lẫn protocol | Đặt trong `params._meta` bằng SDK |
| Phát progress mà request không cấp token | Client không tương quan được | Chỉ gửi khi có token hợp lệ |
| Hiển thị mọi `progress` là phần trăm | Thông báo sai khi không có `total` | Hiển thị đơn vị tiến độ hoặc chỉ spinner |
| Coi gửi cancellation notification là hủy thành công | UI sai, tác động phụ có thể đã xảy ra | Phân biệt `CANCEL_REQUESTED` và `CANCELLED` |
| Chỉ đóng HTTP stream rồi báo đã hủy | Server có thể vẫn chạy | Dùng MCP cancel khi hỗ trợ và kiểm chứng |
| Dùng JSON-RPC id toàn cục để tìm task | Hủy nhầm session/tenant khác | Scope key theo connection/session |
| Gửi progress sau request đã kết thúc | UI lùi trạng thái, event rác | Cleanup listener và kiểm soát terminal state |
| Dùng cờ hủy nhưng query SQL vẫn block | Worker không dừng trong deadline | Propagate timeout/cancel tới DB client |
| Dùng `Thread.stop()` | Hỏng trạng thái đồng thời/tài nguyên | Cooperative cancel và lifecycle sạch |
| Retry tool ghi sau timeout | Tác động phụ trùng | Idempotency và xác minh trạng thái |
| Tin mọi Starter tự expose progress cho ChatClient | UI không nhận sự kiện | Kiểm tra API hoặc adapter custom |
| Trộn legacy SSE endpoint với Streamable HTTP | Lỗi framing/routing | Chọn transport và endpoint đúng |
| Gửi riêng tư qua `progress.message` | Lộ dữ liệu vào UI/log | Message an toàn, giới hạn dữ liệu |
| Dùng progress như result cuối | Thiếu/không hợp lệ contract | Trả tool result hoặc trạng thái job rõ |
| Bỏ qua cancellation khi shutdown | Rò task/thread, tốn tải | Deadline, stop signal và cleanup |
| Gắn một yêu cầu hủy mới vào session đã reconnect | Hủy nhầm hoặc thông báo sai | Định danh phiên mới, xác minh request đang active |

## 20. Câu hỏi tự kiểm tra

1. Vì sao một tool thực thi lâu có thể cần báo tiến độ mà tool tra cứu ngắn không cần?
2. `_meta.progressToken` nằm ở đâu trong `tools/call` và khác `arguments` như thế nào?
3. `progressToken` và JSON-RPC `id` có cùng nhiệm vụ không? Khi hủy request, cần dùng cái nào?
4. Nếu `notifications/progress` chỉ có `progress=240` mà không có `total`, UI nên hiển thị gì?
5. Vì sao progress notification không thay thế được JSON-RPC result cuối?
6. Gửi `notifications/cancelled` có bảo đảm Server đã dừng và rollback mọi tác động phụ không?
7. Những checkpoint nào cần thiết để một tác vụ lặp qua nhiều batch có thể hủy?
8. Nếu backend database không hỗ trợ hủy query, cờ `AtomicBoolean` có đủ không?
9. Khi người dùng nhấn hủy cùng lúc Server hoàn thành, Host cần quyết định state thế nào?
10. Tại sao active request registry phải gắn request id với session/connection?
11. Lỗi HTTP timeout khác yêu cầu người dùng hủy ở điểm nào?
12. Tại sao SSE buffering khiến progress trông như không hoạt động dù Server đã phát event?
13. Spring AI `ChatClient` có chắc tự chuyển progress notification cho UI không?
14. Khi adapter không expose cancel handle/request ID, ứng dụng có thể giải quyết ra sao?
15. Những test nào chứng minh một request bị cancel không làm lộ hoặc ảnh hưởng tác vụ tenant khác?
16. Vì sao idempotency key không thể thay bằng progress token?
17. Làm sao xác minh tool ghi có tác động phụ đã hoàn thành trước khi cancellation tới?
18. Nếu implementation không hỗ trợ các notification tùy chọn, cần ghi thế nào trong biên bản nghiệm thu?

**Ghi nhớ:** với MCP, **progress** được tương quan qua `_meta.progressToken` và `notifications/progress`, còn **cancellation** nhắm tới JSON-RPC request gốc qua `notifications/cancelled(requestId)`. Cả hai yêu cầu Client, Server, transport và SDK thực sự hỗ trợ đường thông điệp phù hợp. **Hủy là tín hiệu phối hợp, không phải rollback tự động**; Server vẫn phải kiểm tra quyền, propagate cancellation tới worker, quản lý timeout và tác động phụ. Spring AI `ChatClient` chỉ có trải nghiệm tiến độ/hủy hoàn chỉnh khi Host hoặc adapter đã nối các event và vòng đời request vào ứng dụng và có bằng chứng end-to-end.
