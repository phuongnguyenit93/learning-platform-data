# Thiết kế log có cấu trúc và che dữ liệu nhạy cảm

## Mục tiêu bài học

Trong chương **Quan sát hệ thống và tối ưu hiệu năng** của module **SPRING_AI_MCP**, bài này hướng dẫn thiết kế **structured logging** (log có cấu trúc) cho ứng dụng Spring AI sử dụng Model Context Protocol, đồng thời ngăn dữ liệu nhạy cảm rò rỉ qua logs, traces, audit, metrics và các hệ thống thu thập telemetry.

Spring AI cho phép một ứng dụng `ChatClient` kết nối MCP Client/Server để dùng **tools, resources và prompts** qua hợp đồng thống nhất; ứng dụng còn có thể chọn STDIO hoặc HTTP transport, thực hiện công cụ với quyền khác nhau và xử lý lỗi. Khi vận hành, ta cần biết *công cụ nào được gọi, từ server nào, mất bao lâu và lỗi ở đâu* mà **không ghi nguyên user prompt, access token, tool arguments, tool result, dữ liệu khách hàng hoặc thông tin nội bộ**.

Sau bài học, bạn có thể:

1. Phân biệt **structured application log, distributed trace, metric, security audit và dữ liệu nghiệp vụ**; xác định loại nào cần giữ lâu và loại nào không nên thu thập.
2. Thiết kế **một schema sự kiện JSON có danh sách trường được phép (allowlist)** dành cho các bước `initialize`, `tools/list`, `tools/call`, `resources/read`, `prompts/get` và những điểm quan trọng trong `ChatClient`.
3. Gắn **`traceId`, `spanId`, `requestId`, `sourceId` và mã tool** để liên kết luồng host → MCP Client → MCP Server → service, không nhầm correlation ID với danh tính/credential.
4. Phân loại **PII, secrets, prompt, tool input/output, exception, resource contents, HTTP headers và session IDs** theo chính sách ghi log.
5. Áp **field allowlisting trước khi log**, dùng masking/redaction và pseudonymization như lớp bổ sung; giải thích vì sao một regex không đủ.
6. Dùng Java/SLF4J/MDC và mô hình typed log event để phát sinh thông điệp ổn định, giới hạn giá trị/độ dài và tránh serialize nguyên entity.
7. Tránh **MDC leakage** với request bất đồng bộ, Reactor/WebFlux và connection pool; không coi `ThreadLocal` tự theo request qua mọi scheduler.
8. Bảo vệ STDIO stdout, Streamable HTTP/SSE, MCP error paths và telemetry của model/provider khỏi lộ dữ liệu.
9. Giám sát hiệu năng và chi phí bằng **histogram, counters, tỷ lệ lỗi, tokens và latency**, tránh biến metric labels thành kho dữ liệu cá nhân.
10. Thiết kế kiểm thử và quy trình ứng phó khi phát hiện token hoặc PII đã lọt vào hệ thống logging.

**Ví dụ xuyên suốt:** một host Spring AI kết nối hai MCP Servers `orders-prod` và `knowledge-prod`. Người dùng hỏi: “Đơn ORD-1001 đã giao chưa?”. Model có thể gọi `get_order_status`, rồi câu trả lời được tổng hợp từ tool result. Chúng ta cần truy vết quá trình này nhưng **không log địa chỉ giao hàng, số điện thoại, email, prompt chứa PII, bearer token hay phần thân tài liệu**.

> **Lưu ý về phiên bản:** cấu hình Spring Boot Actuator/Micrometer Tracing, Logback JSON encoder, tên observation/span của Spring AI, callback SDK MCP và mức hỗ trợ `structuredContent` thay đổi theo release. Những ví dụ Java dùng **Java 17+ và SLF4J 2.x** khi chỉ rõ; cấu hình collector/encoder được mô tả như kiến trúc để kiểm theo dependencies thực tế. Không khẳng định chỉ bật một property `logging.*` là tự động có JSON logging hoặc tự động che prompt/tool result. Các ví dụ không phải lệnh triển khai production đã kiểm thử.

## 1. Logging là công cụ quan sát, không phải kho sao chép hội thoại

Một cách gỡ lỗi dễ làm nhưng rủi ro cao:

```java
// KHÔNG KHUYẾN NGHỊ: raw prompt và raw result có thể chứa secrets.
logger.info("Chat prompt={}", prompt);
logger.info("MCP result={}", toolResult);
logger.error("MCP call failed, request={}", request, error);
```

Những lệnh trên tạo nhiều vấn đề:

- `prompt` có thể chứa tên người, địa chỉ, thông tin sức khỏe hoặc dữ liệu tenant.
- `toolResult` có thể chứa `content[].text`, `structuredContent`, attachment và dữ liệu từ các hệ thống khác.
- `request.toString()` có thể vô tình in cả `arguments` hoặc token trong transport headers.
- `error.getMessage()`/stack trace có thể chứa URL nội bộ, credentials, payload hoặc câu SQL.
- Log thường được **nhân bản** sang file, collector, cloud dashboard, backup và hệ thống cảnh báo, mở rộng tập người có thể nhìn thấy dữ liệu.

**Mục tiêu logging không phải ghi nhiều nhất, mà là trả lời câu hỏi vận hành bằng ít dữ liệu nhạy cảm nhất.**

### Bốn nguồn thông tin quan sát

| Loại | Câu hỏi trả lời | Ví dụ được phép | Không nên mặc định lưu |
| --- | --- | --- | --- |
| **Application log** | Một sự kiện cụ thể đã xảy ra? | `tool_call_completed`, `sourceId`, `durationMs`, `outcome` | Raw prompt, tool result, request body. |
| **Distributed trace** | Lời gọi nào tạo ra độ trễ/lỗi? | Span `mcp.tool.call` và quan hệ parent/child | Nội dung toàn bộ arguments hoặc response trong span attributes. |
| **Metric** | Xu hướng hệ thống ra sao? | Số lượt gọi, tỷ lệ lỗi, latency p95/p99 | Email/user ID/order ID làm label. |
| **Security/audit log** | Ai thực hiện hành động được phép và kết quả là gì? | Actor reference đã kiểm soát, action, decision, object reference khi cần | Access token, credential; dữ liệu nghiệp vụ không cần cho audit. |

**Audit không đồng nghĩa application log.** Với thao tác ghi như hoàn tiền, audit có thể cần lưu bền, quyền đọc hạn chế và bằng chứng bất biến; debug log có thể có TTL ngắn. Không dùng một tập log tùy ý làm ledger kế toán hoặc bằng chứng transaction.

## 2. Bản đồ các điểm cần log trong Spring AI và MCP

```mermaid
flowchart TD
    U["Người dùng đã xác thực"] --> H["Spring AI Host / ChatClient"]
    H --> M["Model backend"]
    M -->|"Tool selection / tool call proposal"| H
    H --> C["MCP Client"]
    C -->|"JSON-RPC tools/call"| S["MCP Server"]
    S --> B["Business service / database"]
    B --> S
    S -->|"CallToolResult"| C
    C --> H
    H -->|"Final answer"| U
    H -. "Safe events" .-> O["Telemetry pipeline"]
    C -. "Safe events" .-> O
    S -. "Safe events" .-> O
    O --> L["Logs"]
    O --> T["Traces"]
    O --> K["Metrics"]
```

Một yêu cầu “đơn hàng tới đâu?” có thể có chuỗi sự kiện:

```text
chat_request_started
  → mcp_connection_ready
  → mcp_tool_dispatch_started
  → mcp_tool_dispatch_completed
  → chat_model_response_completed
chat_request_completed
```

Một hệ thống **không cần ghi toàn bộ hội thoại** để tính latency, xác định MCP Server lỗi hoặc xem tool có được gọi không.

### Kiểm đúng nguồn lỗi

Một ca thất bại có thể thuộc:

- **Transport:** STDIO process thoát, HTTP 401/415, SSE stream ngắt.
- **JSON-RPC/MCP:** sai method, protocol negotiation hoặc invalid params.
- **Tool business:** `CallToolResult.isError=true` hoặc kiểm quyền không đủ.
- **Model/provider:** timeout, quota, tool calling không được hỗ trợ.
- **Host orchestration:** ToolCallback không được cấp, source routing sai, fallback sai.

Nếu logs chỉ chứa `"Something went wrong"`, rất khó chẩn đoán. Nếu logs chứa **toàn bộ request/response**, rủi ro rò dữ liệu lại quá cao. Giải pháp là **event taxonomy có mã lỗi và nguồn rõ, nhưng payload tối thiểu**.

## 3. Phân loại dữ liệu trước khi đặt log fields

Mỗi field dự kiến ghi phải trả lời: **“Tại sao cần trường này, nó có thể là PII/secret không, ai đọc và giữ bao lâu?”**

| Dữ liệu | Ví dụ | Chính sách mặc định |
| --- | --- | --- |
| Tên method MCP từ allowlist | `tools/call` | Có thể log như enum/name đã chuẩn hóa. |
| Tên tool công khai đã đăng ký | `get_order_status` | Có thể log sau khi kiểm từ catalog đáng tin. |
| Source/connection alias nội bộ | `orders-prod` | Có thể log theo ID không chứa hostname bí mật. |
| Outcome/loại lỗi chuẩn hóa | `SUCCESS`, `TIMEOUT`, `DENIED` | Có thể log. |
| Thời lượng, số bytes, token counts | `durationMs=48`, `outputTokens=120` | Có thể log nếu phù hợp chính sách. |
| Trace/span IDs | Chuỗi hệ thống tạo | Có thể log sau validation; **không phải credential**. |
| JSON-RPC `id` | `51` | Có ích ở mức correlation trong phiên; cần giới hạn độ dài nếu là string. |
| Principal/tenant | Actor và tenant thật | Dùng internal reference hoặc pseudonymous ID theo policy, không ghi tên/email. |
| `orderId`, `ticketId` | Mã nghiệp vụ | Có thể là dữ liệu nhạy cảm; chỉ log reference khi thực sự cần và kiểm quyền. |
| User prompt, model messages | Câu hỏi có tên, nội dung cá nhân | **Không capture mặc định**. |
| MCP tool `arguments` | Địa chỉ, nội dung ticket, key | **Không log raw**; chỉ một số đặc tính được duyệt như độ dài input. |
| MCP `content`/`structuredContent` | Tool outputs và tài liệu | **Không log raw**; có thể ghi content type/size. |
| Resource/prompt text | Tài liệu nội bộ, mẫu prompt | **Không log raw**. |
| HTTP `Authorization`/cookies | Bearer token, session credential | **Không log**. |
| `Mcp-Session-Id`, query auth code | Có thể dùng để liên kết phiên | Không log nguyên; có thể dùng reference đã băm/HMAC khi hợp lệ. |
| Exception message/stack | Có thể chứa URL, token, data | Chỉ log mã lỗi đã phân loại; stack trace vào kênh bảo vệ khi thực sự cần. |
| OAuth token claims | `sub`, `aud`, `scope` | Không ghi raw token; chỉ policy outcome, source hoặc pseudonym được duyệt. |
| File paths, env vars | Path nội bộ, credentials | Không ghi nguyên nếu chứa cấu trúc hệ thống/secret. |

Một `orderId` không mang dạng email vẫn có thể giúp xác định khách hàng. **Không đồng nhất “không match regex PII” với “công khai an toàn”.**

### Quy tắc tiết kiệm dữ liệu

Nếu câu hỏi vận hành là “tool bị timeout bao nhiêu lần?”, ghi:

```json
{
  "event": "mcp.tool.call.completed",
  "sourceId": "orders-prod",
  "tool": "get_order_status",
  "outcome": "TIMEOUT",
  "durationMs": 1500
}
```

Không cần:

```json
{
  "prompt": "Đơn của Nguyễn Thị...",
  "authorization": "Bearer ....",
  "arguments": {"orderId":"ORD-1001","customerEmail":"..."},
  "toolResult": {"customerPhone":"..."}
}
```

Khối thứ hai là **phản ví dụ**, không phải mẫu logging nên áp dụng.

## 4. Thiết kế schema log JSON ổn định

Structured logging nghĩa là **mỗi sự kiện có key và type nhất quán**, thay vì chuỗi tự do cần regex để phân tích.

Một event an toàn minh họa:

```json
{
  "timestamp": "2026-11-28T15:45:00.120Z",
  "severity": "INFO",
  "service": "orders-mcp-server",
  "environment": "test",
  "event": "mcp.tool.call.completed",
  "schemaVersion": 1,
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "sourceId": "orders-prod",
  "transport": "streamable_http",
  "mcpMethod": "tools/call",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "durationMs": 48,
  "responseBytes": 180
}
```

Đây là **schema do ứng dụng định nghĩa**, không phải format bắt buộc của MCP hay OpenTelemetry. `traceId`/`spanId` là giá trị ví dụ có hình dạng của tracing IDs, không phải một trace thật.

### Field tối thiểu nên chuẩn hóa

| Field | Kiểu | Lý do |
| --- | --- | --- |
| `timestamp` | ISO 8601 UTC string | Sắp xếp và điều tra theo thời gian; tránh timezone mơ hồ. |
| `severity` | Enum | Lọc INFO/WARN/ERROR. |
| `service` | String từ cấu hình đáng tin | Phân biệt host, MCP Server và collector. |
| `environment` | Enum/ID | Tránh trộn dev/test/prod. |
| `event` | Enum/name cố định | Thống kê ổn định, không để input tự quyết event name. |
| `schemaVersion` | Number | Quản lý tiến hóa format log. |
| `traceId`, `spanId` | ID do tracing quản lý | Ghép chuỗi sự kiện. |
| `sourceId` | Alias MCP Server | Phân biệt cùng tên tool ở nhiều servers. |
| `transport` | Enum | Khoanh vùng STDIO/HTTP. |
| `mcpMethod`, `tool` | Canonical method/tool | Xác định thao tác ở mức không chứa arguments. |
| `outcome` | Enum | Success, validation error, denied, timeout… |
| `durationMs` | Number | Đo thời gian, không parse chuỗi `"48ms"`. |
| `errorCode` | Enum nếu lỗi | Tách lỗi transport, protocol, business. |

**Tên field là hợp đồng nội bộ.** Đừng thay `durationMs` thành `elapsed` hay biến số thành chuỗi tùy môi trường; dashboards và alerting có thể phụ thuộc schema.

### Quy tắc format nên chọn rõ

- `timestamp` dùng UTC và có offset, ví dụ kết thúc `Z`.
- Thời lượng là số có đơn vị trong tên field: `durationMs`.
- Bytes là integer không âm: `requestBytes`, `responseBytes`.
- `outcome` chỉ lấy từ allowlist như `SUCCESS`, `ERROR`, `DENIED`, `TIMEOUT`.
- Các field optional có thể bỏ nếu không biết; **không bịa `0`** khi không có số đo.
- Cấu trúc log không tự ghi nội dung yêu cầu để “dễ debug”.
- Khi dùng error code từ backend, cần map sang **mã nội bộ an toàn** và giới hạn cardinality.

## 5. Phân biệt log schema và MCP JSON-RPC schema

MCP message có hình dạng như:

```json
{
  "jsonrpc": "2.0",
  "id": 51,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

**Không log nguyên JSON-RPC body** chỉ vì nó là JSON. Structured logging không có nghĩa “serialize mọi object sang JSON”. Log event là **một object mới đã chọn field**, không phải bản copy của protocol message.

Ví dụ log tương ứng:

```json
{
  "event": "mcp.tool.call.started",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "sourceId": "orders-prod",
  "mcpMethod": "tools/call",
  "tool": "get_order_status",
  "requestSizeBytes": 146
}
```

**`requestSizeBytes` chỉ minh họa phép đo.** Hãy tính bằng bytes thực tế từ tầng transport nếu cần, không đoán dựa trên độ dài chuỗi UTF-16 Java.

### Kết quả công cụ cũng không được log nguyên

```json
{
  "jsonrpc": "2.0",
  "id": 51,
  "result": {
    "content": [
      {"type":"text","text":"Đã giao tới địa chỉ riêng của khách hàng."}
    ],
    "structuredContent": {
      "deliveryStatus":"DELIVERED",
      "customerEmail":"demo.user@example.invalid"
    },
    "isError":false
  }
}
```

Đây là **dữ liệu giả**, nhưng vẫn minh họa nguy cơ: nếu chỉ che `content[].text` rồi log `structuredContent`, email vẫn bị lộ.

Log an toàn hơn:

```json
{
  "event": "mcp.tool.call.completed",
  "tool": "get_order_status",
  "outcome": "SUCCESS",
  "resultContentTypes": ["text", "structured"],
  "resultSizeBytes": 246
}
```

Mỗi release MCP SDK có thể hỗ trợ content blocks khác nhau; cách đo byte/size cần dựa trên wire representation hoặc một định nghĩa được triển khai thống nhất, không tự giả định object luôn serialize được.

## 6. Kiến trúc logging tách khỏi đường dữ liệu nghiệp vụ

```mermaid
flowchart TD
    B["MCP transport / handler / ChatClient"] --> P["Safe telemetry producer"]
    P --> A["Allowlist fields + classify & bound values"]
    A --> J["Structured JSON encoder"]
    J --> Q["Bounded async logging queue / collector"]
    Q --> S["Logs, traces, metrics stores"]
    S --> R["RBAC + retention + audit access"]
    B -. "Không đi đường này" .-> N["Raw headers, prompt, result, secrets"]
```

Một **safe telemetry producer** nên chịu trách nhiệm:

1. Nhận các **trường typed đã được xác minh**, ví dụ enum `ToolOutcome`.
2. Từ chối hoặc bỏ field không thuộc allowlist.
3. Giới hạn độ dài string và số phần tử.
4. Tách metadata phục vụ hiệu năng khỏi dữ liệu người dùng.
5. Chuẩn hóa tên source/tool từ danh mục đáng tin.
6. Che/mã hóa pseudonym phù hợp cho actor khi audit thật sự cần.
7. Chuyển một **event đã an toàn** sang encoder JSON, không truyền raw request.
8. Nếu logging pipeline lỗi, phải có chính sách bảo vệ hệ thống; **không fallback sang raw debug dump**.

**JSON encoder chỉ bảo đảm format.** Nó không phải data-loss-prevention (DLP) engine và không tự phát hiện tất cả bí mật.

## 7. Java: khai báo sự kiện an toàn dưới dạng typed record

Thiết kế một object chỉ chứa các trường được cho phép là cách giảm lỗi hơn so với logger tự do nhận `Object...`.

```java
package com.example.mcp.observability;

import java.time.Instant;

public record SafeToolLogEvent(
        Instant occurredAt,
        String traceId,
        String sourceId,
        String toolName,
        Transport transport,
        Outcome outcome,
        long durationMs,
        ErrorCode errorCode) {

    public enum Transport {
        STDIO, STREAMABLE_HTTP, LEGACY_SSE
    }

    public enum Outcome {
        SUCCESS, DENIED, VALIDATION_ERROR,
        BUSINESS_ERROR, TIMEOUT, TRANSPORT_ERROR
    }

    public enum ErrorCode {
        NONE, INVALID_ARGUMENTS, ACCESS_DENIED,
        TOOL_FAILURE, UPSTREAM_TIMEOUT, MCP_DISCONNECTED
    }

    public SafeToolLogEvent {
        if (occurredAt == null
                || traceId == null || traceId.isBlank()
                || sourceId == null || sourceId.isBlank()
                || toolName == null || toolName.isBlank()
                || transport == null || outcome == null
                || errorCode == null || durationMs < 0) {
            throw new IllegalArgumentException(
                    "Invalid safe logging metadata");
        }

        if (traceId.length() > 128
                || sourceId.length() > 80
                || toolName.length() > 120) {
            throw new IllegalArgumentException(
                    "Logging metadata too long");
        }
    }
}
```

**Giá trị của kiểu record:** không có trường `arguments`, `prompt`, `rawResult`, `accessToken` hay `customerEmail` nên rất khó vô tình log các giá trị đó qua đường này.

Tuy nhiên, các kiểu `String` như `toolName` vẫn cần lấy từ nguồn **đáng tin**:

- `sourceId` là alias nội bộ từ client/server registry, không phải URL do mô hình gửi.
- `toolName` phải match tên trong tool catalog được duyệt.
- `traceId` do tracing context tạo, không phải một đoạn user text tùy ý.
- `errorCode` là enum đã ánh xạ, không phải exception message raw.

Một record chỉ kiểm `length` chưa chống được newline/control characters hoặc log injection nếu chúng lọt vào `sourceId` hay `toolName`. Hãy kiểm **character allowlist** khi xây từ registry, hoặc encode đúng JSON và dùng giới hạn chặt.

### Bổ sung factory kiểm tên nguồn/tool

```java
package com.example.mcp.observability;

import java.time.Instant;
import java.util.Set;

public final class SafeLogEventFactory {

    private final Set<String> approvedSources;
    private final Set<String> approvedTools;

    public SafeLogEventFactory(
            Set<String> approvedSources,
            Set<String> approvedTools) {

        this.approvedSources = Set.copyOf(approvedSources);
        this.approvedTools = Set.copyOf(approvedTools);
    }

    public SafeToolLogEvent completed(
            String traceId,
            String sourceId,
            String toolName,
            SafeToolLogEvent.Transport transport,
            SafeToolLogEvent.Outcome outcome,
            long durationMs,
            SafeToolLogEvent.ErrorCode errorCode) {

        if (!approvedSources.contains(sourceId)
                || !approvedTools.contains(toolName)) {
            throw new IllegalArgumentException(
                    "Unregistered source or tool");
        }

        if (!traceId.matches("[a-zA-Z0-9-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid trace reference");
        }

        return new SafeToolLogEvent(
                Instant.now(),
                traceId,
                sourceId,
                toolName,
                transport,
                outcome,
                durationMs,
                errorCode);
    }
}
```

**Đoạn mã này minh họa policy:** `approvedTools` có thể cần là tập **cặp `(sourceId, toolName)`** thay vì hai set độc lập, vì hai MCP Servers có thể cùng công bố tool tên `search` nhưng quyền khác nhau. Khi triển khai thật, nên tra **ToolCatalogEntry đã được đăng ký**, lấy tool name và sourceId từ entry đó thay vì tin tham số tự do.

`Instant.now()` chỉ thuận tiện cho ví dụ. Để unit test thời gian xác định hoặc kiểm clock skew, hãy **inject `Clock`** vào factory, không dùng real time làm expected value tuyệt đối.

## 8. Java: xuất structured log qua SLF4J 2.x

SLF4J 2.x có fluent logging API với key–value pairs. Mã minh họa:

```java
package com.example.mcp.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeEventLogger {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeEventLogger.class);

    public void completed(SafeToolLogEvent e) {
        LOG.atInfo()
                .addKeyValue("event", "mcp.tool.call.completed")
                .addKeyValue("schemaVersion", 1)
                .addKeyValue("timestamp", e.occurredAt().toString())
                .addKeyValue("traceId", e.traceId())
                .addKeyValue("sourceId", e.sourceId())
                .addKeyValue("tool", e.toolName())
                .addKeyValue("transport", e.transport().name())
                .addKeyValue("outcome", e.outcome().name())
                .addKeyValue("durationMs", e.durationMs())
                .addKeyValue("errorCode", e.errorCode().name())
                .log("MCP tool invocation completed");
    }
}
```

**Điều quan trọng:** `addKeyValue(...)` là API có cấu trúc ở phía logger, nhưng **output có thật sự là JSON object hay không phụ thuộc logging backend, encoder và appender**. Với Spring Boot/Logback, cần dùng bộ encoder/layout được version đang chạy hỗ trợ, chọn các field phù hợp và kiểm output thực tế. Không nên nói “dùng `addKeyValue` là tự động có JSON”.

### Một cấu hình backend cần bảo đảm

- Dữ liệu key–value được xuất thành các field có kiểu; `durationMs` là số.
- MDC `traceId/spanId` được đưa vào nếu có, không bị ghi hai bản mâu thuẫn.
- Exception stack trace **không được mặc định đổ raw message chứa secret**.
- Appender/encoder giữ Unicode bằng UTF-8.
- Có giới hạn size, queue, rollover và retention theo môi trường.
- Không capture HTTP bodies, request headers hoặc model prompts ngoài chính sách.

Nếu dự án đang dùng SLF4J 1.x hoặc một logging facade khác, dùng adapter tương đương; không copy API `atInfo()` khi dependency chưa hỗ trợ.

## 9. Không truyền raw Object cho logger

Một anti-pattern nguy hiểm:

```java
// Phản ví dụ: toString/serialization của object có thể lộ dữ liệu.
LOG.info("MCP request={}", request);
LOG.info("MCP result={}", result);
LOG.info("User context={}", context);
LOG.debug("Headers={}", headers);
```

Các object đó có thể thay shape giữa phiên bản SDK. Hôm nay `toString()` chỉ in method; ngày mai một dependency update có thể thêm `arguments` hoặc `Authorization`.

Thay bằng phép chiếu typed:

```java
// Minh họa nơi instrumentation đã được kiểm quyền.
SafeToolLogEvent event = eventFactory.completed(
        traceId,
        catalogEntry.sourceId(),
        catalogEntry.remoteName(),
        SafeToolLogEvent.Transport.STREAMABLE_HTTP,
        SafeToolLogEvent.Outcome.SUCCESS,
        48,
        SafeToolLogEvent.ErrorCode.NONE);

safeEventLogger.completed(event);
```

`catalogEntry` là object do ứng dụng tự định nghĩa và lưu metadata đáng tin. **Không** lấy `sourceId`/`remoteName` trực tiếp từ nội dung prompt hoặc tool result không kiểm.

### Tối thiểu hóa log tại source tốt hơn “redact sau”

Nếu raw request đã vào logger, encoder, async queue hoặc collector rồi mới scrub ở dashboard, dữ liệu có thể đã bị lưu/forward tới nơi khác. **Chỉ tạo event chứa metadata an toàn ngay tại nơi phát sinh** là cách bảo vệ mạnh hơn.

## 10. Redaction, masking và pseudonymization trong telemetry

Ba khái niệm này không đồng nghĩa:

| Cơ chế | Ví dụ | Mục đích | Giới hạn |
| --- | --- | --- | --- |
| **Field removal** | Không ghi `customerEmail` | Giảm dữ liệu thu thập. | Cần schema allowlist và quy trình review. |
| **Redaction** | `[REDACTED_SECRET]` | Không xuất giá trị gốc. | Dễ làm lộ sự tồn tại của field nếu không cần. |
| **Masking một phần** | `***-***-1234` | Nhận biết đối tượng trong một quy trình được phép. | Phần còn lại có thể nhận dạng được. |
| **Pseudonymization** | `actorRef=anon-...` | Liên kết sự kiện theo actor mà không giữ tên/email trong log. | Có thể tái nhận dạng qua mapping/bộ khóa và dữ liệu phụ. |
| **Aggregation** | `error_count=17` | Theo dõi xu hướng. | Mất chi tiết từng yêu cầu nhưng giảm dữ liệu nhạy cảm. |

**Không dùng SHA-256 trực tiếp cho email/số điện thoại rồi gọi là ẩn danh**. Những giá trị này có tập đoán được; attacker có thể hash dictionary và đối chiếu. Nếu cần mã liên kết ổn định, cân nhắc **HMAC với khóa bí mật quản lý riêng**, hoặc tokenization service được kiểm soát. Dù vậy, output vẫn có thể là dữ liệu cá nhân theo chính sách/pháp luật.

### Khi nào cần actor reference?

- **Metrics:** hầu như không cần actor; giữ labels cardinality thấp.
- **Application logs:** có thể chỉ cần traceId.
- **Security audit:** có thể cần actor/workload reference đáng tin để điều tra.
- **Giao dịch nhạy cảm:** thường cần audit record riêng và bằng chứng nghiệp vụ; không lưu full credential.

Không gộp mọi nhu cầu này bằng cách cho email/user ID vào tất cả logs.

## 11. Java: pseudonymous actor reference bằng HMAC

Ví dụ ứng dụng cần liên kết hoạt động theo actor trong audit hạn chế mà không ghi email/`subject` nguyên văn. HMAC tạo một giá trị không dễ suy đoán bằng dictionary khi khóa được bảo vệ.

```java
package com.example.mcp.observability;

import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ActorReferenceEncoder {

    private final byte[] keyBytes;
    private final String keyVersion;

    public ActorReferenceEncoder(
            byte[] keyBytes,
            String keyVersion) {

        if (keyBytes == null || keyBytes.length < 32
                || keyVersion == null || keyVersion.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid audit reference configuration");
        }

        this.keyBytes = keyBytes.clone();
        this.keyVersion = keyVersion;
    }

    public String encode(String trustedActorSubject) {
        if (trustedActorSubject == null
                || trustedActorSubject.isBlank()) {
            throw new SecurityException(
                    "Missing verified subject");
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(keyBytes, "HmacSHA256"));
            byte[] digest = mac.doFinal(
                    trustedActorSubject.getBytes(
                        StandardCharsets.UTF_8));

            // Ví dụ để minh họa; độ dài và format reference
            // phải được đánh giá theo nguy cơ va chạm/policy.
            return "v" + keyVersion + "-"
                    + HexFormat.of().formatHex(digest, 0, 16);
        } catch (Exception ex) {
            throw new IllegalStateException(
                    "Unable to compute audit reference");
        }
    }
}
```

**Giới hạn và yêu cầu production:**

1. `trustedActorSubject` phải đến từ **security context đã được xác thực**, không từ `tools/call.arguments.userId`.
2. Khóa HMAC phải lấy từ secret manager và có vòng đời riêng; **không hardcode trong source hoặc log**.
3. Phải có kế hoạch rotation và biết reference phiên bản cũ/mới có còn liên kết được không.
4. Cần domain separation/tenant scoping khi cùng `subject` ở nhiều hệ thống, chẳng hạn đưa service/issuer/tenant vào thông điệp HMAC theo quy tắc được duyệt.
5. 16 bytes digest cắt ngắn trong ví dụ là một lựa chọn minh họa; độ dài cần đáp ứng quy mô/collision risk.
6. Pseudonymization **không miễn các quy định dữ liệu cá nhân**; việc giữ mapping/dictionary hoặc nhiều thuộc tính đi kèm vẫn có thể tái nhận dạng.
7. Không dùng HMAC result làm **credential hay quyền truy cập**. Nó chỉ là reference cho telemetry.
8. Nếu mã hóa reference thất bại, **không fallback ghi raw actor**.

## 12. Regex scrubber là hàng rào dự phòng, không phải hợp đồng an toàn

Một filter có thể nhận ra chuỗi `Bearer ...`, email hoặc API key theo pattern. Nhưng regex không đủ làm tuyến phòng thủ duy nhất:

- Secret có thể là chuỗi ngẫu nhiên không có prefix rõ.
- Credential có thể nằm trong JSON nested, URL, headers, exception hoặc Base64.
- Email/phone có nhiều định dạng quốc tế và ký tự Unicode.
- Nội dung có thể bị chia giữa các dòng log/SSE chunks.
- Ghi log raw xảy ra **trước** khi filter trong collector xử lý.
- Một lộ lọt trong binary image, PDF hay stack dump không được regex text giải quyết.

### Thứ tự ưu tiên tốt hơn

1. **Không thu thập** dữ liệu không cần.
2. **Chọn field typed allowlist** ngay tại producer.
3. **Mask/pseudonymize** các field được phép nhưng vẫn nhạy cảm khi cần.
4. **Scrub theo pattern** làm lớp dự phòng tại encoder/collector.
5. **Quét dữ liệu đã lưu và kiểm soát truy cập/retention**.
6. **Kiểm thử hồi quy** khi thêm tool/provider/logging dependency.

Một lần scanner báo “không phát hiện secret” không chứng minh log không chứa PII.

## 13. Correlation: traceId, spanId, requestId và commandId

Một yêu cầu chat có thể bao gồm:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Host ChatClient
    participant M as Model backend
    participant C as MCP Client
    participant S as MCP Server
    participant D as Business service
    U->>H: Câu hỏi
    H->>M: Model request
    M-->>H: Tool call proposal
    H->>C: MCP call
    C->>S: tools/call
    S->>D: Authorized operation
    D-->>S: Result
    S-->>C: CallToolResult
    C-->>H: Safe result
    H->>M: Tool observation đã kiểm
    M-->>H: Final answer
    H-->>U: Phản hồi
```

Các định danh nên có mục đích riêng:

| ID | Phạm vi | Không nên nhầm với |
| --- | --- | --- |
| `traceId` | Một chuỗi xử lý xuyên components. | User ID, session token, idempotency key. |
| `spanId` | Một đoạn công việc trong trace. | JSON-RPC request ID. |
| JSON-RPC `id` | Ghép request/response trong kết nối giao thức. | Business command identity. |
| `Mcp-Session-Id` | Vòng đời MCP transport session khi áp dụng. | Credential, principal đã xác thực. |
| `actionIntentId`/idempotency key | Một ý định nghiệp vụ cần chống lặp. | Trace/span ID hoặc quyền ghi. |
| `tenantRef`/`actorRef` | Định danh audit có kiểm soát. | Raw tenant/user hoặc bearer credential. |

**Không dùng `traceId` làm authorization token.** Tracing context có thể được client truyền qua HTTP headers như `traceparent`; đây là metadata quan sát, không đáng tin để cấp quyền.

### Propagate trace context theo đúng transport

- **HTTP:** có thể dùng context propagation theo chuẩn W3C Trace Context nếu các components và instrumentations hỗ trợ; không tự sao chép token vào baggage.
- **STDIO:** không có HTTP headers mặc định; cần dùng cơ chế context/metadata phù hợp giao thức/SDK hoặc tạo correlation ở phía client/server rồi liên kết bằng reference an toàn. Không bịa rằng một biến `MDC.traceId` tự đi qua process boundary.
- **JSON-RPC:** request ID hữu ích để ghép messages trong một connection, nhưng không tự thay thế distributed trace khi có nhiều requests và downstream calls.
- **Async task:** nếu context propagation đứt, có thể chỉ có local trace/span; đó là hạn chế cần đo, không được ghép sai events theo thời gian gần nhau.

**Baggage có thể lan rộng đến nhiều downstream services.** Không đặt email, phone, raw tenant ID nhạy cảm hay access token vào baggage.

## 14. Spring Boot, Micrometer và OpenTelemetry: ba trách nhiệm

Một stack quan sát phổ biến gồm:

- **SLF4J + Logback**: application logging; backend/encoder quyết định format và sink.
- **Micrometer Observation/Tracing**: tạo và quản lý observation/span context, nếu ứng dụng được cấu hình instrumentation tương ứng.
- **OpenTelemetry/collector/tracing backend**: thu thập và lưu traces/metrics/logs qua pipeline tùy triển khai.

**Không tự mặc định Spring AI/MCP đã tạo các span tên cụ thể**. Danh sách observation convention, token usage instrumentation và metric names phụ thuộc Spring AI/Spring Boot/SDK/provider versions và configuration.

### Nên đo những điểm nào?

| Giai đoạn | Sự kiện/metric gợi ý | Phạm vi |
| --- | --- | --- |
| MCP connection | `mcp.client.connection.init` | Handshake/lifecycle. |
| MCP catalog retrieval | `mcp.client.catalog.fetch` | `tools/list`, schema refresh. |
| Tool dispatch | `mcp.client.tool.call` | Gửi request, chờ response. |
| MCP server execution | `mcp.server.tool.execute` | Validation, authorization, business latency. |
| Resource read | `mcp.server.resource.read` | Resource access timing. |
| Prompt retrieval | `mcp.server.prompt.get` | Prompt access timing. |
| Model request | `springai.model.call` | Model latency/tokens theo instrumentation. |
| Tool result → model | `host.tool.observation.map` | Mapping/filtering latency. |
| Final answer | `host.response.deliver` | Overall response latency. |

Các tên trên là **quy ước minh họa tự thiết kế**, không phải tên spans mặc định đảm bảo sẵn có của Spring AI.

### Phân biệt wall-clock và inner stages

Nếu ChatClient mất 2,5 giây còn MCP tool mất 70 ms, việc chỉ tối ưu tool không cải thiện tổng latency nhiều. Ngược lại, nếu `tools/list` được gọi lại mỗi lần chat và tốn 600 ms, cache catalog hoặc quản lý client lifecycle có thể giúp rõ rệt.

Structured logging và tracing cần cho phép tách:

```text
chat total latency
  = model planning
  + MCP/tool/network/wait
  + model synthesis
  + host orchestration overhead
```

Đây là mô hình phân tích đơn giản; khi các thao tác chạy đồng thời, tổng độ dài các spans có thể **lớn hơn wall-clock latency**. Không cộng tùy tiện mọi span durations để khẳng định thời gian người dùng chờ.

## 15. MDC trong Servlet và vấn đề context leak

SLF4J MDC thường dựa vào context gắn với thread. Trong Servlet synchronous flow, ta có thể bổ sung trace-related fields trong phạm vi request, nhưng phải **xóa sau khi kết thúc**.

### Ví dụ phạm vi MDC có cleanup

```java
package com.example.mcp.observability;

import org.slf4j.MDC;

public final class MdcScopeExample {

    public void logToolOperation(
            String safeTraceId,
            String approvedSourceId,
            Runnable operation) {

        // Caller đã xác minh cả hai giá trị là metadata an toàn.
        try (MDC.MDCCloseable trace =
                     MDC.putCloseable("traceId", safeTraceId);
             MDC.MDCCloseable source =
                     MDC.putCloseable("sourceId", approvedSourceId)) {

            operation.run();
        }
    }
}
```

`MDCCloseable` giúp khôi phục trạng thái bằng cách remove key ở cuối scope theo API MDC. Tuy nhiên, code trên **không đồng nghĩa nó tự lan sang mọi async callback** và nếu caller code đã dùng cùng MDC key trước đó, cần hiểu semantics khi đóng scope; nên quản lý trọn vẹn ngữ cảnh và tránh collision.

### Anti-pattern dùng singleton “current user”

```java
// SAI: singleton dùng chung giữa nhiều requests.
public class UnsafeLogContext {
    private String currentUserEmail;

    public void setCurrentUserEmail(String value) {
        this.currentUserEmail = value;
    }
}
```

Một request khác có thể ghi đè state này. **Không lưu user/tenant hiện tại trong singleton mutable**, không giữ raw PII trong MDC, và không dựa trên `ThreadLocal` ngoài lifecycle mà framework đảm bảo.

### MDC không phải nơi giữ credentials

Không đặt `Authorization`, refresh token, session cookie, API key hoặc nguyên request JSON vào MDC. MDC thường được encoder **tự thêm vào mọi log event** ở thread đó; dữ liệu đưa vào một lần có thể nhân bản trong hàng nghìn dòng.

## 16. WebFlux, Reactor và xử lý bất đồng bộ

Trong Reactor/WebFlux, một HTTP request có thể chuyển scheduler/thread. `MDC.put(...)` trên thread A **không đảm bảo** còn đúng trên thread B; tệ hơn, thread pool tái sử dụng có thể để lại context sai nếu code không dọn.

### Thiết kế đúng hơn

- Dùng **Reactor Context** hoặc context propagation được framework/tracing instrumentation hỗ trợ để vận chuyển metadata qua reactive chain.
- Xây typed `SafeTelemetryContext` có `traceId`/`sourceId` đã kiểm và truyền **tường minh** vào handler/service khi có thể.
- Instrument các đoạn async bằng span/observation phù hợp; không giả định `SecurityContextHolder` của Servlet được truyền sang Reactor.
- Không dùng `InheritableThreadLocal` như giải pháp chung cho thread pool.
- Viết test song song với hai tenants để xác nhận **không gán nhầm trace hoặc actor reference**.
- Đảm bảo cancellation/timeout làm sạch context và không ghi log sau khi request đã đổi owner.

### Pseudocode Reactor context

```text
onMcpRequest(request, verifiedTransportContext):
  safeContext = {
      traceId: currentTraceIdOrNew(),
      sourceId: resolveRegisteredMcpServer(),
      operation: normalizeMcpMethod(request.method)
  }

  return handleRequestWithContext(request, safeContext)
      .contextWrite(ctx -> ctx.put(SAFE_TELEMETRY_KEY, safeContext))
      .doOnError(error -> emitMappedSafeError(safeContext, error))
      .doFinally(signal -> finishSafeSpan(safeContext, signal))
```

Đây là **pseudocode**, không phải chữ ký sẵn của MCP Java SDK. Không gắn trực tiếp một `McpRequestContext` tùy phiên bản với Reactor Context nếu chưa xác minh khả năng tương thích. Đừng chuyển object `Authentication` hoặc raw token vào logging context chỉ để có mã actor.

### Đúng correlation không chỉ là “cùng traceId”

Nếu traceId được mô hình, user hoặc MCP tool result đưa vào prompt, nó **không phải trace context đáng tin**. Hãy lấy từ instrumentation hoặc trusted request boundary và validate nếu chấp nhận incoming propagation headers. Không trộn các request chỉ vì chúng có tên tool giống nhau hoặc gần nhau về thời gian.

## 17. STDIO: log không được phá kênh giao thức

Với MCP Server chạy STDIO, stdin/stdout thường được dùng để truyền JSON-RPC. Một câu `System.out.println("Started")` hoặc console appender viết log ra stdout có thể **làm hỏng framing**.

```text
STDIO đúng:
  stdin  = JSON-RPC request từ MCP Client
  stdout = JSON-RPC response/notification cho MCP Client
  stderr = diagnostic logs (theo chính sách an toàn)
```

Ví dụ lỗi:

```text
INFO  Orders MCP started!
{"jsonrpc":"2.0","id":1,"result":{...}}
```

Dòng log không phải JSON-RPC xuất hiện trên stdout có thể làm MCP Client báo parse error.

### Thiết kế cấu hình logging cho STDIO

- Gửi **application logs tới stderr** hoặc sink khác; chỉ MCP transport ghi stdout.
- Chuyển/tắt startup banner hoặc stdout appenders nếu cần.
- Không dùng `System.out.println` cho debugging trong handler.
- Không ghi nguyên MCP message qua `stderr`: giữ chính sách field allowlist.
- Với JSON logging ở stderr, mỗi log event nên là một object JSON hợp lệ, không trộn raw stack trace vào cùng dòng nếu collector yêu cầu JSON Lines.
- Kiểm quyền truy cập file/collector log và không phụ thuộc STDIO process sống lâu như ứng dụng HTTP.

**Tách stdout/stderr giải quyết framing, không giải quyết privacy.** Một secret ghi vào stderr vẫn là secret đã rò ra log.

### Kịch bản test

Khởi chạy MCP Server qua STDIO từ một test client/Inspector, tạo handshake và gọi tool; kiểm:

1. **stdout chỉ chứa MCP-framed messages** theo transport.
2. Log ở stderr/sink không chứa prompt, arguments, token hay entity thô.
3. Unicode JSON-RPC qua stdout không bị lỗi encoding khi log ở stderr nhiều.
4. Khi server startup thất bại, lỗi được ghi vào kênh chẩn đoán có kiểm soát, không chèn một banner tùy ý vào stdout.

## 18. Streamable HTTP, SSE và logging headers

Với Streamable HTTP, MCP Client có thể gửi HTTP requests tới `/mcp`; server trả JSON hoặc SSE theo yêu cầu phiên bản/giao thức.

Một log nên ghi **transport và HTTP status**, không ghi nguyên headers:

```json
{
  "event": "mcp.http.request.completed",
  "transport": "streamable_http",
  "httpMethod": "POST",
  "httpStatus": 200,
  "mcpMethod": "tools/call",
  "outcome": "SUCCESS",
  "durationMs": 83
}
```

Tránh:

```text
Authorization: Bearer <TOKEN>
Cookie: SESSION=<VALUE>
Mcp-Session-Id: <SESSION>
GET /mcp?access_token=<TOKEN>
Raw request/response body: {...}
```

Các chuỗi có dấu ngoặc là **placeholder**, không phải secrets thật.

### Các lưu ý về HTTP và SSE

- `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization` và token trên query string **không đưa vào log**.
- `Mcp-Session-Id` phục vụ lifecycle; nếu cần correlation, tạo **session reference không thể dùng làm credential**, không log ID nguyên.
- `traceparent`/`tracestate` cần có policy riêng; không coi chúng là danh tính đã xác thực.
- SSE `data:` có thể chứa MCP tool result và server-to-client messages; **không capture raw event stream** mặc định.
- Network chunk có thể chia đôi UTF-8 code point hoặc một field; scrub raw từng chunk **không đáng tin**.
- Nếu logging phải ghi tổng bytes/latency của stream, dùng counter/measurement, không buffer toàn bộ content chỉ để ghi log.
- `Content-Type`/`Accept` thường có thể ghi theo value allowlist, không ghi tất cả headers.

### Legacy HTTP+SSE

Hệ thống cũ có thể dùng GET `/sse` và POST message endpoint. Log cả hai chiều với **event types rõ**, nhưng đừng lấy URL message endpoint có session/query secrets làm text log. Bảo vệ audit/auth tương ứng trên cả stream GET và POST.

### Auth failures và lỗi 401/403

Với HTTP authorization, khi token thiếu/sai audience/hết hạn, log outcome `AUTHENTICATION_FAILED` hoặc `AUTHORIZATION_DENIED` theo lớp đã xác định. **Không log raw JWT** để “xem sao bị 401”; dùng verified issuer/resource references nếu thật sự cần, không tự decode untrusted token rồi lưu claims.

## 19. Logging tại MCP tool, resource và prompt

### 19.1. Tools

Các sự kiện hữu ích:

```text
mcp.tool.call.started
mcp.tool.call.completed
mcp.tool.call.denied
mcp.tool.call.failed
mcp.tool.call.timed_out
```

Trường nên có: canonical `sourceId`, `tool`, `traceId`, `durationMs`, `outcome`, `errorCode`, token/size counters nếu đã cho phép.

Trường không nên có: toàn bộ `arguments`, `content`, `structuredContent`, credentials và object nghiệp vụ đầy đủ.

### 19.2. Resources

`resources/read` có thể trả văn bản tài liệu, hình ảnh, tập tin hoặc data URI. Log:

```json
{
  "event": "mcp.resource.read.completed",
  "sourceId": "knowledge-prod",
  "resourceClass": "internal_policy",
  "mimeClass": "text",
  "outcome": "SUCCESS",
  "durationMs": 26
}
```

**Không ghi toàn bộ URI nếu URI có user ID, query token hoặc path nhạy cảm**. Thay vào đó, dùng **resource template ID/class** đã được registry chuẩn hóa. Một URI dạng `kb://customers/employee-42/...` có thể lộ danh tính dù chưa chứa text.

### 19.3. Prompts

`prompts/get` có thể trả messages chứa dữ liệu người dùng. Log prompt **tên từ allowlist** và trạng thái, không log arguments hoặc text:

```json
{
  "event": "mcp.prompt.get.completed",
  "sourceId": "knowledge-prod",
  "promptTemplate": "summarize_order",
  "outcome": "SUCCESS"
}
```

Đừng vì thấy field MCP tên `messages` mà tự coi nội dung không nhạy cảm.

### 19.4. Sampling

Nếu MCP Client hỗ trợ `sampling/createMessage`, MCP Server có thể đề nghị client gọi mô hình. Host có thể log metadata:

```json
{
  "event": "mcp.sampling.request.completed",
  "sourceId": "knowledge-prod",
  "outcome": "DENIED",
  "policyReason": "DATA_SCOPE_NOT_APPROVED",
  "durationMs": 4
}
```

Không ghi `sampling.messages`, `systemPrompt` hoặc `modelPreferences` raw. `policyReason` là mã nội bộ an toàn, không phải nguyên văn lời giải thích chứa dữ liệu cá nhân.

## 20. ChatClient và model provider: hạn chế capture prompts/completions

Một hệ thống dùng Spring AI có thể có observations/traces của model calls và tool callbacks. Tùy phiên bản, instrumentation có thể cung cấp tùy chọn thu thập **prompt, completion, input/output hoặc tool content**.

**Trước khi bật, phải đọc cấu hình thực tế và kiểm chính sách**:

- Model input có chứa user prompt và MCP tool results không?
- Provider có lưu dữ liệu theo hợp đồng xử lý dữ liệu nào?
- Trace exporter có gửi span attributes chứa nội dung sang một nơi khác không?
- Người có quyền xem logs/traces có được phép xem dữ liệu ấy không?
- Sampling của MCP Server có gửi context từ nguồn thứ ba không?
- ChatClient memory có đang ghi nội dung nhạy cảm sang storage/telemetry không?

### Đo token không cần ghi prompt

Ví dụ một model invocation event:

```json
{
  "event": "ai.model.call.completed",
  "modelTier": "approved-balanced",
  "outcome": "SUCCESS",
  "durationMs": 920,
  "inputTokens": 1250,
  "outputTokens": 210,
  "toolCallsRequested": 1
}
```

`modelTier` là nhãn do host cấu hình, không phải bắt buộc phải công bố chính xác deployment/provider nhạy cảm. `inputTokens`/`outputTokens` nên lấy từ usage metadata của provider/SDK **nếu có**; nếu không có thì bỏ trường hoặc ghi trạng thái `UNAVAILABLE`, không tự khẳng định bằng ước lượng như số đo chính xác.

**Token counts không chứa prompt nhưng vẫn có thể nhạy cảm ở quy mô hoạt động**, do đó vẫn cần quyền xem và retention.

### Chi phí nằm ở nhiều bước

Một lượt chat có thể:

1. Gọi model để chọn tool.
2. Gọi một hoặc nhiều MCP tools.
3. Gọi model lần nữa để tổng hợp câu trả lời.
4. Có thêm sampling model call do MCP Server đề nghị, nếu client/host cho phép.

Phải tính chi phí và latency của các lượt model thực sự, **không chỉ đếm một user message là một model call**.

## 21. Error logging an toàn: mã lỗi thay vì raw exception

Khi một MCP tool lỗi, framework có thể cung cấp:

- HTTP status/transport exception.
- JSON-RPC error code/message.
- `CallToolResult.isError=true` với text do server trả.
- Java exception từ business service.
- Model provider exception và retry wrapper.

Các trường này **không được gộp thành `error.getMessage()` rồi xuất công khai**.

### Bảng ánh xạ lỗi

| Lớp | Tín hiệu | Mã log an toàn |
| --- | --- | --- |
| Network/transport | Connect timeout/disconnect | `MCP_DISCONNECTED` hoặc `UPSTREAM_TIMEOUT` |
| Authentication | Invalid/expired token | `AUTHENTICATION_FAILED` |
| Authorization | Thiếu scope/object permission | `ACCESS_DENIED` |
| JSON-RPC | Invalid params/method | `INVALID_ARGUMENTS` |
| Tool business | Không tìm thấy đơn trong phạm vi | `BUSINESS_REJECTED` |
| Model provider | Rate limit/quota | `MODEL_RATE_LIMITED` |
| Data pipeline | Result sai schema/mime | `OUTPUT_CONTRACT_INVALID` |
| Timeout | Deadline expired | `DEADLINE_EXCEEDED` |

Đây là **mã ứng dụng tự định nghĩa**, không phải mã MCP/SLF4J chuẩn. Cần phân biệt:

- **Thông điệp trả cho người dùng:** không chứa stack trace, có thể yêu cầu thử lại hoặc nêu tình trạng chưa xác minh.
- **Application log:** mã lỗi, trace, source, timing, outcome.
- **Hồ sơ sự cố vận hành hạn chế:** có thể lưu stack trace đã scrub nếu đúng chính sách, không tự đưa raw payload vào mọi môi trường.

### Không log Throwable tùy tiện

```java
// KHÔNG AN TOÀN làm mặc định cho lỗi ngoại vi có raw payload:
LOG.error("Tool failed", exception);

// Thận trọng hơn: map sang code đã chuẩn hóa trước khi log:
LOG.atWarn()
        .addKeyValue("event", "mcp.tool.call.failed")
        .addKeyValue("errorCode", "OUTPUT_CONTRACT_INVALID")
        .addKeyValue("sourceId", safeSourceId)
        .log("MCP tool result rejected");
```

**Không phải mọi stack trace đều cấm lưu.** Với lỗi nội bộ đã được phân loại, có thể ghi chi tiết vào một sink riêng và kiểm soát quyền, nhưng exception message/cause chain phải được đánh giá rò secrets. Không tự tin rằng một regex đã loại hết credential.

## 22. Metrics: cardinality và quyền riêng tư

Metrics khác application logs: mỗi tổ hợp label là một time series. Nếu dùng `userId`, `orderId` hoặc `traceId` làm label, số series có thể tăng cực nhanh.

Không nên:

```text
mcp_tool_calls_total{
  tool="get_order_status",
  user_email="demo.user@example.invalid",
  order_id="ORD-1001",
  trace_id="4bf9..."
}
```

Nên:

```text
mcp_tool_calls_total{
  source="orders-prod",
  tool="get_order_status",
  outcome="SUCCESS"
}

mcp_tool_duration_seconds_bucket{
  source="orders-prod",
  tool="get_order_status",
  le="0.1"
}
```

Đây là **mẫu minh họa định dạng Prometheus**, không phải tên metric mặc định của Micrometer/Spring AI. Trong hệ thống thực, cần giới hạn số nguồn, tools, outcomes và cẩn trọng nếu tên tool động do bên ngoài công bố.

### Ưu tiên các metric nào?

| Metric | Ý nghĩa | Vì sao hữu ích |
| --- | --- | --- |
| Lượt gọi tool theo outcome | Thành công/lỗi/từ chối | Phát hiện sự cố, thay đổi tần suất. |
| Tool latency p50/p95/p99 | Phân bố thời gian | Tìm bottleneck và tail latency. |
| Catalog refresh duration | Thời gian `tools/list` | Phát hiện reconnect/schema churn. |
| Connection failures | Tỷ lệ lỗi transport | Phân biệt model với network. |
| Model input/output tokens | Khối lượng model usage | Kiểm soát chi phí. |
| Active tool calls / queue depth | Concurrency và pressure | Quản lý capacity/backpressure. |
| Timeout và cancellation counts | Deadline không đáp ứng | Tối ưu timeouts và retries. |
| Privacy-policy denials | Các yêu cầu không đủ quyền | Phát hiện cấu hình/bảo mật bất thường. |
| Log queue drops | Hệ thống mất telemetry do tải | Giữ nhận biết về chất lượng quan sát. |

**Một log event có thể chứa traceId để tra cứu; một metric label không nên chứa traceId.** Dùng exemplars/tracing integration được hỗ trợ nếu muốn liên kết histogram với trace mà không tăng cardinality tùy tiện.

## 23. Hiệu năng của logging: đừng tạo bottleneck mới

Logging quá nhiều có thể làm:

- Tăng CPU do serialize JSON/stack trace.
- Tăng allocation/GC khi copy raw input/output.
- Tăng I/O/disk và phí log ingestion.
- Tăng latency khi appender đồng bộ.
- Làm tăng contention trên global logger/queue.
- Gây nghẽn nếu collector hoặc network telemetry lỗi.
- Tạo high-cardinality indexes tốn tài nguyên.

### Nguyên tắc thiết kế theo hot path

1. **Giữ safe events nhỏ**: vài field typed, không raw body.
2. **Không serialize object chỉ để log khi level bị tắt**; kiểm level hoặc dùng lazy/fluent API phù hợp.
3. **Giới hạn độ dài mọi string** và số lượng attributes.
4. **Dùng async/batched exporter** khi phù hợp, nhưng chọn rõ chính sách backpressure/drop và giám sát số event bị mất.
5. **Không block giao dịch ghi để gửi debug telemetry đến server ngoài**.
6. **Không sampling mất audit bắt buộc**: audit nhạy cảm có hệ thống ghi bền riêng.
7. **Phân biệt log sampling và model sampling**: một là giảm số sự kiện telemetry, một là tính năng MCP yêu cầu model sinh nội dung.
8. **Giữ events lỗi quan trọng** có tần suất và retention phù hợp; không lưu raw data để “phòng khi cần”.

### Sampling logs và traces đúng cách

Với request thành công phổ biến, có thể lấy mẫu một tỷ lệ phù hợp nếu policy cho phép; với lỗi bất thường, giữ event summaries ở mức cao hơn. Nhưng:

- Không chỉ lưu trace cho `SUCCESS` và vô tình bỏ hết `ERROR`.
- Không gọi `sample=10%` là bảo đảm mọi sự cố được quan sát.
- Security audit của hành động ghi không được phụ thuộc sampling debug logs.
- Nếu sampling decision theo trace, cần đồng bộ chính sách và hiểu có thể có spans mồ côi.
- Dù lấy mẫu, không bao giờ cho phép raw PII lọt vào 10% đã lưu.

### Latency khi exporter lỗi

Lựa chọn vận hành tùy hệ thống:

- **Best-effort diagnostics:** có thể drop log phụ nếu queue đầy, nhưng phát metric/alert cho drops khi khả thi.
- **Critical audit:** phải có đường ghi bền đáng tin, kiểm soát backpressure/fail-closed hoặc cơ chế bù theo yêu cầu nghiệp vụ.
- **Tool response:** không tự gửi lại thao tác ghi khi telemetry sink timeout; tách logging failure khỏi business effect.

Một exporter chậm **không nên gây retry side effects** hoặc thay đổi trạng thái giao dịch một cách khó đoán.

## 24. Retention, quyền truy cập và vòng đời dữ liệu

Ngay cả log đã che vẫn có thể tiết lộ hành vi/ngữ cảnh hệ thống. Chính sách cần xác định:

- Ai được đọc log, trace, metric và audit.
- Môi trường nào được bật DEBUG và trong bao lâu.
- Log lưu ở khu vực xử lý dữ liệu nào; các chuyển vùng/đối tác có được phép không.
- Khi nào dữ liệu được xóa và có bản sao backup không.
- Ai được export, chia sẻ URL dashboard hoặc screenshot.
- Cách kiểm audit truy cập telemetry đối với hệ thống nhạy cảm.
- Có cơ chế sửa dữ liệu đã log sai, xóa/thu hồi credentials và thực hiện nghĩa vụ pháp lý không.
- Logs từ dev/test có dùng dữ liệu **giả/anonymized** hay đang sao chép production.

### Mức log và retention gợi ý theo mục đích

| Loại | Ví dụ | Cách quản lý |
| --- | --- | --- |
| `DEBUG`/`TRACE` | Chi tiết logic và timings | Chỉ khi cần, thời hạn ngắn, không raw prompts. |
| `INFO` | Sự kiện công cụ/cấu hình/lifecycle | JSON allowlist và retention vận hành. |
| `WARN`/`ERROR` | Lỗi được chuẩn hóa | Trường an toàn, trace reference; hạn chế exception payload. |
| **Audit** | Ai phê duyệt hủy đơn, effect commit | Retention riêng theo chính sách nghiệp vụ, quyền xem hẹp. |
| **Metrics** | Counters, histograms | No PII labels, cardinality budget. |
| **Traces** | Span topology và timings | Không capture nhạy cảm, sampling và retention thích hợp. |

Không áp một hạn lưu mặc định cho mọi tổ chức, nhất là khi có nghĩa vụ pháp lý đối với tài liệu/audit. Bài học chỉ yêu cầu **chọn và ghi rõ chính sách**, không bịa thời hạn cố định.

## 25. Kiểm thử log an toàn với Java

Đừng chỉ đọc một dòng console và kết luận “không thấy token”. Tạo các test cụ thể cho **safe event factory**, serialization và toàn bộ pipeline.

### 25.1. Unit test của factory

```java
package com.example.mcp.observability;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import org.junit.jupiter.api.Test;

class SafeLogEventFactoryTest {

    private final SafeLogEventFactory factory =
            new SafeLogEventFactory(
                Set.of("orders-prod"),
                Set.of("get_order_status"));

    @Test
    void permitsRegisteredToolAndSafeMetadata() {
        SafeToolLogEvent event = factory.completed(
                "trace-123",
                "orders-prod",
                "get_order_status",
                SafeToolLogEvent.Transport.STREAMABLE_HTTP,
                SafeToolLogEvent.Outcome.SUCCESS,
                48L,
                SafeToolLogEvent.ErrorCode.NONE);

        assertEquals("orders-prod", event.sourceId());
        assertEquals("get_order_status", event.toolName());
        assertEquals(48L, event.durationMs());
    }

    @Test
    void rejectsUnknownSource() {
        assertThrows(IllegalArgumentException.class, () ->
                factory.completed(
                    "trace-123", "unknown-server",
                    "get_order_status",
                    SafeToolLogEvent.Transport.STREAMABLE_HTTP,
                    SafeToolLogEvent.Outcome.SUCCESS,
                    1L,
                    SafeToolLogEvent.ErrorCode.NONE));
    }

    @Test
    void rejectsInjectedTraceReference() {
        assertThrows(IllegalArgumentException.class, () ->
                factory.completed(
                    "trace-1\nAuthorization: Bearer fake",
                    "orders-prod", "get_order_status",
                    SafeToolLogEvent.Transport.STDIO,
                    SafeToolLogEvent.Outcome.DENIED,
                    1L,
                    SafeToolLogEvent.ErrorCode.ACCESS_DENIED));
    }
}
```

Lưu ý: test này kiểm domain factory, **không chứng minh encoder/collector không ghi raw secrets từ một logger khác**. Cần thêm test integration.

### 25.2. Kiểm JSON output thật của logging backend

Có thể dùng **in-memory appender** hoặc một test sink do ứng dụng tạo, tùy Logback/encoder đang dùng. Mục đích test:

```text
Given logger đã cấu hình output JSON
And một MCP tool call có raw arguments chứa token giả
When safe event được phát
Then captured log là JSON hợp lệ
And event/source/tool/outcome/durationMs đúng schema
And không có raw token, email, phone, prompt hoặc tool result
And integer fields vẫn là integer, không bị serialize thành text
```

Không nên chỉ test rằng `SafeEventLogger.completed(...)` không ném exception. Test phải **đọc output thực tế của appender** đang triển khai, vì encoder có thể tự đính kèm MDC, exception, caller data hoặc fields ngoài allowlist.

### 25.3. Negative test với dữ liệu cố tình nhạy cảm

Dùng **giá trị giả** có nhãn dễ nhận biết:

```json
{
  "arguments": {
    "orderId": "ORD-1001",
    "customerEmail": "synthetic.user@example.invalid",
    "apiKey": "FAKE-SECRET-DO-NOT-LOG"
  },
  "result": {
    "content": [
      {"type":"text","text":"Số liên lạc giả: +84 900 000 123"}
    ],
    "structuredContent": {
      "internalNote": "FAKE-SECRET-DO-NOT-LOG"
    }
  }
}
```

Kiểm logs **không chứa** các chuỗi `FAKE-SECRET-DO-NOT-LOG`, `synthetic.user@example.invalid` và số điện thoại giả, kể cả khi tool bị lỗi. Với text nhạy cảm được chia across chunks, test encoder/collector không ghi các phần raw dưới dạng event messages.

Không dùng dữ liệu thật để chứng minh redaction hoạt động.

## 26. Ma trận kiểm thử MCP observability và privacy

| Nhóm | Ca kiểm thử | Tiêu chí PASS |
| --- | --- | --- |
| **Structured schema** | Event thành công có timestamp/source/tool/outcome. | JSON parse được, đúng kiểu, schemaVersion rõ. |
| **Allowlist** | Tool thêm field mới `secretToken` trong result. | Log schema không tự xuất thêm field. |
| **PII** | User prompt chứa email, phone, address. | Không xuất trong logs/traces mặc định. |
| **Tool arguments** | Input có text dài và credential giả. | Chỉ ghi metadata như type/size đã được duyệt. |
| **Tool structured result** | `structuredContent` chứa PII. | Không log object gốc hoặc field PII. |
| **Resource read** | URI chứa userId/query token. | Log resourceClass/template ID, không raw URI. |
| **Prompt get** | Prompt messages chứa secret giả. | Không capture text/arguments raw. |
| **MCP sampling** | Server gửi `sampling/createMessage` chứa PII. | Chỉ log trạng thái/nguồn/quota an toàn. |
| **HTTP auth** | Header bearer token giả. | Không có token trong access/error logs. |
| **MCP session** | `Mcp-Session-Id` giả. | Không log raw session ID; không dùng làm identity. |
| **Transport errors** | HTTP 401/403/415, disconnect. | Map sang error code an toàn. |
| **Tool errors** | `isError=true` với stack trace nội bộ. | Không lộ raw exception text. |
| **JSON-RPC errors** | Invalid params/method. | Ghi method/code phù hợp, không body nguyên. |
| **STDIO** | Java banner/log được viết vào stdout. | Bị test phát hiện; stdout chỉ có giao thức MCP. |
| **STDIO stderr** | Diagnostic event chứa Unicode. | UTF-8 đúng, không lộ secrets. |
| **HTTP SSE** | Response chia nhiều chunks. | Không ghi raw SSE `data`. |
| **MDC cleanup** | Hai requests tuần tự trên cùng thread. | Trace/source request A không rò sang B. |
| **Async context** | Thread pool, Reactor scheduler switch. | Correlation đúng hoặc event thiếu ID có kiểm soát, không nhầm user. |
| **Multi-server** | Cả hai server có tool `search`. | Phân biệt bằng sourceId + remoteName, không đổi quyền. |
| **Tenant isolation** | User A/B cùng kết nối một client pool. | Không gắn sai actor/tenant reference. |
| **Metric cardinality** | 10.000 orderIds khác nhau. | Không tạo 10.000 time series theo orderId. |
| **Trace sampling** | Lấy mẫu thành công/lỗi. | Policy rõ, error coverage hợp lý, không raw payload. |
| **Log queue** | Collector bị chậm/đứt. | Ứng dụng có backpressure policy/đo drops; không dump raw. |
| **Retention** | Hết vòng đời debug logs. | Xóa/rotate theo policy, audit riêng. |
| **Incident** | Phát hiện token giả đã lọt collector. | Có quy trình khoanh vùng, revoke và hồi quy. |
| **ChatClient** | Model response chứa tool observation. | Logging không tự capture full prompt/tool result. |

### Phân lớp kiểm thử

- **Unit:** kiểm enum/field allowlist, HMAC reference, formatter, validation, size bounds.
- **Spring/Logback integration:** cấu hình encoder, MDC, filters, appenders và actual output.
- **MCP transport integration:** STDIO stdout/stderr, HTTP headers/SSE, JSON-RPC error paths.
- **ChatClient/model integration:** capture đúng metadata, không capture model input/output ngoài chính sách.
- **Concurrency tests:** nhiều users/tenants, threads, reactive schedulers và session reuse.
- **Performance tests:** thời gian và CPU logging, queue saturation, cardinality/ingest rates.
- **Operational tests:** dashboard queries, alerts, retention, access control và giả lập leak.

**Không dùng logs làm bằng chứng duy nhất một tool đã thực thi đúng một lần.** Với tool ghi, kiểm DB/business audit/idempotency receipt để xác minh hiệu ứng thực tế.

## 27. Điều tra sự cố khi log đã làm lộ bí mật

Một điểm sai sót có thể là log HTTP headers trước khi filter, hoặc một thư viện tự capture toàn bộ LLM prompt. Khi nghi ngờ rò rỉ:

1. **Chặn nguồn phát:** tắt cấu hình raw capture, đổi logger level hoặc vô hiệu hóa instrumentation gây rò theo quy trình vận hành.
2. **Xác định phạm vi:** service, môi trường, time window, collectors, viewers, exports/backups; tránh sao chép thêm raw secrets vào ticket.
3. **Thu hồi/rotate credential:** nếu bearer token, API key, private key có khả năng đã lộ.
4. **Áp quyền hạn chế lên log đã lưu** và đánh giá xóa/redact theo hệ thống và nghĩa vụ lưu giữ.
5. **Đánh giá thông báo và tuân thủ** theo chính sách/luật áp dụng nếu có dữ liệu cá nhân.
6. **Sửa tại nguồn:** thay raw serialization bằng event allowlist, kiểm toàn bộ logging pipeline.
7. **Viết regression test:** sự cố tương tự không còn xuất hiện trong logs, traces, model capture hoặc error response.
8. **Theo dõi sau sửa:** phát hiện logger khác hoặc dependency update tái tạo leak.

Không xem một credential an toàn trở lại chỉ vì đã xóa dòng log hiển thị; các bản sao collector/backup có thể vẫn còn. **Rotation/revocation** thường cần thiết khi credential thật bị lộ.

### Một báo cáo sự cố an toàn

```json
{
  "event": "security.telemetry.leak.detected",
  "sourceService": "orders-mcp-server",
  "detectedBy": "synthetic-secret-scanner",
  "dataClass": "CREDENTIAL",
  "affectedLogWindow": "bounded-internal-reference",
  "responseStatus": "CONTAINMENT_STARTED",
  "incidentRef": "SEC-2026-TEST-01"
}
```

Các trường và mã đều **giả lập**. Không cho vào incident summary bản sao credential đã lộ.

## 28. Bài tập thực hành: quan sát hai MCP Servers mà không ghi dữ liệu khách hàng

Bạn có ứng dụng Spring Boot dùng `ChatClient`, kết nối:

- `orders-prod`: `get_order_status(orderId)` và `cancel_order(orderId, idempotencyKey)`.
- `knowledge-prod`: `resources/read` chính sách giao hàng, `prompts/get` mẫu hỗ trợ.
- Model backend được host cấu hình và một pipeline logs/traces/metrics tập trung.

Yêu cầu hoạt động:

- Có thể xác định request chat nào gây ra lỗi timeout tại `orders-prod`.
- Có thể thống kê latency p95 của `get_order_status` và thời gian gọi model.
- Có thể điều tra khi `cancel_order` bị từ chối vì thiếu quyền, **không ghi raw token hoặc trạng thái đơn hàng riêng tư**.
- Không log user prompt/tool result/resource text/`structuredContent` nguyên bản.
- Nếu chạy MCP Server bằng STDIO, stdout chỉ có JSON-RPC messages.
- Với HTTP, `Authorization`, `Cookie` và `Mcp-Session-Id` không xuất nguyên vào access logs.
- Giữ audit của thao tác hủy đơn riêng với debug log.

### Các nhiệm vụ

1. Vẽ luồng host → MCP Client → MCP Server → service → model, đánh dấu vị trí phát safe log event.
2. Định nghĩa **JSON log schema** với `timestamp`, `service`, `event`, `traceId`, `sourceId`, `tool`, `outcome`, `durationMs` và error code tùy chọn.
3. Viết Java `SafeToolLogEvent` và event factory; không cho phép bất kỳ field raw body/headers/credentials trong record.
4. Cấu hình một encoder JSON thật theo logging stack của bản Spring Boot đang dùng; kiểm output với một in-memory test appender.
5. Đề xuất phương án mapping principal đã xác thực sang `actorRef` bằng HMAC hoặc tokenization service cho security audit; giải thích vì sao raw SHA-256 email không đủ.
6. Viết kịch bản kiểm hai requests đa tenant chạy song song và scheduler switch; bảo đảm MDC/context không lẫn.
7. Với STDIO, xác minh banner/log không đi stdout; với HTTP, xác minh không có header/token raw.
8. Bổ sung metrics counters và histogram theo `sourceId + tool + outcome`; không dùng userId/orderId làm labels.
9. Kiểm tool result có `content[].text` và `structuredContent` chứa một secret giả; chứng minh secrets không vào logs hoặc trace attributes.
10. Giả lập collector chậm và xác định chiến lược log queue backpressure/drop cùng metric cảnh báo.
11. Tạo test cho `isError=true` và JSON-RPC error, chứng minh lỗi được map sang mã an toàn mà không log `Throwable.getMessage()` raw.
12. Viết quy trình incident response nếu một access token thử nghiệm đã bị xuất ra file/collector.

### Tiêu chí đạt

- Log có cấu trúc, parse/aggregate được và có correlation xuyên components khi hệ thống hỗ trợ.
- **Không có raw prompt, token, tool arguments/results hoặc PII** ở logging pipeline ngoài phạm vi được duyệt.
- Context trace/source không rò giữa requests/tenants.
- Có metric latency và tỷ lệ lỗi với cardinality kiểm soát.
- STDIO stdout không bị nhiễu; HTTP/SSE không dump payload.
- Logging/audit/metrics có vòng đời và quyền truy cập phù hợp.
- Lỗi collector không làm sinh lại thao tác ghi.
- Có unit/integration/performance tests và phương án ứng phó rò dữ liệu.

## 29. Tổng kết

**Structured logging an toàn trong Spring AI/MCP không phải “ghi mọi thứ thành JSON”, mà là tạo các sự kiện có schema ổn định từ một tập metadata được phép và được giới hạn.** Dùng `traceId`, `spanId`, `sourceId`, `mcpMethod`, `tool`, `outcome`, `durationMs` để điều tra lỗi và tối ưu hiệu năng, nhưng **không đưa raw prompt, messages, tool arguments, `content`, `structuredContent`, credentials hoặc resource text** vào logs/traces chỉ vì chúng có sẵn.

Hãy ưu tiên **không thu thập** trước khi masking/redaction; nếu cần liên kết actor, sử dụng reference có kiểm soát và không coi pseudonymization là ẩn danh tuyệt đối. Bảo vệ ranh giới **STDIO stdout**, HTTP/SSE, Servlet MDC và reactive/async context; giữ metrics labels ít cardinality, tách audit khỏi debug và đo tác động logging lên latency/capacity. Cuối cùng, xác minh output thật của encoder/collector và có quy trình containment/rotation khi dữ liệu nhạy cảm bị lộ.
