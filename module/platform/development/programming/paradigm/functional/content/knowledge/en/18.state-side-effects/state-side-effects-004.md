# Replacing Clocks and Random Sources with Controllable Dependencies

## Learning Objectives

In **Functional Programming**, a pure function given the same inputs returns the same result and causes no observable side effects. However, business code often needs to know the **current timestamp** or a **random value** to decide: has a promotion expired yet, is a login session still valid, or should an experiment branch be selected?

If business functions call `Date.now()` or `Math.random()` directly, their results depend on factors **that do not appear in their signatures**. Replacing clocks and random sources with **controllable dependencies** lets us keep business logic easy to reason about, reproducibly testable, and cleanly separated from environment interaction.

After this lesson, learners will be able to:

- Recognize reading the clock and random sources as **implicit inputs** that affect a function's determinism.
- Refactor functions calling `Date.now()`/`Math.random()` directly into pure computations taking time and drawn values as parameters.
- Design two dependency ports `Clock` and `RandomSource`, then pass adapters for real or test environments.
- Write deterministic tests at boundary timestamps, verifying how many times the clock is read and random numbers are drawn.
- Distinguish a real-time clock (*wall clock*) from an interval-measuring clock (*monotonic clock*) and know when to use each.
- Recognize the limits of pseudo-random generators, reproducibility, security, and stable A/B bucketing.
- Explain where these techniques fit within the **functional core – imperative shell** architecture, immutable data, and side-effect management.

## 1. What Do Clocks and Randomness Make Results Depend On?

Consider two functions:

```ts
function isExpired(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

function shouldShowFeature(probability: number): boolean {
  return Math.random() < probability;
}
```

Even when passing the same `expiresAtMs`, `isExpired` can return `false` and later `true` as time passes. Even when passing the same `probability`, `shouldShowFeature` can return different results on two consecutive calls.

This is not necessarily **wrong** behavior. It is required behavior in many systems. The problem is that the environment dependency is **hidden**:

| Function | Inputs shown in signature | Inputs actually affecting result | Consequence |
| --- | --- | --- | --- |
| `isExpired(expiresAtMs)` | Expiration timestamp | Expiration timestamp **and current time** | Tests can change outcome depending on when they run |
| `shouldShowFeature(p)` | Probability `p` | `p` **and drawn value** | Cannot predict the exact outcome of a single call |
| `priceWithTax(amount, rate)` | Amount, tax rate | Only parameters, if pure | Same inputs yield the same result |

When turning environment inputs into parameters, we can write:

```ts
function isExpiredAt(
  expiresAtMs: number,
  nowMs: number,
): boolean {
  return nowMs >= expiresAtMs;
}

function shouldShowFeatureForDraw(
  probability: number,
  draw: number,
): boolean {
  return draw < probability;
}
```

The new functions **do not read** the clock or random source themselves. For valid input values, the output is determined entirely by parameters.

**We do not remove clocks or randomness from the program.** We simply move obtaining environment values to the **outer boundary**, then pass those values into the core for computation.

### 1.1. In What Sense Is This a Side Effect?

A function calling `Date.now()` or `Math.random()` does not necessarily mutate objects or write files, yet it **observes mutable environment state**. Therefore, without expressing that dependency as an argument, the function is not deterministic in its declared parameters and cannot freely be replaced by a fixed result.

In FP, what matters is **being able to reason from given inputs** (*referential transparency*) and clarity about effects. Reading an external source can be organized as an effect at the boundary, while business decisions on the read values become pure functions.

## 2. Common Code Smell: Calling Directly Inside Business Logic

Suppose a system has an experimental feature active only during a time window and rolled out to a fraction of participants.

```ts
type Offer = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  rolloutRate: number;
}>;

function decideOfferUncontrolled(offer: Offer): string {
  if (
    Date.now() < offer.startsAtMs ||
    Date.now() >= offer.endsAtMs
  ) {
    return "not-running";
  }

  return Math.random() < offer.rolloutRate
    ? "treatment"
    : "control";
}
```

This snippet mixes **business rules** with **how the environment is read**, and contains a subtle issue: `Date.now()` is called twice. If the program runs right across a time boundary, the two comparisons can use **two different timestamps**, making the decision harder to explain.

Other difficulties:

- Expiration tests can fail when executed close to the deadline.
- You cannot reliably choose an experiment branch without interfering with global APIs.
- You have to monkey-patch global `Date.now` or `Math.random` for mocking, easily affecting other computations and tests.
- There is no clear place to control draw counts or monitor how random selection happens.
- When analyzing a past decision, the system struggles to tell which exact **timestamp** and **draw value** produced that decision.

Improvement goal: **read time once**, call the random source only when actually needed, and have business logic use explicit input values.

## 3. Step One: Extracting Logic into Pure Functions

We keep the `Offer` structure from the previous section, with conventions:

- The active window is **half-open** `[startsAtMs, endsAtMs)`: inclusive of start time, exclusive of end time.
- `rolloutRate` is in `[0, 1]`: `0` selects nobody, `1` selects everyone given a valid draw.
- `draw` is assumed to be in `[0, 1)` and finite.

```ts
function isOfferActiveAt(
  offer: Offer,
  nowMs: number,
): boolean {
  return nowMs >= offer.startsAtMs &&
    nowMs < offer.endsAtMs;
}

type Group = "treatment" | "control";

function groupForDraw(
  rolloutRate: number,
  draw: number,
): Group {
  return draw < rolloutRate ? "treatment" : "control";
}
```

These are two **pure functions**: they do not call the clock, draw new numbers, update external variables, or perform I/O.

```ts
const offer: Offer = {
  startsAtMs: Date.parse("2026-12-07T00:00:00.000Z"),
  endsAtMs: Date.parse("2026-12-08T00:00:00.000Z"),
  rolloutRate: 0.25,
};

isOfferActiveAt(offer, offer.startsAtMs); // true
isOfferActiveAt(offer, offer.endsAtMs);   // false

groupForDraw(0.25, 0.10); // "treatment"
groupForDraw(0.25, 0.25); // "control"
groupForDraw(0, 0);       // "control"
groupForDraw(1, 0.999);   // "treatment"
```

Timestamps are written as ISO 8601 strings ending with `Z` to denote UTC. `Date.parse(...)` in data declarations merely converts a **fixed timestamp** into a number; it does not access the current time. In production, time inputs should be validated at the input boundary.

### 3.1. Deterministically Testing Boundary Timestamps

| `nowMs` | `isOfferActiveAt` result | Explanation |
| --- | --- | --- |
| `startsAtMs - 1` | `false` | Not started yet |
| `startsAtMs` | `true` | Becomes active |
| `endsAtMs - 1` | `true` | Still active |
| `endsAtMs` | `false` | Expired |
| `endsAtMs + 1` | `false` | Past end time |

There is no need to run tests at a specific real-world hour. Because time is a parameter, we can construct all boundary cases quickly and reproducibly.

### 3.2. When Can a Pure Function Still Be Wrong?

A pure function does not imply **business correctness**. For instance, if `endsAtMs <= startsAtMs` or `rolloutRate > 1`, `isOfferActiveAt` and `groupForDraw` still return results, even though the input data violated the contract.

We can guard data at the boundary:

```ts
function validateOffer(offer: Offer): void {
  if (
    !Number.isFinite(offer.startsAtMs) ||
    !Number.isFinite(offer.endsAtMs) ||
    offer.endsAtMs <= offer.startsAtMs ||
    !Number.isFinite(offer.rolloutRate) ||
    offer.rolloutRate < 0 ||
    offer.rolloutRate > 1
  ) {
    throw new RangeError("Invalid offer parameters");
  }
}

function validateDraw(draw: number): void {
  if (
    !Number.isFinite(draw) ||
    draw < 0 ||
    draw >= 1
  ) {
    throw new RangeError("draw must be in [0, 1)");
  }
}
```

In systems that represent validation errors as data, these two functions can return `Result<ValidOffer, ValidationError>` or `Result<UnitDraw, ValidationError>` instead of throwing exceptions. Choosing `throw` vs. `Result` is a decision about the **error-handling contract**; decoupling time/randomness dependencies does not force a single mechanism.

## 4. Step Two: Defining Replaceable Dependencies

Instead of having code call environment APIs in many places, we define two small **ports**:

```ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

type RandomSource = Readonly<{
  nextUnit: () => number;
}>;
```

These are **behavioral contracts**:

- `Clock.nowMs()` returns milliseconds since the Unix epoch for the current wall time at the call.
- `RandomSource.nextUnit()` returns a finite number in `[0, 1)`.
- Consumers do not need to know how a specific instance obtains time or randomness.
- Having the method does not guarantee an instance obeys the value domain: adapters and inputs still must be validated or justified.

### 4.1. Adapters for the Real Environment

```ts
const systemClock: Clock = {
  nowMs: () => Date.now(),
};

const systemRandom: RandomSource = {
  nextUnit: () => Math.random(),
};
```

This is where code **actually reads** the runtime's clock and pseudo-random source. These functions are **impure** with respect to their visible inputs, but side effects / external inputs have been **isolated to a clear area**.

`Math.random()` fits certain non-security sampling scenarios, but is **unsuitable for generating auth codes, tokens, cryptographic nonces, or secret keys**. Security will be analyzed separately.

### 4.2. Orchestration: Read Once, Draw Only When Needed

```ts
type OfferDecision =
  | Readonly<{
      kind: "not-running";
      checkedAtMs: number;
    }>
  | Readonly<{
      kind: "control" | "treatment";
      checkedAtMs: number;
    }>;

function evaluateOffer(
  offer: Offer,
  clock: Clock,
  random: RandomSource,
): OfferDecision {
  validateOffer(offer);

  // Capture exactly one timestamp for the whole decision.
  const checkedAtMs = clock.nowMs();

  if (!Number.isFinite(checkedAtMs)) {
    throw new RangeError("Clock returned an invalid timestamp");
  }

  if (!isOfferActiveAt(offer, checkedAtMs)) {
    return { kind: "not-running", checkedAtMs };
  }

  // Only consume randomness when the offer is active.
  const draw = random.nextUnit();
  validateDraw(draw);

  return {
    kind: groupForDraw(offer.rolloutRate, draw),
    checkedAtMs,
  };
}
```

`evaluateOffer` is the **orchestration layer**, not a pure function, because it invokes dependencies whose results can vary with the environment. The core logic `isOfferActiveAt` and `groupForDraw` remains pure.

This organization is commonly called **functional core – imperative shell**:

```mermaid
flowchart LR
    Env["External environment"] --> Clock["Clock.nowMs"]
    Env --> RNG["RandomSource.nextUnit"]
    Clock --> Shell["evaluateOffer: orchestration"]
    RNG --> Shell
    Shell --> Core["isOfferActiveAt / groupForDraw: pure functions"]
    Core --> Decision["OfferDecision"]
```

In a real application, the caller can inject `systemClock` and `systemRandom` into `evaluateOffer` when initializing a service or handling a request. In tests, we replace them with controllable adapters without changing business code.

### 4.3. Why Not Call `clock.nowMs()` at Every Statement?

A decision should have a **single consistent observation snapshot**, unless business logic genuinely needs multiple time readings. Reading twice allows a program running right at a day rollover or expiration boundary to compare against two different values.

The same logic applies to random values: if a rule requires **one draw**, draw **once** and pass the result; do not silently call the random source multiple times within a conditional expression.

## 5. Step Three: Using a Fake Clock in Tests

A simple fake `Clock` can return the same value across all calls:

```ts
const fixedClock = (atMs: number): Clock => ({
  nowMs: () => atMs,
});

const today = Date.parse("2026-12-07T12:00:00.000Z");
const yesterday = Date.parse("2026-12-06T12:00:00.000Z");

const withinWindow = fixedClock(today);
const outsideWindow = fixedClock(yesterday);
```

Behavior tests:

```ts
import assert from "node:assert/strict";

const alwaysLow: RandomSource = {
  nextUnit: () => 0.10,
};

const accepted = evaluateOffer(
  offer,
  withinWindow,
  alwaysLow,
);

assert.deepStrictEqual(accepted, {
  kind: "treatment",
  checkedAtMs: today,
});

const notStarted = evaluateOffer(
  offer,
  outsideWindow,
  alwaysLow,
);

assert.deepStrictEqual(notStarted, {
  kind: "not-running",
  checkedAtMs: yesterday,
});
```

The test does not depend on the machine's current time. It does not need to wait until tomorrow and produces the same result on repeated runs.

### 5.1. Testing Expiration Boundaries

```ts
const justBeforeEnd = fixedClock(offer.endsAtMs - 1);
const atEnd = fixedClock(offer.endsAtMs);

assert.equal(
  evaluateOffer(offer, justBeforeEnd, alwaysLow).kind,
  "treatment",
);

assert.equal(
  evaluateOffer(offer, atEnd, alwaysLow).kind,
  "not-running",
);
```

These two cases verify the half-open time interval contract `[start, end)`, avoiding off-by-one errors at expiration.

### 5.2. Verifying the Random Source Is Not Called at the Wrong Time

An advantage of injected dependencies is that we can test **interaction behavior with the environment**, not only outputs.

```ts
const mustNotDraw: RandomSource = {
  nextUnit: () => {
    throw new Error("Must not draw when offer is not running");
  },
};

const result = evaluateOffer(
  offer,
  fixedClock(offer.endsAtMs),
  mustNotDraw,
);

assert.equal(result.kind, "not-running");
// No error thrown: evaluateOffer skipped random.
```

To verify how many times the clock is called, use a counting fake:

```ts
let clockReads = 0;

const countedClock: Clock = {
  nowMs: () => {
    clockReads += 1;
    return today;
  },
};

evaluateOffer(offer, countedClock, alwaysLow);

assert.equal(clockReads, 1);
```

The fake has mutable state (`clockReads`), but it is **intentionally scoped inside the test** to verify interaction. Do not confuse "a controllable fake" with "the fake itself is a pure function."

## 6. Simulated Random Sources: Value Sequences and Seeded Generators

A random source in tests usually needs to simulate two scenarios: **known predetermined values** and **a sequence of values across multiple calls**.

### 6.1. Fake Returning a Fixed Value

```ts
const fixedRandom = (draw: number): RandomSource => ({
  nextUnit: () => draw,
});

evaluateOffer(offer, fixedClock(today), fixedRandom(0.01));
// treatment because 0.01 < 0.25

evaluateOffer(offer, fixedClock(today), fixedRandom(0.90));
// control because 0.90 >= 0.25
```

We can test both branches precisely without running tests hundreds of times hoping `Math.random()` produces the desired values.

### 6.2. Fake Returning a Sequence of Values in Order

```ts
function sequenceRandom(values: readonly number[]): RandomSource {
  let index = 0;

  return {
    nextUnit: () => {
      if (index >= values.length) {
        throw new Error("Exhausted test random sequence");
      }

      const value = values[index];
      index += 1;
      return value;
    },
  };
}

const scripted = sequenceRandom([0.05, 0.50, 0.24]);

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "treatment"

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "control"

evaluateOffer(offer, fixedClock(today), scripted).kind;
// "treatment"
```

If the program accidentally draws more times than specified, the fake throws when the sequence runs out. This catches **changes in random consumption count** that alter behavior.

**Limitation:** a scripted sequence source holds internal state. Results depend on **call order**; sharing the same instance across tests running concurrently can cause interference. Initialize a separate fake per test.

### 6.3. Seeded Pseudo-Random Number Generator

When many random values are needed **while remaining reproducible**, we can use a *pseudo-random number generator* (PRNG) initialized with a seed.

Small algorithm example to illustrate the idea (not for security):

```ts
function seededRandom(seed: number): RandomSource {
  let state = seed >>> 0;

  return {
    nextUnit: () => {
      state =
        (Math.imul(state, 1664525) + 1013904223) >>> 0;

      // Convert 32-bit integer into [0, 1).
      return state / 4294967296;
    },
  };
}

const firstRun = seededRandom(1234);
const secondRun = seededRandom(1234);

const a = [firstRun.nextUnit(), firstRun.nextUnit()];
const b = [secondRun.nextUnit(), secondRun.nextUnit()];

// a and b contain the same two numbers in the same order.
```

Reproducibility depends on **the same algorithm, the same seed, and the same number and order of calls**. Inserting an extra `nextUnit()` call in the middle shifts all subsequent draws. The generator in the example is deterministic, yet **not cryptographically secure**; use it only for learning, simulation, or testing.

### 6.4. Controlled Randomness Does Not Mean Good Randomness

A source can return values in `[0, 1)` while still having poor or biased distribution. The `nextUnit()` contract in this example only describes the **value domain**; it does not prove values are independent or uniformly distributed.

If an algorithm requires sampling with specific statistical guarantees, one must additionally specify source quality, distribution transformation methods, and appropriate testing. In business-rule tests, fixed fakes are usually better than flaky probabilistic tests.

## 7. When Do You Need a Wall Clock vs. a Monotonic Clock?

Not all uses of time serve the same purpose.

### 7.1. Wall Clock: Knowing What Date and Time It Currently Is

`Date.now()` returns milliseconds since the Unix epoch. Use it for:

- Checking whether a token/offer has expired.
- Recording event timestamps and record creation times.
- Comparing against scheduled times stored as timestamps.

However, a wall clock can jump due to time synchronization, system clock edits, or environment policies. Therefore, **the difference between two `Date.now()` calls is not ideal for measuring elapsed duration**.

### 7.2. Monotonic Clock: Measuring Duration

In browsers and many JavaScript runtimes, `performance.now()` is more suitable for measuring elapsed time between two points within the same execution context:

```ts
type MonotonicClock = Readonly<{
  elapsedMs: () => number;
}>;

const systemMonotonicClock: MonotonicClock = {
  elapsedMs: () => performance.now(),
};

function measureDuration<A>(
  clock: MonotonicClock,
  operation: () => A,
): Readonly<{ value: A; durationMs: number }> {
  const start = clock.elapsedMs();
  const value = operation();
  const end = clock.elapsedMs();

  return { value, durationMs: end - start };
}
```

`measureDuration` is an **orchestration** function because it reads a clock; it is not a pure function even when `operation` is pure. The example only measures duration when `operation` succeeds; if `operation` throws and duration still must be recorded, design with `try/finally` or `Result`.

**Do not swap them arbitrarily:** a Unix epoch timestamp and milliseconds measured from `performance.now()`'s own origin have **different reference epochs**. Never compare a `performance.now()` value directly against an `expiresAtMs` obtained from `Date.now()` to decide expiration.

### 7.3. Timezone and Unit Issues

- `Date.now()` returns **milliseconds**, while some APIs return **seconds**. Mixing up units shifts timestamps by a factor of 1,000.
- Time strings without explicit timezones are easily misinterpreted; use UTC format with `Z` for absolute timestamps when appropriate.
- Formatting dates/times in a local timezone is a **presentation step**, not something to mix into core timestamp comparisons.
- If client and server clocks drift apart, critical decisions (transaction expiration, access control) typically need timestamps from an **authoritative source**; injection alone does not fix clock synchronization.

## 8. Randomness for User Experience Differs from Randomness for Security

The `RandomSource.nextUnit()` interface works for illustrating experiment bucketing or ordinary random effects, but **must not be used for security tokens**.

Dangerous example:

```ts
// DO NOT use this to generate real auth tokens.
const insecureToken = (): string =>
  Math.random().toString(36).slice(2);
```

`Math.random()` is not designed to resist prediction by attackers. Likewise, a fixed-seed PRNG meant for testing is completely unsuitable for generating secrets.

For security-sensitive data, separate the **dependency type** by required capability:

```ts
type SecureRandomBytes = Readonly<{
  generateBytes: (size: number) => Uint8Array;
}>;

const browserSecureRandom: SecureRandomBytes = {
  generateBytes: (size) => {
    if (!Number.isInteger(size) || size < 0) {
      throw new RangeError("size must be a non-negative integer");
    }

    const bytes = new Uint8Array(size);
    crypto.getRandomValues(bytes);
    return bytes;
  },
};
```

`crypto.getRandomValues` provides cryptographically strong random values from the platform (in environments supporting Web Crypto). This only illustrates a **dedicated port and a more suitable source**; real token design must also account for length, encoding, API limits, predictability, expiration, and token storage/protection. Specific cryptographic APIs vary by runtime.

**Do not use test fakes or seeded PRNGs in secret-issuing production systems.** If a step using a cryptographic source needs testing, inject a fake adapter **only in tests** and ensure production configuration selects the secure implementation.

## 9. A/B Bucketing: Drawing Every Time Differs from Stable Assignment

`evaluateOffer` above draws a new value **on every call**. This is useful when decisions are allowed to vary across uses. However, if an A/B system requires **each user to remain in the same group**, calling `random.nextUnit()` on every request does not satisfy the requirement.

For example:

```text
Request 1 from user A → draw = 0.11 → treatment
Request 2 from user A → draw = 0.82 → control
```

Two visits can give an inconsistent experience. When business logic requires stable bucketing, you can:

- Assign a group once and **persist the assignment** keyed by user ID and experiment version.
- Or use a **well-defined stable hash function** over participant key, salt, and experiment version to map to a group.

If using hashing, specify the algorithm, key normalization, salt, version, and output range. Changing the algorithm or salt can re-bucket all participants. Distribution, privacy, and identifier handling must also be considered.

The key is to distinguish:

| Need | Suitable approach |
| --- | --- |
| Fresh random effect each time | Injected RNG source sampled on each call |
| Reproducible random decisions in tests | Fake RNG or seeded PRNG |
| Sticky bucketing across multiple requests | Assign once and persist, or versioned stable bucketing function |
| Unpredictable tokens/nonces | Cryptographic random source with a dedicated contract |

Using a single `RandomSource` interface for every purpose can hide critical differences. Dependency design should **express security and stability requirements explicitly**, not just "needs a random number."

## 10. Injecting Dependencies via Parameters vs. Passing Environment Values as Data?

These two approaches are closely related but suit different boundaries.

### 10.1. Passing Values Directly into Pure Functions

```ts
function canUseCoupon(
  nowMs: number,
  expiresAtMs: number,
): boolean {
  return nowMs < expiresAtMs;
}

function sampleByDraw(
  draw: number,
  probability: number,
): boolean {
  return draw < probability;
}
```

Pros: inputs are fully visible; functions are easy to reason about, reuse, and test. Cons: the outer layer must decide how to obtain the timestamp and random number before calling.

**Prefer this style for pure business rules** when the contract only needs a timestamp or a draw.

### 10.2. Injecting Adapters When Code Orchestrates the Environment

```ts
function decideWithDependencies(
  offer: Offer,
  deps: Readonly<{
    clock: Clock;
    random: RandomSource;
  }>,
): OfferDecision {
  return evaluateOffer(offer, deps.clock, deps.random);
}
```

Pros: simple configuration for real and test environments; adapters can be swapped without modifying business logic. Cons: the orchestration function still depends on the order and count of adapter calls, so it is **not a pure function**.

Avoid creating a giant `Dependencies` object containing dozens of services passed everywhere when each function only needs time. **The smaller and more specific the dependency, the clearer its reason to exist.**

### 10.3. Returning Data or Actions Instead of Executing Immediately

In some FP designs, the core can also **return descriptions of decisions/actions**, leaving an outer layer to perform I/O:

```ts
type AuditEvent = Readonly<{
  kind: "OfferEvaluated";
  checkedAtMs: number;
  group: OfferDecision["kind"];
}>;

function toAuditEvent(decision: OfferDecision): AuditEvent {
  return {
    kind: "OfferEvaluated",
    checkedAtMs: decision.checkedAtMs,
    group: decision.kind,
  };
}

// This is a pure transformation from decision to audit data.
// Writing the event to logs/database happens in an outer layer.
```

Representing effects as data makes logging and event emission controllable; it does not mean the application can skip executing the real effects at the final step.

## 11. Common Mistakes When Controlling Time and Randomness

1. **Injecting dependencies while still calling `Date.now()` in another branch.** This leaves hidden inputs, keeping tests non-deterministic.
2. **Reading the clock multiple times for one decision.** Rules can compare against two different timestamps across an expiration boundary.
3. **Comparing `performance.now()` against Unix epoch deadlines.** The two time sources have different reference origins.
4. **Confusing seconds with milliseconds.** An external timestamp can look valid yet be drastically wrong in meaning.
5. **Using `Math.random()` to create security tokens.** It is not a CSPRNG.
6. **Using a seeded PRNG to generate secret data.** Reproducibility helps tests but makes values predictable.
7. **Treating fakes as pure functions.** Counting or scripted-sequence fakes still hold internal state; initialize them separately and manage call order.
8. **Assuming injection automatically guarantees correctness.** Adapters can return numbers outside `[0,1)`, non-finite timestamps, or skewed clocks.
9. **Using per-request draws for bucketing that must be stable.** Users can flip back and forth between experiment groups.
10. **Overusing global mocks.** Overriding global `Date.now`/`Math.random` can affect other tests, especially under parallel execution.
11. **Assuming a function taking `Clock` is pure.** If it calls `clock.nowMs()`, its output still depends on the injected adapter's environment; only the core receiving a **timestamp value** is pure.
12. **Failing to define boundary conditions.** `now >= expiresAt` and `now > expiresAt` differ at the exact expiration instant; define the convention clearly.

## 12. Practice Exercises

**Exercise 1 — Detecting hidden inputs.** Read the following function and explain why it cannot be considered pure by its signature:

```ts
const priceAt = (base: number): number =>
  new Date().getHours() >= 18 ? base * 0.9 : base;
```

Rewrite it as a pure function taking the **hour used for the decision** as a parameter. State what must be considered if the program runs across multiple timezones.

**Exercise 2 — Checking expiration.** Write `isExpiredAt(expiresAtMs, nowMs)` with the rule that it expires when `nowMs >= expiresAtMs`. Create four tests covering just before, equal to, just after, and long before the deadline.

**Exercise 3 — Injection.** Define `Clock` and `RandomSource`. Write an orchestration function that uses one `Clock.nowMs()` call and only calls `RandomSource.nextUnit()` if the campaign is within its active window.

**Exercise 4 — Scripted fake.** Write a `sequenceRandom` returning `[0.1, 0.8, 0.3]` and throwing an error if called a fourth time. Use the fake to test a feature with rollout rate `0.5`.

**Exercise 5 — Clocks.** Given `expiresAtMs` as a Unix epoch timestamp, explain why it should not be compared directly against `performance.now()`. Propose which time source to use for measuring **HTTP request latency** and which for checking **session expiration**.

**Exercise 6 — Stable bucketing.** A user is placed into an experiment group on each login. Why is calling a fresh `Math.random()` each time unsuitable if the user must stay in the same group throughout the campaign? Propose two ways to maintain group stability.

**Exercise 7 — Security.** Why should `seededRandom(1234)` not be used to generate auth codes? Define a dedicated port for random bytes with higher security requirements.

**Exercise 8 — Pure boundary.** In `evaluateOffer`, identify which statements belong to **reading the environment** and which functions are **pure business processing**. If `checkedAtMs` and `draw` were both moved into parameters of a new function, what data contracts would that new function need to assume?

### Answer Hints

- **Exercise 1:** `new Date()` reads the environment's current time and local timezone; write `priceAtHour(base, hour)` and extract `hour` in the outer layer according to the defined business timezone.
- **Exercise 2:** Before deadline returns `false`; at and after deadline return `true`; same arguments always yield the same result.
- **Exercise 3:** Call `Clock.nowMs()` once, check `isOfferActiveAt`, and only then call the RNG if needed; never call RNG for the `not-running` state.
- **Exercise 4:** With rate `0.5`, three calls yield `treatment`, `control`, `treatment`; the fourth call must throw a test error.
- **Exercise 5:** Unix timestamps and `performance.now()` origins differ. Use a monotonic source for measuring duration, and a reliable wall clock for expiration checks.
- **Exercise 6:** Assign once and persist; or use a stable bucketing function over user key, salt, and campaign version.
- **Exercise 7:** Fixed seed makes the output sequence predictable; use a port like `SecureRandomBytes` backed by the platform's cryptographic implementation.
- **Exercise 8:** `clock.nowMs()` and `random.nextUnit()` are environment read points; `isOfferActiveAt` and `groupForDraw` are pure. Needs finite `nowMs`, valid time range, `rolloutRate ∈ [0,1]`, and `draw ∈ [0,1)`.

## Conclusion

**Replacing clocks and random sources with controllable dependencies is how we turn environment inputs from "hidden" into "explicit."** Current timestamps and random draws are still obtained at the system boundary, but business logic should treat them as data. As a result, we can write pure functions, deterministically test boundary timestamps and probabilistic branches, control dependency call counts, and organize side effects cleanly.

In practice, distinguish **wall clocks from monotonic clocks**, **pseudo-randomness for simulation from cryptographic randomness for protecting secrets**, and **per-call draws from stable bucketing**. Injection is a design tool; correctness comes from clearly specified contracts for time, randomness, security, data, and business rules.
