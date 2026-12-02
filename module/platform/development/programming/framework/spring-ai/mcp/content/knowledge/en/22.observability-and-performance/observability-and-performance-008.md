# Đo tải cho mô hình đồng bộ, bất đồng bộ và luồng streaming

> **Chương:** Quan sát hệ thống và tối ưu hiệu năng  
> **Module:** `SPRING_AI_MCP`  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol để ứng dụng AI truy cập tools, resources và prompts qua hợp đồng thống nhất. Bài học hướng dẫn **đo tải có thể lặp lại** cho ba cách tổ chức xử lý **đồng bộ (SYNC), bất đồng bộ (ASYNC) và streaming** trong hệ thống gồm `ChatClient`, MCP Client, MCP Server và hệ thống nghiệp vụ. Trọng tâm không phải chứng minh một mô hình luôn nhanh hơn, mà là tìm **điểm bão hòa, p95/p99 latency, thời gian đến nội dung đầu tiên, thông lượng hoàn tất đúng, tài nguyên, khả năng chịu lỗi, chi phí và giới hạn backpressure**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ba trục độc lập: **MCP Client SYNC/ASYNC**, **MCP Server SYNC/ASYNC** và **ChatClient `call()/stream()`**; không xem chúng là cùng một công tắc.
2. Xây workload benchmark có kiểm soát, giữ nguyên model, tool arguments, transport, dữ liệu, số tool calls và ràng buộc xác thực khi so sánh.
3. Đo throughput/RPS, successful completions/s, concurrency, p50/p95/p99, queue wait, thời gian khởi tạo, TTFB, **TTFC** (first content), time to last content, stream gaps và tỷ lệ hủy/lỗi.
4. Dùng đúng `spring.ai.chat.client`, `gen_ai.client.operation`, `spring.ai.tool` observations, metrics của Spring Boot Actuator và custom Micrometer meters khi thiếu dữ liệu MCP-specific.
5. Xác định những phần vẫn **blocking** khi dùng Spring AI `ToolCallbackProvider` dù MCP Client có `type=ASYNC`.
6. Viết endpoint Spring MVC/WebFlux mẫu cùng bộ đo Reactor có xử lý **cold Flux, subscribe, cancellation và hoàn tất**.
7. Tách streaming token từ model, SSE transport của MCP, server notifications và streaming response của HTTP host.
8. Thiết kế load test **open-loop/closed-loop**, tránh coordinated omission, warm-up bias, caching bias, token/rate-limit bias và đo sai thời gian khi response stream không kết thúc.
9. Phân tích thread pool, event loop, Reactor scheduler, connection pool, HTTP/2, DB pool, GC, CPU, memory, socket và egress.
10. Xây CI/staging performance gate với kịch bản tăng tải, spike, soak, failure injection, multi-tenant fairness và bảng tiêu chí nghiệm thu.

## 1. Tình huống: SYNC có thật sự chậm hơn ASYNC hoặc streaming?

Ứng dụng `support-assistant` có các kết nối MCP:

- `orders`: `get_order_status(orderId)`; gọi DB/API; độ trễ giả lập 100–800 ms.
- `catalog`: `search_products(query)`; có thể trả JSON lớn.
- `policy`: `get_policy(topic)`; đọc tài nguyên/cache.

Host dùng Spring AI `ChatClient` để trả lời: “Đơn DH-42 đang ở trạng thái nào, có thể đổi trả không?” Một lượt chat có thể gồm:

```text
HTTP request của người dùng
  → ChatClient / advisor
  → ChatModel (vòng 1, đề nghị tools)
  → MCP tools/list (khi cần resolve catalog)
  → MCP tools/call get_order_status
  → MCP tools/call get_policy
  → ChatModel (vòng 2, tổng hợp)
  → HTTP response cho người dùng
```

Đội vận hành có ba ý tưởng:

1. Dùng **SYNC** vì code đơn giản.
2. Dùng **ASYNC** vì cần đồng thời nhiều tool calls.
3. Dùng **streaming** để người dùng thấy câu trả lời sớm.

Câu hỏi đúng không phải “cái nào nhanh hơn?” mà là:

> “Ở cùng lượng người dùng đến, cùng workload và giới hạn tài nguyên, phương án nào giữ **tỷ lệ hoàn tất đúng**, **độ trễ đuôi**, **thời gian người dùng bắt đầu thấy nội dung**, **chi phí** và **độ ổn định** trong SLO?”

**Không có benchmark thực nghiệm nào được ngầm khẳng định trong bài.** Mọi số cấu hình/độ trễ ở đây chỉ là fixture hoặc kế hoạch đo, không phải kết quả đo từ môi trường người học.

## 2. Ba trục độc lập phải tách trước khi đo

| Trục | Lựa chọn | Nó quyết định gì? | Không tự quyết định |
|---|---|---|---|
| **MCP Client API** | `spring.ai.mcp.client.type=SYNC` / `ASYNC` | Client/handlers dùng API đồng bộ hay reactive | ChatClient tool callbacks có non-blocking end-to-end không |
| **MCP Server API** | `spring.ai.mcp.server.type=SYNC` / `ASYNC` | Cách server đăng ký và thực thi handlers | Client tự động chọn async; DB JDBC biến thành non-blocking |
| **ChatClient response** | `.call().content()` / `.stream().content()` | Host nhận câu trả lời đầy đủ hay một `Flux` các phần nội dung | MCP tool result trở thành token streaming; tất cả tool code không còn blocking |
| **MCP transport** | stdio / SSE legacy / Streamable HTTP / modern HTTP | Kênh/framing/kết nối gửi JSON-RPC | Tác dụng phụ và idempotency của tool |
| **Host web stack** | Spring MVC / WebFlux | Servlet threads hay reactive event loops cho HTTP | Code MCP adapter/DB bên trong tự động không blocking |

**Điểm đặc thù Spring AI 2.1:** MCP Client Starter hỗ trợ SYNC/ASYNC nhưng **`ToolCallbackProvider` và `ToolCallback` vẫn dùng hợp đồng blocking** khi giải quyết/call tools, kể cả modern ASYNC client. Trong WebFlux, resolve/call từ event-loop không được bảo đảm an toàn và có thể ném `IllegalStateException`; phải bố trí trên scheduler phù hợp. Do đó không chỉ thay `type: SYNC` thành `ASYNC` rồi gọi kết quả này là benchmark “reactive end-to-end”.

### 2.1. Tách hai nhóm thí nghiệm

**Nhóm A — MCP SDK trực tiếp:** so `McpSyncClient` với `McpAsyncClient`, kiểm concurrency/transport và xử lý IO không qua model.

**Nhóm B — Spring AI end-to-end:** so `ChatClient.call()` với `ChatClient.stream()` trên cùng tools/model. Khi đổi loại MCP Client, phải xem có còn blocking adapter hay không. Một phép thử “ASYNC MCP” mà vẫn gọi `ToolCallback.call()` có thể chỉ đo **blocking bridge**.

Muốn đánh giá ứng dụng dùng ChatClient, **cả hai nhóm đều cần thiết**: A cô lập khả năng MCP transport; B phản ánh trải nghiệm thật.

## 3. Sơ đồ đo thời gian qua từng lớp

```mermaid
sequenceDiagram
    participant L as Load Generator
    participant H as Host HTTP API
    participant M as ChatModel
    participant C as MCP Client
    participant S as MCP Server
    participant D as DB/API
    L->>H: T0 request sent
    H->>H: Auth + queuing
    H->>M: Model round 1
    M-->>H: Tool calls requested
    H->>C: Resolve tools / tools/list when needed
    C->>S: MCP request
    S-->>C: Tool definitions
    H->>C: tools/call
    C->>S: Tool request
    S->>D: Business IO
    D-->>S: Data
    S-->>C: MCP result
    C-->>H: ToolCallback result
    H->>M: Model round 2
    M-->>H: Streamed or complete response
    H-->>L: T1 headers / first byte
    H-->>L: T2 first meaningful content
    H-->>L: T3 completed response / stream end
```

Không đặt `T1=T2` theo mặc định. Với streaming, server có thể gửi HTTP headers hoặc SSE heartbeat sớm, trong khi **nội dung đầu tiên có ích** chỉ đến sau tool calls.

### 3.1. Bốn đường đo quan trọng

1. **End-to-end latency:** từ khi client gửi request đến khi nhận hết nội dung và trạng thái hoàn tất; tính cả hàng đợi/network nếu test từ ngoài host.
2. **Tool-only latency:** từ lúc host thực sự dispatch `tools/call` đến khi kết quả tool hợp lệ xuất hiện, không tự cộng thời gian model suy nghĩ.
3. **Model latency:** từ lúc gửi model request đến khi model round hoàn tất; với streaming cần tách first output và last output.
4. **User-perceived latency:** từ thao tác người dùng đến nội dung đầu tiên có ích, rồi đến câu trả lời cuối; với chatbot đây là một thước đo khác throughput.

Nếu chỉ đo `MCP Server handler execution time`, có thể bỏ mất queue, TLS, tool discovery, streaming backpressure và thêm một model round.

## 4. Định nghĩa metric và đơn vị trước khi chạy tải

| Chỉ số | Định nghĩa vận hành | Đơn vị | Lưu ý |
|---|---|---|---|
| `attempted_rps` | Số requests load generator **đã cố gửi** / giây | req/s | Không thay successful RPS |
| `completed_rps` | Số responses **hoàn tất hợp lệ** / giây | req/s | Timeout/cancel không tính success |
| `tool_calls_s` | Số logical MCP tool calls / giây | calls/s | Không bằng user request/s nếu một câu hỏi gọi nhiều tools |
| `remote_attempts_s` | Số attempts qua transport / giây | attempts/s | Retry có thể tăng giá trị |
| `in_flight` | Requests đang mở tại một thời điểm | count | Đo phía host, MCP Server và load generator |
| `p50/p95/p99 latency` | Phân vị của latency của đúng tập samples | ms | Báo rõ có tính errors/timeouts không |
| `TTFB` | Time to first HTTP byte/header theo định nghĩa client | ms | Headers/SSE heartbeat chưa chắc là content |
| `TTFC` | Time to first **meaningful content** trong streamed answer | ms | Bỏ heartbeat, empty chunk và metadata |
| `TTLC` | Time to last content/chunk của stream | ms | Chưa đồng nghĩa stream được đóng sạch |
| `stream_duration` | Thời gian từ subscribe/request đến terminal event | ms | Cancel và error phải phân loại |
| `inter_chunk_gap` | Khoảng cách giữa hai content chunks liên tiếp | ms | p99 gaps phản ánh “đứng hình” UX |
| `tokens_out_s` | Token output từ model theo số token xác thực của provider | tokens/s | Không dùng số SSE chunks thay token |
| `success_rate` | Good requests / total offered requests | % | Định nghĩa “good” theo contract, không chỉ HTTP 200 |
| `cancel_rate` | Streams bị hủy theo bên/client/server | % | Không tự coi là thành công |
| `queue_wait` | Thời gian chờ worker/scheduler/connection/DB pool | ms | Cần instrument cụ thể |
| `bytes_out_s` | Bytes nội dung/transport qua mạng | B/s | Bao gồm overhead SSE/JSON khi so transport |
| `cost_per_success` | Chi phí model/infra / successful verified request | tiền/request | Nếu có số liệu nguồn, không tự suy |

### 4.1. Phân vị phải có tập mẫu và cửa sổ

`p95=1200ms` chỉ có nghĩa nếu người đọc biết:

- Workload là gì; bao nhiêu concurrent clients và arrival rate?
- Số mẫu, thời gian đo, warm-up?
- `p95` tính end-to-end hay tool-only, chỉ successes hay cả timeouts?
- Lấy trên **mọi requests thực nhận**, hay chỉ requests kết thúc?
- Histograms có bucket phù hợp không? Percentile được tính per pod hay đã gộp?

Không lấy average latency thay cho p95/p99, vì hàng đợi thường làm **đuôi độ trễ** tăng mạnh trước khi trung bình trở nên đáng lo.

## 5. TTFB khác TTFC, TTFT và time to last response

Các từ “first token” và “first byte” dễ bị trộn:

```text
T0 — Load generator gửi request
T1 — HTTP headers / byte đầu tiên
T2 — SSE event đầu tiên (có thể chỉ keepalive)
T3 — ChatModel trả delta có nội dung hiển thị đầu tiên
T4 — User nhận đoạn nội dung ý nghĩa đầu tiên (TTFC)
T5 — ChatModel kết thúc / final content
T6 — HTTP response/SSE stream hoàn tất đúng cách
```

- **TTFB** thường được load tool đo đến phản hồi HTTP sớm nhất; SSE handshake có thể làm nó rất thấp dù model chưa trả chữ nào.
- **TTFT** (time to first token) cần định nghĩa token **từ model provider**, thường nên đo tại model boundary; một chunk không nhất thiết là một token.
- **TTFC** là time to first content người dùng thực nhận (không tính header, heartbeat, “đang suy nghĩ...” không phải dữ liệu trả lời).
- **Time to last content** đo nội dung cuối; **stream complete time** đo terminal signal/HTTP kết thúc; hai giá trị có thể khác nhau.

Đối với model đang gọi tool trước khi viết câu trả lời, TTFC có thể **bằng hoặc cao hơn** latency tool-call + model round tiếp theo. Vì vậy streaming không bảo đảm TTFC giảm so với non-streaming trong một luồng chỉ cần dữ liệu từ tool.

### 5.1. Cách tính stream quality

Nên ghi ít nhất:

```text
streamStarted
streamFirstResponseByte
streamFirstSseEvent
streamFirstNonEmptyContent
streamLastContent
streamTerminalSignal (COMPLETE / ERROR / CANCEL)
bytes/chunks/count
maxGapBetweenContentChunks
```

Nếu response có 50 heartbeats nhưng không có nội dung rồi timeout, test phải báo **failure/no first content**, không coi là thành công “TTFB=10ms”.

## 6. Throughput, concurrency và Little’s Law

Trong trạng thái tương đối ổn định, Little’s Law:

```text
L = λ × W

L = số yêu cầu trung bình đang trong hệ thống
λ = throughput hoàn tất trung bình (requests/s)
W = thời gian trung bình mỗi yêu cầu ở trong hệ thống (s)
```

**Ví dụ giả lập**, nếu throughput hoàn tất = 40 req/s và thời gian trung bình = 0,5 s, `L ≈ 20` requests in-flight. Nếu đến 80 req/s trong khi capacity hoàn tất giữ ở 40 req/s, hàng đợi sẽ tăng hoặc hệ thống bắt đầu từ chối/timeout; không thể dùng công thức steady-state như thể backlog tăng mãi mà không có hậu quả.

Đối với streaming dài, `W` có thể bao gồm nhiều giây mở kết nối; vì vậy `in_flight streams` cao **không** đồng nghĩa CPU cao. Ngược lại, một server ít active streams vẫn có thể nghẽn model provider hoặc một connection pool.

### 6.1. Goodput quan trọng hơn raw RPS

`goodput` = số requests **hoàn tất đúng nghiệp vụ** / giây dưới giới hạn SLO. Một hệ thống có RPS cao nhưng 30% HTTP 429, 10% timeouts hoặc trả thiếu dữ liệu không đạt yêu cầu. Cần đo:

- Successful verified responses.
- Errors theo lớp `401/403/429/5xx/MCP isError/schema`.
- Requests bị drop hoặc client hủy.
- Requests hoàn tất **trong SLO**.
- Các lệnh ghi có side effects được xác minh an toàn.

## 7. Phương pháp load: closed-loop và open-loop

| Loại | Cách sinh request | Dùng để |
|---|---|---|
| **Closed-loop** | Một virtual user gửi request mới **sau khi** request trước hoàn tất | Benchmark concurrency, saturation và tài nguyên |
| **Open-loop** | Gửi theo arrival schedule độc lập với completion (ví dụ 5→20→50 RPS) | Đo khả năng giữ SLO khi nhu cầu thị trường cố định |
| **Step/ramp** | Tăng arrival rate hoặc số VUs theo các mức | Tìm knee/breakpoint |
| **Spike** | Tăng đột ngột rồi giảm | Kiểm queue/backpressure/recovery |
| **Soak** | Giữ tải lâu với cùng workload | Tìm memory/thread/socket leak |
| **Failure-injection** | Thêm latency, 429/503, drop SSE giữa tải | Đo resilience + badput |

**Coordinated omission:** Nếu load generator đợi request chậm hoàn tất mới gửi request tiếp theo, nó có thể **giảm nhu cầu đúng lúc hệ thống nghẽn**, làm phân vị trông tốt giả. Vì thế khi kiểm SLO tại offered load cố định, dùng **open-loop arrival rate** hoặc công cụ có cơ chế hiệu chỉnh; thống kê cả scheduled-but-not-started/queued/dropped requests.

### 7.1. Sắp xếp thí nghiệm công bằng

- Cùng prompt/tool arguments, dữ liệu, số MCP tools có thể nhìn thấy.
- Cùng model thật hoặc fake model deterministic cho các mode.
- Cùng số replicas, CPU/memory limits, DB/pool settings và transport.
- Cùng warm-up, collection window và scheduler/resource quota.
- Đổi **một biến mỗi lần**: sync vs async client, sync vs async server, ChatClient call vs stream.
- Chạy lại nhiều lần, báo spread/interval thay vì một giá trị độc nhất.
- Không so “ASYNC với cache nóng” với “SYNC với cache lạnh”.

## 8. Kịch bản workload phải đại diện luồng MCP thật

Nên định nghĩa workload fixtures trước khi đo:

| ID | Tác vụ | MCP behavior | Mục tiêu |
|---|---|---|---|
| W0 | `ping`/no-op | 0 tool, 1 response | Baseline host/model overhead |
| W1 | `get_order_status` | 1 tool, JSON nhỏ, IO 50ms fixture | So queue, overhead call |
| W2 | `get_policy` | 1 tool, CPU parsing nhỏ | So CPU serialization |
| W3 | Hai tools đọc độc lập | 2 calls trong cùng lượt model | Kiểm parallel vs sequential |
| W4 | `search_products` | JSON lớn, 100KB–1MB fixture | Network/serialization/memory |
| W5 | Tool chậm | 1 call, IO 1–3s fixture | Tail latency và fairness |
| W6 | `get_order_status` rồi model round 2 | 1 tool + 2 model rounds | E2E ChatClient latency |
| W7 | Streaming nhiều chunks | Flux content 50–200 chunks | TTFC, gaps, cancel |
| W8 | Long-lived listen | MCP catalog/listen stream | Socket/connection occupancy |
| W9 | Tool thất bại | Tỷ lệ 429/503/timeouts cố định | Error budget/retry overhead |
| W10 | Multi-tenant | Nhiều actor scopes, per-request listing | Isolation và caching fairness |

Tất cả kích thước/độ trễ là **dữ liệu giả lập để tạo workload**, không phải kết quả benchmark hay SLO mặc định.

### 8.1. Cần cả service-only và E2E

**Service-only benchmark** trả JSON deterministic từ MCP Server, không gọi LLM thật. Nó giúp biết bottleneck ở transport/DB.

**E2E benchmark** đi qua `ChatClient` với model và prompt. Một model thật có nondeterminism, shared rate limits và token cost; nếu không điều khiển được, dùng scripted ChatModel cho benchmark nội bộ và đo riêng model provider dưới tải được phép.

Không trộn results của hai nhóm vào cùng một bảng kết luận “ASYNC tăng x%” nếu workloads khác nhau.

## 9. Khóa điều kiện môi trường và ma trận chạy

Một run record cần có:

```yaml
# Ví dụ metadata do nhóm benchmark tự ghi, KHÔNG phải file Spring AI.
runId: bench-2026-11-28-a
environment: staging
springAiBom: "<pinned-version>"
mcpJavaSdk: "<pinned-version>"
mcpProtocolRevision: "2025-11-25"
transport: STREAMABLE_HTTP
clientType: SYNC
serverType: SYNC
hostApiMode: CALL
hostReplicas: 2
serverReplicas: 2
cpuLimit: "2 vCPU / pod"
memoryLimit: "1 GiB / pod"
jdk: "Java 21"
modelMode: SCRIPTED
dataset: "orders-fixture-v1"
workloadId: W6
arrivalMode: OPEN_LOOP
offeredRps: 20
warmUpSeconds: 60
steadySeconds: 180
authScope: "tenant-read"
```

Bản ghi là **mẫu kế hoạch**, không chứng minh run đã diễn ra.

### 9.1. Những biến thường làm benchmark mất tính so sánh

- Host A dùng JDK 17, B dùng JDK 21/virtual threads.
- Một server chạy trên máy phát tải, server khác chạy xa một region.
- HTTP/1.1 keep-alive khác HTTP/2 multiplexing, DNS/TLS handshake khác.
- MCP legacy dùng một session, modern dùng `PER_REQUEST` và re-list tools mỗi request.
- DB/cache có lượng dữ liệu hoặc hit ratio khác.
- Model thật đổi routing/config/context window/billing quota.
- Load generator thiếu CPU, tự gây queue và báo sai hệ thống là chậm.
- Probe/tracing bật verbose/100% sampling cho một mode, tắt cho mode khác.

## 10. Ma trận benchmark cân bằng: SYNC / ASYNC / streaming

| Run | MCP Client | MCP Server | Host API | Workload | Đang đo chính |
|---|---|---|---|---|---|
| A1 | SYNC | SYNC | direct MCP SDK | W1 | Baseline blocking |
| A2 | ASYNC | SYNC | direct MCP SDK | W1 | Khả năng chịu nhiều in-flight IO |
| A3 | SYNC | ASYNC | direct MCP SDK | W1 | Server scheduling/DB |
| A4 | ASYNC | ASYNC | direct MCP SDK | W1/W3 | Non-blocking phần SDK |
| B1 | SYNC | SYNC | `ChatClient.call()` | W6 | E2E blocking |
| B2 | ASYNC | ASYNC | `ChatClient.call()` | W6 | ASYNC qua ToolCallback blocking bridge |
| B3 | SYNC | SYNC | `ChatClient.stream()` | W6/W7 | TTFB/TTFC/gaps |
| B4 | ASYNC | ASYNC | `ChatClient.stream()` | W6/W7 | Stream + async SDK, vẫn có blocking boundary |
| C1 | same type | same type | HTTP SSE transport vs JSON | W1/W8 | Chi phí transport, không phải model streaming |

Không ép tất cả tổ hợp vào một Spring Boot application: Spring AI MCP Client starter **không hỗ trợ trộn SYNC và ASYNC clients trong cùng cấu hình**. Chạy qua các deployments/config profiles tương đương. Với server, SYNC/ASYNC registrations cũng phải đúng loại handler; một server ASYNC không tự đăng ký các annotated sync methods.

### 10.1. Một phương án tốt hơn sáu benchmark “lẫn trục”

Đầu tiên chọn *protocol/transport cố định*, ví dụ legacy Streamable HTTP, chỉ đổi `client.type`. Sau đó chọn một host cố định, chỉ đổi `server.type`. Cuối cùng chọn cùng client/server tốt nhất trong từng thử nghiệm, so `call()` và `stream()`. Như vậy kết luận dựa trên từng biến, không nhập nhằng năng lực của transport với UI streaming.

## 11. Cấu hình Spring AI MCP Client được đo

Ví dụ **client SYNC, legacy Streamable HTTP**:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 5s
        toolcallback:
          enabled: true
        streamable-http:
          connections:
            orders:
              url: https://mcp-staging.example.com
              endpoint: /mcp
```

Đổi `type: ASYNC` ở deployment thứ hai, giữ nguyên các biến khác. Cả hai nên dùng Spring AI MCP Client starter tương ứng (JDK HTTP hoặc WebFlux transport), nhưng **không tự đổi starter khi chỉ benchmark client type**.

Theo tài liệu Spring AI 2.1:

- `spring.ai.mcp.client.type=SYNC` là default; không trộn cả hai types trong cùng starter.
- `request-timeout` mặc định **20s**, đo một MCP exchange, không phải total chat deadline.
- `spring-ai-starter-mcp-client-webflux` khuyến nghị cho WebFlux HTTP transport với legacy SSE/Streamable HTTP; chọn starter là biến kiểm thử riêng.
- `ToolCallbackProvider` không tự được gắn vào mọi `ChatClient`.
- Auto-configured legacy `McpSyncClient`/`McpAsyncClient` có vòng đời application-scoped, thường dùng chung giữa requests.

### 11.1. Modern cần một thí nghiệm khác

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        request-timeout: 5s
        modern:
          call-timeout: 12s
          unreachable-cool-down: 30s
        streamable-http:
          connections:
            orders:
              url: https://mcp-staging.example.com
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

Modern `2026-07-28` stateless không có `initialize`. `PER_REQUEST` tạo client khi resolve tools; default client scope là PER_REQUEST trong Spring AI 2.1. Benchmark **cold/warm tool listing**, cache `ttlMs`/`cacheScope`, `SHARED` cho service identity và `CUSTOM` theo actor như **những cấu hình khác nhau**, không coi chúng giống legacy.

MCP Java SDK modern phải thuộc dòng `2.2.0` trở lên theo tài liệu; versioned API là `io.modelcontextprotocol.modern`, không copy type legacy. Không chuyển sang modern chỉ để “tăng hiệu năng” nếu server/client chưa hỗ trợ đủ hoặc có thay đổi security behavior.

## 12. MCP Server SYNC/ASYNC: thực sự đang chạy handler nào?

Ví dụ server dùng WebMVC Streamable HTTP:

```yaml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        protocol: STREAMABLE
        type: SYNC
        streamable-http:
          mcp-endpoint: /mcp
```

Deployment ASYNC đổi `type: ASYNC` và **phải cung cấp handlers tương ứng**. Theo Spring AI MCP Server Boot Starter:

- Server `SYNC` đăng ký **synchronous** annotated methods; async methods bị bỏ qua.
- Server `ASYNC` đăng ký **asynchronous/reactive** tool specifications; sync methods bị bỏ qua.
- Dùng Spring MVC/WebFlux thay đổi transport/web server execution model; đo biến đó riêng.

**Không thể đánh giá ASYNC bằng cách giữ nguyên một handler JDBC blocking rồi bọc `Mono.just(service.blockingCall())` và nghĩ rằng đã non-blocking.** Nếu dùng JDBC, xử lý offload có giới hạn hoặc so với R2DBC dưới workload tương đương. Một thay đổi từ JDBC sang R2DBC là biến khác ngoài `server.type`.

### 12.1. Cần test catalog trước khi benchmark

Trước mỗi run gọi `tools/list` để kiểm đúng tools tồn tại. Nếu đổi server `type` mà annotated methods không phù hợp, catalog có thể rỗng; throughput “cao” vì không gọi tool thật là kết quả vô nghĩa. Kiểm tool result/schema/record permissions trước khi phát tải.

## 13. Direct MCP SDK benchmark: thế nào là phép thử phù hợp?

Ở tầng **SDK trực tiếp**, test harness phải tạo client/transport đúng revision và gọi `tools/call` với arguments giống nhau. Với legacy:

```java
// Legacy SDK, skeleton; cần tạo và initialize client thật đúng BOM.
McpSchema.CallToolRequest request =
    McpSchema.CallToolRequest.builder("get_order_status")
        .arguments(Map.of("orderId", "DH-42"))
        .build();

long t0 = System.nanoTime();
McpSchema.CallToolResult result = syncClient.callTool(request);
long elapsedNanos = System.nanoTime() - t0;

assertFalse(Boolean.TRUE.equals(result.isError()));
metrics.recordToolLatency("orders", "SYNC", elapsedNanos);
```

Với legacy async SDK, lời gọi có dạng reactive:

```java
// Legacy SDK async skeleton: callTool trả Mono<CallToolResult>
// trong dòng SDK phù hợp, không block() trong event loop.
Mono<McpSchema.CallToolResult> resultMono =
    asyncClient.callTool(request);

Mono<McpSchema.CallToolResult> measured =
    Mono.defer(() -> {
        long t0 = System.nanoTime();
        return resultMono.doOnSuccess(result ->
                metrics.recordToolLatency(
                    "orders", "ASYNC", System.nanoTime() - t0));
    });
```

**Hai đoạn là skeleton**, imports/fixtures/transport và subscriptions phải được bổ sung. Vì `Mono` là cold publisher ở nhiều SDK paths, tạo mà không subscribe **không thực hiện gọi**. Đo từ subscription (hoặc thời điểm arrival, tùy metric), không từ lúc khởi tạo object `Mono`.

### 13.1. Không dùng `.block()` làm benchmark async không chặn

Đo:

```java
asyncClient.callTool(request).block();
```

chủ yếu đo đường **async-then-block** trên thread hiện tại. Nó có thể hữu ích để đánh giá bridge, nhưng không chứng minh async concurrency/scalability. Với direct SDK async benchmark, dùng `flatMap(..., concurrency)`/`StepVerifier` hoặc load harness subscribe đầy đủ và giới hạn `maxConcurrency`.

## 14. ChatClient benchmark: bắt đầu và kết thúc call thật

Đo `ChatClient.call()`:

```java
long start = System.nanoTime();

String content = chatClient.prompt()
    .user("Tra cứu đơn DH-42 và chính sách đổi trả.")
    .call()
    .content();

long elapsed = System.nanoTime() - start;
if (content == null || content.isBlank()) {
    throw new IllegalStateException("Empty verified response");
}
metrics.recordE2e(elapsed, "call");
```

Với `ChatClient.stream()`:

```java
Flux<String> source = chatClient.prompt()
    .user("Tra cứu đơn DH-42 và chính sách đổi trả.")
    .stream()
    .content();

// Đây mới là publisher description.
// Nếu không subscribe/consume, không có phép đo hoàn tất.
String fullAnswer = source.collectList()
    .map(chunks -> String.join("", chunks))
    .block();
```

**Không dùng** `collectList().block()` trong WebFlux event loop cho production: đây là ví dụ harness ngoài thread event loop để so **total completion**. Muốn đo streaming perception, phải ghi thời điểm từng chunk, terminal signal và cancellation thay vì chỉ thu chuỗi cuối.

### 14.1. Kết quả từ streaming không mặc nhiên xác minh thành công

Một stream có thể:

- Bắt đầu gửi nội dung nhưng sau đó lỗi khi gọi tool.
- Kết thúc sớm vì client cancel.
- Chỉ có heartbeats rỗng.
- Bị proxy buffer rồi trả một lần, mất lợi ích streaming.

Kiểm `response final status + expected content/tool evidence`, không tính `HTTP 200` ngay khi SSE headers được gửi là completed request.

## 15. Spring AI ToolCallback là điểm chặn quan trọng

Trong Spring AI 2.1, với modern MCP connections:

- `ToolCallbackProvider.getToolCallbacks()` có thể phải gọi `tools/list`; hành vi này **blocking** dù type ASYNC.
- Model tool calls được thực thi thông qua `ToolCallback`, hợp đồng blocking; ASYNC client **không tự chuyển tool callback thành non-blocking end-to-end**.
- Nếu resolve tools trên **WebFlux event loop**, starter có thể ném `IllegalStateException` trước khi gửi MCP request.
- `ChatClient.stream()` thường resolve tools ở thread nơi `stream()` được gọi; tool execution diễn ra sau trên Reactor scheduler, có thể không thấy ThreadLocal principal.

Cách offload điểm resolve tool được tài liệu hướng dẫn:

```java
Flux<String> answer = Flux.defer(
        () -> chatClient.prompt(question).stream().content())
    .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` có **giới hạn thread và queue**, không biến blocking code thành non-blocking; khi bão hòa, độ trễ chuyển sang **scheduler wait**. Trước benchmark, kiểm cấu hình số threads, pending queue và độ dài request; không dùng scheduler vô hạn hoặc `Schedulers.parallel()` cho blocking IO.

### 15.1. Vì sao benchmark ASYNC client có thể không tăng goodput?

Nếu 60% tổng thời gian là LLM provider, 30% chờ MCP tool IO nhưng adapter vẫn block worker, 10% serialization, thì đổi client SDK type có thể **không cải thiện rõ** end-to-end latency. Trong trường hợp workload IO-bound và xử lý trực tiếp bằng reactive MCP client, ASYNC có thể giảm số threads bị chiếm khi có nhiều in-flight calls — nhưng hiệu quả phải đo, không suy từ tên API.

## 16. Streaming của ChatClient khác streaming của MCP transport

Đây là nhầm lẫn thường xuyên nhất khi thiết kế test.

| Luồng | Ai phát dữ liệu? | Giao thức | Dùng để đo |
|---|---|---|---|
| `ChatClient.stream().content()` | ChatModel/host trả delta cho ứng dụng | Reactor `Flux`, host có thể phơi qua SSE HTTP | TTFC, content gaps, UX |
| MCP Streamable HTTP response | MCP Server gửi JSON-RPC response hoặc request-scoped SSE events | HTTP POST + JSON/SSE | MCP response/notification latency |
| MCP legacy GET listen/SSE | MCP Server gửi server events | SSE stream (khi hỗ trợ) | Open connections, event delivery |
| MCP modern `subscriptions/listen` | Server phát catalog-change notifications qua listen stream | Long-lived connection | Reconnection/resource occupancy |
| MCP progress notifications | Tool/server báo tiến độ khi có capabilities | MCP notifications | Progress gap, không phải final tool result |
| HTTP response streaming | Spring Boot host trả SSE chunks cho browser | HTTP text/event-stream | User-perceived TTFC |

**Không suy** rằng tool `tools/call` trả 100 “tokens” chỉ vì MCP response là `text/event-stream`. MCP SSE events có thể chứa thông báo/JSON-RPC responses, không phải token model. Ngược lại, ChatClient stream có thể gửi token mà MCP tool gọi trước đó đã chạy **đồng bộ**.

### 16.1. Legacy vs modern streaming

Legacy `2025-11-25` Streamable HTTP có thể dùng POST trả `application/json` hoặc SSE, có session/correlation, và có thể hỗ trợ resume bằng event ID/`Last-Event-ID`. Ngắt SSE connection **không mặc định hủy operation**; cancellation có thông báo giao thức theo quy định.

Modern `2026-07-28` là stateless, mỗi request mang `_meta`; transport Streamable HTTP có request-scoped SSE cho response và cơ chế cancel/close khác. Không dùng kịch bản reconnect/session của legacy để kết luận modern có cùng overhead hoặc hành vi. Khi so, giữ revision cố định trong một nhóm benchmark.

## 17. Streaming phải đo cả terminal state và backpressure

Một stream có thể tiêu tốn tài nguyên trong lúc:

- Chờ model trả dữ liệu.
- Chờ MCP tool trước model output.
- Chờ proxy flush buffer.
- Consumer đọc chậm.
- Reactor publisher phát nhanh hơn downstream.
- Browser mất mạng mà upstream tool vẫn tiếp tục.

**Backpressure** là cơ chế subscriber báo mức có thể nhận thêm dữ liệu; nó không bảo đảm HTTP client/proxy/model provider có thể tạm dừng ở mọi ranh giới. Nếu dùng `onBackpressureBuffer()` không giới hạn, một subscriber đọc chậm có thể làm heap tăng cho tới OOM.

### 17.1. Cần mô phỏng slow consumer

So các loại clients:

- Fast consumer: đọc chunks ngay khi đến.
- Slow consumer: cố ý đọc 1 chunk mỗi 100–300 ms.
- Disconnect consumer: ngắt kết nối sau 3 chunks.
- Stalled consumer: giữ socket nhưng không đọc.
- Many idle streams: 1.000 connections giả lập nghe nhưng ít events, nếu môi trường staging cho phép.

Đo memory/sockets/open streams/buffered bytes/cancellation propagation, không chỉ p95 latency. Các mức số lượng là **kịch bản đề xuất**, cần tăng giảm tùy capacity và quyền thử tải.

## 18. Reactor instrumentation: first content, last content và cancel

Ví dụ **Spring WebFlux endpoint** cho một host sử dụng `ChatClient`. Trong Spring AI 2.1, tạo Flux với `defer` và `subscribeOn(boundedElastic)` giúp tránh resolve MCP tools trên event loop khi provider có blocking boundary.

```java
@RestController
class AssistantStreamController {

    private final ChatClient chatClient;
    private final MeterRegistry registry;

    AssistantStreamController(ChatClient chatClient,
                              MeterRegistry registry) {
        this.chatClient = chatClient;
        this.registry = registry;
    }

    @GetMapping(
        path = "/api/assistant/stream",
        produces = MediaType.TEXT_EVENT_STREAM_VALUE
    )
    Flux<ServerSentEvent<String>> stream(
            @RequestParam String question) {

        return Flux.defer(() -> {
            long startNanos = System.nanoTime();
            AtomicBoolean firstContent = new AtomicBoolean(false);

            Flux<String> chunks = chatClient.prompt()
                .user(question)
                .stream()
                .content();

            return chunks
                .doOnNext(chunk -> {
                    if (chunk != null && !chunk.isBlank()
                            && firstContent.compareAndSet(false, true)) {
                        record("app.ai.stream.first_content",
                            System.nanoTime() - startNanos);
                    }
                })
                .doFinally(signal -> {
                    record("app.ai.stream.duration",
                        System.nanoTime() - startNanos);
                    registry.counter(
                        "app.ai.stream.terminal",
                        "signal", signal.name()).increment();
                })
                .map(chunk -> ServerSentEvent.<String>builder()
                    .data(chunk).build());
        }).subscribeOn(Schedulers.boundedElastic());
    }

    private void record(String meterName, long elapsedNanos) {
        Timer.builder(meterName)
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }
}
```

**Imports lược bỏ**, dựa vào `org.springframework.web.bind.annotation.*`, `org.springframework.http.MediaType`, Reactor, Micrometer `Timer/MeterRegistry`, `AtomicBoolean`, `TimeUnit`. Đây là **minh họa instrumentation tại subscription của app**, không phải đo T0 của browser hoặc thời gian mạng. Để đo TTFC người dùng, load generator cũng phải ghi timestamp ở phía client.

### 18.1. Ba điều cần sửa trước production

1. Không lấy `question` chứa PII làm metric label. Giới hạn request size và xác thực user ở ingress; route GET với query chứa PII có thể vào logs/history — production thường dùng POST và phù hợp contract.
2. Nếu stream kết thúc mà chưa có first content, ghi `no_content`/error riêng, không gán TTFC bằng total duration.
3. `doFinally` có thể nhận `CANCEL`, `ON_ERROR` hoặc `ON_COMPLETE`; **không** gộp tất cả vào success. Ghi output bytes/chunk count riêng và cleanup resources.

### 18.2. Đo khoảng cách giữa chunks

Trong `doOnNext` dùng `AtomicLong lastContentAt`, tính `gap = now - lastContentAt` sau chunk đầu, ghi vào `Timer` custom. Chỉ tính gap giữa **chunks có nội dung**, không giữa SSE heartbeat/keepalive. Nếu nhiều chunks bị proxy gộp, metric ở server và browser có thể khác; nên đo ở cả hai phía.

## 19. Chuẩn hóa cửa sổ đo và tập samples

Một request benchmark nên có:

```text
requestId (trong trace/audit, không dùng làm meter tag)
workloadId = W6
runId
transportRevision
clientType = SYNC / ASYNC
serverType = SYNC / ASYNC
hostMode = CALL / STREAM
arrivalScheduledAt
attemptStartedAt
httpFirstByteAt
firstContentAt
lastContentAt
terminalAt
terminalKind = COMPLETE / ERROR / CANCEL / TIMEOUT
toolCallsLogical
remoteAttempts
modelRounds
inputTokens / outputTokens (nếu provider hỗ trợ)
resultValidated = true / false
```

**Không đặt request ID, user ID, raw order ID hoặc token vào low-cardinality Prometheus tags.** Chúng thuộc trace/audit có phân quyền. Các labels metric nên hạn chế như `workload`, `mode`, `connection` (tập hữu hạn đã duyệt), `result_class`.

Đối với streaming, một sample chưa kết thúc ở cuối benchmark phải được ghi nhận là **censored/in-flight** hoặc timeout theo tiêu chuẩn đo, không loại bỏ im lặng. Nếu chỉ thống kê completed requests, overload có thể trông nhanh hơn thực tế vì các requests lâu còn kẹt chưa xuất hiện trong phân vị.


## 20. Spring AI Observability có sẵn đo được gì?

Theo tài liệu **Spring AI 2.1**, ứng dụng có thể quan sát những lớp sau:

| Observation | Ý nghĩa | Metric còn cần bổ sung |
|---|---|---|
| `spring.ai.chat.client` | ChatClient `call()/stream()`, advisor context | TTFC phía browser, tool discovery |
| `spring.ai.advisor` | Thời gian các advisors | Queue wait/MCP retries |
| `gen_ai.client.operation` | ChatModel operation latency, provider/model | MCP Server latency và model rounds riêng |
| `gen_ai.client.token.usage` | Input/output tokens từ provider (khi có) | SSE chunks, cost per good request |
| `spring.ai.tool` | Thời gian gọi tool trong model interaction | Remote attempts và effects/side effects |
| `http.server.requests` (Spring Boot) | HTTP endpoint latency/status | Số logical MCP calls/request |
| JVM/process/system meters | CPU, heap, GC, threads, file descriptors | First-content perception |

Tên observation bằng dấu chấm trong Micrometer **khác tên export sang Prometheus**: timers có thể thành `_seconds_count`, `_seconds_sum` và `_seconds_bucket` khi bật histogram. Phải đối chiếu `/actuator/metrics` và `/actuator/prometheus` thật, không tự đoán tên metric.

Các tags có ích là `spring.ai.chat.client.stream`, `spring.ai.tool.definition.name`, `gen_ai.request.model`/`gen_ai.response.model`. `spring.ai.tool.call.arguments`, `spring.ai.tool.call.result` và descriptions có thể chứa dữ liệu nhạy cảm: **không export raw content** mặc định.

### 20.1. Trace continuity trên mixed imperative/reactive stack

Tài liệu Spring AI 2.1 ghi nhận tool calling có các đoạn imperative blocking; một số đường streaming có thể làm parent/child spans thiếu hoặc context bị mất khi hop sang scheduler/thread khác. Vì vậy:

1. Không kết luận tool không chạy chỉ vì không thấy child span.
2. Instrument riêng host dispatch, MCP HTTP transport, handler và downstream.
3. Mang correlation qua context/trace headers có policy, không nhét token vào baggage.
4. Kiểm trace continuity trong test `call()` và `stream()`.
5. Đối chiếu spans với metrics và audit, không dựa riêng dashboard.

## 21. Bật Actuator, Prometheus và histogram

Ví dụ Maven dependencies cho môi trường benchmark:

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Ví dụ `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        app.ai.stream.first_content: true
        app.ai.stream.duration: true
        app.mcp.tool.latency: true
  tracing:
    sampling:
      probability: 0.1

spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
    tools:
      observations:
        include-content: false
```

`management.tracing.sampling.probability` chỉ áp dụng khi đã có tracing bridge/exporter phù hợp; ví dụ này không tự bật OTLP. Hãy bảo vệ endpoints Actuator theo Spring Security/network allowlist, **không** công khai toàn bộ metrics/trace data ra Internet.

Để so công bằng, cố định sampling và instrumentation ở mọi mode. Bật 100% tracing, raw prompt logs hoặc CPU profiler ở một run nhưng tắt ở run khác là sai benchmark.

### 21.1. Tại sao cần histogram để tính p95 toàn cluster?

Per-pod p95 không thể lấy trung bình số học thành global p95. Với Prometheus histogram đã cấu hình:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_ai_stream_first_content_seconds_bucket[5m])
  )
)
```

Nếu `_bucket` không tồn tại, kiểm registry/histogram/labels trước. `_seconds_sum / _seconds_count` là **mean**, không phải p95; completed-only durations có thể bỏ lọt những requests còn kẹt.

## 22. Custom Micrometer timers ở MCP boundary

Những metric như `tools/list` latency, client retry attempts, HTTP pool wait và TTFC thường cần tự đo tại điểm quan sát phù hợp:

```java
@Component
public class McpPerformanceMeters {

    private final MeterRegistry registry;

    public McpPerformanceMeters(MeterRegistry registry) {
        this.registry = registry;
    }

    public void completedTool(
            String connectionName,
            String resultClass,
            long elapsedNanos) {
        Timer.builder("app.mcp.tool.latency")
            .tags("connection", connectionTag(connectionName),
                  "result", resultClass)
            .publishPercentileHistogram()
            .register(registry)
            .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void transportAttempt(String connection, String outcome) {
        registry.counter(
            "app.mcp.remote.attempts",
            "connection", connectionTag(connection),
            "outcome", outcome
        ).increment();
    }

    private String connectionTag(String value) {
        return switch (value) {
            case "orders" -> "orders";
            case "policy" -> "policy";
            default -> "other";
        };
    }
}
```

**Cần phân biệt:** Nếu `transportAttempt` được gọi một lần ở `ToolCallback`, nó đo **logical tool call**; không thấy retries ẩn bên trong transport. Muốn đo attempts, đặt instrumentation tại lớp HTTP/MCP client thực sự phát request. Danh sách connection tags là tập hữu hạn, tránh metrics cardinality bùng nổ.

### 22.1. Không cộng durations chồng lấn

Một user request có thể chứa hai tools chạy song song. Tổng durations của `toolA` và `toolB` có thể lớn hơn wall-clock E2E; muốn phân tích critical path, xét **max của các đoạn song song cộng chi phí orchestration**, không cộng trực tiếp spans như pipeline tuần tự.

Nên đo riêng `queue_wait`, `tool_discovery`, `model_round_1`, `mcp_tool_dispatch`, `model_round_2` và `serialization`. Phần không có span nên ghi là **unattributed time**, không tự đổ cho model.

## 23. Load test non-streaming bằng k6

Đo HTTP API host `POST /api/assistant/query` trả JSON đầy đủ, **không** gọi MCP protocol trực tiếp từ k6 trong ví dụ này:

```javascript
import http from "k6/http";
import { check } from "k6";
import { Rate, Trend } from "k6/metrics";

const success = new Rate("app_verified_success");
const latency = new Trend("app_verified_latency", true);

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 20,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 50,
      maxVUs: 120
    }
  },
  thresholds: {
    app_verified_success: ["rate>0.99"],
    app_verified_latency: ["p(95)<1500"]
  }
};

export default function () {
  const url = (__ENV.BASE_URL || "http://127.0.0.1:8080")
      + "/api/assistant/query";
  const payload = JSON.stringify({
    workloadId: "W6",
    question: "Tra trạng thái DH-42."
  });
  const res = http.post(url, payload, {
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + (__ENV.TEST_TOKEN || "")
    },
    tags: { workload: "W6", mode: "CALL" },
    timeout: "15s"
  });

  let ok = false;
  if (res.status === 200) {
    try {
      const data = res.json();
      ok = data.verified === true
          && typeof data.answer === "string"
          && data.answer.length > 0;
    } catch (_) {
      ok = false;
    }
  }
  success.add(ok);
  if (ok) latency.add(res.timings.duration);
  check(res, { "expected response class": r =>
      r.status === 200 || r.status === 429 || r.status >= 500
  });
}
```

Đây là **harness mẫu**; `data.verified` là field của API ứng dụng phải được định nghĩa/triển khai. `rate=20`, thresholds và durations là kịch bản minh họa, **không phải số đo**. Token dùng biến môi trường test, không commit credentials. Chạy trên staging được phép, không bắn tải vào dịch vụ bên thứ ba trái chính sách.

**Bẫy phân vị:** `app_verified_latency` chỉ lấy các success samples. Khi overload, nhiều requests timeout bị loại khỏi latency metric, khiến p95 của successes trông tốt hơn. Phải báo riêng **offered RPS, error/timeout rate, dropped requests và goodput**, không chỉ p95 successes.

### 23.1. Không dùng một metric HTTP mặc định làm TTFC streaming

K6 `http_req_duration`/`http_req_waiting` không tự parse từng SSE event để xác định **first meaningful content**. Với stream dài, một HTTP call có thể giữ mở nhiều giây và TTFB có thể chỉ là headers. Cần một load generator **đọc incremental SSE** để đo TTFC.

## 24. Thiết kế SSE-aware streaming load generator

Một stream load generator (Java/Node/custom script) cần:

```text
onRequestStart:
  T0 = monotonicClock.now()
  firstContent = null
  previousContent = null
  terminal = null

onResponseHeaders:
  validate status + Content-Type=text/event-stream

onBytesReceived:
  decode UTF-8 incrementally (multibyte có thể bị tách)
  parse SSE fields data:, event:, id:, retry:, comment
  buffer multiline data of one event
  onCompletedEvent:
    classify HEARTBEAT / METADATA / CONTENT / TERMINAL
    if CONTENT with nonempty meaningful text:
      firstContent ||= now
      record interChunkGap if previousContent != null
      previousContent = now

onTerminal:
  record COMPLETE / ERROR / CANCEL / TIMEOUT
  validate expected output and evidence
  record total duration, bytes, chunk count
```

Test parser trước benchmark bằng fixture gửi: heartbeat rỗng; content đầu; `data:` nhiều dòng; UTF-8 multibyte bị tách; SSE không có final event; HTTP 429 trước stream; client cancel sau N events; slow consumer. **Đừng** coi mọi `data:` là token model, vì sự kiện có thể là metadata, progress hoặc JSON payload ứng dụng.

## 25. Quy trình benchmark có kiểm soát

1. **Correctness preflight:** Tools đúng, auth/tenant đúng, kết quả hợp schema, streaming hoàn tất, không có tool vô tình bị bỏ đăng ký vì type mismatch.
2. **Cold start riêng:** Đo process spawn, initialize legacy hoặc modern first call, TLS/DB/tool discovery. Không trộn với steady state.
3. **Warm-up:** JIT, connection pools, caches và model fixtures cùng điều kiện cho các modes.
4. **Steady load:** Tăng offered RPS theo các bước, ghi E2E p50/p95/p99, TTFC, goodput, failures, CPU/memory/queues.
5. **Spike:** Tăng tải đột ngột rồi giảm, kiểm 429/backpressure, recovery, timeout và fairness.
6. **Soak:** Giữ tải đủ lâu để phát hiện heap, threads, sockets, stream subscriptions hoặc connection leak.
7. **Failure injection:** Tool chậm/429/503, DB pool cạn, disconnect SSE, model provider timeout, tool catalog refresh.
8. **Repeat:** Chạy nhiều lần/đảo thứ tự để giảm bias do GC, cache, VM thermal và network variance.

Với mọi bước, ghi offered load và số dropped/censored requests. Không “làm đẹp” p95 bằng cách lọc timeouts rồi bỏ qua error budget.

## 26. Đo tài nguyên ở cả bốn lớp

| Tín hiệu | Host ChatClient | MCP Client/transport | MCP Server | Backend/model |
|---|---|---|---|---|
| CPU/CPU throttling | Prompt/JSON mapping | Codec/TLS | Tool handler | DB/inference |
| Threads | Servlet + Reactor scheduler | Blocking bridge | Executors | DB workers |
| Heap/GC | Chat context/chunks | HTTP/SSE buffers | JSON output | Cache |
| Connections | Browser SSE | HTTP pool/socket | Accepted sockets | DB pool |
| Queue wait | boundedElastic/host ingress | Pending HTTP acquire | Handler executor | Model/DB queue |
| Network | SSE output | MCP JSON-RPC | Egress | Downstream |
| Errors | Host timeout/429 | Connect error | JSON-RPC/isError | Rate limit/DB errors |

CPU thấp nhưng p95 cao có thể do chờ model/provider, connection pool hoặc DB locks. Nhiều active SSE sockets không nhất thiết CPU cao. Cần ghép signals để tìm bottleneck thay vì suy “async không giúp” từ một metric.

### 26.1. Dấu hiệu thường gặp

```text
p95 E2E tăng
  + CPU throttling tăng        → CPU bound/pods
  + boundedElastic pending ↑   → blocking bridge/scheduler
  + DB connection pending ↑    → DB pool/slow queries
  + active SSE sockets ↑       → slow consumers/leaks
  + provider 429 ↑             → quota/rate limit
  + GC pauses/heap ↑           → buffering/context/memory
```

## 27. Threads, event loop, virtual threads và backpressure

**SYNC trên MVC** có thể chiếm worker threads khi chờ MCP/DB. Đo thread occupancy/queue. **ASYNC reactive** có thể giữ nhiều in-flight IO với ít threads chờ nếu đường IO là non-blocking thật; nhưng một `.block()` hoặc JDBC blocking trong Netty event loop vẫn làm nghẽn.

**JDK 21 virtual threads** là phép thử riêng cho blocking-style code: chúng có thể cải thiện khả năng chịu concurrent waits trong một số trường hợp, không tự tăng quota model hay tốc độ DB, và phải kiểm pinning/resource constraints. Đừng trộn bật virtual threads với đổi MCP `type` rồi quy kết cải thiện cho ASYNC.

**Backpressure** từ Reactor không tự lan đến mọi HTTP proxy/model provider. Dùng `onBackpressureBuffer()` không giới hạn có thể làm heap phình đến OOM. Đo số buffered events, queue depth, slow-consumer gaps và cancellation. `Schedulers.boundedElastic()` không vô hạn: khi thread/queue bão hòa, workload chuyển sang đợi scheduler, vì vậy timer bắt đầu từ `MCP send` có thể bỏ mất thời gian chờ.

## 28. Connection pooling và transport overhead

Kiểm riêng:

- HTTP/1.1 keep-alive vs HTTP/2 multiplexing.
- TLS handshake, DNS lookup, reusable connections và pending acquire.
- Proxy buffering/SSE flush, response compression và timeouts.
- Kích thước JSON Schema/tool results, số bytes in/out.
- `stdio` subprocess spawn, OS pipes, stdout JSON-RPC framing, stderr logs.
- Modern client object creation, shared transport/pool, `PER_REQUEST` vs `SHARED`/`CUSTOM` scope.
- Tool catalog `tools/list` frequency, `ttlMs`/`cacheScope`/`listen` và cache invalidation.

**Không so local `stdio` và remote HTTPS rồi kết luận “stdio nhanh hơn SYNC”**: khác network/topology. **Không so modern `PER_REQUEST` re-list mỗi request với `SHARED` cache nóng rồi quy sự khác biệt hoàn toàn cho MCP protocol**. Tách cold/warm discovery và security constraints; không dùng cache sai user để đạt điểm cao.


## 29. Kết quả mẫu phải để trống cho đến khi thật sự đo

Một báo cáo phải có bảng **cùng workload/hardware/transport/model và offered arrival rate**:

| Chỉ số | SYNC + call | ASYNC + call | SYNC + stream | ASYNC + stream |
|---|---|---|---|---|
| Offered RPS | — | — | — | — |
| Goodput verified req/s | — | — | — | — |
| p95 E2E (ms) | — | — | — | — |
| p99 E2E (ms) | — | — | — | — |
| p95 TTFC (ms) | N/A | N/A | — | — |
| p99 content gap (ms) | N/A | N/A | — | — |
| Error/timeout/cancel % | — | — | — | — |
| MCP tools/list req/s | — | — | — | — |
| Logical MCP calls/s | — | — | — | — |
| Remote attempts/s | — | — | — | — |
| Host busy threads | — | — | — | — |
| Max active streams | N/A | N/A | — | — |
| Peak heap/GC pause | — | — | — | — |
| Model tokens per good response | — | — | — | — |
| Cost/verified answer | — | — | — | — |

`—` nghĩa là **chưa đo**, không phải 0. Không phát minh số liệu “ASYNC tăng 40% throughput” hoặc “streaming giảm 2 giây” chỉ từ đặc tính thư viện.

### 29.1. Đọc kết quả đúng cách

- `ASYNC` tăng goodput nhưng p95 E2E không đổi có thể là **capacity benefit**, không phải giảm thời gian mỗi request.
- `STREAM` giảm TTFC mà TTLC không đổi là lợi ích **perceived latency**, không phải tổng thời gian ngắn hơn.
- `SYNC` có p99 tốt hơn ở tải thấp nhưng bão hòa sớm là một trade-off hợp lý; cần biểu đồ **latency vs offered load**, không so một điểm.
- Một mode “thành công” nhờ trả lỗi nhanh hơn sẽ có raw RPS cao, **goodput thấp**.
- Một mode có 3000 open streams nhưng active CPU thấp chưa chắc kém nếu sockets/memory/limits vẫn an toàn.
- Nếu p95 tăng vì tool list mỗi request, tối ưu caching đúng quyền có thể hiệu quả hơn đổi WebFlux/ASYNC.

### 29.2. Chọn ngưỡng bão hòa thực dụng

```text
max offered load such that:
  success_rate >= product_SLO
  p95_E2E <= latency_budget
  p99_E2E <= tail_budget
  p95_TTFC <= streaming_budget (if stream)
  timeout_rate <= error_budget
  pending_queue is bounded and stabilizes
  security/tenant isolation is intact
  resources retain safe headroom
```

Các ngưỡng này do **sản phẩm/SRE** chọn dựa trên nhu cầu và phép đo; không dùng ví dụ k6 làm SLO mặc định toàn ngành.

## 30. Streaming không đồng nghĩa tiết kiệm thời gian tổng

MCP tools thường cần dữ liệu trước khi model đưa ra câu trả lời cuối:

```text
Bước 1: model → "cần tool get_order_status"
Bước 2: tools/call → đợi MCP Server
Bước 3: model → nội dung trả lời
Bước 4: host stream → browser
```

Nếu bước 2 mất 2 giây, streaming chỉ có tác dụng ở bước 3–4, không giúp người dùng thấy nội dung xác minh trước khi tool hoàn tất. Host có thể gửi **progress UI** do backend/transport xác thực (“đang tra cứu”) sớm, nhưng đó là **trạng thái tiến độ**, không phải nội dung trạng thái đơn đã xác minh. Khi đo TTFC, tách UI progress indicator khỏi factual content.

**Không tự coi MCP progress notifications là final tool result.** Một progress event có thể đến trước commit, hoàn tất hoặc lỗi; metrics cần phân biệt `progress_event` và `result_verified`.

## 31. Failure injection ở mức tải: phản ứng của SYNC/ASYNC/stream

| Lỗi giả lập | Hậu quả có thể | Assertion |
|---|---|---|
| MCP tool chậm 3s | Busy threads/queue hoặc pending IO tăng | Không vượt total deadline, p99 có giải thích |
| HTTP 429 từ MCP Server | Retries/backoff, goodput giảm | Không retry storm; xử lý phân loại |
| HTTP 503 hoặc server unreachable | Tool tạm không dùng | Không báo nhầm “không có tool” là “không có dữ liệu” |
| HTTP 401/403 | Token/quyền không hợp lệ | Không fallback sang admin token |
| Một browser đọc stream chậm | Buffers/socket occupancy tăng | Giới hạn buffer; không OOM |
| Browser disconnect khi model stream | Cancellation và cleanup | Không giữ unbounded orphan work |
| MCP response đã gửi, client timeout | Tool có thể có side effects | Không tự retry write nếu outcome unknown |
| Proxy buffer SSE | TTFC ở browser tăng dù host emit sớm | So hai đồng hồ host/load |
| DB connection pool thiếu | Queue tăng, thread/IO wait | Nhận diện DB bottleneck |
| Model provider rate limited | Model p95 hoặc 429 tăng | Không suy MCP Server chậm |
| Modern listen reconnect liên tục | Socket/connection churn | Phân biệt listen traffic và tools/call |
| Tool catalog đổi khi đang tải | Cache invalidation/re-list burst | Không expose tool chưa duyệt |
| Two tenants cùng gửi request | Có nguy cơ contention/isolation | Không lộ tool/data; fairness đủ |

Lưu ý: streaming HTTP cancellation không bảo đảm DB transaction hoặc external tool effect đã rollback. Với tool ghi, cần operation ID, idempotency và reconciliation độc lập.

## 32. Timeout, SLO và tool-call budget phải được đồng bộ

Một **kế hoạch giả định**:

```text
User-facing total deadline      = 12s
Reserve for final response      = 2s
MCP request-timeout             = 4s  (một exchange)
MCP transport connect timeout   = 2s
Modern MCP whole-call timeout   = 8s
Allowed model rounds            = 3
Logical tool-call budget        = 5
Remote retry budget             = theo loại tool
```

Không đặt 12s cho **mọi lớp** rồi hy vọng hội thoại luôn dưới 12s. Với streaming còn có TTFC target, idle-gap threshold và absolute stream deadline. Hết timeout của client không tự dừng backend operation.

### 32.1. Tool-call loops và hidden attempts

Spring AI có các giới hạn calls/turn ở những bản hỗ trợ; chúng giúp chặn model loop nhưng **không** tự giới hạn số HTTP retries ẩn bên trong SDK hay số lần model gọi tool từ **những user requests khác nhau**. Đo `logical_tool_calls`, `remote_attempts` và `verified effects` riêng.

### 32.2. Không dùng `timeout` để che bão hòa

Giảm timeout chỉ có thể chuyển slow responses thành errors. Tăng executor threads đôi khi giúp tới một mức, nhưng có thể làm DB contention/CPU context switches xấu đi. Chỉ điều chỉnh sau khi đã xác định bottleneck bằng CPU, queue, pool, tracing và load curves.

## 33. Dashboard tối thiểu và cảnh báo

Một dashboard vận hành nên chia thành bốn nhóm:

**User-facing:** offered rate, goodput, E2E p95/p99, TTFC, TTLC, stream gap, cancel/error rates và SLO burn.

**Spring AI/model:** `spring.ai.chat.client` và `spring.ai.advisor` observations, model rounds, `gen_ai.client.operation` p95, input/output tokens, tool-call count per turn.

**MCP:** per-connection tool-call latency, discovery time, HTTP remote attempts, 401/403/429/503, `CallToolResult.isError`, active sessions/streams, modern listen state và cache scope.

**Resources:** CPU throttling, heap/GC, blocked threads, boundedElastic queue, HTTP/DB pool pending, file descriptors/sockets, ingress/egress bytes.

Một số alert cần kết hợp điều kiện:

- p95 vượt SLO **và** số mẫu đủ trong nhiều cửa sổ.
- Goodput giảm trong khi offered rate không giảm.
- TTFC browser tăng nhưng host TTFC không tăng → kiểm proxy flush/buffering.
- Active streams tăng trong khi completions/cancels giảm → nghi leak/stalled consumer.
- Remote attempts/logical calls tăng đột ngột → retries hoặc reconnect storm.
- Model token cost per verified response tăng khi context/tool catalog phình.

**Không tạo raw prompt, bearer token, mã đơn nhạy cảm hoặc user ID thành labels.** Correlation IDs thuộc tracing/log storage phân quyền, không phải Prometheus high-cardinality series.

## 34. Bài thực hành: benchmark ba kiểu xử lý với MCP Server giả lập

**Mục tiêu:** Xây `orders-benchmark` gồm Spring Boot host, MCP Server và mock downstream có thể thay đổi latency. Dùng test data và model fixture, không tạo side effects thật.

### Phần A — Dựng fixture

1. Tạo MCP Server cung cấp `get_order_status`, `get_policy`, `search_products`.
2. Có cả implementation sync/async đúng API, cùng output schema.
3. Downstream fixture cho phép latency `50/200/800 ms`, xác suất 429/503, size JSON khác nhau.
4. Host tạo endpoint `POST /api/assistant/query` cho `ChatClient.call()` và `POST /api/assistant/stream` cho SSE từ `ChatClient.stream()`.
5. Sử dụng fake/scripted ChatModel để trả chính xác cùng tool calls, và một suite model thật chỉ khi đã được phép chịu tải.
6. Kết nối MCP đúng revision/transport, authentication/tenant scope như production.
7. Khóa Spring AI BOM và MCP Java SDK; lập run manifest theo mục 9.

### Phần B — Instrument

1. Bật Actuator/Prometheus và Spring AI observations.
2. Đo p50/p95/p99 E2E, MCP tool, model rounds, queue wait.
3. Đo TTFB, TTFC, TTLC, content gaps và terminal status tại load generator SSE.
4. Đo remote attempts, `tools/list`, connection pool và modern cache/listen.
5. Đo CPU, RSS/heap, GC, threads, scheduler queues, sockets, DB pool.
6. Bảo đảm tool output/arguments không bị log lộ khi bật tracing.

### Phần C — Chạy ma trận

1. A1–A4: direct MCP SDK SYNC/ASYNC × MCP Server SYNC/ASYNC.
2. B1–B4: `ChatClient.call()/stream()` × MCP Client type ở cùng workload.
3. Warm-up rồi open-loop offered load tăng dần; ở mỗi mức chạy đủ steady duration và ghi tất cả errors.
4. Chạy spike, soak, slow consumer và disconnect tests.
5. Chạy mỗi mode nhiều lần và đảo thứ tự; ghi median/sự phân tán, không chọn “run đẹp nhất”.
6. Nếu bật modern `PER_REQUEST` và sau đó `SHARED`, ghi đó là **thí nghiệm cache/lifecycle riêng** với quyền service identity phù hợp.

### Phần D — Báo cáo

Điền bảng ở mục 29 bằng số liệu thật, gắn dashboard/traces, giải thích bottleneck và xác nhận mọi so sánh có cùng offered load/model/tool fixtures.

**Những câu cần trả lời:**

- Ở workload IO-bound, ASYNC giúp giảm số blocking threads/queue wait không?
- Khi đi qua `ToolCallbackProvider`, mức lợi ích async có giảm do blocking bridge không?
- Streaming thay đổi TTFC ra sao **có tool** so với **không cần tool**?
- p99 tăng nhanh ở ngưỡng offered load nào? Đâu là điểm bão hòa?
- Slow consumer có làm buffer/heap/phân vị của user khác xấu đi không?
- Modern `tools/list` mỗi request có tạo overhead đáng kể và cache có đúng scope không?
- Khi 429/503, goodput/error budget thay đổi thế nào, hệ thống có retry storm không?

### Phần E — Tiêu chí nghiệm thu

| Mục | PASS khi |
|---|---|
| Fair comparison | Khóa biến model/workload/transport/resources |
| Correctness | Goodput chỉ tính responses đã xác minh |
| End-to-end | Có p95/p99, errors/timeouts và offered load |
| Streaming | TTFC thật, heartbeats bị loại, terminal states đúng |
| Async | Không block event loop, nhận diện ToolCallback bridge |
| Bottleneck | Có bằng chứng scheduler/DB/model/CPU hoặc transport |
| Resilience | Có 429/503/disconnect/slow consumer tests |
| Security | Đúng actor/tenant và không lộ credentials |
| Reproducibility | Có manifest, run IDs và kết quả lặp |
| Reporting | Không bịa con số, không gộp p95 sai |

## 35. Những ngộ nhận phổ biến

| Nhận định sai | Lý do | Cách làm đúng |
|---|---|---|
| “ASYNC chắc chắn nhanh hơn” | Có blocking bridge/DB/provider bottleneck | So theo load curves và metrics |
| “`stream()` nghĩa MCP tools cũng stream token” | ChatModel Flux khác MCP SSE transport | Đo mỗi lớp riêng |
| “HTTP 200 tức request thành công” | Stream có thể lỗi giữa chừng | Check terminal state/result |
| “TTFB bằng TTFT” | Headers/heartbeat không phải token | Đo TTFC/TTFT thực |
| “Một SSE event là một token” | Event có thể chứa nhiều tokens/metadata | Dùng provider token metrics |
| “ToolCallback từ ASYNC client là non-blocking” | Adapter có blocking contract | Scheduler/offload và test |
| “1000 active streams = CPU cao” | Có thể idle IO | Đo CPU/sockets/buffers |
| “Average của pod p95 là global p95” | Percentiles không cộng/average được | Histogram aggregation |
| “Chỉ đo completed requests là đủ” | Requests chậm có thể vẫn in-flight | Đếm dropped/censored requests |
| “Tải 1 VU chứng minh SLO” | Closed-loop che coordinated omission | Open-loop workload |
| “Timeout nhỏ hơn tăng throughput” | Có thể tăng error rate | Đo goodput |
| “Unlimited buffer bảo vệ streaming” | Có thể OOM | Bounded backpressure |
| “Tool discovery không tốn thời gian” | Modern per-request có thể list lại | Đo cold/warm/caching |
| “Dùng SHARED cache cho mọi user để nhanh” | Có thể lộ catalog riêng tư | Scope-aware identity |
| “Tăng threads giải quyết mọi nghẽn” | DB/model/rate limit vẫn giữ nguyên | Profiling và rate caps |
| “Tracing không ảnh hưởng phép đo” | Instrumentation có overhead | Cùng sampling/config |
| “Cancel stream tự rollback tool ghi” | Backend có thể đã commit | Idempotency/reconciliation |
| “Một run là bằng chứng đủ” | GC/cache/network noise | Lặp và nêu độ biến thiên |

## 36. Checklist triển khai benchmark

- [ ] Tách rõ MCP Client type, MCP Server type, ChatClient call/stream và transport.
- [ ] Khóa BOM, protocol revision và server/client SDK.
- [ ] Kiểm tools/list và response schema đúng ở mọi mode.
- [ ] Sử dụng cùng workload/model/test data/topology và auth scopes.
- [ ] Có warm-up, cold-start run, steady, spike và soak.
- [ ] Sử dụng open-loop khi kiểm SLO ở offered arrival rate.
- [ ] Đếm goodput verified, errors, timeouts, cancels và dropped requests.
- [ ] Báo p50/p95/p99 E2E, per-tool latency, model time và queue wait.
- [ ] Phân biệt TTFB, TTFT, TTFC, TTLC và terminal completion.
- [ ] Đo TTFC từ phía client SSE-aware, không chỉ host headers.
- [ ] Parser xử lý heartbeat, multiline event, UTF-8 và disconnect.
- [ ] Không gọi `.block()` từ WebFlux event-loop.
- [ ] Quan sát boundedElastic threads/queue và HTTP/DB pool pending.
- [ ] Có CPU/GC/heap/RSS/threads/FDs/sockets/egress metrics theo node.
- [ ] Histogram buckets cho p95/p99 phù hợp và có sample counts.
- [ ] Giữ cùng tracing/sampling; không bật raw prompt/tool content logs.
- [ ] Đo tools/list/cache scope/listen riêng khi dùng modern.
- [ ] Test multi-tenant isolation và quyền truy cập theo request.
- [ ] Có 429/503/timeout/slow consumer/disconnect failure-injection.
- [ ] Bảo đảm load tests không gọi tools ghi vào production.
- [ ] Có run manifest, kết quả lặp và phân tích bottleneck.
- [ ] Không công bố kết quả ước đoán như số liệu benchmark.
- [ ] Chưa chạy vòng Content QA chuyên môn STEP 6 trong nhiệm vụ này.

## Kết luận

Trong `SPRING_AI_MCP`, **đo tải SYNC, ASYNC và streaming** phải bắt đầu bằng việc **tách đúng mô hình lập trình, tầng MCP SDK, host ChatClient và transport**. Chọn MCP Client `ASYNC` không tự làm `ToolCallbackProvider` non-blocking; `ChatClient.stream()` không biến một `tools/call` thành token stream; và TTFB của SSE không đồng nghĩa người dùng đã nhận nội dung có ích.

Kết quả có giá trị khi cùng workload, authentication và điều kiện tài nguyên được so bằng **goodput**, p95/p99, TTFC/TTLC, queue wait, concurrency, CPU/GC/socket usage, token cost và tỷ lệ lỗi. Spring AI Observability/Micrometer là nền tảng, nhưng các chỉ số riêng của MCP tool discovery, transport retry và streaming perception cần instrument thêm.

**Ghi nhớ:** *Chế độ phù hợp là chế độ tạo kết quả đúng và giữ SLO ở tải mục tiêu trong giới hạn tài nguyên/quyền — không nhất thiết là mode có chữ ASYNC hay STREAMING.*

### Tài liệu tham khảo

- [Spring AI 2.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): SYNC/ASYNC, blocking `ToolCallbackProvider`, modern client scopes, timeout và streaming thread.
- [Spring AI 2.1 — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): SYNC/ASYNC handlers và STDIO/WebMVC/WebFlux transports.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `call()`, `stream()`, Reactor/mixed imperative-reactive notes.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics/tracing `spring.ai.chat.client`, `gen_ai.client.operation`, `spring.ai.tool`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool callbacks, advisors và tool budgets.
- [MCP 2025-11-25 — Transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports): Streamable HTTP, stdio, SSE/reconnect/cancel.
- [MCP 2026-07-28 — Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports): stateless transport, metadata, request-scoped SSE.
- [MCP Java SDK — Modern Client](https://java.sdk.modelcontextprotocol.io/latest/client-modern/): transport/client lifecycle, sync/async và timeouts.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer, Prometheus, JVM/HTTP/percentile histograms.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace context/sampling.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): histogram aggregation.
- [Grafana k6 — Executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/): constant-arrival-rate/open-loop.
- [Grafana k6 — Built-in Metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): HTTP timings và custom Trend/Rate.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): scheduler, backpressure và cancellation.

**Ghi chú phiên bản/phạm vi:** Những thuộc tính `spring.ai.mcp.client.modern.*`, `ToolCallbackProvider` blocking và `ChatClient.stream()` mô tả dựa vào tài liệu Spring AI **2.1.0**, cùng MCP legacy `2025-11-25` và modern `2026-07-28`. Ví dụ Java/YAML/k6/PromQL là **mẫu triển khai**, không phải mã đã build hay benchmark đã chạy; người học phải kiểm đúng BOM, SDK và endpoint/test contract của dự án. Bài hoàn thành STEP 4 về nội dung, chưa qua Content QA chuyên môn STEP 6.
