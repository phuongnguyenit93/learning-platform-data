# Xử lý timeout, cancellation và mất kết nối theo từng giao thức

## 1. Bài toán: client báo timeout, server có còn xử lý không?

Order Service gửi yêu cầu giữ hàng sang Inventory. Sau 500 ms, HTTP client báo timeout. Một bài kiểm thử chỉ xác nhận exception `TimeoutException` rồi kết luận Inventory chưa tạo reservation. Trong thực tế, Inventory có thể đã nhận request, commit reservation và chỉ bị mất response trên đường trả về. Retry với một idempotency key mới có thể giữ hàng hai lần.

Một tình huống khác: consumer Kafka ngừng nhận message vì broker mất kết nối; lập trình viên gọi việc đó là “request bị cancel”, trong khi Kafka không có request/response lifecycle giống HTTP. Khi consumer kết nối lại, message có thể được giao lại theo offset đã commit, kể cả sau khi business transaction xử lý xong. Hoặc một gRPC streaming client hết deadline: phía client thấy `DEADLINE_EXCEEDED`, nhưng server handler vẫn có thể tiếp tục làm việc nếu code không quan sát cancellation.

Ba tình huống dùng các từ **timeout, cancellation, mất kết nối** nhưng có semantics và bằng chứng kiểm thử rất khác nhau.

Bài học này thuộc chương **Giao thức dịch vụ** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Phạm vi module là thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và dependency bên ngoài; thực hành **JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** nhằm xây dựng suite ổn định trên CI.

Sau bài, bạn có thể:

- Phân biệt **deadline/timeout của người gọi**, **cancellation signal**, **disconnect transport** và **business effect đã commit**.
- So sánh semantics của HTTP/1.1, HTTP/2, gRPC unary/streaming, SSE, WebSocket, Kafka, AMQP, PostgreSQL và Redis.
- Xác định đúng điểm kiểm thử: client error/status, server receipt, server cancellation hook, broker acknowledgement, consumer processing hay database commit.
- Tạo fault timeout, connection reset, TLS failure, dropped response và broker disconnect có kiểm soát bằng test server, Testcontainers hoặc fault proxy.
- Kiểm tra retry, idempotency, transaction, resource cleanup và kết quả cuối sau khi một bên đã ngừng chờ.
- Thiết kế ma trận kiểm thử và fixture không flaky trên CI, không lấy `Thread.sleep` hoặc mock invocation làm bằng chứng end-to-end.

**Thông điệp cốt lõi:** *client không còn chờ* khác với *server đã dừng xử lý*; *socket đã đóng* khác với *business transaction rollback*; và *message chưa được xác nhận* khác với *message chưa từng được xử lý*.

## 2. Ví dụ xuyên suốt: Order, Inventory và các ranh giới

Hệ thống Order có một workflow:

1. HTTP client gọi `POST /orders`.
2. Order API ghi `orders` và `outbox_events` vào PostgreSQL trong cùng transaction.
3. Outbox publisher gửi `order.created` tới Kafka.
4. Reservation consumer nhận event và gọi Inventory qua HTTP hoặc gRPC.
5. Inventory ghi reservation, trả kết quả.
6. Consumer commit order thành `CONFIRMED` hoặc `REJECTED`, và ghi idempotency/inbox marker nếu thiết kế dùng.
7. Client theo dõi tiến độ qua `GET /orders/{id}`, SSE hoặc WebSocket.

```mermaid
flowchart LR
    C["HTTP caller"] --> API["Order API"]
    API --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> K[("Kafka")]
    K --> CON["Reservation consumer"]
    CON --> GW["HTTP/gRPC Inventory client"]
    GW --> INV["Inventory service"]
    CON --> DB
    API --> STREAM["SSE/WebSocket progress"]
    STREAM --> C
```

Mỗi đường có tình huống “bên kia biến mất” khác nhau:

| Ranh giới | Ai phát hiện lỗi? | Tác động mặc định cần xem xét |
| --- | --- | --- |
| HTTP client → Order API | Client, gateway hoặc server | Không nhận response không suy ra Order chưa commit |
| HTTP/gRPC → Inventory | Client, server, proxy | Deadline/cancel không tự rollback reservation |
| Outbox publisher → Kafka | Producer callback/future/transaction coordinator | Ack không tới có thể khiến outcome produce chưa rõ |
| Kafka → consumer | Poll/heartbeat/group coordinator | Uncommitted offset có thể dẫn đến redelivery |
| Consumer → PostgreSQL | Transaction manager/driver | Rollback chỉ áp cho DB transaction tương ứng |
| SSE/WebSocket → UI | Client/server/transport | Stream dừng không chứng minh workflow ngừng |
| Service → Redis cache | Redis client/pool | Command timeout có thể đi kèm side effect đã được Redis xử lý |

Không có một `@Timeout` hoặc một `try/catch` đủ để kiểm chứng tất cả các ranh giới này.

## 3. Bốn trạng thái cần gọi đúng tên

### 3.1. Timeout: giới hạn thời gian quan sát

Một timeout có thể do **client**, **proxy/gateway**, **server**, **broker**, **database** hoặc **JUnit test harness** áp đặt. Khi thời gian hết, phần mềm có thể ném lỗi, đóng connection, gửi tín hiệu hủy, hoặc chỉ ngừng chờ kết quả. Điều xảy ra với công việc **đang chạy ở nơi khác** phải được kiểm chứng riêng.

Ví dụ `future.get(2, TimeUnit.SECONDS)` hết hạn chỉ cho biết thread gọi đã chờ quá hai giây; nó **không tự cancel future** và không chứng minh HTTP/Kafka write đã dừng. `Mono.timeout(Duration.ofSeconds(2))` có thể cancel subscription upstream khi hết hạn, nhưng cancellation của publisher chưa đồng nghĩa remote provider rollback.

### 3.2. Cancellation: yêu cầu không cần kết quả nữa

Cancellation thường xuất phát từ subscriber/caller và truyền **ngược chiều** luồng công việc. Trong Reactor, `cancel()` là tín hiệu Reactive Streams từ subscriber lên publisher, **không phải** `onComplete` hay `onError` được gửi xuống downstream. Trong gRPC, hủy RPC là trạng thái riêng; phía server có thể quan sát context cancellation. Trong WebSocket, đóng session thường dùng close handshake. Trong Kafka, bỏ một subscription/đóng consumer không giống `cancel` một message đã xử lý.

### 3.3. Mất kết nối: lỗi ở tầng transport

TCP reset, EOF, TLS handshake failure, DNS lookup failure, broker disconnection và connection pool exhaustion không giống một response HTTP status. Nếu không có response được decode, bạn không thể assert `HTTP 503` chỉ vì server unreachable. Có những tình huống **request đã tới server nhưng response mất**; đây là nguồn gốc của uncertain outcomes.

### 3.4. Business outcome: trạng thái bền vững cuối

Một reservation được ghi vào Inventory DB, một order đã commit PostgreSQL, một Kafka message được broker nhận, hoặc một event đã được consumer xử lý đều là **mốc độc lập** với tín hiệu lỗi phía client. Muốn khẳng định “không có tác dụng phụ”, cần quan sát business state hoặc durable record từ ranh giới phù hợp.

### 3.5. Ma trận phân biệt

| Hiện tượng | Có thể thấy ở phía client | Phía server/provider có thể thế nào? | Kết luận được phép |
| --- | --- | --- | --- |
| Client timeout trước khi mở socket | Connection/timeout error | Chưa nhận request đó | Không có HTTP request tại đích, nhưng cần xác nhận nơi đo |
| Client timeout sau khi gửi request | Timeout error | Có thể xử lý và commit | Outcome chưa rõ |
| Client cancel subscription | Cancellation phía client | Có thể thấy disconnect/cancel, hoặc vẫn xử lý | Chỉ biết caller dừng quan sát |
| TCP reset giữa response | I/O error | Có thể đã commit | Cần idempotency/reconciliation |
| Server trả HTTP 503 | Response 503 | Đã nhận/đã phản hồi HTTP | Có server response; chưa biết transaction khác |
| gRPC trả DEADLINE_EXCEEDED | RPC status error | Handler có thể đã nhận/hết deadline | Không tự suy rollback |
| Kafka producer future timeout | Chờ ack quá hạn | Broker có thể đã nhận, hoặc chưa | Không mặc định “message chưa được publish” |
| Kafka consumer mất session | Rebalance/disconnect | DB processing có thể đã commit | Redelivery tùy offset/ack |

## 4. Bản đồ giao thức: timeout và hủy khác nhau ở đâu?

| Giao thức/cách tương tác | Timeout/deadline thường dùng | Cancellation/đóng | Mất kết nối và recovery |
| --- | --- | --- | --- |
| HTTP/1.1 REST | Connect, response/read, gateway timeout, application deadline | Đóng socket hoặc client hủy future/publisher | TCP FIN/RST, retry với idempotency |
| HTTP/2 | Stream/request deadline, connection idle timeout | `RST_STREAM` có thể hủy một stream; connection có nhiều streams | `GOAWAY`, connection reset, retry/resumption theo client/protocol |
| gRPC unary | Deadline của RPC, propagated budget nếu cấu hình | gRPC cancellation/context status | `CANCELLED`, `DEADLINE_EXCEEDED`, `UNAVAILABLE`; status/cause tùy phía |
| gRPC streaming | Deadline của call, heartbeat/keepalive theo config | Cancel call/stream; observer lifecycle | Stream kết thúc/lỗi, application-level resume token nếu có |
| SSE | HTTP connect/idle/read timeout, heartbeat | Client đóng subscription/HTTP stream | Browser/client có thể reconnect; `Last-Event-ID` nếu server hỗ trợ |
| WebSocket | Handshake timeout, ping/pong/idle/application deadline | Close handshake, close codes | TCP drop, reconnect theo application protocol |
| Kafka producer | Request timeout, delivery timeout, metadata/connection timeout | Future cancellation không bảo đảm broker write bị thu hồi | Producer reconnect/retry; ack ambiguity |
| Kafka consumer | Poll/heartbeat/session timeouts | Stop polling/close, partition revoke | Group rebalance, replay theo committed offsets |
| AMQP/RabbitMQ | Connection/heartbeat/publisher confirm timeout | Cancel consumer subscription, ack/nack delivery | Channel/connection close, unacked deliveries có thể requeue |
| PostgreSQL/JDBC | Connect, statement, lock, transaction timeout | Cancel statement/query khi driver/server hỗ trợ | Connection invalidation, transaction rollback/commit outcome cần xác minh |
| Redis | Connect, socket command timeout | Client ngừng chờ/đóng connection | Command có thể đã được server áp dụng; retry write phải xét semantics |

**Đọc bảng đúng cách:** không phải giao thức nào cũng có “cancel” tương đương. Kafka `consumer.close()` không thu hồi một business effect đã commit; gRPC cancellation có thể báo trực tiếp vào server handler; SSE chỉ là HTTP stream một chiều; WebSocket có close handshake riêng.

## 5. Thiết kế deadline theo từng lớp, tránh timeout lồng nhau

Một request đi qua nhiều hop có thể có **nhiều đồng hồ**:

```mermaid
flowchart LR
    U["User/client deadline"] --> GW["Gateway timeout"]
    GW --> API["Order API budget"]
    API --> HTTP["Inventory client timeout"]
    HTTP --> PROV["Inventory server deadline"]
    API --> DB["PostgreSQL statement timeout"]
    API --> K["Kafka send/ack deadline"]
```

Ví dụ minh họa:

| Tầng | Deadline/budget |
| --- | ---: |
| Client chờ synchronous response | 4 giây |
| API gateway | 3,5 giây |
| Order handler | 3 giây |
| Inventory overall retry budget | 2 giây |
| Mỗi Inventory HTTP attempt | 500 ms |
| PostgreSQL statement timeout | 800 ms |

Nếu HTTP client có `3 attempts × 500ms` và backoff `200ms + 400ms`, riêng tầng outbound có thể mất **2,1 giây** cộng overhead, vượt budget 2 giây. Retry policy cần xét deadline còn lại; không chỉ áp `maxAttempts`.

### 5.1. Phân biệt per-attempt và overall timeout

\[
T_{\text{logical-operation}}
\approx \sum_{j=1}^{N} T_{\text{attempt},j}
+ \sum_{j=1}^{N-1} T_{\text{backoff},j}
\]

Đây là cách ước lượng, không phải đo thật: DNS, TLS handshake, connection pool, queue, jitter và thread scheduling làm tổng khác. Kiểm thử nên assert **operation không vượt deadline chấp nhận được** với sai số hợp lý và xác minh không có retry mới sau khi hết budget.

### 5.2. Deadline propagation phải kiểm chứng qua boundary

Nếu API nhận một deadline và gọi gRPC, gRPC stub có thể được cấu hình `withDeadlineAfter(...)` theo **remaining budget**. Nhưng nếu API không truyền deadline, downstream có thể tiếp tục xử lý lâu sau khi client upstream đã rời đi. Với HTTP, có thể truyền một header deadline/correlation theo **hợp đồng riêng**, không coi đó là hành vi HTTP mặc định. Test phải kiểm tra outbound header/metadata và deadline có thực sự được áp dụng.

### 5.3. Unit test policy trước, integration test transport sau

Tính toán deadline/backoff/jitter là logic phù hợp cho unit test với clock giả. Kết nối TCP, gRPC deadline status, Kafka session/offset và PostgreSQL statement cancellation cần integration tests phù hợp; virtual time **không làm socket hoặc Docker chạy nhanh hơn**.

## 6. Quan sát bằng chứng ở ít nhất ba ranh giới

Khi test một lỗi timeout/cancellation, một counter duy nhất thường không đủ. Hãy xác định:

1. **Client boundary:** exception/status, deadline, attempt count, cancellation.
2. **Transport/server boundary:** server có nhận request/frame/record không, connection/stream có đóng không?
3. **Durable business boundary:** database/broker/provider có tạo effect hay đã commit chưa?

Ví dụ với Inventory HTTP:

```text
operationKey = reserve:order-42
clientAttempts = 2
inventoryHttpRequestsReceived = 2
inventoryReservationsCommitted = 1
clientResult = TIMEOUT
```

Đây có thể là kết quả **hợp lệ của một provider idempotent**: client timeout nhưng Inventory đã giữ hàng một lần. Nếu test chỉ assert `expectError(TimeoutException.class)`, nó không bảo vệ invariant “không được giữ hai lần”.

### 6.1. Correlation ID và idempotency key không cùng mục đích

- **Correlation ID:** nối logs/traces của một workflow qua HTTP/Kafka/gRPC; có thể khác giữa các attempts nhưng phải link được.
- **Idempotency key:** định danh **một operation nghiệp vụ** để duplicate attempts không tạo duplicate business effects; phải ổn định khi retry/redelivery.
- **Event ID:** định danh một message/event để consumer dedupe; cùng event có thể được giao lại.
- **Request/attempt ID:** phân biệt các lần thử vận chuyển; dùng để đếm/thời gian/fault injection.

Đừng dùng random idempotency key mới trên mỗi HTTP retry. Cũng đừng lấy correlation ID chứa user token hoặc PII làm metric label.

## 7. HTTP REST: status response, transport error và outcome chưa rõ

Trong HTTP/1.1 hoặc HTTP/2 REST, client có thể gặp ba nhóm kết quả:

- **Có HTTP response:** 200/201/400/429/503/504...; status/body phản ánh response mà server/gateway gửi theo hợp đồng.
- **Không có response hợp lệ:** DNS/TCP/TLS failure, connection closed/reset, read timeout trước khi nhận response hoàn chỉnh.
- **Caller chủ động hủy:** cancel subscription/future, đóng socket hoặc hết deadline ở API layer; server có thể đã nhận request.

### 7.1. HTTP 408 và 504 không phải mọi timeout

`408 Request Timeout` là **HTTP status** do server gửi khi không nhận request đầy đủ theo điều kiện của nó; `504 Gateway Timeout` là status từ gateway/proxy khi upstream không trả kịp. Cả hai khác với một client-side `java.net.SocketTimeoutException`, Reactor `TimeoutException` hoặc kết nối bị reset không có HTTP response.

Một số reverse proxies ghi mã **499** trong access log để mô tả client đóng kết nối sớm; đó không phải status chuẩn mà browser nhất thiết nhận. Không viết assertion client nhận HTTP 499 chỉ vì log gateway có 499.

### 7.2. Server có thể hoàn thành sau khi client ngừng chờ

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant GW as Gateway / socket
    participant S as Inventory service
    participant D as Inventory DB
    C->>GW: POST /reservations (key=K)
    GW->>S: Forward request
    S->>D: BEGIN + create reservation
    D-->>S: COMMIT OK
    Note over C,GW: Client read timeout
    C--xGW: Close/cancel waiting
    S-->>GW: 201 response (client already gone)
    C->>GW: Retry POST with same K
    GW->>S: Forward retry
    S->>D: Find existing reservation by K
    S-->>C: Same result / defined duplicate policy
```

**Bài test phù hợp:** stub hoặc provider test double nhận request đầu, tạo một effect có thể quan sát **trước khi trì hoãn response**, để client timeout rồi retry với **cùng key**. Assert hai request arrivals và chỉ một business effect trong stateful provider test; WireMock response sequence đơn thuần chỉ chứng minh client gửi đúng key, không tự chứng minh Inventory implementation thực sự dedupe.

### 7.3. Tác động của HTTP methods

`GET`, `PUT`, `DELETE` có semantics idempotency ở mức giao thức HTTP theo định nghĩa, nhưng điều đó không có nghĩa mỗi implementation không có side effect gián tiếp hoặc mọi thao tác đều retry an toàn với mọi trạng thái. `POST` thường không idempotent theo mặc định; nếu retry một write, cần explicit idempotency/reconciliation policy. Một 503 ngay từ proxy trước khi forward khác 503 do Inventory trả **sau khi** cố ghi DB.

## 8. WebClient integration test: server nhận request nhưng client timeout

Với Spring WebFlux `WebClient`, có ít nhất hai loại timeout cần phân biệt:

- `HttpClient.responseTimeout(...)` của Reactor Netty áp **timeout ở tầng HTTP transport/response** theo cấu hình connector.
- `Mono.timeout(...)` là **Reactor operator** hết hạn khi publisher không phát tín hiệu đúng hạn, có thể cancel upstream.

Chúng có thể ném các exception/cause khác nhau. Nếu cả hai được cấu hình ở cùng thời điểm, test phải biết timeout nào đang thắng.

### 8.1. Test WireMock qua socket thật

```java
class InventoryHttpTimeoutIT {
    WireMockServer inventory;
    WebClient client;

    @BeforeEach
    void startStub() {
        inventory = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        inventory.start();

        HttpClient netty = HttpClient.create()
            .responseTimeout(Duration.ofMillis(250));
        client = WebClient.builder()
            .baseUrl(inventory.baseUrl())
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }

    @AfterEach
    void stopStub() {
        if (inventory != null) inventory.stop();
    }

    @Test
    void givenSlowResponse_whenPosting_thenClientTimesOutAfterServerReceipt() {
        inventory.stubFor(
            post(urlEqualTo("/reservations"))
                .willReturn(
                    aResponse()
                        .withStatus(201)
                        .withFixedDelay(1200)
                        .withBody("""
                            {"reservationId":"res-1"}
                            """)
                )
        );

        String key = "reserve-" + UUID.randomUUID();
        Mono<String> call = client.post()
            .uri("/reservations")
            .header("Idempotency-Key", key)
            .bodyValue(Map.of(
                "orderId", "it-order-1",
                "sku", "BOOK-001",
                "quantity", 2
            ))
            .retrieve()
            .bodyToMono(String.class);

        StepVerifier.create(call)
            .expectErrorMatches(error ->
                error instanceof WebClientRequestException
                || error.getCause() instanceof IOException
            )
            .verify(Duration.ofSeconds(5));

        inventory.verify(
            1,
            postRequestedFor(urlEqualTo("/reservations"))
                .withHeader("Idempotency-Key", equalTo(key))
        );
    }
}
```

Đây là ví dụ dùng WireMock, Spring WebClient, Reactor Netty, StepVerifier và JUnit 5. Kiểu exception cụ thể/cause chain có thể khác theo connector/version, nên trong production-grade test nên chuẩn hóa thành một **domain transport timeout error**, rồi assert phân loại ổn định. Lời gọi journal `verify(1)` chứng minh request đã **tới WireMock**, không chứng minh Inventory production đã commit.

**Tính ổn định CI:** delay 1200 ms và client timeout 250 ms là thông số minh họa có biên tương đối rộng, nhưng trên máy cực chậm request có thể chưa tới server khi timeout/reconnection xảy ra. Có thể dùng một test server có request-received barrier rồi mới trì hoãn response để tạo race chính xác. Tránh dùng `Thread.sleep` trong thread test làm cách đồng bộ duy nhất.

### 8.2. Kiểm tra cancellation của WebClient

```java
AtomicBoolean cancelled = new AtomicBoolean();
Mono<String> flow = client.get()
    .uri("/slow")
    .retrieve()
    .bodyToMono(String.class)
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            cancelled.set(true);
        }
    });

StepVerifier.create(flow)
    .thenCancel()
    .verify(Duration.ofSeconds(3));
```

Code trên minh họa **cancellation phía Reactor subscriber**, không chứng minh request đã được gửi tới server (cancel có thể xảy ra trước khi connect), cũng chưa chứng minh server đã đóng resource. Muốn kiểm thử server-side cleanup, cần barrier cho “request started/stream opened”, server-side cancellation/disconnect observable và chờ bounded cleanup completion.

### 8.3. Phân biệt lỗi theo tầng

| Tình huống | Mock server nhận request? | Client quan sát |
| --- | --- | --- |
| HTTP response 503 | Có | HTTP status/response exception |
| Read timeout sau request | Có thể có | Connector timeout/transport error |
| `Mono.timeout` khi upstream chưa emit | Có thể có hoặc chưa | Operator `TimeoutException`, upstream cancel |
| Connection refused | Không | Connect/transport error, không có HTTP status |
| TLS hostname/trust mismatch | Thường không có HTTP request được parse | TLS handshake error |
| Client cancel trước connect | Không | Subscription cancellation, không có HTTP response |

## 9. HTTP/2: hủy stream không đồng nghĩa đóng cả connection

HTTP/2 multiplex nhiều streams trên một TCP/TLS connection. Khi một request/stream bị hủy, client hoặc server có thể dùng frame `RST_STREAM` cho **stream đó**; các streams khác trên connection có thể tiếp tục. Khi endpoint gửi `GOAWAY`, nó báo trạng thái connection/shutdown và thông tin streams đã được xử lý ở mức giao thức.

### 9.1. Đừng đếm TCP connections để suy ra số requests

Một connection HTTP/2 có thể phục vụ nhiều requests đồng thời. Nếu test thấy một TCP connection nhưng ba stream attempts, không có mâu thuẫn. Đếm **HTTP requests/streams** bằng server instrumentation; dùng wire-level frame capture chỉ khi thực sự kiểm tra HTTP/2 transport protocol.

### 9.2. Connection reset vs stream reset

| Fault | Phạm vi | Ảnh hưởng có thể xảy ra |
| --- | --- | --- |
| `RST_STREAM` | Một HTTP/2 stream | RPC/request đó kết thúc, streams khác có thể sống |
| `GOAWAY` | Một HTTP/2 connection | Client cần dừng tạo streams mới và quyết định reconnect/retry theo policy |
| TCP reset | Cả underlying connection | Nhiều in-flight streams có thể bị ảnh hưởng |
| Idle timeout | Connection hoặc stream tùy proxy | Client có thể reconnect; streaming cần heartbeat |

Một integration test sử dụng HTTP/1.1-only WireMock không chứng minh được semantics `RST_STREAM`/GOAWAY. Khi mục tiêu là HTTP/2, cần server/client đã bật HTTP/2 và công cụ fault injection hoặc frame/protocol observability phù hợp. Không tự gán “HTTP/2 cancellation pass” dựa trên `WebClient.thenCancel()` của HTTP/1.1 test.

### 9.3. Khi client hủy, server có thể vẫn ghi database

Kể cả khi `RST_STREAM` tới server, HTTP handler có thể đã gọi database và commit. Nếu business operation có idempotency key, retry trên connection khác phải đối soát cùng operation. Để chứng minh tác vụ không ghi sau cancel, cần một **server implementation** có cancellation-aware logic/transaction boundary và test committed state, không chỉ assert frame hủy.

## 10. Server-Sent Events (SSE): client rời stream nhưng workflow vẫn sống

SSE dùng một **HTTP response dạng luồng một chiều** từ server tới client, thường với `Content-Type: text/event-stream`. Khi client ngừng đọc, mất kết nối hoặc cancel subscription, server thường nhận disconnect qua HTTP stack; điều này **không tự yêu cầu** Order workflow dừng tạo order, ghi PostgreSQL hay xử lý Kafka.

```text
GET /orders/42/events
Accept: text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream

id: evt-101
event: order-progress
data: {"status":"PENDING"}

id: evt-102
event: order-progress
data: {"status":"CONFIRMED"}
```

### 10.1. Cancellation và server resource cleanup

Nếu server lưu một subscription, một cursor hoặc listener cho từng SSE client, khi client disconnect cần dọn tài nguyên. Với WebFlux:

```java
@GetMapping(
    path = "/orders/{id}/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
Flux<ServerSentEvent<String>> events(@PathVariable UUID id) {
    return orderEvents.stream(id)
        .map(event ->
            ServerSentEvent.<String>builder()
                .id(event.id())
                .event("order-progress")
                .data(event.status())
                .build()
        )
        .doFinally(signal -> streamMetrics.recordClosed(id, signal));
}
```

`orderEvents` và `streamMetrics` là collaborators minh họa. `doFinally` chạy khi subscription complete/error/cancel ở pipeline đó; tùy HTTP stack và network timing, server có thể phát hiện disconnect trễ. Metrics chỉ được cập nhật khi pipeline thật sự kết thúc, không phải ngay khi client gọi `cancel`.

### 10.2. Kiểm thử SSE qua HTTP server thật

```java
@Test
void givenSseStream_whenClientReadsTwoEvents_thenCancels() {
    FluxExchangeResult<ServerSentEvent<String>> response =
        webTestClient.get()
            .uri("/orders/{id}/events", orderId)
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(
                new ParameterizedTypeReference<ServerSentEvent<String>>() {}
            );

    StepVerifier.create(response.getResponseBody())
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("PENDING"))
        .assertNext(event ->
            assertThat(event.data()).isEqualTo("CONFIRMED"))
        .thenCancel()
        .verify(Duration.ofSeconds(5));

    await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(streamMetrics.activeSubscriptions(orderId))
                .isZero()
        );
}
```

Test giả định `webTestClient` đã **bindToServer()** tới cổng WebFlux thật, event source có thể phát hai trạng thái xác định và server metrics là observable probe cho test; phải setup những phần đó trong fixture. Nếu chỉ dùng `bindToController` hoặc `@WebFluxTest`, bạn đang kiểm tra mock exchange, chưa chứng minh network disconnect. `thenCancel()` chứng minh hủy **client body subscription**; assert server-side cleanup riêng mới bảo vệ resource lifecycle.

### 10.3. Reconnect và Last-Event-ID

Browser `EventSource` có thể tự reconnect khi SSE connection đứt. Nếu server hỗ trợ event IDs và replay, client có thể gửi `Last-Event-ID`; ý nghĩa “resume từ sự kiện nào” thuộc application contract. Test cần:

1. Nhận event có `id=evt-101`.
2. Ngắt kết nối trước event kế.
3. Reconnect với `Last-Event-ID: evt-101` theo client API.
4. Assert server **không mất hoặc nhân đôi business state** theo chính sách replay/deduplication.

Một SSE event bị phát lại không có nghĩa Order được tạo lại. Consumer UI nên xử lý event ID/version hoặc cập nhật trạng thái theo snapshot authoritative.

### 10.4. Lỗi sau khi HTTP 200 đã được commit

Nếu server đã gửi response headers 200 và vài events, một exception tiếp theo thường không thể đổi HTTP status đã gửi thành 500. Lỗi có thể kết thúc stream, hoặc ứng dụng phát **event dữ liệu** kiểu `error` trước khi đóng theo contract. Đừng dùng `expectStatus().is5xxServerError()` để kiểm tra lỗi xảy ra sau khi SSE đã bắt đầu.

## 11. WebSocket: close handshake, ping/pong và reconnect

WebSocket bắt đầu bằng HTTP upgrade/handshake (trong HTTP/1.1 thường trả **101 Switching Protocols**) rồi dùng các frames hai chiều. Nó khác SSE vì client **cũng gửi messages** trên cùng connection. Cần phân biệt:

- **Application message acknowledgement:** server xác nhận đã xử lý message theo contract riêng.
- **WebSocket close frame:** endpoint đề nghị kết thúc session, có close code.
- **Ping/Pong:** kiểm tra liveness ở protocol level, không chứng minh business message đã commit.
- **Transport loss:** TCP reset/EOF, có thể không có close frame đúng thủ tục.

### 11.1. Close codes cần biết

| Code | Ý nghĩa khái quát | Ghi chú |
| --- | --- | --- |
| `1000` | Normal closure | Hai bên đóng chủ động theo contract |
| `1001` | Going away | Ví dụ browser/tab/server chuyển trạng thái |
| `1008` | Policy violation | Thường dùng cho vi phạm policy ở WebSocket |
| `1011` | Server internal error | Server bất ngờ không hoàn thành yêu cầu |
| `1006` | Abnormal closure (reserved) | **Không được gửi** trong Close frame; dùng để mô tả local observation khi không nhận close handshake |

Không viết một WebSocket server test gửi close frame code `1006`; đó là reserved code. Tạo network disconnect/abrupt close rồi kiểm tra client báo abnormal closure theo library và contract.

### 11.2. Cancellation của subscriber không thay thế close handshake

Trong WebFlux WebSocket client, việc hủy một `Flux` nhận message có thể ảnh hưởng session lifecycle tùy cách pipeline được compose. Nếu nghiệp vụ yêu cầu close frame `1000` và dọn server subscriptions, test phải kiểm tra **close status và resource cleanup**. Không suy từ `StepVerifier.thenCancel()` rằng peer đã nhận close frame.

### 11.3. Thử mất kết nối giữa message và acknowledgement

```text
Client -> WS: {"commandId":"cmd-42","type":"confirm-order"}
Server -> PostgreSQL: COMMIT order confirmation
TCP connection drops before WS ack
Client reconnects and resends cmd-42
```

Nếu server xử lý `commandId` idempotently, không có duplicate effect. Test phải quan sát committed DB state hoặc command ledger; message delivery acknowledgement bị mất **không làm database rollback**.

### 11.4. Reconnect là hành vi ứng dụng

WebSocket protocol không tự cung cấp replay của missed business messages. Client reconnect phải có subscription cursor/sequence, snapshot hoặc resume protocol do ứng dụng định nghĩa. Test “socket kết nối lại thành công” chưa chứng minh events giữa thời gian offline đã được bù.

## 12. gRPC unary: deadline và cancellation có status riêng

gRPC thường dùng HTTP/2 và Protocol Buffers. Một **deadline** là thời hạn caller mong muốn RPC kết thúc; gRPC client có thể trả status `DEADLINE_EXCEEDED` nếu chưa nhận kết quả đúng hạn. Caller cũng có thể chủ động cancel, dẫn đến status `CANCELLED` theo góc nhìn tương ứng. Nhưng server handler có thể **đã thực thi side effects** trước khi deadline/cancel được quan sát.

### 12.1. Một số gRPC statuses liên quan

| Status code | Trường hợp thường gặp | Điều không nên suy ra |
| --- | --- | --- |
| `DEADLINE_EXCEEDED` | Thời hạn RPC hết | Server chắc chắn chưa xử lý |
| `CANCELLED` | RPC bị cancel | Business effect đã rollback |
| `UNAVAILABLE` | Service/network hiện không sẵn sàng | Có HTTP 503 được application trả về |
| `RESOURCE_EXHAUSTED` | Quota/resource/flow-control limits theo server | Retry luôn an toàn |
| `INVALID_ARGUMENT` | Request sai | Có ích khi retry y nguyên |
| `INTERNAL` | Lỗi nội bộ/protocol | Mọi lần thử lại đều sẽ thành công |

Status không phải luôn là ánh xạ 1:1 với HTTP status: gRPC có status codes riêng, các lỗi HTTP/2/transport có thể được client library chuyển thành gRPC status. Test cần kiểm tra `Status.Code`, trailers/metadata và server-side outcome theo contract, không assert “HTTP 504” cho mọi gRPC deadline.

### 12.2. Client Java với deadline

```java
@Test
void givenSlowGrpcProvider_whenDeadlineExpires_thenClientGetsDeadlineExceeded()
        throws Exception {
    ManagedChannel channel = ManagedChannelBuilder
        .forAddress("localhost", grpcServerPort)
        .usePlaintext() // Chỉ trong môi trường test không yêu cầu TLS.
        .build();
    try {
        InventoryGrpc.InventoryBlockingStub stub =
            InventoryGrpc.newBlockingStub(channel)
                .withDeadlineAfter(250, TimeUnit.MILLISECONDS);

        ReserveRequest request = ReserveRequest.newBuilder()
            .setOrderId("it-order-1")
            .setSku("BOOK-001")
            .setQuantity(2)
            .build();

        assertThatThrownBy(() -> stub.reserve(request))
            .isInstanceOfSatisfying(
                StatusRuntimeException.class,
                error -> assertThat(error.getStatus().getCode())
                    .isEqualTo(Status.Code.DEADLINE_EXCEEDED)
            );
    } finally {
        channel.shutdownNow();
        channel.awaitTermination(5, TimeUnit.SECONDS);
    }
}
```

`InventoryGrpc`, `ReserveRequest` và `grpcServerPort` là mã generated/service setup minh họa theo file `.proto` của dự án. Test yêu cầu **gRPC server thật trên TCP port**, được cấu hình phản hồi **sau** 250 ms và readiness xác định. `usePlaintext()` chỉ là một lựa chọn cho local integration test; không dùng nó để vô hiệu hóa TLS của môi trường cần kiểm tra bảo mật.

Nếu dùng gRPC `InProcessServerBuilder` và `InProcessChannelBuilder`, test kiểm tra gRPC semantics/serialization nhưng **không có TCP socket thật**. Hãy phân biệt hai cấp trong tên và kết luận test.

### 12.3. Quan sát cancellation ở server

Trong gRPC Java server handler, có thể kiểm tra `Context.current().isCancelled()`, đăng ký cancellation listener hoặc dùng API gRPC server-call tương ứng. Handler phải dừng công việc có thể hủy, giải phóng resource và quyết định transaction semantics; việc library báo `Context.isCancelled()` **không tự cancel** JDBC transaction, một Kafka send hoặc HTTP call bên ngoài.

Ví dụ luồng kiểm tra:

1. Server đánh dấu “đã nhận RPC” bằng test probe.
2. Server trì hoãn response nhưng không chặn event loop/transport thread một cách vô hạn.
3. Client hết deadline và nhận `DEADLINE_EXCEEDED`.
4. Test chờ server quan sát cancellation, nếu service được thiết kế cancellation-aware.
5. Test query committed business state để xác định reservation có hay không.

### 12.4. Propagating deadline trong chuỗi gRPC

Nếu Order → Inventory → Warehouse đều gọi gRPC, deadline có thể được propagate theo gRPC context/stub policy, nhưng nếu code tạo thread/executor/channel riêng không mang context hoặc dùng API không propagate như mong đợi, downstream có thể chạy quá hạn. Test nên ghi remaining deadline ở mỗi hop và kiểm tra downstream thật dừng/chấp nhận behavior theo contract.

## 13. gRPC streaming: cancel một stream không giống hủy cả TCP connection

Trong gRPC server-streaming/bidirectional-streaming, một RPC có thể phát nhiều messages rồi complete/error hoặc bị cancel. Vì HTTP/2 multiplexing, cancel một gRPC call không nhất thiết làm mất các RPC khác trên cùng channel.

### 13.1. Các trạng thái cần kiểm chứng

| Kịch bản | Kết quả phía client | Điều nên quan sát ở server |
| --- | --- | --- |
| Stream hoàn tất bình thường | `onCompleted` / status OK | Subscription/resource cleanup |
| Server trả gRPC error | `onError(StatusRuntimeException)` | Error mapping và resource cleanup |
| Client cancel chủ động | Call bị cancel, thường status CANCELLED theo view | Server nhận cancellation và cleanup |
| Deadline hết giữa stream | DEADLINE_EXCEEDED | Server biết deadline/cancel; side effects trước đó có thể còn |
| Connection reset | UNAVAILABLE hoặc transport status tùy client | Reconnect/resume policy, không suy transaction rollback |

### 13.2. Số messages đã nhận khác số messages đã xử lý

Một streaming client nhận 10 events rồi cancel có thể:

- Đã chuyển 10 messages qua gRPC transport.
- Chỉ commit business effects cho 7 messages.
- Server đã tạo 12 messages nhưng 2 messages còn trong buffer khi cancel.

Test cần một **message ID/sequence** và business ledger để phân biệt. Không assert “server đã xử lý đúng 10” chỉ từ số `onNext` của client.

### 13.3. Flow control và cancellation

gRPC HTTP/2 có flow control; Java async streaming client/server có APIs về readiness/request count tùy observer type. Nếu test cố tình không request đủ messages, stream chưa complete có thể là **backpressure**, không phải mất kết nối. Hãy đưa request/demand vào test, đặt deadline có giới hạn và kiểm tra cancellation propagates đúng.

### 13.4. Resume không mặc định

gRPC streaming không tự cung cấp application-level replay cho mọi use case sau reconnect. Nếu cần resume, thiết kế token/cursor (last processed message ID, order version, offset) và test rằng reconnect không bỏ sót hoặc nhân đôi business effects.

## 14. Kafka producer: timeout đợi ack có thể cho kết quả không chắc chắn

Kafka producer gửi records bất đồng bộ đến broker. Một lời gọi `KafkaTemplate.send(...)` trả `CompletableFuture<SendResult<...>>` trong các phiên bản Spring Kafka mới; `KafkaProducer.send(...)` cũng có future/callback semantics. **Việc gọi send** không chứng minh record đã tới broker; **future.get(timeout)** hết hạn không tự chứng minh broker chưa ghi record.

### 14.1. Các timeout khác nhau

| Cấu hình/timeout | Điều nó giới hạn | Không nên kết luận |
| --- | --- | --- |
| `max.block.ms` | Thời gian producer API có thể block khi metadata/buffer unavailable | Broker đã/không nhận một record cụ thể |
| `request.timeout.ms` | Thời gian producer chờ response một request theo Kafka client | Toàn delivery đã hết hạn ngay lập tức |
| `delivery.timeout.ms` | Upper bound giao record theo producer semantics (bao gồm retries) | Consumer xử lý business state |
| `retry.backoff.ms` | Khoảng chờ trước retry phù hợp | Có bao nhiêu actual broker appends |
| `future.get(2, SECONDS)` | Caller đợi kết quả send tối đa 2 giây | Future bị cancel, Kafka write bị rollback |

Đừng cấu hình `delivery.timeout.ms` không phù hợp `request.timeout.ms` và `linger.ms`; Kafka producer có ràng buộc và behavior theo phiên bản. Một test cần kiểm chứng **effective configs** thực chứ không chỉ string trong YAML.

### 14.2. Broker acknowledgement khác consumer outcome

```java
@Test
void givenKafkaAvailable_whenSending_thenProducerGetsBrokerAck()
        throws Exception {
    String eventId = UUID.randomUUID().toString();

    SendResult<String, String> result = kafkaTemplate
        .send(
            "order.created.it",
            eventId,
            eventJson(eventId)
        )
        .get(10, TimeUnit.SECONDS);

    assertThat(result.getRecordMetadata().topic())
        .isEqualTo("order.created.it");
}
```

`kafkaTemplate` là bean nối tới **Kafka Testcontainer thật**, topic đã tồn tại, `eventJson` là fixture minh họa. Test này chứng minh producer API nhận ack theo cấu hình, không chứng minh consumer đã poll, xử lý hay commit PostgreSQL.

### 14.3. Ack bị mất, broker có thể đã ghi

```text
Producer -> Kafka: produce event E
Kafka: append E thành công
Kafka -> Producer: acknowledgement bị mất do TCP reset
Producer: timeout/retry gửi E
```

Nếu record được ghi hai lần hoặc giao nhiều lần, business consumer cần idempotency/dedupe. Kafka idempotent producer (`enable.idempotence`) có cơ chế chống duplicate ở phạm vi protocol producer/broker phù hợp, nhưng không tự biến **PostgreSQL + Inventory HTTP** thành distributed exactly-once transaction. Một event được nhận lại sau consumer failure vẫn có thể tạo external side effect nếu consumer không idempotent.

### 14.4. Fault injection cho Kafka producer

- Dùng broker Testcontainers và producer thật để kiểm tra send/ack happy path.
- Tạo lỗi mạng bằng một fault proxy hoặc kiểm soát broker connectivity, quan sát `send` future và retry/error path.
- Gắn `eventId` riêng, sau fault kiểm tra broker records hoặc consumer state phù hợp.
- Nếu outcome produce không chắc, dùng transactional outbox hoặc reconciliation theo design, không tạo event ID khác cho cùng logical operation.

## 15. Kafka consumer: mất kết nối dẫn tới rebalance hoặc redelivery, không phải cancel RPC

Kafka consumer nhận records thông qua poll loop và consumer group protocol. Những trạng thái quan trọng:

- **Heartbeat/session timeout:** broker/group coordinator không nhận heartbeat đúng hạn, member có thể bị coi là mất.
- **max.poll.interval.ms:** nếu consumer không gọi `poll` đủ thường xuyên theo cấu hình, group membership/rebalance có thể bị ảnh hưởng.
- **Partition revocation/reassignment:** ownership các partitions thay đổi; worker cần xử lý in-flight operations theo contract.
- **Committed offset:** chỉ ra vị trí consumer group sẽ tiếp tục sau restart/rebalance, **không phải một dấu “DB transaction đã commit” tự động**.

### 15.1. DB commit trước hay offset commit trước?

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant D as PostgreSQL
    K->>C: Deliver event E
    C->>D: BEGIN, business update
    C->>D: COMMIT
    Note over C,K: Consumer crash before offset commit
    K->>C: Redeliver E after restart/rebalance
    C->>D: Check eventId/inbox, dedupe
    C->>K: Commit offset
```

Nếu offset commit xảy ra **trước** DB commit và consumer crash giữa hai bước, event có thể bị bỏ qua khi restart. Nếu DB commit xong nhưng offset chưa commit, event có thể được giao lại. Cách phổ biến để chịu **at-least-once** là idempotent consumer/inbox, commit DB state có điều kiện, rồi quản lý offset theo listener framework policy.

### 15.2. Test mất kết nối/rebalance phải quan sát business state

Một integration test có thể:

1. Khởi động Kafka Testcontainer, topic và consumer group riêng.
2. Đợi listener partition assignment trước khi publish event E.
3. Tạo một checkpoint cho consumer đã **nhận E** nhưng chưa commit offset.
4. Ngắt consumer/connection hoặc simulate process restart trong môi trường test cô lập.
5. Chờ rejoin/reassignment, quan sát E được giao lại nếu offset chưa commit.
6. Assert PostgreSQL có đúng **một business effect** theo eventId.

Không chỉ assert số lần `@KafkaListener` được gọi: listener có thể nhận hai lần nhưng dedupe đúng; cũng có thể nhận một lần nhưng DB transaction lỗi không commit. Nếu test yêu cầu đếm duplicate, đo cả deliveries và committed state.

### 15.3. Consumer pause/stop không giống rollback

Gọi `pause()`, `stop()`, đóng `KafkaConsumer` hoặc nhận partition revoke không hoàn tác DB/HTTP operations đã xảy ra. Một callback đang xử lý record có thể cần coordination/timeout/graceful shutdown; khi dừng giữa external request và offset commit, phải dùng idempotency key ổn định cho retry sau restart.

### 15.4. Kafka Testcontainers cần cấu hình listener reachable

Từ host JVM, dùng `getBootstrapServers()` của container. Từ container ứng dụng khác, cần địa chỉ thuộc Docker network/advertised listeners phù hợp. Nếu client báo disconnect do advertised listener hostname không reachable, đó là **topology/config error**, không phải bằng chứng business retry policy sai.

## 16. AMQP/RabbitMQ: acknowledgement gắn với delivery/channel

Với RabbitMQ/AMQP 0-9-1, consumer nhận delivery qua broker và có thể xác nhận:

- **`basicAck`:** đã xử lý delivery theo contract của consumer; broker có thể loại khỏi hàng đợi theo semantics.
- **`basicNack`/`basicReject`:** từ chối, có thể chọn requeue hoặc dead-letter theo queue/exchange policy.
- **Auto-ack:** broker coi message đã được giao theo policy, có thể mất message nếu consumer fail trước khi xử lý.
- **Publisher confirms:** broker xác nhận message từ publisher theo cơ chế riêng, **không phải consumer ack**.

### 16.1. Mất connection khi unacked message

Khi channel/connection của consumer đóng bất ngờ, **unacknowledged deliveries** có thể được broker đưa lại vào queue để giao lại theo semantics. Nếu consumer đã ghi PostgreSQL hoặc gọi Inventory nhưng chưa `basicAck`, lần giao sau có thể lặp side effect. Thiết kế inbox/idempotency theo `messageId`/operation key và assert state cuối.

### 16.2. Delivery tag không phải ID nghiệp vụ

AMQP delivery tag thường có ý nghĩa **trong phạm vi channel**, không nên dùng làm idempotency key ổn định xuyên reconnect hoặc redelivery. Cần một business/event/message ID do ứng dụng gán và giữ nguyên trong payload/headers.

### 16.3. Heartbeat và network partition

RabbitMQ heartbeats giúp phát hiện peer không còn phản hồi trong thời hạn cấu hình, nhưng không phải một đồng hồ chính xác bảo đảm server dừng xử lý ngay khi client disconnect. Mạng có thể partition một chiều hoặc mất ack; publisher confirm chậm không chứng minh message chưa được broker nhận.

### 16.4. Test với RabbitMQ Testcontainers

Khởi động RabbitMQ container với exchange/queue/bindings riêng theo test suite. Test:

1. Publish một message có `messageId` duy nhất.
2. Consumer xử lý và ghi DB rồi **không ack** trong checkpoint có kiểm soát.
3. Đóng channel/connection test consumer, reconnect.
4. Assert message được redeliver theo queue policy.
5. Assert business effect chỉ một lần và cuối cùng ack đúng.

Nếu dùng Spring AMQP listener container, cấu hình `acknowledgeMode` và error handler/requeue policy thực trước khi assert. Không ngầm mặc định manual ack nếu app đang dùng AUTO; cơ chế `AUTO` của Spring AMQP không đồng nghĩa auto-ack của RabbitMQ protocol ở mọi cấu hình.

### 16.5. Kafka offset và RabbitMQ ack không tương đương hoàn toàn

Kafka group offset là một checkpoint vị trí trong partition log; RabbitMQ ack gắn với một delivery trên channel. Cùng từ “ack” nhưng mô hình lưu trữ và redelivery khác. Khi thiết kế test cancellation/mất kết nối, không copy nguyên test consumer offset Kafka sang RabbitMQ mà bỏ qua delivery tag, requeue/DLX và prefetch.

## 17. PostgreSQL/JDBC: timeout statement, hủy query và transaction outcome

Database có các lớp timeout riêng:

| Tầng | Ví dụ | Điều giới hạn |
| --- | --- | --- |
| Connection pool | HikariCP connection timeout | Đợi mượn connection từ pool |
| TCP/connect | JDBC driver `connectTimeout`/socket settings | Thiết lập connection với server |
| JDBC statement | `Statement.setQueryTimeout(...)` | Thời gian thực thi một statement theo driver |
| PostgreSQL server | `statement_timeout` | Thời gian statement được phép chạy |
| PostgreSQL server | `lock_timeout` | Thời gian chờ lock |
| Transaction/application | `@Transactional(timeout=...)` theo manager | Deadline cho transaction theo support thực tế |

### 17.1. Một query bị cancel không đồng nghĩa business transaction đã commit hay rollback

Khi PostgreSQL hủy một statement đang thực thi trong transaction, transaction có thể chuyển sang trạng thái lỗi và phải rollback trước khi thực hiện các statements khác. Nhưng nếu application đã **commit một transaction trước đó**, việc hủy query tiếp theo không đảo ngược commit. Với autocommit hoặc các transaction độc lập, từng statement có ranh giới riêng.

### 17.2. Integration test với PostgreSQL Testcontainers

```java
@Test
void givenStatementTimeout_whenQuerySleeps_thenDatabaseCancelsStatement() {
    assertThatThrownBy(() ->
        transactionTemplate.executeWithoutResult(status -> {
            jdbc.execute("SET LOCAL statement_timeout = '250ms'");
            jdbc.execute("SELECT pg_sleep(1)");
        })
    ).isInstanceOf(DataAccessException.class);

    // TransactionTemplate đã hoàn tất xử lý rollback/error.
    // Query sau dùng transaction/connection thích hợp để kiểm tra DB còn usable.
    Integer one = jdbc.queryForObject(
        "SELECT 1", Integer.class
    );
    assertThat(one).isEqualTo(1);
}
```

`jdbc` và `transactionTemplate` phải nối **PostgreSQL Testcontainer thật**, không phải H2; `SET LOCAL` chỉ có ý nghĩa trong transaction hiện tại. Exception cụ thể do Spring exception translation/JDBC driver quyết định, vì vậy test chuyên sâu có thể kiểm tra SQLSTATE PostgreSQL `57014` trong cause chain khi muốn chắc chắn fault là query cancellation.

**Không dùng test này để kết luận** một Kafka publish trước đó đã rollback, hoặc một HTTP request gửi sang Inventory đã bị hủy.

### 17.3. Thao tác commit không rõ do connection drop

```text
Application -> PostgreSQL: COMMIT
PostgreSQL: transaction đã commit
TCP response về application bị mất
Application: không biết COMMIT thành công hay thất bại
```

Trong một số failure windows, outcome của commit có thể **không rõ từ phía caller**. Vì vậy retry một write bằng key mới có thể tạo duplicate. Dùng unique business key, transaction ID/operation ledger và **reader transaction độc lập sau recovery** để đối soát, thay vì mặc định “connection lost = rollback”.

### 17.4. Spring TestContext và HTTP server thread

`@DataJpaTest` thường chạy trong test-managed transaction và rollback sau test; `saveAndFlush()` không chứng minh commit. Với `@SpringBootTest(RANDOM_PORT)`, HTTP server thread có transaction riêng, rollback của JUnit thread không undo commits của server. Khi test timeout ở HTTP nhưng phải xác minh Order đã/không commit, đọc dữ liệu qua connection/transaction độc lập sau khi server operation đạt mốc rõ.

## 18. Redis: command timeout và kết quả ghi có thể không rõ

Redis thường dùng TCP connection với request/response ở mức lệnh. Nếu client gửi `INCR inventory:book-001`, Redis thực thi nhưng response bị mất, client chỉ biết **không nhận được kết quả đúng hạn**, không thể khẳng định `INCR` chưa xảy ra.

```mermaid
sequenceDiagram
    participant C as Redis client
    participant R as Redis server
    C->>R: INCR counter
    R->>R: counter tăng từ 5 lên 6
    Note over C,R: Network reset before reply
    C--xR: Timeout/connection lost
    C->>R: Retry INCR
    R->>R: counter tăng từ 6 lên 7
```

### 18.1. Retry an toàn phụ thuộc Redis command

| Command/kiểu thao tác | Retry khi outcome chưa rõ? | Rủi ro |
| --- | --- | --- |
| `GET` | Thường có thể retry theo budget | Dữ liệu đã thay đổi giữa hai lần đọc |
| `SET key sameValue` | Có thể phù hợp nếu semantics cho phép | Có thể reset TTL hoặc ghi đè version mới |
| `INCR`/`DECR` | **Không retry mù quáng** | Tăng/giảm hai lần |
| `LPUSH`/`RPUSH` | Không mặc định | Thêm duplicate entries |
| `SET NX` | Phải đọc lại state/ownership | Lần retry trả false vì lần đầu đã thành công |
| `DEL` | Có thể gần idempotent với mục tiêu xóa key | Return count khác; side effects/TTL/notifications tùy use case |
| Lua script transactional logic | Tùy script và idempotency key | Script có thể đã thực thi trước khi timeout |

Một Spring `RedisTemplate` timeout không chứng minh Redis đã rollback command. Redis transaction `MULTI/EXEC` cũng không tạo atomic transaction xuyên PostgreSQL/Kafka; khi mất kết nối ở thời điểm `EXEC`, outcome có thể cần reconciliation.

### 18.2. Integration test cần Redis thật

Dùng Redis Testcontainer, tạo key riêng theo run/test, thiết lập fault proxy tại bước **sau khi command tới Redis nhưng trước response tới client**. Khi client timeout, reconnect bằng một reader độc lập và kiểm tra key/value. Chỉ test `RedisConnectionFailureException` bằng mock chưa chứng minh Redis đã/không thực hiện lệnh.

Với cache data tái tạo được, lỗi Redis có thể được thiết kế như cache miss/fallback; với counters, distributed locks và idempotency stores, mất kết nối cần policy cẩn trọng hơn. Đừng trả dữ liệu giả an toàn-looking khi cache chứa authorization hoặc giá tiền quan trọng.

### 18.3. Redis Cluster/failover có rủi ro bổ sung

Redis Cluster có MOVED/ASK redirections, slot topology và replica/failover behavior. Một standalone Redis Testcontainer không chứng minh recovery/consistency của Redis Cluster. Nếu ứng dụng dùng Redis làm coordination state quan trọng, cần topology test phù hợp, không coi lỗi failover chỉ là timeout GET.

## 19. Cùng một từ “hủy” nhưng mỗi protocol quan sát một thứ

Một bảng decision giúp không dùng sai test oracle:

| Giao thức | Tín hiệu client có thể thấy | Tín hiệu server/broker có thể thấy | Oracle business cần thêm |
| --- | --- | --- | --- |
| HTTP | Connect/read timeout, cancel, response status | Request journal, disconnect callback | Inventory DB state, idempotency ledger |
| SSE | Cancel body subscription, EOF | `doFinally`, active stream metrics | Order vẫn PENDING/CONFIRMED, replay correctness |
| WebSocket | Close status/abnormal disconnect | Close frame, session cleanup | Command ledger/ack ID |
| gRPC | `Status.Code`, deadline/cancel | Context cancellation, call lifecycle | Reservation result committed |
| Kafka producer | Future ack/error/timeout | Broker append/record offset | Consumer committed state |
| Kafka consumer | Poll/rebalance/close | Offset/group assignment | Inbox dedupe, DB commit |
| RabbitMQ | Ack/nack/channel close | Delivery/requeue/confirm | Business idempotency |
| PostgreSQL | SQL error/statement cancel/connection loss | Transaction/lock state | Committed row từ reader độc lập |
| Redis | Command timeout/connection loss | Key/value state | Counter/idempotency outcome |

### 19.1. Không ép mọi error về HTTP 500

Nếu Inventory gRPC trả `DEADLINE_EXCEEDED`, Order API có thể chọn HTTP 503/504 hoặc trả một trạng thái nghiệp vụ `PENDING_RETRY`, tùy contract. Nếu Kafka consumer hết retry budget, không có một HTTP response để gửi tới client ban đầu nếu request đã trả 202 từ trước; phải cập nhật durable workflow state hoặc DLQ. WebSocket close code 1011 cũng không tương đương HTTP 500 trong một HTTP exchange đã kết thúc.

### 19.2. Error mapping nên ổn định ở domain boundary

Một adapter HTTP/gRPC có thể map lỗi tầng transport sang domain error:

```java
sealed interface ReservationFailure
    permits TemporaryUnavailable, InvalidReservation,
            UnknownOutcome, PermanentDependencyFailure {}

record TemporaryUnavailable(String reason)
    implements ReservationFailure {}
record InvalidReservation(String reason)
    implements ReservationFailure {}
record UnknownOutcome(String operationKey)
    implements ReservationFailure {}
record PermanentDependencyFailure(String reason)
    implements ReservationFailure {}
```

Đây là type model Java minh họa, không phải API Spring có sẵn. Phân biệt **UnknownOutcome** rất hữu ích: một network timeout sau khi request có thể đã được gửi không nên bị map thành `INVALID_RESERVATION` hoặc “chưa đặt hàng”.

### 19.3. Kết luận từ test phải gắn với ranh giới

- “Client nhận `DEADLINE_EXCEEDED`” không đồng nghĩa “Inventory rollback”.
- “Kafka producer send future hoàn thành” không đồng nghĩa “Order CONFIRMED”.
- “PostgreSQL statement bị cancel” không đồng nghĩa “HTTP request trước đó không đến provider”.
- “WebSocket client đóng bình thường” không đồng nghĩa “mọi command đã được xử lý”.
- “Redis GET timeout” không đồng nghĩa “key không tồn tại”.

## 20. Retry, idempotency và kết quả không chắc chắn xuyên giao thức

Một workflow đáng tin phải giả định rằng **response/ack có thể bị mất sau khi effect đã xảy ra**. Đây là lý do idempotency không phải tùy chọn phụ khi retry writes.

### 20.1. Một operation key xuyên mọi attempts

Ví dụ một Order:

```text
orderId           = order-42
reservationKey    = reserve:order-42:v1
eventId           = evt-101
HTTP attempt IDs  = a-1, a-2, a-3
Kafka deliveries  = d-1, d-2
```

Ba HTTP attempts có thể có attempt IDs khác nhau, nhưng phải giữ **cùng reservationKey** nếu đó là cùng business reservation. Kafka redelivery của `evt-101` không được tạo một reservationKey mới. Nếu operation khác hợp lệ (ví dụ thêm hàng lần hai), nó cần key mới để không vô tình dedupe nghiệp vụ khác.

### 20.2. Idempotency phải được kiểm chứng ở provider

HTTP stub trả response thành công cho cùng key chỉ chứng minh **client giữ đúng key**. Muốn chứng minh Inventory không tạo hai reservations:

1. Chạy provider implementation với database test thật.
2. Gửi request đầu với key K, đảm bảo provider commit effect rồi làm mất response ở test proxy.
3. Retry với cùng K.
4. Query provider committed state/operation ledger.
5. Assert đúng **một reservation effect**, response/reconciliation theo policy.

Không lấy request count bằng một làm tiêu chí chính: ngay cả khi server nhận hai requests, nghiệp vụ vẫn có thể đúng nhờ dedupe.

### 20.3. Transactional outbox và inbox

```mermaid
flowchart LR
    ORD["Order transaction"] --> DB[("orders + outbox in PostgreSQL")]
    DB --> PUB["Publisher retries"]
    PUB --> K[("Kafka broker")]
    K --> C["Consumer deliveries"]
    C --> INBOX[("Inbox/idempotency ledger")]
    C --> INV["Inventory request with stable key"]
    INV --> STATUS[("Order confirmed/retry state")]
```

**Outbox** biến ý định gửi event thành dữ liệu commit cùng Order. **Inbox/idempotency ledger** giúp consumer xử lý repeated event một cách an toàn. Chúng không biến Inventory HTTP, Kafka và PostgreSQL thành một distributed ACID transaction. Khi timeout/cancel xảy ra, test cần xác minh durability của intent, redelivery policy và kết quả cuối được reconcile.

### 20.4. Phân biệt “không có effect” và “chưa quan sát thấy effect”

Nếu test query DB ngay sau async RPC timeout và thấy 0 row, event/handler có thể vẫn chạy và commit sau đó. Để assert **không có effect theo contract**, cần biết handler đã đạt terminal/quiescent checkpoint hoặc có một **durable invariant** đảm bảo không commit sau mốc đó. Một `Thread.sleep(500)` rồi query không cung cấp bằng chứng mạnh rằng effect sẽ không xuất hiện muộn.

## 21. Testcontainers và fault proxy: dựng đúng topology thực

Trong integration test, có thể phối hợp:

- **PostgreSQL Testcontainer:** kiểm chứng commit/rollback, statement/lock timeout.
- **Kafka Testcontainer:** broker ack, consumer group, redelivery.
- **RabbitMQ Testcontainer:** consumer ack/nack/requeue, publisher confirms.
- **Redis Testcontainer:** command timeout/reconciliation/TTL.
- **WireMock/MockWebServer:** HTTP response delay, 503, read timeout, request journal.
- **gRPC server test instance:** deadline/cancellation/stream cleanup qua TCP hoặc in-process theo mục tiêu.
- **Toxiproxy hoặc fault network layer:** delay/reset/packet loss ở vị trí có kiểm soát.

### 21.1. Dùng host/port theo vị trí client

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CrossProtocolFailureIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
    }
}
```

Đây là **khung hạ tầng**, không phải full-flow test đã chạy. Với Redis/Kafka/Inventory còn cần dynamic properties, migrations, server readiness và clients thực. Nếu JUnit app chạy trong host JVM, mapped host/port từ Testcontainers thích hợp; nếu app chạy trong container khác, cần **Docker network alias/container port**. `localhost` bên trong container không chỉ về host hoặc container khác.

### 21.2. Đặt fault proxy ở đâu?

```mermaid
flowchart LR
    APP["Application under test"] --> PX["Toxiproxy"]
    PX --> DEP["Real Testcontainer dependency"]
    APP -.->|"Wrong setup bypass"| DEP
```

Application **phải trỏ tới proxy endpoint** thì fault mới tác động. Một bài test dựng Toxiproxy nhưng connection pool vẫn trỏ trực tiếp PostgreSQL/Kafka/Inventory sẽ báo PASS mà chưa inject fault. Kiểm tra effective URL/bootstrap/driver host, proxy metrics/connection và timestamps.

### 21.3. Dùng network fault đúng tầng

| Fault cần kiểm chứng | Tạo ở đâu? | Không dùng thay thế |
| --- | --- | --- |
| HTTP 503 | HTTP stub trả response | TCP reset |
| HTTP read timeout | Stub nhận request rồi delay response | DNS failure |
| Connection refused | Port không lắng nghe | HTTP status 503 |
| TLS trust/hostname mismatch | HTTPS/mTLS test server + certificate config | Tắt certificate verification |
| gRPC deadline | gRPC server trì hoãn response/stream | WireMock HTTP/1.1 status |
| Kafka broker disconnect | Broker/proxy network | Mock `KafkaTemplate.send` exception |
| RabbitMQ redelivery | Đóng consumer channel khi unacked | Publisher confirm mock |
| PostgreSQL statement timeout | PostgreSQL server/driver | Mockito repository `throw` |
| Redis command reply lost | Fault giữa client và Redis | `GET null` như cache miss |

### 21.4. Faults phải có quyền sở hữu

Đừng stop broker/Redis container dùng chung giữa hai tests chạy song song. Tạo instance/proxy riêng cho destructive cases, hoặc đảm bảo test suite serialize nhóm destructive. Nếu network fault gây connection pools unhealthy sau test, phải reset toxics, chờ connection recovery, dọn resources và không đưa trạng thái lỗi sang class sau.

## 22. Fault injection phải đặt đúng thời điểm trong lifecycle

Một tên test `whenConnectionLost_thenNoDuplicate` quá mơ hồ. Mất kết nối **trước khi gửi request** và **sau khi provider commit** là hai case khác nhau:

| Điểm chèn fault | Mốc đã xảy ra | Outcome có thể | Assertion nên có |
| --- | --- | --- | --- |
| Trước DNS/connect | Chưa có request tới provider | Safe-to-retry nếu policy cho phép | Server journal 0, attempts có giới hạn |
| Sau TCP connect trước request body | Chưa chắc provider có body đầy đủ | Provider có thể không xử lý hoặc xử lý partial | Transport error, server receipt theo instrument |
| Sau server nhận toàn request | Provider có thể bắt đầu xử lý | Effect có thể chưa/đã commit | Server receipt + ledger/checkpoint |
| Sau provider commit trước response | Effect đã commit | Client timeout/unknown outcome | Retry cùng key, một effect |
| Sau HTTP 200 headers trước body hết | HTTP status đã commit | Body stream lỗi/partial | Client decode/stream contract, state đã có thể commit |
| Sau Kafka broker append trước ack | Record có thể đã ghi | Producer timeout, retry | Broker/consumer state và event ID |
| Sau consumer DB commit trước offset commit | Business state đã commit | Message redelivery | Inbox dedupe |
| Sau RabbitMQ consumer DB commit trước ack | Effect đã commit | Message requeue/redelivery | Idempotent consumer |
| Sau PostgreSQL commit trước commit response | DB state đã commit | App không rõ outcome | Reader độc lập, unique key |
| Sau Redis command thực thi trước reply | Redis state có thể đổi | Client timeout/retry | Read-back state, command semantics |

### 22.1. Dùng checkpoint thay vì sleep đoán mò

Một test có thể có test-only `CountDownLatch`/barrier:

```java
CountDownLatch received = new CountDownLatch(1);
CountDownLatch mayRespond = new CountDownLatch(1);

// Handler test provider (minh họa):
void handleReservation() throws InterruptedException {
    persistReservationAndCommit();
    received.countDown(); // Business effect đã commit.
    if (!mayRespond.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
            "Test never released response checkpoint"
        );
    }
    sendSuccessResponse();
}
```

Test đợi `received.await(timeout)` rồi **ngắt client response path** hoặc cho client hết deadline, xác minh committed state. Cuối cùng luôn release `mayRespond` trong `finally` để không giữ test server thread bị treo. Đây là **test seam minh họa**: endpoint thật có thể được triển khai trong một fake provider có database test, không chèn latch vào production code một cách tùy tiện.

### 22.2. Có thể chứng minh absence tuyệt đối bằng một poll ngắn không?

Không. Nếu assert “server không còn effect nào” sau cancellation, phải có mốc completion/cleanup, kiểm chứng workers đã quiescent hoặc durable state invariant. Bounded polling phù hợp để kiểm tra **eventual presence** trong SLA; absence dưới concurrency đòi hỏi cách đồng bộ mạnh hơn.

### 22.3. Không nhầm timeout test của JUnit với timeout sản phẩm

`@Timeout(10)` của JUnit ngăn test treo quá lâu theo execution policy; nó **không** cấu hình WebClient/SQL/gRPC/Kafka deadline và không có nghĩa server đã cancel operation. Khi JUnit timeout/interruption, background workers hoặc remote side effects có thể tiếp tục chạy; cleanup/teardown phải quan tâm chúng.

## 23. Cô lập fixture, Spring context và tài nguyên streaming

Một full-flow test cần kiểm soát không chỉ rows của PostgreSQL mà còn subscriptions/connections/messages từ những tests trước.

| Tài nguyên | State có thể tồn dư | Phương án cô lập |
| --- | --- | --- |
| PostgreSQL rows/transactions | Committed order, outbox, locks | Unique business keys, transactional setup, disposable schema |
| Kafka topic/group | Old messages, offsets, retries | Event ID, topic/group scope, readiness/assignment |
| RabbitMQ queue | Unacked/redelivered messages | Queue/binding test scope, drain/dead-letter policy |
| Redis | Idempotency/cached value | Namespace theo test run, TTL và targeted cleanup |
| HTTP stub | Scenario state, request journal | Per-test server hoặc reset có kiểm soát |
| gRPC server | Active streams, deadlines, threads | Shutdown/awaitTermination, resource metrics |
| SSE/WebSocket | Active sessions, replay cursors | Cancel/close handshake và quan sát cleanup |
| Fault proxy | Network toxics, socket state | Reset toxic/close clients, new resource if needed |
| Spring context | Cached client base URL/circuit state | Container lifecycle compatible với context cache |

### 23.1. Readiness thay vì `Thread.sleep`

Trước khi gửi event Kafka, đợi consumer partition assignment; trước khi gọi gRPC, đợi server ready; trước khi inject proxy, đảm bảo application đang dùng proxy; trước khi đọc HTTP stream, kiểm tra endpoint đã mở. `Thread.sleep(1000)` không đảm bảo readiness trên CI máy chậm và làm suite chậm ngay cả khi service đã sẵn sàng.

### 23.2. `@Transactional` ở JUnit thread không bảo vệ tất cả

Spring TestContext test-managed transaction có thể rollback dữ liệu mà JUnit trực tiếp ghi; nhưng HTTP server, Kafka listener hoặc AMQP consumer ở thread khác thường dùng transaction riêng. Một request đã commit sang provider không bị rollback theo `@AfterEach` test thread. Đọc committed state độc lập, cleanup theo key hoặc hủy disposable environment.

### 23.3. Stream cancellation phải được đo ở cả hai phía

Nếu test `SSE/Flux.thenCancel()` rồi kết thúc method ngay, server có thể vẫn giữ subscription trong một khoảng ngắn. Dùng server-side `activeStreams`, observer completion hoặc close signal và Awaitility có giới hạn để kiểm tra resource về baseline. Với WebSocket, kiểm tra close status/cleanup; với gRPC, kiểm tra server context cancellation và channel/shutdown; không chỉ đếm client `cancel()`.

### 23.4. Spring context cache và Testcontainers lifecycle

Nếu một cached `ApplicationContext` giữ datasource/WebClient/base URL của Testcontainer class A đã dừng, class B có thể reuse endpoint cũ. Thiết kế container sống ít nhất bằng cached context dùng nó, hoặc tạo context riêng khi dynamic ports/fixtures khác. Không dùng `@DirtiesContext` tràn lan hoặc coi nó là cách tự xóa Kafka/DB/Redis state.

## 24. Ma trận kiểm thử timeout, cancellation và disconnect theo giao thức

Mỗi dòng dưới đây diễn đạt **một bằng chứng cần kiểm tra**, không yêu cầu mọi bài đều khởi động toàn bộ application.

| Mã | Boundary | Fault/điều kiện | Điều phải chứng minh |
| --- | --- | --- | --- |
| `HTTP01` | HTTP client/server | 200/201 bình thường | Request/response decode đúng |
| `HTTP02` | HTTP client/server | Server trả 503 | Có HTTP response; client phân loại transient |
| `HTTP03` | HTTP transport | Connection refused | Không có HTTP status, client retry có giới hạn |
| `HTTP04` | HTTP transport | TLS certificate mismatch | Fail an toàn, không disable verification |
| `HTTP05` | HTTP outbound | Server delay sau khi nhận request | Client read timeout, server receipt có |
| `HTTP06` | HTTP write | Provider commit rồi mất response | Retry same key; một provider effect |
| `HTTP07` | HTTP/2 | `RST_STREAM` một stream | Streams khác trên connection vẫn có thể tiếp tục |
| `HTTP08` | HTTP/2 | GOAWAY/connection reset | Retry/resumption theo policy, no duplicate write |
| `HTTP09` | HTTP inbound | Client đóng sau POST | Server committed outcome được quan sát riêng |
| `SSE01` | SSE streaming | Client đọc hai events rồi cancel | Client subscription dừng, server eventually cleanup |
| `SSE02` | SSE reconnect | Mất connection rồi `Last-Event-ID` | Resume/replay theo contract |
| `SSE03` | SSE error | Lỗi sau 200 headers | Stream/error event theo contract, không đổi status đã gửi |
| `WS01` | WebSocket | Close handshake 1000 | Đóng bình thường, session resource cleanup |
| `WS02` | WebSocket | TCP reset không Close frame | Abnormal closure, không gửi 1006 frame |
| `WS03` | WebSocket command | Ack mất sau DB commit | Resend same command ID, một business effect |
| `GRPC01` | gRPC unary | Service nhanh | Status OK, payload và metadata đúng |
| `GRPC02` | gRPC unary | Server chậm vượt deadline | Client `DEADLINE_EXCEEDED`, server cancellation/outcome riêng |
| `GRPC03` | gRPC unary | Caller cancel | Status/lifecycle cancel, cleanup theo contract |
| `GRPC04` | gRPC streaming | Client cancel giữa stream | Không rò subscription, side effects trước cancel được đối soát |
| `GRPC05` | gRPC transport | Connection reset/UNAVAILABLE | Bounded retry/idempotency, không lặp non-idempotent effects |
| `KAFKA01` | Kafka producer | Broker available | Producer future ack, record metadata |
| `KAFKA02` | Kafka producer | Broker disconnect trước ack | Outcome chưa rõ; retry/duplicate policy đúng |
| `KAFKA03` | Kafka consumer | DB commit trước offset commit rồi crash | Redelivery nhưng một business effect |
| `KAFKA04` | Kafka consumer | Session timeout/rebalance | Reassignment và processing state nhất quán |
| `KAFKA05` | Kafka consumer | Listener shutdown khi in-flight | Graceful/retry/cleanup behavior rõ |
| `AMQP01` | RabbitMQ consumer | Ack sau DB commit | Message được ack, business state đã commit |
| `AMQP02` | RabbitMQ consumer | Channel close trước ack | Redelivery/requeue theo policy, dedupe đúng |
| `AMQP03` | RabbitMQ producer | Publisher confirm timeout | Chưa suy “message không tồn tại”; đối soát/duplicate |
| `DB01` | PostgreSQL | `statement_timeout` khi query chậm | Statement bị cancel, transaction được rollback/cleanup |
| `DB02` | PostgreSQL | Lock wait vượt `lock_timeout` | Phân biệt lock timeout với socket/connection timeout |
| `DB03` | PostgreSQL commit | Response COMMIT mất | Đọc committed state bằng reader độc lập |
| `REDIS01` | Redis | `GET` timeout | Không đồng nhất timeout với cache miss |
| `REDIS02` | Redis write | Reply `INCR` mất | Không retry mù quáng gây tăng hai lần |
| `REDIS03` | Redis cache | Connection fail sau DB commit | Fallback/invalidation recovery theo policy |
| `FLOW01` | HTTP→DB→Kafka→Inventory | HTTP caller cancel | Order/consumer vẫn xử lý theo durable workflow |
| `FLOW02` | Kafka→gRPC→DB | gRPC deadline sau provider commit | Idempotency/reconciliation, trạng thái cuối đúng |
| `FLOW03` | Full-flow | Kafka redelivery + HTTP retries | Một reservation/order business effect |
| `CI01` | Test suite | Chạy parallel, nhiều fault proxies | Không ảnh hưởng test khác, cleanup đúng |
| `CI02` | Test context | Container stop, cached client endpoint | Không reuse connection factory tới port đã stop |

### 24.1. Đặt tiêu chí PASS trước khi chạy

Với mỗi dòng chọn tối thiểu:

1. **Given**: trạng thái server/database/broker và fixture cụ thể.
2. **When**: hành động/fault có thời điểm được kiểm soát.
3. **Then tại caller**: status/exception/cancel/deadline.
4. **Then tại peer**: request receipt, ack, cancellation hoặc cleanup.
5. **Then tại durable state**: committed row, event/inbox marker, reservation ledger.
6. **Cleanup**: jobs/sockets/containers không làm bẩn run sau.

Không phải dòng nào cũng cần mọi Then; ví dụ test HTTP handshake không cần PostgreSQL. Điều quan trọng là **không tuyên bố vượt phạm vi**: client deadline test chỉ chứng minh deadline phía client nếu chưa quan sát peer hoặc business state.

## 25. Chẩn đoán theo giao thức khi test timeout/cancel thất bại

```mermaid
flowchart TD
    A["Integration test timeout / disconnect thất bại"] --> B{"Lỗi ở tầng nào?"}
    B -->|Không connect| C["DNS, mapped port, TCP, TLS, ACL, readiness"]
    B -->|Có connect, không response| D["Client deadline, server receipt, read timeout, resource contention"]
    B -->|Stream bị hủy| E["Subscriber cancel, HTTP2/gRPC/WS close, server cleanup"]
    B -->|Message chưa xử lý| F["Broker ack, group/queue, offset, requeue, consumer readiness"]
    B -->|DB/Redis outcome chưa rõ| G["Reader độc lập, commit state, idempotency, command replay"]
    C --> H["Ghi nhận boundary đã kiểm chứng"]
    D --> H
    E --> H
    F --> H
    G --> H
```

### Tình huống A: Client HTTP timeout nhưng Inventory có reservation

Đây là **ambiguous outcome** khi request được xử lý trước khi response mất. Kiểm tra server request journal, transaction commit timestamp, operation key và provider ledger. Nếu client retry, key phải giữ nguyên; không “sửa test” bằng cách mong DB không có row chỉ vì client không nhận 201.

### Tình huống B: WebClient `Mono.timeout` trả lỗi nhưng WireMock không nhận request

Timeout có thể xảy ra trước khi connect vì scheduler/pool/DNS latency. Kiểm tra effective base URL, proxy, timeout operator position và whether publisher đã subscribe. Đừng dùng `verify(1)` như oracle bắt buộc khi fault injection cố tạo timeout trước socket; nếu muốn kiểm tra **after-receipt timeout**, cần checkpoint server đã nhận request rồi mới bắt đầu chờ/hủy.

### Tình huống C: SSE client hủy nhưng server activeSubscriptions vẫn lớn hơn 0

Kiểm tra WebTestClient có bind tới **server thật** không, HTTP disconnect có được truyền đến server không, `doFinally` có gắn trên publisher đúng vị trí không, và cleanup có bất đồng bộ không. Đợi bounded server-side metric/close signal; không lấy client `thenCancel()` làm toàn bộ bằng chứng.

### Tình huống D: gRPC client nhận `DEADLINE_EXCEEDED` nhưng server vẫn xử lý

Kiểm tra handler có quan sát `Context.isCancelled()` không, có blocking JDBC/HTTP call không hỗ trợ hủy không, có thread/executor tách context không, và transaction đã commit trước khi deadline tới chưa. Server tiếp tục xử lý có thể là bug nếu contract yêu cầu stop-before-effect, nhưng cũng có thể đúng với operation đã commit/idempotent. Cần business-level outcome assertion.

### Tình huống E: WebSocket đóng bất thường mà test mong 1000

Nếu TCP bị reset, peer có thể không nhận Close frame và báo abnormal closure. Không assert close frame 1006; đó là reserved code. Chia test normal close handshake và abrupt disconnect. Kiểm tra session cleanup và replay command sau reconnect riêng.

### Tình huống F: Kafka future timeout nhưng consumer lại xử lý event

Producer có thể mất ack sau khi broker append record. Xem `delivery.timeout.ms`, broker ack/callback, eventId, consumer group, offset và committed state. Một producer timeout không tự chứng minh message không tồn tại. Nếu cùng event được gửi lại, dedupe business effect.

### Tình huống G: RabbitMQ consumer fail rồi message không quay lại

Kiểm tra ack mode (manual vs Spring AUTO vs broker auto-ack), message có bị ack sớm không, `basicNack(requeue=false)` hay DLX policy, TTL/max retries/dead-letter routing, queue binding và channel connection state. Không dùng Kafka offset model để giải thích RabbitMQ delivery semantics.

### Tình huống H: PostgreSQL query timeout xong các query tiếp theo đều lỗi

PostgreSQL transaction có thể đang ở trạng thái aborted sau statement error; cần rollback transaction trước khi reuse connection. Kiểm tra Spring transaction manager/connection pool và SQLSTATE, không coi đây là Redis/HTTP network failure. Khi kiểm tra committed state, dùng transaction/connection độc lập **sau** rollback completion.

### Tình huống I: Redis INCR trả timeout, counter tăng hai lần

Client đã retry command không idempotent sau khi response đầu bị mất. Điều chỉnh operation semantics bằng unique operation key, atomic dedupe script hoặc thiết kế counter update phù hợp; test command arrival/state ở Redis thật. Đừng map timeout thành “key chưa tồn tại” rồi retry vô hạn.

### Tình huống J: Test chạy riêng xanh, chạy cùng suite bị connection refused

Spring context cache có thể giữ client URL của container đã stop, một test khác vừa reset fault proxy, hoặc test dùng hardcoded localhost sai namespace. Kiểm tra container lifecycle, dynamic properties, health/readiness và quyền sở hữu resources. Không chỉ tăng timeout.

### Tình huống K: Test trả PASS khi không có side effect, nhưng CI sau đó thấy row mới

Assertion “row absent” chạy trước background worker hoàn tất. Dùng controlled completion/quiescence hoặc durable invariant và truy vấn committed state theo isolation đúng. Không dùng một lần `Thread.sleep` ngắn để kết luận absence tuyệt đối.

## 26. Chiến lược CI: kiểm tra nhiều protocol mà vẫn ổn định

Một suite đáng tin nên chia thành các tầng:

| Tầng | Mục tiêu | Công cụ | Không nên tuyên bố |
| --- | --- | --- | --- |
| Logic/unit | Deadline/backoff/idempotency decision | JUnit, fake clock, pure policy test | TCP disconnect đã được kiểm chứng |
| HTTP adapter | Timeout/status/client cancel và request journal | WireMock/MockWebServer qua socket | Provider production đã commit |
| gRPC adapter | Deadline/status/stream cancellation | In-process hoặc real TCP gRPC test server | In-process test đã chứng minh network |
| Messaging focused IT | Kafka/RabbitMQ ack/redelivery/session | Testcontainers broker thật | DB commit nếu chưa có DB |
| Database/cache focused IT | Statement timeout, uncertain commit, Redis command | PostgreSQL/Redis Testcontainers | Kafka/HTTP business flow |
| Fault-resilience IT | Reset/latency/partial disconnect | Toxiproxy/proxy test resources | Mọi deployment topology production |
| Full-flow critical IT | HTTP→DB→broker→provider→DB | Spring Boot + Testcontainers + stub/provider | Mọi combinations phiên bản và mọi lỗi |
| Deployment smoke/observability | Route, DNS, TLS, ACL môi trường deploy | Allowed test endpoint, metrics/traces | Chứng minh mọi side effect tương lai |

### 26.1. Resource budgets

- Mỗi lớp test cần deadline riêng, nhưng **test timeout** không thay application timeout.
- Dùng fixed/reproducible fault sequence và random business IDs.
- Startup broker/DB theo nhu cầu; không khởi động mọi dependency khi test chỉ cần HTTP timeout.
- Reuse image layers/container theo vòng đời context và isolation data hợp lý.
- CI nên giới hạn số destructive network tests chạy song song khi chúng dùng chung proxy/broker.
- Test bị fail phải reset toxics, release latches, close channels/sockets, dừng server và dọn fixture sở hữu.

### 26.2. Observability khi fail

Báo cáo nên ghi:

```text
operationKey       = reserve:it-order-57
protocol           = grpc
clientDeadlineMs   = 250
clientResult       = DEADLINE_EXCEEDED
serverReceived     = true
serverSawCancel    = true
providerCommitted  = true
retryCount         = 1
businessEffectCount= 1
```

Đây là ví dụ của **một scenario**, không phải kết quả bắt buộc cho mọi gRPC timeout. Mask credentials/authorization metadata, không đưa PII vào logs hoặc high-cardinality metric labels. Khi lỗi liên quan Kafka/AMQP, log eventId/group/queue/delivery state; khi lỗi DB, log SQLSTATE và transaction boundary; khi lỗi Redis, log command class và operation key đã sanitize.

### 26.3. Reproducibility và race windows

Các timing tests dễ flaky nếu đo chính xác millisecond trên CI runner. Khi có thể, dùng **checkpoint tạo điều kiện** (server nhận request → commit → test cắt response), thay vì chỉ chọn delay 200 ms và hy vọng fault xảy ra đúng lúc. Đặt timeouts hợp lý ở các barrier và `finally` release để test không treo khi failure.

### 26.4. Không dựa vào external production services

Test phải kết nối các dependencies **được phép dùng**: Testcontainers, service stub hoặc staging do nhóm quản lý. Không dùng credentials sản phẩm, endpoint production hay thao tác destructive lên shared environment chỉ để tái hiện disconnect. Nếu cần xác minh real provider compatibility, dùng contract verification và integration smoke có phép, ghi rõ scope.

## 27. Bài tập thực hành theo giao thức

### Bài A — HTTP timeout sau khi server đã nhận request

Dùng WireMock hoặc một HTTP test server có request-received barrier:

1. Cấu hình `POST /reservations` nhận request và đợi trước response.
2. Gửi qua WebClient với response timeout có giới hạn.
3. Assert client timeout/error đúng tầng, server journal có request.
4. Retry cùng idempotency key, assert request headers/body đồng nhất.
5. Nếu có test provider stateful, assert chỉ một committed reservation.
6. Thay bằng lỗi **connection refused** và giải thích vì sao journal lại có 0 request.

### Bài B — SSE và WebSocket disconnect

**SSE:** chạy WebFlux server trên random TCP port, tạo stream có hai event IDs, client consume hai events rồi cancel. Assert server resource trở về baseline và reconnect bằng `Last-Event-ID` nhận replay đúng theo contract.

**WebSocket:** client kết nối, gửi command có `commandId`, server commit, test ngắt socket trước acknowledgement. Reconnect/resend cùng ID và assert một business effect; tách case close handshake 1000 và abrupt disconnect, không gửi 1006 frame.

### Bài C — gRPC deadline/cancellation

Khởi động gRPC server thật (TCP) với `Reserve` RPC:

1. Server có request-received probe.
2. Client dùng `withDeadlineAfter(250, MILLISECONDS)`.
3. Server delay response sau khi nhận; client phải quan sát `DEADLINE_EXCEEDED`.
4. Server ghi nhận `Context.current().isCancelled()`/listener theo thiết kế.
5. Trường hợp A: server chưa commit gì trước cancel; kiểm chứng no effect sau cleanup.
6. Trường hợp B: server commit trước mất response; query state rồi retry cùng operation key, kiểm chứng một effect.
7. So sánh với gRPC in-process test và nói rõ vì sao nó không kiểm tra TCP.

### Bài D — Kafka producer và consumer qua broker thật

Khởi động Kafka Testcontainer, topic và consumer group riêng:

- Publish E, chờ producer ack; consumer thật xử lý và commit DB.
- Ngắt sau consumer DB commit nhưng trước offset commit bằng checkpoint có kiểm soát.
- Restart/rejoin consumer, assert E có thể được giao lại nhưng không tạo effect trùng.
- Tạo producer timeout sau append/before ack bằng fault setup nếu infrastructure hỗ trợ; xác minh eventId/reconciliation.
- Phân biệt `future.get(timeout)` với Kafka `delivery.timeout.ms`.

### Bài E — RabbitMQ ack/nack và connection loss

Khởi động RabbitMQ Testcontainer, queue/test exchange riêng:

1. Publish message có application message ID duy nhất.
2. Consumer nhận và commit business row nhưng trì hoãn `basicAck`.
3. Đóng consumer channel; kiểm tra broker requeue/redelivery theo queue policy.
4. Consumer xử lý lại; assert một business effect và ack đúng.
5. Thử `basicNack(requeue=false)` với DLX, so sánh với auto-ack.
6. Giải thích khác biệt giữa publisher confirm và consumer acknowledgement.

### Bài F — PostgreSQL và Redis ambiguous outcomes

**PostgreSQL:** chạy query có `statement_timeout` trên Testcontainer, assert statement cancellation và transaction cleanup. Tạo trường hợp application không nhận commit response (nếu fault tooling cho phép), dùng reader mới query committed state trước quyết định retry.

**Redis:** cho `INCR` tới Redis rồi làm mất reply; sau timeout đọc counter từ connection mới. Thử retry mù quáng và giải thích duplicate increment. Đề xuất cách đạt idempotency bằng command design hoặc atomic Lua script có operation key.

### Bài G — Cắt đứt kết nối ở năm thời điểm

Với một `POST /reservations` có idempotency key K, thử chèn fault:

1. Trước DNS/connect.
2. Sau TCP connect trước khi body hoàn tất.
3. Sau server receipt trước DB commit.
4. Sau DB commit trước HTTP response.
5. Sau HTTP response headers trước khi body hoàn tất.

Với từng điểm, lập bảng **client result / server receipt / committed state / retry decision**. Giải thích vì sao không thể dùng một “HTTP timeout test” duy nhất để bao phủ cả năm.

### Câu hỏi tự kiểm tra

1. Timeout của `Future.get` có tự cancel Kafka producer send không?
2. `Mono.timeout` có bảo đảm remote HTTP server rollback không?
3. HTTP 504 khác một client-side socket timeout như thế nào?
4. Một TCP connection HTTP/2 có thể chứa mấy streams, và `RST_STREAM` khác TCP reset ra sao?
5. Vì sao `StepVerifier.thenCancel()` trong SSE test chưa đủ để khẳng định server cleanup?
6. Close code 1006 có được gửi trong WebSocket Close frame không?
7. gRPC `DEADLINE_EXCEEDED` có tương đương chắc chắn với Inventory không có reservation không?
8. In-process gRPC test và gRPC test qua TCP khác nhau về bằng chứng gì?
9. Kafka producer ack có chứng minh consumer đã commit DB không?
10. Vì sao Kafka consumer commit DB rồi crash trước offset commit có thể gây redelivery?
11. RabbitMQ delivery tag có phù hợp làm idempotency key xuyên reconnect không?
12. PostgreSQL `statement_timeout` khác Hikari connection acquisition timeout ra sao?
13. Redis `INCR` được thực thi rồi mất reply có thể tạo lỗi gì khi retry?
14. Vì sao idempotency key phải ổn định giữa các HTTP retries và Kafka redeliveries?
15. Một assertion row không tồn tại ngay sau timeout có chứng minh không có effect trong tương lai không?
16. Nếu JUnit và service chạy trên Docker containers khác nhau, `localhost` trỏ về đâu?

## 28. Checklist trước khi merge bộ test timeout, cancellation và mất kết nối

### 28.1. Phạm vi bằng chứng

- [ ] Mỗi test ghi rõ **giao thức**, caller/peer, operation key và boundary được kiểm chứng.
- [ ] Phân biệt client timeout với HTTP/gRPC response status thực sự nhận.
- [ ] Phân biệt cancellation của subscriber/future với cancellation đã được peer nhận.
- [ ] Không suy **socket close = transaction rollback** hoặc **timeout = provider chưa xử lý**.
- [ ] Có server receipt/request journal/handler probe khi cần chứng minh request đã tới đích.
- [ ] Có committed-state reader/provider ledger khi cần chứng minh effect bền vững.
- [ ] Tên test mô tả chính xác: policy unit test, socket integration, broker integration hoặc full-flow.

### 28.2. HTTP, HTTP/2 và streaming

- [ ] HTTP 408/504 được phân biệt với connect/read timeout phía client.
- [ ] HTTP 503 stub response không được gọi nhầm là TCP connection failure.
- [ ] HTTP write retry giữ cùng idempotency key xuyên attempts.
- [ ] Với HTTP/2, phân biệt `RST_STREAM`, `GOAWAY` và TCP reset; không dùng HTTP/1.1 test làm bằng chứng cho HTTP/2 frames.
- [ ] SSE client cancellation được xác minh bằng **server-side resource cleanup**, không chỉ `thenCancel()`.
- [ ] SSE `Last-Event-ID`/resume/replay được test khi thuộc contract.
- [ ] Lỗi SSE sau response headers không bị assert thành HTTP 500 mới.
- [ ] WebSocket normal close handshake và abrupt disconnect là hai scenarios tách biệt.
- [ ] Test không cố gửi WebSocket close code 1006 trong Close frame.
- [ ] WebSocket messages có command IDs/ack semantics khi cần retry sau reconnect.

### 28.3. gRPC

- [ ] gRPC client deadline được thiết lập thực, status code được assert qua `Status.Code`.
- [ ] `DEADLINE_EXCEEDED`, `CANCELLED` và `UNAVAILABLE` được phân loại riêng.
- [ ] Server gRPC có observable cancellation/cleanup nếu test yêu cầu điều đó.
- [ ] Streaming message count không bị coi là committed business effect count.
- [ ] In-process gRPC test không tuyên bố đã kiểm tra TCP/TLS.
- [ ] Deadline propagation giữa các hops được assert nếu nghiệp vụ phụ thuộc remaining budget.
- [ ] Retry gRPC write được bảo vệ bằng idempotency/reconciliation khi outcome không chắc.

### 28.4. Kafka và AMQP

- [ ] Kafka producer `send` invocation, future ack và consumer commit được đo riêng.
- [ ] `Future.get(timeout)` không bị nhầm thành hủy broker record.
- [ ] Kafka consumer group assignment/readiness được kiểm tra trước khi publish test event.
- [ ] Test redelivery sau DB commit trước offset commit giữ đúng eventId và một business effect.
- [ ] Rebalance/stop/pause consumer không bị suy thành rollback DB.
- [ ] RabbitMQ publisher confirms được phân biệt với consumer `basicAck`.
- [ ] RabbitMQ `basicNack`, requeue, DLX, auto/manual ack mode đúng cấu hình sản phẩm.
- [ ] AMQP delivery tag không bị dùng làm idempotency key xuyên reconnect.
- [ ] Broker disruptions được tạo trên test resources riêng, không ảnh hưởng suite chạy song song.

### 28.5. PostgreSQL, Redis và transaction

- [ ] PostgreSQL connect/pool timeout khác statement/lock timeout và transaction timeout.
- [ ] Test cần commit dùng reader transaction độc lập sau completion; không chỉ `saveAndFlush`.
- [ ] Statement cancellation xử lý rollback/transaction-aborted state đúng.
- [ ] Mất commit response không tự được diễn giải thành rollback.
- [ ] `@Transactional` trên JUnit thread không được coi là bao trùm HTTP server/Kafka worker thread.
- [ ] Redis command timeout không tự bị coi là cache miss hoặc write chưa chạy.
- [ ] Không retry mù quáng Redis `INCR`/`LPUSH`/stateful writes khi outcome chưa rõ.
- [ ] Redis và PostgreSQL không bị coi là một transaction distributed atomic.

### 28.6. Fault injection và CI

- [ ] Fault được đặt tại **đúng thời điểm**: trước send, sau receive, sau commit hoặc trước ack/response.
- [ ] Test sử dụng deadline/checkpoint/latch có giới hạn, không phụ thuộc ngủ cố định để bắt race.
- [ ] Spring TestContext, Testcontainers dynamic ports và connection pools trỏ đúng endpoint.
- [ ] Docker host JVM vs container-to-container networking được thiết kế đúng.
- [ ] Toxiproxy thật sự nằm trong đường request, không bị application bypass.
- [ ] TLS tests giữ hostname/certificate verification đúng thay vì tắt để xanh.
- [ ] Fixture có unique eventId/operationKey/tenant IDs, retries giữ key ổn định trong cùng operation.
- [ ] Cleanup giải phóng SSE/WebSocket/gRPC streams, RabbitMQ channels, Kafka consumers, HTTP pools và fault proxies.
- [ ] Không dùng `FLUSHDB`, `TRUNCATE`, reset WireMock chung hoặc stop shared broker trong test parallel không cô lập.
- [ ] Spring context cache không giữ clients đến Testcontainers đã dừng.
- [ ] CI logs nêu status, attempts, correlation ID, peer receipt và committed outcome, không lộ secrets/PII.
- [ ] Timeout của JUnit dùng để giới hạn bài test, không bị xem như timeout của protocol.

## 29. Tổng kết

**Timeout, cancellation và mất kết nối là ba khái niệm liên quan nhưng không thay thế nhau.** Timeout mô tả một deadline đã hết; cancellation là tín hiệu caller không còn muốn tiếp tục theo dõi hoặc xử lý; disconnect là sự cố/đóng kênh vận chuyển. Tín hiệu đó có thể làm một HTTP exchange, gRPC call, SSE/WebSocket stream hoặc broker connection dừng ở một phía, **nhưng không tự đảo ngược các tác dụng phụ đã commit**.

Theo từng giao thức, bằng chứng cần khác nhau: **HTTP** kiểm tra response vs transport failure và server request journal; **HTTP/2** phân biệt stream reset với connection reset; **SSE/WebSocket** quan sát close/reconnect/replay và resource cleanup; **gRPC** kiểm tra deadlines, status và server cancellation context; **Kafka** phân biệt producer ack, consumer offset và business transaction; **RabbitMQ/AMQP** xét delivery ack/nack/requeue; **PostgreSQL** đọc committed state từ transaction độc lập; **Redis** coi command timeout là kết quả có thể chưa rõ, nhất là với thao tác không idempotent.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, hãy kết hợp **JUnit 5, Spring TestContext, Testcontainers, HTTP/gRPC test servers, fault proxy, PostgreSQL/Kafka/Redis thực, fixture cô lập và polling có giới hạn**. Một integration test đáng tin không dừng ở thông báo “timeout đã xảy ra”, mà trả lời đủ các câu hỏi: **ai hết thời gian, tín hiệu hủy có tới peer không, request/message đã được nhận chưa, tác dụng phụ nào đã commit, retry có giữ operation identity không, và tài nguyên có được giải phóng an toàn trên CI hay không?**
