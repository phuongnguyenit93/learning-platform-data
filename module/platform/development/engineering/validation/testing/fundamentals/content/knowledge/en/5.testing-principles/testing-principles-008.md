# Applying Testing Principles When Selecting and Interpreting a Test Case

## Learning Objectives

After this lesson, learners can:

1. Explain the **seven testing principles** and turn each principle into practical decisions when selecting test cases.
2. Justify why a test suite is selected by **risk, boundary values, state, and context**, rather than trying to test every input.
3. Distinguish **a test case**, **an execution run**, and **the conclusions** supported by evidence from that run.
4. Interpret PASS, FAIL, BLOCKED, and inconclusive results accurately; never infer from a single PASS that the product is completely bug-free.
5. Know when to clarify requirements, design additional test cases, change datasets, or re-evaluate coverage and user goals.

## 1. Starting from a Practical Decision: What Should We Test First?

Suppose a team builds an **online class enrollment** feature, with each class capped at 30 seats. Students select a class, submit a request, and receive confirmation when enrolled successfully. The team has one time-boxed test session before release.

Even for a seemingly simple feature like this, a tester immediately faces many questions:

- When a class has 29 students, does the 30th student enroll successfully?
- When a class hits 30 students, does the system reject the next person?
- If two people enroll nearly simultaneously when only one seat remains, could a 31st student slip in?
- If the network flickers and a student resends the request, are two records created?
- If a student has never enrolled yet tries before opening time, what should happen?
- When the system reports success, can the student actually see and read the confirmation code?

These cannot be answered by clicking through a few random actions and calling the feature "stable." We must define **expected behavior**, select scenarios yielding the richest information, capture **actual behavior**, and conclude strictly within the verified scope.

### 1.1. Hypothetical Rules Agreed for This Practice Exercise

To give examples clear expected results, we use the following requirements. These are **hypothetical rules for an illustrative system**, not a universal standard for every training platform.

| ID | Rule to Verify |
| --- | --- |
| R1 | A class holds at most **30 valid enrollment records**. Once full, new requests are rejected and no record is created. |
| R2 | Each student may hold **at most one valid enrollment per class**. A new request from an already-enrolled student reports "Already enrolled." |
| R3 | Enrollments are accepted only within **[09:00:00, 17:00:00)** on enrollment open day, in **Asia/Ho_Chi_Minh** timezone. 09:00 is accepted; exact 17:00 is rejected. Time is determined server-side. |
| R4 | Successful enrollment creates exactly one valid record and returns a confirmation code; user notification and persisted data must stay consistent. |
| R5 | When the same enrollment request is resent with the same request ID, the system creates no duplicate record and returns the original request's outcome. |
| R6 | On supported UIs, students can perceive success/failure status and read the confirmation code via keyboard or screen reader. |

**Shared Preconditions:** Valid test accounts; classes, enrollment lists, and the test clock can be reset; each case has isolated data; no concurrent drop/cancel jobs run unless explicitly stated in a test case. R1 and R4 are evaluated against server-side persisted state, not merely a UI counter.

This gives us a source defining correctness: rules R1–R6 and acceptance criteria confirmed by the product owner. That source is the **test oracle**. If a rule is unclarified, testers must ask and record assumptions instead of turning guesses into expectations.

## 2. The Seven Testing Principles: Meaning, Decisions, and Limits

The principles are **ways of thinking to select and interpret evidence**. They are not a rigid checklist of identical actions for every project.

| Principle | Impact on **Selecting** Test Cases | Impact on **Interpreting** Results |
| --- | --- | --- |
| **1. Testing shows the presence of defects, not their absence** | Pick scenarios likely to expose meaningful deviations. | PASS means only that observed conditions matched expectations in that run. |
| **2. Exhaustive testing is impossible** | Use equivalence partitioning, boundary values, and risk priority to sample. | State untested scenarios and coverage limits explicitly. |
| **3. Early testing saves time and cost** | Check requirements, examples, and designs before runnable code exists. | Spotting spec ambiguities is itself a valuable test outcome. |
| **4. Defects cluster together** | Focus extra attention on areas with defect history, high churn, or complex coupling. | Many bugs in one area signal updating risk, not proof other areas are safe. |
| **5. Tests can wear out over time** | Refresh data, add conditions, and run exploratory checks as software changes. | A repeatedly passing suite may still miss bug classes never tested. |
| **6. Testing is context dependent** | Choose depth, techniques, tools, and rigor matching bug consequences. | Concluding "tested enough" must tie to usage context and accepted risk. |
| **7. Absence-of-errors is a fallacy** | Test user goals, workflows, and real-world experience too. | Spec conformance alone does not ensure real needs are met. |

In some older texts, Principle 5 is called the **"pesticide paradox."** Phrasing it as "tests wear out" highlights the need for continuous improvement, never implying you should delete valuable regression tests.

### 2.1. Principle 1: PASS Is Not a Certificate of "Zero Bugs"

Suppose TC-01 tests a new student enrolling when a class has 10/30 students. The class increments to 11/30 and returns a valid confirmation code.

From that result, we **can** state: "In environment X, with 20 open seats and a single valid request, enrollment succeeded per R1 and R4." We **cannot** state: "The system has no capacity bugs," because full classes and concurrent enrollments remain untested.

This principle steers selection toward plausible failure hypotheses: boundaries, state transitions, retries, or cross-service integration. When a FAIL occurs, evidence demonstrates **deviating behavior** under reproduced conditions; exact root cause still demands investigation.

### 2.2. Principle 2: Cannot Try Everything, So Sample with Justification

A class can have 0–30 occupants, multiple timezones, browsers, thousands of accounts, varying network latencies, and countless request orderings. Combinations explode rapidly. Even considering just 31 seat counts, 3 student states, 3 timestamps, and 4 network states yields **31 × 3 × 3 × 4 = 1,116** combinations—before even counting concurrency or devices.

Hence, select representative cases:

- **Equivalence partitioning:** class with open seats vs. full class; new student vs. already-enrolled student.
- **Boundary values:** 29/30 before enrollment, 30/30 before enrollment; 08:59:59, 09:00:00, and 17:00:00 on the server clock.
- **State transitions:** one seat left → full; unenrolled → enrolled; not open yet → open → closed.
- **Risk-based combinations:** one seat left **and** two concurrent requests; request persisted **and** network drops the response.

Boundary values are potent because comparison errors often occur around `<`, `<=`, or right as state flips. Representative data does not promise finding every defect; it ensures purposeful use of resources.

### 2.3. Principle 3: Testing Can Begin Before the Program Exists

Reading the requirement "A class has 30 seats," a tester should ask early:

1. Does 30 count submitted requests or **valid enrollments**?
2. With one seat left and two simultaneous requests, who wins? Is there a hard guarantee **never to exceed 30**?
3. Is a retry after timeout treated as a new enrollment or continuation of the prior request?
4. Which clock/timezone defines "enrollment during the day"?

This is **static testing** on requirements and design: reviewing to uncover contradictions, missing conditions, and missing observation criteria. Fixing rules before building usually costs far less than changing multiple application layers post-release. Not every question is a defect; sometimes it is a gap needing a business decision.

### 2.4. Principle 4: Bug-Prone Areas Deserve Closer Attention

Suppose across three iterations, concurrent enrollment handling frequently produces bugs while the class-info page rarely does. We have reason to weight testing toward enrollment transactions, capacity enforcement, and retry handling.

However, read data carefully:

- **High bug counts** may reflect complex logic, frequent churn, or heavier testing.
- **Low bug counts** may indicate stability, or simply that few people tested that area.
- **Severe bugs** and **recurring bugs** can matter far more than total minor bug counts.

Focusing on clusters allocates effort wisely; minimal baseline coverage is still needed across other flows and components.

### 2.5. Principle 5: Running the Same Suite Forever Creates False Security

Suppose an automated suite contains only "10/30 → 11/30" and stays green across 50 builds. That helps catch regressions on the normal branch, yet never tests 30/30, concurrent requests, or expired clocks.

Improve by:

- Keeping regression tests that caught past real bugs; adding cases for new failures once root cause is understood.
- Periodically reassessing risk, adding boundary values and safe/anonymized realistic data.
- Checking code, config, and integration changes to adjust the suite.
- Mixing in exploratory testing: ask fresh questions, try unusual sequences, see where state could be misread.
- Auditing always-green tests that assert too little or use weak oracles, rather than blindly inflating test counts.

Repeatability controls regressions; **targeted diversity** uncovers previously undetected defect classes.

### 2.6. Principle 6: Context Dictates Testing Depth

A misaligned icon on a class-overview page carries very different consequences from letting 31 students into a 30-seat class. Checking capacity may require transaction- and database-level tests with controlled concurrent requests and latency. Checking whether students perceive status requires observing the UI and user behavior, including keyboard/screen-reader support if required.

For apps impacting safety, finances, or legal compliance, testing scope and evidence must be stricter. **No universal test case count** guarantees proper quality for every system.

### 2.7. Principle 7: All Spec-Compliant Tests Can Still Miss the Goal

Suppose R1–R5 all PASS, yet the "Enroll" button renders off-screen on phones, keyboard-only learners cannot reach it, or assistive tools cannot read the success banner. The system might track seat counts accurately while **failing to serve a segment of learners**.

That is why we combine:

- **Verification:** Does the system conform to R1–R6 and agreed criteria?
- **Validation:** Can learners actually find the class, complete enrollment, and understand outcomes in their usage context?

Functional testing is necessary, yet **never replaces** examining real needs and experience.

## 3. Risk-Based Test Selection Under Time Constraints

### 3.1. Ask About Consequences Before Counting Tests

Without time to run everything, prioritize along two intuitive axes:

- **Impact:** if a bug occurs, what are the consequences for learners, operators, and data?
- **Likelihood:** how likely is the bug given complexity, recent changes, bug history, usage frequency, and dependencies?

In practice, also weigh **alternative detectability**, recovery cost, mandatory obligations, and current coverage. The matrix below is an **illustrative evaluation**, not measured metrics from a real project.

| Risk | Impact | Assumed Likelihood | Testing Direction |
| --- | --- | --- | --- |
| Exceeding 30 seats on simultaneous enrollment | High | Medium | High priority: send parallel requests, inspect server record count. |
| Duplicate enrollment on retry after timeout | High | Medium | High priority: check request ID and state after retry. |
| Admitting 31st student when class is already full | High | Medium | High priority: exact 30/30 boundary case. |
| Accepting enrollment outside time window | Medium | Medium | Verify exact open/close boundaries on server clock. |
| Confirmation code unreadable by screen reader | Medium to high depending on target users | Unknown | Test accessibility per R6; clarify real usage prevalence. |
| Secondary intro text wraps awkwardly | Low | Medium | Check once higher-priority risks are covered. |

**Prioritization does not mean permanently ignoring** lower items. It sets the order of evidence investment under finite resources.

### 3.2. Candidate Test Case List

In the table below, each case starts from an **independent class state**; do not run TC-02 and implicitly reuse its resulting 30/30 state for TC-03. For time-sensitive cases, use a server-side test clock.

| Case | State / Input | Core Expected Result | Selection Rationale |
| --- | --- | --- | --- |
| **TC-01** | 10/30; new student; 10:00; single request | Succeeds; reaches 11/30; one confirmation code. | Baseline flow, control before tougher cases. |
| **TC-02** | 29/30; new student; 10:00 | Succeeds; reaches exact 30/30. | One-seat-left boundary value. |
| **TC-03** | 30/30; new student; 10:00 | Rejected; stays 30/30; no new enrollment code. | Full-class branch, high impact. |
| **TC-04** | 29/30; two new students A and B send concurrently; 10:00 | Exactly one accepted, one rejected; total exact 30/30. | Last-seat contention risk, integrity check. |
| **TC-05** | 25/30; already-enrolled student C sends **new** request | Reports "Already enrolled"; stays 25/30, no second record for C. | Already-enrolled student partition. |
| **TC-06** | 29/30; same student D resends **same request ID** after first succeeded with lost response | One record for D; total 30/30; retry returns original enrollment outcome. | Retry handling and consistency. |
| **TC-07** | 25/30; new student; 08:59:59 | Rejected; stays 25/30. | Just before opening time. |
| **TC-08** | 25/30; new student; 09:00:00 | Succeeds; reaches 26/30. | Exact opening boundary. |
| **TC-09** | 25/30; new student; 17:00:00 | Rejected; stays 25/30. | Exact closing boundary. |
| **TC-10** | Successful enrollment on supported mobile UI; keyboard/screen reader only | Learner clearly perceives status and confirmation code. | R6 and real-world usage goal. |

Notations 10/30, 29/30, and 30/30 denote **existing valid enrollments / capacity** before starting the case. "Concurrent" in TC-04 must be genuinely synchronized at request reception, not merely clicking fast on one computer.

With capacity for only **six cases** in round one, assuming concurrency logic recently changed and retry bugs occurred before, a defensible pick is **TC-01, TC-02, TC-03, TC-04, TC-05, TC-06**. TC-01 confirms the baseline works; TC-02/03 probe capacity boundaries; TC-04/06 cover high-impact risks; TC-05 protects the no-duplicate-student rule. TC-07–09 and TC-10 become **documented gaps** to schedule next or elevate if time/accessibility gates release.

Do not interpret "completed 6/10 cases" as "quality is 60%" or "60% of bugs covered." That is merely **execution progress against the current list**, saying nothing about case-selection quality or remaining risks.

### 3.3. Decision Flowchart for Selecting Cases

~~~mermaid
flowchart TD
    A["Requirement or flow to test"] --> B{"Are expectations clear enough to judge PASS/FAIL?"}
    B -->|"Not yet"| C["Clarify rules, data, and oracle"]
    B -->|"Yes"| D["List critical risks and states"]
    C --> D
    D --> E["Pick partitions, boundaries, state transitions, risky combinations"]
    E --> F{"Time or environment constraints?"}
    F -->|"Yes"| G["Prioritize by impact, likelihood, and evidence cost"]
    F -->|"Negligible"| H["Execute agreed scope"]
    G --> H
    H --> I["Record results, evidence, and gaps"]
    I --> J["Update risks and add cases as needed"]
~~~

## 4. Writing a Test Case So Its Result Can Be Interpreted

A solid test case must be **specific enough for someone else to reproduce**, clear on where to observe, and clear on what a PASS result actually confirms.

### 4.1. Detailed Example: TC-04 — Contention for the Final Seat

| Element | Description |
| --- | --- |
| ID and goal | TC-04 — ensure capacity never exceeds 30 when two distinct students concurrently contend for the last seat. |
| Linked rules | R1 and R4; targets over-capacity risk. |
| Environment | Test env supporting enrollment reset; tool to dispatch two near-simultaneous requests and inspect server state. |
| Preconditions | Exactly 29 valid enrollments; A and B not enrolled; class open at 10:00; no other jobs altering the class. |
| Input data | Two valid accounts A, B; each sends a new request with a distinct request ID. |
| Execution steps | (1) Reset class to 29/30; (2) prepare both requests; (3) trigger concurrently via supported test harness; (4) wait for both to finish or hit agreed timeout; (5) compare responses and persisted data. |
| Expected | **Exactly one** request succeeds; the other is rejected as full; final count is **30 valid enrollments**, with no duplicate records for A/B. |
| Observation points | API responses, enrollment codes, list or count of valid records at server data store; optionally UI display. |
| Evidence | Run ID, both request IDs, send/receive timestamps, responses, final class-state snapshot, app build, and environment. |

TC-04 does not require **A to win**: that is not a stated rule. Either winning is valid if other conditions hold. Writing "A succeeds, B fails" creates **false failures** whenever B legitimately arrives first.

When dispatching parallel requests, verify the test creates genuine contention. If A finished completely before B was sent, the run only proves rejection on an already-full class; it **did not adequately test** concurrency.

### 4.2. Contrast Example: TC-06 — A Retry Is Not a New Request

TC-06 must preserve **the exact same request ID** on retry. Changing the request ID turns the action into **a new enrollment request**, evaluated under R2 instead of directly verifying R5.

Core steps:

1. Initialize class at 29/30, student D unenrolled, valid timestamp.
2. Send request with request ID X; let the server commit successfully while simulating a dropped client response.
3. Resend the exact request with request ID X.
4. Verify **one** record for D, class at 30/30, and retry response references **the same confirmation code**.

The tricky part is **confirming the first request committed** and simulating timeout properly. Cutting the network before the first request reaches the server turns the test into an entirely different scenario. Thus, tooling and environment design directly govern test reliability.

### 4.3. Oracles Must Never Come from the Output Under Test

Expecting "after TC-04 it is 30/30" derives from R1 and initial state **29/30**, not from the number currently rendered on screen. Using the app's own counter as the oracle lets the system save 31 records while displaying 30, hiding the bug.

Distinguish:

- **Business oracle:** confirmed rules and acceptance criteria.
- **Setup data:** 29 pre-populated valid records.
- **Actual evidence:** responses and persisted state after the action.
- **Conclusion:** compare actual against oracle, stating conditions and limits.

Without visibility into persisted state, never turn "UI shows 30" into a definitive claim of "zero overbooking."

## 5. Interpreting Results Properly: From Observation to Conclusion

### 5.1. Distinguishing Common Statuses

| Status | When to Use | What Can Be Concluded |
| --- | --- | --- |
| **PASS** | Executed under valid preconditions; all checked criteria match expectations. | Case **passed under tested conditions**. |
| **FAIL** | Reliable discrepancy between actual and oracle after verifying run conditions. | A behavior failed expectations; log bug/investigate. |
| **BLOCKED** | Cannot execute or measure due to environment, data, tooling, or dependency blockers. | No verification result exists for this case. |
| **NOT RUN** | Execution has not started. | No evidence on product correctness from this case. |
| **INCONCLUSIVE** (if workflow uses it) | Executed, but evidence is insufficient or unreliable to call PASS/FAIL. | Must re-measure, clarify oracle, or fix tooling; never mark PASS. |

Some test management tools use different status names. The core rule is **never mask missing evidence with PASS**.

### 5.2. Same Case, Different Observations Yield Different Conclusions

Suppose TC-04 executes at 29/30:

| Observation | Appropriate Interpretation |
| --- | --- |
| A accepted, B rejected; final 30 valid records | **PASS**, provided real concurrency and complete evidence were verified. |
| Both A and B told success; final 31 valid records | Clear **FAIL** against R1; log over-capacity failure. |
| Both A and B told success; final 30 valid records | **FAIL** on response consistency per R4; investigate which request actually persisted. |
| Both A and B rejected; still 29 records | **FAIL** if preconditions and system are healthy, since one seat was open and requests qualified. |
| Screen shows 30, unable to check server record count | **Insufficient evidence** to judge core R1 condition; add observation access. |
| Tool sent A then B sequentially without true contention | Result usable as a sequential check; **do not claim TC-04 verified concurrency**. |
| Data-setup service failed, class actually started at 30/30 | Invalid preconditions; reset data and rerun, or mark **BLOCKED** if unpreparable. |

Result interpretation must state **scope**: which build, environment, data, actions, and observation points. Reports need not be long, just specific enough for a colleague to audit.

### 5.3. What Do One PASS, Many PASSes, and Pass Rates Tell Us?

Suppose TC-04 runs 20 times and passes all 20. That shows 20 runs under the used configuration detected no over-capacity bug. It does not prove every concurrent schedule in production is safe: latency profiles, loads, task orderings, and devices may be unrepresented.

If a suite reports 40/40 PASS, a rigorous statement is:

> On the tested build, **all 40 executed cases met their own expected results** under the recorded data and environment. Scenarios outside the suite remain limitations to assess by risk.

Pass rate is an **execution-tracking metric**, not the probability that "software has no bugs." It can also mislead when a suite contains mostly easy cases or omits checking crucial outcomes.

### 5.4. When FAIL Occurs: Separate Symptoms from Root-Cause Hypotheses

Suppose both students are accepted and class enrollment jumps from 29 to 31:

1. **Failure** is the observable wrong behavior: system persisted 31 records despite a 30-seat rule.
2. **Defect** could be a flaw in capacity checks, transaction locking, update conditions, or implemented business rules.
3. **Error** is the human mistake that may have caused the defect, such as assuming UI-only seat checks sufficed.

Items 2 and 3 are **hypotheses to investigate**; never put an unverified cause into a bug title as fact. Failures can also arise from tampered test data, sync lag, or misconfiguration.

A solid incident report includes: initial state, repro steps, R1 expectation, actual result, build/environment, both request IDs, record-count evidence, and impact level. **Severity** reflects impact; **priority** reflects scheduling urgency. The two relate but are not identical.

After fixing a bug, perform:

- **Retest:** rerun the failing case to confirm the specific behavior now passes.
- **Regression test:** run related cases to check whether the fix broke previously working branches.
- **Add test cases:** if the incident exposed an untested combination, capture it as a repeatable test asset.

## 6. No Single Level or Technique Fits Every Principle

| Question to Answer | Suggested Checkpoint / Test Type | Why This Choice Helps |
| --- | --- | --- |
| Does the time check accept 09:00 and reject 17:00? | **Unit test**, boundary values with fake clock | Fast, repeatable, pinpoints time-comparison bugs cleanly. |
| Do two service requests create 31 records? | **Integration test** or component test with real data store/transactions | Observes concurrent updates and durable state. |
| Does a student resending get the same code? | **API/integration test** with fixed request ID | Separates retries from new requests; easy request/response logging. |
| Can learners finish enrollment on mobile? | **System/acceptance test**, manual trial and assistive tools | Checks full journey and comprehension in real usage context. |
| Did the concurrency fix break normal enrollment? | Automated **regression tests** on key branches | Catches re-introduced bugs after changes. |
| What happens on timeouts, multi-tab use, re-login? | **Exploratory testing** with notes and evidence | Generates new hypotheses missing from current scripted cases. |

**Automated** testing shines for high-data, deterministic-oracle checks (thresholds, record counts, request IDs). **Manual** testing excels when evaluating messaging, interactions, usability, and unexpected anomalies. Both reinforce each other. Automating a test with a wrong oracle merely repeats the wrong conclusion faster.

## 7. Traceability and Gap Assessment After Each Round

Selecting good cases is step one; you must know **why each case exists and what its result supports**. A traceability table ties needs, risks, rules, and evidence together:

| Need / Risk | Rules | Linked Cases | Decisive Evidence |
| --- | --- | --- | --- |
| Class never exceeds capacity | R1, R4 | TC-02, TC-03, TC-04 | Valid persisted records and post-enrollment responses. |
| No duplicate enrollment per student | R2, R5 | TC-05, TC-06 | Records per student, request ID, confirmation code. |
| Reject enrollments outside time window | R3 | TC-07, TC-08, TC-09 | Server timestamp, responses, and persisted state. |
| Learner knows enrollment outcome | R4, R6 | TC-01, TC-10 | Messages, confirmation code, and accessibility. |

After a run, testers assess three **distinct** coverage dimensions:

1. **Requirement/risk coverage:** Which key rules have cases? Which risks lack scenarios?
2. **Execution coverage:** Which cases ran, and with what PASS/FAIL/BLOCKED/NOT RUN status? Were environments valid?
3. **Evidence coverage:** How deep did executed tests observe—UI, API, persisted data, device, or user experience?

For instance, TC-03 PASSing in the UI without permission to inspect persisted data supports evidence for the "Class full" message; it is **not enough** to claim no 31st record exists. Document remaining gaps so managers can decide whether to accept the risk.

### 7.1. When Should Priorities Be Reprioritized?

Priorities need not stay frozen from start to finish. Valid signals to reprioritize include:

- A severe new defect appears in a previously quiet area.
- A release modifies capacity logic, timezone handling, or retry mechanics.
- Telemetry shows frequent timeouts or previously untested devices/assistive tools.
- A test condition stays BLOCKED due to missing env capabilities; fix measurement infra before claiming that area checked.
- Product owners clarify or revise requirements, changing oracles and expected outcomes.

**Updating priorities** puts context dependence, defect clustering, and evolving test suites into practice.

## 8. Common Misinterpretations and How to Fix Them

| Hasty Interpretation | Why Insufficient | Proper Conclusion or Action |
| --- | --- | --- |
| "TC-01 PASSed, so enrollment has no bugs." | Checked only the normal path. | Passed at 10/30; add boundary and concurrency cases per risk. |
| "Ran 100% of cases, so every scenario is tested." | Case count reflects only what was listed. | Separate execution rate from requirement/risk coverage. |
| "20 concurrent runs PASSed, so race conditions are impossible." | Other schedules and loads remain unobserved. | State test setup and residual risks; expand per impact. |
| "Lots of bugs in enrollment creation means skip the confirmation page." | Bug clusters do not erase risks elsewhere. | Deepen hotspots while maintaining user-journey checks. |
| "Old suite is green, so no new tests are needed." | Old tests may miss branches, config shifts, and new usage. | Keep useful regressions; add fresh data and hypotheses. |
| "Screen shows 30, so no 31st student exists." | UI can diverge from persisted data. | Inspect the authoritative data store. |
| "Timed out, so the feature FAILed." | Unclear if product, tool, or environment failed. | Verify conditions, gather evidence; use BLOCKED/inconclusive as needed. |
| "Spec-compliant means learners are guaranteed happy." | Specs may omit real needs. | Add acceptance, accessibility, and validation checks. |

## 9. Practice Exercises and Self-Check Guide

### Exercise 1 — Picking Cases Under Tight Time

You must select **three cases** from TC-01–TC-10. The team just fixed an over-capacity bug on two concurrent requests, and lacks evidence for a full class. State your picks, justify using Principles 2, 4, and 6, and note one unverified risk.

**A sound option:** TC-01, TC-03, TC-04. TC-01 verifies basic enrollment works; TC-03 checks a full class; TC-04 directly targets the newly fixed concurrency bug. Residual risks include TC-06 retry handling and TC-07–09 time windows. If the fix is ultra-high risk, TC-02, TC-03, TC-04 could swap baseline for boundary focus; the key is **stating rationale and uncovered scope clearly**.

### Exercise 2 — Critiquing an Overstated Conclusion

A tester reports: "TC-04 ran 10 times, all PASS. The system is proven never to exceed 30 seats under any conditions." Where is this wrong? Rewrite one accurate sentence.

**Self-Check Hint:** Violates Principles 1 and 2. Better: "Across 10 runs of TC-04 under the recorded config, seat count, and concurrency trigger, no over-capacity event occurred; untested load and timing variants still need risk-based evaluation."

### Exercise 3 — Evidence-Based Verdict

TC-04 is scheduled at 29/30. The tool sends two requests, yet the test env only exposes the UI text "30 seats full" without read access to server state. Would you mark PASS? What else is needed?

**Self-Check Hint:** Insufficient evidence to mark all of TC-04 PASS. Must confirm the two requests genuinely contended, each request's outcome, and **the final valid record count**. Mark inconclusive or BLOCKED due to missing observability, per team workflow.

### Exercise 4 — Does Zero Defects Mean Needs Are Met?

TC-01–TC-09 all PASS. Yet a student on a mobile phone with a screen reader cannot tell whether enrollment succeeded. Name the relevant principle and propose the next case.

**Self-Check Hint:** Principle 7 (and Principle 6). Execute TC-10, inspect status and confirmation code via assistive tech against R6, and consult product/users to confirm the flow actually achieves enrollment goals.

### Exercise 5 — Refreshing a Test Suite

A suite has only TC-01 and TC-02, running green for months. After a change, a student resending after a timeout gets two records created. Outline a brief plan and applicable principles.

**Self-Check Hint:** Gather evidence and check R5; add TC-06 with timeout data and identical request ID; retest after fix and run regression on TC-01, TC-02, TC-05. Principle 5 reminds us to update test scenarios; Principle 4 focuses attention on bug-prone areas; Principle 1 warns against concluding zero bugs from past green runs.

## 10. Checklist When Preparing and Concluding a Test Case

Before picking and running a case, check yourself:

- [ ] I know the **need/risk** and **rule** this case verifies.
- [ ] I defined **inputs**, **preconditions**, **actions**, and **expected results**.
- [ ] I picked the scenario for **boundary values**, partitions, state, defect history, or impact—not just convenience.
- [ ] I have an **oracle independent of the output** of the product under test.
- [ ] I know whether to observe **UI, API, persisted data, or user behavior** to support my conclusion.
- [ ] I have the needed data, environment, build, clock, and access permissions.
- [ ] I distinguish **PASS/FAIL/BLOCKED/inconclusive** strictly by evidence quality.
- [ ] I log **untested gaps** and avoid claiming "zero bugs."
- [ ] I evaluate whether the suite needs updating because risks, source code, data, or user behaviors changed.

## Key Takeaways

**Testing principles do not pick test cases for you; they help you explain why you picked that case and what the result actually proves.** A good case has a clear goal, oracle, data, and observation point. A good conclusion always states scope, evidence, and limits.

When time is limited, prioritize high-consequence failures, boundary conditions, and previously buggy areas while staying grounded in user needs. That is the foundation for designing tests, assessing risk-based coverage, and reporting product quality responsibly.
