# Eliminating Duplicated Knowledge While Preserving Distinct Cases

> **Chapter:** Refactoring  
> **Module:** `CODE_QUALITY_FUNDAMENTALS` — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why the **DRY (Don't Repeat Yourself)** principle targets **a single source of truth for knowledge or decisions**, rather than forcing deletion of every textually similar code snippet.
2. Distinguish **duplication of the same business rule** from **two distinct cases that happen to share a formula or structure by coincidence**.
3. Use **reasons to change, policy ownership, input data, errors, and lifecycles** to decide whether to merge code.
4. Perform a small refactoring in Java so two flows share one pricing rule, with tests protecting behavior and integration boundaries.
5. Avoid premature abstractions: boolean flags controlling many cases, overly generic base classes, piling up optional parameters, and wrong cross-domain coupling.
6. Preserve meaningful differences via **clear names, types, policies, scoped configuration, or dedicated strategies**, instead of building a hard-to-follow catch-all mechanism.
7. Evaluate refactoring results by **the number of places needing edits when policy changes, correctness, and readability**, rather than lines deleted alone.

## 1. Duplicated Lines of Code and Duplicated Knowledge Are Different Things

Consider two operations in a sales system: **viewing a quote** and **confirming payment**. Both must apply the same VIP discount policy. If each flow implements the condition and formula separately, one policy change may require editing two places. If only one place gets updated, customers may see a quote that differs from the amount charged.

Here, the issue is not that two methods share a few similar lines. The issue is that **one business decision**—"how VIP customers receive discounts"—has **two sources of truth**.

In the same system, a shipping fee subsidy feature also takes **10%** of an amount. It might contain a few statements resembling the VIP discount calculation. However, shipping policy belongs to a different domain, has a different owner, and can change on a different timeline. Merging both into a shared `calculateDiscount(...)` function solely because both divide by 10 can couple them wrongly.

The core takeaway of this lesson:

> **Consolidate places expressing the same decision; keep independent decisions separate, even when current code looks identical.**

That is how DRY makes code **understandable, reliable, and easy to change**, rather than treating DRY as a line-reduction contest.

### Questions to Start With

Before extracting a snippet, ask:

- Must these two snippets obey **the exact same business contract**?
- When requirements change, **must** both places change identically?
- If only one side changes, is that a **sync bug** or an **intentional difference**?
- Does one side have distinct conditions, exceptions, lifecycles, or compatibility requirements?
- Does sharing code help readers **understand more clearly**, or force them to guess at an overly generic mechanism?

If you cannot answer these questions, do not decide based on matching line counts alone.

## 2. DRY Is About Authoritatively Represented Knowledge

In refactoring, **knowledge** can be:

- Discount threshold rules and rounding behavior.
- Rules governing which order statuses permit cancellation.
- Policies on who can view which tenant's data.
- A published JSON format or event schema.
- Mapping domain states to persistence states.
- Rules for identifying, validating, or normalizing data.
- Processes for generating and verifying compatible changes.

When two parts of a system hold the same knowledge, updating one part while forgetting the other creates bugs. **DRY helps most when it identifies the right owner of knowledge and has other places reference it under a clear contract.**

However, "one source of truth" does not necessarily mean **only one file or one method**. A public contract may be represented across documentation, schemas, server code, and test suites. Those representations serve **different purposes**. What matters is whether there is an **automated consistency mechanism**, such as validated schemas and contract tests.

### Three Easily Confused Forms of Duplication

| Form of Repetition | Example | Decision Question |
| --- | --- | --- |
| **Textual/structural duplication** | Two similar `for` loops | Do they share the same responsibility and reason to change? |
| **Duplicated business knowledge** | Same VIP threshold coded in both quote and checkout | Can one policy serve as the source of truth? |
| **Intentional multiple representations** | OpenAPI schema, DTO, docs, and contract tests all describing `amountDueVnd` | Is there a mechanism checking that representations stay aligned? |

A "duplicate lines" check can detect matching lines, yet **it does not prove** they express the same knowledge. Conversely, two completely different-looking snippets may still **duplicate one policy**.

### Differences Worth Keeping

There are valid reasons for two parts to share a structure yet remain separate:

- Two domains have **different business owners**.
- Two APIs have **different version lifecycles** and support windows.
- One side handles already-validated data while the other handles external untrusted data with different trust rules.
- Field names and units look similar yet carry **different meanings or data sources**.
- Two algorithms currently match on small inputs yet **differ at boundary rules**.
- One part is generated automatically from a canonical source while the other is an independent implementation needing interface tests.

Keeping things separate is sometimes what keeps the system **less coupled**.

## 3. Distinguishing the Same Policy From Coincidentally Similar Formulas

Consider four calculations:

~~~java
long vipDiscountVnd = subtotalVnd / 10;
long shippingSubsidyVnd = shippingFeeVnd / 10;
long partnerCommissionVnd = partnerRevenueVnd / 10;
long refundAdjustmentVnd = refundBaseVnd / 10;
~~~

They share the exact same arithmetic formula today. Should all four call a shared `TenPercentCalculator`?

Not necessarily. Examine:

| Aspect | VIP Discount | Shipping Fee Subsidy | Partner Commission | Refund Adjustment |
| --- | --- | --- | --- | --- |
| **Purpose** | Reduce amount customer pays | Reduce shipping fee collected | Split revenue with partners | Compute adjustment during refunds |
| **Policy source** | VIP loyalty program | Shipping campaign | Partner contract | Refund policy |
| **Applicability** | Possibly by threshold / VIP tier | Region, timeframe, delivery type | Partner tier, agreement | Payment and refund state |
| **Rounding rule** | Per selling price | Per fee policy | Per partner contract | Per payment reconciliation |
| **When it changes** | When VIP perks change | When shipping campaigns change | When contracts change | When refund policy changes |

Matching formulas **do not prove a shared decision**. If commission rises to 12% tomorrow while VIP stays 10%, the two policies must evolve independently. Unless there is evidence they truly reference one jointly owned rule, do not create a `TEN_PERCENT` constant that multiple domains depend on as a "global policy".

### The "Change Together for the Same Reason?" Question

A very useful criterion:

> **When requirements change, must these code blocks change together for the same business reason?**

If yes: knowledge is likely duplicated, worth considering a single policy source.

If no: they represent **different reasons to change**. You may reuse a pure low-level math utility if it genuinely aids clarity, yet **do not erase distinct domain names and business contracts**.

`git` history or PRs modifying multiple spots together can be supporting evidence, not absolute proof. Regions changing together might also stem from a major product launch or an infrastructure migration.

## 4. Java Example: Duplicated VIP Discount Knowledge Across Two Flows

Suppose the lesson's policy is agreed upon:

1. `subtotalVnd` is a non-negative integer in VND.
2. VIP customers receive a **10%** discount when subtotal is **1,000,000 VND or above**.
3. Discount uses integer division `subtotalVnd / 10`, rounding down to whole VND.
4. Both **quoting** and **checkout** must return the exact same discounted amount given the same subtotal and VIP status.
5. Downstream steps like shipping fees, vouchers, or real payments lie outside these illustrative pure functions.

These are **hypothetical rules for learning**, not automatically representative of any real product policy.

### 4.1. Code Before Refactoring

~~~java
final class QuoteService {
    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (vip && subtotalVnd >= 1_000_000L) {
            return subtotalVnd - subtotalVnd / 10;
        }
        return subtotalVnd;
    }
}
~~~

~~~java
final class CheckoutService {
    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (vip && subtotalVnd > 1_000_000L) {
            return subtotalVnd - subtotalVnd / 10;
        }
        return subtotalVnd;
    }
}
~~~

Both flows express **one VIP policy**, yet `CheckoutService` uses `>` instead of `>=`. Right at the 1,000,000 VND threshold, they return different results.

Two issues must be **distinguished**:

- **Defect:** checkout miscalculates at the threshold relative to the confirmed policy.
- **Duplicated knowledge:** two independent places hold the same threshold and formula, easily drifting apart when policies change.

Refactoring must not silently mask bug fixing. If the system has been processing money wrongly, assess impact scope, tests, reconciliation, and an appropriate bug-fix workflow alongside reducing duplication.

### 4.2. Consolidating the Rule Under a Domain Name

~~~java
final class VipPricingPolicy {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            long vipDiscountVnd = subtotalVnd / 10;
            return subtotalVnd - vipDiscountVnd;
        }

        return subtotalVnd;
    }
}
~~~

Now both flows share the same policy:

~~~java
final class QuoteService {
    private final VipPricingPolicy vipPricingPolicy;

    QuoteService(VipPricingPolicy vipPricingPolicy) {
        this.vipPricingPolicy =
                java.util.Objects.requireNonNull(vipPricingPolicy);
    }

    long amountDueVnd(long subtotalVnd, boolean vip) {
        return vipPricingPolicy.amountDueVnd(subtotalVnd, vip);
    }
}

final class CheckoutService {
    private final VipPricingPolicy vipPricingPolicy;

    CheckoutService(VipPricingPolicy vipPricingPolicy) {
        this.vipPricingPolicy =
                java.util.Objects.requireNonNull(vipPricingPolicy);
    }

    long amountDueVnd(long subtotalVnd, boolean vip) {
        return vipPricingPolicy.amountDueVnd(subtotalVnd, vip);
    }
}
~~~

The main benefit is not how many `if` lines were deleted. The benefit is that **the VIP threshold and formula have one owner**. When the VIP policy changes, maintainers know which spot to edit and which callers to verify.

If both services in reality must call databases or gateways, sharing a policy **does not merge the two services into one use case**. They should still maintain separate business boundaries, transactions, and constraints.

### 4.3. Names and Boundaries Must Expose Knowledge

The name `VipPricingPolicy` clearly states **which policy** is owned; `amountDueVnd` clearly states **units and value meaning**. A `CommonHelper` class with `calculate(x, flag)` might trim duplicate lines while forcing readers to guess what work and conditions apply.

Centralizing knowledge does not mean dumping all math, validation, and side effects into a giant "utility" class. **A single source of truth helps only when that source has clear responsibilities and is easy to locate.**

## 5. Testing Before and After Refactoring: Protecting Both Similarities and Differences

Since the original example contained a threshold defect, **confirm the spec** before fixing. Then add tests for both the shared policy and the call paths in both services.

### 5.1. Unit Tests for the Rule Source

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VipPricingPolicyTest {
    private final VipPricingPolicy policy = new VipPricingPolicy();

    @Test
    void discountsVipAtExactThreshold() {
        assertEquals(900_000L,
                policy.amountDueVnd(1_000_000L, true));
    }

    @Test
    void doesNotDiscountVipBelowThreshold() {
        assertEquals(999_999L,
                policy.amountDueVnd(999_999L, true));
    }

    @Test
    void nonVipDoesNotReceiveVipDiscount() {
        assertEquals(1_200_000L,
                policy.amountDueVnd(1_200_000L, false));
    }

    @Test
    void usesSpecifiedIntegerRounding() {
        assertEquals(900_005L,
                policy.amountDueVnd(1_000_005L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.amountDueVnd(-1L, true));
    }
}
~~~

In the test suite, expectations for thresholds and rounding must come from the **confirmed policy**, not blindly copied from the old implementation. Tests copying an old bug only preserve that bug.

### 5.2. Verifying Real Callers Use the Shared Rule

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VipPricingCallersTest {
    @Test
    void quoteAndCheckoutUseTheSharedVipPolicy() {
        VipPricingPolicy policy = new VipPricingPolicy();
        QuoteService quote = new QuoteService(policy);
        CheckoutService checkout = new CheckoutService(policy);

        assertEquals(900_000L,
                quote.amountDueVnd(1_000_000L, true));
        assertEquals(900_000L,
                checkout.amountDueVnd(1_000_000L, true));
    }
}
~~~

This test catches a caller that accidentally kept old logic or used a different value at the threshold. Yet it **does not prove** the real payment adapter uses the discounted amount, JSON responses return the right unit, or all controller routes invoke the right service. When I/O and multiple clients exist, add **component/integration/contract tests** at risky boundaries.

### 5.3. Do Not Test Only That Two Outputs Match

If the only test is:

~~~java
assertEquals(
        quote.amountDueVnd(subtotalVnd, vip),
        checkout.amountDueVnd(subtotalVnd, vip));
~~~

then **two equally wrong functions** will still keep the test green. Include at least one **independent oracle**: a concrete expectation from the business spec, such as 900,000 VND right at the threshold. Equivalence checks across two flows **supplement**, never replace, correctness tests.

## 6. When Syntax Repeats Yet Two Separate Policies Must Stay

Now consider a **shipping fee subsidy** policy.

Suppose temporarily an active shipping campaign discounts shipping fees by 10%, **with no VIP threshold**. The formula has lines resembling the VIP discount, yet its semantics and conditions differ:

~~~java
final class ShippingCampaignPolicy {
    long feeAfterCampaignVnd(
            long originalShippingFeeVnd,
            boolean campaignActive
    ) {
        if (originalShippingFeeVnd < 0) {
            throw new IllegalArgumentException("Negative shipping fee");
        }

        if (campaignActive) {
            long subsidyVnd = originalShippingFeeVnd / 10;
            return originalShippingFeeVnd - subsidyVnd;
        }

        return originalShippingFeeVnd;
    }
}
~~~

**Do not** replace both `VipPricingPolicy` and `ShippingCampaignPolicy` with one shared `discountTenPercent(long amount, boolean enabled)` that erases their differences:

- VIP has a **subtotal threshold**; the shipping campaign does not.
- Condition **vip** differs from **campaignActive**.
- Rounding, subsidy caps, or complete waivers can change independently.
- If tomorrow's shipping campaign switches from 10% to 20%, it **must not** pull in the VIP policy.
- Changing VIP rules for loyalty tiers must not alter shipping logic.

A design may share **pure math operations** like percentage calculation if doing so truly cuts bugs and has a clear arithmetic contract. However, **knowledge of conditions, applicability, and ownership** must stay in each policy.

### Tests Proving Intentional Differences

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DistinctPoliciesTest {
    @Test
    void vipNeedsThresholdButShippingCampaignDoesNot() {
        VipPricingPolicy vip = new VipPricingPolicy();
        ShippingCampaignPolicy shipping =
                new ShippingCampaignPolicy();

        assertEquals(500_000L,
                vip.amountDueVnd(500_000L, true));

        assertEquals(90_000L,
                shipping.feeAfterCampaignVnd(100_000L, true));
    }

    @Test
    void differentFlagsControlDifferentBusinessCases() {
        VipPricingPolicy vip = new VipPricingPolicy();
        ShippingCampaignPolicy shipping =
                new ShippingCampaignPolicy();

        assertEquals(900_000L,
                vip.amountDueVnd(1_000_000L, true));

        assertEquals(100_000L,
                shipping.feeAfterCampaignVnd(100_000L, false));
    }
}
~~~

Both policies may be evaluated together on one order, yet remain **two independent decisions**. Tests preserve those differences rather than forcing both to "always discount 10%" under all conditions.

## 7. Signs an Abstraction Is Merging the Wrong Cases

While trying to remove duplication, an overly broad abstraction can produce code like this:

~~~java
// Anti-pattern: overly generic signature, business-ambiguous.
long calculate(
        long amount,
        boolean vip,
        boolean shipping,
        boolean refund,
        boolean campaignActive,
        boolean specialCase
) {
    // Many flag branches altering the formula.
    throw new UnsupportedOperationException("Illustrative anti-pattern");
}
~~~

This anti-pattern snippet is not meant to run business logic. It illustrates **multiplying control flags** to cram distinct use cases into one entry point.

### Design Smells Worth Watching

| Signal | Question to Ask | Potentially Suitable Improvement |
| --- | --- | --- |
| Function has multiple `isX` booleans | Is it mixing multiple decisions? | Extract named policies; use behavior-representing types if helpful |
| `switch` by business type grows constantly | Do cases have independent lifecycles? | Split responsibilities or domain strategies |
| `CommonUtils` knows too many domains | Who really owns these rules? | Move knowledge back to owning modules |
| Every caller passes 4 dummy/`null` values for unused args | Does one contract span too many cases? | Split interfaces or use cases |
| Any edit to one policy breaks tests for other policies | Are cases wrongly coupled? | Revisit boundaries and configuration |
| One caller uses a magic constant to "bypass" shared logic | Is the abstraction forcing distinct cases together? | Separate logic with distinct semantics |
| Generic names like `process`, `doWork`, `handle` | Can readers predict behavior? | Name after responsibility and outcome |
| Changing shared code solely for one caller | Are other callers unintentionally impacted? | Check change semantics and all parties' contracts |

Do not treat every `switch` or boolean as an error. A simple branch clear enough for a couple of cases can beat a complex class hierarchy. **Split only when there is a meaningful difference to express or real change cost**, not merely to satisfy an abstract "design ideal".

## 8. Choosing Reuse Boundaries: Algorithm, Policy, or Business Flow?

A system typically has three distinct layers of needs:

1. **Pure operations/algorithms:** adding numbers, specified rounding, format checks.
2. **Business policies:** when VIP gets discounted, how much shipping is subsidized, which states allow cancellation.
3. **Use cases/flows:** generating quotes, checkout, refunds, reporting; including permissions, transactions, I/O, and side effects.

Layers can invoke one another without needing to be **merged**.

~~~mermaid
flowchart TD
    Q["QuoteService"] --> V["VipPricingPolicy: one source of VIP rules"]
    C["CheckoutService"] --> V
    C --> S["ShippingCampaignPolicy: separate shipping fee rule"]
    V --> M["Arithmetic operations with clear contract (if needed)"]
    S --> M
    C --> P["Payment adapter / transaction"]
    Q --> R["Quote response"]
~~~

In the diagram:

- Two services share **one VIP knowledge unit**, because they must change together when VIP policy changes.
- Shipping fee policy stays separate because it changes for different reasons.
- A low-level operation can be reused if sharing the same arithmetic/rounding contract, yet it **does not own business policy**.
- Quote and checkout keep **separate paths**; checkout calling the payment adapter is not quote's job.

### Put Code in the Owning Module

Do not push every similar function down into a low-level `shared/common` module just to silence duplication warnings. Doing so can force low-level layers to know names and data from many domains, or force all modules to rebuild a shared library whenever one module needs a change.

A shared library is appropriate only when:

- It has a **relatively stable contract** across consumers.
- Ownership and release/versioning cadence are clear.
- Sharing **eliminates real duplicated knowledge** or provides stable technical capability, not just saving a few lines.
- Consumers can upgrade without unexpected breakage.

When uncertain, **a small amount of simple duplicated code** can be safer than cross-module dependency on the wrong abstraction.

## 9. Do Not Forget Data, Errors, and Boundary Cases

Two snippets looking identical on the **happy path** can diverge in rarer cases:

| Aspect | Mandatory Question Before Merging |
| --- | --- |
| **Missing data** | What do `null`, `Optional.empty()`, empty list, or errors mean in each use case? |
| **Units** | Are both integer VND, or is one cents and one a ratio? |
| **Rounding** | Round down, up, half-up, or per which financial policy? |
| **Time** | Are conditions based on UTC, local date, or periods per `ZoneId`? |
| **State** | Does one side permit `DRAFT` while the other requires `PAID`? |
| **Permissions** | Must owner/tenant authorization differ per action? |
| **Dependency errors** | Is timeout retryable, or uncertain whether side effects occurred? |
| **API compatibility** | Which field/enum/error-code names do legacy clients use? |
| **Concurrency** | Are there race conditions or checks required inside a transaction? |
| **Lifecycle** | Which policy is expected to evolve independently, and by which team? |

A refactoring that removes syntactic duplication while **losing boundary semantics** is a regression. Thus, you must test both **mandatory similarities** and **intentional differences**.

### Example: Same Phrase "No Result" With Different Meanings

- `findById` may return `Optional.empty()` when a query succeeded and no record exists.
- A database call timing out must preserve the error signal, never turning into empty.
- `search` may return an empty list when no items match.

Forcing all cases into `getOrEmpty(...)` creates **duplicated wrong representation** instead of removing redundant knowledge. Decide from actual contracts.

## 10. Do Not Mistake Intentional API-Boundary Repetition for Internal Debt

A DTO or schema may carry both an old field and a new field during migration:

~~~json
{
  "orderId": "OD-123",
  "totalVnd": 250000,
  "amountDueVnd": 250000
}
~~~

At first glance, `totalVnd` and `amountDueVnd` look like "duplicate data". Yet if `totalVnd` is used by v1 clients, keeping both fields can be a **compatibility safeguard** during transition.

What to align on:

1. Do both fields share **the exact same semantics and unit** during the support window?
2. Is data pulled from **the same source**, avoiding separate calculations that drift?
3. Under which contract is the old field still guaranteed `required`?
4. Which consumers must migrate, and when can the contract narrow?
5. Which contract tests detect accidental removal or semantic shift of either field?

Never apply "DRY says delete one of the two fields" as sufficient reason to break an API. **Compatibility-driven data repetition** differs from **duplicating pricing rules**. Once support ends, remove the old field on a clear schedule.

### Multiple Data Representations Are Not Automatically a Design Flaw

Entities, DTOs, schemas, events, and test fixtures sometimes describe the same concept because they serve **different boundaries**. To prevent drift, use explicit mapping, schema validation, and contract tests. Do not return database entities directly from APIs merely to have "one single model"; doing so can leak internal fields or tightly couple APIs to database tables.

## 11. Distinguishing Code Generation, Templates, and Duplicated Knowledge

Sometimes multiple files look alike because they are generated from one schema, template, or DSL. Hand-editing individual generated files causes code to **drift out of sync with the canonical source**.

Example:

~~~text
Owned OpenAPI / schema
      ├── Auto-generated Java client
      ├── DTOs for other consumers
      └── Contract documentation
              ↓
        Contract tests verify implementation behavior
~~~

Here, eliminating duplicated knowledge does not mean deleting all generated classes. Instead:

- Edit the **canonical source**.
- Regenerate artifacts via a versioned build process.
- Inspect diffs for unintended contract shifts.
- Test compatibility with supported consumers.
- Never hand-edit generated code that the next build overwrites.

Conversely, do not rush to invent code generators for a few short repeated snippets, since generators, templates, pipelines, and debugging generated code carry maintenance costs of their own.

**Decision point:** where does source knowledge live, how are derived copies updated, and can readers verify consistency?

## 12. Using Change History to Spot Duplicated Knowledge

A helpful signal is **shotgun surgery**: changing one policy forces edits across multiple files, layers, and repositories. That can suggest scattered knowledge.

For example, changing VIP discount from 10% to 12% forces edits in:

- `QuoteService`
- `CheckoutService`
- `OrderEmailTemplate`
- `InvoiceBuilder`
- `LoyaltyReport`

Before merging all five into one class, classify them:

- `QuoteService` and `CheckoutService` likely need **the same current pricing policy source**.
- `InvoiceBuilder` likely needs to show **the locked price of the transaction**, not recalculate with current policy.
- `OrderEmailTemplate` likely only displays **stored amounts**, without owning discount logic.
- `LoyaltyReport` likely analyzes historical events under the rules active when those events occurred.

Merging everything into a "compute latest VIP price" function can alter past invoices when policies change—**a severe business bug**.

Thus, "files frequently edited together" is an **investigation signal**, not an automatic license to merge.

### Difference Between Recalculating and Reading Locked Events

- **Open quotes:** may apply current policy, per contract.
- **Incomplete checkout:** must define policy at confirmation and price-lock rules.
- **Issued invoices:** must typically reflect locked values, not mutate with new policies.
- **Historical reports:** must use data/rates valid at transaction time, never assuming all transactions follow today's policy.

When flows read data from different points in time, identical arithmetic expressions do not automatically mean shared knowledge.

## 13. Evidence-Backed Refactoring Sequence

A low-risk method for eliminating duplicated knowledge:

1. **Document current state:** identify matching snippets, callers, observed bugs, or pain points.
2. **State the duplicated knowledge:** write an explicit policy sentence, e.g., "both flows compute VIP using the same threshold and rounding".
3. **List intentional differences:** conditions, data, units, states, permissions, errors, effective times, and API contracts.
4. **Confirm the spec:** with business owners or approved documentation. Never assume legacy code is automatically right.
5. **Add tests before editing:** examples locking correct behavior and preserved differences. For obscure legacy code, use characterization tests for **current state** while marking which behaviors are defects.
6. **Extract the smallest fitting knowledge source:** a clearly named function, policy, or domain type.
7. **Migrate callers incrementally and verify:** avoid swapping every layer at once if hard to diagnose.
8. **Verify real boundaries:** serialization, DB, transactions, permissions, clients, and events if affected.
9. **Remove duplicates once evidence holds:** do not leave both old and new logic around without clear scope/cleanup criteria.
10. **Re-read the design:** can a newcomer see where the policy lives and whether distinct cases stay separate?

~~~mermaid
flowchart TD
    A["Spot duplicated snippet"] --> B{"Same knowledge and reason to change?"}
    B -->|"Unclear"| C["Collect contracts, callers, and boundary examples"]
    C --> B
    B -->|"No"| D["Keep separate policies; share pure utilities if truly needed"]
    B -->|"Yes"| E["Choose policy owner"]
    E --> F["Correctness tests and difference-preserving tests"]
    F --> G["Extract and migrate callers step by step"]
    G --> H["Integration/contract tests and review"]
    H --> I{"Contract and intentional differences kept?"}
    I -->|"Not yet"| J["Adjust/revert changes"]
    J --> F
    I -->|"Yes"| K["Remove duplicates, document decision"]
~~~

**Separating behavioral edits from structural edits** helps reviewers see which bugs were fixed per spec and which parts solely shifted policy ownership. This matters especially when old copies had already drifted apart.

## 14. Choosing Refactoring Techniques by Purpose

| Situation | Potentially Suitable Technique | Risk to Avoid |
| --- | --- | --- |
| Small formula repeated in same class with same meaning | Extract Method | Tiny methods with vague names |
| Same policy used across multiple use cases | Extract Class/Policy | Overly broad shared god-class |
| One use case has a few well-specified variants | Responsibility-based Strategy/Policy | Too many classes for two simple branches |
| Multiple values always travel together with shared invariants | Introduce Value Object | Cramming unrelated domains into one type |
| Multiple mappings follow one schema | Clear mapper or deliberate code generation | Losing per-endpoint options or permissions |
| Callers need old and new contracts during transition | Adapter/Compatibility Layer | Leaving compatibility code forever untracked |
| Similar `if` conditions across two independent domains | **Do not merge policies** | Wrong coupling causing ripple edits |
| Historical logic needs locked prices, new logic needs live policy | Separate reading locked data from policy calculation | Recalculating past transactions with new rules |

A technique is not automatically "best practice" unless it solves a concrete problem. **Placing decision ownership boundaries right** usually matters more than picking a famous design pattern name.

### When Strategy/Policy Helps

If one decision truly has multiple variants sharing **the same input/output contract** and chosen by controlled data or configuration, a small interface can be clearer than nested `if`s:

~~~java
interface ShippingFeePolicy {
    long finalShippingFeeVnd(long originalFeeVnd);
}
~~~

Yet you must define **who selects the policy**, effective scope, and trusted inputs. An interface with only one implementation and no proven axis of variation can complicate design without reducing duplicated knowledge.

## 15. When Sharing Logic Increases Coupling

A `SharedRules` module may look convenient. Yet if it gradually learns about:

- payment statuses,
- staff permissions,
- VIP policies,
- shipping fees,
- partner contracts,
- refund rules,
- JSON responses across APIs,

then every change in one domain can force updates/testing/releases of a shared dependency across all domains.

### Evaluating the Cost of Sharing

Check:

1. **Stability of the shared contract:** does the same name truly keep the same meaning long term?
2. **Independent change cadence:** do domains follow separate release schedules?
3. **Ownership:** which team owns policy changes and approves caller impacts?
4. **Release cost:** how is the shared library versioned; do independent clients upgrade together?
5. **Data/security risk:** could sharing accidentally conflate permissions or sensitive data?
6. **Testability:** are tests present for each consumer and distinct cases?
7. **Comprehension cost:** is navigating a shared abstraction easier than reading two small functions?

One valid option is **reusing a stable algorithmic operation**, while **not reusing independent business decisions**. Or keeping two small, well-tested implementations, accepting a few similar lines to avoid coupling.

> **The goal is not minimizing duplication at any cost; the goal is minimizing cost and risk when understanding, testing, and changing the system.**

## 16. A Decision Table: Merge or Keep Separate?

| Question | Leans Toward **Merge** | Leans Toward **Keep Separate** |
| --- | --- | --- |
| Do both blocks express the same rule? | Share same policy and owner | Only share arithmetic shape |
| When the rule changes, must all places change? | Must change for the same reason | Free to change independently |
| Are input/output contracts uniform? | Same units, errors, nullability, preconditions | Different data, semantics, errors |
| Are there state/boundary differences? | None; or clean variants inside one policy | Key differences that should not be forced together |
| Cost of keeping copies? | Already caused bugs or repeated sync edits | Rarely changes, low risk |
| Cost of shared abstraction? | Small, clear name, stable ownership | Creates cross-dependencies, many booleans or versions |
| Verifiability? | Tests cover policy and every caller | Behavior/callers not yet verified |
| API/data lifecycle? | Safe migration path | Must maintain legacy contracts or historical data |

This is a **discussion framing tool**, not a mechanical scoring sheet. One security or correctness difference can outweigh many "leans toward merge" checkmarks.

## 17. Measuring Refactoring by Modifiability, Not Line Counts Alone

A pull request shrinking 300 lines to 180 lines has not necessarily improved quality if:

- The shared function demands confusing parameters.
- Editing one policy breaks three other use cases.
- Critical errors are no longer expressed clearly.
- Permission and transaction boundaries get blurred.
- Legacy clients can no longer parse JSON.
- Tests pass only because they compare two equally wrong implementations.

More useful evaluation questions:

- For **a new VIP requirement**, how many **decision-owning places** need editing now?
- Does changing shipping policy affect VIP? If so, **why**?
- Do readers know **which policy is the source of truth** and which differences are intentional?
- Do tests catch bugs at thresholds, nulls, boundaries, and real callers?
- Did the new design introduce cross-dependencies or extra reading hops?
- Are API/DB contracts, permissions, and historical data preserved?
- Do review times, CI times, and related defect rates trend down across comparable changes?

You cannot attribute all metric shifts to refactoring from one before/after measurement. Task difficulty, changing requirements, and test environments vary. Tie evidence to **concrete risk-reduction mechanisms**, not just pretty dashboards.

## 18. Common Misconceptions

**"Two similar snippets must always be merged."** Syntactic similarity does not prove shared knowledge; two domains may evolve independently.

**"DRY means only one data representation may exist."** DTOs, schemas, events, and entities may need to exist at distinct boundaries; use mapping and contract tests to stay consistent.

**"More shared classes always improve maintainability."** Wrong abstractions raise coupling, blast radius, and comprehension time.

**"Two policies both use 10%, so they must share one constant."** Equal rates today do not guarantee the same reason to change.

**"Extract Method is always an improvement."** Extracting without meaningful names or slicing logic into too many fragments hurts readability.

**"Moving logic into a shared helper eliminates duplication."** If the helper has vague responsibilities, many flags, and knows too many domains, it merely **hides** duplicated knowledge behind an abstraction.

**"Refactoring can silently fix bugs along the way."** Fixing defects and structurally preserving behavior are two change types needing clear tests, descriptions, and reviews.

**"If quote and checkout return the same number, both must be right."** Two implementations can be equally wrong; an independent spec-based oracle is required.

**"Changing together in git history is enough proof to merge."** Historical invoices and live quotes may change during the same campaign yet must obey different point-in-time rules.

**"Deleting old fields is more DRY, so clients don't matter."** Public APIs carry compatibility contracts; sometimes keeping two fields is intentional.

**"A bit of duplicate code is always severe technical debt."** Duplicate line count is a signal to inspect, not an automatic measure of impact.

**"Merging use cases reduces testing."** When use cases keep important differences, they still need boundary tests of their own.

## 19. Practice Exercises

### Exercise A — Identifying Duplicated Knowledge

Two methods both apply a VIP discount from 1,000,000 VND, one in quoting and one in checkout. Complete the following:

1. Write **one policy sentence** both methods must obey.
2. Identify the bug that occurs when one side uses `>` and the other uses `>=`.
3. Name a shared policy and identify which callers consume it.
4. State one **spec-oracle** test and one test verifying both callers.
5. Explain why consolidating the policy does not mean merging the two use cases.

### Exercise B — Keeping Two Distinct Cases Separate

`VipPricingPolicy` and `ShippingCampaignPolicy` both divide by 10. Tomorrow the shipping campaign rises to 20%, while VIP stays 10%.

Complete the following:

1. Point out each policy's **reason to change**.
2. Explain why a shared `DiscountManager` with multiple flags creates risk.
3. Propose how to keep names/types/contracts separate while reusing truly stable math utilities if warranted.
4. Write two tests showing VIP policy **does not change** when shipping fees change.
5. State when a shared percentage helper makes sense.

### Exercise C — Never Recalculate History

An invoice report stores `amountDueVnd` locked at sale time. Someone suggests using the latest `VipPricingPolicy` to recalculate all invoices because "we shouldn't repeat the formula".

Explain why this can be a severe bug, distinguish **current policy** from **locked events**, and propose what data to store and what tests to write.

### Exercise D — Evaluating a Multi-Boolean Abstraction

You encounter:

~~~java
long adjust(long value,
        boolean isRefund,
        boolean isShipping,
        boolean isVip,
        boolean isPartner,
        boolean special);
~~~

Identify responsibilities likely mixed together, compare "keeping several separate policies" vs. "using a strategy interface", and pick a direction based on explicit assumptions. Do not default to Strategy solely because multiple flags exist.

### Exercise E — Compatibility-Aware Refactoring Roadmap

A JSON response returns `totalVnd` to many legacy clients. The team wants to standardize internally on `amountDueVnd` and remove pricing math from controllers.

Draft a small plan covering:
- shared policy source;
- data mapping, field names, and unit meanings;
- logic tests and contract tests;
- provider/consumer rollout ordering;
- criteria to retire the old field;
- rollback approach if clients still depend on the old contract.

## 20. Self-Check Questions

1. How does DRY focusing on duplicated knowledge differ from detecting identical lines of code?
2. What is "a single source of truth" for a business decision?
3. Why might two blocks computing `value / 10` need to stay separate?
4. How does the question "change together for the same reason" help evaluate refactorings?
5. In the VIP example, how do the current defect and duplication debt differ?
6. Why must you confirm the specification before unifying two diverging implementations into one?
7. Which bug type can a test asserting only `quote == checkout` miss?
8. In testing, what is an independent oracle and why is it necessary?
9. Does keeping shipping fee policy separate violate DRY? Explain via ownership and lifecycle.
10. Name three signs that `CommonUtils` or `DiscountManager` has become overly generic.
11. Should you extract a shared function if callers must pass multiple unused `null` parameters? Why or why not?
12. Why are auto-generated code and boundary DTOs not necessarily duplicated knowledge to delete?
13. Which edge cases must be checked before merging two monetary policies?
14. Why should historical invoices never be recalculated automatically using the latest VIP policy?
15. How can you reduce shotgun surgery without stuffing every responsibility into one class?
16. What should you verify regarding transactions, permissions, and API compatibility after refactoring?
17. When can a little duplication be better than a shared abstraction?
18. What are signs of successful refactoring besides fewer lines of code?
19. What contract and ownership properties does a cross-module shared library need?
20. When does Strategy help express variants, and when does it merely add complexity?

## Key Takeaways

**Refactoring to eliminate duplicated knowledge means giving each decision a clear owner, not forcing every look-alike snippet into one function.** Identify what **must change together** and what **is free to change independently**, then preserve distinct cases with meaningful names, types, policies, and contracts. Protect both similarities and differences with tests; separate refactoring from bug fixes; check API boundaries, historical data, permissions, and side effects. A good refactoring helps the next maintainer know **where to edit, why to edit, and what must never change accidentally**—that is its lasting contribution to code quality.
