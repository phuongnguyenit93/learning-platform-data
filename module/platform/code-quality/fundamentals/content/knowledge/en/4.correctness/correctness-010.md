# Distinguishing Missing Specifications from Wrong Implementations

A feature produces results that dissatisfy users. The development team immediately edits code and adds tests. Yet after deployment, the product owner says: “That's not the rule we wanted.” The issue may lie in **an implementation failing to follow a defined rule**, in **a specification failing to define a needed rule**, or in **both**.

In the **Correctness** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, distinguishing these causes helps us write reliable code, explain system behavior, and evolve software under control. A failing test merely shows actual output differed from what the test expected; before concluding the code is wrong, you must know **where that expectation came from and whether it is valid**.

## 1. How Specifications, Implementations, and Correctness Relate

A **specification** states *what* the system must do—for example, business rules, input preconditions, expected outcomes, error behavior, and constraints that must not be broken. Specifications can exist as documents, API contracts, acceptance criteria, input/output examples, or decisions confirmed by authorized stakeholders.

An **implementation** is the code and configuration realizing those rules. **Correctness against a specification** means the implementation's behavior satisfies what was specified within the scope under consideration.

Two common problem types:

| Aspect | Missing or Unclear Specification | Wrong Implementation |
| --- | --- | --- |
| Nature | No rule clear enough to determine the right result for a case | An applicable rule exists, yet code produces a non-conforming outcome |
| Key question | “How *must* this case be handled?” | “Why does the program *not do* what was agreed?” |
| Typical evidence | Two interpretations are both plausible under existing docs; missing boundary or exception decisions | Confirmed requirement with reproducible input and actual output violating it |
| First action needed | Clarify and record the rule with decision-makers | Reproduce discrepancy, isolate root cause, and fix code |
| Risk of misclassifying | Guessing policy and writing tests that lock in an unapproved choice | Adding documentation only while the real bug persists |

**Brief contrast examples:**

- Requirement clearly states “each account may have at most 5 open orders,” yet code permits creating a 6th: **wrong implementation**.
- Requirement says only “limit open orders” without stating the limit: **missing specification**.
- Requirement specifies a limit of 5 without stating whether cancelled orders count toward the limit; code both allows a 6th when 5 open orders clearly exist and invents a rule for cancelled orders: **both a verifiable bug and a specification gap**.

A specification can also be **complete yet fail to reflect true business needs**. In that case, code can follow the document while the product still misses user needs. Update the approved specification first and then update the implementation; do not label every requirement change a “developer bug.”

## 2. Three Ways a Specification Fails as a Basis for Judgment

Not all specification gaps look alike. Separating them helps direct questions to the right owner:

| Issue Type | Symptom | Example |
| --- | --- | --- |
| **Omission** | No rule exists for a given state or input | Fails to state fee calculation when a promo code is used |
| **Ambiguity** | Multiple reasonable interpretations exist | “Express delivery” leaves unclear whether it promises 24 hours or next business day |
| **Inconsistency** | Two parts of documentation demand different outcomes for the same condition | Policy page says “from 500,000 VND,” while acceptance example says an order of exactly 500,000 VND is not free |

All three make **the source of expectations unreliable or incomplete**. Symptoms typically surface when the team cannot point to a single valid acceptance condition for a given input.

The distinction also depends on **contract scope**: a fee helper function may be fully specified for valid inputs, while the system-wide order workflow still lacks refund rules on cancellation. Do not equate “one specific function is coded right” with “all product requirements are complete.”

## 3. End-to-End Scenario: Free Shipping

Suppose an e-commerce app starts with an initial requirement:

> “Orders from 500,000 VND qualify for free shipping.”

The team has this Java code (hypothetical example):

```java
public static boolean freeShipping(long merchandiseTotalVnd,
                                   long voucherDiscountVnd) {
    return merchandiseTotalVnd - voucherDiscountVnd > 500_000;
}
```

The code looks concise, yet silently decides two distinct things:

1. Comparing with `>`, causing an order worth **exactly 500,000 VND** not to qualify for free shipping.
2. Using the amount **after subtracting the voucher** as the basis, even though the initial sentence did not state pre- or post-discount.

### 3.1. When You Can Conclude the Code Is Wrong

For an order with merchandise total 500,000 VND and no voucher:

```text
merchandiseTotalVnd = 500_000
voucherDiscountVnd  = 0
Value used by code  = 500_000
freeShipping(...)   = false
```

In normal usage of **“from 500,000 VND”**, the 500,000 VND mark is **included**. Once the requirement owner confirms this too, `false` is a **boundary implementation bug**. Evidence consists of the concrete input, actual output, and confirmed `>= 500_000` rule.

If a secondary document says “above 500,000 VND,” two sources conflict; resolve the inconsistency before using either as the basis of judgment.

### 3.2. When You Cannot Yet Conclude the Code Is Wrong

For a 600,000 VND order with a 150,000 VND voucher:

```text
Before voucher: 600_000 VND
After voucher:  450_000 VND
Current code:   no free shipping
```

Both policies can be business-sensible:

- **Policy A:** based on pre-voucher merchandise total → order gets free shipping.
- **Policy B:** based on post-voucher merchandise total → order does not get free shipping.

The original document **chose neither A nor B**. The fact that the code implements Policy B does not prove B is wrong; it is an **implementation choice lacking specification backing**. Do not write a test asserting A or B is right until a business decision is made.

Likewise, if the customer is in a remote area or picks express shipping, the initial sentence never stated whether free shipping applies. Those are **unspecified business branches**.

### 3.3. Questions That Need Decisions

| Question | Why It Matters | Example Decision to Record |
| --- | --- | --- |
| Does “from” include exactly 500,000 VND? | Determines `>=` vs. `>` | Include 500,000 VND |
| Which total is the baseline? | Decides behavior with promotions | Merchandise total **after** voucher, before shipping fee |
| Which delivery methods qualify? | Avoids accidentally waiving other service fees | Standard delivery only |
| Are there geographic exclusions? | Can affect delivery costs | Remote areas are excluded |
| Are money amounts integers or decimals? | Prevents rounding and comparison bugs | Whole integers in VND |
| How are invalid inputs handled? | Forms a clear API contract | Reject negative values or vouchers exceeding merchandise total |

These decisions must be confirmed through the product's governance process; the table only illustrates **what to ask**, not universal rules for every business.

## 4. Turning Vague Requirements into a Verifiable Contract

Suppose the business stakeholder **confirms** a new specification for the example scope:

> R1. Applies to **standard delivery service**.
>
> R2. Orders qualify when **merchandise total after voucher** is **500,000 VND or more**, inclusive of exactly 500,000 VND.
>
> R3. Orders to **remote areas** do not qualify under this program.
>
> R4. Merchandise total and voucher are non-negative; voucher cannot exceed merchandise total. Violating inputs are rejected.
>
> R5. The eligibility check must not mutate order data.

From here we can write a contract:

**Preconditions for normal evaluation:** `merchandiseTotalVnd >= 0`, `0 <= voucherDiscountVnd <= merchandiseTotalVnd`, delivery zone non-`null`. Invalid inputs are rejected via exception.

**Postcondition for valid inputs:**

```text
payableVnd = merchandiseTotalVnd - voucherDiscountVnd
free = (zone == STANDARD) && (payableVnd >= 500_000)
```

**Invariants / effect restrictions:** function does not modify the order; it only computes a boolean from input values. Money arithmetic stays within the chosen numeric type's bounds.

These rules turn a vague remark into concrete testable criteria. The specification should note approver and effective date if rules may change across promotional campaigns.

### 4.1. Java Implementation After Clarifying the Specification

```java
package com.example.shipping;

import java.util.Objects;

public final class FreeShippingPolicy {
    private static final long MIN_PAYABLE_VND = 500_000L;

    public enum DeliveryZone {
        STANDARD,
        REMOTE
    }

    private FreeShippingPolicy() {
        // Utility class: do not instantiate.
    }

    public static boolean qualifiesForStandardDelivery(
            long merchandiseTotalVnd,
            long voucherDiscountVnd,
            DeliveryZone zone) {

        Objects.requireNonNull(zone, "zone");
        if (merchandiseTotalVnd < 0
                || voucherDiscountVnd < 0
                || voucherDiscountVnd > merchandiseTotalVnd) {
            throw new IllegalArgumentException("invalid merchandise total or discount");
        }

        long payableVnd = merchandiseTotalVnd - voucherDiscountVnd;
        return zone == DeliveryZone.STANDARD
                && payableVnd >= MIN_PAYABLE_VND;
    }
}
```

This code clarifies the monetary baseline, comparison operator, and remote-area exclusion. Within checked inputs, `0 <= payableVnd <= merchandiseTotalVnd`, so `long` subtraction cannot overflow. The function mutates no external state, and invalid data raises clear errors.

Still, this remains an **implementation of a simplified model**: it does not cover multi-currency, taxes, multi-parcel shipments, stacked promotions, or distributed workflows. If the product requires those, expand the specification before treating this version as production-complete.

### 4.2. JUnit 5 Tests Based on Confirmed Requirements

```java
package com.example.shipping;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

import static com.example.shipping.FreeShippingPolicy.DeliveryZone.REMOTE;
import static com.example.shipping.FreeShippingPolicy.DeliveryZone.STANDARD;

class FreeShippingPolicyTest {
    @Test
    void thresholdIsInclusive() {
        assertFalse(FreeShippingPolicy.qualifiesForStandardDelivery(
                499_999, 0, STANDARD));
        assertTrue(FreeShippingPolicy.qualifiesForStandardDelivery(
                500_000, 0, STANDARD));
        assertTrue(FreeShippingPolicy.qualifiesForStandardDelivery(
                500_001, 0, STANDARD));
    }

    @Test
    void thresholdUsesAmountAfterVoucher() {
        assertFalse(FreeShippingPolicy.qualifiesForStandardDelivery(
                600_000, 150_000, STANDARD)); // 450,000 after voucher.
        assertTrue(FreeShippingPolicy.qualifiesForStandardDelivery(
                600_000, 100_000, STANDARD)); // Exactly 500,000 after voucher.
    }

    @Test
    void remoteAreaDoesNotQualify() {
        assertFalse(FreeShippingPolicy.qualifiesForStandardDelivery(
                900_000, 0, REMOTE));
    }

    @Test
    void invalidMoneyInputIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> FreeShippingPolicy.qualifiesForStandardDelivery(
                        -1, 0, STANDARD));
        assertThrows(IllegalArgumentException.class,
                () -> FreeShippingPolicy.qualifiesForStandardDelivery(
                        100_000, 100_001, STANDARD));
    }

    @Test
    void missingZoneIsRejected() {
        assertThrows(NullPointerException.class,
                () -> FreeShippingPolicy.qualifiesForStandardDelivery(
                        600_000, 0, null));
    }
}
```

**Java note:** the two snippets correspond to `FreeShippingPolicy.java` and `FreeShippingPolicyTest.java` in package `com.example.shipping`. The `import static` lines reference the nested enum inside `FreeShippingPolicy`; JUnit 5 is required to compile and run these tests.

When the specification was missing, `thresholdUsesAmountAfterVoucher` would merely reflect **the test author's assumption**, not proof of a bug. Once R2 is confirmed, that test becomes a valid check of the requirement.

### 4.3. Tracing Requirements to Tests

| Rule | Verification Examples | If Test Fails |
| --- | --- | --- |
| R1 – standard delivery | Method serves standard delivery only | Review interface and callers; requirements do not yet cover other types |
| R2 – post-voucher, `>= 500_000` | 499,999; 500,000; 500,001; 600,000 minus 150,000 | Evidence of wrong implementation against R2 if test data and R2 are sound |
| R3 – remote area excluded | High-value remote-area order | Inspect zone classification handling |
| R4 – valid inputs | Negative total, voucher exceeding total, `null` zone | Inspect input validation and exceptions |
| R5 – no data mutation | Repeated calls on same data yield identical results | Inspect unintended side effects or hidden state dependencies |

This is a **verification plan table**, not execution output. The illustrative snippets are not reported as compiled or run in a specific project environment.

## 5. Investigation Workflow When Observing a “Wrong” Result

A practical approach moves from **observation** to **basis** before choosing an action:

```mermaid
flowchart TD
    A[Receive bug report or test failure] --> B[Reproduce: inputs, state, actual output]
    B --> C[Locate applicable rules and confirmed sources]
    C --> D{Is specification clear and consistent?}
    D -- No --> E[List questions, options, and impact]
    E --> F[Decision-maker finalizes and records decision]
    F --> G[Create acceptance criteria and tests]
    D -- Yes --> G
    G --> H{Does code satisfy specification?}
    H -- No --> I[Fix implementation and add regression tests]
    H -- Yes --> J[Inspect data, environment, test oracle, and business need]
    I --> K[Rerun cases and review scope of change]
    J --> K
```

### Step 1 — Reproduce the Incident as a Neutral Observation

Record **inputs**, **system state**, **version**, **environment**, **actual outcome**, and, if stated, **what the reporter expected**. Avoid writing “code bug” in the cause description yet.

Example neutral report:

```text
Scenario: standard delivery order, merchandise total 600,000 VND,
voucher 150,000 VND, non-remote area.
Actual outcome: shipping fee charged.
Reporter expectation: free shipping.
Existing rule source: "orders from 500,000 qualify for free shipping".
Unclear point: merchandise total before or after voucher?
```

This lets decision-makers resolve the gap directly and prevents developers from guessing business policy.

### Step 2 — Locate Expectation Sources and Check Authority

Cross-check current documentation, API contracts, acceptance criteria, and approved changes. Ask:

1. Does the rule apply to this exact **version**, **region**, **customer tier**, and **effective date**?
2. Does the documentation decide boundary cases and error paths?
3. Do sources conflict? Which source is authoritative and currently in force?
4. Were expected outcomes in tests derived from requirements or merely copied from legacy code?

Do not treat a **function name**, **one existing test**, **a single example**, or **historical production behavior** as sufficient proof of the right business rule. They are clues to verify.

### Step 3 — Classify Findings with Appropriate Confidence

| Finding | Reasonable Classification | Next Step |
| --- | --- | --- |
| Rule confirmed, actual behavior violates it | **Wrong implementation** | Write regression test, fix root cause, check impact |
| No rule exists for the specific case | **Missing specification** | Request decision, update contract and acceptance criteria |
| Two authoritative sources require conflicting outcomes | **Inconsistent specification** | Establish authoritative source / effective version |
| Rule clear for boundary A, vague for boundary B; code wrong at A | **Both** | Fix confirmed bug at A, finalize rule for B |
| Code matches rule, yet users need new behavior | **Requirement change or spec misaligned with need** | Propose and approve product change |
| Code and requirements match, yet test asserts something else | **Wrong test oracle** | Fix test expectation source; do not bend code to a wrong test |
| Not reproducible and data/version unclear | **Insufficient evidence** | Gather more traces, data, and environment details |

A **test oracle** is the authority deciding which test outcome counts as right. An oracle can come from a specification, confirmed reference examples, invariants, an independent reference model, or agreed rules. If the oracle duplicates the code's own wrong assumption, tests pass while the product stays broken.

### Step 4 — Finalize Decisions Before Coding

When a spec is missing or conflicting, document **options**, **impacts of each option**, and **the final decision**. For the free-shipping example, record a note like:

```text
Issue: choose baseline value for free-shipping threshold comparison.
Option A: merchandise total before voucher.
Option B: merchandise total after voucher.
Decision: Option B; applies to standard delivery,
excludes remote areas; 500,000 VND threshold is inclusive.
Effective date, approver, scope: record per project process.
```

Only then update acceptance criteria, tests, and code. For changes affecting customers or billing, review backward compatibility and handling of transactions created before the effective date.

### Step 5 — Verify Both Correctness and Scope of Fix

Test values **just below / at / just above thresholds**, exception cases, condition combinations, and failure paths. Also check for unintended side-effect scope changes: did API names, integrations, transactions, or other configurations shift unexpectedly?

Never treat “all tests are green” as the final verdict if tests do not yet cover the new decision. A test suite has value only when input assumptions, expected outcomes, and scope are reviewed.

## 6. Why Are These Two Issues Easily Confused?

### 6.1. “Missing Tests” Does Not Mean “Missing Specification”

If a contract specifies boundary behavior accurately yet the team forgot to test it, that is a **test coverage gap**. If the contract never states what to do at the boundary, that is a **missing specification**. Both can be missing at once, yet one is resolved by adding a **rule** and the other by adding **verification evidence**.

### 6.2. “Matches the Ticket” Does Not Guarantee Meeting the Need

A ticket may overlook authorization checks or tax regulations. A developer implementing the ticket word-for-word can still produce behavior misaligned with product goals. When discovered, supplement authoritative requirements and assess risk rather than arguing over who followed the original wording literally.

### 6.3. “Bug” and “Requirement Change” Can Look Similar

A new promotional rule that was not in effect during an earlier release does not retroactively make the earlier release buggy. To classify accurately, know **which rule was effective when the behavior occurred**. For historical data, specs must also state how existing orders are migrated or preserved.

### 6.4. Wrong Code and Missing Specs Often Co-Occur

In the shipping example, once “from” is confirmed inclusive, `>` is clearly a bug. At the same time, the spec had not chosen pre- vs. post-voucher calculation. Fixing `>` to `>=` is evidence-backed; choosing pre- vs. post-voucher requires an independent decision. You need not delay every proven bug fix simply because another branch lacks a spec, yet manage scope carefully to avoid legitimizing unapproved assumptions.

## 7. Writing “Good-Enough” Specifications to Improve Maintainability

A good specification need not be lengthy. It needs enough detail for someone implementing and testing **independently** to arrive at the same key behaviors:

| Required Element | Questions to Answer |
| --- | --- |
| Scope and applicability | Which feature, customer tier, region, and version does it cover? |
| Valid inputs and states | Which values are allowed; which cases are rejected? |
| Calculation rules | Formula, application order, units, rounding, boundary conditions? |
| Success behavior | What outputs, state changes, and side effects are guaranteed? |
| Failure behavior | Which errors occur; rollback, retry, or partial updates? |
| Exceptions and rule precedence | If two promotions overlap, which takes priority? |
| Discriminating examples | Near-threshold or combined-condition examples distinguishing two interpretations |
| Decision authority | Who approved, effective date, links to requirements and acceptance criteria? |

**Discriminating counterexamples** are especially valuable. If two interpretations yield identical results on an 800,000 VND order without a voucher, that example fails to distinguish them. A 600,000 VND order with a 150,000 VND discount separates Policy A from Policy B; bring that example when confirming requirements.

When requirements evolve, tracing **decision → acceptance case → test → code** enables impact analysis. Teams no longer have to reverse-engineer code and guess whether a branch exists due to intentional business logic or a historical accident.

## 8. Practice Exercise

**Scenario:** a hotel booking system has the requirement: “Guests receive a refund when cancelling before check-in day.” Current code refunds 100% if cancelled at least 24 hours before check-in time; otherwise no refund.

Reports arrive:

1. A guest cancels **25 hours before** check-in and gets a 100% refund. A user claims it should be a partial refund.
2. A guest cancels **exactly 24 hours before** check-in and gets no refund because the code uses `>`.
3. A guest booked at a discounted rate, and it is unclear whether refund is based on pre- or post-voucher price.
4. A new policy takes effect next month, yet someone demands applying it immediately to old bookings.

**Self-directed questions:**

- Which cases can be confirmed as implementation bugs from the single initial sentence alone? Which require additional conditions or checking policy versions?
- What questions should you ask the business owner regarding **check-in time**, **time zone**, **exact 24-hour boundary**, **refund percentage**, **vouchers**, **fees**, and **effective date**?
- Design a table of at least six test cases distinguishing possible refund policies. For each case, note the source of the expected outcome.
- If the finalized rule is “cancelling **at least** 24 hours early refunds 100% of the amount actually paid by the guest, excluding service fees,” what postconditions and boundary tests are needed?

**Self-check hints:** The 25-hour case cannot yet be called wrong without a refund-rate rule. The exact 24-hour case can only be confirmed as a `>` bug once the official requirement specifies **“at least 24 hours”**; “before check-in day” alone does not establish a 24-hour threshold. Voucher handling and retroactive application require additional decisions. Once finalized, tests should include 23h59m, exactly 24h00m, 24h01m; refund rates and bases; time zones; service fees; and bookings under different policy versions.

## 9. Key Takeaways

- **Missing specification:** no authoritative answer exists yet for “what must the right behavior be?”.
- **Wrong implementation:** an unambiguous applicable rule exists, yet actual behavior violates it.
- **Failing test:** a signal to investigate, not automatic proof of whether the defect lies in the code or in the test expectation.
- **Reliable resolution:** reproduce the outcome, verify expectation sources, close gaps, add test cases, and fix only the implementation parts violating the contract.

A system is easy to maintain when the reason behind every important behavior traces back to an agreed rule. By separating specification flaws from implementation bugs, teams avoid guesswork fixes, preserve correctness across changes, and build re-verifiable evidence.
