# EventBridge and Event Bus Design on Alibaba Cloud

> **Chapter:** API and Workflow Orchestration  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Context:** Building, connecting, and operating Java/Spring Boot applications on Alibaba Cloud with ECS, ACK, SAE, Function Compute, API Gateway, OSS, RDS, Cloud Message Queue, VPC, RAM, CloudMonitor, and Simple Log Service. This lesson focuses on **Alibaba Cloud EventBridge**, **event-driven architecture** thinking, and methods for designing an **event bus** that is evolvable, observable, secure, and cost-controlled.

## 1. The problem: one order event, multiple systems that need to know

An e-commerce site runs Spring Boot `order-service` writing orders to RDS. Once an order is paid, three distinct systems need to react:

- `notification-service` sends a customer notification.
- `analytics-service` updates sales metrics in the data pipeline.
- `loyalty-service` awards points per business rules.
- Additionally, the operations team wants a separate alert when a transaction exhibits risk signals.

If `order-service` calls each downstream API synchronously:

```text
Order API
  -> Notification API
  -> Analytics API
  -> Loyalty API
  -> Fraud API
```

then a slow or failing downstream service slows down order creation. Every new subscriber requires editing `order-service` code; teams become tightly coupled to each other's endpoints, protocols, and deployment schedules.

An **event bus** allows the source service to emit an **integration event** stating what occurred, e.g., `com.shop.order.paid.v1`. Independent routing rules select matching events and deliver them to targets. The source service does not need to know who every subscriber is.

```mermaid
flowchart LR
    Order["Spring Boot\norder-service"] --> Publisher["Reliable event publisher\noutbox / adapter"]
    Publisher --> Bus["Alibaba Cloud EventBridge\ncustom event bus"]
    Bus --> R1["Rule: OrderPaid"]
    Bus --> R2["Rule: OrderPaid + high amount"]
    R1 --> FC["Function Compute\nnotifications"]
    R1 --> MQ["Message Queue\nloyalty workers"]
    R1 --> Data["Data pipeline / analytics\nsupported target path"]
    R2 --> Risk["Risk workflow\nsupported target"]
```

This diagram is a **reference architecture**: actual targets, configurations, and fan-out capabilities must be verified against the active **EventBridge edition, Region, event bus type, source, target, and connector**. Arrows do not imply every target is directly supported in every Region.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **event bus**, event source, event rule, event pattern, target, publisher, consumer, event stream, and message queue.
2. Design event contracts using **CloudEvents** or a compatible envelope with `id`, `source`, `type`, `time`, `subject`, `data`, and schema version.
3. Choose between a **custom event bus** and a **default/system event bus** where supported by the product version.
4. Design **routing, filtering, fan-out, content transformation**, and isolation by tenant/bounded context.
5. Combine EventBridge with **Spring Boot, RDS transactional outbox, Function Compute, RocketMQ/SMQ, Serverless Workflow, or API Gateway** where integrations fit.
6. Distinguish **delivery acknowledgement** from **business processing success**, designing retries, DLQs, replay, idempotency, and ordering.
7. Secure event buses with RAM/roles, least privilege, private connectivity, target authentication, and data protection.
8. Define end-to-end SLOs, monitor EventBridge sources/rules/targets, and build incident runbooks.
9. Estimate costs for events, rule matches, target deliveries, retries, downstream compute, and logs.
10. Complete labs deploying a test event bus, filtering events, and handling failures safely.

**Product constraint:** Alibaba Cloud EventBridge capabilities vary by **service, version/edition, Region, time, event bus type, source, target, and RAM permissions**. Example patterns and payloads here are **illustrative models or pseudo-configurations** unless stated otherwise. Do not assume EventBridge Console/API field names are static; before deploying, verify against official documentation and the Console/SDK for your target Region.

## 2. What problem does event-driven architecture solve?

Instead of synchronously orchestrating every side effect within one HTTP request, the source service **publishes a committed event**. Appropriate consumers react in their own way.

| Aspect | Synchronous multi-API calls | Using an event bus |
| --- | --- | --- |
| Coupling | Producer knows every consumer's endpoint and contract | Producer knows event contract; rules select targets |
| Subscriber extensibility | Often requires modifying producer/gateway | Can add rules/targets if governance permits |
| Failure handling | Timeouts directly impact the caller | Asynchronous downstream retries; still needs runbooks |
| User status | Can return immediate result for synchronous tasks | Typically eventual consistency; needs progress UI |
| Business orchestration | Easy to follow in short flows | Must design sagas/workflows for multi-step flows |
| Debugging | Single linear HTTP trace | Requires correlation IDs and event traces |
| Event durability | Depends on caller and target APIs | Depends on broker/bus semantics, retention, and publisher |
| Cost | Connections and service calls | Event ingestion, routing, deliveries, retries, and targets |

**Avoid misunderstandings:** An event bus **does not automatically** make a process transactional, ordered, duplicate-free, lossless, or always cheaper than HTTP. It provides **decoupling and routing**; application teams still own consistency, idempotency, authentication, and observability.

## 3. Distinguishing event, command, request, and notification

- **Domain event:** something that happened inside a bounded context, e.g., `OrderPaid`.
- **Integration event:** information with a stable contract for other systems to consume, e.g., `com.shop.order.paid.v1`.
- **Command:** an instruction asking a service to perform specific work, e.g., `ReserveInventory`; a single system owns execution.
- **Request/response:** caller typically awaits a result, e.g., querying current stock.
- **Notification:** an informational alert that does not strictly require consumers to change business state, e.g., "document uploaded."

### 3.1. Event names should state committed facts

```text
Good: OrderCreated
      OrderPaid
      InventoryReservationRejected
      InvoiceGenerated

Ambiguous:
      ProcessOrder
      HandlePayment
      UpdateSomething
      SyncData
```

`OrderPaid` means **payment has been confirmed** in the durable business source of truth; never emit it just because a user clicked the Pay button or before the provider returns a definitive result.

### 3.2. An event bus is not a saga coordinator

For multi-step workflows like reserve inventory → collect payment → ship order, an event bus can carry events and trigger targets. However, **logic deciding next steps, timeouts, compensations, and workflow state** belongs in the application or an orchestrator such as Serverless Workflow where supported. Do not cram an entire business state machine into brittle interconnected rules.

## 4. What is EventBridge and what does each component own?

Conceptual model:

```text
Event producer / source
        |
        v
Event bus
        |
        +-- Event rule 1: match pattern A --> Target X
        |
        +-- Event rule 2: match pattern B --> Target Y
        |
        +-- Event rule 3: match pattern C --> Target Z
```

| Component | Responsibility | Does NOT guarantee |
| --- | --- | --- |
| **Event source** | Generates/emits events from apps or services | DB commit alignment if publisher is poorly designed |
| **Event bus** | Accepts and organizes event streams for routing | Infinite retention like a permanent event store |
| **Event rule** | Filters events by pattern and binds targets | Correctness of consumer business logic |
| **Event pattern** | Specifies matching conditions on event attributes | Support for arbitrary expressions |
| **Event target** | Destination receiving events via connector & permissions | Exactly-once DB side effects |
| **Transformation** | Reshapes payloads/fields before delivery when supported | Automatic schema/PII safety |
| **Retry/DLQ** | Handles delivery failures where product-supported | Zero loss once retention expires |
| **Event schema** | Structural and semantic contract | Automatic handling of all schema evolution |

EventBridge components may involve **custom buses, default buses, system sources, custom sources, and event streams** depending on active configuration.

## 5. Event bus and event stream are two different abstractions

Alibaba Cloud EventBridge documents both **event bus** and **event stream** models:

- **Event bus:** evaluates events against rules and distributes matches to targets via a routing abstraction.
- **Event stream:** a point-to-point transport/synchronization pipeline from a source to a target via connectors and stream processors.
- **Message queue/streaming broker:** provides storage/delivery/consumer group/offset/partition semantics per RocketMQ/Kafka/SMQ.
- **Orchestrator:** manages multi-step workflow state with timeouts/retries/compensations that bus rules do not natively solve.

| Design question | Component to consider |
| --- | --- |
| One event triggers multiple functions conditionally | EventBridge event bus + rules |
| Workers processing jobs with consumer offsets/backpressure | RocketMQ/Kafka/SMQ per required semantics |
| Streaming events 1:1 from source to sink with a connector | EventBridge event stream or data transfer tool |
| Orchestrating 7 steps with compensation and business timeouts | Workflow engine / saga coordinator |
| Synchronous request needing immediate result | REST/gRPC/API Gateway + service |
| Atomicity between RDS commit and event publish intent | Transactional outbox / transactional messages per design |

**Do not treat EventBridge as a drop-in replacement for RocketMQ** on workloads requiring long-lived queue backlogs, strict ordering, and consumer offsets. Always check **retention, retry, durability, throughput, and quota** semantics for the exact product first.

## 6. Default bus, custom bus, and event sources

Within the event bus ecosystem, components fall into:

- **Default bus / service event source:** receives cloud-provider events from supported catalog integrations.
- **Custom bus:** created by your organization to receive application or supported integration events.
- **Custom source:** application or external event source requiring authorization.
- **Event rules:** use patterns to select events and targets.

### 6.1. How to organize custom buses

A platform with multiple bounded contexts:

```text
Bus: commerce-business-prod
  sources: order-service, payment-service, inventory-service
  types: com.shop.order.created.v1, com.shop.order.paid.v1, ...

Bus: commerce-ops-prod
  sources: approved operations/security events

Bus: commerce-business-staging
  source: staging application identities
```

This is a **naming architecture example**; verify product-allowed character rules, namespaces, naming quotas, bus types, account/Region scopes, and IAM policies.

### 6.2. Separate production and staging

Never publish test events to a production bus relying on a filter like `environment=staging`. Separate environments via **resource boundaries, credentials, accounts/Regions when needed, and IAM**; an `environment` field aids filtering, not security isolation.

### 6.3. Consequences of a shared bus

Sharing one bus across many teams cuts resource count, but:

- Rules can accidentally match another team's events.
- Team A changing a schema can break Team B.
- Quotas and cost ownership become murky.
- Misconfigured RAM policies can leak event payloads.
- Misconfigured rules with many targets widen the blast radius.

Scope buses by domain, security classification, owner, and environment—neither one bus per microservice nor one monolithic bus for the whole company.

## 7. CloudEvents: standard event envelope

EventBridge uses **CloudEvents** formatting in several integrations. For consistent contracts, reference the standard attributes:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `specversion` | CloudEvents spec version | `1.0` |
| `id` | Unique ID within the source's scope | Stable UUID/ULID |
| `source` | Identifies event-emitting context | `/commerce/order-service` |
| `type` | Versioned event type | `com.shop.order.paid.v1` |
| `subject` | Event subject, if used | `orders/9001001` |
| `time` | When event occurred at the source | `2026-11-29T03:10:00Z` |
| `datacontenttype` | Media type of `data` | `application/json` |
| `data` | Schema-defined business payload | JSON object |
| Extension attributes | Additional contract metadata | `tenantid`, `correlationid` |

**Important:** CloudEvents requires `id`, `source`, `specversion`, and `type` per spec; other attributes are typically optional. JSON sent to EventBridge may need extra fields or SDK/endpoint-specific adapters; never assume a raw CloudEvents sample works directly as a `PutEvents` API payload across all versions.

### 7.1. Sample OrderPaid envelope

```json
{
  "specversion": "1.0",
  "id": "b352e3d3-e097-45bd-847e-d8e197f5486d",
  "source": "/commerce/order-service",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/9001001",
  "time": "2026-11-29T03:10:00Z",
  "datacontenttype": "application/json",
  "tenantid": "tenant-demo",
  "correlationid": "trace-6fe24",
  "data": {
    "orderId": "9001001",
    "orderVersion": 4,
    "paymentId": "pay-1001",
    "status": "PAID",
    "totalAmount": "125000.00",
    "currency": "VND",
    "paidAtUtc": "2026-11-29T03:10:00Z"
  }
}
```

This is a **CloudEvents JSON contract example**; omit emails, card numbers, passwords, or customer addresses unless consumers truly require them. Payload shape and naming conventions are defined by the application team.

### 7.2. `id` is for dedup, not request identity

- Event `id` must remain stable across retries of the same business fact.
- A new event for a subsequent state transition gets a new ID, even for the same `subject`.
- HTTP idempotency keys protect order creation; they do not replace event IDs.
- `correlationid` supports tracing across a request/workflow.
- `tenantid` aids routing/diagnostics, **never acting as authorization proof**.

## 8. Timestamps and timezone definitions

Multiple timestamps may coexist:

```text
business_occurred_at_utc: when payment was confirmed by authoritative system
outbox_committed_at_utc: when event intent committed in RDS
bus_accepted_at_utc: when EventBridge API returned accepted
target_delivered_at_utc: when target delivery acknowledged
business_processed_at_utc: when consumer effect committed
```

Late delivery to an EventBridge target does not change `time` into arrival time. SLOs must separate event-time latency from publish/delivery latency.

### 8.1. Using UTC in event envelopes

Java example:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant occurredAt = Instant.parse("2026-11-29T03:10:00Z");
ZonedDateTime vietnamTime =
        occurredAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
// Record events in UTC; convert to user timezone only for UI display.
```

Never hardcode `+7 hours` across regions. Use `Instant` for absolute instants, `ZoneId` for business calendar conversions, and test with real timezones.

## 9. Event contracts are public team interfaces

A solid schema documents:

1. **Owner and bounded context** emitting the event.
2. **Business semantics:** emission preconditions, committed state, field meanings.
3. **Schema version:** producer/consumer compatibility rules.
4. **Identities and keys:** event ID, aggregate ID, aggregate version.
5. **Data classification:** PII, secrets, retention, and data residency.
6. **Ordering contract:** whether per-order ordering is required.
7. **Delivery/replay assumptions:** duplicates, timeouts, late events, retention.
8. **Consumer expectations:** ignore unknown fields? Which fields are required?
9. **Test vectors:** sample JSON, missing/null cases, large payloads, expanded enums.
10. **Deprecation policy:** notice window before removing fields/types.

### 9.1. Internal YAML schema metadata

```yaml
# ILLUSTRATIVE DATA CONTRACT, NOT AN EVENTBRIDGE API CONFIG.
event_type: com.shop.order.paid.v1
owner: commerce-platform
source: /commerce/order-service
subject: orders/<order-id>
schema_version: 1
occurred_when: payment ledger state committed as PAID
required:
  - event_id
  - order_id
  - order_version
  - paid_at_utc
  - total_amount
  - currency
classification: internal-business
pii: none
idempotency:
  key: event_id
ordering:
  scope: order_id
retention: defined-per-broker-and-archive-policy
consumers:
  - billing-ledger-projection
  - loyalty-service
  - analytics
```

Do not paste this YAML into the EventBridge Console as an importable rule. It is a repository/API documentation review artifact.

## 10. Planning event types and schema evolution

Consistent naming scheme:

```text
com.shop.order.created.v1
com.shop.order.paid.v1
com.shop.order.cancelled.v1
com.shop.invoice.generated.v1
com.shop.inventory.reservation-rejected.v1
```

Embedding versions in event types separates breaking contracts cleanly. Alternatively, manage versions via a schema registry/version field; **policy consistency** matters more than mandating `v1` in `type`.

### 10.1. Compatible changes

- Add optional fields with reviewed defaults/fallbacks.
- Never alter the meaning of an existing field.
- Never switch money from minor units to major units under the same name/contract.
- Never force old consumers to handle new enum values without unknown-value handling.
- Keep historical event versions replayable.
- Renaming `orderId` to `id` can break rule filters/transformations even while the producer still builds.

### 10.2. Expand–contract for event payloads

```text
Phase A: Producer emits v1
Phase B: Consumers support v1 and v2
Phase C: Producer emits v2
Phase D: Metrics confirm v1 no longer required
Phase E: Retire v1 after replay/retention horizon
```

Never delete `v1` types before checking DLQs, archived events, and lagging consumers.

## 11. Rules and event patterns: thinking before configuring

A rule captures events matching a pattern and routes them to one or more targets **per actual product capabilities**.

Condition example:

> Accept only events with `type=com.shop.order.paid.v1`, `source=/commerce/order-service`, `data.currency=VND`, and total above an approved threshold.

Split into two layers:

- **Transport/routing filtering:** type, source, tenant class, event category, supported fields.
- **Business validation:** real payment status, valid currency/amount, customer eligibility, permissions, deduplication, fraud policy—owned by the service owner.

### 11.1. Pseudo-configuration pattern sample

```json
{
  "_note": "Pseudo event pattern, not a guaranteed EventBridge API payload",
  "source": ["/commerce/order-service"],
  "type": ["com.shop.order.paid.v1"],
  "data": {
    "currency": ["VND"]
  }
}
```

Use this pattern **strictly to discuss intent**. Alibaba Cloud EventBridge defines its own **event pattern syntax and operators** for exact match, prefix, suffix, numeric comparisons, or filterable fields; verify against product-version docs before creating rules. `_note` is not a real rule field.

### 11.2. Filter patterns are not permission checks

If a pattern matches `tenantid=tenant-a`, a malicious publisher with publish rights can forge that field unless producer identity and source trust are enforced. IAM/bus ACLs and consumer business authorization are mandatory. Never trust an unverified `tenantid` field to grant tenant data access.

## 12. Rule matching: risks of overly broad or overly narrow matches

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Filtering only `type=OrderPaid` without source | Same-named events from another source hit target | Type namespaces + source allowlists |
| Wrong nested field path | Zero events match | Test with real sample events |
| Filtering numbers as strings | Threshold mismatches | Verify operator and data type semantics |
| Missing null/missing field policy | Old-version events silently dropped | Schema evolution tests |
| Rule matching every event | Target flooded, bill spikes | Explicit patterns + quotas |
| Overlapping rules | Duplicate target deliveries | Rule inventory and cost ownership |
| Unreviewed rule edits | Production misrouting | Git-based change control/audit |
| Event type renamed with stale rule | Messages stop reaching consumers | Contract tests and dual-rule migration |
| Filtering amount directly from untrusted source | Fraud/permission bypass | Consumer verifies authoritative state |

### 12.1. Test rule matching like code

Build a test suite:

```text
Event 1: OrderPaid VND -> notifications=true, loyalty=true
Event 2: OrderCreated VND -> notifications=false
Event 3: OrderPaid USD -> still notifications? business policy decision
Event 4: Malformed JSON -> reject/quarantine
Event 5: Old schema version -> route according to compatibility policy
Event 6: Untrusted source spoofed tenant -> denied by access/auth layer
```

Store expected match decisions in the repo and test in staging **before** changing production rules. If the Console/API supports pattern testing, use the official tool; otherwise test with scoped test publishers/targets.

## 13. Fan-out: one event, multiple targets

A single `OrderPaid` event can trigger:

```mermaid
flowchart TD
    Bus["EventBridge event bus"] --> R1["Rule: order.paid"]
    R1 --> Notifications["Function Compute\nsend notification"]
    R1 --> Loyalty["Message Queue\nloyalty events"]
    R1 --> Analytics["Analytics ingest path\nsupported integration"]
    Bus --> R2["Rule: high risk"]
    R2 --> Fraud["Risk workflow\nhuman approval when needed"]
```

**Fan-out does not create a shared transaction.** Notification succeeding while analytics fails is a valid transient state; monitor and retry each target independently.

### 13.1. One rule per target or multiple targets per rule?

Subject to EventBridge API limits on targets per rule. Even when multiple targets/rule are allowed, splitting rules by **owner, business policy, failure isolation, and change cadence** eases review. Name clearly:

```text
order-paid-notification
order-paid-loyalty
order-paid-finance-analytics
order-paid-fraud-screening
```

Do not create thousands of rules per tenant when controlled routing logic and quotas work within limits.

### 13.2. New consumers should not require producer edits

With a stable event contract, onboarding `loyalty-service` typically requires only:

1. Approving event access/source and business purpose.
2. Creating a scoped rule and target.
3. Checking event schema compatibility.
4. Testing delivery/retry/idempotency.
5. Configuring alerts, dashboards, and ownership.
6. Setting appropriate budgets/quotas.
7. Updating inventory/lineage.

If the event lacks data loyalty needs, review the event contract or call an enrichment API; **never start broadcasting extra PII system-wide** just for one new subscriber.

## 14. Target integration: designing the path to the destination

Targets may be serverless, messaging, HTTP/API, or other services **where supported by your EventBridge version**. Each target requires its own contract:

| Target type | Used for | Must design |
| --- | --- | --- |
| Function Compute | Short event processing, transforms, downstream calls | Concurrency, timeouts, retries, IAM, idempotency |
| RocketMQ/SMQ/Kafka (supported integration) | Worker queues and buffering | Retention, groups, ordering, lag, DLQs |
| Serverless Workflow / orchestration | Multi-step flows, approvals, timeouts | State, compensations, SLOs |
| HTTP/API endpoint | Delivering events to external services | Auth/signatures, timeouts, retries, rate limits |
| Logging/analytics sink | Auditing, telemetry, processing | PII, schemas, retention, data volume |
| Custom adapter | Specialized system integration | Ops ownership, error handling, isolation |

Never assume every row in the table is a directly supported **direct target** in all Regions; you may need a **Function Compute adapter or intermediate queue**.

### 14.1. Inserting a target adapter when appropriate

Suppose analytics needs data written to OSS in a custom format, and EventBridge lacks that direct connector. Route to Function Compute to validate/transform and write to permitted OSS/queues. However:

- The adapter becomes a service needing HA/retries/observability.
- Bound payload size, timeouts, and cost.
- Grant minimal IAM/roles for the target bucket/prefix.
- Never let a failed OSS PUT still ACK the message as business-complete.

## 15. Content transformation: choosing the right level of change

A rule can reshape an event into the format a target expects where transformation is supported:

```text
CloudEvents:
  type = com.shop.order.paid.v1
  data.orderId = 9001001
  data.totalAmount = 125000.00

Target payload (pseudo):
  taskType = SEND_PAID_NOTIFICATION
  orderReference = 9001001
  template = ORDER_PAID
```

**Benefit:** consumers receive fewer fields and need not parse the entire event envelope.

**Risks:**

- Rule transformations can break contracts if edited without versioning.
- Missing/null fields or number/string mismatches break targets.
- Misconfigured transforms can expose sensitive fields in logs.
- Complex business logic should not live in untested mapping expressions.
- Mappings written for v1 can break when producers shift to v2.
- Never inject passwords or API keys into target templates.

### 15.1. EventBridge transformation vs Function Compute

- Simple field renaming/extraction preserving contracts: consider built-in transformation **if supported**.
- Network calls, business verification, cryptographic validation, RDS lookups, or side-effectful enrichment: use a service/Function Compute with tested code, auth, and clear SLOs.
- Multi-branch business transformations belong in versioned, audited code rather than sprawling hard-to-explain rules.

## 16. Spring Boot producer: transaction boundaries and event publication

Wrong example:

```java
@Transactional
public void payOrder(...) {
    orderRepository.markPaid(...);
    eventBridgePublisher.publish(...);  // NOT part of the same JDBC transaction.
}
```

Spring's `@Transactional` **does not enroll remote EventBridge API calls in the RDS transaction**. If publish succeeds and the DB rolls back, downstreams receive a "ghost" event. If the DB commits and publish times out or crashes, the event is lost.

**Core solution:** **Transactional outbox** records business state and the event envelope in the same RDS transaction, and a relay publishes to EventBridge after commit.

## 17. Transactional outbox with EventBridge

```mermaid
sequenceDiagram
    participant API as Spring Boot Order API
    participant DB as RDS MySQL
    participant Relay as Outbox Publisher
    participant EB as EventBridge
    participant Target as Target Consumer
    API->>DB: BEGIN
    API->>DB: UPDATE orders status = PAID
    API->>DB: INSERT outbox(event_id, payload)
    API->>DB: COMMIT
    DB-->>API: Durable business result
    Relay->>DB: Read/claim NEW event
    Relay->>EB: Publish event with same event_id
    EB-->>Relay: API result/accepted
    Relay->>DB: Mark published after confirmed acceptance
    EB->>Target: Route based on rules
    Target->>Target: Idempotent processing
```

**Atomicity point:** `UPDATE orders` and `INSERT outbox` occur inside **one DB transaction**. EventBridge publishing happens outside that transaction and may duplicate, lag, or fail; the relay must retry and consumers must be idempotent.

### 17.1. Sample MySQL schema

```sql
-- Lab MySQL example compatible with appropriate RDS engine/version.
CREATE TABLE event_outbox (
    event_id CHAR(36) NOT NULL PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    schema_version INT NOT NULL,
    payload JSON NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'NEW',
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at_utc DATETIME(6) NOT NULL,
    created_at_utc DATETIME(6) NOT NULL,
    lease_owner VARCHAR(120) NULL,
    lease_until_utc DATETIME(6) NULL,
    accepted_at_utc DATETIME(6) NULL,
    INDEX idx_outbox_pending (state, next_attempt_at_utc, created_at_utc),
    INDEX idx_outbox_aggregate
      (aggregate_type, aggregate_id, aggregate_version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Do not assume this table works unmodified on PostgreSQL: `JSON`/`DATETIME`/index/timezone syntax differs. Classify payload PII, enforce encryption/retention, and avoid keeping outbox rows in RDS indefinitely.

### 17.2. Outbox invariants

1. Business rows and outbox events share the same DataSource/transaction manager.
2. Event IDs are generated once and never changed on retry.
3. Update outbox state **only after clearly understanding the publish outcome**.
4. The API can keep committing while EventBridge is down, provided disk/backlog are monitored.
5. Never delete `NEW/RETRY/CLAIMED` rows when space runs low; apply backpressure instead.
6. Event schema and business state must align at commit time.
7. If a user requires synchronous completion across downstreams, outbox provides eventual consistency and cannot immediately satisfy that requirement.

## 18. Java/Spring Boot example writing to outbox

Below is the **transactionally testable core**, though `OrderEventEncoder` is a project-implemented interface rather than a complete buildable project.

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;

import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PayOrderService {
    private final NamedParameterJdbcTemplate jdbc;
    private final OrderEventEncoder encoder;

    public PayOrderService(
            NamedParameterJdbcTemplate jdbc, OrderEventEncoder encoder) {
        this.jdbc = jdbc;
        this.encoder = encoder;
    }

    @Transactional
    public String markPaid(
            long orderId, String trustedTenantId, BigDecimal paidAmount) {
        // Business state transitions require dedicated guards/idempotency.
        int changed = jdbc.update("""
            UPDATE orders
               SET status = 'PAID',
                   aggregate_version = aggregate_version + 1,
                   updated_at_utc = UTC_TIMESTAMP(6)
             WHERE id = :id AND tenant_id = :tenant
               AND status = 'PAYMENT_PENDING'
            """, Map.of("id", orderId, "tenant", trustedTenantId));

        if (changed != 1) {
            throw new IllegalStateException(
                "Order missing or invalid transition");
        }

        String eventId = UUID.randomUUID().toString();
        String eventJson = encoder.orderPaid(
                eventId, orderId, trustedTenantId, paidAmount);

        // Simplification example: aggregate_version must be read accurately from
        // the committed transaction; in production query or return version
        // per SQL engine rather than hardcoding 1 for every payment.
        Long version = jdbc.queryForObject("""
            SELECT aggregate_version FROM orders
             WHERE id = :id AND tenant_id = :tenant
            """, Map.of("id", orderId, "tenant", trustedTenantId),
            Long.class);

        jdbc.update("""
            INSERT INTO event_outbox
              (event_id, aggregate_type, aggregate_id, aggregate_version,
               event_type, schema_version, payload, state,
               next_attempt_at_utc, created_at_utc)
            VALUES
              (:eid, 'Order', :aid, :v,
               'com.shop.order.paid.v1', 1, :body, 'NEW',
               UTC_TIMESTAMP(6), UTC_TIMESTAMP(6))
            """, Map.of(
                "eid", eventId,
                "aid", Long.toString(orderId),
                "v", version,
                "body", eventJson));

        return eventId;
    }
}
```

**Assumptions:** `orders` has `aggregate_version`, `tenant_id`, `status`, `updated_at_utc` and the right transaction manager; `OrderEventEncoder` serializes schema-validated JSON. If outbox insertion fails, the transaction rolls back the order update. When callers retry after timeouts, use a **dedicated HTTP/payment idempotency key** rather than relying on a per-call `UUID.randomUUID()` to stop duplicate business transactions.

### 18.1. Never emit events before RDS commits

Calling EventBridge inside an open DB transaction risks:

- Targets processing before DB commit completes.
- DB rolling back after EventBridge already accepted the event.
- Network timeouts holding DB row locks open.
- Retried app requests generating duplicate events.

Therefore use an outbox relay or a supported transactional messaging model with proven failure semantics.

## 19. Relay publisher to EventBridge

Because exact EventBridge SDK endpoints/methods/classes vary across versions, define an adapter:

```java
public interface EventBusPublisher {
    // Adapter uses the Alibaba Cloud EventBridge SDK matching your real version.
    // Return success ONLY when the API contract confirms event accepted.
    PublishResult publish(PublishableEvent event);
}

public record PublishableEvent(
        String eventId,
        String source,
        String type,
        String subject,
        String jsonBody) { }

public record PublishResult(
        boolean accepted,
        String providerRequestId,
        String errorCode) { }
```

The implementation must:

1. Target the approved Region endpoint and bus name.
2. Use the Alibaba Cloud SDK credential chain/temporary credentials and RAM roles where appropriate.
3. Serialize per the exact SDK/OpenAPI format (do not blindly pass raw CloudEvents JSON if the API expects a different object).
4. Enforce batch size, payload bytes, rate, timeout, and retry bounds.
5. Distinguish **accepted events** from **partial failures** if batch APIs return per-entry results.
6. Log provider request ID and event ID for audit/tracing.
7. Reuse the same event ID across retries; consumers maintain inboxes/dedup.
8. Never fail over to another EventBridge Region automatically without approved data residency and DR designs.

### 19.1. At-least-once and the duplicate window

```text
T0: DB event E state=NEW
T1: Relay sends E to EventBridge
T2: EventBridge accepts E
T3: Relay times out before receiving/committing acceptance record
T4: Relay retries same E
T5: Downstream receives duplicates of E
```

The opposite bug—marking `PUBLISHED` before EventBridge ACKs—is worse: if publishing genuinely failed, the event is lost from retries. Enforce the **proper acknowledgement boundary** and accept controlled duplicates.

### 19.2. Claim/lease with multiple relay instances

A relay can claim an outbox batch via a short DB transaction, commit the lease, **and then call EventBridge**. If a worker crashes, the lease expires and another worker resumes. On compatible MySQL/PostgreSQL, `FOR UPDATE SKIP LOCKED` claims rows without blocking peers. Verify engine versions/permissions/isolation and ownership/fencing; never hold DB transactions open across EventBridge network calls.

## 20. Retries, DLQs, and failure handling

**Three distinct retry layers**:

- **Publisher retry:** outbox → EventBridge until EventBridge confirms acceptance.
- **EventBridge/target delivery retry:** event bus/rule → target when target rejects per connector semantics.
- **Consumer/business retry:** inside the target when business side effects/DBs/downstream APIs fail.

Each layer adds calls and cost; never configure infinite retries across all three and trigger a storm.

| Failure | Example | Action |
| --- | --- | --- |
| RDS commit failed | Deadlock/constraint | Roll back business+outbox; retry API via idempotency |
| EventBridge publish timeout | Uncertain ACK | Retry stable event ID; duplicates possible |
| Rule unmatched | Wrong pattern | Test routing/reconcile; don't just retry publisher |
| Target auth denied | Bad RAM/role/signature | Alert, fix scoped permissions |
| Target throttling | Function Compute concurrency/quota | Backoff/jitter, queue buffering |
| Permanent target validation error | Schema mismatch | Quarantine/DLQ if supported, fix contract |
| Consumer DB unavailable | RDS failover | Consumer retry/idempotency |
| DLQ retention expiring | Unhandled poison events | Escalate and archive/reconcile |
| Outbox backlog growing fast | Bus outage or quota | Capacity/backpressure; never delete unsent rows |
| Misconfigured loop | Events route back into bus endlessly | Disable looping rule and investigate |

**EventBridge retry/DLQ capabilities** and HTTP success/error semantics depend on target type and product docs. Never promise EventBridge retries forever or provides automatic DLQs for every target.

## 21. Correctness at targets: idempotent consumers

Even when the event bus sends an event once, a target may reprocess it due to:

- Lost ACK.
- EventBridge delivery retries.
- Function Compute cold start/error/restart.
- Operator replay.
- App receiving the event twice after relay republish.
- Consumer committing to DB before its response to EventBridge times out.

If the target updates RDS, use a **consumer inbox** in the same local transaction.

```sql
CREATE TABLE event_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at_utc DATETIME(6) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

Flow:

```text
BEGIN
  INSERT event_inbox(consumer, event_id) (unique)
  IF duplicate:
     no-op; COMMIT; return success
  ELSE:
     validate business invariants
     UPDATE business state
     COMMIT
return successful delivery acknowledgment
```

### 21.1. ACK must follow business commit

If a target returns success before DB commit, EventBridge stops retrying while the DB effect never happened. If the DB commits and the ACK is lost, EventBridge redelivers and the inbox prevents duplicate effects. **This achieves at-least-once delivery + exactly-once local business effects via unique constraints**, not global system-wide exactly-once.

### 21.2. Event ID alone is not enough for every use case

Two distinct event IDs might request charging the same order due to a buggy producer retry. An event-ID inbox only blocks **redelivery of the same ID**. Payments/inventory also require **business operation IDs**, unique constraints, external provider idempotency, and reconciliation.

## 22. Event ordering: bus routing gives no global guarantee

Events for a single order:

```text
OrderCreated(orderId=9001001, aggregateVersion=1)
OrderPaid(orderId=9001001, aggregateVersion=2)
OrderCancelled(orderId=9001001, aggregateVersion=3)
```

Across multiple producers, rules, targets, or retries, a target can receive version 3 before version 2 depending on transport semantics.

### 22.1. Questions to answer

- Is **per-aggregate ordering** required, or can snapshots be applied by version?
- Are events **deltas** (increment/decrement) or **full current state**?
- Could a late event revert a newer business state?
- Does the target maintain durable `last_version` or an event inbox?
- How will old replays from DLQs be handled?
- If strict ordering is required, should targets route via an ordered queue/topic partitioned by aggregate key?

**Never assume EventBridge guarantees global ordering or FIFO across all targets.** If strict ordering is needed, check RocketMQ ordered message capabilities or implement serial processing/inboxes/version checks.

### 22.2. Optimistic compare-and-set

```sql
-- MySQL skeleton; placeholders bound via JDBC.
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :previous_version;
```

If 0 rows update, distinguish duplicate/stale, missing prerequisite, version gap, or concurrent transaction. Never retry endlessly on missing intermediate versions caused by a misconfigured rule.

## 23. Event loops and routing recursion

A dangerous mistake:

```text
Bus A rule 1 -> Function F
Function F -> Publish same event to Bus A
Bus A rule 1 -> Function F
...
```

Consequences: runaway event volume, ballooning costs, throttling, and self-inflicted DDoS.

### 23.1. Prevention

1. Require derived events to carry a distinct `type/source` or clear causal marker.
2. Restrict rule patterns to exact source/type rather than matching everything.
3. Include **hop count / max propagation depth** in contracts wherever cycles could form.
4. Service adapters must never republish envelopes verbatim without clear justification.
5. Validate topology graphs and run synthetic event tests.
6. Alert on surges in event ingress, target invocations, and retries.
7. Maintain a runbook to **disable the looping rule or target** under proper permissions.
8. When using dead-letter/replay, never replay back into the loop-generating source.

`hopcount` is application-defined; EventBridge does not automatically enforce hop counts without an explicit feature.

## 24. Multi-tenant and bounded-context isolation

One bus can carry events from many tenants, yet:

- `tenantid` in payload is not an authorization mechanism.
- Multi-tenant rules require guardrails against cross-tenant data leakage.
- Consumers must validate tenant/source and domain permissions.
- When payloads carry PII, tenant-level routing does not replace encryption or access control.
- `source` must tie to real trust/credentials/roles, not arbitrary strings written by callers.
- A noisy tenant can exhaust quotas/throughput for other tenants on a shared bus.
- Cross-account publishing requires approval and supported resource-based/RAM authorization.

### 24.1. Partitioning options

| Split strategy | Pros | Trade-offs |
| --- | --- | --- |
| One bus for all tenants | Fewer resources/admin overhead | Larger blast radius, complex permissions/quotas |
| One bus per bounded context | Clear ownership and contracts | Cross-domain rules/permissions needed |
| One bus by classification | Isolates restricted vs public data | Needs accurate pipeline mapping |
| One bus per environment | Reduces test→prod risk | More resources and IaC to manage |
| One bus per major tenant | Stronger isolation if platform supports | Higher bus/rule counts, quotas, and costs |

Choose based on tenant count, sensitivity, Region, quotas, ownership, and IAM model—not just microservice count.

## 25. API Gateway, Function Compute, and Serverless Workflow

EventBridge excels at **routing events**; other services handle specialized roles:

- **API Gateway:** secures/serves HTTP APIs; if an HTTP endpoint emits events, enforce auth, validation, rate limits, and idempotency.
- **Function Compute:** short event handlers/transforms/downstream calls; enforce timeouts, concurrency, retries, and billing guardrails.
- **Serverless Workflow / orchestration:** stateful multi-step workflows with errors/compensations where appropriate.
- **SAE/ACK/ECS Spring Boot services:** business logic, DB transactions, status endpoints, long-lived consumers.
- **RocketMQ/SMQ:** buffering and consumer-group processing per semantics.

### 25.1. Concrete case

`InvoiceRequested` event after RDS commit:

```mermaid
flowchart LR
    Order["Order service"] --> EB["EventBridge bus"]
    EB --> Rule["InvoiceRequested rule"]
    Rule --> FC["Function Compute\nvalidate/enqueue"]
    FC --> WF["Workflow\ncreate PDF, store OSS, notify"]
    WF --> OSS["OSS invoice object"]
    WF --> API["Invoice status service"]
```

This diagram is an **architectural option where connectors support it**, not a claim of direct EventBridge → every service. When Function Compute generates invoices as a critical side effect, enforce idempotent `invoice_id` and durable state so EventBridge retries never issue duplicate valid invoices.

## 26. Schema validation at the EventBridge boundary

Best practices:

1. Producers encode JSON matching a versioned schema.
2. Validate required fields, types, sizes, and business constraints prior to publish.
3. Bus rules filter only contract-defined fields.
4. Target adapters re-validate envelope/schema before processing.
5. Consumers handle unknown fields, missing optional fields, and unsupported schema versions by policy.
6. Never log raw payloads containing PII.
7. On invalid schemas, log a reason code and route to quarantine/DLQ if supported.
8. Never silently drop critical events for bad data without a reconciliation path.

### 26.1. Decimal and currency fields

Never use `double`/`float` for money in events. Use decimal strings or minor units paired with explicit currency/scale contracts. Example:

```json
{
  "totalAmount": "125000.00",
  "currency": "VND"
}
```

Consumers must know what units `125000.00` uses, whether taxes/refunds are included, and what rounding applies. Valid JSON field types alone **do not** guarantee business correctness.

## 27. Choosing granularity: events too small or too large?

| Design | Example | Risk |
| --- | --- | --- |
| Too small | `OrderAmountFieldChanged` per column | Event flood, weak consumer semantics |
| Just right | `OrderPaid`, `InventoryReserved` | Expresses clear business state transitions |
| Too large | `EntireOrderGraphUpdated` containing all records/PII | Payload size, privacy, and coupling issues |
| Batch event | `DailyOrdersReady` with manifest reference | Batch latency; needs external storage |
| Reference event | `InvoiceObjectCreated` with OSS object reference | Consumers need scoped read permissions for exact object/version |

### 27.1. Event-carried state vs event notification

- **Event-carried state transfer:** embeds enough fields for consumers to update projections without calling back to the source.
- **Notification event:** carries only ID/type/version, prompting consumers to fetch fresh data if needed.

Event-carried state lowers runtime coupling yet increases payload coupling, PII exposure, and size; notification events minimize broadcast data yet can trigger GET storms against the source or read mutated state. Decide based on SLA, permissions, consistency model, and subscriber count.

## 28. Event bus topology: hub-and-spoke vs domain buses

Two approaches:

```mermaid
flowchart TB
    subgraph Hub["Shared central bus"]
      Central["central-events"]
    end
    S1["order service"] --> Central
    S2["payment service"] --> Central
    Central --> T1["analytics"]
    Central --> T2["notifications"]
    Central --> T3["loyalty"]
```

```mermaid
flowchart LR
    O["order-service"] --> B1["commerce bus"]
    P["payment-service"] --> B1
    B1 --> X["Approved bridge/adapter\ncross-domain"]
    X --> B2["analytics bus"]
    B2 --> A["analytics consumers"]
```

A **central bus** is simpler initially, yet widens blast radius and muddles governance/cost ownership. **Domain buses** separate ownership and data classification, while cross-domain bridging adds complexity, potential duplicate deliveries, and IAM links. Avoid unintentional cross-bus routing loops.

### 28.1. What do cross-bus bridges guarantee?

To forward events from bus A to bus B, do not assume direct bus-to-bus targets are universally supported. You may use an adapter/Function Compute or a supported connector. Every hop adds a failure/ACK boundary, latency, and cost; preserve stable event IDs, correlation IDs, and idempotency.

### 28.2. Data residency and Regions

Never route PII across Regions purely for analytics convenience. Verify data governance policies, cross-Region connector availability, network egress fees, and encryption. EventBridge in Region A is independent from Region B in sources, permissions, targets, and durability; never assume automatic replication.
## 29. Procedure for deploying a custom event bus

Actual deployment must follow **Alibaba Cloud EventBridge Console/OpenAPI/SDK for your exact Region and edition**; the steps below are a checklist, not fixed UI button names.

1. **Preflight:** select account, Region, environment, owner, classification, and budget.
2. **Verify capabilities:** confirm custom buses, custom sources, rule types, target connectors, and retries/DLQs are supported.
3. **Create bus:** name clearly distinguishing domain/prod/staging; add description and tags if supported.
4. **Register source:** attach authorized publisher identity/source and bus scope per product capabilities.
5. **Grant permissions:** RAM roles/policies allowing publishers to emit only to their bus, and target roles scoped strictly to the target.
6. **Create rules:** define explicit `source` + `type` patterns and safe filters.
7. **Bind targets:** Function Compute/message queue/HTTP or supported connectors; verify endpoints, roles, timeouts, and transforms.
8. **Configure failure handling:** retries, dead-letter handling/fallbacks, and retention where available.
9. **Enable observability:** metrics, delivery logs/traces, change auditing, and alerts.
10. **Test synthetic events:** cover match, non-match, duplicate, unavailable target, and permission denied.
11. **Verify downstream:** consumer idempotency, business outcomes, logs/tracing, and latency.
12. **Version configs:** store source, rule, target, IAM, event schema, and owner with change tickets.
13. **Cut over:** migrate producer traffic gradually as app readiness permits; avoid flipping all rules/targets at once.
14. **Clean up:** remove test resources and ensure no billable endpoints/compute/logs linger unintentionally.

### 29.1. Do not use wildcard roles just to make labs pass

If binding a Function Compute target returns `AccessDenied`, check the service role/trust policy, Region, resource scope, policy actions, source bus/rule, and function alias; never attach `*` across the account or open public endpoints as a shortcut.

### 29.2. Resource creation differs from business validation

Seeing a bus/rule/target marked "enabled" only proves control-plane configuration succeeded. Run **end-to-end tests** from authorized producer → rule match → target invocation → committed business effect; capture event ID, request ID, target status, and retry behavior.

## 30. Infrastructure as Code and rule change management

Event buses, rules, IAM, and targets can be managed via **Terraform/Alibaba Cloud Resource Orchestration Service (ROS)** or other organization-approved IaC tools. Do not assume every EventBridge setting exists in every provider version.

### 30.1. Internal manifest template

```yaml
# INTENDED ARCHITECTURE, NOT A VALID TERRAFORM/ROS CONFIG.
environment: staging
region: <approved-region>
bus:
  name: commerce-business-staging
  owner: commerce-platform
  classification: internal
sources:
  - /commerce/order-service
rules:
  - name: order-paid-notifications
    event_type: com.shop.order.paid.v1
    allowed_sources:
      - /commerce/order-service
    target:
      kind: function-compute
      identity: <approved-invoke-role>
      function: order-notifier-staging
    retry_policy: <supported-staging-policy>
    dead_letter: <supported-dlq-destination>
operations:
  alert_on_delivery_failures: true
  audit_changes: true
  budget_owner: commerce-platform
```

This is a **governance design**; never copy it straight to Alibaba Cloud APIs. When implementing, use the provider schema, validate in staging, and inspect IAM/target diffs prior to apply.

### 30.2. Rule peer-review checklist

- Who requested it and for what business requirement?
- Which sources/types match? Could it accidentally match every event?
- Does the target identity have overly broad permissions?
- Do field transformations include PII or secrets?
- How does it impact billing volume and quotas?
- Could it form a routing loop back to the bus?
- Are positive and negative test vectors included?
- If the rule breaks, is there a disable/rollback switch and accountable owner?
- Are producer/consumer contracts changing simultaneously?
- Could one failing target stall other targets under product semantics?

A tiny pattern edit can multiply matched events a thousandfold. Treat rules like production code requiring peer review.

## 31. Java/Spring Boot: publisher adapters and SDK compatibility

One way to structure source code:

```text
order-service
  ├── domain
  │   ├── OrderAggregate
  │   └── OrderPaidDomainEvent
  ├── application
  │   └── PayOrderService
  ├── infrastructure
  │   ├── RdsOrderRepository
  │   ├── RdsOutboxRepository
  │   ├── EventBridgePublisherAdapter
  │   └── OutboxRelayScheduler
  └── contracts
      ├── OrderPaidV1
      └── EventEnvelopeV1
```

Here `EventBridgePublisherAdapter` is the sole class aware of the **Alibaba Cloud SDK**, Region, credential chain, endpoint, and request/response shapes. Business code remains independent of SDK-specific classes.

### 31.1. Java envelope DTO (internal model)

```java
import java.time.Instant;
import java.util.Map;

public record IntegrationEvent(
        String specversion,
        String id,
        String source,
        String type,
        String subject,
        Instant time,
        String datacontenttype,
        Map<String, Object> data) {

    public IntegrationEvent {
        if (!"1.0".equals(specversion)) {
            throw new IllegalArgumentException("Unsupported CloudEvents spec");
        }
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing event id");
        }
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Missing event source");
        }
        if (type == null || type.isBlank()) {
            throw new IllegalArgumentException("Missing event type");
        }
    }
}
```

This is a Java DTO illustrating structure, not complete CloudEvents spec validation: `source` follows URI-reference rules, `time` serializes as RFC 3339, and `type`/extension attributes carry formatting constraints. In production, use a tested CloudEvents SDK/validation library if appropriate and avoid serializing arbitrary user-controlled `Map<String,Object>` structures.

### 31.2. Adapter responsibilities

```java
public interface DomainEventPublisher {
    PublishReceipt publish(IntegrationEvent event);
}

public record PublishReceipt(
        boolean accepted,
        String providerRequestId,
        String failureReason) {}
```

The EventBridge implementation must:

- Authenticate via RAM roles/temporary credentials and the SDK credential chain.
- Load bus/Region/endpoints from environment/secret managers, never hardcoded prod values.
- Serialize strictly for `PutEvents` or the product-supported API.
- Bound timeouts, retries/backoff, and handle partial batch acceptance.
- Keep `event.id` stable across retries.
- Emit correlated metrics/logs without leaking payloads.
- Distinguish transient failures from permanent validation/auth/quota errors.
- Never mark outbox rows `PUBLISHED` when `accepted=false` or the outcome is unknown.

**Never rely on an unverified legacy SDK code sample to invent Java classes or methods.** In real projects, pin SDK versions in Maven/Gradle, consult official SDK docs, and write adapter integration tests.

## 32. Relay scheduler: polling, leasing, and backpressure

A simple Spring-scheduled relay:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelayJob {
    private final OutboxClaimService claimService;
    private final OutboxPublishService publisher;

    public OutboxRelayJob(
            OutboxClaimService claimService,
            OutboxPublishService publisher) {
        this.claimService = claimService;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "${outbox.poll-delay-ms:1000}")
    public void poll() {
        var events = claimService.claimEligibleBatch(100);
        for (var event : events) {
            publisher.publishAndRecordOutcome(event);
        }
    }
}
```

`OutboxClaimService`, `OutboxPublishService`, and DTOs are implemented by the application team; this snippet is not standalone-compilable. Ensure `@EnableScheduling`/Spring Boot configuration matches. With multiple replicas, `@Scheduled` runs concurrently across pods: **claim/lease logic must be DB-safe**, never assuming a single pod.

### 32.1. Never hold a DB transaction during network publishing

```text
Transaction 1:
  SELECT ... FOR UPDATE SKIP LOCKED
  Claim batch with lease
  COMMIT

Outside DB transaction:
  Publish event through EventBridge SDK

Transaction 2:
  On accepted response: mark PUBLISHED
  Else: schedule RETRY or BLOCKED
  COMMIT
```

If the relay crashes after EventBridge accepts the event but before Transaction 2 commits, the event will be retried and possibly duplicated. That is expected; consumer inboxes ensure business idempotency.

### 32.2. Preventing retry storms

Cap events/second and concurrent attempts to respect EventBridge API quotas, target capacity, and RDS write IOPS. Use exponential backoff + jitter, tracking oldest pending event age and max backlog. If pending events threaten DB disk space, **throttle business ingress or expand capacity per runbook**—never delete unpublished events.

### 32.3. One relay per bus or per domain?

One publisher adapter can share infrastructure yet preserve isolation across owners/tenants/resource limits. If one domain emits 1,000x more events than another, a shared relay queue can starve critical events. Consider outbox sharding, topic/bus ownership, weighted scheduling, or verified priority queues.

## 33. Content validation and target dedup in Function Compute

With Function Compute as target, handlers should:

1. Verify request context/origin per supported **EventBridge → Function Compute integration security**.
2. Parse envelope/version safely.
3. Validate `source`/`type` and business fields.
4. Begin a target DB transaction if writing side effects.
5. Insert unique `(consumer_name, event_id)` into the inbox inside the same transaction.
6. Apply effects and commit.
7. Return success/ACK only after commit per connector contract.
8. On duplicate, no-op and return success.
9. On permanent schema error, route to a failure/quarantine workflow rather than retrying forever.
10. Log outcomes with event IDs without dumping PII.

### 33.1. Handler logic example (pseudocode)

```java
// PSEUDOCODE: NOT a Function Compute Java handler signature.
void handle(EventEnvelope event) {
    validateSupportedVersionAndSource(event);
    tx.execute(() -> {
        boolean first = inbox.tryInsertUnique(
            "loyalty-consumer", event.id());
        if (!first) return;
        loyalty.applyPointsWithBusinessOperationKey(
            event.data().orderId(), event.data().paymentId());
    });
    // ACK per adapter/connector contract once transaction commits.
}
```

This prevents the same event ID from awarding points twice in the DB transaction; if `loyalty.applyPoints...` calls an external service, also enforce idempotency across that external boundary.

### 33.2. Do not equate HTTP 200 with a committed effect

If an HTTP target receives an event, returns 200 before writing to its DB, and crashes, the bus treats delivery as successful while the data is lost. If it returns 500 after DB commit, the bus retries and creates a duplicate. Use an inbox and send acknowledgements **only after durable commit**, aligned with a verified HTTP/gateway target contract.

## 34. Security: three separate permission paths

EventBridge spans three distinct permission boundaries:

1. **Publisher → EventBridge bus:** who may emit which events.
2. **EventBridge → target:** role/credentials to invoke Function Compute/HTTP/queues/services.
3. **Target → business resources:** which RDS/OSS/queues the function/service may read or write.

```mermaid
flowchart TD
    Producer["Order service identity"] -->|Publish permission| EB["EventBridge bus"]
    EB -->|Invoke role / target auth| F["Function Compute"]
    F -->|Least privilege| DB["RDS / OSS / other API"]
    IAM["RAM policies / resource scope"] -. "Grant only needed access" .-> Producer
    IAM -. "Assume role / grant" .-> EB
    IAM -. "Function identity" .-> F
```

### 34.1. Least-privilege checklist

- App identities never carry `AdministratorAccess` or unrestricted access to all buses.
- Event buses reject events from unauthorized sources.
- Rule/target invoke roles cannot invoke arbitrary functions across the account.
- Functions can read only the specific secrets, OSS prefixes, and DB schemas needed.
- Credentials never appear in event payloads, Git, Docker images, or SLS logs.
- Cross-account publishing/target invocation requires explicit trust and resource permissions.
- Credential rotation has a runbook and auth-failure metrics.
- IAM and event rule edits are audited; operators cannot both alter policies and erase audit trails.
- Test **deny** paths with unauthorized identities, not just positive allow paths.

### 34.2. EventBridge is not a firewall for targets

If a target is a public HTTP endpoint, third parties can send requests directly and bypass bus rules unless the target enforces signatures/tokens, gateway/allowlists, and authorization. Never trust JSON `source` fields or self-declared headers alone. Add anti-replay checks (timestamps/nonces/signatures) as appropriate for the protocol.

## 35. Data privacy and event payload governance

Because events fan out to many consumers, payloads carrying PII create **replicated copies of sensitive data across multiple systems**.

### 35.1. Data minimization

| Field | Include in event? | Reason |
| --- | --- | --- |
| `eventId` | Yes | Dedup/reconciliation |
| `orderId` | Yes if needed | Business correlation |
| `orderVersion` | Usually yes | Ordering/state transitions |
| `tenantId` | Per scope and policy | Multi-tenant routing |
| `totalAmount` | Only for authorized consumers | Business-sensitive |
| Email/phone | Generally restrict | Avoid broadcasting PII bus-wide |
| Card/PAN/CVV | Never | Highly sensitive/PCI controls |
| Access token/secret | Never | Must never propagate |
| OSS private object URL | Prefer object reference | Avoid long-lived public signed URLs |
| `traceId` | Conditionally | Diagnostics, never auth |

### 35.2. Authorized enrichment

Instead of embedding full customer profiles in `OrderPaid`, include `orderId` and let the notification consumer call a dedicated authorized API for needed contact details. This keeps PII off the bus while adding a runtime dependency and potentially reading newer state; use version/as-of semantics or scoped snapshot fields as business rules dictate.

### 35.3. Right to erasure and retention

Deleting an order from RDS does not erase event history in EventBridge, DLQs, target queues, OSS archives, or logs. Organizations need legal retention/deletion policies; financial audit ledgers may mandate fixed retention periods. Never blanket-delete without checking statutory retention obligations.

## 36. Availability, reliability, and durability limits

**Define exact ACK boundaries**:

- Spring Boot API returns 200/201 after RDS commit.
- Outbox row is durably persisted in RDS.
- EventBridge publish API returns accepted.
- EventBridge rule attempts target delivery and succeeds/fails per connector.
- Consumer commits state to its DB.
- Business workflow completes.

An ACK at an earlier stage never proves a later stage succeeded.

### 36.1. Failure matrix

| Failure | Possible state | Mitigation |
| --- | --- | --- |
| API crash before RDS commit | Order uncommitted | HTTP idempotency and retry |
| API crash after RDS commit before EventBridge publish | Order/outbox intact | Relay publishes after restart |
| Relay crash after EventBridge ACK | Duplicate event on retry | Stable event ID, inbox |
| Rule unmatched | Event accepted yet consumer receives nothing | Contract/rule tests, route monitoring |
| Target disabled or permission denied | Delivery fails | Alert, restore role/target, retry/reconcile |
| Function Compute code bug | Retries/DLQ per policy | Fix/deploy + controlled replay |
| Consumer DB commit followed by lost ACK | Duplicate delivery | Local-transaction inbox |
| Target backlog surges | Rising event latency, retention expiry risk | Capacity/queues/backpressure |
| Misconfigured recursive routing | Event storm and cost spike | Disable rule, loop protection |
| Region outage | Bus/target/DB disrupted together | DR + logical-cutoff reconciliation |

### 36.2. Retention is not a business backup

Never treat an EventBridge event bus as an infinite event store. If months-long historical replay is needed, keep **business truth in RDS** and maintain **outbox/archive/event logs with explicit retention** in a suitable store (e.g., OSS or dedicated brokers). Replay tooling must enforce current event contracts and deduplication rather than blindly re-injecting raw JSON.

### 36.3. At-least-once and eventual consistency

Whenever EventBridge or a target can retry, prepare for duplicate deliveries. **Never assume end-to-end exactly-once**, even when EventBridge or downstream brokers advertise specific dedup modes.

## 37. Observability: three measurement layers and event tracing

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant DB as RDS Outbox
    participant EB as EventBridge
    participant T as Target
    participant D as Target DB
    App->>DB: Commit event E at T0
    DB->>EB: Relay publishes E at T1
    EB-->>DB: Acceptance result
    EB->>T: Deliver E at T2
    T->>D: Commit side effect at T3
    Note over App,D: End-to-end SLI: T3 - T0
```

### 37.1. Producer/outbox metrics

| Metric | Meaning |
| --- | --- |
| `outbox_pending_count` | Events waiting to publish |
| `outbox_oldest_age_seconds` | Age of oldest waiting event |
| `outbox_publish_attempts_total` | Publish attempts, including retries |
| `outbox_publish_errors_total` | Errors by category (never raw error strings as labels) |
| `outbox_accepted_total` | Events confirmed accepted by bus |
| `outbox_blocked_count` | Permanently failed events awaiting intervention |
| `outbox_commit_to_accept_seconds` | Latency until EventBridge accepts |
| `outbox_storage_bytes` | RDS storage consumed by outbox |

### 37.2. EventBridge/rule/target signals

Where published by the service:

- Events received/accepted.
- Matched vs unmatched rules.
- Rule invocation count/target attempts.
- Target delivery successes/failures/throttling.
- Retry volume and DLQ/quarantine counts.
- Latency from source/bus to target where available.
- API errors/quota/auth failures.
- Rule configuration changes and audit events.

**These metric names represent signal categories to look for**, not a promise that Alibaba Cloud CloudMonitor/EventBridge exposes those exact names or dimensions. Where missing, emit custom metrics from relays/targets and inspect audit/log/SDK telemetry.

### 37.3. Consumer business metrics

- Inbox duplicate no-op rate.
- Business processing p95/p99 latency.
- RDS transaction errors.
- Payment/inventory reconciliation mismatches.
- Target idempotency violation count.
- Unsupported event schema versions.
- Per-aggregate version gap count.
- Last successfully processed event time/source cutoff.

**A successful target invocation does not confirm the customer workflow succeeded.** Measure business state inside consumer DBs.

## 38. SLOs for event-processing systems

Define SLOs with clear denominators.

Examples:

1. 99.9% of **outbox-committed** business events accepted by EventBridge within 2 minutes.
2. 99% of `OrderPaid` events validly processed/accepted by `loyalty-service` within 60 seconds.
3. Zero `BLOCKED` events left unalerted past 15 minutes.
4. Zero business operations applied twice despite redeliveries.
5. Analytics reporting freshness carries its own contract, distinct from loyalty latency.

**These are illustrative internal SLOs**, not Alibaba Cloud SLAs.

### 38.1. Do not set the denominator at bus arrival

If the outbox relay stalls, EventBridge receives zero events. A dashboard measuring "% target delivery success out of events received by bus" would still read 100% while the business loses all new events. Anchor business delivery SLOs on **RDS-committed outbox events** or another authoritative source log.

### 38.2. Latency breakdown

```text
t0 = RDS business+outbox committed
t1 = EventBridge accepted
t2 = target delivery attempt accepted
t3 = consumer DB effect committed

publish_lag = t1 - t0
route_lag   = t2 - t1
apply_lag   = t3 - t2
end_to_end  = t3 - t0
```

Never sum individual stage p95s to claim an end-to-end p95; compute percentiles across correlated event/transaction IDs using consistent timestamps, accounting for NTP clock skew and delayed source clocks.

## 39. Dashboards for on-call and platform owners

| Area | Widgets | Decision |
| --- | --- | --- |
| EventBridge API | Accepted/error/throttling rates | Are buses/publishers healthy? |
| Routing | Matched rule counts by source/type | Mis-matched or overly broad rules? |
| Delivery | Target success/failure/retries | Which target is degraded? |
| Outbox | Pending/oldest event, blocked count | Are committed events stuck before the bus? |
| Consumer | Processed/error/duplicate/version gaps | Are side effects correct? |
| Business | Order → loyalty/notification lag | How are users impacted? |
| Security | Auth failures, IAM/rule changes | Misconfiguration or abuse? |
| Capacity | Publish QPS, target concurrency, DB IOPS | Need rate limits or scaling? |
| Cost | Event volume, match fan-out, retry ratios, compute | Why did the bill spike? |
| DR | Last restored checkpoint, replay gap | Can we recover from a Region outage? |

### 39.1. Tags and dimensions

Use bounded-cardinality labels: `environment`, `domain`, `bus`, `rule`, `target`, `event_type`, `error_class`. Never put `event_id`, `order_id`, or `email` into time-series metric labels; keep those in access-controlled, retention-bounded logs/audits/traces.

## 40. Logging, tracing, and auditing

Minimum structured log shape:

```json
{
  "timestampUtc": "2026-11-29T03:10:05Z",
  "service": "eventbridge-publisher",
  "environment": "production",
  "eventId": "b352e3d3-e097-45bd-847e-d8e197f5486d",
  "eventType": "com.shop.order.paid.v1",
  "source": "/commerce/order-service",
  "bus": "commerce-business-prod",
  "operation": "publish",
  "outcome": "accepted",
  "attempt": 2,
  "providerRequestId": "redacted-example-request-id",
  "correlationId": "trace-6fe24"
}
```

This is an **application-defined JSON log**, not default EventBridge output. Never log raw payment payloads, AccessKeys, secrets, or PII.

### 40.1. Auditing IAM and rule mutations

Using Alibaba Cloud ActionTrail, DMS, or supported service logs, track changes to:

- Creating/updating/deleting event buses.
- Creating/updating/enabling/disabling rules.
- Adding/removing targets.
- IAM role/policy/grant updates.
- Credential rotation and failed access attempts.
- DLQ/replay/manual redrive operations.
- Region/endpoint or environment changes.

**Do not assume ActionTrail captures every event payload or every target invocation.** Data-plane event logs use separate collection mechanisms with distinct limits and costs.

## 41. Runbook: publisher fails to reach EventBridge

### 41.1. Identification

1. Capture UTC timestamp, bus/Region/instance, producer app version, and RDS/outbox state.
2. Check publish errors: `AccessDenied`, invalid event schema, quota/throttling, network/DNS/TLS, server unavailable.
3. Measure the share of RDS-committed events not yet accepted by the bus.
4. Check pending count, oldest age, and disk usage.
5. Review recent IAM, endpoint, or rule changes.
6. Separate EventBridge API rejection from EventBridge accepting yet rule/target failing delivery.

### 41.2. Stabilization

- Auth error: restore proper role/credentials; never grant root.
- Quota: bounded retry/backoff and evaluate quota/capacity increases.
- Invalid payload: quarantine poison events and preserve audit/reprocessing path.
- Outage: protect RDS against runaway backlog growth; apply business-SLA admission control.
- Never change event IDs on retry or emit new events for altered effects.
- Never bypass review to point outbox publishers at unapproved public HTTP URLs.

### 41.3. Recovery

1. Verify connectivity/permissions using an authorized **test event source**.
2. Throttle retries/traffic to avoid overwhelming recovering systems.
3. Drain backlog at a target-safe rate.
4. Verify rule matches and consumer business effects.
5. Check end-to-end lag and confirm zero missing committed events.
6. Document incident timeline, root cause, cost, and corrective actions.

## 42. Runbook: rule mismatches or missing target invocations

### 42.1. Rule does not match

1. Capture actual event envelope (redacting sensitive payload fields).
2. Compare `type`/`source`/`subject` and fields against the rule pattern.
3. Check schema version, numeric vs string types, missing/null values, and case sensitivity.
4. Confirm the rule is enabled, on the right bus, and in the right Region.
5. Test matching with synthetic positive/negative events.
6. Put any rule edit through peer review with a rollback plan; never switch production patterns to wildcards.

### 42.2. Rule matches yet target does not execute

1. Verify target connector identity/role and endpoint.
2. Inspect function/queue/HTTP target logs, errors, and throttling.
3. Check retry/DLQ/backoff/retention settings per product.
4. Inspect content transformations, payload sizes, and schemas.
5. Disable a misconfigured target if needed to stop loops/overload, keeping an event recovery path if business-critical.
6. Perform controlled replay from outbox/backups with evidence, preventing duplicate side effects.

### 42.3. Event accepted yet seemingly "missing"

Never conclude data vanished merely because target logs look empty. Causes include:

- Intentionally unmatched by rule design.
- Rule disabled or modified after publish.
- Transformation failure.
- Target throttled and queued in retries.
- Target already processed yet logs lagged.
- Consumer inbox deduped as a no-op.
- Retention/TTL expired per service policy.

Trace **route decisions, target execution outcomes, and business DBs** under the exact event ID.

## 43. Runbook: target retries, DLQs, and poison events

1. Identify target, rule, event type/schema version, and failure code.
2. Separate transient errors (timeouts, 429, RDS failovers) from permanent errors (unsupported schemas, bad signatures).
3. Inspect retry count, next retry window, and DLQ/failed delivery destination if supported.
4. Check payload sensitivity before extracting samples for debugging.
5. Develop and test fixes in staging with synthetic payloads matching the schema.
6. Ship target code/permission fixes via change control.
7. Canary-redrive a small batch with deduplication and measure business effects.
8. For aged events, verify last aggregate versions and inbox retention.
9. Never blindly auto-replay an entire DLQ carrying payment/refund side effects.
10. Record restored event counts, dedup no-ops, unresolved items, and remediation.

**DLQs are not infinite storage.** Once retention expires, durable business recovery depends on the source of truth (RDS outbox, event archives).

## 44. Runbook: event storms and routing loops

### 44.1. Symptoms

- EventBridge inbound volume spikes sharply compared to committed business events.
- Rule matches/target invocations grow exponentially.
- Same source/type repeats with identical correlation IDs or growing hop counts.
- Function Compute concurrency and request billing surge rapidly.
- RDS/queues overload despite flat user traffic.
- Recent rule additions or adapters republishing incoming events.

### 44.2. Mitigation

1. Pinpoint the looping bus/rule/target from logs/traces/config graphs.
2. Temporarily **disable the offending rule/target** under approved change/incident authority.
3. Cap producer rates and invocation concurrency; never use root credentials.
4. Audit events not yet delivered and business effects already committed.
5. Fix source/type/hopcount guards and test in staging.
6. Re-enable incrementally with quotas and alerts; avoid flood replays.
7. Assess cost impact, billing anomalies, and security blast radius.
8. Write a postmortem and add loop detection to IaC reviews.

## 45. HA, RPO/RTO, and Disaster Recovery

### 45.1. What must be recovered

- RDS business rows and outbox events.
- EventBridge buses/rules/targets/schema configs.
- RAM roles, trust policies, and secrets.
- Function Compute/SAE/ACK consumer code and runtime configs.
- Target databases/inboxes/dedup state.
- Broker queues/DLQs/retention and archived event payloads if kept.
- Network routes, VPC endpoints, and DNS.
- Dashboards, alerts, and audit retention.

Restoring EventBridge buses without RDS/outbox leaves no proof of committed events. Restoring RDS while rules/targets point to the wrong environment risks cross-contaminating production and staging.

### 45.2. Cross-Region consistency

Suppose Region A committed an order and EventBridge accepted the event, while DR Region B holds an older RDS snapshot. After failover, Region B's target may receive an event for an order absent from RDS B, or RDS B may hold orders never emitted to EventBridge B. Logical cutoffs, event IDs, outbox reconciliation, and idempotent replay are mandatory.

**Multi-zone availability does not equal cross-Region zero data loss.** Never promise RPO=0 without explicit replication/durability architecture and failure-mode testing.

### 45.3. DR drill

1. Clone synthetic RDS/outbox state in an authorized DR Region/staging lab.
2. Provision buses/rules/targets from reviewed IaC.
3. Restore matching credentials/trust policies/KMS keys.
4. Publish from the chosen checkpoint while keeping event IDs stable.
5. Verify consumer inbox deduplication.
6. Reconcile business state and event counts against source manifests.
7. Measure recovery time and data gaps.
8. Clean up lab resources and log actual costs.

## 46. Cost: a single event can generate multiple billable charges

Example with 1,000 `OrderPaid` events:

```text
1,000 source events accepted
 × 3 matching rules/targets
 = 3,000 potential target delivery operations

If 10% of deliveries are retried once:
  3,000 + 300 retry deliveries
  = 3,300 target attempts

Add:
  RDS outbox writes and polling
  Function Compute invocations/duration
  HTTP calls / queue messages
  SLS/ARMS logs and traces
  OSS archive bytes/requests
  cross-Zone/Region network if applicable
```

This is a **volume model**, not an EventBridge invoice: exact billable events, matching rules, target invocations, retries, region/edition pricing, and free tiers come from current price sheets. EventBridge and Function Compute bill under separate models.

### 46.1. Cost estimate template

```text
Total event-driven platform cost ≈
  EventBridge event ingestion/routing charges (if billed)
+ EventBridge delivery/target charges (if billed)
+ Function Compute execution and requests
+ MQ/SMQ storage/message charges
+ RDS outbox/inbox storage + read/write IO
+ networking (where billable)
+ SLS/CloudMonitor/ARMS metrics and logs
+ archive/backup/DR resources
+ incident and operational overhead
```

### 46.2. Causes of bill shock

- A new rule matches **every** event.
- One event fans out to 20 unnecessary targets.
- Broken content transformation causes mass delivery retries.
- Recursive routing loops.
- Unthrottled DLQ replays.
- Function Compute target timeouts/retries inflating billed duration.
- SLS logs capturing full payloads with long retention.
- Unbudgeted cross-region fan-out.
- Creating too many per-tenant buses exceeding management quotas/costs.

### 46.3. Guardrails

- Assign budget owners, quotas/rate limits, and alarms on event volumes and target errors.
- Use low-cardinality labels to allocate costs by domain/owner.
- Enforce target concurrency caps, bulkheads, and circuit breakers.
- Cap retries and require approval for backfills/replays.
- Keep event schemas lean with payload caps; never embed huge objects directly.
- Maintain runbooks to kill looping rules immediately.
- Check pricing and quotas of **all downstream services**, not just EventBridge.

## 47. Capacity sizing: fan-out and downstream bottlenecks

Suppose:

```text
OrderPaid ingress:         500 events/second
Matching targets:         3 per event
Target invocations:       ~1,500 per second
Notification capacity:    700 per second
Loyalty capacity:         300 per second
Analytics capacity:       2,000 per second
```

At this rate, **loyalty** falls behind (`300 < 500`) if every event needs an effect; backlogs/retries/throttling accumulate per integration. Even when EventBridge routes 500 events/s smoothly, loyalty's business SLO still breaks.

### 47.1. Where to scale capacity?

- Slow publisher/outbox: scale relays or tune DB indexes/polling; check EventBridge quotas.
- Throttled rule/target: check connector limits, target concurrency, and retry policies.
- Saturated consumer DB: optimize transactions, indexes, sharding, or admission control.
- Function Compute cold-start latency: evaluate runtime/instance/concurrency options per product support.
- Hot ordered aggregates: adding replicas may not boost throughput if processing must serialize by key.
- Large payloads: use scoped/TTL-bounded OSS object references with integrity checks instead of multi-MB event bodies.

### 47.2. Isolate bulkheads per target

Slow analytics should never stall notifications or inventory if routing/integrations support isolation. Separate consumer groups, queues, targets, and resource quotas rather than cramming every business action into one shared monolithic function where a single bug breaks the entire fan-out.

## 48. Lab 1 — Create a custom event bus and OrderPaid filter rule

**Scope:** staging/lab only, using an Alibaba Cloud account authorized for EventBridge and permitted targets. Never use production buses, real customer data, or shared credentials in code.

### 48.1. Scenario

1. Choose a Region/edition supporting custom buses, custom sources, and targets.
2. Create bus `commerce-business-lab` and source `/commerce/order-service-lab` per product naming rules.
3. Create a lab Function Compute handler or approved mock logging target.
4. Create a rule matching only `com.shop.order.paid.v1` from the lab source.
5. Send synthetic `OrderCreated` and `OrderPaid` events.
6. Verify only matching events reach the target.
7. Test IAM: an identity lacking publish permission must be rejected.
8. Record event IDs, source/type, bus/rule/target, timestamps, and delivery results.
9. Run a negative test with an invalid source.
10. Clean up test rules, targets, buses, Function Compute resources, and logs per policy.

### 48.2. Sample payload

```json
{
  "specversion": "1.0",
  "id": "d3ed818c-3572-4404-bba8-2e27c599e97f",
  "source": "/commerce/order-service-lab",
  "type": "com.shop.order.paid.v1",
  "subject": "orders/test-001",
  "time": "2026-11-29T03:15:00Z",
  "datacontenttype": "application/json",
  "data": {
    "orderId": "test-001",
    "totalAmount": "100000.00",
    "currency": "VND"
  }
}
```

This is a CloudEvents JSON sample. To publish to EventBridge, **convert into the official request format/SDK** using your registered source. Never send this raw JSON to an arbitrary URL assuming EventBridge accepts it directly.

### 48.3. Evidence to submit

- Diagram of bus/source/rule/target.
- Verified pattern from your EventBridge edition.
- Matching and non-matching sample events.
- Delivery logs/metrics clearly showing source and target.
- Positive and negative IAM authorization tests.
- Confirmation of zero billable lab resources remaining after cleanup.

## 49. Lab 2 — Fan-out to two independent targets

**Objective:** verify one event can trigger two functions while one target failing does not automatically roll back the business transaction.

1. Reuse your lab bus or create an authorized lab bus.
2. Configure rules/targets per EventBridge capability: target A logs/order notifications, target B aggregates metrics.
3. Send a synthetic `OrderPaid` event with a stable event ID.
4. Verify both A and B receive the expected contract.
5. Simulate temporary unavailability on target A in the lab.
6. Observe EventBridge delivery/retries per policy while target B still succeeds under isolated routing.
7. Restore A and verify duplicate delivery/inbox handling.
8. Add an optional field to the schema and confirm rule B still matches.
9. Measure target invocations/attempts and calculate fan-out volume.
10. Clean up test resources.

**If your EventBridge edition allows only one target per rule**, create two separate rules matching actual capabilities rather than assuming multi-target arrays are always supported.

## 50. Lab 3 — Transactional outbox with RDS and Spring Boot

**Objective:** demonstrate atomic persistence of DB commits and event intent, even while EventBridge is unavailable.

### 50.1. Setup

- Lab RDS MySQL with `orders` and `event_outbox` schemas.
- Spring Boot sharing one DataSource/transaction manager.
- A mock `DomainEventPublisher` or EventBridge lab adapter.
- Synthetic events free of PII.

### 50.2. Test cases

| Case | Expected |
| --- | --- |
| Business row commit + outbox insert | Both persist |
| Outbox insert fails | Business row rolls back |
| App crashes after DB commit | Outbox `NEW` row remains |
| EventBridge unavailable | API may still commit per policy; outbox backlog grows |
| EventBridge accepted then relay crashes | Retries stable ID; duplicate possible |
| Relay marks published before acceptance | Disallowed |
| Target consumer receives duplicate | Local-transaction inbox no-ops |
| DDL/schema mismatch in payload | `BLOCKED` + alert/reconciliation |
| Outbox disk nearly full | Backpressure/capacity plan; never delete unpublished events |

### 50.3. Verification SQL

```sql
SELECT state, COUNT(*) AS event_count
FROM event_outbox
GROUP BY state;

SELECT event_id, event_type, attempts, created_at_utc
FROM event_outbox
WHERE state IN ('NEW', 'RETRY')
ORDER BY created_at_utc
LIMIT 100;
```

`RETRY` rows require the scheduler query to actually pick them up by `next_attempt_at_utc`. Never write code transitioning rows to `state='RETRY'` while the relay polls only `state='NEW'`, stranding events until retention expires.

## 51. Lab 4 — Retries/DLQs and target idempotency

**Lab environment uses test data only.**

1. Create a synthetic `InvoiceRequested` event with a stable `eventId`.
2. Function Compute/consumer reads the event and writes `event_inbox` + business row in one RDS transaction.
3. Deliver the same event twice; verify the business effect commits only once.
4. Simulate consumer crash after DB commit before ACK; bus/adapter retries.
5. Verify duplicate no-op and success response.
6. Send a malformed schema/unsupported version payload; log error codes.
7. If the target integration supports DLQs, test routing failed events to the dead-letter path per policy.
8. Fix the adapter and replay the event idempotently.
9. Confirm inbox retention covers the replay horizon.
10. Verify zero duplicate invoices/orders despite redelivery.

### 51.1. Observations to record

```text
event_id             d3ed...e97f
delivery_attempts    >= 2
inbox_rows           1
invoice_rows         1
business_effect      once
final_status         accepted/processed
```

Do not treat a log line saying "duplicate skipped" as sufficient proof; verify DB row counts and unique constraints after integration tests.

## 52. Lab 5 — Observing SLOs and calculating assumed costs

### 52.1. Synthetic dataset

```text
Committed outbox events:          10,000
EventBridge accepted within 2m:    9,970
Consumer processed within 1m:      9,900
Average matching targets:          3
Retry rate per target attempt:      8% (simplified)
```

Tasks:

1. Compute publish SLI = 9,970/10,000 = **99.7%**.
2. Compute consumer SLI = 9,900/10,000 = **99%**, assuming every event requires this consumer on the same cutoff.
3. With 3 targets on average, baseline deliveries ≈ **30,000**.
4. If 8% of baseline target attempts retry once, **2,400 extra attempts**, totaling **32,400**.
5. If a recursive rule amplifies 10x, recalculate volume and identify the bill-shock risk.
6. Design dashboards showing outbox lag, match rates, retries, target errors, and business processing latency.
7. Propose an alert firing before outbox oldest age exceeds 2 minutes.
8. Write a capacity/backpressure plan when one target handles only 70% of inbound events.
9. Contrast these assumed figures against real Alibaba Cloud pricing.
10. Determine which SLOs pass/fail against thresholds approved by the business owner.

### 52.2. Never rely on accepted counts alone

If 30 outbox-committed events never reached the bus, EventBridge dashboards won't show those 30 missing events. Always anchor denominators on the RDS/outbox source rather than bus-accepted logs alone.

## 53. Lab 6 — Cross-service workflows and event-loop protection

Sample workflow:

```text
OrderPaid -> EventBridge
  -> Invoice Function -> InvoiceGenerated
  -> Loyalty Function -> LoyaltyPointsAwarded
  -> Analytics Function -> DailyMetricsUpdated
```

Exercise:

1. Define distinct event types and sources for every step.
2. Design rules matching exact sources/types to prevent self-triggering.
3. Draw the topology graph and identify potential cycle points.
4. Add app-enforced hop counts and causation IDs.
5. Simulate a Function accidentally re-emitting `OrderPaid`.
6. Use quotas/rate limits and rule disabling to break the loop in the lab.
7. Test duplicates and out-of-order arrivals for the same aggregate.
8. Design compensation when invoicing succeeds while loyalty fails.
9. Measure time-to-recover and retry costs.
10. Write a runbook and clean up resources.

For flows requiring persistent workflow state, long timeouts, or human approvals, consider a true orchestrator instead of encoding everything in event rules.

## 54. Event bus system acceptance matrix

| Item | Evidence |
| --- | --- |
| Architecture | Clear owners and scopes for sources/buses/rules/targets |
| Contract | CloudEvents/envelope + schema versions + business semantics |
| Publisher correctness | Atomic RDS+outbox commit if using outbox |
| Routing | Positive/negative tests for types/sources/fields |
| Fan-out | Targets receive events independently as designed |
| IAM | Least-privilege publisher/target roles, negative access tests |
| Idempotency | Stable IDs + target inbox + business keys |
| Ordering | Aggregate ordering policy and out-of-order tests |
| Retry/DLQ | Transient/permanent handling and controlled replay |
| Availability | Monitored outbox backlog/oldest age |
| Business SLO | Denominator from committed events; measures consumer effects |
| Schema evolution | Producer/consumer/rule compatibility tests |
| Security | Zero secrets/PII leaks, source trust, and auth |
| Multi-tenant | Zero cross-tenant event leakage |
| Observability | Correlation IDs, provider request IDs, logs/traces |
| Cost | Estimates covering fan-out, retries, compute, networking, logs, archives |
| DR | Restore bus/IAM/RDS/outbox/target inboxes; replay/reconcile |
| Change control | Reviewed rule/target/IAM diffs with rollback |
| Cleanup | Lab resources properly torn down post-testing |

## 55. Production checklist

- [ ] Verified actual Alibaba Cloud EventBridge edition/Region and capabilities.
- [ ] Separated event buses, event streams, message queues, and workflow engines.
- [ ] Every bus has an owner, environment, classification, and budget.
- [ ] Custom source/publisher identities have tightly scoped permissions.
- [ ] Default/system bus is not misused as a custom business bus without matching capability.
- [ ] Buses/rules/targets/IAM are versioned and reviewed via IaC or change control.
- [ ] Rules filter explicit sources/types with positive/negative tests.
- [ ] Never use match-all `all events` patterns unnecessarily.
- [ ] Content transformations pass schema/version tests and PII reviews.
- [ ] Loop/recursive-routing guards are in place.
- [ ] Event IDs stay stable across retries.
- [ ] Contracts specify event type, source, subject, `occurred_at_utc`, schema version, minimal payload.
- [ ] Compatibility/deprecation policies cover schemas and historical replays.
- [ ] RDS write/event publish dual-write gap resolved or risk explicitly accepted.
- [ ] If using outbox: business state and event row commit in the same local DB transaction.
- [ ] Relays mark published only after confirmed API acceptance.
- [ ] Relays handle partial batch failures, ambiguous timeouts, retries, and lease expiry.
- [ ] Target consumers implement inboxes or side-effect idempotency.
- [ ] Payments/inventory enforce business operation keys and reconciliation beyond event IDs.
- [ ] No assumption of global event ordering/FIFO.
- [ ] Out-of-order arrivals and version gaps have explicit handling policies.
- [ ] Targets ACK only after durable commit per connector contract.
- [ ] Verified retry/DLQ/retention behavior for actual target types and editions.
- [ ] Quarantine and manual replay workflows exist for poison events.
- [ ] HTTP targets enforce authentication/signatures and authorization.
- [ ] RAM publisher, invoke role, and target runtime roles are separated with least privilege.
- [ ] VPC/private connectivity/TLS/KMS evaluated against supported options.
- [ ] No secrets, card details, or unnecessary PII emitted.
- [ ] Consumers verify tenant boundaries rather than trusting raw tenant fields.
- [ ] EventBridge accepted events reconciled against RDS committed outbox counts.
- [ ] Metrics track matched/unmatched, target failures, retries, oldest age, SLOs, and cost.
- [ ] Metrics avoid high-cardinality event IDs or emails as labels.
- [ ] Alerts cover auth/quotas/loops/DLQs/broker outages/backlogs.
- [ ] Backup/DR runbooks cover buses/rules/targets/credentials/consumer state.
- [ ] Business RPO/RTO never inferred blindly from provider default HA.
- [ ] Cost models include fan-out and downstreams, not just source event counts.
- [ ] Guardrails block event storms and unbounded replays.
- [ ] Tested staging end-to-end: source→rule→target→durable business effect.
- [ ] Tested producer crashes, relay crashes, target retries, and idempotent no-ops.
- [ ] Tested misconfigured rules, schema mismatches, and target permission denials.
- [ ] On-call owners, change tickets, and postmortem processes established.
- [ ] Unused lab resources cleaned up.

## 56. Review questions

1. How does an event bus resolve coupling between microservices?
2. How does an event differ from a command and a request/response?
3. Why shouldn't `OrderPaid` be emitted before payment commits?
4. What are the distinct roles of EventBridge, RocketMQ, Function Compute, Serverless Workflow, and RDS?
5. Do event buses and event streams share identical retention and offset semantics?
6. Why shouldn't one custom bus aggregate PII across every team?
7. Which context attributes does CloudEvents require?
8. How does `id` differ from `subject` and `correlationid`?
9. Does `time` represent business occurrence time or delivery time?
10. Why use UTC and `ZoneId`?
11. What ownership, schema version, and semantics must an event contract define?
12. How can event schema evolution silently break rule matching?
13. How do rule patterns differ from business authorization?
14. When can a numeric filter fail to match?
15. Does fan-out turn multiple targets into a single distributed transaction?
16. Why doesn't an HTTP 200 from a target prove a side effect committed?
17. When choose built-in content transformation over a Function Compute adapter?
18. Why doesn't `@Transactional` wrap EventBridge API calls?
19. At which boundary does an outbox guarantee atomicity?
20. What happens if the relay crashes right after EventBridge accepts an event?
21. Why must event IDs stay stable across retries?
22. Which transaction must enclose a consumer inbox write?
23. Is an event-ID inbox alone enough to protect external payment APIs?
24. Why doesn't an event bus guarantee global ordering by default?
25. What does an aggregate version solve, and what doesn't it solve?
26. What are the symptoms and cost impacts of an event routing loop?
27. Why isn't `tenantid` inside an event proof of authorization?
28. Which RAM permissions apply along the publisher, bus, and target paths?
29. How can an HTTP target be invoked bypassing EventBridge?
30. When should an OSS object reference replace embedding the full object?
31. Why can event bus metrics look healthy when a stalled outbox relay stops sending new events?
32. How do delivery ACKs differ from business processing success?
33. How do you compute business SLOs when 30 events never reached the bus?
34. How do Function Compute quotas/throttling impact fan-out?
35. Why must DLQ replays of payment events require operator approval?
36. How should outbox, inbox, and target queue retentions relate?
37. After a Region outage where the bus is rebuilt against an older RDS snapshot, what is needed?
38. Why can costs multiply past 3x with three targets and high retry rates?
39. When should buses be split by domain vs shared?
40. What criteria prove an EventBridge architecture is production-ready?

## 57. Capstone project: event bus for an e-commerce platform

**Context:** `order-service` (Spring Boot on SAE/ACK/ECS) writes to RDS MySQL. Once an order is PAID, it must trigger notifications, loyalty, invoicing, and analytics. The system uses an Alibaba Cloud EventBridge custom event bus, Function Compute, and message queues/Serverless Workflow **where supported by edition/Region**. Analytics data ultimately lands in OSS, integrating the module's data governance layers.

### 57.1. Required deliverables

1. Diagram source → outbox → relay → bus → rules/targets.
2. Justify choosing EventBridge over direct synchronous API calls.
3. Compare the bus against RocketMQ/SMQ and a workflow coordinator.
4. Define the CloudEvents `OrderPaid` JSON and schema version.
5. Write a contract covering owner, source, business semantics, and PII classification.
6. Propose bus naming by environment/domain and account.
7. Author rules matching paid orders from valid sources only.
8. Design fan-out to notifications, loyalty, and analytics; verify supported targets.
9. Implement Spring Boot RDS transaction + outbox with stable event IDs.
10. Outline a publisher adapter using official SDKs with retries/partial failure handling.
11. Design target consumer inboxes and external payment idempotency.
12. Describe how to prevent stale order versions from overwriting newer states.
13. Design safe v1 → v2 event schema evolution.
14. Write an IAM matrix for producers, EventBridge invoke roles, and targets.
15. Design HTTP callback auth if using external endpoints.
16. Define logging/trace fields and end-to-end SLO dashboards.
17. Estimate event volumes, fan-out attempts, retries, Function Compute duration, and RDS costs.
18. Simulate a misconfigured looping rule and document remediation.
19. Write a retry/DLQ/replay runbook guaranteeing loyalty points are never deducted/awarded twice.
20. Design DR/reconciliation when both the EventBridge Region and RDS suffer faults.
21. Include staging integration tests for positive/negative/race/crash cases.
22. Deliver a production checklist and change-approval evidence.

### 57.2. Evaluation rubric

| Competency | Passing standard |
| --- | --- |
| Decoupling | Producer hardcodes no downstream endpoint lists |
| Contract | Explicit envelope/schema version and accurate business semantics |
| Reliability | Zero lost event intents after RDS commits despite crashes |
| Routing | Rules match accurately without misrouting types/sources |
| Idempotency | Duplicate deliveries yield zero duplicate business effects |
| Security | Scoped RAM/target credentials; zero PII leaks |
| Observability | End-to-end SLIs measured from RDS commit to consumer DB |
| Cost | Includes fan-out, retries, and downstream compute estimates |
| Operations | Runbooks/alerts, owners, and DR recovery plans present |
| Verification | Includes failure/rollback tests and readback of metadata/resource states |

**Key proof:** if a producer crashes after RDS commit before calling EventBridge, the outbox row persists and the relay recovers it. If the relay crashes after acceptance, duplicates may occur; consumer inboxes and business keys prevent duplicate effects.

## 58. Official documentation to cross-check

Before deploying on Alibaba Cloud, consult official documentation for your **product, edition, Region, API/SDK version, and pricing model**:

- **Alibaba Cloud EventBridge — Overview / Event Buses:** event bus models, custom/default buses, event sources, supported features, and quotas.
- **Alibaba Cloud EventBridge — Event Rules / Event Patterns:** matching syntax, supported operators, filtering semantics, rule/target caps, and examples.
- **Alibaba Cloud EventBridge — Event Targets / Content Transformation:** supported target connectors, invoke permissions, payload mappings, retries, dead-letter/failure handling, and quotas.
- **Alibaba Cloud EventBridge — Event Streams:** differences between event streams and event buses, connector versions, and delivery semantics.
- **Alibaba Cloud EventBridge — OpenAPI / SDK:** creating buses/sources/rules/targets, publishing events, request/response formats, partial errors, and auth.
- **Alibaba Cloud EventBridge — Monitoring / Tracing / Billing:** metrics, quotas, logs, auditing, usage units, and regional pricing.
- **Alibaba Cloud Function Compute / Serverless Workflow / API Gateway:** invocation/auth/concurrency/retries/timeouts/billing and workflow orchestration semantics.
- **Alibaba Cloud Cloud Message Queue for Apache RocketMQ / SMQ / Kafka:** delivery/ordering/consumer groups, retries/DLQs, retention, and endpoint constraints.
- **Alibaba Cloud ApsaraDB RDS for MySQL/PostgreSQL:** transactions, outbox schemas, read replica lag, backups/PITR, and locking.
- **Alibaba Cloud RAM/VPC/KMS/ActionTrail/CloudMonitor/SLS/ARMS:** least privilege, encryption, auditing, metrics, alerts, and tracing.
- **CloudEvents Specification 1.0:** required context attributes, JSON event format, extensions, and semantic rules.
- **Spring Framework / Spring Boot / JDBC:** `@Transactional` boundaries, proxy behavior, DataSource/transaction managers, scheduling, and idempotent DB effects.
- **Microservices patterns — Transactional Outbox / Idempotent Consumer / Saga:** consistency, duplicate deliveries, replay, and compensating actions.

**Final principle:** **EventBridge routes events by source, type, rules, and targets—it does not automatically make RDS and downstream changes transactional, guarantee exactly-once delivery, preserve global order, or retain events forever.** Start with clear event contracts, bus ownership, and permissions; use outboxes to safeguard post-commit events, idempotent consumers for duplicate deliveries, end-to-end observability from source to business effect, failure-window tests, and strict fan-out/retry cost controls before going live in production.
