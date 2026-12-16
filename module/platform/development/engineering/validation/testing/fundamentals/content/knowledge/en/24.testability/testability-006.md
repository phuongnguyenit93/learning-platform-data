# Dependency Seams and the Limits of Mock-Only Testing

> **Chapter:** Testability  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — builds the software testing foundation from distinguishing error, defect, and failure to verification, validation, levels, and types of testing; test case design, data and environment preparation, choosing manual or automated testing, defect reporting, and risk-based coverage evaluation.

## 1. Why Are Dependency Seams Needed?

A ticket-booking service must check seat availability, create a hold, compute an expiration deadline, and send a payment request. If the code calls the database, system clock, and payment provider directly inside business logic, tests may have to spin up all of those dependencies just to run. Tests become slow, hard to control data for, and hard to exercise rare scenarios like timeouts or exact expiration moments.

A team can use mocks to replace the repository, clock, and payment provider. That speeds up logic tests, but if all tests use mocks exclusively, the team may miss:
- Wrong SQL queries or broken transactions.
- Real adapters failing to transform data according to the interface.
- Wrong endpoint configuration or credentials.
- Incompatible schemas/event contracts between two services.
- Provider behavior differing from what mocks assumed.
- Misconfigured dependency injection or wiring in the real application.

We need a design approach that allows swapping dependencies in tests without modifying the logic under test, while retaining tests that use real dependencies to verify integration.

A **dependency seam** is a boundary in software design where a dependency can be substituted, controlled, or observed without altering the business logic under test. Examples: a repository interface passed into a service, a clock function accepted as a parameter, an HTTP adapter configured at the composition root, or a factory creating clients.

Seams make external behavior controllable from outside the component under test. They do not necessarily mean mocks. Across a seam, you can use a mock, stub, fake, real test implementation, or sandbox adapter.

### Learning Objectives

After this lesson, learners will be able to:
- Explain dependency seams and why seams increase testability.
- Distinguish seams, dependency injection, interfaces/ports, and test doubles.
- Identify hidden dependencies such as time, randomness, files, networks, environments, and global state.
- Design appropriate constructor injection, function parameters, factories, and adapter boundaries.
- Choose mocks, stubs, fakes, or real dependencies according to the testing question.
- Recognize the risks of relying solely on mocks to test all interactions.
- Add contract tests and integration tests to verify real adapters and wiring.
- Evaluate testability as an architectural property, not just the ability to write scripts.

## 2. How Do Dependencies Make Testing Difficult?

A dependency is a component that code must use to complete its work. It can reside in the same process or in an external system.

Example in a ticket-booking feature:
- `SeatRepository` reads and updates seat status.
- `PaymentGateway` sends payment capture/authorization requests.
- `Clock` provides the current timestamp.
- `IdGenerator` creates order/hold IDs.
- `NotificationSender` sends emails or SMS.
- `FeatureFlagProvider` reads feature toggle configs.
- `FileStore` stores invoices.
- `MessagePublisher` emits events.

If code instantiates or accesses these dependencies directly, tests struggle to substitute them.

### 2.1. External Dependencies and Hidden Dependencies

| Dependency Type | Examples | Why Hard to Test? |
|---|---|---|
| Database | SQL connections, global ORM client | Needs schemas, data, transactions, and environments. |
| Network | HTTP client, DNS, TLS | Depends on network, endpoints, and response times. |
| Time | `Date.now`, system clock | Tests depend on execution time and timezone. |
| Randomness | UUIDs/random numbers | Expected results hard to stabilize. |
| File system | Reading/writing default paths | Depends on OS, permissions, and leftover file state. |
| Environment | Environment variables, global config | Tests depend on machine/CI and initialization order. |
| Process/global state | Mutable singletons, static caches | State can leak between tests. |
| Concurrency | Threads, schedulers, queues | Hard to reproduce races and processing order. |

Hidden dependencies are dangerous because function signatures do not reveal all external conditions the function relies upon.

### 2.2. Signs of Hard-to-Test Code

- Tests must boot the whole application just to check a small rule.
- Cannot test expiration timestamps without waiting in real time.
- Tests must call the real payment provider to test discount logic.
- Cannot substitute random IDs to compare expected results.
- One test only passes after another test because of shared singletons.
- Tests must mutate global environment variables or module caches.
- Cannot determine which adapter a request hits.
- Tests fail because a dependency is unavailable even though the logic under test is unrelated.

These signs usually indicate the need for clearer seams or separated responsibilities.

## 3. Seam, Enabling Point, and Test Double

Three related but distinct concepts:

- **Seam:** the location/boundary allowing dependent behavior to be replaced.
- **Enabling point:** the mechanism choosing which implementation is used at the seam, e.g., constructor argument, factory, configuration, or dependency container.
- **Test double:** the replacement component supplied through the seam for testing, such as a stub, mock, or fake.

Example:
- A service accepting a `PaymentGateway` interface in its constructor: that is the seam.
- The composition root deciding to pass `HttpPaymentGateway` in production or `FakePaymentGateway` in tests: that is the enabling point.
- `FakePaymentGateway` or a mock passed into the test: that is the test double.

An interface does not automatically create a useful seam if the code still instantiates the real implementation inside. There must be a mechanism for the caller to choose the implementation.

### 3.1. A Seam Does Not Have to Be an Interface

Seams can be created via:
- Function parameters.
- Constructor parameters.
- Factories.
- Callbacks.
- Adapters.
- Module boundaries.
- Configuration.
- Process/network boundaries.
- Storage abstractions.

Choose the simplest mechanism fitting the language and architecture. There is no need to create an interface for every function just so it can be mocked.

### 3.2. Seams Must Preserve the Target Behavior Under Test

When replacing a dependency, the test must continue running the actual business logic under test. If the test replaces that logic itself with a mock, the test only verifies how the mock was configured.

For example, when testing `HoldSeatService`, you can replace the repository and clock; do not replace `HoldSeatService` with a mock and then conclude seat-holding rules are correct.

## 4. Common Types of Seams

| Seam Type | How Created | Example |
|---|---|---|
| Object seam | Pass collaborator via constructor or property | Inject `SeatRepository` into `HoldSeatService`. |
| Function seam | Pass a function as a parameter | Inject `now()` or `generateId()`. |
| Factory seam | Let a factory create dependencies | Inject `PaymentClientFactory`. |
| Adapter seam | Separate technical communication from app logic | `PaymentGateway` port and HTTP adapter. |
| Module seam | Swap modules at import boundary | Use a test implementation for the email module. |
| Configuration seam | Choose endpoint/implementation via config | Sandbox payment endpoint. |
| Process seam | Run dependency in a separate process | Test service via local server/container. |
| Network seam | Swap endpoint or transport | Mock server, sandbox, or real service. |
| Storage seam | Separate data/file access | Repository or `FileStore`. |

A seam can belong to multiple categories. For example, an HTTP adapter selected by a factory and pointed to an endpoint via environment config.

## 5. Constructor Injection: Passing Dependencies into Objects

Constructor injection is a common way to make dependencies explicit. Components receive dependencies from outside rather than instantiating them.

~~~typescript
interface SeatRepository {
  findActive(showId: string, seatId: string, now: number): Promise<Hold | undefined>;
  createIfNoActiveHold(hold: Hold, now: number): Promise<boolean>;
}

interface Clock {
  now(): number;
}

class HoldSeatService {
  constructor(
    private readonly seats: SeatRepository,
    private readonly clock: Clock
  ) {}

  async hold(input: Hold): Promise<'HELD' | 'UNAVAILABLE'> {
    const now = this.clock.now();
    const created = await this.seats.createIfNoActiveHold(input, now);
    return created ? 'HELD' : 'UNAVAILABLE';
  }
}
~~~

Tests can pass `FakeSeatRepository` and `FixedClock`. The production composition root passes `DatabaseSeatRepository` and `SystemClock`.

Here `createIfNoActiveHold` must be atomic per contract: the repository checks and creates in a single operation with proper guarantees. Do not rely on a separate read-then-write sequence, because two concurrent requests could both see the seat as available. Unit tests with a fake only check port invocation logic; integration/concurrency tests with a real database must verify transactions or constraints enforce that guarantee.

### 5.1. Benefits

- Dependencies are immediately visible in the constructor.
- Tests can swap individual collaborators.
- No global state mutations needed to swap dependencies.
- Components are easy to run in isolation.
- Production/test configuration is centralized in the composition root.

### 5.2. Limitations and Cautions

- Constructors can bloat if a class has too many responsibilities.
- Avoid passing a large service locator and letting the class pull every dependency itself.
- Do not inject unneeded dependencies just to mock them.
- Dependencies should be declared according to capabilities the class actually uses.
- Avoid making tests manually construct complex production-like object graphs when only one unit is needed.

If a constructor has a dozen dependencies, it may signal the class is doing too much or module boundaries are misplaced.

## 6. Function Parameter Seams: Passing Controllable Behavior

A simple dependency can just be a function. Creating a separate class/interface is unnecessary.

Example testing seat-hold expiration calculation:

~~~typescript
type Now = () => number;
type IdGenerator = () => string;

function createHold(
  showId: string,
  seatId: string,
  customerId: string,
  now: Now,
  newId: IdGenerator
): Hold {
  const createdAt = now();

  return {
    id: newId(),
    showId,
    seatId,
    customerId,
    createdAt,
    expiresAt: createdAt + 300000
  };
}
~~~

Tests can supply deterministic functions:

~~~typescript
const fixedNow = () => 1000000;
const fixedId = () => 'HOLD-TEST-01';

const hold = createHold(
  'SHOW-1',
  'A12',
  'CUSTOMER-1',
  fixedNow,
  fixedId
);

expect(hold.id).toBe('HOLD-TEST-01');
expect(hold.expiresAt).toBe(1300000);
~~~

### 6.1. When to Use Function Seams?

- Clocks or time sources.
- ID generators.
- Random sources.
- Small policies or predicates.
- Callbacks to record events.
- Retry delays/schedulers.
- Simple config readers.

If a group of functions shares significant state and contract, an object/interface can be clearer. Choose abstractions by responsibility, not mock count.

## 7. Factory Seams: Controlling Dependency Creation

Some dependencies cannot be instantiated directly at constructor time because they need per-request configuration or initialization. Factory seams allow swapping creation logic.

~~~typescript
interface PaymentClient {
  charge(input: ChargeRequest): Promise<ChargeResult>;
}

interface PaymentClientFactory {
  create(merchantId: string): PaymentClient;
}

class PaymentService {
  constructor(private readonly factory: PaymentClientFactory) {}

  async charge(merchantId: string, input: ChargeRequest): Promise<ChargeResult> {
    const client = this.factory.create(merchantId);
    return client.charge(input);
  }
}
~~~

In tests, the factory can return a fake or mock client. In production, the factory creates an HTTP client with the right credentials and endpoint.

### 7.1. Be Careful with Global Factories

A global factory can make tests order-dependent if a test swaps the implementation without restoring it. Prefer passing factories via object graphs or explicit scopes. If a global registry must be used, reset it in a `finally` block and avoid running parallel tests against the same mutable registry.

## 8. Ports and Adapters: Seams at Architectural Boundaries

Ports and adapters (also called hexagonal architecture) place application logic at the center and define ports the application needs. Adapters implement ports to connect databases, HTTP, message brokers, or external services.

Example:

~~~text
                  +----------------------+
                  |    Booking API       |
                  +----------+-----------+
                             |
                             v
                  +----------------------+
                  |  Booking Application |
                  |  HoldSeatService     |
                  +---+--------------+---+
                      |              |
             SeatRepository      PaymentGateway
                      |              |
             +--------+---+     +----+-------------+
             | DB Adapter |     | HTTP Adapter     |
             +------------+     +------------------+

          Tests can replace adapters with Fakes/Mocks
          or use real adapters in integration tests.
~~~

### 8.1. Ports Belong to Application Needs

Ports describe capabilities the application requires, not necessarily copies of vendor APIs.

For example, the application needs:
- Create payment.
- Look up payment by reference.
- Handle declined results.

The `PaymentGateway` port should express those actions. The adapter handles translating them into the provider's specific requests/responses.

### 8.2. Production Adapters and Test Adapters

| Port | Production Adapter | Test Adapter |
|---|---|---|
| `SeatRepository` | `DatabaseSeatRepository` | `InMemoryFakeSeatRepository` |
| `PaymentGateway` | `HttpPaymentGateway` | `FakePaymentGateway` or mock |
| `Clock` | `SystemClock` | `FixedClock` |
| `EventPublisher` | `BrokerEventPublisher` | `InMemoryEventPublisher` |
| `FileStore` | `ObjectStorageFileStore` | `TemporaryFileStore` |

Crucially, both adapters must satisfy the port's semantics within the stated scope. Otherwise, tests using test adapters can yield results that differ from production.

## 9. Seams for Time, Randomness, and IDs

Time-fetching and random functions are often overlooked during dependency analysis, yet they directly affect reproducibility.

### 9.1. Time

Do not call the system clock everywhere directly if logic requires testing exact timestamps. Pass a `Clock` or `now` function so tests control:
- Before expiration.
- Exact expiration time.
- After expiration.
- Month/year rollovers.
- Timezones and daylight saving where applicable.

At the same time, integration tests are needed for real schedulers or runtimes if features rely on system timers.

### 9.2. Randomness and IDs

Passing a generator helps:
- Keep test expected IDs stable.
- Reproduce seeds.
- Test collision handling.
- Test idempotency.
- Avoid patching outputs after execution.

Do not hard-code IDs in production just to make tests easy. Swap the ID source at the seam, keeping format/uniqueness rules in appropriate implementations.

### 9.3. Environment and Feature Flags

Reading environment variables directly inside domain logic makes tests hard to control. Parse config at the composition root and pass validated configuration objects into the application.

Tests must verify:
- Default values.
- Missing/invalid values.
- Sandbox/production differences.
- Feature flags enabled/disabled.
- Invalid config fails clearly.

Do not use mocked config to conclude real deployment config files or secrets load properly; startup/config integration tests are still needed.

## 10. Seams for HTTP and External Services

An HTTP client is a dependency substitutable at several levels:
- Mock client methods to verify created requests.
- Fake adapters to return stateful responses.
- Mock servers to test serialization, headers, and transport.
- Provider sandboxes to test integration contracts.
- Real providers under approved procedures when production-like behavior must be verified.

### 10.1. Choosing Seam Level by Question

| Testing Question | Appropriate Substitution Level |
|---|---|
| Does the application request charging the right amount/currency? | Mock/Spy at the `PaymentGateway` port. |
| Does the adapter serialize requests and parse responses accurately? | Mock HTTP server or adapter contract test. |
| Does the system handle provider callbacks properly? | Sandbox or contract-based callback fixtures. |
| Are credentials/endpoints configured properly? | Integration test in test environment. |
| Does the provider meet real latency/quota behavior? | Controlled test with sandbox or approved environment. |

There is no need to call the real provider in every unit test. However, a mock returning `APPROVED` does not prove the provider accepts real requests.

### 10.2. Timeouts, Retries, and Network Errors

Transport seams can simulate:
- Timeouts.
- Connection resets.
- HTTP `429`/`5xx`.
- Schema-invalid responses.
- Late or duplicate callbacks.
- Network unavailability.

Tests must verify retry policies, idempotency, circuit breakers, and final states. Transport mocks only prove application logic reacts to constructed responses; integration tests are still needed to verify real timeout/TLS/serialization settings.

## 11. Seams for Databases and Persistence

A repository port decouples application tests from the database. Yet databases have semantics that Fakes or Mocks cannot fully represent.

### 11.1. When Mock Repositories Fit

- Only testing how a service handles a specific return value.
- Verifying an operation was called with exact arguments.
- Simulating persistence errors at the application boundary.
- Database behavior is outside the test's question.

### 11.2. When Fake Repositories Fit

- Stateful behavior across multiple operations is needed.
- Saving/finding/updating records under a simple contract is needed.
- Fast, isolated data creation is needed.
- Testing orchestration or domain services.

### 11.3. When a Real Database Must Be Tested

- SQL/query mapping matters.
- Unique/foreign key/check constraints need verification.
- Transactions/rollbacks/locking/isolation are targets.
- Migrations or indexes changed.
- Pagination, sorting, or query performance matters.
- Concurrency can cause lost updates or duplicate records.

### 11.4. Test Boundary Example

- Unit test: `HoldSeatService` uses a fake repository to verify application rules.
- Contract test: run the same repository contract against both the fake and `DatabaseSeatRepository`.
- Integration test: use a real test database to verify unique constraints and transactions.
- Concurrency test: multiple transactions attempt to hold the same seat and verify invariants.

Do not use unit test results with a mock repository as evidence for database transactions.

## 12. Seams for Files, Queues, and Notifications

Other dependencies should also have clear boundaries.

### 12.1. File System

A `FileStore` port can define write/read/delete. Tests use temporary directories or in-memory fakes. Integration tests must verify permissions, encodings, paths, capacity, atomic writes, and real storage semantics when required.

### 12.2. Message Queues

An `EventPublisher` port lets the application emit events without knowing the concrete broker. Tests can use an in-memory publisher to test event logic; integration tests must verify serialization, routing, delivery, retries, ordering, and consumer groups per contract.

### 12.3. Email/SMS

A `NotificationSender` seam lets tests check message content and sending conditions without sending real emails/SMS. Use sinks or sandboxes for integration tests. Do not let mock-only tests cause the team to forget checking templates, sender configurations, domain authentication, or real recipient mappings when those factors matter.

## 13. What Do Mocks Help With and Where Are Their Limits?

A mock is a test double configured to record and/or verify interactions. Mocks are helpful when the test question is “did this component ask its collaborator to perform the right action?”.

Examples:
- `PaymentGateway.charge` was called exactly once.
- Request contains the right amount and currency.
- `NotificationSender` was not called when payment was declined.
- `EventPublisher` was called after the order entered a valid state.

### 13.1. Mocks Suit Interaction Contracts

~~~typescript
const payment = {
  charge: jest.fn().mockResolvedValue({
    status: 'APPROVED',
    reference: 'PAY-TEST-01'
  })
};

const service = new CheckoutService(payment, repository);
await service.checkout(order);

expect(payment.charge).toHaveBeenCalledTimes(1);
expect(payment.charge).toHaveBeenCalledWith({
  orderId: order.id,
  amount: 250000,
  currency: 'VND'
});
~~~

This is an illustrative example using Jest syntax. In real tests, ensure the repository and order are properly prepared, and interaction assertions relate to the contract under test.

### 13.2. Mocks Do Not Prove Collaborator Implementations Work

The test above does not prove:
- `HttpPaymentGateway` serializes requests properly.
- Headers/signatures are generated properly.
- TLS, timeouts, and retries are configured properly.
- The provider accepts the request.
- Callbacks verify signatures properly.
- The database saves payments properly.

The mock only proves `CheckoutService` invoked its payment collaborator as asserted.

## 14. Risks of Mock-Only Testing

Mock-only testing is the situation where most or all dependencies are replaced by mocks across all tests, even where integration or infrastructure evidence is needed.

### 14.1. Tests Can Verify Implementation Instead of Behavior

If tests mock every method and assert internal call ordering, tests can pass when user-facing behavior is wrong simply because the call sequence matches expectations.

For example, a service calls:
1. `repository.save(order)`.
2. `payment.charge(amount)`.
3. `ticket.issue(order)`.

Tests may pass because methods were called in order, yet the real payment amount is wrong due to adapter mapping or order total miscalculation elsewhere.

### 14.2. Mocks Can Create Impossible Worlds

A mock can return states violating invariants:
- Payment both `DECLINED` and `APPROVED`.
- Repository returns a record not present in the database.
- Queue confirms message published even though the real broker rejects it.
- Provider returns a field the real schema never emits.

If tests do not constrain valid mock states, the team is testing logic against an unrealistic model.

### 14.3. Mocks Can Drift from Contracts

When a provider API changes:
- The real adapter sends the old field.
- The mock still returns a success response matching the old schema.
- Unit tests keep passing.
- Integration failures surface only after deployment.

Contract tests or sandbox tests are needed to catch this drift.

### 14.4. Mocks Can Hide Wiring and Configuration Errors

All unit tests may pass the right mocks into services, while the production composition root:
- Registers the wrong adapter.
- Omits credentials.
- Selects the wrong endpoint.
- Fails to register consumers.
- Uses an inappropriate default timeout.
- Instantiates two separate instances causing inconsistent state.

Integration/smoke tests must check that the application is wired properly as run in reality.

### 14.5. Over-Mocking Makes Tests Brittle

If tests assert on:
- Every method call.
- Internal ordering.
- Call counts unrelated to behavioral contracts.
- Private method names or implementation structure.

Any behavior-preserving refactor breaks tests. Tests then impede safe changes and the team loses trust.

### 14.6. Mock-Only Risk Matrix

| Risk | Why Mock-Only Misses It | Additional Evidence |
|---|---|---|
| Wrong SQL/query | Mocks do not execute SQL. | Database integration test. |
| Transaction race | Mocks do not reproduce locking/isolation. | Concurrency test with real DB. |
| Wrong HTTP serialization | Port mocks bypass adapters. | Adapter contract/mock-server test. |
| Misconfiguration | Tests wire dependencies manually. | Composition/startup smoke test. |
| Provider schema change | Mocks still return old responses. | Contract/sandbox test. |
| Wrong queue routing | In-memory mocks skip the broker. | Broker integration test. |
| Wrong storage permissions | Mocks bypass real policies. | Integration/security test. |
| Retries create duplicates | Mocks may not simulate delivery semantics. | Retry/idempotency integration test. |

## 15. Avoiding Both Extremes: Mocking Everything and Mocking Nothing

Mocking too much destroys integration evidence. Mocking nothing makes unit tests slow, network-dependent, and hard to reproduce. Choose substitution levels by boundary.

| Question | Usually Appropriate Choice |
|---|---|
| How does business logic handle collaborator outcomes? | Stub/Fake or Mock at port. |
| Does the application send the right command? | Mock/Spy at port if interaction is contract. |
| Does multi-step state need maintenance? | Fake. |
| Does the adapter transform requests/responses right? | Adapter test with mock server or sandbox. |
| Are database constraints/transactions right? | Real database in integration test. |
| Is the system wired/configured right? | Startup/composition smoke test. |
| Does the user workflow work end-to-end? | E2E with appropriate representative/real dependencies. |

### 15.1. Selecting Real Dependencies by Scope

Not every dependency must be real in a single test. You can:
- Use a real database while mocking email.
- Use a payment sandbox while faking notifications.
- Use a real broker while faking external analytics.
- Use real services while simulating out-of-scope providers.

What matters is stating clearly which boundaries are verified for real and which are substituted.

## 16. Contract Tests Bridge Seams and Real Implementations

Contract tests verify that implementations satisfy an agreed set of behaviors at a boundary.

Example `SeatRepository` contract:
- Save a hold and query it back.
- Prevent duplicate holds per rules.
- Handle expiration boundaries accurately.
- Return not-found with accurate semantics.
- Preserve show/seat relationships.

Run the same contract test suite against:
1. `InMemoryFakeSeatRepository`.
2. `DatabaseSeatRepository`.

If the Fake passes while the real implementation fails, either the real adapter drifted from the contract or the Fake modeled it wrongly. Determine the true contract from requirements rather than picking one implementation arbitrarily as ground truth.

### 16.1. Consumer-Driven Contracts

For independent APIs/services, a consumer can describe the requests/responses it relies on. The provider verifies it satisfies that contract. This catches schema or semantic changes before two services integrate in production.

Contract tests do not replace all E2E or performance tests. They focus on agreements between components.

## 17. Integration Tests Verify What Mocks Cannot

Integration tests exercise two or more real components working together across a boundary needing verification.

Examples:
- Application + real database.
- HTTP adapter + mock server with schema/transport.
- Producer service + broker + consumer.
- Application + payment sandbox.
- Startup configuration + dependency container.

### 17.1. Keep Integration Tests Focused

- Pick specific boundaries and objectives.
- Use isolated data.
- Manage cleanup and side effects.
- Wait for async conditions with timeouts.
- Record build, config, endpoint, and correlation IDs.
- Test only semantics that integration tests must prove.

Integration tests can be slower than unit tests, so select them by risk rather than duplicating every unit case.

### 17.2. Test Pyramid and Portfolio

A balanced test suite may include:
- Many fast unit/component tests.
- A moderate number of integration/contract tests.
- A small E2E suite for critical journeys.
- Manual exploratory and usability sessions based on changes/risk.

This is a guideline, not a rigid ratio. Systems with complex boundaries or high data risk may need more integration tests. Choose based on architecture and failure modes.

## 18. Designing Seams Without Over-Complicating Architecture

Testability is an architectural quality, but abstractions should not be created just so a mocking framework can replace every class.

### 18.1. Design Principles

- Separate domain logic from I/O and frameworks.
- Place dependencies at business/technically meaningful boundaries.
- Use interfaces/ports for external capabilities when substitution adds value.
- Put config and system resources in the composition root.
- Use immutable inputs/outputs where fitting.
- Pass clock/random/ID sources when they affect expected results.
- Keep adapters thin and easy to contract-test.
- Avoid letting the domain layer import vendor SDKs directly when avoidable.

### 18.2. Avoid Unnecessary Abstractions

Not every pure function needs an interface. There is no need to mock a simple summation function when inputs can be passed and outputs checked directly.

Do not create an interface with a single implementation and no meaningful substitution boundary if it merely lengthens code. However, external dependencies like payment providers, databases, or clocks usually warrant clear boundaries.

### 18.3. Composition Root

The composition root is where the application wires implementations:
- Production selects database adapter, HTTP payment adapter, system clock.
- Tests select fake repository, mock gateway, or fixed clock.
- Staging selects sandbox gateway and suitable configuration.

Do not let business logic check environments and instantiate production/test adapters in scattered places. Implementation selection should be centralized, reviewable, and covered by startup tests.

## 19. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| Class instantiates database/client inside | Hard to replace dependencies. | Constructor/factory injection. |
| Mocking every collaborator in every test | No integration evidence. | Add contract and integration tests. |
| Mocking the class under test | Real logic is untested. | Keep SUT real, swap its dependencies. |
| Asserting every internal call | Brittle tests on refactor. | Assert public behavior or needed interaction contracts. |
| Global mutable test registry | State leaks and parallel conflicts. | Explicit dependency scopes, isolated instances. |
| Interface for every function | Unnecessary abstraction, hard to read. | Create seams at meaningful boundaries. |
| Fake and production share buggy code | Common-mode defects, false-positive passes. | Independent contracts and integration tests. |
| Invalid mock responses | Models impossible states. | Base on real contracts/schemas. |
| Testing adapter only with mocked adapter | Real adapter code never runs. | Mock server/sandbox and contract tests. |
| Not testing composition root | Wiring/config errors slip through. | Startup/smoke tests with realistic test configs. |
| Exposing test hooks in production API | Opens unnecessary control surface. | Prefer controlled internal injection/configuration. |
| Replacing all dependencies with mocks in E2E | E2E no longer proves key integration. | Replace only out-of-scope dependencies and document boundaries. |

## 20. Combined Example: Designing Seams for a Ticket-Booking Flow

### 20.1. Responsibility Breakdown

The booking application needs:
- `SeatRepository`: check and hold seats.
- `PaymentGateway`: collect payment.
- `Clock`: determine timestamps.
- `IdGenerator`: generate order/payment IDs.
- `EventPublisher`: emit `BookingConfirmed`.

Each dependency is a distinct capability. The service does not need to know database drivers, HTTP libraries, brokers, or UUID generation details.

### 20.2. Test Strategy

| Test | `SeatRepository` | `PaymentGateway` | `Clock`/ID | Objective |
|---|---|---|---|---|
| Unit booking rules | Fake | Stub | Fixed | Seat-holding logic and business outcomes. |
| Interaction test | Fake | Mock | Fixed | Sends right amount/currency and skips payment when seat unavailable. |
| Repository contract | Implementation under test | Unused | Fixed | Hold storage/query semantics. |
| Database integration | Real DB | Fake | Fixed | Constraints, transactions, mappings. |
| Payment adapter contract | No real DB needed | HTTP mock server or sandbox | Fixed | Request/response, signatures, error mapping. |
| End-to-end booking | Real test DB/broker when in scope | Sandbox | System/controlled clock | Critical integration journey. |

### 20.3. What Remains Unproven?

Unit tests with a Fake repository do not prove two competing transactions are handled correctly by the database. Interaction tests with a Mock payment do not prove the provider accepts requests. Adapter tests with a mock server do not prove sandbox endpoints are configured properly. Startup tests do not prove the full end-to-end workflow.

Document these gaps explicitly in the test strategy so the team knows what evidence is still missing.

## 21. Hands-On Exercise

### Scenario

A `CheckoutService` class currently:
- Creates an SQL client internally.
- Reads `Date.now()` directly.
- Calls an HTTP payment SDK directly.
- Generates UUIDs inside the method.
- Sends emails using a global notification singleton.

Current tests must start a database and mock HTTP modules globally. Parallel tests occasionally cross-contaminate notification state.

**Requirements:**
1. List all dependencies and classify them as hidden or explicit.
2. Propose seams for database, clock, payment, ID, and notification.
3. Choose constructor injection, function seam, or factory for each dependency.
4. Sketch interfaces/ports for `CheckoutService`.
5. Decide which parts should use Mock, Stub, Fake, and real dependencies.
6. Propose missing contract/integration tests.
7. Explain how to test the composition root and avoid global state.

### Suggested Solution

- Database: extract `CheckoutRepository` port; use Fake for unit, real database for integration.
- Clock: pass `Clock` or `now` function; use `FixedClock` in unit tests.
- Payment: extract `PaymentGateway`; Mock to verify command, adapter contract/sandbox to test HTTP.
- ID: pass `IdGenerator`; fixed generator in tests.
- Notification: extract `NotificationSender`; Spy/Mock to verify timely sending, test sink for integration.
- Composition root: startup tests verify implementations and configs are registered properly.
- Parallel safety: instantiate scoped dependencies, avoid test-wide mutable singletons.

No need to create interfaces for every pure function. Create seams only at dependencies with side effects, sources of variation, or boundaries needing substitution/observation.

## 22. Testability Evaluation Process

1. List dependencies the component uses, including time, randomness, files, config, and global state.
2. Identify test questions and risks to verify.
3. Mark which dependencies need control, observation, or real execution.
4. Choose the smallest seam meeting the need.
5. Create clear enabling points: constructor, function parameter, factory, or composition root.
6. Keep real production implementations in tests that need to verify them.
7. Use mocks/stubs/fakes appropriately for out-of-scope boundaries.
8. Write contract tests for adapters with critical semantics.
9. Add integration/smoke tests for wiring, config, and infrastructure.
10. Document substituted boundaries and unverified risks.

### 22.1. Design Review Questions

- Does the component instantiate uncontrollable dependencies internally?
- Can clocks, randomness, or ID sources be swapped to test boundaries?
- Can domain logic be tested without network/database?
- Are mocks verifying behavior or implementation details?
- Do real adapters have contract/integration tests yet?
- Is the composition root tested with realistic configuration?
- Are there global mutable states or singletons affecting parallel tests?
- When replacing dependencies, do expected results remain independent?

## 23. Checklist for Seams and Mock Limits

**Identifying Dependencies**
- [ ] Explicit and hidden dependencies listed?
- [ ] Side effects and sources of variation identified?
- [ ] Boundaries needing real verification identified?

**Designing Seams**
- [ ] Can dependencies be replaced without editing the logic under test?
- [ ] Are enabling points clear and centralized?
- [ ] Do interfaces/ports express application needs rather than vendor APIs?
- [ ] Are unnecessary abstractions avoided?
- [ ] Are global states and singletons controlled?

**Using Mocks/Test Doubles**
- [ ] Are mocks used only when interactions are what needs proving?
- [ ] Are stubs/fakes chosen when responses/state fit better?
- [ ] Do tests avoid mocking the logic under test itself?
- [ ] Do mock responses reflect real contracts and plausible states?
- [ ] Do assertions avoid coupling tightly to non-contract internals?

**Integration Evidence**
- [ ] Do real adapters have contract tests?
- [ ] Do critical database, queue, HTTP, or file semantics have integration tests?
- [ ] Does the composition root/config have startup or smoke tests?
- [ ] Are sandboxes/providers tested at appropriate scope?
- [ ] Are limits of mock-only testing explicitly documented?

## 24. Key Takeaways

**A dependency seam is a boundary allowing a dependency to be swapped or controlled without modifying the logic under test.** Seams can be constructors, function parameters, factories, ports/adapters, modules, configurations, or network boundaries. They help tests control time, randomness, data, I/O, and external services.

Mocks are useful for checking interactions at boundaries, but mock-only testing does not prove real adapters, databases, transactions, queues, providers, configurations, or wiring work properly. Use Fakes when stateful behavior is needed, Stubs when predefined responses are needed, Mocks/Spies when interactions must be verified, and real dependencies when the objective requires integration evidence.

Keep the logic under test as the real implementation, create small and clear seams, and layer evidence across unit, contract, integration, smoke, and end-to-end tests. Before concluding a test suite is trustworthy enough, ask: **“Which dependencies were substituted, which adapters ran for real, and which risks still lack evidence?”**
