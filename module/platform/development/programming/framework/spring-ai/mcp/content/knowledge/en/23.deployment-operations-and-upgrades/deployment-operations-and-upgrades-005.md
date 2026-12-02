# Mở rộng ngang theo yêu cầu session của phiên bản giao thức

## Bối cảnh và mục tiêu

Trong **Spring AI MCP** (`SPRING_AI_MCP`), ứng dụng Spring AI dùng MCP Client để lấy tools, resources, prompts và tích hợp lời gọi công cụ vào `ChatClient`. Khi nhiều người dùng cùng gọi các MCP tools, một MCP Server có thể cần **mở rộng ngang (horizontal scaling)** từ một tiến trình lên nhiều replicas phía sau load balancer. Nhưng tăng `replicas` không tự bảo đảm đúng giao thức: một request có thể phụ thuộc **session lưu tại replica trước** hoặc đã được thiết kế **stateless theo phiên bản mới**.

Bài trong chương **Triển khai, vận hành và nâng cấp** hướng dẫn quyết định **session affinity, stateless operation, distributed state và failover** dựa trên chính xác phiên bản MCP đang sử dụng. Kịch bản xuyên suốt là `orders-mcp`, server có `get_order_status` (chỉ đọc) và `create_return_request` (có side effect), phục vụ nhiều `ChatClient`.

Sau bài học, bạn có thể:

1. Phân biệt MCP **handshake era (`2025-11-25` và trước)** với **modern stateless (`2026-07-28`)**.
2. Giải thích cơ chế `initialize`, `Mcp-Session-Id`, HTTP 400/404, `DELETE`, sticky routing và SSE của legacy.
3. Quyết định khi nào dùng session affinity, owner directory, Spring AI `STATELESS` hoặc `MODERN`.
4. Thiết kế modern `_meta`, `server/discover`, MRTR sealed `requestState` và `subscriptions/listen` qua nhiều replicas.
5. Lưu business state qua explicit handles/shared database thay vì vô tình gắn với process.
6. Thiết kế rollout, graceful drain, authentication/tenant isolation, concurrency, idempotency và quan sát hệ thống.
7. Kiểm thử cross-pod, failover, protocol mismatch, continuation, catalog consistency và crash sau commit.

> **Mốc giao thức phải nhớ:** MCP `2026-07-28` đã phát hành, **bỏ `initialize` và protocol-level session**, mỗi request tự mang thông tin cần thiết. Spring AI có `STATELESS` (một biến thể triển khai server stateless cho legacy) và `MODERN` (hỗ trợ revision `2026-07-28`); **chúng không đồng nghĩa**. MCP Java SDK hiện đại có dòng hỗ trợ modern từ 2.2.0 theo tài liệu chính thức, nhưng phải kiểm hỗ trợ cụ thể trong dependency/BOM của dự án. Không áp quy tắc session của 2025 cho 2026 hoặc ngược lại.

## 1. Bản đồ phiên bản: yêu cầu session khác nhau

| Khía cạnh | MCP `2025-11-25` và handshake-era | MCP `2026-07-28` modern |
| --- | --- | --- |
| Bắt đầu kết nối logic | `initialize` → `notifications/initialized` | **Không** có handshake initialize |
| Khám phá capabilities | `InitializeResult` | `server/discover` nếu client muốn |
| Session giao thức | HTTP server **có thể** cấp `Mcp-Session-Id` | Đã **loại bỏ** `Mcp-Session-Id` |
| Protocol version | Negotiated khi initialize; HTTP version header theo contract | Mỗi request có version trong `_meta` và header HTTP |
| Client capabilities | Trao đổi trong initialize | Trong `_meta` từng request |
| Server-to-client input | Legacy server-to-client requests/streams | MRTR: `input_required` + `inputResponses` |
| HTTP transport | POST; GET SSE nếu hỗ trợ | POST với JSON hoặc short-lived SSE response |
| Thông báo cập nhật | Legacy notification, GET SSE nếu có | `subscriptions/listen` |
| SSE resumability | `Last-Event-ID` nếu implementation hỗ trợ | Không dùng cơ chế legacy `Last-Event-ID` |
| Scale-out | Nếu giữ session trong process, cần affinity/khôi phục state | Request giao thức có thể đến bất kỳ pod nào |
| State nghiệp vụ | Có thể lưu ở DB hoặc session; không nên lệ thuộc process | Explicit handle + shared durable storage |

**Hai khẳng định sai:** “MCP luôn cần sticky sessions” và “cứ dùng HTTP là MCP tự stateless”. Phải xác định **protocol revision + server transport implementation + capabilities** từ các phiên bản thật.

### 1.1. MCP session khác HTTP connection và business session

- **MCP protocol session:** phiên logic giữa MCP Client/Server trong handshake-era, có thể có session ID trên HTTP.
- **HTTP/TCP connection hoặc SSE stream:** kênh truyền; một MCP session legacy có thể đi qua nhiều HTTP requests/streams.
- **Business state:** giỏ hàng, draft, đơn hàng, job và approval; có thể tiếp tục tồn tại **trong modern không session**.
- **ChatClient conversation:** lịch sử hội thoại và vòng model–tool; không đồng nghĩa với MCP session hay ID của user.

Không dùng `Mcp-Session-Id` hoặc JSON-RPC `id` để phân quyền nghiệp vụ thay actor đã xác thực.

## 2. Legacy Streamable HTTP: session được cấp thế nào?

Client `2025-11-25` có thể khởi tạo:

~~~http
POST /mcp HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"support-app","version":"1.0"}}}
~~~

Server **có thể** phản hồi với session ID trong HTTP response chứa `InitializeResult`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: opaque-7c19

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"orders-mcp","version":"1.0"}}}
~~~

Session ID ở đây chỉ để minh họa; production cần ID khó đoán, hợp lệ theo spec, không tiết lộ nội bộ. Nếu server **đã cấp** ID, client phải gửi lại trên các HTTP requests tiếp theo:

~~~http
POST /mcp HTTP/1.1
Mcp-Session-Id: opaque-7c19
MCP-Protocol-Version: 2025-11-25
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-101"}}}
~~~

Đây là phần `tools/call` sau khi client đã hoàn thành `notifications/initialized`. Không phải mọi server legacy đều cấp header session; nếu không cấp thì client **không tự sinh** một giá trị và coi đó là ID do server sở hữu.

### 2.1. Phân biệt 400, 404 và 405

| Tình huống `2025-11-25` | Hành vi giao thức | Ứng xử |
| --- | --- | --- |
| Server yêu cầu session nhưng thiếu header (ngoài initialize) | Server **nên** trả HTTP 400 | Kiểm client/proxy và lifecycle |
| Session đã chấm dứt/không tồn tại | Server **phải** trả HTTP 404 | Client **phải** khởi tạo lại `initialize` không mang ID cũ |
| Client gửi `DELETE` để kết thúc session | Có thể trả 405 nếu không hỗ trợ | Không coi 405 là backend tool failure |

**404 vì session expired** không giống 404 do path sai. Phân loại dựa trên HTTP context, session header và phase, không retry vô hạn cùng ID đã chết.

### 2.2. Mất session không chứng minh nghiệp vụ thất bại

Nếu `create_return_request` đã commit trên server trước khi proxy cắt response, client có thể mất session và nhận 404 ở lần kế tiếp. **Không được suy “transaction đã rollback”**. Cần idempotency/status lookup ở backend để biết kết quả.

## 3. Vì sao load balancing round-robin có thể làm hỏng legacy?

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant LB as Load Balancer
    participant A as pod-A
    participant B as pod-B
    C->>LB: initialize without session ID
    LB->>A: Forward
    A-->>C: 200 + Mcp-Session-Id = S7
    C->>LB: tools/call + S7
    LB->>B: Round-robin
    B-->>C: 404 unknown session
    Note over C: B không biết S7 do A lưu trong memory
~~~

Nếu MCP Server giữ session runtime trong tiến trình, request S7 đến pod-B sẽ không tìm thấy runtime session đã được tạo ở pod-A. Tăng từ 1 lên 3 replicas có thể **giảm độ tin cậy**, dù mọi pod đều healthy.

### 3.1. Cần chia sẻ những loại state nào?

| State | Ví dụ | Có chuyển qua Redis key-value là xong? |
| --- | --- | --- |
| Mapping session ID → owner | `S7 → pod-A` | Có thể làm session-aware router |
| Negotiated protocol/capabilities | Context của SDK session | Chỉ khi SDK hỗ trợ khôi phục từ store |
| HTTP SSE stream đang mở | Socket thuộc pod-A | **Không**; socket không dịch chuyển qua Redis |
| Pending elicitation/sampling | Server-to-client exchange | Cần session-aware runtime design |
| Progress/event replay | Events cho một SSE stream | Cần event store và replay semantics |
| Business return draft | `draftId` | Nên lưu shared backend |
| Idempotency record | Key + payload + outcome | Nên lưu shared durable/transactional store |

**Redis ghi session ID không tự đồng bộ state của SDK hoặc di chuyển open SSE connection**. Chọn routing hoặc transport có implementation thích hợp.

## 4. Chiến lược A: session affinity cho server legacy

Trong mô hình này, mọi HTTP requests có session S7 được route về owner pod-A, kể cả POST, GET/SSE và DELETE nếu được dùng:

~~~mermaid
flowchart TD
    Client["Client with S7"] --> Gateway["Session-aware gateway"]
    Gateway --> Mapping["Lookup owner: S7 to pod-A"]
    Mapping --> A["pod-A handles S7"]
    Gateway -.-> B["pod-B does not own S7"]
    Gateway -.-> C["pod-C does not own S7"]
~~~

**Ưu điểm:** tương thích khi runtime giữ session in-memory; ít sửa handler. **Nhược điểm:** pinning làm lệch tải, active SSE streams khó drain, pod crash làm mất phiên và scale-down cần special policy.

### 4.1. Cookie affinity có đủ không?

Một ingress có thể hỗ trợ sticky cookies, nhưng MCP Client SDK **không bắt buộc** phải quản lý cookie giống trình duyệt. Nếu client không gửi cookie từ initialize sang `tools/call` hoặc GET SSE, affinity thất bại. Vì vậy **test với client SDK thật** trước khi chọn cookie-based routing.

### 4.2. Không hash tùy ý session ID tới pods

Giả sử pod-A cấp một session ID ngẫu nhiên. Việc route `hash(sessionId) % replicaCount` **không đảm bảo** chọn A. Cần **session owner directory** hoặc định dạng ID có owner/shard được tạo theo thiết kế an toàn. Một header chưa được xác thực không tự được dùng làm permission.

## 5. Chiến lược B: session-aware gateway có owner directory

Một gateway do đội platform triển khai có thể lưu mapping:

~~~text
On initialize response from pod-A:
    read Mcp-Session-Id = S7
    record S7 -> pod-A with TTL/lease

On next request carrying S7:
    authenticate caller and select correct MCP resource
    validate session binding/known owner
    forward to pod-A

On expired/unknown S7:
    do not choose random backend
    return legacy-expired behavior
    allow client to reinitialize without old ID
~~~

Đây là **pseudocode ứng dụng**, không phải chức năng mặc định của Kubernetes Service hay Spring AI starter.

Các điểm cần kiểm:

- Session mapping có TTL, owner generation và cleanup khi server kết thúc session.
- Khi pod owner chết, mapping bị invalid; không pin vĩnh viễn vào endpoint không tồn tại.
- Gắn owner lookup với principal/tenant/context đã được xác thực.
- Không dùng raw session ID làm metric label; tránh logging raw session IDs/secrets.
- Có đường xử lý rolling drain cho old sessions, new sessions và network partition.
- Gateway không giả vờ khôi phục một session runtime mà SDK không hỗ trợ.

### 5.1. Chia sẻ session ở tầng SDK có dễ không?

Phải xác minh SDK transport có extension/shared session store **với đầy đủ runtime semantics**. Một cache ghi `sessionId → metadata` chưa đủ cho open streams, pending server-to-client requests, progress và per-client state. Nếu không có distributed session implementation tương thích, **session affinity** có thể an toàn/đơn giản hơn.

## 6. Chiến lược C: Spring AI `STATELESS` cho legacy

Spring AI có mode HTTP `STATELESS` hướng tới request/response không giữ session qua các lần gọi, phù hợp cloud-native:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        protocol: STATELESS
~~~

`STATELESS` trong Spring AI là **mode của starter**, khác `MODERN` theo revision `2026-07-28`. Trong các phiên bản server stateless được tài liệu hỗ trợ:

- Không duy trì MCP session giữa các requests.
- Có thể phục vụ tools/resources/prompts mang tính request-local.
- Có hạn chế đối với server-to-client message requests (ví dụ elicitation, sampling, ping ở giao thức cũ).
- Không thể giữ business state quan trọng trong field của một singleton/pod mà mong replica khác đọc được.
- Cần test client/SDK support và khả năng stream/notification đúng use case.

Đừng tự coi property `protocol: STATELESS` là cơ chế authentication, distributed transaction hay hỗ trợ toàn bộ features của `STREAMABLE`.

## 7. Legacy SSE, Last-Event-ID và session routing

Trong handshake-era, Streamable HTTP có thể dùng GET/SSE và POST response streams. Khi server hỗ trợ resumability, client có thể gửi `Last-Event-ID` để khôi phục đúng stream:

~~~http
GET /mcp HTTP/1.1
Accept: text/event-stream
Mcp-Session-Id: S7
MCP-Protocol-Version: 2025-11-25
Last-Event-ID: stream-3-event-57
~~~

**Đây là ví dụ legacy**, không bảo đảm mọi SDK/server đã có event store. Nếu resume được hỗ trợ:

1. Server phải giữ/retrieve events và nhận diện đúng originating stream.
2. Không replay một event sang session/stream/tenant khác.
3. Event IDs và retention phải phù hợp timeout/reconnect.
4. Không gửi lại cùng message qua nhiều streams không đúng contract.
5. Việc đứt stream không mặc nhiên nghĩa là client đã cancel operation.

Với pod-A đang giữ SSE socket, Redis có thể lưu events nhưng **không di chuyển socket**. Một client reconnect sang pod-B chỉ hoạt động nếu SDK/replay architecture thật sự hỗ trợ.

**Modern `2026-07-28` đã bỏ cơ chế resume `Last-Event-ID` kiểu legacy.** Không áp cùng test resume cho hai eras; khi modern stream đứt, xử lý outcome và tái gửi request theo idempotency/authorization policy, không giả định có stream replay.

## 8. Spring AI cấu hình legacy Streamable HTTP

Ví dụ với WebMVC starter:

~~~xml
<!-- Cần Spring AI BOM / Spring Boot version phù hợp -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp
~~~

Server `STREAMABLE` dùng các phương thức/transport legacy theo version được hỗ trợ. **Nó không tự bật session-aware ingress hoặc distributed session store**. Nếu dùng WebFlux, chọn starter `spring-ai-starter-mcp-server-webflux` và xử lý reactive/non-blocking phù hợp; `type: SYNC/ASYNC` thay đổi lập trình model, không phải lựa chọn session routing.

Client legacy theo cấu hình được tài liệu mô tả có thể dùng:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              endpoint: /mcp
~~~

Không chèn một `Mcp-Session-Id` tĩnh bằng WebClient filter. **Transport MCP Client phải quản lý initialize/headers/lifecycle**, rồi gateway route theo owner nếu server cấp session ID.

## 9. Modern 2026-07-28: mỗi request tự mô tả

Trong modern, **không có `initialize`, `notifications/initialized` hay `Mcp-Session-Id`**. Client có thể gọi `server/discover` để học capabilities/versions, nhưng đó không phải handshake tạo phiên.

Ví dụ một modern request rút gọn:

~~~http
POST /mcp HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: get_order_status

{"jsonrpc":"2.0","id":101,"method":"tools/call","params":{"name":"get_order_status","arguments":{"orderId":"ORD-101"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{},"io.modelcontextprotocol/clientInfo":{"name":"support-app","version":"1.0"}}}}
~~~

Response minh họa khi tool hoàn tất:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "result": {
    "resultType": "complete",
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-101 đang được vận chuyển."
      }
    ]
  }
}
~~~

`resultType: complete` của modern phân biệt với `input_required` khi cần thêm thông tin. Không thêm `resultType` như yêu cầu bắt buộc của mọi legacy `2025-11-25` response.

### 9.1. Per-request metadata và HTTP headers

| Vị trí | Trường | Ý nghĩa |
| --- | --- | --- |
| HTTP | `MCP-Protocol-Version` | Phiên bản, phải khớp `_meta` |
| HTTP | `Mcp-Method` | Tên JSON-RPC method, phục vụ routing |
| HTTP khi áp dụng | `Mcp-Name` | Tool/prompt/resource tương ứng |
| `params._meta` | `io.modelcontextprotocol/protocolVersion` | Version cho request |
| `params._meta` | `io.modelcontextprotocol/clientCapabilities` | Client capabilities liên quan |
| `params._meta` | `io.modelcontextprotocol/clientInfo` | Client identity metadata, nếu gửi |

Server cần kiểm **header/body agreement**. Modern `HeaderMismatch` (`-32020`) không phải business authorization error. `Mcp-Method`/`Mcp-Name` giúp gateway route, **không tự cấp quyền** hoặc đảm bảo caller được phép truy cập tool.

### 9.2. Round-robin trong modern

~~~mermaid
sequenceDiagram
    participant C as Modern MCP Client
    participant LB as Round-robin LB
    participant A as pod-A
    participant B as pod-B
    C->>LB: POST tools/list + _meta
    LB->>A: Forward
    A-->>C: tools/list
    C->>LB: POST tools/call + _meta
    LB->>B: Forward
    B->>B: Load authorized business state
    B-->>C: Tool result
~~~

**Protocol không đòi sticky routing**, vì mỗi request tự chứa version/capabilities. Nhưng nếu pod-A giữ business draft trong RAM và pod-B không truy cập được, ứng dụng vẫn lỗi. Modern giải quyết **protocol session requirement**, không tự đồng bộ database, authentication policy, secrets hoặc business transactions.

## 10. Modern MRTR: yêu cầu shared request-state secret

Modern dùng **Multi Round-Trip Requests (MRTR)** để yêu cầu thêm client input mà không cần server-initiated request qua một session. Handler có thể trả `resultType: input_required`, chứa yêu cầu elicitation và `requestState` đã được server niêm phong; client gửi `inputResponses` ở lần gọi sau.

~~~mermaid
sequenceDiagram
    participant C as Modern MCP Client
    participant LB as LB
    participant A as pod-A
    participant B as pod-B
    C->>LB: tools/call draft_return
    LB->>A: Forward
    A-->>C: input_required + sealed requestState
    Note over C: UI ghi nhận input/confirmation hợp lệ
    C->>LB: tools/call with inputResponses + requestState
    LB->>B: Forward
    B->>B: Verify state, actor and domain policy
    B-->>C: complete result
~~~

Trong Spring AI modern server được tài liệu mô tả, có property `spring.ai.mcp.server.modern.request-state-secret`. Khi không cấu hình, server có thể tạo khóa ngẫu nhiên **theo instance**: pod-B **không thể** xác thực `requestState` do pod-A phát và continuation phải quay lại A. Điều này làm xuất hiện **affinity requirement ở mức implementation dù modern protocol stateless**.

Ví dụ cấu hình secrets chung:

~~~yaml
spring:
  ai:
    mcp:
      server:
        protocol: MODERN
        modern:
          request-state-secret: ${MCP_MRTR_STATE_SECRET}
          request-state-ttl: 10m
~~~

Thư viện/tài liệu hiện hành có yêu cầu khóa `request-state-secret` tối thiểu 32 bytes cho phương án này; dùng secret manager hoặc Kubernetes Secret, cấp quyền đọc hẹp. Các replicas phải sử dụng **khóa tương thích**, có kế hoạch rotation/TTL và kiểm API SDK thực tế.

**Không nhầm sealed requestState với business approval:** tiếp tục kiểm principal, tenant, object, xác nhận người dùng và hiệu lực ở round thứ hai. Nếu secret đổi khi rolling deploy, pending continuations có thể thất bại; không tự giả định SDK hỗ trợ multi-key keyring.

### 10.1. MRTR không được dùng làm thăm dò có side effect

Khi test pod-A → pod-B, dùng fixture an toàn. Nếu tool tạo refund, bắt buộc giữ idempotency, confirmation và transaction; việc continuation được xác nhận crypto **không cho phép** chạy thao tác tài chính tùy tiện.

## 11. Modern subscriptions/listen và cache catalog

Modern sử dụng `subscriptions/listen` cho các notifications theo subscribe/notify (như list changed/resource updated); không dùng legacy GET SSE session để broadcast tự do. Một listen request có thể có response stream kéo dài:

- Stream hiện mở thuộc **instance đang giữ HTTP response đó**.
- Khi pod chết hoặc connection ngắt, client cần **re-subscribe** theo contract/SDK, không tự chuyển socket sang pod khác.
- Nếu pod-B thay đổi catalog nhưng subscription đang ở pod-A, cần shared event bus hoặc cơ chế phân phối events xuyên replicas để subscriber nhận đúng.
- Events và subscriptions phải có lifecycle, authorization, TTL/limits và bảo vệ cross-tenant.
- Reverse proxy idle timeout/keepalive phải phù hợp với long-lived streams; graceful shutdown phải xử lý streams.

### 11.1. Modern cache hints

`tools/list`, `prompts/list` và `resources/list` có thể mang `ttlMs` và `cacheScope` theo modern revision. Khi scale-out:

1. Các replicas phải công bố schemas tương thích trong thời gian mixed-version rollout.
2. `PUBLIC` chỉ áp dụng nếu dữ liệu thực sự công khai; tenant-specific catalog phải có scope riêng.
3. TTL/cache invalidation cần nhất quán với event notifications và quyền.
4. Catalog cache không thay server-side authorization tại `tools/call`.

**Modern stateless không đồng nghĩa không có streaming**: streams thuộc từng request, không phải protocol-level session. Legacy `Last-Event-ID` và modern `subscriptions/listen` là các cơ chế khác nhau.

## 12. Business state phải nằm ở explicit handles/shared backend

Ví dụ một quy trình hoàn trả:

~~~text
prepare_return(orderId) -> {"draftId":"DRAFT-42"}
submit_return(draftId, idempotencyKey) -> {"returnRequestId":"RET-98"}
~~~

`draftId` là **application handle**, không phải `Mcp-Session-Id`. Mỗi replica cần lấy draft bằng ID từ shared backend rồi **kiểm actor/tenant/ownership/expiry/state** trước khi đọc hoặc cập nhật.

~~~text
return_draft:
  draft_id
  tenant_id
  owner_subject
  order_id
  status
  version
  expires_at

idempotency_record:
  tenant_id
  actor_id
  operation
  key_hash
  normalized_payload_hash
  outcome_status
  result_reference
~~~

Đây là **domain schema gợi ý**, không phải MCP schema. Với nhiều replicas, cần unique constraints/optimistic locking hoặc transaction/lease thích hợp; `ConcurrentHashMap` trong một JVM không đủ bảo vệ chống double-submit.

### 12.1. Java service minh họa

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReturnDraftService {

    private final ReturnDraftRepository drafts;
    private final ReturnPolicy policy;

    public ReturnDraftService(
            ReturnDraftRepository drafts,
            ReturnPolicy policy) {
        this.drafts = drafts;
        this.policy = policy;
    }

    @Transactional(readOnly = true)
    public ReturnDraftView getDraft(
            AuthenticatedActor actor, String draftId) {
        ReturnDraft draft = drafts
                .findVisibleTo(draftId,
                        actor.tenantId(), actor.subject())
                .orElseThrow(ResourceNotAccessibleException::new);
        policy.requireCanRead(draft, actor);
        return new ReturnDraftView(
                draft.id(), draft.status(), draft.expiresAt());
    }
}
~~~

`ReturnDraftRepository`, `ReturnDraft`, `ReturnPolicy`, `AuthenticatedActor`, `ReturnDraftView` và exception đều là **types do ứng dụng định nghĩa**, cần triển khai thật. Đoạn code minh họa vì sao không dựa vào session map SDK để lấy business object. Với write operation phải có confirmation, idempotency, concurrency controls và audit.

## 13. Cấu hình Spring AI MCP Server và Client modern

Theo tài liệu Spring AI hỗ trợ MCP revision `2026-07-28`, một WebMVC server có thể dùng:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 2.0.0
        type: SYNC
        protocol: MODERN
        modern:
          mcp-endpoint: /mcp
          request-state-secret: ${MCP_MRTR_STATE_SECRET}
          request-state-ttl: 10m
          list-ttl: 0
~~~

Chọn starter `spring-ai-starter-mcp-server-webmvc` hoặc `spring-ai-starter-mcp-server-webflux` phù hợp execution model. Spring AI modern dùng API SDK mới, nên phải khóa Spring AI/MCP Java SDK phiên bản tương thích và test đăng ký `@McpTool`/`@McpResource`/`@McpPrompt` qua transport thật.

Client modern ở các Spring AI versions có property này:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.test
              endpoint: /mcp
              protocol: MODERN
~~~

Điểm cần chú ý:

- `protocol: MODERN` là **lựa chọn phiên bản** ở connection, không phải chỉ thị “bỏ session bằng cách xóa header” đối với server legacy.
- Với modern, client không chờ `initialize` và server không được yêu cầu `Mcp-Session-Id`.
- Nếu Spring AI starter cũ không nhận property này, **không suy** rằng client đã chuyển sang modern.
- `request-state-secret` phải lấy từ secret manager, không để literal trong source control.
- `server/discover` và mọi client capabilities cần được kiểm theo version, không giả định toàn bộ MCP SDKs tự động fallback cùng cách.
- Kết nối qua TLS, kiểm authority/audience/Origin và domain authorization độc lập với transport session.

### 13.1. Modern có thể chạy STDIO không?

Có thể, với starter/SDK hỗ trợ. Tuy nhiên **STDIO không phải HTTP round-robin load balancing**: client/host khởi chạy tiến trình và giao tiếp qua pipes. Mở rộng ngang STDIO là mở rộng số host/processes hoặc chuyển use case sang HTTP service được điều phối. Ở modern, một STDIO process không được suy rằng mọi requests qua nó cùng một conversation/session.

### 13.2. Không lấy chỉ số initialize làm thước đo modern

Một dashboard có `initialize_success_rate=0` có thể **bình thường với modern**, vì protocol bỏ initialize. Đo `server/discover` (nếu dùng), per-request validation, model tool calls, in-flight operations, errors và business outcomes.

## 14. Version-aware gateway khi phục vụ cả legacy và modern

Trong giai đoạn nâng cấp, có thể có hai nhóm clients cùng tồn tại. Một kiến trúc dễ kiểm là tách endpoints hoặc pools:

~~~mermaid
flowchart TD
    L["Legacy clients 2025"] --> Gateway["Gateway / Ingress"]
    M["Modern clients 2026"] --> Gateway
    Gateway -->|"Legacy endpoint + owner routing"| Legacy["Legacy STREAMABLE pool"]
    Gateway -->|"Modern endpoint + round robin"| Modern["Modern pool"]
    Legacy --> DB["Shared business database"]
    Modern --> DB
~~~

Ví dụ `/mcp/legacy` và `/mcp/modern` là **đường dẫn gợi ý**, không phải endpoints mặc định mà Spring AI sinh ra cùng lúc. Nếu cùng một endpoint phải nói hai eras, cần SDK/server/gateway **thực sự hỗ trợ** version negotiation/routing và bộ integration tests đầy đủ.

### 14.1. Quy tắc điều phối theo loại request

| Request | Quy tắc hợp lý |
| --- | --- |
| Legacy `initialize` chưa có session ID | Chọn replica có thể nhận phiên mới |
| Legacy request mang session ID | Route về owner hoặc distributed session runtime tương thích |
| Legacy không có ID nhưng server yêu cầu | Không tự gán session; từ chối theo policy |
| Legacy session unknown/expired | 404/reinitialize, không thử random pod |
| Modern `2026-07-28` POST hợp lệ | Any healthy compatible replica |
| Modern MRTR continuation | Any replica **nếu** sealed-state secret và backend tương thích |
| Modern `subscriptions/listen` | Duy trì response stream của một request, re-subscribe khi đứt |
| Body/header/version mismatch | Reject, không silent downgrade |

Gateway phải bảo toàn security context và kiểm đúng resource endpoint. Với modern, `Mcp-Method`/`Mcp-Name` là headers thuận tiện cho routing/metering **nhưng server phải xác minh chúng khớp JSON body**. Một header tự khai `Mcp-Name: approve_refund` không phải authorization cho tool đó.

### 14.2. Tránh routing dựa trên cookie không được client gửi

Nếu legacy dùng session-affinity cookie, chạy một test MCP Client thật:

~~~text
initialize on A
  -> inspect Set-Cookie and MCP-Session-Id
tools/list
  -> verify client returned cookie/session header
tools/call
  -> verify target pod
GET/SSE (if enabled)
  -> verify target pod and stream continuity
~~~

Nếu transport SDK không giữ cookies giữa các thao tác, cần owner-aware routing dựa trên session mapping hoặc thay mô hình. **Không kết luận “ingress sticky đã bật” đồng nghĩa session routing đã đúng**.

### 14.3. Khác biệt giữa session owner và pod health

Owner directory có thể vẫn trỏ `S7 → pod-A` ngay khi pod-A OOM/restart. Khi kiểm:

1. Owner còn nhận traffic được không?
2. Session S7 còn thực sự tồn tại ở server không?
3. Pod-A có restart cùng tên nhưng state đã mất không?
4. Có route nhầm S7 sang generation mới không?

Dùng **pod UID/instance generation và lease TTL** thay vì chỉ IP/name khi phù hợp; không ủy thác việc xác nhận session tồn tại cho một cache được cập nhật chậm.

## 15. Kubernetes: deployment mẫu cho modern ba replicas

Ví dụ này dành cho **modern stateless HTTP**. Image, resource budgets, secrets và endpoints là giả lập; cần thay bằng cấu hình đã xác minh tại môi trường thật:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-mcp-modern
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-mcp-modern
  template:
    metadata:
      labels:
        app: orders-mcp-modern
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: server
          image: registry.example.invalid/orders-mcp:2.0.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: MCP_MRTR_STATE_SECRET
              valueFrom:
                secretKeyRef:
                  name: orders-mcp-mrtr-key
                  key: shared-key
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 250m
              memory: 384Mi
            limits:
              cpu: "2"
              memory: 1024Mi
---
apiVersion: v1
kind: Service
metadata:
  name: orders-mcp-modern
spec:
  selector:
    app: orders-mcp-modern
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**Những gì YAML này chưa làm:**

- Không tạo Kubernetes Secret; phải provision với key length và access policy phù hợp.
- Không tự bật Spring Boot Actuator readiness/liveness probes; nếu endpoints không tồn tại, toàn bộ pods có thể không ready.
- Không tạo OAuth/TLS/Origin/DNS rebinding policy, NetworkPolicy, rate limits hoặc ingress.
- Không tạo HPA; `replicas: 3` là ba bản sao cố định.
- Không bảo đảm business state được shared, transactions idempotent hay SSE streams được chuyển sau crash.
- Không bảo đảm image được ký/pin digest. Production cần supply-chain policy và secret rotation.

**Không áp nguyên mẫu lên legacy `STREAMABLE` có in-memory session.** Kubernetes Service round-robin không có hiểu biết về `Mcp-Session-Id` và có thể gây 404. Cần chọn owner-aware router/affinity hoặc chuyển sang mode/protocol phù hợp.

### 15.1. Scale based on more than CPU

Các chỉ số nên xét:

- Số active in-flight tool calls và bulkhead rejections.
- p95/p99 MCP handler latency.
- DB pool saturation, queue length và downstream rate limits.
- Open legacy sessions theo pod.
- Số SSE/subscription streams đang mở.
- Memory/GC, CPU, process restarts và errors.
- Business success rate và unknown-outcome writes.

HPA custom metrics cần metrics adapter/configuration thật; không tự có chỉ vì Spring AI/Actuator. Với legacy affinity, scale-down phải hiểu **active sessions**, không chỉ CPU.

## 16. Graceful draining và rolling shutdown

Khi deployment muốn xóa pod-A:

~~~text
Legacy stateful:
  stop assigning NEW sessions to A
  keep existing S7 requests routed to A while draining
  wait within a bounded drain window
  close/expire sessions according to policy
  clients reinitialize if state cannot survive

Modern:
  stop accepting NEW requests on A
  finish in-flight requests if possible
  close streaming subscriptions gracefully
  clients can send NEW requests to B/C
  MRTR continuation survives only if keys/backend state match
~~~

**Readiness=false không tự là session draining.** Một ingress có thể ngừng route **cả phiên cũ** đến pod vừa bị loại khỏi endpoints. Nếu legacy cần giữ session trong drain window, phải có gateway behavior riêng cho existing sessions, hoặc chấp nhận mất session/reinitialize như một trade-off đã test.

### 16.1. Pod crash khác planned drain

Planned drain có thời gian/notifications để phục hồi; crash/OOM/node loss có thể làm mất in-memory sessions, SSE responses và pending tasks ngay lập tức. Không hứa “zero-downtime” chỉ vì `terminationGracePeriodSeconds` lớn. Cần kiểm trường hợp **SIGKILL**/node failure và kết quả backend state.

### 16.2. Khi một action đang ghi dữ liệu

Với `create_return_request`, một pod có thể bị dừng sau COMMIT nhưng trước response. Client modern có thể retry ở pod-B; client legacy có thể phải reinitialize trước. **Cả hai cần shared idempotency/outcome reconciliation**, không chỉ session pinning.

## 17. Rolling upgrades, canary và compatibility

Chuyển handshake-era sang modern là **breaking wire-level migration**:

~~~text
Stage 0: inventory clients, sessions, tools and protocol versions
Stage 1: pin current Spring AI/MCP Java SDK versions
Stage 2: build and test modern server pool separately
Stage 3: create version-aware endpoints/routing
Stage 4: canary supported modern clients
Stage 5: measure routing, MRTR, subscriptions, auth, tool correctness
Stage 6: migrate clients by cohorts
Stage 7: drain legacy sessions, then decommission legacy pool
~~~

### 17.1. Ma trận compatibility

| Client | Legacy `STREAMABLE` | Legacy `STATELESS` | `MODERN` |
| --- | --- | --- | --- |
| `2025-11-25`-only | Có thể tương thích theo handshake/SDK | Có thể nếu client/feature set phù hợp | Không tự tương thích |
| `2026-07-28`-only | Không tự tương thích | Không tự tương thích | Tương thích khi version/capabilities đúng |
| Dual-era SDK client | Cần chọn legacy mode | Cần mode stateless legacy phù hợp | Cần chọn modern/negotiation hợp lệ |

Bảng là **nguyên tắc**, không cam kết về mọi bản SDK. Có SDK hỗ trợ auto negotiation/downgrade có kiểm soát, SDK khác cần cấu hình explicit. Kiểm connection mode của **mỗi client đã deploy** chứ không suy từ version Spring Boot.

### 17.2. Tránh schema drift giữa pods

Ví dụ:

~~~text
tools/list -> pod A:
  create_return_request(reason: string)

tools/call -> pod B:
  create_return_request(reasonCode: enum)
~~~

Nếu catalog/contract khác nhau, modern round-robin có thể gây invalid args dù không còn session. Legacy cũng có thể gặp khi reinitialize sang version khác. Lựa chọn:

- Giữ backward-compatible handlers và catalog trong mixed-version window.
- Version-aware routing tới homogeneous pools.
- Revalidate `tools/list` cache khi metadata thay đổi.
- Contract tests `list on A → call on B`.
- Canaries theo tenant/client cohort; không đổi schema nhạy cảm bất ngờ.

### 17.3. MRTR secret và version rotation

Khi pods dùng secret khác, continuation `input_required` từ A sang B có thể bị từ chối. Nếu SDK hỗ trợ key-ring, giữ khóa cũ trong một grace period; nếu **không hỗ trợ**, có thể cần làm mới các pending workflows một cách rõ ràng. Không log sealed state, không dùng plaintext secret trong image hoặc ConfigMap công khai.

### 17.4. Lỗi version không phải lý do bỏ qua auth

Modern `-32022 UnsupportedProtocolVersion` và legacy negotiation failures phải được xử lý bằng compatibility policy minh bạch. Không downgrade để vượt token audience, Origin hoặc authorization; không gửi credentials của một resource sang server khác không được cấp phép.

## 18. Bảo mật qua mọi replica

`Mcp-Session-Id` ở legacy là session identifier, **không phải access token cấp quyền**. `clientInfo`, `clientCapabilities` và `Mcp-Name` ở modern cũng không tự tạo quyền. Trên cả hai eras:

1. Xác thực caller trong HTTP transport qua cơ chế phù hợp (ví dụ OAuth2 Resource Server).
2. Kiểm token issuer, audience, thời hạn, scope và principal theo policy.
3. Kiểm tenant/object authorization trên **mỗi `tools/call`**.
4. Kiểm Origin/DNS rebinding/TLS boundaries ở đúng lớp.
5. Không cho user tự đổi tenant trong tool arguments để mở rộng quyền.
6. Kiểm resource URI, confirmation và idempotency với side-effect tools.
7. Không tin route header tự khai nếu không kiểm khớp body.
8. Giữ cùng một policy và cùng key material cần thiết trên các pods.

### 18.1. Session hijacking/misrouting

Legacy session owner directory cần:

- Session IDs khó đoán/không tiết lộ.
- Binding với authenticated principal/tenant và TTL theo policy.
- Invalidation khi session đã terminated hoặc owner generation đổi.
- Không trả tenant-specific data qua session của user khác.
- Không gắn raw session ID vào metric labels.

Một access token hết hạn giữa session **vẫn phải bị từ chối ở request mới**. Sticky routing không phải xác thực.

### 18.2. MRTR không thay confirmation

Một `requestState` niêm phong có thể chứng minh server đã phát state trước, nhưng **không tự chứng minh một người đã xác nhận hoàn tiền**. Vẫn phải kiểm approval record gắn actor/operation/object, TTL, segregation of duties và idempotency.

### 18.3. Request headers modern cần validation

Gateway dùng `Mcp-Method` và `Mcp-Name` để meter hoặc route theo nhóm tools phải chặn spoofing và bảo toàn canonical headers. Backend modern cần phát hiện header khác JSON-RPC `method`/`params.name`, không cho giả alias để tới pool có đặc quyền cao hơn.

## 19. Idempotency và trạng thái sau khi pod đột ngột chết

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant A as pod-A
    participant DB as Shared Database
    participant B as pod-B
    C->>A: create_return_request(key=req-17)
    A->>DB: Commit return request
    DB-->>A: Committed
    Note over A: Pod crash before response
    C--xA: EOF or timeout
    C->>B: Query outcome / safe retry with same key
    B->>DB: Check idempotency record
    DB-->>B: Already committed
    B-->>C: Stored logical result
~~~

Idempotency key phải bind với **trusted actor, tenant, operation, normalized payload** và được lưu durable. Nếu cùng key nhưng payload khác, reject. Nếu operation đang in-progress, trả trạng thái pending/controlled retry; không chạy hai transactions đồng thời trên hai pods.

### 19.1. Gợi ý policy

~~~text
start logical operation
  -> authenticate + authorize
  -> claim idempotency key atomically
  -> if already committed with same payload:
         return stored result
  -> if in progress:
         return pending/conflict as policy defines
  -> verify confirmation and state in transaction
  -> execute write with unique business constraint
  -> commit outcome and idempotency record
  -> reply
~~~

Đây là pseudocode; transaction/order of locks, rollback, external payment calls và outbox cần implementation thật. Không tự retry write tools chỉ vì `Mcp-Session-Id` hết hạn hoặc modern request stream bị cắt.

### 19.2. Long-running jobs và task handles

Thay vì giữ session chỉ để theo dõi báo cáo dài:

~~~text
start_report(parameters) -> jobId
get_report_status(jobId) -> PENDING | COMPLETE | FAILED
read_report(jobId) -> authorized result
~~~

Backend job store cần TTL, tenant scoping, leases/fencing và retry budget. Nếu dùng **Tasks extension** ở modern, kiểm SDK/capabilities thật; không giả định mọi MCP Server tự hỗ trợ `tasks/*`.

### 19.3. Cancellation không bảo đảm rollback

Đứt SSE stream, HTTP timeout hoặc client cancellation không tự dừng backend. Khi pod chết, external job có thể vẫn chạy; cần worker lease fencing, idempotency và reconciliation. Một response lỗi **không chứng minh** database không commit.

## 20. Quan sát hệ thống và chọn SLO cho từng era

| Metric (tên minh họa) | Ý nghĩa |
| --- | --- |
| `mcp_requests_total{era,method,outcome}` | Lưu lượng/lỗi theo revision |
| `mcp_legacy_sessions_active{pod}` | Số phiên legacy còn trong pod |
| `mcp_legacy_session_route_miss_total` | Session bị route nhầm owner |
| `mcp_legacy_reinitializations_total` | Client tạo lại session sau 404 |
| `mcp_sse_open_streams{pod}` | Long-lived streams/subscriptions |
| `mcp_inflight_requests{pod,tool_group}` | Concurrency/capacity |
| `mcp_mrtr_continuation_reject_total` | Secret/TTL/authorization mismatch |
| `mcp_catalog_schema_mismatch_total` | Chênh lệch contract giữa pods |
| `mcp_unknown_write_outcome_total` | Side-effect outcome chưa rõ |
| `mcp_tool_duration_seconds` | Latency p50/p95/p99 |
| `mcp_retry_attempts_total` | Retry amplification |
| `mcp_pod_drain_duration_seconds` | Chi phí thời gian rolling shutdown |

Các tên là **custom metrics minh họa**, không khẳng định Spring AI/MCP Java SDK đã xuất mặc định. Dùng labels low-cardinality; raw userId, orderId, bearer token, session ID, MRTR sealed state và request ID không phù hợp metrics labels.

### 20.1. Tracing

~~~text
HTTP user request
  -> ChatClient / model selects tool
  -> MCP Client POST /mcp
  -> Gateway selects pod/version pool
  -> MCP handler authenticates and authorizes
  -> Domain DB transaction
  -> MCP response or timeout
  -> ChatClient final response
~~~

Ghi span và correlation ID, nhưng không đưa raw tool arguments/PII vào logs. JSON-RPC `id` chỉ ghép request-response, không phải global tracing ID.

### 20.2. SLO khác nhau

Với **legacy stateful**: initialize success, 404 session miss/reinitialize rate, SSE continuity, drain duration và active sessions quan trọng.

Với **modern stateless**: per-request protocol validation, cross-pod latency, MRTR continuation rate, subscription reconnect, catalog cache correctness và business consistency quan trọng. Một chỉ số “số session modern = 0” **là điều bình thường**, không phải lỗi.

## 21. Ma trận kiểm thử 44 ca về session và scale-out

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| H01 | Legacy initialize trên A, server cấp S7 | Client nhận session header S7 |
| H02 | Legacy tools/list với S7 đến A | Thành công |
| H03 | S7 bị route tới B không biết S7 | Bị từ chối/404 session expired |
| H04 | Legacy thiếu header khi server yêu cầu | HTTP 400 theo contract |
| H05 | Legacy request mang ID expired trả 404 | Client reinitialize không mang ID cũ |
| H06 | Legacy DELETE supported | Session cleanup |
| H07 | Legacy DELETE unsupported | 405 được xử lý |
| H08 | Legacy SSE GET đúng owner | Events đúng client |
| H09 | Legacy SSE bị cắt, server không có event store | Không giả replay thành công |
| H10 | Legacy Last-Event-ID hỗ trợ | Chỉ replay đúng stream |
| H11 | Hai sessions cùng một connection pool | Không trộn messages |
| H12 | Cookie affinity không được SDK gửi | Integration test phát hiện |
| H13 | Owner directory stale sau restart | TTL/generation invalidation |
| H14 | Pod-A crash giữa read-only tool | Lỗi bounded và cleanup |
| H15 | Pod-A crash sau write commit | Không double-submit |
| H16 | New initialize khi A đang draining | Không tạo phiên mới tại A |
| H17 | Old session trong drain window | Route đúng owner hoặc fail/reinitialize rõ |
| H18 | Spring AI STATELESS read-only tool | Hoạt động không nhờ session memory |
| H19 | STATELESS dùng capability legacy không hỗ trợ | Test phát hiện |
| H20 | Modern tools/list trên pod-A | Success với per-request _meta |
| H21 | Modern tools/call trên pod-B | Success không cần MCP session ID |
| H22 | Modern server/discover | Trả supported versions/capabilities |
| H23 | Modern gửi initialize thay discover | Không được coi thành handshake hợp lệ |
| H24 | Modern thiếu required _meta fields | Bị từ chối theo contract |
| H25 | Modern HTTP version khác body _meta | Header mismatch |
| H26 | Modern Mcp-Method khác JSON body | Error HeaderMismatch |
| H27 | Modern Mcp-Name khác params.name | Error HeaderMismatch |
| H28 | Modern resultType=complete | Được parse đúng |
| H29 | Modern MRTR A→B, shared secret | Continuation thành công |
| H30 | MRTR secret khác nhau giữa A/B | Continuation bị từ chối |
| H31 | MRTR requestState bị sửa hoặc hết hạn | Bị từ chối |
| H32 | MRTR actor/tenant thay đổi giữa rounds | Không bypass quyền |
| H33 | Modern subscriptions/listen stream mất | Re-subscribe theo protocol |
| H34 | Event từ B đến subscriber ở A | Shared event bus khi cần |
| H35 | Mixed-version pods tools/list/schema drift | Contract test phát hiện |
| H36 | Legacy client vào modern-only endpoint | Fail/route tương thích rõ |
| H37 | Modern client vào legacy-only endpoint | Fail/route tương thích rõ |
| H38 | Modern 3 replicas dùng shared backend | Business state nhất quán |
| H39 | Hai replicas submit một draft đồng thời | Idempotency/constraint ngăn trùng |
| H40 | Client token hết hạn khi reconnect | 401/403 theo policy, không bypass |
| H41 | Session ID của tenant khác bị phát lại | Không trả dữ liệu |
| H42 | Catalog cache của tenant A dùng ở B | Không leak |
| H43 | HPA scale-down có active legacy sessions | Policy tránh mất phiên ngoài ý muốn |
| H44 | Rollout/rollback, shutdown | Không orphan streams/jobs hoặc secrets |

### 21.1. Test ép chuyển pod

**Legacy:**

~~~text
1. Start A, B with separate in-memory legacy sessions.
2. Force initialize to A and capture Mcp-Session-Id S7.
3. Force next tools/list to B using S7.
4. Expect session rejection, not a normal result.
5. Enable session-aware routing and call with S7 again.
6. Expect gateway forwards to A and succeeds.
~~~

Nếu bước 3 vẫn thành công, kiểm server có đang chạy `STATELESS` hay một shared-session implementation không; hoặc ingress vẫn route lại A.

**Modern:**

~~~text
1. Start modern replicas A/B/C with same API and backend.
2. Send tools/list to A.
3. Send tools/call to B.
4. Send prompts/list to C.
5. All succeed with valid per-request metadata, no MCP session ID.
6. Kill A and verify authorized read continues on B/C.
~~~

### 21.2. Test dữ liệu bên dưới chứ không chỉ HTTP 200

Mỗi test nên kiểm HTTP status, JSON-RPC result/error, `CallToolResult.isError` khi liên quan, target pod, số requests nhận được và **DB state**. Đặc biệt timeout sau commit có thể trả HTTP failure nhưng business operation đã thành công.

## 22. Java thuần: một policy router dễ unit test

Đoạn Java dưới là **chính sách điều phối minh họa**, không phải API MCP Java SDK, bộ giải mã HTTP hoặc gateway production:

~~~java
import java.util.Optional;

enum RouteKind {
    MODERN_ANY_REPLICA,
    LEGACY_CREATE_SESSION,
    LEGACY_ROUTE_OWNER,
    LEGACY_MISSING_SESSION,
    LEGACY_UNKNOWN_SESSION,
    UNSUPPORTED_VERSION
}

record IncomingMcpRequest(
        String protocolVersion,
        String rpcMethod,
        String sessionId) {}

record RouteDecision(RouteKind kind, String targetPod) {}

@FunctionalInterface
interface SessionOwnerDirectory {
    Optional<String> findOwner(String sessionId);
}

final class McpRoutingPolicy {

    RouteDecision decide(
            IncomingMcpRequest req,
            SessionOwnerDirectory directory) {

        if ("2026-07-28".equals(req.protocolVersion())) {
            return new RouteDecision(
                    RouteKind.MODERN_ANY_REPLICA, null);
        }

        if ("2025-11-25".equals(req.protocolVersion())) {
            String session = req.sessionId();
            if (session == null || session.isBlank()) {
                if ("initialize".equals(req.rpcMethod())) {
                    return new RouteDecision(
                            RouteKind.LEGACY_CREATE_SESSION, null);
                }
                return new RouteDecision(
                        RouteKind.LEGACY_MISSING_SESSION, null);
            }

            return directory.findOwner(session)
                    .map(owner -> new RouteDecision(
                            RouteKind.LEGACY_ROUTE_OWNER, owner))
                    .orElseGet(() -> new RouteDecision(
                            RouteKind.LEGACY_UNKNOWN_SESSION, null));
        }

        return new RouteDecision(
                RouteKind.UNSUPPORTED_VERSION, null);
    }
}
~~~

**Giới hạn của ví dụ:** policy giả định pool legacy **bắt buộc có session ID** sau initialize, không áp cho server legacy không cấp session hoặc `STATELESS`. Nó chỉ nhận hai version, không parse/validate JSON-RPC body/headers, chưa xác thực caller, chưa theo dõi owner lease hay routing vào sockets/SSE. Modern case vẫn cần reject method không hợp protocol (như `initialize`) ở tầng decoder/server. Không đưa lớp này thẳng vào gateway production.

### 22.1. JUnit 5 kiểm tra nhánh định tuyến

~~~java
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class McpRoutingPolicyTest {

    private final McpRoutingPolicy policy =
            new McpRoutingPolicy();
    private final Map<String, String> owners =
            Map.of("S7", "pod-A");
    private final SessionOwnerDirectory directory =
            id -> Optional.ofNullable(owners.get(id));

    @Test
    void modernDoesNotRequireProtocolSession() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2026-07-28", "tools/call", null),
                directory);
        assertEquals(RouteKind.MODERN_ANY_REPLICA,
                result.kind());
        assertNull(result.targetPod());
    }

    @Test
    void legacyKnownSessionGoesToOwner() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", "S7"),
                directory);
        assertEquals(RouteKind.LEGACY_ROUTE_OWNER,
                result.kind());
        assertEquals("pod-A", result.targetPod());
    }

    @Test
    void legacyUnknownSessionNotRoutedRandomly() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", "bad"),
                directory);
        assertEquals(RouteKind.LEGACY_UNKNOWN_SESSION,
                result.kind());
    }

    @Test
    void legacyInitializeCreatesNewOwnerRoute() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "initialize", null),
                directory);
        assertEquals(RouteKind.LEGACY_CREATE_SESSION,
                result.kind());
    }

    @Test
    void legacyMissingIdIsNotInitialize() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "2025-11-25", "tools/call", null),
                directory);
        assertEquals(RouteKind.LEGACY_MISSING_SESSION,
                result.kind());
    }

    @Test
    void unknownVersionDoesNotSilentlyDowngrade() {
        var result = policy.decide(
                new IncomingMcpRequest(
                        "future", "tools/call", null),
                directory);
        assertEquals(RouteKind.UNSUPPORTED_VERSION,
                result.kind());
    }
}
~~~

Các tests này không chứng minh Spring AI transport đã khởi tạo session hay ingress đã route đúng. Production cần parser/validator, auth, mapping và network integration tests với MCP SDK thật.

### 22.2. Phải thêm các integration assertions

- Proxy giữ đúng `MCP-Protocol-Version` và `_meta`.
- Modern `Mcp-Method`/`Mcp-Name` khớp JSON body; mismatches bị chặn.
- Legacy owner lookup đúng sau pod restart và generation update.
- Các requests đã authenticated vẫn giữ đúng principal/tenant khi proxy.
- GET/SSE legacy không được route nhầm vào replica khác.
- MRTR continuation có thể chạy cross-pod khi cấu hình secret chung.
- No false success/no double commit khi pod chết trong tool call.

## 23. Bài thực hành: tăng orders-mcp từ một lên ba pods

**Mục tiêu:** so sánh hai deployments `STREAMABLE` (legacy có session) và `MODERN`, chạy lỗi có kiểm soát, chứng minh an toàn/độ tin cậy với ba replicas.

### Bước 1. Chuẩn bị fixtures

- Pin versions Java/Spring Boot/Spring AI/MCP Java SDK hỗ trợ các modes cần kiểm.
- Tạo test database orders `ORD-A-1` thuộc tenant A, `ORD-B-1` thuộc tenant B.
- Công bố `get_order_status` và `create_return_request` có idempotency.
- Dùng fake credentials và auth policy giống nhau trên mọi pod.
- Chuẩn bị reverse proxy test cho phép ép request tới A/B/C và đo per-pod request count.

### Bước 2. Baseline legacy một pod

~~~text
initialize
notifications/initialized
tools/list
tools/call get_order_status
close / terminate session
~~~

Ghi negotiated protocol version, liệu server có phát `Mcp-Session-Id` hay không, đúng format/tool result và cleanup. **Không tự tạo session ID nếu server không cấp**.

### Bước 3. Chứng minh 404 khi route nhầm owner

Chạy ít nhất hai replicas giữ session riêng. Ép initialize tới A, gọi `tools/list` với S7 tới B. Kiểm 404/session rejection theo implementation; bật affinity rồi xác nhận request tới A thành công. Nếu không tái hiện được, xác minh server thật có stateful sessions, không đang chạy `STATELESS` hoặc owner mapping vô tình có sẵn.

### Bước 4. Test legacy drain

Cho A vào draining khi có session active; kiểm không tạo phiên mới tại A, nhưng phiên cũ vẫn được route đúng trong window hoặc client nhận expired/reinitialize có kiểm soát. Thử SSE GET và cleanup nếu đã bật.

### Bước 5. Modern với ba replicas

Cấu hình `MODERN` server/client ở endpoint riêng. Thử:

~~~text
server/discover (optional)
tools/list -> pod-A
tools/call get_order_status -> pod-B
prompts/list -> pod-C
~~~

Không có initialize/MCP session ID. Xác minh headers và `_meta` theo `2026-07-28` trong cả requests.

### Bước 6. MRTR trên hai pods

Một tool test dùng `input_required`, `requestState` và `inputResponses`. Round đầu ở A, continuation ở B phải thành công khi dùng cùng secret. Thử negative cases với secret khác, state bị sửa, TTL hết và actor/tenant sai. **Không dùng nghiệp vụ tài chính thật** để thực hiện fault injection.

### Bước 7. Crash sau DB commit

Gửi `create_return_request` với idempotency key; sau commit của pod-A, cắt connection/kill pod-A trước response. Trên pod-B, tra trạng thái và xác nhận **một** logical mutation, không rollback suy đoán hoặc tạo thêm bản ghi.

### Bước 8. Mixed-version catalog

Thử list tool trên pod-A, call trên pod-B khi các pods chạy bản build khác nhau. Phải giữ backward-compatible schema hoặc version-route tới pool đồng nhất. Không silent-cast arguments sai kiểu để “giữ hoạt động”.

### Bước 9. Security và observability

- Access token thiếu/sai audience bị từ chối trên mọi pod.
- Session ID/`requestState` không được sử dụng thay authentication.
- Tenant A không đọc được object tenant B.
- Cache catalog/notifications không leak dữ liệu riêng.
- Metrics phân biệt modern/legacy, không log raw tokens hoặc session IDs.
- Thu p95 latency, in-flight requests và session route misses.

### Bước 10. Báo cáo bằng chứng

| Tiêu chí | Bằng chứng |
| --- | --- |
| Protocol/BOM compatibility | Version và mode mỗi endpoint |
| Legacy session behavior | Initialize response headers, 400/404, owner route |
| Legacy drain | New/old session routing và kết thúc có kiểm soát |
| Modern cross-pod | tools/list/tools/call trên nhiều pods, không session |
| Modern MRTR | Shared request-state secret và continuation |
| Modern subscriptions | Re-subscribe/event bus nếu bật |
| Auth/tenant | Không bypass giữa pods |
| Data consistency | Exactly one logical return request sau crash |
| Catalog/schema | Không mixed-version drift không tương thích |
| Capacity | p95, active calls, replica load |
| Cleanup | Không orphan streams/jobs/processes/secrets |

**Tiêu chí hoàn thành:** bạn chứng minh bằng request traces và backend state rằng **session routing đúng theo era**, các replica phục vụ requests an toàn, failover không tạo side effect trùng, và rolling upgrades không âm thầm thay đổi hợp đồng hoặc quyền người dùng.

## 24. Bảng xử lý sự cố vận hành

| Triệu chứng | Nguyên nhân có thể | Cách kiểm |
| --- | --- | --- |
| Legacy `tools/call` trả 404 khi thêm replicas | Sai pod owner | Session routing/affinity |
| Legacy trả 400 sau initialize | Header session bị strip/mất | MCP Client/proxy logs đã lọc |
| Sticky cookie bật nhưng không hiệu quả | MCP SDK không giữ cookie | Test POST/GET thực |
| Owner mapping sống nhưng pod đã restart | Stale owner generation | TTL/lease/invalidation |
| Legacy SSE mất message khi rollover | Stream đóng, không có event replay | Event store/Last-Event-ID nếu hỗ trợ |
| `STATELESS` chạy nhưng elicitation không làm việc | Mode thiếu legacy feature đó | Chọn compatible transport/mode |
| Modern từ chối initialize | Legacy client gọi nhầm endpoint | Chọn đúng client protocol/URL |
| Modern lỗi HeaderMismatch `-32020` | Headers không khớp body | Proxy rewrite/version metadata |
| Modern MRTR continuation ở pod B fail | Secret khác pod A | Shared secret, TTL, rotation |
| Modern gọi request thành công nhưng draft mất | Business state lưu pod memory | Durable DB + explicit handle |
| Modern subscriptions/listen mất events | Subscriber trên A, event tại B | Shared pub/sub và re-subscribe |
| tools/list một schema, tools/call schema khác | Mixed-version replicas | Canary/contract test/route generation |
| Ready probes luôn fail | Actuator endpoints không có | Bật/config Spring health probes |
| Scale-down cắt phiên đang xử lý | Readiness làm mất routing old sessions | Draining strategy riêng |
| Khi failover xuất hiện duplicate return | Retry không idempotent | Transactional dedup/reconciliation |
| Session còn mà user token expired | Nhầm session với auth | Verify token mỗi request |
| Modern pod A OK, B trả 403 | Policy/clock/issuer khác nhau | Auth config parity |
| Chỉ có STDIO nhưng bật HTTP Service | Nhầm transport với network | Chọn HTTP deployment hoặc host scaling |
| HPA tăng pods nhưng p95 xấu hơn | DB bottleneck/queue, sticky imbalance | Backend metrics + capacity tests |

### 24.1. Runbook 10 câu hỏi

~~~text
1. Protocol revision hiện tại: 2025 handshake hay 2026 modern?
2. Spring AI server mode: STREAMABLE, STATELESS hay MODERN?
3. Có initialize hoặc server/discover? Có session ID thật không?
4. Gateway route đúng owner/era/healthy replica không?
5. HTTP headers, _meta và JSON body có khớp?
6. Có SSE legacy, subscriptions modern hoặc MRTR continuation?
7. Shared secrets, database, idempotency, TTL có đồng bộ không?
8. Schema catalog, auth policy và clocks có giống giữa pods?
9. Lỗi đến từ HTTP, JSON-RPC, tool result hay backend?
10. Cross-pod, crash-after-commit và rolling tests đã PASS chưa?
~~~

Không xử lý 404 session sai pod bằng cách tắt auth, không xử lý MRTR secret mismatch bằng retry vô hạn, không xử lý schema drift bằng việc xóa validation.

## 25. Tổng kết

- **Version MCP quyết định kiến trúc session.** `2025-11-25` và handshake-era có initialize và có thể có HTTP session ID; `2026-07-28` modern bỏ handshake/session.
- Legacy stateful server giữ session trong memory cần **affinity/session owner routing** hoặc session store/runtime có khả năng phục hồi thật. Round-robin có thể dẫn đến 404.
- **`Mcp-Session-Id` không tự là token xác thực**. Khi session expired, client reinitialize theo contract; dữ liệu nghiệp vụ có thể vẫn đã commit.
- Spring AI `STATELESS` là mode legacy stateless; `MODERN` là revision 2026 có wire contract riêng.
- Modern `_meta` và HTTP version/method/name headers cho phép **per-request routing**, miễn server validate và các replicas xử lý backend state nhất quán.
- Modern MRTR vẫn cần **shared sealing secret** trong implementation Spring AI nếu continuation ở pod khác; không phải mọi trạng thái được đồng bộ tự động.
- `subscriptions/listen` có response stream sống ở một instance, phải re-subscribe khi đứt và dùng shared events khi cần.
- Legacy `Last-Event-ID` chỉ có tác dụng khi server hỗ trợ resumability; không áp semantics đó cho modern.
- **Business state** cần explicit handles, shared DB/queue, tenant authorization, concurrency control và idempotency.
- HPA, rolling upgrade, health, readiness và drain phải xem active sessions/streams và backend load; không chỉ đếm pods.
- **Bảo mật vẫn ở mỗi request**, dù legacy có sticky session hay modern không session.
- Khi timeout/crash sau commit, **không retry mù write tools** và không tự báo rollback.
- Nâng cấp cần version-aware routing/endpoints, schema compatibility, MRTR secret plan, canary và rollback.
- **Bằng chứng thực** là integration tests cross-pod/failover/auth/schema/data, không phải YAML `replicas: 3`.

**Tài liệu tham khảo chính để đối chiếu giao thức và phiên bản:**

- MCP `2025-11-25` Streamable HTTP, session management và resumability: https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
- MCP `2026-07-28` core, statelessness và per-request `_meta`: https://modelcontextprotocol.io/specification/2026-07-28/basic
- Thông báo phát hành MCP `2026-07-28`: https://blog.modelcontextprotocol.io/posts/2026-07-28/
- Spring AI MCP Server Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html
- Spring AI Streamable HTTP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-streamable-http-server-boot-starter-docs.html
- Spring AI Stateless HTTP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-stateless-server-boot-starter-docs.html
- Spring AI Modern MCP Server: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-modern-server-boot-starter-docs.html
- Spring AI MCP Client Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- MCP Java SDK modern: https://java.sdk.modelcontextprotocol.io/latest/server-modern/
- Kubernetes Deployment/rolling updates: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/

Khi triển khai production, **khóa versions thực**, đối chiếu khả năng của đúng Spring AI/MCP Java SDK artifact và test protocol era đang phục vụ; không dùng một quy tắc sticky session cho tất cả các MCP servers chỉ vì chúng cùng dùng HTTP.
