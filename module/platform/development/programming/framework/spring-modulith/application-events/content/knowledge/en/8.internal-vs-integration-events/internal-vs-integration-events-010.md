# Transition Strategies Between Internal Events and Integration Events

## 1. Context: When Communication Boundaries Shift

A **Spring Modulith** application often begins as a modular monolith: business modules run in a single process and communicate via Spring application events to reduce direct coupling. For example, the **Orders** module emits `OrderPaid`; **Notifications** schedules a confirmation, and **Reporting** updates reports. All three modules run together in one Spring application.

Months later, the business integrates a CRM, an accounting system, or a standalone delivery service. Those systems also need to know when orders are paid. The **internal event** that previously served inter-module communication now becomes the source of truth for publishing an **integration event** outside the process.

The hard part is not the call to send a message to a broker. Once crossing a deployment boundary, the system must also design stable data contracts, version compatibility, delivery durability, retries, idempotency, observability, initial data synchronization, and zero-downtime cutovers.

Within the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, a "transition strategy" means **moving in a controlled way from internal communication to external integration**, or shifting event routes, while preserving each module's boundaries and business rules.

### Learning Outcomes

After this lesson, you will be able to:

- Decide when to keep an internal event and when an integration event is needed.
- Design a transition layer from internal business facts to stable integration messages.
- Compare Spring Modulith event externalization, the publication registry, and transactional outboxes.
- Plan a phased migration with consumers running in parallel and explicit cutover points.
- Handle duplicates, late-arriving events, ordering, replays, snapshots, and rollbacks.
- Set measurement and testing criteria before promoting integration events to production.

## 2. Current State vs. Target State: Two Different Boundaries

### 2.1. Internal-Event-Only Flow

~~~mermaid
flowchart LR
  subgraph JVM["Single Spring Modulith Application"]
    O["Orders"] -->|"OrderPaid"| E(("Spring application events"))
    E --> N["Notifications"]
    E --> R["Reporting"]
  end
~~~

`ApplicationEventPublisher` dispatches events inside the Spring application context. The emitting module does not know specific listeners. With `@ApplicationModuleListener`, receiving modules can process post-commit, asynchronously, in separate transactions.

However, merely calling `publishEvent(...)` **does not automatically produce a message on Kafka, RabbitMQ, or an HTTP webhook**. The event has not yet left the deployment boundary.

### 2.2. Target State with External Consumers

~~~mermaid
flowchart LR
  subgraph JVM["Spring Modulith Application"]
    O["Orders"] --> E(("Internal OrderPaid"))
    E --> N["Notifications"]
    E --> X["Externalization adapter"]
  end
  X -->|"OrderPaidV1"| B[("Broker / integration channel")]
  B --> C["CRM"]
  B --> A["Accounting"]
~~~

At the transition layer:

1. Orders continues owning the **"order paid"** fact.
2. Notifications can keep using the internal event without needing to know about the broker.
3. The adapter selects only events meant for external export, builds the integration contract, and sends via the appropriate transport.
4. CRM and Accounting depend solely on the integration contract, never importing internal Java entities or services.

**Principle:** changing the delivery channel must never silently alter business definitions. An `OrderPaid` is emitted only when Orders' "paid" condition is truly satisfied, regardless of how many consumers exist.

## 3. When Is a Transition Needed?

Not every event should become an integration event.

| Need | Suitable choice | Reason |
| --- | --- | --- |
| Notifications in the same app needs post-commit reaction | Keep internal event with listener | No external transport system needed |
| Out-of-process CRM needs order-paid notifications | Selectively externalize the event | Must cross a deployment boundary |
| Extracting the Fulfillment module into a standalone service | Prepare an integration contract and consumer cutover | Deployment boundaries are changing |
| Reporting needs to rebuild all historical data | Snapshot + catch-up or suitable CDC/event store stream | An application event registry is not automatically an archive of all historical events |
| An invariant must be checked immediately inside the Orders transaction | Keep synchronous/public API call or controlled workflow | Post-commit events do not return immediate mandatory results |
| Internal technical signals like local cache invalidation | Keep internal if no external consumer exists | Avoid broadcasting implementation details |

A crucial question before transitioning: **does the external consumer need to know a fact that happened, or control the current step?** If you need to ask "reserve inventory and return the result," that is a command/workflow—do not just rename it into an integration event and expect a synchronous answer.

### 3.1. Prerequisites to Start Migration

Four pieces of information should be clear:

- **Business fact:** which events genuinely matter to external systems?
- **Owner:** which module is responsible for confirming and publishing the fact?
- **Consistency:** how much consumer lag is acceptable; does delayed processing affect primary transaction decisions?
- **Operational expectations:** what level of retry on failure, per-aggregate ordering, historical retention, observability, and recovery is required?

Without these answers, adding a broker may simply introduce another layer of uncertainty.

## 4. Three Common Transition Strategies

### Strategy A — Keep Internal Events, Externalize Selectively

Orders continues publishing `OrderPaid` through Spring. Spring Modulith event externalization selects required events, routes them, and sends them to the broker. Internal listeners remain unchanged.

**Fits when:** the application remains a modular monolith with only a few external consumers needing updates.

**Benefits:** minimal changes to publisher code, preserving existing module structure and listeners.

**Trade-offs:** must manage publication storage, schema mapping, broker config, and the specific durability properties of the chosen externalization mechanism.

### Strategy B — Dedicated Integration Contract and Adapter

Keep `OrderPaid` as an internal event, then map it to `OrderPaidV1` or a JSON envelope intended for external systems.

~~~text
Orders: OrderPaid (internal Java contract)
        |
        v
Integration adapter + mapper
        |
        v
orders.paid.v1 (public schema and topic)
~~~

**Fits when:** external payloads have long lifecycles, consumers deploy independently, or sensitive data needs tight control.

**Benefits:** internals can evolve without directly breaking public integration schemas; easy to add versioning, routing metadata, and contract governance.

**Trade-offs:** adds mappers and contract tests; must guard against the same fact drifting in meaning between the two event types.

### Strategy C — Transactional Outbox or Dedicated Durable Delivery Mechanism

The module writes business state **and an outbox/message record in the same database transaction**. An independent relay reads the outbox, sends to the broker, and marks it sent. Consumers process messages idempotently.

**Fits when:** reliability, throughput, recovery, ordering, or multi-instance demands are higher and require dedicated outbox features.

**Benefits:** avoids calling the broker directly inside the business transaction; provides a durable record for crash recovery.

**Trade-offs:** adds tables, relay/CDC or outbox solutions, retry mechanics, cleanup, operations, and duplicate handling.

| Criterion | Spring Modulith externalization | Separate contract + adapter | Dedicated outbox |
| --- | --- | --- | --- |
| Keeps `ApplicationEventPublisher` publisher | Yes | Possible | Possible |
| Separates external schema from internal Java types | Configurable via mapping | Core purpose of the approach | Usually paired with a mapper |
| Requires broker / external infra | Yes | Yes for inter-process delivery | Yes for inter-process delivery |
| Tracks event delivery | Via registry when configured properly | Depends on adapter mechanism | Via outbox/relay implementation |
| Arbitrary historical replay | Not by default | Not by default | Not by default; depends on retention policy |
| Operational cost | Relatively lean | Adds contract governance | Adds relay/CDC and outbox data |

The first two approaches can be **combined**: use Spring Modulith externalization while mapping internal events into a separate integration payload. An outbox can also be paired with that mapping strategy.

## 5. Start by Inventorying and Defining Contract Boundaries

Do not start a migration by marking every event for externalization. Build an inventory table of existing events:

| Current event | Owner | Internal consumers | New consumers | Externalize? |
| --- | --- | --- | --- | --- |
| `OrderPaid` | Orders | Notifications, Reporting | CRM, Accounting | Yes, once contract is clear |
| `OrderDraftSaved` | Orders | None | None | No |
| `InventoryReserved` | Inventory | Fulfillment | Warehouse system | Possibly, if external systems need this milestone |
| `EmailJobRetried` | Notifications | Monitoring | CRM | Usually no; technical detail |
| `OrderCancelled` | Orders | Fulfillment, Loyalty | CRM | Possibly; must define cancellation semantics and ordering |

For each selected event, document at minimum:

1. Emission conditions and conditions where it must not be emitted.
2. Relationship to transactions and committed state.
3. Aggregate key, event identifier, occurrence timestamp, and version.
4. Recipients, actions they take, and whether historical data or future-only events are needed.
5. Data that must never leave the system.
6. Latency, recovery, ordering, and duplicate-tolerance requirements.

Then decide **what is the internal contract** and **what is the integration contract**. The integration contract must survive even as Orders' entities, packages, and implementations change.

## 6. Designing Two Contracts Without Leaking the Domain Model

### 6.1. Internal Event

~~~java
package com.acme.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal paidAmount,
        String currency,
        long orderVersion
) {}
~~~

This type is owned by Orders. Its fields describe **the payment amount at event emission time**, not current balance or payment status. `orderVersion` is an aggregate version with clear increment rules; it only aids ordering if the data source manages it consistently.

### 6.2. Integration Event v1

A contract sent over a broker might use JSON:

~~~json
{
  "eventId": "d1985b42-1da1-4da9-afcf-a75fd66bacdd",
  "eventType": "orders.paid",
  "schemaVersion": 1,
  "orderId": "68f4da8e-701b-4f8a-84d4-afbd75a468c2",
  "orderVersion": 7,
  "occurredAt": "2026-11-25T08:00:00Z",
  "amount": "125000.00",
  "currency": "VND"
}
~~~

This is an **illustrative schema**, not JSON generated automatically by Spring Modulith by default. For example, serializing `amount` as a decimal string reduces numeric representation mismatches across languages; units, scale, rounding, and currency conventions must be agreed in the actual contract.

The contract should document:

| Attribute | Role |
| --- | --- |
| `eventId` | Per-event deduplication |
| `eventType` | Business fact type, independent of Java class |
| `schemaVersion` | Governs integration payload evolution |
| `orderId` | Business/aggregate key for routing or partitioning |
| `orderVersion` | Helps consumers detect stale events when version rules are reliable |
| `occurredAt` | Traces business timestamp; does not guarantee delivery order |
| `amount`, `currency` | Approved public data snapshot |

**Never send JPA entities directly**, nor sessions, lazy associations, private tokens, or unnecessary sensitive details to a broker. An external consumer should never be forced to understand internal database tables and Java classes.

### 6.3. Controlled Mapping

You can create an integration payload decoupled from the internal type:

~~~java
package com.acme.shop.integration;

import com.acme.shop.orders.OrderPaid;
import java.util.UUID;

public record OrderPaidMessageV1(
        String eventId,
        String orderId,
        long orderVersion,
        String occurredAt,
        String amount,
        String currency,
        int schemaVersion
) {
    public static OrderPaidMessageV1 from(OrderPaid source) {
        return new OrderPaidMessageV1(
                source.eventId().toString(),
                source.orderId().toString(),
                source.orderVersion(),
                source.occurredAt().toString(),
                source.paidAmount().toPlainString(),
                source.currency(),
                1
        );
    }
}
~~~

This lesson uses a simple Java mapper to illustrate data transformation. When using Spring Modulith event externalization in practice, configure mapping so externalization emits `OrderPaidMessageV1` rather than sending raw `OrderPaid`.

Thus, Orders defines only the business fact; the adapter owns public schemas and transport.

## 7. How Does Spring Modulith Support Externalizing Events?

Spring Modulith provides **event externalization** to select Spring application events and forward them through integrated messaging infrastructure. The general pipeline has three steps:

1. **Select:** determine which event types go outside.
2. **Map:** optionally transform payloads, add headers, or build a separate contract.
3. **Route:** decide topic, exchange, channel, and routing key per transport.

Simple example when direct default serialization of the event is acceptable:

~~~java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.confirmed.v1")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

For this example to actually publish to a broker, the application also needs the transport-specific Spring Modulith dependency, required publication backend, and connection configuration. The annotation is only a **selection/routing declaration**—it does not provision Kafka or guarantee durable delivery of every message.

When the external schema must differ from the internal class, configure `EventExternalizationConfiguration`. The Java configuration snippet below illustrates Spring Modulith's builder API:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

@Configuration
class IntegrationEventConfiguration {

    @Bean
    EventExternalizationConfiguration externalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
                .select(EventExternalizationConfiguration.annotatedAsExternalized())
                .mapping(OrderPaid.class, OrderPaidMessageV1::from)
                .build();
    }
}
~~~

In a combined design, `OrderPaid` must also be selected for externalization—for instance via `@Externalized` or another version-appropriate selector; the snippet above only illustrates mapping configuration. Verify that selectors, routing, message serializers, and mapper beans match the Spring Modulith version your application runs.

For Kafka, AMQP, JMS, or Spring Messaging, Spring Modulith provides distinct integration modules. Topic/routing keys and serialization must be verified per transport. If ordering by `orderId` matters, do not overlook message key and partition strategies, yet remember **a message key alone does not solve every out-of-order case during retries or multi-producer writes**.

### Note on Spring Modulith Versions

Spring Modulith 2.2 documentation describes native externalization built on asynchronous transactional event listeners and the Event Publication Registry. It also distinguishes this from a **dedicated outbox**; starting in Spring Modulith 2.1, outbox integration options via Namastack or JobRunr were added for suitable scenarios. Configuration, dependencies, and operational capabilities vary across releases, so consult documentation matching your application's exact version.

## 8. Reliability: From Internal Commit to Broker Acknowledgement

A key transition challenge is the gap between "the Orders database committed" and "the broker received the message."

### 8.1. With In-Memory Event Publishing Only

~~~text
Orders TX commits -> JVM crashes -> external broker never receives event
~~~

Without a durable publication log or outbox, events can be lost from the integration pipeline if the application terminates at an unfortunate moment.

### 8.2. With the Event Publication Registry

Spring Modulith's **Event Publication Registry** stores publications corresponding to transactional listeners under the configured registry mechanism. Recording publications ties into the business transaction; incomplete publications can be observed and recovered via an appropriate resubmission mechanism.

~~~mermaid
sequenceDiagram
  autonumber
  participant O as Orders
  participant DB as Database
  participant P as Publication Registry
  participant X as Externalization listener
  participant B as Broker
  O->>DB: Save Order = PAID
  O->>P: Record pending publication
  O->>DB: Commit transaction
  P-->>X: Process event post-commit
  X->>B: Send integration message
  alt Broker confirms send succeeded
    X-->>P: Mark completed
  else Error/timeout
    X-->>P: Leave publication incomplete or failed
  end
~~~

The registry does not guarantee that consumers beyond the broker finished business processing, nor does it provide end-to-end exactly-once semantics. If the broker received a message yet the publisher missed the ack or failed to record completion, a resend can create a duplicate message.

**Distinguish completion milestones clearly:**

- Orders committed successfully.
- Publication was durably recorded per configuration.
- Broker accepted the message.
- Consumer received the message.
- Consumer committed its state changes.
- External non-DB side effects (email/other APIs) completed.

Never collapse these milestones into a single `SUCCESS` status.

### 8.3. When Is a Transactional Outbox Needed?

An outbox writes **the outbound event** inside the same transaction as business state; a separate relay handles delivery to the broker. This pattern is useful when deeper control over queueing, throughput, backpressure, replay, or multi-instance coordination is needed.

Still, an outbox can produce duplicates if the relay crashes after broker ack but before updating the outbox status. Consumers still require idempotency. Likewise, do not treat the Event Publication Registry and a dedicated outbox as two names for an identical implementation: their mechanics and features differ by library and configuration.

## 9. Phased Transition Roadmap

Break migration into small steps with explicit verification gates.

| Phase | Work | Exit criteria |
| --- | --- | --- |
| **0. Discovery** | Inventory events, owners, consumers, transactions, SLAs, and sensitive data | Clear contract and responsibility matrix |
| **1. Stabilize internal events** | Names, payloads, IDs, states, publisher/listener tests | Publisher emits only on true facts; no entity leaks |
| **2. Define external contract** | Schema v1, routing, partition keys, versioning, ownership, policies | Consumers confirm understanding of contract |
| **3. Add externalization layer** | Build adapter and mapping; configure broker, registry/outbox | Tests pass for messages, transactions, crashes, and retries |
| **4. Shadow run** | New consumer ingests without executing real side effects | Data discrepancy and lag within threshold |
| **5. Gradual consumer cutover** | Designate a single active owner per side effect; enable real execution carefully | No double processing; state converges |
| **6. Steady-state operations** | Observability, alerts, retries, reconciliation, runbooks | Metrics stable across evaluation window |
| **7. Decommission old path** | Remove obsolete listeners/adapters per plan | Rollback window passed; no dependent consumers remain |

~~~mermaid
flowchart LR
  A["Stabilize internals"] --> B["Separate integration contract"]
  B --> C["Durable externalization"]
  C --> D["Shadow + reconciliation"]
  D --> E["Controlled cutover"]
  E --> F["Observe + retire old path"]
~~~

Not every project requires all seven steps; migration scope depends on risk. Still, the sequence **define contract -> verify delivery -> verify consumer -> cut over** prevents situations where the broker works while business logic misbehaves.

## 10. Safe Parallel Execution: Shadow, Dual Run, and Cutover

When moving functionality from an internal listener to an external consumer, the most dangerous period is when **both sides can trigger the same side effect**.

Example:

- The old listener in Notifications creates an email job after `OrderPaid`.
- The new Notifications service receives `orders.paid.v1` from Kafka and also creates an email job.

If both are enabled to send real emails, one payment can produce **two emails**. Event-ID idempotency across two separate databases will not necessarily stop this if each system maintains its own dedup store.

### 10.1. Shadow Consumer

During the initial phase, the new service:

- Receives and parses integration messages.
- Verifies schemas, ordering, and processing capability.
- Writes expected results to a test table/sink or metrics.
- **Never sends real emails, writes production side-effect state, or calls payment APIs.**

Compare event counts, business keys, expected states, latency, and error rates between old and new paths.

### 10.2. Pick One Owner for Side Effects

Once shadow results are trustworthy, perform cutover via a feature flag or by customer/tenant cohort if the architecture permits. For any given `orderId` or selected cohort, only **one** path holds authority to execute real side effects.

A simple rollout schedule:

~~~text
phase=SHADOW       -> old path executes; new path observes only
phase=CANARY       -> group A: new path executes; group B: old path
phase=NEW_PRIMARY  -> new path executes for all; old path observes/disabled
phase=RETIRED      -> remove old path after safety window
~~~

Routing must stay deterministic and verifiable across restarts/deployments. In multi-instance deployments, per-JVM local flags can cause two instances to disagree; use a centralized control source or clean partitioning.

### 10.3. Dual Publish vs. Dual Consume

**Dual publish** sends the same fact over two channels; **dual consume** has two consumers reading simultaneously. Both can aid infrastructure migrations, yet increase risks of duplicates, ordering drift, and split source-of-truth.

If emitting two schemas or two topics during a compatibility window, ensure they share the same `eventId` or stable correlation mapping, and declare which source takes precedence. Never let consumers write business mutations from both channels without cross-channel deduplication.

## 11. Initial Data Sync and Catching Up on New Events

A new consumer rarely needs only events published **from the moment it turns on**. CRM may need every historically paid order as well.

**The Publication Registry is not by default a complete event store for arbitrary replay to brand-new consumers.** The registry tracks publications for listeners registered at emission time; syncing historical data requires a dedicated backfill stream or appropriate historical source.

Three main approaches exist:

| Approach | Fits when | Key considerations |
| --- | --- | --- |
| **Snapshot + catch-up** | Consumer needs current state then stays current with new events | Requires watermark/cursor to avoid gaps or overlaps |
| **Replay from event store/broker with retention** | System truly retains full compatible event history | Manage versions, ordering, retention, and side effects |
| **CDC/outbox feed from clear starting point** | Streaming DB changes or outbox records | Understand commit ordering, transactions, and data structures |

### 11.1. Snapshot + Catch-Up

A safer flow than "dump data then subscribe":

1. Subscribe the consumer to the stream or establish a consistent source offset/cursor.
2. Capture a business state snapshot at a defined watermark.
3. Load the snapshot into the new read model.
4. Consume events from the matching cursor, deduplicating by `eventId`/business key and enforcing version checks.
5. Once lag drops within acceptable bounds, switch the new consumer to serve live requests.

Exact snapshot and offset alignment must be designed around your database/broker mechanics. If the snapshot is inconsistent with the cursor, you risk **missing events** or **double-applying events** at the boundary.

### 11.2. Two Distinct Consumer Types

- **Read model / analytics:** can be rebuilt from snapshots and streams if data suffices; rollback/cutover is relatively straightforward.
- **Side-effect consumer:** sending emails, disbursing funds, creating shipments. Never replay history unconditionally—you risk resending old emails or creating duplicate shipments. Use dry-run modes, idempotency keys, and a "process only from cutover point onward" rule.

Backfill design must match **consumption intent** rather than using one blanket replay strategy for all consumers.

## 12. Ordering, Duplicates, and Eventual Consistency Across Processes

When listeners run asynchronously or messages cross brokers, you cannot assume emission order equals processing order in every consumer.

~~~text
Orders:
  V7: OrderPaid
  V8: OrderRefunded

Consumer receives:
  V8: OrderRefunded
  V7: OrderPaid  (retried, arrives late)
~~~

If a consumer applies every event in arrival order without checking versions/state, data can regress to "paid" after already being refunded.

Countermeasures:

- **Aggregate version:** pass a monotonically increasing `orderVersion` per `orderId`, applying only events matching valid version progression.
- **Partition key:** route events for the same aggregate to the same partition when supported by transport to preserve partial ordering.
- **State-machine guard:** forbid consumers from transitioning terminal states backward to older states.
- **Gap detection:** detect skipped versions; wait for missing events or resync current state via an authorized API.
- **Deduplication:** persist processed `eventId` alongside side-effect outcomes inside the consumer's transaction.

A retry can appear after a newer event has already been applied, so **a partition key does not replace version guards**. Nor should `occurredAt` be treated as an absolute ordering clock.

### 12.1. At-Least-Once vs. Exactly-Once

Reliable systems generally accept that messages can be delivered **at least once** under durable persistence and retries. That means consumers **may receive duplicates**.

Even if a broker offers certain scoped exactly-once features, the full workflow across Orders DB -> broker -> CRM DB -> external email/API does not automatically become exactly-once. For side effects, rely on idempotency, consumer transactions, reconciliation, and compensation where needed.

## 13. Rollback Plans and Migration Reversibility

A solid transition strategy answers upfront: **if the new path fails, how do we return to a safe state?**

| Incident | Recommended action | What to avoid |
| --- | --- | --- |
| Broker temporarily unavailable | Retain incomplete publications/outbox entries, bounded retries, alerting | Returning "sent to broker" success without confirmation |
| New consumer misprocesses schema | Halt new-path side effects, preserve messages for analysis, fix mapper/consumer | Infinite retries on schema-invalid messages |
| Duplicates risk double emails | Maintain a single active side-effect owner and idempotency keys | Enabling both live sending paths simultaneously |
| New consumer lag exceeds SLA | Pause further cutover, scale capacity / inspect backpressure | Deleting pending events just to shrink lag charts |
| Read model data divergence | Run reconciliation, re-snapshot affected scope, or safe replay | Assuming message count parity guarantees state accuracy |
| Roll back to old consumer | Switch active owner, restore appropriate subscriptions/checkpoints | Re-enabling old path without reconciling side effects already executed by new path |

### 13.1. Code Rollback Differs from Business Rollback

If emails were already sent, shipments booked, or payments processed externally, redeploying an older code version **does not undo** those side effects. The system may require compensation, correction events, or manual operational procedures per business rules.

Define a clear **retention window for the old path** and retirement criteria. Once the rollback window passes, remove legacy code to curb technical debt; do not keep two live side-effect paths running indefinitely simply because ownership wasn't decided.

### 13.2. Reverting from Integration Back to Internal Events

If a service is merged back into the modular monolith, an external consumer can become an internal `@ApplicationModuleListener`. Still ensure:

1. Clarify who owns state and business invariants after merging.
2. Preserve event IDs, processing state, and side-effect history to prevent duplicate work during cutover.
3. Migrate data via snapshot/catch-up if the old and new databases differed.
4. Drain and stop the old broker route in controlled order; never delete outbox or pending messages without reconciliation.

Changing communication channels can cut latency, yet does not erase business risks created by historical data and side effects.

## 14. Observability and Operations During Transition

"Event published" is a very different signal from "consumer completed." Design end-to-end observability from source to destination.

| Metric / log field | Usage |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `correlationId` | Correlate traces across Orders, externalizer, and consumers |
| `schemaVersion`, topic/route | Verify contract and target routing |
| Pending/failed publications and age | Detect events not yet externalized |
| Broker produce acks/errors | Separate network/broker failures from internal processing errors |
| Consumer lag, retry count, dead-letter count | Track whether external systems keep up or stall |
| Processing success/failure per consumer | Pinpoint which receiving module owns failures |
| Reconciliation mismatch | Verify actual state rather than relying solely on event counts |
| End-to-end P50/P95/P99 latency | Measure real multi-hop SLAs |

Example structured logs:

~~~text
eventType=orders.paid eventId=d198... orderId=68f4... schema=1 phase=EXTERNALIZED
eventType=orders.paid eventId=d198... consumer=crm phase=APPLIED
eventType=orders.paid eventId=d198... consumer=accounting phase=RETRY reason=TIMEOUT
~~~

Do not log full payloads containing PII or sensitive payment details. In multi-instance deployments, watch for one instance processing a publication while another tries to resubmit it; configure recovery per your Spring Modulith version, publication status, and actual locking/claiming mechanics.

### Criteria to Toggle Paths On and Off

A migration might set sample thresholds—tailored to business needs:

- Zero unexplained business-key discrepancies during shadow testing.
- Schema validation and compatibility tests passing.
- Zero duplicate side effects during canary.
- Pending publications and consumer lag within SLA.
- Reconciliation tooling and a rehearsed rollback procedure in place.

Never treat a single successful send in a local environment as sole justification to switch all production traffic.

## 15. Testing Before Switching Routes

Organize tests around **contracts**, **delivery**, **business logic**, and **failures**.

### 15.1. Contract Tests

- Verify `OrderPaid` -> `OrderPaidMessageV1` maps `eventId`, `orderId`, amount, and currency accurately.
- Verify schema version, required fields, serialization, and routing.
- Verify no internal or unauthorized personal data is exported.
- Verify older consumers can read published schemas per compatibility policy.

### 15.2. Transaction and Reliability Tests

| Scenario | What must be verified |
| --- | --- |
| Orders commits successfully | Internal event emits per contract; integration publication records/sends per config |
| Orders rolls back | Rolled-back `OrderPaid` is never emitted as a confirmed integration event |
| Broker fails or times out | Publication/outbox remains recoverable; never falsely marked succeeded |
| JVM crashes right after commit | On restart, recovery processes pending publications |
| Broker receives, publisher misses ack | May resend; consumer does not duplicate effects |
| Consumer crashes after DB commit before ack | Consumer redelivers yet final state stays right via idempotency |
| Older version event arrives after newer version | Consumer rejects or handles per valid ordering rules |
| Shadow and canary runs | Only the designated owner executes real side effects |
| Cutover followed by rollback | No dropped or re-executed completed tasks |

### 15.3. Module Tests and Architecture Verification

In Spring Modulith, use `@ApplicationModuleTest` and `PublishedEvents` to verify publishers; use `Scenario` to verify event flows and asynchronous completion conditions per your version's API. `ApplicationModules.of(...).verify()` checks dependency rules supported by the framework.

Example module boundary test:

~~~java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {
    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is not a broker integration test. Write dedicated tests for serialization, transport, publication storage, and real broker/consumers. For post-commit `@ApplicationModuleListener`s, tests must create a **genuinely committed** transaction and wait on bounded conditions; tests that roll back by default may never fire post-commit listeners.

### 15.4. Failure Drills

Simulate at least these failures:

1. Broker disconnects after Orders commits.
2. Application terminates before publication completion is marked.
3. Consumer receives duplicate events and retries.
4. Consumer lag spikes sharply.
5. New schema rejected by older consumer.
6. Rollback from `new-primary` to `old-primary` after partial side effects occurred.

Test reports should explicitly record **which data persisted, which actor can replay, and which actions cannot be undone**.

## 16. Example Plan: Extracting Notifications from the Modular Monolith

Initially:

~~~text
Orders -> OrderPaid -> internal Notifications -> write email_job -> send email
~~~

Target:

~~~text
Orders -> internal OrderPaid
                |
                +-> externalize orders.paid.v1 -> Kafka
                                                |
                                                v
                                        Notifications service
                                        -> separate email_job
                                        -> email provider
~~~

A realistic execution sequence:

**Phase 1 — Freeze semantics:** agree on what qualifies as "paid," which publisher owns it, `eventId`/`orderId`/`orderVersion`, and emission on commit. Place the type in the proper public API and write module tests.

**Phase 2 — Build external contract:** define `orders.paid.v1`, mappers, and tests with the Notifications service. Do not send JPA entities or DTOs coupled to Orders' database.

**Phase 3 — Establish durable delivery:** configure Spring Modulith event externalization and appropriate publication storage; assess whether native externalization suffices or a dedicated outbox is needed. Test crashes and broker timeouts.

**Phase 4 — Shadow consumer:** the new service receives events but builds only projections/test jobs without sending real emails. Reconcile against the old listener using `eventId` and `orderId`.

**Phase 5 — Cutover:** designate a single path allowed to create jobs/emails per order cohort; use a centrally controlled flag and duplicate-prevention keys. Monitor email counts, lag, errors, and reconciliation.

**Phase 6 — Stabilize and retire:** stop the old listener once zero pending side effects remain, observability is proven, and the rollback window closes. Remove old couplings while preserving the integration contract for active consumers.

Throughout the entire process, Orders keeps emitting **one business fact**; which module processes it and in which process belongs to deployment architecture. Never invent new business events like `OrderPaidForKafka` just to mark a new transport.

## 17. Common Mistakes and How to Prevent Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Externalizing every internal event | Implementation leaks, hard versioning | Select only events with clear integration needs |
| Using JPA entities as broker messages | DB coupling and serialization/lazy-state bugs | Dedicated integration DTOs/schemas |
| Sending to broker inside transaction assuming atomicity | Business commit and broker can diverge | Properly configured registry/outbox and recovery |
| Treating registry as an infinite history store | New consumers miss past data | Snapshots, backfills, valid event stores/retention |
| Running two consumers with real side effects | Duplicate emails, duplicate shipments | Shadow/canary and single active owner |
| Using timestamps for strict ordering | Out-of-order delivery moves state backward | Aggregate versions, partitions, guards, reconciliation |
| Checking delivery counts only | Misses corrupted state despite matching message counts | Reconcile state and business invariants |
| Skipping rollback prep before cutover | Prolonged outages when new path fails | Runbooks, checkpoints, retaining old path briefly |
| Sharing identical internal and external schemas forever | Independent deployment becomes painful | Separate mapping and contract ownership |
| Expecting exactly-once across DB, broker, and email | Unhandled duplicate side effects | Idempotency and compensation plans |

## 18. Practice Exercises

### Exercise 1 — Select Events to Externalize

An e-commerce app has `OrderDraftUpdated`, `OrderPaid`, `InventoryReserved`, `EmailQueued`, and `OrderCancelled`. CRM needs only paid/cancelled order updates, and an external warehouse needs stock reservation updates. Build a table listing events to externalize, consumers, minimal payloads, and late-event risks.

### Exercise 2 — Design Contracts and Mappers

From internal `OrderPaid(eventId, orderId, occurredAt, paidAmount, currency, orderVersion)`, create `orders.paid.v1` and mapping tests. Add an optional field later and explain how to preserve compatibility while v1 consumers remain active.

### Exercise 3 — Build a Cutover Runbook

Notifications currently sends emails internally. A new service consumes from Kafka. Describe `shadow -> canary -> new-primary -> retire`, how to ensure only one side sends real emails, and rollback triggers if consumer lag or error rates exceed thresholds.

### Exercise 4 — Solve a Crash Scenario

Suppose the broker accepted an event, yet the app died before the publication was marked complete. After restart, the event may be resent. Design the consumer with `eventId`, unique constraints, and transactions to avoid creating two email jobs. Discuss why this still does not guarantee an email provider won't send two emails if their API lacks idempotency support.

### Exercise 5 — Sync a New Consumer

CRM needs state for 100,000 existing orders plus events emitted during import. Design `snapshot + cursor/catch-up` and point out where events could be lost or duplicated. Define criteria to promote CRM as an official consumer.

## 19. Transition Checklist

- [ ] Identified which events represent business facts worth publishing externally.
- [ ] Publisher and event owner are clear; nothing emits on failed transactions.
- [ ] Integration event schema, version, routing, and payload are documented.
- [ ] No internal entities or unnecessary sensitive data are exported.
- [ ] Selected registry/outbox matching reliability needs and library version.
- [ ] Retries, duplicates, ordering, and late-arriving events are handled.
- [ ] New consumers have an initial data sync plan if needed.
- [ ] Shadow/canary runs cause no duplicate side effects; only one path executes live effects.
- [ ] Metrics, alerts, traces, reconciliation, and recovery runbooks exist.
- [ ] Rollback/cutover tested across crash and transport failure scenarios.
- [ ] Defined when the old path can be removed without losing pending work.

## 20. Summary

An **effective transition strategy** for Spring Modulith preserves event semantics within the owning module, selectively chooses facts to export, and layers on integration contracts and reliable delivery mechanisms. `ApplicationEventPublisher` and internal listeners continue reducing coupling inside the modular monolith; Spring Modulith event externalization can bridge selected events to external messaging.

From the moment independently deployed consumers appear, you must also govern versioning, routing, persistence, retries, idempotency, initial sync, ordering, and end-to-end observability. Phased cutovers, shadow testing, and rollback plans let you migrate responsibilities without firing two live side-effect paths simultaneously.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): transactional listeners, Event Publication Registry, event externalization, testing, and version-specific outbox options.
- [Spring Modulith — EventExternalizationConfiguration API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventExternalizationConfiguration.html): configuring event selection, mapping, and routing for externalization.

> Code snippets and routing shown here illustrate design concepts. When implementing, verify dependencies, APIs, and configuration properties against your application's actual **Spring Modulith version**.
