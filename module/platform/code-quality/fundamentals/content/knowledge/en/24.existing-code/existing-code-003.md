# Identifying Risk Areas by Defects and Actual Change Needs

> **Chapter:** Existing Code  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

In a system that has been operating for many years, not all parts of the code carry the same level of risk. A module that rarely changes, has a stable contract, and is well tested may need little intervention. Another flow that frequently produces defects, is constantly modified for business requirements, depends on multiple services, and has few tests may be the most incident-prone area.

When receiving a change request in existing code, the useful question is not only **"Which file needs editing?"** but also **"Which areas might be affected, what risks have evidence, and what change is actually necessary?"** Looking only at the diff risks missing callers or related data. Looking only at code smells or line counts risks spending effort refactoring a low-risk area while the flow causing user failures remains unverified.

**Identifying risk areas by defects and actual change needs** is a way of evaluating existing code based on what has already happened, what users or the business need changed, and the impact path of that change. This approach helps focus investigation and testing in the right places, reduces sprawling edits, and preserves system maintainability.

After this lesson, you will be able to:

- Collect evidence on defects, incidents, change requests, and code modification history.
- Identify risk areas by business impact, change frequency, complexity, and verifiability.
- Trace callers, data, dependencies, and side effects beyond the modified file.
- Distinguish **code hotspots**, **risk hotspots**, and **areas with actual change needs**.
- Select an appropriate level of verification before modifying existing code.
- Plan small changes backed by evidence, clear scope, and post-edit verification.

## 1. Start from Problems That Happened and Changes Needed Now

A legacy system can contain thousands of classes, hundreds of modules, and years of history. You cannot read all the code before every change. Nor should you pick areas to improve simply because a class is long or has many warnings.

Start from two sources of information:

1. **Defects and incidents that occurred:** bug reports, incidents, customer support data, error logs, rollbacks, test failures, and previous fixes.
2. **Actual change needs:** issues, business requests, API changes, regulations, new integrations, operational changes, or cost-reduction needs.

These two sources answer different questions:

| Source | Question | What Can Be Learned |
| --- | --- | --- |
| Bugs/incidents | What went wrong, on which path, and with what impact? | Areas with observed failures, trigger conditions, and control gaps |
| Change requests | What needs to change, who uses it, and when? | Code areas to be touched, behaviors to preserve, and new constraints |
| Commit history | Which files often change together and why? | Signals of change coupling and maintenance hotspots |
| Tests and build results | Which behaviors are currently checked? | Evidence gaps and confidence level before editing |
| Operational data | Which paths are used most, and where do errors or load concentrate? | Exposure level and actual impact |

**An area with many past bugs needs attention**, though not every new bug originates there. **An area with few past bugs is not automatically safe**, if it controls money, access permissions, or critical data while lacking tests.

## 2. Distinguish Code Hotspots, Risk Hotspots, and Change Hotspots

Three related but distinct concepts:

- **Code hotspot:** code that is edited frequently or concentrates many changes.
- **Risk hotspot:** code capable of causing severe consequences or having significant evidence of defects.
- **Change hotspot:** code frequently impacted by business or technical change requests.

```mermaid
flowchart TD
    A["Existing code"] --> B["Change history"]
    A --> C["Defects and incidents"]
    A --> D["Change needs"]
    B --> E["Code hotspot"]
    C --> F["Risk hotspot"]
    D --> G["Change hotspot"]
    E --> H["Prioritize investigation by context"]
    F --> H
    G --> H
```

A single class can be all three. For example, a payment service may change often for new products, have caused refund bugs in the past, and sit directly on the customer money-handling path.

Another class can be a code hotspot without being a clear risk hotspot: a configuration file updated every time an endpoint is added. Conversely, a migration script may rarely be edited yet cause data loss if run incorrectly — it carries high risk despite low edit frequency.

**Do not use commit frequency as a proxy for risk.** It is only a signal for asking the next question.

## 3. Build a Risk Picture from Multiple Kinds of Evidence

A risk area should be identified from multiple signals rather than a single number.

| Signal | Question to Ask | Meaning |
| --- | --- | --- |
| Recurring defects | Does the same kind of bug keep returning on a flow? | Possible root cause or missing regression tests |
| Impact severity | Does a failure affect money, permissions, data, or availability? | Helps determine consequences |
| Change frequency | Is this code area edited often? | May reflect change pressure or a hard-to-edit structure |
| Complexity | Are there many branches, states, or hard-to-follow error paths? | Increases comprehension cost and likelihood of missed paths |
| Dependencies | Are there many callers, external systems, or shared components? | Increases blast radius when changing |
| Testing | Do critical paths have reliable tests? | Indicates ability to detect regressions |
| Operational data | Are traffic, errors, or complaints concentrated here? | Shows actual exposure |
| Upcoming changes | Do new requests touch this area or related contracts? | Indicates immediate need for investigation |
| Recoverability | Are there rollbacks, audits, reconciliation, or safe retries? | Helps assess how well consequences are controlled |

### 3.1. Defect Evidence Needs Context

A useful bug report usually records:

- Affected version or commit.
- User flow and reproduction conditions.
- Key input data, handled with appropriate privacy safeguards.
- Observed behavior and expected behavior.
- Impact severity and scope of affected users or data.
- Previous workarounds/fixes and related regression tests.

With only a title like "checkout sometimes gives wrong total," we do not yet know whether the bug is in arithmetic, voucher application, rounding, concurrent data updates, or display. **Do not assign blame to a class before tracing evidence.**

### 3.2. Change Evidence Must Separate Requirements from Solutions

An issue stating "add regional voucher support" is a business need. Modifying `PricingService`, `CheckoutController`, or the schema is an implementation proposal to evaluate. Reviewers need to know:

- Which outcomes must change?
- Which behaviors must be preserved?
- Which data is the authoritative source?
- Which flows use the same policy?
- Are there effective dates or legacy data compatibility constraints?

Actual change needs focus investigation on relevant areas. They are not a license to refactor the entire module in the same PR.

## 4. Determine Impact Along the Data Path

One file may only be the starting point of a processing path. Risk often lies in the links among **inputs, business decisions, side effects, and outcomes**.

Example order placement flow:

```mermaid
flowchart LR
    U["Request / UI"] --> V["Validate input"]
    V --> P["Pricing policy"]
    P --> I["Inventory"]
    I --> O["Order persistence"]
    O --> E["Publish event"]
    E --> N["Notification / downstream"]
```

When modifying `PricingPolicy`, ask:

- Do callers pass the right subtotal and discount type?
- Are there any call paths that bypass validation?
- Is inventory reserved before or after the price is confirmed?
- If saving the order fails, is the event still published?
- If publishing the event fails after saving, does the system have a reconciliation state?
- Do consumers assume the finalized fee is immutable?

### 4.1. Create a Small Dependency Map for the Current Change

You do not need to draw the architecture of the entire system. Record the components needed to understand the change:

| Component | Role | Relationship to Target Area | Risks to Check |
| --- | --- | --- | --- |
| `CheckoutController` | Receives request | Caller | Inputs and access control |
| `CartPricingService` | Calculates item subtotal and discount | Supplies data | Units, discount ordering |
| `ShippingFeePolicy` | Calculates fee | Target component | Thresholds and delivery mode |
| `OrderRepository` | Persists order | Side effect | Finalized price and transaction |
| `InvoiceHistoryService` | Reads old invoices | Uses historical data | Must not recalculate with current policy |

Component names in the table are illustrative examples. In a real project, use names and boundaries verified from the source code.

### 4.2. Blast Radius Is Not Equal to the Number of Files in the Diff

*Blast radius* is the scope that can be affected when a change or failure occurs. A single edited file may sit in a shared library used by many services. A PR editing ten files might only update an isolated feature.

To estimate blast radius, consider:

- Number and types of callers, including callers outside the repository if any.
- Degree to which the component is shared.
- Permissions and data accessible to the component.
- Side effects and downstream systems.
- Cross-version compatibility.
- Ability to detect and recover if discrepancies occur.

Do not claim "only affects one module" without verifying independently deployed clients or services.

## 5. Java Example: Identifying Risk Areas Around a Pricing Bug

Suppose a sales service receives reports that some orders with vouchers receive free shipping incorrectly. The actual requirements are:

- Standard fee is **30,000 VND**.
- Free shipping applies if subtotal **after discount** reaches **500,000 VND** or more.
- Express delivery still costs **50,000 VND**.
- Finalized fees in historical invoices must not be recalculated.

These values are **lesson assumptions**.

### 5.1. Existing Code with Risk Signals

```java
// LegacyShippingFeeService.java
public final class LegacyShippingFeeService {
    public long calculateFeeVnd(
            long subtotalBeforeDiscountVnd,
            long discountVnd,
            boolean express) {

        if (express) {
            return 50_000L;
        }

        if (subtotalBeforeDiscountVnd >= 500_000L) {
            return 0L;
        }

        return 30_000L;
    }
}
```

There are at least three questions to investigate:

1. The method does not validate negative subtotals, negative discounts, or discounts exceeding the subtotal.
2. The threshold is checked against **pre-discount subtotal**, which differs from the requirement.
3. There is no explicit delivery-mode type beyond the `express` boolean, so adding a new mode could make conditionals confusing.

Do not rush to fix all three points just because you see them. Verify the current contract, callers, and supported order types. However, the bug using the wrong basis for the threshold has **direct evidence** from the requirement and input examples.

### 5.2. Bug Reproduction Data

| Pre-Discount Subtotal | Discount | Post-Discount Subtotal | Mode | Expected Fee |
| ---: | ---: | ---: | --- | ---: |
| 600,000 | 100,000 | 500,000 | STANDARD | 0 |
| 600,000 | 150,000 | 450,000 | STANDARD | 30,000 |
| 499,999 | 0 | 499,999 | STANDARD | 30,000 |
| 600,000 | 100,000 | 500,000 | EXPRESS | 50,000 |

In the second row, the legacy code looks at 600,000 VND and returns 0, whereas the requirement calculates on 450,000 VND and charges 30,000 VND. This is a concrete reproduction test, not merely suspicion based on variable names.

### 5.3. Fix with a Clearer Contract

```java
// ShippingFeeService.java
import java.util.Objects;

public final class ShippingFeeService {
    private static final long FREE_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long EXPRESS_FEE_VND = 50_000L;

    public enum DeliveryMode {
        STANDARD,
        EXPRESS
    }

    public long calculateFeeVnd(
            long subtotalBeforeDiscountVnd,
            long discountVnd,
            DeliveryMode mode) {

        if (subtotalBeforeDiscountVnd < 0L
                || discountVnd < 0L
                || discountVnd > subtotalBeforeDiscountVnd) {
            throw new IllegalArgumentException("Invalid amount");
        }
        Objects.requireNonNull(mode, "mode");

        long subtotalAfterDiscountVnd =
                subtotalBeforeDiscountVnd - discountVnd;

        if (mode == DeliveryMode.EXPRESS) {
            return EXPRESS_FEE_VND;
        }

        return subtotalAfterDiscountVnd >= FREE_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

The code expresses a clearer contract:

- Inputs are in VND, and discount cannot be negative or exceed subtotal.
- Threshold evaluation uses subtotal after discount.
- Delivery mode is an enum rather than a hard-to-extend boolean.
- Express delivery is unaffected by the standard free-shipping threshold.
- The method only calculates the fee, without persisting orders or making network calls.

If the old API is public and has external callers, changing a boolean to an enum can be a compatibility change. In that case, an appropriate migration or adapter is needed; it cannot be treated as a free internal refactor.

### 5.4. Testing Around the Risk Area

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    private final ShippingFeeService service = new ShippingFeeService();

    @Test
    void standardShippingIsFreeAtThresholdAfterDiscount() {
        assertEquals(0L, service.calculateFeeVnd(
                600_000L, 100_000L,
                ShippingFeeService.DeliveryMode.STANDARD));
    }

    @Test
    void standardShippingIsChargedBelowThresholdAfterDiscount() {
        assertEquals(30_000L, service.calculateFeeVnd(
                600_000L, 150_000L,
                ShippingFeeService.DeliveryMode.STANDARD));
    }

    @Test
    void expressFeeIsIndependentOfStandardThreshold() {
        assertEquals(50_000L, service.calculateFeeVnd(
                600_000L, 100_000L,
                ShippingFeeService.DeliveryMode.EXPRESS));
    }

    @Test
    void discountCannotExceedSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculateFeeVnd(
                        100_000L, 100_001L,
                        ShippingFeeService.DeliveryMode.STANDARD));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculateFeeVnd(
                        -1L, 0L,
                        ShippingFeeService.DeliveryMode.STANDARD));
    }
}
```

These tests protect the calculation and inputs. They do not yet prove that:

- Real callers pass the right pre-discount subtotal and discount amount.
- The fee is saved properly on new orders.
- Historical invoices are not recalculated.
- Different voucher types are applied in the right order.
- Concurrent data changes do not alter the fee between quote and checkout confirmation.

Reviewers should look for additional evidence at **callers and persistence boundaries**, based on the actual scope of the request.

## 6. Identify Risk Areas from Recurring Defects

A recurring defect can signal a root cause in one area or at the boundary between multiple areas.

For example, over three months there are these tickets:

| Hypothetical Ticket | Symptom | Components Appearing in Investigation |
| --- | --- | --- |
| BUG-101 | Wrong total after voucher | `CartPricingService`, `ShippingFeeService` |
| BUG-117 | Quote and invoice mismatch | `OrderCreationService`, `InvoiceHistoryService` |
| BUG-129 | Express shipping fee wrongly waived | `ShippingFeeService`, checkout caller |
| BUG-143 | Retry produces two notifications | `OrderWorkflow`, event publisher |

You cannot conclude from this table alone that `ShippingFeeService` caused all four bugs. However, it highlights several **areas and boundaries to investigate**:

- Relationship between discounts and fees.
- Difference between fresh quotes and finalized data.
- Distinguishing delivery modes.
- Side-effect ordering and retries.

### 6.1. Look for Root Causes Instead of Just Counting Bugs

For each bug, ask:

1. Is the bug reproducible?
2. Which input conditions trigger it?
3. Which component makes the wrong decision?
4. Is an invariant being violated at some boundary?
5. Did previous fixes address the root cause or only add a local condition?
6. Are there regression tests protecting it?
7. Do other flows use the same logic or data?

If three tickets all involve a helper, the helper may need fixing. But if the root cause is callers passing wrong data, modifying the helper may not resolve the root issue.

### 6.2. Distinguish Recurring Bugs with a Common Cause from Bugs Sharing a Symptom

Two bugs both showing "wrong total" can have completely different causes: one from voucher ordering, one from rounding, and one from recalculating legacy data. Conversely, a single authorization flaw can surface under many different symptoms.

**Group by root cause and impact path**, not merely by ticket wording.

## 7. Assess Actual Change Needs

An area with many code smells but no change requests or clear risk evidence may not need immediate refactoring. A small code area about to support a new API may need investigation first.

To evaluate change needs, look at:

- Is there an approved feature or bug fix?
- Who are the users and what outcome needs to differ?
- Is the change recurring on the roadmap or a one-off request?
- Are there deadlines, compatibility requirements, or legal/operational constraints?
- Which modules will need to change together?
- Does the current structure make new changes hard to test or review?
- Can it be fixed locally with low risk, or is a responsibility-separation step needed?

### 7.1. Do Not Use "Can Be Refactored" as Sufficient Reason

Example:

> "This class has 900 lines, so we should split all of it before adding the voucher field."

This is not yet a complete argument. You need to know:

- Which responsibilities are currently mixed?
- Which path will the voucher field travel through?
- Which area actually has to change?
- What is the risk of fixing only locally?
- Are there tests protecting existing behavior?
- Would a broad refactor delay or add risk to the required change?

One option could be **extracting just the policy calculation causing the bug**, adding tests, and leaving unrelated parts for a separate effort. If the current structure makes a safe fix impossible, include that evidence as the justification for expanding scope.

### 7.2. Change Needs Can Come from Operations

Not every change begins with a feature:

- An incident shows the system cannot reconcile when an external service times out.
- Support needs to know why an order was rejected.
- Infrastructure requires upgrading the JDK or database.
- A new advisory affects a dependency.
- Traffic growth turns a query into a bottleneck.

These needs can turn an area into a change hotspot even with few direct business changes.

## 8. Prioritize by Risk, Not by Code Ugliness

A qualitative matrix helps the team discuss priorities:

| Impact When Wrong | Likelihood / Trigger Condition | Priority Direction |
| --- | --- | --- |
| Very high | Recurring defects or common trigger path | Investigate and control early |
| Very high | No defects seen yet, but sensitive boundaries lack tests | Add evidence before making changes |
| Medium | Rare failure, clear detection and recovery | Plan according to demand |
| Low | No defect evidence, rare changes, easy rollback | Monitor rather than refactor immediately |

Do not force every area into a numeric score. If the organization uses scoring, clearly define scales, evaluators, and how missing data is handled. **A security or data-loss finding should never be "offset" by positive scores in other areas.**

### 8.1. Example Priority Map

| Area | Existing Evidence | Impact Level | Change Need | Recommended Action |
| --- | --- | --- | --- | --- |
| Checkout fee calculation | Two voucher bugs, missing threshold tests | High | Adding new policy | Prioritize investigation and testing |
| Historical invoice storage | No incidents, data must remain immutable | Very high if wrong | No change request | Protect with tests, avoid out-of-scope refactoring |
| Internal email formatter | Rarely changes, no known bugs | Low | None | Monitor |
| Event publisher | One retry incident sent duplicate notifications | High | Need retry improvement | Investigate idempotency and post-error state |
| Admin report | Frequent UI edits, low business impact | Low to medium | New feature | Check related UI and API scope |

Levels in the table only illustrate reasoning. In real projects, base them on actual incidents, data, and contracts.

### 8.2. Consider the Cost of Not Changing Too

Sometimes not refactoring also carries risk: every new feature must duplicate rules, tests cannot be isolated, and an old bug keeps returning. Weigh:

- Cost of each incremental edit.
- Likelihood of regressions.
- Testing and review cost.
- Impact if a failure occurs.
- Cost and risk of the refactor itself.

A good decision is not always "refactor" or always "leave alone." It is choosing **the smallest controllable change that meets the need and reduces identified risks**.

## 9. Identify Test Gaps Around Risk Areas

Not every line of code needs the same test density. Focus on behaviors where being wrong has significant consequences.

| Risk Area | Testing Evidence to Consider |
| --- | --- |
| Money/discount calculation | Thresholds, rounding, units, integer overflow, application order |
| Authorization | Authorized user, unauthorized user, unauthenticated, cross-object access |
| Order state | Valid/invalid transitions, retries, repeated operations |
| Historical data | Finalized values are not recalculated or overwritten |
| Database | Transactions, rollbacks, concurrent data, migrations |
| HTTP/external services | Timeouts, errors, malformed responses, retries, unknown state |
| Untrusted files or payloads | Size, malformed format, resource and processing limits |
| Dependencies | Resolved versions, advisories, provenance, and compatibility |

### 9.1. Test Boundaries and Failure Paths

A happy-path test can confirm an operation succeeds. High-risk areas usually also need:

- Inputs right at thresholds.
- Missing or invalid data.
- Unauthorized callers.
- Dependency failures.
- Mid-flight side-effect failures.
- Repeated or concurrent requests.
- Existing data from previous versions.

Do not blindly test every input combination. Choose representative cases for **distinct decisions and invariants**.

### 9.2. Coverage Does Not Reveal All Risk Areas

An area with 95% line coverage can still miss a critical access-control branch. An area with low coverage may be a simple adapter not used on critical paths, though still worth checking.

Read coverage alongside:

- Acceptance criteria.
- Business and error branches.
- Incident history.
- Data paths and side effects.
- Strength of assertions.

Coverage is a map of **executed code**, not a complete map of **controlled risk**.

## 10. Investigate Existing Code with Purpose

When receiving a request, you can use this sequence:

1. Read the issue and identify the source of the requirement.
2. Find entry points or APIs receiving the flow.
3. Follow data to the component making decisions.
4. Identify callers, dependencies, and side effects.
5. Find related tests, incidents, and previous changes.
6. Note behaviors to preserve and behaviors to change.
7. Identify areas lacking evidence.
8. Only expand investigation when encountering relevant risk boundaries.

### 10.1. Use Search and Change History as Signals

Example Git commands that can support investigation:

```bash
# View change history of a file
git log --oneline -- path/to/ShippingFeeService.java

# View files that frequently appear in recent commits
git log --stat -n 20

# View who and which commit changed each line
git blame path/to/ShippingFeeService.java

# View diff of a specific commit
git show --stat --oneline <commit>
```

These commands are examples, not executed in this lesson. `git blame` output does not prove business ownership; it only helps locate line and commit history for further investigation.

### 10.2. Interpret History Carefully

- A file may change often simply because it is a natural entry point.
- Multiple files changing together may reflect a cross-cutting feature, not bad design.
- Large commits may be formatters or automated migrations.
- Old history may lack issue links and rationale.
- The most recent editor is not necessarily the person who understands or owns the rule.

**Use history to find the next questions and evidence, not as an automatic conclusion.**

## 11. Make Safe Incremental Changes

After identifying risk areas, the change plan should have clear scope and verification.

```mermaid
flowchart TD
    A["Actual request or defect"] --> B["Identify affected areas and boundaries"]
    B --> C["Gather contracts, incidents, tests, and baseline"]
    C --> D["Choose small change by risk"]
    D --> E["Add / update targeted tests"]
    E --> F["Edit code"]
    F --> G["Build, test, review dependencies and side effects"]
    G --> H{"Evidence passes?"}
    H -->|Yes| I["Release per process and monitor"]
    H -->|No| J["Investigate discrepancy / rollback / adjust"]
```

### 11.1. Avoid Unjustified Scope Expansion

Suppose the shipping fee bug lies in comparing against pre-discount subtotal. The PR can:

- Fix the threshold calculation basis.
- Add tests for boundary values.
- Check that callers pass data properly.
- Protect finalized fees in old invoices.

It does not simultaneously need to:

- Redesign the entire order model.
- Switch databases.
- Rewrite the notification system.
- Introduce a new microservice just to calculate fees.

If investigation proves the current structure cannot be fixed safely, you can expand scope with a clear reason and plan. **Every scope expansion must explain which risk it reduces or which requirement it fulfills.**

### 11.2. Separate Refactors from Business Changes When Needed

One way to organize:

```text
Change A — Protect current state:
  - Characterization tests for existing behavior.
  - Clarify where policy ownership resides.
  - Refactor structure while preserving accepted behavior.

Change B — Fix bug per requirement:
  - Calculate threshold on subtotal after discount.
  - Update boundary tests per specification.
  - Verify callers and invoice data.
```

Two PRs are not always required, but reviewers must be able to distinguish **structural changes** from **behavioral changes**.

### 11.3. Define Verification and Recovery Before Deployment

For high-risk areas, know:

- Which tests must pass.
- Which dashboards/logs/metrics detect post-release failures.
- Whether the artifact can be rolled back or requires two-way compatible migrations.
- Whether written data can be reconciled or restored.
- If an external dependency fails, what temporary mitigation exists.

Code rollback does not necessarily reverse migrations or completed transactions. Therefore, recovery plans must be based on **actual side effects and real data**.

## 12. When to Fix Now, Monitor, or Leave Untouched?

| Situation | Appropriate Action |
| --- | --- |
| Reproducible defect, high consequence, clear requirement | Prioritize fixing with regression tests |
| High risk but lacking evidence of impact path | Investigate and gather evidence before major changes |
| Code smell present, upcoming feature touches that exact area | Consider targeted refactor alongside the feature |
| Code smell present, rarely changes, no known impact | Record and monitor; refactoring not immediately necessary |
| Tool warning unverified | Triage; do not treat as a confirmed defect |
| Old severe finding temporarily accepted | Track owner, mitigations, and expiration date |
| Missing tests, area lies on money/permissions/data path | Increase evidence before modifying |

"Leave untouched" does not mean forget. You can document the area to watch, re-evaluation triggers, and owners if risk is significant.

### 12.1. Prioritize Changes by Actual Need

If a module changes repeatedly for the same rule, extracting the policy can lower future costs. But if the current request only needs a small bug fix and existing boundaries are clear enough, a broad refactor may introduce risk without proportional benefit.

Weigh:

- Severity and consequences of the defect.
- Predictable change frequency.
- Number of callers and degree of sharing.
- Ability to write reliable tests.
- Deployment and rollback cost.
- Confirmed upcoming requirements.

## 13. Write a Concise Risk Area Profile

An investigation note does not need to become a long architecture document. It needs enough information for the team to understand **why the area is prioritized and what the next step is**.

```yaml
# ILLUSTRATIVE TEMPLATE, not a mandatory project schema.
area: checkout-shipping-fee
trigger:
  - repeated-voucher-pricing-defects
  - approved-free-shipping-change
impact:
  - incorrect-customer-charge
  - invoice-and-quote-mismatch
evidence:
  - reproducible-case-after-discount
  - missing-boundary-test
dependencies:
  - cart-pricing
  - order-creation
  - invoice-history
action:
  - verify-input-contract
  - add-boundary-regression-tests
  - fix-threshold-calculation
out-of-scope:
  - historical-invoice-repricing
```

This is only a template to illustrate thinking. In practice, use the format and storage location suited to your team's workflow, avoiding customer data or sensitive information in profiles.

A useful record should contain:

- Business area or flow.
- Reason for investigation: defect, incident, request, or risk.
- Confirmed evidence and unconfirmed assumptions.
- Impact if wrong.
- Related callers/dependencies.
- Proposed actions and completion criteria.
- Out-of-scope items.
- Owner and review conditions if needed.

## 14. Checklist for Identifying Risk Areas in Existing Code

| Question | Sign of Sufficient Basis |
| --- | --- |
| What is the specific defect or change need? | Clear issue, incident, or acceptance criteria |
| Are reproduction evidence and desired behavior separated? | Current state and contract known, not inferred solely from code |
| Which code area makes the decision? | Traced entry points, callers, and data |
| Which components are affected outside the diff? | Map of related dependencies and side effects |
| Does bug history show a common pattern? | Grouped by root cause/path, not just ticket titles |
| What does change frequency mean? | Distinguishes code hotspots from risk hotspots |
| What is the impact if wrong? | Examines money, permissions, data, availability, and operations |
| Which paths do existing tests protect? | Covers boundary, error, and critical behaviors |
| What must stay unchanged? | Negative scope defined, especially finalized data |
| What minimal change satisfies the need? | Every scope expansion has a justification |
| Is there post-edit verification? | Appropriate tests, reviews, artifacts, and monitoring |
| Are remaining risks recorded? | Notes untested parts, owners, or next steps |

## 15. Practice Exercise

A Java payment-processing system had three issues reported in one quarter:

1. Some customers were charged twice when clients retried after a timeout.
2. Historical reports showed totals differing from sent invoices.
3. A recent change added a processing fee but updated only the checkout flow, missing the batch order-creation job.

The team has these hypothetical components:

```text
CheckoutController
PaymentService
OrderPricingService
BatchOrderJob
InvoiceHistoryService
PaymentEventPublisher
OrderRepository
```

Perform the following:

1. Classify the three issues as **defect/incident**, **change need**, or **signal needing investigation**. List missing information needed to confirm root causes.
2. Draw the data and side-effect path for payment retry after timeout. Which components must be checked for idempotency, unknown states, and reconciliation?
3. For the historical report mismatch, explain why finalized data must be compared with current policy. Propose evidence to detect where recalculation happens instead of reading snapshots.
4. For the processing fee missed in batch, analyze whether there are signs of **one rule needing edits in multiple places**. What must be verified to see which contract batch and checkout actually share?
5. Build a risk-area table covering impact, change frequency, caller count, test gaps, and recoverability. Do not sum into a single score without justified weights.
6. Propose an investigation and fix order. Explain why one bug may take priority even if fewer files are involved.
7. Write at least three high-value tests: retry does not create duplicate transactions, historical fees are not recalculated, and checkout/batch use the same new policy.
8. Define out-of-scope boundaries for each PR to avoid refactoring the entire payment system at once.
9. Propose post-deployment evidence: which metrics/logs confirm retries, reconciliation, and finalized fees behave correctly?
10. Write a short risk-area profile distinguishing **confirmed**, **hypotheses**, and **untested**.

**Hint:** You cannot conclude `PaymentService` is the sole cause just because it appears in the problem name. Trace actual data and state to see which components make decisions and which side effects may have occurred.

## Key Takeaways

Identifying risk areas in existing code requires combining **past defects, actual change needs, dependency paths, business impact, and test evidence**. Frequently edited code is a signal to investigate, not a conclusion about risk; rarely changed areas can still be critical if they control money, permissions, or data. Trace data and side effects beyond the diff, separate current behavior from desired contracts, prefer small verifiable changes, and clearly record remaining gaps. The goal is to **fix the right area, protect behaviors that must be preserved, and lower real risk for future changes**.
