# Incrementally Refactoring Processing into Pure Functions

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **pure function**, the **functional core**, the **imperative shell**, and a function that only "looks pure" due to hidden implicit parameters.
2. Inventory the **side effects** of legacy code: database, HTTP, files, logs, time, randomness, caches, shared mutable state, concurrency, exceptions, and call ordering.
3. Choose **a small, low-risk slice** to separate computation from I/O instead of rewriting the entire application at once.
4. Design **typed, immutable inputs and outputs**, with explicit units, schemas, preconditions, errors, and versions.
5. Incrementally transition a "read data → decide → write effects" flow to **"gather snapshot → compute pure function → validate/commit"** without breaking transactional contracts.
6. Pass **clock, random seed, policy, and configuration** across processing boundaries without turning them into hidden dependencies.
7. Maintain correctness when changing data layouts, batching, SoA/ECS, or SIMD: **pure functions do not automatically guarantee locality or performance**, yet they clarify the transformation and enable independent testing.
8. Use **golden tests, characterization tests, differential tests, feature flags, shadow mode, and canaries** to protect behavior during migration.
9. Identify the limits of pure functions: **atomicity, authorization, idempotency, duplicate messages, concurrency, and data ownership** must still be solved at the side-effect boundary.
10. Build a migration plan with checkpoints, success criteria, observability, rollback, and before/after measurements, even when legacy code contains unintended behaviors.

---

## 1. Why Migrate Incrementally Instead of "Rewriting Everything Pure"?

An order-pricing service has grown over many years. The `checkout` method currently loads the cart, checks inventory, calls a promotion service, calculates totals, writes to the database, sends notifications, and logs metrics:

```text
CheckoutService.checkout(orderId)
    |
    +--> load order + lines from database
    +--> read promotion / current time
    +--> calculate subtotal, discount, shipping
    +--> update order status and amount
    +--> reserve inventory
    +--> charge or create payment request
    +--> publish event / send email
    +--> write log / metrics
```

To speed up pricing, a developer might switch the loop from `OrderLine` objects to `long[]` arrays. Yet **before optimizing layout**, harder questions come first:

- If a promotion changes between two calls, which result is valid?
- If summing money overflows after inventory has already been reserved, what happens?
- If an event is published before DB commit and the transaction rolls back, what do subscribers observe?
- If the same request is retried, can the customer be charged twice?
- If a computation uses `System.currentTimeMillis()`, why do tests intermittently fail?
- If migration alters rounding rules, can it still be called a "refactor"?

**The goal of this lesson is not to make every line pure immediately.** The goal is to establish clear boundaries, gradually separate **data-driven decision making** from **interacting with the outside world**, and preserve observable behavior.

This lesson belongs to the **Design Migration** chapter of the **DATA_ORIENTED_PROGRAMMING** module. The module's mindset emphasizes explicit data contracts, minimal mutable state, and separating processing from representation, while considering memory layout, locality, ECS, batching, and SIMD when backed by measurements. During migration, purity supports **testing and proving correctness**; locality and performance must still **be measured**, not inferred from a "functional" label.

## 2. Exact Definition: What Is a Pure Function?

A function is called *pure* when, for identical inputs under the same contract:

1. **The result depends solely on its inputs** (referential transparency/determinism under chosen semantics).
2. **It modifies no externally observable state:** no writes to DB, files, network, global mutable state, mutable inputs, or notifications.
3. No external effect must be reproduced to understand the result.

Example:

```java
static long grossAmount(long unitCents, int quantity) {
    if (unitCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Invalid input");
    }
    return Math.multiplyExact(unitCents, quantity);
}
```

Given `unitCents=12_500` and `quantity=2`, the function always returns `25_000` in the same numeric domain. It never queries a database, reads a clock, or mutates inputs.

**Are exceptions a side effect?** Theoretical classifications vary. In this lesson, a function can still serve as a **deterministic core that does not mutate the outside world** even if it throws a well-defined exception based on input. However, strict "totality"/"purity" may require representing errors as a `Result` value instead of exceptions. When designing the contract, state the error policy explicitly; never use the word "pure" to hide uncontrolled exceptions.

### 2.1. Functions That Look Pure but Have Hidden Dependencies

```java
// Anti-example: depends on the clock.
static boolean expired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
```

Calling with the same `expiresAt` at two different times can return different answers. Extract the clock into an input:

```java
static boolean expired(
    Instant expiresAt,
    Instant observedAt
) {
    return observedAt.isAfter(expiresAt);
}
```

The second function uses only its two input values. Obtaining `observedAt` remains an effect in the **shell**:

```java
Instant observedAt = clock.instant();
boolean isExpired = expired(expiresAt, observedAt);
```

### 2.2. Side Effects Are Not Limited to Writing Data

```java
static int normalize(String raw) {
    auditLogger.info("raw={}", raw);
    return Integer.parseInt(raw);
}
```

This function depends on a logger, performs external I/O/observation, and can leak sensitive data. Logging is an effect even when the return logic is deterministic.

Other easily overlooked effects include:

- Generating UUIDs/randomness from an unpassed source.
- Reading dynamic environment variables/config.
- Reading a mutable singleton/cache.
- Updating metrics counters.
- Invoking callbacks or publishing events.
- Controlling async flows/threads/schedulers.
- Mutating a passed-in collection.
- Reading values from request context or thread-locals.
- Retaining a reference to a mutable array and mutating it after return.

### 2.3. Pure Does Not Mean Short, Fast, or Thread-Safe in Every Context

An overly complex calculation can still be pure. A function copying a huge array can be pure yet slow and memory-heavy. A "data processing function" may not be thread-safe if passed a mutable array modified concurrently by another thread.

**Crucial precondition:** inputs must be **stable snapshots**, or the ownership contract must guarantee no concurrent mutation during computation.

## 3. Functional Core — Imperative Shell

A useful boundary:

```mermaid
flowchart LR
    A["HTTP / queue / scheduler"] --> B["Imperative shell<br/>authenticate, read, snapshot"]
    B --> C["Typed immutable input"]
    C --> D["Functional core<br/>validate + transform + decide"]
    D --> E["Typed result / commands"]
    E --> F["Imperative shell<br/>transaction, I/O, publish"]
    F --> G["DB / external systems"]
```

The **Core** receives data, transforms it, and returns decisions. The **Shell** gathers inputs, enforces authorization, manages transactions, time, idempotency, and commits.

### 3.1. Example Allocation of Responsibilities

| Task | Usually Belongs To | Reason |
|---|---|---|
| Computing `unitPrice × quantity` with overflow checks | Core | Arithmetic over values |
| Applying a passed-in discount policy | Core | Deterministic rule |
| Sorting a copy of data | Core if input is unmodified | Deterministic transform |
| Normalizing typed DTOs to a fixed schema | Core or boundary decoder | No I/O needed once input exists |
| Loading a cart from the database | Shell/adapter | I/O and transactions |
| Reading current time | Shell | External clock |
| Calling a promotion service | Shell | Network/timeouts/retries |
| Saving order and reserving inventory | Shell/transaction | Durable state mutation |
| Sending emails or publishing events | Shell/outbox | External side effect |
| Creating a `Command` describing work to do | Core | Output data, not yet executed |
| Checking permissions against verified claims | Core can decide | Authenticating claims/authority belongs to boundary |
| Emitting metrics | Shell/observability layer | Observable external effect |

### 3.2. A Core Returning Commands Has Not Executed Them Yet

A function can return:

```text
Decision:
  newOrderTotalCents = 29350
  status = READY_TO_PAY
  eventsToPublish = [OrderPriced(orderId,...)]
```

That is only a **description of intent**, with no DB write or event emitted yet. The shell decides how to commit/dispatch with appropriate consistency guarantees.

Never call a network call "pure" merely because it is wrapped in an interface named `Command`. Side effects happen wherever commands are executed.

### 3.3. Boundaries Can Be Nested

An application does not need a single giant core and one paper-thin shell. A service can run multiple cycles:

```text
Shell → core validate → Shell load snapshot
      → core calculate → Shell commit
      → core format event → Shell publish
```

What matters is that **every effect has a clear source, order, and contract**, rather than forcing every rule into one monolithic `PureCore` layer.

## 4. Inventory Side Effects Before Touching Code

The first step in migration is mapping the *effect map* of a use case. Trace the actual request path rather than guessing from method names.

### 4.1. Sample Effect Inventory Table

| Location | I/O or Effect | What Could Go Wrong Unintentionally? | Strategy |
|---|---|---|---|
| `orderRepository.load` | DB read | Data mutates mid-flow, timeouts | Load snapshot in shell |
| `promotionClient.get` | HTTP read | Retries, policy drift, partial failures | Capture policy/version in shell |
| `Instant.now` | Clock read | Nondeterministic tests | Pass `observedAt` |
| `Random.nextInt` | Random read | Non-reproducible outputs | Pass seed or pre-generated values |
| `mutableCart.add` | Input mutation | Caller observes mutation | Return new output value |
| `Math.round`/casts | Logic/rounding | Results drift across refactors | Specify fixed-point/rounding |
| `inventory.reserve` | DB/remote write | Partial commit | Transaction/saga/compensation |
| `payment.charge` | External write | Duplicate charges on retry | Idempotency and state machine |
| `eventBus.publish` | External write | Events emitted before commit | Outbox and retries |
| `logger.info` | Observability write | I/O cost, data leakage | Shell and structured logging |
| `cache.put` | Shared mutation | Stale/hidden dependencies | Ownership/version/cache policy |

### 4.2. An Effect Can Hide Inside a Helper

```java
Money total = pricingHelper.calculate(order);
```

The name `calculate` does not prove the helper is pure. It might:

- Query a database for exchange rates.
- Check feature flags from a singleton.
- Read today's date to select a campaign.
- Call an audit logger.
- Update `order.total` directly on the input object.

Before extracting, verify what the helper **reads**, **writes**, **throws**, and **in what order it runs**.

### 4.3. Also Record Effect Ordering

These two versions are not necessarily equivalent:

```text
A: validate → reserve inventory → charge → commit DB → publish
B: validate → commit DB → publish → charge → reserve inventory
```

When a step fails, the resulting state differs. A **behavior-preserving migration** cannot arbitrarily reorder effects and call it a pure refactor. Improving transactional flow is a separate design change with its own invariants, migration plan, and failure tests.

## 5. Pick a Small Slice to Reduce Risk

Do not start with "migrate all of `CheckoutService`." Pick an operation with:

- Relatively clear inputs.
- Independently verifiable outputs.
- Low temporal coupling (no secret required call sequence).
- No mid-computation commits needed.
- Business values easily checked against golden examples.
- Ability to be invoked behind the legacy interface during transition.

A good first candidate: **computing the subtotal from lines with already-resolved unit prices and quantities**.

### 5.1. Roadmap Split Into Small PRs

```text
PR 0: measure and write characterization tests for legacy behavior
PR 1: inventory effects, isolate subtotal computation
PR 2: extract a pure subtotal(lines) function
PR 3: introduce typed immutable PricingInput/PricingQuote
PR 4: move discount/rounding into core with golden tests
PR 5: capture clock/policy/price version at the boundary
PR 6: shell calls pure core while keeping legacy commit path
PR 7: shadow compare on same snapshot without double side effects
PR 8: canary/flag switchover, track mismatches/SLOs
PR 9: remove dead code once stabilization/rollback conditions allow
```

Exact ordering depends on the system. Each PR does not have to contain only one step, yet **every PR should be small enough to review and roll back cleanly**.

### 5.2. Make "Behavior-Preserving" Criteria Explicit

For example:

- Identical order snapshots and policy versions must return identical total cents.
- No unapproved changes to validation, rounding, currency, or overflow semantics.
- No added/removed external effects (charges, reservations, notifications) in the same use case.
- On failure, state and idempotency behavior match the contract.
- Transaction p99 stays within budget.
- The new path can be turned off via feature flag without impossible reverse data migrations.

**Never assume legacy behavior is "correct" merely because it runs in production.** Characterization tests record existing behavior to catch drift; when legacy behavior is a bug or security flaw, record an intentional change and new golden expectations rather than replicating bugs indefinitely.

## 6. First Line of Defense: Characterization and Golden Tests

### 6.1. What Is a Characterization Test?

It records what the current system returns for representative inputs:

```text
Input:
  lines = [2 × 12500, 3 × 2000]
  discount = 1500 basis points
  shipping = 3000 cents

Observed legacy output:
  subtotal = 31000
  discount = 4650
  total = 29350
```

Also record:

- Timestamps, versions, currency.
- Line processing order when meaningful.
- Invalid, missing, or duplicate inputs.
- Exception types/error codes.
- Outbound call sequence if part of the contract.
- How many times an effect fires on retries.

### 6.2. Golden Expectations Must Be Independent

For the example above, compute by hand:

\[
subtotal=2(12500)+3(2000)=31000.
\]

\[
discount=\left\lfloor\frac{31000\times1500}{10000}\right\rfloor=4650.
\]

\[
total=31000-4650+3000=29350\text{ cents}.
\]

The value `29350` must be written as an independent expected value in the test, never generated by calling `newCalculator.calculate(input)` to test itself.

### 6.3. Testing Against Common-Mode Failures

If both legacy and new paths call a shared `calculateDiscount` helper with a rounding bug, both can return the same wrong answer. Add:

- Hand-calculated golden examples.
- Property tests over output domains.
- Boundary cases for division and rounding.
- An independent reference implementation where needed.
- Arithmetic and currency contract reviews.

### 6.4. Some Differences May Be Intentional Fixes

Suppose legacy code used `double` and drifted by 1 cent in one case. If migration goals approve fixing rounding policy:

1. Record the legacy behavior and confirm the bug.
2. Obtain domain-owner approval for the new behavior.
3. Version the contract/rollout when consumers are affected.
4. Write new independent golden expectations.
5. Classify intentional differences separately from regressions.

**Do not use shadow comparisons to force reproducing disallowed bugs.** Equally, never silently alter behavior and call it a safe refactor.

## 7. Capturing Input Snapshots: The Condition for Truly Repeatable Pure Functions

A function taking `List<OrderLine>` may compute accurately once, yet if another thread mutates the list mid-execution, its inputs are unstable.

### 7.1. Avoid Accepting Live Mutable Entities

Anti-example:

```java
static long subtotal(List<MutableOrderLine> lines) {
    long sum = 0L;
    for (MutableOrderLine line : lines) {
        sum += line.getPrice() * line.getQuantity();
    }
    return sum;
}
```

Issues:

- `line.getPrice()` may change between two reads.
- `sum` and `*` silently wrap on overflow.
- If the caller passes a live collection, the loop can observe half-updated state.
- Prices may be read across mixed versions.

A transformation with no direct I/O still **lacks deterministic inputs** if it accepts mutable aliases.

### 7.2. Convert to Immutable Inputs

```java
record Line(String sku, long unitCents, int quantity) {}

record PricingSnapshot(
    long revision,
    List<Line> lines,
    int discountBasisPoints,
    long shippingCents
) {
    public PricingSnapshot {
        lines = List.copyOf(lines);
    }
}
```

This is a sketch; the full example below adds validation. `List.copyOf` protects list membership, while `Line` contains only immutable `String` and primitives. If a record holds `byte[]` or mutable objects, use defensive copies or explicit ownership; `record` does not automatically make all fields deeply immutable.

### 7.3. Snapshots Must Be Consistent at the Source

Copying a list solves nothing if you load:

```text
order lines at DB revision 14
promotion at policy revision 16
currency rate at revision 12
shipping at revision 18
```

when business rules require one consistent point-in-time snapshot.

The shell must define the rule:

- Snapshot-isolation read transactions when supported by the DB.
- Versions/ETags and optimistic concurrency.
- Capturing an explicit `effectiveAt` and applied policies.
- Retrying reads when revisions change mid-gather.
- Policies for external sources lacking shared transactions.

**An immutable DTO does not prove its fields came from the same valid business revision.**

## 8. Data, Schemas, and Units Are Part of the Contract

Before extracting the calculation, define:

- `unitCents`: money in **cents** of a specific currency; do not confuse VND with USD cents.
- `quantity`: positive integer.
- `discountBasisPoints`: from 0 to 10,000, where 10,000 = 100%.
- `shippingCents`: non-negative, same currency.
- `subtotal`: sum of each `unitPrice × quantity`, rejecting overflow.
- Discount: **floored on the whole order subtotal** (not rounded per line).
- `total`: `subtotal − discount + shipping`, with overflow checking.
- Policies for empty carts, duplicate SKUs, negative prices, and excessive quantities.
- Snapshot timestamp, versions, and recomputation constraints.

### 8.1. Two Different Discount Rules

With two lines, 1 cent each, at 50% off:

- **Flooring discount per line:** floor(0.5) + floor(0.5) = 0 cents.
- **Flooring discount on subtotal:** floor(2 × 0.5) = 1 cent.

Both give different totals for the same rate. Migration must never switch from one to the other without updating the contract.

### 8.2. Do Not Switch from Integer Cents to `double` Just for Shorter Code

```java
// Introduces floating-point drift and unclear rounding:
double discount = subtotal * (rate / 100.0);
```

A solid core specifies numeric domain, scale, and rounding—such as `BigInteger`/`BigDecimal` or `long` with exact checks. `BigInteger` is immutable; it involves no I/O and is completely valid inside pure calculations.

### 8.3. Invalid Data Must Cross an Explicit Boundary

Never let the core silently repair invalid inputs:

```java
// Anti-example: hiding upstream bugs via silent clamping.
long normalizedPrice = Math.max(0, rawPrice);
```

If negative price is invalid, **return an explicit error**; if the business supports refunds/credits, model them explicitly in types and arithmetic instead of hiding them behind clamps.

## 9. First Extraction Step: Pure Subtotal, Unchanged Shell

A small migration step looks like this:

**Before** (illustrative legacy code, incomplete for standalone compilation):

```java
void priceOrder(String orderId) {
    MutableOrder order = repository.load(orderId);
    long sum = 0L;

    for (MutableLine line : order.getLines()) {
        sum += line.getUnitCents() * line.getQuantity();
    }

    order.setSubtotalCents(sum);
    repository.save(order);
}
```

**After — small step:**

```java
static long subtotal(List<Line> lines) {
    long result = 0L;
    for (Line line : lines) {
        long itemTotal = Math.multiplyExact(
            line.unitCents(), line.quantity()
        );
        result = Math.addExact(result, itemTotal);
    }
    return result;
}
```

The shell still handles `repository.load(...)` and `repository.save(...)`, while the calculation sits in a value-returning function easily tested with test-constructed inputs.

**Behavior-preservation warning:** the new version uses `Math.multiplyExact`/`addExact`, whereas the old one wrapped on overflow. If the legacy contract genuinely allowed wraparound, this is **not purely an extraction**. Explicitly decide whether to fix overflow, add golden tests, and document the contract change. Best practice:

1. Start by creating a pure computation **equivalent to the valid required behavior**.
2. Separate out legacy bugs and undefined behaviors.
3. Update numeric policies in a distinct tested/approved step.
4. Avoid mixing arithmetic changes with storage/transaction changes where differences become hard to attribute.

### 9.1. Inputs Should Be Values, Not Repository Entities

Never pass an ORM entity with lazy loading into a pure function:

```java
static long subtotal(OrderEntity entity) {
    // getLines() may fire SQL depending on ORM/session.
    return entity.getLines().stream()
        .mapToLong(x -> x.getUnitCents() * x.getQty())
        .sum();
}
```

Computation can trigger **hidden DB queries** through lazy collections, losing control over cost and snapshots. Materialize needed prices and quantities into immutable DTOs at the boundary before calling pure functions.

### 9.2. Extraction Sequence

A safe sequence:

```mermaid
flowchart TD
    A["Legacy method mixing I/O and math"] --> B["Characterization/golden tests"]
    B --> C["Extract one math function"]
    C --> D["Typed inputs and validation"]
    D --> E["Capture clock/policy/rates in shell"]
    E --> F["Functional core: quote(input)"]
    F --> G["Shell commits with version/idempotency"]
    G --> H["Shadow diff / feature flag"]
    H --> I["Canary, measure correctness and performance"]
```

Do not combine every step into a single PR if reviewers can no longer tell where a mismatch originated.

## 10. Complete Java 17 Example: Immutable Pricing Contract

We build a self-contained example `PurePricingMigrationDemo.java` demonstrating:

- **Functional core:** `calculate(PricingInput)`.
- **Imperative shell:** `PricingService`.
- **Port:** `PricingGateway` with load/read, version check, and receipt persistence.
- **In-memory adapter:** `MemoryGateway` for demo and testing, **not a real database or payment service**.
- **Golden tests:** hand-calculated monetary results.
- **Idempotent retry** and optimistic-concurrency conflict checks.

The Java blocks in sections 10–13 **concatenate in order into a single file**, with one `public class` opened here and closed in section 13.

### 10.1. Imports and Input Types

```java
import java.math.BigInteger;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class PurePricingMigrationDemo {
    private PurePricingMigrationDemo() {}

    private static String nonBlank(
        String value, String field
    ) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return value;
    }

    public record Line(
        String sku,
        long unitCents,
        int quantity
    ) {
        public Line {
            nonBlank(sku, "sku");
            if (unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Price must be non-negative, quantity > 0"
                );
            }
        }
    }

    public record PricingInput(
        List<Line> lines,
        int discountBasisPoints,
        long shippingCents,
        String currency
    ) {
        public PricingInput {
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            if (lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Cart must not be empty"
                );
            }
            if (discountBasisPoints < 0
                    || discountBasisPoints > 10_000) {
                throw new IllegalArgumentException(
                    "Discount must be in [0,10000] bps"
                );
            }
            if (shippingCents < 0) {
                throw new IllegalArgumentException(
                    "Shipping must not be negative"
                );
            }

            // Restrict to USD in demo to avoid mixing
            // cents with smallest units of other currencies.
            if (!"USD".equals(currency)) {
                throw new IllegalArgumentException(
                    "Demo supports USD only"
                );
            }
        }
    }

    public record Quote(
        String currency,
        long subtotalCents,
        long discountCents,
        long shippingCents,
        long totalCents
    ) {}
```

**Intentional contract rules:**

- `PricingInput.lines` forbids null lists, null elements, and empty baskets.
- Multiple lines with the same SKU are permitted (no silent deduplication); if business rules require unique SKUs, add an explicit rule.
- `Line` contains only `String` and primitives, so `List.copyOf` keeps line values immutable as used in the demo.
- `bps` means **basis points**, where 10,000 bps = 100%, not 10,000%.
- Currency is **USD** only in this example; production needs explicit currency/scale and conversion models.
- Input errors are raised at construction time before the shell commits.
- `Quote` is a **pure output value**, with no methods to write to a DB or send notifications.

### 10.2. Units and Overflow Must Be in the Specification

```text
unitCents:          12500 USD cents
quantity:              2 units
line subtotal:      25000 USD cents
discount:           1500 basis points (=15%)
shipping:            3000 USD cents
```

Never write `amount=12500` and leave callers to guess currency and scale. If using `BigDecimal`, define equivalent scale/rounding rules. If using `long`, specify the exact overflow policy.

## 11. Functional Core: One Input, One Output, Zero Effects

### 11.1. Safe Discount Calculation with `BigInteger`

Doing:

```java
long discount = subtotal * basisPoints / 10_000;
```

risks **intermediate multiplication overflow**, even when the final discount fits in `long`. `Math.multiplyExact` guards overflow, yet may reject a valid final result that fits in `long`.

In this example, compute the intermediate product with `BigInteger`, then convert back with `longValueExact()`:

```java
    private static long discountFloor(
        long subtotalCents,
        int basisPoints
    ) {
        BigInteger numerator =
            BigInteger.valueOf(subtotalCents)
                .multiply(BigInteger.valueOf(basisPoints));

        // Subtotal and bps are non-negative, so divide
        // computes exact floor(numerator / 10000).
        return numerator
            .divide(BigInteger.valueOf(10_000))
            .longValueExact();
    }
```

`BigInteger` allocates objects, so this choice is not automatically CPU-optimal. It is used to **express exact numeric semantics**, easy to verify before exploring faster implementations that must preserve identical results.

### 11.2. Pure Computation

```java
    public static Quote calculate(PricingInput input) {
        Objects.requireNonNull(input, "input");

        long subtotal = 0L;

        for (Line line : input.lines()) {
            long lineSubtotal = Math.multiplyExact(
                line.unitCents(),
                line.quantity()
            );

            subtotal = Math.addExact(
                subtotal, lineSubtotal
            );
        }

        long discount = discountFloor(
            subtotal,
            input.discountBasisPoints()
        );

        long afterDiscount = Math.subtractExact(
            subtotal, discount
        );

        long total = Math.addExact(
            afterDiscount,
            input.shippingCents()
        );

        return new Quote(
            input.currency(),
            subtotal,
            discount,
            input.shippingCents(),
            total
        );
    }
```

**This function does not:**

- Call `Instant.now` or `Random`.
- Touch a database, HTTP service, or external client.
- Mutate `input.lines()` or any global cache.
- Emit logs, events, or emails.
- Know about order IDs, transactions, request IDs, or thread pools.
- Require the caller to open an ORM session.

Same `PricingInput` and same Java `long`/`BigInteger` semantics → same `Quote` or same defined exception. If overflow makes computation invalid, zero external state is mutated.

### 11.3. Scope of Correctness Analysis

`Line.unitCents` and `quantity` are **locked at the snapshot boundary**. If production prices change minute by minute, never pass `sku` and let the core secretly call a catalog; the shell must fetch prices and versions consistently.

If discounts depend on time, the core can accept **`effectiveAt`** and an immutable `PromotionPolicy`. Still, reading "current time" must remain in the shell.

### 11.4. Is Summing Money Order-Dependent?

In the demo, `subtotal` uses exact `long`. Over mathematical integers, addition is associative; when all values are non-negative and the final sum does not overflow, all summation orders yield the same total. However:

- If intermediate additions or multiplications overflow, error policy must be preserved.
- With negative numbers/refunds, summation order can trigger an **intermediate branch overflow** even when the final total fits; supporting that requires updating the spec and potentially using `BigInteger` across the whole aggregation.
- With `double`, reordering changes results because floating-point addition is not bitwise-associative.
- With per-line side effects, reordering changes log/charge/notification order.

**Never merge or reorder lines solely for SIMD** when the contract depends on order, per-line rounding, or per-line errors.

## 12. Shell: Gather Snapshot, Compute, Conditionally Commit

The core computes `Quote` without persisting anything. The shell must manage:

- Loading the locked snapshot and its revision.
- Idempotency keys per logical operation.
- The clock for timestamps/auditing.
- Atomic revision-checked commits where infrastructure supports them.
- Retry/conflict handling and error policies.
- Follow-up effects like publishing, payment, and inventory outside demo scope.

### 12.1. Snapshot, Receipt, and Gateway Port

```java
    public record Snapshot(
        long revision,
        PricingInput input
    ) {
        public Snapshot {
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Revision must not be negative"
                );
            }
            Objects.requireNonNull(input, "input");
        }
    }

    public record Receipt(
        String orderId,
        String requestKey,
        long sourceRevision,
        Quote quote,
        Instant recordedAt
    ) {
        public Receipt {
            nonBlank(orderId, "orderId");
            nonBlank(requestKey, "requestKey");
            Objects.requireNonNull(quote, "quote");
            Objects.requireNonNull(recordedAt, "recordedAt");
        }
    }

    public interface PricingGateway {
        Snapshot load(String orderId);

        Optional<Receipt> findCommitted(
            String orderId,
            String requestKey
        );

        Receipt commitIfRevision(Receipt candidate);
    }
```

**Note:** `PricingGateway` is an **effect boundary interface**. Even though `load`/`findCommitted` sound like pure queries, their results depend on DB state; only the shell invokes them.

### 12.2. Orchestration Service Without Hiding I/O in the Calculator

```java
    public static final class PricingService {
        private final PricingGateway gateway;
        private final Clock clock;

        public PricingService(
            PricingGateway gateway,
            Clock clock
        ) {
            this.gateway = Objects.requireNonNull(gateway);
            this.clock = Objects.requireNonNull(clock);
        }

        public Receipt price(
            String orderId,
            String requestKey
        ) {
            nonBlank(orderId, "orderId");
            nonBlank(requestKey, "requestKey");

            // Early retry path: if already committed, return
            // prior receipt instead of recalculating with new prices.
            Optional<Receipt> existing =
                gateway.findCommitted(orderId, requestKey);

            if (existing.isPresent()) {
                return existing.get();
            }

            Snapshot snapshot = gateway.load(orderId);

            Quote quote = calculate(snapshot.input());

            // Clock lives in shell, not functional core.
            Receipt candidate = new Receipt(
                orderId,
                requestKey,
                snapshot.revision(),
                quote,
                clock.instant()
            );

            // Adapter must recheck idempotency and
            // source revision atomically at commit.
            return gateway.commitIfRevision(candidate);
        }
    }
```

**A race condition to understand:** between `findCommitted` and `commitIfRevision`, another request may commit. Thus the early check is only an optimization; **the gateway/DB must enforce idempotency and revision checks inside the atomic commit step**. Never treat "checked beforehand" as an exactly-once guarantee.

### 12.3. In-Memory Adapter for This Lesson

```java
    public static final class MemoryGateway
        implements PricingGateway {

        private record RequestId(
            String orderId,
            String requestKey
        ) {}

        private final Map<String, Snapshot> snapshots =
            new HashMap<>();

        private final Map<RequestId, Receipt> committed =
            new HashMap<>();

        public synchronized void putSnapshot(
            String orderId,
            Snapshot snapshot
        ) {
            nonBlank(orderId, "orderId");
            snapshots.put(
                orderId,
                Objects.requireNonNull(snapshot)
            );
        }

        @Override
        public synchronized Snapshot load(String orderId) {
            Snapshot snapshot = snapshots.get(orderId);
            if (snapshot == null) {
                throw new IllegalArgumentException(
                    "Order does not exist"
                );
            }
            return snapshot;
        }

        @Override
        public synchronized Optional<Receipt> findCommitted(
            String orderId,
            String requestKey
        ) {
            return Optional.ofNullable(
                committed.get(new RequestId(
                    orderId, requestKey
                ))
            );
        }

        @Override
        public synchronized Receipt commitIfRevision(
            Receipt candidate
        ) {
            RequestId key = new RequestId(
                candidate.orderId(),
                candidate.requestKey()
            );

            // Recheck idempotency INSIDE the lock.
            Receipt existing = committed.get(key);
            if (existing != null) {
                return existing;
            }

            Snapshot current = snapshots.get(
                candidate.orderId()
            );

            if (current == null
                    || current.revision()
                        != candidate.sourceRevision()) {
                throw new ConcurrentModificationException(
                    "Snapshot changed before commit"
                );
            }

            committed.put(key, candidate);
            return candidate;
        }

        public synchronized int committedCount() {
            return committed.size();
        }
    }
```

**Important limitations of this demo:**

- `MemoryGateway` stores only in an in-memory `HashMap`; restarts lose all state. It provides no DB transactions, crash recovery, durable unique constraints, or real charges.
- `putSnapshot` exists solely to test revision changes; it is not a production order-update mechanism.
- A `requestKey` represents **one logical business request**. The adapter returns the first receipt for retries of `(orderId, requestKey)`; production systems should store/check a **request fingerprint** and reject key reuse with different payloads per policy.
- Persisting a `Receipt` **does not automatically guarantee payment was charged exactly once**. External payment APIs need idempotency keys, plus transactions/outbox/sagas depending on architecture.
- `Clock` does not guarantee system-wide timestamp ordering; durable commit ordering may require database-assigned timestamps or versions.
- `ConcurrentModificationException` signals an optimistic conflict; production requires bounded retries, cancellation, and explicit idempotency policies rather than infinite retry loops.

### 12.4. Why Do We Need a Snapshot Revision?

If input was read at revision 7, yet the order updated to revision 8 before commit, a `Quote` computed from stale data may not be valid to write onto the new state.

```text
T1: load order revision 7
T2: update line quantity, commit revision 8
T1: calculate quote for revision 7
T1: commit IF revision=7
    -> conflict, handle per policy
```

Without this check, the pure function is **correct for the old input**, yet the system can write stale results onto new data. This demonstrates that **purity protects the calculation, not the transaction boundary**.

## 13. Golden Tests and Running the Java 17 Example

The final section of `PurePricingMigrationDemo.java` uses expected values **written independently** of `calculate`.

### 13.1. Helper Assertions and Sample Input

```java
    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void equal(
        Object expected,
        Object actual,
        String message
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                message
                + "\nExpected: " + expected
                + "\nActual: " + actual
            );
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> expected,
        Runnable task
    ) {
        try {
            task.run();
        } catch (RuntimeException actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                "Wrong exception: " + actual, actual
            );
        }
        throw new AssertionError(
            "Missing exception " + expected.getSimpleName()
        );
    }

    private static PricingInput sampleInput() {
        return new PricingInput(
            List.of(
                new Line("BOOK", 12_500L, 2),
                new Line("PEN",   2_000L, 3)
            ),
            1_500,
            3_000L,
            "USD"
        );
    }
```

### 13.2. Verifying the Core, Rounding, and Arithmetic Errors

```java
    private static void testPureCore() {
        PricingInput input = sampleInput();

        Quote golden = new Quote(
            "USD",
            31_000L, // 2*12500 + 3*2000
            4_650L,  // floor(31000*1500/10000)
            3_000L,
            29_350L
        );

        equal(golden, calculate(input),
            "Golden quote differs from expected");
        equal(calculate(input), calculate(input),
            "Same input must produce same Quote");

        // Test defensive copy in constructor.
        List<Line> mutable = new ArrayList<>(
            input.lines()
        );
        PricingInput immutable = new PricingInput(
            mutable, 1_500, 3_000, "USD"
        );
        mutable.clear();
        equal(golden, calculate(immutable),
            "Caller mutated list after construction");

        // 2 lines at 1 cent each, 50% discount.
        // ORDER-LEVEL rounding: floor(2*0.5)=1.
        PricingInput rounding = new PricingInput(
            List.of(
                new Line("A", 1, 1),
                new Line("B", 1, 1)
            ),
            5_000, 0, "USD"
        );
        equal(
            new Quote("USD", 2, 1, 0, 1),
            calculate(rounding),
            "Discount rounded at wrong level"
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> new Line("X", -1, 2)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Line("X", 10, 0)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new PricingInput(
                List.of(), 0, 0, "USD"
            )
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new PricingInput(
                input.lines(), 10_001, 0, "USD"
            )
        );

        // Overflow in long multiplication must be caught.
        PricingInput overflow = new PricingInput(
            List.of(
                new Line("BIG", Long.MAX_VALUE, 2)
            ),
            0, 0, "USD"
        );
        expectThrows(
            ArithmeticException.class,
            () -> calculate(overflow)
        );
    }
```

A strong golden suite also tests 0% and 100% discounts, non-negative shipping, `Long.MAX_VALUE` boundaries, duplicate SKUs, and line ordering. Calling `calculate(input)` twice and checking equality is merely a smoke property; independently computed `golden` expectations catch common bugs.

### 13.3. Verifying the Shell and Retries

```java
    private static void testShell() {
        MemoryGateway gateway = new MemoryGateway();
        gateway.putSnapshot(
            "order-7",
            new Snapshot(7, sampleInput())
        );

        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        PricingService service =
            new PricingService(gateway, fixedClock);

        Receipt first = service.price(
            "order-7", "req-01"
        );
        Receipt retry = service.price(
            "order-7", "req-01"
        );

        // Same requestKey has only one receipt in the
        // demo gateway and keeps the original commit timestamp.
        equal(first, retry, "Retry differs from initial receipt");
        require(gateway.committedCount() == 1,
            "Retry committed twice");

        equal(7L, first.sourceRevision(),
            "Receipt revision mismatch");
        equal(29_350L, first.quote().totalCents(),
            "Receipt total mismatch");

        // Simulate data mutation (new revision).
        gateway.putSnapshot(
            "order-7",
            new Snapshot(8, sampleInput())
        );

        // Retrying old key must return old receipt,
        // never recompute against the new revision.
        equal(first, service.price(
            "order-7", "req-01"
        ), "Idempotency is unstable");

        Receipt second = service.price(
            "order-7", "req-02"
        );
        equal(8L, second.sourceRevision(),
            "New request should use new revision");
        require(gateway.committedCount() == 2,
            "Must have exactly two receipts by requestKey");

        // Candidate computed from revision 7 while source
        // is now at revision 8 => optimistic conflict.
        Receipt stale = new Receipt(
            "order-7",
            "req-stale",
            7,
            calculate(sampleInput()),
            fixedClock.instant()
        );

        expectThrows(
            ConcurrentModificationException.class,
            () -> gateway.commitIfRevision(stale)
        );
        require(gateway.committedCount() == 2,
            "Conflict wrote an unintended receipt");
    }

    public static void main(String[] args) {
        testPureCore();
        testShell();
        System.out.println(
            "Pure core and shell contract: PASS"
        );
    }
}
```

Concatenate sections **10.1, 11.1, 11.2, 12.1, 12.2, 12.3, 13.1, 13.2, 13.3** in order into `PurePricingMigrationDemo.java` and run on JDK 17+:

```bash
javac --release 17 PurePricingMigrationDemo.java
java PurePricingMigrationDemo
```

**Expected** output:

```text
Pure core and shell contract: PASS
```

This is a learning example and illustrative command; this lesson **does not claim the code was compiled/run under a JDK in the learner's environment**.

### 13.4. What the Tests Prove

- `calculate` depends solely on input values and rounds at the order level.
- On the sample input, subtotal/discount/shipping/total match independent golden expectations.
- Mutating the input list after construction does not alter `PricingInput`.
- Invalid inputs are rejected.
- Overflow during calculation produces no receipt because it happens before commit.
- Retrying the same request key in `MemoryGateway` creates no duplicate receipt.
- A stale-revision candidate is rejected without writing a record.

### 13.5. What the Tests Do **Not** Prove

- They do not prove production DB transactions are atomic or crash-durable.
- They do not prove external payment APIs execute exactly once.
- They do not prove two HTTP calls behave identically under network timeouts.
- They do not test multiple concurrent service instances sharing a database.
- They do not test schema evolution or production multi-currency logic.
- They do not measure CPU time, heap, or GC under large datasets.
- They do not prove permission/tenant isolation or fraud prevention.
- They do not replace a full JUnit/property-based/concurrency test suite.

**Purity makes unit testing far easier, yet it never replaces system and infrastructure testing.**

## 14. Extracting Along "Time," "Randomness," and "Effects"

A common way to purify processing is turning implicit dependencies into **input values**.

### 14.1. Time

**Before:**

```java
boolean isEligible(Promotion p) {
    return Instant.now().isBefore(p.endsAt());
}
```

**After:**

```java
boolean isEligible(
    Promotion p, Instant evaluatedAt
) {
    return evaluatedAt.isBefore(p.endsAt());
}
```

The shell uses an injected `Clock` to capture one `evaluatedAt` per request/batch. Tests fix the timestamp. If legacy code called the clock **multiple times**, capturing a single timestamp can alter behavior around midnight or promotion boundaries; define the contract and test the migration.

### 14.2. Randomness

**Before:**

```java
int bucket(int buckets) {
    return new java.util.Random()
        .nextInt(buckets);
}
```

**After (deterministic from a captured value):**

```java
int bucketFromTicket(
    int ticket, int buckets
) {
    if (buckets <= 0 || ticket < 0) {
        throw new IllegalArgumentException();
    }
    return ticket % buckets;
}
```

The shell generates `ticket` under an appropriate randomness policy. **Do not use `ticket % buckets` when uniform distribution or unpredictability is required if the ticket source/range does not guarantee it.** When cryptographic randomness is needed, use a secure generator at the boundary and pass the generated value into the pure decision; idempotent retries may need to persist the first draw.

### 14.3. Configuration Policy

**Before:**

```java
int discountBps() {
    return GlobalConfig.getCurrentDiscountBps();
}
```

**After:**

```java
Quote quote = calculate(
    new PricingInput(
        pricedLines,
        policy.discountBasisPoints(),
        shippingCents,
        "USD"
    )
);
```

Policy/version is captured in the shell and can be logged as non-sensitive metadata. Never let the core read feature flags directly; to test two algorithms, the shell picks the version or passes the policy explicitly.

### 14.4. External Lookups

**Before:**

```java
long totalForSku(String sku) {
    return catalogClient.priceFor(sku) * 2;
}
```

**After (core uses numbers only):**

```java
long totalForPrice(
    long unitCents, int quantity
) {
    return Math.multiplyExact(
        unitCents, quantity
    );
}
```

The shell fetches prices and currency from a consistent snapshot, handles network timeouts/retries, and passes typed prices into the core. Never wire HTTP caches or JDBC into a calculation helper just to "avoid passing extra parameters."

## 15. Using Result Types to Represent Business Errors

Exceptions like `Math.addExact` can fit small arithmetic cores, yet for expected business rejections (expired coupon, invalid quantity, insufficient points), returning **typed error values** defines outputs more completely.

### 15.1. Illustrative Result Model

```java
sealed interface Decision<T>
    permits Accepted, Rejected {}

record Accepted<T>(T value)
    implements Decision<T> {}

record Rejected<T>(
    String code,
    String safeMessage
) implements Decision<T> {}
```

For instance, a pure decision can return:

```text
Accepted(Quote{totalCents=29350})
Rejected("PROMOTION_EXPIRED", "Promotion expired")
Rejected("INVALID_QUANTITY", "Invalid quantity")
```

This is a **standalone illustrative API**, not part of the demo Java file in sections 10–13. When using sealed types/records in a project, verify generics, visibility, and JDK compatibility.

### 15.2. Do Not Mix Business Errors with Infrastructure Failures

- **Input validation/domain rejection:** usually representable as `Rejected`.
- **DB timeout:** not "invalid coupon"; the shell must retry/fail per policy.
- **Stale revision:** optimistic concurrency conflict requires retry/re-evaluation or conflict response.
- **Network failure:** the business decision may be unknown; never turn it into 0 discount.
- **Unexpected bug:** report/log safely; never swallow exceptions to fabricate a fake `Quote`.

Whether using `Result` or exceptions, migration must preserve the **public error contract**: error codes, HTTP status codes, retryability, idempotency, and committed side effects.

### 15.3. Use Types to Make Invariants Visible

An `AmountCents` or `Money` type can carry currency, scale, and invariants; a typed `OrderId` prevents mixing it with `CustomerId`. Java records work well for value objects, though weigh allocation/heap and API complexity on hot paths processing millions of records/s.

**Meaningful types are a correctness tool; they are not automatically a performance optimization.**

## 16. Side Effects and Transactions: A Functional Core Is Not Enough

A "compute first, write later" flow can still fail when writes span multiple systems.

### 16.1. An Automatic DB Rollback Cannot Undo an HTTP Charge

```text
1. DB transaction BEGIN
2. External payment charge SUCCESS
3. DB write FAILED
4. DB ROLLBACK

The outside world was charged; the DB recorded nothing.
```

A completely pure `calculate` function cannot fix this inconsistency. Appropriate architecture is required:

- Idempotency keys at the payment provider.
- Explicit payment state tracking.
- Outbox/inbox, process managers, or sagas/compensation when the contract requires it.
- Correlation IDs and reconciliation.
- Bounded retries/backoff distinguishing retry-safe errors.
- Recording an "unknown outcome" state on timeouts when it is unclear whether the provider applied the effect.

### 16.2. Transactional Outbox

A standard pattern pairing a DB with an event bus:

```mermaid
flowchart LR
    A["Core produces Decision + EventData"] --> B["DB transaction"]
    B --> C["Write business state"]
    B --> D["Write outbox event"]
    D --> E["Outbox relay"]
    E --> F["Message broker"]
    F --> G["Idempotent consumer"]
```

Both business-state writes and outbox writes must execute inside **the same DB transaction** to commit atomically. The relay may re-publish after a crash; consumers need idempotency by event ID/sequence.

**An outbox does not automatically yield end-to-end exactly-once processing.** Under certain assumptions it prevents "DB committed but event lost," yet duplicate delivery remains normal in practice.

### 16.3. Two-Phase Validation and In-Memory Commit

With SoA/ECS arrays, a pure batch update can compute candidates:

```text
read immutable snapshot
    ↓
pure transform -> candidate columns/commands
    ↓
validate invariants / overflow
    ↓
commit under owner / barrier
    ↓
publish version
```

If multiplication overflows on the last entity, the first entity must not already be mutated prior to commit if the contract demands all-or-nothing.

In high-performance engines, a **validate pass followed by an apply pass** can avoid copying multiple arrays, provided inputs cannot mutate between passes or a lock/version protocol protects them.

### 16.4. Effect Ordering May Be Part of the Contract

Sending emails after commit is safer than sending before commit, yet if legacy consumers depend on event ordering, changing it requires communication and a migration plan. Never disguise transactional changes as "making a function pure" while ignoring backward compatibility.

## 17. Data Immutability and Ownership When Extracting a Core

### 17.1. Aliasing Breaks Purity in Practice

Suppose:

```java
static long sum(long[] amounts) {
    long total = 0;
    for (long value : amounts) {
        total += value;
    }
    return total;
}
```

The function never writes to the array, yet if another thread mutates `amounts` while it reads, the result depends on interleaving. To treat it as pure, establish a **snapshot/ownership contract**: the array cannot mutate during the call, or readers/writers are synchronized.

### 17.2. Java `record` Does Not Guarantee Deep Immutability

```java
record Values(long[] amounts) {}
```

This record exposes the array through its accessor; callers can write:

```java
Values v = new Values(new long[] {10, 20});
v.amounts()[0] = 999;
```

For true immutability:

- Defensively clone in both constructor and accessor.
- Use immutable collections of immutable elements.
- Or keep arrays private with explicit ownership/no-escape rules.
- When zero-copy is required, expose read-only views **with lifetime constraints** or design immutable snapshots; note that `Collections.unmodifiableList(...)` prevents writes through the view itself, yet **does not stop someone holding an alias to the backing collection from mutating it**.

### 17.3. Ownership Is Clearer Than "No Setters"

A class without setters can still hold a reference to a mutable `Map`. Questions to answer:

- Who allocates the buffer?
- Who may mutate it?
- Is it shared across threads?
- How long is a snapshot valid?
- Is the buffer reused in the next frame/batch?
- When an exception occurs, who cleans up or rolls back?
- When a cache holds a result, can underlying data change?

Without answers, merely changing `void process(...)` to `Result process(...)` does not make a migration successful.

## 18. Concurrency: Stable Inputs, Transaction Boundaries, Ordered Outputs

### 18.1. Pure Functions Parallelize Easily — When Data Is Independent

When entities have independent inputs:

```text
chunk 0 ── pure update ── result 0
chunk 1 ── pure update ── result 1
chunk 2 ── pure update ── result 2
                       ↓
               deterministic merge
                       ↓
               single commit/barrier
```

Workers do not mutate shared state, making splitting straightforward. Still:

- Chunk boundaries must preserve row/entity identity.
- Merge order can affect floating-point totals.
- Result buffers need explicit ownership.
- If one worker fails, partial commits must not occur under an all-or-nothing contract.
- The commit phase can still hit lock contention or DB conflicts.

### 18.2. Do Not Confuse "Pure Compute" with "Lock-Free Service"

The shell still contains shared state: queues, caches, repositories, transactions, and event dispatchers. Even a core reading shared immutable data needs safe publication and lifetime control across threads.

### 18.3. Consistent-Version Snapshots

Avoid:

```text
thread A: read positions at version 100
thread B: update and publish version 101
thread A: read velocities at version 101
thread A: calculate positions from mixed version
```

An explicit pure function can still return **wrong business results** if the shell feeds unsynchronized inputs. Use snapshots, locks, or versioned batches so all columns belong to the same state.

### 18.4. Side-Effect Ordering Changes Under Parallelism

A legacy workflow might emit events in ID order. Switching to chunk workers changes completion order. If ordering is contracted, the shell must sort/merge by sequence or use partitioned ordering rather than emitting in arbitrary thread-completion order.

## 19. Purifying the Core Does Not Force Changing Physical Layout

### 19.1. Separate Responsibilities First, Optimize Locality Later

The first migration step can still accept:

```java
List<Line> lines
```

because the code is easy to review and test. Once profiling proves throughput needs improvement, the internal representation can change:

```text
AoS:
  Line{sku, price, qty}
  Line{sku, price, qty}
  ...

SoA:
  skuIds[]
  unitCents[]
  quantities[]
```

while keeping the API/domain contract stable:

```text
Legacy adapter -> immutable PricingInput
              -> pure calculate / specialized batch kernel
              -> Quote
              -> shell commit
```

### 19.2. Never Expose Physical Slots in the API

An ECS or SoA store can reorder rows via swap-remove, compaction, or sorting. If callers rely on `slot=42` as durable identity, migration becomes painful. Use domain IDs or generation handles with explicit mapping policies.

### 19.3. A Pure Core Anchors Differential Testing

You can maintain:

- `calculateReference(PricingInput)`: clear semantics, easy to inspect.
- `calculateRows(PricingInput)`: iterates object records.
- `calculateColumns(EncodedBatch)`: operates on columnar arrays.
- `calculateSimd(EncodedBatch)`: vectorized kernel where appropriate.

All share identical expectations, rounding, overflow, and validation semantics. A faster layout that is off by one cent, drops a tail lane, or mishandles duplicate lines is **FAILED**, not an improvement.

### 19.4. Allocations for Purity Also Have a Cost

Creating a full immutable snapshot for 10 million entities on every step can cause heavy allocation and GC. Alternatives include:

- Chunked snapshots.
- Bounded batches.
- Structural sharing / copy-on-write.
- Single-owner architecture where buffers are read-only during compute.
- Double-buffered ping-pong arrays published at a barrier.
- Preloaded long-lived immutable representations.

**Optimization does not require cloning every object.** The requirement is **clear lifetime/ownership/mutation contracts**, followed by measurement.

## 20. Moving from One Legacy Function to Two Comparable Paths

A vital stage is running **both the legacy and new paths on the exact same snapshot**, policy, and version without running external effects twice.

### 20.1. What Is Shadow Mode?

In shadow mode:

- The primary path produces the output that gets used/committed.
- The secondary path computes results solely for comparison.
- The secondary path **never writes to DB, charges, reserves, publishes, or sends emails**.
- Mismatches are recorded with sanitized, bounded, sampled data.
- Shadow-path performance is measured to account for added overhead.

```mermaid
flowchart TD
    A["Read & validate one immutable snapshot"] --> B["Legacy pricing function"]
    A --> C["New pure pricing function"]
    B --> D["Legacy result"]
    C --> E["New result"]
    D --> F["Canonical contract comparison"]
    E --> F
    D --> G["Only selected path may commit"]
    F --> H["Mismatch metrics / sampled diagnostics"]
    G --> I["Existing effects once"]
```

**Risk:** calling two full services `legacyCheckout()` and `newCheckout()` can double-charge or double-publish. That is **not safe shadow execution**. Extract computation on both sides first, or use isolated fake/stub effect boundaries.

### 20.2. Only the Same Snapshot Makes Comparison Fair

Never do:

```text
Legacy read at 10:00:00.000  -> promotion 10%
New read at 10:00:00.500     -> promotion 15%
Result mismatch
```

Both answers may be right for their respective inputs. Compare:

```text
captured snapshot:
  orderRevision=7
  promotionVersion=42
  effectiveAt=...
  currency=USD
  lines=...

legacyDecision(snapshot) == pureDecision(snapshot)
```

If the legacy implementation cannot accept a snapshot and reads the DB secretly, build a **seam/adapter** to feed it captured inputs, or limit shadow comparison to an extracted sub-step. Never assume two sequential reads are consistent simply because they happened close together.

### 20.3. What Must Be Compared?

| Property | How to Compare |
|---|---|
| Total cents, subtotal, discount, shipping | Exact |
| Currency and units | Exact, no silent conversion |
| Lines and business IDs | By ID and multiplicity policy |
| Output ordering | List comparison if contract specifies order |
| Proposed commands | Compare effect **intents**, without executing |
| Domain rejections/error codes | Compare per error contract |
| Source revision and policy version | Exact |
| Timestamp | Compare using input `effectiveAt`; never call `now` twice |
| Log traces/runtime metrics | Usually need not match bitwise, but retain required audits |
| Committed side effects | **Only the selected path** executes them |

Never compare using `Set<OrderLine>` if duplicate lines are valid: sets hide duplicates. Never ignore invalid-input discrepancies just because both paths agree on valid sums.

### 20.4. Categorize Mismatches

Examples:

- `NUMERIC_ROUNDING`: 1-cent difference.
- `MISSING_LINE`: dropped line.
- `POLICY_VERSION`: paths read different policies.
- `ERROR_CONTRACT`: one accepted an input the other rejected.
- `SORT_ORDER`: outputs differ in order where order matters.
- `STALE_SNAPSHOT`: inputs differed in revision.
- `HIDDEN_EFFECT`: new path accidentally performed I/O.
- `RESOURCE_LIMIT`: only one path exceeded memory/time budget.

Never log raw carts or customer PII just to debug. Log safe request fingerprints, redacted IDs or synthetic reproducers, amounts, and versions as permitted by policy.

## 21. Feature Flags and Canaries: Gradually Shifting Decision Authority

### 21.1. A Hypothetical Rollout Progression

| Stage | Who Returns/Commits? | Role of New Path | Gate |
|---|---|---|---|
| 0. Baseline | Legacy | Not running | Accurate baseline metrics |
| 1. Offline tests | No production effect | Golden/differential | Correctness passes |
| 2. Shadow | Legacy | Compute, compare, no commit | Mismatches within threshold |
| 3. Tiny canary | Flagged per request/tenant | Selected path commits | Errors/latency/concurrency |
| 4. Ramp percentage | Stable flag routing | Growing share of traffic | p95/p99 and correctness |
| 5. Default new | New | Legacy kept for rollback | Data compatibility |
| 6. Retire legacy | New | New path only | Rollback window ended |

Percentages, durations, and thresholds must fit your real organization and workload; this table is illustrative, not a universal production safety guarantee.

### 21.2. Flags Must Be Sticky per Idempotency Identity

If retry #1 of a request hits legacy and retry #2 hits new while transient differences exist, behavior can become inconsistent.

Therefore:

- Route variants by a stable key per logical operation where needed.
- Check existing receipts/idempotency records before executing the new calculation.
- Tag metrics/audits with version/variant.
- Never return a different `Quote` for an already-committed request key merely because a flag flipped.
- Snapshot feature flags so they do not flip mid-flight between compute and commit when semantics depend on them.

### 21.3. Code Rollback Differs from Data Rollback

If the new path writes a schema/format legacy code cannot read, toggling a feature flag **is not enough**. Ensure:

- Separate code-path rollback from schema/data rollback.
- Use expand–migrate–contract for schema evolution.
- Use dual-read/dual-write only with explicit conflict resolution and atomicity.
- Backfills/checksums and version markers.
- Possibly retain legacy-readable formats for a stabilization window.
- Reconciliation for already-executed external effects; never assume rolling back an app version "undoes" a payment.

### 21.4. When to Halt a Canary

Set explicit gates:

- **0** calculation mismatches on mandatory contract cases; only policy-approved differences allowed.
- Domain rejection and infrastructure failure rates remain within budget.
- p95/p99, CPU, allocation, and GC remain within budget.
- Zero unexpected duplicate charges/events.
- Idempotent retries and crash recovery continue working.
- Persisted data remains readable by all required consumers.
- Sample size is sufficient; p99 over 10 requests is meaningless.

**Never let "works on the happy path" replace failure and recovery testing.**

## 22. Migrating Legacy Code with Interleaved Side Effects

You cannot always extract a simple `calculate` right away. Some code looks like:

```java
// Illustrative code, dependent on specific systems:
for (OrderLine line : order.lines()) {
    if (inventoryClient.isAvailable(line.sku())) {
        reserveInventory(line);
        price += promoClient.currentDiscount(line);
        paymentClient.chargePartial(line);
    }
}
sendReceipt(order);
```

Here decisions depend **mid-loop** on external effects.

### 22.1. Three-Phase Split

One design pattern:

**Phase 1 — Gather:** fetch needed information and snapshot/define policies.

```text
product price/version
stock availability/reservation policy
promotion snapshot
currency, effective time
request idempotency key
```

**Phase 2 — Decide:** use pure functions to produce a typed `Decision/Plan`.

```text
selected lines
expected total
reservation intents
payment intent
events to publish
validation results
```

**Phase 3 — Execute:** re-verify preconditions, then commit/dispatch via transaction/saga.

```text
verify stock/version
reserve / commit transactional state
send payment with idempotency key
publish via outbox
```

### 22.2. A Pure Plan Does Not Guarantee Effects Will Succeed

If inventory had 10 units during Gather, yet another customer bought them before Execute, `Reserve(10)` can fail.

The shell must then choose:

- Return conflict and ask to retry.
- Retry with a fresh snapshot and recompute the plan.
- Queue/wait per policy.
- Acquire reservations/transactions before or during decision making if the contract requires it.

Never treat a pure decision as "inventory already reserved."

### 22.3. When Not to Batch All External Reads Upfront

A workflow whose effects depend on prior step outcomes and cannot be predicted upfront (e.g., authorization handshakes, provider partial failures, multi-step human approvals) may require **multiple shell → core → shell turns** modeled as a typed state machine.

Purity does not require "reading the entire world once upfront." It requires **each decision step to receive complete inputs for that step**.

### 22.4. State Machine Transitions Instead of Hidden Callback Chains

Example state diagram:

```text
PENDING
  |
  | command ReserveInventory
  v
RESERVED
  |
  | command RequestPayment
  v
PAYMENT_REQUESTED
  |
  | external payment confirmed
  v
PAID
```

A pure function can be:

```text
decide(currentState, event) -> nextState + commands
```

The shell executes commands, receives real events, and invokes `decide` again. Account for:

- Duplicate events.
- Out-of-order events.
- Lost/replayed messages.
- Timeouts with unknown outcomes.
- Versioned transitions and concurrency.
- Persisting state before emitting effects.

This gradually turns **effectful workflows** into explicit decision steps without pretending distributed reality disappears.

## 23. Code Organization: Split Modules by Data Boundaries, Not Mechanically by "Pure/Impure"

A hypothetical structure:

```text
pricing/
  domain/
    PricingInput
    Line
    Quote
    PricingPolicy
    PricingCalculator
  application/
    PricingService
    PricingGateway (port)
    PriceReceipt
  adapters/
    DbPricingGateway
    PromotionHttpClient
    EventOutboxAdapter
  tests/
    GoldenPricingContract
    PricingCalculatorPropertyTests
    PricingServiceFaultTests
    LegacyNewDifferentialTests
```

These names are **architectural examples**, not required directories/files to create in this exercise.

### 23.1. Boundary Adapters Translate External Types into the Core

Example:

```text
Legacy OrderEntity with lazy collections
             |
             v
Adapter validates + snapshots + maps
             |
             v
PricingInput immutable, typed USD cents
             |
             v
calculate(...)
             |
             v
Quote
             |
             v
Adapter maps to DB columns / API DTO
```

**Never let ORM entities or raw JSON `Map`s leak deep** into the core merely to write a shorter adapter. Boundary translation isolates schema changes and prevents hidden I/O.

### 23.2. Group Pure Functions by Use Case, Not a Giant "Utils" File

A `PureUtils` file holding every computation in the system quickly turns into a dependency hub. Place cores near their domain/use case so validation, policy, and versioning are reviewed together.

### 23.3. Dependency Injection Does Not Automatically Create Purity

Injecting `Clock`, `Repository`, and `HttpClient` into a `Calculator` class merely lets tests plug in fakes; if `calculate()` still invokes those dependencies, it remains effectful.

A **pure core** receives captured **values**, not I/O services. Interfaces/ports belong in the shell; data records belong in the core.

### 23.4. Do Not Turn Every Rule into Complex Dynamic Strategies

If a policy has three simple, rarely changing variants, a typed enum/record and an explicit function are often clearer than dozens of callbacks/strategy objects. DOP prioritizes **clear data and contracts**, not OOP patterns for the sake of "separating logic."

## 24. What to Measure When Migrating to a Pure Core

### 24.1. Correctness First

At minimum:

- Identical golden results and error codes.
- Ordering, IDs, and multiplicity per contract.
- Identical currency, scale, rounding, and overflow policies.
- Identical authorization and tenant isolation.
- Identical `effectiveAt` and policy version.
- Identical idempotency and transaction behavior.
- Zero double side effects in shadow mode.
- Retries and recovery never corrupt state.

### 24.2. Performance Second

| Metric | How Can It Change? | How to Measure |
|---|---|---|
| CPU time/op | Drops via cleaner code/fewer redundant steps, or rises via copying | CPU profiler, JMH |
| Allocation bytes/op | Rises from immutable snapshots or drops from projections | Allocation profiler |
| GC pauses | Can rise or fall depending on live set and allocation rate | GC logs / JFR |
| Heap / RSS | Can rise while running both legacy/new paths in shadow | Peak memory |
| Latency p95/p99 | Interaction of I/O, queues, copying, GC | End-to-end traces |
| DB calls | Drops if removing hidden lazy loads, or rises if fetching extra snapshots | Query metrics |
| Lock/queue wait | Can shift if commit/worker model changes | Wait spans / JFR |
| Throughput | Bound by compute or memory bandwidth | Load tests |
| Source-to-event lag | Rises if introducing outbox/replication | Lag metrics |
| Error rate | Can rise if stricter validation catches bad inputs | Classify bug fixes vs. regressions |

### 24.3. Example Conversion Cost

Suppose the legacy path calculates in 2 ms, while the new path takes:

- 1 ms to capture an immutable DTO.
- 1.2 ms for pure `calculate`.
- 0.6 ms to map the result back to legacy entities.
- I/O unchanged.

Compute/elapsed processing may rise from 2 ms to roughly 2.8 ms under a sequential model. In exchange:

- Eliminates hidden mutation bugs.
- Enables independent testing.
- Simplifies later layout changes or batching.
- May cut DB calls if adapters eliminate lazy loads.

**Never assume purity speeds up code immediately.** Judge migration by total value: correctness, maintainability, evolvability, and real performance.

### 24.4. Shadow Mode Can Double Compute Cost

Running both legacy and new calculations simultaneously increases CPU and allocations. Use sampling and concurrency caps; never leave shadow mode at 100% unbounded traffic near capacity.

When comparing p99 before/after, separate:
- Legacy baseline.
- Legacy + shadow overhead.
- New selected path.
- End-to-end after shadow is turned off.

Otherwise you may falsely conclude the pure core slowed the system down when you were simply paying to execute both paths.

## 25. Multi-Layer Testing Strategy for Migration

### 25.1. Golden/Characterization Suite

Cases to include:

- Empty, single, and multi-line carts.
- Boundaries on prices, quantities, bps, and shipping.
- Order-level rounding.
- Unsupported currencies.
- Duplicate SKUs if permitted by contract.
- Policy/configuration changes.
- Overflow in line multiplication, subtotal addition, and shipping addition.
- Missing/`null` fields.
- Timestamps around expiration boundaries.

### 25.2. Differential Testing

Given the same `PricingInput`:

```text
golden(input) ≟ legacyDecision(input)
golden(input) ≟ newCalculate(input)
legacyDecision(input) ≟ newCalculate(input)
```

Compare outputs strictly at the contract level. If a version does not guarantee order, canonicalize by ID **only after checking for duplicate/missing IDs**. Never turn a list into a set if multiplicity matters.

### 25.3. Property-Based / Metamorphic Tests

Properties valid **within non-overflowing domains and stated policies**:

- `discountBps=0` → `discount=0`.
- `discountBps=10_000` → `discount=subtotal`.
- Increasing shipping by `d >= 0` → total increases by `d` if no overflow.
- Increasing one line's quantity with `discount=0` increases total by exact unit price.
- Input remains unmodified after calling the core.
- Identical immutable inputs → identical outputs/errors.
- Permuting lines preserves total when discount is floored on the whole subtotal and prices are non-negative.
- Running at a different wall-clock time does not alter `calculate` since clock is not an input.

**Do not write false properties:** if discount rounds per line, permuting lines still preserves total, yet **merging two lines into one** can alter rounding. If coupons depend on line position/order, permutation is not an invariant.

### 25.4. Fault-Injection Tests for the Shell

Simulate:

1. `load` failure.
2. Policy service timeout before core computation.
3. Core throwing overflow.
4. Source revision changing between load and commit.
5. DB commit timeout with unknown outcome.
6. Retries with the same idempotency key.
7. Outbox relay re-publishing after crash.
8. Consumers receiving duplicate/out-of-order events.
9. Process restart mid-workflow.
10. Feature flag toggling between retries.

Every case must verify **both output and side-effect counts/state**, not just exception types.

### 25.5. Concurrency Tests

- Two requests with different keys competing to commit on the same revision.
- Two requests with the same key running concurrently.
- A request reading a snapshot during an update.
- Timer/feature flag/clock changing mid-flight.
- Races between cache and database.
- Writers on SoA/ECS touching the same slot or different slots with shared metadata.

The demo gateway locks on a single in-process instance; **never treat it as proof of safe distributed database concurrency**.

## 26. Anti-Patterns When "Refactoring Logic into Pure Functions"

| Anti-Pattern | Why It Is Dangerous | Remedy |
|---|---|---|
| Renaming to `calculate` while keeping JDBC inside | Hidden dependencies remain | Pass typed snapshots |
| Injecting `Clock` into `Calculator` and still calling `clock.instant()` | Output depends on external state | Pass `observedAt` |
| Reading from a mutable global `Map` | Inputs are non-deterministic | Versioned immutable snapshots |
| Using `List.copyOf` over elements containing mutable arrays | Aliases can still mutate data | Deep copy / ownership |
| "Pure" function emitting metrics/logs internally | Has side effects and overhead | Emit in the shell |
| Passing `Repository` inside the input type | Core still has indirect I/O | Inputs carry values only |
| Returning a mutable `List` callers can mutate | Cached output gets corrupted | Immutable results / defensive copies |
| Dropping validation for speed | Changes the contract | Keep identical rules and tests |
| Switching from cents to `double` | Alters rounding/precision | Fixed-point / decimal policy |
| Replacing errors with default 0 | Masks input/DB failures | Typed errors and boundaries |
| Using `Math.abs` to sanitize negative prices | Can hide refunds or bugs | Schema aligned with domain |
| Reordering external effects | Alters recovery and event order | Explicit plan/transaction tests |
| Running shadow by calling the service twice | Double charges/reservations | Compute-only shadow |
| Comparing two paths across two different snapshots | False mismatches | Identical revision/policy/clock |
| Writing outputs before the core finishes validating | Partial commits on overflow | Compute/validate before commit |
| Treating in-memory `putIfAbsent` as exactly-once | Restarts/multi-node duplicate | DB constraints / idempotency |
| Retrying infinitely on optimistic conflicts | Starvation / thundering herds | Bounded retries / backoff |
| Ignoring unknown commit outcomes | Double charges after timeouts | Status lookup / idempotency |
| Changing layout and logic in the same PR | Hard to diagnose regressions | Separate slices |
| Auto-updating goldens on mismatches | Blesses bugs | Review specs and versions |
| Copying the entire dataset per request | Heavy GC/RAM growth | Bounded batches / ownership |
| Turning every rule into callbacks/strategies | Harder to read than legacy code | Clear data/policies, small functions |
| Enabling the new path at 100% immediately | No rollback safety net | Shadow / canary / gates |
| Optimizing CPU while p99 waits on DB | Misses critical path | Profile and target bottleneck |
| Deleting legacy paths before data is backward-compatible | Rollback becomes impossible | Expand–migrate–contract |
| Believing function purity solves security | Tenant/auth checks can still fail | Enforce authorization at boundary |

### 26.1. How to Spot a Migration That Has Not Actually Progressed

If after a PR:

- Tests must still boot a DB or HTTP client to test subtotal.
- The core still reads `System.currentTimeMillis()` or global config.
- Results are mutated directly onto input `OrderEntity` objects.
- Retries remain undefined.
- Functions must be called in an implicit order unexpressed by the type system.
- Post-exception state is unclear.
- No golden expectations or mismatch monitoring exist.

then re-evaluate the boundaries, even if files were renamed to `domain`, `core`, or `functional`.

## 27. A Migration Plan Applicable to Real Systems

A phased plan template:

### Stage A — Observe and Lock the Contract

- Map use cases and effects.
- Document outputs, error semantics, log/audit contracts, retries, and transactions.
- Gather traces/CPU/allocation data if performance is a goal.
- Write characterization/golden tests and hand-calculated expectations.
- Identify legacy bugs not to preserve and agree on fix policies.

**Gate:** clear agreement on what may and may not change.

### Stage B — Extract a Small Calculation

- Extract pure subtotal/discount or validation logic.
- Test directly without booting a database.
- Move clock/config/remote lookups outside the core.
- Introduce typed immutable inputs/outputs.
- Keep callsites and commit behavior unchanged.

**Gate:** legacy path stays active, core unit tests PASS.

### Stage C — Normalize Data at the Boundary

- Isolate ORM/JSON/Maps from the core.
- Enforce currency/scale/version rules.
- Capture snapshots immune to concurrent mutation.
- Verify ownership, nulls, duplicates, and schemas.
- Separate side-effect intents from execution.

**Gate:** core replays deterministically from saved synthetic inputs.

### Stage D — Safe Parallel Comparison

- Legacy path commits; new path computes only.
- Feed **the exact same snapshot** to both.
- Compare exact results, errors, and identities.
- Record mismatches safely with bounds.
- Monitor shadow CPU/GC/latency overhead.

**Gate:** all discrepancies understood, zero double side effects.

### Stage E — Shift Authority via Feature Flags

- Route variants stably per logical operation.
- Small canary with replay/idempotency protection.
- Monitor correctness, errors, p99, CPU, GC, and dependency metrics.
- Prepare both code and data rollback.
- Ramp traffic once evidence warrants it.

**Gate:** new path meets acceptance criteria under live load.

### Stage F — Cleanup and Layout Optimization If Needed

- Once the rollback window ends, remove dead code after review.
- Evaluate AoS→SoA, batching, ECS chunks, and SIMD using a profiler.
- Retain reference/golden suites to prove equivalence.
- Measure conversion, memory bandwidth, cache behavior, and p99.
- Do not add complexity if gains are negligible.

**Gate:** maintainability improves, correctness stays protected, SLOs hold.

## 28. Case Study: Incrementally Migrating an Event-Metering System to a Pure Core

Consider a service ingesting resource-usage events:

```text
Event:
  eventId
  tenantId
  resourceId
  timestamp
  eventType
  units
  metadata
```

It currently runs everything in a single loop:

```java
// Legacy pseudocode — not a standalone program.
for (EventEntity event : repository.fetchNew()) {
    if (tenantService.allowed(event.tenantId())) {
        double price = priceClient.currentRate();
        MutableUsage usage = cache.get(event.resourceId());
        usage.total += event.units() * price;
        repository.save(usage);
        broker.publish(event);
        logger.info("processed {}", event.eventId());
    }
}
```

Current problems:

- Price/rate is re-fetched per event and can vary mid-batch.
- Cache holds mutable `MutableUsage` with no explicit owner.
- Math uses `double` with undefined rounding.
- DB save and publish can split, risking duplicate events after crashes.
- Tenant check makes external service calls inside the hot loop.
- ORM `fetchNew()` may materialize excessive records.
- Benchmarks fail to separate compute CPU from network wait.

### 28.1. Stage 1 — Observe and Lock the Contract Only

The team defines:

- Event ID is unique within a tenant/producer namespace.
- Units are non-negative, capped by configured quotas.
- Price specifies currency, unit, and version.
- Records count only if the tenant is authorized under policy at `effectiveAt`.
- Duplicate events never double-increment totals.
- DB state and "processed" events meet the consistency contract.
- Missing policies/rates must not default to 0.
- Define event ordering requirements; if time-dependent, specify watermark and tie-break rules.

Write small golden cases:

| Event | Units | Unit Price | Expected Usage Charge | Why |
|---|---:|---:|---:|---|
| A | 2 | 125 cents | 250 cents | Valid |
| B | 0 | 125 cents | 0 cents | Valid if units=0 allowed |
| C | 3 | 200 cents | 600 cents | Valid |
| D | 1 | 125 cents | Rejected | Tenant unauthorized |

Add duplicate A to verify **accumulated totals do not add 250 cents again** on retry. That tests **workflow correctness**, not just multiplication.

### 28.2. Stage 2 — Extract Charge Calculation

Create a pure calculation:

```java
static long chargeCents(
    long unitPriceCents,
    long units
) {
    if (unitPriceCents < 0 || units < 0) {
        throw new IllegalArgumentException();
    }
    return Math.multiplyExact(
        unitPriceCents, units
    );
}
```

Inside the legacy loop, keep fetching rates/tenants/DB as before while **calling `chargeCents` instead of inline math mixed with I/O**. Golden tests run without a DB and verify overflow policy.

### 28.3. Stage 3 — Move I/O to the Processing Boundary

A boundary adapter constructs:

```text
UsageBatchInput:
  sourceOffset
  policyRevision
  rateRevision
  effectiveAt
  authorizedTenantIds
  events: [TypedEvent...]
```

The core takes the input and computes:

```text
UsageBatchDecision:
  accepted: [EventId, ChargeCents]
  rejected: [EventId, ErrorCode]
  updatedTotals: [ResourceId, AmountCents]
  effectIntents: [PersistUsage, PublishProcessed]
```

These types illustrate domain structure; **they do not require keeping lists/`Map`s verbatim on the hot path**. Where needed, they can become primitive arrays/chunks sharing identical ID mappings.

### 28.4. Stage 4 — Deduplicate and Commit

The effect path executes:

1. Verify batch/source revision.
2. Deduplicate event IDs using an appropriate durable mechanism.
3. Persist usage/totals and processed markers in the same transaction if possible.
4. Write outbox messages.
5. ACK the source only per checkpoint/idempotency contract.
6. Relay publishes with consumer-side deduplication for duplicate deliveries.

Do not stuff all `seenEventIds` into an unbounded `Set` in the core and claim the pipeline has bounded memory. Dedup state requires retention, indexing, partitioning policies, and memory measurement.

### 28.5. Stage 5 — Optimize by Access Pattern

Once the core has golden tests and typed data:

- If CPU profiles show AoS traversal dominates CPU, test SoA/typed batches.
- If unused `metadata` drives memory pressure, try selective decoding.
- If DB waits dominate, try batched writes and index/transaction tuning.
- If queue backlogs grow, add backpressure and bounded in-flight jobs.
- If event processing is independent per tenant/resource partition, evaluate parallel partitions with clear ownership.

**Never assume SIMD helps** if 80% of elapsed time is DB wait. Columnar layouts aid narrow scans, whereas hot indexed lookups may still be preferable.

### 28.6. Pre-Switchover Gate

- Golden charge/overflow/tenant checks PASS.
- Differential results by event ID and resource ID PASS.
- Duplicate events after retries do not inflate totals.
- Missing policy/rate is never treated as zero.
- No contract-violating publish-before-commit.
- Snapshots/source offsets are consistent.
- Queue memory and dedup state are bounded.
- p99, throughput, CPU, allocation, GC, and DB load stay within budget.
- Code/data rollback and handling of already-committed events are ready.

This case study shows **"refactoring into pure functions" is not a single refactor**, but a sequence of steps removing hidden dependencies and raising verifiability.

## 29. Practice Exercises

### Exercise 1 — Identify Pure Functions

Given:

```java
long a(long x, long y) { return x + y; }
Instant b() { return Instant.now(); }
long c(long[] values) {
    long sum = 0;
    for (long value : values) sum += value;
    return sum;
}
void d(String message) { logger.info(message); }
```

**Task:** classify by contract purity, accounting for overflow and mutable array aliases.

**Hint:** `a` is deterministic under Java wrap semantics; `b/d` have effects; `c` has stable input only when ownership/immutability is guaranteed.

### Exercise 2 — Find Hidden Dependencies

A function `calculateDiscount(OrderEntity)` calls lazy-loaded `order.getLines()`, global config, and `Instant.now()`.

**Task:** list the effects and design a typed input so the core needs none of them.

**Hint:** capture lines, policy, and `effectiveAt` in the shell.

### Exercise 3 — Draw Functional Core / Imperative Shell

A service handles HTTP requests, reads SQL data, applies promotions, generates emails, and saves to the DB.

**Task:** draw the core/shell boundary diagram and indicate where authorization runs.

**Hint:** shell authenticates sources/claims, core can decide on verified permissions; shell commits and dispatches.

### Exercise 4 — Smallest Migration Step

An 800-line legacy method parses CSV, computes totals, and sends HTTP requests.

**Task:** choose one small function to extract first; write preconditions and a minimal golden test.

**Hint:** summing over typed lines after parsing/validation provides a clear boundary.

### Exercise 5 — Hand-Calculated Golden Result

Two lines: 2 × 12,500 cents and 3 × 2,000 cents, discount 1,500 bps, shipping 3,000 cents.

**Task:** compute subtotal, discount, and total with flooring at the subtotal level.

**Hint:** 31,000; 4,650; 29,350 cents.

### Exercise 6 — Rounding Granularity

Two lines at 1 cent each, 50% discount.

**Task:** compare per-line discount flooring versus order-subtotal flooring.

**Hint:** total discounts are 0 and 1 cent respectively—a real business difference.

### Exercise 7 — Intermediate Overflow

Subtotal = `Long.MAX_VALUE`, discount = 10,000 bps.

**Task:** should you compute `subtotal * 10000 / 10000` directly in `long`? How do you preserve the result?

**Hint:** `BigInteger` or another proven exact formula.

### Exercise 8 — Mid-Batch Error

A batch has 20 entities; the 19th overflows while the first 18 have already been written into the source arrays.

**Task:** identify the bug and propose a validate/compute/commit approach.

**Hint:** use candidate buffers or validate-all before applying under an owner.

### Exercise 9 — Clock Boundary

A promotion expires at 12:00:00Z. Legacy code calls `Instant.now()` per line.

**Task:** when switching to one `effectiveAt` for the whole request, what behavior can change?

**Hint:** lines evaluated on opposite sides of the expiration instant; requires policy approval.

### Exercise 10 — Randomness and Idempotency

A request selects a random gift and times out after the DB commits. A retry invokes `Random` again.

**Task:** how do you avoid returning two different gifts for the same request?

**Hint:** persist the initial decision keyed by idempotency key; generate randomness at the boundary, keep the decision pure.

### Exercise 11 — Record Immutability

```java
record Input(long[] values) {}
```

**Task:** prove why the constructor/accessor does not make the array immutable; propose two fixes.

**Hint:** defensive clone or explicit ownership/no-escape with defined lifetime.

### Exercise 12 — Same Snapshot

Legacy computed from order revision 7, the new path from revision 8, and they returned different prices.

**Task:** is that a pure-core bug? Design a proper comparison.

**Hint:** lock identical lines/policy/`effectiveAt`/version before comparing.

### Exercise 13 — Optimistic Concurrency

Request A reads order revision 7; B updates to revision 8; A computes price from revision 7.

**Task:** what must be checked at commit and how should conflicts/retries behave?

**Hint:** compare-and-set on expected revision; bounded retry or conflict response.

### Exercise 14 — Early Idempotency Check

Two concurrent requests with the same `(orderId, requestKey)` both see no receipt before commit.

**Task:** is an early `findCommitted` enough to guarantee a single write?

**Hint:** no; enforce atomically at database/gateway commit.

### Exercise 15 — Retry with Changed Payload

A client reuses an idempotency key for a modified cart.

**Task:** design a request-fingerprint comparison policy and suitable response.

**Hint:** either first-result-wins or reject key reuse on mismatched payload, explicitly documented.

### Exercise 16 — Exception After Charge

The payment API succeeds, then the DB commit fails.

**Task:** explain why DB rollback does not refund money and propose a safer architecture.

**Hint:** provider idempotency, durable state machine, reconciliation/outbox/saga.

### Exercise 17 — Outbox and Duplicate Delivery

An outbox relay publishes an event and crashes before marking it published.

**Task:** what must the consumer do upon receiving the event twice?

**Hint:** deduplicate / enforce idempotent effects by event ID/sequence; never assume exactly-once.

### Exercise 18 — Error Classification

A pricing call hits a negative price, a DB timeout, and an optimistic conflict at three different points.

**Task:** classify domain validation, infrastructure error, and concurrency conflict, noting retryability.

**Hint:** never turn all three into `Rejected("INVALID_PRICE")`.

### Exercise 19 — Safe Shadow Mode

A team plans to call `legacyCheckout()` and `newCheckout()` inside the same request to compare results.

**Task:** why is this dangerous? Design shadow execution without duplicate effects.

**Hint:** run only the secondary path's decision logic on the same snapshot; only one path commits.

### Exercise 20 — Comparing Ordered Outputs

Two backends return order lines in different orders; the API specifies preserving input order.

**Task:** can you sort both lists before comparing?

**Hint:** no; compare order, IDs, multiplicity, and values.

### Exercise 21 — Canary with Retries

Flag rollout assigns variants randomly per arriving request, so a retry switches processing paths.

**Task:** design deterministic variant selection per logical request.

**Hint:** persist the variant in the idempotency record or hash a stable key per policy.

### Exercise 22 — Rollback and Schemas

The new path writes `currency` + `amountMinorUnits`, while the old path reads only `totalDouble`.

**Task:** why is disabling the feature flag unsafe for rollback? Propose expand–migrate–contract.

**Hint:** legacy readability of new data is a distinct constraint.

### Exercise 23 — Conversion Benchmark

The pure core is 1 ms faster, yet the adapter spends an extra 4 ms creating/copying snapshots per request.

**Task:** what data should guide conclusions about p99 and total CPU rather than microbenchmarks alone?

**Hint:** measure end-to-end, allocations/GC, caches, queues, and I/O.

### Exercise 24 — Moving to SoA

A system uses `Line[]` and wants to move to `long[] unitCents` and `int[] quantities`.

**Task:** state invariants and tests ensuring alignment under reordering or chunking.

**Hint:** identical slot/ID mapping, identical lengths, identical validation, and total cents.

### Exercise 25 — Property Test

A `PricingInput` has `discount=0` and `shipping=0`; one line's quantity increases by 1.

**Task:** by how much should the expected total increase, and what conditions bound it?

**Hint:** exact `unitCents` provided no overflow and no quantity-tiered rules exist.

### Exercise 26 — Distinguishing Two Speed Metrics

After migration, CPU time drops 25% yet p99 rises 8%.

**Task:** propose three causes and how to measure each.

**Hint:** copy/allocation overhead, lock/queue wait, DB interactions, GC, or load skew.

### Exercise 27 — Knowing When to Stop Migration

A small service has simple pricing, golden tests, and light abstractions; adding dozens of strategy objects would make it harder to read.

**Task:** when should migration stop? Give risk-management criteria.

**Hint:** when boundaries are clear, testable, and performance/maintainability targets are met; do not chase "100% pure."

### Exercise 28 — Deployment Plan Design

For a service reading a DB, computing, and publishing events, draft a six-stage plan: characterization, pure extraction, snapshot, shadow, canary, cleanup.

**Task:** for each stage list deliverables, correctness gates, metrics, and rollback.

**Hint:** use the table in section 27 and add owners/versions for every effect.

## 30. Step-by-Step Pure-Function Migration Checklist

### 30.1. Before Changing Code

- [ ] Selected **one use case** and a small slice, not the whole program in one refactor.
- [ ] Documented inputs/outputs, errors, and side effects of the legacy path.
- [ ] Identified clock, randomness, global mutable state, lazy loading, and hidden network calls.
- [ ] Specified effect ordering and transaction/commit policies.
- [ ] Separated behaviors to preserve from legacy bugs chosen for intentional fixes.
- [ ] Built characterization/golden fixtures covering boundary cases.
- [ ] Recorded CPU/GC/latency baselines if performance is a goal.

### 30.2. Core Design

- [ ] Core receives typed **captured values**, never repositories/clients.
- [ ] Inputs/outputs define units, schemas, currency, nullability/duplicate policies.
- [ ] Defined numeric overflow, rounding, ordering, and error policies.
- [ ] External clocks, randomness, and config/policies are passed as data.
- [ ] Zero logging, DB writes, HTTP/event calls, or global state mutation in the core.
- [ ] Inputs are never mutated; mutable aliases and snapshot lifetimes are handled.
- [ ] Independent golden expectations exist rather than generating expected values from optimized code.
- [ ] Property/differential tests and invalid/boundary inputs are covered.
- [ ] Identical input + version produces repeatable results.

### 30.3. Shell Design

- [ ] Boundary adapters translate ORM/JSON/legacy state into typed inputs.
- [ ] Multi-source snapshots satisfy version/`effectiveAt` consistency contracts.
- [ ] Authorization/tenant policies are preserved across projections.
- [ ] Commits verify revision/concurrency atomically at the proper boundary.
- [ ] Idempotency keys and request fingerprints are defined.
- [ ] Retries are bounded and unknown outcomes are handled.
- [ ] Outbox/transaction/saga needs are addressed for external effects.
- [ ] For all-or-nothing batches, no partial writes occur before validation finishes.
- [ ] For SoA/ECS/chunks, owners, mappings, and publication barriers are explicit.

### 30.4. Rollout and Operations

- [ ] Shadow runs compute-only with zero double-charging or double-publishing.
- [ ] Both paths compare on **identical snapshot/policy/clock**, never two independent reads.
- [ ] Mismatches are categorized and stored safely without logging raw sensitive data.
- [ ] Canary/flags stay sticky across retries per logical operation.
- [ ] Rollback covers both **code and data/schemas** when needed.
- [ ] Verified fault injection, concurrency, and restart recovery.
- [ ] Measured conversion/build overhead, CPU, allocations, GC, p95/p99 latency, throughput, and I/O.
- [ ] Legacy code is removed only after the rollback window closes and consumer compatibility holds.
- [ ] All contract changes are versioned and reviewed.

## 31. Key Takeaways

- **Pure functions take data and return data; the shell interacts with the world.** Separating the two simplifies testing and reasoning, without eliminating I/O or system concurrency.
- **Migrate incrementally, never rewrite everything at once.** Start with one clear computation with golden expectations, then expand to policies, validation, and orchestration.
- **Inputs must be genuinely stable snapshots.** `record` and `List.copyOf` do not by themselves guard against every alias or cross-revision database inconsistency.
- **Clock, randomness, config, and API responses** should be captured at boundaries and passed into the core as values whenever they affect decisions.
- **A pure result is not a committed side effect.** Versioning, authorization, idempotency, transactions, outboxes, and unknown outcomes remain shell/infrastructure responsibilities.
- **Correctness covers errors and post-error state.** Never leave partial updates on overflow if the contract demands all-or-nothing.
- **Preserved behavior must be specified:** money, currency, rounding, IDs, order, nulls, errors, and timestamps. Contract changes need approval, not a refactor label.
- **Shadow mode runs only the secondary computation**, never two side-effecting workflows. The active path commits once.
- **Canaries and rollbacks must account for persisted data**, not just code flags. Retries with the same idempotency key need consistent results and routing.
- **Purity does not automatically make code faster.** Copying/snapshotting carries cost; optimize AoS/SoA/ECS/batching/SIMD only when profiling and correctness suites justify it.
- **Golden/reference suites are long-term assets:** they protect your freedom to change storage and execution strategies without altering user-observable outcomes.

In Data-Oriented Programming, **incrementally refactoring processing into pure functions** is the transition from hidden dependencies to **explicit data contracts, stable inputs, and deterministic outputs**. Once decision logic is separated from effect execution, every small change can be tested, compared, rolled out gradually, and rolled back under control. Only then do optimizations like columnar layouts, batching, or SIMD stand on a reliable foundation: **preserved business semantics, minimal unintended state, and performance verified by data**.
