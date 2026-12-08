# Scoping Asynchronous or Multi-Service Flows

System testing and end-to-end (E2E) testing become difficult to design when a business operation does not complete within a single call. One user action may send a request to an entry service, publish events to a queue, trigger multiple consumers, update data across distinct systems, and finish only after some delay. If test scope is too narrow, the team risks missing coordination bugs; if too broad, tests turn slow, unstable, and hard to diagnose.

To scope effectively, start from the business outcome requiring proof, trace key interactions and states, and select which boundaries must run together. For asynchronous flows, tests must also define when completion occurs, how events correlate, and how retries and duplicate messages are handled. The goal is gathering adequate evidence for critical risks at manageable cost and complexity.

## 1. Understanding the business flow before scoping

A business flow is a sequence of actions, decisions, and state transitions leading to an outcome users or the organization care about. A flow can span one service or many, using synchronous communication, asynchronous communication, or both.

For example, when a user places an order:

1. UI sends an order creation request.
2. Order Service validates the cart and creates an order in `PENDING_PAYMENT` state.
3. Payment Service processes payment with an external provider.
4. When payment succeeds, a `PaymentSucceeded` event is published to the broker.
5. Order Service consumes the event and transitions the order to `PAID`.
6. Inventory Service reserves or deducts stock.
7. Shipping Service creates a shipment request and generates shipping status.
8. Notification Service sends confirmation to the user.

A test verifying only that the order API returns `202 Accepted` does not prove payment finished, stock was reserved, or notifications were sent. Conversely, one single test trying to verify every service, every error state, and all infrastructure in one scenario becomes extremely difficult to maintain.

Before choosing scope, describe:

- **Business goal:** what is the user or system trying to achieve?
- **Entry point:** which action or event triggers the flow?
- **End outcome:** which state or effect proves the workflow finished?
- **Intermediate steps:** which services process, what events emit, and what data changes?
- **Key branches:** success, decline, timeout, cancel, retry, or partial processing?
- **Completion criteria:** must results appear immediately or converge after some time?

## 2. Distinguishing system testing, E2E, and integration testing

All three test types can evaluate a flow, yet they answer different questions.

| Test type | Typical scope | Primary question |
| --- | --- | --- |
| Integration testing | Specific boundary or group of components, such as service with database, broker, or another API | Do components communicate and handle data properly across this boundary? |
| System testing | An integrated system or subsystem within a defined scope | Does the system meet functional and non-functional requirements under chosen conditions? |
| End-to-end (E2E) testing | A business journey crossing necessary components from trigger to user/system outcome | Does the entire critical journey produce the right outcome? |

The boundary between system testing and E2E can vary by organization. What matters is documenting real components, simulated components, starting points, ending points, and what counts as evidence.

For example, integration testing may verify Order Service emits `OrderCreated` properly and the broker receives it. System testing may verify Order Service manages order states and persists data accurately. E2E testing may start from user checkout and end when the UI displays order confirmation after dependent services finish.

Not every service must run live in every E2E test. An external service can be simulated if vendor risks are covered elsewhere and the current scenario does not depend on it. Document replaced parts clearly so conclusions never exceed evidence.

## 3. Mapping boundaries and dependency flows

To determine scope, diagram the flow from trigger to outcome, including data and event streams. Mark:

- Services or components owning state.
- Synchronous interfaces like HTTP, RPC, or data queries.
- Asynchronous channels like queues, topics, or event streams.
- External dependencies and simulated components.
- Where data is stored and where state can be observed.
- Points prone to retries, timeouts, partial failures, or duplicate processing.

Example ordering flow diagram:

```mermaid
flowchart LR
    U[User] -->|Place order| O[Order Service]
    O -->|Payment request| P[Payment Service]
    P --> G[Payment Gateway]
    P -->|PaymentSucceeded| B[(Message Broker)]
    B --> O
    B --> I[Inventory Service]
    I -->|InventoryReserved| B
    B --> S[Shipping Service]
    B --> N[Notification Service]
    S -->|ShipmentCreated| B
```

This diagram reveals multiple branches and completion points. The team must decide which E2E verifies ordering completion, which verifies shipping, and which integration tests separately verify broker or provider contracts.

Do not cram every dependency on the diagram into one giant E2E test. Set boundaries by question and risk: which interactions must run live together to prove an outcome, and which can be verified separately via contract or integration tests.

## 4. Choosing meaningful entry and exit points

A test scope needs an entry point and an observable exit condition.

**Entry points** may include:

- User submitting a request via UI or public API.
- A message published into a queue.
- A schedule triggering a background job.
- A webhook from an external system.

**Exit points** may include:

- Final state recorded in the data-owning system.
- An observable outcome event emitted.
- User receiving notification or seeing the right status.
- A job finishing with related systems reaching consistent state per business rules.

The exit point must match the test objective. If testing only the ingress API, the HTTP response may suffice. If testing the full business workflow, verify outcomes where final state lives—such as order moving to `PAID` and stock reserved.

Do not conclude consumers succeeded solely because a message was published. Broker acknowledgment of receipt and application completion of business work are two separate events. Likewise, queuing an email notification does not prove the provider accepted it or the user received it.

## 5. Handling asynchrony and eventual consistency

In asynchronous systems, one service may finish its work before others update their states. During transition windows, data across systems can differ temporarily. This is eventual consistency: if processing continues successfully without conflicting updates, related states converge according to system rules.

Accordingly, tests must distinguish:

- **Immediate state:** what holds immediately after the request is accepted?
- **Intermediate states:** which states are valid while consumers process?
- **Final state:** what condition shows the flow converged or failed terminally?

For example, right after order creation, `PENDING_PAYMENT` is valid. After gateway confirmation but before Order Service consumes the event, the order may stay pending briefly. Tests must not fail merely because the final state did not appear in the first few milliseconds.

### Condition waits instead of fixed sleeps

Do not use fixed `sleep` intervals as primary synchronization. Processing durations vary with load, scheduling, and environment. Sleeping too briefly causes flaky failures; sleeping too long slows pipelines.

Prefer bounded condition waits:

1. Submit request and obtain correlation or business ID.
2. Poll a stable observation point, or await a result notification event.
3. Stop once final condition is satisfied.
4. On timeout, fail with diagnostic context.

Example pseudocode:

```text
orderId = submitOrder(validCart)

await until timeout 30s:
    order = queryOrder(orderId)
    if order.status == PAID:
        assert inventory.isReserved(orderId)
        return PASS
    if order.status in [REJECTED, CANCELLED]:
        return FAIL with order.status

return FAIL with lastObservedState
```

Timeouts must reflect service goals and environment traits. Use backoff polling, callbacks, or observable events. Avoid aggressive tight polling that adds load or alters system behavior.

## 6. Tracing causality and linking flow steps

When a flow spans multiple services, you must know which events belong to the original request. Use:

- **Correlation ID:** identifier linking logs, traces, or events of a single business flow.
- **Trace ID and span ID:** distributed tracing identifiers connecting operations across processes.
- **Business ID:** stable business identifier such as `orderId` or `paymentId`.
- **Event ID:** unique identifier for a specific event instance to detect duplicates.

Do not overload one single ID for every role. `orderId` links business activity across events, while `eventId` distinguishes emissions and trace IDs attach to an execution trace as defined by the observability setup.

In test environments, log these identifiers alongside timestamps, service versions, and observed states. When tests fail, the team can pull exact traces and logs instead of scanning unrelated data.

Observability data should suffice for diagnosis without leaking secrets or unnecessary personal data. Tokens, credentials, and sensitive payment details must be masked or stripped from logs.

## 7. Scoping retries, duplicate messages, and ordering

Asynchronous messaging frequently redelivers messages if consumers fail to acknowledge on time or hit transient errors. E2E testing must account for these cases.

### Retries

Retries can occur in clients, services, HTTP libraries, or brokers. Identify:

- Which errors are transient and retryable?
- Which are business or permanent errors requiring immediate stop?
- Retry counts, backoff intervals, and total time limits?
- Whether retry limits prevent cascading load spikes?
- After exhausting retries, where do messages go and who handles them?

Tests should simulate transient failures followed by recovery, sustained errors exhausting retries, and permanent failures. Verify no business effects are duplicated.

### Duplicate messages and idempotency

Many messaging systems provide at-least-once delivery: the same message may arrive multiple times. Consumers must handle duplicates safely if an identical event recurs.

For example, receiving `PaymentSucceeded` twice must not deduct inventory twice or create two shipments. Tests can replay the same `eventId` multiple times and verify the business outcome applies only once per rules.

Idempotency is more than ignoring every second call. Define idempotency keys, storage scope, TTL, handling when the same key carries a different payload, and behavior while the first call is still in flight.

### Event ordering

Not every broker or distributed system guarantees global ordering. If business logic depends on order, clarify the guarantee boundary—such as per partition key or per order ID.

For example, `OrderCancelled` arriving before `PaymentSucceeded` may require different handling than the reverse order. Tests should validate allowed state transitions, late events, duplicate events, and invalid events. Never infer ordering guarantees from one lucky run.

## 8. Testing partial failures and business branches

In multi-service flows, one step may succeed while another fails. This is a partial failure. Tests must focus on how the system preserves integrity and completes, compensates, or transitions to an actionable state.

Scenarios commonly worth considering:

- A service stops responding or responds after timeout.
- Broker becomes temporarily unavailable.
- Consumer finishes work but fails to send acknowledgment.
- Database write succeeds while event publish fails, or vice versa.
- One step succeeds, the next step fails.
- Webhooks arrive repeatedly or out of order.
- A service restarts mid-processing.
- Messages land in the dead-letter queue (DLQ).

For long multi-step workflows, systems may use Sagas. A Saga coordinates local transactions and compensating actions when a step fails. For example, if payment succeeds yet stock cannot be reserved, the system triggers a refund or moves the order to an exception-handling state.

Saga tests must verify both the success path and compensation paths: which steps completed, which compensations ran, final state, and whether retries trigger duplicate compensations. Do not check only that an error message was emitted.

## 9. Selecting test scope based on risk

Not every path needs an E2E spanning all services. Scope according to failure consequences, likelihood, and difficulty of detection.

Criteria to apply:

- **Business value:** does the flow impact money, data, access rights, orders, or critical obligations?
- **Usage frequency:** do many users or systems invoke it frequently?
- **Boundary count:** more services and protocols create more incompatibility risks.
- **Asynchrony:** are there retries, delays, ordering, independent consumers, or converging states?
- **Recoverability:** if a step fails, can the system resume, compensate, or recover?
- **Observability:** can the team link and diagnose steps?
- **Execution and maintenance cost:** do environment, data, and runtime costs match execution frequency?

Distribute evidence across layers:

| Scope | Objective | Example |
| --- | --- | --- |
| Component testing | Verify individual service logic and rules | Order state transitions, duplicate `eventId` handling, amount calculation |
| Integration testing | Verify interfaces and infra at boundaries | Serialization, broker acks, transactions, provider APIs |
| System testing | Verify behavior of an integrated system | Order Service consumes events and updates state accurately |
| Selective E2E | Verify critical business journeys across services | Place order, pay, reserve stock, and confirm order |

Component and integration tests deliver fast feedback and tight fault isolation. E2E should focus on a handful of high-value journeys verifying real coordination. There is no fixed ratio across layers; base scope on architecture and risk.

## 10. Environments, data, and external dependencies

Multi-service testing requires reproducible environments. Before running, specify:

- Versions or builds of every service.
- Broker, database, queue, topic, and subscription configurations.
- Whether external endpoints use live or sandbox targets.
- Initial data, accounts, and access permissions.
- Data creation, cleanup, and collision-avoidance rules across runs.
- Processing deadlines and resource limits.

### Test data

Generate data per scenario with unique identifiers. Avoid relying on a shared order or leftover records from earlier runs. Clean up state in databases, queues, caches, and dependent systems upon completion.

When testing late events or retries, do not delete data before consumers finish. Cleanup logic must understand message lifecycles and background tasks.

### Simulating dependencies

External services can be simulated when testing how the flow reacts to controlled responses. For instance, a Payment Gateway sandbox or mock server can return success, decline, timeout, and connection errors.

However, if risks lie in real provider protocols or behaviors, run dedicated contract or integration tests against the official sandbox. Whenever replacing a service in E2E, document the simulated scope clearly and never claim the real service was verified.

## 11. Observability and diagnosing E2E failures

Failed E2E runs can originate in any participating service. To speed up investigation, every scenario should collect:

- Business IDs, correlation IDs, trace IDs, and event IDs where available.
- Timestamps for request submission, event emission/receipt, and state updates.
- Structured logs from involved services.
- Distributed traces and error spans if supported.
- Queue status, retry counts, DLQ messages, and consumer lag if relevant.
- Service versions, configuration, and environment.
- Last observed state and wait timeout reached.

On timeout, reports should show the last seen state, the latest completed step, and lookup identifiers. A generic "E2E timeout" message fails to distinguish broker lag, consumer crash, or assertions waiting for the wrong state.

Avoid tying tests to brittle log text when status APIs, controlled data, or traces can verify outcomes. Logs and traces aid diagnosis, while primary assertions should rest on defined contracts or business state.

## 12. Practical example: testing an asynchronous ordering flow

Suppose the business requirement states: when a user places an order and payment succeeds, the system reserves inventory, creates a shipping request, and shows the order as confirmed. If stock is insufficient after payment, the system initiates a refund or moves the order to exception handling.

### Primary scope

- **Entry point:** submit order creation request via public API.
- **Outcomes to verify:** order reaches `CONFIRMED`, stock reserved exactly once, and matching shipping request exists.
- **In-scope services:** Order, Payment, Inventory, Shipping, and broker.
- **Simulatable dependencies:** payment gateway sandbox or mock in error-branch tests.
- **Completion criteria:** final state observed within defined timeout—not merely verifying message publish.

### Key scenarios

| Scenario | Condition | Expected outcome |
| --- | --- | --- |
| Payment and stock reservation succeed | Gateway accepts, stock sufficient | Order `CONFIRMED`, payment `PAID`, stock reserved once, shipping request created |
| Payment declined | Gateway returns decline | Order moves to appropriate status, no stock reserved, no shipment created |
| Duplicate payment event delivered | Same `eventId` delivered multiple times | Payment status and stock count update once per business processing rule |
| Transient consumer failure | Inventory Service fails first attempt then recovers | Retry succeeds within limits, no duplicate reservation |
| Insufficient stock after payment | Payment succeeds, Inventory rejects reservation | Saga triggers compensation or moves to defined exception state |
| Late event arrives | Stale event arrives after order cancellation | Order does not revert to invalid state; event handled or logged per rules |
| Processing timeout | Consumer does not finish within deadline | Test fails with state and traces for diagnosis; system alerts or routes to DLQ per design |

### Test flow

```mermaid
sequenceDiagram
    participant T as Test Runner
    participant O as Order Service
    participant P as Payment Service
    participant B as Broker
    participant I as Inventory Service
    participant S as Shipping Service
    T->>O: Submit order (correlationId)
    O->>P: Request payment
    P->>B: Publish PaymentSucceeded
    B-->>O: Deliver PaymentSucceeded
    B-->>I: Deliver PaymentSucceeded
    I->>B: Publish InventoryReserved
    B-->>O: Deliver InventoryReserved
    B-->>S: Deliver InventoryReserved
    S->>B: Publish ShipmentCreated
    T->>O: Poll order status
    O-->>T: CONFIRMED
    T->>I: Verify reservation
    T->>S: Verify shipment request
```

The Test Runner stores `orderId` and `correlationId`, then polls final status within conditions and timeouts. Verification steps read from stable data stores or test APIs on each service. To test duplicate events, the test runner or broker fixture replays the same event ID per scenario design.

One E2E test does not have to run all scenarios above. Keep a representative happy path plus high-risk branches; test deeper retry, ordering, DLQ, and compensation mechanics at integration or service-level system tests. E2E only needs to cover cross-service branches upon which business outcomes depend.

## 13. Completion criteria and reporting

A multi-service scenario should define pass criteria upfront. Examples:

- Input request accepted with a business identifier.
- All observed intermediate states belong to valid state sets.
- Final state appears within agreed deadline.
- Business effects occur the exact expected number of times.
- No related messages stuck unexpectedly in DLQ.
- Participating services and events are traceable via identifiers.
- Test data and resources cleaned up safely.

Reports should record:

1. Scenario objective and boundary.
2. Services, versions, environment, and real vs. simulated dependencies.
3. Initial data, business IDs, and correlation IDs.
4. Observed intermediate and final states.
5. Completion duration, retry counts, and errors encountered.
6. Evidence including logs, traces, queue states, and query outputs.
7. Untested areas or environment limitations.

A `PASS` status means only that the scenario met criteria under executed conditions. It does not prove every event ordering, load level, or failure mode is defect-free.

## 14. Common scoping mistakes

- **Checking only the ingress response:** API returns success before downstream async steps complete.
- **Using fixed wait durations:** creates flaky tests and fails to explain slowdowns.
- **Lacking correlation IDs:** hard to link logs and events of one run across services.
- **Assuming exactly-once event delivery:** misses retries and duplicate deliveries.
- **Assuming global ordering:** tests pass by coincidence in simple setups yet fail when load or partitions shift.
- **Checking only final state:** misses duplicated effects like double stock deductions or duplicate shipments.
- **Mocking every service:** provides zero evidence at high-risk real boundaries.
- **Putting every service into one E2E:** long runtimes, complex environments, and hard-to-locate bugs.
- **Skipping data setup and cleanup:** runs interfere with each other or leave stale messages behind.
- **Omitting limitations:** conclusions get stretched beyond the system slice actually verified.

## 15. Scoping checklist

- [ ] Business objective and risks to verify are clearly described.
- [ ] Entry point, key steps, and exit criteria are defined.
- [ ] Services, sync interfaces, queues, topics, and external dependencies are listed.
- [ ] Valid intermediate states and terminal states are defined.
- [ ] Correlation ID, business ID, or event ID exists for traceability.
- [ ] Retries, duplicate messages, late events, and ordering are accounted for.
- [ ] Partial failures, timeouts, DLQs, and compensations are scoped appropriately.
- [ ] Real and simulated components are clearly documented.
- [ ] Test data is independent, reproducible, and cleanable.
- [ ] Wait conditions are bounded and avoid relying primarily on fixed sleeps.
- [ ] Assertions verify business outcomes and effect counts, not merely message publishing.
- [ ] Reports include versions, environment, states, timings, and diagnostic evidence.

## 16. Key takeaways

- Scope from business objectives and final outcomes, then trace backward through required services and events.
- Integration tests verify boundaries; system tests evaluate an integrated system; E2E verifies a business journey across selected components.
- For asynchronous flows, define intermediate states, final states, and completion deadlines.
- Use correlation IDs, trace IDs, business IDs, and event IDs appropriately to trace flows.
- Test retries, duplicate deliveries, event ordering, partial failures, and compensations according to risk.
- Use bounded condition waits, isolated data preparation, and controlled resource cleanup.
- Do not pack every service into one E2E test; distribute evidence across component, integration, system, and E2E tests.
- Reports must state scope, environment, simulated parts, outcomes, and evidence limits.

## Self-check questions

1. Why is a `202 Accepted` response from an order creation API insufficient to conclude the ordering flow is complete?
2. Distinguish integration testing, system testing, and E2E using a flow spanning multiple services.
3. For an asynchronous flow, how do you define entry points, intermediate states, and exit criteria?
4. Why are bounded condition waits usually more reliable than fixed sleeps?
5. How do correlation IDs, business IDs, and event IDs help diagnose different issues?
6. Design test cases for a message delivered twice and an event arriving out of order.
7. In a Saga, what must be verified when inventory reservation fails after payment succeeded?
8. Scope an E2E flow for a business workflow in your system, specifying real services, simulated dependencies, completion criteria, and evidence limits.
