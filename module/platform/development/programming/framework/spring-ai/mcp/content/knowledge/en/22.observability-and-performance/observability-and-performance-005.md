# Truy vết qua ChatClient, MCP Client và MCP Server khi tích hợp cho phép

> **Chương:** Quan sát hệ thống và tối ưu hiệu năng  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt qua một hợp đồng thống nhất. Một yêu cầu của người dùng có thể đi qua `ChatClient`, `ChatModel`, `ToolCallbackProvider`, MCP Client, transport STDIO/HTTP, MCP Server rồi đến database hay API khác. Muốn phân tích một câu trả lời chậm hoặc thất bại, cần nối **traces, spans, metrics và logs** giữa các thành phần **khi phiên bản SDK và môi trường thực sự hỗ trợ**. Không thể mặc định cứ bật Spring Boot Actuator là toàn bộ lời gọi MCP tự nằm trong một distributed trace liên tục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trace, span, `traceId`, `spanId`, parent/child, span link, conversation ID và business correlation ID.
2. Xác định những observation Spring AI ghi ở `ChatClient`, `ChatModel`, advisor và tool calling.
3. Mô tả đường đi từ ChatClient đến MCP Client, transport, MCP Server và domain service theo từng span.
4. Cấu hình Spring Boot Actuator, Micrometer Tracing và OpenTelemetry/OTLP đúng dòng Spring Boot.
5. Giải thích W3C `traceparent`, `tracestate`, `baggage` trên HTTP và metadata `_meta` của MCP.
6. Hiểu khi nào STDIO/Streamable HTTP có thể truyền context, khi nào chỉ có log correlation.
7. Tạo observation ở MCP gateway/handler bằng Java mà không bịa phương thức API của MCP Java SDK.
8. Đo latency, timeout, retry, streaming và cancellation theo đúng lifecycle.
9. Giữ prompt, tool arguments/results, token, PII và tenant nhạy cảm ngoài dữ liệu observability.
10. Kiểm thử end-to-end tracing, context propagation, sampling, concurrency và regression sau nâng cấp.

## 1. Vì sao một request AI cần nhiều spans?

Người dùng hỏi:

> “Đơn DH-108 đang ở đâu, và có đủ điều kiện trả hàng không?”

Một lượt `ChatClient` có thể gọi model lập kế hoạch, chọn tool `get_order_status`, tiếp tục gọi `check_return_eligibility`, rồi nhờ model tổng hợp. Nếu chỉ có log `response_time=2400ms`, ta không biết thời gian nằm ở model provider, MCP transport, backend hay database.

~~~mermaid
flowchart LR
    U["User request"] --> C["ChatClient"]
    C --> M["ChatModel/provider"]
    M --> C
    C --> P["ToolCallbackProvider"]
    P --> MC["MCP Client"]
    MC --> T["HTTP / STDIO"]
    T --> MS["MCP Server"]
    MS --> H["Tool handler"]
    H --> D["Domain service"]
    D --> DB["DB / internal API"]
    DB --> D
    D --> MS
    MS --> T
    T --> C
    C --> R["Response"]
~~~

Một trace hữu ích cần trả lời:

- Có bao nhiêu lượt model và tool calls?
- Tool nào chậm nhất? Đã retry mấy lần?
- Lỗi xuất hiện ở model, JSON-RPC, MCP handler, authentication hay database?
- Request server đã commit nhưng client mất response hay chưa?
- Một callback reactive bị mất parent context ở đâu?
- Một `resources/read` hoặc `prompts/get` có bị bỏ sót observability không?
- Hai users cùng gọi tool có bị trộn trace và ngữ cảnh tenant không?

**Không thấy span không có nghĩa thao tác không diễn ra.** Nó có thể bị sampling, thiếu instrumentation hoặc không được export.

## 2. Trace, span, metric và log: khái niệm riêng biệt

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Trace | Hành trình của một operation | HTTP request → model → MCP → DB |
| Span | Khoảng xử lý có start/end/thuộc tính | `spring.ai.tool` |
| Trace ID | Nhận diện một trace, thường 32 ký tự hex | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | Nhận diện một span, thường 16 ký tự hex | `00f067aa0ba902b7` |
| Parent span | Quan hệ nhân quả trực tiếp | Server MCP là child của client HTTP span khi propagate thành công |
| Span link | Quan hệ giữa các traces không phù hợp cấu trúc cha-con | Background job sau khi request kết thúc |
| Correlation ID | Mã ứng dụng để tìm logs/workflows | `demo-op-100` |
| Metric | Dữ liệu tổng hợp | P95 latency, tool error count |
| Log | Sự kiện chẩn đoán | `get_order_status timeout attempt=2` |

### 2.1. Không trộn lẫn ID

~~~text
conversationId:       conv-demo-09
businessOperationId:  return-demo-123
traceId:              4bf92f3577b34da6a3ce929d0e0e4736
spanId:               00f067aa0ba902b7
jsonRpcId:            17
toolCallId:           tool-call-demo-1
~~~

- Conversation có thể gồm nhiều lượt chat, mỗi lượt một hoặc nhiều traces.
- JSON-RPC `id` ghép một request với response, không phải span ID.
- `toolCallId` do model/adapter sử dụng không phải danh tính người dùng.
- `Mcp-Session-Id` của các phiên bản transport legacy không phải trace ID.
- Business idempotency key là hợp đồng chống thao tác trùng, không phải telemetry ID.

**Trace ID không phải credential, không dùng thay authentication, authorization hay idempotency.**

## 3. Truy vết lý tưởng so với thực tế

Một trace tree **mong muốn**, dùng số liệu giả:

~~~text
HTTP POST /chat                          2400ms
└── spring.ai.chat.client                 2240ms
    ├── gen_ai.client.operation            780ms
    │   └── model HTTP request              745ms
    ├── spring.ai.tool                      610ms
    │   └── app.mcp.client.call              580ms
    │       └── MCP HTTP POST                550ms
    │           └── MCP Server tools/call    520ms
    │               └── domain.order.read   470ms
    │                   └── db.query         445ms
    └── gen_ai.client.operation             750ms
        └── model HTTP request              720ms
~~~

**Đây là mục tiêu quan sát, không phải cây span mặc định bắt buộc của Spring AI.**

Một bản ghi thực tế có thể gồm hai traces:

~~~text
Trace A
  HTTP POST /chat
  └── spring.ai.chat.client
      ├── gen_ai.client.operation
      └── spring.ai.tool

Trace B
  MCP Server HTTP POST /mcp
  └── domain.order.read
      └── db.query
~~~

Lý do có thể là SDK không inject/extract W3C context, async callback mất context, transport không instrument hoặc một bên bị sampling. Không báo “end-to-end tracing PASS” nếu hai span trees thực sự rời nhau.

### 3.1. Ba mức quan sát cần gọi đúng tên

| Mức | Tiêu chí |
| --- | --- |
| **Distributed tracing liên tục** | Cùng `traceId`, parent-child/span links hợp lệ qua các process |
| **Correlation nhiều traces** | Logs hoặc spans độc lập có một correlation ID hợp lệ |
| **Quan sát từng service** | Có metrics/logs/spans riêng nhưng chưa ghép được một request |

Correlation ID vẫn hữu ích, nhưng **không chứng minh** quan hệ parent-child.

## 4. Spring AI tạo những observation nào?

Theo tài liệu Spring AI Observability dòng 2.x, các observation quan trọng:

| Thành phần | Observation thường thấy | Dùng để xem |
| --- | --- | --- |
| `ChatClient.call()` / `stream()` | `spring.ai.chat.client` | Thời gian xử lý lượt chat |
| Advisors | `spring.ai.advisor` | Thời gian chuỗi advisors |
| `ChatModel.call()` / `stream()` | `gen_ai.client.operation` | Latency model/provider |
| Tool calling | `spring.ai.tool` | Thời gian thực thi tool |
| VectorStore, khi dùng | `db.vector.client.operation` | Query/add/delete/upsert |
| HTTP client/server được instrument | Tên tùy thư viện | Network timing, HTTP status |

Các observation, attributes và metric names có thể khác giữa Spring AI 1.x, 2.x, provider và SDK. **Không suy rằng mọi MCP Client/Server đều tự có span riêng chỉ vì ứng dụng có `spring.ai.tool`.**

### 4.1. Thuộc tính tool và giới hạn dữ liệu

Ví dụ các thuộc tính có thể thấy trong tài liệu Spring AI:

~~~text
spring.ai.tool.definition.name
spring.ai.tool.type
spring.ai.tool.call.id
spring.ai.tool.call.arguments    (optional; sensitive)
spring.ai.tool.call.result       (optional; sensitive)
~~~

Tên tool được quản trị thường phù hợp để nhóm metrics. Raw arguments/results có thể chứa số đơn, email, tài liệu, prompt injection hoặc credential: **không xuất các nội dung đó mặc định**.

### 4.2. ToolCallbackProvider không tự đảm bảo distributed tracing

Ví dụ Java tích hợp tools:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model,
        ToolCallbackProvider mcpTools) {
    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

`defaultToolCallbacks(mcpTools)` chỉ gắn tool callbacks. Nếu callback thực hiện MCP HTTP request qua client được instrument, có thể tạo child spans; nếu client dùng transport chưa hỗ trợ, chỉ thấy phía ChatClient.

**`ToolContext` của Spring AI Client không tự tương đương request context/HTTP principal của MCP Server.**

### 4.3. Streaming có thể làm spans không lồng đúng

`ChatClient.stream()` chạy qua reactive pipeline. Một số SDK chuyển thread hoặc dùng async callback, làm mất current Observation nếu không propagation đúng. Tài liệu Spring AI hiện hành cũng nêu những giới hạn của HTTP span trong các lối streaming cụ thể. Hãy kiểm bản build đang dùng, không mặc định `call()` và `stream()` có cùng span graph.

## 5. Chuẩn bị Spring Boot Actuator, Micrometer và OTLP

**Đầu tiên:** khóa dòng Spring Boot, Spring AI BOM và transport. Cách bật tracing khác nhau giữa Boot 3.x và Boot 4.x.

### 5.1. Spring Boot 3.x

Với một ứng dụng Spring Boot 3.5, các dependency phổ biến:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Cấu hình ví dụ:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

`probability: 1.0` **chỉ dùng trong test** để kiểm đủ spans. Production cần sampling theo lưu lượng, độ nhạy dữ liệu và ngân sách telemetry.

### 5.2. Spring Boot 4.x

Tài liệu Boot 4 giới thiệu starter và tên cấu hình OpenTelemetry khác:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

Ví dụ theo Boot 4 (đối chiếu bản thực tế):

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
~~~

Không trộn các dependencies/properties Boot 3/4 trong cùng ví dụ mà chưa xác định phiên bản. Một starter MCP hoặc ChatClient không thay thế cấu hình exporter.

### 5.3. Xác minh collector trước MCP

1. Khởi động ứng dụng có tracer/Actuator.
2. Gửi HTTP request thử tới một endpoint đơn giản.
3. Xác nhận local spans được tạo.
4. Kiểm exporter gửi tới OTLP collector/trace backend.
5. Kiểm `service.name` và resource attributes.
6. Xác nhận log correlation khi đã cấu hình logging bridge.
7. Sau đó mới thử ChatClient và MCP.

**Có dependency trong classpath không chứng minh trace đã đến collector.** Sai URL, exporter lỗi hoặc sampling đều có thể khiến backend không hiển thị spans.

## 6. W3C traceparent, tracestate và baggage

Ví dụ `traceparent`:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Gồm:

- Version `00`.
- Trace ID 16 byte (32 ký tự hex).
- Parent span ID 8 byte (16 ký tự hex).
- Trace flags 2 ký tự hex (ví dụ sampled bit).

`tracestate` mang state bổ sung của hệ thống tracing. `baggage` là cặp key/value được truyền theo context, có thể đi qua nhiều dịch vụ.

### 6.1. Truy vết HTTP qua MCP

~~~text
App current span
  -> HTTP client inject W3C traceparent/tracestate
  -> reverse proxy forwards theo policy
  -> MCP Server extracts context
  -> Server handler span
  -> Domain/DB spans
~~~

Cần kiểm từng mắt xích:

1. HTTP client được MCP SDK sử dụng có được instrument không?
2. Current span ở thread/reactive context lúc gửi còn tồn tại không?
3. Có request headers thật được inject không?
4. Gateway/proxy có strip hoặc overwrite headers không?
5. MCP HTTP Server có extract và tạo server span với parent đúng không?
6. Handler async có tiếp tục giữ đúng trace context không?
7. Exporter ở cả hai process có lưu được spans không?

Một HTTP client sử dụng Spring Boot auto-configured `RestClient.Builder` có thể tự propagate; **một MCP SDK tự tạo HTTP client khác không nhất thiết dùng builder đó**.

### 6.2. W3C metadata không phải authentication

Client bên ngoài có thể tự chọn `traceparent`, vì thế:

- Validate format và độ dài.
- Không nhận ID toàn zero như hợp lệ theo W3C.
- Không dùng traceId thay user identity, JWT hay object ACL.
- Không đưa bearer token, tenant nhạy cảm hoặc PII vào `baggage`.
- Giới hạn kích thước `tracestate` và `baggage` để tránh quá tải.
- Xác định trust boundary khi chấp nhận remote parent.

Trace context phục vụ quan sát, không cấp quyền đọc resource hay gọi tool.

## 7. MCP _meta và quy ước tracing theo phiên bản

Ở MCP 2026-07-28, SEP-414 ghi nhận các key W3C trong request `_meta`:

~~~text
traceparent
tracestate
baggage
~~~

Đây là các key **không có prefix**, ngoại lệ có chủ đích với quy tắc namespacing của metadata. MCP modern còn đưa thông tin version/capabilities vào `_meta` theo từng request.

Ví dụ minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": "DH-108"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {},
      "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    }
  }
}
~~~

**Đây là ví dụ tập trung vào trace context**, không khẳng định đã có đủ mọi trường để hoạt động với tất cả SDK modern. Client thực phải thỏa toàn bộ handshake/discovery/metadata của phiên bản đã chọn.

### 7.1. Có traceparent không đồng nghĩa SDK đã nối trace

Một SDK có thể giữ nguyên `_meta.traceparent`, nhưng không trích xuất nó vào active tracer context. Kết quả là Server domain spans vẫn là root của trace khác.

Để nối span graph thật:

1. Client có active span.
2. Client inject trace context hợp lệ vào carrier.
3. Server nhận/validate carrier.
4. Server extract remote parent vào tracer context.
5. Domain handler tạo spans đúng scope.
6. Exporter ghi cùng traceId/parentage.

Không được chỉ grep `_meta.traceparent` trong log rồi công bố “distributed tracing hoạt động”.

### 7.2. Metadata lớp HTTP khác metadata lớp MCP

Trên Streamable HTTP có thể tồn tại:

~~~text
HTTP header traceparent
JSON-RPC params._meta.traceparent
~~~

Quy tắc precedence khi cả hai có mặt phụ thuộc protocol version và SDK implementation. Cần tuân thủ đặc tả/adapter thực và trust policy; không tự chép đè hai giá trị theo cảm tính.

### 7.3. MCP 2025 legacy và MCP 2026 modern khác nhau

Legacy 2025-11-25 và các bản trước có lifecycle/session khác modern 2026-07-28. Một số legacy SDK/transport vẫn có thể truyền HTTP W3C context hoặc metadata mở rộng, nhưng **không áp bắt buộc mọi yêu cầu `_meta` 2026 cho legacy**.

Khóa Spring AI BOM + MCP Java SDK + transport trong integration tests. Nếu SDK thiếu hỗ trợ tự động, có thể instrument thủ công hoặc dùng correlation fallback.

### 7.4. Không lấy quyền từ _meta

Một payload chứa `_meta.isAdmin=true` hoặc `_meta.tenantId=tenant-a` vẫn chỉ là dữ liệu client kiểm soát. Không dùng các trường đó làm verified principal; kiểm authentication và tenant/object ACL ở backend.

## 8. STDIO: không có HTTP headers

MCP STDIO dùng `stdin`/`stdout` giữa host và child process:

~~~text
Spring AI application
  -> MCP Client
     -> child MCP Server via STDIO
        -> Tool handler
        -> Domain service
~~~

Không có HTTP `traceparent` header. Những lựa chọn phù hợp:

1. Khi protocol/SDK hỗ trợ, inject/extract W3C trace context trong message `_meta`.
2. Dùng instrumentation do MCP Java SDK thực tế cung cấp.
3. Nếu chưa hỗ trợ, dùng application correlation ID được truyền trong metadata có hợp đồng.
4. Chỉ khẳng định “log correlation” khi chưa có active parent-child spans.
5. Tránh log vào stdout.

### 8.1. STDIO stdout phải là luồng giao thức thuần

~~~text
stdout: JSON-RPC messages only
stderr: sanitized diagnostics or trace logs
~~~

In `System.out.println("traceId=...")` vào stdout có thể phá parser MCP Client. Dùng stderr hoặc telemetry exporter riêng.

### 8.2. Biến môi trường không mang parent cho mọi request

`OTEL_SERVICE_NAME` và địa chỉ collector giúp process xuất traces, nhưng không tự truyền parent span của từng `tools/call`. Không dùng một biến global `CURRENT_TRACE_ID` cho nhiều requests đồng thời.

## 9. Thêm Observation ở MCP Client gateway

Khi SDK không tạo đủ spans cho mỗi MCP call, ứng dụng có thể bọc điểm gọi MCP bằng Micrometer `Observation`.

~~~java
package example.mcp.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class TracedOrderMcpGateway {

    private final ObservationRegistry registry;
    private final OrderMcpGateway delegate;

    public TracedOrderMcpGateway(
            ObservationRegistry registry,
            OrderMcpGateway delegate) {
        this.registry = registry;
        this.delegate = delegate;
    }

    public OrderStatusDto getOrderStatus(String orderId) {
        return Observation.createNotStarted(
                "app.mcp.client.call", registry)
            .lowCardinalityKeyValue("mcp.method", "tools/call")
            .lowCardinalityKeyValue(
                "mcp.tool.name", "get_order_status")
            .lowCardinalityKeyValue("mcp.transport", "http")
            .observe(() -> delegate.getOrderStatus(orderId));
    }
}
~~~

`OrderMcpGateway` và `OrderStatusDto` là **class tự định nghĩa của ứng dụng**, không phải MCP SDK APIs. `delegate` sẽ dùng MCP sync client, async client hoặc `ToolCallback` theo phiên bản.

### 9.1. Observation này giúp gì?

- Đo wall-clock time của adapter đồng bộ.
- Tạo observation name có ý nghĩa và nhãn cardinality thấp.
- Tách thời gian MCP tool khỏi ChatModel.
- Ghi error classification hoặc đếm attempts nếu ứng dụng bổ sung.
- Cho phép tracing bridge tạo span khi registry/tracer được cấu hình.

### 9.2. Giới hạn với async/reactive

`Observation.observe(...)` ở ví dụ bao phủ **lambda đồng bộ**. Nếu delegate chỉ trả `Mono`/`Flux`, network request có thể chạy sau lúc span kết thúc. Với reactive cần bắt observation theo **subscription, onComplete, onError và cancel** và propagate Reactor Context.

Đừng dùng `Thread.sleep` trên event loop hoặc tạo một span rồi kết thúc ngay khi hàm trả về một publisher chưa được subscribe.

### 9.3. Không đưa orderId vào metric label

Tên tool đã được đăng ký phù hợp làm nhãn; `orderId`, email hay raw arguments có cardinality cao và có thể là PII. Dùng audit store hạn chế quyền nếu cần nối tới đối tượng nghiệp vụ.

## 10. Thêm observation ở MCP Server handler

HTTP server span thường chỉ biết route `/mcp`, không biết bên trong là `tools/call`, `resources/read` hay `prompts/get`. Khi cần phân tích theo operation, thêm observation ở handler/dispatcher/service.

Pseudocode:

~~~text
handleMcpOperation(request, verifiedCaller):
  method = validatedMcpMethod(request)
  target = allowedTargetNameOrUnknown(request)

  observation = start("app.mcp.server.operation")
    lowCardinality:
      mcp.method = method
      mcp.target = target
      mcp.outcome = success|error|denied

  within observation:
    validate input/schema
    authorize principal + tenant + object
    invoke domain service
    sanitize result
  finally:
    stop observation
~~~

**Không coi các tên `start`, `validatedMcpMethod` là API Java SDK.** Điểm mở rộng thật phụ thuộc Spring AI MCP annotations, request exchange, callbacks và phiên bản.

### 10.1. Giới hạn tên tool chưa đăng ký

Khi caller gửi tên tool rất dài/ngẫu nhiên, không dùng trực tiếp làm metric label. Đưa unknown names vào nhãn định sẵn `unknown`, đồng thời kiểm length và an toàn logs. Nếu không, client có thể gây cardinality explosion.

### 10.2. Tool, resource và prompt đều cần quan sát

Một server có thể có:

- `tools/list`, `tools/call`.
- `resources/list`, `resources/read`.
- `prompts/list`, `prompts/get`.
- Completion hoặc subscription nếu capability hỗ trợ.

`spring.ai.tool` không tự đại diện cho toàn bộ ba nhóm MCP. Thêm observation ở operation tương ứng nếu mục tiêu là đo tất cả.

### 10.3. Telemetry không được làm business fail vô cớ

Collector không sẵn sàng nên gây mất/giảm telemetry theo policy, không giữ thread hoặc làm một công cụ đọc đơn hàng thất bại chỉ vì exporter bị timeout. Phân biệt trường hợp business audit bắt buộc riêng với observability thông thường.

## 11. Context propagation qua thread boundaries

### 11.1. CompletableFuture hoặc executor

~~~text
HTTP request thread has parent span
    -> CompletableFuture.supplyAsync(...)
    -> executor thread loses ThreadLocal context
    -> MCP Client call creates new trace root
~~~

Dùng cơ chế propagation chính thức của Micrometer/OTel/Spring phù hợp với executor. Không lưu `currentTraceId`, `currentTenant` hoặc token trong một mutable singleton dùng chung.

### 11.2. Reactor và WebFlux

Trong Reactor, context có thể nằm trong reactive `Context`. Cần:

- Instrument tại subscription thực.
- Propagate qua scheduler switching và callbacks.
- Kết thúc span ở complete/error/cancel.
- Không block event loop vì tracing/exporter.
- Kiểm caller/security context riêng với tracing context.
- Đảm bảo hai đồng thời requests không trộn context.

Một log có cùng `traceId` nhờ MDC **chưa chứng minh** parent-child spans đã nối đúng; cần kiểm exporter.

## 12. Streaming, TTFT và thời gian thực

Một request streaming có nhiều mốc:

| Mốc | Ý nghĩa |
| --- | --- |
| user_request_received | App nhận request |
| model_request_started | Gửi request model |
| model_first_token_received | TTFT khi provider có token streaming |
| tool_callback_started | Bắt đầu gọi tool |
| mcp_request_sent | MCP Client gửi |
| mcp_server_received | MCP Server nhận |
| domain_service_started | Bắt đầu nghiệp vụ |
| mcp_result_received | Nhận tool result |
| model_final_completed | Model hoàn tất |
| user_response_completed | App gửi xong response |

**TTFB** (first HTTP byte) không bằng **TTFT** (first model token). SSE event đầu tiên có thể là control/heartbeat, không phải nội dung trả lời.

### 12.1. Span kết thúc theo lifecycle thực

`ChatClient.stream()` trả một publisher; span có thể cần sống đến khi stream complete/cancel, không phải khi method trả về `Flux`. Nếu người dùng hủy sau token thứ 10, outcome cần là `cancelled` theo instrumentation, không tự báo success.

### 12.2. Cancellation không rollback tool ghi

Nếu tool đã commit một transaction nhưng client hủy stream, span có thể ghi cancellation dù business effect đã thành công. Cần transaction state/idempotency để kết luận, không lấy span status làm bằng chứng rollback.

### 12.3. Không cộng durations song song

Hai tools chạy song song 500 ms có tổng 1.000 ms span durations nhưng chỉ tốn khoảng 500 ms wall-clock. Tìm bottleneck bằng critical path, concurrency, start/end timestamps.

## 13. Retry và phân loại lỗi trong trace

Một operation đọc có thể retry:

~~~text
app.mcp.client.call get_order_status 1250ms
  ├─ attempt 1  220ms => HTTP 503
  ├─ backoff    250ms
  ├─ attempt 2  300ms => timeout
  ├─ backoff    230ms
  └─ attempt 3  250ms => success
~~~

Đây là span tree **do ứng dụng thiết kế**, không bảo đảm MCP Java SDK tự tạo attempt spans.

### 13.1. HTTP outcome khác MCP tool outcome

| Tình huống | Ghi trong tracing |
| --- | --- |
| HTTP 401 | Authentication failure, không log token |
| HTTP 403 | Authorization denied |
| JSON-RPC invalid params | Protocol/validation error |
| Unknown tool | Registry/protocol error |
| HTTP 200 + `isError=true` | Tool execution error |
| HTTP 503/504 | Transport/upstream error |
| Timeout | Có thể chưa biết backend đã commit |
| User cancels | Cancellation |
| Retry exhausted | Hết attempts/deadline |

Một HTTP 200 không tự chứng minh tool thành công. Không retry tool ghi chỉ vì span có error, vì lỗi response có thể xảy ra **sau khi server commit**.

### 13.2. Trace ID không phải idempotency key

`create_return_request` có thể commit rồi mất response. Tracing giúp phát hiện vấn đề nhưng không ngăn tạo hai yêu cầu. Dùng idempotency key, transaction, reconciliation và kiểm trạng thái nghiệp vụ, không dùng JSON-RPC `id` hoặc `traceId` để chống trùng.

## 14. Metrics đồng hành với tracing

Tên metrics dưới đây là **đề xuất cho ứng dụng**, không phải tên tự xuất mặc định của mọi SDK.

| Metric | Mục tiêu |
| --- | --- |
| `app.mcp.client.calls` | Số calls theo method/outcome |
| `app.mcp.client.duration` | Latency client operation |
| `app.mcp.server.calls` | Số request server |
| `app.mcp.server.duration` | Latency server |
| `app.mcp.tool.errors` | Lỗi tool execution |
| `app.mcp.transport.errors` | Lỗi transport |
| `app.mcp.retries` | Số attempts bổ sung |
| `app.mcp.inflight` | Số operations đang xử lý |
| `app.mcp.stream.cancelled` | Số stream bị hủy |
| `app.mcp.trace.propagation.miss` | Lần thiếu parent dù kỳ vọng |
| `app.mcp.domain.duration` | Domain service latency |
| `app.mcp.invalid.inputs` | Lỗi validation |
| `app.mcp.response.bytes` | Phân phối kích thước response |

Micrometer meter names có thể được đổi định dạng khi export Prometheus. Đừng kỳ vọng dấu chấm/underscore giống hệt trong mọi backend.

### 14.1. Chỉ dùng labels có cardinality thấp

Phù hợp:

~~~text
mcp.method = tools/call
mcp.tool.name = get_order_status
mcp.transport = http|stdio
mcp.outcome = success|error|timeout|denied
~~~

Không phù hợp:

~~~text
orderId = DH-108
traceId = 4bf92f...
userEmail = ...
promptText = ...
authorization = Bearer ...
~~~

TraceId là duy nhất từng trace, gây cardinality cực lớn nếu đưa vào metric labels. Dữ liệu người dùng còn có nguy cơ rò rỉ.

### 14.2. Percentiles và histogram

P50 mô tả mức điển hình; P95/P99 giúp tìm đuôi độ trễ. Nên:

- Tách latency của `ChatModel`, MCP transport và domain service.
- Nhóm theo tool names đã đăng ký hoặc operation class.
- Theo dõi tỷ lệ lỗi MCP tool bên cạnh HTTP 5xx.
- Đo operation duration **gồm** retry/backoff.
- Tách streaming duration và unary tool latency.
- Không kết luận từ sample size quá nhỏ.

## 15. Bảo mật và quyền truy cập vào traces

Exporter/collector/Jaeger/Tempo/Zipkin là đích lưu trữ dữ liệu. Trace có thể bị xem bởi những người không có quyền đọc tài liệu nghiệp vụ. Vì vậy không đưa raw prompt, tool arguments hoặc kết quả công cụ vào telemetry mặc định.

### 15.1. Cấu hình giảm xuất nội dung

Spring AI 2.x mô tả những properties cho content logging, ví dụ:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    tools:
      observations:
        include-content: false
~~~

Đối chiếu tên properties theo Spring AI đang dùng. Tắt các option này **chưa bảo đảm** một HTTP SDK, gateway hoặc APM agent khác không log body; phải kiểm toàn bộ pipeline.

### 15.2. Dữ liệu không nên đưa vào spans/logs/baggage

- Bearer/refresh tokens, API keys, cookies.
- Raw prompt, model completion và chat memory.
- `tools/call.arguments` hoặc `CallToolResult.content` chưa lọc.
- Email, địa chỉ, số điện thoại, số tài khoản.
- Private resource URI/file paths chứa bí mật.
- Nội dung binary/ảnh/tài liệu nội bộ.
- Stack trace hoặc SQL chứa thông tin hạ tầng.
- `tenantId`/role claims chưa được phép lan truyền.
- Baggage có thông tin định danh hoặc credential.

### 15.3. Log cấu trúc tối thiểu

~~~json
{
  "timestamp": "2026-11-28T10:10:00Z",
  "service": "orders-mcp",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "mcpMethod": "tools/call",
  "toolName": "get_order_status",
  "outcome": "timeout",
  "durationMs": 520,
  "attempt": 2
}
~~~

Đây là schema log của ứng dụng, không phải định dạng MCP bắt buộc. Cần retention, masking, role-based access cho tracing backend.

### 15.4. External trace context là dữ liệu không tin cậy

Một caller có thể tự tạo traceId và gửi baggage cực dài. Phải:

1. Validate W3C format.
2. Hạn chế kích thước/số key.
3. Loại baggage chứa secret hoặc PII.
4. Chống log injection bằng escape/sanitization.
5. Không dùng trace metadata để cấp quyền.
6. Có quota/sampling để chống telemetry DoS.
7. Kiểm trust boundary khi chấp nhận remote parent.

## 16. Correlation khi SDK không hỗ trợ propagation

Nếu MCP Client không inject được hoặc MCP Server không extract được trace, có thể dùng correlation ID của ứng dụng qua một kênh metadata/HTTP header được thiết kế và kiểm soát.

~~~text
App log:
  correlation=demo-op-100 tool=get_order_status outcome=timeout

MCP Server log:
  correlation=demo-op-100 method=tools/call outcome=error
~~~

Không đưa ID vào model prompt hoặc tool arguments khi schema không có trường này. Không tin một mã bất kỳ do caller gửi là business identity hoặc quyền truy cập.

### 16.1. Báo cáo mức độ thực tế

~~~text
Correlation available: YES
Same traceId across processes: NO / UNKNOWN
Parent-child relationship verified: NO
Both services export telemetry: YES
~~~

Correlation không thay distributed tracing. Có thể vẫn điều tra lỗi hữu ích, nhưng phải nói rõ giới hạn.

### 16.2. Background work và span links

Nếu một MCP tool khởi tạo job chạy sau hàng giờ, một trace có thể kết thúc trước khi job bắt đầu. Không giữ span cha mở vô hạn. Dùng business operation ID hoặc span links khi SDK/tracer hỗ trợ, và bảo vệ dữ liệu correlation theo policy.

## 17. Kiểm thử unit, integration và end-to-end

### 17.1. Unit test cho Observation

Dùng `ObservationRegistry` với test handler/in-memory recorder để kiểm:

- Tên observation đúng.
- Nhãn cardinality thấp.
- Observation kết thúc khi success/error.
- Không có raw prompt, token, PII trong attributes.
- Unknown tool name không được ghi nguyên thành metric label.
- Retry count không bị nhân.
- Tool error `isError=true` không bị ghi thành success giả.

Không cần collector thật cho unit tests; đừng assert duration chính xác đến nanosecond.

### 17.2. Test Streamable HTTP

1. Chạy App/ChatClient và MCP Server trong hai test contexts/processes.
2. Bật sampling 100% **chỉ trong test**.
3. Dùng collector test hoặc in-memory span exporter.
4. Dùng fake ChatModel đề nghị tool `get_order_status`.
5. Xác minh app `spring.ai.chat.client`/`spring.ai.tool` spans.
6. Kiểm request HTTP từ MCP Client có W3C trace context nếu integration hỗ trợ.
7. Kiểm server extract remote parent và tạo span.
8. Assert cùng traceId, parentSpanId **của span đang được inject**, không đoán theo sơ đồ.
9. Tạo lỗi `isError`, HTTP 403, timeout và cancellation.
10. Quét exported spans/logs tránh canary secret.
11. Chạy đồng thời hai users, kiểm không trộn trace hoặc tenant.
12. Nếu không có auto-propagation, báo partial tracing và test correlation fallback.

### 17.3. Test STDIO

1. Khởi động child process MCP Server.
2. Kiểm stdout chỉ có JSON-RPC messages.
3. Nếu có SDK support, gửi `_meta.traceparent` trong mỗi request.
4. Kiểm server extract và tạo span theo từng request.
5. Gửi hai requests đồng thời với trace IDs khác nhau.
6. Kiểm stderr/exporter thay vì ghi log vào stdout.
7. Restart process, không reuse stale context.
8. Nếu thiếu propagation, test logs correlation và ghi rõ giới hạn.

### 17.4. Dùng Fake ChatModel để test quyết định tool

~~~text
ChatClient receives test prompt
  -> fake model selects get_order_status
  -> ToolCallbackProvider invokes MCP Client
  -> MCP Server returns fake order status
  -> fake model produces fixed final response
  -> inspect spans, metrics, logs
~~~

LLM thật có thể thay đổi số tool calls hoặc không gọi tool, khiến negative/integration tests thiếu tính lặp lại. Dùng fake model cho tracing contract; dùng model thật ở bài evaluation riêng.

## 18. Ma trận kiểm thử tracing và performance

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T1 | `ChatClient.call()` thành công | Có observation khi bật |
| T2 | `ChatClient.stream()` hoàn tất | Span kết thúc đúng lifecycle |
| T3 | Advisor chạy | Có advisor observation nếu hỗ trợ |
| T4 | Model chọn tool | Có `spring.ai.tool` hoặc span tương đương |
| T5 | MCP Client HTTP được instrument | Có W3C carrier |
| T6 | MCP Server HTTP extract carrier | Cùng traceId và parentage đúng |
| T7 | Gateway strip header | Phát hiện trace gap |
| T8 | HTTP SDK chưa instrument | Ghi rõ partial trace |
| T9 | STDIO hỗ trợ `_meta` tracing | Server extract đúng |
| T10 | STDIO không có bridge | Correlation fallback |
| T11 | Legacy MCP version | Không áp modern-only requirements |
| T12 | Modern MCP 2026-07-28 | `_meta` đúng version |
| T13 | `traceparent` malformed | Không crash, reject/ignore theo policy |
| T14 | Trace ID toàn zero | Không lan truyền như context hợp lệ |
| T15 | Baggage rất dài | Có size limit |
| T16 | Baggage có token giả | Không xuất telemetry |
| T17 | Hai tenant gọi song song | Không trộn security/trace context |
| T18 | Reactor chuyển scheduler | Giữ parent khi configured |
| T19 | CompletableFuture đổi thread | Context đúng hoặc gap được phát hiện |
| T20 | HTTP 200 nhưng `isError=true` | Ghi tool error |
| T21 | HTTP 401/403 | Phân loại auth, không log bearer |
| T22 | MCP Client timeout | Span kết thúc, outcome đúng |
| T23 | Streaming cancellation | Không treo span |
| T24 | Tool đọc retry | Attempts/backoff được ghi chính xác |
| T25 | Tool ghi commit rồi mất response | Không dùng trace thay idempotency |
| T26 | OTLP collector outage | Business path không bị phá ngoài policy |
| T27 | Sampling thấp | Không kết luận request không chạy |
| T28 | Prompt/result chứa canary | Không xuất raw content |
| T29 | Unknown tool name cực dài | Không tạo cardinality attack |
| T30 | STDIO debug log ra stdout | Test fail |
| T31 | Hai tool chạy song song | Spans phản ánh overlap |
| T32 | Cache hit | Không ghi network call giả |
| T33 | `resources/read`, `prompts/get` | Có observation nếu integration hỗ trợ |
| T34 | Nâng Spring AI/MCP Java SDK | Tracing contract vẫn đúng hoặc gap rõ |
| T35 | Model P95 tăng | Trace xác định model bottleneck |
| T36 | MCP domain P95 tăng | Trace xác định server bottleneck |
| T37 | Exporter endpoint sai | Phát hiện collector gap |
| T38 | Bị thu hồi quyền | Trace không cấp quyền hoặc làm lộ data |
| T39 | Tool execution error có PII canary | Không leak vào span/log |
| T40 | Correlation ID do caller giả mạo | Không trở thành identity |

### 18.1. Assertions đúng về parentage

~~~text
appHttpSpan.traceId == appChatSpan.traceId

IF propagationSupported:
  outboundContext.traceId == serverMcpSpan.traceId
  outboundContext.spanId == serverMcpSpan.parentSpanId

IF propagationUnsupported:
  record PARTIAL_TRACE
  verify safe correlation fallback
~~~

Có thể có một HTTP client span giữa app wrapper và MCP Server. Parent thực tế là **span context đã được inject**, không phải span mà test tự đoán.

### 18.2. Privacy canary tests

Dùng dữ liệu giả:

~~~text
prompt: TEST_PRIVATE_PROMPT_CANARY
tool arguments: TEST_ORDER_CANARY
baggage: TEST_UNSAFE_BAGGAGE_CANARY
~~~

Quét spans, logs, exported telemetry, metrics labels để bảo đảm không có các chuỗi ở nơi bị policy cấm. Không dùng token hoặc PII thật làm test data.

## 19. Bài thực hành: quan sát một câu hỏi qua hai MCP tools

**Bối cảnh:** Spring Boot + Spring AI `ChatClient` xử lý câu hỏi đơn hàng. MCP Server cung cấp `get_order_status`, `check_return_eligibility`, resource `kb://policy/returns` và prompt `explain-return-policy`.

**Yêu cầu:**

1. Khóa Spring Boot, Spring AI BOM, MCP Java SDK và transport/protocol version.
2. Bật Actuator/Micrometer Tracing/OpenTelemetry và kiểm collector.
3. Dùng Fake ChatModel để có hai tool calls xác định.
4. Kiểm `spring.ai.chat.client`, `gen_ai.client.operation`, `spring.ai.tool` khi supported.
5. Thêm `app.mcp.client.call` Observation ở gateway do app kiểm soát.
6. Với HTTP, kiểm W3C headers và remote parent; với STDIO, thử `_meta` khi SDK hỗ trợ.
7. Thêm server handler/domain observation theo API version thực.
8. Nếu SDK không nối context, ghi rõ gap và dùng correlation ID có hợp đồng.
9. Đo model, callback, MCP network, domain/database và end-to-end latency.
10. Giả lập `isError=true`, HTTP 403, timeout và cancel; ghi outcomes đúng.
11. Với retry, đếm attempts và backoff, không nhân business side effects.
12. Kiểm hai users/tenants đồng thời không trộn context.
13. Tắt raw prompt/tool content logging, test canary.
14. Thiết lập dashboard P50/P95/P99 theo tool allowlist, error rate, in-flight.
15. Kiểm collector outage không làm request nghiệp vụ treo.
16. Chạy test T1–T40 theo capabilities thực tế.
17. Nâng thử SDK và so span graph/metadata để bắt regression.
18. Viết báo cáo bottleneck có evidence từ spans và metrics.

**Tiêu chí hoàn thành:** đo được đường đi qua những hop được hỗ trợ; chỉ công bố distributed tracing khi remote parentage được xác minh; khi thiếu bridge phải báo partial trace rõ; lỗi/timeout/cancel đúng phân loại; traces/logs không lộ bí mật và không thay thế authorization.

## 20. Câu hỏi tự kiểm tra

**1. Trace ID và conversation ID giống nhau không?**  
Không. Conversation có thể tồn tại qua nhiều traces và nhiều lượt chat.

**2. Bật Actuator có đảm bảo MCP Server span tự là child của ChatClient span?**  
Không. Cần instrumentation và trace context propagation thực.

**3. `traceparent` có phải bằng chứng người gọi được xác thực không?**  
Không. Client có thể tự đặt nó; backend vẫn phải kiểm bearer identity/ACL.

**4. Có `_meta.traceparent` trong request đồng nghĩa trace đã nối?**  
Không. Server phải extract context, tạo/export spans và parentage phải đúng.

**5. STDIO có sử dụng HTTP traceparent header không?**  
Không. Cần message metadata/cơ chế SDK hoặc correlation thay thế.

**6. Vì sao không đưa traceId vào Prometheus labels?**  
Cardinality rất cao vì mỗi trace ID là giá trị khác nhau.

**7. HTTP 200 có thể đồng thời là tool error không?**  
Có. `CallToolResult.isError=true` biểu thị lỗi tool dù transport HTTP thành công.

**8. Reactor scheduler có tự mang ThreadLocal tracer context không?**  
Không mặc định. Cần context propagation tích hợp.

**9. Có thể cộng span durations của hai tools song song để ra wall-clock?**  
Không. Các spans overlap; dùng critical path.

**10. Streaming bị hủy nghĩa là backend tool ghi đã rollback?**  
Không. Cancellation của stream không chứng minh transaction rollback.

**11. Vì sao không log raw tool results trong traces mặc định?**  
Vì chúng có thể chứa secret, PII hoặc tài liệu nội bộ.

**12. Correlation ID chung đã chứng minh parent-child spans?**  
Chưa. Phải kiểm traceId và parentSpanId/span links thực.

**13. Collector lỗi có buộc business tool lỗi không?**  
Không trong observability thông thường; exporter phải có timeout/budget riêng.

**14. Khi nâng SDK cần kiểm gì?**  
Span lifecycle, W3C propagation, `_meta`, observation names và error mapping theo bản mới.

**15. MCP session ID có phải trace ID hay quyền truy cập không?**  
Không. Nó là thông tin phiên transport ở legacy và không thay tracing/authentication.

## Tài liệu đối chiếu

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html
- Spring AI MCP Integration: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring Boot 3.5 Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Spring Boot Tracing (current): https://docs.spring.io/spring-boot/reference/actuator/tracing.html
- Spring Framework Observability: https://docs.spring.io/spring-framework/reference/integration/observability.html
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- MCP 2026-07-28 Transports: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports
- MCP 2026-07-28 Release Candidate: https://blog.modelcontextprotocol.io/posts/2026-07-28-release-candidate/
- W3C Trace Context: https://www.w3.org/TR/trace-context/
- OpenTelemetry Context Propagation: https://opentelemetry.io/docs/concepts/context-propagation/

**Lưu ý phiên bản:** các observation names, dependency properties, MCP request metadata và SDK callback APIs phụ thuộc Spring Boot 3/4, Spring AI 1.x/2.x, MCP legacy/modern và transport. Mọi ví dụ phải được kiểm với dependencies thực tế trước production.

## Ghi nhớ

Để truy vết hệ thống Spring AI MCP, cần quan sát riêng **ChatClient, ChatModel, tool callback, MCP Client, transport, MCP Server và domain service**. Spring AI có các observations như `spring.ai.chat.client` và `spring.ai.tool`, nhưng **không tự bảo đảm** toàn bộ MCP Client/Server nằm trong một trace. Qua HTTP, kiểm W3C headers; qua STDIO hoặc MCP modern, dùng `_meta.traceparent` nếu SDK hỗ trợ. Chỉ tuyên bố tracing end-to-end khi **traceId/remote parentage thực sự đúng**; nếu không, dùng correlation an toàn và ghi rõ gap. Trace context không phải credential; tool error khác HTTP status; metrics không được dùng labels cardinality cao; prompt, PII và raw tool results không được rò ra telemetry. **Quan sát tốt là bằng chứng chính xác về đường đi, hiệu năng và lỗi, kể cả khi phải chỉ ra phần chưa đo được.**
