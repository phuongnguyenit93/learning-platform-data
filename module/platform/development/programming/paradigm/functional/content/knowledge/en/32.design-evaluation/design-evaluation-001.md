# From Business Requirements to Data Types and Function Signatures

Good software design starts **before writing a loop, lambda, or Stream**. It starts by turning a business story — which often contains conditions, exceptions, time, missing data, and update operations — into **states representable by data types**, and then into **functions with signatures clear enough to reason about and test**.

In Functional Programming (*FP*), a function signature is not just a place to type parameters so they type-check. It is a map of the **inputs actually needed**, the **possible outcomes**, and the **side effects kept outside**. A signature `calculate(int a, int b) → int` might work, but it does not tell you that `a` is money, `b` is a percentage, or how an expired coupon or exceeded limit must be expressed. Designing a good `QuoteDecision decide(QuoteFacts facts)` requires more deliberate choices than converting every loop to `map`.

This lesson belongs to the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will go from a requirement on **applying a promo code to an order** to the data model, invariant rules, result types, and function signatures. Through that example, we will practice distinguishing **pure rules** from **reading the clock/database and writing results**, while applying thinking around product types, sum types, `Optional`, result-oriented design (`Result`/`Either`), and trade-offs when applying FP in Java.

**Convention:** Most examples use **Java 8**. A standalone program compilable with Java 8 is in section 12. Examples using `record`, `sealed`, or expressions close to algebraic types in later sections are explicitly labeled by version or are illustrative only. In this lesson, “pure” means not observing mutable data outside the input values and causing no external side effects, under a defined computation contract.

## Learning Objectives

After completing this lesson, you will be able to:

1. Break down a business requirement into **facts, rules, invariants, failure states, decisions, and side effects**.
2. Evaluate why `String`, `int`, `boolean`, or `Map<String,Object>` may not adequately convey domain meaning.
3. Design **immutable value objects** that validate value ranges and relationships between fields.
4. Distinguish **product types** from **sum types**, and choose appropriately among `Optional`, `Decision`, and `Result`.
5. Design a chain of signatures from **business rules → pure functions → side-effecting commands at the boundary**.
6. Represent time, configuration versions, quotas, and data sources as **explicit inputs**, without letting them leak into the core as globals.
7. Distinguish **invalid data caused by programmer bugs** from **valid business rejections** and **infrastructure failures**.
8. Verify rules for totals, discounts, boundary conditions, input invariants, rejection precedence, and race risks.
9. Recognize the limits of “type-driven design”: data types prevent many bugs, but do not automatically guarantee transactions, authorization, performance, or exactly-once execution.
10. Conduct a design evaluation using a criteria table, review questions, and a worked solution.

## 1. Start with the Business Story, Not the API

Suppose the product team states the requirement:

> When a customer applies a promo code to an order, only active customers, enabled codes, and non-expired codes are accepted. The order subtotal must reach the minimum threshold, and the customer's usage count must not exceed the limit. The discount is calculated in basis points (ten-thousandths) and capped at a maximum amount. Every quote must explain which rules and data were used. If ineligible, the system returns a reason instead of silently giving no discount. When confirmed, recording usage must avoid exceeding the limit under concurrent requests.

In a single paragraph there are **at least six groups of information**:

| Group | Information to clarify |
|---|---|
| Order | Order ID, customer, promo code, pre-discount subtotal |
| Customer | Customer ID, active status |
| Policy | Promo code, version, enabled/disabled, threshold, rate, cap, expiration |
| Usage | Corresponding customer and promo code, how many used, limit |
| Calculation rules | When eligible, check order, rounding formula |
| Execution | Which data to read, how to issue a quote, re-check, and record usage |

Do not rush to write:

```java
long calculateDiscount(String customer, String code, long total) {
    // read DB, call clock, calculate money, update usage...
}
```

This signature **does not declare** customer status, usage limit, policy, timestamp, rejection reason, or I/O errors. It forces a series of critical decisions to rely on **hidden inputs**.

### 1.1. Split One Paragraph into Testable Statements

From the requirement, write independent rules:

1. `customer.active == true`.
2. `coupon.enabled == true`.
3. `now <= coupon.expiresAt` — in this example, **exact expiration time is still valid**; after that instant, it is rejected.
4. `order.subtotalCents >= coupon.minimumSubtotalCents`.
5. `usage.usedCount < usage.allowedCount`.
6. `discount = min(floor(subtotal × basisPoints / 10_000), cap)`.
7. `payable = subtotal − discount` and is non-negative.
8. An evaluation returns **Approved(Quote)** or **Rejected(Reason)**.
9. The quote carries `coupon.version` so the policy used can be traced.
10. “Evaluated as eligible” **does not mean** “usage has been recorded”.

The operators `>=` and `<` are part of the **exact contract**. Changing `>=` to `>` is not a harmless refactor.

### 1.2. Four Categories of Questions to Ask Before Choosing Types

**Values:** “Is the promo code an arbitrary string or a normalized value?”; “Does money use `double` or integer smallest units?”

**States:** “Is an expired rejection different from a nonexistent code?”; “Can a quote be both approved and rejected?”

**Time:** “Is the exact `expiresAt` instant inclusive?”; “Can the policy version change between check and write?”

**Side effects:** “Does calculating a quote increment the usage count?”; “If writing fails or two requests arrive together, what should the system do?”

If information is missing, **document the assumptions and limits of the design** rather than inventing behavior and treating it as a confirmed requirement.

## 2. Matrix from Business Statements to Data, Functions, and Tests

A mapping table is more useful than listing classes by intuition:

| Business statement | Input fact | Function / rule | Test scenarios |
|---|---|---|---|
| Customer must be active | `CustomerSnapshot.active` | `isActive(customer)` | active and inactive |
| Code must be enabled | `CouponPolicy.enabled` | Check `enabled` | enabled/disabled |
| Not expired | `Instant now/expiresAt` | `!now.isAfter(expiresAt)` | before/at/after deadline |
| Meets subtotal | `subtotal/minimum` | `subtotal >= minimum` | at threshold, one cent below |
| Has remaining uses | `usedCount/allowedCount` | `used < allowed` | 0, near limit, at limit |
| Calculate discount | `subtotal, bps, cap` | `calculateDiscount` | 0%, 100%, cap, rounding |
| Explain rejection | `RejectReason` | `Rejected(reason)` | each branch returns right reason |
| Record usage safely | version/quota and storage | Transaction adapter | Two concurrent requests |

The table distinguishes **logic computable from a snapshot** from **actions requiring control of live state**. Even if every pure calculation in the middle is right, the system can still be wrong if recording usage is not atomic.

### 2.1. One Business Rule Often Needs Three Kinds of Tests

For “not expired”:

- **Values:** pass `now` before, equal to, and after `expiresAt`.
- **Boundary:** does the service read `Clock` at the right time and use the same `now` for a single decision?
- **Integration:** do the server and storage agree on timestamp format/precision; do saving and reading preserve the needed precision?

The first part can be done with a pure function; the latter two require controlling the **time source and infrastructure**.

### 2.2. Do Not Turn Implementation into Specification

If old code accidentally used `now.isBefore(expiresAt)`, do not infer a contract “expires at exact equality”; go back to the requirement and **lock down the policy**. For this lesson, we explicitly choose `now <= expiresAt` for ease of verification.

## 3. Classify Nouns, Verbs, and Conditions

A simple technique: mark **nouns** that can become data, **verbs** that can become functions or commands, and **conditional phrases** that can become predicates or result branches.

```text
"An [ACTIVE] customer applies a [promo code] to an [order],
 if [not expired], [meets threshold], and [has quota] then
 [calculate discount], then [record usage] upon confirmation."

Nouns/values: Customer, CouponPolicy, OrderDraft, Usage, Instant
Conditions:   active, enabled, notExpired, reachesMin, hasQuota
Calculations: calculateDiscount, decideQuote
Actions:      readFacts, reserveOrRedeem, persist, publish
```

### 3.1. Not Every Noun Needs Its Own Class

`active` as a boolean may be clear enough **inside `CustomerSnapshot`** if the domain only needs an on/off state. If real states include `ACTIVE`, `SUSPENDED`, and `CLOSED` with distinct transitions, an `enum` or **sum type** makes more sense.

Similarly, `version` can be a validated `long` inside a policy; you do not necessarily need a `VersionRepositoryFactory` just to look FP-styled.

### 3.2. Not Every Verb Is a Pure Function

`calculateDiscount` can be pure. `redeemCoupon` affects quotas and storage; it is a **side-effecting command**, requiring its own contract for transactions, errors, and idempotency.

Shifting the goal from “every method must be pure” to “**pure calculation core, explicit effect boundary**” usually yields a more practical design.

## 4. Choose Types to Prevent Confusing Meanings

The following signature has high risk of confusion:

```java
long compute(long a, long b, int c, long d);
```

Nobody knows whether `a` is subtotal, `b` is cap, `c` is basis points, or `d` is threshold. We can name parameters:

```java
long discountCents(
        long subtotalCents,
        int basisPoints,
        long maximumDiscountCents
);
```

Better, yet it is still possible to swap subtotal and cap because both are `long`.

### 4.1. Primitive Obsession Is a Signal, Not an Absolute Sin

A `long` inside a short function is not necessarily a problem. But at important API boundaries, multiple integer/same-type parameters representing **different units or roles** easily cause bugs:

```java
// Compiler DOES NOT catch swapping two long arguments.
discountCents(capCents, 1_500, subtotalCents);
```

A value object can be used:

```java
final class Cents {
    private final long value;

    Cents(long value) {
        if (value < 0L) {
            throw new IllegalArgumentException("Negative cents");
        }
        this.value = value;
    }

    long value() { return value; }
}
```

Still, both subtotal and cap would be `Cents`; avoiding swapping them requires **role-specific types**, packaging in `CouponPolicy`, using a named-field builder, or choosing an API taking a **request value object**.

### 4.2. Choose Consistent Measurements

This lesson uses **integer cents** to avoid binary representation errors from storing money in `double`. `basisPoints` means **ten-thousandths**:

\[
\operatorname{ratio}=\frac{\operatorname{basisPoints}}{10\,000}.
\]

With `basisPoints=1_250`, the rate is **12.5%**. The valid range `0..10_000` corresponds to 0% to 100%. This is a **domain assumption** of the example; real promotions might allow higher rates or different rounding rules.

### 4.3. Units Should Appear in the Name or Type

`discount` is ambiguous; `discountCents` clearly conveys the unit. `duration` should clarify whether it means seconds, milliseconds, or `Duration`. `expiresAt` should be `Instant` if referring to an **absolute point in time**, rather than an arbitrarily formatted `String`.

### 4.4. Do Not Use UUID If the Contract Does Not Require UUID

An ID can be a `String` validated against the domain format; turning every code into a `UUID` does not make the domain more accurate if real codes contain letters, hyphens, or IDs assigned by external systems. Choose types according to the **actual contract**, not technological preference.

## 5. Invariants and “Making Illegal States Hard to Represent”

An object is merely a data bag if any arbitrary combination of fields can be constructed:

```java
// Counterexample:
class CouponPolicy {
    int basisPoints;
    long minimum;
    long cap;
    java.time.Instant expiresAt;
}
```

It allows `basisPoints = -500`, `minimum = -1`, `expiresAt = null`. Every function using it has to guess whether the data is valid.

### 5.1. Validate at Value Object Creation

```java
final class CouponPolicy {
    private final int basisPoints;
    private final long minimumSubtotalCents;
    private final long maximumDiscountCents;
    private final java.time.Instant expiresAt;

    CouponPolicy(
            int basisPoints, long minimum, long cap,
            java.time.Instant expiresAt
    ) {
        if (basisPoints < 0 || basisPoints > 10_000
                || minimum < 0L || cap < 0L) {
            throw new IllegalArgumentException("Invalid policy");
        }
        this.basisPoints = basisPoints;
        this.minimumSubtotalCents = minimum;
        this.maximumDiscountCents = cap;
        this.expiresAt = java.util.Objects.requireNonNull(
                expiresAt, "expiresAt");
    }
}
```

The constructor eliminates many invalid states **as soon as data enters the domain**.

### 5.2. Distinguish Local Invariants from Relational Invariants

A `UsageSnapshot` has `usedCount >= 0` and `allowedCount > 0`. However, **two individually valid values** do not prove they belong to **the same customer/promo code being evaluated**.

You must decide whether relational invariants are:

- Checked when constructing a `QuoteFacts` containing all snapshots;
- Checked at the start of the decision function;
- Or guaranteed by a data loader with a sufficiently tight contract/query.

Never silently compute a result by pairing customer A's quota with customer B's order.

### 5.3. Immutability Must Be Deep Enough for the Data Used

`final List<Line>` does not guarantee that the `Line` elements are immutable or that the list cannot be modified. For a snapshot containing collections, **defensive copying** and immutable element value objects may be required. In our complete example, most data consists of `String`, `Instant`, integers, and enums, without mutable lists, so immutability is straightforward to verify.

### 5.4. Validating Once Does Not Mean Skipping External Input Checks

Untrusted data from HTTP/CSV/DB must be parsed and validated before creating domain objects. If the source is invalid, the API should report the error at the right boundary. Do not silently drop bad records with `filter` when the contract requires detecting and explaining them.

## 6. Product Types: Facts Needed Simultaneously

A **product type** combines multiple facts that all exist together. Conceptually:

\[
\mathrm{OrderDraft}
=\mathrm{OrderId}\times\mathrm{CustomerId}
\times\mathrm{CouponCode}\times\mathrm{Subtotal}.
\]

In Java, a class with `final` fields is a natural representation:

```java
final class OrderDraft {
    final String orderId;
    final String customerId;
    final String couponCode;
    final long subtotalCents;

    OrderDraft(
            String orderId, String customerId,
            String couponCode, long subtotalCents
    ) {
        // Validate according to contract here.
        this.orderId = orderId;
        this.customerId = customerId;
        this.couponCode = couponCode;
        this.subtotalCents = subtotalCents;
    }
}
```

This abbreviated snippet shows the **data shape**; the program in section 12 has the full validating constructor.

### 6.1. Why Group Facts into a Value Object?

Compare two signatures:

```java
Decision decide(
        String orderId, String customerId, String couponCode,
        long subtotalCents, boolean active, boolean enabled,
        int used, int allowed, int basisPoints, long min,
        long cap, Instant expiresAt, Instant now
);
```

and:

```java
QuoteDecision decide(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);
```

The second signature expresses **meaningful groups of facts**, enables invariant checks per group, and improves readability. Fewer parameters is a welcome consequence, but the primary goal is **preserving domain relationships**.

### 6.2. Distinguish Snapshots from Live Entities

`CustomerSnapshot` represents customer facts from a single read. `CustomerRepository` may read a newer version on the next call. When `decide` accepts immutable snapshots, the result is determined by **that snapshot**, without reading live state itself.

### 6.3. Product Types Do Not Mean Stuffing Everything into One Huge Context

`Map<String,Object> context` may reduce parameter count, but it loses type checking and field-name contracts. Value objects should have **clear scope and responsibility**, rather than being a grab bag holding a clock, session, repository, HTTP client, and hundreds of arbitrary fields.

## 7. Sum Types: Each Evaluation Belongs to Exactly One Result Branch

The requirement states **“approve or reject with a reason”**. That is not an object with three independent fields:

```java
// Counterexample: permits nonsensical states.
class WeakDecision {
    boolean approved;
    Quote quote;           // Can be null.
    String rejectionReason; // Can be null.
}
```

This object allows `approved=true` while `quote=null` and `rejectionReason="expired"`. Callers must check many nonsensical combinations.

### 7.1. Sum Type at the Modeling Level

\[
\mathrm{QuoteDecision}
=\mathrm{Approved}(\mathrm{Quote})
\;|\;
\mathrm{Rejected}(\mathrm{RejectReason}).
\]

Then:

- `Approved` **always carries a Quote**.
- `Rejected` **always carries a reason**.
- No object belongs to both branches simultaneously in this model.

Java 8 can use an interface and two implementing classes:

```java
interface QuoteDecision {}

final class Approved implements QuoteDecision {
    final Quote quote;
    Approved(Quote quote) {
        this.quote = java.util.Objects.requireNonNull(quote);
    }
}

final class Rejected implements QuoteDecision {
    final RejectReason reason;
    Rejected(RejectReason reason) {
        this.reason = java.util.Objects.requireNonNull(reason);
    }
}
```

`Quote` and `RejectReason` are domain types defined in section 12.

### 7.2. Risk of Non-Sealed Interfaces in Java 8

A Java 8 `interface` does not prevent other classes from implementing it, unless access modifiers and package/module organization restrict it. Therefore, the pattern above **expresses the sum-type idea**, but the Java 8 compiler cannot exhaustively guarantee only two branches the way `sealed` does in Java 17+.

In the standalone program, we use an `interface` with well-defined result classes; callers still need to handle an unexpected subtype if the API boundary allows other subtypes to appear.

### 7.3. What If Multiple Rejection Reasons Must Be Returned Together?

A design with `Rejected(reason)` picks **the first reason according to check order**. If the UI needs to show **all reasons**, the design can change to:

```text
Rejected(nonEmptyList<RejectReason>)
```

and the function must **collect all violations** (possibly using a validation/applicative model). This is a decision about the **output contract**, not just replacing an enum with a List. You also need to define whether to keep checking conditions that may fail or incur I/O.

## 8. `Optional`, `Result`, Exceptions, and Business Decisions

These four mechanisms express **different meanings**:

| Situation | Usually appropriate representation | Explanation |
|---|---|---|
| Customer might not exist in repository | `Optional<CustomerSnapshot>` | Not found is a normal state if the contract defines it so |
| Promo code exists but is expired | `Rejected(EXPIRED)` | A business decision needing explanation |
| API record has negative price | Parse/validation error or `Result<Valid,Error>` | Invalid input, not “ineligible” |
| Database timeout | Tagged infrastructure error / exception | Not `Optional.empty()` |
| Programmer bug pairing mismatched customer/quota IDs | `IllegalArgumentException` / explicit violation | Violates pure core precondition |
| Approved value | `Approved(Quote)` | Carries meaningful result |

### 8.1. `Optional.empty()` Does Not Mean “Any Failure”

If a repository returns `Optional.empty()` when **not found**, that is clear. But if an adapter catches all timeouts and returns empty, callers may mistakenly believe **the customer does not exist**. Distinguish **not found** from **service unavailable** from the start.

### 8.2. `Result<T,E>` Is Not a Standard Java 8 Type

Many FP libraries provide `Either` or `Result`. Standard Java 8 has `Optional`, exceptions, and functional interfaces, but **no standard generic `Result<T,E>`**. If you use `Result`, you must define it yourself or choose a library with an appropriate contract.

### 8.3. Do Not Use Exceptions for Every Normal Branch

“Customer has exhausted quota” is an expected outcome that can return `Rejected(USAGE_LIMIT_REACHED)`; it does not need to throw `IllegalStateException`. By contrast, “negative subtotal” is an **input violating `OrderDraft` invariants**, so the constructor can reject it immediately.

### 8.4. An Error Classification Rule

Ask yourself:

1. **Can a legitimate user encounter this state?** If yes, treat it as a business result branch.
2. **Did the data source violate the contract?** Report an informative validation/integration error.
3. **Did infrastructure fail?** Keep infrastructure errors and retry/timeout policies separate.
4. **Did a programmer violate a precondition?** Fail fast; do not disguise it as an “ineligible” result.

A good result type ensures callers **do not have to guess**.

## 9. From Business Verbs to Reasonably Typed Function Signatures

A sensible functional pipeline might look like:

```text
request / external state
         |
         v
  [read + validate]
         |
         v
   QuoteFacts (snapshot)
         |
         v
   decideQuote(facts)
         |
         +--> Rejected(reason)
         |
         +--> Approved(quote)
                     |
                     v
             [commit/redeem]
             transaction + I/O
```

### 9.1. Core Signatures

```java
static QuoteDecision decideQuote(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);

static long calculateDiscountCents(
        long subtotalCents,
        int basisPoints,
        long capCents
);
```

These two functions can be **pure** when inputs are immutable, algorithms are deterministic, and no I/O is performed.

### 9.2. Shell Signatures Differ from Core Signatures

```java
interface CustomerRepository {
    CustomerSnapshot load(String customerId);
}

interface CouponRepository {
    CouponPolicy load(String couponCode);
}

interface UsageRepository {
    UsageSnapshot load(String customerId, String couponCode);
}
```

In this snippet, `load` is an external operation: it needs contracts for **not-found, infrastructure errors, and consistency**. Writing an interface does not magically make those reads pure.

A shell might do:

```java
CustomerSnapshot customer = customerRepo.load(order.customerId());
CouponPolicy coupon = couponRepo.load(order.couponCode());
UsageSnapshot usage = usageRepo.load(
        order.customerId(), order.couponCode());
Instant now = clock.instant();

QuoteDecision decision = decideQuote(
        order, customer, coupon, usage, now);
```

This is **illustrative orchestration code**, with repositories and getters supplied by the application; it is not part of the standalone program in section 12. The shell must handle missing data or errors **before** calling the core, according to a clear contract.

### 9.3. Which Inputs Should Be Passed Explicitly?

If a rule uses:

- **Current time:** pass `Instant now` into the core; inject `Clock` at the shell.
- **Policy:** pass a versioned `CouponPolicy`, do not read `static currentCoupon`.
- **Quota:** pass a `UsageSnapshot` fetched under the appropriate key.
- **Exchange rate:** if currency conversion exists, pass the rate snapshot, unit, and rounding rule.
- **Display locale:** pass `Locale` into formatting functions (do not confuse with monetary calculation algorithms).

Moving information into inputs makes **dependencies explicit**, though it does not guarantee **all data is up-to-date or consistent across sources**. The shell remains responsible for acquiring consistent snapshots.

### 9.4. Name by Decision, Not by Technique

`decideQuote`, `calculateDiscountCents`, and `reserveCouponUsage` convey clearer intent than `processData`, `handle`, or `executeFunction`. Names should express **business semantics** while types express **information structure**.

## 10. Designing Approved and Rejected Outcomes

An approved decision is more than just a discount number:

```text
Approved(
    Quote {
        orderId,
        customerId,
        couponCode,
        policyVersion,
        subtotalCents,
        discountCents,
        payableCents
    }
)
```

The result carries enough data for the caller to know **who the quote applies to, for which order, and under which policy version**. If full audit evidence is needed, meaningful fields like `evaluatedAt` or `factsVersion` can be added.

### 10.1. Basic Laws of `Quote`

In the lesson's non-negative domain:

\[
0\leq discount\leq subtotal
\]

\[
payable=subtotal-discount
\]

\[
discount\leq coupon.maximumDiscountCents.
\]

Because basis points are constrained to `0..10_000`, the percentage discount never exceeds the subtotal; after applying the cap, it still does not exceed it. A `Quote` constructor can enforce these laws if the object can be constructed from multiple places.

### 10.2. Choose Rejection Precedence Openly

An order can violate **multiple conditions** simultaneously. For example, an inactive customer **and** an expired code. If the output is **a single `RejectReason`**, a priority rule is required.

In section 12's program, we choose:

1. `CUSTOMER_INACTIVE`.
2. `COUPON_DISABLED`.
3. `COUPON_EXPIRED`.
4. `BELOW_MINIMUM`.
5. `USAGE_LIMIT_REACHED`.

This is an **illustrative choice for determinism**, not a universal standard for every system. If product requirements prioritize another reason, you must update the specification and tests, not merely reorder `if` statements for aesthetics.

### 10.3. Rejection Reasons Are Not Display Messages

`enum RejectReason` should hold **stable semantic codes**; the UI layer translates them into messages in the appropriate language. Avoid making business logic depend on the localized wording of a display message that will be translated or edited.

### 10.4. Do Not Return “0 Discount” When Rejecting

`discount=0` can be a valid approved quote for a **0% promo rate** or a valid order with zero discount. It is **not equivalent** to “expired code”, “quota exhausted”, or “below minimum”. That is precisely why we need a **sum type**.

## 11. Discount Formula: Types and Rounding Are Part of the Requirement

With integer cents and basis points:

\[
rawDiscount=
\left\lfloor
\frac{subtotalCents\times basisPoints}{10\,000}
\right\rfloor.
\]

Then:

\[
discountCents=\min(rawDiscount,\ maximumDiscountCents).
\]

In this example, we **round down to whole cents** after multiplying by the rate, then apply the cap. That is one specific policy. If the system requires *half-up*, *banker's rounding*, multiple line items, or per-item discount allocation, both the algorithm and data model must change.

### 11.1. Do Not Multiply `long` Directly When Overflow Is Possible

```java
// Counterexample for very large domain values:
long raw = subtotalCents * basisPoints / 10_000L;
```

`subtotalCents` may fit in `long`, yet multiplying by `basisPoints` (up to 10,000) overflows before division. The result can silently be wrong without throwing an exception.

### 11.2. A Safe Calculation for This Lesson's Domain

```java
java.math.BigInteger raw =
        java.math.BigInteger.valueOf(subtotalCents)
                .multiply(java.math.BigInteger.valueOf(
                        basisPoints))
                .divide(java.math.BigInteger.valueOf(10_000L));

long discount = raw.min(
        java.math.BigInteger.valueOf(capCents))
        .longValueExact();
```

With `subtotalCents >= 0`, `basisPoints ∈ [0,10_000]`, and `capCents >= 0`, `rawDiscount <= subtotalCents`, so the final result fits in `long`. `BigInteger` here **prevents intermediate product overflow**; this does not claim it is the fastest approach in every environment.

### 11.3. Why Is `BigDecimal` Not Mandatory in This Example?

Because we **chose** integer cents and basis points, `BigInteger` arithmetic followed by integer division enforces a specific rounding rule cleanly. In domains with multiple currencies, fractional unit prices, layered taxes, or complex rounding rules, `BigDecimal` and a `Money(currency, amount)` type may be more appropriate.

**Never substitute the convenience of an example for finalizing real currency rules.**

## 12. Complete Java 8 Program: From Snapshots to Decision

The following illustrates **the evaluation core once all facts are gathered**. It intentionally contains no repositories, gateways, or real clock, because the task is designing **value objects and pure function signatures**.

Save the code as **`CouponDesignDemo.java`**, compilable with Java 8:

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.Objects;

public final class CouponDesignDemo {
    private CouponDesignDemo() {}

    static String requiredCode(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }

    static final class OrderDraft {
        final String orderId;
        final String customerId;
        final String couponCode;
        final long subtotalCents;

        OrderDraft(
                String orderId, String customerId,
                String couponCode, long subtotalCents
        ) {
            this.orderId = requiredCode(orderId, "orderId");
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (subtotalCents < 0L) {
                throw new IllegalArgumentException(
                        "subtotalCents must be nonnegative");
            }
            this.subtotalCents = subtotalCents;
        }
    }

    static final class CustomerSnapshot {
        final String customerId;
        final boolean active;

        CustomerSnapshot(String customerId, boolean active) {
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.active = active;
        }
    }

    static final class CouponPolicy {
        final String code;
        final long version;
        final boolean enabled;
        final long minimumSubtotalCents;
        final int discountBasisPoints;
        final long maximumDiscountCents;
        final Instant expiresAt;

        CouponPolicy(
                String code,
                long version,
                boolean enabled,
                long minimumSubtotalCents,
                int discountBasisPoints,
                long maximumDiscountCents,
                Instant expiresAt
        ) {
            this.code = requiredCode(code, "couponCode");
            if (version <= 0L
                    || minimumSubtotalCents < 0L
                    || discountBasisPoints < 0
                    || discountBasisPoints > 10_000
                    || maximumDiscountCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid coupon policy");
            }
            this.version = version;
            this.enabled = enabled;
            this.minimumSubtotalCents = minimumSubtotalCents;
            this.discountBasisPoints = discountBasisPoints;
            this.maximumDiscountCents = maximumDiscountCents;
            this.expiresAt = Objects.requireNonNull(
                    expiresAt, "expiresAt");
        }
    }

    static final class UsageSnapshot {
        final String customerId;
        final String couponCode;
        final int usedCount;
        final int allowedCount;

        UsageSnapshot(
                String customerId, String couponCode,
                int usedCount, int allowedCount
        ) {
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (usedCount < 0 || allowedCount <= 0) {
                throw new IllegalArgumentException(
                        "Invalid usage counters");
            }
            this.usedCount = usedCount;
            this.allowedCount = allowedCount;
        }
    }

    enum RejectReason {
        CUSTOMER_INACTIVE,
        COUPON_DISABLED,
        COUPON_EXPIRED,
        BELOW_MINIMUM,
        USAGE_LIMIT_REACHED
    }

    // Java 8: simulate sum type via interface and two classes.
    interface QuoteDecision {}

    static final class Quote {
        final String orderId;
        final String customerId;
        final String couponCode;
        final long policyVersion;
        final long subtotalCents;
        final long discountCents;
        final long payableCents;

        Quote(
                String orderId,
                String customerId,
                String couponCode,
                long policyVersion,
                long subtotalCents,
                long discountCents
        ) {
            this.orderId = requiredCode(orderId, "orderId");
            this.customerId = requiredCode(
                    customerId, "customerId");
            this.couponCode = requiredCode(
                    couponCode, "couponCode");
            if (policyVersion <= 0L
                    || subtotalCents < 0L
                    || discountCents < 0L
                    || discountCents > subtotalCents) {
                throw new IllegalArgumentException("Invalid quote");
            }
            this.policyVersion = policyVersion;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.payableCents = Math.subtractExact(
                    subtotalCents, discountCents);
        }
    }

    static final class Approved implements QuoteDecision {
        final Quote quote;

        Approved(Quote quote) {
            this.quote = Objects.requireNonNull(
                    quote, "quote");
        }
    }

    static final class Rejected implements QuoteDecision {
        final RejectReason reason;

        Rejected(RejectReason reason) {
            this.reason = Objects.requireNonNull(
                    reason, "reason");
        }
    }

    // Pure function: use BigInteger to avoid intermediate product overflow.
    static long calculateDiscountCents(
            long subtotalCents,
            int basisPoints,
            long capCents
    ) {
        if (subtotalCents < 0L || basisPoints < 0
                || basisPoints > 10_000 || capCents < 0L) {
            throw new IllegalArgumentException(
                    "Invalid discount parameters");
        }

        BigInteger raw = BigInteger.valueOf(subtotalCents)
                .multiply(BigInteger.valueOf(basisPoints))
                .divide(BigInteger.valueOf(10_000L));

        return raw.min(BigInteger.valueOf(capCents))
                .longValueExact();
    }

    // Pure core: does not read clock, database, or random.
    static QuoteDecision decideQuote(
            OrderDraft order,
            CustomerSnapshot customer,
            CouponPolicy coupon,
            UsageSnapshot usage,
            Instant now
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(customer, "customer");
        Objects.requireNonNull(coupon, "coupon");
        Objects.requireNonNull(usage, "usage");
        Objects.requireNonNull(now, "now");

        // Detect mismatched snapshot pairing:
        // this is a data/integration error, NOT a promo rejection.
        if (!order.customerId.equals(customer.customerId)
                || !order.customerId.equals(usage.customerId)
                || !order.couponCode.equals(coupon.code)
                || !order.couponCode.equals(usage.couponCode)) {
            throw new IllegalArgumentException(
                    "Mismatched snapshot identity");
        }

        // Rejection precedence defined in specification.
        if (!customer.active) {
            return new Rejected(
                    RejectReason.CUSTOMER_INACTIVE);
        }
        if (!coupon.enabled) {
            return new Rejected(
                    RejectReason.COUPON_DISABLED);
        }
        if (now.isAfter(coupon.expiresAt)) {
            return new Rejected(
                    RejectReason.COUPON_EXPIRED);
        }
        if (order.subtotalCents
                < coupon.minimumSubtotalCents) {
            return new Rejected(
                    RejectReason.BELOW_MINIMUM);
        }
        if (usage.usedCount >= usage.allowedCount) {
            return new Rejected(
                    RejectReason.USAGE_LIMIT_REACHED);
        }

        long discount = calculateDiscountCents(
                order.subtotalCents,
                coupon.discountBasisPoints,
                coupon.maximumDiscountCents);

        return new Approved(new Quote(
                order.orderId,
                order.customerId,
                order.couponCode,
                coupon.version,
                order.subtotalCents,
                discount
        ));
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static Quote expectApproved(
            QuoteDecision decision, String label
    ) {
        check(decision instanceof Approved,
                label + ": expected Approved");
        return ((Approved) decision).quote;
    }

    static void expectRejected(
            QuoteDecision decision,
            RejectReason expected,
            String label
    ) {
        check(decision instanceof Rejected,
                label + ": expected Rejected");
        check(((Rejected) decision).reason == expected,
                label + ": wrong rejection reason");
    }

    public static void main(String[] args) {
        Instant now = Instant.parse(
                "2026-12-01T09:00:00Z");
        Instant end = Instant.parse(
                "2026-12-31T23:59:59Z");

        OrderDraft order = new OrderDraft(
                "O-77", "C-01", "SALE25", 29_999L);
        CustomerSnapshot active = new CustomerSnapshot(
                "C-01", true);
        CouponPolicy coupon = new CouponPolicy(
                "SALE25", 3L, true,
                20_000L, 1_250, 3_000L, end);
        UsageSnapshot usage = new UsageSnapshot(
                "C-01", "SALE25", 1, 2);

        Quote quote = expectApproved(decideQuote(
                order, active, coupon, usage, now),
                "Happy path");

        // floor(29999 * 1250 / 10000) = 3749,
        // capped at 3000 so payable = 26999.
        check(quote.discountCents == 3_000L,
                "Capped discount");
        check(quote.payableCents == 26_999L,
                "Payable cents");
        check(quote.policyVersion == 3L,
                "Policy version must be recorded");
        check(quote.orderId.equals("O-77"),
                "Order identity");

        // Exactly at expiresAt is still eligible.
        expectApproved(decideQuote(
                order, active, coupon, usage, end),
                "Exactly at expiry");
        expectRejected(decideQuote(
                order, active, coupon, usage,
                end.plusNanos(1)),
                RejectReason.COUPON_EXPIRED,
                "After expiry");

        expectRejected(decideQuote(
                order, new CustomerSnapshot("C-01", false),
                coupon, usage, now),
                RejectReason.CUSTOMER_INACTIVE,
                "Inactive");

        expectRejected(decideQuote(
                order, active,
                new CouponPolicy("SALE25", 4L, false,
                        20_000L, 1_250, 3_000L, end),
                usage, now),
                RejectReason.COUPON_DISABLED,
                "Disabled");

        expectRejected(decideQuote(
                new OrderDraft("O-78", "C-01",
                        "SALE25", 19_999L),
                active, coupon, usage, now),
                RejectReason.BELOW_MINIMUM,
                "Below minimum");

        expectRejected(decideQuote(
                order, active, coupon,
                new UsageSnapshot("C-01", "SALE25", 2, 2),
                now),
                RejectReason.USAGE_LIMIT_REACHED,
                "Exhausted quota");

        // When multiple conditions fail, defined rejection order
        // prioritizes CUSTOMER_INACTIVE.
        expectRejected(decideQuote(
                order, new CustomerSnapshot("C-01", false),
                coupon, usage, end.plusNanos(1)),
                RejectReason.CUSTOMER_INACTIVE,
                "Rejection precedence");

        // Mismatched snapshot IDs must fail at precondition level,
        // not turn into "quota exhausted".
        boolean identityError = false;
        try {
            decideQuote(order, active, coupon,
                    new UsageSnapshot(
                            "C-99", "SALE25", 0, 2),
                    now);
        } catch (IllegalArgumentException expected) {
            identityError = true;
        }
        check(identityError, "Mismatched IDs must fail");

        // Verify intermediate product overflow avoidance.
        check(calculateDiscountCents(
                        Long.MAX_VALUE, 10_000,
                        Long.MAX_VALUE)
                        == Long.MAX_VALUE,
                "Large exact discount");
        check(calculateDiscountCents(
                        10_001L, 1_250,
                        Long.MAX_VALUE)
                        == 1_250L,
                "Floor to whole cents");

        // Same input values yield identical quote data,
        // without requiring same object reference.
        Quote repeated = expectApproved(decideQuote(
                order, active, coupon, usage, now),
                "Repeat");
        check(repeated.discountCents == quote.discountCents
                && repeated.payableCents == quote.payableCents
                && repeated.policyVersion == quote.policyVersion,
                "Pure computation should repeat");

        System.out.println(
                "PASS: quote decision; discount="
                        + quote.discountCents
                        + ", due=" + quote.payableCents);
    }
}
```

### 12.1. Running the Example

```bash
javac -encoding UTF-8 CouponDesignDemo.java
java CouponDesignDemo
```

Output when all checks in `main` succeed:

```text
PASS: quote decision; discount=3000, due=26999
```

The program requires no network, database, real clock, or testing library. It performs only **calculations on passed-in snapshots**, then prints one line from `main` (outside the pure core).

### 12.2. Assumptions That Actually Guarantee Stable Results

- Input objects have **`final` fields** and contain only values with immutable contracts.
- `now` is passed as an `Instant` rather than reading the clock inside `decideQuote`.
- Discount rate, threshold, and cap are validated when creating `CouponPolicy`.
- `decideQuote` does not mutate external state, use randomness, or perform I/O.
- `Quote` is newly created for each evaluation; there is no shared mutable cache.
- ID relationships among order, customer, and quota are explicitly verified.

**Note:** Two calls may return **two distinct `Quote` instances by reference identity** that are equal across business fields. Purity does not mean caching the same object reference.

### 12.3. Is This Design Absolutely “Impossible to Represent Invalid States”?

No. In Java 8, `QuoteDecision` is an interface and classes still have limitations regarding type-system closedness. `Quote`'s constructor validates primary invariants, but the program does not prove the validity of **every snapshot from the database** or the transaction recording usage. The accurate assessment is “**eliminates many invalid states and makes the contract testable**”, not “bugs are impossible”.

### 12.4. Why Does the Mismatched ID Check Throw an Exception?

Because in the example, the caller declares that `customer`/`usage` are **snapshots belonging to the order and promo code being evaluated**. If a data loader supplies another customer's quota, that is a **data-pairing bug / precondition violation**, not the customer running out of uses.

An API facing untrusted requests directly may choose a **`Result` with a validation error** instead of throwing an exception, while preserving the distinction between **bad input** and **valid rejection**.

### 12.5. Rejection Order Is a Visible Design Decision

`decideQuote` checks `CUSTOMER_INACTIVE` before `COUPON_EXPIRED`. This makes the **returned reason predictable** when multiple conditions fail simultaneously. If product changes priority order or requires returning all reasons, the result type, logic, and corresponding tests must all be updated.

### 12.6. Recording `version` Does Not Mean the Transaction Is Saved

`Quote.policyVersion` records which policy was used **during the calculation**. It does not guarantee that when actually applying the code to the order, the quota and policy are still valid. That belongs to the boundary execution step analyzed next.

## 13. From Pure Decision to Safe Action

After `decideQuote` returns `Approved(Quote)`, the real system must decide what to do next. A dangerous flow:

```text
Request A: read used=1, allowed=2
Request B: read used=1, allowed=2
Request A: decide -> Approved
Request B: decide -> Approved
Request A: write used=2
Request B: write used=2 / or increment to 3
```

Depending on how updates are written, the result is a **lost update** or an **exceeded quota**. Both pure function calls were right for the `used=1` snapshot, yet the **coupon redemption action** was unsafe.

### 13.1. Distinguish “Proposal” from “Commitment”

```text
decideQuote(facts) -> Approved(Quote)
                         |
                         v
              tryCommitQuote(Quote,...)
                         |
             +-----------+-----------+
             |                       |
        Committed(...)         Conflict / Rejected
```

`Approved` in the pure core is a **decision against a snapshot**, not immutable proof that writing succeeded.

### 13.2. Write Operation Signatures Must Express Contention States

At the design level:

```java
interface CouponRedemptionPort {
    CommitResult tryCommit(
            Quote quote, long expectedUsageVersion,
            String idempotencyKey);
}
```

This is a **model signature**; `CommitResult` and version tokens must be defined by the application according to the actual infrastructure protocol. It reminds callers that the write step **can conflict** and must handle outcomes accordingly.

In a database, you can use transactions, conditional updates/unique constraints, row locking, or suitable techniques. **Crucially:** checking version/usage and updating must execute **atomically in storage**; using an `if` in Java followed by a separate `UPDATE` does not resolve the race.

### 13.3. Idempotency and Retries

If a customer clicks confirm twice or a client retries after a timeout, the system must know whether two requests represent **the same logical operation**. A stable `idempotencyKey` helps identify the request, but **a stable key alone does not prevent duplicate writes**; the adapter/storage must enforce idempotency.

When a timeout occurs, the receiver **may already have committed** even though the caller received no response. Therefore, never interpret every I/O failure as “nothing was written”.

### 13.4. Policy Version at Commit Time

If the policy changed from version 3 to 4 after creating the `Quote`, you must decide:

- **Honor the quoted price** within a contracted grace period?
- **Reject and require recalculation** when the version changes?
- **Accept the old snapshot** because the customer already reserved eligibility?

This is a product and consistency requirement; there is no automatic answer for every system.

### 13.5. What Does a Pure Core Give Us?

It makes the calculation part easy to:

- Repeat with fixed inputs.
- Test all arithmetic boundaries.
- Identify which policy was used.
- Separate business rejection reasons from storage errors.
- Reason about possible outcomes **before side effects occur**.

It **does not** replace authorization, transactions, locks, version checks, or error-handling protocols.

## 14. Pure Functions Do Not Have to Use Streams

The `decideQuote` pattern in section 12 consists mostly of `if` statements returning values. It is still a **pure function** because it uses no external mutable state and produces no observable side effects.

```java
static boolean notExpired(
        Instant now, Instant expiresAt
) {
    return !now.isAfter(expiresAt);
}
```

This is a pure function even without lambdas. Conversely:

```java
orders.stream()
        .map(order -> externalApi.fetchCurrentPolicy(order))
        .collect(java.util.stream.Collectors.toList());
```

Here `externalApi` is a hypothetical external dependency; this pipeline still performs I/O and its results depend on the environment. **Functional syntax does not create purity.**

### 14.1. Can Predicates Be Composed?

With an immutable `QuoteFacts`, one might write:

```java
java.util.function.Predicate<QuoteFacts> active =
        facts -> facts.customer().active();

java.util.function.Predicate<QuoteFacts> withinTime =
        facts -> !facts.now().isAfter(
                facts.coupon().expiresAt());

java.util.function.Predicate<QuoteFacts> eligible =
        active.and(withinTime);
```

`QuoteFacts` here is a **suggested type** not included in the standalone program, with logical accessors. Composition fits well when you need **a single boolean**. However, `Predicate.and` only yields `true/false`; it **cannot explain the rejection reason**. When specific reasons are required, an explicit `if` chain or a validation type carrying reasons is more suitable.

### 14.2. Do Not Abuse `Optional` to Hide Conditions

Writing a dozen `map`/`flatMap` calls on `Optional` may look “functional” while obscuring rejection precedence and infrastructure errors. Choose `Optional` when **value absence is the domain meaning**, `Decision` when there are **distinct business outcome branches**, and short conditional functions/branches when they express rules more clearly.

## 15. Evaluating Design via Boundary Tests

For the promo code problem, derive tests from **comparison operators and invariants**:

| Case | Expected |
|---|---|
| `subtotal = minimum` | Can be approved if other conditions hold |
| `subtotal = minimum − 1` | `BELOW_MINIMUM` |
| `now = expiresAt − 1ns` | Not expired |
| `now = expiresAt` | Still not expired per specification |
| `now = expiresAt + 1ns` | `COUPON_EXPIRED` |
| `used = allowed − 1` | Remaining quota |
| `used = allowed` | `USAGE_LIMIT_REACHED` |
| `basisPoints = 0` | Discount 0 can still be Approved |
| `basisPoints = 10_000` | Raw discount equals subtotal |
| `cap = 0` | Discount 0 even with positive rate |
| `subtotal=Long.MAX_VALUE` and `bps=10_000` | No intermediate product overflow |
| Another customer's quota | Snapshot pairing error, not a business rejection |
| Inactive customer and expired code | Returns reason per published **precedence order** |
| Repeated call with same snapshot values | Same Quote/RejectReason data |

### 15.1. Test Tables Can Reveal Missing Types

If tests repeatedly need to pass `null` for “not applicable” states, the design may be missing a `NotRequested`, `Unavailable`, or properly scoped `Optional` branch. However, do not invent extra branches just to “complete an ADT”; ask whether **the domain actually distinguishes that state**.

### 15.2. Do Not Duplicate the Same Bug in Tests

If you compute the expected value using `calculateDiscountCents` itself and compare it against `decideQuote` (which also calls it), both can be wrong together. You need at least a few tests with **independently hand-calculated expected values**, such as:

\[
\left\lfloor 29\,999\times 1250/10\,000\right\rfloor
=3749,
\quad
\min(3749,3000)=3000.
\]

### 15.3. Distinguish Purity from Reference Identity Preservation

Two evaluations can return two distinct `Quote` instances with identical `orderId`, `policyVersion`, `discountCents`, and `payableCents`. Tests should compare **values**. For objects used as keys/caches, you can add `equals`/`hashCode` per contract and choose appropriate identity/version fields.

### 15.4. Testing Errors Is Testing Design

The case where `usage.customerId` differs from `order.customerId` is classified as a **precondition violation** in the example. If a test only asserts “some error occurs”, it might miss the system silently returning `USAGE_LIMIT_REACHED` to mask a data-pairing bug. Test **the exact error behavior and payload**.

## 16. Designing APIs to Make Invalid Use Harder

When evaluating a design, do not just ask “does the function return the right number?”, also ask **“can callers misuse this API easily?”**

### 16.1. Invalid States Caused by Multiple Booleans

```java
class CouponState {
    boolean requested;
    boolean approved;
    boolean committed;
    boolean rejected;
}
```

This shape allows `approved=true` and `rejected=true` simultaneously, or `committed=true` while `requested=false`. When real states are mutually exclusive, use a **branching model**:

```text
CouponFlow =
    NotRequested
  | Requested(OrderDraft)
  | Approved(Quote)
  | Rejected(RejectReason)
  | Committed(Receipt)
```

Each branch carries data appropriate for **its stage**. You do not need one giant object with a dozen nullable fields.

### 16.2. An Enum Alone Does Not Guarantee Valid Transitions

A state variable with an `enum` can still be updated along an invalid transition if logic omits checks. To strengthen guarantees, use **distinct types per stage** or **checked transition functions**:

```text
price:   Requested × PricingSnapshot -> Approved | Rejected
commit:  Approved × CommitContext    -> Committed | Conflict
```

This is *type-state* modeling at a conceptual level. `commit` is not pure if it writes data; the `Committed/Conflict` result type **declares that the side effect can succeed or fail**.

### 16.3. Lock Down Mutation of Value Objects

In Java 8, `private final` fields, validating constructors, and omitting setters are straightforward. If containing mutable collections, perform defensive copies upon construction and return. If a caller can mutate `List<OrderLine>` after a Quote is built, “immutable input” is merely a promise on paper.

### 16.4. Do Not Stuff the Entire World State into One Type

A `WorldState` object containing every account, quota, policy, clock, and HTTP client undermines type-driven design: signatures have few parameters, yet dependencies become opaque. Group only facts that share **a cohesive meaning and consistent lifecycle**.

## 17. Comparing Java 8 with Modern Algebraic Data Type Expressions

Java 17 supports **`record`** and **`sealed`**, allowing some data models to be expressed more concisely:

```java
// Illustrative Java 17+ example, not part of
// the Java 8 CouponDesignDemo program.

sealed interface Decision permits Approved, Rejected {}

record Approved(Quote quote) implements Decision {
    Approved {
        java.util.Objects.requireNonNull(quote, "quote");
    }
}

record Rejected(RejectReason reason) implements Decision {
    Rejected {
        java.util.Objects.requireNonNull(reason, "reason");
    }
}
```

`Quote` and `RejectReason` are domain types defined per application; the snippet above only illustrates **result branch shapes**. With `sealed`, the compiler restricts which direct subclasses may be declared. With `record`, Java automatically provides accessors, equality, and standard value methods.

### 17.1. `record` Does Not Provide Deep Immutability

```java
record Batch(java.util.List<String> values) {}
```

`values` can still be a mutable `ArrayList` modified externally; `record` only holds a **final reference** for the component. If a snapshot is needed, the constructor must copy/protect it according to contract.

### 17.2. `sealed` Does Not Replace Validation

A sealed hierarchy forbids unauthorized subclasses at the language level, yet `Approved(null)` can still be created if the constructor does not validate. Thus **restricting the set of branches** and **validating data inside each branch** are two distinct layers of defense.

### 17.3. When Should You Avoid Adding a New Type?

If a value is only used inside a short function and cannot be confused at an API boundary, a clearly named local variable `long subtotalCents` may suffice. Many single-field wrappers can add boilerplate, conversion/serialization overhead, and reading friction. A new type should answer a concrete question: **what bug does it prevent, what invariant does it declare, or what state does it clarify?**

## 18. Changing Requirements: Can the Design Withstand Them?

One way to evaluate a design is to try **adding a new requirement** and observe how far changes ripple.

### 18.1. “Promo codes can expire according to a local time zone”

Previously we used `expiresAt: Instant`, meaning an **absolute point in time**. If the new requirement is “expires at end of day Dec 31 in the campaign's time zone”, we may need:

```text
expiresOn: LocalDate
campaignZone: ZoneId
```

and a check function:

```java
static boolean validOnDate(
        java.time.Instant now,
        java.time.LocalDate expiresOn,
        java.time.ZoneId campaignZone
) {
    return !now.atZone(campaignZone)
            .toLocalDate()
            .isAfter(expiresOn);
}
```

This code is **not trivially equivalent** to the old `Instant` check; it uses a different calendar contract. A design with explicit `Instant`/`LocalDate` types from the start helps surface when **time semantics change**.

### 18.2. “Allow customer-specific maximum discount caps”

Now `maximumDiscountCents` is no longer solely a policy property. You can add `CustomerOfferTerms` to the input, or build an `EffectiveCouponTerms` in the shell from the policy and customer terms.

What matters is that the **effective rule set** becomes an explicit input to the core, rather than a mapper secretly calling a “get current cap” service invisible in the signature.

### 18.3. “Display all ineligibility reasons”

`Rejected(RejectReason)` is no longer sufficient. We can change to `Rejected(NonEmptyList<RejectReason>)` and accumulate violations.

When doing so, you must define:

- Ordering of reasons in the list.
- Whether duplicates should be removed.
- Whether any condition cannot be checked when prerequisite facts are missing.
- Whether any violation must be **redacted** based on user permissions.
- How `NonEmptyList` is constructed/validated in the language used.

This is where **validation/applicative** thinking helps aggregate independent errors, rather than blindly calling `flatMap` and expecting every error to appear: most `Either`/`Result.flatMap` implementations have **fail-fast** semantics.

### 18.4. “Discounts come in multiple types: percentage or fixed amount”

A hasty design:

```java
class CouponPolicy {
    boolean percentage;
    int basisPoints;
    long fixedAmountCents;
}
```

allows combinations like `percentage=true` while `fixedAmountCents` is also populated, or both fields empty/invalid.

A clearer model:

```text
DiscountRule =
    Percentage(basisPoints, cap)
  | FixedAmount(amountCents)
```

Each branch holds **only the data it needs**. `calculateDiscount(subtotal, rule)` handles each branch type and preserves the rule that discount does not exceed subtotal. This is a classic benefit of **sum types** as requirements evolve.

### 18.5. “Multiple promo codes can stack”

If codes are applied sequentially with caps computed on remaining amounts, the operation may **not be commutative**:

```text
apply(A, apply(B, subtotal))
may differ from
apply(B, apply(A, subtotal))
```

You must specify **application order, per-step rounding rules, and eligibility criteria**. Do not assume every calculation can move to `parallelStream().reduce(...)` if the combiner is non-associative or incompatible.

## 19. Evaluating Design Choices Through Concrete Trade-Offs

| Choice | When appropriate | Trade-off to watch |
|---|---|---|
| Primitive `long` named `subtotalCents` | Small functions, low confusion risk | Compiler does not distinguish monetary roles |
| `Money`/`Cents` value object | Money APIs appear in many places | Wrappers, conversions, serialization |
| Multi-field `OrderDraft`/`QuoteFacts` | Facts belong to the same business step | Needs invariant validation; avoid “god object” |
| `Approved`/`Rejected` sum type | Decision has clear mutually exclusive branches | More verbose in Java 8; requires typed outcomes |
| `Optional<T>` | Missing data is normal | Cannot carry multiple reasons or infrastructure errors |
| `Result<T,E>` | Operations with typed errors | Not standard in Java 8; must pick/define semantics |
| Exceptions for invalid input | Precondition violations needing fail-fast | Should not replace normal business branches |
| `Clock` at shell, `Instant` in core | Deterministic time testing | Shell must choose an appropriate snapshot instant |
| Versioned config snapshot | Easy to test, reproduce, audit | Can go stale; commit needs a policy |
| Validate in constructor | Reduces invalid states inside core | Bad input parsing still needs clear error paths |
| Pure functions + imperative shell | Easy-to-test logic, explicit I/O | More data steps/ports; still needs integration tests |
| Transactions / atomic commits | Protects quotas and concurrent updates | Depends on infrastructure and synchronization cost |

### 19.1. Correctness Matters More Than Being “Functional”

A readable `if` returning `Rejected` is better than a cryptic `flatMap` chain that loses rejection reasons. A function with unescaped local mutation can be easier to maintain than excessive intermediate allocations.

### 19.2. Performance Cannot Be Measured by Line Count

`BigInteger` prevents overflow in the example, though it has cost compared to primitive arithmetic. You can consider safer primitive integer algorithms if profiling reveals a bottleneck, but never drop rounding or overflow detection policies without evidence.

### 19.3. Key Critique Questions

In a design review, ask:

- If data **does not exist**, what error is returned?
- If data **changes between read and commit**, who enforces consistency?
- If **two threads** process the same customer simultaneously, are version and quota consistent?
- At the **exact boundary** of time, price, or quota, what is the outcome?
- If **two reasons** fail together, does the interface return one or all?
- With **very large values**, do rounding and overflow behave accurately?
- If the caller **passes mismatched IDs**, does the API detect it or compute wrong results?
- If a **new discount type** is added, will nullable fields or boolean flags proliferate?

These questions uncover design risks far better than debating whether code uses method references.

## 20. Evaluation Checklist from Requirement to Signature

Use this checklist for a newly proposed API:

1. **Verbal specification exists:** goal, facts, success outcomes, and failures are written down clearly.
2. **Boundaries are exact:** every `<`, `<=`, `>`, `>=` has boundary examples.
3. **Units are explicit:** cents, basis points, counts, versions, `Instant`, and durations are never mixed.
4. **Value objects validate:** negative/null/blank values cannot enter the core against contract.
5. **Relational invariants:** IDs across order/customer/coupon/usage are verified or constrained by the fact loader.
6. **Result branches are distinct:** approval, rejection, not-found, validation error, and infrastructure error are separated.
7. **Complete inputs:** the core does not secretly read clock, random, config, or repositories.
8. **Side effects stay at boundaries:** loading data, committing quotas, logging, queuing, and HTTP have separate contracts.
9. **Arithmetic rules:** multiplication, division, rounding, cap, and overflow are defined.
10. **Null does not act as a catch-all status code:** use explicit types/branches.
11. **Contradictory states are hard to build:** avoid independent booleans/nullable fields when branches are mutually exclusive.
12. **Snapshot/consistency:** identify which version facts belong to and the unit of consistency.
13. **Decision differs from commit:** never treat an eligible quote as a committed write.
14. **Concurrency handling:** conditional update, transaction, idempotency, and retry per contract.
15. **Automated tests:** happy path, every rejection, invalid input, boundaries, overflow, repeatability on identical inputs.
16. **Tests outside the core:** adapters/transactions/HTTP have appropriate integration or contract tests.
17. **Evolvable:** adding a discount type or policy does not make invalid states hard to spot.
18. **Readable:** types and signatures help newcomers understand the logic, not just save keystrokes for the author.

### 20.1. Review Summary Template

```text
Business decision:
    Apply a promo code to an order quote.

Pure inputs:
    OrderDraft, CustomerSnapshot, CouponPolicy,
    UsageSnapshot, Instant now.

Pure output:
    Approved(Quote) | Rejected(RejectReason).

Business invariants:
    active, enabled, now <= expiresAt,
    subtotal >= minimum, used < allowed.

Numeric policy:
    floor(subtotal * basisPoints / 10000), then min(cap).

Effect boundary:
    load snapshots; validate versions; commit/redeem atomically.

Unresolved external contracts:
    Not-found/timeout, concurrent quota update,
    idempotency, quote validity when policy changes.
```

This helps design discussions avoid overlooking **external dependencies** or confusing calculation rules with data writes.

## 21. Practice Exercise: Evaluating and Improving a Weak Signature

Given a hypothetical method:

```java
boolean apply(
        String orderId, String customerId,
        String couponCode, long amount
);
```

Before seeing any implementation, **do not immediately write a Stream or build interfaces**. Carry out four stages:

### Stage A — List the Missing Questions

What does `boolean` mean? “Eligible”, “discounted”, “committed”, or “email sent”? If false, how does the caller know why? Is `amount` in cents or major currency units? Where do time and quota come from? What happens if storage times out?

**Deliverable:** a specification paragraph covering inputs, outputs, errors, and side-effect boundaries.

### Stage B — Design Data Types

Proposed:

```text
OrderDraft(orderId, customerId, couponCode, subtotalCents)
CustomerSnapshot(customerId, active)
CouponPolicy(code, version, enabled, min, bps, cap, expiresAt)
UsageSnapshot(customerId, couponCode, usedCount, allowedCount)
Quote(orderId, customerId, code, version, subtotal, discount, due)
QuoteDecision = Approved(Quote) | Rejected(Reason)
```

**Deliverable:** list which constructors need validation and which ID relationships must be enforced.

### Stage C — Design the Pure Core

```java
QuoteDecision decideQuote(
        OrderDraft order,
        CustomerSnapshot customer,
        CouponPolicy coupon,
        UsageSnapshot usage,
        Instant now
);
```

**Deliverable:** list condition check order, discount formula, and cases returning `Rejected` vs throwing an exception.

### Stage D — Design the Shell

```text
read facts
    |
    v
decideQuote(facts)
    |
    +-- Rejected -> return reason
    |
    +-- Approved -> tryCommit(quote, expectedVersion, key)
                         |
                         +-- Committed
                         +-- Conflict/Failure
```

**Deliverable:** explain how to prevent two requests from consuming the last remaining use, when to reload data, and how to avoid masking timeouts as “code does not exist”.

### Stage E — Write Case-Based Tests

Create at least:

- One happy path with a **hand-calculated** discount.
- One case at exact `minimum`.
- Three timestamps: before, equal to, and after `expiresAt`.
- One case with `used == allowed`.
- One case with `basisPoints=0` or `cap=0`.
- One case with very large subtotal testing overflow.
- One case with mismatched customer ID.
- One concurrent transaction/conditional update scenario at the integration layer.

**Passing criteria:** pure core tests require no real database or clock; concurrency tests must not claim success merely because a single run did not trigger a race.

## 22. Self-Check Exercises

**Question 1.** In the promo-code requirement, list at least four **facts** and four **rules**. Distinguish a calculation from an I/O action.

**Question 2.** Why is `boolean apply(String customerId,String couponCode,long amount)` an ambiguous signature? List at least three questions a caller cannot answer from the signature alone.

**Question 3.** Distinguish a **product type** from a **sum type** using `OrderDraft` and `QuoteDecision` as examples.

**Question 4.** Is `final List<OrderLine>` enough to guarantee that order lines cannot change once pricing begins? What conditions are missing?

**Question 5.** Why are `long subtotalCents` and `long maximumDiscountCents` at risk of being swapped when passed? Suggest two API improvements.

**Question 6.** Given `1_250 basis points`, subtotal `29_999 cents`, and cap `3_000 cents`, compute raw discount, final discount, and payable amount.

**Question 7.** Why avoid `double` for money merely because the rate is 12.5%? With integer cents, which rounding rule does the lesson use?

**Question 8.** A `CouponPolicy` has `basisPoints=-100` or `expiresAt=null`. Where should this be caught and why?

**Question 9.** Two objects are individually valid: `CustomerSnapshot("C-1")` and `UsageSnapshot("C-2","SALE",0,1)`. Can they be used together in `decideQuote` for `C-1`'s order? If not, what kind of error is that?

**Question 10.** Why is `Approved(Quote) | Rejected(Reason)` better than four independent fields `approved,quote,rejected,reason`?

**Question 11.** An active customer applies an enabled code, but has just used up their quota. Is this a **programmer bug**, a **business rejection**, or an **infrastructure failure**? What return representation fits?

**Question 12.** Are a nonexistent customer in the repository and a database timeout the same situation? Why should you not return `Optional.empty()` for both?

**Question 13.** For the rule allowing usage up to **and including `expiresAt`**, how do `!now.isAfter(expiresAt)` and `now.isBefore(expiresAt)` differ?

**Question 14.** A quote has both an inactive customer and an expired code. If the API returns a single `RejectReason`, what must the system define?

**Question 15.** If users want to see **every** invalid reason instead of only the first, how must the result type and checking strategy change?

**Question 16.** Is `QuoteDecision decideQuote(..., Instant now)` pure if all snapshots are immutable? Why should `Clock` be read outside the core?

**Question 17.** What can go wrong when computing `Long.MAX_VALUE * 10_000 / 10_000` with direct `long` arithmetic? Name one way to preserve the exact result.

**Question 18.** An implementation computes `payableCents=subtotalCents-discountCents`. State two invariants guaranteeing `payableCents >= 0` when subtotal is non-negative.

**Question 19.** A quote records `policyVersion=3`. Does that automatically guarantee the usage commit will use version 3? What mechanism is needed at commit time?

**Question 20.** Two requests concurrently read `used=1, allowed=2` and both get approved. Is the pure core wrong? Which operation must the system protect?

**Question 21.** Does a stable `idempotencyKey` automatically prevent duplicate sends or writes? If a client times out after the server commits, how should state be reasoned about?

**Question 22.** In Java 8, does `interface QuoteDecision` suffice to restrict all implementations to only `Approved` and `Rejected`? What mechanism in Java 17 restricts branches directly?

**Question 23.** Does `record Batch(List<String> values)` in Java 17 create a deep immutable list? If not, what measures are required?

**Question 24.** A promotion changes from “expires at an `Instant`” to “expires at end of day in the campaign time zone”. Which input data types must change to avoid confusing an instant with a calendar date?

**Question 25.** There are two discount types: percentage and fixed amount. Why is a `boolean isPercent` model with two mutable fields inferior to a sum type?

**Question 26.** If multiple promo codes stack sequentially, can you default to `parallelStream().reduce(...)` to apply them in parallel? Why or why not?

**Question 27.** A design uses `Map<String,Object> context` holding order, customer, clock, repository, and HTTP client. Does it reduce actual core dependencies merely because the signature takes one parameter?

**Question 28.** List four cases to test **in the pure core** and three cases to test **at the integration/adapter layer**.

**Question 29.** Someone proposes replacing every `if` in `decideQuote` with `Optional.flatMap` to make the program “more functional”. By what criteria would you evaluate this proposal?

**Question 30.** Write a function signature and result model for “confirm coupon usage” that can encounter a **version conflict**. Point out why that operation is not pure if it writes to the database.

<details>
<summary>Suggested Answers and Explanations</summary>

1. Facts: order/subtotal, customer/status, coupon/rules, quota, `now`. Rules: active, enabled, notExpired, minimum, usage limit, discount cap. `calculateDiscount` is a calculation; writing usage to the database is I/O.
2. Unknown units for `amount`, whether `apply` means “eligible” or “committed”, reason when false, where policy/time come from, and how I/O states behave. Signatures should separate `decideQuote` and `tryCommit`.
3. `OrderDraft` is a product type combining coexisting facts: ID, code, subtotal. `QuoteDecision` is a sum type because the result belongs to **one of two branches**: `Approved(Quote)` or `Rejected(Reason)`.
4. Not enough: `final` only locks the reference. The list may be mutable; `OrderLine` items may have setters; copying under concurrent writes does not guarantee an atomic snapshot. Immutable/ownership contracts and proper snapshots are needed.
5. Both parameters are `long`, so the compiler cannot catch swapping them. Use role-specific value objects for policy/request, or an API taking `CouponPolicy` with named fields.
6. `floor(29_999×1_250/10_000)=3_749` cents; capped at `3_000`; payable `29_999−3_000=26_999`.
7. `double` has representation error for many decimals and carries no currency. The lesson uses integer cents, multiplies by rate in a sufficiently wide integer type, **floors to cents**, and applies the cap.
8. Validate in the constructor/factory of `CouponPolicy` when data enters the domain; these violate invariants and should not be re-checked repeatedly by every consumer.
9. No. The quota belongs to C-2, not C-1. That is a **relational invariant / mismatched snapshot** error and should fail as an integration/precondition error rather than silently rejecting as quota exhausted.
10. A weak object can be both approved and rejected, or approved without a `Quote`. A sum type forces callers to distinguish branches, each carrying only its relevant data and reducing contradictory states.
11. `Rejected(USAGE_LIMIT_REACHED)`. This is a valid business outcome a customer can encounter; not a programmer bug or infrastructure timeout.
12. No. “Not found” can be a normal output; timeout means no reliable result was obtained. Merging both into empty misleads callers into wrong decisions.
13. When `now == expiresAt`: `!now.isAfter(expiresAt)` is true, whereas `now.isBefore(expiresAt)` is false. The lesson chooses **inclusive equality**.
14. A **reason precedence order** is needed if returning a single code. In the example, `CUSTOMER_INACTIVE` is checked before `COUPON_EXPIRED`.
15. Change `Rejected` to hold a **non-empty** list of reasons, then define accumulation, ordering, and which independent checks can run. Do not assume `flatMap` on a fail-fast `Result` collects all errors.
16. Yes, within contract, when inputs are immutable snapshots with no I/O or hidden mutable sources. `Clock` at the shell captures the instant once and passes `Instant` to the pure function.
17. `long` multiplication overflows **before division**, yielding a wrong output even when the final mathematical value fits. Use `BigInteger` or a proven overflow-safe multiply-divide algorithm.
18. `0 ≤ discountCents ≤ subtotalCents` and `payableCents=subtotalCents−discountCents`. With non-negative integers within these bounds, payable is non-negative.
19. No. The version inside `Quote` is audit/trace data; the commit step needs a transaction/conditional update or a policy accepting old snapshots enforced at storage.
20. The pure core is not wrong for the snapshots it read, yet both requests try to claim the last use. The system needs an atomic **quota check and increment** with conflict/retry handling.
21. No. Storage/gateways must enforce idempotency. A timeout can occur **after the receiver already committed**; the caller cannot conclude “nothing was written” and must use retry/reconciliation per protocol.
22. A Java 8 interface lacks `sealed`. Java 17 supports `sealed interface ... permits ...` to restrict direct subtypes.
23. No. A `record` keeps the reference final, while `List` elements or backing lists may still be mutable. Use defensive copies, immutable elements, and clear ownership boundaries; Java 17 can use `List.copyOf` per null/mutability contract.
24. Switch from `Instant expiresAt` to `LocalDate expiresOn` and `ZoneId campaignZone`, then compare local dates. Clearly define “end of day” and timezone/DST rules.
25. A boolean plus two fields allows contradictory combinations (both populated or neither valid). A sum type `Percentage(bps,cap) | FixedAmount(cents)` forces each branch to hold only valid data.
26. Not automatically. Application order and per-step rounding can change results, and combining may not be associative or commutative. You must define rules and prove reduction laws before parallelizing.
27. No. It merely **hides dependencies** behind a `Map` and loses type checking. The core should accept specific value objects/facts, keeping clock/repository/HTTP client in the shell.
28. Pure core: threshold equality/below, before/at/after expiry, quota at limit, rounding/overflow arithmetic, rejection reasons. Integration: timeout/not-found mapping, concurrent quota transactions, idempotency, and versioned commit.
29. Evaluate readability, clarity of each reason, precedence order, error handling, and evaluation count. An `if` returning `Decision` is still pure; switching to `Optional` and losing reasons is a step backward.
30. Example: `CommitResult tryCommit(Quote quote, long expectedUsageVersion, String idempotencyKey)` with `CommitResult = Committed(Receipt) | Conflict(Reason) | Failed(Error)`. Because it writes storage and observes external state, it is an I/O effect; only **computing the command/identifier** can be pure.

</details>

## 23. Key Takeaways

- **Start from requirements**, separating facts, rules, states, errors, and effects. Do not start with `stream` or a forest of interfaces.
- **Product types** represent facts needed together; **sum types** represent mutually exclusive result branches. Use each when it makes valid and invalid states clearer.
- **Immutable value objects and validation** move contract boundaries into constructors/factories, though relationships across multiple snapshots still require checking.
- **Function signatures document dependencies.** The core accepts `OrderDraft`, `CustomerSnapshot`, `CouponPolicy`, `UsageSnapshot`, and `Instant`; it does not secretly read the clock or database.
- **Valid business rejections, invalid data, and I/O errors are distinct.** `Optional.empty()` is not a catch-all for every failure.
- **A quote is not a committed transaction.** An `Approved(Quote)` computed from a snapshot does not prevent another request from consuming the quota; transactions, version checks, and idempotency are required.
- **Arithmetic and time rules are part of the contract:** cents, basis points, floor rounding, caps, `now <= expiresAt`, and edge cases must not change during refactoring.
- **Pure functions do not require lambda syntax.** A clear pure `if` chain is often better than an obscure pipeline that drops information.
- **Evaluate designs by explainability, testability, and evolvability:** when requirements add discount types or multiple rejection reasons, types should reveal exactly what must change.

When a requirement can be expressed as **data types with clear invariants** and **functions taking complete facts that return distinct result branches**, the software core becomes easier to reason about, easier to test, and safer to change. Everything else — reading live data, committing, concurrency, and network failures — still exists, but sits **at effect boundaries with explicit responsibility**.
