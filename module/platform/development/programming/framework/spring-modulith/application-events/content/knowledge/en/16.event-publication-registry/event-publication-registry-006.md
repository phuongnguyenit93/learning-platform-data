# Marking Events Completed in the Spring Modulith Event Publication Registry

## 1. What Does "Event Completed" Actually Mean?

In a **modular monolith**, the `order` module may publish `OrderConfirmed` so the `billing` module generates an invoice and the `notification` module prepares an email. With application events, `order` does not have to call beans in the two receiving modules directly. In return, when listeners run asynchronously after commit, the application must know **whether each piece of work succeeded**.

This is the purpose of the **Event Publication Registry** in Spring Modulith: recording event deliveries to managed transactional event listeners and marking a publication **completed** when the target listener succeeds.

Three concepts to distinguish:

- **Domain event:** `OrderConfirmed(E1)` is a business fact produced by `order`.
- **Event publication:** `P1` is the work of delivering E1 to `BillingOnOrderConfirmed`; `P2` is the work of delivering **that same E1** to `NotificationOnOrderConfirmed`.
- **Completion:** an infrastructure state indicating that **one specific listener's publication** was recorded as processed successfully. There is no default "single completion flag for the entire event."

Example:

| Publication | Event | Target Listener | Outcome |
| --- | --- | --- | --- |
| `P1` | `OrderConfirmed(E1)` | `BillingOnOrderConfirmed` | `COMPLETED` |
| `P2` | `OrderConfirmed(E1)` | `NotificationOnOrderConfirmed` | `FAILED` |

Accurate conclusion: **billing completed its publication; notification has not completed**. You cannot answer "all work for E1 is done" knowing only that P1 succeeded.

This lesson belongs to the **Publication Registry** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**: designing inter-module communication with publishers/listeners, protecting business boundaries, post-commit processing, registry persistence, retries, testing, and observability of reliable event delivery. The specific focus here is **when, under what conditions, by what mechanism, and how to verify marking completed**.

> **Foundational Principle:** for ordinary listeners already managed by the Spring Modulith registry, you **do not need to call `markCompleted()` yourself after every handler**. The framework records completion when the listener invocation is deemed successful. What the application must do is design handlers so that "returning successfully" truly means the work within the handler's responsibility finished.

## 2. Viewing the Publication Lifecycle Accurately

A publication can follow this flow:

```mermaid
flowchart TD
    A["Publisher opens source transaction"] --> B["Persist business data"]
    B --> C["publishEvent(OrderConfirmed)"]
    C --> D["Registry records publications<br/>for each transactional listener"]
    D --> E{"Source transaction"}
    E -->|"ROLLBACK"| X["Publications are not committed<br/>with source transaction"]
    E -->|"COMMIT"| F["Post-commit listeners triggered"]
    F --> G["Listener executes its work"]
    G --> H{"Listener succeeds?"}
    H -->|"Yes"| I["Mark COMPLETED<br/>per completion policy"]
    H -->|"No"| J["Do not record successful completion<br/>needs recovery"]
```

In Spring Modulith, the registry hooks into Spring Framework's event publication mechanism. When an event is emitted, it identifies **eligible transactional listeners** and persists corresponding publications inside the source transaction. Each managed listener has an interceptor/advice to mark success or handle failure according to the version in use.

Without registry persistence, `ApplicationEventPublisher.publishEvent(...)` **does not automatically become a durable queue**. If the application stops after commit before async listeners process, there is no basis to claim the work will be recovered.

### 2.1. Four Milestones That Must Not Be Collapsed Into One

| Milestone | What Is Known | What Is **Not Yet** Guaranteed |
| --- | --- | --- |
| `publishEvent(...)` called | Publisher emitted the event inside the JVM | Source data committed; consumers ran |
| Source transaction commits | Source changes locked in; publications may persist durably with source | Consumers finished |
| Listener started | An attempt to process the publication began | Side effect succeeded |
| Completion persisted | Infrastructure recorded listener succeeded per contract | Whole business workflow, e.g., email reached inbox |

In particular, `publishEvent(...)` usually returns before `@ApplicationModuleListener` finishes because this listener runs asynchronously after commit. You cannot infer "event completed" from a single "event published" log line.

### 2.2. Which Listeners Are Tracked by the Registry?

By default, Spring Modulith considers listeners (including meta-annotations) using `@TransactionalEventListener`. `@ApplicationModuleListener` is a convenience annotation composed of a post-commit transactional listener, asynchronous execution, and a separate transaction. Thus this listener type usually falls within registry scope.

The property `spring.modulith.events.registry-trigger-annotation` allows customizing the annotation set that triggers publication registration. If configuration excludes a handler, that handler **is not tracked** like other eligible listeners.

A plain `@EventListener` does not carry the same "durable post-commit publication" semantics as `@ApplicationModuleListener`. To choose accurately, always verify the annotation, registry configuration, source transaction, and persistence backend.

## 3. Actual Conditions for Automatically Marking COMPLETED

For a transactional listener managed by Spring Modulith, the typical flow is:

1. The framework identifies the specific publication based on event and listener target.
2. The listener is invoked in its configured phase/transaction.
3. Handler logic runs; if it finishes normally per the interception mechanism, the framework marks the publication completed.
4. If an error is detected, **the publication must not be considered completed**; it retains eligibility for reprocessing depending on state and recovery policy.

### 3.1. Technical Success Differs from Business Success

Suppose a handler's job is **saving an email-sending request into an outbox**:

```java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    emailOutbox.queueOnce(event.eventId(), event.orderId());
}
```

When `queueOnce(...)` commits successfully, the publication can be marked completed. **This only means the email request was queued**, not that the SMTP provider accepted the email or the recipient opened it.

If a listener promises "payment succeeded" yet only calls an external API without checking the outcome, returning normally can still make the registry record completed **in contradiction to business meaning**. Define the handler's exact completion criteria and only let the method return normally when those criteria are met.

### 3.2. Anti-Pattern: Swallowing Exceptions

```java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        invoiceService.issueInvoice(event.orderId());
    } catch (RuntimeException failure) {
        log.error("Invoice failed", failure);
        // Wrong if business work did not succeed yet method returns normally.
    }
}
```

Because the handler no longer throws an exception, the framework may conclude **the listener succeeded** and mark the publication completed. Then the work can drop out of the retry set.

Proper handling:

- Transient infrastructure errors such as database timeouts → let the exception propagate, or throw an appropriate exception after logging; have a separate recovery mechanism.
- Valid business outcomes such as "no invoice needed for a free order" → record that as a **valid handler contract decision** and return successfully.
- Business errors unfixable by retries → model rejection/compensation state or escalate to manual intervention; do not loop retries infinitely without a policy.

## 4. Example: One Event Received by Two Modules

```mermaid
flowchart LR
    O["order<br/>OrderConfirmed E1"] --> B["billing listener<br/>Publication P1"]
    O --> N["notification listener<br/>Publication P2"]
    B --> C["Invoice projection<br/>COMPLETED"]
    N --> F["Email outbox error<br/>FAILED"]
```

This **fan-out** pattern is common. Each listener has:

- Its own **target** identifier.
- Its own publication state and attempt count.
- Its own execution transaction if using `@ApplicationModuleListener`.
- Different completion criteria: `billing` writes an invoice projection; `notification` writes an email outbox entry.

The system can resubmit P2 **without recreating a new domain event E1**. Event E1 must keep the same `eventId`; replaying E1 does not mean re-executing the entire original HTTP request.

### 4.1. Distinguishing the IDs

| Identifier | Owner | Purpose |
| --- | --- | --- |
| `orderId` | `order` domain | Identifies the order |
| `eventId` | Domain event contract | Distinguishes new domain events and identifies redeliveries |
| `publicationId` | Registry persistence | Distinguishes one event delivery to one listener |
| `targetIdentifier` | Infrastructure/listener | Identifies the target listener to process the publication |
| `correlationId` | Application-designed event/workflow metadata | Groups events belonging to the same workflow |

One `OrderConfirmed(E1)` can have **two distinct publication IDs**. Therefore, never substitute `publicationId` for `eventId` in the business contract, and do not treat `eventId` as the unique ID of a publication.

## 5. Publication States and Terminal Branches

Spring Modulith **2.0+** introduced `EventPublication.Status` to describe lifecycle states; **2.2+** added `ABANDONED`. If your project runs 1.x, APIs and status models may differ; do not blindly map all 2.x status names onto an older version's database.

| Status | Meaning | Successfully Finished? |
| --- | --- | --- |
| `PUBLISHED` | Publication registered, waiting/preparing to process | Not yet |
| `PROCESSING` | Listener started a processing attempt | Not yet |
| `COMPLETED` | Listener succeeded and completion recorded per policy | **Yes**, within listener scope |
| `FAILED` | Attempt failed or staleness monitor marked it stuck | Not yet |
| `RESUBMITTED` | Failed publication sent back into reprocessing | Not yet |
| `ABANDONED` *(2.2+)* | Publication abandoned by policy, no longer routinely resubmitted | **No**; simply a decision to stop retrying |

```mermaid
stateDiagram-v2
    [*] --> PUBLISHED
    PUBLISHED --> PROCESSING: Start listener
    PROCESSING --> COMPLETED: Success
    PROCESSING --> FAILED: Exception
    FAILED --> RESUBMITTED: Recovery / retry
    RESUBMITTED --> PROCESSING: Start new attempt
    FAILED --> ABANDONED: Abandon policy (2.2+)
    PROCESSING --> FAILED: Staleness (if enabled)
    PUBLISHED --> FAILED: Staleness (if enabled)
```

This is a conceptual diagram; individual transitions depend on version, backend, and configuration. `ABANDONED` is **not** a synonym for `COMPLETED`. If a publication can no longer be processed, you need an investigation/compensation workflow and a recorded trail of the decision to stop retrying.

### 5.1. After COMPLETED Is Recorded, Does the Record Still Exist?

**Not necessarily.** `COMPLETED` expresses the listener's logical outcome, while **completion mode** dictates whether the registry updates, deletes, or archives the record. Hence a completed publication may no longer be found in the active table.

Details of the three modes are in Section 10. Do not use "publication record is gone" to conclude "it succeeded"; it could be `DELETE` mode, retention cleanup, a storage error, or simply that the listener was outside registry scope.

## 6. Preparing a Spring Boot and JDBC Registry Example

Suppose a Spring Boot application has three modules as direct subpackages:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── order/
│   ├── OrderConfirmed.java              [public event API]
│   └── OrderManagement.java             [publisher]
├── billing/
│   └── internal/
│       └── BillingOnOrderConfirmed.java [listener]
└── notification/
    └── internal/
        └── EmailOnOrderConfirmed.java   [listener]
```

`OrderConfirmed` is the `order` module's API; `billing` and `notification` may import public types from this root package. Receiving modules must not import repositories/entities in `order.internal`. You can run `ApplicationModules.verify()` to enforce boundaries.

### 6.1. Dependencies

Gradle example (dependency versions must be managed via BOM or a compatible Spring Boot/Spring Modulith setup):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    implementation 'org.springframework.modulith:spring-modulith-events-api'

    runtimeOnly 'org.postgresql:postgresql'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.awaitility:awaitility'
}
```

The Spring Modulith JDBC starter provides Event Publication Registry persistence over JDBC once required components are configured. The project must have a datasource, transaction manager, suitable serializer, and version-compatible publication schema (JDBC schema initialization defaults depend on deployment properties/configuration). Never invent an "event_publication" table by guesswork and treat it as the framework's official schema.

File `ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 6.2. Domain Tables Used to Demonstrate Side Effects

The SQL below shows **illustrative business tables only**, **not the registry schema**:

```sql
CREATE TABLE shop_order (
    id UUID PRIMARY KEY,
    state VARCHAR(40) NOT NULL
);

CREATE TABLE invoice_projection (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE email_outbox (
    source_event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    state VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
```

`source_event_id` is the `eventId` of the domain event processed by the listener. The `PRIMARY KEY` prevents the same listener from creating duplicate work when receiving the same event again. This is **application-level** idempotency, separate from completion status in the registry.

The example uses PostgreSQL `ON CONFLICT`; other DBMSs require an equivalent UPSERT/unique constraint mechanism.

## 7. Publisher: Emit Events Only Inside the Source Transaction

File `src/main/java/com/example/shop/order/OrderConfirmed.java`:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderConfirmed(UUID eventId, UUID orderId) {}
```

File `src/main/java/com/example/shop/order/OrderManagement.java`:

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
    public OrderConfirmed confirmOrder(UUID orderId) {
        jdbc.update(
                "INSERT INTO shop_order (id, state) VALUES (?, ?)",
                orderId, "CONFIRMED");

        var event = new OrderConfirmed(UUID.randomUUID(), orderId);
        events.publishEvent(event);

        return event;
    }
}
```

Execution path:

1. `confirmOrder(...)` is invoked through a Spring bean proxy so a transaction is actually opened.
2. The `INSERT` and recording publications for transactional listeners share the source transaction in a properly configured registry setup.
3. If the source transaction rolls back, corresponding publications are not committed either; `AFTER_COMMIT` listeners do not run as they would on a successful commit.
4. On commit, `@ApplicationModuleListener` handlers can run after commit and close out their own publications upon completion.

**Key takeaway:** the method returns `OrderConfirmed` only so tests can easily trace the event ID. **Returning from the method does not prove listeners completed**, especially since listeners execute asynchronously.

This example does not handle a client resending the request to create **the same order**: that is command API idempotency. Production requires a business key/command ID and dedicated retry rules, rather than relying on an `eventId` generated per call.

## 8. Consumer: Let the Framework Mark Completion Automatically

The two illustrative listeners below perform **independent** tasks for the same `OrderConfirmed`. Each listener returns normally only if its committed work was successfully persisted to the database.

### 8.1. Billing: Write the Invoice Projection

File `src/main/java/com/example/shop/billing/internal/BillingOnOrderConfirmed.java`:

```java
package com.example.shop.billing.internal;

import com.example.shop.order.OrderConfirmed;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BillingOnOrderConfirmed {

    private final JdbcTemplate jdbc;

    BillingOnOrderConfirmed(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        jdbc.update("""
            INSERT INTO invoice_projection
                (source_event_id, order_id, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            OffsetDateTime.now(ZoneOffset.UTC));
    }
}
```

Explanation:

1. `@ApplicationModuleListener` receives `OrderConfirmed` after the source transaction commits.
2. The method executes asynchronously in its own transaction per annotation semantics.
3. UPSERT guards against duplicate delivery: if event `E1` already created a projection, reprocessing inserts no second row.
4. If JDBC throws an error, the exception propagates; completion **must not be recorded as successful**.
5. If the insert succeeds or the record already exists and idempotent handling finishes validly, the method returns normally; the infrastructure marks the publication handled.

**Do not call `registry.markCompleted(...)` inside `on(...)`.** Marking is orchestrated around the listener by Spring Modulith. Calling it early creates a dangerous window where the registry thinks work finished before the database commits.

### 8.2. Notification: Completion Only Means "Email Queued"

File `src/main/java/com/example/shop/notification/internal/EmailOnOrderConfirmed.java`:

```java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderConfirmed;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class EmailOnOrderConfirmed {

    private final JdbcTemplate jdbc;

    EmailOnOrderConfirmed(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        jdbc.update("""
            INSERT INTO email_outbox
                (source_event_id, order_id, state, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (source_event_id) DO NOTHING
            """,
            event.eventId(),
            event.orderId(),
            "PENDING",
            OffsetDateTime.now(ZoneOffset.UTC));
    }
}
```

When this listener completes, what is certain under **the example's contract** is that an outbox record exists or a duplicate run was recognized. **You cannot yet claim the email reached the provider or the inbox.**

If the system must guarantee "email sent," a separate worker must pick up `PENDING` rows, call the provider, update status, and reconcile. That worker has its own transactions, retries, and idempotency. Spring Modulith's Event Publication Registry tracks **event delivery to the listener**, not the entire out-of-JVM email delivery model.

### 8.3. Two Handlers Have Two Independent Outcomes

After `OrderConfirmed(E1)`, you may observe:

```text
TX source: order CONFIRMED, E1 published

Publication P-billing(E1): COMPLETED
  └── invoice_projection written

Publication P-email(E1): FAILED
  └── outbox not yet written; needs retry/investigation
```

Do not re-run `OrderManagement.confirmOrder()` just to retry sending the email. That could emit a new domain event or violate the order's unique key. You must **resubmit the exact failed publication to the exact listener**, preserving event and payload.

## 9. When Is the markCompleted API Used?

Spring Modulith exposes an infrastructure API:

```java
package org.springframework.modulith.events.core;

// Signature simplified for explanation; not the full interface declaration.
interface EventPublicationRegistry {
    void markCompleted(
            Object event,
            PublicationTargetIdentifier targetIdentifier);
}
```

This method tells the registry **which event's publication** is marked completed **for which target listener**. It does not mean "mark everyone receiving this event done." `PublicationTargetIdentifier` is the infrastructure ID of the target listener, distinct from `eventId` and `publicationId`.

### 9.1. Do Not Call Manually in Ordinary Handlers

Code you **should not write**:

```java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    registry.markCompleted(event, someTargetIdentifier); // Unnecessary!
    performBusinessWork(event);                         // May fail afterwards.
}
```

Reason: completion is recorded before `performBusinessWork(...)` achieves its goal. If an error happens later, the publication may lose its chance at normal recovery. Even moving the call to the end of the method is error-prone because the transaction holding the business work **has not necessarily committed yet**.

### 9.2. Advanced Case: Integrating a Custom Completion Mechanism

An infrastructure adapter managing its own lifecycle may need this API, for instance when **not using default advice for delivering a publication** and the application must reflect a confirmed processing outcome. In that case, you must:

- Locate an actually existing publication matching the exact **targetIdentifier**.
- Ensure the business work committed/succeeded under the exact contract and timing.
- Avoid duplicate marking or marking another listener's publication by mistake.
- Control concurrency, retries, transactions, and adapter idempotency.
- Test against **the exact framework/backend version in use**, because the core registry interface is an infrastructure API, not an arbitrary business event model.

Example solely to recognize the call signature:

```java
import org.springframework.modulith.events.core.EventPublicationRegistry;
import org.springframework.modulith.events.core.PublicationTargetIdentifier;

void recordSuccess(
        EventPublicationRegistry registry,
        Object originalEvent,
        String persistedTargetIdentifier) {

    // Apply only inside an adapter actively self-managing completion,
    // AFTER verifying the exact publication and that work succeeded.
    var target = PublicationTargetIdentifier.of(persistedTargetIdentifier);
    registry.markCompleted(originalEvent, target);
}
```

The snippet above **is not a complete handler** and must not be copied into an `@ApplicationModuleListener`. `persistedTargetIdentifier` must be the **actual** value recorded by the registry; never guess it from a class name, bean name, or method name. Fabricating a `targetIdentifier` from `eventId` is wrong because the two IDs serve different roles.

### 9.3. When Building a Custom Event Listener

If you only use `ApplicationEventPublisher` and a synchronous `@EventListener`, never call `markCompleted` without a validly registered publication: not every Spring event has a record in the Event Publication Registry.

With custom integrations, the proper sequence is **register work**, **execute**, **confirm result**, and **mark the exact publication**, with clear agreement on who owns registration and completion. Prefer Spring Modulith's default infrastructure before building a custom replacement.

## 10. Completion Mode: UPDATE, DELETE, and ARCHIVE

Spring Modulith supports configuring:

```properties
spring.modulith.events.completion-mode=update
```

The default is `UPDATE`. Since Spring Modulith **1.3**, `DELETE` and `ARCHIVE` are also available. This decides **how results are stored after the handler succeeds**; it does not alter the business condition for considering a listener completed.

| Completion Mode | What Happens When Completed? | Visible in `CompletedEventPublications.findAll()`? |
| --- | --- | --- |
| `UPDATE` | Updates existing record, sets completion date | Yes, for publications not yet purged by retention |
| `DELETE` | Deletes publication from registry upon completion | No; completed record was deleted |
| `ARCHIVE` | Moves completed record to archive area, sets completion date | Yes, via the corresponding completed abstraction |

### 10.1. UPDATE — Retain History Right Inside the Registry

```properties
spring.modulith.events.completion-mode=update
```

When the listener succeeds, the publication is updated with completion metadata. In systems supporting status (2.0+), `COMPLETED` can be observed. This mode is useful when completed work must be queried and reconciled.

**Risk:** without retention cleanup, completed records grow continuously. Queries, indexes, backups, and registry reads/writes can degrade over time.

### 10.2. DELETE — Keep No Completed Records in the Registry

```properties
spring.modulith.events.completion-mode=delete
```

The registry deletes the record after the listener succeeds, so `CompletedEventPublications.findAll()` can no longer query that history. This is **not** a guarantee that "the event will never run again," nor does it prove exactly-once external side effects.

If long-term business auditing is required alongside `DELETE`, store audit/event history **elsewhere**. Never use "publication not found in DB" to declare success without knowing completion mode and retention.

### 10.3. ARCHIVE — Offload the Active Store While Keeping History

```properties
spring.modulith.events.completion-mode=archive
```

When the listener succeeds, the registry moves the entry to an archive (table/collection/node depending on backend), records the completion date, and removes it from the active store. Completed entries can be read via `CompletedEventPublications` in supported setups.

The archive still requires **retention, indexing, backups, and access policies**. Never assume the archive is a full event-sourcing store or legal audit log. A publication log only describes event delivery to listeners, not every domain state transition.

### 10.4. The ABANDONED Case in Newer Versions

Starting in Spring Modulith 2.2, completion mode also affects how `ABANDONED` publications are stored. This is an **unsuccessful** terminal branch requiring separate management and investigation. Especially with `DELETE`, check expectations around retaining history of abandon decisions: do not assume records always remain for audit.

### 10.5. How to Choose a Mode?

| Requirement | Potentially Suitable Choice | Necessary Addition |
| --- | --- | --- |
| Need to investigate completed publications for a few weeks | `UPDATE` | Purge expired completed records |
| No completed history needed in registry | `DELETE` | Other logs/metrics/audits if needed |
| High completed volume, need longer history retention | `ARCHIVE` | Archive retention and querying |
| Must know which business steps succeeded | Any suitable mode + business audit/state | Registry does not replace domain state |

Thus **marking completed** is a lifecycle decision, whereas **how long to keep completed records** is a retention decision. Never mix the two inside listener logic.

## 11. Completion Timing: Inside the Listener Transaction or After the Listener?

Spring Modulith **2.2** introduced a completion-timing option:

```properties
# Spring Modulith 2.2 default:
spring.modulith.events.completion=in-listener
```

`IN_LISTENER` marks completed **right before the listener transaction commits**, inside the active listener transaction. When business changes and the publication registry share a supported resource/transaction manager, writing the side effect and completion can be **atomic within the same transaction**.

The alternative option:

```properties
spring.modulith.events.completion=in-interceptor
```

`IN_INTERCEPTOR` writes completion in a **separate transaction after the listener and its transaction finish**. This introduces a failure window between committing the business work and committing the completion marker.

| Aspect | `in-listener` | `in-interceptor` |
| --- | --- | --- |
| When is completion written? | Before listener transaction commits | After listener finishes, separate transaction |
| If business and registry share DB/TX | Can commit business work + completion atomically | Two transactions, window in between |
| If writing completion fails | Can cause listener transaction to roll back | Business work may already have committed |
| If process crashes near the end | Smaller risk window when sharing resource | Publication may be redelivered even though business finished |
| Is idempotency still needed? | **Yes** | **Yes** |

### 11.1. Comparison Timeline

```mermaid
sequenceDiagram
    participant R as Publication Registry
    participant L as @ApplicationModuleListener
    participant DB as Shared Database

    Note over R,DB: in-listener (2.2+)
    R->>L: Deliver event
    L->>DB: TX2: write projection
    L->>R: TX2: mark completed before commit
    L->>DB: TX2: COMMIT

    Note over R,DB: in-interceptor
    R->>L: Deliver event
    L->>DB: TX3: write projection and COMMIT
    Note over L,R: May crash before completion
    L->>R: TX4: write completed separately
```

This is an idealized timeline; exact advice order, transaction managers, persistence technology, and version behavior must be verified via integration tests. `in-listener` is only atomic across operations genuinely sharing the same transaction/resource. If the handler calls an external payment gateway or SMTP server, **a local transaction cannot roll back the external action** when registry completion recording fails.

### 11.2. Do Not Confuse Completion Timing with Completion Mode

Two properties serve different roles:

```properties
spring.modulith.events.completion=in-listener
spring.modulith.events.completion-mode=archive
```

- `completion` answers "**when and in which transaction is completion written?**"
- `completion-mode` answers "**after completion, how is the record kept/updated/archived/deleted?**"

They are two orthogonal configuration axes. Values and defaults must be checked against your actual Spring Modulith version; never copy 2.2 properties into a 1.x app without checking compatibility.

## 12. When a Listener Fails: Do Not Mark False Completion

The hardest part of marking events completed is not the API call, but **defining the exact success boundary**, especially since failures can strike at any moment.

### 12.1. Common Failure Windows

| Failure Timing | Source Committed? | Listener Work Committed? | How Should Publication Be Treated? |
| --- | --- | --- | --- |
| Before source transaction commits | No | No | Publication not committed with source |
| After source commit, before listener starts | Yes | No | Remains outstanding; needs recovery mechanism |
| Listener hits SQL error before finishing writes | Yes | No | Not marked completed; retry per policy |
| Listener committed projection, failed separate completion write | Yes | Yes | Risk of retry; handler must be idempotent |
| Listener sent external email then crashed | Yes | Possibly sent | Retry may resend; needs idempotency/reconciliation |
| Listener returns normally after swallowing error | Yes | Possibly not | **Dangerous:** registry may mark false completion |
| Registry completion committed; archived/deleted per mode | Yes | Yes per contract | Observe via abstraction/side effect per mode |

Key point: **never mark completed right when work merely "starts."** If a workflow requires multiple tasks, clarify up to what point the listener commits to completing.

### 12.2. FAILED and RESUBMITTED

Starting in Spring Modulith 2.0, the registry explicitly supports failed publications via `FailedEventPublications` and `ResubmissionOptions`.

Example operational service:

```java
package com.example.shop;

import org.springframework.modulith.events.FailedEventPublications;
import org.springframework.modulith.events.ResubmissionOptions;
import org.springframework.stereotype.Component;

@Component
class PublicationRecovery {

    private final FailedEventPublications failed;

    PublicationRecovery(FailedEventPublications failed) {
        this.failed = failed;
    }

    void retryFailedWithDefaultOptions() {
        // Call only from a rate-limited job/admin workflow.
        failed.resubmit(ResubmissionOptions.defaults());
    }
}
```

This API example is supported in the **2.0+** line. For 1.x, check the appropriate `IncompleteEventPublications` API; do not copy this snippet verbatim on a version without `FailedEventPublications`.

In production, define batch sizes, minimum age, concurrency limits, attempt caps, and error-type filtering. Never call `retryFailedWithDefaultOptions()` on every HTTP request or in an infinite loop; an overloaded database is easily overwhelmed further if resubmissions fire too fast.

### 12.3. Staleness and Mid-Flight Crashes

A process can die while a publication is `PUBLISHED`, `PROCESSING`, or `RESUBMITTED`. In Spring Modulith 2.0+, the **Staleness Monitor** can identify publications stuck too long in those states and transition them to `FAILED` for recovery.

Illustrative configuration example:

```properties
spring.modulith.events.staleness.published=PT10M
spring.modulith.events.staleness.processing=PT30M
spring.modulith.events.staleness.resubmitted=PT10M
spring.modulith.events.staleness.check-interval=PT1M
```

These thresholds are **lesson assumptions**, not universal defaults recommended for every system. Per Spring Modulith 2.0+ documentation, when all three staleness durations remain zero (the default), the monitor does not register a check task.

If valid listener execution time can exceed `processing=PT30M`, marking it stale and resubmitting can cause **two attempts to run concurrently**. Therefore staleness thresholds must be based on load, tail latency, and real listener bounds. Never treat the monitor as a substitute for timeouts, locking, or idempotency.

### 12.4. Permanent Errors and ABANDONED

From Spring Modulith 2.2 onward, the system provides `AbandonPolicy` and the `ABANDONED` status for failed publications that should no longer be retried. Examples: an un-decodable old payload or a consumer reporting an unrecoverable business error.

```properties
# Example attempt-limit policy, not a default:
spring.modulith.events.resubmission.abandon-after-attempts=5
```

In 2.2, the default is `-1`, meaning **no automatic abandoning by attempt count** absent another policy. Abandon decisions in the normal flow are evaluated when a listener actually fails; previously `FAILED` records are not retroactively transitioned just because you changed configuration. Proactive administrative APIs exist to apply policies to old failures when needed, though they must be tightly controlled.

**Never record "succeeded" for ABANDONED.** It is a terminal state caused by a stop-retrying policy and may require operational alerts, manual handling, compensation, or reconciliation.

## 13. Completion and Idempotency Are Two Different Problems

A publication can be redelivered even when the business task already finished, for instance:

```mermaid
sequenceDiagram
    participant R as Registry
    participant L as Billing listener
    participant D as Database

    R->>L: Deliver OrderConfirmed(E1)
    L->>D: INSERT invoice_projection(E1)
    D-->>L: COMMIT succeeded
    Note over L,R: Crash before completion written (in-interceptor)
    R->>L: Recovery: redeliver E1
    L->>D: INSERT ON CONFLICT(E1) DO NOTHING
    D-->>L: Projection exists; no duplicate
    L-->>R: Listener completes successfully
```

**Completion** answers: "has the registry recorded that the consumer finished processing this publication?"  
**Idempotency** answers: "if the same event is redelivered, will the work create duplicate side effects?"

You cannot infer "delivered exactly once" from completion. A registry helps recover uncompleted work, yet does not guarantee **exactly-once** across every side effect outside the JVM.

### 13.1. Designing Deduplication Keys

For each consumer, a commonly used key is:

```text
consumerIdentity + eventId
```

If two consumers exist, each consumer must independently receive the same event E1. Hence deduplicate **per consumer**, never blocking all consumers simply because one consumer already processed E1.

Conceptual marker table example:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When the side effect and marker live in the same DB, place them in the same appropriate transaction. A unique key handles races better than an unconstrained `SELECT` followed by `INSERT`. Using a projection table with a unique `source_event_id` as in Section 8 is another way to express idempotency for a specific task type.

### 13.2. When Side Effects Live Outside the Database

A listener sending an HTTP request to a payment gateway, SMTP provider, or broker can complete the external action right before the process crashes. Even when completion is recorded `in-listener`, the local transaction still cannot roll back the external action that already occurred.

Implementation guidance:

1. Use a stable idempotency key on the target system if supported by the provider.
2. Persist a durable outbox/job inside the local transaction; have a separate worker perform external I/O.
3. Maintain provider reconciliation state to verify outcomes when it is unclear whether a previous call succeeded.
4. Design bounded retries, exponential backoff where appropriate, and a permanent-failure handling path.

Never turn registry status into the single source of truth for a financial transaction or email delivery. The domain needs its own business status/receipts.

## 14. Querying Completed Publications and Data Cleanup

Spring Modulith exposes the `CompletedEventPublications` API (`spring-modulith-events-api` module) to query and delete completed entries retained under policy:

- `findAll()`: returns the set of completed publications.
- `deletePublicationsOlderThan(Duration)`: deletes records whose **completion date** is older than the specified duration threshold.
- `deletePublications(Predicate<EventPublication>)`: filters/deletes completed records by predicate; consider data volume since implementations may filter in memory.

### 14.1. Inspecting Completed Entries by eventId

An illustrative read-only service:

```java
package com.example.shop;

import com.example.shop.order.OrderConfirmed;
import java.util.UUID;
import org.springframework.modulith.events.CompletedEventPublications;
import org.springframework.stereotype.Component;

@Component
class PublicationInspector {

    private final CompletedEventPublications completed;

    PublicationInspector(CompletedEventPublications completed) {
        this.completed = completed;
    }

    long countCompletedFor(UUID eventId) {
        return completed.findAll().stream()
                .map(publication -> publication.getEvent())
                .filter(OrderConfirmed.class::isInstance)
                .map(OrderConfirmed.class::cast)
                .filter(event -> event.eventId().equals(eventId))
                .count();
    }
}
```

With `completion-mode=update` (and before retention cleanup), if **both eligible listeners** in the example completed, `countCompletedFor(E1)` can return `2`. If one listener failed, only the other listener's completed publication appears in the set.

**Scope note:** this is a demo for inspection, not an efficient query for production with millions of publications. `findAll()` may scan a huge number of records. Use dedicated metrics/adapters/queries and restrict access when operating at scale.

### 14.2. Purging Completed Entries After 30 Days

File `src/main/java/com/example/shop/CompletedPublicationCleanup.java`:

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
    void purgeOldCompleted() {
        completed.deletePublicationsOlderThan(Duration.ofDays(30));
    }
}
```

To run the scheduled method, enable scheduling in the app:

```java
@org.springframework.boot.autoconfigure.SpringBootApplication
@org.springframework.scheduling.annotation.EnableScheduling
public class ShopApplication {
    public static void main(String[] args) {
        org.springframework.boot.SpringApplication.run(
                ShopApplication.class, args);
    }
}
```

The `ShopApplication` snippet above is an **alternative version** of the startup class in Section 6; do not create a second class with the same name in the project. Use one of them and add `@EnableScheduling` when jobs are needed.

### 14.3. Purge by Completion Date, Not Publication Date

A publication may be published on day 1 yet complete after retries on day 10. If retention is **30 days after completion**, time counts from day 10, not day 1.

Deleting publications merely because they were "created more than 30 days ago" can wipe out work that is **still FAILED or incomplete**. `CompletedEventPublications.deletePublicationsOlderThan(Duration)` applies specifically to the **completed** set, not a blanket delete of all old publications.

In `DELETE` mode, completed records are deleted right away, so the cleanup job normally finds no completed records to purge. In `ARCHIVE` mode, verify the backend supports purging the archive properly and that retention meets audit needs. In multi-instance deployments, `@Scheduled` can run on multiple nodes; use a job owner, distributed lock, or appropriate scheduling mechanism.

### 14.4. Measuring Completion Latency

While completed records remain stored, duration can be calculated from:

```text
publication.getCompletionDate() - publication.getPublicationDate()
```

The result is **the time from publication registration to recording completion**, including thread wait, execution, failures, and retries. It is not identical to pure listener code runtime or actual end-to-end email delivery SLA.

`EventPublication` also provides `getCompletionAttempts()` and `getLastResubmissionDate()` in Spring Modulith 2.0+ to help investigate attempt counts and the latest retry timestamp.

## 15. Testing Completion with Real Data

A unit test invoking `BillingOnOrderConfirmed.on(event)` directly only proves the method executes; it does not prove the registry registered a publication, the listener ran in the right phase, or completion was persisted. You need integration tests against a Spring context and real persistence backend or suitable test database.

### 15.1. Testing the Success Path with UPDATE Mode

Suppose test PostgreSQL, domain schemas, and the publication registry are configured per earlier examples. File `src/test/java/com/example/shop/PublicationCompletionIntegrationTests.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.awaitility.Awaitility.await;

import com.example.shop.order.OrderConfirmed;
import com.example.shop.order.OrderManagement;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.events.CompletedEventPublications;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@TestPropertySource(properties =
        "spring.modulith.events.completion-mode=update")
class PublicationCompletionIntegrationTests {

    @Autowired OrderManagement orders;
    @Autowired JdbcTemplate jdbc;
    @Autowired CompletedEventPublications completed;

    @Test
    void eachListenerIsMarkedCompletedAfterItsWorkSucceeds() {
        UUID orderId = UUID.randomUUID();
        OrderConfirmed event = orders.confirmOrder(orderId);

        await().atMost(Duration.ofSeconds(20))
                .untilAsserted(() -> {
                    Integer invoices = jdbc.queryForObject("""
                        SELECT COUNT(*) FROM invoice_projection
                        WHERE order_id = ?
                        """, Integer.class, orderId);

                    Integer emails = jdbc.queryForObject("""
                        SELECT COUNT(*) FROM email_outbox
                        WHERE order_id = ? AND state = 'PENDING'
                        """, Integer.class, orderId);

                    long completedCount = completed.findAll().stream()
                            .map(p -> p.getEvent())
                            .filter(OrderConfirmed.class::isInstance)
                            .map(OrderConfirmed.class::cast)
                            .filter(e -> e.eventId().equals(event.eventId()))
                            .count();

                    assertEquals(1, invoices);
                    assertEquals(1, emails);
                    assertEquals(2L, completedCount);
                });
    }
}
```

The test above intentionally **does not** place `@Transactional` on the test method. If Spring Test keeps a transaction open and rolls back at test end, `AFTER_COMMIT` listeners might never be called. The service method opens its own transaction and commits when finished; Awaitility waits for async listeners to reach the expected state.

**Limitation:** the count `2` holds **only when only the two eligible transactional listeners from the example** are registered for `OrderConfirmed`, with no third listener or registry filter excluding one. Do not hardcode that number in an application with additional consumers.

The test also assumes a configured registry persistence and serializer; it requires Spring Boot/Spring Modulith dependency management and a version-matched PostgreSQL schema. Run against an isolated test database (such as Testcontainers); never use a production database.

### 15.2. Testing Failures

To prove a publication **is not falsely completed**, create a test listener that can toggle throwing an exception upon receiving `OrderConfirmed`:

1. Publish inside the source transaction and commit.
2. Make the `notification` listener throw while writing the outbox, while `billing` processes normally.
3. With `UPDATE` mode, verify billing's publication completed while notification's publication **is not in the completed set**.
4. On Spring Modulith 2.0+, inspect the failed publication via the appropriate API. If it is not yet `FAILED` due to a crash simulation, use configured staleness/recovery.
5. Disable fault injection, resubmit the failed publication per policy, wait for notification to finish, and verify the outbox has **only one row**.
6. Redeliver the same `eventId` to confirm idempotency still holds.

To test a process crash **before completion is saved**, you need a database that persists across application restarts. A unit test calling the handler twice cannot simulate transaction/registry recovery.

### 15.3. Testing DELETE and ARCHIVE Modes

With `DELETE`, you cannot assert "completed count equals 2" because completed records are deleted. Expectations:

- Both business side effects exist and are not duplicated.
- Both listeners' publications are no longer outstanding under the appropriate backend mechanism.
- `CompletedEventPublications.findAll()` does not return deleted completed records.

With `ARCHIVE`, verify completed publications appear via the completed abstraction and leave the active table according to the running schema/backend. Switching config in a test **without preparing the matching archive schema** can fail; ensure version-matched migrations or initialization.

### 15.4. Essential Test Matrix

| Scenario | Expectation |
| --- | --- |
| Source transaction rolls back | No committed publication for post-commit listeners to process |
| Listener succeeds | Completion recorded accurately for that listener |
| Two listeners, one fails | Only the succeeding listener's publication completes |
| Handler swallows exception | Test catches "false completion" if real work failed |
| Transient error and resubmit | Same event ID reprocessed; succeeds then completes |
| Crash after business commit, before completion | Duplicate processing produces no duplicate side effects |
| `completion-mode=update` | Completed record retained with completion date |
| `completion-mode=delete` | Completed record deleted; no longer queryable in history |
| `completion-mode=archive` | Completed record moved to archive and remains queryable |
| `completion=in-listener` (2.2+) | Transaction synchronizes work/completion per supported resource |
| `completion=in-interceptor` (2.2+) | Test window where work finished but completion not yet written |
| Registry lacks persistence | Must not claim crash-recovery guarantees |
| Listener outside trigger annotation | No tracked publication appears as for eligible handlers |
| Event contract changes with old publications pending | Historical events can still deserialize/recover |

## 16. Observing Completion in Production

Marking a publication completed is an infrastructure operation; **observability** tells operations where events are stuck and whether SLAs are met.

Signals worth collecting:

| Metric or Signal | Operational Question | What to Distinguish |
| --- | --- | --- |
| Outstanding publications per listener | Which listener still has unfinished work? | Normal backlog vs. stuck |
| Age of oldest uncompleted publication | Is any task breaching SLA? | Publication date vs. completion date |
| `COMPLETED` count/rate | How often does each handler succeed? | DELETE mode may retain no history |
| `FAILED` count and failure age | How many publications need recovery? | Transient errors vs. poison events |
| `RESUBMITTED` count | How many retries occurred? | Retry does not mean a new business event |
| `ABANDONED` count (2.2+) | Which work was abandoned? | **Never** treat as completed |
| Completion latency p50/p95/p99 | How long from publish to completed? | Not just single-attempt handler duration |
| Attempts per publication | How many attempts did a listener need? | Avoid infinite loops |
| Event deserialization failures | Are old events still readable? | Breaking changes when modifying event types/schemas |
| Completed/archived storage growth | Is retention working? | Uncleaned UPDATE/ARCHIVE grows unboundedly |

These metric names are **monitoring suggestions**, not a claim that Spring Modulith exports every metric under those exact names. You can combine Micrometer/Actuator, logging, registry APIs, and persistence backend queries/metrics as needed.

### 16.1. Trace Logging

A custom-designed log entry might look like:

```json
{
  "module": "billing",
  "listener": "BillingOnOrderConfirmed",
  "eventType": "OrderConfirmed",
  "eventId": "a425a017-fd28-4e3d-80e5-94bef2ec8d58",
  "publicationId": "f9f69e9e-13ba-4c8d-b24a-bc06aee6402c",
  "status": "COMPLETED",
  "completionAttempts": 2,
  "completionLatencyMs": 1847
}
```

This is **not a default Spring Modulith log schema**. Fields are populated by the application/observability adapter from valid metadata. `eventId` is the domain event's business ID; `publicationId` is the registry entry's ID, and the two must not be conflated.

### 16.2. Runbook When a Publication Fails to Complete

An investigation procedure can follow these steps:

1. **Verify the source transaction** actually committed. If it rolled back, finding no post-commit publication is normal.
2. **Verify the target listener** is registered and within `registry-trigger-annotation` scope.
3. **Check the registry backend** is enabled, schema/migrations match, and no publication-write errors occurred.
4. **Look up the publication by event/target** and inspect status, registration time, latest attempt time, and attempt count.
5. **Check the listener's actual error:** database, permissions, event serialization, renamed Java class, timeout, or concurrency.
6. **Distinguish retryable errors** from errors requiring compensation or manual handling.
7. **Recover under control**, avoiding mass retry bursts while target resources are still degraded.
8. **Reconcile side effects** before and after retry; verify idempotency.
9. **Verify completion** for the exact target, and document root cause and operational decisions.

Never "quick-fix" by deleting all failed publications or calling `markCompleted()` manually to make a dashboard look good. Both actions can erase tracks of unprocessed work.

## 17. Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Calling `markCompleted()` at the start of a listener | Registry thinks work finished even though side effect may fail | Let the framework mark completion when handler succeeds |
| Swallowing exception and returning normally | False completion; cannot retry on failed state | Let exceptions propagate when handler contract hasn't succeeded |
| Confusing `eventId` with `publicationId` | Broken deduplication/reconciliation | Keep domain event ID separate from registry ID |
| One event has two consumers, observing only one completed | Assumes whole workflow is done | Track each publication/target individually |
| Recording `COMPLETED` when merely starting to send email | Misreports business status | Clarify listener only commits to "email queued" |
| Switching to `DELETE` while still querying completed history | Broken reports because completed rows are deleted | Update queries/retention or use UPDATE/ARCHIVE |
| Choosing `UPDATE` and forgetting cleanup | Registry grows without bound | Schedule cleanup of completed rows by completion date |
| Using different DB transactions and assuming `in-listener` is always atomic | Can lose atomicity between business work and completion | Check resources, transaction managers, outbox |
| Treating completed as exactly-once delivery to external APIs | Crash recovery can still create duplicates | External idempotency keys and reconciliation |
| Re-calling HTTP command instead of resubmitting failed publication | Can create new events/orders | Resubmit the stored event/target |
| Assuming plain `@EventListener` also gets durable registry logging | No tracked publications if outside trigger | Choose proper transactional listener/config |
| Publishing from non-transactional code while expecting after-commit | Listener may not run by default | Place proper transaction boundary |
| Staleness threshold too short | Resubmits while listener is still running | Account for worst-case runtime and use idempotency |
| Enabling unlimited retries on schema errors | Poison events cause load and backlog | Controlled transition to permanent failure / abandon |
| Changing Java event class/package and forgetting old registry data | Old publications fail deserialization during recovery | Test data compatibility and migrations |
| Purging records by publication date instead of completion date | May accidentally delete unfinished work | Use completed API and explicit retention |
| Unit testing plain handler and claiming registry is tested | Misses aspects, transactions, persistence | Integration tests with real commit/rollback and DB |

## 18. Practice Exercise: Marking Completion for Two Independent Listeners

**Context:** application `com.example.booking` has module `reservation` emitting `ReservationConfirmed` to two modules:

- `billing`: writes an invoice projection.
- `email`: writes an email request to an outbox.

The registry is configured with persistence, and both listeners are `@ApplicationModuleListener`.

### Tasks

1. **Distinguish IDs:** create an `eventId` for `ReservationConfirmed`; explain why there are two distinct publication IDs and two distinct target identifiers.
2. **Create source transaction:** `reservation` writes the booking and publishes the event in a `@Transactional` method.
3. **Write billing listener:** use `source_event_id` as a unique key and return normally only when the projection is written or a duplicate run is recognized.
4. **Write email listener:** write the outbox idempotently; do not claim the email was sent just because an outbox row exists.
5. **Happy path:** use `completion-mode=update`, wait for both listeners, and verify there are **two completed publications** for the example event along with both corresponding side effects.
6. **Failure path:** induce a database error for the email listener while keeping billing successful. Prove billing's publication completed while email's **has not completed**.
7. **Recovery:** reprocess the failed email publication via the version-appropriate API. Prove the outbox is not duplicated on redelivery.
8. **Timing:** on Spring Modulith 2.2+, try `in-listener` and `in-interceptor`. Describe the possible crash window and why idempotency is still needed in both modes.
9. **Retention:** switch `completion-mode` to `DELETE` then `ARCHIVE`; adjust test assertions for each mode and verify how completed records are read.
10. **Operations:** design an alert when an email publication remains uncompleted past 5 minutes and a cleanup job purging completed records after 30 days.
11. **Protect module APIs:** confirm `email` and `billing` import only `reservation`'s public event; run `ApplicationModules.verify()` in an architecture test if supported by the environment.
12. **Business outcome:** define separately when a booking is actually paid/emailed and never use publication status as a substitute for domain decisions.

### Guided Solution

```text
ReservationConfirmed E1
    ├── P1 -> BillingListener       COMPLETED
    └── P2 -> EmailListener         FAILED
                                  |
                                  └─ resubmit E1 for EmailListener
                                      -> COMPLETED
```

- `E1.eventId` stays unchanged across every attempt.
- `P1` does not need reprocessing just because P2 failed.
- `P2` completes **when the email listener's contracted work succeeds**, e.g., outbox persistence succeeds; actual email delivery is subsequent work.
- `UPDATE` leaves completed records, `DELETE` deletes completed records, `ARCHIVE` moves them to archive.
- If a listener throws an error, the publication is not marked completed as a successful run.
- If an attempt created a side effect before crashing, the unique key keeps the next attempt from inserting a duplicate row.

## 19. Pre-Production Checklist

- [ ] Defined **what each listener commits to completing**?
- [ ] Properly distinguished domain `eventId`, `publicationId`, and `targetIdentifier`?
- [ ] Publisher emits events inside a valid source transaction?
- [ ] Event Publication Registry persistence and schema match the running version?
- [ ] Listeners fall within the registry trigger annotation scope?
- [ ] Listeners use `@ApplicationModuleListener`/`@TransactionalEventListener` with the right transaction phase?
- [ ] No early or manual `markCompleted(...)` calls in standard handlers?
- [ ] Handlers let exceptions propagate when contracted work has not succeeded?
- [ ] Checked whether writing business side effects and completion is resource-atomic?
- [ ] Explicitly selected `completion-mode=update/delete/archive` per retention/audit needs?
- [ ] If using Spring Modulith 2.2+, understand `completion=in-listener/in-interceptor`?
- [ ] Idempotency in place for retries and concurrent competing attempts?
- [ ] Recovery plan exists for `FAILED`/stale publications and a separate workflow for `ABANDONED`?
- [ ] Monitoring covers backlog, oldest outstanding, attempts, completion latency, and serialization errors?
- [ ] Cleanup plan purges completed records by **completion date** without accidentally deleting incomplete ones?
- [ ] Tests cover commit, rollback, failure, redelivery, completion modes, and restart?
- [ ] Never equating "publication completed" with "business workflow completed" or "exactly-once external delivery"?

**Conclusion:** **marking an event completed** in Spring Modulith is more accurately **marking an event publication corresponding to one listener as completed**. The framework performs the action automatically when a managed transactional listener finishes successfully. The application's job is to ensure handler contracts are accurate, exceptions represent real failures, side effects are idempotent, and transactions and persistence remain consistent. Completion mode and completion timing decide how and when results are stored; retries, observability, and retention sustain reliability under failures and long-term operation.

### References

- [Spring Modulith 2.2 Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): registry, completion, state machine, resubmission, and storage.
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html): `completion-mode`, `completion`, staleness, and registry trigger.
- [Spring Modulith API — EventPublicationRegistry](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/events/core/EventPublicationRegistry.html): `markCompleted(event, targetIdentifier)` and registry operations.
- [Spring Modulith API — CompletedEventPublications](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/events/CompletedEventPublications.html): `findAll()`, `deletePublicationsOlderThan(Duration)`, and maintenance.
- [Spring Modulith API — CompletionTiming](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/events/support/CompletionTiming.html): `IN_LISTENER` and `IN_INTERCEPTOR`.
- [Spring Modulith API — FailedEventPublications](https://docs.spring.io/spring-modulith/docs/2.2.0/api/org/springframework/modulith/events/FailedEventPublications.html): recovery/resubmission of failed publications.
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` phases and source transactions.
