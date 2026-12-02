# Lan truyền hủy yêu cầu và giải phóng tác vụ đang chạy

> **Mục tiêu học tập:** Phân biệt **hủy chờ kết quả ở Host** với **yêu cầu hủy thực thi ở MCP Server**; hiểu cách sử dụng thông báo `notifications/cancelled`, ánh xạ `requestId` và theo dõi trạng thái tác vụ. Sau bài này, bạn có thể thiết kế đường lan truyền cancellation từ giao diện → Spring AI `ChatClient` → `ToolCallback` → MCP Client → MCP Server → backend; đóng tài nguyên an toàn; xử lý timeout, mất kết nối, tác vụ song song và trường hợp **không biết chắc công cụ ghi đã hoàn thành hay chưa**; viết test cho các cuộc đua (*race conditions*) thường gặp.

**Ngữ cảnh:** Bài thuộc chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ** của module **SPRING_AI_MCP**. Spring AI giúp ứng dụng AI dùng MCP để gọi **tools**, truy cập **resources**, lấy **prompts** và tích hợp `ChatClient` thông qua những adapter như `ToolCallbackProvider`. Khi một người dùng đóng trang, bấm Dừng, một model/tool bị timeout hay một kết nối STDIO/HTTP đứt, hệ thống cần xử lý đúng **vòng đời công việc** — không chỉ ngừng hiển thị câu trả lời.

**Quy ước:** Các đoạn code ghi rõ *mã ứng dụng*, *pseudocode* hoặc *ví dụ* không phải API cancellation được Spring AI/MCP Java SDK bảo đảm tự cung cấp. Những API/capability cụ thể cần đối chiếu với **phiên bản SDK, Spring AI và transport đang chạy**. Tất cả endpoint, mã giao dịch và dữ liệu là giả định.

## 1. Tình huống mở đầu: người dùng bấm “Dừng”

Một trợ lý phân tích đơn hàng sử dụng `ChatClient` và MCP Server:

```text
Người dùng: "Thống kê số đơn đã hoàn thành trong hai năm qua."

ChatClient / model
     ↓ đề nghị tool
MCP Client → orders_export_history(from, to)
     ↓
MCP Server → truy vấn DB, tổng hợp hàng trăm nghìn bản ghi
```

Sau 5 giây, người dùng bấm **Dừng tạo câu trả lời**. Có ít nhất bốn hệ quả khác nhau:

1. Giao diện ngừng hiển thị thêm token.
2. Request HTTP từ trình duyệt đến Spring AI Host bị đóng.
3. Model generation hoặc callback đang chờ có thể nhận tín hiệu cancel.
4. MCP Server và truy vấn database **có thể vẫn đang chạy** nếu không có cơ chế lan truyền tín hiệu và dọn dẹp.

Nếu chỉ thực hiện (1), hệ thống tiếp tục tiêu tốn CPU, connection pool, quota, bộ nhớ và có thể ghi dữ liệu ra hệ thống nguồn dù người dùng đã bỏ yêu cầu.

Một trường hợp còn nhạy cảm hơn:

> “Hủy đơn OD-104.”

MCP Client đã gọi `orders_cancel_order`. Người dùng bấm Dừng đúng lúc backend ghi trạng thái. Nếu Host nói “Đã hủy yêu cầu, đơn hàng chưa bị hủy” chỉ vì UI đã dừng, nó có thể **thông báo sai**: thực tế đơn đã bị hủy.

**Câu hỏi trung tâm của bài:** Tín hiệu hủy có ý nghĩa gì ở mỗi tầng, và bằng chứng nào đủ để kết luận công việc thực sự đã dừng?

## 2. Phân biệt cancel, timeout, disconnect, failure và rollback

| Hiện tượng | Ý nghĩa | Không được tự suy ra |
| --- | --- | --- |
| **User cancellation** | Người dùng không muốn tiếp tục request hiện tại. | Server đã dừng ngay hoặc không có side effect. |
| **Client cancellation** | Caller chủ động yêu cầu phía nhận ngừng một operation. | Bên nhận chắc chắn xử lý được tín hiệu. |
| **Timeout/deadline** | Ngân sách thời gian cho thao tác đã hết. | Backend chưa hề thực thi. |
| **Network disconnect** | Đường truyền không còn khả dụng. | MCP Server đã biết và ngừng công việc. |
| **Operation failure** | Công cụ/transport/Server báo lỗi. | Đã rollback mọi thay đổi trước đó. |
| **Rollback/compensation** | Hành động nghiệp vụ đảo ngược/khắc phục side effect. | Đây là việc cancellation tự làm được. |
| **Result not observed** | Host không nhận được kết quả cuối. | Thao tác chắc chắn thất bại. |

**Cancellation thường có tính best-effort:** Nó truyền **ý định ngừng**, không phải một bảo đảm giao dịch rằng mọi công việc phía Server đã ngừng hoặc mọi thay đổi được hoàn tác.

### 2.1. Ba mức hủy thường bị nhầm

**Mức A — Ngừng quan sát:** Host không đợi `Future` hoặc dừng phát stream cho người dùng.

**Mức B — Yêu cầu ngừng thực thi:** Host/MCP Client gửi tín hiệu cancel đến đúng request đang chạy.

**Mức C — Backend thực sự dừng và giải phóng:** Server hủy DB query/job hoặc đặt cờ để vòng lặp hợp tác dừng; sau đó đóng cursor, file, connection, permit và ghi trạng thái.

Một hệ thống có thể đạt A nhưng không đạt B/C. Kiểm thử phải đánh giá **riêng từng mức**, tránh dùng một assertion “stream đã đóng” rồi cho rằng Server an toàn.

## 3. MCP hỗ trợ thông báo hủy như thế nào?

Trong MCP, bên đã phát ra một **request** có thể thông báo cho bên đang xử lý rằng request đó không còn cần tiếp tục. Hình thức thường dùng là **JSON-RPC notification** với method:

```text
notifications/cancelled
```

Ví dụ MCP Client trước đó gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "orders_export_history",
    "arguments": {
      "from": "2026-01-01",
      "to": "2026-11-28"
    }
  }
}
```

Khi muốn hủy **đúng request có `id=42`**, Client gửi notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 42,
    "reason": "User stopped the operation"
  }
}
```

**Các chi tiết quan trọng:**

1. Notification **không có `id` ở cấp ngoài** vì đây không phải request đòi JSON-RPC response.
2. `params.requestId` tham chiếu **ID của request cần hủy**, không phải ID của notification.
3. `reason` là lời giải thích tùy chọn; không được đưa secret hoặc thông tin nhạy cảm vào lý do hủy.
4. Phải gửi trên **đúng mối quan hệ MCP/transport** và dùng ID thuộc lần gọi đó; không phát một request ID từ connection A sang connection B.
5. Bên xử lý có thể đã hoàn thành công việc trước khi nhận notification. Khi ấy cancellation không làm “quay ngược thời gian”.
6. Không coi việc ghi thành công notification vào socket là **acknowledgment rằng backend đã dừng**.

Tùy phiên bản đặc tả và SDK, quy tắc cancellation có thể chi tiết hơn đối với từng loại request và vòng đời khởi tạo. Hãy dựa vào request lifecycle được SDK hỗ trợ; không tự gửi cancellation cho một request đã hoàn tất hay một request chưa phát hành.

### 3.1. Ai có quyền gửi cancellation?

Một nguyên tắc đúng là **bên phát request mới hủy request mà mình đã phát**.

| Request | Bên phát request | Bên có thể chủ động yêu cầu hủy request đó |
| --- | --- | --- |
| `tools/call` | MCP Client → Server | Client tương ứng. |
| `resources/read` | MCP Client → Server | Client tương ứng. |
| `prompts/get` | MCP Client → Server | Client tương ứng. |
| Một request từ Server tới Client, nếu capability hỗ trợ | MCP Server → Client | Server tương ứng. |

Tín hiệu có thể đi theo cả hai hướng **tùy ai đã phát request**. Đừng mặc định vì người dùng làm việc trên Host mà Server có thể tùy ý hủy bất kỳ request của Client khác.

### 3.2. Cancellation không phải `tools/call` thứ hai

Chống ví dụ:

```json
{
  "jsonrpc": "2.0",
  "id": 99,
  "method": "tools/call",
  "params": {
    "name": "cancel_current_request",
    "arguments": {
      "requestId": 42
    }
  }
}
```

Một tool nghiệp vụ `cancel_current_request` có thể được ứng dụng tự định nghĩa cho **job quản trị**, nhưng nó **không thay thế** notification hủy theo MCP. Nếu Server trả job ID bền vững và đã tách công việc thành batch bất đồng bộ, có thể cần **một tool riêng để hủy job theo hợp đồng nghiệp vụ**. Hai loại hủy phải được phân biệt rõ.

### 3.3. Notification không chứng minh thành công

Sơ đồ:

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant B as Database
    C->>S: tools/call (id=42)
    S->>B: query/report
    C-->>S: notifications/cancelled (requestId=42)
    Note over S: Tín hiệu có thể đến khi<br/>query đang chạy hoặc đã xong
    S->>B: Yêu cầu dừng truy vấn (nếu còn chạy)
    B-->>S: Dừng hoặc đã hoàn tất
    S->>S: Release cursor/permit/context
    Note over C,S: Không suy ra rollback<br/>từ việc gửi notification
```

Không nên yêu cầu một “response cho notification” vì JSON-RPC notification không có response tương ứng. Nếu ứng dụng cần biết **trạng thái job cuối**, nó phải có một cơ chế status/reconciliation riêng.

## 4. Danh tính request: đừng dùng nhầm ID

Trong tích hợp `ChatClient`, một lượt hỏi có thể liên quan tới nhiều ID:

```text
conversationId        = hội thoại của Host
hostRequestId         = request từ người dùng đến ứng dụng
modelToolCallId       = lời gọi tool do model provider đánh dấu
toolExecutionId       = lần gọi callback được Host theo dõi
mcpConnectionId       = kết nối Client ↔ Server
mcpRpcRequestId       = JSON-RPC request ID của tools/call
backendJobId          = ID job/giao dịch tại hệ thống nguồn nếu có
```

**Chỉ `mcpRpcRequestId` tương ứng trên connection mới là giá trị dùng trong `notifications/cancelled.params.requestId`.** `modelToolCallId` không đương nhiên bằng JSON-RPC ID; `conversationId` cũng có thể bao gồm nhiều tool calls.

### 4.1. Bản ghi theo dõi một lời gọi

```json
{
  "hostRequestId": "req-demo-104",
  "toolExecutionId": "exec-demo-3",
  "connectionId": "orders-prod",
  "toolName": "orders_export_history",
  "mcpRpcRequestId": 42,
  "state": "RUNNING",
  "startedAt": "2026-11-28T10:00:00Z",
  "deadlineAt": "2026-11-28T10:00:20Z",
  "cancelRequestedAt": null
}
```

Đây là **bản ghi nội bộ**, không phải message MCP tiêu chuẩn. Nên có một registry theo request/connection để ánh xạ chính xác `toolExecutionId → connection + mcpRpcRequestId`, thay vì tìm request ID qua nội dung prompt hoặc tên tool.

### 4.2. ID được phép trùng ở các connection khác nhau

```text
orders-prod:    tools/call id=42
policy-prod:    tools/call id=42
```

Hai request có thể cùng mang giá trị `42` vì tồn tại ở **hai connection khác nhau**. Nếu xây một bản đồ toàn cục chỉ theo ID `42`, Host có thể hủy nhầm công cụ Policy khi người dùng muốn hủy Orders.

Khóa logic tối thiểu cho registry cần có **connection/session + request ID**, và thường thêm generation/session identity để tránh dùng nhầm ID khi reconnect.

## 5. Vòng đời cancellation ở mức một tác vụ

Tạo state machine cho lần thực thi tool:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: dispatch
    CREATED --> CANCELLED: hủy trước khi dispatch
    RUNNING --> CANCEL_REQUESTED: nhận tín hiệu cancel
    RUNNING --> SUCCEEDED: response hoàn tất
    RUNNING --> FAILED: lỗi xác định
    CANCEL_REQUESTED --> CANCELLED: backend xác nhận dừng
    CANCEL_REQUESTED --> SUCCEEDED: công việc đã hoàn tất trước khi dừng
    CANCEL_REQUESTED --> FAILED: lỗi xác định
    CANCEL_REQUESTED --> UNKNOWN: không có kết quả xác định
    RUNNING --> UNKNOWN: kết nối mất/timeout không rõ outcome
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    UNKNOWN --> [*]
```

Các state `CREATED`, `CANCEL_REQUESTED`, `UNKNOWN` là **mô hình ứng dụng**, không phải enum được MCP bảo đảm. Việc Server/SDK báo “cancelled” cũng cần giải thích đúng giới hạn của nó.

### 5.1. Một vài bất biến bắt buộc

1. **Mỗi execution có danh tính riêng**, không dùng cờ hủy toàn cục của `ChatClient` dùng chung cho mọi người.
2. **Khi chưa dispatch**, hủy chỉ cần ngăn dispatch; không cần gửi notification cho request không tồn tại.
3. **Khi đã dispatch**, cố gửi notification qua MCP transport được hỗ trợ; hủy local Future thôi chưa đủ.
4. **Tác vụ đã terminal** không bị sửa ngược thành CANCELLED chỉ vì tín hiệu tới muộn.
5. **CANCEL_REQUESTED không có nghĩa CANCELLED**, đặc biệt với tool ghi.
6. **Cleanup phải chạy dù success, failure, cancel hay timeout.**
7. **Retry sau UNKNOWN phải tuân theo idempotency/reconciliation**, không tự tạo request giao dịch mới.

### 5.2. Race: response và cancellation đến gần như cùng lúc

```text
T0: Client gửi tools/call id=42
T1: Server hoàn tất nghiệp vụ
T2: User bấm Dừng
T3: Host phát notifications/cancelled(42)
T4: Result từ Server đến Host
```

Ở T4, dữ liệu có thể hợp lệ. Host nên ghi rõ rằng **người dùng đã dừng nhận kết quả**, nhưng Server có thể đã hoàn thành. Không được âm thầm đổi kết quả nghiệp vụ thành “chưa làm” chỉ vì cancel được phát ở T3.

## 6. Sơ đồ lan truyền toàn tuyến

```mermaid
flowchart TD
    U["UI: Stop / disconnect"] --> H["Host request cancellation"]
    H --> M["Dừng model streaming<br/>nếu provider hỗ trợ"]
    H --> C["Cancel tool executions<br/>thuộc hostRequestId"]
    C --> L["SDK/transport handle<br/>send notifications/cancelled"]
    L --> S["MCP Server: đánh dấu<br/>request cancellation"]
    S --> B["Backend: query/job/IO<br/>cooperative cancellation"]
    B --> R["Release resources:<br/>threads, buffers, DB, locks"]
    C --> O["Host: giải phóng<br/>permits/context/listeners"]
    R --> A["Audit outcome:<br/>CANCELLED / SUCCEEDED / UNKNOWN"]
    O --> A
```

**Điểm quan trọng:** Những mũi tên trong sơ đồ là **mục tiêu thiết kế**. Không thể khẳng định “hủy `Flux` là tự động gửi `notifications/cancelled`” với mọi Spring AI version. Cần xem chính xác tầng model streaming, callback adapter, MCP SDK và transport có phương thức cancel/lifecycle hook nào.

### 6.1. Sở hữu tác vụ theo request

Một Host có thể xử lý đồng thời:

```text
hostRequest A:
  tool execution A1 -> orders-prod id=42
  tool execution A2 -> policy-prod id=15

hostRequest B:
  tool execution B1 -> orders-prod id=43
```

Nếu người dùng của A bấm Dừng:

- Hủy **A1 và A2** theo chính sách của request A.
- Không hủy B1 chỉ vì chúng cùng dùng `orders-prod`.
- Không đóng hẳn MCP Client singleton/connection dùng chung nếu các request khác còn cần.
- Chỉ đóng connection nếu nó **thuộc sở hữu riêng của request A** hoặc cần xử lý sự cố theo thiết kế rõ.

Đây là lý do phải quản lý **lifecycle theo owner** thay vì gọi `client.close()` tùy tiện trong handler hủy.

## 7. Thiết kế RequestCancellationContext trong Host

Để lan truyền ý định hủy qua các tầng, Host có thể tạo một cancellation context cho **mỗi request người dùng**, gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `hostRequestId` | Correlation ID của request đang xử lý. |
| `authenticatedPrincipal` | Danh tính lấy từ authentication context đáng tin. |
| `deadline` | Mốc hết thời gian cho phép tiếp tục. |
| `cancellationState` | Cờ/đối tượng nhận tín hiệu cancel. |
| `activeToolExecutions` | Tập các lời gọi MCP còn sống thuộc request. |
| `cleanupHandlers` | Những hành động đóng/release resource. |
| `terminalOutcome` | Phân biệt completed, cancelled, failed, unknown. |

**Không dùng** một static boolean `cancelAll` cho toàn bộ ứng dụng. Nó có thể khiến người dùng A dừng tool của B hoặc tạo race giữa các hội thoại.

### 7.1. Mã Java: tín hiệu hủy có đăng ký listener

Đoạn Java dưới đây là **abstraction do ứng dụng tự viết**, không phải một class bắt buộc của Spring AI:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CancellationException;

public final class CancellationSignal {
    private boolean cancelled;
    private final List<Runnable> listeners = new ArrayList<>();

    public synchronized boolean isCancelled() {
        return cancelled;
    }

    public void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Operation cancelled");
        }
    }

    public AutoCloseable onCancel(Runnable callback) {
        boolean invokeNow;
        synchronized (this) {
            invokeNow = cancelled;
            if (!invokeNow) {
                listeners.add(callback);
            }
        }
        if (invokeNow) {
            callback.run();
        }
        return () -> {
            synchronized (this) {
                listeners.remove(callback);
            }
        };
    }

    public void cancel() {
        List<Runnable> pending;
        synchronized (this) {
            if (cancelled) return;
            cancelled = true;
            pending = List.copyOf(listeners);
            listeners.clear();
        }
        for (Runnable callback : pending) {
            try {
                callback.run();
            } catch (RuntimeException ignored) {
                // Production: log đã lọc, tiếp tục chạy các listener khác.
            }
        }
    }
}
```

Những điểm đáng chú ý:

- `cancel()` **idempotent**: gọi nhiều lần không chạy lại các listener đã đăng ký.
- Listener được gọi **ngoài synchronized block**, tránh giữ khóa khi cleanup tốn thời gian.
- Listener đăng ký **sau khi đã hủy** được gọi ngay.
- Một listener lỗi không được ngăn các listener khác dọn dẹp.
- `onCancel` trả `AutoCloseable` để chủ sở hữu gỡ listener khi tác vụ hoàn tất.

**Giới hạn:** Đây chỉ là *tín hiệu local*. Muốn hủy một request MCP đã phát, listener phải kết nối với **cancellation API/handle của MCP SDK thực tế** hoặc cơ chế gửi notification đúng contract. Không coi class này tự gửi `notifications/cancelled`.

### 7.2. Đăng ký và gỡ listener

```java
CancellationSignal signal = new CancellationSignal();

try (AutoCloseable registration = signal.onCancel(
        () -> requestHandle.requestCancellation())) {
    // requestHandle là interface của ứng dụng gói MCP SDK handle thực tế.
    // Công việc hoặc await response nằm ở đây.
    performOperation();
}
```

Ví dụ dùng tên `requestHandle` và `performOperation` như **pseudocode ở tầng ứng dụng**. Nếu request hoàn tất, cần đóng registration và gỡ entry khỏi registry, để không giữ callback/response buffer không cần thiết.

## 8. Spring AI ChatClient: hủy ở tầng model chưa chắc hủy MCP

Một luồng Spring AI có thể gồm:

```text
Controller → ChatClient → Model provider
                           ↓ tool call
                       ToolCallback
                           ↓
                       MCP Client → MCP Server
```

Một thao tác dừng streaming từ model provider có thể:

- Hủy việc tạo token tiếp theo;
- Ngừng gửi phản hồi cho frontend;
- Làm subscription reactive kết thúc.

Nhưng **không mặc định** nó sẽ hủy callback blocking hoặc request MCP đã phát ở một thư viện khác. Đây là điểm cần kiểm thử theo đúng phiên bản Spring AI/MCP integration.

### 8.1. Ví dụ Reactor khi Host stream kết quả

```java
// Mã minh họa: CancellationSignal thuộc ứng dụng.
// modelAndToolsStream(...) là hàm tích hợp cụ thể do ứng dụng cung cấp.
Flux<String> streamAnswer(
        UserRequest request,
        CancellationSignal cancelSignal) {

    return Flux.defer(() -> modelAndToolsStream(request, cancelSignal))
            .doOnCancel(cancelSignal::cancel)
            .doFinally(signalType -> {
                if (signalType == SignalType.CANCEL) {
                    // Ghi metric; không khẳng định backend đã dừng.
                }
            });
}
```

**Đọc đúng ví dụ:** Reactor `doOnCancel` thông báo **đường stream của Host đã bị hủy**, còn việc `modelAndToolsStream` có thực sự chuyển tín hiệu tới MCP Client/Server hay không tùy implementation của bạn.

### 8.2. `timeout()` trong reactive pipeline

```java
Flux<ResultChunk> response = invokeAsFlux()
        .timeout(Duration.ofSeconds(20));
```

Nếu timeout kích hoạt, Reactor có thể hủy upstream subscription và phát lỗi timeout xuống downstream. Nhưng:

- Một tác vụ blocking đã đẩy sang thread pool có thể vẫn chạy.
- Remote HTTP request hoặc MCP callback có thể không được hủy nếu adapter không nối cancellation.
- DB driver có thể bỏ qua ngắt thread.
- Công cụ ghi có thể đã commit.

Do đó cần **liên kết signal → request handle → Server/backend cancellation**, và đo thực tế resource cleanup sau khi hết hạn.

### 8.3. Chỉ dùng `ChatClient.call()` đồng bộ

Trong một đường gọi đồng bộ, thread của Host có thể bị chặn khi đợi model/tool. Khi user disconnect, không có gì bảo đảm thread này tự biết nếu framework không truyền lifecycle event vào tác vụ.

Ứng dụng cần quản lý deadline/cancellation theo request, không trông chờ đồng bộ hóa tự động chỉ vì `ChatClient` trả về String lúc thành công.

## 9. `CompletableFuture`, `Future.cancel` và thread interruption

Java có nhiều lớp để biểu diễn công việc bất đồng bộ. Chúng khác nhau về khả năng yêu cầu ngừng thực thi.

### 9.1. `Future.cancel(true)`

Với một tác vụ được nộp qua `ExecutorService.submit`, `cancel(true)` có thể **yêu cầu ngắt thread** đang chạy. Tác vụ phải hợp tác qua interruption/checkpoint hoặc API hỗ trợ ngắt để dừng.

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CancellationSignal signal = new CancellationSignal();

Future<?> work = executor.submit(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processNextPage();
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        // Kết thúc hoặc dọn dẹp trong finally.
    } finally {
        cleanupForThisOperation();
    }
});

try (AutoCloseable registration =
        signal.onCancel(() -> work.cancel(true))) {
    // Chờ theo ngân sách hoặc xử lý ở phần khác.
} finally {
    // Chủ sở hữu executor đóng ở lifecycle phù hợp,
    // không shutdown shared executor khi chỉ một user hủy.
}
```

Các hàm `processNextPage` và `cleanupForThisOperation` là **hàm ứng dụng minh họa**. Nếu công việc gọi MCP SDK qua network, **interrupt không chắc dừng request remote**: cần gọi cơ chế hủy network/MCP được thư viện hỗ trợ.

### 9.2. `CompletableFuture.cancel(true)`

Không thể suy ra `CompletableFuture.cancel(true)` sẽ ngắt thread đang thực hiện tác vụ. Trong Java, đối số `mayInterruptIfRunning` của `CompletableFuture.cancel` không có cùng bảo đảm interrupt như `FutureTask`. Việc cancel `CompletableFuture` chủ yếu thay đổi trạng thái completion và cách bên chờ nhận kết quả.

Vì vậy **đừng dùng `CompletableFuture.cancel(true)` làm bằng chứng rằng công việc trên MCP Server đã dừng**.

### 9.3. Interruption phải được giữ đúng

Sai lầm:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    // Nuốt lỗi; vòng lặp tiếp tục vô hạn.
}
```

Cách xử lý phù hợp hơn:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new java.util.concurrent.CancellationException(
            "Interrupted while executing MCP work");
}
```

Việc khôi phục interrupt flag là hữu ích khi chuyển ngoại lệ sang một loại khác. Tuy nhiên, một SDK/driver có thể có quy tắc riêng; bạn vẫn phải đóng tài nguyên trong `finally` và không coi interrupt là rollback.

## 10. MCP Server nhận cancellation nên làm gì?

Khi Server nhận `notifications/cancelled` với request ID đang chạy, một chiến lược hợp lý là:

1. Tìm tác vụ đang chạy theo **connection/session + requestId**.
2. Đánh dấu `cancelRequested` theo cách atomic/idempotent.
3. Truyền cancel tới worker/backend nếu có khả năng dừng.
4. Ngăn tạo thêm công việc con sau khi yêu cầu cancel.
5. Đóng tài nguyên được sở hữu bởi operation khi đã an toàn.
6. Ghi outcome dựa trên bằng chứng: dừng, hoàn tất, thất bại hoặc chưa rõ.
7. Gỡ task entry khỏi registry khi operation kết thúc.

### 10.1. Cần có cancellation checkpoints

Một tool quét nhiều trang dữ liệu có thể tự kiểm tra cờ:

```java
// CancellationSignal thuộc ứng dụng, không phải parameter mặc định MCP SDK.
List<Row> exportPages(
        Query query,
        CancellationSignal cancel) throws Exception {

    List<Row> result = new ArrayList<>();
    String cursor = null;

    do {
        cancel.throwIfCancelled();

        Page<Row> page = queryNextPage(query, cursor);
        result.addAll(page.items());
        cursor = page.nextCursor();

        cancel.throwIfCancelled();
    } while (cursor != null);

    return result;
}
```

**Giới hạn:** Đoạn code này vẫn có thể tích lũy danh sách lớn; production cần giới hạn row/bytes/timeout và pagination hoặc streaming. Điểm bài học ở đây là **kiểm tra cancel trước và sau bước blocking/IO**, không đợi tới cuối toàn bộ vòng lặp.

Nếu `queryNextPage` mất 60 giây và không hỗ trợ hủy, tín hiệu sẽ chỉ được nhận sau khi nó hoàn tất. Cần driver/client có timeout và cancellation của chính operation.

### 10.2. Dọn dẹp theo quyền sở hữu

Nếu task A giữ DB cursor A, chỉ đóng cursor A. Không đóng shared datasource/HTTP client singleton chỉ vì task A bị cancel.

Phân biệt:

```text
Per-operation resource: ResultSet, Statement, temp file, cancellation listener
Shared resource: DataSource pool, shared ExecutorService, singleton MCP Client
```

Chỉ giải phóng **resource do operation sở hữu**. Shared resources được đóng ở lifecycle ứng dụng hoặc khi quyết định cô lập/khởi động lại connection rõ ràng.

## 11. Quản lý cancellation registry phía Server

Một thiết kế Server có thể lưu:

```text
Map<RequestKey, RunningOperation>

RequestKey:
  connectionOrSessionId
  jsonRpcRequestId

RunningOperation:
  cancelSignal
  backendHandle
  startedAt
  deadline
  state
```

Đây là **cấu trúc nội bộ**, không phải contract MCP định nghĩa sẵn.

### 11.1. Các race cần phòng

| Race | Triệu chứng | Cách xử lý |
| --- | --- | --- |
| Cancel đến trước khi registry thêm task | Không tìm thấy request. | Đăng ký task đúng thời điểm dispatch; thiết kế thứ tự atomically. |
| Cancel đến sau khi task đã xong | Task không còn trong registry. | Bỏ qua an toàn, không “đổi ngược” kết quả. |
| Task xong và cancel cùng lấy lock | Outcome không nhất quán. | Chuyển state atomic; định nghĩa kết quả cuối theo nguồn thực. |
| Cancel lặp nhiều lần | Cleanup/listener chạy nhiều lần. | Cancel idempotent và resource close an toàn. |
| Reconnect tạo request ID trùng | Hủy nhầm task connection khác. | Key kèm connection/session generation. |
| Host quên deregister | Memory leak, giữ reference đến request lớn. | Gỡ entry trong terminal/finally. |

### 11.2. Registry không phải hàng đợi tác vụ bền vững

Registry in-memory chỉ theo dõi **request đang xử lý trên process hiện tại**. Nếu Server restart hoặc tool đã tạo job bất đồng bộ dài hạn trong hệ thống khác, thông báo `notifications/cancelled` không tự tìm lại job đó.

Với batch job bền vững, cần **job ID, trạng thái, cancellation endpoint/tool nghiệp vụ và reconciliation**. Cần quyết định rõ “hủy MCP request” có nghĩa “ngừng chờ tạo job” hay “hủy luôn job đã tạo”.

## 12. Timeout và deadline: nhiều ngân sách phải phối hợp

Một yêu cầu có thể có các deadline độc lập:

| Tầng | Ví dụ ngân sách | Khi vượt |
| --- | --- | --- |
| Giao diện | Người dùng dừng sau 8 giây. | Host nhận cancel event nếu transport/framework hỗ trợ. |
| Host request | Tổng 30 giây để trả lời. | Cancel các tool calls thuộc request và ngừng model generation. |
| MCP tool call | 12 giây cho `orders_export_history`. | Gửi cancellation, dọn state và báo timeout. |
| HTTP transport | Connect/read timeout phù hợp. | Hủy network request hoặc đóng tài nguyên request. |
| Database query | Query timeout 10 giây. | Dừng/giới hạn DB operation nếu driver hỗ trợ. |
| Background job | TTL hoặc deadline riêng. | Job controller thực thi cancellation/reconciliation. |

Các con số chỉ để minh họa. Đừng đặt Host timeout = 5 giây, tool timeout = 60 giây và mặc định server tự biết yêu cầu đã hết hạn.

### 12.1. Deadline tổng và ngân sách còn lại

Giả sử Host còn 7 giây, nhưng tool mặc định cho chạy 20 giây. Khi gọi, deadline thực tế nên là:

```text
effectiveToolDeadline =
    min(hostRemainingDeadline, perToolConfiguredDeadline)
```

Ứng dụng dùng **đồng hồ đo thời lượng phù hợp** để tính remaining budget; không dựa vào thời gian do model tự sinh. Cần giới hạn thời gian chờ queue, DNS, TLS, handshake, backend IO và cleanup.

### 12.2. Timeout không tự đảo ngược công việc

Một `TimeoutException` phía Client có thể xuất hiện khi Server vẫn đang tạo report. Nếu không gửi cancellation, Server không biết cần dừng. Ngay cả đã gửi, phần backend có thể không hỗ trợ hủy.

Thông báo đúng:

> “Yêu cầu thống kê vượt thời gian chờ. Tôi đã yêu cầu dừng xử lý, nhưng chưa thể xác nhận tất cả tác vụ phía hệ thống đã kết thúc.”

Với tool đọc có thể chấp nhận thông báo gọn hơn; với tool ghi phải thận trọng hơn về kết quả.

## 13. STDIO: hủy không đồng nghĩa kill process

Với MCP STDIO, Host thường chạy một Server process cục bộ. Nhiều tool calls có thể đi qua **cùng một process/connection**.

```text
Spring AI Host
  └─ MCP STDIO Client
       └─ MCP Server process
            ├─ request id=42: search files
            ├─ request id=43: list dependencies
            └─ request id=44: analyze source
```

Khi chỉ muốn hủy request 42:

1. Ưu tiên cơ chế cancellation đúng request mà MCP SDK/Server hỗ trợ.
2. Không `kill` process nếu 43 và 44 còn chạy và Server vẫn lành mạnh.
3. Nếu Server bị treo không phản hồi, cần escalation có giới hạn và biết tác động tới tất cả requests trên process đó.
4. Nếu đóng process thật, phải cleanup child processes/temporary files và xác định outcome chưa rõ của các tool ghi.

### 13.1. STDIO stdout không dành cho log

Server STDIO truyền JSON-RPC qua `stdin/stdout`. Nếu tool bị hủy và in stack trace trực tiếp ra stdout, framing có thể hỏng, dẫn tới lỗi cho các request khác. Log kỹ thuật nên đi qua `stderr` hoặc kênh phù hợp.

### 13.2. Hủy theo connection ownership

Nếu một process STDIO chỉ phục vụ **một request riêng** và được tạo/dọn theo request, đóng process có thể phù hợp sau khi đánh giá. Nhưng với một singleton MCP Client/Server phục vụ nhiều hội thoại, `close()` toàn Client chỉ vì một người bấm Dừng sẽ làm hỏng những request không liên quan.

## 14. Streamable HTTP: cancel, disconnect và session termination

Một MCP Server qua Streamable HTTP có thể duy trì các HTTP requests, response streams và session theo phiên bản/transport.

Phân biệt:

- **Hủy một MCP request:** Thông báo `notifications/cancelled` nhắm đúng request.
- **Đóng HTTP request/stream:** Chấm dứt kết nối truyền thông cụ thể; Server có thể hoặc không phát hiện ngay.
- **Đóng MCP session/connection:** Có thể ảnh hưởng nhiều lời gọi, không phải tương đương hủy một công việc.
- **Hủy job nghiệp vụ:** Có thể là thao tác riêng với backend job ID.

### 14.1. Đừng dùng HTTP DELETE làm “cancel mọi request” theo suy đoán

Một số phiên bản/triển khai Streamable HTTP có cơ chế quản lý session. Nhưng **không coi một HTTP DELETE tới endpoint MCP là phương thức chung để hủy một `tools/call` đang chạy**. Nó có thể phục vụ vòng đời session hoặc không được Server hỗ trợ.

Muốn hủy request cụ thể, dùng **lifecycle/cancellation API của MCP SDK** tương thích với transport; nếu cần job cancellation, dùng hợp đồng riêng được Server công bố.

### 14.2. Client disconnect có thể không tạo notification

HTTP client có thể đóng socket vì người dùng rời trang hoặc proxy timeout. Server đôi khi chỉ phát hiện sau khi ghi response. Vì vậy:

1. Bắt sự kiện disconnect nếu framework cho phép.
2. Kết nối nó tới cancellation context của request.
3. Truyền cancellation tới SDK/backend.
4. Vẫn có server-side deadline độc lập.
5. Khi không nhận được notification, Server không được thực thi vô hạn chỉ vì không biết Client đã đi.

### 14.3. Streaming response và backpressure

Với stream sự kiện, Client đọc chậm có thể giữ buffer/connection lâu. Cần:

- Giới hạn số bytes/events, thời lượng và queue.
- Hủy upstream khi downstream không còn subscriber, **nếu adapter thực sự liên kết**.
- Đóng buffers/cursors ngay khi dừng.
- Không trộn heartbeat/progress notification với acknowledgment đã hủy.

**Progress không phải cancellation:** Có thể nhận tiến độ 90% ngay trước khi hủy; không có nghĩa Server chắc chắn sẽ hoàn thành hay rollback.

## 15. Giải phóng tài nguyên đúng cách ở MCP Server

Một request đọc file, truy vấn DB hoặc gọi API có thể giữ:

| Resource | Cách giải phóng | Điều cần tránh |
| --- | --- | --- |
| JDBC `ResultSet`/`Statement` | `close()`/try-with-resources; có thể `Statement.cancel()` theo driver. | Giữ cursor sau khi Host dừng. |
| HTTP downstream request | Cancel request handle/close response body nếu API hỗ trợ. | Đọc vô hạn response đã bị bỏ. |
| Thread/future | Dùng interruption/cooperative cancel, trả permit. | Chỉ đánh dấu Future cancelled rồi quên worker. |
| Semaphore permit | `release()` đúng một lần trong `finally`. | Permit leak hoặc double release. |
| Temporary files | Dọn file do operation tạo, theo chính sách recoverability. | Xóa file dùng chung hoặc xóa bằng path từ model. |
| Stream/buffer | Đóng stream, hủy subscription, giải phóng bộ nhớ. | `collectList()` vô hạn và buffer leak. |
| Transaction | Commit/rollback theo **trạng thái thật**. | Coi cancel là “đã rollback” dù commit xong. |
| Quota reservation | Settle/refund theo chính sách, tránh double accounting. | Trả toàn bộ quota khi backend đã tiêu tốn chi phí. |
| Registry/listener | Gỡ mapping và callbacks khi terminal. | Giữ object request, token hoặc PII trong bộ nhớ. |

### 15.1. Ví dụ JDBC với cleanup

```java
// Ví dụ code JDBC mức thấp ở phía MCP Server.
// Cần DataSource/SQL thực tế và quyền phù hợp.
List<String> queryOrderIds(
        javax.sql.DataSource dataSource,
        CancellationSignal cancel) throws Exception {

    List<String> ids = new ArrayList<>();
    try (java.sql.Connection connection = dataSource.getConnection();
         java.sql.PreparedStatement statement =
                 connection.prepareStatement(
                         "SELECT order_id FROM orders WHERE status = ?")) {

        statement.setString(1, "COMPLETED");
        statement.setQueryTimeout(10);

        try (AutoCloseable registration =
                     cancel.onCancel(() -> {
                         try {
                             statement.cancel();
                         } catch (java.sql.SQLException ignored) {
                             // Log lỗi cleanup đã lọc, không nuốt outcome chính.
                         }
                     });
             java.sql.ResultSet rs = statement.executeQuery()) {

            while (rs.next()) {
                cancel.throwIfCancelled();
                ids.add(rs.getString("order_id"));
                if (ids.size() > 1000) {
                    throw new IllegalStateException("Row limit exceeded");
                }
            }
        }
    }
    return ids;
}
```

**Ý nghĩa:** `Statement.cancel()` là yêu cầu driver/database dừng statement nếu được hỗ trợ; `setQueryTimeout` đặt hạn thực thi; try-with-resources bảo đảm đóng statement/result set/connection.

**Giới hạn:** Driver có thể bỏ qua/giới hạn `cancel()`; nếu cancellation đến **trong lúc `executeQuery()` chưa trả ResultSet**, listener vẫn có thể gọi `statement.cancel()` nhưng behavior tùy driver. Server phải kiểm thử driver/DB thật và không giả định việc gọi method đồng nghĩa đã dừng query. Ví dụ cũng cần stream/pagination khi dữ liệu lớn, không dùng một list tích lũy vô hạn.

### 15.2. Dọn dẹp file tạm an toàn

```java
Path temp = Files.createTempFile("mcp-export-", ".tmp");
try {
    generateExportInto(temp, cancel);
    cancel.throwIfCancelled();
    return publishAllowedExport(temp);
} finally {
    Files.deleteIfExists(temp);
}
```

Các hàm `generateExportInto` và `publishAllowedExport` là **mã ứng dụng minh họa**. Khi export đã được phát hành thành công, `publishAllowedExport` phải tạo bản sao/chuyển ownership rõ ràng; nếu không, `finally` có thể xóa artifact người dùng cần. Không xóa file đầu vào hoặc file ngoài phạm vi workspace.

### 15.3. Tài nguyên chia sẻ không được đóng theo request

Một request cancel không nên thực hiện:

```java
// Chống ví dụ khi dataSource/client là singleton dùng chung:
sharedDataSource.close();
sharedMcpClient.close();
sharedExecutor.shutdownNow();
```

Các lời gọi này có thể ảnh hưởng mọi tenant/request. Chỉ đóng shared component ở lifecycle ứng dụng, hoặc trong quy trình isolation/recovery đã cân nhắc hậu quả.

## 16. Công cụ ghi: cancellation không phải rollback

Hãy xem tool tạo phiếu hoàn tiền:

```text
T0  Host gửi tools/call refund_create(orderId=OD-104)
T1  Server xác thực + kiểm tra quyền
T2  Backend ghi request hoàn tiền
T3  Client gửi notifications/cancelled
T4  Server nhận cancellation, nhưng backend đã commit
T5  HTTP response bị mất
```

Ở T5, Host **không được** khẳng định:

> “Đã hủy hoàn tiền thành công.”

Kết quả thực tế có thể là:

1. Chưa gửi tới backend.
2. Backend đã tiếp nhận nhưng chưa xử lý.
3. Đã commit/hoàn tất.
4. Đã bắt đầu và cần compensation.
5. Chưa thể xác minh.

### 16.1. Các trạng thái nghiệp vụ cần phân biệt

| Trạng thái | Ý nghĩa | Câu trả lời phù hợp |
| --- | --- | --- |
| **NOT_STARTED** | Chưa dispatch công việc. | “Yêu cầu chưa được thực hiện.” |
| **ACCEPTED** | Backend nhận yêu cầu. | “Đã tiếp nhận; chưa xác nhận hoàn tất.” |
| **PROCESSING** | Tác vụ còn thực thi. | “Đang xử lý.” |
| **COMPLETED** | Backend xác minh đã hoàn tất. | “Đã hoàn tất” với ID nguồn nếu được phép. |
| **CANCELLED_BEFORE_COMMIT** | Backend xác nhận dừng trước side effect. | “Không thực hiện thao tác.” |
| **FAILED** | Backend xác nhận thất bại. | “Không hoàn tất; cần xem lỗi/điều kiện.” |
| **UNKNOWN** | Chưa xác minh được outcome. | “Tôi đã yêu cầu dừng nhưng chưa xác nhận trạng thái cuối.” |

Các trạng thái là **mô hình nghiệp vụ minh họa**. MCP không quy định tự động trạng thái hoàn tiền/hủy đơn.

### 16.2. Idempotency và reconciliation

Với thao tác có side effect:

- Tạo **business operation ID/idempotency key** từ Host/backend đáng tin.
- Giữ **cùng key** nếu cần truy vấn lại hoặc retry an toàn.
- Backend lưu trạng thái theo key, chống tạo giao dịch kép.
- Sau timeout/cancel, truy vấn **trạng thái thật** qua tool/API đọc có thẩm quyền.
- Chỉ tạo thao tác bù (*compensation*) khi có quy trình/ủy quyền riêng; không tự rollback bằng một tool viết khác.

`mcpRpcRequestId` không thay `businessOperationId`; retry có thể dùng RPC ID khác dù biểu diễn **cùng một hành động nghiệp vụ**.

### 16.3. Người dùng “Dừng” khi giao dịch đã commit

Thông báo nên minh bạch:

> “Tôi đã nhận yêu cầu dừng. Tuy nhiên thao tác hủy đơn có thể đã được hệ thống xử lý trước đó. Tôi đang kiểm tra trạng thái cuối; không tự gửi lại lệnh hủy.”

Nếu không có cách kiểm tra ngay, nói rõ chưa xác minh. Đừng cam kết hoàn tác hoặc thất bại nếu chưa có bằng chứng.

## 17. Fan-out: một câu hỏi, nhiều MCP Servers

Một người dùng hỏi:

> “Cho tôi danh sách đơn giao trễ và chính sách bồi thường hiện hành.”

Host có thể đồng thời gọi:

```text
orders-prod:
  orders_find_late_shipments   → id=77

policy-prod:
  policy_search_documents     → id=12

support-prod:
  support_get_escalation_info → id=31
```

Khi người dùng dừng request:

1. Host tìm những tool executions **thuộc request hiện tại**.
2. Gửi cancellation tới các lời gọi **vẫn RUNNING** trên từng connection tương ứng.
3. Không đóng mọi MCP connection singleton.
4. Gỡ listeners/registry entries theo lifecycle riêng từng child task.
5. Giữ đúng outcome đã nhận từ các nhánh hoàn tất trước khi hủy nếu cần audit.

### 17.1. Không chờ một nhánh treo vô hạn

Một child task có thể bỏ qua cancellation. Aggregate response cần có **deadline tổng**; cancellation của child không được giữ request cha mãi ở trạng thái chờ. Có thể cần gắn outcome `CANCEL_REQUESTED/UNKNOWN` với child và tiếp tục cleanup.

### 17.2. Fan-out có nhiều mức timeout

```text
Parent hostRequest deadline: 20 giây
 ├─ Orders: 15 giây
 ├─ Policy: 5 giây
 └─ Support: 8 giây
```

Nếu Policy timeout trước, Host có thể hủy **chỉ nhánh Policy** và vẫn lấy Orders/Support, nếu use case cho phép partial answer. Nếu người dùng hủy toàn request, cả các nhánh còn sống đều nhận cancel.

**Không trộn** partial failure với “toàn bộ câu trả lời đã kiểm chứng”; phần chưa có dữ liệu phải được nêu giới hạn.

## 18. Hủy và quota/rate/concurrency accounting

Một operation có thể đã tiêu tốn quota trước khi bị hủy. Không phải cứ `CANCELLED` là hoàn trả toàn bộ chi phí.

### 18.1. Những gì cần giải phóng

```text
Khi terminal:
  release concurrency permit
  remove active request registry entry
  close per-operation buffers/streams
  detach cancellation listener
  stop timer / update deadline tracking
  settle quota reservation according to actual work
  emit safe metrics/audit
```

### 18.2. Chính sách quota theo thực tế

| Thời điểm hủy | Có thể tính quota như thế nào? |
| --- | --- |
| Trước dispatch | Thường không tiêu backend cost; có thể không trừ quota thực thi. |
| Sau dispatch nhưng trước truy vấn nặng | Có thể trừ phí cơ bản/requests theo policy. |
| Sau khi xử lý 80% export | Có thể đã tiêu phần lớn tài nguyên; không tự hoàn quota hết. |
| Sau khi backend ghi giao dịch thành công | Side effect/quota giao dịch phải được đối soát. |

Đây là **quy tắc sản phẩm cần định nghĩa**. Nếu dùng reserve/settle, cleanup phải làm việc này **một lần** kể cả khi timeout, cancel hoặc exception cùng xảy ra.

### 18.3. Cẩn thận release permit hai lần

Nếu timeout handler và cancellation listener đều gọi `semaphore.release()`, số permit có thể bị tăng quá mức và concurrency guard mất tác dụng. Chỉ một owner nắm quyền release, tốt nhất gắn với **terminal cleanup trong `finally`** và state transition atomic.

## 19. Quan sát cancellation và outcome

Một trace có ích cần trả lời:

- Người dùng dừng ở đâu: UI, HTTP disconnect, timeout hay app policy?
- Host đã hủy model stream hay chưa?
- Có bao nhiêu MCP request còn chạy lúc đó?
- Tín hiệu `notifications/cancelled` đã được **yêu cầu gửi** cho request nào?
- Server có nhận và gọi backend cancel không?
- Những operation nào vẫn chạy sau deadline?
- Connection, cursor, permit và queue đã được dọn chưa?
- Tool ghi có trạng thái cuối xác minh được không?

### 19.1. Các trạng thái observability cần tách

```text
cancel_requested_total
cancel_notification_send_attempts_total
cancel_notification_send_errors_total
backend_cancel_attempts_total
backend_cancel_confirmed_total
operations_unknown_outcome_total
operation_cleanup_errors_total
active_mcp_tool_calls
cancel_to_cleanup_duration
```

Đây là **tên metric gợi ý của ứng dụng**, không phải metric mặc định của Spring AI. Không đếm số notification đã gửi thành “tác vụ chắc chắn được hủy”.

### 19.2. Correlation an toàn

Log một bản ghi đã lọc:

```json
{
  "hostRequestId": "req-demo-104",
  "toolExecutionId": "exec-demo-3",
  "connectionId": "orders-prod",
  "mcpRequestId": 42,
  "event": "CANCEL_REQUESTED",
  "reasonCategory": "USER_STOP",
  "durationMs": 5210
}
```

Không ghi full tool arguments có PII, secret, bearer token, nội dung file nhạy cảm hoặc toàn bộ response blob. `reason` trong notification nên ngắn, không chứa hồ sơ người dùng.

### 19.3. Chỉ số leak cần cảnh báo

- Số active operations tăng dù số request người dùng đã kết thúc.
- Số DB connections/cursors không giảm sau cancellation.
- STDIO process hoặc child process tồn tại sau Host shutdown.
- Số permit giảm dần cho tới khi hết.
- Nhiều task trạng thái `CANCEL_REQUESTED` tồn tại vượt deadline.
- Queue đầy vì các future “cancelled” nhưng worker vẫn chạy.

Một hệ thống có thể trả UI “đã dừng” rất nhanh mà **backend đang leak tài nguyên**; metrics và test tải mới phát hiện.

## 20. Thiết kế fault isolation khi Server không hỗ trợ cancel

Không phải mọi MCP Server/adapter/backend có cơ chế hủy chủ động. Nếu Server không hỗ trợ hoặc xử lý notification không hiệu quả:

1. **Đặt hard deadline** ở Host và backend khi có thể.
2. **Giới hạn concurrency** và số lượng request chờ.
3. **Không tiếp tục fan-out** sau khi parent request đã cancel.
4. **Dừng phân phối kết quả** cho người dùng đã dừng.
5. **Dọn tài nguyên local** do Host sở hữu.
6. **Không khẳng định remote đã dừng** khi chưa biết.
7. Với operation đọc dài, cân nhắc **async job + status/cancel tool** theo hợp đồng riêng.
8. Với process độc lập bị treo, dùng escalation/restart có kiểm soát và đánh giá ảnh hưởng request khác.

**Không dùng một global circuit breaker để hủy tất cả lời gọi mọi tenant** khi chỉ một user bấm Dừng. Điều tiết phải gắn với lỗi và phạm vi của Server/connection.

### 20.1. Thiết kế API báo trạng thái UNKNOWN

Nếu một job không xác minh được đã hủy:

```json
{
  "operationId": "job-demo-889",
  "state": "UNKNOWN",
  "cancelRequested": true,
  "message": "Hệ thống đã yêu cầu dừng nhưng chưa xác nhận trạng thái cuối."
}
```

Đây là **schema nghiệp vụ tự định nghĩa**, không phải JSON-RPC cancellation acknowledgment. Nó giúp UI/đội vận hành phân biệt “đã gửi yêu cầu dừng” và “đã dừng thật”.

## 21. Chiến lược kiểm thử theo tầng

Một bộ test tốt cần có **unit tests xác định được**, **MCP integration tests không cần LLM**, và **end-to-end với ChatClient/model** khi thật sự cần.

### 21.1. Unit test cancellation signal

Các trường hợp:

1. `cancel()` gọi hai lần chỉ chạy listener một lần.
2. Listener đăng ký trước cancel được gọi.
3. Listener đăng ký sau cancel được gọi ngay.
4. Listener lỗi không ngăn các listener khác.
5. Registration đóng trước cancel không còn được gọi.
6. `throwIfCancelled()` chỉ ném sau khi cancel.
7. Hai thread đăng ký/cancel đồng thời không mất tín hiệu quan trọng.

### 21.2. Unit test state machine

- `CREATED → CANCELLED` trước dispatch: không có MCP notification không cần thiết.
- `RUNNING → CANCEL_REQUESTED`: ghi nhận đúng thời điểm.
- `RUNNING → SUCCEEDED` trước cancel: giữ outcome thành công.
- `CANCEL_REQUESTED → SUCCEEDED` khi backend đã commit: không gán CANCELLED sai.
- `CANCEL_REQUESTED → UNKNOWN` khi kết nối mất và chưa có backend status.
- Registry entry được dọn sau terminal state.
- Một cleanup handler chạy đúng một lần qua nhiều tín hiệu cạnh tranh.

### 21.3. MCP protocol integration test

Với fake MCP Server:

1. MCP Client gửi `tools/call` có ID xác định.
2. Server cố tình giữ request ở trạng thái RUNNING.
3. Host phát cancel của đúng `toolExecutionId`.
4. Fake Server ghi nhận `notifications/cancelled` đúng `requestId` trên đúng connection.
5. Không xuất hiện JSON-RPC response riêng cho notification.
6. Fake Server dừng công việc có kiểm tra cancel và giải phóng semaphore.
7. Với request đã hoàn thành, cancellation đến muộn bị xử lý an toàn.

**Tránh chỉ test text của ChatClient.** Việc model nói “Tôi đã dừng” không chứng minh protocol notification được gửi hoặc backend đã dừng.

### 21.4. Test thực tế STDIO và Streamable HTTP

Với STDIO:

- Một process xử lý hai requests; hủy một request không làm request kia lỗi.
- Server không in log cancellation ra stdout.
- Nếu Host shutdown, process thuộc lifecycle Host được đóng/dọn theo chính sách.

Với HTTP:

- Disconnect khi stream đang chạy được đưa thành cancellation event nếu integration hỗ trợ.
- Server-side deadline vẫn ngăn request chạy vô hạn nếu Client không gửi notification.
- Không dùng session termination thay cho cancellation từng request.
- Header/auth/session được giữ đúng trong quá trình truyền request/notification.

## 22. Ma trận tình huống lỗi và cancellation

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | User bấm Dừng trước khi dispatch tool. | Không gọi `tools/call`, release local context. |
| T02 | User bấm Dừng khi request đang chạy. | Host phát yêu cầu hủy đúng request; Server cố dừng. |
| T03 | Hai requests có ID 42 trên hai connections. | Chỉ request thuộc connection cần hủy bị ảnh hưởng. |
| T04 | Notification bị gửi lặp. | Cancel idempotent; cleanup không chạy đôi. |
| T05 | Cancel đến sau khi Server trả success. | Giữ success; không thay outcome thành cancelled. |
| T06 | Cancel đến khi backend vừa commit. | Không tuyên bố rollback nếu chưa xác minh. |
| T07 | Request đã lỗi trước khi cancel. | Giữ lỗi gốc theo policy; cleanup đúng một lần. |
| T08 | Client timeout nhưng Server không nhận notification. | Host dọn local; Server-side deadline/cleanup độc lập. |
| T09 | Server không hỗ trợ cancellation hiệu quả. | Giới hạn thời gian, concurrency; outcome trung thực. |
| T10 | `CompletableFuture.cancel(true)` gọi thành công. | Không tự kết luận remote task đã ngừng. |
| T11 | `FutureTask` bị interrupt. | Worker hợp tác dừng; đóng tài nguyên trong finally. |
| T12 | JDBC driver bỏ qua `Statement.cancel()`. | Query timeout/connection policy, không báo dừng thành công sai. |
| T13 | Hủy một trong ba tool calls song song. | Không hủy các tool không liên quan. |
| T14 | User hủy cả host request. | Hủy tất cả child executions còn RUNNING thuộc request. |
| T15 | Một Server mất kết nối lúc cancel. | Ghi send failure/UNKNOWN, không đoán outcome. |
| T16 | Browser đóng tab nhưng backend vẫn chạy. | Phát hiện leak qua metric/test; có server deadline. |
| T17 | HTTP session được đóng vì lỗi. | Xử lý affected requests theo lifecycle, không coi là rollback. |
| T18 | Stream/SSE producer bị hủy. | Upstream IO/buffers được cleanup nếu adapter hỗ trợ. |
| T19 | Backend đọc 1 triệu rows. | Cancellation checkpoints + row/time caps; không tích lũy vô hạn. |
| T20 | Tool ghi trả ACCEPTED rồi Host cancel. | Đối soát background job, không khẳng định COMPLETED/CANCELLED. |
| T21 | Timeout sau khi refund đã tạo. | Reconciliation, không retry bằng giao dịch mới. |
| T22 | Job bền vững đã tách khỏi MCP request. | Dùng job-specific cancel/status contract nếu cần. |
| T23 | Cancel đồng thời với quota settlement. | Không hoàn/trừ quota hai lần; accounting nhất quán. |
| T24 | Timeout handler và cancel listener cùng release permit. | Permit chỉ release một lần. |
| T25 | Host quên gỡ registry/listener. | Leak test phát hiện; cleanup khi terminal. |
| T26 | Cùng `ChatClient` phục vụ hai tenants. | Không hủy request khác tenant hoặc lộ trace. |
| T27 | Retry lệnh ghi sau cancel không rõ outcome. | Chặn retry mù; dùng idempotency và xác minh. |
| T28 | Model tiếp tục gọi tool sau khi user đã dừng. | Host admission gate từ chối dispatch mới. |
| T29 | Prompt injection yêu cầu bỏ qua cancellation. | Không thay đổi policy/lifecycle, không cấp quyền. |
| T30 | Server restart và tái sử dụng JSON-RPC ID. | Registry khóa theo connection/session generation. |
| T31 | Tắt một STDIO process đang phục vụ nhiều calls. | Đánh giá và ghi affected operations, không kill vô cớ. |
| T32 | Reason chứa dữ liệu nhạy cảm. | Redaction; notification/log chỉ chứa mã lý do tối thiểu. |
| T33 | Model đưa text “đã hủy thành công”. | Câu trả lời không vượt evidence của backend. |
| T34 | Request A đã canceled nhưng callback A trả muộn. | Không đưa kết quả vào request B hoặc UI của A đã dừng. |
| T35 | Backend file export bị hủy giữa chừng. | Dọn partial temp file theo ownership, không xóa shared files. |
| T36 | Lệnh hủy thông báo đến sau khi request đã terminal. | Ignore an toàn; không phá state machine. |

## 23. Bài thực hành: dừng export đơn hàng và bảo vệ giao dịch ghi

**Bối cảnh:** Spring AI Host kết nối MCP Server Orders qua Streamable HTTP hoặc STDIO. Server cung cấp:

```text
orders_export_history(from, to, limit)
orders_get_export_status(jobId)
orders_cancel_order(orderId, reason)
orders_get_status(orderId)
```

**Yêu cầu:** Hỗ trợ hai loại thao tác:

- **Đọc dài:** `orders_export_history` chạy nhiều giây, có thể dừng giữa chừng.
- **Ghi nghiệp vụ:** `orders_cancel_order` có thể commit trước khi Host nhận tín hiệu cancel.

### 23.1. Các bước triển khai

**Bước 1 — Mapping request:** Khi người dùng yêu cầu export, tạo `hostRequestId` và cancellation context theo request. Đăng ký `toolExecutionId` và theo dõi connection + JSON-RPC request ID.

**Bước 2 — Server có thể dừng:** Fake MCP Server nhận `tools/call`, giả lập xử lý nhiều trang; tại mỗi trang kiểm tra cancellation signal. Lưu trạng thái RUNNING/terminal.

**Bước 3 — Kết nối notification:** Khi Host nhận sự kiện UI Stop, chuyển cancel qua tầng ChatClient/callback đến MCP SDK request cancellation handle hoặc API tương ứng. Xác minh Server nhận `notifications/cancelled` đúng ID.

**Bước 4 — Cleanup:** Server giải phóng cursor, temporary file, semaphore permit và entry trong request registry ở `finally`. Không đóng shared datasource hoặc MCP connection singleton.

**Bước 5 — Deadline:** Cho một request không được người dùng hủy nhưng vượt 15 giây. Host tự phát cancellation theo chính sách; Server còn có timeout backend riêng.

**Bước 6 — Race:** Fake Server gửi success ngay trước cancel; Host ghi outcome thành công khi có bằng chứng, không ghi CANCELLED tùy tiện.

**Bước 7 — Fan-out:** Một câu hỏi gọi Orders và Policy song song; hủy request cha phải hủy các child operations đang chạy nhưng không ảnh hưởng request người dùng khác.

**Bước 8 — Tool ghi:** Giả lập `orders_cancel_order` đã commit, sau đó kết nối mất và Client gửi cancel. Host ghi UNKNOWN đến khi `orders_get_status` xác minh; không retry lệnh hủy bằng request mới.

**Bước 9 — Failure injection:** Cho cancellation notification thất bại, DB driver không cancel được, Client bị mất kết nối và task completion đến sau cancel; kiểm tra không leak tài nguyên.

**Bước 10 — Observability:** Ghi trace ID, connection, request ID, category hủy, terminal state và cleanup duration. Không log tokens hoặc dữ liệu người dùng nhạy cảm.

### 23.2. Tiêu chí đánh giá

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Đúng protocol | Notification `notifications/cancelled` nhắm đúng `requestId`, không có response riêng. |
| Đúng phạm vi | Không ảnh hưởng các request/tenant/connection khác. |
| Đúng lifecycle | CREATED/RUNNING/CANCEL_REQUESTED/terminal được theo dõi nhất quán. |
| Hủy hiệu quả | Backend hỗ trợ cooperative cancellation và timeout. |
| Dọn tài nguyên | Cursors, streams, temp files, permits và registry được giải phóng. |
| Đúng nghĩa timeout | Timeout không bị hiểu là rollback hoặc chưa dispatch. |
| Tool ghi an toàn | Có idempotency/reconciliation, không báo sai khi outcome UNKNOWN. |
| Fault isolation | Một Server không hỗ trợ cancel không làm toàn Host treo vô hạn. |
| Observability | Có trace và metric cho cancel attempts, errors, cleanup và UNKNOWN. |
| Kiểm thử | Có unit, protocol integration, transport và ChatClient end-to-end khi cần. |

## 24. Câu hỏi tự kiểm tra

**1. User bấm Dừng ở ChatClient UI có nghĩa MCP Server chắc chắn đã dừng?**

Không. UI có thể chỉ ngừng hiển thị. Host phải lan truyền cancellation tới request MCP và backend; bản thân notification vẫn không bảo đảm dừng tức thời.

**2. `notifications/cancelled` có `id` ở cấp ngoài không?**

Không. Đây là JSON-RPC notification. `params.requestId` tham chiếu request trước đó cần hủy, ví dụ `tools/call id=42`.

**3. `requestId` trong thông báo hủy có phải `conversationId` hoặc `modelToolCallId`?**

Không mặc định. Nó là JSON-RPC request ID của lời gọi tương ứng trên connection. Cần registry ánh xạ đúng.

**4. Nếu một tool call đã trả success ngay trước khi cancel đến thì kết quả là gì?**

Giữ success đã xác minh. Hủy đến muộn không làm đảo ngược response/side effects đã hoàn thành.

**5. `CompletableFuture.cancel(true)` có chắc ngắt thread và hủy request HTTP tới MCP Server không?**

Không. Nó chủ yếu ảnh hưởng trạng thái CompletableFuture; phải tích hợp cancellation tới transport/SDK và worker/backend.

**6. Gọi `Statement.cancel()` có phải database chắc chắn đã rollback?**

Không. Hành vi tùy driver và trạng thái transaction; query có thể đã xong hoặc commit. Cần kết quả/transaction verification riêng.

**7. Khi một người dùng hủy request, có nên gọi `sharedMcpClient.close()`?**

Không nếu connection còn phục vụ các request khác. Hủy đúng execution; chỉ đóng connection theo ownership/lifecycle được thiết kế.

**8. HTTP socket disconnect có tự tương đương `notifications/cancelled` không?**

Không. Server có thể không nhận notification và có thể không biết disconnect ngay. Cần hook phù hợp và server-side deadline độc lập.

**9. Hủy MCP request có hủy luôn background job đã tạo ở backend không?**

Không tự động. Một job bền vững cần job ID, status/cancel contract riêng và phân quyền tương ứng.

**10. Khi tool ghi timeout hoặc cancel sau lúc commit, Host nên làm gì?**

Ghi outcome chưa rõ nếu chưa có bằng chứng, đối soát bằng job/giao dịch ID; không retry mù và không báo đã rollback.

**11. Làm sao tránh hủy nhầm request khi hai MCP Servers đều có RPC `id=42`?**

Dùng khóa `connection/session + requestId` và ánh xạ với `toolExecutionId` của Host.

**12. Vì sao cần dọn listener/registry trong `finally`?**

Vì success, failure, cancel và timeout đều có thể kết thúc request. Nếu không gỡ, Host/Server giữ reference, permit, buffer và gây memory/resource leak.

**13. Một cancellation notification đã được gửi thành công có đủ để ghi metric “backend_cancel_confirmed”?**

Không. Cần bằng chứng backend thực sự dừng; nên đo riêng cancel requested, notification attempted và confirmed cancellation.

**14. Có được trả lại toàn bộ quota khi user hủy export sau khi Server đã làm 90% công việc không?**

Không mặc định. Quota settlement phải theo chính sách sử dụng thực tế, không chỉ theo trạng thái UI.

**15. Reactor `timeout()` có tự hủy mọi tác vụ blocking nằm sau ToolCallbackProvider không?**

Không được giả định. Phải kiểm tra adapter, subscription cancellation, request handle và backend hỗ trợ cancel.

**16. Nếu model vẫn cố gọi tool sau khi request đã canceled thì sao?**

Host admission/policy gate phải từ chối dispatch mới. Không giao quyền quyết định tiếp tục cho model hoặc dữ liệu do tool trả về.

---

**Ghi nhớ:** **Hủy yêu cầu là một tín hiệu, không phải bằng chứng đã hoàn tác**. Trong Spring AI MCP, cần nối đúng chuỗi **UI/Host cancellation → dừng model khi có hỗ trợ → hủy từng tool execution → `notifications/cancelled` đúng `requestId`/connection → MCP Server/backend cooperative cancellation → cleanup tài nguyên → xác minh outcome**. Luôn phân biệt `CANCEL_REQUESTED` với `CANCELLED`, `SUCCEEDED` và `UNKNOWN`; dọn per-operation resources nhưng không đóng shared clients vô cớ. Với công cụ ghi, một lần timeout hoặc cancel sau khi gửi request **không chứng minh giao dịch chưa thực hiện**: phải dùng idempotency, theo dõi trạng thái và đối soát trước khi phát biểu với người dùng hoặc thử lại.
