# Choosing Assurance Levels Commensurate with Risk

> **Chapter:** Context and Trade-Offs  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and changeable.

Not every source code change needs the exact same level of verification before going live. Editing a sentence on a help page and editing a checkout pricing formula may differ by only a few lines of code, yet the **consequences when an error occurs** are very different. Therefore, decisions about reviews, testing, security analysis, load testing, and release methods must be based on the risk of the change in the **system context**, rather than just line count or a gut feeling that code is “simple”.

In this module, **assurance level** is the justified degree of confidence a team can achieve from evidence such as test results, reviews, analysis, monitoring, and recoverability. It is **not a 100% guarantee of zero bugs**. The goal is to select measures strong enough to detect or contain the most important failures at a reasonable cost and timeframe.

After this lesson, learners can:

- Distinguish between **risk**, **controls**, and **assurance evidence**.
- Estimate a change's risk based on failure likelihood, impact severity, blast radius, and recoverability.
- Select verification techniques suited to the types of failures to be prevented.
- Set pre-release acceptance criteria and know when to raise or lower assurance levels.

## 1. Why Can't One Verification Level Apply to Every Change?

Consider four scenarios in a retail system:

| Change | Concerning failure | Potential consequence | Assurance need |
| --- | --- | --- | --- |
| Fix a typo in product description | Broken display or lost formatting | Mainly affects reading experience | Display check, review proportional to scope |
| Modify search filter | Missing valid products, broken pagination | Customers cannot find items; lower conversion | Filter condition tests, boundary data, and search integration |
| Modify total price formula | Undercharging or overcharging | Wrong transactions, disputes, difficult reconciliation | Strict boundary testing, business cross-checks, and payment path |
| Modify order access-control check | Users see other users' orders | Data leak, violated security expectations | Negative authorization tests, security review, and monitoring |

The table above is illustrative only, **not a default classification scale**. For example, changing a mandatory legal disclaimer can have major impact; fixing a filter on an internal admin page may carry less risk than a filter used in an emergency service. Context determines severity.

If every change must go through the heaviest process, the team wastes time without necessarily improving quality proportionally. If every change is checked only superficially, rare bugs with severe losses can slip into production.

**Practical principle:** maintain a consistent baseline of quality, then add verification depth based on the specific risk of the change.

## 2. Three Concepts to Keep Separate

### 2.1. Risk Is the Likelihood of Failure and Its Consequences

A simple way to think about it:

```text
Risk ≈ Likelihood of failure × Impact severity when it occurs
```

This is a mental model, **not a formula sufficient to calculate risk precisely**. When reliable probability data is unavailable, use qualitative levels and state assumptions clearly instead of assigning numbers that only look precise.

When assessing a change, consider:

- **Likelihood of failure:** complex conditions, new code, poorly understood areas, external dependencies, scale of data or protocol changes.
- **Impact:** financial errors, data loss, information exposure, service disruption, safety, legal obligations, or reputation.
- **Exposure:** how many users, requests, transactions, or systems pass through that code.
- **Detectability:** will bugs be caught early by tests, alerts, or reconciliation, or only surface through customer complaints?
- **Recoverability:** can the feature be turned off or reverted; to what extent can data, transactions, or leaked information be recovered?

These latter factors are not necessarily terms in a single multiplication. They help **adjust priority** and determine the types of controls needed.

### 2.2. Controls Are What the Team Does to Reduce Risk

For example: adding boundary tests to reduce comparison bugs; enforcing authorization checks to block unauthorized access; rolling out to a small cohort to limit blast radius; monitoring reconciliations to detect transaction discrepancies.

Some controls **prevent bugs**, some **detect bugs**, and some **reduce impact after a bug occurs**. They should not be treated as complete substitutes for one another.

### 2.3. Assurance Evidence Is a Verifiable Result

Examples:

- A test suite containing `discount == subtotal` and its execution result on the candidate version.
- A review record demonstrating the algorithm was cross-checked against pricing rules.
- Load test results under explicitly described load and configuration.
- Authorization tests confirming User A cannot read User B's orders.
- Monitoring, alerting, and response procedures that have been rehearsed.

Statements like “already tested”, “the code is small”, or “the author is very experienced” **are not sufficient evidence** unless they state what was checked, on which version, and under what conditions.

## 3. Assessing Risk Before Choosing Techniques

A compact process can start from the **failure path**: what can go wrong, why could it go wrong, who is affected, and how can it be detected or remediated?

### Step 1: Define Scope and Expected Behavior

Record the changed code, its callers, input/output data, side effects, and contracts that must hold. Identify relevant requirements for correctness, security, performance, reliability, maintainability, and operability.

For example, modifying `calculatePayableVnd()` is not just modifying a subtraction: the result may be used to create payment transactions, issue invoices, award loyalty points, and process refunds.

### Step 2: List Meaningful Failure Scenarios

Do not just ask “does the function run?”. Try asking:

1. Which boundary conditions or unusual inputs produce wrong results?
2. Do two concurrent requests, retried messages, or a disrupted partner create unexpected behavior?
3. Can a user with wrong permissions trigger this processing flow?
4. Does a failure mutate data or produce irreversible side effects?
5. By what signals will operators know an error occurred?

### Step 3: Assign Risk Levels with Explanations

A qualitative matrix can support discussion:

| Likelihood \ Impact | Low | Medium | High |
| --- | --- | --- | --- |
| **Low** | Low | Low or medium | High, needs close scrutiny |
| **Medium** | Low or medium | Medium | High |
| **High** | Medium | High | High |

The “needs scrutiny” cells remind the team that a **rare bug causing severe loss** still deserves thorough checking. The matrix is a communication tool; it does not automatically decide whether a release can proceed.

Each assessment should include a short sentence:

> “Changing the free-shipping rule has medium financial impact, high transaction volume, easily broken threshold conditions, and slow detection without reconciliation; therefore prioritize boundary tests, integration tests, and revenue/fee monitoring.”

### Step 4: Identify Residual Risk

After applying controls, uneliminated risk may still remain. State clearly what remains unverified, who has authority to accept that risk under team processes, and the monitoring plan. Do not translate “100% tests pass” into “100% safe”.

## 4. Selecting Assurance Levels Based on Risk

Three **reference levels** can be used for discussion. An organization may use different naming or criteria; do not treat the table below as a mandatory standard for all projects.

| Level | Typical change | Evidence to prioritize | Pre-release conditions |
| --- | --- | --- | --- |
| **Basic** | Low-impact presentation changes, easy to revert | Proportional review, visual check or small tests, project baseline checks | Expected behavior works with no visible defects in the affected scope |
| **Enhanced** | Frequently used business logic, multiple branches, or integrations | Unit and boundary tests, integration tests, rule review, regression checks on affected areas | Critical scenarios and relevant integrations pass; severe defects resolved |
| **Rigorous** | Payments, authorization, sensitive data, critical services, or hard-to-recover paths | Rule verification via test cases/reconciliation, failure and concurrency testing, appropriate specialist review, load tests or security analysis where relevant, monitoring and response plan | Evidence for high-loss scenarios has been verified; residual risks are evaluated and accepted with justification |

A high level **does not mean running every possible tool**. Load testing adds little value if a change only affects a low-frequency access check; authorization testing is the focus in that case. The right assurance level means **depth and type of evidence match how the system can fail**.

Conversely, baseline checks valuable across the whole project (e.g., compilation, formatting checks, core test suites) typically still run for every change. Risk tiering adds targeted checks; it is not an excuse to drop existing baseline protections.

## 5. Matching Each Risk to Verification Techniques

| Risk to control | Appropriate technique | Limits to understand |
| --- | --- | --- |
| Wrong formula, wrong threshold condition | Unit tests, boundary-value testing, comparison with independent business examples | Only verifies described cases or properties |
| Change breaks old behavior | Regression tests, checking affected user flows | Existing test suite may lack new scenarios |
| Wrong API contract, wrong data types, wrong service interaction | Contract tests, integration tests with realistic configuration | Test environment may differ from production |
| Duplicate actions, data races, concurrency bugs | Request-retry testing, concurrency tests, idempotency and data-integrity checks | Testing struggles to cover every interleaving schedule |
| Unauthorized access, data leak | Lightweight threat modeling, authorization flow review, negative tests, appropriate analysis tools | Automated scanning does not replace understanding the permission model |
| Slow, overloaded, or excessive resource use | Benchmarks with clear conditions, load/stress tests, measuring latency and resource metrics | Results depend on data, load, and environment |
| Bugs appearing only after release | Gradual rollout, purposeful logs/metrics, alerts, recovery procedures | Monitoring mainly helps detect/mitigate after a bug has occurred |

**Testing, reviews, and monitoring answer different questions.** A green unit test suite does not prove the system preserves data when a connection drops; a good dashboard does not prove the algorithm is right at boundary values.

## 6. Java Practical Example: Calibrating Assurance Depth for Payment Calculation

Suppose a retail app computes the amount a customer must pay according to these rules:

- `subtotalVnd` is the valid item subtotal before applying the discount under consideration.
- `discountVnd` is non-negative and not greater than `subtotalVnd`.
- The result must equal `subtotalVnd - discountVnd`, non-negative.
- Values use Vietnamese dong in `long`.

This is an illustrative example; real systems may include taxes, rounding, shipping fees, multiple promotions, and other rules.

### 6.1. Clear Code Is a Starting Point, Not Sufficient Evidence

```java
public final class CheckoutPricing {
    private CheckoutPricing() {
    }

    public static long calculatePayableVnd(long subtotalVnd, long discountVnd) {
        if (subtotalVnd < 0 || discountVnd < 0 || discountVnd > subtotalVnd) {
            throw new IllegalArgumentException("Invalid subtotal or discount");
        }
        return subtotalVnd - discountVnd;
    }
}
```

The function is short, readable, and expresses part of the data contract. However, because the result can determine the **actual amount charged to the customer**, risk assessment must also examine where this function is called and how the result is stored, transmitted, or reused.

### 6.2. Choosing Evidence Close to the Rules

With JUnit 5, basic test cases might look like:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CheckoutPricingTest {
    @Test
    void keepsFullSubtotalWhenDiscountIsZero() {
        assertEquals(100_000L, CheckoutPricing.calculatePayableVnd(100_000L, 0L));
    }

    @Test
    void returnsZeroWhenDiscountEqualsSubtotal() {
        assertEquals(0L, CheckoutPricing.calculatePayableVnd(100_000L, 100_000L));
    }

    @Test
    void rejectsDiscountGreaterThanSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> CheckoutPricing.calculatePayableVnd(100_000L, 100_001L));
    }

    @Test
    void rejectsNegativeInputs() {
        assertThrows(IllegalArgumentException.class,
                () -> CheckoutPricing.calculatePayableVnd(-1L, 0L));
        assertThrows(IllegalArgumentException.class,
                () -> CheckoutPricing.calculatePayableVnd(100L, -1L));
    }
}
```

These tests protect several important boundaries, yet are not enough to conclude “checkout is safe”. For all valid inputs, we can also check **properties**:

```text
0 <= payableVnd <= subtotalVnd
payableVnd + discountVnd == subtotalVnd
```

Because `0 <= discountVnd <= subtotalVnd <= Long.MAX_VALUE`, the addition in the second property cannot overflow `long` if values obey the example contract. Property-based testing can add coverage across many values instead of only a few manual examples.

### 6.3. Extending Assurance Along the Transaction Path

Suppose the returned value is sent to a payment gateway and saved to an orders table. Critical bugs may lie **outside the pricing function**:

| Scenario | Additional evidence needed |
| --- | --- |
| Order stores one amount, payment charge uses another | Integration test reconciling order total with payment request |
| Retrying request after timeout creates two charges | Retry testing and idempotency checks on the payment flow |
| Customer tampers with `orderId` in request | Order-ownership authorization tests at entry points |
| Promotion service returns stale result | Data contract checks, behavior when data is out of sync or service fails |
| Bug discovered after real transactions occur | Discrepancy monitoring in reconciliation and remediation procedures for affected transactions |

“Rolling back a version” **does not automatically reverse** collected money or written data. For hard-to-reverse transactions, the team must define how to stop ongoing impact, reconcile, and make users whole.

### 6.4. Same Function, Different Assurance Requirements

If the function is used to **display an indicative price in a demo unconnected to real transactions**, bug impact may be lower. If used as the source of truth to **collect real money at scale**, the assurance level must be significantly higher. The complexity of the Java snippet has not changed, but the **usage context and failure consequences** have.

## 7. Establishing Pre-Release Acceptance Criteria

Do not wait until right before release to decide “is this enough testing?”. From prioritized risks, define **verifiable acceptance criteria** upfront.

Example for a pricing calculation change:

1. Consistent specification exists for totals, discounts, units, and invalid conditions.
2. Boundary values and invalid-data tests pass expected outcomes on the release-candidate code.
3. Flow from order to payment request passes integration testing without amount discrepancies.
4. For paths allowing retries, duplicate-charge prevention behavior is verified.
5. Responsible stakeholders have reviewed residual risks per team process.
6. Post-release discrepancy detection is in place with a designated responder.

Criteria need to be **measurable and tied to behavior**, rather than just stating “coverage over X%” or “run for X minutes”. Code coverage is a useful signal, but does not prove high-risk scenarios were checked.

Similarly, **no errors during load testing** is meaningful only within the tested load, data, configuration, and duration. Always record the conditions of evidence so others understand its limits.

## 8. Adjusting Assurance Levels as Development Progresses

Risk does not stand still. A change can become more concerning when:

- The feature opens to more customers or processes larger data volumes.
- The flow begins touching sensitive data, real money, or external systems.
- A prior bug reveals a scenario the test model did not anticipate.
- The team loses observability, loses recoverability, or changes dependency architecture.

Conversely, risk can decrease when the team understands the domain better, builds reliable regression tests, limits blast radius, or adds recovery mechanisms. Lowering verification depth for a specific change must still rest on evidence and actual risk scope.

A pragmatic cycle:

```mermaid
flowchart TD
    A["Describe change and context"] --> B["Identify failure scenarios"]
    B --> C["Assess impact and likelihood"]
    C --> D["Select controls and required evidence"]
    D --> E["Execute review, testing, and related checks"]
    E --> F{"Is residual risk acceptable?"}
    F -->|Not yet| D
    F -->|Yes| G["Release within appropriate scope"]
    G --> H["Monitor, reconcile, learn from incidents"]
    H --> B
```

When releasing gradually, be clear about what is being limited. Enabling a feature for only 1% of users can limit exposure for a display bug, yet if that 1% still executes irreversible financial transactions, pre-release assurance must still be sufficiently rigorous.

## 9. Common Trade-Offs and Misconceptions

### “Everything must have 100% code coverage”

High coverage can uncover code paths not executed during tests, but says nothing about the quality of *assertions* or whether business rules were properly verified. Prioritize high-impact cases, boundary values, key interactions, and previously seen bugs.

### “Small changes mean low risk”

A one-line change from `>=` to `>` on a free-shipping threshold can affect thousands of orders. A small configuration change can open unauthorized access. Change size is reference context, not a proxy for consequences.

### “We have automated tests, so no review is needed”

Automated tests excel at catching behavior deviating from described cases. Reviews help catch mistakes in the description itself, side effects, or security risks the test author did not anticipate. The two activities complement each other.

### “The system can roll back, so thorough checking isn't needed”

Rollback can shorten downtime, but does not delete leaked data, recall already-sent notifications, or automatically fix wrong transactions. Recoverability must be assessed by **impact type**, not merely by deployment action.

### “High risk means using as many tools as possible”

Adding tools does not automatically yield useful evidence. If worried about authorization, test unauthorized access; if worried about amounts, verify calculations, reconciliation, and payment flows. Invest in controls matched to failure scenarios.

### “One risk assessment is enough”

When context, usage frequency, or dependencies change, old evidence may no longer be representative. Revisit risk upon significant changes or when operational results show initial assumptions no longer hold.

## 10. Reviewer Question Checklist

| Question | If unanswered |
| --- | --- |
| Which behavior changes and where is it used? | Trace call sites and related data before evaluating |
| Which failure causes the greatest loss? | Write concrete failure scenarios, not just “there's a bug” |
| Are there important boundary, invalid-input, or concurrency cases? | Add tests or analyze those specific cases |
| Which correctness, security, performance, or reliability checks are needed? | Choose techniques targeting the threatened quality attribute |
| What does existing evidence verify, and on which version? | Add traceable results; state limits clearly |
| How will escaped bugs be detected and recovered? | Build monitoring signals and suitable remediation plans |
| Who has authority to accept residual risk? | Apply team decision process prior to release |

## 11. Practice Exercise

A team plans to change the free-shipping condition from **post-discount total ≥ 500,000 VND** to **≥ 600,000 VND**. The change lies in a single Java constant.

Build an assurance plan for two contexts:

**Context A:** a simulated feature for student practice, no real transactions.

**Context B:** a live system processing real orders, used by many customers daily, with shipping fees sent to a payment service and stored for reconciliation.

For each context, answer:

1. What are the two most concerning failure scenarios?
2. How do impact, blast radius, and reversibility differ?
3. Which boundary test cases are needed? At minimum examine **599,999 VND** and **600,000 VND**.
4. Are integration tests, reconciliation checks, or post-release monitoring needed? Why?
5. What conditions allow the team to conclude residual risk is acceptable?

Hint: changing a constant does not necessarily make the code harder, yet in Context B a mismatch between displayed amount, charged amount, and stored data carries significant consequences. Evidence must cover the **actual data path**, not just a single comparison.

## Key Takeaways

An appropriate assurance level is an **evidence-backed degree of confidence**, chosen from failure scenarios and consequences in the usage context. Identify risks first, pair risks with suitable controls, verify evidence across the relevant scope, and re-evaluate when conditions change. Code quality is not just about readable code or passing a few cases; quality also depends on identifying and controlling the failures that matter most to users and the product.
