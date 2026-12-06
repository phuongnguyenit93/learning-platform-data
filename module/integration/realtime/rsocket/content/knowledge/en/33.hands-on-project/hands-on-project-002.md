# Building a Spring Boot Service for Querying and Tracking Orders

In this hands-on lab, you will build a Spring Boot service using RSocket to query order status and track changes in real time. The client can fetch an order via Request-Response, open a Request-Stream to receive status events, and send a status update request through another Request-Response route.

The project focuses on connecting the components covered in the `INTEGRATION_REALTIME_RSOCKET` module: Java client/server, Spring message handlers, route metadata, payload codecs, Reactor `Mono`/`Flux`, cancellation, flow control, and integration testing. The lab uses an in-memory store for quick execution; the final section explains how to replace it with a database and durable event log for production use.

## 1. Objectives and Target Behavior

Once completed, the service exposes three RSocket routes:

| Route | Interaction model | Purpose |
|---|---|---|
| `orders.get` | Request-Response | Returns the current status of an order. |
| `orders.status.update` | Request-Response | Transitions the order to the next status and returns an event receipt. |
| `orders.track` | Request-Stream | Emits the initial status along with subsequent order updates. |

Usage flow:

```mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as Spring Boot / RSocket
    participant O as OrderStore
    C->>S: orders.get (Request-Response)
    S->>O: get(orderId)
    O-->>S: OrderView
    S-->>C: OrderView
    C->>S: orders.track (Request-Stream)
    S->>O: subscribe to order feed
    O-->>C: CREATED event
    C->>S: orders.status.update (Request-Response)
    S->>O: update status
    O-->>C: PAID event / receipt
    O-->>C: PAID event on tracking stream
```

When a client cancels the tracking stream, its subscription terminates. In this example, the replay sink retains recent history, so one client leaving does not close the feed for other clients.

## 2. Architecture and Lab Limitations

The application runs an RSocket server on TCP port `7000`. Clients connect to the server using `RSocketRequester`. Order data and event feeds are stored in a singleton `OrderStore`.

```text
┌─────────────────────┐       TCP / RSocket        ┌────────────────────────┐
│ Order client        │ ─────────────────────────> │ Spring Boot application │
│                     │                             │                        │
│ orders.get          │                             │ @MessageMapping         │
│ orders.track        │ <─────────────────────────  │ orders.get              │
│ orders.status.update│                             │ orders.track            │
└─────────────────────┘                             │ orders.status.update    │
                                                    │          │             │
                                                    │          v             │
                                                    │      OrderStore        │
                                                    │  order state + feed    │
                                                    └────────────────────────┘
```

An in-memory store works well for learning routes, streams, and cancellation. Data is lost on process restart; multiple replicas hold divergent state; replay only keeps a bounded number of events in memory. This is not production persistence or a message broker. The upgrade section at the end replaces `OrderStore` with a database and an event log/outbox.

## 3. Setting Up the Spring Boot Project

Use Java 21 and a supported Spring Boot version. To let Spring manage compatible versions of Reactor, RSocket, and Spring Framework, rely on Spring Boot dependency management/BOM rather than pinning transitive versions manually.

For Maven, the core dependencies are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-rsocket</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`spring-boot-starter-rsocket` provides RSocket integration with Spring messaging. `reactor-test` provides `StepVerifier` for testing `Mono` and `Flux`. If `spring-boot-starter-test` or another dependency already manages `reactor-test`, avoid unnecessary duplicate declarations.

Create the directory structure:

```text
src/
├── main/
│   ├── java/com/example/orders/
│   │   ├── OrdersApplication.java
│   │   ├── api/OrderRSocketController.java
│   │   ├── domain/
│   │   │   ├── OrderStatus.java
│   │   │   ├── OrderView.java
│   │   │   ├── OrderEvent.java
│   │   │   ├── OrderQuery.java
│   │   │   ├── TrackOrderRequest.java
│   │   │   └── UpdateOrderStatusRequest.java
│   │   └── store/OrderStore.java
│   └── resources/application.properties
└── test/
    └── java/com/example/orders/OrderRSocketIntegrationTest.java
```

## 4. Configuring the RSocket Server

In `src/main/resources/application.properties`:

```properties
spring.application.name=order-tracking-service

# RSocket server over TCP
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
```

When the application starts, Spring Boot opens an RSocket server on port `7000`. An HTTP server is not required for this TCP-only setup. Make sure the port is not taken by another process and firewall rules allow client access.

JSON is typically the default data MIME type in standard Spring RSocket setups when Jackson is on the classpath. In the client below, we still declare `application/json` explicitly so the contract is clear on both sides. If your project customizes `RSocketStrategies`, ensure JSON encoders/decoders are registered on both client and server.

## 5. Bootstrapping the Application

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

## 6. Defining the Order Model

An order has an ID, customer, status, version, and update timestamp. `version` increments on every change, allowing clients to determine event order.

### 6.1. Order Status

```java
package com.example.orders.domain;

public enum OrderStatus {
    CREATED,
    PAID,
    PACKING,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

Sample state flow:

```text
CREATED ──> PAID ──> PACKING ──> SHIPPED ──> DELIVERED
    │          │
    └──────────┴──────────────> CANCELLED
```

Transitioning backward from `SHIPPED` to `PAID` or updating an already `DELIVERED` order is not allowed. This rule is enforced in the store so no route can bypass business invariants.

### 6.2. Order View and Event

```java
package com.example.orders.domain;

import java.time.Instant;
import java.util.UUID;

public record OrderView(
    UUID orderId,
    String customerId,
    OrderStatus status,
    long version,
    Instant updatedAt
) {}
```

```java
package com.example.orders.domain;

import java.time.Instant;
import java.util.UUID;

public record OrderEvent(
    UUID orderId,
    long sequence,
    OrderStatus status,
    Instant occurredAt
) {}
```

`OrderView` is the current status snapshot. `OrderEvent` represents a single change with a monotonically increasing sequence. Separating the two types helps clients distinguish query responses from streamed events.

### 6.3. Request DTOs

```java
package com.example.orders.domain;

import java.util.UUID;

public record OrderQuery(UUID orderId) {}

public record TrackOrderRequest(UUID orderId) {}

public record UpdateOrderStatusRequest(
    UUID orderId,
    OrderStatus newStatus
) {}
```

The client sends `orderId` inside the payload. The route remains a stable operation name; do not embed order IDs into route strings.

## 7. Creating OrderStore and the Event Feed

The store holds order snapshots and a replay sink per order. `Sinks.many().replay().limit(100)` replays up to the 100 most recent events to new subscribers. When seeding an order, the store emits the initial event so the stream begins with the starting state.

```java
package com.example.orders.store;

import com.example.orders.domain.OrderEvent;
import com.example.orders.domain.OrderStatus;
import com.example.orders.domain.OrderView;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

@Component
public class OrderStore {

    public static final UUID SAMPLE_ORDER_ID =
        UUID.fromString("11111111-1111-1111-1111-111111111111");

    private final Map<UUID, OrderView> orders = new HashMap<>();
    private final Map<UUID, Sinks.Many<OrderEvent>> feeds = new HashMap<>();

    public OrderStore() {
        seed(new OrderView(
            SAMPLE_ORDER_ID,
            "customer-001",
            OrderStatus.CREATED,
            1L,
            Instant.now()
        ));
    }

    private void seed(OrderView order) {
        orders.put(order.orderId(), order);

        Sinks.Many<OrderEvent> feed = Sinks.many()
            .replay()
            .limit(100);

        feeds.put(order.orderId(), feed);
        feed.tryEmitNext(new OrderEvent(
            order.orderId(),
            order.version(),
            order.status(),
            order.updatedAt()
        ));
    }

    public synchronized OrderView get(UUID orderId) {
        OrderView order = orders.get(orderId);
        if (order == null) {
            throw new OrderNotFoundException(orderId);
        }
        return order;
    }

    public synchronized Flux<OrderEvent> track(UUID orderId) {
        get(orderId); // verify order exists before returning stream
        return feeds.get(orderId).asFlux();
    }

    public synchronized OrderEvent update(
            UUID orderId,
            OrderStatus newStatus) {

        OrderView current = get(orderId);
        validateTransition(current.status(), newStatus);

        Instant now = Instant.now();
        long nextVersion = current.version() + 1;

        OrderView updated = new OrderView(
            current.orderId(),
            current.customerId(),
            newStatus,
            nextVersion,
            now
        );

        OrderEvent event = new OrderEvent(
            orderId,
            nextVersion,
            newStatus,
            now
        );

        orders.put(orderId, updated);
        Sinks.EmitResult result = feeds.get(orderId).tryEmitNext(event);

        if (result.isFailure()) {
            orders.put(orderId, current);
            throw new IllegalStateException(
                "Cannot publish order event: " + result
            );
        }

        return event;
    }

    private void validateTransition(
            OrderStatus current,
            OrderStatus next) {

        boolean allowed = switch (current) {
            case CREATED -> next == OrderStatus.PAID
                || next == OrderStatus.CANCELLED;
            case PAID -> next == OrderStatus.PACKING
                || next == OrderStatus.CANCELLED;
            case PACKING -> next == OrderStatus.SHIPPED;
            case SHIPPED -> next == OrderStatus.DELIVERED;
            case DELIVERED, CANCELLED -> false;
        };

        if (!allowed) {
            throw new InvalidOrderTransitionException(current, next);
        }
    }
}
```

Two simple exceptions:

```java
package com.example.orders.store;

import java.util.UUID;

public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(UUID orderId) {
        super("Order not found: " + orderId);
    }
}
```

```java
package com.example.orders.store;

import com.example.orders.domain.OrderStatus;

public class InvalidOrderTransitionException extends RuntimeException {
    public InvalidOrderTransitionException(
            OrderStatus current,
            OrderStatus next) {
        super("Invalid order transition: " + current + " -> " + next);
    }
}
```

The store uses `synchronized` to simplify consistency in the example: snapshot updates and event emission are serialized. Operations on `HashMap` and `Sinks` here are in-memory and do not wait on I/O. Do not use this global synchronization under heavy production load; replace it with database transactions and durable event publication.

### 7.1. Understanding the Replay Feed

The replay sink keeps up to the 100 most recent events per order. When a new subscriber opens `orders.track`, it receives any events still in the replay buffer and then continues receiving new events.

Benefits of this approach in the demo:

- Subscribers do not need to connect at the exact moment an event is emitted.
- New clients receive the initial status and a portion of recent history.
- Canceling one subscriber does not close the feed for other subscribers.
- The sink retains data even when no subscribers are present, up to the replay limit.

Limitations:

- Replay only exists in a single process's memory.
- On server restart, event history is lost.
- After more than 100 changes, older events are evicted from the replay buffer.
- Multiple replicas have separate feeds and do not share state.
- A replay sink does not replace database transactions, broker retention, or an event store.

## 8. Building Spring RSocket Message Handlers

The controller maps routes to three interaction models. Each handler returns a reactive type and avoids blocking I/O.

```java
package com.example.orders.api;

import com.example.orders.domain.OrderEvent;
import com.example.orders.domain.OrderQuery;
import com.example.orders.domain.OrderView;
import com.example.orders.domain.TrackOrderRequest;
import com.example.orders.domain.UpdateOrderStatusRequest;
import com.example.orders.store.OrderStore;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Controller
public class OrderRSocketController {

    private final OrderStore store;

    public OrderRSocketController(OrderStore store) {
        this.store = store;
    }

    @MessageMapping("orders.get")
    public Mono<OrderView> get(@Payload OrderQuery request) {
        return Mono.fromSupplier(() -> store.get(request.orderId()));
    }

    @MessageMapping("orders.status.update")
    public Mono<OrderEvent> update(
            @Payload UpdateOrderStatusRequest request) {
        return Mono.fromSupplier(() ->
            store.update(request.orderId(), request.newStatus())
        );
    }

    @MessageMapping("orders.track")
    public Flux<OrderEvent> track(@Payload TrackOrderRequest request) {
        return store.track(request.orderId());
    }
}
```

`Mono.fromSupplier` defers the in-memory read/update until subscription time. In this example, the store only interacts with maps and sinks without calling a database or synchronous API. If you replace the store with JDBC/JPA, do not keep the code as-is and assume a reactive return type makes it non-blocking; use R2DBC or isolate blocking calls on a dedicated scheduler.

`orders.track` returns `Flux<OrderEvent>`, so clients can receive multiple events until they cancel the subscription or close the connection. The route does not automatically complete after a single event.

## 9. Running the Server

Run `OrdersApplication` from your IDE or with Maven:

```bash
mvn spring-boot:run
```

Once the logs report that the RSocket server is listening on port `7000`, the application is ready for TCP clients. If the port is already in use, change `spring.rsocket.server.port` in `application.properties` and use the same port in the client and tests.

## 10. Creating a Client with RSocketRequester

The Java client uses `RSocketRequester` to call routes. The following snippets can live in a command-line runner or a separate client application.

### 10.1. Connecting and Querying an Order

```java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .connectTcp("localhost", 7000)
    .block(Duration.ofSeconds(5));

UUID orderId = OrderStore.SAMPLE_ORDER_ID;

Mono<OrderView> order = requester
    .route("orders.get")
    .data(new OrderQuery(orderId))
    .retrieveMono(OrderView.class);

order.subscribe(System.out::println, Throwable::printStackTrace);
```

`connectTcp(...)` returns `Mono<RSocketRequester>`. In a command-line example, `.block(Duration...)` is used at the client startup boundary to obtain the requester synchronously. Do not call `block()` inside server handlers or event-loop callbacks.

### 10.2. Opening the Tracking Stream

```java
Disposable tracking = requester
    .route("orders.track")
    .data(new TrackOrderRequest(orderId))
    .retrieveFlux(OrderEvent.class)
    .subscribe(
        event -> System.out.println("ORDER EVENT: " + event),
        error -> System.err.println("Tracking failed: " + error),
        () -> System.out.println("Tracking completed")
    );
```

Because this is a replay stream, a new subscriber receives the retained recent events, including the initial status event if it has not been evicted from the buffer. When the client no longer needs updates, call `tracking.dispose()` to cancel the subscription.

### 10.3. Updating Order Status

```java
Mono<OrderEvent> update = requester
    .route("orders.status.update")
    .data(new UpdateOrderStatusRequest(orderId, OrderStatus.PAID))
    .retrieveMono(OrderEvent.class);

update.subscribe(
    receipt -> System.out.println("UPDATE ACCEPTED: " + receipt),
    error -> System.err.println("Update failed: " + error)
);
```

The server updates the snapshot, increments the version, and emits the event to the feed. Clients tracking the same order receive the `PAID` event; the client calling update also receives a receipt via Request-Response.

### 10.4. Closing the Requester

When the client application exits:

```java
tracking.dispose();
requester.rsocket().dispose();
```

Closing the tracking subscription sends cancellation for that stream. Disposing the requester closes the logical connection; in real applications, manage the requester lifecycle rather than creating a new connection per request when an existing connection can be reused.

## 11. Testing the Store and State Transitions

Verify business logic before testing the transport. Example:

```java
class OrderStoreTest {

    private OrderStore store;

    @BeforeEach
    void setUp() {
        store = new OrderStore();
    }

    @Test
    void updatesStatusAndIncrementsVersion() {
        OrderEvent event = store.update(
            OrderStore.SAMPLE_ORDER_ID,
            OrderStatus.PAID
        );

        assertThat(event.sequence()).isEqualTo(2L);
        assertThat(event.status()).isEqualTo(OrderStatus.PAID);

        assertThat(store.get(OrderStore.SAMPLE_ORDER_ID).status())
            .isEqualTo(OrderStatus.PAID);
    }

    @Test
    void rejectsInvalidTransition() {
        store.update(OrderStore.SAMPLE_ORDER_ID, OrderStatus.PAID);

        assertThatThrownBy(() -> store.update(
            OrderStore.SAMPLE_ORDER_ID,
            OrderStatus.CREATED
        )).isInstanceOf(InvalidOrderTransitionException.class);
    }

    @Test
    void trackingReplaysInitialAndUpdatedEvents() {
        store.update(OrderStore.SAMPLE_ORDER_ID, OrderStatus.PAID);

        StepVerifier.create(
                store.track(OrderStore.SAMPLE_ORDER_ID).take(2)
            )
            .assertNext(event -> {
                assertThat(event.sequence()).isEqualTo(1L);
                assertThat(event.status()).isEqualTo(OrderStatus.CREATED);
            })
            .assertNext(event -> {
                assertThat(event.sequence()).isEqualTo(2L);
                assertThat(event.status()).isEqualTo(OrderStatus.PAID);
            })
            .verifyComplete();
    }
}
```

The `trackingReplaysInitialAndUpdatedEvents` test updates the status before subscribing, then verifies that the replay sink replays both events in sequence order. `take(2)` makes the test finite even though the real tracking route is a long-lived stream.

## 12. Integration Testing Over RSocket TCP

Store unit tests do not prove that route mapping, codecs, and transport work. You can start the server on a random port using a Spring Boot test and connect with a real client.

```java
@SpringBootTest(properties = {
    "spring.rsocket.server.transport=tcp",
    "spring.rsocket.server.port=0"
})
class OrderRSocketIntegrationTest {

    @LocalRSocketServerPort
    int port;

    RSocketRequester requester;

    @BeforeEach
    void connect() {
        requester = RSocketRequester.builder()
            .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
            .connectTcp("localhost", port)
            .block(Duration.ofSeconds(5));
    }

    @AfterEach
    void close() {
        if (requester != null) {
            requester.rsocket().dispose();
        }
    }

    @Test
    void queriesUpdatesAndTracksAnOrder() {
        UUID orderId = OrderStore.SAMPLE_ORDER_ID;

        StepVerifier.create(requester
                .route("orders.get")
                .data(new OrderQuery(orderId))
                .retrieveMono(OrderView.class))
            .assertNext(order -> {
                assertThat(order.orderId()).isEqualTo(orderId);
                assertThat(order.status()).isEqualTo(OrderStatus.CREATED);
            })
            .verifyComplete();

        StepVerifier.create(requester
                .route("orders.status.update")
                .data(new UpdateOrderStatusRequest(
                    orderId, OrderStatus.PAID))
                .retrieveMono(OrderEvent.class))
            .assertNext(event -> {
                assertThat(event.sequence()).isEqualTo(2L);
                assertThat(event.status()).isEqualTo(OrderStatus.PAID);
            })
            .verifyComplete();

        StepVerifier.create(requester
                .route("orders.track")
                .data(new TrackOrderRequest(orderId))
                .retrieveFlux(OrderEvent.class)
                .take(2))
            .assertNext(event ->
                assertThat(event.status()).isEqualTo(OrderStatus.CREATED))
            .assertNext(event ->
                assertThat(event.status()).isEqualTo(OrderStatus.PAID))
            .verifyComplete();
    }
}
```

`@LocalRSocketServerPort` injects the actual port when the server uses port `0`. If your Spring Boot version does not provide this annotation, configure a fixed test port or retrieve the port from the context using the corresponding version API. Ensure the test runs cleanly on a fresh context because `OrderStore` is a singleton whose state is mutated during the test.

The integration test verifies three behaviors: the query route returns the snapshot, the update route transitions state, and the Request-Stream replays events in order. You can add error tests for non-existent order IDs and invalid transitions.

## 13. Testing Cancellation and Slow Subscribers

`orders.track` is a long-lived stream. The client should cancel when the screen closes or the user switches to another order:

```java
Disposable subscription = requester
    .route("orders.track")
    .data(new TrackOrderRequest(orderId))
    .retrieveFlux(OrderEvent.class)
    .subscribe(this::renderOrderEvent);

// When leaving the screen:
subscription.dispose();
```

In the demo, the replay sink does not depend on any single subscriber's lifecycle. Canceling one client only cancels that client's subscription branch. If you replace the source with a database cursor or dedicated broker consumer, verify that cancellation closes the cursor or unsubscribes the consumer.

For slow subscribers, the replay sink caps retained history at 100 events. A new subscriber receives at most the last 100 events; there is no guarantee of retaining every event if changes exceed the limit. In production, choose one of these semantics explicitly:

- Only the latest status matters: coalesce/drop intermediate statuses by policy.
- Recent bounded history is needed: replay with a count or time limit.
- No events may be lost: persist events durably and let clients read by cursor/sequence.

Do not grow buffers unboundedly to "fix" slow subscribers; doing so turns backpressure into rising memory consumption and OOM.

## 14. Switching from TCP to WebSocket

If you need browser clients or want to deploy behind an HTTP reverse proxy, you can switch the server to WebSocket. In a Spring Boot configuration supporting WebSocket transport, set the `websocket` transport and an explicit mapping path:

```properties
spring.rsocket.server.transport=websocket
spring.rsocket.server.mapping-path=/rsocket
```

WebSocket transport requires a suitable reactive web server on the classpath, typically Spring WebFlux/Reactor Netty. Clients connect to `ws://host:port/rsocket` in development or `wss://host/rsocket` in production:

```java
RSocketRequester requester = RSocketRequester.builder()
    .dataMimeType(MimeTypeUtils.APPLICATION_JSON)
    .connectWebSocket(URI.create("wss://api.example.com/rsocket"))
    .block(Duration.ofSeconds(5));
```

The WebSocket connection API and server configuration must match your Spring version. When deploying to browsers, you must also configure TLS, CSP `connect-src`, an Origin allowlist, authentication compatible with the Browser WebSocket API, and a reverse proxy supporting HTTP Upgrade. Do not use `ws://` from an HTTPS page.

## 15. Upgrading to a Production Service

The lab uses in-memory storage to highlight RSocket mechanics. A real order service requires persistence, security, idempotency, observability, and resilience.

### 15.1. Replacing OrderStore with a Reactive Database

You can use R2DBC and `ReactiveCrudRepository` to store `orders`. An orders table should include at least:

| Column | Purpose |
|---|---|
| `id` | Primary key of the order. |
| `customer_id` | Order owner for access control checks. |
| `status` | Current status. |
| `version` | Sequence/version incremented on each change. |
| `updated_at` | Update timestamp. |

Do not invoke synchronous JDBC/JPA directly on the event loop. If you must use a blocking API, wrap the call in `Mono.fromCallable(...)` and `subscribeOn(Schedulers.boundedElastic())`, while bounding both the scheduler and connection pool.

### 15.2. Persisting Events with a Transactional Outbox

When updating status, write the order snapshot and outbox event in the same transaction. A worker publishes outbox rows to a broker or event feed. This prevents the server from updating an order and crashing before emitting the event.

```text
RSocket update request
        |
        v
Database transaction
  ├─ update orders (status, version)
  └─ insert order_outbox event
        |
        v
      COMMIT
        |
        v
Outbox publisher / broker
        |
        v
RSocket tracking feed
```

Consumers must be idempotent because the outbox publisher may re-emit events after a crash. Each event should carry a stable event ID and sequence. Clients can send `afterSequence` to resume from their last acknowledged cursor.

### 15.3. Securing Order Data

An order ID is not proof of ownership. Before querying, tracking, or updating, the server must authenticate the principal and check whether the `customer_id`/tenant belongs to that principal. With RSocket, authentication can occur at SETUP or per request depending on the architecture; route-level authorization must still be enforced.

Do not include full payment details or personal information in tracking events if clients only need status, sequence, and timestamp. Do not log raw payloads, tokens, or authentication metadata.

### 15.4. Idempotency for Status Updates

An update request may be retried after a timeout even though the server already committed. Add a `commandId`/idempotency key to `UpdateOrderStatusRequest`; persist the key and result within the transaction. The same key with the same payload returns the stored receipt; the same key with a different payload returns a conflict. This prevents client retries from duplicating side effects.

### 15.5. Observability and Operations

Track:

- Active RSocket connections and active streams.
- Subscriber count per order/route, stream lifetime, and cancellations.
- Emitted events, dropped events, and latency from update to subscriber delivery.
- Request latency p50/p95/p99 per route.
- Decode errors, authorization failures, invalid transitions, and reconnects.
- Outbox backlog, consumer lag, and cursor-based event replays.

Logs should only include route templates, authorized order references, sequences, error codes, and correlation IDs. Avoid logging tokens or payloads containing personal data.

## 16. Extension Exercises

After completing the basic version, implement the following requirements:

1. Add an `orders.list` route using Request-Stream to return orders belonging to an authenticated customer.
2. Add validation to `UpdateOrderStatusRequest` and return business errors with stable error codes on invalid transitions.
3. Add `commandId` and test that retrying the same command does not increment `version` twice.
4. Replace the replay sink with an `order_events` table that has an increasing sequence and supports `afterSequence`.
5. Add authentication/authorization so customers can only query and track their own orders.
6. Write a cancellation test: cancel the client stream and verify server-side resource cleanup.
7. Open two subscribers for the same order; verify both receive the same events and canceling one does not affect the other.
8. Simulate a slow subscriber; set a buffer limit and verify the overflow/drop policy.
9. Switch transport from TCP to WebSocket and test behind a reverse proxy.
10. Add metrics for active streams, event throughput, latency, and cancellations.

## 17. Completion Criteria

- The Spring Boot server starts and listens on RSocket TCP on the configured port.
- The client connects with `RSocketRequester` and queries the sample order.
- The update route permits only valid state transitions and increments version/sequence.
- The tracking route emits the initial status followed by subsequent events.
- A client can cancel a stream without disrupting other subscribers.
- Unit tests verify state transitions and the replay feed.
- Integration tests verify Request-Response and Request-Stream over a real transport.
- Client and server MIME types/codecs align.
- Production notes clearly identify the limits of in-memory state and the upgrade path for persistence, outbox, security, and idempotency.

## 18. Conclusion

You have built a Spring Boot service using RSocket to query, update, and track orders. Request-Response fits snapshot queries and update receipts; Request-Stream emits sequenced changes to multiple clients. `RSocketRequester` enables clients to invoke routes, while `Mono`/`Flux` and the replay sink illustrate how to structure real-time data flows. The demo uses memory to keep the focus on interaction models; in real deployments, replace it with a database and durable event log/outbox, and add authentication/authorization, idempotency, bounded buffers, and metrics to ensure order data remains accurate across restarts, retries, and multiple replicas.
