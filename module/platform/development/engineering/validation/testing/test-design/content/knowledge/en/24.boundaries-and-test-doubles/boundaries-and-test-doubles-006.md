# Designing Test Doubles from Dependency Contracts

A software component rarely operates alone. An enrollment service might call a data repository, a payment gateway, a notification sender, the system clock, and an authorization service. When testing a component, calling real dependencies can make tests slow, hard to reproduce, expensive, or dependent on external environments. A **test double** is a substitute object used in a test to simulate a dependency at a defined boundary.

A test double is useful only when it accurately reflects what the component under test is allowed to expect from the dependency. If a mock always returns success even though the real dependency can time out, if a fake ignores a repository's uniqueness rule, or if a test verifies internal call order outside the contract, the suite can create a false sense of security.

Designing test doubles from contracts means starting from the interface and behaviors committed by the dependency: inputs, outputs, state, errors, side effects, consistency, ordering, and timing bounds. From there, choose the test double type matching the question under verification. This lesson explains how to distinguish dummies, stubs, fakes, spies, and mocks; select the right level of simulation; verify double fidelity; and avoid locking tests to implementation details.

## Learning Objectives

After this lesson, learners will be able to:

- Explain dependency boundaries and the role of test doubles.
- Distinguish dummies, stubs, fakes, spies, and mocks.
- Identify a dependency's contract before writing a double.
- Select double types based on testing goals and the behavior to observe.
- Simulate success, error, timeout, retry, and meaningful state responses.
- Design sufficiently faithful fakes without rebuilding the entire dependency.
- Use contract tests to verify doubles and real dependencies against the same contract.
- Avoid over-mocking and assertions coupled to implementation details.
- Test asynchronous, stateful, or side-effecting dependencies.
- Maintain test doubles as dependency contracts evolve.

## 1. Dependency Boundaries and Test Doubles

A dependency is a component that the code under test needs to call or rely on. Dependencies can live in the same process, the same application, or an external system.

For example, in an enrollment flow:

- `EnrollmentService` calls `EnrollmentRepository` to save records.
- `EnrollmentService` calls `PaymentGateway` to collect fees.
- `EnrollmentService` calls `CourseCatalog` to check whether the course is open and has seats.
- `EnrollmentService` calls `NotificationClient` to send notifications.
- `EnrollmentService` uses `Clock` to check deadlines.

When testing `EnrollmentService`, one or more dependencies can be substituted with test doubles. The test still executes `EnrollmentService`'s logic while controlling responses and observing boundary interactions.

### 1.1. Why Are Test Doubles Needed?

Test doubles help:

- Reproduce rare failures like timeouts, payment declines, or malformed responses.
- Avoid reliance on networks, databases, external providers, or real time.
- Control data and state to exercise a specific branch.
- Verify whether a critical side effect was requested.
- Keep tests faster and more stable.
- Test a component's behavior without spinning up the entire system.

However, test doubles do not prove the real dependency works properly. An in-memory fake repository may miss real database transactions, collation, concurrency locks, or consistency. Therefore, pair unit tests with contract tests and integration tests at key boundaries.

### 1.2. Boundaries Must Be Clearly Defined

A boundary is where a component exchanges data or control with a dependency. Common boundaries include:

- Interfaces or ports in the architecture.
- Library or SDK calls.
- HTTP clients, message publishers, or consumers.
- Repositories or data-access adapters.
- Clocks, random sources, or file systems.

Place test doubles at stable boundaries. Substituting many internal functions or private methods directly couples tests to code structure, causing failures during refactors even when external behavior stays right.

## 2. What Does a Dependency Contract Include?

Do not define a contract by function signatures alone. An interface shows method names and types, yet it does not express their full semantics.

A dependency contract should address:

| Element | Questions to answer |
|---|---|
| Interface | What are the methods, parameters, types, and return values? |
| Input semantics | Which values are valid, and which are rejected? |
| Output semantics | How are success, not found, and intermediate states represented? |
| Side effects | Does it persist data, emit events, move money, or mutate state? |
| Errors | Which exceptions, error codes, or failure results can occur? |
| Idempotency | Does repeating the same request create duplicate side effects? |
| Ordering | Do operations require sequence or depend on each other? |
| Consistency | Is written data immediately visible on subsequent reads? |
| Timing | Are there timeouts, deadlines, or response-time limits? |
| Concurrency | How are simultaneous calls handled? |
| Lifecycle | Is there open/close, acquire/release, or cleanup? |
| Versioning | What are the schemas and cross-version compatibility rules? |

Not every dependency requires every item. Identify the aspects impacting the behavior under test and system risk.

### 2.1. Functional Contracts vs. Operational Contracts

A functional contract describes the meaning of requests and responses. For example, `reserveSeat(courseId, learnerId)` creates a reservation only when the course has seats and the learner is eligible.

An operational contract describes how the dependency behaves in its environment: timeouts, retries, rate limits, event ordering, availability, security, and recovery.

A stub returning `true` may suffice for testing a service's happy path. Yet if the service must handle timeouts and retries, you need doubles capable of simulating errors and error timing per the operational contract.

### 2.2. Contracts Are Not Implementation Details

A contract should describe what callers are entitled to rely on. For example:

- Callers can rely on receiving error code `PaymentDeclined`.
- Callers can rely on the same idempotency key preventing double charges within the committed window.
- Callers can rely on saved records returning with a stable ID.

Callers should generally not rely on:

- Which specific SQL statement the database executes.
- How many times an adapter calls an internal helper.
- One private function executing before another private function.
- Internal class layout inside an SDK.

If tests assert non-contract details, refactors can break tests even though behavior stays right.

## 3. Types of Test Doubles

Naming varies across literature and frameworks. The table below uses common testing classifications.

| Type | Primary role | Example |
|---|---|---|
| Dummy | Passed in but unused | Placeholder object to satisfy constructor arguments |
| Stub | Returns preconfigured responses | Repository returning a fixed course |
| Fake | Simple implementation with limited real behavior | In-memory repository supporting save and query |
| Spy | Records calls or received payloads | Recording published events |
| Mock | Defines interaction expectations and verifies them | Verifying payment gateway receives exact amount and idempotency key |

An object may combine roles, yet you should know which behavior the test relies on. Avoid calling every test double a "mock," as that blurs the distinction between responses, state, and interaction expectations.

### 3.1. Dummy

A dummy is provided to satisfy required signatures or structures and is never used in that test.

Example:

~~~typescript
const unusedLogger = {} as Logger;
const service = new EnrollmentService(repository, unusedLogger);
~~~

The dummy needs no behavioral simulation because the test never takes a branch using the logger. If code starts invoking the logger along the tested path, the dummy may throw or fail to satisfy requirements.

Use dummies only when the dependency is truly irrelevant to the test goal. If the dependency carries important side effects, do not replace it with a silent placeholder.

### 3.2. Stub

A stub returns predefined data or errors to steer execution flow.

Example:

~~~typescript
const courseCatalog = {
  getCourse: async () => ({
    id: "course-101",
    registrationOpen: true,
    remainingSeats: 3
  })
};
~~~

Stubs fit when the question is "how does the service react if the dependency returns this data?" It does not necessarily verify exact call counts or arguments.

Stubs can be configured for:

- Success.
- Not found.
- Business rejection.
- Exceptions.
- Timeouts.
- Missing or schema-invalid data.
- Varying responses across consecutive calls.

Do not leave stubs always returning success across all tests if error paths are part of the contract under protection.

### 3.3. Fake

A fake is a simple implementation with limited real behavior. For example, a fake repository stores records in a `Map` and supports lookup by ID.

~~~typescript
class InMemoryEnrollmentRepository {
  private records = new Map<string, Enrollment>();

  async save(enrollment: Enrollment): Promise<void> {
    this.records.set(enrollment.id, enrollment);
  }

  async findById(id: string): Promise<Enrollment | undefined> {
    return this.records.get(id);
  }
}
~~~

Fakes fit when a test needs stateful interaction across multiple steps, such as saving an enrollment and reading it back. While simpler than a real database, it must preserve key contract rules.

A fake repository should not silently ignore uniqueness if the contract requires unique enrollment IDs. If a test depends on uniqueness, the fake must enforce that rule or the test must use an integration test against a real database.

### 3.4. Spy

A spy records interactions so tests can inspect them after an action runs.

Example:

~~~typescript
class RecordingEventPublisher implements EventPublisher {
  readonly events: DomainEvent[] = [];

  async publish(event: DomainEvent): Promise<void> {
    this.events.push(event);
  }
}
~~~

Tests can inspect which events were emitted, whether payloads are right, and whether emission counts match.

Spies are useful when interaction is part of the contract, such as verifying the service emits `EnrollmentConfirmed` after successful enrollment. Do not check every internal call merely because a spy can capture it.

### 3.5. Mock

A mock defines interaction expectations: which method is called, with which arguments, how many times, and sometimes in what order.

Pseudocode example:

~~~typescript
const paymentGateway = mock<PaymentGateway>();
expect(paymentGateway.charge).toHaveBeenCalledWith({
  orderId: "order-42",
  amount: 120000,
  idempotencyKey: "enroll-42"
});
~~~

Mocks fit when the dependency interaction itself is the behavior to verify, for example:

- Never calling the payment gateway when the learner is ineligible.
- Sending exact amount and currency.
- Reusing the idempotency key per contract.
- Never emitting a confirmation event if saving data fails.

Mocks can make tests brittle if expectations are too granular. Check only interactions meaningful outside the boundary, not every helper call or unguaranteed internal ordering.

## 4. Choosing a Double Type Based on the Test Question

Start from the question to answer, then pick the double. Avoid starting from the framework or whichever mock style is most familiar.

| Question | Usually appropriate double | Reason |
|---|---|---|
| If the dependency returns a closed course, how does the service react? | Stub | Need to control response |
| Do save and read-back preserve state accurately? | Fake | Need stateful behavior simulation |
| Does the service emit a confirmation event after success? | Spy | Need to observe side effects |
| Does the service call payment with the exact amount? | Mock or spy | Boundary interaction is the target to verify |
| Can an unrelated dependency be ignored in this test? | Dummy | Only need to satisfy structure |
| Does the adapter comply with the real protocol? | Real dependency in contract/integration test | Doubles cannot prove compatibility alone |

### 4.1. State Verification vs. Interaction Verification

Two common observation approaches:

- **State verification:** checks state after the action. For example, after enrolling, the repository holds a record in Confirmed status.
- **Interaction verification:** checks that an interaction occurred. For example, the service sent a payment request with the exact amount and idempotency key.

Prefer state verification when outcomes are directly observable and the contract focuses on state. Use interaction verification when side effects or dependency calls are part of the contract and cannot be observed fully via final state.

Do not verify interactions merely to prove code passed through a line. Internal calls can change during refactors without changing behavior.

### 4.2. One Test Does Not Need to Mock Every Dependency

If a test uses a fake repository and a stub course catalog, you do not automatically need to mock the logger, clock, mapper, and every helper. Each added double increases setup and can create a model far removed from the real system.

Replace a dependency only when you need to control or observe it. For simple, stable dependencies without significant side effects, use real implementations in tests.

## 5. Defining the Contract Before Creating Doubles

A systematic approach is writing a compact contract table per dependency.

Example: `PaymentGateway`:

| Element | Contract to specify |
|---|---|
| Input | order ID, amount, currency, idempotency key |
| Success | Returns payment ID and captured status |
| Decline | Returns payment-declined error with a stable code |
| Timeout | Caller does not know for sure whether provider processed it |
| Retry | Same key creates no duplicate charge within committed window |
| Amount | Positive number, supported currency |
| Side effect | May debit an external account |
| Security | Never write sensitive payment details into logs |

From this table, the test double must support at least the behaviors relevant to the service:

- Return success.
- Return decline.
- Time out after receiving the request.
- Retry with the same key.
- Return invalid response if the service must handle it.

You do not need to fake the entire payment protocol if a test only verifies how the service maps errors. Yet if the test verifies retry/idempotency, the double must simulate request-received state and key recognition; otherwise the test checks a flawed model.

### 5.1. Input Contracts

Check:

- Required and optional values.
- Bounds, units, and precision.
- Normalization or encoding.
- Null, empty, and invalid values.
- Authorization conditions and calling context.

Doubles should reject invalid inputs if the dependency contract mandates rejection. If a fake accepts everything, tests may PASS even though the service sends invalid requests.

### 5.2. Output and Error Contracts

Check:

- Types and meaning of success outcomes.
- How "not found" differs from system errors.
- Whether exceptions are thrown or returned as `Result` types.
- Whether error codes are stable.
- Whether correlation IDs or causes are preserved.
- Whether errors are retryable.

Stubs should produce the exact error types and statuses per contract. Avoid using one generic exception for every error when the service must handle them differently.

### 5.3. Side-Effect and Ordering Contracts

A dependency may cause external side effects. Determine:

- When does the side effect occur?
- Are repeated calls allowed?
- If a subsequent step fails, is compensation required?
- Is there mandatory ordering between saving data, charging, and emitting events?
- Which intermediate states can callers observe?

If ordering is not guaranteed by the contract, avoid enforcing strict ordering in mocks. When ordering carries business significance—such as emitting events only after data saves successfully—verify it with targeted state or interaction checks.

## 6. Example: Designing Doubles for EnrollmentService

Suppose the service is responsible for:

1. Validating the learner and course.
2. Confirming the course has seats.
3. Collecting payment if the course is paid.
4. Saving the enrollment.
5. Emitting a confirmation event.

A simple set of interfaces:

~~~typescript
interface CourseCatalog {
  getCourse(courseId: string): Promise<Course>;
}

interface PaymentGateway {
  charge(request: ChargeRequest): Promise<PaymentReceipt>;
}

interface EnrollmentRepository {
  save(enrollment: Enrollment): Promise<void>;
  findById(id: string): Promise<Enrollment | undefined>;
}

interface EventPublisher {
  publish(event: DomainEvent): Promise<void>;
}
~~~

### 6.1. Configuring the Doubles

You can use:

- Stub for `CourseCatalog` to return an open, closed, or full course.
- Stub for `PaymentGateway` to simulate success, decline, and timeout.
- Fake for `EnrollmentRepository` to save and read state.
- Spy for `EventPublisher` to capture events.

Each double serves a specific role. If you need to verify the service never calls payment when a course is closed, a mock or spy on the payment gateway may fit better than a single-response stub.

### 6.2. Success Test

**Preconditions**

- Learner is active and eligible.
- Course is open, has seats, and has a fee.
- `PaymentGateway` returns a successful receipt.

**Execution**

1. Call `EnrollmentService.enroll`.
2. Read the record from the fake repository.
3. Inspect events in the recording publisher.

**Outcomes to Verify**

- Enrollment is saved with contract status.
- Payment ID is linked properly.
- `EnrollmentConfirmed` event is emitted with matching enrollment ID.
- No duplicate side effects occurred.

### 6.3. Closed Course Test

Configure `CourseCatalog` to return a closed course.

Outcomes:

- Service returns business error or rejection per contract.
- Repository saves no enrollment.
- `PaymentGateway` is not called.
- No `EnrollmentConfirmed` event is emitted.

Here, not invoking payment is a meaningful constraint because payment is an external side effect. There is no need to verify call ordering across internal helpers.

### 6.4. Declined Payment Test

Configure `PaymentGateway` to decline payment with error code `PaymentDeclined`.

Outcomes:

- Service maps the error accurately per contract.
- No `Confirmed` enrollment is created.
- No `EnrollmentConfirmed` event is emitted.
- Temporary seat reservation is released if the service reserved a seat before payment.
- Error details expose no sensitive data.

Doubles must simulate failure at the exact point it happens. If payment decline occurs before the provider debits funds, do not model it like a timeout after funds are captured.

### 6.5. Timeout and Retry Test

Timeouts are tricky because the caller may not know whether the provider already processed the request.

A fake `PaymentGateway` can track state by idempotency key:

~~~typescript
class FakePaymentGateway implements PaymentGateway {
  private receipts = new Map<string, PaymentReceipt>();
  failAfterAcceptOnce = false;

  async charge(request: ChargeRequest): Promise<PaymentReceipt> {
    const existing = this.receipts.get(request.idempotencyKey);
    if (existing) return existing;

    const receipt = {
      paymentId: "payment-1",
      status: "PAID"
    };
    this.receipts.set(request.idempotencyKey, receipt);

    if (this.failAfterAcceptOnce) {
      this.failAfterAcceptOnce = false;
      throw new PaymentTimeout();
    }

    return receipt;
  }
}
~~~

This fake illustrates an idempotency contract rather than fully simulating a payment provider. The test should verify:

- On the first attempt, the provider accepts the request and the caller times out.
- The retry uses the same idempotency key.
- The provider does not create a second charge.
- The service reconciles or receives the existing receipt per contract.
- Final enrollment and payment states are consistent.

If a fake simply throws a timeout before recording the request, it fails to test the "provider processed it, but the response was lost" scenario. The injection point must match the contract being protected.

## 7. Contract Tests: Verifying Whether Doubles Are Faithful

A test double can misrepresent a dependency. To reduce risk, write shared contract tests run against both the fake and the real adapter.

Example repository contract:

- `save` persists a record by ID.
- `findById` returns the saved record.
- Saving with the same ID follows the defined overwrite or rejection policy.
- Missing record returns `undefined` or `NotFound` per interface.

A contract test suite can run against:

- `InMemoryEnrollmentRepository`.
- `SqlEnrollmentRepository` backed by a test database.

The goal is verifying both implementations obey the same observable behavior. They do not need identical internal structures.

### 7.1. Factory-Style Contract Test Example

~~~typescript
function repositoryContract(
  createRepository: () => EnrollmentRepository
) {
  describe("EnrollmentRepository contract", () => {
    it("returns a saved enrollment by id", async () => {
      const repository = createRepository();
      const enrollment = makeEnrollment({ id: "enr-1" });

      await repository.save(enrollment);

      await expect(repository.findById("enr-1"))
        .resolves.toEqual(enrollment);
    });

    it("returns undefined for a missing id", async () => {
      const repository = createRepository();

      await expect(repository.findById("missing"))
        .resolves.toBeUndefined();
    });
  });
}
~~~

Then configure factories for the fake and the real implementation in the test environment. For real databases, create schemas, transactions, or isolated databases and clean up data between tests.

### 7.2. Contract Tests Are Not Always Enough

Contract tests verify interfaces and basic behavior, yet they may omit:

- Transactions and concurrency.
- Database collation or data-type differences.
- TLS, authentication, and network configuration.
- SDK retries, rate limits, and timeouts.
- Schema compatibility across provider versions.

Those risks require integration tests or appropriate environment testing.

## 8. Consumer-Driven Contracts for APIs and External Services

When consumer and provider develop independently, their interface contract can be tested via consumer-driven contract testing.

The consumer describes the requests and responses it depends on. The provider runs verification proving its implementation satisfies those interactions.

For example, a consumer of `CourseCatalog` needs to:

- Call the endpoint to fetch a course by ID.
- Receive a boolean `registrationOpen` field.
- Receive a non-negative integer `remainingSeats` per schema.
- Receive a `NotFound` error if the course does not exist.

Contract tests catch changes such as:

- Provider renaming a field.
- Provider changing a data type.
- Provider changing an error code.
- Provider dropping a required field.
- Consumer sending a request that is no longer accepted.

Consumer-side test doubles can simulate responses per the contract, while the provider must still execute contract verification against its real implementation. Checking only consumer-written mock responses allows both sides to drift into misunderstanding the contract.

## 9. Fidelity of Test Doubles

Fidelity is the degree to which a double reflects the real dependency's behavior along dimensions that matter to the test.

A double does not need to simulate every detail. It must accurately simulate aspects that could alter the test's conclusion.

### 9.1. Dimensions of Fidelity

| Dimension | Question |
|---|---|
| Schema | Do data types and fields match the contract? |
| Semantics | Do outcomes and errors carry the right meaning? |
| State | Do consecutive operations yield valid state? |
| Idempotency | Do retries reflect idempotency rules? |
| Timing | Are timeouts, deadlines, and event ordering realistic? |
| Side effects | Are persistence, events, or charges simulated to the right extent? |
| Concurrency | Do parallel calls exhibit needed behavior? |
| Consistency | Do reads after writes obey commitments? |

### 9.2. Simple Fakes Faithful Where Needed

An in-memory fake may lack real transactions, yet it should simulate:

- Unique IDs if required by the contract.
- Lookup and filtering matching semantics used in tests.
- State after save or delete.
- `NotFound` or `Duplicate` errors if callers rely on them.

If tests need to verify transaction rollback, a simple fake may be insufficient. Use a real test database or a fake with an explicit transaction model.

### 9.3. Avoid Overly Complex Fakes

If a fake accumulates production-like branching and rules, it becomes a second implementation to maintain. When that happens:

- Move some tests to the real dependency in an isolated environment.
- Use contract tests to keep behavior aligned.
- Keep the fake limited to rules needed for control in unit tests.
- Avoid duplicating internal algorithms or queries.

## 10. Over-Mocking and Brittle Tests

Over-mocking happens when tests replace too many dependencies or assert too many interaction details. Tests can PASS even though the real system fails because every dependency returns scripted data.

### 10.1. Signs of Over-Mocking

- Tests mock almost every class in the call stack.
- Minor refactors break many tests.
- Tests assert helper call order outside the contract.
- Mocks return outcomes the real implementation could never produce.
- Tests verify only that methods were called, without checking business results.
- Fakes and stubs omit important state or failure modes.

### 10.2. How to Reduce It

- Substitute dependencies at external boundaries or stable ports.
- Use real implementations for pure logic and lightweight dependencies.
- Use fakes for stateful behavior spanning multiple operations.
- Use stubs for controlled responses.
- Use mocks for meaningful side effects or interactions.
- Check final state whenever possible.
- Keep integration tests to verify wiring and real adapters.

### 10.3. Do Not Assert Every Call Happened

For example, if a test verifies the enrollment persisted properly and the event emitted properly, it does not also need to check every internal helper call in order. Assert ordering only when required by the contract, such as never emitting events before data saves successfully.

## 11. Asynchronous Dependencies, Timeouts, and Retries

For dependencies returning Promises, Futures, or Tasks, test doubles must reflect completion timing and errors faithfully.

### 11.1. Do Not Return Fake Synchronous Outcomes Everywhere

A stub that always resolves immediately can overlook:

- Timeouts.
- Cancellation.
- Race conditions.
- Retries.
- Failures occurring after the provider received the request.
- Side effects occurring before the response arrives.

When test goals involve these behaviors, use fakes or stubs that let you control Promises, clocks, or event sequencing.

### 11.2. Controlling Time

Avoid long sleeps waiting for timeouts when a fake clock or controllable timer can be used. Tests should:

- Set explicit deadlines.
- Advance time deliberately.
- Verify timeouts trigger properly.
- Verify background tasks cancel or continue per contract.
- Verify cleanup completes.

A fake clock is faithful only if the code under test genuinely uses the injected `Clock` abstraction. If code reads system time directly, fake clocks in tests will not control it.

### 11.3. Retries Require Stateful Simulation

If a dependency may have processed a request before the caller timed out, a stub that simply throws once and succeeds next may not suffice. The fake must record accepted requests and handle idempotency keys to verify no duplicate side effects occur.

## 12. Testing Stateful and Side-Effecting Dependencies

Stateful dependencies require doubles capable of reflecting sequences of operations, not just single-call returns.

Example repository sequence:

1. Create record.
2. Read back.
3. Update status.
4. Read back again.
5. Delete or archive.

The fake must transition state per contract. If every stub call returns the exact same object regardless of prior actions, tests can miss state-management bugs.

### 12.1. Side Effects to Observe

Depending on the dependency, check:

- Records created or updated.
- Events emitted.
- Messages sent.
- Resources closed.
- Payments recorded.
- Reservations released.

Prefer observing state or evidence at boundaries. When using spies, verify exact payloads and counts per contract.

### 12.2. Avoid Checking Out-of-Scope Side Effects

A service might call an internal logger a different number of times after refactoring. If log call count is not part of the contract, do not mock the logger to assert exact call counts. Conversely, mandatory audit events may be an explicit requirement that must be verified.

## 13. When Test Doubles Cannot Replace Real Dependencies

Certain issues surface only with real dependencies:

- SQL, indexes, transactions, and locking.
- Real serialization or encoding.
- Authentication, TLS, and certificates.
- Provider rate limits.
- Networking, DNS, and proxies.
- Broker message ordering.
- Driver and connection pool behavior.
- API version differences.

In these cases, test doubles remain useful for testing caller logic, yet integration or contract tests running against real dependencies in controlled environments are still essential.

### 13.1. Test-Level Selection Matrix

| Risk to verify | Unit test with doubles | Contract test | Integration test |
|---|---|---|---|
| Mapping provider errors to domain errors | Very suitable | Can verify error codes | Optional supplement |
| Request matches schema | Stub/mock can check caller side | Very suitable | Can verify wiring |
| SQL uniqueness and transactions | Fake simulates only partially | Insufficient | Needs real database |
| Retry with same idempotency key | Stateful fake | Can check provider contract | Needs adapter/provider verification |
| TLS and authentication | Insufficient | Limited config checks | Needs real environment |
| Event emitted after successful save | Spy and fake repository | Can verify event schema | Needs broker integration if high risk |

## 14. Process for Designing Contract-Driven Test Doubles

Follow this workflow:

1. **Define the test goal.** State the component behavior to verify.
2. **Identify dependencies and boundaries.** List ports, adapters, APIs, or libraries called.
3. **Read the contract.** Note relevant inputs, outputs, errors, side effects, state, timing, and idempotency.
4. **Choose observation style.** State verification or interaction verification.
5. **Choose double type.** Dummy, stub, fake, spy, or mock matching the question.
6. **Configure needed behaviors.** Success, failure, timeout, anomalous data, or state sequences.
7. **Write contract-based assertions.** Check meaningful outcomes, state, and side effects.
8. **Evaluate fidelity.** Check whether the double omits rules that would alter test conclusions.
9. **Write contract tests where appropriate.** Run the same suite on both fake and real implementations.
10. **Add integration tests for remaining risks.** Especially for transactions, concurrency, networking, and providers.
11. **Review for over-mocking.** Remove non-contract expectations.
12. **Maintain traceability.** Link tests, doubles, and dependency contracts.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using mocks for every dependency | Tests lock onto implementation details | Pick doubles by goal and boundary |
| Stub always returns success | Error and recovery paths go untested | Configure error responses per contract |
| Fake omits critical rules | Unit tests PASS while real dependency behaves differently | Write contract tests and raise fidelity where needed |
| Mocks verify every internal call | Refactors break tests unnecessarily | Verify only contract-level interactions |
| Double returns data impossible in reality | Tests defend a fictional state | Verify response schemas and semantics |
| Using fakes to conclude real transactions work | Misses locking, rollbacks, and isolation | Run integration tests with a real database |
| Simulated timeout fires before provider processes | Misses lost-response-after-side-effect scenario | Inject failure after provider receives request |
| Not testing idempotency | Retries can cause duplicate side effects | Use idempotency-key-aware stateful fakes and test provider |
| Not resetting fake state | Tests depend on execution order | Create fresh instances or reset state between tests |
| Sharing one global mock | Parallel tests interfere with each other | Isolate doubles per test |
| Not re-checking contracts when dependencies change | Doubles go stale | Run contract tests and update with versions |

## 16. Test Double Review Checklist

- [ ] Test objective and behavior to verify are clear.
- [ ] Dependencies are substituted at sensible boundaries.
- [ ] Contracts covering inputs, outputs, errors, and side effects have been reviewed.
- [ ] Double types match the test questions.
- [ ] Stubs do not mask error paths needing verification.
- [ ] Fakes simulate sufficient relevant state and rules.
- [ ] Spies/mocks verify only contract-level interactions.
- [ ] Unstable internal details are not verified.
- [ ] Double payloads match valid schemas and domains.
- [ ] Timeouts, retries, and idempotency are simulated at accurate failure points when needed.
- [ ] Double state is isolated across tests.
- [ ] Contract tests are used when fakes and real implementations must share behavior.
- [ ] Integration tests cover risks doubles cannot prove.
- [ ] Tests assert meaningful outcomes, state, or side effects.
- [ ] Doubles are reviewed when dependency contracts change.
- [ ] Tests and doubles trace back to source requirements or contracts.

## Conclusion

Test doubles isolate components and control dependencies, yet they are trustworthy only when they accurately reflect the portion of the contract a test relies on. Dummies satisfy unused parameters; stubs control responses; fakes simulate stateful behavior; spies record interactions; mocks verify boundary expectations. Pick double types by goal, capture the contract including data, errors, side effects, timing, and idempotency, and evaluate the model's fidelity. Contract tests and integration tests supply evidence where fakes cannot stand in for real dependencies. This approach keeps tests focused on meaningful behavior and reduces coupling to implementation details.
