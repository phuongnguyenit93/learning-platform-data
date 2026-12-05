# Completing the Event Publication Lifecycle in Spring Modulith

## 1. When does an event publication truly end?

In a modular monolith application, the `order` module emits `OrderPlaced` after creating an order; `billing` receives the event to create an invoice record; `notification` receives the same event to send a notification. Modules communicate via **application events** to reduce direct coupling and protect business boundaries.

There are at least three distinct milestones:

1. **Event emitted:** `ApplicationEventPublisher.publishEvent(...)` is called.
2. **Event publication registered:** the Event Publication Registry, if configured, records the task of delivering the event to **each transactional listener**.
3. **Publication completed:** the corresponding listener runs successfully and infrastructure records the outcome per the completion policy.

These three milestones are **not synonymous**. The publisher returning from `publishEvent(...)` does not prove asynchronous listeners have processed it. The order transaction committing does not prove an email was sent. And one publication for `billing` completing does not mean another publication for `notification` has completed.

**Ending the publication lifecycle** in Spring Modulith primarily means recording that **one delivery of an event to one target listener** succeeded, or managing cases where delivery is permanently halted. The application then decides whether to keep, archive, or delete the record to balance auditability and operational resources.

> This lesson belongs to the **Event Publication Lifecycle** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. Its focus is completion, terminal states, transactions, and publication storage. Publishers, after-commit execution, the registry, retries, testing, and observability serve as context to explain when a publication can be declared completed.

### 1.1. Distinguishing domain events from publications

- **Domain event** `OrderPlaced`: the business fact "an order was created," owned by `order`; may carry `eventId`, `orderId`, and data needed by consumers.
- **Event publication**: an infrastructure record for delivering **one specific event** to **one specific listener**. The same event can produce multiple publications.
- **Completion**: the infrastructure outcome recording that a publication was processed successfully by its listener per configured management semantics.
- **Business completion**: a broader business workflow has finished, such as payment captured, invoice issued, and goods shipped. Never infer business completion solely from one completed publication.

Suppose event `E-101` has two listeners:

| Publication | Source event | Target listener | Status |
| --- | --- | --- | --- |
| `P-1` | `OrderPlaced(E-101)` | `BillingOnOrderPlaced` | `COMPLETED` |
| `P-2` | `OrderPlaced(E-101)` | `NotificationOnOrderPlaced` | `FAILED` |

Accurate conclusion: `billing` processed its publication successfully; `notification` is incomplete and needs investigation or recovery. You cannot mark **the whole event** "all done" simply because `P-1` succeeded.

## 2. Lifecycle from publish to completion

When configured with the Event Publication Registry and tracked transactional listeners, the standard flow is:

```mermaid
sequenceDiagram
    autonumber
    participant O as order / Publisher
    participant DB as Transaction + Database
    participant R as Event Publication Registry
    participant B as billing / Listener

    O->>DB: Begin transaction, save order
    O->>O: publishEvent(OrderPlaced)
    O->>R: Register publication for billing
    Note over O,R: Publication written in source transaction
    O->>DB: Commit source transaction
    DB-->>B: Trigger AFTER_COMMIT listener
    B->>R: Begin processing publication
    B->>B: Create invoice / projection
    alt Listener succeeds
        B->>R: Complete publication per completion policy
    else Listener hits error
        B--xR: Record incomplete / FAILED
        Note over R: Can resubmit per policy
    end
```

**Operational prerequisite:** the Event Publication Registry requires a suitable persistence implementation (such as Spring Modulith's JDBC/JPA starter, plus database and transactions). Simply calling `publishEvent(...)` with regular Spring listeners **without registry persistence** does not give the application a durable publication log to query or recover.

By default, Spring Modulith considers listeners (meta-)annotated with `@TransactionalEventListener` when creating publications. `@ApplicationModuleListener` is a convenience annotation combining an after-commit transactional listener, asynchronous execution, and a separate transaction. You can restrict the annotation triggering the registry via `spring.modulith.events.registry-trigger-annotation`; listeners outside that scope will not have managed records as shown above.

### 2.1. The source transaction can roll back

The event publication log is written within **the originating business transaction** when supported by an appropriate transactional backend:

- If order creation and the publication commit successfully, the publication becomes pending work to complete.
- If the source transaction rolls back, publication records tied to that transaction roll back as well; `AFTER_COMMIT` listeners do not execute as a successful transaction.
- If there is no source transaction, `@TransactionalEventListener` **does not run** by default unless fallback configuration allows it. Test this scenario rather than assuming every `publishEvent(...)` call yields identical results.

One critical detail: `publishEvent(...)` runs in synchronous code, whereas `@ApplicationModuleListener` completion occurs **after commit**, possibly on another thread. Never use the moment the publisher method returns as the listener's completion time.

## 3. Mechanism determining completion

Once the Event Publication Registry registers a publication for a tracked transactional listener, Spring Modulith wraps management logic around the listener invocation. On success, the registry transitions the publication to completed or updates/deletes/archives it per the completion mode. When a failure is detected, the publication is not treated as succeeded; newer Spring Modulith versions provide explicit failure statuses.

### 3.1. Success must correspond to completing real work

```java
package com.example.shop.billing.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BillingOnOrderPlaced {

    private final InvoiceProjection invoices;

    BillingOnOrderPlaced(InvoiceProjection invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Action that can be safely retried.
        invoices.createOnce(event.eventId(), event.orderId());
    }
}
```

Here, the listener should return normally only when `createOnce(...)` has satisfied the business requirement. If a transient database error prevents the operation from completing, letting the exception propagate tells infrastructure the publication still needs reprocessing.

**Anti-pattern:**

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        invoiceService.issueInvoice(event.orderId());
    } catch (Exception failure) {
        log.error("Invoice creation failed", failure);
        // Wrong if intentionally swallowing errors while letting the method return normally.
    }
}
```

If a listener swallows the exception and returns normally, infrastructure may mark the publication **COMPLETED** even though invoicing failed. If you intentionally accept an error without retrying, clearly determine whether that outcome truly constitutes **contractually successful processing** or needs an explicit abandonment/investigation state.

### 3.2. Avoid manually calling markCompleted in regular logic

Spring Modulith exposes infrastructure APIs such as `EventPublicationRegistry.markCompleted(...)`, yet for registry-managed `@ApplicationModuleListener` handlers, completion marking **is normally handled automatically by the framework**. Calling `markCompleted` manually before transactions or side effects finish can remove a publication from recovery queues prematurely.

For application code, prefer:

1. Defining listeners with the right transaction and annotations.
2. Implementing idempotent logic and ensuring exceptions surface on failure.
3. Choosing a completion strategy in infrastructure configuration.
4. Using publication observation/management APIs for operational tasks rather than manipulating success states inside regular business branches.

## 4. Publication states across Spring Modulith versions

**Spring Modulith 2.0 and later** have an explicit `EventPublication.Status` lifecycle model. **Spring Modulith 2.2 and later** add the `ABANDONED` status. Projects on 1.x have different completion models and management APIs; consult the docs for your exact running version rather than applying 2.2's state machine to 1.x.

| Status | Meaning | Can business processing be considered succeeded? |
| --- | --- | --- |
| `PUBLISHED` | Publication has been recorded, waiting or about to be handled by listener | Not yet |
| `PROCESSING` | Listener is actively being invoked | Not yet |
| `COMPLETED` | Listener invocation succeeded and was marked completed | Yes, within **the listener contract's scope** |
| `FAILED` | Listener invocation errored or was marked failed due to configured timeout | Not yet |
| `RESUBMITTED` | Failed publication was re-queued for reprocessing | Not yet |
| `ABANDONED` *(since 2.2)* | Policy decided to stop further processing attempts | **No**; this is termination by abandonment |

```mermaid
stateDiagram-v2
    [*] --> PUBLISHED: Record publication
    PUBLISHED --> PROCESSING: Listener starts
    PROCESSING --> COMPLETED: Success
    PROCESSING --> FAILED: Error
    FAILED --> RESUBMITTED: Resubmit
    RESUBMITTED --> PROCESSING: Reprocess
    FAILED --> ABANDONED: Abandon policy (2.2+)
    PUBLISHED --> FAILED: Staleness monitor (2.0+)
    PROCESSING --> FAILED: Staleness monitor (2.0+)
    RESUBMITTED --> FAILED: Staleness monitor (2.0+)
    COMPLETED --> [*]: Retention / cleanup
    ABANDONED --> [*]: Separate retention / cleanup
```

The diagram depicts only notable state transitions. Each transition depends on version, staleness settings, resubmission policy, persistence, and transactions. Never infer from the diagram that monitors or retries are automatically enabled in a given project.

### 4.1. Two very different endings

**`COMPLETED`:** the listener executed successfully according to its contract. For example, `billing`'s projection was saved to the database and completion was recorded.

**`ABANDONED`:** the event **did not process successfully**, yet the system explicitly decided not to re-enter the publication into normal retry flows—for example, a schema-incompatible payload that cannot deserialize, or a permanent error from the target system. This status exists since Spring Modulith 2.2 and usually requires business investigation or compensation channels.

**Never present both as "success."** `ABANDONED` is a terminal policy decision, not proof that business requirements were fulfilled.

### 4.2. Attempt counts and last resubmission timestamp

Since 2.0, publications can expose `getCompletionAttempts()` and `getLastResubmissionDate()`. Attempt counts increment when listener execution begins in `PROCESSING`; this helps when a listener crashes mid-flight. Recovery policies can evaluate time elapsed since the last attempt, attempt count, and event type.

Note that `completionAttempts` counts **listener execution attempts**, not how many times a business transaction succeeded, nor does it replace an event's immutable `eventId`.

## 5. Completion modes: UPDATE, DELETE, and ARCHIVE

Spring Modulith supports the property:

```properties
spring.modulith.events.completion-mode=update
```

This is the default. Since Spring Modulith 1.3, there are three ways to handle completed records:

| Mode | When listener completes | Queryable via `CompletedEventPublications`? | Operational impact |
| --- | --- | --- | --- |
| `UPDATE` *(default)* | Sets completion date and updates existing publication record | Yes | Requires purging old records per retention |
| `DELETE` | Deletes publication record on completion | No completed records remain to query | Less registry cleanup needed; reduced audit history |
| `ARCHIVE` | Moves completed publication to archive storage and records completion date | Yes, through the completion abstraction | Keeps active storage lean; requires managing archive growth |

### 5.1. UPDATE: keep traces for observability

```properties
spring.modulith.events.completion-mode=update
```

Example after a listener succeeds:

```text
EVENT_PUBLICATION (illustrative)
id             = P-1
event_type     = OrderPlaced
listener_id    = BillingOnOrderPlaced...
publication_at = 2026-11-25T08:00:00Z
completion_at  = 2026-11-25T08:00:02Z
status         = COMPLETED       (2.0+ model)
```

This is a logical record layout, **not exact SQL column names across every backend**. Table/column names, archive layout, and status metadata vary by technology and version. Never hardcode application dependencies against this illustration.

**Advantage:** trace which listener processed an event and when, measure completion latency, and investigate post-deployment behavior.

**Trade-off:** without purging completed publications, tables/collections grow indefinitely, making queries, indexes, and backups increasingly expensive. Retention policies, backups, and periodic cleanup jobs are needed.

### 5.2. DELETE: delete immediately upon completion

```properties
spring.modulith.events.completion-mode=delete
```

When the listener succeeds, the registry deletes the corresponding record. Consequently, `CompletedEventPublications` generally has no completed entries to return. This is a **retention choice**, not a promise that listeners run faster or guarantee exactly-once.

Suitable when:

- The system does not need to query completed publication history in the registry.
- Necessary business history already lives in dedicated domain tables, audit logs, or separately managed telemetry.
- Completed data volume is large and has no requirement to stay in the registry.

Limitation: when investigating "when did `billing`'s listener process event `E-101`?", the publication record may already be gone. You cannot conclude "no publication found" means everything succeeded; it could stem from completion mode, retention, rollback, an inactive registry, or the wrong identifier.

### 5.3. ARCHIVE: move history out of active storage

```properties
spring.modulith.events.completion-mode=archive
```

The registry moves a completed publication from active storage to a corresponding archive area. Relational databases typically use an archive table; other backends may use a collection or node. `CompletedEventPublications` can still read archived completed records.

Suitable when you need to:

- Retain history for auditing, reconciliation, or long-term error analysis.
- Keep completed record volume small in active tables.
- Apply time-based archive cleanup, such as purging records older than 90 days.

**ARCHIVE does not mean "keep forever."** Without archive retention, archives also bloat. Distinguish technical publication archives from legally governed business audit logs with dedicated schemas.

### 5.4. Choosing a mode by goal

| Requirement | Recommendation | What to watch |
| --- | --- | --- |
| Development, easy investigation | `UPDATE` | Use retention to purge old records |
| Production needing no completed history | `DELETE` | Maintain metrics/logs if historical verification is needed |
| Operations needing history while keeping active table lean | `ARCHIVE` | Manage archive schema, indexes, and retention |
| Long-term business auditing required | Choose mode for technical needs and store dedicated audit logs | Publication registry does not replace proper business audit trails |

**Version note:** in Spring Modulith 2.2, completion mode also affects how `ABANDONED` publications are persisted. Therefore, if you pick `DELETE` and expect to query "abandoned" history, verify the exact corresponding behavior; never equate deleting data with successful processing.

## 6. When completion is written: in-listener vs. in-interceptor

Beyond **whether to keep records after completion**, there is the question of **which transaction writes the completion update**. These are two orthogonal configuration dimensions.

Spring Modulith 2.2 documentation includes:

```properties
spring.modulith.events.completion=in-listener
```

`in-listener` is the default in that version's documentation. For matching transactional listeners, completion is recorded right before the listener's transaction commits, updating publication status **atomically with the listener's work** when both share a supported transactional resource.

Another option:

```properties
spring.modulith.events.completion=in-interceptor
```

`in-interceptor` marks the publication completed in a separate transaction after the listener finishes. This can open a gap: business work committed, yet completion was not yet written. If the process crashes in that gap, the publication may be redelivered.

| Aspect | `in-listener` | `in-interceptor` |
| --- | --- | --- |
| Completion timing | Before listener transaction commits | After listener exits, in a separate transaction |
| When business logic & registry share a transaction | Can commit work and completion atomically | Gap exists between the two transactions |
| When writing completion fails | Can roll back listener transaction | Listener work may already have committed |
| Eliminates all duplicate processing? | No | No |
| Still requires idempotency? | Yes | Yes |

**Scope limit:** if the listener calls an external API, sends an email, or writes to another database outside the transaction, `in-listener` **does not make those side effects atomic** with the registry. You still need idempotency keys, outboxes, or external reconciliation state. Exact behavior depends on the transaction manager, persistence backend, and version; verify against real configuration.

### 6.1. What is insufficient to claim "done"

Never treat these signals as proof all business work finished:

- Logger printed "start processing."
- Listener began running on an executor.
- `publishEvent(...)` returned.
- Originating order transaction committed.
- Broker returned an ACK that a message **was accepted for sending**, before the target consumer processed it.
- One listener succeeded, when the event has multiple listeners.
- A publication became `ABANDONED` under an abandon policy.

"Completion" must be defined **by actual consumer and side-effect outcomes**.

## 7. End-to-end example: OrderPlaced → Billing projection → COMPLETED

This example uses **Spring Boot, Spring Modulith, PostgreSQL, and JDBC** to illustrate a publication ending by creating a safely retryable projection. All modules still live in one application, needing no HTTP calls between `order` and `billing`.

### 7.1. Package layout

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderPlaced.java                Public API event
│   └── OrderManagement.java            publisher
└── billing/
    └── internal/
        ├── BillingOnOrderPlaced.java  listener
        └── InvoiceProjection.java     internal persistence
```

Choose a Spring Modulith version compatible with your Spring Boot version. Gradle example (dependency versions managed via compatible BOM/dependency management):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Spring Modulith's JDBC starter provides JDBC registry persistence and a suitable event serializer in supported versions. The application still needs `DataSource`, transaction manager, domain table schemas, and registry schema configuration per version/settings. If managing schemas via Flyway/Liquibase, declare appropriate migrations.

### 7.2. Creating illustrative business tables

With PostgreSQL:

```sql
CREATE TABLE shop_order (
    id UUID PRIMARY KEY,
    state VARCHAR(32) NOT NULL
);

CREATE TABLE invoice_projection (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
```

These are solely **the two business tables of the example**. Spring Modulith's publication table is **separate infrastructure** with its own versioned schema and must never be hand-rolled by copying `invoice_projection`.

The UNIQUE (`PRIMARY KEY`) constraint on `source_event_id` prevents the listener from creating duplicate projections for the same event even if the publication is redelivered.

### 7.3. Public event and publisher

File `order/OrderPlaced.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID eventId, UUID orderId) {}
```

File `order/OrderManagement.java`:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderManagement {

    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public OrderManagement(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder() {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update(
                "INSERT INTO shop_order (id, state) VALUES (?, ?)",
                orderId, "PLACED");

        events.publishEvent(new OrderPlaced(eventId, orderId));
        return orderId;
    }
}
```

When using registry-tracked transactional listeners, publications register inside `placeOrder()`'s **source transaction**. If the SQL insert fails and the transaction rolls back, order creation cannot be considered successful; corresponding publications are not committed for later processing.

### 7.4. Listener completing billing's work

File `billing/internal/InvoiceProjection.java`:

```java
package com.example.shop.billing.internal;

import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

@Component
class InvoiceProjection {

    private final JdbcTemplate jdbc;

    InvoiceProjection(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void createOnce(UUID eventId, UUID orderId) {
        jdbc.update("""
            INSERT INTO invoice_projection
                (source_event_id, order_id, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """, eventId, orderId, OffsetDateTime.now(ZoneOffset.UTC));
    }
}
```

`ON CONFLICT ... DO NOTHING` is **PostgreSQL** syntax for this example. Other databases require an equivalent UPSERT or transaction-safe unique constraint handling. Never replace `ON CONFLICT` with a `SELECT` check followed by `INSERT` lacking a unique constraint, because two concurrent attempts can both see "not found."

File `billing/internal/BillingOnOrderPlaced.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BillingOnOrderPlaced {

    private final InvoiceProjection projection;

    BillingOnOrderPlaced(InvoiceProjection projection) {
        this.projection = projection;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        projection.createOnce(event.eventId(), event.orderId());
        // Method returns normally once DB accepts writing the projection.
    }
}
```

This illustrates a well-defined task that can be safely repeated. The listener does not call `order`'s internal repository; it references only `OrderPlaced` in the source module's **public API**.

**Success path:** `order` transaction commits → listener triggers → PostgreSQL inserts projection or recognizes event already handled → listener returns normally → publication is marked completed per configuration.

**Failure path:** PostgreSQL is unreachable or SQL throws an exception → listener does not complete normally → publication cannot be considered completed; system can resubmit per policy. Investigate if the listener repeatedly fails due to data or incompatible schemas.

### 7.5. Enabling scheduling when retention is needed

File `ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

`@EnableScheduling` supports the retention cleanup job in Section 8; it **does not automatically enable publication resubmission** and must not be mistaken for proof that framework staleness checks are configured.

## 8. Managing completed records

Spring Modulith provides the `CompletedEventPublications` API in `spring-modulith-events-api`, typically available when using a suitable registry starter. Two common methods:

- `findAll()`: inspect retained completed publications.
- `deletePublicationsOlderThan(Duration)`: delete completed publications whose **completion date** is older than the specified duration.

### 8.1. Scheduled cleanup job for old completed records per policy

Example policy of **30 days after completion**, running daily at 03:00 UTC:

```java
package com.example.shop;

import java.time.Duration;
import org.springframework.modulith.events.CompletedEventPublications;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class CompletedPublicationCleanup {

    private final CompletedEventPublications completed;

    CompletedPublicationCleanup(CompletedEventPublications completed) {
        this.completed = completed;
    }

    @Scheduled(cron = "0 0 3 * * *", zone = "UTC")
    void deleteOldCompletedPublications() {
        completed.deletePublicationsOlderThan(Duration.ofDays(30));
    }
}
```

This method acts on completed publications retained under `UPDATE` or `ARCHIVE`. With `DELETE`, completed entries are removed immediately, so this cleanup generally finds nothing to delete.

**Before deploying to production**, define real retention windows, audit interactions, backup procedures, incident investigation windows, and sensitive-data policies. Multiple instances running `@Scheduled` could execute cleanup concurrently; coordinate with a single-runner job or distributed lock suited to your system.

### 8.2. Completion date differs from publication date

A publication emitted on day 1 might only succeed on day 10 after failures and retries. If retention is **30 days after completion**, the clock starts on **day 10**, not day 1. `CompletedEventPublications.deletePublicationsOlderThan(Duration)` evaluates the completion date per this API.

Never use "published more than 30 days ago" to purge **incomplete/failed** publications, as that risks deleting unfinished work. Every cleanup job must distinguish **status** and **timestamp type**.

### 8.3. Keeping business auditing independent

The publication registry is event-delivery infrastructure. It does not replace:

- Business logs of finalized orders/invoices.
- Per-consumer idempotency tables.
- Audit trails required for compliance or reconciliation.
- Observability with traces, logs, and metrics carrying their own retention.

If `DELETE` is chosen, completed publication rows disappear, yet essential business records must still persist elsewhere. If `ARCHIVE` is chosen, still define retention and query/backup plans for the archive area.

## 9. When completion is impossible: FAILED, retry, and ABANDONED

Not every publication finishes successfully on the first try:

```text
E-101 → billing publication:
   PUBLISHED → PROCESSING → FAILED → RESUBMITTED → PROCESSING → COMPLETED

E-101 → email publication:
   PUBLISHED → PROCESSING → FAILED → ABANDONED (2.2+ if policy allows)
```

### 9.1. Resubmitting failed publications

Since Spring Modulith 2.0, applications can use `FailedEventPublications` with `ResubmissionOptions`. A simple operational example:

```java
package com.example.shop;

import org.springframework.modulith.events.FailedEventPublications;
import org.springframework.modulith.events.ResubmissionOptions;
import org.springframework.stereotype.Component;

@Component
class FailedPublicationRecovery {

    private final FailedEventPublications failed;

    FailedPublicationRecovery(FailedEventPublications failed) {
        this.failed = failed;
    }

    void retryFailed() {
        // Invoke only from a properly rate-limited admin endpoint or job.
        failed.resubmit(ResubmissionOptions.defaults());
    }
}
```

Never call `retryFailed()` inside arbitrary HTTP requests; large failed backlogs can spike load or worsen an outage. In production, tune `ResubmissionOptions` (batch size, max in-flight, min age, filters) to match load capacity and attempt budgets, avoiding infinite loops on permanent errors.

The `IncompleteEventPublications` API remains useful in older releases. However, in Spring Modulith 2.2, that abstraction is marked **deprecated** for future removal. When targeting newer releases, prefer `FailedEventPublications`/`CompletedEventPublications`/`AbandonedEventPublications` as appropriate, and review release notes before upgrading.

### 9.2. Staleness is not enabled by default

Since 2.0, the **Staleness Monitor** can mark publications stuck in `PUBLISHED`, `PROCESSING`, or `RESUBMITTED` past configured durations as `FAILED` for recovery. The thresholds `spring.modulith.events.staleness.published`, `processing`, and `resubmitted` default to zero; if all three stay zero, the monitor does not automatically mark failures.

**Illustrative** configuration example:

```properties
spring.modulith.events.staleness.published=PT10M
spring.modulith.events.staleness.processing=PT30M
spring.modulith.events.staleness.resubmitted=PT10M
spring.modulith.events.staleness.check-interval=PT1M
```

Thresholds must exceed the listener's legitimate runtime. If a listener normally takes 45 minutes and `processing=PT5M` is configured, the monitor may mark it `FAILED` while work is still running; early resubmission risks **concurrent execution** and duplicate side effects.

### 9.3. ABANDONED: intentional abandonment (2.2+)

In Spring Modulith 2.2, an `AbandonPolicy` can transition a failing publication to `ABANDONED` instead of keeping it in the resubmission pool. The framework also provides:

```properties
spring.modulith.events.resubmission.abandon-after-attempts=5
```

This example sets a hypothetical policy limit; **the default is `-1`**, meaning no automatic abandonment by attempt count unless another policy is configured. Abandonment decisions are evaluated when **a listener actually fails**, not applied retroactively to pre-existing `FAILED` records before enabling the setting.

An `ABANDONED` publication does not mean business work finished. Provide investigation, reconciliation, or compensation channels; purge abandoned records only after completing the appropriate operational procedure. `AbandonedEventPublications` (2.2+) supports inspecting and managing them.

## 10. Completion does not equal exactly-once

Suppose a listener calls a payment gateway, the gateway accepts the request, and then the Java process crashes before the registry records completion. When the publication is resubmitted, the payment gateway may receive the request **a second time**.

```mermaid
sequenceDiagram
    participant R as Registry
    participant L as Listener
    participant X as External payment API

    R->>L: Deliver OrderPlaced(E-101)
    L->>X: Request transaction (idempotency key = E-101)
    X-->>L: Accepted and executed
    Note over L,R: Process crashes before completion is recorded
    R->>L: After recovery, redeliver E-101
    L->>X: Retry with the same idempotency key
    X-->>L: Return existing transaction result
    L-->>R: Listener completes, marked completed
```

To handle this safely:

1. **Immutable Event ID:** redelivering the same domain event keeps the same `eventId`.
2. **Consumer idempotency:** check processed status by `(listener, eventId)` or an appropriate business key; use unique constraints/UPSERTs to guard against races.
3. **External side effects:** if the payment/email gateway supports idempotency keys, pass the same key across attempts for the same task; otherwise, build reconciliation.
4. **Atomic completion when possible:** prefer completing within the same transaction as internal database changes; recognize cases that do not share resources.
5. **Bounded retries:** track attempt counts and error timestamps; never resubmit uncontrollably.

The presence of `COMPLETED` is not mathematical proof an external side effect happened strictly once. It proves **infrastructure recorded listener success per the existing contract and transaction**. Exactly-once across two independent systems requires additional mechanisms or explicitly stated boundaries.

### 10.1. A publication can complete while the workflow is still unfinished

The `notification` module might simply insert an `outgoing_email` row into an outbox and return normally. In that case, the publication from `OrderPlaced` to `notification` completed because the listener's job was **enqueuing the email**. Actual SMTP provider acceptance and delivery happen afterward in a separate workflow.

If the listener contract promises "the email was sent," merely enqueueing is not enough. Align event names, listener responsibilities, completion criteria, and business statuses so nothing is misleading.

## 11. Observing the completed lifecycle

The system should expose enough telemetry to know **where publications are backlogged and how they ended**:

| Suggested metric/signal | Question answered | Note |
| --- | --- | --- |
| Count of `PUBLISHED` | How many publications are waiting? | Distinguish normal traffic from stuck work |
| Count of `PROCESSING` | How many listeners are currently running? | Compare against worker capacity and runtime |
| Count of `FAILED` and error age | Are tasks needing recovery? | Alert by age and severity |
| Count of `ABANDONED` (2.2+) | Was any work abandoned? | Requires manual/compensation handling |
| Completion latency | How long from publish to completion? | Use publication/completion dates when persisted |
| Completion attempts | How many tries did the listener need? | Pinpoints failure hotspots |
| Completed/archived growth rate | Is retention keeping storage lean? | Depends on completion mode |
| Cleanup job results | Is it deleting only eligible old completed rows? | Never purge pending work by mistake |
| Serializer errors on recovery | Are legacy events still readable? | Critical after deploys or schema changes |

These are **application observability suggestions**, not a claim that Spring Modulith automatically emits every metric under these exact names. Integrate Micrometer/Actuator, logs, and custom registry queries as supported by your version and deployment.

### 11.1. What should logs contain?

```json
{
  "eventType": "OrderPlaced",
  "eventId": "7cd398a6-1014-4c02-8b7f-896611be9d7b",
  "targetListener": "BillingOnOrderPlaced",
  "publicationId": "b62b01f8-681d-4d6b-a4d1-83a4cd08caaf",
  "status": "COMPLETED",
  "completionAttempts": 2,
  "elapsedMs": 835
}
```

The JSON above is a **hypothetical log structure designed by the development team**; field names and IDs are not a default Spring Modulith log contract. `publicationId` is an infrastructure ID, distinct from the domain event's `eventId`. Include `correlationId` and `causationId` in the **event contract** if end-to-end multi-module tracing is needed.

Never log sensitive payloads or tokens just to investigate completion; log safe IDs and enforce log retention and access controls.

## 12. Testing lifecycle completion

To prove a publication is **genuinely marked completed**, unit-testing a listener alone is insufficient. You need integration tests with real source transactions, a registry backend, and real listeners—especially if configuring `in-listener`/`in-interceptor` or `ARCHIVE`.

### 12.1. Required test matrix

| Scenario | Expectation |
| --- | --- |
| Source transaction commits; listener succeeds | Listener's publication transitions to completed or is handled per mode |
| Source transaction rolls back | No committed publication remains for after-commit delivery |
| Listener throws exception | No false completion; failure/pending-recovery state observable |
| Two listeners receive event; one succeeds, one fails | Only the succeeding listener's publication completes |
| Listener dies mid-processing | Detection/reprocessing works per version, staleness, and recovery policy |
| Retry after transient error | Same event ID; idempotent listener; publication ultimately completes |
| `UPDATE` | Completed entry retained with completion date |
| `DELETE` | Completed entry removed; `CompletedEventPublications` no longer finds it |
| `ARCHIVE` | Completed entry appears in archive and is readable via appropriate abstraction |
| 30-day cleanup | Only sufficiently old completed records are purged |
| `ABANDONED` (2.2+) | Not treated as completed; excluded from automatic resubmission loops |
| After code/serializer upgrade | Legacy publications still deserialize/recover |

**Avoid tests relying solely on fixed `Thread.sleep()`.** Because listeners run asynchronously, wait with a timeout on an observable condition, then inspect both the registry and side effects.

### 12.2. Testing idempotency of the listener's work

Building on the PostgreSQL example in Section 7, a test can **invoke the persistence layer twice directly** for the same event:

```java
package com.example.shop.billing.internal;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class InvoiceProjectionIdempotencyTests {

    @Autowired InvoiceProjection projection;
    @Autowired JdbcTemplate jdbc;

    @Test
    void duplicateEventCreatesOnlyOneProjection() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        projection.createOnce(eventId, orderId);
        projection.createOnce(eventId, orderId);

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM invoice_projection WHERE source_event_id = ?",
                Integer.class, eventId);

        assertEquals(1, count);
    }
}
```

This example requires a **real PostgreSQL/schema/test database** as in Section 7 (Testcontainers can spin up the test environment). It verifies projection idempotency; **it does not yet verify registry completion**.

A second integration test must publish the event **inside a real transaction**, wait for listener completion, and verify outcomes per completion mode. With `UPDATE`, query `CompletedEventPublications.findAll()` to inspect retained completed records; with `DELETE`, rely on side effects, incomplete-publication queries, and suitable logs/telemetry since completed records are deleted.

### 12.3. Verifying atomicity

To test `spring.modulith.events.completion=in-listener` on a supported backend:

1. Induce an error during projection write before listener commit: the projection does not commit and the publication is not marked completed.
2. Test a succeeding listener: projection and completion persist within the same transaction when sharing the configured transaction manager/resource.
3. Induce exceptions or crashes at different boundaries; confirm recovery does not lose work.
4. Repeat with `in-interceptor` to observe the window between listener commit and completion-status commit.

Never simulate crashes by killing processes against a shared database where tests could corrupt vital data; use dedicated test databases and recoverable environments.

## 13. Common design and operational mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `publishEvent()` return means all listeners finished | Misreads post-commit/async processing status | Observe each publication and side effect |
| Marking the entire event complete because one listener succeeded | Drops failing publications of other listeners | Track per target listener |
| Swallowing exceptions after invoice creation fails | Registry may falsely mark completed | Return normally only when work actually succeeds |
| Manually calling `markCompleted` too early | Publication can no longer retry unfinished business work | Let framework manage listener completion |
| Choosing `DELETE` while expecting completed-history queries | No records remain to query | Use `UPDATE`/`ARCHIVE` or separate audit logs |
| Using `UPDATE`/`ARCHIVE` without retention | Registry/archive grows unboundedly | Schedule cleanup by completion date and policy |
| Deleting old publications by publication date | Risks deleting still-pending work | Purge only completed/abandoned per policy |
| Grouping `ABANDONED` into `COMPLETED` | Overstates business completion rates | Keep both states and workflows separate |
| Setting staleness thresholds too short | Resubmits while listener is still legitimately running | Set thresholds above worst-case runtime |
| Enabling startup resubmission across nodes without concurrency checks | Multiple instances compete and duplicate work | Control resubmission, cluster policy, and idempotency |
| Treating the registry as exactly-once for external APIs | Risks duplicate emails/payments | Use idempotency keys, outboxes, or reconciliation |
| Changing classes/serializers making legacy records unreadable | Historical publications cannot be resubmitted | Test backward compatibility against persisted registry data |
| Testing only the listener method and claiming completion | Fails to verify registry and transactions | Write integration tests with DB, commit/rollback, and completion modes |

## 14. Hands-on exercise: completing a publication's lifecycle

**Context:** an ordering application has `order` emitting `OrderPlaced` to `billing` and `notification`. The registry stores publications for each transactional listener. Initially, `billing` succeeds while `notification` fails to send the email.

### Tasks

1. Draw a diagram showing **two publications** of the same event and label each publication's individual state after the initial delivery attempt.
2. Have `billing`'s listener save a projection in the database using `eventId` in a unique key to prevent duplicate records.
3. Enable `completion-mode=update` and verify the succeeded publication has a completion date while the failing one is not marked completed.
4. Use `FailedEventPublications` with an appropriate policy to reprocess `notification`'s publication when the outage is transient.
5. Switch to `completion-mode=delete` and explain why completed history can no longer be queried.
6. Test `completion-mode=archive` in a supporting environment, verifying completed records leave active storage yet remain queryable via the completed abstraction.
7. Propose a retention policy for completed publications (e.g., 30 days) and design a cleanup job that never touches incomplete publications.
8. On Spring Modulith 2.2+, simulate an unrecoverable error and propose how to use `ABANDONED`, alerting, and reconciliation.
9. Explain why "notification publication completed" does not necessarily mean the email reached the recipient's inbox if the listener merely handed the request to an SMTP provider.

### Reference check

After the first pass, you may have `P-billing = COMPLETED` and `P-notification = FAILED`. Only once `notification` retries successfully does its publication reach `COMPLETED`. `UPDATE` retains completed records; `DELETE` deletes them; `ARCHIVE` moves them to archive storage. `ABANDONED` represents a decision to stop retrying, **not** successful completion. One completed publication does not prove the entire order's business workflow has completed.

## 15. Checklist for safely ending the publication lifecycle

- [ ] Clearly define what completion means for **each listener**.
- [ ] Configure Event Publication Registry persistence and source transactions when reliability is required.
- [ ] Know which Spring Modulith version is running: 1.x, 2.0 lifecycle, or 2.2 with `ABANDONED`.
- [ ] Distinguish `PUBLISHED`, `PROCESSING`, `FAILED`, `COMPLETED`, `RESUBMITTED`, and `ABANDONED` where supported.
- [ ] Listeners return normally only when fulfilling their responsibility; exceptions are not swallowed.
- [ ] Choose `completion-mode` (`UPDATE`/`DELETE`/`ARCHIVE`) matching audit and retention needs.
- [ ] Understand `completion=in-listener`/`in-interceptor` and atomicity with real resources.
- [ ] Enforce idempotency by `eventId`/consumer or business key for all repeatable side effects.
- [ ] Bound recovery, staleness, and resubmission; never assume automatic retries are enabled by default.
- [ ] Never treat `ABANDONED` as success; provide dedicated handling and reconciliation.
- [ ] Run retention jobs purging only eligible records using **completion date**.
- [ ] Monitor latency, attempt counts, backlogs, and serialization/replay errors.
- [ ] Cover commit, rollback, listener failure, duplicate delivery, cleanup, and legacy schemas in integration tests.
- [ ] Document the boundary between **publication** completion and **end-to-end business** completion.

**Conclusion:** in Spring Modulith, ending the publication lifecycle means recording that a **specific listener** successfully processed an event and managing the resulting trace afterward. `UPDATE`, `DELETE`, and `ARCHIVE` govern the fate of completed records; `FAILED`/`RESUBMITTED`/`ABANDONED` handle unsuccessful branches by policy. Proper completion design must pair with transactions, idempotency, retries, observability, and retention so application events both reduce module coupling and deliver reliably.

### References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, publication lifecycle, completion modes, and publication management.
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): `spring.modulith.events.completion-mode`, `completion`, staleness, republish, and abandon.
- [Spring Modulith API — CompletedEventPublications](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/CompletedEventPublications.html): `findAll()` and `deletePublicationsOlderThan(Duration)`.
- [Spring Modulith API — FailedEventPublications](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/FailedEventPublications.html): resubmitting failed publications since 2.0.
- [Spring Modulith API — AbandonedEventPublications](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/AbandonedEventPublications.html): inspecting and purging abandoned publications in 2.2+.
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, commit/rollback, and fallback.
