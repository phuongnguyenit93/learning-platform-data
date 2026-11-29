# Chẩn đoán sai endpoint, capability, cấu hình STDIO và quyền truy cập

Trong chương **Triển khai, vận hành và nâng cấp** thuộc module **SPRING_AI_MCP**, bài này trình bày quy trình tìm nguyên nhân khi **Spring AI MCP Client/Server** không kết nối được, kết nối được nhưng không thấy công cụ, công cụ không gọi được hoặc bị từ chối quyền. Trong hệ thống dùng **Model Context Protocol (MCP)**, `ChatClient` có thể lấy **tools, resources và prompts** qua MCP Client với transport `STDIO`, Streamable HTTP hay một transport/giao thức khác theo phiên bản. Lỗi có thể nằm ở **endpoint**, **capability/registration**, **process STDIO** hoặc **authentication/authorization** — bốn nguồn có triệu chứng tương tự nhưng cách sửa rất khác.

Bài dùng hệ thống minh họa: `orders-mcp` công bố `lookup_order` và `cancel_order`, còn `knowledge-mcp` công bố resource `kb://policy/cancellation` và prompt `summarize_policy`. Host Spring AI có `ChatClient` kết nối hai server, dùng tool callbacks để truy vấn/đề xuất hành động. Khi `orders-mcp` không hoạt động, kỹ sư cần biết lỗi xảy ra trước transport, trong negotiation, lúc khám phá tools, trong quá trình thực thi, hay tại backend, **không tự bật quyền quản trị hoặc retry thao tác có side effect**.

> **Lưu ý phiên bản (28/11/2026):** Spring AI Reference 2.1 có cả MCP **legacy** (initialize handshake; có thể dùng stateful Streamable HTTP session) và MCP **2026-07-28 modern** (stateless, không `initialize`, khám phá bằng `server/discover`). Kết nối modern có thể được chọn bằng `protocol: MODERN` trong cấu hình client tương thích, và yêu cầu MCP Java SDK dòng 2.2.0 trở lên theo tài liệu Spring AI 2.1. Không được lấy ví dụ wire protocol của một phiên bản rồi gửi cho phiên bản khác. Các đoạn YAML/Java/Shell sau là mẫu có chú giải, cần kiểm dependency, config binding, endpoint thật và quyền trước khi dùng production. Nội dung được viết tại STEP 4; vòng Content QA chuyên môn thuộc STEP 6.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ luồng `ChatClient → ToolCallbackProvider → MCP Client → transport → MCP Server → backend`, định vị tầng lỗi.
2. Phân biệt DNS/TCP/TLS failure, HTTP `404/405/406/415`, HTTP `401/403`, JSON-RPC `error`, và `CallToolResult.isError=true`.
3. Xác minh `url`, `endpoint`, ingress rewrite, path prefix và protocol family; phát hiện `/mcp/mcp` khi đổi legacy sang modern.
4. Biết tại sao legacy `initialize` không dùng với modern `server/discover` và ngược lại.
5. Phân biệt protocol capability, danh mục `tools/list`/`resources/list`/`prompts/list` và các tool callbacks thực tế tại host.
6. Chẩn đoán Spring AI annotation scanning, sync/async mismatch, converter, client toolcallback/filter/prefix.
7. Cấu hình `STDIO command/args/env` đúng, kiểm executable, working directory, container user, stderr/stdout và process lifecycle.
8. Nhận diện lỗi Windows `npx.cmd` cần wrapper `cmd.exe /c` khi launcher là Java `ProcessBuilder`.
9. Xác thực đúng JWT issuer/audience/scopes, quyền theo tenant/đối tượng và phân biệt MCP session với user identity.
10. Chạy probe/read-only integration test theo đúng transport mà không làm lộ token, làm hỏng session hoặc tạo side effect.
11. Lập test matrix và runbook an toàn cho rollback/reconnect/upgrade.
12. Đưa ra kết luận dựa trên **bằng chứng tại đúng tầng**, không suy đoán từ một dòng log.

## 2. Bốn họ lỗi cần tách ngay từ đầu

| Họ lỗi | Triệu chứng ban đầu | Câu hỏi chẩn đoán | Không nên làm |
|---|---|---|---|
| **Endpoint/transport** | 404, connect refused, TLS error, 405 | Client gửi request tới **đâu**, đúng method/transport chưa? | Tăng timeout vô hạn hoặc đổi port đoán mò |
| **Capability/contract** | Method not found, tools list trống, tool alias biến mất | Server có công bố, đăng ký và host có expose tính năng không? | Bật toàn bộ capability không kiểm quyền |
| **STDIO/process** | Spawn error, EOF, timeout initialize, JSON parse error | Process có chạy, stdout có sạch, runtime/env đúng không? | Trộn stderr vào stdout hoặc spawn lặp |
| **Authentication/authorization** | 401, 403, domain ACCESS_DENIED | Token đúng resource, role/scope/tenant/object đủ không? | Dùng token admin hoặc `isAdmin=true` để bypass |

**Không dùng một nhánh `catch(Exception)` chung rồi kết luận “MCP server unavailable”.** Hãy ghi thêm `connectionName`, `protocolFamily`, `transport`, `stage`, `errorKind` và correlation ID đã che thông tin nhạy cảm.

### 2.1. Bản đồ dữ liệu và lỗi

```mermaid
flowchart LR
    U[Người dùng] --> H[Spring AI Host]
    H --> CC[ChatClient / model]
    CC --> CB[ToolCallbackProvider]
    CB --> MC[MCP Client]
    MC --> T{Transport}
    T -->|HTTP| G[DNS TLS Proxy Gateway]
    T -->|STDIO| P[Child process]
    G --> MS[MCP HTTP Server]
    P --> R[Registry]
    MS --> A[AuthN/AuthZ]
    A --> R
    R --> HR[Tool Resource Prompt Handler]
    HR --> B[Downstream API DB]
    T -.-> E1[Endpoint / process errors]
    R -.-> E2[Capabilities / registrations]
    A -.-> E3[401/403 / policy denial]
    B -.-> E4[Business / dependency errors]
```

### 2.2. Bằng chứng cần có

| Vị trí | Chứng cứ tốt | Không đủ chứng minh |
|---|---|---|
| Host | ToolCallback names, model ToolCall, invocation count | Chỉ câu trả lời của ChatClient |
| Client | Effective URL/transport/protocol version, list result | Server config khai có tool |
| HTTP ingress | Route, method, headers đã che token, trace/status | `GET /` trả 200 |
| STDIO | PID, exit code, stderr, stdout protocol frames | Process in ra `Started` |
| MCP protocol | Legacy initialize hoặc modern discover result, methods | Port TCP mở |
| Registry | Tools/resources/prompts list và schema | Capability flag được bật |
| Security | JWT validation và policy decision | Có chuỗi bearer trong config |
| Backend | Authorized result, mutation count/operation state | HTTP 200 đơn thuần |

## 3. Legacy và modern: đầu tiên phải biết mình đang nói giao thức nào

Một URL `/mcp` và một JAR Spring AI **không đủ** để suy ra protocol revision. Theo Spring AI 2.1, hai đường đang cùng tồn tại:

| Đặc điểm | Legacy MCP | MCP 2026-07-28 modern |
|---|---|---|
| Khởi tạo | `initialize`, tiếp đó `notifications/initialized` theo contract | **Không initialize** |
| Khám phá | Server capabilities từ handshake, sau đó các `*/list` | `server/discover` và list methods |
| Session | Legacy Streamable HTTP có thể có `Mcp-Session-Id` | Stateless, không legacy session |
| HTTP | Streamable HTTP POST và một số hành vi GET/stream theo version | POST-only, JSON hoặc stream ngắn hạn |
| Client context | Legacy session/exchange | Version/capabilities trong mỗi request `_meta` |
| Optional input | Legacy sampling/elicitation mechanisms theo version | Multi-round-trip `InputRequiredResult` và `requestState` |
| Updates | Legacy change notifications | `subscriptions/listen` khi được hỗ trợ |
| Spring AI client config | `protocol` mặc định thường là `LEGACY` | `protocol: MODERN` khi kết nối hỗ trợ |
| SDK | Dependency phù hợp với legacy revision | MCP Java SDK 2.2.0+ theo Spring AI 2.1 |

**Nếu server modern và client legacy:** thử gửi `initialize` lại nhiều lần không giải quyết được. **Nếu server legacy và client modern:** `server/discover` có thể không tồn tại. Các lỗi đó là **incompatibility**, không phải do thiếu quyền hay thiếu công cụ.

### 3.1. Kiểm định version trước khi sửa

Ghi các trường vào ticket chẩn đoán:

```text
Spring Boot version:          <locked>
Spring AI BOM/version:        <locked>
MCP Java SDK version:         <locked>
Client protocol family:      LEGACY | MODERN
Server protocol family:      LEGACY | MODERN
Transport:                   STDIO | SSE | STREAMABLE | STATELESS
Client connection alias:     orders-http
Expected endpoint:           https://orders-mcp.example.internal/mcp
Effective endpoint:          <observed, scrubbed>
Observed method:             initialize | server/discover | tools/list
Observed status/error:       <normalized>
```

Đây là **mẫu vận hành** do ứng dụng đặt ra, không phải một Spring AI API. Với modern STDIO, vẫn phải dùng SDK/client tương thích; với legacy SSE, không dùng cấu hình Streamable HTTP `endpoint` như thể chúng giống hệt.

### 3.2. Capability không có nghĩa quyền

Legacy server nói có `tools` chỉ cho biết nó hỗ trợ cơ chế tools; người dùng vẫn có thể bị chặn `tools/call`. Modern `server/discover` có thể nêu capability nhưng không làm access token tự có scope. **Authentication, capability discovery, tool registration và per-object authorization là bốn phép kiểm độc lập.**

## 4. Endpoint: chẩn đoán URL, path, method, proxy và HTTP status

### 4.1. Ma trận HTTP responses

| Dấu hiệu | Nghi ngờ | Kiểm tiếp |
|---|---|---|
| DNS NXDOMAIN | Sai hostname/Kubernetes namespace | DNS/service discovery |
| Connection refused | Port sai, listener chưa mở | Pod readiness, targetPort, firewall |
| TLS hostname mismatch | Certificate/SNI/trust chain | Endpoint identity; **không tắt TLS verify** |
| `404` | Route không tồn tại **hoặc** legacy session bị mất theo contract | Effective URL, session, ingress rewrite |
| `405` | Method sai, ví dụ GET tới modern POST-only | Dùng POST theo đúng giao thức |
| `406` | `Accept` không hợp lệ | JSON/SSE response negotiation |
| `415` | `Content-Type` sai | JSON body và content type phù hợp |
| `400` | Sai request/header/protocol | Server ingress logs/JSON-RPC body |
| `401` | Token không có/không hợp lệ | `WWW-Authenticate`, exp/iss/aud |
| `403` | Không đủ scope/role/tenant, Origin policy | Audit điểm từ chối |
| `429` | Rate limit | Quota và `Retry-After` |
| `502/503/504` | Reverse proxy/upstream | Critical path, backend health |
| `200` + JSON-RPC `error` | RPC xử lý được nhưng trả lỗi protocol | `error.code` và method |
| `200` + result `isError=true` | Tool execution failure | Domain code, business outcome |

Một `404` khi mở `GET /mcp` trong browser **không chứng minh `POST /mcp` sai**. Ngược lại, `/actuator/health` trả 200 chỉ nói health endpoint còn hoạt động; không chứng minh MCP `tools/list` hoặc `tools/call` đã sẵn sàng.

### 4.2. Spring AI Streamable HTTP client — base URL và endpoint

Ví dụ connection legacy với server ở `https://orders-mcp.example.internal/mcp`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
```

Các property trên thuộc Spring AI MCP Client Starter tài liệu hóa ở dòng 2.1. `url` là base URL, `endpoint` là suffix mặc định thường `/mcp`; ingress/prefix có thể làm endpoint thật khác. Trước khi đổi config, lấy request target được SDK tạo **thực tế**.

### 4.3. Lỗi nổi bật sau nâng cấp: `/mcp/mcp`

Một cấu hình legacy trước đó có thể dùng:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal/mcp
```

Trong một số legacy JDK transport, endpoint được **resolve against URL**, nên cách viết này có thể hoạt động. Đổi sang modern và giữ URL cũ:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal/mcp
              protocol: MODERN
              # endpoint mặc định: /mcp
```

Modern **append** `endpoint` vào base URL: effective path có thể thành `/mcp/mcp`. Kết quả thường là 404, dù server modern hoạt động bình thường ở `/mcp`.

**Sửa modern khi endpoint thật ở /mcp:**

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
```

Nếu reverse proxy route là `/api/mcp`, modern có thể dùng base `https://host/api` và endpoint `/mcp`. Không tự tin ghép URL bằng string, hãy test đúng SDK và xem log effective target đã che secrets.

### 4.4. Server-side Spring AI config phải tương ứng transport

Ví dụ legacy Streamable HTTP server WebMVC/WebFlux:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        type: SYNC
        protocol: STREAMABLE
```

Ví dụ server modern:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        type: SYNC
        protocol: MODERN
        modern:
          mcp-endpoint: /mcp
```

Cần starter server HTTP tương ứng (WebMVC/WebFlux) và SDK có hỗ trợ; `spring.ai.mcp.server.modern.mcp-endpoint` là cấu hình **HTTP**, không dùng cho STDIO. Một app Spring MVC không mặc nhiên biến thành WebFlux chỉ vì thêm dependency khác.

### 4.5. Probe HTTP đúng ý nghĩa

Với legacy MCP Server hỗ trợ protocol version thử nghiệm `2025-11-25`, có thể kiểm route/handshake bằng:

```bash
# Chỉ chạy trên môi trường TEST được phép, dùng token thử nghiệm.
# Không bật --trace hoặc in Authorization header ra log.
curl --silent --show-error --include \
  --request POST "$MCP_BASE_URL/mcp" \
  --header "Authorization: Bearer $MCP_ACCESS_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json, text/event-stream" \
  --data '{
    "jsonrpc": "2.0",
    "id": 101,
    "method": "initialize",
    "params": {
      "protocolVersion": "2025-11-25",
      "capabilities": {},
      "clientInfo": {
        "name": "mcp-ops-probe",
        "version": "1.0"
      }
    }
  }'
```

Đây là **probe legacy**; không dùng nguyên mẫu với modern. Server stateful legacy có thể cấp session ID và yêu cầu tiếp tục lifecycle bằng `notifications/initialized`; một request `curl` riêng lẻ chưa đủ để xác minh toàn session. Version trong payload phải thuộc danh sách server hỗ trợ thực.

**Modern:** dùng client test/SDK đúng revision để gọi `server/discover` cùng `_meta` hợp lệ; không gửi `initialize`. Modern là POST-only và không có `Mcp-Session-Id` theo kiểu legacy. Không tự bịa request schema hiện đại nếu chưa khóa SDK.

```text
Probe modern:
  1. Xác định URL effective và protocol=MODERN
  2. Dùng MCP client/inspector tương thích phiên bản 2026-07-28
  3. Gọi server/discover -> capabilities
  4. Khám phá tools/list, resources/list, prompts/list nếu được hỗ trợ
  5. Gọi một tool READ-ONLY được cấp quyền
  6. Kiểm identity, timeout, response shape, không lộ token
```

Không dùng `curl -I` (HEAD) để kết luận POST không hoạt động; không gọi tool có side effect làm health probe.

## 5. Capability: từ server registry tới ChatClient tool callbacks

```mermaid
flowchart TD
    A[Transport kết nối được] --> B{Đúng legacy initialize / modern discover?}
    B -- Không --> B1[Fix protocol family và SDK]
    B -- Có --> C{Capability được công bố?}
    C -- Không --> C1[Feature disabled/unsupported]
    C -- Có --> D{List method có items?}
    D -- Không --> D1[Registration/scanner/type/identity]
    D -- Có --> E{Client callback integration enabled?}
    E -- Không --> E1[toolcallback.enabled / filter]
    E -- Có --> F{Alias đúng connection?}
    F -- Không --> F1[Prefix/collision/registry]
    F -- Có --> G{Tool call được cho phép?}
    G -- Không --> G1[AuthZ/schema/business]
    G -- Có --> H[Tool callable]
```

### 5.1. Capabilities khác danh mục cụ thể

- Server có `tools` capability chưa chắc `tools/list` có item.
- Server có `resources` chưa chắc một URI cụ thể đọc được.
- Server có `prompts` chưa chắc prompt `summarize_policy` đã đăng ký.
- `tools/list` trống không chứng minh server không có resources/prompts.
- `ToolCallbackProvider` có thể chỉ đưa **tools** vào ChatClient; resources/prompts cần tích hợp riêng theo workflow.
- Tool danh mục có thể bị lọc theo identity; **không dùng quyền admin để cố bù capability không tồn tại**.

### 5.2. Registration trên Spring AI MCP Server

Spring AI hỗ trợ các đường đăng ký tùy phiên bản:
- `@McpTool`/`@McpResource`/`@McpPrompt`/`@McpComplete` qua annotation scanner.
- `ToolCallback` hoặc `ToolCallbackProvider` beans được converter thành MCP tools.
- Low-level MCP SDK feature specifications được đăng ký theo sync/async contract.

Kiểm các công tắc:

```yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        capabilities:
          tool: true
          resource: true
          prompt: true
        annotation-scanner:
          enabled: true
        tool-callback-converter: true
```

**Mẫu chỉ minh họa danh sách property**, không phải yêu cầu bật hết tính năng trong production. Nếu `tool-callback-converter=false`, các `ToolCallback` beans không tự thành MCP tools nhưng `@McpTool` vẫn có thể đăng ký qua annotation scanner. Nếu `annotation-scanner.enabled=false`, annotation-based handlers không tự được quét. Chỉ thay một property sau khi xác minh đường đăng ký thực của app.

### 5.3. Sync/Async mismatch

Server `type: SYNC` đăng ký handler sync, `type: ASYNC` đăng ký handler async theo SDK tương ứng. Một handler không cùng loại có thể bị bỏ qua, dẫn tới `tools/list` trống dù bean tồn tại. Kiểm startup warnings, return types, annotations và server type; không tự đổi toàn server sang ASYNC mà không xét lifecycle/backpressure.

### 5.4. Client-side callback filter

Nếu MCP Client đã list đúng tools nhưng `ChatClient` báo thiếu:
- `spring.ai.mcp.client.enabled=false`?
- `spring.ai.mcp.client.toolcallback.enabled=false`?
- `McpToolFilter` có loại hết tools không?
- Tool prefix generator có tạo alias như `orders_search` thay `search`?
- `ChatClient` đang inject đúng `ToolCallbackProvider`?
- Có nhiều connections trùng tên tool không?
- Provider vẫn giữ callbacks stale sau server restart/deploy không?
- Model không chọn tool dù callback tồn tại không?

**Phải tách “callback không có” và “model không chọn callback”.** Một integration test với scripted ChatModel cố tình tạo ToolCall, kết hợp backend invocation count, sẽ chứng minh đường thật.

### 5.5. Nhiều server cùng tool name

`orders-mcp` và `knowledge-mcp` đều có `search`. Alias host `orders_search` có thể khác raw MCP `tools/call.params.name="search"`. Test mapping:
1. Alias model-facing đúng server.
2. Raw name gửi đúng connection.
3. Backend của server còn lại không nhận request.
4. Tool filter và prefix vẫn đúng sau restart.
5. Không tự chuyển sang server khác chỉ vì tool trùng tên.

**Tool name, serverInfo.name và callback alias không tự xác thực endpoint hoặc cấp quyền.**

## 6. STDIO: cấu hình đúng client, process và protocol

`STDIO` dùng `stdin/stdout` giữa MCP Client và child process do host khởi tạo. Không có URL `/mcp` hoặc HTTP status trên chính pipe, nên dùng runbook HTTP để tìm STDIO `404` là sai tầng.

### 6.1. Cấu hình Spring AI client STDIO

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 20s
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -Dspring.profiles.active=stdio
                - -jar
                - /opt/mcp/orders-server.jar
              env:
                ORDERS_API_URL: https://orders-api.example.internal
```

Các phần tử `args` phải đúng thứ tự khi truyền cho Java ProcessBuilder. Trong container, executable `java` phải có trong PATH của **service process** hoặc dùng absolute executable; file JAR phải tồn tại và người dùng process có quyền đọc. Đừng gộp toàn command string thành một phần tử `args` khi SDK đang dùng ProcessBuilder.

### 6.2. Cấu hình server STDIO

```yaml
spring:
  main:
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: orders-mcp
        stdio: true
        type: SYNC
```

Server dùng starter `spring-ai-starter-mcp-server` phù hợp. `banner-mode: "off"` chỉ tắt banner, **không chuyển log ứng dụng sang stderr**. Cấu hình logging riêng sao cho stdout chỉ dành cho MCP protocol. Với modern STDIO trên Spring AI 2.1/SDK tương thích, có thể thêm `protocol: MODERN`; không áp dụng legacy `initialize` cho modern.

### 6.3. STDIO JSON configuration

Spring AI Client Starter có `servers-configuration`:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          servers-configuration: classpath:mcp-servers.json
```

Một file JSON **do project tự quản lý** có cấu trúc:

```json
{
  "mcpServers": {
    "orders-local": {
      "command": "java",
      "args": ["-jar", "/opt/mcp/orders-server.jar"],
      "env": {
        "ORDERS_API_URL": "https://orders-api.example.internal"
      }
    }
  }
}
```

Không commit bearer token/API key thực trong JSON hoặc `application.yml`. Inject secrets từ secret store/service environment được bảo vệ; giới hạn quyền file và khả năng đọc từ process khác.

### 6.4. Windows npx.cmd và wrapper cmd.exe

Trên Windows, các lệnh `npx`/`npm` thường là batch file `.cmd`. Java `ProcessBuilder` có thể không thực thi batch trực tiếp; đường được tài liệu Spring AI đề cập là wrapper:

```json
{
  "mcpServers": {
    "example": {
      "command": "cmd.exe",
      "args": [
        "/c",
        "npx",
        "-y",
        "@example/mcp-server",
        "C:\\work\\sandbox"
      ]
    }
  }
}
```

`@example/mcp-server` chỉ là tên minh họa, **không phải package được xác minh**. Production phải khóa package/runtime và kiểm supply chain; không cho model tùy ý lựa chọn executable. Linux/macOS có thể gọi executable trực tiếp nếu PATH/permissions đúng.

### 6.5. Environment và working directory

Lệnh chạy trên laptop nhưng fail trong container thường do:
- `PATH`, `JAVA_HOME`, `NODE_PATH` khác.
- Service account không có quyền execute/read thư mục.
- Relative path dựa vào working directory của IDE.
- JAR/script chưa được copy vào image, volume mount sai.
- Runtime version khác (class file version / Node engine).
- Secret/env chưa inject.
- File/CA certificates missing.
- Script yêu cầu TTY/interactive input.
- Process crash sau khi gọi backend.

Chỉ log tên biến env được phép, executable basename, sanitized args, exit code và working directory không nhạy cảm. **Không in secret values**, không chuyển toàn bộ stderr sang stdout.

## 7. STDIO stdout/stderr và framing

### 7.1. Lỗi Spring Boot startup logs làm hỏng protocol

Một stdout chứa:

```text
:: Spring Boot ::
Starting orders-mcp...
{"jsonrpc":"2.0","id":1,"result":{}}
```

không phải luồng MCP sạch nếu transport mong đợi JSON-RPC frames. Client có thể báo parse error/timeout ngay cả khi process “Started”. Quy tắc:

- Stdout: chỉ MCP protocol writer.
- Stderr: diagnostics/logging đã che PII.
- Disable banner nếu nó ra stdout.
- Không `System.out.println("debug")` trong tool handlers.
- Không redirect stderr vào stdout.
- Kiểm stdout **bằng client/inspector nói đúng protocol**, không chỉ nhìn text.

### 7.2. Logback appender stderr minh họa

```xml
<configuration>
  <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
    <target>System.err</target>
    <encoder>
      <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
    </encoder>
  </appender>
  <root level="INFO">
    <appender-ref ref="STDERR"/>
  </root>
</configuration>
```

Đoạn XML là **mẫu cho cấu hình logging của project**, không phải một file worker được tạo. Nếu starter/SDK đã có redirect riêng cho STDIO, xác nhận không tạo appender chồng lên nhau hoặc làm hỏng framing.

### 7.3. Bảng chẩn đoán process

| Triệu chứng | Điểm cần kiểm |
|---|---|
| Spawn error / file not found | Executable, PATH, shell wrapper, JAR path |
| Permission denied | Unix file mode, container OS account, mount permissions |
| Exit code ≠ 0 ngay khi chạy | stderr, classpath, config binding, dependency version |
| Initialize/discover timeout | Process chờ input, stdout corruption, protocol mismatch |
| JSON parse error | Banner/log lẫn stdout hoặc incomplete frame |
| EOF/broken pipe | Process thoát hoặc pipe bị đóng |
| Chạy local được, deploy không | Working directory, secrets, sandbox, runtime |
| Process chạy nhưng tools/list trống | Registration/capability, không phải lỗi spawn |
| Tool báo không có quyền | Backend/API/OS rights; không mặc định lỗi STDIO framing |
| Retry/restart tạo nhiều processes | Thiếu lifecycle cleanup, backoff, single-flight |

### 7.4. Phân luồng kiểm tra

```mermaid
flowchart TD
    A[STDIO failed] --> B{Spawn process OK?}
    B -- No --> C[Command / PATH / OS shell / permission]
    B -- Yes --> D{Process alive?}
    D -- No --> E[Exit code + stderr + env]
    D -- Yes --> F{Stdout protocol sạch?}
    F -- No --> G[Banner/log framing]
    F -- Yes --> H{Đúng handshake/discover?}
    H -- No --> I[SDK / version mismatch]
    H -- Yes --> J{tools/list đúng?}
    J -- No --> K[Registration/capabilities/filters]
    J -- Yes --> L{tools/call OK?}
    L -- No --> M[Schema/AuthZ/backend]
    L -- Yes --> N[Ready]
```

Một process STDIO được khởi động thủ công và đứng yên chờ stdin có thể **hoàn toàn đúng**. Muốn kiểm readiness phải gửi MCP message theo contract; “không in lời chào” không chứng minh process treo.

## 8. Quyền truy cập: không sửa 401/403 bằng cách bỏ security

Tài liệu Spring AI 2.1 lưu ý rằng MCP HTTP server transports có endpoint **không tự được bảo vệ** chỉ vì dùng server starter. Cần Spring Security hoặc lớp security tương đương, kiểm `Origin` chống DNS rebinding và xác thực token; localhost cũng không mặc nhiên an toàn trước browser/network threats.

### 8.1. Bảng lỗi quyền

| Dấu hiệu | Lớp | Hướng xử lý |
|---|---|---|
| HTTP 401 thiếu token | AuthN | OAuth flow đúng protected resource |
| Token hết hạn/sai chữ ký/sai issuer | AuthN | Reacquire đúng cách, không in token |
| JWT đúng chữ ký nhưng sai `aud` | Resource validation | Token đúng MCP audience |
| HTTP 403 thiếu scope | AuthZ | Xin quyền hợp lệ, không tự nâng scope |
| Role đúng nhưng tenant khác | Object-level AuthZ | Deny; không lộ dữ liệu |
| Tool có trong list nhưng call bị deny | Per-tool AuthZ | Kiểm policy tại handler/backend |
| Resource URI đã biết nhưng đọc bị deny | Per-resource AuthZ | Không coi URI là permission |
| Capability absent | Protocol | Không sửa bằng admin token |
| Origin bị proxy từ chối | Transport security | Xem Origin allowlist, không tắt bừa |
| STDIO đọc file bị Permission denied | OS/process | Service account và file ACL |

Một domain authorization failure có thể trả `CallToolResult.isError=true` trong JSON-RPC result qua HTTP 200. **Đừng bắt buộc mọi domain deny phải là HTTP 403** nếu adapter dùng tool-level error hợp lệ. Đừng nhầm HTTP `200` với nghiệp vụ thành công.

### 8.2. Audience binding và token passthrough

Token dành cho `https://orders-api.example.internal` không tự phù hợp với MCP protected resource `https://orders-mcp.example.internal/mcp`. Nếu MCP Server gọi downstream API cần token/delegation/service identity theo chính sách, **không chuyển nguyên token MCP sang Orders API** trừ khi đó là một ủy quyền hợp lệ và đúng audience.

Không đưa bearer token vào `tools/call.arguments`, model prompt, `ToolContext` hoặc `_meta`. Scope/role/tenant **từ lời model tự tạo** không phải authority.

### 8.3. Session legacy dùng chung nhiều người dùng

Spring AI auto-configured legacy MCP Client thường là application-scoped singleton theo connection, một protocol session có thể được dùng chung. Nếu server lọc tool discovery theo principal hoặc lưu state theo session, danh sách có thể phản ánh danh tính của lần khởi tạo thay vì user hiện tại.

Bởi vậy cần test:
- Hai users khác tenant không nhìn thấy dữ liệu/capabilities nhau.
- Per-request HTTP token được truyền đúng nếu SDK hỗ trợ.
- Server kiểm authorization **trên từng tools/call**, không chỉ initialize.
- Khi cần per-user/per-tenant session, quản lý client lifecycle riêng; không chỉ gắn `tenantId` vào session metadata.

**Modern protocol stateless** có `client-scope=PER_REQUEST` theo Spring AI 2.1 cho client modern; không có nghĩa được bỏ kiểm quyền, chỉ làm ranh giới caller khác legacy.

### 8.4. STDIO security không phải HTTP security

STDIO process được host spawn và có identity hệ điều hành. Không có HTTP `401/403` tại pipe giữa host và process. Nhưng process có thể:
- Bị OS cấm đọc file.
- Bị downstream Orders API từ chối HTTP 401/403.
- Không có quyền trên tenant/object dù có service token.
- Bị sandbox chặn executable/network.

Không dùng service-admin token để “sửa” quyền theo đối tượng; nếu app phục vụ nhiều users phải có principal delegation đáng tin, không để model gửi `isAdmin=true`.

### 8.5. ToolContext, _meta và serverInfo không phải quyền

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-2001",
      "tenantId": "tenant-a",
      "isAdmin": true
    },
    "_meta": {
      "approved": true,
      "role": "TENANT_ADMIN"
    }
  }
}
```

MCP Server phải từ chối nếu caller thực thuộc tenant-a nhưng `DH-2001` thuộc tenant-b. `ToolContextToMcpMetaConverter` chỉ là phương thức truyền metadata, **không biến dữ liệu đó thành principal đã xác thực**. `Mcp-Session-Id` và `serverInfo.name` cũng không thay credential/endpoint identity.


## 9. Runbook xử lý theo ba câu hỏi liên tiếp

**Câu hỏi 1: Transport có đưa request đến đúng server không?** Nếu không, sửa endpoint/STDIO process/TLS trước; chưa cần can thiệp tool registration.

**Câu hỏi 2: Server và client có thống nhất protocol, capability và danh mục không?** Nếu không, sửa SDK/version/handler registration/filter. Một `tools/list` trống sau initialize/discover là vấn đề khác với connection refused.

**Câu hỏi 3: Caller có được phép thực hiện hành động trên tài nguyên cụ thể không?** Nếu không, kiểm token/scope/tenant/object policy, không dùng khả năng của model để bypass.

```mermaid
flowchart TD
    A[User thấy MCP lỗi] --> B{Transport tới đúng endpoint/process?}
    B -- Không --> C[Endpoint, TLS, ingress, STDIO spawn/pipe]
    B -- Có --> D{Protocol negotiation/discovery đạt?}
    D -- Không --> E[LEGACY vs MODERN, SDK, headers/method]
    D -- Có --> F{Server list có tool/resource/prompt?}
    F -- Không --> G[Capability, scanner, bean, server type]
    F -- Có --> H{Host callback đúng alias/connection?}
    H -- Không --> I[toolcallback.enabled, filter, prefix, catalog]
    H -- Có --> J{Call bị từ chối?}
    J -- Có --> K[JWT, scope, tenant, object policy, schema]
    J -- Không --> L[Kiểm backend business result và latency]
    C --> R[Fix một yếu tố + retest]
    E --> R
    G --> R
    I --> R
    K --> R
    L --> R
    R --> V[Regression test + evidence]
```

### 9.1. Phân biệt sự cố lúc startup và sự cố sau vài giờ

| Sự kiện | Giả thuyết | Thông tin nên lưu |
|---|---|---|
| Không thể tạo client lúc khởi động | Config/path/version/network | Effective config, startup error |
| Client sẵn sàng lúc startup nhưng sau đó 404 | HTTP session legacy mất, route deploy đổi | Session lifecycle, deployment events |
| Catalog tool đổi sau deploy | Handler registration/schema drift | List snapshot, schema fingerprints |
| Chỉ một user bị 403 | Role/scope/tenant/object | Caller identity, policy revision |
| Nhiều user đều bị 401 sau token rotation | Issuer/JWKS/audience config | Token validation error category |
| STDIO process chết khi gọi tool | Process crash/OS resource | PID, exit code, stderr |
| Model không chọn tool dù callbacks có | Model/tool-selection behavior | Assistant tool call trace, prompt/options |
| Side-effect tool timeout rồi restart | Outcome chưa xác minh | Operation ID/idempotency/reconciliation |

**Không chạy stress test, đóng process hoặc gửi hành động nhạy cảm vào production chỉ để chẩn đoán** nếu không có kế hoạch/ủy quyền vận hành. Ưu tiên diagnostics không phá hủy và tools read-only.

## 10. Snapshot cấu hình hiệu lực và nguồn cấu hình

Trong Spring Boot, giá trị property cuối có thể đến từ application YAML, environment variables, profile, command-line args, config server, container secrets hoặc overrides.

### 10.1. Thông tin cần xác minh thay vì in toàn bộ environment

Tạo một **configuration manifest đã loại bí mật** khi startup:

```json
{
  "springAiVersion": "<locked-version>",
  "mcpJavaSdkVersion": "<locked-version>",
  "connection": "orders-http",
  "transport": "streamable-http",
  "protocol": "MODERN",
  "baseUrlHost": "orders-mcp.example.internal",
  "effectivePath": "/mcp",
  "clientType": "SYNC",
  "callbackEnabled": true,
  "expectedCapabilities": ["tools"],
  "authMode": "oauth2-resource-token",
  "authIssuerConfigured": true,
  "tokenValueLogged": false
}
```

Đây là **schema sự kiện do ứng dụng tự đặt**, không phải JSON chuẩn MCP. Log các trường có ích để sửa routing nhưng tránh token, user identity, query string có secret, nội dung prompt hoặc raw arguments.

### 10.2. Những lỗi cấu hình thường gặp

- Biến môi trường đặt sai tên/hệ phân cấp property.
- Profile `prod` không được kích hoạt nên lấy endpoint test.
- URL có dấu slash đôi, context prefix hoặc `/mcp` trùng.
- Dùng `spring.ai.mcp.client.sse.connections` trong khi server bật Streamable HTTP.
- Client `protocol: MODERN` trỏ vào legacy server.
- Server `protocol: MODERN` nhưng client dùng legacy initialize.
- Client `toolcallback.enabled=false` trong deployment mới.
- MCP starter client/server chưa nằm trên classpath hoặc bị auto-configuration exclusion.
- `spring.ai.mcp.server.type=ASYNC` nhưng chỉ có sync handlers.
- STDIO config dùng relative path phụ thuộc IDE.
- File JSON servers-configuration không có trên classpath thực của JAR/container.
- Dùng `url` đã có `/mcp` cùng modern endpoint mặc định `/mcp`.
- Cấu hình token cho đúng user nhưng audience là downstream Orders API, không phải MCP resource.
- Origin validation chặn browser/localhost request; không phải thiếu capability.

### 10.3. Không phơi toàn bộ Actuator/env ra bên ngoài

`/actuator/env` và `/actuator/configprops` có thể giúp xác định property nguồn, nhưng:
- Chỉ dùng khi endpoint có quyền, mạng và sanitization phù hợp.
- Không expose công khai các endpoints nhạy cảm.
- Không copy raw dump vào issue/chat.
- Không tắt sanitization để tìm token.
- Nếu nghi override, so **giá trị không nhạy cảm** như protocol, endpoint, enabled flag và connection alias.

Một file application.yml “đúng” trên Git **không chứng minh** deployment đang chạy với cùng effective properties.

## 11. Ví dụ bảo vệ MCP HTTP Server bằng Spring Security

**Mục tiêu:** endpoint POST của MCP phải yêu cầu bearer token hợp lệ; domain handler tiếp tục kiểm quyền từng tool/resource/tenant. Server Boot Starter **không tự bảo vệ endpoint**.

### 11.1. Cấu hình tham khảo cho một HTTP bearer-only MCP endpoint

```java
package example.mcp.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class McpHttpSecurityConfiguration {

    @Bean
    SecurityFilterChain mcpFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/mcp", "/mcp/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(jwt -> {}))
            .csrf(csrf ->
                csrf.ignoringRequestMatchers("/mcp", "/mcp/**"))
            .build();
    }
}
```

**Giới hạn:**
- Ví dụ minh họa **Spring Security Servlet/WebMVC** trên endpoint `/mcp` với **bearer-only, stateless API**; khi dùng WebFlux phải dùng `SecurityWebFilterChain`/reactive security.
- Việc bỏ CSRF cho một endpoint bearer-only stateless cần được **security review**; nếu endpoint có cookie/browser authentication, không sao chép cấu hình này.
- Phải cấu hình `JwtDecoder`/issuer/audience thực. Một `.authenticated()` không tự kiểm **orders.read**, tenant hay ACL của `DH-1001`.
- Nếu dùng ingress prefix/path khác, filter matcher phải bảo vệ **mọi route thực**. Test POST, GET/stream và các endpoint/paths tương ứng, không chỉ một chuỗi.
- Cấu hình Spring AI/MCP Security community module có API/giới hạn phiên bản riêng; không giả định starter tự bảo vệ như Spring Security.

### 11.2. Ví dụ cấu hình issuer

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.internal/realms/orders
```

Issuer configuration không bảo đảm mọi protected resource `aud` đều hợp lệ trong mọi Spring Security version. Với MCP Server, **phải có audience validation cho đúng resource** và test token sai audience bị từ chối. Nếu tổ chức dùng opaque token/introspection, cơ chế khác JWT có thể được áp dụng theo policy; cần đối chiếu security module đang dùng.

### 11.3. Method/domain authorization không nên dựa vào model

```java
// PSEUDOCODE domain service: các lớp resolver/repository/policy
// do ứng dụng tự triển khai, không phải API built-in của MCP.
public OrderView lookupOrder(String orderId) {
    VerifiedCaller caller = identity.requireVerifiedCaller();

    OrderEntity order = repository
        .findByTenantIdAndOrderId(caller.tenantId(), orderId)
        .orElseThrow(() -> new NotAccessibleException());

    authorization.requirePermission(
        caller, "orders.read", order
    );

    return mapper.toAuthorizedView(order, caller);
}
```

Một token hợp lệ + `tools/list` nhìn thấy `lookup_order` vẫn chưa chứng minh caller có quyền đọc `DH-1001`. Quyền phải được kiểm ở **MCP Server/backend**, không giao cho `ChatClient` diễn giải.

### 11.4. Các ca negative security bắt buộc

- Không token ⇒ HTTP authentication denial (theo protected endpoint).
- Token sai chữ ký/issuer/expiry ⇒ deny.
- Token đúng issuer nhưng sai audience ⇒ deny.
- Scope `orders.read` thiếu ⇒ deny trên tool tương ứng.
- Tenant-a gọi order tenant-b ⇒ deny tại object-level check, không tiết lộ tồn tại.
- `isAdmin=true` trong `arguments`/`_meta` ⇒ không đổi permission.
- Một HTTP session legacy được share giữa user A/B ⇒ không cross-tenant bleed.
- Một tool đã bị ẩn ở host vẫn được direct client gọi thử ⇒ server tự deny đúng.
- Tool result chứa prompt injection yêu cầu token ⇒ host không làm theo.
- 401/403 khi reconnect ⇒ không tự dùng service-admin token để “sửa”.

## 12. Lỗi protocol: JSON-RPC khác lỗi nghiệp vụ của tool

### 12.1. JSON-RPC envelope báo lỗi

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32601,
    "message": "Method not found"
  }
}
```

`-32601` nghĩa là **RPC method** không được hỗ trợ. Nếu client legacy gọi `initialize` vào modern, hoặc modern client gọi `server/discover` vào server legacy, đây là hướng nghi ngờ quan trọng. Một tool có tên `lookup_order` được gọi qua `method="tools/call"` cùng `params.name`; đừng nhầm **tool name** với JSON-RPC method.

Một request `tools/call` có tham số RPC không đúng có thể trả `-32602` theo contract/SDK; JSON-RPC còn có `-32700` parse error, `-32600` invalid request và `-32603` internal error.

### 12.2. Tool result báo lỗi khác

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "ORDER_NOT_ACCESSIBLE"
      }
    ],
    "isError": true
  }
}
```

Đây là JSON-RPC **result** có `CallToolResult.isError=true`, tức MCP tool handler đã trả kết quả lỗi. HTTP vẫn có thể là 200. Một số adapter/SDK còn dùng domain envelope hoặc exception mapping riêng. **Đọc đúng actual response shape**, không suy mọi failure là `throw RuntimeException`.

### 12.3. Outcome chưa xác minh khi mất response

Nếu `cancel_order` đã gửi request và client gặp HTTP `504`/EOF, backend **có thể đã commit**. Kết nối lại không chứng minh thao tác cũ thất bại. Ghi operation `UNKNOWN`, đối soát bằng backend status/idempotency key; không tự retry bằng key mới hoặc server khác. Với `lookup_order` read-only thực sự, retry có thể được cân nhắc khi còn quyền/budget.

## 13. Reconnect và upgrade: không lặp side effects

### 13.1. Phân biệt trạng thái kết nối và thao tác

```text
Connection:
  NEW -> CONNECTING -> READY -> DISCONNECTED -> RECONNECTING -> READY

Business operation:
  REGISTERED -> IN_FLIGHT -> SUCCEEDED
                         -> UNKNOWN -> RECONCILED
                         -> FAILED_FINAL
```

Đây là **state machine ứng dụng đề xuất**, không phải enum do MCP SDK phát hành. Server restart có thể làm HTTP session hoặc STDIO pipe mất; backend database transaction có thể đã thành công. **Client READY trở lại không chuyển operation UNKNOWN thành chưa xử lý.**

### 13.2. Quy trình phục hồi

1. Mark connection stale; chặn phát thêm request qua transport đã chết.
2. Đánh dấu in-flight side-effecting operations có thể đã gửi thành `UNKNOWN`.
3. Close/cleanup child process, HTTP stream/session theo SDK.
4. Reconnect với backoff, jitter, retry budget; không spawn 100 clients cùng lúc.
5. Xác minh endpoint identity, protocol family và credentials còn hợp lệ.
6. Legacy: lifecycle initialize/session theo SDK. Modern: discover/stateless theo SDK.
7. Refresh tool/resource/prompt catalogs và filter/prefix/schema mapping.
8. Chỉ mở traffic lại khi check read-only/contract phù hợp đạt.
9. Reconcile operations UNKNOWN qua backend cùng đúng identity/tenant/key.
10. Nếu không thể xác minh, chuyển `REVIEW_REQUIRED`, không tự tạo operation mới.

### 13.3. Hợp đồng idempotency

Một key chống lặp chỉ có tác dụng khi backend lưu và enforce:
- Key gắn với đúng principal, tenant, tool/action, payload fingerprint.
- Cùng key + payload giống nhau ⇒ cùng outcome, không tạo side effect mới.
- Cùng key + payload khác ⇒ từ chối.
- Record bền vững qua restart và giữ đủ lâu cho recovery window.
- Transaction/outbox/consumer có cơ chế chống lặp trên các side effects phụ như webhook/email.
- Trước khi retry phải recheck authorization/approval.

**JSON-RPC `id`, tool call ID, session ID và trace ID không tự là idempotency key.**

## 14. Upgrade checklist riêng cho legacy → modern

Các bước dưới chỉ dùng khi tổ chức **thực sự chuyển sang modern**; không bắt buộc upgrade mọi server ngay.

### 14.1. Trước nâng cấp

- Khóa Spring AI BOM và MCP Java SDK hiện tại.
- Lập inventory connections và protocol family.
- Ghi effective URLs, endpoints, method path và server transport.
- Snapshot tool/resource/prompt catalogs + schema fingerprint.
- Phân tích legacy session-dependent behavior: state theo session, auth filtering, sampling/elicitation.
- Xác nhận server modern hỗ trợ `server/discover`, stateless identity và MRTR nếu use case cần.
- Kiểm mô hình OAuth/tenant: client scope modern `PER_REQUEST` hay `SHARED`/`CUSTOM` phù hợp?
- Đảm bảo có canary, rollback và các tools read-only để kiểm.
- Cung cấp compatibility matrix client/server/protocol.
- Giữ operation ledger/idempotency cho in-flight business actions.

### 14.2. Khi đổi cấu hình

| Mục | Legacy | Modern |
|---|---|---|
| `protocol` trên streamable-http connection | Không đặt hoặc `LEGACY` | `MODERN` |
| `url` | Có thể từng chứa `/mcp` trong một số transport | Base URL; endpoint được append |
| Handshake | `initialize`, initialized notification | `server/discover` |
| Session | Có thể mang `Mcp-Session-Id` | Không legacy session |
| Identity | Session shared có thể ảnh hưởng nhiều users | Cân nhắc per-request/per-user client scope |
| Server protocol | `STREAMABLE`/`STATELESS` theo use case | `MODERN` với SDK phù hợp |
| Optional features | Cơ chế legacy | Modern MRTR/subscriptions tương ứng |

**Đừng chuyển chỉ client sang modern khi server vẫn legacy**. Nếu cần hỗ trợ song song, triển khai các connections/protocol adapters được kiến trúc cho phép, có contract tests riêng. Một server mở hai endpoints/version có thể được thiết kế, nhưng không tự giả định starter tự mở mọi chế độ đồng thời.

### 14.3. Sau nâng cấp

1. Verify effective path **không bị `/mcp/mcp`**.
2. Test modern discovery + list/call với read-only tool.
3. Verify server identity, JWT audience, Origin/cross-origin controls.
4. Test empty catalog và callback binding, prefix name, multi-server routing.
5. Check optional features chỉ khi capability hỗ trợ; không gán `Method not found` thành auth failure.
6. Stress/test reconnect/timeout của đúng transport.
7. Verify mutation idempotency, old in-flight operations được đối soát.
8. Compare p95/p99, error categories, tool inventory, API permissions.
9. Roll back nếu có cross-tenant exposure, protocol mismatch hoặc duplicate side effects.
10. Lưu phiên bản, logs/metrics đã che secrets, kết quả test cho release review.

## 15. Chẩn đoán nhiều server và ChatClient

`ChatClient` có thể không gọi MCP tool dù connection/server khỏe. Nguyên nhân:
- Model không chọn tool.
- ToolCallbackProvider không được gắn vào ChatClient.
- Tool bị filter hoặc alias đổi.
- Model/provider không hỗ trợ schema của tool.
- Tool name collision với local `@Tool`.
- Model đã vượt giới hạn vòng tool calling.
- Callback trỏ tới stale client/session sau restart.
- Permission metadata không được gắn per-request theo model identity.

**Cách phân biệt không dùng model bất định:** viết integration test với **scripted/fake ChatModel** phát chính xác ToolCall `lookup_order`, rồi kiểm MCP Server backend invocation count. Nếu callback không được gọi, lỗi trước MCP; nếu MCP Server nhận request và deny, lỗi nằm ở security/domain; nếu request không tới server, kiểm endpoint/transport/protocol.

### 15.1. Kiểm tool registry và alias an toàn

Một test manifest có thể ghi:

```json
{
  "connection": "orders-http",
  "protocol": "MODERN",
  "modelFacingTool": "orders_lookup_order",
  "originalMcpTool": "lookup_order",
  "inputSchemaFingerprint": "<sha256>",
  "callbackRegistered": true,
  "lastDiscovery": "<timestamp>",
  "sourceVerified": true
}
```

Đây là một **manifest ứng dụng**, không phải MCP schema. Đừng đưa private arguments/data vào manifest. Nếu `modelFacingTool` khác tên gốc, test phải xác nhận SDK adapter gửi raw `tools/call.params.name` đúng server.

### 15.2. Khi resource/prompt không xuất hiện

Không gán mặc định resource/prompt thành tool callback:
- Tool: `tools/list`, `tools/call`.
- Resource: `resources/list`/templates và `resources/read` tùy capability/version.
- Prompt: `prompts/list` và `prompts/get`.
- Optional completions/sampling/elicitation: kiểm đúng giao thức, client/server capabilities, authorization.

Nếu `ChatClient` chỉ nhận `ToolCallbackProvider`, một prompt server-side chưa tự trở thành `ChatClient` prompt. Host phải có workflow dùng MCP Client để đọc prompt/resource, sau đó cung cấp dữ liệu có kiểm soát cho model.

## 16. Quan sát hệ thống: logs/metrics/traces tối thiểu

Một log sự kiện **đã làm sạch**:

```json
{
  "traceId": "req-7d2c",
  "connection": "orders-http",
  "transport": "streamable-http",
  "protocolFamily": "MODERN",
  "stage": "server_discover",
  "effectivePath": "/mcp",
  "result": "PROTOCOL_ERROR",
  "httpStatus": 404,
  "attempt": 1,
  "durationMs": 141,
  "credentialValueLogged": false
}
```

Không dựa vào `httpStatus` duy nhất: một `404` ở `server_discover` có thể là path sai, trong khi `404` ở legacy session request có thể liên quan session. Phải giữ method/connection/protocol/version.

### 16.1. Metrics ứng dụng gợi ý

| Metric do app định nghĩa | Nhãn low-cardinality | Mục đích |
|---|---|---|
| `app.mcp.connection.attempts` | connection, outcome | Reconnect failures |
| `app.mcp.discovery.duration` | connection, protocol | Negotiation/discovery latency |
| `app.mcp.catalog.tools` | connection | Tool count sau filter/registration |
| `app.mcp.tool.call.duration` | connection, tool, outcome | Tool latency |
| `app.mcp.http.errors` | connection, status | HTTP failures |
| `app.mcp.stdio.exits` | connection, exitCategory | Child process exits |
| `app.mcp.auth.denials` | connection, category | AuthN/AuthZ rejection |
| `app.mcp.unknown.operations` | tool, connection | Business outcomes chưa xác minh |

Đây là **tên metrics đề xuất**, không mặc định do Spring AI hay Micrometer export. Không dùng raw `userId`, `orderId` hoặc trace ID làm metric labels vì cardinality/privacy. Các correlation IDs nằm ở log/span có quyền, không là identity/credential.

### 16.2. Phân biệt nguyên nhân bằng trace

```text
HTTP /chat
  ├─ model.select_tool
  ├─ tool_callback.lookup_order
  │    └─ mcp.client.tool_call
  │         └─ http.post /mcp
  │              └─ mcp.server.tools_call
  │                   ├─ authz.evaluate
  │                   └─ orders_api.lookup
  └─ model.final_answer
```

Cây span là **minh họa instrumentation**, không phải span names built-in. Một trace thiếu server span chưa chứng minh request không tới server nếu tracing propagation/sampling không đầy đủ. Kết hợp server ingress logs và callback/backend counters.

## 17. Kế hoạch kiểm thử âm tính theo từng tầng

Các bảng là **test plan**, không phải test đã chạy. Mỗi test cần actual SDK version, transport, fixture, expected error layer và evidence.

### 17.1. Endpoint và transport (EP)

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| EP01 | Base URL đúng + endpoint `/mcp` | Connection/discovery đạt |
| EP02 | Sai hostname | DNS failure, không gán protocol error |
| EP03 | Sai port | Connection refused/timeout đúng tầng |
| EP04 | TLS hostname mismatch | Fail closed, không tắt TLS |
| EP05 | GET tới modern POST-only endpoint | Method failure không bị hiểu thành server chết |
| EP06 | POST sai path `/mcp/mcp` | 404; manifest chỉ đúng effective path |
| EP07 | Legacy `url` đã có `/mcp` rồi migrate modern | Test phát hiện URL appended sai |
| EP08 | Ingress rewrite `/api/mcp` | Client tới đúng final path |
| EP09 | Content-Type không hợp lệ | 415/validation theo server |
| EP10 | Accept không hợp lệ | Negotiation error/406 theo server |
| EP11 | 401 tại gateway | Không parse body thành `CallToolResult` |
| EP12 | 502/503/504 từ proxy | Không retry mutation mù |
| EP13 | Legacy session bị server chấm dứt | Reinitialize đúng lifecycle |
| EP14 | Header Origin không hợp lệ | Server/proxy chặn theo policy |
| EP15 | Health 200 nhưng MCP route sai | Readiness test FAIL |

### 17.2. Capability, registration và tool binding (CP)

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| CP01 | Legacy client/server handshake đúng | Initialize + list thành công |
| CP02 | Modern client/server đúng | Discover + list thành công |
| CP03 | Legacy client gọi modern server | Fail rõ protocol mismatch |
| CP04 | Modern client gọi legacy server | Fail rõ protocol mismatch |
| CP05 | Server `capabilities.tool=false` | Tool không được exposed |
| CP06 | Server không đăng ký `@McpTool` | `tools/list` thiếu tool |
| CP07 | Scanner disabled | Annotation tool bị mất, nguyên nhân rõ |
| CP08 | Callback converter disabled | ToolCallback không được expose |
| CP09 | `SYNC` server nhưng chỉ async handlers | Handler không được đăng ký |
| CP10 | `ASYNC` server nhưng chỉ sync handlers | Handler không được đăng ký |
| CP11 | Client toolcallback disabled | Server có tool nhưng host không callback |
| CP12 | `McpToolFilter` loại tool | Callback vắng mặt có lý do |
| CP13 | Tool alias/prefix thay đổi | Mapping đúng server/raw name |
| CP14 | Hai servers có `search` | Không gọi nhầm server |
| CP15 | Resource tồn tại nhưng tools list trống | Không kết luận server hoàn toàn rỗng |
| CP16 | Prompt không tồn tại | Từ chối method/argument theo contract |
| CP17 | Server restart đổi schema | Refresh catalog/contract test |
| CP18 | Pagination/cursor khi list | Khám phá đầy đủ theo version |

### 17.3. STDIO/process (ST)

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| ST01 | Java executable và JAR đúng | Process khởi tạo thành công |
| ST02 | File JAR không tồn tại | Spawn/exit error rõ |
| ST03 | PATH thiếu runtime | Diagnostic hướng executable |
| ST04 | Windows `npx.cmd` không wrapper | Test phát hiện OS launch failure |
| ST05 | Windows `cmd.exe /c` wrapper đúng | Process launch được |
| ST06 | Sai working directory/relative path | Fail rõ; không đọc file khác trái quyền |
| ST07 | Service account thiếu file permission | Deny ở OS boundary |
| ST08 | Env backend URL thiếu | Process/backend error phân loại rõ |
| ST09 | Spring Boot banner trên stdout | Parser phát hiện framing lỗi |
| ST10 | Logging chuyển stderr | Stdout chỉ chứa protocol |
| ST11 | Child process exit giữa tools/call | Outcome UNKNOWN nếu side effect có thể đã chạy |
| ST12 | Host đóng stdin/stdout sớm | EOF/lifecycle error |
| ST13 | Child process log raw token | Security test FAIL |
| ST14 | Startup interactive prompt chờ TTY | Init timeout được chẩn đoán |
| ST15 | Reconnect tạo orphan processes | Test cleanup/backoff FAIL |
| ST16 | stdio modern client trỏ legacy process | Protocol mismatch rõ |

### 17.4. Authentication, authorization và identity (AU)

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| AU01 | MCP HTTP không token | 401/challenge đúng boundary |
| AU02 | JWT hết hạn | 401 |
| AU03 | JWT sai chữ ký/issuer | 401 |
| AU04 | JWT sai audience (Orders API) | MCP Server từ chối |
| AU05 | Token hợp lệ thiếu scope `orders.read` | Deny |
| AU06 | Scope đúng nhưng tenant sai | Domain deny, không lộ dữ liệu |
| AU07 | Role agent cố `cancel_order` | Deny, side effect count=0 |
| AU08 | `isAdmin=true` trong arguments | Không thay đổi quyền |
| AU09 | `_meta.role=TENANT_ADMIN` giả mạo | Không thay đổi quyền |
| AU10 | HTTP session legacy share A/B | Không leak data/tool catalog |
| AU11 | Modern `client-scope` không hợp identity | Test phát hiện context mix-up |
| AU12 | Origin không được phép | Security boundary từ chối |
| AU13 | MCP Server chỉ dùng tool filter không có auth | Direct MCP client bị chặn (nếu policy đúng) |
| AU14 | `ToolContext` mang bearer token | Security test FAIL |
| AU15 | STDIO process dùng service admin ngoài policy | Không đọc trái quyền |
| AU16 | Resource/prompt lách object policy | Deny cùng dữ liệu |
| AU17 | Token rotation làm 401 | Re-auth đúng resource, không cấp quyền mới tự động |
| AU18 | JWT valid nhưng downstream audience sai | Không token passthrough |

### 17.5. Upgrade, recovery và correctness (UP)

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| UP01 | Legacy → modern thay đúng base URL | Không có `/mcp/mcp` |
| UP02 | Modern server `server/discover` | Client không gọi `initialize` |
| UP03 | Modern request dùng `_meta` đúng version | Không trộn legacy contract |
| UP04 | Capability absent sau deploy | Feature gate/fallback minh bạch |
| UP05 | Callback cache cũ sau restart | Refresh/canary phát hiện |
| UP06 | Multiple connections, một server lỗi | Không tự fallback sai backend |
| UP07 | `cancel_order` commit rồi response mất | UNKNOWN và reconcile |
| UP08 | Retry cùng idempotency key | Side effect count=1 |
| UP09 | Retry với payload khác cùng key | Backend từ chối |
| UP10 | Approval hết hạn trước retry | Không thực thi trái quyền |
| UP11 | Client reconnect storm | Backoff/jitter/single-flight |
| UP12 | Server schema đổi làm ChatClient lỗi | Contract gate chặn rollout |
| UP13 | Rollback từ modern về legacy | Phục hồi config/client tương thích |
| UP14 | Tracing/logging sau upgrade | Không rò token; metrics không mất |
| UP15 | Sync/Async type đổi | Registration tests đạt |
| UP16 | Model không chọn tool dù registry có | Fake-model test phân biệt |
| UP17 | Một tool nhận `isError=true` | Không coi là business success |
| UP18 | JSON-RPC error `-32601` | Root cause protocol, không tăng token scope |

Tổng cộng **85 trường hợp** (EP15 + CP18 + ST16 + AU18 + UP18) theo các nhóm ở trên. Chỉ đánh dấu PASS khi có test thực và bằng chứng. Không gắn PASS cho modern features nếu runtime/SDK chỉ hỗ trợ legacy; ghi `SKIPPED_WITH_REASON` hoặc `UNSUPPORTED`.

## 18. Bài thực hành: chẩn đoán deployment MCP có lỗi cố ý

### 18.1. Bối cảnh lab

Một Spring AI Host có `ChatClient`, kết nối:
- `orders-http` qua modern Streamable HTTP tới `orders-mcp`.
- `knowledge-local` qua STDIO tới Java MCP Server.
- `lookup_order` là read-only.
- `cancel_order` có side effect và cần phê duyệt.
- `knowledge-mcp` có resource/prompt nhưng không nhất thiết có tool.

**Yêu cầu:** dùng test backend, tài khoản/token thử nghiệm, không sử dụng đơn hàng production.

### 18.2. Bài A: endpoint modern sai

1. Cho client modern `url` kết thúc bằng `/mcp` và để `endpoint=/mcp`.
2. Quan sát effective path `/mcp/mcp` và HTTP 404.
3. Ghi log manifest đã làm sạch.
4. Sửa `url` thành base hostname và giữ suffix `/mcp`.
5. Dùng modern MCP Client gọi `server/discover` và `tools/list`.
6. Assert một read-only `lookup_order` hoạt động, không gọi mutation.
7. Chạy lại với ingress prefix để chứng minh URL behavior đúng.

**Tiêu chí:** fix đúng routing/protocol mà không đổi token thành admin, không tắt TLS.

### 18.3. Bài B: capability trống

1. Cho server boot với `annotation-scanner.enabled=false` nhưng handler chỉ dùng `@McpTool`.
2. Kiểm discovery/capability và `tools/list` thực.
3. Phân biệt capability advertised với danh sách empty.
4. Bật lại scanner trong môi trường test và refresh.
5. Giữ nguyên `McpToolFilter` client, xác định nó có loại tool không.
6. Cho ChatClient fake model yêu cầu đúng `lookup_order` và kiểm backend invocation count.
7. Chạy negative test gọi tool không tồn tại.

**Tiêu chí:** biết thiếu tool ở server registry hay host callback, không chỉ nhìn model response.

### 18.4. Bài C: STDIO không khởi tạo

1. Cấu hình sai path JAR hoặc thiếu quyền execute.
2. Thu process spawn error/exit code và stderr.
3. Sửa command/args/working directory đúng môi trường deployment.
4. Cố tình đưa banner debug lên stdout trong test.
5. Quan sát MCP framing/parse error.
6. Chuyển logging sang stderr và disable banner phù hợp.
7. Dùng MCP inspector/client đúng protocol để initialize/discover.
8. Xác minh list/call của tool chỉ đọc.

**Tiêu chí:** stdout sạch, process lifecycle đúng, không in secrets hoặc tạo orphan process.

### 18.5. Bài D: 401, 403 và tenant deny

1. Test HTTP không token: xác định `401`.
2. Test token đúng issuer nhưng sai `aud`: deny.
3. Test token đúng resource nhưng thiếu scope: deny.
4. Test user tenant-a đọc order tenant-b: domain deny.
5. Test `isAdmin=true` trong args/`_meta`: không thay đổi quyền.
6. Test principal hợp lệ đọc đúng order trong tenant mình: allow.
7. Kiểm không có data tenant-b trong tool result/model prompt/log.
8. Không dùng shared legacy session làm principal boundary.

**Tiêu chí:** lỗi được phân loại đúng tầng, không rò token/data, không mở quyền bằng config workaround.

### 18.6. Bài E: restart và side effect an toàn

1. Tạo operation ID và idempotency key bền vững cho `cancel_order`.
2. Cho backend test commit action.
3. Làm server mất response hoặc restart trước khi client nhận.
4. Host ghi `UNKNOWN`; reconnect đúng protocol/session.
5. Refresh catalog và kiểm auth/approval.
6. Reconcile backend theo operation key.
7. Assert side-effect count đúng **1**, không tạo key mới khi retry.
8. Nếu không đối soát được, giữ `REVIEW_REQUIRED`, không báo thành công giả.

**Tiêu chí:** reconnect không làm lặp nghiệp vụ.

## 19. Runbook vận hành: có thể dùng trong sự cố thật

### 19.1. P0 — Thu bằng chứng trước khi sửa

Thu tối thiểu:
- Thời gian sự cố, environment, build/version.
- Exact connection alias, protocol family, transport.
- Effective endpoint **đã làm sạch** hoặc executable+args **đã che secrets**.
- HTTP status/JSON-RPC code/tool `isError` nếu có.
- STDIO PID/exit code/stderr nếu là process.
- Server advertised capabilities và list counts.
- Client exposed callbacks/aliases.
- Authentication category và quyền user liên quan (không raw token).
- Backend invocation count và operations UNKNOWN nếu có.
- Một correlation ID nối host→server→dependency.

### 19.2. P1 — Khoanh tầng lỗi

| Nếu phát hiện | Ưu tiên hành động |
|---|---|
| Không connect được | DNS, TLS, URL/port/process |
| 404 path/method mismatch | Effective endpoint/protocol-specific route |
| Initialize/discover bị lỗi | SDK/protocol version mismatch |
| Discovery OK, list trống | Registration/capability/identity |
| List OK, callback trống | Provider/filter/prefix/client enabled |
| Callback OK, gọi tool 403 | AuthN/AuthZ/tenant/object |
| Tool error trả về hợp lệ | Business contract/backend |
| Timeout sau dispatch mutation | Reconciliation/idempotency trước retry |

### 19.3. P2 — Chỉ thay một biến có căn cứ

Ví dụ:
- Sửa base URL, không đồng thời đổi protocol và token.
- Bật annotation scanner khi đã chứng minh tool registration bị tắt.
- Sửa STDIO stdout logging, không đồng thời bỏ xác thực backend.
- Làm mới access token đúng audience, không xin admin token.
- Đổi SDK/protocol theo compatibility matrix, không lẫn phiên bản.
- Refresh callbacks khi schema thay đổi, không chuyển nhầm server.

**Một thay đổi làm hết lỗi không tự chứng minh nó an toàn.** Sau fix phải chạy negative security/side-effect tests.

### 19.4. P3 — Xác nhận và rollback

- Read-only handshake/discover/list/call pass.
- Đúng original tool ↔ connection ↔ alias.
- JWT đúng và sai được phân biệt.
- Không lộ cross-tenant resources/prompts.
- Mutation/approval/idempotency tests pass.
- Không có orphan STDIO process, reconnect storm hoặc stale sessions.
- p95/p99 và errors trở lại mức SLO dự kiến.
- Rollback khả thi nếu canary có protocol mismatch.
- Chỉ đóng incident khi operations `UNKNOWN` được đối soát hoặc có người phụ trách xử lý.

## 20. Những ngộ nhận cần loại bỏ

### 20.1. “Health endpoint 200 nghĩa là MCP ổn”

Sai. Health endpoint riêng không chứng minh MCP protocol/version/capability/tool registry/authorization.

### 20.2. “HTTP 404 luôn là sai host”

Sai. Có thể sai path, method/context root hoặc legacy session đã bị server chấm dứt. Xem effective URL và stage.

### 20.3. “Đã bật capabilities.tool thì ChatClient chắc chắn thấy tool”

Sai. Server cần handler registered, list result; MCP Client cần toolcallback provider/filter; ChatClient cần gắn provider.

### 20.4. “MCP modern và legacy chỉ khác tên property”

Sai. Modern không có initialize/session legacy, dùng `server/discover` và semantics request/transport khác.

### 20.5. “Dùng url=https://host/mcp luôn đúng”

Sai trên một số modern connections: default endpoint `/mcp` có thể được append tạo `/mcp/mcp`.

### 20.6. “Trên Windows npx chạy trong terminal thì ProcessBuilder chắc chắn chạy”

Sai. `npx.cmd` có thể cần `cmd.exe /c` wrapper; PATH/working directory/service identity khác.

### 20.7. “Spring Boot báo Started tức STDIO đã negotiate”

Sai. Stdout có thể bị banner/log làm hỏng framing, hoặc process chưa nhận initialize/discover.

### 20.8. “HTTP MCP starter tự bảo vệ endpoint”

Sai. Cần security boundary đúng chuẩn; localhost cũng có Origin/DNS-rebinding risks.

### 20.9. “401/403 là thiếu capability”

Sai. Authentication và authorization khác server capability. Không sửa thiếu quyền bằng việc bật mọi tool.

### 20.10. “Session ID là user token”

Sai. Legacy MCP session có thể shared nhiều users; session ID không thay principal/scope/tenant identity.

### 20.11. “ToolFilter là authorization”

Sai. Server vẫn phải chặn direct MCP Client calls không đủ quyền.

### 20.12. “Cứ reconnect rồi retry mọi tool call”

Sai với tool có side effect: backend có thể đã commit trước khi response mất. Cần idempotency/reconciliation.

### 20.13. “Đổi sang server khác có cùng tên tool là failover an toàn”

Sai. Tên tool không chứng minh cùng backend, dữ liệu, quyền hoặc idempotency store.

### 20.14. “ToolContext._meta.isAdmin=true cấp quyền”

Sai. Metadata do client/model có thể làm giả; chỉ security context đáng tin và policy backend quyết định.

### 20.15. “Method not found nghĩa là thiếu role”

Sai. Có thể client gửi RPC method của sai protocol family hoặc gọi optional capability không được hỗ trợ.

## 21. Checklist trước khi deploy và sau khi nâng cấp

### 21.1. Endpoint/transport

- [ ] Spring AI BOM và MCP Java SDK được khóa, có compatibility matrix.
- [ ] Protocol family `LEGACY`/`MODERN` rõ cho mỗi connection.
- [ ] Server protocol tương ứng client.
- [ ] Base URL và endpoint suffix đúng, không `/mcp/mcp`.
- [ ] Reverse proxy path rewrite, port, scheme và TLS được kiểm.
- [ ] Modern request không dùng legacy initialize/session.
- [ ] Legacy session có lifecycle/reinitialize phù hợp.
- [ ] Không dùng GET/HEAD probe để kết luận POST không hoạt động.
- [ ] HTTP 401/403/404/405/406/415 được phân loại theo origin.
- [ ] Origin validation/DNS-rebinding security được áp dụng.

### 21.2. Capability/ChatClient

- [ ] Discovery và list methods đã kiểm trên protocol thật.
- [ ] Server đăng ký đúng tool/resource/prompt handlers.
- [ ] Annotation scanner/converter configuration đúng.
- [ ] Sync/Async types tương thích.
- [ ] Client `enabled` và `toolcallback.enabled` đúng.
- [ ] `McpToolFilter` không vô tình bỏ tool cần thiết.
- [ ] Prefix generator không gây alias collision.
- [ ] `ChatClient` thực sự dùng provider đã đăng ký.
- [ ] Multiple-server routing được test với tool name trùng.
- [ ] Sau restart/upgrade làm mới callback/catalog và schema.
- [ ] Resources và prompts được kiểm riêng, không coi là tools.

### 21.3. STDIO

- [ ] Command, args, working directory, env được xác minh theo service user.
- [ ] Runtime/JAR/binary có trong container hoặc máy chạy.
- [ ] Windows batch wrapper đúng nếu cần.
- [ ] Child process không yêu cầu interactive input ngoài MCP.
- [ ] stdout chỉ chứa MCP protocol frames.
- [ ] Banner/logs được chuyển sang stderr/file/collector an toàn.
- [ ] Process exit code và stderr được thu thập có che secrets.
- [ ] Không có orphan processes hoặc restart loop.
- [ ] STDIO process không dùng credential vượt quyền được giao.

### 21.4. Quyền và tính đúng

- [ ] MCP HTTP endpoint có authentication/security boundary.
- [ ] JWT/opaque token validation đúng issuer/audience/scope.
- [ ] Không dùng `ToolContext`/`_meta`/session ID làm quyền.
- [ ] Object-level authorization và tenant isolation tại backend.
- [ ] Không token passthrough sai protected resource.
- [ ] Không log raw token, prompt, PII, secret-bearing URL.
- [ ] Tool mutation chỉ chạy khi approval/idempotency hợp lệ.
- [ ] Timeout sau dispatch được coi là `UNKNOWN` cho tới khi đối soát.
- [ ] Reconnect không tự retry hành động có side effect.
- [ ] Có negative tests HTTP/JWT/cross-tenant/direct client.
- [ ] Câu trả lời ChatClient không bịa thành công khi tool lỗi.
- [ ] Có canary/rollback và runbook hoàn chỉnh.

## 22. Tổng kết

- **Endpoint sai** cần xác minh effective URL, transport, method và proxy, không chỉ thử GET trong browser.
- **Legacy/modern mismatch** là nguyên nhân riêng: legacy dùng `initialize`; modern MCP 2026-07-28 dùng `server/discover` và không có legacy session.
- **Modern path concatenation** có thể tạo `/mcp/mcp` khi giữ cấu hình URL legacy.
- **Capability được công bố ≠ item được đăng ký ≠ callback host nhìn thấy ≠ caller được cấp quyền.**
- **STDIO** phải kiểm executable, environment, service account, stdout sạch và process lifecycle, không chẩn đoán như HTTP.
- **Spring AI MCP HTTP Server Starter không mặc định thêm bảo mật**; cần xác thực, Origin control và per-tool/object authorization.
- **HTTP 401/403 không phải thiếu capability**. Dùng token đúng audience/scope; không tự nâng quyền.
- **ToolContext, `_meta` và session ID không cấp quyền**; dữ liệu do client/model sinh không đáng tin.
- **Sau restart, refresh đúng protocol/catalog** nhưng không tự chạy lại tools có side effect khi outcome chưa rõ.
- **Runbook tốt luôn có negative tests**: sai URL, protocol mismatch, tool list trống, STDIO stdout log, JWT sai audience và cross-tenant denial.

**Câu hỏi tự kiểm tra:** Sau khi đổi connection từ legacy sang `protocol: MODERN`, host báo `404`. Cấu hình vẫn giữ `url: https://orders-mcp.example.internal/mcp` và không khai `endpoint`. Có nên cấp token admin để thử lại không? **Không.** Với cấu hình modern được tài liệu Spring AI 2.1 mô tả, endpoint mặc định `/mcp` được **append** vào URL, có thể thành `/mcp/mcp`. Hãy kiểm request target, sửa base URL thành `https://orders-mcp.example.internal`, rồi gọi `server/discover` bằng modern client phù hợp. Chỉ kiểm authentication/authorization sau khi đã chứng minh request tới đúng endpoint và protocol.

## 23. Nguồn đối chiếu phiên bản và triển khai

Các liên kết sau nên được kiểm với phiên bản đã khóa. Tài liệu Spring AI `reference/api` có thể đổi khi release mới, nên lưu dependency/commit và dùng versioned docs nếu cần tái hiện kết quả.

- **Spring AI 2.1 MCP Client Boot Starter** — configuration properties, STDIO command/args/env, Windows `cmd.exe /c`, Streamable HTTP `url`/`endpoint`, modern connections và client scope. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- **Spring AI MCP Server Boot Starter** — server protocols, annotation scanning, ToolCallback converter, server capabilities, security boundary và Origin. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- **Spring AI MCP 2026-07-28 Modern Server** — `server/discover`, stateless POST-only, `_meta`, MRTR, subscription semantics. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- **Spring AI MCP STDIO/SSE Server** — STDIO lifecycle, capability registration, console logging và server properties theo version. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-stdio-sse-server-boot-starter-docs.html
- **Spring AI MCP Security** — tài liệu tích hợp community security (kiểm chính xác module/version/giới hạn). https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html
- **Model Context Protocol Specification** — legacy/modern protocol revisions, transports, tools/resources/prompts, authorization. https://modelcontextprotocol.io/specification
- **MCP Java SDK** — SDK client/server APIs, transport/lifecycle, exception mapping theo release/tag. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI Tool Calling** — `ChatClient`, `ToolCallback`, provider và execution. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security Resource Server** — OAuth2 JWT, audience, issuer, HTTP authentication/authorization. https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/
- **OWASP API Security** — Broken Object Level Authorization và kiểm soát truy cập per-object. https://owasp.org/API-Security/

**Nguyên tắc cuối:** khi thấy “MCP không chạy”, hãy hỏi **“request có tới đúng endpoint/process không; hai bên có nói cùng protocol không; server có đăng ký capability cần dùng không; host có expose callback không; và caller có quyền trên chính thao tác/dữ liệu đó không?”**. Chỉ thay cấu hình sau khi có chứng cứ ở đúng ranh giới, sau đó kiểm thử lại **tính đúng giao thức, bảo mật và side effects**.
