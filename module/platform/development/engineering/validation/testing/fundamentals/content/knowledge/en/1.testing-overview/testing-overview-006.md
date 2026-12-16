# What Evidence Does Testing Provide to Decision-Makers?

> **Chapter:** The Testing Picture  
> **Scope:** Validation & Testing Fundamentals  
> **Key Message:** The value of testing lies in **verifiable evidence** about system behavior, quality, and remaining risk. Evidence helps product teams decide whether to release, fix bugs, add tests, or accept risk on a sound basis.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **observed results**, **judgments derived from results**, and **business/technical decisions**.
2. Explain what types of evidence testing provides regarding requirements, actual behavior, coverage, defects, and risk.
3. Connect evidence to **verification**, **validation**, test levels, and test types.
4. Identify the information required for a test case and test run to be trustworthy and reproducible.
5. Read a test report, analyze metric limitations, and recommend risk-appropriate decisions.

## 2. Opening Scenario: Should We Release the Payment Feature?

A ticketing app is about to release a version featuring online payment. The development team says: “We ran 30 test cases, 26 passed—pass rate is 86.7%.” The product manager needs to decide whether to release tonight.

That 86.7% figure is **not enough** to answer. Decision-makers also need to know:

- Are the remaining four test cases **failed** or **blocked**? Which scenarios do they check?
- Was a critical scenario like **receiving two duplicate payment notifications** tested?
- On which version and environment were results recorded? Does it match the intended release environment?
- What impact do open bugs have on buyers, payment partners, and operations? Are reliable mitigations available?
- What has **not been tested**, or could not be tested in the current timeframe?

If the 26 passing test cases cover only UI rendering and normal clicks while a bug that can double-charge customers remains open, releasing carries high risk. Conversely, a minor visual flaw with a clear workaround might be accepted under agreed release criteria.

**Testing does not directly decide “release or not.”** Testing produces verified information so authorized decision-makers can weigh business, technical, and legal impacts alongside acceptable risk levels.

## 3. What Is Test Evidence?

**Test evidence** is a traceable collection of data showing **what was checked, how, under what conditions, what was observed, and what conclusion those results support**.

Saying “the feature works well” is an opinion. More concrete evidence is:

> On build `v1.4.0-rc3`, staging environment using the sandbox payment gateway, test case `PAY-02` sent the same payment notification twice for one order. The system created only one ticket, yet transaction history recorded two charge requests. The test case **failed**; request IDs, run timestamp, and defect ID `BUG-27` were saved.

The example above states the **scope of observation**. It does not yet prove every production transaction double-charges; the team must investigate further. Yet it is concrete enough to bound the hazard and prioritize action.

### 3.1. Three Information Layers to Keep Separate

| Layer | Question | Example |
|---|---|---|
| **Observation** | What did the system actually return? | Two charge records appeared after two identical callbacks. |
| **Assessment** | Does the result meet expected criteria? | Fails the rule “one order may only be charged once”; `PAY-02` failed. |
| **Decision** | Given this impact and risk level, what should we do? | Postpone releasing the payment flow until fixed and retested. |

The testing team must faithfully describe observations, justify assessment criteria, and disclose assumptions. Authority to accept release risk typically belongs to the product owner or an organizationally designated approval process.

### 3.2. Attributes of Good Evidence

| Attribute | How It Appears | What Happens If Missing? |
|---|---|---|
| **Relevant** | Tied to concrete requirements, business questions, or risks. | “100 tests passed” may have nothing to do with the biggest risk. |
| **Verifiable** | Includes expected result, actual result, logs, screenshots, traces, or reconciliation records. | Hard to distinguish product bugs from subjective impressions. |
| **Traceable** | Links requirement ID, test case, build/commit, defect, and executor. | Unknown which change was actually tested. |
| **Reproducible** | Records input data, execution steps, environment, and configuration. | Cannot investigate or confirm a bug fix. |
| **Timely** | Records run time and build; clarifies changes since that run. | Results from an old build may already be stale. |
| **Transparent about limits** | States not-run, blocked, mocked, or production-divergent cases. | Readers assume untested parts were actually tested. |

A video or screenshot can support evidence, but is not always enough: for payment errors, also check transaction records, gateway responses, and order states. Never include personal data, card details, or auth secrets in shared reports and logs.

## 4. Six Evidence Categories That Inform Decisions

### 4.1. Evidence of Requirement Fulfillment

Goal: answer **“Does the product do what was committed?”**

Evidence sources typically include acceptance criteria, test cases with expected results, actual run outcomes, and a requirements traceability matrix.

Example: Requirement `REQ-PAY-01` states that upon receiving the same payment event again, the system **must not create extra charge transactions or tickets**. Test `PAY-02` confirms whether the requirement holds or breaks under the tested conditions.

One passing test case only supports concluding that **one concrete scenario** satisfied the criteria; it does not automatically guarantee the whole requirement holds across all inputs and situations.

### 4.2. Evidence of User Behavior and Fitness for Purpose

Goal: answer **“Does the product actually solve the real-world need?”**

Acceptance testing with business representatives, user flow trials, usability testing, and accessibility testing help determine whether the product is understandable and usable in real contexts.

Example: The payment feature returns HTTP 200 and creates the right order, yet fails to show clear status after a flaky network connection. The system may satisfy a narrow technical spec while causing users to click pay again. Evidence from realistic user flows exposes problems that isolated API tests can miss.

### 4.3. Evidence of Defects and Impact

Goal: answer **“What went wrong, and how severe are the consequences?”**

In foundational lessons, distinguish:

| Concept | Meaning | Example |
|---|---|---|
| **Error (human mistake)** | Wrong decision or action in analysis, design, or coding. | Developer assumes payment callbacks always arrive exactly once. |
| **Defect / fault** | Flaw in documentation, configuration, or code that can lead to wrong behavior. | Callback handler lacks transaction uniqueness checks. |
| **Failure (runtime incident)** | System fails to perform required behavior during operation. | Duplicate callbacks lead to charging twice. |

A defect can lie dormant without causing a failure until triggering conditions occur. When logging a bug, describe the **observable failure** and investigative evidence; do not state root cause with certainty from symptoms alone.

Distinguish **severity (seriousness of impact)** from **priority (urgency to fix)**. High-severity bugs do not always have the same priority, since priority also considers exposure, release deadlines, and mitigations. Both attributes need clear rationale rather than arbitrary equivalence.

### 4.4. Evidence of Coverage and Gaps

Goal: answer **“What has been checked, and where is evidence still missing?”**

Reports can show:

- **Requirement coverage:** how many requirements have suitable tests and have been executed; distinguish “has a test case” from “test case executed.”
- **Condition and risk coverage:** whether key scenarios such as payment success, failure, timeout, duplicate callbacks, and refunds have been tested.
- **Code coverage:** statement/branch coverage from tooling; shows only whether code executed, **does not prove behavior is right**.
- **Platform coverage:** browsers, devices, OSes, integration environments, or configurations tested.

Coverage metrics only carry meaning when stating **denominator, calculation rule, scope, and timestamp**. For instance, “80% of requirements have tests” differs from “80% of requirements were tested and passed”; neither reveals whether the remaining 20% carry high or low risk.

### 4.5. Evidence of Non-Functional Quality

Goal: answer **“Does the system operate reliably and well enough under real usage conditions?”**

| Aspect | Decision Question | Evidence Example |
|---|---|---|
| Performance | Under growing load, does the system still meet targets? | p95 latency, error rate, and throughput results, with load profile and data. |
| Security | Are access control and data protection enforced as required? | Role/permission checks, data-leak checks, status of open findings. |
| Reliability | When connections drop or auxiliary services fail, how does the system respond? | Timeout, retry, recovery, and duplicate-prevention test results. |
| Usability/accessibility | Can target users complete their tasks? | Task observation results, keyboard navigation, control labels, error readability. |
| Compatibility | Does it work on supported environments? | Matrix of executed browsers/devices/versions. |

These results apply only to the stated load, configuration, data, and observation window. For example, achieving p95 under 500 ms at 100 requests/second does not mean it will hold at 1,000 requests/second or on different infrastructure.

### 4.6. Evidence of Change and Operational Readiness

Goal: answer **“Do bug fixes or new releases break previously stable functions?”**

Regression testing, smoke tests on deployed builds, integration checks, observability via logs/metrics, and recovery drills help detect side effects of changes. Still, “green CI” reflects only the checks actually present in the pipeline that passed on that exact version; check for skipped tests, flaky tests, exceptions, and environment fidelity.

## 5. Verification, Validation, and Test Levels Supply Complementary Evidence

Two common questions are:

- **Verification — “Did we build the product right according to the spec?”** Checking development artifacts and results against requirements/design: document reviews, static analysis, logic tests, and criteria compliance tests.
- **Validation — “Does the built product fit real usage needs?”** Examining usefulness and fit in user context: end-to-end business flows, user acceptance, realistic trials.

These are two complementary perspectives, not two rigid checkboxes: a single testing activity can provide evidence for both verification and validation. Document checks and reviews also produce evidence without running the program.

| Test Level | Target and Evidence Value | Common Limitations |
|---|---|---|
| **Unit / component** | Pricing logic, condition checks, state handling in small units. | Does not prove integration with real payment gateways or databases. |
| **Integration** | Communication among ticketing service, storage, and payment gateway. | May use sandboxes/mocks differing from real partner behavior. |
| **System / end-to-end** | Full ticket-buying flow across multiple components. | Hard to cover all branches; often slower and environment-dependent. |
| **Acceptance** | Scenarios representing business rules and goals, accepted by authorized stakeholders. | Does not replace security, high-load, or rare technical testing. |

Regarding **test types**, consider functional, performance, security, usability, compatibility, and reliability testing; or purpose-based types like smoke, regression, and confirmation/retest. **Level** answers “at what component scope are we testing?”; **type/purpose** answers “what attribute or hazard are we checking?” They can combine: e.g., security testing at the integration API level, performance testing at the system level.

No single test level or type yields a “comprehensive quality certificate.” Higher confidence comes from multiple complementary, risk-aligned perspectives.

## 6. Building an Evidence Chain from Requirements to Decisions

```mermaid
flowchart TD
    A["Requirements, usage goals"] --> B["Identify risks and acceptance criteria"]
    B --> C["Design test cases and select techniques"]
    C --> D["Prepare data, environment, and build"]
    D --> E["Execute: record expected and actual"]
    E --> F{"Result?"}
    F -->|Pass| G["Save passing evidence"]
    F -->|Fail| H["Log defect, analyze impact"]
    F -->|Blocked/Not run| I["Record gap, reason"]
    H --> J["Fix, retest, and regression"]
    J --> E
    G --> K["Summarize coverage, bugs, remaining risk"]
    H --> K
    I --> K
    K --> L["Recommend: release / delay / limit scope"]
```

### 6.1. Start from Risks and Testable Criteria

Before writing test cases, clarify who may be affected, failure consequences, relative likelihood/exposure, and invariants the product must guarantee. For the ticketing app:

| ID | Acceptance Criterion / Risk | Testing Priority |
|---|---|---|
| `REQ-01` | Successful payment creates exactly one ticket for the right amount. | High — financial loss / wrong order. |
| `REQ-02` | Duplicate payment callbacks do not create extra charges or tickets. | Very high — risk of double charging. |
| `REQ-03` | When payment times out, the buyer knows the status and can safely look it up. | High — risk of user retrying and causing duplicates. |
| `REQ-04` | Confirmation screen works on supported browsers. | Medium to high depending on user base. |

Priorities here are **illustrative** and must be tuned to real context. Selecting test cases by risk focuses finite testing time where failure brings major consequences.

### 6.2. Designing Test Cases to Generate Valuable Evidence

A test case needs at minimum: ID, linked requirement/risk, preconditions, data, execution steps, expected result, actual result, status, environment/build, and log/defect links if any.

For instance, for `REQ-02`:

```gherkin
Feature: Handle duplicate payment notifications
  Scenario: A payment event is delivered twice
    Given order ORD-TEST-024 is awaiting payment of 250000 VND
    And the sandbox payment gateway has confirmed one charge
    When the service receives two callbacks with the same transaction ID and event ID
    Then the order status is "Paid"
    And the system issues exactly one ticket
    And the system does not request an additional charge from the payment gateway
    And one valid payment transaction can be reconciled
```

For this test case to be trustworthy, a **test oracle** (basis for judging right/wrong) is required: the one-order–one-charge business rule, ticket count in the database, gateway call history, and reconciliation results. Simply seeing “Paid” on screen is insufficient.

Test design techniques help select high-value cases:

- **Equivalence partitioning:** valid/invalid amounts, supported/unsupported payment methods.
- **Boundary values:** exact discount threshold, just below, and just above.
- **State transitions:** awaiting payment → success/failure/timeout; testing invalid state transitions.
- **Decision tables:** combining order status, gateway result, and retried callbacks.
- **Exploratory testing:** observing real flows, unusual interactions, or misleading messages not fully specified.

You do not need every technique for every requirement. State why the chosen set of cases can uncover critical failures.

### 6.3. Tying Results to Data and Environment

Two runs of “the same test case” can differ when data or conditions change. Execution logs must therefore record:

| Info Group | Examples to Save |
|---|---|
| Version | Build/commit, feature flag configuration, API version. |
| Environment | Staging or production-like; DB version; sandbox/mock gateway; browser. |
| Input data | Test order ID, ticket price, pre-test state, account with right role (anonymized/synthetic). |
| Steps and timing | Action or request sequence, timestamp, executor/tool. |
| Expected vs actual | Status, record/ticket counts, responses, logs, reconciliation outcomes. |
| Verdict | Pass, fail, blocked, not run; defect ID and evidence links. |

Keep statuses distinct:

- **Pass:** executed and results meet criteria under recorded conditions.
- **Fail:** executed and observed behavior violates criteria.
- **Blocked:** unable to conclude because dependencies or environment prevented testing.
- **Not run:** not yet executed; cannot be interpreted as pass or fail.

Status conventions vary across tools; reports must define them clearly. Data should be reproducible, with cleanup and isolation so prior runs do not skew subsequent runs. Use synthetic or protected data aligned with data policies.

### 6.4. Choosing Manual and Automated Testing by Evidence Goal

**Automation** suits repeatable scenarios with clear expected results and stable checks—such as pricing math, callback idempotency, and API regression. Evidence should include CI results, logs, build, and test script version; investigate *flaky* tests before trusting pass/fail signals.

**Manual testing** adds value when observing UX, exploring off-script behavior, judging comprehensibility, and handling scenarios hard to automate. Evidence still requires logging steps, data, expectations, and observations, rather than writing just “checked.”

Both approaches complement each other. **Automated test count is not a direct measure of quality**: a large suite repeating the same low-risk check can be less valuable than a few tests targeting mechanisms that cause major harm.

## 7. Reading a Test Report for Decision-Making

Suppose this is an **illustrative report, not experimental results** from a ticketing app:

> **Build:** `v1.4.0-rc3` — **Environment:** staging, sandbox payment gateway  
> **Data cutoff:** 16:00, test day — **Scope:** ticket booking and online payment  
> **Out of scope:** production bank reconciliation and production load testing.

| Metric | Hypothetical Value | Interpretation |
|---|---:|---|
| Planned test cases | 36 | Denominator of execution progress; not equivalent to all possible scenarios. |
| Executed | 30/36 = **83.3%** | Six cases have not been run. |
| Pass | 26 | Met expected conditions in recorded runs. |
| Fail | 3 | Behavior violating criteria; impact must be assessed. |
| Blocked | 1 | Missing evidence due to environment/dependency. |
| Pass rate on executed cases | 26/30 = **86.7%** | Includes blocked in denominator; convention must be stated clearly. |
| Requirements with ≥1 executed test | 12/15 = **80%** | Three requirements lack execution evidence, even if tests were designed. |
| High-risk scenarios executed | 5/6 = **83.3%** | One critical scenario has not been verified. |

**What to read next:** One of the three failed tests is `PAY-02`, revealing duplicate-charge risk on duplicate callbacks. One blocked test involves a sandbox connection error. Among the 6 not-run tests, one is a high-risk scenario; require reassessing risk before making a release decision.

### 7.1. Evidence Matrix by Requirement and Risk

| Requirement | Representative Test | Primary Evidence | Outcome | Remaining Risk |
|---|---|---|---|---|
| `REQ-01` — standard payment | `PAY-01` | Sandbox receipt, right amount, one ticket. | Pass | Real payment path unverified. |
| `REQ-02` — duplicate callbacks | `PAY-02` | Two charge requests after duplicate callbacks; `BUG-27`. | Fail | **High**, duplicate-charge risk. |
| `REQ-03` — timeout | `PAY-03` | Test blocked because sandbox cannot simulate timeouts reliably. | Blocked | **Unknown**, must not be treated as passed. |
| `REQ-04` — supported browsers | `UI-05` | Checked on browser versions within test scope. | Pass | Versions outside test scope remain untested. |

The table helps readers see **what has been seen, what has not**, and the impact of gaps. A “pass” does not eliminate risk; it reduces uncertainty within the scope of tested cases.

### 7.2. Defect Reports Must Support Action

A useful defect report for `BUG-27` should include:

1. **Title and impact:** “Duplicate callbacks can record two charge requests for a single order.”
2. **Environment:** build, related services, sandbox/mock, configuration, timestamp.
3. **Preconditions and repro steps:** order in pending state, resend same event ID.
4. **Expected / actual:** expected one transaction; actual two charge requests.
5. **Evidence:** request IDs, redacted logs, timestamps, and reconciliation records.
6. **Severity, priority, status, owner:** along with rationale and impacted risks.
7. **Post-fix results:** re-run the exact failed case (*retest*) and related regression checks (*regression*).

Do not merely report “3 bugs found”: counts do not convey impact. One double-charge bug can outweigh many minor UI glitches combined.

## 8. Turning Evidence into a Decision Recommendation

Decision-makers must simultaneously weigh **release-gate conformance**, **residual risk**, **mitigation options**, and **benefits/costs of releasing or delaying**.

Practical workflow:

1. **Agree on release gates beforehand:** mandatory conditions, e.g., no unresolved critical bugs in billing flows; high-risk scenarios verified; deployment environment has smoke tests.
2. **Compare against current evidence:** which requirements pass/fail/block, remaining gaps, and which build results apply to.
3. **Quantify or rank risk with rationale:** impact, likelihood, affected users, detectability, and recoverability; state estimate confidence.
4. **Propose options:** fix and retest; narrow release scope/feature flag; strengthen monitoring and rollback; or accept risk with an identified owner.
5. **Record accountable owner and next conditions:** who approves, what criteria must hold, what extra evidence is needed, and when to re-evaluate.

| Possible Decision | When Reasonable? | Required Evidence |
|---|---|---|
| **Release** | Mandatory conditions met; residual risk within approved threshold. | Results on release build, high-risk coverage, open bugs assessed, smoke test, and monitoring plan. |
| **Delay release** | Unresolved severe failure, unverified critical dependency, or threshold exceeded. | Reproducible defect, impact/cause insufficiently understood, key tests failed/blocked. |
| **Limited rollout** | Risk zone can be verifiably isolated while still delivering value. | Feature flag/audience cap, tested blocking mechanism, ops monitoring, rollback, and risk owner. |

**For the illustrative report in Section 7**, a sound recommendation is **not yet enabling the new payment flow for all users**. Fix `BUG-27`, retest duplicate callbacks, run related regressions; unblock timeout testing and execute the missing high-risk scenario. Then re-evaluate on the exact build to be released. If choosing a limited rollout, prove the isolation mechanism and get sign-off from the accountable authority.

There is no universal “90% pass threshold” valid for every system. 100% pass on a small suite missing key scenarios can still leave major risk; conversely, some failures in an undeployed area may not block releasing another part when scope is cleanly controlled.

## 9. Common Misreadings of Evidence

| Misleading Statement | More Accurate Interpretation |
|---|---|
| “No bugs found, so the product has no bugs.” | No failures observed under **tested conditions**; testing cannot prove absolute absence of defects. |
| “90% pass means quality is 90%.” | Pass rate describes a test set and counting convention; not a direct measure of quality or release safety. |
| “95% code coverage means 95% of features work.” | Code coverage shows which code executed, not whether assertions were complete, data representative, or results right. |
| “All tests are green on CI, so production is definitely fine.” | Check tested version, environment, skipped/flaky tests, real integrations, and staging-vs-production differences. |
| “Blocked isn't a product bug, so ignore it.” | Blocked is an **evidence gap**; major unassessed risk may still remain. |
| “Fix the bug and mark Done is enough.” | Retest to prove the bug is fixed and regression test to ensure changes didn't break related areas. |
| “More tests are always more trustworthy.” | Evidence value depends on case selection, test oracle, execution quality, and risk relevance. |

### Unavoidable Limitations

Testing relies on samples, conditions, and assumptions. You cannot test every possible input, state, and interaction. Test results **reduce uncertainty** rather than giving absolute guarantees. This matters especially for systems with live data, third-party integrations, distribution, concurrency, or changing load over time.

## 10. Short Template: Evidence Summary for a Release Decision

You can use this structure in a report or go/no-go meeting:

```text
SCOPE: [feature / user journey / build]
DECISION QUESTION: [release to whom, when?]
AGREED CRITERIA: [release gates, mandatory thresholds/risks]

VERIFIED:
- [requirement/risk] -> [test & outcome] -> [evidence link]
- [non-functional scenario] -> [metrics, conditions, and limits]

LACKING EVIDENCE:
- [blocked / not run / out-of-scope tests]
- [staging vs production differences, assumptions, dependencies]

OPEN BUGS & RESIDUAL RISKS:
- [defect ID] -> [impact] -> [exposure] -> [mitigation]

RECOMMENDATION:
- [release / delay / limited rollout]
- [required work, owner, re-evaluation criteria]

RISK APPROVER: [role/authorized person]
REPORT TIMESTAMP AND BUILD: [...]
```

This template forces key conclusions to be paired with evidence and explicit uncertainty. Managers can use it to decide release timing and scope; engineers can trace back to test cases and bugs; operations teams know what to monitor.

## 11. Key Takeaway

**A useful test report does not stop at passed test counts.** It links requirements and risks to verification methods, observed results, limitations, defect impact, and action plans. The clearer, more traceable, and more business-risk-aligned the evidence, the stronger the foundation for decisions.

Whenever reading any “testing complete” claim, ask: **What was checked? On which version and conditions? Where are the blind spots? Who accepts the remaining risk?**
