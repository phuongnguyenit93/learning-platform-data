# Tracing Requirements Lacking Evidence or Execution

A list of test cases can be very long yet still fail to show whether the product has been thoroughly checked. Some test cases are written but unrun; some tests ran without storing results; some requirements are linked only to generic tests; some tests Pass without checking the right clause; and some requirements changed while linked tests still reflect older versions. Looking only at test counts or Pass rates can leave critical requirements without evidence.

**Requirements traceability** is the ability to link a requirement with related artifacts across the development and testing lifecycle, such as acceptance criteria, designs, test cases, executions, defects, and evidence. Bidirectional traceability lets you trace forward from a requirement to evidence to see how thoroughly it has been checked, and trace backward from a test or defect to requirements to determine scope and impact.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, selecting manual or automated testing, logging defects, and evaluating coverage by risk. This lesson focuses on surfacing requirements lacking test design, lacking execution, or lacking trustworthy evidence to support quality conclusions.

After this lesson, learners can:

- Explain the purpose and value of bidirectional requirements traceability.
- Decompose requirements into verifiable clauses.
- Link requirements, acceptance criteria, test cases, test runs, defects, and evidence.
- Distinguish untested requirements, unrun tests, blocked tests, inconclusive tests, and not-applicable requirements.
- Assess whether evidence matches the right requirement, version, environment, and reliability level.
- Calculate and interpret requirement coverage, execution coverage, evidence coverage, and pass coverage.
- Prioritize gaps by risk instead of raw counts.
- Assess impact when requirements change and update related links.
- Build traceability reports showing what has evidence and what still carries risk.

## 1. Why Is Requirements Traceability Needed?

Requirements state what the system must do or constraints it must satisfy. Test cases describe how to check part of a requirement under specific conditions. Test runs record individual executions. Evidence stores observed results. These artifacts form quality proof only when clearly linked.

Without traceability, teams struggle to answer:

- Which requirements lack test cases?
- Which test cases are designed yet unexecuted?
- Which tests ran without logs, responses, or observations?
- Which requirements are only partially verified?
- Are any high-risk requirements blocked by the environment?
- Which tests became outdated after a requirement changed?
- Which requirements and tests are affected by a defect?
- Are there tests unlinked to any defined requirement or risk?

### 1.1. Traceability Supports Quality Decisions

Traceability does not merely serve audits or reports. It drives concrete team decisions:

- Adding tests for uncovered requirements.
- Re-running tests when older evidence is no longer valid.
- Prioritizing investigation of high-risk requirements that are blocked.
- Defining regression scope after a change.
- Refusing to claim completion when test design exists without execution evidence.
- Formally accepting a documented gap when an authorized owner assesses the risk.

### 1.2. Test Count Is Not Coverage

500 test cases in a module do not mean all critical requirements have been checked. Many tests may cluster around one feature while an essential security or recovery requirement has none.

Similarly, a 98% Pass rate does not show whether the remaining 2% involves critical requirements. Inspect which requirements passed tests belong to, which tests have not run, and which requirements lack evidence.

### 1.3. Traceability Means Meaningful Links

Do not attach every test to a requirement ID just to fill a matrix. Links must explain which clause a test verifies, under which conditions, and which evidence supports the conclusion.

One test may relate to multiple requirements, provided it explicitly specifies which assertions or execution steps back each requirement. Likewise, one requirement may need multiple tests covering success, error, boundary, permission, and operational paths.

## 2. Elements in the Traceability Chain

A traceability chain typically includes these artifact types:

| Artifact | Role | Example |
| --- | --- | --- |
| Requirement (REQ) | States need or constraint | REQ-PAY-014: never charge twice for the same logical request |
| Acceptance criterion (AC) | Expresses verifiable acceptance condition | AC-PAY-014-1: same idempotency key creates only one logical transaction |
| Risk (RISK) | Records consequences and likelihood | RISK-PAY-03: duplicate charge causes financial loss |
| Test case (TC) | Describes conditions, steps, and expected result | TC-PAY-022: resend request with identical key |
| Test run (RUN) | Records a specific execution | RUN-CI-8841 on build B-208 |
| Evidence (EV) | Artifact backing conclusions | Response, transaction record, trace, test report |
| Defect (BUG) | Logs incorrect behavior | BUG-391: retry creates two payment records |
| Change (CHG) | Records requirement or implementation changes | CHG-118: changed timeout semantics |

### 2.1. Requirements Need Stable Identifiers

Each requirement should have a unique ID, such as:

- REQ-ORDER-001.
- REQ-SEC-012.
- REQ-PAY-014.

IDs must not depend on document line numbers or display order since ordering changes. When requirements are edited, maintain versions or change history so you know which version tests verified.

### 2.2. Acceptance Criteria Clarify Scope

A broad requirement can contain many clauses. For example:

> The system must allow customers to pay securely.

This is too broad to trace directly. Split it into:

- AC-PAY-01: total is calculated from confirmed price, tax, fees, and discounts.
- AC-PAY-02: provider requests carry accurate amount and currency.
- AC-PAY-03: repeated requests with the same idempotency key do not create duplicate transactions.
- AC-PAY-04: webhook signatures must be verified before updating state.
- AC-PAY-05: order status transitions to PAID only when payment confirmation rules pass.

Each criterion links to one or more test cases.

### 2.3. Test Case and Test Run Are Two Different Things

A test case is a test design. A test run is a single execution of that test case on a specific build, environment, and dataset.

One test case may be:

- Never run.
- Run on an older build.
- Run on the new build but blocked.
- Run multiple times across configurations.

Do not treat the test case's status as the status of every execution. Trace individual runs to see which evidence supports current claims.

### 2.4. Evidence Must Link to Run and Claim

Evidence should record:

- Test case ID.
- Test run ID.
- Requirement or acceptance criterion.
- Build and environment.
- Timestamp.
- Expected and actual results.
- Observation source.
- Artifact or storage path.

A log file lacking a test run ID or correlation ID makes it hard to verify which requirement it supports.

## 3. Bidirectional Traceability

Bidirectional traceability has two complementary directions:

**Forward traceability:** from requirement to test, run, and evidence to verify how thoroughly each requirement has been addressed.

**Backward traceability:** from test, defect, or change back to requirements to understand why an artifact exists and what scope is affected.

### 3.1. Requirement-to-Evidence Direction

For each requirement:

1. List acceptance criteria.
2. Link related test cases.
3. Verify test cases are reviewed and ready.
4. Locate test runs on the target build.
5. Verify outcomes and evidence.
6. Identify unrun, blocked, or under-evidenced items.

This direction answers: “To what extent has this requirement been checked and backed by evidence?”

### 3.2. Test-to-Requirement Direction

For each test case:

- Which requirement or risk does this test protect?
- Which assertion corresponds to which clause?
- If this test is deleted or altered, which requirement loses evidence?
- Is the test verifying behavior outside requirement scope?

This direction uncovers tests lacking a clear purpose or left behind after requirements changed.

### 3.3. Defect-to-Scope Direction

A defect should link to:

- Violated requirement.
- Related acceptance criteria.
- Test case that caught it or should have caught it.
- Regression tests to execute.
- Affected builds, environments, and data.

If a defect cannot link to a requirement, the requirement may be undocumented, criteria unclear, or the issue may involve internal quality lacking explicit requirements. Clarify instead of forcing arbitrary links.

### 3.4. Traceability Chain Diagram

~~~mermaid
flowchart LR
  REQ[Requirement] --> AC[Acceptance Criteria]
  AC --> TC[Test Case]
  TC --> RUN[Test Run]
  RUN --> EV[Evidence]
  RUN --> BUG[Defect]
  BUG --> REQ
  CHG[Change] --> REQ
  CHG --> TC
~~~

The diagram illustrates common links. In real projects, one requirement can have many criteria, test cases, runs, and pieces of evidence.

## 4. Decomposing Requirements to Find Gaps

Vague or compound requirements cannot be traced well without decomposition.

### 4.1. Splitting Requirements into Verifiable Clauses

Example:

> The course enrollment management system must be accurate and secure.

Decomposed:

- Only students with active accounts may enroll.
- Students must meet prerequisites.
- Total confirmed enrollments never exceed capacity.
- One student cannot hold two active enrollments for the same course.
- Users can view only enrollments within their permission scope.
- When two requests compete for the last seat, the capacity invariant holds.
- State changes must retain an audit log per policy.

### 4.2. Using Testing Questions to Check Completeness

For each clause, ask:

- Who is the actor?
- What are the input conditions?
- What is the success behavior?
- What is the rejection or error behavior?
- Which data boundaries matter?
- Are there dependencies on state, permissions, or time?
- Which side effects must happen or be prevented?
- Are there performance, security, or recovery constraints?
- What evidence proves the outcome?

If key questions cannot be answered, the requirement may still be too unclear to design tests.

### 4.3. Avoiding Overly Broad Requirements

Statements like “fast system,” “accurate data,” “strong security,” or “timely notifications” must be clarified with thresholds, conditions, and measurement sources.

For instance, “fast API response” must specify:

- Endpoint or request group.
- Target latency percentile.
- Load level and dataset size.
- Measurement environment.
- Warm-up and measurement duration.

Without concrete criteria, teams cannot consistently classify tests as Pass or Fail.

### 4.4. Handling Non-Runtime-Testable Requirements

Some requirements are verified by review, analysis, configuration inspection, audit, or expert assessment rather than runtime tests. Still record:

- Verification method.
- Executing person or role.
- Acceptance criteria.
- Evidence.
- Review date and evaluated version.

Never mark “no test needed” and drop it from traceability without justification.

## 5. Distinguishing Requirement and Evidence Statuses

A single status like “Done” is usually insufficient to describe progress. Separate design, execution, and evidence statuses.

### 5.1. Test Design Statuses

| Status | Meaning |
| --- | --- |
| No test designed | No linked test case yet |
| Draft | Outlined, not yet reviewed |
| Designed | Test case written |
| Reviewed | Test case reviewed |
| Ready | Data, environment, and oracle ready |
| Not applicable | Not applicable, with rationale and approver |

### 5.2. Execution Statuses

| Status | Meaning |
| --- | --- |
| Not run | No suitable execution yet |
| Passed | Run completed and assertions passed |
| Failed | Run completed and detected a deviation |
| Blocked | Cannot execute due to dependency, environment, permission, or precondition |
| Error | Test harness or environment fault prevented normal completion |
| Skipped | Omitted intentionally by condition or policy |
| Inconclusive | Executed, but insufficient evidence to conclude |
| Quarantined | Temporarily isolated under management tracking |

### 5.3. Evidence Statuses

Evidence can be:

- **Available:** collected and linked.
- **Missing:** run has a result, but required artifact is absent.
- **Invalid:** evidence does not match the target build, requirement, or environment.
- **Stale:** evidence belongs to an older version and no longer supports current claims.
- **Insufficient:** artifact exists, yet fails to verify all needed clauses.
- **Verified:** reviewed and confirmed to support the claim.

### 5.4. Do Not Merge Statuses

Examples:

- Test case Designed yet Not run: plan exists, no execution evidence.
- Test run Passed yet evidence Missing: framework verdict exists without saved artifact.
- Test run Passed on an older build: evidence may be Stale for the current build.
- Test run Blocked: no conclusion about product behavior.
- Not applicable: valid only with rationale and authorized confirmation.

A good dashboard keeps these dimensions distinct.

## 6. Building a Traceability Matrix

A Requirements Traceability Matrix (RTM) organizes links between requirements and related artifacts.

### 6.1. Minimum Structure

An RTM can contain:

| Field | Purpose |
| --- | --- |
| Requirement ID | Requirement identifier |
| Requirement version | Content revision |
| Acceptance criterion | Clause to verify |
| Risk | Impact and priority level |
| Test case IDs | Linked test cases |
| Design status | Design/review state |
| Latest run | Most recent relevant execution |
| Execution status | Passed/Failed/Blocked/Not run… |
| Evidence reference | Supporting artifact |
| Evidence status | Verified/Missing/Stale/Insufficient |
| Defect IDs | Linked defects |
| Owner | Accountable person/team |
| Notes | Gaps, assumptions, and next steps |

### 6.2. Payment RTM Example

Suppose there are these requirements:

- REQ-PAY-01: total amount must be calculated accurately.
- REQ-PAY-02: payment request must send exact amount and currency.
- REQ-PAY-03: retry with same idempotency key does not create duplicate transactions.
- REQ-PAY-04: webhook signatures must be verified.

| Requirement | Test case | Design | Run | Evidence | Traceability conclusion |
| --- | --- | --- | --- | --- | --- |
| REQ-PAY-01 | TC-PAY-01, TC-PAY-02 | Reviewed | Passed | EV-101, EV-102 | Evidence exists for stated cases |
| REQ-PAY-02 | TC-PAY-03 | Ready | Not run | None | Not yet executed |
| REQ-PAY-03 | TC-PAY-04 | Reviewed | Failed | EV-104, BUG-391 | Failure evidence exists; regression needed post-fix |
| REQ-PAY-04 | None | No test designed | Not run | None | Design gap |

The matrix shows REQ-PAY-04 lacks a test, REQ-PAY-02 has a test not yet run, and REQ-PAY-03 has a logged failure. These three states call for different actions.

### 6.3. One Test Case Linked to Multiple Requirements

One E2E test can check multiple clauses—such as checkout creating an order, calculating total, and sending confirmation. However, explicitly document which assertion supports each requirement.

If the test only checks that the confirmation page rendered, it cannot automatically count as verifying:

- Total was calculated accurately.
- Transaction was captured.
- Order was committed.
- Email was sent.

One test may link to multiple requirements, but evidence must substantiate each individual claim.

### 6.4. One Requirement Needing Multiple Tests

REQ-PAY-03 on idempotency may require:

- Sequential replay of the same request.
- Two concurrent requests.
- Timeout after provider processing.
- Retry with same key and differing payload.
- Retries across multiple instances.

A single happy-path test does not cover all these conditions.

## 7. Detecting Requirements Lacking Evidence

Do not check only whether the Test Case ID column is non-empty. A requirement can have a test and still lack sufficient evidence.

### 7.1. Design Gaps

Indicators:

- Requirement has no linked test cases.
- Acceptance criteria are undecomposed.
- Test cases check only the happy path.
- Missing error, boundary, permission, or side-effect branches.
- Test lacks an oracle or expected result.

Actions:

- Clarify the requirement.
- Author test cases.
- Determine the test level.
- Specify data, environment, and required evidence.

### 7.2. Execution Gaps

Indicators:

- Test case is Ready yet Not run.
- Test ran only on an older build.
- Test is Skipped or Blocked.
- Test runs yet fails during setup.
- Suite is not wired into the relevant pipeline.

Actions:

- Schedule a run on the target build.
- Restore dependencies or environments.
- Record skip/block reasons.
- Assess risk if unrunnable before release.

### 7.3. Evidence Gaps

Indicators:

- Test report states Pass without expected/actual details.
- Missing request ID or correlation ID.
- Artifact is lost or unlinked to the run.
- Evidence omits build or environment.
- Only a screenshot exists while the claim requires persistence.
- Evidence belongs to an outdated requirement version.

Actions:

- Re-collect artifacts.
- Rerun tests if needed.
- Read from the authoritative source.
- Review relevance and trustworthiness.
- Tie evidence to specific requirements and runs.

### 7.4. Scope Gaps

Tests executed but verified only part of the requirement:

- Checked authorized users, not unauthorized ones.
- Checked only one currency.
- Checked sequential requests, not concurrent ones.
- Checked only API response, not side effects.
- Checked only one browser or configuration.

The action is decomposing criteria and adding tests for unverified branches.

## 8. Assessing Whether Evidence Is Sufficient and Still Valid

Evidence is not automatically valid simply because a file exists or a report says Pass.

### 8.1. Matches Requirement and Criterion

Evidence must substantiate the exact clause. For instance, a screenshot showing “Payment successful” does not prove the provider captured funds if the UI rendered from a mocked response.

### 8.2. Matches Build and Version

Record:

- Build/commit.
- Requirement version.
- Test case version if tracked.
- Contract/schema version.
- Environment.

If a requirement changed from “one retry” to “up to two retries,” prior evidence no longer covers the updated behavior.

### 8.3. Matches Environment

Evidence from mocks or sandboxes does not prove production behavior. State clearly which dependencies were real, fake, mock, or sandbox. Conclusions must match the boundary tested.

### 8.4. Clear Oracle and Assertions

A test can Pass with weak assertions. When reviewing evidence, check:

- Where did the expected result come from?
- Which assertions actually ran?
- Did observations come from the right source?
- Were critical states or side effects verified?
- Was the test skipped, retried, or quarantined?

### 8.5. Is the Evidence Fresh?

Evidence becomes Stale when:

- Requirements change.
- Relevant code or config changes.
- Schema/API contracts change.
- Dependencies or environments change.
- Test cases are edited in ways altering scope.
- A new defect invalidates prior assumptions.

You do not need to rerun every test after every tiny edit. Use impact analysis to identify affected links.

### 8.6. Evidence Must Be Traceable

A minimal evidence record should include:

| Field | Example |
| --- | --- |
| Evidence ID | EV-104 |
| Requirement/AC | REQ-PAY-03 / AC-PAY-03-2 |
| Test case/run | TC-PAY-04 / RUN-CI-8841 |
| Build | B-208, commit abc123 |
| Environment | staging, provider sandbox v2 |
| Timestamp | Timestamp with timezone |
| Expected | One logical transaction per idempotency key |
| Actual | Two payment records created |
| Artifact | Trace, response, database query |
| Reviewer/status | Reviewer name, Verified or Insufficient |

Mask tokens, passwords, personal data, and sensitive payment details before storing or sharing evidence.

## 9. Measuring Coverage: Do Not Use One Ratio for Every Question

Coverage depends on counting unit, scope, and calculation rules. Before reporting a percentage, specify numerator, denominator, and eligible statuses.

### 9.1. Requirement Design Coverage

Measures the share of in-scope requirements with at least one validly designed and linked test case.

\[
Design\ Coverage = \frac{\text{Requirements with valid test cases}}{\text{Total requirements in scope}} \times 100\%
\]

This metric answers: “How many requirements have a test plan?” It does not show whether tests ran.

### 9.2. Execution Coverage

Measures the share of requirements with at least one appropriate test run executed on the build or cycle under evaluation.

\[
Execution\ Coverage = \frac{\text{Requirements with appropriate test runs}}{\text{Total requirements in scope}} \times 100\%
\]

If a test is Blocked before executing assertions, do not count it as successfully executed. State calculation rules explicitly.

### 9.3. Evidence Coverage

Measures the share of requirements with valid, version-matched evidence sufficient to back claims.

\[
Evidence\ Coverage = \frac{\text{Requirements with verified evidence}}{\text{Total requirements in scope}} \times 100\%
\]

This metric comes closest to “how many requirements currently have proof?” Still examine depth and risk; one piece of evidence for a requirement does not mean every criterion is covered.

### 9.4. Pass Coverage

Measures the share of requirements whose linked mandatory tests Passed per defined criteria.

\[
Pass\ Coverage = \frac{\text{Requirements passing mandatory tests}}{\text{Total requirements in scope}} \times 100\%
\]

If one requirement has one Pass test and another Fail or Blocked test, do not mark the requirement fully Passed. Define passing rules clearly per criterion and risk.

### 9.5. Metric Calculation Example

Suppose a release has 20 in-scope requirements:

- 16 requirements have reviewed test cases.
- 12 requirements have relevant runs on the current build.
- 10 requirements have verified evidence.
- 8 requirements passed all mandatory tests.

Then:

| Metric | Calculation | Result |
| --- | --- | ---: |
| Design coverage | 16 / 20 | 80% |
| Execution coverage | 12 / 20 | 60% |
| Evidence coverage | 10 / 20 | 50% |
| Pass coverage | 8 / 20 | 40% |

You cannot conclude “the release is 80% tested” from design coverage alone. The figures show 80% of requirements have designed tests, yet current evidence verifies only 50% and 40% passed all mandatory tests.

### 9.6. State Calculation Rules Explicitly

When reporting coverage, always specify:

- Scope and requirement version.
- Snapshot timestamp.
- Build and environment.
- Numerator/denominator definitions.
- Treatment of Not applicable.
- Treatment of Blocked, Skipped, Error, and Inconclusive.
- Whether parent requirements or only leaf requirements are counted.

Without published rules, two dashboards may share the label “coverage” while measuring completely different things.

## 10. Risk-Based Coverage

Treating every requirement equally can hide dangerous gaps. A minor display rule and a billing rule carry equal weight in a naive count.

### 10.1. Assigning Risk Weights

Weights can reflect impact, likelihood, exposure, and recoverability. For example, using three tiers:

- High: weight 5.
- Medium: weight 3.
- Low: weight 1.

The team must agree on the convention. Weights do not replace expert judgment.

### 10.2. Risk-Weighted Evidence Coverage

\[
Risk\text{-}weighted\ Coverage =
\frac{\sum \text{weights of requirements with valid evidence}}
{\sum \text{weights of requirements in scope}}
\times 100\%
\]

Example:

| Requirement | Risk | Weight | Valid evidence? |
| --- | --- | ---: | --- |
| REQ-PAY-01: total calculation | High | 5 | Yes |
| REQ-PAY-02: currency | High | 5 | No |
| REQ-UI-01: button label | Low | 1 | Yes |
| REQ-REPORT-01: report export | Medium | 3 | Yes |

Total weight is 14; evidenced weight is 9. Risk-weighted evidence coverage is 9/14, roughly 64.3%.

This shows the evidenced share of total weight, yet does not permit ignoring missing high-risk requirements. An unverified requirement with weight 5 must still be called out separately.

### 10.3. Do Not Let Aggregate Rates Hide Critical Gaps

Reports should show simultaneously:

- Overall coverage.
- Coverage by risk level.
- List of Critical/High requirements lacking evidence.
- List of blocked or inconclusive items.
- Assumptions and residual risks.

If a legal or safety requirement lacks verification, a high aggregate percentage does not make that gap acceptable.

## 11. Defining Denominator Scope and Handling Not Applicable

Coverage is valid only when the denominator is accurate. Never remove a requirement from scope merely because tests are missing or hard to run.

### 11.1. Defining Scope

Scope may be:

- One release.
- One epic or feature.
- One test level.
- One platform or browser.
- One requirement group.
- One environment.
- One regression cycle.

Document scope before calculating coverage.

### 11.2. Parent and Child Requirements

When a parent requirement splits into multiple criteria, avoid counting both parent and children as independent units if that distorts the denominator. You can:

- Report coverage at the leaf requirement level.
- Report parent status separately derived from child criteria.
- Document aggregation rules.

### 11.3. Not Applicable

A requirement may be marked Not applicable only when:

- A concrete reason exists.
- An authorized person or role confirms it.
- The rationale is stored in the trace.
- The non-applicable scope is explicitly defined.

For instance, a desktop-web-only feature may be non-applicable to mobile apps if product scope confirms it. Never mark Not applicable merely because devices or environments are unavailable.

### 11.4. Blocked Is Not Not Applicable

If a test cannot run due to a broken sandbox, missing permissions, or unready environment, the requirement remains in scope. Proper statuses are Blocked or Inconclusive, never Not applicable.

## 12. Tracing Requirement Changes and Evaluating Old Evidence

Requirement changes are normal. What matters is whether links and evidence stay updated.

### 12.1. Versioning Requirements

Each change should record:

- Requirement ID.
- Version or revision.
- Before and after content.
- Change reason.
- Approver.
- Effective date.
- Affected acceptance criteria.

An ID can remain unchanged for minor edits if history is retained. If semantics shift substantially, a new requirement ID and replacement link may be needed.

### 12.2. Impact Analysis

When a requirement changes:

1. Find related acceptance criteria.
2. Find linked test cases.
3. Identify affected assertions and test data.
4. Locate older test runs and evidence.
5. Assess which evidence remains valid.
6. Define regression scope.
7. Update traces and owners.

### 12.3. Stale Evidence

For example, the initial requirement allowed at most one retry. After a policy update, two retries with exponential backoff are permitted. Old tests checking one retry are insufficient to prove the updated requirement.

Old evidence does not need to be deleted. Keep history, mark it stale against the current revision, and link it to the requirement version it originally verified.

### 12.4. Defects and Regression Tests

When a defect is fixed:

- Link the defect to the requirement.
- Identify the detecting test.
- Create or update regression tests.
- Run on the fixed build.
- Save new evidence.
- Retain old failure evidence in history.

Closing a defect ticket does not automatically mean the requirement has been re-verified.

## 13. Detecting Orphan Tests and Orphan Requirements

Bidirectional traceability reveals two forms of missing links.

### 13.1. Orphan Requirements

Requirements lacking associated tests, verification activities, or evidence.

Possible causes:

- New requirement not yet analyzed.
- Requirement overlooked.
- Vague requirement.
- Verification method undefined.
- Links broken after ID or tool changes.

Actions:

- Confirm whether the requirement remains in scope.
- Split into criteria.
- Determine risk and verification method.
- Create tests or review activities.

### 13.2. Orphan Tests

Tests not linked to any defined requirement, risk, defect, or testing goal.

Not all orphan tests are useless. Some check internal quality attributes or exploratory findings not yet turned into formal requirements. Still, document their objective and rationale.

Actions:

- Find which requirement or risk the test protects.
- Add links if applicable.
- Otherwise, tag it as an owned technical quality check.
- Remove obsolete tests that no longer add value.

### 13.3. Orphan Evidence

Artifacts not linked to a test run or requirement—such as stray logs, screenshots, or reports left in folders.

Never use orphan evidence to boost coverage until origin, build, and supported claim are verified.

## 14. Reporting Traceability Gaps

A gap report should tell readers what to do next, not just show percentages.

### 14.1. Gap Categories

| Gap category | Symptoms | Common action |
| --- | --- | --- |
| Design gap | Requirement lacks tests or criteria | Clarify requirement and design tests |
| Execution gap | Test Ready yet unrun | Schedule run on appropriate build |
| Environment gap | Test Blocked by dependency/environment | Restore environment or evaluate workaround |
| Evidence gap | Run exists without artifact or with weak assertions | Recollect or improve observations |
| Scope gap | Only partial conditions checked | Add tests for missing branches |
| Staleness gap | Evidence from outdated requirement/build | Run impact analysis and re-execute |
| Trace gap | Missing links among artifacts | Restore IDs, owners, and relationships |

### 14.2. Report Structure

A report can include:

- Release/build and capture timestamp.
- Scope and requirement version.
- Total requirements by risk level.
- Design, execution, evidence, and pass coverage.
- List of requirements lacking tests.
- List of unrun, blocked, or inconclusive tests.
- List of missing, invalid, or stale evidence.
- Open defects and unverified regressions.
- Residual risks, owners, and deadlines.

### 14.3. Short Report Example

> Out of 20 requirements in release R-12, 16 have reviewed tests (80% design coverage). 12 requirements have relevant runs on build B-208 (60% execution coverage). 10 requirements have verified evidence (50% evidence coverage); 8 passed all mandatory tests (40% pass coverage). Two high-risk requirements lack evidence: REQ-PAY-02 is Not run and REQ-SEC-07 is Blocked because the auth sandbox is down. REQ-PAY-03 has a failure tied to BUG-391 requiring post-fix regression. Blocked or Not run requirements must not be treated as verified.

### 14.4. Reports Must Assign Owners

Every significant gap needs:

- Accountable person or team.
- Next action.
- Deadline.
- Closure criteria.
- Risk acceptor if it cannot be closed before release.

Avoid dashboards that show red statuses without indicating who acts and what evidence is required.

## 15. Practical Example: Tracing a Room Booking Flow

Suppose a booking system has these requirements:

- REQ-BKG-01: checkout date must be after check-in date.
- REQ-BKG-02: guest count must not exceed capacity.
- REQ-BKG-03: never confirm two overlapping bookings for the same room and date range.
- REQ-BKG-04: only booking owner or authorized staff can view details.
- REQ-BKG-05: confirmed bookings must carry a confirmation code.

### 15.1. Establishing Links

| Requirement | Planned test case | Required evidence |
| --- | --- | --- |
| REQ-BKG-01 | TC-BKG-01: valid, equal, reversed dates | API response and no persisted state when rejected |
| REQ-BKG-02 | TC-BKG-02: guest count at and over capacity | Response, booking record, capacity count |
| REQ-BKG-03 | TC-BKG-03: two concurrent requests for same room | Both responses, final booking state, transaction evidence |
| REQ-BKG-04 | TC-BKG-04: owner, staff, other user | Per-role responses and proof of no data leak |
| REQ-BKG-05 | TC-BKG-05: confirmed booking and missing-code case | Booking record and response |

### 15.2. Status After One Review

Suppose:

- TC-BKG-01 ran and Passed on the current build.
- TC-BKG-02 is designed yet unrun.
- TC-BKG-03 is Blocked because the test database lacks concurrency setup support.
- TC-BKG-04 ran and Passed yet checked only response status, not sensitive data in body.
- TC-BKG-05 lacks a test.

You cannot conclude all five requirements are verified. Specifically:

- REQ-BKG-01: evidence may suffice if response and persisted state were checked.
- REQ-BKG-02: execution gap.
- REQ-BKG-03: high-risk blocked gap; proper environment needed.
- REQ-BKG-04: insufficient evidence because response payload was not verified.
- REQ-BKG-05: design gap.

### 15.3. Prioritizing Remediation

If REQ-BKG-03 and REQ-BKG-04 carry high security/resource risk, prioritize closing those gaps before release. REQ-BKG-05 also needs a test since a confirmation code is mandatory for confirmed bookings. Final ordering depends on impact and team release policy.

## 16. Practice Exercise

A release has these requirements:

| ID | Requirement | Risk |
| --- | --- | --- |
| REQ-01 | Order total must match price, tax, and discounts | High |
| REQ-02 | Same idempotency key never creates duplicate payments | Very high |
| REQ-03 | Users can view only their own orders | Very high |
| REQ-04 | Confirmation email has accurate content and links | Medium |
| REQ-05 | History page displays clear status labels | Low |

Current status:

- REQ-01 has two reviewed test cases; one run Passed on current build, with response and order record evidence.
- REQ-02 has a test case yet has not run because the payment sandbox is Blocked.
- REQ-03 has a unit test using fake authorization; no API integration test exists yet.
- REQ-04 has a passing template test; provider sandbox delivery is untested.
- REQ-05 was manually checked during review with a screenshot and reviewer, yet is unlinked in the RTM.

### 16.1. Tasks

1. Classify design, execution, and evidence statuses for each requirement.
2. Identify which requirements have sufficient, partial, or missing evidence.
3. Determine needed additional tests.
4. Rank gaps by risk.
5. Propose RTM fields to record.
6. Write a release report paragraph without overstating coverage.

### 16.2. Suggested Solution

| Requirement | Current status | Gap | Action |
| --- | --- | --- | --- |
| REQ-01 | Designed, run Passed, evidence present | Verify evidence matches build and asserts tax/discount rules | Confirm artifacts; if sufficient, mark Verified |
| REQ-02 | Designed, Blocked/Not run | No idempotency execution evidence | Restore sandbox; test sequential and concurrent retries |
| REQ-03 | Unit test Passed with fake | Real auth, token, and query filtering unverified over API | Add API security integration test |
| REQ-04 | Template test Passed | No provider delivery evidence | Run sandbox delivery test; note live email limitations |
| REQ-05 | Manual review complete | Evidence unlinked in RTM | Attach screenshot, version, reviewer, and criteria |

### 16.3. Sample Report

> REQ-01 has evidence from a run on the current build, though assertions covering price, tax, and discount components require confirmation. REQ-02 is a very high-risk execution gap due to the Blocked payment sandbox; no idempotency evidence exists. REQ-03 has only unit evidence with fake authorization, leaving real API paths and data queries unverified. REQ-04 has template-rendering evidence without provider delivery evidence. REQ-05 was manually reviewed and needs its artifact linked in the RTM. Do not declare all requirements verified until these gaps are resolved or formally accepted by an authorized risk owner.

## 17. Common Mistakes

- **Counting test cases instead of requirement coverage:** test counts do not reveal which requirements are protected.
- **Merging design and execution:** written tests do not mean executed tests.
- **Equating Pass with verified evidence:** green reports can lack artifacts or rely on weak assertions.
- **Treating Blocked as Not applicable:** shrinks denominators and hides gaps.
- **Generic test links:** failing to specify which criterion or assertion is backed.
- **Skipping versioning:** reusing old evidence for updated requirements.
- **One-way traceability only:** misses orphan tests and requirement-change impact.
- **Omitting non-functional requirements:** leaving performance, security, and recovery out of the RTM.
- **Calculating percentages without scope:** makes cross-team coverage reports incomparable.
- **Letting totals mask critical gaps:** high coverage while high-risk requirements lack evidence.
- **Using Not applicable to skip tests:** lacking approver and rationale.
- **Failing to assign owners:** gaps are logged with no one accountable for closing them.
- **Deleting old evidence on requirement updates:** loses history and auditability.
- **Using one E2E test to claim full criterion coverage:** assertions may not back every claim.

## 18. Traceability and Evidence Checklist

### Requirements and Scope

- [ ] Every in-scope requirement has a stable ID and version.
- [ ] Requirements are clear or split into acceptance criteria.
- [ ] Scope, denominator, and Not applicable rules are agreed upon.
- [ ] Both functional and non-functional requirements are covered.

### Bidirectional Links

- [ ] Each criterion has tests or an appropriate verification method.
- [ ] Each test states a clear requirement, risk, or objective.
- [ ] Test cases link to specific test runs.
- [ ] Test runs link to evidence and related defects.
- [ ] Defects/changes trace back to requirements and regression tests.
- [ ] Orphan requirements, tests, and evidence are reviewed.

### Statuses and Evidence

- [ ] Design status is separated from execution status.
- [ ] Not run, Blocked, Skipped, Error, and Inconclusive are distinct.
- [ ] Evidence records build, environment, timestamp, and source.
- [ ] Evidence backs the exact criterion with strong assertions.
- [ ] Stale or invalid evidence is flagged.
- [ ] Sensitive evidence is protected.

### Coverage and Decisions

- [ ] Design, execution, evidence, and pass coverage are defined separately.
- [ ] Numerators, denominators, and capture timestamps are published.
- [ ] Risk-based coverage is reviewed alongside the critical-gap list.
- [ ] Gaps have owners, actions, and deadlines.
- [ ] Risk acceptance decisions are logged with proper authority.

## Conclusion

Requirements traceability connects what the product must do with test cases, executions, and concrete evidence. To know whether a requirement is verified, separate design status, execution status, and evidence quality; a written test, a passing run, or a stray artifact alone cannot substantiate full requirement verification. Bidirectional traceability uncovers untested requirements, unrun tests, missing or stale evidence, orphan tests, and change impacts. Design, execution, evidence, and pass coverage metrics require clear scopes, numerators, denominators, and rules; overall coverage must be paired with risk analysis and a list of critical gaps. When every gap carries an owner, action, and closure condition, the traceability matrix becomes an operational quality tool supporting evidence-based release decisions.
