# Traceability Matrix and How to Detect Untested Requirements

## Learning Objectives

After this lesson, you will be able to build a traceability matrix between requirements, acceptance criteria, and test cases; read the matrix in both directions to find untested requirements and tests lacking clear origin; distinguish design links from execution evidence; calculate and interpret coverage metrics; prioritize gaps by risk; and maintain traceability when requirements, tests, or release versions change.

## 1. Why a traceability matrix is needed

A test suite can run green yet still miss a critical business rule. Conversely, a requirement list can be complete yet lack evidence showing each requirement was tested. A traceability matrix bridges both sides:

- Which test cases verify which requirements?
- Which acceptance criteria still lack tests?
- Which test cases are not linked to any requirement or risk?
- Are tests designed, ready to run, or already executed?
- Which results prove requirements in the current baseline?
- When requirements change, which tests need review or re-execution?

In test design, the goal is not to create as many links as possible. Each link must be meaningful: the test case must directly verify an outcome, condition, or rule described in the requirement.

A traceability matrix supports:
- Detecting forgotten requirements before release.
- Evaluating coverage by scope and risk level.
- Performing impact analysis when requirements change.
- Selecting appropriate regression tests.
- Explaining test evidence for reviews, audits, and acceptance.
- Identifying redundant, obsolete, or purposeless tests.

A matrix only reflects the quality of the traceability model and recorded evidence. A requirement with a linked test may still be inadequately verified if the test is wrong, assertions are weak, or data fails to represent the rule.

## 2. Concepts to distinguish

### 2.1. Requirement and acceptance criterion

A **requirement** describes a capability, constraint, or property the system must satisfy. Each requirement should have a stable identifier, clear content, source, version, approval status, and priority or risk level.

An **acceptance criterion (AC)** specifies the concrete conditions to determine whether a requirement has been met. One requirement can have multiple acceptance criteria.

Example:

- REQ-ORDER-02: The system calculates order total accurately.
  - AC-ORDER-02A: Merchandise subtotal equals the sum of line item amounts.
  - AC-ORDER-02B: Shipping fee is added according to the delivery option.
  - AC-ORDER-02C: Valid discount codes are deducted according to published rules and limits.

If you only link REQ-ORDER-02 to a test checking merchandise subtotal, a requirement-level matrix might look covered. Yet the two criteria for shipping fees and discounts remain untested. Therefore, trace down to the acceptance criterion level whenever a requirement contains multiple independent rules.

### 2.2. Test case and test execution

A **test case** is the test design: preconditions, data, steps, expected result, and requirement links. A test case can be executed manually or automatically.

A **test execution** is one run of a test case in a specific environment, build, and baseline. Execution records timestamp, executing person or pipeline, outcome, logs, and related evidence.

Do not conflate the two states:
- Having a test case means a test design exists.
- Having an execution means the test was run.
- An execution PASS means that run satisfied the designed assertions.
- PASS does not automatically prove the test is strong enough to cover the full intent of the requirement.

### 2.3. Traceability matrix

A Requirements Traceability Matrix (RTM) is a table or data structure showing relationships between requirements and testing artifacts.

Typical columns include:
- Requirement ID and version.
- Acceptance Criterion ID.
- Short description.
- Test Case ID.
- Test level.
- Test type or design technique.
- Risk level.
- Test design status.
- Execution result for the baseline.
- Link to test, report, or evidence.

The matrix can live in a spreadsheet, test management tool, issue tracker, or database. Storage format matters less than stable IDs, clear relationships, and up-to-date data.

## 3. Bidirectional traceability

Traceability must be readable from requirements to tests and from tests back to requirements.

**Forward direction: which tests protect a requirement?**

~~~mermaid
flowchart LR
    R["Requirement"] --> A["Acceptance Criteria"]
    A --> T["Test Cases"]
    T --> E["Test Executions"]
    E --> B["Build, logs, and evidence"]
~~~

- **Forward traceability:** goes from requirement/AC to test case, execution, and result. Used to find requirements lacking tests or execution evidence.
- **Backward traceability:** goes from test case back to requirement, AC, risk, or defect. Used to clarify a test's purpose, assess change impact, and find tests no longer needed.

Models can be many-to-many:
- One AC may need multiple test cases: happy-path tests, error tests, boundary checks, access control, or multi-level verification.
- One test case can check multiple related ACs, though grouping should happen only when they belong to the same behavior and outcomes are independently verifiable.
- One requirement can split into multiple ACs, each with its own set of tests.

Avoid overly large test cases verifying many unrelated rules. When a test fails, readers need to pinpoint which criterion failed.

## 4. Standardizing requirements before building the matrix

A good matrix starts with testable requirements. Before creating links, check:

1. **Stable identifiers:** e.g., REQ-ORDER-03, AC-ORDER-03B. Never use line numbers or document positions as IDs.
2. **Concrete content:** avoid statements like "system processes fast" or "user-friendly UI" without metrics or conditions.
3. **Observable outcomes:** describe outputs, states, limits, or behaviors to verify.
4. **Scope and conditions:** specify roles, data, states, and exceptions.
5. **Acceptance criteria:** break large requirements into small, testable rules.
6. **Status and version:** distinguish draft, approved, changed, deprecated, and applicable baseline.
7. **Determinable testability:** if not yet testable, document the reason, owner, and action needed to clarify.

For example, the requirement "orders must be created fast" is insufficient for test design. Agree on:
- From which point to which point is time measured?
- Which percentile or threshold applies?
- What load level and data size apply?
- What are the measurement environment and repetition count?

Once conditions are defined, create measurable ACs and link them to performance tests.

## 5. Matrix structure at requirement and acceptance criterion levels

Suppose an ordering system has these requirements:

| Requirement / AC | Rule to prove | Linked test cases | Design status | Baseline result |
|---|---|---|---|---|
| AC-ORDER-01A | Valid customer can create an order | TC-ORD-001, TC-ORD-002 | READY | PASS |
| AC-ORDER-02A | Merchandise subtotal calculates accurately | TC-ORD-003 | READY | PASS |
| AC-ORDER-02B | Shipping fee is added accurately | TC-ORD-004 | READY | PASS |
| AC-ORDER-03A | Insufficient stock rejects order placement | — | No test yet | — |
| AC-ORDER-03B | Rejected order does not capture payment | — | No test yet | — |
| AC-ORDER-04A | Re-sending same idempotency key creates no duplicate order | TC-ORD-005 | READY | Not run |
| AC-ORDER-05A | Only order owner can view order details | TC-ORD-006, TC-ORD-007 | READY | One test FAIL |

How to read:
- AC-ORDER-03A and AC-ORDER-03B have no test cases. This is a clear design gap.
- AC-ORDER-04A has a READY test case but no execution in the baseline. This is an execution evidence gap.
- AC-ORDER-05A has tests, one of which failed. This is an issue to investigate, not a missing-test requirement.
- Other ACs have tests with PASS results in the baseline, though test content still needs review to confirm rule representation.

A requirement-level matrix can roll ACs into one row for management reporting. However, underlying data should keep individual AC IDs so a single link does not hide untested criteria.

## 6. Designing meaningful links

Each requirement–test link should contain enough information for a reviewer to understand why the test proves the requirement.

You can store:
- Requirement ID and version.
- Acceptance Criterion ID.
- Test Case ID and version.
- Relationship type, e.g., `verifies` or `covers`.
- Link status: `current`, `needs_review`, `obsolete`.
- Creator or reviewer.
- Latest review date.
- Notes on the tested scope.

### 6.1. Distinguishing test relationships

| Relationship | Meaning | Counts as direct coverage? |
|---|---|---|
| Verifies | Test verifies the outcome or condition of the AC | Yes |
| Covers | Scenario covers a specified portion of the AC | Yes, if that portion is defined |
| Derived from | Test was designed from the requirement | Insufficient without verifying assertions |
| Depends on | Test requires another condition or component to run | Does not create coverage itself |
| Regression for | Test protects behavior tied to a fixed defect | Yes, if also linked to the matching AC |
| Mitigates risk | Test verifies a risk control measure | Counts for corresponding AC/risk only with evidence |

Do not count `derived from` or `depends on` links as `verifies` evidence. A test may require data from another requirement without actually verifying that requirement.

### 6.2. Reviewing the quality of each link

Before marking a link `current`, ask:
- Does the test check the exact condition or outcome in the AC?
- Does the expected result stem from an approved requirement or rule?
- Does the test establish the required data and state?
- Are there assertions for both expected outcomes and forbidden side effects?
- Does the test verify the entire AC or only part of it?
- Does the test still align with the current requirement version?

If only part of an AC is checked, link to that part or split the AC smaller. Do not attach an entire AC to a test simply because the test name resembles the requirement name.

## 7. Detecting untested requirements

This is a primary purpose of forward traceability. Filter requirements within the current baseline scope, then find ACs lacking `current` links to valid test cases.

A manual workflow in a spreadsheet:

1. Filter requirements with `Approved` status belonging to the target release/baseline.
2. Exclude requirements confirmed `Not Applicable`, but only with rationale and approver.
3. Display each Acceptance Criterion as its own row.
4. Count Test Case IDs with `current` links.
5. Filter rows where count equals 0.
6. Prioritize by risk, impact, and deadline.
7. Assign an owner to create tests, clarify the requirement, or record a controlled exception.

Do not filter by "implemented" status on requirements and skip approved requirements not yet built. Requirements in release scope still require testability and evidence tracking.

### 7.1. Gap statuses to distinguish

| Detected status | Meaning | Next action |
|---|---|---|
| No link | AC is not linked to any test case | Design test or clarify AC |
| Draft only | Draft test exists but is unreviewed | Complete and review test |
| Not ready | Test linked but not ready to execute | Add data, environment, or automation |
| Not executed | Test ready but not run in baseline | Include in test run |
| Blocked | Cannot run due to dependency or environment | Resolve blocker, assess residual risk |
| Failed | Test ran but outcome failed | Investigate defect or requirement mismatch |
| Stale link | Requirement/test version changed, link unreviewed | Run impact analysis and re-confirm |
| Not applicable | Approved rationale exists not to test | Save rationale, scope, and approver |

These statuses must not be collapsed into a single "covered" cell. A requirement with a draft test is different from a requirement with a PASS test run on the exact build.

### 7.2. Filter detection example

Suppose a table has columns AC ID, Test Case IDs, Test Design Status, Baseline Result, and Risk. Filter:

- Test Case IDs empty → requirement lacks test link.
- Test Design Status = DRAFT → design exists but unreviewed.
- Test Design Status = READY and Baseline Result empty → lacks execution evidence.
- Baseline Result = FAIL → failure evidence exists.
- Link Status = NEEDS_REVIEW → change needs confirmation.

Maintain a separate gap list with owner, due date, risk, and handling decision. Do not merely edit blank matrix cells without updating the underlying test case source data.

## 8. Finding test cases without linked requirements

Backward traceability finds test cases lacking a requirement, AC, risk, or defect as their source.

Possible cases include:
- Legacy tests left over after features were removed.
- Tests created to investigate a defect without being linked.
- Technical or non-functional tests sourced from standards, policies, or a separate risk register.
- Duplicate tests or tests with unclear scope.
- Requirements deleted or re-IDed while links remained un-updated.

Do not automatically delete every test lacking a requirement. Some tests serve valid purposes whose traceability source is a security standard, SLA, architecture constraint, or operational risk. Attach the proper source and document exceptions clearly.

Every active test case should answer: which behavior, requirement, risk, or defect does this test protect? If unanswerable, review the test's value.

## 9. Data model for traceability

When managing many requirements and test cases, many-to-many relationships should be stored in a dedicated link table rather than concatenating ID strings in a spreadsheet cell.

Conceptual model:

~~~mermaid
erDiagram
    REQUIREMENT ||--o{ ACCEPTANCE_CRITERION : contains
    ACCEPTANCE_CRITERION ||--o{ TRACE_LINK : maps
    TEST_CASE ||--o{ TRACE_LINK : verifies
    TEST_CASE ||--o{ TEST_EXECUTION : runs
    RELEASE_BASELINE ||--o{ REQUIREMENT : scopes
    RELEASE_BASELINE ||--o{ TEST_EXECUTION : records
~~~

Core tables:

| Table | Typical fields | Purpose |
|---|---|---|
| requirements | requirement_id, version, title, status, baseline_id, risk | Manage requirements |
| acceptance_criteria | criterion_id, requirement_id, requirement_version, version, statement, testability | Store testable criteria per requirement version |
| test_cases | test_case_id, version, title, status, level, method | Manage test cases |
| trace_links | criterion_id, criterion_version, test_case_id, test_case_version, relation_type, link_status, reviewed_at | Manage links matching versions on both ends |
| test_executions | execution_id, test_case_id, test_case_version, baseline_id, build_id, result, executed_at | Store execution evidence |

Defect, risk, component, environment, and test suite tables can be added for deeper impact analysis or reporting.

Preserve version history whenever a requirement changes. Do not overwrite old text and leave test links looking as if they still verify the new version. A link must show which version it was reviewed against.

## 10. Querying for Acceptance Criteria without tests

The SQL example below assumes tables normalized as described above. The query retrieves ACs belonging to Approved requirements in the selected baseline that lack `CURRENT` coverage links (`VERIFIES` or `COVERS`) to non-retired test cases. `DEPENDS_ON` or `DERIVED_FROM` links are not counted as direct coverage evidence.

~~~sql
SELECT
    ac.criterion_id,
    ac.requirement_id,
    ac.statement
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
LEFT JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
LEFT JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status <> 'RETIRED'
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
GROUP BY
    ac.criterion_id,
    ac.requirement_id,
    ac.statement
HAVING COUNT(DISTINCT tc.test_case_id) = 0;
~~~

The output lists ACs with no active test cases. If an AC has a test in `DRAFT` status, this query still treats it as having a design link; report readiness separately to avoid confusing drafts with runnable tests.

To find ACs lacking `READY` tests, use the same model and count `READY` test cases specifically:

~~~sql
SELECT
    ac.criterion_id,
    ac.requirement_id,
    COUNT(DISTINCT tc.test_case_id) AS linked_test_count,
    SUM(
        CASE WHEN tc.status = 'READY' THEN 1 ELSE 0 END
    ) AS ready_test_count
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
LEFT JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
LEFT JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status <> 'RETIRED'
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
GROUP BY ac.criterion_id, ac.requirement_id
HAVING SUM(
    CASE WHEN tc.status = 'READY' THEN 1 ELSE 0 END
) = 0;
~~~

The second query finds ACs without `READY` tests. Both ACs with zero tests and ACs with only draft tests appear, since neither has an executable test ready.

## 11. Querying for unlinked test cases

To detect test cases lacking `CURRENT` links to ACs, left join in the reverse direction. This query only checks AC relationships in `trace_links`; if your system stores risk, standard, or defect sources in separate tables, check those relationships before concluding a test lacks origin.

~~~sql
SELECT
    tc.test_case_id,
    tc.title,
    tc.status,
    tc.level
FROM test_cases tc
LEFT JOIN trace_links l
    ON l.test_case_id = tc.test_case_id
   AND l.test_case_version = tc.version
   AND l.link_status = 'CURRENT'
WHERE tc.status <> 'RETIRED'
GROUP BY
    tc.test_case_id,
    tc.title,
    tc.status,
    tc.level
HAVING COUNT(l.criterion_id) = 0;
~~~

Review findings by category:
- Tests that must link to ACs or requirements.
- Non-functional tests linking to SLAs, policies, standards, or risks.
- Regression tests linking to ACs and root defects.
- Temporary exploratory tests requiring an owner and expiration date.

The goal is to clarify test origins and scope, not to force every test onto an arbitrary business requirement.

## 12. From links to execution evidence

Once you know an AC has a test case, check whether that test ran in the baseline being evaluated.

Use a query to locate `READY` tests lacking execution in the baseline:

~~~sql
SELECT
    ac.criterion_id,
    tc.test_case_id,
    tc.title
FROM acceptance_criteria ac
JOIN requirements r
    ON r.requirement_id = ac.requirement_id
   AND r.version = ac.requirement_version
JOIN trace_links l
    ON l.criterion_id = ac.criterion_id
   AND l.criterion_version = ac.version
   AND l.link_status = 'CURRENT'
   AND l.relation_type IN ('VERIFIES', 'COVERS')
JOIN test_cases tc
    ON tc.test_case_id = l.test_case_id
   AND tc.version = l.test_case_version
   AND tc.status = 'READY'
LEFT JOIN test_executions e
    ON e.test_case_id = tc.test_case_id
   AND e.test_case_version = tc.version
   AND e.baseline_id = :baseline_id
WHERE r.baseline_id = :baseline_id
  AND r.status = 'APPROVED'
  AND ac.testability = 'TESTABLE'
  AND e.execution_id IS NULL;
~~~

This query assumes one execution record per test case for the baseline. If reruns are allowed, define the rule for selecting the authoritative run—typically the latest run per test case, build, environment, and baseline.

An execution can yield:
- PASS: assertions succeeded.
- FAIL: assertions failed.
- BLOCKED: unable to execute due to dependency or environment.
- SKIPPED: omitted per configuration or recorded decision.
- CANCELLED: run aborted.
- NOT RUN: planning status, generally not an actual execution record.

Do not use an old PASS from another build to prove the current baseline. Reports must state build, environment, test version, and execution timestamp.

## 13. Coverage metrics and interpretation

No single percentage captures total traceability quality. Report design, execution, outcome, and risk separately.

### 13.1. Requirement–test link coverage

Percentage of ACs with at least one `CURRENT` coverage link (`VERIFIES` or `COVERS`) to an active test case over total testable ACs in scope:

\[
\text{Traceability Coverage} =
\frac{\text{ACs with at least one CURRENT VERIFIES/COVERS link}}
{\text{Total testable ACs in baseline}}
\times 100\%
\]

This metric measures link completeness. Draft tests can still create design links; to measure readiness, use a separate metric. Dependency or design-derivation links must not enter the numerator.

### 13.2. Ready test coverage

\[
\text{Ready Test Coverage} =
\frac{\text{ACs with at least one READY test case}}
{\text{Total testable ACs in baseline}}
\times 100\%
\]

This metric distinguishes tests on paper from tests ready to execute.

### 13.3. Execution coverage

\[
\text{Execution Coverage} =
\frac{\text{ACs with READY tests executed in baseline}}
{\text{Total testable ACs in baseline}}
\times 100\%
\]

If an AC requires multiple mandatory tests, define what "executed" means: all mandatory tests ran, or just one. For release gates, checking every mandatory test is usually required.

In this metric, an execution counts as executed if the test actually ran and returned PASS or FAIL. BLOCKED, SKIPPED, and CANCELLED do not produce behavior verification evidence.

### 13.4. Passing coverage

\[
\text{Passing AC Coverage} =
\frac{\text{ACs with all mandatory tests PASS in baseline}}
{\text{Total testable ACs to verify in baseline}}
\times 100\%
\]

An AC with one PASS test and one failing mandatory test should not count as fully PASS. Define the mandatory test set for each AC clearly.

### 13.5. Risk-weighted coverage

ACs can be weighted by risk level, for example:
- Critical = 5.
- High = 4.
- Medium = 2.
- Low = 1.

\[
\text{Risk-weighted Coverage} =
\frac{\sum \text{weight of ACs meeting coverage condition}}
{\sum \text{weight of ACs in scope}}
\times 100\%
\]

Specify whether "meeting coverage condition" means having a `CURRENT` test, a `READY` test, or full `PASS` executions. Those three measurements answer three distinct questions. Never use a weighted percentage to obscure an untested Critical AC.

### 13.6. Do not confuse requirement coverage with code coverage

| Metric | Question answered |
|---|---|
| Requirement/AC traceability | Which rules have linked tests? |
| Test readiness | Which tests are ready to execute? |
| Execution coverage | Which tests ran in the baseline? |
| Passing coverage | Which rules have sufficient PASS evidence? |
| Line/branch coverage | Which source code was executed by tests? |

High line coverage does not prove all requirements were checked. Conversely, a complete RTM does not ensure every code branch was executed. Use these metrics to complement one another, never as substitutes.

## 14. Calculation and interpretation example

Suppose a baseline has 5 testable ACs:

| AC | Current test links | READY tests | Baseline results |
|---|---:|---:|---|
| AC-01 | 2 | 2 | PASS, PASS |
| AC-02 | 1 | 1 | PASS |
| AC-03 | 0 | 0 | No test |
| AC-04 | 1 | 1 | Not run |
| AC-05 | 2 | 2 | PASS, FAIL |

Under the rule requiring at least one current link per AC:
- Traceability coverage = 4/5 = 80%.
- Ready test coverage = 4/5 = 80%.
- Execution coverage = 3/5 = 60% since AC-01, AC-02, and AC-05 have executions; AC-04 has not run.
- Passing AC coverage = 2/5 = 40% because AC-05 has one mandatory test FAIL.

These figures cannot be collapsed into a single "80% complete" label. They show:
- One AC completely lacks test design.
- One AC has a test but lacks execution evidence.
- One AC has executed tests with a failure.
- Two ACs have PASS evidence for their defined test sets.

Next steps are addressing the AC-03 gap, running AC-04's test case, and investigating the AC-05 failure. If AC-03 is high risk, prioritize test design for it before lower-impact tasks.

## 15. Prioritizing gaps by risk

Not all gaps carry equal urgency. Evaluate based on:
- Severity of impact if behavior is wrong.
- Likelihood of defect occurrence.
- Number of users or workflows affected.
- Detectability after release.
- Legal, security, or contractual obligations.
- Rollback or recovery capability.

A simple score can be used:

\[
\text{Risk Score} = \text{Impact} \times \text{Likelihood}
\]

For instance, on a 1–5 scale. This score is a work-queuing heuristic, not an exact probability. Organizations must define consistent criteria and add mandatory factors where relevant.

Gap list example:

| AC | Gap | Risk | Handling priority |
|---|---|---|---|
| AC-ORDER-03A | No test for insufficient inventory | Critical | Design immediately |
| AC-ORDER-03B | Does not check no payment capture on rejection | Critical | Design immediately |
| AC-ORDER-04A | Idempotency test not run | High | Run before release |
| AC-ORDER-05A | Access control test FAIL | High | Investigate and verify |
| AC-ORDER-02B | Shipping fee PASSED | Medium | Track in regression |

For financial, security, privacy, data loss, or safety behaviors, dedicated release gates may apply. Never allow average matrix scores to offset a Critical gap.

## 16. Impact analysis when requirements change

When a requirement or AC changes, the traceability matrix identifies the scope needing review:

1. Identify changed requirement ID and version.
2. Retrieve all added, modified, deleted, or replaced ACs.
3. Find test cases with `CURRENT` links to those ACs.
4. Find tests depending on affected components, APIs, data, or workflows.
5. Flag affected links and tests for review.
6. Update expected results, data, and test steps as needed.
7. Select regression suite based on impact and risk.
8. Execute tests on the new baseline and record executions.

A link to an older requirement version does not automatically prove the new version. When an AC changes semantics, link status should move to `NEEDS_REVIEW` until confirmed by an owner.

Do not erase old link history. Keep versions and effective dates to explain which tests verified requirements in prior releases.

### 16.1. Requirement change example

Before change:
- AC-ORDER-02B: Shipping fee is added according to the delivery option.

After change:
- Shipping fee also depends on region and weight.
- Orders exceeding weight limits must switch to an alternate shipping method or be rejected.

Impact:
- Existing shipping fee tests need review because data lacks region and weight.
- Add equivalence partitions by region.
- Test weight boundaries.
- Test alternate shipping method selection.
- Update expected totals and trace links to the new AC version.

Updating requirement text without flagging old tests for review creates an illusion of coverage.

## 17. Organizing dashboards and reports

A useful dashboard provides both an overview and actionable lists.

Metrics can include:
- Total requirements and ACs in baseline.
- ACs without tests.
- ACs with only DRAFT tests.
- ACs without READY tests.
- Unexecuted ACs.
- ACs with FAIL or BLOCKED tests.
- Links in NEEDS_REVIEW or OBSOLETE status.
- Unlinked test cases.
- Gaps by risk, team, component, and release.
- Gap trends across sprints or baselines.

Every number should drill down to IDs and evidence. A "95% coverage" chart without a way to open the missing 5% list offers little operational value.

Reports must also record:
- Target baseline and build.
- Environment and data snapshot timestamp.
- N/A exclusion rules.
- Numerator and denominator calculation formulas.
- Test statuses considered current/ready.
- Data owner.

Do not compare two coverage percentages if baselines, scopes, or calculation rules differ.

## 18. Process for maintaining the matrix across the lifecycle

### Upon receiving requirements
- Assign ID and version.
- Record owner, source, and approval status.
- Split into testable ACs.
- Record risk and testability.

### During test design
- Create test cases with stable IDs.
- Link tests to the exact ACs.
- Specify which part of an AC the test verifies.
- Select test level and technique.
- Review content and expected results.

### During release preparation
- Lock baseline and scope.
- Filter ACs lacking `CURRENT` tests.
- Filter ACs lacking `READY` tests.
- Filter not-run, `FAIL`, or `BLOCKED` tests.
- Prioritize gaps by risk.
- Assign owners and release decisions for each gap.

### During execution
- Store results by test ID, build, environment, and baseline.
- Record logs, screenshots, requests/responses, or relevant artifacts.
- Link defects when tests FAIL.
- Never overwrite prior run results.

### Upon changes
- Increment requirement/AC version.
- Flag links and tests needing review.
- Perform impact analysis.
- Update tests and re-run.
- Preserve decision and evidence history.

## 19. Common mistakes when using a traceability matrix

- **Tracing only at a coarse requirement level:** one linked test makes the entire requirement look covered even while multiple ACs lack tests. Decompose and link at criterion level.
- **Using names instead of IDs:** requirement titles can change or collide. Use stable IDs and keep version history.
- **Linking by keyword:** a test sharing a feature name may not verify the rule. Review Given, When, Then content and assertions.
- **Counting DRAFT tests as READY tests:** unreviewed designs are not ready to execute. Report each stage separately.
- **Treating linked tests as PASSED:** links only prove a design relationship. Executions on the baseline are required.
- **Omitting backward traceability:** unanchored tests may be overlooked or linger long after requirements change.
- **Bundling unrelated ACs into one test:** when it fails, pinpointing the broken rule is hard. Split tests or create independently traceable assertions.
- **Deleting old tests without history:** loses evidence from previous releases. Use `RETIRED` status and versions.
- **Skipping updates when requirements change:** stale links give a false impression of relevance. Flag `NEEDS_REVIEW`.
- **Using a single percentage:** high percentages can hide untested Critical ACs or unrun tests. Report traceability, readiness, execution, and pass separately.
- **Treating N/A as metric polishing:** every exclusion needs rationale, owner, approver, and scope.
- **Not tying executions to builds:** old results get misapplied to new versions. Store baseline and build explicitly.
- **Leaving gaps without owners:** gaps are spotted but never addressed. Assign owners and due dates.

## 20. Traceability matrix review checklist

### Requirement quality
- Requirements have stable IDs and versions.
- Approval status and baseline are clear.
- ACs are specific, independent, and testable.
- N/A entries have rationale and approval.
- Risks and owners are recorded.

### Link quality
- Every testable AC has at least one `CURRENT` test link.
- Links specify which part of the AC is verified.
- Test cases are not retired and match proper versions.
- `Verifies` relationships are distinguished from `depends on` or `derived from`.
- Test cases have valid requirement, risk, standard, or defect origins.

### Execution quality
- Mandatory tests ran on the current baseline.
- Results are tied to build and environment.
- FAIL and BLOCKED items have owners or defects.
- Old PASS results are not used to certify new builds.
- Evidence is sufficient for review and reproduction.

### Reporting quality
- Denominator contains only testable ACs in scope.
- Traceability, readiness, execution, and passing coverage are separated.
- Gaps can drill down to IDs.
- Gaps are sorted by risk.
- Stale links and unanchored tests are reviewed.
- Each gap has an owner and handling decision.

## 21. Practical principles

Start with a baseline and a clarified set of requirements. Split requirements into testable acceptance criteria, then link each criterion to test cases that genuinely verify its outcome. Read the matrix in both directions: from ACs to find missing tests, and from tests to uncover unclear origins or objectives.

Track designed tests, ready tests, executed tests, and passing tests separately. Use queries or filters to uncover ACs without `CURRENT` links, unready tests, missing executions, and `FAIL` outcomes. Prioritize gaps by risk, store evidence per baseline, and flag links for review whenever requirements change.

A traceability matrix is valuable when it drives concrete action: knowing exactly which rules remain untested, which tests to add or rerun, who is accountable, and what evidence justifies concluding the release meets its requirement scope.
