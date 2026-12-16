# Component Integration Testing and Internal Interactions

A software component can work properly when tested in isolation yet still cause failures when collaborating with other components. An eligibility-checking function may return the right result; a capacity manager may update seat counts accurately; a data store may persist records successfully. However, if the orchestrating component calls them in the wrong order, passes the wrong data, or fails to handle failed transactions, the overall enrollment flow can still produce inconsistent data.

**Component integration testing** focuses on checking interactions and interfaces between components combined into a larger unit. The goal is to find defects at the boundaries: calls, parameters, return values, execution order, shared state, exceptions, and assumptions between components. This is a critical test level after individual components have been tested and before evaluating the entire system.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals from distinguishing error, defect, and failure through verification, validation, test levels, and test types. Learners practice test case design, data and environment preparation, choosing manual or automated testing, logging defects, and evaluating coverage by risk. In this lesson, those principles are applied to testing integration between components and internal interactions.

After this lesson, learners can:

- Distinguish component testing, component integration testing, and system integration testing.
- Identify interfaces, dependencies, data flows, and states that must be verified when assembling components.
- Choose suitable integration strategies such as big bang, top-down, bottom-up, or sandwich.
- Use stubs, drivers, mocks, fakes, and test harnesses for their intended purpose.
- Design test cases for calls, contracts, ordering, errors, transactions, events, and concurrent interactions.
- Prepare repeatable data and environments while collecting suitable logs, traces, and evidence.
- Assess risks, log defects, and determine regression testing scope after changes.

## 1. What Is Component Integration Testing?

Software is typically divided into components with distinct responsibilities. A component can be a module, class, package, internal service, library, or feature group with a clear boundary. When components collaborate, they exchange data and control via interfaces.

Component integration testing evaluates whether combined components communicate and coordinate properly per design, contracts, and requirements. The scope usually lies within a single system or subsystem, such as:

- An orchestrator component calling a business-eligibility validator component.
- A business service calling a repository to read and write data.
- An order-processing component updating inventory and emitting events.
- An event processor dispatching messages to internal handlers.
- A UI component calling an API client and interpreting responses.

The focus is not merely confirming each component can run. It is necessary to check the **path across boundaries**: where data is created, how it is passed, who is responsible for validation, how errors are propagated or transformed, and whether the final state is consistent.

### 1.1. Distinguishing Three Related Levels

| Level | Primary Target | Testing Question | Example |
| --- | --- | --- | --- |
| **Component testing** | A single component tested separately, often with dependencies isolated. | Does this component fulfill its own responsibility accurately? | Verify `EligibilityPolicy` returns right results for course states. |
| **Component integration testing** | Interactions between components inside a subsystem or system. | Do components call each other, exchange data, and coordinate properly? | Verify `EnrollmentService` calls policy, capacity manager, and repository in the right order. |
| **System integration testing** | Communication between the system under test and another system. | Do independent systems exchange correctly over agreed interfaces? | Verify the course platform communicates with external payment or identity systems. |

Exact boundaries can shift with architecture. In microservices architectures, a service may be treated as a component from the whole-system perspective, while testing communication between internal services is still classified at an appropriate integration testing level. When planning, explicitly note which components are in scope and where integration boundaries lie to avoid debates over naming.

### 1.2. Why Testing Individual Components Separately Is Not Enough

Suppose three components pass isolated tests:

1. `EligibilityPolicy` returns `eligible = true` for a qualified student.
2. `CapacityManager` returns `remaining = 1` when a course has one seat left.
3. `EnrollmentRepository` saves a valid enrollment record.

When integrated, `EnrollmentService` might pass the wrong course ID to `CapacityManager`, ignore the result of `EligibilityPolicy`, or save the record before seat reservation succeeds. Each individual component remains accurate, yet their interaction produces a failure.

Integration defects commonly arise because:

- Two sides interpret field names, types, units, or data semantics differently.
- The caller violates the contract or passes invalid parameters.
- Return values are not checked or are misinterpreted.
- Call order violates preconditions.
- Exceptions, timeouts, or partial outcomes are handled inconsistently.
- Shared state, caches, or shared data are updated at the wrong time.
- Components hold different assumptions about transactions, synchronicity, or retryability.

## 2. Identifying Boundaries and Interfaces to Test

Before writing test cases, understand the integration structure. A simple component diagram helps identify who calls whom, which way data flows, and where defects may occur.

Example of a course enrollment flow:

```mermaid
flowchart LR
    A[Enrollment API] --> B[Enrollment Service]
    B --> C[Eligibility Policy]
    B --> D[Capacity Manager]
    B --> E[Enrollment Repository]
    B --> F[Event Publisher]
    E --> G[(Enrollment Database)]
    F --> H[Notification Handler]
```

In this example, component integration scope can include the internal API and service, policy, capacity manager, repository, and event publisher. If Notification Handler is a component within the same application, handler interaction may also fall under component integration scope. If messages are sent to an independent notification system, communication across that boundary may belong to system integration testing.

### 2.1. Listing Interfaces

Interfaces are not just HTTP APIs. Components can interact through many mechanisms:

| Interface Type | Example | What to Check |
| --- | --- | --- |
| Function or method calls | `service.register(command)` | Parameters, types, return values, exceptions, and call order. |
| Internal APIs | REST, GraphQL, or RPC between modules/services. | Schemas, response codes, authentication, timeouts, and contracts. |
| Shared data | Database tables, caches, or in-memory structures. | Ownership, consistency, locking, and update rules. |
| Events and messages | Event bus, queues, callbacks. | Event schemas, ordering, delivery, retries, and duplicate handling. |
| Files or data streams | CSV, JSON, streams, or internal import/export files. | Format, encoding, field order, size, and malformed data. |
| Asynchronous interfaces | Futures, Promises, callbacks, or background jobs. | Completion, failure, cancellation, timeout, and state synchronization. |

For each interface, record the provider component, consumer component, exchanged data, invocation conditions, outcomes, and error handling. A clear interface contract is an essential test basis.

### 2.2. Checking Interface Contracts

A contract describes what the provider promises and what the consumer is allowed to expect. Contracts can be expressed via code interfaces, schemas, API docs, data types, business rules, or event agreements.

Example contract for `CapacityManager.reserve(courseId, studentId)`:

- Accepts valid course ID and student ID.
- Reserves a seat only when the course is open and capacity remains.
- Returns success with a reservation ID when reservation is confirmed.
- Returns distinguishable rejection results when full or ineligible.
- Does not create duplicate reservations for the same logical request.
- If a technical error occurs, leaves no unexplained partial reservation state.

These points must be confirmed against the project's actual design and business rules. The example merely illustrates how to write a contract. When a contract changes, the provider, consumer, and related test cases must all be reviewed.

### 2.3. Data Across Boundaries

Many integration defects originate from data. Check:

- Field names, data types, formats, and units of measurement.
- Required values, optional values, nulls, and default values.
- Normalization, timezone conversion, currency, or encoding rules.
- Identifiers and relationships between records.
- Enum values and behavior upon encountering new or invalid values.
- Rounding rules, precision, and size limits.
- Whether data is lost, duplicated, reordered, or semantically altered across components.

For example, one component sends `courseId` as a string while the receiving component expects an integer. A `remainingSeats` field might mean seats with no confirmed enrollment to one component, while another includes temporarily reserved seats. Both cases can break the business flow even though each component processes data accurately under its own assumptions.

## 3. Types of Internal Interactions to Test

Component integration testing should cover more than the happy path. Categorize interactions by how components coordinate.

### 3.1. Calls and Execution Order

Check that the orchestrator calls the right dependencies, the right number of times, and in the right sequence. If a step requires the previous step's outcome, later steps must not run when preconditions fail.

Example enrollment flow:

1. Validate request and identity.
2. Check prerequisites.
3. Reserve seat or confirm capacity.
4. Persist enrollment under the designed transaction mechanism.
5. Publish event after the primary state is confirmed.

Test cases need to inspect not just the final output but key calls as well. When a student lacks prerequisites, `CapacityManager` should not reserve a seat and the repository should not create a confirmed enrollment.

### 3.2. Data Passing and Data Mapping

Check whether output data from one component maps accurately into input data for the next. Use special values such as empty strings, nulls, zero, Unicode characters, boundary values, or deprecated enums.

For example, `EligibilityPolicy` returns `reasonCode = PREREQUISITE_MISSING`; `EnrollmentService` must translate this code into an appropriate response without losing needed information. If the service only checks a boolean and drops the reason code, the UI may display the wrong rejection reason.

### 3.3. State Transitions and Shared Data

Components may read or update shared state together. Check:

- Initial state and state after each step.
- Valid state transition rules.
- Atomicity of multi-record updates.
- Locking, transaction isolation, and potential lost updates.
- Whether caches are updated or invalidated promptly.
- Whether reading components see new data per consistency guarantees.

For example, after canceling an enrollment, the seat count must be released exactly once. If `EnrollmentService` updates enrollment status but `CapacityManager` is not called due to an error, data can become inconsistent. Tests must verify state after both success and mid-flow failure.

### 3.4. Exceptions and Error Handling

Check how errors cross boundaries:

- Which exceptions or error codes does the provider emit?
- Does the consumer catch, transform, or propagate errors properly?
- Are errors swallowed so the caller mistakenly thinks it succeeded?
- Is error info sufficient for investigation without leaking sensitive data?
- Is there rollback or compensation when a later step fails?
- Are retries safe or do they cause duplicate side effects?

Test both expected business errors (e.g., course full) and technical errors (e.g., repository timeout). Both error types may require different responses and recovery paths.

### 3.5. Asynchrony and Events

When components communicate via events or queues, outcomes may not appear immediately. Check:

- Is the event created with the correct schema and identifiers?
- When is the event emitted relative to the data commit?
- Does the handler receive and process the message properly?
- How does the system handle duplicate or out-of-order messages?
- How are retries, dead-letter queues, and poison messages managed?
- Does the final state converge to the expected outcome?

Do not test async flows with a fixed `sleep` assuming everything has completed. It is better to wait on an observable condition with a bounded timeout, or use test-specific synchronization mechanisms.

### 3.6. Concurrency and Resource Contention

When multiple threads or requests invoke components simultaneously, race conditions, deadlocks, overwritten data, or duplicate processing can arise.

For example, two students enroll when only one seat remains. Tests must verify that only one reservation succeeds, total confirmed enrollments do not exceed capacity, and no orphaned reservations remain. Do not check only the two HTTP responses; inspect data state after all threads finish.

### 3.7. Timing, Resources, and Lifecycle

Check timeouts, retries, task cancellation, connection closing, lock release, memory management, and shared resources. A component may work properly on a single call yet leak connections when called thousands of times.

For time-sensitive interactions, specify the time source, precision, and clock conditions. For resources, observe connection counts, file handles, threads, or memory when needed.

## 4. Component Integration Strategies

The integration strategy determines how components are assembled and when testing occurs. The choice depends on architecture, component readiness, interface risks, and dependency controllability.

### 4.1. Big Bang Integration

In a big bang strategy, many or all components are assembled and integration-tested all at once.

**Advantages:**

- Easy to organize when component count is small and all parts are ready simultaneously.
- No need to build many temporary stubs or drivers.

**Limitations:**

- When a defect is found, it is hard to tell which boundary caused the issue.
- Multiple dependencies changing together complicate investigation.
- Integration defects may only be discovered late.

Big bang can suit a small change with few components and low risk, but is generally unsuitable for systems with many dependencies or early-feedback needs.

### 4.2. Top-Down Integration

Top-down integration starts from high-level or orchestrating components, then incrementally integrates lower-level components. Unready dependencies are replaced with stubs.

```text
        [Enrollment Service]
                 |
        [Eligibility Policy]
                 |
         [Capacity Manager]
                 |
       [Enrollment Repository]

Illustrative order: top to bottom; missing components can use stubs.
```

**Advantages:** checks control flow and orchestration architecture early; can demonstrate a simple end-to-end flow while lower layers are incomplete.

**Limitations:** requires maintaining stubs for many dependencies; lower-layer logic may be tested late; overly simple stubs can mask differences from real components.

### 4.3. Bottom-Up Integration

Bottom-up integration starts from low-level components or foundational services, then gradually assembles upward toward orchestrators. Missing upper-level components are replaced by drivers.

```text
       [Enrollment Service]
                 ^
        [Capacity Manager]
                 ^
       [Enrollment Repository]

Illustrative order: bottom to top; drivers invoke components being integrated.
```

**Advantages:** verifies foundational components, data access, and technical processing early; catches low-level defects before upper flows are built.

**Limitations:** requires drivers; end-to-end business flows appear late; upper-layer integration may expose untested assumptions.

### 4.4. Sandwich or Hybrid Integration

The sandwich strategy combines top-down and bottom-up. Teams integrate from top and bottom layers in parallel and meet in the middle. This can fit layered systems or multiple independent teams.

Attention is needed to keep contracts clear at the meeting point. If upper and lower teams develop under differing assumptions, interface defects may surface only when the two branches merge.

### 4.5. Vertical Slice Integration

In iterative development, teams can integrate along a thin functional slice crossing multiple layers: UI, API, service, repository, and data. This enables early verification of a valuable flow and feedback across the entire path.

For instance, rather than building the entire repository layer before wiring the API, the team completes a "view course list" slice through all layers, tests, and refines it before expanding to filtering or enrollment.

### 4.6. Comparing Options

| Strategy | Suitable When | Key Risk to Manage |
| --- | --- | --- |
| Big bang | Few components, small change, all dependencies ready. | Hard to isolate root cause when defects occur. |
| Top-down | Want early verification of orchestration flow or high-level architecture. | Stubs may not accurately mirror real behavior. |
| Bottom-up | Want early verification of foundational components and data processing. | Drivers may mask high-level flow issues. |
| Sandwich | Multiple layers can be developed and integrated in parallel. | Contracts at meeting points and cross-team alignment. |
| Vertical slice | Developing in small increments, needing early end-to-end feedback. | Must control slice scope and cumulative regression. |

There is no single best strategy for every project. Choose based on dependencies, risks, readiness timing, and fault observability.

## 5. Stubs, Drivers, Mocks, Fakes, and Test Harnesses

When a dependency is unready or conditions need isolation, testers can use test doubles. These tools replace or observe a component within test scope.

| Tool | Role | Example |
| --- | --- | --- |
| **Stub** | Returns predefined responses to replace a dependency. | `EligibilityPolicy` stub returns "missing prerequisite." |
| **Driver** | Acts as caller invoking the component under test when real caller is unready. | A test program directly calling `CapacityManager.reserve()`. |
| **Mock** | Simulates a dependency and usually allows verifying interactions or call expectations. | Verify `EnrollmentService` does not call repository when policy rejects. |
| **Fake** | Simplified yet working implementation, often used instead of real services. | In-memory repository for fast testing. |
| **Spy** | Records calls or passing data to inspect interactions. | Record how many times publisher was called and emitted payloads. |
| **Test harness** | Framework supporting launching, driving, observing, and collecting test results. | Script initializing containers, data, services, and test run reporting. |

Naming varies across libraries and teams. Focus on the test double's actual role rather than tool API names.

### 5.1. When to Use Test Doubles?

Test doubles are helpful when:

- Dependencies are not yet built or ready.
- Rare errors or hard-to-reproduce responses are needed.
- A specific interaction needs checking, such as not emitting events on failed transactions.
- Isolation is desired for fast and stable test outcomes.
- Avoiding external service calls or unnecessary costs is needed.

### 5.2. Limitations of Test Doubles

Test doubles may differ from real behavior. A stub always returning success does not simulate timeouts; an in-memory fake repository may not reflect real database transactions or constraints; mocks asserting call counts can couple tests to internal structure unimportant to users.

Therefore:

- Simulate only the behavior needed for the test objective.
- Keep contracts synchronized between test doubles and real dependencies.
- Supplement with tests using real components or representative integration environments where risk requires.
- Avoid verifying excessive implementation details that break tests on behavior-preserving refactors.
- Document clearly what was replaced and the limits of evidence.

## 6. Designing Test Cases for Internal Interactions

Integration test cases must be grounded in contracts, control flow, data, state, and risk. A clear test case usually includes ID, objective, involved components, preconditions, data, steps, expected result, evidence, and status.

### 6.1. Testing the Happy Path

Verify components collaborate along the normal flow. Example:

1. `EnrollmentService` receives a valid request.
2. `EligibilityPolicy` confirms student eligibility.
3. `CapacityManager` reserves one seat.
4. `EnrollmentRepository` saves the enrollment.
5. `EventPublisher` emits the event after primary state is confirmed.

Outcomes to verify include response, data state, seat count, event, and key call counts.

### 6.2. Testing Rejection Paths

Vary one condition to verify the orchestrator halts at the right point. For example, student lacks a prerequisite:

- Policy returns rejection and reason code.
- Capacity manager does not reserve a seat.
- Repository does not create a confirmed enrollment.
- Event publisher does not emit an enrollment-succeeded event.
- Caller receives an appropriate rejection response.

Crucially, check **what must not happen**. Confirming a "rejected" response is insufficient if the system still deducts a seat or emits a success event.

### 6.3. Testing Boundary and Invalid Data

Check nulls, missing fields, empty strings, wrong types, nonexistent IDs, out-of-bounds values, unsupported enums, and Unicode data when relevant. Verify the receiving component handles them per contract without corrupting state.

### 6.4. Testing Call Order and Call Counts

When sequence matters, use spies or mocks to verify order. Example:

```text
When policy rejects:
  call EligibilityPolicy once
  do not call CapacityManager
  do not call EnrollmentRepository.save
  do not call EventPublisher.publish

When enrollment succeeds:
  check eligibility
  reserve seat
  persist enrollment transactionally
  publish event per post-commit policy
```

Not every interaction requires strict call-order verification. Lock down order only when it is a requirement or correctness condition. Otherwise, tests become brittle when the team changes implementation internals.

### 6.5. Testing Mid-Flow Failures and Rollback

Suppose seat reservation succeeds but the repository fails to save due to a database error. The team must define the policy:

- Is the reservation released?
- Is the transaction state rolled back?
- Are any success events emitted?
- Which error code does the caller receive, and can it retry safely?
- Do logs contain enough info for investigation without leaking sensitive data?

Tests should deliberately inject faults at each key boundary and verify final state. For systems using sagas or compensation instead of cross-component transactions, check each compensation step and behavior if compensation itself fails.

### 6.6. Testing Asynchronous Interactions

For example, publisher emits `EnrollmentConfirmed` and handler creates a notification. Check:

- Payload contains accurate student ID, course ID, and event identifier.
- Event is emitted only when enrollment is confirmed per policy.
- Handler processes a valid event exactly once in business effect, even upon duplicate deliveries.
- Failed messages are retried or routed to error handling per design.
- Delayed or out-of-order events do not regress state unintentionally.

### 6.7. Testing Concurrent Interactions

Design tests with two or more concurrent threads, using barriers or synchronization mechanisms to create repeatable contention timing. After all threads finish, check invariants: confirmed enrollments do not exceed capacity, no duplicate records exist, and no unreleased reservations remain.

## 7. Integration Test Case Matrix Example

Suppose the internal flow includes `EnrollmentService`, `EligibilityPolicy`, `CapacityManager`, `EnrollmentRepository`, and `EventPublisher`. The table illustrates organizing test conditions:

| ID | Scenario | Interacting Components | Expected Result |
| --- | --- | --- | --- |
| CIT-01 | Eligible student, course has seats. | Service, policy, capacity, repository, publisher | One enrollment saved; seats decrease by one; event published per contract. |
| CIT-02 | Student lacks prerequisite. | Service, policy | Returns rejection reason; no seat reserved, no confirmed enrollment saved. |
| CIT-03 | Course is full. | Service, policy, capacity | Rejected; no confirmed record or success event created. |
| CIT-04 | Repository fails after reservation. | Service, capacity, repository | Rollback or compensation per design; no orphaned state left. |
| CIT-05 | Same request resent. | Service, repository, capacity | No duplicate enrollment or reservation created. |
| CIT-06 | Publisher fails after commit. | Service, repository, publisher | Enrollment status follows policy; event safely retried if outbox/retry exists. |
| CIT-07 | Two requests contend for last seat. | Service, capacity, repository | Only one enrollment confirmed; data consistent. |
| CIT-08 | Policy returns unmapped reason code. | Policy, service, API mapper | System handles safely, logs, and responds per error contract. |

IDs and behaviors in the table are illustrative. In actual implementation, rely on approved contracts and architecture. If the system uses outbox, transaction, or saga mechanisms, expected results must reflect that mechanism.

## 8. Preparing Test Environment and Test Data

Integration testing is easily affected by dependency state. A shared environment with continuously mutating data can make results unstable or hard to reproduce.

### 8.1. Environment

Before running, verify:

- Versions of each component and compatibility between them.
- Connection configurations, internal endpoints, timeouts, and retries.
- Schema versions, migrations, and reference data.
- Queue, event bus, cache, and transaction configurations.
- Required permissions, accounts, and secrets provisioned securely.
- Logs, metrics, traces, and correlation IDs can be collected.
- Parallel test runs have isolated data and resources.

Do not place real secrets in test logs or source code. Use test configs and secret stores per organizational processes.

### 8.2. Data

Prepare data for scenarios where:

- Components receive valid, invalid, and boundary data.
- Identifiers exist, do not exist, and belong to other scopes.
- Initial states vary.
- Multiple related records and data relationships exist.
- Messages are duplicated, delayed, or out of order.
- Multiple requests contend for the same resource.

Prefer versioned fixtures or seed scripts for repeatable data creation. After each run, clean up or restore state. If tests mutate shared data, define isolation or locking so other tests are unaffected.

### 8.3. Observability and Evidence

An integration test may fail at an intermediate component. To determine the cause, collect:

- Correlation IDs or trace IDs across calls.
- Structured logs from involved components.
- Sanitized requests/responses.
- Call counts, timings, timeouts, and retries.
- Data state before and after transactions.
- Messages published, received, retried, or sent to dead-letter queues.

Do not save only the final error message. A cross-component trace helps identify the first boundary showing incorrect behavior.

## 9. Step-by-Step Integration Testing Execution

A practical workflow may include:

1. **Define scope:** list components, interfaces, dependencies, and integration boundaries.
2. **Read contracts:** inspect interfaces, schemas, docs, data rules, and error behavior.
3. **Analyze risks:** prioritize critical interfaces, transactions, permissions, data, and concurrency flows.
4. **Select strategy:** decide on top-down, bottom-up, sandwich, vertical slice, or big bang within suitable scope.
5. **Choose test doubles:** identify which dependencies need stubs, drivers, mocks, or fakes and document their limits.
6. **Design test cases:** cover success, rejection, boundaries, errors, ordering, state, and concurrency.
7. **Prepare environment:** align versions, configs, data, permissions, and observability.
8. **Execute in slices:** integrate small groups, verify promptly, and record failures.
9. **Investigate and fix:** identify the faulty component or contract, file defects with evidence.
10. **Confirm and regress:** verify fixes and related interactions.
11. **Update traceability:** link test cases, requirements, interfaces, defects, and test runs.
12. **Assess residual risk:** document untested dependencies or areas still using test doubles.

Once a small group of components stabilizes, proceed to integrate the next group. This incremental approach usually simplifies fault isolation and provides early feedback.

## 10. Automating Integration Testing

Internal interactions can be tested automatically via service, module, internal API, database, or event handler tests. Automation works well when tests are repeatable, expected results are clear, and the environment is controllable.

### 10.1. What to Automate

- Interface contracts and schemas.
- Data mapping and transformation rules.
- Component call flows and outcome handling.
- Transactions, rollbacks, and data invariants.
- Error handling, timeouts, retries, and idempotency.
- Events, messages, and duplicate handling.
- High-frequency regression scenarios.

### 10.2. What to Avoid

- Mocking every dependency until real integration is no longer tested.
- Using an in-memory database yet concluding real database transactions are verified.
- Sharing data between tests, making results order-dependent.
- Using fixed sleeps to wait for async events.
- Asserting only call counts without verifying business outcomes.
- Checking too many internal details so tests break on refactors.
- Ignoring flaky tests or using auto-retries to mask failures.

### 10.3. Placing Tests in the Pipeline

A pipeline can run unit tests first, followed by component integration tests, contract tests, and a system smoke test suite. Integration tests requiring heavy environments or dependencies can run in dedicated jobs or on schedules, but must report clearly.

When a pipeline fails, classify the cause: product defect, test defect, config error, data issue, or infrastructure issue. Preserve sufficient logs and traces so others can investigate without uncontrolled reruns.

## 11. Assessing Risk and Coverage

Not every interface carries the same risk. Prioritize by likelihood of failure and impact if it occurs. Qualitative models or agreed scoring scales may be used:

\[
\text{Risk} = \text{Likelihood} \times \text{Impact}
\]

This model aids prioritization, not an absolute statistical measure. In component integration, high risks commonly include:

- Interfaces handling money, permissions, personal data, or critical transactions.
- Components updating the same state or resource together.
- Asynchronous communication with retries or at-least-once delivery.
- Multiple components whose versions or schemas change independently.
- Complex error paths and rollback flows.
- Foundational components shared by many business flows.

### 11.1. Interface Coverage

An interface matrix helps track where evidence exists:

| Interface | Producer | Consumer | Risk | Required Checks | Status |
| --- | --- | --- | --- | --- | --- |
| Eligibility result | Eligibility Policy | Enrollment Service | High | Outcomes, reason codes, boundary data | Per test run |
| Reservation | Capacity Manager | Enrollment Service | Very high | Capacity, retries, concurrency, rollback | Per test run |
| Repository save | Enrollment Repository | Enrollment Service | Very high | Schema, transactions, constraints, save errors | Per test run |
| Enrollment event | Event Publisher | Notification Handler | High | Schema, emission timing, retries, duplicates | Per test run |

Listing an interface does not mean it has been tested. Record specific test cases and test runs, conditions, versions, and evidence.

### 11.2. Interaction and Flow Coverage

Beyond counting interfaces, assess:

- Key success and rejection paths.
- Component combinations across business flows.
- Error and recovery paths.
- State transitions and data invariants.
- Concurrent and asynchronous scenarios.
- Supported dependency versions or configurations.

Statement or branch coverage in code adds info but does not replace contract and interaction coverage. Code can execute without verifying whether data crossing boundaries is accurate.

### 11.3. Reporting Evidence Limitations

If tests stub the repository, state clearly that real database transactions were not checked. If an event handler is invoked directly rather than through a queue, note that delivery, retries, and message ordering remain unverified. Reporting limitations helps decision-makers understand precisely what has been verified.

## 12. Logging Defects in Integration Testing

An integration defect report needs sufficient detail to isolate the failing interaction:

- Versions of involved components and corresponding configs.
- Diagram or names of involved components.
- Failing interface, call, or event.
- Preconditions, data, and operation order.
- Expected result and actual result.
- Correlation IDs, traces, logs, and secret-masked requests/responses.
- Data state before and after the failure.
- Reproduction frequency and concurrency conditions if applicable.
- Impact scope and related test cases.

Good title example: "EnrollmentService still publishes EnrollmentConfirmed when repository rolls back on save failure." This title describes the faulty behavior and boundary involved, helping investigation faster than a vague title like "Enrollment failed."

Do not immediately blame whichever component manifests the error. Failure may stem from the consumer passing bad data, the provider violating the contract, misconfiguration, or multi-component interaction. Base investigations on traces and actual state.

## 13. Practical Example: Integrating the Enrollment Flow

Suppose a subsystem contains:

- `EnrollmentController`: receives requests and returns responses.
- `EnrollmentService`: orchestrates business logic.
- `EligibilityPolicy`: checks academic eligibility.
- `CapacityManager`: controls seat capacity.
- `EnrollmentRepository`: persists enrollment state.
- `EventPublisher`: emits events for internal handlers.

### 13.1. Success Case

Preconditions: student is active, meets prerequisites, not yet enrolled in the course, course has one seat left.

Action: send valid enrollment request.

Expected result:

1. Controller forwards accurate data to service.
2. Service calls policy with right student ID and course ID.
3. Policy returns eligible.
4. Service requests seat reservation.
5. Repository saves one enrollment under the transaction mechanism.
6. Event is published at the right time per contract.
7. Response reflects confirmed status.
8. Remaining seats equal 0 and no duplicate records exist.

### 13.2. Missing Prerequisite Case

Preconditions: student lacks one prerequisite course; course has available seats.

Expected result: policy returns rejection; service forwards appropriate reason; capacity makes no reservation; repository creates no confirmed enrollment; publisher emits no success event.

### 13.3. Failure After Seat Reservation

Preconditions: student is eligible, capacity manager can reserve seats, repository is configured to return a save error in the test.

Expected result per transaction design: system rolls back or executes compensation to release the seat; no confirmation event emitted; caller receives a handleable error response; final data state has no orphaned reservation.

### 13.4. Two Concurrent Requests

Preconditions: course has exactly one seat left; both students are eligible.

Action: send two requests nearly simultaneously using a synchronized start point to induce contention.

Expected result: at most one request is confirmed; the other receives an out-of-seats or defined contention result; final data does not exceed capacity and has no orphaned reservations.

### 13.5. Questions During Investigation

- Did the first call receive the right student ID and course ID?
- What did the policy return, and did the service use that result?
- Did capacity manager record any reservation and lock the resource properly?
- Did the repository commit or roll back? Was a transaction boundary misplaced?
- Was the event emitted before or after primary data confirmation?
- Did retries duplicate side effects?
- Does the trace carry a correlation ID across all components?

This example shows integration testing must inspect interactions, intermediate states, and final state. Checking only the controller's response is insufficient to prove components collaborate correctly.

## 14. Common Mistakes

- **Confusing integration testing with isolated component testing:** testing single functions without checking contracts between them.
- **Assembling too many components at once:** when defects appear, isolating the cause is difficult.
- **Using overly simplistic stubs:** tests pass while real behavior differs on errors, transactions, or data.
- **Testing only the happy path:** skipping rejections, mid-flow errors, rollbacks, and retries.
- **Checking only responses:** failing to verify data and side effects in related components.
- **Ignoring call order and counts:** causing duplicate calls, premature events, or corrupt state updates.
- **Neglecting data contracts:** type, unit, null, or enum mismatches surface only in real integration.
- **Using fixed sleeps for async:** tests turn flaky under load and environment timing variance.
- **Not isolating data:** tests interfere with each other and become hard to reproduce.
- **Not preserving cross-component traces:** investigation wastes time and misattributes root causes.
- **Skipping regression after interface changes:** one change can break other consumers.

## 15. Design and Execution Checklist

Before concluding that a component integration testing effort has sufficient evidence, verify:

- [ ] Component boundaries and integration scope are defined.
- [ ] Providers, consumers, and contracts for each interface are clear.
- [ ] Data, types, units, nulls, enums, and mapping rules have been examined.
- [ ] Happy paths, rejection paths, and mid-flow failures have appropriate test cases.
- [ ] Key call ordering and call counts have been verified.
- [ ] Shared state, transactions, rollbacks, and data invariants have been tested.
- [ ] Events, retries, duplicates, and async handling are considered where relevant.
- [ ] Concurrency and resource contention scenarios are tested per risk.
- [ ] Stubs, drivers, mocks, and fakes are used deliberately; their limitations are recorded.
- [ ] Environment, versions, configs, and data are reproducible.
- [ ] Logs, traces, correlation IDs, and evidence suffice to isolate failures.
- [ ] Defects include reproduction steps, expected/actual results, and data states.
- [ ] Confirmation and regression testing cover impacted interactions.
- [ ] Interfaces or behaviors lacking evidence are explicitly noted in the risk report.

## Conclusion

Component integration testing verifies that modules or components coordinate properly across internal interfaces and data flows. To perform it effectively, teams must understand boundaries, contracts, call sequences, states, errors, and synchronous or asynchronous interactions; select appropriate integration strategies and test doubles; prepare environments, data, and observability; and design risk-based tests. Evidence must cover both final outcomes and critical interactions between components. When defects are detected, isolate them with traces, verify fixes, and run regression across affected interfaces.
