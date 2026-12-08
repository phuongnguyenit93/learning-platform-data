# Code Duplication: Distinguishing Syntactic Duplication From Knowledge Duplication

Two Java methods may contain nearly identical statements. A quality tool flags both as **duplicated code** and reports a rising duplication rate. The knee-jerk reaction is "extract a shared function to cut down lines." Yet if those two methods belong to **two independent business rules**, merging them can cause every change to one rule to affect the other.

Conversely, two code blocks may differ in loops, variable names, and conditional syntax while implementing the **exact same free-shipping policy**. Text-based duplication detectors may miss them, while maintainers must update both places whenever the policy changes. That form of duplication is more dangerous than sharing a few similar-looking lines.

In the **Quality Metrics** chapter of `CODE_QUALITY_FUNDAMENTALS`, we learn how to measure **code duplication**, distinguish **syntactic duplication** from **knowledge duplication**, and use metrics as signals to ask questions rather than targets to minimize at all costs. This topic directly supports assessing whether source code is **reliable, understandable, and easy to change**.

After this lesson, you will be able to read a duplication report in proper scope, spot business rules duplicated across forms, decide when to extract an abstraction, write tests protecting a refactor, and explain the tradeoffs of shared code.

## 1. "Duplication" Does Not Have Only One Meaning

When saying code is duplicated, distinguish at least two perspectives:

- **Syntactic duplication:** Two or more source fragments look identical or structurally close enough for a tool to detect via text, tokens, or syntax trees.
- **Knowledge duplication:** The same **rule, decision, invariant, or authoritative fact** is represented and maintained independently in multiple places. When that fact changes, updating one spot and missing another risks divergence.

These perspectives relate, yet **they are not equivalent**:

| Situation | Looks syntactically duplicated? | Knowledge duplication? | Way to think about it |
| --- | --- | --- | --- |
| Two places both write "VIP customers get free shipping" | Yes | Yes, if the same policy applies | Find policy owner and centralize the decision |
| Two validators share condition syntax but check two independent IDs | Yes | Not necessarily | Verify requirement sources and reasons each changes |
| One place uses `if`, another uses ternary for the same fee threshold | Maybe not | Yes | Prioritize eliminating multiple representations of the same rule |
| Identical generated code across multiple files | Yes | Knowledge usually lives in generator/schema | Manage the generator, not necessarily the generated files |
| Two self-contained tests build the same sample data | Yes | Unclear | Weigh clarity and test independence |
| Two services keep unsynchronized copies of exchange-rate rules | Not necessarily | High risk | Clarify authoritative source and data-sync contract |

Here "knowledge" does not mean facts inside a developer's head. In software design, it means **a decision or rule the system must reflect accurately**, such as:

- Shipping fees and free-shipping thresholds.
- Maximum allowed order quantities.
- Definition of the "paid order" state.
- Currency or timezone conversion rules.
- API contract structures or resource permissions.

A **single source of truth** is the authoritative home for a specific decision. The goal is not cramming all data into one central class, but avoiding **multiple unsynchronized implementations of the same decision**.

### What Does DRY Refer To?

The **Don't Repeat Yourself (DRY)** principle is often oversimplified as "never repeat lines of code." The deeper point is avoiding **repeating authoritative knowledge** across a system. If one rule must be updated in three places, the chance of missing one rises even if those three snippets look completely different syntactically.

However, DRY does not demand forcing every similar-looking snippet into a helper. A wrong abstraction can **force two independent responsibilities to change together**, creating its own quality cost.

## 2. Levels of Similarity Tools Can Detect

Duplication detectors typically search for **code clones**—segments matching or closely resembling each other under comparison rules. Technical literature classifies clones in various ways; exact names and algorithms vary by tool.

A common classification model:

| Category | Indicator | Example | Measurement limit |
| --- | --- | --- | --- |
| **Exact or near-exact text (often called Type 1)** | Differs mainly in whitespace, comments, formatting | Copy-pasting an `if` block and assignments | Easy to spot, doesn't tell why the code matches |
| **Same structure, renamed identifiers/constants (often called Type 2)** | Different identifiers/literals but same pattern | Two loops summing list values | Might be two independent business rules |
| **Near-similar with added/removed/edited statements (often called Type 3)** | Most parts match, some statements differ | Two order checks with one extra exception step | Requires checking if differences are intentional or bugs |
| **Behaviorally/semantically equivalent (often called Type 4)** | Different syntax performing the same behavior | `if/else` vs. `?:` for the same policy | Very hard to detect syntactically; requires semantic context |

**Type 1–4 labels are a reference model, not default capabilities of every tool.** Token-based detectors cannot usually determine whether two syntactically different snippets represent one business rule. Even stronger analyzers can mistake two behaviors that happen to match on sample data for identical rules.

Example of two ways to write the same condition:

```java
// Form A
long feeVnd = (vip || subtotalVnd >= 300_000L)
        ? 0L : 30_000L;

// Form B
long feeVnd = 30_000L;
if (subtotalVnd >= 300_000L) {
    feeVnd = 0L;
}
if (vip) {
    feeVnd = 0L;
}
```

These snippets can **differ enough in tokens** to evade a detector, yet if both enforce the **same shipping policy**, they duplicate knowledge. Conversely, two methods sharing `for` loops, `Objects.requireNonNull`, or `try-with-resources` patterns do not prove there is a shared policy to merge.

## 3. Measuring Code Duplication: What the Numbers Say and Miss

Tools can report duplicated blocks, clone groups, duplicated lines, affected files, or duplication percentages. Metric names and counting depend on the tool and configuration: some count lines, some count tokens, and minimum match lengths and ignore rules vary.

An **illustrative** definition of line-based duplication density:

\[
\text{Duplicated line rate (\%)} =
\frac{\text{Lines classified by the tool into duplicated blocks}}
{\text{Total lines within the measured scope}}
\times 100
\]

You must know which lines the tool counts and how blocks are defined. Never take figures from two different tools and assume identical denominators and detection criteria.

### 3.1. Example: Reading a Report

Suppose a tool analyzes an agreed scope of **2,000 lines**, classifying **160 lines** as duplicated:

\[
\frac{160}{2\,000}\times100 = 8\%
\]

The **8%** result is a signal to inspect the blocks flagged by the tool. It **does not mean** 8% of code contains bugs, nor that deleting 160 lines improves quality by exactly 8%.

If the same measurement after refactoring reports **100 duplicated lines** out of **1,900 lines**, the rate is roughly:

\[
\frac{100}{1\,900}\times100 \approx 5.26\%
\]

Dropping from 8% to about 5.26% may reflect useful consolidation. Yet it can also result from changing detection algorithms, excluding a directory, or wrapping two independent snippets in a convoluted abstraction. **Inspect the diff and behavior, not just the percentage.**

### 3.2. Mandatory Questions Before Comparing

| Question | Why does it matter? |
| --- | --- |
| **What is the scope?** | Production sources, tests, generated files, migrations, and examples may be treated differently |
| **What is the unit?** | Lines, tokens, blocks, or clone groups cannot be arbitrarily summed or compared |
| **How is normalization done?** | Does the tool ignore whitespace, comments, variable names, constants, or similar structures? |
| **What is the detection threshold?** | A 4-line match goes unreported if the tool requires a larger minimum block |
| **Did tool version/config change?** | Percentages can shift even when code stays untouched |
| **Whole codebase or only new code?** | Historical baselines and newly introduced duplication answer different questions |
| **Did rate rise from new clones or a smaller denominator?** | Deleting non-duplicated code raises the percentage even when duplicated lines stay constant |
| **Do flagged clones share the same knowledge?** | This decides whether to refactor or leave separate |

Thus, a good report includes **affected paths/blocks, measurement criteria, and contextual interpretation**. Numbers only prioritize where to read; they cannot replace engineering judgment.

### 3.3. Syntactic Duplication Metrics Differ From Knowledge Duplication Evidence

Once a rule is identified, you can count **how many places represent that rule**. For example:

- The policy "VIP customers get free shipping" appears in `QuoteCalculator`, `CheckoutCalculator`, and a reporting job.
- When the fee threshold changes, all three spots need edits.
- The risk is not matching line counts, but **three change points for one decision**.

The number of rule locations uncovered in review is not an automated metric like duplicated-line rate; it is **maintenance evidence**. Add co-change history, out-of-sync bug history, and rule-change frequency to set priorities.

## 4. How to Spot Knowledge Duplication: "Same Reason to Change?"

Suppose you see two similar snippets. Before extracting a helper, ask:

1. **Same rule or two distinct rules?** For example, "free-shipping eligibility" and "voucher eligibility" may share a threshold today while belonging to two independent policies.
2. **Who owns the decision?** One team managing shipping policy, or two separate business teams?
3. **When requirements change, must both change together?** If yes, that strongly signals unified knowledge to centralize.
4. **Are exceptions truly identical?** Does one branch have special rules for partners, campaigns, or transaction history?
5. **Do both share preconditions and units?** Same VND amount or different currencies, before or after discounts?
6. **What dependencies will sharing introduce?** Do two modules need to build and release independently?

Asking **"same reason to change?"** is usually more helpful than **"same structure?"**.

A practical check is looking at requirement history: if across multiple policy changes both places needed edits together, knowledge duplication is more likely. Still, **co-change history alone is not proof**—they might have been edited together during a broad refactor. You still need domain understanding.

### 4.1. Similar Code That Should Not Be Merged Too Quickly

Illustrative requirements:

- `WarehouseZoneCode` currently follows pattern `AA-123`.
- `CouponBatchCode` currently also follows pattern `AA-123`.

Both use the same regex:

```java
import java.util.Objects;

record WarehouseZoneCode(String value) {
    WarehouseZoneCode {
        Objects.requireNonNull(value, "value");
        if (!value.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("Invalid warehouse zone");
        }
    }
}

record CouponBatchCode(String value) {
    CouponBatchCode {
        Objects.requireNonNull(value, "value");
        if (!value.matches("[A-Z]{2}-[0-9]{3}")) {
            throw new IllegalArgumentException("Invalid coupon batch");
        }
    }
}
```

Identical regexes **do not prove** two rules share one piece of knowledge. Warehouse zone formats might change due to warehouse operations, while coupon batch formats change due to marketing. Merging them into `CommonCodeValidator` solely because they look alike today means changing one format later risks breaking the other.

What can be shared more safely:

- Standard libraries or APIs for **regex matching**, if genuinely beneficial.
- A shared constant or validator **only when the domain contract declares both follow one authoritative identifier standard**.

In this example, keeping two separate constructors may be the right design: **repeating a few characters avoids coupling two independent decisions**.

### 4.2. When Similar Code Is Genuine Shared Knowledge

If a single schema mandated by an authoritative body governs multiple record types, and **every schema update must apply simultaneously**, copying the rule across places is knowledge duplication. A shared parser/validator with a clear contract is then worth considering.

Therefore, **never decide from line count or matching regexes alone**. Understand the decision owner and change lifecycle.

## 5. Java Example: Two Differently Written Copies of Shipping Policy

Suppose a system has two flows:

- `QuoteCalculator` computes total price on a quote.
- `CheckoutCalculator` computes total price at purchase confirmation.

By assumption in this example, both **must apply the same shipping fee policy** maintained by sales operations:

- VIP customers get free shipping.
- Standard customers with subtotal from **300,000 VND** get free shipping.
- Standard customers below threshold pay **30,000 VND**.
- Subtotal is non-negative; addition must not silently overflow `long`.

### 5.1. Before: Duplicated Knowledge Despite Different Syntax

```java
// Before refactoring: two classes in the same package.
final class QuoteCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = (vip || subtotalVnd >= 300_000L)
                ? 0L : 30_000L;

        return Math.addExact(subtotalVnd, fee);
    }
}

final class CheckoutCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        long fee = 30_000L;
        if (subtotalVnd >= 300_000L) {
            fee = 0L;
        }
        if (vip) {
            fee = 0L;
        }

        return Math.addExact(subtotalVnd, fee);
    }
}
```

Both classes use **different conditional structures** to decide the exact same fee. A syntactic detector might flag partial similarity or nothing at all depending on its algorithm. Under the stated business requirements, both hold **copies of the same policy**.

Consequence: if the free threshold rises to 350,000 VND, a maintainer might update `QuoteCalculator` and forget `CheckoutCalculator`. Customers then see one fee in quotes and a different fee at checkout. This is a **knowledge inconsistency bug**, not a cosmetic line-count issue.

### 5.2. After: One Owner of the Decision, Multiple Consumers

Extract the policy into a class with a clear responsibility:

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long calculate(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return (vip || subtotalVnd >= FREE_THRESHOLD_VND)
                ? 0L : STANDARD_FEE_VND;
    }
}

final class QuoteCalculator {
    private final ShippingFeePolicy shipping;

    QuoteCalculator(ShippingFeePolicy shipping) {
        this.shipping = java.util.Objects.requireNonNull(shipping);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        long fee = shipping.calculate(subtotalVnd, vip);
        return Math.addExact(subtotalVnd, fee);
    }
}

final class CheckoutCalculator {
    private final ShippingFeePolicy shipping;

    CheckoutCalculator(ShippingFeePolicy shipping) {
        this.shipping = java.util.Objects.requireNonNull(shipping);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        long fee = shipping.calculate(subtotalVnd, vip);
        return Math.addExact(subtotalVnd, fee);
    }
}
```

In this version:

- `ShippingFeePolicy` **owns the free-shipping condition and standard fee**.
- `QuoteCalculator` and `CheckoutCalculator` **use the policy** without duplicating thresholds.
- Policy changes focus on one place and its tests.
- Both calculators still share `subtotal + fee`. In this lesson, that could be viewed as a **shared total formula**, yet do not rush to abstract it further if each calculator may soon acquire distinct responsibilities or outputs. Assess whether they share a change contract.

**Technical note:** The before and after code are **two independent alternatives for comparison**, not meant to coexist in the same package with colliding class names. The example uses Java 17 and assumes VND integer amounts with `long`. Multi-currency apps require distinct models and rounding rules.

### 5.3. Before and After Diagram

```mermaid
flowchart LR
    subgraph BEFORE["Before: two sources of the rule"]
        Q1["QuoteCalculator<br/>threshold 300,000, fee 30,000"]
        C1["CheckoutCalculator<br/>threshold 300,000, fee 30,000"]
    end
    subgraph AFTER["After: one source of the rule"]
        Q2["QuoteCalculator"] --> P["ShippingFeePolicy<br/>owns threshold/fee"]
        C2["CheckoutCalculator"] --> P
    end
```

Before refactoring, two blocks holding the same information had to change together. Afterward, both depend on a shared contract. **This is an intentional tradeoff:** lower policy-drift risk in exchange for coupling both flows to `ShippingFeePolicy`. If the two flows genuinely need different policies in the future, design distinct boundaries instead of forcing them to share all rules.

### 5.4. Tests Protecting the Refactor

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void standardCustomerPaysBelowThreshold() {
        assertEquals(30_000L, policy.calculate(299_999L, false));
    }

    @Test
    void thresholdIsInclusive() {
        assertEquals(0L, policy.calculate(300_000L, false));
    }

    @Test
    void vipGetsFreeShippingBelowThreshold() {
        assertEquals(0L, policy.calculate(50_000L, true));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculate(-1L, false));
    }

    @Test
    void quoteAndCheckoutUseSamePolicy() {
        QuoteCalculator quote = new QuoteCalculator(policy);
        CheckoutCalculator checkout = new CheckoutCalculator(policy);

        assertEquals(329_999L, quote.totalVnd(299_999L, false));
        assertEquals(329_999L, checkout.totalVnd(299_999L, false));
        assertEquals(300_000L, quote.totalVnd(300_000L, false));
        assertEquals(300_000L, checkout.totalVnd(300_000L, false));
        assertEquals(50_000L, quote.totalVnd(50_000L, true));
        assertEquals(50_000L, checkout.totalVnd(50_000L, true));
    }
}
```

These JUnit 5 cases verify:

- Boundaries `299_999` and `300_000`, catching `>` vs. `>=` mistakes.
- VIP rule takes precedence below the threshold.
- Quote and checkout totals apply the same policy across chosen scenarios.
- Negative input is rejected.

**Limitations:** These tests do not prove both real HTTP flows are wired to use `ShippingFeePolicy`, verify prices come from a trusted catalog, or test order persistence and payment. Add integration/contract tests at those boundaries.

### 5.5. Why "Fewer Duplicated Lines" Is Not the Only Outcome

The "after" version still has matching lines across both calculators. Trying to eliminate **all** similarity might push quote and checkout total logic into one shared helper. That only pays off if **both flows truly share the same total-calculation contract and will evolve together**.

Real-world requirements often diverge:

- Quotes display estimated totals without locking prices.
- Checkout re-validates prices, inventory, promotions, taxes, or processing fees at commit time.

Forcing both flows into a "one-size-fits-all" helper full of flags blurs boundaries. **The core lesson is consolidating truly shared decisions, not forcibly merging every structurally similar block.**

## 6. Knowledge Duplication Happens Outside Java Methods Too

Some impactful duplication **never appears as two matching Java blocks**:

### 6.1. Same Limit Defined Across Multiple Layers

For example, a web form caps item quantity at 20, the backend uses constant 30, and the database enforces another limit. Users see the UI allow an input that the API rejects, or two tiers allow different quantities.

If all three numbers represent **one single product rule**, they must stay synchronized under an explicit authoritative contract. This does not mean JavaScript and Java must import the same constant file; across technologies you can use schemas, server-published metadata, config generated from one source, or contract tests to prevent drift.

**Do not confuse "single source of truth" with "only one copy of bytes exists at runtime."** Multiple copies can exist for caching, deployment, or cross-tech reasons as long as generation, updates, and verification derive from one authoritative source.

### 6.2. Same Business State Expressed Differently

One service defines an order as "paid" when `status == PAID`, while another checks `paidAt != null`. If the system requires these criteria to match, maintaining both without contract verification invites bugs. If they carry distinct semantics, **do not** force them together simply because they usually agree.

Ask: where is the official rule, how are state transitions updated, and if payment fails midway, can the two checks diverge?

### 6.3. API Schemas, Documentation, and Tests

An API has Java DTOs, an OpenAPI spec, field tables in docs, and JSON examples. These representations serve different audiences, yet editing them independently invites drift.

Ways to reduce knowledge duplication:

- Generate docs or clients from an authoritative schema where appropriate.
- Use contract tests verifying the real provider satisfies the schema and key expectations.
- Update docs, examples, and tests **within the same change** when contracts evolve.
- Clearly distinguish illustrative examples from mandatory rules.

Do not cram all documentation formats into one giant file just to avoid repeating words. The goal is keeping **the same meaning** synchronized.

### 6.4. Rules Copied Across Microservices

Two independently deployed services may need part of the same policy, yet using a **shared library** introduces release and version coupling.

Options include: a versioned library, a dedicated policy service, a published schema/rule generating artifacts, or distributed data with an update mechanism. No choice is universally right. Weigh network latency, availability, ownership, independent deployability, and required consistency.

If a rule demands immediate consistency in financial transactions, async config replication to two places may fall short. If it is slowly changing reference data, versioned caches with refresh may fit better.

## 7. When to Extract an Abstraction vs. Keep Code Separate?

Make the decision by weighing **three factors together**:

1. **Shared knowledge:** Do the two blocks represent **one single decision**?
2. **Change boundary:** Whenever that decision changes, must both update identically?
3. **Dependency cost:** Will sharing introduce unwanted coupling, special-case flags, or tangled deployment order?

If both share knowledge, change together, and allow a clean abstraction, **extraction is justified**. If they merely share surface structure, keeping them separate and observing longer is often better.

| Signal | Usually suitable approach |
| --- | --- |
| Same fee formula owned by one policy, applied across flows | Extract `ShippingFeePolicy` with clear API and dedicated tests |
| Two validators share regex syntax but belong to independent standards | Keep separate boundaries; do not merge just for looks |
| Identical pure data-transformation algorithm with stable contract | Consider a shared function with clear name and types |
| A proposed helper needs flags like `isQuote`, `isCheckout`, `isAdmin` | Rethink responsibilities; the abstraction may merge unrelated concepts |
| Two tests build similar setup data but stay readable self-contained | Keep some duplication; share fixtures only when clearly helpful |
| Matching generated code across many files | Edit the generator/schema source, not hand-editing generated output |
| Old and new migrations look structurally similar | Be careful: historical migrations may need immutability to reproduce systems |
| Two services need the same rule but deploy independently | Decide by ownership, versioning, contracts, and consistency needs |

### 7.1. Risk of Premature Abstraction

A helper like:

```java
long calculate(
        long amount,
        boolean specialCustomer,
        boolean useNewRules,
        boolean quoteMode,
        boolean roundUp) {
    // Many branches serving diverging business flows.
    return amount; // Illustrates API shape only, not fee calculation.
}
```

can cut duplicated lines while multiplying behavioral combinations to reason about. Callers must understand five parameters, and every new branch risks altering existing ones. **Lower duplication percentage does not guarantee a more maintainable API.**

A better design usually names classes by responsibility: `ShippingFeePolicy`, `QuoteCalculator`, `CheckoutCalculator`, and small genuinely shared contracts.

### 7.2. Never Erase Business Differences Just to "Deduplicate"

If one policy version applies to committed orders and another applies to open quotes, they may intentionally differ by effective time, rule version, or customer agreement. Forcing both onto the **current policy** can corrupt historical orders.

Before merging, verify:

- Units and effective timing of the rule.
- Which policy version applies to existing/historical data.
- Whether methods have distinct side effects or transaction needs.
- Compatibility requirements with APIs and stored data.

A safe abstraction may need **explicit versioning or policy snapshots stored with the transaction**, not just a global constant.

## 8. How Code Duplication Affects Quality

Code duplication is not automatically a bug, yet it raises concrete risks.

### 8.1. Drift During Changes

When a decision has multiple implementations, editing one spot and forgetting another produces inconsistent behavior. This is especially severe for access policies, billing, transaction state, or expiration rules.

### 8.2. Comprehension and Review Cost

Readers must compare near-identical blocks to spot **what differs intentionally**. If a difference is actually a missed update, reading takes longer and bugs hide more easily.

### 8.3. Testing and Maintenance Cost

One bug fix across multiple copies can require multiple edits and duplicate test updates. Extracting into a shared module can reduce duplicate rule tests, though consumers still need tests proving they **invoke the right abstraction** and honor its contract.

### 8.4. Coupling Risk From Bad Consolidation

Pushing similar snippets into a shared library can couple modules that have no reason to change together. The problem shifts from **syntactic duplication** to **entangled responsibilities**.

Hence, duplication analysis must accompany **cohesion, coupling, testability, and change risk**. The goal is safe modification, not 0% duplication.

## 9. Using Duplication Detectors in Code Reviews

Static tools quickly find snippets showing copy-paste signs. Use their output inside an investigation workflow.

### 9.1. Triaging Findings

For each clone group, determine:

- **Where is it?** Same class, two modules, tests, generated files, or migrations?
- **What matches?** Just loop/boilerplate structure, or also constants, conditions, and error messages?
- **What rule is expressed?** Who owns this decision?
- **Are there intentional differences?** Such as tenant, market, or contract version handling?
- **Change frequency and impact?** If one threshold changes, how many spots must update?
- **Where should it be fixed?** Extract a policy, introduce a domain type, generate from schema, or keep as is?

Do not treat the tool as having "given the answer." It mainly **points to places worth reading**.

### 9.2. Watch Out for False Positives and False Negatives

**Maintenance false positive:** Two `try-with-resources` blocks look alike yet handle different data sources, owners, and failure modes. The tool correctly flags matching syntax, yet they are not shared knowledge to merge.

**Business false negative:** Two formulas share a threshold using different structures or technologies. The tool stays silent, while code review or change history reveals both must update together when policy shifts.

No token-matching tool can fully grasp **business ownership, history, and intent behind every piece of code**.

### 9.3. Compare Against a Consistent Baseline

When tracking duplication on a dashboard:

1. Fix the tool, version, and configuration—or annotate changes clearly.
2. State the scope: production, tests, generated files, exclusions.
3. Track both **duplicated line count** and **percentage**, since the denominator can change.
4. Distinguish **legacy** duplication from newly introduced duplication.
5. Link metrics directly to blocks needing review, not just a colored badge.
6. Document accepted decisions when similar blocks have valid reasons to stay separate.
7. Verify refactoring effects with tests and real edits.

A **quality gate** on new code helps prevent copy-paste accumulation. Yet if a gate measures only syntactic duplication, it cannot replace reviewing duplicated business rules. And if enforced rigidly, teams may reshape code just to slip past the gate.

## 10. Measuring and Prioritizing: A Hypothetical Report Example

Suppose a module produces these findings:

| Finding group | Syntactic similarity | Same knowledge? | Impact | Initial decision |
| --- | --- | --- | --- | --- |
| A. `QuoteCalculator` and `CheckoutCalculator` fee thresholds | Medium | **Yes**, per confirmed policy | Quote diverges from checkout when threshold updates | Prioritize consolidating policy and adding tests |
| B. Two regexes for warehouse zone and coupon batch | High | **Unclear / likely independent** | Coupling risk if merged wrongly | Verify owners; keep separate for now |
| C. Mapper files generated from one schema | High | Knowledge already lives in schema/generator | Manual edits get overwritten or drift | Do not edit generated files; manage the source |
| D. Two tests building the same 3-line fixture | High | Unclear | Refactoring may hurt test readability | Keep if it keeps tests self-contained |
| E. Two services computing "paid" via different rules | Low | Likely same rule | Corrupted financial/access state | Investigate contract; prioritize by risk |

**There is no absolute ranking by line count alone.** Group E may outrank Group C despite minimal syntactic overlap because it affects payment state. Priority should combine:

- **Impact if wrong:** lost money, leaked data, wrong notifications, or merely higher maintenance cost.
- **Likelihood of change:** is the rule edited often or expanding across products?
- **Number of knowledge locations** and existing drift.
- **Refactoring difficulty** and regression-testing capability.
- **Post-merge dependencies:** packages, library versions, deployments, or API contracts.

### When You Lack Permission to Edit All Copies

If two services belong to different teams and cannot unify policies right away, reduce risk via **contract tests, shared verification datasets, rule versioning, and coordinated change workflows**. That is an interim measure; if tight consistency is required, establish proper ownership boundaries long-term.

## 11. Safe Workflow for Refactoring Knowledge Duplication

Once you confirm multiple spots hold the same decision, proceed as follows:

1. **Specify the official rule.** Write it in domain language, clarifying conditions, inputs, units, exceptions, and the authoritative owner.
2. **List all known usage points.** Look beyond tool-flagged clones: check differently structured variants, configs, docs, and related APIs within scope.
3. **Pin down current behavior.** Write characterization tests for boundaries, failures, and differences to preserve. If copies already drifted, decide which is right rather than merging arbitrarily.
4. **Choose the abstraction owner.** A policy class, domain module, schema, central config, or authoritative service—depending on architecture.
5. **Replace call sites incrementally.** Design a clear API, maintain compatibility if needed, and avoid leaking unrelated infrastructure details.
6. **Test at multiple levels.** Unit tests for the shared rule; consumer tests verifying proper usage; integration/contract tests across apps, data stores, or deployments.
7. **Re-measure and review boundaries.** Check whether fewer duplicated lines came with fewer knowledge sources; check coupling, complexity, and behavior.
8. **Update documentation and change procedures.** Record where the policy lives, how to verify it, and when to revisit the design.

You do not need a rigid eight-step ceremony for a few minor lines. The point is **never merging blindly by visual shape**, especially for rules governing data, money, or access control.

### A Decision Flow

```mermaid
flowchart TD
    A["Tool/reviewer spots similar code"] --> B{"Do both express the same decision?"}
    B -->|"No / unclear"| C["Keep boundaries, gather evidence"]
    B -->|"Yes"| D{"Same reason to change and contract?"}
    D -->|"No"| E["Clarify differences, avoid wrong abstraction"]
    D -->|"Yes"| F{"Appropriate owner and sharing mechanism?"}
    F -->|"Yes"| G["Extract rule + regression tests"]
    F -->|"Not yet"| H["Use versioning/contract tests, plan transition"]
    G --> I["Re-measure + check coupling and behavior"]
    C --> I
    E --> I
    H --> I
```

These questions help avoid both extremes: **treating all matching code as a bug** or **ignoring all duplication out of fear of abstraction**.

## 12. Mistakes When Optimizing Duplication Metrics

### 12.1. Treating "0% Duplication" as the Sole Goal

A 0% rate does not guarantee maintainability. One bloated helper full of flags and branches can defeat clone detection while making every edit ripple across consumers. Evaluate the metric alongside abstraction quality and contract clarity.

### 12.2. Renaming Variables or Reordering Statements to Pass Gates

If the goal is merely evading the detector, knowledge stays duplicated. Changing surface syntax without unifying the policy source does not lower drift risk when rules evolve.

### 12.3. Copying Because "It's Only a Few Lines"

Repeating a few lines can be fine when they belong to independent responsibilities. Yet **small size does not make duplicated rules harmless**. The two operators `>=` and `>` on a monetary threshold cause major bugs despite a one-character difference.

### 12.4. Extracting Helpers Before Understanding Differences

If two flows have subtle exceptions the author missed, refactoring can silently delete a valid rule. Check real scenarios, tests, and domain owners first.

### 12.5. Overly Broad Base Classes or Generic Helpers

Inheriting just because classes share a few lines creates rigid hierarchies. A shared function with too many parameters or an interface modeling everything carries heavy costs too. **Abstract around behavior and reasons to change**, not line count.

### 12.6. Inspecting Only Java Clone Reports

Rules can be duplicated across Java, frontend code, SQL, JSON schemas, configs, and docs. Scanning only `.java` files cannot replace reviewing related knowledge sources.

### 12.7. Ignoring Post-Consolidation Coupling Risks

Moving a rule into a shared module requires checking release lifecycles, ownership, error handling, and compatibility. If updating one policy forces two formerly independent services to deploy in lockstep, coupling cost may have risen.

### 12.8. Deleting Generated Code or Historical Migrations to Lower Percentages

This optimizes the wrong target. Manage generated code via generators/schemas; keep historical migrations immutable to reproduce data states reliably. Metric exclusions should be **documented, consistent, and justified**, not tweaked whimsically to beautify dashboards.

## 13. Code Review Checklist for Duplication Reports

For every flagged block, verify:

1. **What is being compared?** Same language, tool version, scope, and measurement unit?
2. **What kind of clone is it?** Exact copy, renamed, near-similar, or semantically similar?
3. **What rule is expressed?** Is it an owned decision or merely syntactic boilerplate?
4. **Do both places share a reason to change?** Is there evidence from requirements and edit history?
5. **Are boundaries and exceptions truly identical?** Any currency, timing, tenant, or version differences?
6. **What dependencies will sharing introduce?** Import direction, shared libraries, API versions, or independent deployment?
7. **Can behavior be protected by tests?** Policy unit tests, consumer tests, integration/contract tests as needed?
8. **Is there a better alternative to deleting code?** Generating from schema, policy objects, or central config data?
9. **After editing, who owns the rule?** Will others know where to update and what to check?
10. **Is quality improvement real?** Fewer knowledge sources and policy-drift bugs, or only a lower duplicated-line percentage?

A helpful review comment reads:

> "The tool flagged these two blocks, but they validate two identifier types with separate owners. Before merging validators, let's confirm whether both genuinely share one standard and change together."

Or:

> "These two fee calculations differ in syntax yet enforce the same sales-ops threshold. Let's extract the threshold and free-shipping condition into one policy with boundary tests."

These comments focus on **decisions to maintain**, not merely demanding a lower score.

## 14. Self-Assessment Exercises

**Question 1.** A tool reports 12% duplicated lines in a module. Can we conclude the module is "12% lower quality"?

*Hint:* No. The metric reflects one syntactic counting method under specific scope and settings; it measures neither bug rate nor overall quality. Inspect the clone groups and context.

**Question 2.** A team renames variables and splits one `if` into two `if`s, making the detector stop flagging duplication. Has knowledge duplication disappeared?

*Hint:* Not necessarily. If both snippets still enforce the same policy and must update together when it changes, knowledge duplication persists despite different syntax.

**Question 3.** Two regexes currently match, but two independent business teams own them. Must we create `CommonValidator`?

*Hint:* No. Confirm whether the standard is truly shared or coincidental. Merging can create coupling so changing one rule disrupts the other.

**Question 4.** `QuoteCalculator` and `CheckoutCalculator` write the same shipping fee rule differently and once drifted during a threshold update. What does this indicate?

*Hint:* Strong knowledge duplication: one decision maintained in multiple places. Identify the policy owner, consolidate into an appropriate shared policy/contract, and add boundary tests.

**Question 5.** After refactoring, duplication drops from 8% to 5%, yet the new helper has seven boolean flags and many branches. Can we conclude the refactor was good?

*Hint:* Not yet. Assess readability, cohesion, coupling, behavioral combinations, testing cost, and whether consumers actually belong together.

**Question 6.** A `List` in two tests holds the same three products. Should we extract a `GlobalTestFixture` for every test?

*Hint:* Not necessarily. Self-contained tests are often clearer and less coupled to global fixtures. Share only when representing a stable shared concept that improves clarity.

**Question 7.** The same max-quantity rule sits in Java backend and JavaScript frontend. Because they use different languages, can it still be knowledge duplication?

*Hint:* Yes—assuming it is not impossible just because of different languages, it is wrong to dismiss it. If it is one product rule, drift risk remains. Consider an authoritative schema/config source and contract tests rather than sharing binaries.

**Question 8.** Why might a code generator emit many matching lines that maintainers should not edit individually?

*Hint:* Knowledge lives in the template/schema. Editing generated files risks being overwritten; edit the source and regenerate consistently.

**Question 9.** Two independently deployed services need the same fee policy. Should they always share a common Java library?

*Hint:* No single answer fits all. Weigh versioning, ownership, release schedules, consistency requirements, coupling, and contract testing; a shared library is just one option.

**Question 10.** A module has 100 duplicated lines out of 1,900 measured lines. What is the duplication rate under Section 3's illustrative definition?

*Hint:* `100 / 1,900 × 100 ≈ 5.26%`. State the scope and denominator, and do not interpret this number as the code's defect level.

**Question 11.** A report does not flag two places computing "paid order" using two different conditions. Does that prove there is no knowledge duplication?

*Hint:* No. Syntactic clone detectors miss structurally different representations; analyze business rules and decision points against domain contracts.

**Question 12.** After centralizing two fee calculations into one policy, all policy unit tests pass. Can we delete all quote and checkout tests?

*Hint:* No. Verify consumers invoke the policy properly and pass data across real boundaries; policy unit tests do not prove system wiring or inputs.

## Key Takeaways

**Code duplication is a helpful metric for finding copy-paste candidates, not a direct measure of knowledge duplication or overall quality.** Syntactic duplication is similarity in code shape; knowledge duplication is having multiple representations of the same decision or rule that must stay synchronized. They can occur together or separately.

When evaluating a clone, ask **"is this the same fact, owned by the same decision-maker, that must change together?"**. If yes, consider a single policy owner with a clear contract and protective tests. If not, keeping responsibilities separate can beat merging just to lower a percentage.

Pairing metrics with **change context, impact, cohesion, coupling, tests, and operational evidence** helps teams avoid both risky copy-pasting and premature abstraction—making source code **reliable, understandable, and safer to change**.
