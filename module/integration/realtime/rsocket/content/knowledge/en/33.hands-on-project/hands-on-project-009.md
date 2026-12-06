# Designing HTTP, SSE, or Broker Alternatives When RSocket Is Not Suitable

## Project Goal

RSocket is well suited for asynchronous, bidirectional, reactive communication when applications need to multiplex interactions over a single connection, use request-response, fire-and-forget, request-stream, or request-channel, and apply protocol-level backpressure. However, not every system requires these capabilities. Some environments have API gateways standardized strictly on HTTP, clients without RSocket library support, business flows needing only simple request-response, or integration requirements demanding durable queues and event replay.

In this project, you design an alternative architecture using HTTP, Server-Sent Events (SSE), a message broker, or a combination of these options. You will base decisions on data direction, latency, durability, replayability, consumption models, and operational constraints. The output should be an implementable Java/Spring Boot design featuring clear API contracts, error handling, security, and load testing.

## 1. Problem Context

An e-commerce platform processes orders through sequential steps: order intake, inventory reservation, payment, fulfillment preparation, and customer status updates. Different components have distinct communication needs:

- Web applications send commands to create orders, view details, and query statuses.
- Buyers want to see updated statuses without constantly reloading the page.
- Inventory, payment, and shipping services need to exchange events asynchronously.
- Certain tasks may run slowly or require retries after a downstream dependency recovers.
- The system sits behind an ingress/API gateway and runs multiple Spring Boot replicas.

Assume existing infrastructure favors standard HTTP. Some clients cannot adopt RSocket; operations teams also rely on existing HTTP observability tooling. Meanwhile, critical business events must be retained long enough for consumers to recover from interruptions.

The design must satisfy these requirements:

1. Clients submit an order creation command and receive fast confirmation with an order ID for subsequent lookups.
2. Clients can query an order's current status.
3. Browsers can receive one-way updates whenever status changes.
4. Internal services receive events in a decoupled manner without tight point-to-point dependencies.
5. Network failures, client disconnects, or consumer restarts do not lose confirmed business data.
6. A slow client or high-traffic tenant cannot exhaust server memory.
7. The solution deploys behind load balancers with production authentication and resource limits.

## 2. Choosing the Right Tool for Each Flow

Do not choose a protocol merely because it supports real-time features. Identify who produces data, who consumes it, whether data needs durable persistence, and what happens when a recipient is offline.

| Option | Communication Direction | Best Fit For | Trade-offs to Accept |
| --- | --- | --- | --- |
| HTTP request-response | Bidirectional per request | CRUD, business commands, status queries, API gateway integration | Client must initiate each request; no built-in push channel |
| HTTP polling | Client queries server periodically | Non-urgent updates, simple implementation | Repeated requests even when data is unchanged; latency tied to polling interval |
| HTTP long polling | Client holds request open until data or timeout | Reducing empty polls without streaming connections | Must handle timeouts, re-requests after each response, and many open connections |
| SSE | Server pushes one-way events over HTTP | Browsers needing continuous updates without sending data on the same stream | Server-to-client only; must manage reconnects, proxy timeouts, and slow clients |
| Webhook | Server sends HTTP calls to external endpoints | Cross-system notifications where receivers expose endpoints | Endpoints may be offline; requires retries, auth, deduplication, and callback management |
| Message broker | Producers emit events, consumers process independently | Service decoupling, queues, consumer groups, retries, retention, or replay | Requires operating broker, schema governance, lag monitoring, duplicates, and ordering |

### HTTP Request-Response

HTTP suits operations with clear start and completion points: creating orders, canceling orders, querying details, checking permissions, or updating resources. For long-running tasks, an API can return `202 Accepted` with a status URI instead of holding the request open until the entire workflow finishes.

Polling is straightforward to implement when status only needs updates every few seconds or minutes. Use exponential backoff, jitter, and the `Retry-After` header to smooth load. Polling too aggressively scales request volume with client count even when state stays unchanged. Long polling reduces empty responses by holding requests open briefly, but requires consistent timeouts across application, proxy, and load balancer layers.

### Server-Sent Events

SSE uses an HTTP response with `text/event-stream` content type. The server emits events over time on that response; browsers automatically reconnect on network loss. Each event can include `event`, `data`, `id`, and `retry` fields. Upon reconnecting, browsers send `Last-Event-ID` so the server can resume from the last received event if history is persisted and queryable.

SSE works well for status updates, progress indicators, alerts, or dashboards. It does not replace bidirectional requests: clients still send commands over separate HTTP requests. If clients need to send and receive multiple interactive messages within one session, consider WebSocket or RSocket instead of forcing SSE into a bidirectional channel.

Practical constraints to account for:

- SSE connections are long-lived, so concurrent connection counts and per-subscriber memory must be bounded.
- Proxies may buffer responses or close idle connections. Disable buffering appropriately and configure timeouts and heartbeats.
- Under HTTP/1.1, browsers enforce per-origin concurrent connection limits; HTTP/2 generally multiplexes streams better, though gateway configuration must still be verified.
- The browser's native `EventSource` API does not let scripts set custom `Authorization` headers. Use secure cookies with proper CSRF protection, or a streaming fetch client supporting headers; never put long-lived access tokens in query strings.
- For slow clients, never buffer events unboundedly on the heap. Cap queues and choose a policy: drop, coalesce to latest state, or disconnect so the client replays.

### Message Broker

A broker fits when producers and consumers operate independently, at different times, or when events must persist while consumers are offline. Producers publish events to the broker; consumers read via subscriptions or consumer groups. Brokers decouple service lifecycles and let consumers scale independently under load.

Common broker patterns:

- **Partitioned log/stream:** suited for high throughput, retention, and replay; ordering is typically guaranteed within a partition rather than across an entire topic.
- **Work queue:** suited for distributing tasks to one worker in a pool, with acknowledgements, retries, and dead-letter queues.
- **Pub/sub:** suited for broadcasting an event to multiple independent subscriber groups. Distinguish group-level broadcast from competing consumption within a single consumer group.

Choosing Kafka, RabbitMQ, NATS JetStream, or another broker depends on semantics, retention, routing, throughput, latency, operability, and team expertise. A broker alone does not guarantee end-to-end exactly-once business processing. Idempotent consumers remain mandatory because redeliveries can occur.

## 3. Architectural Decisions for the Order System

A balanced approach assigns each mechanism to its strengths:

- REST/HTTP accepts commands and queries resources.
- SSE streams progress updates to browsers.
- A broker carries business events across internal services.
- Outbox ensures state changes and event publication intent commit in the same database transaction.

~~~mermaid
flowchart LR
    B[Browser] -->|POST /orders| API[Order API - HTTP]
    API --> DB[(Order DB + Outbox)]
    API -->|202 + order URI| B
    DB --> RELAY[Outbox relay]
    RELAY --> BROKER[(Message broker)]
    BROKER --> INV[Inventory service]
    BROKER --> PAY[Payment service]
    BROKER --> SHIP[Shipping service]
    BROKER --> PROJ[Order event projection]
    PROJ --> STORE[(Event history)]
    PROJ --> PUSH[SSE gateway]
    PUSH -->|text/event-stream| B
    B -->|GET /orders/{id}| API
~~~

The diagram illustrates logical roles; in deployment, the SSE gateway may live inside the Order API or run as a standalone service. If multiple gateway replicas exist, events must route to the replica holding the user's connection, or be stored in shared storage where any replica can replay them. Never assume a standard competing consumer group broadcasts the same message to every replica: within one group, each message typically goes to only one consumer.

### Order Creation and Update Flow

1. Browser sends `POST /api/orders`.
2. Order API authenticates the user, validates inputs, and saves the order in `PENDING` state.
3. Within the same database transaction, the API inserts an outbox record describing `OrderCreated`.
4. API returns `202 Accepted`, the order ID, and a status query URI.
5. Outbox relay reads unsent rows, publishes to the broker, and marks them sent only after broker confirmation.
6. Inventory, Payment, and other consumers process the event, emitting further events or state updates.
7. Projection updates current order state and event history. SSE gateway pushes updates to browsers watching that order.
8. If the browser disconnects, it reconnects with `Last-Event-ID`; the server replays remaining history. Clients can also call REST to retrieve the latest status snapshot.

The outbox relay might publish successfully and crash before marking the row as sent. Upon restarting, it can republish the same event. Consumers must therefore recognize event IDs and process idempotently. Never delete history simply because one SSE client received an event; event retention lifecycles must be independent of individual user connections.

## 4. Designing the HTTP Contract

Define APIs before writing code. A minimal contract may include:

| Method and Path | Purpose | Primary Outcome |
| --- | --- | --- |
| `POST /api/orders` | Create order | `202 Accepted`, order ID, and status URI |
| `GET /api/orders/{id}` | Fetch status snapshot | `200 OK` or `404 Not Found` |
| `GET /api/orders/{id}/events` | Track changes via SSE | `200 OK`, `text/event-stream` |
| `POST /api/orders/{id}/cancel` | Request order cancellation | `202 Accepted` or domain error |

Example create-order response:

~~~json
{
  "orderId": "7b8f4a1e-5a7a-4f0d-a7d5-1e2a0a8c1001",
  "status": "PENDING",
  "statusUrl": "/api/orders/7b8f4a1e-5a7a-4f0d-a7d5-1e2a0a8c1001"
}
~~~

For order creation, consider supporting `Idempotency-Key`. If a client times out and retries the exact command, the server returns the existing outcome instead of creating a duplicate order. Scope idempotency keys to caller identity, define retention windows, and enforce rules when the same key is sent with a different payload.

Example Spring WebFlux controller for request-response:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderCommandController {
    private final OrderApplicationService orders;

    OrderCommandController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    Mono<ResponseEntity<OrderAccepted>> create(
            @Valid @RequestBody CreateOrderRequest request) {
        return orders.create(request)
                .map(order -> ResponseEntity.accepted()
                        .location(URI.create("/api/orders/" + order.id()))
                        .body(new OrderAccepted(order.id(), "PENDING")));
    }

    @GetMapping("/{id}")
    Mono<OrderView> get(@PathVariable UUID id) {
        return orders.get(id);
    }
}
~~~

This snippet illustrates controller structure; DTO types, authentication, error handling, and transactions live in the application layer. With WebFlux, keep I/O reactive or offload blocking calls to bounded schedulers. Never run blocking JDBC directly on the event loop.

## 5. Designing a Resumable SSE Stream

Each event sent to the client should carry a stable ID, event type, and minimal payload. Example:

~~~text
id: evt-000184
event: order-status
data: {"orderId":"7b8f4a1e-5a7a-4f0d-a7d5-1e2a0a8c1001","status":"PAID"}

~~~

Upon reconnecting, the client sends `Last-Event-ID: evt-000184`. The server must verify the user still has permission to view the order, query events after that ID, and continue streaming. If the ID has expired from retention or no longer exists, the server needs a clear convention: emit an event signaling that a snapshot reload is required, or direct the client to fetch the status API and re-subscribe.

Example SSE endpoint with Spring WebFlux:

~~~java
@GetMapping(value = "/{id}/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<OrderStatusEvent>> events(
        @PathVariable UUID id,
        @RequestHeader(name = "Last-Event-ID", required = false) String lastEventId) {

    return orderEvents.streamAfter(id, lastEventId)
            .map(event -> ServerSentEvent.<OrderStatusEvent>builder(event.payload())
                    .id(event.eventId())
                    .event("order-status")
                    .build());
}
~~~

`streamAfter` must enforce access control, locate the resume offset, and merge history with live events. Handle the race condition between reading history and subscribing to live updates so events occurring in between are not missed. One approach is reading from an ordered offset in an event store/log, or subscribing to the live feed first, merging with history by event ID, and deduplicating.

Operational points for SSE:

- Send periodic heartbeats to detect dead connections and keep paths alive through proxies. Heartbeats can be SSE comments rather than business events.
- Configure gateways to disable response buffering and set idle timeouts above the heartbeat interval.
- Limit active connections and queued bytes per user/tenant.
- For slow readers, apply the chosen policy: coalesce status updates into the latest snapshot, drop non-critical events, or close the connection so the client replays.
- Never transmit sensitive payloads; enforce authorization on both initial subscription and replay reads.
- When users open multiple tabs, consider sharing a connection or capping subscriptions to avoid multiplying open connections.

SSE does not retain history itself. `Last-Event-ID` provides only a resume marker; the server needs an event store, broker retention, or replay store to honor it. If events live only in one replica's memory, reconnecting to another replica will fail to find prior events.

## 6. Designing Broker Events

Define versioned event schemas with required metadata:

~~~json
{
  "eventId": "evt-000184",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "occurredAt": "2026-11-22T10:15:30Z",
  "aggregateId": "7b8f4a1e-5a7a-4f0d-a7d5-1e2a0a8c1001",
  "tenantId": "tenant-42",
  "correlationId": "req-91a2",
  "payload": {
    "customerId": "customer-100",
    "total": 125000
  }
}
~~~

Never put access tokens, payment card details, or unnecessary personal data into events. `tenantId`, `correlationId`, and `eventId` must be generated or validated server-side. Schema definitions must state compatibility rules when adding fields, changing types, or altering status meanings.

### Transactional Outbox

Saving an order to the database and publishing directly to a broker are not atomic by default. Two failure modes arise: the order commits but the event fails to publish, or the event publishes before the database transaction rolls back. An outbox closes this gap by writing both the business state change and the outbound event record inside the same database transaction.

~~~java
@Transactional
public OrderAccepted create(CreateOrderRequest request) {
    Order order = orderRepository.save(Order.pending(request));

    OutboxMessage message = OutboxMessage.pending(
            UUID.randomUUID(),
            "OrderCreated",
            order.id(),
            eventSerializer.serialize(OrderCreated.from(order)));
    outboxRepository.save(message);

    return new OrderAccepted(order.id(), "PENDING");
}
~~~

A separate relay reads outbox rows in batches, publishes events, and waits for broker confirmation before marking rows sent. Implement retries with backoff, lease/locking so multiple relays do not double-process unintentionally, and metrics for pending count and oldest pending age. Because the relay may crash after publishing and before updating the sent marker, consumers must be idempotent.

### Idempotent Consumers

Consumers can record processed event IDs in an inbox table inside the same transaction as business updates:

~~~java
@Transactional
public void handle(OrderCreated event) {
    if (inboxRepository.existsByEventId(event.eventId())) {
        return;
    }

    inventoryService.reserve(event.aggregateId(), event.payload());
    inboxRepository.save(InboxRecord.processed(event.eventId()));
}
~~~

This example assumes inventory updates and inbox writes share one transaction. If a consumer calls an external system, use an idempotency mechanism or state machine; database transactions cannot roll back a completed external HTTP call. Acknowledge broker messages only after required changes commit. Retry transient failures up to a cap; route unprocessable messages to a dead-letter queue with failure reasons and a replay procedure.

Event ordering is guaranteed only within the scope supported by the broker and configuration, typically a partition or single queue. If per-order ordering is required, use the order ID as the partition/routing key. Consumers should still check aggregate version or sequence numbers to ignore stale events and detect out-of-order deliveries.

## 7. Security and Authorization

The alternative design must uphold the application's security requirements:

- REST and SSE authenticate users via a standardized mechanism, typically OAuth2/OIDC or secure session cookies.
- Enforce per-order authorization; knowing an ID does not grant read access.
- Configure CORS for allowed origins. When using cookies, evaluate CSRF protections for state-changing requests.
- Native `EventSource` does not support custom `Authorization` headers. Never pass long-lived bearer tokens in URLs, as URLs appear in logs, history, and telemetry.
- Secure the broker with TLS, authentication, and topic/queue ACLs; only authorized services may publish or consume.
- Enforce tenant isolation in APIs, subscriptions, and consumers. Never trust a `tenantId` simply because the client sent it in a payload.
- Redact sensitive fields in logs and traces; define retention limits for event stores and outboxes per data policies.

## 8. Durability, Error Handling, and Recovery

Define explicit policies for each failure mode rather than applying blind retries everywhere:

| Scenario | Recommended Behavior |
| --- | --- |
| Client times out after POST | Client retries with the same `Idempotency-Key` or polls the status URI |
| HTTP 429 or 503 | Honor `Retry-After`, backoff, and jitter |
| SSE network disconnect | Auto-reconnect, send `Last-Event-ID`, and replay missed history |
| Slow SSE reader | Bound queue; coalesce snapshots, drop eligible event types, or disconnect to replay |
| Broker temporarily unavailable | Outbox buffers unsent events; relay retries and alerts on growing backlog |
| Transient consumer failure | Bounded retries with backoff; avoid blocking poison messages infinitely |
| Duplicate broker delivery | Check inbox/event ID and handle idempotently |
| Invalid payload | Route to DLQ, store failure reason, and support replay after fixes |
| Out-of-order event | Validate aggregate version/sequence and apply reconciliation rules |
| SSE replica shutdown | Client reconnects to another replica and replays from shared history |

Never retry permanent business errors such as invalid orders or unauthorized access. Retries apply only to recoverable faults. Enforce timeouts on all downstream calls and bound total retry duration to avoid holding resources indefinitely.

## 9. Testing and Observability

### Functional Test Suite

- Order creation returns `202 Accepted`, status URI, and a stable order ID.
- Resubmitting the same `Idempotency-Key` does not create duplicate orders.
- Unauthorized users cannot read snapshots or streams of other users' orders.
- SSE emits valid event IDs, event types, and payloads; reconnecting with `Last-Event-ID` loses no events and causes no unmitigated duplicates.
- Clients reconnecting to a different replica can still replay event history.
- Outbox loses no events across relay or broker restarts.
- Duplicate message deliveries trigger no duplicate business side effects.
- Failed messages follow retry/DLQ policies and can be investigated and replayed.
- Tenant A cannot subscribe to or consume Tenant B's data.

### Load and Fault Test Suite

1. Ramp HTTP requests to measure throughput and p95/p99 latency.
2. Ramp concurrent SSE connections, hold steady state, and monitor heap, direct memory, file descriptors, and queue bytes.
3. Simulate slow SSE readers, network drops, and thundering-herd reconnects.
4. Increase publish rate while throttling consumers to observe broker lag and oldest message age.
5. Shut down the broker briefly, verify outbox accumulation, and confirm relay drains backlog upon recovery.
6. Kill a consumer after processing but before acknowledgement to verify duplicate handling and idempotency.
7. Stop an API/SSE replica to verify load balancer drain and cross-replica replay.
8. Generate skewed tenant traffic to verify quotas and isolation for smaller tenants.

Metrics to track:

| Component | Metrics |
| --- | --- |
| HTTP API | Request rate, status codes, timeouts, p95/p99 latency, 429/5xx |
| SSE | Active connections, reconnect rate, event lag, events/sec, queue bytes, disconnect reasons |
| Outbox | Pending row count, oldest pending age, publish retries, commit-to-publish latency |
| Broker | Publish confirms, throughput, consumer lag, retries, DLQ depth, message age |
| Consumer | Processing duration, duplicate count, error breakdown, in-flight messages |
| JVM/OS | Heap, GC pauses, direct memory, RSS, threads, file descriptors, CPU throttling |

A design passes when target load meets SLOs, queues and backlogs remain bounded, business events survive transient faults without loss, consumers tolerate redeliveries, and one tenant's load spike does not starve other tenants.

## 10. Project Execution Steps

### Step 1 — Write a Protocol Selection ADR

Document requirements, assumptions, infrastructure constraints, and the rationale for choosing HTTP, SSE, a broker, or a hybrid approach. Compare at least three options:

- HTTP polling for all status queries.
- HTTP commands/queries combined with SSE for browser updates.
- HTTP commands combined with a broker for inter-service processing, with or without an SSE gateway.

Explain clearly why RSocket does not fit this context and what conditions would justify revisiting that choice.

### Step 2 — Build the Synchronous API

Implement endpoints for creating orders and querying status. Add validation, authentication, authorization, `Idempotency-Key`, consistent error codes, and dependency timeouts. Return `202 Accepted` when workflows continue asynchronously.

### Step 3 — Add SSE Updates

Implement per-order status streams. Add event IDs, `Last-Event-ID`, heartbeats, subscription limits, slow-client handling, and replay from shared history. Configure ingress to disable stream buffering and apply suitable timeouts.

### Step 4 — Integrate the Broker

Define versioned schemas, topics/queues, and routing keys. Write outbox rows atomically with orders, and implement the relay, publisher confirms, idempotent consumers, retries, and DLQ. Specify the scope within which event ordering is guaranteed.

### Step 5 — Complete Operational Readiness

Add metrics, logs with correlation IDs, distributed tracing across HTTP and messaging, backlog dashboards, queue-growth alerts, and deployment drain procedures. Define caps on connections, queues, payloads, concurrency, and retention.

### Step 6 — Test and Document Results

Execute the functional, load, and fault tests above. Record configs, input load, SLOs, observed numbers, saturation points, and remaining limitations. Never pick production thresholds from a single short run.

## 11. Acceptance Criteria

- [ ] ADR justifies HTTP, SSE, and broker choices against concrete requirements.
- [ ] Order creation and status query APIs have explicit contracts.
- [ ] `POST` enforces deduplication on client retries.
- [ ] SSE supports event IDs, `Last-Event-ID`, heartbeats, and replay.
- [ ] Multiple SSE replicas can replay events from shared storage.
- [ ] Slow-subscriber queues are bounded with explicit overflow policies.
- [ ] Outbox records commit in the same transaction as business data.
- [ ] Consumers are idempotent with retry and DLQ handling.
- [ ] Event schemas include version, event ID, tenant ID, and correlation ID.
- [ ] Authentication, authorization, CORS, and broker ACLs are tested.
- [ ] Metrics cover HTTP, SSE, outbox, broker, consumer, JVM, and OS layers.
- [ ] Tests verify reconnects, duplicates, broker outages, consumer restarts, and tenant skew.
- [ ] Documentation defines SLOs, resource limits, deployment procedures, and troubleshooting steps.

## Deliverables

1. ADR detailing context, considered options, decision, and trade-offs.
2. Architecture diagrams and sequence diagrams for order creation, event emission, and SSE reconnect.
3. API contracts for REST endpoints and SSE/broker event formats.
4. Spring Boot source code for HTTP API, SSE endpoint, outbox relay, and consumers.
5. Functional, integration, load, and fault-recovery test suites.
6. Dashboards or documentation for metrics, SLOs, resource limits, and operational runbooks.

## Conclusion

HTTP, SSE, and message brokers solve distinct problems. HTTP is a natural fit for commands and queries; SSE handles one-way browser updates; brokers decouple inter-service events needing retries or replay. A single architecture can combine all three. What matters is choosing accurate semantics, persisting state durably where required, handling duplicates and reconnects, bounding buffers, and validating the design under realistic load and failure tests.
