# Documenting Rationale for Excluding Infeasible Test Cases

During test design, certain test cases cannot be executed under current conditions or cannot be performed safely, legally, and meaningfully. For example, a rare hardware fault cannot be triggered on a shared environment; destructive transactions must not be sent to production; an external provider offers no sandbox for a specific state; or the preconditions of a business branch cannot be reproduced in the test environment.

Excluding a test case can be a sensible decision, yet merely writing "cannot test" or deleting the case from the list causes the team to lose visibility into what remains unverified and which risks persist. An excluded case does not automatically mean the requirement is non-applicable, tested by other means, or free of risk.

Therefore, every exclusion decision requires concrete rationale, evidence, impact scope, considered alternatives, residual risk, an accountable owner, and re-entry review criteria. This lesson guides recording and tracking infeasible cases so coverage reports remain honest and authorized decision-makers can make informed risk acceptance choices.

After this lesson, learners will be able to:

- Distinguish infeasible cases from non-applicable, blocked, deferred, and untested cases.
- Assess feasibility based on environment, data, permissions, hardware, cost, safety, and technical limits.
- Record concrete exclusion rationale with evidence and bounded scope.
- Evaluate the impact of exclusions on requirements, coverage, and product risk.
- Consider alternatives such as simulation, test doubles, contract tests, or testing in other environments.
- Distinguish directly verified coverage from coverage supported by substitute evidence.
- Document approvals, risk acceptance, and monitoring responsibilities.
- Define conditions and timing for bringing excluded cases back into the test plan.
- Maintain traceability from requirements to tests, exclusion decisions, and evidence.

## 1. Why document exclusion rationale?

Test lists typically start from requirements, business rules, risks, and design techniques. In practice, not every case can be executed directly. Removing a case without leaving a trace can lead report readers to mistakenly assume:

- The case was outside requirement scope.
- The case was tested and passed.
- Another test fully covered equivalent behavior.
- The risk was resolved or negligible.

Those conclusions may be wrong. Documenting exclusions answers four questions:

1. **What is not being tested?** Pinpoint the exact test condition, input, state, or environment excluded.
2. **Why can it not or should it not be tested?** Provide root cause and evidence.
3. **What risk remains?** Describe consequences if the unverified behavior contains a defect.
4. **Who decides and when is it revisited?** Record approver, owner, and re-evaluation trigger.

### 1.1. Exclusion is a decision affecting coverage

When dropping a case, related coverage may decrease or remain partial via substitute methods. Never automatically keep a "covered" status simply because the test case was removed from the execution plan.

For instance, a test needs to verify sudden disconnection of a peripheral device. Without physical hardware, the team may use a simulator to verify application error handling. The simulator can cover error-handling logic, yet it does not prove electrical, firmware, or timing behavior of physical hardware. Reports must state what was verified and what remains open.

### 1.2. Exclusion is not a way to polish reports

Do not exclude tests merely because they are difficult, slow, frequently failing, or likely to uncover defects. Reasons like "inconvenient", "no time", or "flaky test" require investigation and proper planning. If unable to run in the current release, mark it deferred or not run and expose the residual risk.

## 2. Distinguishing commonly confused statuses

Before documenting rationale, choose the right status. The statuses below carry distinct meanings and can map to an organization's workflow.

| Status | Meaning | Counts as tested? | Example |
|---|---|---|---|
| Excluded | Explicit decision not to execute this test condition within the defined scope | No | Cannot induce physical power loss safely in current environment |
| Not applicable | Condition does not belong to the product, configuration, or requirement scope | Needs no run if justified | Device has no battery, so low-battery warning test does not apply |
| Blocked | Test intended to run but temporarily missing conditions or dependencies | No | Provider sandbox is under maintenance |
| Deferred | Test remains necessary but moved to another time or release | Not yet | Heavy load test scheduled after environment provisioning |
| Not run | No execution outcome yet; reason may be unclassified | No | Test not yet included in an execution run |
| Failed | Test executed and actual result failed expected result | Ran, failed | API returned wrong status |
| Passed | Test executed and evidence met expected result | Yes | Boundary value accepted accurately |
| Partially covered | Another method verifies part of the behavior without fully replacing the original test | Only verified portion counts | Simulator tests application logic but not hardware |

Do not use `Not applicable` to mask a blocked test. Do not use `Excluded` instead of `Deferred` if the team still plans to run the test in a later release. Do not use `Passed` for an unrun test merely because documentation or reviews offer partial support.

### 2.1. Decision tree for choosing status

```mermaid
flowchart TD
    A[Evaluate test condition] --> B{Does requirement apply?}
    B -->|No| C[Not applicable + rationale]
    B -->|Yes| D{Executed?}
    D -->|Yes| E{Expected result met?}
    E -->|Yes| F[Passed]
    E -->|No| G[Failed]
    D -->|No| H{Runnable once blocker cleared?}
    H -->|Yes, will run later| I[Blocked or Deferred]
    H -->|Not within defined scope| J[Evaluate Excluded]
    H -->|Unclear| K[Not run + clarify reason]
```

This diagram is a classification guide. Organizations may use different status names, provided meanings stay intact and coverage reports are not distorted.

## 3. When is a test case genuinely infeasible?

Infeasible means the test condition cannot be executed directly within the defined scope, environment, and constraints, or executing it poses unacceptable risk. This conclusion requires evidence, not guesswork.

### 3.1. Missing required hardware or environment

Examples:

- Target hardware device or firmware version unavailable.
- No environment accurately simulating a physical fault.
- Required load or data scale unachievable in current environment.
- System depends on a geographic region or carrier unavailable in the lab.

Record exact missing hardware/version/environment, why borrowing or simulating is impossible, and the affected test scope.

### 3.2. Safety or data protection constraints

Examples:

- Must not intentionally corrupt real customer data.
- Must not cut power or network to production systems serving live users.
- Must not execute real financial transactions to check error branches.
- Must not send real personal data to unauthorized environments.

These can be valid reasons to exclude direct execution. However, look for safe environments, synthetic data, simulators, or substitute testing before concluding a requirement is unverifiable.

### 3.3. Legal, contractual, or permission constraints

Examples:

- Lacking permission to perform operations on third-party managed systems.
- Vendor contract forbids generating certain test transactions.
- Data or actions restricted by security policies.

Record rationale at a shareable level, decision owner, and scope boundary. Avoid placing contractual secrets or sensitive data inside test records unnecessarily.

### 3.4. Inability to create preconditions in current environment

A business branch may demand a rare state or historical data that cannot be recreated. For example, an account requires multi-year transaction history or a bug triggers only after a specific legacy migration state.

Before excluding, examine:

- Is direct fixture creation valid?
- Can anonymized data or snapshots be used?
- Can state-creating events be simulated?
- Can the invariant be verified at a lower layer?
- Can an isolated environment be built from synthetic data?

If preconditions cannot be reliably constructed, document which step cannot be reproduced and attempted evidence.

### 3.5. Cost or time exceeding agreed scope

A test may require weeks of steady-state runs, expensive equipment, or dedicated resources. This is usually a prioritization/scope decision rather than absolute impossibility.

Record:

- Time and cost estimates.
- Why the test cannot execute in the current window.
- Risk level of unverified behavior.
- Temporary risk mitigation options.
- Review timing or trigger.

Never convert a "not enough time" test into `Not applicable` or declare the requirement covered.

### 3.6. Lack of observability to verify results

An action may occur in an external system lacking APIs, logs, metrics, or independent evidence to verify outcomes. Tests then cannot confirm expected results reliably.

Before excluding, evaluate adding:

- Correlation IDs or audit events.
- Read-only status endpoints.
- Test hooks or diagnostic signals in test environments.
- Evidence from the external provider.
- Indirect checks via final business outcomes.

If still unobservable, document exactly what cannot be verified; never assume behavior works just because no error appeared.

## 4. Exclude the test, not the requirement

A requirement can be checked via multiple test conditions. Inability to run one specific case does not automatically remove the requirement from scope.

Example requirement:

> The system must not lose committed data when a process stops abruptly.

Test conditions can include:

- Stopping the process immediately after commit.
- Stopping the process before commit.
- Losing database connection during commit.
- Restarting after the outbox has been written.
- Reading back data after recovery.

If production processes or physical hardware cannot be halted, equivalent cases can still run in isolated environments. Exclude only the specific condition with rationale; keep tracing the requirement and substitute tests.

### 4.1. Recording precise exclusion scope

Do not write vaguely:

> Recovery not tested.

Instead write:

> Excluded physical power-cut tests on live production nodes for this release. Process crashes in isolated environments and recovery from database commits were tested separately. Hardware-level power-loss behavior remains unverified.

Precise scope prevents overgeneralizing results from substitute tests.

### 4.2. Do not exclude an entire test group when one variant is infeasible

If an obsolete, unsupported browser cannot be tested, still test browsers remaining in the support matrix. If an extreme load size cannot be tested, still test lower load tiers and document the unverified range.

## 5. Questions before deciding to exclude

Before approving an exclusion, evaluate in order:

1. Does the test condition truly fall within product and requirement scope?
2. Is the expected result clear enough to evaluate?
3. Can preconditions be built with fixtures, synthetic data, or snapshots?
4. Is there an appropriate environment, simulator, or test double?
5. Can the same invariant be checked at a different layer?
6. Can the test be split into smaller parts to verify feasible portions?
7. Can it run manually or in a dedicated testing window?
8. Does direct execution carry safety, legal, or operational risk?
9. If omitted, is residual risk acceptable and who holds authority to accept it?
10. Which conditions will make the test feasible in the future?

Conclude exclusion only after assessing reasonable options. Lacking a current environment does not prove the test is impossible in every environment.

## 6. Evidence required for exclusion rationale

Credible rationale requires reviewable evidence.

### 6.1. Types of evidence

- Environment/device matrices showing required configurations are absent.
- Vendor documentation confirming no sandbox or unsupported states.
- Relevant safety, access, or contractual regulations.
- Trial logs demonstrating preconditions failed under attempted setups.
- Technical assessments on simulation or observability limits.
- Resource, time, and deployment window estimates.
- Risk and impact analysis if left untested.

### 6.2. Evidence must match scope

A photo of a lab lacking a device proves that lab lacks it, not that the entire organization lacks it. Record environment, assessment date, verifier, and evidence limitations.

### 6.3. Insufficient evidence

The following notes are insufficient to approve an exclusion:

- "No time."
- "Hard to test."
- "Never happened before."
- "Not important."
- "QA cannot do it."
- "Test always fails."

These may be signals for further investigation, yet they fail to describe infeasibility conditions, scope, or risk.

## 7. Evaluating substitute alternatives

When direct testing cannot run, evaluate whether another method verifies the same aspect of the requirement.

| Alternative | Useful when | Limitation to record |
|---|---|---|
| Simulator/emulator | Physical device or environment unavailable | Does not fully prove timing, firmware, or physical traits |
| Stub/mock/fake | Checking app reaction when dependency returns errors or specific data | Does not prove real dependency behaves properly |
| Contract test | Verifying communication between provider and consumer | Does not replace full integration/end-to-end behavior |
| Integration test in another environment | Current lab lacks configuration available in a dedicated setup | Record config differences and representativeness |
| Static analysis/code review | Behavior hard to trigger yet structural properties are inspectable | Does not prove runtime behavior in all scenarios |
| Fault injection | Controlled network, process, or dependency fault generation needed | Injection scope may differ from real physical faults |
| Controlled manual test | Specialized actions or observational evaluation needed | Limited repeatability and scale |
| Production monitoring/canary | Full real load or data impossible in lab | Does not replace pre-release testing; needs guardrails and rollback plan |
| Formal/model-based analysis | Proving complex invariants or state properties | Depends on model accuracy and modeled scope |

### 7.1. Substitutes must verify the right property

For instance, a mock payment provider can verify the app handles `PaymentTimeout` without wrongly confirming an order. It does not prove the real provider will not double-charge when a response drops. Those are two different properties requiring different evidence.

### 7.2. Recording coverage level of alternatives

Classify as:

- **Equivalent for stated condition:** substitute evaluated as sufficiently equivalent for the stated property and scope.
- **Partial coverage:** verifies part of the behavior.
- **Supporting evidence only:** aids evaluation without replacing execution testing.
- **No substitute:** no suitable alternative exists.

Never write "fully covered" broadly when a substitute checks only one layer or subset of behavior.

## 8. Assessing residual risk

When a test is excluded, the risk of unverified behavior persists. Describe risk by impact and likelihood in the product context.

### 8.1. Assessment factors

- **Impact:** consequence if the behavior contains a defect.
- **Likelihood/exposure:** probability or frequency of the situation occurring.
- **Detectability:** ability to spot issues via monitoring or other checks.
- **Scope:** count of users, data, systems, or areas affected.
- **Reversibility:** whether recovery after failure is possible.
- **Compensating controls:** other measures reducing the risk.

Use the organization's risk matrix. Do not invent formal numeric scores without shared convention; if using qualitative scales, define each level.

### 8.2. Risk assessment examples

| Excluded case | Potential impact | Mitigation | Residual risk |
|---|---|---|---|
| No physical power-loss test on device | Data loss on power failure | Process crash tests, lab durability and recovery tests | Hardware and power-loss timing unverified |
| No real provider timeout test | Duplicate transactions or ambiguous payment state | Mock timeouts, contract tests, and idempotency tests | Real provider behavior unproven |
| No peak load test in release | Overload during traffic spikes | Near-target load tests, monitoring, and rate limiting | Highest load range unverified |

### 8.3. Risk is not eliminated by changing status

Marking `Excluded` does not reduce technical risk. Only practical mitigations, additional evidence, or scope changes alter the risk assessment.

## 9. Exclusion decisions and approvals

Test writers may propose exclusions, yet do not always hold authority to accept residual risk. Approval authority should belong to individuals accountable for product, quality, safety, or compliance per organizational process.

### 9.1. Typical roles involved

- **Test designer/QA:** documents test condition, infeasibility evidence, and alternatives.
- **Technical owner:** confirms technical limits, architecture, and environment feasibility.
- **Product/business owner:** confirms impact on requirements and user experience.
- **Risk owner:** accepts or rejects residual risk.
- **Security/safety/compliance owner:** reviews if legal, data, or safety constraints apply.
- **Release owner:** weighs risk in the release decision.

One person may hold multiple roles depending on organization size, but clearly distinguish who proposes, who confirms, and who accepts risk.

### 9.2. Approval contents

- Scope of excluded test condition.
- Rationale and evidence.
- Missing coverage.
- Risk and impact.
- Mitigation or compensating controls.
- Applicable release/version.
- Decision date and review deadline.
- Approver and accountable owner.

### 9.3. Do not use approval to legitimize lacking evidence

A signature does not turn vague excuses into technical justification. Records need enough information for approvers to understand what remains unverified and its potential consequences.

## 10. Conditions for bringing excluded tests back into the plan

Exclusions should carry re-evaluation conditions. Otherwise, temporary decisions linger indefinitely and become unowned gaps.

### 10.1. Re-evaluation triggers

- Target hardware or environment becomes available.
- Vendor opens a sandbox or supplies a new contract.
- New test hooks, observability, or fixture data become available.
- Architecture or requirements change.
- Product risk increases after an incident or exposure shift.
- Major release or changes to related components approach.
- Substitute measures lose reliability.
- Scheduled review date in the decision arrives.

### 10.2. Re-entry criteria

When triggers are met:

1. Re-confirm test condition and expected result remain valid.
2. Re-check environment, data, and permissions.
3. Re-evaluate substitute methods.
4. Transition status from Excluded/Deferred to Planned or Ready per workflow.
5. Execute test and save results.
6. Update coverage and residual risk.

Do not delete historical exclusion decisions; preserve them to trace why the test was previously omitted.

## 11. Impact on coverage reports

Coverage must reflect verified requirements rather than merely test counts with terminal statuses.

### 11.1. Never count excluded tests as passed

Suppose 20 test conditions are designed:

- 14 passed.
- 2 failed.
- 1 blocked.
- 1 deferred.
- 1 excluded.
- 1 not run.

Do not report 15/20 passed by folding excluded into passed. Keep groups separate and explain the denominator of any percentage.

### 11.2. Distinguishing test count and requirement coverage

One requirement may have multiple test conditions. If one test is excluded while other tests verify the requirement, the requirement may remain covered for certain attributes. Still, the excluded test condition must stay recorded without hiding granular coverage.

Example:

| Requirement | Test condition | Result | Coverage interpretation |
|---|---|---|---|
| REQ-REC-01 | Process crash before commit | Passed | Verified rollback/recovery under this condition |
| REQ-REC-01 | Process crash right after commit | Passed via integration test | Verified durability in test environment |
| REQ-REC-01 | Physical power loss during write | Excluded | Device-level power-loss behavior unverified |

Do not claim the requirement is fully covered while an important condition remains untested.

### 11.3. Transparent reporting formulas

If reporting pass rate on executed tests, define:

\[
\text{Pass Rate} = \frac{\text{Passed}}{\text{Passed} + \text{Failed}} \times 100\%
\]

This is not full requirement coverage. Report blocked, deferred, excluded, not run counts, and unverified requirement scope separately. If an organization uses another formula, state denominators and status handling clearly.

### 11.4. Do not use test count as the sole coverage proxy

Excluding one rare yet high-risk test can matter more than excluding many low-impact tests. Reports must show risk coverage, requirement coverage, and execution status across distinct dimensions.

## 12. Detailed example: excluding physical power-loss test

Suppose a requirement demands no loss of committed data upon sudden device power failure.

### 12.1. Initial test condition

- Target device is writing data.
- Cut physical power immediately after database reports commit.
- Reboot device.
- Read back data and verify durability.

### 12.2. Reason infeasible in current release

- Current lab lacks safe power-switching gear for the target model.
- Devices are occupied by other trials and cannot halt within the release window.
- Manual power cutting risks damaging devices or data outside test scope.

Do not write "device unavailable" if the lab actually has the device yet lacks safe switching control. Describe the exact constraint.

### 12.3. Substitute alternatives

- Inject process crashes right after commit in an isolated environment.
- Test database durability and recovery after process restart.
- Run fault injection simulating write errors at the application layer.
- Review storage configuration and power-protection documentation if available.

### 12.4. Coverage and residual risk

Substitute tests verify several process/database recovery paths. They do not prove device behavior during physical power loss, particularly controller timing, hardware caching, and firmware.

### 12.5. Decision

- Status: `Excluded` specifically for physical power-loss test condition in the current release.
- Requirement: remains in scope.
- Risk owner: designated technical or safety owner.
- Mitigation: process crash tests and storage design review.
- Re-entry trigger: lab acquires safe power-switching gear and a testing window opens.
- Review date: specific date recorded in project records.

## 13. Example: unable to test real provider yet substitutes exist

Suppose a payment provider lacks a sandbox for "payment captured but response lost".

### 13.1. Testable portions

- Mock provider returns timeout after recording a simulated transaction reference.
- Application looks up status by idempotency key before retrying.
- No duplicate internal payment is created.
- Contract tests verify request/response structures and error mapping.

### 13.2. Unproven portions

- Real provider handles idempotency keys as documented under live network conditions.
- Transaction status propagation latency on the provider side.
- How the provider handles concurrent retries or gateway-dropped responses.

### 13.3. Recording

Do not write "payment timeout fully tested" just because a mock returned timeout. Record that mocks test application logic, contract tests verify published schemas, and real provider behavior remains an unverified risk.

## 14. Exclusion decision record template

```markdown
## Exclusion ID: EXC-REC-01

- Requirement ID:
- Test case / test condition ID:
- Product/component/version:
- Release or scope:
- Proposed status: Excluded / Not applicable / Deferred / Blocked

### Scope of exclusion
- Exact condition not tested:
- Preconditions and environment:
- What remains in scope:
- What is explicitly not covered:

### Rationale and evidence
- Concrete reason:
- Attempts made to enable the test:
- Evidence/reference:
- Date and environment assessed:
- Technical owner:

### Alternatives and coverage
- Alternative methods considered:
- Alternative executed:
- Property verified by alternative:
- Limitations / partial coverage:
- No-substitute gap:

### Residual risk
- Failure scenario:
- Impact and exposure:
- Detectability:
- Compensating controls:
- Residual risk rating and rationale:

### Decision and review
- Proposed by:
- Technical confirmation:
- Risk acceptance owner:
- Approval/reference:
- Decision date:
- Re-entry trigger:
- Review date:
- Action owner:
```

## 15. Requirement, test, and exclusion traceability matrix

A matrix lets reviewers see which requirements are directly verified, alternatively verified, or unverified.

| Requirement | Test condition | Test ID | Status | Method/evidence | Gap or risk |
|---|---|---|---|---|---|
| REQ-REC-01 | Process crash before commit | REC-01 | Passed | Fault injection + DB readback | None |
| REQ-REC-01 | Process crash after commit | REC-02 | Passed | Restart + readback | None within tested scope |
| REQ-REC-01 | Physical power loss | REC-03 | Excluded | EXC-REC-01; lab lacks safe switch controller | Hardware unverified |
| REQ-PAY-07 | Provider timeout after processing | PAY-07A | Partially covered | Mock + idempotency test | Real provider unverified |
| REQ-PAY-07 | Contract response/error mapping | PAY-07B | Passed | Contract test | None within contract scope |

### 15.1. Bidirectional traceability

- From requirement to test condition, test ID, and status.
- From exclusion back to affected requirement and risk.
- From substitute method to exact verified property.
- From approval decision to owner and review deadline.

Never leave an exclusion record floating without links to a requirement or test condition. If a test condition has no related requirement, clarify why it exists before excluding it.

## 16. Change management and decision history

Exclusion rationale can shift across releases, environments, hardware, or vendors. Records need history rather than overwriting prior decisions.

Record:

- Product version and release scope.
- Assessment date and approval date.
- Evidence at decision time.
- Status before/after change.
- Changer and rationale.
- Re-review outcomes.

When the test runs successfully in a later release, update its status and link the new result. Keep exclusion history to preserve why the gap existed and when it closed.

### 16.1. When requirements change

If a requirement is removed, changed, or narrowed in scope, do not automatically delete exclusion records. Confirm whether the new requirement actually makes the test condition non-applicable. If non-applicable, record `Not applicable` rationale or equivalent status while preserving history.

### 16.2. When alternatives change

If a new simulator proves more equivalent, update coverage for the verified portion. If a simulator loses support or has defects, old risks may resurface. Document impact and re-review the decision.

## 17. Common mistakes

**Writing "infeasible" without evidence.** That is merely an assertion. Record environment, constraints, attempted workarounds, and evidence.

**Marking Not applicable because the environment is missing.** Missing environments are blockers or exclusions, not proof a requirement does not apply.

**Deleting tests from the list.** Destroys coverage and risk traceability. Keep test conditions with their statuses and exclusion IDs.

**Treating mocks as full equivalents of real providers.** Mocks test application logic, not provider behavior. Record limitations clearly.

**Excluding an entire requirement because one test cannot run.** Inspect other test conditions and verifiable scope.

**Using cost or time as an excuse to skip approval.** These are prioritization and risk decisions requiring authorized owner sign-off.

**Merging excluded into passed or complete coverage.** Reports must keep statuses separate and denominators transparent.

**Omitting residual risk.** Readers cannot tell what happens if unverified behavior fails.

**Omitting review dates or re-evaluation triggers.** Temporary exclusions become permanent unowned gaps.

**Approvals without owners.** Unclear who accepted the risk or who must monitor it.

**Substituting document reviews for direct tests yet reporting as tested.** Document reviews are supporting evidence, not test case execution results.

## 18. Checklist for reviewing exclusion decisions

- Are related test conditions and requirements precisely identified?
- Are excluded, not applicable, blocked, deferred, and not run distinguished?
- Is the rationale concrete, verifiable, and tied to environment/scope?
- Are evidence and assessment date included?
- Were fixtures, synthetic data, simulators, test doubles, other environments, and lower-level tests considered?
- Is exclusion scope as narrow as possible?
- Are requirements still traced and other test conditions retained?
- Which property does the substitute test check and what are its limits?
- Are direct coverage, partial coverage, and supporting evidence distinguished?
- Are residual risk, impact, and mitigations recorded?
- Is an authorized risk acceptor identified?
- Does the decision include release/version, date, and approval reference?
- Are re-entry triggers, review dates, and action owners present?
- Do coverage reports keep excluded status separate from passed?
- Is decision history preserved when requirements or environments change?

## 19. Knowledge check

1. How does `Excluded` differ from `Not applicable`?
2. Why does lacking a sandbox usually not mean a requirement is non-applicable?
3. Does a mock provider timeout prove the real provider handles timeouts properly?
4. When excluding a test condition, is the linked requirement automatically dropped from coverage?
5. Why record residual risk and risk owner?
6. Which status fits a test postponed due to missing environment?
7. If a simulator checks only application logic without hardware timing, how should coverage be described?
8. What should happen when conditions making an excluded test feasible appear?

**Suggested answers:**

1. `Excluded` is a decision not to run a test condition within a defined scope; `Not applicable` means the condition falls outside the product/configuration/requirement with clear rationale.
2. Because a sandbox is an execution constraint; the requirement still applies and needs substitute testing or a managed exclusion decision.
3. No. A mock verifies application logic upon receiving a timeout; it does not prove the real provider processed transactions or idempotency properly.
4. No. Other test conditions may still cover part or all properties; maintain traceability and describe coverage accurately.
5. Because unverified behavior can still cause harm; the team must know who accepts and tracks that risk.
6. `Deferred` if scheduled to run later; `Blocked` if waiting on a temporary condition without a rescheduling decision. Never mark `Passed`.
7. Mark `Partially covered`; state explicitly that application logic was tested while hardware/timing behavior remains unverified.
8. Re-review scope and expected results, prepare the environment, return the test to Planned/Ready, execute, and update coverage/risks while keeping exclusion history.

## 20. Takeaways for excluding infeasible cases

- Exclusion is a decision impacting coverage and risk, not a test deletion action.
- Clearly distinguish Excluded, Not applicable, Blocked, Deferred, Not run, Failed, and Partially covered.
- Record exact test condition, scope, rationale, and evidence.
- Before excluding, examine other environments, fixtures, simulators, test doubles, contract tests, and alternative methods.
- Never exclude a requirement just because one direct test is infeasible.
- Describe verified parts and open gaps; never exaggerate substitute coverage.
- Assess residual risk, mitigations, and authorized risk acceptors.
- Record release/version, decision, owner, review date, and re-entry triggers.
- Never count excluded tests as passed; report statuses and denominators transparently.
- Preserve history and return tests to the plan once conditions become feasible.
