# Chọn API đồng bộ hoặc bất đồng bộ và giới hạn khi phối hợp

> **Chương:** Lựa chọn transport và mô hình thực thi  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Cách chọn và phối hợp API đồng bộ (sync), bất đồng bộ (async) trong Spring AI và MCP Java SDK khi ứng dụng AI dùng `ChatClient` để truy cập tools, resources và prompts qua MCP Server/Client.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **sync**, **async**, **blocking**, **non-blocking**, **reactive**, **concurrency** và **streaming**.
2. Chọn đúng API `McpSyncClient` hoặc `McpAsyncClient` và hiểu rằng hai phía MCP không bắt buộc dùng cùng kiểu API Java.
3. Phân tích đường đi `ChatClient` → tool callback → MCP Client → transport → MCP Server → backend để xác định điểm nào đang chặn thread.
4. Kết hợp công việc blocking với Spring WebFlux mà không làm nghẽn event loop.
5. Giới hạn số tool call đồng thời, timeout, retry và hủy yêu cầu khi một hoặc nhiều công cụ không phản hồi.
6. Kiểm thử độ đúng, hiệu năng, bảo mật và tác động của lỗi ở các ranh giới sync/async.

## 1. Bài toán thực tế

Giả sử người dùng hỏi trợ lý đơn hàng:

> “Kiểm tra trạng thái DH-42, tra cứu chính sách hoàn trả và giải thích các bước tiếp theo.”

Ứng dụng Spring AI có thể phải gọi tool `get_order_status` trên một MCP Server quản lý đơn hàng, đọc resource chính sách từ một server khác, rồi chuyển dữ liệu trở lại mô hình qua `ChatClient`.

Ở môi trường có ít người dùng, gọi từng thao tác tuần tự bằng API đồng bộ rất dễ hiểu. Khi có hàng trăm request đang chờ network I/O, việc mỗi request chiếm một thread có thể làm cạn thread pool. API bất đồng bộ cho phép biểu diễn kết quả dưới dạng công việc tương lai và dùng thread hiệu quả hơn, đặc biệt khi những bước I/O độc lập có thể tiến triển đồng thời.

Tuy vậy, **bất đồng bộ không bảo đảm nhanh hơn**. Nếu MCP Server xử lý tool bằng JDBC blocking, mô hình mất vài giây suy luận hoặc backend giới hạn một kết nối, chuyển MCP Client sang async không tự cải thiện tốc độ nghiệp vụ.

Điều cần chọn là **mô hình thực thi cho từng ranh giới**, đồng thời giữ nguyên hợp đồng MCP, quyền truy cập và kết quả đúng.

## 2. Phân biệt các khái niệm nền tảng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Sync API** | Caller nhận kết quả hoặc exception khi lời gọi hoàn tất | `McpSyncClient.callTool(...)` |
| **Async API** | Caller nhận handle/Publisher đại diện cho kết quả tương lai | `McpAsyncClient.callTool(...)` trả `Mono` |
| **Blocking** | Thread bị giữ trong lúc thao tác chưa kết thúc | Gọi REST client blocking, `Mono.block()` |
| **Non-blocking** | Thread không phải chờ I/O bằng cách đứng yên | HTTP reactive client sử dụng event loop |
| **Reactive** | Xử lý các tín hiệu dữ liệu, lỗi và hoàn tất qua Publisher | Reactor `Mono`, `Flux` |
| **Concurrent** | Nhiều tác vụ đang tiến triển trong cùng khoảng thời gian | Bốn lời gọi MCP chờ kết quả |
| **Parallel** | Nhiều tác vụ thật sự chạy đồng thời trên nhiều tài nguyên | Nhiều CPU core/worker |
| **Streaming** | Kết quả được phát thành nhiều phần | Token mô hình qua `Flux`, event stream |

Một API trả `Mono` vẫn có thể **gói lời gọi blocking**, nếu tác giả đặt JDBC blocking vào `map` hoặc `fromCallable` mà không chuyển scheduler. Ngược lại, API đồng bộ có thể sử dụng HTTP transport có khả năng streaming bên dưới nhưng caller vẫn chờ để nhận kết quả.

**Đừng dùng các cặp từ này như từ đồng nghĩa:** sync/async mô tả hợp đồng gọi API, blocking/non-blocking mô tả cách dùng thread, transport mô tả kênh truyền, còn MCP protocol revision mô tả cấu trúc thông điệp.

## 3. Ba quyết định tách biệt: revision, transport và execution API

```mermaid
flowchart LR
    U["Người dùng"] --> A["ChatClient / model runtime"]
    A --> T["ToolCallback / MCP adapter"]
    T --> C["MCP Client<br/>sync hoặc async"]
    C <-->|"MCP JSON-RPC<br/>stdio hoặc HTTP"| S["MCP Server<br/>sync hoặc async"]
    S --> B["REST / JDBC / SDK nghiệp vụ"]
```

- **Protocol revision:** client/server phải tương thích về lifecycle, request metadata, method, capabilities. Trong các bản MCP có chế độ legacy và modern, đây là lựa chọn riêng.
- **Transport:** `stdio`, Streamable HTTP hoặc kênh được SDK/starter hỗ trợ. Nó chi phối cách đóng/mở kết nối, authentication, network failure và chi phí trao đổi.
- **Execution API:** ở mỗi JVM, gọi bằng sync hay async, có offload blocking không, giới hạn concurrency thế nào.

MCP Client dùng `McpSyncClient` có thể trao đổi thông điệp với một MCP Server triển khai handler async. Không có yêu cầu mọi process phải đồng bộ hay mọi process phải bất đồng bộ. Hai phía chỉ cần cùng hiểu **giao thức và transport đã chọn**.

Chuyển `SYNC` → `ASYNC` không phải thao tác nâng protocol revision; nó cũng không tự sửa endpoint hoặc quyền truy cập.

## 4. Luồng đồng bộ so với bất đồng bộ

### 4.1. Luồng đồng bộ

```mermaid
sequenceDiagram
    participant H as Request handler
    participant C as McpSyncClient
    participant S as MCP Server
    H->>C: callTool(request)
    C->>S: tools/call
    Note over H: Thread chờ kết quả
    S-->>C: result hoặc error
    C-->>H: trả kết quả hoặc ném lỗi
```

Lợi thế: stack trace tuyến tính, dễ đọc mã, dễ tuần tự hóa các thao tác phụ thuộc. Hạn chế: thread caller bị chiếm trong thời gian chờ tool, trừ khi ứng dụng chủ động chuyển nó sang executor khác.

### 4.2. Luồng bất đồng bộ

```mermaid
sequenceDiagram
    participant H as Reactive handler
    participant C as McpAsyncClient
    participant S as MCP Server
    H->>C: callTool(request)
    C-->>H: Mono kết quả
    H->>C: Runtime subscribe
    C->>S: tools/call
    S-->>C: result hoặc error
    C-->>H: onNext / onError / onComplete
```

Reactor `Mono` thường chỉ chạy khi được subscribe; vì vậy tạo một `Mono` rồi bỏ qua không có nghĩa đã gửi yêu cầu. Trong Spring WebFlux, để framework subscribe vào publisher. Không gọi `subscribe()` thủ công để tạo tác vụ ẩn không được quản lý theo request.

Cả hai phương án vẫn cần timeout, kiểm tra schema, xác thực danh tính và xử lý lỗi MCP Server/backend.

## 5. Khi nào chọn sync, khi nào chọn async?

| Môi trường và tải | Cách tiếp cận ban đầu | Nguyên nhân |
|---|---|---|
| Một ứng dụng Spring MVC nhỏ, một tool chỉ đọc | **Sync** | Ít thành phần, dễ chẩn đoán |
| Batch nhỏ, gọi tool tuần tự, kết quả sau phụ thuộc kết quả trước | **Sync** hoặc chuỗi async tuần tự | Không được lợi nhiều từ song song hóa |
| Spring WebFlux nhiều request I/O | **Async** xuyên suốt đường cần chờ | Giảm thời gian giữ event loop |
| Cần đọc nhiều resources/tra cứu nhiều đơn độc lập | **Async có concurrency limit** | Có thể phát các yêu cầu độc lập cùng lúc |
| MCP Server gọi JDBC/JPA blocking | **Sync**, hoặc async có offload giới hạn | Tên async không biến JDBC thành non-blocking |
| MCP Server dùng HTTP/DB driver reactive thật | **Async** | Dễ khai thác I/O không chặn |
| Tool CPU nặng | Worker pool theo CPU / hàng đợi có giới hạn | Async I/O không giải quyết bottleneck CPU |
| Tool ghi, thanh toán, hoàn tiền | API nào đáp ứng SLA; cần authorization/idempotency | Tính đúng và tác dụng phụ quan trọng hơn nhãn API |

Chọn API dựa trên **SLA, mức đồng thời, downstream, thread pool và độ phức tạp chấp nhận được**. Async thường đem lợi ích lớn nhất ở các ứng dụng chờ nhiều I/O; nó cũng mang thêm trách nhiệm về backpressure, error propagation và ngữ cảnh bảo mật.

## 6. MCP Java SDK: đọc contract sync và async

MCP Java SDK cung cấp những kiểu client phổ biến:

- `McpSyncClient`: thao tác trả kết quả trực tiếp hoặc ném exception.
- `McpAsyncClient`: thao tác trả Reactor Publisher như `Mono`/`Flux` tùy method.
- Builder client có thể chọn `McpClient.sync(transport)` hay `McpClient.async(transport)` ở những dòng SDK hỗ trợ API này.

Các ví dụ dưới đây **minh họa contract và cách dùng**, không phải chương trình hoàn chỉnh: import, builder, lifecycle, transport và tên kiểu dữ liệu cụ thể phải đối chiếu theo Spring AI BOM/MCP Java SDK đã khóa.

### 6.1. Dạng đồng bộ

```java
// Minh họa cho MCP Java SDK legacy; transport phải được tạo trước.
McpSyncClient client = McpClient.sync(transport).build();

// Với giao thức legacy, hoàn thành handshake theo lifecycle SDK.
client.initialize();

var result = client.callTool(
        new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", "DH-42")
        )
);
handle(result); // Chỉ chạy sau khi lời gọi trả kết quả.
```

Không đưa `initialize()` của legacy vào một client modern nếu revision đó có lifecycle khác. Để starter quản lý khởi tạo và shutdown client nếu đã dùng auto-configuration; tránh tạo client mới mỗi khi mô hình yêu cầu một tool.

Lời gọi sync cần quy định rõ **request timeout**. Nếu không, số thread đang chờ network có thể tăng theo số request.

### 6.2. Dạng bất đồng bộ

```java
// Minh họa cho API reactive, giả định client đã được khởi tạo.
McpAsyncClient client = McpClient.async(transport).build();

Mono<McpSchema.CallToolResult> result = client.callTool(
        new McpSchema.CallToolRequest(
                "get_order_status",
                Map.of("orderId", "DH-42")
        )
);

return result
        .timeout(Duration.ofSeconds(3))
        .map(this::toOrderStatus)
        .onErrorMap(ex -> new OrderLookupException(
                "Không thể lấy thông tin đơn hàng", ex
        ));
```

Đoạn cuối thuộc một phương thức trả `Mono<OrderStatus>`; `toOrderStatus` và `OrderLookupException` là thành phần ứng dụng. Không thay `return result` bằng `result.block()` nếu đang xử lý trên Reactor event loop.

### 6.3. Đọc lỗi và kết quả đúng kiểu

| Phía đồng bộ | Phía bất đồng bộ |
|---|---|
| `Result x = client.callTool(req)` | `Mono<Result> x = client.callTool(req)` |
| Exception được ném tại lệnh gọi | Lỗi xuất hiện qua `onError` |
| Viết `try/catch` quanh lời gọi | Dùng `onErrorMap`, `onErrorResume` hoặc subscriber handler |
| Gọi tuần tự bằng các dòng Java | Ghép chuỗi bằng `flatMap`, `then`, `zip` khi thích hợp |
| Thread caller chờ request | Publisher có thể giải phóng I/O thread nếu implementation non-blocking |

Không nhầm lỗi nghiệp vụ do MCP tool trả với exception transport: một tool có thể trả result biểu thị lỗi thực thi theo schema của MCP dù JSON-RPC request thành công. Handler phải xử lý **cả trạng thái kết quả tool lẫn lỗi transport/protocol**.

## 7. Spring AI starter và cách chọn execution type

Ở các phiên bản Spring AI MCP starter có hỗ trợ lựa chọn kiểu thực thi, cấu hình `spring.ai.mcp.client.type` và `spring.ai.mcp.server.type` thường phân biệt `SYNC` và `ASYNC`. Cần xác minh tên property và loại bean từ tài liệu của phiên bản thực tế.

Ví dụ **MCP Client sync**:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

Ví dụ **chuyển client sang async** trong một profile cấu hình khác:

```yaml
spring:
  ai:
    mcp:
      client:
        type: ASYNC
```

Ví dụ **MCP Server async**, với starter và adapter hỗ trợ:

```yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
        type: ASYNC
```

Điều kiện bổ sung: chọn server starter stdio hay web, cấu hình endpoint, protocol revision và xác thực; sau đó xác minh bean thực sự được tạo. `type: ASYNC` không tự bật `MODERN`, không sửa một server legacy thành modern, không tạo tool provider và không biến callback Java blocking thành non-blocking.

**Kiểm tra trước khi đổi cấu hình:** giải quyết dependency từ Spring AI BOM, xem version MCP Java SDK, xác định bean/client/provider thuộc phiên bản đó và kiểm tra lifecycle. Đặc biệt, không trộn API builder của SDK mới với tài liệu Spring AI starter cũ.

## 8. Giới hạn khi ghép MCP với `ChatClient`

`ChatClient` phối hợp mô hình, tool schema và kết quả thực thi:

1. Ứng dụng cung cấp tools cho mô hình.
2. Mô hình đề nghị tool call.
3. Runtime dùng `ToolCallback` hoặc adapter để thực thi.
4. Kết quả trở về mô hình để tạo câu trả lời.

Không nên suy ra rằng **MCP Client async ⇒ toàn bộ `ChatClient` async**. Một đường đi có thể dùng callback đồng bộ và gọi `Mono.block()` trong adapter. `ChatClient.stream()` có thể stream nội dung mô hình nhưng tool callback vẫn thực thi blocking tùy implementation.

```mermaid
flowchart TD
    A["ChatClient"] --> T["ToolCallback"]
    T --> M{"Đường thực thi có reactive thật?"}
    M -->|"Có"| B["McpAsyncClient / Mono"]
    M -->|"Callback cần giá trị ngay"| C["Blocking boundary"]
    C --> D["McpSyncClient hoặc block()"]
    B --> E["Transport / Server"]
    D --> E
```

Với Spring AI, `ToolCallbackProvider`/MCP adapter có thể có loại sync và async riêng theo phiên bản. Hãy xem API mà ứng dụng thật dùng, cách cấu hình bean và nơi tool được đăng ký vào `ChatClient`. Kết nối MCP thành công nhưng mô hình không thấy tool thường là lỗi **tool discovery/wiring**, không nhất thiết là lỗi sync/async.

Một vòng tool calling do mô hình phát nhiều tool cũng không bảo đảm runtime chạy chúng song song. Nếu cần đảm bảo phối hợp các nguồn độc lập, có thể tổ chức một orchestration tool trong ứng dụng để chủ động gọi nhiều service và đưa một kết quả về mô hình, nhưng phải áp dụng giới hạn và quyền cho từng nguồn.

## 9. Phối hợp với Spring MVC và Spring WebFlux

### 9.1. Spring MVC và lời gọi sync

Trong mô hình MVC truyền thống, một worker thread có thể chờ `McpSyncClient` xử lý. Với traffic vừa phải, cách này thuận tiện. Tuy nhiên cần cấu hình timeout cho remote call, giới hạn thread pool và connection pool, và theo dõi số request đang chờ.

Spring MVC vẫn có hỗ trợ lập trình bất đồng bộ (như `DeferredResult` và `CompletableFuture` tùy API). Không phải chuyển tất cả endpoint sang WebFlux chỉ để dùng một async client.

### 9.2. Spring WebFlux: không chặn event loop

Một anti-pattern dễ mắc:

```java
Mono<OrderStatus> getOrderBad(String id) {
    return Mono.fromSupplier(
            () -> blockingGateway.getOrder(id)
    );
    // fromSupplier không tự chuyển lời gọi sang thread khác.
}
```

Khi subscription chạy trên event loop, đoạn trên có thể giữ event loop để chờ backend. Nếu bắt buộc dùng API blocking, chuyển nó sang scheduler phù hợp:

```java
Mono<OrderStatus> getOrderFromBlockingApi(String id) {
    return Mono.fromCallable(
                    () -> blockingGateway.getOrder(id)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(3));
}
```

`Schedulers.boundedElastic()` dành cho tác vụ blocking có giới hạn; nó không biến backend thành I/O non-blocking và bản thân scheduler có giới hạn thread/hàng đợi. Khi tải lớn, có thể cần scheduler riêng và bulkhead. Không đặt `Mono.just(blockingGateway.getOrder(id))` vì lời gọi blocking xảy ra **trước** khi Reactor nhận publisher.

Nếu đã có gateway reactive đúng nghĩa:

```java
Mono<OrderStatus> getOrderReactive(String id) {
    return asyncGateway.getOrder(id)
            .timeout(Duration.ofSeconds(3))
            .map(this::validateAndMap);
}
```

Kiểm tra toàn bộ đường backend: một phương thức trả `Mono` có thể vẫn chứa JDBC blocking nếu implementation không đúng. Dùng tracing hoặc công cụ phát hiện blocking phù hợp để xác minh thay vì nhìn tên method.

## 10. Nhiều tool đồng thời: concurrency, thứ tự và backpressure

Giả sử cần tra cứu 10 đơn hàng độc lập. Trong Reactor, `flatMap` cho phép phát các công việc tương lai đồng thời với ngưỡng:

```java
Flux<OrderStatus> fetchOrders(List<String> orderIds) {
    return Flux.fromIterable(orderIds)
            .flatMap(
                    id -> asyncGateway.getOrder(id)
                            .timeout(Duration.ofSeconds(3)),
                    4 // Tối đa bốn nguồn công việc in-flight.
            );
}
```

`flatMap` có thể phát kết quả theo **thứ tự hoàn thành**. Nếu cần giữ thứ tự đầu vào, xem `flatMapSequential` hoặc `concatMap`; mỗi lựa chọn có đánh đổi về buffer, thời gian chờ và khả năng đồng thời.

Các điểm giới hạn:

| Điểm giới hạn | Nguy cơ | Biện pháp |
|---|---|---|
| Runtime model/tool | Mô hình đề nghị quá nhiều tool calls | Giới hạn số vòng, số lệnh, allowlist |
| Client/transport | Quá nhiều kết nối, request tồn đọng | Giới hạn in-flight, connection pool, timeout |
| MCP Server | Quá tải process hoặc worker | Semaphore, queue có giới hạn, bulkhead |
| Backend DB/API | Rate limit, cạn DB connection | Quota, pool đúng kích thước, circuit breaker |
| Kết quả gửi vào mô hình | Response khổng lồ, lộ dữ liệu | Phân trang, lọc dữ liệu, giới hạn kích thước |

Backpressure trong Reactor kiểm soát cách publisher/subscriber yêu cầu dữ liệu theo Reactive Streams; nó **không tự đặt quota lên MCP Server**. Nếu một request đã gửi và server bắt đầu xử lý, việc subscription bị hủy không đồng nghĩa server lập tức ngừng công việc.

Với `stdio`, một MCP Server process có thể trở thành điểm nghẽn khi nhiều tool calls cùng đổ vào; với HTTP, pooling và số instance ảnh hưởng thông lượng. Async client không giải quyết được giới hạn ở một server chậm hoặc backend chỉ hỗ trợ tuần tự.

## 11. Timeout, lỗi và hủy yêu cầu

### 11.1. Nhiều deadline chồng lên nhau

Một request có thể đi qua:

```text
HTTP inbound -> ChatClient/ChatModel -> ToolCallback
             -> MCP Client/transport -> MCP Server -> REST/DB
```

Ngân sách thời gian cho toàn request phải tính cả mô hình và tất cả tool calls. Đừng để HTTP request cho người dùng hết hạn trước nhưng MCP transport vẫn đợi rất lâu. Cần đặt timeout ở transport, tool call, model và tổng request theo SLA.

```java
Mono<OrderStatus> getOrder(String id) {
    return asyncGateway.getOrder(id)
            .timeout(Duration.ofSeconds(3))
            .onErrorMap(
                    TimeoutException.class,
                    ex -> new OrderLookupTimeoutException(
                            "MCP tool quá hạn", ex
                    )
            );
}
```

`timeout` tạo tín hiệu lỗi và hủy subscription upstream theo ngữ nghĩa Reactor; nó **không chứng minh** MCP Server hoặc database đã dừng. Cần thiết kế theo giả định server có thể vẫn xử lý sau khi người dùng rời trang.

### 11.2. Retry có điều kiện

Một tool chỉ đọc có thể được retry khi lỗi mạng tạm thời, với backoff và số lần giới hạn. Không retry không điều kiện khi server trả lỗi quyền, lỗi validation hoặc protocol mismatch.

```java
return asyncGateway.getOrderReadOnly(id)
        .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                        .filter(this::isTransientError)
        )
        .timeout(Duration.ofSeconds(5));
```

Do `timeout` nằm sau `retryWhen`, thời gian giới hạn áp dụng cho chuỗi cả lần thử đầu và retry. Nếu đổi thứ tự operators, semantics timeout có thể thay đổi.

**Tool ghi** như tạo đơn, hoàn tiền hoặc gửi email cần idempotency key/operation ID hoặc cơ chế đối soát đáng tin cậy trước khi cho phép retry tự động. Khi client timeout sau khi server đã ghi thành công, gọi lại có thể tạo thao tác hai lần.

### 11.3. Cancellation không đồng nghĩa rollback

Một số revision MCP và SDK có cơ chế truyền thông báo hủy, nhưng việc hủy có tác dụng hay không phụ thuộc server, transport và backend. Không thiết kế quy tắc nghiệp vụ dựa trên giả định rằng người dùng đóng tab thì giao dịch backend sẽ được rollback.

## 12. Bảo mật khi công việc chuyển sang thread khác

Trong mã sync, ngữ cảnh người dùng đôi khi nằm trong `ThreadLocal`, `SecurityContextHolder` hoặc MDC. Khi code chuyển qua Reactor scheduler:

- Bước tiếp theo có thể chạy trên thread khác.
- `ThreadLocal` không tự bảo đảm truyền đúng cho mỗi subscription.
- Một singleton MCP Client có thể phục vụ nhiều request; **không** lưu access token theo user trong mutable field của singleton.
- Tool song song không được đọc nhầm danh tính, token hay dữ liệu của người dùng khác.

Ví dụ truyền ngữ cảnh nghiệp vụ tường minh:

```java
record OrderQuery(String orderId, String userId) {}

Mono<OrderStatus> lookup(OrderQuery query) {
    return gateway.getAuthorizedOrder(
            query.orderId(),
            query.userId()
    );
}
```

`userId` trong payload chỉ là dữ liệu, không phải bằng chứng xác thực: MCP Server/backend vẫn phải dựa trên danh tính đã kiểm chứng, token/claims và kiểm tra quyền truy cập từng đơn hàng. Với WebFlux/Spring Security, truyền ngữ cảnh bằng Reactor Context hoặc cơ chế xác thực theo request tương thích; kiểm thử đồng thời nhiều người dùng để phát hiện rò quyền.

Khi có nội dung tool/resource do bên ngoài trả về, coi nó là dữ liệu **không tin cậy về mặt chỉ thị**, không cho nó vượt chính sách hoặc thay đổi quyền thực thi tool trong `ChatClient`.

## 13. API sync/async phía MCP Server

MCP Server công bố tools, resources và prompts theo protocol. Phía Java có thể xây handler sync hoặc async (nếu SDK/starter hỗ trợ), nhưng hiệu năng cuối cùng phụ thuộc backend.

```java
// Interface nghiệp vụ minh họa, không phải chữ ký MCP SDK chính thức.
interface OrderService {
    OrderStatus getOrderBlocking(String id, UserPrincipal principal);
    Mono<OrderStatus> getOrderAsync(String id, UserPrincipal principal);
}
```

Nếu MCP Server async gọi `getOrderBlocking` trên event loop, vẫn có nguy cơ nghẽn. Nếu MCP Server sync gọi `getOrderAsync(...).block()`, server vẫn chờ một kết quả. Chọn cách này có thể hợp lệ với worker thread riêng nhưng phải có timeout và giới hạn concurrency.

Business logic cập nhật cùng một đơn hàng cần transaction hoặc optimistic locking, không nên trông chờ transport chạy tuần tự để bảo đảm dữ liệu. Tool có tác dụng phụ phải thực hiện validation và authorization tại server/backend.

## 14. Transport ảnh hưởng hiệu năng và lifecycle

### 14.1. stdio

- MCP Client thường quản lý một tiến trình server, trao đổi thông điệp qua stdin/stdout.
- Không ghi log, stack trace hoặc Spring banner vào stdout dùng cho protocol.
- Cần xử lý process exit, restart, stderr, timeout và quyền hệ điều hành.
- Một process bị kẹt bởi handler blocking có thể làm chậm các lời gọi khác, dù client dùng async.

### 14.2. HTTP / Streamable HTTP

- Phù hợp khi MCP Client và Server chạy trên các máy/container khác nhau.
- Cần TLS, xác thực, endpoint đúng, connection pooling và giới hạn concurrent requests.
- Async HTTP có thể tận dụng I/O non-blocking nhưng **không chứng minh** logic tool là async.
- Legacy Streamable HTTP, cách chạy stateless của legacy và protocol modern là những khái niệm khác nhau; phải đối chiếu revision thực tế.

**Transport hỗ trợ streaming** khác với **McpAsyncClient**; một bên là cơ chế truyền thông điệp, một bên là contract sử dụng API của caller.

## 15. Kiểm thử đúng kết quả, đúng luồng và đúng giới hạn

| Nhóm kiểm thử | Ca thử | Dấu hiệu đạt |
|---|---|---|
| Tool bình thường | `tools/list` và `tools/call` trên MCP fixture | Schema và dữ liệu đúng |
| Async lười thực thi | Tạo Publisher rồi subscribe trong test | Yêu cầu bắt đầu tại lifecycle được mong đợi |
| WebFlux blocking | Mô phỏng backend sync chậm | Event loop không bị giữ bởi blocking I/O |
| Concurrency | 20 request qua giới hạn `flatMap(..., 4)` | In-flight không vượt 4 |
| Thứ tự | Server trả theo thứ tự đảo ngược | Kết quả gắn đúng ID, không ghép sai |
| Timeout | Server/Mono không trả | Báo lỗi quá hạn trong ngân sách |
| Retry | Thao tác chỉ đọc lỗi tạm thời | Retry có giới hạn, không retry lỗi 403 |
| Cancellation | Client hủy subscription | Không giả định remote đã dừng; ghi trạng thái rõ |
| Side effect | Gửi hai request cùng operation ID | Không tạo tác dụng phụ trùng nếu yêu cầu idempotency |
| Security | Hai tài khoản gọi đồng thời | Không lộ token hay đơn hàng chéo |
| `ChatClient` | Model phát tool call đúng | Callback thực sự gọi MCP; phản hồi không bịa khi lỗi |

Ví dụ dùng Reactor Test cho timeout:

```java
@Test
void reportsTimeoutForUnresponsiveTool() {
    Mono<OrderStatus> result = Mono.<OrderStatus>never()
            .timeout(Duration.ofMillis(100));

    StepVerifier.create(result)
            .expectError(TimeoutException.class)
            .verify();
}
```

Ở test thật, thay `Mono.never()` bằng fake MCP gateway chủ động không trả hoặc fixture server chậm. Cần kiểm tra thêm mapping lỗi của ứng dụng và việc đóng tài nguyên sau test; không dùng model API trả phí và dữ liệu production trong unit/integration test mặc định.

Với hệ thống đang vận hành, đo latency của model, client, transport, server và downstream riêng; ghi số request in-flight, timeout, queue, retries, cancellation và circuit breaker. Tránh log token, prompt nhạy cảm hay dữ liệu khách hàng.

## 16. Bài thực hành: phối hợp một nguồn async và một nguồn blocking

**Tình huống:** `support-assistant` chạy Spring WebFlux. Để trả lời, ứng dụng cần truy vấn MCP order service (async) và repository chính sách dùng JDBC blocking. Hai nguồn độc lập và phải trả tổng kết trong SLA.

**Phương án dễ làm nghẽn event loop:**

```java
Mono<Summary> buildSummaryBad(String id) {
    return Mono.just(
            summarize(
                    blockingMcpGateway.getOrder(id),
                    jdbcPolicyRepository.getPolicy(id)
            )
    );
}
```

Cả hai lời gọi blocking thực thi trước khi tạo `Mono`. Nếu controller chạy trên Netty event loop, hệ thống có thể nghẽn khi concurrent requests tăng.

**Phương án phối hợp có kiểm soát:**

```java
Mono<Summary> buildSummary(String id) {
    Mono<OrderStatus> order = asyncMcpGateway.getOrder(id)
            .timeout(Duration.ofSeconds(2));

    Mono<Policy> policy = Mono.fromCallable(
                    () -> jdbcPolicyRepository.getPolicy(id)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .timeout(Duration.ofSeconds(2));

    return Mono.zip(order, policy)
            .map(tuple -> summarize(tuple.getT1(), tuple.getT2()))
            .timeout(Duration.ofSeconds(3));
}
```

`Mono.zip` kết hợp hai Publisher độc lập khi cả hai có kết quả; nếu một nguồn lỗi, operator mặc định phát lỗi thay vì giả định dữ liệu còn thiếu. Một backend blocking vẫn chiếm thread trong boundedElastic, nên cần đo kích thước pool và giới hạn số lời gọi đồng thời.

Để hoàn thiện bài thực hành, hãy bổ sung logic:

1. Chỉ dùng dữ liệu trả về từ nguồn được cấp quyền; kiểm tra xác thực ở MCP Server/backend.
2. Giới hạn số lần gọi `buildSummary` và request in-flight tới repository.
3. Với lỗi ở một nguồn, trả thông báo **không đủ thông tin** hoặc kết quả một phần có đánh dấu nguồn chưa kiểm chứng.
4. Đặt deadline toàn request bao gồm cả thời gian `ChatClient` gửi tool result trở lại mô hình.
5. Thử lỗi timeout, sai schema, thiếu quyền, server rớt mạng, user cancel và gọi liên tiếp cùng một đơn.

## 17. Sai lầm thường gặp

**“Đổi client sang ASYNC thì toàn bộ chatbot non-blocking.”** Phải kiểm tra `ChatClient`, `ToolCallback`/adapter, transport và cả backend. Một lời gọi `block()` vẫn là blocking boundary.

**“WebFlux không thể bị chặn.”** JDBC, SDK sync hoặc `Thread.sleep` trong event loop có thể chặn nó. Offload tác vụ blocking hoặc dùng driver phù hợp.

**“Có Flux thì tự có giới hạn request ở server.”** Reactive backpressure không thay quota, concurrency cap và rate limit ở MCP Server/backend.

**“Client timeout nghĩa là tool ghi đã hủy.”** Remote có thể tiếp tục thực thi. Dùng idempotency và cơ chế đối soát kết quả.

**“Sync client chỉ dùng với sync server.”** Kiểu thực thi Java của hai phía độc lập. Tương thích MCP phụ thuộc protocol revision, transport, schema, capabilities và quyền.

**“Async luôn giảm latency.”** Async chủ yếu giảm chiếm dụng thread khi chờ I/O và cho phép phối hợp công việc độc lập. Thời gian một backend đơn lẻ có thể không thay đổi.

## 18. Checklist lựa chọn execution model

- [ ] Tôi biết bottleneck thực sự: model, network I/O, thread, CPU, DB hay MCP Server.
- [ ] Tôi phân biệt sync/async, blocking/non-blocking, transport và revision.
- [ ] Tôi kiểm tra Spring AI BOM, MCP Java SDK version và các class/provider được tạo thực tế.
- [ ] Tôi xác minh đường `ChatClient` → callback → MCP Client có hay không có blocking boundary.
- [ ] WebFlux không gọi blocking I/O trên event loop; nếu offload thì có scheduler giới hạn.
- [ ] Có timeout từng chặng, deadline tổng, giới hạn in-flight và kích thước kết quả.
- [ ] Retry được phép theo lỗi cụ thể; tool ghi có idempotency nếu cần.
- [ ] Cancellation, quyền truy cập và context theo người dùng được xử lý xuyên các thread.
- [ ] Test bao phủ tools/resources/prompts liên quan, sai schema, network error, concurrency và thiếu quyền.
- [ ] Tracing/metrics đủ phân biệt chậm tại model, MCP Client, transport, server hay backend.

## Kết luận

Trong `SPRING_AI_MCP`, **đồng bộ hay bất đồng bộ là lựa chọn về cách mã Java chờ và phối hợp công việc**, độc lập với transport và giao thức MCP. Sync phù hợp khi đường gọi ngắn, ít đồng thời hoặc backend vốn blocking. Async thích hợp khi cần quản lý nhiều I/O và giảm việc giữ thread, với điều kiện các lớp từ `ChatClient` đến MCP Server được kiểm tra thực tế. Dù chọn kiểu nào, hệ thống vẫn cần quyền truy cập đúng, giới hạn tài nguyên, timeout rõ ràng, xử lý lỗi và idempotency cho thao tác có tác dụng phụ.

### Tài liệu đối chiếu

- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/) — API sync/async và lifecycle.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html) — tích hợp MCP trong Spring AI.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html) — kiểu client, transport và kết nối.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html) — chế độ server và khả năng công bố.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html) — cách runtime gọi tool.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/) — `Mono`, `Flux`, schedulers, concurrency và backpressure.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/) — hợp đồng giao thức và thay đổi theo revision.
