# Limitations of a Finite Test Suite

## 1. The Core Problem: Passing All Test Cases Does Not Mean Zero Bugs

Imagine a team executes 250 test cases for account registration, and all 250 pass. This report has value: under **the prepared conditions, with the selected data and verified outputs**, the system behaved as expected. However, the report does not tell us what happens with untested data, unexamined condition combinations, environment changes, or an entirely different interaction sequence.

That is the fundamental limitation of a **finite test suite**: the number of test cases a project can design, execute, and evaluate is always bounded by available time, budget, resources, and knowledge, whereas the behavioral space of software can be vastly larger.

After this lesson, learners will be able to:

- Explain why passing test cases do not prove software has no remaining defects.
- Distinguish limitations from **untested scenarios**, **unknown expected outcomes**, and **execution environment**.
- Use equivalence partitioning, boundary values, decision tables, state transitions, and condition combinations to select high-value test cases.
- Interpret coverage metrics and pass rates conditionally, avoiding conclusions that outrun the evidence.
- Prioritize testing based on impact, likelihood, and uncertainty; state remaining risks clearly when reporting quality.

### Three Concepts to Keep Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Error (mistake)** | Incorrect human action or judgment while building software. | Developer misinterprets “at least 18 years old” as “over 18 years old.” |
| **Defect / bug** | Flaw in requirements, design, code, data, or configuration that can lead to wrong behavior. | Code uses `age > 18` instead of `age >= 18`. |
| **Failure (observed incident)** | System fails to perform expected behavior when operating under a specific condition. | An 18-year-old applicant is rejected during registration. |

A defect can exist for a long time without causing a failure because its triggering condition has not occurred. Conversely, when a test fails, testers must investigate: the problem could reside in the product, data, environment, test expectations, or the test script itself. **A passing test case does not mean no defects exist; a failing test case also does not automatically pinpoint a specific defect.**

Testing supports both **verification** (“Was the product built right per the spec?”) and **validation** (“Does the product genuinely meet user needs?”). A test suite can track the spec tightly and still miss crucial needs if the initial spec was incomplete or wrong.

## 2. Why Can't We Generalize from a Few Runs to All Scenarios?

Suppose:

- **S** is the set of scenarios the system can encounter, including data, states, action sequences, and environments.
- **T** is the set of scenarios actually executed by test cases, where T is a subset of S.
- **Pass** means the observed result in that scenario matches the expected result under the current evaluation criteria.

When every case in T passes, we have evidence for scenarios in **T**. If scenarios remain in **S** that were never checked, we cannot deduce that all scenarios in **S** also pass. Even when testing every input of a small function, the conclusion still hinges on *defining the right result*, *checking the right output*, *valid environment assumptions*, and *the system remaining unchanged afterward*.

The reasoning can be summarized symbolically:

~~~text
Observed:       For all t in T, test_result(t) = PASS.
Not inferred:   For all s in S, software_behaves_correctly(s).

Reason: T may be smaller than S; oracle, data, and environment may be incomplete.
~~~

Here, the **test oracle** is the basis for deciding what result is right: business requirements, security rules, independent formulas, reference data, API contracts, invariants, or an authoritative domain expert. If the oracle is unclear, “pass” may merely mean “matched a wrong expectation.”

### 2.1. Combinations Grow Very Rapidly

Consider a hypothetical account registration system. A coarse breakdown of scenarios includes:

| Test Dimension | Illustrative Groups | Example Groups |
| --- | ---: | --- |
| Registrant age | 3 | Below threshold, at threshold, above threshold |
| Email | 3 | New & valid, already exists, malformed |
| OTP | 3 | Valid, wrong, expired |
| Browser | 4 | Four supported browsers |
| Device | 3 | Desktop, mobile, tablet |
| Network connection | 5 | Normal, slow, offline, mid-flow drop, reconnect |
| Request attempts | 2 | Single, repeated or concurrent |

If testing **every combination** of just these groups, the number of configurations is already:

\[
3 \times 3 \times 3 \times 4 \times 3 \times 5 \times 2 = 3,240.
\]

The number 3,240 only illustrates this grouping, **not** a complete estimate for the entire system. Each group holds many specific values. That excludes multiple login sessions, timestamps, Unicode inputs, high load, configuration changes, or action ordering. Adding one more dimension multiplies combinations; adding consecutive actions creates many distinct **state sequences**.

Not all combinations are feasible or meaningful, because some conditions conflict. Even so, the explosion of input and state space explains why exhaustive testing is generally impractical.

### 2.2. Same Data, Different State Can Yield Different Results

A requirement “register with email A and OTP B” does not adequately describe a test case without prior state. The OTP might be unissued, valid, already used, or expired; the email might have been registered in another session. Hence **event sequences** matter, not just isolated API calls.

~~~mermaid
flowchart LR
    A["Unregistered"] -->|Enter valid data| B["Awaiting OTP verification"]
    B -->|Valid, unexpired OTP| C["Account created"]
    B -->|Wrong OTP| B
    B -->|Expired OTP| D["Request new OTP"]
    D -->|New OTP issued| B
    C -->|Resend old request| E["No duplicate record created"]
~~~

The diagram above depicts part of the desired model. It does not yet show what happens if two registration requests arrive concurrently, system clocks skew, or the server persists data while the response is lost. Those unmodeled spots are precisely where to ask questions about test scope.

### 2.3. Knowing “What Is Right” Is Not Always Obvious

For “minimum age 18,” the oracle is fairly clear. Yet for “the app responds quickly,” “relevant search results,” or “easy-to-use interface,” testers must clarify criteria before concluding.

For example, is displaying results within 2 seconds acceptable? We must define latency percentile, concurrent users, device, network, data volume, and acceptance threshold. A timing test can run accurately while reaching a wrong conclusion if the threshold fails to reflect user needs.

### 2.4. Environment, Nondeterminism, and Continuous Change

A repeated test case can still yield different outcomes due to clocks, caches, processing order, load, network, shared resources, or leftover data from prior runs. That is why we must separate a **flaky test** from a genuine product defect and from an unreliable environment.

Moreover, evidence gathered on version X does not automatically guarantee version X+1. Library edits, configuration changes, data, or infrastructure can open new paths. Regression testing re-evaluates change-related risks, yet a finite regression suite has limits of its own.

## 3. Running Example: Selecting Test Cases for Account Registration

To illustrate test case selection, suppose the team has the following **illustrative specification**:

1. Registrant must have integer age **18 or older**.
2. Email must be validly formatted and not yet exist; duplicate checks are case-insensitive.
3. OTP is single-use, valid only when current time is **less than** issue time plus 300 seconds; at exactly 300 seconds, the OTP is expired.
4. For a valid registration request, the system creates **exactly one** account, even if the user clicks submit twice or the client retries after losing a response.
5. Sensitive data, especially the OTP, must not appear in application logs in the tested environment.

These are practice assumptions, not rules for every product. If a project lacks clear specs on OTP expiration or deduplication, confirm requirements before locking expected results.

### 3.1. Creating a Finite Test Set with Selection Rationale

To keep cases independent and reproducible, prepare data: a fresh email for each success case, an existing email, matching OTPs, controllable clock, and isolated or reset database between runs. Unless stated otherwise, assume stable network, fresh email, and valid unexpired OTP.

| ID | Scenario / Action | Expected Result per Spec | Targeted Technique / Risk |
| --- | --- | --- | --- |
| TC-01 | Age 17, other fields valid | Rejected; no account created | Boundary value just below threshold |
| TC-02 | Age 18 | Accepted; exactly one account created | Boundary value right at threshold |
| TC-03 | Age 19 | Accepted; exactly one account created | Boundary value just above threshold |
| TC-04 | Malformed email | Rejected, input error indicated | Equivalence partitioning: invalid email |
| TC-05 | Email exists in DB, re-entered with different casing | Rejected; no duplicate record created | Equivalence partitioning & matching rule |
| TC-06 | Wrong OTP before expiration | Rejected, no account created | Decision table: OTP condition |
| TC-07 | Correct OTP at 299th second after issue | Accepted if other conditions hold | Inner time boundary value |
| TC-08 | Correct OTP at exact 300th second | Rejected as expired | Outer time boundary value |
| TC-09 | Two registration requests with same email arrive nearly simultaneously | Only one account created | Concurrency, data integrity |
| TC-10 | Server created account, response lost; client retries request | Still only one account; app handles per API contract | Network recovery, deduplication |
| TC-11 | Attempt reusing a previously used OTP | Previously used OTP rejected | State transition & single-use |
| TC-12 | Complete a registration in test env, inspect relevant logs | No plaintext OTP in logs | Security testing & indirect output check |

Steps for TC-09 and TC-10 require tooling to generate concurrent requests or intercept/simulate responses under control. You cannot just click twice by hand and claim to have covered all race conditions.

Notably, even these **12 purposeful cases** do not exhaust all devices, browsers, data types, action sequences, and deployment configs. A good test suite **explains why each case was chosen and states the scope of its evidence**.

### 3.2. Why Are Ages 17, 18, and 19 Better Than Three Random Ages?

Suppose a tester picks only 25, 30, and 40: all three might pass even when code uses the wrong condition `age > 18`. Selecting **17, 18, 19** is far more likely to catch threshold defects because each case probes a distinct boundary position.

This combines:

- **Equivalence partitioning:** dividing data into groups expected to be handled identically, e.g., age under 18 vs. age 18 and over.
- **Boundary value analysis:** testing points just below, right at, and just above boundaries, where comparison, rounding, and casting bugs frequently hide.

Still, if the age field accepts string inputs, cases like empty strings, letters, negative numbers, floats, huge numbers, and Unicode characters also apply. Partitioning works only as well as the model matches how data flows through the system.

### 3.3. A Single Scenario May Require Multiple Test Levels

The same “duplicate account creation” risk can be tested across levels with different objectives:

| Level | Question to Answer | Example |
| --- | --- | --- |
| Unit test | Is the isolated rule right? | Age-check function returns properly at 17/18/19. |
| Integration test | Do collaborating components enforce constraints? | Registration service and DB together enforce email uniqueness. |
| System / end-to-end test | How does the full user flow behave? | Fill form → receive OTP → verify → one account exists. |
| Acceptance test | Does the flow satisfy agreed business needs? | Product owner confirms behavior on retries and expired OTPs. |

By **test type**, we may also need functional, security, performance, usability, compatibility, or reliability checks depending on risk. Each level and type provides a different lens; no single level replaces all others.

## 4. Common “Blind Spots” of a Finite Test Suite

### Blind Spot A — Testing Only What Is Written in Docs

If requirements omit duplicate emails differing by letter case, every test faithfully matching that incomplete spec can still pass. This limits both verification and the test oracle. Mitigation: discuss business rules, test realistic cases, run exploratory testing, and confirm behavior with accountable stakeholders.

### Blind Spot B — Individual Conditions Work, Combinations Fail

The system may handle an expired OTP on stable Wi-Fi and recover from a network drop when an OTP is valid, yet fail when **the OTP expires right as the network reconnects**. This is an interaction defect across condition dimensions.

**Pairwise testing** picks a set of configurations such that every pair of dimension values appears at least once, shrinking combinations compared to exhaustive testing. However, pairwise **does not guarantee** catching bugs triggered only when three or more conditions coincide. For high-consequence combinations, add dedicated cases beyond pairwise.

### Blind Spot C — Missing State, Ordering, and Concurrency

An API may work when called once yet fail when retried, called in parallel, or when requests arrive out of expected order. State transitions, retries, timeouts, synchronization, and resource limits create risks that single “input → output” tests easily miss.

### Blind Spot D — Flawed Test Oracle or Insufficient Observation

A test case might verify only the banner “Registration successful,” while the database actually inserted two rows. The UI passes yet the “exactly one account” requirement is broken. Proper checking often requires inspecting messages, persisted state, emitted events, and side effects.

### Blind Spot E — Unrepresentative Execution Conditions

Overly clean test data, overly stable networks, permission configs differing from production, or mocks masking integration flaws can yield overly optimistic results. Production environments also drift over time. Pre-release testing must pair with monitoring, safe logging, alerts, and post-release incident processes.

## 5. What Does Coverage Actually Measure?

Coverage helps spotlight unexamined areas, yet **high coverage is not the probability that software is bug-free**. Every metric has its own denominator and definition; compare figures only when knowing precisely what they measure.

| Metric | What It Tells You | What It Does Not Prove |
| --- | --- | --- |
| **Requirement coverage** | How many requirements link to test cases (or were executed, per definition). | Requirements are complete, oracle is right, all variants were tested. |
| **Statement/line coverage** | Which statements/lines of code executed. | All logic conditions and outputs are accurate. |
| **Branch coverage** | Which conditional branches were traversed. | All condition combinations, states, or data are right. |
| **Boundary/partition coverage** | Which data partitions and thresholds were checked. | All values within a group are truly equivalent. |
| **State-transition coverage** | Which modeled states/transitions were traversed. | No unmodeled states or paths exist. |
| **Pass rate** | Share of executed cases passing under the current oracle. | Completeness of the test suite or absence of defects. |

For instance, if 8 requirements are defined and all 8 have at least one test case, **requirement coverage defined as “has linked test” = 8/8 = 100%**. If only 6 ran successfully, you cannot call that 100% coverage under “executed and passed.” Even when all 8 pass, one requirement may hide multiple untested branches, boundaries, and states.

Likewise, the snippet below achieves 100% line coverage with a single call while still containing a boundary bug:

~~~python
def du_tuoi_dang_ky(tuoi):
    return tuoi > 18  # Bug if spec allows age 18 exactly.

# Calling only du_tuoi_dang_ky(20) executes the return line,
# yet misses the bug at age = 18.
~~~

Therefore, when reporting coverage, add **scope, measurement criteria, version, data, environment, and untested risks**. A standalone percentage easily misleads.

## 6. How to Make the Best Use of a Limited Number of Test Cases?

The goal is not creating as many test cases as possible, but picking cases **likely to uncover critical issues**, with clear expected outcomes, executability, and reliability enough to ground decisions.

### Step 1 — Express Requirements as Observable Conditions

For each requirement, specify preconditions, input data, actions, post-execution state, and where to inspect results. If an oracle is missing, log the question to confirm. For example, “Does the OTP expire at 300 seconds or after 300 seconds?” must be settled before writing boundary tests.

### Step 2 — Partition Data and Test Boundaries

Pick valid/invalid partitions; empty inputs, wrong types, tiny/huge values; behavior transition points. Pay close attention to rounding rules, timestamps, measurement units, string normalization, and length limits.

### Step 3 — Model Decisions and States

Use **decision tables** for multi-condition rules; use **state diagrams** for flows involving time, order, and history. Example:

| Email Valid & New? | Old Enough? | OTP Unexpired & Correct? | Decision |
| --- | --- | --- | --- |
| No | Any | Any | Reject |
| Yes | No | Any | Reject |
| Yes | Yes | No | Reject |
| Yes | Yes | Yes | Allow proceeding to account creation |

“Allow proceeding” does not guarantee account creation succeeds: persistence, duplicate requests, and other constraints still need checking. Decision tables make conditions transparent, though precedence rules, impossible combinations, and behavior when multiple conditions fail simultaneously still require checking.

### Step 4 — Assess Risk Before Choosing Depth

A qualitative scale **likelihood × impact** can establish **relative priority**, without treating the product as an exact probability. Also weigh usage frequency, difficulty of catching issues in production, and confidence in existing tests.

| Example Risk | Impact If Triggered | Priority Direction |
| --- | --- | --- |
| One email creates multiple accounts on concurrent requests | High: corrupted data, complicates transactions and support | Concurrency integration tests, DB constraints, timeout retries |
| Expired OTP still accepted | High: weakens account verification | Time boundaries, used state, clock, and resend flow |
| Wrong error message for invalid age | Lower: UX and user support | Functional cases, copy and accessibility checks |
| Slight UI misalignment on rare device | Depends on severity and usage frequency | Compatibility testing based on user stats and product requirements |

There is no fixed priority list for every system. An app serving children, a regulated service, or a safety-critical system may raise priorities for corresponding risks.

### Step 5 — Split Tests Between Manual and Automated

**Automation** fits frequently repeated checks with clear inputs, clear oracles, and stable results: unit tests, API contracts, integration tests, regression checks, and certain performance scenarios. **Manual/exploratory testing** fits evaluating UX, exploring unforeseen paths, or questioning whether requirements make sense. Both complement each other.

Several techniques extend effectiveness:

- **Property-based testing:** generates many inputs and asserts invariants, e.g., “never have two accounts for the same normalized email.” Results still depend on generator quality and stated properties.
- **Fuzz testing:** feeds abnormal/unpredictable data to find crashes, hangs, parser bugs, or security issues; requires time bounds and triage.
- **Mutation testing:** intentionally injects small code changes to check if tests catch them; measures test sensitivity without proving all scenarios are covered.
- **Combinatorial testing:** uses pairwise or risk-based selection to cut configurations; adds three-way+ combinations when business/technical rationale warrants it.
- **Metamorphic testing:** when exact single-input outputs are hard to know, checks relationships across runs (e.g., email case normalization must trigger the same duplicate rule). That relationship must still match the specification.

### Step 6 — Prepare Data, Environment, and Reproducibility

A test case is more than “input/expected.” Record:

1. **Preconditions:** software version, configuration, account/DB state, permissions.
2. **Data:** concrete values, creation and cleanup steps; avoid real sensitive data when unneeded.
3. **Execution method:** steps or requests, order, retry counts; use mock clocks for expiration tests and latency injection for network flows.
4. **Oracle and observation points:** response, UI, DB, events, logs, or system metrics; pass/fail criteria.
5. **Reproducibility:** state reset, evidence capture, controlling randomness, and addressing flaky tests.

Prevent one test case from leaving data that makes the next case pass/fail depending on execution order. For concurrency and timing issues, multiple runs under varied controlled conditions may be needed; repeating runs adds evidence yet still cannot cover every execution schedule.

## 7. Recording Results and Deciding When Enough Is “Enough”

### Bug Reports Must State What Was Observed

When TC-09 creates two accounts despite the spec requiring one, a defect report should state:

~~~text
Title: Concurrent registration requests create two accounts for the same email
Version / environment: Tested build, DB config, and related APIs
Preconditions: Email does not exist; two valid requests use the same email
Steps to reproduce: Send two requests nearly simultaneously, record timestamps and results
Expected: Only one account created
Actual: Two records with the same email exist after both requests complete
Evidence: Redacted request IDs, responses, and DB query output
Impact: Violates data uniqueness; race condition investigation required
~~~

Do not assert immediately “caused by missing unique constraint” before investigating: that is a **root-cause hypothesis**, while two existing records are the **observed failure**. Severity, priority, and fix decisions must rest on actual impact.

### There Is No Universal “Minimum Test Count” for Every Project

Decisions to stop testing or release must rely on **residual risk and agreed acceptance criteria**, such as:

- Critical business flows and requirements have evidence at appropriate levels.
- Severe defects are fixed or explicitly accepted by an accountable owner with clear mitigations.
- High-risk boundaries, states, and combinations have been considered, including any unable to run.
- Environment, version, and test data are representative enough for results to be meaningful.
- Coverage limits, unrun tests, skipped tests, flaky tests, and residual risks are documented.
- Monitoring, alerting, rollback, or remediation plans exist if a failure occurs post-release.

A good report statement is: “Executed 120/125 cases on build X; 118 pass, 2 fail, 5 not run; OTP expiration and retry cases verified; unverified risk remains for disconnects under high load.” This informs decision-makers far better than “98% testing done.” **Metrics require explicit denominators and definitions:** in that example, pass rate over executed cases is 118/120, not 118/125.

## 8. Misleading Conclusions to Avoid

| Misleading Statement | More Accurate Understanding |
| --- | --- |
| “100% of test cases passed, so no bugs remain.” | Every executed case passed under the used oracle and environment; defects may sit outside that scope. |
| “100% line coverage means testing is complete.” | Lines executed, yet boundaries, branches, states, side effects, and oracles may remain unverified. |
| “Running 1,000 tests is better than 100 tests.” | Value depends on risk-detection power, overlap, independence, and oracle quality. |
| “Pairwise suffices to catch all interaction bugs.” | Pairwise covers pairs in the chosen model; bugs requiring three or more dimensions can still slip through. |
| “No bug reports means the system is right.” | Trigger conditions may not have occurred, observation points may be wrong, or issues weren't caught and logged. |
| “Whenever a test fails, product code is wrong.” | Separate product bugs from flawed data, environment, test scripts, and wrong expected results. |
| “A stable regression suite guarantees a safe release.” | Regression lowers risk in checked areas, yet changes can expose untested behaviors. |

## 9. Self-Practice

**Exercise 1.** A feature accepts product quantities from 1 to 50 (inclusive). The team currently tests 10, 20, 30, 40; all pass. Propose at least six additional values to test and explain what each group checks.

**Exercise 2.** A checkout flow has three payment methods, two user types, two network states, and three promo code states. How many combinations exist if testing all groups? If 12 pairwise cases exist, can we claim every three-way interaction bug will be caught?

**Exercise 3.** A report states “100% requirement coverage, 100% pass rate,” yet only checked HTTP 200 responses when calling the registration API. Name three unproven aspects and one way to improve the test oracle.

**Suggested answers**

1. Pick 0, 1, 2, 49, 50, 51 to check just below, right at, and just above both bounds. Add negative numbers, empty values, or invalid types if the input contract accepts and processes those kinds of inputs.
2. Illustrative combinations: 3 × 2 × 2 × 3 = **36**. No. Pairwise only guarantees value pairs within the model appear; a bug requiring three simultaneous conditions may remain untriggered.
3. It does not prove DB records are created exactly once, authorization/permissions are right, or retry/timeout handling works; nor does it guarantee a complete specification. Improve the oracle by checking responses against DB state, emitted events, and business rules rather than just the HTTP code.

## 10. Key Takeaway

Testing is **purposeful evidence gathering** about quality and risk, not a promise that all behavior is bug-free. A finite test suite stays highly valuable when it probes the right boundaries, states, interactions, and highest-impact consequences; uses trustworthy oracles; runs in controlled environments; and reports with clear scope.

When designing or reviewing a test suite, always ask: **“Which conditions have been verified, which assumptions are we relying on, and which major risks still lack evidence?”** That question shifts focus from test case volume to the quality of test-based decisions.
