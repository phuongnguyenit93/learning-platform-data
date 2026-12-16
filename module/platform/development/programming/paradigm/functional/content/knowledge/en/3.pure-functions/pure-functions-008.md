# Side effects from reading changing data and environmental instability

A method that writes no files, calls no mutating APIs, and modifies no variables **can still be impure**. Merely reading the current time, live-reloaded configuration, a database balance, a global variable mutated by another thread, or an external mutable object means **identical explicit arguments can produce different results**. This is an easily overlooked form of environmental dependence: the operation is **read-only**, yet observable results depend on a world that can change.

In **Functional Programming**, reasoning about a function is based not only on "whether it writes data", but also on **whether all information determining the result is present in its inputs**. When a computation takes **immutable values** and does not secretly read external state, we can predict outcomes, test independently, cache validly, and compose safely.

This lesson belongs to the **Purity** chapter of the **FUNCTIONAL_PROGRAMMING** module. The focus is **side effects from reading changing data and environmental instability**: explaining the difference between *read-only* and *pure*, recognizing hidden inputs, designing immutable snapshots at I/O boundaries, and understanding impacts on concurrency, lazy evaluation, caching, and testing. We also see connections to immutable data, higher-order functions, and keeping side effects in an *imperative shell* rather than spreading them across business logic.

Examples use **Java 8 or later**, unless noted otherwise. A standalone runnable program appears in section 8; snippets marked "counterexample" illustrate mistakes rather than recommended implementations.

## Learning objectives

After this lesson, you will be able to:

1. Explain why **reading mutable state** also deprives a computation of purity, even when the read itself does not modify that state.
2. Distinguish **no writes**, **deterministic in one circumstance**, **pure function**, and **referential transparency**.
3. Identify hidden inputs: time, randomness, configuration, static variables, locale, timezone, files, databases, network, and shared memory.
4. Turn environmental data into **explicit parameters**, **immutable value objects**, or **consistent snapshots** created at boundaries.
5. Understand the difference between **atomic/volatile visibility** and **consistency across multiple fields or data sources**.
6. Recognize **time-of-check/time-of-use (TOCTOU)** bugs, stale data, inconsistent repeated reads, and semantic shifts under lazy evaluation.
7. Know when memoization/caching is valid, and why caching a function with hidden inputs risks returning stale results.
8. Write deterministic tests for business logic using `Clock.fixed`, mock data, and controlled snapshots.
9. Balance the need for **fresh data** with the need for **a consistent computation on a single version**.

## 1. Side effects are not only "writing" data

When people say "side effects", learners typically think of:

- Writing files or databases.
- Sending HTTP requests.
- Sending emails or writing logs.
- Mutating global variables or passed-in objects.

Those operations are easy to spot because they **create observable changes** externally. Yet for an expression to be reasoned about as a **pure function**, we must also ensure the computation **does not depend on changes outside its argument list**.

Example:

```java
static boolean expired(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
```

The `expired` method writes nothing. Yet for the same `deadline`, before expiration it returns `false`, and at expiration it returns `true`. Therefore it cannot be treated as a stable mapping:

\[
f:\mathrm{Deadline}\rightarrow\mathrm{Boolean}.
\]

In essence it also needs to know **the current time**:

\[
f:\bigl(\mathrm{Deadline},\mathrm{Now}\bigr)
\rightarrow\mathrm{Boolean}.
\]

A purer version:

```java
static boolean expired(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Identical `deadline` and `now` yield the same value; the real clock is no longer a hidden input of the **computation function**. Reading the clock still has to happen, yet it can sit at the boundary:

```java
java.time.Instant now = clock.instant();
boolean shouldExpire = expired(deadline, now);
```

where `clock` is a time source provided by the orchestration layer.

### 1.1. Distinguishing "read effects" from "write side effects"

Reading configuration may not **cause** an external change, yet it **observes a changing environment**. In functional programming, this is normally treated as an **effectful dependency** because the return value is not fully determined by the inputs listed in the signature.

Hence saying "this function has no side effects because it only SELECTs from the database" is **not enough** to conclude it is pure. A `SELECT` can reflect newly committed records, isolation levels, permissions, timeouts, or connection errors.

### 1.2. "Same output across test runs" is also insufficient

A function reading a global variable that **happened never to change in a test suite** can return identical results across every call. That does not turn the global variable into an **explicit argument**. Proving purity requires examining **dependency paths**, not just observed runs.

## 2. Pure functions, determinism, and referential transparency

To reason accurately, distinguish three related concepts:

**Deterministic:** given a fully specified input state and fixed execution model, the same inputs yield the same result.

**Pure function:** the output of a computation is determined by **its arguments**, and the computation produces no externally observable side effects.

**Referential transparency:** an expression can be **replaced with its value** without altering the observable behavior of the program in an appropriate context.

Within the scope of this lesson, pure functions and referential transparency express closely linked ideas: replacing a call with its result is valid only when the value does not depend on hidden state and the call produces no observable effects.

### 2.1. Expression substitution example

```java
static int square(int x) {
    return x * x;
}
```

In Java's `int` domain, `square(3)` always returns `9` and alters no external state. We can replace:

```java
int a = square(3) + square(3);
```

with:

```java
int a = 9 + 9;
```

without changing behavior. Conversely:

```java
static int next() {
    return sharedCounter.incrementAndGet();
}
```

Here two calls cannot be replaced with the same value. `sharedCounter` is an external variable assumed in the example; each call both **returns a different value** and **mutates state**.

### 2.2. Reading mutable state: a subtler issue

```java
static volatile int currentRate = 10;

static int discountPercent() {
    return currentRate; // Read-only.
}
```

Calling `discountPercent()` today returns `10`; after operations updates `currentRate`, it may return `15`. **There are no writes inside the function**, yet we still cannot replace every call with `10`.

**Conclusion:** "Does not mutate data" is a useful condition, yet **not sufficient** to call a computation pure.

### 2.3. `final` and purity are different

`final` in Java prevents **reassigning the declared variable/field** per language rules. It **does not make the referenced object immutable**:

```java
final java.util.List<Integer> numbers =
        new java.util.ArrayList<>();

numbers.add(1); // Valid; the List object remains mutable.
```

A function receiving a `final List<Integer>` yet reading contents modified externally can still return different results for the same input **reference**.

## 3. Map of common hidden inputs

Some dependencies can hide deep inside libraries or helpers unseen by callers:

| Environmental source | Example | Why results can change | How to control |
|---|---|---|---|
| Wall clock | `Instant.now()`, `LocalDate.now()` | Different call timestamps | Pass `Instant`, inject `Clock` at shell |
| Randomness | `Math.random()`, `Random.nextInt()` | RNG state advances | Pass sample/seed/state or random port |
| Mutable static var | `currentTaxRate`, feature flags | Other threads/admin updates | Snapshots and explicit parameters |
| Mutable objects | `Map`, `List`, objects with setters | Contents change though reference stays same | Immutable value objects, defensive copies |
| Runtime configuration | System properties, config service | Reload/deploy/runtime overrides | Read once at boundary, build `ConfigSnapshot` |
| Default timezone & locale | `ZoneId.systemDefault()`, `Locale.getDefault()` | JVM/host environment differs | Pass `ZoneId`/`Locale` explicitly |
| Files and directories | `Files.readString`/line reads | File changes, deletion, permissions | I/O port, snapshot/pre-read content |
| Database | SELECT, repository queries | Other transactions update rows | Versioned read models / proper transactions |
| External APIs | HTTP GET, DNS, remote flags | Data, latency, network errors | Port and read results at boundary |
| Thread-local/session | User context, request locale | Varies by thread/request | Pass needed info in request values |
| Concurrent collections | Map/queue changing while read | Iteration/observation need not be a snapshot | Consistency/versioning protocol |

Not every API in this table is "forbidden" in software development. They are **things that belong in the right places** for architecture, testing, and error handling.

### 3.1. Reading the same variable name does not mean reading the same value

```text
Time t1: liveConfig.rate = 10
                 |
                 +-- calculation A reads 10

Time t2: admin reloads config, rate = 15
                 |
                 +-- calculation A reads again 15
```

If one request reads config multiple times, it can mix **two versions** inside a single decision. That is a **point-in-time consistency** problem, not merely a standalone "impure function" issue.

## 4. "Read-only" on a mutable reference is not the same as immutable input

Suppose a function counts items:

```java
static int countItems(java.util.List<String> items) {
    return items.size();
}
```

The method does not mutate the list. Yet:

```java
java.util.List<String> cart =
        new java.util.ArrayList<>();

cart.add("book");
System.out.println(countItems(cart)); // 1

cart.add("pen");
System.out.println(countItems(cart)); // 2
```

The `cart` argument is **the same object reference** across both calls, yet the referenced value changed. If program conventions define the input as **the list's contents at call time**, the computation can be understood as pure relative to that **value snapshot**; however, **the API accepts a mutable reference**, so one cannot infer a stable snapshot or safety in concurrent environments.

### 4.1. Reference immutability, shallow immutability, and deep immutability

- **Final reference:** variable cannot be reassigned, yet the underlying object can change.
- **Unmodifiable view:** cannot be mutated through the view, yet the backing source can still change.
- **Shallow copy:** copies container structure, without deep-copying mutable elements.
- **Immutable value object:** key data cannot change after creation; referenced components also need suitable immutability contracts.
- **Deep snapshot:** captures necessary state of child objects down to an appropriate depth.

Example:

```java
java.util.List<String> source =
        new java.util.ArrayList<>();
source.add("A");

java.util.List<String> view =
        java.util.Collections.unmodifiableList(source);

java.util.List<String> copy =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

source.add("B");

System.out.println(view.size()); // 2: view sees source change.
System.out.println(copy.size()); // 1: structure was copied.
```

`String` here is immutable, so a structural copy suffices for the example. With `List<MutableOrder>`, copying the list **still shares the `MutableOrder` instances**; needed fields must be copied or placed into an immutable `OrderSnapshot`.

### 4.2. Copying during concurrent writes also needs a contract

`new ArrayList<>(source)` **does not automatically create an atomic snapshot** if another thread modifies `source` concurrently without proper synchronization. We need a snapshot/lock, versioned data, or a source already immutable **before copying**. Creating another container does not cure races occurring while gathering inputs.

### 4.3. Immutability aids reasoning, not just avoiding setters

When `PricingRules` is an immutable value object, other parts of the system can share it without fear of someone changing rules **mid-calculation**. Another request can use **a new configuration version** without disturbing requests holding the earlier snapshot.

## 5. Reading changing configuration: example of hidden-input leakage

Suppose service fees depend on a rate and a free-shipping threshold, both updatable while the application runs.

```java
// Counterexample: each getter reads mutable global state.
static int basisPoints = 500;
static long freeThresholdCents = 100_000L;

static long feeCents(long subtotalCents) {
    if (subtotalCents >= freeThresholdCents) {
        return 0L;
    }
    return Math.multiplyExact(
            subtotalCents, (long) basisPoints
    ) / 10_000L;
}
```

With the same subtotal, outputs change after the rate or threshold updates. Worse, if the two fields are updated non-atomically, a calculation might observe **the new threshold paired with the old rate**.

### 5.1. Separating config inputs from the algorithm

```java
final class FeeRules {
    final int basisPoints;
    final long freeThresholdCents;

    FeeRules(int bps, long threshold) {
        if (bps < 0 || bps > 10_000 || threshold < 0) {
            throw new IllegalArgumentException("Invalid fee rules");
        }
        this.basisPoints = bps;
        this.freeThresholdCents = threshold;
    }
}

static long feeCents(long subtotal, FeeRules rules) {
    if (subtotal < 0) {
        throw new IllegalArgumentException("Invalid subtotal");
    }
    if (subtotal >= rules.freeThresholdCents) {
        return 0L;
    }
    return Math.multiplyExact(
            subtotal, (long) rules.basisPoints
    ) / 10_000L;
}
```

If `rules` is constructed once and **cannot be modified**, then `feeCents` has clear inputs to compute the fee; it no longer reads global variables as before.

### 5.2. Who is responsible for fetching `FeeRules`?

The orchestration layer (*imperative shell*) can do:

```java
FeeRules snapshot = configProvider.currentRules();
long fee = feeCents(subtotal, snapshot);
```

where `configProvider` is an assumed environmental configuration source. **Calling `currentRules()` remains an environment-dependent read**; we merely **moved it outside the computation core**.

### 5.3. Shared configuration vs. per-request configuration

In a multi-tenant system, at the same instant we may need:

- Each request to use **the configuration chosen for its tenant**.
- All calculations within a request to use **one version**.
- New requests allowed to observe newer versions.

Capturing values once at the boundary helps design a **consistent unit of work**. It does not replace access-control checks or guarantee concurrent transactions pick the right version if the source-reading protocol is undefined.

## 6. Functional core and imperative shell

An organization keeping side-effect boundaries sharp:

```text
             INPUT FROM ENVIRONMENT
         (clock, config, DB, request)
                       |
                       v
                IMPERATIVE SHELL
          read/synchronize/capture snapshot
                       |
           +-----------+-----------+
           | Immutable values       |
           | now, rules, order      |
           +-----------+-----------+
                       |
                       v
                 FUNCTIONAL CORE
            calculate(order, rules, now)
                       |
                       v
               Quote / Decision
                       |
                       v
                IMPERATIVE SHELL
          persist result, send notifications
```

**Functional core** takes resolved data and returns values independent of clocks, globals, or hidden I/O services. **Imperative shell** decides **when to read**, **which records to load**, **how to handle I/O errors**, and **when to publish results**.

### 6.1. Can `Clock` be injected instead of passing `Instant`?

Yes:

```java
final class ExpirationService {
    private final java.time.Clock clock;

    ExpirationService(java.time.Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean expired(java.time.Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

This service is **easy to test** with `Clock.fixed`, yet still reads a time source inside the method; `expired(deadline)` itself is **not a pure function** of `deadline` alone.

For a pure core, pass `Instant now` directly to the decision function. **Dependency injection controls effects**; it does not turn an effect into a pure value by itself.

### 6.2. Do not read the clock multiple times within one decision

```java
// Counterexample: two checks read clock at two instants.
boolean eligible = !clock.instant().isAfter(offerEndsAt);
boolean active = !clock.instant().isBefore(offerStartsAt);
```

If a request spans a time boundary, both expressions can observe **two different instants**. When business logic needs a single logical instant, capture once:

```java
java.time.Instant now = clock.instant();

boolean eligible = !now.isAfter(offerEndsAt);
boolean active = !now.isBefore(offerStartsAt);
```

Application policy determines whether to use **one instant per request** or **a fresh instant per phase**. What matters is making an **explicit choice** rather than depending accidentally on execution speed.

## 7. Freshness and consistency are two distinct goals

Suppose configuration updates mid-calculation:

```text
t0  Request starts, rules version 12
t1  Reads rate from version 12
t2  Admin publishes rules version 13
t3  Reads free threshold from version 13
t4  Computes result mixing two versions
```

Re-reading at `t3` gives **newer** data, yet not necessarily **more consistent** data for the computation.

### 7.1. Per-request snapshot policy

```text
t0  Request reads RulesSnapshot(version=12)
t1  Evaluates condition A with snapshot 12
t2  Admin publishes snapshot 13
t3  Evaluates condition B with snapshot 12
t4  Completes decision for this request
t5  New request reads snapshot 13
```

Here the first request's calculation is **stable under snapshot 12**, while later requests see the update. This is a deliberate design choice.

### 7.2. Snapshots are not always appropriate

Do not capture state once and rely on it forever if the business requires checking **permissions or latest state right before commit**. For example:

- Prices viewed in a cart may differ from confirmed checkout prices.
- Transfer limits must be enforced via transactions/atomic updates, not just a stale snapshot.
- Permissions checked at request start may need **revalidation** before sensitive actions if policies allow instant revocation.

A pure computation core **does not replace** database consistency or concurrent update protocols.

## 8. Standalone Java 8 program: snapshots and pure pricing

The following example combines:

1. Immutable `PricingRules` with a **version**.
2. Immutable `Order` with non-negative subtotal.
3. `price(order, rules, now)` as an **argument-pure computation function**.
4. `LivePricingConfig` publishing the current snapshot via `AtomicReference`.
5. `CheckoutService` reading **rules and time once** at the boundary, then calling the pure core.
6. Testing configuration changes between calls without network, `sleep`, or real threads.

Put the full code in **`PureReadBoundaryDemo.java`**, requiring **Java 8 or later**:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class PureReadBoundaryDemo {
    private PureReadBoundaryDemo() {}

    static final class Order {
        private final long subtotalCents;

        Order(long subtotalCents) {
            if (subtotalCents < 0L) {
                throw new IllegalArgumentException("subtotal < 0");
            }
            this.subtotalCents = subtotalCents;
        }

        long subtotalCents() {
            return subtotalCents;
        }
    }

    static final class PricingRules {
        private final long version;
        private final int basisPoints;
        private final long minimumSubtotalCents;
        private final long maximumDiscountCents;
        private final Instant expiresAt;

        PricingRules(
                long version,
                int basisPoints,
                long minimumSubtotalCents,
                long maximumDiscountCents,
                Instant expiresAt
        ) {
            if (version < 0L
                    || basisPoints < 0 || basisPoints > 10_000
                    || minimumSubtotalCents < 0L
                    || maximumDiscountCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid pricing rules"
                );
            }
            this.version = version;
            this.basisPoints = basisPoints;
            this.minimumSubtotalCents = minimumSubtotalCents;
            this.maximumDiscountCents = maximumDiscountCents;
            this.expiresAt = Objects.requireNonNull(
                    expiresAt, "expiresAt"
            );
        }

        long version() { return version; }
        int basisPoints() { return basisPoints; }
        long minimumSubtotalCents() {
            return minimumSubtotalCents;
        }
        long maximumDiscountCents() {
            return maximumDiscountCents;
        }
        Instant expiresAt() { return expiresAt; }
    }

    static final class Quote {
        private final long rulesVersion;
        private final long discountCents;
        private final long amountDueCents;

        Quote(long rulesVersion,
              long discountCents,
              long amountDueCents) {
            this.rulesVersion = rulesVersion;
            this.discountCents = discountCents;
            this.amountDueCents = amountDueCents;
        }

        long rulesVersion() { return rulesVersion; }
        long discountCents() { return discountCents; }
        long amountDueCents() { return amountDueCents; }
    }

    // Pure core: does not read clock or global configuration.
    static Quote price(
            Order order, PricingRules rules, Instant now
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(now, "now");

        long subtotal = order.subtotalCents();
        boolean eligible =
                !now.isAfter(rules.expiresAt())
                && subtotal >= rules.minimumSubtotalCents();

        long discount = 0L;
        if (eligible) {
            long raw = Math.multiplyExact(
                    subtotal, (long) rules.basisPoints()
            ) / 10_000L;
            discount = Math.min(
                    raw, rules.maximumDiscountCents()
            );
            discount = Math.min(discount, subtotal);
        }

        long due = Math.subtractExact(subtotal, discount);
        return new Quote(rules.version(), discount, due);
    }

    static final class LivePricingConfig {
        private final AtomicReference<PricingRules> current;

        LivePricingConfig(PricingRules initial) {
            current = new AtomicReference<>(
                    Objects.requireNonNull(initial)
            );
        }

        PricingRules snapshot() {
            return current.get(); // Reads environment at boundary.
        }

        void publish(PricingRules next) {
            current.set(Objects.requireNonNull(next));
        }
    }

    static final class CheckoutService {
        private final LivePricingConfig config;
        private final Clock clock;

        CheckoutService(
                LivePricingConfig config, Clock clock
        ) {
            this.config = Objects.requireNonNull(config);
            this.clock = Objects.requireNonNull(clock);
        }

        Quote quote(Order order) {
            PricingRules rules = config.snapshot();
            Instant now = clock.instant();
            return price(order, rules, now);
        }
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        Instant at = Instant.parse("2026-12-01T09:00:00Z");
        Instant ends = Instant.parse("2026-12-31T23:59:59Z");
        Clock fixed = Clock.fixed(at, ZoneOffset.UTC);

        PricingRules v1 = new PricingRules(
                1L, 1_000, 10_000L, 5_000L, ends
        );
        PricingRules v2 = new PricingRules(
                2L, 2_000, 10_000L, 5_000L, ends
        );
        LivePricingConfig live = new LivePricingConfig(v1);
        CheckoutService service = new CheckoutService(live, fixed);
        Order order = new Order(20_000L);

        Quote first = service.quote(order);
        check(first.rulesVersion() == 1L, "Expected v1");
        check(first.discountCents() == 2_000L, "v1 discount");
        check(first.amountDueCents() == 18_000L, "v1 due");

        // Config republished between two service calls.
        live.publish(v2);
        Quote second = service.quote(order);
        check(second.rulesVersion() == 2L, "Expected v2");
        check(second.discountCents() == 4_000L, "v2 discount");
        check(second.amountDueCents() == 16_000L, "v2 due");

        // Same input VALUES => pure core yields identical result.
        Quote repeatV1 = price(order, v1, at);
        check(repeatV1.discountCents() == first.discountCents(),
                "Pure computation should stay stable");
        check(repeatV1.amountDueCents()
                == first.amountDueCents(), "Stable due");

        // Expires right after expiresAt.
        Quote expired = price(
                order, v2, ends.plusNanos(1)
        );
        check(expired.discountCents() == 0L,
                "Offer must expire");

        // Below discount threshold.
        Quote small = price(new Order(5_000L), v2, at);
        check(small.amountDueCents() == 5_000L,
                "Below threshold");

        System.out.println("Pure read boundary checks passed");
    }
}
```

### 8.1. Where do effects still live?

- `LivePricingConfig.snapshot()` reads a **mutable configuration reference**.
- `LivePricingConfig.publish(...)` updates that reference.
- `CheckoutService.quote(...)` reads the snapshot and `clock.instant()`, so **the service is not a pure function of `order` alone**.
- `price(order,rules,now)` reads only **resolved input values** and returns a fresh `Quote`; this is the **functional core**.

### 8.2. Why is `AtomicReference` useful?

When configuration is a **complete immutable object**, updating with `current.set(next)` and reading with `current.get()` ensures a request observes **one snapshot reference**—either v1 or v2—instead of reading partially updated fields on a single object.

This only ensures consistency **for that single snapshot published through that reference**. It **does not automatically create a synchronized snapshot** across databases, clocks, other caches, or multiple unrelated `AtomicReference`s.

### 8.3. Money arithmetic and overflow limits

`Math.multiplyExact` throws when the intermediate product `subtotal × basisPoints` exceeds `long`, even if the quotient after division would fit. The example is a small model focusing on purity and snapshots, not a complete monetary library. Real systems may need `BigInteger`, `BigDecimal`, and explicit rounding/error policies.

### 8.4. Versioned snapshots explain results

`Quote.rulesVersion()` records **which rule version was used**. When investigating "why did two identical orders get different discounts?", that field separates **algorithm bugs** from **policy changes**. Still, a version only helps if snapshot publication ties versions cleanly to contents and storage/retrieval supports auditing.

## 9. `volatile`, atomicity, and consistency are not the same concept

A common cause of reading changing data is **multithreading**. Java offers `volatile`, `synchronized`, and `AtomicReference`, yet each solves **a different part** of the problem.

### 9.1. `volatile` guarantees update visibility, not multi-field atomicity

Example:

```java
final class MutableRules {
    volatile int discountBasisPoints = 1_000;
    volatile long maximumDiscountCents = 5_000L;
}
```

If an admin thread updates:

```java
rules.discountBasisPoints = 2_000;
rules.maximumDiscountCents = 10_000L;
```

and a pricing thread reads both fields:

```java
int rate = rules.discountBasisPoints;
long cap = rules.maximumDiscountCents;
```

then `rate` and `cap` can come from **two different points in time**. `volatile` provides visibility/happens-before guarantees for **individual accesses**, not an atomic transaction across **the pair of values**.

### 9.2. Capturing an immutable object published as a whole

Instead of mutating multiple fields on one object:

```java
final class RulesVersion {
    final long version;
    final int rate;
    final long cap;

    RulesVersion(long version, int rate, long cap) {
        this.version = version;
        this.rate = rate;
        this.cap = cap;
    }
}

java.util.concurrent.atomic.AtomicReference<RulesVersion> current =
        new java.util.concurrent.atomic.AtomicReference<>(
                new RulesVersion(1L, 1_000, 5_000L)
        );

RulesVersion snapshot = current.get();
int rate = snapshot.rate;
long cap = snapshot.cap;
```

Assuming the object is **fully constructed before publication**, fields are `final`, and no mutable components are altered afterward, a single `get()` returns a **stable reference to one consistent version's dataset**.

This does not depend on whether another thread calls `current.set(new RulesVersion(...))` after the `get()`: it swaps in a **new reference** for later requests without altering the old snapshot.

### 9.3. Reading twice from AtomicReference still reads two potentially different versions

```java
int rate = current.get().rate;

// Another thread can publish a new snapshot here.

long cap = current.get().cap;
```

Two `get()` calls are **two live state reads**. One cannot infer consistency of `(rate,cap)`. To observe a single version, read **once into a local variable** and access fields from that variable.

### 9.4. Atomicity of one value does not create a multi-resource transaction

Suppose prices live in a database, promotions in a config service, and exchange rates in a cache. Each source may serve an atomic value individually, yet combining all three **does not automatically yield a point-in-time consistent snapshot**. Cross-source consistency requires a contract:

- A transaction or monolithically published read model.
- A shared **version token** or equivalent snapshot mechanism.
- A policy accepting bounded clock/data skew.
- Revalidation before commit, if business rules demand it.

**Passing data via parameters makes the core testable, yet snapshot validity must be guaranteed by the shell.**

## 10. TOCTOU: checking on stale data, acting on new data

**Time-of-check/time-of-use (TOCTOU)** is a class of bugs occurring when state can change **between checking a condition** and **performing the action**.

Example:

```text
T1: Check availableBalance >= 100
T2: Another request withdraws 80
T3: Current request still transfers 100 based on old balance
```

If two requests run concurrently, checking with a pure function:

```java
static boolean canWithdraw(long available, long requested) {
    return requested >= 0 && available >= requested;
}
```

is **accurate for the two numbers passed**, yet **insufficient** to ensure the subsequent withdrawal is valid under the new state.

### 10.1. Two independent goals

1. **Decision purity:** same balance/request data → same result.
2. **Action atomicity:** checking and updating state protected by transactions, compare-and-set, locks, or an appropriate mechanism.

Never confuse "deterministic logic" with "race-free workflow".

### 10.2. Versioned update example

A repository can expose a contract like:

```java
interface AccountRepository {
    AccountSnapshot read(String id);

    boolean tryWithdraw(
            String id,
            long expectedVersion,
            long requestedCents
    );
}
```

`AccountSnapshot` is a hypothetical value object containing `balance` and `version`. The core checks conditions on the snapshot; the adapter must guarantee `tryWithdraw` **executes atomically** or fails if the version changed (plus checking balance constraints as needed). On failure, the shell can re-read and decide whether to retry per policy.

The **version check** itself must execute atomically in storage; checking `version` separately before issuing an `UPDATE` does not protect against TOCTOU.

### 10.3. Checking existence before opening a file

```java
// Counterexample of a safety assumption:
if (java.nio.file.Files.exists(path)) {
    // Between the two operations, the file could be deleted or replaced.
    byte[] bytes = java.nio.file.Files.readAllBytes(path);
}
```

Checking `exists` does not guarantee the subsequent read succeeds or reads **the same file object**. Handle errors on open/read directly, and when security against symlinks/races matters, choose appropriate file APIs and protocols rather than adding a pre-check.

### 10.4. Do not turn "consistent snapshot" into "trust data forever"

A snapshot is an **observation at a logical instant**, not a promise that data remains true indefinitely into the future. Before any sensitive follow-up action, determine **whether revalidation, transactions, or idempotency are required**.

## 11. Current time, timezones, and default locales

Time is an obvious case because changes occur **even when no thread in the application writes anything**.

### 11.1. `Instant.now()` depends on the clock

```java
static boolean isDue(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
```

The function has one hidden input: `now`. Pure version:

```java
static boolean isDue(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

In unit tests, pass before/at/after timestamps; no `Thread.sleep` or waiting on system time is needed.

### 11.2. `Clock.fixed` controls only reads going through that Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Instant now = fixed.instant();
System.out.println(now);
// 2026-12-01T09:00:00Z
```

If the core calls `Instant.now()` directly instead of `clock.instant()`, the fixed clock **has no effect**. Dependency injection helps only when **all time reads within the controlled scope actually use that dependency**.

### 11.3. The same instant can be two different local dates

```java
import java.time.Instant;
import java.time.ZoneId;

Instant moment = Instant.parse("2026-12-01T17:30:00Z");

java.time.LocalDate inUtc =
        moment.atZone(ZoneId.of("UTC")).toLocalDate();
java.time.LocalDate inVietnam =
        moment.atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
                .toLocalDate();

System.out.println(inUtc);     // 2026-12-01
System.out.println(inVietnam); // 2026-12-02
```

A function checking "still on the registration day?" should accept the **business `ZoneId`**, rather than defaulting to `ZoneId.systemDefault()`. A single hour can shift calendar dates across regions, and DST zones even have calendar days shorter or longer than 24 hours.

### 11.4. `Locale.getDefault()` is also a hidden input

```java
import java.text.NumberFormat;
import java.util.Locale;

String a = NumberFormat.getNumberInstance(Locale.US)
        .format(1234.5);

String b = NumberFormat.getNumberInstance(Locale.GERMANY)
        .format(1234.5);
```

Both strings can use different decimal/grouping separators. If code calls `NumberFormat.getInstance()` using the default locale, outputs can differ between CI environments and user machines, or if default locale changes at runtime.

Passing `Locale` as an input gives formatting functions a clear contract. When exact matches across runtime versions are required, also account for CLDR/formatting rules and library versions; explicit inputs **do not freeze all platform data tables**.

## 12. Randomness: hidden state of generators

A PRNG can be completely **deterministic given its seed and state**, yet an API like:

```java
static int pick(java.util.Random random) {
    return random.nextInt(100);
}
```

is **not pure with respect to the `random` reference**: each call mutates internal state of the same instance. The same reference can yield different outputs.

### 12.1. Passing the sample into the pure core

```java
static String chooseVariant(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("draw out of domain");
    }
    return draw < 50 ? "A" : "B";
}
```

The shell draws `draw` from `Random` or an injected source and passes it to `chooseVariant`. The core receives only **an explicit value**.

### 12.2. Seed reproducibility is not enough for parallel execution

```java
java.util.Random r1 = new java.util.Random(1234L);
java.util.Random r2 = new java.util.Random(1234L);

for (int i = 0; i < 10; i++) {
    if (r1.nextInt() != r2.nextInt()) {
        throw new AssertionError("Expected same sequence");
    }
}
```

Two PRNGs with the same seed and **same call sequence** yield reproducible results under `Random`'s contract. Yet if multiple workers share one RNG, which element consumes which draw depends on scheduling. To guarantee **same element → same sample** in parallel processing, use a **per-work-unit seed/state rule** or suitable generation model, not a single shared seed.

### 12.3. State passing turns PRNG models into explicit computations

In FP, a number generator can be modeled as:

\[
\operatorname{next}:
\mathrm{RngState}
\rightarrow(\mathrm{Value},\mathrm{RngState}').
\]

We pass `nextState` from one step's output to the next step. Identical input state produces the same output pair without mutating external object state. This is close to the **State** perspective in functional programming.

**Never use homemade PRNGs for security.** Tokens, OTPs, keys, and nonces need unpredictable sources like `SecureRandom` and dedicated security design. Fixed seeds for tests/simulations must never enter production secret generation.

## 13. Process environment: system properties, environment variables, and defaults

Even without files or databases, a computation can read **JVM/OS state**:

```java
static String activeRegion() {
    return System.getProperty("app.region", "unknown");
}
```

System properties can change via `System.setProperty` within the same JVM. Given identical arguments (none), `activeRegion()` can return different outputs. For OS environment variables via `System.getenv`, updates and visibility follow different rules tied to process startup; the common point is **values are not represented as function arguments**.

### 13.1. Read at startup or read per request?

Both policies can be valid:

**Configuration fixed for process lifetime:**

```java
String region = System.getProperty("app.region", "unknown");
AppConfig config = new AppConfig(region);
```

**Configuration reloaded per request:**

```java
AppConfig config = configProvider.snapshotFor(tenantId);
```

`AppConfig`/`configProvider` are illustrative types. Choose based on requirements: is hot reload needed? Should all requests share one version? Which fields are security-sensitive? If changing config alters behavior, define **the unit of consistency**.

### 13.2. Charsets, locales, and timezones need policies

When formatting or parsing data, these defaults can affect outcomes:

- Default charset when code omits encoding.
- Default locale when formatting numbers, dates, or casing by language rules.
- Default timezone when converting instants to local dates/times.
- Process system properties / feature flags.

When data must stay consistent across environments, pass them as **parameters or immutable configuration**:

```java
byte[] bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8
);
```

Specifying charsets explicitly avoids relying on `Charset.defaultCharset()`. That does not mean applications must re-implement locale/timezone rules themselves; rather, **libraries/versions** and guarantee scopes must be stated.

## 14. Files, databases, and HTTP GET: reading without writing is still effectful

Reads outside the process bring additional factors:

1. **Values** can change between two reads.
2. **I/O** can fail, time out, or be denied.
3. **Read ordering** can affect snapshots and outcomes.
4. **Performance** depends on network/disk/caches.

```java
interface ProductRepository {
    java.util.Optional<ProductSnapshot> read(String id);
}
```

Even though the method only says `read`, the same `id` can return a new price or error next time. It is an **I/O port**, not a pure function `String → Optional<ProductSnapshot>` across the application lifecycle.

### 14.1. Fetch I/O results first, then compute with the pure core

```java
ProductSnapshot product = repository.read(productId)
        .orElseThrow(() ->
                new IllegalArgumentException("Missing product"));

DiscountRules rules = configProvider.snapshot();
Instant now = clock.instant();

Quote quote = quoteProduct(product, rules, now);
```

Here `ProductSnapshot`, `DiscountRules`, and `quoteProduct` are hypothetical components. **I/O calls sit at the boundary**, while the calculation function receives only resolved values.

### 14.2. Database isolation levels determine what is observed

For instance, the same transaction can read a record twice and see two different values depending on the **database engine, isolation level, and query form**. Never assume "every SELECT in a transaction shares the same snapshot".

If aggregating multiple records requires a **consistent snapshot**, use appropriate database features such as transaction isolation or snapshot reads per the concrete contract. Across distributed sources, a single database transaction does not span everything automatically.

### 14.3. HTTP GET does not mean "pure" either

Under HTTP standards, GET aims to be **safe** regarding client-intended resource mutations, yet can still read fresh data, pass through caches, write logs, or depend on permissions. "A GET request does not intend to update resources" differs from "calling GET yields identical outputs forever".

To test logic, mock/fake HTTP ports can supply fixed data; contract/integration tests verify real adapters. Never use fakes to claim external services are always consistent.

### 14.4. Do not mask I/O errors as "absent value"

```java
// Counterexample: database timeout misinterpreted as missing product.
try {
    return repository.read(productId);
} catch (RuntimeException ignored) {
    return java.util.Optional.empty();
}
```

`Optional.empty()` should represent **not found** when that is the contract. Connection errors, denied permissions, and parse failures must be reported accurately via controlled exceptions or `Result<Value,Error>`.

## 15. Lazy evaluation: reading environment state can be deferred

A subtle bug happens when refactoring from **eager** evaluation to **lazy** evaluation. Two seemingly equivalent expressions read live state at **different times**.

### 15.1. Closures capture references, not deep snapshots

```java
final class MutableCounter {
    int value;
}

MutableCounter counter = new MutableCounter();
counter.value = 10;

java.util.function.IntSupplier supplier =
        () -> counter.value;

counter.value = 20;
System.out.println(supplier.getAsInt()); // 20
```

The local variable `counter` captured is effectively final, yet **the `value` field remains mutable**. The lambda reads the field when `getAsInt()` is called.

To capture a snapshot at creation time:

```java
final int capturedValue = counter.value;
java.util.function.IntSupplier stable =
        () -> capturedValue;

counter.value = 30;
System.out.println(stable.getAsInt()); // 20
```

`20` was captured before the field changed to `30`. Both forms have **different observable semantics**; do not interchange them casually.

### 15.2. Lazy intermediate Streams and mutated state

```java
java.util.List<Integer> values =
        java.util.Arrays.asList(1, 2, 3);

final int[] threshold = { 1 };

java.util.stream.Stream<Integer> pipeline =
        values.stream().filter(x -> x > threshold[0]);

threshold[0] = 2;

long count = pipeline.count();
System.out.println(count); // 1: only element 3 exceeds 2.
```

Here `Arrays.asList` is not mutated, and `filter` evaluates the condition when the pipeline is consumed. Someone thinking `threshold` was "frozen" when constructing the Stream will predict the wrong result.

**Do not write logic depending on changing `threshold` mid-pipeline:** side effects and concurrency make behavior nondeterministic and violate Stream stateless/non-interfering assumptions.

### 15.3. Materialization establishes a data-capture point

```java
java.util.List<Integer> snapshot = values.stream()
        .filter(x -> x > threshold[0])
        .collect(java.util.stream.Collectors.toList());
```

When `collect` completes, the list holds **the values selected** during execution. If `threshold` changes **after `collect`**, the list contents **do not re-filter themselves**. An unconsumed lazy pipeline behaves differently.

Materialization marks **when the result is created**, yet does not ensure a consistent snapshot if inputs or `threshold` are mutated **concurrently during `collect`**.

## 16. Higher-order functions and callbacks: purity does not follow types

Java has types like `Function<T,R>`, `Predicate<T>`, and `Supplier<T>`. They express **call shape**, not whether a function reads external state.

```java
java.util.function.Function<Integer, Integer> pure =
        x -> x * 2;

java.util.function.Function<Integer, Integer> readsGlobal =
        x -> x + globalOffset;
```

`globalOffset` here is an assumed mutable variable outside the lambda. Both fit the same functional interface; only the first callback is a transformation determined **solely by `x`** in the example.

### 16.1. Higher-order functions must specify callback contracts

Example:

```java
static int applyTwice(
        java.util.function.IntUnaryOperator operation,
        int value
) {
    return operation.applyAsInt(
            operation.applyAsInt(value)
    );
}
```

If the callback is pure, reasoning about `applyTwice` is straightforward:

\[
\operatorname{applyTwice}(f,x)=f(f(x)).
\]

If the callback reads time, randomness, or updates a counter, the two calls can **differ** and cause side effects. A generic functional interface itself **never guarantees** the callback is safe to cache, parallelize, or re-invoke.

### 16.2. A Supplier reading config "on demand" vs. a value snapshot

```java
java.util.function.Supplier<PricingRules> liveRules =
        config::snapshot;

PricingRules fixedRules = config.snapshot();
java.util.function.Supplier<PricingRules> fixed =
        () -> fixedRules;
```

where `config` is `LivePricingConfig` from section 8. `liveRules.get()` can observe new versions; `fixed.get()` returns the same captured immutable reference. Both have type `Supplier<PricingRules>`, yet **their read-timing contracts differ completely**.

When designing APIs, state clearly whether a **live view** or a **fixed snapshot** is expected. Avoid vague names like `getRules` that force readers to guess.

### 16.3. Calling callbacks multiple times is not semantically free

An optimization like "run predicate first, then run mapper twice on matching items" is equivalent to the original pipeline only if **the mapper satisfies purity and cost assumptions**. For a mapper calling a remote service, two calls might read two different versions or double load and errors.

Principle: **changing evaluation counts or timing is safe only when the contract permits it**.

## 17. Parallel processing makes live-state dependencies harder to predict

When multiple workers read shared mutable configuration while it updates, outputs can depend on **thread scheduling**:

```java
// Counterexample with shared mutable config:
long sum = orders.parallelStream()
        .mapToLong(order ->
                calculateWithLiveRules(order, liveConfig))
        .sum();
```

`orders` is a collection of orders; `calculateWithLiveRules` and `liveConfig` are assumed application components. If each callback reads current rules independently, orders in the same batch can use **different versions**.

### 17.1. Capture one snapshot for the batch

```java
PricingRules rules = liveConfig.snapshot();
Instant now = clock.instant();

long total = orders.parallelStream()
        .mapToLong(order ->
                price(order, rules, now).amountDueCents())
        .reduce(0L, Math::addExact);
```

With immutable `Order`s, one immutable `PricingRules`, and one `now`, callbacks **need not read live state**. They can be evaluated data-independently.

The reduction still requires checking:

- `Math.addExact` can throw overflow depending on partial sums; in the domain of **non-negative numbers whose total fits in `long`**, every grouping of non-negative parts avoids overflow.
- Source `orders` is not mutated concurrently.
- `price` can throw if a product exceeds `long`; exceptions must be handled per contract.
- No hidden I/O inside callbacks.

### 17.2. Sharing a snapshot does not make an entire batch "transactional"

A batch can compute under version 12 and write results to the database when external state has already moved to version 13. If the business requires **consistent computation and commit**, enforce **write conditions, version checks, or transactions**, rather than relying solely on capturing an in-memory config object.

### 17.3. Thread-safe collections are not immutable snapshots

`ConcurrentHashMap` supports concurrent operations under its own contract, yet iterating over it while writes occur can observe a set of values **that never existed together at any single logical instant**. To build a report "as of time T", use an appropriate snapshot/version mechanism, not simply swapping `HashMap` for a concurrent collection.

## 18. Memoization and caching: hidden environment reads leave cache keys incomplete

**Memoization** stores computation results by **input**, returning the cached result on repeat inputs. For pure functions, the idea is clear:

\[
f(x)=y
\quad\Rightarrow\quad
\text{subsequent calls with }x\text{ can reuse }y.
\]

Yet if the result actually depends on `x` **and** changing configuration:

\[
f(x,\mathrm{rulesVersion})=y,
\]

then caching by `x` alone uses an **incomplete key**.

### 18.1. Counterexample: caching by product ID alone

```java
java.util.Map<String, Long> cachedPrices =
        new java.util.HashMap<>();

// Conceptual counterexample:
// cachedPrices.computeIfAbsent(productId,
//         id -> livePricingService.priceNow(id));
```

On the first call, product `P` gets its version 1 price. After policy changes to version 2, the cache can still return the version 1 price because **`productId` did not change**.

Returning a cached price can be a **valid policy** if the business permits TTL or stale-while-revalidate, yet it must be **explicitly specified**. It is no longer pure substitution based on complete inputs.

### 18.2. Including version in the key

```java
final class PriceKey {
    final String productId;
    final long rulesVersion;

    PriceKey(String productId, long rulesVersion) {
        this.productId = java.util.Objects.requireNonNull(productId);
        this.rulesVersion = rulesVersion;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PriceKey)) return false;
        PriceKey key = (PriceKey) other;
        return rulesVersion == key.rulesVersion
                && productId.equals(key.productId);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(productId, rulesVersion);
    }
}
```

With a cache keyed by `PriceKey(productId, rulesVersion)`, rule versions are separated. Yet this is **still insufficient** if prices also depend on time, inventory, user permissions, region, or product data version. Cache keys must reflect **every factor affecting the result that the contract distinguishes**.

### 18.3. TTL does not restore purity

TTL limits how long stale values persist, yet the result still depends on **when the cache entry was populated and when it expires**. "Value refreshed every 60 seconds" is a **dynamic cache contract**, not a pure function of product ID alone.

### 18.4. Cache input data in the shell, cache computations in the core

A clearer boundary:

```text
shell: read ProductSnapshot(version=7)
shell: read PricingRules(version=12)
shell: read Instant now

core: price(productSnapshot, pricingRules, now)

optional cache:
    key = (productVersion, rulesVersion, relevantTimeBucket, ...)
```

If caching is unneeded, do not invent complex invalidation just to call code "functional". If needed, explicitly specify **freshness, cache keys, invalidation, and version consistency**.

## 19. Exceptional outcomes and read errors are also observable behavior

A function querying a database has not only **returned data**, but can also:

- Throw a timeout exception.
- Be denied read access.
- Return missing or malformed data.
- Hit a transient network failure.
- Read a record whose version is already stale.

Example:

```java
java.util.Optional<ProductSnapshot> result =
        repository.read(productId);
```

`Optional.empty()` can represent **not found**. It cannot distinguish a **connection failure** from a **locked record**. Moving I/O to the shell also requires preserving **failure semantics**, never silently replacing all errors with a default.

### 19.1. Labeled result types

A simple model:

```java
enum LookupError {
    NOT_FOUND,
    PERMISSION_DENIED,
    SERVICE_UNAVAILABLE
}

// Conceptual signature; Result is an application-defined
// domain type, not part of standard Java 8.
// Result<ProductSnapshot, LookupError> lookup(String productId);
```

Once the shell converts the I/O response into a `Result` carrying **value/error as data**, the core can handle that outcome with pure functions:

```text
Result<Price, LookupError>
         |
         v
pure decision:
    Success -> compute quote
    NotFound -> return appropriate message
    PermissionDenied -> reject
    ServiceUnavailable -> decide retry/fallback
```

**Note:** a "retry decision" can be pure data; the actual actions to **wait, re-call APIs, and log** remain side effects in the shell.

### 19.2. Can a pure function throw exceptions?

Under a pragmatic definition, a **side-effect-free** computation may throw **an exception determined by its inputs** (e.g., `IllegalArgumentException` on negative subtotal). However, if the entire outcome should be a **single composable value**, `Result` or `Either` can replace exceptional control flow.

An important distinction:

- `parse("abc")` is always invalid under the same parse rule → **input-dependent** error.
- `repository.read("P")` succeeds today and times out later → **environment-dependent** error.

Never use a blanket label "can throw" to ignore this difference.

### 19.3. Failures can occur after side effects already took place

If an HTTP POST times out, the receiver **may already have processed the request**. Extracting a pure core does not guarantee exactly-once I/O delivery. For critical operations, the shell needs proper retry, idempotency, and reconciliation protocols.

## 20. Levels of "equivalence" when moving reads to the boundary

Moving a configuration read from deep inside a function to the start of a request generally makes code clearer, yet **can alter semantics** if the application previously intended live data per step.

Compare:

```java
// A: read rules on each computation.
long first = calculate(orderA, config.snapshot());
long second = calculate(orderB, config.snapshot());
```

with:

```java
// B: share the same snapshot.
PricingRules rules = config.snapshot();
long first = calculate(orderA, rules);
long second = calculate(orderB, rules);
```

`calculate` is an assumed pure business function. Version A can observe **two rule versions**, whereas version B picks **one**.

### 20.1. Define the unit of consistency

Depending on requirements, valid choices include:

- **One snapshot per calculation:** each order uses one rule version, though two orders in a batch may differ.
- **One snapshot per request:** all decisions in the same request share one version.
- **One snapshot per batch:** an entire report batch uses a consistent policy.
- **Fresh read right before commit:** revalidate or use a transaction in critical execution steps.

This is a **product and systems decision**, not a universal rule saying "always read once" in every context.

### 20.2. Return values differ from observable state

A refactor can yield the exact same number while:

- Making fewer database calls.
- Logging in a different order.
- Reading config at a different time.
- Returning a different error if a read fails.

If those actions are part of the **observation contract**, comparing return values alone is insufficient. To test properly, choose the equivalence relation: **pure values** or **all external interactions**.

### 20.3. Tests should pin both versions and timestamps

Pricing example:

```text
Given: orderSubtotal = 20,000
And:   rulesVersion = 1, discountRate = 10%
And:   now = 2026-12-01T09:00:00Z
When:  price(order, rules, now)
Then:  discount = 2,000
And:   due = 18,000
```

If another test verifies that the service **reads new versions**, build a fake config with explicit behavior and test the shell separately. Do not make a single test both prove the algorithm and depend on live config updates.

## 21. Designing deterministic tests for changing data

A solid test suite should have **two tiers**:

**Tier 1 — Pure core:**

- Provide a versioned `PricingRules`, a fixed `Instant`, and an immutable `Order`.
- Verify calculated outputs and boundary values.
- Verify same inputs yield same outputs (or same deterministic error types).
- Verify output does not mutate inputs.

**Tier 2 — Imperative shell:**

- Fake config sources, clocks, repositories, and gateways as needed.
- Verify **reading exactly one snapshot** within the defined business scope.
- Verify **result version** matches the captured snapshot version.
- Verify I/O operations occur at the right times, counts, and error policies.
- Verify that changing the source between requests causes the next request to receive the new version.

### 21.1. Testing time boundaries without sleep

```java
Instant deadline = Instant.parse(
        "2026-12-31T23:59:59Z"
);

Instant before = deadline.minusNanos(1);
Instant exact = deadline;
Instant after = deadline.plusNanos(1);

// Suppose the rule is "expires after deadline":
boolean isExpiredBefore = before.isAfter(deadline);
boolean isExpiredExact = exact.isAfter(deadline);
boolean isExpiredAfter = after.isAfter(deadline);

if (isExpiredBefore || isExpiredExact || !isExpiredAfter) {
    throw new AssertionError("Deadline boundary error");
}
```

This is illustrative code inside a Java method. No `Thread.sleep` needed: three cases are represented directly via `Instant` values.

### 21.2. Testing version stability in the core

Using `price` from `PureReadBoundaryDemo`:

```java
Quote beforeUpdate = price(order, v1, at);
live.publish(v2);
Quote afterUpdate = price(order, v1, at);

if (beforeUpdate.discountCents()
        != afterUpdate.discountCents()) {
    throw new AssertionError("Core read live environment");
}
```

Here `order`, `v1`, `v2`, `at`, and `live` are constructed as in the complete example in section 8. Changing `live` must not affect calculations using **an explicitly passed `v1`**.

### 21.3. Testing fake sources that change between reads

A fake can return version 1 then version 2 sequentially:

```java
final class SequenceRules {
    private final PricingRules first;
    private final PricingRules second;
    private int reads;

    SequenceRules(PricingRules first, PricingRules second) {
        this.first = first;
        this.second = second;
    }

    PricingRules snapshot() {
        reads++;
        return reads == 1 ? first : second;
    }

    int reads() { return reads; }
}
```

**Shell tests** can verify that an operation requiring **one snapshot** calls `snapshot()` only once. This tests the **orchestration contract**, not a proof that the real database adapter always returns atomic snapshots.

### 21.4. Property-based testing

Properties verifiable across many generated inputs:

- Holding `order/rules/now` constant, `price` preserves **discount, due, version**.
- With non-negative `subtotal` and non-overflowing arithmetic, `0 ≤ discount ≤ subtotal`.
- With rate 0, discount equals 0.
- If `now` is after `expiresAt`, discount equals 0.
- If `subtotal` is below threshold, discount equals 0.
- If config changes **after** a snapshot was captured, computation on the old snapshot stays unchanged.
- A layer receiving a snapshot from outside **never mutates the snapshot** during processing.

A few sample cases do not prove these properties for all inputs; combine **property tests**, boundary tests, and numeric-domain reasoning.

### 21.5. Testing races without relying on luck

Do not write:

```java
// Counterexample:
// Thread.sleep(100);
// assertEquals(2, config.currentVersion());
```

and claim concurrency is verified. Tests can use `CountDownLatch`, `CyclicBarrier`, or test-coordination hooks to create **the exact event interleaving** under test. Still, such tools do not replace proofs of memory visibility/atomicity or database transactions.

A simple way to test atomic snapshot objects is **using versions with linked value pairs** (e.g., version 1 → rate 100/cap 1000; version 2 → rate 200/cap 2000), and verifying readers never observe a mismatched pair from two different versions when accessing via **one snapshot reference**. No `Thread.sleep` needed hoping to hit an interleaving.

## 22. Balancing freshness, memory, and performance

Taking snapshots is not free:

- If snapshots are huge, repeated deep copies consume memory and CPU.
- If config changes continuously, caching too long serves overly stale data.
- If requests are long-lived, an early snapshot can be outdated by the final step.
- If a transaction spans multiple sources, manual capturing may provide insufficient consistency.

### 22.1. A practical classification

| Data | Commonly considered policy | Why |
| --- | --- | --- |
| Tax/discount table for a quote | Versioned snapshot per quote | Easy to explain and audit |
| Inventory price at purchase confirmation | Re-check / transaction at commit | Avoids acting on overly stale data |
| Sensitive access permissions | Revalidate at critical execution step | Prevents TOCTOU and honors revocation |
| System time for a decision | One `Instant` per decision unit | Avoids self-contradiction across deadlines |
| User A/B test assignment | Deterministic by user key or persisted assignment | Avoids flipping buckets per-request via RNG |
| Batch analytics | Snapshot data/versions per batch | Reproducible report comparisons |
| Live status monitoring | Explicit live updates over time | Goal is live observation, not a frozen snapshot |

These are design heuristics, not universal guarantees for every domain. Financial, security, or distributed systems carry specific constraints needing tailored transaction/consistency models.

### 22.2. Immutable snapshots can be shared instead of copied every time

In section 8, `AtomicReference<PricingRules>` points to an **immutable object**. Many requests can hold the same reference to version 1 **without copying its fields**, provided it cannot be mutated after publication. That is the benefit of immutable data and **structural sharing** in appropriate data models.

Do not conclude immutability has zero cost; allocating new versions, retaining older referenced versions, and memory access still carry overhead.

### 22.3. Do not benchmark purity from a single run

Reducing config reads or snapshot allocations can improve performance, yet Java also involves JIT, GC, contention, and I/O latency. When performance genuinely matters, measure:

- Source read counts and per-read latency.
- Allocation rate, retained heap, and GC pauses.
- Cache hit/miss ratios and staleness duration.
- Contention on synchronization primitives.
- End-to-end percentile latency and output consistency.

**Purity and correctness are design contracts; performance must be measured under representative conditions.**

## 23. Common mistakes and misconceptions

| Misconception | Why it is inaccurate | Better reasoning / alternative |
|---|---|---|
| "Read-only functions are pure" | Read data can change outside the function signature | Inspect read sources and pass values as inputs |
| "`final` variable means immutable object" | `final` does not freeze contents of mutable objects | Use immutable value objects and proper defensive copies |
| "`volatile` makes multiple fields consistent" | Guarantees per-read visibility, not a multi-field transaction | Publish an immutable snapshot through one reference |
| "Calling `AtomicReference.get()` twice sees one version" | Another thread can update between calls | Read once into a local variable and use that snapshot |
| "`Collections.unmodifiableList` is a snapshot" | It may only wrap a mutable backing source | Copy structure when source is stable; check deep immutability |
| "Caching by ID works for all prices" | Prices also depend on config, time, and other data | Include required versions/inputs in cache keys |
| "Injecting `Clock` makes the function pure" | Method can still read a mutable clock at call time | Read `Clock` in shell, pass `Instant` to core |
| "Fixed seed makes parallel random reproducible" | Worker order consuming samples can vary | Define per-work-unit state or seeds |
| "Lambda capturing a `final` variable is immutable" | Final reference can point to a mutable object | Capture an immutable value or snapshot |
| "SELECT/HTTP GET has no side effects so it is pure" | Remote state, timeouts, and errors vary | Use I/O ports, turn read results into data |
| "Lazy Streams use config from pipeline creation time" | Callbacks may read live config at terminal consumption | Snapshot first, capture immutable values |
| "Taking a snapshot solves TOCTOU" | State at commit time may have changed | Revalidate/transact/CAS per contract |
| "`ConcurrentHashMap` gives a consistent snapshot" | Concurrent iteration is not a global point-in-time snapshot | Use dedicated snapshot/version protocols |
| "Passing tests mean the function is deterministic" | External sources may simply not have changed during tests | Analyze dependencies and simulate changes |
| "Returning `Optional.empty()` on read error is safe" | Masks timeouts/failures as non-existence | Model errors explicitly or throw appropriate exceptions |

### 23.1. How to evaluate a piece of code

Consider:

```java
static int countActive(
        java.util.List<User> users,
        java.time.Instant now
) {
    int count = 0;
    for (User user : users) {
        if (user.expiresAt().isAfter(now)) {
            count++;
        }
    }
    return count;
}
```

`User` is a hypothetical domain type. This snippet **does not read the clock itself**, yet we **cannot conclude it is completely pure** if:

- `users` is a collection modified concurrently during iteration.
- `user.expiresAt()` reads a mutable field or performs hidden I/O.
- Internal `User` objects can be updated concurrently.

If the source is a **stable snapshot list** of immutable `UserSnapshot`s and `expiresAt()` is a pure getter, this function can be reasoned about as a computation on **input values**.

Evaluating purity requires walking the **dependency chain**, not looking only at one method body in isolation.

### 23.2. "Stable within one call" differs from "stable across calls"

A function may see a fixed config copy within **each invocation**, while that copy changes between invocations. That is often desired behavior for a **service**. To keep the core pure, turn that version into a **parameter**; each core call is then interpreted strictly against the chosen inputs.

If a product genuinely needs live-state monitoring, do not force it into a pure function by dropping live-update requirements. Separating **continuous observation** from **evaluating individual snapshots** is much clearer.

## 24. Design process and review checklist

When reviewing a "read-only" function, walk through these steps:

1. **List every read** performed by the function and its helpers.
2. **Classify sources:** immutable parameters, mutable objects, clock, RNG, configuration, files, DB, APIs, or thread-locals.
3. **Define the consistency unit:** single call, request, transaction, batch, or real-time stream.
4. **Choose observation timing:** read once at boundary or intentionally re-read before each action?
5. **Build typed snapshots:** value objects with validation, versions, and ownership; retain no uncontrolled mutable references.
6. **Pass snapshots as parameters** into calculation functions; keep service locators and global reads out of the core.
7. **Check input depth:** are elements inside Lists/Maps immutable? Can aliases alter values?
8. **Check atomicity/consistency:** does one atomic reference suffice, or are transactions needed across multiple sources?
9. **Distinguish check from use:** must read-time decisions be revalidated before commit?
10. **Turn errors into a contract:** missing data, permissions, timeouts, and invalid values must not be lumped together arbitrarily.
11. **Inspect laziness/callbacks:** when are functions invoked, and do they capture live state or run mappers multiple times?
12. **Inspect caches:** do keys include all needed data/versions, and is staleness permitted?
13. **Check concurrency:** can sources change mid-snapshot? Do callbacks read shared state in parallel pipelines?
14. **Write deterministic tests:** use `Clock.fixed`, versioned fake configs, and immutable inputs.
15. **Test integration:** DB/I/O adapters and transaction/retry policies are tested outside the pure core.
16. **Measure performance after correctness:** check snapshot/version/cache overhead and tune if needed.

### 24.1. A helpful code-review question

> If I call this method again with **the exact same arguments shown in its signature** one minute later, after another thread updates config or a file is replaced, can the result differ? If yes, where is the **hidden input**, and under what contract is it managed?

This question is not meant to ban all environmental reads; it pinpoints **where dependencies must be declared**.

### 24.2. Comparing two APIs

```java
// API A: computes while reading the environment itself.
Quote quote(Order order);

// API B: computation core taking explicit data.
Quote price(Order order, PricingRules rules, Instant now);
```

API A remains useful as a **boundary service**, while API B fits as a **pure core**. Good design often **has both**, with A calling B after capturing inputs properly.

### 24.3. Invariants to state in the contract

- `PricingRules` is validated and immutable after publication.
- Each quote uses **one `rulesVersion`**.
- `now` is a single `Instant` for a decision.
- Amounts are non-negative and overflow policies are specified.
- Decision inputs are read under an appropriate snapshot/transaction mechanism.
- Before sensitive I/O steps, contested state uses revalidation/atomic commits.
- I/O errors are never disguised as valid business outcomes.

**A pure signature makes dependencies visible; snapshot and I/O contracts give the overall system correctness.**

## 25. Self-check exercises

**Question 1.** Explain why a method calling `LocalDate.now()` without writing any variables is still not a pure function of its explicit arguments.

**Question 2.** Distinguish *read-only*, deterministic in a specific environment, and referential transparency. Give an example of a read-only method that is not referentially transparent.

**Question 3.** A `static volatile int rate` variable is read inside `discount(order)`. Does `volatile` make `discount` a pure function? Why or why not?

**Question 4.** A function takes `final List<Product>`, does not mutate the `List`, yet `Product` has setters. What must you know before concluding the function is pure?

**Question 5.** How do `Collections.unmodifiableList(source)` and `Collections.unmodifiableList(new ArrayList<>(source))` differ if `source` is mutated **after creating both lists**? What if elements are mutable?

**Question 6.** For a discount rule relying on `basisPoints` and `minimumSubtotal`, why can reading two separate mutable fields produce a "mixed-version" configuration?

**Question 7.** Write a pure function signature checking expiration with `Instant deadline` and `Instant now`. If "expired starting right at deadline", which comparison expression should be used?

**Question 8.** Two requests call `CheckoutService.quote(order)` before and after `LivePricingConfig.publish(v2)`. Can the results differ? Does that contradict the purity of `price(order,rules,now)`?

**Question 9.** Why is an `AtomicReference<PricingRules>` pointing to an immutable object better than mutating separate `rate` and `cap` fields in one mutable object? Does it solve snapshots across two databases?

**Question 10.** Distinguish `volatile` visibility from the atomicity of a check-and-withdraw transaction.

**Question 11.** State the TOCTOU scenario in "check if file exists, then open file". What must actual code handle?

**Question 12.** Why is capturing balance into an `AccountSnapshot` and calling a pure `canWithdraw` function insufficient to keep withdrawals safe under two concurrent requests?

**Question 13.** A lambda captures `final Settings settings` and reads `settings.threshold` at runtime. Does it preserve a snapshot of `threshold` from lambda creation time? Write how to capture the value if `threshold` must stay fixed.

**Question 14.** Why can `stream.filter(x -> x > sharedThreshold)` created at time A use a different threshold when its terminal operation runs at time B?

**Question 15.** A function uses `Math.random()` to pick variant A/B. Separate it into a pure function and shell logic.

**Question 16.** Does a fixed `Random` seed make variant assignment per ID stable when multiple workers draw concurrently? Propose better control.

**Question 17.** A program reads `Locale.getDefault()` to format numbers. Why can CI results differ from another machine? Propose an explicit-input signature.

**Question 18.** `ProductRepository.read(id)` only runs a `SELECT`. Why can it not be cached indefinitely by `id` like a pure function?

**Question 19.** When caching quotes by product ID, what other inputs/versions might belong in the key? Does TTL turn a function into a pure function?

**Question 20.** If a database `SELECT` times out, what confusion does returning `Optional.empty()` cause? Propose an alternative representation.

**Question 21.** Describe the two test tiers for quoting: what does **pure core** test, and what does **imperative shell** test?

**Question 22.** A batch reads live config in every `parallelStream` callback. Name two risks. How do immutable snapshots help, and what limitations remain?

**Question 23.** A payment request reads prices at request start, then commits after prices/inventory changed. How do you preserve both pure-core testability and external action safety?

**Question 24.** Why should you not default to "read once at app startup" or "read on every use" for all environmental data? Give two examples with differing needs.

<details>
<summary>Suggested answers</summary>

1. Because the current date is a **time-varying hidden input**; identical declared arguments can yield different outputs. Pass `now`/`ZoneId` as inputs or inject `Clock` at the boundary.
2. Read-only means the function mutates no state; deterministic means the same **complete conditions** yield the same result; referential transparency allows replacing an expression with its value without changing behavior. `getCurrentRate()` reading a mutable global is read-only yet not referentially transparent.
3. No. `volatile` provides visibility per the Java Memory Model, yet `rate` can change between calls without appearing in the signature.
4. You must know whether the `List` can be mutated concurrently, whether `Product` instances are immutable, whether getters read the environment, and how data snapshotting is managed.
5. An unmodifiable view of `source` reflects changes in `source`; a structural copy preserves the copied elements if taken while `source` was stable. Both can still point to mutable elements.
6. An updater thread can change `rate` first and `threshold` second; a reader interleaving between them sees half old config and half new config. Publish an immutable snapshot atomically as one object.
7. `boolean expired(Instant deadline, Instant now) { return !now.isBefore(deadline); }`. That expression treats timestamps equal to `deadline` as expired.
8. Yes, because two service calls can observe different rule snapshots. The core remains pure in **(order,rules,now)**: the same triple yields the same result.
9. One `get()` obtains a reference to a single version holding multiple `final` fields; it cannot mix fields across versions if properly published. It does not create a shared transaction across independent databases/sources.
10. Visibility governs seeing shared values under memory-model rules; withdrawals need **atomic check-and-update** or transactions/CAS to prevent TOCTOU.
11. The file can be deleted, modified, or replaced after `exists`. Open/read operations must handle real errors and consider secure APIs/protocols per threat model.
12. Another request can withdraw funds after the snapshot read and before commit. Atomic update conditions, transactions/isolation, or storage-enforced version checks are required.
13. No, the lambda captures a **reference** to `Settings`; the field can change. `final int threshold = settings.threshold; IntPredicate p = x -> x > threshold;` captures a fixed value.
14. Because Stream intermediate operations are **lazy** and predicates usually run at terminal consumption; callbacks referencing external state read live values.
15. Shell draws `int draw` from RNG; pure core decides using `String chooseVariant(int draw)`. Core tests pass boundary values directly.
16. No. Sample consumption order can depend on thread scheduling. Derive seeds/states deterministically from stable job keys/IDs or persist A/B assignments, per statistical and security contracts.
17. Different default locales change grouping/decimal separators. Use `formatAmount(BigDecimal value, Locale locale)` with managed formatting rule libraries/versions.
18. Records, read permissions, database, or system state can change; `SELECT` can also error/time out. Freshness, versioning, and cache invalidation contracts are needed, not just IDs.
19. Keys may need product version, rules version, region/tenant, timestamp or time bucket, and permissions/context. TTL is a policy for caching **potentially stale values**, not eliminating hidden inputs.
20. Callers may think the product does not exist instead of realizing the system lost connectivity. Use labeled error types (`Result`/`Either`) or explicit exceptions/error classification.
21. Pure core: test conditions, amounts, versions, deadlines, and boundaries using immutable inputs. Shell: test reading rules and clock once per contract, passing data properly, verifying writes/sends, and explicit I/O error handling.
22. Risks include batch items using different versions and worker-scheduling dependencies; callbacks may also hit races/stateful operations. Capture `PricingRules` and `Instant` once and pass into callbacks; reduction laws, stable sources, and commit transactions are still needed.
23. Compute quotes via pure core on a versioned snapshot; before sensitive actions, the shell uses transactions/revalidation/version checks/atomic updates. If versions changed, error or recompute per policy.
24. Tax rules for a quote may need a per-request snapshot for auditing; access permissions may need re-checking right before sensitive actions. Read frequency depends on **business contract and required freshness**.

</details>

## Takeaways

- **Read-only does not mean pure.** If read data can change without appearing in inputs, return values still depend on a **hidden environment**.
- **Pure functions and referential transparency** let calls be replaced with results without altering behavior; achieving this requires controlling both **changing inputs** and write side effects.
- **`final`, `volatile`, atomic references, and unmodifiable views solve different problems**; none alone replaces deeply immutable snapshots or multi-source transactions.
- **Read the environment at boundaries**, choose a unit of consistency, and pass `Order`, `PricingRules`, `Instant`, and immutable value objects into the **functional core**.
- **Versioned snapshots** make calculations reproducible and explainable; yet stale snapshots alone do not protect downstream actions from **TOCTOU**.
- **Time, randomness, config, locale, files, databases, and networks** should be treated as effectful dependencies requiring disclosure, mocking, and error management.
- **Lazy callbacks, parallel streams, and caches** can alter when and how often live state is read. When refactoring, consider **observable behavior**, not merely comparing one return value.
- **Separating the functional core from the imperative shell** enables deterministic testing; consistency, idempotency, transactions, and freshness remain responsibilities of the real system.
