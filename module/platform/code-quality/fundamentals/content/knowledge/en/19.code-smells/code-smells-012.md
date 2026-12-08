# Distinguishing Local Code Smells From Design or Requirement Causes

A long method, deeply nested `if`s, or a snippet copied in three places is commonly recognized as a **code smell**. A team may extract methods, remove duplicate code, and rename variables so the code looks tidier. Yet a few weeks later, the exact same business bug reappears somewhere else. Sometimes the reason is that the team only fixed **the visible symptom in code**, while the root cause lay in **design boundaries**, **rule ownership**, or **unsettled requirements**.

In the **Code Smells** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson helps distinguish local symptoms from broader problems so source code becomes **reliable, understandable, and easy to change**. Not every code smell proves a bug; not every code smell calls for a massive redesign. What matters is finding **evidence-backed root causes**, fixing at the right level, and verifying that required behavior holds.

## 1. A Code Smell Is a Signal to Investigate, Not a Verdict

A **code smell** is a sign in code structure or expression suggesting code may be hard to understand, hard to modify, error-prone, or hard to test. Examples:

- Long, heavily branched methods or excessive parameter lists.
- Similar logic appearing in multiple locations.
- One class holding multiple unrelated responsibilities.
- Code deeply coupled to another class's internal data.
- A small change forcing edits across many modules.
- Variable or method names failing to convey business meaning.

Some signs can be detected by static analysis tools, yet **high complexity, high line count, or duplicated code does not prove the system is wrong**. A valid algorithm can be long because it handles many specified cases; two snippets may look alike today yet belong to two independent workflows that change for different reasons.

### 1.1. Three Concepts Not to Confuse

| Concept | Meaning | Example |
| --- | --- | --- |
| **Symptom** | Observable difficulty happening in practice | Three places calculating shipping fees return different results |
| **Local code smell** | Suspicious sign inside a function/class/file | Two similar conditionals, an ambiguous `total` variable |
| **Potential root cause** | Actual factor causing the symptom to arise and recur | No single owner of the policy, or spec failed to clarify pre- vs. post-discount amount |

A **root cause** does not have to be a single cause. One bug may stem from ambiguous requirements **and** a design creating multiple rule copies **and** tests missing boundary values. Examine evidence and relationships among factors rather than forcing every issue under one label.

### 1.2. Three Levels of Resolution

| Level | Common Problems | Potentially Suitable Actions | Action Limits |
| --- | --- | --- | --- |
| **Local code** | Confusing names, deep nesting, tangled expressions | Rename, extract pure calculations, guard clauses, improve tests | Cannot resolve an unclear business rule |
| **Design** | Rules duplicated across flows, wrong dependency direction, overlapping responsibilities | Clarify ownership, place contracts at boundaries, extract adapters, reduce coupling | If two teams still interpret requirements differently, clean design still computes wrong answers |
| **Requirements / contract** | Unclear thresholds, conflicting precedence, undefined failure cases | Clarify specs, decision tables, acceptance criteria, versioning | Clear docs still produce bugs if code does not conform |

A **refactoring** strictly means changing internal structure while **preserving committed behavior**. When current behavior itself is wrong or the spec must change, clearly separate **requirement changes / bug fixes** from refactoring, instead of calling every edit "code cleanup".

## 2. The Same Code Smell Can Stem From Different Causes

The table below gives **candidate hypotheses to test**, not rules saying "if you see smell X, the cause is definitely Y".

| Observed Sign | Local Hypothesis | Design Hypothesis | Requirement Hypothesis | Evidence to Gather |
| --- | --- | --- | --- | --- |
| 200-line method | Unnamed steps | One use case carrying too many responsibilities | Flow has many cases with unsettled precedence | Branch table, reasons to change, path tests |
| Same condition in 4 places | Convenient copy-paste during quick fix | No component owns the policy | Teams received inconsistent requirements | Compare inputs/outputs, edit history, spec source |
| Deeply nested `if`s | Unclear phrasing | Multiple policies crammed into one class | Precedence and exceptions never articulated | Decision table, boundary examples, rule owner |
| Class with many dependencies | Poor initialization or method layout | Mixing orchestration with infra details | Unclear responsibility split across systems | Dependency graph, change propagation |
| Many Boolean parameters | Hard-to-read call sites | Missing state model/type | Unnamed business concept | Valid combinations, flag names and meanings |
| One edit touches 10 files | Refactoring failed to consolidate variants | Shotgun surgery from coupling | One product change genuinely affects 10 contracts | Classify edited files by reason |
| Bloated `shared` code | Disorganized shared helpers | Sharing internal models across boundaries | Two business domains forced to share one concept | Data mappings, change lifecycles per domain |

In practice, **diagnosing the level before picking a technique** avoids two extremes: patching a few lines when the issue is structural design, or rewriting the architecture over an unreadable variable name.

## 3. Walkthrough Scenario: Two Shipping-Fee Calculation Paths

Suppose a system has two business paths:

1. **Quoting** before the customer clicks place order.
2. **Checkout** and recording the total payable.

An initial user requirement only stated:

> "Members get free shipping on orders reaching 500,000 VND."

This sentence is **not clear enough** to write two consistent implementations: is subtotal evaluated before or after vouchers? Is exact 500,000 included? Does express delivery qualify for free shipping? What do non-members pay?

### 3.1. Local Code Shows Duplication and Drift

These are **illustrative buggy snippets**, not recommended designs.

In the quoting path:

```java
// QuoteService, illustrative snippet only
long shippingFeeVnd = 15_000L;
if (member && merchandiseSubtotalVnd >= 500_000L) {
    shippingFeeVnd = 0L;
}
```

In the checkout path:

```java
// PlaceOrderService, illustrative snippet only
long payableVnd = merchandiseSubtotalVnd - voucherDiscountVnd;
long shippingFeeVnd = 15_000L;
if (member && payableVnd > 500_000L) {
    shippingFeeVnd = 0L;
}
```

Both snippets can pass formatters, compilers, and style checkers. The obvious smell is **duplicated fee-waiver logic**. Yet the deeper issue is that they describe **two different policies**:

- Quoting evaluates **pre-voucher subtotal** and includes the exact threshold.
- Checkout evaluates **post-voucher subtotal** and **excludes** the exact threshold.

### 3.2. Evidence Separating Three Kinds of Discrepancies

| Subtotal | Voucher | Post-Voucher | Member? | Quoted Fee | Checkout Fee | Question to Settle |
| ---: | ---: | ---: | --- | ---: | ---: | --- |
| 600,000 | 100,000 | 500,000 | Yes | 0 | 15,000 | Is exact threshold included? Check pre- or post-discount? |
| 550,000 | 100,000 | 450,000 | Yes | 0 | 15,000 | Can a voucher disqualify free shipping? |
| 500,000 | 0 | 500,000 | Yes | 0 | 15,000 | Is `>=` or `>` right? |
| 400,000 | 0 | 400,000 | Yes | 15,000 | 15,000 | Both implementations matching on regular cases is not enough |
| 700,000 | 0 | 700,000 | No | 15,000 | 15,000 | Is membership required? |

Testing solely with one dataset at 400,000 VND misses the discrepancy. Writing 20 more unit tests with similar inputs still cannot resolve the missing **business truth**.

### 3.3. Possible Causal Chain

```mermaid
flowchart TD
    A["Symptom: quote differs from checkout"] --> B["Two places have similar fee conditions"]
    B --> C{"Consistent spec exists?"}
    C -- "No" --> D["Clarify pre/post voucher, threshold, delivery speed"]
    C -- "Yes" --> E["Compare differences against contract"]
    D --> E
    E --> F{"Who owns the policy?"}
    F -- "Unclear" --> G["Establish policy ownership and contract"]
    F -- "Clear" --> H["Fix non-conforming implementations"]
    G --> H
    H --> I["Test behavior and policy call boundaries"]
```

The diagram shows that **the duplication smell is the starting point for investigation**, not the final answer. Simply running "Extract Method" inside each class makes two clean helpers that still disagree. Merging both snippets into a shared helper **before confirming the policy** risks centralizing **a wrong rule** in one place.

## 4. Lock Down the Business Contract Before Restructuring

Suppose the product owner confirms an **illustrative policy**:

- Merchandise subtotal and voucher discount are non-negative; voucher cannot exceed subtotal.
- The amount checked for free shipping is **subtotal after voucher**.
- **Member** customers, **standard delivery**, with post-voucher amount **500,000 VND or more** get free shipping.
- Express delivery always costs **30,000 VND**, ineligible for free shipping.
- All remaining standard-delivery cases cost **15,000 VND**.
- Total charge = post-voucher subtotal + shipping fee; must not return overflowed totals.
- This is a quote calculation; it does not reserve inventory, write to DB, or capture payment.

These are **explicit assumptions for the example**, not a universal store policy.

### 4.1. Build a Decision Table as the Source for Tests

| ID | Delivery Speed | Member | Post-Voucher Subtotal | Shipping Fee |
| --- | --- | --- | --- | ---: |
| R1 | EXPRESS | Any | Valid | 30,000 |
| R2 | STANDARD | Yes | `>= 500_000` | 0 |
| R3 | STANDARD | Yes | `< 500_000` | 15,000 |
| R4 | STANDARD | No | Any valid value | 15,000 |
| R5 | Any | Any | Invalid money input | Reject before producing result |
| R6 | Any | Any | Total exceeds `long` | `ArithmeticException` |

A **decision table** resolves the requirement-level cause: teams get one testable source of expectations. Only afterward should you design an owner enforcing the policy.

### 4.2. Place the Policy in a Clearly Responsible Component

Java 17 example, file `ShippingFeePolicy.java`:

```java
package com.example.codesmells;

import java.util.Objects;

public final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 15_000L;
    private static final long EXPRESS_FEE_VND = 30_000L;

    public enum DeliverySpeed {
        STANDARD, EXPRESS
    }

    public record Request(
            long merchandiseSubtotalVnd,
            long voucherDiscountVnd,
            boolean member,
            DeliverySpeed deliverySpeed) {

        public Request {
            Objects.requireNonNull(deliverySpeed, "deliverySpeed");
            if (merchandiseSubtotalVnd < 0
                    || voucherDiscountVnd < 0
                    || voucherDiscountVnd > merchandiseSubtotalVnd) {
                throw new IllegalArgumentException("invalid amounts");
            }
        }
    }

    public record Quote(
            long payableVnd,
            long shippingFeeVnd,
            long totalChargeVnd) {}

    private ShippingFeePolicy() {}

    public static Quote calculate(Request request) {
        Objects.requireNonNull(request, "request");

        long payableVnd = request.merchandiseSubtotalVnd()
                - request.voucherDiscountVnd();

        long shippingFeeVnd;
        if (request.deliverySpeed() == DeliverySpeed.EXPRESS) {
            shippingFeeVnd = EXPRESS_FEE_VND;
        } else if (request.member() && payableVnd >= FREE_THRESHOLD_VND) {
            shippingFeeVnd = 0L;
        } else {
            shippingFeeVnd = STANDARD_FEE_VND;
        }

        long totalChargeVnd = Math.addExact(payableVnd, shippingFeeVnd);
        return new Quote(payableVnd, shippingFeeVnd, totalChargeVnd);
    }
}
```

**Why does this structure make sense?**

1. `Request` enforces validity of amounts and delivery speed right at creation. Fee logic need not repeat validation at every call site.
2. Names `voucherDiscountVnd` and `payableVnd` state clearly which amount is tested; `DeliverySpeed` enum avoids confusing Boolean flags.
3. Express delivery and free standard shipping have **explicit precedence**.
4. `Math.addExact` catches overflow instead of returning negative wrong totals.
5. The component performs pure calculation, knowing nothing of HTTP, JDBC, or order state stored in DB.
6. Quoting and checkout can **share the same fee contract** without duplicating threshold expressions.

Extracting a policy does not mean **every** rule needs its own class. Extraction brings value here because the policy is called from **multiple business paths**, prone to drift, and has its own reason to change.

### 4.3. Policy Usage Boundaries Still Must Supply the Right Data

Conceptual example:

```java
// In the quoting path:
ShippingFeePolicy.Quote preview =
        ShippingFeePolicy.calculate(pricingRequest);

// In the checkout path, after confirming pricing inputs:
ShippingFeePolicy.Quote committed =
        ShippingFeePolicy.calculate(confirmedRequest);
orderStore.save(orderId, committed.totalChargeVnd());
```

Variables and `orderStore` above are **illustrative glue snippets**, not a complete program. The critical guarantee is that both paths invoke **the same policy with semantically identical data**.

**Watch a deeper issue:** if quoting uses a voucher at T1 while checkout runs after the voucher expired at T2, two valid calls to the exact same policy can still return different answers. Clarify contracts for **pricing timestamp, voucher validity, policy version, and which amounts lock at checkout**. Moving math into a shared class does not automatically solve temporal or transactional consistency.

## 5. Testing to Separate Symptom Fixes From Root-Cause Fixes

Once requirements are settled, create behavioral tests independent of internal `if` structure and helpers.

File `ShippingFeePolicyTest.java` using JUnit 5, in the same package:

```java
package com.example.codesmells;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeePolicyTest {
    @ParameterizedTest
    @CsvSource({
        "STANDARD, true,  499999, 0,      15000",
        "STANDARD, true,  500000, 0,          0",
        "STANDARD, true,  500001, 0,          0",
        "STANDARD, true,  600000, 100000,     0",
        "STANDARD, true,  600000, 100001, 15000",
        "STANDARD, false, 600000, 0,      15000",
        "EXPRESS,  true,  600000, 0,      30000"
    })
    void feeMatchesApprovedBusinessTable(
            ShippingFeePolicy.DeliverySpeed speed,
            boolean member,
            long subtotalVnd,
            long voucherVnd,
            long expectedFeeVnd) {

        var request = new ShippingFeePolicy.Request(
                subtotalVnd, voucherVnd, member, speed);

        var quote = ShippingFeePolicy.calculate(request);

        long expectedPayableVnd = subtotalVnd - voucherVnd;
        assertEquals(expectedPayableVnd, quote.payableVnd());
        assertEquals(expectedFeeVnd, quote.shippingFeeVnd());
        assertEquals(expectedPayableVnd + expectedFeeVnd,
                quote.totalChargeVnd());
    }

    @Test
    void negativeOrExcessiveVoucherIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingFeePolicy.Request(
                        100_000L, -1L, true,
                        ShippingFeePolicy.DeliverySpeed.STANDARD));

        assertThrows(IllegalArgumentException.class,
                () -> new ShippingFeePolicy.Request(
                        100_000L, 100_001L, true,
                        ShippingFeePolicy.DeliverySpeed.STANDARD));
    }

    @Test
    void overflowIsRejectedInsteadOfProducingWrongTotal() {
        var request = new ShippingFeePolicy.Request(
                Long.MAX_VALUE, 0L, false,
                ShippingFeePolicy.DeliverySpeed.EXPRESS);

        assertThrows(ArithmeticException.class,
                () -> ShippingFeePolicy.calculate(request));
    }
}
```

Expected values derive from the **confirmed policy table**. In the chosen passing cases, test additions do not overflow `long`; out-of-range cases are tested separately.

This suite protects **local calculation**. It **does not yet prove** the HTTP quote path and order-persistence path pass matching inputs or policy versions. Add integration tests at **both call sites** and verify JSON mapping, voucher data, membership info, timing, and transactions when those participate in the real system.

### 5.1. Post-Fix Evidence Matrix

| Root-Cause Hypothesis | Post-Change Evidence Needed | Verification Type |
| --- | --- | --- |
| `>` caused exact-threshold bug | `500_000` case gets free shipping per rule R2 | Policy unit test |
| Two places calculate fees separately | No duplicate condition copies remain in quote and checkout | Policy ownership and dependency review |
| Voucher evaluated at inconsistent times | Both paths supply contract-consistent data and timestamps | Integration/contract test |
| Total can overflow | `Math.addExact` and boundary case protected | Unit test |
| Policy changes unseen by clients | Timestamp/version contract and locked amounts documented | Spec review, API contract, regression test |

With this matrix, the team does not merely ask "did we remove duplicate code?" but "**does the bug class that forced this fix still have any way to recur?**".

## 6. Diagnosing Code Smells by Root-Cause Layer

A practical method is stepping through **three rings of questions**, from near to far.

### Ring A — Local Code

Inspect inside one method or class:

- Are there names hiding purpose?
- Are there branches, loops, or expressions forcing readers to hold too much context?
- Is input validation or error handling repeated?
- Is mutable state, exception behavior, or a side effect hidden?
- Can an operation be tested via public behavior?

**Suitable measures** when the cause is truly local: rename, name meaningful conditions, remove redundant branches, extract coherent methods, or separate pure math from I/O.

### Ring B — Design and Dependencies

If the smell spans methods/classes/modules:

- Is one rule decided in **multiple places**?
- Which component owns the rule and invariants?
- When changing one condition, which modules break **due to unnecessary coupling**?
- Must a business class know HTTP/SQL types or another system's internal data?
- Do circular calls, shared schemas, or shared state prevent components from changing independently?
- Does a "shared helper" genuinely share semantics everywhere it is called?

**Suitable measures** may include transferring ownership, creating contracts for callees, extracting adapters, or consolidating rules in a clearly responsible place. Avoid creating dozens of new classes just to shrink per-class line counts.

### Ring C — Requirements, Semantics, and Decision Processes

If similar discrepancies keep recurring or tests lack clear answers:

- Are **terms and units** officially defined?
- Are thresholds inclusive or exclusive? Which rule takes precedence?
- On failure, are partial outcomes allowed or must all state stay untouched?
- Who defines what "completed order", "member", or "paid" means?
- Are two teams serving **the same bounded context** or two contexts with different meanings?
- Do requirement changes accompany updates to docs, tests, and API contracts?

**Suitable measures** include locking down business examples, decision tables, pre/postconditions, ownership, and requirement-change review gates. Without settled answers, automated refactoring risks standardizing the wrong behavior.

## 7. Situations That Commonly Mislead Refactorers

### 7.1. "Duplicated Code" That Is Actually Two Different Rules

Two modules share the same condition:

```java
return amountVnd >= 500_000L;
```

One module checks **free shipping**, while the other sets **refund approval threshold**. Both numbers match today, yet are governed by **two distinct policies** whose thresholds can change independently.

Merging them into `CommonRules.isAboveLimit(...)` creates **accidental coupling**. Updating the shipping threshold can unintentionally alter refund approvals. Here the "text duplication" smell is insufficient to justify a shared abstraction.

**Right question:** do both snippets share the same meaning, owner, reason to change, and lifecycle? If not, current duplication may be acceptable.

### 7.2. "Long Method" Because the Domain Has Many Valid States

A case processor may handle multiple document types, verification states, and legal exceptions. A long method can be hard to read, yet slicing into 30 helpers does not help if **states and transition rules** are not clearly modeled.

Investigation steps:

1. Build a state and transition-rule table.
2. Distinguish independent conditions from precedence-ordered conditions.
3. Create a clearly responsible model or policy if variant count genuinely warrants it.
4. Test valid and rejected state transitions.
5. Only then choose method/class structures expressing them more clearly.

**A long-method smell may signal a missing domain model**, not merely a missed Extract Method.

### 7.3. "Class with Too Many Dependencies" When Orchestration Roles Are Unclear

A `CheckoutCoordinator` calling pricing, inventory, payment, and order repositories can have high fan-out because it genuinely **orchestrates** the workflow. Do not automatically treat high fan-out as wrong. Check whether that class only coordinates via contracts or also embeds SQL logic, email sending, promotion math, and vendor quirks.

Splitting excessively into coordinators calling each other in circles makes flow harder to trace. A better measure is **separating decision points from execution mechanics**, rather than forcing every class below three dependencies.

### 7.4. "Many Boolean Parameters" Because the State Model Was Never Settled

Example:

```java
price(order, true, false, true);
```

Bare `true`/`false` values obscure intent. Replacing them with enums, records, or value objects improves readability. Yet if states carry constraints — e.g. "express delivery cannot use a fixed scheduled delivery window" — merely swapping Booleans for enums **does not guarantee** eliminating invalid combinations. Define **valid states** and enforce them via constructors, validation, or proper types.

### 7.5. "One Change Edits Many Files" Is Not Always Shotgun Surgery

Adding a new payment method may require updating API contracts, domain logic, adapters, schemas, tests, and docs. That is a **real consequence of the change**. *Shotgun surgery* warrants investigation when a localized change forces edits across many spots **without a sound contractual reason**, usually because one decision was scattered.

To evaluate, classify each edited file: required update by business meaning, or avoidable internal coupling edit?

### 7.6. "We Need Microservices Because the Module Is Too Big"

A large package does not mean services must be split. Splitting into microservices turns in-memory calls into **network calls, retries, timeouts, and distributed consistency**. If ownership and data boundaries are still murky, splitting processes makes debugging harder.

Start by organizing boundaries inside a **modular monolith**, clarifying contracts and data ownership. Consider separate services only when independent deployment, operations, scaling, or organizational needs justify the cost.

## 8. From Code Smell to Falsifiable Root-Cause Hypotheses

A helpful observation is not "this class is ugly so rewrite it", but a **testable hypothesis**.

Example:

> "Shipping fee mismatches occur because quoting and checkout keep two copies of the policy. If we settle a decision table and share one policy, identical valid inputs will yield identical decisions across both paths; threshold changes will only edit that policy and its tests."

This hypothesis can be **falsified**: if after adopting a shared policy, outputs still diverge because vouchers expire between quoting and checkout, the root cause was not fully addressed. That is progress, not failure: we narrowed scope and uncovered a timing issue.

### 8.1. Using "5 Whys" as a Prompt, Not a Rigid Formula

An illustrative question chain:

1. **Why** did quote and checkout differ? Because fee conditions differed.
2. **Why** did conditions differ? Because each path implemented the policy itself.
3. **Why** did each implement it? Because rule ownership and a shared API were never defined.
4. **Why** was it never defined? Because during development, requirements were handed out screen-by-screen without cross-flow rules.
5. **Why** wasn't this caught? Because tests used common examples rather than boundary cases or cross-flow consistency tests.

This is a **hypothesis chain needing confirmation from edit history and docs**, not a guarantee that "asking five times always finds the root cause". An incident can have multiple causal branches; instead of forcing a linear chain, map causes or analyze across responsibilities, data, and time.

### 8.2. Gathering Evidence in the Right Places

| What to Confirm | Useful Evidence | Limitation |
| --- | --- | --- |
| Logic is truly duplicated | Fee calculation sites and call paths | Identical code strings do not prove identical semantics |
| Actual behavior differs | Same inputs through both paths and observed outputs | Timestamps or configs might differ |
| Which business rule is right | Specs, owner decisions, approved boundary tables | Existing code is not an independent oracle |
| Changes routinely spread | Diffs and file lists across multiple edits | Many files may be valid contract updates |
| Recurring bugs | Bug reports, regression tests, missing test gaps | A few bugs do not prove statistical trends alone |
| Refactoring helped | Fewer duplicate owners, passing boundary tests, clearer reviews | Line reduction alone is insufficient proof |

**Smell counts** or static warning totals are only **investigation prioritization signals**, not direct measures of business value.

## 9. Choosing Fixes Matching the Root-Cause Level

| Primary Evidence | Preferred Change Direction | Risk If Fixing at Wrong Level |
| --- | --- | --- |
| Tangled names/branches, clear contract, single use site | Local refactoring, renaming, guard clauses | Creating unneeded classes/interfaces |
| Same policy in many places drifting | Establish ownership, share policy/contract | Merging two policies with different lifecycles |
| Domain class imports concrete JDBC/HTTP | Extract adapters, depend on needed contracts | Adding indirection without reducing data coupling |
| Deep `if` layers from missing formal state | Define state machine/decision table, then improve structure | Splitting helpers still fails to enforce valid transitions |
| Unclear thresholds, units, or precedence | Settle specs and test oracles first | Standardizing wrong behavior |
| Outputs differ because data changes over time | Snapshot/version contracts, transactions, consistency | Same policy still gives different answers on different inputs |
| Duplicate actions from timeouts/retries | Idempotency contracts, reconciliation, explicit states | Renaming or splitting methods never stops duplicate side effects |

**You do not have to pick only one action.** A quoting bug may require: (a) settling requirements; (b) placing policy in the right owner; (c) fixing passed data; (d) adding unit and integration tests. What to avoid is dumping everything into one giant PR where no one can tell where the bug was actually fixed.

### 9.1. Safe Vertical Slices Process

1. **Record observed symptoms:** inputs, outputs, environment conditions, call sites.
2. **Recover expected contract:** find requirements, confirm boundaries and discrepancies.
3. **Add regression tests for the real bug:** verify across public boundaries before fixing.
4. **Classify issues:** local, design, requirements; note remaining uncertainties.
5. **Apply the smallest effective change:** separate bug fixes from refactorings when feasible.
6. **Review dependency direction and ownership:** are rules consolidated where consistency is mandatory?
7. **Check error paths and real data:** are side effects, versions, transactions, or retries impacted?
8. **Run suitable tests and review results:** unit, integration, contract, or end-to-end as scoped.
9. **Record decision rationale:** why the new design is easier to change, and which similarities were intentionally left separate.
10. **Monitor after change:** do similar bugs stop recurring, do policy updates take less time, did over-abstraction introduce new smells?

Merely changing structure and seeing green tests is not enough if tests never covered **the original discrepancy class**.

## 10. A Testing Matrix Proving the Root Cause Was Fixed

When changing a policy shared across multiple flows, structure verification as follows:

| Verification Level | Focus | Example |
| --- | --- | --- |
| **Policy unit tests** | Same input produces right decision, boundary cases, invalid inputs | `payable = 500_000` gets free standard shipping for members |
| **Adapter/use-case unit tests** | Calls policy within proper scope; no separate custom formula | `QuoteService` and `PlaceOrderService` pass right inputs |
| **Integration tests** | Voucher, membership, and pricing versions flow accurately from DB/API to policy | Both paths receive consistent valid state and yield matching results |
| **Contract tests** | Clients know when quoted vs. checkout prices may differ | Schema, error codes, and semantics of "price changed" notices |
| **End-to-end tests** | Order flow from quote to checkout handles differences properly | When voucher expires, prompts re-confirmation instead of silently charging differently |
| **Regression monitoring** | Does quote/checkout mismatch recur on live data? | Track confirmation incidents, separating rule bugs from data issues |

**One test is not evidence for every layer.** Policy unit tests cannot prove databases lock properly at checkout; database integration tests do not prove clients understand time-varying pricing policies.

## 11. When Should a Code Smell Be Left Alone?

Not every smell deserves fixing right now. Prioritize by **risk**, **change frequency**, **blast radius**, **test difficulty**, and **safe-modification cost**.

| Situation | Potentially Reasonable Decision | Reason |
| --- | --- | --- |
| Complex yet stable, well-tested algorithm | Leave as is or improve docs only | Major refactoring carries disproportionate risk |
| Two similar branches in independent business domains | Keep separate, document ownership | Avoid false coupling |
| Ambiguous variable name in widely used API | Preserve compatibility, add adapters or migration plan | Direct rename breaks clients |
| Large class edited constantly, causing frequent regressions | Prioritize splitting responsibilities with evidence | High recurrence risk |
| Tool reports 100 style warnings in generated code | Adjust generator config or scan scope | Never hand-edit files that will be regenerated |
| Long yet pure, clear helper used in one place | Split only if it improves comprehension/testing | Fewer lines do not guarantee easier maintenance |

A decision **not to fix yet** should still document rationale if the smell touches significant risk. "Leave it because no bug was seen yet" differs from "reviewed, boundaries understood, tests in place, and refactoring cost assessed as outweighing current benefit".

### 11.1. Do Not Treat Tool Metrics as the End Goal

High cyclomatic complexity, rising duplicated lines, or high class dependency counts are signals worth examining. Yet:

- A valid policy with many rules may legitimately need many branches.
- Coincidentally repeated code lines need not share semantics.
- A coordinator with many dependencies can match its responsibility.
- Splitting a method just to lower a score can increase file-switching for readers.
- Silencing warnings via broad suppressions does not make the system safer.

The goal is **reducing real comprehension difficulty and change risk**, not hitting arbitrary numeric thresholds.

## 12. Applied Exercise: A Refund Service with Multi-Level Smells

**Scenario:** a Java refund system shows these symptoms:

- `refund()` is around 180 lines, mixing order checks, refundable-amount math, payment gateway calls, DB updates, and email sending.
- Web and mobile each wrote their own "refundable within 30 days" check; web includes day 30, mobile excludes it.
- Both teams have not agreed whether "30 days" starts from **order placement**, **payment**, or **delivery**; timestamps arrive in different timezones.
- When the payment gateway times out, clients send a new request with a different request ID, occasionally issuing duplicate refunds.
- Three copies exist of the remaining-refundable-amount formula.
- Tests primarily verify `refund()` calls internal helpers, rarely testing post-failure states.

Analyze:

1. **Classify each symptom** into local smell, design issue, or requirement gap. Which symptoms may have multiple causes?
2. **Write at least five questions to settle** with the business owner: start event, end cutoff, timezone, handling exact day 30, partial refunds, payment states, and retries.
3. **Propose a contract** covering preconditions, success postconditions, rejected cases, and uncertain state on payment timeout.
4. **Map responsibility direction:** which component owns refund eligibility policy, refundable amount, orchestration, and payment adapter?
5. **List at least six behavioral tests**: before/on/after day cutoff, amount over limit, unpaid order, timeout, repeated request ID, and concurrent race between two refunds on the same balance.
6. **Design two safe change slices:** prioritize boundary conditions and specs first, then structural refactoring; explain why fixing helpers first can leave contradictions intact.
7. **Evaluate outcomes:** beyond fewer lines, what evidence confirms duplicate refunds and web/mobile rule drift no longer recur?

**Self-check hints:** long `refund()` is a local smell that may reflect mixed responsibilities. Two ways of counting "30 days" cannot be solved merely by renaming functions because **the anchor timestamp and boundary rule remain ambiguous**. Two refund formulas and client-side policy duplicates signal missing **shared rule ownership** if they genuinely share the same domain. Timeouts represent an uncertain-outcome state needing stable request IDs, idempotency/reconciliation, and data safeguards; merely slicing `refund()` into small helpers will not prevent double refunds.

## 13. Common Misconceptions

| Misconception | Why It Falls Short | Better Mindset |
| --- | --- | --- |
| "When you see duplicate code, always merge it." | Syntactically similar blocks may differ in semantics and lifecycle | Check shared reason to change and owner |
| "Long methods should be split as small as possible." | Can increase function-hopping and obscure relationships | Name meaningful responsibilities and protect flow |
| "Good naming fixes code smells." | Code can still depend across wrong boundaries or ambiguous rules | Examine responsibilities and contracts too |
| "Having an interface means good design." | An interface can leak JDBC, merely shifting coupling | Check dependency direction and changeability |
| "One shared rule fixes every discrepancy." | The shared rule may be wrong or receive inputs from different points in time | Settle specs, data consistency, and call-site tests |
| "Green tests prove refactoring is safe." | Tests may miss boundaries, post-error state, or integration | Check oracles and right risk layers |
| "Static analysis flagged a smell so fix it now." | Tools lack full requirements and context | Prioritize by risk, churn, and evidence |
| "Microservices solve every large class." | Can amplify network and distributed-data problems | Establish bounded contexts and ownership first |
| "Recurring bugs mean someone wrote bad code." | The system may lack specs, reviews, or ownership | Analyze processes and verification systems too |
| "Once one cause is found, stop." | Data, timing, and retry causes may still remain | Keep hypotheses open and confirm with varied evidence |

## 14. Takeaways

- **A code smell is a signal to investigate**, not automatic proof of a bug or root cause.
- **Distinguish three levels**: local (expression), design (responsibilities/dependencies), requirements (rules/contracts).
- **Confirm right behavior before consolidating logic**. Two differing buggy copies do not turn into one right policy simply by extracting them.
- **Use real data, decision tables, and boundary cases** to locate discrepancies; examine data, time, and I/O boundaries as well.
- **Choose fixes at the right level**, avoiding over-abstraction or unnecessary whole-system redesigns.
- **Verify the root cause is resolved**, rather than counting deleted lines, lower complexity scores, or cleared warnings.
- **Not every smell must be fixed immediately**: weigh risk, reasons to change, and safe-rollout cost.

A valuable refactoring does more than make code **look cleaner**. It helps the team understand **why bugs easily occur, where rules must be decided, which contracts must hold, and what evidence shows the change solved the right problem**. Only when local symptoms are distinguished from design or requirement causes do improvements genuinely make code more reliable and easier to change.
