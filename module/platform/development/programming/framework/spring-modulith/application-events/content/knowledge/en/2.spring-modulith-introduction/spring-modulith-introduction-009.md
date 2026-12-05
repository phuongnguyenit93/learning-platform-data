# Module Learning Path

## Goals and How to Study

**Spring Modulith Application Events** is an important part of designing a Spring Boot application as a *modular monolith*: modules are deployed in a single application while staying separated in responsibilities and source-code dependencies. Rather than having one module directly call multiple services in other modules, an **application event** announces a business fact so interested modules can react on their own.

This learning path is designed for the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, with the goal of organizing inter-module communication through application events, reducing coupling, protecting business boundaries, and progressing toward operating reliable event delivery. Topics progress from **publishers, listeners, events, and module boundaries** to **post-commit processing, the Event Publication Registry, retries, idempotency, testing, and observability**.

Upon completion, you should be able to answer and demonstrate with code the following questions on your own:

1. Why should a module publish a business event instead of calling every related module directly?
2. What is the producer responsible for, what is the consumer responsible for, and where should event contracts live so module boundaries are preserved?
3. What is the difference between publishing an event, synchronous processing, post-commit processing, and asynchronous processing?
4. If the database has committed yet a listener fails or the process stops, how is the incomplete work detected and recovered?
5. How do you handle redelivered events without sending duplicate emails or awarding loyalty points multiple times?
6. What tests, logs, metrics, and operational procedures are needed before an event flow can be trusted?

**Study principle:** each stage must produce both a runnable result and an observable failure scenario. Do not stop at memorizing annotations or copying a publish/listen example that only works in the happy path.

## 1. Full Learning Path Map

The stages below follow a dependency order: understand boundaries before defining events; understand transactions before handling durability; understand failures and idempotency before relying on retries.

| Stage | Main Topic | Required Hands-On Deliverable | Level |
| --- | --- | --- | --- |
| **0** | Spring Boot and modular monolith foundations | Sample application with distinguishable business modules | Basic |
| **1** | Naming events and protecting inter-module contracts | Immutable event in the publishing module's public API | Basic |
| **2** | Publisher and listeners | One producer publishes an event, at least two consumers react independently | Basic |
| **3** | Transactions, after commit, async | Tests proving listeners execute only at the right time and demonstrating latency | Intermediate |
| **4** | Event Publication Registry | Persisting incomplete publication records when a listener fails | Intermediate |
| **5** | Retries, idempotency, duplicate handling | Delivering the same event twice while keeping business effects accurate | Intermediate |
| **6** | Structural, transactional, and recovery testing | Valid test suite covering publish, rollback, retry, and module boundaries | Advanced |
| **7** | Logging, metrics, tracing, and operations | Locating failed consumers and backlogged publications by `eventId` | Advanced |
| **8** | Capstone integration exercise | Complete business flow with events, registry, tests, and observability | Capstone |

You can move quickly through stages 0–2 to get familiar with Spring Modulith, but an event flow only achieves **reliability** once stages 3–7 are verified. Each stage defines **prerequisites**, **tasks**, and **pass criteria** to avoid skipping insights that are easy to miss on the happy path.

~~~mermaid
flowchart TD
    A["0. Understand modules and boundaries"] --> B["1. Design event contract"]
    B --> C["2. Producer & consumer"]
    C --> D["3. Transaction & after commit"]
    D --> E["4. Publication registry"]
    E --> F["5. Retry & idempotency"]
    F --> G["6. System testing"]
    G --> H["7. Observability & operations"]
    H --> I["8. Complete capstone"]
~~~

## 2. Running Scenario: An Order Is Paid

Use a simple e-commerce application for practice. Try to keep the same scenario across stages so you can observe how a single design change impacts transactions, listeners, and operations.

| Module | Data and Responsibilities Owned by Module | Reaction When Order Is Paid |
| --- | --- | --- |
| **orders** | Orders, recorded payment status, state transition history | Publishes **OrderPaid** when a valid payment transitions status to PAID |
| **notifications** | Notification requests, content templates, and delivery status | Creates a confirmation notification request |
| **loyalty** | Loyalty points ledger and point-awarding rules | Credits points once for a valid transaction |
| **reporting** | Aggregated data for reporting | Updates revenue metrics from the event |

**Business assumption:** the payment has already been verified by a trusted mechanism before **orders** records PAID; the exercises do not simulate bank transaction verification directly. The same payment reference must not trigger multiple PAID state transitions.

Throughout this learning path, **OrderPaid** is a fact that already happened, not a command telling **loyalty** to award points or **notifications** to send an email. Receiving modules may finish later than the source transaction, so never assume loyalty points and notifications already exist the moment the order API returns success.

## 3. Stage 0 — Foundations Before Using Events

### Prerequisite Knowledge Self-Check

You should understand **Spring Boot**, dependency injection, beans, repositories, transactions with **@Transactional**, database operations, and **JUnit** basics. You should be able to distinguish a committed transaction from a Java method that has merely returned. If anything is unclear, practice writing one service that saves an order successfully and another that throws an exception causing the transaction to roll back before studying events.

For Spring Modulith, distinguish:

- **Application module** is a source-code/business organizational boundary inside an application; it does not have to be a Maven module, Gradle subproject, or separate process.
- **Module public API** holds the types other modules are permitted to reference. Place listeners in the receiving module and let listeners use only the published API of the emitting module.
- **Internal package** holds implementation details; other modules should not import internal entities/repositories/services merely to skip defining a contract.
- **Static dependency** is the receiving module importing a contract; **runtime dependency** is when and how the reaction executes. Events alter these relationships but do not eliminate all dependencies automatically.

Illustrative Java structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPaid.java
│   ├── OrderPaymentService.java
│   └── internal
│       └── ...
├── notifications
│   └── ...
├── loyalty
│   └── ...
└── reporting
    └── ...
~~~

**Tasks:** create a sample Spring Boot application and organize the four modules into packages. Draw the valid dependency direction yourself; explain why **orders** does not need to import **loyalty**. Add Spring Modulith structural verification once the dependencies are in place.

**Pass criteria:** you can identify which module **owns the OrderPaid fact**, which modules only react, and point out an example of an internal-package dependency that must be eliminated.

## 4. Stage 1 — Designing the Event Contract

A good event needs three qualities: **a name accurately expressing the business milestone**, **a sufficient payload without dragging along internal models**, and **a way to identify a single occurrence**.

### Starter Contract Template

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

Keep the event in the **orders** module's public API package; if placed in another package, expose that package via the appropriate Spring Modulith mechanism. A **Record** works well for small, field-immutable payloads. Do not put JPA **Order** entities, **EntityManager**, Spring services, or live stateful objects inside events.

| Design Question | Decision in This Practice |
| --- | --- |
| **What happened?** | A valid payment caused the order to be recorded as PAID |
| **When is the event created?** | When the business state transition is accepted, inside the source transaction |
| **Can one order have multiple events?** | Distinct events such as OrderCreated, OrderPaid, and OrderRefunded can occur; do not use orderId in place of eventId |
| **Why is eventId needed?** | Consumers track and reject duplicate processing of the same occurrence |
| **Why is paymentId needed?** | Producer recognizes already-processed payments; consumers can rely on business identity |
| **Where does sensitive data go?** | Include only needed fields; do not put payment method details or secrets into the payload |

**Tasks:** write the contract and a clear description of each field's meaning. Have a peer act as a consumer and try implementing a listener using only the contract; if they are forced to import an internal entity, revisit your payload or API.

**Pass criteria:** you can explain the difference between an **event** (a fact that happened) and a **command** (a request for another party to perform work), and point out the consequences of changing **OrderPaid**'s meaning without updating consumers.

## 5. Stage 2 — Publishing and Subscribing Within the Same Application

The first goal is having one producer publish an event and multiple consumers receive it independently. The core API is Spring's **ApplicationEventPublisher**.

### Sample Producer

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirmVerifiedPayment(UUID orderId, UUID paymentId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Illustrative domain method: returns true only on a new state transition.
        if (!order.markPaidIfNew(paymentId)) {
            return;
        }

        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                paymentId,
                clock.instant()
        ));
    }
}
~~~

**Order**, **OrderRepository**, and **markPaidIfNew** are domain components you implement yourself; the snippet assumes the repository uses JPA entities managed inside the transaction. In a real application, handling payment callbacks requires authentication and duplicate-request prevention independent of consumer-side event deduplication.

### Sample Consumer

~~~java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderPaid;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOnOrderPaid {

    @EventListener
    void on(OrderPaid event) {
        // Initial step: only log eventId and paymentId to verify event delivery.
        System.out.println("Order paid: " + event.eventId());
    }
}
~~~

First run a **loyalty** consumer and a **notifications** consumer, both using **@EventListener**, to observe one-event-to-many-receivers behavior. **@EventListener** executes synchronously on the publishing thread by default unless configured asynchronously; listeners can run before the source transaction commits. Therefore, at this stage only log and verify delivery—**do not perform irreversible side effects such as sending real emails yet**.

**Tasks:** execute a valid payment request, log `eventId` in the producer and both consumers; add a **reporting** consumer without modifying business logic in **orders**.

**Pass criteria:** you can describe the **publisher → multicaster → listener** flow while proving **orders** does not import concrete consumers.

## 6. Stage 3 — Transactions, After Commit, and Asynchrony

This is the most critical milestone to avoid a common bug: **publishing an event does not mean the transaction has committed**. When the producer calls **publishEvent** inside a transaction, a synchronous **@EventListener** can run before commit, and its exception can affect the source transaction.

For example, if a listener sends an email yet the order transaction rolls back, the customer receives an email for a state that does not exist. To make independent reactions wait until source data is saved successfully, learn transactional listeners.

| Mechanism | When Does It React? | Key Points to Understand |
| --- | --- | --- |
| **@EventListener** | Immediately upon publish by default | Synchronous, potentially inside producer transaction; errors can propagate back to publisher |
| **@TransactionalEventListener(phase = AFTER_COMMIT)** | When the event-publishing transaction commits successfully | Annotation by itself is not async by default and does not create a new transaction |
| **@ApplicationModuleListener** | Spring Modulith convenience annotation: post-commit, async, new transaction | Suited for cross-module consumers; results may appear after the API response |

Migrate **loyalty** to the Spring Modulith pattern:

~~~java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOnOrderPaid {

    private final LoyaltyLedger ledger;

    LoyaltyOnOrderPaid(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.awardOnce(event.eventId(), event.customerId());
    }
}
~~~

**LoyaltyLedger.awardOnce** is an illustrative method you implement yourself. **@ApplicationModuleListener** combines the semantics of a transactional event listener, **@Async**, and a new transaction (**REQUIRES_NEW**). Async and transaction environments must be configured properly for the application and version in use.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders
    participant DB as Database
    participant Loyalty as loyalty listener
    Client->>Orders: confirmVerifiedPayment(...)
    Orders->>DB: Update PAID in T1
    Orders->>Orders: publishEvent(OrderPaid)
    Orders->>DB: Commit T1
    DB-->>Loyalty: Trigger post-commit reaction
    Loyalty->>DB: Record points in T2
    Loyalty-->>Loyalty: Complete
~~~

This is a **logical diagram**; it does not promise the HTTP response returns before the listener is scheduled. The consumer works in a separate transaction; a post-commit consumer failure cannot roll back the already-committed source transaction.

**Mandatory hands-on exercises:**

1. Intentionally roll back the producer transaction after publishing and verify that post-commit listeners **do not award loyalty points**.
2. Let the producer commit and consumer succeed; record exactly when each transaction finishes.
3. Have the consumer throw an exception and observe that source data **remains PAID**.
4. Try publishing outside a transaction; explain why default **@TransactionalEventListener** may not run unless **fallbackExecution** is enabled.
5. Simulate a slow consumer and inspect eventual consistency; do not assume loyalty points must be present immediately in the HTTP response.

**Pass criteria:** you can distinguish four moments—**event publication**, **source commit**, **listener start**, and **consumer effect completion**—and accurately explain rollback cases.

## 7. Stage 4 — Event Publication Registry: Tracking Incomplete Work

After-commit prevents reactions to rolled-back transactions, yet raises a tough question: **what if the source committed and the JVM stops before the consumer runs or marks completion?**

To close this gap, Spring Modulith offers the **Event Publication Registry** to track event emission and completion for supported transactional listeners. When configured with a durable publication repository and appropriate infrastructure, each interested listener can have a publication record to complete. Listener success completes the corresponding publication; incomplete publications require a recovery/resubmission policy.

~~~mermaid
flowchart TD
    A["orders updates state in T1"] --> B["Publish OrderPaid"]
    B --> C["Registry records publication per listener in T1"]
    C --> D{"T1 commits?"}
    D -->|No| E["Roll back data and publication"]
    D -->|Yes| F["Consumer receives after commit"]
    F --> G{"Consumer succeeds?"}
    G -->|Yes| H["Mark publication completed"]
    G -->|No / process stops| I["Incomplete publication"]
    I --> J["Inspect, fix error, and resubmit per policy"]
    J --> F
~~~

The registry **does not automatically turn application events into a cross-process message broker**, nor does merely adding an annotation provide durable storage and infinite automatic retries. You must locate and configure a publication persistence integration matching Spring Modulith and your storage technology (such as JDBC or JPA), verify transaction boundaries, and define a resubmission mechanism for incomplete publications. Resubmission APIs and options can vary across versions, so follow the dependencies and documentation of your chosen release.

**Tasks:**

- Configure durable storage for publications in the sample application.
- Publish an event inside a transaction and verify the publication is saved or rolled back in lockstep with the source transaction.
- Intentionally make **loyalty** fail after commit; verify an incomplete publication exists while **orders** remains PAID.
- Fix the error, trigger recovery according to your configuration, and confirm completion status.
- Restart the application mid-processing to prove the registry survives JVM restarts.

**Pass criteria:** you have database/log evidence for all three cases—**rollback**, **listener completion**, and **listener failure leaving an incomplete publication**—and can explain the recovery path. Testing only that a log line appeared does not prove event durability.

## 8. Stage 5 — Retries and Idempotency: Designing for Redelivered Events

Even after a consumer finishes its side effect, the process may stop **before the registry marks completion**. Upon resubmission, the same event can be redelivered. Designs should target **at-least-once** processing that tolerates repetition, rather than assuming each listener executes exactly once.

### Separating Two Layers of Duplicate Prevention

- **On the producer:** duplicate payment webhooks/callbacks with the same **paymentId** must not trigger a new business state transition. A unique key or transactional logic on payment reference can guard this point.
- **On the consumer:** redelivering the same **eventId** must not apply an effect multiple times, such as awarding points or creating email send requests repeatedly.

An illustrative schema for **loyalty**:

~~~sql
CREATE TABLE loyalty_award (
    award_id       BIGINT PRIMARY KEY,
    event_id       VARCHAR(36) NOT NULL,
    customer_id    VARCHAR(36) NOT NULL,
    points         INTEGER NOT NULL,
    CONSTRAINT uq_loyalty_award_event UNIQUE (event_id)
);
~~~

When implementing **awardOnce**, record processing and update the ledger/points within the **same transaction**. A **unique constraint** is critical because two concurrent executions could both see nothing existing if guarded only by a preceding **SELECT** query.

| Simulated Failure | How Should the Consumer Act? |
| --- | --- |
| Temporary DB connection exhaustion | Throw an appropriate error so the publication is not marked completed and will be reprocessed |
| Duplicate event with same eventId | Skip the already-applied effect and report controlled completion |
| Payload violates business invariant | Log a diagnosable error; do not retry indefinitely on data that waiting cannot fix |
| External API timeout after executing | Risk of duplicate side effect; use an idempotency key or check external state if available |
| Consumer broken for an extended period | Alert on backlogged publications; operators fix the bug and perform bounded resubmission |

**Retries must be bounded and governed by a strategy.** Define attempt limits, backoff delays where appropriate, alerting, remediation steps, and operational escalation once limits are exceeded. Stuck events must remain visible in the system rather than swallowing exceptions and marking fake completions.

For **notifications**, an email accepted by a provider right before a consumer crash may be sent again. Local transactions cannot roll back an already-sent email; if the provider lacks idempotency support, document the limitation, maintain a send-request table, and define a verification workflow.

**Pass criteria:** you deliver the same `eventId` twice—including concurrently—and prove the database records only one valid effect. Then explain why **different eventIds with the same paymentId** still indicate a bug in the producer.

## 9. Stage 6 — Three-Layer Testing

For event-driven systems, **happy-path tests are not enough**. Split testing into three layers to pinpoint whether a bug sits in contracts, consumer business logic, or delivery mechanics.

### Layer A: Structural and Contract Checks

Use Spring Modulith to verify module boundaries, ensuring **loyalty** and **notifications** only reference **orders**' public API.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ShopApplication** is the illustrative main application class; package structure, classpath, and Spring Modulith dependencies must be configured properly.

### Layer B: Producer and Consumer Tests

Spring Modulith provides utilities such as **@ApplicationModuleTest**, **PublishedEvents**, and **Scenario** (depending on installed test dependencies). Verify:

- The producer publishes **OrderPaid** only when state truly transitions to PAID.
- The payload contains valid IDs and timestamps per rules.
- The consumer writes one ledger record upon receiving a valid event.
- The consumer does not duplicate effects when receiving the event again.
- Receiving modules do not depend on internal packages of the publishing module.

### Layer C: Transaction, Registry, and Restart Tests

| Scenario | Passing Indicator |
| --- | --- |
| Producer rolls back after publish | No post-commit reaction; transactional publication is not committed |
| Producer commits | Post-commit listener runs and produces its effect |
| Consumer fails after commit | Producer business state remains committed; incomplete publication can still be identified |
| Resubmit same event | Business effect is not duplicated |
| Restart after commit and before listener finishes | Incomplete publication is detected and can be reprocessed |
| Two consumers, one fails | Possible to tell which listener finished and which needs recovery |

**Testing pitfall:** tests wrapped in a transaction that automatically rolls back at the end usually do not trigger **AFTER_COMMIT** listeners. To verify post-commit behavior, let the transaction genuinely commit in the test scenario. For asynchronous listeners, use timeout-bounded conditional waits (such as **Scenario** helpers) instead of sleeping a fixed number of milliseconds.

**Pass criteria:** an integration test can reproduce a consumer failure and prove the recovery path, rather than merely asserting **ApplicationEventPublisher.publishEvent** was invoked.

## 10. Stage 7 — Observability, Alerting, and Operations

An event-driven module is hard to operate if you only know the producer request succeeded. You must be able to answer **which event**, **which consumer**, **which publication state**, and **which actual business impact**.

| Signal Group | What to Monitor | Operational Question |
| --- | --- | --- |
| **Structured logs** | eventId, eventType, orderId/paymentId, consumer, status, error | "Which listeners did this order reach?" |
| **Metrics** | Incomplete publication count, error count, retries, latency | "Is a backlog growing?" |
| **Publication age** | Elapsed time from publish to completion or currently open | "Which event has been stuck the longest?" |
| **Idempotency** | Duplicate count detected and blocked | "Are retries causing abnormal duplicate volume?" |
| **Tracing/correlation** | Correlation ID linking request, producer, and consumers | "What path did an event take across modules?" |

Do not log payloads containing sensitive payment details or personal data. If logging **paymentId** or **orderId** for tracing, apply proper log access controls and data protection policies.

**Operational drill:**

1. Make the **notifications** consumer throw errors for several delivery attempts.
2. Publish a valid event; inspect publication records to identify the incomplete listener.
3. Observe open publication count and backlog age metrics rising.
4. Fix the root cause; resubmit following your deployed application's procedure.
5. Verify publication status completes, the business effect occurred once, and backlog counts drop.
6. Write a short runbook explaining how to recognize and resolve similar errors.

**Pass criteria:** another person armed only with **eventId** and observability tools can determine why a consumer failed to complete, how to recover, and when retries should stop.

## 11. Stage 8 — Capstone: Completing an OrderPaid Flow

Combine everything you learned into a small deliverable you can demonstrate to a reviewer.

~~~mermaid
flowchart LR
    A["Verified payment input"] --> B["orders records PAID in T1"]
    B --> C["Publish OrderPaid"]
    C --> D["Registry: publication per consumer"]
    D --> E["notifications: create send request"]
    D --> F["loyalty: awardOnce"]
    D --> G["reporting: update metrics"]
    E --> H["Complete or await retry"]
    F --> H
    G --> H
    H --> I["Metrics, logs, resubmit"]
~~~

**Minimum features:**

1. **Producer in orders**: accepts a verified payment transaction, validates the state transition, and publishes **OrderPaid** with an `eventId`.
2. **Three independent consumers**: `notifications` creates a send request, `loyalty` records the points ledger, and `reporting` updates its metrics.
3. **After commit**: consumers produce no side effects if the source transaction rolls back.
4. **Durable registry**: a failing consumer leaves an incomplete publication with a recovery path.
5. **Idempotency**: redelivering the same event produces no duplicate effects.
6. **Tests**: module boundaries, publisher, rollback, listener failure, retry/resubmit, concurrent duplicate race, and restart.
7. **Observability**: exposes errors, backlogged publications, and latency by `eventId`.

**Demo script should have two parts.** The success path shows the producer committing, three consumers handling independently, and all publications completing. The failure path intentionally makes **loyalty** fail after commit: the order stays PAID, `notifications` can complete, while `loyalty`'s publication is detected for reprocessing. Upon recovery, the ledger credits points exactly once.

This provides far stronger architectural evidence than a demo that merely prints "Event received" to the console.

## 12. Suggested Study Schedule

Pacing depends on your existing Java/Spring Boot background; the table below is a **suggested session plan**, not a rigid estimate.

| Session | Focus | End-of-Session Outcome |
| --- | --- | --- |
| **Session 1** | Stages 0–2: boundaries, contract, publisher, two consumers | Working OrderPaid publish and receive flow |
| **Session 2** | Stage 3: transactions, after commit, async | Tests proving rollback and post-commit behavior |
| **Session 3** | Stages 4–5: registry, failures, retries, idempotency | Consumer errors leave traces and redelivery does not duplicate effects |
| **Session 4** | Stages 6–7: testing and observability | Business/delivery test suite and operational runbook |
| **Session 5** | Stage 8: capstone and review | Success, failure, and recovery demo; complete architectural docs |

If short on time, stick to **one continuous practice project** rather than switching examples every session. If you are already comfortable with Spring Boot and transactions, you can condense Stage 0, but never skip module boundary verification.

### Self-Assessment Matrix Before Finishing

| Level | Indicators of Mastery |
| --- | --- |
| **Basic** | Explains producer/consumer roles, creates well-named events, publishes and receives via listeners |
| **Intermediate** | Distinguishes sync/async/after-commit, handles rollbacks, understands eventual consistency |
| **Proficient** | Configures durable registry, verifies incomplete publications and recovery mechanisms |
| **Advanced** | Handles duplicate events with transactional idempotency; includes failure/restart tests and operational observability |
| **Production-Ready** | Explains every failure state in the capstone, knows when **not** to use events, and can review module boundaries |

## 13. Misconceptions to Eliminate Along the Way

| Misconception | What to Remember |
| --- | --- |
| "Once publishEvent returns, all consumers have processed it." | Publishing only dispatches the event; listeners can run after commit and asynchronously. |
| "@EventListener always runs after commit." | By default it can run inside the still-open transaction; use a transactional listener to control timing. |
| "@TransactionalEventListener automatically creates a new transaction." | No. Running after commit and opening a new transaction are two separate decisions. |
| "@ApplicationModuleListener removes all event risks." | It arranges transactions and async execution; durability depends on configured registry/storage/recovery. |
| "With a registry, consumers never receive duplicates." | Retries can redeliver an event; idempotency remains mandatory for once-only side effects. |
| "Internal events mean an inter-process message broker." | Spring application events primarily run within the application process; external integration needs extra design. |
| "Decoupling modules with events means data stays immediately consistent." | After commit, consumers may update later; explicitly model eventual consistency states. |
| "Testing that the publisher was called means testing is complete." | You must test transactions, listeners, failures, registry, duplicates, and recovery. |
| "Event sourcing is the same as Spring application events." | Event sourcing uses events as the data store to rebuild state; inter-module communication events are not implicitly event sourcing. |

## 14. Learning Path Completion Checklist

Check off an item only when you have code or test results proving it.

- [ ] Explain producer, consumer, and module boundary responsibilities.
- [ ] Create a public, immutable, semantically clear **OrderPaid** contract.
- [ ] One producer emits the event; multiple consumers subscribe independently.
- [ ] Demonstrate differences among **@EventListener**, **@TransactionalEventListener**, and **@ApplicationModuleListener**.
- [ ] Write a rollback test proving post-commit side effects do not execute.
- [ ] Configure a durable publication repository and locate incomplete publications.
- [ ] Simulate post-commit failure, resubmit, and restart to verify the recovery path.
- [ ] Design idempotency keys in both producer and consumers; test duplicate and concurrent deliveries.
- [ ] Run module boundary verification with Spring Modulith.
- [ ] Maintain integration tests for failure flows and observe `eventId`, consumer, retries, and latency.
- [ ] Present the capstone covering success, failure, and reprocessing paths.

### Guiding Conclusion

An effective learning sequence for **SPRING_MODULITH_APPLICATION_EVENTS** is **understand modules → design business facts → publish/subscribe → understand transactions → track publications → retry and deduplicate → test → observe operations**. The core value of Spring Modulith application events lies in letting modules collaborate through explicit event contracts while each module retains ownership of its own business logic and data.

The ultimate goal of this path is not merely "being able to emit an event," but **proving what happens during commits, rollbacks, consumer failures, event redeliveries, and process restarts**. Once you can answer those scenarios with code, tests, and observability data, you have the foundation to design reliable inter-module communication in Spring Modulith.
