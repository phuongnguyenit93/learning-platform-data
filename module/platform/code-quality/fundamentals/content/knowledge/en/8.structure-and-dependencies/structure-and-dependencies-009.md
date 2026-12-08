# DRY: Eliminating Knowledge Duplication Rather Than Merging Every Similar Snippet

> **Chapter:** Structure and Dependencies  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

During code review, we often hear the comment: "These two blocks look alike—extract them into a function to follow DRY." Sometimes that comment eliminates a real maintenance bug. Yet if the two snippets only **happen to share similar syntax** and represent **two independent rules**, forcing them into one shared function can create a dependency more confusing than the original duplication.

**DRY** (*Don't Repeat Yourself*) should be understood as avoiding multiple independent representations of **the same piece of knowledge that the system must keep consistent**. Knowledge here can be a business rule, an algorithm with a defined contract, a data definition, a communication convention, or a design decision. The core question is: **when one fact changes, how many places must be edited and verified for the system to remain correct?**

The scope of this lesson is code organization and dependencies in Java. We will distinguish syntactic repetition from knowledge duplication, choose fitting abstraction boundaries, test rules after centralizing them, and recognize cases where forcing code together makes the system harder to change.

## 1. What Problem Does DRY Actually Aim to Solve?

Suppose a retail system stipulates: **orders with a post-discount subtotal of 500,000 VND or more receive free standard shipping**. This same rule appears on the checkout page, the staff order-preview screen, and the shipment-creation service.

If three locations write the condition independently:

```java
if (subtotalAfterDiscountVnd >= 500_000L) {
    standardShippingFeeVnd = 0L;
}
```

then when the policy raises the threshold to 600,000 VND, the team must remember to edit all three locations. Missing even one place means customers might see a different shipping fee on the checkout screen than what gets recorded on the order.

This is **knowledge duplication**: multiple independent places hold answers to the question "what is the current free standard-shipping threshold, and which subtotal amount does it apply to?"

Conversely, the following two functions may look identical:

```java
String normalizeCouponCode(String value) {
    return value.trim().toUpperCase(Locale.ROOT);
}

String normalizeWarehouseCode(String value) {
    return value.trim().toUpperCase(Locale.ROOT);
}
```

Yet customer-entered coupon codes and system-managed warehouse codes can have **independent reasons to change**. One day coupon codes might have to preserve case sensitivity while warehouse codes continue uppercasing. Merging them into a single `normalizeCode()` function simply because both currently call `trim()` and `toUpperCase()` can couple two unrelated business domains.

**Key question:** do two code snippets look alike because they express **one shared rule**, or merely because **two different rules happen to pick the same implementation today**?

## 2. Distinguishing Three Types of Duplication

| Type of Duplication | Example | Must It Always Be Removed? |
| --- | --- | --- |
| **Textual / syntactic duplication** | Two loops or conditional expressions written alike | No. Need to know each snippet's reason and contract |
| **Implementation duplication** | Two components happen to use similar string normalization or arithmetic | Share only if behavior, ownership, and change direction align |
| **Knowledge duplication** | Same threshold, same status definition, or same fee rule maintained independently in multiple places | Usually a clear signal to establish an authoritative source or synchronization mechanism |

Syntactic duplication can be a **cue to investigate**, not proof of a DRY violation. Conversely, knowledge duplication can occur **even when the code looks completely different**:

```java
// In the quoting service:
boolean freeShipping = totalVnd >= 500_000L;
```

```sql
-- In an internal reporting query:
CASE WHEN order_subtotal_after_discount >= 500000
     THEN 0 ELSE 30000 END AS shipping_fee
```

Two representations in different languages may still maintain the same policy. When the policy changes, they risk drifting out of sync. However, the example above is genuinely **the same knowledge** only if both use the same fee basis, timing, and order scope. If the report must preserve **historical finalized fees**, it should read the fee recorded at checkout instead of recomputing from current policy.

### Duplicated Knowledge Can Live Outside Statements

Conditionals (`if`) are not the only place where problems occur. The same rule can appear across:

- Constants, configuration files, SQL expressions, or stored procedures.
- Backend code, frontend code, and mobile apps.
- Schema declarations, DTO classes, validators, and API contract docs.
- Code generators, error messages, and operational runbooks.

The solution is not always "every component imports the same class." Sometimes you need **one canonical contract**, an authoritative config source, or tooling that generates compatible representations. Choose an approach suited to deployment boundaries and data ownership.

## 3. Why Does Knowledge Duplication Lower Quality?

Suppose a team updates the shipping threshold in four places. Each place may use different variable names, data types, or be tested by a different team. A seemingly tiny change suddenly raises multiple questions:

1. Have we found every place implementing the same policy?
2. Does every place apply it to the **post-discount subtotal**, or does one use the **pre-discount subtotal**?
3. Does any subsystem read historical data and need to preserve the old policy?
4. Are the separate implementations deployed simultaneously or under independent versions?
5. If two places disagree, which one is considered authoritative?

These questions raise **cost of change** and **risk of behavioral drift**. Knowledge duplication also makes code review, testing, and bug investigation harder because one edit must be cross-checked against multiple copies.

An appropriate DRY design yields concrete benefits:

- **Single decision point for the rule:** maintainers know where to edit when business rules change.
- **More consistent contracts:** consumers share one meaning for inputs, outputs, exceptions, and units.
- **Focused testing for the rule:** boundary values can be tested thoroughly right at the policy owner.
- **Explainable dependencies:** consumers depend on the shared policy instead of maintaining copies.

DRY **does not guarantee** the system is automatically correct or easy to test. If the shared policy has a bug, that bug affects every caller. The more critical the rule, the more centralization must be backed by test evidence and clear ownership.

## 4. Java Example: Centralizing the Free-Shipping Policy

Consider an illustrative policy:

- Standard shipping fee: **30,000 VND**.
- Free standard shipping when the **post-discount merchandise subtotal is 500,000 VND or more**.
- Express shipping fee: **50,000 VND**, not eligible for the free-shipping threshold above.
- Post-discount subtotal must be a **non-negative** integer in VND.

This is a hypothetical rule for practicing code organization, not a specific product's policy. Assume both the checkout quoting flow and the backoffice order-preview flow **use this exact same policy**.

### 4.1. Two Independent Places Maintaining the Rule

```java
final class CheckoutQuoteService {
    long shippingFeeVnd(long subtotalAfterDiscountVnd, boolean express) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (express) {
            return 50_000L;
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

```java
final class BackofficeOrderPreviewService {
    long shippingFeeVnd(long subtotalAfterDiscountVnd, boolean express) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (express) {
            return 50_000L;
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

The two flows have distinct responsibilities, yet both hold **the free threshold, fee amounts, and applicability conditions**. When policy changes, these are multiple independent representations of a single business decision.

### 4.2. Consolidating the Rule into a Clearly Named Component and Contract

Create a shipping policy responsible for calculating the fee:

```java
import java.util.Objects;

public final class ShippingFeePolicy {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;
    private static final long FREE_STANDARD_MIN_SUBTOTAL_VND = 500_000L;

    public enum DeliveryMode {
        STANDARD,
        EXPRESS
    }

    /**
     * Calculates shipping fee (VND) from post-discount subtotal.
     * Performs no state mutations or external service calls.
     *
     * @throws IllegalArgumentException if subtotal is negative
     * @throws NullPointerException if mode is null
     */
    public long calculateFeeVnd(
            long subtotalAfterDiscountVnd, DeliveryMode mode) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(mode, "mode");

        if (mode == DeliveryMode.EXPRESS) {
            return EXPRESS_FEE_VND;
        }
        return subtotalAfterDiscountVnd >= FREE_STANDARD_MIN_SUBTOTAL_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

Now both places consume the policy via a dependency:

```java
import java.util.Objects;

final class CheckoutQuoteService {
    private final ShippingFeePolicy shippingFeePolicy;

    CheckoutQuoteService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy =
                Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    long shippingFeeVnd(long subtotalAfterDiscountVnd, boolean express) {
        ShippingFeePolicy.DeliveryMode mode = express
                ? ShippingFeePolicy.DeliveryMode.EXPRESS
                : ShippingFeePolicy.DeliveryMode.STANDARD;

        return shippingFeePolicy.calculateFeeVnd(
                subtotalAfterDiscountVnd, mode);
    }
}
```

```java
import java.util.Objects;

final class BackofficeOrderPreviewService {
    private final ShippingFeePolicy shippingFeePolicy;

    BackofficeOrderPreviewService(ShippingFeePolicy shippingFeePolicy) {
        this.shippingFeePolicy =
                Objects.requireNonNull(shippingFeePolicy, "shippingFeePolicy");
    }

    long previewShippingFeeVnd(
            long subtotalAfterDiscountVnd,
            ShippingFeePolicy.DeliveryMode mode) {
        return shippingFeePolicy.calculateFeeVnd(
                subtotalAfterDiscountVnd, mode);
    }
}
```

**What changed:** both flows still perform their own duties, yet **no longer implement the fee calculation policy themselves**. They receive `ShippingFeePolicy` and use a shared contract.

This is a fitting choice when both places belong to the same application or modules that can safely share a reliable component. If components run in independently deployed services, you may need a policy service, an authoritative config source, or a versioned contract; do not assume sharing a binary library is always optimal.

### 4.3. Before-and-After Dependency Diagram

```mermaid
flowchart TB
    subgraph Before["Before: each place holds the rule"]
        C1["CheckoutQuoteService"] --> R1["Thresholds, fees, and logic A"]
        B1["BackofficeOrderPreviewService"] --> R2["Thresholds, fees, and logic B"]
    end
    subgraph After["After: one component owns the policy"]
        C2["CheckoutQuoteService"] --> P["ShippingFeePolicy"]
        B2["BackofficeOrderPreviewService"] --> P
    end
```

The diagram depicts **rule-usage relationships**. It does not imply all systems must share one database or one object model. The goal is clarifying who **owns the policy definition** and who **consumes its output**.

### 4.4. Testing the Policy at Its Point of Ownership

A shared policy class should have tests reflecting its business contract, especially boundary values:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void standardShippingHasFeeBelowThreshold() {
        assertEquals(30_000L, policy.calculateFeeVnd(
                499_999L, ShippingFeePolicy.DeliveryMode.STANDARD));
    }

    @Test
    void standardShippingIsFreeAtThreshold() {
        assertEquals(0L, policy.calculateFeeVnd(
                500_000L, ShippingFeePolicy.DeliveryMode.STANDARD));
    }

    @Test
    void expressShippingIsChargedAboveThreshold() {
        assertEquals(50_000L, policy.calculateFeeVnd(
                600_000L, ShippingFeePolicy.DeliveryMode.EXPRESS));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculateFeeVnd(
                        -1L, ShippingFeePolicy.DeliveryMode.STANDARD));
    }
}
```

Notice: the tests use **expected values from the business rule**, rather than referencing constants inside `ShippingFeePolicy` to build expectations. If tests compare code against itself, a bug editing a constant can break both sides identically while tests stay green.

Even after centralization, keep tests at critical boundaries: checkout passes the **correct post-discount subtotal** and selects the right delivery mode; backoffice uses the same policy; saved or transmitted data matches computed values. **A unit test suite on the shared class does not replace integration testing across call sites.**

## 5. When Two Snippets Look Alike Yet Should Not Be Merged

### 5.1. Two Rules Belonging to Different Domains

Returning to the code-normalization example:

```java
import java.util.Locale;

String normalizeCouponCode(String rawCode) {
    return rawCode.trim().toUpperCase(Locale.ROOT);
}

String normalizeWarehouseCode(String rawCode) {
    return rawCode.trim().toUpperCase(Locale.ROOT);
}
```

Suppose marketing decides coupon codes must become **case-sensitive** for partner compatibility, while warehouse operations still requires uppercase bin codes. If someone previously extracted:

```java
String normalizeCode(String rawCode) {
    return rawCode.trim().toUpperCase(Locale.ROOT);
}
```

then editing `normalizeCode` for marketing can break warehouse codes. Extracting the function created a **change dependency** that did not exist in the business domain.

Share only when there truly is a **published, clearly owned shared normalization convention**, e.g., every identifier in an integration protocol must follow one definition. "Currently using the same two calls" is insufficient proof that domains must change together.

### 5.2. Two Values Currently Equal That Represent Different Histories

Suppose the shipping fee locked in when a customer placed an order was `30_000` VND. Later, current policy changes to `40_000` VND. Historical reports must use **the fee recorded on the order**, not recompute from the new policy.

```java
long currentFeeVnd = shippingFeePolicy.calculateFeeVnd(
        currentSubtotalVnd, deliveryMode);

long invoicedFeeVnd = savedOrder.getShippingFeeChargedVnd();
```

The two values happened to match on the day the order was placed, yet represent **two distinct facts**:

- `currentFeeVnd`: the policy currently in effect for new orders or new quotes.
- `invoicedFeeVnd`: the transaction value recorded at a historical point in time.

Do not remove `shippingFeeChargedVnd` just because you could calculate a fee from today's policy table. It is a **historically meaningful business snapshot** that must be preserved for reconciliation and dispute handling.

### 5.3. Similar Structure with Different Failure Contracts

Two operations may both call `repository.save(...)`, yet one updates a draft that can be safely retried freely, while the other finalizes an order and must prevent duplicate charges or notifications.

Extracting both into one shared method merely because both persist data can obscure differences in **transactions, idempotency, exceptions, and recovery**. Keep boundaries reflecting the behaviors each side must guarantee.

### 5.4. Repetition That Makes Examples or Tests Clearer

In tests, explicitly writing cases for **499,999 VND** and **500,000 VND** helps reviewers recognize boundary rules immediately. Extracting every expected value into a helper shared with production logic may reduce text repetition while destroying the independence of test evidence.

Sometimes a few repeated lines across tests help each test **express its own context and expectations**. Extract shared test builders when setup genuinely becomes a maintenance burden, yet avoid making tests hard to read or coupling them to the algorithm under test.

## 6. Change Coupling Matters More Than Duplicate Line Count

A useful signal for deciding whether to abstract is **reason to change**:

| Question | If the Answer Is "Yes" |
| --- | --- |
| Must both places change together when a business rule changes? | Likely duplicating knowledge |
| Does a single team or authoritative contract decide the rule? | Grounded basis to consolidate ownership |
| Can you give one shared name and contract both sides accept? | A shared abstraction may be helpful |
| Will the two places have different reasons to change in the future? | Be cautious about merging |
| Would sharing force a stable module to depend on a fast-changing one? | Revisit dependency direction |
| Could a change for one caller break an unrelated caller? | Abstraction may introduce unwanted coupling |

**Changing together for the same policy** is a stronger DRY signal than **containing a similar loop**. Evaluating this requires understanding naming, ownership, domain boundaries, and real call sites.

Picture the desired dependency relationship:

```text
Checkout flow ---------\
                        >---- Shipping fee policy with clear contract
Backoffice flow -------/
```

If the abstraction sits in the wrong place—for instance, `ShippingFeePolicy` imports checkout UI types or directly calls a backoffice component—modules can fall into dependency cycles. The rule-owning component should have a **relatively stable boundary**, knowing only the data and contracts required to calculate the fee.

You do not always need an interface, base class, or complex config framework. For a stable pure calculation used in a couple of places within one application, a small, clearly named, well-tested policy class can be the right design.

## 7. DRY Across System Boundaries: One Authoritative Source, Multiple Representations

In a system spanning backend, mobile apps, databases, and external services, **you cannot always share one Java snippet**. DRY here requires identifying who owns the knowledge, how copies receive updates, and what happens under version skew.

| Case | Suitable Authoritative Source | How to Avoid Knowledge Drift |
| --- | --- | --- |
| Business-managed free-shipping threshold | Clearly owned policy or configuration | Flows call shared service/policy or receive versioned config |
| API format between two services | Agreed API contract | Generate client/DTOs where appropriate; run contract and version-compatibility tests |
| Access authorization rules | Authoritative service/enforcement layer | Backend enforces authorization; frontend only reflects capability for UX |
| Amount already paid on old orders | Confirmed transaction record | Store a reconcilable snapshot; never recompute from new policy |
| Error code documentation | Versioned error contract | Derive docs and tests from published definitions |

Some forms of **intentional repetition** still need to exist:

- Frontend may validate input before submission for fast feedback, yet backend must still **verify independently** before executing critical actions. That is defense at distinct boundaries, not a reason to delete server-side validation.
- Independent services may keep local data copies modeled for their own resilience or independent deployment. When doing so, document the authoritative source, update mechanism, lag, and stale-data handling.
- Client or DTO code **generated from a single specification** may exist in multiple places. What matters is not editing generated files independently and creating divergent definitions.

A "single source of truth" is **one traceable authority** for a rule; it does not have to be one server, one database table, or one system-wide shared class.

## 8. Balancing DRY with Independence and Modifiability

Abstraction eliminates knowledge duplication, yet adds a dependency relationship. Consumers sharing a policy gain consistency; simultaneously, changing that policy now requires evaluating impact across all consumers.

| Option | Benefit | Cost / Limitation |
| --- | --- | --- |
| Keep two independent implementations | Each changes freely; easy to grasp locally | Prone to drift if actually the same rule |
| Extract shared function or class | One rule definition; centralized testing | Creates dependency; needs stable API and avoids calling back upward |
| Share library across modules/services | Standardizes packaged logic | Requires versioning, release coordination, and compatibility |
| Call a central policy service | One runtime owner of the rule | Adds network cost, latency, availability concerns, and error contracts |
| Use canonical config/spec and distribute | Single source of decision; consumers read/generate from it | Must manage sync, caching, versions, and stale data |

Do not turn every repetition into a "super utility" packed with flags for every department. A shared API with flags like `calculateFee(..., boolean isAdmin, boolean preview, boolean useLegacyRule)` usually signals independent policies were crammed together. When divergence emerges, clarify **the shared core rule** and **intentional differences** instead of piling on unbounded flags.

A helpful principle: **a good abstraction reveals a genuine shared concept**; a weak abstraction merely hides syntactic similarity.

## 9. A DRY Refactoring Workflow

### Step 1: List Suspected Duplications Explicitly

List the code snippets, configs, or docs expressing the same decision. Do not conclude solely from clone-detection tool output; read each site's context.

### Step 2: State the Knowledge as One Business Sentence

For example: "Standard-delivery orders with a post-discount subtotal of 500,000 VND or higher qualify for free shipping." If you cannot write **one sentence applying accurately to every site**, they may be different rules.

### Step 3: Verify Ownership and Reasons to Change

Who holds authority to change the threshold? Must both sites really update at the exact same moment? Are there historical records or old versions that must stay unchanged? The answers decide whether to centralize.

### Step 4: Pick the Smallest Meaningful Shared Boundary

Create a clearly named function, policy class, contract, or config. The contract should state inputs (units, states), output, exceptions, and side effects. Avoid letting the shared component depend on UI details or one caller's internal workflow.

### Step 5: Protect Behavior with Meaningful Tests

Test boundary values, special cases, and expected outcomes derived independently from implementation code. For side effects, also verify call counts, ordering, and post-error state if part of the contract.

### Step 6: Migrate Callers Incrementally to the Shared Rule

Verify each caller passes **the same kind of data** and uses the result properly. Do not confuse pre-discount subtotal with post-discount subtotal, or apply current policy to historical data.

### Step 7: Remove Old Rule Copies After Verification

Once all callers have migrated successfully, remove obsolete constants, branches, or configs that are no longer authoritative. Where copies must remain due to deployment boundaries, define synchronization mechanisms and compatibility checks instead of leaving unmanaged duplicates.

A concise decision diagram:

```mermaid
flowchart TD
    A["Spot two similar snippets"] --> B{"Same knowledge/contract?"}
    B -->|No| C["Keep separate; name per domain semantics"]
    B -->|Yes| D{"Same owner and reason to change?"}
    D -->|Unclear| E["Clarify rules, data, and lifecycle"]
    D -->|Yes| F["Choose fitting shared boundary"]
    E --> B
    F --> G["Test contract and migrate callers"]
    G --> H["Remove old representations or manage copies intentionally"]
```

**There is no mandatory repetition count** before extracting a function. Rules of thumb like "wait until the third repetition" can prevent premature abstraction, yet if two places already implement an important monetary policy, waiting for a third copy does not make the system safer. Conversely, two simple snippets likely to evolve independently may belong separate.

## 10. Testing and Reviewing After Eliminating Knowledge Duplication

After a DRY refactor, do not merely check whether two methods call the same helper. Verify **observable contracts**:

| What to Check | Example Question |
| --- | --- |
| Shared rule | Is the 500,000 VND threshold and fee formula owned in one clear place? |
| Input semantics | Do all callers pass the **post-discount** subtotal in VND? |
| Boundary cases | Do 499,999 and 500,000 VND yield exact expected outputs? |
| Valid variants | Is express shipping accidentally getting free shipping? |
| Test independence | Are expectations written from specs rather than pulled from the constant under test? |
| Side effects and exceptions | Did refactoring alter error reporting or state-update timing? |
| Dependency direction | Does the policy class import UI components or form cycles? |
| Historical data | Are finalized transactions accidentally recalculated under the new policy? |
| Deployment boundaries | How do services on different versions maintain compatibility? |

When a policy is genuinely shared, every change must assess the **new blast radius**. Centralization cuts the number of places to edit a rule, yet also means a bug in the shared component propagates across all flows. Contract tests and key integration tests help manage this risk.

## 11. Common Misconceptions

### "Two similar-looking code snippets violate DRY"

Not necessarily. If both snippets represent independent rules, merging them creates coupling and forces teams to coordinate whenever either rule changes.

### "Having only one calculation function means the system has one source of truth"

Insufficient if frontend, SQL queries, or batch jobs still recalculate the same policy independently. Identify every representation of the knowledge and establish sync strategies across boundaries that cannot share code.

### "To stay DRY, every derived value must be dropped"

Snapshots of unit prices, fees, and taxes at transaction time carry distinct historical meaning. Deleting finalized values to recompute from current rules corrupts invoices and historical reports.

### "Sharing more classes makes maintenance easier"

A library containing rules from many domains becomes a heavy dependency hub where small changes have wide impact. Share at **genuinely shared knowledge boundaries**, keeping divergent logic with its proper owners.

### "Once a shared helper exists, callers don't need tests"

Testing the helper proves only that the helper handles tested inputs. Callers can still pass the wrong currency, wrong state, or apply fees at the wrong time; integration tests remain essential where risk warrants.

### "Duplicate implementations must be deleted everywhere, even across independent systems"

Sometimes independent deployment, security, or availability requires controlled copies. In those cases, DRY aims for **an authoritative contract and consistency guarantees**, not necessarily a single source file.

## 12. Applied Exercise

An application has three components:

1. `CheckoutService` sets standard shipping fee to `0` if the **post-discount** subtotal is at least 500,000 VND, otherwise 30,000 VND.
2. `AdminPreviewService` calculates fees using the exact same rule to preview **unfinalized orders**.
3. `InvoiceHistoryService` reads shipping fees already charged on **past orders**. Currently those fees also happen to be 0 or 30,000 VND.

At the same time, there are two methods:

```java
String normalizePromoCode(String raw) {
    return raw.trim().toUpperCase(Locale.ROOT);
}

String normalizeBinLocationCode(String raw) {
    return raw.trim().toUpperCase(Locale.ROOT);
}
```

The business team plans to raise the standard free-shipping threshold to 600,000 VND, while the warehouse team has no plans to change bin location code formatting.

Complete the following:

1. Identify which places are **duplicating knowledge**, which merely **look similar in output**, and which only **share syntax**. Explain why.
2. Propose the component that should own the fee policy, its contract, and the data each flow must pass in.
3. Explain how to preserve accurate finalized fees on old invoices when the current rule changes.
4. Decide whether to extract the two `normalize...` methods into one helper. What evidence would change your decision?
5. Write test cases for the new threshold: **599,999 VND**, **600,000 VND**, express delivery, and negative input; add a test verifying a caller passes the post-discount subtotal.
6. If checkout runs on backend while a mobile app displays an estimated fee, describe how to design it so displayed estimates are not treated as final prices and backend remains authoritative for the charged fee.
7. Draw the post-refactor dependency diagram, identifying what gets edited on the next policy change and which components should remain unaffected.

A good solution does not necessarily have the fewest Java files. It must clearly identify **which knowledge is shared, who has authority to change it, how consumers access that knowledge, and what should remain independent**.

## Key Takeaways

DRY aims to eliminate **multiple independent representations of the same knowledge that must stay consistent**. Do not merge two code snippets just because they look alike today; first verify they share a contract, an owner, and a reason to change. When knowledge is truly shared, place it at a fitting boundary, guard it with meaningful tests, and clarify dependency direction. Good design enables a business change to happen in the right place while independent rules remain free to evolve according to their own needs.
