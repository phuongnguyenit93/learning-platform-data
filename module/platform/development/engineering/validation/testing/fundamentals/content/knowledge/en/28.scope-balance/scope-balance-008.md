# Entry Criteria, Exit Criteria, and Risk Acceptance Decisions

> **Chapter:** Scope Balance  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; designing test cases, preparing data and environments, selecting manual or automated testing, reporting defects, and evaluating risk-based coverage.

## 1. Why Are Clear Entry and Exit Criteria Necessary?

A team prepares to release a new ticket-booking feature. Test cases are written, yet the QA environment is pointing to the wrong payment adapter version, seat data was altered by another team, and test accounts lack refund permissions. Running the entire suite immediately would produce numerous failures or blocked tests that reflect environment brokenness rather than the candidate build's quality.

A few days later, the team has executed 96% of tests with a 98% PASS rate on executed tests. However, the remaining two tests check refunds and cross-tenant authorization; one is `BLOCKED` due to a missing sandbox, and the other is `NOT RUN`. One high-severity defect remains open, affecting only a rarely used flow. Should the release be allowed to proceed?

Pass percentage alone cannot answer that question. The team needs to know:
- What conditions must be ready before testing starts?
- What outcomes must be achieved before ending a test cycle?
- What evidence proves those conditions are satisfied?
- What residual risks remain?
- Who holds authority to accept risk and authorize release?

**Entry criteria** are the minimum conditions that must be met before a testing activity or test phase begins. They ensure the team has adequate test basis, build, environment, data, access permissions, and observability to generate meaningful results.

**Exit criteria** are the pre-agreed conditions determining when a testing activity or test phase can be considered complete. They typically cover executed test scope, results, open defects, coverage, evidence, and residual risks.

**Risk acceptance** is a deliberate decision by an authorized person or role that the organization will proceed despite knowing a specific risk remains, with scope, rationale, mitigations, and accountability formally recorded.

These three concepts connect closely yet serve distinct functions:
- Entry criteria ask: "Are preconditions ready to start generating valid evidence?"
- Exit criteria ask: "Do we have sufficient evidence to conclude this phase?"
- Risk acceptance asks: "For the remaining risk, who decides we can proceed and takes accountability?"

### Learning Objectives

After this lesson, learners can:
- Distinguish entry criteria, exit criteria, release criteria, and risk acceptance.
- Assess readiness of build, test basis, environment, data, and people.
- Define blocker thresholds and stop/resume conditions for testing.
- Define exit evidence instead of relying solely on test pass rates.
- Evaluate open defects, unexecuted tests, coverage, and residual risks.
- Distinguish logging a risk from making a risk acceptance decision.
- Identify decision owners versus advisory roles.
- Record go/no-go decisions, exceptions, mitigations, rollback, and review deadlines.
- Apply a release gate to a scenario involving blocked tests and open defects.

## 2. Distinguishing Types of Criteria and Decisions

These terms are sometimes used interchangeably, yet their scopes differ.

| Concept | Primary question | When used | Example |
|---|---|---|---|
| Entry criteria | Are we ready to start? | Before test activity/phase | Build deploys, test basis approved, data ready. |
| Exit criteria | Is the test phase complete? | During or end of phase | Critical tests PASS, blockers handled, evidence complete. |
| Release criteria | Are conditions met to release? | Before release decision | No release-blocking defects, rollback ready. |
| Acceptance criteria | What must the feature satisfy? | Defining requirements and acceptance | Customer holds at most one `ACTIVE` hold per seat. |
| Risk acceptance | Do we accept the residual risk? | Deciding to proceed / grant exception | Accept a medium defect within a scope having a workaround. |
| Stop criteria | When must testing halt or pause? | During execution | Environment runs wrong build, data corrupted, test threatens out-of-scope systems. |

Entry and exit criteria can be set at multiple levels:
- A single test case.
- A test suite.
- A test level.
- A regression cycle.
- A UAT cycle.
- A release candidate.
- A production deployment.

Do not substitute criteria from one level for another. Meeting unit test exit criteria does not mean system testing or release criteria are met.

## 3. Entry Criteria Are Readiness Conditions, Not a Quality Promise

Entry criteria prevent starting an activity before essential preconditions are met. They do not prove the product is defect-free.

Entry criteria generally inspect six categories:

1. **Test basis:** requirements, acceptance criteria, API contracts, and scope are sufficiently clear.
2. **Build:** version is identifiable, deployable, and traceable.
3. **Environment:** systems, dependencies, configuration, and observability are ready.
4. **Test data:** data is in the right state, safe, and reproducible.
5. **People/access:** executors have permissions and understand scope.
6. **Execution control:** test procedures, tooling, logging, and defect workflows operate smoothly.

### 3.1. Example Entry Criteria for System Testing

| Condition | Required evidence | If not yet met |
|---|---|---|
| Scope and requirements confirmed | Requirement version, acceptance criteria | Clarify or record approved assumptions. |
| Correct build deployed | Build ID, commit, deployment record | Do not begin testing on an unidentified build. |
| Baseline smoke test PASS | Smoke report | Investigate startup or dependency failures. |
| Environment stable | Health checks, config/version | Repair environment or defer. |
| Test data ready | Fixture inventory, setup outcome | Re-prepare data. |
| Appropriate accounts/roles | Access check | Provision accurate test permissions. |
| High-priority test cases reviewed | Test plan/review record | Complete oracles and steps. |
| Defect workflow ready | Tracker/project/triage owner | Establish defect logging and handling. |

### 3.2. Avoid Overly Rigid or Overly Loose Entry Criteria

Overly rigid:
- Demanding every scripted test case be finished before exploratory testing begins.
- Requiring every external dependency to be live when tests can use sandboxes.
- Blocking all testing over one unrelated minor defect.

Overly loose:
- Starting on an unidentified build.
- Using data from the wrong tenant or wrong state.
- Lacking expected results.
- Lacking access to logs/evidence.
- Having no owner to resolve blockers.

Criteria must fit the activity's goal and risk profile.

## 4. Readiness of Test Basis and Scope

Before starting, the team must know what is under test and on what basis.

Check:
- Requirements and acceptance criteria are versioned.
- In-scope and out-of-scope boundaries are agreed.
- Business rules and error behaviors are sufficiently clear.
- API/event contracts match the build.
- Dependencies and integration points are identified.
- Material risks are documented.
- Test cases have expected results/oracles.
- Latest changes are reflected in test design.

If requirements remain unclear, exploratory or discovery testing may proceed with explicitly stated learning goals. Never pretend a test without agreed expected results has verified requirements.

### 4.1. Assumptions Must Be Managed

If the team must rely on assumptions:
- Record the assumption explicitly.
- Note its source or confirming party.
- Assess impact if the assumption proves false.
- Assign an owner to verify it.
- Never silently turn an assumption into an official requirement.

## 5. Readiness of Build and Deployment

An installable build is not automatically testable.

Entry checks should confirm:
- Build ID/commit/tag.
- Compatible service versions.
- Required migrations applied.
- Accurate feature flags.
- Accurate environment config and endpoints.
- Artifact checksum or build provenance when required.
- Deployment finished.
- Dependency health/readiness checks.
- No concurrent deployment overwriting the environment during testing.

### 5.1. If the Build Changes Mid-Testing

If a new build deploys midway through testing:
- Identify which tests ran against the prior build.
- Assess how changes impact the test basis.
- Rerun smoke checks and impacted tests.
- Create a fresh execution record or link builds explicitly.
- Never merge results from multiple builds into one report without distinction.

## 6. Readiness of Environment and Dependencies

The test environment must resemble the target closely enough for meaningful outcomes while staying safe enough for repeatable runs.

### 6.1. Environment Checklist

- Base URLs and service endpoints accurate.
- Database/schema/migrations at right version.
- Queues/topics/subscriptions operational.
- Payment/email/SMS sandboxes configured.
- Identity provider and test accounts ready.
- DNS/TLS/network policies aligned.
- Feature flags and secrets provisioned securely.
- Logs, metrics, traces, and dashboards accessible.
- Clock/timezone/locale defined.
- Backup/restore or reset strategy ready when needed.

### 6.2. Distinguishing Unavailable Dependencies from Product Defects

If the payment sandbox goes down:
- Real-payment tests may be `BLOCKED`.
- Unit/API tests independent of the sandbox can still run.
- The team must document which tests are affected and which still supply evidence.

Do not log a product `FAIL` if the target behavior could not run due to an external dependency outage. Likewise, do not log `PASS` simply by bypassing that dependency.

## 7. Readiness of Test Data and Accounts

Wrong data can skew test results or impact other users.

Data entry criteria should specify:
- Whether data is synthetic or masked.
- Tenant, role, and ownership.
- Initial state.
- Timestamps/expiry windows.
- Relationships across records.
- Data reproducibility.
- Cleanup/TTL.
- Access permissions.
- Parallel conflict prevention.

Example for seat-hold testing:
- Show must be `OPEN`.
- Seat `A12` must be `AVAILABLE`.
- No `ACTIVE` hold exists.
- Two accounts `H1`/`H2` hold booking rights.
- Clocks or hold timeouts are controlled.
- Each test owns a separate namespace or fixture.

### 7.1. Never Use Production Data Arbitrarily

Use synthetic data or policy-compliant sanitized data. If production-like data is required, enforce proper authorization, safeguards, masking, retention, and access controls. Never store unnecessary secrets or personal data in logs and evidence.

## 8. Readiness of People, Tools, and Processes

A test phase is not ready if nobody knows:
- Who runs the tests?
- Who analyzes failures?
- Who picks up blockers?
- Who fixes environment issues?
- Who triages defects?
- Who makes exit or release decisions?

Additionally, verify:
- Test tools are operational.
- Licenses/runners/agents are available.
- Test accounts and roles are provisioned.
- Execution and bug-reporting instructions are accessible.
- Communication/triage channels have owners.
- Schedules align with dependencies and stakeholders.

Everyone does not need to sit in one room at once, yet ownership and escalation paths must be clear.

## 9. Stop Criteria and Blocker Thresholds

Entry criteria govern when to start. During execution, teams also need stop or pause conditions when testing can no longer yield credible evidence or risks causing harm.

A **blocker** is an issue preventing an important activity from continuing or rendering current results untrustworthy. A **blocker threshold** is the pre-agreed boundary defining which issues force stopping, deferring, or escalating.

### 9.1. Example Blocker Thresholds

| Situation | Typically appropriate action | Rationale |
|---|---|---|
| Wrong or unidentified build | Stop testing on that build | Results do not map to the candidate under review. |
| Corrupted database or cross-tenant fixture contamination | Pause affected scope | Tests can yield false conclusions or corrupt data. |
| Authentication test account loses permissions | Block tests needing that role | Authorization cannot be verified accurately. |
| Payment sandbox unavailable | Block payment integration; proceed with independent tests | Required dependency is unavailable. |
| P0 security/data integrity defect | Halt release assessment, escalate | Critical risk requires formal remediation/decision. |
| Minor visual test flaking | Record, isolate, and evaluate | Need not halt the entire test suite. |
| Logs expose real secrets | Stop collecting/sharing affected artifacts; follow incident policy | Evidence is unsafe. |

These examples are not universal severity policies. Organizations must define thresholds around product, compliance, and consequence levels.

### 9.2. Blockers Have Scope

A blocker can halt:
- One test case.
- A group of tests.
- An environment.
- An integration.
- A release gate.

Do not automatically infer that one blocked test halts the entire program. Conversely, do not downplay severe blockers just to preserve schedules.

## 10. Setting Severity Thresholds and Non-Waivable Conditions

A release gate may establish conditions that cannot be waived through normal channels, such as:
- Zero confirmed defects causing severe data loss.
- Zero security vulnerabilities above policy threshold.
- Zero violations of mandatory legal or compliance rules.
- Zero errors corrupting financial transactions within critical scope.
- Zero failures in safety-critical flows lacking approved safeguards.

These conditions must be defined beforehand with owners and escalation paths. If an organization allows emergency exceptions, it must specify who holds approval authority, valid grounds for exceptions, and post-release obligations.

### 10.1. Severity Alone Does Not Decide Release

Severity measures impact; release decisions also require:
- Likelihood of occurrence.
- Affected user scope.
- Exposure level.
- Workarounds.
- Detectability.
- Residual risk.
- Rollback/mitigation controls.
- Legal and operational commitments.

Never downgrade severity just to make a gate appear green. Record true severity, then let the decision owner evaluate remaining risk per governance.

## 11. Exit Criteria Must Be Defined Before Execution

Exit criteria tell the team how much evidence is enough. They must be agreed prior to test execution to avoid moving goalposts after seeing results.

Effective exit criteria are:
- Specific and verifiable.
- Linked to scope, risk, and release.
- Backed by data/evidence sources.
- Clear on denominators and statuses.
- Confirmed by an owner.
- Paired with an exception process.
- Free of incentives to hide failures.

### 11.1. Categories of Exit Criteria

1. **Execution:** tests in scope ran, or remaining statuses are explained.
2. **Results:** critical tests achieved required outcomes.
3. **Defects:** open defects sit within acceptable thresholds or are resolved.
4. **Coverage:** critical requirements/risks have evidence.
5. **Environment:** no environment flaw distorts conclusions.
6. **Evidence:** reports, logs, traces, and decision records are complete.
7. **Residual risk:** unaddressed risks are disclosed.
8. **Decision:** authorized role confirms phase exit / release.

### 11.2. Example Regression Exit Criteria

- All critical tests in release scope executed.
- All critical tests `PASS`; any exception documented and escalated.
- Zero open P0/P1 defects violating policy.
- Open P2 defects have documented impact, workaround, and owner.
- Requirement/risk coverage reports `PASS`/`FAIL`/`BLOCKED`/`NOT RUN` counts.
- Blocked tests have documented reasons and remediation plans.
- Flaky tests are classified; retry `PASS` does not erase initial `FAIL`.
- Build/config/test data are explicitly recorded.
- Regression outcomes are reviewed and signed off.

Exact thresholds must be agreed beforehand. "All critical tests PASS" does not mean all tests PASSED if non-critical tests remain blocked; exceptions must still be disclosed.

## 12. Exit Evidence: What Proves Completion?

Exit criteria hold value only when backed by evidence.

An evidence pack may include:

| Evidence | Contents | Question answered |
|---|---|---|
| Test execution summary | Pass/fail/blocked/not run and denominators | What ran? |
| Build/deployment record | Version, commit, environment | Which build was tested? |
| Requirements traceability | Requirement ↔ test ↔ outcome | Which requirements were checked? |
| Risk register | Risks, controls, residual risks | Which risks remain? |
| Defect summary | Severity, status, owner, workaround | Which bugs remain unresolved? |
| Coverage report | Metric, scope, numerator/denominator | How was coverage measured? |
| Environment readiness | Dependencies, config, data, health | Are results trustworthy? |
| Regression evidence | Tests tied to changes | Did fixes cause unexpected side effects? |
| Security/compliance evidence | Scans, reviews, policy approvals | Did mandatory gates pass? |
| Decision record | Go/no-go, owner, exceptions | Who decided and on what basis? |
| Rollback/monitoring plan | Triggers, owners, runbooks | Can post-release impact be contained? |

There is no need to paste all raw logs into an executive summary. Link directly to evidence with appropriate access, retention, and traceability.

## 13. PASS, FAIL, BLOCKED, and NOT RUN Cannot Be Merged

An honest report separates test statuses:

| Status | Meaning | Interpretation |
|---|---|---|
| PASS | Test ran and satisfied expected result | Supplies evidence for that test's scope. |
| FAIL | Test ran and detected divergence | Requires defect/triage or investigation. |
| BLOCKED | Could not run/conclude due to preconditions | No evidence yet on target behavior. |
| NOT RUN | Not yet executed | Scope gap. |
| INCONCLUSIVE | Insufficient evidence to conclude | Requires clarification or controlled rerun. |
| SKIPPED | Intentionally bypassed per defined rules | Must record reason and approver if gate-related. |

Never count `BLOCKED`, `NOT RUN`, or `SKIPPED` as `PASS`. Never erase an initial `FAIL` merely because a retry passed; classify flakiness and retain history.

### 13.1. Pass Rates Need Explicit Denominators

Example:
- 180 tests `PASS`.
- 8 tests `FAIL`.
- 7 tests `BLOCKED`.
- 5 tests `NOT RUN`.
- Total scope: 200 tests.

Pass rate over total scope is `180/200 = 90%`. Pass rate over executed tests yielding outcomes is `180/188 ≈ 95.7%` if excluding blocked/not-run per reporting definition. Both calculations must state their denominators clearly; never pick one solely to polish metrics.

## 14. Open Defects and Exit Decisions

An open defect does not automatically prohibit release. Equally, a defect is not automatically accepted simply because a ticket exists.

For each open defect, verify:
- Defect ID and status.
- Severity and priority.
- Affected behavior/requirement.
- Affected users/data/tenants.
- Frequency and exploitability.
- Whether a safe, feasible workaround exists.
- Whether tests or monitoring detect occurrences.
- Whether a fix can ship immediately or needs more time.
- Risk owner and decision owner.
- Target fix or review deadline.

### 14.1. Critical Defects vs. Defects with Workarounds

A minor UI defect with a clear workaround is evaluated differently from a defect risking financial loss or data leaks. However, a workaround must be:
- Verified.
- Documented with instructions and an owner.
- Free of creating larger risks.
- Practically executable in real operations.
- Communicated to affected teams when needed.

A workaround does not automatically erase the defect or residual risk.

## 15. Residual Risk: Risk Remaining After Testing

**Residual risk** is the risk remaining after applying existing controls, testing, bug fixes, or mitigations.

Examples:
- An older browser remains untested because no test environment remains available.
- Payment sandbox does not fully mirror production behavior.
- A P2 defect remains open with a documented workaround.
- A concurrency test is blocked due to unstable infrastructure.
- A critical code path has low coverage yet is guarded by other integration/monitoring checks.

### 15.1. Document Residual Risks Concretely

Each risk should include:
- Description of the potential event.
- Trigger conditions.
- Consequence and scope.
- Likelihood/uncertainty.
- Existing evidence.
- Untested portion.
- Mitigation/workaround.
- Monitoring and triggers.
- Owner.
- Decision/expiry date.

Never write "a few minor risks remain," as it is neither actionable nor auditable.

### 15.2. Sample Risk Register

| ID | Residual risk | Evidence / limitation | Mitigation | Owner | Status |
|---|---|---|---|---|---|
| RR-01 | Rarely used browser version unverified | Test environment unavailable | Limit support / monitor client errors | Product + QA | Pending decision |
| RR-02 | Duplicate payment callbacks under high load unrun in sandbox | Concurrency test blocked | Idempotency keys, DB constraints, alerts | Payment owner | Conditionally accepted |
| RR-03 | P2 defect in CSV export | Verified async-export workaround | Document workaround, fix in next patch | Product owner | Monitoring |

Table is illustrative. Acceptance thresholds must adhere to organizational policies and authority.

## 16. Risk Acceptance Must Be an Explicit Decision

Logging a risk does not mean the risk is accepted. Continuing work or scheduling a release does not automatically constitute approval either.

A risk acceptance decision must specify:
1. **Risk:** what exactly can go wrong?
2. **Impact:** who or what is affected?
3. **Evidence:** what was tested and what remains untested?
4. **Mitigation:** what controls are active?
5. **Residual risk:** what risk still remains?
6. **Decision:** accept, reject, defer, or require more evidence?
7. **Owner:** who holds authority and accountability?
8. **Validity:** which release, scope, or timeframe does it cover?
9. **Review trigger:** what event forces re-evaluation?
10. **Communication:** who must be notified?

### 16.1. Good Risk Acceptance Has Scope and Expiration

Example:
- Applies only to release `2.8.2`.
- Affects only legacy browser versions outside support policy.
- Backed by a verified workaround.
- Backed by monitoring metrics and rollback thresholds.
- Expires upon release `2.8.3` or after 14 days.
- Approved by authorized product/release owner per policy.

Never accept open-ended, vague, or ownerless risks.

## 17. Who Holds Decision Authority?

Specific titles vary by governance, yet evidence providers, risk owners, and release authorities must remain distinct.

| Role | Common responsibilities |
|---|---|
| Tester / QA | Execute tests, report evidence, defects, coverage, and limits; issue recommendations. |
| Test lead / QA lead | Evaluate test readiness, execution status, exit evidence, and residual test risk. |
| Developer / engineering owner | Evaluate root causes, technical feasibility, fixes, workarounds, and technical rollback. |
| Product owner / business owner | Assess business impact and acceptable trade-offs within delegated authority. |
| Security / privacy / compliance owner | Assess domain risks and exercise approval/veto rights per policy. |
| Operations / SRE | Confirm monitoring, capacity, runbooks, deployment, and recovery readiness. |
| Release owner / change authority | Coordinate or issue formal go/no-go decision under official authority. |

QA can recommend `NO-GO` when evidence is insufficient or risk breaches thresholds. QA does not automatically hold authority to accept business, financial, security, or compliance risks. Decision owners must be designated in governance.

### 17.1. Never Treat Silence as Approval

- Lack of response does not equal consent.
- Assigning a ticket does not mean risk is accepted.
- A meeting without a decision record does not establish clear approval.
- Verbal remarks like "just ship it" must be recorded formally with an identified authorized owner.

### 17.2. Non-Waivable Gates

Certain legal, security, safety, or internal policy mandates cannot be waived by a routine release owner. Such cases require the formal authority/exception process; never assume one role can override every gate.

## 18. Go/No-Go: Decisions Grounded in Evidence and Thresholds

A release decision should synthesize:
- Entry readiness met.
- Exit criteria evaluated.
- Critical tests and critical risks.
- Open defects.
- Blocked/not-run items.
- Residual risks.
- Security/compliance constraints.
- Rollback, monitoring, and support readiness.
- Valid risk acceptance if exceptions apply.

### 18.1. Illustrative Decision Matrix

| Condition | Go | Conditional go | No-go |
|---|---|---|---|
| Critical tests | PASS | Permitted exception with alternative evidence | FAIL/BLOCKED beyond threshold |
| Critical defects | None open | Not applicable if policy forbids waivers | Unwaived critical defect remains |
| Lower-severity defects | Within threshold | Has owner/workaround/deadline | Impact exceeds threshold |
| Coverage | Critical risks evidenced | Gaps explicitly accepted | Critical gaps lack decision |
| Environment | Verified | Assessed limitations | Untrustworthy |
| Rollback / monitoring | Ready | Approved compensating controls | Consequences cannot be mitigated |
| Approval | Required owners signed off | Valid risk acceptance recorded | Missing authorized owner |

"Conditional go" only works if the organization defines conditions and approvers. Otherwise, use clear go/no-go and track remaining actions.

### 18.2. Do Not Offset Mandatory Gates with High Coverage Numbers

A release with 99% line coverage still fails a gate if critical vulnerabilities, corrupted financial data, or mandatory unrun tests remain. High coverage in low-risk areas never compensates for missing evidence in critical areas.

## 19. Practical Example: Releasing a Ticket-Booking Feature

### 19.1. Entry Criteria

Before system/regression testing:
- Web and `booking-service` builds at target versions.
- Database migrations applied.
- Payment sandbox operational.
- Test accounts ready for customer, support, and tenant admin.
- Show/seat fixtures reproducible.
- Acceptance criteria for holds, payments, refunds, and tickets confirmed.
- Smoke tests `PASS`.
- Logs/traces accessible.
- Critical test cases reviewed.

If payment sandbox is unavailable, unit/API tests independent of the sandbox can begin. However, payment integration cannot be claimed verified.

### 19.2. Exit Criteria

Before release:
- 100% of critical tests executed and `PASS`.
- Zero open P0/P1 defects per policy.
- Concurrency test proves at most one `ACTIVE` hold per show/seat.
- Duplicate callbacks do not create duplicate logical payments/tickets.
- Cross-tenant authorization checks `PASS`.
- Checkout, cancellation, and ticket-retrieval regressions `PASS`.
- Blocked/not-run tests have documented reasons and residual risks.
- Monitoring, rollback, and support runbooks ready.
- Decision record signed by authorized owner.

Numbers and rules are illustrative. Teams must define real thresholds before starting tests.

### 19.3. An Open Defect

Suppose a P2 defect exists: on an older browser, a secondary label on the order history page is truncated. That browser is outside support policy, though some customers still use it.

The team must:
- Verify the browser version and user share.
- Identify which information is clipped and whether it blocks task completion.
- Check workarounds.
- Review support policy and notification duties.
- Record residual risk, monitoring, and owner.
- Let product/release owner decide within delegated authority.

Never close the defect or mark it "accepted" solely because the release proceeded.

### 19.4. A Mandatory No-Go Scenario

Suppose duplicate payment callbacks issue two tickets and potentially charge twice. If policy forbids releasing with duplicate financial side-effect risks, the release must be `NO-GO` until:
- A fix is deployed.
- Retests and integration/concurrency evidence `PASS`.
- Idempotency/invariants are verified.
- Monitoring and recovery are tested.

Never use routine risk acceptance to bypass a mandatory gate.

## 20. Recording Release Decisions

A minimum decision record should capture:

~~~text
RELEASE:
Build / commit:
Environment:
Decision date/time:
Decision owner:
Contributors:

ENTRY CRITERIA:
- Passed:
- Not met:
- Exceptions:

EXIT CRITERIA:
- Critical test results:
- Overall execution status:
- Requirement/risk coverage:
- Defect summary:
- Blocked / not run:
- Evidence links:

RESIDUAL RISKS:
- Risk ID:
- Impact / likelihood:
- Mitigation / workaround:
- Monitoring / rollback trigger:
- Risk owner:
- Expiry / review date:

RISK ACCEPTANCE:
- Explicit decision:
- Scope:
- Rationale:
- Authorized approver:
- Conditions:
- Expiration / review trigger:

RELEASE DECISION:
GO / CONDITIONAL GO / NO-GO

ACTIONS:
- Action:
- Owner:
- Due date:
~~~

Not every decision record must share this exact layout, but core traceability fields must be preserved.

## 21. Rollback, Monitoring, and Re-Evaluation Conditions

Accepting risk does not mean halting controls. Any release carrying residual risk must specify how occurrences are detected and mitigated.

### 21.1. Monitoring

Track:
- Error rates and failure rates.
- Payment mismatches/duplicates.
- Booking conflicts.
- Queue lag and task failures.
- Latency by percentile.
- Support tickets/complaints.
- Security alerts.
- Browser/device-specific failures.

Metrics need baselines, thresholds, and watchers. A dashboard lacking an owner or alert threshold is not a strong mitigation.

### 21.2. Rollback Triggers

Define:
- Conditions triggering rollback.
- Metric thresholds.
- Who holds authority to trigger.
- Runbooks and step sequences.
- Data requiring preservation.
- Handling of transactions/side effects already executed.
- Notification channels.
- Conditions permitting redeployment.

Rolling back code does not necessarily undo payments, emails, events, or emitted data. For irreversible side effects, compensation and recovery plans are required.

## 22. Common Mistakes

| Mistake | Consequence | Better practice |
|---|---|---|
| Starting tests on an unidentified build | Results fail to tie to the release candidate. | Verify build/deployment first. |
| Entry criteria demanding perfection everywhere | Delays independent work that could start. | Scope readiness by target and dependency. |
| Ignoring blocked tests | Creates an illusion of full coverage. | Record blocked status, impact, and plan. |
| Using pass rate alone as exit criteria | Misses critical tests and risks. | Combine critical tests, defects, coverage, and evidence. |
| Changing exit criteria after seeing results | Creates arbitrary gates. | Agree upfront; track changes with approval and history. |
| Treating a logged ticket as accepted risk | Lacks decision or owner. | Require explicit risk acceptance. |
| QA assuming all release risks | Misaligned authority and accountability. | Assign decision owners per governance. |
| Treating silence as consent | No auditable approval. | Record decisions and approvers explicitly. |
| Unverified workarounds | Mitigations may fail in practice. | Test workarounds and note limitations. |
| Thinking rollback covers code only | Leaves side effects/data broken. | Prepare recovery/compensation plans. |
| Merging BLOCKED into PASS | Misrepresents evidence status. | Keep statuses separate and state denominators. |
| Open-ended risk acceptance | Exceptions become permanent. | Enforce expiration and review triggers. |

## 23. Practice Exercise: Conditional Release or No-Go?

### Scenario

A team prepares release 3.4 of a ticket-booking platform. End-of-cycle report states:
- 240 test cases in scope.
- 220 `PASS`.
- 5 `FAIL`.
- 10 `BLOCKED` due to an unstable payment sandbox.
- 5 `NOT RUN` due to missing legacy browser devices.
- One P1 defect: payment callbacks can be processed twice during a rare retry window.
- One P2 defect: instructional text clips on small screens.
- Unit and API tests for ticket pricing `PASS`.
- Seat-hold concurrency test `PASS`es on test database.
- Tenant-isolation security test `PASS`es.
- No stable sandbox callback integration tests ran.
- Code rollback rehearsed; compensation for already-succeeded payment transactions not rehearsed.
- Product owner requests releasing due to an announced campaign date.

### Tasks

1. Identify critical entry criteria met and unmet.
2. Classify the 5 `FAIL`, 10 `BLOCKED`, and 5 `NOT RUN` by impact; list missing information.
3. Propose exit criteria required prior to release.
4. Assess the P1 duplicate callback and P2 UI defects by risk.
5. Identify residual risk from lacking payment integration tests.
6. Specify who provides assessments, who owns risks, and who holds decision authority.
7. Propose conditions for `GO`, `CONDITIONAL GO`, or `NO-GO` per policy.
8. If risk acceptance is allowed, specify scope, mitigation, monitoring, expiry, and approver.
9. State rollback/compensation conditions.
10. Draft a short decision record with evidence and follow-up actions.

### Suggested Solution

- Release cannot be decided solely from `220/240 PASS`. We need to know which tests the 5 `FAIL`s belong to, their severities, and whether they hit critical paths.
- 10 `BLOCKED` payment tests represent a major gap if payment is critical. Never fold them into `PASS`.
- 5 `NOT RUN` legacy browser tests must be checked against support policy and user share; not automatically a blocker if unsupported, yet residual risk must be logged.
- P1 duplicate callback can create duplicate financial/ticket side effects. If policy forbids waivers or compensation is unready, this is `NO-GO`.
- Missing payment integration tests weaken evidence on provider/adapter and real callbacks. Sandbox must be restored or valid substitute evidence accepted by an authorized owner.
- QA/test lead reports evidence and recommendations; engineering/payment owner assesses technical risk; product/business owner owns business impact within delegated scope; release authority decides under governance; security/compliance owner joins if relevant gates apply.
- Conditional go fits only if P1 is resolved or receives a policy-valid exception, mitigations are verified, monitoring/rollback/compensation are ready, and the decision is explicitly recorded.
- If policy bans waivers for duplicate payments or consequences cannot be contained, decision must be `NO-GO`.
- Risk acceptance must name exact release/build, risk ID, rationale, approver, owner, mitigation, expiry, and re-evaluation trigger.

There is no single rigid answer without organizational policy. What matters is identifying missing facts, mandatory gates, and decision authority clearly.

## 24. Checklist Before Entry, Exit, and Release

### Entry Readiness

- [ ] Scope, requirements, and acceptance criteria versioned?
- [ ] Test basis and oracles sufficiently clear?
- [ ] Build/commit/deployment identified?
- [ ] Smoke/health checks passing?
- [ ] Environment/config/dependencies suitable?
- [ ] Test data/accounts/roles ready and safe?
- [ ] Tooling, logs, traces, and defect workflow operational?
- [ ] Owners for testing, blockers, and triage designated?

### Exit Evidence

- [ ] Critical tests executed and meeting thresholds?
- [ ] `PASS`/`FAIL`/`BLOCKED`/`NOT RUN` separated cleanly?
- [ ] Open defects carry severity, impact, owner, and disposition?
- [ ] Requirement/risk coverage includes denominators and statuses?
- [ ] Blocked/not-run tests include reasons and residual risks?
- [ ] Regression and security/compliance evidence suitable?
- [ ] Build/environment/evidence links complete?
- [ ] Monitoring, support, and rollback/recovery ready?

### Explicit Risk Acceptance

- [ ] Specific risk and impact recorded?
- [ ] Residual risk and untested portion stated?
- [ ] Mitigations/workarounds verified?
- [ ] Risk owner and decision owner hold proper authority?
- [ ] Approval explicitly recorded, never inferred from silence?
- [ ] Scope, release, and duration bounded?
- [ ] Expiry/review trigger and monitoring owner designated?
- [ ] Non-waivable gates checked?

### Release Decision

- [ ] Go/no-go grounded in pre-agreed exit criteria?
- [ ] Exceptions backed by decision records?
- [ ] Rollback/compensation triggers and runbooks ready?
- [ ] Remaining actions have owners and deadlines?
- [ ] Relevant stakeholders informed?

## 25. Key Takeaways

**Entry criteria confirm readiness to start; exit criteria confirm evidence required to conclude; risk acceptance records authorized decisions on remaining risk.** None of the three substitutes for another. A ready environment does not prove a correct product; a high test pass rate does not prove critical risks were checked; a logged defect does not mean risk has been accepted.

Define criteria before execution, bind each criterion to evidence and an owner, separate `PASS`/`FAIL`/`BLOCKED`/`NOT RUN`, document defects and residual risks clearly, and let the right decision owner rule according to governance. When granting exceptions, specify scope, rationale, mitigations, monitoring, rollback/compensation, expiry, and review triggers. Safety, security, legal, or policy gates must never be waived by unauthorized roles.

Before allowing a release to proceed, ask: **"Were starting conditions sound enough to trust the outcomes, does closing evidence cover material risks, and who explicitly accepted the remaining residual risk?"**
