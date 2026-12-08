# Evaluating Input Controllability and Result Observability

## Learning Objectives

After this lesson, learners can:

- Explain testability and the roles of controllability and observability.
- Evaluate how easily inputs, state, and conditions required to trigger behavior can be set up.
- Evaluate how easily results, final state, errors, and side effects of an operation can be observed.
- Identify testability barriers in design, APIs, data, environments, and operational processes.
- Propose design improvements to control time, data, dependencies, and state deterministically.
- Design observation points via assertions, data state, logs, metrics, traces, and appropriate events.
- Balance testing needs with security, privacy, and production environment integrity.
- Produce an evidence-based testability assessment and turn findings into concrete improvement actions.

## 1. What Is Testability?

Within the scope of **VALIDATION_TESTING_STRATEGY**, testability describes how easily and reliably a condition can be set up, system behavior triggered, results observed, and whether that behavior meets expectations determined. A system with good testability helps the team create scenarios to verify, reproduce bugs, collect evidence, and locate root causes at a reasonable cost.

Testability is not only about whether automated tests can be written. A feature might be testable manually yet very hard to automate if the initial state cannot be set up, results cannot be observed, or it depends on uncontrollable time and external services. Conversely, a design with clear interfaces, deterministic state, and appropriate observation points usually supports manual testing, automated testing, integration testing, and incident investigation alike.

The two core aspects are:

- **Controllability**: the degree to which the system can be put into the state or given the inputs required to trigger the behavior to be tested.
- **Observability**: the degree to which internal state and behavior can be inferred from observable outputs, events, or data.

For example, to test order processing when a payment is declined, the team needs to control the provider's response or use a sandbox with a decline scenario. After the operation, the team needs to observe the order state, transaction, emitted messages, and returned response. If the UI only shows a generic message without knowing whether the order was recorded, the evidence is insufficient to draw a conclusion.

Good testability helps:

- Purposefully create success, error, and boundary cases.
- Reduce reliance on manually prepared data or state.
- Make tests stable, repeatable, and easy to run in parallel.
- Pinpoint the exact step and component causing a failure.
- Shorten investigation and bug-fixing time.
- Support testing rare scenarios such as timeouts, retries, duplicate data, or unavailable dependencies.
- Produce clear evidence for quality and release decisions.

## 2. Input Controllability

Controllability is the ability to set up inputs, state, and environmental conditions so the system executes the exact path to be tested. Inputs are not just data sent in a request. They also include identity, permissions, pre-existing data, time, configuration, dependency state, event ordering, and error conditions.

### 2.1. Types of Inputs to Control

| Input Type | Examples | Evaluation Question |
|---|---|---|
| Business data | Orders, accounts, balances, products | Can valid and boundary data be created on demand? |
| Identity and permissions | Users, roles, tenants, tokens | Can identities with specific permissions be created and revoked safely? |
| Initial state | Pending order, completed transaction | Can the system be put into the required state without depending on another test? |
| Time | Expiring token, schedules, callback timing | Can the clock or point in time be controlled without waiting for real time? |
| External dependencies | Payment provider, email, partner APIs | Can success, error, slow, or unavailable responses be simulated? |
| Load and concurrency | Multiple requests, update contention | Can repeatable load levels and contention orderings be created? |
| Configuration | Feature flags, quotas, retry limits | Can configuration be set explicitly for a test and restored after running? |
| Events and messages | Webhooks, message queues, events | Can events be emitted with valid schema, duplicated, delayed, or out of order? |

A system with low controllability often forces testers to wait for data to appear naturally, use shared accounts, modify the database directly through manual operations, or depend on an unpredictable external service. These approaches make tests hard to reproduce and increase the risk of affecting other environments.

### 2.2. Controlling Through Public Interfaces

Prefer interfaces and mechanisms designed for valid configuration or interaction:

- APIs for creating test data in test environments.
- Fixtures or factories that create data with deterministic state.
- Dependency injection to replace clocks, gateways, or external clients.
- Provider sandboxes with documented response scenarios.
- Environment-specific configuration and controlled feature flags.
- Test data management tools with restricted permissions and cleanup capabilities.

Controlling through public interfaces keeps tests aligned with how the system is used. However, not every scenario can be produced through user-facing APIs. Certain special states may require a test harness or internal fixture enabled only in test environments.

### 2.3. Setting Up Initial State Deterministically

Tests should prepare the required state themselves rather than relying on leftover state from a previous run. For example, a refund test should create or select a valid paid transaction; it should not assume another payment test ran beforehand.

Useful principles:

- Each test owns the data it creates.
- Data has identifiers scoped to the test or run.
- Initial state is explicitly described in setup.
- Cleanup affects only resources owned by the test.
- Tests can run in isolation, repeatedly, and in any order without changing results.
- Hard-to-create states are provided via controlled fixtures or test APIs.

Avoid using overly broad administrative operations to set up state if data can be created with a narrower mechanism. If direct database manipulation is unavoidable in integration tests, manage schemas, permissions, transactions, and cleanup explicitly.

## 3. Result Observability

Observability is the ability to understand the system's state and behavior from the signals the system provides. For testing, observability helps verify expected outcomes and explain why a test failed.

Observable outputs may include:

- Return values, HTTP status, response body, or UI display.
- Data state in the database or storage.
- Emitted events or enqueued messages.
- Structured logs and correlation IDs.
- Metrics on counts, latency, error rates, and resource status.
- Distributed traces for flows spanning multiple components.
- Status of background jobs or asynchronous processes.
- Audit records for sensitive operations or critical changes.

A system with low observability might return only "request received" while the background task is still pending, failed, or processed twice. Without a way to verify the final state, a test might conclude prematurely or require manual waiting.

### 3.1. Distinguishing Output, Logging, Monitoring, and Observability

- **Output** is the direct result of an operation, such as a response or returned status.
- **Logging** records events and information occurring at a point in time.
- **Monitoring** tracks predefined metrics or conditions to detect when the system deviates from thresholds.
- **Observability** is the ability to use output signals, logs, metrics, traces, and context to infer the state or cause of behavior, including unforeseen scenarios.

A system with extensive logs does not necessarily have good observability. If logs lack correlation IDs, lack state information, or contain too much irrelevant information, testers still struggle to connect events into a complete flow.

### 3.2. Observing Business Outcomes

Do not check only superficial technical signals. For example, HTTP 200 only indicates the request was handled at the protocol level; it does not by itself prove the order was created properly, the total amount is accurate, or the payment transaction occurred only once.

Define the postconditions of the behavior:

- Which records must be created, updated, or preserved unchanged?
- Which states are allowed to appear?
- Which events must be emitted and with which identifiers?
- Which side effects must not occur?
- Are there business invariants that must hold after the operation?

For a payment operation, it may be necessary to check the response, transaction state, order state, number of payment records, and emitted events. Choose the level of observation appropriate to the goal; do not assert on irrelevant internal details if assertions at public boundaries already sufficiently prove the behavior.

## 4. Relationship Between Controllability and Observability

The two aspects complement each other. Controllability enables creating the conditions for behavior to occur; observability enables knowing what happened and whether the outcome is correct.

```mermaid
flowchart LR
    A[Set up inputs and state] --> B[Trigger behavior]
    B --> C[System processes]
    C --> D[Collect outputs and signals]
    D --> E[Compare against expected outcome]
    E --> F[Conclusion and evidence]
    C --> G[Log / Metric / Trace / Event]
    G --> D
```

Four situations can occur:

| Controllability | Observability | Implications for Testing |
|---|---|---|
| High | High | Easy to create scenarios, verify, and diagnose; suitable for building stable tests. |
| High | Low | Can trigger behavior, but hard to know the final state or cause of failure. |
| Low | High | Can observe the system, but hard to create the exact conditions to test a specific case. |
| Low | Low | Hard to set up, hard to verify, and hard to reproduce; high testing and investigation cost. |

For example, the team may be able to send an arbitrary payment webhook but cannot instruct the sandbox to return a specific error. Response observability may be good, yet controllability for error scenarios is low. Conversely, a test harness might force a service into an error branch without exposing state, logs, or a transaction ID for verification; in that case controllability is high while observability is low.

## 5. Evaluating Testability Along the Testing Journey

To evaluate systematically, walk through a journey from preparation to conclusion.

### 5.1. Preparing Conditions

Ask:

- Can the required identities, permissions, and data be created?
- Can initial state be set up without running another test?
- Can the clock, random seed, feature flags, and configuration be controlled?
- Can external dependencies be simulated or used via a sandbox?
- Can the environment and data be restored after the test?

### 5.2. Triggering Behavior

Ask:

- Is there a stable interface to trigger the behavior?
- Can boundary data, invalid data, and duplicate requests be sent?
- Can required concurrency or event ordering be created?
- Can timeouts, network errors, slow responses, or dependency unavailability be simulated?
- Does the test require manual steps or waiting for an uncontrollable external event?

### 5.3. Observing and Verifying

Ask:

- Can the final outcome and key intermediate states be observed?
- Can effects on data and related services be verified?
- Do logs, metrics, and traces connect the steps of the same transaction?
- Can the test distinguish product bugs, environment errors, and test timeouts?
- When failing, is there enough evidence to identify the step and component involved?

### 5.4. Reproducing and Cleaning Up

Ask:

- Can it be rerun under the same conditions with consistent results?
- Is the test independent of execution order and other tests?
- Are data and resources cleaned up safely?
- Can tests run in parallel within partitioned resource scopes?
- Are results tied to the commit, version, configuration, and data used?

## 6. Designing to Increase Controllability

Testability should be considered during product design. A few small decisions can significantly reduce testing costs.

### 6.1. Dependency Injection and Dependency Substitution

Instead of letting business logic create connections itself or call external services directly, pass dependencies through constructors or clear interfaces. Tests can provide fake implementations to control responses.

```java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

final class OrderService {
    private final PaymentGateway paymentGateway;

    OrderService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    PaymentResult pay(PaymentRequest request) {
        return paymentGateway.charge(request);
    }
}
```

In unit/component tests, `PaymentGateway` can be replaced by a fake or mock to simulate success, decline, timeout, or exception. Integration tests still need to verify the real adapter and contract with an appropriate environment. Do not use mocks to replace all integration evidence.

### 6.2. Injecting a Clock Instead of Reading System Time Directly

Expiration logic, schedules, or wait durations are hard to test if the system clock is called in many places. Injecting a time abstraction lets tests control points in time.

```java
final class TokenPolicy {
    private final Clock clock;

    TokenPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}

Clock testClock = Clock.fixed(
    Instant.parse("2026-02-10T09:00:00Z"),
    ZoneOffset.UTC
);
TokenPolicy policy = new TokenPolicy(testClock);
```

Tests can check points immediately before, exactly at, and immediately after expiration without waiting in real time. Time zones and boundary comparison rules must be clearly defined.

### 6.3. Controlling Randomness

If an algorithm uses randomness, provide a seed or random-number abstraction so tests can reproduce results. In production, the randomness source must still meet appropriate security requirements; do not use a fixed seed for security purposes just to make testing easier.

For random IDs, tests can verify format and uniqueness per contract and should not depend on a specific value unless the ID generator is intentionally replaced in the test.

### 6.4. Controlling Dependencies and Faults

For HTTP clients, queue consumers, or storage adapters, there should be a way to configure endpoints, timeouts, and responses in test environments. You can use:

- Fake servers or HTTP stubs.
- Test containers for databases, brokers, or caches.
- Provider-supplied sandboxes.
- Controlled fault injection to simulate slowness, disconnects, or errors.
- Alternate adapters at the unit/component level.

It must be clear which tests use fake dependencies and which tests verify real dependencies. If only fakes are used, tests do not prove network configuration, authentication, or runtime compatibility with the real service.

### 6.5. Providing Mechanisms to Create State and Data

Factories, builders, fixtures, or test APIs can create complex states quickly and consistently. For example, `OrderFixture.paidOrder()` can create a valid paid order for a refund test. Fixtures should describe the created state rather than hiding too much behavior or creating hard-to-control shared data.

If a test-only endpoint is needed to create state, that endpoint must be restricted to test environments or protected by strict authorization. Never leave a special access path that could be used in production to bypass business workflows.

## 7. Designing to Increase Observability

The system should provide sufficient signals to verify outcomes and investigate discrepancies.

### 7.1. Returning Clear Results

APIs should have responses and status codes that accurately reflect results per contract. For asynchronous tasks, an "accepted" response must be distinguished from "completed". An operation ID or resource ID can be returned so clients and tests can query status afterward.

Avoid using HTTP 200 for every case if the body does not indicate whether the operation succeeded, is in progress, or failed. Also avoid making tests depend on unstable internal error messages; verify the public error contract.

### 7.2. Structured Logs and Correlation IDs

Structured logs allow filtering by fields rather than parsing free-form text. A transaction traversing multiple services should carry a correlation ID or trace ID to link related logs and traces.

For example, a log event may contain:

```json
{
  "event": "payment_status_updated",
  "correlationId": "test-run-42-order-17",
  "orderId": "order-17",
  "paymentStatus": "DECLINED",
  "service": "payment-adapter"
}
```

This is illustrative data. Do not put tokens, card details, passwords, secrets, or unnecessary personal data into logs. Correlation IDs should be technical identifiers without sensitive information.

### 7.3. Measurable Metrics and State

Useful metrics may include:

- Counts of successful, failed, and timed-out requests.
- Latency by endpoint or transaction type.
- Number of pending tasks and age of the oldest pending task.
- Retry counts, circuit breaker openings, and dependency state.
- Message processing rates and dead-letter message counts.
- Number of records or transactions created by outcome type.

Aggregated metrics support trend analysis, but are usually insufficient to verify an individual test case. To verify a specific transaction, combine the corresponding ID, data state, events, or traces.

### 7.4. Distributed Tracing

For flows crossing multiple services, traces show the spans and duration of each step. They help determine whether a transaction stopped at the gateway, service, database, or provider. For traces to be useful, context must propagate across boundaries and spans must have consistent names, attributes, and statuses.

Traces should not contain sensitive payloads or unnecessary personally identifiable data. Apply appropriate sampling policies so as not to incur excessive cost or storage.

### 7.5. Events and Final State

In asynchronous systems, an emitted event does not mean the business operation has completed. Tests need a way to query final state or wait on a condition with a time bound.

For example, after submitting a refund command, the system may return `PENDING`. The test needs to wait for the status to transition to `COMPLETED` or `FAILED` within a defined deadline. Do not use a fixed sleep and assume the work is finished.

## 8. Testing Hard-to-Control or Hard-to-Observe Scenarios

Some scenarios require deliberate testability design because they occur rarely or are hard to reproduce.

### 8.1. Timeouts and Network Errors

Control timeouts using a fake server or adapter capable of delaying responses, closing connections, or returning errors. Observation should verify:

- Does the client finish within the configured timeout?
- Does it retry the right number of times and for the right error types?
- Do retries use backoff or jitter as designed?
- Is the operation executed repeatedly causing unintended side effects?
- Are the final state and user-facing message appropriate?

### 8.2. Duplicate or Out-of-Order Messages

For queues or webhooks, there must be a way to replay the same message ID, deliver events late, or reorder events. Observe the final state, processing counts, and business invariants. Tests must prove the system handles events idempotently or rejects invalid events per contract.

### 8.3. Contention and Concurrent Updates

To test race conditions, control timing or synchronization points so two operations contend for the same resource simultaneously. Barriers, latches, or test hooks in the test environment can be used. Avoid relying on random sleeps since results are hard to reproduce.

Observation should include final state, record counts, unique constraints, locks, or versions. A test that only verifies both requests received a success response does not prove data consistency.

### 8.4. Rare Data and Error States

Factories and fixtures should be able to produce near-limit data, missing data, stale data, locked states, or missing related records. If a state can only arise after a complex sequence of steps, consider providing an explicit fixture or separating logic to test at the appropriate level.

### 8.5. Failures in Background Jobs

Background jobs should expose status, start/end timestamps, attempt count, and final result. Tests can trigger a job with isolated data, wait on a specific operation ID or status, and then verify effects. There must be a way to clean up queues and prevent one test's job from processing another test's data.

## 9. End-to-End Example: Evaluating Testability of an Order Placement Flow

Suppose a user submits an order creation request. The Order service checks inventory, calls the Payment service, and emits an event for the Notification service to send a confirmation.

### 9.1. Behaviors to Verify

- The order is created with the right product, quantity, and total amount.
- A successful payment transitions the order to the appropriate state.
- A declined payment does not create a paid state.
- Duplicate requests do not create duplicate orders or transactions.
- Notification is emitted after the appropriate business state is recorded.
- Failure from a dependency is handled according to rules and is observable.

### 9.2. Controllability Assessment

| Condition to Create | Supporting Mechanism | Evidence of Controllability |
|---|---|---|
| Buyer and appropriate permissions | API/fixture creating isolated users and roles | Can create users in a deterministic tenant. |
| Product in stock or out of stock | Product fixture or test API | Can set inventory to a deterministic value. |
| Payment success/decline/timeout | Fake gateway or sandbox scenario | Can select response outcome per test case. |
| Duplicate callback | Webhook test client or message fixture | Can send the same event ID multiple times. |
| Processing and expiration time | Clock abstraction or test scheduler | Can advance time in a controlled manner. |
| Two concurrent requests | Barrier or load/concurrency harness | Can synchronize start points to create contention. |

### 9.3. Observability Assessment

| Outcome to Know | Observation Point | Assertion or Evidence |
|---|---|---|
| Order created | API response and order repository | Exactly one order ID and accurate data. |
| Payment completed | Payment state and order state | State matches the gateway outcome. |
| Callback processed once | Payment record, event log, or audit | No duplicate transactions or side effects. |
| Notification emitted | Queue/event test consumer | Event with valid schema and correlation ID. |
| Dependency failed | Error response, logs, metrics, and traces | Clear error type, retry count, and final state. |
| Journey ended | Final order state | State conforms to business rules. |

### 9.4. Identifying Gaps

If the team can stub the Payment gateway yet cannot verify whether the order was created before payment succeeded, observability is lacking in data state. If they can read the database yet cannot force the gateway to return a timeout, controllability is lacking in external dependencies. Improvements should address the exact gap, such as adding a scenario-capable fake gateway and querying order state via a repository or controlled test API.

## 10. Evaluating Testability Across Test Levels

Each test level requires different levels of control and observation.

| Test Level | Controls Needed | Observations Needed |
|---|---|---|
| Unit | Inputs, clock, random, fake dependencies | Return values, exceptions, expected interactions |
| Component | Component configuration, fixtures, out-of-boundary dependencies | Component state, output data, and emitted events |
| Contract | Requests, responses, schemas, and contract versions | Schema mismatches, status, payload, and compatibility result |
| Integration | Database, queue, API, configuration, and isolated data | Storage state, messages, logs, metrics, and traces |
| System/E2E | Identities, data, environment, and dependencies across the journey | End-user outcome and cross-system state |
| Performance | Workload, arrival rate, data, and run duration | Latency, throughput, errors, resources, and business outcomes |
| Security | Roles, permissions, data, and attack conditions within authorized scope | Access decisions, audit, responses, and signs of violation |

It is unnecessary to expose every internal detail to every test. An E2E test should prioritize interfaces and results visible to users or integrated systems. Lower-level tests can observe more detail to diagnose logic. Choose a level of observation sufficient for the test question and avoid coupling to unstable implementation details.

## 11. Design Patterns That Improve Testability

### 11.1. Pure Functions and Low-Side-Effect Logic

Logic that takes inputs and returns outputs without reading/writing global state is usually easy to test. Separating pure computation from network, database, or clock access keeps unit tests deterministic and fast.

### 11.2. Ports and Adapters

Define interfaces for dependencies such as payment gateway, email sender, clock, or storage. Business logic uses the interface; concrete adapters handle technology integration. Tests can swap adapters for fakes at the appropriate level while keeping integration tests for real adapters.

### 11.3. Status APIs and Operation IDs

For asynchronous tasks, provide an operation identifier and a status-query interface with appropriate permissions. This helps clients, tests, and operations know whether work is pending, completed, or failed.

### 11.4. Cross-Service Correlation IDs

Propagate a correlation ID through gateways, services, queues, and workers to connect logs and traces. Tests can use a dedicated ID to locate exact events from a run, avoiding searches by timestamp or shared data.

### 11.5. Test Fixtures and Factories with Clear Contracts

Fixtures should state the produced state and default data. Avoid factories that hide many side effects or call real services automatically. Factories can provide specific methods such as `pendingOrder()`, `paidOrder()`, or `customerWithoutPermission()` to keep tests readable.

### 11.6. Fault Injection and Test Seams

A test seam is a point in the design that allows changing or observing behavior within a testing scope. Fault injection introduces deliberate errors such as timeouts, connection failures, or malformed responses. These mechanisms allow testing error branches without waiting for real outages.

Test seams must be controlled: active only in test environments or under restricted permissions, audited, and never creating a bypass around protections in production.

## 12. Safety Boundaries When Increasing Controllability and Observability

Increasing testability does not mean exposing every state or piece of data to anyone. Testing support mechanisms must comply with security and privacy principles.

- Do not create production endpoints that allow arbitrarily changing payment status, permissions, or data.
- Do not use production credentials in tests without an approved process.
- Do not log tokens, passwords, card data, or sensitive payloads in logs and traces.
- Use synthetic or appropriately sanitized data.
- Grant least-privilege permissions to test runners and test accounts.
- Restrict fault injection to authorized environments and time windows.
- Clearly distinguish sandbox, fake, mock, and real dependencies in reports.
- Ensure cleanup does not delete data outside the test's scope.
- Monitor test operations that may produce side effects such as email, SMS, payments, or webhooks.

A good observation point provides enough evidence without leaking unnecessary data. A good control point creates the right conditions without bypassing the protective rules under test.

## 13. Measuring and Recording Testability

Testability is hard to reduce to a single number. Qualitative evaluation combined with observed data can be used to compare components or track improvements over time.

### 13.1. Evaluation Dimensions

| Dimension | Question | Evidence Examples |
|---|---|---|
| Data setup capability | Can required inputs and states be created? | Fixtures, test APIs, data preparation time. |
| Dependency control | Can dependency responses and errors be simulated? | Fake servers, sandbox scenarios, test containers. |
| Time and concurrency control | Can timeouts, expirations, and race conditions be reproduced? | Clock abstraction, barriers, test schedulers. |
| Outcome observability | Can final state and side effects be verified? | Assertions, repository/API queries, events. |
| Diagnosability | Can steps be linked and root causes found on failure? | Correlation IDs, structured logs, traces. |
| Reproducibility | Do tests run independently and repeatably with stability? | Multi-run results, order/parallel tests. |
| Cleanup capability | Are resources reclaimed safely? | Cleanup hooks, namespaces, leftover data checks. |

### 13.2. Supporting Indicators

Teams can track:

- Time to prepare data and initial state.
- Percentage of tests that can run independently.
- Rate of flaky or order-dependent tests.
- Time from test failure to root-cause identification.
- Percentage of failures clearly classified as product bug, environment issue, or test issue.
- Percentage of critical behaviors with sufficient observation points to verify.
- Time to reproduce a known failure scenario.
- Number of setup/cleanup steps still performed manually.

These indicators reflect different dimensions. For instance, a high rate of independent tests does not prove logs and traces are sufficient; low investigation time might stem from simple tests rather than high system-wide observability. Interpret metrics alongside context and concrete evidence.

### 13.3. Testability Assessment Record

A concise assessment record can include:

- Component, journey, or API being evaluated.
- Behaviors and risks to test.
- Required inputs/states and how they are created.
- Controllable dependencies and parts not yet controllable.
- Observable outputs, states, and signals.
- Difficulties in reproduction or diagnosis.
- Security, permission, and environment constraints.
- Proposed improvements, owners, and completion evidence.

Do not assign a score and declare a component "testable" without stating conditions. Describe which behaviors are easy to test, which remain difficult, and which risks need to be addressed.

## 14. Process for Improving Testability

Teams can follow this sequence:

1. **Select critical behavior**: identify the requirement, journey, or risk to test.
2. **Describe input conditions**: list data, identity, permissions, time, configuration, state, and dependencies.
3. **Assess controllability**: determine how each condition is created and where manual or external dependencies remain.
4. **Describe outcomes to observe**: identify outputs, final states, data, events, and side effects.
5. **Assess observability**: check whether signals are clear, linkable, and safe.
6. **Attempt reproduction**: run the test in isolation, repeatedly, in reverse order, or inject controlled faults to verify control and observation.
7. **Identify gaps**: classify issues by design, data, environment, dependency, or missing observation points.
8. **Propose small improvements**: add appropriate fixtures, dependency injection, clocks, test seams, operation IDs, assertions, or correlation IDs.
9. **Verify safety boundaries**: confirm test mechanisms do not open permissions or expose out-of-scope data.
10. **Re-measure and record**: compare setup time, stability, diagnosis time, and evidence after improvements.

## 15. Common Pitfalls

- **Thinking of inputs only as requests**: ignoring state, permissions, time, and dependencies. List all conditions affecting behavior.
- **Using shared data**: tests become order-dependent or alter results. Create isolated data and manage ownership.
- **Relying on real time**: expiration or async tests wait too long and become flaky. Control the clock or wait on conditions with timeouts.
- **Inability to simulate dependency failures**: timeout and decline branches go untested. Use fakes, sandboxes, or controlled fault injection.
- **Checking only HTTP status**: missing corrupted data state and unintended side effects. Verify business postconditions.
- **Excessive logging without context**: hard to connect events of a transaction. Use structured logs and correlation IDs.
- **Observing only internal state**: tests become tightly coupled to implementation details. Choose observation boundaries aligned with the goal.
- **Creating unprotected test hooks**: testing mechanisms can be abused to alter production state. Restrict environments and permissions.
- **Using mocks to replace all integrations**: tests fail to prove real configuration and contracts. Add necessary contract/integration tests.
- **Not verifying cleanup**: leftover data and resources affect subsequent tests. Scope cleanup to owned resources.
- **Assessing testability by gut feel**: lacking evidence on setup time or reproducibility. Run experiments and record results.

## 16. Self-Check

Before concluding that a component has adequate testability, ask yourself:

- Can all required inputs, identities, permissions, and states be created?
- Can time, randomness, configuration, and external dependencies be controlled?
- Can timeouts, errors, boundary data, duplicate messages, and concurrent operations be created?
- Does each test prepare its own conditions and run independently?
- Can final outcomes and important side effects be observed?
- Do outputs, states, logs, metrics, and traces have enough context for verification?
- Can events belonging to the same transaction be linked?
- When a test fails, can product bugs be distinguished from environment or test failures?
- Are data and resources cleaned up safely?
- Do control and observation points comply with security, privacy, and authorization?
- Is there before/after evidence confirming the testability improvement worked?

## Conclusion

Testability depends on whether the team can proactively create conditions and observe outcomes deterministically. Controllability helps set up data, state, time, and dependency responses; observability helps verify outputs, final states, events, and root causes when errors occur. When a design has clear dependency interfaces, repeatable fixtures, controllable clocks, contextual observation points, and appropriate security boundaries, test levels become stable, easy to diagnose, and less costly. Testability evaluations should rely on concrete behaviors and evidence, then translate gaps into verifiable design improvements.
