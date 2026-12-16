# Distinguishing Testing, Root Cause Diagnosis, and Fixing

## 1. Detecting a Bug Does Not Mean Its Cause Is Identified

An online store specifies: **orders with an item subtotal of 500,000 VND or more qualify for free shipping**. A tester creates an order with an item subtotal of exactly 500,000 VND, yet the system still charges a 30,000 VND shipping fee.

From that single incident, three distinct activities unfold:

1. **Testing:** setting up the scenario, observing the shipping fee, comparing against the rule, and confirming a deviation from expected results.
2. **Diagnosis/debugging:** investigating why the system produced 30,000 VND: wrong comparison operator, currency rounding, input data, threshold configuration, overlapping rules, or environment fault?
3. **Fixing/remediation:** changing the problematic part, such as fixing the comparison rule in code, then verifying right behavior and checking whether other flows broke.

These are three closely linked activities with **different goals, outputs, and completion criteria**. A failed test is merely a signal to investigate; a located cause does not prove a fix works; a fix passing the previously failing test does not ensure no regressions were introduced.

In module **VALIDATION_TESTING_FUNDAMENTALS**, learners study error, defect, failure, verification, validation, test case design, data/environment, manual/automated testing, and risk-based coverage. This lesson in the **Defects and Failures** chapter connects those concepts into an end-to-end incident-handling workflow from detection to verified fix evidence.

After this lesson, you will be able to:

- Explain the difference between **detecting a failure**, **finding the cause of a failure**, and **fixing a defect**.
- Distinguish **error, defect, failure** from bugs in test scripts, test oracles, data, or environments.
- Write bug reports with reproducible evidence without presenting guessed causes as conclusions.
- Perform hypothesis-driven diagnosis, testing hypotheses through observations, logs, and controlled experiments.
- Distinguish **retest/confirmation test**, **regression test**, **verification**, and **validation** after a change.
- Recognize hard-to-reproduce bugs, concurrency bugs, flaky tests, temporary mitigations, and residual risk.

## 2. Foundational Concepts That Cannot Substitute for Each Other

### 2.1. Error, defect, and failure reside in different places

| Concept | Nature | Example for free-shipping rule |
| --- | --- | --- |
| **Error (human mistake)** | Wrong judgment or action while understanding requirements, designing, coding, configuring, or checking. | Performer interprets “from 500,000 VND” as “above 500,000 VND”. |
| **Defect / bug** | Issue existing in requirements, design, source code, configuration, or data capable of leading to wrong behavior. | Program condition uses `subtotal > 500_000` instead of `subtotal >= 500_000`. |
| **Failure (observed incident/wrong behavior)** | When software runs in a specific situation, actual behavior fails to meet defined requirements. | A 500,000 VND order is still charged shipping fees. |

The common relationship is **error → defect → failure**. Yet not every error creates a defect, nor does every defect cause a failure on every run. A defect can lie dormant for months without hitting trigger conditions. A failure can stem from multiple interacting defects or an external infrastructure factor; concluding the cause requires evidence.

In addition, a **test failure** can occur when the test itself or the environment has an issue. For example, a test expects zero shipping when subtotal **after** discount hits the threshold, whereas real requirements evaluate threshold **before** discount. If the system obeys requirements while the test’s oracle is wrong, that is a false alarm from the test, not a product defect.

### 2.2. Comparing the three main activities

| Criterion | Testing | Root cause diagnosis / debugging | Fixing |
| --- | --- | --- | --- |
| **Question** | “Does the system behave rightly under selected conditions?” | “What makes the wrong behavior appear, and what evidence proves it?” | “What must change to remove the cause and limit recurrence?” |
| **Starting point** | Requirements, risks, test cases, test oracle, and environment | Recorded failure or abnormal signal | Confirmed cause or sufficiently strong hypothesis to act on |
| **Typical actions** | Prepare data, run tests, observe, compare expected/actual | Reproduce, collect logs, trace execution flow, isolate, test hypotheses | Edit code/config/data, review, run tests, deploy controls |
| **Output** | PASS/FAIL/BLOCKED/INCONCLUSIVE, evidence, defect report | Description of failure mechanism, impact scope, proximate cause, open assumptions | Change, confirmation evidence of right fix, regression results, residual risk |
| **Done criteria** | Enough evidence to draw a verdict for the tested case | Cause explained and verified to the needed level | Change verified against acceptance criteria, ready for status transition |

One person may do all three, especially on small teams. The table distinguishes **work objectives**, not rigid job titles: testers can join debugging, and developers write and run tests.

### 2.3. Testing does not mean merely “running code to find bugs”

Testing also includes requirements analysis, designing test conditions and cases, environment prep, reviews, execution, reporting, and coverage evaluation. Defects can be found by **static testing** such as reviewing requirements, design, and code without executing the program; whereas failures are typically **erroneous behaviors observed at runtime**.

**Verification** asks whether the product meets defined specifications and constraints; **validation** asks whether the product meets real user/stakeholder needs. A fix may verify cleanly against a wrong requirement yet still fail validation because the result is useless to users. Therefore, confirm the business oracle before evaluating a fix.

## 3. From Detection to Remediation: Overall Workflow

~~~mermaid
flowchart TD
    A["Defined requirements and risks"] --> B["Design and run tests"]
    B --> C{"Any deviation in results?"}
    C -->|No| D["Record PASS within tested scope"]
    C -->|Yes / unsure| E["Collect actual, expected, environment, and evidence"]
    E --> F["Triage: determine if product, test, or environment issue"]
    F --> G{"Cause identified?"}
    G -->|No| H["Reproduce, isolate conditions, analyze hypotheses"]
    H --> G
    G -->|Yes| I["Fix cause or apply controlled mitigation"]
    I --> J["Review and confirm change"]
    J --> K["Retest exact previously failing case"]
    K --> L{"Passed?"}
    L -->|No| H
    L -->|Yes| M["Regression test related areas"]
    M --> N["Report results and residual risk"]
    N --> O["Close or continue monitoring per process"]
~~~

This diagram outlines a general workflow. In practice, triage might discover a wrong test oracle; the team fixes the **test**, not product code. For severe operational incidents, the team may **mitigate impact first** (disable feature, roll back, reroute traffic) and diagnose and fix thoroughly afterward. Any change to test conditions or assumptions must be documented.

Keep three types of results distinct:

1. **Failure evidence:** what happened, where, when, what was expected.
2. **Cause evidence:** which mechanism caused the failure; which experiments support or refute hypotheses.
3. **Fix evidence:** old failure no longer occurs under reproduction conditions, adjacent conditions and related features still meet requirements.

## 4. Running Example: Exact 500,000 VND Order Still Charged Shipping

Suppose the system has an **illustrative specification**:

> Item subtotal before shipping fee and after unit pricing, yet **before discounts**, of **500,000 VND or more** qualifies for free shipping. Otherwise shipping is 30,000 VND. Monetary values are non-negative integer VND.

The “before discounts” rule and exact 500,000 VND cutoff must be confirmed with the business owner; here they are exercise assumptions, not universal rules for every store.

### 4.1. Testing step: finding discrepancy via boundary values

A tester uses boundary value analysis to select cases:

| Test ID | Valid item subtotal (VND) | Expected fee (VND) | Actual fee on buggy build (VND) | Result |
| --- | ---: | ---: | ---: | --- |
| SHIP-01 | 499,999 | 30,000 | 30,000 | PASS |
| SHIP-02 | 500,000 | 0 | 30,000 | **FAIL** |
| SHIP-03 | 500,001 | 0 | 0 | PASS |
| SHIP-04 | 0 | 30,000 | 30,000 | PASS |

**Valid conclusion from testing:** the feature violates the rule right at the 500,000 VND threshold in the tested environment, data, and version. You cannot yet conclude specifically “developer used operator `>`” before inspecting code or the processing path. Nor does this failure prove every fee-calculation area is broken.

### 4.2. Diagnosis step: isolating before fixing

Initial hypotheses may be:

| Hypothesis | Data to inspect | Evidence to accept/refute |
| --- | --- | --- |
| H1: Comparison uses `>` instead of `>=` | Running code and actual input value at fee function | Execution condition and boundary check match failure; isolated change makes boundary pass |
| H2: Client sends wrong subtotal | Request and server-received value | If request receives 499,999 despite UI showing 500,000, cause lies upstream of comparison |
| H3: A discount altered the threshold base | Business rules, subtotal before/after promo | Two sides disagree on fee base; align oracle |
| H4: Env threshold config is 500,001 | Loaded config, env override rules | Runtime config value mismatches specification |
| H5: Test expects wrong result | Approved spec and requirement change history | If official rule is “above 500,000”, update the test |

To test H1, the team can inspect the handler actually invoked in the build under test:

~~~python
# Example intentionally containing a defect:
MOC_MIEN_PHI = 500_000
PHI_CO_DINH = 30_000

def tinh_phi_van_chuyen(tong_tien_hang_vnd: int) -> int:
    if tong_tien_hang_vnd > MOC_MIEN_PHI:  # Wrong right at 500,000 threshold
        return 0
    return PHI_CO_DINH
~~~

The `>` condition explains all three observations at 499,999, 500,000, and 500,001. However, in a real system, verify this function is the **active execution path**, runtime input values match, and no other rule alters the output. Seeing a “suspicious-looking” line of code is insufficient to declare root cause if the failure comes from a different branch.

### 4.3. Fixing step: changing the confirmed cause

Once H1 is verified and the specification has no exceptions, a fix might be:

~~~python
MOC_MIEN_PHI = 500_000
PHI_CO_DINH = 30_000

def tinh_phi_van_chuyen(tong_tien_hang_vnd: int) -> int:
    if not isinstance(tong_tien_hang_vnd, int) or isinstance(tong_tien_hang_vnd, bool):
        raise TypeError("Item subtotal must be an integer in VND")
    if tong_tien_hang_vnd < 0:
        raise ValueError("Item subtotal cannot be negative")
    return 0 if tong_tien_hang_vnd >= MOC_MIEN_PHI else PHI_CO_DINH
~~~

Example boundary and invalid-input checks using `pytest`:

~~~python
import pytest

@pytest.mark.parametrize("subtotal, expected_fee", [
    (0, 30_000),
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
])
def test_phi_van_chuyen_tai_bien(subtotal, expected_fee):
    assert tinh_phi_van_chuyen(subtotal) == expected_fee

def test_tong_tien_am_bi_tu_choi():
    with pytest.raises(ValueError):
        tinh_phi_van_chuyen(-1)
~~~

This snippet is a **miniature model for learning concepts**, omitting full currency policies, taxes, other currencies, shipping zone configs, or real promotions. Adding input validation must also fit the existing function’s contract; if legacy callers expect different rules, weigh compatible changes instead of arbitrarily widening fix scope.

### 4.4. Verification step: retest and regression are not the same

After fixing, the team must perform:

- **Retest (confirmation testing):** rerun SHIP-02 on the fixed build with the same initial data and conditions, verify fee equals 0; confirm the reported defect is resolved.
- **Regression testing:** run SHIP-01, SHIP-03, SHIP-04, cases with/without discounts, related order-creation flows, and scenarios affected by the fee function; check the fix caused no new wrong behavior.
- **Integration/system testing when needed:** confirm the return value flows cleanly through API, cart, payment total, and invoice—not just passing unit tests.
- **Business validation when uncertain:** confirm the “from 500,000 VND” policy and pre/post-discount rule match business intent.

**Editing one line of code and seeing old tests turn green is not enough** if risks spill into other flows. Regression depth must reflect change impact scope and potential failure severity.

## 5. Structuring a Test Case to Reliably Detect Failures

A valuable test case lets others reproduce conditions and independently verify expected results. Minimum fields should include:

| Component | Question | SHIP-02 example |
| --- | --- | --- |
| **Test ID / objective** | Which behavior or risk is checked? | SHIP-02 — free-shipping policy at threshold |
| **Preconditions** | What state is the system in? | Build X, supported delivery zone, no account-specific free shipping |
| **Data** | Concrete values and data source? | Pre-discount item subtotal is 500,000 VND |
| **Steps** | What to do, in what order? | Create cart → go to checkout → request shipping quote |
| **Oracle / expected** | Which rule defines right output? | Per approved policy, shipping fee equals 0 |
| **Observation / actual** | Where to read, what evidence to collect? | Fee shown in UI/API and order data; observed 30,000 VND |
| **Environment** | Which version, config, and dependencies? | Staging, build tag, region, timestamp, and relevant settings |
| **Result** | Pass, fail, or inconclusive? | FAIL; log linked defect |

If the oracle is unconfirmed—e.g., “unclear whether fee checks pre- or post-promo subtotal”—mark **INCONCLUSIVE / needs requirement clarification** instead of guessing expected results. If the environment or valid account is unavailable, mark **BLOCKED/NOT RUN**, never PASS.

### 5.1. Manual and automated testing both play roles

- **Targeted manual testing:** effective for exploring unspecified behavior, assessing UX, complex interactions, and gathering unusual context.
- **Automation:** effective for crisp rules, checking many boundaries, repeated regressions, API contracts, and stable integration scenarios.
- **Combination:** use manual/exploratory testing to discover new conditions, then add automated regression for fixed defects if the oracle is stable and maintenance cost is reasonable.

An automated test **detects only what it observes**. Asserting only HTTP 200 can pass while the DB writes wrong data or fees stay wrong. Oracle, data, and observation points matter more than how many times a script runs.

## 6. Bug Reporting: Record the Phenomenon, Separate from Speculation

When a failure is detected, the bug report must be specific enough for others to gauge impact, reproduce, and verify after fixing.

### 6.1. Defect report template for the free-shipping example

~~~text
Bug ID: SHIP-BUG-017
Title: Order with item subtotal exactly 500,000 VND is still charged 30,000 VND shipping
Environment: Staging, build X, shipping zone config V1
Reference requirement: Free shipping from 500,000 VND (pre-discount)
Preconditions: No custom shipping promo, valid cart
Data: Pre-discount item subtotal = 500,000 VND

Reproduction steps:
  1. Create cart with item subtotal exactly 500,000 VND
  2. Proceed to checkout and request shipping fee calculation
  3. Read displayed fee and fee calculation API response

Expected: Shipping fee = 0 VND
Actual: Shipping fee = 30,000 VND
Reproducibility: 3/3 runs on build X with identical data
Impact: Overcharges shipping right at policy threshold; may affect customers
Evidence: Redacted request/response, screenshots, trace ID
Links: Test SHIP-02; requirement R-SHIP-01
Root cause: Undetermined at bug creation time
~~~

The title should state **condition + erroneous behavior**. Do not write “Fix > to >=” in the title because that is a hypothesis or fix prescription, not an observation. Once diagnostic evidence is confirmed, root cause details can be appended later.

### 6.2. Severity differs from priority

| Attribute | What does it ask? | Example |
| --- | --- | --- |
| **Severity** | How serious is the failure’s consequence if it occurs? | Overcharging customers or exposing personal data has major impact. |
| **Priority** | How urgently must it be fixed relative to other work? | A bug breaking all checkouts before release day has very high priority. |

A layout glitch on a marketing page can be low severity yet high priority if a major campaign launches tomorrow. Conversely, a vulnerability triggered only under rare conditions yet carrying severe consequences may still demand urgent priority. Teams should agree on rating scales and decision owners, not treat the two labels as interchangeable.

### 6.3. A good report does not prematurely “diagnose for you”

Compare:

| Less helpful | More helpful |
| --- | --- |
| “Checkout broken, fix ASAP.” | “At 500,000 VND subtotal, checkout shows 30,000 VND shipping instead of 0 VND on build X.” |
| “Must be a DB bug.” | “After two requests with same ID, DB has two records; cause undetermined.” |
| “API wrong because test is red.” | “API test FAILS; must verify oracle, request, response, and env to classify.” |
| “Cannot reproduce, probably not a bug.” | “Observed once in production; trigger conditions missing, gathering logs/traces and frequency data.” |

Every report is a starting point for investigation. Including build, request ID, timestamp with time zone, relevant config, anonymized data, and evidence makes diagnosis effective.

## 7. Root Cause Diagnosis: A Verifiable Process

Debugging is the process of **narrowing down hypotheses** using evidence. Avoid guessing and editing multiple places at once, because when outputs change it becomes hard to tell which change actually took effect.

### Step 1 — Confirm failure nature and oracle reliability

Verify expected results against requirements docs, API contracts, or business owners. Confirm the test ran on the right build/environment, data state matched, and assertions checked the right field. If the test is wrong, fix the test per requirements; if the spec is ambiguous, clarify before blaming product code.

### Step 2 — Controlled reproduction

Record version, data, pre-run state, action sequence, and occurrence count. Try in an environment close to where the bug appeared without impacting production data unnecessarily. For timing or concurrency failures, control clocks, queues, network latency, and concurrent request count.

**Being reproducible does not mean knowing the cause.** Yet a minimal, stable reproducer is the anchor for testing hypotheses and retesting after fixes.

### Step 3 — Narrow the scope

Inspect inputs/outputs at boundaries: client → API → service → DB → response. If the discrepancy already exists in the request, do not immediately rewrite server fee math. If the request is right yet the DB holds wrong values, check mapping, transactions, business rules, and inter-service interactions.

Useful tools/evidence:

| Tool / method | Used for | Note |
| --- | --- | --- |
| Structured logs, correlation/request ID | Tracing one request across components | Never log OTPs, tokens, card details, or unnecessary personal data |
| Distributed traces | Identifying request paths and where latency/errors happen | Traces may be sampled; sampling doesn’t guarantee capturing every error |
| Debugger/breakpoints | Inspecting variables, branches, and call stacks | Can alter timing, especially on race conditions |
| Metrics | Viewing error-rate trends, latency, queue depth, resource usage | Aggregated metrics rarely pinpoint exact root cause |
| Version diffs, git bisect | Isolating changes that may have caused regressions | Requires a stable reproducer and runnable builds |
| Controlled SQL/state queries | Verifying stored data and business invariants | Avoid mutating live data during investigation |
| Minimal reproducer | Stripping unrelated factors to simplify debugging | Over-simplifying may accidentally remove the trigger condition |

### Step 4 — Formulate falsifiable hypotheses

A good hypothesis predicts **what will change if the hypothesis holds**.

Example:

> “If the failure is caused by `>` instead of `>=`, every subtotal below the threshold still gets charged, subtotals above are free, and only the exact threshold case differs from spec.”

Run three boundary cases, confirm actual inputs, and inspect the code path. If observations contradict the prediction, update or discard the hypothesis. This beats grepping for “shipping” and tweaking code by trial and error.

### Step 5 — Identify proximate cause and systemic causes

The **proximate cause** may be using `>` instead of `>=`. **Systemic causes** may be unspecified boundaries in requirements, missing boundary tests, reviews lacking a pricing-policy checklist, or test data using only 600,000 VND orders. Two layers lead to two action types: fixing code to resolve the failure, and improving process/controls to reduce recurrence risk.

“5 Whys” can prompt useful questions, yet should not be treated as a rigid ritual forcing every incident to a single cause. Real systems involve multiple interacting factors; base analysis on evidence without personal blame.

### Step 6 — Document findings and gaps

Record tested hypotheses, results, logs/traces, confirmed code path, impact scope, and remaining unknowns. Propose an appropriate fix from there. If the cause is still only partly clear during a severe incident, apply a safe mitigation first with transparently communicated risks.

## 8. When a Test Fails Yet the Cause May Not Be in the Product

### 8.1. Initial symptom triage table

| Symptom | Hypothesis to check | Diagnostic action |
| --- | --- | --- |
| New test fails after requirement change | Oracle/test case relies on old rules | Check spec and requirement change history |
| Test fails only in full suite, passes solo | Shared data, order dependency, resource contention | Run in reverse order, isolate data, check cleanup |
| UI test fails when button loads slowly | Wrong wait condition or product actually slow | Measure timing, UI state, and performance requirements |
| API test fails with HTTP 503 on staging | Dependency down, misconfiguration, or defect | Check health, logs, config, traces |
| Outcomes vary across identical runs | Race, timing, leftover data, flaky dependency, or flaky test | Record seed, clock, concurrency, correlation ID, and frequency |
| Passes at unit level, fails at integration | Component contract, config, data, or transaction | Compare data across every boundary |

A **flaky test** gives inconsistent results under supposedly constant conditions. “Flaky” describes only the symptom; the cause may lie in the test, infrastructure, **or a real product defect**. Never auto-skip flaky tests just to keep pipelines green without tracking the risk.

### 8.2. Example: hard-to-reproduce concurrency bug

A checkout page receives success callbacks from a payment gateway. The first ten thousand transactions look fine; one transaction records payment twice. The team suspects the idempotency mechanism.

**Testing step:** record both entries sharing the transaction, event IDs, arrival timestamps, and consumer states. **Diagnosis step:** generate two callbacks with the same ID, force them to arrive nearly simultaneously, inspect DB locks/constraints and transaction ordering. If sequential runs work rightly, that proves concurrency involvement without yet blaming a specific line of code.

**Fixing step:** once a race condition is confirmed, an atomic idempotency mechanism, unique constraint, or suitable transaction handling may be needed. **Verification step:** rerun contention scenarios, retries after lost responses, check record counts, side-effect counts, and regressions on other payment states.

Never treat “reran 100 times with no error” as proof a fix is complete. Repetition merely strengthens evidence across the tested schedules and configurations.

### 8.3. Bugs appearing only in production

If staging cannot reproduce, compare configuration, versions, data, load, network zones, timing, caches, feature flags, integrations, and permissions. Use safe logging/tracing without pulling unnecessary sensitive data. You can use a production-like staging mirror, monitored canary, or anonymized error records per project policy.

**“Cannot reproduce” does not mean “does not exist”.** Record inconclusive status, impact level, and ongoing monitoring plan. For high-harm live incidents, rolling back, toggling off features, or throttling traffic may take priority over finishing a complete root cause investigation.

## 9. Fixing in the Right Place: Remediation, Mitigation, and Prevention

| Activity | Purpose | Example |
| --- | --- | --- |
| **Fix proximate cause** | Eliminate confirmed defect | Change operator from `>` to `>=` in the right fee flow |
| **Mitigation / workaround** | Reduce damage before a permanent fix is ready | Temporarily disable auto-fee in one region and apply controlled manual calculation |
| **Rollback** | Revert to known stable version/config | Revert a release causing post-deploy failures |
| **Data repair** | Remediate historical damage in stored data | Refund overcharged fees and reconcile affected orders |
| **Preventive action** | Lower probability of introducing same defect class | Add boundary tests, requirements reviews, monetary data analysis rules |

A mitigation does not automatically delete a defect; a code fix does not automatically repair corrupted historical data. When bugs skew money or data, teams must address both **fixing software going forward** and **remediating historical impact** via controlled procedures.

### 9.1. Avoiding unassessed side effects in fixes

Before fixing, ask:

- Is this condition shared across multiple features? Editing a common helper can affect other callers.
- Does the current requirement have exceptions by region, user tier, currency, or campaign?
- Does it alter API contracts, DB schemas, event flows, or error handling?
- If existing data changes, is a migration/rollback plan needed?
- Must tests, docs, config, or dashboards/monitoring be updated alongside?

Prefer small, reviewable fixes with clear evidence; however, **changing few lines** is not always right if key boundary defenses are missing. A transaction contention bug may require a synchronization design change rather than adding an `if` statement.

### 9.2. When to mark “fixed”?

Depending on team workflow, **FIXED** may mean the developer submitted the change; **VERIFIED/CLOSED** usually requires confirmation testing passing on a build containing the fix. Align label definitions across developers, testers, and release owners.

Merging code, deploying, or closing an issue cannot substitute for test execution evidence. Always record the fix build, retest results, related regression cases, and remaining limitations.

## 10. Confirmation Testing, Regression Testing, Verification, and Validation

These four neighboring terms must be used consistently:

| Concept | Goal | In the shipping-fee example |
| --- | --- | --- |
| **Confirmation testing / retesting** | Verify whether the reported defect still reproduces after fixing | Rerun SHIP-02 on the new build; fee must be 0 |
| **Regression testing** | Detect new defects introduced elsewhere by the change | Run 499,999/500,001 cases, multiple shipping methods, promos, related refunds/cancellations |
| **Verification** | Verify the change conforms to defined specifications, design, or conditions | Policy from 500,000 VND and input constraints are enforced accurately |
| **Validation** | Verify the solution fits real needs and intended usage | Business owner confirms the free-shipping policy gives customers accurate totals |

Retest and regression are usually **dynamic testing activities**; verification/validation are broader **evaluation goals** that can use reviews, demos, acceptance trials, and other checks. Never use these four terms interchangeably.

### 10.1. Risk-based fix verification workflow

1. **Ensure the right build:** verify commit/build tag containing the change, configuration, and environment.
2. **Retest the original case:** reproduce the previously failing scenario with controlled data.
3. **Run neighboring cases:** boundaries, related input partitions, before/after states.
4. **Impact-driven regression:** trace function callers, integrated services, schemas, business rules, and user flows.
5. **Run at suitable levels:** unit → integration → system/acceptance depending on where defects can emerge; no need to run the entire system on every small fix without reason.
6. **Document residual risk:** untested cases, staging-vs-production gaps, concurrency uncertainty, or external dependencies.

For defects involving security, payments, safety, or data loss, evaluate coverage and approvals more strictly. No fixed test count guarantees “enough” for every fix.

### 10.2. Traceability table from bug to fix evidence

| Item | Example | Purpose |
| --- | --- | --- |
| Requirement | R-SHIP-01: free from 500,000 VND | Business oracle |
| Defect ID | SHIP-BUG-017 | Describes observed failure |
| Reproducer | SHIP-02: 500,000 VND | Condition to reconfirm |
| Root-cause evidence | Code path uses `>`; input exact 500,000 VND | Proves fault mechanism |
| Change | Fix in fee function and linked review | Connects fix to cause |
| Retest result | SHIP-02 PASS on fixed build | Confirms old failure gone in this case |
| Regression result | SHIP-01/03/04 and discount flow PASS | Checks for side effects in chosen scope |
| Residual risk | Untested on new region config or other integrations | Boundaries of conclusion |

## 11. Defect Lifecycle States and Team Collaboration

An illustrative workflow:

~~~mermaid
flowchart LR
    A["New / Reported"] --> B["Triage"]
    B -->|Missing info| C["Need info"]
    C --> B
    B -->|Accepted defect| D["In progress"]
    B -->|Not product defect| E["Rejected / Test issue / As designed"]
    D --> F["Fixed / Ready for test"]
    F --> G["Appropriate retest + regression"]
    G -->|Pass| H["Verified / Closed"]
    G -->|Fail| I["Reopened"]
    I --> D
~~~

Exact labels vary per team. “Rejected” must not be used to hide real failures; always state reasons and evidence. “Cannot reproduce” must include tried conditions, logs, and follow-up monitoring if consequences are significant.

| Role | Common responsibilities |
| --- | --- |
| **Tester/QA** | Design and run tests, record actual/expected, reproduce, report, retest, and assess regression |
| **Developer** | Analyze code flow, form cause hypotheses, fix defects, add needed tests, and review |
| **Product owner / business lead** | Clarify oracles, assess user impact, and define acceptance criteria |
| **SRE/operations or platform team** | Support logs, metrics, config, environments, production incidents, and monitoring |
| **Release decision maker** | Weigh open defects, available evidence, and accepted risks per authority |

Roles may overlap, yet handoff details must stay clear: **who reported the failure, who is diagnosing, who is fixing, who is verifying, and who decides**. Never assume one person finds, fixes, and closes every bug alone.

## 12. Common Cognitive Traps When Handling Defects

| Misleading claim | Why it is wrong | Better practice |
| --- | --- | --- |
| “Test failed means code has a bug.” | Test/oracle/data/environment may also be wrong. | Classify results and verify preconditions before concluding. |
| “We have a stack trace, so we know the root cause.” | Stack traces usually show where the failure surfaced. | Find trigger conditions and the causal chain. |
| “Just rerun the old failed test to pass and we’re done.” | Old test cannot detect all side effects. | Retest, then run regression across impact scope. |
| “Changing a few lines to turn CI green is a fix.” | May mask the failure without addressing the cause. | Verify hypotheses and check business outcomes. |
| “Cannot reproduce means no bug.” | Load, data, and timing conditions may be rare. | Preserve evidence, compare environments, continue monitoring. |
| “Just ignore flaky tests.” | Can hide race conditions or real defects. | Investigate source of non-determinism and document risks. |
| “Fixing code repairs all consequences.” | Corrupted data and affected users remain. | Plan reconciliation, data repair, and compensation if needed. |
| “Bug happened because tester didn’t test the right case.” | Blaming individuals does not fix systemic flaws. | Analyze proximate cause and process gaps, improve prevention. |
| “100% test pass means zero defects remain.” | Finite suites cover only chosen conditions and oracles. | Report coverage, limits, and residual risk. |

## 13. Practice Distinguishing Detection, Diagnosis, and Fixing

### Exercise 1 — Classify statements

Label each action as **TEST**, **DIAGNOSE**, **FIX**, or **VERIFY FIX**:

1. Run test with a 500,000 VND order, observe 30,000 VND fee, and record FAIL.
2. Compare `subtotal` on client and server, checking whether the `>` condition executed.
3. Update the comparison condition per approved rule and open a pull request.
4. Rerun the 500,000 VND case on the new build and confirm fee equals 0.
5. Rerun promo application, returns, and fee math across adjacent values.

**Hints:** (1) TEST; (2) DIAGNOSE; (3) FIX; (4) VERIFY FIX via retest; (5) VERIFY FIX via regression testing. The same person may perform multiple activities.

### Exercise 2 — Form testable hypotheses

The login API returns 401 for a valid account, only in the staging environment. Write at least **three hypotheses** and one verification check for each.

**Hints:**

| Hypothesis | Check |
| --- | --- |
| Test account data missing or wrong password | Compare user state, seed data, verify using a controlled baseline account |
| Signing key/identity store config differs from other envs | Compare inspectable configs and auth logs without exposing secrets |
| Account lockout / rate-limit rule triggered | Check lock status, timestamps, and auth events via trace ID |
| Test expects 200 while account is not yet activated | Check login contract and account activation requirements |

Without sufficient evidence, do not conclude “login API is broken”. If staging depends on an external service, check integration health.

### Exercise 3 — Design retest and regression

A defect marks a cancelled order as “paid” when a late webhook arrives. Draft a minimal plan:

- **Retest** case: create order, cancel order, send late success webhook, check final state and refund/reconciliation rule per confirmed requirements.
- **Regression** cases: in-order webhook, duplicate webhook, cancel while payment pending, retry after timeout, failed transaction, and normal completed order.
- **Observation points:** order status, payment records, emitted events, logs/traces, and reverted/reconciled data.
- **Gaps:** real partner behavior in production, parallel events under high load, and states outside the tested model.

**Hint:** Do not assume “always ignore late webhooks” if business requires recording late payment and issuing a refund. Confirm the oracle first; then write concrete expected results.

### Exercise 4 — Reading a vague bug report

You receive a bug: “Cart page sometimes calculates wrongly. Severity: Critical. Dev please fix urgently.”

Suggest details to add during triage before fixing. Suggested answer: URL/feature path, reproduction steps, cart values, pricing rules, expected/actual, frequency, version, environment, actual impact, redacted logs and data. Severity must be judged by consequence, not inferred solely from the word “sometimes”.

### Exercise 5 — Analyzing a handling cycle

An automated UI test intermittently PASSES and FAILS because it sometimes cannot find the “Place Order” button. Build a table for three possibilities: **button loads slowly**, **button not rendered due to defect**, **test uses unstable locator**. For each, list distinguishing observations and actions.

**Hint:** Measure when the button appears and API state; check DOM/screenshot/console on failure; match locator against stable attributes; compare under varying loads. If the button disappears from a product bug, fix the product; if the locator is bad, fix the test; if slow rendering violates UX criteria, treat it as a product risk rather than blindly raising script timeouts.

## 14. Practical Checklist During a Bug-Handling Cycle

### Upon detection

- [ ] **Expected result** comes from relevant requirements/contracts with confirmed interpretation.
- [ ] **Actual result**, data, preconditions, environment, version, and reproduction steps are captured.
- [ ] Evidence attached (logs/traces/screenshots/DB if appropriate), exposing no sensitive data.
- [ ] FAIL is distinguished from BLOCKED, NOT RUN, and INCONCLUSIVE.
- [ ] Impact and priority are described based on risk without guessing root cause.

### During diagnosis

- [ ] Considered errors in product, test, oracle, data, or environment.
- [ ] Formulated concrete hypotheses and falsifying experiments.
- [ ] Checked actual runtime paths and data; didn’t just skim a line of code near the error.
- [ ] Explained the chain of triggers, failure, and evidence-backed cause.
- [ ] Documented anything unreproduced, inconclusive, or needing ongoing monitoring.

### When fixing and verifying

- [ ] Fix addresses known cause, or mitigation is explicitly marked temporary.
- [ ] Necessary reviews completed, side effects checked, and data-repair plan made if needed.
- [ ] Retested exact old failure on build containing the fix under matching preconditions.
- [ ] Regression covers affected boundaries, branches, states, and integrations by risk.
- [ ] Execution results, skipped tests, environment, and residual risks recorded transparently.
- [ ] Defect closed only per agreed criteria with links among issue, fix, and evidence.

## 15. Remember

**Testing answers “what deviation was observed?”; diagnosis answers “why did that deviation appear?”; fixing answers “what changes eliminate the cause and address consequences?”.** These answers follow one another, yet one step’s output cannot substitute for another step’s evidence.

An effective team records failures objectively, diagnoses via testable hypotheses, fixes the right cause, **retests** the failed case, and **regression tests** affected areas. Above all, state clearly what was tested, which evidence supports the conclusion, and which risks remain after the fix.
