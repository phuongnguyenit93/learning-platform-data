# Áp dụng circuit breaker, bulkhead và giới hạn đồng thời

## Mục tiêu và bối cảnh

Trong **Spring AI MCP** (`SPRING_AI_MCP`), một ứng dụng dùng `ChatClient` có thể cho mô hình gọi tools trên MCP Servers, đọc resources hoặc lấy prompts qua cùng một giao thức. Tuy nhiên, một lời gọi tool phải đi qua nhiều tầng: model chọn tool, Spring AI tool callback chuyển lời gọi tới MCP Client, transport STDIO/Streamable HTTP giao tiếp với server, rồi handler thực thi logic nghiệp vụ và trả kết quả. **Chỉ cần một tầng chậm hoặc lỗi liên tục**, toàn bộ luồng hội thoại có thể bị kéo dài, tràn hàng đợi, cạn thread/connection và gây hiệu ứng dây chuyền sang những tools vốn vẫn hoạt động bình thường.

Trong chương **Xử lý lỗi và tăng độ tin cậy khi gọi công cụ**, bài này tập trung vào ba cơ chế phối hợp:

- **Circuit breaker (bộ ngắt mạch):** ngừng gửi lời gọi mới tới một downstream đang có tỷ lệ lỗi hoặc độ trễ bất thường; kiểm tra khả năng hồi phục bằng một số lời gọi giới hạn.
- **Bulkhead (vách ngăn tài nguyên):** ngăn một server/tool chậm chiếm hết thread, kết nối, slot xử lý hoặc hàng đợi của các server/tool khác.
- **Concurrency limit (giới hạn đồng thời):** ấn định số request/tool calls đang xử lý cùng lúc; phối hợp với timeout, deadline, rate limit và chính sách admission.

**Bài toán ví dụ:** Trợ lý CSKH kết nối hai MCP Servers: `catalog-mcp` để tra cứu sản phẩm và `orders-mcp` để đọc đơn hàng hoặc tạo yêu cầu trả hàng. Khi `orders-mcp` chậm 20 giây, 50 người dùng cùng hỏi trạng thái đơn có thể làm nghẽn toàn bộ ứng dụng. Mục tiêu là giới hạn `orders-mcp` chỉ có tối đa 8 calls đồng thời, nhanh chóng từ chối phần vượt tải, mở circuit khi server lỗi kéo dài và **không ảnh hưởng** luồng tìm sản phẩm ở `catalog-mcp`.

Sau bài này, bạn có thể:

1. Phân loại lỗi MCP **transport, JSON-RPC, tool-level, authorization và nghiệp vụ** trước khi chọn chính sách resilience.
2. Mô tả chính xác trạng thái `CLOSED`, `OPEN`, `HALF_OPEN` của circuit breaker.
3. Áp dụng **semaphore bulkhead**, nhận diện khi nào nên dùng thread-pool bulkhead và đặt hạn mức theo connection/tool.
4. Thiết kế **deadline, timeout, concurrency budget, queue/backpressure và retry** để không khuếch đại tải.
5. Xây một adapter Spring AI MCP Client kết hợp **Resilience4j** và mapping lỗi an toàn.
6. Bảo vệ cả synchronous `McpSyncClient` lẫn asynchronous `McpAsyncClient`, hiểu rủi ro blocking trên WebFlux.
7. Không retry mù các tools có **side effects**; kiểm idempotency và trạng thái giao dịch.
8. Thiết kế degraded mode, fallback có nguồn, telemetry, stress/chaos tests và runbook vận hành.

> **Lưu ý phiên bản:** Cách Spring AI MCP starter tạo `McpSyncClient`/`McpAsyncClient`, cách tạo `ToolCallbackProvider`, kiểu exception MCP Java SDK và tích hợp Resilience4j có thể khác giữa các bản. Những ví dụ dùng API Resilience4j phổ biến và lớp gateway **do ứng dụng tự định nghĩa**; không khẳng định Spring AI tự kích hoạt circuit breaker/bulkhead chỉ vì dependency hoặc YAML tồn tại. Các con số về thời hạn/ngưỡng là **ví dụ kỹ thuật để thực hành**, phải hiệu chỉnh bằng SLO và số đo hệ thống thật.

## 1. Resilience nằm ở đâu trong một lời gọi MCP?

~~~mermaid
flowchart LR
    User["Người dùng"] --> Chat["ChatClient / Model"]
    Chat --> Callback["ToolCallback"]
    Callback --> Authorize["Policy / authorization"]
    Authorize --> Admission["Concurrency limit / bulkhead"]
    Admission --> Breaker["Circuit breaker"]
    Breaker --> Timeout["Deadline / timeout"]
    Timeout --> McpClient["McpSyncClient / McpAsyncClient"]
    McpClient --> Transport["STDIO / Streamable HTTP"]
    Transport --> Server["MCP Server handler"]
    Server --> Backend["DB / external APIs"]
~~~

Đây là **kiến trúc ứng dụng gợi ý**, không phải thứ tự decorator bắt buộc của một thư viện. Điều quan trọng là các guard được đặt **trước khi tiêu tốn downstream resources**, còn server vẫn kiểm authorization và nghiệp vụ độc lập.

### 1.1. Hai nơi nên có kiểm soát

**Ở phía MCP Client / ứng dụng Spring AI:**

- Chọn đúng connection/server và xác minh tool được phép.
- Giới hạn số calls được khởi tạo bởi một user/session/model request.
- Dùng bulkhead/circuit breaker riêng cho các nhóm phụ thuộc.
- Đặt timeout/deadline, phân loại lỗi và quyết định degraded mode.
- Không để model tự tăng số lần tool calls vô hạn.

**Ở MCP Server:**

- Kiểm quyền mỗi `tools/call`, không tin model arguments.
- Đặt giới hạn số requests trong tiến trình, DB pool và downstream APIs.
- Bảo vệ stateful tools bằng transaction/idempotency.
- Bounded queue, file/process/network quotas tùy loại tool.
- Trả lỗi rõ khi bận, không giữ vô hạn tasks sau khi client timeout.

Chỉ đặt breaker ở client mà không giới hạn backend có thể khiến server quá tải bởi **các clients khác**. Chỉ đặt giới hạn ở server mà client vẫn tạo hàng nghìn concurrent requests có thể khiến ứng dụng AI cạn thread hoặc backlog.

### 1.2. Khác nhau giữa concurrency limit và rate limit

| Kiểm soát | Đo gì? | Ví dụ |
| --- | --- | --- |
| **Concurrency limit** | Số calls đang chạy **cùng lúc** | Tối đa 8 MCP calls tới `orders-mcp` |
| **Rate limiter** | Số calls được chấp nhận trong **một khoảng thời gian** | Tối đa 60 tool calls/phút/actor |
| **Circuit breaker** | Trạng thái sức khỏe downstream dựa trên tỷ lệ lỗi/chậm | Tạm dừng calls khi lỗi trên 50% |
| **Timeout** | Thời gian chờ một operation | Không đợi `resources/read` quá 3 giây |
| **Retry** | Có thử lại khi lỗi tạm thời? | Tối đa 1 retry với read-only tool |
| **Bulkhead** | Cô lập tài nguyên của nhóm operations | `orders-mcp` bận không làm `catalog-mcp` nghẽn |

Rate limit **không tự giới hạn concurrency**: nếu mỗi request kéo dài 20 giây, chỉ 10 requests/giây đã có thể tạo khoảng 200 lời gọi đang chạy. Ngược lại, concurrency cap 8 **không ngăn một actor gửi liên tục hàng nghìn requests ngắn**; đó là bài toán rate limit/quota.

## 2. Trước khi bật breaker, phải phân loại lỗi

MCP dùng JSON-RPC, nhưng **lỗi giao thức khác lỗi của tool**. Không thể đếm mọi `isError: true` hoặc HTTP 403 như “MCP Server đang chết” rồi mở breaker.

| Nhóm | Dấu hiệu | Có nên tính vào circuit breaker hạ tầng? |
| --- | --- | --- |
| **Transport failure** | EOF, connection reset, HTTP 502/503, server process chết | **Thường có**, khi phản ánh downstream không khả dụng |
| **Timeout/downstream quá chậm** | Quá deadline, connection/read timeout | **Thường có**, tùy chính sách slow-call |
| **JSON-RPC protocol/compatibility** | Version/method mismatch, malformed response | Có thể tính **lỗi contract** và alert; không tự retry vô hạn |
| **Unknown tool/schema mismatch** | `tools/call` gọi tên không tồn tại, arguments không hợp lệ | **Thường không** phải dấu hiệu server quá tải |
| **Authentication/authorization** | HTTP 401/403, tool không được phép | **Không**; sửa token, scope hoặc policy |
| **Business rule denied** | Không thể hoàn tiền, đơn không đủ điều kiện | **Không** |
| **Tool result báo lỗi** | `CallToolResult.isError == true` | **Phải phân loại**; không mặc định mọi tool error đều là infra |
| **Local client bug** | Null pointer trong adapter, mapping sai | **Không**; cần sửa code và alert |
| **Overload do chính bulkhead** | `BulkheadFullException` | **Không** nên làm breaker cho server mở sai |
| **Breaker đã OPEN** | `CallNotPermittedException` | **Không** tính là một downstream failure mới |

### 2.1. MCP tool-level error khác JSON-RPC error

Ví dụ tool chạy được nhưng nghiệp vụ từ chối:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn hàng không đủ điều kiện trả hàng."
      }
    ],
    "isError": true
  }
}
~~~

Đây **không nhất thiết** là transport failure. Một breaker đếm lỗi này như hạ tầng có thể tự mở đúng lúc server đang khỏe và đang từ chối các yêu cầu trái quy tắc.

Ngược lại, request có thể thất bại trước khi có `CallToolResult` do MCP Server không mở được STDIO process hoặc kết nối HTTP không thành công.

### 2.2. Định nghĩa error taxonomy trong ứng dụng

~~~text
INFRA_UNAVAILABLE:
  connection refused, EOF, 502/503, process died

INFRA_TIMEOUT:
  deadline exceeded while waiting for MCP

PROTOCOL_CONTRACT:
  unsupported method/version, invalid transport framing

TOOL_BUSINESS_ERROR:
  isError=true with business validation/denial category

UNAUTHENTICATED / FORBIDDEN:
  invalid credentials, missing scope, tenant access denied

LOCAL_OVERLOAD:
  bulkhead rejected, local queue full

LOCAL_CIRCUIT_OPEN:
  call rejected before downstream execution
~~~

Danh sách này là **taxonomy nội bộ gợi ý**, không phải bộ mã lỗi chuẩn MCP. Tầng adapter MCP Java SDK nên chuyển exceptions/response thực thành các nhóm nhất quán. Bên trong `ToolCallback`/`ChatClient`, trả thông điệp an toàn cho người dùng/model; không tiết lộ token, stack trace hay thông tin nội bộ của server.

## 3. Circuit breaker: trạng thái và quyết định nhận call

Circuit breaker được dùng khi một downstream **liên tục thất bại hoặc quá chậm**, để tránh tiếp tục đẩy tải vào phần đang không khỏe.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure/slow-call threshold reached
    OPEN --> HALF_OPEN: wait interval elapsed + probe allowed
    HALF_OPEN --> CLOSED: probe calls pass configured criteria
    HALF_OPEN --> OPEN: probe calls fail configured criteria
~~~

| Trạng thái | Hành vi | Điểm cần nhớ |
| --- | --- | --- |
| **CLOSED** | Cho phép các calls; theo dõi thất bại/độ trễ | Không có nghĩa server chắc chắn khỏe |
| **OPEN** | Từ chối calls nhanh, không đến downstream | Người dùng nhận degraded mode nhanh hơn timeout dài |
| **HALF_OPEN** | Cho phép **một số nhỏ** calls thử phục hồi | Không mở toàn bộ traffic cùng lúc |

Một số thư viện có trạng thái đặc biệt như `DISABLED`, `FORCED_OPEN`, `METRICS_ONLY`. Đây là **tính năng của implementation**, không phải trạng thái giao thức MCP.

### 3.1. Ngưỡng minh họa

~~~text
slidingWindowSize = 20 calls
minimumNumberOfCalls = 10
failureRateThreshold = 50%
slowCallDurationThreshold = 4 seconds
slowCallRateThreshold = 75%
waitDurationInOpenState = 30 seconds
permittedCallsInHalfOpenState = 2
~~~

Đây **không phải** cấu hình mặc định Spring AI hoặc khuyến nghị dùng nguyên xi trên production. Ví dụ, trong cửa sổ đã đủ 10 calls, nếu 6 calls bị tính là failure (60%) thì breaker có thể chuyển sang OPEN; nếu 8/10 calls vượt ngưỡng slow-call (80%) cũng có thể mở. Những điều kiện này chỉ áp dụng theo cách implementation tính cửa sổ, loại failure và slow calls.

### 3.2. Lưu ý về lưu lượng thấp

Nếu một tool chỉ được gọi một lần mỗi giờ, cấu hình `minimumNumberOfCalls=20` có thể khiến breaker **gần như không bao giờ mở**. Nếu đặt ngưỡng quá thấp, chỉ một lỗi DNS thoáng qua đã làm cắt toàn bộ traffic. Nên chọn sliding window **theo số calls hoặc theo thời gian** dựa trên lưu lượng thực tế.

### 3.3. Breaker không thay timeout và bulkhead

Breaker phát hiện sự cố dựa trên dữ liệu đã ghi nhận. Trước khi đủ bằng chứng, nhiều requests vẫn có thể đang treo. Vì vậy:

- **Timeout/deadline** giới hạn thời gian chờ.
- **Bulkhead** giới hạn số calls đồng thời.
- **Circuit breaker** ngăn thêm lưu lượng sau khi phát hiện lỗi.
- **Rate limiter** kiểm tốc độ calls được nhận.

Ba cơ chế đầu thường được dùng **cùng nhau**, không chọn một để thay thế tất cả.

### 3.4. Probe HALF_OPEN phải an toàn

Khi breaker cho phép một số calls thử lại, **không chủ động tạo một giao dịch tài chính hoặc xóa dữ liệu chỉ để thăm dò server**. Chọn endpoint kiểm tra nhẹ, read-only nếu có và nếu nó thực sự phản ánh trạng thái dependency. Nếu tool ghi là lời gọi nghiệp vụ đầu tiên sau khi phục hồi, nó vẫn phải chịu authorization, confirmation, idempotency, timeout và chính sách side effect như bình thường.

## 4. Bulkhead: cô lập kết nối chậm khỏi phần còn lại

Bulkhead xuất phát từ ý tưởng chia vách ngăn để một khoang bị sự cố không làm tràn cả con tàu. Trong ứng dụng MCP, mỗi nhóm phụ thuộc có thể được cấp **một ngân sách tài nguyên riêng**.

~~~text
                       SPRING AI APPLICATION
     +------------------------------------------------+
     | Catalog MCP         Orders MCP       Billing MCP|
     | bulkhead=12         bulkhead=8       bulkhead=3 |
     | fast read           DB-backed        high risk  |
     +------------------------------------------------+
         |                    |                  |
     catalog-mcp          orders-mcp        billing-mcp
~~~

Khi `orders-mcp` chậm, **tối đa 8** calls được phép hoạt động trong bulkhead tương ứng; lời gọi thứ 9 có thể bị từ chối tức thì hoặc chờ trong thời gian có giới hạn. Phần còn lại của ứng dụng vẫn còn capacity cho catalog/billing.

### 4.1. Semaphore bulkhead

**Semaphore bulkhead** giới hạn số lời gọi đồng thời mà không tự sinh thêm executor cho từng request. Nó phù hợp khi ứng dụng đã có thread management phù hợp, nhất là với một số synchronous gateways.

Tham số chính:

- `maxConcurrentCalls`: số permits tối đa.
- `maxWaitDuration`: chờ permit bao lâu trước khi từ chối.
- Tên bulkhead: nên gắn với **connection/dependency group**, không tạo mới cho mỗi call.

Nếu đặt `maxWaitDuration=0`, khi full sẽ **fail fast**. Nếu cho phép chờ, phải đảm bảo thời gian chờ cũng được tính vào **end-to-end deadline**. Không để 100 callers xếp hàng vô hạn chờ 8 permits.

### 4.2. Thread-pool bulkhead

**Thread-pool bulkhead** cung cấp executor/queue riêng để cô lập các **blocking operations**. Khi dùng:

- Đặt số threads và queue capacity hữu hạn.
- Bảo đảm tasks bị timeout/hủy được dọn đúng mức mà API có thể thực hiện.
- Không coi một future bị cancel là downstream side effect đã bị rollback.
- Chọn executor không xung đột với Reactor event loop.

Với `McpAsyncClient` đã non-blocking và dùng Reactor, **không mặc định phải tạo thread pool** cho từng MCP connection; hãy dùng reactive bulkhead/backpressure thích hợp trước, trừ khi có một đoạn blocking thực sự cần tách.

### 4.3. Một bulkhead cho toàn bộ server hay mỗi tool?

| Cấp giới hạn | Bảo vệ điều gì? | Rủi ro nếu chỉ dùng cấp này |
| --- | --- | --- |
| **Toàn ứng dụng** | Tổng thread/memory/admission | Một server chậm vẫn có thể chiếm toàn bộ slots |
| **Mỗi MCP connection** | Cô lập servers | Một tool rất nặng có thể chiếm hết server quota |
| **Mỗi tool loại nặng** | Ngăn report/export chiếm tài nguyên của reads | Nhiều tools vẫn cộng lại vượt năng lực server |
| **Mỗi actor/tenant** | Công bằng, tránh một actor chiếm nhiều slots | Tổng số actors vẫn có thể gây quá tải |
| **Mỗi model request** | Tránh model fan-out không kiểm soát | Tổng requests vẫn có thể vượt quota chung |

Thiết kế thực tế thường kết hợp **global cap + per-connection cap + per-expensive-tool cap + actor quota**. Thứ tự acquire, thời hạn giữ permits và release khi cancel phải rõ để tránh deadlock hoặc leak permits.

## 5. Tính giới hạn đồng thời từ tải và thời gian xử lý

Một ước lượng hữu ích là **Little's Law** (khi giả định hệ thống ở trạng thái ổn định):

\[
L \approx \lambda W
\]

Trong đó `L` là số lời gọi đang hoạt động trung bình, `λ` là số lời gọi/giây và `W` là thời gian xử lý trung bình tính bằng giây.

Ví dụ `orders-mcp` nhận trung bình 4 calls/giây, mỗi call mất 2 giây thì có khoảng **8 calls đồng thời** trung bình. Khi thời gian xử lý tăng lên 10 giây mà arrival rate giữ nguyên, số calls đang hoạt động có thể tăng lên khoảng **40** nếu không hạn chế.

### 5.1. Fan-out từ model làm tải tăng nhanh

Một user request không nhất thiết tương đương một MCP call:

~~~text
10 người dùng đồng thời
  × 3 parallel tool calls / model turn
  × 2 model-tool rounds
  = tối đa 60 tool calls được tạo trong vòng xử lý
~~~

Đây là **phép tính số lời gọi**, không có nghĩa cả 60 calls luôn đồng thời. Nhưng nếu model/adapter cho phép chạy song song mỗi round, số request đang hoạt động vẫn có thể vượt dự toán đơn giản theo số người dùng.

### 5.2. Chọn cap có ý nghĩa

Giả sử backend có **DB connection pool 16**, một MCP call tiêu tốn một DB connection trong phần lớn thời gian. Không nên cấu hình `maxConcurrentCalls=100` chỉ vì Spring AI client có thể tạo 100 futures.

Một chính sách thử nghiệm:

~~~text
orders-mcp:
  maxConcurrentCalls = 8
  reservedCapacityForOtherTraffic = 8 DB connections
  maxWaitDuration = 0ms

export_report:
  maxConcurrentCalls = 2
  server-wide cap = 8

catalog-mcp:
  separate bulkhead = 12
~~~

Ngân sách này chỉ mang tính minh họa. **Độ rộng concurrency phù hợp phải dựa trên p95/p99 latency, CPU/DB saturation, arrival rate, backpressure và SLO thực tế**.

### 5.3. Không đồng nghĩa 8 MCP calls = 8 OS threads

Trong luồng async/non-blocking, một server có thể xử lý 8 calls trên số threads khác 8. **Concurrency** đo số operations đang active, còn thread count đo tài nguyên thực thi. Với blocking calls, mỗi operation đang chờ I/O thường giữ một thread. Thiết kế phải phù hợp execution model.

### 5.4. Queue length là một phần latency

Nếu chờ permit 5 giây rồi gửi một tool call có timeout 10 giây, user đã chờ **tới 15 giây** chưa tính model generation. Vì thế deadline cần bao gồm **admission wait + downstream call + retry + serialization**. Hệ thống nên ưu tiên chặn sớm thay vì để người dùng chờ hàng đợi vô hạn.

## 6. Chọn khóa guard: connection, tool và actor

Một hệ thống Spring AI có nhiều MCP Servers cần định danh dependency đáng tin:

~~~text
Connection: catalog
  serverInfo.name = catalog-service
  tools: search, get_product

Connection: orders
  serverInfo.name = orders-service
  tools: get_order_status, create_return_request, export_report
~~~

**Connection name** do client/config quản lý; **serverInfo.name** là nhãn server tự công bố; **tool name** là tên trong `tools/list`. Không dùng mỗi chuỗi `search` hoặc `serverInfo.name` làm khóa guard bảo mật.

### 6.1. Chính sách đặt tên minh họa

~~~text
Circuit breaker key:
  mcp:orders:remote-dependency

Server bulkhead key:
  mcp:orders:all-tools

Expensive-tool bulkhead key:
  mcp:orders:export_report

Tenant/actor admission key:
  authenticatedTenantId + actorId + connectionId
~~~

Đây là **khóa ứng dụng tự quản lý**, không phải metadata MCP wire protocol. Nếu connection trỏ tới **endpoint mới**, cần reset/re-evaluate status và catalog/version; không để breaker state của server cũ tự động trở thành bằng chứng server mới đang lỗi hoặc khỏe.

### 6.2. Chọn cùng hay khác circuit breaker cho các tools?

- Nếu nhiều tools dùng cùng tiến trình, transport hoặc backend và có **failure mode chung**, một breaker theo connection có thể hợp lý.
- Nếu tool `export_report` phụ thuộc engine riêng hay nặng hơn hẳn `get_order_status`, breaker theo operation/backend có thể tránh ảnh hưởng lời gọi đọc.
- Không chia một breaker giữa **sandbox** và **production**, hoặc giữa hai server có cùng `serverInfo.name` nhưng khác endpoint.
- Với read/write tools chung server, chính sách fallback/retry khác nhau; **có thể cần guards khác** dù cùng connection.

Không tạo mới breaker và bulkhead **mỗi lần gọi tool**: cửa sổ thống kê sẽ luôn rỗng, concurrency permits không giới hạn trên các instances riêng. Dùng **shared, bounded registries** theo nhóm dependency đã biết.

### 6.3. Tránh registry bùng nổ

Không dùng `orderId`, email, requestId hoặc tenant tùy ý làm **tên circuit breaker instance mới** nếu lưu lượng cao. Điều đó tạo vô hạn objects/metrics tags và memory leak. Actor/tenant quotas có thể đặt ở **rate limiter/admission registry có TTL/quota capacity**, còn breaker thường nên theo tập dependencies nhỏ, ổn định.

## 7. Kết nối và dependency Spring Boot

Ví dụ Maven với Spring AI BOM và Resilience4j versions được quản lý **phù hợp dự án**:

~~~xml
<!-- Spring AI MCP Client starter; cần BOM Spring AI tương thích -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>

<!-- Resilience4j APIs cho circuit breaker và semaphore bulkhead -->
<dependency>
  <groupId>io.github.resilience4j</groupId>
  <artifactId>resilience4j-circuitbreaker</artifactId>
</dependency>
<dependency>
  <groupId>io.github.resilience4j</groupId>
  <artifactId>resilience4j-bulkhead</artifactId>
</dependency>
~~~

Nếu dùng Spring Boot auto-config của Resilience4j/Micrometer, cần **starter/dependencies phù hợp với Boot 3/Boot 4** và phiên bản thư viện. Một số cấu hình Resilience4j YAML chỉ được bind khi dùng starter thích hợp; chỉ thêm modules API nêu trên **không tự tạo Spring annotations/aspects hoặc tự gắn guards vào MCP calls**.

### 7.1. Cấu hình MCP connection

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 8s
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.test/mcp
            catalog:
              url: https://catalog-mcp.example.test/mcp
~~~

`example.test` chỉ là địa chỉ giả. `request-timeout` và nhóm `streamable-http` phụ thuộc bản Spring AI starter; xác minh thực tế giá trị timeout có áp dụng cho lời gọi đang dùng không. HTTP connection pooling, authentication và TLS vẫn cần cấu hình ở tầng transport.

### 7.2. Cấu hình policy tách khỏi transport

~~~yaml
app:
  mcp:
    resilience:
      orders:
        max-concurrent-calls: 8
        max-wait: 0ms
        slow-call-threshold: 4s
        window-size: 20
        min-calls: 10
        failure-rate-threshold: 50
        open-for: 30s
        half-open-probes: 2
      catalog:
        max-concurrent-calls: 12
        max-wait: 0ms
~~~

**`app.mcp.resilience.*` là property namespace tự định nghĩa**, không phải cấu hình mặc định của Spring AI hay Resilience4j. Dự án phải bind/validate và tạo guards từ nó. Không đưa YAML custom vào production rồi tuyên bố đã có bulkhead nếu chưa có code wiring.

## 8. Khởi tạo Resilience4j CircuitBreaker và Bulkhead

Ví dụ bean configuration cho **một** MCP dependency. Ngưỡng minh họa:

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersResilienceConfiguration {

    @Bean("ordersCircuitBreaker")
    CircuitBreaker ordersCircuitBreaker() {
        var config = CircuitBreakerConfig.custom()
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50.0f)
                .slowCallRateThreshold(75.0f)
                .slowCallDurationThreshold(Duration.ofSeconds(4))
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(2)
                .recordException(error ->
                        error instanceof RemoteMcpUnavailableException
                        || error instanceof RemoteMcpTimeoutException)
                .build();
        return CircuitBreaker.of("mcp:orders", config);
    }

    @Bean("ordersBulkhead")
    Bulkhead ordersBulkhead() {
        var config = BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build();
        return Bulkhead.of("mcp:orders", config);
    }
}
~~~

Ở ví dụ này `RemoteMcpUnavailableException` và `RemoteMcpTimeoutException` là **exception types do ứng dụng tự định nghĩa trong adapter**, không thuộc MCP Java SDK. Phải định nghĩa/map chúng từ lỗi thật ở version đang dùng. `recordException` chủ động không coi business errors hay local bulkhead rejections là lỗi sức khỏe downstream; hãy kiểm semantics cụ thể của version Resilience4j và test những exception subclasses cần ghi nhận.

**Đặt guard làm singleton/shared beans** để lưu window counters và permits trên tất cả lời gọi tới dependency. Đối với nhiều connections, dùng một factory/registry có giới hạn và khóa connection đáng tin.

### 8.1. Không đánh đồng Spring AI MCP starter với Resilience4j

Spring AI MCP Client quản lý kết nối MCP và có thể tích hợp tool callbacks. Resilience4j cung cấp guard cho callable/publisher của **ứng dụng**. Bạn phải **bọc đúng invocation boundary** — thường ở adapter/tool callback handler hoặc service gọi `McpSyncClient.callTool(...)`. Chỉ bọc một `ChatClient.prompt().call()` chung chung có thể khiến breaker trộn lẫn lỗi model provider với lỗi MCP Server, gây chẩn đoán sai.

### 8.2. Khi nào nên dùng annotation Resilience4j?

Một số starter Resilience4j cung cấp `@CircuitBreaker`, `@Bulkhead` và Spring aspects theo version. Điều đó thuận tiện nhưng cần kiểm:

- Method thực sự được gọi **qua Spring proxy**, không self-invocation.
- Cùng bean có thể bị MCP SDK annotation scanner gọi qua đường bypass proxy.
- Thứ tự các aspects và cách đếm exceptions đúng policy.
- Bulkhead instance không bị tạo lại theo từng method call.
- Reactive vs synchronous return type được xử lý đúng.

Với MCP handlers cần điều phối nhiều server/tool và làm rõ lỗi, **decorators hoặc explicit gateway thường dễ kiểm chứng hơn**. Không giả định annotation đã có hiệu lực chỉ vì code compile.

## 9. Java gateway: bảo vệ một MCP tool đồng bộ

Tạo một **application port** tách khỏi MCP SDK, để có thể kiểm soát error taxonomy và thay transport mà không sửa toàn bộ business service:

~~~java
enum ToolOutcomeCategory {
    SUCCESS, BUSINESS_ERROR, LOCAL_BUSY, UNAVAILABLE
}

record ToolOutcome(
        ToolOutcomeCategory category,
        String safeMessage) {

    static ToolOutcome ok(String message) {
        return new ToolOutcome(ToolOutcomeCategory.SUCCESS, message);
    }

    static ToolOutcome businessError(String message) {
        return new ToolOutcome(
                ToolOutcomeCategory.BUSINESS_ERROR, message);
    }

    static ToolOutcome busy(String message) {
        return new ToolOutcome(ToolOutcomeCategory.LOCAL_BUSY, message);
    }

    static ToolOutcome unavailable(String message) {
        return new ToolOutcome(ToolOutcomeCategory.UNAVAILABLE, message);
    }
}

interface OrdersMcpTransportPort {
    ToolOutcome readOrderStatus(String orderId);
}

class RemoteMcpUnavailableException
        extends RuntimeException {
    public RemoteMcpUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class RemoteMcpTimeoutException
        extends RuntimeException {
    public RemoteMcpTimeoutException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

`ToolOutcome` đại diện cho kết quả đã được chuyển sang domain contract. Các category `BUSINESS_ERROR`, `LOCAL_BUSY` và `UNAVAILABLE` **không được đánh đồng**; kết quả business error không ném exception hạ tầng. Phần transport adapter dùng `McpSyncClient` và phân biệt transport/timeout/protocol exception theo SDK. Các kiểu package-private trong snippet có thể đặt trong cùng một tệp Java minh họa, hoặc tách thành các tệp riêng trong dự án.

### 9.1. Phối hợp bulkhead ngoài, circuit breaker bên trong

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadFullException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import java.util.function.Supplier;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class GuardedOrdersToolService {

    private final OrdersMcpTransportPort transport;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;
    private final OrdersAccessPolicy policy;

    public GuardedOrdersToolService(
            OrdersMcpTransportPort transport,
            @Qualifier("ordersCircuitBreaker") CircuitBreaker breaker,
            @Qualifier("ordersBulkhead") Bulkhead bulkhead,
            OrdersAccessPolicy policy) {
        this.transport = transport;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
        this.policy = policy;
    }

    public ToolOutcome getOrderStatus(
            TrustedActor actor, String orderId) {

        // Quyền được xác minh trước khi tiêu tốn slot downstream.
        policy.requireCanReadOrder(actor, orderId);

        Supplier<ToolOutcome> guarded =
                Bulkhead.decorateSupplier(
                        bulkhead,
                        CircuitBreaker.decorateSupplier(
                                breaker,
                                () -> transport.readOrderStatus(orderId)));

        try {
            return guarded.get();
        } catch (BulkheadFullException overloaded) {
            return ToolOutcome.busy(
                    "Hệ thống tra cứu đơn đang bận; vui lòng thử lại.");
        } catch (CallNotPermittedException open) {
            return ToolOutcome.unavailable(
                    "Dịch vụ tra cứu đơn tạm không khả dụng.");
        }
    }
}
~~~

`TrustedActor` và `OrdersAccessPolicy` là **application types tự định nghĩa**, cần được triển khai bằng identity đã xác thực và business authorization. `policy.requireCanReadOrder` chỉ là một bước ở client; **MCP Server vẫn phải kiểm lại scope, actor/tenant/order** ở mỗi `tools/call`.

**Vì sao bulkhead nằm ngoài breaker trong ví dụ?** Khi hết permits, `BulkheadFullException` phát sinh **bên ngoài** circuit breaker supplier, nên lỗi quá tải **tại client** không bị ghi nhầm là một failure do MCP Server. Khi breaker OPEN, một slot bulkhead có thể được lấy và trả lại gần như ngay; chi phí đó cần được đo, nhưng không làm ghi nhận lỗi hạ tầng giả.

Trong triển khai hoàn chỉnh cần thêm handler cho `RemoteMcpUnavailableException`/`RemoteMcpTimeoutException` với safe error mapping, deadline và telemetry. **Không nuốt những lỗi này và trả business success**; cho breaker ghi failure thật rồi tầng trên quyết định fallback theo policy.

### 9.2. MCP adapter minh họa

~~~java
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.util.Map;

public class SyncOrdersMcpAdapter implements OrdersMcpTransportPort {

    private final McpSyncClient client;

    public SyncOrdersMcpAdapter(McpSyncClient client) {
        this.client = client;
    }

    @Override
    public ToolOutcome readOrderStatus(String orderId) {
        var request = new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", orderId));

        McpSchema.CallToolResult result;
        try {
            result = client.callTool(request);
        } catch (RuntimeException failure) {
            // PSEUDOCODE CLASSIFICATION:
            // Inspect exact SDK exception type/status before mapping.
            // Map only true transport failures/timeouts to
            // RemoteMcpUnavailableException / RemoteMcpTimeoutException.
            // Do NOT treat auth/business/schema errors as infra failures.
            throw failure;
        }

        // For illustration, content must be parsed/redacted according
        // to the real MCP SDK content blocks and application schema.
        if (Boolean.TRUE.equals(result.isError())) {
            return ToolOutcome.businessError(
                    "Không thể tra cứu đơn theo điều kiện hiện tại.");
        }
        return ToolOutcome.ok("Tra cứu hoàn thành.");
    }
}
~~~

**Đặc biệt quan trọng:** đoạn adapter trên **chưa hoàn thành** bước parse content và map exceptions; phần `throw failure` chỉ làm rõ vị trí cần bổ sung classifier. Nếu triển khai nguyên xi, breaker **có thể không ghi lỗi** vì `recordException` chỉ nhận các custom exception types; vì vậy **bắt buộc hiện thực mapping chính xác trước khi dùng ở production**. Không dùng ví dụ như bằng chứng đã có compile-ready adapter hoặc error categorization hoàn chỉnh.

Nếu response có `isError: true` nhưng dữ liệu mô tả lỗi hạ tầng ở tầng tool backend, cần một **hợp đồng lỗi có cấu trúc** và policy tin cậy để phân biệt. Không chỉ tìm từ “timeout” trong text do model/server trả rồi quyết định retry.

### 9.3. Decorator không phải security boundary

Breaker/bulkhead chỉ điều tiết tải. Một client độc hại có thể gọi trực tiếp MCP Server không qua gateway; server vẫn phải kiểm authorization, rate limits và side effects. Không dùng `CallNotPermittedException` làm lý do bỏ kiểm người dùng trong những endpoints khác.

## 10. Bất đồng bộ và reactive: McpAsyncClient

Nếu Spring AI MCP Client cấu hình `type: ASYNC` và SDK dùng Reactor, API gọi tool có thể trả `Mono<McpSchema.CallToolResult>`. Guard phải áp dụng **trên publisher/subscription thực**, không chỉ lúc tạo `Mono`.

### 10.1. Ví dụ Reactor với resilience4j-reactor

Nếu project đã thêm đúng artifact `resilience4j-reactor` tương thích:

~~~java
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import io.modelcontextprotocol.client.McpAsyncClient;
import io.modelcontextprotocol.spec.McpSchema;
import java.time.Duration;
import java.util.Map;
import reactor.core.publisher.Mono;

public final class ReactiveOrdersAdapter {

    private final McpAsyncClient client;
    private final CircuitBreaker breaker;
    private final Bulkhead bulkhead;

    public ReactiveOrdersAdapter(
            McpAsyncClient client,
            CircuitBreaker breaker,
            Bulkhead bulkhead) {
        this.client = client;
        this.breaker = breaker;
        this.bulkhead = bulkhead;
    }

    public Mono<McpSchema.CallToolResult> readOrderStatus(String orderId) {
        var request = new McpSchema.CallToolRequest(
                "get_order_status", Map.of("orderId", orderId));

        return Mono.defer(() -> client.callTool(request))
                .timeout(Duration.ofSeconds(5))
                .transformDeferred(CircuitBreakerOperator.of(breaker))
                .transformDeferred(BulkheadOperator.of(bulkhead));
    }
}
~~~

Ví dụ minh họa **thứ tự operators**: bulkhead đặt ngoài circuit breaker để local overload rejection không thành downstream failure, còn timeout ở trong breaker để timeout được ghi nhận. Phải kiểm **semantics reactive bulkhead của Resilience4j version hiện dùng**, cách giải phóng permits khi cancel và các types SDK thực. Đây không phải lời khẳng định đã chạy với một BOM cụ thể.

### 10.2. Giới hạn fan-out bằng Reactor

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.util.List;

public Flux<ToolOutcome> readOrders(
        List<String> orderIds,
        java.util.function.Function<String, Mono<ToolOutcome>> fetch) {
    int maxParallelPerRequest = 4;
    return Flux.fromIterable(orderIds)
            .flatMap(fetch, maxParallelPerRequest);
}
~~~

`flatMap(..., 4)` giới hạn số inner publishers có thể được subscribe đồng thời **trong batch này**, nhưng **không giới hạn toàn ứng dụng**, không chống các users khác nhau tạo thêm batches và không bảo đảm downstream operations dừng tức thời sau cancellation. Phải kết hợp với shared bulkhead ở cấp connection/server.

### 10.3. Không `block()` trên WebFlux event loop

~~~java
// ANTI-PATTERN trên event loop:
// return asyncClient.callTool(request).block();
~~~

`block()` có thể gây nghẽn event loop. Nếu backend API thực sự blocking, cách tách nó sang một **bounded executor/scheduler** phải được tính trong concurrency budget. `boundedElastic` có bounded resources nhưng không thay thế per-connection semaphore, timeout và business idempotency.

### 10.4. Cancellation không bảo đảm server rollback

Khi `Mono.timeout` phát signal timeout và cancel upstream subscription, **MCP Server có thể đã bắt đầu nghiệp vụ**. Cần phân biệt:

- Client ngừng chờ một kết quả.
- Transport thực sự đóng/hủy một request.
- MCP Server nhận/tuân thủ cancellation.
- Backend transaction có thể đã commit hay chưa.

Không xem bất cứ bước nào trong bốn bước trên là bằng chứng tự động cho những bước sau. Với write tools cần idempotency/job status/reconciliation.

## 11. Deadline và timeout: không xếp chồng thiếu kiểm soát

Một yêu cầu ChatClient thường có nhiều thời hạn:

~~~text
User request deadline: 15 seconds total
  Model reasoning/tool selection: up to 4s
  Bulkhead admission: at most 100ms
  MCP tool read: up to 5s
  Model final response: reserve 4s
  Safety margin: remaining budget
~~~

Các con số chỉ là minh họa. Nếu tool vẫn có timeout 10 giây khi user deadline còn 2 giây, kết quả dù thành công cũng không kịp trả. **Ngân sách tool cần nhận remaining deadline của request**, thay vì mỗi tầng tự thêm thời gian không giới hạn.

### 11.1. Các cấp timeout khác nhau

| Cấp | Bao gồm | Khi vượt |
| --- | --- | --- |
| Connection establishment | DNS/TLS/process startup/initialize | Lỗi khởi tạo/connection |
| Transport request | Gửi `tools/call` và chờ MCP response | Timeout/protocol exception |
| Tool-specific deadline | Giới hạn đúng tool nghiệp vụ | Hủy chờ, xử lý trạng thái không chắc chắn |
| Bulkhead wait | Chờ slot | Local rejection/deadline exceeded |
| End-to-end ChatClient | Model + tools + trả lời | Thông báo lỗi/timeout tổng thể |

Không nên đặt connection startup/initialize và mỗi tool call vào cùng một **breaker window không phân loại**, bởi lifecycle/capability lỗi có thể đòi xử lý khác.

### 11.2. Một lần timeout không đồng nghĩa server quá tải

Timeout có thể do:

- Network partition.
- MCP Server quá tải.
- Backend database chậm.
- Model tool adapter giữ thread không phù hợp.
- Client đặt deadline quá ngắn so với operation hợp lệ.
- Kết nối STDIO bị chặn vì stdout/stderr không được consume đúng.

Breaker có thể xem timeout là failure, nhưng telemetry cần đo **thời gian tại từng tầng** để không “chữa” bằng cách mở circuit rộng hơn khi lỗi thật là client threading hoặc log stream.

## 12. Retry: chọn vị trí và loại tool trước khi thử lại

Retry giúp phục hồi sau lỗi tạm thời nhưng cũng có thể **khuếch đại tải** lên MCP Server đang yếu. Với model tool-calling, thêm retry tự động còn làm **tăng chi phí và số side effects** ngoài ý định.

### 12.1. Chính sách theo thao tác

| Loại tool | Retry tự động | Điều kiện |
| --- | --- | --- |
| `get_order_status` (read-only) | Có thể, tối đa nhỏ | Lỗi transport tạm thời, remaining deadline, backoff/jitter |
| `search_catalog` (read-only) | Có thể | Có giới hạn rate/concurrency, không làm quá tải |
| `resources/read` | Có thể | URL/URI và version cố định, không vượt freshness policy |
| `create_return_request` | **Không retry mù** | Cần server-side idempotency và kiểm trạng thái |
| `approve_refund` | Mặc định **không retry tự động** | Approval, idempotency, settlement reconciliation |
| `send_email` | Chỉ với deduplication | Message/job ID đáng tin |

**Một tool không được chứng minh read-only** chỉ vì description ghi “tra cứu”. Khi tool có side effects dù nhỏ, hãy xem xét timeout/duplicate execution và compensating actions.

### 12.2. Chọn thứ tự retry và breaker

Hai phương án thường gặp có tác động khác nhau:

~~~text
Bulkhead -> CircuitBreaker -> Retry -> MCP call
  Breaker thường quan sát kết quả cuối của một logical operation,
  bao gồm các retries bên trong nếu decorator hoạt động theo thứ tự này.

Bulkhead -> Retry -> CircuitBreaker -> MCP call
  Breaker có thể quan sát từng attempt, tăng counts nhanh hơn.
~~~

Không có thứ tự tuyệt đối đúng trong mọi hệ thống. **Cần định nghĩa bạn muốn breaker đo attempts hay logical calls**, đảm bảo bulkhead bảo vệ toàn chuỗi retry và local queue failure không bị đếm như lỗi remote. Với retries cần:

- Chỉ retry loại lỗi **transient, có thể phục hồi**.
- Exponential backoff và jitter, giới hạn lần thử.
- Tôn trọng deadline tổng.
- Cân nhắc `Retry-After` khi remote HTTP/protocol thực sự hỗ trợ.
- Không retry 401/403, business validation hay schema mismatch.
- Không retry OPEN breaker bằng vòng lặp vô hạn.

### 12.3. Retry storm

Nếu 100 clients cùng gọi một server đang chậm và mỗi client tự retry 3 lần, có thể biến 100 calls thành **400 attempts** (1 lần đầu + 3 retries). Khi backend vốn quá tải, điều này càng làm tăng latency và failure rate.

Hạn chế retries bằng **budget theo dependency**, rate limit và breaker. Không ghép một retry của MCP Client với retry của HTTP transport và retry ở domain service mà không thống kê tổng số attempts.

### 12.4. Idempotency cho write tools

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant DB as Database
    C->>S: create_return_request(key=req-17)
    S->>DB: Commit return request
    DB-->>S: Committed
    Note over C,S: Response lost / timeout
    C->>S: Retry same key + same business payload
    S->>DB: Lookup idempotency record
    DB-->>S: Already completed, return original result
    S-->>C: Same logical result, no duplicate
~~~

Idempotency record phải được ràng buộc với **actor, tenant, operation và normalized payload**; cùng key nhưng payload khác phải bị từ chối. Không dựa vào một key do model tạo để xác minh quyền. Với hệ phân tán, kiểm transaction/outbox/reconciliation trước khi báo “thất bại chắc chắn”.

## 13. Khi circuit OPEN hoặc bulkhead FULL, trả lời thế nào?

Hai trường hợp đều không nên gửi thêm downstream call, nhưng nguyên nhân khác nhau:

| Trạng thái | Nguyên nhân | Hành vi phù hợp |
| --- | --- | --- |
| `CircuitBreaker OPEN` | Dependency bị nghi không khỏe | Không gọi; báo tạm không khả dụng hoặc dùng fallback được phê duyệt |
| `Bulkhead FULL` | Đã hết slot cục bộ | Fail fast hoặc chờ rất ngắn, có thể báo quá tải |
| Deadline sắp hết | User request không còn đủ thời gian | Không xếp thêm call; dừng/giảm tác vụ |
| Authorization denied | Người dùng không có quyền | Từ chối, **không** fallback qua server khác |
| Backend business error | Quy tắc nghiệp vụ không cho phép | Trả nguyên nhân an toàn; không retry/fallback tự ý |

### 13.1. Fallback với read-only tool

Với `get_product` hoặc chính sách công khai, một **cached snapshot** có thể được dùng khi nguồn chính bị lỗi **nếu**:

1. Cache được lấy từ nguồn đã xác minh.
2. Còn trong TTL/freshness theo nghiệp vụ.
3. Được phép cho actor/tenant hiện tại.
4. Câu trả lời nêu rõ dữ liệu là snapshot và thời điểm/phiên bản nguồn.
5. Không dùng cache vượt quyền hoặc cố lấp khoảng trống bằng tri thức model không kiểm chứng.

### 13.2. Fallback với write tool

Với `approve_refund` hoặc `create_return_request`, **không mặc định ghi vào một server khác** hay trả “đã hoàn tất” nếu circuit OPEN. Phải trả trạng thái **chưa thực thi/không xác minh được**, hoặc ghi request vào một **durable queue** chỉ khi quy trình đã cho phép, có idempotency, confirmation và cơ chế đối soát.

### 13.3. Không biến resilience thành bypass quyền

Nếu orders MCP trả HTTP 403, không được:

- Thử lại bằng service account có quyền cao hơn.
- Chuyển sang một connection khác có tool trùng tên để “đi đường vòng”.
- Dùng cache của tenant khác vì backend hiện không đọc được.
- Để model tự khẳng định nghiệp vụ đã xảy ra.

**Availability không được ưu tiên bằng cách phá authorization.**

### 13.4. ChatClient nên được biết tình trạng thiếu dữ liệu

Một thông điệp ứng dụng có thể là:

~~~text
Hệ thống tra cứu đơn đang quá tải nên chưa thể xác minh trạng thái
đơn hàng lúc này. Không có dữ liệu mới để kết luận giao hàng hoặc
hoàn tiền. Vui lòng thử lại sau.
~~~

Đây là **degraded mode có tính trung thực**, khác với việc model đoán trạng thái đơn để tạo cảm giác hội thoại không bị gián đoạn.

## 14. Thiết kế quyền và concurrency cho nhiều người dùng

Giới hạn theo connection bảo vệ downstream, nhưng một actor gửi quá nhiều requests vẫn có thể chiếm toàn bộ permits.

### 14.1. Admission policy nhiều tầng

~~~mermaid
flowchart TD
    Request["User/ChatClient request"] --> Auth["Authenticate + authorize"]
    Auth --> Budget["Per-actor / per-model-request budget"]
    Budget --> Global["Global in-flight budget"]
    Global --> Conn["Per-connection bulkhead"]
    Conn --> Tool["Expensive-tool bulkhead"]
    Tool --> CB["Circuit breaker"]
    CB --> MCP["MCP Client -> Server"]
~~~

**Tất cả giới hạn phải có bounded wait hoặc fail-fast** để không xây thêm hàng đợi bên ngoài. Nếu dùng nhiều semaphores, acquire theo một thứ tự cố định, release trong `finally`/termination hooks và tránh giữ slot trong khi chờ user confirmation.

### 14.2. Quota riêng cho tool tốn tài nguyên

Ví dụ server `orders-mcp` hỗ trợ `get_order_status` và `export_report`. Nếu `export_report` chạy 2 phút, không để 8 report calls chiếm hết 8 server slots rồi làm `get_order_status` không có capacity.

Chọn chiến lược:

- Report tool có bulkhead riêng tối đa 2 calls.
- Read tool có phần capacity riêng hoặc priority queue được thiết kế minh bạch.
- Dùng background job + status tool thay vì giữ MCP request mở rất lâu.
- Không đảm bảo “ưu tiên” bằng cách cho read operations bypass hoàn toàn server global cap.

### 14.3. Concurrency xuyên nhiều instances

Một semaphore trong JVM với cap 8 **chỉ giới hạn một instance**. Nếu deploy 5 replicas, hệ thống có thể tạo đến 40 MCP calls đồng thời. Cần tính:

~~~text
effectiveMaximum = perInstanceLimit × numberOfInstances
~~~

Nếu backend chỉ chịu tối đa 20 calls, cần giảm per-instance cap hoặc dùng **distributed admission/rate controls**/backend throttling. Distributed semaphore có thêm rủi ro lock lease, network partitions và fairness; không dùng một giải pháp phức tạp nếu server-side concurrency cap đã giải quyết được.

### 14.4. Fairness và starvation

Semaphore không tự bảo đảm công bằng tuyệt đối theo actor hoặc tenant. Một nhóm tạo calls liên tục có thể chiếm permits trước nhóm khác. Cần:

- Per-actor quotas.
- Bounded queue/admission với thứ tự ưu tiên rõ.
- Giới hạn thời gian giữ permit.
- Hạn chế model tool loops.
- Backpressure khi client/server bị quá tải.

Đừng để actor có quyền cao chiếm toàn bộ downstream chỉ vì request của họ được xếp ưu tiên vô hạn.

## 15. Hệ thống quan sát: đo cái gì để biết guard hoạt động?

Không thể điều chỉnh circuit breaker và bulkhead bằng cảm tính. Cần telemetry theo **MCP connection/tool** và lỗi đúng lớp.

### 15.1. Metrics cần thu thập

| Metric/nhóm | Mục đích |
| --- | --- |
| Calls successful/failed theo error class | Phân biệt infra vs auth/business |
| Circuit breaker state/transitions | Biết OPEN/HALF_OPEN/CLOSED và thời điểm |
| Circuit breaker not-permitted calls | Bao nhiêu calls bị từ chối do OPEN |
| Bulkhead available permits | Capacity còn lại |
| Bulkhead rejected/wait count | Mức quá tải tại client |
| MCP request latency p50/p95/p99 | SLO và slow-call thresholds |
| Active in-flight calls | Concurrency thực tế theo connection/tool |
| Timeout/cancellation/unknown outcome | Điều tra lỗi và side effects |
| Retry attempts per logical call | Phát hiện retry amplification |
| Fallback/cache hit và freshness | Biết degradation có đáng tin |
| Backend CPU/DB pool/queue length | Tìm capacity bottleneck thật |

Resilience4j có event publishers/Micrometer integration tùy version. Các metric names có thể khác giữa library versions; **không viết dashboard dựa trên tên metric bịa ra** mà chưa xác minh registry thực tế.

### 15.2. Logging an toàn

Ví dụ trường log **không chứa PII**:

~~~text
connectionId = orders
originalToolName = get_order_status
guard = ordersCircuitBreaker
breakerState = OPEN
outcome = REJECTED_CIRCUIT_OPEN
remainingDeadlineMs = 2500
correlationId = req-471
attempt = 1
durationMs = 2
~~~

Ghi correlation ID từ user request tới MCP call, nhưng không log bearer token, nguyên vẹn tool arguments chứa order IDs/PII, prompts, tool results hoặc credentials. Với STDIO, application logs của server không được làm hỏng stdout dành cho MCP JSON-RPC.

### 15.3. Kết hợp logs và tracing

Một trace nên tách các spans:

~~~text
HTTP user request
  -> ChatClient model inference
  -> tool selection
  -> admission/bulkhead wait
  -> circuit breaker decision
  -> MCP transport request
  -> MCP server handler
  -> backend query
  -> result-to-model
~~~

Khi latency tăng, trace có thể chỉ ra **đang chờ permit** hay **thực sự chờ server**. Không gắn nhãn “MCP Server slow” khi request chưa hề được gửi ra ngoài.

## 16. Tuning và runbook vận hành

### 16.1. Bắt đầu từ số đo và SLO

Một quy trình hiệu chỉnh:

1. Xác định SLO user request và thời gian dành cho tool.
2. Đo p50/p95/p99 của từng connection/tool khi server khỏe.
3. Đo capacity/backend saturation, ví dụ DB pool/CPU.
4. Chọn concurrency cap nhỏ hơn hoặc phù hợp capacity thực.
5. Chọn timeout dựa trên độ trễ hợp lệ và remaining request deadline.
6. Chọn breaker window/ngưỡng với đủ samples, không quá nhạy.
7. Test lỗi 503, latency spike, network partition và reconnect.
8. Quan sát false OPEN, bulkhead rejection, p95 end-to-end.
9. Hiệu chỉnh dần và ghi rõ lý do/chủ sở hữu cấu hình.

### 16.2. Không mở breaker bằng thao tác thủ công tùy tiện

Resilience4j có API chuyển trạng thái cưỡng bức, nhưng cần kiểm soát:

- Ai được phép ép OPEN/CLOSED?
- Có cảnh báo/audit khi đổi cấu hình?
- Khi nào khôi phục theo tự động?
- Có gây gửi đột biến traffic lên downstream?

**Force CLOSED** khi server vẫn đang lỗi có thể làm bão requests quay lại. Khi server hồi phục, half-open probes và gradual recovery thường an toàn hơn.

### 16.3. Khi nào không nên dùng breaker?

- Tool được gọi rất hiếm, không đủ mẫu để thống kê.
- Tool là action quan trọng với đặc thù không thể thăm dò an toàn, cần job workflow riêng.
- Failure chủ yếu là **validation/authorization**, không phải downstream health.
- Server đã có admission/queue/retry policy phức tạp, dễ tạo chồng chéo khó hiểu nếu thêm breaker ở client.

Không áp dụng resilience pattern chỉ vì thư viện hỗ trợ; mục đích là **cô lập sự cố và bảo vệ trải nghiệm người dùng** theo failure modes thật.

## 17. Các lỗi cấu hình và vận hành thường gặp

| Triệu chứng | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| Breaker không bao giờ OPEN | Tạo instance mới mỗi call hoặc ít samples | Dùng shared registry, chỉnh window/min calls |
| Breaker OPEN khi business validation lỗi | Đếm mọi `isError` thành infra failure | Tách error taxonomy, ignore business errors |
| Breaker OPEN vì bulkhead full | Decorator ordering sai | Bulkhead ngoài circuit hoặc exclude local rejection |
| Server vẫn nhận rất nhiều calls khi chậm | Chỉ dùng breaker, thiếu bulkhead | Thêm concurrency cap/deadline |
| Bulkhead cap=8 nhưng 5 replicas gửi 40 calls | Cap chỉ trong mỗi JVM | Tính tổng instances và backend cap |
| ChatClient treo lâu khi bulkhead đầy | Wait queue không giới hạn/deadline không tính | Bounded wait/fail-fast |
| Tool call timeout nhưng vẫn ghi dữ liệu | Client cancellation không rollback server | Idempotency, query job status, reconcile |
| Có HTTP 401/403 nhưng retry liên tục | Retry policy không phân loại | Không retry auth/authorization failures |
| `CallToolResult.isError` bị xem là success hoàn toàn | Chỉ xem HTTP/JSON-RPC status | Phân loại tool-level outcome |
| STDIO server lỗi và tự restart liên tục | Process/transport lifecycle không kiểm soát | Restart backoff và giới hạn thử |
| Model trả lời bịa khi breaker OPEN | Degraded mode không có policy | Fail closed hoặc dùng cache hợp lệ có nguồn |
| Tool `export_report` làm nghẽn reads | Chỉ có server bulkhead chung | Bulkhead riêng report/priority budget |
| Semaphore permit không được trả | Code acquire/release thiếu `finally` hoặc cancellation | Dùng decorator và test cleanup |
| Thread pool tăng vô hạn | Unbounded executor/queue | Cấu hình max threads/queue, reject policy |
| Reactive chain có `block()` trên event loop | Mismatched execution model | Async API, bounded scheduler cho blocking |
| Metrics chứa orderId/token | Tags/logs high-cardinality hoặc PII | Dùng low-cardinality fields, redaction |
| Half-open probe gây hoàn tiền | Dùng write tool như health check | Không tự chạy side-effect probes |
| Tool lỗi schema nhưng đổi server dự phòng | Fallback trái policy | Không cross-server auth bypass |
| Breaker cũ áp vào endpoint mới | Connection key tái dùng sau deploy | Reset/revalidate guard generation |
| Retry nối tầng gây bão tải | Nhiều layers retry không thống nhất | Per-request attempt budget và jitter |

### 17.1. Quy trình chẩn đoán khi có sự cố

~~~text
1. Có xác thực/quyền và đúng MCP connection/tool không?
2. Request được nhận vào admission hay bị bulkhead từ chối?
3. Circuit breaker đang CLOSED / OPEN / HALF_OPEN?
4. Request đã được gửi tới MCP transport chưa?
5. Lỗi là network/protocol, business/isError hay auth?
6. Tool đã có side effect hay outcome chưa rõ?
7. Có retry/fallback tự động ở tầng khác không?
8. Backend health, queue, CPU, DB pool như thế nào?
9. Sau hồi phục, catalog/connection/session cần refresh không?
10. Có bằng chứng test SLO và failure isolation sau khi chỉnh không?
~~~

Không chỉ tăng timeout để “sửa” mọi lỗi. Nếu database đã quá tải, tăng timeout có thể làm giữ permits/threads lâu hơn và khiến tình hình xấu thêm.

## 18. Ma trận kiểm thử circuit breaker, bulkhead và concurrency

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| R01 | 10 calls khỏe, breaker CLOSED | Không chặn; metrics đúng |
| R02 | Failure rate vượt ngưỡng sau minimum calls | Breaker OPEN |
| R03 | BREAKER OPEN, client gọi thêm | Fail fast, không gửi MCP request |
| R04 | Hết open interval | Một số probes HALF_OPEN được cho phép |
| R05 | Probes thành công | Breaker CLOSED theo config |
| R06 | Probes thất bại | Breaker OPEN lại |
| R07 | Tool business `isError=true` | Không tự ghi như infra failure |
| R08 | HTTP 401/403 | Không retry hoặc làm breaker OPEN |
| R09 | Lỗi timeout thực | Được phân loại thành infra failure nếu policy |
| R10 | Local `BulkheadFullException` | Không tính là remote server failure |
| R11 | 8 concurrent calls, cap 8 | Không quá 8 đang active trên instance |
| R12 | Call thứ 9, zero wait | Bị từ chối nhanh |
| R13 | Một call kết thúc/cancel | Permit được giải phóng |
| R14 | Orders MCP chậm, Catalog khỏe | Catalog requests vẫn phục vụ |
| R15 | `export_report` cap 2, reads cap khác | Report không chiếm toàn bộ capacity |
| R16 | 5 app replicas | Tổng effective concurrency được tính đúng |
| R17 | 100 callers đồng thời | Không mở unbounded queues/threads |
| R18 | Retry read-only với một lỗi 503 tạm | Attempts và jitter trong budget |
| R19 | 401/403/schema failure | Không retry |
| R20 | Write tool timeout sau commit | Không tạo duplicate khi cùng idempotency key |
| R21 | Write tool thiếu idempotency | Không tự retry |
| R22 | Client deadline còn 1 giây | Không xếp call 5 giây |
| R23 | Reactive `Mono.timeout` | Signal timeout, cleanup guard theo contract |
| R24 | WebFlux event loop | Không `block()` |
| R25 | `McpAsyncClient` multiple subscriptions | Không vượt shared bulkhead |
| R26 | Model tool fan-out vượt budget | Admission chặn phù hợp |
| R27 | Same tool name ở hai MCP servers | Guard/routing đúng connection |
| R28 | Breaker HALF_OPEN với write tool | Không chạy probe có side effect tùy tạo |
| R29 | Cache fallback hết hạn | Không dùng dữ liệu cũ như hiện hành |
| R30 | Cache tenant A, request tenant B | Không leak fallback |
| R31 | Forced breaker transition | Audit, operator access được kiểm |
| R32 | SDK/Spring AI upgrade | Bean/exception mapping/decorators còn hiệu lực |

### 18.1. Unit test breaker bằng fake gateway

Một test có thể dùng `OrdersMcpTransportPort` fake ném `RemoteMcpUnavailableException` trên N lần gọi đầu, sau đó trả `ToolOutcome.ok(...)`. Khởi tạo breaker window/minCalls nhỏ cho test, không chờ 30 giây thực. **Không dùng sleep dài để test state transition** nếu có thể dùng clock/transition API được thư viện hỗ trợ.

~~~text
Given:
  circuit breaker window=4, minimumCalls=4,
  failureRateThreshold=50%
  fake gateway returns infra failure for first 3 calls

When:
  call four times (with one success)

Then:
  state becomes OPEN under test configuration
  next call is rejected locally
  fake gateway invocation count does not increase
~~~

Đây là **test specification**, không phải JUnit code cụ thể. Test thêm business exception và local bulkhead rejection để chắc chắn **không bị đếm nhầm**.

### 18.2. Integration test với hai MCP Servers

Chuẩn bị hai server fixtures:

- `orders-mcp` có tool giả `get_order_status` cố tình chậm/lỗi 503 hoặc kết nối bị đóng.
- `catalog-mcp` có tool `get_product` trả nhanh, ổn định.

Chạy ứng dụng Spring AI MCP Client và mô phỏng nhiều ChatClient tool calls. Kiểm số active calls tới orders không vượt cap 8; catalog vẫn trả lời trong SLO. Không chỉ kiểm HTTP response của ChatClient; **đo thực tế số tool requests tới từng server**.

### 18.3. Chaos tests

| Tác động có kiểm soát | Điều muốn chứng minh |
| --- | --- |
| Tắt MCP Server STDIO giữa call | EOF/timeout được phân loại, process cleanup ổn |
| Đóng HTTP connection hoặc đổi DNS | Downstream failure, breaker phản ứng |
| Trả HTTP 503 liên tục | Breaker OPEN sau đủ mẫu, không retry storm |
| Server trả `isError=true` do nghiệp vụ | Breaker không mở sai |
| Tăng latency lên 10 giây | Bulkhead giới hạn active calls và slow-call detection |
| Cắt client request khi server đang ghi | Reconciliation/idempotency đảm bảo không lặp |
| Chuyển server version và tool schema | Không coi lỗi contract là lỗi capacity đơn thuần |
| Ứng dụng restart khi breaker OPEN | State init/reset theo policy, không tin cache cũ |

Chỉ thực hiện chaos tests trong môi trường được phép, dùng dữ liệu giả và tools không gây side effects thực. Không cố ý làm quá tải hệ thống production để kiểm circuit breaker.

## 19. Bài thực hành: Resilience4j bảo vệ orders-mcp

**Đề bài:** Tạo một Spring AI application có hai MCP Clients kết nối `orders-mcp` và `catalog-mcp`. Expose `get_order_status` cho ChatClient qua một application adapter được bảo vệ bởi **Resilience4j CircuitBreaker** và **Semaphore Bulkhead**. Khi orders gặp sự cố, catalog vẫn phản hồi; các lỗi nghiệp vụ không bị ghi là lỗi hạ tầng.

### Bước 1. Khóa versions và xác định kết nối

Chọn Spring AI/MCP Java SDK, Java runtime, Spring Boot và Resilience4j tương thích. Cấu hình hai MCP connections thật trong môi trường test. Xác minh `initialize`, `tools/list` và `tools/call` trước khi thêm guards để phân biệt lỗi transport với lỗi cấu hình.

### Bước 2. Định nghĩa error taxonomy

~~~text
Orders tool get_order_status:
  TRANSIENT_REMOTE -> connection reset, timeout, 503
  CONTRACT_ERROR -> unknown tool / invalid schema
  BUSINESS_ERROR -> order not found/not allowed by policy
  AUTH_ERROR -> 401/403
  LOCAL_BUSY -> bulkhead full
  CIRCUIT_OPEN -> breaker rejected
~~~

Map các loại exceptions **thật** của SDK sang taxonomy trong `OrdersMcpTransportPort`. Test mapping riêng trước khi đo breaker.

### Bước 3. Tạo shared guards

- Circuit breaker: window 20, minimum 10, failure threshold 50%, wait open 30 giây.
- Bulkhead: 8 concurrent calls, `maxWaitDuration=0`.
- Tool deadline: ví dụ 5 giây, phải nằm trong user request deadline.
- Read-only retry: tối đa 1 lần, có jitter và overall retry budget.
- Không retry `create_return_request`/`approve_refund` tự động.

**Tham số chỉ dùng trong bài thực hành**; phải điều chỉnh sau khi đo p95/p99 thật.

### Bước 4. Gắn vào adapter trước MCP Client

Sử dụng `GuardedOrdersToolService` ở mục 9 và implement `OrdersMcpTransportPort` để gọi đúng `McpSyncClient` của connection orders. Không đặt guards lên toàn bộ `ChatClient` nếu muốn tách lỗi model provider và lỗi MCP.

Nếu Spring AI tool callback provider tự expose raw MCP tools, đảm bảo ChatClient sử dụng **guarded callbacks** theo version SDK thay vì vô tình vẫn sử dụng callback thô không có bulkhead.

### Bước 5. Mô phỏng quá tải

Gửi 16 read-only requests đồng thời tới `orders-mcp` chậm, đặt cap 8. Xác nhận:

1. Số calls tới downstream không vượt 8 trên **một app instance**.
2. Phần vượt cap bị từ chối nhanh, không xếp queue vô hạn.
3. Catalog MCP vẫn phục vụ song song.
4. Metrics có số lần bulkhead rejected và available permits.
5. Không có credentials/arguments nhạy cảm trong logs.

### Bước 6. Mô phỏng breaker OPEN và phục hồi

Tạo đủ remote failures/slow calls theo test config. Xác nhận breaker OPEN; các calls sau đó bị từ chối **mà không gửi request xuống orders server**. Khi khoảng open kết thúc, kiểm số calls HALF_OPEN được giới hạn và sau khi server phục hồi breaker đóng lại.

### Bước 7. Thử business errors và write tools

- Gọi một order không tồn tại (tool `isError=true`) → breaker không mở do business rule.
- Gọi với thiếu quyền → server từ chối; không retry bằng credential khác.
- Giả lập lỗi transport sau khi `create_return_request` đã commit → hệ thống không tự tạo duplicate.
- Nếu cần fallback dùng cache, gắn freshness/tenant scope và thông báo nguồn rõ.

### Bước 8. Báo cáo thực nghiệm

| Tiêu chí | Bằng chứng cần thu |
| --- | --- |
| Spring AI/MCP SDK/Resilience4j versions | Version đã khóa |
| `orders-mcp`, `catalog-mcp` routing | Đúng connections và tool schema |
| Bulkhead max concurrency | Observed active calls ≤ 8/app instance |
| Rejected calls và response time | Số đo trước/sau |
| Circuit state transitions | CLOSED → OPEN → HALF_OPEN → CLOSED |
| Classification của `isError` | Business errors không làm OPEN sai |
| p50/p95/p99 latency | Trước/sau guard và chaos |
| Retry attempts | Không vượt budget |
| Side-effect handling | Không tạo duplicates khi timeout |
| Catalog availability | Không bị nghẽn khi orders lỗi |
| Logs/metrics | Không chứa tokens hoặc PII |

**Tiêu chí hoàn thành:** hệ thống giới hạn số MCP calls đang chạy, ngăn một server chậm làm cạn nguồn lực chung, circuit breaker mở/phục hồi theo lỗi **hạ tầng thực**, giữ nguyên kiểm quyền và tính đúng đắn nghiệp vụ, đồng thời trả lời trung thực khi downstream không sẵn sàng.

## 20. Tổng kết

- **Circuit breaker** phát hiện downstream liên tục lỗi hoặc chậm và từ chối các calls mới; không thay thế timeout và bulkhead.
- **Semaphore bulkhead** hạn chế số calls đồng thời; **thread-pool bulkhead** hữu ích cho blocking operations cần executor riêng; không cho queue tăng vô hạn.
- **Giới hạn đồng thời khác rate limit**. Khi có nhiều users, tool fan-out và nhiều replicas, phải tính capacity tổng cùng actor/tenant quotas.
- **Phân loại lỗi trước khi ghi vào breaker**: transport/timeouts thường có thể được tính, nhưng business validation, 401/403, `isError` nghiệp vụ và local rejection không nên bị tính như server hỏng.
- **Đặt guards tại đúng MCP invocation boundary**, không mặc định có sẵn chỉ vì Spring AI starter, Resilience4j dependency, annotation hoặc YAML được khai báo.
- **Dùng shared breaker/bulkhead theo connection/dependency**, không tạo mỗi call và không dùng user-supplied ID làm instance name vô hạn.
- **Synchronous và reactive cần chiến lược khác nhau**: tránh `block()` trên WebFlux event loop, dùng reactive operators và giới hạn subscription/concurrency toàn hệ thống.
- **Deadline gồm toàn bộ vòng đời**: chờ slot, MCP call, retry và model response. Timeout của client không bảo đảm backend đã rollback.
- **Không retry mù write tools**; với side effects cần idempotency, confirmation và reconciliation; HALF_OPEN không được tạo giao dịch giả để thăm dò.
- **Fallback phải an toàn, có nguồn và đúng quyền**: không dùng cache hết hạn/khác tenant hoặc chuyển sang server khác nhằm vượt authorization.
- **Đo metrics, tracing và chaos tests** để chọn ngưỡng phù hợp, tránh false OPEN và retry storms.
- **Kiểm thử từ ChatClient → guarded callback → MCP Client → server → backend state** là bằng chứng guards thật sự có hiệu lực.

**Tài liệu tham khảo để đối chiếu phiên bản:** MCP Specification (Tools, Transports, Lifecycle) — https://modelcontextprotocol.io/specification; Spring AI MCP Client — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Resilience4j CircuitBreaker — https://resilience4j.readme.io/docs/circuitbreaker; Resilience4j Bulkhead — https://resilience4j.readme.io/docs/bulkhead; Resilience4j Reactor — https://resilience4j.readme.io/docs/getting-started-1; Reactor reference — https://projectreactor.io/docs/core/release/reference/. Khi triển khai, xác minh đúng APIs, bean wiring, policy và test toàn luồng trên bộ phiên bản Spring AI/MCP Java SDK/Resilience4j đang chạy.
