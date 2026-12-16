# TDD, ATDD, and BDD: Purpose and Foundational Relationships

> **Chapter: Testing in the SDLC** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> TDD, ATDD, and BDD all bring testing and behavioral examples earlier into development, yet they focus on different questions. **TDD** helps developers build small pieces of code through a test-first loop; **ATDD** helps the whole team agree on acceptance criteria before building a feature; **BDD** expresses expected behavior using shared language and concrete examples so business, developers, and testers share understanding. This lesson explains the purpose, workflows, and integration of these three approaches across the software development life cycle (SDLC).

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain TDD, ATDD, and BDD in terms of their goals, primary questions, and testing scope.
2. Describe the **Red – Green – Refactor** loop of TDD and the role of unit tests.
3. Distinguish acceptance criteria, acceptance tests, behavioral examples, and code-level tests.
4. Explain how ATDD and BDD foster shared understanding across product owners/business, testers, and developers.
5. Recognize relationships and differences among the three approaches; avoid treating them as mutually exclusive tools.
6. Trace an example from requirement clarification through acceptance tests, unit tests, implementation, regression testing, and handoff.
7. Spot anti-patterns when applying TDD, ATDD, or BDD mechanically and choose appropriate automation levels.

## 2. Why Bring Testing Earlier Into the SDLC?

In traditional workflows, a team might write requirements, design, and nearly finish coding before focusing on testing. While this can work in certain contexts, it frequently surfaces issues late:

- Developers interpret a requirement sentence one way, testers another.
- Acceptance criteria are discussed only when the feature is nearly finished.
- Source code is hard to test due to tight coupling to databases, networks, or UIs.
- A small change breaks multiple behaviors while the team lacks reliable regression tests.
- Design flaws or wrong business assumptions appear only when users try the product.

TDD, ATDD, and BDD introduce distinct forms of checking **before or during development**. They uncover unclear questions early, shape design, and create evidence at different levels:

| Approach | Focus | Primary Question |
| --- | --- | --- |
| **TDD – Test-Driven Development** | Developing code through a test-first cycle | "What must this small piece of logic do, and which test proves that behavior?" |
| **ATDD – Acceptance Test-Driven Development** | Jointly defining acceptance criteria and examples before building | "When this feature is done, which scenarios must pass for the business to accept it?" |
| **BDD – Behavior-Driven Development** | Describing behavior and examples in shared language | "How should the system behave in a scenario meaningful to users?" |

All three approaches can be used together. TDD typically operates in tight implementation loops; ATDD and BDD clarify behavior at the feature/business level. **None of them by itself replaces requirements reviews, integration testing, non-functional testing, or user validation.**

## 3. TDD: Test-Driven Development

### 3.1. What Is TDD?

**Test-Driven Development (TDD)** is a development practice where a developer writes a small test describing desired behavior **before writing the code that makes the test pass**. The developer runs the test to see it fail, writes the minimal code needed to pass, and refactors to improve design while keeping tests green.

The common cycle has three steps:

1. **Red:** write a new test and run it; it must fail because the behavior is not yet implemented or satisfied.
2. **Green:** write the minimal code needed to make the test pass; rerun all relevant tests.
3. **Refactor:** improve structure, naming, simplicity, and maintainability without changing behavior; rerun tests to ensure nothing broke.

```mermaid
flowchart TD
    A["Red: write test for next behavior"] --> B["Run test and confirm failure for expected reason"]
    B --> C["Green: write minimal code to pass"]
    C --> D["Rerun new and regression tests"]
    D --> E["Refactor: improve design"]
    E --> F["Rerun tests after refactor"]
    F --> A
```

TDD is a tight loop, often lasting minutes for one small behavior. It does not mean writing the entire product's test suite before writing a single line of production code.

### 3.2. TDD Example: Checking Book Borrowing Eligibility

Suppose a library system has a business-approved rule:

> A member may borrow a book when their account is not blocked, at least one copy is available to borrow, and their active loans are below the member's loan limit.

To illustrate one slice of logic, we isolate the eligibility check into a small function. Here, checking available copies is handled at another service layer; the function below checks only account status and loan limit.

**Red step — write tests first:**

```python
# test_borrowing.py
from borrowing import can_borrow


def test_member_below_limit_and_not_blocked_can_borrow():
    assert can_borrow(active_loans=2, loan_limit=3, blocked=False) is True


def test_member_at_limit_cannot_borrow():
    assert can_borrow(active_loans=3, loan_limit=3, blocked=False) is False


def test_blocked_member_cannot_borrow_even_below_limit():
    assert can_borrow(active_loans=1, loan_limit=3, blocked=True) is False
```

If the `borrowing` module or `can_borrow` function does not yet exist, running the tests will fail. What matters is verifying the tests fail **for the expected reason** (missing behavior), not syntax or environment setup errors.

**Green step — minimal implementation:**

```python
# borrowing.py
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    if blocked:
        return False
    return active_loans < loan_limit
```

**Refactor step — clarify rules and handle input boundaries:**

```python
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    """Indicates whether a member is eligible based on active loan limits."""
    if active_loans < 0 or loan_limit < 0:
        raise ValueError("Active loans and loan limit cannot be negative")

    return not blocked and active_loans < loan_limit
```

Refactoring here clarifies input validation. If requirements did not specify how negative counts should be handled, the team must confirm the rule before treating the exception as an official expected result. Tests help expose gaps, yet do not grant testers authority to invent policies.

### 3.3. What Does TDD Provide?

- **Fast feedback:** small, fast tests catch logic mistakes immediately while coding.
- **Testable design:** encourages decoupling logic, reducing dependencies, and clarifying interfaces.
- **Fine-grained regression:** preserves built behaviors, supporting safe changes and refactoring.
- **Executable examples of behavior:** clarifies how functions respond to inputs and conditions.
- **Focused scope:** developers implement only what is needed to satisfy current tests.

### 3.4. What Does TDD Not Guarantee?

TDD does not by itself prove:

- Initial requirements accurately reflect user needs.
- Every test has the right expected result.
- APIs, databases, queues, and external integrations work properly.
- Performance, security, accessibility, and user experience meet expectations.
- Zero defects remain in scenarios omitted from tests.

If a developer writes both tests and code from the same flawed assumption, both can be wrong together. Thus, TDD must rest on a **reliable test basis** and be complemented by reviews, higher-level tests, and validation where needed.

## 4. ATDD: Acceptance Test-Driven Development

### 4.1. What Is ATDD?

**Acceptance Test-Driven Development (ATDD)** is an approach where the team defines and agrees on **acceptance scenarios** before implementing a feature. Product owners/business, testers, and developers discuss:

- What job does the user want to complete?
- Which preconditions must hold before the action?
- What should the system do on success, failure, or exceptions?
- Which observable outcomes verify the criteria?

Teams turn answers into acceptance criteria and acceptance tests. These tests can be automated at the API or UI layer, yet **ATDD is not synonymous with any specific automation tool**. Its essence is aligning stakeholders on examples and acceptance conditions before construction.

### 4.2. What Problems Does ATDD Solve?

A requirement like "eligible members can borrow books" invites multiple interpretations:

- Can a blocked account borrow?
- What if the loan limit is already reached?
- If no copies remain, does the system reject or offer a reservation hold?
- Do overdue loans automatically block the account?

ATDD surfaces these questions **before coding**, reducing the odds that testers and developers act on conflicting assumptions.

### 4.3. Acceptance Criteria Example

Using the illustrative library policy above, the team might agree on these examples:

| ID | Precondition | Action | Acceptance Outcome |
| --- | --- | --- | --- |
| AC-LIB-01 | Active account, below limit, copy available | Member requests loan | Create loan and decrement available copy count per rules |
| AC-LIB-02 | Active account, at loan limit | Requests loan | Reject; do not create new loan |
| AC-LIB-03 | Blocked account | Requests loan | Reject; show message per policy |
| AC-LIB-04 | Eligible account, no available copies | Requests loan | Do not create active loan; optionally offer hold if in scope |

AC-LIB-04 flags a decision point: is reservation holding in scope? If not, the criterion should state only what is agreed—no loan is created when no copy is available. Never silently slip a hold feature into tests.

### 4.4. Who Participates in ATDD?

- **PO/SME:** describes goals and rules, decides business behavior.
- **Tester:** raises boundary examples, invalid inputs, exceptions, and oracle questions.
- **Developer:** assesses feasibility, dependencies, and how to observe outcomes.
- **User representatives when appropriate:** confirm scenarios match real work.

A common practice is **Three Amigos**: business, development, and testing perspectives reviewing a requirement together. "Three" does not strictly mean three individuals; what matters is representing all three perspectives alongside decision authority.

## 5. BDD: Behavior-Driven Development

### 5.1. What Is BDD?

**Behavior-Driven Development (BDD)** is a collaborative approach to describing expected system behavior in shared language, centered on concrete examples and user value. Growing out of test-first ideas, BDD emphasizes using examples to build shared understanding across business and technical roles.

BDD commonly uses the structure:

- **Given** — context/preconditions.
- **When** — action or event.
- **Then** — observable outcome.

This is a way of expressing behavior, not a programming language or automatic proof that software was tested. Gherkin is a popular syntax for Given–When–Then examples, yet **using Gherkin does not automatically make a project BDD**. Teams must genuinely collaborate, clarify behaviors, and keep examples meaningful.

### 5.2. BDD Example With a Digital Library

```gherkin
Feature: Borrowing books at the library

  Scenario: Eligible member borrows an available copy
    Given the member has an active account
    And the member has 2 active loans out of a limit of 3
    And the book has at least one borrowable copy
    When the member confirms the borrow request
    Then the system creates a loan for the member
    And active loans increase to 3
    And borrowable copies decrease by 1

  Scenario: Member has reached the loan limit
    Given the member has an active account
    And the member has 3 active loans out of a limit of 3
    And the book has a borrowable copy
    When the member confirms the borrow request
    Then the system rejects the request
    And no new loan is created
    And borrowable copies remain unchanged

  Scenario: Member account is blocked
    Given the member account is blocked
    And the book has a borrowable copy
    When the member confirms the borrow request
    Then the system rejects the request
    And no new loan is created
```

These examples describe behavior from a business perspective. They avoid exposing table names, classes, or internal algorithms. When automated, each Gherkin step maps to a step definition invoking an API, UI, or suitable check layer.

### 5.3. BDD Is Not About Writing Mountains of Scenarios

A valuable scenario suite should:

- Describe behaviors meaningful to users or business rules.
- Have clear enough preconditions and outcomes that everyone reads them identically.
- Focus on one primary goal; avoid stuffing unrelated behaviors together.
- Use consistent domain vocabulary.
- Stay reviewable and updatable when policies shift.

Avoid writing scenarios for every minor UI click or line of code. That creates unreadable docs tightly coupled to UI layout with heavy maintenance costs. Fine-grained technical details belong in TDD unit/component tests.

## 6. Comparing TDD, ATDD, and BDD

| Criterion | TDD | ATDD | BDD |
| --- | --- | --- | --- |
| Focus | Designing and building logic via small tests | Aligning on acceptance conditions before coding | Aligning on behavior via examples and shared language |
| Core question | What should this function/component do? | What must the feature satisfy to be accepted? | How does the system behave in meaningful situations? |
| Typical participants | Primarily developers; testers may advise | PO/SME, tester, developer; users when fitting | Business, developer, tester, and stakeholders |
| Timing | Tight implementation loop, right before/during coding | Refinement and before feature implementation | From discovery/refinement through development and maintenance |
| Common outputs | Unit tests and code shaped via Red–Green–Refactor | Acceptance criteria, acceptance examples/tests | Behavior specs, Given–When–Then examples, scenarios |
| Typical test level | Unit/component | Acceptance via API, service, or UI per goal | Business-facing behavior, potentially spanning levels |
| Primary value | Fast feedback and testable design | Reduces misunderstandings on acceptance criteria | Shared vocabulary, easy-to-discuss examples |
| Limitations | Does not validate needs if test basis is flawed | Does not ensure all tests are automated or executed | Scenarios turn into heavy docs if overly detailed or stale |

### 6.1. How the Three Approaches Relate

Think of it this way:

```mermaid
flowchart TD
    A["Business needs and rules"] --> B["BDD: describe behavior with shared examples"]
    B --> C["ATDD: agree on acceptance criteria / acceptance tests"]
    C --> D["Developers implement feature"]
    D --> E["TDD: Red – Green – Refactor for small logic"]
    E --> F["Integration / system / acceptance tests"]
    F --> G["Evidence, feedback, and requirement updates"]
    G --> B
```

This is a common collaboration flow, not a rigid sequence or hard wall:

- BDD can serve as the example-authoring style inside ATDD.
- ATDD can use Given–When–Then scenarios, though Gherkin is not mandatory.
- TDD can be practiced standalone in a small library even without BDD.
- BDD can clarify behavior before deciding which acceptance tests to automate.
- One acceptance scenario can drive multiple unit tests, integration tests, and manual checks.

**Do not equate ATDD and BDD completely.** In practice they overlap and often work together. At a foundational level, remember: ATDD emphasizes **defining and verifying acceptance conditions**; BDD emphasizes **expressing behavior through examples and shared language**.

## 7. A Combined Workflow in the SDLC

Consider the book-borrowing feature. A team might collaborate as follows:

### 7.1. Discovery and Refinement

The PO/SME describes the goal: eligible members can borrow books without staff intervention. Testers ask about limits, blocked accounts, available copies, and out-of-stock handling. Developers check loan and inventory data sources.

At this step:

- BDD supports expressing meaningful scenarios.
- ATDD aligns the team on acceptance conditions.
- Open points become tracked questions rather than guessed expected results.

### 7.2. Designing Acceptance Tests

The team agrees on AC-LIB-01 through AC-LIB-04. Testers and developers decide how to check them at the API/service layer; the PO/SME confirms business outcomes. High-risk scenarios like blocked accounts or hitting loan limits take priority.

### 7.3. Implementing With TDD

Developers start from small logic units:

1. Write a test for a member below the loan limit.
2. Run and confirm Red.
3. Write minimal logic, confirm Green.
4. Add tests for blocked accounts and boundary limits.
5. Refactor and rerun unit tests.

When wiring repositories and services, the team adds integration tests verifying copy counts, loan statuses, and data consistency.

### 7.4. Acceptance and Validation

Testers run acceptance tests on the integrated build. User representatives perform borrowing tasks in a test UI; the PO/SME confirms rules. If users misread messages or find the workflow awkward, that signals a usability/validation issue even if unit tests pass.

### 7.5. Release and Maintenance

The team links acceptance examples, test runs, defects, builds, and release notes. When loan-limit policies change, the PO/SME updates requirements; testers update acceptance criteria and tests; developers update logic and unit tests; and the team runs targeted regression.

## 8. From One Business Example to Multiple Test Levels

A single acceptance scenario rarely replaces all tests. For example, AC-LIB-02 ("reject when at loan limit") can fan out across levels:

| Level | Illustrative Test | Purpose |
| --- | --- | --- |
| **Unit (TDD)** | active_loans 2/3 → true; 3/3 → false; blocked → false | Verify small logic, boundaries, and condition precedence |
| **Component/service** | Invoke borrow service with at-limit account | Verify service enforces rule and creates no loan |
| **Integration** | Service reads active count from DB and updates on borrow | Check coordination and data consistency |
| **API** | Submit borrow request for at-limit account | Check contract, error codes, and response payload |
| **System/E2E** | Member operates the UI | Check live flow, messages, and displayed state |
| **Acceptance/UAT** | User reps trial borrow and rejection handling | Confirm workflow supports real work |

An acceptance scenario can span layers, or require multiple tests across layers for full evidence. Avoid copying every single scenario verbatim into slow, brittle UI tests.

## 9. Writing TDD Tests While Preserving Links to Requirements

TDD starts from small tests, yet each test should still trace back to higher-level behavior or requirements.

### 9.1. Decomposing From Acceptance Criteria

Given AC-LIB-02:

> When an account's active loans equal the limit, new borrow requests are rejected and no loan is created.

Unit tests might look like:

```python
import pytest
from borrowing import can_borrow


@pytest.mark.parametrize(
    ("active_loans", "loan_limit", "blocked", "expected"),
    [
        (2, 3, False, True),
        (3, 3, False, False),
        (4, 3, False, False),
        (0, 3, True, False),
    ],
)
def test_borrow_eligibility(active_loans, loan_limit, blocked, expected):
    assert can_borrow(active_loans, loan_limit, blocked) is expected
```

This test verifies the eligibility check function. It does **not** prove the service skips creating a loan record when false; that requires service/integration tests verifying data postconditions.

### 9.2. Each Test Needs a Clear Purpose

Good test names express behavior:

- `test_member_at_loan_limit_cannot_borrow`
- `test_blocked_member_cannot_borrow`
- `test_unavailable_copy_does_not_create_active_loan`

Avoid generic names like `test_borrow_1` or `test_case_03` lacking context. Test IDs can supplement descriptive names to trace back to acceptance criteria.

### 9.3. Avoid Checking Unnecessary Internal Details

If an acceptance criterion requires "no loan is created", tests should inspect public state or persisted records via suitable interfaces/contracts. Avoid asserting private fields or specific internal helper call counts. Tests coupled tightly to code internals break during refactoring even when behavior stays sound.

## 10. ATDD and BDD: Writing Clear Examples Without Heavy Paperwork

### 10.1. Focus Examples on Valuable Rules

Strong scenarios typically cover:

- Primary happy paths.
- Key business boundaries.
- Rejections and exceptions.
- Permissions and states affecting outcomes.
- High-risk or easily misunderstood behaviors.

Do not create separate scenarios for dozens of numeric values when unit tests or data tables handle them efficiently. One business scenario can represent a rule while lower-level suites cover fine-grained boundaries.

### 10.2. Gherkin Should Express Behavior, Not Click-by-Click Mechanics

Compare:

**UI- and click-heavy scenario:**

```gherkin
Scenario: Click borrow button
  Given I open the browser
  And I click the menu
  And I select the books page
  And I scroll down
  When I click the green button
  Then the button turns gray
```

**Behavior-focused business scenario:**

```gherkin
Scenario: Eligible member borrows an available book
  Given the member account is active
  And the member has remaining borrow allowance
  And the book has an available copy
  When the member requests to borrow the book
  Then the system creates a loan for the member
  And updates the available copy count
```

The second scenario can still run through the UI, yet its wording avoids locking into button colors, menu positions, or volatile UI designs.

### 10.3. Example Mapping: Clarifying Rules With Concrete Examples

Teams can structure discussions with Example Mapping:

- **Rule:** members cannot exceed their active loan limit.
- **Example:** 2/3 loans allowed; 3/3 rejected.
- **Question:** do overdue loans count toward the limit? Do hold requests count as loans?

Illustrative layout:

<table>
  <tr>
    <th>Type</th>
    <th>Content</th>
    <th>Meaning</th>
  </tr>
  <tr>
    <td>Rule</td>
    <td>Do not exceed active loan limit</td>
    <td>Business rule requiring confirmation</td>
  </tr>
  <tr>
    <td>Example</td>
    <td>2/3 allowed; 3/3 rejected</td>
    <td>Concrete example for discussion and acceptance tests</td>
  </tr>
  <tr>
    <td>Question</td>
    <td>Do overdue loans or holds count toward the limit?</td>
    <td>Open gap needing authorized answer</td>
  </tr>
</table>

Example Mapping reveals when a rule has sufficient examples and when too many open questions remain. It does not replace recording formal requirements or identifying decision owners.

## 11. Organizing Automation and Test Maintenance

TDD, ATDD, and BDD yield various tests. Choose where to automate based on feedback speed, stability, maintenance cost, and evidence value.

| Test Type | Typical Automation Fit | Typical Primary Maintainer |
| --- | --- | --- |
| TDD unit tests | High fit; run frequently locally and in CI | Developers owning the code |
| Service/API acceptance tests | Good fit once contracts and data stabilize | Developers and testers jointly |
| Business-level BDD scenarios | Selective automation when beneficial; some stay living docs | Cross-functional team |
| UI end-to-end | Selective for high-value journeys; avoid excessive brittle tests | Testers/automation engineers and developers |
| UAT / exploratory testing | Typically requires humans performing purposeful evaluation | PO/SME, user reps, testers |

### 11.1. Maintenance Principles

- Use fixtures/factories for repeatable data states.
- Let each test set up preconditions and clean up afterward where appropriate.
- Avoid execution-order dependencies across tests.
- Isolate sensitive data; use synthetic or authorized test data.
- When acceptance criteria change, update scenarios, test oracles, and requirement links.
- Tag test runs with build/commit and environment so evidence matches exact versions.
- Investigate flaky tests rather than rerunning until green and ignoring them.

### 11.2. Do Not Measure Success by Test Count Alone

A project with 500 Gherkin scenarios is not automatically doing BDD better than one with 30. Evaluate:

- Are examples jointly understood and approved by business, testers, and developers?
- Do scenarios reflect key rules and risks?
- Is there duplication or needless UI click detail?
- Do tests run stably and produce trustworthy evidence?
- When requirements shift, can the team keep the test basis current?
- Do users complete real tasks successfully?

Similarly, 100% passing unit tests do not prove acceptance or validation passed. Each level answers a distinct question.

## 12. Common Adoption Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| **Writing tests afterward and calling it TDD** | Loses test-first feedback and design guidance | Execute Red before writing corresponding production code |
| **TDD asserting only implementation internals** | Refactoring breaks tests even when behavior holds | Assert observable behavior and contracts |
| **ATDD written solely by testers** | Lacks business decisions and technical feasibility input | Hold refinement/Three Amigos sessions |
| **Vague acceptance criteria** | Lacks clear oracle; everyone guesses differently | Write concrete examples with data, conditions, and outcomes |
| **Equating BDD with Gherkin syntax** | Feature files exist without collaboration or shared understanding | Discuss behavior and examples before automating |
| **One scenario per UI click** | Bloated docs, fragile under UI tweaks | Express business behavior; test mechanics at right level |
| **Scenarios querying DB tables directly** | Mixes BDD language with implementation details | Hide plumbing in step definitions/helpers; keep scenarios readable |
| **Automating every acceptance example via UI** | Slow, flaky suites with high upkeep | Push most rules to API/service layer; keep UI for key flows |
| **Treating green tests as proof of zero bugs** | Ignores untested states, integrations, and needs | Report scope, limits, and residual risks |
| **Updating requirements without updating tests** | Stale tests verifying obsolete rules | Version-control and trace requirements to tests |

## 13. When to Favor Which Approach?

Avoid forcing identical ceremony onto every feature. Choose by the nature of the work:

| Context | TDD | ATDD | BDD |
| --- | --- | --- | --- |
| Calculations, data transforms, boundary logic | Very useful | Use if business rules need alignment | Examples can help explain rules |
| Features rich in business rules/exceptions | Useful for small logic | Very useful for aligning acceptance | Very useful for shared examples and language |
| APIs with clear contracts and multiple consumers | Useful for small logic/contracts | Useful for aligning API behavior | Can describe consumer-visible behavior |
| Fast-changing UX prototypes | Use for stable logic | Useful once task criteria settle | Useful for discussing user behavior |
| Legacy systems with sparse tests | Start with characterization/regression tests | Clarify critical behaviors before editing | Use examples to capture expected behavior |
| High-risk features (money/auth/data) | Useful, yet insufficient alone | Essential for clarifying acceptance and exceptions | Useful for aligning behavior; supplement with security/integration tests |

**TDD** shines when developers can isolate logic for rapid feedback. **ATDD** excels when roles hold differing interpretations or acceptance involves rich exceptions. **BDD** shines when the team needs shared vocabulary and readable behavior examples. Use all three together or select what fits your risks and team capacity.

## 14. Linking Back to Testing Principles and the SDLC

TDD, ATDD, and BDD do not override core testing principles:

- **Testing shows the presence of defects, not their absolute absence.** Test-first still requires sound test selection.
- **Exhaustive testing is usually infeasible.** Acceptance examples, unit tests, and scenarios must be prioritized by requirements and risk.
- **Early testing lowers change costs.** Clarifying acceptance criteria before coding catches gaps when fixes are cheap.
- **Defects cluster.** Use defect history to reinforce tests around complex or volatile logic.
- **Testing is context-dependent.** Unit tests never prove integration, security, performance, or usability.
- **Regression remains vital.** Keep tests from fixed bugs and rerun affected suites when logic changes.
- **Validation remains essential.** A system can pass every acceptance test while those criteria still miss real user workflows.

Across the SDLC, these approaches connect discovery, refinement, design, implementation, integration, acceptance, and maintenance. They deliver early multi-layered feedback, while teams still need reviews, exploratory testing, security/performance testing, and post-release monitoring within scope.

## 15. Practice Exercises and Reference Answers

### Exercise 1 — Distinguish the Three Approaches

A team builds a book-borrowing feature:

- A developer writes tests for the loan-count check function before writing the function.
- PO, tester, and developer agree that blocked accounts must be rejected from borrowing.
- The team describes scenarios in Given–When–Then so everyone shares the same understanding.

**Question:** Which approach does each activity represent?

**Suggested answer:** The first is TDD; the second is ATDD; the third is BDD. The latter two often combine: Given–When–Then examples can serve as the acceptance examples agreed upon by the team.

### Exercise 2 — Design a TDD Loop

An eligibility function receives active loan count and loan limit. Propose an order for the first three tests and describe Red–Green–Refactor.

**Suggested answer:**

1. 2/3 loans → eligible.
2. 3/3 loans → ineligible.
3. 4/3 loans → ineligible or invalid input handled per defined rule.

Write the first test, run and confirm failure because the function is missing; write minimal logic to pass; refactor names/conditions; add the next test. For 4/3, clarify whether that state can occur and what expected behavior applies before assuming an exception is an official rule.

### Exercise 3 — Write Acceptance Criteria

Requirement: "Eligible members can borrow books."

**Task:** Write at least three examples covering success, hitting the limit, and a blocked account.

**Suggested answer:**

- Active account, below limit, borrowable copy available → loan created.
- Active account, loan count equals limit → rejected, no loan created.
- Blocked account, borrowable copy available → rejected, no loan created.

If no copies remain, decide whether reservation holding is supported; never guess.

### Exercise 4 — Is BDD Just Gherkin?

A team creates 200 Gherkin scenarios written solo by a tester, rubber-stamped by the PO at the end, with zero developer discussion.

**Question:** Has the team embodied BDD? Why or why not?

**Suggested answer:** No. They have Gherkin syntax without collaboration or shared understanding. BDD requires stakeholders jointly clarifying behavior, examples, and vocabulary; sheer scenario volume does not prove effective adoption.

### Exercise 5 — Choose Test Levels for an Acceptance Scenario

Scenario: When a member reaches the loan limit, borrow requests must be rejected and no new loan created.

**Question:** Which tests provide evidence across different levels?

**Suggested answer:** Unit tests for the eligibility function; service/component tests for the borrowing workflow; integration tests verifying no DB loan record is created; API tests verifying response contract; E2E tests checking UI flow and messaging; UAT if workflow needs validation with user reps. Not everything needs UI automation.

### Exercise 6 — Spot a TDD Anti-Pattern

A developer writes the entire borrowing module, then writes one test checking the happy path and calls it TDD.

**Question:** What is wrong, and how should it improve?

**Suggested answer:** The test was written after implementation, skipping the test-first Red–Green–Refactor cycle. A single test also misses limits, blocked accounts, and invalid inputs. Start with a small test for the first behavior, observe Red, implement minimal code, refactor, and iterate across agreed cases.

### Exercise 7 — Handle Disagreement on Expected Results

A tester thinks a blocked account with remaining allowance should still borrow. An SME says all blocked accounts are rejected. A developer coded the first behavior.

**Question:** What should the team do?

**Suggested answer:** Check authoritative requirement sources, confirm with the authorized SME, and record the decision. If the rule is rejection, update acceptance criteria/scenarios, have the developer fix the logic, and add acceptance and regression tests. Never treat a tester's personal opinion or existing code as the expected result.

## 16. Team Practice Checklist

- [ ] PO/SME has described goals and key business rules.
- [ ] Testers and developers jointly reviewed requirements, examples, exceptions, and risks.
- [ ] Acceptance criteria define clear preconditions, actions, outcomes, and oracles.
- [ ] Unresolved questions have owners and status; nothing is guessed.
- [ ] Team uses BDD/Given–When–Then where it sharpens behavioral clarity.
- [ ] Developers write tests first for small logic when applying TDD and confirm Red for the right reason.
- [ ] Minimal code makes tests Green, followed by refactoring and regression runs.
- [ ] Acceptance tests run at appropriate layers rather than automating everything through the UI.
- [ ] Test data, environments, versions, and dependencies are controlled.
- [ ] Test evidence links to requirements, test IDs, and builds.
- [ ] Integration, non-functional, exploratory, or validation tests cover relevant risks.
- [ ] Team transparently reports executed tests, limits, and residual risks prior to handoff.

---

## Key Takeaways

**TDD** is a code-development loop built on test-first cycles: Red, Green, Refactor. **ATDD** aligns the team on acceptance conditions and examples before implementing a feature. **BDD** expresses behavior using shared language and concrete examples so business, testers, and developers share understanding. These three approaches complement one another: BDD helps surface examples, ATDD turns examples into acceptance conditions, and TDD helps developers build small logic with rapid feedback. They do not replace integration testing, non-functional testing, or user validation. Their value stems from **clear requirements, meaningful examples, reliable test oracles, and continuous collaboration across the SDLC**.
