# Xử lý kết nối ngắt và khả năng tiếp tục luồng khi được hỗ trợ

## 1. Bài toán khi MCP Server chạy qua HTTP

Một trợ lý AI sử dụng **Spring AI MCP** có thể gọi MCP Server qua HTTP để tra cứu dữ liệu, tìm tài nguyên hoặc thực hiện thao tác nghiệp vụ. Với một tool chạy nhanh, client gửi request và nhận kết quả ngay. Nhưng nếu một thao tác kéo dài, server trả dữ liệu qua **Server-Sent Events (SSE)** hoặc mạng không ổn định, kết nối có thể bị đóng trước khi client nhận phản hồi cuối.

Ví dụ, ứng dụng `support-assistant` gọi tool `generate_report` trên `reports-mcp-server`. Server đã xử lý phần lớn báo cáo, nhưng reverse proxy đóng kết nối SSE vì timeout. Client chỉ thấy một lỗi mạng. Điều đó **không chứng minh** tool chưa chạy, chưa hoàn thành hoặc đã bị hủy. Nếu client tự gửi lại tool ghi dữ liệu, hệ thống có thể tạo hai báo cáo hoặc thực hiện trùng một giao dịch.

Trong chương **Triển khai MCP Server qua HTTP**, bài học này đi sâu vào hai câu hỏi:

1. Ứng dụng Spring phải phát hiện và xử lý mất kết nối, timeout hoặc session hết hạn thế nào?
2. Khi MCP Server và SDK hỗ trợ, client có thể **tiếp tục luồng SSE (resumption)** ra sao để nhận những sự kiện đã bỏ lỡ?

Sau bài học, bạn sẽ có thể phân biệt **kết nối HTTP**, **session MCP**, **luồng SSE**, **lời gọi JSON-RPC** và **trạng thái nghiệp vụ**; thiết kế chính sách reconnect/retry; mô tả cách lưu và phát lại SSE event an toàn; kiểm thử tích hợp MCP Server/Client của Spring AI, kể cả khi sử dụng tools, resources và prompts qua cùng hợp đồng MCP.

## 2. Phân biệt năm tầng trạng thái khi kết nối bị ngắt

```mermaid
flowchart TD
    U[Người dùng yêu cầu tác vụ] --> A[Spring AI ChatClient / MCP Host]
    A --> C[MCP Client]
    C -->|HTTP POST tools/call| S[MCP Server]
    S --> B[Spring Service nghiệp vụ]
    B --> D[(Database / Job Store)]
    S -->|JSON hoặc SSE| C
    X{Kết nối HTTP bị ngắt} -.-> C
    X -.-> S
    C --> R{Có thể xác minh kết quả?}
    R -->|Resume được| E[GET với Last-Event-ID]
    E --> S
    R -->|Không resume được| Q[Tra cứu trạng thái nghiệp vụ]
    Q --> B
```

| Tầng | Định danh hoặc tín hiệu | Khi mất kết nối, điều gì còn có thể tồn tại? |
|---|---|---|
| HTTP request/connection | HTTP status, socket, timeout | Kết nối có thể chết trong khi server vẫn xử lý hoặc đã ghi dữ liệu |
| SSE stream | Các event `id:`, `data:`; `Last-Event-ID` | Dòng truyền bị cắt; có thể phát lại event nếu server triển khai lưu và resume |
| MCP session | `Mcp-Session-Id` nếu server cấp | Session có thể còn hiệu lực dù một HTTP request đã kết thúc; cũng có thể đã hết hạn |
| JSON-RPC request | Trường `id` trong JSON-RPC, ví dụ `id: 42` | Tool call đã được gửi có thể còn đang chạy; client có thể chưa nhận response |
| Giao dịch nghiệp vụ | `operationId`, trạng thái job, idempotency key | Nghiệp vụ có thể chưa chạy, đang chạy hoặc đã hoàn thành độc lập với HTTP |

**Nguyên tắc vận hành:** một lần đọc SSE thất bại chỉ cho biết kết nối truyền thông bị gián đoạn. Muốn kết luận kết quả nghiệp vụ, cần có phản hồi JSON-RPC cuối được xác minh hoặc tra cứu trạng thái ở hệ thống nghiệp vụ.

### 2.1. Các dạng đứt kết nối cần nhận diện

- **Trước khi gửi request:** không tạo được TCP/TLS connection, DNS sai hoặc server chưa chạy. Thường chưa có bằng chứng server nhận tool call.
- **Sau khi gửi request nhưng trước khi có response:** client timeout hoặc proxy trả `502`/`504`. Không biết server đã xử lý đến đâu.
- **Đang nhận SSE:** client đã có một số event nhưng chưa thấy JSON-RPC response tương ứng. Chỉ có thể khôi phục qua cơ chế resume nếu phía server hỗ trợ.
- **Sau khi nhận phản hồi cuối:** thao tác được xác nhận ở cấp MCP; connection đóng sau đó không nên bị hiểu thành thất bại của tool vừa hoàn thành.
- **Session bị xóa hoặc hết hạn:** request mới không thuộc session hợp lệ. Thường cần khởi tạo lại và khám phá capability; không nên mù quáng gửi lại các tool đang ở trạng thái chưa rõ.
- **Server process restart:** kết nối chắc chắn mất; khả năng tiếp tục còn phụ thuộc state/session/event store có được duy trì sau restart hay không.

## 3. Nền tảng Streamable HTTP và SSE

### 3.1. Một lời gọi tool có thể trả JSON hoặc SSE

Với **Streamable HTTP**, MCP Client gửi JSON-RPC message qua **HTTP POST** tới MCP endpoint. Khi một JSON-RPC request cần response, server có thể trả `application/json` với một JSON-RPC response hoặc `text/event-stream` với các SSE event chứa thông điệp JSON-RPC. JSON-RPC notification từ client thường được xác nhận bằng HTTP `202 Accepted` không có body.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP HTTP Server
    C->>S: POST /mcp (tools/call id=42)
    alt Phản hồi thường
        S-->>C: 200 application/json, response id=42
    else Phản hồi dạng SSE
        S-->>C: 200 text/event-stream
        S-->>C: SSE event 1
        S-->>C: SSE event 2
        S-->>C: JSON-RPC response id=42
    end
```

SSE trong MCP truyền **thông điệp JSON-RPC**, không phải token của mô hình ngôn ngữ. Một `ChatClient` có thể stream văn bản từ LLM đến giao diện người dùng, nhưng đó là một luồng riêng với SSE giữa MCP Client và MCP Server.

### 3.2. GET SSE là khả năng tùy chọn

MCP Server có thể hỗ trợ **HTTP GET** tới cùng MCP endpoint để client mở luồng SSE nhận thông điệp chủ động từ server. Nếu server không hỗ trợ GET stream, việc trả `405 Method Not Allowed` là bình thường; tool call qua POST vẫn có thể dùng tốt.

Trong thiết kế hỗ trợ **resumption**, client có thể thực hiện **GET kèm `Last-Event-ID`** để yêu cầu server phát lại các event sau một mốc đã nhận. Điều này cần **cơ chế lưu và khôi phục event** phía server; chỉ bật HTTP hoặc chỉ trả SSE chưa đủ.

### 3.3. Ví dụ SSE có event ID

Một phản hồi streaming minh họa của lời gọi `tools/call`:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: run-42-001
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"job-42","progress":25,"total":100}}

id: run-42-002
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"job-42","progress":75,"total":100}}

id: run-42-003
data: {"jsonrpc":"2.0","id":42,"result":{"content":[{"type":"text","text":"Báo cáo đã sẵn sàng"}],"isError":false}}

```

Đây là **ví dụ về định dạng**. Progress notification chỉ hợp lệ khi client đã đề nghị/cung cấp token tiến độ và các capability liên quan cho phép. Không phải server Spring AI nào cũng phát progress, gắn `id:` hoặc hỗ trợ khôi phục luồng. Event ID ở đây là chuỗi minh họa do server tạo; không được nhầm với JSON-RPC `id=42`.

Giả sử client đã xử lý và lưu `run-42-001`, nhưng kết nối đứt trước khi nhận `run-42-002`. Khi khả năng resume được triển khai, yêu cầu nối lại có thể có dạng:

```http
GET /mcp HTTP/1.1
Host: localhost:8081
Accept: text/event-stream
Last-Event-ID: run-42-001
Mcp-Session-Id: <session-id-neu-server-cap>
MCP-Protocol-Version: <protocol-version-da-thuong-luong>
Authorization: Bearer <token-neu-can>
```

Server xác định session/luồng của client, kiểm tra quyền, tìm event còn lưu và có thể phát lại các event sau mốc `run-42-001`. Nếu event `run-42-003` (response cuối) cũng đã lưu, client có thể nhận response mà **không gọi lại** `tools/call`.

## 4. Resumption hoạt động như thế nào?

### 4.1. Điều kiện để có thể tiếp tục luồng

Theo mô hình Streamable HTTP, **resumption là khả năng tùy chọn**, không phải lời hứa mặc định của MCP. Cần thỏa mãn đồng thời các điều kiện thực tế sau:

1. Server sử dụng SSE và gắn **event ID** cho các event cần khôi phục.
2. Server lưu trữ các event cùng thông tin liên kết session/stream, có chính sách dung lượng và thời gian lưu phù hợp.
3. Server hỗ trợ truy vấn phát lại theo `Last-Event-ID` ở request GET khi tiếp tục luồng.
4. Client ghi nhận ID của **event đã xử lý an toàn**, khởi tạo lại kết nối với đúng MCP endpoint/session và phiên bản protocol.
5. Session và quyền truy cập còn hợp lệ; các event được phát lại chỉ thuộc đúng luồng, session và người dùng được phép nhận.
6. Client và server/SDK có hỗ trợ tương thích; nếu SDK không cung cấp hook hoặc cơ chế resumption, không nên cho rằng chỉ thêm một header sẽ làm tính năng hoạt động.

Một GET SSE dùng để nhận thông điệp chủ động **không tự động đồng nghĩa** với khả năng phát lại một POST stream cũ. Khi triển khai, cần thử đúng kịch bản ngắt một POST SSE rồi nối lại theo SDK đang sử dụng.

### 4.2. Lưu ý về phạm vi event ID

Event ID nên được tạo sao cho không đụng nhau giữa các luồng có thể phát lại trong cùng session. Một server phải đảm bảo **không phát lại thông điệp của stream khác** chỉ vì client gửi một ID bất kỳ. Khi có nhiều replica, kho event cần có cách định tuyến hoặc lưu trữ dùng chung; nếu chỉ lưu event trong RAM của một pod rồi load balancer chuyển client sang pod khác, resumption có thể thất bại.

| Loại ID | Công dụng | Có dùng để resume SSE? |
|---|---|---|
| `id` trong JSON-RPC request | Tương quan request/response | Không; cùng một request ID không định vị event bị bỏ lỡ |
| SSE `id:` | Đánh dấu một event trên stream | Có, khi được server lưu và hỗ trợ `Last-Event-ID` |
| `Mcp-Session-Id` | Nhận diện phiên MCP do server cấp | Là thông tin ngữ cảnh; bản thân nó không là mốc resume |
| `operationId` | Theo dõi tác vụ ở service nghiệp vụ | Dùng để tra cứu trạng thái job/giao dịch, không là SSE offset |
| Idempotency key | Chống thực thi trùng thao tác ghi | Không thay thế SSE event ID |

### 4.3. Luồng khôi phục có điều kiện

```mermaid
flowchart TD
    A[Nhận SSE event và lưu event ID cuối đã xử lý] --> B{Luồng SSE kết thúc bất thường?}
    B -->|Không| Z[Hoàn tất khi có response phù hợp]
    B -->|Có| C{Đã nhận JSON-RPC response cuối?}
    C -->|Có| Z
    C -->|Chưa| D{Server/SDK hỗ trợ resumption?}
    D -->|Có| E[Kiểm tra session còn hiệu lực và kết nối lại]
    E --> F[GET + Last-Event-ID]
    F --> G{Phát lại thành công?}
    G -->|Có| H[Khử trùng lặp event, nhận response cuối]
    H --> Z
    G -->|Không| I[Truy vấn trạng thái nghiệp vụ / báo chưa rõ]
    D -->|Không| I
    I --> J{Tool có thể retry an toàn?}
    J -->|Đọc và retry có giới hạn| K[Gọi lại theo chính sách]
    J -->|Ghi hoặc chưa rõ trạng thái| L[Đối soát, dùng operation ID/idempotency]
```

Khi chưa nhận JSON-RPC response cuối, client không nên phát thông báo “thực hiện thất bại” chỉ dựa trên sự kiện mất kết nối. Mức độ không chắc chắn cần được hiển thị rõ cho ứng dụng hoặc người dùng.

### 4.4. Phát lại có thể giao trùng sự kiện

Sau reconnect, client có thể nhận lại một event mà nó vừa xử lý trước lúc mất mạng (chẳng hạn ACK nội bộ chưa kịp lưu). Vì vậy phía nhận nên lưu mốc **sự kiện đã xử lý**, so sánh event ID và thiết kế xử lý event idempotent khi cần. Đồng thời, không được áp một event ID của session A cho session B hoặc lấy SSE event từ tool call khác làm response của request hiện tại.

MCP resumption hướng đến **khôi phục thông điệp truyền tải**; nó không tạo ra bảo đảm exactly-once cho hành động kinh doanh. Một sự kiện kết quả được phát lại không có nghĩa service phải chạy nghiệp vụ thêm một lần.

## 5. Thiết kế MCP HTTP Server có khả năng chống lỗi

### 5.1. Phân tách transport, session và nghiệp vụ

```mermaid
flowchart LR
    C[MCP Client] <-->|POST / GET SSE| H[Spring HTTP Transport]
    H <--> S[Session Manager]
    H <--> E[Event Store tùy chọn]
    H --> M[MCP Tool Handler]
    M --> W[Spring Service]
    W <--> J[(Job Store / DB)]
    E <--> P[(Bộ nhớ có TTL / Redis / DB)]
```

**Transport:** tiếp nhận POST, duy trì kết nối SSE và xử lý đóng kết nối; không nên là nơi quyết định một đơn hàng đã hoàn tất hay chưa.

**Session manager:** quản lý session do server cấp, thời gian sống, quyền truy cập và quan hệ giữa phiên với các HTTP request. Session có thể còn sống trong khi một stream bị cắt; mỗi phiên bản SDK có chính sách riêng.

**Event store (nếu hỗ trợ resume):** lưu thông điệp cần phát lại, khóa truy xuất theo session/stream và event ID. Có giới hạn TTL, số lượng event, dung lượng và cơ chế dọn dẹp khi session hết hạn. Không nên lưu vĩnh viễn toàn bộ payload chứa dữ liệu nhạy cảm.

**Service/job store:** theo dõi `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED` dựa trên trạng thái thật. Một lời gọi HTTP có thể ngắt mà công việc nền vẫn tiếp tục, tùy cách ứng dụng thiết kế và cơ chế hủy của SDK.

### 5.2. Gợi ý thiết kế kho event

Mô hình dữ liệu **minh họa ở cấp thiết kế**, không phải một API `EventStore` cụ thể có sẵn trong tất cả phiên bản Spring AI:

```text
StoredMcpEvent
  sessionId       định danh session, nếu có
  streamId        định danh luồng gốc
  eventId         ID duy nhất trong phạm vi yêu cầu của transport
  sequence        thứ tự sự kiện trong luồng
  jsonRpcPayload  nội dung JSON-RPC đã gửi
  createdAt       thời điểm lưu
  expiresAt       thời điểm hết hạn
  ownerKey        thông tin liên kết quyền người nhận
```

Luồng ghi và phát lại đề xuất:

1. Tạo event ID và lưu nội dung trước hoặc cùng thời điểm phát ra stream, với cơ chế nhất quán phù hợp.
2. Ghi nhận mối liên kết giữa event, session, stream và danh tính đã xác thực.
3. Khi có GET kèm `Last-Event-ID`, kiểm tra phiên và quyền trước khi truy vấn event.
4. Xác định đúng luồng gốc rồi phát **những event sau mốc đã nhận** theo thứ tự.
5. Nếu event đã hết TTL, session không hợp lệ hoặc server không hỗ trợ resume, trả trạng thái/lỗi rõ ràng theo SDK thay vì trả dữ liệu sai luồng.
6. Xóa hoặc hết hạn event theo chính sách retention; ghi số lượng event phát lại để theo dõi lỗi vận hành.

Để tránh mất dữ liệu nhạy cảm, có thể chỉ lưu nội dung tối thiểu cần phục hồi. Mặt khác, chỉ lưu event ID mà bỏ payload thì thường **không đủ** để phát lại response; lựa chọn này phải được cân nhắc từ mục tiêu khôi phục thực tế.

### 5.3. Không mặc định công việc nền vẫn chạy sau disconnect

Server có thể hủy xử lý khi client ngắt kết nối, giữ tác vụ tiếp tục chạy hoặc tách tác vụ thành job riêng. Hành vi phụ thuộc SDK, Reactor/Servlet stack, cơ chế cancellation, timeout và việc ứng dụng có chuyển tác vụ sang worker queue hay không. Với công việc dài, nên quản lý bằng một `operationId` có thể tra cứu thay vì dựa vào HTTP connection sống mãi.

Thiết kế một quy trình lập báo cáo thường gồm hai tool:

| Tool | Tính chất | Kết quả tối thiểu |
|---|---|---|
| `start_report` | Khởi tạo job, có idempotency key và quyền thao tác | `operationId`, trạng thái `QUEUED` hoặc `RUNNING` |
| `get_report_status` | Chỉ đọc trạng thái job | `operationId`, `status`, `resultUri` nếu hoàn tất |

Khi stream mất hoặc không thể resume, client hỏi `get_report_status` thay vì tự gọi `start_report` lần nữa. Nếu server chưa hỗ trợ resumption, mẫu job/status vẫn giải quyết tốt nhu cầu đối soát nghiệp vụ.

## 6. Ví dụ Spring AI MCP HTTP Server và Client

### 6.1. Chọn dependency và phiên bản

Đối với ứng dụng Spring Boot, các starter trong nhánh Spring AI có MCP thường gồm:

| Vai trò | Dependency tham khảo | Ghi chú |
|---|---|---|
| MCP Server qua Spring MVC | `org.springframework.ai:spring-ai-starter-mcp-server-webmvc` | Servlet/web MVC, cấu hình transport HTTP phù hợp |
| MCP Server qua WebFlux | `org.springframework.ai:spring-ai-starter-mcp-server-webflux` | Reactive HTTP stack |
| MCP Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Kết nối MCP Server |
| Ứng dụng hội thoại | Starter mô hình tương ứng | Cho `ChatClient` gọi LLM và sử dụng tool |

Import BOM `org.springframework.ai:spring-ai-bom` theo một phiên bản Spring AI đã được xác minh tương thích với Spring Boot và JDK. **Tên starter, property và hỗ trợ stream resumption thay đổi theo bản Spring AI/MCP Java SDK**; các ví dụ cấu hình dưới đây là điểm khởi đầu cho nhánh có tính năng tương ứng. Không tự suy ra chỉ vì thấy SSE trong HTTP response là starter đã có event store và API reconnect.

### 6.2. Cấu hình server Streamable HTTP

Với phiên bản Spring AI có thuộc tính server protocol hỗ trợ `STREAMABLE`, cấu hình tham khảo:

```yaml
# reports-mcp-server/application.yml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: reports-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

Ví dụ chỉ minh họa cách chọn **Streamable HTTP**, **chưa bật cơ chế resume**. Cần kiểm tra tài liệu phiên bản để biết server đang dùng endpoint nào (thường có dạng `/mcp`), có cấp session ID không, có hỗ trợ GET SSE và event resumption không. Nếu SDK yêu cầu đăng ký event store hoặc handler riêng, phải cấu hình theo API được tài liệu xác nhận; không nên tự bịa một property kiểu `resumption.enabled=true` rồi kỳ vọng có tác dụng.

### 6.3. Tool Spring gọi service có trạng thái bền vững

Đối với tác vụ dễ mất kết nối, phần nghiệp vụ nên quản lý job. Đoạn sau là **mẫu Java về ranh giới thiết kế**, trong đó `ReportJobService` và các record được ứng dụng tự định nghĩa:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record StartReportResult(String operationId, String status) {}
record ReportStatusResult(String operationId, String status, String resultUri) {}

@Component
class ReportTools {

    private final ReportJobService jobs;

    ReportTools(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @Tool(description = "Tạo hoặc truy xuất yêu cầu báo cáo theo khóa chống lặp")
    public StartReportResult start_report(
            @ToolParam(description = "Mã yêu cầu duy nhất phía ứng dụng") String requestKey,
            @ToolParam(description = "Mã loại báo cáo được phép tạo") String reportType) {
        // Service kiểm tra quyền và xử lý requestKey theo nguyên tắc idempotency.
        return jobs.startOrGetExisting(requestKey, reportType);
    }

    @Tool(description = "Kiểm tra trạng thái báo cáo theo mã công việc")
    public ReportStatusResult get_report_status(
            @ToolParam(description = "Mã công việc do server cấp") String operationId) {
        return jobs.findAuthorizedStatus(operationId);
    }
}
```

`ReportJobService` là lớp **cần tự triển khai** bằng transaction, database hoặc hàng đợi. Không đưa quyền quyết định idempotency cho LLM: `requestKey` nên do application layer tạo hoặc xác minh, gắn với actor/tenant và tham số nghiệp vụ. Nếu mô hình tự phát sinh khóa mới mỗi lần retry, cơ chế chống lặp sẽ không còn hiệu quả.

Đăng ký các tool cho MCP Server bằng provider:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpReportToolsConfiguration {
    @Bean
    ToolCallbackProvider reportToolCallbacks(ReportTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Những đoạn Java trên chỉ thể hiện **tool orchestration**, không chứa logic event replay ở tầng transport. API đăng ký resumption thực tế cần dựa vào MCP SDK của phiên bản đang dùng; việc tự viết tool không khiến GET `Last-Event-ID` hoạt động.

### 6.4. Cấu hình MCP Client

Tại ứng dụng `support-assistant`, cấu hình kết nối theo dạng thường gặp của Spring AI:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            reports:
              url: http://localhost:8081
```

`url`, endpoint và thuộc tính session cần được đối chiếu với starter đúng phiên bản. Một số cấu hình cho phép chỉ định riêng path MCP, timeout, xác thực và HTTP transport client; nếu thiếu chúng, hãy bổ sung bằng những extension point được SDK hỗ trợ. **`type: SYNC` không có nghĩa không thể dùng SSE**; mô hình thực thi API và kiểu phản hồi transport là hai trục khác nhau.

Khi đã đưa callback MCP vào `ChatClient`, ứng dụng có thể yêu cầu mô hình chọn `get_report_status` hoặc `start_report`; việc xử lý lỗi kết nối vẫn cần nằm ở MCP Client/host và service. Không để mô hình tuyên bố “báo cáo đã hoàn tất” nếu chỉ nhận progress 75% hoặc một HTTP 200 nhưng chưa có kết quả cuối.

## 7. Chính sách reconnect, retry và idempotency phía client

### 7.1. Quy tắc quyết định sau disconnect

| Điều kiện quan sát | Hành động của client | Lý do |
|---|---|---|
| Có JSON-RPC response cuối của tool | Hoàn tất request và lưu kết quả | Đã có xác nhận ở cấp MCP |
| Mất SSE sau event ID, server hỗ trợ resume | Reconnect bằng đường đi SDK hỗ trợ và `Last-Event-ID` | Lấy event bị bỏ lỡ mà không gọi lại tool |
| Mất SSE, server không hỗ trợ resume | Trả trạng thái chưa rõ; tra cứu trạng thái nghiệp vụ nếu có | Không thể kết luận kết quả từ transport |
| Session không còn hợp lệ | Reinitialize và khám phá capability mới; đối soát call cũ | Session mới không tự khôi phục công việc cũ |
| Tool chỉ đọc, không có hiệu ứng phụ | Có thể retry có giới hạn với cùng tham số sau khi đánh giá lỗi | Retry đọc thường dễ chấp nhận hơn |
| Tool ghi hoặc không biết tính idempotent | Tra cứu `operationId`, dùng cùng idempotency key nếu phải retry | Tránh phát sinh giao dịch trùng |
| Lỗi `401`/`403` | Sửa quyền/xác thực thay vì retry hàng loạt | Lỗi quyền không khắc phục bằng reconnect |

### 7.2. Backoff và ngân sách retry

Một chiến lược chung cho retry có thể gồm **exponential backoff có jitter**, số lần retry tối đa, timeout tổng cho cả chuỗi và ngừng khi nhận lỗi không thể retry. Ví dụ minh họa cho lỗi kết nối tạm thời với một **tool chỉ đọc**:

| Lần thử tiếp theo | Khoảng chờ minh họa trước jitter | Điều kiện |
|---|---|---|
| 1 | 250 ms | Chỉ khi lỗi mạng/5xx mang tính tạm thời |
| 2 | 500 ms | Request vẫn còn trong ngân sách thời gian |
| 3 | 1.000 ms | Dừng nếu vượt giới hạn hoặc nhận 401/403 |

Đây là chính sách ứng dụng minh họa, không phải giá trị mặc định của Spring AI SDK. Retry phải dựa trên **kết quả phân loại lỗi và tính chất tool**, không dựa vào việc thấy exception nào cũng gửi lại `tools/call`.

### 7.3. Resume event không đồng nghĩa retry nghiệp vụ

Với một tool ghi, có ba thao tác khác nhau:

1. **Reconnect SSE:** mở lại kênh nhận theo event ID; mục tiêu là lấy kết quả đã gửi hoặc đang được gửi.
2. **Query status:** gọi công cụ đọc trạng thái dựa trên operation ID; mục tiêu là biết công việc đã thực thi đến đâu.
3. **Retry command:** đề nghị thực thi lại nghiệp vụ; chỉ được thực hiện khi có bằng chứng an toàn hoặc khóa idempotency được service bảo đảm.

Một sơ đồ vận hành có thể cho phép bước 1 hoặc bước 2, nhưng hạn chế bước 3. Lưu ý session MCP không phải idempotency key, và JSON-RPC request ID cũng không tự bảo đảm chống gọi lặp.

## 8. Bảo mật và tính nhất quán khi khôi phục SSE

### 8.1. Xác thực lại trên mỗi kết nối

HTTP GET dùng để resume là **một request mạng mới**. Server phải áp dụng xác thực và phân quyền như các request khác, kể cả khi client gửi đúng `Mcp-Session-Id` và `Last-Event-ID`. Hai header đó không phải bằng chứng danh tính.

Các yêu cầu quan trọng:

- Sử dụng HTTPS khi kết nối qua mạng; cấu hình kiểm tra `Origin` hợp lệ với MCP HTTP server, hạn chế rủi ro DNS rebinding.
- Kiểm tra phiên/token, actor và tenant trước khi truy xuất event store.
- Không dùng event ID dễ đoán làm cơ chế cấp quyền. Nếu một ID bị lộ, người ngoài vẫn không được phép đọc event.
- Giới hạn và bảo vệ payload lưu trong event store, đặc biệt nếu chứa thông tin khách hàng, credentials hoặc dữ liệu công cụ nhạy cảm.
- Ngăn replay chéo luồng: event thuộc session/người dùng A không được phát vào stream của B.
- Không ghi nguyên token/session ID, tham số nhạy cảm hay toàn bộ SSE payload vào access log thông thường.

### 8.2. Scale nhiều replica

Với hai pod Spring Boot sau load balancer, một SSE stream có thể do pod A xử lý nhưng reconnect lại đến pod B. Nếu event store nằm trong RAM của pod A, pod B sẽ không thể phát lại các event cũ. Có hai hướng thiết kế:

| Phương án | Ưu điểm | Rủi ro hoặc điều kiện |
|---|---|---|
| Sticky session/định tuyến về instance gốc | Ít thay đổi kiến trúc khi server còn sống | Không khôi phục được nếu instance gốc chết; vẫn cần TTL và kiểm soát quyền |
| Event store dùng chung có phạm vi rõ ràng | Có thể resume qua replica nếu SDK/ứng dụng hỗ trợ | Cần nhất quán thứ tự, giới hạn bộ nhớ, lưu trữ an toàn và quản lý session |

Không mặc định rằng Redis hoặc DB tự khiến Spring AI hỗ trợ resumption. **Transport SDK phải biết cách đọc/ghi event store đó** theo API của phiên bản, và ứng dụng vẫn cần kiểm thử khi load balancer chuyển replica.

### 8.3. Quan sát và cảnh báo

Để điều tra kết nối ngắt, nên theo dõi các chỉ số tách biệt:

- `mcp_http_requests_total` theo method/status/endpoint (nhãn do đội dự án tự định nghĩa).
- Số SSE stream đang mở, số stream bị đóng trước response cuối và thời gian tồn tại stream.
- Số lần reconnect, tỉ lệ resume thành công, lỗi không tìm thấy event ID, event đã hết TTL.
- Tỉ lệ session hết hạn, lỗi `401`/`403`, `404` và `405` khi client yêu cầu GET SSE.
- Thời gian xử lý tool và trạng thái nghiệp vụ thực tế, bao gồm các lệnh đang chạy khi client mất kết nối.

Các tên metric trên chỉ là **gợi ý đặt tên**, không phải metric được Spring AI xuất tự động. Dùng correlation ID ở application logging để ghép trace HTTP, JSON-RPC, tool call và operation ID, nhưng bảo vệ những định danh chứa thông tin nhạy cảm.

## 9. Thực hành: mô phỏng đứt kết nối và khôi phục

### 9.1. Chuẩn bị môi trường

Chạy `reports-mcp-server` qua HTTP và `support-assistant` qua MCP Client. Dùng một tool đọc nhanh như `get_report_status` để kiểm tra cơ bản, sau đó dùng một tool mô phỏng tác vụ dài hoặc trả event tiến độ nếu SDK hỗ trợ. Nếu chưa có event store/resumption trong phiên bản Spring AI đang dùng, **thực hiện nhánh không resume**, quan sát lỗi và dùng status tool để đối soát; không giả tạo hành vi resume.

Đối chiếu endpoint thực tế được starter công bố trước khi thử raw HTTP. Các ví dụ sau giả sử MCP endpoint là `http://localhost:8081/mcp` và client/server hỗ trợ protocol version minh họa `2025-03-26`.

**Bước 1 — Initialize qua HTTP:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"resume-lab","version":"1.0"}}}'
```

Ghi nhận phiên bản protocol được thương lượng và `Mcp-Session-Id` nếu có. Hoàn tất khởi tạo bằng `notifications/initialized`, sau đó gọi `tools/list` qua POST trước khi gọi tool. Khi raw HTTP, phải gửi đúng header `MCP-Protocol-Version` và session header theo quy tắc của server.

**Bước 2 — Gọi tool qua POST:**

```http
POST /mcp HTTP/1.1
Host: localhost:8081
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-03-26
Mcp-Session-Id: <chi-them-neu-server-da-cap>

{"jsonrpc":"2.0","id":42,"method":"tools/call","params":{"name":"get_report_status","arguments":{"operationId":"RPT-42"}}}
```

Đừng chép nguyên placeholder session header nếu server không dùng session; thay `operationId` bằng mã có thật trong dữ liệu thử nghiệm. Dùng MCP Inspector hoặc MCP Client SDK khi cần xem schema và parse SSE tự động.

**Bước 3 — Tạo lỗi có kiểm soát:** đóng kết nối client giữa SSE stream sau một event, hoặc cấu hình proxy thử nghiệm đóng kết nối sớm. Không tắt toàn bộ server nếu mục tiêu kiểm tra **resume khi server vẫn còn event**; tắt server là kịch bản riêng để kiểm tra mất session và khôi phục sau restart.

**Bước 4 — Tiếp tục nếu được hỗ trợ:** nếu SDK/server có lưu event ID và hỗ trợ khôi phục, dùng cơ chế reconnect của SDK hoặc request GET kèm `Last-Event-ID` đã lưu. Ví dụ giao thức:

```http
GET /mcp HTTP/1.1
Host: localhost:8081
Accept: text/event-stream
Last-Event-ID: run-42-001
MCP-Protocol-Version: 2025-03-26
Mcp-Session-Id: <chi-them-neu-server-da-cap>
```

Một `GET` trả `405 Method Not Allowed` có thể chỉ có nghĩa server không cung cấp GET stream. Nếu server hỗ trợ GET nhưng không thể replay ID cũ, ghi lại mã lỗi và mô tả từ SDK; **không tự suy đoán** rằng mọi server phải trả cùng một mã HTTP cho trường hợp này.

**Bước 5 — Đối soát nghiệp vụ:** kiểm tra trạng thái job `RPT-42` bằng công cụ đọc hoặc dịch vụ backend. Nếu kết quả hoàn thành nhưng MCP response bị mất, ứng dụng nên thông báo trạng thái xác thực từ service và không tạo lại job khi không cần.

### 9.2. Ma trận kiểm thử tối thiểu

| Kịch bản | Cách gây lỗi | Kết quả mong đợi |
|---|---|---|
| JSON response hoàn tất | Tool trả nhanh | Client đọc được JSON-RPC response, không cần SSE resume |
| SSE không đứt | Tool có stream, server hỗ trợ | Event đúng thứ tự, response cuối đúng JSON-RPC ID |
| SSE đứt, có resumption | Cắt stream sau event đầu, server giữ event | GET `Last-Event-ID` nhận những event còn thiếu và response nếu còn trong retention |
| SSE đứt, không hỗ trợ | Server không có event store/GET stream | Client báo chưa rõ, dùng tool tra trạng thái hoặc retry có điều kiện |
| Đứt sau khi tool ghi hoàn tất | Cắt response trước client nhận | Không tạo trùng giao dịch; đối soát bằng operation ID/idempotency |
| Session hết hạn | Dùng session ID cũ | Reinitialize, kiểm tra lại quyền/capability trước request mới |
| Event ID sai/thuộc user khác | Gửi `Last-Event-ID` không thuộc phiên hiện tại | Server không phát lộ event, từ chối hoặc thông báo không thể resume |
| Server restart | Restart giữa stream | Khôi phục nếu state và event store vẫn còn và SDK hỗ trợ; nếu không, chuyển sang đối soát |
| Proxy đóng idle SSE | Hạ timeout idle, để stream im lặng | Phát hiện disconnect, reconnect trong ngân sách; cấu hình proxy nếu phù hợp |
| GET SSE không được hỗ trợ | Gửi GET tới server chỉ hỗ trợ POST | `405` là tình huống hợp lệ; POST tools vẫn hoạt động |

### 9.3. Tiêu chí đánh giá kết quả

Một bài thực hành được xem là đạt khi:

1. Xác minh được `tools/list` và `tools/call` trước khi gây lỗi mạng.
2. Có log/trace cho thấy HTTP connection đóng **trước hoặc sau** JSON-RPC response cuối.
3. Phân biệt chính xác JSON-RPC request ID, SSE event ID, session ID và operation ID.
4. Chứng minh được resume **chỉ khi** SDK/server có hỗ trợ lưu và replay event.
5. Khi không resume được, ứng dụng hiển thị trạng thái chưa xác minh và truy vấn lại trạng thái nghiệp vụ thay vì tự suy đoán.
6. Với tool ghi, mất kết nối không làm tăng số giao dịch nhờ cơ chế idempotency ở service.
7. Không thể truy xuất event bằng session/event ID của người dùng khác.

## 10. Những nhầm lẫn phổ biến và checklist vận hành

### 10.1. Các nhận định dễ sai

- **“Dùng Streamable HTTP là tự có resume.”** Không: cần event ID, event store, hỗ trợ từ server/SDK và xử lý `Last-Event-ID`.
- **“Cứ nhận SSE là nhận được toàn bộ kết quả.”** Không: luồng có thể đóng trước JSON-RPC response cuối.
- **“GET SSE là bắt buộc cho mọi MCP Server.”** Không: server có thể chỉ dùng POST và trả `405` cho GET.
- **“`Mcp-Session-Id` là mã event cuối.”** Không: session ID và SSE event ID phục vụ hai mục đích riêng.
- **“Mất kết nối đồng nghĩa tool đã bị hủy.”** Không: việc hủy hay tiếp tục phụ thuộc implementation và trạng thái backend.
- **“Retry `tools/call` luôn an toàn.”** Không: tool ghi có thể đã thực thi; cần đối soát/idempotency.
- **“Resume đảm bảo exactly-once cho lệnh nghiệp vụ.”** Không: resume chỉ liên quan phát lại thông điệp, không thay thế transaction hoặc chống lặp.
- **“Có `Last-Event-ID` thì có thể bỏ xác thực.”** Không: GET resume là request mới và phải được kiểm soát quyền đầy đủ.

### 10.2. Checklist trước khi triển khai

| Câu hỏi | Bằng chứng cần xác minh |
|---|---|
| Server có thực sự hỗ trợ Streamable HTTP và SSE không? | Tài liệu phiên bản, `Content-Type` và initialize/tools call thành công |
| Có hỗ trợ GET SSE/resumption hay không? | API SDK, cấu hình event store và thử reconnect với `Last-Event-ID` |
| Event store lưu ở đâu, TTL bao lâu? | Thiết kế retention, quota, giám sát lưu trữ và trường hợp server restart |
| Session được quản lý như thế nào? | Quy trình cấp/hết hạn `Mcp-Session-Id`, hành vi khi 404 hoặc session mất |
| Kết nối bị cắt trước response cuối sẽ xử lý thế nào? | Quyết định resume, query trạng thái hoặc báo chưa rõ |
| Tool nào được phép retry? | Danh sách read-only/idempotent, ngân sách retry và chính sách lỗi |
| Có phát lại chéo user/tenant/stream không? | Kiểm thử phân quyền trên endpoint GET, event ID và session |
| Có đo được tỷ lệ kết nối ngắt không? | HTTP/SSE metrics, correlation ID và trạng thái job thực tế |
| `ChatClient` phản hồi thế nào khi tool chưa rõ kết quả? | Không khẳng định thành công/thất bại khi chưa có bằng chứng |

Điểm quan trọng nhất của xử lý đứt kết nối là **giữ tách biệt trạng thái truyền thông và trạng thái nghiệp vụ**. Trong Spring AI MCP qua HTTP, SSE resumption có thể giúp client lấy lại các thông điệp đã bỏ lỡ **khi server và SDK thực sự hỗ trợ**, nhưng không bảo đảm giao dịch chỉ thực thi một lần. Kết hợp xác thực mỗi request, quản lý session, lưu event có kiểm soát, idempotency và công cụ tra cứu trạng thái sẽ giúp ứng dụng MCP Server/Client ứng xử đúng ngay cả khi mạng không ổn định.
