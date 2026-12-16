# Controlling Time, Randomness, and I/O at the Side-Effect Boundary

A good test should never depend on **what time the clock reads**, **which number an RNG picks**, or **whether an external service responds on time**. If identical inputs pass one moment and fail the next due to those factors, the flaw often lies in how the program manages **side effects**, rather than in business rules. This is why **functional programming** mindset pays off even in Java or object-oriented architectures.

We cannot eliminate time, randomness, or I/O from real systems: applications still read clocks, generate random values, call APIs, and persist records. Yet we can **push those operations to an explicit boundary**, convert their outputs into **explicit parameters**, and perform core decisions with **pure functions**. Tests then control all inputs directly, free from runtime environment noise.

This lesson belongs to the **Testing** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its focus is controlling **time, randomness, and I/O at the side-effect boundary**, pairing them with *functional core / imperative shell*, and verifying key contracts: **right results, right call counts, right side-effect ordering, right error handling, and clear layer responsibilities**.

Main examples use **Java 8**; APIs introduced in Java 17 are noted explicitly. We build a complete runnable example to demonstrate the design in action, then analyze boundaries, parallelism, retries, and common pitfalls.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **pure functions** from **effectful functions**, explaining why `Instant.now()`, `Random.nextInt()`, and network reads hinder test reproducibility when buried inside business logic.
2. Apply **functional core / imperative shell**: read time/randomness/I/O at the boundary, compute using value-taking functions.
3. Inject `Clock` into Java code; use `Clock.fixed`, `Clock.offset`, and `Instant.now(clock)` to test time boundaries.
4. Control random sources via **seeds**, **RNG interfaces**, **scripted fakes**, or **explicit PRNG state passing**.
5. Design **ports** for repositories, HTTP gateways, notifications, or file I/O to test via fakes/stubs instead of touching live resources.
6. Distinguish **reproducible randomness** from **cryptographic randomness**; avoid fixed seeds in production token/OTP generation.
7. Write tests for boundary dates, time zones, call counts and ordering, I/O errors, retries/idempotency, and mutable state.
8. Recognize limitations: dependency injection aids effect control yet **does not automatically ensure purity, thread safety, or exactly-once delivery**.

## 1. What Makes a Test Unstable?

Suppose we implement a welcome message for newly registered users:

```java
// ANTI-EXAMPLE: illustrates hidden external dependencies.
void sendWelcome(User user) {
    if (java.time.LocalDate.now()
            .equals(user.registrationDate())) {
        int variant = new java.util.Random().nextInt(2);
        String text = variant == 0 ? "Hello!" : "Glad to meet you!";
        remoteGateway.send(user.id(), text);
    }
}
```

Here `User` and `remoteGateway` represent illustrative domain types/services. There are **three external dependencies**:

- `LocalDate.now()` reads the system clock and default time zone.
- `new Random().nextInt(2)` draws an uncontrolled random choice.
- `remoteGateway.send(...)` performs I/O that can fail on the network or trigger external side effects.

To test "registered today, picks variant B, sends one message," you must control **the clock**, **the random draw**, and **the delivery channel**. Passing a fixed `User` alone is insufficient.

### 1.1. Three Sources of Non-Determinism

| Source | Common Hidden Calls | Test Symptoms | How to Move to Boundary |
|---|---|---|---|
| Time | `Instant.now()`, `LocalDate.now()`, schedulers | Midnight rollover; timezone mismatch; shifting deadlines | `Clock` or `Instant` parameter |
| Random | `Math.random()`, `new Random()`, `ThreadLocalRandom` | Skewed A/B tests; unpredictable outcomes | `RandomSource`, seeds, explicit draw values |
| I/O | Databases, files, HTTP, email | Timeouts, dirty test state, real sends | Ports/interfaces with fakes/stubs |

The issue is not that these APIs are "bad." The issue is **calling them deep inside decision logic**, making the function's true inputs far wider than its parameter signature.

### 1.2. Determinism and Repeatability

For a pure function `f`, when inputs and mathematical contract stay fixed:

\[
f(x)=y
\]

calling `f(x)` again leaves the environment unchanged and yields the same `y`. Conversely:

```java
static boolean isLate(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

can return `false` and moments later return `true` for **the exact same `deadline`**. The current time is an input **absent from the signature**.

Refactor into:

```java
static boolean isLate(
        java.time.Instant deadline,
        java.time.Instant now
) {
    return now.isAfter(deadline);
}
```

Now the output depends explicitly on two `Instant`s; tests can exercise any boundary without waiting on wall-clock time.

## 2. Functional Core / Imperative Shell: Separating Observation from Decision

A clean architecture:

```text
                   IMPERATIVE SHELL
       +-----------------------------------+
       | Read request, DB, Clock, RNG      |
       +-----------------+-----------------+
                         |
                   Stable values
                         |
                         v
                 FUNCTIONAL CORE
       +-----------------------------------+
       | Validate and decide purely        |
       | Input values -> Output decision   |
       | No I/O, clock, or RNG reads       |
       +-----------------+-----------------+
                         |
                Decision / Command
                         |
                         v
                   IMPERATIVE SHELL
       +-----------------------------------+
       | Persist, call HTTP, send email    |
       | Retry, log, idempotency, tx       |
       +-----------------------------------+
```

In this model:

1. The shell **reads external state** at a defined point in time.
2. The core receives a **value snapshot** sufficient to decide.
3. The core returns a **decision value** instead of executing I/O directly.
4. The shell inspects the decision and **executes side effects** under its own policies.

This lets you answer two independent questions: "Is the business decision right?" and "Are side effects executed properly?"

### 2.1. Turning Side Effects into Input Data

Before:

```java
static long minutesUntil(java.time.Instant deadline) {
    return java.time.Duration.between(
            java.time.Instant.now(), deadline
    ).toMinutes();
}
```

After:

```java
static long minutesUntil(
        java.time.Instant now,
        java.time.Instant deadline
) {
    return java.time.Duration.between(now, deadline)
            .toMinutes();
}
```

Now the calculation depends purely on declared parameters. Using `Duration` or `Instant` **does not create side effects**; the difference is **where `now` is read**.

### 2.2. Not Every Class Must Be Pure

An `OrderService` managing transactions is intentionally impure. The goal is not forcing it into one giant `(World) → World` function, but **keeping calculation logic small and clear** while managing I/O at explicit boundaries.

This mindset integrates cleanly with OOP: services, repositories, and gateways remain **objects**, while validation, pricing, and command generation live as **pure functions**.

## 3. Controlling Time with `java.time.Clock`

Java 8 provides `java.time.Clock` to separate **time source** from **time logic**. Example:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock productionClock = Clock.systemUTC();

Instant actualNow = Instant.now(productionClock);

Clock testClock = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Instant deterministicNow = Instant.now(testClock);
System.out.println(deterministicNow);
// 2026-12-01T09:00:00Z
```

`Clock.fixed` returns a clock producing **the same instant on every read**. No waiting until 09:00 or modifying the OS clock to test.

### 3.1. Two Clean Patterns: Inject `Clock` or Pass `Instant`

**Option A — Inject `Clock` into a service:**

```java
final class DeadlineService {
    private final Clock clock;

    DeadlineService(Clock clock) {
        this.clock = java.util.Objects.requireNonNull(clock);
    }

    boolean expired(Instant deadline) {
        Instant now = clock.instant();
        return !now.isBefore(deadline);
    }
}
```

This service still **reads time** inside `expired`, so it is not strictly pure—yet its time source is controllable and substitutable.

**Option B — Pure function accepting `Instant`:**

```java
static boolean expired(
        Instant deadline,
        Instant now
) {
    return !now.isBefore(deadline);
}
```

Here the service/shell reads `clock.instant()` **once** and passes that value into multiple functions. This helps when one business operation evaluates multiple checks **against the same logical timestamp**.

### 3.2. Right at the Deadline: `>=` vs. `>`?

These two expressions differ:

```java
now.isAfter(deadline)       // strictly later
!now.isBefore(deadline)     // later or equal
```

If the contract says "expires **from the deadline onward**," use the second. If it says "expires **only after the deadline**," use the first. Testing `deadline.minusNanos(1)`, `deadline`, and `deadline.plusNanos(1)` exposes off-by-one boundary errors.

### 3.3. `Clock.offset` for Testing Time Shifts

```java
import java.time.Duration;

Clock base = Clock.fixed(
        Instant.parse("2026-12-01T09:00:00Z"),
        ZoneOffset.UTC
);

Clock tomorrow = Clock.offset(base, Duration.ofDays(1));

System.out.println(base.instant());
// 2026-12-01T09:00:00Z
System.out.println(tomorrow.instant());
// 2026-12-02T09:00:00Z
```

Here `base` is fixed, so `tomorrow` is fixed too. Wrapping a live ticking clock with `Clock.offset` produces a clock that **still ticks** shifted by an offset—it does **not** become fixed automatically.

### 3.4. Scope of `Clock`

`Clock` models **calendar/wall-clock instants**. When measuring **elapsed duration of an operation**, use a monotonic elapsed-time source like `System.nanoTime()` instead of relying on adjustable wall clocks.

To test timeouts or retries, place **the elapsed-time source** or **scheduler** behind its own boundary. Injecting `Clock` alone does not control `Thread.sleep`, task scheduling, or thread speeds.

## 4. Global Instants and Time-Zone Calendar Dates Are Distinct

`Instant` represents a point on the UTC timeline. `LocalDate` is a **local calendar date**; deriving it from an `Instant` requires a **time zone**.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant moment = Instant.parse("2026-12-01T17:30:00Z");
ZoneId hoChiMinh = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate utcDate = moment.atZone(ZoneId.of("UTC"))
        .toLocalDate();
LocalDate localDate = moment.atZone(hoChiMinh)
        .toLocalDate();

System.out.println(utcDate);   // 2026-12-01
System.out.println(localDate); // 2026-12-02
```

If an app sends promotions "on the user's birthday" or "registration day," **business time zone** is an essential input. A test running on a UTC CI runner vs. a Vietnam machine can diverge if logic implicitly uses `ZoneId.systemDefault()`.

### 4.1. Pass Time Zone as Domain Data

```java
static boolean sameLocalDay(
        Instant first,
        Instant second,
        ZoneId zone
) {
    return first.atZone(zone).toLocalDate()
            .equals(second.atZone(zone).toLocalDate());
}
```

This function is pure in `first`, `second`, and `zone` given fixed time-zone rules. Across distributed systems, **tzdb/time-zone rule updates** can shift historical/future date interpretations; pin rules or document rule-version dependencies when relevant.

### 4.2. Boundary Cases to Test

| Case | Why It Matters |
|---|---|
| 23:59:59 → 00:00:00 in business time zone | Local date rollover |
| Same `Instant`, two different `ZoneId`s | Can fall on two different dates |
| Daylight Saving Time (*DST*) transitions | Calendar day is not always 24 hours |
| Leap day Feb 29 | Birthdays, annual expirations |
| `Instant` 1 ns before/after deadline | Distinguishes `>` vs. `>=` |
| Input timestamp in the future | Record not yet created at decision time |

**Note:** `Duration.ofDays(1)` is always **24 hours**; adding one **calendar day** with `ZonedDateTime.plusDays(1)` can span 23 or 25 real hours across DST shifts. Pick the operation matching business intent.

### 4.3. Do Not Use `Thread.sleep` to Wait for Deadlines in Unit Tests

```java
// ANTI-EXAMPLE: slow and prone to flakiness.
// Thread.sleep(1100);
// assertTrue(service.expired(deadline));
```

To test **a timestamp rule**, use `Clock.fixed` at two distinct instants. To test **whether a real scheduler triggers tasks**, test that separately via a controllable scheduler, fake scheduler, or proper integration test rather than trusting sleep accuracy in unit tests.

## 5. Randomness Is an External Data Source, Not Just an Operator

Example:

```java
static String variant() {
    return Math.random() < 0.5 ? "A" : "B";
}
```

This method can return different results given **identical arguments** (none). It is not pure under its signature.

A small refactor:

```java
static String variantFromDraw(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("draw out of domain");
    }
    return draw < 50 ? "A" : "B";
}
```

Now picking A/B is a **pure function** of `draw`. The shell obtains `draw` from any suitable source, while tests pass exact values `0`, `49`, `50`, `99` to verify boundaries.

### 5.1. Two Responsibilities to Separate

1. **Random source:** generates a value within a specified domain, e.g., `0..99`.
2. **Transformation rule:** uses that value to select a variant or sample.

Separating them lets you test classification rules **without real randomness**, and test the random adapter separately to verify domain adherence.

## 6. Three Ways to Control Randomness in Tests

### 6.1. Fixed Seed for `java.util.Random`

```java
import java.util.Random;

Random first = new Random(12345L);
Random second = new Random(12345L);

for (int i = 0; i < 10; i++) {
    if (first.nextInt(100) != second.nextInt(100)) {
        throw new AssertionError("Sequences mismatch");
    }
}
```

Two `Random`s with the same seed and **same call order** produce a reproducible sequence per `Random`'s algorithmic contract. While useful for synthetic data, this has three limits:

- Tests couple to **the exact order and count of draws**. Adding one extra random call shifts subsequent expectations.
- In parallel programs, **consumption order of a shared RNG** depends on thread scheduling, so matching seeds **are not enough** for parallel reproducibility.
- `Random` **is unsuitable for tokens/OTPs/secrets requiring unpredictability**.

### 6.2. Inject a Random Source Interface

```java
@FunctionalInterface
interface RandomSource {
    int nextInt(int upperExclusive);
}

RandomSource production = new Random()::nextInt;
RandomSource testAlwaysZero = bound -> 0;
```

This signature states the output satisfies:

\[
0 \leq \mathrm{result} < \mathrm{upperExclusive},
\]

for `upperExclusive > 0`. Java's `Random.nextInt(bound)` throws `IllegalArgumentException` if `bound <= 0`.

A stub `bound -> 0` only catches bugs if callers never pass `bound <= 0`. A better fake **validates `bound`** to catch caller bugs too:

```java
RandomSource fixedZero = bound -> {
    if (bound <= 0) {
        throw new IllegalArgumentException("bound must be positive");
    }
    return 0;
};
```

### 6.3. Scripted Fake

```java
final class ScriptedRandom implements RandomSource {
    private final int[] draws;
    private int cursor;

    ScriptedRandom(int... draws) {
        this.draws = draws.clone();
    }

    @Override
    public int nextInt(int upperExclusive) {
        if (upperExclusive <= 0) {
            throw new IllegalArgumentException("bound must be positive");
        }
        if (cursor == draws.length) {
            throw new AssertionError("Random called too many times");
        }
        int value = draws[cursor++];
        if (value < 0 || value >= upperExclusive) {
            throw new AssertionError("Scripted sample out of bounds");
        }
        return value;
    }

    int calls() {
        return cursor;
    }
}
```

A test specifies **the exact sequence of returned values** and checks the program makes no superfluous draws. This fits well when testing **boundary behavior** without coupling tests to PRNG internals.

**Note:** `cursor` is mutable and not thread-safe; use this fake in controlled sequential unit tests. For parallel testing, key fake randomness by **task ID** or isolate per-task sources instead of sharing a mutable cursor.

## 7. Randomness with Explicit State: A Functional Programming View

Instead of mutating a hidden-state RNG object, represent generation as a state transition:

\[
\operatorname{next} : State \rightarrow (Value, State').
\]

This captures an essential insight: **randomness is not magic**; a deterministic PRNG produces a new value and the next state from the previous state.

Conceptual example:

```java
final class RngState {
    final long seed;
    RngState(long seed) { this.seed = seed; }
}

final class Draw {
    final int value;
    final RngState next;

    Draw(int value, RngState next) {
        this.value = value;
        this.next = next;
    }
}

static Draw nextDemo(RngState state) {
    // Simple generator solely for illustrating explicit state.
    long nextSeed = state.seed * 6364136223846793005L
            + 1442695040888963407L;
    int sample = (int) ((nextSeed >>> 1) % 100L);
    return new Draw(sample, new RngState(nextSeed));
}
```

Given the same `state.seed`, `nextDemo` returns identical `(value, nextState)` and **never mutates the input object**. It is a **pure function** under Java `long` arithmetic.

### 7.1. Threading the Next State Forward

```java
RngState initial = new RngState(1234L);

Draw first = nextDemo(initial);
Draw second = nextDemo(first.next);

System.out.println(first.value);  // Deterministic from initial.
System.out.println(second.value); // Deterministic from first.next.
```

You never call `nextDemo(initial)` again expecting the "next" number—calling with the same state yields **the exact same draw**. The new state must be **passed forward**, mirroring the **State** pattern in functional programming.

### 7.2. Do Not Use Illustrative Generators for Security or Serious Statistics

The formula above illustrates **state threading**; it is **not** a statistically vetted, uniform, or cryptographically secure generator. Taking modulo can introduce **distribution bias**. In real code, pick an established RNG and test its contract instead of rolling a custom PRNG merely because it looks pure.

### 7.3. Randomness and Parallelism

If two workers read the same `RngState` and both call `nextDemo(state)`, they receive **identical values**. To split work safely, assign **independent states or per-item keyed seeds**. With `SplittableRandom` (Java 8) or `RandomGenerator` families (Java 17+), obey each API's splitting/usage contract.

**Identical seeds alone do not guarantee reproducible parallel results** if RNG consumption order depends on thread scheduling.

## 8. Security: `Random` and `SecureRandom` Are Not Interchangeable

When randomness drives **A/B testing**, **simulations**, or **synthetic test data**, a seeded or injected PRNG can suffice.

When randomness generates **session IDs, password-reset tokens, OTPs, cryptographic nonces, or keys**, use a source with **cryptographic unpredictability**:

```java
import java.security.SecureRandom;

SecureRandom secure = new SecureRandom();
byte[] token = new byte[32];
secure.nextBytes(token);
```

Never substitute:

```java
// ANTI-EXAMPLE for security tokens:
byte[] token = new byte[32];
new java.util.Random(123L).nextBytes(token);
```

### 8.1. How to Test Security Token Logic

For a token generator, unit tests should **verify length, encoding, value range, error paths, and usage of an injected byte source**, rather than hardcoding a fixed seed in production to assert fixed tokens.

For example, define a `SecureByteSource` taking a destination `byte[]` or returning a copied array, fake it with scripted bytes inside **the test suite**, and wire a properly configured `SecureRandom` adapter in production. Never leak test seeds or fixed tokens onto production paths.

### 8.2. Distinguish Contract Testing from Statistical Validation

Testing "the function sampled twice" **does not prove** the RNG has good distribution. Testing "no collisions in 100 samples" **does not prove** tokens are unpredictable. Cryptographic strength and statistical uniformity require evaluating **the algorithm, library, and threat model**, not guessing from a few simple assertions.

## 9. I/O as a Dependency Port at the Boundary

In real applications, I/O includes:

- Querying databases or files.
- Calling HTTP/gRPC endpoints.
- Sending emails, notifications, or events.
- Writing logs, metrics, or queue messages.
- Reading environment variables, configuration, or secrets.

To test orchestration, represent I/O with **business-contract interfaces** passed via constructors:

```java
import java.util.Optional;

interface CustomerRepository {
    Optional<Customer> findById(String id);
}

interface NotificationGateway {
    void send(Notification command);
}
```

`Customer` and `Notification` are domain value objects defined in the full example below. Interfaces do not eliminate I/O; they make **dependencies visible and replaceable in tests**.

### 9.1. Ports Should Not Be `Function<Object,Object>`

A generic port like:

```java
// Design anti-example:
// Object execute(String name, Object[] parameters);
```

obscures types, exceptions, and operation semantics. `CustomerRepository.findById` and `NotificationGateway.send` have **clear names and types**. This bridges **OOP dependency injection** and **FP value/function passing**.

### 9.2. How Do Stubs, Fakes, Spies, and Mocks Differ?

| Test Double | Primary Purpose | Example |
|---|---|---|
| Stub | Returns canned responses | Repository always returns one `Customer` |
| Fake | Working lightweight implementation | In-memory repository |
| Spy | Records invocations for inspection | Gateway stores received `Notification`s |
| Mock | Asserts expected interactions | Verifies `send` called once with right payload |

One test object can serve as both fake and spy. Labels matter less than ensuring **tests verify the right contract** without re-implementing production business logic wrongly inside fakes.

### 9.3. Where to Use Integration Tests

Unit tests with fakes run fast, isolated, and reproducibly. Yet fakes **cannot replace** testing real database/HTTP protocols. A balanced suite includes:

- **Unit tests** for pure core: zero I/O.
- **Service tests** with fake ports: verify orchestration.
- **Adapter/contract tests**: verify data mapping, status codes, SQL queries, transactions, and errors.
- **Integration tests** in isolated environments: verify real component interaction.

Each layer answers **a distinct question**; never use live network tests to verify logic testable by unit tests.

## 10. Pure Decisions and Side-Effect Commands

To decouple core from shell, the core can return a **command value** describing what the system *should do*, instead of invoking I/O directly.

Example:

```text
Input: Customer, now, randomDraw
              |
              v
      buildWelcome(...)
              |
              v
Notification(recipientId, idempotencyKey, body)
              |
              v
       Gateway.send(...)
```

This yields two clean test layers:

1. **Decision:** body, key, eligibility, local date—requiring no gateway.
2. **Execution:** whether the shell sent the exact command and handled gateway failures per contract.

### 10.1. Choosing How to Represent "No Send Needed"

`Optional<Notification>` works well when **ineligibility** is a normal outcome:

```java
Optional<Notification> planned = planWelcome(
        customer, now, draw
);
```

Yet if callers must distinguish "missing customer," "expired window," "unauthorized," or "invalid data," `Optional.empty()` lacks detail. Use `Result<Notification, Reason>` or a domain-specific result type instead.

### 10.2. Idempotency Keys Are Data, Not Automatic Technical Guarantees

You can compute:

```text
welcome:<customer-id>:<local-date>
```

from customer ID and local date. Two runs generating commands for the same customer and day yield **the same key**. Still, computing identical keys **does not prevent duplicate sends by itself**: databases, queues, or gateways must **actively enforce idempotency** under an appropriate protocol.

## 11. Complete Java 8 Program: Clock + Random + Repository + Gateway

The following code can be saved **verbatim** into `EffectBoundaryDemo.java` and run with **Java 8 or newer**. It includes:

- `Clock` injected at the shell; tests use `Clock.fixed`.
- `RandomSource` port; tests use `ScriptedRandom`.
- `CustomerRepository` read port; tests use `InMemoryCustomers`.
- `NotificationGateway` write port; tests use `RecordingGateway`.
- `eligible` and `buildWelcome` as **pure functions** over immutable data.
- `deliverWelcome` as the **imperative shell** reading data/clock/randomness and sending the command.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Random;

public final class EffectBoundaryDemo {
    private EffectBoundaryDemo() {}

    static final class Customer {
        final String id;
        final Instant joinedAt;
        final ZoneId zone;

        Customer(String id, Instant joinedAt, ZoneId zone) {
            this.id = Objects.requireNonNull(id, "id");
            this.joinedAt = Objects.requireNonNull(
                    joinedAt, "joinedAt");
            this.zone = Objects.requireNonNull(zone, "zone");
        }
    }

    static final class Notification {
        final String recipientId;
        final String idempotencyKey;
        final String body;

        Notification(
                String recipientId,
                String idempotencyKey,
                String body
        ) {
            this.recipientId = Objects.requireNonNull(
                    recipientId, "recipientId");
            this.idempotencyKey = Objects.requireNonNull(
                    idempotencyKey, "idempotencyKey");
            this.body = Objects.requireNonNull(body, "body");
        }
    }

    interface CustomerRepository {
        Optional<Customer> findById(String id);
    }

    interface NotificationGateway {
        void send(Notification notification);
    }

    @FunctionalInterface
    interface RandomSource {
        int nextInt(int upperExclusive);
    }

    static final class JavaRandomSource implements RandomSource {
        private final Random random;

        JavaRandomSource(Random random) {
            this.random = Objects.requireNonNull(
                    random, "random");
        }

        @Override
        public int nextInt(int bound) {
            return random.nextInt(bound);
        }
    }

    static final class ScriptedRandom implements RandomSource {
        private final int[] values;
        private int cursor;

        ScriptedRandom(int... values) {
            this.values = values.clone();
        }

        @Override
        public int nextInt(int bound) {
            if (bound <= 0) {
                throw new IllegalArgumentException("Invalid bound");
            }
            if (cursor == values.length) {
                throw new AssertionError("Too many random calls");
            }
            int value = values[cursor++];
            if (value < 0 || value >= bound) {
                throw new AssertionError("Scripted value out of range");
            }
            return value;
        }

        int callCount() { return cursor; }
    }

    static final class InMemoryCustomers
            implements CustomerRepository {
        private final Customer onlyCustomer;
        private int calls;

        InMemoryCustomers(Customer onlyCustomer) {
            this.onlyCustomer = onlyCustomer;
        }

        @Override
        public Optional<Customer> findById(String id) {
            calls++;
            if (onlyCustomer != null
                    && onlyCustomer.id.equals(id)) {
                return Optional.of(onlyCustomer);
            }
            return Optional.empty();
        }

        int callCount() { return calls; }
    }

    static final class RecordingGateway
            implements NotificationGateway {
        private final List<Notification> sent =
                new ArrayList<>();

        @Override
        public void send(Notification notification) {
            sent.add(notification);
        }

        List<Notification> sent() {
            return new ArrayList<>(sent);
        }
    }

    // Pure function: same customer and now yield same boolean.
    static boolean eligible(Customer customer, Instant now) {
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(now, "now");

        if (now.isBefore(customer.joinedAt)) {
            return false;
        }
        LocalDate joinedDay =
                customer.joinedAt.atZone(customer.zone)
                        .toLocalDate();
        LocalDate today = now.atZone(customer.zone)
                .toLocalDate();
        return joinedDay.equals(today);
    }

    // Pure function: randomness is now an explicit data parameter.
    static Notification buildWelcome(
            Customer customer, Instant now, int variant
    ) {
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(now, "now");
        if (!eligible(customer, now)) {
            throw new IllegalArgumentException("Not eligible");
        }
        if (variant < 0 || variant >= 2) {
            throw new IllegalArgumentException("Invalid variant");
        }

        LocalDate localDay = now.atZone(customer.zone)
                .toLocalDate();
        String key = "welcome:" + customer.id + ":"
                + localDay;
        String body = variant == 0
                ? "Welcome aboard!"
                : "Great to have you join today!";

        return new Notification(customer.id, key, body);
    }

    // Imperative shell: coordinates ordering of side effects.
    static Optional<Notification> deliverWelcome(
            String id,
            CustomerRepository repository,
            Clock clock,
            RandomSource random,
            NotificationGateway gateway
    ) {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(repository, "repository");
        Objects.requireNonNull(clock, "clock");
        Objects.requireNonNull(random, "random");
        Objects.requireNonNull(gateway, "gateway");

        Optional<Customer> found = repository.findById(id);
        if (!found.isPresent()) {
            return Optional.empty();
        }

        Instant now = clock.instant(); // Read clock once.
        Customer customer = found.get();
        if (!eligible(customer, now)) {
            return Optional.empty();
        }

        int variant = random.nextInt(2); // Sample once only when eligible.
        Notification command = buildWelcome(
                customer, now, variant);

        gateway.send(command);
        return Optional.of(command);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant joined = Instant.parse(
                "2026-12-01T01:00:00Z");
        Instant observed = Instant.parse(
                "2026-12-01T09:00:00Z");

        Customer customer = new Customer("u-7", joined, zone);
        Clock clock = Clock.fixed(observed, ZoneOffset.UTC);

        InMemoryCustomers repository =
                new InMemoryCustomers(customer);
        ScriptedRandom random = new ScriptedRandom(1);
        RecordingGateway gateway = new RecordingGateway();

        Optional<Notification> delivered = deliverWelcome(
                "u-7", repository, clock, random, gateway);

        require(delivered.isPresent(), "Must deliver");
        require(repository.callCount() == 1, "One lookup");
        require(random.callCount() == 1, "One random draw");
        require(gateway.sent().size() == 1, "One send");

        Notification output = delivered.get();
        require(
                output.idempotencyKey.equals(
                        "welcome:u-7:2026-12-01"),
                "Stable idempotency key");
        require(
                output.body.equals(
                        "Great to have you join today!"),
                "Expected variant B");

        // Not found: no random draw, no send.
        ScriptedRandom neverDraw = new ScriptedRandom();
        RecordingGateway neverSend = new RecordingGateway();
        Optional<Notification> missing = deliverWelcome(
                "unknown", repository, clock,
                neverDraw, neverSend);

        require(!missing.isPresent(), "Unknown => empty");
        require(neverDraw.callCount() == 0, "No draw");
        require(neverSend.sent().isEmpty(), "No send");

        // Next calendar day in customer's time zone:
        Clock nextDay = Clock.fixed(
                Instant.parse("2026-12-01T17:00:00Z"),
                ZoneOffset.UTC);

        ScriptedRandom onNextDay = new ScriptedRandom();
        RecordingGateway nextDayGateway =
                new RecordingGateway();
        Optional<Notification> tooLate = deliverWelcome(
                "u-7", repository, nextDay,
                onNextDay, nextDayGateway);

        require(!tooLate.isPresent(), "Next local day => empty");
        require(onNextDay.callCount() == 0, "No draw when late");
        require(nextDayGateway.sent().isEmpty(), "No send when late");

        System.out.println("All deterministic checks passed");
    }
}
```

### 11.1. Explicit Side-Effect Flow

`deliverWelcome` runs in a clear sequence:

1. `repository.findById`: **read data**.
2. If customer exists, `clock.instant()`: **read time once**.
3. `eligible`: **pure evaluation**; stop if ineligible.
4. `random.nextInt(2)`: **draw one sample** only when needed.
5. `buildWelcome`: **purely construct command** from values.
6. `gateway.send`: **perform I/O**.
7. Return `Optional.of(command)` **after `send` completes normally**.

This signature and sequence simplify testing: missing or ineligible customers **never consume randomness** and **never send anything**.

### 11.2. Does This Guarantee Exactly-Once Delivery Forever?

**No.** It calls `gateway.send` **once per eligible invocation of `deliverWelcome`**. If a request is retried or two workers process the same customer, the method can run twice. `idempotencyKey` is generated deterministically, yet **actual storage/protocol enforcement** is required to deduplicate across requests.

### 11.3. Why No Sleeps or Network Calls Were Needed

With `Clock.fixed`, `ScriptedRandom`, and `RecordingGateway`, every observable output in tests is deterministic. Unit tests run fast and repeat reliably without wall-clock, production RNG, or network interference.

### 11.4. Limits of Fakes

`InMemoryCustomers` and `RecordingGateway` are **test doubles**; they do not prove database drivers or HTTP adapters work. Nor are they thread-safe if shared across concurrent threads. Write dedicated integration and concurrency tests for real protocols and concurrent access.

## 12. Testing Time via Boundaries Instead of Waiting

A pure function can be tested with a **timestamp table**:

```java
import java.time.Instant;

public final class ExpirationBoundaryExample {
    static boolean expired(Instant now, Instant deadline) {
        return !now.isBefore(deadline);
    }

    public static void main(String[] args) {
        Instant deadline = Instant.parse(
                "2026-12-01T09:00:00Z");

        Instant before = deadline.minusNanos(1);
        Instant exact = deadline;
        Instant after = deadline.plusNanos(1);

        if (expired(before, deadline)) {
            throw new AssertionError("Deadline not yet reached");
        }
        if (!expired(exact, deadline)
                || !expired(after, deadline)) {
            throw new AssertionError("Deadline reached");
        }
    }
}
```

This entire snippet is a standalone Java example. Key point: tests **never wait for real time to pass**.

### 12.1. Testing Time-Zone Rollover Boundaries

In `Asia/Ho_Chi_Minh` (UTC+7 in this example):

```text
2026-12-01T16:59:59Z -> 2026-12-01 23:59:59
2026-12-01T17:00:00Z -> 2026-12-02 00:00:00
```

You can use two `Clock.fixed` instances or pass two `Instant`s directly into `sameLocalDay`/`eligible` to verify the exact date rollover. This test **does not** depend on the CI machine's local time zone.

### 12.2. Reusing One Timestamp Within a Transaction

If a request calls `clock.instant()` separately in several functions, time can **advance between reads**. For decisions requiring a single logical point in time, the shell should capture it once:

```java
Instant now = clock.instant();
Decision a = checkPricing(order, now);
Decision b = checkEligibility(order, now);
```

Here `Decision` and the functions illustrate hypothetical business APIs. Both share **the exact same `now`**, avoiding inconsistencies when one check runs before midnight and the next runs after midnight.

That does not mean reading time once for an entire process. Determine **the unit of consistency** (request, transaction, batch, check) according to business rules.

## 13. Testing Randomness: Verify the Rule, Not an Arbitrary Sequence

Suppose business logic picks a variant:

```java
static String classify(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("Invalid draw");
    }
    return draw < 70 ? "A" : "B";
}
```

Tests should target **boundary points**:

| `draw` | Expected Output |
|---:|---|
| 0 | A |
| 69 | A |
| 70 | B |
| 99 | B |
| -1 | Domain error |
| 100 | Domain error |

The goal is verifying **the classification rule**, not proving an RNG produces a 70/30 split from a few draws.

### 13.1. Seeded Tests: When Are They Right?

A fixed seed fits tests meant to **replay a simulation** or a known sequence. By contrast, testing `draw < 70` should pass **`draw` directly** instead of coupling to whatever 17th integer `Random` happens to produce.

Two complementary test layers:

- **Rule tests:** pass test values directly, including boundaries.
- **Adapter/PRNG tests:** verify the sample provider stays within bounds and honors seed/splitting contracts.

### 13.2. Distribution Testing Differs from Exact Per-Run Testing

Statistical validation of probabilities requires **large sample sizes** and statistical thresholds. That is a different category from deterministic logic unit tests and can flake if thresholds or sample counts are poorly chosen. Never require a CI test running 100 draws to hit **exactly 70 A's**, as random variance is normal in statistics.

### 13.3. Parallel Randomness Keyed by Work Item

If each element has a stable ID and the algorithm derives values from `seed(masterSeed, id)`, sampling becomes independent of worker execution order. Watch out for:

- Designing a stable seed-derivation function that avoids unwanted collisions.
- Defining behavior when duplicate IDs appear in input.
- Ensuring sub-stream statistical quality fits the problem.
- Never using simple seeds or hashes for security secrets.

This is a **reproducibility design strategy**, not an automatic property of `parallelStream()`.

## 14. Testing I/O: Results, Call Counts, and Call Ordering

For an effectful service, checking only the return value is often insufficient:

```java
Optional<Notification> result = service.deliver(customerId);
```

A test may also need to assert:

- Repository was queried **once** with the exact ID.
- When data is missing → neither random nor gateway was called.
- When ineligible → gateway was not called.
- When eligible → gateway received **one command** with the right key and body.
- When gateway fails → service **does not report success** without sufficient evidence.
- Required order is preserved: **read data → compute decision → send**.

### 14.1. Recording Fake Gateway

```java
final class RecordingGateway implements NotificationGateway {
    private final List<Notification> sent =
            new java.util.ArrayList<>();

    @Override
    public void send(Notification notification) {
        sent.add(notification);
    }

    int sendCount() {
        return sent.size();
    }
}
```

This is a condensed version; `NotificationGateway` and `Notification` are defined in Section 11. Instead of sending real email, the fake **records commands**, letting tests inspect outputs and counts afterward.

### 14.2. Spies Catch Ordering Bugs

When two ports must be called in a required order, a spy can record events:

```java
List<String> events = new ArrayList<>();

// Fake repository: events.add("lookup");
// Fake gateway:    events.add("send");
// Test expects:    ["lookup", "send"].
```

Assert call ordering only when **it belongs to the contract**. Recording every private helper or irrelevant pure call makes tests brittle during refactors.

### 14.3. Unit Tests vs. Integration Tests for I/O

Unit tests using fakes do not verify:

- Real HTTP statuses, headers, and TLS.
- Real serialization/deserialization formats.
- Database transactions and isolation levels.
- Client SDK retries and connection timeouts.
- Message broker delivery semantics and ordering.

Those belong in **adapter contract/integration tests**. Clean ports isolate the core, while integration tests verify **real adapters obey port contracts**.

## 15. I/O Failures, Timeouts, Retries, and Idempotency

A notification-sending service encounters three outcome states:

1. **`send` not called** because the decision was ineligible.
2. **`send` called and acknowledged** per protocol.
3. **`send` failed or timed out**; the application **cannot be certain** whether the receiver processed the request.

Especially on timeouts, you cannot assume **"not sent"** merely because no reply arrived. That is why retries can cause duplicate deliveries without idempotency.

### 15.1. Idempotency Keys Computed in the Core

```java
static String welcomeKey(String customerId, LocalDate localDay) {
    return "welcome:" + customerId + ":" + localDay;
}
```

For the same customer and date:

\[
\operatorname{welcomeKey}(id,day)
=\operatorname{welcomeKey}(id,day).
\]

This is a **pure function**. You can test hundreds of cases without touching a live service.

### 15.2. Adapters Must Enforce Idempotency

Real systems often require:

- An outbox table with a **unique key**.
- Gateways supporting an **idempotency key**.
- A transaction persisting state and enqueuing the command together.
- Bounded retry policies with appropriate backoff.
- Persisted statuses (pending/sent/failed) for crash recovery.

These are **I/O design choices**; lambdas and `Optional<Notification>` alone cannot enforce them.

### 15.3. Testing Failures and Uncertain States

A fake can be configured to fail:

```java
NotificationGateway failingGateway = notification -> {
    throw new IllegalStateException("Simulated gateway failure");
};
```

Unit tests verify the service **propagates the error or translates it into a typed error result per contract**. Never interpret a simulated failure as proof that **no side effect occurred on the receiver** in a real environment.

### 15.4. Do Not Swallow All Errors into Default Values

```java
// ANTI-EXAMPLE: masks network failures as "customer not found".
try {
    return repository.findById(id);
} catch (RuntimeException ex) {
    return Optional.empty();
}
```

`Optional.empty()` should mean **not found** when that is the contract. I/O failures, access denied, malformed data, and timeouts need `Result<T,E>`, clear domain errors, or managed boundary exceptions.

## 16. Keep Scheduling and Sleep Out of the Pure Core

Checking "is it due yet?" should accept data:

```java
static boolean due(Instant now, Instant scheduledFor) {
    return !now.isBefore(scheduledFor);
}
```

**Waiting until that time** is a separate responsibility belonging to schedulers, threads, or queues.

### 16.1. Controllable Ways to Test Scheduling

Instead of:

```java
// ANTI-EXAMPLE:
// Thread.sleep(500);
// assertEquals(1, delivered.size());
```

you can:

- Use `Clock.fixed` to test **due-time decisions**.
- Use a **fake scheduler / virtual clock** that fires scheduled tasks when tests advance time.
- Separate **the worker handling a due job** from **the component deciding when jobs enter the queue**.
- Keep dedicated integration tests for the real scheduler with reasonable timeouts.

Do not assume `Clock.fixed` makes arbitrary scheduler libraries run faster or trigger tasks automatically: a scheduler responds to an injected `Clock` only if **the scheduler itself** is built to use it.

### 16.2. Retry/Backoff

When retry logic involves timing, split:

```text
pure:  nextDelay(attempt, policy) -> Duration
shell: scheduleRetry(command, nextDelay(...))
```

Delay calculation becomes trivial to test; the scheduler is tested via controllable fakes instead of sleeping in every unit test.

### 16.3. Timeouts and Elapsed-Time Measurement

Timeouts like "wait at most 200 ms" should measure elapsed time using a monotonic source. Wall-clock time can jump due to NTP syncs or system settings. For tight timeout tests, control **the timing source and scheduler** matching the API in use.

## 17. Concurrency: Injecting `Clock`/`Random` Is Still Not Enough

Replacing globals with interfaces **does not create thread safety**. Example:

```java
final class IncrementingRandom implements RandomSource {
    private int current;

    @Override
    public int nextInt(int bound) {
        if (bound <= 0) throw new IllegalArgumentException();
        return (current++) % bound;
    }
}
```

If two threads call this concurrently, `current++` lacks atomicity and ordering guarantees. Sequential unit tests pass cleanly, yet sharing this fake or implementation concurrently causes races.

### 17.1. A Shared Seed Does Not Imply Parallel Reproducibility

`java.util.Random` is thread-safe by specification, yet **which caller gets which sample** still depends on call timing. If the requirement is "the same ID always gets the same variant" regardless of schedule, design **a deterministic per-ID algorithm or item-keyed seed** and test its stability.

### 17.2. Concurrency Tests Have Separate Goals

Concurrency tests may check:

- Absence of races across concurrent requests.
- Never accidentally sharing non-thread-safe fakes.
- Preventing duplicate sends when two workers process the same idempotency key (requiring adapter/transaction enforcement).
- Snapshot consistency while source data updates.
- Cancellation/retry behavior when one task fails.

Injecting interfaces alone proves none of these. They demand concurrency contracts, atomic operations, and proper infrastructure/tests.

### 17.3. Pure Functions Are Usually Easier to Parallelize

`buildWelcome(Customer,Instant,int)` mutates no external state. Given stable/immutable inputs, many commands can be computed concurrently without contending on global accumulators.

Even then, **`gateway.send`** remains I/O with its own retry/idempotency contract. Never confuse purity of **the planning step** with exactly-once guarantees of **the execution step**.

## 18. API Design: Pass Values, Inject Interfaces, or Model Effects as Data?

The same need can be modeled at multiple levels:

| Need | Suitable Approach | Trade-Off |
|---|---|---|
| One deadline check | Pass `Instant now` | Pure, trivial to test; caller reads clock |
| Service with many time checks | Inject `Clock` | Controllable; service still reads clock |
| Scheduling retries | Scheduler port + `Duration` | Requires queue/schedule management |
| A/B decision | Pass `int draw` | Pure; caller generates draw |
| Multiple draws in workflow | Inject `RandomSource` | Testable via scripted fake; tracks state/calls |
| Pure simulation | `State → (Value, State')` | Explicit state threading; more plumbing |
| Data queries | Repository port | Fakeable in unit tests; still needs integration tests |
| Email/payment sends | Return `Command` for shell execution | Core easily testable; shell needs idempotency/error policy |

No single pattern fits every function. Generally:

1. **Pass already-read values into the core** for computation.
2. **Inject ports into the shell** when coordinating multi-step side effects.
3. **Use typed commands/results** to separate deciding from executing.

### 18.1. Avoid Giant Untyped "Context" Maps

```java
// Anti-example:
// Result run(Map<String,Object> globalContext);
```

An arbitrary bag of `Object` hides whether logic depends on time, RNG, DB, or feature flags, while risking runtime cast errors and misconfiguration. Typed dependencies or value-object inputs are much easier to test.

### 18.2. Avoid Over-Abstracting Where Nothing Varies

A pure function needing only `Instant now` rarely needs `TimeProviderFactory`, `ClockStrategy`, and `ClockResolver`. Abstraction should reflect **real variation points**—especially I/O boundaries—not force an interface on every class.

## 19. Common Testing Mistakes

| Mistake | Why It Causes Trouble | Better Approach |
|---|---|---|
| Calling `LocalDate.now()` in pure core | Tests depend on host clock/time zone | Pass `Instant` & `ZoneId`, or inject `Clock` at shell |
| Using `Thread.sleep` for deadline tests | Slow, flaky, scheduler-dependent | Fixed or controllable clocks |
| Using `new Random()` inside branching logic | Hard to test A/B branches reliably | Pass sample values or a random port |
| Testing rules via one seed and long sequence | Coupled to implementation's draw order | Test boundary values directly |
| Using fixed seeds for production tokens | Tokens become predictable | `SecureRandom` and proper security mechanisms |
| Fake repository behaves differently from real DB | Green unit tests while real adapter fails | Add contract and integration tests |
| Sharing mutable fake across threads | Concurrent tests race | Per-key or contractually thread-safe fakes |
| Asserting private helper call ordering | Brittle under refactoring | Assert only contract-level interactions |
| Swallowing exceptions into `Optional.empty()` | Masks I/O errors as "not found" | Explicit `Result`/error policy |
| Calling `now()` multiple times for one decision | Can straddle midnight/deadline rollover | Snapshot `Instant` once per business unit |
| Assuming gateway failure means not received | Timeout can occur after remote commit | Idempotency, outbox, reconciliation |
| Assuming DI makes code pure and thread-safe | Interfaces don't prevent side effects or aliasing | Control implementations and state |
| Requiring exact 70/30 counts across 100 draws | Flaky due to natural random variance | Deterministic rule tests + separate statistical checks |

### 19.1. Test Right Behavior, Not Rigid Implementation Details

If two service implementations both:

- Choose the right variant from the injected random value.
- Skip sending when ineligible.
- Send the right command with a stable key.

then refactoring from an `if` to `Optional.map/flatMap` or from lambdas to classes **should not fail tests** just because pure helper call order changed.

Conversely, sending a notification **before** checking eligibility is a real behavioral change that tests must catch.

## 20. Multi-Layer Testing Strategy

Divide tests into layers with clear responsibilities:

| Layer | Controlled Inputs | What It Verifies |
|---|---|---|
| Pure core | `Instant`, `ZoneId`, `draw`, value objects | Deadlines, eligibility, templates, idempotency keys |
| Shell/service | Fake repository/clock/random/gateway | Orchestration branches, call counts, no I/O when skipped |
| Adapter contract | Isolated test DB / mock HTTP server | Mapping, error translation, timeouts, response codes |
| Integration | Isolated environment with real services | Transactions, outbox, retries/idempotency |
| Concurrency | Controllable schedulers/harnesses where possible | Races, concurrent transactions, snapshots, ordering |
| Security/statistics | Specialized suites and domain criteria | Security RNG properties, statistical distributions |

### 20.1. Small, Fast Tests Should Form the Majority

When the core is pure, you can write extensive boundary tests without standing up infrastructure. That catches rule defects early and reduces how many integration tests are needed to check pure logic.

### 20.2. Property-Based Testing

For `expired(now,deadline)`, you can express properties:

\[
now < deadline \Rightarrow \neg expired(now,deadline).
\]

\[
now \ge deadline \Rightarrow expired(now,deadline).
\]

For `buildWelcome` with variants 0/1, verify:

- `recipientId` always matches the valid input customer ID.
- `idempotencyKey` depends solely on ID and local date.
- Identical input and variant always yield identical body.
- No command is emitted when ineligible (if planning API returns `Optional`).

Property-based tests check **key model invariants** rather than a few fixed strings.

### 20.3. Metamorphic Testing

When exact outputs are hard to specify for every input, test relations:

- Shifting `now` by one hour **within the same local calendar day** leaves the notification's idempotency key unchanged in the example model.
- Changing variant 0 to 1 **keeps recipient and key intact**, altering only body.
- Changing the customer's time zone can change the local day; tests must follow **the contract**, rather than assuming every zone sees the same date.

These checks expose logic accidentally reading hidden clocks or RNGs.

## 21. Refactoring Workflow from Hard-to-Test Code

Suppose legacy code calls `System.currentTimeMillis`, `Random`, and HTTP directly:

1. **Inventory side effects:** clocks, RNGs, databases, HTTP, logging, config. Separate reads from writes.
2. **Pick consistency boundaries:** one `Instant` per request, or fresh timestamps per step?
3. **Extract the pure core:** write value-taking functions returning `Decision`/`Command` without reading environment state.
4. **Define business-named ports:** `CustomerRepository`, `NotificationGateway`, `RandomSource`; use standard `Clock`.
5. **Inject dependencies** into the shell via constructors/parameters; never instantiate RNGs or gateways deep inside the core.
6. **Build small fakes:** fixed clock, scripted draws, in-memory repository, recording gateway.
7. **Test boundaries first:** before/at/after deadlines, time zones, boundary draws, empty sources, missing fields.
8. **Test interaction contracts:** no sends when skipped, call counts, payload/key accuracy, error paths, essential ordering.
9. **Keep real adapters at the edges** with integration tests for external protocols.
10. **Design retry/idempotency and thread safety** before concurrent execution.
11. **Do not optimize by guessing:** once right, measure allocation costs, I/O latency, or abstraction complexity.

Aim to read every test like a clear specification:

```text
Given (customer, now, draw)
When  pure business rule is evaluated
Then  expected decision is returned

Given (repository fake, fixed clock, scripted RNG, gateway spy)
When  service runs once
Then  expected effects are requested through the ports
```

This turns tests into **readable contracts**, instead of fragile workarounds trying to coax the system into returning the right answer.

## 22. Self-Check Exercises

**Question 1.** Why can a function calling `Instant.now()` internally return different answers for the exact same `deadline`? Rewrite the signature to be pure.

**Question 2.** Distinguish `Clock.fixed` from `Clock.offset`. If `Clock.offset` wraps a live ticking clock, does it become fixed automatically?

**Question 3.** A business rule states "expires **at the exact deadline**." Should you use `now.isAfter(deadline)` or `!now.isBefore(deadline)`? Give three boundary test cases.

**Question 4.** Why can `LocalDate.now()` cause tests to differ between a UTC machine and a machine set to `Asia/Ho_Chi_Minh`?

**Question 5.** Write a pure function taking `Instant` and `ZoneId` and returning `LocalDate`. For `2026-12-01T17:30:00Z`, what is the date in Vietnam?

**Question 6.** Why should unit tests avoid `Thread.sleep(1000)` to test deadlines? What is the alternative?

**Question 7.** Explain why `new Random(42L)` makes a sequential run reproducible yet fails to guarantee each item gets the same draw under parallel processing.

**Question 8.** Write a `RandomSource` interface with `nextInt(int bound)`. What preconditions must a scripted fake verify?

**Question 9.** Compare passing `int draw` into a pure function vs. injecting `RandomSource` into a shell.

**Question 10.** In `State → (Value,State')`, why does calling again with the same `State` return the same value, and how do you obtain the next sample?

**Question 11.** An app uses `new Random(123L)` to generate password-reset tokens. What is the flaw, and what source should be used instead?

**Question 12.** Distinguish unit tests with a fake repository from integration tests with a real database adapter. Which one tests transactions and isolation?

**Question 13.** The core outputs a `Notification` with an `idempotencyKey` derived from ID and local date. Does that alone prevent duplicate sends under concurrent requests?

**Question 14.** In `deliverWelcome` (Section 11), why is randomness sampled only after `eligible` returns true? What must tests check for ineligible users?

**Question 15.** A gateway throws a timeout after the receiver already processed the notification. Can you assume the notification was not sent? Why or why not?

**Question 16.** Why is `Optional.empty()` inappropriate when callers must distinguish "record not found" from "database timeout"?

**Question 17.** A fake `RandomSource` increments `current++` and is shared across two threads. Does using an interface make it thread-safe? How can it be improved?

**Question 18.** Given rule `draw < 70 ? A : B` on `[0,99]`, list at least six useful test inputs and expected results.

**Question 19.** When should unit tests assert exact call counts and port call ordering? When do those assertions make tests brittle?

**Question 20.** Design two test layers for a promotion-sending feature: what does the pure-core layer test, and what does the shell layer with fakes test?

<details>
<summary>Suggested Answers</summary>

1. Because the real clock is a hidden input varying by call time. Write `expired(Instant now, Instant deadline)` so output depends on explicit data.
2. `Clock.fixed` always returns the same instant. `Clock.offset` shifts the wrapped clock's instant; if the base clock ticks, the offset clock still ticks.
3. Use `!now.isBefore(deadline)`. Test `deadline.minusNanos(1)`, exact `deadline`, and `deadline.plusNanos(1)`.
4. One UTC instant can fall on two different local calendar dates. Pass `Instant` and business `ZoneId` instead of relying on the host's default time zone.
5. `instant.atZone(zone).toLocalDate()`. In `Asia/Ho_Chi_Minh`, it is `2026-12-02`.
6. Sleeping depends on OS schedulers, slows suites down, and flakes. Use `Clock.fixed`/explicit `Instant`s or controllable fake schedulers.
7. RNGs hold mutable state; worker consumption order varies with scheduling. Use per-item seeded/deterministic derivation when order independence is required.
8. `interface RandomSource { int nextInt(int bound); }`. Fakes should reject non-positive bounds, out-of-range scripted values `[0,bound)`, and more calls than scripted.
9. Passing `draw` keeps the core pure for direct rule testing. Injecting `RandomSource` lets the shell sample at the boundary and verify interaction rules.
10. Because state-threaded PRNGs are deterministic functions. To get the next sample, pass the `nextState` returned by the previous draw.
11. `Random` with a predictable seed makes tokens guessable; use `SecureRandom` or an appropriately designed cryptographic source.
12. Fake unit tests check orchestration and logic; transactions and isolation must be checked via adapter/integration tests against a real supporting engine.
13. No. Stable keys need database unique constraints, outboxes, gateway support, or an idempotency protocol to block duplicates.
14. Avoids unnecessary RNG draws and clarifies effect ordering. Tests must assert `nextInt` is not called and `gateway` is not called.
15. No. Timeouts can happen after remote execution. Handle with idempotency, reconciliation, and safe retry policies.
16. Empty carries no failure reason; use typed error results (`Result`/`Either`) or managed exceptions to distinguish causes.
17. No. `current++` has a data race. Use unshared fakes, per-key fakes, or properly synchronized/atomic implementations.
18. E.g., `0 → A`, `1 → A`, `69 → A`, `70 → B`, `99 → B`, `100 → error`, `-1 → error`.
19. When interactions belong to the contract: "no sends on missing data," "read before send," "one send per invocation." Never lock down unobservable internal helper order or implementation names.
20. Pure core: dates/time zones/boundaries, variant selection, body, idempotency key from values. Shell: lookup, clock read timing, RNG drawn only when eligible, gateway receives right command, errors handled per contract.

</details>

## Key Takeaways

- **Time, randomness, and I/O are external dependencies.** Hiding them inside business logic makes tests environment-dependent and non-reproducible.
- **Functional core / imperative shell** separates **observing the world** from **making value-based decisions** and **executing side effects**.
- Use **`Clock`** in the shell and **`Instant`/`ZoneId`** in the pure core. Test with `Clock.fixed` and boundary timestamps instead of `Thread.sleep`.
- For randomness, separate **sampling source** from **selection rules**. Seeds aid sequential replay; scripted fakes verify exact branches and draw counts.
- **Test RNGs never replace `SecureRandom` in production** for security secrets, and fixed seeds do not automatically make parallel execution reproducible.
- Model I/O via **ports** with clear names and types; fakes/spies verify orchestration, while adapter/integration tests verify real protocols.
- **Idempotency keys are stable data**, not an automatic exactly-once guarantee. Retries, timeouts, transactions, and concurrency still require dedicated mechanisms.
- **Test behavior against the contract:** right values, right timing/domain, right branches, right counts of critical side effects, and right error policies—avoiding coupling tests to unrelated implementation details.
