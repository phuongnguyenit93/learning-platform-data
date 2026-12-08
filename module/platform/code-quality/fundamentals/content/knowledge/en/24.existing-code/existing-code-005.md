# Distinguishing Behavior to Preserve from Confirmed Defects

When taking over an old Java module, you often see behaviors that are not fully documented: a calculation that seems off at the exact boundary value, an API returning a slightly unusual error code, a background task skipping records with missing data, or an update flow sending notifications before finishing database writes. The hard question is not only "What is the code doing?" but also **"Which parts must remain unchanged during refactoring, which parts are bugs needing a fix, and which parts lack enough evidence to conclude?"**

If you treat all existing behavior as a contract, you risk freezing bugs into tests and making future fixes harder. If you unilaterally change everything that looks wrong, you risk breaking compatibility with consumers, historical data, or an unexplained business exception. Both extremes make modifying existing code risky.

In the **Existing Code** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson shows how to distinguish **behavior to preserve** from **confirmed defects**. The content supports the goal of understanding the properties that make source code **reliable, understandable, and easy to change**: to improve structure safely, you must first know what the system promises, what is merely accidental behavior, and what has been proven wrong.

After this lesson, you will be able to identify contracts and observed behaviors, evaluate sources of evidence, write characterization tests without inadvertently protecting bugs, separate bug fixes from refactoring, handle unclear cases, and review changes with appropriate risk scope.

> **Principle:** Do not assume "running" means "correct," nor assume "looks odd" means "bug." Gather evidence, classify certainty levels, and document decisions before changing code.

## 1. Three Concepts to Distinguish

When reading existing code, separate three questions:

1. **What is the system currently doing?** This is observed behavior from code, tests, data, and environment.
2. **What is the system required to do?** This is the contract or expectation confirmed from requirements, policies, and authoritative stakeholders.
3. **Is the gap between them a confirmed defect?** Evidence is required to conclude and determine how to fix it.

A behavior can have existed for a long time and still be wrong. A behavior can look unusual yet be an intentional exception. Another case may be undocumented and lack enough evidence to decide.

### 1.1. Observed Behavior

What the program actually does under a specific condition. Examples:

- The API returns `404` when a user lacks permission to view a resource.
- Shipping fee at the 300,000 VND threshold is still 30,000 VND.
- A background task retries a message up to three times.
- When email sending fails, the order is still persisted.
- Records without `updatedAt` are sorted at the end of the list.

Observed behavior can be confirmed by running the program, tests, logs, traces, real data, or inspecting code. However, **being observed does not automatically mean being required or needing to be maintained**.

### 1.2. Behavior to Preserve (Behavioral Contract)

Behavior that the system commits to users, consumers, other systems, or relevant internal components. Contracts may live in:

- Approved product specifications or business rules.
- API schemas, interface documentation, or partner agreements.
- Security, access-control, retention, and compliance policies.
- Active ADRs or technical decisions.
- Confirmed contract tests and regression tests.
- Actual behavior intentionally accepted with an owner.

Not every internal detail is a contract. The call order of two private helpers may change if it does not affect outcomes, side effects, or performance requirements. Conversely, HTTP status codes, event ordering, currency units, and error handling can be external contracts.

### 1.3. Confirmed Defect

A documented deviation between current behavior and an authoritative requirement/contract, or a verified violation of safety, security, data integrity, or operations.

Examples:

- The approved rule states the free-shipping threshold is **300,000 VND or more**, yet code waives it only when **greater than 300,000 VND**.
- An API lets a user read documents belonging to another tenant, violating authorization policy.
- When a transaction rolls back, the system still emits an order-created confirmation event.
- A retry operation can charge money twice, violating the idempotency contract.
- An error path skips closing a file or returning a connection to the pool, reproduced and confirmed.

A defect may have existed for years, be used by many people, and have green tests. A bug's age does not turn it into a contract.

### 1.4. Unclear Cases

Some behaviors are observed without finding any requirement, decision, or owner able to confirm them. In that case, the honest approach is to mark **unclear**, gather more evidence, and avoid high-impact changes.

| Classification | What Is Known | Appropriate Action |
| --- | --- | --- |
| **Confirmed contract** | Clear requirement/policy or consumer contract exists | Protect with tests and preserve during refactoring |
| **Observed current behavior** | Reproducible, but unknown whether it is a commitment | Record and seek confirmation source before changing |
| **Confirmed defect** | Evidence shows behavior violates requirement or invariant | Write regression test, fix bug intentionally |
| **Assumption or suspicion** | Suspicious signs but insufficient evidence | Investigate, ask owner, do not label as bug unilaterally |
| **Implementation detail with no external meaning** | Can change without affecting contracts | Refactor if it clarifies structure with proper verification |

## 2. Where to Find Evidence?

No single source is always right for every question. Cross-reference multiple sources and understand **which source is authoritative for the type of decision under review**.

### 2.1. Common Sources of Evidence

| Source | Can Help Confirm | Watch Out For |
| --- | --- | --- |
| **Approved product requirements/specs** | Business rules, conditions, expected outcomes | May be outdated or miss recent changes |
| **API/schema contracts** | Fields, types, error codes, versions, interactions | May not describe all business rules |
| **ADRs/technical decisions** | Rationale and trade-offs of a choice | Check whether still active or superseded |
| **Existing tests** | Behavior that tests currently expect and protect | Tests may be missing, wrong, or freezing bugs |
| **Current code** | Actual implementation and conditions | Code shows current state, not intent |
| **Reproducible incident/bug reports** | Impact and trigger conditions | Separate symptoms from root causes |
| **Logs/traces/metrics** | What happened in a specific environment | Do not explain by themselves what ought to happen |
| **Historical data** | Actual states and cases that have existed | Data may contain old bugs or migration exceptions |
| **Consumers/partners** | Actual expectations at integration boundaries | Verify committed versions and compatibility levels |
| **Business/technical owners** | Context, exceptions, undocumented decisions | Opinions must be recorded with proper authority and scope |

### 2.2. Check Recency and Scope of Sources

An old document might state the free-shipping threshold is 250,000 VND, while a recently approved policy changed it to 300,000 VND. Reading only the first document could lead to wrongly concluding the current code is buggy.

When cross-checking sources, verify:

- Effective date and version.
- Applicability scope: market, tenant, customer tier, API version.
- Person or team owning the content.
- Which newer decision superseded older docs.
- Exception conditions and rollout phases.
- Whether live data might still follow older versions.

**Newer does not always mean more authoritative.** A PR comment from yesterday does not necessarily override an approved product contract. Determine who holds authority to confirm each type of requirement.

### 2.3. A Green Test Does Not Prove Behavior Is Right

Suppose an existing test reads:

```java
@Test
void chargesShippingAtTheThreshold() {
    assertEquals(330_000L, calculator.totalVnd(300_000L, false));
}
```

The test may have been green for years. Yet if policy confirms shipping is free **at or above the threshold**, the test is protecting wrong behavior. A test is evidence of what its author expected, not an independent source of truth.

Ask:

1. Who wrote the test and based on which requirement?
2. Was the test updated when the policy changed?
3. Do any consumers depend on this behavior?
4. Does the test intentionally guard a compatibility exception?
5. Is there evidence from incidents or approved decisions?

Do not delete an old test just because it looks unusual. Determine which contract it protects before changing it.

## 3. Distinguish Characterization Tests from Regression Tests

These two test types serve different purposes.

- **Characterization test:** Records what the system currently does in a scenario so modifiers understand the impact of refactoring.
- **Regression test:** Protects confirmed correct behavior, especially a fixed defect so it does not reappear.

Characterization tests are very helpful when working with undocumented legacy code. Yet if you treat every current outcome as the expectation, you can inadvertently turn bugs into contracts.

### 3.1. Example of Recording Observed Behavior

Suppose we observe:

- Subtotal below threshold: standard fee charged.
- VIP customer below threshold: free shipping.
- Negative subtotal: rejected.
- Exact threshold: currently charges fee, though requirements are questionable.

You can record the **unsuspected** behaviors with characterization tests. The exact-threshold case should be flagged separately for verification rather than locking the old outcome as an expected value.

### 3.2. Regression Tests Should Protect Confirmed Outcomes

Once requirements confirm the threshold is inclusive, a regression test should assert the desired outcome at the exact boundary. This test may be red before fixing the defect and green after fixing it.

That does not mean the test was written wrongly. We are creating a **test for the right contract** and using the initial red result as evidence that current code does not yet satisfy the contract.

## 4. Java 17 Example: Shipping Fee Threshold Whose Current Behavior Differs from Contract

Consider an old calculator:

```java
final class LegacyShippingCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        long feeVnd = 30_000L;
        if (vip || subtotalVnd > 300_000L) {
            feeVnd = 0L;
        }

        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

Current code uses the condition `> 300_000`. Suppose the active policy spec confirms:

- VIP customers always get free shipping.
- Standard customers with item subtotal **300,000 VND or more** get free shipping.
- Standard customers below the threshold pay 30,000 VND.
- Negative item subtotals are rejected.

Comparing them gives:

| Input | Current Behavior | Confirmed Contract | Conclusion |
| --- | --- | --- | --- |
| 299,999 VND, standard customer | Total 329,999 VND | Total 329,999 VND | Matches |
| 300,000 VND, standard customer | Total 330,000 VND | Total 300,000 VND | **Confirmed defect** |
| 300,001 VND, standard customer | Total 300,001 VND | Total 300,001 VND | Matches |
| 50,000 VND, VIP customer | Total 50,000 VND | Total 50,000 VND | Matches |
| -1 VND | Throws `IllegalArgumentException` | Reject negative subtotal | Matches |

Notably, the code does not need a full rewrite. We pinpointed **one concrete discrepancy at the boundary value**, while other behaviors stay protected during the fix.

### 4.1. Characterization Tests for Observed, Compliant Cases

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class LegacyShippingCalculatorCharacterizationTest {
    private final LegacyShippingCalculator calculator =
            new LegacyShippingCalculator();

    @Test
    void standardCustomerBelowThresholdPaysStandardFee() {
        assertEquals(329_999L,
                calculator.totalVnd(299_999L, false));
    }

    @Test
    void vipCustomerBelowThresholdGetsFreeShipping() {
        assertEquals(50_000L,
                calculator.totalVnd(50_000L, true));
    }

    @Test
    void negativeSubtotalIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.totalVnd(-1L, false));
    }
}
```

These tests record observed behavior in cases matching the contract. They create a baseline so when changing structure, we know these outcomes remain preserved.

### 4.2. Regression Test for the Confirmed Defect

We write a dedicated test protecting policy at the threshold:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingThresholdRegressionTest {
    @Test
    void standardCustomerGetsFreeShippingAtInclusiveThreshold() {
        LegacyShippingCalculator calculator =
                new LegacyShippingCalculator();

        assertEquals(300_000L,
                calculator.totalVnd(300_000L, false));
    }
}
```

With the old code, this test **fails**: actual output is 330,000 VND, whereas the contract expects 300,000 VND. This is an intentional failure exposing the confirmed defect.

Do not write a characterization test like below and treat it as a contract to keep:

```java
// Example NOT to use as a long-term expectation if spec requires >=.
@Test
void recordsLegacyBugAtThreshold() {
    assertEquals(330_000L,
            new LegacyShippingCalculator()
                    .totalVnd(300_000L, false));
}
```

You may note the 330,000 VND observation in an investigation report or baseline notes, but **do not turn it into a permanent green regression test** once known to violate requirements.

## 5. Safe Sequence: Record, Confirm, Fix the Bug, Then Refactor

When code has both confusing structure and confirmed wrong behavior, separate the objectives:

1. Record existing behaviors that must be protected.
2. Confirm the right contract and document the defect.
3. Write a regression test expressing the right outcome.
4. Fix the defect with the smallest possible change.
5. Re-run related tests and check impact.
6. Once behavior is stable, refactor structure.
7. After each refactoring step, keep running appropriate checks.
8. Run broader suites at integration/merge checkpoints.

### 5.1. Minimal Defect-Fix Step

```java
final class CorrectedShippingCalculator {
    long totalVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        long feeVnd = 30_000L;
        if (vip || subtotalVnd >= 300_000L) {
            feeVnd = 0L;
        }

        return Math.addExact(subtotalVnd, feeVnd);
    }
}
```

The sole behavioral change is `>` to `>=`. The threshold test must now pass, while characterization tests for below-threshold, VIP, and negative subtotals stay green.

In a real repository, you do not keep two differently named classes side by side like these illustrative slices. Once fixed, the original class is updated in place and tests run against the real implementation.

### 5.2. Then Extract the Policy

Once the defect is fixed and tests confirm it, we can extract the policy:

```java
final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD_VND = 300_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    long feeFor(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be nonnegative");
        }

        return (vip || subtotalVnd >= FREE_THRESHOLD_VND)
                ? 0L : STANDARD_FEE_VND;
    }
}

final class OrderTotalCalculator {
    private final ShippingFeePolicy shipping;

    OrderTotalCalculator(ShippingFeePolicy shipping) {
        this.shipping = java.util.Objects.requireNonNull(shipping);
    }

    long totalVnd(long subtotalVnd, boolean vip) {
        return Math.addExact(
                subtotalVnd, shipping.feeFor(subtotalVnd, vip));
    }
}
```

Here, the **fixed contract** is preserved in the new structure. The policy owns thresholds and fee amounts; the calculator coordinates computing the total. Refactoring must not silently revert to `>` or change error messages if error messages are part of the contract.

### 5.3. Tests After Refactoring

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(30_000L, policy.feeFor(299_999L, false));
    }

    @Test
    void thresholdIsInclusive() {
        assertEquals(0L, policy.feeFor(300_000L, false));
    }

    @Test
    void vipGetsFreeShippingBelowThreshold() {
        assertEquals(0L, policy.feeFor(50_000L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeFor(-1L, false));
    }

    @Test
    void detectsOverflowWhenAddingFee() {
        OrderTotalCalculator calculator =
                new OrderTotalCalculator(policy);

        assertThrows(ArithmeticException.class,
                () -> calculator.totalVnd(Long.MAX_VALUE, false));
    }
}
```

This test suite protects the confirmed policy and an integer-overflow case on addition. It does not by itself prove the HTTP endpoint, dependency injection wiring, or live pricing data are correct; those boundaries need corresponding tests.

### 5.4. Change Sequence Diagram

```mermaid
flowchart TD
    A["Read code and observe current state"] --> B["Gather contracts / authoritative sources"]
    B --> C{"Does behavior violate contract?"}
    C -->|"Unclear"| D["Note suspicion, find owner, add observation"]
    D --> B
    C -->|"No"| E["Characterization tests for behavior to keep"]
    C -->|"Yes"| F["Regression test for right behavior"]
    F --> G["Fix defect in narrow scope"]
    G --> H["Run related tests"]
    H --> I{"Behavior right?"}
    I -->|"No"| G
    I -->|"Yes"| E
    E --> J["Refactor structure incrementally"]
    J --> K["Focused tests + broader checks by risk"]
```

The diagram shows that **investigating behavior** and **changing structure** are related activities that should not be mixed if mixing obscures root-cause identification.

## 6. Not Every Unusual Behavior Is a Bug

Legacy systems often contain special behaviors due to product history, partner agreements, or legacy data. They may look awkward yet still need to be preserved.

### 6.1. Backward-Compatibility Exceptions

An old API might return `200` with an empty list instead of `404` when a record is not found. A newer design might prefer `404`, yet an old mobile app already relies on `200` and parses the body as a list.

Before changing:

- Identify which versions consumers are running.
- Check what the public contract promised.
- Check concurrent rollout feasibility.
- Consider versioning or a deprecation window.
- Write contract tests for both current consumers and new behavior if needed.

**Never alter a published contract merely because current code does not match the refactorer's taste.** If the contract must change, treat it as a planned change with managed compatibility.

### 6.2. Historical Data and Versioned Rules

An order created last year may need to preserve the tax rules active at order placement time. If current code uses a new policy to recalculate all historical orders, results can shift even when the refactor did not intend to change business logic.

Distinguish:

- **Rules applied to new transactions.**
- **Rules stored/versioned alongside old transactions.**
- **How historical data is displayed or reconstructed.**
- **How migrations handle records missing a version.**

If old data lacks enough information to tell which policy applied, do not guess and overwrite it. You may need to consult source records, audit logs, or business owners.

### 6.3. Side-Effect Ordering Can Be a Contract

An old workflow has the order:

1. Write transaction.
2. Commit.
3. Send confirmation email.

It may look like an arbitrary implementation detail, yet if email is sent only after commit to avoid notifying on rolled-back transactions, that ordering is meaningful. Moving to async or an outbox can be better, provided it preserves the invariant **do not send notifications for uncommitted transactions**.

Test both success and failure paths, not merely whether two methods were invoked.

### 6.4. Consumers Can Depend on Bad Behavior

A consumer might rely on an old bug, such as an API always returning a `legacyCode` field with a default value even though it no longer has meaning. This is an **actual dependency**, though not necessarily the desired contract.

Assess consumer count, usage levels, and transition options. You may need telemetry, deprecation notices, a new version, or compatibility adapters. Having a consumer depend on a bug does not force keeping the bug forever, but turns fixing it into a compatibility change that must be managed.

## 7. Without Enough Evidence, Do Not Turn Suspicion into a Decision

You might encounter code like:

```java
if (customer.vip()) {
    return 0L;
}
if (subtotalVnd > 300_000L) {
    return 0L;
}
return 30_000L;
```

You find the `>` condition suspicious. Yet there is no spec, you do not know whether the threshold is inclusive, and no owner has been found.

Reasonable steps:

1. **Record the observation:** at exactly 300,000 VND, standard customers currently pay 30,000 VND.
2. **Search for evidence:** specs, PR history, support docs, invoices, or partner contracts.
3. **Determine scope:** which markets, effective dates, and order types follow this rule.
4. **Ask the right owner:** someone authorized to confirm policy, not merely whoever happened to edit the code previously.
5. **Assess interim risk:** if continuing the behavior causes harm, apply mitigations while investigating.
6. **Mark status unclear:** do not assert an arbitrary test expectation.
7. **Decide after obtaining evidence:** protect the behavior, fix the bug, or manage a contract change.

### 7.1. Record Suspicions Without Freezing Them

An investigation note might look like:

```text
Observation:
  Standard customer at 300000 VND currently pays shipping fee.

Known contract:
  Not yet verified.

Evidence:
  Reproduced in current implementation.
  Existing tests do not cover the exact threshold.

Open questions:
  Is the threshold inclusive?
  Does the rule vary by market or effective date?

Next action:
  Confirm with the owner of shipping policy before changing behavior.
```

This is an **investigation note template**, not an accepted ADR. It separates observed facts from unverified assumptions.

### 7.2. When You Must Reduce Risk Before Full Understanding

If suspicion involves access control, data loss, or financial transactions, "unclear" must not become an excuse for inaction. You can:

- Temporarily disable a risky execution path.
- Add protective checks at an authoritative boundary.
- Limit scope or traffic.
- Increase monitoring and alerting.
- Route the change through an appropriate risk-response process.

Temporary measures must state scope, owner, and removal criteria. **Mitigating risk does not mean root cause is fully identified or the fix is complete.**

## 8. Types of Behavior to Inspect When Reading Legacy Code

Do not inspect only return values. A change can affect many dimensions:

| Behavior Dimension | Questions to Answer | Verification Examples |
| --- | --- | --- |
| **Output values** | Are values and units preserved? | Boundary, rounding, overflow tests |
| **Errors** | Are exception types, error codes, messages, or throw timing contracted? | Exception/API response tests |
| **State** | Which invariants and transitions are permitted? | State transition tests |
| **Side effects** | Does it write DB, emit events, send emails, process payments, or audit? | Integration tests, spies when interaction is contracted |
| **Ordering** | Which step must finish before another? | Ordering tests, transaction tests |
| **Concurrency** | Can overlapping requests break invariants? | Concurrency tests, transaction/version checks |
| **Resources** | Who owns streams, connections, executors, and when are they closed? | Close/shutdown tests, metrics |
| **API and serialization** | Do fields, status codes, formats, or versions change? | Contract tests, schema validation |
| **Security** | Who has access, what data is exposed? | Authorization/security tests |
| **Performance** | Do latency, throughput, allocations, or query counts shift? | Workload benchmarks/profiling |
| **Time and data ordering** | Do timezone, effective date, clock, or ordering matter? | Clock-controlled tests, integration |
| **Operability** | Do logs, metrics, traces, and retries remain meaningful? | Observability tests and runbook checks |

### 8.1. Identical Return Values Are Not Enough

Two versions may return the same `OrderResponse`, yet one sends email before commit while the other sends after commit. If email is an external side effect, the behaviors are not equivalent.

Similarly, a method may return the same value yet call the repository twice instead of once. If query count affects performance or consistency, that change can matter.

Define the **contextually observable contract**, rather than restricting it to a return-value comparison.

## 9. When Refactoring and Bug Fixing Appear in the Same Pull Request

Sometimes having both in one PR cannot be completely avoided. Still, make each part explicit.

### 9.1. Separate Commits or Steps When Possible

An easy-to-review sequence:

1. Add tests recording valid existing behavior.
2. Add a regression test for the confirmed bug (initially red).
3. Fix the bug with the smallest change.
4. Run tests and verify the right contract.
5. Refactor structure without altering the fixed behavior.
6. Re-run tests and inspect the final diff.

If a PR is an urgent fix, prioritize the bug fix first and follow up with refactoring in a subsequent PR. The goal is letting reviewers distinguish **changes for requirements** from **changes to improve structure**.

### 9.2. Clearly Describe Intentionally Changed Behavior

In the PR description, you can write:

```markdown
## Behavior to Preserve
- VIP customers get free shipping.
- Subtotals below threshold pay standard fee.
- Negative subtotals are rejected.

## Confirmed Defect
- Policy specifies free shipping from 300,000 VND and up.
- Legacy code used > 300,000, charging a fee at the exact threshold.

## Intentional Change
- Change condition to >= 300,000.
- Add regression test at the boundary value.

## Refactor
- Extract ShippingFeePolicy.
- Keep signatures and outcomes of other valid cases unchanged.

## Verification
- Unit tests for threshold, VIP, negative input.
- Integration tests for consumers using the policy.
```

This template helps reviewers see **what is the bug fix vs what is structural**, and what evidence supports each part.

### 9.3. Do Not Hide Behavioral Changes Behind Separation

If a PR alters business conditions, schemas, error codes, and class structure together, calling the whole thing "refactor" hinders review. Explicitly call out every contract-affecting change. PR titles and descriptions must accurately reflect final contents.

## 10. Handling Legacy Data and Historical State

Old code may have persisted data under different rules across versions. During refactoring, existing data becomes part of the behavior to understand.

For example, the `orders` table has `shipping_fee_vnd`, yet older orders were created before the free-shipping policy changed. Do not recalculate fees from subtotal using the current policy if doing so alters historical invoices.

### 10.1. Distinguish Source Data from Recalculable Data

- **Finalized transaction data:** usually must retain values committed at transaction time.
- **Derived/cached data:** can be recalculated if sources and rules are clear.
- **Migrated data:** may require versioned mappings and audits.
- **Missing/invalid data:** needs investigation and explicit handling rules, never arbitrary defaults.

### 10.2. Know Which States Already Exist Before Migrating

A new model might outlaw invalid state combinations. Yet the existing database may already contain those combinations from historical bugs. Before changing:

1. Query/count legacy data shapes within authorized access.
2. Classify by origin and creation time.
3. Define justified mappings or records requiring manual handling.
4. Build verifiable migrations with rollback/forward-fix strategies.
5. Test on a protected, representative copy of data.
6. Monitor unmapped record counts after deployment.

**Do not use a default value to mask misunderstood data.** A default can turn data errors into harder-to-detect wrong behavior.

## 11. Security Check: Never Preserve Policy-Violating Behavior

Especially for authorization and sensitive data handling, distinguish **existing behavior** from **permitted behavior**.

If an endpoint currently returns data to unauthorized users, having an old client depend on that response does not make it a valid contract. It is a risk that must be handled under security policy while responsibly managing consumer impact.

Steps to consider:

- Identify resource owners and access policies.
- Reproduce the unauthorized path in a safe environment.
- Check all invocation paths: HTTP, jobs, queues, internal APIs.
- Write tests for authorized and unauthorized users, including cross-tenant resources.
- Add mitigations commensurate with risk severity.
- Inspect logs/telemetry for similar accesses.
- Evaluate notifications and compatibility if responses change.

Do not delay closing a dangerous access path just to finish characterization tests for the whole module. **User and data safety may require a separate handling cadence.**

## 12. Checklist Before Modifying Existing Code

When preparing to refactor a legacy area, ask:

1. **What is the current state?** Can behavior be reproduced with specific inputs and environment?
2. **What is the desired contract?** Which source is authoritative, and which version is active?
3. **Is any behavior merely observed, not yet a commitment?**
4. **Is there a confirmed defect?** What evidence shows behavior violates requirements?
5. **What do existing tests protect?** Could any test be freezing a bug?
6. **Which behaviors need characterization tests?** Including boundaries, errors, and side effects?
7. **Do consumers or historical data depend on it?** How must compatibility/migrations be managed?
8. **Does the change affect permissions, money, state, or data?** Is a dedicated risk process needed?
9. **Can the bug fix be separated from refactoring?** If not, does the PR clearly describe each part?
10. **Which test will be red before fixing the defect?** Is the new expectation grounded?
11. **After refactoring, which evidence will turn green?** Unit, integration, contract, concurrency, or security tests?
12. **What remains unknown?** Who must confirm, monitor, or accept risk?
13. **Are any changes forbidden in this scope?** For example APIs, event ordering, or historical transaction data?
14. **Are results documented clearly?** Can reviewers distinguish preserved behavior, fixed bugs, and unconfirmed assumptions?

## 13. Self-Check Exercises

**Question 1.** Current code returns `330,000 VND` at the 300,000 threshold, while the latest spec says standard customers at or above the threshold get free shipping. How should current behavior be classified?

*Hint:* It is observed behavior violating a confirmed contract, thus a defect. Do not turn 330,000 into a long-term expected value.

**Question 2.** An old test has passed for years asserting a fee is charged at the exact threshold. Is that test enough to prove the policy must work that way?

*Hint:* No. Determine which requirement/version the test was based on, whether it is outdated, and which source is authoritative.

**Question 3.** When are characterization tests useful?

*Hint:* When working with undocumented legacy code and needing to record actual behavior in cases to preserve before changing structure. Separate recording tests from tests guarding the right contract.

**Question 4.** Why should you avoid adding a characterization test expecting a known wrong value at a boundary?

*Hint:* It freezes the defect as protected behavior, forcing future modifiers to break the test or mistake the wrong result for a contract.

**Question 5.** An API returns `200` with an empty list even though a reviewer prefers `404`. Can you change it right away?

*Hint:* Not yet. Inspect the API contract, existing consumers, and versioning. That behavior may be a published compatibility contract.

**Question 6.** A workflow sends email after database commit. Refactoring moves sending email before commit while response and unit tests stay identical. What could break?

*Hint:* Side-effect ordering: email could be sent for a rolled-back transaction. Integration tests and transaction/side-effect checks are needed.

**Question 7.** You suspect `>` should be `>=`, but cannot find a spec or owner yet. What should you do?

*Hint:* Document current behavior, reproduction conditions, missing tests, and open questions; locate an authoritative source. Do not edit unilaterally or lock an arbitrary expectation without assessing risk.

**Question 8.** A consumer depends on a long-standing bug. Does that mean the bug must stay forever?

*Hint:* No. Yet fixing it becomes a managed compatibility change: identify consumers, communicate, version, migrate, and roll out.

**Question 9.** Why should historical order data not always be recalculated using current fee policies?

*Hint:* Transactions may need to keep values committed at creation time. Store/version rules and distinguish transactional data from derived data.

**Question 10.** An endpoint allows unauthorized access, though no incidents have been reported. Should it be treated as behavior to preserve because it already exists?

*Hint:* No. Verify security policy and exposure; if clearly a violation, address according to risk level. Lack of incidents does not prove safety.

**Question 11.** After fixing the threshold bug, the team extracts the policy to a dedicated class. What needs testing?

*Hint:* Keep tests below, at, and above the threshold, VIP, negative inputs, and consumers using the policy; add integration/contract tests if wiring or APIs are affected.

**Question 12.** The new regression test is red before modifying code. Did the pipeline fail and must the change be abandoned?

*Hint:* If the test expresses a confirmed contract and fails specifically on the reproduced defect, red is the expected evidence at that stage. After fixing the bug, the test must turn green; otherwise keep investigating.

## Key Takeaways

**When working with existing code, distinguish what is happening, what is committed, and what is proven wrong.** Characterization tests record behavior to understand; regression tests protect true contracts and fixed bugs. A green legacy test does not prove behavior is right, and strange-looking code does not automatically prove a bug.

Before modifying, find authoritative sources of evidence, check versions and consumers, and clearly note uncertainties. Once a defect is confirmed, write a test for the right outcome, fix within a narrow scope, and only then refactor; protect output values, errors, states, side effects, data, and necessary compatibility.

This approach prevents both mistakes: **freezing old bugs into contracts** and **accidentally breaking valid behavior while cleaning up code**. It is the foundation for making existing source code **more reliable, understandable, and safer to change**.
