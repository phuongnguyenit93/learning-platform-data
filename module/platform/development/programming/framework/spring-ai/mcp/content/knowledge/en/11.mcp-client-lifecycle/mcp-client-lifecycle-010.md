# Đóng client, phiên kết nối và tiến trình con khi ứng dụng dừng

Trong **Spring AI MCP** (**Model Context Protocol**), việc kết nối thành công tới MCP Server chỉ là nửa đầu của quản lý vòng đời. Nửa còn lại là **đóng kết nối đúng cách khi ứng dụng dừng**, đặc biệt nếu MCP Client mở HTTP stream, duy trì session trên MCP Server hoặc khởi chạy MCP Server **STDIO dưới dạng tiến trình con**.

Nếu chỉ dừng web server mà để tiến trình con tiếp tục sống, hệ thống vẫn có thể giữ file handle, bộ nhớ và quyền truy cập không còn cần thiết. Nếu đóng transport khi một lời gọi tool ghi dữ liệu đang chạy, host có thể không biết giao dịch đã thành công chưa. Nếu client có cơ chế kết nối lại, nó thậm chí có thể mở một phiên mới đúng lúc ứng dụng đang shutdown.

Bài học thuộc chương **Xây dựng MCP Client và quản lý vòng đời** của module **SPRING_AI_MCP**. Chúng ta sẽ thiết kế quy trình kết thúc có giới hạn thời gian, tách biệt việc **ngừng nhận công việc mới**, **hoàn tất hoặc hủy công việc đang chạy**, **đóng MCP Client**, **kết thúc session**, **đóng transport** và **thu hồi tiến trình con**. Các nguyên tắc áp dụng cho ứng dụng **ChatClient**, tools/resources/prompts, transport **STDIO** hoặc **Streamable HTTP**, có kiểm soát quyền và kiểm thử lỗi.

**Nguyên tắc trung tâm:** **client**, **session**, **transport** và **process** là những tài nguyên khác nhau. Gọi một phương thức close không tự động chứng minh tất cả đã được thu hồi; phải biết ai sở hữu tài nguyên, trách nhiệm đóng và hành vi thực tế của phiên bản SDK.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt vòng đời **MCP Client**, **MCP session**, **STDIO child process**, **HTTP connection/SSE** và **Spring ApplicationContext**.
2. Thiết kế trình tự **drain → close → release** để không từ chối công việc đang chạy một cách tùy tiện.
3. Sử dụng **SmartLifecycle**, **DisposableBean** hoặc **@PreDestroy** của Spring Boot phù hợp với quyền sở hữu tài nguyên.
4. Đóng HTTP MCP Client mà không xóa nhầm phiên của người dùng khác; hiểu cách **DELETE với Mcp-Session-Id** hoạt động nếu MCP Server hỗ trợ.
5. Đóng MCP Client qua STDIO, xử lý stdin/stdout/stderr và kết thúc đúng tiến trình con do ứng dụng sở hữu.
6. Thiết kế deadline, timeout, cancellation và retry của tools/call, bao gồm tool có tác dụng phụ.
7. Ngăn reconnect và tool call mới được tạo sau khi ứng dụng bắt đầu shutdown.
8. Kiểm thử rò rỉ process, session, stream, task và executor.
9. Quan sát và ghi log shutdown mà không tiết lộ token hoặc dữ liệu tool nhạy cảm.

## 2. Tình huống: trợ lý kết nối hai MCP Server

Một ứng dụng **warehouse-assistant** viết bằng Spring Boot dùng Spring AI **ChatClient** để trả lời câu hỏi quản lý kho. Ứng dụng kết nối:

- **local-docs-mcp** qua **STDIO**, chạy bằng một executable/JAR do host khởi động, cung cấp **resources/read** cho tài liệu cục bộ được phép.
- **inventory-mcp** qua **Streamable HTTP**, chạy trên dịch vụ mạng, cung cấp **tools/list**, **tools/call** và có thể cấp session được quản lý phía server.

Một request có thể đọc resource hoặc gọi tool **get_stock**, **reserve_stock**. Trong lúc request chạy, nền tảng yêu cầu dừng ứng dụng để triển khai phiên bản mới.

~~~mermaid
flowchart LR
    USER["Người dùng"] --> API["Spring Boot API"]
    API --> CHAT["Spring AI ChatClient"]
    CHAT --> CALLBACKS["MCP ToolCallbacks / Host adapter"]
    CALLBACKS --> LOCAL["MCP Client STDIO"]
    CALLBACKS --> REMOTE["MCP Client HTTP"]
    LOCAL <-->|"stdin / stdout"| PROC["local-docs-mcp child process"]
    REMOTE <-->|"HTTP / SSE"| SERVER["inventory-mcp service"]
    SERVER --> DB[("Inventory DB")]
    API -.->|"Application shutdown"| LIFECYCLE["Shutdown coordinator"]
    LIFECYCLE -.-> LOCAL
    LIFECYCLE -.-> REMOTE
~~~

Nếu dừng không có quy trình, các lỗi sau có thể xuất hiện:

| Triệu chứng | Nguyên nhân khả dĩ | Tác động |
|---|---|---|
| Host đã thoát nhưng JAR MCP Server còn chạy. | Host không thu hồi child process hoặc process tạo tiến trình con khác. | Tốn RAM, giữ quyền và lock file. |
| HTTP connection/SSE vẫn mở. | Không đóng stream hoặc client pool. | Shutdown chậm, connection leak. |
| Server giữ session không còn dùng. | Client không kết thúc phiên khi server hỗ trợ hoặc chết đột ngột. | Giữ cache/subscription/session state tới khi hết hạn. |
| Lệnh reserve_stock đã ghi DB nhưng host báo timeout. | Response bị mất trong lúc dừng. | Nguy cơ retry trùng. |
| Client đóng xong lại tự reconnect. | Scheduler/retry loop không biết trạng thái shutdown. | Mở tài nguyên mới khi hệ thống đang dừng. |
| Bean cleanup vừa close vừa force-kill. | Không xác định owner và thiếu idempotency. | Race, log khó hiểu và kết thúc process quá sớm. |

Mục tiêu không phải bảo đảm mọi shutdown đều graceful: crash, mất điện hoặc SIGKILL vẫn có thể xảy ra. Mục tiêu là **kết thúc best-effort có giới hạn, an toàn khi gọi lặp lại và có thể quan sát**.

## 3. Phân biệt tài nguyên và quyền sở hữu

Trước khi viết code, cần lập danh sách mọi tài nguyên mà host tạo trong quá trình khởi động.

| Tài nguyên | Ai thường tạo? | Ai đóng? | Tiêu chí xác minh |
|---|---|---|---|
| **MCP Client object** | Spring AI auto-configuration hoặc ứng dụng. | Bean/manager sở hữu client. | Không còn request mới, client đóng đúng API. |
| **MCP session** | MCP Server có session tạo khi initialize. | Client/server phối hợp qua cơ chế protocol hỗ trợ. | Session được kết thúc hoặc hết hạn theo chính sách. |
| **HTTP transport** | MCP SDK và HTTP client. | Owner của transport/pool. | Streams và pool chuyên dụng được đóng. |
| **SSE stream/notification handler** | MCP Client hoặc host. | Component tạo stream/listener. | Không còn consumer và callback tạo request mới. |
| **STDIO child process** | Host hoặc transport khởi chạy. | Thành phần thực sự sở hữu process. | PID kết thúc, pipe/reader được dọn. |
| **Tool requests đang chạy** | ChatClient/ToolCallback/MCP Client. | Request coordinator theo dõi và drain/cancel. | Hoàn tất hoặc được phân loại UNKNOWN/FAILED. |
| **Reconnect/refresh scheduler** | Host/client. | Owner của scheduled jobs. | Không tái tạo kết nối trong lúc closing. |
| **Shared HTTP pool/executor** | ApplicationContext/shared infrastructure. | Owner chung, không nhất thiết từng MCP Client. | Không phá các dịch vụ còn sử dụng. |
| **Caches** | Host/callback provider. | Cache owner. | Không dùng snapshot thuộc phiên/tenant cũ. |

Một số Spring AI starter hoặc MCP Java SDK **tự đóng client và transport khi bean bị hủy**. Nếu dùng auto-configuration, cần kiểm tra cơ chế sở hữu thực tế của phiên bản đang chạy trước khi viết thêm shutdown hook. Đóng một client từ nhiều owner khác nhau chỉ an toàn nếu close idempotent và các bước không cạnh tranh.

### 3.1. Session khác connection

Trong Streamable HTTP, một **MCP session** có thể kéo dài qua nhiều POST, còn từng request HTTP có thể dùng các TCP connection khác nhau. Ngược lại, một HTTP keep-alive connection có thể phục vụ nhiều request mà không đồng nghĩa có session MCP.

Trong STDIO, client/server thường trao đổi qua các pipe liên kết với một process sống lâu. Khi process thoát, transport không thể tiếp tục giao tiếp; nhưng **đóng đối tượng Java MCP Client** có thực sự dừng process hay không phụ thuộc SDK và owner.

### 3.2. ChatClient khác MCP Client

**ChatClient** điều phối model và tool callbacks. Kết thúc một lượt hội thoại không nhất thiết đóng MCP Client dùng chung giữa nhiều request. Khi toàn ứng dụng dừng, phải bảo đảm ChatClient không tiếp tục tạo lời gọi cần dùng MCP Client đã được đóng.

Một model có thể phát **tool call thứ hai** trong khi application shutdown đã bắt đầu. Vì vậy cần đặt **admission gate** tại request coordinator/ToolCallback, chứ không chỉ đóng transport ở cuối.

## 4. State machine cho vòng đời client

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Tạo transport
    CONNECTING --> READY: Initialize thành công
    CONNECTING --> FAILED: Handshake lỗi
    READY --> RECONNECTING: Mất kết nối bất ngờ
    RECONNECTING --> READY: Reconnect thành công
    RECONNECTING --> FAILED: Hết retry
    READY --> DRAINING: Shutdown
    RECONNECTING --> DRAINING: Shutdown
    FAILED --> DRAINING: Shutdown
    DRAINING --> CLOSING: Hoàn tất hoặc hết deadline
    CLOSING --> CLOSED: Cleanup hoàn tất
    CLOSED --> [*]
~~~

Các trạng thái:

- **NEW/CONNECTING:** chưa sẵn sàng cho tool call bình thường.
- **READY:** có thể gọi các tính năng đã được capability và policy cho phép.
- **RECONNECTING:** khôi phục sau lỗi ngoài ý muốn, chỉ khi ứng dụng chưa dừng.
- **DRAINING:** từ chối công việc mới; cho request đang chạy một cơ hội kết thúc.
- **CLOSING:** thực hiện protocol cleanup, đóng client/transport, thu hồi process.
- **CLOSED:** hoàn tất hoặc đã ghi nhận giới hạn cleanup; không mở tài nguyên mới.
- **FAILED:** lỗi kết nối, nhưng vẫn cần cleanup tài nguyên còn tồn tại.

**Quy tắc 1 — Shutdown chỉ khởi động một lần.** Dùng **AtomicBoolean.compareAndSet** hoặc state nguyên tử để tránh chạy toàn bộ cleanup khi nhận nhiều tín hiệu dừng.

**Quy tắc 2 — Không có request mới sau khi drain bắt đầu.** Một admission gate đặt trước **tools/call**, **resources/read**, **prompts/get**. Cần phối hợp gate và bộ đếm in-flight bằng cơ chế atomic/lock nhất quán để tránh race “request qua gate nhưng chưa được tính” lúc shutdown nhìn thấy in-flight bằng 0.

**Quy tắc 3 — Một lần close được bắt đầu không đồng nghĩa đã hoàn tất.** Nếu thread thứ hai cũng yêu cầu shutdown, nó có thể chờ kết quả lần đầu qua future/condition thay vì giả định tài nguyên đã đóng.

## 5. Quy trình graceful shutdown theo thứ tự

~~~mermaid
flowchart TD
    A["Nhận tín hiệu dừng"] --> B["Đánh dấu DRAINING"]
    B --> C["Ngừng request/tool call mới"]
    C --> D["Dừng reconnect, refresh, poller"]
    D --> E{"In-flight hoàn tất?"}
    E -- Còn thời gian --> F["Chờ có giới hạn"]
    F --> E
    E -- Đã xong --> G["Protocol cleanup nếu hỗ trợ"]
    E -- Hết hạn --> H["Cancel wait; ghi trạng thái UNKNOWN nếu cần"]
    H --> G
    G --> I["Đóng MCP Client/streams"]
    I --> J["Đóng transport; thu hồi child process"]
    J --> K["Dọn owned executor/cache/telemetry"]
    K --> L["Ghi CLOSED hoặc cleanup incomplete"]
~~~

Trình tự tham khảo:

1. **Đánh dấu DRAINING** trong registry/manager.
2. **Ngừng nhận công việc mới**, bao gồm API ingress và tool callbacks mới được model đề xuất.
3. **Hủy reconnect, polling và scheduled refresh** để không mở tài nguyên mới trong lúc đóng.
4. **Đợi các lời gọi đang chạy** trong một khoảng được cấp.
5. Nếu hết thời gian, **ngừng chờ hoặc gửi cancellation best-effort**, đánh dấu tác vụ chưa có kết quả rõ ràng.
6. **Unsubscribe/session termination** nếu giao thức, SDK và kết nối còn cho phép.
7. **Đóng MCP Client** và những streams/transport thuộc owner.
8. Với STDIO, **đợi child thoát**, terminate và force nếu cần theo chính sách.
9. **Dọn executor/cache và ghi metric**.

Thứ tự cụ thể có thể khác giữa các SDK: **client.close** có thể tự đóng transport và process, hoặc yêu cầu transport còn sống để gửi thông điệp cuối. Ưu tiên **contract sở hữu và API lifecycle đúng phiên bản**, không đóng transport trước khi gửi một thông điệp cần dùng transport đó.

### 5.1. Dùng deadline toàn cục thay vì cộng nhiều timeout

Nếu nền tảng cấp tối đa **25 giây** cho việc dừng, mà code đợi 20 giây cho mỗi bước drain, close client, wait process và shutdown executor, thời gian thực có thể vượt xa ngân sách.

Nên thiết kế một **deadline chung**:

~~~text
T_shutdown = tín hiệu dừng
Ngân sách = 25 giây

0s–1s:   ngừng admission, reconnect và timer
1s–12s:  drain in-flight calls
12s–16s: unsubscribe/session close best-effort
16s–21s: close client/transport
21s–24s: chờ/terminate process nếu cần
24s–25s: verify, metrics, final log
~~~

Các con số chỉ minh họa. Mỗi bước phải nhận **remaining time** của cùng deadline, không bắt đầu lại đồng hồ. Deadline ứng dụng nên nhỏ hơn thời gian kết thúc cưỡng bức của orchestrator/hệ điều hành.

## 6. Điểm đóng trong Spring Boot

Spring Boot gọi lifecycle callbacks khi **ApplicationContext được đóng đúng cách**.

| Cơ chế | Vai trò | Khi dùng |
|---|---|---|
| **SmartLifecycle** | Start/stop theo phase; hỗ trợ stop callback. | Cần chặn công việc mới sớm và điều phối nhiều client. |
| **DisposableBean.destroy()** | Callback hủy bean. | Bean sở hữu trực tiếp client hoặc transport. |
| **@PreDestroy** | Cleanup ở cuối vòng đời bean. | Logic đóng đơn giản, ngắn và có thời hạn. |
| **Bean destroyMethod/AutoCloseable** | Spring gọi cơ chế close theo cấu hình bean. | Tài nguyên có close method riêng. |
| **ContextClosedEvent** | Thông báo ApplicationContext đóng. | Báo cho thành phần khác ngừng tạo task; không thay thế dispose. |
| **server.shutdown: graceful** | Web server dừng nhận request mới và xử lý request đang chạy trong giới hạn. | HTTP host, nhưng không tự đóng MCP child. |

**Không tạo ba callback cùng close một client nếu không có owner/idempotency rõ.** Với các client bean do Spring AI auto-configuration tạo, hãy xác minh cách framework quản lý vòng đời trước khi bổ sung cleanup thủ công.

### 6.1. Graceful HTTP host

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Đây là cấu hình Spring Boot trong các phiên bản hỗ trợ graceful shutdown. Nó **không tự đảm bảo tất cả MCP Client, SSE streams, remote sessions và STDIO children đều đã dừng**. Spring lifecycle phases và deadline của orchestrator phải được phối hợp.

Với một ứng dụng chỉ là STDIO host không có web server, phần graceful HTTP có thể không áp dụng, nhưng việc đóng ApplicationContext và MCP resources vẫn cần thiết.

### 6.2. SmartLifecycle và phase

Thông thường, **phase cao được start muộn hơn và stop sớm hơn phase thấp**, ngoại trừ quan hệ phụ thuộc bean có thể thay đổi thứ tự. Một thiết kế là:

~~~text
Phase cao: chặn ingress, tool admission và reconnect
    ↓
Phase giữa: drain workflows và in-flight tool requests
    ↓
Phase thấp: close MCP Client, transport, process
~~~

Đây là thiết kế của ứng dụng, không phải các phase mặc định được bảo đảm của Spring AI. Nếu việc close cần executor để hoàn tất future, **đừng dừng executor đó trước khi callback/cleanup đã chạy xong**.

### 6.3. Ví dụ @PreDestroy có owner rõ

~~~java
@Component
public final class McpClientShutdownOwner {

    private final ManagedMcpClients clients;
    private final AtomicBoolean closed = new AtomicBoolean(false);

    public McpClientShutdownOwner(ManagedMcpClients clients) {
        this.clients = clients;
    }

    @PreDestroy
    public void stop() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }
        clients.stopAcceptingNewCalls();
        clients.closeAllWithin(Duration.ofSeconds(10));
    }
}
~~~

**ManagedMcpClients là abstraction do ứng dụng tạo**, không phải kiểu Spring AI/MCP SDK mặc định. Mã này trình bày **owner và idempotency**; manager còn phải xử lý drain, reconnect, session và process như các mục tiếp theo. Nếu starter đã tự quản lý close, cần điều chỉnh để không tạo hai owner cạnh tranh.

## 7. Shutdown coordinator của ứng dụng

Một manager hữu ích giữ những thông tin sau:

- Danh sách **client, transport và process do chính manager sở hữu**.
- Bộ đếm **in-flight request** và admission gate.
- **Notification subscriptions, SSE streams và reconnect tasks**.
- **Session ID do server cấp** nếu phiên MCP dùng session.
- **Deadline và chính sách fail-safe**.
- **Kết quả đóng** để logs/metrics/tests kiểm chứng.

### 7.1. Interface minh họa

~~~java
// Application interface minh họa, KHÔNG phải API của MCP SDK.
public interface ManagedMcpConnection {
    String name();
    void rejectNewRequests();
    void stopReconnectAndPolling();
    boolean awaitInFlight(Duration remaining) throws InterruptedException;
    void cancelPendingRequests();
    void unsubscribeBestEffort(Duration remaining);
    void terminateServerSessionBestEffort(Duration remaining);
    void closeClientAndTransport(Duration remaining);
    void stopOwnedProcessIfAny(Duration remaining);
}
~~~

Một implementation cho **STDIO** có thể xử lý pipe/process; implementation cho **Streamable HTTP** xử lý SSE/session/HTTP resources. Với shared HTTP pool, cần owner chung hoặc quản lý reference để không đóng tài nguyên còn được sử dụng.

### 7.2. Coordinator có deadline và idempotency

~~~java
// PSEUDOCODE gần Java.
// remaining(deadline), safely(...) và recordFailure(...)
// là tiện ích phải triển khai, không phải API Spring AI.
public final class McpShutdownCoordinator {

    private final AtomicBoolean shuttingDown = new AtomicBoolean(false);
    private final List<ManagedMcpConnection> connections;

    public McpShutdownCoordinator(List<ManagedMcpConnection> connections) {
        this.connections = List.copyOf(connections);
    }

    public void shutdown(Duration maxDuration) {
        if (!shuttingDown.compareAndSet(false, true)) {
            return;
        }

        long deadline = System.nanoTime() + maxDuration.toNanos();

        for (var connection : connections) {
            safely(connection.name(), "reject",
                connection::rejectNewRequests);
            safely(connection.name(), "stopReconnect",
                connection::stopReconnectAndPolling);
        }

        for (var connection : connections) {
            try {
                boolean drained =
                    connection.awaitInFlight(remaining(deadline));
                if (!drained) {
                    connection.cancelPendingRequests();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                connection.cancelPendingRequests();
                break;
            } catch (RuntimeException e) {
                recordFailure(connection.name(), "drain", e);
            }
        }

        for (var connection : connections) {
            safely(() -> connection.unsubscribeBestEffort(
                remaining(deadline)
            ));
            safely(() -> connection.terminateServerSessionBestEffort(
                remaining(deadline)
            ));
            safely(() -> connection.closeClientAndTransport(
                remaining(deadline)
            ));
            safely(() -> connection.stopOwnedProcessIfAny(
                remaining(deadline)
            ));
        }
    }
}
~~~

Đây là **mô tả ý định**, không phải lớp Java có thể copy biên dịch ngay: overload **safely**, helper **remaining** và logging cần được triển khai. Code thật cần bảo đảm:

1. **remaining(deadline)** không âm.
2. Mọi hoạt động blocking có thời hạn hoặc có lối thoát.
3. Lỗi của một client không ngăn cleanup của client khác khi an toàn.
4. Khi interrupt, code ghi nhận và xử lý cờ interrupt rõ.
5. Nếu nhiều client độc lập, có thể cleanup song song trong ngân sách chung, tránh race với shared resources.
6. Khi một shutdown đã bắt đầu nhưng chưa xong, caller thứ hai không nên coi tài nguyên đã closed chỉ vì cờ đã bật.

### 7.3. Báo thành công dựa trên trạng thái cuối

Một log kiểu **client.close returned** chưa chứng minh child process đã thoát hoặc HTTP SSE stream đã đóng. Định nghĩa thành công bằng tiêu chí quan sát: **request mới bị chặn, không còn stream thuộc sở hữu, client đã closed, process exited**. Nếu hết deadline mà process vẫn sống, ghi rõ **forced termination/cleanup incomplete**.

## 8. Đóng MCP Client STDIO và thu hồi child process

Với STDIO, MCP Client thường khởi chạy server bằng command/arguments và trao đổi JSON-RPC qua **stdin/stdout** của child process; **stderr** được dành cho log. Hành vi của client.close phụ thuộc **SDK có sở hữu process và tự chờ exit hay không**.

### 8.1. Thứ tự đóng mong muốn

~~~mermaid
sequenceDiagram
    autonumber
    participant APP as Spring Boot Host
    participant M as MCP Client Manager
    participant T as STDIO Transport
    participant P as MCP Child Process
    APP->>M: Begin shutdown
    M->>M: Reject new calls, stop retry
    M->>M: Drain/timeout in-flight
    M->>T: Close theo SDK owner API
    T->>P: Close stdin / EOF nếu phù hợp
    P-->>T: Process exit nếu xử lý EOF
    T-->>M: Streams/process completion
    alt Child không thoát trong grace deadline
        M->>P: Terminate nếu process thuộc sở hữu
        P-->>M: Exit hoặc forced termination
    end
    M-->>APP: Cleanup result
~~~

Đóng đầu ghi **stdin** của child có thể gửi EOF và khiến server thoát nếu server được viết để kết thúc khi hết input. Nhưng **không có bảo đảm mọi MCP Server thoát ngay khi EOF**; nó có thể còn thread, scheduled jobs hoặc tác vụ nền.

Nếu **MCP SDK khởi chạy child**, ưu tiên API close của SDK trước. Không tự tạo ProcessBuilder thứ hai, cũng không tự đóng pipe mà SDK còn đang dùng.

### 8.2. Không trộn stderr vào stdout MCP

Trong shutdown, nếu MCP Server in:

~~~text
[SAI - stdout]
Shutting down MCP Server...
{"jsonrpc":"2.0","id":42,"result":{...}}
~~~

client có thể đọc dòng chẩn đoán như JSON-RPC, báo parse error. **stdout là kênh protocol**; log của child nên đi tới **stderr** hoặc sink riêng. Không bật **redirectErrorStream(true)** trong ProcessBuilder nếu stdout được dùng làm protocol.

~~~java
ProcessBuilder builder = new ProcessBuilder(
    "java", "-jar", "/opt/mcp/local-docs-mcp.jar"
);

builder.redirectErrorStream(false);
builder.redirectError(ProcessBuilder.Redirect.INHERIT);

Process process = builder.start();
// Minh họa khi ứng dụng sở hữu process.
// Nếu MCP SDK đã tạo process, KHÔNG start thêm process mới.
~~~

Đây là ví dụ **phân tách stderr**, chưa phải một MCP STDIO transport hoàn chỉnh.

### 8.3. Terminate process do chính ứng dụng sở hữu

~~~java
void stopOwnedProcess(Process child) {
    if (child == null || !child.isAlive()) {
        return;
    }

    // Ưu tiên cho SDK đóng MCP transport/stdin trước.
    try {
        if (child.waitFor(3, TimeUnit.SECONDS)) {
            return; // Child đã thoát tự nhiên.
        }

        child.destroy(); // Yêu cầu kết thúc.
        if (child.waitFor(2, TimeUnit.SECONDS)) {
            return;
        }

        child.destroyForcibly();
        if (!child.waitFor(2, TimeUnit.SECONDS)) {
            recordIncompleteTermination(child.pid());
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        child.destroy();
        recordInterruptedShutdown(child.pid());
    }
}
~~~

Các hàm **record...** là của ứng dụng và đoạn code chỉ minh họa process termination. Trong production, phải tính thời gian theo **deadline chung**, không cộng 3 + 2 + 2 giây cho từng process rồi vượt ngân sách. Hành vi cụ thể của destroy/destroyForcibly còn phụ thuộc hệ điều hành và Java runtime.

**Chỉ terminate process được xác minh thuộc sở hữu.** Nếu MCP Server là daemon dùng chung, việc client đóng không đồng nghĩa được dừng daemon. Không chạy lệnh kill tất cả java.exe hay tiến trình có tên chứa mcp.

### 8.4. Child có thể tạo process khác

Đóng một process cha không luôn chấm dứt mọi subprocess. Với Java, **ProcessHandle.descendants()** có thể giúp kiểm tra, nhưng phải xác minh quan hệ sở hữu, tránh race và không dừng process bên ngoài. Với yêu cầu nghiêm ngặt, nên dùng OS process group, Windows Job Object hoặc container process isolation khi nền tảng hỗ trợ.

Ngoài process còn phải thu hồi:

- Pipe stdin gửi JSON-RPC.
- Thread/subscriber đọc stdout.
- Consumer đọc stderr nếu có.
- Pending request map và notification listeners.
- Scheduled jobs của transport.

Đừng giữ một lock rồi chờ reader thread nếu reader cần lock đó để thoát, vì dễ deadlock.

## 9. Đóng MCP Client Streamable HTTP và session

Với **Streamable HTTP**, client dùng HTTP POST tới endpoint MCP; response có thể là JSON hoặc SSE theo method/transport. Một số server quản lý **MCP session**, một số chạy **stateless**.

### 9.1. Server cấp Mcp-Session-Id

Một MCP Server có session có thể cấp header **Mcp-Session-Id** trong initialize response. Client giữ ID do server cấp và gửi theo yêu cầu giao thức ở các request sau.

Trong phiên bản giao thức hỗ trợ session termination, client có thể yêu cầu xóa session qua **HTTP DELETE** tới MCP endpoint, mang **Mcp-Session-Id**, **nếu server hỗ trợ**. Ví dụ:

~~~http
DELETE /mcp HTTP/1.1
Host: inventory.example.org
Mcp-Session-Id: session-id-do-server-cap
MCP-Protocol-Version: 2025-06-18
Authorization: Bearer <token-hop-le>
~~~

Phiên bản **2025-06-18** chỉ minh họa, không khẳng định mới nhất. Đây **không phải bảo đảm mọi MCP Server đều triển khai DELETE**. Một server có thể trả **405 Method Not Allowed** nếu không cho phép client chủ động kết thúc session. Trường hợp **404** có thể là session không còn tồn tại, hết hạn hoặc ID không hợp lệ. Cần xử lý theo contract và không lộ session ID/token trong log.

**Mcp-Session-Id không phải access token.** Không dùng quyền của người khác để xóa session và không tạo ID giả cho server stateless.

### 9.2. Trình tự đóng HTTP client

1. Ngừng tạo tools/call, prompts/get, resources/read mới.
2. Drain/cancel POST đang chạy theo deadline.
3. Nếu đã đăng ký resource subscription và kết nối còn hợp lệ, gửi **resources/unsubscribe** best-effort theo SDK.
4. Dừng/đóng SSE streams và notification consumers mà client sở hữu.
5. Yêu cầu kết thúc MCP session nếu server cấp ID và hỗ trợ cơ chế DELETE.
6. Đóng client transport/HTTP resources do ứng dụng sở hữu.
7. Xóa session ID, cached capabilities/tool metadata và listeners của phiên cũ.

Thứ tự giữa đóng SSE stream và DELETE phụ thuộc đường truyền cần thiết của SDK; **không đóng toàn bộ transport trước khi gửi DELETE** nếu muốn request đó tới server. Trong một số SDK, client.close có thể tự thực hiện toàn bộ quy trình.

### 9.3. Session khác connection pool

**Đóng session MCP** không nhất thiết đóng toàn bộ **HTTP connection pool** nếu pool dùng chung bởi các service khác. Ngược lại, đóng pool trước session cleanup có thể khiến DELETE không gửi được.

~~~text
MCP Client A ─┐
              ├─ Shared HTTP client/pool ─ các service khác
MCP Client B ─┘

Đóng A → cleanup requests/session của A
Đóng B → cleanup requests/session của B
Đóng pool → chỉ owner chung thực hiện khi không còn consumer
~~~

Cách tổ chức thật phụ thuộc transport SDK và WebClient/HttpClient đã cấu hình. Không tự close một shared resource tại mỗi lời gọi session.close.

### 9.4. Stateless Streamable HTTP

Server stateless thường không cấp **Mcp-Session-Id**. Khi đó shutdown tập trung vào:

- Ngừng request mới, retry và polling.
- Drain/cancel các HTTP POST đang chạy.
- Đóng SSE response/GET stream nếu mode có hỗ trợ.
- Đóng MCP Client, transport và HTTP pool **do mình sở hữu**.
- Gỡ callback/listener và cache của kết nối.

**Không phát minh DELETE session** khi server không tạo session. Stateless không có nghĩa không có request chậm: một HTTP POST lâu vẫn cần chính sách shutdown.

## 10. In-flight tool calls: drain, cancel, unknown

Khi ứng dụng dừng, tool call có thể chưa gửi, đang truyền, backend đang xử lý, đã commit, đang chờ response hoặc đang được ChatClient đưa vào câu trả lời.

| Loại công việc | Ví dụ | Chính sách khi dừng |
|---|---|---|
| **Đọc/idempotent** | get_stock, resources/read, prompts/get. | Cho hoàn tất trong grace; nếu hết hạn có thể cancel và báo chưa có dữ liệu. |
| **Ghi có idempotency** | reserve_stock với transaction/key. | Có thể truy vấn trạng thái, retry cùng key sau restart nếu chính sách cho phép. |
| **Ghi không idempotent** | confirm_dispatch không có chống trùng. | Không tự retry khi response mất; cần reconciliation. |
| **Job dài** | Tổng hợp báo cáo nhiều phút. | Dùng job ID và backend bền vững thay vì giữ lời gọi vô hạn. |
| **Subscription/stream** | resources/subscribe, GET SSE. | Unsubscribe/đóng consumer và listener đúng API. |

### 10.1. Cancellation không phải rollback

~~~text
T0: Host gửi reserve_stock(SKU-18, 5)
T1: MCP Server commit thành công trong database
T2: Host bắt đầu shutdown
T3: HTTP stream đóng trước khi host nhận response
T4: Người dùng không có kết quả xác nhận
T5: Người dùng thử lại
~~~

Nếu service không có idempotency key, giao dịch có thể được thực hiện hai lần. **Hủy Future/Mono, đóng HTTP connection hoặc gửi cancellation không chứng minh backend chưa thực thi**.

Với tool có tác dụng phụ, cần:

- **Idempotency key** tạo từ thành phần tin cậy.
- Transaction/lưu kết quả theo key tại backend.
- Operation ID để truy vấn/reconcile sau restart.
- Ngừng retry mù quáng khi trạng thái chưa biết.
- Phân biệt **SUCCEEDED**, **FAILED** và **UNKNOWN**.

### 10.2. MCP cancellation notification

Một số phiên bản MCP có **notifications/cancelled** để báo phía đối tác không còn cần kết quả của request đang chờ, theo cơ chế SDK hỗ trợ. Gửi notification **không buộc backend phải dừng tức thì**, và không phải SDK nào cũng tự phát khi Future bị cancel.

Không gửi cancellation sau khi transport đã đóng; notification cũng có thể mất trong quá trình shutdown. Hệ thống vẫn cần timeout, idempotency và kiểm tra trạng thái giao dịch.

### 10.3. ChatClient có thể tạo tool call mới giữa một hội thoại

~~~text
User → LLM → tool get_stock
           → tool result
           → LLM → tool reserve_stock
           → tool result → final answer
~~~

Nếu shutdown bắt đầu sau get_stock, **reserve_stock mới** phải đi qua admission gate và có thể bị từ chối, dù nó thuộc cùng lượt hội thoại được nhận trước shutdown. Nếu không thể hoàn tất câu trả lời, trả trạng thái gián đoạn phù hợp; không bịa dữ liệu nghiệp vụ.

## 11. Subscriptions, listeners và scheduled tasks

MCP Client không chỉ giữ request-response. Nó có thể giữ:

- **resources/subscribe** và nội dung notification.
- GET SSE hoặc streaming response đang mở.
- Listener cho **notifications/tools/list_changed**, **notifications/resources/list_changed**, **notifications/prompts/list_changed**.
- Refresh scheduler sau notification.
- Reconnect/heartbeat tasks.
- Cache tool callbacks, prompt/resource metadata và capabilities theo session.

Khi shutdown cần:

1. Dừng scheduler sinh request và retry.
2. Đánh dấu cached callbacks/session không còn hợp lệ.
3. **resources/unsubscribe** best-effort nếu có subscription và SDK cho phép.
4. Đóng local subscriptions/SSE consumers.
5. Gỡ listener để không callback vào bean đã destroy.
6. Dọn executor **sau** khi task cleanup cần executor hoàn tất.

**Không tự tạo method unsubscribe cho tools/prompts list_changed**, vì các notification nhóm này không mặc định có subscription per-client cần hủy bằng method riêng.

### 11.1. Ngăn reconnect tự mở client khi đang dừng

Một chuỗi lỗi phổ biến:

~~~text
Client mất kết nối → schedule reconnect sau 2 giây
Shutdown → close client
Timer kích hoạt → tạo client mới → khởi chạy STDIO process mới
~~~

Manager phải kiểm tra trạng thái shutdown cả lúc lập lịch và ngay trước khi kết nối:

~~~java
// Pseudocode, không phải API MCP Java SDK.
void scheduleReconnect() {
    if (shuttingDown.get()) {
        return;
    }

    scheduler.schedule(() -> {
        if (shuttingDown.get()) {
            return;
        }
        connectIfAllowed();
    }, retryDelay);
}
~~~

Ngoài cờ trạng thái, cần synchronization cho quá trình **đăng ký client mới**: một reconnect đã bắt đầu trước shutdown có thể hoàn tất sau khi shutdown quét danh sách client. Nếu không có registration gate, tài nguyên mới có thể không được dọn.

### 11.2. Notification đến muộn

Khi server gửi **prompts/list_changed** đồng thời client đang đóng, một callback có thể chạy và cố gọi prompts/list trên transport đã close. Giải pháp:

- Bỏ qua notification sau DRAINING.
- Hủy refresh tasks đã xếp hàng.
- Không tạo retry mới khi CLOSING.
- Tách expected-on-close errors khỏi lỗi runtime bất thường.
- Gỡ listener/consumer sau khi drain thích hợp.

## 12. Spring AI auto-configuration và MCP SDK ownership

MCP Client trong các phiên bản Spring AI có thể do starter **auto-configure**, do factory tạo hoặc do ứng dụng tự xây. MCP Java SDK cung cấp các loại sync/async client và API close khác nhau theo release. **Không mặc định một tên method, return type hay hành vi đóng process đúng cho mọi phiên bản**.

### 12.1. Client được Spring quản lý

~~~text
Spring ApplicationContext
  ├── Spring AI MCP Client starter / auto-config
  │     ├── MCP Client object(s)
  │     ├── transport(s)
  │     └── lifecycle/destroy hooks nếu được hỗ trợ
  └── ChatClient + ToolCallbacks
~~~

Hãy xác định:

- Những client/transport nào thuộc owner Spring.
- SDK có tự thu hồi STDIO child không.
- HTTP session có được terminate khi được hỗ trợ không.
- Close có chờ in-flight requests không.
- Ứng dụng có cần một **admission/drain coordinator** bổ sung không.

Nếu starter tự đóng tài nguyên, ứng dụng có thể chỉ bổ sung logic **ngăn request mới và drain**, để starter chịu trách nhiệm dispose thấp nhất. Không tạo hai owner close cùng một instance mà chưa xem hành vi SDK.

### 12.2. Client do ứng dụng tự tạo

~~~text
Application-owned MCP Client manager
  ├── Create/initialize theo transport
  ├── Register callbacks vào host
  ├── Track in-flight/retry/session
  ├── Reject new requests khi draining
  └── SDK close → verify process/stream
~~~

Manager có trách nhiệm đầy đủ cho tài nguyên do mình tạo. Không khởi tạo MCP Client mới cho mỗi request ChatClient nếu không có yêu cầu cụ thể; cách đó có thể tăng số phiên, process churn và nguy cơ rò.

### 12.3. Sync và async close

**Sync client:** một close method có thể blocking hoặc chỉ khởi động cleanup, tùy SDK. Cần deadline và chờ trạng thái cuối trong thời gian giới hạn.

**Async client:** close có thể trả **Mono** hoặc **CompletionStage**. Phải subscribe/await đúng theo API để cleanup chạy. **Mono không được subscribe không có nghĩa đã hoàn tất.** Đồng thời, không gọi block() trên reactive event-loop rồi gây deadlock. Nếu shutdown cần chờ, chạy trên context phù hợp.

~~~java
// Pseudocode không phải API SDK chuẩn.
CompletionStage<Void> closeAsync(ManagedClient client) {
    client.rejectNewRequests();

    return client.awaitInFlight()
        .thenCompose(ignored -> client.closeTransportAsync())
        .whenComplete((ignored, error) ->
            metrics.recordClose(client.name(), error)
        );
}
~~~

Một Future hoàn tất thành công cũng không chứng minh session trên server remote đã bị xóa nếu server không hỗ trợ DELETE. Cần phân biệt **local cleanup** và **remote session termination**.

## 13. Bảo mật khi đóng client và process

| Đối tượng | Nguy cơ | Biện pháp |
|---|---|---|
| **STDIO child** | Tiếp tục sống với quyền đọc file/secret sau khi host dừng. | Thu hồi process thuộc sở hữu, giới hạn OS permissions. |
| **Command/args** | Token có thể xuất hiện trong command line và log. | Không đặt secret trong command line nếu có cơ chế an toàn hơn. |
| **HTTP session ID** | Bị coi là token hoặc log nguyên văn. | Xử lý như metadata nhạy cảm, che trong log. |
| **Bearer token** | Rò qua lỗi DELETE/POST, trace hoặc telemetry. | Redact Authorization, không log credential. |
| **Shared process** | Dừng nhầm process của ứng dụng khác. | Xác minh ownership, không kill theo tên chung. |
| **Shared HTTP pool** | Close làm hỏng service khác. | Owner/reference counting rõ ràng. |
| **Tool write** | Cancel response dù DB commit. | Idempotency, reconciliation và audit. |
| **Client cache** | Tái sử dụng session/capability cũ. | Invalidate hoặc validate lại khi reconnect/restart. |

**Đóng MCP session không thay thế revoke token.** Nếu credential vẫn hợp lệ sau khi host dừng, cần chính sách credential riêng. Và với remote MCP Server, client chỉ được kết thúc **session của chính nó**; không tự gọi một tool quản trị “shutdown server” để dừng dịch vụ dùng chung.

## 14. Logging và metrics shutdown

Một hệ thống có nhiều MCP Client phải biết **client nào đã đóng** và **tài nguyên nào còn sống**.

### 14.1. Log có cấu trúc

~~~text
event=mcp_shutdown_start connection=local-docs transport=stdio inFlight=2
event=mcp_shutdown_drained connection=local-docs remaining=0
event=mcp_process_exit connection=local-docs exitCode=0 forced=false
event=mcp_shutdown_start connection=inventory transport=http inFlight=1
event=mcp_session_delete connection=inventory result=unsupported_405
event=mcp_transport_closed connection=inventory
event=mcp_shutdown_finished totalMs=4820 status=PARTIAL_GRACEFUL
~~~

**PARTIAL_GRACEFUL** trong ví dụ có nghĩa tài nguyên local đã được dọn nhưng server không hỗ trợ tùy chọn DELETE session. Đây không nhất thiết là lỗi nghiêm trọng nếu server có session expiry theo thiết kế. Cần phân biệt **unsupported optional feature** và **cleanup broken**.

Không log access token, full session ID, nội dung tool chứa dữ liệu riêng tư hoặc arguments nhạy cảm.

### 14.2. Metrics phù hợp

| Metric | Ý nghĩa |
|---|---|
| **mcp_client_active** | Số client còn hoạt động. |
| **mcp_inflight_requests** | Số request đang chạy khi dừng. |
| **mcp_close_duration** | Thời gian đóng theo transport. |
| **mcp_session_delete_result** | Thành công, unsupported hoặc error. |
| **mcp_owned_child_alive** | Số process con do ứng dụng sở hữu còn sống. |
| **mcp_shutdown_forced_total** | Số lần phải ép process thoát. |
| **mcp_reconnect_after_draining_total** | Số reconnect attempt xảy ra sau khi dừng bắt đầu. |

Không dùng userId/sessionId/full URI làm metric labels có cardinality và độ nhạy cao.

## 15. Các lỗi shutdown thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Host thoát, child Java còn chạy. | SDK không sở hữu child hoặc server không thoát khi EOF. | Xác minh owner; graceful → terminate → force có deadline. |
| Close xong xuất hiện process mới. | Reconnect loop vẫn chạy. | DRAINING trước, hủy timer, chặn registration race. |
| Session remote còn tồn tại. | DELETE không hỗ trợ hoặc không được gửi. | Kiểm tra ID, 405/404, expiry của server. |
| Client mất response sau tool ghi. | Cancellation không rollback. | Idempotency/reconciliation. |
| App treo ở client.close. | Stream/future chờ vô hạn, deadlock. | Deadline, close streams, scheduler đúng. |
| Shutdown hook chạy hai lần. | Multiple owner/duplicate callbacks. | One owner, idempotency. |
| Log server phá STDIO JSON-RPC. | Ghi stdout hoặc merge stderr. | Dùng stderr cho log. |
| HTTP pool vẫn sống sau client.close. | Pool shared hoặc owner khác. | Phân biệt shared resource với leak. |
| Close MCP client làm hỏng service khác. | Đóng nhầm shared pool. | Đóng tại owner cuối. |
| Client nhận list_changed rồi refresh sau close. | Listener/scheduler chưa dừng. | Unregister và state check. |
| SIGKILL không chạy @PreDestroy. | OS kết thúc cưỡng bức. | Best-effort cleanup, TTL và durable recovery. |
| Test mock close pass nhưng production còn PID. | Không kiểm tra process thực. | Integration test process exit. |
| Reconnect dùng session ID cũ. | Cache state không reset. | Initialize/session negotiation lại. |
| Timeout bị biến thành “hết hàng”. | Sai phân loại lỗi tại host. | Trả chưa xác minh được, không bịa dữ liệu. |

## 16. Kiểm thử shutdown ở nhiều tầng

**Chỉ unit test gọi close() là chưa đủ.** Phải kiểm tra cả MCP Client, transport và MCP Server thực.

### 16.1. Ma trận kiểm thử

| ID | Thiết lập | Kết quả cần đạt |
|---|---|---|
| **L01** | Start client STDIO, initialize. | Child process có PID và ownership rõ. |
| **L02** | Shutdown khi không có request. | Client đóng, child exit trong grace deadline. |
| **L03** | Shutdown khi resources/read đang chạy. | Drain/cancel có giới hạn, không bịa nội dung. |
| **L04** | STDIO child không thoát sau EOF. | Có terminate/force và ghi trạng thái đúng. |
| **L05** | Server log khi shutdown. | stderr có log; stdout vẫn thuần MCP. |
| **L06** | Child tạo subprocess. | Thu hồi descendant thuộc sở hữu theo chính sách. |
| **L07** | HTTP server cấp session ID và hỗ trợ DELETE. | Session được kết thúc đúng ID/quyền. |
| **L08** | DELETE trả 405. | Không crash; đóng transport và ghi optional unsupported. |
| **L09** | Stateless server không cấp session ID. | Không gửi DELETE hoặc ID giả. |
| **L10** | HTTP SSE stream đang mở. | Consumer/transport được đóng có giới hạn. |
| **L11** | reserve_stock commit, response mất. | Ghi UNKNOWN, retry chỉ với idempotency/reconciliation. |
| **L12** | Reconnect timer được lập trước shutdown. | Không tạo client/process mới khi draining. |
| **L13** | Notification đến muộn. | Không tạo request refresh mới. |
| **L14** | Hai thread gọi shutdown. | Idempotent, không kill/close sai owner. |
| **L15** | Một client close bị treo. | Có deadline và vẫn dọn client khác nếu an toàn. |
| **L16** | Shutdown trong lúc initialize. | Kết nối/transport chưa ready được thu hồi. |
| **L17** | Pool HTTP dùng chung với service khác. | MCP client close không làm hỏng service khác. |
| **L18** | ApplicationContext đóng bình thường. | Lifecycle callbacks và final metrics được thực hiện. |
| **L19** | Process bị kill cưỡng bức. | Không giả định callback chạy; recovery/expiry thiết kế đúng. |
| **L20** | Host restart sau shutdown. | Không tái dùng stale session; initialize/discovery lại. |

### 16.2. Unit test thứ tự hành động

Dùng fake **ManagedMcpConnection** ghi method được gọi:

~~~text
Expected order:
  rejectNewRequests
  stopReconnectAndPolling
  awaitInFlight
  [cancelPendingRequests nếu hết hạn]
  unsubscribeBestEffort
  terminateServerSessionBestEffort
  closeClientAndTransport
  stopOwnedProcessIfAny
~~~

Bổ sung test khi lỗi ở **unsubscribe** vẫn thử đóng transport, khi hai luồng cùng shutdown, khi remaining deadline bằng 0, khi thread bị interrupt và khi shared pool/process không thuộc owner.

### 16.3. Integration test STDIO

Dùng một MCP Server thử nghiệm có thể:

- Thực hiện một tool call chậm có thể hoàn tất.
- Giả lập tool không trả response.
- Ghi log ra stderr.
- Không thoát khi nhận EOF.
- Tạo child process phụ trong môi trường cô lập.

Ghi PID và xác minh process đã thoát sau shutdown theo timeout. Không kill process của người dùng hoặc của ứng dụng khác. Đừng chỉ kiểm tra số JVM thread của host, vì child có thể sống độc lập.

### 16.4. Integration test Streamable HTTP

Dùng MCP Server thử nghiệm có các mode:

1. Cấp **Mcp-Session-Id** và hỗ trợ session termination.
2. Trả **405** khi DELETE.
3. Stateless, không cấp session ID.
4. Có SSE stream duy trì lâu.
5. Có tool đọc chậm và tool ghi với idempotency key.

Kiểm tra request/response trên wire, header, token và quyền. Sau khi đóng, không dùng session ID cũ và không tiếp tục retry khi draining.

### 16.5. End-to-end qua ChatClient

Dùng fake model tạo tool call xác định:

~~~text
User → ChatClient → tool get_stock
     → MCP Client → MCP Server → tool result
     → ChatClient → final response
~~~

Khi tool đang chạy, kích hoạt shutdown:

- Hoàn tất trong grace: host xử lý kết quả theo policy.
- Quá grace: host báo gián đoạn, không bịa tồn kho.
- Model phát tool call mới sau DRAINING: callback từ chối an toàn.
- Theo dõi in-flight về 0 hoặc có UNKNOWN để đối soát.

## 17. Bài thực hành: dừng trợ lý kho hai transport

Xây một Spring Boot host dùng hai MCP Client:

- **local-docs-mcp qua STDIO**: tài liệu hoặc tool đọc file trong sandbox.
- **inventory-mcp qua Streamable HTTP**: get_stock, có thể cấp session ID.

### Yêu cầu triển khai

1. Xác định bean/manager sở hữu từng client, transport, process và session.
2. Tạo trạng thái **DRAINING** chung, chặn yêu cầu mới.
3. Theo dõi in-flight calls và deadline tổng.
4. Dừng reconnect/refresh timer trước khi close.
5. Với STDIO, dùng API SDK đóng phù hợp và xác minh child exit, thêm fallback cho process thuộc sở hữu.
6. Với HTTP, xác minh initialize có Mcp-Session-Id; chỉ terminate session nếu có và server hỗ trợ.
7. Đóng SSE/subscriptions, listeners trước khi giải phóng transport.
8. Tách expected-on-shutdown errors khỏi lỗi nghiệp vụ.
9. Kiểm thử tool chạy dở, reconnect race, DELETE 405, child không thoát và double shutdown.
10. Tích hợp ChatClient để xác minh không có tool call mới sau DRAINING và không trả kết quả đoán mò khi kết nối dừng.

### Gợi ý ngân sách

~~~text
Ứng dụng được cấp 20 giây:

0–1s:   DRAINING + stop admission/retry
1–10s:  wait in-flight
10–14s: unsubscribe/session close best-effort
14–18s: close client/transport, terminate nếu cần
18–20s: verify exits, metrics, final log

Mọi bước dùng remaining deadline, không cộng timeout vô hạn.
~~~

Nếu nghiệp vụ có job dài hơn grace period, nên dùng **job ID + backend durable state** và cơ chế tra lại kết quả thay vì giữ tool request chờ vô hạn.

### Câu hỏi tự kiểm tra

**Câu 1.** Gọi close trên MCP Client có luôn bảo đảm STDIO Server child thoát không?

**Gợi ý:** không có bảo đảm chung. Kiểm tra SDK/transport có sở hữu process không và xác minh exit thực tế.

**Câu 2.** Server HTTP không cấp Mcp-Session-Id, client có nên tự tạo ID rồi DELETE khi shutdown không?

**Gợi ý:** không. Không phát minh session; chỉ terminate session khi server tạo thật và hợp đồng cho phép.

**Câu 3.** Vì sao đóng transport trước khi DELETE hoặc unsubscribe có thể sai?

**Gợi ý:** những request protocol đó cần kênh còn sống. Cleanup protocol best-effort trước, trừ khi SDK gộp thứ tự trong close.

**Câu 4.** Host mất response sau khi reserve_stock commit có thể kết luận nghiệp vụ thất bại không?

**Gợi ý:** không. Trạng thái là UNKNOWN cho tới khi đối soát; dùng idempotency để chống trùng.

**Câu 5.** Reconnect scheduler chạy lại khi CLOSING có nguy cơ gì?

**Gợi ý:** tạo client/session/process mới. Chặn bằng shutdown state và synchronization tại registration.

**Câu 6.** Có nên kill tất cả tiến trình Java để dọn MCP Server?

**Gợi ý:** không. Chỉ dừng process được xác minh thuộc sở hữu; dùng OS isolation khi cần.

**Câu 7.** Đóng SSE stream có nghĩa MCP session bị xóa không?

**Gợi ý:** không. Stream/connection và session riêng biệt; session có thể cần DELETE hoặc expiry.

## 18. Tổng kết

1. **MCP Client, session, transport, process, stream và Spring bean là những tầng tài nguyên khác nhau** với owner riêng.
2. **Ngừng nhận request/tool call mới trước khi đóng kết nối** để không tiếp tục tạo công việc trong shutdown.
3. **Drain có deadline**; hết hạn phải dừng chờ và ghi nhận trạng thái chưa xác định khi cần, không bịa kết quả.
4. **Tool có tác dụng phụ cần idempotency/reconciliation**, vì cancel/disconnect không đảm bảo rollback.
5. **Spring Boot lifecycle callbacks hỗ trợ cleanup**, nhưng không tự đảm bảo mọi STDIO child hoặc HTTP session đã bị dọn.
6. **STDIO process phải được thu hồi đúng quyền sở hữu**, ưu tiên SDK close, chờ graceful exit rồi terminate/force nếu cần.
7. **Streamable HTTP session** có thể hỗ trợ **DELETE với Mcp-Session-Id**; không áp dụng cho stateless server không có ID.
8. **SSE stream và HTTP pool không phải MCP session**; không đóng shared pool khi service khác còn cần.
9. **Listeners, subscriptions, retry/reconnect loops phải dừng**, tránh tự tạo kết nối mới sau close.
10. **Close cần idempotent, quan sát được và có integration tests** xác nhận session/stream/process cuối cùng.
11. **Bảo mật tồn tại cả khi shutdown**: không lộ token, không kill process ngoài quyền, không dùng cache của phiên cũ.
12. **ChatClient phải tôn trọng DRAINING**, bao gồm những tool calls mới được model đề nghị trong hội thoại đang chạy.

Khi quản lý vòng đời kết thúc đúng cách, **SPRING_AI_MCP** có thể vận hành ổn định từ môi trường phát triển tới production: MCP Client được đóng, phiên và transport được xử lý theo khả năng thực tế, tiến trình con được thu hồi khi thuộc sở hữu ứng dụng, còn những tool calls quan trọng có đường theo dõi và khôi phục an toàn khi hệ thống dừng.
