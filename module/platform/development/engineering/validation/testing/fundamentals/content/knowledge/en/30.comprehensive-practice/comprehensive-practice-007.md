# Comparing Testing with Real Dependencies vs. Test Doubles

A ticket booking service needs to store bookings in a database and call a payment gateway. When writing unit tests for this service, the team could use a real repository connected to PostgreSQL and a real payment sandbox. That verifies many integration behaviors, yet tests can become slow and dependent on network, shared data, and external state. Another option is replacing the repository with an in-memory fake and replacing the payment gateway with a stub or mock. Tests then become fast, isolated, and controllable, yet risk failing to reflect transactions, constraints, timeouts, or how the real API behaves.

No single choice fits every test. If every test uses real dependencies, the suite can turn slow and unstable. If every test uses substitutes, tests can pass while real integration fails. Quality comes from placing the right test type at the right boundary: using real dependencies to verify critical integration semantics, using test doubles to control scenarios and isolate logic, and verifying contracts between both sides to reduce drift.

**Comparing real dependencies with test doubles is a trade-off among fidelity, speed, isolation, and maintainability.** You must understand what a test proves, which parts are substituted, which parts remain real, and which risks remain untested.

This lesson belongs to the **Comprehensive Practice** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It distinguishes real dependencies from stubs, mocks, fakes, and in-memory implementations; explains test fidelity, speed, isolation, contract drift, and stateful behavior; presents a hybrid strategy; and guides a hands-on exercise on a booking use case.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish real dependencies from test doubles and explain what scope each can verify.
2. Differentiate stubs, mocks, fakes, and in-memory implementations by purpose and behavior.
3. Evaluate trade-offs across fidelity, speed, isolation, stability, and maintenance cost.
4. Choose real dependencies for behaviors needing integration verification such as SQL, transactions, constraints, and serialization.
5. Use stubs to control responses, mocks to verify meaningful interactions, and fakes to simulate a contract with a lightweight implementation.
6. Recognize contract drift when a fake or stub diverges from the real service.
7. Design tests for stateful behavior, retries, idempotency, transactions, and eventual consistency.
8. Apply a hybrid strategy combining test doubles at the unit level with real dependencies at the integration/contract level.
9. Design a test suite with clear scope, isolated data, and fitting evidence.
10. Complete a practice comparison testing the same use case both ways and documenting each approach's limits.

## 2. What are real dependencies and test doubles?

### 2.1. Real dependencies

A **real dependency** is the actual component the application intends to use in operation, included in a test within an appropriate test environment. Examples:

- Real PostgreSQL or MySQL, typically running in a container or dedicated test database.
- Real Redis to verify TTL, eviction, or cache semantics.
- Real message broker to verify publish, consume, acknowledgement, and redelivery.
- Real HTTP sandbox provided by a vendor.
- Real filesystem inside a temporary directory.
- Real browser controlled via WebDriver or Playwright.

“Real” here refers to the dependency's implementation and semantics, not connecting to production. A PostgreSQL container with matching schema and version is a real dependency in tests. A payment sandbox is a real vendor environment, though it still differs from production in data, limits, and throughput.

### 2.2. Test doubles

A **test double** is an object or component inserted in place of a dependency to control or observe interactions in a test. The umbrella term covers dummies, stubs, spies, mocks, and fakes; this lesson focuses on stubs, mocks, and fakes.

| Type | Primary role | Typical behavior |
|---|---|---|
| Stub | Provides preconfigured responses | Returns approved, declined, or timeout per setup |
| Mock | Records and verifies expected interactions | Verifies gateway was called once with right amount and idempotency key |
| Fake | Simple yet working implementation | In-memory repository supporting save/find and simulating basic rules |
| In-memory implementation | A fake keeping state in RAM | Data lives for the object/test lifetime without full database semantics |

Concepts can overlap. An in-memory repository is usually a fake. A fake may hold stubs inside. A mocking framework can return stubbed responses while also verifying invocations. Classify by the test's intent, not solely by library API names.

### 2.3. Dummies and spies in the broader picture

- **Dummy:** a value passed solely to satisfy a parameter list, unused by the test.
- **Spy:** a wrapper or object recording real calls so the test can inspect them afterward.

A mocking library can create mocks, stubs, or spies depending on configuration. Library method names do not always map one-to-one to conceptual definitions.

## 3. Quick comparison of options

| Criterion | Real dependency | Stub | Mock | Fake / in-memory |
|---|---|---|---|---|
| Fidelity to real system | Higher within the dependency and matching environment scope | Low to medium | Low to medium | Medium, depending on simulation depth |
| Speed | Often slower | Very fast | Very fast | Usually fast |
| Isolation | Lower if external network/resources involved | High | High | High if state is isolated |
| Error scenario control | Depends on environment or configurability | Very good | Good for interactions | Good if fake simulates them |
| Verifies integration semantics | Yes | Incomplete | Incomplete | Incomplete |
| Contract drift risk | Lower with matching version/env | High if hardcoded responses age | High if interaction expectations stray from contract | High if semantics diverge from real implementation |
| Operational cost | Can be high | Low | Low | Low to medium |
| Best suited for | Integration, persistence, protocol, controlled E2E | Unit tests needing output control | Unit tests verifying side effects/interactions | Unit or component tests needing lightweight state |

This table reflects general tendencies. A real dependency can be very fast if it is a temp file; a complex fake can be slow and hard to maintain. Measure and judge for your specific system.

## 4. Fidelity: how closely does the test match real behavior?

**Fidelity** is the degree to which test environments and dependencies reflect system behavior during integration or operation. Fidelity is not binary. A test may have high fidelity for SQL queries yet low fidelity for network latency, or high fidelity for HTTP schemas yet low fidelity for quotas and rate limits.

### 4.1. Dimensions of fidelity

When evaluating a test, examine:

- **Implementation fidelity:** does it use the real product/library or an approximation?
- **Protocol fidelity:** are serialization, HTTP status, headers, message format, and handshakes accurate?
- **State fidelity:** are transactions, constraints, isolation levels, ordering, and persistence reflected?
- **Timing fidelity:** do latency, timeouts, retries, clocks, and eventual consistency match reality?
- **Failure fidelity:** how can the real dependency fail, and how much does the double simulate?
- **Configuration fidelity:** do versions, feature flags, permissions, schemas, and configs match?

An in-memory repository can test service logic well, yet cannot prove PostgreSQL unique constraints work properly. A mock HTTP client can verify the service sends the right URL in a unit test, yet cannot prove the real provider accepts the request.

### 4.2. Higher fidelity does not always mean a better test

Tests with real dependencies catch integration bugs that doubles miss. Yet if your goal is verifying a timeout handling branch, relying on a real external service makes reproduction hard. A stub creates deterministic timeouts to verify retry logic cleanly.

Pick fidelity to match the question:

- “Does the service compute total properly when payment is approved?” can use a payment stub.
- “Does the repository enforce transactions and constraints on PostgreSQL?” needs a real database.
- “Does the client conform to the payment provider's contract?” needs contract tests and/or sandbox integration.
- “How does the app handle provider timeouts?” stubs or controlled fault injection beat waiting for a sandbox to flake randomly.

### 4.3. Do not confuse containerized tests with fakes

Containerized PostgreSQL, Redis, or message brokers still run the real product implementation. Containers are an isolation and provisioning mechanism, not a fake. Even so, containers can still differ from production in resources, configuration, topology, and load.

## 5. Speed and isolation

### 5.1. Why are test doubles usually fast?

Stubs, mocks, and fakes usually run in-process or in the same test runtime, avoiding network round trips, service startup, and durable I/O. They suit frequent execution while developers edit code.

For instance, a service unit test calling a payment stub finishes in milliseconds. An integration test calling a database container and broker needs connection pooling, I/O, and cleanup.

### 5.2. Isolation keeps tests controllable

Isolation means a test is not inadvertently affected by the state or activity of other tests or external environments.

To improve isolation:

- Give each test a fresh fake instance or dedicated data namespace.
- Avoid shared static mutable state across tests.
- Create data with run-unique IDs.
- Close connections, consumers, servers, and temporary resources.
- Control clocks, random seeds, and schedulers when they affect outcomes.
- Never hit production endpoints or shared accounts.

Real dependencies can still be isolated via dedicated databases/schemas, transaction rollbacks, per-suite containers, dedicated topics, or isolated tenants.

### 5.3. Excessive isolation can hide real problems

If every dependency is mocked, tests fail to check how components cooperate. A service may pass when a mock repository always returns valid objects, while the real SQL query uses a wrong column name or fails to commit transactions.

Isolation serves determinism and diagnostics. It must not strip all critical integration boundaries out of the overall testing strategy.

## 6. Stubs: controlling dependency responses

A stub answers a call with preconfigured data or errors. It helps when a test needs to exercise logic depending on another system's outcome.

### 6.1. Payment stub example

~~~java
interface PaymentGateway {
    PaymentResult charge(
        long amount,
        String idempotencyKey
    );
}

final class ApprovedPaymentStub implements PaymentGateway {
    @Override
    public PaymentResult charge(long amount, String idempotencyKey) {
        return new PaymentResult("PAY-101", PaymentStatus.APPROVED);
    }
}
~~~

The service can be tested with an approved response without network calls:

~~~java
@Test
void confirmsBookingWhenPaymentIsApproved() {
    PaymentGateway gateway = new ApprovedPaymentStub();
    BookingService service = new BookingService(repository, gateway);

    BookingResult result = service.confirm(pendingBooking.id());

    assertEquals(BookingStatus.CONFIRMED, result.status());
}
~~~

### 6.2. Stubs controlling failure paths

You can create stubs for responses such as:

- `APPROVED`.
- `DECLINED`.
- `TIMEOUT`.
- `PROVIDER_UNAVAILABLE`.
- `MALFORMED_RESPONSE`.

Tests can verify that the service keeps the booking in the right state, returns proper errors, and avoids creating wrong side effects.

### 6.3. Limitations of stubs

Stubs only return responses the author configured. They may fail to reflect:

- Newly changed provider schemas.
- Required headers or signatures.
- Rate limits and quotas.
- Real timeouts and `Retry-After` headers.
- Ordered or transitional responses.
- Serialization and TLS failures.

Thus, stubs are great for consumer logic, yet never replace contract or integration testing with the provider.

## 7. Mocks: verifying meaningful interactions

Mocks let you set expectations on calls the unit under test must make. After execution, the framework verifies whether interactions occurred with the expected arguments, counts, or ordering.

### 7.1. Example verifying payment is called accurately

The snippet assumes repository and booking fixtures are prepared in the test class setup. Mockito static imports are shown in the example to highlight APIs for creating mocks, stubbing responses, and verifying calls.

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

@Test
void sendsCorrectAmountAndIdempotencyKey() {
    PaymentGateway gateway = mock(PaymentGateway.class);
    when(gateway.charge(750_000, "booking-BKG-101"))
        .thenReturn(new PaymentResult("PAY-101", PaymentStatus.APPROVED));

    BookingService service = new BookingService(repository, gateway);
    service.confirm("BKG-101");

    verify(gateway).charge(750_000, "booking-BKG-101");
}
~~~

This example uses Mockito syntax. `when(...).thenReturn(...)` configures the response; `verify(...)` verifies the invocation. Tests should verify interactions when those interactions are part of the contract or key side effects.

### 7.2. When is interaction verification valuable?

- An email or event must be sent exactly once.
- A payment gateway must receive the exact amount and idempotency key.
- When authorization fails, the service must not invoke the repository to update data.
- A cancellation command must emit a command to another system per contract.

### 7.3. Over-mocking and implementation coupling

If tests verify every internal call, refactoring code structure can break tests even when external behavior stays identical. Excessive mocking turns tests into mirrors of implementation.

Prioritize verifying meaningful interactions at boundaries, side effects, or business rules. Avoid verifying private helpers, getters, or non-contract internal details.

## 8. Fakes and in-memory implementations

A fake is a working implementation simpler than the real dependency. It helps when multiple tests manipulate state without wanting to spin up the real system.

### 8.1. In-memory repository example

~~~java
interface BookingRepository {
    void save(Booking booking);
    Optional<Booking> findById(String id);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final Map<String, Booking> records = new HashMap<>();

    @Override
    public void save(Booking booking) {
        records.put(booking.id(), booking);
    }

    @Override
    public Optional<Booking> findById(String id) {
        return Optional.ofNullable(records.get(id));
    }
}
~~~

This fake lets service tests read/write bookings through the same interface. It is fast and needs no database. Yet it does not simulate unique constraints, isolation levels, transaction rollbacks, collation, SQL null semantics, locking, or persistence across restarts.

### 8.2. Fakes can have real behavior

A fake does not merely return one static response. It can hold state and enforce simple rules:

- RAM repository storing entities.
- Fake clock allowing time advancement.
- Fake message bus recording published messages.
- Fake file store saving files in a temporary directory or memory.

Fakes help when tests interact repeatedly with state. Yet the more semantics a fake simulates, the more testing and maintenance the fake itself demands.

### 8.3. In-memory is not always equivalent to a database

For instance, an in-memory map may overwrite records on duplicate IDs, while a real database rejects the insert via a unique constraint. Tests using the fake pass while production hits duplicate-key errors.

Common differences:

| Real database | Simple in-memory fake |
|---|---|
| Unique/foreign key constraints | May not be checked |
| Transactions and rollbacks | Usually unsimulated |
| Isolation/concurrency | Usually simplified or absent |
| SQL dialect, null, collation | Not reflected |
| Indexes and query plans | Not reflected |
| Persistence after restart | Data usually lost |
| Locking/deadlocks | Not reflected |

Therefore, fake repositories fit service logic testing; database integration tests are still needed to verify the real repository.

## 9. When should real dependencies be used?

Use real dependencies when the testing question directly involves that dependency's semantics or integration.

### 9.1. Database and persistence

Use a real database when verifying:

- SQL queries, mappings, and migrations.
- Constraints, indexes, and foreign keys.
- Transaction commits/rollbacks.
- Locking and concurrency.
- Isolation levels.
- Dialect or extension behaviors.
- Risky query performance.

### 9.2. Protocol and serialization

Use real servers/clients or sandboxes when verifying:

- HTTP methods, paths, headers, and statuses.
- Serialization/deserialization.
- TLS, authentication, or signatures.
- Content types, encodings, and schemas.
- Provider compatibility.

### 9.3. Stateful infrastructure

Use real Redis, brokers, or object stores when verifying:

- TTL and expiration.
- Redelivery, acknowledgement, and ordering.
- Persistence, durability, and retries.
- Atomic operations.
- Concurrency or locking.

### 9.4. Choose reproducible real environments

Prefer environments that provision automatically and stay isolated:

- Version-pinned containers.
- Dedicated test databases or schemas.
- Dedicated sandbox credentials and accounts.
- Per-test-run topics/queues.
- Dedicated buckets or prefixes.
- Temporary directories with clear cleanup.

You do not need production connections for high-fidelity integration tests. The goal is running the true implementation inside a controlled environment.

## 10. Contract drift: when doubles diverge from real dependencies

**Contract drift** happens when how a test double models a dependency no longer matches the real dependency's contract or behavior. Drift occurs when APIs change schemas, business rules shift, versions upgrade, or fakes missed true semantics from the start.

### 10.1. Example: payment response changes

Initially the provider returned:

~~~json
{
  "status": "APPROVED",
  "transactionId": "PAY-101"
}
~~~

After an API upgrade, the provider returns:

~~~json
{
  "outcome": {
    "code": "ACCEPTED"
  },
  "payment": {
    "reference": "PAY-101"
  }
}
~~~

Internal stubs still return the old structure. Service unit tests pass because both test code and stub rely on the stale contract, while the real HTTP adapter fails to parse the new response.

### 10.2. Common causes

- Fake written once and never updated with the contract.
- Stubs hardcoding stale responses.
- Doubles reimplementing business rules instead of sharing implementations.
- Provider changing schemas or semantics without notifying consumers.
- In-memory repository omitting constraints or transactions.
- Tests checking only mock interactions with no boundary integration tests.
- Dependency versions in CI differing from deployment environments.

### 10.3. Ways to reduce contract drift

1. Define clear interfaces/contracts at boundaries.
2. Use contract tests to verify providers and consumers agree on requests/responses.
3. Run periodic integration tests against real dependencies or sandboxes.
4. Share schemas, serializers, or contract artifacts where appropriate.
5. Version test fixtures and sample responses.
6. Review API changes, migrations, and dependency upgrades.
7. Run the same contract test suite against both fakes and real implementations if both claim to satisfy one interface.
8. Treat test doubles like production code: review, refactor, and update when contracts change.

### 10.4. Contract tests and shared test suites

Contract tests verify whether one side respects an integration agreement. For example, if a consumer expects `payment.reference`, the provider verifies its responses supply that field per agreed schema and semantics.

A practical pattern is writing a shared test suite for a repository or adapter interface and running it across multiple implementations:

- In-memory fake.
- Real PostgreSQL repository.
- Other adapters sharing the same contract.

Shared test suites catch basic behavioral differences. However, they do not replace tests dedicated to transactions, concurrency, SQL dialects, or protocols exclusive to the real implementation.

## 11. Stateful behavior: state across multiple calls

Many dependencies do not merely return independent responses. They maintain state across calls. Simple doubles often omit these critical semantics.

### 11.1. Stateful examples

- Booking transitions from `PENDING` to `CONFIRMED` to `CANCELLED`.
- Payment transitions from `CREATED` to `APPROVED` or `DECLINED`.
- Redis keys have TTLs and expire automatically.
- Message brokers track offsets, acknowledgements, and redelivery.
- Database transactions commit or roll back.
- Providers store idempotency keys and remember prior request outcomes.
- File stores track versions or metadata across operations.

### 11.2. Test multiple steps, not just a single response

Idempotency example:

1. Send charge request with key `K`.
2. Provider returns `APPROVED` and creates transaction `T`.
3. Resend the exact same request with key `K`.
4. Provider must return the corresponding result or contracted response.
5. No second transaction may be created.

A stub returning `APPROVED` on every call lets service tests pass without verifying idempotency semantics. You can build a stateful fake to verify client logic in unit/component tests, then use provider sandboxes or integration tests to verify real behavior.

### 11.3. Stateful fake example for idempotency

~~~java
final class FakePaymentGateway implements PaymentGateway {
    private final Map<String, PaymentResult> resultsByKey = new HashMap<>();
    private int transactionCount;

    @Override
    public PaymentResult charge(long amount, String idempotencyKey) {
        PaymentResult previous = resultsByKey.get(idempotencyKey);
        if (previous != null) {
            return previous;
        }

        transactionCount++;
        PaymentResult result = new PaymentResult(
            "PAY-" + transactionCount,
            PaymentStatus.APPROVED
        );
        resultsByKey.put(idempotencyKey, result);
        return result;
    }

    int transactionCount() {
        return transactionCount;
    }
}
~~~

Tests can verify client/service behavior against a stateful gateway:

~~~java
@Test
void repeatedChargeWithSameKeyDoesNotCreateSecondFakeTransaction() {
    FakePaymentGateway gateway = new FakePaymentGateway();

    PaymentResult first = gateway.charge(750_000, "booking-BKG-101");
    PaymentResult second = gateway.charge(750_000, "booking-BKG-101");

    assertEquals(first.transactionId(), second.transactionId());
    assertEquals(1, gateway.transactionCount());
}
~~~

This test proves our fake preserves idempotency as programmed. It does not yet prove the real provider shares those semantics. Contract/integration tests with the provider or sandbox are needed to verify the external contract.

This illustrative fake only caches outcomes by key and returns the prior result on repeats. It does not check reusing the same key with a different payload amount; the real provider might reject that per contract. If that is a consumer risk, add dedicated tests for key reuse with mismatched payloads.

### 11.4. Transactions and rollbacks

An in-memory map typically updates objects immediately on `save`. If a subsequent step fails, the map does not roll back like a database transaction. To verify rollbacks, test against a real database or a fake deliberately engineered and verified to simulate transactions.

Never assume sharing an interface implies two implementations share semantics. Interfaces define method signatures, not isolation, atomicity, durability, or consistency guarantees.

### 11.5. Eventual consistency and timing

A fake may update state synchronously, while the real system updates read models asynchronously after event processing. Tests should distinguish:

- Synchronous in-request behavior.
- Event emission.
- Consumer receipt and processing.
- Read model convergence within time limits.

Use controllable clocks, conditional polling, and clear timeouts. Fixed sleeps do not prove state converged and make tests slow or flaky.

## 12. Choosing test doubles by goal

| Question to answer | Suitable choice | Reason |
|---|---|---|
| How does the service handle declined payments? | Stub | Deterministically controls decline response |
| Does the service emit the event once? | Mock or spy | Verifies boundary side effect |
| How does service logic save and read bookings? | Fake repository | Fast test with lightweight state |
| Are SQL queries and unique constraints right? | Real database | Requires real database semantics |
| Does the consumer send valid request schemas? | Mock HTTP client in unit tests; contract test at boundary | Checks outbound logic and contract |
| Does the real provider accept the request? | Real sandbox/integration | Verifies protocol and compatibility |
| Does retry on provider timeout work? | Stub/fault injection; add integration if needed | Controllable, repeatable timeouts |
| Do broker redelivery and ack work? | Real broker | Requires broker semantics |
| How does the state machine handle repeated calls? | Stateful fake for logic; real dependency for external semantics | Separates logic from integration |

### 12.1. A practical decision rule

Ask:

1. Does the test need to prove component logic or dependency semantics?
2. Does the dependency have critical behaviors that test doubles cannot reliably mimic?
3. Do we need to trigger rare errors or hard-to-reproduce scenarios?
4. If a test double drifts from the contract, which test catches it?
5. Are setup and maintenance costs for the real dependency acceptable?

If questions center on component logic, test doubles usually fit. If questions center on transactions, protocols, constraints, persistence, or dependency statefulness, verify the real implementation.

## 13. Hybrid strategy: combining test doubles and real dependencies

A **hybrid testing strategy** allocates test types by boundary and risk. It does not mean every single test combines mocks with all real dependencies. Usually it means a test portfolio of layered suites, each contributing distinct evidence.

### 13.1. A pragmatic pyramid

~~~text
             End-to-end / sandbox
          A few critical flows, fewer tests
          ------------------------------
             Integration / contract
       Real database, broker, HTTP boundaries
       ------------------------------------
                  Component
        Some fakes and some real dependencies
        --------------------------------------
                     Unit
          Stubs, mocks, fakes; runs very fast
~~~

The pyramid is an allocation guide, not a rigid quota. Systems whose risk lies in databases or protocols may need more integration tests. What matters is having sufficient evidence at critical boundaries.

### 13.2. Example strategy for a booking service

| Test layer | Dependencies | Goal |
|---|---|---|
| BookingService unit | Fake repository, payment stub | State transitions and approved/declined/timeout handling |
| Policy unit | No external I/O | Pricing, permission, and validation rules |
| Repository integration | PostgreSQL container | SQL, mappings, constraints, and transactions |
| Payment adapter contract | Contract fixtures/provider verification | Request/response schemas and semantics |
| Broker integration | Broker container | Publish, consume, ack, and redelivery |
| Sandbox end-to-end | Real test services | Full booking, payment, and confirmation flow |

### 13.3. Keep boundaries clear within each test

One unit test can use a fake repository and payment stub to test service logic. Another integration test uses a real PostgreSQL repository while still stubbing payment to isolate external vendors. A third contract test verifies the payment adapter against the vendor sandbox.

You do not need every real dependency in every integration test. Double out dependencies outside the test's focus while keeping the target dependency real.

### 13.4. Choose by risk, not just architectural layer

If a high-consequence bug lies in idempotency between service and provider, test that boundary even if it spans layers. If a risk sits in a pure fee calculation branch, strong unit tests with independent oracles and boundary inputs may suffice.

### 13.5. Run fast checks first, integrations on a fitting cadence

A pipeline can:

- Run unit tests with doubles on every small change.
- Run containerized integration tests on pull requests or main builds.
- Run sandbox/end-to-end tests on schedule, pre-release, or when adapters change.
- Keep smoke tests for critical flows post-deployment.

Cadence should balance feedback speed, sandbox costs, churn rate, and risk. Never defer critical checks until after release merely because a suite takes time.

## 14. Managing shared contracts between fakes and real implementations

When multiple implementations share an interface, you need a way to verify shared behavior.

### 14.1. Shared contract tests

For example, a repository contract may require:

- Saving then finding returns the matching booking.
- Duplicate IDs follow defined rules.
- Non-existent bookings return empty.
- Status updates preserve invariant fields.

A contract test suite can run against both fakes and database implementations:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

abstract class BookingRepositoryContract {
    protected abstract BookingRepository repository();

    @Test
    void savesAndFindsBooking() {
        BookingRepository repository = repository();
        Booking booking = aPendingBooking("BKG-101");

        repository.save(booking);

        assertEquals(
            booking,
            repository.findById("BKG-101").orElseThrow()
        );
    }
}
~~~

Fake tests can inherit the contract:

~~~java
class InMemoryBookingRepositoryTest extends BookingRepositoryContract {
    @Override
    protected BookingRepository repository() {
        return new InMemoryBookingRepository();
    }
}
~~~

Database tests can also inherit the contract while providing a clean database/schema before each test or using proper transactions/cleanup. Ensure test isolation and resource lifecycle management.

### 14.2. Shared contracts do not replace implementation-specific tests

A shared repository contract cannot test:

- SQL query plans.
- Locking and deadlocks.
- Transaction isolation.
- Migrations from old schemas.
- Concurrency between two transactions.

Those checks belong in the real implementation's integration suite.

### 14.3. Contracts for external services

For HTTP providers, store versioned schemas and request/response samples. Consumer tests verify the adapter builds contracted requests. Provider verification or sandbox tests verify the provider returns compatible responses.

Fixtures must be updated via review when contracts change. Never overwrite fixtures automatically with new responses without confirming the change is valid.

## 15. Practice exercise: same use case with fake vs. real dependency

### 15.1. Context

A booking confirmation service needs to:

1. Read a `PENDING` booking.
2. Call the payment gateway with amount and idempotency key.
3. If payment is `APPROVED`, save booking as `CONFIRMED`.
4. If payment is `DECLINED`, keep booking `PENDING` and return a rejection outcome.
5. Create no second transaction when the request is retried with the same idempotency key.

Repository is supplied via `BookingRepository`. Payment is supplied via `PaymentGateway`.

### 15.2. Part A – Unit tests with test doubles

Create:

- Stateful in-memory fake repository.
- Payment stub returning `APPROVED` or `DECLINED` per setup.
- Event publisher mock or spy if verifying single event emission.

Write tests for:

- Approved payment transitions booking to `CONFIRMED`.
- Declined payment leaves booking unconfirmed.
- Payment timeout does not confirm booking.
- Gateway receives exact amount and idempotency key.
- `BookingConfirmed` event is emitted only on successful confirmation.
- Repeated requests create no duplicate service-level side effects within the service's responsibility.

Label which tests check state vs. interactions. Avoid verifying every getter or internal helper call.

### 15.3. Part B – Integration tests with real PostgreSQL

Provision a PostgreSQL test instance via container or dedicated test env. Pin version and schema to project specs. Create clean databases/schemas or dedicated namespaces per test run.

Run the shared repository contract tests against the PostgreSQL implementation. Add specific tests:

- Save and read booking with accurate field mappings.
- Unique constraint prevents duplicate business keys if contracted.
- Transaction rolls back when a related update fails.
- Two concurrent transactions reserving the same seat do not both succeed.
- Migrations create required constraints and indexes.

You may keep payment stubbed in these tests to focus on database semantics. Write separate boundary tests when verifying the payment adapter.

### 15.4. Part C – Comparing outcomes

Complete this table using observed evidence from actual runs:

| Question | Fake/in-memory | Real PostgreSQL |
|---|---|---|
| Startup and run duration | Record measured time | Record measured time |
| Basic contract save/find | Pass/Fail | Pass/Fail |
| Unique constraint | Simulated? | Actual observed result |
| Transaction rollback | Simulated? | Actual observed result |
| Concurrency/locking | Simulation scope | Actual observed result |
| Cleanup mechanism | Reset object | Drop schema/rollback/container |
| Hard-to-reproduce failures | How configurable? | How reproducible? |

Do not fill in predictions. Record actual observations and environment conditions.

### 15.5. Part D – Detecting contract drift

Try altering one rule in the fake—for instance, letting the fake overwrite records on duplicate IDs while PostgreSQL rejects via a unique constraint. Run the shared contract suite against both implementations.

Answer:

1. Which test caught the discrepancy?
2. Does the contract explicitly specify duplicate-ID behavior?
3. Should the fake be fixed or the contract clarified?
4. Which specific integration tests are still needed?
5. Do any other doubles simulate the same divergent rule?

Restore the implementation after experimenting and record your findings.

### 15.6. Part E – Designing a hybrid suite

Propose a test portfolio:

| Suite | Dependencies | When to run? | Evidence |
|---|---|---|---|
| BookingService unit | Fake repository, payment stub/mock | Every commit/PR | State transitions, error paths, interactions |
| Repository integration | Real PostgreSQL | PR or main build | SQL, constraints, transactions, concurrency |
| Payment contract | Contract fixtures/provider verification | When adapter/contract changes | Request/response compatibility |
| Payment sandbox | Real vendor sandbox | Pre-release or scheduled | Protocol and provider behavior |
| End-to-end booking | Real test services | Smoke/release | Integrated business journey |

Adjust execution cadence to system cost, feedback time, and risk level.

### 15.7. Completion criteria

- At least one test uses a stub and one verifies a meaningful interaction.
- A stateful fake exists with multi-call tests.
- Integration tests run against real PostgreSQL.
- Evidence demonstrates constraints or transactions that fakes cannot prove.
- Shared contract tests run against both fake and real repository.
- Execution times and limits of each approach are recorded.
- A hybrid strategy maps each suite to risks and run cadence.

## 16. Common mistakes

1. **Treating fakes as proof of real databases:** fakes cannot prove SQL, constraints, transactions, or locking. Add real database integration tests.
2. **Mocking every dependency:** tests couple tightly to implementation and miss integration bugs. Keep tests at meaningful boundaries.
3. **Using sandboxes for every unit test:** slow, prone to quota/network issues, and hard to trigger rare faults. Use stubs for logic, sandboxes for fitting contracts/integrations.
4. **Assuming interfaces guarantee identical semantics:** interfaces usually declare signatures, not full transaction, consistency, or ordering guarantees. Write contract and implementation-specific tests.
5. **Stale stub responses:** contract drift produces false-positive tests. Version fixtures and verify against providers.
6. **Over-verifying internal calls:** tests break on refactoring without behavior change. Verify only meaningful boundary interactions.
7. **Unreset fake state:** order-dependent or parallel test failures. Use isolated instances/namespaces and clean up.
8. **Overly complex fakes:** fakes turn into unreliable second databases or brokers. Keep fakes simple and use real dependencies for complex semantics.
9. **Running integration tests only manually:** integration regressions easily slip back. Automate valuable integration tests with controlled environments.
10. **Not documenting what was substituted:** readers assume real providers/databases were verified. Document real dependencies, doubles, and limits right in tests/reports.
11. **Blaming product defects for every real-dependency failure:** environments, data, quotas, and sandboxes can also fail. Gather evidence and classify accurately.
12. **Reusing production data or credentials:** risks data leaks and unintended side effects. Use dedicated test fixtures, accounts, and secrets.

## 17. Checklist for choosing and reviewing test dependencies

- [ ] Test objective and risks to verify are explicitly stated.
- [ ] Real vs. substituted dependencies are documented.
- [ ] Stubs control only necessary responses.
- [ ] Mocks verify only contracted interactions or key side effects.
- [ ] Fakes stay small with clear state and cleanup.
- [ ] In-memory implementations are not treated as equivalent to databases without proof.
- [ ] Fidelity is evaluated across implementation, protocol, state, timing, failure, and configuration.
- [ ] Doubles have contract or integration tests catching drift.
- [ ] Stateful behaviors like retries, idempotency, transactions, and eventual consistency are tested at the right layer.
- [ ] Real dependencies run in isolated environments with recorded versions/configs.
- [ ] Tests avoid production credentials or unauthorized data.
- [ ] Parallel tests share no unintended mutable state.
- [ ] Integration tests verify semantics fakes cannot prove.
- [ ] Hybrid suite cadences match risk and cost.
- [ ] Evidence distinguishes observations, expected/actual, and environment limits.

## 18. Key Takeaways

**Real dependencies and test doubles produce different kinds of evidence.** Real databases, brokers, or services verify integration semantics like protocols, transactions, constraints, persistence, and concurrency. Stubs control responses; mocks verify meaningful interactions; fakes or in-memory implementations offer fast, lightweight stateful behavior for testing logic quickly.

No test double automatically equals a real dependency. Fidelity must be evaluated across dimensions; speed and isolation must balance against contract drift risk. Especially for stateful behavior, test sequences of calls, retries, idempotency, rollbacks, and eventual consistency rather than single responses.

An effective strategy is typically hybrid: unit tests use doubles for fast feedback and logic checks; integration/contract tests use real dependencies at critical boundaries; sandbox or end-to-end tests verify high-risk integrated journeys. Document what was substituted, run shared contract suites where implementations share interfaces, and let actual evidence guide where to test next.
