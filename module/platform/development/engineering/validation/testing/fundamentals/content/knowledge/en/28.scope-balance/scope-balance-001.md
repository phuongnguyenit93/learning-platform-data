# Prioritizing Scenarios by Impact, Likelihood, and Change Exposure

## Learning Objectives

Time, staffing, and test environments are always limited. A product may contain hundreds of features and thousands of scenarios, yet not every scenario carries the same level of danger. If testing time is divided equally, a team can spend substantial effort on low-impact UI defects while missing risks of data loss, duplicate transactions, or unauthorized access.

Risk-based test prioritization helps a team decide which scenarios should be tested first, how deeply they should be tested, and what evidence must be obtained before release. Prioritization must consider at least three dimensions:

- **Impact:** the consequences if the failure scenario occurs.
- **Likelihood:** the probability that the failure scenario occurs under expected operating conditions.
- **Change exposure:** the scope, novelty, degree of coupling, and blast radius of the part that just changed.

After this lesson, learners can:

- Describe risk in terms of a failure scenario, its cause or trigger condition, and its consequences.
- Score impact, likelihood, and change exposure using a consistent scale.
- Use an impact–likelihood matrix to determine an initial risk level.
- Adjust priority when a change touches shared components, data, security, or integrations.
- Translate risk levels into appropriate test ordering, depth, and test types.
- Explain trade-offs among coverage, time, cost, and residual risk.
- Record assumptions, evidence, and risk acceptance decisions transparently.

## 1. Why Balance Test Scope?

Test scope is the set of features, requirements, components, configurations, and scenarios considered in a testing activity. Scope balancing means allocating effort based on risk and quality objectives rather than merely counting test cases or splitting time evenly across features.

For example, a minor change to a button color and a change to refund rules may each take up one line in a changelog. However, the consequences of an incorrect refund can be far greater. If the refund system is also shared with the accounting ledger, that change can affect multiple services and require deeper testing.

Risk-based prioritization answers three questions:

1. If a failure occurs, what will be affected and how severe will it be?
2. How likely is the failure to occur under real-world conditions?
3. To what extent can the changed part expose or propagate failures?

No scoring scale predicts every defect with certainty. The goal of the model is to help the team discuss risks consistently, clarify assumptions, and focus evidence where it is needed.

## 2. Start from Concrete Risk Scenarios

Do not score a generic label such as "payment screen" or "user service." Describe a scenario that can fail:

**Asset or behavior + trigger condition + potential failure + consequence.**

For example:

> When the payment gateway responds with a timeout after recording a transaction, the user retries the payment request; if the system does not handle idempotency correctly, the account may be charged twice.

This description identifies:

- Asset: money and order status.
- Condition: a timeout does not reliably indicate whether the transaction succeeded or failed.
- Failure: the retry creates a second transaction.
- Consequence: the customer is double-charged, triggering reconciliation and refund handling.

Another scenario:

> After modifying the tenant-based order filter, a query missing the tenant condition can return orders belonging to customers of another tenant.

The consequence involves privacy and data isolation, even though the initial change may have been in a single query.

Each scenario should have an identifier, description, related components, consequence, existing evidence, linked tests, and an owner responsible for evaluation.

## 3. Three Dimensions of Priority Assessment

### 3.1. Impact

Impact describes the consequences if a failure occurs. Assessment is based on effects on users, data, business operations, security, safety, legal compliance, and recoverability.

| Score | Level | Assessment Guidelines |
| ---: | --- | --- |
| 1 | Very low | Presentation defect or minor inconvenience; does not corrupt data or block core workflows; has a simple workaround. |
| 2 | Low | A small group experiences inconvenience; secondary functionality is affected; a clear workaround exists with no long-term consequences. |
| 3 | Medium | An important business flow is degraded; a group of users or a portion of data is affected; support intervention or manual handling is required. |
| 4 | High | Core functionality stops working or processes incorrectly across a significant scope; may cause major financial, data, or operational loss. |
| 5 | Critical | Risk of losing or exposing sensitive data, cross-tenant access, legal violation, safety impact, severe financial transaction errors, or hard-to-reverse consequences. |

If a scenario has multiple types of consequences, use the most severe well-founded consequence as the impact score and document the rationale. Do not average one severe consequence with several minor consequences to lower the score.

Impact is not the number of users reporting a bug. A defect affecting a single user can still have an impact score of 5 if it exposes sensitive data or causes irreversible consequences.

### 3.2. Likelihood

Likelihood estimates the probability that a failure will occur under expected usage and operating conditions. Use history, complexity, technical signals, and trigger conditions rather than relying solely on intuition.

| Score | Level | Assessment Guidelines |
| ---: | --- | --- |
| 1 | Rare | No significant signals; trigger conditions are unlikely to occur; existing controls are strong with stable evidence. |
| 2 | Low | Can occur under certain boundary conditions; little defect history; dependencies and processing flows are relatively simple. |
| 3 | Medium | Realistic trigger conditions exist; logic has notable complexity or dependencies; testing evidence is still limited. |
| 4 | High | History of similar defects, many branches or error-prone dependencies, volatile data, unstable tests, or concerning operational signals. |
| 5 | Very high | Defect has been reproduced, recurring failures, frequent trigger conditions, or critical controls are missing/broken. |

Sources of evidence may include:

- Past defects and incidents.
- Actual usage frequency and data distribution.
- Logic complexity, number of branches, and states.
- Quality of dependencies, APIs, queues, and external systems.
- History of flaky tests, timeouts, retries, or environment errors.
- Maturity of controls, logging, alerting, and recovery.

The absence of past incidents does not mean likelihood is 1. A failure may never have occurred simply because no test existed, the right signals were not observed, or the trigger conditions had not yet arisen.

### 3.3. Change Exposure

Change exposure describes how many components and boundaries a change can touch, how novel it is, how it couples with other systems, and how far it can propagate. It helps identify regression risk introduced by changes.

| Score | Level | Assessment Guidelines |
| ---: | --- | --- |
| 1 | Local | Small, isolated change with few dependencies; does not alter contracts, data, or shared behavior. |
| 2 | Limited | One module or one flow; clear dependency boundaries; backward-compatible with good regression tests. |
| 3 | Moderately coupled | Multiple components or an API/event contract is affected; configuration or data requires additional verification. |
| 4 | Broad | Shared components, authentication, payments, data pipelines, schemas, or significant migrations are modified; multiple consumers may be affected. |
| 5 | Very broad / hard to reverse | Architectural or platform changes, new dependencies, major migrations, shared protocol changes, multi-tenant impact, or lack of a reliable rollback path. |

When assessing change exposure, examine:

- Scope of affected files, services, modules, and consumers.
- Novelty of the technology, dependency, or implementation approach.
- Changes to schemas, data, APIs, events, or integration contracts.
- Feature flags, configuration, secrets, permissions, and environment variables.
- Compatibility between old and new versions.
- Rollout scope, blast radius, and rollback/recovery paths.
- Adequacy of regression tests and post-deployment observability.

Change exposure differs from likelihood. A large change may not yet have evidence that a failure is likely, but its broad blast radius requires the team to add integration and regression checks. Conversely, a small piece of code can have high likelihood if a reproducible defect already exists.

Do not assess change exposure solely by lines of code. A one-line change in an authorization policy or tenant query can have very high exposure.

## 4. Impact–Likelihood Matrix

First, combine impact and likelihood to obtain a baseline risk level. A straightforward ranking method is:

\[
R_{\text{baseline}} = I \times L
\]

Where \(I\) is the impact score and \(L\) is the likelihood score, each from 1 to 5. This is an ordinal ranking index, not a statistical probability or an exact monetary loss value.

| Impact / Likelihood | 1 - Rare | 2 - Low | 3 - Medium | 4 - High | 5 - Very high |
| --- | --- | --- | --- | --- | --- |
| 5 - Critical | 5 / Medium | 10 / High | 15 / High | 20 / Very high | 25 / Very high |
| 4 - High | 4 / Low | 8 / Medium | 12 / High | 16 / High | 20 / Very high |
| 3 - Medium | 3 / Low | 6 / Medium | 9 / Medium | 12 / High | 15 / High |
| 2 - Low | 2 / Low | 4 / Low | 6 / Medium | 8 / Medium | 10 / High |
| 1 - Very low | 1 / Low | 2 / Low | 3 / Low | 4 / Low | 5 / Medium |

Initial conventions:

- 1–4: Low.
- 5–9: Medium.
- 10–16: High.
- 17–25: Very high.

Thresholds are conventions to start discussion. Organizations may calibrate them by product and risk appetite, but must apply them consistently within the same reporting scope.

### 4.1. Blocking Rule for Severe Consequences

Do not let multiplication downgrade an unacceptable consequence. If impact equals 5 due to risk of sensitive data exposure, safety violation, or severe loss, the minimum priority must be **High**, even if likelihood is rated low. If legal, safety, or organizational policy conditions mandate specific checks, those checks must be executed regardless of the score.

A risk with a low likelihood score but critical impact still requires preventive measures, negative tests, permission checks, and control evidence.

## 5. Incorporating Change Exposure into Decisions

The impact–likelihood matrix provides the baseline risk. Then use change exposure to decide regression depth and scope:

| Change exposure | Priority handling |
| --- | --- |
| 1–2: Local / limited | Keep baseline risk level; test the changed flow and direct regressions. |
| 3: Moderately coupled | Keep baseline level but add contract, integration, or data checks at affected boundaries. |
| 4: Broad | By default, consider raising priority by one tier when regression tests, rollback, or compatibility evidence are insufficient; expand scope to consumers and related flows. |
| 5: Very broad / hard to reverse | By default, raise by one tier; require migration, compatibility, recovery plans, and pre-deployment testing. If rollback is missing or sensitive data/tenants are involved, apply a release gate. |

Escalating by one tier is an operational rule to avoid underestimating changes with a large blast radius, not a mathematical law. If the team has credible evidence that the change is isolated, controlled, and has full rollback capability, it may keep the baseline level, provided the rationale and approver are recorded.

### 5.1. Example of Same Impact/Likelihood but Different Exposure

Two changes both have \(I=3\), \(L=3\), meaning a baseline risk of 9 (Medium):

- Fixing an error message in an independent module with no contract changes: \(E=1\). It can be tested directly along with related UI regressions.
- Changing tax calculation logic in a shared library used by multiple services: \(E=5\). This requires contract, integration, boundary data, and consumer regression testing; priority may be raised to High if compatibility evidence is insufficient.

The baseline score is identical, yet the testing strategy differs because exposure differs.

## 6. Translating Risk Scores into Test Execution Order

Four operational priority levels can be used:

| Level | Meaning | Handling |
| --- | --- | --- |
| P0 - Very high | Can cause critical consequences or block release | Test before release; require pass evidence and defect resolution; no skipping if it is a mandatory gate. |
| P1 - High | Major risk to critical flows or broad changes | Test early, covering positive, negative, and boundary cases; complete before broad rollout. |
| P2 - Medium | Has impact but can be controlled or has a workaround | Select representative, boundary, and related regression cases; document the remainder. |
| P3 - Low | Minor consequence, narrow scope, easy to detect/recover | Basic checks, sampling, or post-deployment monitoring if appropriate. |

The mapping between risk level and P0–P3 is a project convention. Very high risk typically maps to P0; High to P1; Medium to P2; Low to P3. Blocking rules such as safety, legal, security, or data integrity can elevate priority regardless of score.

Test ordering is not merely running P0 first and ignoring the rest. The team must define entry/exit conditions, decision makers, timing, and required evidence for each level.

## 7. Practical Example: Prioritizing Tests for an E-Commerce Release

Suppose a release modifies four areas: payments, order authorization, shipping fee calculation, and help content.

| Risk scenario | Impact (I) | Likelihood (L) | Baseline I×L | Exposure (E) | Proposed priority |
| --- | ---: | ---: | ---: | ---: | --- |
| Retry after timeout creates duplicate payment transaction | 5 | 3 | 15 - High | 5 | P0 - Very high |
| Tenant A user can read Tenant B orders after query fix | 5 | 2 | 10 - High | 4 | P0 - Very high |
| Incorrect shipping fee at exact free-shipping threshold | 3 | 3 | 9 - Medium | 2 | P2 - Medium |
| Help content displays one wrong label | 1 | 2 | 2 - Low | 1 | P3 - Low |

The first two scenarios are prioritized as P0 because of severe consequences and broad change impact. The shipping fee scenario can cause an incorrect monetary amount, but the change scope is narrower; boundary checks are still required. The help label can be verified quickly with a smoke test or content review.

### 7.1. Designing Tests per Risk

**Duplicate payment (P0):**

- Resend the same idempotency key after a timeout.
- Send two concurrent requests with the same key.
- Simulate a timeout after the provider has already recorded the transaction.
- Send duplicate or out-of-order success webhooks.
- Verify that only one financial transaction exists and order status is consistent.
- Test retries with a different key, an expired key, and an invalid request.
- Reconcile state between the internal system and the provider.

**Cross-tenant access (P0):**

- Tenant A user reads A's order.
- Tenant A user attempts to read B's order ID directly.
- Attempt to tamper with the tenant identifier in the request or token.
- Check list, search, export, download, and secondary endpoints.
- Verify permissions at both the API and data-access layers.
- Verify that logs do not leak data from other tenants.

**Shipping fee threshold mismatch (P2):**

- Order total just below the threshold.
- Order total exactly equal to the threshold.
- Order total just above the threshold.
- With coupons, surcharges, or partial refunds.
- Verify rounding rules and currency units.

**Wrong help label (P3):**

- Check content on the relevant screen.
- Check supported locales.
- Verify it does not break layout or help links.

### 7.2. Illustrative Time Allocation

With 16 testing hours remaining, the team might allocate:

| Scenario group | Estimated time | Rationale |
| --- | ---: | --- |
| Duplicate payment | 6 hours | P0 risk; requires testing retries, concurrency, webhooks, and reconciliation. |
| Tenant isolation | 5 hours | P0 risk; requires testing multiple endpoints and data boundaries. |
| Shipping fee | 3 hours | Boundary checks, data combinations, and pricing regressions. |
| Help content | 1 hour | Narrow scope, direct verification. |
| Buffer for retesting / investigation | 1 hour | Handling unexpected results and verifying fixes. |

This is an example illustrating allocation, not a standard ratio for every project. If a P0 test uncovers a critical defect, the team may need to shift time from lower-priority items to investigation, fix verification, and regression testing.

## 8. Choosing Test Depth and Type by Risk

A priority score indicates which scenarios need attention; it does not by itself determine how tests should be written. Failure modes and technical boundaries must be examined.

| Risk characteristic | Tests to consider |
| --- | --- |
| Business rule errors | Positive, negative, equivalence partitioning, boundary-value analysis, and decision tables. |
| State or retry behavior | State transition, timeout, retry, idempotency, concurrency, and recovery. |
| Shared API or event | Contract, schema compatibility, consumer integration, and malformed message handling. |
| Sensitive data or authorization | Authentication, authorization, tenant isolation, negative access, and audit. |
| Migration or schema changes | Forward migration, old/new data compatibility, partial failure, backup/restore, and rollback. |
| Performance or increased load | Load, stress, spike, soak, and dependency limit testing. |
| Cross-platform UI or configuration | Platform/browser matrix, locale, viewport, and feature flags. |

For P0/P1, multiple layers of evidence are usually needed:

- Logic checks at the unit/component level.
- Integration checks at service or dependency boundaries.
- End-to-end checks for critical business flows.
- Negative, boundary, and failure recovery checks.
- Observability checks: logs, metrics, alerts, and reconcilability.

Not every risk requires an end-to-end test. A lower-layer test can check many conditions faster and more reliably. Choose the test layer capable of detecting the failure with appropriate cost and confidence.

## 9. An Applicable Prioritization Workflow

### Step 1: List Changes and Impact Scope

Read requirements, pull requests, designs, migrations, configurations, and related dependencies. Record directly modified components and potentially affected consumers. Do not limit analysis to modified files alone.

### Step 2: Write Failure Scenarios

For each change, state the trigger condition, potential failure, and consequence. One change can have multiple risk scenarios; split them if consequences or testing strategies differ.

### Step 3: Score Impact

Assess the highest well-founded consequence. Consider data, financial, operational, security, safety, legal impacts, and affected users.

### Step 4: Score Likelihood

Use defect history, complexity, usage frequency, dependencies, boundary conditions, and control evidence. Note clearly when a score is based on assumptions.

### Step 5: Score Change Exposure

Examine component scope, coupling, novelty, migrations, contracts, configuration, blast radius, and rollback. Look for indirect consumers.

### Step 6: Assign Baseline Level and Apply Blocking Rules

Use the impact–likelihood matrix. Escalate priority if change exposure is broad or mandatory rules apply. Document the rationale for any tier change.

### Step 7: Select Tests and Evidence

Each high-priority risk must link to test cases, environment, data, expected results, executor, and evidence. If testing cannot yet be performed, record status as `BLOCKED` along with residual risk.

### Step 8: Update When New Signals Arrive

When defects are discovered, designs change, dependencies change, or new incidents occur, re-evaluate likelihood, exposure, and test order. Priority is not a fixed label for the entire product lifecycle.

## 10. Trade-offs in Scope Balancing

### 10.1. Breadth vs. Depth

Checking many features at a smoke level creates breadth, but can miss boundary and state defects. Deeply testing a few P0/P1 flows creates higher confidence in critical areas, but leaves other parts unverified.

The solution is to define a mandatory minimum set for critical flows, then allocate remaining time by risk. Do not claim the entire system is verified if only a few flows were tested deeply.

### 10.2. Early Tests vs. Pre-Release Tests

Early tests detect defects when fixing costs are low. Pre-release tests verify integrated builds and realistic configurations. High-risk areas require both: early verification at the appropriate layer and re-confirmation on the release build.

### 10.3. Automation vs. Exploratory Testing

Automation suits repetitive checks, deterministic outcomes, and frequent regressions. Exploratory testing is valuable when logic is new, boundaries are unclear, or unexpected behavior needs observation. A stable automated regression suite does not eliminate the need to explore new scenarios.

### 10.4. Testing Cost vs. Residual Risk

Adding tests can increase confidence, but also lengthens pipelines, adds maintenance overhead, and introduces environment dependencies. For low risk, a representative test may suffice. For critical risk, the cost of deep testing is usually justified compared to the cost of failure.

If time is insufficient to test everything, explicitly record what remains untested, potential impact, mitigations, and who approves the residual risk. Never silently drop P0/P1 items from scope.

### 10.5. Scores vs. Expert Judgment

Scoring models standardize communication but do not replace domain expertise. Two risks with the same score may need different strategies because one involves money while the other involves availability. Read scenario descriptions and evidence rather than merely sorting a table by numbers.

## 11. Residual Risk and Release Decisions

After testing, risk does not vanish automatically. Distinguish among:

- **Inherent risk:** the risk level before considering control measures.
- **Mitigation measures:** tests, reviews, access controls, rollout limits, backups, alerts, or operational procedures.
- **Residual risk:** the portion of risk remaining after those measures.

A passing test increases evidence but does not prove every condition is safe. If a test only checks a sequential retry, it does not prove concurrent request handling works. Explicitly record tested conditions and limitations.

Before release, the report should state:

- P0/P1 scenarios and their outcomes.
- Open defects, severity, and workarounds.
- `BLOCKED`, `SKIPPED`, or unexecuted tests.
- High-exposure changes and regression evidence.
- Residual risks along with mitigation measures.
- The authorized person who approves the accepted residual risk.

Testers provide evidence and recommendations. Business risk acceptance decisions belong to the authorized role under organizational governance.

## 12. Sample Matrix for Recording and Review

The following table can be used during planning or triage:

| ID | Failure scenario | I | L | I×L | E | Priority | Required evidence / tests |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| R-01 | Transaction recorded twice after retry | 5 | 3 | 15 | 5 | P0 | Idempotency, concurrency, duplicate webhook, reconciliation |
| R-02 | Query returns cross-tenant data | 5 | 2 | 10 | 4 | P0 | Negative authorization, tenant isolation, API/data layer |
| R-03 | Fee miscalculated at threshold | 3 | 3 | 9 | 2 | P2 | Boundary and coupon/fee combinations |
| R-04 | Wrong help label | 1 | 2 | 2 | 1 | P3 | UI smoke and locale |

Each team should add owner, build, test status, related defects, assessment date, and rationale for any score adjustment. Never store only numbers without failure descriptions.

## 13. Common Mistakes

| Mistake | Why it is dangerous | How to improve |
| --- | --- | --- |
| Prioritizing solely by likelihood | Rare defects with critical consequences get ranked low | Always assess impact and apply blocking rules |
| Looking only at impact, ignoring likelihood | Everything becomes urgent, making resource allocation hard | Use evidence-backed likelihood to differentiate priority tiers |
| Ignoring change exposure | Shared changes can cause widespread regressions | Map dependencies, consumers, migrations, and rollback |
| Using lines of code as a proxy for exposure | A tiny change to permissions or tenant queries can be very dangerous | Assess boundaries and blast radius, not just diff size |
| Confusing exposure with likelihood | Scores get double-counted and become hard to explain | Record failure probability and change scope separately |
| Trusting the I×L product blindly | Ordinal scores get interpreted as exact probabilities | Use as a ranking aid; keep blocking rules and judgment |
| Scoring without describing failure | Unclear what to test or what evidence is needed | Write scenarios with trigger, failure, and consequence |
| Assigning a low score because no incident occurred before | Lack of data gets mistaken for safety | Note uncertainty and review observability coverage |
| Not updating scores after defects or changes | Test ordering quickly becomes outdated | Re-evaluate whenever new signals arrive |
| Using P3 to skip mandatory checks | Can violate security, safety, or legal rules | Enforce gates independent of score |
| Testing only the happy path for P0 | Primary failure modes go untested | Add negative, boundary, retry, concurrency, and recovery tests |
| Reporting "tested" without evidence | Cannot verify scope and outcomes | Link test runs, builds, data, and results |
| Failing to record residual risk | Release decision makers remain unaware of unverified areas | State gaps, impact, mitigation, and owner |

## 14. Checklist Before Finalizing Test Scope

1. Have both direct and indirect changes been listed?
2. Does every risk have a specific failure scenario and consequence?
3. Has impact considered data, finance, security, safety, and legal aspects?
4. Is likelihood grounded in history, complexity, and real-world conditions?
5. Has change exposure accounted for dependencies, consumers, schemas, config, and rollback?
6. Have blocking rules been applied to critical-impact risks?
7. Do P0/P1 risks have assigned tests, owners, environments, data, and expected results?
8. Are negative, boundary, concurrency, or recovery tests included where appropriate?
9. Are `BLOCKED`/`NOT RUN` tests and uncovered areas clearly documented?
10. Is buffer time reserved for investigation and fix verification?
11. Do residual risks have mitigations and an approver?
12. Is there a post-deployment monitoring plan for high-exposure areas?

## 15. Practice Exercise

A team is preparing to release a new version of an order management service. There are four changes:

| Scenario | Description |
| --- | --- |
| A | Modify payment retry mechanism after timeout; historical duplicate transactions occurred and the change touches a shared service. |
| B | Add permission check when downloading invoices; a bug could expose another tenant's invoice, though no prior incident occurred. |
| C | Change shipping fee rounding at the free-shipping threshold; the change is confined to one module. |
| D | Edit tooltip text on the help screen; no business logic changed. |

Complete the following:

1. Write one concrete failure scenario for each change.
2. Score impact, likelihood, and change exposure from 1 to 5; state one reason for each score.
3. Calculate baseline risk \(I \times L\), look up the matrix, and propose P0–P3.
4. Choose at least two important tests for each scenario.
5. State which areas can be sampled or deferred and what residual risk must be reported.

<details>
<summary>Suggested Solution</summary>

One reasonable assessment:

| Scenario | I | L | I×L | E | Priority | Rationale |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| A - Payment retry | 5 | 4 | 20 | 5 | P0 | History of duplicate transactions, affects money and a shared service. |
| B - Invoice download permission | 5 | 2 | 10 | 4 | P0 | No prior incident, but data exposure consequence is critical; exposure at permission and tenant boundary. |
| C - Fee rounding | 3 | 3 | 9 | 2 | P2 | Can cause incorrect monetary amounts in one flow; localized change. |
| D - Tooltip | 1 | 2 | 2 | 1 | P3 | Minor consequence, no logic change. |

Suggested tests:

- **A:** retry with same idempotency key after timeout; concurrent requests; duplicate webhooks; reconciliation of transaction count and order status.
- **B:** Tenant A downloads A's invoice; Tenant A attempts to download B's invoice by altering ID; permission checks at API and data layers; expired download URL check.
- **C:** order total just below, at, and just above the threshold; combinations of coupons, surcharges, and rounding rules.
- **D:** verify content, locale, and layout on the relevant screen.

Both B and A must be treated as P0 due to severe consequences. Do not downgrade B solely because no incident has occurred. D can be checked quickly after P0 flows are protected. If time is short, record unexecuted tests and the residual risk approver; never present tooltip verification as substitute evidence for payment or authorization.

Scores may differ if operational data or architecture differs. What matters is explaining assumptions, evidence, and ranking rationale.

</details>

## Summary

Effective test prioritization starts from concrete failure scenarios. Impact indicates consequence, likelihood indicates probability of occurrence, and change exposure indicates how broadly a change can extend failure scope. The impact–likelihood matrix establishes baseline risk; exposure, mandatory rules, and real evidence calibrate test ordering and depth.

When resources are constrained, protect flows with critical consequences first, test deeply where changes are broad or defect signals exist, and allocate remaining effort to medium and low scenarios. Record executed tests, gaps, assumptions, and residual risks so decision makers accurately understand release confidence. Scores support judgment; testing evidence and risk acceptance accountability determine which scope is safe enough to proceed.
