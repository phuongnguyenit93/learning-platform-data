# Hiding Volatile Decisions Behind Stable Contracts

## 1. Lesson Objectives

In the **Structure and Dependencies** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore an important design principle: **place decisions that are likely to change behind a sufficiently stable contract so the rest of the system does not have to change alongside them**.

The module aims to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. This principle contributes to all three goals: reducing the number of places to edit when requirements change, clarifying each part's responsibility, and creating testable boundaries.

After this lesson, you will be able to:

- Distinguish **decisions likely to change** from **stable contracts** within a concrete business context.
- Explain how hiding implementation details limits ripple effects across components.
- Design a Java example where multiple shipping fee policies can be swapped without modifying the order-total calculation service.
- Verify whether a contract genuinely preserves business semantics, while recognizing situations where the contract itself must change.
- Avoid creating excessive interfaces or indirection layers when the problem has no clear variation need yet.

## 2. What Is a Volatile Decision?

In an application, not every piece of code changes for the same reason.

Take calculating the checkout total as an example:

- **Shipping fee rules** may change by promotional campaign, customer tier, or store policy.
- **Carrier integration details** may change when a partner updates its API, authentication method, or response format.
- **How the grand total is calculated** usually remains a more stable business meaning: total payable equals merchandise subtotal plus applicable fees, under a defined currency contract.

Decisions about free-shipping thresholds, member fee tiers, or HTTP field names are **details with their own reasons to change**. If they appear scattered across UI screens, controllers, checkout services, and integration code, every policy update requires finding and editing many places.

**Information hiding** means letting other parts of the system know **the required capability and guaranteed outcomes**, without needing to know **which details produce those outcomes**. This does not mean hiding code to make it obscure: the details must still remain clear to whoever maintains them.

### What Does a Stable Contract Consist Of?

A **contract** is more than an interface name or method signature. It includes:

| Contract Component | Question to Clarify |
| --- | --- |
| Business meaning | Which question does the method answer, e.g., "what is the applicable shipping fee for this order?" |
| Inputs and outputs | Which data is required; what are the currency units and data types? |
| Validity conditions | Are negative numbers, `null`, or incomplete objects accepted? |
| Guaranteed behavior | Is the result guaranteed non-negative and consistent for the same input? |
| Error cases | When the fee cannot be computed, what error does the caller receive; may a default be returned? |
| Side effects | Does the method only compute, or does it also save data or make network requests? |

A contract is considered **relatively stable** when the above meaning reasonably holds across anticipated implementation changes. No contract is guaranteed immutable forever: when core business requirements change, the contract itself may need editing.

## 3. Why Is a Boundary Needed?

Consider this hypothetical code:

```java
public long checkoutTotal(long subtotalVnd, boolean member) {
    long shippingFee;
    if (subtotalVnd >= 500_000) {
        shippingFee = 0;
    } else if (member) {
        shippingFee = 15_000;
    } else {
        shippingFee = 30_000;
    }
    return Math.addExact(subtotalVnd, shippingFee);
}
```

If this is the only place handling fees, the snippet may be completely adequate for a small product. Yet once shipping fee calculation is also used in the cart page, order preview, checkout API, and refund processing, duplicating the same thresholds and fee amounts across those places creates the risk of **inconsistency**.

If every campaign change forces the team to edit `CheckoutService`, controllers, and unrelated tests, the total-calculation logic has **become dependent on a decision whose lifecycle changes faster than it does**.

We want consumers of the feature to only need to know:

> "Given valid order information, calculate the shipping fee in VND; the result is non-negative."

Concrete thresholds and fee tiers are managed centrally inside the policy implementation.

```mermaid
flowchart TD
    A[CheckoutService: compute order total] --> B[ShippingFeePolicy: fee contract]
    C[StandardShippingFeePolicy] --> B
    D[CampaignShippingFeePolicy] --> B
    E[Composition root: select policy] --> A
    E --> C
    E -.-> D
```

Solid arrows represent type/contract dependencies; configuration at the startup point selects the concrete implementation. The total-calculation service depends solely on the **fee calculation** capability, not on campaign names or thresholds of a specific implementation.

## 4. Java 17 Example: Hiding Shipping Fee Rules

Suppose a store defines two policies:

| Condition | Standard Policy | Campaign Policy |
| --- | --- | --- |
| Free shipping | Subtotal from **500,000 VND** | Subtotal from **350,000 VND** |
| Fee below threshold for members | **15,000 VND** | **10,000 VND** |
| Fee below threshold for regular guests | **30,000 VND** | **30,000 VND** |

In both policies, inputs consist of merchandise subtotal in VND and membership flag. The result is a **non-negative shipping fee in VND**. Selecting which policy applies to an order occurs before calculating the order total.

### 4.1. Defining the Contract by Business Meaning

```java
// ShippingRequest.java
public record ShippingRequest(long subtotalVnd, boolean member) {
    public ShippingRequest {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
    }
}
```

```java
// ShippingFeePolicy.java
@FunctionalInterface
public interface ShippingFeePolicy {
    // Returns a non-negative shipping fee in VND for valid input.
    // Pure calculation; does not persist orders or make network requests.
    long feeVnd(ShippingRequest request);
}
```

The name `ShippingFeePolicy` conveys the meaning `CheckoutService` needs, without embedding `Standard`, `Campaign2026`, partner names, or concrete threshold parameters. `ShippingRequest` ensures negative subtotals cannot be passed. Across implementations, `request` must be non-null and the returned fee must be non-negative per the contract.

**An interface contract only specifies what the parties agree on.** Java does not automatically prove the returned value is always non-negative or that the method has no side effects; proper implementation, testing, and code review are required. "No data writes, no network calls" is a behavioral convention of the contract in this example.

### 4.2. Isolating Two Decisions Likely to Change

```java
// StandardShippingFeePolicy.java
import java.util.Objects;

public final class StandardShippingFeePolicy implements ShippingFeePolicy {
    private static final long FREE_FROM_VND = 500_000;
    private static final long MEMBER_FEE_VND = 15_000;
    private static final long REGULAR_FEE_VND = 30_000;

    @Override
    public long feeVnd(ShippingRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.subtotalVnd() >= FREE_FROM_VND) {
            return 0;
        }
        return request.member() ? MEMBER_FEE_VND : REGULAR_FEE_VND;
    }
}
```

```java
// CampaignShippingFeePolicy.java
import java.util.Objects;

public final class CampaignShippingFeePolicy implements ShippingFeePolicy {
    private static final long FREE_FROM_VND = 350_000;
    private static final long MEMBER_FEE_VND = 10_000;
    private static final long REGULAR_FEE_VND = 30_000;

    @Override
    public long feeVnd(ShippingRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.subtotalVnd() >= FREE_FROM_VND) {
            return 0;
        }
        return request.member() ? MEMBER_FEE_VND : REGULAR_FEE_VND;
    }
}
```

Both classes share the same contract while differing in **volatile rules**. When changing the campaign threshold or member fee tier, the natural place to edit is `CampaignShippingFeePolicy` and that policy's tests.

In a project that has many value sets sharing the **exact same algorithm**, a simpler option may be **one** `ThresholdShippingFeePolicy` receiving threshold/fee configuration in its constructor rather than creating a class per value set. Two classes are separated here to clearly demonstrate implementation substitution; do not duplicate an algorithm when the only difference lies in configuration data.

### 4.3. Total Service Knows Only the Contract

```java
// CheckoutQuote.java
public record CheckoutQuote(
        long subtotalVnd, long shippingFeeVnd, long totalVnd) {
}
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

    public CheckoutQuote quote(ShippingRequest request) {
        Objects.requireNonNull(request, "request");

        long feeVnd = shippingFeePolicy.feeVnd(request);
        if (feeVnd < 0) {
            throw new IllegalStateException(
                    "shippingFeePolicy returned negative fee");
        }

        long totalVnd = Math.addExact(request.subtotalVnd(), feeVnd);
        return new CheckoutQuote(request.subtotalVnd(), feeVnd, totalVnd);
    }
}
```

`CheckoutService` has a simple responsibility: ask the policy for the fee, verify the expected invariant, and add amounts safely using `Math.addExact`. This class **contains no** `subtotalVnd >= 500_000` or `member ? 15_000 : 30_000` conditions.

Checking for a negative fee protects the boundary if an implementation violates the contract. `Math.addExact` detects `long` integer overflow instead of silently producing a wrong total. In systems handling money, choose data types and rounding policies suited to requirements; here `long` represents **integer VND** under the stated assumption.

### 4.4. Choosing the Implementation at Startup

```java
// ShopApplication.java
public final class ShopApplication {
    public static void main(String[] args) {
        ShippingFeePolicy policy = new StandardShippingFeePolicy();
        CheckoutService checkout = new CheckoutService(policy);

        CheckoutQuote quote = checkout.quote(
                new ShippingRequest(420_000, true));
        System.out.println(quote.totalVnd()); // 435000

        // When running a campaign, configuration at the wiring point changes:
        CheckoutService campaignCheckout =
                new CheckoutService(new CampaignShippingFeePolicy());
        System.out.println(campaignCheckout.quote(
                new ShippingRequest(420_000, true)).totalVnd()); // 420000
    }
}
```

This initialization section is called the **composition root**: where the application assembles objects and decides which implementations are used. In a project using a dependency injection framework, equivalent work may reside in a configuration class or bean creation point. The goal remains preventing individual business methods from calling `new` on campaign-dependent implementations themselves.

Swapping the active policy will **intentionally change** the amount the user receives where appropriate, yet requires no edits to `CheckoutService` source code. The new policy and entire checkout flow must still be tested before rollout; a stable contract does not automatically prove a new rule is correct.

## 5. What Can Be Verified Thanks to This Boundary?

Separating dependencies enables testing by responsibility:

1. **Policy tests:** verify thresholds and fee amounts, especially at boundary values.
2. **Total service tests:** verify the service uses the contract result without reimplementing policy logic.
3. **Integration tests:** verify the application wires the right policy per configuration and the checkout flow uses the right data.

JUnit 5 example, assuming the classes above reside in the same package as the test code:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void standardPolicyRespectsThresholdAndMembership() {
        ShippingFeePolicy policy = new StandardShippingFeePolicy();

        assertEquals(30_000, policy.feeVnd(
                new ShippingRequest(499_999, false)));
        assertEquals(15_000, policy.feeVnd(
                new ShippingRequest(499_999, true)));
        assertEquals(0, policy.feeVnd(
                new ShippingRequest(500_000, false)));
    }

    @Test
    void campaignPolicyHasItsOwnThresholdAndFees() {
        ShippingFeePolicy policy = new CampaignShippingFeePolicy();

        assertEquals(30_000, policy.feeVnd(
                new ShippingRequest(349_999, false)));
        assertEquals(10_000, policy.feeVnd(
                new ShippingRequest(349_999, true)));
        assertEquals(0, policy.feeVnd(
                new ShippingRequest(350_000, true)));
    }

    @Test
    void checkoutDependsOnFeeContractNotPolicyDetails() {
        ShippingFeePolicy fixedFee = request -> 12_000;
        CheckoutService service = new CheckoutService(fixedFee);

        assertEquals(new CheckoutQuote(200_000, 12_000, 212_000),
                service.quote(new ShippingRequest(200_000, false)));
    }

    @Test
    void checkoutRejectsBrokenPolicyAndInvalidInput() {
        ShippingFeePolicy invalidFee = request -> -1;
        CheckoutService service = new CheckoutService(invalidFee);

        assertThrows(IllegalStateException.class,
                () -> service.quote(new ShippingRequest(200_000, true)));
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingRequest(-1, false));
    }
}
```

These tests illustrate separation of responsibilities: when the campaign threshold changes, policy tests must be updated to match **the new requirement**, whereas total-summing tests can stay untouched. If a policy change breaks tests in `CheckoutService`, that may be a sign this class still unintentionally depends on policy details.

To avoid misunderstanding, tests using a fake such as `request -> 12_000` only prove how `CheckoutService` consumes the contract; they **do not** prove the production application selects the right policy. Wiring must be verified separately.

## 6. Choosing the Right Things to Hide

Do not create an interface first and then look for a meaning for it. Start from **real or well-grounded reasons to change**:

| Decision Likely to Change | What the Contract Should Aim At | Details to Keep Behind It |
| --- | --- | --- |
| Shipping fee policy | Calculate fee for valid order info | Thresholds, fee rates, campaign selection |
| Notification provider | Send notification with clear outcome | HTTP endpoints, header names, partner payload formats |
| Session storage mechanism | Read/write session state per contract | Redis, database, memory, serialization format |
| Approval scoring method | Evaluate outcome based on defined data | Weights, thresholds, internal algorithms |
| Clock for testing | Obtain current instant | System clock or fixed test clock |

The common thread is that **the caller has a more stable need than the implementation details**. If a method name is `sendWithProviderX`, the return type exposes HTTP error codes specific to one vendor, or `CheckoutService` reads campaign thresholds directly, a volatile decision has **leaked across the boundary**.

A good boundary should translate technological differences into the meaning the caller genuinely needs. For example, an adapter can translate a provider response into a `NotificationResult` with consistent business statuses instead of forcing every caller to understand each API's custom status codes and error strings.

However, **not all differences can be hidden honestly**. Two providers may differ in delivery guarantees, cancellation capabilities, or synchronization models. If a contract promises a capability that one implementation cannot fulfill, adding an adapter alone creates an illusion of compatibility. In that case, adjust the contract, split capabilities, or revise requirements.

## 7. Change Boundaries and Dependency Direction

A related principle is **depending on an abstraction aligned with the consumer's needs**, avoiding locking business logic to details of a fast-changing component. In our example, `CheckoutService` needs a fee calculation; it does not need to know campaign classes.

Boundary quality can be evaluated with these questions:

- **Change propagation:** which files must be edited to change a campaign threshold? If controllers, UI screens, and the total service all have to change, the rule may be scattered.
- **Contract semantics:** do names, inputs, and outputs describe the consumer's need, or merely copy implementation details?
- **Dependency direction:** does the business component import types from an external vendor? An implementation class can depend on the interface; the consumer need not import the implementation class.
- **Testability:** can an appropriate fake be supplied to test behavior without booting a database or network?
- **Added complexity:** are there many classes merely forwarding calls without hiding any decision or establishing a meaningful contract?

A sound change usually makes edit scope more localized and makes **the reason for editing** easier to spot. Still, a small number of changed files does not automatically prove a good design; a wrong edit contained in a single file can still cause a serious business bug.

### Distinguishing Encapsulation from Immutability

**Encapsulation** limits which details outsiders depend on. **Immutability** prevents state from being modified unexpectedly. They support each other yet are not equivalent: a class with private fields can still expose internal rules through granular getters; an immutable structure can still have confusing names and semantics.

What needs hiding here are **decisions** and **reasons to change**, not necessarily all data. A contract should provide enough information for callers to use safely while keeping implementation choices private inside.

## 8. When Must the Contract Itself Change?

Design cannot predict every future accurately. For instance, an initial policy calculates fees from subtotal and membership; later the store must also factor in **delivery address**, package dimensions, or delivery time slots. Then `ShippingRequest` may need extending and callers must supply additional data. This does not necessarily mean the old design failed: **the problem and business contract evolved**.

Avoid two extreme reactions:

1. **Clinging to the signature at all costs:** adding default values, reading global state, or misinterpreting an existing field just to avoid modifying the interface. This makes the contract hard to understand and can produce wrong results.
2. **Over-anticipating the future:** putting every address type, currency, campaign table, carrier, and dozens of optional flags upfront before any requirement exists. That makes it hard for readers to distinguish required data from unused fields.

When new requirements arise, clarify input data, output semantics, and compatibility. You may choose to extend a contract, create a new version, or split capabilities if two genuinely distinct usages exist. The goal is **controlled change that accurately reflects the business**, not preserving an interface name at all costs.

## 9. Common Trade-offs and Misconceptions

| Misconception or Issue | Consequence | How to Reason About It |
| --- | --- | --- |
| "Every class needs an interface." | Increases concepts and files to read, even for one simple responsibility. | First identify variation, dependency boundaries, or concrete testing needs. |
| "Using dependency injection makes code automatically maintainable." | Complex wiring; conditions selecting implementations are hard to find. | Check whether the contract is meaningful and configuration is easy to trace. |
| "Keeping the method signature preserves the contract." | Units, result semantics, or error cases can silently change. | Document semantics, invariants, and test at the boundary. |
| "Hide all details in one generic class." | Class accumulates too many conditions, optional flags, and responsibilities. | Draw boundaries by reasons to change; split when genuinely distinct behavior groups exist. |
| "Once refactored, the new policy is correct." | Well-organized code can still have wrong fee rules. | Confirm requirements and test boundary cases of the implementation. |
| "Having an interface makes swapping providers effortless." | State guarantees, timeouts, or data semantics may differ. | Verify behavioral equivalence before promising interchangeability. |

**The core trade-off** is between isolating change and the complexity of an abstraction layer. A small application with one rarely changing policy can use a concrete class, centralize rules, and test thoroughly. Once multiple variants appear or multiple consumers depend on the same capability, a separate contract begins paying off.

Base decisions on **volatility, modification cost, and business risk**, not on the count of interfaces or architectural layers.

## 10. How to Apply During Design Review

Before adding an abstraction or splitting a class, you can use this workflow:

1. **Record stable behavior:** what result does the caller need; which validity conditions and error rules must hold?
2. **List reasons to change:** do price thresholds, partners, configuration, storage mechanisms, or data models change independently of one another?
3. **Name the contract after the consumer's need:** prefer `ShippingFeePolicy.feeVnd(request)` over names exposing campaign or vendor details.
4. **Keep variants within the right boundary:** do not scatter the same decision across callers; do not push unrelated responsibilities into the policy class.
5. **Place wiring decisions clearly:** choosing implementations by environment/campaign should be traceable and testable.
6. **Write tests on both sides:** test contract invariants, individual implementation rules, and confirm the application wires the right implementation.
7. **Test a realistic hypothetical change:** e.g., changing the threshold from 500,000 to 350,000 VND. See how far edits spread, whether names remain accurate, and whether complex configuration arises.

If a change only edits the decision owner and its related tests while the contract retains its meaning, the boundary is working. If edits still spread everywhere, check whether the contract leaks details, rules are duplicated, or responsibilities are misplaced.

## 11. Self-Check

**Question 1.** A controller calls `new CampaignShippingFeePolicy()` in three places and reads campaign thresholds directly before returning responses. Which decisions are leaking outside the boundary?

**Question 2.** If `ShippingFeePolicy.feeVnd` returns **VND** in one implementation yet **thousands of VND** in another, both still compile. Why is the contract broken?

**Question 3.** A team has a single short, stable fee calculation function with only one caller. Should they create four classes to "prepare for every future"?

**Question 4.** When a new policy requires knowing the delivery province/city, should you secretly use a global variable to leave `ShippingRequest` untouched?

**Question 5.** What can testing `CheckoutService` with a fake policy verify? What evidence is still missing to trust that the real deployment charges accurately?

**Hints:** (1) Implementation selection and fee thresholds sit outside the policy class; centralize decisions and wiring in the appropriate place. (2) Currency unit semantics are part of the contract; successful compilation does not prove behavioral compatibility. (3) Probably not; abstraction cost can exceed benefit without clear variation or risk. (4) No; the requirement changed so update the contract transparently and update callers. (5) The fake verifies the order total depends properly on the policy output; you still must test concrete implementations, boundary cases, and policy selection configuration in the application.

## 12. Key Takeaways

**Hiding volatile decisions behind stable contracts** is a way of organizing code around **reasons to change**. Consumers know only a meaningful capability and its guarantees; thresholds, algorithms, partners, or storage details reside where maintenance responsibility belongs. This design reduces ripple effects and allows piecewise verification, yet only has value when contracts express business logic accurately, implementations truly honor contracts, and abstraction levels fit the context. Code quality improves when developers can **find the right place to edit, understand impact, and change safely**.
