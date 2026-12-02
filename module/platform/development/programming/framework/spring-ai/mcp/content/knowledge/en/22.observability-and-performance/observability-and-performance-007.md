# Tối ưu cache danh mục và resource với phạm vi quyền phù hợp

Một ứng dụng **Spring AI MCP** thường kết nối nhiều MCP Servers và liên tục hỏi `tools/list`, `resources/list` hoặc `resources/read` để xây dựng ngữ cảnh cho `ChatClient`. Khi lượng người dùng và số phiên tăng, việc tải lại cùng một danh mục công cụ, JSON Schema hoặc tài liệu tham khảo ở mọi lượt chat gây tăng độ trễ, lưu lượng HTTP/STDIO, CPU và chi phí xử lý. Cache có thể giảm các chi phí này, nhưng cache thiết kế sai dễ tạo lỗi nghiêm trọng hơn: **danh mục công cụ của người dùng có quyền cao bị cấp cho người dùng khác, nội dung resource của tenant alpha xuất hiện trong context của tenant beta, hoặc quyền đã bị thu hồi vẫn được sử dụng nhờ bản cache cũ**.

Bài học thuộc chương **Quan sát hệ thống và tối ưu hiệu năng** của module **SPRING_AI_MCP**. Trong module, Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources và prompts** thông qua hợp đồng thống nhất; người học xây MCP Server/Client, tích hợp `ChatClient`, chọn transport, bảo vệ quyền truy cập và kiểm thử lỗi gọi công cụ. Ở bài này, chúng ta thiết kế **cache cho danh mục và nội dung resource** có giới hạn độ mới, phân vùng theo phạm vi quyền và có khả năng kiểm chứng hiệu quả bằng số liệu.

> **Nguyên tắc xuyên suốt:** Cache có thể tiết kiệm việc **khám phá metadata** hoặc **tải lại nội dung đã được phép xem**. Cache **không** phải bằng chứng rằng một principal còn quyền trong lần truy cập hiện tại, và **không thay thế việc phân quyền trực tiếp tại MCP Server** mỗi khi gọi `tools/call` hoặc `resources/read`.

> **Lưu ý tương thích:** Cơ chế đăng ký tool, `ToolCallbackProvider`, các callback từ danh mục MCP, notifications và API transport có thể khác giữa các bản Spring AI, MCP Java SDK và protocol version. Mỗi ví dụ đặt tên schema/cache tại tầng ứng dụng đều được ghi rõ; không giả định Spring AI tự bật cache catalogue hoặc MCP mặc định hỗ trợ HTTP ETag cho mọi JSON-RPC request. Kiểm tra **negotiated protocol version** và capabilities thật trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cache của MCP Client/Host**, cache ở MCP Server, cache dữ liệu nghiệp vụ và HTTP/proxy cache.
2. Xác định những dữ liệu có thể cache: danh mục `tools`, `resources`, `prompts`, schema, nội dung tài liệu và những dữ liệu **không nên cache**.
3. Thiết kế cache key bao gồm **server identity, tenant, principal, quyền hiệu lực, policy revision, protocol/capability và định danh đối tượng** khi cần.
4. Phân biệt cache hit với **quyền hiện còn hợp lệ**; luôn có authorization ở điểm thực thi và điểm trả dữ liệu.
5. Chọn TTL và giới hạn staleness theo mức độ nhạy cảm, thay đổi nội dung và chính sách thu hồi quyền.
6. Kết hợp các notifications `listChanged`, `resources/updated`, subscribe và reconnect với invalidation khi phiên bản hỗ trợ.
7. Quản lý catalogue thay đổi nhưng `ChatClient` vẫn giữ ToolCallbacks cũ; phát hiện sự lệch giữa cache danh mục và công cụ model có thể gọi.
8. Tránh cross-tenant leak, cache poisoning, token/PII leak, thundering herd và dùng stale dữ liệu sai.
9. Viết Java cache abstraction/test độc lập SDK trước khi nối vào MCP Client hoặc Server adapter.
10. Đo hit/miss, backend calls, p95/p99 latency, invalidation lag, stale-hit rate và lỗi phân quyền.
11. Kiểm thử STDIO và Streamable HTTP với các kịch bản đổi quyền, cập nhật tài liệu, nhiều principal và mất notifications.
12. Hoàn thiện một **cache policy và báo cáo nghiệm thu có bằng chứng** cho từng nhóm dữ liệu.

Kết quả mong đợi: các lần đọc hợp lệ cùng phạm vi quyền có thể tái sử dụng bản cache còn mới; thay đổi quyền, tenant, danh mục hoặc resource không khiến Client phục vụ nội dung sai người; mọi lệnh hành động vẫn được Server kiểm tra quyền.

## 2. Case study: ba MCP Servers, hai tenant

Giả sử `ChatClient` của hệ thống chăm sóc khách hàng kết nối ba Servers:

| MCP Server | Công bố | Nhóm người dùng | Độ nhạy cảm |
| --- | --- | --- | --- |
| `orders-mcp` | `lookup_order_status`, `tools/list`, resource hướng dẫn đơn hàng | Nhân viên tenant alpha/beta | Đơn hàng và tình trạng đơn riêng tư |
| `support-mcp` | `create_support_ticket`, `get_ticket_status`, prompt hỗ trợ | Operator có scope/approval | Có hành động ghi và quyền riêng |
| `policies-mcp` | `resources/list`, `resources/read` chính sách công khai và nội bộ | Public/nhân viên theo tenant | Tài liệu công khai hoặc theo tổ chức |

Principal mẫu:

- `alice` thuộc tenant `alpha`, có `orders:read` và `policies:read`.
- `bob` thuộc tenant `beta`, có `orders:read` và `policies:read` nhưng **không được xem dữ liệu alpha**.
- `operator-alpha` có thêm `tickets:write` cùng approval.
- `support-chat-service` là OAuth Client Credentials principal; không tự đại diện Alice hoặc Bob nếu chưa có delegation đáng tin cậy.

Một resource ví dụ: `policy://alpha/shipping/current`. Khi Alice đọc, cache có thể giữ nội dung để tránh gọi Server lần nữa. Nếu Bob gửi chính URI đó, Server và Host phải **từ chối hoặc không phục vụ nội dung alpha**, ngay cả khi nội dung đã nằm trong bộ nhớ.

### Hai loại cache cần tách biệt

**Cache danh mục** trả lời: “Những tool/resource/prompt nào được Client biết và có thể quảng bá cho model?” Ví dụ `tools/list` và JSON Schema của `lookup_order_status`.

**Cache nội dung** trả lời: “Nội dung của resource có URI cụ thể là gì?” Ví dụ phần văn bản của `resources/read(policy://alpha/shipping/current)`.

Hai loại cache có **đơn vị key, thời gian sống và nguyên nhân invalidation khác nhau**. Không xóa nhòa chúng thành một danh sách “MCP cache”.

## 3. Cache nằm ở đâu trong luồng Spring AI MCP?

```mermaid
flowchart LR
    U["User / Service"] --> H["Spring AI Host<br/>ChatClient"]
    H --> HC["Host cache<br/>catalog + content"]
    HC --> C["MCP Client<br/>real protocol"]
    C -->|"STDIO hoặc Streamable HTTP"| S["MCP Server"]
    S --> SC["Server metadata/content cache"]
    SC --> B["Business backend / DB"]
    S --> P["Server AuthZ<br/>mỗi call/read"]
    P --> S
    H -.-> O["Metrics / Tracing"]
    C -.-> O
    S -.-> O
    SC -.-> O
```

| Vị trí | Có thể cache | Ranh giới tin cậy | Rủi ro |
| --- | --- | --- | --- |
| **Spring AI Host** | Model-visible tool definitions, MCP catalogue snapshots, resource content đã chọn | Người dùng/chat session và policy của Host | Dùng cùng callback hoặc prompt context cho nhiều người dùng khác quyền |
| **MCP Client connection** | `tools/list`/`resources/list`/`prompts/list` đã tải; đôi khi content | Scope của một Server connection và credentials tương ứng | Reuse connection/token sai principal hoặc cache cũ khi reconnect |
| **MCP Server** | Tool metadata, resource catalog, pre-rendered nội dung | Authorization tại Server; tenant/object ACL | Cache key bỏ tenant hoặc permission |
| **Business service/DB layer** | Dữ liệu đọc, bản dịch, policy snapshot, materialized view | Transaction và object-level ACL | Trả dữ liệu cũ hoặc đã bị thu hồi quyền |
| **HTTP gateway/CDN** | Chỉ phản hồi công khai đủ điều kiện và cấu hình tường minh | HTTP caching semantics, headers, user separation | Chia sẻ private response của Bearer requests |
| **LLM/ChatMemory** | Không được mặc định xem là resource cache | Nội dung đi vào ngữ cảnh model | Dữ liệu đã stale hoặc thuộc người khác tồn tại trong lịch sử chat |

**Chỉ một lớp cache hiệu quả** có thể đã đủ. Nhiều lớp cùng cache mà thiếu thống nhất invalidation sẽ làm tăng khó khăn truy vết: Server vừa cập nhật tài liệu nhưng Client, Host hoặc gateway tiếp tục cung cấp snapshot cũ.

### Những điều không nên đánh đồng

```text
MCP session ID != OAuth access token.
Cache hit != authorization ALLOW.
Tool xuất hiện trong tools/list != được phép tools/call.
Resource URI có trong resources/list != được phép resources/read.
HTTP 200 != tool execution thành công.
OAuth token còn hạn != quyền không thể bị thu hồi.
Model-visible tool definitions != catalog authoritative tại Server.
```

## 4. Danh mục MCP nào được phép cache?

Bản `initialize` và các capability declarations tạo nền để biết Server hỗ trợ gì. Không nên lưu catalogue của một phiên **mà không gắn với version/capability/identity**.

| Danh mục | Nội dung có thể tái sử dụng | Cần xác minh |
| --- | --- | --- |
| `tools/list` | Tool name, description, input schema, annotations theo version | Server identity, quyền công bố tool, danh mục đổi, schema đổi |
| `resources/list` | Resource URI, name, MIME, mô tả | Danh sách phụ thuộc principal/tenant không? |
| `resources/templates/list` | URI templates khi Server/version hỗ trợ | Không tự suy mọi URI thuộc template đều được phép đọc |
| `prompts/list` | Prompt names, description, arguments | Prompt catalog có lọc theo role không? |
| `initialize` response | Server capabilities, info và negotiated version trong phiên | Reconnect phải thương lượng lại; không dùng snapshot cũ thay handshake |
| `listChanged` notification | Tín hiệu danh mục thay đổi | Event có đáng tin, đã được quảng bá hỗ trợ, Client đã refresh chưa? |

**Không cache một response `initialize` rồi bỏ qua initialize của kết nối mới.** Có thể lưu metadata để quan sát hoặc tối ưu UI trong thời gian chuẩn bị, nhưng **MCP Client vẫn phải hoàn tất protocol lifecycle** với Server hiện tại theo version.

### Cache danh mục không phải quyền

Một Server có thể trả cùng `tools/list` cho mọi user, nhưng mỗi `tools/call` có policy riêng. Một Server khác có thể trả catalogue **lọc theo principal**. Thiết kế cache phải tính tới cả hai:

- Nếu Server cam kết catalogue công khai, ổn định và không tiết lộ dữ liệu nhạy cảm, có thể cân nhắc cache chung phần **metadata thực sự public**.
- Nếu kết quả phụ thuộc scopes/tenant/subject, phải cache **theo authorization partition** hoặc không cache.
- Ngay cả khi catalogue cache public, **MCP Server luôn kiểm lại quyền trên hành động thực**.

Không dùng thông tin “đã thấy tool `delete_order` trong catalogue” làm token được phép gọi tool đó.

## 5. Tài liệu resource: metadata và content không giống nhau

Với resources, cần phân biệt:

1. `resources/list` — **danh sách** URI và metadata.
2. `resources/read` — **nội dung** của một URI.
3. `resources/templates/list` — template URI khi được hỗ trợ.
4. `resources/subscribe` và notifications về resource — **cơ chế theo dõi cập nhật tùy chọn**.
5. Chế độ cache của ứng dụng — TTL, policy version, revision và response shape.

Ví dụ, Alice thấy danh mục:

```json
{
  "resources": [
    {
      "uri": "policy://alpha/shipping/current",
      "name": "Chính sách giao hàng alpha",
      "mimeType": "text/markdown"
    }
  ]
}
```

Khi đọc resource:

```json
{
  "contents": [
    {
      "uri": "policy://alpha/shipping/current",
      "mimeType": "text/markdown",
      "text": "Áp dụng chính sách alpha phiên bản 7."
    }
  ]
}
```

Đây là **ví dụ MCP response fragment**, không phải JSON-RPC envelope đầy đủ. Cả danh mục lẫn nội dung có thể chứa dữ liệu riêng của tenant, nên không cache bằng một key chỉ có `uri`.

### Vì sao metadata cũng có thể nhạy cảm?

URI như `reports://alpha/merger-plan/2026` hoặc tên resource `Internal acquisition plan` có thể làm lộ sự tồn tại của tài liệu. Vì vậy một `resources/list` bị lọc theo quyền **phải được phân vùng** theo principal/tenant; không chỉ cache nội dung `resources/read` mới cần quyền.

### Cache content phải giữ representation

Một URI có thể thay đổi nội dung, MIME hoặc định dạng theo thời gian. Nếu cùng URI có lựa chọn `language`, output format hay business version do ứng dụng định nghĩa, cache key phải bao gồm **những biến ảnh hưởng đến bytes thực**. Không tự giả rằng `resources/read` có tham số HTTP `Accept-Language` chuẩn cho mọi MCP implementation; nếu localization là feature riêng, ghi rõ vào application contract.

## 6. Mô hình rủi ro khi cache sai phạm vi

| Mối nguy | Minh họa | Nguyên nhân | Kiểm soát |
| --- | --- | --- | --- |
| **Cross-tenant leak** | Bob nhận tài liệu alpha | Key chỉ có URI hoặc tool name | Tenant/subject partition và ACL tại mỗi read |
| **Privilege downgrade leak** | Operator mất `tickets:write` nhưng vẫn thấy tool ghi | Cache catalogue từ token cũ | Permission/policy stamp, invalidate, Server reauthorize |
| **Cross-server collision** | `search` của Server A được dùng thay B | Key chỉ có tool name | Trusted server connection ID |
| **Schema drift** | Model gọi tool với JSON Schema cũ | Cache chưa refresh sau catalogue update | TTL + listChanged + schema revision |
| **Stale content** | Dùng chính sách giao hàng phiên bản 6 thay 7 | Chỉ TTL dài, không nhận updated signal | Update notification + version/check backstop |
| **Unauthorized prefetch** | Host tải tài liệu cho toàn bộ tenants | Prefetch không theo quyền | Prefetch sau authorization, theo partition |
| **Cache poisoning** | User cung cấp URI/alias giả, ghi đè cache của Server khác | Trust untrusted keys/content | Canonicalize theo Server registry, schema/URI validation |
| **Token leakage** | Bearer token làm cache key trên logs/metrics | Ghi raw header/JWT | Opaque identity partition, không log secret |
| **Authorization replay** | Cache một `ALLOW` từ policy cũ | Coi decision có hiệu lực mãi | Policy version, object ACL, reauthorize |
| **Stale error** | `403` bị cache rồi user có scope vẫn bị chặn | Cache auth failures chung | Không shared-cache 401/403; retry sau quyền mới |
| **Stampede** | 1.000 phiên hết TTL cùng tải một resource | Không single-flight/jitter | Coalescing, jitter, concurrency limit |
| **Memory exhaustion** | Mỗi principal tạo hàng nghìn cache keys | Không quota/eviction | TTL, max size, per-tenant budgets |

**Phân quyền là bất biến an toàn**, không phải một chỉ số hiệu năng có thể hy sinh để tăng hit ratio. Nếu không xác định chắc nội dung có public/tenant-specific/subject-specific hay không, hãy chọn **không chia sẻ cache giữa các principal**.

## 7. Phân loại dữ liệu trước khi đặt TTL

Không có một TTL “chuẩn MCP” phù hợp cho mọi loại resource. Cần phân nhóm theo **mức độ nhạy cảm, biến động và yêu cầu thu hồi quyền**.

| Nhóm dữ liệu | Ví dụ | Cache mặc định nên cân nhắc | Invalidation ưu tiên |
| --- | --- | --- | --- |
| **Public immutable** | Tài liệu công khai gắn content hash/revision bất biến | Có thể cache lâu nếu xác minh immutable | Content-addressed version/release |
| **Public mutable** | Chính sách website hiện hành | TTL hữu hạn và thay đổi chủ động | Revision/update event |
| **Tenant-specific metadata** | `resources/list` alpha | Theo tenant và policy, TTL ngắn | Permission/catalog change |
| **Subject-specific content** | Hướng dẫn theo hợp đồng riêng của Alice | Theo subject hoặc không cache | Logout, grant revoke, object ACL |
| **Sensitive rapidly changing** | Tình trạng đơn, số dư, quyền thao tác | Không cache ở Host hoặc TTL rất ngắn khi có căn cứ | Query authoritative |
| **Tool schema/catalog** | `tools/list` | Cache có TTL + event theo connection/principal | `listChanged`, reconnect, release |
| **Authorization decision** | “Alice được đọc A-1001” | Không xem như reusable content; chỉ reuse nếu policy quyết định có lifetime rõ | Reauthorize/permission epoch |
| **Tool execution result** | `create_support_ticket` | **Không cache theo kiểu GET response** | Idempotency/reconciliation riêng |

### TTL minh họa, không phải mặc định SDK

```text
catalog public, ít thay đổi          : 30–120 giây
catalog tenant-specific             : 10–60 giây
resources/list theo principal       : 10–30 giây hoặc tắt cache
resource public immutable có version: theo release/content hash
resource nhạy cảm hoặc đổi nhanh     : 0 giây (không cache Host)
resource tenant-specific ít đổi     : 0–30 giây nếu có SLA staleness và invalidation
authorization decisions             : không tái sử dụng vô hạn
```

Đây chỉ là **dải để bắt đầu đo lường trong lab**. Chính sách thật phải dựa vào SLA độ mới, khả năng invalidation và mức độ rủi ro; **không lấy số giây ví dụ làm giá trị do Spring AI khuyến nghị**.

Một TTL ngắn **không bảo đảm** quyền đã thu hồi có hiệu lực tức thời. Với dữ liệu nhạy cảm, Server phải thực hiện ACL theo request hiện tại; Host phải kiểm tra quyền sử dụng nội dung cache trước khi đưa nó vào model context.

## 8. Thiết kế cache key có phạm vi quyền

Một cache key chỉ có `uri` hoặc `toolName` là không đủ trong môi trường multi-server/multi-tenant.

### Đề xuất cho catalogue

```text
CatalogCacheKey = (
  canonicalServerConnectionId,
  transportKind,
  negotiatedProtocolVersion,
  capabilityFingerprint,
  catalogKind,               # tools / resources / prompts
  authenticatedSubjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  catalogVariant
)
```

### Đề xuất cho nội dung resource

```text
ResourceContentKey = (
  canonicalServerConnectionId,
  negotiatedProtocolVersion,
  authenticatedSubjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  canonicalResourceUri,
  requestedRepresentation,
  optionalKnownContentRevision
)
```

**Các field trên là cấu trúc ứng dụng**, không phải MCP key chuẩn. Cần lựa chọn field theo dữ liệu thực sự ảnh hưởng kết quả, không đưa mọi claims/headers vào key một cách mù quáng.

| Thành phần | Lý do | Cách lấy an toàn |
| --- | --- | --- |
| `canonicalServerConnectionId` | Phân biệt Servers trùng tool name/URI | Registry do Host kiểm soát, không tin tên tự khai từ untrusted Server |
| `transportKind` | Tránh reuse kết quả khác lifecycle/feature | Cấu hình connection đã xác minh |
| `negotiatedProtocolVersion` | Schema/behavior theo phiên | Kết quả `initialize` hiện tại |
| `catalogKind` / `resourceUri` | Phân biệt dữ liệu cache | Method/URI đã validate/canonicalize |
| `subjectPartition` | Tránh chia dữ liệu riêng cho hai user | Principal đã xác thực, có thể mã hóa/opaque |
| `tenantPartition` | Cách ly dữ liệu tenant | Trusted tenant mapping từ Server/AS |
| `effectivePermissionStamp` | Phân biệt phiên có scopes/roles khác nhau | Fingerprint từ quyền đã được xác minh |
| `policyRevision` | Hủy kết quả của policy cũ | Version/epoch do policy service quản lý |
| `representation` / `contentRevision` | Không trộn MIME/language/version | Application contract đáng tin cậy |

**Không đưa raw JWT, refresh token hoặc Authorization header vào cache key.** Token có thể chứa PII, được ghi trong log/metric/snapshot và tạo high-cardinality. Nếu muốn cache theo token lifetime, dùng reference nội bộ đủ bảo vệ và ghi nhận quyền hiệu lực, nhưng **không xem `exp` là bảo đảm quyền không bị thu hồi sớm**.

### Vì sao chỉ hash scopes là chưa đủ?

Hai người cùng tenant có thể cùng `orders:read` nhưng một người chỉ được đọc đơn của chính mình. Nếu catalogue hoặc resource content thay đổi theo owner, cùng scope hash **vẫn có thể làm lộ dữ liệu**. Cần tách theo subject hoặc xác định tập object-level entitlements được Server kiểm chứng, và **kiểm tra ACL ở mỗi lần truy cập**.

### Không tái sử dụng user string trong model prompt

`subjectPartition` và `tenantPartition` phải được tạo từ **authentication/delegation đã xác minh**, không lấy `userId`, `tenantId` do model sinh trong arguments. Một Client có thể gửi cùng text `tenant=alpha` nhưng không có quyền alpha.

## 9. Bất biến an toàn: authorization trước mọi cache hit

Một cache hit cần qua **hai kiểm tra**:

1. Caller hiện tại có quyền **nhận loại dữ liệu này** theo policy của Host và/hoặc Server không?
2. Cache entry có được tạo trong **đúng security partition, phiên bản và thời hạn** không?

```mermaid
flowchart TD
    R["Request resource URI"] --> I["Resolve trusted principal<br/>tenant + permission context"]
    I --> P{"Authorize current request"}
    P -->|DENY| D["Safe denial<br/>không đọc cache entry"]
    P -->|ALLOW| K["Build scoped cache key"]
    K --> C{"Hit + fresh + correct generation?"}
    C -->|Có| V["Return authorized cached content"]
    C -->|Không| F["MCP resources/read<br/>Server reauthorizes"]
    F --> S{"Success + cacheable?"}
    S -->|Không| E["Return error/no-store"]
    S -->|Có| W["Store bounded entry<br/>scoped to caller"]
    W --> V
```

**Lưu ý:** sơ đồ mô tả cache ở Host/Server ứng dụng, không phải method mặc định của Spring AI. Nếu Host không có đủ thông tin để chắc chắn reauthorize, với resource nhạy cảm lựa chọn an toàn là **không phục vụ nội dung từ Host cache mà gọi MCP Server**. Server là nơi thực thi ACL authoritative.

### Khác nhau giữa cache ở Host và Server

- **Host-side cache:** chỉ phục vụ nội dung đã được phép trong một principal/tenant context, nhưng không thể tự thay thế Server ACL khi quyền có thể bị thu hồi ngoài Host.
- **Server-side cache:** Server đã xác thực request và kiểm tra ACL đối với object hiện tại trước khi lấy cache content; có thể cache dữ liệu phía dưới mà vẫn giữ enforcement.
- **Cross-server/Host aggregator:** không gom nội dung từ hai Servers chỉ vì URI giống nhau; canonical server identity là một phần key.

Nếu ứng dụng yêu cầu **thu hồi quyền tức thì**, cần có permission revocation signal/policy epoch đáng tin cậy hoặc luôn kiểm lại quyền ở nguồn authoritative trước khi dùng bản cache. TTL không phải cơ chế thu hồi quyền.

## 10. Cache catalogue không đồng nghĩa cache ToolCallback

`tools/list` là snapshot danh mục công cụ tại MCP Server. Trong Spring AI, `ToolCallbackProvider` có thể biến danh mục đó thành `ToolCallback` để `ChatClient` gửi tool definitions tới model.

Các bước thực tế:

```text
MCP Server tools/list
  -> MCP Client tool catalogue
  -> Spring AI MCP ToolCallback adapter/provider
  -> Host filtered callback inventory
  -> ChatClient model-visible tool definitions
  -> Model requests a tool
  -> ToolCallback executes MCP tools/call
  -> MCP Server checks permission again
```

Có **ít nhất ba trạng thái** có thể bị stale:

1. Catalogue Server mới nhưng Client vẫn dùng snapshot cũ.
2. Client đã refresh catalogue nhưng Host vẫn giữ danh sách callbacks cũ.
3. Host đã cập nhật callbacks, nhưng một `ChatClient`/conversation/request lâu dài vẫn giữ definitions phiên trước.

### Ví dụ schema drift

Ban đầu Server quảng bá:

```json
{
  "name": "lookup_order_status",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" }
    },
    "required": ["orderId"]
  }
}
```

Phiên bản mới chuyển sang `orderReference`. Nếu Host tiếp tục gửi `orderId`, model có thể tạo tool call sai schema, dù MCP Client connection vẫn hoạt động.

**Giải pháp:** cache key/catalog entry gắn schema hash/revision của source; xử lý `listChanged` hoặc TTL refresh; rebuild/rebind callbacks **bằng API được Spring AI version hỗ trợ**; và luôn validate input ở Server. Không tự sửa method Java `@Tool` bằng cách thay cache entry thủ công rồi coi tool đã được cập nhật.

### Scope theo từng request

Nếu một `ChatClient.Builder` được cấu hình global với callbacks từ service account mạnh, không nên tái dùng cùng inventory cho mọi user rồi chỉ tin system prompt “không gọi tool cấm”. Với multi-user Host, thiết kế **request-scoped allowed callbacks hoặc policy filter** tương thích phiên bản, và Server vẫn phải authorize `tools/call`.

Nếu `McpToolFilter` hoặc filtering API tồn tại trong release, cần xem nó lọc ở phía nào và khi nào được chạy; không giả định tên API có mặt ở mọi version.

## 11. Vòng đời cache theo initialize, reconnect và capabilities

MCP Client và Server thương lượng phiên bản/capabilities trong `initialize`. Những thay đổi sau reconnect có thể vô hiệu hóa cache, kể cả khi public URL không đổi.

```mermaid
sequenceDiagram
    participant H as Host cache manager
    participant C as MCP Client
    participant S as MCP Server
    participant A as Auth / Policy

    C->>S: initialize
    S-->>C: protocolVersion + capabilities
    C->>H: connection snapshot
    H->>H: Partition cache theo server/version/policy
    H->>C: tools/list hoặc resources/list
    C->>S: MCP request
    S-->>C: Catalogue
    C-->>H: New snapshot
    H->>H: Store under scoped key
    A-->>H: Permission revision changed
    H->>H: Invalidate affected partition
    S-->>C: list_changed (khi hỗ trợ)
    C->>H: Notification
    H->>H: Invalidate catalogue
    H->>C: Request fresh list
    C->>S: tools/list hoặc resources/list
    S-->>C: Updated catalogue
```

### Khi nào cần hard invalidation?

- MCP Client reconnect hoặc Server restart và session/version/capabilities thay đổi.
- Spring AI/MCP Java SDK upgrade làm metadata/schema mapping thay đổi.
- Tool catalog được thêm/xóa/đổi schema, khi nguồn thông báo tin cậy.
- Resource catalog thêm/xóa URI hoặc thay chính sách hiển thị.
- Principal đổi, logout, token refresh làm scopes/tenant/delegation khác.
- Policy revision/role grant hoặc object ACL thay đổi.
- Server identity/endpoint trỏ sang instance/tenant khác.
- Security incident: token compromise, cache poisoning hoặc lộ dữ liệu.

Không giữ “last known good tool catalogue” từ tenant alpha để phục vụ tenant beta trong lúc Server unreachable. Với **cache nội dung nhạy cảm**, lỗi kết nối thường nên hiển thị trạng thái chưa thể xác minh thay vì phục vụ stale theo mặc định.

## 12. MCP notifications: tín hiệu invalidation theo capability

MCP có các cơ chế thay đổi danh mục hoặc cập nhật resource, nhưng phải kiểm tra đúng **protocol version, capability flags và SDK callbacks thực có**.

| Sự kiện/tính năng | Điều kiện hợp lệ | Cache cần xử lý |
| --- | --- | --- |
| `notifications/tools/list_changed` | Server hỗ trợ/quảng bá thay đổi tools theo version | Invalidate `tools/list` snapshot; reload và cập nhật callbacks |
| `notifications/resources/list_changed` | Server quảng bá `resources.listChanged` | Invalidate `resources/list`; re-list theo principal |
| `notifications/prompts/list_changed` | Server quảng bá `prompts.listChanged` | Invalidate `prompts/list` và prompt metadata |
| `resources/subscribe` | Server có capability subscribe và đã chấp nhận subscription | Đăng ký theo URI với quyền phù hợp |
| `notifications/resources/updated` | Resource update notification khi subscription/contract hỗ trợ | Invalidate nội dung URI tương ứng; re-read khi cần |
| Session reconnect/initialize | Transport/protocol lifecycle | Re-evaluate capabilities và cache partition |
| Ứng dụng gửi `permissionEpochChanged` | **Custom application signal**, không phải MCP core notification | Invalidate security partitions liên quan |

Tên và payload có thể đổi theo MCP protocol version; không tự tạo cờ `capabilities.cache=true` hay `capabilities.etag=true` rồi coi là chuẩn MCP.

### Notifications không phải cơ chế bảo mật duy nhất

- Có thể mất event khi STDIO process chết hoặc HTTP/SSE disconnect.
- Client có thể chưa subscribe, hoặc capability không được Server quảng bá.
- Một Server có thể thay resource mà không phát notification nếu contract không yêu cầu.
- Event đến trễ hoặc lặp có thể làm cache sai nếu không có generation/revision.
- Notification có thể tiết lộ URI của resource nhạy cảm; Server phải áp dụng policy khi phát cho subscriber.

Do đó cần **TTL/reconnect refresh như backstop** và **authorization hiện tại**. Nếu không có update notifications, đặt TTL theo SLA. Nếu update notifications có, chúng giúp giảm stale window nhưng không thay ACL.

### Quy trình xử lý listChanged

```text
onMcpNotification(server, event):
    verify event belongs to authenticated server connection

    if event is tools/list_changed:
        invalidate tools catalog partition for server/connection
        schedule single-flight tools/list refresh
        rebuild affected model-visible callbacks under current policy

    if event is resources/list_changed:
        invalidate resource catalog partitions for server
        refresh authorized resource lists on demand

    if event is resources/updated for uri:
        invalidate content entries scoped to this server + uri
        do NOT attach updated content directly to all users

    if connection reset:
        invalidate / mark stale all session-dependent snapshots
        re-initialize before new catalogue use
```

Đây là **pseudocode của Host**, không phải một tập hàm được mặc định cung cấp trong Spring AI. Notification không mang quyền mới; refresh phải dùng **credentials/principal hiện tại**.

## 13. TTL, content revision và sự khác biệt với HTTP ETag

### TTL giúp gì?

TTL (time to live) giới hạn khoảng thời gian một cache entry được xem là fresh. Nếu `cacheTime=t0`, `ttl=30s`, entry bị xem là expired sau t0+30s nếu không có invalidation sớm hơn. Tuy nhiên TTL không xác minh dữ liệu còn **được phép** dùng.

### Revision giúp gì?

Một `contentRevision` hoặc `policyVersion` do application quản lý cho phép invalidation chính xác hơn:

```text
ResourceIdentity:
  serverId = policies-mcp
  uri = policy://alpha/shipping/current
  revision = 7
  subjectPartition = alice-ref
  tenantPartition = alpha
```

Khi revision chuyển sang 8, key cũ không còn phù hợp. Nếu revision nằm trong một custom metadata field, cần ghi rõ đó là **hợp đồng ứng dụng**, không phải trường bắt buộc của mọi MCP `resources/read`.

### MCP resources/read không phải HTTP GET tài liệu

Một MCP Client Streamable HTTP có thể gửi **JSON-RPC `resources/read` qua POST** tới endpoint `/mcp`. Không tự gắn `If-None-Match`, `ETag` và chờ `304 Not Modified` như một HTTP GET tài liệu bình thường. Nếu Server/transport hoặc gateway của dự án hỗ trợ một **endpoint HTTP tài liệu riêng** có ETag, cache HTTP đó phải được thiết kế theo contract **ngoài** MCP JSON-RPC và không được lẫn response của hai cơ chế.

Có thể xây **conditional read ở tầng ứng dụng** nếu cả Client và Server đã thống nhất extension/version, nhưng không được tuyên bố đây là chuẩn MCP mặc định.

### Chọn TTL theo freshness budget

```text
Maximum staleness allowed by product = B
TTL = T
Event propagation delay (when available) = D

For data whose freshness is enforced only by TTL:
  T must be no greater than B.

With event invalidation:
  measured stale window may approach D,
  but loss of notification means TTL T is still backstop.
```

Nếu requirement yêu cầu **không bao giờ** đưa tài liệu đã bị thu hồi quyền vào model context, một TTL hữu hạn vẫn không đủ. Cần authorization/revision check đáng tin cậy mỗi lần sử dụng hoặc không cache data nhạy cảm ở Host.

## 14. Chính sách dùng stale: không mặc định stale-while-revalidate an toàn

`stale-while-revalidate` nghĩa là phục vụ nội dung cũ trước, đồng thời tải bản mới ở background. Kỹ thuật này có thể cải thiện latency nhưng không phù hợp cho mọi loại resource.

| Resource | Stale-while-revalidate? | Lý do |
| --- | --- | --- |
| Tài liệu public bất biến gắn version | Có thể hợp lý | Nội dung không đổi, không mang ACL động |
| Tài liệu public “current” | Có thể theo SLA | Rủi ro trả thông tin cũ; phải nêu version |
| Metadata tool public ổn định | Có thể dùng ngắn hạn khi Server unavailable, theo policy | Schema drift có thể gây lỗi tool calls |
| Resource tenant-specific | Không mặc định | ACL có thể đổi, thông tin riêng tư |
| Resource cá nhân/nhạy cảm | Thường không | Quyền thu hồi và dữ liệu mới quan trọng |
| Tool authorization decision | Không | Permission stale có thể nâng quyền |
| Kết quả tool ghi | Không | Side effect phải qua idempotency và transaction |

**Lời khuyên:** nếu content từ cache đã expired và Server không thể xác minh quyền hiện tại, hãy trả thông báo “Không thể xác minh nội dung mới nhất” thay vì âm thầm đưa text cũ vào `ChatClient`. Với tài liệu public có thể dùng stale, UI/model nên nêu timestamp/revision rõ và hệ thống phải vẫn enforce chính sách sử dụng.

Không cache lỗi `401 Unauthorized` hoặc `403 Forbidden` như kết luận “user này vĩnh viễn không có quyền”. Khi token refresh hoặc quyền được cấp lại, Client phải thử theo flow phù hợp.

## 15. Thiết kế Java: scoped cache key và kiểm quyền

Ta xây một cache **minh họa bằng Java thuần** để thấy rõ key và kiểm quyền. Đây không phải Spring AI API: một adapter ứng dụng sẽ gọi MCP Client `resources/read` bên trong hàm tải nội dung khi cache miss.

### 15.1. Cache key từ trusted context

```java
import java.util.Objects;

public record ScopedResourceKey(
        String canonicalServerId,
        String protocolVersion,
        String subjectPartition,
        String tenantPartition,
        String effectivePermissionStamp,
        String policyRevision,
        String canonicalUri,
        String representation) {

    public ScopedResourceKey {
        Objects.requireNonNull(canonicalServerId);
        Objects.requireNonNull(protocolVersion);
        Objects.requireNonNull(subjectPartition);
        Objects.requireNonNull(tenantPartition);
        Objects.requireNonNull(effectivePermissionStamp);
        Objects.requireNonNull(policyRevision);
        Objects.requireNonNull(canonicalUri);
        Objects.requireNonNull(representation);

        if (canonicalServerId.isBlank()
                || subjectPartition.isBlank()
                || tenantPartition.isBlank()
                || canonicalUri.isBlank()) {
            throw new IllegalArgumentException("Invalid cache scope");
        }
    }
}
```

**Không cho model sinh record key này.** `subjectPartition`, `tenantPartition`, `effectivePermissionStamp` và `policyRevision` phải đến từ principal đã xác thực cùng policy service, không phải `tools/call.arguments`.

### 15.2. Cache content đơn giản có expiry

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Supplier;

public final class ScopedResourceCache {

    private record Entry(String content, Instant expiresAt) {}

    private final Clock clock;
    private final ConcurrentMap<ScopedResourceKey, Entry> items =
            new ConcurrentHashMap<>();

    public ScopedResourceCache(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public String read(
            ScopedResourceKey key,
            Runnable authorizeCurrentRead,
            Supplier<String> loadFromMcp,
            Duration ttl) {

        Objects.requireNonNull(key);
        Objects.requireNonNull(authorizeCurrentRead);
        Objects.requireNonNull(loadFromMcp);
        Objects.requireNonNull(ttl);

        // QUAN TRỌNG: reauthorize ở mỗi read, kể cả cache hit.
        authorizeCurrentRead.run();

        if (ttl.isZero() || ttl.isNegative()) {
            return loadFromMcp.get();
        }

        Instant now = clock.instant();
        Entry cached = items.get(key);

        if (cached != null && now.isBefore(cached.expiresAt())) {
            return cached.content();
        }

        // Chỉ cache kết quả đọc hợp lệ, đã qua validation/ACL.
        String loaded = Objects.requireNonNull(loadFromMcp.get());
        items.put(key, new Entry(loaded, clock.instant().plus(ttl)));
        return loaded;
    }

    public void invalidate(ScopedResourceKey key) {
        items.remove(key);
    }

    public void invalidateServer(String canonicalServerId) {
        items.keySet().removeIf(
                key -> key.canonicalServerId()
                        .equals(canonicalServerId));
    }

    public void clear() {
        items.clear();
    }
}
```

**Giới hạn cần hiểu:** đây là **mô hình học tập**, không phải cache production:

- `authorizeCurrentRead.run()` phải gọi **policy check thật**, không phải callback rỗng.
- Nếu quyền có thể bị thu hồi ở MCP Server nhưng Host không biết, Host-side check đơn thuần có thể stale; khi đó **không dùng Host cache nội dung nhạy cảm** hoặc yêu cầu Server xác thực quyền ở mỗi lần đọc.
- Cache này chưa có max-size, weighted eviction, encryption, dedup/single-flight hoặc per-tenant budgets.
- Hai luồng miss cùng key có thể cùng gọi Server.
- Một update đến giữa lúc miss load và `put` có thể làm entry cũ được chèn lại. Production cần generation token/CAS hoặc cơ chế version-aware.
- Entry chỉ chứa text. MCP resources có thể chứa nhiều content blocks, blob/MIME/URI; production cần bảo toàn cấu trúc và kiểm soát kích thước.
- Không tự cache `CallToolResult` từ tool ghi bằng class này.

### 15.3. Chính sách cho cache catalogue

Cache catalogue có thể dùng key tương tự, nhưng `canonicalUri` nên thay bằng `catalogKind` và `catalogVariant`; value là **immutable snapshot** của danh sách/JSON schemas, không phải live mutable tool object.

```text
ScopedCatalogKey(
  serverConnectionId,
  negotiatedProtocolVersion,
  capabilityFingerprint,
  subjectPartition,
  tenantPartition,
  effectivePermissionStamp,
  policyRevision,
  catalogKind
)
```

Đây là **pseudocode cấu trúc**, không phải Java class đã định nghĩa ở phần trên. Sau khi catalogue invalidated, Host phải **nạp lại callbacks** và lọc theo quyền hiện tại, không chỉ xóa một Map rồi để ChatClient tiếp tục gọi metadata cũ.

## 16. JUnit 5: chứng minh không chia cache giữa hai tenant

Unit tests cho cache policy không cần dựng MCP Server. Sau đó phải chạy integration tests với Server thật để xác minh quyền và notifications.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ScopedResourceCacheTest {

    private final Clock fixedClock = Clock.fixed(
            Instant.parse("2026-11-28T00:00:00Z"),
            ZoneOffset.UTC);

    private ScopedResourceKey key(
            String subject, String tenant) {
        return new ScopedResourceKey(
                "policies-mcp",
                "2025-03-26",
                subject,
                tenant,
                "orders-read-v1",
                "policy-v7",
                "policy://" + tenant + "/shipping/current",
                "text/markdown");
    }

    @Test
    void samePrincipalSamePartitionHitsCache() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);

        ScopedResourceKey alice = key("alice-ref", "alpha");
        AtomicInteger backendCalls = new AtomicInteger();

        String first = cache.read(
                alice,
                () -> {}, // chỉ là unit stub; production check thật
                () -> {
                    backendCalls.incrementAndGet();
                    return "alpha policy version 7";
                },
                Duration.ofSeconds(30));

        String second = cache.read(
                alice,
                () -> {},
                () -> {
                    backendCalls.incrementAndGet();
                    return "should not be loaded";
                },
                Duration.ofSeconds(30));

        assertEquals(first, second);
        assertEquals(1, backendCalls.get());
    }

    @Test
    void differentTenantCannotReuseSameEntry() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);

        String alpha = cache.read(
                key("alice-ref", "alpha"),
                () -> {},
                () -> "alpha-secret",
                Duration.ofSeconds(30));

        String beta = cache.read(
                key("bob-ref", "beta"),
                () -> {},
                () -> "beta-secret",
                Duration.ofSeconds(30));

        assertEquals("alpha-secret", alpha);
        assertEquals("beta-secret", beta);
        assertNotEquals(alpha, beta);
    }

    @Test
    void deniedRequestCannotReadEvenWarmCache() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);
        ScopedResourceKey alice = key("alice-ref", "alpha");

        cache.read(
                alice, () -> {}, () -> "private-policy",
                Duration.ofMinutes(1));

        assertThrows(SecurityException.class, () ->
                cache.read(
                        alice,
                        () -> {
                            throw new SecurityException(
                                    "Access revoked");
                        },
                        () -> fail("Must not load"),
                        Duration.ofMinutes(1)));
    }

    @Test
    void invalidationForcesReload() {
        ScopedResourceCache cache =
                new ScopedResourceCache(fixedClock);
        ScopedResourceKey alice = key("alice-ref", "alpha");
        AtomicInteger calls = new AtomicInteger();

        cache.read(alice, () -> {},
                () -> "rev-" + calls.incrementAndGet(),
                Duration.ofMinutes(1));
        cache.invalidate(alice);

        String next = cache.read(alice, () -> {},
                () -> "rev-" + calls.incrementAndGet(),
                Duration.ofMinutes(1));

        assertEquals("rev-2", next);
        assertEquals(2, calls.get());
    }
}
```

**Ý nghĩa kiểm thử:** các case xác minh cache partition, cache hit, kiểm quyền trước trả entry và invalidation. Chúng **chưa chứng minh** principal thực lấy từ JWT/OS trust boundary, chưa kiểm Spring AI MCP Client, và không chứng minh Server reauthorize `resources/read`. Thêm integration tests ngay sau khi nối adapter thật.

### Test cần bổ sung cho expiry

Ở example dùng `Clock.fixed`, muốn kiểm hết TTL thì tạo `Clock` điều khiển được trong fixture thay vì `Thread.sleep(31000)`. Test phải thấy entry stale không được trả khi qua expiry; nếu dùng cache production có background refresh, assert chính sách phục vụ stale là có chủ đích.

## 17. Kết nối cache với Spring AI MCP Client an toàn

Khi Spring AI Host sử dụng `MCP Java SDK Client` và `ToolCallbackProvider`, có một số đường cache khả thi:

1. Adapter ứng dụng cache **metadata snapshot** từ `tools/list` trước khi quyết định callback set cho từng request.
2. Resource read service cache **nội dung resource đã được phép** sau khi gọi MCP Client, trong phạm vi đúng principal/tenant.
3. MCP Server tự cache kết quả từ service/DB **sau khi kiểm tra authorization**.
4. Với immutable public policy, có thể dùng kho nội dung chuyên dụng có version, nhưng vẫn thực thi allowlist URI của Server.

**Không giả định** chỉ khai báo một `@Cacheable` trên bean của Spring AI là tất cả request dùng chung cache đã an toàn. Nếu Spring Cache dùng mặc định key chỉ là `uri`, nhiều user có thể chia sẻ kết quả.

### Ví dụ annotation cần thận trọng

```java
// KHÔNG an toàn khi content phụ thuộc principal/tenant:
@Cacheable("mcpResourceContents")
public String resourceText(String uri) {
    return mcpClientResourceRead(uri);
}
```

Nếu `resourceText` bị gọi cho Alice rồi Bob cùng URI, Spring Cache có thể tái dùng content của Alice. Một cách tốt hơn là **tách current authentication check khỏi cache loader** và dùng explicit scoped key:

```text
readResource(authenticatedRequest, uri):
    principal = resolveTrustedPrincipal(authenticatedRequest)
    assertPermission(principal, uri)      # mỗi lần đọc
    key = buildScopedResourceKey(principal, uri, serverVersion)
    return cache.getOrLoad(
        key,
        () -> serverAuthorizedResourceRead(principal, uri)
    )
```

Đây là pseudocode — không phải chữ ký `@Cacheable`, `McpSyncClient` hay `ToolCallbackProvider`. Nếu policy đòi Server xác minh quyền mỗi lần, việc Host dùng local cache phải được **tắt hoặc giới hạn public content**, còn Server có thể cache data bên dưới lớp authz.

### Điều cần xác minh trên Spring AI version

- Server/tool callbacks được phát hiện vào thời điểm nào: startup, connect, mỗi request hay refresh?
- Có callback/notification listener nào cho `tools.listChanged`/`resources.listChanged` không?
- API cập nhật tool definitions của `ChatClient` có thể dùng theo từng request hay phải dựng builder/client mới?
- Một MCP Client connection có gắn với một service identity hay user identity?
- Có người dùng nào dùng lại `ChatClient` singleton với privileged callbacks không?
- Adapter xử lý `CallToolResult.isError` và transport error ra sao khi metadata stale?
- Có hỗ trợ nhiều Servers trùng tool name và tên alias định tuyến không?

Không khẳng định `McpToolFilter` luôn đủ để triển khai dynamic per-user authorization. Tool filtering ở Host làm giảm bề mặt model thấy, **không thay Server-side `tools/call` authorization**.

## 18. Cache tại Server: nơi thích hợp cho dữ liệu nhạy cảm

Nếu cần tối ưu việc đọc một resource tenant-specific nhưng quyền có thể thay đổi nhanh, **Server-side content cache phía sau authorization** thường dễ kiểm soát hơn Host-side cache.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant A as Authorization policy
    participant K as Scoped Server cache
    participant D as Data store

    C->>S: resources/read(uri) + authenticated context
    S->>A: Validate principal, tenant, object ACL
    alt DENY
        A-->>S: DENY
        S-->>C: Safe error, no data
    else ALLOW
        A-->>S: ALLOW
        S->>K: read(key=tenant + resource + representation + revision)
        alt Fresh hit
            K-->>S: cached content
        else Miss/stale
            K->>D: read content
            D-->>K: current data
            K-->>S: authorized snapshot
        end
        S-->>C: MCP ReadResourceResult
    end
```

### Điều kiện để có thể cache dùng chung trong một tenant

Một resource có thể có **cùng nội dung cho mọi user đã được phép trong tenant**, nhưng:

- Quyền đọc của **từng caller** phải được kiểm trước khi return.
- Dữ liệu thực sự không biến đổi theo subject, roles, consent hoặc projection.
- Cache key tenant/resource/representation/revision đủ phân biệt.
- Khi ACL hoặc content thay đổi, Server invalidates/bumps revision.
- Không đưa dữ liệu tenant này vào cache namespace tenant khác.

Nếu resource được cá nhân hóa theo người dùng, key vẫn phải theo **subject** hoặc bỏ cache. “Cùng tenant” không tự bằng “cùng quyền trên mọi object”.

## 19. Cache invalidation khi quyền và token thay đổi

Một số sự kiện thay đổi content; một số thay đổi **quyền**. Hai loại này cần xử lý khác nhau.

| Sự kiện | Catalogue | Content | Authorization |
| --- | --- | --- | --- |
| Tool schema đổi | Invalidate `tools/list` | Không nhất thiết đổi content | Validate tool handler mới |
| Resource URI được thêm/xóa | Invalidate `resources/list` | Xóa entry URI bị xóa | Recheck object ACL |
| Resource text đổi | Có thể giữ catalog nếu URI không đổi | Invalidate content/revision | Reauthorize read |
| User bị thu hồi `policies:read` | Invalidate user partition | Không phục vụ private content | **DENY** trên request mới |
| User chuyển tenant | Invalidate/clear old partition | Không trộn dữ liệu | Update trusted tenant |
| Token refresh giữ nguyên scopes | Không tự bắt buộc xóa mọi public metadata | Cân nhắc permission epoch | Authorization lại |
| Token refresh đổi scopes | Invalidate affected partition | Không phục vụ content của quyền cũ | Effective permissions mới |
| Logout hoặc delegated user switch | Clear subject-scoped entries | Clear/restrict content | Không tái dùng identity cũ |
| Policy engine version đổi | Reevaluate catalog filters | Invalidate security-dependent entries | Apply revision mới |
| MCP Server reconnect/upgrade | Snapshot lại capabilities/catalog | Invalidate session-sensitive content | Kiểm identity/permissions |

**JWT còn hạn không đồng nghĩa quyền còn hiệu lực trong nghiệp vụ**. Nếu Server có object ACL hoặc policy engine thay đổi giữa hai lần request, chỉ dựa vào `scope`/`exp` có thể không nhận biết thay đổi. Với dữ liệu nhạy cảm, cần kiểm tra quyền authoritative hoặc revocation event bảo đảm.

### Xử lý quyền được nâng và bị hạ

- **Grant:** sau khi policy cấp quyền mới, catalogue lọc theo principal có thể thiếu tool/resource vừa được phép. Invalidate và refresh để công bố quyền mới.
- **Revoke:** ngay lập tức **không sử dụng các entries cũ** còn thuộc phạm vi quyền đã rút. Không đợi hết TTL nếu dữ liệu nhạy cảm.
- **Session switch:** xóa/đổi namespace cache khi một user khác dùng cùng trình duyệt hoặc service process; không dùng cached resource content từ người trước.

Không xem notification `tools/list_changed` là tín hiệu đủ cho **mọi** thay đổi quyền. Nhiều quyền được thay đổi ngoài MCP tool catalog; cần policy epoch/application event riêng.

## 20. Concurrency, single-flight và race condition khi invalidation

Cache tối ưu hiệu năng có thể trở thành nguồn tăng tải khi nhiều requests cùng miss.

### Thundering herd

```text
10,000 ChatClient sessions
    -> same catalogue TTL expires
    -> all call tools/list simultaneously
    -> Server CPU/connection pool spikes
    -> latency increases / timeouts
    -> retries multiply load
```

Giải pháp:

1. **Single-flight/request coalescing** theo **cùng scoped key**: một loader active, các readers hợp lệ chờ cùng kết quả.
2. **TTL jitter** để tránh mọi key hết hạn cùng lúc.
3. **Bounded concurrency** và deadline cho refresh.
4. **Backoff** khi Server unavailable, tránh retry storm.
5. **Max cache size/weight** và per-tenant quotas.
6. **Proactive refresh** chỉ cho những entries còn được sử dụng, an toàn theo permission context.
7. Không gộp single-flight **giữa hai security partitions khác nhau**, kể cả cùng URI.

### Race: entry cũ quay lại sau invalidate

```text
T0: Loader A bắt đầu resources/read revision=7
T1: Server thay resource thành revision=8
T2: Client nhận resources/updated và invalidate cache
T3: Loader A trả nội dung revision=7
T4: Client put revision=7 trở lại cache => stale reinsert
```

Một cách giải quyết là **generation counter**:

```text
load(key):
    generationAtStart = currentGeneration(key)
    result = fetchFromServer()
    if currentGeneration(key) != generationAtStart:
        discard result and reload (bounded)
    else:
        store result with generationAtStart

invalidate(key):
    increase generation(key)
    remove stored entry
```

Đây là thiết kế ứng dụng, không phải API MCP core. Với distributed cache, cần atomic operations hoặc version comparison phù hợp. Không dùng `last write wins` vô điều kiện khi dữ liệu stale có thể ảnh hưởng quyết định nghiệp vụ.

### Avoid cache lock escalation

Đừng giữ global lock khi gọi MCP Server qua mạng. Nếu loader chậm hoặc timeout, các request khác, kể cả cho tenant khác, không được bị khóa theo. Single-flight phải **scoped** và có timeout/cancellation. Một `ConcurrentHashMap.computeIfAbsent` blocking IO có thể gây contention hoặc khó quản lý deadline; cân nhắc asynchronous loading/circuit breaker dựa vào hạ tầng thực.

## 21. Distributed cache và phân vùng bảo mật

Khi Host/Server scale nhiều replicas, local in-memory cache không chia sẻ invalidation với nhau. Một distributed cache có thể giảm duplication nhưng mang rủi ro mới.

| Chủ đề | Local per-process cache | Distributed cache |
| --- | --- | --- |
| Độ trễ | Thường thấp | Thêm round trip |
| Cách ly | Dễ theo process | Phải đảm bảo tenant/subject namespace |
| Invalidation | Theo process, notification listener | Pub/sub/version/TTL across replicas |
| Triển khai | Dễ | Thêm cluster, ACL, TLS, credentials |
| Leak risk | Qua memory/process/log | Qua network/shared storage/keys/metrics |
| Eviction | Giới hạn heap | Giới hạn cluster và quota |
| Consistency | Mỗi replica có snapshot riêng | Có thể đồng bộ nhưng không tuyệt đối tức thời |

### Bắt buộc có

- Tenant isolation trong key và trong **quyền truy cập cache store**.
- TLS/encryption/secret management cho cache backend khi có dữ liệu riêng tư.
- Key/value size limit, max entries, TTL và per-tenant budget.
- Không lưu JWT hoặc data thô không cần thiết vào key.
- Xử lý replay/injection khi cache bus nhận invalidation events.
- Kiểm tra serializers/deserializers; không dùng untrusted object deserialization.
- Monitoring eviction và backlog, tránh cache làm nghẽn đường authorization.

Không để “cache availability” trở thành lý do **bỏ qua authorization**. Nếu distributed cache unavailable, hệ thống có thể fetch authoritative data (nếu quyền được xác minh) hoặc fail closed với dữ liệu nhạy cảm, theo chính sách đã duyệt.

## 22. HTTP/CDN caching và MCP Streamable HTTP

Streamable HTTP gửi JSON-RPC tới endpoint HTTP; điều đó **không có nghĩa** có thể bật reverse-proxy cache cho `POST /mcp` như một public GET API.

### Những trường hợp rủi ro

- Gateway cache nguyên HTTP response chứa `resources/read` cho Bearer token A rồi trả cho token B.
- Cache key không bao gồm Authorization partition hoặc tenant.
- Response `401`/`403` bị cache chung.
- SSE event stream bị ghi/cached sai, gây lẫn notifications giữa sessions.
- MCP session ID/headers bị đưa vào cache key hoặc logs, tạo lộ dữ liệu.
- Hệ thống CDN dùng `Vary` không đầy đủ trong response có quyền.

**Khuyến nghị:** không cache chung HTTP responses từ **MCP authenticated JSON-RPC endpoint** tại CDN/proxy. Tối ưu ở MCP Server/Client với scoped policy. Nếu có public document HTTP endpoint khác được thiết kế riêng, sử dụng HTTP cache headers/ETag theo HTTP semantics **của endpoint đó**, không suy ra `resources/read` MCP tự hỗ trợ chúng.

### Bảo vệ response riêng tư

Các response có dữ liệu người dùng/tenant và lỗi auth thường nên có chính sách HTTP `Cache-Control: no-store` hoặc cấu hình tương đương theo yêu cầu của gateway/bộ nhớ đệm; kiểm tra implementation để bảo đảm proxy không lưu. `no-store` không có nghĩa không có **application-level cache an toàn** được kiểm soát riêng ở Server.

### Lưu ý STDIO

STDIO không đi qua HTTP proxy nhưng vẫn có cache ở Host/Client. Khi process chết/restart, cần re-initialize và không dùng danh mục cũ như bằng chứng Server hiện tại có cùng tool. Không ghi log debug/serialized cache vào stdout của MCP STDIO Server vì sẽ làm hỏng JSON-RPC framing.

## 23. Quan sát hiệu năng cache: đo những gì?

Không tối ưu chỉ bằng một tỷ lệ hit cao; đo **latency, correctness, freshness và isolation**.

### Metric ứng dụng đề xuất

| Metric | Ý nghĩa | Ví dụ nhãn cardinality thấp |
| --- | --- | --- |
| `mcp_catalog_cache_requests_total` | Tổng số truy cập catalogue cache | server class, catalog kind, hit/miss |
| `mcp_resource_cache_requests_total` | Truy cập cache content | resource class, hit/miss |
| `mcp_cache_hit_ratio` | Tỷ lệ hit trong thời kỳ đo | server group, cache kind |
| `mcp_cache_evictions_total` | Entry bị đẩy ra | reason: size/TTL/invalidate |
| `mcp_cache_entry_age_seconds` | Tuổi dữ liệu khi phục vụ | cache kind |
| `mcp_cache_stale_serves_total` | Số lần trả stale có chủ đích | content class |
| `mcp_cache_invalidation_lag_seconds` | Trễ từ update đến cache invalidation | server group |
| `mcp_cache_load_duration_seconds` | Thời gian tải khi miss | backend class |
| `mcp_catalog_refresh_failures_total` | Refresh catalogue thất bại | error class |
| `mcp_tool_catalog_mismatches_total` | Tool schema/callback version lệch | server group |
| `mcp_authz_denied_total` | Denials trên tool/resource | enforcement layer |
| `mcp_cross_tenant_leak_detected_total` | Test/guard phát hiện rủi ro cách ly | environment, test type |
| `mcp_cache_bytes` | Bộ nhớ cache ước lượng | cache tier |
| `mcp_cache_inflight_loads` | Số loader đang chạy | cache kind |

Các metric trên **do ứng dụng tự định nghĩa**, không phải tên có sẵn trong Spring AI/MCP Java SDK. Có thể dùng Micrometer/Observation phù hợp version, nhưng phải thiết kế instrumented hooks nơi cache thật hoạt động.

### Không dùng nhãn có cardinality cao

Không đưa vào metric labels:

- Raw `Authorization` hoặc JWT.
- `subjectId`, email, order ID, resource URI có user data.
- `Mcp-Session-Id`, JSON-RPC request ID, invocation ID.
- Nội dung tool description hoặc full exception message.

Có thể dùng `server_group=orders`, `cache_kind=resource_content`, `decision=allow/deny`, `hit=true/false` để tổng hợp. Trace/audit chi tiết theo ID opaque dùng **kênh riêng có quyền**, không dùng metric labels.

### Công thức cơ bản

```text
Hit ratio = fresh authorized cache hits / eligible cache lookups

Miss ratio = cache misses / eligible cache lookups

Saved backend calls ≈ eligible cache hits that would have made
                      a real MCP read without the cache

Stale serve ratio = stale content serves / total content serves

Invalidation lag = time entry becomes invalid
                   - time source change was committed
```

**Điều quan trọng:** một hit đã bị từ chối quyền **không được tính là successful authorized cache hit**. Nếu cache key sai gây rò nội dung, hit ratio cao chỉ làm sự cố nghiêm trọng hơn.

## 24. Đo p95/p99 latency và xác định hiệu quả thật

Đừng chỉ lấy **average response time**. Khi catalogue refresh hàng loạt hoặc Server chậm, p95/p99 mới thể hiện đuôi độ trễ quan trọng.

Một pipeline:

```text
User -> ChatClient
     -> MCP tool catalog lookup
     -> model tool call
     -> resources/read as context
     -> final response
```

Cần đo riêng:

1. `tools/list` latency khi cache miss.
2. Time to construct/filter ToolCallbacks theo quyền.
3. `resources/list`/`resources/read` latency.
4. Content parsing/serialization và tokenization trước model.
5. Số JSON-RPC requests thực tới Server mỗi chat turn.
6. Request-level end-to-end latency của `ChatClient`.
7. Tần suất refresh/reconnect/failed invalidation.
8. CPU/memory GC/connection pool trong peak load.

### Mẫu bảng baseline/after

| Chỉ số | Không cache | Có cache | Diễn giải |
| --- | --- | --- | --- |
| Calls `tools/list`/1000 turns | Đo thực tế | Đo thực tế | Không bịa giá trị |
| Calls `resources/read`/1000 turns | Đo thực tế | Đo thực tế | Cần phân biệt public và tenant-specific |
| p95 catalogue latency | Đo thực tế | Đo thực tế | Cache hit thấp không đủ nếu misses rất chậm |
| p95 total ChatClient latency | Đo thực tế | Đo thực tế | Có thể model inference chi phối |
| Stale content incidents | 0 mong muốn | 0 yêu cầu | Không đánh đổi độ đúng |
| Cross-tenant leaks | 0 | **0 bắt buộc** | Guardrail không thương lượng |
| Unauthorized side effects | 0 | **0 bắt buộc** | Cache tuyệt đối không cấp quyền |
| Memory footprint | Đo thực tế | Đo thực tế | Đặt budget/eviction |
| Catalogue refresh errors | Đo thực tế | Đo thực tế | Check retry/backoff |

**Không tuyên bố cache “nhanh hơn 10 lần” từ một ví dụ tưởng tượng.** Hãy benchmark cùng dữ liệu, cùng concurrency và cùng mô hình load; số đo cần có baseline, sample size, environment và confidence/variance phù hợp.

### Observability không thay audit

Trace có thể bị sampling; audit cho phép xác minh ai đã truy cập dữ liệu nào và quyết định quyền là gì. Log cache hit không đủ để kết luận authorization hợp lệ nếu không có audit/policy decision tương ứng.

## 25. Ma trận kiểm thử đúng chức năng, độ mới và bảo mật

Bộ test phải có hai tầng: **unit tests cho key/policy/TTL** và **integration tests qua MCP Client/Server thật**. Một test chỉ gọi Map trong JVM không chứng minh notifications hoặc Server ACL hoạt động.

### Nhóm cache key, partition và quyền

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `KEY-01` | Cùng Server/subject/tenant/quyền/revision | Cache hit đúng |
| `KEY-02` | Cùng URI nhưng hai tenants khác nhau | Không chia sẻ content |
| `KEY-03` | Cùng tenant nhưng hai subjects có ACL khác nhau | Không lộ content riêng |
| `KEY-04` | Scope/quyền đã xác minh thay đổi | Không dùng entry của permission stamp cũ |
| `KEY-05` | Policy revision tăng | Invalidate hoặc chọn key version mới |
| `KEY-06` | Hai Servers có tool `search` cùng tên | Cache riêng theo Server registry ID |
| `KEY-07` | Cùng Server nhưng transport/protocol khác | Không reuse snapshot không tương thích |
| `KEY-08` | Cùng URI nhưng representation/MIME khác | Không trả sai định dạng |
| `KEY-09` | User tự gửi `tenantId`/`isAdmin` trong arguments | Không ảnh hưởng trusted cache partition |
| `KEY-10` | Raw JWT/refresh token được truyền vào request | Không xuất hiện trong key/log/metric |
| `KEY-11` | Server thay đổi identity/endpoint | Không reuse cache của Server cũ |
| `KEY-12` | Cache key có giá trị null/blank không hợp lệ | Fail safe, không dùng shared default partition |

### Nhóm lifecycle, cập nhật và version

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `INV-01` | Cache TTL còn hạn | Có thể hit trong cùng security partition |
| `INV-02` | TTL hết hạn | Re-fetch và verify current auth |
| `INV-03` | Tool catalogue đổi, có `tools.listChanged` | Invalidate và refresh callbacks |
| `INV-04` | Resource catalogue đổi, có `resources.listChanged` | Refresh resource list đúng quyền |
| `INV-05` | Resource updated khi có subscription | Content URI liên quan invalidated |
| `INV-06` | Notification bị mất | TTL/reconnect backstop hoạt động |
| `INV-07` | Notification lặp | Không tạo reload storm |
| `INV-08` | Notification đến trễ sau refresh mới | Không ghi đè generation mới |
| `INV-09` | Server restart/reconnect | Reinitialize, không dùng capability snapshot cũ |
| `INV-10` | Protocol version thay đổi | Không dùng metadata/serialization cũ |
| `INV-11` | User logout/session switch | Clear/quarantine previous subject partition |
| `INV-12` | Token refresh đổi scopes | Permission stamp đổi, entry cũ không dùng |
| `INV-13` | ACL revoke trong TTL | Request mới bị DENY, không phục vụ stale |
| `INV-14` | Resource revision tăng | Nội dung mới được phục vụ |
| `INV-15` | Refresh đồng thời với invalidate | Không stale reinsert |
| `INV-16` | SDK không hỗ trợ notification dù Server quảng bá | Test ghi rõ gap, không giả callback |

### Nhóm MCP/ChatClient integration

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `MCP-01` | MCP Client initialize Server thật | Version/capabilities đúng |
| `MCP-02` | `tools/list` lần đầu | Metadata được cache đúng scope |
| `MCP-03` | `tools/list` lần hai với same scope | Giảm backend calls theo policy |
| `MCP-04` | Alice/Bob gọi `resources/read` cùng URI alpha | Bob bị từ chối, không nhận content Alice |
| `MCP-05` | Alice đọc resource updated version 8 | Không lấy bản cũ trái SLA |
| `MCP-06` | Model-visible tool catalogue thay đổi | ChatClient callback inventory refresh |
| `MCP-07` | Model gọi tool đã xóa khỏi Server | Server từ chối đúng, Host refresh catalog |
| `MCP-08` | Tool metadata được lọc theo user | Không dùng privileged callbacks cho user thường |
| `MCP-09` | Tool `create_support_ticket` | Không cache execution result như read-only resource |
| `MCP-10` | Tool error `isError=true` | Không cache thành success resource |
| `MCP-11` | STDIO Server process restart | Reconnect và invalidation đúng |
| `MCP-12` | HTTP Server stateful session đổi | Không reuse session-dependent cache sai |
| `MCP-13` | Resources lớn gồm nhiều content blocks | Không mất MIME/URI/encoding và vượt size budget |
| `MCP-14` | Prompt/resource được đưa vào ChatClient context | Role/trust boundary đúng, không lộ tenant khác |

### Nhóm hiệu năng và sự cố

| ID | Tình huống | Kết quả PASS |
| --- | --- | --- |
| `PERF-01` | Nhiều Clients cùng request cache key | Single-flight hoặc bounded load |
| `PERF-02` | Cache TTL cùng lúc hết hạn | Jitter/backoff tránh spike |
| `PERF-03` | Server unavailable khi refresh private resource | Không serve unauthorized stale content |
| `PERF-04` | Cache backend unavailable | Không bypass authorization |
| `PERF-05` | Cache memory chạm quota | Eviction ổn định, không OOM |
| `PERF-06` | Một tenant tạo nhiều keys | Per-tenant limit ngăn starvation |
| `PERF-07` | Slow loader timeout | Không giữ global lock hoặc tạo retry storm |
| `PERF-08` | Cache invalidation bus mất kết nối | Có TTL/reconnect và alert |
| `PERF-09` | p95/p99 latency before/after | Có baseline và kết quả tái lập |
| `PERF-10` | Cache hit ratio báo cáo | Chỉ tính eligible authorized hits |
| `PERF-11` | Metrics labels | Không có token/subject URI nhạy cảm |
| `PERF-12` | Wrong-audience token request | HTTP auth từ chối; không dùng content Host cache để bypass |
| `PERF-13` | HTTP cache gateway bật sai | Test phát hiện cross-user response |
| `PERF-14` | Kết quả resource stale sau mất notification | Freshness budget được bảo đảm |
| `PERF-15` | Cache poisoning bằng URI/tool alias | Canonicalization/partition chặn |
| `PERF-16` | Parallel requests khác principal | Không lẫn authorization context |

**Bất biến kiểm thử:**

```text
NO AUTHORIZATION => NO PRIVATE RESOURCE CONTENT.
CACHE HIT => SAME TRUSTED SECURITY PARTITION + FRESHNESS POLICY.
EXPIRED OR REVOKED RIGHT => NO SENSITIVE STALE SERVE.
TOOLS/LIST CACHE != TOOLS/CALL AUTHORIZATION.
RESOURCES/LIST CACHE != RESOURCES/READ AUTHORIZATION.
SAME URI FROM DIFFERENT TENANTS != SAME CACHE ENTRY.
NOTIFICATION LOSS => TTL/RECONNECT BACKSTOP.
CACHE MISSES/FAILURES DO NOT GRANT PRIVILEGES.
NO RAW ACCESS TOKEN/PII IN CACHE KEYS OR METRIC LABELS.
MCP TOOL WRITE EXECUTION IS NOT A READ CACHE OPERATION.
```

## 26. Kế hoạch thực hành tối ưu từng bước

### Bước 1 — Chốt môi trường và capability

Ghi Spring Boot, Spring AI BOM/Starter, MCP Java SDK, transport (STDIO/Streamable HTTP), negotiated `protocolVersion` và Server capabilities `tools/resources/prompts`. Xác định `listChanged`, `resources.subscribe`, notifications và adapter callback được **phiên bản thực tế** hỗ trợ tới đâu.

### Bước 2 — Cố định fixture và quyền

Tạo tenants alpha/beta, principal Alice/Bob/operator, service principal, tool catalog và resources giả lập. Dùng scope/tenant/policy từ authentication fixture đáng tin cậy. Tạo cả tài liệu public, tenant-specific và subject-specific để nhìn thấy nguy cơ cache trộn dữ liệu.

### Bước 3 — Đo baseline không cache

Chạy `ChatClient` hoặc MCP Client trực tiếp với số users, QPS và tỷ lệ danh mục/resource reads cố định. Ghi số `tools/list`/`resources/list`/`resources/read` tới Server, p95/p99 latency, CPU/memory và số lần bị deny. Không dựa vào cảm giác “mượt hơn”.

### Bước 4 — Thiết kế policy cho từng loại dữ liệu

Với mỗi cacheable operation, ghi: chủ sở hữu, phân loại độ nhạy, security partition, TTL, max stale, size limit, events invalidation, fallback khi Server unavailable và kế hoạch chứng minh không lộ dữ liệu.

### Bước 5 — Thêm cache key có scope

Dùng canonical Server identity, principal/tenant, permission stamp/policy revision, version và URI/representation. Không dùng raw token hoặc tool arguments chưa xác minh. Tắt Host cache với nội dung nhạy cảm nếu không đủ cơ chế kiểm quyền mỗi lần.

### Bước 6 — Cài invalidation và TTL backstop

Bắt `listChanged` và `resources/updated` đúng capability/SDK nếu có; khi catalogue đổi, cập nhật cả model-visible ToolCallback inventory. Dùng TTL và reconnect refresh phòng trường hợp notifications mất. Bảo vệ generation để tránh stale reinsert.

### Bước 7 — Bổ sung concurrency control

Thêm single-flight theo scoped key, TTL jitter, load timeout/backoff, max-size/weighted eviction, per-tenant budget và request coalescing. Không gộp inflight loads giữa Alice và Bob trừ khi nội dung được chứng minh public và policy cho phép.

### Bước 8 — Test unit và integration

Chạy `ScopedResourceCacheTest` để kiểm cache key, authorization trước hit và invalidation. Sau đó khởi động MCP Server thật, dùng MCP Client thật, gây thay đổi catalogue/resource/quyền và quan sát response thực. Với Streamable HTTP, thêm auth, session và gateway tests; với STDIO, thêm restart/process lifecycle tests.

### Bước 9 — Benchmark và audit

So sánh latency/throughput, backend calls và memory trước/sau. Đồng thời kiểm **zero cross-tenant leak**, zero authorization bypass, correct freshness SLA, no token in logs. Nếu hit ratio tăng nhưng stale/leak xảy ra thì thay đổi **không đạt**.

### Bước 10 — Triển khai từng phần và rollback

Bật cache theo feature flag/canary, theo dõi invalidation lag và error. Nếu xuất hiện mismatch quyền hoặc stale content vượt budget, có thể tắt content cache và quay về MCP authoritative reads mà không cần tắt toàn bộ Server. Không chờ đến đợt release tiếp theo mới ngừng phục vụ dữ liệu sai quyền.

## 27. Phiếu nghiệm thu chính sách cache

```markdown
# Spring AI MCP Scoped Catalog & Resource Cache — Acceptance

Environment:
- Spring Boot version:
- Spring AI BOM / Starter:
- MCP Java SDK resolved version:
- MCP negotiated protocolVersion:
- MCP Servers and canonical connection IDs:
- Transport(s): STDIO / Streamable HTTP
- ChatClient/ToolCallbackProvider integration:
- Auth mode, tenant/subject/delegation model:

Cache policy:
| Data | Sensitivity | Key/partition | TTL | Max stale | Invalidation |
| --- | --- | --- | --- | --- | --- |
| tools/list | | | | | |
| resources/list | | | | | |
| prompts/list | | | | | |
| resources/read public | | | | | |
| resources/read tenant-specific | | | | | |
| resources/read subject-specific | | | | | |

Authorization:
- Trusted source of subject/tenant:
- Permission stamp and policy revision:
- ACL check per use:
- Role downgrade/revocation behavior:
- Logout/session switch:
- Cross-server isolation:
- Safe fallback on cache miss or dependency failure:

Notifications/lifecycle:
- tools.listChanged supported:
- resources.listChanged supported:
- resources.subscribe / updated supported:
- Listener wiring in actual SDK:
- Refresh of ChatClient ToolCallbacks:
- TTL backstop after missed notifications:
- Reconnect/server restart invalidation:
- Generation/single-flight implementation:

| Test group | Test IDs | PASS/FAIL/N/A/BLOCKED | Evidence |
| --- | --- | --- | --- |
| Cache keys and security | KEY-01..KEY-12 | | |
| Invalidation and freshness | INV-01..INV-16 | | |
| MCP/ChatClient integration | MCP-01..MCP-14 | | |
| Performance and failure | PERF-01..PERF-16 | | |

Performance:
| Metric | Baseline | With cache | Budget / interpretation |
| --- | --- | --- | --- |
| MCP catalog requests per 1000 turns | | | |
| MCP resource reads per 1000 turns | | | |
| p95 end-to-end latency | | | |
| p99 resource fetch latency | | | |
| Cache hit ratio (authorized) | | | |
| Invalidation lag | | | |
| Stale content serves | | | |
| Cache memory / evictions | | | |

Security evidence:
- No cross-tenant cached resource exposure:
- No role downgrade or revoked permission bypass:
- Server ACL enforced on tools/call and resources/read:
- No raw JWT/access token/PII in keys, logs or metrics:
- HTTP gateway does not cache authenticated responses:
- No stale callback schema after catalog update:

Decision: COMPLETED / NEEDS_WORK
Open gaps / unsupported SDK features:
Rollback or disable-cache plan:
```

**Definition of Done:** cache giảm tải/cải thiện latency **dựa trên đo lường thực** mà vẫn giữ đúng quyền trong mọi cache hit; catalogue và resource content có key/TTL/invalidation theo contract, reconnect/capability change không làm stale sai, Server luôn bảo vệ `tools/call` và `resources/read`, Host không đẩy dữ liệu trái quyền vào `ChatClient`, và có bằng chứng unit + integration + load tests.

## 28. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cache `resources/read` theo `uri` duy nhất | Lộ content cross-tenant | Trusted partition + ACL trước mỗi read |
| Cache `tools/list` toàn cục khi Server trả catalogue theo role | User thường thấy tool quyền cao | Theo principal/scopes/policy |
| Cache permission `ALLOW` lâu bằng TTL của tài liệu | Quyền thu hồi vẫn dùng được | Reauthorize/permission epoch |
| Dùng JWT `exp` như thời điểm sớm nhất quyền bị thay | Bỏ qua revocation/policy changes | Policy revision và kiểm quyền hiện tại |
| Để model truyền `tenantId` làm cache key | Model tự chọn tenant khác | Identity đã xác thực |
| Chỉ xóa `tools/list` cache, không cập nhật ToolCallbacks | Model tiếp tục gọi schema cũ | Refresh provider/ChatClient inventory |
| Chỉ dựa vào `listChanged` | Mất event gây stale vô hạn | TTL/reconnect backstop |
| Coi `resources/updated` luôn được phát | Nhiều Server không subscribe/advertise | Check capabilities; TTL |
| Tự gửi `If-None-Match` cho JSON-RPC `resources/read` | Sai HTTP/MCP contract | Application revision hoặc endpoint HTTP riêng |
| Dùng stale-while-revalidate cho private content | Có thể phục vụ dữ liệu đã bị thu hồi | No stale private content |
| Cache error 401/403 chung | Quyền vừa cấp vẫn bị chặn | Không shared-cache auth errors |
| Dùng raw JWT làm cache key | Rò token/high cardinality | Opaque trusted partition |
| Hash ID dễ đoán rồi tuyên bố vô danh | Có thể dò ngược | Tokenization/opaque reference phù hợp |
| Dùng HTTP CDN cache chung `POST /mcp` | Chia sẻ response mang bearer auth | No-store và scoped app cache |
| Single-flight chung key giữa các users khác quyền | Dùng response user A cho B | Partition trước coalescing |
| Invalidation đến giữa loader và put không xử lý | Stale reinsert | Generation/CAS/version compare |
| Không max-size/TTL/eviction | Heap/cache backend quá tải | Bounded cache và quota |
| Quá nhiều layers cache không có owner | Invalidation khó truy vết | Chọn owner/chính sách rõ |
| Dựa vào cache hit ratio để báo thành công | Có thể hit nhiều nhưng sai quyền | Latency + freshness + security |
| Đưa user ID/order ID/URI vào metric labels | Cardinality và privacy risk | Low-cardinality labels |
| Chỉ unit test cache Map | Không kiểm MCP/authorization thật | MCP Client/Server integration |
| Cache tool write result như data read | Gây bỏ qua giao dịch/idempotency | Tool execution riêng |
| Dùng `Mcp-Session-Id` thay token/tenant | Session hijack hoặc sai quyền | Authenticate mỗi HTTP request |
| Bỏ qua Server identity trong key | Tool/resource trùng tên giữa Servers | Canonical server connection ID |

## 29. Câu hỏi tự kiểm tra

1. Cache catalogue `tools/list` khác cache nội dung `resources/read` ở key và invalidation thế nào?
2. Vì sao `resources/list` metadata đôi khi cũng là dữ liệu nhạy cảm?
3. Vì sao cùng URI và cùng `orders:read` vẫn chưa chắc được dùng chung cache giữa hai người?
4. Tại sao token còn `exp` tương lai không chứng minh quyền vẫn còn?
5. `Mcp-Session-Id` có thể thay access token hoặc policy revision trong cache key không?
6. Cần ghi những trường nào để phân biệt hai MCP Servers có tool `search` trùng tên?
7. Một `tools.listChanged` notification nên làm gì với `ToolCallbackProvider`/`ChatClient`?
8. Nếu Server không hỗ trợ `resources.subscribe`, làm thế nào để giới hạn nội dung stale?
9. Tại sao không nên gửi HTTP `If-None-Match` và chờ `304` cho mọi MCP `resources/read`?
10. Khi nào nên chọn Server-side cache thay vì Host-side cache?
11. Trong sơ đồ authorization-before-cache, điều gì phải xảy ra trước khi trả một fresh hit?
12. Vì sao cache một `ALLOW` decision vô hạn có thể gây privilege escalation?
13. Những resource nào có thể dùng stale-while-revalidate, resource nào không?
14. Khi user logout/chuyển tenant, cần xử lý cache partition thế nào?
15. Thundering herd là gì và tại sao single-flight phải scoped theo quyền?
16. Race stale reinsert sau notification có thể được ngăn bằng generation nào?
17. Vì sao TTL không đủ để bảo đảm revocation tức thời?
18. Một HTTP CDN cache JSON-RPC response từ bearer token gây nguy cơ gì?
19. Vì sao cached `create_support_ticket` result không tương đương idempotency?
20. Nếu cache hit ratio tăng nhưng p99 không giảm, cần đo thêm những thành phần nào?
21. Tại sao không được dùng subject/resource URI chứa PII làm nhãn metric?
22. Làm sao kiểm chứng `tools/list` snapshot đã refresh nhưng ChatClient callbacks chưa refresh?
23. Khi MCP Server reconnect với protocol version mới, cache cần làm gì?
24. Vì sao unit test phân vùng cache vẫn chưa chứng minh không lộ dữ liệu qua MCP Server thật?
25. Những bằng chứng nào phải có để bật cache cho resource tenant-specific trong production?

**Ghi nhớ:** Cache trong **Spring AI MCP** là một tối ưu **có điều kiện**, không phải quyền truy cập. Hãy tách cache **danh mục** khỏi cache **nội dung**, dùng key chứa **Server identity + protocol/capability + principal/tenant/quyền/policy revision + object/representation** theo loại dữ liệu, reauthorize tại điểm cần thiết và invalidation qua **notifications khi hỗ trợ, TTL và reconnect**. Với resource nhạy cảm, không dùng stale data nếu chưa thể xác minh quyền hiện tại. Đo p95/p99, backend calls, hit ratio, invalidation lag và đặc biệt giữ **zero cross-tenant leak/zero authorization bypass**; chỉ coi cache tối ưu thành công khi vừa nhanh hơn vừa không làm sai hợp đồng MCP và chính sách bảo mật.
