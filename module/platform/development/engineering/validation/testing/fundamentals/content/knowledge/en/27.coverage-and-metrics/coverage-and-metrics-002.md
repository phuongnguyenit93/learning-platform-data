# Coverage of Requirements, Business Rules, and Risk Areas

A learning management system includes a class enrollment feature. The team wrote 80 test cases and reported 95% statement coverage. However, after release, a student could still enroll in a full class; a user from another tenant could view the student roster; and the monthly revenue report missed transactions at day boundaries. A high test count and high code coverage do not prove that critical behaviors were checked.

To assess testing thoroughness meaningfully, examine three perspectives:

- **Requirement coverage:** which committed requirements, acceptance criteria, and behaviors have corresponding tests?
- **Business rule coverage:** which conditions, decision branches, limits, states, and invariants have been checked?
- **Risk-area coverage:** which scenarios that could cause significant consequences have been checked to an adequate depth?

These three perspectives are related but do not replace each other. A requirement may be linked to a test that has not run. A rule may have a test for valid cases while missing boundary cases. A risk area may have many technical tests yet lack evidence for the scenario causing the greatest damage.

**Coverage** measures the extent to which something has been examined or checked against a defined model and scope. Coverage always requires a clear denominator: which objects are covered, in which version, at which level, and under which criterion an object counts as covered. A standalone percentage is insufficient to conclude quality.

This lesson belongs to the **Coverage and Metrics** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; learners design test cases, prepare data and environments, choose manual or automated testing, log defects, and evaluate coverage by risk. This lesson guides turning the test basis into a traceable, measurable coverage model for decision-making.

## Learning Objectives

After this lesson, you will be able to:

1. Explain coverage and specify scope, denominator, and coverage calculation criteria.
2. Distinguish requirement coverage, business rule coverage, and risk-area coverage.
3. Build bidirectional links among requirements, rules, risks, test conditions, test cases, and evidence.
4. Translate requirements into verifiable test conditions.
5. Select appropriate test design techniques to cover branches, boundaries, state transitions, and exceptions.
6. Identify risk items by likelihood, impact, and usage context.
7. Calculate requirement coverage, rule coverage, and risk-weighted coverage with transparent denominators.
8. Distinguish designed coverage, executed coverage, and passing coverage.
9. Identify gaps, false coverage, and misleading metrics.
10. Produce coverage reports supporting triage, regression, and release decisions.

## 1. What Is Coverage and What Questions Does It Answer?

Coverage indicates how thoroughly a set of objects has been examined according to chosen criteria. Objects can include:

- Requirements or acceptance criteria.
- Business rules.
- Decision outcomes or branches.
- State transitions.
- Risk scenarios.
- Test conditions or test cases.
- Statements/branches in source code.
- API endpoints, roles/actions, or supported configurations.

Coverage is meaningless without specifying:

1. **Object:** what is being measured?
2. **Scope:** which module, release, feature, version, or environment?
3. **Denominator:** what total number of objects is counted?
4. **Numerator:** what condition makes an object count as covered?
5. **Data source:** test management, requirement repository, execution report, or coverage tool?
6. **Point in time:** at which build/run were metrics aggregated?

For example, “90% coverage” can mean 90% of requirements have tests, 90% of tests have run, 90% of branches executed, or 90% of risk weight has at least one test. These measurements answer different questions.

### 1.1. Coverage Is Not Absolute Proof of Quality

High coverage can coexist with weak tests:

- Tests linked to a requirement only check the status code.
- A rule has happy-path tests but no negative paths.
- A risk item is marked covered because a related test exists, even though the test has not run.
- Tests ran, but assertions fail to catch deviations.
- Hard-to-test requirements were dropped from the denominator without explanation.

Coverage is one lens for finding gaps. Quality also depends on test oracles, data, independence, representativeness, defect-detection power, and how failures are handled.

### 1.2. Coverage Differs from Test Count

One requirement may need one test or many tests. One test can provide evidence for multiple requirements/risks if it genuinely checks those conditions. Thus:

- 100 tests do not mean 100 requirements are covered.
- 1 test can cover multiple conditions, provided it has assertions and evidence for each condition.
- 10 similar tests may cover only a single branch.
- A failed test still proves a condition was executed, though it does not prove the requirement passed.

## 2. Three Primary Coverage Dimensions

| Coverage dimension | Object measured | Core question |
| --- | --- | --- |
| Requirement coverage | Requirements, acceptance criteria | Which commitments have tests? |
| Business rule coverage | Rules, branches, boundaries, states/invariants | Which rules were checked under the necessary conditions? |
| Risk coverage | Risk scenarios, impact, exposure | Which risks were checked and is the evidence strong enough? |

### 2.1. Requirement Coverage

Requirement coverage focuses on what the product must do according to specifications, contracts, or agreements.

Requirement examples:

- An ACTIVE student can enroll in an OPEN class with available seats.
- A student cannot enroll in a full class.
- Someone not in the class cannot view submissions.
- Monthly reports use the organization’s timezone.

A requirement is counted as covered only by defined criteria. You can separate into:

- **Linked/designed:** has linked test conditions or test cases.
- **Executed:** related tests have run on the in-scope build.
- **Passed:** tests ran and matched expected results.
- **Failed:** tests ran, but actual differed from expected.
- **Blocked:** cannot conclude due to environment, dependency, or data.

Do not merge these statuses into a single “covered” label when reports inform decisions.

### 2.2. Business Rule Coverage

Business rule coverage goes deeper than requirement titles. One requirement often contains multiple rules:

- Eligibility conditions.
- Capacity limits.
- Uniqueness rules.
- Precedence rules.
- Calculation formulas.
- State transitions.
- Exceptions and error handling.

For example, “valid class enrollment” may require checking ACTIVE/INACTIVE, OPEN/CLOSED, seats available/full, duplicate/non-duplicate enrollment, deadlines, and retries. A single happy-path test cannot represent all these rules.

### 2.3. Risk-Area Coverage

Risk coverage focuses on what could cause significant consequences if a deviation occurs:

- Incorrect monetary amounts or transactions.
- Exposure of personal data or another tenant’s data.
- Data loss, duplication, or corruption.
- Privilege escalation.
- Disruption of core functionality.
- Missed deadlines or incorrect schedule processing.
- Compliance violations.

Risk coverage does not merely count risks with tests. You must check whether tests exercise the right scenario, conditions, impact, and produce reliable evidence.

## 3. Identifying the Test Basis and Coverage Scope

The test basis is the source of information used to design tests. It can include:

- Business requirements.
- Acceptance criteria.
- User stories.
- API/event contracts.
- Business policies.
- State machines.
- Architecture/design documents.
- Regulatory/control requirements.
- Historical incidents and defects.
- Operational SLOs or risk registers.

### 3.1. Define Scope Before Counting

Before calculating coverage, record:

- Feature/module/release.
- In-scope requirements.
- Out-of-scope requirements and reasons.
- Document version or commit.
- Supported platforms/configurations.
- Test levels included.
- Execution statuses considered.

If requirements are excluded from the denominator, document the reason and approver. Do not quietly drop hard-to-test requirements to inflate percentages.

### 3.2. Break Requirements into Conditions

Requirements are often too broad to attach to a single test. For example:

> Students can submit assignments before the deadline.

This can be split into conditions:

1. The student has permission to submit.
2. The assignment is OPEN.
3. The submission timestamp is within the accepted window.
4. The file meets format and size rules.
5. The submission is stored for the right student and assignment.
6. Retries do not create duplicate records if the contract specifies idempotency.

Each condition needs appropriate expected results and evidence.

### 3.3. Manage Test Basis Changes

Requirements may change while tests are being designed or executed. Track versions and statuses:

- New.
- Modified.
- Superseded.
- Removed from scope.
- Unclear, pending confirmation.

When a requirement changes, analyze affected linked tests, rules, risks, and evidence. Do not retain old coverage as if it still represents the updated requirement.

## 4. Requirement Coverage: Traceability from Requirement to Evidence

### 4.1. Requirement Traceability Matrix (RTM)

An RTM is a table linking requirements to test conditions, test cases, and results. An RTM helps:

- Find requirements lacking tests.
- Find tests without clear basis.
- Identify tests needing re-execution when requirements change.
- Demonstrate check scope in a release.
- Support audits and reviews.

A simple RTM:

| Requirement ID | Test condition | Test case | Execution | Evidence |
| --- | --- | --- | --- | --- |
| REQ-REG-01 | ACTIVE + class OPEN + seats available | REG-01 | PASS | RUN-101 |
| REQ-REG-02 | Full class is rejected | REG-02 | PASS | RUN-102 |
| REQ-REG-03 | Another student cannot view | SEC-04 | NOT RUN | — |
| REQ-REG-04 | Retry with same key creates no duplicate | REG-07 | FAIL | RUN-109 |

In this table, all four requirements have linked tests, yet only two tests PASSED; one has not run and one FAILED. Reporting only “100% requirement coverage” creates a misleading impression.

### 4.2. Bidirectional Linking

From a requirement, you must be able to find tests and evidence. From a test, you must also know which requirement/risk it checks. Bidirectional linking identifies:

- Requirements without tests.
- Tests without a test basis.
- Duplicate or obsolete tests.
- Requirements that changed while tests remain outdated.
- Evidence no longer belonging to the evaluated build.

### 4.3. One Requirement Having Multiple Tests

One requirement may need multiple tests due to:

- Different roles.
- Multiple input states.
- Positive and negative paths.
- Boundary values.
- Multiple platforms or integrations.
- Distinct risks.

You do not need one test case per sentence. Create test conditions that sufficiently distinguish behaviors and risks.

### 4.4. One Test Linking to Multiple Requirements

One E2E order-creation test may provide evidence for order creation, total calculation, and payment reference recording. However, only link a test to a requirement if the test actually has assertions/evidence for that condition. Merely seeing a field in a response does not prove the entire related requirement holds.

## 5. Business Rule Coverage

### 5.1. Enumerate Rules Before Designing Tests

From requirements, extract:

- Input conditions.
- Rejection conditions.
- Formulas and limits.
- Precedence rules.
- Before/after states.
- Actor permissions.
- Side effects.
- Exceptions.
- Invariants that must always hold.

Write rules as testable statements rather than just feature names.

### 5.2. Decision Table Coverage

When outcomes depend on multiple conditions, a decision table clarifies combinations:

| Student ACTIVE | Class OPEN | Seats available | Already enrolled | Expected |
| --- | --- | --- | --- | --- |
| Yes | Yes | Yes | No | Allow enrollment |
| No | Yes | Yes | No | Reject |
| Yes | No | Yes | No | Reject |
| Yes | Yes | No | No | Reject |
| Yes | Yes | Yes | Yes | Reject or return prior operation per contract |

The table must be completed per actual rules. Do not assume all combinations are independent; precedence rules may render some branches unreachable.

### 5.3. Equivalence Partitioning

Divide inputs into equivalence classes expected to behave alike:

- Valid quantity.
- Zero or negative quantity.
- Quantity exceeding the limit.
- Authorized role.
- Unauthorized role.
- Valid token.
- Expired token.

Pick representatives from each partition, then add boundaries and high-risk cases. A representative test covers a partition only when the assumption of equivalent behavior is grounded.

### 5.4. Boundary Value Analysis

Defects cluster at boundaries:

- 0, 1, max-1, max, max+1.
- Before, at, and after the deadline.
- File size just below, equal to, and above the limit.
- Minimum/maximum monetary amounts.
- First page/last page.
- Month-end dates, leap years.

Coverage for boundary rules should specify the tested boundary points, not merely say “field tested.”

### 5.5. State Transition Coverage

For entities with a state machine, list:

- Valid states.
- Allowed transitions.
- Forbidden transitions.
- Repeated transitions.
- Timeout/retry transitions.
- Final states and side effects.

Submission example:

~~~text
DRAFT -> SUBMITTED -> UNDER_REVIEW -> GRADED
   |          |
   +-> DELETED (if policy allows)
              +-> RESUBMITTED (if before deadline)
~~~

The diagram is illustrative. Actual state machines must follow approved business logic. You can separately measure state coverage (states visited), transition coverage (transitions executed), and transition-pair coverage (consecutive transition pairs).

### 5.6. Invariant Coverage

An invariant is a condition that must always hold, for example:

- A student/class pair has at most one CONFIRMED registration.
- Total refunds do not exceed total payments.
- Occupancy never exceeds capacity.
- Unauthorized users cannot read data.
- Line items and fees sum to the order total.

Design tests for invariants across multiple operations, retries, concurrency, and failure recovery where appropriate. A single happy-path test may be insufficient to prove an invariant.

### 5.7. Negative and Exception Coverage

Rule coverage must also check invalid conditions:

- Missing required fields.
- Wrong data types.
- Out-of-range values.
- Denied permissions.
- Dependency timeouts.
- State disallowing transition.
- Non-existent referenced data.

Verify both response/error codes and the absence of unwanted side effects.

## 6. Risk-Area Coverage

### 6.1. Risk-Based Testing

Risk-based testing prioritizes effort by failure likelihood and consequence. A simple model:

Risk score = Likelihood × Impact.

Ordinal scales, such as 1–5 for likelihood and impact, can be used. Scores establish relative ordering rather than exact probabilities. Organizations may incorporate detectability, exposure, regulatory sensitivity, or business criticality.

### 6.2. Identifying Risk Items

Each risk item should describe:

- What could go wrong?
- Which conditions can trigger it?
- What are the consequences for whom or which data?
- How can it be detected?
- What mitigations exist?
- Which tests provide evidence?

Example:

| Risk ID | Failure scenario | Impact | Likelihood | Testing priority |
| --- | --- | --- | --- | --- |
| R-01 | Two concurrent requests exceed capacity | High | Medium | High |
| R-02 | Cross-tenant user reads a submission | Very high | Low | High |
| R-03 | Retry creates duplicate payment/registration | High | Medium | High |
| R-04 | Typo in UI label | Low | Medium | Low |
| R-05 | Monthly report wrong due to timezone | High | Medium | High |

Final priority must follow risk policy. A low-likelihood event still requires high priority if impact is severe.

### 6.3. Common Risk Areas

- **Security/authorization:** privilege escalation, cross-tenant access, secret exposure.
- **Data integrity:** data loss, duplication, broken links, or overwrites.
- **Financial:** miscalculated pricing, duplicate charges/refunds, wrong currency.
- **Availability/performance:** overload, timeouts, queue backlogs.
- **Time-dependent behavior:** deadlines, expirations, timezones, schedules.
- **Privacy/compliance:** storage, retention, audit, consent.
- **Core workflows:** enrollment, payment, submission, grading.
- **Compatibility/accessibility:** excluded platforms or user groups.

Do not rely on a fixed checklist for every product. Derive risks from how the product is used and real consequences.

### 6.4. Risk Scenarios Need Concrete Tests

A risk like “high security risk” is too vague. Write it as a scenario:

> When a student in tenant A changes the submission ID in the URL to a submission ID belonging to tenant B, the API returns no content, file, or metadata of submission B and causes no successful-access side effects.

This scenario specifies actor, condition, action, and expected outcome, enabling concrete test cases and evidence.

## 7. Combining Requirements, Rules, and Risks

The three coverage dimensions should be linked rather than reported in isolation.

| Requirement | Business rule | Risk | Test condition |
| --- | --- | --- | --- |
| REQ-REG-01 Class enrollment | ACTIVE + OPEN + seats available | R-01 capacity overflow | Enroll when exactly one seat remains |
| REQ-REG-02 No duplicate enrollment | Unique student/class | R-03 duplicate after retry | Retry with same idempotency key |
| REQ-SEC-01 Access restriction | Actor must belong to class | R-02 cross-tenant data leak | Switch resource ID to another tenant |
| REQ-REPORT-04 Monthly report | [start,end) range in org timezone | R-05 missed/duplicate transactions | Records at both month boundaries |

One test condition can map to multiple dimensions:

- It satisfies an acceptance criterion.
- It exercises a business rule.
- It mitigates a risk.

However, keep links distinct. Do not infer a risk is covered solely because a requirement has a test, or infer a rule is covered merely because a code branch ran.

### 7.1. Traceability Graph

Relationships are typically many-to-many:

~~~text
Requirement ---- Test condition ---- Test case ---- Execution ---- Evidence
      |                 |                 |
      v                 v                 v
Business rule -------- Risk scenario ---- Risk control
~~~

Each node has an ID/version; each link has a rationale. When requirements or risks change, the graph identifies which tests and evidence require review.

## 8. Defining Coverage Statuses

A clear model distinguishes statuses:

| Status | Meaning | Counted as executed? |
| --- | --- | --- |
| Not mapped | No linked test yet | No |
| Designed | Test condition/case exists | No |
| Ready | Tests and fixtures ready to run | No |
| Executed | Test has run with a result | Yes |
| Passed | Test ran and met expected | Yes |
| Failed | Test ran, actual failed expected | Yes |
| Blocked | Incomplete due to dependency/setup | Should not count as fully executed |
| Not applicable | Excluded from scope with approved reason | Tracked separately |
| Obsolete | Requirement/test superseded | Excluded from current scope |

### 8.1. Design Coverage

Percentage of in-scope requirements with at least one linked test condition out of total in-scope requirements.

### 8.2. Execution Coverage

Percentage of in-scope requirements with at least one executed related test out of total in-scope requirements. If a requirement requires multiple mandatory conditions, define clearly whether one running test suffices for executed or the full minimum set must complete.

### 8.3. Passing Coverage

Percentage of in-scope requirements whose mandatory tests have run and passed out of total in-scope requirements. Can be calculated per requirement or per condition; state the unit clearly.

Do not label a requirement with a FAIL test as “passed covered.” It was executed and produced failure evidence, but did not meet expected behavior.

### 8.4. Blocked and Not Applicable

Blocked must be displayed separately because it is an evidence gap. Not applicable may be excluded from the denominator only with a reason, scope, and approver. Do not use N/A to hide unfinished tests.

## 9. Coverage Formulas and Interpretation

### 9.1. Requirement Design Coverage

Requirement design coverage:

Coverage = (In-scope requirements with linked tests / Total in-scope requirements) × 100%.

Example: 20 in-scope requirements, 18 have linked test conditions:

18 / 20 × 100% = 90%.

This number only states that 90% of requirements have test designs. It does not say tests have run or PASSED.

### 9.2. Requirement Execution Coverage

Execution coverage = (Requirements with mandatory tests executed / Total in-scope requirements) × 100%.

If 16/20 requirements had their tests executed, execution coverage is 80%. A blocked test should not count as fully executed.

### 9.3. Requirement Passing Coverage

Passing coverage = (Requirements with mandatory test suite PASS / Total in-scope requirements) × 100%.

If 14/20 requirements have their mandatory tests PASS, passing coverage is 70%. Requirements with FAIL tests must still be shown separately as critical release information.

### 9.4. Business Rule Coverage

Can be measured per rule or per rule outcome/condition. For example:

- Rule-level: rules with tests / total in-scope rules.
- Outcome-level: executed outcomes / total outcomes to check.
- Boundary-level: mandatory boundaries checked / total identified boundaries.

Do not merge these three into a single figure if their denominators differ.

### 9.5. Risk-Weighted Coverage

Assign weights to each risk per policy, for example:

- Critical: 5.
- High: 4.
- Medium: 2.
- Low: 1.

Risk-weighted execution coverage:

Total weight of risk items with execution test evidence / Total weight of in-scope risk items × 100%.

Risk-weighted passing coverage:

Total weight of risk items whose mandatory control tests PASS / Total weight of in-scope risk items × 100%.

Weights are a prioritization convention, not failure probabilities. Reports must state how weights are assigned and the criterion for a risk to count as covered.

### 9.6. Risk-Weighted Coverage Calculation Example

Suppose there are five risks:

| Risk | Weight | Execution evidence |
| --- | ---: | --- |
| R-01 capacity overflow | 5 | Executed |
| R-02 tenant data leak | 5 | Executed |
| R-03 duplicate transaction | 4 | Not run |
| R-04 wrong timezone report | 3 | Executed |
| R-05 minor display bug | 1 | Executed |

Total weight = 5 + 5 + 4 + 3 + 1 = 18.

Executed weight = 5 + 5 + 3 + 1 = 14.

Execution risk coverage = 14 / 18 × 100% ≈ 77.8%.

If R-02 ran and FAILED, R-02 remains in execution coverage, but does not count toward passing risk coverage. Suppose R-01, R-04, and R-05 PASSED; passing weight is 5 + 3 + 1 = 9; passing risk coverage = 9/18 = 50%.

This shows why both execution and passing must be reported. Reporting only 77.8% could obscure that a very high risk failed.

## 10. How Does Code Coverage Relate?

Code coverage measures which source code was executed by tests. Common forms:

- Statement coverage: statements executed.
- Branch coverage: decision branches traversed.
- Condition coverage: each Boolean condition took needed values.
- Function/method coverage: functions or methods called.
- Path coverage: paths through branches; path counts can grow very quickly.

Code coverage helps find unexecuted code, but does not prove requirements or risks were properly checked.

Example:

~~~python
def can_enroll(student, course):
    if student.active and course.open:
        return course.used_seats < course.capacity
    return False
~~~

Tests may execute every statement yet still miss cases:

- Class has exactly one seat left.
- Two concurrent requests compete for the last seat.
- An ACTIVE student belongs to a disallowed tenant.
- The course closes between the check and data write.

Therefore, treat code coverage as a complementary signal to requirement/rule/risk coverage. Do not use statement coverage in place of business evidence.

## 11. Finding Coverage Gaps

### 11.1. Requirements Without Tests

This is a direct traceability gap. Determine:

- Was the requirement overlooked?
- Is the requirement too broad or vague?
- Is an appropriate test level missing?
- Is the requirement no longer in scope?

Assign an owner and deadline, or document a risk-acceptance decision.

### 11.2. Tests Exist but Have Not Executed

Possible reasons:

- Missing environment or fixtures.
- Test is quarantined.
- Pipeline does not run the test.
- Dependency unavailable.
- Lack of time or owner.

This is an evidence gap. Do not count written-but-unrun tests as verified.

### 11.3. Tests PASS but Rules Still Lack Outcomes

For example, the capacity rule has a test for an open-seat class, yet no test at exact capacity, full class, or concurrency. A passing test for one case does not cover every outcome.

### 11.4. High Risks Only Have Weak Tests

For example, an authorization risk checked only by hiding a UI button. Users can still call the API directly. API/server-side authorization tests verifying no data is returned are required.

### 11.5. Tests Lack Independent Oracles

If expected values are generated by the same logic under test, the test can repeat the defect. Independent expected results, invariants, approved golden data, or authoritative reference sources are needed.

### 11.6. Redundant Coverage

Multiple tests can repeat the same happy path without expanding scope. Group by condition/outcome/risk, not just test case count.

## 12. Change-Based Coverage Analysis

Coverage must be tied to versions. When requirements, code, or dependencies change:

1. Identify affected requirements/rules/risks.
2. Locate linked test conditions and test cases.
3. Verify whether tests still match the new contract.
4. Identify tests needing redesign or addition.
5. Select regression tests by risk and dependency.
6. Run tests on the target build.
7. Save evidence and update the coverage snapshot.

### 12.1. Impact Analysis

A change to the capacity rule may impact:

- Class enrollment.
- Waitlist.
- Unenrollment.
- Seat count reporting.
- Concurrency.
- API and UI displaying capacity.

Do not run only tests for the edited file. Follow dependencies and related business rules.

### 12.2. Release-Level Coverage

A coverage snapshot should record:

- Release/build ID.
- Requirement baseline/version.
- Risk register version.
- Test suite version.
- Environment.
- Execution run IDs.
- Aggregation timestamp.
- Blocked/excluded items and reasons.

Without snapshots, coverage reports across two releases may use different denominators and cannot be compared directly.

## 13. Designing Coverage Dashboards and Reports

A useful report should answer:

- What scope is being evaluated?
- How many requirements/rules/risks are in scope?
- How many have tests?
- How many have run?
- How many are PASS, FAIL, BLOCKED, or NOT RUN?
- Which high risks lack evidence or are not PASS?
- Which gaps must be addressed before release?
- From which build and runs were the metrics gathered?

### 13.1. Sample Summary Table

| Dimension | In-scope | Designed | Executed | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Requirement | 20 | 18 | 16 | 14 | 2 | 1 |
| Business rule | 32 | 27 | 23 | 20 | 3 | 2 |
| Risk item | 12 | 11 | 9 | 7 | 2 | 1 |

Columns may not sum to the in-scope total because an item can have multiple tests or statuses may be aggregated at the item level. Calculation definitions must accompany the dashboard.

### 13.2. Display Risk Gaps Separately

Do not let module averages mask a critical risk. Reports should include a dedicated list of:

- Critical/high risks without tests.
- Critical/high risks not yet run.
- Critical/high risks currently FAILING.
- Critical/high risks BLOCKED.
- Accepted or waived risks, with approver and rationale.

### 13.3. Trends Over Time

Comparing coverage across releases requires consistent:

- Taxonomy and coverage definitions.
- Weighting calculations.
- Comparable requirement/risk scope.
- Test status semantics.

If the denominator changes, explain the change instead of plotting a trend line as if directly comparable.

## 14. Common Mistakes When Measuring Coverage

| Mistake | Why it misleads | Remediation |
| --- | --- | --- |
| Reporting a single overall percentage | Unclear what object is measured | Report by dimension and denominator |
| Treating written tests as executed tests | Missing execution evidence | Separate designed/executed/passed |
| Treating a FAIL test as a passing requirement | Confuses execution with meeting expected | Report failed coverage separately |
| Linking one test to every requirement | Traceability loses meaning | Link only with specific assertions/evidence |
| Using code coverage as business coverage | Executed code does not prove rule correctness | Combine code, requirement, rule, risk |
| Dropping hard requirements from denominator | Artificially inflates percentages | Record scope/exclusions and approvals |
| Counting tests instead of conditions | Duplicate tests still yield low coverage | Measure outcomes, boundaries, transitions, and risks |
| Risk weights without policy | Arbitrary numbers | Publish scoring method and owner |
| Not updating after changes | Stale report | Version test basis and snapshots |
| Looking only at averages | Hides failing critical risks | Display gaps by risk |
| Treating BLOCKED as PASS or EXECUTED | Lacks evidence | Track blocked separately |
| Not checking oracles | Tests may confirm wrong results | Review expected results and independent evidence |

## 15. End-to-End Example: Class Enrollment Coverage

### 15.1. Scope and Requirements

Suppose the class enrollment feature has these requirements:

- REQ-01: ACTIVE student enrolls in OPEN class with seats available.
- REQ-02: Disallow enrollment when class is full.
- REQ-03: Do not create duplicate CONFIRMED registrations for the same student/class.
- REQ-04: Non-members cannot view the student roster.
- REQ-05: Capacity report reflects accurate enrollment counts.

### 15.2. Rules and Risks

| Rule ID | Rule | Related risk |
| --- | --- | --- |
| BR-01 | Actor must be ACTIVE | R-06 unauthorized enrollment |
| BR-02 | Course must be OPEN | R-07 enrollment in closed class |
| BR-03 | Used seats less than capacity | R-01 capacity overflow |
| BR-04 | Unique student/course | R-03 duplicate |
| BR-05 | Only members may view roster | R-02 data leak |
| BR-06 | Report uses accurate registration state | R-08 wrong metrics |

### 15.3. Test Conditions and Evidence

| Test ID | Condition | Requirement/rule | Risk | Required evidence |
| --- | --- | --- | --- | --- |
| REG-01 | ACTIVE + OPEN + seats available | REQ-01, BR-01/02/03 | R-01 | Response and registration record |
| REG-02 | Class just reached capacity | REQ-02, BR-03 | R-01 | No new registration, capacity not exceeded |
| REG-03 | Two requests compete for last seat | REQ-02, BR-03 | R-01 | Only one request succeeds |
| REG-04 | Retry with same idempotency key | REQ-03, BR-04 | R-03 | One record and one event |
| SEC-01 | Non-member accesses roster | REQ-04, BR-05 | R-02 | Denied response, no body leak |
| REP-01 | Report by registration state | REQ-05, BR-06 | R-08 | Query/result reconciled against fixture |

### 15.4. Coverage Assessment

Suppose:

- All 5 requirements have linked tests.
- 4 requirements have executed all mandatory tests.
- 3 requirements have all mandatory tests PASS.
- REQ-03 has a FAIL retry test.
- REQ-04 ran and PASSED.
- REQ-05 is BLOCKED because the reporting dataset is not ready.

Conclusion:

- Requirement design coverage: 5/5 = 100%.
- Requirement execution coverage: 4/5 = 80%.
- Requirement passing coverage: 3/5 = 60%.

Reporting only “100% coverage” might lead readers to think the feature is ready. Accurate reporting must show duplicate registration is FAILING and capacity reporting is BLOCKED.

### 15.5. Action Priority

R-02 data leakage has very high impact; R-03 duplicate records and R-01 capacity overflow also have significant consequences. Even if overall coverage is 80%, the release decision must inspect each risk item. A critical risk that has not PASSED can be a release blocker per policy.

## 16. Practice Exercise: Building a Coverage Matrix

A submission system has these rules:

1. Only ACTIVE students can submit.
2. Assignment must be OPEN.
3. Submit before or at the deadline per policy.
4. File must be of allowed type and within size limit.
5. Retrying with the same operation key does not create duplicate submissions.
6. Other students cannot view submission content.

Initial risk register:

| Risk | Weight |
| --- | ---: |
| R-01 Unauthorized submission | 5 |
| R-02 Late submission after deadline | 3 |
| R-03 Malicious/invalid file accepted | 5 |
| R-04 Duplicate submission created | 4 |
| R-05 Submission content leaked | 5 |

Existing tests:

- T-01: ACTIVE student submits valid PDF before deadline – PASS.
- T-02: INACTIVE student submits – PASS.
- T-03: File larger than limit – PASS.
- T-04: Retry with same operation key – FAIL, creates two records.
- T-05: Another student opens submission URL – NOT RUN.

### Questions

1. Link each test to its requirement/rule/risk.
2. Which rules/outcomes lack tests?
3. Calculate requirement design coverage if there are 6 rules and 5 rules have at least one test.
4. Calculate execution coverage if 4/6 rules have mandatory tests executed.
5. Calculate risk-weighted execution coverage if R-01, R-02, R-03, and R-04 have execution evidence while R-05 has not run.
6. Which risks must be addressed before release?
7. Why is T-04 not counted in passing coverage?

### Guided Solution

**1. Links:**

- T-01: ACTIVE rule, assignment OPEN, deadline, valid file; risks of successful submission and proper storage.
- T-02: ACTIVE rule; R-01.
- T-03: file size rule; R-03.
- T-04: idempotency/uniqueness rule; R-04.
- T-05: authorization rule; R-05.

T-05 has not run, so it has design/traceability but no execution evidence.

**2. Gaps:** tests are needed for CLOSED assignment, at-deadline and after-deadline submission, disallowed file types, exact size boundary, API/server-side access control, and related states/side effects. Depending on the test basis, six rules may require more than six conditions.

**3. Requirement design coverage:** 5/6 × 100% ≈ 83.3%.

**4. Execution coverage:** 4/6 × 100% ≈ 66.7%.

**5. Risk-weighted execution coverage:** total weight = 5 + 3 + 5 + 4 + 5 = 22. Executed weight = 5 + 3 + 5 + 4 = 17. Coverage = 17/22 × 100% ≈ 77.3%.

**6. Priorities:** R-01, R-03, and R-05 carry weight 5; R-04 is currently FAILING with weight 4. All must be evaluated per policy. Specifically, the duplicate defect has failure evidence and R-05 has not run, leaving a security gap; do not rely solely on the aggregate percentage for a release decision.

**7. T-04:** the test executed, but actual did not match expected. It belongs to execution coverage and failed coverage, not passing coverage.

## 17. Checklist for Building and Reading Coverage Reports

### Scope and Test Basis

- [ ] Do requirements, rules, and risks have IDs/versions?
- [ ] Are in-scope and out-of-scope defined with reasons?
- [ ] Are test basis and release/build snapshots clear?
- [ ] Have requirements been split into verifiable conditions?

### Traceability

- [ ] Are requirements linked to test conditions/cases?
- [ ] Are tests linked back to requirements/rules/risks?
- [ ] Does each link have corresponding assertions or evidence?
- [ ] Are tests without basis and requirements without tests identified?
- [ ] Do requirement changes trigger impact analysis?

### Rules and Risks

- [ ] Have positive, negative, and boundary conditions been considered?
- [ ] Do critical decision outcomes and state transitions have tests?
- [ ] Are invariants and side effects checked?
- [ ] Do risk scenarios describe actor, trigger, and impact?
- [ ] Do risk weights have policy and owner?
- [ ] Are critical/high risks that are untested, unrun, or FAILING shown separately?

### Metrics and Interpretation

- [ ] Are denominator and numerator defined?
- [ ] Are design, execution, and passing coverage separated?
- [ ] Are failed and blocked excluded from PASS?
- [ ] Does Not applicable have justification and approval?
- [ ] Is code coverage not substituted for business coverage?
- [ ] Does the snapshot include build, requirement version, test run, and timestamp?

### Decisions

- [ ] Do coverage gaps have owners and actions?
- [ ] Do untested risks have mitigations or formal acceptance?
- [ ] Does the release decision examine failures and blocks on high risks?
- [ ] Does the report state limitations and assumptions?

**Key Takeaways:** requirement coverage shows which commitments have tests; rule coverage shows which branches, limits, states, and invariants have been checked; risk coverage shows which major consequences have evidence. Always publish scope, denominator, and calculation criteria. Separate design, execution, and PASS outcomes; display FAIL/BLOCKED and high risks separately. Use bidirectional traceability to find gaps and analyze change impact. Coverage is an evidence-based decision-support tool, not a guarantee that the product has no remaining defects.
