# Phối hợp timeout của mô hình, client, server và dịch vụ phía sau

## 1. Bài toán: một câu hỏi nhưng có nhiều đồng hồ đếm ngược

Trong module **SPRING_AI_MCP**, Spring AI cho phép ứng dụng AI truy cập **tools**, **resources** và **prompts** bằng **Model Context Protocol (MCP)**. Khi tích hợp MCP Client vào Spring AI `ChatClient`, một yêu cầu của người dùng có thể đi qua model, Host, MCP transport, MCP Server và các dịch vụ phía sau. **Timeout của một tầng không đồng nghĩa toàn bộ workflow đã kết thúc**.

Giả sử khách hàng hỏi:

> “Kiểm tra đơn DH-2048 và ước tính phí giao hàng.”

Một luồng xử lý thường gồm:

1. Host nhận yêu cầu và gửi vào `ChatClient`.
2. Model đề xuất `shipping.quote(orderId="DH-2048")`.
3. Spring AI `ToolCallback` gọi MCP Client; MCP Client gửi `tools/call`.
4. MCP Server xác thực, lấy thông tin đơn từ Orders Service.
5. MCP Server gọi Shipping API để tính phí.
6. MCP Server trả `CallToolResult`; Host chuyển kết quả trở lại model.
7. Model tạo câu trả lời cuối, Host trả cho người dùng.

Nếu mỗi nhóm tự đặt timeout **30 giây**, tổng có thể vượt xa 30 giây: model gọi một lượt, MCP tool gọi một lượt và model lại gọi lượt nữa. Nếu MCP Client bỏ chờ sau 10 giây nhưng Server cho phép backend xử lý 60 giây, Server có thể vẫn giữ thread/connection hoặc hoàn tất hành động sau khi Host báo lỗi.

Những rủi ro cần ngăn:

- **Lỗi trải nghiệm:** người dùng đợi quá SLA dù không một bước riêng nào vượt timeout.
- **Tốn tài nguyên:** Server tiếp tục xử lý tác vụ đã hết giá trị, queue và connection pool bị chiếm.
- **Lỗi điều phối:** timeout model bị hiểu nhầm thành lỗi MCP hoặc ngược lại.
- **Tác dụng phụ trùng:** Client retry `orders.cancel` hoặc `payments.refund` trong khi lần trước đã commit.
- **Rò dữ liệu giữa phiên:** một phản hồi tool đến muộn bị gắn nhầm với yêu cầu hoặc tenant khác.
- **Lỗi khó quan sát:** mọi exception được ghi chung là “tool timeout”, không tìm ra điểm nghẽn.

Bài thuộc chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ**. Sau bài học, bạn cần biết phân bổ **deadline tổng**, đặt timeout có chủ đích cho model, MCP Client, Server và backend, xử lý cancellation/retry, phân loại lỗi và kiểm thử các tình huống chậm hoặc đứt kết nối.

**Nguyên tắc:** không có kết quả đúng hạn **không chứng minh** thao tác phía sau chưa diễn ra.

## 2. Phân biệt timeout, deadline, cancellation và retry

| Thuật ngữ | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Timeout** | Thời lượng tối đa một thao tác được chờ theo cấu hình. | Hết timeout không chứng minh bên kia đã dừng. |
| **Deadline** | Mốc thời gian cuối toàn bộ hoặc một phần workflow cần hoàn tất. | Deadline của Host không tự được truyền đến Server. |
| **Cancellation** | Tín hiệu đề nghị dừng request/công việc. | Không đảm bảo rollback giao dịch đã commit. |
| **Retry** | Thực hiện một lần thử mới sau lỗi theo chính sách. | Không mặc nhiên an toàn với tool ghi. |
| **Idempotency** | Cùng một yêu cầu nghiệp vụ lặp lại có thể được xử lý không tạo tác dụng phụ trùng, theo hợp đồng backend. | JSON-RPC `id` không tự là idempotency key. |
| **Backoff** | Khoảng dừng trước retry để tránh dồn tải. | Backoff phải nằm trong ngân sách tổng, không phải thời gian miễn phí. |

### 2.1. Timeout tương đối và deadline tổng

Nếu Host bắt đầu yêu cầu lúc `t0` với ngân sách 30 giây, deadline là `t0 + 30s`. Sau 7 giây model phân tích và 1 giây xác thực/điều phối, chỉ còn khoảng 22 giây; không được tiếp tục cấp 30 giây cho MCP Client rồi thêm 30 giây cho model cuối.

Một công việc con được cấp thời gian theo nguyên tắc:

```text
childBudget = min(configuredChildMaximum,
                  remainingParentDeadline - reservedOverhead)
```

Nếu `childBudget <= 0`, ứng dụng nên dừng có kiểm soát hoặc chọn fallback được phép; không bắt đầu công việc chắc chắn không kịp.

### 2.2. Connect timeout, read timeout và overall deadline

Với HTTP, cần phân biệt:

- **Connect timeout:** kết nối TCP/TLS phải được thiết lập trong giới hạn.
- **Pool acquire timeout:** chờ có connection rảnh trong pool.
- **Response/read/idle timeout:** phụ thuộc thư viện; có thể đo khoảng không nhận byte, không phải toàn bộ thời gian request.
- **Overall request deadline:** giới hạn tổng thời gian từ khi bắt đầu cho tới khi trả kết quả.
- **Per-attempt timeout:** một lần gọi khi có retry.

Một stream nhận dữ liệu đều đặn có thể **không vi phạm idle timeout**, nhưng vẫn vượt deadline toàn bộ. Vì vậy không được coi một property `responseTimeout` của HTTP client là bảo đảm trần thời gian cho mọi dạng request.

## 3. Luồng thời gian của Spring AI ChatClient và MCP

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / ChatClient
    participant M as Model provider
    participant C as MCP Client
    participant S as MCP Server
    participant D as Downstream service
    U->>H: Yêu cầu báo giá
    Note over H,D: Host bắt đầu overall deadline
    H->>M: Lượt model 1
    M-->>H: Đề xuất shipping.quote
    H->>H: Recheck auth + remaining time
    H->>C: ToolCallback
    C->>S: tools/call
    S->>D: Orders/Shipping API
    D-->>S: Giá hoặc lỗi
    S-->>C: CallToolResult
    C-->>H: Tool result
    H->>M: Lượt model 2 với tool result
    M-->>H: Câu trả lời
    H-->>U: Kết quả đã xác minh
```

Các tầng cần được quản lý riêng:

| Tầng | Công việc | Đặt giới hạn ở đâu? | Khi quá hạn |
| --- | --- | --- | --- |
| **Host tổng** | Toàn bộ request/hội thoại. | Controller/orchestrator/API gateway. | Kết thúc workflow; ngăn tác vụ mới, thử dừng việc đang chạy. |
| **Model** | Tool selection, tổng hợp câu trả lời, streaming. | Model client/provider và Host. | Báo provider/model timeout; không tự phát lại tool ghi. |
| **MCP Client** | `initialize`, `tools/list`, `tools/call`. | MCP SDK, transport, Host gateway. | Dừng chờ, cleanup pending call và cancellation theo SDK. |
| **MCP Server** | Handler của tool, chuẩn hóa kết quả, kiểm tra quyền. | Server service layer, request context. | Dừng có kiểm soát, giải phóng tài nguyên, trả lỗi nếu còn đường phản hồi. |
| **Downstream** | HTTP/gRPC/database/queue. | Backend client, service policy. | Trả trạng thái lỗi/không rõ và kiểm tra side effect. |
| **Hạ tầng** | Reverse proxy, container, connection pool. | Nền tảng triển khai. | Có thể cắt stream/connection độc lập với deadline nghiệp vụ. |

`ChatClient` và **MCP Client** không phải cùng một đối tượng. `ChatClient` trao đổi với model, còn MCP Client trao đổi với MCP Server; chúng có thể có **cấu hình timeout khác nhau** và thường chịu trách nhiệm của các thư viện khác nhau.

## 4. Thiết kế deadline end-to-end trước khi chọn các timeout con

Một chiến lược thực dụng:

1. **Xác định SLA người dùng:** ví dụ cần kết thúc yêu cầu tương tác trong 30 giây, kể cả câu trả lời lỗi.
2. **Liệt kê các bước:** model đầu, xác thực, tool calls, model cuối, network và chuyển đổi output.
3. **Dự phòng thời gian:** serialization, queue, logging, proxy, thời gian mô hình trả lời cuối.
4. **Tính ngân sách còn lại trước mỗi bước:** không cấp lại full timeout sau từng lời gọi.
5. **Cấp deadline con nhỏ hơn deadline cha:** tránh downstream chậm hơn khoảng Host chờ Server.
6. **Có nhánh hết ngân sách:** từ chối bắt đầu tool, dùng cache đã xác minh nếu được phép, hoặc báo chưa thể xác nhận.
7. **Quan sát mọi bước:** request ID, trace, elapsed, remaining, loại lỗi, số lần thử và hiệu lực tác dụng phụ.

```mermaid
flowchart TD
    A[Host tạo overall deadline] --> B[Model chọn công cụ]
    B --> C[Đo thời gian đã dùng]
    C --> D{Còn đủ budget cho tool + model cuối?}
    D -->|Không| X[Trả thiếu thời gian hoặc fallback an toàn]
    D -->|Có| E[Giới hạn MCP Client tools/call]
    E --> F[Server giới hạn handler]
    F --> G[Downstream dùng deadline còn ngắn hơn]
    G --> H{Có kết quả hợp lệ?}
    H -->|Có| I[Model cuối với remaining budget]
    H -->|Không| J[Phân loại lỗi + cancellation/reconcile]
    I --> K[Trả kết quả]
    J --> K
```

**Lưu ý:** nhiều công cụ có thể chạy nối tiếp hoặc song song. Với chuỗi nối tiếp, thời gian tiêu thụ được cộng dồn. Với các lời gọi song song, elapsed gần thời gian nhánh chậm nhất cộng overhead, nhưng tất cả vẫn chia sẻ **deadline tổng** và hạn mức concurrency.

## 5. Ví dụ ngân sách 30 giây với một tool

Một workflow giả định:

| Giai đoạn | Ngân sách tối đa | Chức năng |
| --- | ---: | --- |
| Model lượt 1 | 7 giây | Đề xuất tên tool và arguments. |
| Tool phase toàn bộ | 12 giây | Routing, MCP Client, MCP Server, downstream. |
| Model lượt 2 | 7 giây | Diễn đạt câu trả lời từ kết quả đã có. |
| Dự phòng | 4 giây | Auth/queue/transport/serialize. |
| **Tổng** | **30 giây** | Ngưỡng nghiệp vụ minh họa, không phải mặc định SDK. |

Bên trong **12 giây tool phase**, một phân tầng có thể là:

```text
MCP Client hard timeout:        12 s
MCP Server execution deadline:  10 s
Downstream total timeout:        8 s
Thời gian Server còn lại:       ~2 s
Thời gian network/Host còn lại: ~2 s
```

Các giới hạn này **lồng nhau**; không cộng 12 + 10 + 8 thành 30 giây.

Nếu model lượt đầu mất 11 giây thay vì 7, Host phải tính lại. Với 19 giây còn lại và quyết định dự trữ 7 giây cho model cuối cùng 2 giây cho overhead, tool chỉ được phép dùng **tối đa 10 giây**, không được dùng 12 giây chỉ vì đó là property cấu hình.

Nếu model đã mất gần hết ngân sách, Host nên **dừng sớm** khi không còn đủ thời gian thực tế. Không bịa dữ liệu từ tool để “đáp ứng SLA”.

### 5.1. Quan hệ timeout con và lớp cha

Có thể áp dụng nguyên tắc thiết kế:

```text
backendDeadline < serverExecutionDeadline
serverExecutionDeadline < clientToolsCallDeadline
clientToolsCallDeadline <= remainingHostBudgetForTool
```

Ký hiệu trên thể hiện **mục tiêu thông thường**, không phải luật giao thức MCP bắt buộc. Với Server có reverse request (elicitation/sampling), mạng chậm hoặc tác vụ đặc biệt, cần phân bổ riêng cho các bước ấy. Nếu không thể trả lỗi có cấu trúc trước khi Client timeout, Host phải xử lý tình huống không có response.

## 6. Timeout của model: nhiều lượt, streaming và tool execution

### 6.1. Model có thể được gọi nhiều lần trong một yêu cầu

Với Spring AI `ChatClient`, model có thể:

1. Trả lời trực tiếp mà không gọi tool.
2. Đề xuất một hoặc nhiều tools.
3. Nhận kết quả tool và lại đề xuất tools khác.
4. Tổng hợp câu trả lời cuối sau nhiều vòng.

Nếu mỗi lượt model có timeout 30 giây và không giới hạn vòng lặp, cả workflow có thể kéo dài nhiều phút.

Host cần **overall deadline**, **số lượt model tối đa**, **tổng số tool calls tối đa**, và nếu có retry thì tổng retry budget cũng phải nằm trong deadline.

### 6.2. Streaming không xóa deadline tổng

Với streaming, cần xác định:

- Thời gian chờ kết nối provider.
- Thời gian chờ token/dữ liệu đầu tiên.
- Khoảng chờ tối đa giữa các frame/token nếu SDK có idle timeout.
- Deadline cứng cho toàn lượt model.
- Deadline cứng cho toàn hội thoại ở Host.

Model có thể trả token đều đặn, không vi phạm idle timeout nhưng vẫn vượt tổng SLA. Ngược lại, model có thể im lặng quá lâu ở khâu khởi tạo và bị reverse proxy cắt stream khi Host còn budget.

### 6.3. Timeout trước và sau tool có hậu quả khác nhau

| Vị trí timeout | Điều đã biết | Điều tuyệt đối không được khẳng định |
| --- | --- | --- |
| Model lượt đầu timeout trước khi tool call được phát. | Không có đề xuất tool hợp lệ trong thời hạn. | Không tự nói backend đã được tra cứu. |
| Model lượt cuối timeout sau tool chỉ đọc thành công. | Backend đã trả dữ liệu, nhưng model chưa diễn đạt. | Không nói tool bị lỗi nếu trace cho thấy tool thành công. |
| Model lượt cuối timeout sau tool ghi đã commit. | Tool có thể đã thay đổi trạng thái. | **Không tự gọi lại tool ghi** chỉ để có câu trả lời. |
| Model đề xuất thêm tool khi deadline đã gần hết. | Workflow không còn đủ ngân sách theo policy. | Không cấp mới toàn bộ timeout như một request độc lập. |

Với giao dịch quan trọng, Host có thể hiển thị **kết quả structured của backend** ngay cả khi model tóm tắt thất bại, nếu đã xác minh quyền và trạng thái.

## 7. Timeout của MCP Client: handshake, khám phá và tool calls

MCP Client cần các hạn mức khác nhau cho các nhóm tác vụ:

| Nhóm | Phương thức/tác vụ | Khuyến nghị |
| --- | --- | --- |
| Khởi tạo | Spawn STDIO hoặc mở HTTP transport, `initialize`, `notifications/initialized`. | Giới hạn startup/handshake riêng; thất bại thì không đánh dấu READY. |
| Khám phá | `tools/list`, `resources/list`, `prompts/list` và phân trang. | Có deadline tổng cho cả vòng duyệt, không cấp lại full timeout trên từng trang. |
| Thực thi | `tools/call`. | Budget theo rủi ro tool và deadline còn lại. |
| Quản lý phiên | Reconnect, session renewal, shutdown. | Giới hạn dọn tài nguyên; không replay hành động ghi chưa rõ kết quả. |

Ví dụ một request `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "shipping.quote",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

`id` là **ID JSON-RPC ghép request–response**, không phải thời điểm deadline hay idempotency key. Nếu Client đã timeout và response `id=41` đến muộn, SDK phải xử lý đúng pending-request lifecycle; Host không được gắn kết quả đó vào một yêu cầu mới khác.

### 7.1. Client dừng chờ không có nghĩa Server dừng

Khi một `McpSyncClient` hoặc async MCP Client hết thời gian chờ, Server có thể vẫn làm việc. Nếu SDK và phiên bản giao thức hỗ trợ cancellation, Client có thể phát tín hiệu hủy best effort. Nếu kết nối đã đứt, Server có thể **không bao giờ nhận được** tín hiệu đó.

Không gọi lại `initialize` trên kết nối READY chỉ để “reset timeout”. Nếu phiên thật sự lỗi, hãy reconnect/reinitialize theo vòng đời SDK, xác minh capabilities mới và chỉ refresh danh mục khi phù hợp.

### 7.2. Đừng đoán tên timeout property

Tên starter Spring AI, thuộc tính request timeout, HTTP transport options, sync/async API và cách SDK xử lý cancellation có thể thay đổi theo release. Phải kiểm tra **Spring AI BOM, MCP Java SDK và transport cụ thể**. Một cấu hình timeout tưởng đã áp dụng nhưng bị property binding bỏ qua có thể tạo request không giới hạn như dự kiến.

## 8. Timeout của MCP Server: handler phải biết giới hạn của cha

Một handler có thể:

```text
tools/call shipping.quote
    -> kiểm tra caller, tenant và arguments
    -> Orders Service: lấy địa chỉ/khu vực giao
    -> Shipping API: tính phí
    -> chuẩn hóa kết quả và trả CallToolResult
```

Nếu Server có deadline thực thi 10 giây, không được đặt **10 giây cho mỗi bước nối tiếp**, vì tổng thực tế có thể dài hơn 20 giây.

Ví dụ:

- Orders Service đã tiêu 2 giây.
- Server chỉ còn 8 giây.
- Phải giữ khoảng 1 giây để validate/serialize/transport.
- Shipping API được cấp tối đa **7 giây**, ngay cả khi timeout mặc định 15 giây.

Server cũng cần kiểm soát thời gian **đợi trong queue**, không chỉ thời gian handler thực sự chạy. Nếu request hết deadline trước khi có thread/semaphore, hãy trả quá hạn có kiểm soát thay vì tiếp tục chiếm worker.

### 8.1. Blocking khác async

Timeout ở MCP Client **không tự ngắt** một thread Java đang blocked trong database/HTTP call. Với async/reactive, hủy subscription/future có thể được chuyển tới downstream, nhưng hiệu lực tùy SDK/client.

Cần xem:

- Thread pool, bounded queue và connection pool.
- Deadline lúc xếp hàng và lúc khởi chạy.
- Cancellation propagation tới HTTP client, DB driver hoặc future.
- Các tác vụ nền được tạo từ handler.
- Cleanup khi request hết thời gian hoặc Client disconnect.
- Sự khác nhau giữa **ngừng đợi** và **rollback tác dụng phụ đã commit**.

Một Server đang xử lý giao dịch còn phải kiểm tra permission/trạng thái nghiệp vụ **ngay trước commit**; timeout không thay authorization.

## 9. Timeout downstream: DNS, connect, response, transaction

MCP Server có thể gọi REST API, gRPC, database hoặc queue. Tầng này cần cả **giới hạn cục bộ** và quan hệ với deadline của Server.

| Giới hạn | Cần quản lý |
| --- | --- |
| DNS/connect timeout | Không chờ việc thiết lập kết nối vô hạn. |
| Connection-pool acquisition | Không xếp hàng đợi connection quá lâu. |
| Response/read/idle timeout | Hiểu đúng semantics: một số thư viện đo khoảng im lặng. |
| Total request deadline | Giới hạn toàn bộ request, không chỉ một I/O read. |
| Per-attempt timeout | Một lần thử phải nhỏ hơn remaining deadline. |
| Retry/backoff total | Tổng các lần thử, nghỉ và overhead không được vượt Server deadline. |
| DB statement/transaction timeout | Hạn chế truy vấn hoặc transaction theo driver/service. |

### 9.1. Ví dụ Reactor Netty mang tính minh họa

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;

HttpClient downstreamHttpClient = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(6));
```

Ví dụ chỉ đặt **connect timeout** và **response timeout** của Reactor Netty. Nó **không tự bảo đảm overall business deadline**, không bao gồm mọi queue/retry và không thay việc xác minh phiên bản Spring Boot/Reactor Netty. Khi dùng `WebClient` hoặc HTTP client khác, phải kiểm tra connector và cách ánh xạ config thực tế.

### 9.2. Timeout database không có nghĩa toàn giao dịch đã rollback

`Statement.setQueryTimeout`, transaction timeout hoặc DB-side statement timeout có thể giúp giới hạn I/O, nhưng không đảm bảo hủy giao dịch phân tán đã commit ở dịch vụ khác. Nếu backend đã hoàn tất một lệnh ghi rồi network timeout trước khi Server nhận phản hồi, trạng thái tác vụ là **chưa rõ kết quả**, không phải chắc chắn thất bại.

## 10. Đặc thù transport: STDIO và Streamable HTTP

### 10.1. STDIO

Với MCP Server chạy bằng tiến trình con, cần tách:

- Startup/spawn timeout và đường dẫn executable.
- `initialize` timeout, tương thích protocol version.
- Per-request `tools/call` timeout.
- EOF/process crash và phản hồi pending requests.
- Process shutdown/cleanup timeout.

**Stdout của MCP Server phải dành cho giao thức MCP**. Log/banner chạy ra stdout làm JSON-RPC bị lỗi parse, đôi khi bị nhận nhầm là timeout. Log chẩn đoán nên chuyển sang stderr.

### 10.2. Streamable HTTP

Với HTTP cần kiểm tra:

- HTTPS, TLS, DNS, proxy, connect timeout.
- Request timeout và idle timeout của client/proxy.
- Streaming response và khả năng giữ kết nối khi cần.
- `Mcp-Session-Id` nếu Server cấp session; session expiry theo chế độ hỗ trợ.
- `MCP-Protocol-Version` trong những phiên bản yêu cầu header.
- Reconnect/reinitialize và trạng thái tool khi session cũ hết hiệu lực.

`Mcp-Session-Id` **không phải credential** và không phải bộ hẹn giờ. Kết nối HTTP vẫn sống không chứng minh tool đã hoàn tất; HTTP 200 cũng không thay thế việc kiểm tra response MCP hợp lệ.

Không đặt cùng một **idle timeout cực ngắn** cho mọi Streamable HTTP exchange nếu Server đang chờ một reverse request hợp lệ; nhưng cũng không bỏ overall deadline của công việc chỉ vì transport có khả năng streaming.

## 11. Truyền deadline: tính lại ngân sách trước mỗi chặng

Không nên truyền một timeout 30 giây cố định từ Host sang từng thư viện rồi mặc nhiên coi mỗi thư viện sẽ chia sẻ cùng một deadline. **Thời gian đã dùng không được cấp lại**.

Một công thức ứng dụng:

```text
remaining = max(0, parentDeadline - now)
childTimeout = min(childConfiguredMax, remaining - safetyReserve)

if childTimeout <= 0:
    failEarly("NOT_ENOUGH_TIME")
else:
    invokeChild(childTimeout)
```

Khi model dùng quá ngân sách dự kiến, Host có thể hạ timeout của MCP tool hoặc quyết định không gọi tool, nhằm để dành phần trả lời cuối theo SLA. Với workflow chỉ cần dữ liệu máy (không phải model tổng hợp lần hai), phần dự phòng model cuối có thể bằng 0. **Ngân sách phụ thuộc workflow thực tế**.

### 11.1. Dùng clock đơn điệu ở cùng tiến trình

Đo elapsed time bằng `System.nanoTime()` hoặc clock đơn điệu tương đương để tránh ảnh hưởng từ việc chỉnh giờ hệ thống. Một deadline dạng `Instant` hữu ích để log và trao đổi qua dịch vụ, nhưng hai máy có thể bị **clock skew**, nên không tự lấy timestamp bên ngoài làm giá trị tuyệt đối đáng tin.

Khi truyền deadline qua HTTP service nội bộ, có thể dùng **header ứng dụng tùy biến** chứa thời gian còn lại và clamp theo server-side max; phải xác thực nguồn và kiểm soát giá trị âm, giá trị quá lớn. Đây là cơ chế **do ứng dụng thiết kế**, không phải một field chuẩn được MCP yêu cầu trong mọi `tools/call`.

### 11.2. Không đưa deadline đặc quyền vào tool arguments của model

Một model có thể đề xuất:

```json
{
  "name": "shipping.quote",
  "arguments": {
    "orderId": "DH-2048",
    "timeoutSeconds": 3600
  }
}
```

Nếu `inputSchema` không khai báo `timeoutSeconds`, Server phải từ chối/loại bỏ tham số theo hợp đồng; kể cả schema có hỗ trợ tham số nghiệp vụ này, nó **không được mở rộng timeout an toàn của Server**. Deadline thật phải do Host/Server kiểm soát qua một ngữ cảnh đáng tin, không phải do model tự điền.

### 11.3. Deadline có thể thay đổi khi request nằm trong queue

Một request được tạo lúc còn 12 giây, nhưng chờ semaphore 6 giây. Khi thật sự có worker, chỉ còn 6 giây. Server phải tính lại thời gian còn lại ngay **sau khi thoát queue**.

Không thiết kế theo kiểu “lấy timeout đầu lúc tạo future rồi bắt đầu đếm lại khi có thread” nếu SLA được đo từ thời điểm người dùng gửi câu hỏi.

## 12. Java 17: utility ngân sách thời gian có thể kiểm thử

Đây là class **do ứng dụng định nghĩa**, không phải class chuẩn của Spring AI/MCP Java SDK. Nó quản lý ngân sách cục bộ bằng đồng hồ đơn điệu và cho phép viết unit test không cần sleep thật.

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.TimeoutException;
import java.util.function.LongSupplier;

public final class DeadlineBudget {

    private final LongSupplier ticker;
    private final long startedNanos;
    private final long totalNanos;

    public DeadlineBudget(Duration total, LongSupplier ticker) {
        Objects.requireNonNull(total, "total");
        this.ticker = Objects.requireNonNull(ticker, "ticker");

        if (total.isNegative() || total.isZero()) {
            throw new IllegalArgumentException("Deadline phải dương");
        }

        // Các request thông thường chỉ vài giây/phút; giới hạn đầu vào
        // để tránh Duration.toNanos() overflow với thời lượng quá lớn.
        this.totalNanos = total.toNanos();
        this.startedNanos = ticker.getAsLong();
    }

    public static DeadlineBudget start(Duration total) {
        return new DeadlineBudget(total, System::nanoTime);
    }

    public Duration remaining() {
        long elapsedNanos =
                Math.max(0L, ticker.getAsLong() - startedNanos);
        long remainingNanos =
                Math.max(0L, totalNanos - elapsedNanos);
        return Duration.ofNanos(remainingNanos);
    }

    public Duration childTimeout(
            Duration configuredMax,
            Duration reserveAfterChild) throws TimeoutException {

        Objects.requireNonNull(configuredMax, "configuredMax");
        Objects.requireNonNull(reserveAfterChild, "reserveAfterChild");

        if (configuredMax.isZero() || configuredMax.isNegative()
                || reserveAfterChild.isNegative()) {
            throw new IllegalArgumentException("Giới hạn không hợp lệ");
        }

        Duration available = remaining().minus(reserveAfterChild);
        if (available.isZero() || available.isNegative()) {
            throw new TimeoutException("Không đủ ngân sách còn lại");
        }

        return configuredMax.compareTo(available) <= 0
                ? configuredMax
                : available;
    }
}
```

**Giới hạn cần lưu ý:** code dành cho request ngắn, giả định một clock đơn điệu không nhảy lùi và thời lượng không khiến phép trừ số nano tràn `long`; cần chuẩn hóa giới hạn đầu vào theo sản phẩm. Không truyền số nano từ `System.nanoTime()` của máy A sang máy B.

### 12.1. Ví dụ dùng budget

```text
budget = DeadlineBudget.start(30 seconds)

firstModelTimeout = budget.childTimeout(
    configuredMax=7s,
    reserveAfterChild=16s
)
toolChoice = callModel(firstModelTimeout)

toolTimeout = budget.childTimeout(
    configuredMax=12s,
    reserveAfterChild=9s
)
toolResult = callMcpTool(toolChoice, toolTimeout)

finalModelTimeout = budget.childTimeout(
    configuredMax=7s,
    reserveAfterChild=2s
)
answer = callModelWithToolResult(toolResult, finalModelTimeout)
```

Đây là **pseudocode**, không phải tên method của `ChatClient` hoặc MCP Java SDK. Một ứng dụng thực tế phải ánh xạ `Duration` sang cấu hình/request timeout mà **phiên bản model client và MCP SDK thực sự thực thi**. Chỉ truyền một `Duration` trong method tự tạo mà không áp vào I/O sẽ **không có tác dụng**.

### 12.2. Unit test bằng ticker giả

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

class DeadlineBudgetExample {

    void demonstrate() throws Exception {
        AtomicLong fakeNanos = new AtomicLong(0L);
        DeadlineBudget budget = new DeadlineBudget(
                Duration.ofSeconds(30),
                fakeNanos::get);

        Duration first = budget.childTimeout(
                Duration.ofSeconds(12), Duration.ofSeconds(9));
        // first == 12 s (30 - 9 > 12)

        fakeNanos.set(Duration.ofSeconds(22).toNanos());
        Duration second = budget.childTimeout(
                Duration.ofSeconds(12), Duration.ofSeconds(3));
        // second == 5 s (remaining 8 - reserve 3)

        fakeNanos.set(Duration.ofSeconds(29).toNanos());
        // budget.childTimeout(12s, 3s) -> TimeoutException
    }
}
```

Ví dụ mang tính minh họa, chưa phải JUnit test hoàn chỉnh. Trong test chính thức cần viết assertion cho `first`, `second`, exception và các mốc 0/30 giây. Một deadline tính đúng bằng clock giả vẫn cần **integration test** để bảo đảm transport/model client tôn trọng timeout thực tế.

## 13. Cancellation: dừng chờ không đồng nghĩa dừng tác vụ

### 13.1. Cancellation ở MCP

Với các phiên bản MCP hỗ trợ, một phía có thể gửi notification hủy request đang xử lý:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 41,
    "reason": "Host deadline exceeded"
  }
}
```

`requestId=41` ở đây là ID của request MCP muốn hủy. Notification không phải response `CallToolResult`, và không có lời bảo đảm rằng Server đã dừng xử lý ngay khi nhận.

Quy trình hợp lý:

1. Host ghi nhận nguyên nhân timeout hoặc người dùng bấm dừng.
2. MCP Client hủy pending wait/stream theo API SDK.
3. Khi SDK/transport hỗ trợ, gửi thông báo cancellation phù hợp tới MCP Server.
4. Server thử ngừng các tác vụ con có thể hủy và giải phóng tài nguyên.
5. Host xử lý response tới muộn/không tồn tại mà không ghép vào request khác.
6. Với hành động có tác dụng phụ, kiểm tra trạng thái thật; **không coi cancellation là rollback**.

Không nhầm `notifications/cancelled` với `action:"cancel"` trong một phản hồi `elicitation/create` khi tính năng elicitation được hỗ trợ; đó là **hai hợp đồng khác nhau**.

### 13.2. Tín hiệu hủy là best effort

```mermaid
sequenceDiagram
    autonumber
    participant H as Host
    participant C as MCP Client
    participant S as MCP Server
    participant D as Backend
    H->>C: Tool call có deadline
    C->>S: tools/call id=41
    S->>D: Gọi dịch vụ
    Note over H,D: Host hết hạn hoặc user bấm dừng
    H-->>C: Cancel workflow
    C-->>S: notifications/cancelled nếu hỗ trợ
    S-->>D: Cancel downstream best effort
    D-->>S: Có thể đã commit một phần
    S-->>C: Kết quả muộn hoặc không có response
    C-->>H: Không khẳng định backend rollback
```

Nếu network đã đứt, tín hiệu hủy có thể không đến Server. Nếu backend chưa hỗ trợ cancel, nó có thể chạy hết timeout riêng. Nếu transaction đã commit, việc hủy future phía Client **không đảo ngược giao dịch**.

### 13.3. Response đến muộn

Khi Client đã timeout, một response cùng `id` có thể đến sau. SDK/Host cần:

- Không áp kết quả muộn cho request khác.
- Không trộn dữ liệu giữa người dùng/tenant.
- Không nói sai rằng thao tác chưa chạy.
- Ghi correlation ID và trạng thái đã biết.
- Với giao dịch ghi, có cơ chế **reconciliation** để xác minh trạng thái thực.

## 14. Retry và idempotency: phần nguy hiểm nhất khi tool timeout

### 14.1. Không phải tool nào cũng retry giống nhau

| Loại tool | Ví dụ | Retry sau timeout? |
| --- | --- | --- |
| Đọc không có side effect | `catalog.search`. | Có thể retry có giới hạn khi lỗi tạm thời và còn budget. |
| Đọc dữ liệu nhạy cảm | `orders.lookup`. | Có thể retry nếu caller vẫn được quyền, không làm quá tải. |
| Tính toán nhưng có chi phí dịch vụ | `shipping.quote`. | Kiểm tra contract/giá/quota của downstream trước khi retry. |
| Thay đổi dữ liệu | `orders.cancel`, `tickets.update`. | Không retry mù khi không biết kết quả. |
| Giao dịch tiền | `payments.refund`. | Chỉ retry khi có idempotency/trạng thái được xác minh theo backend contract. |
| Gửi ra bên ngoài | `email.send`, `webhook.publish`. | Cần dedupe/idempotency, nếu không có thể gửi nhiều lần. |

Một lỗi `403`, thiếu argument bắt buộc, JSON Schema không hợp lệ, method không tồn tại hoặc policy từ chối **không phải lỗi transient** để retry cùng payload.

### 14.2. Tổng thời gian retry vẫn thuộc deadline cha

```text
sum(attempt_elapsed)
+ sum(backoff_elapsed)
+ queue/network/serialization overhead
<= remainingParentDeadline
```

Ví dụ Client retry 3 lần và Server cũng retry Shipping API 3 lần. Một yêu cầu của Host có thể dẫn đến **9 lần gọi downstream** nếu mỗi lớp đều thực hiện đủ 3 lần thử. Nếu có thêm các tầng retry, số lần gọi có thể tăng tiếp. Cần một **retry budget có kiểm soát** và giới hạn attempt xuyên các lớp.

Giả mã chỉ cho tool đọc:

```text
function callReadOnlyToolWithRetry(tool, budget):
    attempt = 0

    while attempt < MAX_ATTEMPTS:
        remaining = budget.remaining()
        if remaining <= MINIMUM_USEFUL_TIME:
            return DEADLINE_EXHAUSTED

        attempt += 1

        try:
            return callTool(
                tool,
                timeout=min(PER_ATTEMPT_MAX, remaining)
            )
        catch knownTransientTransportError:
            if attempt == MAX_ATTEMPTS:
                return RETRIES_EXHAUSTED

            delay = exponentialBackoffWithJitter(attempt)
            if delay >= budget.remaining():
                return DEADLINE_EXHAUSTED

            cancellableSleep(delay)
```

Không thực hiện retry nếu exception cho thấy **input sai/quyền bị chặn**, và không mặc định lỗi bất kỳ đều transient.

### 14.3. Idempotency với thao tác ghi

```text
operationId: "op-42"
action: "orders.cancel"
orderId: "DH-2048"
caller: authenticatedPrincipal
```

Khi backend có hợp đồng idempotency, nó có thể lưu kết quả theo `operationId` đã ràng buộc với caller/action/đối tượng. Các request lặp cùng operation ID sẽ trả kết quả đã biết hoặc không tạo tác dụng phụ trùng.

**Quan trọng:**

- JSON-RPC `id` **không phải** operation ID.
- Không dùng một ID do model sinh để tự xác nhận quyền hoặc uniqueness.
- Nếu lần đầu đã commit nhưng response bị mất, Host nên kiểm tra `operationId`/trạng thái nghiệp vụ trước khi quyết định retry.
- Nếu Server/backend **không hỗ trợ** idempotency, một timeout với tool ghi phải được xem là **UNKNOWN**, không mặc định FAILED.

### 14.4. Timeout và “unknown outcome”

```mermaid
flowchart TD
    A[Host gọi tool ghi] --> B{Có phản hồi xác thực?}
    B -->|Có success| C[Ghi nhận thành công]
    B -->|Có lỗi xác định, chưa side effect| D[Thông báo đúng lỗi]
    B -->|Không, timeout/đứt kết nối| E[Trạng thái UNKNOWN]
    E --> F[Tra trạng thái theo operation ID / backend]
    F --> G{Backend xác nhận?}
    G -->|Đã commit| C
    G -->|Chưa commit và retry an toàn| H[Retry có kiểm soát với idempotency]
    G -->|Chưa thể xác định| I[Không tự retry, báo cần xác minh]
```

Không khẳng định “lỗi timeout = giao dịch không xảy ra”, đặc biệt với tiền, gửi email và thay đổi trạng thái đơn hàng.

## 15. Bề mặt lỗi khác nhau: provider, MCP, tool và downstream

| Bề mặt | Dấu hiệu | Nên phân loại |
| --- | --- | --- |
| Model/provider | Model không trả tool proposal hoặc câu trả lời đúng hạn. | `MODEL_TIMEOUT`; chưa chắc là lỗi MCP. |
| Overall deadline của Host | Hết thời hạn toàn request. | `WORKFLOW_DEADLINE`; có thể đã có side effect. |
| MCP Client `tools/call` | Không có response kịp hạn. | `MCP_REQUEST_TIMEOUT`; Server có thể vẫn chạy. |
| JSON-RPC error | Phương thức/params sai, dispatch không thành công. | `MCP_PROTOCOL_ERROR` hoặc mã cụ thể. |
| MCP `CallToolResult.isError=true` | Handler trả lỗi trong `result`. | `TOOL_EXECUTION_ERROR`; không phải transport error. |
| HTTP auth | `401` hoặc `403`. | `AUTH_ERROR`; không retry né quyền. |
| HTTP/STDIO transport | EOF/process chết/session hết hạn/TLS lỗi. | `TRANSPORT_ERROR`; có thể chưa biết kết quả. |
| Downstream timeout | Shipping API/database quá hạn. | `DOWNSTREAM_TIMEOUT`; Server có thể map thành tool error. |
| Cancellation | Có yêu cầu dừng. | `CANCEL_REQUESTED`; chưa chứng minh đã rollback. |

Các mã như `MODEL_TIMEOUT` là **quy ước nội bộ minh họa**, không phải field chuẩn MCP/Spring AI.

### 15.1. Ví dụ Server trả tool error

Nếu Shipping API timeout nhưng MCP Server vẫn còn thời gian trả kết quả:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "SHIPPING_API_TIMEOUT: Chưa thể tính phí lúc này."
      }
    ],
    "isError": true
  }
}
```

`CallToolResult.isError=true` là lỗi **thực thi tool**. Nếu network đứt, Client có thể **không nhận được CallToolResult**. Không ép mọi timeout về `isError=true` hoặc coi text `SHIPPING_API_TIMEOUT` là một error code chuẩn của MCP.

### 15.2. Tránh vòng lặp model tự gọi lại tool

Sau một lỗi tool, model có thể đề xuất gọi lại cùng tool. Nếu Host không giới hạn, nhiều lượt model + tool có thể tạo vòng lặp gây quá tải.

Cần enforce bằng code:

- Số vòng tool/model tối đa trên mỗi request.
- Số lần gọi từng tool (theo loại lỗi và side effect).
- Overall deadline và deadline còn lại.
- Không retry tool ghi khi unknown outcome.
- Đối tượng/caller/tenant vẫn hợp lệ trước lần gọi tiếp.
- Phân biệt các lỗi có thể thử lại và lỗi xác định.

## 16. Thiết kế Spring AI: gắn budget với gateway và callback

### 16.1. Bố trí các lớp

```text
RequestController
  -> xác thực và tạo DeadlineBudget

ChatOrchestrator
  -> model call 1 với remaining budget
  -> giới hạn số vòng model/tool
  -> model cuối với remaining budget

ApprovedToolCallback / McpToolGateway
  -> validate tool/schema và quyền hiện tại
  -> tính per-tool timeout từ budget
  -> áp timeout vào MCP SDK/transport
  -> phân loại tool result, timeout, transport

MCP Server ToolHandler
  -> kiểm tra caller, tenant, trạng thái nghiệp vụ
  -> hạn chế thời gian handler/queue
  -> gọi downstream với timeout nhỏ hơn

DownstreamGateway
  -> connect/response/total deadline
  -> retry có điều kiện và idempotency nếu cần
```

Nếu Spring AI đang dùng cơ chế tự động thực thi `ToolCallback`, cần kiểm tra **chốt quyền và deadline có thực sự được áp dụng ngay trước execution**. Một timeout ở model client không tự ngăn callback đang chạy lâu hoặc Server tiếp tục ghi dữ liệu.

### 16.2. Ví dụ cấu hình Spring AI MCP Client

Với một số release Spring AI, project có thể sử dụng starter:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Cấu hình STDIO minh họa:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            shipping:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/shipping-server.jar"
```

**Lưu ý:** Spring AI BOM, MCP Java SDK, cách autoconfigure `ToolCallbackProvider`, transport HTTP và tên property timeout **khác theo release**. Không tự thêm một YAML key `timeout: 12s` rồi cho rằng nó khống chế cả model, Client, Server và backend.

### 16.3. Façade Java rạch ròi deadline, không giả định SDK API

```java
import java.time.Duration;
import java.util.Objects;

// Đây là interface của ứng dụng; MCP SDK không có sẵn method quote().
interface ShippingMcpGateway {
    ShippingQuote quote(
            String trustedCallerId,
            String orderId,
            Duration requestTimeout) throws Exception;
}

record ShippingQuote(String orderId, long feeMinorUnits) {
}

final class ShippingQuoteUseCase {

    private final ShippingMcpGateway gateway;

    ShippingQuoteUseCase(ShippingMcpGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    ShippingQuote run(
            String callerId,
            String orderId,
            DeadlineBudget budget) throws Exception {

        if (callerId == null || callerId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu caller/orderId");
        }

        Duration timeout = budget.childTimeout(
                Duration.ofSeconds(12),
                Duration.ofSeconds(9));

        // Implementation phải áp timeout thật vào MCP SDK/transport.
        // Chỉ truyền Duration vào interface không làm I/O tự ngừng.
        return gateway.quote(callerId, orderId, timeout);
    }
}
```

Đây là **mẫu kiến trúc**, không phải chương trình hoàn chỉnh. Adapter `ShippingMcpGateway` cần dùng MCP Client đã `initialize`, gửi `tools/call shipping.quote`, kiểm tra `CallToolResult` và quyền, áp timeout của SDK thực tế, truyền cancellation khi hỗ trợ và phân loại lỗi.

Không gửi `callerId` kiểu chuỗi do model tự điền để chứng minh danh tính. Identity phải đến từ security context tin cậy; MCP Server cần authorization độc lập.

## 17. Vận hành: trace và metric theo từng chặng

Nếu mọi lỗi được ghi chung là “MCP timeout”, nhóm phát triển không biết phải tối ưu model provider, HTTP proxy hay database. Nên theo dõi:

| Trường/metric | Mục đích |
| --- | --- |
| `workflow.total_duration` | Elapsed từ Host nhận request đến kết thúc. |
| `model.first.duration` | Model đề xuất tool. |
| `model.final.duration` | Model tổng hợp kết quả sau tool. |
| `tool.callback.queue_duration` | Thời gian chờ worker/semaphore. |
| `mcp.client.tools_call_duration` | Thời gian từ gửi `tools/call` đến nhận response/lỗi. |
| `mcp.server.handler_duration` | Thời gian thực thi handler. |
| `downstream.connect_duration` | Chờ kết nối tới API phía sau. |
| `downstream.total_duration` | Thời gian downstream và các attempts. |
| `deadline.remaining_at_tool_start` | Budget còn lại khi bắt đầu tool. |
| `retry.attempt_count` | Phân biệt lần gọi thực và lần retry. |
| `cancellation.requested` | Có yêu cầu hủy hay không, không dùng làm bằng chứng rollback. |
| `tool.outcome` | Success, tool error, protocol/transport error, timeout, unknown. |

Giữ correlation ID, `configuredServerId`, tool name và connection epoch phù hợp; JSON-RPC `id` không thay operation ID hoặc trace ID end-to-end.

### 17.1. Một timeline chẩn đoán

```text
SLA: 30 giây
 0.0 -  4.0s : model đề xuất shipping.quote
 4.0 -  4.5s : auth + callback queue
 4.5 - 13.5s : MCP tool call
    5.0 -  5.5s : Server validate
    5.5 - 13.0s : Shipping API
   13.0 - 13.5s : Server trả response
13.5 - 18.0s : model tổng hợp kết quả
18.0s        : Host trả người dùng
```

Workflow hoàn tất sau 18 giây, còn khoảng 12 giây trước deadline tổng. Không nên lấy một lần chạy 18 giây làm ngưỡng timeout cố định; cần xem percentiles, tình trạng tải, tốc độ mạng và chính sách retry.

### 17.2. Log không được làm lộ dữ liệu

Không ghi Bearer token, MCP session ID, thông tin cá nhân trong tool arguments hoặc toàn bộ prompt/tool output vào log công khai. Có thể ghi mã lỗi chuẩn hóa, tên Server do Host cấu hình, tool name, duration, số attempts và correlation ID đã được kiểm soát.

## 18. Độ bền không chỉ là timeout: bulkhead và backpressure

Một Server có 1.000 requests đồng thời vẫn có thể quá tải dù mỗi request timeout đúng hạn. Kết hợp:

1. **Concurrency limit:** giới hạn số tool calls đồng thời theo Server/tenant.
2. **Bulkhead:** tách thread/connections cho các backend quan trọng.
3. **Bounded queue:** không cho request xếp hàng vô hạn rồi hết deadline khi đến lượt.
4. **Circuit breaker:** ngừng tạm gọi backend liên tục lỗi; có chính sách phục hồi.
5. **Backoff có jitter:** giảm retry storm.
6. **Retry budget:** tránh Client và Server cùng retry nhiều tầng không phối hợp.
7. **Rate limits:** ngăn model/người dùng tạo quá nhiều calls.
8. **Load shedding:** từ chối sớm khi không thể hoàn tất trước deadline.
9. **Cache có TTL/quyền:** chỉ dùng kết quả đã xác minh và còn quyền khi fallback.
10. **Cleanup:** đóng stream/process/future hoặc giải phóng semaphore khi hủy.

Một circuit breaker mở là **lỗi khả dụng của backend**, không phải lỗi permission; phải phân loại đúng để thông báo không gây hiểu nhầm.

## 19. Ma trận kiểm thử timeout và khả năng phục hồi

Có thể kiểm thử protocol và budget với **MCP Client + Server giả** mà không cần model thật, sau đó kiểm tra tool callback/Host bằng mock model, cuối cùng mới chạy một số end-to-end test.

| Ca kiểm thử | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Model lượt đầu timeout | Provider không đề xuất tool kịp hạn. | Không bịa tool result; không tự gửi `tools/call`. |
| Model lượt cuối timeout | Tool đã thành công nhưng model chậm. | Không replay tool ghi; giữ trạng thái backend đã xác minh. |
| Overall deadline hết | Nhiều bước nối tiếp quá SLA. | Dừng có kiểm soát, không cấp thêm timeout vô hạn. |
| MCP initialize timeout | Server không handshake đúng hạn. | Client không READY, tool chưa khả dụng. |
| Catalog nhiều trang | `tools/list` trả nhiều cursor. | Refresh có budget tổng, không publish nửa danh mục. |
| MCP Client tool timeout | Server không trả response đúng hạn. | Kết quả unknown/timeout phù hợp, thử cancel khi hỗ trợ. |
| Server deadline ngắn hơn Client | Downstream chậm, Server còn thời gian xử lý. | Server có thể trả tool error có cấu trúc. |
| Downstream connect timeout | Shipping API không kết nối được. | Không đứng chờ vô hạn. |
| Downstream read timeout | API không gửi response. | Không bịa báo giá. |
| HTTP session hết hạn | Session cũ không hợp lệ. | Reconnect/reinitialize, không replay tool ghi chưa rõ. |
| STDIO process crash | Process thoát trong `tools/call`. | Pending requests lỗi, cleanup tài nguyên. |
| Proxy idle timeout | Streaming im lặng quá lâu. | Phân biệt proxy idle với total deadline. |
| Streaming kéo dài | Model vẫn gửi token sau 30 giây. | Overall deadline vẫn có hiệu lực. |
| Cancellation tool đọc | Host yêu cầu dừng. | Best-effort propagation, cleanup. |
| Cancellation sau commit | Backend đã ghi trước tín hiệu hủy. | Không tuyên bố rollback, phải reconcile. |
| Late response | Kết quả đến sau Client timeout. | Không gắn nhầm request/tenant. |
| Retry đọc transient | Lần đầu lỗi mạng, lần sau thành công. | Có backoff, max attempts và deadline chung. |
| Lỗi permission | HTTP 403. | Không retry để né quyền. |
| Lỗi schema | Thiếu argument bắt buộc. | Dừng, không gọi lặp vô ích. |
| Tool ghi không idempotency | Timeout sau khi gửi. | Không retry mù, đánh dấu UNKNOWN. |
| Tool ghi có idempotency | Retry cùng operation ID. | Không sinh giao dịch trùng. |
| Nhiều tools nối tiếp | Model gọi liên tiếp. | Trừ remaining trước từng tool. |
| Tools song song | Một nhanh, một chậm. | Dùng deadline tổng, kết quả từng phần theo policy. |
| Model tự lặp tool | Fake model đề xuất lại liên tục. | Host chặn theo max iterations/tool calls. |
| Queue saturation | Không lấy được worker/connection. | Bounded queue và load shedding. |
| Quyền bị thu hồi | Request chờ lâu trước ghi. | Server recheck trước commit. |
| Multi-tenant | Kết quả A đến muộn khi B đang chạy. | Không rò state/response sang B. |
| Audit | Timeout và retry log dữ liệu nhạy cảm. | Chỉ log metadata an toàn. |

### 19.1. Test deadline không cần ngủ thật

```text
given totalBudget = 30s
and fakeClock shows elapsed = 22s

when childTimeout(configuredMax=12s, reserve=3s)
then chosenTimeout == 5s

when fakeClock shows elapsed = 29s
and childTimeout(configuredMax=12s, reserve=3s)
then TimeoutException is thrown
```

### 19.2. Test quan trọng nhất với tác dụng phụ

```text
given backend accepts operationId "op-42"
and orders.cancel commits before the network response is lost

when MCPClient reports timeout
and Host reconciles operation "op-42"

then order is cancelled exactly once
and Host does not blindly replay the operation
and user is not told cancellation definitely failed
```

Nếu backend không hỗ trợ idempotency, test vẫn phải chứng minh **Host không tự retry mù**. Với một request đã commit nhưng model cuối timeout, Host cần hiển thị trạng thái backend đã xác minh hoặc thông báo đúng rằng phần diễn đạt chưa hoàn thành.

## 20. Bài tập tình huống

### Bài 1. Ngân sách 25 giây

Workflow dành 6 giây model đầu, 12 giây MCP tool, 6 giây model cuối và 1 giây dự phòng. Model đầu chạy mất 9 giây. Tính lại phần còn lại, xác định tool có thể được cấp tối đa bao nhiêu khi vẫn muốn giữ nguyên 6 giây cuối và 1 giây dự phòng. Vì sao không được cấp lại 12 giây vô điều kiện?

**Định hướng:** 25 - 9 - 6 - 1 = 9 giây tối đa cho tool, trước khi tính overhead mới phát sinh.

### Bài 2. Client 5 giây, backend 60 giây

MCP Client timeout sau 5 giây nhưng Server đặt Shipping API timeout 60 giây và không có server-side deadline. Phân tích tác động lên worker, quota và trải nghiệm. Đề xuất quan hệ deadline thích hợp cho Client, Server và downstream.

### Bài 3. HTTP response timeout không phải overall deadline

Một nhóm đặt `responseTimeout=5s` rồi khẳng định mọi request chắc chắn xong trong 5 giây. Phân tích trường hợp streaming, pool acquire, retry, redirect và queue.

### Bài 4. Model cuối timeout sau hoàn tiền

`payments.refund` đã trả thành công, nhưng model không tổng hợp câu trả lời kịp hạn. Host bắt đầu lại từ đầu bằng cùng câu hỏi. Vì sao đây là thiết kế nguy hiểm? Cần lưu tool outcome, transaction ID và cách phản hồi nào?

### Bài 5. Cancellation sau commit

Host gửi `notifications/cancelled` để hủy `tools/call id=41`. Backend đã commit trước khi Server nhận notification. Tín hiệu hủy có tự rollback không? Client cần làm gì với response muộn và trạng thái giao dịch?

### Bài 6. Nhiều tools song song

`catalog.search` xong sau 2 giây, `shipping.quote` timeout sau 10 giây. Host có thể trả kết quả từng phần không? Làm sao tránh biến “không có báo giá” thành giá bằng 0?

### Bài 7. Retry storm

Host retry `tools/call` 3 lần; mỗi lần MCP Server lại retry Shipping API 3 lần. Trong trường hợp xấu nhất có bao nhiêu attempt downstream? Hãy nêu chiến lược retry budget và backoff thống nhất.

**Định hướng:** có thể là 3 × 3 = 9 calls downstream, chưa kể tầng retry khác.

### Bài 8. Lỗi schema không được retry

Model gửi `shipping.quote` thiếu `orderId`. Host coi mọi lỗi là transient và gửi lại cùng arguments 5 lần. Hãy phân biệt lỗi xác định và lỗi tạm thời, đề xuất điểm validate trước MCP call.

### Bài 9. HTTP proxy cắt stream

MCP Streamable HTTP dùng response streaming; reverse proxy cắt vì idle timeout. Trace nào giúp phân biệt proxy idle timeout với Client request timeout và Server handler deadline?

### Bài 10. Quyền đổi trong lúc chờ worker

Request `orders.cancel` chờ queue 8 giây. Trước khi được chạy, scope `orders:cancel` của caller bị thu hồi. Deadline còn đủ nhưng Server chuẩn bị commit. Timeout có giải quyết bài toán quyền không? Cần recheck ở đâu?

## 21. Tổng kết

**Phối hợp timeout của mô hình, MCP Client, MCP Server và dịch vụ phía sau phải bắt đầu bằng một deadline end-to-end.** Mỗi chặng cần biết phần thời gian còn lại và dành ngân sách cho các bước tiếp theo. Với luồng tuần tự, thường nên đặt **downstream deadline ngắn hơn Server execution deadline, và Server deadline ngắn hơn MCP Client `tools/call` deadline**, trong khi tool phase còn phải nằm trong deadline của Host.

Phân biệt các loại lỗi là thiết yếu: timeout provider không giống timeout MCP Client; `CallToolResult.isError=true` không giống JSON-RPC `error` hoặc HTTP/STDIO disconnect. **Client timeout không chứng minh Server đã dừng; cancellation là best effort; timeout sau thao tác ghi không chứng minh giao dịch chưa commit.** Retry cần giới hạn theo deadline và tính chất tool, còn hành động ghi cần idempotency/reconciliation.

Một hệ thống Spring AI + MCP đáng tin cần giới hạn số lượt model/tool, queue, concurrency và retry; áp chính sách quyền trước thực thi, ghi telemetry từng chặng và kiểm thử fault injection. Khi dùng Spring AI/MCP Java SDK, phải đối chiếu property và API timeout của **đúng release, transport và chế độ sync/async**. Thành công không chỉ là trả lời nhanh trong điều kiện thuận lợi, mà còn **thất bại đúng lớp, không báo thành công giả và không gây tác dụng phụ trùng khi mất kết nối**.
