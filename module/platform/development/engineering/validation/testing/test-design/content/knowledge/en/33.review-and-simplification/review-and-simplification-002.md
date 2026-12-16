# Finding Duplicate, Missing, or Contradictory Cases

In **VALIDATION_TESTING_TEST_DESIGN**, a test suite must cover important rules with clear data, conditions, and expected results. As the test suite grows, cases can become duplicated, omitted, or describe outcomes that cannot simultaneously be true. These issues increase execution and maintenance costs while still letting critical bugs slip through.

Test case review and minimization is the process of comparing tests against requirements, business rules, risks, and one another to identify:

- **Duplicates:** multiple tests verifying the same behavior under the same conditions without adding meaningful evidence.
- **Missing cases:** requirements, data classes, decision branches, states, boundaries, or risks lacking suitable tests.
- **Contradictions:** tests, expected results, preconditions, or requirements describing incompatible behaviors.

The goal is not to minimize the absolute number of tests. The goal is to retain cases that produce independent evidence, fill meaningful gaps, and resolve contradictions based on authoritative requirement sources. Two seemingly similar tests may still both be necessary if they verify two different permissions, two different integration paths, or two different risks.

After this lesson, learners will be able to:

- Build a baseline for comparing tests against requirements and business rules.
- Detect duplicate tests across conditions, actions, expected results, and evidence.
- Distinguish true duplicates from tests that look alike but verify different risks.
- Find coverage gaps using traceability matrices and test design techniques.
- Detect contradictory expected results, preconditions, and requirements.
- Classify contradictions by origin and impact severity.
- Minimize tests by merging or removing redundant cases with justification.
- Preserve critical coverage and defect-detection capability after minimization.
- Document decisions, assumptions, and open questions needing clarification.
- Maintain links across requirements, risks, test cases, and evidence.

## 1. Why Review the Test Suite?

Test cases are often authored by multiple people, at different times, and from multiple sources: requirements, bug reports, risk analyses, exploratory testing, API contracts, or operational feedback. As sources evolve, the test suite can accumulate identical cases, outdated conditions, and expectations that no longer fit.

### Consequences of Duplicate Tests

- The suite takes longer to run without a proportional increase in defect detection.
- The same rule has to be updated in multiple places.
- Test results may be double-counted in coverage reports.
- Reviewers have trouble identifying the representative case.
- A single small change can cause multiple tests to fail for one underlying reason.

### Consequences of Missing Tests

- A decision branch goes untested.
- Boundary values or invalid data classes are skipped.
- Access permissions, states, or tenant scope remain unverified.
- Known bugs lack regression tests.
- Numerical coverage appears high while critical risks remain untested.

### Consequences of Contradictions

- Two tests require different results under the same condition.
- Whether a test passes or fails depends on the executor's interpretation.
- Developers do not know which behavior is the valid contract.
- A test can mask a defect because its expected result follows an outdated assumption.
- The team might fix the implementation to match one test and break the real requirement.

Periodic reviews keep the test suite aligned with the current state of requirements and risks while making test results more reliable.

## 2. Defining Scope and Authoritative Sources Before Reviewing

You cannot conclude that a test is duplicate, missing, or contradictory without knowing which requirement it protects and which source holds authority when information conflicts.

### Gathering Inputs

A review pass typically requires:

- Requirement IDs and current requirement contents.
- Business rules, acceptance criteria, and API/contract specifications.
- Risk IDs and priority levels.
- List of test cases, preconditions, inputs, actions, and expected results.
- Execution results and related defects.
- Document versions or effective statuses.

### Establishing Source Precedence

Precedence may vary by organizational process, but must be agreed upon. For example:

1. Approved business decisions or authoritative contracts.
2. Confirmed requirements and acceptance criteria.
3. Versioned API/schema/architecture contracts.
4. Approved risk treatments or security policies.
5. Existing test cases and author notes.
6. Observed implementation behavior.

The current implementation is not automatically the source of truth if it contains a defect. Legacy tests do not automatically hold authority merely because they have existed for a long time.

### Locking Version and Scope

Record:

- Module, feature, or workflow scope.
- Requirement/specification version.
- Test suite and version under review.
- Relevant environments or product variants.
- Review date and responsible owner.

If two official sources conflict, log a question requiring a decision. Never pick an expected result yourself just to finish a review table.

## 3. Standardizing Test Cases for Comparison

Test cases are often written with varying phrasing. Before searching for duplicates, normalize each case into a common structure.

### Fields to Standardize

| Field | Question |
|---|---|
| Test ID | Which case is being reviewed? |
| Requirement/Rule ID | Which rule is being checked? |
| Risk ID | Which risk is being mitigated? |
| Preconditions | What is the initial state? |
| Input | Which data and variants are used? |
| Action | What primary action is executed? |
| Expected result | What outcome must occur? |
| Observable evidence | Which response, state, event, or audit is read? |
| Environment/scope | Which role, tenant, configuration, or platform applies? |

### Standardizing Phrasing

Examples:

- "Do not allow saving when email is missing."
- "Empty email must be rejected by validation."
- "Submit request without email and receive required error."

All three descriptions may refer to the same rule. Normalize them to:

~~~text
Rule: email is required
Precondition: registration form is available
Input: email is absent
Action: submit registration
Expected: validation error; no customer record is created
Evidence: response validation code and database state
~~~

### Do Not Strip Meaningful Differences

When normalizing, preserve:

- Role or principal.
- Tenant or ownership scope.
- Data type and boundary values.
- Initial state.
- Invocation channel or protocol.
- Side effect level.
- Data source being read.

If these attributes are stripped away, two tests covering different risks can be misclassified as duplicates.

## 4. Detecting Semantic Duplicates

Duplicate tests are not merely two rows with the same name or input. You must compare the objective and the evidence produced by the tests.

### Comparison Dimensions

Two tests are likely duplicates if they share:

- Checking the same requirement/rule.
- Equivalent preconditions.
- The same input class or representative value.
- Executing the same action.
- Expecting the same outcome.
- Observing the same type of evidence.
- Not covering any additional risk or independent variant.

### Example of Duplicate Tests

| Test | Input | Action | Expected |
|---|---|---|---|
| TC-REG-01 | Empty email | Submit registration | Validation error; no user created |
| TC-REG-09 | Email field omitted | Submit registration | Validation error; no user created |

If "empty email" and "omitted field" belong to the same class under the contract and check the same rule, the two tests can be merged or one can become a data row of a parameterized test.

### Example of Non-Duplicates Despite Resemblance

| Test | Key difference | Why keep separate |
|---|---|---|
| User A reads A's invoice | Valid owner | Verifies allow path |
| User A reads B's invoice | Different owner | Verifies object authorization |
| Tenant A admin reads Tenant A's invoice | Admin role | Verifies administrative privilege in scope |
| Tenant A admin reads Tenant B's invoice | Different tenant | Verifies tenant isolation |

The inputs may all be invoice IDs, yet the actor, ownership, and expected outcomes differ.

### Classifying Duplication Levels

- **Exact duplicate:** identical precondition, input, action, and expected result.
- **Semantic duplicate:** different phrasing or IDs, but verifying the same condition and evidence.
- **Partial overlap:** some shared coverage, yet each test retains a distinct objective.
- **Intentional overlap:** deliberately checking the same rule across multiple layers or boundaries.

Only exact and semantic duplicates are clear candidates for removal. Partial overlap requires analysis. Intentional overlap must document its rationale.

## 5. Distinguishing Duplication from Intentional Cross-Layer Verification

An important rule may need verification across multiple layers:

- Unit tests check domain logic.
- Repository tests check constraints and mappings.
- API tests check external contracts.
- Integration tests check transactions or events.

These tests relate to the same rule, yet are not necessarily duplicates because they provide different evidence.

### Example of the Same Rule Across Layers

Rule: total refunded amount cannot exceed total captured amount.

| Layer | Action | Evidence |
|---|---|---|
| Unit | Call domain method with amount exceeding limit | Domain rejects |
| API | Send refund request exceeding limit | Response per contract |
| Integration | Execute refund via transaction | No unauthorized refund record/side effect |

Do not delete two layers just because all three expect "reject." They protect different boundaries.

### Checking the Same Rule Across Protocols

If a system allows updates via both REST and a message consumer, tests may be needed on both paths. A shared rule does not guarantee that both paths enforce the same controls.

### Documenting Overlap Rationale

When keeping overlapping tests, record:

- Different boundaries.
- Different risks.
- Different evidence.
- Regression history.
- Environment or configuration differences.

This prevents future reviewers from accidentally deleting critical tests.

## 6. Finding Missing Tests with a Traceability Matrix

A traceability matrix links requirements to tests. A requirement without a suitable test signals a coverage gap; a test without a requirement or risk source also warrants inspection.

### Requirement-Test Matrix

| Requirement | Test ID | Coverage |
|---|---|---|
| REQ-01: Email is required | TC-REG-01, TC-REG-02 | Covered |
| REQ-02: Email must be validly formatted | TC-REG-03 | Covered |
| REQ-03: Email must be unique | — | Missing |
| REQ-04: New user has PENDING status | TC-REG-05 | Covered |

REQ-03 has no test. A case for an already existing email must be added, verifying no duplicate user is created.

### Bidirectional Traceability

- **Forward traceability:** does every requirement/risk have corresponding tests?
- **Backward traceability:** does every test have a requirement, rule, risk, or defect explaining why it exists?

Forward traceability finds missing tests. Backward traceability finds orphan tests, obsolete tests, or tests that merely reflect unnecessary implementation details.

### Distinguishing "Linked" from "Covered"

Having a Test ID listed in a table for a requirement does not guarantee coverage. The test may check only one branch or use unrepresentative input. Read conditions and expected results rather than just counting links.

### Recording Coverage by Status

Use statuses such as:

- Covered: suitable tests exist with evidence.
- Partial: only part of the conditions or variants is checked.
- Missing: no suitable test exists yet.
- Blocked: cannot be tested yet due to missing environment or pending decision.
- Not applicable: confirmed reason why it does not apply.

Do not mark Covered solely because a test shares the same name or module.

## 7. Finding Gaps Using Test Design Techniques

A requirement-test matrix shows which requirements lack tests, but does not always reveal missing data branches. Combine test design techniques to uncover deeper gaps.

### Equivalence Partitioning

For each input, list valid and invalid partitions. Check whether each partition has a suitable representative.

Example valid age from 18 to 65:

| Partition | Example | Status |
|---|---:|---|
| Less than 18 | 17 | Needs test |
| 18 to 65 | 30 | Possibly tested |
| Greater than 65 | 66 | Needs test |
| Non-numeric | "abc" | Needs test if input allows this type |
| Missing/null | null | Needs test per contract |

### Boundary Value Analysis

Check just below, at, and just above boundaries:

- 17, 18, 19.
- 64, 65, 66.

Having only an age 30 test gives a representative for the valid partition, yet boundaries remain untested.

### Decision Table

List conditions and outcomes. Look for untested condition combinations or inconsistent expectations.

Example member discount:

| Member? | Order >= 500,000? | Expected |
|---|---|---|
| Yes | Yes | 10% discount |
| Yes | No | 5% discount |
| No | Yes | 2% discount |
| No | No | No discount |

If only two rows have tests, identify the two missing combinations.

### State Transition

List states and valid/invalid transitions. Check whether tests cover both allowed transitions and rejected transitions.

Example:

~~~text
PENDING -> CONFIRMED
PENDING -> CANCELLED
CONFIRMED -> SHIPPED
SHIPPED -> CANCELLED  // invalid per assumed rule
~~~

A test verifying PENDING to CONFIRMED does not prove the remaining transitions.

### Risk-Based Coverage

Compare tests against high-impact risks: financial loss, data leaks, privilege escalation, data loss, duplicate retries, or faulty recovery. Prioritize gaps in high-risk areas before adding low-impact cases.

## 8. Detecting Contradictions in Expected Results

The most common contradiction occurs when two tests expect different outcomes under the same condition.

### Example

Requirement: orders in PENDING_PAYMENT cannot be shipped.

| Test | Precondition | Action | Expected |
|---|---|---|---|
| TC-ORD-04 | PENDING_PAYMENT | Request shipment | Rejected |
| TC-ORD-12 | PENDING_PAYMENT | Request shipment | Create shipment |

Both expected results cannot be right if remaining conditions are equivalent. Check:

- Are requirement versions different?
- Are actor, role, or tenant different?
- Does a feature flag or configuration alter the rule?
- Did one test use a different initial state without documenting it?
- Is one test outdated and not yet updated?

If there is no valid difference, log the contradiction and ask the requirement owner to decide. Do not pick the more convenient expected result yourself.

### Contradictions Between Response and State

A test might expect HTTP 200 yet unchanged database state, whereas the requirement states the operation was persisted. Or the response reports an error yet side effects are still created.

Reviews must compare:

- Response/API contract.
- Persisted state.
- Events/messages.
- Audit records.
- Forbidden side effects.

Outcomes must align with the workflow's definition of success/failure.

### Timing Contradictions

One test may expect data to appear immediately, while another allows eventual consistency. Establish the consistency contract and assertion timing. Do not treat two tests as contradictory if one checks the primary immediately after commit and the other checks a replica after convergence time.

## 9. Detecting Contradictions in Preconditions and Data

A test may describe input states that cannot exist or violate constraints.

### Data Contradictions

Examples:

- Customer has status DELETED, yet the test assumes the customer is ACTIVE.
- Order belongs to Tenant A, yet the owner is a user belonging solely to Tenant B, while rules forbid that relationship.
- Payment has status REFUNDED, yet the test assumes it was never captured.
- Version is 4, yet expected states an update succeeds based on version 2.

### Contradictions Between Conditions

A test may state:

- "Unauthenticated user" and "valid token issued."
- "Locked account" and "normal successful login."
- "Out of stock" and "order immediately confirmed."

These conditions could be valid in a special scenario, yet the relationship and expected outcome must be explained. Otherwise, preconditions need correction.

### Checking Fixture Feasibility

Ask:

- Can these records coexist under the schema and business rules?
- Are foreign key and ownership relationships valid?
- Are timestamps and statuses in proper sequence?
- Are version, counter, and event sequence consistent?
- Can test setup actually construct this state?

An impossible fixture usually signals an inaccurate test description or missing setup steps.

## 10. Detecting Contradictions Between Requirements and Tests

Contradictions can arise when legacy tests lag behind new requirements or requirements themselves are not aligned.

### Common Situations

- Requirement changes a threshold, yet the test still uses the old value.
- Acceptance criteria say deny, yet the API contract describes allow.
- Security policy requires tenant isolation, yet the test checks role only.
- One document allows 5-minute stale cache, while another requires immediate read-after-write.
- A test assumes three retries, while the new policy allows only two attempts.

### Resolution Approach

1. Record the exact two sources and their versions.
2. Identify the authoritative source according to process.
3. Assess which tests are affected.
4. Create a decision question if official sources are unclear.
5. Update requirements or tests after a decision is made.
6. Record the rationale and link the change.

Do not modify a test to match the implementation unless the implementation has been confirmed as correct.

## 11. Classifying and Prioritizing Findings

Not every duplication, coverage gap, or contradiction carries the same impact.

### Duplication Severity

- Low: two nearly identical tests differing only in description or metadata.
- Medium: substantial overlap, can be merged after verification.
- High: exact duplicate, increasing cost without adding evidence.

### Missing Coverage Severity

- Critical: missing tests for severe risks like authorization, financial transactions, or data loss.
- High: missing key business branches or boundaries.
- Medium: missing uncommon variants with notable impact.
- Low: missing rare cases with low impact or already protected at another layer.

### Contradiction Severity

- Critical: two opposing expectations that could lead to dangerous behavior.
- High: contradictions involving permissions, data, money, or primary states.
- Medium: differences in messages, timing, or auxiliary handling.
- Low: inconsistent names, descriptions, or metadata that do not alter behavior.

### Priority Matrix

| Finding | Impact | Action |
|---|---|---|
| Missing cross-tenant authorization test | Very high | Add and review early |
| Expected for same state both allows and denies | High | Block conclusion until clarified |
| Exact duplicate in unit suite | Low/medium | Merge after checking traceability |
| Missing test for secondary notification | Low | Schedule by risk and time |

Prioritize based on impact, likelihood, exposure, and detectability—not solely on the number of affected tests.

## 12. Minimizing Tests Without Losing Coverage

Minimization can mean removing duplicates, merging data rows, replacing redundant fixtures, or splitting an overly broad test. Every change must preserve necessary objectives and evidence.

### Conditions Before Removal

Before deleting a test, confirm:

- No unique requirement/risk is covered solely by that test.
- No distinct boundary or test layer is lost.
- No important regression history is tied to it.
- No distinct configuration or actor applies.
- The retained test's evidence fully covers the objective.

### Merging into a Parameterized Test

Cases sharing the same behavior and expected structure can become data rows:

~~~text
cases:
    email missing      -> required validation error
    email empty        -> required validation error
    email whitespace   -> required validation error

for each case:
    Arrange: create registration input
    Act: submit
    Assert: expected validation response and no record
~~~

Merge only if the contract treats these inputs as equivalent. If whitespace is trimmed and handled differently, keep separate expectations.

### Sharing Fixtures, Not Merging Objectives

Two tests may share a factory while remaining separate tests because they verify allow and deny paths, or two different states. Reusing helpers does not mean merging tests.

### Removing Redundant Assertions

If multiple assertions repeat the same piece of evidence, keep the clearest assertion. However, do not remove assertions for other invariants such as state, audit, or side effects.

### Minimization Does Not Mean Reducing Test Count at All Costs

If an additional test protects a new risk, keep it even if the test suite grows. The goal is the ratio of useful evidence to cost, not the smallest test count.

## 13. Assessing Impact Before and After Minimization

Every test modification needs justification and an assessment of affected coverage.

### Before Modifying

Record:

- Test ID under consideration.
- Linked requirements and risks.
- Data classes, boundaries, and states covered.
- Defect history or reason for existence.
- Which test can replace its evidence.

### After Modifying

Verify:

- Every important requirement/risk still has tests.
- Necessary equivalence classes and boundaries still have representatives.
- Important decision rules and transitions are not lost.
- Expected results remain clear.
- New tests or data rows are executable and traceable.
- No inter-test dependencies are introduced.

### Coverage Delta

Record changes as follows:

| Metric | Before | After | Explanation |
|---|---:|---:|---|
| Test cases | 42 | 36 | Merged 6 verified duplicates |
| Covered requirements | 18/20 | 18/20 | No reduction |
| High risks with tests | 9/9 | 9/9 | Preserved |
| Covered boundaries | 14/16 | 14/16 | Two missing boundaries logged |
| Untraced tests | 3 | 1 | Two tests linked or removed |

Numbers are illustrative. Do not use reduced test count as the sole metric of success.

## 14. Using Execution Results to Spot Issues

Test run results provide signals for duplicate, missing, or contradictory cases, though they do not replace reading test contents.

### Tests That Always Pass Without New Evidence

A test may repeat the same assertions, fixtures, and boundaries. Inspect coverage, mutation results, or vary inputs to see whether the test detects distinct defects.

### Multiple Tests Failing for One Cause

This may indicate duplicates or a shared dependency, yet it could also be multiple genuinely affected boundaries. Compare preconditions and evidence before merging.

### Flaky Tests or Conflicting Results

Check:

- Data races or shared state.
- Environment/configuration differences.
- Assertion timing.
- Replica/cache consistency.
- Seeds and execution order.
- Expected results relying on undocumented assumptions.

Do not call two tests contradictory merely because one run passes and another fails. Contradiction is a conflict in specification or expectations under equivalent conditions; flaky behavior is instability requiring investigation.

### Mutation and Defect History

If mutation testing data exists, check which tests detect the same group of changes and which tests catch unique mutants. If a test is the sole detector of an important bug, do not remove it just because its input resembles another test.

Defect history also helps identify regression tests worth keeping even if they currently appear to overlap.

## 15. Review Example: Account Registration

Requirements:

- Email is required and properly formatted.
- Email must not be duplicated.
- New users have PENDING status.
- No record is created when validation fails.

### Initial Test Suite

| Test ID | Input | Expected |
|---|---|---|
| TC-REG-01 | Email field absent | Required error; no user created |
| TC-REG-02 | Email is empty string | Required error; no user created |
| TC-REG-03 | Malformed email | Format error; no user created |
| TC-REG-04 | Email already exists | Duplicate error; no new user created |
| TC-REG-05 | Valid, new email | Create PENDING user |
| TC-REG-06 | Email field absent | Required error; no user created |

### Findings

- TC-REG-01 and TC-REG-06 appear to be exact duplicates if preconditions, endpoint, and expectations match.
- TC-REG-02 may semantically duplicate TC-REG-01 if the contract treats absent and empty as the same class; if different, keep separate.
- TC-REG-04 checks uniqueness, not duplicating format validation.
- Missing test for whitespace-only email if the contract has a trim rule.
- Missing test verifying default PENDING status by reading saved data back through a new context.

### Recommendations After Review

| Test ID | Action | Decision |
|---|---|---|
| TC-REG-01 | Keep one absent/empty representative per contract | Merge TC-REG-06 if equivalent |
| TC-REG-02 | Keep if empty differs from absent | Pending rule confirmation |
| TC-REG-03 | Keep | Separate invalid format class |
| TC-REG-04 | Keep | Checks duplicate business key |
| TC-REG-05 | Add read-back state assertion | Strengthen persistence evidence |
| TC-REG-07 | Add whitespace case if required by rule | Fill coverage gap |

Do not delete TC-REG-02 before verifying the semantics of absent versus empty.

## 16. Review Example: Order States

Assume rules:

- PENDING_PAYMENT can transition to CONFIRMED upon successful payment.
- PENDING_PAYMENT can transition to CANCELLED.
- SHIPPED cannot transition back to CANCELLED.

### Initial Tests

| Test ID | Initial state | Action | Expected |
|---|---|---|---|
| TC-ORD-01 | PENDING_PAYMENT | Confirm with CAPTURED | CONFIRMED |
| TC-ORD-02 | PENDING_PAYMENT | Confirm with CAPTURED | CONFIRMED |
| TC-ORD-03 | PENDING_PAYMENT | Cancel | CANCELLED |
| TC-ORD-04 | SHIPPED | Cancel | Rejected; remains SHIPPED |
| TC-ORD-05 | SHIPPED | Cancel | CANCELLED |

### Findings

- TC-ORD-01 and TC-ORD-02 may be duplicates if actor, payment state, and expectations match.
- TC-ORD-04 and TC-ORD-05 contradict each other under identical conditions.
- Missing test where DECLINED payment keeps the order unconfirmed.
- Missing test for invalid transition from CONFIRMED back to PENDING_PAYMENT if forbidden by rule.

### Handling Approach

1. Compare metadata and preconditions of TC-ORD-01/02 before merging.
2. Check TC-ORD-04/05 against the state transition policy.
3. Log the contradiction and ask the rule owner to confirm if documentation is unclear.
4. Add tests for the declined payment branch and missing transitions.
5. Re-run tests after updating expectations.

## 17. Recording Review Decisions

Each finding needs a status and rationale to prevent the same issue from being re-debated.

### Decision Types

- Keep: retain as-is due to independent coverage.
- Merge: combine into another test or data set.
- Remove: delete due to verified exact/semantic duplication.
- Add: add tests for coverage gaps.
- Rewrite: fix preconditions, actions, or expected results.
- Clarify: wait for requirement owner to resolve contradiction.
- Defer: postpone due to missing environment or out of scope, with owner and deadline.

### Decision Record Contents

Record:

- Review ID and date.
- Affected Test IDs.
- Related requirements/risks.
- Classification: duplicate, missing, or conflict.
- Evidence and analysis.
- Decision.
- Approver if required.
- Updated tests or documents.
- Coverage delta.

### Do Not Silently Delete Tests

When removing a test, retain history or a decision record per test management process. If the test ever detected a defect, link that defect and explain where its evidence is preserved.

## 18. Review Templates and Traceability Matrix

### Finding Template

| Field | Content |
|---|---|
| Finding ID | Finding code |
| Type | Duplicate, Missing, or Contradictory |
| Test IDs | Related tests |
| Requirement/Rule ID | Rule source |
| Risk ID | Related risk |
| Evidence | Precondition, input, action, expected, or run result |
| Impact | Effect on coverage, cost, or decisions |
| Recommendation | Keep, Merge, Remove, Add, Rewrite, or Clarify |
| Owner | Assignee |
| Status | Open, Accepted, Resolved, or Deferred |

### Test Review Record Template

~~~text
Review ID:
Scope:
Requirement/spec version:
Reviewer:
Date:

Test ID:
Requirement / Rule / Risk ID:
Preconditions:
Input class / boundary:
Action:
Expected result:
Observable evidence:

Duplicate analysis:
- Candidate test IDs:
- Same behavior?
- Same boundary?
- Same evidence?
- Unique risk or regression value?

Coverage analysis:
- Covered classes:
- Missing classes:
- Missing boundaries:
- Missing decisions/transitions:

Conflict analysis:
- Conflicting source/test:
- Exact condition:
- Authority/version:
- Clarification needed:

Decision:
Rationale:
Coverage delta:
Follow-up owner:
~~~

### Example Review Matrix

| Requirement | Existing tests | Finding | Decision |
|---|---|---|---|
| REQ-REG-01 Email required | TC-REG-01, 02, 06 | 01/06 may duplicate | Compare and merge if equivalent |
| REQ-REG-02 Email unique | TC-REG-04 | Covered | Keep |
| REQ-REG-03 New user PENDING | TC-REG-05 | Missing read-back persistence | Add assertion |
| REQ-ORDER-01 SHIPPED non-cancellable | TC-ORD-04, 05 | Contradictory expectations | Clarify and fix per confirmed rule |
| REQ-ORDER-02 Payment DECLINED | — | Missing | Add test |

IDs and data in the example are illustrative only.

## 19. Process for Reviewing and Minimizing the Test Suite

1. **Lock authoritative sources:** gather requirements, rules, risks, and effective versions.
2. **Standardize tests:** align preconditions, inputs, actions, expectations, and evidence to a common structure.
3. **Build traceability matrix:** connect requirements/risks to existing tests.
4. **Find duplicates:** compare semantics, boundaries, actors, states, and evidence.
5. **Find missing cases:** check equivalence classes, boundaries, decisions, transitions, and risks.
6. **Find contradictions:** compare expectations, preconditions, and requirement sources.
7. **Classify and prioritize:** assess impact and urgency.
8. **Propose changes:** keep, merge, remove, add, rewrite, or clarify.
9. **Evaluate coverage delta:** prove no critical coverage is lost.
10. **Update and verify:** execute affected tests and check traceability.
11. **Store decision records:** log rationale, owner, and resolution status.

## 20. Pre-Completion Review Checklist

- [ ] Scope and requirement/spec version have been defined.
- [ ] Authoritative sources exist to resolve conflicting expectations.
- [ ] Test cases are standardized on preconditions, inputs, actions, expectations, and evidence.
- [ ] Duplicates are evaluated semantically, not merely by name or ID.
- [ ] Intentional overlap across unit/API/integration is kept or documented.
- [ ] Missing tests are identified using a traceability matrix.
- [ ] Important equivalence classes and boundaries have representatives.
- [ ] Decision tables and state transitions have necessary coverage.
- [ ] High risks have appropriate tests.
- [ ] Expected results are compared against persisted state and side effects where needed.
- [ ] Precondition and data contradictions are identified.
- [ ] Contradictions between requirements and tests have a clarification owner.
- [ ] No expected result is chosen arbitrarily when official sources disagree.
- [ ] Every merged/removed test has a rationale and replacement evidence.
- [ ] Coverage delta is evaluated before and after changes.
- [ ] Important regression tests remain preserved.
- [ ] Decision records have assignees and statuses.
- [ ] Requirements, risks, tests, and evidence remain traceable.

## Conclusion

Reviewing test cases requires finding three categories of issues by comparing test semantics against requirements, risks, and evidence: duplicate cases, coverage gaps, and contradictions. Tests sharing similar names or inputs are not necessarily duplicates if they differ in actor, boundary, test layer, or risk. Missing tests should be identified via traceability matrices alongside equivalence partitioning, boundary analysis, decision tables, and state transitions. When expectations conflict, identify the authoritative source and clarify before editing. Minimization is only valuable when it reduces redundancy while keeping all necessary evidence and traceability intact.
