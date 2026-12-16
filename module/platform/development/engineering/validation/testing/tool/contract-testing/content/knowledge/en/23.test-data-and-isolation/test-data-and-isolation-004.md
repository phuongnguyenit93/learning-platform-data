# Controlling Time, Identifiers, and Random Sources

Contract tests are often thought of as checking whether a request, response, or message matches an agreement. Yet results can **alternate between passing and failing even when contracts and code have not changed** if tests depend on the system clock, randomly generated IDs, or data shared across runs. A response containing a different timestamp on every run, a fresh UUID that prevents the provider state from locating the right record, or two parallel tests modifying the same order can all destroy reproducibility.

In Java/Spring, treat **time, identifiers, and randomness as application dependencies**. Expose them through configurable points, control them in fixtures, and isolate data per scenario. Then Pact provider verification and Spring Cloud Contract generated tests can run repeatedly under identical conditions, both on developer machines and in CI.

This lesson belongs to the **Test Data and Isolation** chapter of the practical contract testing module in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract. The focus is on using replaceable `Clock`, ID generators, and random sources; handling timezones and precision; building independent provider states; avoiding shared mutable state; and verifying contracts with stable data that remains representative of real behavior.

## 1. Why Do Time and Randomness Make Contract Tests Unstable?

Suppose an endpoint returns order information:

```json
{
  "orderId": "O-700",
  "status": "CREATED",
  "createdAt": "2026-12-12T10:15:30.123456Z",
  "expiresAt": "2026-12-12T10:30:30.123456Z"
}
```

If the implementation calls `Instant.now()` directly in multiple places, timestamps can vary between runs. If IDs are generated via `UUID.randomUUID()`, test fixtures may not know which ID to pass to the endpoint. If tests use an unseeded `new Random()`, generated values can differ on each execution.

Common sources of instability:

| Source | Example | Possible Failures |
|---|---|---|
| **System clock** | `Instant.now()`, `LocalDate.now()` | Timestamps shift by execution time; tests near midnight/month boundaries flake |
| **Default timezone** | `ZoneId.systemDefault()` | CI and local machines produce different dates/times |
| **Time precision** | Database stores milliseconds while Java keeps nanoseconds | Expected and actual differ in fractional seconds |
| **ID generator** | Random UUID, database sequence | Provider state does not know the ID; data hard to trace |
| **Random number** | Unseeded `new Random()` | Test values shift, making failures hard to reproduce |
| **Collection ordering** | `HashMap` or queries without `ORDER BY` | Response arrays change order across runs |
| **Shared fixtures** | Multiple tests mutate the same row | Parallel tests interfere with one another |

An overly broad contract matcher can hide instability, but that does not fix the root cause. The goal is **controllable inputs, isolated data, and stable outputs matching the exact contract requirements under verification**.

## 2. Distinguishing Fixed Test Values from Dynamic Production Behavior

A reproducible test does not mean production must always return the same timestamp or ID. It means **tests control the conditions under which values are produced**.

| Component | Production | Contract Test |
|---|---|---|
| Current time | Real host/application clock, usually normalized to UTC | Fixed clock or controllable clock |
| Order ID | Production UUID/sequence/ID service per policy | Deterministic fixture ID or repeatable fake generator |
| Business randomness | Purpose-appropriate random source | Fixed seed or fake source per scenario |
| Timezone | Explicit convention, typically UTC for timestamps | Explicit zone, separately tested |
| Database data | Production data | Test-dedicated database/schema/container |
| Ordering | Per contract or published semantics | Explicit sorting if ordering is part of the contract |

**Do not hard-code timestamps and UUIDs in production implementations just to make tests pass.** Pass dependencies via constructors or Spring beans so production uses real implementations while tests use deterministic ones.

## 3. Injecting Clock Instead of Calling Instant.now() Directly

Java provides `java.time.Clock` to decouple the concept of "current time" from business logic. Instead of:

```java
public class OrderService {
    public Order create(CreateOrder command) {
        Instant createdAt = Instant.now();
        Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
        // persist order
        return new Order(command.orderId(), createdAt, expiresAt);
    }
}
```

accept `Clock` through the constructor:

```java
public class OrderService {
    private final Clock clock;

    public OrderService(Clock clock) {
        this.clock = clock;
    }

    public Order create(CreateOrder command) {
        Instant createdAt = Instant.now(clock);
        Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
        return new Order(command.orderId(), createdAt, expiresAt);
    }
}
```

In production, Spring can provide a UTC clock:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

In tests, substitute `Clock.fixed`:

```java
@TestConfiguration
class FixedTimeTestConfiguration {
    static final Instant NOW =
        Instant.parse("2026-12-12T10:15:30Z");

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(NOW, ZoneOffset.UTC);
    }
}
```

When calling `Instant.now(clock)`, every service sharing the bean observes the same instant. Contract tests can accurately predict `createdAt` and `expiresAt`, independent of when the test executes.

**Spring note:** ensure only one matching `Clock` bean is eligible for injection, or explicitly mark the test bean as overriding the production bean. Avoid having two beans of the same type cause ambiguous injection. Test configuration must be applied to the generated provider test's actual context; do not instantiate a local Clock in a unit test and assume the entire Spring application uses it.

## 4. Fixed Clocks, Offset Clocks, and Timezone-Aware Clocks

`Clock.fixed` fits scenarios requiring immutable time. Other scenarios test elapsed time, such as an order expiring after 15 minutes. For those, use `Clock.offset` or a test-managed mutable clock.

Example of offsetting a clock:

```java
Clock base = Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
);

Clock fifteenMinutesLater =
    Clock.offset(base, Duration.ofMinutes(15));

Instant before = Instant.now(base);
Instant after = Instant.now(fifteenMinutesLater);
```

`Clock.offset` creates another clock shifted relative to the base clock; it does not advance the base clock itself. If time must advance/rewind repeatedly within one test, define a thread-safe `MutableClock` or create new clocks per milestone.

Simple mutable clock example for single-threaded tests:

```java
final class MutableClock extends Clock {
    private Instant current;
    private final ZoneId zone;

    MutableClock(Instant initial, ZoneId zone) {
        this.current = initial;
        this.zone = zone;
    }

    void advance(Duration duration) {
        current = current.plus(duration);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current;
    }
}
```

This is a minimal implementation for sequential tests; if a single instance is accessed from multiple threads, reads/writes to `current` require synchronization or `AtomicReference`. Better yet, give each scenario its own clock instead of sharing a mutable clock across parallel tests.

### Testing Local Dates and Timezones

`Instant` represents a point on the UTC timeline. `LocalDateTime` has no timezone/offset; `LocalDate` is a calendar date. When business logic depends on a store's or customer's timezone, pass `ZoneId` explicitly:

```java
LocalDate businessDate =
    LocalDate.now(clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh")));
```

Do not rely on `ZoneId.systemDefault()` in contract-critical logic. A developer's machine in Vietnam and a CI runner in UTC can compute different `LocalDate` values around midnight.

### Daylight Saving Time and Calendar Boundaries

If a service spans multiple timezones, do not add a fixed number of hours to represent "tomorrow" or "9 AM next day." A calendar day in a DST region can be 23 or 25 hours long. For business schedules, use `ZonedDateTime`/`LocalDate` with the business domain's `ZoneId`; for event instants, use `Instant`.

Tests should cover midnight transitions, month/year boundaries, leap years, and DST transitions where supported. Pin these timestamps explicitly rather than waiting for tests to happen to run on a boundary date.

## 5. Controlling Timestamp Precision and Serialization

Java's `Instant` has nanosecond precision; databases or external systems may store only microseconds or milliseconds. If a contract demands nanosecond precision while the database truncates sub-millisecond digits, generated provider tests may fail even though business behavior is right.

Example:

```text
Expected: 2026-12-12T10:15:30.123456789Z
Stored:   2026-12-12T10:15:30.123Z
Actual:   2026-12-12T10:15:30.123Z
```

Adopt a clear convention:

- If the API guarantees millisecond precision, normalize before persisting or serializing.
- If only a valid timestamp is needed, use an appropriate format/datetime matcher instead of exact equality.
- If exact business timestamps must be checked, compare after applying the same rounding/truncation rule.
- Always use ISO-8601 with explicit offset/UTC for instants; never drop the timezone and assume all consumers share the same zone.

A millisecond normalization helper:

```java
static Instant toMillis(Instant instant) {
    return instant.truncatedTo(ChronoUnit.MILLIS);
}
```

Do not truncate precision merely to pass a test if the API genuinely guarantees higher precision. Rounding rules are part of the agreement when consumers rely on them.

### Timestamp Matchers in Contracts

If the consumer only needs an ISO-8601 formatted timestamp field, the contract can use a string/regex or datetime matcher appropriate for the toolchain. If the consumer requires a specific business instant, the contract can use an exact example while the provider state fixes time. Avoid overly loose matchers such as "any string" when the consumer depends on an explicit offset or precision.

Pact provider verification compares provider responses against published matching rules; it does not synchronize consumer and provider clocks. Spring Cloud Contract also needs suitable examples/matchers and clock-controlling test fixtures so responses remain reproducible.

## 6. Stable Identifiers: Avoid Depending on Random UUIDs

An order lookup endpoint often takes an ID in the path:

```http
GET /orders/9f63b6a2-2c67-4a1d-9b84-a9d7c0e1a001
```

If the provider state generates a fresh UUID on every run while the Pact interaction still requests a fixed ID, the test can return 404. If the test grabs the newly generated UUID and dynamically mutates the Pact request in an unsupported way, the contract becomes hard to read and reproduce.

Three common strategies:

1. **Fixed fixture IDs:** simple and readable, suited when each test has its own database/schema.
2. **Scenario/run-namespaced IDs:** reduces collisions when multiple tests share infrastructure; the namespace is passed explicitly without uncontrolled randomness.
3. **Injected ID generator:** production uses real UUIDs/sequences while tests use a deterministic or fake generator.

Example separating the generator:

```java
public interface OrderIdGenerator {
    UUID nextId();
}

@Component
class UuidOrderIdGenerator implements OrderIdGenerator {
    @Override
    public UUID nextId() {
        return UUID.randomUUID();
    }
}

@Service
class OrderCreationService {
    private final OrderIdGenerator idGenerator;
    private final Clock clock;

    OrderCreationService(OrderIdGenerator idGenerator, Clock clock) {
        this.idGenerator = idGenerator;
        this.clock = clock;
    }

    Order create() {
        return new Order(idGenerator.nextId(), Instant.now(clock));
    }
}
```

In tests, a fixed generator can be used:

```java
class FixedOrderIdGenerator implements OrderIdGenerator {
    private final UUID id;

    FixedOrderIdGenerator(UUID id) {
        this.id = id;
    }

    @Override
    public UUID nextId() {
        return id;
    }
}
```

Do not reuse the same fixed ID in a shared database across parallel tests. If fixture IDs are fixed, ensure each test has a separate database/schema/container or safe pre/post-scenario cleanup.

### Deterministic IDs from Scenario Names

In some tests, deterministic IDs can be derived from a namespace and scenario name:

```java
UUID id = UUID.nameUUIDFromBytes(
    "contract-test:order-created:scenario-01"
        .getBytes(StandardCharsets.UTF_8)
);
```

Because this ID depends on the input name, the same scenario yields the same ID. If multiple workers or test runs share a database, append a CI-provided run/worker namespace to prevent cross-run collisions. Choose an explicit character encoding and never use sensitive data as the namespace.

## 7. When to Use Fixed IDs, Random UUIDs, or Sequences?

| ID Source | Strengths | Risks | Usage in Contract Tests |
|---|---|---|---|
| Fixed fixture ID | Readable, easy to correlate request/response | Collisions when tests share a DB | Use test-isolated databases/schemas |
| Production random UUID | Very low collision probability, no central sequence needed | Hard to predict and reproduce if uncontrolled | Inject generator; tests use fixed UUID |
| Database sequence/identity | Auto-incrementing, DB-friendly | Values depend on DB history and run order | Do not assert exact IDs unless part of contract |
| Scenario-deterministic UUID | Reproducible and regenerable | Collisions if scenario namespace is not unique | Use clear namespaces and isolated storage |
| External ID service | Centralized management | Adds network/infra dependencies | Fake adapter in contract tests if ID service is out of scope |

**Only include an ID in the contract if the consumer genuinely needs it or the interaction depends on it.** If an ID is purely an implementation detail unused by the consumer, provider tests should not hard-code the generated value. Conversely, if the consumer sends the ID in a URL or uses it to call a subsequent endpoint, it is part of the interaction and must be clearly specified.

## 8. Controlling Random Sources and Seeds

Randomness can appear in business logic: generating reference codes, experiment bucketing, sampling, token creation, or test data generation. Not all randomness should be eliminated; **inject the random source according to its purpose**.

Example service selecting a random discount rate:

```java
public class PromotionService {
    private final RandomGenerator random;

    public PromotionService(RandomGenerator random) {
        this.random = random;
    }

    public int chooseDiscountPercent() {
        return random.nextInt(5, 16);
    }
}
```

Production can use an appropriate generator:

```java
RandomGenerator productionRandom =
    RandomGenerator.getDefault();
```

Tests can use a fixed seed:

```java
RandomGenerator testRandom = new Random(123456L);
```

With the same implementation and call sequence, a fixed seed produces a repeatable pseudo-random sequence. However, adding or removing one random call shifts all subsequent values. When a test needs an exact value per scenario, **a fake source returning predetermined values** is often clearer than a seed.

### Random Seeds Are Not a Security Mechanism

`java.util.Random` or seeded generators suit tests and non-sensitive randomness; never use them for session tokens, password-reset tokens, API keys, or security nonces. Production needs `SecureRandom` or dedicated security mechanisms. In tests, a fake token provider can be injected, but that fake must never enter production configuration.

### Avoid Sharing Random Generators Across Parallel Tests

A shared generator holds internal state. If two tests invoke it concurrently, call interleaving changes the sequence and makes tests scheduler-dependent. Create separate generators per scenario or inject independent fakes. Do not share one global seed across the entire suite if test execution order is not fixed.

## 9. Distinguishing Random Data from Representative Data

Randomly generating data does not automatically improve tests. Contract tests need data meaningful to the interaction:

- IDs formatted as the consumer sends them.
- Timestamps following API conventions.
- Enum values required by the consumer.
- Monetary amounts within valid ranges.
- Provider states matching the interaction.

A random dataset can accidentally miss edge cases such as zero amounts, expiration instants, Unicode characters, empty strings, or new enum values. Therefore:

1. Use **explicit fixtures** for key scenarios.
2. Use property-based/randomized tests to explore wide input spaces, recording the seed for replay.
3. When a randomized test fails, log the seed and minimal reproducing input.
4. Keep Pact examples understandable; do not generate a different Pact on every CI run because of random IDs/timestamps.

**Contract examples should be stable and easy to review.** Randomized testing complements input-space exploration; it does not replace a readable agreement comparable in code review.

## 10. Isolating Provider States and Database Fixtures

Provider verification must prepare state before each interaction. With Pact, states are typically bound to `@State`; with Spring Cloud Contract, generated tests use a base class/fixture and corresponding setup mechanism. Regardless of tooling, the principle is that **each scenario creates the data it needs independently of test order**.

Fixture example:

```java
@Component
class OrderContractFixture {
    private final OrderRepository orders;

    OrderContractFixture(OrderRepository orders) {
        this.orders = orders;
    }

    void resetScenario(String orderId) {
        orders.deleteById(orderId);
    }

    void insertOrder(String orderId, OrderStatus status, Instant createdAt) {
        orders.save(new Order(orderId, status, createdAt));
    }
}
```

A provider state can use this fixture:

```java
@State("order O-700 exists")
void orderExists() {
    fixture.resetScenario("O-700");
    fixture.insertOrder(
        "O-700",
        OrderStatus.CREATED,
        Instant.parse("2026-12-12T10:15:30Z")
    );
}
```

This illustrates a Pact JUnit provider state. Register the fixture in the Spring context, ensure transactions commit if requests arrive on another server thread, and clean up scenario-owned data. Do not truncate entire tables if other tests or workers share the database.

### One Scenario, One Data Scope

Isolate using one of these approaches:

- **Dedicated database/container per test suite:** suited when verifying real database engine behavior.
- **Dedicated schema per test run/worker:** useful when multiple jobs run concurrently against one DB server.
- **Transaction rollback:** fits tests executing within the same transaction boundary; not always applicable to random-port HTTP servers or message listeners on other threads.
- **Scenario-namespaced IDs:** useful when fixtures must share one database while avoiding collisions.

Choose the mechanism according to the actual topology. Annotating a test `@Transactional` does not automatically roll back data written on an HTTP server thread together with the test method's transaction.

## 11. Parallel Test Data and Race Conditions

Two tests sharing `O-700` can fail:

```text
Test A: delete O-700
Test B: insert O-700 with status PAID
Test A: insert O-700 with status CREATED
Test B: GET O-700 -> receives CREATED (unexpected)
```

Each operation looks valid on its own, but concurrent execution causes interference. Common symptoms:

- Tests fail only when running the full suite.
- Results depend on test order or timing.
- Intermittent unique-constraint violations occur.
- One Pact interaction observes another interaction's provider state.
- One test's cleanup deletes data just created by another test.

Mitigations:

1. Create unique namespaces per scenario or worker.
2. Avoid shared mutable fixtures/static maps.
3. Use appropriate transactions/locking/unique constraints.
4. Clean up only data belonging to the current test's namespace.
5. If isolation is not yet possible, run sequentially temporarily and document the limitation; do not treat that as a long-term solution.

## 12. Isolating State in Pact and Spring Cloud Contract

### Pact Provider Verification

With Pact JVM JUnit 5, each interaction can declare a provider state and `@State` method preparing fixtures. If states take parameters, use parameters to identify the scenario rather than untraceable random data. Example:

```java
@State("an order exists")
void orderExists(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    fixture.resetScenario(orderId);
    fixture.insertOrder(
        orderId,
        OrderStatus.CREATED,
        FIXED_NOW
    );
}
```

Exact method signatures, parameter types, and provider-state parameter mapping depend on the Pact JVM version; this example conveys the concept. Consumer Pacts can declare state parameters so provider setup knows which data to create. The `orderId` value should come from the contract/example and be validated before passing to fixtures.

### Spring Cloud Contract

Generated provider tests can use a base class to initialize data per contract. Contract DSLs can provide metadata/state hooks supported by the SCC version; the base class must implement the corresponding convention. Do not assume an arbitrary method in the base class will run before every contract unless the plugin is configured to invoke it.

Whether using Pact or SCC, **never share mutable fixture state across interactions**. If the framework runs tests in parallel, use separate databases/schemas or independent namespaces; otherwise configure sequential execution for stateful test groups and document why.

## 13. Timestamps and IDs in Pact/SCC Matchers

For responses with dynamic timestamps or IDs, decide what the consumer relies on:

| Field | What Does the Consumer Need? | Appropriate Contract Specification |
|---|---|---|
| `orderId` | Uses returned ID to call another endpoint | ID type/format verified; provider state uses stable ID |
| `createdAt` | Only displays the timestamp | ISO-8601 format matcher; do not lock exact timestamp unnecessarily |
| `expiresAt` | Compares against current time to enable/disable actions | Guarantee business relationship; fixed-clock and boundary tests |
| `requestId` | Tracing only | Format matcher, no need for fixed production-like example |
| `amount` | Monetary calculations | Exact type/scale/currency; avoid overly broad matchers |

Pact DSL example for a formatted timestamp string:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("orderId", "O-700")
    .datetime(
        "createdAt",
        "yyyy-MM-dd'T'HH:mm:ssXXX",
        "2026-12-12T10:15:30Z"
    );
```

Exact builder APIs and format matchers vary by Pact JVM version; this illustrates the idea. If the consumer requires millisecond precision, include fractional seconds and the proper timezone in the format. A datetime matcher only verifies format/value against the rule; **it does not verify that `expiresAt` is 15 minutes after `createdAt`**. That relationship requires business tests with a fixed clock.

In Spring Cloud Contract, examples and matchers can be used for timestamps/UUIDs; generated tests still need fixtures controlling Clock and IDs so provider outputs stay stable. Do not hard-code a timestamp in a stub while leaving the provider test using an uncontrolled `Instant.now()`, or stub and provider behavior may diverge.

## 14. Integrated Example: Creating an Order with Expiration and Deterministic ID

Service:

```java
public record Order(
    UUID id,
    Instant createdAt,
    Instant expiresAt,
    String status
) {}

public class OrderService {
    private final Clock clock;
    private final OrderIdGenerator ids;
    private final OrderRepository repository;

    public OrderService(
            Clock clock,
            OrderIdGenerator ids,
            OrderRepository repository) {
        this.clock = clock;
        this.ids = ids;
        this.repository = repository;
    }

    public Order create() {
        Instant createdAt = Instant.now(clock);
        Order order = new Order(
            ids.nextId(),
            createdAt,
            createdAt.plus(Duration.ofMinutes(15)),
            "CREATED"
        );
        return repository.save(order);
    }
}
```

Test configuring the dependencies:

```java
@TestConfiguration
class OrderContractTestConfig {
    static final Instant FIXED_NOW =
        Instant.parse("2026-12-12T10:15:30Z");

    static final UUID FIXED_ID =
        UUID.fromString("9f63b6a2-2c67-4a1d-9b84-a9d7c0e1a001");

    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
    }

    @Bean
    @Primary
    OrderIdGenerator contractIdGenerator() {
        return () -> FIXED_ID;
    }
}
```

With this configuration, the same scenario generates the same ID and timestamps. Tests can assert:

```java
assertEquals(FIXED_ID, order.id());
assertEquals(FIXED_NOW, order.createdAt());
assertEquals(
    FIXED_NOW.plus(Duration.ofMinutes(15)),
    order.expiresAt()
);
```

If tests save into a shared database, reset fixtures by ID or use separate databases/schemas. If multiple tests use `FIXED_ID`, they must not overwrite each other; fixed IDs are only safe when **storage scope is also isolated**.

## 15. Configuring Spring Tests to Replace Dependencies Controlledly

An application may define production beans for Clock and ID generator. Tests must replace them within the **test ApplicationContext** using explicit configuration:

```java
@SpringBootTest
@Import(OrderContractTestConfig.class)
class OrderProviderContractTest {
    @Autowired
    OrderService orderService;
}
```

When test configuration is imported into the right context, Spring-wired services receive the replacement Clock and generator. Note:

- `@Primary` resolves ambiguity when multiple beans of the same type exist, but it does not replace knowing which bean is actually injected.
- `@MockBean` or Spring Boot version-specific bean overrides can substitute dependencies, though explicit fakes are often easier to read and less coupled to framework internals.
- Spring TestContext can cache the ApplicationContext. Do not mutate a shared singleton bean across test classes expecting different times/IDs.
- If each scenario needs a different timestamp, use appropriate fixtures/contexts or pass Clock into the service's test scope; avoid mutating global singletons during parallel runs.

### Test Configuration Must Not Leak into Production

Place test beans in test source sets or configurations imported only by tests. Never place fixed clocks or fake ID generators inside production component scans. When using profiles, ensure test profiles are enabled only in test runners and never accidentally packaged as production configuration.

## 16. Testing Time Boundaries Instead of a Single Timestamp

A fixed clock ensures reproducibility, yet tests must cover time logic at important boundaries:

| Scenario | Fixed Instant | What to Verify |
|---|---|---|
| Active order | One second before expiresAt | Operation permitted |
| Exact expiration instant | Equal to expiresAt | Inclusive/exclusive rule explicitly enforced |
| Expired order | One nano/millisecond after expiresAt per API precision | Operation rejected |
| Midnight crossing | Before/after 00:00 in business zone | Business date updates accurately |
| Month/year end | Dec 31 or last day of month | Cycle calculations do not assume fixed day counts |
| Leap year | Feb 29 | Calendar rules handled properly |
| DST | Transition instant in DST zone | Do not add fixed hours in place of calendar days |

Example:

```java
@Test
void orderExpiresAtTheBoundary() {
    Instant expiresAt =
        Instant.parse("2026-12-12T10:30:30Z");

    Clock beforeExpiry = Clock.fixed(
        expiresAt.minusSeconds(1), ZoneOffset.UTC);
    Clock atExpiry = Clock.fixed(expiresAt, ZoneOffset.UTC);
    Clock afterExpiry = Clock.fixed(
        expiresAt.plusMillis(1), ZoneOffset.UTC);

    assertTrue(policy.isActive(beforeExpiry, expiresAt));
    assertFalse(policy.isActive(atExpiry, expiresAt));
    assertFalse(policy.isActive(afterExpiry, expiresAt));
}
```

This example assumes an exclusive expiration rule: at expiresAt the order is expired. If business rules differ, adjust assertions to match the agreed rule. The key is that tests **explicitly state boundaries**, preventing implicit comparisons from causing consumer/provider misunderstandings.

## 17. Keeping Response Ordering Stable for Array Contracts

Randomness and test data also affect collection ordering. If a provider returns a list of orders from the database without `ORDER BY`, order can change based on query plans or data layout. If a consumer contract requires a specific order, the provider must enforce it or the contract must accurately express that order does not matter.

Query example:

```java
List<Order> findByCustomerIdOrderByCreatedAtAscIdAsc(
    String customerId
);
```

Adding an ID tie-breaker keeps results deterministic when two orders share the same createdAt. If ordering is not part of the contract, consumer tests should not assert arbitrary order; compare sets of elements by key instead. However, if the API guarantees newest-first sorting, the provider must sort accordingly and contract/consumer tests must protect that behavior.

Do not rely on `HashMap` iteration order or fixture insertion order as a substitute for an explicit API ordering rule.

## 18. Reproducing CI Failures

When randomized or time-dependent tests fail in CI, record enough information to replay them:

- **Clock instant** and ZoneId used in the scenario.
- **ID namespace** or fixture ID.
- **Random seed** if inputs were randomized.
- Consumer/provider versions and the contract interaction under execution.
- Test run/worker identifier if data is run-namespaced.
- Provider state parameters used, avoiding sensitive data.

An error report might log:

```text
scenario = order-expiry-boundary
clockInstant = 2026-12-12T10:30:30Z
zone = UTC
orderId = O-700
randomSeed = 123456
interaction = get-an-expired-order
```

Do not log access tokens, personal information, payment data, or full sensitive payloads. If a seed alone cannot reproduce the failure because the generator depends on call order, log the generated inputs or design a replayable fake source.

### Randomized Tests Must Report Seeds

When using property-based testing, configure the framework to print the seed on failure and allow rerunning with that seed. Once a defect is found, shrink it to a deterministic example/fixture and add a regression test. Never let contract provider tests depend on a different random seed on every CI run without a replay mechanism.

## 19. Anti-Patterns That Break Isolation

| Anti-Pattern | Consequence | Replace With |
|---|---|---|
| Scattered `Instant.now()` calls in services | Cannot control time in tests | Inject `Clock` |
| Using `ZoneId.systemDefault()` | Results drift across hosts/runners | Explicit ZoneId |
| Asserting nanosecond timestamps while DB stores milliseconds | Tests fail on precision mismatch | Precision convention and normalization matching contract |
| Random UUIDs while contract calls fixed IDs | Provider state cannot create expected resource | Inject ID generator or fixture ID |
| Global random seed for the entire suite | Test order alters random sequence | Per-scenario generators |
| Using fake or seeded `SecureRandom` in production | Weakens security | Separate test and production adapters |
| Sharing database rows across parallel tests | Race conditions and cross-scenario data leaks | Separate databases/schemas/namespaces |
| Wiping entire tables after each test | Deletes other tests' data | Namespace-scoped cleanup |
| Relying on earlier tests to seed data | Fails in isolation, passes only in suite | Independent setup in provider state |
| Using overly broad matchers to hide shifting timestamps/IDs | Contract loses ability to catch format bugs | Matchers tailored to consumer needs |
| Using real wall-clock time to test expiresAt | Tests depend on execution time | Fixed/mutable clock and boundary tests |
| Relying on HashMap order as API order | Unstable responses | Sort by documented rule or avoid asserting order |

## 20. Checklist for Designing Stable Contract Test Data

- [ ] All business logic needing current time receives `Clock` via dependency injection.
- [ ] Production uses the real clock; contract tests use a fixed or controllable clock.
- [ ] Timezones are declared explicitly; no reliance on host default timezones.
- [ ] Timestamp format and precision conventions match across API, database, and consumer.
- [ ] Expiration, midnight, month/year-end, and DST boundaries are tested with fixed instants where relevant.
- [ ] ID generators are injected dependencies; fixtures use deterministic IDs when contracts need concrete IDs.
- [ ] Fixed IDs are only used within isolated storage scopes or safe namespaces.
- [ ] Random sources are injected; seeds/fakes are managed per scenario without sharing mutable generators across parallel tests.
- [ ] Security-sensitive randomness is never replaced with weak generators in production.
- [ ] Provider states independently prepare and clean up scenario-owned data without relying on other tests.
- [ ] Databases/containers/schemas or namespaces are designed to prevent worker collisions.
- [ ] Transaction boundaries are properly understood; test rollbacks are not assumed to span other HTTP/message threads.
- [ ] When array ordering is part of the contract, the provider sorts deterministically; otherwise consumer tests do not assert arbitrary order.
- [ ] Pact/SCC matchers verify the exact formats and semantics the consumer needs, neither too strict nor too loose.
- [ ] CI failures record clock, zone, seed, ID namespace, and interaction details sufficient for replay without exposing sensitive data.
- [ ] Test configurations and fake dependencies exist only in test contexts and never leak into production.

**Takeaway:** contract tests are stable when variable factors are injected as controllable dependencies and each interaction's data is isolated. Use `Clock` to control time, ID generators for resource identification, seeded/fake random sources for repeatability, and dedicated provider fixtures to avoid cross-test state leakage. When these sources are explicitly managed, Pact provider verification and Spring Cloud Contract generated tests detect real contract changes rather than failing due to clocks, UUIDs, or test execution order.
