# Limits of Runtime Observability for Business Correctness

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **an observable system** from **a system that correctly enforces business rules**.
- State what the module graph, Spring Boot Actuator, metrics, logs, distributed tracing, and context propagation can and cannot prove.
- Recognize scenarios where all traces appear successful yet order, payment, or inventory data is still wrong.
- Design a combined verification strategy: module boundaries, business tests, data constraints, idempotent event consumers, reconciliation, and runtime observability.

**Context:** This module uses Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application. Module graphs, Actuator, event metrics, tracing, and context propagation are highly valuable tools for verifying architecture and diagnosing operations. However, each tool provides only one specific type of evidence; none of them inherently understands the system's full business rules.

## 1. Three Distinct Questions Often Lumped Into One

Suppose an e-commerce application is organized into application modules:

- **orders:** manages orders and processing states;
- **payments:** receives and records payment outcomes;
- **inventory:** manages stock reservations and deductions;
- **fulfillment:** hands orders over for shipping.

The team may ask three questions:

| Question | Appropriate Evidence | Example |
| --- | --- | --- |
| **Does the architecture match the designed boundaries?** | Module definitions, dependency analysis, module graph checks | The `orders` module does not directly access internal classes of `inventory`. |
| **Are components actually running and interacting as expected?** | Actuator, logs, metrics, traces, cross-context correlation info | Payment event was published; inventory consumer was invoked; latency rose under high load. |
| **Is the business outcome correct?** | Domain invariants, committed data state, tests, reconciliation | Each valid payment is recorded exactly once; an order is never shipped before prerequisites are met. |

A trace showing successful spans can answer the second question, yet **is insufficient to answer the third**. Similarly, a module graph with no dependency cycles supports the first question, yet does not confirm recorded monetary amounts are accurate.

Separating these three kinds of evidence prevents two false conclusions:

1. **No error detected** does not mean **no error exists**.
2. **A flow completing successfully** does not mean **all business invariants were preserved**.

## 2. What Does Runtime Observability Actually Tell Us?

In Spring Boot and Spring Modulith, runtime observability can combine multiple sources. Each source means something different:

| Observability Source | What Can Be Concluded When Data Is Reliable | What Cannot Be Concluded Alone |
| --- | --- | --- |
| **Module graph / module docs** | Module structure and dependencies detected from source code and config in the analyzed version. | The actual runtime sequence of all requests; whether billing, ordering, or refund rules are right. |
| **Spring Boot Actuator** | Health and operational metadata configured for exposure; application module info if the corresponding integration is enabled. | That all business transactions are valid simply because the application reports healthy. |
| **Logs** | Events the program explicitly logged, with timestamps and available context. | That a "success" log line corresponds to a committed data change, or that no events were dropped. |
| **Metrics** | Counts, rates, durations, and trends according to defined measurements. | Exact counts of unique business entities when retries, duplicates, rollbacks, or telemetry drops occur. |
| **Tracing / spans** | Instrumented execution steps, parent–child or link relationships, and their durations. | Uninstrumented flows, data consistency, or the correctness of a business calculation. |
| **Context propagation** | Helps maintain trace/correlation context across thread, executor, or messaging boundaries when properly configured. | That two operations sharing a trace ID necessarily produced a valid business outcome, or that context crosses every boundary. |
| **Event publication tracking** | Publications recorded by the tracking mechanism and listener completion status within the guarantees of the configuration. | That external side effects occurred exactly once or that duplicate consumer executions are always safe. |

These sources are invaluable for **diagnosis, investigation, and hypothesis testing**. They are not an automatic "business correctness verifier."

### 2.1. The Module Graph Verifies Static Architecture, Not Logic

Spring Modulith recognizes application modules from application structure and module configuration rules. You can use the dependency verification API in an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void modulesObeyDeclaredBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

In this example, **ShopApplication** is the application class of the sample project. This check catches boundary violations recognized by Spring Modulith, such as disallowed dependencies between modules. Module documentation or diagrams help readers inspect the layout and declared integration points.

However, the following code can live cleanly inside the **payments** module without violating any structural rule:

~~~java
// Example business bug: accidentally multiplying by 100 instead of 1000.
long amountInMinorUnit = amountInMajorUnit * 100;
~~~

A valid module graph cannot catch a currency unit conversion bug. Nor does it prove concurrency safety, discount rules, or refund eligibility satisfy domain requirements.

### 2.2. "Healthy" Is an Operational Condition, Not a Business Certification

Actuator can publish health, metrics, and other enabled endpoint information. Depending on dependencies and configuration, Spring Modulith also surfaces application module details at runtime.

Example: the application reports healthy because the database is reachable, the JVM is running, and downstream connections respond. Meanwhile, an order might transition to **SHIPPED** before stock reservation is confirmed. That violates order-processing policy even though every health indicator is green.

Therefore, a health indicator should only be interpreted as stating what its check actually evaluates—such as "the database is reachable"—never "all orders are valid."

## 3. End-to-End Example: Payment Succeeded, Yet the Order Is Still Wrong

Suppose the system has these business rules:

1. **R1 — No duplicate recording:** A payment event from the provider is processed into a single business record, even if the webhook is redelivered.
2. **R2 — Shipping precondition:** For prepaid orders, transitioning to **READY_TO_SHIP** is allowed only after payment is confirmed and required stock has been successfully reserved.
3. **R3 — No double stock deduction:** Retrying the same stock-reservation command must not deduct available quantity a second time.
4. **R4 — Controlled failure handling:** When payment succeeds but stock reservation fails, the system must transition to a resolution state and execute the defined refund or compensation policy.

A message flow might look like this:

~~~mermaid
flowchart LR
    O["orders: create order"] -->|"OrderPlaced"| P["payments: process payment"]
    P -->|"PaymentCaptured"| O
    O -->|"ReserveStock"| I["inventory: reserve stock"]
    I -->|"StockReserved / StockRejected"| O
    O -->|"Only when condition R2 is met"| F["fulfillment: prepare shipment"]
~~~

This is an illustrative flow; details of who publishes events or calls APIs can vary by design. Arrows merely depict interaction, without implying a shared transaction across modules or external systems.

### 3.1. A Sequence of Signals That Looks "All Green"

| Time | What Is Observed | What Might Actually Be Happening |
| --- | --- | --- |
| T0 | Trace of order-creation API shows HTTP 200. | The order was created successfully; says nothing yet about payment or stock. |
| T1 | Payment webhook handler span finishes without error. | The consumer received the event; the DB transaction may not have committed or deduplication logic may be flawed. |
| T2 | Metrics increment the "payment processed" counter. | The same webhook was delivered twice and the counter incremented twice. |
| T3 | Span dispatching the stock-reservation command shows success. | Dispatch succeeded, while stock reservation runs asynchronously and may fail later. |
| T4 | Actuator still reports the application healthy. | The order transitioned to **READY_TO_SHIP** before inventory confirmed the reservation. |

All technical signals listed above **can be completely accurate by their own definitions**. Yet the business outcome still violates R1 or R2.

### 3.2. Two Histories That Produce Nearly Identical Traces

Consider logs and traces showing two invocations of the **PaymentCaptured** handler, each taking 15 ms.

- **History A:** The handler receives a duplicate event, recognizes the already-processed **eventId**, and ignores the second mutation. Only one receipt and one order update exist.
- **History B:** The handler lacks idempotency; the same event produces two receipts and credits the amount twice.

If only a span named "handlePayment" and status "OK" are recorded, both histories can look identical. Distinguishing them requires inspecting idempotency logic, storage uniqueness constraints, and post-commit data evidence.

## 4. Fundamental Limits of Metrics, Traces, and Context

### 4.1. Observability Data Does Not Cover Every Execution

Not every code branch is instrumented; not every span is collected. A system may apply sampling, storage caps, batching, or filtering to control observability cost. Logs can be lost due to sudden process termination or collector pipeline failures.

Consequently, **not seeing an error in traces** only means that error did not appear in the traces you happen to have. You cannot infer that no error exists. Even with 100% request capture, traces still do not cover data constraint defects or unexercised code paths.

During an investigation, ask: "Where was this signal emitted, could it have been sampled or dropped, and which operations does it actually represent?"

### 4.2. Spans Finish Before or Differently from Transaction Commit

A method can return normally while an enclosing transaction later rolls back. A span recording "repository call succeeded" does not prove the final state was committed. With asynchronous execution, the event publisher's span may even finish before the consumer completes processing.

In particular, distinguish:

- **Accepted:** the system received the request or event.
- **Processed:** a handler ran and reported an outcome by its criteria.
- **Committed:** the required state was committed to the authoritative store.
- **Business completed:** all business preconditions to declare completion have been satisfied.

These four moments do not necessarily coincide.

### 4.3. Retries, Duplicates, and Asynchrony Break Naive Counting

In event-driven communication models, an event can be redelivered due to network errors, timeouts, restarts, or retries. Spring Modulith's Event Publication Registry helps track publications and supports reprocessing incomplete publications within the capabilities and configuration in use; that **does not automatically make every business side effect and external system call exactly-once**.

For example, a handler sends a capture request to a payment gateway, and the process crashes before marking the work processed. On retry, the second call may charge again if an idempotency key or gateway reconciliation is missing. Counting emitted events, incoming callbacks, or completed spans does not solve this problem.

Protecting a no-duplicate-recording rule requires designing an **idempotent consumer**, storage constraints such as **UNIQUE(provider_event_id)**, proper transactions, and concurrency handling. Checking "does it already exist?" before inserting **is insufficient** when two consumers run concurrently; database constraints or atomic operations are the final line of defense.

### 4.4. A Broken Trace Context Does Not Mean Broken Business Processing

Trace context can be lost when crossing an **Executor**, a new thread, a message queue, or a library lacking propagation support. When that happens, a single business flow can split into multiple traces even though processing ran fine.

Conversely, two steps sharing a trace ID does not guarantee they share a data transaction or business decision. Trace IDs primarily serve observability correlation. Context propagation must be configured and tested separately for each asynchronous boundary; understand when to use parent-child links versus span links.

**Do not use trace IDs as business identifiers.** An order needs a stable identifier like **orderId**; a webhook needs **providerEventId** or an idempotency key. Trace IDs can change across retries, execution paths, or trace lifetimes.

### 4.5. Chronological Order in Traces Does Not Replace a State Machine

Under concurrency, two spans can overlap in time or machines can exhibit clock skew. A timeline view shows observed timing relationships between operations, not database commit order or business causality.

For example, receiving **PaymentCaptured** before **StockReserved** is not necessarily a bug; a system might intentionally authorize payment first, reserve stock afterward, and compensate on failure. Right or wrong depends on the **defined state machine and policy**, not whether the trace timeline looks "neat."

### 4.6. Metrics Are Aggregated Measurements, Not a Business Ledger

A counter usually increments each time a piece of code executes. If incremented before commit, a rollback creates a "phantom success." If incremented after commit via an in-memory callback, the process may crash between commit and metric update. The same transaction may be measured multiple times due to retries. Time-window aggregation can also hide a handful of bad orders inside a sea of successful totals.

For example, **100 successful requests** does not prove **100 distinct orders were paid accurately**. Query business data by unique keys and reconcile against authoritative sources whenever accounting accuracy is required.

### 4.7. Observed Interactions Do Not Cover Cross-Module Invariants

A trace may show `orders` calling `inventory` cleanly via its public API; a dependency diagram may confirm valid module boundaries. Yet the rule "ship only if paid and stock reserved" is an invariant **spanning multiple states**. It demands orchestration, valid state transitions, and data guards. A structurally sound architecture can still implement a broken workflow.

## 5. Defining "Correct" as Verifiable Conditions

Before adding dashboards, state the rule to enforce precisely. A practical template:

> **For** a prepaid order in state READY_TO_SHIP, **there must exist** confirmed payment evidence and a committed stock reservation for the full quantity; **otherwise**, the state transition must be rejected.

This rule specifies the subject, precondition, valid outcome, and behavior on failure. Invariants can be categorized into:

| Rule Category | Example | Primary Verification Method |
| --- | --- | --- |
| **State invariant** | No order enters READY_TO_SHIP without payment and full stock reservation. | State machine, transactions, data validation queries, and state-transition tests. |
| **Uniqueness** | One providerEventId creates at most one valid payment receipt. | UNIQUE constraints, idempotency, and concurrency/retry tests. |
| **Calculation** | Amount due equals item subtotal plus fees minus discounts per rounding rules. | Unit/property-based tests with edge cases and exact arithmetic. |
| **Temporal continuity** | A paid order lacking stock must enter compensation within a defined deadline. | Workflow tests, overdue-state checks, and periodic reconciliation. |
| **External consistency** | Recorded amount matches the payment gateway transaction. | Reconciliation by transaction ID and partner confirmation status. |

An invariant can be affected by domain conditions such as COD, partial shipments, split payments, or multi-batch reservations. When implementing, document applicability scope and valid exceptions explicitly. Never hardcode an illustrative example rule as a universal law for every system.

## 6. Using Spring Modulith in Its Proper Role Within a Verification Strategy

### 6.1. Step One: Declare Boundaries and Verify Dependencies

Clarify which module **owns the data** and **business decisions**. For example:

- `orders` owns the order lifecycle and state-transition rules;
- `payments` owns payment evidence, partner transaction IDs, and payment processing state;
- `inventory` owns available stock quantities and reservations.

Spring Modulith module documentation helps the team see structure alongside detected dependencies. Module graph checks catch architectural violations early. Keep that map updated with each source revision, knowing it does not express every module's domain commitments by itself.

### 6.2. Step Two: Test Rules Inside Modules and Across Module Boundaries

Most invariants should be tested close to where decisions execute. With Spring Modulith, you can use **@ApplicationModuleTest** to run tests scoped to the relevant module, and test event publication and consumption scenarios using Spring Modulith's testing utilities.

Key scenarios for our example:

1. Payment webhook redelivered with the same providerEventId.
2. Two consumers processing the same event concurrently.
3. Transaction rolling back after a handler has partially executed.
4. Stock-reservation event arriving late or failing after payment.
5. Application restarting mid-flow, followed by publication retry.
6. An order attempting to transition to READY_TO_SHIP while missing preconditions.

Tests should assert **persisted state, side-effect counts, and emitted events**, rather than merely checking that a method was called or threw no exception.

### 6.3. Step Three: Protect Invariants with Storage and Protocol Guarantees

If a condition must always hold, do not rely solely on logs or UI checks. Use the right tool for the nature of the rule:

~~~sql
-- Illustrative: the ID sent by the payment provider must be unique in the receipt table.
CREATE UNIQUE INDEX uk_payment_receipt_provider_event
    ON payment_receipt (provider_event_id);
~~~

This constraint prevents two rows with the same key under a race condition, yet **does not by itself guarantee** two real charges did not occur in the external system. That also requires partner-side idempotency keys (when supported), response handling, and reconciliation.

For multi-step workflows spanning different modules or external systems, define intermediate states, retries, deadlines, and compensating actions. Avoid assuming every event or external call sits inside a single ACID transaction.

### 6.4. Step Four: Instrument to Know When and Where Rules Are Threatened

Metrics, logs, and traces should answer concrete operational questions:

- How many orders are stuck in **PAYMENT_CONFIRMED_WAITING_FOR_STOCK** past the deadline?
- In which module is the event publication retry rate climbing?
- How long does it take from payment confirmation to successful stock reservation?
- How many commands were rejected for failing READY_TO_SHIP preconditions?
- How many duplicate events were safely ignored by consumers?

These figures are **investigation signals**. Whenever you must confirm an order was accurately paid or refunded, go back to authoritative business records and the external partner.

### 6.5. Step Five: Reconcile Out-of-Band

Not every bug surfaces as an exception. A scheduled reconciliation job can compare independent datasets:

- internal payment receipts against payment provider transactions;
- READY_TO_SHIP orders against reservations and payment statuses;
- overdue compensation orders against confirmed refund transactions;
- total reserved, shipped, and returned quantities against inventory movement ledgers.

Reconciliation can uncover discrepancies long after the original request finished and all old spans showed "OK."

## 7. Name Metrics After the Truth They Actually Measure

Consider a counter updated after the transaction publishing an event commits:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class PaymentNotificationMetrics {

    private final Counter observedNotifications;

    PaymentNotificationMetrics(MeterRegistry registry) {
        observedNotifications = Counter.builder("shop.payment.notification.observed")
            .description("Number of payment notifications observed by this listener")
            .tag("module", "payments")
            .register(registry);
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(PaymentRecorded event) {
        observedNotifications.increment();
    }
}
~~~

**PaymentRecorded** is an illustrative application event, not a built-in Spring Modulith type. The snippet assumes the event is published inside a matching transaction and delivered by Spring to the listener. In that setup, the counter describes **the number of notifications observed by the listener**, not "the total count of unique successful payments."

Naming it this way avoids claiming more than the measurement can prove. Even with an **AFTER_COMMIT** hook, the process can crash before the listener records the metric; metrics are also typically scraped and aggregated through a separate pipeline. When exact financial figures are needed, compute them from authoritative data and reconcile.

Helpful instrumentation principles:

- **Metric names reflect what is measured:** `received`, `attempted`, `committed`, `rejected`, `duplicated`, and `timed_out` are distinct states.
- **Separate technical outcomes from business outcomes:** HTTP 200 or an error-free handler differs from an order qualifying for shipment.
- **Keep metric tags low-cardinality:** use module name, outcome category, and normalized error codes; avoid placing `orderId`, `traceId`, email, or unique transaction IDs in metric labels.
- **Keep investigation IDs in appropriate places:** correlation fields in logs/traces must follow access control and data protection policies; avoid leaking sensitive data.
- **Never drive strict business decisions from metrics:** decisions must rely on domain state and data contracts.

## 8. Tracing and Context Propagation: Correlation Without Guaranteed Correctness

During asynchronous event processing, a trace may enter via an API into `orders`, publish an event, and then reach consumers in `payments` or `inventory`. If context is propagated properly, operators can follow steps of a single request or correlate stages of a workflow.

However, distinguish at least three types of IDs:

| ID | Purpose | How to Use |
| --- | --- | --- |
| **traceId** | Correlates observed operations within a single execution or trace flow. | Searching/diagnosing traces; never use as a business data key. |
| **orderId** | Identifies an order across retries and over time. | Links an order's business state transitions. |
| **providerEventId / idempotencyKey** | Identifies a message or operation whose repetition must be safe. | Deduplication, protecting against duplicate side effects, reconciling with external systems. |

For example, a webhook retried the next day may carry the same **providerEventId** while running under a brand-new trace. Relying solely on `traceId` cannot detect business-level duplication.

When configuring Micrometer Observation/Tracing and context propagation, test both happy paths and context-handoff boundaries: executors, schedulers, async listeners, message brokers, or outbound HTTP calls. Never assume the framework propagates all metadata automatically in every setup. Propagated context strengthens analysis; correctness must still be enforced by business logic.

## 9. Real-World Investigation Scenario: "Green" Dashboard, Wrong Shipment

**Symptom:** Support reports a prepaid order transitioned to READY_TO_SHIP without reserving stock. The dashboard shows high HTTP success, low latency, and no major exceptions.

A logical investigation sequence:

1. **Verify business truth:** query the order, payment receipt, stock reservation, and state-transition history by `orderId`; check against invariant R2. Do not draw conclusions from the dashboard alone.
2. **Reconstruct the event sequence:** inspect `eventId`, business IDs, commit timestamps, retries, and intermediate states; distinguish "dispatched" signals from "processed and committed."
3. **Use traces to isolate:** locate `orders`, `payments`, and `inventory` steps; if the trace broke at an async boundary, correlate evidence using business keys and event IDs.
4. **Inspect decision logic:** find where READY_TO_SHIP is set, whether guards check committed state, whether consumers are idempotent, and how late events are handled.
5. **Fix the invariant and add regression tests:** block invalid transitions in the workflow owner; add tests for late events, duplicates, and rollbacks.
6. **Add targeted alerts:** detect orders violating READY_TO_SHIP preconditions or waiting on stock reservation past SLA. After fixing, reconcile previously affected orders.

In this scenario, traces help locate the faulty execution path; the database and workflow rules provide the evidence proving the order was invalid.

## 10. Multi-Layer Verification Matrix

| Layer | Goal | Recommended Tools/Measures | Claims Permitted |
| --- | --- | --- | --- |
| 1. Structure | Dependencies among application modules align with design. | Spring Modulith **ApplicationModules.verify()**, module graph, module docs. | No architectural violations detected within the scope of checked rules. |
| 2. Domain rules | Calculations, state transitions, and idempotency hold for tested cases. | Unit tests, property-based tests, module tests, scenario tests. | Tested cases satisfy expected invariants. |
| 3. Storage/protocol | Prevent duplicate data and invalid updates under races/retries. | DB constraints, transactions, optimistic locking, idempotency keys, sound protocols. | A set of invariants is protected within transaction boundaries and stated assumptions. |
| 4. Runtime | Detect operational faults and anomalies in cross-module interactions. | Actuator, metrics, structured logs, tracing, context propagation, publication tracking. | Observed behavior and status at measurement time. |
| 5. Reconciliation | Spot lingering discrepancies or external side effects out of sync with internal data. | Reconciliation jobs, audit trails, overdue-order and conflicting-state checks. | Presence or absence of discrepancies across reconciled datasets and timestamps. |

These layers reinforce one another. For instance, module tests might miss a rare race condition; a data constraint blocks it at runtime; metrics signal the conflict; and reconciliation confirms no invalid business side effects remain. No single layer alone suffices to declare an entire application "correct" in all cases.

## 11. Statements to Use and Statements to Avoid

| Hasty Statement | More Accurate Statement |
| --- | --- |
| "The module graph is valid, so the payment flow is correct." | "No module dependency violations were found under current rules; payment rules still require dedicated tests and reconciliation." |
| "All spans are OK, so the order succeeded." | "Instrumented operations in observed traces finished per their criteria; check committed workflow state." |
| "Payment counter = 1,000 means 1,000 orders were paid." | "The listener recorded 1,000 observations per the counter definition; deduplicate and reconcile to count actual paid orders." |
| "Actuator is healthy, so the system has no data discrepancies." | "Configured health checks are passing; invariants and reconciliation still need verification." |
| "TraceId is preserved end-to-end, so events won't be lost or duplicated." | "Steps can be correlated; delivery guarantees and idempotency must be solved separately." |

## 12. Self-Assessment Checklist

Before citing runtime observability to claim the system complies with design, ask yourself:

- **Which invariant** is being verified? Can it be stated with concrete states, preconditions, and outcomes?
- **What is the authoritative data source** for that invariant? Does it require reconciliation with an external source?
- **When are metrics and spans recorded?** Before or after transaction commit? Can retries double-count them?
- **Does observability have sufficient coverage?** Are there sampling, dropped logs, asynchronous gaps, or untested context propagation boundaries?
- **Have failure paths been tested?** Duplicates, concurrency, timeouts, crashes, rollbacks, late events, and compensation?
- **What does the module graph confirm?** Are we confusing valid dependencies with workflow correctness?
- **Do alerts lead to action?** Can affected business entities be traced and remediated cleanly?

### Practice Questions

1. A consumer logs "event processed" and then the transaction rolls back. Which observability signals might report a false success? Which evidence would you verify instead?
2. A payment webhook is delivered three times, each with a different `traceId` but the same `providerEventId`. How would you design idempotency and test it?
3. **ApplicationModules.verify()** tests all pass, yet an order still ships before stock is reserved. Why is this not a contradiction? Which layer would you fix and test?
4. When a trace breaks between `orders` and `inventory`, how do you distinguish a propagation bug from a lost event or a business processing error?

**Key takeaway:** Spring Modulith clarifies module boundaries and observes interactions across Spring Boot components. Module graphs and runtime telemetry produce **evidence about architecture and operations**; business correctness must be defined through invariants and safeguarded via testing, transactions, idempotency, compensation, and reconciliation. A well-observed system helps you find bugs faster, yet observability alone does not make every outcome right.
