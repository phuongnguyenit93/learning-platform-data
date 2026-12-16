# Handling Timeouts, Cancellation, and Disconnections Across Protocols

## 1. The Problem: Client Reports Timeout — Is the Server Still Processing?

Order Service sends a stock reservation request to Inventory. After 500 ms, the HTTP client times out. A test that only checks for `TimeoutException` and concludes Inventory never created a reservation is flawed. In reality, Inventory may have received the request, committed the reservation, and simply lost the response on the way back. Retrying with a new idempotency key could reserve stock twice.

Another scenario: a Kafka consumer stops receiving messages because the broker disconnected; developers call that "the request was cancelled", even though Kafka has no HTTP-like request/response lifecycle. When the consumer reconnects, messages may be redelivered from the last committed offset—even after a business transaction already processed them. Or a gRPC streaming client hits its deadline: the client observes `DEADLINE_EXCEEDED`, while the server handler may keep working unless code checks cancellation.

All three situations use words like **timeout, cancellation, and disconnection**, yet their semantics and test evidence differ sharply.

This lesson belongs to the **Service Protocols** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. The module focuses on designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies—practicing **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build stable CI suites.

After this lesson, you will be able to:

- Distinguish **caller deadline/timeout**, **cancellation signal**, **transport disconnect**, and **committed business effect**.
- Compare semantics across HTTP/1.1, HTTP/2, gRPC unary/streaming, SSE, WebSocket, Kafka, AMQP, PostgreSQL, and Redis.
- Identify the exact verification points: client error/status, server receipt, server cancellation hook, broker acknowledgment, consumer processing, or database commit.
- Inject controlled timeouts, connection resets, TLS failures, dropped responses, and broker disconnects using test servers, Testcontainers, or fault proxies.
- Verify retries, idempotency, transactions, resource cleanup, and final state after one party stopped waiting.
- Build test matrices and fixtures that stay flake-free in CI without relying on `Thread.sleep` or mock invocations as end-to-end proof.

**Core message:** *the client stopped waiting* differs from *the server stopped processing*; *the socket closed* differs from *the business transaction rolled back*; and *an unacknowledged message* differs from *an unprocessed message*.

## 2. Running Example: Order, Inventory, and Their Boundaries

The Order system executes this workflow:

1. HTTP client calls `POST /orders`.
2. Order API writes `orders` and `outbox_events` to PostgreSQL in one transaction.
3. Outbox publisher sends `order.created` to Kafka.
4. Reservation consumer receives the event and calls Inventory over HTTP or gRPC.
5. Inventory records the reservation and replies.
6. Consumer commits the order as `CONFIRMED` or `REJECTED`, writing an idempotency/inbox marker if designed to do so.
7. Client tracks progress via `GET /orders/{id}`, SSE, or WebSocket.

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

Each leg has its own "the other side vanished" failure mode:

| Boundary | Who Detects Failure? | Default Impact to Account For |
| --- | --- | --- |
| HTTP client → Order API | Client, gateway, or server | Missing response does not mean Order failed to commit |
| HTTP/gRPC → Inventory | Client, server, or proxy | Deadline/cancel does not automatically roll back reservation |
| Outbox publisher → Kafka | Producer callback/future/transaction coordinator | Lost ack leaves publish outcome ambiguous |
| Kafka → consumer | Poll/heartbeat/group coordinator | Uncommitted offset can trigger redelivery |
| Consumer → PostgreSQL | Transaction manager/driver | Rollback applies only to that DB transaction |
| SSE/WebSocket → UI | Client/server/transport | Stream stopping does not prove workflow stopped |
| Service → Redis cache | Redis client/pool | Command timeout can still leave side effects applied in Redis |

No single `@Timeout` or `try/catch` covers all of these boundaries.

## 3. Four States to Name Accurately

### 3.1. Timeout: An Observation Time Limit

A timeout may be enforced by the **client**, **proxy/gateway**, **server**, **broker**, **database**, or **JUnit test harness**. When time expires, software may throw an error, close a connection, send a cancel signal, or merely stop waiting. What happens to work **running elsewhere** must be verified separately.

For example, `future.get(2, TimeUnit.SECONDS)` timing out only means the calling thread waited more than two seconds; it **does not automatically cancel the future** or prove an HTTP/Kafka write stopped. `Mono.timeout(Duration.ofSeconds(2))` cancels the upstream subscription on expiry, yet publisher cancellation does not roll back a remote provider.

### 3.2. Cancellation: A Request That Results Are No Longer Needed

Cancellation usually originates from the subscriber/caller and travels **upstream** against the flow of work. In Reactor, `cancel()` is a Reactive Streams signal from subscriber to publisher—**not** `onComplete` or `onError` flowing downstream. In gRPC, cancelling an RPC is a dedicated call state; the server can observe context cancellation. In WebSocket, closing a session uses a close handshake. In Kafka, dropping a subscription or closing a consumer is not "cancelling" an already-processed message.

### 3.3. Disconnection: Transport-Layer Failure

TCP resets, EOF, TLS handshake failures, DNS lookup failures, broker disconnections, and connection pool exhaustion are not HTTP response statuses. Without a decoded response, you cannot assert `HTTP 503` just because the server was unreachable. Sometimes **the request reached the server while the response was lost**; this is the root of uncertain outcomes.

### 3.4. Business Outcome: Final Durable State

A reservation written to Inventory DB, an order committed in PostgreSQL, a Kafka message accepted by the broker, or an event processed by a consumer are **independent milestones** from client-side error signals. To claim "zero side effects", observe business state or durable records at the appropriate boundary.

### 3.5. Distinction Matrix

| Symptom | What Client May See | What Server/Provider State Might Be | Valid Conclusion |
| --- | --- | --- | --- |
| Client times out before opening socket | Connection/timeout error | Never saw that request | No HTTP request at target, verify where measured |
| Client times out after sending request | Timeout error | May have processed and committed | Outcome unknown |
| Client cancels subscription | Client-side cancellation | May see disconnect/cancel, or keep working | Caller stopped observing only |
| TCP reset mid-response | I/O error | May already have committed | Needs idempotency/reconciliation |
| Server returns HTTP 503 | 503 response | Received/replied over HTTP | Server responded; other transactions unknown |
| gRPC returns `DEADLINE_EXCEEDED` | RPC status error | Handler may have received/hit deadline | Does not imply rollback |
| Kafka producer future times out | Wait for ack expired | Broker may or may not have appended | Do not assume "message not published" |
| Kafka consumer loses session | Rebalance/disconnect | DB processing may have committed | Redelivery depends on offset/ack |

## 4. Protocol Map: Where Do Timeouts and Cancellations Differ?

| Protocol / Interaction | Common Timeouts / Deadlines | Cancellation / Close | Disconnection and Recovery |
| --- | --- | --- | --- |
| HTTP/1.1 REST | Connect, response/read, gateway timeout, app deadline | Close socket or cancel client future/publisher | TCP FIN/RST, retry with idempotency |
| HTTP/2 | Stream/request deadline, connection idle timeout | `RST_STREAM` cancels one stream; connection carries many streams | `GOAWAY`, connection reset, retry/resumption per client/protocol |
| gRPC unary | RPC deadline, propagated budget if configured | gRPC cancellation/context status | `CANCELLED`, `DEADLINE_EXCEEDED`, `UNAVAILABLE`; cause varies |
| gRPC streaming | Call deadline, configured heartbeats/keepalives | Cancel call/stream; observer lifecycle | Stream ends/errors, application resume token if any |
| SSE | HTTP connect/idle/read timeout, heartbeats | Client closes subscription/HTTP stream | Browser/client may reconnect; `Last-Event-ID` if supported |
| WebSocket | Handshake timeout, ping/pong/idle/app deadline | Close handshake, close codes | TCP drop, reconnect per application protocol |
| Kafka producer | Request timeout, delivery timeout, metadata/connect timeout | Future cancellation does not revoke broker writes | Producer reconnect/retry; ack ambiguity |
| Kafka consumer | Poll/heartbeat/session timeouts | Stop polling/close, partition revocation | Group rebalance, replay from committed offsets |
| AMQP/RabbitMQ | Connection/heartbeat/publisher confirm timeout | Cancel consumer subscription, ack/nack delivery | Channel/connection close, unacked deliveries may requeue |
| PostgreSQL/JDBC | Connect, statement, lock, transaction timeout | Statement/query cancel when supported | Connection invalidation; commit/rollback outcome must be verified |
| Redis | Connect, socket command timeout | Client stops waiting/closes connection | Command may already have executed; write retries depend on semantics |

**Reading the table properly:** not every protocol has an equivalent "cancel". Kafka `consumer.close()` does not undo a committed business effect; gRPC cancellation can notify the server handler directly; SSE is a one-way HTTP stream; WebSocket has its own close handshake.

## 5. Layering Deadlines to Avoid Nested Timeout Mismatches

A request crossing multiple hops has **multiple clocks**:

```mermaid
flowchart LR
    U["User/client deadline"] --> GW["Gateway timeout"]
    GW --> API["Order API budget"]
    API --> HTTP["Inventory client timeout"]
    HTTP --> PROV["Inventory server deadline"]
    API --> DB["PostgreSQL statement timeout"]
    API --> K["Kafka send/ack deadline"]
```

Illustrative budgets:

| Layer | Deadline / Budget |
| --- | ---: |
| Client waiting for synchronous response | 4 seconds |
| API gateway | 3.5 seconds |
| Order handler | 3 seconds |
| Inventory overall retry budget | 2 seconds |
| Each Inventory HTTP attempt | 500 ms |
| PostgreSQL statement timeout | 800 ms |

If the HTTP client allows `3 attempts × 500ms` plus `200ms + 400ms` backoff, outbound calls alone can consume **2.1 seconds** plus overhead—exceeding the 2-second budget. Retry policies must inspect remaining deadline rather than blindly honoring `maxAttempts`.

### 5.1. Per-Attempt vs. Overall Timeout

\[
T_{\text{logical-operation}}
\approx \sum_{j=1}^{N} T_{\text{attempt},j}
+ \sum_{j=1}^{N-1} T_{\text{backoff},j}
\]

This is an approximation, not exact measurement: DNS, TLS handshakes, connection pools, queuing, jitter, and thread scheduling alter the total. Tests should assert that **the operation stays within an acceptable deadline** with reasonable margin and triggers no further retries after the budget expires.

### 5.2. Deadline Propagation Must Be Verified Across Boundaries

If an API receives a deadline and calls gRPC, the stub can use `withDeadlineAfter(...)` based on **remaining budget**. If the API drops the deadline, downstream can keep working long after the upstream client gave up. Over HTTP, deadline/correlation headers follow a **custom contract**, not automatic HTTP behavior. Tests must verify outbound headers/metadata and that downstream deadlines actually enforce bounds.

### 5.3. Unit Test Policies First, Integration Test Transport Second

Deadline/backoff/jitter calculations suit unit tests with fake clocks. TCP sockets, gRPC deadline statuses, Kafka sessions/offsets, and PostgreSQL statement cancellation require real integration tests; virtual time **does not make sockets or Docker run faster**.

## 6. Observe Evidence at Three Boundaries Minimum

When testing timeout/cancellation faults, a single counter rarely suffices. Specify:

1. **Client boundary:** exception/status, deadline, attempt count, cancellation.
2. **Transport/server boundary:** did the server receive the request/frame/record, and did the connection/stream close?
3. **Durable business boundary:** did the database/broker/provider apply or commit an effect?

Example for Inventory HTTP:

```text
operationKey = reserve:order-42
clientAttempts = 2
inventoryHttpRequestsReceived = 2
inventoryReservationsCommitted = 1
clientResult = TIMEOUT
```

This can be the **valid outcome of an idempotent provider**: the client timed out yet Inventory reserved stock exactly once. A test asserting only `expectError(TimeoutException.class)` fails to protect the "never reserve twice" invariant.

### 6.1. Correlation ID and Idempotency Key Have Different Roles

- **Correlation ID:** links logs/traces of one workflow across HTTP/Kafka/gRPC; may vary per attempt if linked.
- **Idempotency key:** identifies **one business operation** so duplicate attempts never create duplicate business effects; must remain identical across retries/redeliveries.
- **Event ID:** identifies a message/event for consumer deduplication; the same event may be redelivered.
- **Request/attempt ID:** distinguishes individual transport attempts for counting, timing, and fault injection.

Never generate a fresh random idempotency key on every HTTP retry, and never place user tokens or PII inside correlation ID metric labels.

## 7. HTTP REST: Status Responses, Transport Errors, and Ambiguous Outcomes

In HTTP/1.1 or HTTP/2 REST, clients see three outcome categories:

- **HTTP response received:** 200/201/400/429/503/504...; status/body reflect what the server/gateway returned per contract.
- **No valid response:** DNS/TCP/TLS failure, connection closed/reset, or read timeout before receiving a complete response.
- **Caller cancelled:** subscription/future cancelled, socket closed, or API deadline expired; the server may already have received the request.

### 7.1. HTTP 408 and 504 Do Not Cover Every Timeout

`408 Request Timeout` is an **HTTP status** sent by a server that did not receive a complete request within its limit; `504 Gateway Timeout` comes from a gateway/proxy when upstream fails to respond in time. Both differ from a client-side `java.net.SocketTimeoutException`, Reactor `TimeoutException`, or a reset connection yielding no HTTP response.

Some reverse proxies log **499** in access logs when clients close early; that is not a standard response browsers reliably receive. Never assert a client receives HTTP 499 just because proxy logs record 499.

### 7.2. Server Can Complete After the Client Stops Waiting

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

**Appropriate test:** a stateful provider test double or stub records the first request and creates an observable effect **before delaying the response**, letting the client time out and retry with the **same key**. Assert two request arrivals and only one business effect; a plain WireMock response sequence proves only that the client reused the key, not that Inventory actually deduplicates.

### 7.3. Effect of HTTP Methods

`GET`, `PUT`, and `DELETE` carry protocol-level idempotency semantics by definition, yet that does not guarantee every implementation is free of indirect side effects or safe to retry in every state. `POST` is not idempotent by default; retrying writes demands an explicit idempotency/reconciliation policy. An immediate proxy 503 before forwarding differs from a 503 returned by Inventory **after** attempting a DB write.

## 8. WebClient Integration Test: Server Receives Request Yet Client Times Out

In Spring WebFlux `WebClient`, distinguish at least two timeout layers:

- Reactor Netty `HttpClient.responseTimeout(...)` enforces an **HTTP transport/response timeout** on the connector.
- `Mono.timeout(...)` is a **Reactor operator** firing when the publisher fails to emit in time, cancelling upstream.

They can throw different exceptions/causes. When both are active, tests must know which timeout triggers first.

### 8.1. WireMock Test Over a Real Socket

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

This example uses WireMock, Spring `WebClient`, Reactor Netty, `StepVerifier`, and JUnit 5. Exact exception types/cause chains can vary across connectors/versions, so production-grade code should normalize them into a **domain transport timeout error** and assert that stable classification. The `verify(1)` journal check proves the request **reached WireMock**, not that production Inventory committed.

**CI stability:** 1200 ms delay vs. 250 ms client timeout gives a wide margin, yet on severely overloaded machines the request might not reach the server before timeout/reconnect occurs. Use a test server with a request-received barrier before delaying the response to make the race exact. Avoid relying solely on `Thread.sleep` in test threads for synchronization.

### 8.2. Testing WebClient Cancellation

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

This snippet illustrates **Reactor subscriber cancellation**; it does not prove the request ever left for the server (cancellation can occur before connecting), nor does it prove server resource cleanup. To test server-side cleanup, use a "request started/stream opened" barrier, an observable server-side cancel/disconnect probe, and bounded waiting for cleanup.

### 8.3. Distinguishing Errors by Layer

| Scenario | Mock Server Sees Request? | What Client Observes |
| --- | --- | --- |
| HTTP 503 response | Yes | HTTP status/response exception |
| Read timeout after request | Possibly yes | Connector timeout/transport error |
| `Mono.timeout` before upstream emits | Maybe yes, maybe no | Operator `TimeoutException`, upstream cancel |
| Connection refused | No | Connect/transport error, no HTTP status |
| TLS hostname/trust mismatch | Usually no parsed HTTP request | TLS handshake error |
| Client cancels before connecting | No | Subscription cancellation, no HTTP response |

## 9. HTTP/2: Cancelling a Stream Does Not Close the Entire Connection

HTTP/2 multiplexes many streams over a single TCP/TLS connection. When one request/stream cancels, client or server sends `RST_STREAM` for **that stream only**; sibling streams on the same connection continue. Sending `GOAWAY` signals connection shutdown and informs the peer which streams were processed at the protocol level.

### 9.1. Never Count TCP Connections to Infer Request Counts

A single HTTP/2 connection can serve many concurrent requests. Observing one TCP connection alongside three stream attempts is completely consistent. Count **HTTP requests/streams** via server instrumentation; capture wire-level frames only when genuinely testing the HTTP/2 transport protocol.

### 9.2. Connection Reset vs. Stream Reset

| Fault | Scope | Possible Impact |
| --- | --- | --- |
| `RST_STREAM` | One HTTP/2 stream | That RPC/request terminates; other streams survive |
| `GOAWAY` | One HTTP/2 connection | Client stops opening new streams and decides reconnect/retry per policy |
| TCP reset | Entire underlying connection | Multiple in-flight streams affected |
| Idle timeout | Connection or stream depending on proxy | Client may reconnect; streaming needs heartbeats |

Integration tests using HTTP/1.1-only WireMock prove nothing about `RST_STREAM`/`GOAWAY` semantics. When testing HTTP/2, enable HTTP/2 on both server and client with matching fault injection or frame observability. Never label an HTTP/1.1 `WebClient.thenCancel()` test as "HTTP/2 cancellation tested".

### 9.3. When the Client Cancels, the Server May Still Write to the Database

Even after `RST_STREAM` reaches the server, the HTTP handler may already have updated and committed the database. If the business operation carries an idempotency key, retries over another connection must reconcile against the same operation. Proving an operation stops writing on cancel requires a **cancellation-aware server implementation** and tests inspecting committed state, not just cancel frames.

## 10. Server-Sent Events (SSE): Client Leaves Stream Yet Workflow Lives On

SSE uses a **unidirectional streaming HTTP response** from server to client, typically `Content-Type: text/event-stream`. When the client stops reading, disconnects, or cancels its subscription, the server detects the disconnect via the HTTP stack; this **does not automatically stop** the Order workflow from creating orders, writing PostgreSQL, or processing Kafka.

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

### 10.1. Cancellation and Server Resource Cleanup

If the server maintains a subscription, cursor, or listener per SSE client, disconnecting must free those resources. With WebFlux:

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

`orderEvents` and `streamMetrics` are illustrative collaborators. `doFinally` runs when that pipeline finishes via complete/error/cancel; depending on HTTP stack and network timing, disconnect detection can lag. Metrics update only when the pipeline terminates, not instantaneously upon client `cancel`.

### 10.2. Testing SSE Over a Real HTTP Server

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

Assumes `webTestClient` is bound with **bindToServer()** against a real WebFlux port, the event source emits two deterministic states, and server metrics provide an observable test probe; all must be wired in fixtures. Using `bindToController` or `@WebFluxTest` tests a mock exchange and never proves network disconnects. `thenCancel()` proves cancellation of the **client body subscription**; separate server-side cleanup assertions protect the resource lifecycle.

### 10.3. Reconnect and Last-Event-ID

Browser `EventSource` automatically reconnects when SSE drops. If the server supports event IDs and replay, clients send `Last-Event-ID`; exact resume semantics belong to the application contract. Tests should:

1. Receive event `id=evt-101`.
2. Drop connection before the next event.
3. Reconnect with `Last-Event-ID: evt-101` via the client API.
4. Assert the server **neither drops nor duplicates business state** per replay/deduplication policy.

A replayed SSE event does not mean the Order was recreated. Consumer UIs should track event IDs/versions or update state from authoritative snapshots.

### 10.4. Errors After HTTP 200 Already Committed

Once the server sends 200 headers and initial events, a later exception cannot rewrite the already-sent HTTP status to 500. The failure may terminate the stream or emit a contract-defined `error` **data event** before closing. Never use `expectStatus().is5xxServerError()` to test errors occurring after SSE streaming has begun.

## 11. WebSocket: Close Handshake, Ping/Pong, and Reconnect

WebSocket begins with an HTTP upgrade handshake (typically `101 Switching Protocols` in HTTP/1.1) and then uses bidirectional frames. It differs from SSE because clients **also send messages** over the same connection. Distinguish:

- **Application message acknowledgment:** server confirms processing per application contract.
- **WebSocket close frame:** endpoint requests session termination with a close code.
- **Ping/Pong:** protocol-level liveness check; does not prove business messages committed.
- **Transport loss:** TCP reset/EOF, potentially without a clean close frame.

### 11.1. Close Codes to Know

| Code | General Meaning | Notes |
| --- | --- | --- |
| `1000` | Normal closure | Both sides close cleanly per contract |
| `1001` | Going away | E.g., browser/tab/server shutting down |
| `1008` | Policy violation | Common for WebSocket policy rejections |
| `1011` | Server internal error | Unexpected failure preventing fulfillment |
| `1006` | Abnormal closure (reserved) | **Must never be sent** in a Close frame; local observation when close handshake is missing |

Never write a WebSocket server test sending close frame code `1006`; it is a reserved code. Simulate a network disconnect/abrupt close and verify the client reports abnormal closure per library and contract.

### 11.2. Subscriber Cancellation Does Not Replace the Close Handshake

In WebFlux WebSocket clients, cancelling a message-receiving `Flux` affects session lifecycle depending on pipeline composition. When business rules require close frame `1000` and server subscription cleanup, tests must verify **close status and resource cleanup**. Never infer from `StepVerifier.thenCancel()` that the peer received a close frame.

### 11.3. Testing Disconnection Between Message and Acknowledgment

```text
Client -> WS: {"commandId":"cmd-42","type":"confirm-order"}
Server -> PostgreSQL: COMMIT order confirmation
TCP connection drops before WS ack
Client reconnects and resends cmd-42
```

If the server handles `commandId` idempotently, zero duplicate effects occur. Tests must inspect committed DB state or the command ledger; a lost message delivery acknowledgment **never rolls back the database**.

### 11.4. Reconnect Is Application Behavior

The WebSocket protocol provides no built-in replay of missed business messages. Reconnecting clients need application-defined subscription cursors/sequences, snapshots, or resume protocols. Testing "socket reconnected successfully" does not prove events emitted while offline were recovered.

## 12. gRPC Unary: Deadlines and Cancellation Have Dedicated Statuses

gRPC normally uses HTTP/2 and Protocol Buffers. A **deadline** is how long the caller wants the RPC to take; the gRPC client returns `DEADLINE_EXCEEDED` if results do not arrive in time. Callers can also cancel explicitly, yielding `CANCELLED` from the corresponding perspective. However, server handlers may **already have executed side effects** before deadlines/cancellations are observed.

### 12.1. Relevant gRPC Statuses

| Status Code | Common Cause | What Not to Infer |
| --- | --- | --- |
| `DEADLINE_EXCEEDED` | RPC time limit expired | Server definitely did not process |
| `CANCELLED` | RPC cancelled | Business effects rolled back |
| `UNAVAILABLE` | Service/network currently unavailable | Application necessarily returned HTTP 503 |
| `RESOURCE_EXHAUSTED` | Server quota/resource/flow-control limits | Retrying is always safe |
| `INVALID_ARGUMENT` | Invalid request | Retrying identically could help |
| `INTERNAL` | Internal/protocol failure | Future retries will succeed |

Statuses are not always 1:1 HTTP status mappings: gRPC defines its own status codes, and HTTP/2/transport errors are translated by client libraries. Tests should assert `Status.Code`, trailers/metadata, and server-side outcomes per contract instead of asserting "HTTP 504" on every gRPC deadline.

### 12.2. Java Client with a Deadline

```java
@Test
void givenSlowGrpcProvider_whenDeadlineExpires_thenClientGetsDeadlineExceeded()
        throws Exception {
    ManagedChannel channel = ManagedChannelBuilder
        .forAddress("localhost", grpcServerPort)
        .usePlaintext() // Only in test environments not requiring TLS.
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

`InventoryGrpc`, `ReserveRequest`, and `grpcServerPort` are illustrative generated/server setups from a project `.proto`. The test requires a **real gRPC server on a TCP port** configured to respond **after** 250 ms with deterministic readiness. `usePlaintext()` is strictly for local integration tests; never disable TLS in environments testing security.

Using `InProcessServerBuilder` and `InProcessChannelBuilder` tests gRPC semantics and serialization **without a real TCP socket**. Distinguish the two levels in test names and conclusions.

### 12.3. Observing Cancellation on the Server

Inside gRPC Java server handlers, code can inspect `Context.current().isCancelled()`, attach cancellation listeners, or use server-call APIs. Handlers must halt cancellable work, free resources, and enforce transaction semantics; `Context.isCancelled()` **does not automatically cancel** JDBC transactions, Kafka sends, or outbound HTTP calls.

Example verification flow:

1. Server marks "RPC received" via a test probe.
2. Server delays response without blocking event-loop/transport threads indefinitely.
3. Client hits deadline and receives `DEADLINE_EXCEEDED`.
4. Test waits for server cancellation observation when the service is designed to be cancellation-aware.
5. Test queries committed business state to confirm whether a reservation exists.

### 12.4. Propagating Deadlines Across a gRPC Chain

If Order → Inventory → Warehouse all speak gRPC, deadlines propagate via gRPC context/stub policies, unless code hops across unmanaged threads/executors/channels or uses non-propagating APIs, letting downstream exceed the budget. Tests should record remaining deadlines at each hop and verify downstream actually stops or behaves per contract.

## 13. gRPC Streaming: Cancelling One Stream Differs from Killing the TCP Connection

In gRPC server-streaming or bidirectional-streaming, one RPC emits multiple messages before completing, erroring, or cancelling. Because of HTTP/2 multiplexing, cancelling one gRPC call does not drop sibling RPCs on the same channel.

### 13.1. States to Verify

| Scenario | Client Outcome | What to Observe on Server |
| --- | --- | --- |
| Stream finishes normally | `onCompleted` / OK status | Subscription/resource cleanup |
| Server returns gRPC error | `onError(StatusRuntimeException)` | Error mapping and resource cleanup |
| Client cancels explicitly | Call cancelled, typically CANCELLED per view | Server observes cancellation and cleans up |
| Deadline expires mid-stream | `DEADLINE_EXCEEDED` | Server sees deadline/cancel; earlier side effects may remain |
| Connection reset | `UNAVAILABLE` or client transport status | Reconnect/resume policy; never assume rollback |

### 13.2. Messages Received vs. Messages Processed

A streaming client receiving 10 events and cancelling might reflect:

- 10 messages transferred over gRPC transport.
- Business effects committed for only 7 messages.
- Server already generated 12 messages, 2 of which sat buffered when cancelled.

Tests need **message IDs/sequences** and a business ledger to distinguish them. Never assert "server processed exactly 10" solely from client `onNext` counts.

### 13.3. Flow Control and Cancellation

gRPC HTTP/2 enforces flow control; Java async streaming clients/servers expose readiness/request-count APIs depending on observer type. If a test intentionally omits requesting enough messages, a stalled stream may be **backpressure**, not a disconnect. Drive demand explicitly in tests, set bounded deadlines, and verify cancellation propagates properly.

### 13.4. Resume Is Not Built In

gRPC streaming does not automatically provide application-level replay after reconnects. If resumption is needed, design tokens/cursors (last processed message ID, order version, offset) and test that reconnects neither lose nor duplicate business effects.

## 14. Kafka Producer: Ack Timeout Can Yield Uncertain Outcomes

Kafka producers send records asynchronously to brokers. `KafkaTemplate.send(...)` returns `CompletableFuture<SendResult<...>>` in modern Spring Kafka; `KafkaProducer.send(...)` uses future/callback semantics. **Calling `send` does not prove the record reached the broker; `future.get(timeout)` timing out does not prove the broker never wrote the record.**

### 14.1. Different Producer Timeouts

| Config / Timeout | What It Bounds | What Not to Conclude |
| --- | --- | --- |
| `max.block.ms` | How long producer API blocks when metadata/buffer is unavailable | Whether broker received a specific record |
| `request.timeout.ms` | How long producer waits for one request response per Kafka client | That overall delivery has expired immediately |
| `delivery.timeout.ms` | Upper bound on record delivery per producer semantics (including retries) | Whether consumers updated business state |
| `retry.backoff.ms` | Wait interval before eligible retries | How many actual broker appends occurred |
| `future.get(2, SECONDS)` | Caller waits at most 2 seconds for send result | That cancelling future rolled back Kafka writes |

Never misconfigure `delivery.timeout.ms` relative to `request.timeout.ms` and `linger.ms`; Kafka producers enforce version-specific constraints and behavior. Tests should verify **effective runtime configs**, not merely YAML strings.

### 14.2. Broker Acknowledgment Differs from Consumer Outcome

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

`kafkaTemplate` connects to a **real Kafka Testcontainer**, the topic already exists, and `eventJson` is an illustrative fixture. This test proves the producer API received a broker ack per config; it does not prove a consumer polled, processed, or committed PostgreSQL.

### 14.3. Lost Ack While Broker Already Appended

```text
Producer -> Kafka: produce event E
Kafka: appends E successfully
Kafka -> Producer: acknowledgment lost on TCP reset
Producer: times out / retries E
```

When records are written twice or delivered multiple times, business consumers need idempotency/deduplication. Kafka's idempotent producer (`enable.idempotence`) prevents producer/broker-scope duplicates appropriately, yet cannot turn **PostgreSQL + Inventory HTTP** into a distributed exactly-once transaction. Redelivered events after consumer failures can still repeat external side effects unless consumers are idempotent.

### 14.4. Fault Injection for Kafka Producers

- Use Testcontainers brokers and real producers for happy-path send/ack tests.
- Inject network faults via a fault proxy or controlled broker connectivity; observe the `send` future and retry/error paths.
- Attach unique `eventId`s and inspect broker records or consumer state after the fault.
- When produce outcomes are ambiguous, rely on transactional outboxes or reconciliation per design—never generate a new event ID for the same logical operation.

## 15. Kafka Consumer: Disconnection Causes Rebalance or Redelivery, Not RPC Cancellation

Kafka consumers receive records via poll loops and the consumer group protocol. Critical states:

- **Heartbeat/session timeout:** if the broker/group coordinator misses heartbeats in time, the member may be dropped.
- **`max.poll.interval.ms`:** if the consumer fails to call `poll` frequently enough, group membership/rebalancing is affected.
- **Partition revocation/reassignment:** partition ownership shifts; workers must handle in-flight operations per contract.
- **Committed offset:** marks where the group resumes after restart/rebalance—**not automatic proof that a DB transaction committed**.

### 15.1. DB Commit First or Offset Commit First?

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant D as PostgreSQL
    K->>C: Deliver event E
    C->>D: BEGIN, business update
    C->>D: COMMIT
    Note over C,K: Consumer crashes before offset commit
    K->>C: Redeliver E after restart/rebalance
    C->>D: Check eventId/inbox, dedupe
    C->>K: Commit offset
```

If offset commit happens **before** DB commit and the consumer crashes in between, the event can be skipped on restart. If DB commits first yet the offset has not committed, the event can be redelivered. A common way to survive **at-least-once** delivery is an idempotent consumer/inbox performing conditional DB updates before listener frameworks commit offsets.

### 15.2. Disconnection/Rebalance Tests Must Observe Business State

An integration test can:

1. Start a Kafka Testcontainer with an isolated topic and consumer group.
2. Wait for listener partition assignment before publishing event E.
3. Introduce a checkpoint where the consumer **received E** before committing its offset.
4. Disconnect the consumer/connection or simulate a process restart in isolation.
5. Wait for rejoin/reassignment and observe E redelivering while uncommitted.
6. Assert PostgreSQL contains exactly **one business effect** for that eventId.

Never assert only how many times `@KafkaListener` ran: the listener may run twice and deduplicate cleanly, or run once and fail its DB transaction without committing. If tests count duplicates, measure both deliveries and committed state.

### 15.3. Consumer Pause/Stop Is Not Rollback

Calling `pause()`, `stop()`, closing `KafkaConsumer`, or receiving a partition revocation does not undo DB/HTTP side effects already executed. In-flight record callbacks need coordination/timeouts/graceful shutdown; stopping between an external call and offset commit requires a stable idempotency key for post-restart retries.

### 15.4. Kafka Testcontainers Need Reachable Listeners

From the host JVM, use `container.getBootstrapServers()`. From another container, use a Docker network alias and matching advertised listeners. If clients disconnect because advertised listener hostnames are unreachable, that is a **topology/config error**, not evidence of a broken business retry policy.

## 16. AMQP/RabbitMQ: Acknowledgments Are Tied to Delivery/Channel

In RabbitMQ/AMQP 0-9-1, consumers receive deliveries from the broker and acknowledge via:

- **`basicAck`:** delivery handled per consumer contract; broker may remove it from the queue.
- **`basicNack`/`basicReject`:** rejected, optionally requeued or dead-lettered per queue/exchange policy.
- **Auto-ack:** broker treats messages as delivered upon dispatch; messages can be lost if the consumer fails before processing.
- **Publisher confirms:** broker confirms receipt from the publisher via a separate mechanism—**not consumer ack**.

### 16.1. Connection Loss with Unacked Messages

When a consumer channel/connection closes unexpectedly, **unacknowledged deliveries** may be requeued by the broker for redelivery per semantics. If the consumer already updated PostgreSQL or called Inventory before sending `basicAck`, the next delivery can repeat side effects. Build inbox/idempotency around `messageId`/operation keys and assert final state.

### 16.2. Delivery Tags Are Not Business IDs

AMQP delivery tags are scoped **per channel** and must never serve as stable idempotency keys across reconnects or redeliveries. Use an application-assigned business/event/message ID preserved in payload or headers.

### 16.3. Heartbeats and Network Partitions

RabbitMQ heartbeats detect unresponsive peers within configured timeouts, yet are not exact clocks stopping server work the moment a client drops. Networks can partition asymmetrically or drop acks; a slow publisher confirm does not prove the broker never received the message.

### 16.4. Testing with RabbitMQ Testcontainers

Start a RabbitMQ container with test-isolated exchanges, queues, and bindings. Test:

1. Publish a message with a unique `messageId`.
2. Consumer processes and writes to the DB, then pauses **before acking** at a controlled checkpoint.
3. Close the test consumer's channel/connection and reconnect.
4. Assert the message is redelivered per queue policy.
5. Assert the business effect happened only once and finally acks properly.

With Spring AMQP listener containers, verify real `acknowledgeMode` and error-handler/requeue settings before asserting. Never assume manual ack if the app runs `AUTO`; Spring AMQP's `AUTO` mode differs from AMQP protocol auto-ack across configurations.

### 16.5. Kafka Offsets and RabbitMQ Acks Are Not Directly Equivalent

A Kafka group offset is a positional checkpoint in a partition log; a RabbitMQ ack applies to one delivery on a channel. Both use the word "ack", yet storage and redelivery models differ. When designing disconnect/cancellation tests, do not blindly copy Kafka offset tests to RabbitMQ while ignoring delivery tags, requeue/DLX, and prefetch.

## 17. PostgreSQL/JDBC: Statement Timeouts, Query Cancellation, and Transaction Outcomes

Databases have distinct timeout layers:

| Layer | Example | What It Bounds |
| --- | --- | --- |
| Connection pool | HikariCP connection timeout | Waiting to borrow a connection from the pool |
| TCP/connect | JDBC driver `connectTimeout`/socket settings | Establishing connection to server |
| JDBC statement | `Statement.setQueryTimeout(...)` | Execution time of one statement per driver |
| PostgreSQL server | `statement_timeout` | How long a statement may execute |
| PostgreSQL server | `lock_timeout` | How long to wait on a lock |
| Transaction/app | `@Transactional(timeout=...)` per manager | Transaction deadline where supported |

### 17.1. A Cancelled Query Does Not Mean Prior Transactions Rolled Back

When PostgreSQL cancels a running statement inside a transaction, that transaction enters an error state and must roll back before running further statements. However, if the application already **committed an earlier transaction**, cancelling a later query never undoes that commit. With autocommit or separate transactions, each keeps its own boundary.

### 17.2. Integration Test with PostgreSQL Testcontainers

```java
@Test
void givenStatementTimeout_whenQuerySleeps_thenDatabaseCancelsStatement() {
    assertThatThrownBy(() ->
        transactionTemplate.executeWithoutResult(status -> {
            jdbc.execute("SET LOCAL statement_timeout = '250ms'");
            jdbc.execute("SELECT pg_sleep(1)");
        })
    ).isInstanceOf(DataAccessException.class);

    // TransactionTemplate has finished rollback/error handling.
    // Subsequent query uses a clean transaction/connection to verify DB usability.
    Integer one = jdbc.queryForObject(
        "SELECT 1", Integer.class
    );
    assertThat(one).isEqualTo(1);
}
```

`jdbc` and `transactionTemplate` must connect to a **real PostgreSQL Testcontainer**, not H2; `SET LOCAL` applies only to the current transaction. Exact exception classes depend on Spring exception translation and the JDBC driver, so deeper tests can check PostgreSQL SQLSTATE `57014` in the cause chain to confirm query cancellation.

**Never use this test to conclude** an earlier Kafka publish rolled back or an outbound Inventory HTTP request was cancelled.

### 17.3. Ambiguous Commit Outcome on Connection Drop

```text
Application -> PostgreSQL: COMMIT
PostgreSQL: transaction committed
TCP response to application lost
Application: uncertain whether COMMIT succeeded or failed
```

In certain failure windows, commit outcomes are **uncertain from the caller's viewpoint**. Retrying a write with a new key can create duplicates. Use unique business keys, transaction IDs/operation ledgers, and **an independent reader transaction after recovery** to reconcile instead of assuming "connection lost = rollback".

### 17.4. Spring TestContext and HTTP Server Threads

`@DataJpaTest` normally runs inside a test-managed transaction that rolls back after each test; `saveAndFlush()` does not prove commit. Under `@SpringBootTest(RANDOM_PORT)`, HTTP server threads use their own transactions; JUnit thread rollbacks never undo server commits. When an HTTP test times out and you need to verify whether Order committed, read via an independent connection/transaction after the server operation reaches a clear checkpoint.

## 18. Redis: Command Timeouts and Uncertain Write Outcomes

Redis uses TCP request/response commands. If a client sends `INCR inventory:book-001`, Redis executes it yet the reply is lost, the client only knows **it received no reply in time**—not that `INCR` didn't happen.

```mermaid
sequenceDiagram
    participant C as Redis client
    participant R as Redis server
    C->>R: INCR counter
    R->>R: counter increments from 5 to 6
    Note over C,R: Network reset before reply
    C--xR: Timeout/connection lost
    C->>R: Retry INCR
    R->>R: counter increments from 6 to 7
```

### 18.1. Safe Retries Depend on the Redis Command

| Command / Operation | Retry When Outcome Unknown? | Risk |
| --- | --- | --- |
| `GET` | Usually retryable within budget | Data may have changed between reads |
| `SET key sameValue` | Potentially safe if semantics permit | May reset TTL or overwrite a newer version |
| `INCR`/`DECR` | **Never retry blindly** | Increments/decrements twice |
| `LPUSH`/`RPUSH` | Not by default | Appends duplicate entries |
| `SET NX` | Must inspect state/ownership | Retry returns false because the first call succeeded |
| `DEL` | Often near-idempotent for key deletion | Return count differs; side effects/TTL/notifications vary |
| Transactional Lua script | Depends on script and idempotency key | Script may have executed before timeout |

A Spring `RedisTemplate` timeout does not prove Redis rolled back the command. Redis `MULTI/EXEC` transactions do not span PostgreSQL/Kafka atomically either; disconnects during `EXEC` can require reconciliation.

### 18.2. Integration Tests Need Real Redis

Use a Redis Testcontainer with test-scoped keys and place a fault proxy **after commands reach Redis yet before replies reach the client**. When the client times out, reconnect with an independent reader and inspect keys/values. Testing `RedisConnectionFailureException` via mocks never proves whether Redis executed the command.

For regenerable caches, Redis failures can degrade to cache misses/fallbacks; for counters, distributed locks, and idempotency stores, disconnects require stricter policies. Never return fake "safe-looking" data when caches hold authorization or critical pricing.

### 18.3. Redis Cluster/Failover Introduces Extra Risks

Redis Cluster involves MOVED/ASK redirections, slot topology, and replica/failover behavior. A standalone Redis Testcontainer proves nothing about Redis Cluster recovery or consistency. If Redis holds critical coordination state, test against the appropriate topology rather than treating failover errors as simple `GET` timeouts.

## 19. One Word "Cancel", Different Observations Per Protocol

A decision table helps prevent choosing the wrong test oracle:

| Protocol | What Client May Observe | What Server/Broker May Observe | Extra Business Oracle Needed |
| --- | --- | --- | --- |
| HTTP | Connect/read timeout, cancel, response status | Request journal, disconnect callback | Inventory DB state, idempotency ledger |
| SSE | Cancelled body subscription, EOF | `doFinally`, active stream metrics | Order stays PENDING/CONFIRMED, replay accuracy |
| WebSocket | Close status/abnormal disconnect | Close frame, session cleanup | Command ledger/ack ID |
| gRPC | `Status.Code`, deadline/cancel | Context cancellation, call lifecycle | Committed reservation result |
| Kafka producer | Future ack/error/timeout | Broker append/record offset | Consumer committed state |
| Kafka consumer | Poll/rebalance/close | Offset/group assignment | Inbox dedupe, DB commit |
| RabbitMQ | Ack/nack/channel close | Delivery/requeue/confirm | Business idempotency |
| PostgreSQL | SQL error/statement cancel/connection drop | Transaction/lock state | Committed row via independent reader |
| Redis | Command timeout/connection drop | Key/value state | Counter/idempotency outcome |

### 19.1. Do Not Force Every Error into HTTP 500

If Inventory gRPC returns `DEADLINE_EXCEEDED`, Order API may return HTTP 503/504 or a business status `PENDING_RETRY`, per contract. If a Kafka consumer exhausts retries, there is no HTTP response left to send to an original caller that already got `202`; update durable workflow state or a DLQ instead. WebSocket close code 1011 is likewise not equivalent to HTTP 500 on an already-closed HTTP exchange.

### 19.2. Keep Error Mapping Stable at the Domain Boundary

An HTTP/gRPC adapter can map transport failures into domain errors:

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

This is an illustrative Java model, not a built-in Spring API. Separating **UnknownOutcome** is critical: a network timeout after a request may have been sent must never be mapped to `INVALID_RESERVATION` or "order not placed".

### 19.3. Tie Test Conclusions Strictly to Boundaries

- "Client received `DEADLINE_EXCEEDED`" does not mean "Inventory rolled back".
- "Kafka producer send future completed" does not mean "Order CONFIRMED".
- "PostgreSQL statement cancelled" does not mean "earlier HTTP request never reached provider".
- "WebSocket client closed normally" does not mean "all commands finished processing".
- "Redis GET timed out" does not mean "key does not exist".

## 20. Retries, Idempotency, and Uncertain Outcomes Across Protocols

A resilient workflow assumes **responses/acks can vanish after side effects occur**. That is why idempotency is mandatory whenever writes are retried.

### 20.1. One Operation Key Across All Attempts

Example for an Order:

```text
orderId           = order-42
reservationKey    = reserve:order-42:v1
eventId           = evt-101
HTTP attempt IDs  = a-1, a-2, a-3
Kafka deliveries  = d-1, d-2
```

Three HTTP attempts may carry distinct attempt IDs, yet must preserve **the same `reservationKey`** for the same business reservation. Kafka redeliveries of `evt-101` must never mint a new `reservationKey`. A genuinely separate operation (such as adding a second item later) needs a new key so it is not accidentally deduplicated.

### 20.2. Idempotency Must Be Verified at the Provider

An HTTP stub returning success for the same key proves only that **the client preserved the key**. To prove Inventory does not create two reservations:

1. Run the provider implementation against a real test database.
2. Send the initial request with key K, let the provider commit, and drop the response in a test proxy.
3. Retry with the same K.
4. Query the provider's committed state / operation ledger.
5. Assert exactly **one reservation effect**, with response/reconciliation matching policy.

Never treat request count == 1 as the sole success criterion: even when the server receives two requests, business state stays accurate via deduplication.

### 20.3. Transactional Outbox and Inbox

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

**Outbox** turns the intent to emit an event into data committed alongside Order. **Inbox/idempotency ledgers** let consumers handle repeated events safely. Neither turns Inventory HTTP, Kafka, and PostgreSQL into one distributed ACID transaction. When timeouts/cancellations happen, tests must verify intent durability, redelivery policies, and reconciled final state.

### 20.4. Distinguishing "No Effect" from "Effect Not Observed Yet"

If a test queries the DB right after an async RPC timeout and sees 0 rows, an async handler might still be running and commit later. To assert **no effect per contract**, establish a terminal/quiescent checkpoint or a **durable invariant** guaranteeing no commit can occur afterward. A short `Thread.sleep(500)` before querying offers weak proof that an effect will not show up late.

## 21. Testcontainers and Fault Proxies: Building Realistic Topologies

Integration tests can combine:

- **PostgreSQL Testcontainer:** verify commits/rollbacks, statement/lock timeouts.
- **Kafka Testcontainer:** broker acks, consumer groups, redelivery.
- **RabbitMQ Testcontainer:** consumer ack/nack/requeue, publisher confirms.
- **Redis Testcontainer:** command timeouts/reconciliation/TTLs.
- **WireMock/MockWebServer:** HTTP response delays, 503s, read timeouts, request journals.
- **gRPC test server instance:** deadlines/cancellation/stream cleanup over TCP or in-process per goal.
- **Toxiproxy or fault network layer:** controlled delays/resets/packet loss.

### 21.1. Match Host/Port to Client Location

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

This is an **infrastructure skeleton**, not a complete runnable flow. Redis/Kafka/Inventory also require dynamic properties, migrations, readiness checks, and real clients. When tests run in the host JVM, Testcontainers mapped host/port values apply; when the app runs inside another container, use **Docker network aliases and container ports**. `localhost` inside a container points to that container itself, not the host or sibling containers.

### 21.2. Where to Place the Fault Proxy

```mermaid
flowchart LR
    APP["Application under test"] --> PX["Toxiproxy"]
    PX --> DEP["Real Testcontainer dependency"]
    APP -.->|"Wrong setup bypass"| DEP
```

The application **must target the proxy endpoint** for faults to apply. A test spinning up Toxiproxy while connection pools still point straight at PostgreSQL/Kafka/Inventory passes without injecting any fault. Check effective URLs, bootstrap addresses, driver hosts, proxy metrics/connections, and timestamps.

### 21.3. Inject Faults at the Right Layer

| Fault to Verify | Where to Inject | Never Substitute With |
| --- | --- | --- |
| HTTP 503 | HTTP stub returning response | TCP reset |
| HTTP read timeout | Stub accepts request then delays response | DNS failure |
| Connection refused | Unbound port | HTTP status 503 |
| TLS trust/hostname mismatch | HTTPS/mTLS test server + certificates | Disabling certificate verification |
| gRPC deadline | gRPC server delays response/stream | WireMock HTTP/1.1 status |
| Kafka broker disconnect | Broker/proxy network | Mocking `KafkaTemplate.send` exception |
| RabbitMQ redelivery | Close consumer channel while unacked | Publisher confirm mock |
| PostgreSQL statement timeout | PostgreSQL server/driver | Mockito repository `throw` |
| Redis command reply lost | Fault between client and Redis | Treating `GET null` as cache miss |

### 21.4. Faults Must Be Isolated by Ownership

Never stop a broker/Redis container shared across two parallel tests. Provision dedicated instances/proxies for destructive cases, or serialize the destructive group. If network faults leave connection pools unhealthy after a test, reset toxics, wait for connection recovery, clean up resources, and never leak broken state to the next class.

## 22. Fault Injection Must Hit the Exact Lifecycle Moment

A test named `whenConnectionLost_thenNoDuplicate` is too vague. Losing connection **before sending the request** versus **after the provider committed** are two distinct cases:

| Fault Insertion Point | Milestone Already Reached | Possible Outcome | Assertions Needed |
| --- | --- | --- | --- |
| Before DNS/connect | Request never reached provider | Safe-to-retry if policy permits | Server journal 0, bounded attempts |
| After TCP connect before request body | Provider lacks full body | Provider may skip or see partial | Transport error, server receipt per instrumentation |
| After server receives full request | Provider may start processing | Effect may or may not commit | Server receipt + ledger/checkpoint |
| After provider commits before response | Effect committed | Client timeout/unknown outcome | Retry same key, single effect |
| After HTTP 200 headers before body ends | HTTP status committed | Body stream fails/partial | Client decode/stream contract, state may already be committed |
| After Kafka broker appends before ack | Record possibly stored | Producer timeout, retry | Broker/consumer state and event ID |
| After consumer DB commit before offset commit | Business state committed | Message redelivery | Inbox deduplication |
| After RabbitMQ consumer DB commit before ack | Effect committed | Message requeue/redelivery | Idempotent consumer |
| After PostgreSQL commit before commit response | DB state committed | App unsure of outcome | Independent reader, unique key |
| After Redis command executes before reply | Redis state may have changed | Client timeout/retry | Read-back state, command semantics |

### 22.1. Use Checkpoints Instead of Guessing with Sleeps

Tests can employ a test-only `CountDownLatch`/barrier:

```java
CountDownLatch received = new CountDownLatch(1);
CountDownLatch mayRespond = new CountDownLatch(1);

// Test provider handler (illustrative):
void handleReservation() throws InterruptedException {
    persistReservationAndCommit();
    received.countDown(); // Business effect committed.
    if (!mayRespond.await(5, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
            "Test never released response checkpoint"
        );
    }
    sendSuccessResponse();
}
```

The test waits on `received.await(timeout)` and then **cuts the client response path** or lets the client hit its deadline, verifying committed state. Always release `mayRespond` in `finally` so test server threads do not hang. This is an **illustrative test seam**: implement it inside a fake/test provider backed by a real test database rather than injecting arbitrary latches into production code.

### 22.2. Can a Short Poll Prove Absolute Absence?

No. To assert "the server left zero effects" after cancellation, verify completion/cleanup checkpoints, worker quiescence, or durable state invariants. Bounded polling works for **eventual presence** within an SLA; proving absence under concurrency requires stronger synchronization.

### 22.3. Do Not Confuse JUnit Test Timeouts with Product Timeouts

JUnit's `@Timeout(10)` stops a hung test from exceeding execution policy; it **does not** configure WebClient/SQL/gRPC/Kafka deadlines or mean the server cancelled the operation. On JUnit timeout/interruption, background workers or remote side effects can keep running; teardown must account for them.

## 23. Isolating Fixtures, Spring Contexts, and Streaming Resources

Full-flow tests must control not only PostgreSQL rows, but also lingering subscriptions, connections, and messages from earlier tests.

| Resource | Potential Leftover State | Isolation Strategy |
| --- | --- | --- |
| PostgreSQL rows/transactions | Committed orders, outbox, locks | Unique business keys, transactional setup, disposable schemas |
| Kafka topic/group | Old messages, offsets, retries | Event IDs, topic/group scoping, readiness/assignment |
| RabbitMQ queue | Unacked/redelivered messages | Test-scoped queues/bindings, drain/dead-letter policies |
| Redis | Idempotency/cached values | Per-test-run namespaces, TTLs, targeted cleanup |
| HTTP stub | Scenario state, request journal | Per-test server or controlled reset |
| gRPC server | Active streams, deadlines, threads | Shutdown/awaitTermination, resource metrics |
| SSE/WebSocket | Active sessions, replay cursors | Cancel/close handshakes and cleanup observation |
| Fault proxy | Network toxics, socket state | Reset toxics/close clients, fresh resources if needed |
| Spring context | Cached client base URLs/circuit state | Container lifecycles compatible with context caching |

### 23.1. Readiness Instead of `Thread.sleep`

Before publishing to Kafka, wait for consumer partition assignment; before calling gRPC, wait for server readiness; before injecting proxy faults, confirm the app routes through the proxy; before reading HTTP streams, verify endpoint readiness. `Thread.sleep(1000)` neither guarantees readiness on slow CI nodes nor runs fast when services are already ready.

### 23.2. `@Transactional` on the JUnit Thread Does Not Protect Everything

Spring TestContext test-managed transactions roll back rows written directly by JUnit; however, HTTP servers, Kafka listeners, and AMQP consumers on other threads use separate transactions. A request committed to a provider is not undone by `@AfterEach` on the test thread. Read committed state independently, clean up by key, or tear down disposable environments.

### 23.3. Stream Cancellation Must Be Measured on Both Sides

If a test runs `SSE/Flux.thenCancel()` and exits immediately, the server may briefly retain the subscription. Observe server-side `activeStreams`, observer completion, or close signals using bounded Awaitility waits until resources return to baseline. For WebSocket, verify close status/cleanup; for gRPC, verify server context cancellation and channel shutdown; never rely solely on counting client `cancel()`.

### 23.4. Spring Context Caching and Testcontainers Lifecycles

If a cached `ApplicationContext` retains datasource/WebClient/base URLs pointing to a stopped Testcontainer from Class A, Class B may reuse the dead endpoint. Keep containers alive at least as long as the cached context using them, or isolate contexts when dynamic ports/fixtures differ. Avoid sprinkling `@DirtiesContext` indiscriminately or expecting it to wipe Kafka/DB/Redis state.

## 24. Cross-Protocol Timeout, Cancellation, and Disconnect Test Matrix

Each row expresses **one piece of evidence to verify**, without requiring every test to boot the entire application.

| Code | Boundary | Fault / Condition | What Must Be Proven |
| --- | --- | --- | --- |
| `HTTP01` | HTTP client/server | Normal 200/201 | Request/response decode cleanly |
| `HTTP02` | HTTP client/server | Server returns 503 | HTTP response present; client classifies transient |
| `HTTP03` | HTTP transport | Connection refused | No HTTP status; client retries bounded |
| `HTTP04` | HTTP transport | TLS certificate mismatch | Fails safely without disabling verification |
| `HTTP05` | HTTP outbound | Server delays after receiving request | Client read timeout, server receipt recorded |
| `HTTP06` | HTTP write | Provider commits then drops response | Retry same key; single provider effect |
| `HTTP07` | HTTP/2 | `RST_STREAM` on one stream | Sibling streams on connection continue |
| `HTTP08` | HTTP/2 | `GOAWAY`/connection reset | Retry/resumption per policy, no duplicate writes |
| `HTTP09` | HTTP inbound | Client closes after POST | Server committed outcome observed separately |
| `SSE01` | SSE streaming | Client reads two events then cancels | Client subscription stops, server cleans up |
| `SSE02` | SSE reconnect | Drop connection then `Last-Event-ID` | Resume/replay per contract |
| `SSE03` | SSE error | Error after 200 headers | Stream/error event per contract, sent status unchanged |
| `WS01` | WebSocket | Close handshake 1000 | Clean close, session resources released |
| `WS02` | WebSocket | TCP reset without Close frame | Abnormal closure, 1006 frame never sent |
| `WS03` | WebSocket command | Ack lost after DB commit | Resend same command ID, one business effect |
| `GRPC01` | gRPC unary | Fast service | Status OK, payload and metadata accurate |
| `GRPC02` | gRPC unary | Server slower than deadline | Client `DEADLINE_EXCEEDED`, server cancel/outcome separate |
| `GRPC03` | gRPC unary | Caller cancels | Cancel status/lifecycle, cleanup per contract |
| `GRPC04` | gRPC streaming | Client cancels mid-stream | No leaked subscription, pre-cancel effects reconciled |
| `GRPC05` | gRPC transport | Connection reset/`UNAVAILABLE` | Bounded retry/idempotency, no repeated non-idempotent effects |
| `KAFKA01` | Kafka producer | Broker available | Producer future ack, record metadata |
| `KAFKA02` | Kafka producer | Broker disconnects before ack | Ambiguous outcome; accurate retry/duplicate policy |
| `KAFKA03` | Kafka consumer | DB commit before offset commit then crash | Redelivery yields single business effect |
| `KAFKA04` | Kafka consumer | Session timeout/rebalance | Reassignment and consistent processing state |
| `KAFKA05` | Kafka consumer | Listener shutdown while in-flight | Clear graceful/retry/cleanup behavior |
| `AMQP01` | RabbitMQ consumer | Ack after DB commit | Message acked, business state committed |
| `AMQP02` | RabbitMQ consumer | Channel closes before ack | Redelivery/requeue per policy, accurate dedupe |
| `AMQP03` | RabbitMQ producer | Publisher confirm timeout | Never assume missing; reconcile/dedupe |
| `DB01` | PostgreSQL | `statement_timeout` on slow query | Statement cancelled, transaction rolled back/cleaned |
| `DB02` | PostgreSQL | Lock wait exceeds `lock_timeout` | Distinguish lock timeout from socket/connection timeout |
| `DB03` | PostgreSQL commit | COMMIT response lost | Read committed state via independent reader |
| `REDIS01` | Redis | `GET` timeout | Never equate timeout with cache miss |
| `REDIS02` | Redis write | `INCR` reply lost | Never retry blindly causing double increment |
| `REDIS03` | Redis cache | Connection fails after DB commit | Fallback/invalidation recovery per policy |
| `FLOW01` | HTTP→DB→Kafka→Inventory | HTTP caller cancels | Order/consumer continues per durable workflow |
| `FLOW02` | Kafka→gRPC→DB | gRPC deadline after provider commit | Idempotency/reconciliation, accurate final state |
| `FLOW03` | Full-flow | Kafka redelivery + HTTP retries | One reservation/order business effect |
| `CI01` | Test suite | Parallel runs, multiple fault proxies | No cross-test impact, clean teardown |
| `CI02` | Test context | Container stops, cached client endpoint | Never reuse connection factory pointing at stopped port |

### 24.1. Defining PASS Criteria Before Running

For each row, define at minimum:

1. **Given:** concrete server/database/broker state and fixtures.
2. **When:** action/fault at a controlled point.
3. **Then at caller:** status/exception/cancel/deadline.
4. **Then at peer:** request receipt, ack, cancellation, or cleanup.
5. **Then at durable state:** committed row, event/inbox marker, reservation ledger.
6. **Cleanup:** jobs/sockets/containers leave no debris for subsequent runs.

Not every row needs every `Then`; an HTTP handshake test does not need PostgreSQL. What matters is **never claiming beyond scope**: a client deadline test proves only client-side deadline enforcement unless peer or business state is also observed.

## 25. Protocol-by-Protocol Diagnosis When Timeout/Cancel Tests Fail

```mermaid
flowchart TD
    A["Timeout / disconnect integration test fails"] --> B{"Which layer failed?"}
    B -->|Cannot connect| C["DNS, mapped port, TCP, TLS, ACL, readiness"]
    B -->|Connected, no response| D["Client deadline, server receipt, read timeout, resource contention"]
    B -->|Stream cancelled| E["Subscriber cancel, HTTP2/gRPC/WS close, server cleanup"]
    B -->|Message unprocessed| F["Broker ack, group/queue, offset, requeue, consumer readiness"]
    B -->|DB/Redis outcome unclear| G["Independent reader, commit state, idempotency, command replay"]
    C --> H["Record the verified boundary"]
    D --> H
    E --> H
    F --> H
    G --> H
```

### Scenario A: Client HTTP Times Out Yet Inventory Holds a Reservation

This is an **ambiguous outcome** when the request processed before the response was lost. Check server request journals, transaction commit timestamps, operation keys, and the provider ledger. Retrying clients must keep the same key; never "fix the test" by expecting zero DB rows merely because the client didn't get 201.

### Scenario B: WebClient `Mono.timeout` Errors Yet WireMock Received No Request

Timeout may have fired before connecting due to scheduler/pool/DNS latency. Check effective base URL, proxy, timeout operator placement, and whether the publisher was subscribed. Never make `verify(1)` mandatory when fault injection intentionally forces pre-socket timeouts; to test **after-receipt timeouts**, wait for a server-received checkpoint before delaying or cancelling.

### Scenario C: SSE Client Cancels Yet Server `activeSubscriptions` Stays Above 0

Check whether `WebTestClient` binds to a **real server**, whether HTTP disconnects reach the server, whether `doFinally` wraps the right publisher, and whether cleanup runs asynchronously. Wait with a bounded bound on server-side metrics/close signals rather than treating client `thenCancel()` as complete proof.

### Scenario D: gRPC Client Gets `DEADLINE_EXCEEDED` Yet Server Keeps Working

Check whether the handler inspects `Context.isCancelled()`, whether blocking JDBC/HTTP calls ignore cancellation, whether threads/executors drop context, and whether the transaction committed before the deadline arrived. Continuing work can be a bug if the contract demands abort-before-effect, or valid for already-committed/idempotent operations. Assert at the business-outcome level.

### Scenario E: WebSocket Closes Abnormally While Test Expects 1000

On TCP reset, the peer never receives a Close frame and reports abnormal closure. Never assert close frame 1006 (a reserved code). Separate normal close-handshake tests from abrupt-disconnect tests. Verify session cleanup and post-reconnect command replay separately.

### Scenario F: Kafka Future Times Out Yet Consumer Processes the Event

The producer may have lost the ack after the broker appended the record. Inspect `delivery.timeout.ms`, broker acks/callbacks, `eventId`, consumer group, offsets, and committed state. Producer timeout does not mean the message never existed. Duplicate sends of the same event must deduplicate business effects.

### Scenario G: RabbitMQ Consumer Fails Yet Message Does Not Return

Inspect ack mode (manual vs. Spring AUTO vs. broker auto-ack), premature acks, `basicNack(requeue=false)` or DLX policies, TTL/max retries/dead-letter routing, queue bindings, and channel state. Never explain RabbitMQ delivery semantics using Kafka's offset model.

### Scenario H: PostgreSQL Query Times Out and Every Subsequent Query Fails

The PostgreSQL transaction may be in an aborted state after the statement error; roll back the transaction before reusing the connection. Inspect Spring transaction managers, connection pools, and SQLSTATEs—do not confuse this with Redis/HTTP network failures. When inspecting committed state, use an independent connection/transaction **after** rollback finishes.

### Scenario I: Redis `INCR` Times Out and Counter Increments Twice

The client retried a non-idempotent command after the first reply was lost. Fix operation semantics with unique operation keys, atomic deduplication scripts, or idempotent counter designs; test command arrival and state against real Redis. Never map timeouts to "key doesn't exist" and retry endlessly.

### Scenario J: Passes Alone, Fails with Connection Refused in Full Suite

Spring context caching may hold client URLs pointing to a stopped container, another test reset a fault proxy, or hardcoded localhost namespaces collided. Check container lifecycles, dynamic properties, health/readiness, and resource ownership rather than blindly increasing timeouts.

### Scenario K: Test Passes Checking Zero Side Effects, Yet CI Later Sees a New Row

The "row absent" assertion ran before a background worker finished. Use controlled completion/quiescence checkpoints or durable invariants and query committed state under proper isolation. Never use one brief `Thread.sleep` to claim absolute absence.

## 26. CI Strategy: Testing Multiple Protocols Reliably

Divide a trustworthy suite into clear tiers:

| Tier | Goal | Tools | Never Claim |
| --- | --- | --- | --- |
| Logic/unit | Deadline/backoff/idempotency decisions | JUnit, fake clocks, pure policy tests | TCP disconnects were tested |
| HTTP adapter | Timeouts/statuses/client cancel & request journals | WireMock/MockWebServer over sockets | Production provider committed |
| gRPC adapter | Deadlines/statuses/stream cancellation | In-process or real TCP gRPC test server | In-process proved real networking |
| Messaging-focused IT | Kafka/RabbitMQ acks/redelivery/sessions | Real Testcontainers brokers | DB committed if DB absent |
| Database/cache-focused IT | Statement timeouts, uncertain commits, Redis commands | PostgreSQL/Redis Testcontainers | Kafka/HTTP business flows |
| Fault-resilience IT | Resets/latency/partial disconnects | Toxiproxy/proxy test resources | All production deployment topologies |
| Critical full-flow IT | HTTP→DB→broker→provider→DB | Spring Boot + Testcontainers + stubs/providers | All version combinations and all errors |
| Deployment smoke/observability | Routes, DNS, TLS, deployed ACLs | Permitted test endpoints, metrics/traces | All future side effects proven |

### 26.1. Resource Budgets

- Each test tier needs its own deadline, yet **test timeouts** never replace application timeouts.
- Use deterministic/reproducible fault sequences and unique random business IDs.
- Start brokers/DBs only when needed; do not boot every container for an HTTP-timeout-only test.
- Reuse image layers/containers aligned with context lifecycles and proper data isolation.
- CI should limit parallel destructive network tests sharing proxies/brokers.
- Failed tests must still reset toxics, release latches, close channels/sockets, stop servers, and clean up owned fixtures.

### 26.2. Observability on Failure

Failure reports should record:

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

This is an example from **one scenario**, not a required outcome for every gRPC timeout. Mask credentials/authorization metadata and exclude PII from logs and high-cardinality metric labels. For Kafka/AMQP failures, log eventId/group/queue/delivery state; for DB failures, log SQLSTATE and transaction boundaries; for Redis failures, log command class and sanitized operation key.

### 26.3. Reproducibility and Race Windows

Timing tests flake when relying on exact milliseconds on CI runners. Whenever possible, use **deterministic checkpoints** (server receives request → commits → test cuts response) instead of picking a 200 ms delay and hoping the fault lands right on time. Put bounded timeouts on barriers and release them in `finally` so failed tests never hang.

### 26.4. Never Rely on External Production Services

Tests must connect only to **authorized test dependencies**: Testcontainers, service stubs, or team-managed staging. Never use production credentials, production endpoints, or destructive operations on shared environments just to reproduce disconnects. When real provider compatibility is needed, use contract verification and authorized integration smoke tests with explicitly stated scope.

## 27. Protocol-Based Practice Exercises

### Exercise A — HTTP Timeout After Server Receipt

Use WireMock or an HTTP test server with a request-received barrier:

1. Configure `POST /reservations` to receive the request and pause before responding.
2. Call via `WebClient` with a bounded response timeout.
3. Assert client timeout/error at the right layer and verify the server journal recorded the request.
4. Retry with the same idempotency key and assert identical request headers/body.
5. With a stateful test provider, assert only one committed reservation.
6. Switch to **connection refused** and explain why the journal shows 0 requests.

### Exercise B — SSE and WebSocket Disconnects

**SSE:** run a WebFlux server on an ephemeral TCP port, emit a stream with two event IDs, have the client consume two events and cancel. Assert server resources return to baseline and reconnecting with `Last-Event-ID` replays per contract.

**WebSocket:** connect client, send a command carrying `commandId`, let the server commit, and cut the socket before the ack. Reconnect/resend the same ID and assert one business effect; separate normal 1000 close handshakes from abrupt disconnects without ever sending a 1006 frame.

### Exercise C — gRPC Deadline and Cancellation

Start a real TCP gRPC server exposing a `Reserve` RPC:

1. Add a request-received probe on the server.
2. Client calls with `withDeadlineAfter(250, MILLISECONDS)`.
3. Server delays responding after receipt; client must observe `DEADLINE_EXCEEDED`.
4. Server records `Context.current().isCancelled()`/listener per design.
5. Case A: server commits nothing before cancel; verify zero effects after cleanup.
6. Case B: server commits before losing response; query state, retry with the same operation key, and verify one effect.
7. Compare against an in-process gRPC test and explain why it does not verify TCP.

### Exercise D — Kafka Producer and Consumer Over a Real Broker

Start a Kafka Testcontainer with an isolated topic and consumer group:

- Publish E, await producer ack; let the real consumer process and commit DB.
- Interrupt after consumer DB commit yet before offset commit via a controlled checkpoint.
- Restart/rejoin consumer and assert E may redeliver without duplicating effects.
- Trigger a producer timeout after append/before ack via fault setup if infrastructure allows; verify eventId/reconciliation.
- Distinguish `future.get(timeout)` from Kafka's `delivery.timeout.ms`.

### Exercise E — RabbitMQ Ack/Nack and Connection Loss

Start a RabbitMQ Testcontainer with an isolated queue/test exchange:

1. Publish a message with a unique application message ID.
2. Consumer receives and commits the business row while delaying `basicAck`.
3. Close the consumer channel; verify broker requeue/redelivery per queue policy.
4. Consumer reprocesses; assert one business effect and proper ack.
5. Test `basicNack(requeue=false)` with a DLX and compare with auto-ack.
6. Explain the difference between publisher confirms and consumer acknowledgments.

### Exercise F — PostgreSQL and Redis Ambiguous Outcomes

**PostgreSQL:** run a query under `statement_timeout` on a Testcontainer, asserting statement cancellation and transaction cleanup. Create a scenario where the application loses the commit response (if fault tooling supports it), and use a fresh reader to query committed state before deciding whether to retry.

**Redis:** send `INCR` to Redis and drop the reply; after timeout, read the counter from a new connection. Test a blind retry and explain the double increment. Propose achieving idempotency via command design or an atomic Lua script keyed by operation key.

### Exercise G — Cutting the Connection at Five Moments

For a `POST /reservations` call with idempotency key K, inject faults at:

1. Before DNS/connect.
2. After TCP connect before body completion.
3. After server receipt before DB commit.
4. After DB commit before HTTP response.
5. After HTTP response headers before body completion.

For each point, build a table of **client result / server receipt / committed state / retry decision**. Explain why a single "HTTP timeout test" cannot cover all five.

### Self-Check Questions

1. Does `Future.get` timing out automatically cancel a Kafka producer send?
2. Does `Mono.timeout` guarantee the remote HTTP server rolled back?
3. How does HTTP 504 differ from a client-side socket timeout?
4. How many streams can one HTTP/2 TCP connection carry, and how does `RST_STREAM` differ from TCP reset?
5. Why is `StepVerifier.thenCancel()` in an SSE test insufficient to prove server cleanup?
6. Can close code 1006 be sent in a WebSocket Close frame?
7. Does gRPC `DEADLINE_EXCEEDED` definitely mean Inventory holds no reservation?
8. How do in-process gRPC tests and TCP gRPC tests differ in what they prove?
9. Does a Kafka producer ack prove the consumer committed to the DB?
10. Why can a Kafka consumer committing DB before committing its offset cause redelivery?
11. Is a RabbitMQ delivery tag suitable as an idempotency key across reconnects?
12. How does PostgreSQL `statement_timeout` differ from Hikari connection acquisition timeout?
13. What bug can happen when retrying a Redis `INCR` whose reply was lost?
14. Why must an idempotency key stay constant across HTTP retries and Kafka redeliveries?
15. Does observing zero rows right after a timeout prove no effect will commit later?
16. If JUnit and the service run in separate Docker containers, where does `localhost` point?

## 28. Pre-Merge Checklist for Timeout, Cancellation, and Disconnection Tests

### 28.1. Evidence Scope

- [ ] Every test states the **protocol**, caller/peer, operation key, and verified boundary.
- [ ] Client timeouts are distinguished from real received HTTP/gRPC response statuses.
- [ ] Subscriber/future cancellation is distinguished from cancellation observed by the peer.
- [ ] Never equate **socket close = transaction rollback** or **timeout = provider never processed**.
- [ ] Server receipts/request journals/handler probes confirm when requests reached the target.
- [ ] Committed-state readers/provider ledgers verify durable effects.
- [ ] Test names reflect exact scope: policy unit test, socket integration, broker integration, or full-flow.

### 28.2. HTTP, HTTP/2, and Streaming

- [ ] HTTP 408/504 are distinguished from client-side connect/read timeouts.
- [ ] Stub HTTP 503 responses are never mislabeled as TCP connection failures.
- [ ] HTTP write retries keep the same idempotency key across attempts.
- [ ] For HTTP/2, `RST_STREAM`, `GOAWAY`, and TCP reset are distinguished; HTTP/1.1 tests are not claimed as HTTP/2 frame evidence.
- [ ] SSE client cancellation is verified by **server-side resource cleanup**, not `thenCancel()` alone.
- [ ] SSE `Last-Event-ID`/resume/replay is tested when in contract.
- [ ] SSE failures after response headers are never asserted as a new HTTP 500.
- [ ] WebSocket normal close handshakes and abrupt disconnects are separate scenarios.
- [ ] Tests never attempt to send WebSocket close code 1006 in a Close frame.
- [ ] WebSocket messages carry command IDs/ack semantics when post-reconnect retries are required.

### 28.3. gRPC

- [ ] gRPC client deadlines are configured for real, with statuses asserted via `Status.Code`.
- [ ] `DEADLINE_EXCEEDED`, `CANCELLED`, and `UNAVAILABLE` are classified separately.
- [ ] gRPC servers expose observable cancellation/cleanup when required by tests.
- [ ] Streaming message counts are never equated with committed business effect counts.
- [ ] In-process gRPC tests never claim TCP/TLS coverage.
- [ ] Deadline propagation across hops is asserted when business rules rely on remaining budgets.
- [ ] gRPC write retries are guarded by idempotency/reconciliation when outcomes are uncertain.

### 28.4. Kafka and AMQP

- [ ] Kafka producer `send` invocation, future ack, and consumer commit are measured separately.
- [ ] `Future.get(timeout)` is never mistaken for cancelling a broker record.
- [ ] Kafka consumer group assignment/readiness is verified before publishing test events.
- [ ] Redelivery tests after DB commit prior to offset commit preserve the eventId and produce one business effect.
- [ ] Consumer rebalance/stop/pause is never mistaken for DB rollback.
- [ ] RabbitMQ publisher confirms are distinguished from consumer `basicAck`.
- [ ] RabbitMQ `basicNack`, requeue, DLX, and auto/manual ack modes match production configuration.
- [ ] AMQP delivery tags are never used as idempotency keys across reconnects.
- [ ] Broker disruptions target isolated test resources without affecting parallel suites.

### 28.5. PostgreSQL, Redis, and Transactions

- [ ] PostgreSQL connect/pool timeouts are separated from statement/lock and transaction timeouts.
- [ ] Commit tests use independent reader transactions after completion rather than `saveAndFlush` alone.
- [ ] Statement cancellation handles rollback/aborted-transaction state properly.
- [ ] Lost commit responses are never interpreted automatically as rollbacks.
- [ ] `@Transactional` on the JUnit thread is not assumed to span HTTP server/Kafka worker threads.
- [ ] Redis command timeouts are never treated automatically as cache misses or unexecuted writes.
- [ ] Stateful Redis writes like `INCR`/`LPUSH` are never retried blindly under uncertain outcomes.
- [ ] Redis and PostgreSQL are never treated as a single distributed atomic transaction.

### 28.6. Fault Injection and CI

- [ ] Faults trigger at **the exact lifecycle point**: pre-send, post-receipt, post-commit, or pre-ack/response.
- [ ] Tests use bounded deadlines/checkpoints/latches rather than fixed sleeps to hit races.
- [ ] Spring TestContext, Testcontainers dynamic ports, and connection pools target the right endpoints.
- [ ] Host JVM vs. container-to-container Docker networking is configured accurately.
- [ ] Toxiproxy actually sits in the request path rather than being bypassed by the application.
- [ ] TLS tests keep hostname/certificate verification active instead of disabling it to pass.
- [ ] Fixtures use unique eventIds/operationKeys/tenant IDs, while retries reuse the key within one operation.
- [ ] Cleanup releases SSE/WebSocket/gRPC streams, RabbitMQ channels, Kafka consumers, HTTP pools, and fault proxies.
- [ ] Shared `FLUSHDB`, `TRUNCATE`, shared WireMock resets, or stopping shared brokers are avoided in non-isolated parallel runs.
- [ ] Spring context caches do not hold clients pointing to stopped Testcontainers.
- [ ] CI logs record statuses, attempts, correlation IDs, peer receipts, and committed outcomes without leaking secrets/PII.
- [ ] JUnit timeouts bound test execution rather than acting as protocol timeouts.

## 29. Summary

**Timeouts, cancellations, and disconnections are related concepts that cannot substitute for one another.** A timeout marks an expired deadline; cancellation signals that the caller no longer wants to observe or continue; disconnection represents a transport channel failure or closure. Those signals can stop an HTTP exchange, gRPC call, SSE/WebSocket stream, or broker connection on one side, **yet never automatically undo committed side effects**.

Required evidence differs by protocol: **HTTP** separates responses from transport failures and inspects server request journals; **HTTP/2** separates stream resets from connection resets; **SSE/WebSocket** observe close/reconnect/replay and resource cleanup; **gRPC** checks deadlines, status codes, and server cancellation contexts; **Kafka** separates producer acks, consumer offsets, and business transactions; **RabbitMQ/AMQP** accounts for delivery ack/nack/requeue; **PostgreSQL** reads committed state from an independent transaction; **Redis** treats command timeouts as potentially uncertain outcomes, especially for non-idempotent operations.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, combine **JUnit 5, Spring TestContext, Testcontainers, HTTP/gRPC test servers, fault proxies, real PostgreSQL/Kafka/Redis, isolated fixtures, and bounded polling**. A trustworthy integration test never stops at "a timeout occurred"; it answers: **who timed out, did cancellation reach the peer, was the request/message received, which side effects committed, do retries preserve operation identity, and were resources released safely in CI?**
