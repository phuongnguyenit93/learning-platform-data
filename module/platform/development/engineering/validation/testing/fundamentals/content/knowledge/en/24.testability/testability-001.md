# Testability and Its Relationship to Software Design

A class registration feature might work properly on the first try, yet be very hard to test when errors occur: state is scattered across multiple services, time is fetched directly from the operating system clock, results depend on an external service, and logs only record “request failed”. Testers cannot proactively create expiration scenarios, cannot observe why a request was rejected, and cannot rerun the same data to verify a fix. The problem does not lie solely in the test cases; the way the software is designed makes its behavior difficult to verify.

**Testability** is the degree to which a system or component allows testers to set up conditions, trigger behavior, observe results, and determine the cause when results do not match expectations. Testability is influenced by architecture, module boundaries, interfaces, state, dependencies, configuration, data, and observability.

Designing for good testability does not mean adding countless test hooks or complicating the system solely for testing purposes. The goal is to create sensible boundaries and mechanisms so that behavior can be controlled and observed in safe, intentional ways. These decisions also typically make operations, maintenance, and incident investigation easier.

This lesson belongs to the **Testability** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds the testing foundation from distinguishing error, defect, and failure to verification, validation, testing levels, and testing types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. This lesson connects testing activities with software design: from observability and controllability to modularity, dependency injection, state management, determinism, and diagnosability.

## Learning Objectives

After this lesson, you will be able to:

1. Explain testability and distinguish it from testing, test coverage, and test automation.
2. Identify the core attributes: controllability, observability, isolation, determinism, diagnosability, and accessibility.
3. Analyze how coupling, hidden state, and side effects reduce testability.
4. Relate testability to modularity, cohesion, abstraction, interfaces, and dependency injection.
5. Design control points for time, randomness, configuration, data, and dependencies.
6. Design outputs, logs, metrics, traces, and error information for observing behavior.
7. Create conditions for independent, repeatable, and safe testing across multiple levels.
8. Identify risks when adding test hooks, debug endpoints, or internal access permissions.
9. Propose testability improvements during code reviews and defect handling.
10. Evaluate testability using concrete evidence rather than intuition alone.

## 1. What Is Testability?

Testability describes how effectively a product can be tested. A component with good testability allows:

- Setting up input state without roundabout operations.
- Creating important scenarios, including rare errors or boundary conditions.
- Triggering behavior through clear interfaces.
- Observing actual results and post-states.
- Distinguishing product defects from environment or test setup errors.
- Rerunning under equivalent conditions to confirm results.
- Isolating a component from out-of-scope dependencies.

For example, to test token expiration, the system can provide a clock abstraction that lets tests fix a point in time. If the code calls the real clock directly in many places, tests must wait until the token expires or alter the test machine's clock. Both approaches are hard to control and can introduce flakiness.

### 1.1. How Does Testability Differ from Testing?

- **Testing** is the activity of designing, executing, and evaluating tests.
- **Testability** is a characteristic of the product and environment that makes that activity easy or difficult to carry out.
- **Test automation** is using tools/programs to perform part of the testing activity.
- **Coverage** is a measure of the scope that has been tested against a specific model.

A product can have a large amount of test automation yet still have low testability if tests depend on shared data, cannot observe state, or struggle to reproduce failures. Conversely, a module with clear interfaces, configurable state, and observable results will be easy to test even if tests are initially executed manually.

### 1.2. Testability Is Not an On/Off Switch

Testability is a collection of multiple attributes and depends on the testing objective. An API might be easy to test for its response but hard to test for asynchronous side effects. A worker might be easy to unit test but hard to rerun in an integration environment. Therefore, evaluate testability by component, behavior, level, and risk.

## 2. Core Attributes of Testability

A practical way to analyze testability is to examine the following six attributes.

| Attribute | Question | Example |
| --- | --- | --- |
| Controllability | Can conditions be set up and behavior triggered? | Configuring a clock to test a deadline |
| Observability | Can results and relevant state be observed? | Querying submission status via an API |
| Isolation | Can the component be tested without interference from unrelated dependencies? | Injecting a fake repository |
| Determinism | Do identical conditions produce consistent results? | Using a fixed seed for random data |
| Diagnosability | When a failure occurs, is there enough information to find the root cause? | A correlation ID linking logs and traces |
| Accessibility | Can functionality and state be accessed through permitted interfaces? | An API test interface or role-based account fixtures |

These attributes are interconnected. If state cannot be controlled, it is hard to write meaningful tests. If post-states cannot be observed, it is hard to write oracles. If dependencies are not isolated, tests can fail due to out-of-scope causes. Without diagnostics, failures are hard to investigate.

### 2.1. Controllability

Controllability is the ability to put the system into a required input condition or state for testing. It includes:

- Creating data with deterministic values and relationships.
- Configuring roles, permissions, and tenants.
- Selecting configurations or feature flags.
- Controlling time, schedules, and timeouts.
- Simulating dependency responses.
- Triggering error states or boundary conditions.

A hard-to-control system often forces tests to perform manual steps across multiple screens, wait for real events, or modify data directly without a defined procedure.

### 2.2. Observability

Observability is the ability to infer internal state and behavior from collectable signals. In testing, signals can be:

- Responses or outputs.
- Data state via an API or test repository.
- Events and messages.
- Structured logs.
- Metrics.
- Distributed traces.
- Audit records.

An HTTP 202 response does not prove a worker has finished processing a message. If the final state can only be known through an internal table without access permissions, tests may lack an oracle. The design must provide observation mechanisms aligned with boundaries and permissions.

### 2.3. Isolation

Isolation is the ability to test a part of the system without uncontrolled interference from out-of-scope components. It can be achieved through:

- Clear module boundaries.
- Interfaces for dependencies.
- Test doubles such as stubs, mocks, or fakes.
- Dedicated databases, schemas, or namespaces.
- Containers or ephemeral environments.
- Per-run fixtures and cleanup.

Isolation does not mean every dependency must be faked. Integration tests need to connect real components within the target scope. What matters is knowing which dependencies are kept real, which are replaced, and why.

### 2.4. Determinism

Determinism is the ability to yield consistent results when input conditions and the environment are equivalent. Factors that commonly make tests nondeterministic:

- Unseeded randomness.
- Real clocks and changing timezones.
- Parallel tests operating on shared data.
- Unguaranteed message processing order.
- Fluctuating external dependencies.
- Race conditions.
- Stale data or unreset caches.

Testability increases when these factors can be controlled or recorded.

### 2.5. Diagnosability

Diagnosability is the ability to pinpoint which part, which condition, and which cause led to a failure. It is supported by:

- Stable, meaningful error codes.
- Structured logs with appropriate context.
- Request/correlation IDs.
- Component-level metrics.
- Cross-service traces.
- Failure messages containing expected values, actual values, and entity IDs.
- Audit trails for state changes.

Unstructured logs or logs overloaded with irrelevant information can make diagnosis harder. Sufficient context must be logged without exposing secrets or sensitive data.

### 2.6. Accessibility

Accessibility in the context of testability is the ability to reach functions, states, and data needed for testing through permitted interfaces. For example:

- Having an API or service boundary for testing.
- Having role-based test accounts.
- Being able to query the final state from an authoritative source.
- Being able to enable test configuration in a test environment.

Accessibility does not mean exposing every internal endpoint to the Internet or granting admin permissions to tests. Every interface must be restricted by environment, identity, and purpose.

## 3. Designing Modules for Testability

### 3.1. Modularity and Cohesion

Modules with clear responsibilities are usually easier to test than modules doing too much. For example, a service that simultaneously calculates fees, calls a payment provider, sends emails, updates inventory, and writes audit records will have many dependencies and many reasons to fail.

Properly separating responsibilities helps:

- Test fee calculation logic independently.
- Test the payment adapter at its own boundary.
- Test events/notifications separately.
- Test the integrated workflow at a higher level.

Do not split modules merely to increase the number of unit tests. Boundaries should reflect domain responsibilities and axes of change.

### 3.2. Reducing Unnecessary Coupling

High coupling forces tests to initialize many components or change many fixtures whenever a dependency changes. Coupling can be reduced through:

- Interfaces/ports.
- Dependency injection.
- Adapters for external services.
- Passing data explicitly instead of reading global state.
- Avoiding calling mutable singletons in multiple places.

The goal is not to eliminate every dependency, but to make dependencies explicit and replaceable or controllable at test boundaries.

### 3.3. Pure Functions for Independently Computable Logic

A pure function takes inputs and returns outputs without creating side effects or depending on external state. For example, calculating a discount from given conditions:

~~~python
def calculate_discount(subtotal, customer_tier, coupon_rate):
    tier_rate = {
        "BASIC": 0,
        "SILVER": 0.05,
        "GOLD": 0.10,
    }[customer_tier]
    rate = max(tier_rate, coupon_rate)
    return round(subtotal * rate)
~~~

Such a function is easy to test with many inputs and boundaries. However, if rounding rules, currencies, or coupon precedence have specific requirements, expected results must be determined independently and data types must be appropriate. Pure functions do not replace integration tests for persistence or payment.

### 3.4. Separating Domain Logic from Infrastructure

Domain logic should depend on necessary abstractions rather than directly on an HTTP client, database driver, or OS clock. Adapters handle communication with infrastructure. As a result:

- Domain tests do not need to initialize networking/databases.
- Adapter tests focus on serialization, queries, and protocols.
- Integration tests verify wiring and contracts.

Do not push everything into generic abstractions. An abstraction is only useful when it expresses a real boundary and makes dependencies clearer.

## 4. Dependency Injection and Test Seams

### 4.1. Dependency Injection

Dependency injection (DI) is a way of providing dependencies from the outside rather than letting a class create and manage all dependencies internally. This makes required components explicit and allows tests to substitute them.

Example:

~~~python
class EnrollmentService:
    def __init__(self, course_repository, clock, event_publisher):
        self.course_repository = course_repository
        self.clock = clock
        self.event_publisher = event_publisher

    def enroll(self, student_id, course_id):
        course = self.course_repository.get(course_id)
        if self.clock.now() > course.enrollment_deadline:
            return "CLOSED"
        # Remaining rules are enforced here.
~~~

Tests can supply:

- A fake repository with course fixtures.
- A clock fixed before or after the deadline.
- A stub publisher to observe events.

`EnrollmentService` still runs its real logic.

### 4.2. Constructor Injection and Interfaces

Constructor injection makes dependencies visible right when an object is created. Interfaces/ports describe the required behavior without forcing the domain to depend on concrete implementations.

Example:

~~~text
EnrollmentService
  -> CourseRepository interface
  -> Clock interface
  -> EventPublisher interface

Production:
  CourseRepository -> Database adapter
  Clock -> System clock
  EventPublisher -> Message broker adapter

Test:
  CourseRepository -> In-memory fake
  Clock -> Fixed clock
  EventPublisher -> Recording fake
~~~

The diagram illustrates how the same service can run with different dependencies depending on the composition root.

### 4.3. Test Seams

A test seam is a point where how a dependency or behavior is supplied can be changed. A seam can be:

- An injected interface.
- A passed-in factory.
- A configured adapter.
- A clock or random generator abstraction.
- An HTTP client replaced by a local stub server.
- A repository replaced by a fake in unit/component tests.

A good seam has a clear contract, swaps only the intended dependency, and does not alter the semantics of the behavior under test.

### 4.4. Avoiding Test-Only Branches in Business Logic

Do not add conditions like `TEST_MODE` to bypass authorization in production logic just to make testing easier. This creates an execution path that differs from production and can lead to false-positive test passes.

If dependencies need to be swapped, use composition/injection at boundaries. If state needs to be observed, provide an appropriate read interface in the test environment or use managed evidence sources.

## 5. Controlling Time, Randomness, and Nondeterministic Sources

### 5.1. Clock Abstraction

Code that calls the system clock directly in multiple places makes deadline, expiry, and scheduler tests hard to reproduce. Using a clock abstraction allows:

- Production to use the system clock.
- Tests to use a fixed clock.
- Tests to advance time according to a scenario.
- All components to reference the same time source.

Example:

~~~python
class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now(self):
        return self.instant

    def advance(self, duration):
        self.instant += duration
~~~

Tests can verify before the deadline, at the exact deadline, and after the deadline without waiting in real time. Timezone and clock semantics must be clearly defined, especially when multiple services have their own clocks.

### 5.2. Random Seeds

Randomness is useful for generating varied data, but tests must record seeds and inputs on failure. For unit/property tests, a random generator or fixed seed can be injected for reproducibility.

Do not fix every random value in every test if the goal is to explore many cases. You can combine:

- Fixed seeds for regression.
- Recorded varying seeds for fuzz/property exploration.
- Saving the minimal failing input when a failure is found.

### 5.3. Network and Dependencies

External services cannot be fully controlled, but you can:

- Use stubs/mocks for unit/component tests.
- Use sandboxes or contract tests for integration.
- Configure explicit timeouts/retries.
- Simulate latency or errors in permitted environments.
- Record dependency status and request IDs.

Do not treat a test double as proof that the real provider works. Each test type must state clearly which dependencies are replaced.

### 5.4. Schedulers and Background Jobs

Scheduled jobs are hard to test if you must wait for the real scheduled time. You can inject the scheduler or invoke the processing logic once through an appropriate interface, then test scheduling integration separately.

Separate:

- Job processing logic.
- Conditions for selecting due jobs.
- Scheduling/dispatch mechanisms.
- Execution workers.

This enables testing logic with deterministic time and data, then using integration tests to verify that the scheduler and worker are wired correctly.

## 6. Designing Observability So Tests Have Oracles

### 6.1. Results Must Be Observable Across Boundaries

Tests should observe through appropriate interfaces:

- API responses.
- Public service results.
- Read models or query APIs.
- Events/test subscribers.
- Metrics endpoints.
- Audit records.

Avoid forcing every test to read the production database schema directly or access private memory. White-box tests can observe internals at the unit/component level, but system tests should prefer appropriate contracts/boundaries.

### 6.2. Structured Logs

Structured logs should contain fields such as:

- Timestamp and severity.
- Service/component.
- Event name or error code.
- Request/correlation ID.
- Relevant entity ID.
- Non-sensitive context.

Illustrative example:

~~~json
{
  "timestamp": "2026-12-14T09:30:00Z",
  "level": "WARN",
  "service": "enrollment-api",
  "event": "enrollment_rejected",
  "reason_code": "DEADLINE_PASSED",
  "request_id": "req-test-104",
  "course_id": "course-test-01"
}
~~~

Logs assist diagnosis, but log text should not be used as the sole oracle for business results if a more authoritative state source exists. Logs can be sampled, change format, or drop events.

### 6.3. Metrics

Metrics support observing trends and operational conditions:

- Request count and error rate.
- Latency percentiles.
- Queue lag.
- Retry count.
- Database pool saturation.
- Worker failures.

In performance or resilience testing, metrics help distinguish whether slowness comes from app CPU, database, queue, or dependencies. Metric labels should not contain personal data or unbounded cardinality.

### 6.4. Distributed Tracing

Traces connect a request across multiple services via trace/span context. They are useful when testing asynchronous or integrated flows:

1. API receives the request.
2. Writes to the database.
3. Publishes an event.
4. Worker receives the event.
5. Notification service sends a notification.

If each step has linked traces/spans, testers can easily identify where a request stopped. Tracing should be configured with appropriate sampling in test environments and must not contain secrets.

### 6.5. Error Models and Error Codes

Stable error codes help tests distinguish failure types without relying on display wording:

- `DEADLINE_PASSED`
- `INSUFFICIENT_CAPACITY`
- `PAYMENT_UNAVAILABLE`
- `INVALID_STATE_TRANSITION`

User-facing messages may change with localization; error codes or structured reasons can be more stable for assertions. However, only assert on codes if they are part of a managed contract or test interface.

## 7. Managing State and Data for Testability

### 7.1. Explicit State Transitions

A well-defined state machine helps tests:

- Know valid states.
- Know permitted transitions.
- Know rejected transitions.
- Observe the final state.
- Create fixtures in required states.

Class registration example:

~~~text
NOT_REGISTERED -> PENDING -> CONFIRMED
                         -> REJECTED
CONFIRMED -> CANCELLED
~~~

Tests can set up an initial state and verify transitions. State should not be mutated implicitly across multiple services without an observable source.

### 7.2. Fixture Creation APIs

In test environments, fixture factories or helper APIs can create:

- Users by role.
- Courses with specific capacity and deadline.
- Registrations in required states for testing.
- Test sessions or tokens.
- File/object fixtures.

Fixture APIs must restrict permissions and environments, validate data, and use namespaces and cleanup. Do not create public debug endpoints that can arbitrarily alter data.

### 7.3. Transactions and Cleanup

Unit tests can roll back transactions or use in-memory stores. Integration tests need namespaces, dedicated databases/schemas, or controlled cleanup. Do not assume automatic rollbacks cover side effects in queues, storage, or external services.

Cleanup should:

- Identify the fixture owner.
- Delete only data belonging to the current run.
- Handle mid-execution failures.
- Be safe to rerun.
- Log cleanup results.

### 7.4. Idempotency

Idempotent APIs allow tests to rerun the same request without creating duplicate side effects. This is a useful property for both testability and operations:

- Use idempotency keys.
- Return consistent results for retries.
- Allow querying operation status.
- Record operation IDs/correlation IDs.

Do not add idempotency solely to make testing easier if the business domain does not need it; however, for operations involving retries or side effects, it is often a valuable design decision.

## 8. Controllable Configuration and Feature Flags

### 8.1. Configuration Separated from Code

Timeouts, upload limits, feature flags, locales, and endpoints should be managed via configuration with schemas and validation. This allows testing multiple conditions without modifying source code.

Example:

~~~yaml
enrollment:
  max_per_student: 5
  allow_waitlist: true
  deadline_policy: "server-time"
~~~

This is an illustrative example. Real configuration needs validation, versioning, and safe defaults.

### 8.2. Feature Flags

Feature flags help test both old and new paths, but must control:

- Flag values per test run.
- Scoping by tenant/user.
- Rollout order.
- Dependent or mutually exclusive flags.
- Snapshot timing.

Do not let tests mutate shared flags while other tests are running, as that introduces nondeterminism.

### 8.3. Do Not Turn Test Config into a Production Bypass

Test config must be restricted to test environments. Do not let test configuration accidentally disable authentication, validation, or auditing in production. There should be policies that check and fail startup if dangerous flags appear in unpermitted environments.

## 9. Testability Across Levels

| Level | Testability Focus | Design Examples |
| --- | --- | --- |
| Unit | Clear inputs/outputs, minimal side effects | Pure functions, injected clock |
| Component | Clear boundaries and dependencies | Interfaces, fake repositories, stub gateways |
| Integration | Verifiable wiring and observable state | Test namespaces, health checks, traces |
| System/E2E | Controllable journeys, roles, data, and environment | API test interfaces, fixture factories, correlation IDs |
| Acceptance | Results reflecting user tasks | Stable test accounts, seeded scenarios, clear reports |
| Performance | Measurable workload and resources | Metrics, isolated generators, baselines |
| Security | Clear principals, scopes, and evidence | Role fixtures, audits, controlled sandboxes |

A system does not need the same testability mechanisms at every layer. Unit tests need speed and isolation; integration tests need verification of real interactions; E2E needs a representative journey; performance/security need specialized observability.

## 10. Design Smells That Reduce Testability

| Smell | Impact on Testing | Improvement Direction |
| --- | --- | --- |
| Class instantiates many dependencies internally | Hard to replace dependencies and isolate | Appropriate DI and interfaces |
| Global mutable state | Tests interfere with each other | Pass state explicitly, instance scoping |
| Calling system clock directly everywhere | Hard to test deadlines/expiry | Clock abstraction |
| Uncontrolled randomness | Failures hard to reproduce | Inject generator, record seed |
| Side effects without interfaces | Hard to observe or replace | Clear adapters/ports |
| One service doing too much | Complex setup, hard to localize failures | Sensible separation of responsibilities |
| Missing correlation IDs | Hard to connect logs across services | Trace/context propagation |
| Free-text-only errors | Fragile assertions, hard to classify | Error codes/structured errors |
| Unnamespaced data | Tests collide | Per-run/per-tenant fixtures |
| Background jobs only run on real schedules | Tests must wait | Inject scheduler/clock |
| Broadly privileged debug endpoints | Security risk | Environment- and permission-restricted test interfaces |

## 11. Trade-offs When Improving Testability

Testability is an important design goal, but it is not a reason to add unnecessary abstractions.

### 11.1. Over-Abstraction

If every function has only one implementation yet is wrapped behind multiple interfaces that create no meaningful boundary, code can become harder to read. Only create abstractions when they help:

- Separate domain from infrastructure.
- Control volatile dependencies.
- Support multiple real implementations.
- Create valuable test seams.

### 11.2. Test Hooks and Debug Interfaces

Test hooks can help set up state or trigger scenarios, but they need to:

- Be enabled only in permitted environments.
- Enforce authentication and authorization.
- Restrict operations and data.
- Audit significant changes.
- Never bypass product invariants.
- Contain no secrets or sensitive information in responses.

Do not add public endpoints to arbitrarily edit data or grant permissions. Use fixture factories in the test harness or managed seeds instead.

### 11.3. Observability and Privacy

Detailed logs/traces assist investigation but can leak data. The design must:

- Mask tokens, cookies, passwords, and sensitive data.
- Use fake or pseudonymous identifiers in tests.
- Restrict retention and access permissions.
- Avoid logging full payloads when unnecessary.
- Separate test telemetry from production telemetry.

### 11.4. Isolation vs. Realism

Stubs help test isolated logic but can hide integration bugs. Database fakes are fast but do not fully simulate transactions/locking. Therefore, combine test doubles with integration tests and representative environments based on risk.

### 11.5. Testability and Performance

Adding logging, tracing, or abstractions can create overhead. Choose telemetry levels appropriate for the environment and goal. Do not unnecessarily sacrifice production performance; use sampling, structured events, and controlled environment-specific configurations.

## 12. Evaluating Testability in Code Reviews

When reviewing a change, do not just ask “are there unit tests?”. Ask whether the design allows testing important behavior.

### 12.1. Review Questions

- Are dependencies declared explicitly?
- Can clocks, randomness, network clients, or storage be replaced in tests?
- Is business logic separated from side effects?
- Can required states be created without excessive manual operations?
- Through which boundaries can results and post-states be observed?
- Do errors have sufficient codes/context for classification?
- Can tests run independently and in parallel?
- Can failures be reproduced using recorded inputs/seeds/configs?
- Are test interfaces restricted by permissions and environments?

### 12.2. Recording Testability Debt

When a test is hard to write because of the current design, record:

- The component or boundary causing friction.
- The under-tested objective/risk.
- The manual steps currently required.
- The evidence that is hard to collect.
- The smallest effective improvement proposal.
- The cost and risk of keeping things as-is.

For example: “Cannot reliably test payment timeouts because the client creates its own timeout and cannot inject a clock/scheduler. Propose exposing timeout policy via configuration and injecting the scheduler into the adapter.” Documenting specifically like this helps the team treat testability debt as plannable engineering work.

## 13. Process for Improving a Component's Testability

1. **Select the behavior/risk:** identify what is currently hard to test and its consequences.
2. **Observe current testing:** record setup, actions, actual-result sources, and reproducibility pain points.
3. **Find design causes:** coupling, hidden state, clock, dependencies, side effects, or missing diagnostics.
4. **Choose a small improvement:** add an interface, extract pure logic, inject a clock, add correlation IDs, or build a fixture factory.
5. **Protect semantics:** ensure the change does not create a path differing from production or bypass rules.
6. **Write tests at appropriate levels:** unit/component for logic, integration for wiring/contracts, E2E for journeys.
7. **Re-measure:** compare setup time, stability, reproducibility, and diagnostic quality.
8. **Security review:** verify test hooks, permissions, and telemetry do not expand risk.

There is no need to re-architect the whole system at once. Prioritize points that block high-risk, frequently recurring tests.

## 14. Running Example: Improving Testability for Class Registration

### 14.1. Initial Design

`EnrollmentService`:

- Instantiates the database client inside its constructor.
- Calls the system clock directly to check deadlines.
- Emits events through a global publisher.
- Reads feature flags from global variables.
- Logs only plain text “enrollment failed”.
- Has no API or query supporting verification of the final registration.

Consequences:

- Unit tests require a real database.
- Deadline tests must wait or alter machine time.
- Event tests depend on a broker.
- Parallel tests can overwrite each other's flags.
- Failures are hard to classify.
- Cannot verify final state across a permitted boundary.

### 14.2. Improved Design

Extract dependencies into interfaces:

- `CourseRepository`.
- `Clock`.
- `EventPublisher`.
- `FeaturePolicy`.
- `RegistrationReadModel`.

The domain service receives dependencies via its constructor. Production wiring uses real adapters; tests use fakes/stubs with fixtures.

### 14.3. Illustrative Example

~~~python
class EnrollmentService:
    def __init__(self, courses, registrations, clock, publisher, policy):
        self.courses = courses
        self.registrations = registrations
        self.clock = clock
        self.publisher = publisher
        self.policy = policy

    def enroll(self, student_id, course_id):
        course = self.courses.get(course_id)
        if not self.policy.enrollment_enabled(course_id):
            return "DISABLED"
        if self.clock.now() > course.deadline:
            return "CLOSED"
        if self.registrations.exists(student_id, course_id):
            return "DUPLICATE"
        if self.registrations.count(course_id) >= course.capacity:
            return "FULL"

        registration = self.registrations.create(
            student_id=student_id,
            course_id=course_id,
            status="CONFIRMED",
        )
        self.publisher.publish(
            "RegistrationConfirmed",
            {"registration_id": registration.id},
        )
        return registration
~~~

This is illustrative code and does not yet show concurrency/transaction handling. For capacity, checking `count` then calling `create` must be protected by transactions/locking or appropriate constraints. Testability does not replace correctness of concurrent design.

### 14.4. Tests Made Easier

| Test Objective | Testability Mechanism | Evidence |
| --- | --- | --- |
| Deadline still open | Fixed clock | Enroll result and state |
| Deadline passed | Fixed clock advanced past deadline | `CLOSED`, no registration created |
| Feature disabled | Fake policy | `DISABLED`, no side effects |
| Already registered | Registration fixture | `DUPLICATE`, no new record created |
| Class full | Capacity fixture | `FULL`, capacity not exceeded |
| Event emitted | Recording publisher | One event with registration ID |
| Broker integration error | Integration test with broker or targeted stub | Trace, retry, and final state |

### 14.5. What Still Must Be Tested in Integration

Unit tests with a fake repository do not prove:

- Database constraints prevent duplicate registrations.
- Transactions protect capacity under two concurrent requests.
- The broker receives and durably stores events.
- Production wiring injects the right adapters.
- The read model reflects data after processing.

These require integration/concurrency tests with real components or a representative environment.

## 15. Hands-On Exercise: Assessing a Service's Testability

A `PaymentService` has the following design:

- Creates an HTTP client directly inside the class.
- Calls the system clock to generate request timestamps.
- Generates idempotency keys using global randomness.
- Writes plain-text logs without request IDs.
- Persists state via a singleton database client.
- Has no way to query operation status outside the production dashboard.

The team wants to test:

1. Payment `APPROVED`.
2. Payment `DECLINED`.
3. Provider timeout after receiving the request.
4. Retries do not create duplicate transactions.
5. Request timestamp falls within a valid window.

### Questions

1. Which testability attributes are weak?
2. Which dependencies should be passed via interfaces or injection?
3. How should clock and randomness be controlled?
4. What observability should be added?
5. Which tests can run at unit/component level; which require integration?
6. Which test hooks should not be exposed publicly?

### Guided Solution

**1. Weak attributes:** controllability (cannot control clock/randomness/dependencies), isolation (HTTP client and singleton database), determinism (randomness and time), observability (cannot query operation status), diagnosability (logs lack request ID).

**2. Dependencies to inject:** `PaymentGateway`/HTTP client adapter, `Clock`, `IdempotencyKeyGenerator`, `PaymentRepository`, and possibly `OperationStatusReader`. Interfaces should reflect real boundaries, without creating unnecessary abstractions.

**3. Clock/randomness:** use a `FixedClock` and deterministic generator in tests; production uses the system clock and appropriate secure/random generators. Record seeds or key fixtures when tests need reproducibility.

**4. Observability:** request/correlation ID, operation ID, error code, structured logs, traces across the provider adapter, and a read interface for transaction status in the test environment. Do not log tokens or card data.

**5. Layering:** unit/component tests for `APPROVED`, `DECLINED`, error mapping, timestamps, and retry logic with stubs. Integration tests for HTTP serialization/auth, database transactions, idempotency persistence, and provider sandbox. Dedicated concurrency/failure-injection tests for retries after the provider has received the request.

**6. Do not expose publicly:** endpoints bypassing authentication, arbitrarily editing payment status, viewing secrets, creating real transactions, or accessing customer data. Fixture/admin test interfaces must restrict environments, permissions, and auditing.

## 16. Testability Assessment Checklist

### Controllability

- [ ] Can required input states be created?
- [ ] Can clock, randomness, scheduler, and feature flags be controlled when needed?
- [ ] Can dependencies be replaced or simulated at test boundaries?
- [ ] Is there a way to create fixtures and reset data safely?

### Observability

- [ ] Are primary results and post-states observable?
- [ ] Are there stable error codes/structured results?
- [ ] Are logs, metrics, traces, and audits aligned with risk?
- [ ] Can an operation be correlated across multiple services?

### Isolation and Determinism

- [ ] Do modules have clear responsibilities and interfaces?
- [ ] Do tests avoid depending on global mutable state?
- [ ] Can tests run independently and safely in parallel?
- [ ] Are randomness, time, and external dependencies controlled or recorded?
- [ ] Do fixtures have namespaces and cleanup?

### Diagnostics and Safety

- [ ] Do failure messages include expected, actual, IDs, and context?
- [ ] Can product defects be distinguished from environment/setup failures?
- [ ] Are test hooks restricted by environment and permissions?
- [ ] Do logs/traces avoid exposing secrets or sensitive data?
- [ ] Do test doubles avoid mistakenly replacing boundaries that need real verification?

### Design and Improvement

- [ ] Is domain logic appropriately separated from infrastructure?
- [ ] Does dependency injection create meaningful seams?
- [ ] Are abstractions free of over-engineering?
- [ ] Is testability debt recorded with risks and proposals?
- [ ] Are testability improvements measured by reproducibility, speed, and diagnostic quality?

**Key takeaway:** testability is the ability to set up conditions, trigger behavior, observe results, and diagnose failures. Designing software for testability involves modules with clear responsibilities, declared dependencies, controllable clocks/randomness, observable state and side effects, and isolated data and environments. Improve testing blockers based on risk, keep test interfaces safe, and still use integration tests to verify real boundaries. The goal is to make important behavior easy to verify, results trustworthy, and failures easy to explain.
