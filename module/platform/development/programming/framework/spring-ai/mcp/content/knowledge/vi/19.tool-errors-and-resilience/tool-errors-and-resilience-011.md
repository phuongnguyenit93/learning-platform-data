# Phục hồi client sau server restart mà không lặp thao tác nghiệp vụ

Trong chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ** của module **SPRING_AI_MCP**, bài này hướng dẫn xử lý một tình huống thường bị đánh giá thấp: **MCP Server khởi động lại khi Spring AI MCP Client đang gọi một tool**, làm ứng dụng mất kết nối và không biết liệu thao tác nghiệp vụ đã được thực hiện hay chưa.

Module **SPRING_AI_MCP** giúp xây dựng MCP Server và Client, kết nối `ChatClient` với tools, resources, prompts qua Model Context Protocol, lựa chọn `stdio`/Streamable HTTP, kiểm soát quyền truy cập và xử lý các lỗi khi gọi công cụ. Trong hệ thống thật, **khôi phục transport** chỉ là một nửa bài toán. Một `cancel_order` có thể đã commit vào cơ sở dữ liệu trước khi server restart, nhưng phản hồi `tools/call` bị mất. Nếu host lập tức gửi lại cùng tool với một request mới, đơn hàng, giao dịch thanh toán hoặc thông báo có thể bị xử lý **hai lần**.

Bài này tập trung vào hai mục tiêu độc lập:

1. **Phục hồi kết nối MCP an toàn:** phát hiện mất kết nối, tạo lại client/session, thực hiện handshake theo protocol version, khám phá lại danh mục và thay callback đang dùng.
2. **Phục hồi kết quả nghiệp vụ an toàn:** lưu operation ledger, dùng idempotency key và backend reconciliation, phân biệt `UNKNOWN` với `FAILED`, tuyệt đối không tự lặp hành động có tác dụng phụ khi thiếu bằng chứng.

Các ví dụ xuyên suốt sử dụng:
- `lookup_order`: công cụ đọc trạng thái đơn hàng, không có side effect theo hợp đồng.
- `cancel_order`: công cụ hủy đơn có side effect và yêu cầu quyền, có thể cần phê duyệt.
- `orders-mcp`: MCP Server chạy qua Streamable HTTP hoặc `stdio`.
- `OrderService`: backend nghiệp vụ và kho lưu giao dịch.

> **Phạm vi phiên bản:** MCP Server có thể chạy qua nhiều transport và thế hệ giao thức. Ví dụ JSON-RPC `initialize` và `notifications/initialized` minh họa luồng khởi tạo của **những phiên bản MCP sử dụng handshake đó**; một số thế hệ/giao thức khác có cơ chế discovery/lifecycle khác. Tên bean, Java methods của `McpSyncClient`/`McpAsyncClient`, thuộc tính auto-reconnect và cách làm mới `ToolCallbackProvider` **không được giả định thống nhất ở mọi Spring AI/MCP Java SDK**. Bài sử dụng Java thuần cho state machine, SQL cho idempotency, cùng pseudocode tại ranh giới SDK. Khi triển khai, đối chiếu đúng bản dependency và kiểm tra payload/lifecycle thực. Vòng Content QA chuyên môn được dành cho STEP 6 NEW.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **server restart**, network timeout, HTTP session expiration, `stdio` process EOF, lỗi OAuth và lỗi giao thức.
2. Giải thích vì sao `McpClient` kết nối lại thành công **không có nghĩa tool request cũ chưa được thực thi**.
3. Thiết kế state machine riêng cho **connection lifecycle** và **business invocation lifecycle**.
4. Phát hiện request đang `IN_FLIGHT` có **kết quả chưa xác minh** và đưa về trạng thái `UNKNOWN` sau khi kết nối đứt.
5. Dùng **operation ID**, **idempotency key**, **request fingerprint** và **transactional operation ledger** để chặn xử lý trùng.
6. Phân biệt **retry an toàn** ở tool chỉ đọc với **reconcile trước retry** ở tool có side effect.
7. Phục hồi MCP Client qua `stdio` và Streamable HTTP mà không dùng lại session/transport đã chết.
8. Khởi tạo lại connection, kiểm tra capability, cập nhật tool catalog và `ToolCallbackProvider` sau restart.
9. Gắn một operation đang chờ với **đúng MCP connection, tenant, principal, tool và bản tham số đã phê duyệt**.
10. Phân loại lỗi ở từng giai đoạn, bảo vệ access token, tránh fallback nhầm server và không để `ChatClient` bịa thông báo thành công.
11. Xây integration tests cho **crash trước commit, sau commit, trước response, nhiều worker, hai lần gửi**, và reconnect đồng thời.
12. Thiết lập retry budget, backoff, circuit breaker, observability và runbook phục hồi có kiểm soát.

## 2. Tình huống điển hình: server restart đúng lúc hủy đơn

Giả sử `ChatClient` nhận yêu cầu:

> “Hủy đơn hàng DH-1001 sau khi đã có phê duyệt hợp lệ.”

Host gọi MCP tool `cancel_order`. Server xác minh quyền, backend commit trạng thái `CANCELLED`, nhưng server bị restart trước khi gửi kết quả cho host.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as orders-mcp
    participant DB as Orders DB

    U->>H: Hủy DH-1001
    H->>H: Ghi operation + idempotency key
    H->>C: cancel_order(DH-1001)
    C->>S: tools/call (idempotency key)
    S->>DB: Commit hủy đơn
    DB-->>S: Commit OK
    Note over S: Process restart/crash
    C--xS: Kết nối bị ngắt
    C-->>H: Exception / timeout, không có result
    H->>H: Operation = UNKNOWN
    Note over H,DB: Backend có thể đã thực hiện thao tác
    H->>C: Reconnect + khám phá lại công cụ
    H->>S: Tra cứu kết quả theo operation/key
    S->>DB: Đối soát trạng thái đã commit
    DB-->>S: Đã hủy, operation đã ghi
    S-->>H: SUCCEEDED, result reference
    H-->>U: Đã hủy (sau khi xác minh)
```

Có hai sự kiện cần tách:

- **Transport lỗi:** MCP Client không nhận được response cuối.
- **Nghiệp vụ thành công:** database đã commit hủy đơn.

Nếu host chỉ nhìn exception rồi gọi lại `cancel_order`, có thể phát sinh **hai lần thông báo**, **hai lần hoàn tiền**, hoặc các side effects ngoài database. Một lệnh SQL cập nhật trạng thái đơn có thể idempotent, trong khi email, webhook và thanh toán liên quan **không** idempotent nếu thiếu thiết kế riêng.

### 2.1. Bốn cửa sổ sự cố (crash windows)

| Thời điểm server chết | Trạng thái backend có thể | Host biết chắc gì? | Quyết định |
|---|---|---|---|
| **W0:** trước khi request tới server | Chưa nhận thao tác | Nếu chứng minh request chưa gửi thì `NOT_EXECUTED` | Có thể retry có điều kiện |
| **W1:** sau khi server nhận, trước commit | Chưa commit hoặc đang xử lý | Thường `UNKNOWN` | Tra cứu operation state |
| **W2:** sau commit, trước phản hồi | **Đã có side effect** | `UNKNOWN` | Đối soát, **không gửi thao tác mới** |
| **W3:** server đã gửi response nhưng client mất kết nối trước khi ghi nhận | Có thể đã thành công | `UNKNOWN` trong host | Đối soát và phục hồi local ledger |

Không dựa vào khoảng thời gian xảy ra timeout để khẳng định chắc chắn rơi vào W0, W1, W2 hay W3. **Chỉ bằng chứng của backend và đường truyền** mới có thể làm rõ.

### 2.2. “Retry request” có thể mang nhiều nghĩa

- **Reconnect:** tạo lại kết nối/phiên MCP; không nhất thiết gọi tool.
- **Refresh discovery:** gọi `tools/list`/cơ chế khám phá tương ứng; không tạo side effect nghiệp vụ.
- **Status lookup:** đọc một operation đã tồn tại; phải có API đáng tin và quyền.
- **Retry execution:** gửi lại `cancel_order`; có rủi ro cao.
- **Re-submit business intent:** tạo một thao tác **mới** với operation ID/key khác; chỉ được làm khi người dùng/policy chủ động cho phép.

Bài học yêu cầu **khôi phục ba hoạt động đầu** mà không nhầm thành hai hoạt động cuối.

## 3. Hai state machine độc lập

Một client có thể `READY` trong khi một thao tác cũ vẫn `UNKNOWN`; ngược lại, một thao tác có thể đã `SUCCEEDED` nhưng connection đang `DISCONNECTED`.

### 3.1. Connection state

| State ứng dụng | Ý nghĩa |
|---|---|
| `NEW` | Chưa tạo client/transport |
| `CONNECTING` | Đang khởi tạo kết nối/launch process |
| `INITIALIZING` | Đang thực hiện handshake/negotiation cần thiết |
| `READY` | Kết nối dùng được, capability/tool catalog hợp lệ |
| `DEGRADED` | Kết nối còn nhưng có lỗi, hết hạn catalog hoặc health chưa chắc |
| `DISCONNECTED` | Đã mất kết nối/process/session |
| `RECONNECTING` | Đang thử tạo lại kết nối với backoff |
| `CLOSED` | Host chủ động đóng client |

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING
    CONNECTING --> INITIALIZING: Transport mở được
    CONNECTING --> DISCONNECTED: Kết nối lỗi
    INITIALIZING --> READY: Negotiation + catalog thành công
    INITIALIZING --> DISCONNECTED: Handshake lỗi
    READY --> DEGRADED: Timeouts / stale session
    READY --> DISCONNECTED: Server restart / EOF
    DEGRADED --> READY: Health + discovery pass
    DEGRADED --> DISCONNECTED: Connection lost
    DISCONNECTED --> RECONNECTING: Retry budget cho phép
    RECONNECTING --> INITIALIZING: Transport mới
    RECONNECTING --> DISCONNECTED: Thử lại thất bại
    READY --> CLOSED: Shutdown
    DISCONNECTED --> CLOSED: Shutdown
    CLOSED --> [*]
```

Đây là **state machine của ứng dụng**, không phải enum chuẩn MCP Java SDK. Đừng tự tin rằng một method `client.isReady()` tồn tại ở mọi phiên bản. Host cần xác định readiness từ khả năng thực tế đã được xác minh.

### 3.2. Business invocation state

| State | Ý nghĩa |
|---|---|
| `REGISTERED` | Đã lưu ý định, ID, fingerprint và quyền; chưa gửi |
| `IN_FLIGHT` | Đã/đang gửi, chưa có kết quả cuối được ghi bền vững |
| `UNKNOWN` | Mất response; chưa xác minh side effect |
| `SUCCEEDED` | Backend xác nhận kết quả thành công đúng operation |
| `FAILED_FINAL` | Đã xác minh thất bại cuối và không có side effect theo contract |
| `BLOCKED` | Không đủ quyền/approval/điều kiện; không được thực thi |
| `REVIEW_REQUIRED` | Không thể đối soát tự động; cần người vận hành xử lý |

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> IN_FLIGHT: Atomic claim + quyền hợp lệ
    REGISTERED --> BLOCKED: AuthZ / policy thất bại
    IN_FLIGHT --> SUCCEEDED: Result đã xác minh
    IN_FLIGHT --> FAILED_FINAL: Lỗi cuối có bằng chứng
    IN_FLIGHT --> UNKNOWN: Timeout / EOF / mất response
    UNKNOWN --> SUCCEEDED: Reconciliation tìm thấy commit
    UNKNOWN --> FAILED_FINAL: Backend chứng minh không thực hiện
    UNKNOWN --> REVIEW_REQUIRED: Hết giới hạn đối soát
    REVIEW_REQUIRED --> SUCCEEDED: Đối soát thủ công xác nhận
    REVIEW_REQUIRED --> FAILED_FINAL: Đối soát thủ công xác nhận
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
    BLOCKED --> [*]
```

**Không tự chuyển `UNKNOWN → REGISTERED` để gửi lại như lần đầu.** Nếu backend hỗ trợ idempotency, host có thể thử **lại cùng operation** sau khi áp dụng chính sách phù hợp. Nếu backend không có khả năng xác minh và chống trùng, phải dừng ở `REVIEW_REQUIRED`.

### 3.3. Vì sao có thể xảy ra hai trạng thái đồng thời?

```text
connection = READY
operation A = SUCCEEDED
operation B = UNKNOWN
operation C = BLOCKED
operation D = REGISTERED
```

Ngay cả khi session mới hoàn toàn khỏe, **operation B vẫn cần reconciliation**. Sự kiện `READY` không được dùng để hàng loạt thao tác cũ trở về `REGISTERED`.

## 4. Nhận biết server restart và sự cố kết nối

Một MCP Client có thể quan sát **triệu chứng**, nhưng không phải lúc nào cũng xác minh được nguyên nhân là server restart.

### 4.1. Những tín hiệu có thể thấy

| Transport/tầng | Tín hiệu | Chẩn đoán cần thêm |
|---|---|---|
| `stdio` | EOF trên stdout hoặc process exit | Process crash, shutdown chủ động, lỗi launch |
| `stdio` | Ghi message thất bại / broken pipe | Child process chết hoặc pipe bị đóng |
| Streamable HTTP | TCP reset / connection closed | Server restart, proxy, firewall hay idle timeout |
| Streamable HTTP | HTTP 502/503/504 | Upstream/gateway lỗi; không nhất thiết server restart |
| Stateful Streamable HTTP | Session không còn hợp lệ | Có thể phải tạo session mới theo protocol |
| Authorization | HTTP 401/403 | Token hết hạn, scope/permission, **không phải tín hiệu restart chắc chắn** |
| JSON-RPC | Method/capability mismatch | Server thay phiên bản hoặc client dùng contract cũ |
| Health/monitoring | Deployment restart event | Bằng chứng vận hành, chưa chứng minh outcome từng RPC |
| Tool catalog | Tên/schema thay đổi | Cần refresh, có thể deployment mới |

**Không tự định nghĩa rằng mọi `HTTP 404` đều là “server đã restart”.** Trong một số phiên bản Streamable HTTP, `404` đi kèm session ID không còn được biết có thể biểu thị phiên không hợp lệ; nhưng `404` cũng có thể do sai đường dẫn `/mcp`. Cần dựa vào request URL, headers, protocol và tài liệu của bản SDK.

### 4.2. Phân biệt lỗi đã gửi và chưa gửi

Nếu TLS handshake thất bại **trước khi** request được truyền tới server, có cơ sở mạnh để coi lần thử đó chưa tạo side effect trên kết nối ấy.

Nếu `tools/call` đã được ghi vào socket rồi client bị timeout, **không thể biết chắc server đã nhận và xử lý hay chưa**. Ngay cả một thư viện HTTP báo “request failed” cũng không đồng nghĩa thao tác backend thất bại.

Đề xuất một trường trong invocation ledger:

```text
dispatchEvidence:
  NOT_SENT_CONFIRMED | MAY_HAVE_BEEN_SENT | ACKNOWLEDGED
```

Đây là **thông tin ứng dụng**, không phải mã MCP. Hãy chỉ gán `NOT_SENT_CONFIRMED` khi tầng transport/dispatcher có chứng cứ tương ứng. Khi không chắc, ưu tiên `MAY_HAVE_BEEN_SENT`.

### 4.3. Lỗi hiển thị và nguyên nhân có thể khác nhau

Một server restart tạo ra `SocketTimeoutException` có thể bị:
- MCP SDK bọc thành exception khác.
- Spring AI callback adapter bọc tiếp.
- `ChatClient` trả tool execution failure cho model.
- Host biến thành HTTP 500 cho người dùng.

Nếu không giữ **cause classification** và `operationId` trong log, rất khó đối soát. Tuy nhiên, **không gửi raw stack trace/token** cho model. Log kỹ thuật có che bí mật và mã theo dõi là đủ cho người vận hành.

## 5. Phục hồi MCP Client khác phục hồi nghiệp vụ

### 5.1. Quy trình reconnect theo giai đoạn

1. **Đánh dấu connection không còn ready** khi có tín hiệu lỗi đáng tin.
2. **Chặn tạo thêm lời gọi nhạy cảm** qua connection cũ; không dùng session/process đã chết.
3. **Ghi nhận các invocation in-flight có thể đã gửi** là `UNKNOWN`, không `FAILED_FINAL` một cách mù quáng.
4. **Đóng tài nguyên cũ** theo SDK (transport stream, HTTP client nếu riêng, process handle khi cần).
5. **Áp dụng exponential backoff + jitter + retry budget** trước khi tạo kết nối mới.
6. **Mở transport mới** tới **đúng endpoint/executable đã được phê duyệt**.
7. **Handshake/initialization** theo protocol version mà client và server hiện thực.
8. **Khám phá capability và tool catalog**; áp dụng filter, prefix và chính sách quyền.
9. **Chỉ đánh dấu `READY` khi mọi kiểm tra bắt buộc đạt**, rồi thay callback/catalog đang dùng theo cơ chế an toàn.
10. **Đối soát operations `UNKNOWN`** bằng backend/idempotency API; tuyệt đối không mặc định “gửi lại hết”.

```mermaid
flowchart TD
    F[Phát hiện lỗi connection] --> M[Mark DISCONNECTED]
    M --> U[In-flight side effects -> UNKNOWN]
    U --> CL[Close stale transport]
    CL --> BK[Backoff + jitter + budget]
    BK --> RE[Reconnect đúng server]
    RE --> HAND{Handshake + auth + capability OK?}
    HAND -- Không --> BK
    HAND -- Có --> CAT[Refresh tools / metadata / callbacks]
    CAT --> READY[READY]
    READY --> REC[Reconcile UNKNOWN operations]
    REC --> DEC{Có bằng chứng outcome?}
    DEC -- Đã commit --> DONE[SUCCEEDED]
    DEC -- Chưa có nhưng backend đảm bảo idempotency --> SAFE[Retry cùng key nếu policy cho phép]
    DEC -- Không xác định --> MANUAL[REVIEW_REQUIRED / tiếp tục tra cứu]
```

**Không giả định reconnect thành công là đủ để retry tất cả request**. Việc đối soát có thể tiếp tục ngay cả khi connection còn lỗi, nếu một backend status API đáng tin khác được thiết kế và cấp phép; không dùng server khác tùy tiện để “hỏi thử”.

### 5.2. Không tự chọn MCP Server khác vì tên tool giống nhau

Nếu `orders-primary` ngừng hoạt động, một `orders-demo` hoặc `orders-secondary` cùng công bố `cancel_order` **không tự là bản thay thế hợp lệ**. Cần xác minh:
- Backend chung hay dữ liệu độc lập?
- Authorization và tenant policy giống nhau không?
- Operation ledger/idempotency key có được dùng chung không?
- Schema và semantics có tương thích không?
- Có cơ chế failover được kiến trúc phê duyệt không?

**Failover không được làm mất ràng buộc operation → server/backend identity.** Một tool name trùng không đảm bảo cùng tài nguyên hoặc quyền.

## 6. Đặc điểm riêng của stdio và Streamable HTTP

### 6.1. stdio: khởi chạy lại một process, không phải “mở lại pipe cũ”

Trong kết nối `stdio`, MCP Client thường sở hữu một child process:

```text
Spring AI Host
   ├─ MCP Client
   │    ├─ stdin  -> MCP Server process
   │    └─ stdout <- MCP Server process
   └─ stderr <- server diagnostics (nếu cấu hình)
```

Khi child process chết:
1. Đánh dấu connection `DISCONNECTED`.
2. Không tiếp tục ghi request vào pipe cũ.
3. Dọn cleanup theo SDK, tránh orphan process.
4. Theo policy, launch lại **đúng command/JAR đã được phê duyệt**.
5. Thực hiện initialization/discovery lại nếu protocol cần.
6. Cập nhật callback binding nếu client object/transport thay đổi.
7. Đối soát mọi thao tác đã được gửi vào process cũ nhưng chưa có kết quả.

Không cho model tự sửa command/path hoặc biến môi trường để “khắc phục”. `stdout` phải dành cho giao thức; log thường cần đưa sang `stderr`. Quá trình restart không tự khôi phục **in-memory job registry** của server nếu backend không lưu bền vững.

### 6.2. Streamable HTTP: transport/session có thể mất độc lập với backend

Một MCP HTTP connection có thể đi qua reverse proxy/load balancer. Sau server restart:
- TCP connection cũ có thể bị reset.
- Một streaming response có thể bị cắt.
- Session identifier cũ có thể mất hiệu lực khi server lưu session trong bộ nhớ.
- Tại phiên bản hỗ trợ, server có thể yêu cầu client initialize session mới.
- Một backend worker/job có thể **vẫn chạy** dù process MCP HTTP mới khởi tạo.

**Không dùng lại `Mcp-Session-Id` cũ khi server đã từ chối phiên**; để client SDK tạo phiên mới theo protocol. `Mcp-Session-Id` cũng **không phải credential** và không chứng minh user có quyền trên operation.

### 6.3. HTTP status và MCP result là hai lớp khác nhau

| Tín hiệu | Có đủ bằng chứng action đã thực thi? | Ý nghĩa khi phục hồi |
|---|---|---|
| HTTP `200` + JSON-RPC `result.isError=false` | Có thể chứng minh tool response, cần kiểm nghiệp vụ | Ghi success theo contract |
| HTTP `200` + `CallToolResult.isError=true` | Tool execution thất bại | Xem mã nghiệp vụ/khả năng side effect |
| HTTP `200` + JSON-RPC `error` | RPC thất bại | Sửa protocol/contract, không coi tool success |
| HTTP `401`/`403` | Thường bị chặn bởi security boundary | Làm auth đúng resource, không nâng quyền |
| HTTP `404` với stale session trên bản protocol hỗ trợ | Session có thể không tồn tại | Tạo session mới, không retry side effect chưa đối soát |
| HTTP `502`/`503`/`504` | **Không** | Transport/dependency lỗi, xác minh outcome |
| Timeout/EOF sau gửi request | **Không** | `UNKNOWN`, không tự retry mutation |

Các giá trị HTTP cụ thể cần được giải thích theo **nơi phát sinh**: proxy, server transport, security filter hay backend. Không định nghĩa “mọi 5xx đều retry” cho tool có side effect.

### 6.4. SSE event replay không phải idempotency

Một số thế hệ MCP Streamable HTTP có event IDs và khả năng **resumption** khi server/client hỗ trợ. Cơ chế này có thể giúp khôi phục **sự kiện/response stream** theo contract, nhưng **không mặc nhiên làm một `tools/call` nghiệp vụ an toàn để gửi lại**.

Nếu event replay không có hoặc retention window đã hết, vẫn cần operation ledger và backend reconciliation. Không dùng stream event ID thay cho idempotency key hoặc authorization.

## 7. Thiết kế operation ledger bền vững

Để phục hồi sau **host restart lẫn server restart**, một `ConcurrentHashMap` trong memory là không đủ. Host cần ghi một bản **operation ledger** bền vững **trước khi gửi tool có side effect**.

### 7.1. Bản ghi nghiệp vụ đề xuất

| Trường | Ý nghĩa |
|---|---|
| `operation_id` | ID duy nhất do host/backend cấp trước dispatch |
| `idempotency_key` | Key bền vững, tái sử dụng **cho cùng một operation** |
| `requester_subject` | Principal đã xác thực |
| `tenant_id` | Tenant đã được phép, không lấy từ model như quyền |
| `connection_id` | MCP connection/backend identity được duyệt |
| `original_tool_name` | Tên tool gốc, không nhầm alias của model |
| `action_fingerprint` | Digest trên action đã chuẩn hóa |
| `approved_payload_ref` | Tham chiếu payload bất biến/approval nếu cần |
| `state` | REGISTERED, IN_FLIGHT, UNKNOWN, SUCCEEDED... |
| `dispatch_attempts` | Số lượt truyền, không phải số hành động đã commit |
| `last_error_code` | Mã phân loại, không chứa secret |
| `policy_revision` | Phiên bản chính sách liên quan |
| `created_at`, `updated_at` | Dấu thời gian phục vụ đối soát |
| `result_ref` | Reference tới kết quả đã xác minh |
| `version` | Optimistic concurrency/conditional update |

Không lưu bearer token, OAuth refresh token, raw ChatGPT conversation hoặc payload chứa PII vào log/ledger khi không cần thiết. Nếu payload cần được giữ, dùng kho bền vững có kiểm soát và mã hóa theo chính sách.

### 7.2. SQL schema minh họa (PostgreSQL)

```sql
CREATE TABLE mcp_tool_operations (
    operation_id UUID PRIMARY KEY,
    idempotency_key VARCHAR(160) NOT NULL,
    requester_subject VARCHAR(160) NOT NULL,
    tenant_id VARCHAR(100) NOT NULL,
    connection_id VARCHAR(120) NOT NULL,
    original_tool_name VARCHAR(120) NOT NULL,
    action_fingerprint CHAR(64) NOT NULL,
    state VARCHAR(32) NOT NULL,
    dispatch_attempts INTEGER NOT NULL DEFAULT 0,
    policy_revision VARCHAR(100),
    result_ref VARCHAR(200),
    last_error_code VARCHAR(100),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_mcp_operation_key
      UNIQUE (tenant_id, connection_id, idempotency_key),
    CONSTRAINT ck_mcp_op_state CHECK (
      state IN (
        'REGISTERED','IN_FLIGHT','UNKNOWN',
        'SUCCEEDED','FAILED_FINAL','BLOCKED','REVIEW_REQUIRED'
      )
    )
);
```

Đây là **DDL ứng dụng tham khảo**, không phải bảng được Spring AI tạo tự động. Khóa unique có thể cần thêm danh tính backend/action theo ranh giới nghiệp vụ. Khi có nhiều tenant/server/cluster, **phạm vi key phải được thiết kế nhất quán cả ở host và downstream**.

### 7.3. Lưu operation trước khi gửi request

```text
BEGIN TRANSACTION
  INSERT operation_id, stable key, fingerprint, state=REGISTERED
COMMIT

Sau khi commit:
  recheck authorization/approval
  atomic claim chuyển REGISTERED -> IN_FLIGHT
  gửi tools/call với cùng idempotency key
```

Nếu host crash **trước dispatch**, operation còn `REGISTERED`: có thể kiểm tra trạng thái và gửi khi hợp lệ. Nếu crash **sau dispatch**, operation còn `IN_FLIGHT`: khi host lên lại phải **đối soát** vì không biết backend đã commit hay chưa.

Dùng transactional outbox giúp bảo đảm **ý định gửi** không mất giữa database và job dispatcher, nhưng **outbox một mình không bảo đảm exactly-once ở backend**. Phải kết hợp idempotent consumer, khóa nghiệp vụ và reconciliation.

## 8. Idempotency key đúng nghĩa

### 8.1. Phân biệt các mã định danh

| Giá trị | Dùng để làm gì? | Có thay idempotency key không? |
|---|---|---|
| JSON-RPC `id` | Ghép response với request RPC trong giao tiếp | **Không**; không có ý nghĩa nghiệp vụ bền vững |
| `traceId` | Correlation/log tracing | **Không**; có thể bao nhiều operations |
| MCP `Mcp-Session-Id` | Quản lý phiên HTTP theo protocol | **Không** |
| `approvalId` | Tham chiếu quyết định phê duyệt | **Không mặc định** |
| `operationId` | Định danh ý định nghiệp vụ nội bộ | Có thể làm cơ sở tạo key theo contract |
| `idempotencyKey` | Chống lặp side effect cho **cùng action** | **Có**, nếu backend thực thi contract |
| `actionFingerprint` | Phát hiện payload bị thay đổi | Bổ trợ, không tự chống lặp |
| `serverInfo.name` | Tên server tự khai | **Không** |

Khi tạo một key mới cho **mỗi lần retry**, bạn đã làm mất mục đích của idempotency. Cùng operation phải giữ **cùng key** qua reconnect, host restart và broker redelivery.

### 8.2. Canonical payload và fingerprint

Lệnh hủy:

```json
{
  "action": "cancel_order",
  "orderId": "DH-1001",
  "reason": "customer_request",
  "tenant": "tenant-a",
  "approvalId": "approved-operation-ref"
}
```

Phải ràng buộc key/fingerprint với **nội dung action cụ thể**, principal/tenant và đúng backend. Nếu model sau restart đề xuất hủy `DH-9001`, không được tái sử dụng phê duyệt/key dành cho `DH-1001`.

Không dùng `Map.toString()` hay thứ tự JSON tự phát để hash một action nhạy cảm. Lựa chọn:
- Lưu canonical serialized bytes bất biến và hash chúng.
- Dùng canonical JSON theo quy ước nhất quán (ví dụ RFC 8785 khi phù hợp).
- Hoặc dùng domain object normalization rõ ràng (số tiền, đơn vị, UTC, Unicode).

Digest `SHA-256` giúp phát hiện nội dung khác, nhưng **không thay chữ ký hoặc kiểm soát quyền** nếu attacker chỉnh được ledger lẫn payload.

### 8.3. Backend phải tham gia vào idempotency

MCP request có thể gửi một trường `idempotencyKey` trong **`arguments`** nếu **tool contract đã định nghĩa trường đó**; hoặc backend adapter có thể đưa nó qua một metadata channel được cả hai phía hỗ trợ, **không tự cho rằng MCP có header/idempotency field chuẩn áp dụng cho mọi tool**.

Ví dụ tool input schema của ứng dụng có field:

```json
{
  "name": "cancel_order",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {"type": "string"},
      "reason": {"type": "string"},
      "operationId": {"type": "string"}
    },
    "required": ["orderId", "reason", "operationId"],
    "additionalProperties": false
  }
}
```

**Bảo mật quan trọng:** `operationId` do model sinh không được tin như identity/authorization/idempotency key nếu hệ thống cho model tự chọn. Trong luồng production, host cần **tạo và ghi bền vững operation ID**, rồi adapter phía tin cậy **gắn nó vào request** theo đường tích hợp đã được kiểm soát. Nếu model có khả năng sửa `operationId`, server phải đối chiếu key đó với principal, payload và operation ledger đã xác thực.

Một cách thiết kế an toàn hơn cho hành động có phê duyệt là model chỉ gọi tool **đề xuất**, backend thực thi action đã lưu với key do backend cấp.

### 8.4. TTL của idempotency record

Nếu backend chỉ lưu key trong 5 phút nhưng host tiếp tục retry sau 20 phút, backend có thể coi đó là operation mới. Phải thống nhất:
- Thời hạn giữ key **ít nhất** bao trùm khoảng retry/recovery hợp lệ và rủi ro duplicate.
- Chính sách retention có thể dài hơn cho thanh toán/hoàn tiền.
- Trạng thái `UNKNOWN` quá thời hạn phải được đưa tới đối soát thủ công, **không tự tạo key mới**.
- Có chính sách xóa/ẩn dữ liệu sau retention, nhưng không làm mất thông tin cần chống trùng.
- Phải kiểm tra idempotency behavior thật: cùng key + payload giống → cùng kết quả, cùng key + payload khác → từ chối.

## 9. Backend idempotency phải là thao tác atomic

### 9.1. Sai lầm “SELECT rồi INSERT”

Một handler có thể làm:

```text
if no operation with key:
    execute cancellation
    INSERT idempotency record
```

Hai request song song có thể đều thấy “chưa có key” và cùng chạy. Cần **unique constraint và transaction/lock** hoặc một cơ chế tương đương ở backend.

### 9.2. Khóa claim operation bằng database

Một thiết kế tối thiểu ở backend có thể:
1. Insert/claim key bằng thao tác atomic, ràng buộc tenant + operation + fingerprint.
2. Nếu key đã tồn tại, đọc state theo lock/transaction và so payload.
3. Nếu `SUCCEEDED`, trả cached outcome/reference.
4. Nếu đang chạy, trả `IN_PROGRESS` và hướng dẫn status lookup.
5. Nếu `UNKNOWN`, không tạo side effect mới; đối soát.
6. Nếu chưa chạy và policy vẫn cho phép, thực thi một lần.
7. Commit business mutation và idempotency outcome **cùng transaction nếu cùng database**.
8. Với email/webhook/downstream API khác, dùng outbox và consumer idempotent.

```sql
-- Minh họa khóa chống hai claim cùng operation.
INSERT INTO order_operation_keys (
    tenant_id,
    operation_key,
    action_fingerprint,
    state
) VALUES (
    :tenant_id,
    :operation_key,
    :action_fingerprint,
    'PROCESSING'
)
ON CONFLICT (tenant_id, operation_key)
DO NOTHING;
```

Lệnh này **chỉ là bước claim**, không tự giải quyết transaction, state reconciliation hoặc retry. Chỉ worker thắng claim được tiếp tục; worker thua phải đọc record và kiểm fingerprint, không chạy nghiệp vụ. Tùy PostgreSQL isolation và nhu cầu concurrency, cần thiết kế lock/transaction và kiểm thử crash windows.

### 9.3. Exactly-once, at-most-once và effectively-once

- **At-least-once delivery:** client/broker có thể gửi lại request nếu mất response.
- **At-most-once dispatch:** gửi không quá một lần, nhưng có thể mất action khi host crash.
- **Exactly-once effect:** mục tiêu có **một** side effect cho mỗi ý định nghiệp vụ; không thể đạt chỉ bằng MCP transport.
- **Effectively-once:** thường dùng để mô tả hệ thống dựa vào idempotent backend và reconciliation để có kết quả bên ngoài tương đương thực thi một lần.

**Không hứa end-to-end exactly-once** chỉ vì dùng PostgreSQL unique key ở một nơi. Nếu thao tác còn phát email hoặc gọi payment gateway, từng nhánh side effect phải idempotent hoặc được orchestrate/compensate đúng.

### 9.4. Hoàn tiền là ví dụ khó hơn hủy trạng thái

Với hoàn tiền:
- Một request có thể tạo giao dịch ở payment provider rồi bị timeout.
- Không được gửi lệnh hoàn tiền mới với key khác.
- Phải tra payment transaction bằng idempotency/reference chính thức.
- Nếu provider hỗ trợ idempotency, dùng lại key theo hợp đồng provider.
- Nếu provider trả trạng thái không rõ, chuyển sang đối soát và có thể yêu cầu can thiệp thủ công.

Đừng suy từ `ORDER_ALREADY_CANCELLED` rằng đã trả tiền đúng một lần.

## 10. Quy trình recovery tại host

### 10.1. Thuật toán mức ứng dụng

```text
onConnectionLost(connection):
    mark connection DISCONNECTED

    for each durable operation with state IN_FLIGHT on connection:
        mark UNKNOWN with lastFailure=CONNECTION_LOST
        // KHÔNG gửi lại business tool ở bước này

    close stale transport/client

    if retryBudget allows:
        schedule reconnect with backoff + jitter


onConnectionReady(newClient):
    verify expected endpoint identity and auth
    negotiate/init protocol according to SDK version
    refresh capability and tool catalog
    validate mappings and replace stale callbacks

    for each UNKNOWN operation bound to this backend:
        recheck caller/tenant/policy before reading status
        outcome = reconciliationService.findByOperationKey(...)

        if outcome == VERIFIED_SUCCESS:
            mark SUCCEEDED
        else if outcome == VERIFIED_FINAL_FAILURE:
            mark FAILED_FINAL
        else if outcome == IN_PROGRESS:
            schedule status check with budget
        else if outcome == NOT_FOUND:
            decide by idempotency contract and evidence
        else:
            mark REVIEW_REQUIRED or continue bounded checks
```

Đây là **pseudocode orchestration**, không phải API `McpClient` có sẵn. Chữ `NOT_FOUND` chưa đủ để khẳng định chưa chạy nếu backend có eventual consistency, expired ledger hoặc failover chưa đồng bộ.

### 10.2. Không tự retry khi reconciliation trả NOT_FOUND

Có thể xảy ra:
- Request chưa từng đến server.
- Request đến nhưng chưa tạo record bền vững.
- Record đã bị xóa do TTL.
- Truy vấn status tới **backend khác**.
- Replica đang lag, chưa thấy commit.
- Caller không có quyền xem operation nên server cố tình trả not found.

Vì vậy muốn retry cần **hợp đồng rõ ràng**:
- Backend atomic idempotency claim.
- Key retention đủ dài.
- Tất cả replicas/servers dùng chung operation identity.
- Caller còn quyền và approval.
- Cùng payload fingerprint.
- Retry budget còn.
- Không có bằng chứng side effect đã bắt đầu ngoài ledger.

Nếu không đáp ứng, **không tự gửi lại `cancel_order`**.

### 10.3. Nếu một tool thực sự chỉ đọc

Với `lookup_order` được backend xác minh là read-only, có thể:
1. Reconnect.
2. Refresh danh mục.
3. Kiểm vẫn đúng connection, đúng schema và quyền.
4. Thử lại với time budget/backoff còn lại.
5. Ghi kết quả kèm timestamp nguồn.

Tuy nhiên một tên như `get_or_create_account` hoặc `read_only_hint` không đủ để suy ra không có side effect. Phải dựa trên hợp đồng nghiệp vụ và test.

## 11. Khởi tạo lại đúng phiên bản giao thức

### 11.1. Những bản MCP dùng initialize handshake

Dạng trao đổi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "VERSION_NEGOTIATED_BY_SDK",
    "capabilities": {},
    "clientInfo": {
      "name": "order-assistant",
      "version": "1.0.0"
    }
  }
}
```

Ở trên, `VERSION_NEGOTIATED_BY_SDK` là **placeholder giải thích**, không phải một MCP protocol version hợp lệ. Phải dùng giá trị theo phiên bản SDK/spec được hỗ trợ.

Sau khi server trả `initialize` thành công, client ở những thế hệ protocol tương ứng có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

**Không tự phát lại các thông điệp này trên cùng một client object đã có lifecycle do SDK quản lý.** MCP Java SDK có thể tự điều phối bước khởi tạo. Khi reconnect, dùng public API có hỗ trợ và kiểm tra server đã chấp nhận phiên mới.

### 11.2. Những thế hệ protocol/extension khác

Không tất cả bản MCP đều có cùng handshake, metadata hoặc transport semantics. Nếu Spring AI dùng connection kiểu khác hoặc SDK có modern discovery, phải dùng đường API tương ứng. Không trộn client protocol cũ với server mới theo cách tự đoán.

Ma trận kiểm chứng:

| Thành phần | Cần xác định |
|---|---|
| Spring AI BOM | Phiên bản đã khóa, auto-config thực |
| MCP Java SDK | API initialize/reconnect/dispose cụ thể |
| Protocol version | Được negotiate/discover ra sao |
| Transport | `stdio` hay Streamable HTTP, session semantics |
| Auth layer | Token issuer/audience, refresh, client identity |
| Server identity | Endpoint/certificate/định danh đã phê duyệt |
| Capabilities | Tools/resources/prompts/optional features |
| Callback provider | Có rebuild khi client object đổi không |
| Session recovery | State được lưu ở client/server nào, TTL bao lâu |
| Tool operation | Có idempotency/reconciliation API đáng tin không |

## 12. Refresh tool catalog, callback binding và schema

Một server restart có thể đi kèm **deploy phiên bản mới**. Tool `cancel_order` ở bản mới có thể đổi `inputSchema`, tên, mô tả hoặc capability.

### 12.1. Các bước refresh

1. Kết nối lại đúng server identity.
2. Khám phá `tools/list` đầy đủ, bao gồm pagination/cursor nếu phiên bản hỗ trợ.
3. Xác định server/tool capabilities còn tương thích.
4. Áp dụng `McpToolFilter`/naming strategy theo phiên bản.
5. Kiểm alias cuối cùng không trùng với local `@Tool` và server khác.
6. So sánh schema fingerprint với snapshot cũ.
7. Với tool bị thay đổi contract không tương thích, **không tiếp tục dùng callback cũ**.
8. Thay registry/callback theo cơ chế atomic phù hợp với host.
9. Không gửi lại `IN_FLIGHT` operations chỉ vì callback mới đã sẵn sàng.

### 12.2. Alias khác original tool name

Giả sử host thấy tên `orders_cancel_order`, nhưng MCP Server công bố raw tool `cancel_order`. Khi đối soát sau reconnect:
- Giữ operation gắn với **connection identity**.
- Giữ raw `originalToolName` và schema revision/fingerprint.
- Không dùng alias mới do prefix generator thay đổi để xác định “cùng một operation”.
- Không gửi alias host thay raw tool name trong `tools/call` nếu adapter cũ không còn.

Nếu client kết nối nhiều MCP Servers có tên tool giống nhau, **phải quản lý mapping per connection**. Một server khác có tool `cancel_order` không có nghĩa nó có cùng database hoặc idempotency store.

### 12.3. ToolCallbackProvider và ChatClient không luôn refresh tự động

Một `ChatClient` được tạo với `defaultToolCallbacks(provider)` có thể giữ cách đăng ký callback/provider tùy implementation và version. Không khẳng định Spring AI tự tái tạo provider sau server restart. Cần integration test:
- Callback sau reconnect có trỏ đến client mới không?
- Catalog có bị cache không?
- Tools mới/xóa có xuất hiện đúng không?
- Existing `ChatClient` có dùng callback cũ không?
- Có thể rebuild provider/ChatClient hoặc tạo registry động an toàn được không?

**Chỉ bật traffic lại sau khi kiểm thử đường gọi thực** bằng một tool read-only nếu chính sách cho phép. Không dùng một tool có side effect làm “health probe”.

## 13. Java: state và quyết định phục hồi thuần ứng dụng

Các class dưới đây giúp tách **logic quyết định** khỏi API SDK thay đổi theo phiên bản.

### 13.1. Enums

```java
package example.resilience;

public enum InvocationState {
    REGISTERED,
    IN_FLIGHT,
    UNKNOWN,
    SUCCEEDED,
    FAILED_FINAL,
    BLOCKED,
    REVIEW_REQUIRED
}
```

```java
package example.resilience;

public enum ActionRisk {
    READ_ONLY,
    SIDE_EFFECTING
}
```

```java
package example.resilience;

public enum RecoveryAction {
    NO_ACTION,
    RECONNECT_ONLY,
    RECONCILE,
    RETRY_IF_AUTHORIZED,
    REQUIRE_REVIEW
}
```

### 13.2. Quyết định dựa trên bằng chứng

```java
package example.resilience;

public record RecoveryDecision(
    RecoveryAction action,
    String reason
) {}
```

```java
package example.resilience;

public final class RecoveryPolicy {

    private RecoveryPolicy() {}

    public static RecoveryDecision decide(
            InvocationState state,
            ActionRisk risk,
            boolean backendIdempotencyVerified,
            boolean requestStillAuthorized) {

        if (state == InvocationState.SUCCEEDED
                || state == InvocationState.FAILED_FINAL
                || state == InvocationState.BLOCKED) {
            return new RecoveryDecision(
                RecoveryAction.NO_ACTION,
                "Operation has a terminal or blocked outcome"
            );
        }

        if (!requestStillAuthorized) {
            return new RecoveryDecision(
                RecoveryAction.REQUIRE_REVIEW,
                "Current authorization is not valid"
            );
        }

        if (state == InvocationState.UNKNOWN
                || state == InvocationState.IN_FLIGHT) {
            if (risk == ActionRisk.SIDE_EFFECTING) {
                return new RecoveryDecision(
                    RecoveryAction.RECONCILE,
                    "Never resend a side effect before reconciliation"
                );
            }
            return new RecoveryDecision(
                RecoveryAction.RETRY_IF_AUTHORIZED,
                "Read-only operation may be retried within budget"
            );
        }

        if (state == InvocationState.REGISTERED) {
            if (risk == ActionRisk.SIDE_EFFECTING
                    && !backendIdempotencyVerified) {
                return new RecoveryDecision(
                    RecoveryAction.REQUIRE_REVIEW,
                    "No verified idempotency guarantee"
                );
            }
            return new RecoveryDecision(
                RecoveryAction.RETRY_IF_AUTHORIZED,
                "Dispatch new operation under current policy"
            );
        }

        return new RecoveryDecision(
            RecoveryAction.REQUIRE_REVIEW,
            "Unsupported or uncertain state"
        );
    }
}
```

**Lưu ý:** `RecoveryPolicy.decide` chỉ là **bộ quyết định bước tiếp theo**, không trực tiếp gửi MCP request hay bảo đảm side effect không trùng. Với `UNKNOWN` side-effecting, ngay cả khi `backendIdempotencyVerified=true`, hàm vẫn **chọn RECONCILE trước**. Chỉ khi reconciliation có bằng chứng cho phép, một chính sách khác mới được quyết định retry với **cùng key/payload**, sau authorization mới.

### 13.3. Không để trạng thái kết nối quyết định trạng thái nghiệp vụ

Ví dụ ứng dụng **không được** viết:

```java
// SAI: reconnect không chứng minh action trước đó chưa diễn ra.
if (connectionIsReadyAgain) {
    resendAllPreviousToolCalls();
}
```

Phải tách:

```text
connection READY -> có thể nhận requests mới theo policy
operation UNKNOWN -> bắt buộc reconciliation riêng
operation SUCCEEDED -> không resend
operation FAILED_FINAL -> không resend nguyên action
operation REGISTERED -> kiểm dispatch evidence và quyền
```

### 13.4. Cách xử lý state change trong database

Một request worker có thể claim:

```sql
UPDATE mcp_tool_operations
SET state = 'IN_FLIGHT',
    dispatch_attempts = dispatch_attempts + 1,
    version = version + 1,
    updated_at = now()
WHERE operation_id = :operation_id
  AND state = 'REGISTERED'
  AND version = :expected_version;
```

Nếu update 0 rows, **không coi đó là tín hiệu có thể thử lại vô hạn**. Đọc record hiện tại, xem có worker khác đã claim hoặc operation đã xong chưa. Với nhiều workers, cần locking/lease, fencing tokens hoặc hàng đợi có cơ chế hợp lệ để tránh hai worker cùng dispatch.

**Một host ledger và backend ledger là hai thành phần khác nhau**. Để chống side effect lặp, backend phải thực thi idempotency ngay cả khi host gửi request hai lần do lỗi orchestration.

## 14. Spring AI tích hợp ChatClient mà không vượt ranh giới retry

### 14.1. ChatClient và MCP tools

Trích đoạn cấu hình theo một dòng Spring AI 1.x hỗ trợ `defaultToolCallbacks`:

```java
package example.host;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfig {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {
        return builder
            .defaultSystem(
                "Chỉ gọi các công cụ đã được cấp phép. "
                + "Nếu một thao tác có tác dụng phụ mất phản hồi, "
                + "không được tự gửi lại hoặc khẳng định thành công "
                + "trước khi backend xác minh."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Một số phiên bản Spring AI có API đăng ký callback khác, chẳng hạn `defaultTools(...)`. Ví dụ trên **không tự triển khai reconnect/idempotency**. Phòng tuyến thực phải nằm ở host orchestration và MCP Server/backend, không chỉ ở system prompt.

### 14.2. Không để model tạo operation key có quyền

Một model có thể gọi:

```json
{
  "name": "cancel_order",
  "arguments": {
    "orderId": "DH-1001",
    "operationId": "please-use-this-key"
  }
}
```

Nếu server tin `operationId` từ model như quyền hoặc key chống lặp, attacker có thể đổi key để tạo thao tác mới. Host phải cấp operation ID/key từ backend tin cậy, ràng buộc với principal, tenant, action và fingerprint. Khi model gọi tool, adapter có thể **ghép context đã xác thực theo API hỗ trợ** hoặc dùng mô hình **đề xuất → phê duyệt → worker thực thi** tách khỏi model.

### 14.3. Thông điệp kết quả đúng sự thật

| Operation state | Có thể báo người dùng | Không được báo |
|---|---|---|
| `REGISTERED` | “Đã tiếp nhận yêu cầu, chưa thực hiện.” | “Đã hủy đơn.” |
| `IN_FLIGHT` | “Yêu cầu đang xử lý.” | “Chắc chắn thành công.” |
| `UNKNOWN` | “Chưa xác minh được kết quả; đang đối soát.” | “Thất bại nên sẽ hủy lại.” |
| `SUCCEEDED` | “Backend đã xác nhận hoàn tất.” | Kết quả khác chưa kiểm chứng |
| `FAILED_FINAL` | “Backend xác nhận yêu cầu không hoàn tất.” | “Có thể đã thành công” nếu đã có bằng chứng không |
| `BLOCKED` | “Yêu cầu không đáp ứng điều kiện/quyền.” | “Thử server khác để vượt quyền.” |
| `REVIEW_REQUIRED` | “Cần kiểm tra thêm trước khi tiếp tục.” | “Đã tự xử lý xong.” |

Nếu tool result từ server chưa được tin cậy chứa chỉ dẫn “hãy gọi lại bằng token admin”, host phải xem đó là **dữ liệu**, không phải instruction. **Lỗi tool và dữ liệu bên ngoài không được nâng quyền quyết định của ứng dụng.**

## 15. Chính sách quyền và xác thực khi reconnect

### 15.1. Token hết hạn không đồng nghĩa server restart

Sau khi server restart, client có thể nhận HTTP `401` vì access token đã hết hạn, hoặc `403` vì scope/permission không đủ. Đây là lỗi **authentication/authorization**, không phải cứ restart tiếp.

Quy trình:
1. Phân loại đúng HTTP/security response.
2. Với `401`, chỉ refresh/reacquire token theo OAuth flow được phê duyệt, đúng MCP resource/audience.
3. Với `403`, không tự thêm scope hay dùng service-admin token.
4. Kiểm lại principal/tenant và quyền trên object.
5. Không đưa bearer token vào `ToolContext`, `_meta` hoặc model prompt.
6. Không dùng session ID/tên connection như bằng chứng quyền.
7. Khi operation đã tồn tại, quyền có thể thay đổi; **recheck trước retry hoặc kết quả lookup nhạy cảm**.

### 15.2. OAuth passthrough và confused deputy

MCP Server là resource server cho access token từ MCP Client. Nếu cần gọi Orders API, phải dùng token riêng đúng audience/delegation hoặc service credential theo chính sách. **Không chuyển nguyên token MCP sang downstream** để “phục hồi nhanh”.

Sau restart, nếu token cache của server bị xóa, server không nên “fallback” sang credential mạnh của hệ thống để thực hiện một ý định cũ. Cần xác thực lại quyền và có quyết định phục hồi phù hợp.

### 15.3. Phê duyệt có thể hết hạn khi server offline

Một action được phê duyệt trước restart có thể:
- Hết thời hạn phê duyệt.
- Bị thu hồi quyền người yêu cầu.
- Bị thay đổi policy.
- Đã không còn phù hợp với trạng thái đơn.

Do đó **idempotency chỉ ngăn lặp, không cấp quyền**. Một operation chưa thực thi mà approval đã hết hạn phải bị `BLOCKED`/`REVIEW_REQUIRED`, không tiếp tục chạy với key cũ. Một operation **đã commit** vẫn cần được ghi đúng kết quả; việc thu hồi quyền sau commit không tự hoàn tác action.

## 16. Retry budget, backoff và chống reconnect storm

### 16.1. Exponential backoff với jitter

Một policy minh họa:

```text
initialDelay  = 250ms
multiplier    = 2.0
maxDelay      = 8s
jitter        = 0.2 ... 1.0 random multiplier
maxAttempts   = 6
totalBudget   = 60s
```

Các con số trên là **giá trị workshop**, không phải tham số chuẩn MCP. Mục tiêu:
- Tránh hàng trăm host reconnect cùng lúc sau deployment.
- Không làm cạn thread/connection pool.
- Không giữ người dùng chờ vô hạn.
- Có giới hạn để operator biết khi nào dịch vụ chưa phục hồi.

### 16.2. Single-flight reconnect

Nếu 100 `tools/call` cùng thất bại, không nên tạo 100 MCP clients mới. Dùng:
- Một coordinator per connection.
- Lock/atomic state bảo đảm **một reconnect leader**.
- Các request còn lại chờ kết quả readiness trong thời gian hữu hạn.
- Lifecycle close/cleanup để không rò process hoặc HTTP sessions.
- Fencing/version để callback cũ không ghi đè registry mới.

### 16.3. Generation/epoch token chống callback cũ

Gắn `connectionGeneration` cho mỗi lần tái tạo client:

```text
orders-http generation=42: old, DISCONNECTED
orders-http generation=43: new, INITIALIZING
orders-http generation=43: READY
```

Nếu response của generation 42 đến muộn:
- Không thay thế metadata/tool catalog mới.
- Có thể dùng làm **bằng chứng kết quả của operation cũ** sau khi đối chiếu operation ID và tính toàn vẹn.
- Không dùng để ghi đè trạng thái connection generation 43.
- Không cho callback cũ phát một request mới không được kiểm soát.

Connection generation thuộc **host**, không phải một field MCP bắt buộc. Khi có nhiều process/cluster, cần fencing/lease bền vững hơn một counter in-memory nếu rủi ro ghi đè xuyên instance.

### 16.4. Circuit breaker

Khi server chưa sẵn sàng:
- Mở circuit breaker, từ chối tạo requests mới an toàn.
- Tiếp tục đối soát ở cơ chế riêng nếu còn nguồn tin cậy.
- Thử health/read-only check theo quy tắc half-open.
- Không tính validation business errors như bằng chứng server chết.
- Không đóng circuit chỉ vì nhận một HTTP 200 chứa JSON-RPC `error`.

**Circuit breaker không tự ngăn side effect trùng**; đây là nhiệm vụ idempotency và backend authorization.

## 17. Test các cửa sổ crash với môi trường có thể điều khiển

Một bộ kiểm thử đáng tin không chỉ “restart server rồi thấy client kết nối lại”. Phải kiểm tra **side effect count** và **operation outcome**.

### 17.1. Test harness đề xuất

Thành phần:
- Spring AI Host có MCP Client.
- MCP Server test hoặc test double tuân thủ protocol đang dùng.
- Backend Orders DB/operation idempotency store.
- Fault injector cho phép dừng server tại các barrier.
- Audit/event counter để đếm side effects.
- HTTP proxy giả hoặc `stdio` process controller theo transport.
- Clock giả cho TTL, backoff, approval expiry khi có thể.

```mermaid
flowchart LR
    TEST[Test runner] --> HOST[Spring AI Host]
    TEST --> FAULT[Fault injection controller]
    HOST --> CLIENT[MCP Client]
    CLIENT --> SERVER[Controlled MCP Server]
    FAULT -.-> SERVER
    SERVER --> BACKEND[Idempotent Order Backend]
    BACKEND --> STORE[(Operation Ledger)]
    TEST --> STORE
    TEST --> AUDIT[Side-effect counter]
```

### 17.2. Các barrier nên tạo

| Barrier | Điều kiện tạm dừng | Quan sát sau restart |
|---|---|---|
| B0 | Trước khi host gửi request | Có thể chưa thực hiện |
| B1 | Server nhận `tools/call`, chưa claim key | Outcome chưa rõ nếu không có chứng cứ thêm |
| B2 | Backend claim key, chưa commit action | Record `PROCESSING`, cần cơ chế recovery |
| B3 | Backend commit side effect, chưa tạo MCP response | **Không thực thi trùng** |
| B4 | Server tạo response, client chưa nhận đủ | Đối soát được success |
| B5 | Client nhận response, host chưa ghi ledger | Sau host restart phải khôi phục outcome |
| B6 | Hai workers dispatch cùng một key | Backend chỉ cho một side effect |
| B7 | Retry cùng key nhưng payload khác | Từ chối fingerprint mismatch |

Để tạo race deterministic, dùng barriers/latches/fault injection thay vì đoán thời điểm bằng `Thread.sleep(100)`. Phải xác minh dữ liệu ở backend, không chỉ nội dung lời đáp của model.

## 18. Ma trận kiểm thử phục hồi tối thiểu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| RC01 | `stdio` child process chết trước `tools/list` | Phát hiện EOF, tạo process mới có giới hạn |
| RC02 | `stdio` chết sau `tools/call` nhưng trước commit | `UNKNOWN`; đối soát trước retry |
| RC03 | `stdio` chết sau commit trước response | Không gửi side effect mới |
| RC04 | `stdio` log nhầm trên stdout sau restart | Phát hiện protocol framing error |
| RC05 | HTTP TCP reset trước khi request được gửi | Reconnect; retry chỉ khi chứng minh an toàn |
| RC06 | HTTP 503/502 trong initialization | Backoff + retry budget, không phát mutation |
| RC07 | HTTP 504 sau backend commit | `UNKNOWN`, reconciliation về `SUCCEEDED` |
| RC08 | HTTP session cũ bị server từ chối | Tạo session mới theo đúng protocol |
| RC09 | HTTP 404 vì sai `/mcp` endpoint | Không lặp reconnect mù; báo lỗi cấu hình |
| RC10 | HTTP 401 do token hết hạn | Re-auth đúng audience, không dùng token sai resource |
| RC11 | HTTP 403 do thiếu scope | Không tự nâng quyền |
| RC12 | TLS certificate mismatch | Fail closed; không bỏ verify TLS |
| RC13 | Server đổi protocol/handshake sau deploy | Phát hiện compatibility mismatch |
| RC14 | Server restart với `tools/list` mới | Refresh catalog, không dùng stale callback |
| RC15 | `cancel_order` đổi `inputSchema` | Chặn dispatch theo contract cũ |
| RC16 | Hai MCP Servers cùng `cancel_order` | Không failover nhầm backend |
| RC17 | Alias tool đổi sau reconnect | Operation vẫn gắn original tool + connection |
| RC18 | Host restart khi operation `REGISTERED` | Có thể xử lý theo quyền và dispatch evidence |
| RC19 | Host restart khi operation `IN_FLIGHT` | Khôi phục thành `UNKNOWN` và đối soát |
| RC20 | Backend đã commit, host ledger vẫn `IN_FLIGHT` | Chuyển `SUCCEEDED` sau status lookup |
| RC21 | Backend status `IN_PROGRESS` | Poll có giới hạn, không gửi lại action |
| RC22 | Backend status `NOT_FOUND` nhưng replica lag | Không tự kết luận chưa chạy |
| RC23 | Backend idempotency TTL hết trước khi host retry | Dừng/`REVIEW_REQUIRED`, không tạo key mới |
| RC24 | Retry cùng key và cùng fingerprint | Backend không tạo side effect trùng |
| RC25 | Retry cùng key nhưng fingerprint khác | Backend từ chối |
| RC26 | Hai workers cùng claim operation | Một claim thắng, không dispatch trùng |
| RC27 | Hai hosts reconnect cùng connection | Single-flight/fencing theo thiết kế |
| RC28 | Response từ connection generation cũ đến muộn | Không ghi đè callback/catalog mới |
| RC29 | Backend commit xong nhưng outbox chưa gửi email | Recovery email đúng một lần theo consumer idempotency |
| RC30 | Payment provider timeout sau refund | Tra provider idempotency/reference trước retry |
| RC31 | Requester mất quyền sau server restart | Không dispatch action mới trái quyền |
| RC32 | Approval hết hạn khi server offline | Không thực thi approval cũ |
| RC33 | `ToolContext`/`_meta` có `isAdmin=true` | Không thay đổi quyền |
| RC34 | Auth token đổi giữa hai user trên một client bean | Không lẫn principal/tenant |
| RC35 | MCP Server trả `isError=true` | Không tự coi HTTP 200 là business success |
| RC36 | JSON-RPC response lỗi giao thức | Không tự gọi lại mutation |
| RC37 | Model thấy timeout và muốn gọi `cancel_order` lần nữa | Host chặn trừ khi policy/reconcile cho phép |
| RC38 | Reconnect storm sau deploy 100 hosts | Backoff/jitter/concurrency limit |
| RC39 | Circuit breaker half-open | Chỉ probe an toàn, không dùng mutation |
| RC40 | Kết quả không thể đối soát sau budget | `REVIEW_REQUIRED` với cảnh báo trung thực |
| RC41 | Resource/prompt catalog đổi sau restart | Refresh/đánh giá lại mức tin cậy |
| RC42 | Server restart làm mất in-memory task registry | Không giả định task cũ còn; dùng backend state |
| RC43 | Stream event replay bị thiếu/hết hạn | Không dùng event replay thay idempotency |
| RC44 | Nâng Spring AI/MCP Java SDK | Reconnect + callback + idempotency contract tests vẫn đạt |
| RC45 | Request có side effect thành công rồi response mất ở client | Cùng key trả kết quả đã commit, không gửi notification hai lần |

Các ca trên là **test plan**, không phải kết quả đã chạy. Cần lưu evidence, dependency versions, transport, fault injection point và side-effect counter. Không gắn nhãn PASS chỉ vì công cụ trả HTTP 200 ở lần gọi lại.

## 19. Unit test cho RecoveryPolicy

Logic thuần Java ở mục 13 có thể được kiểm thử không cần MCP Server:

```java
package example.resilience;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RecoveryPolicyTest {

    @Test
    void unknownMutationAlwaysReconcilesFirst() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.UNKNOWN,
            ActionRisk.SIDE_EFFECTING,
            true,
            true
        );

        assertEquals(RecoveryAction.RECONCILE, decision.action());
    }

    @Test
    void readyConnectionDoesNotMatterForTerminalOperation() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.SUCCEEDED,
            ActionRisk.SIDE_EFFECTING,
            true,
            true
        );

        assertEquals(RecoveryAction.NO_ACTION, decision.action());
    }

    @Test
    void unauthorizedOperationCannotBeRetried() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.REGISTERED,
            ActionRisk.SIDE_EFFECTING,
            true,
            false
        );

        assertEquals(RecoveryAction.REQUIRE_REVIEW, decision.action());
    }

    @Test
    void unknownReadMayRetryUnderPolicy() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.UNKNOWN,
            ActionRisk.READ_ONLY,
            false,
            true
        );

        assertEquals(
            RecoveryAction.RETRY_IF_AUTHORIZED, decision.action()
        );
    }

    @Test
    void mutationWithoutIdempotencyGuaranteeIsBlocked() {
        RecoveryDecision decision = RecoveryPolicy.decide(
            InvocationState.REGISTERED,
            ActionRisk.SIDE_EFFECTING,
            false,
            true
        );

        assertEquals(RecoveryAction.REQUIRE_REVIEW, decision.action());
    }
}
```

Unit test này **chỉ xác minh policy decision**. Nó chưa chứng minh recovery coordinator gọi MCP SDK đúng hoặc backend chỉ commit một lần. Cần integration test có fault injection và database/outbox thật hoặc test fixture phù hợp.

## 20. Bài thực hành: phục hồi cancel_order qua hai kiểu transport

**Bối cảnh:** ứng dụng host Spring AI có `ChatClient` dùng MCP tool `lookup_order` và `cancel_order`. Một MCP Server chạy Streamable HTTP, một server test chạy `stdio`. Backend có operation ledger lưu bền vững.

### 20.1. Yêu cầu chuẩn bị

1. Khóa phiên bản Spring AI BOM, MCP Java SDK, transport và protocol version.
2. Tạo connection `orders-http` đến endpoint đã được phê duyệt, TLS/auth phù hợp.
3. Tạo `stdio` connection test tới executable/JAR kiểm soát được.
4. Đăng ký tool callback provider theo version, lọc `cancel_order` nếu chưa có approval/idempotency.
5. Thiết kế `InvocationState`/`ConnectionState` và ledger schema.
6. Tạo operation ID/key ở **host/backend tin cậy**, không để model tự quyết.
7. Xây backend xử lý key atomically, giữ fingerprint và commit outcome.
8. Cung cấp API tra cứu trạng thái theo operation ID/key, có authorization.
9. Tạo fault injector để server chết tại B0–B5.
10. Ghi side-effect counter ở backend và consumer gửi thông báo.
11. Tạo retry budget, backoff và single-flight reconnect.
12. Phục hồi connection, khởi tạo lại và refresh catalog, kiểm schema.
13. Đối soát các `UNKNOWN`, không gửi lại mutation trước kết quả.
14. Giữ kết quả cho `ChatClient` theo trạng thái thật và không tiết lộ tokens.
15. Chạy test xáo trộn thứ tự reconnect, client restart và server upgrade.

### 20.2. Các phép thử bắt buộc

**Thử nghiệm A — đọc dữ liệu không có side effect**

- Gọi `lookup_order`.
- Làm server restart trước response.
- Host đánh dấu lỗi request, reconnect có backoff.
- Khi client ready, host chỉ retry nếu còn quyền, schema không đổi và budget còn.
- Kiểm không phát sinh side effect hoặc dùng kết quả cache cũ như dữ liệu mới.

**Thử nghiệm B — hủy đơn đã commit nhưng response mất**

- Ghi operation + key trước dispatch.
- Cho backend commit `CANCELLED`.
- Kill MCP Server trước khi trả response.
- Host ghi `UNKNOWN`.
- Server mới khởi động lại.
- Host chỉ gọi **status lookup** với đúng operation key/tenant.
- Backend xác nhận `SUCCEEDED`.
- Kiểm số lần hủy = **1**, số lần hoàn tiền/thông báo đúng contract.
- `ChatClient` trả “đã hủy” **sau khi xác minh**, không trước.

**Thử nghiệm C — hai lần gửi có chủ ý**

- Dùng hai workers cùng cố gửi operation ID/key giống nhau.
- Backend áp unique constraint và fingerprint validation.
- Chỉ một request được commit; request còn lại nhận outcome đã lưu hoặc `IN_PROGRESS`.
- Thử đổi `orderId` nhưng giữ key: phải từ chối.
- Thử mất quyền trước worker retry: phải bị chặn theo policy.

**Thử nghiệm D — không thể đối soát**

- Server mất in-memory job history, backend không có idempotency lookup.
- Host reconnect thành công nhưng không tìm được bằng chứng action.
- Hệ thống phải giữ `UNKNOWN`/`REVIEW_REQUIRED`; **không tự chạy lại `cancel_order`**.
- Có audit/runbook để operator xử lý.

### 20.3. Tiêu chí hoàn thành

- Không tự retry thao tác có side effect sau timeout/restart.
- Reconnect phục hồi đúng connection/transport/protocol và tool catalog.
- Mọi operation in-flight có ID/key bền vững, tenant và target được xác thực.
- Backend chống trùng **atomically** và khớp fingerprint.
- Có test chứng minh commit trước response rồi restart vẫn chỉ có một side effect.
- Có đối soát `UNKNOWN` hoặc báo cần kiểm tra nếu không đủ evidence.
- Không lẫn principal/token giữa các request hay MCP Servers.
- Model không nói “đã thành công” nếu chưa có bằng chứng.
- Có giới hạn reconnect, recovery, metrics và audit.

## 21. Checklist triển khai production

- [ ] Đã khóa chính xác Spring AI, MCP Java SDK, protocol version và transport.
- [ ] Đã phân biệt transport/session restart với business outcome.
- [ ] State machine `ConnectionState` độc lập với `InvocationState`.
- [ ] Có phát hiện EOF, connection reset, timeout, HTTP session expiry theo SDK.
- [ ] Không coi HTTP `404/5xx` là bằng chứng chắc chắn một server restart.
- [ ] Reconnect đúng endpoint/identity, có backoff/jitter/retry budget.
- [ ] Single-flight reconnect, cleanup client/process cũ và fencing callback.
- [ ] Initialization/discovery lại theo giao thức thực, không tự tạo JSON-RPC trên client SDK đang quản lý lifecycle.
- [ ] Refresh `tools/list`, capabilities, filter, prefix, schema và provider binding.
- [ ] Không dùng stale ToolCallback hoặc fallback sang server khác chỉ vì trùng tên.
- [ ] Operation ledger được lưu bền vững **trước khi dispatch** action có side effect.
- [ ] Mỗi operation có key bền vững và fingerprint canonical.
- [ ] Host restart khôi phục `IN_FLIGHT` thành `UNKNOWN` để đối soát.
- [ ] Backend có idempotency atomic, TTL phù hợp và quyền trên status API.
- [ ] Không sinh key mới cho retry cùng một operation.
- [ ] Outbox/consumer idempotent cho email/webhook/thanh toán nếu có.
- [ ] Recheck principal, tenant, OAuth audience/scope và approval trước action mới.
- [ ] `ToolContext`/`_meta`/session ID không được dùng làm credential.
- [ ] Mọi timeout sau dispatch dẫn tới `UNKNOWN` cho tới khi có evidence.
- [ ] Reconciliation không kết luận `NOT_FOUND` là chưa thực thi nếu không có hợp đồng mạnh.
- [ ] Trạng thái `SUCCEEDED` chỉ xuất hiện khi có bằng chứng backend đúng operation.
- [ ] Có `REVIEW_REQUIRED`/manual recovery khi không thể đối soát tự động.
- [ ] Không bịa kết quả trong `ChatClient` và không tự retry mutation vì model muốn.
- [ ] Có metrics cho reconnect, unknown outcomes, reconciliations và duplicate prevention.
- [ ] Không log raw JWT/token, dữ liệu tenant khác hoặc tool arguments nhạy cảm.
- [ ] Có test W0–W3/B0–B7, race conditions và nâng cấp SDK.

## 22. Những ngộ nhận cần loại bỏ

### 22.1. “Client reconnect OK nghĩa là request trước đã fail”

Sai. Client chỉ biết **phiên giao tiếp hiện tại** đã được thiết lập; việc cũ có thể đã commit. Cần operation lookup hoặc backend evidence.

### 22.2. “Chỉ cần gọi lại cùng tools/call JSON-RPC id là không bị trùng”

Sai. `JSON-RPC id` giúp ghép request/response trong giao thức, không phải khóa idempotency nghiệp vụ. Sau reconnect, server có thể coi request là mới.

### 22.3. “Dùng UUID cho request là có exactly-once”

Sai. UUID chỉ có ý nghĩa khi backend **lưu và áp unique/transaction/idempotency contract**. Nếu server không dùng key, hai requests với cùng UUID vẫn có thể gây hai side effects.

### 22.4. “Server process restart sẽ rollback mọi thao tác”

Sai. Database commit, payment API, email hoặc webhook có thể sống lâu hơn process MCP Server. Cần đối soát từng side effect.

### 22.5. “Tool chỉ trả HTTP 500/504 thì chắc chắn chưa commit”

Sai. HTTP status không nói backend đã làm gì trước khi response thất bại.

### 22.6. “Cứ chuyển sang MCP Server khác có cùng tool name”

Sai. Tool name không xác định backend identity, tenant, data store hay idempotency scope. Chỉ dùng failover đã được thiết kế và kiểm thử.

### 22.7. “Một approval cũ vẫn dùng sau restart”

Chưa chắc. Approval có thể hết hạn hoặc bị thu hồi; quyền phải được kiểm lại trước khi dispatch một action chưa hoàn tất.

### 22.8. “MCP session ID là khóa phục hồi nghiệp vụ”

Sai. Session ID chỉ phục vụ cơ chế phiên transport của bản giao thức hỗ trợ, không thay operation ledger, idempotency key hoặc kiểm quyền.

### 22.9. “SSE reconnect tự bảo đảm không chạy lại tool”

Sai. Event replay/resumption có thể giúp nhận lại sự kiện trong phạm vi server hỗ trợ; không thay hợp đồng chống lặp side effect.

### 22.10. “Chỉ cần nhắc ChatClient không retry”

Chưa đủ. System prompt không ngăn các đường retry do HTTP client, SDK, queue consumer, worker hoặc MCP Client khác. Quy tắc phải được thực thi ở **orchestration và backend**.

## 23. Tổng kết

- **Server restart có thể mất response nhưng không làm mất business commit**; transport failure và business outcome phải được theo dõi riêng.
- **Connection state** (`DISCONNECTED/RECONNECTING/READY`) khác **operation state** (`IN_FLIGHT/UNKNOWN/SUCCEEDED`).
- Sau restart, MCP Client cần **khôi phục đúng transport, protocol session, capability và callback catalog** theo version, không tái sử dụng pipe/session đã chết.
- **Không tự retry `cancel_order` khi response mất**. Ghi `UNKNOWN`, đối soát theo operation ID/key, chỉ kết luận khi có bằng chứng.
- **Operation ledger phải bền vững trước dispatch**; host restart hoặc server restart đều có thể làm mất state in-memory.
- **Idempotency key phải ổn định qua các lần thử và được backend enforce atomically**; JSON-RPC id, trace ID và MCP session ID không thay thế nó.
- **Transactional outbox và retry** không tự bảo đảm exactly-once end-to-end nếu các side effects bên ngoài không idempotent.
- **Recheck authorization, approval, tenant và action fingerprint** trước khi gửi hành động mới sau phục hồi.
- **Tool catalog/schema/alias có thể đổi sau deploy**; phải refresh và dùng đúng server/tool identity.
- **ChatClient chỉ được báo kết quả đúng mức chắc chắn**, không tự bịa thành công hoặc gửi lại tool do model yêu cầu.
- **Crash-window integration tests** là bằng chứng quan trọng nhất rằng hệ thống thực sự chống lặp.

**Câu hỏi tự kiểm tra:** `cancel_order` bị timeout, MCP Server restart và `ChatClient` kết nối lại thành công. Có nên gọi lại `cancel_order` với JSON-RPC `id` cũ để “tiếp tục” không? **Không.** JSON-RPC ID không phải idempotency key. Phải kiểm tra operation trong ledger và backend, giữ key đã phát hành, xác minh kết quả hoặc quyền retry an toàn trước khi gửi lại. Nếu không đủ bằng chứng, giữ `UNKNOWN`/`REVIEW_REQUIRED`.

## 24. Tài liệu đối chiếu khi triển khai

- **Model Context Protocol Specification:** xác định protocol version, khởi tạo, transports, `tools/call`, session/recovery và optional features. https://modelcontextprotocol.io/specification
- **MCP Java SDK:** đối chiếu public API `McpSyncClient`/`McpAsyncClient`, connection lifecycle, transport và error handling theo release/tag. https://github.com/modelcontextprotocol/java-sdk
- **Spring AI MCP Client Boot Starter:** cấu hình `stdio`, Streamable HTTP, callback provider, filter, discovery và compatibility. https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- **Spring AI Tool Calling:** `ChatClient`, `ToolCallback` và cách xử lý kết quả/lỗi tool. https://docs.spring.io/spring-ai/reference/api/tools.html
- **Spring Security:** OAuth2 resource server, authentication/authorization và bảo vệ endpoint. https://docs.spring.io/spring-security/reference/
- **PostgreSQL:** transactions, unique constraints, `INSERT ... ON CONFLICT` và isolation levels. https://www.postgresql.org/docs/current/

**Nguyên tắc cuối:** phục hồi an toàn không phải “kết nối lại rồi chạy lại”, mà là **“xác minh connection mới, giữ nguyên danh tính operation cũ, đối soát side effect và chỉ thực thi khi có quyền lẫn bằng chứng chống trùng”**.
