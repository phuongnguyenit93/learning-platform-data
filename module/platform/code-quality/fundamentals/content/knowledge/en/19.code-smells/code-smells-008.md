# Deep Coupling to Another Object's Internal Details

## 1. Lesson Objectives

In the **Code Smells** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine a common symptom in object-oriented code design: **a component must navigate through multiple intermediate objects or know too many internal details of another component just to complete its own task**.

The module's overarching goal is **understanding the properties that determine whether source code is reliable, understandable, and easy to change**. Overly deep coupling can cause a small data-model change to ripple across many places, raise business-bug risks, and force tests to construct unnecessarily large object graphs.

After this lesson, you can:

- Recognize **multi-level call/access chains** (*message chain*), **feature envy**, and knowing too much about another object's internals (*inappropriate intimacy*) as **signals to analyze**.
- Explain why dependency depth matters more than expression length on a single line.
- Distinguish data the caller **genuinely needs by contract** from internal storage or organizational structure the caller **should not know**.
- Redesign a Java 17 example from a customer–address–region–rate-card chain into a fee-calculation contract with clear responsibilities.
- Write JUnit 5 tests that preserve behavior and verify boundary cases during refactoring.
- Know when multi-level access is reasonable, and when adding forwarding methods merely masks the smell rather than fixing the root cause.

## 2. What Does "Deep Coupling" Mean?

Consider an expression like:

```java
long fee = order.customer().profile()
        .defaultAddress().region().rateCard()
        .standardFeeVnd();
```

To obtain a shipping fee, order-totaling code must know step by step that:

1. An order holds a customer.
2. A customer holds a profile.
3. A profile holds a default address.
4. An address holds a region.
5. A region holds a rate card.
6. A rate card has a standard fee field.

This is a **multi-level access chain**. If tomorrow the team replaces the default address with a delivery address chosen per order, moves region info to another service, or separates rate cards by campaign, the totaling code may break even though its job is still merely **adding item subtotal and shipping fee**.

The danger does not lie in dot count alone. The problem is that the caller is **programming against the internal structure of other objects**, rather than relying on a capability or input data with stable meaning.

### Three Smells That Frequently Appear Together

| Code Smell | Sign | Question to Ask |
| --- | --- | --- |
| **Message chain** | `a.getB().getC().getD()` or similar accessor chains | Why must the caller know that entire navigation path? |
| **Feature envy** | A method repeatedly reads another object's data to decide behavior | Is the responsibility in the wrong place, closer to the data or policy it uses? |
| **Inappropriate intimacy** | Two classes know many of each other's fields, rules, internal types, or private state | Which details should be encapsulated behind a clear contract? |

All three signs may appear together, yet **they are not completely synonymous**. A long getter chain may serve valid data mapping, while a class calling a single getter can still depend on the wrong layer if that getter returns a persistence entity that business logic should never see.

## 3. Practical Consequences: Why Is It Hard to Maintain?

### 3.1. Structural Changes Ripple Widely

If multiple services each traverse `customer.profile.address.region`, changing the customer model forces edits in many places. When the same policy is calculated in multiple spots, some get updated while others keep using the old rule.

**Number of places touched is a signal**, not absolute proof. A real business change can legitimately impact multiple contracts. Yet if merely changing how region info is stored forces totaling logic to change, revisit the boundaries.

### 3.2. Business Rules Become Scattered

For instance, controller, preview screen, and order-creation flow all read `region.rateCard.standardFeeVnd` and apply discounts themselves. When a free-shipping policy arrives, three places can compute three different results.

One place owning **the meaning of "fee applicable to this request"** is usually easier to test and change than letting every caller derive it from raw data.

### 3.3. More Implicit Assumptions and `null` Handling

Every link in the chain might be absent: customer lacks a profile, address is unconfirmed, or region is unconfigured. Scattering `if (x != null)` checks makes each caller define what missing data means on its own.

Code like:

```java
if (order.customer() == null
        || order.customer().profile() == null
        || order.customer().profile().defaultAddress() == null) {
    return 0; // Unclear whether "no address" means free shipping.
}
```

also risks **turning a data error into a valid business outcome**. You cannot assume "missing address means zero fee" unless the policy actually states that.

### 3.4. Hard, Implementation-Coupled Testing

To test simple addition, the team might have to build `Customer`, `Profile`, `Address`, `Region`, and `RateCard` just to feed in one fee number. Tests start depending on constructors and structures that change during refactoring even when user-facing behavior stays unchanged.

If a test only needs to verify "the service adds the fee supplied by policy", a fee-calculation contract replaces constructing the entire internal object graph.

### 3.5. Blurred Data Ownership Boundaries

The risk grows when getters return mutable objects:

```java
order.customer().profile().getSettings().put("shippingFee", "0");
```

Now an external component can **mutate the state** of a customer profile without invariant checks. This is not merely a coupling smell; it also touches **state encapsulation and data ownership**.

## 4. Supporting Principles: Law of Demeter and "Tell, Don't Ask"

**Law of Demeter** is generally interpreted in spirit as: a method should primarily interact with objects it **directly knows or is responsible for working with**, limiting traversal down chains of objects to reach internals of distant ones.

This interpretation is a **design heuristic**, not a syntactic law: Java does not forbid multiple dots, and not every access chain is harmful.

**"Tell, don't ask"** reminds us that instead of frequently pulling state out of another object and deciding how to handle it yourself, consider sending a behavior request to **the responsible object or service**.

Example difference:

```java
// Caller digs out internal state and decides itself.
if (wallet.getAccount().getBalanceVnd() >= amountVnd) {
    wallet.getAccount().setBalanceVnd(
            wallet.getAccount().getBalanceVnd() - amountVnd);
}

// Right direction: place the mutation at a responsible boundary.
wallet.debit(amountVnd);
```

The second snippet is **only an API sketch**, not a full definition of `Wallet`. A proper `debit` must also protect non-negative balances, handle concurrency, and persist state when needed. Moving subtraction into a method does not solve everything by itself.

**Where behavior belongs depends on responsibility:** mutating a balance may belong to a wallet aggregate; campaign-dependent pricing policies may belong to a separate **domain service/strategy**, not necessarily inside the customer object just because customer data is read.

## 5. Java 17 Example: Computing Shipping Fees with a Deep Chain

Suppose a checkout-quoting application has simple requirements:

- Item subtotal is a non-negative integer in VND.
- The order has a **delivery address selected for this checkout**.
- Standard regional fees: `AREA-A` is **20,000 VND**, `AREA-B` is **40,000 VND**.
- Do not default to 0 when region is missing; unsupported regions must throw an error.
- Total payable equals subtotal plus shipping fee; `long` addition overflow must be detected.

We use illustrative area codes, **not official geographic codes**. The example omits VAT, vouchers, free shipping, reservations, and database persistence.

### 5.1. Version with the Code Smell

The following types exist solely to illustrate a deep structure:

```java
// Hypothetical model before improvement (Java 17).
record RateCard(long standardFeeVnd) {}
record Region(String code, RateCard rateCard) {}
record DeliveryAddress(Region region) {}
record CustomerProfile(DeliveryAddress defaultAddress) {}
record Customer(CustomerProfile profile) {}
record OrderDraft(long subtotalVnd, Customer customer) {}

final class CheckoutServiceBefore {
    long totalVnd(OrderDraft draft) {
        long feeVnd = draft.customer().profile()
                .defaultAddress().region()
                .rateCard().standardFeeVnd();
        return Math.addExact(draft.subtotalVnd(), feeVnd);
    }
}
```

**Pain points:**

1. Checkout service knows **six levels of data organization** just to get one fee.
2. It uses the customer's **default address** instead of the address selected specifically for this order, potentially causing a business bug even when addition works.
3. Embedding `RateCard` inside `Region` assumes geographic regions always own fee policies. If fees depend on carrier, delivery speed, or campaign, callers are impacted too.
4. Illustrative `record`s lack input validation; `null` and negative fees can enter and fail late or produce wrong results.
5. Multiple callers fetching `rateCard.standardFeeVnd` themselves can duplicate policy and widen change impact.

**Do not just count dots and conclude the design is wrong.** The crucial arguments here are **checkout responsibility**, **source of fee policy**, and **the address model used when finalizing an order**.

## 6. Redesign: Meaningful Inputs and a Fee-Calculation Contract

One refactoring separates three responsibilities:

1. **`CheckoutRequest`:** expresses data already selected for this quote, without forcing the service to walk customer profiles.
2. **`ShippingFeePolicy`:** owns determining the fee from request data, hiding rate tables and lookup mechanics.
3. **`CheckoutService`:** orchestrates quoting, validates invariants on policy output, and adds totals.

```mermaid
flowchart LR
    C["Caller: selects delivery address"] --> R["CheckoutRequest: stable input data"]
    R --> S["CheckoutService: sums total and guards result"]
    S --> P["ShippingFeePolicy: fee calculation contract"]
    I["RegionalShippingFeePolicy: area fee table"] --> P
    B["Composition root: chooses implementation"] --> I
    B --> S
```

The diagram shows contract dependencies and assembly. `CheckoutService` can **call** `RegionalShippingFeePolicy` at runtime through the `ShippingFeePolicy` interface without knowing the concrete class or accessing its `Map` rate table.

### 6.1. Business-Aligned Input Values

```java
// Destination.java
import java.util.Objects;

public record Destination(String areaCode) {
    public Destination {
        Objects.requireNonNull(areaCode, "areaCode");
        if (areaCode.isBlank()) {
            throw new IllegalArgumentException(
                    "areaCode must not be blank");
        }
    }
}
```

```java
// CheckoutRequest.java
import java.util.Objects;

public record CheckoutRequest(
        long subtotalVnd, Destination destination) {
    public CheckoutRequest {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
        Objects.requireNonNull(destination, "destination");
    }
}
```

`Destination` represents the **selected delivery destination**. The example uses `areaCode` because that is the business input the current policy needs; if fees later depend on coordinates or full addresses, the contract must be revisited transparently.

Only place fields in the request because they are **needed**, rather than copying the entire `CustomerProfile` graph into `CheckoutRequest` "for future use".

### 6.2. Policy Contract and Implementation

```java
// ShippingFeePolicy.java
@FunctionalInterface
public interface ShippingFeePolicy {
    // For a valid request, returns non-negative shipping fee in VND.
    // Does not persist orders or cause external side effects.
    long feeVnd(CheckoutRequest request);
}
```

```java
// RegionalShippingFeePolicy.java
import java.util.Map;
import java.util.Objects;

public final class RegionalShippingFeePolicy
        implements ShippingFeePolicy {
    private static final Map<String, Long> FEES_BY_AREA =
            Map.of("AREA-A", 20_000L, "AREA-B", 40_000L);

    @Override
    public long feeVnd(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");
        Long feeVnd = FEES_BY_AREA.get(
                request.destination().areaCode());
        if (feeVnd == null) {
            throw new IllegalArgumentException(
                    "unsupported areaCode: "
                            + request.destination().areaCode());
        }
        return feeVnd;
    }
}
```

Here, **the fee policy** still reads `request.destination().areaCode()`. That is not necessarily a smell: `CheckoutRequest` and `Destination` are **published input values**, and the policy is specifically designed to read them. Unlike the old version, it does not navigate customer profile, default address, region, and another object's internal rate table.

**The contract is what should remain relatively stable; details like maps, databases, or pricing engines can change.** If rate tables need dynamic updates, implementations can accept config or depend on another port. However, do not introduce network calls without updating the contract regarding errors, latency, and calculation timing.

### 6.3. Checkout Service Only Orchestrates Quoting

```java
// CheckoutQuote.java
public record CheckoutQuote(
        long subtotalVnd, long shippingFeeVnd, long totalVnd) {}
```

```java
// CheckoutService.java
import java.util.Objects;

public final class CheckoutService {
    private final ShippingFeePolicy shippingFeePolicy;

    public CheckoutService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy = Objects.requireNonNull(
                shippingFeePolicy, "shippingFeePolicy");
    }

    public CheckoutQuote quote(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");
        long feeVnd = shippingFeePolicy.feeVnd(request);
        if (feeVnd < 0) {
            throw new IllegalStateException(
                    "shipping policy returned a negative fee");
        }
        long totalVnd = Math.addExact(request.subtotalVnd(), feeVnd);
        return new CheckoutQuote(
                request.subtotalVnd(), feeVnd, totalVnd);
    }
}
```

`CheckoutService` **does not know** whether the fee comes from region, membership, carrier, or promotion. It depends solely on the capability "compute fee for a valid request". If an implementation violates the non-negative fee invariant, the service rejects the result; `Math.addExact` catches overflow instead of silently miscalculating totals.

These methods **do not perform transactions or capture payments**; the name `quote` shows this calculates a quote, not a charge.

### 6.4. Wiring in One Responsible Place

```java
// ShopApplication.java
public final class ShopApplication {
    public static void main(String[] args) {
        ShippingFeePolicy feePolicy = new RegionalShippingFeePolicy();
        CheckoutService checkout = new CheckoutService(feePolicy);

        var request = new CheckoutRequest(
                120_000L, new Destination("AREA-A"));
        CheckoutQuote quote = checkout.quote(request);

        System.out.println(quote.shippingFeeVnd()); // 20000
        System.out.println(quote.totalVnd());       // 140000
    }
}
```

The application wires concrete implementations at the **composition root**, while totaling code works only against the contract. This makes sense when a real axis of variation exists; a tiny project with a single policy and no substitution need can still use a simple class rather than creating multiple interfaces.

## 7. Regression Testing: Protect Behavior, Not Getter Chains

A proper refactoring must distinguish:

- **Behavior to preserve:** total equals item subtotal plus fee under confirmed policy, rejecting negative fees, error handling, and boundary inputs.
- **Details free to change:** fee lookup mechanics, where rate tables live, how many intermediate data classes exist.
- **Behavior needing intentional fixing:** if the old version read **default address** when the requirement is **selected delivery address**, that is a business bug fix, not pure refactoring.

JUnit 5 test example for the new implementation, assuming classes sit in the same package or are properly imported:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void usesSelectedDestinationAndRegionalFee() {
        CheckoutService service = new CheckoutService(
                new RegionalShippingFeePolicy());
        var request = new CheckoutRequest(
                120_000L, new Destination("AREA-A"));

        assertEquals(
                new CheckoutQuote(120_000L, 20_000L, 140_000L),
                service.quote(request));
    }

    @Test
    void supportsAnotherAreaWithoutChangingCheckoutLogic() {
        CheckoutService service = new CheckoutService(
                new RegionalShippingFeePolicy());

        assertEquals(
                new CheckoutQuote(120_000L, 40_000L, 160_000L),
                service.quote(new CheckoutRequest(
                        120_000L, new Destination("AREA-B"))));
    }

    @Test
    void rejectsUnsupportedAreaAndInvalidInput() {
        CheckoutService service = new CheckoutService(
                new RegionalShippingFeePolicy());

        assertThrows(IllegalArgumentException.class,
                () -> service.quote(new CheckoutRequest(
                        0L, new Destination("UNKNOWN"))));
        assertThrows(IllegalArgumentException.class,
                () -> new CheckoutRequest(-1L, new Destination("AREA-A")));
        assertThrows(IllegalArgumentException.class,
                () -> new Destination(" "));
    }

    @Test
    void canTestCheckoutWithAControlledFeePolicy() {
        ShippingFeePolicy fake = request -> 12_000L;
        CheckoutService service = new CheckoutService(fake);

        assertEquals(
                new CheckoutQuote(50_000L, 12_000L, 62_000L),
                service.quote(new CheckoutRequest(
                        50_000L, new Destination("AREA-A"))));
    }

    @Test
    void detectsBrokenPolicyAndOverflow() {
        CheckoutService negativePolicy =
                new CheckoutService(request -> -1L);
        assertThrows(IllegalStateException.class,
                () -> negativePolicy.quote(new CheckoutRequest(
                        0L, new Destination("AREA-A"))));

        CheckoutService positivePolicy =
                new CheckoutService(request -> 1L);
        assertThrows(ArithmeticException.class,
                () -> positivePolicy.quote(new CheckoutRequest(
                        Long.MAX_VALUE, new Destination("AREA-A"))));
    }
}
```

The fake test above confirms **`CheckoutService` uses the fee contract's result**, without building six object layers. Yet a fake **does not prove** `RegionalShippingFeePolicy` or another production adapter applies the right rate table — test implementations and composition wiring separately.

When migrating from the old model to the new model, protect **required** behaviors. Do not preserve an assertion saying "always use default address" just to claim refactoring preserved everything when that was a contract violation.

## 8. Do Not Fix the Smell Merely by Adding Forwarding Methods

One measure sometimes suggested is replacing:

```java
long fee = order.customer().profile()
        .defaultAddress().region()
        .rateCard().standardFeeVnd();
```

with:

```java
long fee = order.standardShippingFeeVnd();
```

The second form **improves design only if** `Order` is genuinely responsible for guaranteeing the meaning of "standard shipping fee for this order". If the new method merely hides the exact same getter chain, still reads the wrong default address, and leaves rate tables inside `Region`, the business problem remains unsolved.

**Delegation** methods still have value when they form a durable contract and guard invariants:

- `order.totalVnd()` can make sense if `Order` owns computing the total after fees are finalized.
- `customer.canUseLoyaltyBenefit(...)` can make sense if that is truly loyalty-policy behavior owned by that object/aggregate.
- `shippingFeePolicy.feeVnd(request)` fits when fees depend on policies changing independently of customer profiles.

Conversely, adding piles of `getProfile()`, `getRegion()`, and `getRateCard()` wrappers under different names only **lengthens data plumbing** without clarifying responsibilities.

## 9. When Multi-Level Access Can Be Reasonable

A helpful heuristic should not become a mechanical ban.

| Situation | Why It May Be Acceptable | What Still Needs Checking |
| --- | --- | --- |
| **DTO mapping at API boundary** | Adapter needs to read JSON/DTO structure to convert to internal types | Only the adapter knows external layout; handle missing fields and errors clearly |
| **Data querying or pure transformation** | Input is an immutable data tree/record designed for reading | Getters belong to a stable contract; do not expose mutable structures |
| **Fluent Builder/DSL** | `builder.withA(...).withB(...).build()` is designed as a public chained interface | Do not confuse fluent chaining with digging through distinct owning objects |
| **Test fixtures** | Building nested test data to verify serialization or output layout | Tests do not lock internal details unnecessarily |
| **Hierarchical structure parsers** | The actual task is traversing an AST, XML, or JSON tree | Strategy for missing nodes, cycles (if any), and depth |
| **Published object-graph contract** | An SDK commits to a readable object-graph model | Track compatibility on SDK upgrades and avoid out-of-contract mutation |

For example, `response.customer().address().city()` inside an **adapter converting an external DTO to an internal `DeliveryAddress`** may be the adapter's primary job. Moving all of that into a domain service just to reduce dots could leak external API layout into the domain core.

### Dot Count Is Not a Coupling Metric

`Math.max(a, b)`, `builder.withName("A").withCount(2).build()`, or `stream.filter(...).map(...).toList()` have multiple syntactic calls yet do not necessarily create **deep coupling to another object's internals**.

Conversely, a single-dot call `repository.getRawEntity()` can still be a leak if it exposes a storage-specific `JpaEntity` into the public API of business logic.

**Examine dependency type and responsibilities, not call-chain dot count.**

## 10. Different Fixes Depending on Root Cause

There is no single refactoring right for every getter chain. Choose changes according to **why the smell arose**:

| Primary Cause | Potentially Appropriate Fix | Caution |
| --- | --- | --- |
| One object handles rules based on invariants it owns | **Move Method / Encapsulate Behavior**: put behavior in the rightful aggregate/value object | Do not stuff out-of-scope policies into an entity just because it holds data |
| Multiple callers interpret a changing policy | Create a **domain service, strategy, or policy port** with a clear contract | Do not create an interface just for one tiny calculation |
| Caller needs input data, yet traverses a profile tree | Supply a **request/value object** expressing needed inputs | Do not copy all internal data into the request |
| Direct access to mutable collections or state | Encapsulate mutation operations; return snapshots/value types | `unmodifiableView` can still reflect mutations from a mutable source |
| Adapter follows external payload structure | Keep mapping at the **boundary adapter** | Do not let external DTOs leak into domain/application layers |
| Too many pointless intermediate objects | Simplify the model or group values sharing a real concept | Do not remove boundaries needed for business independence |
| Access chain exists only in tests | Use fixture builders/factories or test through public APIs | Do not turn test helpers into an unnecessary new public API |

Always compare **before/after cost of change** and **business correctness**. A design with more types yet clearer boundaries can be easier to maintain; conversely, a small calculation over-split into multiple delegation layers can make code harder to follow.

## 11. Spotting This Smell in Code Review

A practical process can follow these steps:

1. **Isolate the dependency chain:** which objects does the caller touch, which classes does it traverse, and does it touch mutable state?
2. **Name the caller's job:** is it quoting, validating, mapping a DTO, or orchestrating a business flow?
3. **Find independent reasons to change:** if profile layout, fee policy, or ORM changes, must the caller change too?
4. **Identify the behavior owner:** which value object, aggregate, policy service, or adapter has sufficient info and responsibility to execute it?
5. **Check missing contracts:** are inputs, outputs, errors, missing-data cases, currency units, and side effects defined?
6. **Write or strengthen behavioral tests:** normal, boundary, error, and key consistency cases.
7. **Change incrementally:** move logic to the right boundary, update callers, and remove old deep access paths with evidence.
8. **Re-measure impact:** how many places still need to know rate tables, internal structures, or storage types?

To avoid superficial checks, instead of commenting:

> "This line has six dots, violates Law of Demeter."

comment:

> "`CheckoutService` depends on the customer profile structure and rate table inside `Region`. If the fee source or selected address changes, the totaling service will need edits. Can we extract fee calculation into a contract taking the order's destination and keep rate-table lookup in a separate policy?"

The second comment states **reason to change, risk, and solution direction**, which is more helpful than a syntax-only rule.

## 12. How Far Can Automated Tools Help?

Static analysis or linters can flag some **long call chains**, heavily accessed variables, or methods using many members from another class. Architecture-analysis tools can point out wrong-direction dependencies across packages/modules.

However:

- Tools usually **cannot tell** whether a chain is valid DTO mapping or exposing a business invariant.
- Some dependencies arise via reflection, configuration, or generated DTOs.
- Thresholds like "maximum three dots" produce false positives while missing harmful coupling hidden behind a single call.
- Zero warnings **do not prove** code is maintainable or boundaries are right.

Use warnings as **starting points for review**. If a rule reflects an agreed architectural constraint, add package-dependency checks or contract tests to prevent regressions. Do not silence warnings by renaming or hiding calls without addressing the cause.

## 13. Self-Check Exercises

### Exercise 1 — Finding the Right Cause

A use case contains:

```java
boolean eligible = order.customer().membership()
        .benefits().returnPolicy().allowsReturn();
```

Answer: Does the use case need to know the tree `membership -> benefits -> returnPolicy`? Does the return rule belong to the membership profile, the order, or an external policy? What data is missing (delivery date, request date, item condition) before a proper API can be designed?

**Hint:** Do not automatically collapse the whole chain into `customer.allowsReturn()` if the decision also requires order data. Clarify responsibility and contract before picking a domain service or aggregate method.

### Exercise 2 — Distinguishing a Smell From Valid Work

An HTTP adapter maps:

```java
String city = response.getCustomer()
        .getShippingAddress().getCity();
```

While a domain service also uses that exact chain to decide fees. Which case is more suspicious and why?

**Hint:** The adapter's job is understanding external response format; the domain service should receive normalized data/region or query a suitable policy, without depending on external DTO structure.

### Exercise 3 — Evaluating a Refactoring

A team replaces `a.getB().getC().calculate()` with `a.calculate()`, yet the new method still calls the exact old chain inside. Question: has real coupling dropped? Under what condition is a forwarding method still an improvement?

**Hint:** Not necessarily. If `a.calculate()` is a stable contract owned by `a` and callers no longer break when underlying structure changes, improvement can be real. If behavior belongs to another owner or still reads wrong data, the smell remains.

### Exercise 4 — Aligning Tests with the Right Contract

Before refactoring, `CheckoutService` tests built six record levels, set `standardFeeVnd = 20_000`, and checked the total. After refactoring, tests use a fake `ShippingFeePolicy` returning `20_000`. What does the new test prove, and what does it miss?

**Hint:** The new test proves the service **adds the contract result properly** and can verify negative-fee/overflow handling. It **does not** prove the production policy computes right fees per region or that the composition root wires the right implementation; test those separately.

## 14. Misconceptions to Avoid

**"Any long chain is wrong."** False. DTO access, data-tree traversal, or fluent APIs can be sensible; inspect contracts and boundaries.

**"Adding a top-level getter eliminates the smell."** Not necessarily. If the getter merely hides a wrong structure without creating responsible behavior, the complexity stays.

**"All behavior must live in the object holding the data."** No. Many policies depend on multiple sources or change independently and belong in a domain service/strategy.

**"Deeper encapsulation is always better."** Too many intermediate layers increase comprehension cost. Add boundaries only where business meaning or technical responsibility exists.

**"No imports of internal classes means zero coupling."** No. Reflection, config strings, or DTOs can still create implicit constraints; review actual behavior too.

**"Clean-looking refactoring is enough; no need for tests."** No. You can subtly alter selected data, currency units, errors, or side-effect order; protect confirmed contracts.

**"A code smell is always a bug."** A code smell is a **signal of risk and change cost**, not self-proof of an existing bug. Leaving it as is can be justified when refactoring cost outweighs benefit.

## 15. Short Checklist Before Deciding to Fix

When encountering `a.b().c().d()`, ask:

1. **What result does the caller actually need?** Which behavior or data truly belongs to its contract?
2. **Are intermediate objects internal or public values/DTOs designed to be read?**
3. **If an intermediate layer changes, how many callers must change?** Is a policy being duplicated?
4. **Is it bypassing invariants, ownership, or data selected for a specific transaction?**
5. **Who should own the behavior?** Aggregate, policy, application service, or adapter?
6. **Does the new API clarify semantics, errors, and side effects?** Or just rename a getter chain?
7. **What must be tested before and after refactoring?** Boundary values, missing data, correctness, and integration points?
8. **Is the trade-off worthwhile?** Does refactoring genuinely reduce wrong coupling and make code easier to change?

A good outcome is not merely "shrinking five dots down to one dot", but **reducing how many internal decisions component users must understand and lowering risk when a policy changes**.

## 16. Takeaways

**Deep coupling to another object's details** is a code smell when a component must understand too much of another object's internal structure or rules to fulfill its own duty. Getter chains are only **visual signals**; the real cause usually lies in **responsibility boundaries, data contracts, and dependency direction**. Identify behavior to protect, move policies or invariants to their rightful owners, supply meaningful inputs, and test boundary cases. At the same time, avoid applying the Law of Demeter mechanically to DTOs, parsers, or fluent APIs. When reducing excessive knowledge **in the right places**, code becomes **easier to understand, more reliable, and safer to change**.
