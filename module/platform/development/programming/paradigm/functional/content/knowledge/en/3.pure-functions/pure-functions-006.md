# Turning hidden dependencies into explicit parameters to control behavior

A function appears to take only an **order value**, yet each run produces a different result. The cause may not lie in the order parameter: the function silently reads the **system clock**, **global configuration variables**, **default locale**, **currently logged-in user**, **random number generator**, or **database**. Data outside the signature is called a **hidden dependency**. When it changes unbeknownst to the caller, the function's behavior becomes hard to predict, reproduce, and test.

In Functional Programming, a key design approach is **bringing factors that determine the result explicitly into the parameter list**. For example, rather than letting a pricing function ask "what time is it?", the orchestration layer fetches the timestamp and passes it in. Rather than reading a tax rate from a singleton, the function takes a resolved **tax policy**. Rather than calling an API mid-decision, the function accepts preloaded data and returns the decision to execute.

This mindset relates directly to **pure functions**, **immutable data**, **referential transparency**, and **side-effect control** in the **FUNCTIONAL_PROGRAMMING** module. The goal is not blindly adding a parameter to every function at all costs. The goal is distinguishing **input data**, **effectful capabilities**, and **boundaries responsible for fetching data from the outside world**.

Primary examples use **Java 8+**; several TypeScript snippets illustrate the same reasoning in JavaScript environments. Examples note when they are complete programs and when they are API sketches.

## Learning objectives

After this lesson, you will be able to:

1. Recognize forms of hidden dependencies: time, randomness, configuration, locale, timezone, environment, global mutable state, ThreadLocal, database, network, and security context.
2. Distinguish **parameterizing a pre-fetched value** from **injecting a provider/capability that can cause side effects**.
3. Convert a function depending on the clock or global configuration into a computation **deterministic in its parameters**.
4. Distinguish **reproducibility in tests** from **true purity**.
5. Use the **functional core / imperative shell** pattern to separate I/O reads from decision-making and effect execution.
6. Design lean immutable contexts, avoiding bloated context objects or hidden service locators.
7. Test boundary scenarios without altering the system clock, changing process-wide locales, or booting a database.
8. Analyze the impact of this approach on concurrency, caching, reliability, access control, and performance.

## 1. What does a function actually depend on?

Consider this implementation:

~~~java
static boolean canUseCoupon(Coupon coupon) {
    return System.currentTimeMillis() <
        coupon.getExpirationEpochMillis();
}
~~~

The signature shows only **Coupon**. Yet the result also depends on **the call time**. For the same coupon, a call before expiration returns true; a call afterward returns false.

We can describe it more accurately:

~~~text
Published signature:
  canUseCoupon(coupon) -> boolean

Actual dependency:
  canUseCoupon(coupon, system_time) -> boolean
~~~

When the timestamp becomes an input value, the computation becomes clear:

~~~java
import java.time.Instant;
import java.util.Objects;

static boolean canUseCoupon(
        Instant expiresAt, Instant now) {
    Objects.requireNonNull(expiresAt, "expiresAt");
    Objects.requireNonNull(now, "now");
    return now.isBefore(expiresAt);
}
~~~

Here the published policy is **expired right at `expiresAt`**, meaning the valid interval excludes the endpoint. If the business wants promotions to remain valid exactly at `expiresAt`, the condition must change and be tested. The key point is that **the time boundary is a business rule, not a random detail of the clock**.

~~~java
Instant expiresAt =
    Instant.parse("2026-12-07T09:00:00Z");

boolean before = canUseCoupon(
    expiresAt, Instant.parse("2026-12-07T08:59:59Z")
);
boolean atBoundary = canUseCoupon(
    expiresAt, Instant.parse("2026-12-07T09:00:00Z")
);

System.out.println(before);     // true
System.out.println(atBoundary); // false
~~~

**Now tests are unaffected** by wall-clock time, machine clock, default timezone, or test execution speed.

### 1.1. Visible input vs. actual input model

~~~mermaid
flowchart LR
    A["Published input: Coupon"] --> F["Compute function"]
    B["Hidden clock"] --> F
    C["Global config"] --> F
    D["User context"] --> F
    F --> R["Hard-to-reproduce result"]
~~~

Parameterization shifts the boundary:

~~~mermaid
flowchart LR
    A["Shell: read time / config / identity"] --> B["Immutable context"]
    C["Domain data"] --> D["Pure core"]
    B --> D
    D --> E["Result / decision"]
~~~

Functions in the core do not need to know **where data came from**; they only know **which values are needed** to make a decision.

### 1.2. Two questions to spot hidden dependencies

Ask:

1. If I call **the same signature with the same input values** on two machines, at two times, or for two users, can the result change?
2. Can the function **read or mutate anything outside permitted parameter values** unseen by the caller in the contract?

If yes, investigate. Not every mutation or read is a bug: logging and network calls may be a feature's main job. Yet those are **effects needing an explicit boundary**, rather than hiding behind a name that looks purely computational.

## 2. Common sources of hidden dependencies

| Source | Java example | Hidden info or effect | How to make explicit |
| --- | --- | --- | --- |
| Clock | System.currentTimeMillis(), Instant.now() | Current timestamp | Pass resolved Instant or LocalDate |
| Random | Math.random(), internal new Random() | Random state/bits | Pass draw result or protocolized random source |
| Configuration | System.getProperty(), Config singleton | Runtime params changing by env | Pass immutable policy/config snapshot |
| Environment | System.getenv() | Process env variables | Read at entrypoint, pass validated values |
| Locale | Locale.getDefault() | Formatting/character comparison rules | Pass Locale/collation policy |
| Timezone | ZoneId.systemDefault() | Local date/time interpretation | Pass ZoneId |
| User context | ThreadLocal, SecurityContextHolder | Current identity and permissions | Authenticate at boundary, pass controlled actor/permissions |
| Feature flags | FlagClient.isEnabled() | Version, rollout ratio, remote state | Freeze flag snapshot / pass evaluated decision |
| Database | Repository.findById() inside calculation | I/O, external data, connection errors | Preload in shell, pass domain snapshot |
| HTTP | api.getRate() | Network, latency, errors, timeouts | Adapter fetches rate, core receives concrete rate |
| Mutable static var | GlobalState.currentTaxRate | State changed elsewhere | Immutable parameters, eliminate mutable globals |
| Shared mutable data | Passed-in List/Map mutated via alias | State at read time | Snapshots/ownership/defensive copies |

Do not solve every row with the same "add an interface" pattern. **Data values**, **calculation rules**, **clocks**, and **I/O ports** differ in nature. The table simply helps identify **what the real inputs are** to choose appropriate boundaries.

### 2.1. Direct vs. indirect dependencies

A function that never calls `Instant.now` directly can still depend on time through another function:

~~~java
static boolean eligible(Order order) {
    return policyService.isEligible(order);
}

// If policyService.isEligible reads Clock or a database,
// eligible still has an indirect dependency.
~~~

No simple syntactic check proves a function is pure. One must trace **the entire call graph used by the computation** or establish an explicit side-effect contract.

### 2.2. What is a pure function?

In the ideal model, a pure function has two properties:

- **Output depends solely on input values**: the same inputs always produce the same observable result.
- **No externally observable side effects**: no mutating shared state, no writing files, no sending network requests, no reading evolving state from the environment.

A function can use **local mutable variables** in its implementation and remain observationally pure if nothing escapes externally and output depends only on immutable inputs.

~~~java
static long sum(long[] numbers) {
    long result = 0L;
    for (long value : numbers) {
        result = Math.addExact(result, value);
    }
    return result;
}
~~~

This function **can only be considered input-deterministic** when the array contents are not modified concurrently by someone else during the call. Naming a parameter `numbers` does not guarantee deep immutability. If write access exists elsewhere, manage ownership or copy data.

### 2.3. Referential transparency is a stronger criterion than "easy to test"

Suppose an expression `f(x)` can be replaced by its computed value without changing observable behavior. That is the intuition behind **referential transparency**. Example:

~~~java
static int doubleOf(int x) {
    return x * 2;
}

int a = doubleOf(7) + doubleOf(7); // 28
int b = 14 + 14;                   // 28
~~~

For a clock-reading function, two calls can read two different instants. Replacing one call with the other's value can change the result. **Reproducibility with a mock** is useful, yet **does not automatically prove** the production function achieves referential transparency.

## 3. Turning time into input data

Time is a classic example because it advances even when nobody updates business records.

### 3.1. Writing coupled to the global clock

~~~java
import java.time.LocalDate;

static boolean isLate(LocalDate dueDate) {
    LocalDate today = LocalDate.now();
    return today.isAfter(dueDate);
}
~~~

The function does not accept `today`, yet uses it to decide the return value. Testing year-end, New Year's rollover, or special dates becomes brittle when tied to the real clock.

### 3.2. Passing a resolved date value into the function

~~~java
import java.time.LocalDate;
import java.util.Objects;

static boolean isLate(
        LocalDate dueDate, LocalDate today) {
    Objects.requireNonNull(dueDate, "dueDate");
    Objects.requireNonNull(today, "today");
    return today.isAfter(dueDate);
}
~~~

~~~java
LocalDate dueDate = LocalDate.of(2026, 12, 7);

System.out.println(isLate(
    dueDate, LocalDate.of(2026, 12, 7)
)); // false

System.out.println(isLate(
    dueDate, LocalDate.of(2026, 12, 8)
)); // true
~~~

The function simply compares two immutable values. Tests do not wait until tomorrow or change the OS clock.

### 3.3. Who is responsible for reading the timestamp?

An adapter at the application boundary reads the timestamp once:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class DueDateApplicationService {
    private final Clock clock;
    private final ZoneId businessZone;

    DueDateApplicationService(
            Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    boolean isInvoiceLate(LocalDate dueDate) {
        LocalDate today = LocalDate.now(
            clock.withZone(businessZone)
        );
        return DueDateRules.isLate(dueDate, today);
    }
}

// Assumes DueDateRules is a class holding
// the isLate(LocalDate, LocalDate) method from the prior example.
~~~

**The application service is impure**, because it reads the clock. **`DueDateRules.isLate` can be pure** because it only takes two known dates. Both layers have distinct responsibilities, reflected directly in the dependency diagram.

### 3.4. Injecting Clock vs. injecting Instant

~~~java
import java.time.Clock;
import java.time.Instant;

static boolean expiredWithClock(
        Instant deadline, Clock clock) {
    return !Instant.now(clock).isBefore(deadline);
}

static boolean expiredWithValue(
        Instant deadline, Instant now) {
    return !now.isBefore(deadline);
}
~~~

**`expiredWithClock`** is easier to test using `Clock.fixed`, yet in principle it still **reads a temporal state source**. If `Clock.systemUTC` is passed, two calls with the same deadline and clock object can return different values.

**`expiredWithValue`** takes an immutable `Instant`. Given the same `deadline` and `now`, the output is deterministic. Therefore:

| Approach | Improves testability? | Pure in parameters? | Where to use? |
| --- | --- | --- | --- |
| `Instant.now()` inside core | Hard | No | Avoid inside decision core |
| Pass `Clock` and call `Instant.now(clock)` | Yes | Not in general | Adapter/orchestrator needing to read time |
| Pass pre-read `Instant now` | Yes | Yes if rest of logic is pure | Core evaluating time rules |

`Clock.fixed` is a great way to test adapters. Yet the essence of the **`Clock` abstraction** is time-reading capability, not a concrete point in time.

### 3.5. Instants vs. business calendar dates

**`Instant`** is a point on the UTC timeline; **`LocalDate`** is a calendar date without timezone; **`ZoneId`** resolves local date or time corresponding to an `Instant`.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant instant = Instant.parse(
    "2026-12-31T18:00:00Z"
);

LocalDate utcDate = instant.atZone(
    ZoneId.of("UTC")
).toLocalDate();

LocalDate vietnamDate = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toLocalDate();

System.out.println(utcDate);     // 2026-12-31
System.out.println(vietnamDate); // 2027-01-01
~~~

If **expiration follows a local calendar date**, the business function must know the zone or receive a `LocalDate` already derived in the business zone. Do not depend on the host machine's `ZoneId.systemDefault` because different service instances may run in different timezones.

### 3.6. Capture time once or re-read multiple times?

In a quote-calculation workflow, reading `now` per line item could cause two items near an expiration boundary to use two different timestamps and promotion rules.

~~~java
Instant pricingTime = clock.instant();

for (OrderLine line : lines) {
    decisions.add(
        pricingRules.quote(line, pricingTime)
    );
}
~~~

The code above is a **sketch**: `OrderLine`, `pricingRules`, and `decisions` are application-defined. Freezing `pricingTime` gives a single request **one reference timestamp**. However, real transactions must specify **which timestamp has legal/business effect**. The timestamp read on request arrival is not necessarily appropriate for payment confirmation minutes later.

### 3.7. The clock does not guarantee transactional consistency

Even when logic uses an explicit `Instant`, database state can change between check and write. That is a **time-of-check/time-of-use**, transaction, or versioning issue. Parameterizing `now` solves **computation determinism**, not **transactions or data freshness**.

## 4. Configuration, policies, and feature flags need boundaries

### 4.1. Reading dynamic config inside computation

~~~java
static long applyDiscount(long amountMinor) {
    int percent = Integer.parseInt(
        System.getProperty("discount.percent", "0")
    );
    return amountMinor * (100 - percent) / 100;
}
~~~

This function has multiple issues: the percentage comes from **system properties**, which can change between calls, lacks `0..100` domain validation, and `long` multiplication can overflow.

### 4.2. Turning policies into immutable values

~~~java
final class DiscountPolicy {
    private final int percent;

    DiscountPolicy(int percent) {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Percent must be between 0 and 100"
            );
        }
        this.percent = percent;
    }

    int percent() {
        return percent;
    }
}

static long discountAmount(
        long amountMinor, DiscountPolicy policy) {
    if (amountMinor < 0L) {
        throw new IllegalArgumentException(
            "Negative amount"
        );
    }
    long numerator = Math.multiplyExact(
        amountMinor, policy.percent()
    );
    return numerator / 100L; // Rounds down to minor unit.
}
~~~

**Rounding down** here is an example business choice for non-negative amounts. Real monetary systems must define smallest currency units, negative-amount handling, taxes/fees, and multiplication overflow handling explicitly.

### 4.3. Freezing configuration into a snapshot

The application layer can load Config from files, environment, or remote services, validate it, convert it into **`DiscountPolicy`**, and pass it to the core. If configuration can be updated at runtime, publish **which version/snapshot** was used for each request or computation.

~~~text
Source Config (mutable / remote)
   |
   | read + validate in adapter
   v
Immutable DiscountPolicy(percent=15)
   |
   | pass as data
   v
Pure discountAmount(amount, policy)
~~~

This also aids incident reproduction: log **`policyVersion` or `ruleId`** in events/audits (without logging secrets), then replay tests with the same inputs and rule version. Never rely on only knowing "used current config" when auditing an old calculation.

### 4.4. Feature flags can depend on users and time

~~~java
// Avoid if aiming for pure decision logic:
// if (globalFlags.isEnabled("new-pricing")) {
//     return computeNewPrice(order);
// }
~~~

Flags can vary by user, tenant, rollout percentage, application, or time. Evaluate flags in the **shell**, then pass a boolean decision or an immutable policy:

~~~java
static long calculate(
        OrderInput order, boolean newPricingEnabled) {
    return newPricingEnabled
        ? newPricing(order)
        : legacyPricing(order);
}
~~~

The helper functions and `OrderInput` in the example are sketches without declared classes. A boolean can suffice for a single simple toggle; when multiple flags and versions exist, use **explicitly named policy types** instead of ambiguous booleans.

### 4.5. Do not turn the environment into a giant parameter object

A pricing function does not need an entire **`ApplicationConfig`** containing SMTP details, API tokens, database names, and unrelated flags. Pass only **data meaningful to the calculation**—`DiscountPolicy`, `TaxPolicy`, `CurrencyPolicy`—and keep secrets in the I/O layer.

An overly broad context parameter is a **hidden dependency inside a box**: the signature shows one context variable, yet code inside can reach any service through it. Clarity comes from **narrow scope and specific types**, not merely parameter count.

## 5. Randomness: pass random outcomes or random generators?

Randomness is another kind of data coming from outside a function. A game, A/B experiment splitter, or Monte Carlo simulation needs randomness; randomness itself is not bad. What must be clarified is **where randomness enters** and **under what contract runs are reproducible**.

### 5.1. Calling Math.random inside a decision function

~~~java
static boolean winsLottery() {
    return Math.random() < 0.05;
}
~~~

The function takes no parameters, yet its result depends on a shared random source. One cannot deterministically test win/loss branches using input datasets alone.

### 5.2. Turning the random sample into a value

~~~java
static boolean winsLottery(double draw) {
    if (!Double.isFinite(draw) ||
        draw < 0.0 || draw >= 1.0) {
        throw new IllegalArgumentException(
            "draw must be in [0,1)"
        );
    }
    return draw < 0.05;
}

System.out.println(winsLottery(0.01)); // true
System.out.println(winsLottery(0.50)); // false
~~~

Now **the winning rule** is a pure function: for a specific `draw`, the result is clear. The I/O or orchestration layer generates `draw` from the chosen generator and records whatever information is needed for replay when business rules allow.

### 5.3. Passing a Random object differs from passing a draw

~~~java
import java.util.Random;

static boolean winsLottery(Random random) {
    return random.nextDouble() < 0.05;
}
~~~

This is **dependency injection**: `Random` is no longer instantiated secretly inside, and tests can supply a custom source. However, `Random` **holds advancing state**. Calling twice with the same `Random` object can return two different results. Therefore, this function is **easier to test yet not pure in the sense that the same object argument always yields the same result**.

Even when `Random` is constructed with a fixed seed:

~~~java
Random random = new Random(42L);
boolean first = winsLottery(random);
boolean second = winsLottery(random);
~~~

the result sequence is reproducible only under identical usage conditions, while generator state still advances. With concurrent access, call scheduling also affects which task gets which sample.

### 5.4. Threading random state as data

In functional languages or libraries, drawing numbers can be modeled as:

~~~text
drawRandom(seed) -> (draw, nextSeed)

gameRule(player, draw) -> Decision
~~~

Structurally pure TypeScript example:

~~~typescript
type RngState = Readonly<{ seed: number }>;
type DrawResult = Readonly<{
  value: number;
  next: RngState;
}>;

// Simple linear congruential generator solely to illustrate state threading.
// DO NOT use for cryptography, security tokens, or real-money lotteries.
function nextDraw(state: RngState): DrawResult {
  const nextSeed =
    (Math.imul(state.seed, 1664525) + 1013904223) >>> 0;
  return {
    value: nextSeed / 4294967296,
    next: { seed: nextSeed }
  };
}

const first = nextDraw({ seed: 42 });
const second = nextDraw(first.next);
console.log(first.value, second.value);
~~~

When `seed`/state is an explicit input value, state transitions are **deterministic**, without touching global variables. This is an example of **state modeling**, not a recommendation to use this LCG for security or financial fairness.

### 5.5. Cryptographic randomness requirements are a separate concern

**`SecureRandom`** and cryptographic entropy sources are essential for tokens, keys, and secrets. Never switch to a fixed-seed PRNG in production just for reproducibility, as that can make outputs predictable. A secure design separates:

- **Security shell** generating tokens from an appropriate entropy source.
- **Pure core** validating token properties or making decisions from already-generated values.
- **Tests** swapping the token-generation adapter with a controlled fake.

Purity and testability **must never trade off the security of random sources**.

## 6. Locale, timezone, and data interpretation

A hidden dependency need not look like a network API or clock; it can hide in **linguistic conventions**. Formatting currency or normalizing strings can yield different results depending on the process default locale.

### 6.1. toLowerCase without passing a Locale

~~~java
static String normalizeKey(String text) {
    return text.toLowerCase();
}
~~~

In Java, parameterless `String.toLowerCase()` uses the **default locale**, so it can produce different outputs for certain letters across different locales. The famous example is the letter **I** in Turkish.

When handling **language-independent technical codes**:

~~~java
import java.util.Locale;
import java.util.Objects;

static String normalizeTechnicalCode(String raw) {
    Objects.requireNonNull(raw, "raw");
    return raw.trim().toLowerCase(Locale.ROOT);
}
~~~

**`Locale.ROOT`** states the language-neutral choice explicitly. It does not magically make every Unicode normalization perfect; if domain codes require ASCII, NFC normalization, or complex case folding, define dedicated rules.

### 6.2. User-facing strings need a real locale

~~~java
import java.text.NumberFormat;
import java.util.Locale;

static String formatAmount(
        long amount, Locale locale) {
    NumberFormat formatter =
        NumberFormat.getNumberInstance(locale);
    return formatter.format(amount);
}
~~~

**`Locale` is an input value** determining formatting. `NumberFormat` is created fresh inside the function and does not escape; given identical arguments and the same locale data library configuration, the output is generally deterministic. However, formatted strings can change **across JDK/CLDR versions**; ideal purity and **bit-identical reproducibility across all runtime versions** are not the same guarantee.

### 6.3. Locale is not timezone

Locale governs **language/regional formatting conventions**, whereas `ZoneId` governs **timezones and instant conversion rules**. An application serving an English-speaking user operating on Vietnam time can use:

~~~java
Locale displayLocale = Locale.ENGLISH;
ZoneId businessZone =
    ZoneId.of("Asia/Ho_Chi_Minh");
~~~

Do not guess timezone from locale arbitrarily. Pass each value to the calculation that actually needs it.

### 6.4. Impact on caches and function signatures

If caching **`formatAmount(amount, locale)`** with a cache key containing only `amount`, users with another locale may receive wrongly formatted output. Making hidden dependencies into parameters reveals **every factor affecting the result that must appear in the cache key**.

## 7. User context and permissions: pass as parameters without sacrificing trust

User ID, tenant ID, roles, or permissions can hide inside `ThreadLocal`, global sessions, or `SecurityContext`.

### 7.1. Ambient context obscures logic

~~~java
// Sketch of hidden context dependence:
static boolean canApprove(Invoice invoice) {
    String role = RequestContext.currentUserRole();
    return role.equals("MANAGER") &&
        invoice.getAmountMinor() <= 10_000_000L;
}
~~~

A test calling `canApprove` must configure a hidden `RequestContext`. An async callback running on another thread may fail to inherit `ThreadLocal` as expected. The same `invoice` returns differently based on ambient context.

### 7.2. Pure decision receiving actor and policy

~~~java
import java.util.Objects;

final class ApprovalActor {
    final String userId;
    final boolean canApproveInvoices;

    ApprovalActor(
            String userId, boolean canApproveInvoices) {
        this.userId = Objects.requireNonNull(userId);
        this.canApproveInvoices = canApproveInvoices;
    }
}

static boolean canApprove(
        long invoiceMinor,
        ApprovalActor actor,
        long approvalLimitMinor) {
    Objects.requireNonNull(actor, "actor");
    if (invoiceMinor < 0L || approvalLimitMinor < 0L) {
        throw new IllegalArgumentException("Negative amount/limit");
    }
    return actor.canApproveInvoices &&
        invoiceMinor <= approvalLimitMinor;
}
~~~

This function has all inputs required to decide. It reads no `ThreadLocal` or database. Yet **who constructs `ApprovalActor` is a security question**.

### 7.3. Explicit dependencies do not mean trusting caller-supplied data

Never allow a client to send `canApproveInvoices=true` and pass it straight into the core. The shell must:

1. Authenticate identity using a trusted mechanism.
2. Resolve effective permissions/limits from an authoritative source.
3. Build an **actor snapshot** or authorization decision with clear provenance.
4. Enforce authorization checks at action time and necessary transaction boundaries.

A pure function can return **`Decision.ALLOW`**, yet it **does not prove the actor snapshot is still fresh** or that the action remains authorized when persisting. Requirements like instant revocation, tenant isolation, or race protection still belong to security and persistence layers.

### 7.4. Multi-tenancy and data isolation

Passing `tenantId` into a function makes policy selection explicit, yet repository queries must still **enforce tenant boundaries at the data layer**. Never treat a user-supplied `tenantId` parameter as sufficient isolation by itself.

### 7.5. Trace metadata is not a business-decision input

`CorrelationId`, `traceId`, or spans may be needed for logging/observability. If they serve monitoring only, keep them in the **effectful shell** rather than making pricing depend on an irrelevant `traceId`. Threading every piece of metadata through every function bloats signatures without adding clarity.

## 8. I/O is an effectful capability, not just another parameter

A function that reads a database or makes HTTP calls does not become pure **merely by receiving a `Repository` via its constructor**. A repository is **a capability to access the outside world** that can return different data on two calls, throw connection errors, block, log, or execute transactions.

### 8.1. Design hiding I/O inside computation

~~~java
// API sketch: repository is an external dependency.
static long calculateFinalPrice(String productId) {
    Product product = GlobalRepositories.products()
        .findById(productId);
    int taxPercent = GlobalConfig.taxPercent();
    return product.getPriceMinor()
        * (100L + taxPercent) / 100L;
}
~~~

The signature shows only `productId`, yet actually requires a database query and configuration lookup. Those also introduce failure modes: missing product, timeouts, out-of-range `taxPercent`, overflow.

### 8.2. Dependency injection clarifies dependencies without creating pure functions

~~~java
interface ProductRepository {
    Product findById(String productId);
}

final class PriceService {
    private final ProductRepository repository;

    PriceService(ProductRepository repository) {
        this.repository = repository;
    }

    long calculate(String productId) {
        Product product = repository.findById(productId);
        return product.getPriceMinor();
    }
}
~~~

Advantage: the repository dependency is exposed in the constructor; tests can provide a fake. However, **`calculate`** still depends on database contents at call time. A deterministic fake only makes tests deterministic; it **does not change the I/O nature** of the production implementation.

### 8.3. Separating data reading from business decisions

~~~java
// Sketch: OrderSnapshot and TaxPolicy are validated
// immutable values.
//
// Shell:
// OrderSnapshot order = repository.load(orderId);
// TaxPolicy policy = configLoader.taxPolicyFor(order);
// Quote quote = PricingRules.calculate(order, policy);
// repository.storeQuote(quote);
~~~

`PricingRules.calculate` never connects to a database or knows configuration URLs. It takes the needed values and returns `Quote`. The shell handles **I/O errors, timeouts, transactions, retries, and side effects**.

### 8.4. Functional core / imperative shell

~~~mermaid
flowchart TB
    A["HTTP / CLI / Message"] --> B["Imperative shell"]
    B --> C["Read Clock / Config / Repo / Identity"]
    C --> D["Immutable input snapshot"]
    D --> E["Functional core: Pure rules"]
    E --> F["Decision / Quote / Command"]
    F --> G["Imperative shell: write DB / publish event"]
    G --> H["Response or error"]
~~~

This does not mean the core must live in one file or the shell must be only a few lines. **Boundary of responsibilities** is what matters:

- The shell has **permission to perform effects** and handle failures.
- The core mainly **transforms values** without hunting for hidden data.
- Data crossing the boundary should have clear **types, invariants, versions, and policies**.

### 8.5. Commands or decisions instead of immediate execution inside functions

In a notification system, the core can return a description of the action:

~~~java
final class NotificationDecision {
    final boolean shouldSend;
    final String messageTemplateId;

    NotificationDecision(boolean shouldSend, String template) {
        this.shouldSend = shouldSend;
        this.messageTemplateId = template;
    }
}

static NotificationDecision decideNotification(
        boolean customerOptedIn,
        boolean shipmentDelivered) {
    boolean send = customerOptedIn && shipmentDelivered;
    return new NotificationDecision(
        send,
        send ? "DELIVERED_NOTICE" : "NONE"
    );
}
~~~

**`decideNotification`** merely describes the decision without sending an email. The shell checks `shouldSend` and calls the notification adapter, with idempotency keys and retry policies as needed. A pure computation does not guarantee an email is sent once: that belongs to the execution layer's contract.

### 8.6. Eager loading everything is not always the right design

Loading an entire database into RAM just so the core avoids calling a repository can exhaust memory. Place **effect boundaries at the right granularity**: load one `Order` aggregate, read in batches, or feed small immutable snapshots into pure transforms in a streaming pipeline. "Pure" does not mean "load all data upfront".

## 9. Value parameterization vs. provider injection

Two common approaches:

~~~java
import java.time.Instant;
import java.util.function.Supplier;

static boolean expiredValue(
        Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}

static boolean expiredProvider(
        Instant expiresAt, Supplier<Instant> clock) {
    return !clock.get().isBefore(expiresAt);
}
~~~

With **`expiredValue`**, every input determining the result is an immutable value. With **`expiredProvider`**, the result depends on `Supplier`'s behavior. A `Supplier` might always return the same `Instant`, yet might also read a real clock or throw exceptions.

### 9.1. When to choose value parameters?

Choose **values** when:

- The function needs **one snapshot** to make a decision.
- You want all steps in a pass to share the same timestamp/policy.
- Results must be cached and reproduced clearly by inputs.
- There is no need to re-query the source mid-computation.

### 9.2. When to choose providers or interfaces?

Choose **providers/capabilities** when:

- A task's responsibility **genuinely involves reading time repeatedly** over a process.
- Database, HTTP, randomness, or I/O access is required.
- Lazy loading is needed at the right orchestration layer.
- Fakes or stubs are needed to test an **effectful orchestration loop**.

When using providers, label that code an **effectful component** by contract rather than claiming purity merely because dependencies are injected.

### 9.3. "Dependency injection" is an organizational technique, not the definition of FP

Constructor injection, interface-based design, or service locators are common in OO. They expose dependencies, allow swapping implementations, and simplify testing. Yet:

~~~text
Inject DatabaseClient and query  -> Still I/O.
Inject Clock and call instant()  -> Still reads time.
Inject Random and nextInt()      -> Still depends on state.
Pass already-known Instant       -> Can be pure.
Pass Immutable PricingPolicy     -> Can be pure.
~~~

**Can be pure** because other logic also matters: if the function mutates static fields, writes logs, or alters input objects, passing `now`/`policy` is not yet enough.

## 10. Designing a context that is both clear and concise

Adding every dependency as a parameter improves clarity, yet a function with 15 primitive parameters invites argument-swapping bugs. The solution is not necessarily a "god object holding the entire world".

### 10.1. Creating purpose-built business contexts

~~~java
import java.time.Instant;
import java.util.Objects;

final class PricingContext {
    final Instant evaluatedAt;
    final DiscountPolicy discountPolicy;
    final String policyVersion;

    PricingContext(
            Instant evaluatedAt,
            DiscountPolicy discountPolicy,
            String policyVersion) {
        this.evaluatedAt = Objects.requireNonNull(evaluatedAt);
        this.discountPolicy =
            Objects.requireNonNull(discountPolicy);
        this.policyVersion =
            Objects.requireNonNull(policyVersion);
    }
}
~~~

Given the same **Order** and **immutable PricingContext**, a pure pricing function's result can be reproduced. **`policyVersion`** aids traceability. However, storing a version ID alone is insufficient if the policy contents changed and were neither saved nor reconstructible.

### 10.2. Avoid turning context into a service locator

~~~java
// Anti-pattern sketch:
// long quote(Order order, ApplicationContext ctx) {
//     return ctx.database().query(...)
//         + ctx.clock().instant().toEpochMilli();
// }
~~~

A parameter named `context` looks explicit yet packs **full access to I/O and mutable state**. `quote` remains hard to test and impossible to understand from its signature. Restrict contexts to **data needed for the decision**.

### 10.3. Avoid primitive obsession

~~~java
// Hard-to-read signature, easy to swap arguments:
// long quote(long amount, long expires, long now,
//            int percent, int tax, int zoneOffset);
~~~

Prefer meaningful types: **`Money`, `Instant`, `DiscountPolicy`, `TaxPolicy`, `ZoneId`**. Introduce value objects when they enforce invariants or clarify units; there is no need to wrap every integer in a class if there is no domain benefit.

### 10.4. Context snapshots need deep immutability

~~~java
import java.util.List;

final class UnsafeContext {
    final List<String> flags;

    UnsafeContext(List<String> flags) {
        this.flags = flags; // Mutable alias.
    }
}
~~~

A `final` field only prevents reassigning the reference; it does not stop the caller from mutating the `List`. For a context to support content-pure computations, apply **defensive copying**, and when elements hold mutable objects, manage deep immutability too:

~~~java
this.flags = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(flags)
);
~~~

When elements are immutable `String`s, copying and wrapping in an unmodifiable view suffice structurally. When elements are `Date` or mutable objects, copying the list **is not enough**.

### 10.5. Contexts can carry versions to prevent cache collisions

A policy snapshot can carry `policyVersion` and immutable policy contents. When memoizing, the cache key must include every value that genuinely affects the outcome, not just `Order` ID. If a flag, tax policy, or timestamp changes while the cache key stays identical, results can be **wrong due to hidden decision factors**.

## 11. Complete Java 8 program: quoting with explicit timestamp and policy

This example combines two common hidden dependencies: **current time** and **discount rate from configuration**. Rather than calling the clock or reading config inside the calculation, we construct immutable input values and pass them into a quote function.

**Problem conventions**:

- Prices and totals are **integers in minor currency units** of a single agreed-upon currency.
- Quantities and unit prices are non-negative; discounted amounts are non-negative.
- Coupon codes have integer percentages from 0 to 100.
- Coupons are valid **before** `expiresAt`, **excluding** `expiresAt`.
- Discount amounts round down to minor units after dividing by 100.
- `long` integer overflow is a deterministic error, never silent wraparound.
- This lesson does not demonstrate currency conversion, progressive taxes, or payment transactions.

Place the entire program below in **`ExplicitInputsDemo.java`** to compile standalone with Java 8.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ExplicitInputsDemo {
    static final class OrderDraft {
        final String id;
        final long unitPriceMinor;
        final int quantity;
        final Instant couponExpiresAt;

        OrderDraft(String id,
                   long unitPriceMinor,
                   int quantity,
                   Instant couponExpiresAt) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty Order ID");
            }
            if (unitPriceMinor < 0L || quantity < 0) {
                throw new IllegalArgumentException(
                    "Negative price or quantity"
                );
            }
            this.id = id;
            this.unitPriceMinor = unitPriceMinor;
            this.quantity = quantity;
            this.couponExpiresAt =
                Objects.requireNonNull(
                    couponExpiresAt, "couponExpiresAt"
                );
        }
    }

    static final class PricingPolicy {
        final int discountPercent;
        final String version;

        PricingPolicy(int discountPercent, String version) {
            if (discountPercent < 0 ||
                discountPercent > 100) {
                throw new IllegalArgumentException(
                    "Invalid percentage"
                );
            }
            if (version == null || version.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Empty policy version"
                );
            }
            this.discountPercent = discountPercent;
            this.version = version;
        }
    }

    static final class PriceQuote {
        final String orderId;
        final String policyVersion;
        final long subtotalMinor;
        final long discountMinor;
        final long payableMinor;
        final boolean couponApplied;

        PriceQuote(String orderId, String policyVersion,
                   long subtotalMinor, long discountMinor,
                   long payableMinor, boolean couponApplied) {
            this.orderId = Objects.requireNonNull(orderId);
            this.policyVersion =
                Objects.requireNonNull(policyVersion);
            this.subtotalMinor = subtotalMinor;
            this.discountMinor = discountMinor;
            this.payableMinor = payableMinor;
            this.couponApplied = couponApplied;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof PriceQuote)) return false;
            PriceQuote that = (PriceQuote) other;
            return subtotalMinor == that.subtotalMinor
                && discountMinor == that.discountMinor
                && payableMinor == that.payableMinor
                && couponApplied == that.couponApplied
                && orderId.equals(that.orderId)
                && policyVersion.equals(that.policyVersion);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                orderId, policyVersion, subtotalMinor,
                discountMinor, payableMinor, couponApplied
            );
        }
    }

    // Functional core: does not call clock or read config.
    static PriceQuote quote(
            OrderDraft order,
            PricingPolicy policy,
            Instant evaluatedAt) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        long subtotal = Math.multiplyExact(
            order.unitPriceMinor, order.quantity
        );
        boolean active =
            evaluatedAt.isBefore(order.couponExpiresAt);
        long discount = active
            ? Math.multiplyExact(
                subtotal, policy.discountPercent
            ) / 100L
            : 0L;
        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PriceQuote(
            order.id,
            policy.version,
            subtotal,
            discount,
            payable,
            active
        );
    }

    // Imperative shell: Clock can advance over time.
    static final class QuoteService {
        private final Clock clock;
        private final PricingPolicy policy;

        QuoteService(Clock clock, PricingPolicy policy) {
            this.clock = Objects.requireNonNull(clock);
            this.policy = Objects.requireNonNull(policy);
        }

        PriceQuote evaluate(OrderDraft order) {
            Instant now = clock.instant(); // Read exactly once.
            return quote(order, policy, now);
        }
    }

    public static void main(String[] args) {
        Instant expiry =
            Instant.parse("2026-12-07T10:00:00Z");
        Instant before =
            Instant.parse("2026-12-07T09:59:59Z");
        Instant atExpiry =
            Instant.parse("2026-12-07T10:00:00Z");

        OrderDraft order = new OrderDraft(
            "ORD-17", 1_250L, 3, expiry
        );
        PricingPolicy policy =
            new PricingPolicy(20, "discount-v3");

        PriceQuote first = quote(order, policy, before);
        PriceQuote repeated = quote(order, policy, before);
        PriceQuote expired =
            quote(order, policy, atExpiry);

        if (!first.equals(repeated)) {
            throw new AssertionError("Pure result was unstable");
        }
        if (first.subtotalMinor != 3_750L ||
            first.discountMinor != 750L ||
            first.payableMinor != 3_000L ||
            !first.couponApplied) {
            throw new AssertionError("Wrong discounted price");
        }
        if (expired.payableMinor != 3_750L ||
            expired.couponApplied) {
            throw new AssertionError(
                "Wrong expiration condition"
            );
        }

        // Test shell with Clock.fixed without changing OS clock.
        Clock fixed = Clock.fixed(
            before, java.time.ZoneOffset.UTC
        );
        QuoteService service = new QuoteService(fixed, policy);
        if (!first.equals(service.evaluate(order))) {
            throw new AssertionError("Shell mismatch");
        }

        System.out.println(
            "PASS: explicit inputs and stable calculation"
        );
    }
}
~~~

### 11.1. Why is this a pure core?

**`quote(order, policy, evaluatedAt)`**:

1. Does not call `Instant.now`, `System.getenv`, HTTP, or a database.
2. Does not write to any static field or parameter.
3. Reads only input objects immutable within the scope of the example.
4. Given the same three values, returns a `PriceQuote` **equal by value**.
5. Can throw deterministic exceptions for null, overflow, or invalid invariants; to turn expected failures into data, `Result` can be used at another API level.

**`QuoteService.evaluate`** is impure because it reads the clock; it is an adapter responsible for pinning where time is read and calling the core. Thanks to this boundary, core tests need no fake clock, while shell tests can use `Clock.fixed`.

### 11.2. Rounding policy must also be explicit

Integer division in the example rounds down because subtotal and percent are non-negative. If banking, tax, or discount rules demand another rounding mode, the rounding policy must be modeled and tested—for instance with `BigDecimal` using explicit scale, `RoundingMode`, and currency units. Passing a policy while ignoring rounding can also be an **implicit business dependency** if requirements go unstated.

### 11.3. Can `quote` be memoized?

Yes **if** inputs are immutable and the cache key includes all decision contents: fields of `OrderDraft`, fields of `PricingPolicy`, and `evaluatedAt`. Because `OrderDraft` and `PricingPolicy` in the demo do not override `equals/hashCode`, **never use those two objects directly as value-based cache keys**; use an immutable key with proper equality. Moreover, using nanosecond-precision `now` as a cache key has very high cardinality; before caching, decide whether the computation legitimately depends on **a date or validity interval** instead of an exact `Instant`. Never round timestamps arbitrarily if that shifts expiration boundaries.

### 11.4. The demo does not replace transactions

If the policy changes between quoting and checkout, the service needs a policy for **retaining quote versions**, validity windows, and re-checking at transaction time. The demo models only **a decision calculation at one point in time**, not an entire order-placement workflow.

## 12. TypeScript: turning globals into explicit inputs

In JavaScript/TypeScript, `Date.now`, `Math.random`, `process.env`, `globalThis`, or module singletons can act as similar hidden dependencies.

### 12.1. Before and after parameterization

~~~typescript
type Coupon = Readonly<{ expiresAtMs: number }>;

// Hidden clock read:
function activeImplicit(coupon: Coupon): boolean {
  return Date.now() < coupon.expiresAtMs;
}

// Decision computed from two known values:
function activeExplicit(
  coupon: Coupon,
  nowMs: number
): boolean {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(coupon.expiresAtMs)) {
    throw new Error("Invalid timestamp");
  }
  return nowMs < coupon.expiresAtMs;
}

const coupon: Coupon = { expiresAtMs: 2000 };
console.log(activeExplicit(coupon, 1999)); // true
console.log(activeExplicit(coupon, 2000)); // false
~~~

`Readonly` in TypeScript is a **type-checking** constraint, not a runtime freeze guarantee. If another JS snippet mutates the object, the function can still observe changing values. For boundary data, establish clear **validation and ownership**.

### 12.2. Reading environment at bootstrap

~~~typescript
type FeaturePolicy = Readonly<{
  enableNewPricing: boolean;
}>;

function price(
  subtotalMinor: number,
  policy: FeaturePolicy
): number {
  return policy.enableNewPricing
    ? subtotalMinor - 100
    : subtotalMinor;
}

// Shell reads env/config, validates, and builds FeaturePolicy.
// Core receives only policy and subtotal.
~~~

The snippet uses `number` to stay focused on dependencies. When handling **money or large numbers**, account for `Number.MAX_SAFE_INTEGER` and arithmetic policies; TypeScript has no built-in exact immutable `Money` type.

### 12.3. Async functions and pure transformations

~~~typescript
type User = Readonly<{
  id: string;
  points: number;
}>;

function eligibility(user: User, minPoints: number): boolean {
  return user.points >= minPoints;
}

async function checkEligibility(
  id: string,
  loadUser: (id: string) => Promise<User>,
  minPoints: number
): Promise<boolean> {
  const user = await loadUser(id);
  return eligibility(user, minPoints);
}
~~~

**`eligibility`** can be pure. **`checkEligibility`** injects a data source and awaits a Promise, yet remains an effectful component because `loadUser` can access the network, change, or fail. Writing `async/await` or passing higher-order functions does not automatically produce referential transparency.

## 13. Testing decision behavior without controlling the real environment

A direct benefit of turning dependencies into parameters is that **tests can choose inputs**, rather than altering the outside world to match a scenario.

### 13.1. Boundary-timestamp tests

~~~java
import java.time.Instant;

Instant deadline =
    Instant.parse("2026-12-07T10:00:00Z");

assert canUseCoupon(
    deadline, Instant.parse("2026-12-07T09:59:59Z")
);
assert !canUseCoupon(deadline, deadline);
assert !canUseCoupon(
    deadline, Instant.parse("2026-12-07T10:00:01Z")
);
~~~

These Java `assert` statements merely illustrate the rule; Java assertions can be disabled unless `-ea` is active. In test suites, use JUnit assertions or checks **independent of the JVM assertion flag**.

### 13.2. Property-based thinking

For the `expiresAt` and `now` rule:

- If **`now1 < now2 < expiresAt`**, both must be accepted.
- If **`now1 >= expiresAt`** and **`now2 >= now1`**, both must be rejected.
- If **`now == expiresAt`**, the coupon is invalid under this lesson's policy.

Express the input–output relation and generate many boundary cases. Parameterization helps tests catch logic flaws instead of being swayed by execution timing.

### 13.3. Policy and version tests

~~~java
// Sketch inside ExplicitInputsDemo:
PricingPolicy p10 =
    new PricingPolicy(10, "v10");
PricingPolicy p20 =
    new PricingPolicy(20, "v20");

PriceQuote a = quote(order, p10, before);
PriceQuote b = quote(order, p20, before);

// For the same Order and same timestamp,
// different policies can yield different amounts.
~~~

This snippet is a sketch inside the demo class context: the types and variables `order`/`before` were declared in section 11. It cannot run standalone by copying outside the class. The point is testing **configuration as part of the input**, rather than resetting global configuration variables between two tests.

### 13.4. Testing a clock-reading adapter with `Clock.fixed`

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock frozen = Clock.fixed(
    Instant.parse("2026-12-07T09:00:00Z"),
    ZoneOffset.UTC
);

// QuoteService accepts frozen to test the orchestration path.
~~~

Adapter tests should verify that **the `Clock` is read at the right boundary** and the policy is passed properly. Pure core tests need no `Clock`, only `Instant` values.

### 13.5. Separating logic tests from integration tests

| Test kind | Subject | What is controlled |
| --- | --- | --- |
| Pure unit test | Rules + immutable inputs | Normal inputs, boundaries, errors, outputs |
| Orchestrator unit test | Service receiving Clock/Repository | Fake clock/repository, call order, errors |
| Integration test | Real database/HTTP/clock adapters | Connections, timeouts, serialization, transactions |
| End-to-end | Full business flow | Multi-layer consistency, retries, observed failures |

Do not replace all integration tests with pure-core unit tests: data mapping, transaction timing, and security can still fail in the shell.

### 13.6. Stubs/fakes do not make everything pure

~~~java
interface RateGateway {
    long loadRateBasisPoints(String pair);
}

final class FixedRateGateway implements RateGateway {
    public long loadRateBasisPoints(String pair) {
        return 250L;
    }
}
~~~

In tests, a fake gateway stably returns `250`. Yet the production service calling the real rate gateway still performs I/O and returns time-varying values. Passing the **250 basis points** result as an input to the core lets the calculation rely solely on concrete values, while rate-fetching schedules stay in the orchestrator.

### 13.7. Testing side effects at boundaries

If the business needs to send emails or write audits, create a **fake adapter recording emitted commands** and assert exactly which commands were dispatched. The core can be tested via data decisions, while the shell is tested via **port interactions** and retry policies. There is no need to send a real email every time a conditional comparison is tested.

## 14. Concurrency, asynchrony, and input snapshot consistency

Extracting hidden dependencies also helps evaluate **what happens when multiple tasks run concurrently**.

### 14.1. `ThreadLocal` is not a reliable parameter across tasks

~~~java
// Sketch:
// String userId = SecurityContext.currentUser();
// executor.submit(() -> audit(userId));
~~~

If a callback reads `ThreadLocal` **inside an executor thread**, it may see a different context or none at all, depending on frameworks and propagation mechanisms. **Capture the appropriate identity at the request boundary**, then pass an immutable/provenance-clear context to avoid scheduling dependence. Still, audit actions must enforce security and transaction rules where applicable.

### 14.2. Freezing inputs once per decision

~~~text
Read config 10%
   |
   | task A computes price
   v
Config changes to 20%
   |
   | task B computes price
   v
Same order yet two lines use two policies
~~~

When a request requires a consistent policy, create **`PricingContext`** once and pass it to all subtasks. This eliminates nondeterminism from mid-flight global config changes.

### 14.3. Immutability must traverse nested components

A context with a `final` field holding a mutable `HashMap` can still be modified from another thread. For computations to rely on a genuinely stable snapshot:

- Use immutable types for components like `Instant`, `String`, enums.
- Create defensive copies for mutable `List`/`Map`/arrays.
- Do not return mutable internal references.
- Publish objects according to platform concurrency rules.

**`final`** on a field does not turn an entire object graph immutable.

### 14.4. Input data version can be a real dependency

If a tax or exchange rate changes during the day, passing only `rate=5%` may suffice for **current calculation**, yet fail to explain a transaction months later. For auditable quotes, store **rate source, policy version, `effectiveAt`, currency pair, and snapshot rate** per business rules.

Never re-query the current rate API when reproducing an old calculation while expecting the same answer.

### 14.5. Request-time capture vs. commit-time timestamp differ

An Order may begin processing at 09:59:59 yet commit at 10:00:02. Whether the system validates promotions at request time or commit time changes the outcome. This is a **business policy and transaction-consistency decision**. A pure core makes the timestamp choice explicit, while the shell must pick the right timestamp and enforce appropriate checks.

### 14.6. Do not keep high-privilege capabilities in a pure context

If `PricingContext` only needs `discountPercent` and `evaluatedAt`, do not pass an entire `DatabaseAdminClient` or `SecretManager` giving the core permission to call them. Doing so increases side-effect risk and expands authority surface (*ambient authority*). **Decision data** should be minimal and carry no unnecessary effect capabilities.

## 15. Caching, performance, and observability

### 15.1. Pure functions are easy to memoize, yet need complete keys

~~~java
// Sketch: wrong cache if keyed only by orderId
// while price also depends on policy and timestamp.
//
// cache.get(orderId) -> quote(order, policy, now)
~~~

If caching is used, keys must reflect every value that actually determines the result. One can pick **`policyVersion` and a defined validity window**, if that genuinely matches problem semantics. Never drop the time dimension arbitrarily just to boost cache hit rates.

### 15.2. Passing parameters is rarely the main overhead of an application

Passing an extra `Instant`/`DiscountPolicy` has a design cost and perhaps minor runtime overhead, yet is rarely the bottleneck compared to network or database calls. **Reading `Clock` once** instead of repeatedly can even save redundant work. Optimize performance only after profiling/benchmarking realistic workloads, rather than guessing from parameter counts.

### 15.3. Clear rules let logs live in the right place

~~~text
Shell logs:
  requestId, orderId, policyVersion, evaluatedAt,
  outcome, reasonCode

Core:
  quote(order, policy, evaluatedAt) -> PriceQuote
~~~

Keeping logging in the shell keeps the pure core free of I/O. Still, logs **must not contain secrets, tokens, or unnecessary PII**. To reproduce incidents, store allowed IDs/versions and safe data rather than dumping sensitive parameters into logs.

### 15.4. Errors become easier to classify

In a pure core, errors can be **invariant violations, division by zero, overflow, or inapplicable rules**. In the shell, errors can be **timeouts, connection failures, authentication, rate limits, or transaction conflicts**.

Both error groups have **different handling policies**. Never retry a pure computation failing due to invalid input as if it were a transient network glitch; nor hide a database error by returning a fake successful business value.

### 15.5. Determinism does not mean no exceptions

`Math.addExact(a,b)` can throw `ArithmeticException` on overflow; for the same `a`/`b` and arithmetic semantics, throwing is still deterministic behavior. To turn errors into **composable values**, use `Result/Either` or a custom domain validation type.

### 15.6. Avoid bloating signatures and unnecessary copies

Do not turn every local variable into a parameter. Do not copy immutable `String`/`Instant` values. Do not pass an entire application config when a function uses only one `discountPercent`. Good design balances **semantic clarity, parameter count, testability, and data-passing cost**.

## 16. Common misconceptions and anti-patterns

### 16.1. Hiding dependencies behind a pure-sounding method name

~~~java
// Function that looks like a plain data read:
// long getPrice(String sku) {
//     return remoteGateway.fetchPrice(sku);
// }
~~~

The name `getPrice` hides I/O, network failures, and price volatility. Per API contract, name it **`fetchPrice`**, return a type expressing failure/async, and isolate the call in an adapter; the core receives a loaded `PriceSnapshot`.

### 16.2. Passing `Clock` into a function and claiming it is pure

~~~java
static long remainingMillis(
        Instant expiry, Clock clock) {
    return expiry.toEpochMilli() -
        clock.millis();
}
~~~

The dependency is visible in parameters and easy to fake, yet results still vary over time when `Clock.systemUTC` is passed. To be data-pure, pass a frozen **`Instant now` or epoch millis** and check overflow if required.

### 16.3. Using a Random seed while forgetting advancing state

~~~java
Random random = new Random(7L);
int first = random.nextInt();
int second = random.nextInt();
~~~

With the same `random` reference, `first` and `second` are not forced to be equal. A seed only **reproduces a sample sequence** under fixed conditions. For a pure state transition, return the new state as a result value.

### 16.4. Passing a mutable object and implicitly treating it as immutable input

~~~java
static int countEnabled(
        java.util.Map<String, Boolean> flags) {
    int count = 0;
    for (Boolean enabled : flags.values()) {
        if (Boolean.TRUE.equals(enabled)) {
            count++;
        }
    }
    return count;
}
~~~

The function does not mutate the `Map` directly, yet if another thread changes `flags` concurrently, results become unstable and iteration can even fail depending on `Map` type. Use an immutable snapshot or manage ownership to protect the computation's assumptions.

### 16.5. Reading `ThreadLocal` inside async callbacks

~~~java
// Do not assume context propagates across threads automatically:
// CompletableFuture.supplyAsync(
//     () -> UserContext.current().getUserId()
// );
~~~

Context propagation depends on frameworks and executors. Pass an **authenticated identifier or appropriate immutable context** into the task, and enforce authorization/tenant checks at required boundaries.

### 16.6. Putting all permissions into `ApplicationContext`

~~~java
// Fails the pure-core goal:
// static Quote quote(Order o, ApplicationContext ctx) {
//     return ctx.services().pricing().fetch(o);
// }
~~~

That is a service locator wearing a parameter name. The contract still hides I/O and access rights. Explicit parameters should be **the data needed by the rules**.

### 16.7. Believing mock = pure

A mocked database can return the same value every time, yet production code still queries a database. Testability is a useful property, not the definition of a pure function.

### 16.8. Pushing I/O outside by loading all data upfront

Reducing hidden effects does not require loading massive tables into a single `List`. Process in batches, build small immutable snapshots, pass them through the core, and commit outputs. Effect separation and streaming design are compatible decisions.

### 16.9. Parameterizing time while forgetting timezone

If the business asks "has the local calendar date passed?", passing an `Instant` alone is insufficient when dates depend on `ZoneId`. Resolve the zone right at the boundary or pass a policy-derived `LocalDate`.

### 16.10. Logging the entire context for debugging

Contexts can hold personal info, permissions, tenants, or secrets. Do not blindly log every parameter just because it became an explicit input; log only permitted data sufficient for tracing.

### 16.11. Letting callers decide access permissions

An `actor` or `allowed` parameter does not prove the data came from a trusted system check. The shell must authenticate, authorize, and enforce isolation; a core can compute a pure decision yet **cannot replace the authorization system**.

### 16.12. Recomputing policies with current config during audits

If a Quote was issued under `policyVersion` v3, recalculating with "current config" v7 may fail to reproduce historical results. Store snapshots or accurately retrievable version references along with required inputs.

### 16.13. Reading different timestamps across steps requiring consistency

Reading `now` independently in each rule can make an Order simultaneously eligible in step A and expired in step B near a boundary. Capture one timestamp for a related decision, while still distinguishing it from **actual commit time** if business rules require re-checking.

### 16.14. Caching by ID alone when policy and time matter

~~~text
Actual input:
  (order, policy, evaluatedAt)

Wrong cache key:
  order.id

Risk:
  returning quotes from stale policy versions
  or different promotional windows
~~~

Cache keys must reflect all factors affecting outcomes plus an invalidation policy; hidden dependency parameters are prime candidates to get omitted from keys.

### 16.15. Equating a decision with successful execution

A pure function returning **`shouldSend=true`** does not prove an email was sent. Returning **`authorized=true`** does not prove a transaction succeeded. Keep **decisions**, **execution**, **failure detection**, and **recording outcomes** in layers with distinct contracts.

## 17. Practice exercises

### Exercise 1 — Detecting hidden dependencies

Given:

~~~java
static boolean freeShipping(long subtotal) {
    long minimum = Long.parseLong(
        System.getenv("FREE_SHIPPING_MINIMUM")
    );
    return subtotal >= minimum;
}
~~~

List hidden dependencies and potential failures, and rewrite the core function so the output depends only on two validated input values.

### Exercise 2 — Expiration timestamp

Write **`isExpired(expiresAt, now)`** with the rule that a coupon expires when `now` is **at or after** `expiresAt`. Create three tests: before, right at, and after expiration. Why should tests avoid `Instant.now`?

### Exercise 3 — Clock injection

Compare:

~~~java
boolean expired(Instant expiry, Clock clock);
boolean expired(Instant expiry, Instant now);
~~~

Which function **has a purer contract** when its implementation uses only inputs? How does `Clock.fixed` help, and why does it not automatically make every `Clock`-accepting function pure?

### Exercise 4 — Business date and timezone

What calendar date is **`2026-12-31T18:00:00Z`** in UTC and `Asia/Ho_Chi_Minh`? If business rules follow Vietnam dates, what inputs should enter the computation?

### Exercise 5 — Locale and technical codes

Given `normalizeKey(s) = s.toLowerCase()` in Java, why can output differ across machines with different default `Locale`s? Rewrite it for language-neutral technical codes.

### Exercise 6 — Random supplier

`pickPrize(Random random)` calls `nextInt` and decides a prize. Can tests be reproduced with a seed? Is it a pure function? Design **`pickPrize(draw)`** where `draw` is a pre-generated integer.

### Exercise 7 — Security context

`canApprove(invoice)` reads a role from `ThreadLocal`. If run inside `CompletableFuture` on another executor, what risks arise? Rewrite the decision signature accepting actor/limit and identify the trust boundary.

### Exercise 8 — Hot-reloading config

A discount policy changes from 10% to 20% while pricing a 100-line order. What can happen if each line reads a live `Config` singleton? Design a consistent snapshot for one quote pass.

### Exercise 9 — Database boundary

`quote(productId)` fetches `Product` and tax policy from a database itself. Separate into:

1. Adapter fetching `ProductSnapshot`/`TaxPolicy`.
2. Pure function calculating `Quote`.
3. Shell saving `Quote` and handling errors.

Which parts have side effects?

### Exercise 10 — Providers are not values

With the same `Supplier<Instant>` pointing to the system clock, must two calls to `expiredProvider(expires, supplier)` return the same result? To what extent does passing `Supplier` help?

### Exercise 11 — Mutable values as inputs

A sum function receives `List<Integer>` without mutating the `List`. Another thread appends an element while the function runs. Why can determinism not be assumed? Name two ownership/snapshot solutions.

### Exercise 12 — Cache keys

Shipping calculation depends on **destination, weight, carrierPolicyVersion, and evaluatedAt**. What bug arises from caching by `destination` alone? When can `evaluatedAt` be replaced by a rate-table version key?

### Exercise 13 — Function vs. capability injection

A constructor receives `UserRepository` via an interface and a method calls `repository.findUser(id)`. Has it escaped service-locator-style hidden dependencies? Is it a pure function? What should be passed for a pure rule?

### Exercise 14 — Fixed random seed and concurrency

A `Random` initialized with seed `123` is shared across multiple tasks. Are task results guaranteed identical across runs? For thread-schedule-independent reproducible simulations, how should seeds/states be distributed?

### Exercise 15 — Feature flags and A/B testing

A pricing decision depends on a per-user/tenant flag. Should each line item query the flag service directly? Describe evaluating in the shell and passing into the core.

### Exercise 16 — Purity of formatting methods

What dependencies can `String.format` or `NumberFormat` using the default `Locale` introduce? Write the signature of `formatAmount(amount, locale)`. Does `Locale` guarantee bytewise identical output across all JDK versions?

### Exercise 17 — Context objects

A billing function takes `ApplicationContext` containing database, logger, clock, smtp, secrets, and tax config. Propose a **`PricingContext`** holding only inputs genuinely used for the decision. Is copying the entire config necessary?

### Exercise 18 — Quoting at a time boundary

A request arrives 1 second before a promo expires yet commits 3 seconds after expiration. `quote` taking a captured `Instant` still executes deterministically. Why is that insufficient to decide whether the transaction gets the promo? Which policy must be clarified?

### Exercise 19 — Testing adapter and core

Using `ExplicitInputsDemo`, list three tests for pure `quote` and two tests for `QuoteService`. Which tests need `Clock.fixed`? Why is changing the OS clock unnecessary?

### Exercise 20 — Refactoring code with hidden dependencies

Given pseudocode:

~~~text
approvePayment(orderId):
  user = CurrentSession.user()
  policy = GlobalPolicy.load()
  now = Clock.systemUTC().instant()
  order = Database.load(orderId)
  if isEligible(user, order, policy, now):
      PaymentGateway.charge(order)
      Database.markPaid(orderId)
~~~

Redesign using **functional core / imperative shell**. What are the inputs to the pure decision? Where are transactions/idempotency needed to avoid double charging?

## 18. Reference answers and review criteria

**Exercise 1.** Hidden dependency is the **environment variable**; it may be missing, unparseable, negative, or change across environments. Separate bootstrap and core:

~~~java
static boolean freeShipping(
        long subtotalMinor, long minimumMinor) {
    if (subtotalMinor < 0L || minimumMinor < 0L) {
        throw new IllegalArgumentException("Negative amount");
    }
    return subtotalMinor >= minimumMinor;
}
~~~

Shell reads `FREE_SHIPPING_MINIMUM`, parses and validates, then passes the value into the core. For the same two valid numbers, the result does not depend on the environment.

**Exercise 2.** Use:

~~~java
static boolean isExpired(
        Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

Before-deadline test must be false; at-deadline true; after-deadline true. With explicit `Instant`s, tests are always reproducible. Using `Instant.now` in tests makes results depend on run time and test speed.

**Exercise 3.** The signature taking **`Instant now`** is closer to a pure calculation because `Instant` is an immutable value. `Clock` places the time source at the boundary and lets `Clock.fixed` test the orchestrator. `Clock.systemUTC` still advances; two calls with the same `Clock` object can yield different results.

**Exercise 4.** In UTC it is **2026-12-31**; in `Asia/Ho_Chi_Minh` (UTC+07 in the example) it is **2027-01-01**. If business rules follow Vietnam dates, accept `Instant + ZoneId` and convert to `LocalDate`, or let the shell derive `LocalDate` in the business timezone and pass that date to the pure rule.

**Exercise 5.** Parameterless `toLowerCase()` uses the default locale; casing rules can vary, such as for `I` in the Turkish locale. For language-independent technical codes:

~~~java
static String normalizeKey(String raw) {
    return raw.toLowerCase(
        java.util.Locale.ROOT
    );
}
~~~

If domain codes require ASCII or specific Unicode normalization, validate/normalize further; `Locale.ROOT` is not a universal fix for human names or natural-language text.

**Exercise 6.** A seed can reproduce a sequence given identical call scheduling, yet `Random` is a mutable object. Pass `draw` as a parameter:

~~~java
static String pickPrize(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("Draw outside [0,100)");
    }
    return draw < 5 ? "GOLD" : "NONE";
}
~~~

The shell obtains `draw` from an appropriate source. This is a pure rule over `draw`, not a secure random generator.

**Exercise 7.** `ThreadLocal` may not propagate across executors or may leak across requests if context cleanup fails. Pure rule signature can be **`canApprove(invoiceAmount, verifiedActor, approvalLimit)`**. The shell must authenticate the actor and permissions from a trusted source, enforce tenant isolation, and check permission changes at action time.

**Exercise 8.** If each line queries `GlobalConfig`, 50 lines might use 10% and 50 lines might use 20% depending on reload timing. Create one **`DiscountPolicy` snapshot** and `evaluatedAt` for the entire quote; record `policyVersion` for replay. If business rules intentionally allow per-line policies, model that explicitly rather than relying on config read timing.

**Exercise 9.** Adapter reading product and tax policy has I/O; pure core takes `ProductSnapshot`/`TaxPolicy` and returns `Quote`; shell persists `Quote` with I/O, transactions, and connection error handling. Do not pass the repository into `quote` to call `findById` inside the core.

**Exercise 10.** Two calls using the same `Supplier<Instant>` can differ because the Supplier reads live time. Injection allows swapping test implementations and eliminates invisible global dependencies, yet does not guarantee purity. Passing a pre-read `Instant` fixes the computation's input.

**Exercise 11.** A mutable `List` has external aliases, so another thread mutating data can change the result or break iteration. Two options: **copy the List into a snapshot** before processing (and handle mutable elements if any); or **manage ownership/synchronization** so nobody mutates while computing. An unmodifiable view without copying is insufficient if the source still has aliases.

**Exercise 12.** Caching by destination drops weight, version, and time, risking wrong shipping fees. If a carrier policy has a fixed version covering an effective interval and prices depend solely on version + other inputs, caching by **well-defined version/interval** may work. Do not omit `evaluatedAt` if prices change at boundaries not fully captured by version.

**Exercise 13.** Constructor injection makes the repository explicit at the service level, useful for testing; the service still performs I/O and is **impure**. For a pure rule, the shell fetches **`UserSnapshot` or required permission attributes**, passing the snapshot into the decision function.

**Exercise 14.** If multiple tasks share one mutable `Random`, call order and sample assignment depend on thread scheduling; identical per-task outputs across runs are not guaranteed. For reproducible simulations, assign **per-task seeds/substreams keyed by stable job ID**, or use pure state-transition functions partitioned stably. Never use simulation PRNGs for cryptographic secrets.

**Exercise 15.** If every line queries the flag service, results can change mid-order and cause excessive network calls. The shell evaluates flags for the authenticated user/tenant and builds an immutable **`FeaturePolicy`** for one pass. The core receives the policy and evaluates rules; if rollouts truly vary per line, the input model must express why.

**Exercise 16.** Using the default locale makes output vary by process settings. Signature:

~~~java
static String formatAmount(
        long amount,
        java.util.Locale locale) {
    return java.text.NumberFormat
        .getNumberInstance(locale)
        .format(amount);
}
~~~

Within a given runtime, results for the same amount/locale can stay stable; never promise **bytewise identical strings across every JDK/CLDR release**, as locale data can update.

**Exercise 17.** A sensible `PricingContext` contains **`evaluatedAt`, `DiscountPolicy`, `TaxPolicy`, currency/rounding policy**, and `policyVersion` if needed for auditing. Do not pass database, SMTP, secrets, or logger into the pure core. Capture only needed fields instead of cloning the whole global config.

**Exercise 18.** Rules could be: promotion applies if valid when request is accepted; or valid only if still active at commit; or guarded by a time-limited quote reservation. The core computes accurately for whichever `Instant` is chosen, yet **shell and transaction layers must enforce which timestamp governs** to prevent TOCTOU or applying outdated rules outside policy.

**Exercise 19.** Three core tests: (1) before expiration applies discount properly; (2) right at `expiresAt` applies no discount; (3) identical inputs return `equals`-equal `PriceQuote`s or overflow throws expected error. Two shell tests: (1) `Clock.fixed` before expiration matches pure quote; (2) `Clock.fixed` after expiration skips coupon. No OS clock modification needed: `Clock` is a shell dependency, `Instant` is core data.

**Exercise 20.** Reasonable sketch:

~~~text
Application shell:
  actor = authenticateAndAuthorizeRequest()
  policy = loadValidatedPolicySnapshot()
  order = repository.loadForUpdate(orderId)
  now = clock.instant()

Pure core:
  decision = decidePayment(
    actor, order, policy, now
  )

Shell:
  if decision.allowed:
    begin/coordinate transaction
    use idempotency key for payment operation
    handle gateway result, unknown outcome and retry
    persist state/version with concurrency guard
    emit durable event/outbox as needed
  else:
    return rejected reason
~~~

Inputs to the pure decision are **authenticated/authorized actor, Order snapshot, policy snapshot, and timestamp**. The shell handles gateway calls, transactions, optimistic locking, retry/idempotency, and audit. One must also handle cases where the gateway charged the card yet the response was lost; a pure decision cannot refund money or guarantee exactly-once execution on its own.

## 19. Summary and rules of thumb

### 19.1. Mapping hidden dependencies to explicit inputs

| Before: hidden dependency source | After: pure core input | Where value is read/created |
| --- | --- | --- |
| `Instant.now()` | `Instant evaluatedAt` | Shell/`Clock` adapter |
| Default `LocalDate.now()` | `LocalDate businessDate` | Shell with chosen `ZoneId` |
| `System.getProperty("tax")` | `TaxPolicy` snapshot | Config loader |
| `Math.random()` | `draw` or explicit `rng` state | Random adapter / state transition |
| `Locale.getDefault()` | `Locale` | User preference / application policy |
| `SecurityContext.getCurrentUser()` | `VerifiedActor`/permissions | Authentication/authorization boundary |
| `Database.load(id)` | `EntitySnapshot` | Repository adapter |
| `ExchangeRateApi.fetch()` | `RateSnapshot` + `effectiveAt`/version | Gateway adapter |
| `GlobalFlagService` | `FeaturePolicy` snapshot | Feature flag adapter |
| Mutable settings singleton | Immutable domain context | Bootstrap / request scope |

### 19.2. Checklist when refactoring a function

1. **List all actual data sources**: parameters, globals, clock, random, locale, I/O, shared state.
2. **Classify values vs. effectful capabilities**: never confuse `Instant` with `Clock` or `ProductSnapshot` with `Repository`.
3. **Place data-fetching at responsible boundaries**: bootstrap, request shell, transaction boundary, or adapters.
4. **Freeze inputs needing consistency**: policy snapshot, timestamp, actor, version.
5. **Give clear names and types**: `Money`, `Instant`, `ZoneId`, `PricingPolicy` instead of unitless `long`/`String`.
6. **Keep inputs immutable / ownership clear**: do not let mutable aliases alter results unexpectedly.
7. **Write a pure core returning decisions or new values**: hide no I/O, loggers, HTTP, or mutable global state.
8. **Test boundary values directly**: expiration dates, policy changes, random draws, locales, user permissions.
9. **Test the shell separately**: clock, repository, cancellation, timeouts, retries, version conflicts, and transactions.
10. **Verify security and observability**: trusted identity sources, no secret logging, no incomplete cache keys.

### 19.3. Decision flowchart

~~~mermaid
flowchart TD
    A["A function gives unpredictable results"] --> B{"What does it read outside parameters?"}
    B -->|"Clock / Config / Locale / Random"| C["Shell takes snapshot"]
    B -->|"Repository / HTTP"| D["Shell calls I/O adapter"]
    B -->|"Global mutable / ThreadLocal"| E["Clarify ownership and provenance"]
    C --> F["Pass required immutable values"]
    D --> F
    E --> F
    F --> G["Pure core computes Decision/Result"]
    G --> H["Deterministic tests with boundary inputs"]
    G --> I["Shell executes controlled side effects"]
    I --> J["Timeouts / transactions / idempotency / logs"]
~~~

### 19.4. Things that must never be conflated

- **Dependency injection does not automatically create purity.** Injecting `Clock`, `Random`, or `Repository` aids testing and dependency management, yet calling them can still be effectful.
- **Explicit data does not automatically guarantee deep immutability.** Passed Maps/Lists can still be mutated if aliases remain.
- **A pure decision does not prove an I/O action succeeded.** Transaction, retry, and idempotency protocols remain necessary.
- **Same input giving same output does not mean identical output across every runtime.** Locale data, library versions, floating-point policies, and deployment environments matter for bitwise reproducibility.
- **Passing `now` into a function does not solve data freshness.** Timestamp-selection contracts and versioning/transactions remain essential.

**Conclusion:** The most effective way to make logic pure is rarely hiding the outside world behind one massive interface, but **capturing what must be known at a clear boundary, passing it as meaningful values into the computation, and returning results/decisions for the orchestration layer to execute**. When hidden dependencies become explicit inputs, it becomes much easier to understand why a function returned its output, test edge cases, reproduce bugs, and manage side effects. This is a practical technique for bringing **pure functions, immutability, and function composition** into both object-oriented and asynchronous applications.
