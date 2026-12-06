# Transactional Outbox When Updating Data and Emitting Events

## 1. Scenario: One HTTP Request, Two Systems Must Agree on the Same Truth

An API accepts an order:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-841
Accept: application/json

{
  "cartId": "cart-42",
  "shippingAddressId": "addr-8"
}
~~~

Order Service needs to **save the order in PostgreSQL** and **publish `OrderCreated` to a message broker** for Inventory, Billing, or Notification to process. Because these two operations target independent systems, a standard database transaction **does not guarantee** the broker received the event. Calling a repository and then a producer in Java is not enough for consistency.

**Transactional Outbox** solves this by writing both the **business record and the event intent** into the **same database transaction**, after which an independent relay delivers committed events to the broker. This combines local database atomicity with asynchronous messaging while avoiding distributed transactions / two-phase commit across resources that do not share a transaction manager.

This lesson belongs to the **Business Consistency** chapter, **INTEGRATION_API_REST** module: designing REST APIs around resources, URIs, HTTP methods/statuses, data contracts, idempotency, OpenAPI, authn/authz, error handling, and Java/Spring testing. Examples target **Java 17+, Spring Boot 3.x, Spring Data JPA, PostgreSQL**, a Kafka/RabbitMQ-equivalent broker, with explicit assumptions.

After this lesson, you should be able to:

1. Explain the **dual-write problem** and distinguish *transaction commit* from *event delivery*.
2. Design an outbox table, event envelope, transaction boundary, and idempotency mechanism.
3. Configure **`@Transactional`** to persist aggregates + outbox atomically in Spring.
4. Implement a **polling relay** or **CDC** without losing events on process or broker failures.
5. Embrace **at-least-once delivery**, build idempotent consumers, and preserve ordering when needed.
6. Use HTTP 201/202/409/503 accurately, enforce tenant isolation, and avoid leaking sensitive data.
7. Test rollbacks, concurrent requests, broker outages, duplicates, replays, and outbox lag.

## 2. Dual-Write: Why Intuitive Approaches Fail

Suppose a service runs two statements:

~~~java
orderRepository.save(order);
eventProducer.publish(new OrderCreated(order.id()));
~~~

There are at least four failure points:

| Sequence | Failure | Final State | Consequence |
| --- | --- | --- | --- |
| DB commits, then publish | Process crashes between steps | **Order exists, no event** | Billing/Inventory never learn about the order |
| Publish before DB commit | DB rolls back after publish | **Event exists, no order** | Consumers process a nonexistent order |
| Publish inside `@Transactional` DB | Broker receives, DB commit fails | **Event exists, order absent** | `@Transactional` does not wrap the broker |
| DB commit and publish succeed, ACK lost | Producer retries | **Event may appear multiple times** | Consumers create duplicate side effects |

**You cannot fix this by swapping the two calls.** `@Transactional` covers only resources managed by the transaction manager. HTTP clients, Kafka producers, email senders, and message brokers do not automatically join JDBC/JPA transactions.

### Why `afterCommit`, `@Async`, and In-Process Events Are Insufficient

~~~java
@Transactional
public Order create(CreateOrderRequest body) {
    Order order = orderRepository.save(map(body));
    applicationEventPublisher.publishEvent(
        new OrderCreated(order.id()));
    return order;
}
~~~

This snippet does not specify who handles the event or when. If a listener publishes directly to the broker, there is still a loss window. Even **`@TransactionalEventListener(phase = AFTER_COMMIT)`** has a **crash window after commit and before the callback finishes**. If `@Async` sends to the broker, the process can die while the task sits in RAM. Both can serve *best-effort* tasks, **but neither replaces a durable outbox** when the event is mandatory.

### Problem Boundary

An outbox guarantees **the business record and the intent to emit an event commit or roll back together** inside **one ACID database transaction**. It **does not** guarantee by itself that consumers have processed the event, that delivery happens once, that networks never fail, or that ACID spans multiple services.

## 3. Clearly Defining Consistency Guarantees

An outbox-based architecture provides different guarantees at each boundary:

| Boundary | Achievable Guarantee | What Never to Promise |
| --- | --- | --- |
| **Order + outbox in PostgreSQL** | Atomic commit/rollback in one transaction | Wrapping Kafka, email, or S3 |
| **Outbox → broker** | Retried until broker ACKs (**at-least-once** with durable policy) | End-to-end exactly-once from a poller alone |
| **Broker → consumer** | Safe re-processing with dedup/offsets per contract | Never receiving duplicates or out-of-order events |
| **Order Service → HTTP caller** | 201 once order + outbox commit | 201 means every downstream system finished |
| **Overall workflow** | **Eventual consistency** with timeouts, monitoring, recovery | Instantaneous strong consistency across all services |

When the API returns 201, the event may stay in the outbox for milliseconds or seconds; Inventory may not have reserved stock yet. If the business requires multi-step fulfillment or approval before returning a final business outcome, model an **operation resource / Saga** with explicit statuses rather than falsely implying "the order completed everything."

**Correctness relies on assumptions:** the database preserves committed data per its durability policy; the app never drops events before successful delivery; the relay runs and retries; sinks handle duplicates; business idempotency is implemented separately.

## 4. Architecture and Data Flow

~~~mermaid
flowchart TD
    A[HTTP POST /orders] --> B[Spring Security + validation]
    B --> C[OrderService @Transactional]
    C --> D[INSERT order + INSERT outbox]
    D --> E{DB commit?}
    E -->|Rollback| F[No new order / event]
    E -->|Commit| G[201 Created + Location]
    E -->|Commit| H[(Outbox PENDING)]
    H --> I[Polling relay or CDC]
    I --> J[Broker topic/queue]
    J --> K[Inventory/Billing/Notification]
    K --> L[Consumer dedup + business transaction]
~~~

**Two branches leaving commit** does not mean event delivery finishes before the HTTP response. `Outbox PENDING` is simply a committed database row. The relay can run in-process or as a standalone worker; operationally, a separate worker often simplifies throughput and retry control.

Reference outbox state machine:

~~~text
PENDING
  -> IN_FLIGHT (worker lease)
  -> PUBLISHED (broker ACK)
  -> ARCHIVED/DELETED per retention

IN_FLIGHT
  -> PENDING (send error, backoff)
  -> IN_FLIGHT (lease expired, another worker claims)
  -> PUBLISHED (late ACK if claim still held)

PENDING/IN_FLIGHT
  -> DEAD_LETTER (max attempts/age exceeded; requires investigation/replay)
~~~

**`DEAD_LETTER` must not delete the event.** It is a state backed by alerting, triage, and controlled replay. Silently dropping a mandatory event stalls the entire workflow even though the DB transaction succeeded.

## 5. Designing Event Contracts: Domain Facts, Not Java Object Dumps

Example committed `OrderCreated`:

~~~json
{
  "eventId": "2bcb49e5-38dc-4cab-9ff3-faf2b87b81d8",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "ord-501",
  "aggregateVersion": 1,
  "tenantId": "tenant-a",
  "occurredAt": "2026-11-18T09:30:00Z",
  "producer": "orders-service",
  "correlationId": "req-841",
  "operationId": "checkout-841",
  "payload": {
    "orderId": "ord-501",
    "totalMinor": 180000,
    "currency": "VND",
    "status": "CREATED"
  }
}
~~~

| Field | Role | Guarantee to Verify |
| --- | --- | --- |
| **eventId** | Unique event identifier | Generated once on outbox creation; never regenerated on retry |
| **eventType/schemaVersion** | Reader routing and schema evolution | Stable naming with clear versioning path |
| **aggregateId/version** | Distinguishes changes to the same resource | Supports ordering, gap detection, and replay |
| **tenantId** | Data partitioning / access boundary | Derived from verified context, never client body |
| **occurredAt** | Timestamp when event was created during transaction | Not when broker or consumer received it |
| **correlationId/operationId** | HTTP, idempotency, and async workflow tracing | Validated/generated at the trust boundary |
| **payload** | Data consumers genuinely need | Minimal; no access tokens or excess PII |

`OrderCreated` is a *fact*: the order committed, not "the user clicked submit." Never emit this fact if the transaction rolled back. If a `POST` request retries and the server replays the previous idempotent outcome, never emit a second `OrderCreated` event.

**Never put passwords, API keys, `Authorization` headers, card numbers, or full JSON DTOs** into events. Outboxes are often replicated to brokers, sinks, and data lakes, widening exposure beyond the source database. Every consumer must enforce schema and access rules rather than skipping tenant/privacy checks because an event is "internal."

## 6. PostgreSQL Schema: Order and Outbox in the Same Database

Minimal schema supporting atomic writes and relaying:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    external_reference VARCHAR(120) NOT NULL,
    request_fingerprint CHAR(64) NOT NULL,
    status VARCHAR(30) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_orders_tenant_extref
        UNIQUE (tenant_id, external_reference)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    aggregate_type VARCHAR(60) NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_owner UUID,
    leased_until TIMESTAMPTZ,
    published_at TIMESTAMPTZ,
    last_error_code VARCHAR(80),
    CHECK (status IN (
        'PENDING', 'IN_FLIGHT', 'PUBLISHED', 'DEAD_LETTER'))
);

CREATE INDEX outbox_pending_idx
    ON outbox_events (status, next_attempt_at, occurred_at);

CREATE INDEX outbox_expired_lease_idx
    ON outbox_events (status, leased_until)
    WHERE status = 'IN_FLIGHT';

CREATE INDEX outbox_aggregate_idx
    ON outbox_events (
        tenant_id, aggregate_type, aggregate_id, aggregate_version);
~~~

**This schema is a reference design** and does not ensure integrity without application policy. Production should enforce a **unique constraint on `(tenant_id, aggregate_type, aggregate_id, aggregate_version, event_type)`** when each version emits at most one event of a given type; if one version legitimately emits multiple events of the same type, choose a different business event ID/invariant instead of a mismatched unique constraint. DB constraints protect state, not JSON schema validation.

Keep broker operations out of these SQL statements. **All order and outbox writes must use the same `DataSource` and transaction manager**; if the outbox repository connects to a different database, standard **`@Transactional`** will not guarantee atomicity.

**Do not blindly add a direct FK from outbox events to `orders`**: event retention often outlives orders, and orders may be archived or deleted. Design referential integrity around retention needs so purging orders never breaks audit or event history.

## 7. Java/Spring: Writing Aggregate and Outbox Inside One `@Transactional`

Inbound client DTOs **exclude** `tenantId`, `ownerId`, and `eventId`; the server controls them:

~~~java
public record CreateOrderRequest(
    @NotBlank String cartId,
    @NotBlank String shippingAddressId
) {}

public record OrderResponse(UUID id, String status) {}

public record CreatedOrder(UUID id, String status) {}
~~~

Service saving the order and outbox in the same transaction:

~~~java
@Service
public class OrderCommandService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final OrderAuthorizationPolicy access;
    private final RequestFingerprint fingerprints;
    private final Clock clock;

    public OrderCommandService(
            OrderRepository orders,
            OutboxRepository outbox,
            OrderAuthorizationPolicy access,
            RequestFingerprint fingerprints,
            Clock clock) {
        this.orders = orders;
        this.outbox = outbox;
        this.access = access;
        this.fingerprints = fingerprints;
        this.clock = clock;
    }

    @Transactional
    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public CreatedOrder createOnce(
            CreateOrderRequest request,
            String idempotencyKey,
            Authentication caller) {

        String tenantId = access.requireAuthorizedTenant(caller);
        access.requireCartOwnership(caller, request.cartId());
        access.requireAddressOwnership(
            caller, request.shippingAddressId());

        UUID orderId = UUID.randomUUID();
        String fingerprint = fingerprints.of(
            tenantId, request); // Canonical request digest.

        OrderEntity order = OrderEntity.newCreated(
            orderId, tenantId, idempotencyKey,
            fingerprint, request.cartId(),
            request.shippingAddressId());

        orders.save(order);

        OrderCreatedV1 event = new OrderCreatedV1(
            UUID.randomUUID(), orderId, tenantId,
            1L, Instant.now(clock),
            order.totalMinor(), order.currency(), "CREATED");

        outbox.save(OutboxEntity.pending(
            event, "OrderCreated", 1));

        return new CreatedOrder(orderId, "CREATED");
        // Transaction commits after method completes via proxy.
    }
}
~~~

**`OrderEntity`, `OrderCreatedV1`, `OrderRepository`, `OutboxEntity`, `OutboxRepository`, `RequestFingerprint`, and `OrderAuthorizationPolicy`** are application components to implement; the snippet highlights the boundary. **`OrderCreatedV1`** should serialize to the Section 5 contract with required business fields rather than dumping the full entity. `eventId` is generated **once** and saved in the outbox.

Requirements for atomicity here:

- Both repositories must share the **same `DataSource` and transaction manager**. Never point the outbox repository at a separate DB expecting one `@Transactional` to cover both.
- **`createOnce`** must be invoked through the **Spring transaction proxy**, never via self-invocation inside the same class bypassing the interceptor.
- Configure rollback rules to match exceptions: Spring `@Transactional` rolls back by default on `RuntimeException`/`Error`; specify **`rollbackFor`** if checked exceptions are used.
- **Flush is not commit**: JPA may defer SQL until flush/commit. Never treat a returned `save` call as committed data.
- Never call HTTP clients, brokers, or email senders **inside this transaction**. Keep it short with proper lock/query timeouts to avoid pinning DB connections.
- Emit events only for **real state changes**. If a command performs no new mutation (e.g., an idempotent replay), do not insert a second `OrderCreated` event.

When entities use **`@Version`**, keep version values consistent with your model. Here `OrderCreated` carries `aggregateVersion=1` defined by the domain; do not force values onto a JPA-managed `@Version` field without testing flush/commit mapping.

### Repositories and Events Must Be Tenant-Scoped

Define queries scoped by **tenant + business reference**:

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity>
        findByTenantIdAndExternalReference(
            String tenantId, String externalReference);
}
~~~

All reads and replays must check tenant against the authenticated principal; never look up orders globally by idempotency key without tenant scoping. The unique constraint **`(tenant_id, external_reference)`** resolves races that Java "check-then-insert" cannot handle.

## 8. HTTP API: 201 After Commit, Idempotency for Retries

The controller delegates to a facade that **creates once or returns the previously persisted result**:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final IdempotentOrderFacade facade;

    public OrderController(IdempotentOrderFacade facade) {
        this.facade = facade;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            @RequestHeader("Idempotency-Key") String key,
            Authentication authentication) {

        CreatedOrder order =
            facade.createOrReplay(body, key, authentication);

        URI location =
            URI.create("/api/v1/orders/" + order.id());

        return ResponseEntity.created(location)
            .cacheControl(CacheControl.noStore())
            .body(new OrderResponse(
                order.id(), order.status()));
    }
}
~~~

**`IdempotentOrderFacade`** is an abstraction to implement: identical **`tenant + key + fingerprint(payload)`** returns the same order/response per contract; **same key with a different payload** is rejected (typically **`409 Conflict`**); blank, oversized, or malformed keys return **`400`**. Define TTL, key scope, canonical payload hashing, and concurrent duplicate handling. Never use a body hash alone as authentication or a tenant key.

In the Section 6 schema, **`external_reference`** acts as the durable identifier paired with **`Idempotency-Key`** for this example, while **`request_fingerprint`** is a canonical digest detecting key reuse with altered payloads. In practice, a dedicated **`idempotency_requests`** table is preferable if endpoints have varied responses/stages or store serialized responses for replay. An idempotency key can contain identifying text; enforce length/character limits and redact or protect it in logs.

### Race Conditions: Recover Outside the Failed Transaction

Reference facade algorithm:

~~~text
1. Validate key; resolve trusted tenant/principal.
2. Canonicalize body and compute fingerprint.
3. Call orderCommandService.createOnce(...) via Spring proxy;
   transaction saves order + outbox; return 201 if commit succeeds.
4. On unique conflict over (tenant_id, external_reference):
   - the failed creation transaction must finish rolling back;
   - open a NEW read transaction to look up order by tenant + key;
   - matching fingerprint: replay stored result (emit no new event);
   - mismatched fingerprint: 409 IDEMPOTENCY_KEY_REUSED.
5. On other constraints or DB/commit failures: DO NOT assume
   duplicate; classify 5xx/503 and reconcile uncertain outcomes.
~~~

**Never catch `DataIntegrityViolationException` and keep querying with `EntityManager` inside the same failed transaction**: it may be marked rollback-only or aborted in PostgreSQL. Moreover, unique violations can surface **at commit after the method returns**, so the facade must catch exceptions **outside the transaction boundary**. Open a separate transaction (or bounded retry after conflict) to read the committed record.

If two concurrent POSTs carry the same key, the DB unique constraint lets only one win. The facade also verifies fingerprint, tenant, and stored result; retries must never emit another `OrderCreated`. When unsure whether `create` committed due to a dropped connection, query **operation/order status** by business reference instead of blindly creating a new event.

### Illustrative Wire-Level Contract

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/4f226ceb-1246-4594-9e6a-777e59db7677
Content-Type: application/json
Cache-Control: no-store

{
  "id": "4f226ceb-1246-4594-9e6a-777e59db7677",
  "status": "CREATED"
}
~~~

**201** means the order and outbox committed—**not** that Inventory or Billing received the event yet. This facade **replays the original 201 response** for matching key/payload (without creating a new resource); another API might document returning 200 with the existing resource. Consistency and documentation matter—never return a fresh 201 with a different ID.

If the endpoint actually only accepts an **asynchronous command** and hasn't created the order yet, return **`202 Accepted` + `Location` of the operation resource**, tracking `PENDING`/`RUNNING`/`SUCCEEDED`/`FAILED`. Never return 202 unless work was durably enqueued.

### Related HTTP Statuses and Errors

| Scenario | Suggested Status | Meaning |
| --- | --- | --- |
| Order + outbox committed | **201 Created** | Order exists and event awaits delivery |
| Same key/payload replayed | **Original 201** or 200 per contract | No new state change or event |
| Key reused with different payload | **409 Conflict** | Rejected; not processed as a new request |
| Invalid JSON/validation | **400 Bad Request** | No order or outbox written |
| Unauthenticated / unauthorized | **401/403** | Client-claimed tenant never trusted |
| Referenced resource belongs to another tenant | **404/403** per policy | Prevents leaking other tenants' resources |
| DB failed to commit / transient outage | **503 or 500** depending on cause | Does not promise unconditional retry safety |
| Event still pending, downstream incomplete | **Not an HTTP error on order creation** | Track downstream state via operation/resource |

**A broker outage need not turn 201 into 503**: if the DB commits the outbox and backlog stays within operational limits, order creation can succeed and the relay catches up later. If the outbox/DB cannot persist durably, **roll back** and never return a false 201.

## 9. Event Payloads and JSON Serialization Stability

Outboxes **must never store mutable Java object references**. Construct the event payload from a snapshot of the new state **inside the transaction**, serialize consistently, and persist bytes/JSON matching a versioned schema.

Example:

~~~java
public record OrderCreatedV1(
    UUID eventId,
    UUID orderId,
    String tenantId,
    long aggregateVersion,
    Instant occurredAt,
    long totalMinor,
    String currency,
    String status
) {}
~~~

An outbox row stores **`event_id`, `event_type`, `schema_version`, `payload` JSONB, `tenant`, and aggregate ID/version**; the relay **should not reload and re-serialize `OrderEntity`** at publish time. Reading the entity later could leak subsequent state updates into an `OrderCreated` event, corrupting its historical fact.

For `Instant`, `BigDecimal`, enums, and nullable fields, specify **JSON schemas, number formatting, timezones, field names, and evolution rules**. Old consumers need a strategy for additive fields; bump `schemaVersion` and test compatibility on breaking changes.

**`eventId` is the event's business identity** for deduplication; **`correlationId`** is only for tracing and cannot replace `eventId` because one correlation spans many events. **`operationId`** links HTTP/idempotency to the workflow—do not mint a fresh UUID on every attempt of an already-recorded command.

## 10. Polling Relay: Claim, Publish, ACK, and Retry

Relays often run as scheduled workers. A classic mistake is **`SELECT`ing `PENDING` rows and publishing without atomic claiming**: two workers can pick up the same row. Use row locks/leases, short transactions, and explicit retry schedules.

### Claiming a Batch with PostgreSQL `SKIP LOCKED`

SQL executed inside **one short transaction**:

~~~sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE
       (status = 'PENDING' AND next_attempt_at <= now())
       OR
       (status = 'IN_FLIGHT' AND leased_until < now())
    ORDER BY occurred_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE outbox_events AS o
SET status = 'IN_FLIGHT',
    lease_owner = :claim_token,
    leased_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING o.*;
~~~

**`claim_token`** is a fresh random UUID **per claim batch**, not a static worker ID reused across runs. Later `UPDATE`/ACK statements require this token so a stalled old worker cannot mark a record `PUBLISHED` after its lease expired and another worker took over.

**`FOR UPDATE SKIP LOCKED`** lets multiple relays read disjoint rows without blocking one another; it **does not automatically keep events for the same aggregate in order**, nor does it eliminate duplicates if a lease expires or a broker ACK drops. Run claiming inside a short transaction and **commit before network I/O**.

Once the broker returns a **durable publish ACK**, update:

~~~sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = now(),
    lease_owner = NULL,
    leased_until = NULL
WHERE event_id = :event_id
  AND status = 'IN_FLIGHT'
  AND lease_owner = :claim_token;
~~~

Verify **rows affected == 1**. If 0, the worker lost ownership; do not assume the row is `PUBLISHED`—inspect/log and rely on consumer idempotency. On broker errors or timeouts, run a separate claim-token-checked `UPDATE` returning the row to `PENDING` with **`next_attempt_at = now() + backoff`**. If the worker crashes before updating, **`leased_until`** lets another worker reclaim it.

**Lease duration must exceed bounded publish time**, or renew leases actively; large batches with slow network sends can expire leases on tail items before they are even sent. Keep batches small, bound concurrency, and measure latency. Never hold transactions or row locks while waiting on the broker.

### Java/Spring Relay Pseudocode

~~~java
@Configuration
@EnableScheduling
class OutboxSchedulingConfiguration {}

@Component
public class OutboxRelay {
    private final OutboxClaims claims;
    private final BrokerPublisher broker;

    public OutboxRelay(OutboxClaims claims,
                       BrokerPublisher broker) {
        this.claims = claims;
        this.broker = broker;
    }

    @Scheduled(fixedDelay = 200)
    public void drain() {
        UUID claimToken = UUID.randomUUID();
        List<OutboxRecord> batch =
            claims.claimAvailable(50, claimToken);
        // claimAvailable runs @Transactional in another Spring bean.
        // Transaction commits before publishing starts.

        for (OutboxRecord record : batch) {
            try {
                broker.publishAndAwaitAck(
                    record.eventId(),
                    record.aggregateKey(),
                    record.payload());

                claims.markPublished(
                    record.eventId(), claimToken);
            } catch (Exception ex) {
                claims.scheduleRetry(
                    record.eventId(), claimToken,
                    Backoff.forAttempt(record.attempts()));
            }
        }
    }
}
~~~

**`OutboxClaims`, `BrokerPublisher`, `OutboxRecord`, and `Backoff`** are abstractions to implement; this is a skeleton. Each outbox status update method should run in its own transaction. Configure **durable publisher ACKs** (e.g., Kafka `acks=all`/replication per broker policy), delivery timeouts, in-flight limits, and retries. **A broker ACK does not mean consumers have processed the message.**

Never log raw broker exceptions or credentials; log **`eventId`, `eventType`, sanitized `aggregateKey`, `attempts`, error category, and latency**. For non-recoverable errors (schema/serialization/invalid destination), move rows to **`DEAD_LETTER`** with alerting and audited replay rather than spinning endlessly in hot retries.

### Limitations of Polling

- **Latency** depends on polling interval, batch size, DB load, and relay count.
- Scanning huge outbox tables pressures the DB; index properly and set partitioning/archival and TTL policies.
- **`SKIP LOCKED`** does not guarantee strict fairness when failing records are re-claimed repeatedly or backlogs spike.
- **Multiple instances** can run relays concurrently, but require testing leases, claim tokens, crashes, and failovers.
- **One row + one broker ACK** is not a distributed transaction. If the broker accepts an event and the ACK drops, the record replays.

## 11. Consumer Idempotency: Handling Duplicates Without Duplicating Side Effects

**At-least-once delivery** means the same `eventId` can arrive **multiple times**. If Inventory receives `OrderCreated` and deducts stock on every delivery, inventory corrupts regardless of the producer's outbox.

An **inbox/deduplication table** in the consumer's database:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Inside one consumer transaction:

~~~text
BEGIN
  INSERT INTO consumed_events(consumer_name, event_id)
    VALUES('inventory-reserver', eventId)
    ON CONFLICT DO NOTHING
  if inserted_rows == 0:
    COMMIT; ACK message; return   # Event already processed.
  else:
    verify event schema, tenant, aggregate/version policy
    apply reservation business change
    COMMIT
ACK message after DB commit
~~~

**Write the deduplication marker and business mutation in the same consumer DB transaction.** If the transaction rolls back, the marker rolls back too so redelivery can retry. If the DB commits and the broker offset ACK fails, the broker redelivers and the marker safely skips the duplicate.

### Java/Spring Consumer Skeleton

~~~java
@Service
public class InventoryOrderConsumer {
    private final ConsumedEventRepository inbox;
    private final InventoryReservationService inventory;

    public InventoryOrderConsumer(
            ConsumedEventRepository inbox,
            InventoryReservationService inventory) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void process(OrderCreatedV1 event) {
        boolean firstTime = inbox.tryInsert(
            "inventory-reserver", event.eventId());

        if (!firstTime) return;

        inventory.reserveForOrder(
            event.tenantId(), event.orderId());
        // Same DB transaction as the inbox marker.
    }
}
~~~

If `reserveForOrder` calls **another service over HTTP** or sends external emails, the inbox marker and external side effect **do not share a DB transaction**. Avoid duplicates using a **downstream outbox on the consumer**, a downstream **`Idempotency-Key`**, or compensating workflows. Never claim "an inbox is enough" for external side effects.

**Never use `correlationId` as a deduplication key.** One order request may emit `OrderCreated`, `PaymentRequested`, and `InventoryReserved` sharing the same correlation ID; only **`eventId` + consumer identity** (or a genuine business operation ID) uniquely tracks processing.

### Ordering Multiple Events for the Same Aggregate

Suppose one order emits:

~~~text
OrderCreated  (aggregateVersion=1)
OrderPaid     (aggregateVersion=2)
OrderCancelled(aggregateVersion=3)
~~~

If relay A publishes version 2 before relay B publishes version 1, consumers can receive `OrderPaid` before `OrderCreated`. **`ORDER BY occurred_at` + `SKIP LOCKED` does not guarantee order** across multiple workers, leases/transactions, and broker partitions.

Options:

- Partition events by **`tenant + aggregateId`** with stable broker keys so an aggregate's events land in one partition; still prevent **the producer from publishing out of order**.
- Allow **at most one in-flight event per aggregate** or serialize per aggregate in the relay, backed by indexes and race tests.
- Use **commit-log CDC** when commit-ordered streams are needed, while still designing aggregate versions, partitioning, and multi-channel handling.
- Consumers track **`lastAppliedVersion`**, reject/defer out-of-sequence events above the next expected version, ignore already-applied duplicates, and run replay/reconciliation for missing gaps.

**Strict consecutive versioning applies only when one event corresponds to each state revision.** If a transaction emits multiple events or skips versions on non-emitting updates, do not hardcode "+1 required" without a dedicated event-stream sequence.

## 12. CDC Instead of Polling: Architectural Trade-Offs

**Change Data Capture (CDC)** reads changes from the database transaction log (e.g., PostgreSQL WAL via Debezium) and streams outbox rows to the broker. CDC implements the relay phase; **it does not replace writing the outbox inside the business transaction**.

~~~mermaid
flowchart LR
    A[OrderService @Transactional] --> B[(Orders + Outbox)]
    B --> C[PostgreSQL WAL]
    C --> D[CDC Connector]
    D --> E[Broker topic]
    E --> F[Consumer dedup]
~~~

| Criterion | Polling Relay | Transaction-Log CDC |
| --- | --- | --- |
| Implementation | Scheduled worker, SQL claim/lease | Connector/replication slot, log capture |
| DB load | Polling queries, indexes, status UPDATEs | WAL stream; depends on retention/slots |
| Latency | Tied to polling interval/batch size | Typically low while connector is healthy |
| Ordering | Must serialize per aggregate explicitly | Follows source commit log; still needs partition/consumer policy |
| Operations | Retries, DLQ, archival, leases | Lag, connector restarts, WAL retention, snapshots, schema evolution |
| Duplicates | Possible on ACK/lease failures | Possible on connector restarts/replays |
| Best suited for | Teams preferring pure SQL and simpler infra | Existing CDC platforms or high-throughput/low-latency needs |

CDC can use an **outbox event router** to map `eventType`/`aggregateKey` to topics, provided `eventId`, `schemaVersion`, `tenant`, and routing keys are mapped consistently. **Never call networks directly from DB triggers**, as that couples DB transactions to broker availability; DB triggers writing to an outbox table inside the same DB can work if schemas and permissions are tightly controlled.

If a CDC connector stalls, a PostgreSQL **replication slot can retain WAL** until disk fills up. Monitor connector lag, WAL retention, slot status, permissions, and recovery. Plan snapshots and restarts so stale historical events are not unexpectedly re-emitted; consumers must stay idempotent either way.

## 13. Failure Matrix: Anticipate Before Production

| Failure Point | What Happens? | Safe Recovery |
| --- | --- | --- |
| DB order insert fails before commit | No event commits | Both order and outbox roll back; return appropriate error |
| Outbox insert fails | Transaction must roll back order | Never return false 201; report persistence error |
| Process crashes right after commit | Order + outbox remain persisted | Relay picks up `PENDING` rows after restart |
| Broker unavailable | Outbox stays intact; backlog grows | Retry with backoff, alert, never drop events |
| Broker accepts, producer ACK lost | Publish outcome uncertain | Retry with same `eventId`; consumer deduplicates |
| Relay crashes after ACK before `PUBLISHED` | Event may replay | Lease expires, worker retries, consumer deduplicates |
| Relay lease expires during slow publish | Another worker replays | Bounded timeouts / lease renewal, deduplication |
| Broker delivers same message twice | Consumer receives duplicate | Unique inbox + transaction |
| Consumer DB commits, offset ACK fails | Consumer redelivered event | Inbox marker ignores duplicate |
| Consumer DB rolls back | Broker redelivers | Inbox rolls back too; retries per policy |
| Incompatible event payload | Consumer fails repeatedly | Schema/version validation, DLQ/quarantine, manual replay |
| Aggregate events arrive out of order | Invalid state transition | Aggregate sequence, partition key, serialization/reordering |
| DB commit outcome uncertain due to network | Caller may retry | Idempotency lookup; never blindly spawn a new operation |

Operational policies to define:

- **Poison events**: never infinitely hot-retry until an entire partition stalls; move to observable quarantine/DLQ with schema/consumer fixes.
- **Backpressure**: when outbox backlogs exceed recoverable thresholds, apply admission control, scale relays, or shed load per policy. Never let outbox storage fill disk and take down core writes.
- **Reconciliation**: periodically compare committed aggregates against outbox/events, detect gaps, and replay intentionally without synthesizing duplicate events blindly.
- **Replay**: keep `eventId` stable when redelivering the same fact; when emitting a new corrective fact, generate a new `eventId` referencing causation to the original event.

## 14. Security: The Outbox Is Not Exempt from Access Controls

Outbox events travel to brokers, data platforms, and many consumers. Thus an internal row can create a **larger** exposure surface than the source entity if payloads carry credentials or personal data.

### Securing the REST and Database Boundaries

- **Inbound authentication:** Spring Security must validate JWT/opaque tokens, issuer, audience, and scopes—never decode JWTs without verification.
- **Object-level authorization:** tenant/user on orders must come from verified principals and domain memberships, never from JSON, query params, or untrusted `X-Tenant-Id` headers.
- **Never log raw `Idempotency-Key` values** if they may embed sensitive IDs. Enforce length/character limits and fingerprint canonical payloads; if bodies are predictable or contain PII, consider keyed HMAC rather than unkeyed hashes.
- **Least-privilege DB access:** app writes only required tables; relay reads/updates only outbox status; operators cannot arbitrarily mutate payloads.
- **Broker security:** TLS/mTLS or platform auth, per-producer/consumer topic ACLs, secret rotation; never leave topics open simply because events are "internal."
- **Replay/DLQ:** privileged actions capable of triggering side effects; require approval, auditing, and per-tenant boundaries.

Spring Security example for the order-creation API:

~~~java
@Configuration
@EnableMethodSecurity
class OrdersSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/api/v1/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            .sessionManagement(s -> s
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

This is a **Bearer-only API template**, not a complete config for cookie/session apps. Add fallback security chains for URIs outside `/api/**`, issuer/audience validators, and read/write resource rules. **Never blindly disable CSRF** for cookie-authenticated endpoints. Scope checks are only the first gate; the service must still verify `cartId`/`shippingAddressId` ownership.

### Payload Minimization and Privacy Protection

Exclude from the outbox: access/refresh tokens, passwords, API keys, card numbers/CVVs, entire DTOs, stack traces, raw request headers, and unnecessary personal contact details. If Billing genuinely needs sensitive fields, **fetch via an authorized API** using `orderId` instead of broadcasting them to every subscriber.

Use versioned schemas with field allowlists; encrypt at rest and in transit; define retention for outboxes, brokers, DLQs, archives, and backups. **Immutable events do not mean keep forever**, and pseudonymized data may still fall under data-protection regulations.

## 15. Operations: Backlogs, Retention, and Reconciliation

| Metric | Question |
| --- | --- |
| **`outbox_pending_count`** | How many events remain unpublished? |
| **`oldest_pending_age_seconds`** | How long has the oldest event waited? |
| **`publish_retry_total` / `errors`** | Are the broker or mappings failing? |
| **`published_lag_seconds`** | How long from `occurredAt` to broker ACK? |
| **`consumer_processing_lag`** | Once broker receives, how long until consumers apply state? |
| **`dead_letter_count`** | How many events need human intervention? |
| **`duplicate_detected_total`** | How many redeliveries were caught? |
| **`outbox_storage` / `WAL_lag`** | Is DB/CDC at risk of filling disk? |

Use route groups, event types, error categories, brokers, and tenant tiers as metric labels; **never use `eventId`, `orderId`, `userId`, or raw URLs as high-cardinality labels**. Structured logs with `eventId`/`correlationId` aid debugging once payloads and tokens are redacted.

### Safe Data Cleanup

- With polling, purge or archive **only `PUBLISHED`** rows per retention policy after durable broker ACKs. Never delete `PENDING` or `IN_FLIGHT` rows to shrink a backlog.
- With CDC, check **replication slots, WAL retention, connector offsets, and snapshot behavior** before changing cleanup policies.
- Time-based partitioning/archival helps at scale; never drop partitions containing events needed for replay or legal hold.
- When backlogs exceed capacity, scale relays, throttle admission, or enter degraded mode per runbook; never allow disk exhaustion without alerts.

**Failure policy:** if the transaction cannot save the outbox, **roll back the business change** and never return 201. If the outbox committed while the broker is merely slow within safe backlog limits, returning 201 remains valid; if backlog exceeds SLO recovery capacity, shed incoming requests intentionally. Never let HTTP status depend arbitrarily on broker timeout timing.

### Reconciliation

Periodically compare **committed aggregate changes against outbox/event records and downstream progress**, locate gaps, and replay purposefully. Replaying an original event keeps the **same `eventId`**; emitting a new corrective fact creates a **new `eventId`** linked via causation to the prior event. Replay must never bypass inbox deduplication or tenant checks.

## 16. OpenAPI 3.1: Publishing 201 Before Downstream Completion

Condensed contract for the Orders API:

~~~yaml
openapi: 3.1.0
info: { title: Orders API, version: 1.0.0 }
paths:
  /api/v1/orders:
    post:
      summary: Create order and write outbox in the same DB transaction
      description: >
        201 means order and outbox committed.
        Inventory/Billing process asynchronously.
        Retry with same tenant, key, and body returns original outcome;
        reusing key with different body returns 409.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string, minLength: 1, maxLength: 120 }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId, shippingAddressId]
              additionalProperties: false
              properties:
                cartId: { type: string, minLength: 1 }
                shippingAddressId: { type: string, minLength: 1 }
      responses:
        '201':
          description: Order and outbox event committed
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderResponse' }
        '400':
          description: Invalid request or idempotency key
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '401':
          description: Missing or invalid token
          headers:
            WWW-Authenticate:
              schema: { type: string }
        '403': { description: Caller lacks permission }
        '404': { description: Cart or address outside caller scope }
        '409':
          description: Idempotency-Key reused with different payload
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
        '503':
          description: Unable to persist durably or overloaded
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/ApiProblem' }
components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer }
  schemas:
    OrderResponse:
      type: object
      required: [id, status]
      properties:
        id: { type: string, format: uuid }
        status: { type: string, const: CREATED }
    ApiProblem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
~~~

**OpenAPI does not create transactions or consumer idempotency.** A client using this API must not interpret 201 as "stock reserved" or "payment captured." If clients need progress on long workflows, add a GET order/fulfillment status endpoint, or design **`202 Accepted` + operation resource `Location`** when requests are initially persisted only for async execution.

## 17. Testing: Prove Commits, Duplicates, and Recovery

Unit tests mocking repositories and asserting `verify(save)` **do not prove atomic database transactions**. Combine **MockMvc/security tests**, **PostgreSQL integration** (e.g., Testcontainers), **broker/relay integration**, concurrency, and fault injection. Isolate test environments so messages never hit production topics.

### HTTP + Database: Happy Path

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderOutboxIntegrationTest {
    @Autowired MockMvc mockMvc;
    @Autowired OrderRepository orders;
    @Autowired OutboxRepository outbox;

    @Test
    void oneHttpCreateCommitsOrderAndOutbox()
            throws Exception {

        MvcResult result = mockMvc.perform(
                post("/api/v1/orders")
                    .with(jwt()
                        .jwt(j -> j.subject("buyer-1")
                            .claim("tenant_id", "tenant-a"))
                        .authorities(
                            new SimpleGrantedAuthority(
                                "SCOPE_orders:write")))
                    .header("Idempotency-Key", "checkout-841")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                      {"cartId":"cart-42",
                       "shippingAddressId":"addr-8"}
                      """))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andReturn();

        String location = result.getResponse()
            .getHeader("Location");
        UUID id = UUID.fromString(
            location.substring(location.lastIndexOf('/') + 1));

        assertThat(orders.findById(id)).isPresent();
        assertThat(outbox.countByAggregateIdAndEventType(
            id, "OrderCreated")).isEqualTo(1L);
    }
}
~~~

This test assumes fixtures for **`cart-42` and `addr-8` owned by `buyer-1`/`tenant-a`**, authorization policies, mappers, schema, and repository methods, with `@EnableMethodSecurity` active. **`jwt()` in `spring-security-test` creates a mock authentication without checking JWT signature, issuer, or audience**; write separate tests with signed test JWTs and mock JWKS/introspection to verify resource-server validation.

**Avoid placing `@Transactional` on the entire test method** when verifying request commits: test-level rollbacks can mask failures occurring at commit time. After HTTP 201, inspect the DB from an independent transaction using real PostgreSQL or Testcontainers matching production to verify unique constraints.

### Fault Injection and Concurrent Requests

| Test Case | Invariant to Assert |
| --- | --- |
| Happy path | One order + one `OrderCreated` outbox row after 201 |
| Outbox INSERT fails | **Order rolls back**; no state change without event |
| Order INSERT/commit fails | **Outbox rolls back**; no orphan event |
| Two concurrent POSTs with same tenant/key/payload | One order/event; both replay same resource |
| Two POSTs with same key, different payload | 409, existing order/event untouched |
| Two tenants using the same key string | Two isolated scopes; no cross-tenant replay |
| 401/403 or cross-tenant cart/address | Neither order nor outbox written; zero resource leaks |
| Crash after commit before publish | `PENDING` record stays; worker publishes on restart |
| Broker accepts event, ACK lost | Redelivery keeps **same `eventId`**; consumer effect executes once |
| Crash after ACK before marking `PUBLISHED` | Duplicate delivery remains safe |
| Two relays claim concurrently | Never co-own a row while lease is valid |
| Lease expires + late ACK | Old claim token cannot overwrite newer claim result |
| Consumer transaction rolls back | Inbox dedup marker rolls back so retry can process |
| Missing schema or wrong version event | Quarantined/DLQ + alert; never silently dropped |
| Version 2 arrives before version 1 | Ordering/reconciliation policy behaves properly |
| Prolonged broker/CDC outage | Backlog/WAL metrics alert; disk does not silently fill |
| Outbox payload/logs | No tokens, secrets, or excess PII |

**Inject faults right at boundaries:** make the outbox repository throw at flush; kill the relay right after broker ACK; simulate producer timeout after broker receipt; kill the consumer after DB commit before offset ACK; force lease expiration. Simply mocking `publish` to return success never proves correctness against these faults.

### Testing Consumer Deduplication Against a Real Database

~~~text
1. Deliver OrderCreated(eventId = E) the first time.
2. Consumer begins transaction, inserts inbox(E), reserves stock.
3. Commit consumer DB, but omit broker ACK.
4. Redeliver same eventId = E.
5. INSERT inbox(E) detects duplicate; skips second reservation.
6. Assert: count(inbox E) = 1, inventory reservation = 1.
7. Deliver a new valid event E2 for another order:
   system processes it normally.
~~~

If the side effect sends an email or calls a Payment API, test **downstream idempotency** separately; an inbox marker in the consumer DB does not protect side effects outside that transaction.

## 18. Exercise: Asynchronous Orders, Inventory, and Payments

You are building an **Orders API** backed by PostgreSQL, Kafka, and two consumers (Inventory and Billing). Users may double-click order submission on flaky networks, Kafka may go down for several minutes, and a consumer may crash after writing to its database before sending an ACK.

Requirements:

1. Diagram the **dual-write timeline** for at least three failures: DB commit before publish, publish before rollback, and lost ACK with retry.
2. Design **`orders` / `outbox_events` / idempotency state** with unique constraints, status, lease, `next_attempt_at`, `eventId`, and fingerprint.
3. Write a Java/Spring endpoint accepting **`Idempotency-Key`**; a `@Transactional` service saves order + outbox, checks tenant/scope, and returns 201/409/503 accurately.
4. Implement a **polling relay** with `SKIP LOCKED`, claim tokens, leases, backoff, and `markPublished` strictly after ACK. Explain the **CDC** alternative.
5. Write the Inventory consumer with **`unique(consumer, eventId)`** inbox and transactional business writes. Describe handling when `OrderPaid` arrives before `OrderCreated`.
6. Run **100 concurrent POSTs** across two API instances with the same key: only one order/event; with two distinct payloads, one succeeds and the other gets 409 depending on ordering.
7. Write at least **12 tests** covering rollback, broker outage, ACK loss, late ACK, duplicates, out-of-order delivery, tenant isolation, and invalid tokens.
8. Propose a backlog dashboard, DLQ, replay runbook, retention/PII controls, and when the API should reject new requests.

**Deliverables:** HTTP/OpenAPI contract, SQL schema, Spring code, relay pseudocode, event JSON schema, failure-mode table, test results, and an ADR stating achieved vs unachieved guarantees.

### Extension Questions

- If payment must finish *before* confirming "Order confirmed," is an outbox alone enough? How would you add a **Saga/process manager** with `CREATED`, `PAYMENT_PENDING`, `PAID`, `FAILED`, and compensation?
- If order price/details might change before the relay publishes, why must the event hold a snapshot or commit-time version rather than re-querying latest state?
- If strict per-aggregate ordering is mandatory across three relay workers, do you pick per-aggregate serialization, partition keys, or commit-log CDC? What tests prove it?

## 19. Checklist and Conclusion

| Check | Completion Criteria |
| --- | --- |
| Correct dual-write boundary? | Order and outbox share **one DB transaction**; no broker calls inside it |
| Event contract defined? | `eventId`, type/version, `aggregateId`/version, tenant, timestamp, minimal payload |
| Proper HTTP semantics? | 201 after commit, 202 only with durable operation, 409 on mismatched key reuse |
| Idempotency enforced? | Same tenant/key/body replays prior result; unique constraint handles concurrency |
| Relay atomic? | Claim/lease, retry/backoff, `markPublished` post-ACK, fencing token against stale workers |
| Duplicates tolerated? | At-least-once delivery, transactional consumer inbox, idempotent downstream |
| Ordering addressed? | Keys/sequences/per-aggregate serialization and gap detection where required |
| Recovery planned? | Broker/CDC outages, crash windows, DLQ, replay, reconciliation |
| Security enforced? | Tenant authz, TLS/topic ACLs, no excess secrets/PII, replay/retention controls |
| Ops & testing verified? | Lag/oldest-pending metrics, DB/broker integration, concurrency/fault injection |

**Conclusion:** Transactional Outbox does not turn multiple services into a distributed transaction. Instead, it resolves the critical boundary by **persisting business changes and event intent in one commit**, then **delivering asynchronously with retries**. Combined with **consumer idempotency, ordering policies, tenant checks, clear HTTP contracts, and backlog observability**, it forms a reliable business-consistency foundation for distributed REST APIs.
