# Preserving the Ability to Change Internal Structure While Keeping Tests Meaningful

## Objective

A good test suite must give the team confidence to change internal implementation while knowing product behavior remains intact. If tests depend too tightly on private function names, internal collaborator call counts, intermediate calculation step ordering, or temporary object layouts, a behavior-preserving refactor can still break dozens of tests. The team then spends effort updating tests solely to mirror the new structure and gradually loses the ability to distinguish safe refactors from real regressions.

To keep tests durable, focus on observable behavior at meaningful boundaries: inputs, outputs, persisted state, emitted messages, returned errors, and external system commitments. Test doubles isolate dependencies at these boundaries, yet misusing them can turn tests into duplicates of the implementation and leave them passing even when real behavior is wrong.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson covers choosing test boundaries, distinguishing behavior from implementation details, designing test seams, selecting appropriate stubs/fakes/mocks/spies, verifying state and interactions, protecting dependency contracts, and refactoring while keeping tests valuable. The goal is creating tests with clear assertions, requirement traceability, and enough stability to support internal structural change.

## 1. Why Do Tests Break During Refactoring?

Tests can fail for two distinct reasons:

- **Regression:** observable behavior changed and no longer satisfies requirements.
- **Test brittleness:** implementation changed while behavior remained right; tests failed because they depended on internal details.

These two cases must be distinguished before editing tests. If every failing test is blindly updated to pass without reviewing assertions, the team may silently hide a regression. If every failure is treated as a product bug, refactoring costs climb and tests become an obstacle to change.

### 1.1. Example of an Implementation-Coupled Test

Suppose an order-total service initially calls three internal functions:

~~~text
calculateSubtotal()
applyDiscount()
calculateShipping()
~~~

A test might assert that each function is called exactly once in that exact order. After refactoring, the team replaces the three functions with an optimized function or a different pipeline. If final totals, persisted data, and emitted events remain right, tests enforcing the old call sequence no longer represent business requirements.

Tests should focus on what users or dependent systems actually observe: accurate totals, discounts applied per rules, accurate shipping fees, and no unintended transactions created.

### 1.2. Signs Tests Are Too Tied to Structure

- Tests fail when renaming, extracting, or merging private functions.
- Tests assert call counts on helpers with no external commitment.
- Tests mock almost every class inside the same module.
- Assertions inspect internal call order instead of meaningful outcomes or side effects.
- Tests demand temporary objects have exact field counts or layouts even though that layout is not a contract.
- Small refactors require updating numerous unrelated fixtures and expectations.
- Tests pass when mocks return expected outputs even though the real adapter cannot produce them.

A single sign does not automatically prove a test is wrong. Some interactions or structures are part of a contract, such as sending one payment command or emitting an event after commit. Determine what genuinely matters to callers and integrated systems.

## 2. Starting from Behavior and Contracts

A contract describes what a component commits to its consumers. It can be a public API, interface, schema, business rule, event, data format, or error convention.

### 2.1. Observable Behavior

A test can observe many kinds of outcomes:

- Return values or responses.
- Created, updated, or deleted state.
- Data written to storage.
- Emitted events or messages.
- Requests sent to external services.
- Error codes, error types, or messages per contract.
- Access permissions and resource effects.
- Invariants such as total amounts or balances.
- Timing, ordering, or idempotency properties when required.

Not every detail needs verification in a single test. Selecting the right observations keeps tests focused and understandable.

### 2.2. Contracts Differ from Implementation

For instance, the contract of `calculateTotal` may state the total equals subtotal plus fees minus discounts, rounded per currency rules. The contract does not mandate using three separate functions, a specific loop, or a particular decimal library.

If the implementation switches from sequential calculations to a rule table or another service, contract tests can remain unchanged.

### 2.3. Placing Assertions at the Right Level

Overly weak assertions miss bugs; overly granular assertions lock down implementation. Ask:

1. If this value is wrong, would users or integrated systems notice?
2. Does the requirement specify exact values, types, ordering, or occurrence counts?
3. Is this a public contract or an implementation choice?
4. Can the same commitment be checked more clearly via final outputs or state?

For example, if the requirement allows creating only one payment transaction, the payment gateway call count is part of the contract. If the requirement specifies only the final total, the call count of an internal calculation function is typically not a contract.

## 3. Choosing Meaningful Test Boundaries

A test boundary is the point where one component communicates with another or where data crosses a contract. Boundaries define test scope and ideal places to substitute dependencies with test doubles.

### 3.1. Types of Boundaries

- **Public API:** HTTP endpoints, RPCs, commands, or public functions.
- **Module boundary:** interfaces between modules or packages.
- **Persistence boundary:** repositories, databases, or object storage.
- **Network boundary:** HTTP clients, message brokers, or external services.
- **Time boundary:** clocks, schedulers, timeouts, or expiration dates.
- **Filesystem boundary:** reading, writing, renaming, or deleting files.
- **Process boundary:** command lines, subprocesses, or workers.
- **UI boundary:** user actions and rendered content.

Good boundaries usually carry relatively stable contracts representing what callers need. They are also where dependencies can be swapped for fakes, stubs, or adapters in tests.

### 3.2. Testing a Component Through Interfaces

Suppose `OrderService` must save orders and submit payment requests. Dependencies can be expressed via interfaces:

~~~text
OrderRepository.save(order)
PaymentGateway.charge(request)
Clock.now()
~~~

Tests for `OrderService` can use a fake repository, payment stub, and fixed clock. Assertions focus on:

- The order is saved with the right status and total.
- The payment request contains the right amount and currency.
- If payment fails, order state obeys business rules.
- The creation timestamp comes from the supplied clock.

The test does not care how many times `OrderService` calls an internal helper.

### 3.3. Boundaries Do Not Require Separate Classes or Services

A boundary can be a function parameter, interface, module export, adapter, message schema, or transaction. Do not create abstractions around every function just for mocking. Introduce seams only when a dependency or contract warrants isolation, substitution, or testing.

### 3.4. Boundaries in Layered Architectures

In layered or ports-and-adapters architectures, you can test:

- Domain logic with pure dependencies or fakes.
- Individual adapters against database, HTTP, or message broker contracts.
- API/controllers via requests and responses.
- Full flows via selective integration or end-to-end tests.

Tests at each layer answer different questions. Domain tests verify rules; contract tests verify adapters honor agreements; end-to-end tests confirm pieces coordinate in a realistic environment.

## 4. Designing Test Seams and Dependency Injection

A test seam is a spot where how a component is wired or executed can be swapped so tests control dependencies. Dependency injection is a common way to pass dependencies in from outside.

### 4.1. Constructor Injection

~~~text
class InvoiceService:
    constructor(repository, taxPolicy, clock)
~~~

Tests can pass a fake repository, a fixed tax policy, and a fake clock. Production passes real adapters. This makes dependencies explicit and prevents tests from mutating global state.

### 4.2. Function Parameters

For small logic units, passing dependencies as arguments can suffice:

~~~text
createExpiry(now, duration)
~~~

Instead of reading the system clock internally, the function accepts `now` as input. Tests verify exact boundary timestamps without depending on wall-clock execution time.

### 4.3. Interfaces or Ports

When swapping adapters, define small contracts:

~~~text
interface PaymentGateway:
    charge(amount, currency, idempotencyKey)
~~~

The real implementation calls the payment provider; test fakes or stubs satisfy the interface. The contract should capture data types, outcomes, errors, timeouts, and required idempotency.

### 4.4. Avoid Abstractions Built Solely for Mocking

Do not create one-to-one interfaces for every class when no substitution boundary or useful contract exists. Unnecessary abstractions make code harder to navigate and obscure real relationships. Prioritize dependencies with external effects, independent change rates, or test-control needs.

### 4.5. Avoid Global Mutable State as Primary Seams

Mutating global clocks, singletons, or environment variables in tests introduces order dependencies and race conditions. If unavoidable, always restore state during teardown and isolate tests. Passing dependencies via constructors or parameters is cleaner.

## 5. Types of Test Doubles

A test double substitutes for a dependency in a test. Each type serves a specific role. Frameworks sometimes use terms differently; what matters is team alignment on definitions and usage.

### 5.1. Dummy

A dummy is passed to satisfy signatures, and the test never exercises its behavior. For example, an empty context passed to a function whose tested branch never reads the context.

Dummies must not be used when the dependency's behavior affects outcomes, because they provide no evidence for that contract.

### 5.2. Stub

A stub returns preconfigured data or errors, controlling inputs from dependencies.

Examples:

~~~text
paymentGateway.charge(...) -> Approved(transactionId="TX-1")
~~~

Or:

~~~text
paymentGateway.charge(...) -> Declined(reason="insufficient_funds")
~~~

Stubs fit when checking how a component reacts to a specific outcome. They do not inherently prove the component called the right dependency unless paired with interaction recording.

### 5.3. Fake

A fake is a simple working implementation, typically keeping state in memory or simulating part of a dependency.

For instance, `InMemoryOrderRepository` supports `save`/`find` and allows checking order state after a service runs. Fakes are useful when tests perform consecutive operations or inspect final state without starting a real database.

Fakes must uphold important contracts of the real implementation. If a fake omits transactions, unique constraints, or isolation that logic depends on, integration tests with a real database are required.

### 5.4. Spy

A spy records interactions while optionally executing real behavior or delegating to another implementation. Tests can inspect sent requests, arguments, or call counts.

Spies fit when interaction is part of the contract, such as verifying one payment request was sent. Avoid verifying every internal helper call.

### 5.5. Mock

A mock is a test double with interaction expectations. Tests define which methods must be called, with what arguments, and sometimes in what order. Tests fail when expectations go unmet.

Mocks fit meaningful side effects or interaction protocols, such as sending one refund command after verifying eligibility. Mocking deep into internal collaborators easily produces brittle tests.

### 5.6. Comparison Table

| Type | Primary role | Usage example |
|---|---|---|
| Dummy | Satisfies unused parameter | Context irrelevant to the test branch |
| Stub | Returns predefined outcomes | Gateway returning Approved or Declined |
| Fake | Provides simple stateful implementation | In-memory repository |
| Spy | Records interactions | Inspecting sent payment requests |
| Mock | Verifies interaction expectations | Ensuring one refund command per contract |

One object can combine traits of several types depending on the framework. Describe its role in the test rather than relying on class names.

## 6. Choosing Between Real Dependencies and Test Doubles

Not every dependency should be mocked. Choose based on boundaries, required fidelity, and environment cost.

### 6.1. When to Use Real Dependencies

Prefer real dependencies when:

- The component is lightweight, deterministic, and fast.
- Its behavior is an essential part of what is being tested.
- Fakes are hard to keep accurate or risk masking bugs.
- Real integration must be checked, such as queries, transactions, serialization, or adapters.

For pure collection mapping logic, use real lists/maps. For repositories relying on specific transactions or queries, maintain integration tests against a production-compatible database.

### 6.2. When to Use Stubs or Fakes

Use test doubles when a dependency:

- Sits outside test control, like a payment provider.
- Is unstable, slow, or incurs fees when called.
- Involves hard-to-control time or state.
- Needs to simulate rare outcomes like timeouts, declines, or unavailable services.
- Forms a boundary needing isolation to verify component logic.

### 6.3. Do Not Mock Everything

Mocking all dependencies can leave tests merely confirming objects call each other as written. If production wiring, serialization, or database queries are broken, tests can still pass because every mock returns scripted outputs.

Maintain integration tests at critical boundaries to verify real adapters and configurations.

### 6.4. Selection Matrix

| Scenario | Usually appropriate choice | Reason |
|---|---|---|
| Pure function, no I/O | Real dependency | Simple and maximally authentic |
| Current time | Fake/fixed clock | Controls thresholds and reproducibility |
| Database repository | Fake for domain tests; real DB for integration | Each test type verifies a different contract |
| Payment provider | Stub/mock in unit tests; separate sandbox/contract tests | Avoid real charges in unit tests |
| Message broker | Fake publisher for logic; broker or contract tests for adapters | Verifies both logic and protocol |
| File system | Real temp directory or fake depending on behavior | Temp directories verify real file semantics |
| Random generator | Controlled seed or deterministic generator | Reproduces failure cases |

## 7. State Verification vs. Interaction Verification

Two assertion styles are commonly used: state verification and interaction verification. Choose based on what the contract requires.

### 7.1. State Verification

Checks state after an action occurs. For example, calling `cancelOrder` and verifying the order becomes `Cancelled`, stock is restored, and no pending payment remains.

State verification is generally durable because it needs no knowledge of the internal steps producing that state.

### 7.2. Interaction Verification

Checks interactions with dependencies. For example, when a refund is approved, the system sends one request to the payment gateway with the exact amount and idempotency key.

Interaction verification is needed when a call holds independent significance, such as transferring money, emitting messages, writing audits, or avoiding sensitive API calls on rejection.

### 7.3. When to Verify Call Counts

Assert call counts only when count is part of the contract or creates an observable effect:

- Must not charge twice.
- Must not emit duplicate non-idempotent events.
- Send only one confirmation email per committed transaction.
- Do not call the payment provider when validation fails.

Do not verify a helper's call count simply because the current implementation calls it once. Refactors may precompute, cache, or split logic without changing behavior.

### 7.4. When to Verify Ordering

Verify ordering if mandated by the contract, such as authenticating before accessing resources, committing before emitting events, or sending requests only after generating an idempotency key. Ordering of internal functions without external significance rarely needs assertions.

### 7.5. Verifying Non-Occurrence of Interactions

Negative interaction checks are valuable when expressing commitments: do not call the gateway if a request is rejected, do not emit events on transaction rollback, do not read another tenant's data. Verify at appropriate boundaries and document why non-invocation matters.

## 8. Avoiding Overspecification and Over-Mocking

Overspecification checks more detail than the contract requires. Over-mocking replaces too many dependencies with mocks, typically coupling tests to internal interaction diagrams.

### 8.1. Overspecification Examples

A test might require:

- `loadCustomer` runs before `loadCart`.
- `calculateTax` is called once.
- `formatAddress` receives an object with exactly five fields.
- `save` runs before `publish`, even though transactions and an outbox satisfy the contract differently.

If these constraints are unspecified, the test locks the implementation. Shift assertions to totals, order states, committed events, or adapter contracts.

### 8.2. Internal Mocks Mirror Implementation

When a test mocks every collaborator of a class, it usually has to know exactly how the class orchestrates them. Splitting a class in two or moving a calculation into a domain object breaks the test even though behavior is unchanged.

Mock at boundaries outside the component under test. Let pure objects in the same domain run for real wherever possible.

### 8.3. Assert Meaningful Outcomes

Instead of checking only that a calculator was called once, prefer:

~~~text
expect(order.total).toEqual(expectedTotal)
expect(order.discountApplied).toBe(true)
~~~

If calling the calculator is an adapter contract or carries bounded cost/effects, interaction assertions can supplement state assertions. There is no blanket ban on mocks; just justify what each assertion protects.

### 8.4. Use Object Mothers or Builders Purposefully

Fixture builders construct valid data without repeating object shapes across tests. However, builders should have clear defaults, support overriding key fields, and avoid generating excessive hidden state. Tests must keep data driving the outcome readable.

## 9. Keeping Tests Stable Across Refactors

A resilient test is not one that ignores discrepancies. It is a test that checks the real contract and changes only when the contract changes.

### 9.1. Test Through Public Behavior

Prefer calling public APIs or component interfaces. Read results via responses, public state, repository boundaries, or event contracts. Avoid accessing private fields or calling private methods just to ease testing.

Lower-level tests may target complex algorithms, yet if a test works only by piercing encapsulation, consider extracting that logic into a unit with its own contract.

### 9.2. Align Assertions with Requirements

Every major assertion should answer an acceptance criterion or invariant. If an assertion cannot link to a behavior worth protecting, consider dropping it or converting it into an appropriate internal check.

### 9.3. Do Not Blindly Assert Every Field

Whole-object equality helps when the object is a contract payload. For behavior-rich entities, comparing entire objects can lock onto internal fields like caches, version numbers, technical timestamps, or unrelated metadata.

Select fields meaningful to requirements and check sensitive fields or invariants explicitly.

### 9.4. Name Tests After Behavior

Names like `returnsFreeShippingAtThreshold` or `doesNotChargeWhenPaymentIsDeclined` describe commitments. Names like `callsHelperBAfterHelperA` describe implementation and turn obsolete when structure changes.

### 9.5. Refactor Tests Deliberately Alongside Code

When a refactor causes a test failure:

1. Read the failing assertion and identify what it checks.
2. Compare before/after behavior at the boundary.
3. Determine whether the contract changed.
4. If behavior is right and the contract is unchanged, update the test to verify the contract.
5. If behavior changed, investigate the regression or update requirements through the proper process.
6. Re-run related tests and integration tests at impacted boundaries.

Never alter expectations solely to make the pipeline green without explaining the difference.

## 10. Example: Refactoring a Pricing Service While Keeping Tests Meaningful

Suppose requirements state:

- Orders meeting the threshold in supported regions qualify for free shipping.
- Discount codes apply only when unexpired and the customer is eligible.
- Payment total follows currency rules.
- If saving the order fails, no payment request may be sent.

### 10.1. Structure-Coupled Tests

A brittle test might mock `subtotalCalculator`, `discountHelper`, `shippingHelper`, and `roundingUtil`, then check every call and sequence. It proves the service orchestrates mocks per the test script without proving the total formula or real adapters work.

### 10.2. Contract-Focused Tests

Use inputs, policies, and a fake repository to verify:

- Totals are exact just below, at, and just above the threshold.
- Unsupported regions do not get free shipping.
- Expired codes are not applied.
- Successfully saved orders carry the right status and total.
- Failed saves generate no payment requests.

### 10.3. Boundary Interaction Tests

The payment gateway is an external system with financial side effects. Spies/mocks can verify a request is sent once after order acceptance, with exact amount, currency, and idempotency key.

Tests do not need to know whether the service uses one or several functions to compute the subtotal. If the implementation switches to a different pricing engine while requests and states stay accurate, tests keep their value.

### 10.4. Pseudocode Example

~~~text
test "does not request payment when saving the order fails":
    repository = FakeOrderRepository(saveResult = Failure)
    gateway = SpyPaymentGateway(result = Approved)
    service = OrderService(repository, gateway, fixedClock)

    result = service.placeOrder(validOrderRequest)

    assert result is Failure
    assert gateway.requests is empty
    assert repository.savedOrders is empty
~~~

This test checks a meaningful commitment: never charge for an order that failed to persist. It has no need to inspect call counts on pricing helpers.

### 10.5. When Refactoring

If the team replaces helpers with a `PricingPolicy` or a pipeline, the test still invokes `placeOrder` and observes the same outcomes. Only if the payment contract changes do related boundary tests require updates.

## 11. Example: Swapping Databases While Domain Tests Retain Value

A service initially uses an ORM directly, later switches to a repository pattern, or migrates from a relational database to another storage engine. If domain tests check SQL queries, table names, or ORM call order, the refactor breaks them.

### 11.1. Test Allocation

- Domain/service tests use a fake repository to check rules and state.
- Repository integration tests use a real database to check mappings, queries, transactions, and constraints.
- Contract tests verify repository adapters satisfy the interface consumed by the service.
- Selective end-to-end tests verify main paths across API and storage.

### 11.2. Example Repository Contract

The contract may stipulate:

- `save` creates or updates entities by identity.
- `findById` returns the persisted entity with supported fields.
- Unique constraints map to appropriate domain errors.
- Transaction rollbacks leave no partial data.
- Ordering or isolation holds if business logic depends on it.

Every repository implementation should run the same contract test suite. When swapping databases, domain tests stay intact; adapter tests run to verify new mappings.

### 11.3. Limits of Fake Repositories

Fakes may not simulate database isolation, locking, constraints, query planners, or collation. Thus, fakes support logic testing without replacing integration tests for those semantics.

## 12. Example: Controlling Time and Non-Deterministic Dependencies

Time, randomness, networking, and filesystems often make tests hard to reproduce if accessed directly.

### 12.1. Clock Seam

Instead of calling `now()` directly in many places, pass a clock into components. Tests can set timestamps right before, right at, or right after deadlines.

~~~text
clock = FixedClock("2026-12-10T10:00:00Z")
service = CouponService(repository, clock)
~~~

When tests rerun, the same clock and inputs yield deterministic results. Expiration contracts remain verified through service outputs.

### 12.2. Random Seam

If logic needs randomness, pass a controlled generator or seed. Tests can verify range, uniqueness, or distribution at an appropriate level. Never assert a specific random output sequence unless the contract dictates that seed.

### 12.3. Network Seam

Stub responses for timeouts, 5xx errors, declines, or malformed payloads. Contract tests or sandbox tests verify real adapters handle protocols, authentication, serialization, and retries as committed.

### 12.4. Filesystem Seam

For file operations, real temporary directories are usually simpler and more reliable than mocks simulating all filesystem semantics. Use fakes when simulating rare errors or behind an explicit file-storage interface.

## 13. Contract Tests for Test Doubles and Adapters

Test doubles help when they accurately reflect contracts. If fakes and mocks exhibit arbitrary behavior, unit tests can pass while real implementations violate agreements.

### 13.1. Shared Contract Tests

Write a shared test suite for a repository or gateway interface and run it against:

- Fakes used in unit tests.
- Real adapters used in integration tests.
- Stub servers or sandboxes used in contract tests.

Not every contract runs identically on every implementation. When intentional differences exist, separate tests or document capabilities explicitly.

### 13.2. Example PaymentGateway Contract

- Requests contain positive amounts, supported currencies, and idempotency keys.
- `Approved` returns a transaction reference.
- `Declined` is never misrepresented as `Approved`.
- Uncertain-state timeouts are handled per policy to avoid double charges.
- Retries reuse the same idempotency key if mandated by contract.
- Invalid responses map to integration errors rather than false successes.

Stubs can simulate these outcomes; real adapters must be tested against mock servers or sandboxes to verify HTTP, serialization, and authentication.

### 13.3. Avoid Turning Fakes into a Second Source of Truth

Fakes must stay simple and contract-aligned. If a fake accumulates production-like branches and rules, it can harbor its own bugs or duplicate implementation flaws. Keep fakes small, back them with contract tests, and rely on integration tests for hard-to-simulate semantics.

## 14. Verifying Errors and Side Effects Across Boundaries

Errors often surface clearly at boundaries. Tests must establish which component handles errors, post-error state, and which actions are permitted.

### 14.1. Error Classification

- Validation errors before calling dependencies.
- Domain errors such as insufficient stock or insufficient permissions.
- Integration errors such as timeouts, connection resets, or schema mismatches.
- Persistence errors such as constraint violations or transaction failures.
- Unexpected errors that must be captured and converted into safe outcomes.

### 14.2. Checking Post-Error State

For each error, verify:

- Were resources created or updated?
- Did the transaction roll back?
- Was an event emitted?
- Was a payment or email sent?
- Could retries produce duplicate side effects?
- Did callers receive the appropriate error code?
- Do logs or audits carry sufficient detail without exposing sensitive data?

### 14.3. Checking Boundary Ordering When Needed

If the requirement is committing data before emitting events, tests must observe that meaningful ordering. Where a transactional outbox is used, assertions can verify outbox records committed in the same transaction rather than mocking internal call ordering.

## 15. Testing Asynchronous and Message-Driven Components

For events, queues, and background workers, test message contracts and final outcomes. Avoid relying on sleep durations or unguaranteed internal ordering.

### 15.1. Checking Messages

Assertions can verify:

- Event type and schema version.
- Aggregate/entity ID.
- Required business fields.
- Correlation ID or causation ID when mandated by contract.
- Idempotency or deduplication keys.
- Events emit only upon success conditions.

### 15.2. Testing Eventual Consistency

When updates occur asynchronously, use deadline-bounded polling or await conditions. Avoid long fixed sleeps that slow suites and introduce flakiness. Define expected final states and maximum durations from requirements.

### 15.3. Do Not Lock Tests to Worker Counts

Unless the contract requires a specific worker layout, do not assert how many times an internal handler is scheduled. Verify events process accurately, final state is right, and no duplicate side effects occur.

### 15.4. Retries and Duplicate Deliveries

If a message broker can deliver duplicates, tests must verify idempotent consumers or policy-compliant duplicate handling. Because this is an important contract, verify final side-effect counts rather than asserting a handler ran once inside one process.

## 16. Traceability: Linking Tests to Behaviors and Boundaries

Resilient tests still need clear traceability. Traceability clarifies why each test exists and which tests need review when contracts change.

### 16.1. Information to Include

- Requirement or business rule ID.
- Component and public contract under test.
- Related boundaries and dependencies.
- Scenarios, conditions, and data.
- Expected results or invariants.
- Required or forbidden side effects.
- Test doubles used and rationale.
- Complementary contract or integration tests.
- Execution evidence and results.

### 16.2. Traceability Example

| Requirement | Boundary | Test | Double | Expected behavior |
|---|---|---|---|---|
| ORD-12: do not pay when order save fails | Repository / PaymentGateway | doesNotRequestPaymentWhenSaveFails | Fake repository, spy gateway | No payment request; no order saved |
| PAY-08: no duplicate charge on retry | PaymentGateway | reusesIdempotencyKeyOnRetry | Stub gateway | Same key; at most one effective charge |
| AUTH-04: only owner or same-tenant support may view order | API / authorization policy | deniesUserFromAnotherTenant | Fake identity provider | Denied with no data exposure |
| EXP-03: expired coupons cannot apply | Clock / CouponRepository | rejectsCouponAtExpiryBoundary | Fixed clock, fake repository | No discount after expiration timestamp |

This table is illustrative. Real IDs and contracts must come from project requirements.

### 16.3. Test Doubles Also Need Traceability

Document why a double is used: controlling time, simulating rare errors, isolating external providers, or verifying side effects. Without a clear reason, consider using the real dependency or a simpler fake.

## 17. When Are Multiple Test Levels Needed?

No single test level proves everything. Balance tests by cost and risk.

### 17.1. Unit Tests

Verify small logic units via public functions or interfaces, typically with lightweight or fake dependencies. Ideal for equivalence classes, boundary values, decision tables, and invariants.

### 17.2. Component/Service Tests

Verify a component with collaborators within a reasonable scope. External dependencies may use test doubles while checking state and boundary interactions.

### 17.3. Contract Tests

Verify both sides understand the same schemas, protocols, and semantics. Valuable when adapters or services evolve independently.

### 17.4. Integration Tests

Verify real databases, brokers, filesystems, or adapters. Catch discrepancies fakes cannot simulate.

### 17.5. End-to-End Tests

Verify selected critical journeys across multiple boundaries. Higher cost and harder diagnostics mean choosing by risk rather than duplicating every scenario.

## 18. Anti-Patterns to Avoid

| Anti-pattern | Issue | Adjustment |
|---|---|---|
| Testing private methods directly | Locks internal structure | Test public behavior or extract meaningful contracts |
| Mocking all collaborators | Tests only confirm mocks coordinate like the implementation | Keep domain objects real; mock at external boundaries |
| Asserting every call and sequence | Behavior-preserving refactors break tests | Verify only contract-level interactions |
| Contract-breaking fakes | Unit tests pass while real adapters fail | Run contract tests on both fakes and adapters |
| Replacing databases with mocks everywhere | Misses queries, transactions, and constraints | Add integration tests against a real database |
| Fixed sleeps | Slow and flaky tests | Await conditions with deadlines |
| Unrestored global state mutations | Order-dependent tests | Dependency injection and cleanup |
| Asserting entire technical objects | Locks unrelated internal fields | Compare contract-meaningful fields |
| Updating expectations just to pass | Can mask regressions | Check behavior against requirements before editing |
| Testing only happy paths through fakes | Misses timeouts, declines, and integration errors | Build stub failure scenarios and integration tests |
| Production-complex fakes | Creates an unreliable second implementation | Keep fakes small and contract-tested |

## 19. Process for Designing Refactor-Resilient Tests

1. **Read requirements:** identify behaviors, data, conditions, outcomes, and exceptions.
2. **Identify contracts:** select public APIs, module interfaces, schemas, events, or persistence boundaries.
3. **List observations:** meaningful outputs, states, errors, events, and side effects.
4. **Classify dependencies:** pure, deterministic, external, stateful, time-based, or asynchronous.
5. **Choose seams:** constructors, function parameters, ports/adapters, or test fixtures.
6. **Choose real dependencies vs. doubles:** select the right dummy, stub, fake, spy, or mock per goal.
7. **Design assertions:** state verification for outcomes; interaction verification for interaction contracts.
8. **Add boundary tests:** contract and integration tests for semantics doubles cannot prove.
9. **Attach traceability:** link requirements, risks, tests, boundaries, and expected behavior.
10. **Test structural change:** refactor a collaborator or swap an adapter while keeping contracts constant to verify tests remain valid.
11. **Analyze test failures:** separate regressions from brittleness; never change expectations before verifying.
12. **Maintain:** update tests when contracts change; preserve tests when only implementation changes.

## 20. Pre-Finalization Checklist

- [ ] Tests derive from explicit requirements, business rules, or contracts.
- [ ] Test boundaries represent behaviors needed by callers or integrated systems.
- [ ] Assertions focus on meaningful outputs, states, errors, or side effects.
- [ ] Tests do not rely on private methods or non-contract temporary structures.
- [ ] Every test double has a clear purpose and appropriate role.
- [ ] Fakes are kept simple and backed by contract tests when needed.
- [ ] Mocks/spies verify only interactions meaningful outside the component.
- [ ] Call counts and order are asserted only when mandated by contracts.
- [ ] Dependencies with critical semantics are covered by integration or contract tests.
- [ ] Clocks, randomness, networks, and filesystems are controlled for reproducibility.
- [ ] Errors and side effects are tested on both rejection and success paths.
- [ ] Asynchronous tests use explicit wait conditions and deadlines.
- [ ] Fixtures are readable without hiding outcome-driving data.
- [ ] Tests trace to requirements, boundaries, and expected behaviors.
- [ ] During refactors, the team has a workflow distinguishing regressions from brittle tests.
- [ ] Contract tests run against swappable adapters or implementations.
- [ ] Test suite has adequate unit, component, contract, and integration evidence per risk.

Tests are meaningful when they protect an observable, traceable commitment. Place tests at appropriate boundaries, use test doubles to control necessary dependencies, and keep assertions tied to behavior. When implementation organization changes while contracts hold, tests should continue confirming the same outcomes. When contracts change, update tests intentionally to reflect the new requirements. This design approach lets the suite support refactoring, catch regressions, and sustain confidence in quality without locking the team into a rigid code structure.
