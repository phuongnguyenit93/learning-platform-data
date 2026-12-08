# Knowledge Duplicated Across Multiple Places That Must Change Together

## Learning Objectives

After this lesson, you can:

1. Recognize the **knowledge duplication code smell**: the same rule, assumption, or decision is represented in multiple places and must be updated in sync when its meaning changes.
2. Distinguish **knowledge duplication** from **accidental code duplication**; understand why two identical code snippets do not always need merging, while two syntactically different snippets can still duplicate the same knowledge.
3. Analyze the consequences of missing a spot during an edit, including **behavioral drift**, **boundary bugs**, **change amplification**, and **shotgun surgery**.
4. Design a clear **source of rule ownership** in Java using data types, policies, and tests to reduce inconsistency risk.
5. Choose strategies to handle knowledge duplication across controllers, background jobs, reports, multiple services, and clients without breaking security requirements, historical data, or deployment boundaries.
6. Avoid creating premature abstractions that force different concepts to share a model merely because they currently share a number or formula.

In the **CODE_QUALITY_FUNDAMENTALS** module, source code quality is evaluated by its ability to be **reliable, understandable, and easy to change**. In the **Code Smells** chapter, "knowledge duplicated across multiple places that must change together" is a sign that an important decision lacks a clear owner. When the rule changes, developers must find and update multiple copies; missing one copy can cause the system to produce conflicting results.

This is not a rule saying "any two identical lines are wrong." **What matters is having one shared piece of knowledge or reason to change that is maintained separately in multiple places.**

## 1. What Is Knowledge Duplication?

Imagine a retail system with a rule:

> For an active order, if the merchandise subtotal is **500,000 VND or more**, shipping fee is **0 VND**; if lower, the fee is **30,000 VND**. Cancelled orders incur no shipping fee.

One rule, yet it may appear in multiple components:

- **Order preview screen** calculates the fee to display to the customer.
- **Checkout service** calculates the fee when confirming the order.
- **Order import job** creates orders from an external source.
- **Invoice generation task** reads and presents the shipping fee.
- **Revenue report** aggregates collected fees.

If each component **re-implements the rule itself**, then when the threshold changes from 500,000 to 700,000 VND, multiple places may need editing. If only checkout is updated, the preview screen still advertises free shipping at the old threshold. Even before a policy change, one place might use **>** while another uses **>=**, causing a discrepancy right at 500,000 VND.

Two key manifestations are:

1. **One business decision exists in multiple copies**: thresholds, formulas, scope of application, and boundary cases.
2. **Copies must change simultaneously when that decision changes**: otherwise outputs or behaviors conflict.

Duplicated knowledge can be **numbers**, **formulas**, **condition sets**, **state meanings**, **data transformation logic**, **error rules**, **protocol contracts**, or **assumptions about permissions and data sources**.

### Examples of Knowledge Duplication Forms

| Shared Knowledge | Where Copies Can Appear | Bugs Likely When Changing |
| --- | --- | --- |
| Free-shipping threshold | Controller, service, import job | Quoted value differs from actually charged value |
| Discount and rounding formula | Checkout, invoice, reconciliation job | Money discrepancies across channels |
| Order states allowed to cancel | API, mobile app, background worker | One channel allows cancellation, another rejects it |
| Definition of "successfully paid order" | Event consumer, report, dashboard | Wrong status aggregation or double counting |
| An event schema | Producer, consumer, import script | Deserialization errors or misinterpreting fields |
| Product code interpretation | Web, warehouse import job, POS adapter | Same SKU interpreted as two products |
| Error codes and when they apply | API, SDK, documentation | Clients handle errors wrongly or display wrong messages |
| Pagination/data-limit formula | API, export, reporting | Inconsistent result ordering and counts |

All these cases warrant investigation, yet **do not automatically lead to the same refactoring**. Business rules may go into a domain policy; communication schemas may be managed via versioned contracts; historical report data may need finalized values rather than recalculating.

## 2. "Don't Repeat Yourself" Is About Knowledge, Not Just Lines of Code

The **DRY (Don't Repeat Yourself)** principle is often interpreted as "every identical piece of code must be merged." That interpretation is too narrow.

What needs reducing is **multiple independent places representing one piece of knowledge that shares one reason to change**.

Compare:

~~~java
// Function A: free-shipping threshold.
boolean freeShipping =
        subtotalVnd.compareTo(new BigDecimal("500000")) >= 0;

// Function B: loyalty member bonus condition.
boolean receivesLoyaltyBonus =
        loyaltySpendingVnd.compareTo(new BigDecimal("500000")) >= 0;
~~~

Both snippets have identical structure and the same number **500000**, yet may be **two independent rules**:
- The shipping fee threshold belongs to logistics.
- The bonus threshold belongs to loyalty.

If both are put into a single constant **GLOBAL_THRESHOLD_VND**, a change in shipping policy risks altering the loyalty policy. This merge **increases coupling**, even though it reduces repeated digits.

Conversely, two snippets can look very different yet still duplicate the same rule:

~~~java
// One place uses BigDecimal.compareTo.
boolean eligibleAtCheckout =
        subtotalVnd.compareTo(new BigDecimal("500000")) >= 0;

// Another place uses primitive long.
boolean eligibleInImportJob = subtotalInVnd >= 500_000L;
~~~

These may be two expressions of **the exact same free-shipping decision**. A tool checking only identical code lines may miss this knowledge duplication.

### Central Question: "Do They Change for the Same Reason?"

When spotting two similar or related snippets, ask:

1. **Same business owner?** For example, both defined by the shipping team.
2. **Same meaning?** Do both decide the shipping fee of an active order, or does one decide something else?
3. **When the rule changes, must both change?** Or can they evolve independently?
4. **Must boundary cases match?** Same threshold, rounding method, and exclusion conditions?
5. **Do inputs share the same contract?** Same units, effective time, and status?
6. **If one place is updated without the other, does behavior break?**

**If they share a reason to change and must stay synchronized**, that is a strong sign of knowledge duplication. **If they only share syntax while ownership and reasons to change differ**, merging can be a poor choice.

## 3. Signs to Spot in a Codebase

This code smell does not always take an obvious "copy-paste" form. Common signs include:

- The same business number appears repeatedly under different names.
- When changing a policy, a pull request must modify controller, service, job, and report.
- A bug appears in only one channel because channels handling the same domain use different conditions.
- Methods named **calculate...**, **validate...**, **isEligible...** contain equivalent logic written separately.
- Renaming a JSON field requires manually updating multiple mappers, docs, and clients together.
- Unit tests only check each copy individually, with no test proving both paths use the same contract.
- Developers have to ask "which value is the canonical one?".
- A change comes with instructions like "remember to update three other places too" without automated enforcement.
- The same state is encoded inconsistently across strings, booleans, or integers.
- Independent parts assume a shared calculation while nobody owns the official definition.

### Change Amplification and Shotgun Surgery

**Change amplification** describes a situation where **a small requirement change causes edits in many places**. If changing a shipping threshold forces editing ten functions, the edit scope may be disproportionate to the knowledge scope.

**Shotgun surgery** is a related code smell: when adjusting a single responsibility, you have to "shoot" changes into many different classes/files. Not every shotgun surgery comes from knowledge duplication, but duplicated rules are a common cause.

Common consequences:
- **Inconsistency:** one place uses the new rule while another still uses the old rule.
- **Regression risk:** fixing one copy breaks a boundary case that another copy handled properly.
- **Review cost:** reviewers must cross-check multiple spots to ensure they truly match.
- **Harder investigation:** the same input yields different results depending on the execution path.
- **Slower change velocity:** every new requirement needs wide propagation analysis.

However, **editing many files together is not automatically a design flaw**. An intentional API change can require updating producer, consumer, migration, docs, and tests. The goal is reducing **duplicated decisions maintained independently**, not forcing every change into one file.

## 4. Java Before Example: Same Rule, Two Outcomes

Suppose a system has two fee-calculation paths:

~~~java
import java.math.BigDecimal;

// Illustrative code with knowledge duplication.
final class ShippingPreview {
    BigDecimal fee(BigDecimal subtotalVnd) {
        // BUG: free only when strictly greater than threshold.
        return subtotalVnd.compareTo(new BigDecimal("500000")) > 0
                ? BigDecimal.ZERO
                : new BigDecimal("30000");
    }
}

final class ShippingConfirmation {
    BigDecimal fee(BigDecimal subtotalVnd) {
        // Matches contract: exact threshold also gets free shipping.
        return subtotalVnd.compareTo(new BigDecimal("500000")) >= 0
                ? BigDecimal.ZERO
                : new BigDecimal("30000");
    }
}
~~~

At **500000**, one side quotes **30000** while the other charges **0**.

This is not merely a **>** typo; the **structural cause** is that two components maintain their own copy of the same rule. Even if **>** is fixed to **>=** today, next time the policy changes, drift risk remains.

### Why Adding Only a Comment Is Not Enough

One could add a comment: "Don't forget to update preview when changing policy." Yet a comment:
- Is not compiled or executed.
- Can become stale as code changes.
- Does not stop a new worker from applying the wrong rule.
- Shifts synchronization responsibility onto human memory.

Comments explaining **business rationale** remain helpful, but do not replace **a single rule owner** and **contract tests**.

## 5. Identify Rule Ownership Before Refactoring

Before creating a shared utility class, identify the **knowledge owner**.

For the shipping example:
- **ShippingFeePolicy** owns deciding shipping fees for valid inputs.
- **OrderPreviewService** uses the policy to show an estimated fee.
- **CheckoutService** uses the policy to calculate and **finalize** the fee when confirming an order.
- **InvoiceService** reads the **finalized fee stored on the order** to render history, rather than recalculating with today's active policy by default.
- **ReportingService** aggregates actual collected fees under accounting contracts, rather than re-applying a quoting formula.

The subtle point: **not every place that once had a similar formula should call that formula at every point in time**. Some places need **a policy decision at order creation time**; others need to **display a persisted historical result**. Applying "absolute DRY" by making old invoices call the latest policy could cause users to see past invoices change after the company raises its threshold.

### Responsibility Diagram

~~~mermaid
flowchart TD
    A[OrderPreviewService] --> P[ShippingFeePolicy]
    B[CheckoutService] --> P
    P --> D[ShippingFeeDecision: fee + policyVersion]
    B --> E[Persist finalized fee and version]
    E --> F[InvoiceService]
    E --> G[ReportingService]
    F --> H[Historical invoice]
    G --> I[Report]
~~~

A **single source of rule ownership** does not mean every data representation lives in one class. Components with different responsibilities still exist; they just **do not rewrite the same policy when making decisions**.

## 6. Java 17 Example: Putting Knowledge Into a Policy with a Clear Contract

We use a self-contained example with hypothetical rules:

1. Currency is VND, passed as a non-negative **BigDecimal** with no fractional part under this lesson's convention.
2. Orders in state **CANCELLED** incur no shipping fee.
3. **ACTIVE** orders with **subtotalVnd of 500,000 or more** get free shipping.
4. ACTIVE orders below the threshold incur a **30,000 VND** fee.
5. The result carries **policyVersion** to identify which policy version was used.

This is an illustrative policy, not a standard applicable to every system. In real products, clarify fees, taxes, refunds, effective dates, and potential multi-currency support.

### 6.1. Data Types Expressing the Contract

~~~java
import java.math.BigDecimal;
import java.util.Objects;

enum OrderState {
    ACTIVE,
    CANCELLED
}

record ShippingContext(
        BigDecimal subtotalVnd,
        OrderState state) {

    ShippingContext {
        Objects.requireNonNull(subtotalVnd, "subtotalVnd");
        Objects.requireNonNull(state, "state");
        if (subtotalVnd.signum() < 0
                || subtotalVnd.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must be a non-negative whole VND amount");
        }
    }
}

record ShippingFeeDecision(
        BigDecimal feeVnd,
        String policyVersion) {

    ShippingFeeDecision {
        Objects.requireNonNull(feeVnd, "feeVnd");
        Objects.requireNonNull(policyVersion, "policyVersion");
        if (feeVnd.signum() < 0 || policyVersion.isBlank()) {
            throw new IllegalArgumentException("invalid fee decision");
        }
    }
}

final class ShippingFeePolicy {
    static final String VERSION = "SHIPPING_FEE_V1";

    private static final BigDecimal FREE_SHIPPING_THRESHOLD_VND =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE_VND =
            new BigDecimal("30000");

    ShippingFeeDecision decide(ShippingContext context) {
        Objects.requireNonNull(context, "context");

        BigDecimal feeVnd;
        if (context.state() == OrderState.CANCELLED) {
            feeVnd = BigDecimal.ZERO;
        } else if (context.subtotalVnd()
                .compareTo(FREE_SHIPPING_THRESHOLD_VND) >= 0) {
            feeVnd = BigDecimal.ZERO;
        } else {
            feeVnd = STANDARD_FEE_VND;
        }

        return new ShippingFeeDecision(feeVnd, VERSION);
    }
}
~~~

**Improvements:**

- Threshold, standard fee, state condition, and boundary behavior live in **one rule owner**.
- Names **subtotalVnd**, **FREE_SHIPPING_THRESHOLD_VND**, and **STANDARD_FEE_VND** convey **meaning and unit**, avoiding confusion with unrelated numbers of the same value.
- **ShippingContext** rejects negative values or values violating the whole-VND convention, instead of letting each caller validate in its own way.
- **ShippingFeeDecision** separates the **fee calculation result** from the **input**; carries a version to support auditability later.
- **decide(...)** is pure computation: it does not read price tables, make HTTP calls, or write to a database. This makes focused testing easy.

The code above uses package-private types to fit easily in a single example. In a real codebase, organize packages and visibility according to module boundaries. **Record** requires Java 16 or newer and is supported in Java 17.

### 6.2. Two Flows Using the Same Policy

~~~java
import java.math.BigDecimal;
import java.util.Objects;

final class OrderPreviewService {
    private final ShippingFeePolicy feePolicy;

    OrderPreviewService(ShippingFeePolicy feePolicy) {
        this.feePolicy = Objects.requireNonNull(feePolicy);
    }

    ShippingFeeDecision preview(BigDecimal subtotalVnd) {
        return feePolicy.decide(
                new ShippingContext(subtotalVnd, OrderState.ACTIVE));
    }
}

final class CheckoutService {
    private final ShippingFeePolicy feePolicy;

    CheckoutService(ShippingFeePolicy feePolicy) {
        this.feePolicy = Objects.requireNonNull(feePolicy);
    }

    ShippingFeeDecision confirmShipping(BigDecimal subtotalVnd) {
        // In a real product, this result must be persisted on the order
        // within an appropriate transaction/storage contract.
        return feePolicy.decide(
                new ShippingContext(subtotalVnd, OrderState.ACTIVE));
    }
}
~~~

Both components depend on **the same decision source**. If the threshold changes, logic in **ShippingFeePolicy** changes; the two flows themselves keep no separate copies.

The example does not mean simply passing the same instance suffices in every system. If preview and checkout run on **two different software versions** or if the policy updates between those two moments, results can still differ. Clarify the contract: preview may be an estimate, while checkout must use the policy active at confirmation time and surface changes when needed.

### 6.3. Historical Invoices Need a Different Kind of Knowledge

Once an order is confirmed, the fee must be stored alongside transaction data per the contract. Afterward, invoices should read the **finalized fee**, rather than applying a new policy.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record ConfirmedShippingCharge(
        String orderId,
        BigDecimal chargedFeeVnd,
        String policyVersion) {

    ConfirmedShippingCharge {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(chargedFeeVnd, "chargedFeeVnd");
        Objects.requireNonNull(policyVersion, "policyVersion");
        if (orderId.isBlank()
                || policyVersion.isBlank()
                || chargedFeeVnd.signum() < 0) {
            throw new IllegalArgumentException("invalid charge");
        }
    }
}

final class InvoiceFormatter {
    String shippingLine(ConfirmedShippingCharge charge) {
        Objects.requireNonNull(charge, "charge");
        return "Shipping fee: "
                + charge.chargedFeeVnd().toPlainString()
                + " VND";
    }
}
~~~

**InvoiceFormatter** does not duplicate the free-shipping rule: it merely formats a **persisted historical value**. If the threshold changes tomorrow, yesterday's invoice keeps its original value.

This is a key distinction when spotting the code smell: **reusing a decision at calculation time** differs from **recalculating a finalized result at read time**. Merging everything into one policy must not break historical contracts.

## 7. Testing the Shared Policy and Its Call Paths

Consolidating the rule in one place lets tests focus on boundary cases and protect the policy contract.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        var result = policy.decide(new ShippingContext(
                new BigDecimal("499999"), OrderState.ACTIVE));

        assertEquals(new BigDecimal("30000"), result.feeVnd());
        assertEquals("SHIPPING_FEE_V1", result.policyVersion());
    }

    @Test
    void freeShippingAtExactThreshold() {
        var result = policy.decide(new ShippingContext(
                new BigDecimal("500000"), OrderState.ACTIVE));

        assertEquals(BigDecimal.ZERO, result.feeVnd());
    }

    @Test
    void freeShippingAboveThreshold() {
        var result = policy.decide(new ShippingContext(
                new BigDecimal("500001"), OrderState.ACTIVE));

        assertEquals(BigDecimal.ZERO, result.feeVnd());
    }

    @Test
    void cancelledOrderHasNoShippingCharge() {
        var result = policy.decide(new ShippingContext(
                new BigDecimal("100000"), OrderState.CANCELLED));

        assertEquals(BigDecimal.ZERO, result.feeVnd());
    }

    @Test
    void rejectsInvalidInput() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingContext(
                        new BigDecimal("-1"), OrderState.ACTIVE));
    }
}
~~~

The expected values **30000** and **0** in tests come from **an independently stated business contract**, not by calling the policy itself to generate expected values. Writing:

~~~java
// Low-value test: expected and actual both come from the logic under test.
BigDecimal expected = policy.decide(context).feeVnd();
BigDecimal actual = policy.decide(context).feeVnd();
assertEquals(expected, actual);
~~~

essentially compares a computation with itself. To catch **>** vs **>=** bugs, expected values must come from confirmed rules or an independent example table.

### Tests Protecting Call Paths, Not Just the Policy

Beyond policy tests, test that key entry points **actually use the right policy** rather than accidentally keeping their own logic:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingEntryPointsTest {
    @Test
    void previewAndCheckoutApplyTheSameCurrentPolicy() {
        var feePolicy = new ShippingFeePolicy();
        var preview = new OrderPreviewService(feePolicy);
        var checkout = new CheckoutService(feePolicy);
        BigDecimal threshold = new BigDecimal("500000");

        assertEquals(
                BigDecimal.ZERO,
                preview.preview(threshold).feeVnd());

        assertEquals(
                BigDecimal.ZERO,
                checkout.confirmShipping(threshold).feeVnd());
    }

    @Test
    void invoiceDisplaysPersistedChargeInsteadOfRecalculating() {
        var historical = new ConfirmedShippingCharge(
                "O-001", new BigDecimal("30000"), "SHIPPING_FEE_V0");

        String line = new InvoiceFormatter().shippingLine(historical);

        assertEquals("Shipping fee: 30000 VND", line);
    }
}
~~~

The first test is **a unit-test example for small flows**. In multi-module or multi-service applications, **integration/contract tests** are also needed to verify dependency injection wiring, policy versions, serialization, and persisted data. The invoice test uses a hypothetical old version (**SHIPPING_FEE_V0**) to illustrate the requirement: **do not automatically recalculate history using the current policy**.

**Note:** In the example, CheckoutService does not yet actually persist fees, manage transactions, or confirm payment. An in-memory test does not prove those steps work properly in a database or under concurrent requests.

## 8. When Is Duplicate Code Not Duplicated Knowledge?

Two similar-looking functions may be solving **two independent rules**. Merging them prematurely creates the wrong abstraction.

### 8.1. Same Calculation, Different Meaning

~~~java
BigDecimal shippingDiscount =
        shippingSubtotal.multiply(new BigDecimal("0.10"));

BigDecimal loyaltyBonus =
        loyaltySpending.multiply(new BigDecimal("0.10"));
~~~

Both multiply by **0.10**, yet the two rates can change independently. Do not create:

~~~java
// Potentially wrong design example: merging two policies into one constant.
static final BigDecimal UNIVERSAL_RATE = new BigDecimal("0.10");
~~~

You can share a percentage utility **if genuinely needed** and if it describes only a **stable mathematical operation** without carrying one policy's business assumptions.

Example:

~~~java
static BigDecimal percentageOf(
        BigDecimal base, BigDecimal rate) {
    return base.multiply(rate);
}
~~~

Even this utility function does not resolve **currency units**, **rounding**, or **valid rate ranges** on its own. If the operation is one line containing no substantial knowledge, adding a helper may bring no value.

### 8.2. Two Similar Validations Protecting Two Boundaries

A web form may validate quantity **from 1 to 100** for immediate feedback; the backend also validates to protect the system against invalid requests.

There are two distinct needs:
- **Client validation:** input experience.
- **Server validation:** trust boundary and business invariants.

Do not delete server validation because "frontend already checks", nor necessarily delete frontend validation to avoid duplication. What needs reducing is **two inconsistent definitions of the same contract**. Publish a clear schema/contract, generate suitable validations, or use contract tests to catch drift.

Here **checking in multiple places can be intentional**, while **the definition of limits and semantics** should still have an identified owner.

### 8.3. Intentionally Duplicated Data

The following cases can be sound design decisions:
- **Caching** data to reduce latency.
- **Read model/denormalization** to optimize queries.
- **Snapshots** of finalized prices and taxes on orders.
- **Events** carrying needed data for consumers.
- **Database replicas** serving reads.

These duplicate **data values**, not necessarily **knowledge requiring edits in multiple places**. However, you must define contracts for **source of truth, update timing, consistency, reconciliation, and history**. Otherwise, data replication can also cause diverging results.

### 8.4. Two Tests Describing One Rule

A unit test verifies a fee formula at the policy layer, while an integration test verifies the API returns the same fee over HTTP. They share the same business expectation yet test **two different risks**: in-memory logic versus framework wiring and communication contracts.

Do not merge every test just to avoid repeating assertions. **Repeating scenarios across test layers can be intentional**, provided each test has a clear target.

## 9. How to Distinguish "Same Reason to Change" from "Coincidental Similarity"

A practical approach is building a **knowledge map**:

| Question | Rule A | Rule B |
| --- | --- | --- |
| Business name | Free shipping | Loyalty customer bonus |
| Decision owner | Shipping policy | Loyalty policy |
| Input data | Active order subtotal | Cumulative customer spend |
| Current value | Threshold 500,000 | Threshold 500,000 |
| Boundary case | Equal to threshold is free | Depends on loyalty policy |
| Reason for change | Delivery policy changes | Membership benefit changes |
| Forced to change simultaneously? | No | No |

Even though both thresholds match today, they **should not share one policy constant**. One day shipping policy may change to 700,000 while loyalty stays at 500,000.

Conversely, if **Preview Service** and **Checkout Service** both calculate the same **shipping fee at order confirmation time**, both share the same owner, threshold, and boundary behavior. They are strong candidates to share one decision source.

### Duplication Can Be Hidden by Different Names

For example:
- **MIN_CART_VALUE** in checkout.
- **FREE_DELIVERY_LIMIT** in frontend.
- **SHIPPING_PROMOTION_THRESHOLD** in a job.
- **500000** hardcoded directly in a reporting SQL query.

Different names do not necessarily represent four different concepts. When investigating, do not just "find all 500000"; trace the **rule, timing, and owner** at each location.

## 10. Principles for Choosing an Abstraction to Eliminate Knowledge Duplication

A good abstraction clarifies **what is shared** and **what is allowed to vary**.

### 10.1. Share the Rule, Not Every Operation

If two places compute the same delivery policy, put the **rule** into a clearly named policy. There is no need to force both flows to share identical UI, logging, transactions, and HTTP responses.

Example:
- **ShippingFeePolicy** produces **ShippingFeeDecision**.
- **Preview Service** is responsible for displaying estimated fees.
- **Checkout Service** is responsible for finalizing and recording decisions.
- **Invoice Service** is responsible for presenting historical data.

These classes **can differ in orchestration** without being considered "knowledge duplication", because they have distinct reasons to change.

### 10.2. Place Abstractions in the Right Domain

A class named **CommonUtils**, **RuleHelper**, or **GlobalConstants** quickly accumulates unrelated things. When many modules depend on a single "utility bag", one small edit can have wide blast radius.

Names like **ShippingFeePolicy**, **OrderStateTransitions**, or **DiscountRoundingPolicy** clearly state owner and contract. Related policies can share a domain package, yet should not become a "warehouse for all constants".

### 10.3. Choose an Interface When Real Substitutability Exists

A **ShippingFeePolicy interface** is useful when there actually are multiple policies by region, country, customer type, or effective period and callers must swap them under one contract.

If there is currently only one rule and no variants, a concrete class like the example may suffice. Building **RuleEngine<T, U>**, factories, registries, and multiple adapters up front just to replace one conditional can make the system **more complex than the original duplication**.

### 10.4. Time Abstraction Extraction Thoughtfully

**AHA (Avoid Hasty Abstractions)** reminds us that when it is not yet clear whether two snippets share a reason to change, it is sometimes better to **tolerate temporary similarity** rather than merge prematurely into the wrong model.

Observe the two snippets across a few real changes:
- Are they repeatedly edited together?
- Do boundary cases converge?
- Is there a shared owner?
- If merged, do callers become easier to understand?

There is no always-right "rule of three". A duplicate copy of a critical money-calculation rule across two payment paths may need immediate consolidation; three harmless addition expressions with different meanings should still stay separate.

## 11. Difference Between Sharing Code and Sharing Knowledge Across Multiple Services

In a monolith, callers can invoke the same policy class. When preview, checkout, and reporting reside in independently deployed services, the problem becomes more complex.

### Option A: Share a Versioned Library

A shared module holds the policy and services depend on it.

**Benefits:**
- Logic is maintained in one source location.
- Shared policy unit tests can run directly.
- Calculation needs no network request per invocation.

**Trade-offs:**
- Services can still run **different library versions**.
- Requires release planning, compatibility, and version upgrades.
- Risk of pulling in too many shared dependencies, coupling services together.
- Logic may need dynamic data or configuration outside the library, which code sharing alone cannot solve.

### Option B: An Authoritative Decision Service

A dedicated service receives valid data and returns fee decisions.

**Benefits:**
- Centralizes operational rule ownership and the active version.
- Callers do not implement the formula themselves.
- Permissions, configuration, auditing, and versioning can be managed centrally.

**Trade-offs:**
- Adds network latency, timeouts, dependency failures, and load limits.
- If the service is unavailable, multiple flows may be impacted.
- Requires defining caching, retries, idempotency, and response contracts.
- Must ensure decisions align with the right data and **effective timestamp**.

### Option C: Shared Contract/Schema with Verified Separate Implementations

For checks across **client** and **server**, not everywhere needs to run the same Java code. You can maintain:
- Published schema definitions and constraints.
- Contract examples and **contract tests** for consumer/provider.
- Code generated from schemas where appropriate.
- Version documentation and compatibility policies.

Limitation: code generation does not prove **dynamic business rules** like actual balance, permissions, or reservation availability. Nor do contract tests replace integration tests for real dependencies.

### Choosing a Solution by Knowledge Nature

| Knowledge Type | Common Ownership Direction | Points to Watch |
| --- | --- | --- |
| Pure formula, few external deps | Domain module or versioned library | Release versions and maintain compatibility |
| Rules with dynamic config or centralized data | Authoritative service | Availability, latency, decision snapshots |
| Communication API/schema | Versioned contract/schema, codegen, and tests | Producer/consumer deploy on independent cycles |
| UI value validation | Client validation + boundary-protecting server validation | Sync definitions, never drop server checks |
| Historical transaction values | Snapshot finalized at write time | Do not recalculate using new policies |
| Aggregate reporting | Owned, versioned metric definitions | Time windows, states, sources, and reconciliation |

There is no "move everything to a common module" rule that always works. **Knowledge ownership** must be clear, while distribution mechanism can vary by architecture.

## 12. Versioned Rules: When Policies Change Over Time

Suppose the free-shipping threshold rises from 500,000 to 700,000 VND on December 1.

Two distinct questions arise:

1. Which threshold applies to orders created **after the effective time**?
2. Which fee should an invoice show for an order confirmed **before the effective time**?

If the system merely edits a constant in a library without considering time, viewing an old order again could produce a different result.

A versioned or effective-dated policy helps:
- Select the rule at decision time.
- Save the finalized decision on the order.
- Reproduce or reconcile historical results if sufficient source data remains.
- Distinguish behavior differing **because policy changed** from behavior differing **because code drifted**.

**Note:** A version label like **SHIPPING_FEE_V1** is metadata, not a guarantee of correctness. If policy content changes while keeping the same version string, traceability still breaks. When versions have legal, accounting, or audit significance, proper lifecycle governance and reliable data are required.

### Do Not Rewrite History by Syncing Every Copy to the New Policy

Some copies of amounts or thresholds are **facts at a past point in time**. They may intentionally remain unchanged:
- Orders storing finalized fees.
- Invoices storing issued amounts.
- Events recording what occurred and which rule version applied.
- Published reports using time-bound snapshots.

That data needs **traceability and reconciliation**, not updating to "match current configuration".

## 13. Knowledge Duplication in Validation and Security

Rules like **quantity from 1 to 100**, **non-blank SKU**, or **specific order ID format** may be declared in DTOs, domain models, database constraints, and clients.

Should some be removed to avoid duplication?

**It is not that simple.** Multiple layers must guard against different threats:

| Layer | Purpose | Can It Have Repeated Expression? |
| --- | --- | --- |
| Client form | Help users fix input immediately | Yes, though not the final trust source |
| API validation | Reject schema/range-violating requests | Yes, keep contract clear |
| Domain constructor | Prevent creating invalid domain state from any entry point | Yes, because jobs/consumers may bypass controllers |
| Database constraint | Protect data when multiple processes and write paths access it | Yes, due to storage/concurrency risks |
| Contract/schema | Publish requirements for integrators | Yes, should be a version-managed source description |

Here, "DRY" does not mean keeping checks only in the frontend and deleting everywhere else. **Defense at multiple boundaries is intentional**. What must be prevented is those layers **contradicting each other's contracts** or using hard-to-maintain magic values.

For instance, if the API allows quantity 1–100 while the database rejects anything over 50, determine the true business constraint and align models, validation, and migrations. The goal is **unifying knowledge**, not deleting independent safeguards.

### Do Not Share Overly Broad Policies

Another mistake is creating **ValidationUtils.isSafeString(...)** and applying it to SKUs, person names, notes, and passwords. Those fields have different valid domains. Sharing one "safety filter" can reject valid input or miss vulnerabilities at the point of use.

In particular, input validation **does not replace**:
- PreparedStatement for SQL.
- Context-aware HTML output encoding.
- Authorization checks by **caller + action + resource**.
- Access policies for URLs, file paths, or external systems.

A proper abstraction must protect **the same contract**, not merely accept the same `String` type.

## 14. Knowledge Duplication in Reports and Data Queries

Hard-to-spot bugs often hide not in similar Java methods, but in **metric definitions** written multiple times.

Suppose the business defines:

> Daily net revenue = total amount of transactions completed on that day, minus refunds recorded on that day, in the reporting timezone.

Yet the system has:
- Dashboard SQL grouping by **created_at**.
- Background job grouping by **paid_at**.
- Aggregation API omitting refunds.
- CSV report using UTC while the UI uses Asia/Ho_Chi_Minh.

Those SQL queries may look completely different syntactically while **trying to express the same knowledge**. Without an owned, tested definition, policy updates cause metrics to diverge.

### What Should Be Defined?

- **Metric name and meaning**: what "net revenue" includes.
- **Valid states**: how PAID, COMPLETED, REFUNDED are counted.
- **Time axis**: event time vs processing time; timezone and day boundaries.
- **Formula**: treatment of discounts, taxes, shipping, refunds, and rounding.
- **Data source**: base tables, replicated data, or which snapshots.
- **Definition version**: how old reports compare to new ones when rules change.
- **Reconciliation test suite**: the same set of business scenarios produces the same numbers across valid implementation paths.

One direction is building a centrally managed **semantic layer** or reporting data model. Yet a large platform is not always needed; for smaller systems, a versioned SQL definition and reconciliation test suite may suffice.

**Note:** Reports with different purposes may genuinely need different formulas, e.g. *accounting revenue* vs *gross created orders*. Do not merge them merely because both have a column named **revenue**.

## 15. Detecting Knowledge Duplication with Tools: Capabilities and Limits

Static analysis tools, code search, and change history can help spot duplication signals, but do not replace domain understanding.

### 15.1. Duplicate Code Detection

Tools may report:
- **Type-1 clone:** nearly identical snippets differing only in whitespace or comments.
- **Type-2 clone:** identical structure with renamed variables, literals, or equivalent types depending on the tool.
- **Type-3 clone:** similar snippets with added, removed, or edited statements.
- **Type-4 semantic clone:** code performing equivalent behavior with very different structure; automated detection is much harder.

This is a common classification, **not a guarantee that every tool supports all four types**. No syntactic similarity scanner by itself proves two rules share the same owner and reason to change.

### 15.2. Searching for Literals and Domain-Meaningful Names

Searching for **500000**, **FREE_SHIPPING**, **isEligible**, **discount**, **rounding** can reveal where rules live.

Yet literal searches also match:
- Numbers from unrelated policies that happen to be equal.
- Values in test fixtures.
- Finalized values in historical data.
- Thresholds unrelated to shipping.
- Example data in documentation.

After searching, **classify by meaning**. Do not replace every matching literal with the same constant.

### 15.3. Analyzing Co-Change History

If two files are often edited together in commits for a single policy, that is a signal to investigate **co-change**. However, files changing together do not prove they hold the same knowledge: a feature can naturally require editing API, UI, tests, and docs.

Use history to ask:
- Why are these two files always edited together?
- Is there a shared decision owner?
- Does one place routinely get forgotten?
- Would a shared rule source shrink edit scope while keeping right boundaries?

### 15.4. Limitations of "Duplicated Lines" Metrics

Duplicated-line percentage is a **structural signal**, not a complete measure of quality:
- Generated code may repeat heavily and should not be hand-edited.
- Test code may intentionally repeat fixtures for readability.
- Two similar blocks may belong to independent policies.
- A rule duplicated across multiple services/languages may go undetected by a local tool.
- Dangerous bugs can arise from two formulas differing by a single comparison sign.

Therefore, when reviewing smells, **investigate "duplicated knowledge" rather than merely optimizing the duplicated-lines metric**.

## 16. Safe Refactoring Process When Suspecting Knowledge Duplication

A step-by-step process helps avoid premature merging or breaking live behavior.

### Step 1 — Document the Business Decision Independently of Code

Write it in prose or a decision table:
- What are valid inputs?
- Which values and boundary cases are accepted?
- What business exceptions exist?
- From when does the rule take effect?
- Who has authority to change the rule?

Example: "Free shipping if subtotal **>= 500000 VND** for ACTIVE orders; CANCELLED orders incur no fee."

### Step 2 — Locate All Places Expressing the Same Decision

Search relevant controllers, services, workers, reports, SQL, configuration, and clients. Do not read/edit everything without bounds in a small change; this is a principled codebase analysis step, not a mandate to change everything at once.

Create a table:

| Location | Rule Currently Used | Same Contract? |
| --- | --- | --- |
| Preview | Threshold 500,000, uses **>** | Yes, though wrong at exact threshold |
| Checkout | Threshold 500,000, uses **>=** | Yes |
| Historical invoice | Displays persisted fee | Not a new-decision point |
| Loyalty service | Bonus threshold 500,000 | No, different policy |

### Step 3 — Classify: Which Copies Should Merge?

Evaluate **reason to change**, **semantics**, **timing**, and **security/deployment boundaries**. If they only share syntax while differing in contract, keep them separate.

### Step 4 — Choose the Owner and New Contract

For example, **ShippingFeePolicy** takes **ShippingContext** and returns **ShippingFeeDecision**. Name it specifically enough and protect key invariants. Do not build one generic abstraction containing every discount, shipping, and refund rule if they do not share a reason to change.

### Step 5 — Write Tests for Confirmed Behavior

Test at least:
- Below threshold.
- **At** threshold.
- Above threshold.
- Excluded states.
- Invalid inputs.
- All policy-consuming paths yielding the same result at the same point in time.
- Historical invoices/reports not recalculating if required by contract.

If two old copies produced different results, **decide the right business behavior first**, rather than merging toward an arbitrarily chosen copy.

### Step 6 — Migrate Callers One by One to the Shared Source

Proceed via small changes, protecting public APIs and legacy data. Do not simultaneously change storage format, field names, and rules unless necessary. Across multiple services, plan versioning, contracts, and rollout order.

### Step 7 — Remove Duplicated Logic and Verify Integration

Once callers use the new decision source, remove the old logic to avoid two "sources of truth." Verify results across APIs, workers, databases, and critical flows. If a copy remains during a transition period, specify **why it is kept and when it will be removed**.

### Step 8 — Observe After the Change

If the policy affects money or critical workflows, ensure suitable logging/metrics/reconciliation:
- Which version made the decision?
- How many orders received free shipping?
- Are there discrepancies between preview and checkout?
- Are there errors reading historical data?

Do not judge refactoring successful just because lines decreased; the goal is **reducing knowledge-drift risk and cost of change**.

## 17. When Does Merging Cause More Harm Than Duplication?

### 17.1. Wrong Abstraction — Sharing Because Two Snippets Look Alike

A generic function taking lots of flags:

~~~java
// Pattern likely to become a wrong abstraction when rules differ in nature.
BigDecimal calculate(
        BigDecimal amount,
        boolean shipping,
        boolean loyalty,
        boolean refundable,
        int mode) {
    // Each flag opens another set of unrelated conditions.
    throw new UnsupportedOperationException("illustration only");
}
~~~

It may serve multiple callers, yet makes it hard for callers to tell which policy applies. If shipping and loyalty rules have different reasons to change, keeping them separate remains the better choice.

### 17.2. Shared Library Becomes an Organizational Coupling Bottleneck

A **common-library** containing all DTOs, entities, constants, validators, and business rules forces multiple services to upgrade versions together. In that case, trying to avoid code duplication can reduce independent deployability.

Sharing a **small, stable, versioned contract** differs from sharing every internal model. Sometimes **keeping separate adapters** per service protects independence better, provided communication has verified contracts.

### 17.3. Shorter Code That Is Harder to Understand

Merging two clear methods into one generic method with many parameters and callbacks does not automatically make code easier to maintain. Consider:
- How much more configuration must callers understand?
- Does editing branch A affect branch B?
- Is the contract still clear?
- Are tests still easy to write and interpret?
- Is the abstraction named after the domain or merely code shape?

If cognitive cost and coupling rise, **fewer duplicated lines** is not necessarily progress.

### 17.4. Losing Accurate Representation of Historical Differences

A rule active last year differing from today's rule may be **two versions of one policy**. Do not delete the old version when past transactions still need to be reproduced or explained.

Organize versioning, migrations, or snapshots per contract. "Only one authoritative definition" does not mean "only one version may exist now and ever".

## 18. Synthesis Case Study: Inconsistent Order Quantity Limits

An e-commerce application has these components:

1. Web form limits items to a maximum of **100** per line.
2. REST controller uses an annotation allowing up to **100**.
3. Application service only checks quantity **> 0**.
4. Partner order import job allows up to **500** because partners send wholesale orders.
5. Database has an integer **quantity** column and a non-negative constraint.
6. An aggregation batch applies a limit of **200** when splitting delivery batches.

The team plans to "unify all numbers to 100" to apply DRY. Yet they have not checked whether 500 and 200 belong to the same rule.

### Right-Direction Analysis

**Question 1 — Which business rule does each limit belong to?**

- **100** may be the per-line limit for the retail channel.
- **500** may be another valid limit for the wholesale channel.
- **200** may be a shipping-batch size, not an order quantity limit.
- The database constraint **quantity >= 0** is a storage safeguard, not enough to validate channel-specific limits.

If so, the three numbers **do not represent the same knowledge** and should not be replaced by a global **MAX_QUANTITY**.

**Question 2 — Which places must keep the same contract?**

The web form and REST endpoint for **the same retail flow** likely need to agree on the limit of 100. Yet the server must not rely solely on web validation; the application service must enforce retail rules wherever retail orders enter.

The wholesale import job may use another policy, yet must explicitly declare channel type, permissions, and limits per contract.

**Question 3 — How to redesign?**

You could model an **OrderingChannel** or a channel-based **OrderQuantityPolicy**, with tests per channel. Yet if the business only has two independent flows and needs no dynamic configuration, two clearly named concrete policies can also be easier to understand than a generic rule engine.

**Question 4 — What needs testing?**

- Retail: 1, 100 valid; 0, 101 invalid.
- Wholesale: per official limit, e.g. 500 if contract-confirmed.
- Delivery batch: limit 200 applies to **batch size**, not rejecting valid wholesale orders.
- REST and import job cannot bypass invariants or proper authorization.
- Database rejects unacceptable values at the storage layer.

Lesson: **avoid both extremes** — duplicating the same retail rule across unchecked places, and merging limits from different concepts into a single shared constant.

## 19. Practice Exercises

### Exercise 1 — Classify Knowledge Duplication

Identify which cases are likely knowledge duplication and which are merely syntactic similarity:

1. Checkout and preview both calculate shipping fees using the 500,000 VND threshold.
2. Refund policy and shipping fee both multiply by a 10% rate.
3. Frontend and backend both reject negative quantities in the ordering flow.
4. Historical invoices store finalized fees, while checkout computes current fees.
5. Two reports named "revenue" exist, one grouped by payment date, one by order creation date.
6. Controller, service, and job each write their own ACTIVE → CANCELLED state transition table.

**Hint:** (1) and (6) are strong candidates; (2) may just be matching arithmetic; (3) has valid reasons to guard two boundaries yet needs a consistent contract; (4) is two time-distinct responsibilities; (5) requires clarifying metric definitions before concluding.

### Exercise 2 — Find Boundary Bugs

Consider two snippets:

~~~java
boolean inApi(BigDecimal amount) {
    return amount.compareTo(new BigDecimal("500000")) > 0;
}

boolean inJob(BigDecimal amount) {
    return amount.compareTo(new BigDecimal("500000")) >= 0;
}
~~~

Suppose both must follow the rule: "500,000 VND or more." Do the following:
- Name the smallest value where the two functions differ.
- Write three tests for below, at, and above the threshold.
- Propose a rule owner, rather than merely editing one comparison operator.
- Describe how to verify both the API and job actually use the new source.

### Exercise 3 — Should a Global Constant Be Created?

A PR proposes:

~~~java
static final int DEFAULT_LIMIT = 100;
~~~

and uses it for maximum cart items, records per page, and elements per batch. All three currently happen to use 100.

Explain why this may be a **wrong abstraction** and give clearer names/boundaries for each limit. Is there any case where sharing **one genuinely common limit** makes sense?

**Hint:** Analyze owners and reasons to change. Each limit may be tuned independently for different business and performance reasons.

### Exercise 4 — Preserving History When Policy Changes

Starting December 1, the free-shipping threshold rises from 500,000 to 700,000 VND. An order on November 28 finalized a 0 VND fee because subtotal was 550,000 VND.

State:
- Which threshold should checkout use on December 2?
- Which fee should the old invoice display?
- What data or metadata must be persisted to explain the difference?
- Why can calling **current ShippingFeePolicy** to regenerate old invoices be wrong?

### Exercise 5 — Checking Boundaries Across Multiple Services

Services A and B both handle error code **ORDER_NOT_FOUND**. A switches to **ORDER_MISSING**, while B still sends the old code. The mobile app receives two different codes for the same situation.

Propose:
- Ownership of the **error code contract**.
- A versioned and compatible rollout approach.
- Suitable consumer/provider contract tests.
- A controlled transition rather than forcing every service to deploy simultaneously.

### Exercise 6 — Review an Overly Large Rule Engine

A team puts discount checks, shipping fees, order cancellation rights, and API quotas into **GlobalRuleEngine**. Every rule uses **evaluate(String type, Map<String, Object> data)**.

Comment on:
- Do the rules share the same reason to change?
- Are data type and error contracts still clear?
- Do tests still express boundary cases clearly?
- Did coupling increase?
- How could it be split into domain-aligned policies?

**Hint:** Reusing a common execution mechanism may fit some systems, yet should not erase business boundaries or create hard-to-verify configuration.

## 20. Knowledge Self-Check

**Question 1.** If two methods share ten identical lines of Java, must they definitely be merged?

*Answer:* No. Determine whether they share the same semantics and reason to change. Syntactic duplication can be coincidental.

**Question 2.** Can two methods written in different ways yet sharing the same free-shipping threshold still be knowledge duplication?

*Answer:* Yes. If they express the same policy and must change in sync, it is knowledge duplication despite differing syntax.

**Question 3.** Why can a **GLOBAL_THRESHOLD** constant worsen a design?

*Answer:* It can force independent policies to change together merely because they currently use the same number, creating wrong coupling.

**Question 4.** If the frontend already validates quantity, should server validation be deleted to avoid duplication?

*Answer:* No. The server must protect the trust boundary and business invariants. Synchronize contract definitions rather than deleting needed safeguards.

**Question 5.** Why should already-issued invoices not always recalculate fees under the new policy?

*Answer:* Because historical results must reflect the decision finalized at transaction time. Recalculating can alter historical records.

**Question 6.** Does a duplicate-code tool reporting many duplicated lines prove low code quality?

*Answer:* Not yet. It reports a structural signal; inspect ownership, contracts, generated code, tests, and reasons to change.

**Question 7.** After moving a rule into one policy, do callers still need tests?

*Answer:* Yes. Unit tests protect the policy, yet callers can still fail to use it, run an old version, pass wrong data, or map fields wrongly. Boundary tests are needed.

**Question 8.** If two services share one policy library, are they guaranteed to produce identical results?

*Answer:* No. They may run different versions, different configurations, or receive different inputs/timestamps. Manage contracts and deployments.

**Question 9.** When should two similar implementations be kept separate temporarily?

*Answer:* When it is unclear whether they share a reason to change, or when merging creates a wrong abstraction, higher coupling, or broken boundaries. Document and monitor change evidence.

**Question 10.** How should success in refactoring knowledge duplication be measured?

*Answer:* By behavioral consistency, fewer independent spots needing edits when policy changes, boundary test coverage, traceability, and appropriate coupling — not merely lines deleted.

## Takeaways

**The knowledge duplication code smell** appears when the same decision, rule, or assumption is maintained in multiple places that **must change together**. It increases the risk of behavioral drift, missed edits, and unclear sources of truth. Improvement comes not from deleting every similar code snippet, but from **identifying the shared knowledge, its owner, and its reason to change**, then placing the decision in a suitable contract or policy source with tests and a versioning strategy. At the same time, preserve intentional differences: multi-boundary validation, independent policies, historical snapshots, and performance-oriented data copies. **DRY is valuable when it reduces copies of the same knowledge without wrongly merging genuinely distinct responsibilities.**
