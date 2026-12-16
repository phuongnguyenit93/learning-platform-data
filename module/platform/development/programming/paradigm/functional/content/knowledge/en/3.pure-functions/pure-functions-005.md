# Hidden dependencies from the clock, random numbers, configuration, and global variables

A function can look straightforward: it takes an order ID, computes a promotion, or answers "has it expired yet?". Yet if its body calls the system clock, draws random numbers, reads changing configuration, or looks at global variables, **the function signature fails to express all the information determining the result**.

This is a fundamental issue of **purity**: two calls with the exact same explicit arguments are not necessarily equivalent if hidden inputs remain. Tests easily become sensitive to runtime clock, host machine, and execution order. Memoization can return stale, incorrect results; parallel execution can alter outcomes; functions assumed to only compute end up reading external-world state.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting pure functions, immutable data, higher-order functions, composition, and reasoning about side effects. It focuses on four sources of hidden dependencies—**the clock, randomness, configuration, and global variables**—turning them into **explicit inputs** and placing external-world access at the *functional core – imperative shell* boundary. Primary examples use Java 17, along with several TypeScript illustrations.

**Objective:** recognize hidden dependencies even across indirect calls; understand why they break referential transparency; pass timestamps, seeds, policies, or state as inputs; know how to use injected `Clock`/`Random` in their proper role; test boundary conditions with fixed data; distinguish concurrency, security, and freshness concerns from purity.

> **Principle:** If a result depends on some piece of information, that information should be passed into the **pure core** as data or fetched in the **effectful boundary layer** before calling the core. Injecting `Clock` or `Random` makes dependencies easier to control, yet calling them to read still depends on external state.

## 1. Pure functions are defined by behavior, not syntax

An ideal pure function satisfies two conditions:

1. **Same inputs yield the same output** under the value contract.
2. **No observable side effects**: no file writes, no updating external variables, no API email sends, no mutating parameters, and no business logging.

Example:

~~~java
static long subtotalCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0 || quantity < 0) {
        throw new IllegalArgumentException("Negative input");
    }
    return Math.multiplyExact(unitPriceCents, (long) quantity);
}
~~~

With `(12000,3)`, the function returns `36000`. There is no need to know the machine's timezone or another request's configuration. Given the same valid input data, **the call can be replaced with its value** without altering contracted observations. That is the idea of *referential transparency*.

~~~text
subtotalCents(12000, 3)  ===  36000

A pure expression can be reasoned about and replaced
by its value without reading the outside world.
~~~

Purity is a **semantic** property, not a language keyword feature:

- A `static` method can still read global mutable state.
- A method on an immutable object can be pure.
- A `Function<T,R>` lambda can still call a database.
- `record` helps with value modeling yet does not guarantee deep immutability.
- A function can throw precondition errors **deterministically**; state the valid domain rather than concluding every `throw` is identical to I/O.

## 2. Hidden dependencies are actual parameters absent from the signature

Example:

~~~java
static boolean isExpired(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
~~~

The signature accepts only `deadline`, yet the result also depends on `now`:

\[
\operatorname{isExpired}(deadline;now).
\]

The semicolon highlights that `now` is hidden. For the same `deadline`, a call before expiration and a call after expiration return different values.

| Dependency | Manifestation | Consequence |
| --- | --- | --- |
| Clock | `Instant.now()`, `Date.now()` | Depends on execution time |
| Random numbers | `Math.random()`, `Random.nextInt()` | Depends on RNG state |
| Configuration | `System.getenv()`, remote flags | Depends on environment or rule version |
| Global variables | mutable `static`, singletons, counters | Depends on call order and other threads |

Dependencies can **propagate through call layers**:

~~~text
calculatePrice(order)
   -> discount(order)
        -> settings.currentPolicy()
             -> database / remote configuration
~~~

Even if `calculatePrice` never calls the database directly, its output still depends on I/O. Renaming a method does not change its actual behavior. When reviewing purity, trace the **call graph and data flow**.

## 3. The clock: turning evaluation time into data

Counterexample:

~~~java
import java.time.Instant;

static boolean expiredWrong(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

If a test runs right near `expiresAt`, the outcome changes with wall-clock time, causing flaky tests.

Pure approach:

~~~java
import java.time.Instant;
import java.util.Objects;

static boolean expired(
        Instant expiresAt,
        Instant evaluatedAt
) {
    Objects.requireNonNull(expiresAt);
    Objects.requireNonNull(evaluatedAt);

    return !evaluatedAt.isBefore(expiresAt);
}
~~~

In this example, the code **expires from `expiresAt` onward**, i.e., `evaluatedAt >= expiresAt`. If a business rule requires it to still be valid at the exact timestamp, the condition must differ; boundaries must be documented in the contract.

~~~java
Instant expiry = Instant.parse("2026-12-07T12:00:00Z");

assert !expired(
        expiry, Instant.parse("2026-12-07T11:59:59Z")
);
assert expired(expiry, expiry);
assert expired(
        expiry, Instant.parse("2026-12-07T12:00:01Z")
);
~~~

No sleeping or guessing CPU scheduling. Unit tests for before/at/after expiration become **deterministic**.

~~~text
  EFFECTFUL BOUNDARY           PURE CORE

  Clock.instant()
         |
         v
     evaluatedAt ---------> expired(expiresAt, evaluatedAt)
                                      |
                                      v
                                   boolean
~~~

## 4. Dependency injection aids testing, yet does not create purity by itself

Java provides `java.time.Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

Tests can inject a fixed clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-07T11:00:00Z"),
        ZoneOffset.UTC
);

ExpirationService service = new ExpirationService(fixed);

assert !service.expired(
        Instant.parse("2026-12-07T12:00:00Z")
);
~~~

**Benefit:** the dependency is declared explicitly in the constructor and replaceable in tests.

**Limitation:** `service.expired(deadline)` still calls `clock.instant()`, so with a live clock it can return different results for two calls with the same `deadline`. It is an **orchestration class with an explicit dependency**, not a pure function of value parameters alone.

Combined design:

~~~java
final class ExpirationCoordinator {
    private final Clock clock;

    ExpirationCoordinator(Clock clock) {
        this.clock = clock;
    }

    boolean check(Instant deadline) {
        Instant now = clock.instant();
        return expired(deadline, now); // Calls the pure core.
    }
}
~~~

Pragmatic rule: **inject `Clock` at the boundary layer, pass the fetched `Instant` into pure computations**.

## 5. Instants, local dates, and elapsed durations are three distinct needs

| Need | Usually suitable type | What must be specified |
| --- | --- | --- |
| Absolute point in time | `Instant` | Open/closed boundary `<` vs. `<=` |
| Local effective calendar date | `LocalDate` + `ZoneId` | Customer or business timezone |
| Local wall-clock appointment | `ZonedDateTime` | DST repeated or nonexistent hours |
| Elapsed duration | Monotonic clock, e.g., `System.nanoTime()` | Not a UTC timestamp |
| "Once per day" | Date/zone + durable state | Handling updates and duplicate requests |

Example checking an effective-through **end of local day** policy:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static boolean validThrough(
        LocalDate lastValidDate,
        Instant evaluatedAt,
        ZoneId zone
) {
    LocalDate today =
            evaluatedAt.atZone(zone).toLocalDate();

    return !today.isAfter(lastValidDate);
}
~~~

The same `Instant` can belong to **two different calendar dates** in two timezones. If business logic depends on local dates, omitting `ZoneId` omits a meaningful input.

A pure function takes the date, instant, and timezone; it does not grab the system default zone. Nor should you subtract two `System.currentTimeMillis()` values as a duration measurement requiring stability if the wall clock can jump. Distinguishing *wall-clock time* from *elapsed time* is critical.

## 6. Randomness: sampling and deciding are two separate jobs

Counterexample:

~~~java
static boolean chosenWrong(int rolloutPercent) {
    return Math.random() * 100 < rolloutPercent;
}
~~~

With the same `rolloutPercent`, the result varies per call. We can split this into two steps:

1. The coordinator produces a **bucket** in `[0,99]`.
2. The pure core decides based on the bucket and percentage.

~~~java
static boolean chosen(
        int rolloutPercent,
        int bucket
) {
    if (rolloutPercent < 0 || rolloutPercent > 100) {
        throw new IllegalArgumentException("Percent out of range");
    }
    if (bucket < 0 || bucket >= 100) {
        throw new IllegalArgumentException("Bucket out of range");
    }
    return bucket < rolloutPercent;
}
~~~

~~~java
assert !chosen(0, 0);
assert chosen(100, 99);
assert chosen(30, 29);
assert !chosen(30, 30);
~~~

The boundary layer uses an RNG:

~~~java
import java.util.Random;

Random random = new Random();
int bucket = random.nextInt(100);

boolean eligible = chosen(30, bucket);
~~~

Do not use this random selection approach for **authorization decisions or security controls**. Whether an RNG has cryptographic quality is a separate responsibility from making a comparison pure.

## 7. A seed makes a sequence reproducible, yet Random remains stateful

~~~java
import java.util.Random;

Random random = new Random(123L);

int first = random.nextInt(100);
int second = random.nextInt(100);
~~~

Creating `Random` with the same seed and executing **the same sequence of operations in the same order** reproduces the values. Yet calling `random.nextInt(100)` **mutates internal state** and the next call can return a different number.

Model a pseudo-random step functionally: accept **old state**, return **value** and **new state**.

~~~java
record RngStep(int bucket, int nextState) {}

static RngStep nextBucket(int state) {
    // Linear congruential step illustrating structure.
    // Do NOT use for security or strict statistical work.
    int next = 1664525 * state + 1013904223;

    return new RngStep(
            Math.floorMod(next, 100),
            next
    );
}
~~~

~~~java
RngStep first = nextBucket(12345);
RngStep same = nextBucket(12345);

assert first.equals(same);

RngStep second = nextBucket(first.nextState());
~~~

This is a **pure function** because state is input data rather than mutated secretly. Java `int` has deterministic overflow rules for regular addition/multiplication, yet this LCG and modulo **do not meet cryptographic or strict uniform-distribution standards**.

In real systems:

- `Random` and `SplittableRandom` are stateful RNGs suited for simulation/sampling under contract.
- `SecureRandom` fits unpredictable secret generation; never swap in a fixed seed just to make tests easier.
- When **stable user bucketing** across requests is needed, use a hash-based bucket function of `userId + experimentRevision` with proper hash design and privacy awareness rather than drawing a fresh random number each time.

Separating **decision policy** from **random source generation** clarifies tests without confusing purity with cryptographic security.

## 8. Configuration is also input data if it affects the result

Configuration can come from `System.getenv()`, `System.getProperty()`, YAML/JSON files, feature flags, databases, or remote config services. Even when stored in an in-memory singleton, it can still change on deploy, reload, or admin policy updates.

Counterexample:

~~~java
static long shippingFeeWrong(long subtotalCents) {
    String raw = System.getProperty(
            "shipping.fee.cents", "3000"
    );
    long flatFee = Long.parseLong(raw);
    return subtotalCents >= 100_000L ? 0L : flatFee;
}
~~~

With the same `subtotalCents=50_000`, the output changes if the property changes. Parsing configuration can also throw exceptions on invalid values. Thus this is not a pure single-parameter computation as the signature suggests.

Separate **reading/validating configuration** at the boundary from **using a rule snapshot** in the core:

~~~java
record ShippingPolicy(
        long flatFeeCents,
        long freeShippingThresholdCents,
        long revision
) {
    ShippingPolicy {
        if (flatFeeCents < 0
                || freeShippingThresholdCents < 0
                || revision < 0) {
            throw new IllegalArgumentException(
                    "Shipping policy out of domain"
            );
        }
    }
}

static long shippingFee(
        long subtotalCents,
        ShippingPolicy policy
) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Negative subtotal");
    }
    return subtotalCents >= policy.freeShippingThresholdCents()
            ? 0L
            : policy.flatFeeCents();
}
~~~

~~~java
ShippingPolicy p = new ShippingPolicy(
        3_000L, 100_000L, 7L
);

assert shippingFee(50_000L, p) == 3_000L;
assert shippingFee(120_000L, p) == 0L;
~~~

Now the rule "orders from 100,000 cents get free shipping" can be tested directly, independent of CI machine configuration.

## 9. Config reloads mid-workflow and snapshot consistency

Suppose a workflow reads policy fields one by one:

~~~text
t=0: revision 7: threshold=100000, fee=3000
t=1: processor reads threshold=100000
t=2: reload revision 8: threshold=80000, fee=5000
t=3: processor reads fee=5000
~~~

The decision combines **revision 7's threshold** with **revision 8's fee**. If the application needs an outcome based on a consistent version, this is a business *torn snapshot*.

~~~java
// Effectful port, signature illustration only.
interface PolicyReader {
    ShippingPolicy snapshot();
}
~~~

An orchestration layer calls `policyReader.snapshot()` once, receives an immutable object, and passes that object to computations within the same decision.

This requires the `snapshot()` implementation to genuinely return **a consistent policy version**: read from an atomic reference to an immutable snapshot, a committed database version, or an equivalent protocol. Reading several mutable fields and assembling them into a record **does not guarantee** all fields belong to the same revision.

### A snapshot is not a guarantee that rules stay unchanged

After taking a snapshot, the policy can still be updated. The pure core decides **based on the captured snapshot**. If the rule must still hold at write time, the transaction/commit layer must verify the appropriate revision or policy.

For result caches, a key omitting `policyRevision` can cause results from an old policy to be served for a new policy. Hence extracting hidden dependencies also helps design **accurate memoization keys**.

## 10. Global variables: output depends on call history

A static counter:

~~~java
final class Sequence {
    static int nextId = 0;

    static int next() {
        return ++nextId;
    }
}
~~~

`next()` takes no arguments yet returns a different number each time. When multiple threads call concurrently, incrementing `int` is also non-atomic and can lose updates.

Switching to `AtomicInteger` fixes *atomic increment*, **not method purity**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicSequence {
    static final AtomicInteger nextId =
            new AtomicInteger();

    static int next() {
        return nextId.incrementAndGet();
    }
}
~~~

`static final` fixes **the reference to AtomicInteger**, not its internal value. Output still depends on prior call count and execution scheduling.

Extracting the state transition:

~~~java
record Step(int issuedId, int nextState) {}

static Step nextFrom(int current) {
    int next = Math.addExact(current, 1);
    return new Step(next, next);
}
~~~

Same `current` yields the same `Step`. To issue unique IDs across multiple requests, **the coordinator must still manage durable/atomic state updates**; a pure transition alone does not stop two requests from reading the same stale state.

## 11. Subtle forms of global state

| Hidden source | Example | How to reduce hidden dependence in core |
| --- | --- | --- |
| Mutable static field | `static Map`, `static int` | Pass snapshot or state |
| Singleton service | `Settings.getInstance()` | Boundary reads a typed snapshot |
| ThreadLocal | `RequestContext.current()` | Pass request data as parameters |
| Process environment | `System.getenv`, `System.getProperty` | Parse and validate config once |
| Default locale/timezone | `Locale.getDefault()` | Pass `Locale`, `ZoneId` |
| Shared mutable object | `Cart` updated via alias | Use immutable value objects / copies |
| Cache | `memo.get` returns mutable/stale value | Clear cache lifecycle, keys, and values |
| Database session | Repository in singleton | Query at boundary, pass data to core |
| Logger/metrics | `logger.info`, `counter.inc` | Move observability to orchestration layer |

This does not mean **every** global constant is bad. Immutable constant tables or fixed lookup tables can serve as part of an algorithm's definition. The problem is **values that can change or depend on the outside world**, while outputs/effects are left implicit.

For example, `static final Map` **is not necessarily immutable** if constructed as a mutable Map. `Map.copyOf` only copies the Map structure and does not deep-copy mutable values; if results rely on nested mutable contents, a hidden dependency remains.

## 12. Indirect dependencies and impact on function composition

Suppose:

~~~java
// Sketch:
static long finalPrice(Order order) {
    long subtotal = calculateSubtotal(order);
    return applyDiscount(subtotal);
}
~~~

If `calculateSubtotal` is pure yet `applyDiscount` reads `GlobalPolicy.current()`, then **`finalPrice` is impure**. Purity of a composition requires its components not to read or write hidden state.

Diagram:

~~~text
f(x) = g(h(x))

h: X -> Y           pure
g: Y -> Z           reads global config
------------------------------------
f: X -> Z           also has hidden dependency
~~~

Alternative design:

~~~java
static long applyDiscount(
        long subtotalCents,
        int discountPercent
) {
    if (subtotalCents < 0
            || discountPercent < 0
            || discountPercent > 100) {
        throw new IllegalArgumentException("Out of domain");
    }

    long discount = Math.multiplyExact(
            subtotalCents, (long) discountPercent
    ) / 100L;

    return Math.subtractExact(subtotalCents, discount);
}
~~~

The outer layer obtains `discountPercent` and passes it explicitly to each decision step. The composition of the new pure functions can then be reasoned about via expression substitution.

Note that this formula uses integer division that **rounds down for non-negative numbers** and can overflow on large multiplications. Real monetary domains must specify rounding rules and numeric ranges explicitly rather than using "pure" as an excuse to overlook correctness.

## 13. State mutation can hide inside parameters themselves

A function that reads no globals can still be impure if it mutates inputs:

~~~java
import java.util.List;

static int sumAndClear(List<Integer> values) {
    int total = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

    values.clear(); // Side effect on caller.
    return total;
}
~~~

If the caller retains a reference to `values`, they observe the list being cleared. Putting `List` in the signature **does not make the operation pure**.

Pure function:

~~~java
static int sum(List<Integer> values) {
    return values.stream()
            .mapToInt(Integer::intValue)
            .sum();
}
~~~

This function does not modify the list, yet if the caller **mutates the list concurrently** during calculation, the effective input is no longer stable. In tests and production cores, pass immutable data (e.g., `List.copyOf`) to prevent aliasing; for mutable elements, ensure deep immutability or appropriate copying.

A record with `final` fields can still hold an `ArrayList` or `AtomicInteger`; those objects remain state sources that a computation can observe through parameters.

## 14. Decision table: pass a value or inject an interface?

No single pattern fits every case.

| Problem | At the boundary layer | In the computation core |
| --- | --- | --- |
| Expiration check | Inject `Clock`, call `instant()` | Accept `Instant evaluatedAt` |
| Probabilistic roll | Own RNG, draw bucket | Accept `int bucket` |
| Pricing | Read/validate policy snapshot | Accept immutable `PricingPolicy` |
| State transition | Read state, commit new state | Accept old state, return new state |
| UUID generation | Call `UUID.randomUUID()` if needed | Accept pre-generated UUID when computing decision |
| Text normalization | Read locale/rule version | Accept required locale/rule data |

**Dependency injection** solves *where a capability comes from and whether it can be swapped*. **Passing values to pure functions** solves *which data a decision depends on*. The two complement rather than contradict each other.

A system can use dependency injection in application services and pass snapshots to domain functions; there is no need to "purify" the HTTP/DB layer by pretending it performs no I/O.

## 15. Testing the four sources of hidden dependencies

Checks that should run without a real clock or real RNG:

| Source | Required tests |
| --- | --- |
| Clock | Before, exactly at, and after deadline; timezone and DST if relevant |
| Randomness | Bucket 0, 99, right before/at rollout threshold |
| Configuration | Two revisions yield different outputs; valid snapshot; parse failure at boundary |
| Global state | Two calls with same input keep output unchanged; state not silently mutated |
| Composition | Same data through multiple steps yields equivalent results |
| Concurrency | Independent of callback ordering; state updates committed safely |

Property-based testing can generate hundreds of `bucket`, date, or configuration values in domain and check invariants. Yet **running many random samples does not replace fixed boundary tests for critical thresholds**.

Simple property example:

~~~java
for (int bucket = 0; bucket < 100; bucket++) {
    assert chosen(0, bucket) == false;
    assert chosen(100, bucket) == true;
}

for (int percent = 0; percent <= 100; percent++) {
    int accepted = 0;
    for (int bucket = 0; bucket < 100; bucket++) {
        if (chosen(percent, bucket)) {
            accepted++;
        }
    }
    assert accepted == percent;
}
~~~

This test does not test whether the RNG is uniformly distributed; it tests the **decision contract** across all 100 buckets.

## 16. Common mistakes when "fixing" dependency sources

- **Fixed Clock:** tests stabilize, yet the service still contains calls reading `Clock`. For a pure function, pass `Instant` as an input.
- **Seeded Random:** reproduces a sequence given the same call order, yet RNG state still mutates. Concurrent tests may distribute draws differently across requests.
- **Unchanging config singleton in tests:** tests pass easily while production reloads config. Do not infer purity from an accidentally constant test environment.
- **Static final:** fixes the reference, not the contents of a Map/List/Atomic.
- **Mocking everything:** mocks verify how orchestration calls dependencies, whereas business formulas can be tested directly with data.
- **Caching results:** caching does not remove time/config dependencies. If keys omit dimensions affecting output, stale/wrong values can be returned.
- **Calling `getCurrent...` in helpers:** utility helpers remain effect sources even without "I/O" in their names.
- **Passing service objects instead of data:** if the core receives `ConfigService` and calls `current()`, hidden timing dependence remains inside the decision.

The right choice is **clarifying where effectful operations live**, not merely relocating a `Clock`/`Random` instance.

## 17. Complete Java 17 example: promotion decision without hidden dependencies

Problem: a program evaluates eligibility for a **trial offer** from four facts: spend amount, campaign expiration, rollout percentage, and a bucket value from 0 to 99. In a real application, the clock, RNG, and policy come from the environment; business decision logic should not read those sources itself.

Save the code as `OfferDecisionDemo.java` to compile and run with Java 17:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.Random;
import java.util.function.Supplier;
import java.util.random.RandomGenerator;

public class OfferDecisionDemo {

    record Request(
            String userId,
            long spendCents,
            Instant expiresAt
    ) {
        Request {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(expiresAt, "expiresAt");

            if (userId.isBlank() || spendCents < 0) {
                throw new IllegalArgumentException(
                        "Invalid request");
            }
        }
    }

    record Rules(
            long minimumSpendCents,
            int rolloutPercent,
            long rewardCents,
            String revision
    ) {
        Rules {
            Objects.requireNonNull(revision, "revision");

            if (minimumSpendCents < 0
                    || rolloutPercent < 0
                    || rolloutPercent > 100
                    || rewardCents < 0
                    || revision.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid rules");
            }
        }
    }

    record Facts(
            Request request,
            Rules rules,
            Instant evaluatedAt,
            int bucket
    ) {
        Facts {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(rules, "rules");
            Objects.requireNonNull(evaluatedAt, "evaluatedAt");

            if (bucket < 0 || bucket >= 100) {
                throw new IllegalArgumentException(
                        "Bucket outside [0,99]");
            }
        }
    }

    enum Rejection {
        EXPIRED,
        BELOW_MINIMUM,
        NOT_SELECTED
    }

    sealed interface Decision permits Granted, Rejected {}

    record Granted(
            String userId,
            long rewardCents,
            String ruleRevision
    ) implements Decision {}

    record Rejected(Rejection reason)
            implements Decision {}

    // PURE CORE: decides solely from provided Facts.
    static Decision decide(Facts facts) {
        Objects.requireNonNull(facts, "facts");

        if (!facts.evaluatedAt()
                .isBefore(facts.request().expiresAt())) {
            return new Rejected(Rejection.EXPIRED);
        }

        if (facts.request().spendCents()
                < facts.rules().minimumSpendCents()) {
            return new Rejected(Rejection.BELOW_MINIMUM);
        }

        if (facts.bucket()
                >= facts.rules().rolloutPercent()) {
            return new Rejected(Rejection.NOT_SELECTED);
        }

        return new Granted(
                facts.request().userId(),
                facts.rules().rewardCents(),
                facts.rules().revision()
        );
    }

    // COORDINATOR: owns effectful sources.
    static final class OfferCoordinator {
        private final Clock clock;
        private final RandomGenerator random;
        private final Supplier<Rules> rulesSource;

        OfferCoordinator(
                Clock clock,
                RandomGenerator random,
                Supplier<Rules> rulesSource
        ) {
            this.clock = Objects.requireNonNull(clock);
            this.random = Objects.requireNonNull(random);
            this.rulesSource =
                    Objects.requireNonNull(rulesSource);
        }

        Decision evaluate(Request request) {
            Objects.requireNonNull(request);

            // Capture each input once at the boundary.
            Rules rules = Objects.requireNonNull(
                    rulesSource.get()
            );
            Instant now = clock.instant();
            int bucket = random.nextInt(100);

            Facts facts = new Facts(
                    request,
                    rules,
                    now,
                    bucket
            );

            return decide(facts);
        }
    }

    public static void main(String[] args) {
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-12-07T11:00:00Z"),
                ZoneOffset.UTC
        );

        Rules snapshot = new Rules(
                50_000L,
                100,
                5_000L,
                "policy-v7"
        );

        OfferCoordinator service = new OfferCoordinator(
                fixedClock,
                new Random(12345L),
                () -> snapshot
        );

        Request eligible = new Request(
                "user-001",
                80_000L,
                Instant.parse("2026-12-08T00:00:00Z")
        );

        Request tooSmall = new Request(
                "user-002",
                10_000L,
                Instant.parse("2026-12-08T00:00:00Z")
        );

        System.out.println(service.evaluate(eligible));
        // Granted[userId=user-001, rewardCents=5000,
        //         ruleRevision=policy-v7]

        System.out.println(service.evaluate(tooSmall));
        // Rejected[reason=BELOW_MINIMUM]

        // Test core directly without real Clock/Random:
        Facts pureInput = new Facts(
                eligible,
                snapshot,
                fixedClock.instant(),
                99
        );

        Decision first = decide(pureInput);
        Decision second = decide(pureInput);
        System.out.println(first.equals(second)); // true
    }
}
~~~

### Design points to note

| Component | Role | Pure? |
| --- | --- | --- |
| `Request` | Request data, validates domain conditions | Immutable value object |
| `Rules` | Rule snapshot and revision | Immutable value object |
| `Facts` | Complete inputs for the decision | Immutable value object |
| `decide(Facts)` | Checks expiration, spend, and bucket | **Yes**, on valid inputs |
| `Clock.instant()` | Reads current timestamp | **No** with environment clock |
| `RandomGenerator.nextInt(100)` | Advances RNG state or consumes entropy | **No** |
| `rulesSource.get()` | Reads current rule source | **Cannot be assumed pure** |
| `OfferCoordinator.evaluate` | Calls sources and passes data to core | **No** |

In `main`, `rolloutPercent` is 100%, so any valid bucket passes if the first two checks succeed. Thus the demo call's output does not depend on a specific random value. **This is not an authorization mechanism**; security decisions require separate policies, never an arbitrary RNG.

### What happens if the policy changes?

If `rulesSource.get()` reads from a reloadable source, the next `evaluate` call can use a different `Rules`. That fits the *orchestrator*'s role and does not alter `decide(Facts)` for **the same `Facts` value**.

If a multi-step workflow must observe a single `Rules` version, take a snapshot **once** at the boundary and pass it to each step. If freshness must still hold at write time, the write layer must re-check conditions/versions; snapshots do not freeze the world.

## 18. Testing the core without a mocking framework

With `decide(Facts)`, boundary cases become input values.

~~~java
// Place these snippets inside OfferDecisionDemo
// or in a test with access to the types.

Instant deadline = Instant.parse("2026-12-07T12:00:00Z");

Rules rules = new Rules(50_000L, 50, 5_000L, "v1");

Request request = new Request(
        "u-1", 80_000L, deadline
);

Facts before = new Facts(
        request,
        rules,
        Instant.parse("2026-12-07T11:59:59Z"),
        49
);

Facts atDeadline = new Facts(
        request, rules, deadline, 49
);

Facts notSelected = new Facts(
        request,
        rules,
        Instant.parse("2026-12-07T11:59:59Z"),
        50
);

assert decide(before).equals(
        new Granted("u-1", 5_000L, "v1")
);

assert decide(atDeadline).equals(
        new Rejected(Rejection.EXPIRED)
);

assert decide(notSelected).equals(
        new Rejected(Rejection.NOT_SELECTED)
);
~~~

Tests do not need to wait a real second, control an RNG seed, modify environment variables, or rely on a global singleton.

Cover thoroughly:

1. **Time:** before, at, and after deadline.
2. **Spend:** below, at, and above threshold.
3. **Bucket:** 0, 99, at rollout threshold, and just below threshold.
4. **Configuration:** revision changes, 0% rollout, 100% rollout.
5. **Preconditions:** buckets -1 or 100 rejected; missing data rejected by constructors.
6. **Determinism:** same `Facts` produces two `Decision`s equal under `equals`.

In Java, the `assert` keyword runs only when `-ea` is enabled. Real projects should use JUnit assertions so tests do not depend on runtime flags.

## 19. Testing the coordinator differs from testing the core

`OfferCoordinator` is impure, yet **testable deterministically** by injecting fake dependencies.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Random;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-07T11:00:00Z"),
        ZoneOffset.UTC
);

Rules rules = new Rules(0L, 100, 1_000L, "test-v1");

OfferCoordinator coordinator = new OfferCoordinator(
        fixed,
        new Random(111L),
        () -> rules
);
~~~

With `rolloutPercent=100` and a valid pre-deadline request, seeding the RNG makes execution reproducible, though the policy itself does not depend on the bucket in this case.

To verify **the boundary actually reads a single snapshot**, a fake `Supplier<Rules>` counting calls can be used. That is a **side effect inside a test fixture**, not an invitation to put counters in the domain core:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger reads = new AtomicInteger();

Supplier<Rules> source = () -> {
    reads.incrementAndGet();
    return rules;
};

// When passing source to coordinator and calling evaluate once,
// we can verify reads.get() == 1.
~~~

Keep separate tests for the two goals:

- **Core tests:** verify value rules without mocks/Clock/Random.
- **Coordinator tests:** verify fetching the right data, call ordering, gateway error handling, response mapping, and I/O actions.

A mock cannot prove a business formula holds for every input; a core property cannot prove the database port or notification delivery works.

## 20. Equivalent TypeScript form

The principle does not depend on Java. In TypeScript, hidden sources are typically `Date.now()`, `Math.random()`, or module-level variables.

Counterexample:

~~~ts
function shouldOfferWrong(expiresAtMs: number): boolean {
  return Date.now() < expiresAtMs && Math.random() < 0.3;
}
~~~

The same `expiresAtMs` argument can return two different results due to time and RNG.

Version with explicit inputs:

~~~ts
type OfferFacts = Readonly<{
  expiresAtMs: number;
  evaluatedAtMs: number;
  random01: number;
  rollout: number;
}>;

function shouldOffer(facts: OfferFacts): boolean {
  const { expiresAtMs, evaluatedAtMs, random01, rollout } = facts;

  if (
    !Number.isFinite(expiresAtMs) ||
    !Number.isFinite(evaluatedAtMs) ||
    !Number.isFinite(random01) ||
    !Number.isFinite(rollout) ||
    random01 < 0 ||
    random01 >= 1 ||
    rollout < 0 ||
    rollout > 1
  ) {
    throw new RangeError("Input out of domain");
  }

  return evaluatedAtMs < expiresAtMs && random01 < rollout;
}

const facts: OfferFacts = {
  expiresAtMs: 1_000,
  evaluatedAtMs: 999,
  random01: 0.2,
  rollout: 0.3
};

console.log(shouldOffer(facts)); // true
console.log(shouldOffer(facts)); // true
~~~

`Readonly` in TypeScript restricts property reassignment **at the static type level**; it does not freeze objects at runtime and does not guarantee deep immutability. For inputs containing nested arrays or objects, runtime immutability policies are needed if a pure call requires stable inputs.

Outer orchestration can build `OfferFacts` using `Date.now()` and `Math.random()`. That separation lets the core be tested independently on synthetic values.

## 21. Retries, concurrency, and consistency: purity aids reasoning, not orchestration

An easily missed bug is **fetching "current" data multiple times** inside one workflow:

~~~text
Request starts
  |
  +--> Clock.now() at step A
  |
  +--> Config.current() at step B
  |
  +--> Random.next() at step C
  |
  +--> Config.current() at step D (may differ from B)
  |
  '--> Write decision based on mixed facts
~~~

Better design when the contract needs one snapshot:

~~~text
Request
  |
  +--> read now once
  +--> read Rules snapshot once
  +--> draw random bucket per policy once
  |
  v
Immutable Facts
  |
  v
decide(Facts)        <-- pure, repeatable for comparison
  |
  v
Decision
  |
  v
commit / response    <-- manage I/O, timeouts, retries separately
~~~

Capturing a snapshot ensures consistency **within the decision**, yet does not by itself guarantee:

- Inventory remains sufficient at commit time.
- A promo code has not been deactivated in the database.
- Two requests do not redeem the same single-use code.
- An email is sent exactly once.
- A retry does not create a duplicate transaction.

These concerns require transaction boundaries, optimistic locking, idempotency, or outboxes per business requirements. A pure core separates **rule correctness** from **safe effect execution**.

### Global variables and execution scheduling

`AtomicInteger.incrementAndGet()` prevents lost updates on a counter, yet **does not ensure the value assigned to a request is independent of thread scheduling**. If stable request IDs are needed, obtain them at the boundary or via durable mechanisms before deciding; do not assume atomicity equals determinism.

## 22. Observability, logging, and data design for auditing

Logging and metrics are also observable effects. If a core function logs on every call:

~~~java
// Avoid placing inside a pure core:
// logger.info("Evaluating offer for " + userId);
~~~

re-calling the function to compare, shrinking property-based tests, or memoizing can produce different log counts. Better to:

1. Have the core return a `Decision` carrying reason codes or **necessary** explanatory data.
2. Have the coordinator decide logging/auditing per policy.
3. Have adapters handle correlation IDs, formatting, sampling, and sensitive-data filtering.

~~~text
Pure core:
  decide(Facts) -> Rejected(EXPIRED)

Imperative shell:
  audit.write(requestId, "EXPIRED")
~~~

**Do not stuff all user data into `Decision` merely for convenient logging.** Access control and sensitive-data minimization still apply.

A domain event **constructed as data** can be a pure result; **publishing the event** is a separate effect. Never let caching/memoization decide whether to skip audit obligations.

## 23. When to keep dependencies at the boundary instead of parameterizing everything

If a task's sole job is returning the current time for an API, wrapping `Instant.now()` in a dedicated adapter function makes sense; there is no need to "purify" the concept of "now" by adding layers of types.

Similarly, an email-sending method is effectful by definition. You can extract a **pure email-content builder**, while **sending the email** remains an I/O port.

| Need | What to extract | What need not pretend to be pure |
| --- | --- | --- |
| Send email | Pure subject/body creation from input | Connecting to mail gateway and sending |
| Write database | Compute new state from old state | Transactions, commits, retries |
| Current price | Compute price from policy snapshot | Fetching policy from remote config |
| Random code | Pick rule from random draw | Generating entropy / allocating IDs |
| Report | Compute report data | Writing files or HTTP responses |

The goal is **interfaces with accurate contracts** and **clear boundaries of responsibility**, not reducing occurrences of `new`, `static`, or `void`.

## 24. Common mistakes

| Misconception | Accurate understanding |
| --- | --- |
| "Static functions are pure." | Static methods can still read Clock, global config, or mutate state. |
| "Accepting a Clock via constructor makes the method pure." | Calling `clock.instant()` still depends on source state. |
| "Same seed means every `Random.nextInt` yields the same number." | Same seed reproduces a **sequence**; RNG still has changing state. |
| "A fixed seed is suitable for security tokens." | No; proper cryptographic sources and security design are needed. |
| "Config is constant because it didn't change in tests." | Production can reload; dependencies must still be explicit. |
| "`static final Map` is always immutable." | `final` holds the reference; the Map can be mutable. |
| "Passing a List as a parameter makes the computation pure." | The function can still mutate the List or read one mutated concurrently. |
| "AtomicInteger makes output independent of thread order." | Atomicity does not ensure fixed request-to-number mapping. |
| "A core with snapshots guarantees total system consistency." | Snapshots cover one decision; commits can still conflict. |
| "Injecting mocks makes testing complete." | Independent rule tests and effect/integration tests are both needed. |
| "Reading config in a helper is not a hidden dependency." | Hidden dependencies propagate across call layers. |
| "Memoizing solves nondeterminism." | Caching with keys missing time/rules can return wrong results. |
| "Logging in map/decide doesn't affect purity." | Logging is an observable side effect. |
| "Every function with side effects must be banned." | Systems need effects; the key is boundaries and contracts. |

## 25. Checklist when encountering a hard-to-test function

1. **Can the same inputs give different outputs?** If so, look for hidden dependencies.
2. **Does the function mutate external state or parameters?** Inspect nested mutable objects as well.
3. **Are there default clocks/locales/timezones?** Pass domain-meaningful timestamps and zones as inputs.
4. **Is there a stateful RNG?** Separate the random source from decision logic, and protect cryptographic needs.
5. **Is config read repeatedly?** Use consistent snapshots, versions, and boundary validation.
6. **Is there static/singleton/ThreadLocal state?** Distinguish immutable constants from mutable state.
7. **Are there dependencies via helpers?** Trace the call graph to the leaf sources.
8. **Is the function truly pure when taking value objects?** Check aliasing and deep immutability.
9. **Are before/at/after threshold tests present?** Without relying on `sleep` or lucky randomness.
10. **Does the coordinator have its own failure/side-effect tests?** Including retries, concurrency, and transactions.
11. **Does any data belong to user permissions/context?** Avoid mixing tenants, locales, or policies when caching/logging.
12. **Are correctness boundary conditions documented?** Purity does not replace business correctness.

## 26. Practice exercises

**Exercise 1 — Identifying dependencies.** `isLate(deadline)` calls `Instant.now()`. Identify the hidden parameter and rewrite the signature so the function is pure.

**Exercise 2 — Time boundaries.** Given deadline `2026-12-07T12:00:00Z`, write tests for before, at, and after deadline. Why should tests avoid `Thread.sleep`?

**Exercise 3 — Clock injection.** Compare `expired(Instant expiry, Clock clock)` and `expired(Instant expiry, Instant now)`. Which is purer in its value-parameter contract?

**Exercise 4 — Local calendar date.** Why is `ZoneId` needed when evaluating "expires at the end of Dec 7"? Choose the appropriate Java types.

**Exercise 5 — RNG.** Write `chosen(percent, bucket)` and test 0%, 30%, and 100% thresholds across all buckets 0..99.

**Exercise 6 — Seeded random.** Use `new Random(123L)` twice to produce two sequences; what condition makes them match? What happens if two threads share one RNG in different orders?

**Exercise 7 — RNG state transition.** Explain why `nextBucket(state) -> (bucket, nextState)` is pure whereas `rng.nextInt(100)` is not pure in value style.

**Exercise 8 — Configuration.** Refactor `shippingFeeWrong` (which reads `System.getProperty`) to accept `ShippingPolicy`. Specify tests for below, at, and above threshold.

**Exercise 9 — Torn snapshot.** A service reads v7's fee and v8's threshold. Why can that be business-incorrect? Design a way to obtain a consistent snapshot.

**Exercise 10 — Global counter.** Point out two separate issues with `static int counter++`: state mutation and race conditions. Which issue does `AtomicInteger` solve?

**Exercise 11 — Mutable objects.** Does `record Key(List<String> items)` guarantee an immutable List? What happens if a function takes `Key` while the caller mutates the external List?

**Exercise 12 — Composition.** `f(x)=g(h(x))`, where `h` is pure yet `g` reads a remote flag. Is `f` pure? Refactor to turn the flag into a parameter.

**Exercise 13 — Testing the core.** For `OfferDecisionDemo.decide`, write tests for `EXPIRED`, `BELOW_MINIMUM`, `NOT_SELECTED`, and `Granted`. Why is no real RNG needed?

**Exercise 14 — Testing the shell.** Inject a fixed Clock, seeded Random, and call-counting Supplier. Distinguish what this test proves from core business-rule tests.

**Exercise 15 — TypeScript.** Refactor a function using `Date.now()` and `Math.random()` into one accepting `evaluatedAtMs` and `random01`; validate boundary conditions.

**Exercise 16 — Purity and I/O.** One function builds email content purely; another sends the email over the network. Place them in functional core / imperative shell.

**Exercise 17 — Caching.** Why can memoizing by `orderId` be wrong if the computation also depends on policy revision, time, and tenant? Propose a complete key.

**Exercise 18 — Concurrency.** Two requests both decide validly on a stale inventory snapshot. Is purity of the decision function enough to prevent overselling? What is needed at the write step?

### Reference answers

1. `now` is the hidden input; accept `Instant evaluatedAt`.
2. Use three fixed `Instant`s and comparison per contract; avoid `sleep`, which causes flaky tests.
3. The function taking two `Instant`s is pure; a method reading `Clock` remains a boundary layer even when injected.
4. Calendar date is `LocalDate`, converted from `Instant` using `ZoneId`; local dates can differ across zones.
5. Valid buckets 0..99, selected when `bucket < percent`, ensuring 0/100 boundaries hold.
6. Same seed + same call sequence/order; RNG holds state, and concurrent ordering can vary.
7. State is explicit input/output of the function without external mutation; a `Random` object advances internal state.
8. Construct an immutable policy; test prices below/at/above threshold using fixed data.
9. Capture one consistent policy version at the boundary instead of assembling fields from two revisions.
10. `AtomicInteger` prevents certain update races, yet output still depends on call history/scheduling.
11. Records hold only a final reference; defensive copies and protection for mutable elements are required.
12. No; pass the flag/policy snapshot into `g` and `f`.
13. Construct `Facts` with fixed bucket/timestamp; check `Decision` via `equals`.
14. Verifies orchestration calls dependencies properly; does not prove all core rules.
15. Pass time and random draw as numbers, validate domains, and test exact thresholds.
16. Core computes subject/body; shell calls mail gateway and handles errors/retries.
17. Keys must include every dimension that changes output, protecting authorization and versions.
18. Not enough; transactions, version/inventory checks, or conditional writes are needed.

---

**Takeaway:** A function reading **the clock, an RNG, changing configuration, or global variables** is receiving hidden inputs, even when its signature says nothing about them. To reason functionally, **turn facts affecting the result into explicit values**, keep them immutable within a single decision, and separate data acquisition from computation. `Clock`, `Random`, `ConfigGateway`, and other ports can be injected to ease testing the **coordinator**; the pure core should receive `Instant`, buckets, policy snapshots, and pre-fetched state. Purity makes rules easier to test and compose, yet does not replace security, transactional, concurrency, and effect-management requirements in real systems.
