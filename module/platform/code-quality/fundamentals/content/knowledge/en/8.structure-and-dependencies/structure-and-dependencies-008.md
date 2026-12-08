# Applying SOLID to the Problem You Actually Need to Solve

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal of code quality is to keep software **reliable, understandable, and easy to change**. In the **Structure and Dependencies** chapter, SOLID is a set of principles supporting responsibility and relationship design among components, especially in object-oriented programming. SOLID is most useful when applied to **solve an identified change problem**, rather than to inflate the number of interfaces, classes, or design patterns.

Suppose a sales system needs to calculate discounts, collect payment, and notify outcomes. Initially, everything sits inside one method. After a few months, promotional policies change frequently, additional payment providers are added, and some providers do not support refunds. These changes can load one class with growing branches, tightly couple it to external libraries, and make it hard to test. SOLID helps answer: *Where should we split? Which points should stay extensible? Which contracts must be upheld? Which component should depend on which?*

After this lesson, you will be able to:

- Explain the five principles—SRP, OCP, LSP, ISP, DIP—using a concrete practical problem.
- Distinguish symptoms of hard-to-change designs from genuine abstraction needs.
- Design Java examples with sensible responsibility boundaries, contracts, and dependency directions.
- Spot cases where mechanical application of SOLID makes code unnecessarily complex.
- Propose tests and evaluation criteria after refactoring.

## 1. SOLID as a Tool for Handling Change Pressure

The five initials are commonly understood as follows:

| Principle | Design Question | Problem Usually Reduced |
| --- | --- | --- |
| **S — Single Responsibility Principle (SRP)** | Are changes driven by different reasons piling into the same component? | Editing one business rule affects or requires understanding another. |
| **O — Open/Closed Principle (OCP)** | Can expected variation points be extended behind a stable contract? | Every new variant forces editing conditional chains inside a central block. |
| **L — Liskov Substitution Principle (LSP)** | Do all implementations uphold the contract callers rely on? | Swapping an implementation breaks assumptions, alters semantics, or throws unexpected errors. |
| **I — Interface Segregation Principle (ISP)** | Are consumers forced to know or implement operations unrelated to their needs? | Bloated interfaces, unsupported methods, unnecessary coupling across callers. |
| **D — Dependency Inversion Principle (DIP)** | Do business policies depend directly on low-level technical details? | Changing libraries, external services, or test environments forces editing core logic. |

The principles relate to one another yet are not identical. A class with a clear responsibility (SRP) can still depend directly on a payment SDK (a DIP issue). A small interface (ISP) can still have an implementation violating its contract (an LSP issue). An architecture full of interfaces is not necessarily easy to extend if adding a variant still edits every caller (an OCP issue).

### Start from Symptoms Instead of Principle Names

| Observed Symptom | Question to Investigate | Suggested Principle |
| --- | --- | --- |
| One class must change for shipping fees, email templates, and SQL | Do these changes come from independent needs? | SRP |
| Adding a promotion type always edits an `if/else` chain in one central class | Is there a set of variants that genuinely needs frequent extension? | OCP |
| One implementation returns `null` or throws `UnsupportedOperationException` instead of the promised result | Does the contract accurately state what all implementations provide? | LSP, ISP |
| A client only needs charging yet depends on refunds and subscriptions too | Is the interface serving too many distinct consumer groups? | ISP |
| Testing payment calculation requires running the payment SDK or live network | Can business rules depend on an abstract port? | DIP, SRP |

A symptom can relate to multiple principles. SOLID offers lenses to diagnose root causes and select appropriate designs; it is not a rigid sequential checklist.

## 2. SRP: Grouping Changes That Share One Reason

The **Single Responsibility Principle** is often stated as "a component should have one reason to change." "Reason" here should be understood as a cohesive source of requirements or responsibility, not that every class may contain only one method.

In a sales system, there are at least three distinct concerns:

- **Pricing policy:** discount formulas, rounding, eligibility rules.
- **Payment:** provider integration, response handling, transaction references.
- **Notification:** composing messages, selecting channels, sending notifications.

If one `CheckoutService` holds all of those details, changing an email template can force editing and retesting unrelated payment paths. A sensible design lets `CheckoutService` **orchestrate the checkout flow**, while each policy and integration has its own point of change.

```mermaid
flowchart TB
    A["CheckoutService<br/>Orchestrate a single checkout"] --> B["DiscountPolicy<br/>Discount rules"]
    A --> C["ChargeGateway<br/>Charge contract"]
    D["CardGatewayAdapter<br/>Card SDK details"] -. "implements" .-> C
    E["WalletGatewayAdapter<br/>Wallet SDK details"] -. "implements" .-> C
    F["ReceiptNotifier<br/>Notifications"] -. "runs after finalized outcome" .-> A
```

The diagram depicts **responsibilities and contracts**, not that every system must use those exact class names. Good boundaries depend on actual workflows and independent changeability in practice.

### Common Misunderstandings About SRP

- **One method per class:** a fee-calculation class can contain several methods tightly connected to the same rule set.
- **Never have an orchestrator class:** checkout itself still needs a place to coordinate; its job is running the workflow, not knowing SDK internals and email templates.
- **Split as much as possible:** pushing every step into wrapper classes that merely forward calls forces readers through many files without gaining clearer business boundaries.

Pragmatic rule: when a requirement changes, try identifying *the smallest scope that ought to own it*. If independent changes frequently force edits to the same class, that is a signal worth investigating.

## 3. OCP: Extending at Points That Actually Change

The **Open/Closed Principle** suggests a unit can be **open for behavioral extension** yet **closed against constant modification of stable structure**. Do not interpret this as "never edit existing code."

Suppose a store currently has two discount policies: no discount and 10% off starting at 1,000,000 VND. If `CheckoutService` holds a chain of conditionals keyed by promotion name, each new type forces editing the orchestrator and raises regression risk. If variants genuinely need frequent addition, an extension point can be separated via a `DiscountPolicy` contract.

Clarify the business contract before introducing the interface:

> Given a valid order, `discountFor(order)` returns a non-`null`, non-negative value not exceeding the order subtotal; the method only calculates and does not charge money or send notifications. Rounding rules and currency units must be defined consistently.

With that contract in place, a new policy can be added via a new implementation. Orchestration code needs no modification when only the discount formula changes and policy selection is handled at configuration time.

**OCP has limits:** an extension point is a design trade-off, not a promise to absorb infinite variation. When the fundamental nature of the business changes, the contract itself may require deliberate adjustment. Every added interface and policy class carries costs in reading, wiring, and testing.

### Java Example: Changing Rules by Swapping Policies

The snippet below illustrates the types and objects needed for a simple checkout flow. The example assumes VND is represented as integer amounts in `BigDecimal`, without tax, shipping fees, or refund workflows. Conditions outside this scope must be defined separately in a real system.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record Order(String id, BigDecimal subtotal) {
    Order {
        if (id == null || id.isBlank() || subtotal == null
                || subtotal.signum() < 0
                || subtotal.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

interface DiscountPolicy {
    // Contract: non-null, 0 <= result <= order.subtotal()
    BigDecimal discountFor(Order order);
}

final class NoDiscountPolicy implements DiscountPolicy {
    @Override
    public BigDecimal discountFor(Order order) {
        return BigDecimal.ZERO;
    }
}

final class ThresholdDiscountPolicy implements DiscountPolicy {
    private static final BigDecimal MIN_SUBTOTAL =
            new BigDecimal("1000000");
    private static final BigDecimal RATE = new BigDecimal("0.10");

    @Override
    public BigDecimal discountFor(Order order) {
        if (order.subtotal().compareTo(MIN_SUBTOTAL) < 0) {
            return BigDecimal.ZERO;
        }
        return order.subtotal()
                .multiply(RATE)
                .setScale(0, RoundingMode.DOWN);
    }
}
```

To add another discount policy—such as a partner-code discount—you can create `PartnerDiscountPolicy` honoring the same contract without altering conditionals inside `CheckoutService`. Policy naming, selection, and combining multiple promotions are also business decisions: do not assume policies automatically stack.

Create an interface like this only when the policy is a **genuine variation point**. If the product has a single simple, stable rule, a clearly named concrete function or class can be easier to understand.

## 4. LSP: Implementations Must Uphold the Shared Contract

The **Liskov Substitution Principle** concerns substitutability: any site relying on a type's contract must be able to use another implementation while preserving callers' valid expectations. This applies both to class inheritance and to interface implementations.

With `DiscountPolicy`, callers rely on the discount always falling between 0 and the order subtotal. The implementation below **violates** the contract:

```java
final class InvalidDiscountPolicy implements DiscountPolicy {
    @Override
    public BigDecimal discountFor(Order order) {
        return order.subtotal().negate(); // Wrong: returns negative discount
    }
}
```

If checkout computes `subtotal - discount`, the result can **increase** the amount due instead of discounting it. The program still compiles; the bug lies in **contract semantics**.

An implementation can also violate LSP when it:

- Demands stricter input conditions than published; e.g., accepting only orders above 1,000,000 VND even though the contract says all valid `Order`s are supported (orders below threshold should yield 0).
- Returns `null`, negative values, values exceeding subtotal, or data failing output guarantees.
- Sends emails or charges cards inside a method promised to be a side-effect-free calculation.
- Unexpectedly throws `UnsupportedOperationException` for an operation the interface requires all implementations to support.

LSP also includes preserving **invariants**, **postconditions**, and key behavioral characteristics clients rely on. A subtype must not strengthen preconditions or weaken postconditions relative to the original contract.

### Combining LSP with Contract Test Design

Testing each policy individually is necessary, yet a **shared test suite** for all implementations is still valuable. For example, for every valid `Order` in a sample set:

1. Calling `discountFor(order)` throws no unexpected errors outside the contract.
2. The result must not be `null`.
3. The result is `>= 0` and `<= order.subtotal()`.
4. The original order value is not mutated.

In practice, add tests for boundary values, ineligible cases, and rounding rules. Contract tests **do not prove all behaviors of every implementation are right**, yet they make explicit the expectations every policy must share.

Note: not every business variant is substitutable. If one provider does not support refunds, forcing it under a "every provider supports refunds" contract creates a broken contract from the start. That is where LSP connects to ISP.

## 5. ISP: Depend Only on Capabilities Actually Needed

The **Interface Segregation Principle** advises against forcing clients to depend on operations they do not use. A common issue is an "all-in-one" interface:

```java
// Illustration of an overly broad design
interface FullPaymentProvider {
    void charge(String orderId, BigDecimal amount);
    void refund(String paymentId, BigDecimal amount);
    void startSubscription(String customerId);
}
```

An application needing only charging becomes coupled to refunds and recurring subscriptions. A payment gateway supporting only one-time charges may have to stub methods throwing `UnsupportedOperationException`. This both increases coupling and leaves clients relying on an untruthful contract.

Split by **client needs**:

```java
record PaymentReceipt(String providerReference) {}

interface ChargeGateway {
    // Business contract: return receipt on successful charge,
    // or report failure per defined error rules.
    PaymentReceipt charge(String orderId, BigDecimal amount);
}

interface RefundGateway {
    void refund(String providerReference, BigDecimal amount);
}
```

An adapter can implement both interfaces if the external service supports both. A charge-only adapter implements only `ChargeGateway`. `CheckoutService` depends strictly on charging; the refund workflow depends on `RefundGateway`.

Do not split interfaces to the extreme of one interface per method. If operations are always used together by the same group of clients, a shared contract can be clearer. ISP aims to **eliminate unrelated dependencies**, not maximize interface count.

## 6. DIP: Business Rules Do Not Bind Tightly to Technical Details

The **Dependency Inversion Principle** recommends:

- High-level components holding business policy should not depend directly on low-level details such as payment SDKs, email libraries, or SQL queries.
- Both sides should depend on an **abstraction tailored to business needs**; this contract need not inherit from provider data types.

If `CheckoutService` instantiates `ExternalPaymentSdkClient` directly and calls SDK-specific methods, switching providers can force editing orchestration code; unit tests also become hard to run independently. Instead, have the orchestrator depend on `ChargeGateway`.

```java
record CheckoutResult(BigDecimal chargedAmount, PaymentReceipt receipt) {}

final class CheckoutService {
    private final DiscountPolicy discountPolicy;
    private final ChargeGateway chargeGateway;

    CheckoutService(
            DiscountPolicy discountPolicy,
            ChargeGateway chargeGateway) {
        this.discountPolicy = Objects.requireNonNull(discountPolicy);
        this.chargeGateway = Objects.requireNonNull(chargeGateway);
    }

    CheckoutResult checkout(Order order) {
        Objects.requireNonNull(order);
        BigDecimal discount = discountPolicy.discountFor(order);

        // Guard at the boundary when policies are swapped.
        if (discount == null || discount.signum() < 0
                || discount.compareTo(order.subtotal()) > 0) {
            throw new IllegalStateException("Invalid discount");
        }

        BigDecimal payable = order.subtotal().subtract(discount);
        PaymentReceipt receipt = chargeGateway.charge(order.id(), payable);
        if (receipt == null) {
            throw new IllegalStateException("Missing payment receipt");
        }
        return new CheckoutResult(payable, receipt);
    }
}
```

`CheckoutService` expresses the workflow: compute discount, verify discount contract, charge remaining payable, return result. It knows nothing of SDK names, endpoint URLs, HTTP codes, or provider message formats.

An adapter in infrastructure **translates** the `ChargeGateway.charge` call into SDK calls and maps provider responses/errors into published application types. For example:

```java
// Abstract illustration; concrete adapter depends on real SDK.
final class CardGatewayAdapter implements ChargeGateway {
    private final CardSdkClient sdk;

    CardGatewayAdapter(CardSdkClient sdk) {
        this.sdk = sdk;
    }

    @Override
    public PaymentReceipt charge(String orderId, BigDecimal amount) {
        String reference = sdk.capture(orderId, amount);
        return new PaymentReceipt(reference);
    }
}
```

Here `CardSdkClient` represents a hypothetical vendor API illustrating the adapter boundary, **not a built-in JDK class**. Application wiring code (*composition root*) creates `CardGatewayAdapter` with the real SDK and passes it to `CheckoutService`.

**DIP is not synonymous with dependency injection (DI).** Constructor injection above is a technique for passing dependencies into a class; DIP is a decision about **dependency direction between policy and detail**. You can practice constructor injection manually without Spring or a DI container.

Adding an interface while business policy still reads SDK-specific types does not genuinely invert dependencies. The `ChargeGateway` contract should be written in the **business language checkout speaks**, while mapping to provider specifics belongs to the adapter.

## 7. From Symptoms to Design Choices

You do not always need all five principles at once. Concrete context determines sensible improvements.

### Scenario A: One Simple, Rarely Changing Rule

An internal tool has a single discount rule, clearly specified and rarely edited. Creating `PricingStrategyFactory`, multiple subclasses, and a registry forces readers through more code without reducing risk. A pure function like `calculateFee(...)` with clear inputs/outputs and boundary tests may suffice.

**Decision point:** future extensibility is hypothetical, whereas abstraction cost is paid today. OCP does not require pre-building for unsubstantiated variants.

### Scenario B: Same Class Edited by Three Independent Request Streams

Every pricing tweak, notification template update, or payment provider change edits one 1,000-line class. A bug in notifications once blocked deploying a pricing fix.

**Resolution:** investigate reasons to change, identify independent responsibilities (SRP), then separate into components with clear contracts. Put monetary formulas in dedicated policies; put payment API and email details in adapters. Add policy extensibility (OCP) only when real multiple variants exist.

**Re-measure:** does changing a pricing rule still touch email or SDK code; do policy tests run without network; do regression bugs drop across similar edits?

### Scenario C: Adding a Third Payment Gateway

Two existing gateways support charging and refunding; the new one supports charging only. If the shared interface demands `refund`, the new implementation must throw `UnsupportedOperationException`.

**Resolution:** apply ISP to split `ChargeGateway` and `RefundGateway`; preserve LSP by ensuring every `ChargeGateway` honors the charge contract. Use DIP so checkout policy does not depend on concrete SDKs. Refund support becomes a **separate capability**, checked and handled explicitly by refund workflows.

**What to avoid:** do not write `if (gateway instanceof NewProvider)` inside checkout to work around missing refund support. That leaks infrastructure details into business policy and creates fragile special cases.

### Scenario D: Fundamental Shift in Business Rules

Previously, discounts were always a currency deduction; now the business needs "buy two get one free," cashback points, or installments. Not every new behavior fits cleanly inside `BigDecimal discountFor(Order)`.

**Resolution:** revisit the domain contract. You may need a richer pricing result, such as a `PriceAdjustment` carrying adjustment types, or separate loyalty rewards from instant discounts. Here, **evolving the current contract in a controlled way** can be more honest than stretching it to preserve a superficial OCP facade.

SOLID supports safe change, yet cannot decide for the product team what "discount" means.

## 8. Boundary Between Useful Abstraction and Needless Complexity

Some designs look SOLID on the surface yet cause different problems:

| Mechanical Practice | Risk | Better Approach |
| --- | --- | --- |
| Every class gets a matching interface even with one usage | Hard to trace code, extra indirection files, duplicated names | Introduce interfaces at boundaries needing substitution, decoupling, or testing. |
| Every `if` becomes a subclass | Class explosion, scattered decision logic | Keep simple conditionals; extract policies only when variants have independent meaning. |
| Every class has only one method | Cohesive responsibilities get fragmented arbitrarily | Use SRP's "reason to change," not method counts. |
| Base interface defines an overly broad contract | Implementations cannot fulfill it, violating LSP/ISP | Narrow to client needs and document pre/postconditions clearly. |
| Pass all objects via a global service locator | Hidden dependencies, hard testing and tracing | Explicitly pass only the dependencies a component actually needs. |
| Add an abstraction yet let SDK types leak into domain | Swapping SDK still edits core logic | Have adapters translate into domain-meaningful types. |
| Over-split a workflow needing transactional consistency | Hard to trace and guard cross-component invariants | Separate responsibilities while keeping transaction and contract boundaries clear. |

**Cohesion** and **coupling** are two helpful lenses: operations sharing a responsibility should have high cohesion; independent responsibilities should depend on one another only across necessary boundaries. SOLID can help achieve both, yet delivers no automatic benefit.

### Do Not Trade Correctness for Pretty Diagrams

For example, checkout involves inventory deduction, charging, saving the order, emitting events, and sending notifications. Simply extracting five interfaces does not turn all those actions into **one atomic transaction**. If payment succeeds yet saving the order fails, you still need reconciliation or compensation. If a client retries after a timeout, **idempotency** must prevent double charging.

SOLID clarifies **who owns what** and **which contracts components depend on**; correctness, reliability, concurrency, security, and failure recovery still require dedicated design. Never use a class diagram as proof that a change is safe.

## 9. Testing to Demonstrate Design Benefits

A SOLID refactor must protect existing behavior. Tests should focus on **used contracts**, rather than asserting class names or interface counts.

### 9.1. Testing Checkout Without Payment SDKs

Because `CheckoutService` depends on `ChargeGateway`, unit tests can pass a fake gateway. JUnit 5 example using the Java types defined in earlier snippets:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void chargesAmountAfterDiscount() {
        AtomicReference<String> capturedId = new AtomicReference<>();
        AtomicReference<BigDecimal> capturedAmount =
                new AtomicReference<>();

        ChargeGateway fakeGateway = (orderId, amount) -> {
            capturedId.set(orderId);
            capturedAmount.set(amount);
            return new PaymentReceipt("payment-123");
        };

        CheckoutService service = new CheckoutService(
                new ThresholdDiscountPolicy(), fakeGateway);
        CheckoutResult result = service.checkout(
                new Order("order-1", new BigDecimal("1000000")));

        assertEquals("order-1", capturedId.get());
        assertEquals(new BigDecimal("900000"), capturedAmount.get());
        assertEquals(new BigDecimal("900000"), result.chargedAmount());
        assertEquals("payment-123",
                result.receipt().providerReference());
    }

    @Test
    void everyDiscountPolicyRespectsBasicContract() {
        List<DiscountPolicy> policies = List.of(
                new NoDiscountPolicy(),
                new ThresholdDiscountPolicy());
        List<Order> orders = List.of(
                new Order("zero", BigDecimal.ZERO),
                new Order("below", new BigDecimal("999999")),
                new Order("at", new BigDecimal("1000000")),
                new Order("above", new BigDecimal("1000001")));

        for (DiscountPolicy policy : policies) {
            for (Order order : orders) {
                BigDecimal discount = policy.discountFor(order);
                assertNotNull(discount);
                assertTrue(discount.signum() >= 0);
                assertTrue(discount.compareTo(order.subtotal()) <= 0);
            }
        }
    }
}
```

The first test provides evidence that checkout uses the discount result to call the charge gateway accurately without instantiating a real SDK. The second illustrates a **contract test suite** across policies, connecting to LSP. When adding a new policy, include it in the tested implementations and add dedicated tests for its specific business rules.

These two tests do not prove the real payment adapter works; the adapter needs integration tests or contract tests against a suitable sandbox. Real systems must also verify network errors, response codes, timeouts, duplicate requests, and protection of sensitive data.

### 9.2. Testing Behavior Before and After Refactoring

Suppose a legacy class handles discounts with `if/else`. Before extracting `DiscountPolicy`:

1. **Document current contracts:** discount rates, thresholds, rounding, invalid order handling, behavior on payment failure.
2. **Write behavior-specifying tests:** below threshold, at threshold, above threshold, boundary values, and invalid inputs.
3. **Separate structural edits from business rule edits:** extract logic into the policy first while preserving behavior; only then adjust promotion rules for new requirements.
4. **Test contract consumers:** from checkout to gateway, order data, and API responses if any.
5. **Review new boundaries:** avoid duplicated logic in two places, SDK references leaking into domain, or needless configuration overhead.

If old rules had bugs, document them and distinguish **intentional bug fixes** from **behavior-preserving refactors**. Mixing both silently makes diagnosing regression causes much harder.

## 10. How to Decide During Code Review

When reviewing a class or refactoring proposal, walk through these questions:

1. **Which change is causing pain?** Are there concrete examples of requirements, bugs, edit hotspots, or investigation time?
2. **Which responsibilities are genuinely independent?** Which rule group or reason to change does each belong to?
3. **Which variants are likely to appear?** Is there evidence from current requirements or just distant speculation?
4. **What is the shared contract?** Which inputs, outputs, errors, side effects, and invariants must every implementation maintain?
5. **Which operations does the client genuinely need?** Are there unused methods or implementations forced to throw `UnsupportedOperationException`?
6. **Which way do dependencies point?** Does core logic directly reference SDKs, SQL, frameworks, or infrastructure config?
7. **Is the design change actually simpler?** Can newcomers trace flows faster, run tests faster, and edit fewer places for a rule change?

A sound refactoring proposal should have a concrete benefit, e.g.: "Separate discount rules from checkout so adding a promotion type only adds a policy and its tests; checkout continues taking `DiscountPolicy` without altering payment collection."

Avoid circular arguments like "we must add classes because the project follows SOLID." Without observed change pressure or clear contracts, extra abstraction layers increase both complexity and test cost.

### Observable Criteria After Improvement

| Desired Improvement | Observable Evidence |
| --- | --- |
| Easier to locate rule edits | Developers find the right policy without reading SDK or notification classes. |
| Fewer unintended impacts | Changing a formula does not force edits in email logic or payment integration. |
| Simpler provider swaps | Only the adapter and selection configuration change while business contracts hold. |
| Easier testing | Discounts and checkout orchestration test cleanly without live network or DB. |
| Stable contracts | Every `DiscountPolicy` passes the shared contract test suite. |
| Acceptable complexity | Readers clearly see responsibilities without hopping through pointless pass-through classes. |

Never declare a design good based solely on class count, interface count, coverage percentage, or a complexity metric. Metrics help pick areas to inspect; conclusions must tie back to behavior and actual modification cost.

## 11. Practice Scenarios

**Exercise 1 — Diagnosing from Symptoms.** An `OrderManager` class computes promotions, checks inventory, runs SQL, and sends emails. The product team frequently alters promotion rules while operations edits email copy. Identify independent reasons to change, propose sensible boundaries, and explain where order placement orchestration belongs.

**Exercise 2 — Conditional OCP.** One system has a single fee rule unchanged for three years; another adds a new promotion type monthly. Decide when `DiscountPolicy` is warranted and when a concrete function suffices. State the costs of each option.

**Exercise 3 — Checking LSP.** Three `DiscountPolicy` implementations exist: A returns valid amounts, B returns `null` when ineligible, C writes a payment record while computing the discount. Which violate the stated contract? How do you fix them and what shared tests should exist?

**Exercise 4 — Segregating Interfaces.** A shipping gateway supports quoting rates and generating labels; a partner only supports quoting rates. If the quoting client only needs fees, design minimal interfaces and propose how the application detects label-generation capability without forcing every partner to implement unsupported methods.

**Exercise 5 — Inverting Dependencies.** `CheckoutService` instantiates vendor A's SDK directly. Draw before/after dependency diagrams, introduce a business port, place an appropriate adapter, and write a checkout test using a fake port. Explain why this works without a DI framework.

**Exercise 6 — Beyond SOLID.** Checkout successfully collects payment, then loses connection before saving the order. Explain why splitting classes under SRP/DIP does not by itself prevent double charging; propose contracts and measures needed for retries or reconciliation.

Self-evaluation criteria: you can state the **concrete problem**, select suitable principles, write **behavioral contracts**, explain changes in **dependency direction**, guard behavior with tests, and articulate **trade-offs** of the new design.

## Key Takeaways

**SOLID is not a mandatory checklist for every class.** SRP identifies change boundaries; OCP enables extension at real variation points; LSP obliges implementations to honor contracts; ISP trims what clients must depend on; DIP keeps business policy independent of infrastructure details. Applied proportionally, they help make code more reliable under change, readable, and testable. Start from **observable symptoms**, pick the simplest boundary solving the problem, and verify behavior and maintenance cost after edits.
