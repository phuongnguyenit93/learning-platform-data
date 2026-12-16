# Limits of Tools When Requirements, Oracles, or Scope Are Wrong

## 1. A Tool Can Verify the Wrong Thing Very Accurately

A team automates tests for a tax calculation feature. A ticket states a 8% tax rate, while the approved, effective policy specifies 10%. The test automation uses an expected value of 8%, calls the invoice calculation API, and compares the result. The API returns 8% according to the current code. The pipeline turns green, and every test passes.

The team just successfully automated a false conclusion. The tool did exactly what it was asked to do: send inputs, receive responses, and compare against expected values. It does not know the ticket is outdated, cannot determine which tax policy is authoritative, and cannot infer that 10% is the real rule without being given that source of truth.

This is a fundamental limit of testing tools:

- Tools can execute tests quickly, repeatedly, and consistently.
- Tools can compare actual vs. expected values, detect discrepancies, and collect evidence.
- Tools can analyze code, interfaces, logs, performance, or configurations against established rules.
- Yet tools cannot verify on their own that requirements are right, oracles are right, scope is complete, or conclusions fit business needs.

A **testing tool** supports one or more activities such as test design, management, data preparation, execution, observation, analysis, or reporting. Tools amplify execution capacity; the quality of conclusions still depends on the test basis, oracles, scope, data, configuration, and human judgment.

A green pipeline proves only that configured checks met the criteria and conditions supplied to them. It does not prove by itself that the software satisfies all valid needs.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; designing test cases, preparing data/environments, choosing manual vs. automated testing, logging defects, and evaluating risk-based coverage. This lesson belongs to the **Tools and Integration** chapter, focusing on tool limits when requirements, oracles, or test scope are flawed.

After this lesson, you will be able to:

- Distinguish a tool's execution capability from the correctness of the test basis.
- Explain why automation can accurately verify an incorrect expected result.
- Spot ambiguous, contradictory, or outdated requirements before writing tests.
- Distinguish false positives and false negatives in test results.
- Design oracles with proper sources, versions, and independence.
- Organize domain reviews to validate rules and expected results.
- Assess coverage gaps and risks that tools cannot eliminate on their own.
- Combine automation with human judgment and authoritative decisions.

## 2. Tools Check What Was Specified, Not Whether the Specification Is Right

An automated test typically follows this sequence:

1. Prepare environment and data.
2. Send a stimulus or perform an action.
3. Observe the actual result.
4. Compare against an expected result or defined property.
5. Record `PASS`, `FAIL`, `ERROR`, or an equivalent status.

Every step can be technically flawless yet still answer the wrong business question if the test basis is flawed.

### 2.1. Three Layers to Distinguish

| Layer | Question | Example |
| --- | --- | --- |
| **Test basis** | What is required or needs verification? | Approved tax policy mandates 10% |
| **Oracle/expected result** | On what basis is pass/fail decided? | Invoice tax equals 10% of taxable amount per policy V4 |
| **Tool execution** | How did the tool execute and compare? | API test sends request and asserts tax amount |

If the test basis is wrong, expected results can be wrong. If the oracle is wrong, the tool can report `PASS` for broken behavior or `FAIL` for valid behavior. If scope is wrong, tests may never exercise critical scenarios.

### 2.2. Automating a Wrong Rule

~~~python
def calculate_tax(amount):
    return amount * 0.08

def test_tax():
    amount = 1_000_000
    expected = 80_000
    assert calculate_tax(amount) == expected
~~~

The test passes. Yet if the effective policy is 10%, the right answer is 100,000. The test verified that the implementation matched the expected value written in the test; it did not verify whether the expected value matched the policy.

A stronger approach traces expected values back to an authoritative policy using an independent calculation:

~~~python
from decimal import Decimal

def test_tax_against_approved_policy():
    taxable_amount = Decimal("1000000")
    approved_rate = Decimal("0.10")
    expected_tax = taxable_amount * approved_rate
    actual_tax = tax_service.calculate(taxable_amount)
    assert actual_tax == expected_tax
~~~

This snippet illustrates separating the expected source from the implementation. In a real project, policy version, rounding, exemptions, transaction types, and currencies must all be specified. If `approved_rate` is loaded from the exact same faulty data source as production, common-mode failure risk remains.

### 2.3. Automation Amplifies Both Quality and Mistakes

When a flawed test runs manually, its impact may stay confined to a single check. Once put into CI:

- It can run hundreds of times, creating false confidence.
- It can block legitimate changes because of a wrong expected value.
- It can let defects slip through because of weak assertions.
- It can feed dashboards, release gates, or management reports.

Consequently, broader automation demands stricter governance over requirement sources, oracles, test data, and change reviews.

## 3. Ambiguous Requirements Make PASS/FAIL Arbitrary

Tools need criteria precise enough to execute or compare. If a requirement allows multiple reasonable interpretations, a test author can pick one without realizing alternatives exist.

### 3.1. Example: “Can Be Canceled Within 30 Days”

The phrase “customers may cancel within 30 days” leaves unanswered:

- Are 30 days counted from order date, payment date, or delivery date?
- Is day 30 inclusive?
- Is it measured as 30 × 24 hours or by calendar days?
- Which timezone applies?
- Are holidays or system outages excluded?
- Are there exceptions by product type or status?

A tester might write:

~~~python
assert cancellation_allowed(order_age_days=30) is True
~~~

Yet if real policy states “strictly before 30 × 24 hours have elapsed,” the right outcome at the exact boundary could be `False`. Both test and code can agree with each other while lacking any shared authoritative basis.

### 3.2. Signs a Requirement Is Underspecified

- Qualitative words: fast, reasonable, recent, frequent, secure.
- Undefined boundaries: at most, at least, within, before date.
- Missing units or timezones.
- Unspecified input state or actor.
- Two documents specifying conflicting rules.
- Missing version or effective date.
- Behavior described without exceptions.
- Acceptance criteria listing only the happy path.

### 3.3. Clarify Before Turning Rules into Assertions

A practical workflow:

1. Quote the requirement sentence and highlight ambiguous terms.
2. Construct examples for normal, boundary, and exception cases.
3. Document competing interpretations and their impacts.
4. Ask the domain owner or decision authority to resolve them.
5. Record the decision, source, version, and effective date.
6. Update test conditions, oracles, and data.
7. Maintain traceability between tests and clarified requirements.

Never pick an interpretation solely because it is easy to code or automate.

## 4. False Positives and False Negatives

Tool outputs can err in two directions. In functional testing:

- **False positive:** the tool/test reports an error or `FAIL` even though actual behavior satisfies confirmed requirements.
- **False negative:** the tool/test reports `PASS` or detects no issue even though a relevant defect exists.

Terminology conventions can vary in domains such as security scanning or statistics; always read the definitions of the metric or tool in use.

### 4.1. False Positive Example

Confirmed requirements allow Vietnamese diacritics in display names. A test uses an ASCII-only assertion:

~~~python
assert display_name.isascii()
~~~

A user enters “Nguyễn An”; the product stores and renders it accurately per requirements, yet the test fails. This is a false positive caused by a wrong oracle/assertion.

Common causes:

- Outdated expected values.
- Test runs against wrong initial data state.
- Assertions checking internal details outside the contract.
- Environment or dependencies failing preconditions.
- Scanner flagging a safe pattern as vulnerable.
- Flaky tests caused by timing or shared data.

### 4.2. False Negative Example

An order-creation API returns HTTP 201 as expected. The test checks only the status code:

~~~python
assert response.status_code == 201
~~~

Meanwhile, the order total is miscalculated, two payment records are created, or data was never committed. The test passes despite severe defects. Weak assertions created a false negative.

Common causes:

- Expected results are overly broad or under-detailed.
- Asserting status codes without checking state and side effects.
- Missing partitions, boundaries, or high-risk states.
- Test scope omitting critical dependencies.
- Scanner lacking rules for the defect class.
- Test data failing to trigger the buggy branch.

### 4.3. Comparison Table

| Actual reality | Tool outcome | Interpretation |
| --- | --- | --- |
| Product conforms to requirement | `FAIL` | False positive |
| Product has defect within test scope | `PASS` | False negative |
| Product conforms, test passes | `PASS` | Valid outcome |
| Product is defective, test fails | `FAIL` | Test caught a real issue |

False positives and negatives cannot be identified from green/red badges alone. You need an independent basis to judge whether actual behavior is valid.

## 5. The Oracle Is a Critical Tool Limit

A **test oracle** is the basis or mechanism used to determine whether an actual result meets requirements. An oracle can be:

- Confirmed requirements/acceptance criteria.
- Authoritative business policies or contracts.
- An independent calculation or reference model.
- Reviewed golden data.
- Invariants/properties that must always hold.
- Outputs from an independent authoritative system.
- Expert/user evaluation against explicit criteria.

A tool assertion merely executes whatever oracle the author supplied. If the oracle is wrong, running fast and consistently will never make it right.

### 5.1. Signs of Weak Oracles

- Expected values computed by calling the very function under test.
- Expected values copied from the exact same unverified formula or lookup table.
- Checking only response codes without verifying necessary payload/state.
- Relying on old snapshots without tracking versions.
- Leaving units, precision, rounding, or timezones unspecified.
- Checking only “does not crash” when requirements demand exact business outputs.
- Using AI-generated expected values without source verification or review.

### 5.2. Designing Traceable Oracles

For every critical expected result, specify:

| Element | What to specify |
| --- | --- |
| Source | Which requirement, policy, contract, or reference? |
| Authority | Who has authority to confirm that source? |
| Version/effective date | Which version and effective timeframe? |
| Input domain | Across which inputs does the oracle hold? |
| Assumptions | What assumptions or exceptions apply? |
| Calculation/decision | Which formula, decision table, or rule? |
| Precision/units | Units, rounding, timezone? |
| Review evidence | Who reviewed it and with what proof? |

### 5.3. Reducing Common-Mode Failures

If production code and the test oracle share the same faulty source, both can agree while being wrong together. Increase independence by:

- Deriving rules from domain-owner-approved policies rather than copying implementation code.
- Hand-calculating known-answer cases.
- Building a simple reference model using an alternate representation.
- Cross-checking against verified standard tables.
- Having an independent reviewer audit formulas and boundaries.
- Checking supplementary invariants alongside exact expected values.

No single technique guarantees an infallible oracle. The goal is cutting the risk of shared mistakes and making conclusions auditable.

## 6. Worked Example: Automating the Right Comparison on the Wrong Policy

Suppose a system calculates tax on a taxable amount. Approved policy V4 sets tax at 10%. An older test still reflects policy V3 at 8%.

### 6.1. Current Test

~~~python
def test_invoice_tax():
    taxable_amount = 1_000_000
    expected_tax = 80_000  # Expected from old policy
    result = invoice_api.calculate_tax(taxable_amount)
    assert result["tax"] == expected_tax
~~~

The API also returns 80,000 because the implementation has not been updated yet. The test passes, yet the system violates policy V4.

### 6.2. Verifying the Test Basis

Before changing assertions, the team must:

1. Verify policy V4 is in effect for the transaction type and test date.
2. Confirm the taxable amount is 1,000,000 VND per deduction rules.
3. Clarify rounding and applicable exemptions.
4. Calculate expected tax independently: 1,000,000 × 10% = 100,000 VND.
5. Have the domain owner review the expected value.
6. Update test data, policy fixtures, and test version.

### 6.3. Test After Oracle Verification

~~~python
from decimal import Decimal

def test_invoice_tax_policy_v4():
    taxable_amount = Decimal("1000000")
    approved_rate = Decimal("0.10")
    expected_tax = taxable_amount * approved_rate
    result = invoice_api.calculate_tax(
        amount=str(taxable_amount),
        policy_version="V4",
    )
    assert Decimal(result["tax"]) == expected_tax
    assert result["policy_version"] == "V4"
~~~

This snippet illustrates binding the test to a policy version. In a real system, check whether the API accepts a policy version parameter or resolves versions by date/tenant; never add non-contract parameters merely for test convenience.

### 6.4. Evidence to Retain

- Link to policy V4 and effective date.
- Domain owner review/approval.
- Test case ID and version.
- Input, taxable amount, and exemption status.
- Expected calculation.
- Build, config, and actual response.
- Pre- and post-update test results.

Key point: update tests to match confirmed policy; never adjust expected values merely because the current implementation returns something else.

## 7. Worked Example: Ambiguous Requirements and Undetermined Oracles

Requirement: “The system locks accounts after multiple failed logins.”

Unresolved questions:

- Does “multiple” mean 3, 5, or 10?
- Counted per user, IP, device, or a combination?
- How long is the counting window?
- Does a successful login reset the counter?
- How long does the account stay locked?
- Can an admin unlock it?
- Does behavior differ between password login and SSO?

A tester might write:

~~~text
Given account ACTIVE
When wrong password entered 5 times
Then account becomes LOCKED
~~~

The test may run reliably, yet the number 5 is pure guesswork without an authoritative decision. Another team could write 3. Both tests are deterministic, yet neither shares an agreed oracle.

### 7.1. Clarifying into Testable Rules

Suppose the domain/security owner decides:

- At most 5 failed attempts within a 15-minute window per account.
- The 5th failure triggers a 30-minute temporary lock.
- A successful login before reaching 5 failures resets the counter.
- Admins can unlock accounts under audit policy.

Only then should partitions and boundaries be designed:

| Failed attempts in window | Expected |
| ---: | --- |
| 4 | Account is not locked by this rule |
| 5 | Account transitions to `LOCKED_TEMPORARY` |
| 6 | Account remains locked; handled per policy |

Additional tests must check time windows, multiple IPs, concurrent requests, counter resets, and auditing. Tools execute scenarios; domain/security owners confirm rules and trade-offs between security and usability.

### 7.2. When No Decision Exists Yet

If the owner has not clarified the requirement:

- Mark the oracle unresolved or mark the test `INCONCLUSIVE`/`BLOCKED` per convention.
- Document competing interpretations and impacts.
- Never invent a threshold and claim the requirement is verified.
- Never use passing assumption-based tests as release evidence for unapproved rules.

## 8. Analyzers and Scanners Have Limits Too

Static analysis, security scanners, accessibility checkers, and performance profilers surface valuable signals. Yet they rely on rules, models, heuristics, observed data, or configured scopes.

### 8.1. Static Analysis

Can detect:

- Suspicious code patterns.
- Potential null dereferences.
- Deprecated APIs.
- Certain type bugs or resource leaks.

Limits:

- Lacks full business semantics.
- May flag safe patterns as bugs.
- May miss runtime-, data-, or concurrency-dependent bugs.
- Results depend on rule sets, language support, and config.

### 8.2. Security Scanners

Can locate:

- Dependencies with known CVEs.
- Exposed secret patterns.
- Certain insecure configurations.
- Common web vulnerabilities matched by rules.

Limits:

- Do not prove a system is secure against all attacks.
- May lack context about endpoint exposure or real permissions.
- May miss broken authorization logic.
- Results depend on vulnerability databases, rule versions, and scan coverage.

A scanner reporting “zero critical vulnerabilities found” does not mean “zero critical vulnerabilities exist.”

### 8.3. Coverage Tools

Coverage tools measure executed lines, branches, or functions. They do not assess:

- Whether assertions are right.
- Whether expected values are valid.
- Which requirements were omitted.
- Whether test data is representative.
- Whether a branch was tested with a strong enough oracle.

100% line coverage can still fail to catch defects if assertions are weak or expectations are wrong.

### 8.4. AI-Assisted Testing

AI can suggest test cases, generate data, summarize logs, or propose causes. Yet outputs can:

- Omit domain conditions.
- Fabricate expected results or assumptions.
- Produce duplicate tests.
- Generate inconsistent data.
- Misinterpret logs or context.

AI outputs must be checked against requirements, oracles, and domain knowledge. Never treat AI-generated tests as verified merely because the code runs.

## 9. Tools Cannot Determine the Right Scope

Scope defines which requirements, components, data, states, environments, and risks belong to testing. Tools only execute whatever is placed inside scope.

### 9.1. Missing Scope Creates Illusory Coverage

Suppose an authorization system tests only:

- Admins viewing their own tenant's data.
- Staff viewing their own tenant's data.

Yet includes no tests for:

- Staff from tenant A accessing tenant B.
- Admin from tenant A accessing tenant B without cross-tenant permission.
- Ownerless resources.
- Export APIs or secondary endpoints.

Dashboards can report 100% of selected tests passing while critical boundaries remain completely untested.

### 9.2. Tools Do Not Know What Was Never Modeled

Coverage reports measure only the source or test model visible to the tool. If a “no cross-tenant access” requirement never enters traceability or test design, no tool can warn that the team forgot it.

### 9.3. Scope Must Be Reviewed Against Risk and Change Impact

Before locking scope:

- List requirements and acceptance criteria.
- Identify changed components, interfaces, and dependencies.
- Identify actors, roles, tenants, and data ownership.
- Examine boundaries, state transitions, and failure modes.
- Assess non-functional risks.
- Document out-of-scope items and rationale.
- Explicitly note untested areas and who accepts residual risk.

Never substitute “100% tool coverage” for scope review.

## 10. Role of Domain Reviews and Humans

Humans do not replace tools in every activity. Tools excel at repetition, exact comparisons, and large-scale data collection. Humans own decisions requiring context, business value, and accountability.

### 10.1. Who Needs to Participate?

| Role | Contribution |
| --- | --- |
| Product/domain owner | Confirms business rules, exceptions, and priorities |
| Business analyst | Clarifies requirements, terminology, acceptance criteria |
| Developer/architect | Explains implementation, boundaries, and failure modes |
| Tester/QA | Designs tests, oracles, data, scope, and analyzes evidence |
| Security/privacy specialist | Reviews threats, permissions, data handling, and controls |
| Operations/SRE | Supplies operational constraints, monitoring, and recovery |
| Release/risk owner | Decides residual risk acceptance under authority |

One person may wear multiple hats in smaller teams, yet authority for confirming rules and accepting risk must remain explicit.

### 10.2. Questions Requiring Human Judgment

- Does the requirement reflect real needs and authoritative rules?
- What is the right behavior in an unspecified scenario?
- Is a discrepancy a defect or an intentional change?
- Are impact and exposure acceptable?
- Does the data sample represent key user groups?
- Is a scanner finding an exploitable vulnerability or a false positive?
- What release decision does current evidence support?

### 10.3. Human Judgment Must Leave an Audit Trail

Avoid vague claims like “visually reviewed.” Record:

- Reviewer and role.
- Documents or data inspected.
- Questions/assumptions resolved.
- Decision and rationale.
- Date, version, and applicable scope.

For critical decisions, obtain independent review or formal governance approval.

## 11. Combining Tools with Oracle Reviews

A practical discipline places checkpoints before automating and before promoting results into gates.

### 11.1. Oracle Verification Workflow

1. Identify the source requirement or policy.
2. Check owner, version, and effective date.
3. Clarify terminology, conditions, and exceptions.
4. Build normal and boundary examples.
5. Compute expected results independently or build a decision table.
6. Have a domain owner review.
7. Ensure tests do not call the implementation under test to compute expected values.
8. Review whether assertions cover required outcomes and side effects.
9. Version oracles and test data.
10. When policies change, re-review expected values and impacted tests.

### 11.2. Oracle Example for an Order-Creation API

Avoid writing only:

~~~python
assert response.status_code == 201
~~~

If the contract requires creating an order and reserving inventory accurately, also verify:

~~~python
assert response.status_code == 201
assert response.json()["order_id"] is not None
assert order_repository.get(order_id).status == "PENDING_PAYMENT"
assert inventory_repository.available(sku) == initial_stock - quantity
assert payment_repository.count_for_order(order_id) == 0
~~~

This is pseudocode. In real systems, observation points must respect transaction consistency, authorization, and test architecture. Never query state through a side channel without accounting for commit/replication timing.

### 11.3. Test Both Positive and Negative Behaviors

For access control:

- Authorized actor accessing a valid resource: allow.
- Unauthorized actor: deny.
- Actor with a role in a different tenant: deny per policy.
- Expired token: deny without leaking data.

Testing only allowed cases creates false negatives for authorization flaws.

## 12. Managing False Positives and False Negatives in Workflows

### 12.1. When a Tool Reports FAIL

Before filing a defect:

1. Confirm build and environment.
2. Check test data and initial state.
3. Check requirement/oracle version.
4. Reproduce independently if possible.
5. Compare actual against confirmed policy/contract.
6. Classify as product defect, test defect, environment issue, or oracle issue.

Never close a failure as a false positive merely because a developer cannot reproduce it right away. Require evidence and reproduction conditions.

### 12.2. When a Tool Reports PASS

A `PASS` still merits inspection:

- Do assertions check the genuinely necessary behavior?
- Were side effects or state transitions overlooked?
- Did test data actually exercise the target branches?
- Does scope include relevant risks, actors, and partitions?
- Does the expected value have an independent source?
- Were any tests skipped, quarantined, or retried?

`PASS` never exempts test quality from review.

### 12.3. Recording False Positives/Negatives

Record:

- Tool/rule/test ID and version.
- Observed finding or behavior.
- Basis for classifying as false positive/negative.
- Reviewer and decision.
- Adjustments to rules/oracles/tests.
- Impact on historical results if applicable.

Whenever a scanner finding is suppressed, record rationale, scope, owner, and review expiry. Never bulk-suppress findings just to clean up dashboards.

## 13. Evaluating Tools by Risk and Purpose

No single tool can verify every quality dimension.

| Purpose | What tools can assist with | What humans must verify |
| --- | --- | --- |
| Functional automation | Test execution, assertions, reports | Requirements, oracles, test data, and scope |
| Test management | Traceability, coverage, workflows | Whether requirement mapping is accurate and complete |
| Code coverage | Line/branch/function execution | Whether assertions and behaviors have real value |
| Static analysis | Code patterns and select defect classes | Whether findings fit context and impact |
| Security scanning | Dependencies, secrets, configs, vulnerability patterns | Exploitability, threat models, and authorization logic |
| Performance testing | Latency, throughput, resource metrics | Representative workloads, SLOs, and environment conditions |
| AI-assisted test generation | Suggesting scenarios, code, and data | Rule correctness, novelty, duplication, and oracles |
| Monitoring/observability | Detecting post-deploy anomalies | Whether alerts cover failure modes and trigger proper actions |

### 13.1. Select Tools by the Questions You Need Answered

Before buying or integrating a tool, clarify:

- The specific testing question.
- Test level/type and scope.
- Data sources the tool must access.
- Potential for false positives/negatives.
- Integration with pipelines and defect workflows.
- Security, permissions, and retention.
- Operating, rule-maintenance, and triage costs.
- Known limitations and required human evidence.

Never choose a tool solely for flashy dashboards or feature checklists.

## 14. Safeguards: Checkpoints Against Blind Trust in Tools

### 14.1. Before Writing Automation

- Requirements have owners and versions.
- Terminology, boundaries, and exceptions are clarified.
- Test objectives and scope are reviewed.
- Oracles have proper sources and independent expectations.
- Data and environments can construct the required states.

### 14.2. Before Promoting Tests into a Release Gate

- Assertions verify key outcomes and relevant side effects.
- Appropriate positive, negative, and boundary tests exist.
- Tests are stable without masking failures via reruns.
- Coverage gaps are visible.
- Tests have owners and update workflows.
- Results link to builds, configs, and evidence.

### 14.3. When Using Scanners or AI

- Rule/model versions are recorded.
- Findings follow a triage workflow.
- Suppressions have rationale, owners, and review dates.
- Critical results receive independent review.
- “None found” is never treated as “none exist.”
- Secrets or sensitive data are never sent to tools outside policy.

### 14.4. When Requirements or Policies Change

- Identify impacted tests and oracles.
- Review golden data and reference models.
- Update versions/effective dates.
- Run appropriate regression tests.
- Record reasons for expected-value changes.
- Never silently edit expected values just to turn the pipeline green.

## 15. Common Mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| Concluding the product is right because the pipeline is green | Automation may be checking wrong expected values | Trace back to requirements and oracles |
| Deriving expected values from the function under test | Same defect appears in both actual and expected | Use independent sources and known-answer cases |
| Picking a requirement interpretation without asking the owner | Deterministic tests lacking a valid oracle | Clarify ambiguities and record decisions |
| Asserting only HTTP status codes | Misses corrupted data, state, or side effects | Assert key contracts and invariants |
| Assuming 100% code coverage means zero bugs | Coverage does not measure oracle strength | Pair risk coverage with assertion reviews |
| Assuming a clean scanner means a secure system | Scanners only catch supported rules and data | State limits; combine with reviews and targeted tests |
| Treating every finding as a defect | False positives waste triage time | Verify context and basis |
| Dismissing every intermittent failure as automation flake | Can miss real product race conditions | Triage across product/test/data/environment/infra |
| Adopting AI-generated tests unreviewed | Scenarios or expected values may be wrong | Conduct domain reviews and enforce traceability |
| Suppressing findings to keep dashboards clean | Hides unaddressed risks | Require owners, rationale, and expiry on suppressions |
| Letting tools make release decisions | Bypasses residual risk and accountability | Authorized humans decide using evidence |

## 16. Practical Workflow from Requirement to Conclusion

1. **Define the question:** which behavior, requirement, or risk needs verification?
2. **Confirm the test basis:** locate the authoritative source, version, and effective date.
3. **Clarify ambiguities:** list interpretations, examples, and open questions.
4. **Define scope:** requirements, partitions, states, roles, dependencies, and environments.
5. **Design the oracle:** traceable expected values, invariants, or decision tables.
6. **Domain review:** have domain/subject-matter experts verify rules and exceptions.
7. **Select tools:** match the test level, evidence type, and risk.
8. **Review automation:** inspect assertions, data setup, false positive/negative risks, and side effects.
9. **Execute:** archive builds, configs, test data, tool versions, and evidence.
10. **Triage outcomes:** classify as product defect, test defect, oracle issue, environment issue, or inconclusive.
11. **Assess coverage/residual risk:** explicitly document what ran and what did not.
12. **Decide:** authorized humans use evidence and risk to decide on release or next steps.

### 16.1. Test/Oracle Review Template

~~~text
Test ID:
Requirement / policy source:
Owner / version / effective date:
Test objective:
Risk / scope:

Ambiguities:
  - Question:
  - Decision:
  - Approver:

Input / initial state:
Expected result / oracle:
  - Source:
  - Calculation / rule:
  - Assumptions:

Tool / version / rule set:
Assertions:
  - Outcome:
  - State / side effects:
  - Negative / boundary conditions:

Known limitations:
Reviewers:
Evidence:
Decision / follow-up:
~~~

## 17. Practice Exercises

### Exercise 1 — Automation Verifying a Wrong Expected Value

Approved policy sets a service fee at 5%, yet the test asserts 3%. The implementation returns 3% and the test passes.

**Question:** Why does a passing test not prove behavior is right? What should you do before updating the test?

**Hint:** `PASS` only shows actual matches expected 3%. Verify policy/version/effective date, taxable/service base, rounding, and exceptions; have the domain owner review, then compute expected values independently.

### Exercise 2 — Clarifying Ambiguous Requirements

A requirement states: “The password reset link is valid for 24 hours.”

List at least five questions to clarify before writing tests.

**Hint:** Is 24 hours measured from creation or email delivery; is the exact boundary valid; timezone/clock rules; single-use or multi-use link; does changing the password invalidate old links; does email retry generate a new token; clock skew across services.

### Exercise 3 — Classifying False Positives/Negatives

1. A test fails because it checks a Unicode string with ASCII rules even though requirements allow Unicode.
2. A test passes when the API returns 201 without persisting the record.
3. A scanner flags a secret, yet the string is an unusable placeholder.
4. A security test passes yet never checks cross-tenant access.

**Hint:** (1) false positive; (2) false negative; (3) likely false positive once context is verified; (4) coverage gap/potential false negative caused by missing scope.

### Exercise 4 — Designing an Independent Oracle

An API calculates invoice totals. The test currently calls the same endpoint twice to obtain expected and actual values.

Propose an alternative oracle and review evidence.

**Hint:** Use the versioned pricing policy, decision tables, or an independent calculation covering subtotal/discount/tax/shipping; verify rounding, caps, and exemptions and obtain domain owner review. Assert both breakdown fields and total.

### Exercise 5 — Assessing Scanner Limits

A security scanner finds no issues in an order management API. You are asked to certify the API as secure.

Explain why that conclusion is invalid and what additional evidence is needed.

**Hint:** Scanners cover only supported rules and patterns; you need threat models, role/tenant matrices, negative authorization tests, access-control logic reviews, API configuration audits, and appropriate runtime evidence.

### Exercise 6 — Reviewing a Test Before a Release Gate

Pick an automated test in your project or a self-created example. Review it using the template in Section 16.1, identifying at least:

- One requirement/oracle risk.
- One scope or data risk.
- One potential false positive or false negative.
- One safeguard and required reviewer.

**Hint:** Do not evaluate test code in isolation. Trace back to the test basis, initial state, assertions, environment, tool versions, and domain decisions.

## 18. Tool Limitations Assessment Checklist

- [ ] Requirements/test basis have a source, owner, and version.
- [ ] Terminology, boundary conditions, and exceptions are clarified.
- [ ] Scope covers critical risks, roles, states, and dependencies.
- [ ] Expected results are not generated by the implementation under test.
- [ ] Oracles have sources and received independent review.
- [ ] Test data triggers the intended behavior and states.
- [ ] Assertions verify required outcomes and side effects.
- [ ] False positives and false negatives have a triage workflow.
- [ ] Tool/rule/model versions and configurations are recorded.
- [ ] Coverage reports are interpreted within tool limits.
- [ ] AI/scanner outputs are reviewed against context and risk.
- [ ] Authorized humans confirm rules and accept residual risk.
- [ ] Conclusions never outrun the actual evidence.

## 19. Key Takeaways

**Testing tools can execute and compare with high precision, yet they cannot turn wrong requirements, wrong oracles, or missing scope into valid conclusions.** Automation can pass when both implementation and expectations share the same error; scanners can raise false positives or miss defects; coverage tools can report 100% over an incomplete scope.

Verify the test basis, resolve ambiguities, build sourced and independent oracles, review with domain owners, audit false positives/negatives, and evaluate gaps by risk. Use tools for speed and consistency while keeping human judgment in charge of decisions that demand context and accountability. **Trustworthy results come from fitting tools grounded in valid requirements, clear scope, and human-reviewed evidence.**
