# Liên kết hội thoại, request MCP và lời gọi dịch vụ bằng correlation ID

> **Mục tiêu bài học:** Thiết kế khả năng truy vết một yêu cầu của người dùng đi qua **Spring AI `ChatClient` → model/tool callback → MCP Client → MCP Server → backend**. Bạn sẽ phân biệt `conversationId`, `turnId`, `toolCallId`, `MCP JSON-RPC id`, `traceId`/`spanId`, `correlationId` và `businessOperationId`; biết chọn nơi sinh và lan truyền chúng, nối logs–traces–metrics mà không lộ dữ liệu nhạy cảm, kiểm soát fan-out/retry/async và kiểm thử chứng cứ trên cả STDIO lẫn Streamable HTTP.

**Vị trí bài học:** Bài thuộc chương **Quan sát hệ thống và tối ưu hiệu năng** của module **SPRING_AI_MCP**. Spring AI cho phép ứng dụng AI dùng Model Context Protocol để truy cập **tools, resources và prompts** theo hợp đồng thống nhất; xây MCP Server/Client, tích hợp `ChatClient`, chọn transport, kiểm soát quyền và thử các tình huống lỗi. Muốn tìm nguyên nhân tool chậm, trả lỗi hoặc bị gọi hai lần, chúng ta cần biết **lời gọi nào thuộc lượt hội thoại nào, qua Server nào và tạo tác dụng gì ở backend**.

**Phạm vi kỹ thuật:** Ví dụ về Micrometer Observation, Spring Security, Spring AI và MCP Java SDK biểu diễn **kiến trúc tích hợp**. API callback/transport hook, cấu hình auto-observation, metric names và khả năng truyền trace context thay đổi theo phiên bản. Các tên như `app.mcp.observability.*`, `ConversationContext` hoặc `McpExecutionTraceContext` là **kiểu/cấu hình do ứng dụng định nghĩa**, không phải chuẩn bắt buộc của MCP. Khi triển khai phải đối chiếu phiên bản dependency đã khóa và quan sát HTTP/STDIO thật.

## 1. Bài toán: “Đơn hàng bị kiểm tra hai lần là vì sao?”

Người dùng hỏi:

> “Đơn OD-104 đang ở đâu và nếu giao chậm thì áp dụng chính sách nào?”

Host có `ChatClient` và hai MCP Servers:

```text
orders-mcp:  orders_get_status(orderId)
policy-mcp:  policy_search_documents(query)
```

Một lượt hỏi có thể diễn ra như sau:

```text
HTTP POST /chat
  └─ ChatClient request
      ├─ model response: 2 tool calls
      │   ├─ Orders MCP: tools/call id=7
      │   │   └─ Orders Service: GET /orders/OD-104
      │   └─ Policy MCP: tools/call id=3
      │       └─ Search Service: POST /documents/search
      └─ model response: câu trả lời tổng hợp
```

Khi người dùng phàn nàn “mất 12 giây và tool Orders bị gọi hai lần”, bạn cần trả lời:

- Hai lần gọi Orders thuộc **cùng user turn** hay hai lượt hỏi khác nhau?
- Tool có bị model đề nghị hai lần, hay một lần gọi đã bị **HTTP retry**?
- JSON-RPC `id=7` là request nào, trên **connection** nào?
- Thời gian chậm do model, queue tại Host, khởi tạo MCP Client, MCP Server, DB hay downstream HTTP?
- Lời gọi thứ hai có làm phát sinh tác dụng phụ không?
- Có được phép tra log theo `orderId` hay cần một ID không chứa dữ liệu cá nhân?

**Không đủ** nếu logs chỉ ghi: `INFO calling orders_get_status`. Cần một thiết kế tương quan theo nhiều cấp và giới hạn tin cậy.

## 2. Correlation ID là gì và không phải là gì?

**Correlation ID** là mã định danh do hệ thống dùng để nối những sự kiện thuộc cùng một phạm vi nghiệp vụ/kỹ thuật. Nó hữu ích khi truy vấn logs, tra traces và điều tra lỗi.

Không phải mọi ID đều cùng ý nghĩa. Một ID đúng tại tầng JSON-RPC có thể hoàn toàn không phù hợp làm ID của cuộc hội thoại.

| ID | Phạm vi | Ai sinh/điều khiển? | Dùng để |
| --- | --- | --- | --- |
| **`conversationId`** | Một hội thoại kéo dài nhiều lượt. | Host/ứng dụng đáng tin. | Liên hệ các turn, lịch sử/hỗ trợ người dùng. |
| **`turnId`** | Một lượt user → assistant. | Host. | Gom tool calls, model requests, retries của một lượt. |
| **`hostRequestId`** | Một HTTP/API request vào Host. | Gateway/Host. | Tìm log của lần gọi HTTP cụ thể. |
| **`modelToolCallId`** | Một đề nghị tool do model/provider phát. | Model provider/adapter. | Liên hệ đề nghị tool với tool result của model protocol. |
| **`toolExecutionId`** | Một lần Host thực thi callback/tool. | Host. | Theo dõi admission, authorization, timeout, retries. |
| **`mcpConnectionId`** | Một kết nối Client–Server được cấu hình. | Registry đáng tin của Host. | Biết tool được gửi đến Server nào. |
| **`mcpRpcRequestId`** | Một request JSON-RPC trên MCP connection/session. | Bên phát request. | Ghép request/response, `notifications/cancelled`. |
| **`traceId`** | Một distributed trace. | Hệ tracing, có thể nối từ upstream đáng tin. | Gom spans giữa các thành phần. |
| **`spanId`** | Một hoạt động/span trong một trace. | Tracer. | Xác định duration, parent–child, lỗi của từng bước. |
| **`backendRequestId`** | Một request downstream cụ thể. | Service/gateway đích. | Tra log API/DB/gateway ở backend. |
| **`businessOperationId`** | Một hành động nghiệp vụ bền vững. | Application/backend. | Idempotency, đối soát giao dịch, async job status. |

**Điểm quan trọng:** Một `traceId` không phải `conversationId`. Một hội thoại dài thường có **nhiều traces**, một trace cho mỗi turn hoặc request. Ngược lại, một turn có thể tạo nhiều child spans và đôi khi nhiều traces liên kết nếu chạy qua hàng đợi/batch.

### 2.1. Ví dụ một chuỗi ID có ý nghĩa

```text
conversationId     = conv-demo-2f8d
turnId             = turn-demo-013
hostRequestId      = http-demo-9ca4
traceId            = 4bf92f3577b34da6a3ce929d0e0e4736

modelToolCallId     = model-tool-demo-A
toolExecutionId     = exec-demo-102
mcpConnectionId     = orders-prod
mcpRpcRequestId     = 7
backendRequestId    = svc-req-demo-44
businessOperationId = none (tool chỉ đọc)
```

Các giá trị đều là **fixture giả**, không phải định danh hệ thống thật.

### 2.2. Hai loại ID dễ bị dùng sai

**JSON-RPC `id`** chỉ dùng để ghép request với response **trong bối cảnh kết nối/protocol**. Client của Orders và Client của Policy **đều có thể sử dụng `id=7`**. Nếu tra logs chỉ bằng số 7, bạn có thể ghép sai hai Server.

**`modelToolCallId`** do model provider cấp cho câu trả lời tool-calling. Nó **không phải** JSON-RPC request ID của MCP Client. Tầng Spring AI có thể biến một đề nghị tool thành một hoặc nhiều attempt thực thi qua adapter; cần `toolExecutionId` riêng để nối.

## 3. Phân biệt log correlation và distributed tracing

**Log correlation** trả lời: “Những log entries nào cùng liên quan tới một request/turn/tool execution?”

**Distributed tracing** trả lời: “Những hoạt động nào là con của hoạt động nào, mất bao lâu, lỗi ở bước nào?”

**Metrics** trả lời: “Tình trạng chung có thay đổi không — latency p95, error rate, số calls in-flight, số retries?”

```mermaid
flowchart LR
    U["User turn<br/>turnId"] --> T["Trace<br/>traceId"]
    T --> S1["Span: Host HTTP request"]
    S1 --> S2["Span: ChatClient/model"]
    S2 --> S3["Span: MCP tool execution"]
    S3 --> S4["Span: MCP Server tool handler"]
    S4 --> S5["Span: Backend HTTP/DB"]
    S1 -.-> L["Structured logs<br/>traceId + turnId"]
    S3 -.-> L
    S4 -.-> L
    S5 -.-> L
    S3 -.-> M["Metrics<br/>tool + duration + outcome"]
    S4 -.-> M
```

**Một span có `traceId` + `spanId`; các spans cùng trace có thể có parent–child hoặc links.** Logs thường bổ sung các business-oriented IDs như `conversationId` và `toolExecutionId` để bạn tra trực tiếp bằng ID hỗ trợ khách hàng mà không phải đoán trace.

### 3.1. Nên dùng cả ID “ổn định” và trace ID

Một `conversationId` tồn tại qua nhiều lần refresh, thậm chí nhiều ngày; nó giúp xem lịch sử.

Một `traceId` thường tồn tại trong khoảng thời gian của **một request/workflow trace**; nó giúp xem cây latency. Gắn `conversationId` như **log field** hoặc span attribute có kiểm soát, không thay trace ID bằng conversation ID.

### 3.2. Correlation không tự chứng minh quan hệ nhân quả

Hai events cùng `conversationId` không chắc thuộc cùng một tool call. Một vài thao tác nền có thể chạy sau khi turn đã hoàn thành. Ngược lại, hai events có trace IDs khác nhau vẫn có thể thuộc cùng một `businessOperationId` nếu chạy qua queue và hồi phục sau restart.

Muốn giải thích chính xác, cần **các ID theo tầng + parent/span links + trạng thái nghiệp vụ** chứ không “copy cùng một string vào tất cả các field”.

## 4. Vẽ cây hoạt động cho một lượt hỏi có hai tool

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Spring AI Host
    participant M as Model
    participant C1 as Orders MCP Client
    participant S1 as Orders MCP Server
    participant B as Orders Service
    participant C2 as Policy MCP Client
    participant S2 as Policy MCP Server
    U->>H: Chat turn (conversationId, turnId)
    H->>H: Start trace + host span
    H->>M: Model request
    M-->>H: tool calls: Orders và Policy
    par Orders branch
        H->>C1: Execute tool (toolExecutionId=A)
        C1->>S1: tools/call (MCP id=7)
        S1->>B: GET /orders/OD-104 (trace context)
        B-->>S1: Status + backend request ID
        S1-->>C1: JSON-RPC response id=7
    and Policy branch
        H->>C2: Execute tool (toolExecutionId=B)
        C2->>S2: tools/call (MCP id=7)
        S2-->>C2: JSON-RPC response id=7
    end
    H->>M: Tool results, tổng hợp
    M-->>H: Answer
    H-->>U: Kết quả và request reference
```

Hai Server cùng có `id=7` **không hề mâu thuẫn**. Mỗi nhánh phải được phân biệt bởi `mcpConnectionId`/session và `toolExecutionId`, còn tracing quan sát quan hệ cha/con hoặc links khi context propagation được hỗ trợ.

### 4.1. Phạm vi một turn và một model call

Một turn có thể gọi model nhiều lần: lần đầu model đề xuất tool, Host chạy tool, sau đó model sinh câu trả lời. Nếu log chỉ có `modelRequestId` mà không có `turnId`, các model requests thuộc cùng turn có thể khó ghép.

Gợi ý:

```text
turnId
  modelRequestId #1
    modelToolCallId A -> toolExecutionId A
    modelToolCallId B -> toolExecutionId B
  modelRequestId #2
    assistant answer
```

Một `modelToolCallId` có thể thiếu hoặc khác cấu trúc tùy provider. Cần fallback bằng `toolExecutionId` do Host tạo, không tự bịa “ID chính thức của model” từ timestamp.

## 5. Đường đi giữa các tầng: ID nào phải được giữ ở đâu?

| Ranh giới | Nên giữ | Không nên giả định |
| --- | --- | --- |
| Browser → Spring AI Host | Authenticated session, `conversationId`, new `turnId`, request/trace context. | Client tự điền userId/trace header là đáng tin. |
| Host → `ChatClient` | Turn context, observation/span hiện hành. | Một prompt tự mang trace context xuống tool. |
| Model → ToolCallback | Model tool-call ID nếu provider cung cấp, cùng `toolExecutionId` mới. | Model tự tạo/ủy quyền correlation ID. |
| ToolCallback → MCP Client | Connection identity, tool execution context, deadline. | JSON-RPC ID bằng model tool-call ID. |
| MCP Client → Server qua HTTP | W3C trace context qua transport hook nếu tương thích, auth riêng. | Tất cả SDK tự truyền mọi custom header. |
| MCP Client → Server qua STDIO | JSON-RPC `id`, process/connection identity; có thể cần bridge riêng cho trace. | STDIO có HTTP headers hoặc env theo từng request. |
| MCP Server → downstream HTTP | Tracing propagation qua HTTP client/observation đã cấu hình. | `tools/call` tự làm backend cùng trace nếu context chưa được nối. |
| Server → DB/job | Span/activity, backend job ID, idempotency ID nếu tác vụ ghi. | DB tự hiểu conversation ID. |
| Backend → Host response | Outcome, backend request/job reference đã được phép lộ. | Một tool result thành công chứng minh toàn bộ workflow đã kết thúc. |

**Bắt buộc phân biệt:** Correlation là **dữ liệu phục vụ quan sát**; authorization/identity có nguồn tin cậy riêng. `traceparent` hay `X-Correlation-ID` không phải bằng chứng một người có quyền đọc đơn hàng.

## 6. Tạo context ở biên Spring AI Host

Ví dụ một Spring Boot API nhận câu hỏi và tạo `turnId` mới. Context phải đến từ **lớp Host đáng tin**; user gửi một string tự xưng “admin conversation” không có nghĩa Host phải chấp nhận nó.

### 6.1. DTO tối giản (kiểu ứng dụng, không phải SDK)

```java
import java.util.UUID;

public record ConversationContext(
        String conversationId,
        String turnId,
        String hostRequestId,
        String authenticatedPrincipalId,
        String tenantId) {

    public static String newOpaqueId(String prefix) {
        return prefix + "-" + UUID.randomUUID();
    }
}
```

Ứng dụng có thể có conversation IDs được lưu persistent, không cần luôn tạo mới. `newOpaqueId` chỉ là ví dụ sinh ID không suy ra người dùng/đơn hàng từ string.

### 6.2. Ai sở hữu `conversationId`?

Phương án thường gặp:

1. Host tạo một conversation khi người dùng bắt đầu và lưu quyền sở hữu.
2. Các lượt sau Client gửi conversation reference.
3. Host kiểm tra user/tenant **có quyền với conversation đó**.
4. Host tạo `turnId` mới cho mỗi lượt.
5. Conversation ID chỉ được dùng làm **tham chiếu**, không cho phép truy cập lịch sử nếu thiếu xác thực/authorization.

**Không dùng conversation ID như bearer token**. Một người đoán hoặc lấy được conversation ID không được phép xem nội dung hội thoại của người khác.

### 6.3. Ví dụ controller Spring Boot (rút gọn)

```java
// Application-specific API; các service/record do dự án định nghĩa.
@PostMapping("/chat")
public ResponseEntity<ChatResponse> chat(
        @RequestBody ChatRequest input,
        Authentication authentication) {

    // Authentication được Spring Security xác thực trước đó.
    String principalId = authentication.getName();
    String conversationId = conversationAccess.requireOwned(
            input.conversationId(), authentication);

    ConversationContext context = new ConversationContext(
            conversationId,
            ConversationContext.newOpaqueId("turn"),
            ConversationContext.newOpaqueId("req"),
            principalId,
            tenantResolver.fromAuthenticatedPrincipal(authentication));

    ChatResponse output = chatWorkflow.answer(input.message(), context);
    return ResponseEntity.ok(output);
}
```

Đây là **ví dụ ghép kiến trúc**, không đầy đủ imports, validation và CSRF. Không suy ra từ code rằng một method `conversationAccess.requireOwned` hoặc `chatWorkflow.answer` là API Spring AI có sẵn.

## 7. Truyền ID trong logs: MDC hữu ích nhưng có giới hạn

Với ứng dụng Java đồng bộ, **SLF4J MDC** cho phép gắn trường log với thread hiện tại:

```java
import org.slf4j.MDC;

void handleTurn(ConversationContext context) {
    try (MDC.MDCCloseable conversation =
                    MDC.putCloseable("conversationId", context.conversationId());
         MDC.MDCCloseable turn =
                    MDC.putCloseable("turnId", context.turnId());
         MDC.MDCCloseable request =
                    MDC.putCloseable("hostRequestId", context.hostRequestId())) {

        log.info("Chat turn started");
        chatWorkflow.answerWithContext(context);
    }
}
```

Các trường `conversationId`, `turnId` là dữ liệu log; không ghi nội dung prompt hoặc access token vào MDC.

### 7.1. Ví dụ structured log

```json
{
  "timestamp": "2026-11-28T10:00:01Z",
  "level": "INFO",
  "service": "spring-ai-host",
  "event": "mcp.tool.invoke",
  "conversationId": "conv-demo-2f8d",
  "turnId": "turn-demo-013",
  "hostRequestId": "http-demo-9ca4",
  "toolExecutionId": "exec-demo-102",
  "mcpConnectionId": "orders-prod",
  "tool": "orders_get_status",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7"
}
```

Đây là log **được thiết kế cho bài học**, không phải định dạng mặc định của Spring Boot. Log framework cần được cấu hình để đưa MDC/tracing fields vào JSON/console format.

### 7.2. MDC không tự đi qua mọi thread

MDC thường là thread-local. Khi công việc chuyển sang `@Async`, `ExecutorService` hoặc Reactor, **MDC có thể mất** hoặc tệ hơn là **rò sang request khác** nếu context không được clear/restore.

Tránh:

```java
MDC.put("turnId", context.turnId());
executor.submit(() -> callMcpTool());
// Không chắc task chạy trên thread này hoặc nhận MDC tương ứng.
```

Thay vào đó:

- Truyền một `ConversationContext` được xác thực **tường minh** tới operation.
- Dùng context propagation utilities/TaskDecorator/Micrometer context-propagation phù hợp.
- Với reactive, dùng Reactor `Context` và tích hợp context propagation đã được kiểm thử.
- Trong worker thread, restore/clear MDC trong `finally`.
- Không dùng `InheritableThreadLocal` như giải pháp tổng quát cho thread pools.

### 7.3. Ví dụ wrapper executor bảo toàn MDC theo snapshot

```java
import org.slf4j.MDC;
import java.util.Map;
import java.util.concurrent.Executor;

static Executor mdcPropagating(Executor delegate) {
    return runnable -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();
        delegate.execute(() -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                runnable.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        });
    };
}
```

**Giới hạn quan trọng:** Wrapper này chỉ truyền **MDC logging map**, không mặc định truyền **OpenTelemetry/Micrometer trace context, SecurityContext, Reactor Context** hoặc quyền truy cập. Với trace thực sự, dùng propagation API tương ứng. Không lấy dữ liệu có quyền từ MDC vì MDC có thể được gán trong logging context mà không có chứng thực.

## 8. Micrometer Observation và tracing trong Spring Boot

Với Spring Boot/Spring AI, hướng triển khai phổ biến là tận dụng **Micrometer Observation** cho các hoạt động có thời lượng và **Micrometer Tracing** (bridge tới OpenTelemetry hoặc Brave tùy stack) cho distributed traces.

Một luồng logic:

```text
ObservationRegistry
  -> observations (HTTP, model calls, custom MCP tool activity)
  -> observation handlers / tracing bridge
  -> spans + trace/span IDs
  -> exporter / collector / trace backend

Meters (counters, timers, gauges)
  -> metrics backend / dashboard / alerts
```

**Cảnh báo:** Không phải mọi version của Spring AI MCP Client tự tạo span cho mỗi `tools/call`. Nếu muốn span **từ Host tool callback đến MCP Server** thì cần xác minh instrumentation hiện hữu, sau đó bổ sung phần thiếu; không tạo hai spans trùng nếu SDK đã quan sát cùng operation.

### 8.1. Dependencies/khả năng thường cần

```text
spring-boot-starter-actuator
micrometer-tracing-bridge-otel    (nếu dùng OpenTelemetry bridge)
OTLP exporter hoặc instrumentation/exporter phù hợp backend
MCP Java SDK / Spring AI MCP starter đã chọn
```

Chỉ là **danh mục khả năng để thiết kế**, không phải bộ artifact và BOM bất biến cho mọi Spring Boot release. Phải khóa phiên bản tương thích; không thêm nhiều tracing bridges cùng lúc một cách vô ý.

### 8.2. Ví dụ cấu hình mức ứng dụng

```yaml
management:
  tracing:
    sampling:
      probability: 0.1

# Đây là policy app TỰ ĐỊNH NGHĨA, không phải Spring AI property.
app:
  mcp:
    observability:
      log-conversation-id: true
      trace-tool-execution: true
      redact-tool-arguments: true
      metrics-per-connection: true
```

`management.tracing.sampling.probability` là một cấu hình Spring Boot phổ biến trong những phiên bản hỗ trợ Micrometer tracing, nhưng cách cấu hình OTLP exporter, endpoint và auto-instrumentation **cần xem đúng release**. `app.mcp.observability` hoàn toàn chưa có tác dụng nếu ứng dụng không bind và dùng nó.

### 8.3. Tạo custom Observation cho một tool execution

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class ObservedMcpToolExecutor {
    private final ObservationRegistry registry;
    private final ToolInvoker delegate; // interface ứng dụng, không phải SDK

    public ObservedMcpToolExecutor(
            ObservationRegistry registry, ToolInvoker delegate) {
        this.registry = registry;
        this.delegate = delegate;
    }

    public ToolResult execute(ToolRequest request) {
        Observation observation = Observation
                .createNotStarted("app.mcp.tool.execute", registry)
                .lowCardinalityKeyValue(
                        "mcp.connection", request.trustedConnectionId())
                .lowCardinalityKeyValue(
                        "tool.name", request.approvedToolName())
                .start();

        try (Observation.Scope scope = observation.openScope()) {
            return delegate.invoke(request);
        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        } finally {
            observation.stop();
        }
    }
}
```

Các kiểu `ToolInvoker`, `ToolRequest`, `ToolResult` là **abstractions của ứng dụng**, không phải MCP/Spring AI classes. Mẫu trên mô tả **một operation đồng bộ**. Nếu `delegate.invoke` chỉ **khởi chạy bất đồng bộ** rồi trả ngay, `observation.stop()` phải được gắn vào **completion/cancel/failure thực sự**, không dừng span ngay tại thời điểm dispatch.

**Điểm cần nhớ:** Low-cardinality tags chỉ nên chứa tập giá trị **có giới hạn**. `request.approvedToolName()` và `trustedConnectionId()` phải lấy từ registry/configuration đáng tin, không phải arbitrary string từ model. Không đặt `conversationId`, raw `orderId` hay raw `query` làm low-cardinality metric tags.

### 8.4. Thêm event/attribute mà không sinh metric nổ cardinality

Một trace span có thể chứa `toolExecutionId` hoặc `turnId` dưới dạng **high-cardinality diagnostic attributes** nếu chính sách cho phép và đã cân nhắc dữ liệu cá nhân. Nhưng việc đưa mọi giá trị unique sang **metrics dimensions** sẽ gây tăng số chuỗi thời gian không giới hạn.

**Trace span attribute và metric label có mô hình chi phí/giới hạn khác nhau**. Không biến correlation ID thành label trên counter chỉ để “dễ tìm”.

## 9. W3C Trace Context qua MCP Streamable HTTP

Khi MCP Client gọi MCP Server qua HTTP, distributed tracing thường truyền ngữ cảnh bằng chuẩn **W3C Trace Context**, với header `traceparent` và, nếu cần, `tracestate`.

Ví dụ:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer TOKEN_REDACTED
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

Ý nghĩa `traceparent`:

```text
version   = 00
trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736 (32 hex chars)
parent-id = 00f067aa0ba902b7 (16 hex chars)
flags     = 01 (sampled flag)
```

**Không có quy tắc “JSON-RPC `id` phải bằng trace ID”.** JSON-RPC `id=7` ghép response; `traceparent` nối trace across HTTP hop.

### 9.1. Ai inject header?

MCP Client transport HTTP có thể sử dụng HTTP library/instrumentation của hệ thống để inject `traceparent`, **nếu** transport thực tế nhận tracing context và không xóa headers. Điều này phụ thuộc Spring AI/MCP SDK version và customizers:

1. Tạo active observation/span ở Host trước khi gọi tool.
2. Đảm bảo transport thực sự dùng HTTP client có W3C propagator.
3. Inject trace context **vào HTTP request tới đúng MCP Server**.
4. MCP Server trích xuất header ở inbound HTTP, tạo child span nếu phù hợp.
5. Khi Server gọi downstream, HTTP client tiếp tục inject context theo policy.

Không có bước (2) hoặc (4), bạn có thể thấy **hai traces rời nhau** dù tool call vẫn thành công. Cần kiểm chứng **trên request/trace thực tế**, không chỉ vì dependency tracing đã được thêm.

### 9.2. `X-Correlation-ID` là một header ứng dụng tùy chọn

Một số tổ chức muốn có một mã hỗ trợ tra log riêng:

```http
X-Correlation-ID: corr-demo-2a41
```

Header này **không phải điều kiện bắt buộc của MCP** hay W3C Trace Context. Có thể dùng nếu:

- Gateway/Host sinh hoặc chuẩn hóa giá trị đáng tin;
- Downstream được cấu hình rõ để giữ header;
- Mã không chứa PII/secret và có giới hạn độ dài/ký tự;
- Không dùng nó để cấp quyền;
- Không trộn nó với JSON-RPC `id`.

Không tin một correlation header do Internet client gửi vô điều kiện; nó có thể bị dùng để giả mạo log/traces hoặc chèn ký tự điều khiển. Biên tin cậy nên **validate hoặc tạo mới** theo policy.

### 9.3. Tracing headers không phải bearer token

`traceparent` và `X-Correlation-ID` giúp quan sát, **không xác thực hay ủy quyền**. Chúng không thay `Authorization: Bearer`, validation issuer/audience/scope và quyền đọc dữ liệu ở Server.

## 10. STDIO không có HTTP headers: nối trace ra sao?

Đây là ranh giới kỹ thuật thường bị đánh giá sai.

```text
Spring AI Host
    └─ MCP Client
         ├── stdin  → JSON-RPC lines → Server process
         ├── stdout ← JSON-RPC lines ← Server process
         └── stderr ← logs          ← Server process
```

STDIO **không có HTTP `traceparent` header**. Khởi chạy một MCP Server process với biến môi trường `TRACE_ID=...` cũng **không giải quyết** bài toán per-request khi **một process dùng chung cho nhiều tool calls/tenants**.

### 10.1. Ba mức có thể triển khai

| Mức | Thiết kế | Kết quả quan sát |
| --- | --- | --- |
| **A. Host-only tracing** | Host span kết thúc tại MCP Client SDK; Server logs riêng. | Biết thời gian chờ ở Host, nhưng không có distributed trace nối vào Server. |
| **B. Log correlation bên Server** | Client/Server có cơ chế truyền/request metadata được hai phía hỗ trợ hoặc Server ghi connection + JSON-RPC ID; tìm mapping ở Host. | Có thể đối chiếu sự kiện, nhưng trace tree không nhất thiết nối tự động. |
| **C. Full cross-process tracing** | Sử dụng một **protocol-compatible context propagation bridge** do cả hai đầu/SDK hỗ trợ, được kiểm thử cho từng request. | Server có thể tạo span con của Host và tiếp tục trace xuống backend. |

**Không nên bịa một trường JSON-RPC top-level `traceId` tùy ý rồi coi là MCP chuẩn.** Những MCP extensions/metadata hợp lệ, nếu sử dụng, phải phù hợp **phiên bản giao thức và cơ chế SDK**; có bảo vệ tránh làm hỏng tương thích, bảo mật và namespace.

### 10.2. Tương quan thực dụng khi chưa có bridge

Nếu không truyền được W3C trace context qua STDIO:

```text
Host log:
  traceId=HOST_TRACE_1
  toolExecutionId=exec-A
  connection=orders-local
  rpcId=42

Server log:
  localTraceId=SERVER_TRACE_2
  process/connection identity=orders-local
  rpcId=42
  tool=orders_get_status
```

Bạn có thể điều tra theo **connection/process instance + RPC ID + thời gian** khi logs được thiết kế tương ứng. Nhưng đừng tự tuyên bố chúng là **một trace duy nhất** nếu không có propagation thực tế.

Với Server STDIO chung cho nhiều users, tránh dùng environment variables làm kênh per-user identity hoặc trace context. Chúng có thể được tất cả requests trong cùng process nhìn thấy.

### 10.3. stdout sạch, stderr chẩn đoán

MCP Server STDIO phải ghi **chỉ thông điệp JSON-RPC hợp lệ** lên stdout. Nếu instrument/log:

```text
stdout: {"jsonrpc":"2.0","id":42,"result":{...}}
stderr: {"level":"INFO","traceId":"...", "event":"tool.completed"}
```

Log correlation IDs trên stdout sẽ phá framing ngay cả khi đó là JSON đẹp. Hãy cấu hình logger/appender sang **stderr** hoặc collector riêng. Không dùng `redirectErrorStream(true)` ở phía Host vì sẽ trộn stderr vào stdout.

## 11. ToolCallbackProvider và điểm quan sát lý tưởng

Spring AI có thể biến MCP tool definitions thành callbacks cho `ChatClient`. Một vị trí hữu ích để đo là **biên giữa Host và callback**:

```text
ChatClient/model tool proposal
  ↓
Tool selection / allowlist
  ↓
Observed + policy-enforcing callback wrapper
  ├─ create toolExecutionId
  ├─ open observation/span
  ├─ validate caller, tool, arguments policy
  ├─ call MCP Client adapter
  ├─ capture outcome / duration
  └─ close span, release resources
```

Điểm này thấy được **một lần thực thi tool logic**. Nếu HTTP transport bên dưới retry ba lần, nên có thêm **attempt spans** để phân biệt:

```text
app.mcp.tool.execute (logical execution)
  ├─ mcp.rpc.attempt #1 → timeout
  ├─ mcp.rpc.attempt #2 → 503
  └─ mcp.rpc.attempt #3 → success
```

Không đo mỗi attempt thành “một tool action” khi tính số lần model chủ động đề nghị tool, và không báo một tool ghi được phép retry nếu chưa xác minh replay safety/idempotency.

### 11.1. Đừng công bố correlation fields như arguments của tool

Chống ví dụ:

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104",
    "traceId": "model-generated-value",
    "principalId": "admin"
  }
}
```

Model có thể tạo/biến đổi arguments. `traceId` và `principalId` đáng tin phải đến từ **Host/tracing/security context**, không phải schema mà model tự điền.

Một hệ thống có thể có trường correlation nghiệp vụ trong tool contract nếu được thiết kế minh bạch, nhưng **không được coi trường do model cung cấp là nguồn tin cậy** và không đặt principal/permission vào đó.

### 11.2. Tool names và collisions

Hai MCP Servers có thể công bố tool cùng tên `search`. Nếu observation chỉ ghi:

```text
tool.name=search
```

thì metric/trace khó phân biệt Server nào chậm. Nên gắn `mcp.connection=policy-prod` hoặc một **server key từ registry**. Nhưng không dùng `serverInfo.name` tự khai bởi Server chưa được tin như một ID bảo mật.

### 11.3. Cẩn thận auto-observation trùng

Nếu Spring AI hoặc MCP SDK version đã tạo observation cho một lời gọi, wrapper bổ sung có thể khiến metrics đếm hai lần. Phân biệt:

- Host-level logical tool execution;
- MCP Client transport request;
- MCP Server handler execution;
- Downstream service request.

Mỗi span phản ánh **một công việc riêng**, có tên nhất quán. Đừng thêm một wrapper chỉ để tạo bản sao của span đã có.

## 12. Bên MCP Server: làm gì để trace đi tiếp tới backend?

MCP Server nhận `tools/call`, kiểm tra schema/quyền, gọi business service và trả `CallToolResult`. Đây là nơi cần một server-side span:

```text
mcp.server.tool.handle
   ├─ authorization_check
   ├─ validate_arguments
   ├─ backend.http.request / db.query
   └─ serialize_result
```

Với Streamable HTTP, Server có thể nhận W3C trace context từ inbound HTTP request thông qua Spring Web MVC/WebFlux/tracing instrumentation **nếu đã cấu hình**. Với STDIO, cần bridge riêng hoặc local trace theo quy định mục 10.

### 12.1. Đo duration nào là chính xác?

**Client-side latency**:

```text
T_client = time(receive MCP result) - time(send/queue tool request)
```

Nó có thể bao gồm queue, marshaling/serialization, transport, startup session, network và Server processing.

**Server-side latency**:

```text
T_server = time(handler completes) - time(handler starts)
```

Nó thường tập trung vào xử lý trong Server và backend. Không được **lấy T_client − T_server** rồi khẳng định chính xác đó là “network latency”, nhất là khi clocks khác nhau, queue/stream/retry không khớp boundaries.

### 12.2. Tracing không thay authorization

Một trace span có `tenantId=A` không chứng minh request đã được xác thực là tenant A. Server phải lấy identity từ authentication context tin cậy; tracing chỉ có thể ghi lại **kết quả kiểm tra** dưới dạng thuộc tính đã được phép.

Với kết nối dùng service account, Host có thể biết user cuối, nhưng Server có thể **chỉ biết service identity**. Không suy ra Server đã phân quyền theo người dùng chỉ vì Host ghi `principalId` vào log.

## 13. Mở rộng tracing xuống HTTP, DB và hàng đợi

Một MCP tool gọi:

```text
Orders MCP Server
  ├─ HTTP GET /orders/{id}
  ├─ JDBC SELECT ...
  └─ Publish event / async export job
```

### 13.1. Downstream HTTP

Khi Server sử dụng HTTP client đã được Spring instrumentation hỗ trợ và đang có active span, nó có thể inject `traceparent`. Kiểm tra:

- Đúng HTTP client thực tế có tracing filter/interceptor.
- Header được gửi **tới endpoint tin cậy** theo policy.
- Request/sensitive headers được redact trong logs.
- Span kết thúc khi HTTP exchange thực sự kết thúc, kể cả lỗi/timeout.
- Retry tạo những attempt spans đủ chẩn đoán nhưng không nhân đôi metric nghiệp vụ.

### 13.2. JDBC

Server có thể ghi DB span với operation/type, query latency và error category, **không nhất thiết ghi raw SQL với values**. Câu SQL chứa `orderId`/token/PII không nên được ghi nguyên vẹn lên trace backend nếu không có chính sách dữ liệu phù hợp.

Một query rất chậm cần so sánh p95/p99 của DB duration và MCP handler duration; đừng chỉ nhìn một tổng thời gian của ChatClient.

### 13.3. Async jobs và trace links

Nếu tool khởi chạy export dài:

```text
Host request trace A
  -> MCP Server accepts export job
     -> jobId=job-demo-104

Sau đó:
  background worker trace B
     -> export pages
     -> upload result
```

Ở đây worker có thể bắt đầu **sau khi request A đã kết thúc**. Nếu propagation qua queue có khả năng lưu trace context, worker có thể tạo span liên quan theo thiết kế; nếu workflow đủ rời rạc, **span link** giữa trace A và trace B thường hợp lý hơn ép toàn bộ background job làm một child span kéo dài bất định.

`jobId` là ID nghiệp vụ để đối soát, **không phải** thay thế trace ID. Nếu có thể, lưu mapping an toàn:

```text
jobId → initiating turnId/traceId + initiating principal/tenant reference
```

Mapping này phải được bảo vệ theo authorization, không được suy ra chỉ từ những log công khai.

## 14. Retry: cùng một ý định nhưng nhiều request MCP

Ví dụ:

```text
turnId=turn-013
toolExecutionId=exec-102
  ├─ attempt=1; MCP JSON-RPC id=7; HTTP timeout
  └─ attempt=2; MCP JSON-RPC id=8; success
```

Một **toolExecutionId** có thể đi qua **nhiều transport attempts**; mỗi attempt có `mcpRpcRequestId`/request ID khác nhau. Cần mô tả rõ trong telemetry:

| Thuộc tính | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `toolExecutionId` | `exec-102` | Một ý định thực thi logic. |
| `attempt` | `1`, `2` | Thử truyền/gọi lần thứ mấy. |
| `mcpRpcRequestId` | `7`, `8` | ID request JSON-RPC từng lần. |
| `result` | timeout, success | Kết quả mỗi attempt. |
| `businessOperationId` | Giữ nguyên nếu nghiệp vụ ghi/idempotent | Liên kết giao dịch và chống thực thi lặp. |

**Đặc biệt:** Với tool ghi, request đầu có thể đã commit dù Client timeout. Correlation giúp điều tra nhưng **không tự biến retry thành an toàn**. Phải có idempotency key và trạng thái nguồn trước khi thử lại.

### 14.1. Trường `attempt` không phải do MCP chuẩn hóa

`attempt` là thuộc tính observability do Host/transport wrapper thiết kế. Không đưa nó vào `tools/call.arguments` rồi bắt model phải giữ đúng. Nó cần được xác định bởi **retry controller** đáng tin.

### 14.2. Cancellation cũng cần ghép đúng request

Nếu Client gửi `notifications/cancelled` để hủy MCP request `id=7`, đó là **request 7 trên connection tương ứng**. `toolExecutionId` hoặc `traceId` không phải giá trị thay thế cho `params.requestId`. Lưu mapping đủ để hủy đúng attempt đang chạy.

## 15. Fan-out và hội thoại có nhiều users

Một Spring AI Host có thể phục vụ hàng trăm cuộc hội thoại cùng lúc, mỗi turn tạo nhiều tools, mỗi Server dùng một kết nối chung.

### 15.1. Không đặt “current conversation ID” trong singleton

Chống ví dụ:

```java
public class GlobalTraceState {
    static String currentConversationId;
}
```

Khi hai requests chạy đồng thời, giá trị có thể bị ghi đè, làm logs/trace của A bị gán cho B. Đó vừa là lỗi observability, vừa có thể dẫn tới sai authorization nếu developer dùng field này để quyết định quyền.

Thay bằng:

- Context per request/turn.
- Trace context per async task.
- Explicit arguments cho các operation không tự bảo toàn context.
- Gỡ context khi task kết thúc.
- Concurrency tests cho hai principal/tenants.

### 15.2. Một trace có nhiều child spans chạy song song

```mermaid
flowchart TD
    R["Host turn span"] --> M["Model completion span"]
    M --> A["Tool execution: Orders"]
    M --> B["Tool execution: Policy"]
    A --> A1["Orders MCP client attempt"]
    A1 --> A2["Orders Server handler"]
    A2 --> A3["Orders API call"]
    B --> B1["Policy MCP client attempt"]
    B1 --> B2["Policy Server search"]
```

Hai spans Orders và Policy có thể **chồng thời gian**. Không cộng thời gian của chúng rồi cho rằng tổng bằng wall-clock latency của turn; cần nhìn critical path và thời gian chờ tổng hợp.

### 15.3. Connection ID phải ổn định nhưng không phải session secret

`orders-prod` nên là tên do cấu hình Host cấp, đủ phân biệt Server. Một `Mcp-Session-Id` trên HTTP có thể được dùng trong transport lifecycle nhưng **không phải** công khai hỗ trợ tra log hoặc bằng chứng authentication; tránh log raw session IDs nếu có thể nhạy cảm. Khi reconnect, cần thêm connection instance/session generation nội bộ nếu muốn phân biệt các lần sử dụng lại JSON-RPC ID.

## 16. Khi trace context bị mất: nơi nào dễ gặp nhất?

| Vị trí | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| Controller → executor | ThreadLocal/MDC không theo thread mới. | Truyền context, TaskDecorator/context propagation, restore/clear. |
| `ChatClient` → ToolCallback | Adapter không mở/duy trì observation trong callback. | Instrument callback boundary, test active trace context. |
| MCP Client → HTTP | HTTP library không được tracing instrument hoặc header bị lọc. | Wire test `traceparent`, gắn đúng interceptor. |
| MCP Client → STDIO | Không có HTTP headers; không có context bridge. | Giữ host-side trace + mapping; bridge tương thích nếu cần. |
| MCP Server → HTTP service | Outbound HTTP client không inject context. | Instrument HTTP client, validate downstream extraction. |
| MCP Server → background job | Queue không truyền context hoặc worker chạy sau lâu. | Lưu metadata/trace link đúng policy, không dùng singleton. |
| Timeout/cancellation | Span đóng trước backend completion hoặc leak. | State-aware completion và cleanup. |
| HTTP retry | Attempt có trace/span/ID mới, không có mapping logic. | Giữ `toolExecutionId`, đánh dấu attempt. |

**Đặc biệt với Reactor:** `ThreadLocal` MDC không tự đi qua mọi scheduler boundary. Dùng Reactor `Context` và cơ chế Micrometer context propagation được bật/kiểm thử theo phiên bản. Đừng coi `contextWrite` tự biến một field trong Reactor Context thành W3C propagation header nếu HTTP transport chưa có hook.

### 16.1. Reactor context mẫu

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

// chatWorkflow là service ứng dụng trả Mono<ChatResponse>.
Mono<ChatResponse> answerReactive(
        ChatRequest input, ConversationContext conversation) {

    return chatWorkflow.answerReactive(input, conversation)
            .contextWrite(Context.of(
                    "conversationId", conversation.conversationId(),
                    "turnId", conversation.turnId()));
}
```

Điều này chỉ đưa metadata vào **Reactor Context**. Code trong downstream publisher phải **đọc Context** hoặc dùng integration context propagation đúng cách. Nó **không tự** cập nhật mọi log MDC, SecurityContext, MCP JSON-RPC message hoặc HTTP tracing header.

## 17. Log an toàn: một correlation ID không cho phép ghi mọi dữ liệu

Một trace có giá trị không cần chứa toàn bộ hội thoại. MCP tools có thể trả địa chỉ, số tài khoản, file, email, token hoặc nội dung nội bộ.

### 17.1. Nên ghi và không nên ghi

| Có thể ghi có kiểm soát | Không nên ghi nguyên văn |
| --- | --- |
| `traceId`, `spanId`, `turnId`, `toolExecutionId` | Access token, refresh token, API key, cookie, authorization code. |
| Tên tool **được duyệt**, connection ID, operation category | Toàn bộ prompt hội thoại hoặc tool arguments chứa dữ liệu nhạy cảm. |
| Duration, timeout category, retry attempt count | File content, resource body, JSON-RPC payload chứa PII. |
| HTTP status, MCP error category, `isError` outcome | Raw `Authorization` header hoặc DB credentials. |
| Output byte count, item count, sanitized result size | Toàn bộ tool result hoặc model answer không được phân loại dữ liệu. |
| Business operation reference đã được bảo vệ | Bất kỳ ID định danh trực tiếp nào không được phép lưu/tra. |

**Tránh đặt raw `orderId`, email, query hoặc prompt vào span name.** Span name và metric tags thường được giữ trong telemetry pipeline lâu và hiển thị rộng hơn dữ liệu nghiệp vụ.

### 17.2. “Hashed ID” chưa chắc vô danh

Hash một email mà không có salt/secret có thể bị đối chiếu bằng từ điển. Nếu cần liên kết dữ liệu nhạy cảm, dùng mã opaque được tạo ở Host hoặc tokenization/HMAC theo chính sách; quản lý khóa, rotation và quyền truy cập. Không đưa trực tiếp userId/tenantId trong metric tags nếu cardinality và privacy không cho phép.

### 17.3. Chặn log injection qua headers

Client có thể gửi `X-Correlation-ID` chứa ký tự xuống dòng hoặc chuỗi cực dài để phá log. Gateway/Host phải validate length/charset hoặc tạo mới, dùng structured logging, tránh nối chuỗi trực tiếp thành log line.

## 18. Metrics nào giúp tối ưu hiệu năng MCP?

Traces giúp chẩn đoán một case; metrics giúp thấy xu hướng toàn hệ thống.

| Metric đề xuất (ứng dụng tự định nghĩa) | Loại | Ý nghĩa |
| --- | --- | --- |
| `app_mcp_tool_calls_total` | Counter | Số lần thực thi tool logic theo kết quả. |
| `app_mcp_tool_duration_seconds` | Timer/histogram | Latency theo tool, Server/connection và outcome. |
| `app_mcp_transport_attempts_total` | Counter | Số attempts/retries trong transport. |
| `app_mcp_transport_errors_total` | Counter | Lỗi timeout, connection, protocol, HTTP auth. |
| `app_mcp_inflight_calls` | Gauge | Số tool calls đang chạy. |
| `app_mcp_response_bytes` | Distribution summary | Kích thước response. |
| `app_mcp_queue_wait_seconds` | Timer | Độ trễ chờ permit/queue trước dispatch. |
| `app_mcp_cancel_requested_total` | Counter | Lần yêu cầu hủy. |
| `app_mcp_unknown_outcome_total` | Counter | Tác vụ có side effect chưa rõ kết quả. |
| `app_chat_turn_duration_seconds` | Timer | End-to-end duration của user turn. |

Các tên trên chỉ là **gợi ý thiết kế**, không phải metric mặc định do Spring AI phát hành. Micrometer có naming conventions/exporters khác nhau, nên tên hiển thị ở Prometheus/OTLP có thể thay đổi.

### 18.1. Tránh nổ cardinality

**Nên dùng tag có tập giá trị hữu hạn:**

```text
tool.name = orders_get_status | policy_search_documents
mcp.connection = orders-prod | policy-prod
outcome = success | tool_error | transport_error | cancelled | unknown
transport = stdio | streamable_http
```

**Không nên dùng metric tags:**

```text
conversationId = unique mỗi hội thoại
turnId = unique mỗi lượt
traceId = unique mỗi trace
orderId = unique mỗi đơn
query = free-text do model/user tạo
```

Những ID unique phù hợp hơn cho **log search/trace diagnostics** với retention/quyền truy cập phù hợp, không phải label của mỗi time series.

### 18.2. p95 không phải latency của mọi request

Ví dụ `p95=800 ms` nghĩa là khoảng 95% quan sát nằm **không quá** mức này trong phân phối/khung đo tương ứng, không phải “mọi request đều dưới 800 ms”. Khi service có ít traffic, p99 có thể biến động nhiều. Hãy phân tích count, histogram resolution và thời gian cửa sổ trước khi kết luận regression.

## 19. Đọc trace để phát hiện nút thắt

Một trace giả định:

```text
Host turn:                         10,000 ms
  Model first completion:           1,800 ms
  Tools parallel:
    Orders MCP (client):            6,500 ms
      Orders Server processing:     6,050 ms
        Orders DB query:            5,700 ms
    Policy MCP (client):              600 ms
      Policy Server processing:       430 ms
  Model final completion:           1,400 ms
```

Nút thắt nổi bật là **Orders DB query**, không phải `ChatClient` khởi tạo hay Policy MCP. Tuy nhiên, các durations ở đây là **minh họa**, không bảo đảm cộng chính xác đến 10.000 ms vì có thể có overhead và hoạt động song song.

### 19.1. Kỹ thuật phân tích theo critical path

1. Xác nhận span Host bao phủ đúng user turn.
2. Phân biệt thời gian model tạo đề nghị tool với thời gian thực thi tool.
3. Nhìn các child spans có overlap hay nối tiếp.
4. Kiểm tra queue wait, connect/read timeout và số retries.
5. Với MCP Server chậm, xuống span backend HTTP/DB.
6. Nếu Server spans thiếu do propagation, ghi rõ **visibility gap**; không gán toàn bộ chênh lệch cho network.
7. Ưu tiên sửa operation chiếm critical path thay vì tối ưu nhánh không ảnh hưởng tổng latency.

### 19.2. Tách start-up latency và steady-state latency

Với STDIO, lần kết nối đầu có thể cần spawn JVM, load Spring Boot, initialize và list tools. Nếu test trộn startup với steady-state tool latency, p95 có thể sai mục tiêu.

Gợi ý đo riêng:

```text
mcp.stdio.process.spawn
mcp.client.initialize
mcp.tools.list
mcp.tool.execute
```

Với HTTP, còn có DNS/TLS/connect/session startup. Không cứ thấy tool đầu tiên chậm là do handler nghiệp vụ.

## 20. Sampling và retention: khi không có trace vẫn điều tra được?

Không thể lưu mọi trace mãi mãi với mọi payload. Spring/Micrometer/OpenTelemetry pipelines có thể áp **sampling** (head-based, tail-based theo collector/stack) và retention.

### 20.1. Sampling không nên phá correlation

Nếu một request không được sample:

- Metrics vẫn nên ghi số calls/latency/error đúng policy.
- Logs có thể giữ `hostRequestId`/`turnId` và có thể cả trace ID tùy implementation.
- Không nên trả cho người dùng một “trace URL” mà chắc chắn không có dữ liệu ở backend.
- Khi incident khó tái hiện, có thể tăng sampling **có kiểm soát** trong thời gian ngắn hoặc theo policy, tránh thu thập PII ồ ạt.

**Không phải mọi tracing SDK có cùng bảo đảm gắn trace ID vào logs của request unsampled**. Test thật với cấu hình sampling của dự án.

### 20.2. Không sample theo nội dung prompt nhạy cảm

Nếu cần tăng độ quan sát cho errors, nên dựa vào **error category, latency, tenant tier không nhạy cảm hoặc chính sách vận hành**, không thu gom full conversation/tool payload chỉ vì trace bị lỗi.

### 20.3. Retention theo nhu cầu

Một `conversationId` có thể tồn tại lâu hơn traces, và backend job có thể tồn tại nhiều ngày. Khi trace đã bị xóa theo retention, hệ thống vẫn nên có **audit/operation status reference** theo nhu cầu nghiệp vụ, không phụ thuộc trace backend làm nguồn lưu trạng thái giao dịch.

## 21. Kiểm thử end-to-end correlation không cần model thật

Thiết kế một **fake MCP Server** và **mock downstream Orders API** để xác minh ngữ cảnh qua đường thực tế.

### 21.1. Test HTTP propagation

```text
Given:
  Spring AI Host nhận request với turnId=turn-demo-013
  Host MCP connection = orders-prod
  HTTP MCP transport có tracing propagator
  Mock Orders MCP Server ghi inbound traceparent

When:
  Host chạy orders_get_status một lần

Then:
  Host có toolExecutionId riêng
  Outbound MCP HTTP request có traceparent hợp lệ nếu transport được cấu hình
  MCP JSON-RPC id được dùng để ghép đúng response
  Server tạo span có liên hệ trace với Host (nếu được instrument)
  Downstream Orders API có trace context tương ứng
  Không có token/PII trong log/trace attributes
```

Không nhất thiết assert toàn bộ `spanId` bằng một giá trị cố định, vì tracer sinh mới theo request. Thay vào đó, assert **quan hệ trace ID/parent–child/span links** tùy kết nối và exporter đang dùng.

### 21.2. Test STDIO khi chưa có propagation bridge

```text
Given:
  Host tạo trace H và toolExecutionId=exec-A
  MCP Server chạy child process qua STDIO
  Một process phục vụ nhiều requests

When:
  Host gửi tools/call id=42

Then:
  STDIO stdout chỉ có JSON-RPC hợp lệ
  Server stderr log ghi id=42 + connection/process identity
  Host log ghi exec-A -> connection + id=42
  Không khẳng định Server traceId == Host traceId nếu không có bridge
```

Nếu bổ sung bridge theo version SDK đã kiểm thử, test thêm **context propagation end-to-end**, đồng thời xác minh extension không phá JSON-RPC và không trộn identity giữa requests concurrent.

### 21.3. Test nhiều tool cùng `rpcId`

Cho:

```text
orders-prod: tools/call id=7
policy-prod: tools/call id=7
```

Kỳ vọng: hai execution records khác nhau, đúng connection/source, đúng trace/span branches, không join log chỉ vì giá trị `7` trùng.

### 21.4. Test mất context khi executor/reaction đổi thread

Tạo hai requests song song:

```text
User A → turn-A → executor thread-1 → Orders tool
User B → turn-B → executor thread-2 → Policy tool
```

Kỳ vọng:

- Không có logs của A chứa `turn-B` hoặc ngược lại.
- MDC được restore/clear sau từng task.
- Trace parent giữ đúng nếu propagation được cấu hình.
- Authorization không dựa vào `MDC.get("principalId")`.
- Cancel request A không xóa context đang dùng của B.

### 21.5. Test retries

Giả lập attempt 1 timeout, attempt 2 thành công:

```text
toolExecutionId = exec-A
attempt #1 -> RPC id=42 -> timeout
attempt #2 -> RPC id=43 -> success
```

Assert:

- Logical execution count = 1.
- Attempt count = 2.
- Hai attempt spans có error/outcome riêng.
- Trace/log mapping không gộp nhầm `id=42` và `id=43`.
- Nếu tool ghi, không retry khi thiếu idempotency/reconciliation.

## 22. Ma trận kiểm thử correlation, security và hiệu năng

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| T01 | Một conversation có hai lượt hỏi. | Cùng conversationId, khác turnId. |
| T02 | Một turn gọi model hai lần. | Cùng turnId, phân biệt model request IDs. |
| T03 | Model đề nghị hai tools. | Mỗi tool có toolExecutionId riêng. |
| T04 | Hai MCP Servers có JSON-RPC id=7. | Phân biệt bằng connection/session. |
| T05 | MCP Client retry request. | Giữ logical execution, ghi attempt và RPC ID mới. |
| T06 | Tool result đến sau user cancel. | Không gán result sang turn khác. |
| T07 | Tool ghi timeout sau commit. | Có businessOperationId/idempotency để đối soát. |
| T08 | HTTP transport hỗ trợ W3C propagation. | Server trích xuất `traceparent` và trace liên kết. |
| T09 | HTTP transport không inject header. | Test phát hiện trace đứt, không khẳng định tự động. |
| T10 | Server gọi downstream HTTP. | Client library inject context nếu đã instrument. |
| T11 | STDIO không có propagation bridge. | Chỉ có mapping/logs; không giả định cùng trace ID. |
| T12 | STDIO Server log ra stdout. | Test fail protocol violation, chuyển log stderr. |
| T13 | STDIO Server log stderr. | Protocol hoạt động, diagnostics tách riêng. |
| T14 | User-supplied X-Correlation-ID rất dài/ký tự lạ. | Validate hoặc thay mới, không log injection. |
| T15 | Tool result chứa prompt injection yêu cầu đổi trace. | Không thay IDs hoặc security context tin cậy. |
| T16 | Client gửi principalId=admin trong arguments. | Không coi là identity có quyền. |
| T17 | Hai tenants chạy song song. | Không lẫn MDC, trace data, token, cache. |
| T18 | Async executor không propagate MDC. | Test phát hiện thiếu field; sửa context propagation. |
| T19 | Reactor đổi scheduler. | Context/tracing giữ đúng khi cấu hình, không dựa thread-local. |
| T20 | Observation đóng ngay lúc async dispatch. | Test phát hiện duration sai; đóng tại completion. |
| T21 | Auto-observation và custom wrapper cùng đo một span. | Phát hiện trùng metric/trace, phân biệt logical/attempt. |
| T22 | Metrics dùng traceId làm label. | Policy review từ chối high cardinality. |
| T23 | Span chứa raw prompt/Authorization token. | Redaction/security test fail. |
| T24 | Trace sampling thấp. | Metrics vẫn đủ; log correlation theo policy. |
| T25 | HTTP 401 trước MCP handler. | Trace/log phân biệt auth transport lỗi với tool error. |
| T26 | MCP JSON-RPC error nhưng HTTP 200. | Không gộp vào lỗi mạng. |
| T27 | `CallToolResult.isError=true`. | Outcome tool_error, không báo success. |
| T28 | Orders DB query chậm. | Có visibility xuống downstream span hoặc ghi gap rõ. |
| T29 | Fan-out hai tools chạy song song. | Không cộng duration chồng nhau thành wall time. |
| T30 | Child STDIO process restart và tái sử dụng ID. | Connection instance/generation phân biệt. |
| T31 | MCP Server trả job ACCEPTED. | Job ID và trace link cho xử lý async. |
| T32 | Job hoàn tất sau retention trace ban đầu. | Có business status/audit độc lập với trace. |
| T33 | Cancel notification dùng `requestId`. | ID đúng JSON-RPC request, không dùng turnId. |
| T34 | User hỏi support về request reference. | Có thể tra logs mà không mở toàn nội dung chat. |
| T35 | Log lưu request body/PII để debug. | Data classification và redaction ngăn lộ. |
| T36 | Một tenant tạo nhiều conversations liên tục. | Metric dimensions hữu hạn, observability không quá tải. |

## 23. Bài thực hành: nối ChatClient → MCP Orders → backend

**Bối cảnh:** Xây một ví dụ Spring AI Host dùng `ChatClient` và MCP Client gọi tool đọc đơn hàng. MCP Orders Server có:

```text
orders_get_status(orderId: string)
```

Server gọi backend:

```text
GET https://orders-api.example.internal/orders/{orderId}
```

Hãy triển khai **hai chế độ**: (A) MCP Streamable HTTP với trace propagation qua HTTP khi được instrument; (B) MCP STDIO với log mapping khi chưa có bridge.

### 23.1. Nhiệm vụ

**Bước 1 — Định nghĩa IDs:** Host tạo `conversationId` và `turnId`; mỗi lần chạy callback tạo `toolExecutionId`; connection ID lấy từ registry. Giữ modelToolCallId khi provider cung cấp.

**Bước 2 — Xây log context:** Gắn `conversationId`, `turnId`, `hostRequestId` vào structured logs. Dùng MDC cho request đồng bộ và truyền context tường minh cho async.

**Bước 3 — Tạo observation:** Bao một tool execution bằng `ObservationRegistry`; low-cardinality tags chỉ gồm connection/tool/outcome phù hợp. Không đặt traceId, orderId, conversationId vào metric labels.

**Bước 4 — Đo client tool latency:** Ghi thời gian Host chờ MCP result và phân loại success, tool error, transport error, cancellation, timeout.

**Bước 5 — HTTP tracing:** Cấu hình HTTP client/server instrumentation của MCP transport để truyền `traceparent`, xác minh trên mock HTTP endpoint. Không giả định auto-config đủ nếu request thật thiếu header.

**Bước 6 — Backend tracing:** MCP Orders Server gọi Orders API với active trace context và downstream HTTP tracing. Xác minh parent/child hoặc links phù hợp.

**Bước 7 — STDIO:** Chạy Server local qua stdin/stdout. Không in logging lên stdout; ghi `connection/process identity + JSON-RPC id` ở Server logs và mapping ở Host logs.

**Bước 8 — Fan-out:** Thêm Policy MCP, cho hai Servers nhận cùng JSON-RPC `id=7`. Chứng minh logs không lẫn Server/tool execution.

**Bước 9 — Retry:** Giả lập Orders API trả timeout một lần rồi success. Phân biệt logical tool execution và transport attempts; không đếm một lần model đề xuất thành hai lần tool do model gọi.

**Bước 10 — Async context:** Di chuyển một tool qua executor/Reactor scheduler, kiểm tra `turnId` và trace context không mất/lẫn giữa hai users.

**Bước 11 — Privacy:** Test không có Bearer token, email, raw order data, prompt hoặc full tool results trong telemetry ngoài chính sách cho phép.

**Bước 12 — Dashboard:** Lập biểu đồ count/error/latency p95 theo connection/tool, số retries và số in-flight calls; phát hiện DB bottleneck từ trace.

**Bước 13 — Incident drill:** Cho tool Orders chậm 6 giây và Policy nhanh 0,4 giây. Tìm đúng trace/turn, giải thích critical path, phân biệt startup với steady-state latency.

**Bước 14 — Cleanup:** Khi user cancel, gỡ MDC/observations/listeners, ghi outcome trung thực. Nếu tool ghi có side effect chưa rõ, dùng job/businessOperationId để đối soát, không dựa trace ID.

### 23.2. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| ID phân tầng | Conversation/turn/tool execution/RPC/trace/span khác vai trò. |
| Source chính xác | Có connection ID và RPC ID; không ghép nhầm Server. |
| HTTP propagation | `traceparent` được gửi/trích xuất thật nếu đã bật. |
| STDIO | stdout sạch JSON-RPC, stderr log và mapping theo request. |
| Spring AI | `ChatClient`/`ToolCallbackProvider` có observation đúng biên. |
| Async | Không mất/lẫn context giữa threads hoặc subscribers. |
| Retry | Logical execution và attempt được tách. |
| Business safety | Idempotency và đối soát độc lập với trace. |
| Performance | Có p95/errors, phân biệt tool latency và backend latency. |
| Privacy | Không ghi secrets/PII/raw payload ngoài quyền. |
| Thực chứng | Test mock transport/Server và trace exporter, không chỉ nhìn text model. |

## 24. Câu hỏi tự kiểm tra

**1. Có thể dùng `conversationId` làm `traceId` cho cả hội thoại không?**

Không nên. Conversation có thể kéo dài nhiều turn, còn distributed trace thường theo một request/workflow. Dùng `conversationId` để liên hệ nhiều traces thay vì thay trace ID.

**2. Hai MCP Servers cùng có JSON-RPC `id=7` có phải lỗi giao thức?**

Không. ID được ghép trong phạm vi request/connection; cần kết hợp `mcpConnectionId` và session/generation để phân biệt.

**3. `modelToolCallId` có chắc là `mcpRpcRequestId` không?**

Không. Model provider và MCP JSON-RPC ở hai giao thức khác nhau; Host cần ánh xạ qua `toolExecutionId`.

**4. Nếu bật Micrometer tracing, mọi MCP STDIO Server sẽ tự có cùng traceId với Host?**

Không. STDIO không có HTTP headers; cần bridge tương thích hoặc chấp nhận hai traces/logs liên kết qua mapping theo connection/RPC ID.

**5. `X-Correlation-ID` có phải header chuẩn bắt buộc của MCP không?**

Không. Đây là header tùy chọn của ứng dụng. W3C Trace Context dùng `traceparent`/`tracestate` trong các transport có HTTP hỗ trợ.

**6. Có nên đặt `traceId`, `conversationId` và `orderId` vào metrics labels không?**

Không. Chúng có cardinality cao và có thể nhạy cảm. Dùng tags có tập giá trị nhỏ, giữ IDs cho logs/traces theo chính sách.

**7. Vì sao không dùng `MDC.get("principalId")` làm căn cứ phân quyền?**

Vì MDC phục vụ logging, có thể bị thiếu hoặc bị gán sai khi context propagation lỗi. Identity phải lấy từ authentication/authorization context đáng tin.

**8. Nếu Host thấy tool latency 6,5 giây và Server handler 6 giây, có thể kết luận network latency 0,5 giây?**

Không chắc. Boundaries khác nhau, queue/serialization/retry/clocks có thể ảnh hưởng. Cần spans chi tiết hơn và xem critical path.

**9. Một tool thực thi hai attempts sau timeout nên tính là mấy lời đề nghị từ model?**

Nếu model chỉ đề nghị một lần, logical model tool call là một; transport có hai attempts. Metrics phải phân biệt hai loại đếm này.

**10. Vì sao phải giữ `businessOperationId` nếu đã có traceId?**

Trace ID phục vụ quan sát; business operation ID phục vụ trạng thái/idempotency/đối soát hành động bền vững, kể cả sau khi trace bị xóa.

**11. Nếu một span không xuất hiện do sampling, có chắc tool chưa được gọi?**

Không. Sampling có thể bỏ spans. Cần đối chiếu logs, metrics và bằng chứng nghiệp vụ phù hợp.

**12. Một logger STDIO in JSON log lên stdout có được không nếu parse JSON thành công?**

Không. STDIO stdout dành cho **MCP JSON-RPC messages hợp lệ**, không phải mọi chuỗi JSON. Log đi stderr/collector.

**13. Nếu cả Orders và Policy tool calls chạy song song, có được cộng durations của chúng thành tổng latency của turn?**

Không. Các spans có thể overlap; cần xem wall time và critical path.

**14. Vì sao không đưa `traceId` vào arguments cho model tự điền?**

Vì model arguments không phải nguồn tracing context tin cậy. Host/tracer sinh và truyền correlation metadata qua adapter/transport đáng tin.

**15. `traceparent` có thể thay OAuth Bearer token không?**

Không. Trace context không xác thực/ủy quyền và không chứng minh quyền truy cập tài nguyên.

**16. Khi tool trả `CallToolResult.isError=true` nhưng HTTP status là 200, nên ghi outcome gì?**

Ghi **tool_error** theo semantics của MCP, không tự coi success chỉ vì transport HTTP thành công.

**17. Khi chạy `@Async` hoặc Reactor, vì sao context có thể mất?**

Vì MDC/ThreadLocal thường gắn với thread hiện tại; async và reactive có thể chuyển thread. Cần context propagation phù hợp, truyền metadata tường minh và test dưới concurrency.

**18. Điều gì chứng minh đã nối distributed trace qua MCP HTTP?**

Có **bằng chứng request thật mang `traceparent`**, Server trích xuất đúng và tracing backend thấy quan hệ spans/links phù hợp; chỉ thêm dependency không đủ.

---

**Ghi nhớ:** Muốn truy ra “một câu hỏi đã kích hoạt công cụ nào và chậm ở đâu”, đừng dùng một ID cho mọi việc. Hãy giữ **`conversationId` cho lịch sử, `turnId` cho lượt hỏi, `toolExecutionId` cho một lần thực thi logic, `mcpConnectionId` + JSON-RPC `id` cho request MCP, `traceId`/`spanId` cho distributed tracing, `businessOperationId` cho giao dịch bền vững**. Trên **HTTP**, kiểm chứng W3C `traceparent` thật sự được inject/extract; trên **STDIO**, không giả định có header hoặc auto-propagation. Kết hợp **logs có correlation, spans theo đúng boundaries và metrics low-cardinality**, bảo vệ PII/credential, thử fan-out/retries/async và giữ authorization/idempotency tách biệt với telemetry. Chỉ khi theo dõi được cả **Host → MCP → backend** bằng chứng thực, hệ thống mới đủ thông tin để phân tích lỗi và tối ưu hiệu năng có cơ sở.
