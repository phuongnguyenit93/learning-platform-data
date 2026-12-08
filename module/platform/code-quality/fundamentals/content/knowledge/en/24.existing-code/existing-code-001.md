# Investigating Behavior, Dependencies, and Critical Execution Paths

You are assigned to fix a bug in an order management system that has existed for many years. The ticket has only one sentence: "Some paid orders are still marked as incomplete." You find the `completeOrder` method, but it only updates the status. Before it, there are a payment-processing worker, an event listener, and a scheduled synchronization job. It is not yet clear which component actually decides the final status, where the data is written, and whether an external system is involved.

If you immediately fix the first method whose name resembles the ticket, you may only be treating a symptom. Your change could miss another execution path, break retry behavior, or corrupt data on a branch not visible in existing tests.

When working with existing code, the first step is usually not rewriting or refactoring. It is **investigating behavior, dependencies, and critical execution paths enough to understand where a change will take effect**. Targeted investigation reduces guesswork, reveals the real boundaries of the system, and helps choose an appropriate verification strategy.

In the **Existing Code** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, understanding how the running system behaves is the foundation for keeping source code **reliable, understandable, and easy to change**. Existing code often contains historical decisions, implicit contracts, and dependencies that cannot be seen from class names alone. You need to combine reading code, tests, configuration, change history, and runtime observations to build a model that is accurate enough for the task at hand.

After this lesson, you will be able to:

- Define investigation questions and scope before reading code.
- Trace entry points from HTTP, messages, schedulers, or CLI to outcomes and side effects.
- Distinguish direct source dependencies, runtime wiring, configuration, and data dependencies.
- Identify critical execution paths by business impact, frequency, risk, and recoverability.
- Use existing tests, logs, traces, and database schemas to verify hypotheses.
- Write characterization tests that record current behavior before making changes.
- Create a flow map and a list of open questions without trying to document the entire repository.
- Choose a small, verifiable change step that reduces risk.

## 1. Investigation Starts with a Specific Question

A repository can have thousands of files. Reading sequentially from the root directory is time-consuming and rarely answers the problem you need to solve. Start with a clearly scoped question.

For example, instead of "Understand the checkout module," ask:

- When a buyer confirms an order, which component receives the request first?
- Where is the shipping fee calculated and based on what data?
- Is the order persisted before or after calling the payment gateway?
- If the payment gateway times out, what happens to the order status and the next retry?
- Which consumers read the order status?
- Which tests protect the "paid" and "refunded" conditions?

Each question points to a different kind of evidence. Entry points require checking controllers or listeners; side-effect ordering requires reading services and transactions; post-timeout state may require inspecting adapters, retry policies, event handlers, logs, or traces.

### Investigation Scope Needs Boundaries

Before opening files, briefly note:

| Element | Example |
| --- | --- |
| Observed problem | Some orders are paid but their status remains incomplete |
| Behavior to understand | Payment confirmation and order update flow |
| Expected starting points | Payment webhook, message consumer, sync job |
| Outcomes to verify | Status stored in the database and API response |
| Related systems | Payment provider, message broker, database |
| Out of current scope | Order history display UI, unless it affects status |

Scope can expand when evidence shows an out-of-scope dependency has a direct impact. However, each expansion should be tied to a specific question to avoid turning the investigation into an endless reading of the entire system.

## 2. Start from Observed Behavior, Not Just Class Names

Class, package, and method names help locate entry points, but they are not final proof of behavior.

A method named `markPaid` might only update a single column. The actual payment status might be determined by a verified webhook, a reconciliation query result, or a multi-step workflow. Similarly, a controller named `OrderController` might delegate all logic to an application service and contain no business rules at all.

Describe behavior using observable elements:

- **Input:** request, message, command, schedule, or user action.
- **Preconditions:** authentication, permissions, current state, configuration data.
- **Decisions:** business rules applied.
- **Side effects:** database writes, emitted events, HTTP calls, emails sent, cache updates.
- **Output:** response, follow-up message, persisted state, or error.
- **Timing:** synchronous within the request, asynchronous, or scheduled.

Example of a useful description:

```text
When receiving a payment webhook:
1. Verify signature and transaction ID.
2. Find the order by reference code.
3. Check current status and event idempotency/duplication.
4. Record the payment transaction.
5. Transition the order to paid status.
6. Emit an event for the fulfillment process.
7. Return a response to the provider.
```

This is a **flow hypothesis** for investigation. Only mark a step as confirmed after finding supporting evidence from code, tests, configuration, or appropriate observations.

## 3. Find Entry Points and Trace the Main Flow

An entry point is where a unit of work enters the application. In a Java system, it can be:

- An HTTP controller or framework endpoint.
- A message listener/consumer.
- A scheduler or periodic job.
- A CLI command or administrative task.
- A callback/webhook from an external system.
- An internal event handler.
- A listener in a desktop application or batch processor.

One way to find it is to start from the route, event name, or job name in the request/ticket, then follow calls into business services and adapters.

Example HTTP flow:

```text
HTTP request
    |
    v
OrderController
    |
    v
ConfirmOrderService
    |
    +----> OrderRepository
    |
    +----> PaymentGateway
    |
    +----> EventPublisher
    |
    v
HTTP response
```

This diagram is only a conceptual sketch. The real flow might publish an event before transaction commit, call the payment gateway via a worker, or return a response before background work finishes. You must verify the actual ordering and boundaries.

### Finding Starting Points with Code Search Tools

You can search by route, annotation, event name, or method name. Example illustrative Git/rg commands:

```text
rg -n "ConfirmOrder|confirmOrder|/orders/.*/confirm" src
rg -n "@PostMapping|@KafkaListener|@Scheduled" src
rg -n "PaymentSucceeded|OrderPaid" src
```

Actual annotation and framework names may differ. Search for specific symbols that appear in the ticket or project configuration. If you find multiple entry points, do not assume they all call the same service; inspect each path.

### Trace Calls to Their Endpoints

From an entry point, record:

1. Methods called directly.
2. Which method holds the business decision.
3. Which adapter performs I/O.
4. What data is returned or persisted.
5. What work continues asynchronously.
6. Whether errors are propagated, translated, retried, or swallowed.

There is no need to copy the entire call graph. Record the nodes that mutate state, decide permissions, calculate money, or coordinate dependencies.

## 4. Follow Data Across Boundaries

A call flow tells you which component calls which; **data flow** tells you what information is passed, transformed, and stored where.

For a field such as `paymentStatus`, ask:

- Does the initial value come from a request, a message, or the database?
- Who is allowed to change it?
- Is there a mapping between Java enums, database codes, and provider statuses?
- Is there a default value or fallback?
- Is the value cached or replicated to another table?
- Which consumers read the value?
- Are there migrations or legacy records carrying statuses that are no longer newly created?

Example:

```text
Provider event: "captured"
       |
       v
Webhook DTO
       |
       v
PaymentStatusMapper
       |
       v
PaymentRecord.status = CAPTURED
       |
       v
OrderStatePolicy
       |
       v
Order.status = PAID
       |
       +----> Outbox event
       |
       +----> Query API
```

A provider status can map to a different internal status. Do not search-and-replace the string `"captured"` everywhere before knowing the mapping and meaning of each status.

### Distinguish the Source of Truth from Copies

A database may store transaction status and order status separately. Caches, search indexes, and read models may hold copies for fast queries. When investigating a bug, you need to know:

- Where is the source of truth for payment status?
- Is the read model updated synchronously or asynchronously?
- Is there an acceptable consistency lag?
- If an event is processed twice, can the copy be updated incorrectly?
- Is there a rebuild or reconciliation mechanism when data drifts?

A screen showing stale status does not automatically mean the source database is wrong. The read model or cache may simply not have been updated yet. Investigation must trace from where the symptom is observed back to the data source and the synchronization path.

## 5. Map Dependencies by Type

Not every dependency appears as a method call. A useful map should distinguish at least four types:

| Dependency Type | Example | How to Verify |
| --- | --- | --- |
| **Direct source code** | Service calling a repository or policy | IDE navigation, find references, call hierarchy |
| **Runtime/orchestration** | Framework-registered listener, injected bean | Annotations, configuration, dependency injection wiring |
| **Configuration/environment** | Payment provider URL, feature flag, timeout | Config files, environment bindings, deployment configuration you are permitted to view |
| **Data/integration** | Schema, message topic, API contract, shared table | Migrations, DTOs/schemas, consumers/producers, integration tests |

A service may not directly import a provider class yet still depend on the provider through an interface and wiring configuration. Looking only at imports misses runtime dependencies.

### Direct and Indirect Dependencies

```text
CheckoutService
    |
    +----> PaymentGateway (interface)
                 |
                 v
           HttpPaymentGateway
                 |
                 v
           Payment Provider API
```

`CheckoutService` directly depends on the `PaymentGateway` contract. Runtime behavior also depends on the configured adapter `HttpPaymentGateway`, URL, credentials, timeouts, and the provider's API version.

Clearly distinguish **what is confirmed** from **what is still assumed**. Looking only at the interface does not prove which adapter production uses.

### Use Targeted Search and Navigation

Useful actions include:

- Find where an interface is declared and all its implementations.
- Find where constructors accept that interface.
- Find configuration or factories that instantiate the implementation.
- Find where the same event/topic is published and consumed.
- Find table names, columns, or queries being read/written.
- Find tests for adapter configuration and contracts.

If there are multiple implementations for test, local, and production, identify the profile or selection condition. Do not treat a test fake as the production runtime configuration.

## 6. Distinguish Dependency from Data Ownership

A class may depend on a repository without owning the data that the repository stores. A service may receive a mutable object without being meant to retain it after the request ends.

When reading a field or parameter, ask:

- Who creates the value?
- Who has the authority to modify it?
- Who enforces its validity?
- Is the data lifetime per-request, per-transaction, per-process, or long-lived?
- Is data copied between components?
- Who is responsible for synchronization across multiple threads or instances?

For example, `OrderRepository` is a dependency of `ConfirmOrderService`. The order record is persistently stored domain data. An order status cache may be a copy. The three are related, not the same concept.

If multiple services directly update the same table without a clear contract, that is a signal to review ownership and transactions. However, do not conclude that the repository pattern is being violated solely because there are multiple queries; the system may intentionally use a different persistence model.

## 7. Identify Critical Execution Paths by Impact

Not all execution paths have the same importance. A frequently called health check endpoint can be simple with low business impact. A rarely executed refund flow can directly affect money and accounting data.

To choose paths for deep investigation, combine these dimensions:

- **Business impact:** impact on money, permissions, data, orders, or customer commitments.
- **Frequency:** how often it is called, when, in bursts or on a schedule.
- **Failure risk:** consequences when wrong, detectability, and recoverability.
- **Dependency complexity:** number of systems, queues, transactions, and states involved.
- **Likelihood of change:** whether there are roadmap items, tickets, or frequent modifications.
- **Observability:** whether logs, traces, metrics, and tests exist to confirm behavior.

An investigation priority table:

| Flow | Frequency | Impact When Wrong | Dependencies | Investigation Priority |
| --- | --- | --- | --- | --- |
| View order list | High | Medium | Database, cache | Monitor performance and authorization |
| Confirm payment | Medium | High | Provider, DB, event | High |
| Refund | Low | Very high | Provider, DB, accounting | High |
| Export legacy reports | Low | Low–medium | DB, file storage | On demand when changing |
| Health check | Very high | Low if read-only status | Runtime, dependency probe | Ensure lightweight and non-loading |

The levels in the table are qualitative examples. A flow may require high priority due to risk even with low frequency. Never rank by frequency alone.

### "Critical Path" Has Two Meanings to Clarify

In system investigation, this phrase can mean:

1. **Critical business path:** a journey with major consequences if wrong, such as payment or authorization.
2. **Critical execution path:** the chain of calls and dependencies actually triggered when a behavior occurs.

Both perspectives must be combined. Knowing a payment journey is important without knowing its entry point is not enough to fix it. A long call path that does not lie on a high-impact flow may not need priority yet.

## 8. Find Failure Branches and Unsuccessful Paths

Investigating only the happy path misses the riskiest parts of an existing system.

For each dependency, ask:

- Where do timeouts occur?
- Are exceptions propagated or converted into results?
- Are there retries, and what are the counts and backoff intervals?
- Is the operation idempotent?
- If the process stops between two steps, what state does the data remain in?
- Which operations are wrapped in a transaction?
- Is there a dead-letter queue or replay mechanism?
- How do operators learn about failures via metrics, logs, or alerts?

Example:

```text
Confirm payment
      |
      v
Call provider
      |
      +----> Success ----> Write PaymentRecord
      |                          |
      |                          v
      |                     Mark Order PAID
      |                          |
      |                          v
      |                     Publish OrderPaid
      |
      +----> Timeout -----> Outcome unknown
                                 |
                                 v
                         Reconcile or safe retry
```

A timeout does not always mean the provider has not processed the request. The provider may have charged the customer while the response was lost on the network. If the application retries a non-idempotent operation, it can create a duplicate charge.

Failure paths must therefore be investigated alongside persisted state and provider contracts. Never assume "an exception means no side effect happened."

## 9. Read Tests as Documentation of Current Behavior

Existing tests are often a valuable source of information, especially when system documentation is outdated. Look for:

- Unit tests for policies or services.
- Integration tests for repositories, transactions, and adapters.
- Contract tests between producers and consumers.
- Tests for states and state transitions.
- Tests for errors, timeouts, retries, and duplicate events.
- Fixtures or test data representing legacy data.

Tests show what previous authors **chose to assert**. They do not necessarily cover all current behavior, and a test might be recording an old bug.

When reading a test, separate three questions:

1. What rule is the test asserting?
2. Does that rule come from a requirement or merely from how the code currently behaves?
3. What important branches are not yet tested?

A test named `shouldReturnSuccess` that does not assert persisted state, emitted events, or side effects may provide less information than its name suggests.

### Run Targeted Tests

During investigation, prioritize tests related to the execution path under change. If you do not yet know the build command, test layout, or environment state, do not infer that the full test suite ran. Record the exact command and result if you execute tests.

A test failing before your edit is not proof that a new change broke it. You must establish the baseline, environment, fixtures, and test stability.

## 10. Characterization Tests: Record Behavior Before Changing

For legacy code lacking specifications, a **characterization test** records observed behavior in important scenarios. It helps the person making changes know whether a refactor alters outcomes.

Example existing policy:

```java
final class LegacyShippingPolicy {
    long fee(long subtotalVnd, boolean vip) {
        if (vip || subtotalVnd > 500_000L) {
            return 0L;
        }
        return 25_000L;
    }
}
```

Test recording current behavior:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LegacyShippingPolicyCharacterizationTest {
    private final LegacyShippingPolicy policy =
            new LegacyShippingPolicy();

    @Test
    void recordsCurrentBoundaryBehavior() {
        assertEquals(25_000L, policy.fee(499_999L, false));
        assertEquals(25_000L, policy.fee(500_000L, false));
        assertEquals(0L, policy.fee(500_001L, false));
        assertEquals(0L, policy.fee(100_000L, true));
    }
}
```

The test shows that the current implementation **does not waive the fee at exactly 500,000 VND**. This describes current behavior; it does not assert that this behavior matches product policy.

If a new requirement states that the exact threshold should also be free, update the test into a functional test for the desired behavior in a separate change. Do not keep a characterization test as an immutable law once the old behavior is confirmed to be a bug.

### When Can a Characterization Test Record Undesired Behavior?

A test may have to record an existing behavior when the team does not yet know whether it is a bug or a contract. In that case, name the test and comment clearly that it is characterizing current behavior, then confirm with the business owner before turning it into a long-term contract.

Do not snapshot every bug in legacy code into permanent tests. The goal is to build a safety net for change, not to freeze every accidental behavior.

## 11. Use Logs, Metrics, and Traces to Verify Runtime Flows

Reading source code shows what code can do; logs, metrics, and traces reveal **which path actually ran** in a given environment.

### Logs

Useful logs can show:

- Which service a request or event reached.
- Which correlation ID/trace ID links the steps.
- Status mapping results.
- Dependency errors and retries.
- Transaction outcomes or affected record counts, if logged safely.

Do not log full payloads, tokens, payment details, or personal data just to "understand the flow." Use correlation identifiers and minimal fields in accordance with security policies.

### Metrics

Metrics can indicate:

- Request/event counts by type.
- Success/error/timeout rates.
- Processing latency and percentiles.
- Retry counts, duplicate events, and queue lag.
- Rate of orders stuck in a state or needing reconciliation.
- Connection pools, workers, and backlogs.

Metrics are usually aggregated, so they cannot explain a single specific transaction. They help spot patterns and choose where to dig deeper.

### Traces

Distributed traces can link spans across controllers, services, databases, and HTTP clients. When reading a trace, identify:

- Which spans are parent/child?
- Is time spent waiting or on CPU?
- Are there asynchronous calls or new messages?
- Are any spans missing due to instrumentation?
- Does trace sampling omit certain requests?

A trace is not a complete map of every execution path. One trace shows only one specific execution; you need to compare multiple samples, including both successes and failures.

## 12. Check Transactions, Side-Effect Ordering, and Consistency

A flow may call three components, yet the execution order determines the final data.

Example:

```java
store.save(order);
eventPublisher.publish(new OrderCreated(order.id()));
emailSender.sendConfirmation(order);
```

Ask:

- Does `save` commit before publishing?
- Is `publish` synchronous, or does it only write to an outbox?
- If the email fails, is the order rolled back?
- If the event publishes successfully but the DB transaction rolls back, what will consumers see?
- If the whole method is retried, can the event or email be sent twice?

Looking only at line order is not enough to know transaction boundaries. You must inspect annotations/configuration, transaction managers, outbox implementations, broker acknowledgments, and integration tests.

### A Table Recording Order and Failure Outcomes

| Step | Side Effect | If This Step Fails |
| --- | --- | --- |
| Save order | DB write | Do not emit event if no valid order exists |
| Publish event | Send message or write outbox | Must determine transaction and retry behavior |
| Send email | Call external service | Order may already exist; must not create a duplicate order on blind retry |

This table is a question framework, not an assertion that every system must use this order. A system with an outbox may write the order and event in the same transaction, and a worker then sends the event after commit.

## 13. Use Schemas and Migrations to Understand Data Contracts

Databases often contain historical decisions no longer visible in new code:

- Nullable columns where new code assumes non-null.
- Enums stored as legacy strings.
- Tables with duplicate records due to missing unique constraints.
- Triggers or stored procedures creating additional side effects.
- Indexes reflecting critical query patterns.
- Old migrations showing how the schema evolved.

When investigating a write path, identify:

1. Tables and columns read/written.
2. Primary keys, unique constraints, and foreign keys.
3. Nullability/default values.
4. Relevant transactions and isolation levels.
5. Indexes serving key queries.
6. Migrations changing the schema over time.
7. Stored procedures/triggers if the application uses them.

Do not rely solely on Java entities to infer the real schema. ORM mappings, migrations, and the running database can differ if an environment has drifted in version.

### Legacy Data Can Reveal Branches No Longer Newly Created

New code may only create three statuses, while the existing database still holds `LEGACY_PENDING`. Current code might have a fallback or ignore this value. When modifying mappings, inspect existing data and consumers that read it, not just newly created test objects.

If production data is needed for verification, use only authorized access and data-protection practices. Never copy sensitive data into logs or fixtures.

## 14. Investigate External Dependencies: Timeouts, Retries, Quotas, and Contracts

An HTTP adapter may expose only a single `capturePayment` method, yet its behavior depends on many factors:

- URL and API version.
- Authentication/signature.
- Connection timeout and overall request timeout.
- Retry policy and backoff.
- Idempotency key.
- HTTP status and error payload mapping.
- Rate limits/quotas.
- Provider contract changes.

Locate where those factors are configured, not just the method making the HTTP call. If using an SDK, check the version and client configuration. If retries are configured at the SDK, service, and gateway levels, total call attempts may exceed expectations.

### External Contracts Can Be Broader Than a Java Interface

```java
interface PaymentGateway {
    PaymentResult capture(
            String paymentReference,
            long amountVnd,
            String idempotencyKey
    );
}
```

The Java signature does not specify:

- Does calling again with the same key return the same result?
- Can a timeout happen after the provider has already captured funds?
- Can `PaymentResult` be pending?
- Which errors are retryable?
- Is reconciliation required?

These details must be found in contract documentation, adapters, tests, or integration observations. Never infer semantics solely from method names.

## 15. Draw a Sufficient Investigation Map

A good map does not need to describe every class. It needs to clarify key points and what remains unknown.

Example:

```text
                    [Payment Provider]
                           |
                      webhook
                           |
                           v
[HTTP Gateway] --> [PaymentWebhookController]
                           |
                           v
                  [PaymentEventHandler]
                     |           |
                     v           v
              [PaymentStore] [OrderRepository]
                     |           |
                     +-----+-----+
                           |
                           v
                   [OrderStatePolicy]
                           |
                           v
                     [Outbox Writer]
                           |
                           v
                     [Message Broker]
                           |
                           v
                 [Fulfillment Consumer]
```

Alongside the diagram, note:

- Solid lines: confirmed by code or trace.
- Dashed lines: hypotheses or unconfirmed dependencies.
- Specially labeled nodes: places that write state, decide permissions, or call external systems.
- Each edge should name the data or event when it helps understanding.

Colors are unnecessary if the diagram has only a few components. What matters is **not presenting hypotheses as confirmed architecture**.

### A Map Can Have Multiple Levels

- **System level:** services, databases, brokers, providers.
- **Application level:** controllers/listeners, application services, domain policies, adapters.
- **Data level:** inputs, mappings, states, events, outputs.
- **Operational level:** retries, timeouts, schedulers, queues, alerts.

Only go as deep as needed for the question being solved.

## 16. Record Findings by Confidence Level

An investigation note can be structured as:

| Finding | Status | Evidence to Keep |
| --- | --- | --- |
| Webhook enters `PaymentWebhookController` | Confirmed | Route/handler and corresponding test |
| Handler calls `ConfirmPaymentService` | Confirmed | Call site |
| Production uses `HttpPaymentGateway` | Needs verification | Deployment wiring/profile |
| Retry happens after timeout | Hypothesis | Client config, logs/traces, or integration test |
| Event is published after commit | Unknown | Transaction/outbox implementation |
| Read model updates asynchronously | Needs verification | Consumer and lag metrics |

Using labels like **confirmed**, **hypothesis**, and **unknown** helps others separate facts from inferences.

Do not draw a neat diagram and lose the sources. Attach file paths, test names, metric names, or shareable trace IDs so later readers can re-verify.

### Also Record What Has Not Been Found

Examples:

- No test found for duplicate webhooks.
- Not yet confirmed whether timeout cancels in-flight work.
- Unknown whether the provider guarantees idempotency in the current API version.
- Not yet identified which status is the source of truth for reporting.

This is a useful outcome. It focuses the next plan on **knowledge gaps that affect decisions**, instead of continuing undirected searching.

## 17. Avoid Common Pitfalls When Reading Existing Code

**Reading from the first file to the last.** This fails to prioritize relevant paths; start from the behavior to understand and follow evidence.

**Trusting class and method names.** Names can be outdated or overly generic; confirm via call sites, tests, and runtime.

**Reading only the happy path.** Timeouts, duplicate messages, rollbacks, and retries are usually where real risk appears.

**Looking only at controllers.** Logic may live in listeners, schedulers, consumers, or stored procedures.

**Looking only at interfaces.** Runtime wiring, profiles, and configuration can select a different implementation.

**Relying solely on existing tests.** Tests may miss branches or freeze bugs; distinguish current behavior from desired behavior.

**Relying solely on logs.** Logs may be missing, sampled, or logged at the wrong level; combine code, traces, metrics, and tests.

**Treating all dependencies as equal risk.** A pure helper differs from a payment provider or a shared database.

**Creating overly detailed diagrams.** A map with hundreds of nodes quickly goes stale; keep only what relates to the question and key boundaries.

**Ignoring legacy data.** Schemas, enums, and historical records can reveal branches absent from fresh test data.

**Fixing a code smell the moment you spot it.** Record it and determine its relation to the problem first; do not expand scope beyond the request.

**Treating one trace as the entire behavior.** A trace shows one execution; examine success, error, and varying load variants.

## 18. A Practical Step-by-Step Investigation Process

A sufficient workflow may include:

### Step 1 — Lock Down the Question and Impact

Write down the broken behavior, affected users/components, and desired outcome. Define what is out of scope.

### Step 2 — Find Entry Points

Find relevant routes, listeners, schedulers, events, or commands. List multiple entry points if they affect the same state.

### Step 3 — Trace the Data Flow

Follow input through validation, mapping, policy, repository, and output. Note the source of truth, derived states, and copied data.

### Step 4 — Map Dependencies

Record code dependencies, runtime wiring, configuration, databases, brokers, and providers. Confirm the active implementation if it affects conclusions.

### Step 5 — Identify Critical Paths and Failure Branches

Follow the happy path alongside timeouts, retries, duplicates, exceptions, rollbacks, and asynchronous tasks. Prioritize by impact and risk.

### Step 6 — Read Tests and Runtime Observations

Find specification tests, integration tests, logs, metrics, and traces. State clearly which evidence confirms what and its limitations.

### Step 7 — Record Hypotheses and Gaps

Separate confirmed facts from unknowns. Pick questions whose answers would change the code-fix decision.

### Step 8 — Propose a Small, Verifiable Change

State expected files/boundaries, tests to add, side effects to preserve, and remaining risks. Only expand scope when new evidence shows it is necessary.

### Step 9 — Update the Map as Understanding Grows

If you uncover a different flow, note why you updated the map. The map is a working tool, not an immutable document that must be perfected before starting.

## 19. Investigation Note Template for a Ticket

```markdown
# Investigation: [problem description]

## Observed Behavior
- Symptom:
- Trigger conditions:
- Expected outcome:

## Scope
- Entry point:
- Related components:
- Out of current scope:

## Confirmed Main Flow
1. ...
2. ...
3. ...

## Data and State
- Input source:
- Source-of-truth storage:
- Copies/caches/read models:
- State transition rules:

## Dependencies
- Source code:
- Runtime wiring:
- Configuration:
- Database/broker/provider:

## Failure Paths to Understand
- Timeouts:
- Retries/duplicates:
- Transactions/rollbacks:
- Asynchronous tasks:

## Evidence
- Source:
- Tests:
- Logs/metrics/traces:
- Schema/migrations:

## Hypotheses and Unknowns
- Confirmed:
- Hypotheses:
- Unknowns:
- People/teams to confirm with:

## Proposed Next Steps
- Small change:
- Required tests:
- Risks and verification plan:
```

You do not need to fill in every section for every ticket. The template helps avoid missing key questions when an execution path spans multiple systems.

## 20. Case Study Exercises

### Case A — Inconsistent Order Status

The order-details API shows `PENDING`, while the payment gateway reports the transaction as captured. The system has a webhook, a reconciliation job, and a consumer that updates a read model.

Find the entry points, the source of truth for payment status, and the update paths for the order and read model. What evidence distinguishes a bug in the source database from synchronization lag?

### Case B — Timeout While the Customer Was Charged

A capture request times out. The client retries, and some customers are charged twice.

Trace the idempotency key from the controller to the provider, identify at which layers retries happen, what state is persisted, and what contract needs verification. List the questions that must be answered before fixing.

### Case C — One Event with Multiple Consumers

The `OrderPaid` event is published by checkout and consumed by fulfillment, email, and analytics. One consumer processes duplicate events.

Draw the producer/consumer map, locate the acknowledgment and retry policies, identify which consumers have side effects, and specify what tests are needed for duplicate events.

### Case D — Unit Tests Pass While Production Fails

Unit tests for `PaymentStatusMapper` all pass, yet production uses a different implementation based on profile. Trace from the interface to runtime wiring, profile/configuration, and the actual adapter. What evidence do you need to confirm which implementation is deployed?

### Case E — Legacy Data Contains Deprecated Statuses

New code knows only `PENDING`, `PAID`, and `CANCELLED`, while the database still has many `LEGACY_PENDING` records. Investigate migrations, mappers, query filters, reports, and consumers. What data must be checked before removing the legacy branch?

### Case F — Scheduled Job and API Update Concurrently

An order-cancellation API and a scheduler that auto-cancels expired orders can run at the same time. Identify entry points, read/write states, transactions, and concurrency controls. Which integration tests accurately describe the desired behavior?

### Case G — A Small Ticket Expands into a Large Investigation

You start fixing a condition in `OrderService`, only to discover that a stored procedure, a trigger, and a message consumer also update the status. Decide which questions govern the next scope of investigation; clearly state what must be confirmed before making changes and what can remain out of scope.

For each case, answer following the sequence: **behavior to understand → entry points → data flow → dependencies → success/failure paths → evidence → remaining hypotheses → next steps**.

## 21. Key Takeaways

Investigating existing code is not reading the whole repository. It is the process of building a sufficiently accurate model of **behavior, data, dependencies, and critical execution paths** to make safe changes.

- Start from a specific question and observed behavior; bound scope by impact.
- Find all related entry points, not just the controller or method whose name resembles the ticket.
- Follow data from input to storage and to consumers reading it back.
- Distinguish direct dependencies, runtime wiring, configuration, and data contracts.
- Inspect both success paths and timeouts, retries, duplicates, rollbacks, and async paths.
- Use tests, logs, metrics, traces, schemas, and migrations as complementary sources of evidence.
- Characterization tests record current behavior; distinguish them from desired business behavior.
- Clearly document what is confirmed, what is hypothesized, and what remains unanswered; never turn inferences into facts.
- Prioritize investigation by business impact, risk, and likelihood of change.
- Choose small, verifiable fix steps that preserve invariants and side-effect boundaries.

When you understand **which execution path truly determines the outcome, where data comes from, which dependencies can fail, and which evidence confirms behavior**, you can change existing code with less guesswork and better protect the parts that already work.
