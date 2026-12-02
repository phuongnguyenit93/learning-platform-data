# Triển khai sau gateway hoặc load balancer có hỗ trợ streaming

Một **MCP Server** viết bằng **Spring AI** có thể hoạt động tốt khi MCP Client gọi trực tiếp tới cổng HTTP nội bộ nhưng lại gặp lỗi ngay sau khi được đặt sau **API gateway, reverse proxy, ingress controller hoặc load balancer**. Những sự cố thường gặp gồm: client kết nối được nhưng không nhận sự kiện SSE cho tới khi request kết thúc; stream bị cắt sau thời gian idle; client nhận **Mcp-Session-Id** từ node A nhưng lời gọi tiếp theo bị gửi tới node B; request timeout sau khi backend đã commit thao tác ghi; hoặc edge proxy làm mất header giao thức và xác thực.

Bài học **“Triển khai sau gateway hoặc load balancer có hỗ trợ streaming”** thuộc chương **Triển khai, vận hành và nâng cấp** của module **SPRING_AI_MCP**. Module này khám phá cách Spring AI triển khai **Model Context Protocol** để ứng dụng AI truy cập **tools, resources và prompts** theo hợp đồng thống nhất, tạo MCP Server/Client, tích hợp **ChatClient**, chọn transport và kiểm thử tình huống lỗi khi gọi công cụ. Bài hiện tại đi sâu vào **ranh giới mạng production**: **Streamable HTTP**, JSON-RPC, SSE, TLS, proxy buffering, session affinity, scaling, timeout, rolling upgrades và observability.

**Nguyên tắc cốt lõi:** một gateway “hỗ trợ HTTP” chưa chắc hỗ trợ **streaming đúng nghĩa**. Phải kiểm chứng **dữ liệu được chuyển từng phần, không bị buffer vô hạn, headers còn nguyên, session được định tuyến đúng, timeout và connection lifecycle có giới hạn, quyền được kiểm tra trên từng request**. Đồng thời **Streamable HTTP không đồng nghĩa transport HTTP+SSE cũ**: mọi yêu cầu phải dựa trên **protocol revision, MCP Java SDK và cấu hình Spring AI thực tế**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ đường đi **Spring AI ChatClient → MCP Client → gateway/load balancer → MCP Server → backend**.
2. Phân biệt **HTTP POST** mang JSON-RPC request với **SSE response** và **GET stream** khi revision/mode hỗ trợ.
3. Phân biệt **legacy HTTP+SSE** với **Streamable HTTP**, tránh dùng nhầm endpoint/headers.
4. Chẩn đoán **response buffering, gzip/compression, cache, proxy timeout, connection reset, slow consumer**.
5. Chọn **stateless** hoặc **stateful** server và hiểu yêu cầu route session trên nhiều pods.
6. Giải thích bẫy **hash(Mcp-Session-Id)** và giới hạn của cookie-based stickiness.
7. Chia **connect/request/read/idle/write/drain deadlines** đúng theo từng hop.
8. Đọc cấu hình mẫu **NGINX reverse proxy** và **Kubernetes ingress** mà không nhầm chúng là chuẩn chung.
9. Bảo vệ TLS termination, **Origin/Host/Forwarded**, CORS, OAuth bearer tokens và per-tool authorization.
10. Thiết kế **readiness, graceful drain, rolling updates, reconnect, resumption** theo capability.
11. Dùng **idempotency/reconciliation** cho tools ghi để tránh thực thi lặp sau timeout.
12. Thiết kế **metrics, tracing, structured logs, alerts** cho HTTP và MCP streams.
13. Kiểm thử thực qua gateway với **MCP Client SDK, SSE streaming test client và fault injection**.
14. Áp dụng checklist vận hành và nghiệm thu để phát hành an toàn.

## 2. Tình huống: trợ lý kho sau nhiều tầng proxy

Hệ thống **warehouse-assistant** có:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| **ChatClient/host** | warehouse-host | Diễn giải nhiệm vụ và điều phối ToolCallbacks. |
| **MCP Client** | Client được Spring AI quản lý | Gửi JSON-RPC đến MCP Servers. |
| **API gateway** | Edge gateway của tổ chức | Xác thực ban đầu, quota, TLS và routing. |
| **L7 LB/ingress** | NGINX, cloud LB hoặc ingress | Chọn backend, quản lý HTTP streams. |
| **inventory-mcp** | Nhiều Spring Boot pods | get_stock, reserve_stock qua Streamable HTTP. |
| **docs-mcp** | MCP Server riêng | resources/read và prompts/get. |
| **stock-backend** | Database/services | Nguồn sự thật nghiệp vụ. |

Người dùng hỏi:

> Kho HCM còn bao nhiêu SKU-18? Nếu đủ thì giữ năm đơn vị cho yêu cầu R-105.

Sơ đồ:

~~~mermaid
flowchart LR
    USER["Người dùng"] --> CHAT["Spring AI ChatClient"]
    CHAT --> CLIENT["MCP Client / ToolCallback"]
    CLIENT --> GW["API gateway / TLS"]
    GW --> LB["L7 load balancer / ingress"]
    LB --> A["inventory-mcp pod A"]
    LB --> B["inventory-mcp pod B"]
    A --> DB[("Inventory database")]
    B --> DB
    CLIENT --> DOCS["docs-mcp / server riêng"]
~~~

Những request cùng một nghiệp vụ có thể đi qua **HTTP/2 tới edge**, **HTTP/1.1 từ edge tới ingress** rồi **HTTP/1.1 tới Spring Boot**. Cách chuyển này có thể hợp lệ nếu mọi hop vẫn thực hiện đúng framing/streaming/timeout. Một hop buffer hoặc cắt stream sớm sẽ phá toàn bộ đường đi.

### 2.1. Hai loại tool khác nhau về retry

- **get_stock** đọc dữ liệu: có thể retry có giới hạn sau lỗi kết nối theo quyền, version và deadline.
- **reserve_stock** ghi dữ liệu: phải dùng operation ID/idempotency key do host/backend kiểm soát; **timeout không chứng minh transaction chưa commit**.

MCP result được parse/validate rồi mới vào ChatClient. Không cho gateway hoặc model tự quyết định rằng một request ghi thất bại để gửi một reservation mới.

## 3. Streamable HTTP, SSE và legacy HTTP+SSE

**SSE (Server-Sent Events)** là cách stream thông tin qua HTTP. **Streamable HTTP** là transport MCP có thể dùng **application/json** hoặc **text/event-stream** cho phản hồi trong những revision phù hợp. **Legacy HTTP+SSE** thuộc transport cũ, có cách tổ chức endpoints khác.

| Khía cạnh | Streamable HTTP | Legacy HTTP+SSE |
|---|---|---|
| Client request | JSON-RPC qua POST tại endpoint MCP. | Cơ chế POST messages cũ, thường endpoint riêng. |
| Response | JSON hoặc SSE tùy request/negotiation. | Thường dùng một kết nối SSE riêng. |
| GET | Có thể mở server→client stream nếu hỗ trợ. | SSE thường là đường nhận chính trong transport cũ. |
| Session | Theo protocol revision, stateful/stateless. | Theo cơ chế của transport đời cũ. |
| Gateway | Phải giữ đúng method, path, headers và streaming. | Không reuse mọi quy tắc/endpoint của Streamable HTTP. |

### 3.1. Các HTTP methods phải test theo revision

Với những revisions Streamable HTTP có hành vi tương ứng:

- **POST** nhận JSON-RPC request/notification/response từ client theo contract.
- **GET** có thể mở SSE stream cho server-initiated messages nếu server/mode hỗ trợ.
- **DELETE** có thể đóng phiên khi server đã cấp session và hỗ trợ termination.
- Nếu **GET/DELETE không hỗ trợ**, server có thể phản hồi **405 Method Not Allowed** theo contract; không suy rằng POST hỏng.

**Không gộp mọi POST thành “HTTP 200 có JSON body”**. Notifications không có JSON-RPC request ID nên có cách HTTP acknowledgement khác; test phải kiểm message type và protocol revision.

### 3.2. Hình thức JSON-RPC không thay khi qua gateway

Một lời gọi tools/call minh họa:

~~~http
POST /mcp HTTP/1.1
Host: mcp.example.invalid
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer <opaque-test-token>
MCP-Protocol-Version: <negotiated-version>

{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "get_stock",
    "arguments": {
      "sku": "SKU-18",
      "warehouseCode": "HCM"
    }
  }
}
~~~

**Đây là ví dụ minh họa**, không phải request được gửi nguyên văn: bearer token, version header, session header và cách initialize/discovery phải phù hợp revision/mode và MCP Java SDK cụ thể.

Một response JSON minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {"type": "text", "text": "SKU-18 còn 42 đơn vị."}
    ],
    "structuredContent": {
      "sku": "SKU-18",
      "availableQuantity": 42
    },
    "isError": false
  }
}
~~~

Nếu response được stream dưới dạng SSE, JSON-RPC message xuất hiện theo event framing của transport; gateway không được chèn banner/log hoặc chuyển nội dung tùy tiện.

## 4. Headers và HTTP policy đi qua gateway

| Thuộc tính | Lỗi thường gặp | Cách xử lý |
|---|---|---|
| **Path /mcp** | Rewrite sang path không đúng. | Route có kiểm chứng, không nhầm endpoint khác. |
| **Method** | Chặn POST/GET/DELETE hợp lệ. | Allow theo revision và nhu cầu. |
| **Content-Type** | Đổi application/json sang form. | Giữ JSON-RPC body. |
| **Accept** | Loại text/event-stream. | Giữ khả năng negotiation phù hợp. |
| **MCP-Protocol-Version** | Proxy bỏ custom header. | Forward khi revision yêu cầu. |
| **Mcp-Session-Id** | Bị strip hoặc thay đổi. | Giữ/kiểm khi stateful. |
| **Authorization** | Drop hoặc forward sai resource server. | Forward qua trusted hop với audience/scope đúng. |
| **Origin/Host** | Bỏ qua hoặc tin header client giả. | Validate theo threat model. |
| **Forwarded/X-Forwarded** | Trust client-controlled IP/scheme. | Edge ghi đè và giới hạn trusted proxies. |
| **Content-Type response** | SSE thành text/html. | Không phá JSON/SSE response type. |
| **Response body** | Gateway chèn JSON wrapper. | Giữ JSON-RPC nguyên nghĩa. |
| **Streaming flush** | Đệm tới EOF. | Flush events sớm. |
| **Cache** | Cache JSON-RPC response theo path. | Tắt cache cho endpoint streaming/nhạy cảm. |
| **Request/response size** | Limits không phù hợp. | Bounded nhưng đủ cho hợp đồng. |

### 4.1. Không nhầm HTTP status với JSON-RPC outcome

HTTP **200** vẫn có thể chứa một **JSON-RPC error object**. Một tool trả **isError:true** là lỗi ở tầng tool, không tự đồng nghĩa HTTP 500. HTTP **401/403** do gateway/resource server là lỗi xác thực/quyền. Log/traces/alerts phải phân loại đúng ba lớp này.

### 4.2. Custom headers với browser clients

Một client chạy trong browser có thể cần CORS preflight **OPTIONS** và response headers **Access-Control-Allow-Headers** cho Authorization/MCP-Protocol-Version/Mcp-Session-Id. Nếu browser phải đọc session header trả về, cần **Access-Control-Expose-Headers** theo chính sách. Server-side Spring AI MCP Client thường không phụ thuộc CORS như trình duyệt.

CORS không thay **OAuth/Authorization**. Không mở wildcard origins với credentialed browser access khi không phù hợp security policy. Không cho tất cả các methods chỉ vì browser cần OPTIONS.

## 5. Streaming thực sự: không chỉ là Content-Type SSE

Một proxy có thể trả **200 text/event-stream** nhưng vẫn giữ response trong buffer, không chuyển event đầu tiên cho client. SSE stream có thể sống lâu hoặc không kết thúc, nên kiểu test đọc hết body trước khi assert thường **treo hoặc cho kết quả sai**.

### 5.1. Đường đi một stream

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant G as Gateway
    participant L as Load Balancer
    participant S as MCP Server
    C->>G: POST/GET theo revision
    G->>L: Forward
    L->>S: Forward
    S-->>L: SSE event 1
    L-->>G: Flush event 1
    G-->>C: Flush event 1
    Note over C,S: Stream vẫn đang mở
    S-->>L: SSE event 2
    L-->>G: Flush event 2
    G-->>C: Flush event 2
~~~

### 5.2. Những yếu tố có thể phá stream

- **Proxy response buffering**, gom chunks cho tới EOF.
- **Compression/gzip** có thể làm chậm flush nếu buffer chưa đầy.
- **Response caching** không phù hợp nội dung sống.
- **WAF body inspection** buộc buffer/giới hạn thời lượng.
- **CDN/proxy** không hỗ trợ stream dài theo cấu hình thực.
- **HTTP/2 ↔ HTTP/1.1 conversion** làm thay đổi flush behavior.
- **Proxy idle/read timeout** cắt kết nối khi không có bytes.
- **Connection drain timeout** đóng stream khi deploy hoặc scale down.
- **Client HTTP library** chỉ trả nội dung sau khi đọc hết body.
- **Slow consumer** làm server/gateway tăng buffer không giới hạn.

### 5.3. Test flush theo kiểu event-gate

~~~text
Server:
  Event #1 sẵn sàng → phát và flush.
  Event #2 bị chặn bởi latch chưa mở.

Client:
  Nhận event #1 trước deadline.
  Xác minh latch #2 vẫn chưa mở.

Sau đó:
  Mở latch #2.
  Nhận event #2.
  Đóng client stream.
  Assert server activeStreams về baseline.
~~~

Test này phải chạy qua **đúng gateway và LB**, không chỉ direct tới pod. Dùng streaming client và timeout hữu hạn; không trông chờ **Thread.sleep(1000)** để chứng minh có flush.

### 5.4. Backpressure và bounded buffers

Một SSE consumer chậm hơn tốc độ server phát có thể làm tăng memory ở ứng dụng, proxy hoặc socket queue. Cần giới hạn:

1. Số concurrent streams theo server/tenant.
2. Bytes/events đang chờ gửi.
3. Timeout write/slow consumer.
4. Chính sách overflow: drop/disconnect/error theo hợp đồng.
5. Cleanup subscription/emitter khi client ngắt.
6. Metrics active streams, queued bytes, dropped events và latency.

Reactor backpressure trên WebFlux **không tự bảo đảm mọi HTTP hop có backpressure end-to-end**; Servlet/WebMVC cũng cần giới hạn async emitters/executor/queues phù hợp.

## 6. Timeout và keepalive phải được hoạch định theo từng hop

~~~text
ChatClient overall deadline
  → MCP Client call deadline
    → Client-to-gateway connect/request timeout
      → Gateway-to-load-balancer idle timeout
        → Load-balancer-to-ingress idle timeout
          → Ingress-to-pod read/write timeout
            → Spring Boot handler/dependency timeout
~~~

**Một timeout ngắn hơn ở giữa có thể cắt kết nối** dù hai đầu sẵn sàng chờ lâu hơn.

### 6.1. Những loại timeout cần phân biệt

| Loại | Ý nghĩa | Điều cần xác minh |
|---|---|---|
| **Connect** | Thiết lập TCP/TLS/upstream. | Hữu hạn, có retry/backoff. |
| **Overall deadline** | Tổng thời gian cho một operation. | Không vượt SLA nghiệp vụ. |
| **Response headers** | Thời gian chờ headers đầu tiên. | SSE có thể trả headers sớm. |
| **Idle/read** | Khoảng không có bytes. | Phù hợp heartbeat/stream. |
| **Write/send** | Thời gian gửi tới consumer chậm. | Không giữ sockets vô hạn. |
| **HTTP keepalive** | Tái sử dụng TCP connection nhàn rỗi. | Khác lifetime SSE stream. |
| **Session TTL** | State session còn hiệu lực. | Không đồng nghĩa TCP lifetime. |
| **Drain grace** | Cho in-flight requests kết thúc khi rollout. | Đủ cho nghiệp vụ nhưng có giới hạn. |

### 6.2. Tool deadline khác GET stream lifetime

Một tools/call có thể có deadline nghiệp vụ **60 giây** theo SLO cụ thể, nhưng GET SSE stream (nếu dùng để nhận server notifications) có thể sống lâu và reconnect định kỳ. Đừng đặt một request timeout chung cho cả hai loại rồi cho rằng lỗi đã được sửa.

### 6.3. Heartbeat không phải tool result

SSE heartbeat/comment bytes theo cơ chế transport hỗ trợ có thể tránh idle cutoff. Nhưng phải:

- Được **SDK/transport** phát đúng định dạng.
- Đi qua mọi proxy mà không bị buffer.
- Có khoảng cách phù hợp với idle threshold của từng hop.
- Không tự tạo JSON-RPC tool result giả.
- Không gia hạn session/auth vô hạn chỉ vì có heartbeat.
- Không thay việc đo resource leak và reconnect behavior.

Không có một giá trị timeout/heartbeat đúng cho mọi cloud LB; xác minh giới hạn từng provider và cấu hình release.

### 6.4. Timeout sau side effect là UNKNOWN

Nếu reserve_stock đã COMMIT trong database nhưng gateway ngắt response, MCP Client chỉ thấy timeout. Host không được báo chắc chắn thất bại hoặc retry bằng requestId mới. Cần **idempotency key, operation status và reconciliation** đúng nghiệp vụ.

## 7. Stateful và stateless: quyết định scale ngang

Một MCP Server sử dụng Streamable HTTP có thể chạy theo thiết kế **stateful** hoặc **stateless** tùy protocol revision, Spring AI/MCP Java SDK và tính năng ứng dụng. Đây là quyết định kiến trúc deployment, không chỉ là một flag.

### 7.1. Stateless transport

Trong profile stateless phù hợp:

- Mỗi request mang đầy đủ thông tin mà contract yêu cầu.
- Một pod không cần giữ MCP session state để xử lý request tiếp theo.
- Gateway/LB có thể phân phối POST requests tới các healthy pods mà không dựa vào sticky session.
- Database, idempotency store hoặc workflow state vẫn có thể nằm ở hạ tầng chia sẻ.
- Resource server xác thực và kiểm tra quyền từng request.
- Khả năng server-initiated notifications, sampling, elicitation, subscription hoặc resumption phải được kiểm tra riêng.

~~~text
POST /mcp → Pod A → get_stock(SKU-18)
POST /mcp → Pod B → get_stock(SKU-19)
POST /mcp → Pod C → reserve_stock(operation=R1)
~~~

Stateless **không đồng nghĩa không có state nghiệp vụ**. Reserve_stock vẫn cần transaction, unique operation key và nguồn dữ liệu nhất quán. **Không tự quảng cáo các capabilities cần session/connection liên tục nếu mode stateless không hỗ trợ chúng.**

### 7.2. Stateful session

Một server có thể cấp **Mcp-Session-Id** và giữ state về kết nối/notifications/pending operations theo revision được triển khai.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as MCP Pod A
    participant B as MCP Pod B
    C->>LB: Setup theo revision
    LB->>A: Initial request
    A-->>C: Response + sessionId S-A
    C->>LB: tools/list + Mcp-Session-Id S-A
    LB->>B: Route sai pod
    B-->>C: Unknown session / lỗi theo contract
~~~

**LB không tự biết nội dung MCP session**. Header **Mcp-Session-Id** chỉ có ý nghĩa với backend/route controller đã hiểu nó; một pod B độc lập không tự nhìn thấy state mà pod A giữ trong memory.

### 7.3. Session ID không thay credential

- **Mcp-Session-Id không là bearer token** hoặc bằng chứng quyền.
- Vẫn xác thực/authorize trên request theo security profile.
- Không cho client B gửi session ID của A để lấy data/notifications.
- Session TTL khác HTTP connection lifetime.
- Không log nguyên session ID công khai.
- Không cho stale session tái dùng sau logout/revocation hoặc server restart nếu không được thiết kế.

### 7.4. Chọn theo yêu cầu sản phẩm

| Nhu cầu | Hướng xem xét |
|---|---|
| Chỉ gọi tool request-response đơn giản | Stateless, nếu SDK/revision hỗ trợ và hợp đồng đúng. |
| Long-lived server notifications | Stateful hoặc backplane chuyên dụng đã kiểm chứng. |
| Server-side sampling/elicitation | Kiểm tra capability và connection/session semantics. |
| Scale nhiều pods không sticky | Stateless hoặc shared-state thực sự được hỗ trợ. |
| Resumable streams | Chỉ dùng cơ chế resumption khi transport/revision hỗ trợ. |
| Tool ghi nghiệp vụ lâu | Dùng operation store/idempotency độc lập session. |

**Không kết luận Redis giải quyết mọi stateful MCP Server.** Chỉ chia sẻ session ID/metadata không đồng bộ được SSE subscribers, pending replies, cancellation và security context giữa các nodes.

## 8. Session affinity và bẫy định tuyến

Những hướng phổ biến:

1. **Sticky cookie** của LB/ingress buộc một client tiếp tục đi tới backend ban đầu.
2. **Session-aware routing** giữ ánh xạ session ID → backend owner.
3. **State store/backplane chia sẻ** nếu SDK/ứng dụng có thiết kế tương thích.
4. **Stateless architecture** nếu tính năng cho phép.

### 8.1. Vì sao hash(Mcp-Session-Id) có thể sai ngay từ đầu?

~~~text
Initial request:
  MCP Client chưa có Session ID.
  LB chọn Pod A.
  Pod A tạo session S-A.

Second request:
  MCP Client gửi Mcp-Session-Id: S-A.
  LB băm S-A → có thể chọn Pod B.

Result:
  Pod B không biết S-A.
  tools/list bị từ chối/không có session.
~~~

Để hash theo session đúng, **session allocator và routing scheme phải đồng bộ**, hoặc gateway có bảng ánh xạ session owner. Không đơn giản viết **hash $http_mcp_session_id consistent;** rồi mặc định mọi ID do bất kỳ pod sinh ra sẽ route trở lại pod đó.

### 8.2. Sticky cookie cũng không tự giải quyết

- MCP Client SDK cần **nhận và gửi lại cookie** mà LB cấp.
- Cookie Path/Domain/Secure/SameSite và expiry phải đúng cho loại client.
- Cookie không thay Authorization hoặc scope.
- Một pod bị xóa sau deploy khiến cookie trỏ backend không còn.
- Nhiều replicas/rolling updates phải có chiến lược drain và reconnect.
- Nếu client thư viện không giữ cookie jar, cấu hình ingress cookie affinity có thể vô hiệu.

### 8.3. Shared session state có nhiều tầng hơn key-value

Ngay cả khi session ID được lưu trong database/Redis, phải giải quyết:

- Stream/connection thực tế đang nằm trên node nào.
- Server-initiated notifications được chuyển tới đúng kết nối.
- Request ID correlation, in-flight tool result và cancellation.
- Tenant/principal ownership khi load balancing.
- Cleanup khi client disconnect, pod crash hoặc session timeout.
- Concurrent updates trên session data.
- SDK có hỗ trợ storage/backplane đó hay không.

Nếu chưa có thiết kế hoàn chỉnh, **đừng khai báo stateful multi-pod as-ready chỉ vì cache session ID được**.

### 8.4. Test route qua hai pods

1. Seed hai pods với instance IDs nội bộ test, dùng **một gateway thật**.
2. MCP Client thiết lập session qua gateway.
3. Ghi nhận pod owner và session ID một cách an toàn trong test telemetry.
4. Gửi tools/list, tools/call và GET stream nếu hỗ trợ.
5. Kiểm mọi request thuộc session tới node có state hoặc shared state phù hợp.
6. Khởi động lại pod owner, kiểm behavior theo contract.
7. Thử client B dùng session A cùng/khác token và xác minh bị từ chối.
8. Kiểm session không bị gửi sang tool/server khác chỉ vì cùng public hostname.

## 9. TLS termination và chuỗi Forwarded/Host headers

Khi client gọi **https://mcp.example.invalid/mcp** nhưng Spring Boot pod nhận **http://pod-ip:port/mcp**, gateway có thể gửi **Forwarded**, **X-Forwarded-Proto**, **X-Forwarded-Host** và **X-Forwarded-For**.

~~~mermaid
flowchart LR
    C["MCP Client"] -->|"HTTPS + Bearer"| EDGE["Trusted edge / TLS termination"]
    EDGE -->|"Internal HTTP/TLS"| INGRESS["Ingress / load balancer"]
    INGRESS -->|"Internal network/mTLS tùy policy"| MCP["Spring Boot MCP Server"]
    MCP --> AUTH["Resource server + tool policy"]
~~~

### 9.1. Không tin header giả từ Internet

Một attacker có thể gửi:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: internal-admin.invalid
X-Forwarded-For: 127.0.0.1
~~~

Nếu Spring Boot/gateway tin chúng khi chưa có trusted-proxy boundary, client có thể giả scheme/host/IP và ảnh hưởng redirects, URL generation, access controls, logging hoặc Origin checks.

**Edge phải loại bỏ/ghi đè forwarded headers do client gửi**, chỉ nhận chuỗi proxy đáng tin. Nếu Spring Boot có chế độ xử lý forwarded headers, cấu hình ấy chỉ an toàn khi mạng/proxy đầu vào đã kiểm soát đúng.

### 9.2. TLS bảo vệ từng hop theo policy

- **Public hop:** HTTPS, certificate/hostname hợp lệ, không downgrade.
- **Internal hop:** private network có network policy; cân nhắc TLS/mTLS nếu trust model yêu cầu.
- **Backend hostname validation:** không bỏ qua certificate check chỉ để “sửa” lỗi staging.
- **Secrets:** không đưa bearer tokens vào query string, log URL hoặc traces.
- **Authorization forwarding:** chỉ truyền token tới resource server đúng audience, không route fallback sang server khác.
- **Host/Origin:** kiểm tra host hợp lệ và Origin theo threat model; CORS không thay auth.
- **Ingress management plane:** health/config endpoints không tự public cùng /mcp.

### 9.3. Gateway authentication không thay per-tool authorization

Một user có thể được phép đi vào endpoint /mcp, nhưng:

~~~text
get_stock:
  stock:read

reserve_stock:
  stock:reserve + đúng warehouse + approval nếu cần

resources/read:
  tài liệu thuộc tenant/cấp quyền tương ứng
~~~

MCP Server hoặc application service vẫn phải kiểm **principal, tenant, object-level permission và side effects**. Không dùng role do model sinh trong tool arguments làm nguồn tin.

### 9.4. Browser CORS khác server-to-server

Browser client có thể cần preflight OPTIONS, Allow-Origin, Allow-Headers cho Authorization/MCP-Protocol-Version/Mcp-Session-Id và Expose-Headers cho session ID nếu thực sự cần. Spring AI backend-to-backend Client thường không cần CORS.

Không cho wildcard credentials, không mở tất cả methods vô điều kiện, và đừng xem Origin như authentication credential. Cần **Origin/Host validation** thực sự với local servers có nguy cơ DNS rebinding.

## 10. Ví dụ NGINX reverse proxy cho Streamable HTTP

Dưới đây là một **cấu hình minh họa**, không phải file hoàn chỉnh cho mọi phiên bản NGINX hoặc một profile bảo mật production sẵn sàng dùng. Ví dụ giả định upstream Spring Boot chạy Streamable HTTP ở **/mcp**, proxy xử lý TLS bên ngoài, và server chưa yêu cầu một cơ chế sticky session cụ thể.

~~~nginx
upstream inventory_mcp {
    server inventory-mcp-1.internal:8080;
    server inventory-mcp-2.internal:8080;
    keepalive 32;
}

server {
    listen 443 ssl;
    server_name mcp.example.invalid;

    # ssl_certificate /path/managed/fullchain.pem;
    # ssl_certificate_key /path/managed/privatekey.pem;
    # TLS policy/headers được quản lý bởi hạ tầng.

    location = /mcp {
        proxy_pass http://inventory_mcp/mcp;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header Connection "";

        # Cho phép SSE response đi qua sớm.
        proxy_buffering off;
        proxy_cache off;
        gzip off;

        # Tinh chỉnh theo SLO, idle heartbeat và giới hạn LB.
        proxy_connect_timeout 5s;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;

        # Request body size là policy của ứng dụng.
        client_max_body_size 1m;
    }
}
~~~

### 10.1. Những dòng quan trọng

| Directive | Ý nghĩa | Cần kiểm chứng |
|---|---|---|
| **proxy_buffering off** | Hạn chế proxy response buffering. | SSE event #1 đến client trước event #2/EOF. |
| **proxy_cache off** | Không cache response động. | Mỗi JSON-RPC request có outcome riêng. |
| **gzip off** | Tránh response compression buffering trong mẫu này. | Không giả định mọi compression phải tắt trong mọi topology. |
| **proxy_http_version 1.1** | Dùng H1 upstream tới server mẫu. | Upstream không bị đổi framing sai. |
| **Connection ""** | Không gửi giá trị Connection không phù hợp tới upstream. | Kiểm keepalive/stream và phiên bản NGINX. |
| **proxy_read_timeout** | Giới hạn idle giữa các lần đọc upstream, không phải tổng lifetime. | Stream không bị cắt khi có heartbeat hợp lệ. |
| **proxy_send_timeout** | Liên quan thời gian truyền request upstream. | Không giải quyết mọi slow downstream consumer. |
| **proxy_connect_timeout** | Thời gian kết nối upstream. | Có deadline hữu hạn. |
| **client_max_body_size** | Giới hạn request body. | Phù hợp kích thước hợp đồng tools/resources. |

**Các giá trị 5s, 3600s, 1m, 32 là ví dụ**, không phải khuyến nghị áp chung. Cần đối chiếu ingress ngoài, cloud LB, ứng dụng, budgets hạ tầng và SLO thực. Có thể có WAF/proxy khác vẫn buffer SSE ngay cả khi NGINX ở hop này đã tắt.

### 10.2. Những điều cấu hình mẫu chưa giải quyết

- Authorization/OAuth và token audience.
- Origin/CORS/CSRF/security filters phù hợp.
- Session affinity của MCP stateful transport.
- Rate limits, allowed methods, request validation.
- Proxy protocol/Forwarded trusted chain.
- Nhiều ingress/load balancer nằm ngoài NGINX.
- Health/readiness probes và drain lúc deploy.
- mTLS nội bộ và network policy.
- Replay/resumption, SSE heartbeat và idempotency.
- Alerting, tracing, log redaction và incident response.

**Không dùng nguyên cấu hình này cho stateful multi-pod production** mà chưa thiết kế route session đúng. Nếu server có session-local state, upstream round-robin có thể gửi request tiếp theo sang node khác.

### 10.3. X-Accel-Buffering không phải phép màu

Một số ứng dụng có thể trả response header **X-Accel-Buffering: no** để yêu cầu NGINX không buffer. Nhưng gateway/controller có thể bỏ qua hoặc override header, và có thể tồn tại nhiều hops phía trước. Hãy kiểm tra **wire-level flush qua public URL**, không chỉ grep một dòng config.

### 10.4. Request buffering khác response buffering

**proxy_buffering** ảnh hưởng response từ upstream. **proxy_request_buffering** ảnh hưởng việc proxy có gom request body của client trước khi forward hay không. JSON-RPC POST thông thường thường có body hữu hạn; không nhất thiết phải tắt request buffering. Chỉ điều chỉnh nếu có lý do theo contract/request streaming và đã test security/size limits.

## 11. Kubernetes Service, Ingress và controller-specific annotations

Kubernetes **Service** phân phối traffic tới pods; **Ingress** (hoặc Gateway API tương ứng) định nghĩa HTTP routing. **SSE behavior phụ thuộc implementation và cấu hình ingress controller/gateway**, không phải chỉ vì Kubernetes có resource kind Ingress.

### 11.1. Ví dụ Service và Ingress cho NGINX Ingress Controller

~~~yaml
# MINH HỌA cho một NGINX ingress controller hỗ trợ
# các annotations dưới đây. Không phải YAML portable.
apiVersion: v1
kind: Service
metadata:
  name: inventory-mcp
spec:
  selector:
    app: inventory-mcp
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: inventory-mcp
  annotations:
    nginx.ingress.kubernetes.io/proxy-buffering: "off"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "3600"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "3600"
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - mcp.example.invalid
      secretName: inventory-mcp-tls
  rules:
    - host: mcp.example.invalid
      http:
        paths:
          - path: /mcp
            pathType: Exact
            backend:
              service:
                name: inventory-mcp
                port:
                  number: 80
~~~

**Đây là cấu hình riêng cho một dòng NGINX ingress controller**, không phải thuộc tính chuẩn Kubernetes hoặc bảo đảm mọi sản phẩm gắn nhãn “NGINX” đều nhận annotation giống nhau. Kiểm tra **tài liệu, version, chính sách tổ chức và ingressClassName** thật trước khi sử dụng.

### 11.2. Các giới hạn cần chú ý

- Một số ingress controller có default response buffering hoặc idle timeout khác.
- Annotations có thể bị policy tổ chức cấm hoặc bỏ qua.
- Gateway/LB đứng trước ingress vẫn có idle timeout nhỏ hơn.
- TLS secret chỉ áp dụng hop TLS được khai báo, không tự bảo vệ pod-to-pod.
- Ingress rule có thể rewrite path hoặc proxy subpath không như client mong.
- Service round-robin không hiểu session state của MCP.
- HPA scale down có thể ngắt streams nếu không drain.
- NetworkPolicy và authentication thường phải cấu hình ở lớp khác.

### 11.3. Gateway API không đồng nghĩa tự có streaming

Gateway API cung cấp mô hình routing/chính sách có cấu trúc, nhưng **mức độ hỗ trợ streaming, timeouts, retries, session affinity và filters vẫn phụ thuộc controller**. Đừng chuyển annotations NGINX sang Envoy/Traefik/cloud LB mà giữ nguyên kỳ vọng. Tạo một **provider-specific overlay** và chạy contract tests cho từng hạ tầng.

## 12. Cloud load balancer và những giới hạn cần kiểm chứng

Các cloud L7 load balancers khác nhau có thể có:

- Idle timeout và maximum connection duration khác nhau.
- Khả năng HTTP/2/H1 trên client/upstream hops khác nhau.
- Cookie stickiness/target group semantics khác nhau.
- Health check behavior, deregistration delay/drain khác nhau.
- WAF/response inspection hoặc buffering policy khác nhau.
- Giới hạn đồng thời connections và header/body size khác nhau.
- TLS/certificate, access logs và tracing khác nhau.
- Hỗ trợ WebSocket không đồng nghĩa bảo đảm SSE sẽ hoạt động như mong muốn.

Không có một cấu hình “SSE=true” chuẩn dùng cho mọi cloud provider. Khi chọn sản phẩm LB, lập bảng **capabilities cần thiết → tính năng được kiểm chứng → test evidence**, thay vì dựa vào tên dịch vụ.

### 12.1. Đừng đặt cả chính sách retry ở LB

Gateway có thể tự retry một HTTP POST sau khi upstream reset. Với **tools/call** có side effect, request có thể đã đến server và commit trước khi response mất. **Không bật retry mù các POST /mcp** theo quy tắc “idempotent GET only” hay policy HTTP chung nếu không phân biệt JSON-RPC semantics và operation key.

Nếu LB cần tự retry vì hạ tầng, chứng minh rõ **request chưa được gửi upstream** hoặc backend có idempotency bảo đảm. Mặt khác, nên để host/business layer quản lý retry/reconciliation theo tool type.

### 12.2. Load balancing một SSE stream khác các POST độc lập

Một SSE connection đã mở thường gắn với một upstream connection/route trong lifetime của nó. Các POST tiếp theo có thể bị route tới pods khác. Nếu server lưu state session cho stream trên pod A, còn POST tương ứng đi pod B, cần session-aware routing hoặc backplane; **đừng nhầm việc GET stream giữ kết nối với việc toàn bộ session đã sticky**.

### 12.3. Khi nào nên đặt session ở hạ tầng?

Chỉ khi có câu trả lời được kiểm chứng cho:

1. Session được cấp lúc nào và bởi ai?
2. LB nhận biết session owner bằng cách nào?
3. Client có gửi cookie/header cần cho affinity không?
4. Khi backend rời pool, session được migrate, invalidate hay reconnect?
5. Hai principals có thể chia sẻ một cookie/header không?
6. Nếu có nhiều region/availability zones, route session có nhất quán không?
7. SDK có hỗ trợ resume hoặc externalize state thật không?

Nếu thiếu câu trả lời, coi stateful scale-out là **thiết kế chưa hoàn tất**, không chỉ một thông số LB chưa chỉnh.

## 13. Rate limits, WAF và hạn chế lạm dụng streaming

Khi gateway trở thành public boundary của MCP Server, một endpoint **/mcp** có thể mang nhiều nghiệp vụ rất khác nhau. **tools/list** là discovery; **tools/call** có thể đọc hoặc ghi; **resources/read** có thể trả tài liệu lớn; **GET SSE** có thể giữ connection lâu. Vì vậy quota HTTP chung theo request/giây là cần nhưng chưa đủ.

### 13.1. Nên giới hạn những tài nguyên nào?

| Tài nguyên | Rủi ro | Hạn chế gợi ý |
|---|---|---|
| **POST request rate** | Request storm, token/DB overload. | Quota theo principal/client/server, burst budget. |
| **Concurrent tool calls** | Giữ nhiều worker/connection. | Semaphore/bulkhead theo tool và tenant. |
| **Concurrent SSE streams** | Exhaust file descriptors, sockets, memory. | Per-user/client/tenant concurrent stream limits. |
| **Request body size** | JSON quá lớn, memory pressure. | Bytes/depth/field-size bounds theo schema. |
| **Resource output size** | Truyền file/tài liệu quá lớn. | Bytes, pagination/stream policy. |
| **Notification rate** | SSE queue tăng nhanh. | Bounded queue/drop/disconnect policy. |
| **Session count/TTL** | Session leak. | TTL, cleanup, quotas và idle reaping. |
| **Retry concurrency** | Client retry storm sau 503. | Backoff+jitter, shared retry budget/circuit breaker. |
| **Tool-specific cost** | Tool ghi/API bên ngoài đắt. | Rate/approval theo action và ngân sách. |

### 13.2. HTTP 429 không chứng minh tool chưa chạy

Nếu gateway từ chối request **trước khi forward**, có thể chứng minh server chưa nhận nó trong topology đã kiểm chứng. Nhưng nếu response **429** đến từ một service phía sau hoặc bị retry/transform qua nhiều hops, client không thể suy ra trạng thái nghiệp vụ chỉ từ status. Với tool ghi, phải xác minh **error source và execution point**.

### 13.3. WAF body inspection có thể gây buffering

Một WAF/gateway thường kiểm JSON request body trước khi forward, điều này có thể phù hợp vì JSON-RPC POST thường có body hữu hạn. Nhưng nếu WAF muốn **đọc toàn bộ response body trước khi gửi**, SSE stream sẽ bị chặn tới EOF. Hãy:

1. Giới hạn request body và validate JSON-RPC ở server.
2. Định nghĩa policy WAF chỉ kiểm những phần cần thiết.
3. Chọn profile bypass/streaming response inspection có kiểm soát nếu sản phẩm hỗ trợ.
4. Giữ authn/authz/Origin checks ở gateway/server.
5. Kiểm thử với payload độc hại/malformed và SSE flush qua full topology.

**Tắt response inspection không có nghĩa tắt toàn bộ bảo mật**. Phải thay bằng guardrails phù hợp: server-side validation, allowlist paths/headers, per-tool policy và network isolation.

### 13.4. Phân loại overload cho ChatClient

Khi gateway giới hạn request, host nên nhận **error category** như RATE_LIMITED/UNAVAILABLE thay vì một tool result giả. Với get_stock có thể retry theo deadline/Retry-After khi hợp đồng cho phép. Với reserve_stock phải cân nhắc idempotency, operation status và side effects; không để LLM tự quyết định số lần retry.

## 14. Spring Boot WebMVC và WebFlux phía sau proxy

Spring AI MCP Server có thể được xây trên **Spring WebMVC/Servlet** hoặc **Spring WebFlux/reactive** tùy starter và dependency. Cả hai cung cấp Streamable HTTP theo contract đã được triển khai, nhưng runtime characteristics khác nhau.

### 14.1. WebMVC/Servlet

Một SSE response có thể dùng **Servlet async**, emitter hoặc transport-specific writer do SDK lựa chọn. Cần quan sát:

- Servlet request threads có được giải phóng khi stream chuyển sang async không?
- Executor cho streaming có giới hạn thread/queue không?
- Client disconnect có gọi cleanup và loại emitter/session không?
- Response buffer có được flush kịp thời trước ingress không?
- Security context trong async worker có được propagation đúng không?
- Proxy idle timeout có nhỏ hơn khoảng im lặng giữa events không?
- Blocking backend calls có vượt quá thread pool trong lúc scale không?

**Đừng giả định Spring MVC tự có reactive backpressure end-to-end**. Streaming writer chậm có thể tiêu tốn thread/queue và cần giới hạn.

### 14.2. WebFlux/reactive

Với Reactor/Netty pipeline, cần kiểm:

- Không gọi blocking JDBC hoặc synchronous remote client trực tiếp trên event loop.
- Nếu phải dùng blocking API, offload theo bounded scheduler hoặc thay bằng driver phù hợp.
- Cancellation của HTTP stream có tới publisher/gateway adapter khi được hỗ trợ không?
- Reactor context/security principal không bị mất khi đổi scheduler.
- Bounded buffering khi SSE consumer chậm.
- Metrics active subscriptions và queue depth có cảnh báo.
- Không hứa một cancel sẽ rollback transaction đã commit.

### 14.3. Một lỗi chung: context propagation

Có thể có hai clients đồng thời:

~~~text
Client A:
  tenant = tenant-a
  call get_stock(SKU-18)

Client B:
  tenant = tenant-b
  call get_stock(SKU-18)
~~~

Dù WebMVC dùng MDC/ThreadLocal và WebFlux dùng Reactor context/instrumentation, kết quả và logs **không được trộn tenant/principal**. Không đọc tenant từ tool arguments do model sinh. Gateway authentication, resource-server verification và execution-time authorization phải cho cùng identity.

### 14.4. Cấu hình Spring Boot graceful shutdown

Một ví dụ cấu hình Spring Boot phổ biến:

~~~yaml
# application.yaml MINH HỌA, cần kiểm tra Boot release.
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Nó có thể giúp server **không nhận mới các request khi shutdown và chờ hoạt động đang chạy trong giới hạn**, tùy web server/release. Nhưng không tự xử lý tất cả long-lived SSE, session state hoặc LB deregistration. Cần test đúng behavior thay vì chỉ nhìn YAML.

### 14.5. Quản lý lifecycle của MCP Client/Server beans

Nếu MCP Server/Client hoặc ToolCallbackProvider có vòng đời riêng, shutdown phải:

- Ngừng tạo new tool calls khi **DRAINING**.
- Cho requests đã nhận hoàn tất trong ngân sách.
- Hủy subscriptions/SSE theo chính sách.
- Đóng DB/external clients và child processes có thứ tự.
- Không làm mất idempotency operation status.
- Không tự reconnect hoặc publish catalog sau khi context đã bắt đầu CLOSED.

Không khẳng định một Spring AI starter cụ thể làm mọi bước trên ở mọi version; hãy kiểm tra bằng integration tests.

## 15. Rolling update, readiness và graceful draining

Kubernetes rollout có thể xóa pod đang giữ một SSE stream sống lâu. Nếu không có drain, client thấy connection reset; nếu có nhưng drain vô hạn, deployment có thể không bao giờ hoàn thành.

### 15.1. Trạng thái pod có mục đích khác nhau

| Tín hiệu/trạng thái | Có nghĩa | Không chứng minh |
|---|---|---|
| **Liveness** | Tiến trình còn có thể hoạt động hoặc nên restart. | MCP tools, auth và stream đều healthy. |
| **Readiness** | Có thể nhận traffic mới. | Mọi backend dependency luôn thành công. |
| **Startup probe** | Cho ứng dụng thời gian khởi động. | Không thay ongoing readiness. |
| **MCP capability check** | Phiên bản/server công bố tính năng cần thiết. | Connection cũ vẫn thuộc pod sau rollout. |
| **DRAINING** | Pod ngừng nhận traffic mới, xử lý in-flight theo policy. | Mọi SSE stream sẽ tự đóng trong thời hạn. |
| **CLOSED** | Resources/process đã đóng. | Backend transaction không cần reconciliation. |

### 15.2. Thứ tự drain hợp lý

~~~mermaid
sequenceDiagram
    autonumber
    participant K as Orchestrator
    participant LB as Load balancer
    participant S as MCP Pod A
    participant C as MCP Client
    K->>S: Begin termination / preStop signal
    S->>S: Mark DRAINING / readiness false
    LB->>LB: Stop routing NEW requests to A
    Note over LB,S: Cần thời gian propagation
    S->>S: Finish bounded in-flight tools/call
    S-->>C: Close/end supported streams by policy
    C->>C: Reconnect/discover as needed
    S->>S: Cleanup sessions/resources
    K->>S: Shutdown after grace period
~~~

Đây là **trình tự thiết kế**, không phải đảm bảo Kubernetes/ingress tự đồng bộ từng bước. Có race giữa readiness false, endpoint propagation, LB deregistration và traffic cũ; cần tính margin và test.

### 15.3. Rolling update với sessions

Nếu pod A sở hữu session S-A nhưng bị xóa:

- Cookie affinity tới A không còn hữu ích.
- Client cần xử lý disconnect, **session invalid/re-establish** theo revision.
- Host phải làm mới catalog/capabilities nếu server version đổi.
- Không nhầm reconnect với bảo đảm requests ghi chưa chạy.
- Nếu resumption được hỗ trợ, cần kiểm last event ID/retention/ownership.
- Nếu không hỗ trợ, client phải tạo session mới và tiếp tục nghiệp vụ theo trạng thái đã xác minh.

### 15.4. Kubernetes deployment strategy minh họa

~~~yaml
# MINH HỌA chiến lược rollout, không đủ để
# thành một Deployment production đầy đủ.
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: mcp
          image: example.invalid/inventory-mcp:tested-release
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

**YAML này là một mảnh cấu hình minh họa, không deploy được riêng lẻ**. Nó cũng giả định actuator readiness path đang được cấu hình và bảo vệ đúng; không mặc định Spring Boot release nào cũng expose y hệt. Quan trọng hơn, **terminationGracePeriodSeconds=60 không tự ép LB dừng route mới đúng lúc hoặc tự xử lý SSE**. Phải phối hợp readiness, drain controller, proxy deregistration và host reconnect.

### 15.5. Dùng budgets thay vì chờ vô hạn

Chọn các giá trị có ý nghĩa:

~~~text
T_readiness_propagation
T_load_balancer_deregistration
T_max_inflight_tool_call
T_stream_close_notification
T_k8s_termination_grace

Cần thiết kế quan hệ thời gian hợp lý,
nhưng không thể đảm bảo bằng một phép cộng
nếu hạ tầng có deadline cứng hoặc stream vô hạn.
~~~

SSE GET lâu dài có thể cần **chủ động đóng/reconnect** thay vì cố chờ nó tự kết thúc trước termination. Với tool ghi đã commit, việc đóng kết nối không phải rollback.

## 16. Reconnect, replay và resumption: không suy từ SSE support

Một kết nối streaming có thể đứt do mobile network, gateway idle timer, pod restart hoặc token hết hạn. Client cần chính sách reconnect, nhưng mức **replay** phụ thuộc MCP revision/mode.

### 16.1. Reconnect không phải replay

- **Reconnect**: mở connection/session mới hoặc khôi phục transport theo profile.
- **Resumption**: lấy tiếp những events/messages bị bỏ lỡ dựa trên cơ chế protocol.
- **Retry tools/call**: gửi lại một operation, có thể gây side effects.
- **Idempotency**: backend bảo đảm cùng operation key không tạo giao dịch mới.
- **Reconciliation**: kiểm tra operation đã hoàn tất hay chưa.

Năm khái niệm trên khác nhau. Đặc biệt, **Last-Event-ID** nếu được hỗ trợ cho SSE resumption không phải idempotency key của reserve_stock.

### 16.2. Khi server hỗ trợ event resumption

Nếu protocol revision và SDK có hỗ trợ **event ID/resumption**:

1. Server phát event IDs đúng định dạng/stream scope.
2. Client lưu last event ID theo policy.
3. Sau disconnect, client reconnect theo hướng dẫn SDK.
4. Gateway không xóa headers/event IDs cần thiết.
5. Server replay trong retention window phù hợp.
6. Không replay side-effecting command chỉ vì replay một notification.
7. Cross-tenant event ID/session ownership được kiểm.
8. Hết replay window có lỗi/fallback rõ, không bịa events.

Nếu server không hỗ trợ, **đừng dựng một request tự chế có Last-Event-ID rồi khẳng định resumption hoạt động**.

### 16.3. Giới hạn retry storm

Nhiều clients có thể reconnect cùng lúc khi gateway deploy hoặc một region bị lỗi. Host/gateway cần:

- Exponential backoff có jitter.
- Retry budget và circuit breaker per server.
- Bounded concurrent reconnect attempts.
- Token refresh theo OAuth flow hợp lệ, không chia sẻ token giữa servers.
- Catalog refresh theo single-flight để tránh tools/list storm.
- Deadlines riêng cho connect và tool operations.
- Log/metrics có phân loại reconnect reason.

### 16.4. Dữ liệu sau reconnect có thể khác

Server mới có thể công bố tool khác, inputSchema/outputSchema mới, hoặc resources/prompts đã đổi. Host không nên dùng mãi một **ToolCallback snapshot từ connection cũ**. Lúc gọi phải kiểm tra **server identity, connection generation, schema và authorization**, rồi cập nhật catalog theo chính sách.

## 17. Retry an toàn, idempotency và transaction state

### 17.1. Ba thời điểm network failure

~~~text
A. Gateway từ chối request trước khi forward.
B. Backend nhận request nhưng chưa/không hoàn tất.
C. Backend đã COMMIT, response mất trước khi client nhận.
~~~

Trong A, với bằng chứng transport đủ mạnh, server có thể chưa thực thi. Trong B và C, client có thể không biết outcome. **Không dùng một timeout hoặc HTTP 502/503 chung để suy chắc trạng thái giao dịch**.

### 17.2. Ma trận retry theo tool

| Tool | Side effect | Retry phù hợp |
|---|---|---|
| **get_stock** | Đọc, giả định idempotent theo contract. | Có thể retry có giới hạn khi auth/deadline còn đúng. |
| **list_documents** | Đọc, có thể có chi phí backend. | Theo policy và quota; không retry storm. |
| **reserve_stock** | Ghi reservation. | Dùng operation ID/idempotency, query status. |
| **create_shipment** | Có thể tạo vận đơn thật. | Không retry mù sau outcome UNKNOWN. |
| **charge_payment** | Tác dụng tài chính. | Approval/idempotency/reconciliation bắt buộc. |
| **delete_records** | Không thể đảo ngược. | Chỉ retry khi backend có bảo đảm cụ thể. |

### 17.3. Ví dụ timeout sau COMMIT

~~~mermaid
sequenceDiagram
    autonumber
    participant C as MCP Client
    participant LB as Gateway/LB
    participant S as MCP Server
    participant DB as Database
    C->>LB: tools/call reserve_stock(operation R1)
    LB->>S: Forward request R1
    S->>DB: Reserve transaction R1
    DB-->>S: COMMIT success
    S-->>LB: Tool success result
    LB--xC: Connection reset/timeout
    C->>C: UNKNOWN completion
    C->>S: Query operation status R1 nếu API cho phép
    S-->>C: SUCCEEDED
~~~

**Idempotency key** nên do host/backend phát hành cho **một ý định nghiệp vụ**, lưu với payload fingerprint/trạng thái và được sử dụng nhất quán khi đối soát. **JSON-RPC request id** chỉ dùng correlation của giao thức, không thay operationId.

### 17.4. Gateway retry policy nên phân biệt execution point

Một HTTP POST /mcp có thể chứa tools/list (read) hoặc reserve_stock (write); gateway L7 thường không hiểu ý nghĩa method trong JSON-RPC body. Chính sách an toàn nhất khi chưa có lớp hiểu nghiệp vụ là **tránh auto-retry POST sau khi request có thể đã tới backend**, hoặc chỉ dùng retry được chứng minh an toàn theo đặc điểm hạ tầng.

**Không “sửa” 504 bằng cách tăng attempts ở LB** khi một tool ghi có thể đã commit.

### 17.5. Result không chắc chắn phải trung thực

Mẫu thông điệp người dùng phù hợp:

> Yêu cầu đặt trước đã được gửi nhưng kết nối đến hệ thống kho bị ngắt trước khi xác minh kết quả. Tôi chưa gửi thêm yêu cầu để tránh đặt trùng. Cần kiểm tra trạng thái theo mã yêu cầu trước khi tiếp tục.

Không nói “đã đặt xong” nếu không có bằng chứng; cũng không nói “chưa đặt” chỉ vì response bị mất.

## 18. Quan sát hệ thống: logs, metrics và distributed traces

Một deployment nhiều gateway/LB khó chẩn đoán nếu chỉ nhìn log của MCP Server. Nên quan sát **từng hop** để xác định latency, buffering, disconnect và lỗi auth.

### 18.1. Những thông tin cần gắn với request

| Trường | Tác dụng |
|---|---|
| **serverId** | Xác định MCP Server. |
| **publicToolName/mcpToolName** | Định tuyến tool, tách tên public và tên gốc. |
| **transport** | streamable-http, không nhầm stdio/legacy. |
| **protocolRevision** | Chẩn đoán upgrade mismatch. |
| **correlationId** | Liên kết user request trong host và backend. |
| **traceId/spanId** | Liên kết spans qua các hops. |
| **jsonRpcId** | Ghép response trong connection/protocol context. |
| **httpStatus** | HTTP layer response. |
| **mcpErrorCategory** | Protocol/tool/business error classification. |
| **durationMs** | Đo latency ở một step. |
| **streamTerminationReason** | client_cancel, idle_timeout, upstream_reset... |
| **connectionGeneration** | Phân biệt reconnect và catalog cũ. |

**Không log raw bearer token, session ID nguyên văn, full JSON-RPC arguments hay nội dung tài liệu riêng tư**. Session/request IDs khác trace ID; không dùng các giá trị đó làm metric labels không giới hạn.

### 18.2. Metrics có ích cho gateway và server

| Metric khái niệm | Dùng để |
|---|---|
| **mcp_http_requests_total** | Request rate, HTTP status classes. |
| **mcp_http_request_duration_seconds** | p50/p95/p99 HTTP latency. |
| **mcp_tool_call_duration_seconds** | Latency của tools/call theo tool/outcome. |
| **mcp_active_sse_streams** | Số stream còn mở. |
| **mcp_sse_stream_disconnects_total** | Lỗi disconnect theo reason. |
| **mcp_sse_event_flush_delay_seconds** | Thời gian từ server emit tới client nhận (test/telemetry). |
| **mcp_gateway_upstream_reset_total** | Sự cố ở hop upstream. |
| **mcp_sessions_active** | Session stateful còn sống. |
| **mcp_session_not_found_total** | Lỗi session không thuộc backend. |
| **mcp_client_reconnect_total** | Reconnect rate. |
| **mcp_tool_unknown_completion_total** | Tool ghi có outcome chưa xác minh. |
| **mcp_auth_denied_total** | Auth/permission denials. |
| **mcp_request_queue_depth** | Pressure, backlog và slow consumer. |
| **mcp_retry_total** | Retry counts theo category, kiểm storm. |

Tên các metrics là **gợi ý do ứng dụng có thể tự triển khai**, không phải metric names mặc định của Spring AI/MCP SDK. Nếu dùng Micrometer/OTel, tránh duplicate instrumentation.

### 18.3. Trace span qua nhiều proxy

~~~text
Chat request trace
  ├─ model/tool selection
  ├─ MCP Client tools/call span
  │   ├─ gateway processing
  │   ├─ LB / upstream connection
  │   └─ MCP Server handler
  │       └─ StockService.getStock
  │           └─ DB query
  └─ final response composition
~~~

Hệ thống gateway có thể không tạo span hoặc không forward trace context trừ khi cấu hình riêng. Đừng giả định W3C traceparent luôn được truyền qua mọi HTTP/STDIO transport. **Correlation không phải authority** và không nên cho client-supplied trace headers tác động quyền.

### 18.4. Phân biệt 504 do gateway và tool error

Một tool có thể trả **isError:true** vì thiếu tồn kho dù HTTP 200 và MCP Server khỏe. Một gateway có thể trả HTTP 504 do idle timeout dù backend COMMIT. Dashboard phải giữ riêng:

- HTTP failures.
- JSON-RPC protocol errors.
- Tool business errors.
- Auth failures.
- Unknown business completion.
- Stream idle disconnects.
- Backpressure/overload.

Nếu gộp tất cả “non-success” vào HTTP 5xx, việc tuning timeout hoặc retry có thể làm tình hình tệ hơn.

## 19. Quy trình xử lý sự cố production theo triệu chứng

### 19.1. Triệu chứng: tools/list chạy, SSE không có event

1. Kiểm server có thật sự phát event theo SDK/revision không.
2. Test direct pod và qua gateway với **event-gate**.
3. Xem proxy_buffering, gzip, caching và WAF inspection.
4. Kiểm Accept/Content-Type, HTTP version conversion.
5. Kiểm client có dùng streaming body reader không.
6. Nếu đi qua nhiều hops, test từng hop để xác định vị trí mất flush.

**Đừng tăng tất cả timeout trước khi kiểm buffering**; stream bị đệm và stream bị cắt là hai lỗi khác nhau.

### 19.2. Triệu chứng: stream đứt đều sau một khoảng cố định

1. Đo thời gian từ byte/event cuối đến disconnect.
2. So từng idle timeout ở client, CDN, gateway, LB, ingress, server.
3. Kiểm heartbeat có thực sự đi qua mọi hop không.
4. Phân biệt request deadline với SSE idle lifetime.
5. Kiểm cloud LB connection lifetime cap nếu có.
6. Điều chỉnh theo policy và test reconnect/cleanup.

### 19.3. Triệu chứng: unknown session sau mở phiên

1. Xác nhận session mode thật và header được cấp.
2. Kiểm response header được forward/expose tới client.
3. Kiểm client có gửi lại session ID/cookie đúng không.
4. Ghi owner pod/route qua test telemetry.
5. Tìm cross-node routing do round-robin hoặc hash header sai.
6. Thiết kế sticky routing thật, backplane hoặc stateless nếu phù hợp.
7. Test reconnect sau pod owner bị xóa.

### 19.4. Triệu chứng: 401 sau proxy/TLS offload

1. Phân biệt 401 từ gateway hay resource server.
2. Kiểm audience/issuer/expiration và token forwarding.
3. Kiểm proxy không làm mất Authorization.
4. Kiểm trusted Forwarded/Host chain.
5. Kiểm browser CORS preflight riêng với request thật.
6. Không thử bằng admin token hay tắt auth để “sửa” production.

### 19.5. Triệu chứng: restart pod tạo request lặp

1. Kiểm LB automatic retry cho POST.
2. Kiểm host reconnect/retry policy.
3. Kiểm operationId/idempotency store và transaction state.
4. Kiểm client có nhầm JSON-RPC request ID với operation key không.
5. Kiểm server có graceful drain và outbox/audit phù hợp.
6. Dừng auto-retry tool ghi không an toàn và thực hiện reconciliation.

## 20. Chiến lược kiểm thử nhiều tầng trước khi phát hành

Không thể kết luận gateway “hỗ trợ streaming” chỉ từ việc HTTP 200 hoặc một unit test tool handler PASS. Cần kết hợp:

1. **Domain unit tests:** quy tắc inventory, quyền, idempotency không phụ thuộc MCP.
2. **MCP adapter/contract tests:** tools/list, tools/call, resources/read, prompts/get, schema và error mappings.
3. **Direct-to-pod real HTTP tests:** xác minh Streamable HTTP server chạy độc lập.
4. **Gateway/LB real HTTP tests:** cùng bộ contract tests qua full topology.
5. **SSE flush/lifecycle tests:** event-gate, slow consumer, cancellation, cleanup.
6. **Multi-pod tests:** stateful affinity hoặc stateless balancing.
7. **Security tests:** authn/authz, Host/Origin/Forwarded, CORS, session ownership.
8. **Fault injection:** timeout, reset, 503/429, pod restart, drain.
9. **Performance/soak tests:** active streams, queues, memory, p95/p99, reconnect storm.
10. **ChatClient fake-model tests:** routing/tool policies không cần live LLM.

### 20.1. So sánh direct-to-pod và qua gateway

~~~text
Test A: MCP SDK Client → http://pod:8080/mcp
Test B: MCP SDK Client → https://mcp.example.invalid/mcp
            (gateway → LB → ingress → pod)

Dùng:
  cùng protocol revision, caller/tenant,
  tool definitions và dữ liệu test.

So:
  method, headers, content type
  tools/list, tools/call, result/error
  auth/resource permissions
  SSE flush, disconnect, cancellation
  latency và streaming lifecycle
~~~

Nếu A PASS nhưng B FAIL, kiểm tra **routing, header stripping, TLS, CORS, buffering, timeout hoặc session affinity**. Nếu A/B đều FAIL, bắt đầu từ SDK/server/handler/security/backend.

### 20.2. MCP Client SDK test driver

~~~java
// PSEUDOCODE — interface do nhóm test tự định nghĩa.
// Không phải API của Spring AI hoặc MCP Java SDK.
public interface McpGatewayTestDriver extends AutoCloseable {
    void connectAndNegotiate(
        java.net.URI endpoint,
        TestIdentity identity
    );
    java.util.List<ToolDefinition> listTools();

    ToolResult callTool(
        String name,
        java.util.Map<String, Object> arguments
    );

    StreamProbe openServerStreamIfSupported();

    @Override
    void close();
}
~~~

Các kiểu **TestIdentity**, **ToolDefinition**, **ToolResult**, **StreamProbe** và driver là abstraction của test harness. Implementation thật phải dùng đúng **MCP Java SDK/revision**, kết nối/initialize/session, HTTP client, headers và subscriber/cancellation tương ứng.

### 20.3. Raw HTTP cho negative tests

MCP SDK Client chứng minh compatibility của hai phía. Raw HTTP client hữu ích để kiểm malformed JSON, unknown method, status/headers, Origin/CORS, forwarded header spoofing, Content-Type và SSE streaming. **Đừng coi HTTP 200 là tool success**; còn phải parse JSON-RPC id/result/error, isError và structuredContent.

### 20.4. Bài test first-event flush

~~~java
// PSEUDOCODE với test hook điều khiển event source.
GatewayStreamProbe probe =
    fixture.openSseStreamViaGateway();

probe.serverEmit("event-one");
assertTrue(
    probe.clientSaw(
        "event-one",
        java.time.Duration.ofSeconds(5)
    )
);

// Event #2 chưa được phát. Client đã thấy #1
// nên proxy không chờ EOF hoặc event #2.
assertFalse(probe.serverHasEmitted("event-two"));

probe.serverEmit("event-two");
assertTrue(
    probe.clientSaw(
        "event-two",
        java.time.Duration.ofSeconds(5)
    )
);

probe.clientClose();
assertTrue(
    probe.serverEventuallyHasNoActiveStream(
        java.time.Duration.ofSeconds(5)
    )
);
~~~

Các helpers là test abstractions phải tự triển khai. Khi test MCP thực, event source phải **phát messages hợp lệ với revision**; không tự chèn text tùy ý vào JSON-RPC response. Test cần chạy **through gateway** với bounded deadlines và cleanup cả khi assertions FAIL.

## 21. Ma trận kiểm thử gateway/load balancer

Mỗi ca có precondition, protocol revision, server mode, gateway/controller version, request, expected outcome và evidence. **NOT_APPLICABLE** chỉ đúng khi capability optional không được sản phẩm yêu cầu.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **G01** | Direct tools/list. | MCP result hợp lệ. |
| **G02** | Gateway tools/list. | Contract tương đương direct. |
| **G03** | Gateway get_stock. | availableQuantity đúng. |
| **G04** | Gateway reserve_stock có quyền. | Đúng một reservation. |
| **G05** | resources/read nếu hỗ trợ. | URI/dữ liệu đúng quyền. |
| **G06** | prompts/get nếu hỗ trợ. | Prompt hợp lệ, không leak. |
| **G07** | Path rewrite sai. | Routing mismatch được phát hiện. |
| **G08** | POST bị gateway chặn. | Không báo transport healthy. |
| **G09** | GET SSE khi hỗ trợ. | Stream nhận/đóng đúng. |
| **G10** | GET không hỗ trợ. | 405/behavior theo revision. |
| **G11** | DELETE session khi hỗ trợ. | Đóng đúng session. |
| **G12** | MCP-Protocol-Version bị strip. | Version mismatch được phát hiện. |
| **G13** | Mcp-Session-Id bị strip. | Session error được phát hiện. |
| **G14** | Authorization bị mất. | Reject an toàn. |
| **G15** | Accept bị sửa. | Negotiation mismatch rõ. |
| **G16** | Content-Type bị đổi. | Input validation/protocol failure. |
| **G17** | Unknown JSON-RPC method. | Protocol error đúng lớp. |
| **G18** | Unknown tool name. | Không nhầm method not found. |
| **G19** | Notification POST không có id. | HTTP acknowledgement theo contract. |
| **G20** | Response application/json. | Parse id/result/error đúng. |
| **G21** | SSE event đầu. | Đến client trước EOF. |
| **G22** | Compression delayed flush. | Test phát hiện cấu hình không phù hợp. |
| **G23** | Proxy buffering bật. | First-event test FAIL. |
| **G24** | WAF giữ toàn response. | Không đạt streaming SLO. |
| **G25** | SSE qua nhiều LB hops. | Không hop nào giữ event tới EOF. |
| **G26** | Client SSE đọc chậm. | Bounded queue/memory. |
| **G27** | Nhiều SSE streams đồng thời. | Giới hạn concurrency/cleanup. |
| **G28** | Client đóng stream. | No leak/no fake success. |
| **G29** | Gateway idle timeout ngắn. | Chẩn đoán đúng hop. |
| **G30** | Heartbeat qua gateway nếu hỗ trợ. | Không buffer heartbeat. |
| **G31** | Tool request deadline. | Timeout hữu hạn. |
| **G32** | GET SSE lifetime dài. | Policy reconnect/idle riêng. |
| **G33** | H2 client, H1 upstream. | Transport vẫn hợp lệ. |
| **G34** | TLS certificate/hostname sai. | Kết nối bị từ chối. |
| **G35** | Forwarded header giả. | Không tin dữ liệu client. |
| **G36** | Host/Origin không được phép. | Reject theo policy. |
| **G37** | Browser CORS OPTIONS. | Preflight đúng, không mở quyền. |
| **G38** | Browser cần đọc session header. | Expose-Headers đúng khi cho phép. |
| **G39** | Token sai issuer/audience. | Reject trước side effect. |
| **G40** | Read-only gọi reserve_stock. | Không ghi DB. |
| **G41** | Tenant A đọc resource tenant B. | Object-level deny. |
| **G42** | Stateful session tạo ở pod A. | Request tiếp đến owner/shared state. |
| **G43** | Hash session tới pod B. | Test phát hiện unknown session. |
| **G44** | Client SDK không giữ LB cookie. | Test phát hiện affinity failure. |
| **G45** | User B dùng session của A. | Không được truy cập. |
| **G46** | Stateless mode nhiều replicas. | Requests độc lập pod-local state. |
| **G47** | Pod owner restart. | Reconnect/re-establish hợp lệ. |
| **G48** | Server version mới đổi tool schema. | Refresh catalog/ToolCallbacks. |
| **G49** | Scale-down khi SSE mở. | Bounded drain/cleanup. |
| **G50** | Readiness false. | Ngừng new routing sau propagation. |
| **G51** | Graceful shutdown với in-flight read. | Kết thúc hoặc lỗi rõ theo deadline. |
| **G52** | reserve_stock COMMIT rồi mất response. | UNKNOWN và reconciliation. |
| **G53** | Gateway tự retry POST. | Không ghi trùng. |
| **G54** | HTTP 503/502. | Bounded retry/breaker theo server. |
| **G55** | HTTP 429. | Rate/backoff đúng policy. |
| **G56** | Connection refused. | Connect timeout hữu hạn. |
| **G57** | Upstream reset khi stream. | Không parse partial success giả. |
| **G58** | Log collector lỗi. | Không treo tool do optional telemetry. |
| **G59** | Hai tenants đồng thời. | Không trộn principal/context. |
| **G60** | Hai MCP Servers có tool cùng tên. | Route đúng serverId. |
| **G61** | Token/session ID trong logs. | Redaction, không lộ secret. |
| **G62** | Request malformed/quá lớn. | Bounded reject, không OOM. |
| **G63** | Reconnect storm sau rollout. | Jitter/backoff/quota. |
| **G64** | Event resumption khi hỗ trợ. | Scope, replay window và ownership đúng. |
| **G65** | Event resumption không hỗ trợ. | Không báo PASS giả. |
| **G66** | Gateway deploy khi SSE đang mở. | Drain/close behavior rõ. |
| **G67** | Browser CORS allowlist đổi. | Không tự bật wildcard credentials. |
| **G68** | Cloud LB timeout nhỏ hơn ingress. | Khoanh đúng hop gây disconnect. |
| **G69** | Nhiều pods chung data backend. | Parity và authorization. |
| **G70** | Upgrade MCP SDK. | Không regress protocol/transport. |

**Đây là ma trận đề xuất, không phải 70 bài test đã được chạy.** Nhóm test bắt buộc phụ thuộc sản phẩm; nếu server notifications/SSE là chức năng chính thì event flush, session routing và reconnect cần nằm trong nhóm P0, không chỉ kiểm cuối release.

## 22. Quy trình phát hành và nâng cấp an toàn

### 22.1. Trước triển khai

1. Khóa **Spring AI, MCP Java SDK, Spring Boot và MCP protocol revision**.
2. Chọn stateful/stateless, chứng minh capabilities thực.
3. Ghi topology gateway/LB/ingress và timeout của từng hop.
4. Kiểm cả POST JSON và SSE qua public-like hostname.
5. Kiểm TLS, audience, Origin/Host/Forwarded, CORS nếu cần.
6. Chốt tools/resources/prompts schema và migration strategy.
7. Kiểm metric/tracing/redaction theo từng server/stream.
8. Kiểm WAF/size/rate/backpressure budgets.
9. Kiểm session routing với ít nhất hai pods nếu stateful.
10. Test timeout-after-commit và idempotency/reconciliation.

### 22.2. Trong triển khai

~~~mermaid
flowchart TD
    BUILD["Build / version pin"] --> CANARY["Canary deployment"]
    CANARY --> CHECK["SDK contract + gateway SSE tests"]
    CHECK --> GATE{"Health/auth/stream/drain PASS?"}
    GATE -- No --> ROLLBACK["Hold/rollback"]
    GATE -- Yes --> SHIFT["Shift traffic gradually"]
    SHIFT --> DRAIN["Drain old pods"]
    DRAIN --> VERIFY["Verify streams, sessions, reconnects"]
    VERIFY --> DONE["Release complete"]
~~~

Một canary chỉ có liveness xanh không đủ; cần kiểm MCP methods và stream delivery qua proxy, nhất là khi nâng transport SDK hoặc thay ingress.

### 22.3. Sau triển khai

- So sánh 401/403, 429, HTTP 5xx, JSON-RPC errors, tool business errors.
- Theo dõi p95/p99, active streams, idle disconnects, reconnect storms.
- Kiểm unknown session rate và traffic giữa pods.
- Kiểm latency hop tới gateway và backend.
- Kiểm memory/CPU/thread/scheduler saturation.
- Kiểm operations UNKNOWN và reconciliation backlog.
- Kiểm tool catalog version và schema drift.
- Không đóng incident chỉ vì health endpoint trả 200.

### 22.4. Rollback không khôi phục session hoặc giao dịch

Server mới có thể cấp session ID hoặc thực thi giao dịch trước khi rollback. Host cần **re-discovery/re-auth** và đối soát operation status. Rollback không tự hủy reservation đã commit hoặc tự đưa session về node cũ.

### 22.5. Nâng cấp tool contract khi old/new pods cùng tồn tại

Nếu tools/list từ pod A có **reserve_stock v1** nhưng pod B có **reserve_stock v2** với required field khác, một load balancer không session-affine có thể khiến catalog mà model thấy không khớp server thực thi.

Cần chọn một chiến lược đã kiểm chứng:

1. Duy trì backward-compatible schema trong deployment window.
2. Versioned tool names/aliases đúng semantics và quyền.
3. Deploy backend hỗ trợ cả hai versions trong thời gian chuyển.
4. Phân vùng traffic theo client/contract version hoặc session nếu cần.
5. Refresh ToolCallback catalog/generation khi version thay đổi.
6. Không auto-map tool bằng fuzzy name.
7. Không chuyển POST tool ghi sang phiên bản khác sau timeout mà chưa kiểm operation status.

## 23. Bài thực hành: triển khai warehouse-mcp sau gateway

Chuẩn bị **hai MCP Server pods** có tools **get_stock**, **reserve_stock**, cùng fake/test database; thêm optional resource/prompt khi revision hỗ trợ, gateway/NGINX ingress test và một MCP Client SDK client.

### 23.1. Phần A — Baseline

1. Khóa versions và protocol revision.
2. Chạy Streamable HTTP endpoint nội bộ, ví dụ /mcp.
3. Dùng MCP Client test connect/negotiation theo revision.
4. Seed SKU-18 với onHand 70, reserved 28 → available 42.
5. Gọi tools/list và get_stock, validate structuredContent.
6. Gọi reserve_stock với operation ID được host quản lý.
7. Kiểm permission, schema và database side effects.
8. Lưu baseline traces/latency để so qua gateway.

### 23.2. Phần B — Proxy và streaming

1. Đặt gateway/LB trước pod với TLS test.
2. Giữ đúng HTTP methods, request/response headers và path.
3. Cấu hình response streaming/limits.
4. Test tools/list/call qua gateway.
5. Test event #1 trước event #2/EOF.
6. Thử compression/WAF và xác định buffering.
7. Gây slow consumer, kiểm bounded memory/queue.
8. Thử idle timeout và heartbeat nếu hỗ trợ.
9. Client đóng stream, kiểm cleanup.
10. Ghi unsupported capability minh bạch.

### 23.3. Phần C — Multi-pod và bảo mật

1. Chạy ít nhất hai backend pods và kiểm readiness.
2. Với stateless: requests có thể tới mọi healthy pod.
3. Với stateful: ghi owner pod sau khi cấp session.
4. Thử routing tiếp theo với header/cookie; tránh hash-only trap.
5. Restart pod owner, kiểm reconnect/session behavior.
6. Thử hai tenants, wrong token audience và read-only user.
7. Gửi Origin/Host/Forwarded giả, kiểm policy tại edge.
8. Thử browser CORS OPTIONS nếu sản phẩm hỗ trợ browser.
9. Không log raw token, session ID hay sensitive tool payload.
10. Kiểm per-resource và per-tool authorization ngay tại backend.

### 23.4. Phần D — Fault injection và rolling update

1. Mở SSE stream dài và một tools/call đang xử lý.
2. Đưa pod sang DRAINING, đánh readiness false.
3. Quan sát LB deregistration propagation và in-flight behavior.
4. Khởi động pod mới, reconnect và refresh catalog.
5. Giả lập reserve_stock COMMIT nhưng response bị cắt.
6. Query status bằng cùng operation ID, không tạo bản ghi thứ hai.
7. Inject 429, 502, 503, idle timeout và TCP reset.
8. Kiểm backoff/jitter, retry budgets và circuit breaker.
9. Kiểm docs-mcp hoặc MCP Servers khác vẫn khỏe khi inventory lỗi.
10. Kiểm logs/metrics/traces chỉ ra hop gây lỗi.
11. Thử nâng schema giữa hai pod versions và xác minh không gọi tool ghi sai contract.
12. Chạy test lại qua public-like URL sau rollback.

### 23.5. Điều kiện nghiệm thu

~~~text
Điều kiện                                                   | Kỳ vọng
-------------------------------------------------------------+--------
MCP SDK client gọi direct và qua gateway                    | PASS
tools/list/tools/call schema và result nhất quán            | PASS
Path/method/header đúng protocol revision                   | PASS
SSE event đầu đến client trước EOF                          | PASS
Không nhầm legacy SSE với Streamable HTTP                   | PASS
Không buffer vô hạn qua gateway/LB/ingress                  | PASS
Idle/request/write deadlines có phân loại                  | PASS
Stateful affinity hoặc stateless scale-out được chứng minh  | PASS
Session ID không thay OAuth/authorization                   | PASS
TLS/Origin/Host/Forwarded qua trusted boundary              | PASS
Bearer audience và tool/object scope chính xác              | PASS
Browser CORS đúng nếu có browser client                     | PASS
Rolling update có readiness/drain/reconnect                 | PASS
Tool ghi timeout không tạo giao dịch trùng                   | PASS
LB không retry POST side-effecting thiếu bảo đảm             | PASS
Slow consumer và active streams có giới hạn                 | PASS
Client cancel/close giải phóng stream/session              | PASS
Observability phân biệt gateway, MCP và backend errors      | PASS
Server khác không bị kéo sập khi inventory lỗi              | PASS
Unsupported capabilities được nêu NOT_APPLICABLE            | PASS
~~~

### 23.6. Câu hỏi tự kiểm tra

**Câu 1.** tools/list trả 200 qua gateway có chứng minh SSE streaming không?

**Gợi ý:** không; tools/list có thể trả JSON, phải test flush SSE trước EOF.

**Câu 2.** Vì sao proxy_buffering off ở ingress có thể chưa đủ?

**Gợi ý:** WAF, CDN hoặc cloud LB đứng trước vẫn buffer; phải test toàn bộ hops.

**Câu 3.** Vì sao hash Mcp-Session-Id có thể đưa session pod A sang B?

**Gợi ý:** initial request chưa có ID và pod A tạo ID không nhất thiết hash về A.

**Câu 4.** Sticky cookie có thay authentication không?

**Gợi ý:** không, session affinity không cấp quyền.

**Câu 5.** GET SSE stream có nên có cùng deadline với reserve_stock không?

**Gợi ý:** không nhất thiết; stream idle/reconnect và nghiệp vụ ghi là hai kiểu thời gian.

**Câu 6.** Timeout sau reserve_stock có bảo đảm chưa COMMIT không?

**Gợi ý:** không, phải đối soát theo operation ID.

**Câu 7.** Vì sao retry mọi HTTP POST /mcp có thể nguy hiểm?

**Gợi ý:** JSON-RPC body có thể chứa tool ghi đã commit.

**Câu 8.** Readiness false có ngăn mọi traffic ngay lập tức không?

**Gợi ý:** không; còn độ trễ propagation và in-flight requests.

**Câu 9.** WebFlux backpressure có bảo đảm cloud LB không buffer không?

**Gợi ý:** không; mỗi hop có queue/buffer riêng.

**Câu 10.** GET/DELETE/resumption có phải tính năng bắt buộc mọi revision không?

**Gợi ý:** không; kiểm theo capability/mode đã khóa.

**Câu 11.** CORS có thay OAuth và per-tool authorization không?

**Gợi ý:** không; CORS điều khiển browser access, không xác thực quyền.

**Câu 12.** Vì sao nâng MCP Java SDK cần chạy lại gateway integration tests khi unit tests xanh?

**Gợi ý:** transport framing, session và headers có thể đổi độc lập business logic.

## 24. Tổng kết

1. **Streaming đúng nghĩa là client nhận event khi stream còn mở**, không chỉ Content-Type text/event-stream.
2. **Streamable HTTP khác legacy HTTP+SSE**; test method/path/headers theo revision.
3. **Gateway/LB/ingress phải giữ nguyên nghĩa JSON-RPC**, không rewrite hoặc chèn nội dung tùy ý.
4. **Buffering, compression, WAF và idle timeout** là nguồn lỗi SSE phổ biến.
5. **Timeout phải được thiết kế theo từng hop**, tách operation deadline và stream lifetime.
6. **Heartbeat chỉ hữu ích khi thực sự qua toàn bộ hops**, không thay bảo mật.
7. **Stateless hỗ trợ scale ngang khi hợp đồng cho phép**, nhưng không xóa state nghiệp vụ.
8. **Stateful sessions cần routing owner/backplane thật**, không chỉ một header hay cache.
9. **Hash session header đơn thuần có thể sai ngay sau khi cấp session**; sticky cookie cũng cần SDK client hỗ trợ.
10. **TLS, trusted Forwarded/Host/Origin, token audience và per-tool authorization** phải được xử lý độc lập.
11. **NGINX/Kubernetes annotations là cấu hình phụ thuộc controller/version**, không portable.
12. **Không retry mù POST /mcp**, vì tool ghi có thể commit trước khi response mất.
13. **Readiness/drain/rolling updates/reconnect phải phối hợp**, không chỉ chờ grace period.
14. **SSE resumption không phải retry tools/call và không phải idempotency**.
15. **WebMVC/Servlet và WebFlux/reactive có lifecycle khác**, cần kiểm async/cancel/context.
16. **WAF, rate limits, bounded buffers và quotas** phải bảo toàn streaming lẫn an toàn.
17. **Logs, metrics, traces qua từng hop** giúp phân biệt gateway timeout với business error.
18. **So sánh direct-to-pod và through-gateway** để khoanh vùng lỗi.
19. **Multi-pod session, timeout-after-commit và rollout tests** quan trọng hơn một happy-path đơn lẻ.
20. **Mục tiêu là hợp đồng MCP đúng, phục hồi và kiểm soát quyền**, không chỉ endpoint trả 200.

Trong module **SPRING_AI_MCP**, ChatClient và MCP Client giúp ứng dụng AI gọi tools, resources và prompts qua hợp đồng thống nhất, nhưng **gateway hoặc load balancer là một phần của hợp đồng vận hành ấy**. Triển khai production thành công đòi hỏi **JSON-RPC đúng, SSE flush thật, phiên/tenant không bị lẫn khi phân phối nhiều nodes, nâng cấp có drain/reconnect an toàn và timeout không tạo tác dụng phụ lặp**. Những điều đó cần được kiểm chứng qua toàn bộ đường mạng, không chỉ bằng cấu hình trên giấy.
