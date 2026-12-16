# The Test Pyramid as a Reference Model

A team developing a learning management system has 600 end-to-end UI tests, 40 service tests, and only 12 unit tests. For every small change, the pipeline takes nearly an hour; when a test turns red, the team often has to inspect videos, browser logs, and multiple services to find the cause. Some tests fail due to shared data or waiting too long for background jobs. Meanwhile, critical grading and authorization rules have not been adequately verified at the logic level.

The test pyramid is a visual model for thinking about how to distribute tests across levels. The common depiction places many small, fast tests at the base; fewer service/integration tests in the middle; and a limited number of UI/end-to-end tests at the top. The core idea is to select the level capable of verifying an objective with fast feedback, reasonable cost, and easily diagnosable failures.

**The pyramid is a heuristic (a reference model), not a law or mandatory ratio.** No universal formula such as 70% unit, 20% integration, 10% UI fits every system. Architecture, risks, data, protocols, deployment style, and observability may require a system to adopt a different test shape. What matters is that every test has a clear purpose, runs at an appropriate boundary, and provides credible evidence.

This lesson belongs to the **Scope Balance** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose between manual and automated testing, log defects, and evaluate risk-based coverage. This lesson helps you select an appropriate test structure instead of chasing raw counts or a fixed pyramid shape.

## Learning Objectives

After this lesson, you can:

1. Explain the purpose and limitations of the test pyramid.
2. Distinguish unit, service/component, integration, API/contract, and UI/end-to-end tests.
3. Compare test levels by feedback speed, execution cost, maintenance cost, and diagnostic precision.
4. Select test levels based on test objectives, architectural boundaries, and risk.
5. Recognize UI-heavy test suites, implementation-coupled unit tests, and uncontrolled integration tests.
6. Design a testing strategy for event-driven, asynchronous systems with message brokers.
7. Design a testing strategy for data-heavy systems, ETL pipelines, and large datasets.
8. Combine test doubles, contract tests, and integration tests without creating false confidence.
9. Determine when to keep an end-to-end journey and when to push conditions down to lower layers.
10. Build a test portfolio balanced across feedback, cost, diagnostics, and risk.

## 1. What Is the Test Pyramid?

The test pyramid is commonly drawn with three layers:

~~~text
                 /\
                / UI \
               / E2E  \
              /--------\
             / Service  \
            / Integration\
           /--------------\
          /   Unit tests   \
         /__________________\

     Many fast tests at the base
     Fewer integration tests in the middle
     Selected journeys at the apex
~~~

The diagram suggests a distribution tendency, not absolute counts. The base typically has many tests because small pieces of logic can be checked quickly and in isolation. The middle layer verifies interactions between components and contracts. The apex verifies selected complete user journeys through the real system.

### 1.1. Why Is This Model Useful?

The model prompts teams to consider four questions:

- Can a rule be verified at a lower layer with a clear oracle?
- Is real component integration needed to prove a contract or side effect?
- Does a journey need to run through the UI to verify wiring and experience?
- Are the cost and feedback time of each test commensurate with its value?

If every condition is tested via the UI, the suite typically becomes slow and failures are hard to locate. If only unit tests exist, the team may miss wiring, serialization, configuration, server-side permissions, or real integrations.

### 1.2. Why Is It Only a Heuristic?

Different systems have different characteristics:

- An algorithm library may need extensive unit/property tests and almost no UI tests.
- A CRUD application may need many API/component tests and a few UI journeys.
- An event-driven system needs to verify message contracts, ordering, retries, and consumer behavior.
- A data analytics platform needs to verify schemas, transformations, reconciliation, and data quality.
- A hardware device or specialized interface product may need many system/hardware tests.

Therefore, do not force every project into the same shape. Use the pyramid to spot imbalances and raise questions, then adapt based on architecture and risk.

### 1.3. The Pyramid Is Not a Percentage Target

A team does not need to hit a fixed unit/service/UI percentage to claim it has a test pyramid. Instead, check:

- Do tests cover critical risks?
- Do fast tests catch logic defects early?
- Are integration boundaries verified?
- Do core user journeys have end-to-end evidence?
- Are failures easy to diagnose and reproduce?
- Does the pipeline respond within the timeframe the team needs?

## 2. Test Layers and Their Objectives

### 2.1. Unit Tests

Unit tests verify a small unit such as a function, method, or class in an isolated scope. They typically focus on inputs/outputs, decision branches, invariants, or component behavior.

Examples in a learning platform:

- Calculating final grades from score components.
- Checking deadlines that allow or reject submissions.
- Calculating remaining capacity.
- Applying submission status classification rules.
- Enforcing a policy that a student can hold only one valid registration.

Unit tests typically:

- Run fast.
- Allow easy creation of many inputs and boundary values.
- Produce failure messages close to the offending logic.
- Have minimal reliance on networks, databases, or browsers.

However, unit tests do not by themselves prove database constraints, message delivery, HTTP serialization, or overall system behavior.

### 2.2. Component / Service Tests

Component or service tests verify the behavior of a component across a relatively clear boundary. A component may comprise multiple classes, business logic, internal adapters, or a service running in a test environment.

Examples:

- An enrollment service handling registration with a test repository and a fake event publisher.
- An API service verifying requests, authorization, and response contracts.
- A worker processing a message and updating state.
- A file-processing service verifying metadata, validation, and conversion output.

Service tests typically balance speed and realism. They exercise multiple pieces of logic together while substituting out-of-scope dependencies with fakes or stubs.

### 2.3. Integration Tests

Integration tests verify that two or more components collaborate correctly across a boundary:

- Service with a real database or compatible database engine.
- Producer with a message broker.
- API gateway with an authentication provider.
- Worker with object storage.
- Application with a search index.
- Migration with schemas and legacy data.

Integration tests are valuable when defects can appear in transactions, serialization, locking, configuration, protocols, or wiring. They generally require more setup and operational effort than unit tests.

### 2.4. API and Contract Tests

API tests verify behavior through HTTP/RPC interfaces or service APIs:

- Status codes and response schemas.
- Validation and error codes.
- Authentication/authorization.
- Business behavior exposed via API.
- Idempotency and pagination.

Contract tests check the agreement between provider and consumer: fields, types, enums, required/optional semantics, event schemas, or protocols. Contract tests run faster than an E2E journey, though they do not prove all real dependencies are working.

API/contract tests can sit in the service or integration layer depending on actual scope and dependencies; the layer name matters less than stating clearly which components are real and which are substituted.

### 2.5. UI and End-to-End Tests

UI tests interact via a browser, mobile app, or user interface. E2E tests traverse a journey that may span multiple components and services.

Example:

1. Student logs in.
2. Opens a course open for registration.
3. Selects a class with available seats.
4. Confirms registration.
5. Sees the successful registration status in the list.

UI/E2E tests can catch defects in wiring, navigation, rendering, sessions, integration, and end-to-end experience. However, they carry many dependencies, tend to be slower, are sensitive to data and UI changes, and failures can originate from multiple layers.

### 2.6. Acceptance Tests

Acceptance tests verify that the product meets agreed acceptance criteria or user tasks. They can be executed at the API, UI, workflow level, or through user/business evaluation. Acceptance is a test objective/type by test basis; it does not have to run through the UI.

## 3. Comparing Speed, Cost, and Diagnostic Precision

The trends below are common patterns, not absolute guarantees.

| Level | Feedback speed | Execution cost | Maintenance cost | Typical diagnostic precision |
| --- | --- | --- | --- | --- |
| Unit | Very fast | Low | Low to moderate | High, if tests are focused |
| Component/service | Fast | Low to moderate | Moderate | Fairly high |
| API/contract | Fast to moderate | Low to moderate | Moderate | Fairly high, tied to boundaries |
| Integration | Moderate | Moderate to high | Moderate to high | Moderate to fair |
| UI/E2E | Slower | High | High | Can be lower due to many layers involved |

### 3.1. Feedback Speed

Feedback speed is the time from when a change is tested until the team receives actionable results.

Fast unit tests give developers immediate feedback within the coding loop. Integration tests may require containers, databases, brokers, or networks. UI/E2E tests may require browsers/devices, seeded data, and multiple services ready.

Do not measure runtime alone. Account for:

- Runner queue wait time.
- Setup/teardown.
- Async wait time.
- Artifact collection.
- Failure analysis time.

### 3.2. Execution Cost

Execution cost includes:

- CPU/RAM and runners.
- Databases, brokers, browsers/devices.
- Ephemeral or shared environments.
- Test data and cleanup.
- Operational and observability overhead.

A fast test requiring an expensive environment still incurs significant cost. Conversely, a few E2E tests run before release can be worthwhile if they protect critical journeys.

### 3.3. Maintenance Cost

Tests need updates when requirements, contracts, UI, fixtures, or dependencies change. Tests coupled to implementation details can break during refactoring even when behavior remains correct. E2E tests relying on brittle selectors or shared data often carry high maintenance costs.

Prefer assertions based on contracts and behavior. When valid changes occur, update the test basis and expected results in a controlled manner; never alter tests merely to turn a pipeline green.

### 3.4. Diagnostic Precision

A test with good diagnostic precision narrows down the location and category of the cause:

- Unit test fails on one function with a specific input: narrow investigation scope.
- Service test fails on a contract or fake dependency: points to a component logic issue.
- Integration test fails: may involve wiring, protocol, transaction, or dependency.
- E2E fails: could be UI, API, auth, data, network, worker, or service.

E2E tests are not inherently hard to diagnose if observability is strong. Traces, request IDs, screenshots, browser consoles, backend logs, and fixture snapshots can clarify failures. Still, having many participating layers means pinpointing the cause often requires more evidence.

## 4. Choosing Levels by Test Objective

Do not begin by asking "Which layer of the pyramid does this test belong to?" Begin by asking "What needs to be proven?"

### 4.1. Testing Pure Logic at the Unit Level

Choose unit tests when:

- Rules have clear inputs/outputs.
- Many boundary values can be generated.
- Real dependencies do not need proof.
- Fast feedback and narrow diagnosis are desired.

Examples: grade calculation, discounts, deadline conditions, state classification.

### 4.2. Testing Component/Service Behavior

Choose service tests when:

- Multiple classes need to collaborate within one service.
- Validation, policy, and orchestration need verification.
- External dependencies can be substituted via interfaces.
- Responses or recorded side effects need verification.

Example: an enrollment service with a fake repository and a recording event publisher.

### 4.3. Testing Real Contracts and Boundaries at the Integration Level

Choose integration tests when:

- Protocols/serialization carry risk.
- Database constraints or transactions matter.
- Message brokers, queues, caches, or storage have semantics needing verification.
- Real configuration and wiring need verification.

Example: verifying a unique constraint prevents duplicate registrations under two competing requests.

### 4.4. Testing Journeys at the UI/E2E Level

Choose UI/E2E when:

- Defects only appear when multiple layers collaborate.
- Core user journeys need proof.
- Navigation, sessions, rendering, or interactions are part of the objective.
- Selected representative configurations need end-to-end verification.

Keep E2E focused and backed by stable data. Do not use the UI to check every boundary value of a business rule when unit/API tests can do so faster and more clearly.

### 4.5. Using Multiple Layers for Critical Risks

A high risk may require evidence across multiple layers:

- Unit tests for rules.
- Integration tests for transactions or policy enforcement.
- E2E tests for a representative journey.

These tests are not redundant if each proves a distinct aspect. The goal is deliberate defense-in-depth, not repeating the same assertion at every layer.

## 5. Example: One Requirement Across Multiple Layers

Requirement:

> An ACTIVE student can enroll in an OPEN class with available seats; the system must not exceed capacity and must not create duplicate registrations when the client retries the same operation.

| Layer | Test objective | Evidence |
| --- | --- | --- |
| Unit | Policy accurately evaluates ACTIVE/OPEN/capacity conditions | Return values and branch outcomes |
| Service | Enrollment service creates registration and emits event properly | Fake records and captured events |
| API | Valid request returns correct contract; invalid request returns error code | Request/response |
| Integration | Database constraint/transaction preserves capacity and uniqueness | DB state under concurrency |
| E2E | Student completes enrollment journey and sees correct status | UI, API trace, and registration state |

There is no need to copy one identical test case across five layers. Assign distinct objectives per layer to avoid duplicate tests while still guarding critical boundaries.

## 6. Anti-Pattern: Too Many Tests at the UI Layer

### 6.1. UI Suite Becomes the Only Regression Suite

Symptoms:

- Every business rule is tested via a browser.
- Tests require many setup steps through the UI.
- Pipelines take a long time.
- Failures frequently stem from selectors, timing, or shared data.
- One UI change breaks hundreds of tests.

Consequences:

- Slow feedback.
- High runner and maintenance costs.
- Difficulty distinguishing business logic bugs from UI bugs.
- Boundary and data combinations do not scale easily.

Solutions:

- Push pure logic down to unit tests.
- Use service/API tests for business behavior and contracts.
- Reserve UI/E2E for critical journeys, rendering, and interactions.
- Use fixture APIs or controlled seeding for setup.

### 6.2. One E2E Test Checking Too Many Objectives

For example, a single test creates a user, creates a class, enrolls, pays, submits homework, grades it, and exports a report. If it fails at the end, it is hard to know whether an earlier step produced bad state.

Split by journey or objective. You can keep a long E2E journey if the entire flow itself is a risk needing protection, but do not make it the sole way individual rules are verified.

### 6.3. Using Fixed Sleeps for Synchronization

Fixed waits do not guarantee a worker has processed a message. They make tests slow and flaky when environments fluctuate.

Prefer:

- Polling a condition with a bounded timeout.
- Awaiting an appropriate event or test hook.
- Using correlation IDs to query an operation.
- Verifying eventual consistency per contract.

### 6.4. Layout-Dependent Selectors

Selectors based on position, auto-generated CSS classes, or deep DOM structures break easily. Use semantic locators, accessible names, or managed test IDs. A test ID does not replace accessibility testing; it simply provides a stable anchor.

## 7. Anti-Pattern: Over-Isolated or Implementation-Coupled Unit Tests

### 7.1. Mocking Everything

If a test mocks every dependency and only asserts that methods were called in a certain order, it can PASS even when actual behavior is broken.

For example, a test asserts `repository.save()` was called once without checking whether the saved record has the right owner, state, and total.

Solutions:

- Assert meaningful outcomes and invariants.
- Use behavioral fakes when appropriate.
- Maintain integration tests verifying real adapters/databases.
- Mock only boundaries requiring isolation, not every internal object.

### 7.2. Testing Private Implementation

Tests coupled to private method names, helper call counts, or internal structure break during refactoring even when behavior is unchanged. Prefer public contracts or behavior at appropriate boundaries.

White-box tests can still be useful for complex algorithms or internal invariants, but they require justification and should avoid locking down implementation unnecessarily.

### 7.3. Micro-Unit Tests That Prove No Behavior

Testing a trivial getter/setter or checking a single line of code inflates counts while offering little risk protection. Group assertions around logical objectives and focus on meaningful behavior.

### 7.4. Test Logic and Oracle Sharing the Same Algorithm

If a test computes expected results using the same production function, the same defect appears in both actual and expected values. Use independent reference data, simpler verified formulas, invariants, or reviewed examples.

## 8. Service Tests and Contract Tests as the Middle Layer

The middle layer is not a single test type. It can hold component, service, API, contract, and integration tests with varying degrees of real dependencies.

### 8.1. Service / Component Tests

Verify a component through its public interface:

- Request/command entering the service.
- Business outcome.
- State written to a test repository.
- Captured events/notifications.
- Error mapping.

Fake repositories, fixed clocks, recording publishers, or stub gateways can be used.

### 8.2. Consumer / Provider Contracts

Contract tests verify the provider meets the structure and semantics relied upon by the consumer:

- Required/optional fields.
- Data types and enums.
- Error responses.
- Version compatibility.
- Event schemas.
- Backward/forward compatibility.

Contract tests do not prove the entire provider deployment works, but they catch consumer-breaking changes early.

### 8.3. When Is Real Integration Needed?

Use real components when defects could reside in:

- Database transactions/locking.
- Broker acknowledgments/retries.
- Storage permissions.
- Real client/server serialization.
- Authentication providers.
- Configuration and wiring.

Integration environments should have dedicated namespaces, fixtures, and cleanup. State clearly which components are real and which are substituted.

## 9. Strategy for Event-Driven Systems

Event-driven systems involve producers, brokers, consumers, retries, dead-letter queues, and asynchronous processing. The traditional test pyramid must be adapted because much of the behavior cannot be observed from a synchronous request response alone.

### 9.1. Layers to Verify

**Unit:**

- Domain event mapping.
- Event emission rules.
- Idempotency decisions.
- Retry policies.
- State transitions when handling messages.

**Service/component:**

- Consumer handling messages with recording repositories/publishers.
- Handler processing duplicate events.
- Outbox publisher selecting and marking events.
- Error mapping and retry classification.

**Contract:**

- Event schema and version.
- Required fields, event type, key, and metadata.
- Compatibility between producer and consumer.
- Ordering, partition key, or correlation ID semantics if specified by the contract.

**Integration:**

- Producer publishing to a real or compatible test broker.
- Consumer subscribing and acking/nacking.
- Retry and dead-letter routing.
- Transaction/outbox behavior.
- Ordering within the scope guaranteed by the broker.

**E2E:**

- Selected representative journeys from command to final state.
- Tracking an event across critical services.
- Verifying users observe the final outcome.

### 9.2. Do Not Assert Immediately After Emitting an Event

An API returning `202` or a producer publishing successfully does not prove the consumer has finished processing. With eventual consistency:

1. Send a command with a correlation/operation ID.
2. Observe state via a read model or event test interface.
3. Wait conditionally up to a reasonable timeout.
4. Assert final state and side effects.
5. Collect traces on timeout.

Never use fixed sleeps. Timeouts must reflect the test environment's contract/SLO and report clearly on expiration.

### 9.3. Idempotency and Duplicate Delivery

Brokers may redeliver messages. Tests should verify:

- Duplicate event IDs are processed according to committed semantics.
- Side effects are not unintentionally duplicated.
- The consumer records processing state.
- Retries after transient failures do not drop messages.
- Poison messages are routed to dead-letter per policy.

Do not assume exactly-once delivery simply because a broker or framework uses that phrase. Identify actual guarantees at each boundary and test observable behavior.

### 9.4. Ordering and Concurrency

If business logic requires ordering:

- Identify the ordering key.
- Send events with explicit sequence/version numbers.
- Verify the consumer processes guaranteed ordering properly.
- Test late-arriving or duplicate events.
- Test two consumers competing on the same entity.

Do not assert global ordering if the broker guarantees ordering only within a partition or key.

### 9.5. An Event-Driven Test Harness

A useful harness can provide:

- Test broker instance or container.
- Per-run isolated topic/queue namespaces.
- Producer test client.
- Consumer observation or read model access.
- Correlation IDs.
- Conditional timeouts.
- Cleanup and logs/traces.

Never build a test harness that bypasses authorization or alters production transaction semantics.

## 10. Strategy for Data-Heavy Systems

Data-heavy systems handle large data volumes, multi-stage pipelines, ETL/ELT, reports, machine learning features, or batch jobs. Row counts and runtimes make relying solely on UI/E2E impractical.

### 10.1. Appropriate Test Layers

**Unit:**

- Transformation functions.
- Mapping and normalization.
- Null/default rules.
- Calculations and rounding.
- Single-record validation.

**Component/service:**

- One pipeline stage with input fixtures and output schemas.
- Batch processor with fake storage.
- Aggregation service with a small dataset and clear expected results.

**Data contract/schema:**

- Column names/types/nullability.
- Enum/domain constraints.
- Schema evolution.
- Required keys and referential relationships.

**Integration:**

- Connections to databases, object storage, or warehouses.
- Partitioning and checkpoints.
- Transaction/commit semantics.
- Job orchestration and retries.

**System/data reconciliation:**

- Row counts and aggregate totals.
- Completeness and freshness.
- Duplicate detection.
- Referential integrity.
- Source-to-target reconciliation.

### 10.2. Small Datasets with Exact Expected Results

Build small fixtures representing key conditions:

- Normal values.
- Null/missing values.
- Duplicates.
- Boundaries.
- Late-arriving records.
- Out-of-order records.
- Invalid schemas.
- Empty partitions.

Expected outputs can be computed independently and saved as reviewed golden datasets. You do not need the entire production dataset to verify logic.

### 10.3. Invariants and Reconciliation

For example, a grade aggregation pipeline:

- Total input submissions must be accounted for by accepted, rejected, and duplicate counts.
- Final grades fall within permitted bounds.
- Each submission belongs to the valid student and assignment.
- Class aggregates match sums of detail records per rules.

Reconciliation tests check consistency across stages or data sources. If valid filtering exists, formulas must explicitly show excluded counts and reasons.

### 10.4. Property-Based and Metamorphic Tests

For large datasets or cases where listing expected outputs for every input is impractical, test properties:

- Sorting neither drops nor duplicates records.
- Normalizing then serializing/parsing preserves semantics.
- Splitting a batch into partitions does not change aggregates when operations satisfy the required property.
- Re-running an idempotent job does not double-count totals.
- Reordering inputs does not change outcomes when order is insignificant.

Apply properties only when business rules and math actually hold them. For example, floating-point addition can vary with rounding order; do not assume every aggregation is strictly associative.

### 10.5. Sampling and Large-Data Testing

Sampling helps quickly inspect large datasets, but does not replace checking all critical invariants. Combine:

- Full checks for schemas, counts, or efficiently computable constraints.
- Sampling for complex content verification.
- Partition-level checks.
- Stratified samples by source, time, tenant, or record type.
- Performance/load tests on representative volumes.

Document sampling strategy, seed, and scope. Never conclude an entire dataset is valid from one small sample.

### 10.6. Data Quality and Drift

Monitor:

- Completeness.
- Validity.
- Uniqueness.
- Consistency.
- Timeliness/freshness.
- Distribution drift.
- Referential integrity.

Thresholds should be grounded in baselines and business rules. A shifted distribution is not automatically a defect; it may reflect user behavior or seasonality. Distinguish anomaly alerts from data-corruption conclusions.

## 11. Choosing a Test Portfolio Shape Instead of Mechanical Rules

Some systems fit the classic pyramid; others resemble a diamond, trophy, honeycomb, or custom structure. The shape name matters less than the distribution of evidence.

### 11.1. Service / API Applications

May feature:

- Many unit tests for domain logic.
- Many service/API tests for behavior and contracts.
- Integration tests for databases, queues, and identity.
- Selected UI/E2E journeys.

The service/API layer may exceed the unit layer if risk concentrates at boundaries and orchestration.

### 11.2. UI-Heavy Applications

May need extra UI component, visual, and accessibility tests while still keeping business logic at appropriate lower layers. Not every UI test is an E2E test; component tests can run fast and in isolation.

### 11.3. Event-Driven Systems

The portfolio may emphasize:

- Event schemas/contracts.
- Consumer component tests.
- Broker integration tests.
- Retries, idempotency, ordering, and outbox.
- Fewer E2E tests, supplemented by cross-workflow tracing.

### 11.4. Data-Heavy Systems

The portfolio may emphasize:

- Transform/unit/property tests.
- Schema/data contract tests.
- Pipeline-stage tests.
- Warehouse/storage integration.
- Reconciliation and data quality.
- Volume/performance tests.

The UI may be purely a presentation layer and not the right place to verify data correctness.

### 11.5. Legacy or Hard-to-Isolate Systems

You can start with characterization tests at service/API boundaries, contract tests for dependencies, and selected E2E smoke tests. Then extract high-risk logic into unit/component-testable units. You do not need to rewrite everything before increasing evidence.

## 12. Anti-Patterns When Building a Test Portfolio

| Anti-pattern | Consequence | How to improve |
| --- | --- | --- |
| All tests at the UI layer | Slow, flaky, hard-to-locate failures | Push rules to unit/service; retain necessary journeys |
| Only unit tests | Misses wiring, protocols, databases, and workflows | Add contract/integration/E2E per risk |
| Mocking every dependency | False confidence, real boundaries untested | Choose real dependencies in integration tests |
| One overly long E2E test | Many possible causes for a single failure | Split objectives; keep representative journeys |
| Fixed sleeps for async | Slow and unstable | Await state/event with timeouts |
| Shared mutable data | Tests interfere with each other | Separate namespaces and fixtures |
| Asserting implementation details | Valid refactors break tests | Assert contracts and behavior |
| Duplicate tests across every layer | High cost without extra coverage | Assign distinct objectives per layer |
| Looking only at test counts | Unclear whether risks are protected | Trace requirements/rules/risks |
| Running tests without risk alignment | Pipeline wasted on low-value tests | Align cadence and release gates with risk |
| Lack of observability | E2E and async failures hard to investigate | Correlation IDs, logs, traces, artifacts |
| Using only samples for data quality | Misses rare or partition-concentrated errors | Combine full invariants, partitions, and sampling |

## 13. Designing Feedback Loops and Schedules

Not every test needs to run on every commit. Schedules must balance feedback speed, resources, and risk.

| Timing | Typically suitable tests | Objective |
| --- | --- | --- |
| Coding locally | Fast unit and component tests | Instant feedback |
| Pull request | Unit, service, contract, critical integration | Catch regressions early |
| Post-merge | Broader regression, integration | Verify integration |
| Nightly | Configuration matrices, event/data pipelines, long tests | Expand condition coverage |
| Pre-release | Risk-based regression, E2E journeys, migrations | Release evidence |
| Post-deployment | Smoke/synthetic checks | Verify real environment |

### 13.1. Release Gates

A release gate is a mandatory set of conditions prior to release. Gates should be risk-based:

- Critical security tests must PASS.
- Financial/data invariants must hold.
- Migrations and rollback/recovery require evidence.
- Core E2E journeys must work.
- Untested risks must be formally accepted or mitigated.

Do not set a gate solely on total percentage coverage if it masks failing critical risks.

### 13.2. Managing Slow or Flaky Tests

Slow tests can move to nightly or risk-triggered runs after assessing feedback impact. Flaky tests require an owner, evidence, resolution deadline, and explicit quarantine status. Never count quarantined tests as PASS evidence.

### 13.3. Measuring Diagnosis Time

Track not only runtime, but also:

- Time from failure to identifying the failing layer.
- False alarm rate.
- Retry counts.
- Rate of tests rerun due to environment issues.
- Maintenance effort.

A fast suite with many false positives can make effective feedback slower than a longer, trustworthy suite.

## 14. Worked Design: Choosing Tests for an Event-Driven Enrollment System

### 14.1. Context

When a student enrolls in a class:

1. Enrollment API authenticates the request.
2. Service checks eligibility and capacity.
3. Database creates the registration.
4. Outbox records a `RegistrationConfirmed` event within the transaction.
5. Publisher forwards the event to the broker.
6. Notification worker sends a notification.
7. Read model updates the enrollment list.

Key risks:

- Exceeding capacity during two concurrent requests.
- Creating duplicate registrations on retry.
- Committing registration while losing the event.
- Consumer processing a duplicate event and sending two notifications.
- Read model updating late or incorrectly.
- UI displaying success despite operation failure.

### 14.2. Decomposing Test Objectives

| Objective | Suitable layer | Why |
| --- | --- | --- |
| Eligibility and capacity policy | Unit | Logic with clear inputs/outputs needing many boundaries |
| Service creates registration and outbox record | Service/component | Checks orchestration and service transaction boundary |
| Unique constraint and last-seat race | Integration/concurrency | Requires real database semantics |
| Event schema and version | Contract | Protects producer/consumer compatibility |
| Outbox publisher and broker acknowledgment | Integration | Must verify protocol and delivery |
| Consumer idempotency | Component + broker integration | Checks logic and duplicate delivery |
| Read model update | Integration/component | Verifies projection and eventual consistency |
| Student enrolls and sees status | E2E | One key user journey |

### 14.3. A Concrete Test Suite

**Unit tests**

- ACTIVE + OPEN + seats available → eligible.
- INACTIVE → rejected.
- CLOSED → rejected.
- Capacity at max → rejected.
- Student already enrolled → follows duplicate semantics.

**Service tests**

- When policy permits, service creates registration.
- Outbox record contains accurate registration ID and event version.
- When repository fails, service returns error and does not fake a committed event.
- Retrying with the same operation key returns a contract-consistent result.

**Integration tests**

- Two requests competing for the last seat do not exceed capacity.
- Database transaction writes registration and outbox atomically.
- Publisher emits event and marks outbox per protocol.
- Consumer acks/nacks and retries per policy.

**Contract tests**

- `RegistrationConfirmed` includes event ID, registration ID, schema version, and `occurred-at`.
- Consumer accepts current schema and handles compatible versions per policy.
- Required fields and enums are verified.

**E2E tests**

- Student logs in, chooses an available class, enrolls, and sees status.
- One journey checking final notification if notification is critical to user experience.

### 14.4. What Not to Do

- Do not test every eligibility combination through the browser.
- Do not use fixed wait durations to await notifications.
- Do not mock the database in concurrency proof tests.
- Do not assume publish success means the consumer has processed the event.
- Do not assert global event ordering if the broker does not guarantee it.
- Do not use one E2E test to replace contract and integration tests.

### 14.5. Observability and Diagnosis

Each operation should include:

- Operation/correlation ID.
- Registration ID.
- Outbox event ID.
- Broker message ID.
- Consumer processing status.
- Read model version or watermark.

When an E2E test times out, traces pinpoint whether the request stalled at the API, transaction, publisher, broker, consumer, or projection. Thus, apex tests remain diagnosable instead of merely reporting a missing notification.

## 15. Worked Design: Large Data Pipeline System

### 15.1. Context

A pipeline ingests submission events, normalizes data, deduplicates records, computes aggregate grades, and produces class reports.

Risks:

- Producer schema changes before consumer updates.
- Duplicate records double-count total scores.
- Null or missing fields get replaced with wrong defaults.
- Late-arriving events get dropped.
- Failed partitions are not rerun.
- Aggregates fail to match source data.
- Pipeline runs slowly or consumes excessive resources.

### 15.2. Test Allocation

| Objective | Suitable layer | Evidence |
| --- | --- | --- |
| Normalize individual records | Unit/property | Inputs/outputs and invariants |
| Deduplication rules | Unit/component | Fixtures with duplicate event IDs |
| Schema evolution | Contract/schema | Compatibility report |
| Pipeline stage reading/writing storage | Component/integration | Dataset fixtures and outputs |
| Partition checkpoint/retry | Integration | Checkpoints and record counts |
| Source-to-target reconciliation | Data/system | Counts, totals, and rejection reasons |
| Volume and throughput | Performance | Runtime, resources, and throughput |
| Report displayed to users | Selected UI/E2E | Journey and report rendering |

### 15.3. Do Not Use UI to Verify Millions of Records

The UI can prove users can open reports and view key indicators. However, correctness across millions of records should be verified via data contracts, invariants, reconciliation, and controlled queries.

### 15.4. Representative Test Datasets

Create fixtures containing:

- Valid records.
- Duplicate events.
- Missing/null values.
- Out-of-order timestamps.
- Late-arriving records.
- Boundary values.
- Empty partitions.
- Old and new schema versions.

Expected aggregates must be calculated independently. If sampling is used, document seed, partitions, and sampling method.

## 16. How to Evaluate a Test Portfolio

A balanced portfolio must answer:

### 16.1. Objectives

- Does each test have a clear objective and test basis?
- Are tests placed at the right layer to verify their objective?
- Do tests across layers serve distinct roles or merely duplicate each other?

### 16.2. Feedback and Cost

- Do pull requests provide fast enough feedback?
- Are slow tests scheduled sensibly?
- Are setup and cleanup stable?
- Are runner and maintenance costs proportionate?

### 16.3. Diagnostics

- Do failures report expected/actual values and evidence?
- Can the failing layer be localized?
- Are correlation IDs/traces available for distributed workflows?
- Are flake rates and false alarms tracked?

### 16.4. Risk

- Do critical/high risks have suitable tests?
- Are negative, boundary, concurrency, and failure-recovery cases considered?
- Are real contracts and integrations tested?
- Are risks lacking evidence clearly visible?

### 16.5. Coverage and Limitations

- Is there traceability for requirements/rules/risks?
- Are designed tests distinguished from executed and PASS tests?
- Are test doubles declared?
- Are untested areas documented?

## 17. Practice Exercise: Designing a Portfolio for Submission Functionality

A learning platform provides assignment submission:

- ACTIVE students can submit when the assignment is OPEN and before the deadline.
- Only PDF or DOCX files up to 20 MiB are accepted.
- Submissions are saved and emit a `SubmissionCreated` event.
- A worker asynchronously scans the file and updates status to `SCANNED` or `REJECTED`.
- Students can view only their own submissions.
- Assigned instructors view class submissions.
- A dashboard displays submission counts by status.

Risks:

1. Student submits after the deadline.
2. Invalid files are accepted.
3. Event is lost after submission commits.
4. Worker processes duplicate events and scans twice.
5. Students can view other students' files.
6. Dashboard shows wrong counts due to delayed projection updates.

### Questions

1. Which unit tests should be selected?
2. Which service/component tests should be selected?
3. Which integration and contract tests should be selected?
4. Which UI/E2E journeys should be kept?
5. How do you test asynchronous event processing without fixed wait times?
6. If the dashboard is data-heavy, where should counts be verified?
7. Name two anti-patterns to avoid.

### Guided Solution

**1. Unit tests:**

- Eligibility by ACTIVE/OPEN/deadline.
- Deadline boundaries: before/at/after.
- File type and size validation.
- State transitions to `SCANNED`/`REJECTED`.
- Actor/resource authorization policy.
- Pure aggregation logic by status if implemented as a pure function.

**2. Service/component tests:**

- Submission service creates record and outbox/event intent.
- Worker processes file fixture with a fake scanner.
- Duplicate events cause no side effects beyond policy.
- Authorization service returns proper decisions.

**3. Integration/contract:**

- Database transactions and outbox.
- `SubmissionCreated` event schema.
- Broker delivery/ack/retry.
- Object storage permissions and file metadata.
- Worker integration with scanner sandbox.
- Projection/read model updates accurately.

**4. UI/E2E journeys:**

- Student submits a valid file and observes final status.
- Student cannot access another student's submission.
- Assigned instructor views class submissions.

No need to run every file type/size boundary through the UI if API/component tests already cover those rules.

**5. Async:** send the request with a correlation ID, wait for the read model or worker status to reach `SCANNED`/`REJECTED` using bounded-timeout polling or an event test observer; collect trace on timeout. Do not use fixed sleeps.

**6. Dashboard:** verify aggregations via queries/data reconciliation and fixture datasets in component/integration/data tests; use the UI only to verify dashboard presentation and filters.

**7. Anti-patterns:** running every condition through the UI; mocking the broker/database in tests meant to prove real integration; or using fixed waits to wait for workers. You may also cite long multi-objective tests and shared mutable data.

## 18. Checklist for Balancing a Test Portfolio

### Objectives and Levels

- [ ] Does every test have a clear objective and expected result?
- [ ] Are layers chosen according to the behavior and boundary to prove?
- [ ] Do unit tests verify critical logic and boundaries?
- [ ] Do service/component tests verify orchestration within scope?
- [ ] Do integration/contract tests verify risky boundaries?
- [ ] Do UI/E2E tests retain only high-value journeys and interactions?

### Feedback and Cost

- [ ] Do fast tests run locally / on PRs?
- [ ] Are slow tests scheduled by risk?
- [ ] Are setup, data, and cleanup reproducible?
- [ ] Are runner and maintenance costs tracked?
- [ ] Can failures be diagnosed within a reasonable time?

### Event-Driven and Data-Heavy

- [ ] Do event schemas/versions have contract tests?
- [ ] Are retries, duplicates, ordering, and idempotency tested?
- [ ] Are async flows awaited by condition/timeout rather than sleep?
- [ ] Are data schemas, transformations, invariants, and reconciliation tested?
- [ ] Are sampling strategies and evidence limits clearly documented?

### Quality and Risk

- [ ] Are test doubles and real dependencies distinguished?
- [ ] Do critical/high risks have suitable evidence?
- [ ] Are negative, boundary, concurrency, and recovery cases considered?
- [ ] Do flaky tests have owners and resolution plans?
- [ ] Is coverage measured by requirements/rules/risks rather than test count alone?

**Key Takeaway:** the test pyramid is a heuristic for thinking about speed, cost, and diagnosability across test layers; it does not impose a universal ratio on every product. Use unit tests to check logic quickly, service/component and contract tests to check boundary behavior, integration tests to verify real dependencies, and selected UI/E2E journeys to protect end-to-end experience. For event-driven systems, emphasize event contracts, retries, idempotency, ordering, and eventual consistency. For data-heavy systems, emphasize schemas, transformations, invariants, and reconciliation. Design your portfolio around risks and required evidence, then measure feedback, reliability, and cost to refine it.
